# Hỗ trợ Undo, dirty state và lưu thay đổi đúng cách

Một công cụ Unity Editor có thể thay đổi bán kính tương tác của 30 NPC chỉ bằng một nút bấm. Nhưng nếu người dùng nhấn **Ctrl+Z** mà không khôi phục được, sửa một **Prefab instance** mà không ghi nhận override, hoặc đóng Editor rồi mất dữ liệu vì scene chưa được lưu, công cụ đó chưa đáp ứng kỳ vọng cơ bản của người làm game. Ba hành vi **Undo**, **dirty state** và **save** liên quan nhau nhưng **không phải một thao tác**.

Bài thuộc chương **Công cụ Editor** của module **GAME_UNITY**. Khi phát triển và phát hành trò chơi bằng Unity, chúng ta thường xây cửa sổ chỉnh scene, Inspector tùy biến, menu thao tác trên GameObject/prefab và công cụ điều chỉnh dữ liệu `ScriptableObject`. Bài hướng dẫn ghi thay đổi có thể hoàn tác, đánh dấu đúng tài nguyên cần lưu và bảo toàn dữ liệu giữa các lần mở dự án, mà không vô tình sửa asset khác hoặc chạy nhầm logic trong Play Mode.

Sau bài học, bạn có thể:

- Phân biệt **Undo history**, **dirty state của asset/scene**, **Prefab overrides** và thao tác **Save**.
- Biết khi nào dùng `SerializedObject`/`SerializedProperty`, `Undo.RecordObject`, `Undo.RecordObjects` và các API Undo chuyên dụng.
- Chỉnh một hoặc nhiều component trong Inspector/Editor menu mà **Ctrl+Z, Ctrl+Y/Redo** hoạt động hợp lý.
- Ghi nhận override khi sửa **Prefab instance** qua mã Editor thay vì Inspector thông thường.
- Chọn cách lưu scene, Prefab asset và ScriptableObject asset đúng phạm vi.
- Tránh gọi `EditorUtility.SetDirty` sai đối tượng, ghi file trực tiếp làm mất Undo, hoặc sửa dữ liệu khi đang Play Mode.
- Xây một bài kiểm thử có **Undo → Redo → Save → Reload → đối chiếu**.

## 1. Bốn trạng thái thường bị nhầm

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Undo history** | Người dùng có thể hoàn tác/thực hiện lại thao tác vừa làm không? | Chọn 5 NPC, đổi radius 2 → 3, nhấn Undo trở về 2. |
| **Dirty state** | Có thay đổi trong bộ nhớ chưa được ghi xuống dạng lưu trữ tương ứng không? | Scene có dấu `*` hoặc asset đã bị chỉnh nhưng chưa lưu. |
| **Prefab override** | Instance có giá trị khác Prefab asset nguồn không? | NPC_A trong scene có radius 3 còn prefab gốc radius 2. |
| **Save** | Những thay đổi cần giữ đã được ghi xuống đĩa/lưu trữ dự án chưa? | Lưu scene hoặc ScriptableObject asset trước khi đóng Editor. |

**Undo không đồng nghĩa Save.** Một thao tác chỉnh thuộc tính qua Undo có thể làm scene **dirty**, nhưng nội dung vẫn chưa được ghi vào file `.unity`. Ngược lại, gọi lệnh Save không tạo ra một bước Undo tương ứng cho thay đổi trước đó. Tương tự, một giá trị prefab override có thể tồn tại trong scene đang mở nhưng chưa được lưu vào scene.

### Luồng đúng khi chỉnh một giá trị

```mermaid
flowchart TD
    A["Người dùng yêu cầu sửa"] --> B["Xác định đúng object và stage"]
    B --> C["Ghi Undo hoặc dùng SerializedProperty"]
    C --> D["Thay giá trị"]
    D --> E["Prefab instance: ghi override nếu sửa trực tiếp"]
    E --> F["Scene/asset trở thành dirty"]
    F --> G["Kiểm tra Undo / Redo"]
    G --> H["Save đúng scene hoặc asset"]
    H --> I["Reload và xác minh"]
```

Sơ đồ là quy trình tư duy. Khi dùng `SerializedProperty.ApplyModifiedProperties()`, Unity xử lý phần Undo, dirty và prefab property modification thích hợp; không cần gọi mọi API ở tất cả bước. Khi sửa **trực tiếp** các trường qua script, người viết công cụ cần chủ động chọn những API tương ứng.

## 2. Đối tượng được chỉnh quyết định đường lưu

Unity có nhiều loại dữ liệu ở các vị trí khác nhau:

| Đối tượng | Dữ liệu thường nằm ở đâu? | Cách chỉnh đáng ưu tiên | Cách lưu |
| --- | --- | --- | --- |
| **GameObject/Component trong scene** | File scene `.unity` | Inspector `SerializedProperty` hoặc `Undo.RecordObject(s)`. | **File → Save** cho scene / `EditorSceneManager.SaveScene` khi chủ đích. |
| **Component của Prefab instance trong scene** | Override trong scene, liên kết tới Prefab asset. | SerializedProperty; nếu chỉnh trực tiếp, thêm `PrefabUtility.RecordPrefabInstancePropertyModifications`. | Save scene; **Apply Override** chỉ khi muốn đổi nguồn prefab. |
| **Prefab asset** | File `.prefab` | Chỉnh qua Prefab Mode/serialized API hoặc quy trình asset rõ ràng. | Lưu Prefab Mode/Prefab asset đúng cách. |
| **ScriptableObject asset** | File `.asset` | SerializedProperty hoặc `Undo.RecordObject` trước khi sửa. | Save Project / `AssetDatabase.SaveAssets` khi được yêu cầu. |
| **Tệp bên ngoài tự quản lý** | JSON/CSV/custom file. | Thiết kế transaction/backup/Undo riêng nếu cần. | File I/O theo pipeline riêng; không mặc định tham gia Unity Undo. |
| **Trạng thái trong Play Mode** | Bộ nhớ runtime. | Thực nghiệm gameplay. | Không mặc định được ghi trở lại scene/prefab/asset khi thoát Play Mode. |

