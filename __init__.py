"""
Author: Wiresoul (7.2026)
"""

bl_info = {
    "name": "WS Collection tools",
    "author": "Wiresoul",
    "version": (3, 2),
    "blender": (5, 2, 0),
    "location": "View3D > Properties > WS Tools",
    "description": "Macros for collection handling",
    "category": "Scene",
}

import bpy                                                         #type: ignore

class WscIsolateCollection(bpy.types.Operator):
    """Isolate collection in viewport"""
    bl_idname = "wsc.isolate_collection"
    bl_label = "Isolate Collection"
    bl_options = {'REGISTER'}

    def execute(self, context):

        if context.area.type != "VIEW_3D":
            return {"FINISHED"}

        activeColls = set()
        currSelection: list[bpy.types.Object] = context.selected_editable_objects #type: ignore
        for ob in currSelection: 
            activeColls.update(ob.users_collection)

        if context.space_data.local_view:
            bpy.ops.view3d.localview()

        for coll in activeColls:
            for ob in coll.objects:
                ob.select_set(True)
        bpy.ops.view3d.localview(frame_selected=False)
        bpy.ops.object.select_all(action='DESELECT')

        for ob in currSelection:
            ob.select_set(True)

        return {"FINISHED"}

class WscConvertToInstance(bpy.types.Operator):
    """Convert selected objects to collection instance"""
    bl_idname = "wsc.to_instance"
    bl_label = "Convert To Instance"
    bl_options = {'REGISTER'}

    collName: bpy.props.StringProperty(
        name="Name",
        default="Instencer"
        )                                                          #type: ignore

    origin_mode: bpy.props.EnumProperty(
        name="Origin",
        description="Choose origin for the instance",
        items=[
            ('WORLD', "World Origin", "Use world origin"),
            ('ACTIVE', "Active Object", "Use active object's origin"),
            ('CURSOR', "3D Cursor", "Use 3D cursor position"),
        ],
        default='WORLD'
    )                                                              #type: ignore

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        layout: bpy.types.UILayout = self.layout                   #type: ignore
        layout.prop(self, "collName")
        layout.prop(self, "origin_mode")


    def execute(self, context):
        
        newColl = bpy.data.collections.new(self.collName)

        refTransform = None
        if self.origin_mode == "ACTIVE" and context.active_object:
            refTransform = context.active_object.matrix_world.copy()
        elif self.origin_mode == "CURSOR":
            refTransform = context.scene.cursor.matrix.copy()

        selObs: list[bpy.types.Object] = context.selected_objects  #type: ignore
        for ob in selObs:
            oldColls = []
            oldColls.extend(ob.users_collection)

            if refTransform:
                currTransform = ob.matrix_world.copy()
                neededTransform = refTransform.inverted() @ currTransform
                ob.matrix_world = neededTransform

            newColl.objects.link(ob)
            for coll in oldColls:
                coll.objects.unlink(ob)

        empty = bpy.data.objects.new(self.collName, None)
        context.collection.objects.link(empty)
        empty.instance_collection = newColl
        empty.instance_type = "COLLECTION"
        empty.empty_display_size = 0.01
        empty.select_set(True)

        if refTransform:
            empty.matrix_world = refTransform

        return {"FINISHED"}

class WscAddToInstance(bpy.types.Operator):
    """Ass selected objects to active collection instance"""
    bl_idname = "wsc.add_to_instance"
    bl_label = "Add To Instance"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):

        selObs: list[bpy.types.Object] = context.selected_objects  #type: ignore
        if len(selObs) < 2:
            return False

        obj = context.active_object
        if not obj:
            return False

        col = obj.instance_collection
        if not col:
            return False

        return True

    def execute(self, context):

        activeOb: bpy.types.Object = context.active_object        # type: ignore
        activeColl: bpy.types.Collection = activeOb.instance_collection # type: ignore
        activeTransform = activeOb.matrix_world.copy()
        activeOb.select_set(False)
        selObs: list[bpy.types.Object] = context.selected_objects  #type: ignore

        for ob in selObs:
            oldColls = []
            oldColls.extend(ob.users_collection)

            #transform to new space
            currTransform = ob.matrix_world.copy()
            neededTransform = activeTransform.inverted() @ currTransform
            ob.matrix_world = neededTransform

            activeColl.objects.link(ob)
            for coll in oldColls:
                coll.objects.unlink(ob)

        return {"FINISHED"}

