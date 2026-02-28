"""
Author: Vit Prochazka (2.2024)
"""

bl_info = {
    "name": "WS Collection tools",
    "author": "Wiresoul",
    "version": (2, 0),
    "blender": (5, 0, 1),
    "location": "View3D > Properties > WS Tools",
    "description": "Macros for collection handling",
    "category": "Scene",
}

#pylint: disable=wrong-import-position
#pylint: disable=no-name-in-module
#pylint: disable=assignment-from-no-return
import inspect
import sys
import bpy


class WscIsolateCollection(bpy.types.Operator):
    """Isolate collection in viewport"""
    bl_idname = "wsc.isolate_collection"
    bl_label = "Isolate Collection"
    bl_options = {'REGISTER'}

    def execute(self, context):

        # save current state of selection
        activeOb = context.object
        currSelection = context.selected_editable_objects
        activeColl = activeOb.users_collection[0]

        # switch to a local view
        if context.area.type != "VIEW_3D":
            return {"FINISHED"}

        if context.space_data.local_view:
            bpy.ops.view3d.localview()

        for ob in activeColl.objects:
            ob.select_set(True)
        bpy.ops.view3d.localview(frame_selected=False)
        bpy.ops.object.select_all(action='DESELECT')

        for ob in currSelection:
            ob.select_set(True)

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


        edit_scene_name = f"WS Edit {col.name}"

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


#pylint: disable=invalid-name
class WSP_PT_CollPanel(bpy.types.Panel):
    """Creates panel for the Collection tools"""
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "WSTools"
    bl_label = "Collection Tools"
    bl_options = {'DEFAULT_CLOSED'}

    def draw(self, context):
        layout = self.layout
        layout.operator(operator=WscIsolateCollection.bl_idname)
        layout.operator(operator=WscEditInstance.bl_idname)
        layout.operator(operator=WscCleanup.bl_idname)
################################################################################
#
#   ADDON REGISTRATION
#

def get_addon_classes():
    """Gather all classes in this file"""
    this_module = sys.modules[__name__]
    classes = []
    for _, obj in inspect.getmembers(this_module):
        if inspect.isclass(obj):
            classes.append(obj)
    # sort by line number in source file
    classes.sort(key=lambda cls: inspect.getsourcelines(cls)[1])
    return classes

def register():
    """Register calsses to Blender"""

    for cls in get_addon_classes():
        bpy.utils.register_class(cls)

def unregister():
    """Unregister calsses from Blender"""

    for cls in reversed(list(get_addon_classes())):
        bpy.utils.unregister_class(cls)


if __name__ == "__main__":
    register()