Đối tượng **persistent** là asset thuộc Project, còn scene object thuộc một scene/stage đang chỉnh. Có thể kiểm tra `EditorUtility.IsPersistent(obj)` ở Editor, nhưng **không dùng một điều kiện duy nhất để quyết định Save**: Prefab Mode có cơ chế stage riêng, và cùng một component prefab instance còn mang thông tin override của prefab gốc.

**Phân biệt bắt buộc:** `AssetDatabase.SaveAssets()` lưu asset đang dirty, **không thay thế** `EditorSceneManager.SaveScene(...)` để lưu các thay đổi scene. Ngược lại, Save Scene không phải thao tác đảm bảo mọi ScriptableObject asset liên quan đã được lưu.

## 3. Ưu tiên SerializedObject và SerializedProperty trong Inspector

Khi tự viết Inspector cho component hoặc ScriptableObject có field được Unity serialize, lựa chọn an toàn thường là:

1. Trong `OnEnable()`, tìm `SerializedProperty` từ `serializedObject`.
2. Trước khi vẽ/đọc trong `OnInspectorGUI()`, gọi `serializedObject.Update()`.
3. Dùng `EditorGUILayout.PropertyField(...)` hoặc các API tương ứng để chỉnh giá trị.
4. Gọi `serializedObject.ApplyModifiedProperties()` sau khi vẽ.

Các API này hỗ trợ nhiều khả năng sẵn có của Inspector: **Undo, multi-object editing, dirty marking và prefab override** theo cách phù hợp với hệ thống serialization. Đừng tự gọi `Undo.RecordObject` cho cùng thay đổi chỉ vì đã nghe rằng “mọi Editor phải có Undo”; làm thừa có thể khiến lịch sử Undo khó hiểu.

### Component dùng trong bài thực hành

Tạo file runtime **`InteractionRadius.cs`**. Script này là dữ liệu gameplay đơn giản: chỉ định bán kính mà một hệ tương tác có thể đọc, không tự truy cập API Editor.

```csharp
using UnityEngine;

public sealed class InteractionRadius : MonoBehaviour
{
    [SerializeField, Min(0f)]
    private float radius = 2f;

    public float Radius => radius;

    public void SetRadius(float value)
    {
        radius = Mathf.Max(0f, value);
    }

    private void OnDrawGizmosSelected()
    {
        Gizmos.color = Color.cyan;
        Gizmos.DrawWireSphere(transform.position, radius);
    }
}
```

`[SerializeField]` làm `radius` trở thành dữ liệu serialize, trong khi field vẫn private. Hàm `SetRadius` dùng cho công cụ sửa trực tiếp ở mục 5; nó **không tự ghi Undo** vì component runtime không nên phụ thuộc `UnityEditor`. `OnDrawGizmosSelected` chỉ giúp nhìn bán kính trong Scene View, không phải một cơ chế lưu trạng thái.

### Custom Inspector hỗ trợ nhiều đối tượng

Tạo file **`InteractionRadiusEditor.cs`** trong **`Assets/Editor/`** (hoặc editor-only assembly):

```csharp
using UnityEditor;
using UnityEngine;

[CustomEditor(typeof(InteractionRadius))]
[CanEditMultipleObjects]
public sealed class InteractionRadiusEditor : Editor
{
    private SerializedProperty radiusProperty;

    private void OnEnable()
    {
        radiusProperty = serializedObject.FindProperty("radius");
    }

    public override void OnInspectorGUI()
    {
        serializedObject.Update();

        EditorGUILayout.LabelField(
            "Thiết lập phạm vi tương tác", EditorStyles.boldLabel);
        EditorGUILayout.PropertyField(
            radiusProperty, new GUIContent("Radius"));

        serializedObject.ApplyModifiedProperties();
    }
}
```

**Thử ngay:** gắn `InteractionRadius` vào hai GameObject, đặt radius 2 và 5. Chọn cả hai, Inspector có thể hiển thị **mixed value**. Đổi radius thành 3, sau đó dùng **Edit → Undo**, rồi Redo. Vì sửa qua SerializedProperty, thao tác nên áp đúng cả hai object và được Unity ghi Undo/dirty. Không cần gọi `EditorUtility.SetDirty` trong Inspector này.

**Hai lỗi dễ gặp:**

- Sửa trực tiếp `((InteractionRadius)target).SetRadius(...)` trong `OnInspectorGUI()` mà không gọi Undo: có thể trông đúng ngay lúc đó nhưng mất hoàn tác hoặc prefab override.
- Dùng `target` thay vì `serializedObject` mà quên `targets`: khi multi-select, có thể chỉ sửa object đầu tiên, không đúng kỳ vọng của Inspector.

## 4. Chọn API Undo theo loại thao tác

| API | Chọn khi | Ghi nhớ |
| --- | --- | --- |
| `Undo.RecordObject(obj, name)` | Sắp sửa thuộc tính serialize của **một object hiện có**. | **Gọi trước khi sửa**; Unity so sánh thay đổi, ghi lịch sử thích hợp. |
| `Undo.RecordObjects(objects, name)` | Sắp sửa cùng lúc nhiều object. | Phù hợp batch operation; giữ một nhãn thao tác dễ hiểu. |
| `Undo.RegisterCompleteObjectUndo(obj, name)` | Cần ghi trạng thái đầy đủ của object ngay tại lúc gọi. | Khác chiến lược ghi thay đổi của `RecordObject`; không dùng bừa cho mỗi lần vẽ GUI. |
| `Undo.RegisterCreatedObjectUndo(obj, name)` | Tạo GameObject/Unity Object và muốn có thể Undo việc tạo. | Gọi theo vòng đời tạo đối tượng; không tự tạo Undo cho file ngoài Unity. |
| `Undo.DestroyObjectImmediate(obj)` | Xóa Unity Object trong thao tác Editor cần Undo. | Khác với `DestroyImmediate` không đi qua Undo. |
| `Undo.AddComponent<T>(go)` | Thêm component bằng công cụ Editor và cho phép Undo. | Khác với `go.AddComponent<T>()` thông thường. |
| `Undo.SetTransformParent(...)` | Đổi parent của Transform qua công cụ Editor. | Ghi thay đổi hierarchy vào Undo đúng cách. |
| `Undo.SetCurrentGroupName` / `Undo.CollapseUndoOperations` | Gộp các thay đổi liên quan thành thao tác dễ hiểu. | Chỉ gộp những thao tác **thực sự cùng ý nghĩa**. |