class WscEditInstance(bpy.types.Operator):
    """Edit Collection Instance"""
    bl_idname = "wsc.edit_collection_instance"
    bl_label = "Edit Instance"
    bl_options = {'REGISTER'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        if not obj:
            return False

        col = obj.instance_collection
        if not col:
            return False

        # Look for an existing edit window
        for w in context.window_manager.windows:
            if w.scene.get("ws_editing") == col.name:
                return False

        return True


    def execute(self, context):
        obj = context.active_object
        if not obj:
            return {'CANCELLED'}

        col = obj.instance_collection
        if not col:
            return {'CANCELLED'}

        for w in context.window_manager.windows:
            if w.scene.get("ws_editing") == col.name:
                return {'CANCELLED'}


        edit_scene_name = f"{col.name} Edit"

        if edit_scene_name not in bpy.data.scenes:
            bpy.data.scenes.new(edit_scene_name)

        new_scene = bpy.data.scenes[edit_scene_name]
        new_scene["ws_editing"] = col.name

        bpy.ops.wm.window_new_main()
        new_window = context.window_manager.windows[-1]  # reliable enough for main windows

        new_window.scene = new_scene
        if col.name not in new_scene.collection.children:
            new_scene.collection.children.link(col)

        return {'FINISHED'}

class WscCleanup(bpy.types.Operator):
    """Remove editing scenes"""
    bl_idname = "wsc.cleanup"
    bl_label = "Cleanup"
    bl_options = {'REGISTER'}

    def execute(self, context):

        wm = context.window_manager
        windows_to_close = []

        edit_scenes = []
        for scn in bpy.data.scenes:
            if scn.get("ws_editing"):
                edit_scenes.append(scn)

        for w in wm.windows:
            if w.scene in edit_scenes:
                windows_to_close.append(w)

        for w in windows_to_close:
            for area in w.screen.areas:
                with bpy.context.temp_override(window=w, screen=w.screen, area=area):
                    bpy.ops.wm.window_close()
                    break


        for scn in edit_scenes:
            bpy.data.scenes.remove(scn)

        return {"FINISHED"}

class WSP_PT_CollPanel(bpy.types.Panel):
    """Creates panel for the Collection tools"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "WSTools"
    bl_label = "Collection Tools"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout: bpy.types.UILayout = self.layout                   #type: ignore
        layout.operator(operator=WscIsolateCollection.bl_idname, icon="HIDE_OFF")
        layout.operator(operator=WscConvertToInstance.bl_idname, icon="EXPORT")
        layout.operator(operator=WscAddToInstance.bl_idname, icon="ADD")
        layout.operator(operator=WscEditInstance.bl_idname, icon="MODIFIER")
        layout.operator(operator=WscCleanup.bl_idname, icon="TRASH")

def register():
    """Register calsses to Blender"""
    #pylint: disable=assignment-from-no-return
    bpy.utils.register_class(WscIsolateCollection)
    bpy.utils.register_class(WscConvertToInstance)
    bpy.utils.register_class(WscAddToInstance)
    bpy.utils.register_class(WscEditInstance)
    bpy.utils.register_class(WscCleanup)
    bpy.utils.register_class(WSP_PT_CollPanel)

def unregister():
    """Unregister calsses from Blender"""
    bpy.utils.unregister_class(WSP_PT_CollPanel)
    bpy.utils.unregister_class(WscCleanup)
    bpy.utils.unregister_class(WscEditInstance)
    bpy.utils.unregister_class(WscAddToInstance)
    bpy.utils.unregister_class(WscConvertToInstance)
    bpy.utils.unregister_class(WscIsolateCollection)

if __name__ == "__main__":
    register()