**Tại sao RecordObject phải xảy ra trước?** Unity cần trạng thái trước khi thay đổi để tạo bản ghi Undo. Nếu đã gán `radius = 3` rồi mới gọi `Undo.RecordObject`, lịch sử có thể không ghi được chênh lệch mà người dùng muốn hoàn tác.

### Thao tác nào không nên dùng RecordObject đơn thuần?

- **Tạo hoặc xóa GameObject:** dùng API RegisterCreatedObjectUndo/DestroyObjectImmediate để quản lý đúng vòng đời object.
- **Thêm component:** dùng `Undo.AddComponent`.
- **Đổi parent:** ưu tiên `Undo.SetTransformParent`.
- **Chỉnh biến không được Unity serialize hoặc file ngoài Unity:** `Undo.RecordObject` không tự khiến dữ liệu đó được lưu/khôi phục. Cần mô hình riêng hoặc thiết kế lại dữ liệu thành serialized fields.
- **Thao tác vật lý/runtime trong Play Mode:** không lấy Undo Editor làm hệ rollback gameplay; đây là hai vấn đề khác nhau.

## 5. Ví dụ C#: menu chỉnh nhiều GameObject có Undo

Một công cụ thiết kế level thường có thao tác “đặt bán kính tương tác bằng 3 cho các NPC đã chọn”. Dùng `Selection.gameObjects` để lấy đối tượng được chọn trong Editor, lọc component đúng loại, sau đó ghi Undo **một lần cho cả nhóm**.

Tạo file **`InteractionRadiusBatchEditor.cs`** trong **`Assets/Editor/`**:

```csharp
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;

public static class InteractionRadiusBatchEditor
{
    private const float NewRadius = 3f;

    [MenuItem("Tools/Interaction/Set Selected Radius To 3")]
    private static void SetSelectedRadius()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode)
        {
            Debug.LogWarning(
                "[EDITOR_ONLY] Không sửa scene khi đang Play.");
            return;
        }

        var components = new List<InteractionRadius>();

        foreach (GameObject go in Selection.gameObjects)
        {
            if (go == null || EditorUtility.IsPersistent(go))
                continue; // Ví dụ chỉ chỉnh instance/stage, không sửa prefab asset.

            InteractionRadius radius = go.GetComponent<InteractionRadius>();
            if (radius != null && !components.Contains(radius))
                components.Add(radius);
        }

        if (components.Count == 0)
        {
            Debug.LogWarning(
                "[NO_TARGETS] Hãy chọn GameObject có InteractionRadius.");
            return;
        }

        // Tách riêng thao tác này khỏi các nhóm Undo trước đó.
        Undo.IncrementCurrentGroup();
        int group = Undo.GetCurrentGroup();
        Undo.SetCurrentGroupName("Set Interaction Radius To 3");

        // Phải đăng ký trước khi sửa các field serialize.
        Undo.RecordObjects(
            components.Cast<Object>().ToArray(),
            "Set Interaction Radius To 3");

        foreach (InteractionRadius radius in components)
        {
            radius.SetRadius(NewRadius);

            // Direct edit trên Prefab instance phải ghi property overrides.
            if (PrefabUtility.IsPartOfPrefabInstance(radius))
            {
                PrefabUtility.RecordPrefabInstancePropertyModifications(
                    radius);
            }
        }

        Undo.CollapseUndoOperations(group);

        Debug.Log(
            "[BATCH_RADIUS] Đã đặt radius=3 cho "
            + components.Count + " component(s).");
    }
}
```

### Điểm quan trọng trong code

1. Script chỉ biên dịch trong **Editor assembly**; không đưa `using UnityEditor` vào mã cần chạy trong Player.
2. `EditorApplication.isPlayingOrWillChangePlaymode` ngăn công cụ viết trạng thái vào scene khi Play Mode đang hoặc sắp chạy. Đây là chính sách cho ví dụ, không thay thế việc xử lý Prefab Stage hay quy trình chỉnh asset chuyên biệt.
3. `EditorUtility.IsPersistent(go)` giúp tránh thao tác trực tiếp lên Prefab asset trong Project bằng menu chỉ dành cho các GameObject của scene/stage.
4. `Undo.RecordObjects` được gọi **trước** `SetRadius`. Danh sách mục tiêu được lọc trùng, nhờ đó một lần click có lịch sử dễ kiểm tra.
5. `PrefabUtility.RecordPrefabInstancePropertyModifications` ghi lại thay đổi vào **instance override** khi cần, thay vì vô tình sửa Prefab asset nguồn.
6. `Undo.CollapseUndoOperations` hỗ trợ gom thao tác trong cùng nhóm thành một hành động rõ ràng; trong tool phức tạp, cần quản lý grouping có chủ đích, không gộp hành động của người dùng không liên quan.
7. Thao tác **chưa tự lưu scene**. Sau khi so kết quả, người làm level phải Save scene đúng cách.

**Cần hiểu giới hạn:** ví dụ chỉ dùng `GetComponent` trên GameObject được chọn, **không** quét toàn bộ component con. Nếu một NPC có nhiều `InteractionRadius` ở child, người dùng phải chọn đúng child hoặc sửa công cụ để hỗ trợ loại mục tiêu đó. Nhánh lọc Prefab asset không có nghĩa mọi hình thức chỉnh Prefab Mode đều bị cấm: các object mở trong Prefab Stage có thể được sửa qua stage nếu workflow hỗ trợ, nhưng phải kiểm tra việc lưu stage riêng.

## 6. Prefab instance: Undo và override là hai việc riêng

Giả sử `Npc.prefab` có `InteractionRadius.Radius = 2`. Một instance `Npc_A` trong scene được sửa thành 3:

```text
Assets/Prefabs/Npc.prefab
└── InteractionRadius.radius = 2        (nguồn)

Scene Level01.unity
└── Npc_A (Prefab instance)
    └── radius = 3                    (override)
```

**Thay đổi mong muốn:** Undo trên `Npc_A` đưa radius về 2, Redo về 3; Save scene giữ override; Prefab asset nguồn vẫn là 2. Đó là lý do công cụ direct edit cần **cả** Undo và `RecordPrefabInstancePropertyModifications`.

| Đường chỉnh | Đặc điểm |
| --- | --- |
| **Inspector dùng SerializedProperty** | Thông thường tự tích hợp Undo, dirty và ghi override. |
| **Editor script gán field trực tiếp** | Cần `Undo.RecordObject(s)` trước thay đổi, và `PrefabUtility.RecordPrefabInstancePropertyModifications` cho instance. |
| **Chỉnh Prefab Mode** | Đang sửa nội dung Prefab asset trong stage; cần kiểm tra chế độ Auto Save/Save của Prefab Mode. |
| **Apply override vào Prefab asset** | Là thao tác **có chủ đích** để thay đổi nguồn; không tự làm khi người dùng chỉ muốn sửa một instance. |
| **Revert override** | Bỏ giá trị riêng ở instance, về giá trị của nguồn; Undo có thể còn thao tác khác trong lịch sử. |

**Không đồng nhất Apply và Save:** Save scene giữ override của `Npc_A` trong scene. **Apply** chuyển override lên Prefab asset nguồn và có thể tác động mọi instance khác đang dùng prefab đó. Công cụ batch nên mặc định sửa các instance đã chọn; áp dụng nguồn cần hành động riêng và xác nhận phạm vi ảnh hưởng.

### Những tình huống cần đặc biệt cẩn trọng

- **Nested Prefab:** một instance nằm trong prefab khác; cần phân biệt override ở cấp nào.
- **Prefab Variants:** giá trị nguồn có thể đến từ base prefab hoặc variant; thay đổi không đúng nơi ảnh hưởng những instance kế thừa.
- **Added/Removed Components hoặc GameObjects:** đây là **structural override**, không giống thay một số `float`; dùng API prefab/undo chuyên dụng và kiểm thử.
- **Prefab Stage:** là môi trường chỉnh prefab riêng. Đừng tự gọi Save Scene cho scene gameplay trong khi mục tiêu là prefab đang mở, hoặc tạo GameObject ở nhầm stage.

## 7. Tạo, xóa và đổi hierarchy vẫn cần Undo

Khi công cụ tạo marker/spawn point cho level, chỉ gọi `new GameObject(...)` rồi thêm component không bảo đảm người dùng có thể Ctrl+Z để xóa marker vừa tạo. Unity cung cấp API Undo chuyên dụng.

Ví dụ menu tạo **InteractionMarker** trong scene đang chỉnh, đồng thời thêm component:

```csharp
using UnityEditor;
using UnityEngine;

public static class InteractionMarkerCreator
{
    [MenuItem("Tools/Interaction/Create Marker With Undo")]
    private static void CreateMarker()
    {
        if (EditorApplication.isPlayingOrWillChangePlaymode)
            return;

        // Ví dụ đơn giản: thao tác từ scene đang active.
        Undo.IncrementCurrentGroup();
        int group = Undo.GetCurrentGroup();
        Undo.SetCurrentGroupName("Create Interaction Marker");

        GameObject marker = new GameObject("InteractionMarker");
        Undo.RegisterCreatedObjectUndo(
            marker, "Create Interaction Marker");

        Undo.AddComponent<InteractionRadius>(marker);

        GameObject parent = Selection.activeGameObject;
        if (parent != null && !EditorUtility.IsPersistent(parent))
        {
            Undo.SetTransformParent(
                marker.transform, parent.transform,
                "Parent Interaction Marker");
        }

        Undo.CollapseUndoOperations(group);
        Selection.activeGameObject = marker;
    }
}
```

**Đường thử được hỗ trợ:** mở một scene thường, chọn parent GameObject, chạy menu tạo marker rồi Undo/Redo; kiểm tra marker, component và parent. Nếu cần hỗ trợ **Prefab Stage, multi-scene hoặc scene chưa có đường dẫn lưu**, hãy mở rộng logic đặt object vào đúng scene/stage trước khi sử dụng công cụ trong production. Ví dụ trên không tự suy ra stage từ Project Selection và không có ý định sửa Prefab asset ở Project window.

Khi muốn xóa object bằng công cụ Editor, `Undo.DestroyObjectImmediate(obj)` là API phù hợp cho thao tác **có Undo**, thay vì gọi `Object.DestroyImmediate(obj)` trực tiếp. Không thử xóa hàng loạt trên scene thật mà chưa có backup/version control và màn hình xác nhận đúng phạm vi.

## 8. Dirty state: cái gì đánh dấu thay đổi chưa lưu?

**Dirty** nói rằng dữ liệu đã thay đổi trong Editor và có thể cần lưu. Một đối tượng/scene có thể trở thành dirty nhờ Inspector/Undo; riêng các thay đổi do script không đi qua hệ serialization/Undo có thể cần bước đánh dấu thủ công.

| Tình huống | Cách đúng thường dùng | Điều tránh |
| --- | --- | --- |
| Đổi field serialize trong Custom Inspector | `SerializedObject.ApplyModifiedProperties()`. | Tự sửa field rồi quên Undo/dirty. |
| Đổi trực tiếp field trên Component scene | `Undo.RecordObject(s)` trước thay đổi; prefab instance thêm `RecordPrefabInstancePropertyModifications`. | Chỉ gọi `EditorUtility.SetDirty(component)` cho scene object. |
| Đổi trực tiếp ScriptableObject asset có Undo | `Undo.RecordObject(asset, "...")` rồi sửa. | Vừa sửa vừa `SetDirty` tùy tiện, không có lịch sử Undo. |
| Đổi ScriptableObject asset **không cần Undo** | Sau chỉnh, có thể dùng `EditorUtility.SetDirty(asset)` theo chính sách công cụ. | Dùng `SetDirty` như thay thế cho Undo. |
| Scene đã bị sửa bằng đường không có Undo và cần ghi nhận | `EditorSceneManager.MarkSceneDirty(scene)` theo đúng scene mục tiêu. | MarkAllScenesDirty vô điều kiện, làm nhiều scene khác thành dirty. |
| Tệp JSON bên ngoài Unity | Tự thiết kế save/write/backup. | Nghĩ `AssetDatabase.SaveAssets` sẽ ghi mọi tệp ngoài Unity. |

**Lưu ý kỹ thuật:** với thay đổi scene, chỉ dùng `EditorUtility.SetDirty` không phải cơ chế đáng tin để đánh dấu **scene** đã sửa. Unity khuyến nghị dùng Undo hoặc `EditorSceneManager.MarkSceneDirty` khi không muốn có Undo trong hoàn cảnh thực sự cần. Gọi MarkSceneDirty vẫn **không tạo lịch sử Undo**; khi người dùng yêu cầu có thể hoàn tác, Undo là giải pháp chính.

### Kiểm tra thay đổi đang chờ lưu

- Với scene: quan sát dấu `*` ở tên scene hoặc `Scene.isDirty` (qua API Editor khi cần).
- Với asset: `EditorUtility.IsDirty(asset)` có thể giúp kiểm tra trạng thái một Unity Object thuộc asset; không dùng nó như tiêu chí duy nhất cho scene.
- Sau thao tác Undo/Redo, dirty state có thể đổi theo lịch sử và trạng thái đã save; không giả định mọi Undo đều làm dấu sao biến mất theo cách dễ đoán nếu có nhiều chỉnh sửa khác đang chờ.
- Một tài nguyên có thể còn đang được import hoặc chưa flush vào đĩa; **dirty flag không phải kiểm chứng checksum của file**.

## 9. Lưu thay đổi đúng đích: scene, asset và Prefab Mode

Unity có nhiều API lưu, cần chọn theo đúng loại tài nguyên:

| Ý định | Thao tác thường dùng | Cảnh báo |
| --- | --- | --- |
| Lưu scene hiện đang chỉnh | **File → Save** hoặc `EditorSceneManager.SaveScene(scene)` trong editor tool có chủ đích. | Nếu scene chưa có đường dẫn, cần cho người dùng chọn nơi lưu. |
| Lưu những scene đang mở | `EditorSceneManager.SaveOpenScenes()` khi thật sự cần. | Có thể lưu nhiều scene khác đang dirty, kể cả không thuộc thao tác. |
| Lưu asset đã chỉnh | **Save Project** hoặc `AssetDatabase.SaveAssets()`. | Có thể flush **tất cả** asset dirty, không chỉ asset công cụ vừa sửa. |
| Lưu prefab trong Prefab Mode | Dùng cơ chế Save/Auto Save của Prefab Mode. | Không hiểu nhầm đang sửa instance trong scene. |
| Apply một instance override lên Prefab asset | Hành động Apply rõ ràng do người dùng chọn. | Tác động lên nguồn, có thể lan tới nhiều instance/variant. |
| Reload/Refresh project | `AssetDatabase.Refresh()` khi cần import lại nội dung. | **Refresh không thay cho Save** các thay đổi chưa lưu. |

**Không nên tự `SaveOpenScenes()` mỗi lần vẽ Inspector hoặc rê slider.** Nó có thể gây I/O lặp lại, tạo commit diff không mong muốn và lưu cả thay đổi từ công cụ/người dùng khác. Hành vi quen thuộc là **đánh dấu dirty + để người dùng quyết định Save**, hoặc một lệnh “Apply and Save” riêng có cảnh báo phạm vi.

### Mẫu quyết định cho công cụ Editor

```text
Người dùng nhấn "Set Selected Radius To 3"
     → Record Undo → đổi giá trị → ghi prefab override
     → Scene xuất hiện trạng thái dirty
     → Người dùng thử Undo/Redo
     → Ctrl+S / Save scene
     → Đóng và mở lại scene, xác nhận dữ liệu
```

Với ScriptableObject asset chỉnh bằng tool, thay bước cuối bằng **Save Project/AssetDatabase.SaveAssets** theo workflow. Nếu cần tool tự save một asset sau thao tác ghi batch, phải mô tả rõ nó sẽ lưu những gì và kiểm tra các sửa đổi ngoài ý muốn trước khi gọi API.

## 10. Khi nào cần EditorSceneManager.MarkSceneDirty?

Giả sử bạn đang viết một công cụ đặc biệt **không muốn ghi lịch sử Undo** (ví dụ rebuild dữ liệu scene được tính lại từ một nguồn được kiểm soát), nhưng dữ liệu đã thay đổi và vẫn cần Unity ghi scene khi Save. Trường hợp đó có thể dùng:

```csharp
#if UNITY_EDITOR
using UnityEditor.SceneManagement;
using UnityEngine.SceneManagement;

public static class SceneDirtyExample
{
    public static void MarkChangedScene(Scene targetScene)
    {
        if (targetScene.IsValid() && targetScene.isLoaded)
            EditorSceneManager.MarkSceneDirty(targetScene);
    }
}
#endif
```

Đây chỉ là **ví dụ đánh dấu**, không sửa object và **không có Undo**. Nếu trước đó công cụ đã sửa scene qua `Undo.RecordObject`/`SerializedProperty`, thường không cần gọi thêm. Khi sử dụng thật, phải biết đúng scene chứa đối tượng (`component.gameObject.scene`), nhất là dự án **multi-scene editing**; không dùng `SceneManager.GetActiveScene()` một cách mù quáng nếu object được chọn nằm trong scene additive khác.

`MarkSceneDirty` cũng không tự gọi `SaveScene`. Nó là tín hiệu để Editor biết có thay đổi chưa lưu. Với ScriptableObject asset không thuộc scene, đây **không** phải đường đánh dấu đúng.

## 11. Nguy cơ trong OnValidate, editor callbacks và Play Mode

### OnValidate không phải nút Save

`OnValidate` thường được Unity gọi khi giá trị serialize được thay đổi hoặc dữ liệu được load/reimport trong Editor. Nó phù hợp với **kiểm tra đơn giản và chuẩn hóa field nội bộ** (ví dụ clamp giá trị). Không dùng nó để:

- Tạo/xóa hàng loạt GameObject bằng Undo một cách vô điều kiện.
- Ghi file/asset hoặc gọi Save mỗi lần thay đổi một property.
- Gọi API không an toàn cho thread hoặc tạo asset liên tục; `OnValidate` có thể được gọi từ ngữ cảnh không phải main thread theo một số trường hợp.
- Kích hoạt logic gameplay phức tạp hoặc phát sinh thay đổi vòng tròn.

Muốn người dùng thực hiện công việc lớn, hãy cung cấp **nút Apply** hoặc menu command rõ nghĩa, có đối tượng mục tiêu và phạm vi cụ thể. Việc clamping trong `OnValidate` không thay cho công cụ Undo được thiết kế đầy đủ.

### Undo/Redo callback

Một `EditorWindow` hiển thị số liệu đã **cache** từ scene có thể cần vẽ lại khi người dùng Undo/Redo. Có thể đăng ký `Undo.undoRedoPerformed` trong `OnEnable` và hủy đăng ký trong `OnDisable`; callback thường chỉ nên **refresh/repaint trạng thái UI**, không tạo thêm Undo transaction hoặc tự sửa hàng loạt object.

**Không đặt toàn bộ trạng thái quan trọng của công cụ chỉ trong field không serialize của EditorWindow.** Khi domain reload, script recompilation hoặc reopen Editor, dữ liệu đó có thể bị mất. Những gì cần lưu thành nội dung dự án nên ở serialized object/asset; EditorWindow chỉ là giao diện điều khiển.

### Play Mode có thể gây ảo giác “đã lưu”

Trong Play Mode, nhiều thay đổi đối tượng runtime không được giữ lại khi trở về Edit Mode. Không coi Undo history Editor là hệ persistence cho tiến trình người chơi; đó là trách nhiệm của savegame runtime. Công cụ batch ở mục 5 chủ động **từ chối thao tác trong Play Mode** để tránh người học tưởng rằng sửa Scene khi đang chơi sẽ được ghi bền vững.

## 12. Multi-scene, prefab và thay đổi hàng loạt

Một level có thể mở cùng lúc `Bootstrap.unity`, `World.unity` và `Lighting.unity`. Người dùng chọn một NPC trong World và một trigger trong Lighting; menu batch phải xác định:

1. **Object nào thật sự thuộc selection?** Chỉ sửa đúng đối tượng có component phù hợp.
2. **Object thuộc scene nào?** Ghi Undo cho đúng object; scene của mỗi object có thể cần Save riêng.
3. **Object là Prefab instance hay asset?** Instance cần bảo toàn overrides; Prefab asset không nên được sửa ngoài chủ đích.
4. **Có object từ Prefab Stage không?** Kiểm tra stage và quy trình save; không mặc định stage giống active gameplay scene.
5. **Một thao tác tương đương một Undo step không?** Đừng tạo 50 lệnh Undo rời nếu người dùng bấm một lệnh batch duy nhất.
6. **Có đối tượng read-only hoặc file bị source control khóa không?** Dừng/ghi báo rõ đối tượng lỗi; không tuyên bố toàn bộ batch thành công nếu chỉ một phần được lưu.

Một thay đổi in-memory thành công chưa chắc **file trên đĩa được quyền ghi**. Với source control, scene/prefab/asset có thể cần checkout; nếu Save thất bại, báo lỗi thực tế, không tự xóa metadata hoặc chạy lệnh Git nguy hiểm để “sửa nhanh”.

### Cách hiển thị trạng thái thao tác

Tool nên báo **đúng bốn thông tin**: số object được chọn, số object đã sửa, object bị bỏ qua và việc **Save có được thực hiện hay chưa**. Chẳng hạn:

> “Đã đặt radius=3 cho 5 component trong scene. Undo khả dụng. Thay đổi chưa được lưu xuống đĩa; hãy Save scene sau khi kiểm tra.”

Không dùng thông báo “Đã lưu thành công” chỉ vì `Undo.RecordObjects` chạy mà không ném exception.

## 13. Bài thực hành: công cụ chỉnh bán kính NPC an toàn

**Bối cảnh:** trong một dự án Unity thử nghiệm, scene `EditorUndoLab` có ba NPC. Mỗi NPC gắn `InteractionRadius`. Có Prefab asset `Npc.prefab` gốc với `radius = 2`; trong scene có instance `Npc_A`, `Npc_B` và một GameObject thường `Marker_C`.

**Dữ kiện đầu vào:**

- `Npc.prefab` nguồn: **radius = 2**.
- `Npc_A` trong scene: **radius = 2**, chưa có override.
- `Npc_B` trong scene: **radius = 4**, đã có override riêng.
- `Marker_C` trong scene: **radius = 1**.
- Mục tiêu batch: đặt radius của **ba đối tượng được chọn thành 3**, rồi kiểm tra Undo/Redo và Save/Reload.

### Phần A — tạo Inspector chuẩn

1. Tạo component `InteractionRadius` và custom Inspector ở mục 3. Đặt script runtime ngoài thư mục `Editor`, script Inspector trong `Assets/Editor`.
2. Tạo một Prefab `Npc.prefab` chứa component, radius ban đầu là 2. Tạo `Npc_A` và `Npc_B` từ prefab đó; chỉnh `Npc_B` thành 4 trong Inspector, để lại instance override.
3. Tạo `Marker_C` là GameObject thường, gắn component và radius = 1.
4. Chọn `Npc_A` và `Marker_C`, thử đổi field trong Inspector, Undo/Redo để xác nhận cách SerializedProperty xử lý multi-edit. Khôi phục số liệu đầu vào trước phần B.

### Phần B — batch Undo và prefab overrides

5. Tạo `InteractionRadiusBatchEditor` ở mục 5. Chọn **cả ba đối tượng trong scene** rồi chạy **Tools → Interaction → Set Selected Radius To 3**.
6. Xem Inspector: cả ba phải có radius 3; `Npc_A` và `Npc_B` ghi nhận override so với prefab nguồn 2; Prefab asset `Npc.prefab` vẫn có radius 2.
7. Nhấn **Undo** một lượt (nếu có công cụ Editor khác tạo history xen giữa, chọn đúng nhóm thao tác). Kết quả mong đợi là **Npc_A = 2, Npc_B = 4, Marker_C = 1**.
8. Nhấn Redo, xác nhận cả ba trở lại **3**. Thao tác batch không được thêm/xóa bất ngờ GameObject khác.
9. Kiểm tra tên scene thể hiện **dirty state** sau thay đổi. Lưu scene bằng **File → Save**; **không Apply Prefab override** vì bài này chỉ muốn giữ thay đổi tại instance.
10. Đóng rồi mở lại scene. Kiểm tra cả ba giá trị vẫn 3, Prefab asset nguồn vẫn 2 và các overrides vẫn hợp lệ.

### Phần C — đối chứng cách làm sai

11. Trên **một scene thử riêng**, tạo script menu tạm chỉ gọi `component.SetRadius(3f)` mà bỏ `Undo.RecordObject`. Quan sát khi Undo/Redo hoặc Reload: dữ liệu có thể thiếu lịch sử/dirty như dự kiến. Sau đó xóa script tạm và dùng bản đúng; **không dùng cách này trên scene thật**.
12. Tạo một ScriptableObject asset thử, thay field của nó qua SerializedProperty hoặc `Undo.RecordObject` rồi **Save Project**; xác minh `File → Save scene` không phải cơ chế lưu riêng cho asset đó.
13. Nếu đã quen Prefab Mode, mở `Npc.prefab` trong Prefab Mode và thử đổi source radius, lưu prefab, sau đó so sánh tác động lên instance có/không có override. Hoàn tác hoặc revert để không làm sai dữ kiện gốc của bài.

### Bảng kết quả tự đối chiếu

| Thời điểm | Npc.prefab nguồn | Npc_A | Npc_B | Marker_C |
| --- | ---: | ---: | ---: | ---: |
| **Trước batch** | 2 | 2 | 4 | 1 |
| **Sau batch** | 2 | 3 | 3 | 3 |
| **Sau Undo batch** | 2 | 2 | 4 | 1 |
| **Sau Redo batch** | 2 | 3 | 3 | 3 |
| **Sau Save Scene + Reload** | 2 | 3 | 3 | 3 |

**Đạt yêu cầu khi:** Undo/Redo khôi phục đúng số liệu; scene có dirty state rồi lưu được; Prefab asset không bị sửa ngoài chủ đích; các prefab instance vẫn liên kết với nguồn, override tồn tại; reload scene giữ đúng kết quả. Mọi nhận xét “đã lưu” phải dựa trên lần Save/Reload thật, không chỉ nhìn thay đổi tức thời ở Inspector.

## 14. Ma trận kiểm thử Editor tool

| Ca thử | Tình huống | Kết quả cần đạt |
| --- | --- | --- |
| **A** | Không chọn GameObject nào. | Log cảnh báo; không tạo Undo step giả hoặc dirty scene. |
| **B** | Chọn object không có `InteractionRadius`. | Bỏ qua an toàn, không ném exception. |
| **C** | Chọn 3 object với các radius khác nhau. | Batch đặt tất cả = 3. |
| **D** | Undo sau batch. | Khôi phục giá trị ban đầu của cả ba. |
| **E** | Redo sau Undo. | Ba giá trị trở lại 3. |
| **F** | Chọn Prefab instance trong scene. | Ghi override, không tự sửa nguồn prefab. |
| **G** | Chọn Prefab asset trong Project. | Tool từ chối/không chỉnh asset trực tiếp. |
| **H** | Đang Play Mode. | Công cụ batch không sửa scene. |
| **I** | Save scene rồi reload. | Thay đổi đã lưu còn nguyên. |
| **J** | Edit ScriptableObject asset. | Undo đúng, và Save Project/asset đúng. |
| **K** | Scene additive khác active scene. | Sửa đúng object; lưu đúng scene chứa object. |
| **L** | File scene read-only hoặc checkout lỗi. | Nêu Save thất bại, không báo “đã lưu”. |
| **M** | Đổi prefab trong Prefab Mode. | Xác định đúng phạm vi source và cơ chế Save của mode. |
| **N** | Unity recompile/domain reload giữa thao tác. | Dữ liệu serialize đã lưu không bị mất; UI state tạm có thể reset. |

Nên test ở **Edit Mode trong Editor** vì đây là công cụ soạn scene/asset. Không cần chạy Unity Player chỉ để kiểm tra nút Undo, vì `UnityEditor` không tồn tại trong Player; nhưng sản phẩm cuối vẫn cần build/test gameplay để biết những giá trị đã lưu được dùng đúng lúc runtime.

## 15. Sai lầm thường gặp

| Hiện tượng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Nhấn Undo không khôi phục radius. | Sửa field trực tiếp mà không RecordObject trước. | Dùng SerializedProperty hoặc `Undo.RecordObject(s)` trước khi đổi. |
| Đổi nhiều object nhưng Undo chỉ khôi phục một. | Chỉ RecordObject cho `target` đầu tiên. | Dùng `targets`/SerializedObject multi-edit hoặc `Undo.RecordObjects`. |
| Thay đổi prefab instance mất sau reload. | Không ghi prefab property modifications hoặc chưa Save scene. | Với direct edit, ghi `RecordPrefabInstancePropertyModifications` rồi Save scene. |
| Chỉnh NPC instance lại đổi toàn bộ prefab nguồn. | Dùng Apply override nhầm phạm vi. | Giữ override ở instance; Apply chỉ khi thay đổi source có chủ đích. |
| Có Undo nhưng mất scene khi đóng Unity. | Chưa Save file `.unity`. | Save đúng scene sau khi review. |
| ScriptableObject đã sửa nhưng Save Scene không giữ được. | Asset và scene được lưu riêng. | Dùng Save Project/`AssetDatabase.SaveAssets` đúng phạm vi. |
| `EditorUtility.SetDirty(component)` mà scene không có dấu thay đổi. | SetDirty không phải đường đáng tin cho scene. | Ưu tiên Undo; nếu không có Undo, MarkSceneDirty đúng scene. |
| Gọi `AssetDatabase.Refresh` rồi tưởng đã save. | Refresh chủ yếu import/đồng bộ database. | Gọi Save đúng loại tài nguyên; Refresh không thay thế. |
| Một click tạo 20 bước Undo khó dùng. | Record từng object/step không nhóm hợp lý. | Batch record trước, đặt group name và collapse đúng phạm vi. |
| Undo tạo GameObject không xóa object mới. | Chỉ `new GameObject`/`AddComponent` bình thường. | Dùng RegisterCreatedObjectUndo/Undo.AddComponent. |
| Tool sửa dữ liệu tạm trong Play Mode rồi thấy mất. | Runtime state không được giữ như Edit Mode. | Chặn tool hoặc có workflow riêng để copy giá trị có chủ đích. |
| Bulk tool save mọi scene đang mở. | Gọi SaveOpenScenes vô điều kiện. | Để user Save, hoặc xác định chính xác scene mục tiêu. |
| OnValidate gây lặp/sửa dữ liệu ngoài ý muốn. | Dùng callback validation để thực hiện action phức tạp. | Chỉ làm kiểm tra nhẹ, chuyển việc lớn vào nút Apply/menu. |
| Scene A dirty nhưng tool chỉ lưu Scene B. | Chỉ dùng active scene dù object thuộc scene additive khác. | Lấy `gameObject.scene` từ mục tiêu và Save đúng scene. |

## 16. Tự kiểm tra kiến thức

1. **Undo**, **dirty state** và **Save** khác nhau ở mục đích nào?
2. Vì sao `serializedObject.ApplyModifiedProperties()` thường là giải pháp tốt hơn sửa field trực tiếp trong Custom Inspector?
3. `Undo.RecordObject` phải gọi **trước hay sau** khi gán field?
4. Khi sửa 20 NPC cùng lúc, dùng API nào để hỗ trợ một thao tác Undo dễ hiểu?
5. Vì sao chỉnh Prefab instance qua direct script cần thêm `PrefabUtility.RecordPrefabInstancePropertyModifications`?
6. Save scene có tự Apply mọi prefab override lên Prefab asset không?
7. `EditorUtility.SetDirty` và `EditorSceneManager.MarkSceneDirty` khác nhau trong trường hợp scene object?
8. `AssetDatabase.SaveAssets` có phải API thay thế Save Scene không?
9. Khi tạo GameObject có Undo và thêm component, những API nào phù hợp?
10. Vì sao không dùng `OnValidate` làm nơi tự Save scene hoặc xây lại hàng trăm object?
11. Nếu có hai scene mở cùng lúc và object cần sửa thuộc scene thứ hai, nên Save scene nào?
12. Sau khi ghi Undo/dirty và thấy giá trị đúng trong Inspector, còn bước nào xác nhận dữ liệu sống qua lần mở Editor sau?

**Gợi ý đối chiếu:**

1. Undo cho phép hoàn tác; dirty báo chưa lưu; Save ghi dữ liệu bền vững vào scene/asset tương ứng.
2. Nó tích hợp serialization, multi-object editing, Undo, dirty và prefab overrides theo quy tắc Unity.
3. **Trước khi sửa** để Unity biết trạng thái cũ.
4. `Undo.RecordObjects` cho tập đối tượng, quản lý group thao tác nếu cần.
5. Direct edits không tự bảo đảm hệ prefab ghi lại giá trị khác biệt so với nguồn như SerializedProperty.
6. **Không.** Save scene giữ overrides ở instance; Apply là thao tác riêng lên nguồn prefab.
7. SetDirty không nên dùng để đánh dấu scene object; MarkSceneDirty báo scene đã đổi nhưng không tự tạo Undo.
8. **Không.** SaveAssets là cho asset; SaveScene là cho scene.
9. `Undo.RegisterCreatedObjectUndo` và `Undo.AddComponent`, thêm `Undo.SetTransformParent` nếu cần đổi parent.
10. OnValidate gọi nhiều lần và có những hạn chế ngữ cảnh/thread; Save hay tạo/xóa hàng loạt cần thao tác Editor có chủ đích.
11. Scene **chứa đối tượng đã đổi**, không mặc định scene active đầu tiên.
12. Save đúng file, reload scene/prefab/asset rồi đối chiếu dữ liệu và trạng thái override.

**Ghi nhớ:** công cụ Unity Editor đáng tin phải biết **đối tượng nào được sửa**, **cách ghi Undo trước khi thay đổi**, **có cần ghi Prefab override không**, và **file scene/asset nào phải lưu**. Ưu tiên `SerializedObject/SerializedProperty` cho Inspector, `Undo.RecordObject(s)` cho thao tác trực tiếp, API Undo chuyên dụng cho thay đổi cấu trúc; dùng dirty marking theo đúng loại dữ liệu và chỉ thông báo “đã lưu” sau khi đã Save/Reload kiểm chứng. Đó là nền tảng để xây công cụ biên tập scene, prefab và dữ liệu gameplay an toàn.
