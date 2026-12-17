# Sử dụng menu command, gizmo và handle phục vụ thiết kế màn chơi

Khi thiết kế màn chơi trong Unity, một level designer thường phải lặp lại ba việc: **tạo đối tượng đúng cấu trúc**, **nhìn được vùng tác động ngay trong Scene view** và **chỉnh vị trí/kích thước trực quan**. Nếu mọi điểm spawn, vùng cảnh báo, đường tuần tra hoặc vị trí camera đều phải nhập các con số thủ công ở Inspector, nhóm dễ đặt nhầm tọa độ, làm sai Prefab và tốn thời gian căn chỉnh.

Unity cung cấp ba công cụ bổ trợ nhau: **menu command** để thực hiện thao tác lặp lại, **Gizmos** để *hiển thị* dữ liệu thiết kế và **Handles** để *chỉnh sửa* dữ liệu đó trong Scene view. Kết hợp đúng còn phải quan tâm tới **Undo/Redo**, **Prefab overrides**, phạm vi **Editor-only** và việc công cụ không làm thay đổi trò chơi khi build.

Bài thuộc chương **Công cụ Editor** của **GAME_UNITY**, hỗ trợ phát triển và phát hành trò chơi bằng Unity: tổ chức Scene, GameObject/Prefab, viết C#/MonoBehaviour, cấu hình vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ xây một bộ công cụ nhỏ để đặt **vùng spawn/quy hoạch encounter** trên mặt phẳng XZ: tạo marker bằng menu, vẽ vùng bằng Gizmo, kéo tâm và bán kính bằng Handle, rồi kiểm Undo và Prefab.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt vai trò của `MenuItem`, `MenuCommand`, `Gizmos`, `Handles` và `CustomEditor.OnSceneGUI`.
- Tạo lệnh trong menu **Tools** và menu chuột phải **GameObject/Hierarchy**; bật/tắt lệnh bằng **validation function**.
- Nhận biết vị trí mã `UnityEditor` phải nằm trong **Editor-only assembly**, tránh lỗi khi build Player.
- Dùng `OnDrawGizmos` và `OnDrawGizmosSelected` để vẽ vùng spawn, bán kính và hướng mà không tạo Mesh/Collider thật.
- Chỉnh một điểm bằng `Handles.PositionHandle` và kích thước bằng `Handles.RadiusHandle`; chuyển đúng giữa world/local space.
- Ghi thay đổi bằng `Undo.RecordObject`, `Undo.RegisterCreatedObjectUndo`, `Undo.AddComponent` và lưu **Prefab instance modifications**.
- Phân biệt thay đổi **Scene instance**, **Prefab Asset** và kết quả **runtime Play Mode**.
- Kiểm thử tương tác chuột, Selection, Gizmos toggle, Undo/Redo, reload Scene, Prefab và lỗi compile/build.
- Mở rộng bộ công cụ sang waypoint, vùng AI, checkpoint, trigger, camera và snap theo grid mà không trộn editor visualization với gameplay.

## 2. Bản đồ kiến trúc: ba công cụ, ba trách nhiệm

| Công cụ | Trách nhiệm | Ví dụ ở bài học | Có chỉnh dữ liệu không? |
| --- | --- | --- | --- |
| **Menu command** | Thao tác rời rạc khi người dùng chọn lệnh. | Tạo `AreaMarker`, snap marker vào lưới. | **Có**, nên hỗ trợ Undo. |
| **Gizmo** | Vẽ thông tin phụ trợ trong Scene view. | Vòng dây bán kính và đường nối gốc–tâm spawn. | **Không**, chỉ vẽ. |
| **Handle** | Tạo điều khiển trực tiếp trong Scene view. | Kéo tâm spawn và thay đổi bán kính. | **Có**, nên hỗ trợ Undo/Prefab. |
| **Custom Inspector** | Hiển thị/chỉnh các thuộc tính trong Inspector. | Nhập tọa độ local và radius bằng số. | Có, dùng serialization/Undo đúng chuẩn. |
| **Runtime component** | Sở hữu dữ liệu có ích cho gameplay. | `LevelAreaMarker` giữ tọa độ tâm, bán kính. | Dữ liệu có trong build nếu scene/prefab chứa component. |

```mermaid
flowchart TD
    A["Level designer"]
    M["MenuItem / MenuCommand<br/>tạo và snap marker"]
    H["Scene Handles<br/>kéo tâm/bán kính"]
    G["Gizmos<br/>hiển thị vùng"]
    D["LevelAreaMarker<br/>dữ liệu serialized runtime"]
    U["Undo + Prefab overrides<br/>ghi thay đổi editor an toàn"]
    P["Gameplay systems<br/>spawner / encounter / AI"]
    A --> M --> U --> D
    A --> H --> U
    D --> G
    D --> P
```

**Ranh giới cốt lõi:** `OnDrawGizmos` không phải nơi để tạo enemy, thay đổi Scene hoặc lưu asset. `OnSceneGUI` không nên chạy một hệ mô phỏng gameplay. Menu command chỉ chạy **khi người dùng thực hiện lệnh**, không được tự sinh hàng trăm GameObject trong quá trình Unity import hoặc domain reload.

## 3. Đặt mã đúng assembly để build không bị lỗi

Hai namespace cần tách:

- `UnityEngine`: Component dữ liệu, MonoBehaviour, Vector3, Color, Transform, Gizmos; có thể dùng trong runtime/build.
- `UnityEditor`: `MenuItem`, `Editor`, `Handles`, `Undo`, `PrefabUtility`, `Selection`; **không có trong Player runtime**.

Tổ chức ví dụ:

```text
Assets/
├── Scripts/
│   └── LevelDesign/
│       └── LevelAreaMarker.cs                <- UnityEngine runtime
└── Editor/
    └── LevelDesign/
        ├── LevelDesignMenu.cs               <- UnityEditor, MenuItem
        └── LevelAreaMarkerEditor.cs          <- UnityEditor, Handles
```

Với dự án dùng **Assembly Definition (.asmdef)**, cần tạo assembly có **Include Platforms = Editor** hoặc giới hạn tương đương, tham chiếu tới assembly chứa `LevelAreaMarker`. Thư mục tên `Editor` là cách phổ biến để Unity phân tách script Editor trong hệ assembly mặc định; **khi dùng asmdef, phải kiểm lại ranh giới assembly** thay vì chỉ tin tên folder.

**Không dùng `#if UNITY_EDITOR` để che toàn bộ lỗi kiến trúc rồi để code công cụ nằm lẫn trong runtime script.** Conditional compilation hữu ích cho phần rất nhỏ cần tách, nhưng công cụ thiết kế màn chơi thường nên là file/assembly Editor riêng để người khác không vô tình tham chiếu ngược từ gameplay.

Trong bài thực hành:

- `LevelAreaMarker.cs` **không có** `using UnityEditor;`.
- `LevelDesignMenu.cs` và `LevelAreaMarkerEditor.cs` **chỉ** biên dịch cho Editor.
- Dữ liệu `localCenter` và `spawnRadius` được serialize trên Scene/Prefab, để hệ spawner runtime có thể đọc khi cần.

## 4. Menu command: tạo thao tác có chủ đích

### 4.1. `MenuItem` là gì?

Đặt `[MenuItem("Tools/Level Design/Some Action")]` trước một **static method** trong assembly Editor. Unity thêm lệnh vào menu và gọi method khi người dùng chọn. Đường dẫn menu là chuỗi có các phân đoạn ngăn bởi dấu `/`.

```csharp
using UnityEditor;
using UnityEngine;

public static class SimpleLevelCommand
{
    [MenuItem("Tools/Level Design/Log Selection")]
    private static void LogSelection()
    {
        GameObject selected = Selection.activeGameObject;
        Debug.Log(selected != null
            ? "Selected: " + selected.name
            : "No GameObject selected.");
    }
}
```

Đây chỉ là ví dụ tối thiểu. Trong bài lab, ta thay thao tác log bằng **tạo marker** và **snap tọa độ có Undo**.

### 4.2. Validation: không cho chạy lệnh sai ngữ cảnh

`MenuItem` có overload nhận `isValidateFunction`:

```csharp
[MenuItem("Tools/Level Design/Example Action", false, 110)]
private static void Execute() { /* thay đổi Scene */ }

[MenuItem("Tools/Level Design/Example Action", true)]
private static bool Validate()
{
    return Selection.activeGameObject != null;
}
```

**Hai attribute phải có cùng đường dẫn menu**. Hàm validation trả `true` thì lệnh khả dụng; trả `false` thì lệnh bị vô hiệu hóa. `priority` dùng để sắp xếp **lệnh thực thi**, không có ý nghĩa cho validation. Chọn priority theo nhóm menu; giá trị cách nhau đủ có thể tạo separator.

**Đừng làm việc nặng trong Validate.** Unity có thể gọi hàm nhiều lần khi cập nhật menu; tránh tìm toàn bộ asset, quét Scene hàng chục nghìn object hoặc ghi file trong hàm này.

### 4.3. Context menu và phím tắt

`MenuItem` có thể đặt dưới `GameObject/...` để xuất hiện trong menu GameObject và ngữ cảnh Hierarchy. Hàm có thể nhận tham số `MenuCommand` để biết đối tượng ngữ cảnh, ví dụ GameObject cha khi bấm chuột phải vào một item trong Hierarchy.

Quy tắc hotkey (tùy Editor/version và shortcut profile):

| Ký hiệu trong đường dẫn | Ý nghĩa phổ biến |
| --- | --- |
| `%` | Ctrl trên Windows/Linux; Cmd trên macOS. |
| `#` | Shift. |
| `&` | Alt/Option. |
| `_g` sau dấu cách | Phím G không có modifier. |

Ví dụ `"Tools/Level Design/Snap Selected %&g"` gợi tổ hợp Ctrl/Cmd+Alt+G. **Phải có dấu cách trước chuỗi hotkey**. Tránh trùng shortcut có sẵn và cân nhắc dùng **Shortcut Manager** cho công cụ đội ngũ khi dự án lớn; không hardcode phím gây xung đột editor toàn dự án.

## 5. Gizmos: hiển thị vị trí và vùng mà không chỉnh gameplay

Hai callback MonoBehaviour thường dùng:

| Callback | Khi nào vẽ? | Ví dụ nên dùng |
| --- | --- | --- |
| `OnDrawGizmos` | Vẽ gizmo khi GameObject/Component ở trạng thái được Unity xét, thường cả khi không selected nếu Gizmos bật. | Spawn point, đường dẫn hoặc vùng cần nhìn toàn cảnh. |
| `OnDrawGizmosSelected` | Vẽ gizmo khi GameObject đang được chọn. | Chi tiết bán kính, hướng cone, vùng lỗi chỉ cần xem lúc chỉnh. |

`Gizmos.DrawWireSphere`, `DrawWireCube`, `DrawLine`, `DrawRay` và `Gizmos.color` giúp mô tả không gian. Hình vẽ Gizmo **không tự tạo Collider, không ảnh hưởng Physics và không xuất hiện trong ảnh render của game build**. Cửa sổ Game view trong Editor có thể có nút **Gizmos** để hiển thị lớp hỗ trợ, nhưng đó không phải một phần của nội dung gameplay đã render cho người chơi.

### 5.1. World space hay local space?

Nếu marker là con của một Prefab, Transform cha có thể dịch/chuyển hướng. Tọa độ spawn nên được lưu theo **local space** để nó đi theo Prefab:

\[
\text{worldCenter}=\text{TransformPoint}(\text{localCenter}).
\]

Ngược lại, khi kéo Handle ở Scene view ta nhận **world position**, rồi đổi về local để serialize:

\[
\text{localCenter}=\text{InverseTransformPoint}(\text{worldCenter}).
\]

Với bán kính có ý nghĩa **đơn vị thế giới**, ví dụ “enemy không spawn xa hơn 3 m”, cần vẽ hình cầu bằng world coordinates để **scale không đều của parent** không bóp bán kính thành ellipsoid. Bài lab sẽ lưu bán kính theo **world units** và dùng `Gizmos.matrix = Matrix4x4.identity` khi vẽ.

### 5.2. Những lỗi Gizmo phổ biến

- Quên bật **Gizmos** trong Scene view; hoặc Component bị collapse trong Inspector với tùy chọn Auto-hide gizmos của Editor.
- Đặt màu rồi không hoàn nguyên `Gizmos.color`/`Gizmos.matrix`, khiến phần vẽ sau có trạng thái không mong muốn.
- Duyệt toàn bộ kẻ địch/điểm trên Scene trong `OnDrawGizmos` mỗi repaint, làm Editor giật.
- Dùng `OnDrawGizmos` để thay đổi Transform; khi Scene view repaint, trạng thái Scene biến đổi ngoài ý người dùng.
- Cho rằng `DrawWireSphere` tự biến thành vùng trigger vật lý.

## 6. Thực hành phần A — Component dữ liệu `LevelAreaMarker.cs`

Tạo `Assets/Scripts/LevelDesign/LevelAreaMarker.cs` với nội dung:

```csharp
using UnityEngine;

[DisallowMultipleComponent]
public sealed class LevelAreaMarker : MonoBehaviour
{
    [SerializeField]
    private Vector3 localCenter = Vector3.zero;

    [SerializeField, Min(0.25f)]
    private float spawnRadius = 2.5f;

    [SerializeField]
    private Color previewColor =
        new Color(0.2f, 0.9f, 0.6f, 1f);

    [SerializeField]
    private bool showAlways = true;

    public Vector3 LocalCenter
    {
        get => localCenter;
        set => localCenter = value;
    }

    // Bán kính tính theo world units, không theo local scale.
    public float SpawnRadius
    {
        get => spawnRadius;
        set => spawnRadius = Mathf.Max(0.25f, value);
    }

    public Vector3 WorldCenter =>
        transform.TransformPoint(localCenter);

    private void OnValidate()
    {
        spawnRadius = Mathf.Max(0.25f, spawnRadius);
    }

    private void DrawPreview()
    {
        Color oldColor = Gizmos.color;
        Matrix4x4 oldMatrix = Gizmos.matrix;

        // Dữ liệu WorldCenter và SpawnRadius đang ở world space.
        Gizmos.matrix = Matrix4x4.identity;
        Gizmos.color = previewColor;
        Gizmos.DrawWireSphere(WorldCenter, spawnRadius);
        Gizmos.DrawLine(transform.position, WorldCenter);
        Gizmos.DrawSphere(WorldCenter, 0.10f);

        Gizmos.color = oldColor;
        Gizmos.matrix = oldMatrix;
    }

    private void OnDrawGizmos()
    {
        if (showAlways)
            DrawPreview();
    }

    private void OnDrawGizmosSelected()
    {
        if (!showAlways)
            DrawPreview();
    }
}
```

**Lý do thiết kế:**

- `localCenter` là offset từ gốc marker; khi di chuyển hoặc xoay marker, vùng spawn đi theo đúng vị trí tương đối.
- `SpawnRadius` có setter kẹp giá trị tối thiểu 0,25, `OnValidate` kiểm lại khi chỉnh serialized field trong Inspector.
- Dữ liệu này **không sử dụng UnityEditor** nên có thể dùng trong bản build: một hệ spawner có thể đọc `WorldCenter` và `SpawnRadius`.
- Hai callback Gizmos chỉ vẽ, không tạo GameObject hay gây side effect trong Scene.
- `Gizmos.matrix` được khôi phục; parent scale không làm thay đổi bán kính hiển thị tính bằng đơn vị thế giới.
- `showAlways = false` làm vòng chỉ xuất hiện khi marker được chọn; hữu ích khi Scene có hàng trăm marker.

**Không đọc `WorldCenter` để spawn bằng mọi giá.** Đối với game có mặt đất không phẳng, một điểm được chọn trong bán kính hình cầu còn phải được kiểm NavMesh/Physics.Raycast/điểm đi được. Marker chỉ mô tả **vùng ứng viên**, không tự bảo đảm vị trí spawn hợp lệ.

## 7. Thực hành phần B — Menu tạo marker và snap có Undo

Tạo file `Assets/Editor/LevelDesign/LevelDesignMenu.cs`. File này chỉ dùng trong Editor:

```csharp
using UnityEditor;
using UnityEngine;

public static class LevelDesignMenu
{
    private const string CreatePath =
        "GameObject/Level Design/Create Area Marker";

    private const string SnapPath =
        "Tools/Level Design/Snap Selected Marker To 1m Grid";

    [MenuItem(CreatePath, false, 10)]
    private static void CreateAreaMarker(MenuCommand command)
    {
        GameObject markerObject = new GameObject("Area Marker");

        // Undo của object vừa tạo: Ctrl/Cmd+Z sẽ xóa nó.
        Undo.RegisterCreatedObjectUndo(
            markerObject, "Create Area Marker");

        Undo.AddComponent<LevelAreaMarker>(markerObject);

        // Nếu được gọi từ menu ngữ cảnh của Hierarchy,
        // đặt marker dưới object mà người dùng chọn.
        GameObject parent = command.context as GameObject;
        if (parent != null &&
            parent.scene.IsValid() &&
            !EditorUtility.IsPersistent(parent))
        {
            GameObjectUtility.SetParentAndAlign(
                markerObject, parent);
        }

        Selection.activeGameObject = markerObject;
        EditorGUIUtility.PingObject(markerObject);
    }

    [MenuItem(SnapPath, false, 110)]
    private static void SnapSelectedMarker()
    {
        Transform selected = Selection.activeTransform;
        if (selected == null)
            return;

        // 3D XZ: snap X và Z, giữ nguyên độ cao Y.
        Vector3 world = selected.position;
        Vector3 snapped = new Vector3(
            Mathf.Round(world.x),
            world.y,
            Mathf.Round(world.z));

        if ((world - snapped).sqrMagnitude < 0.000001f)
            return;

        Undo.RecordObject(
            selected, "Snap Area Marker To Grid");
        selected.position = snapped;

        // Giữ thay đổi trên instance của Prefab khi save Scene.
        PrefabUtility.RecordPrefabInstancePropertyModifications(
            selected);
    }

    [MenuItem(SnapPath, true)]
    private static bool CanSnapMarker()
    {
        GameObject selected = Selection.activeGameObject;
        return selected != null &&
               selected.scene.IsValid() &&
               !EditorUtility.IsPersistent(selected) &&
               selected.GetComponent<LevelAreaMarker>() != null;
    }
}
```

### 7.1. Lệnh Create có hai ngữ cảnh

1. Trong Hierarchy, bấm chuột phải một GameObject thuộc Scene rồi chọn **Level Design > Create Area Marker**. Nếu `MenuCommand.context` là GameObject đó, marker mới được đặt làm con.
2. Từ menu **GameObject > Level Design > Create Area Marker**, ngữ cảnh có thể không có parent thích hợp; marker được tạo ở root Scene đang hoạt động.

`GameObjectUtility.SetParentAndAlign` hỗ trợ hành vi parent/alignment theo kiểu editor. Khi tạo **một GameObject mới**, `Undo.RegisterCreatedObjectUndo` ghi lại việc tạo; `Undo.AddComponent` cũng đi qua hệ Undo. Nếu phải **chuyển parent của một object đã tồn tại**, cần dùng `Undo.SetTransformParent` thay vì `transform.SetParent` để ghi lại thay đổi.

### 7.2. Lệnh Snap có validation

Chọn `Area Marker` rồi chạy **Tools > Level Design > Snap Selected Marker To 1m Grid**:

- Với vị trí world `(2.4, 0, 3.7)`, kết quả là `(2, 0, 4)`.
- Với vị trí world `(-1.6, 2, 0.2)`, kết quả là `(-2, 2, 0)`.
- Nếu chọn Camera không có `LevelAreaMarker` hoặc chọn một Prefab Asset trong Project, mục Snap bị disabled.
- `Ctrl/Cmd+Z` phải hoàn nguyên tọa độ trước snap; `Ctrl/Cmd+Y` hoặc Undo > Redo làm lại theo shortcut hệ điều hành/editor.

**Snap ở ví dụ áp dụng lên gốc Transform, không phải `WorldCenter` của vùng spawn.** Khi `localCenter` khác zero, tâm vòng sẽ ở vị trí khác lưới. Đây là quyết định có chủ đích: muốn snap **tâm spawn**, cần sửa `LocalCenter`, ghi Undo trên **Component marker** (không phải Transform), rồi gọi `PrefabUtility.RecordPrefabInstancePropertyModifications(marker)`. Không nhầm đối tượng được sửa với đối tượng được `Undo.RecordObject`.

**Giới hạn:** đây là lưới **thế giới 1 m**, không tự khớp Tilemap/Grid layout và không tự tránh vật cản. Nếu game dùng 2D XY, hãy snap **X/Y** và giữ Z theo sorting plane. Nếu dùng grid xoay/scale, chuyển vào local coordinates của Grid trước khi làm tròn rồi chuyển lại về world.

## 8. Handles: biến dữ liệu thành tay nắm trực quan

Handles thuộc namespace **`UnityEditor`** và thường được gọi trong **`Editor.OnSceneGUI()`** của Custom Editor. Chúng khác Gizmos ở chỗ có thể xử lý tương tác chuột và trả về giá trị đã đổi.

| API | Tác dụng | Đầu ra cần dùng |
| --- | --- | --- |
| `Handles.PositionHandle(position, rotation)` | Tay nắm di chuyển giống công cụ Move. | `Vector3` world position mới. |
| `Handles.RadiusHandle(rotation, center, radius)` | Tay nắm thay bán kính. | `float` radius mới. |
| `Handles.RotationHandle` | Kéo xoay một hướng/trục. | `Quaternion` mới. |
| `Handles.ScaleHandle` | Kéo tỉ lệ. | `Vector3` scale mới. |
| `Handles.DrawWireDisc` | Vẽ đường tròn trong Scene. | Không tự tạo Collider. |
| `Handles.Label` | Nhãn 3D cho designer. | Không sửa object. |
| `HandleUtility.GetHandleSize(position)` | Tính kích thước tay nắm gần ổn định trên màn hình theo khoảng cách camera. | Dùng cho custom button/slider handles. |

### 8.1. Tại sao cần `BeginChangeCheck`?

`OnSceneGUI` được gọi nhiều lần qua chu kỳ input/layout/repaint. Nếu mỗi lần gọi Handle đều set field và mark Scene dirty, công cụ có thể tạo Undo thừa và chậm Editor.

Mẫu an toàn:

```csharp
EditorGUI.BeginChangeCheck();
Vector3 moved = Handles.PositionHandle(
    currentWorldPosition, Quaternion.identity);

if (EditorGUI.EndChangeCheck())
{
    Undo.RecordObject(componentToEdit, "Move Marker Center");
    // Chỉ lúc người dùng thực sự đổi handle:
    // componentToEdit.LocalCenter = transform.InverseTransformPoint(moved);
    // RecordPrefabInstancePropertyModifications(componentToEdit);
}
```

**Ghi Undo trước khi thay đổi** đối tượng. Lưu ý `Undo.RecordObject(marker)` và `Undo.RecordObject(marker.transform)` là **hai mục tiêu khác nhau**: nếu thay field trên Component thì record Component, nếu thay Transform thì record Transform.

## 9. Thực hành phần C — `LevelAreaMarkerEditor.cs`

Tạo `Assets/Editor/LevelDesign/LevelAreaMarkerEditor.cs`:

```csharp
using UnityEditor;
using UnityEngine;

[CustomEditor(typeof(LevelAreaMarker))]
public sealed class LevelAreaMarkerEditor : Editor
{
    public override void OnInspectorGUI()
    {
        DrawDefaultInspector();

        LevelAreaMarker marker = (LevelAreaMarker)target;
        EditorGUILayout.Space();
        EditorGUILayout.LabelField(
            "World Spawn Center",
            marker.WorldCenter.ToString("F2"));

        EditorGUILayout.HelpBox(
            "Chọn object trong Scene để kéo tâm và bán kính. " +
            "Bán kính tính theo world units.",
            MessageType.Info);
    }

    private void OnSceneGUI()
    {
        LevelAreaMarker marker = (LevelAreaMarker)target;
        if (marker == null || Application.isPlaying)
            return; // Demo chỉ cho sửa level khi không Play.

        Vector3 center = marker.WorldCenter;
        float radius = marker.SpawnRadius;
        Color previousColor = Handles.color;

        Handles.color = Color.cyan;
        Handles.DrawDottedLine(
            marker.transform.position, center, 3f);
        Handles.Label(
            center + Vector3.up * (radius + 0.25f),
            marker.name + " | r=" + radius.ToString("F2"));

        EditorGUI.BeginChangeCheck();

        Vector3 movedCenter = Handles.PositionHandle(
            center, Quaternion.identity);
        float changedRadius = Handles.RadiusHandle(
            Quaternion.identity, movedCenter, radius);

        if (EditorGUI.EndChangeCheck())
        {
            // Ghi Undo trên Component chứa serialized fields.
            Undo.RecordObject(
                marker, "Edit Area Marker Shape");

            marker.LocalCenter =
                marker.transform.InverseTransformPoint(movedCenter);
            marker.SpawnRadius = changedRadius;

            // Hỗ trợ Prefab instance overrides.
            PrefabUtility.RecordPrefabInstancePropertyModifications(
                marker);
        }

        Handles.color = previousColor;
    }
}
```

### 9.1. Thao tác và kết quả dự kiến

1. Chọn marker trong **Hierarchy**.
2. Ở Scene view, tìm **PositionHandle** tại tâm vùng spawn và các tay nắm **RadiusHandle** quanh vòng tròn.
3. Kéo tâm sang một bên. Inspector phải cập nhật `Local Center`; Gizmo dịch cùng điểm mới.
4. Kéo vòng radius. `Spawn Radius` thay đổi, hình cầu dây thay đổi tương ứng.
5. Bấm Undo/Redo, kiểm cả Inspector và Gizmo quay về đúng giá trị.
6. Di chuyển hoặc xoay **Transform của marker** bằng công cụ Unity. `WorldCenter` phải đi theo Transform, trong khi `LocalCenter` giữ ý nghĩa tương đối.
7. Đặt marker thành Prefab instance, kéo Handle rồi Save Scene/reopen. Giá trị override phải được giữ, không tự trở về Prefab source.

### 9.2. World/local transform và bán kính

Ta tính:

```csharp
// Component runtime:
Vector3 worldCenter = transform.TransformPoint(localCenter);

// Custom Editor sau khi Handle trả world value:
Vector3 newLocalCenter =
    transform.InverseTransformPoint(newWorldCenter);
```

Giả sử marker tại `(10, 0, 4)`, không quay/scale, `LocalCenter = (2, 0, -1)`. Khi đó `WorldCenter = (12, 0, 3)`. Nếu kéo world center tới `(13, 0, 5)`, local offset trở thành `(3, 0, 1)`. Nếu marker có parent xoay, vẫn dùng **TransformPoint/InverseTransformPoint** thay vì cộng/trừ vector bằng tay.

**Radius là world units, không bị local scale nhân thêm** trong hình vẽ `Gizmos.DrawWireSphere`. Với một marker có Transform scale khác 1, tay nắm center chuyển đổi đúng nhờ TransformPoint, còn giá trị radius vẫn là bán kính world. Đảm bảo hệ gameplay dùng cùng quy ước; nếu spawner lấy radius làm local units, vùng spawn thực sẽ không khớp Gizmo.

### 9.3. Vì sao phải ghi Prefab overrides?

Khi người thiết kế kéo Handle trên **Prefab instance ở Scene**, Unity cần biết field nào khác nguồn Prefab. Mẫu sửa trực tiếp property:

```csharp
Undo.RecordObject(marker, "Edit Area Marker Shape");
marker.SpawnRadius = updatedRadius;
PrefabUtility.RecordPrefabInstancePropertyModifications(marker);
```

`Undo.RecordObject` hỗ trợ lịch sử Undo; `PrefabUtility.RecordPrefabInstancePropertyModifications` hỗ trợ lưu thay đổi của Prefab instance. Cách khác thường **được Unity khuyến nghị** là chỉnh qua `SerializedObject`/`SerializedProperty` với `ApplyModifiedProperties()`, tự tích hợp Undo và Prefab overrides theo cơ chế serialization; thích hợp khi làm Inspector/tool phức tạp.

**Không dùng `EditorUtility.SetDirty(marker)` như cách thay thế cho Undo/Prefab override trong chỉnh sửa Scene.** API đó có vai trò riêng (đặc biệt asset), không tự giải quyết hành vi Undo. Không nên tự gọi `EditorSceneManager.SaveScene` mỗi lần người dùng kéo một Handle; để người dùng chủ động Save Scene và kiểm được dấu thay đổi.

## 10. Làm công cụ chuyên nghiệp hơn: an toàn và hiệu quả

### 10.1. Kiểm dữ liệu đầu vào

- Field radius dùng `[Min]`, nhưng khi đọc dữ liệu từ Inspector/serialization hoặc tool khác, `OnValidate`/setter vẫn cần kiểm.
- Nếu tạo nhiều marker, nên có **ID ổn định do level design quy định** khi gameplay cần tham chiếu; **không dùng `GetInstanceID()` làm ID save-game**.
- Nếu một spawn area phải nằm trong vùng đi được, kiểm **NavMesh/Physics overlap hoặc graph navigation** bằng bước validate riêng; Gizmo xanh không đồng nghĩa vùng an toàn.
- Nếu lệnh có nguy cơ xóa hàng trăm object hoặc sửa asset, cần **preview, xác nhận và Undo** hoặc phương án backup trước khi thực hiện.
- Không hardcode vị trí spawn theo world origin khi Scene dùng additive loading/multiple roots; dùng Transform/Scene context phù hợp.

### 10.2. Không lấy quyền điều khiển Scene view vô cớ

Handle tương tác có thể ảnh hưởng việc chọn GameObject, Camera orbit hoặc snapping. Cần:

1. Đặt custom Handle **chỉ khi component được chọn** (như `OnSceneGUI` của `CustomEditor`).
2. Không gọi `HandleUtility.AddDefaultControl` để chặn mọi click Scene view trừ khi tool thật sự cần chiếm input.
3. Với custom input, phân biệt `EventType.Layout`, `MouseDown`, `MouseDrag` và `Repaint`, kiểm control ID/hot control theo mẫu Unity thay vì tự nuốt `Event.current.Use()` vô điều kiện.
4. Đảm bảo Edit Mode vs Play Mode có luật rõ ràng; bài lab không cho kéo marker khi đang Play.
5. Không sửa Transform trong callback Gizmo hoặc mỗi `Repaint` của Scene.

### 10.3. Multi-selection

Custom Editor của bài chỉ xử lý **một marker đang chọn**. Nếu thêm `[CanEditMultipleObjects]`, không chỉ thêm attribute rồi dùng `(LevelAreaMarker)target`: cần xử lý **`targets`**, Undo nhiều object, mixed values (`SerializedProperty.hasMultipleDifferentValues`) và chính sách khi kéo Handle chung.

Một lựa chọn phù hợp cho công cụ level design là:

- **Inspector multi-edit** dùng `SerializedObject/SerializedProperty`.
- **Scene Handle** chỉ cho một marker (hoặc hiện cảnh báo khi chọn nhiều) để tránh ghi sai tọa độ cho nhiều object.

Nếu tạo tool “dịch tất cả marker đang chọn”, cần ghi Undo cho từng **Component hoặc Transform** được sửa; với hierarchy cha–con, tránh dịch đôi vì biến đổi parent làm thay đổi world coordinate của child.

### 10.4. SceneView overlays và event hook

Khi công cụ cần bảng nút nổi trên Scene view thay vì một Handle gắn với object, có thể dùng:

- `SceneView.duringSceneGui`: subscribe callback khi Scene view xử lý OnGUI.
- `Handles.BeginGUI()`/`Handles.EndGUI()`: vẽ GUI 2D trên Scene view.
- **Editor Tool/Overlay API** của các bản Unity tương thích: cách mở rộng hiện đại hơn cho workflow chọn tool, toolbar và overlay.

Ví dụ cơ chế đăng ký callback an toàn để tham khảo; **không cần dùng trong bài lab chính**:

```csharp
using UnityEditor;
using UnityEngine;

[InitializeOnLoad]
internal static class LevelSceneHints
{
    static LevelSceneHints()
    {
        // Giảm rủi ro đăng ký trùng trong vòng đời assembly.
        SceneView.duringSceneGui -= DrawHints;
        SceneView.duringSceneGui += DrawHints;
    }

    private static void DrawHints(SceneView sceneView)
    {
        if (Event.current.type != EventType.Repaint)
            return;

        GameObject selected = Selection.activeGameObject;
        if (selected == null ||
            selected.GetComponent<LevelAreaMarker>() == null)
            return;

        Handles.Label(
            selected.transform.position + Vector3.up * 2f,
            "Area marker selected");
    }
}
```

Lưu file trên trong **Editor-only assembly** nếu sử dụng. Với subscription gắn theo vòng đời EditorWindow/EditorTool, cần **unsubscribe ở `OnDisable`** hoặc phương thức tương ứng; tránh callback giữ đối tượng đã bị đóng. Nếu Unity bật chế độ **Enter Play Mode Options** không reload domain, cần kiểm việc subscribe và state còn hợp lệ sau nhiều lần Play.

**Không dùng Scene GUI overlays để lưu bí mật hoặc gửi dữ liệu ngoài dự án.** Công cụ level design nên giữ thao tác rõ ràng, có phạm vi và dễ review trong source control.

## 11. Phạm vi Scene, Prefab và asset: đối tượng nào đang được sửa?

| Ngữ cảnh | Cái gì được sửa | Cần kiểm |
| --- | --- | --- |
| **Scene instance thường** | Component/Transform trên GameObject trong Scene. | Undo/Redo, Scene dirty và Save Scene. |
| **Prefab instance trong Scene** | Property override so với Prefab Asset. | Undo + RecordPrefabInstancePropertyModifications hoặc SerializedProperty. |
| **Prefab Mode/Prefab Stage** | Nội dung Prefab đang mở để sửa. | Lưu Prefab stage đúng cách, không nhầm về Active Scene. |
| **Prefab Asset được chọn ở Project** | Asset template, không phải instance trong Hierarchy. | Menu Snap nên bị disable; không dùng Transform world của asset làm Scene position. |
| **Play Mode** | State trong bản sao runtime của Scene. | Thay đổi có thể bị mất khi rời Play Mode; không dùng để chỉnh sửa level lâu dài trừ workflow được thiết kế riêng. |
| **Scene loaded additive** | Nhiều Scene active/loaded. | Lệnh tạo marker phải biết tạo vào Scene nào; không tự sửa tất cả Scene. |

**Kiểm Save Scene sau thay đổi Handle**, không chỉ nhìn vị trí ngay lúc đang kéo. Một công cụ có thể trông đúng trong Scene view nhưng mất thay đổi sau khi đóng/mở project nếu chưa ghi đúng Prefab modifications hoặc chỉ sửa instance runtime.

### 11.1. Asset path và scene ownership

Không nên “tự động lưu Prefab Asset cho mọi marker” chỉ để tránh designer quên Save. Prefab và Scene có thể chứa nhiều override quan trọng; việc Save đồng loạt không rõ phạm vi dễ khiến thay đổi chưa review được commit nhầm.

Nếu có công cụ tạo hàng loạt marker theo dữ liệu CSV/ScriptableObject, hãy:

- Dùng **AssetDatabase** chỉ trong Editor assembly khi đọc/ghi Asset.
- Có **dry-run/preview**, báo rõ số object thêm/sửa/xóa.
- Tôn trọng Scene đang mở, Prefab Stage và quyền sở hữu Scene của designer.
- Ghi **Undo** cho thao tác Scene; tạo asset bằng API AssetDatabase có xử lý path trùng và rollback khác với Undo Scene.
- Giữ `.meta`/GUID và source control đúng quy trình nhóm.

## 12. Bài kiểm thử thực hành từ tạo đến lưu lại

### 12.1. Dựng một level ngắn

Tạo Scene `LevelDesignToolsLab` với:

| GameObject | Vị trí thử | Vai trò |
| --- | --- | --- |
| **Ground** | Plane ở `(0,0,0)`, Scale đủ cho vùng 20 × 20 world units. | Nền tham chiếu thiết kế. |
| **ArenaRoot** | Empty tại `(3,0,-2)`. | Parent cho encounter. |
| **Area Marker A** | Con của ArenaRoot; radius 2,5. | Vùng spawn quái gần trung tâm. |
| **Area Marker B** | Instance của Prefab marker có sẵn. | Kiểm việc lưu override. |
| **PlayerStart** | Empty ngoài vùng spawn. | Kiểm không spawn trùng vị trí Player. |
| **Main Camera** | Nhìn vùng chơi. | Kiểm bố cục, không liên quan trực tiếp gizmo runtime. |

**Các bước:**

1. Thêm `LevelAreaMarker.cs` vào **Scripts**; thêm hai file `LevelDesignMenu.cs` và `LevelAreaMarkerEditor.cs` vào **Editor**; chờ Unity compile không lỗi.
2. Chuột phải `ArenaRoot` trong Hierarchy → **Level Design > Create Area Marker**. Kiểm marker mới là child, có Component và được select.
3. Trong Scene view, bật **Gizmos**, nhìn vòng bán kính và đường từ Transform gốc đến center.
4. Kéo `PositionHandle`, xem `Local Center` đổi trong Inspector. Kéo `RadiusHandle`, xem `Spawn Radius` đổi.
5. Chọn marker → chạy lệnh **Tools > Level Design > Snap Selected Marker To 1m Grid**; xác nhận **Transform gốc** nằm trên grid XZ, Y giữ nguyên.
6. Undo lần lượt thao tác snap, thay radius, thay center; Redo và so giá trị với bản trước.
7. Đặt `showAlways=false` và bỏ chọn marker: vòng không còn hiển thị; chọn lại thì xuất hiện.
8. Kéo marker vào Project để tạo Prefab, tạo một instance trở lại Scene, chỉnh radius khác với Prefab Asset; Save Scene, đóng/mở lại Scene và kiểm override còn đúng.
9. Vào Play Mode rồi thoát, xác nhận công cụ không làm sinh thêm marker hoặc tự cập nhật dữ liệu ngoài ý muốn.
10. Build Player hoặc kiểm compile target: các file dùng UnityEditor không được nằm trong runtime assembly.

### 12.2. Ma trận kiểm thử

| Ca | Thao tác | Kỳ vọng |
| --- | --- | --- |
| T1 | Mở menu GameObject, không chọn parent. | Tạo marker ở Scene phù hợp, không exception. |
| T2 | Chuột phải ArenaRoot → tạo marker. | Marker làm child, Undo xóa được marker mới. |
| T3 | Chọn Camera → menu Snap. | Lệnh Snap bị vô hiệu do validation. |
| T4 | Chọn marker có position `(2.4,1,3.7)` → Snap. | Position thành `(2,1,4)`. |
| T5 | Undo Snap → Redo. | Quay đúng tọa độ trước và sau snap. |
| T6 | Kéo world center bằng PositionHandle. | Local Center thay đổi đúng theo parent Transform. |
| T7 | Kéo RadiusHandle, nhập radius âm từ Inspector nếu có thể. | Bán kính được kẹp tối thiểu 0,25. |
| T8 | Tắt Gizmos Scene view. | Preview ẩn; serialized data không đổi. |
| T9 | `showAlways=false`, không chọn marker. | Không vẽ vòng; chọn lại mới vẽ. |
| T10 | Kéo Handle trên Prefab instance, Save/reopen Scene. | Prefab override không mất. |
| T11 | Chạy Play rồi thoát. | Các thay đổi level trước Play vẫn giữ, không có side effect Editor tự tạo. |
| T12 | Build Player. | Không có lỗi thiếu namespace UnityEditor trong Player. |
| T13 | Marker nằm dưới Transform cha xoay 90°. | WorldCenter được chuyển đúng, không cộng local offset trực tiếp. |
| T14 | Scene có hàng trăm marker. | Có thể tắt showAlways để giảm quá tải hình và repaint. |

**Điều quan trọng nhất để coi là PASS:** không chỉ “vòng tròn kéo được”, mà còn **Undo/Redo đúng, Prefab override giữ được sau Save/reopen, bản build không chứa Editor API, runtime gameplay không bị sửa ngoài ý muốn**.

## 13. Tối ưu Editor khi màn chơi lớn

Editor là môi trường sản xuất nội dung; performance của Editor **không đồng nhất** với performance của Player. Nhưng tool chậm có thể làm designer mất khả năng thao tác:

| Rủi ro | Vì sao chậm | Cách giảm |
| --- | --- | --- |
| 2.000 marker vẽ Gizmos luôn luôn. | Nhiều callback/vẽ mỗi repaint, khó nhìn Scene. | Chỉ hiện Selected, lọc nhóm, giới hạn preview theo camera. |
| Validate menu quét mọi GameObject. | Unity gọi validation lặp lại. | Chỉ kiểm `Selection.activeGameObject` và Component cần thiết. |
| OnSceneGUI tạo nhiều List/Texture/Material tạm. | Allocation/GC và overhead Scene repaint. | Cache có vòng đời rõ; không dùng AssetDatabase query nặng mỗi frame. |
| Custom handles chiếm mọi sự kiện chuột. | Designer không thể select/orbit, tăng lỗi thao tác. | Chỉ capture control khi cần, xử lý event đúng loại. |
| Tool sửa hàng trăm Transform riêng lẻ. | Undo group lớn, Scene dirty nhiều và có thể ghi sai parent/child. | Batch có preview, Undo group rõ, xử lý selection root trước. |
| Tự Save Scene khi kéo mỗi pixel. | I/O, xung đột source control và dữ liệu bị ghi ngoài chủ đích. | Undo/SerializedProperty, để người dùng save khi xác nhận. |
| Handle thay Renderer/Collider trong Edit Mode liên tục. | Rebuild Physics/culling/lighting hoặc editor cache nặng. | Chỉ cập nhật dữ liệu marker, bake/validate riêng khi thực sự cần. |

### 13.1. Kiểm chi phí bằng công cụ phù hợp

- **Editor Profiler** / Profiler target Editor: tìm code editor script tốn CPU khi Scene view repaint.
- **Profiler trong Play Mode**: đo gameplay thực nếu spawn system dùng dữ liệu marker.
- **Development Build trên thiết bị đích**: đo vật lý/hình ảnh/âm thanh khi gameplay thật; không dùng chi phí Gizmos trong Editor để suy trực tiếp FPS.
- Khi một menu command xử lý nhiều object, có thể ghi số object được sửa và thời gian chạy để so trước/sau, nhưng **không đặt benchmark giả định** rồi coi là kết quả Unity.

Nếu công cụ chỉ được dùng một lần để sắp xếp level, tổng thời gian Editor có thể chấp nhận cao hơn một runtime hệ được gọi mỗi frame. Tuy nhiên, mọi công cụ thao tác hàng loạt vẫn cần **khả năng phục hồi/Undo** trước khi nghĩ tới tối ưu tốc độ.

## 14. Troubleshooting theo lớp

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Không thấy menu Tools/Level Design. | Script compile lỗi, không ở Editor assembly hoặc attribute path sai. | Xem Console, assembly, tên namespace và static method. |
| Menu Snap luôn xám. | Chưa chọn marker Scene instance hoặc validation trả false. | Kiểm `Selection.activeGameObject`, `GetComponent` và `scene.IsValid()`. |
| Bấm menu từ Project không có parent. | `MenuCommand.context` không phải GameObject Scene. | Chấp nhận tạo ở root/đổi menu workflow; không ép parent asset. |
| Bấm Ctrl+Z không xóa marker. | Tạo bằng `new GameObject` mà không `RegisterCreatedObjectUndo`. | Gọi Undo ngay sau tạo object, dùng Undo API cho component/parent. |
| Snap rồi Undo không về vị trí cũ. | Ghi Undo trên Component thay vì Transform. | `Undo.RecordObject(selectedTransform)` trước khi set position. |
| Kéo Handle mà Scene vẫn không báo dirty. | Không ghi Undo/SerializedProperty đúng object. | Kiểm OnSceneGUI và `Undo.RecordObject`. |
| Kéo Prefab instance đúng nhưng reopen mất radius. | Không ghi Prefab instance modifications cho Component đã sửa. | `RecordPrefabInstancePropertyModifications(marker)` hoặc SerializedProperty. |
| Kéo tâm bị lệch khi parent xoay. | Cộng trừ world/local vector thủ công. | `TransformPoint` và `InverseTransformPoint`. |
| Vòng tròn bị méo khi parent scale không đều. | Vẽ Gizmos với local matrix trong khi radius mong là world units. | `Gizmos.matrix = identity` khi vẽ world circle/sphere. |
| Không thấy Gizmo khi không chọn. | Toggle Gizmos tắt, showAlways=false hoặc Auto-hide. | Bật Gizmos, xem script/Inspector. |
| Vòng còn khi object không cần nhìn. | OnDrawGizmos luôn vẽ tất cả. | Dùng `OnDrawGizmosSelected`/showAlways/filter nhóm. |
| Không kéo được RadiusHandle. | Không chọn marker, custom Editor không compile hoặc Scene Tool đang capture input. | Chọn marker, Console, kiểm OnSceneGUI/Tools. |
| Trong Play kéo xong nhưng tắt Play mất dữ liệu. | Play Mode chỉnh instance runtime; hoặc code lab chặn kéo khi Play. | Chỉnh ở Edit Mode, không coi Play Mode là authoring. |
| Build lỗi `UnityEditor not found`. | Editor script bị compile vào Player assembly. | Chuyển file sang Editor-only assembly, kiểm asmdef Include Platforms. |
| Gizmo xuất hiện nhưng vùng spawn thực không khớp. | Gameplay dùng local/world radius khác, không kiểm mặt đất/NavMesh. | Đồng bộ quy ước units và validate điểm spawn runtime. |
| Sửa marker làm Scene render giật. | OnDrawGizmos/OnSceneGUI gọi FindObjects/AssetDatabase liên tục. | Loại việc nặng khỏi callbacks mỗi repaint. |

**Trình tự debug:** **Editor assembly → MenuItem/validation → Selection/context → dữ liệu serialized → Gizmos toggle → Handle interaction → Undo/Prefab overrides → Save/reopen → Player build**. Nếu dữ liệu trong Inspector đúng nhưng vòng hiển thị sai, ưu tiên kiểm **Gizmos.matrix và TransformPoint**, không sửa Prefab hoặc Scene trước.

## 15. Bài tập tự kiểm tra

Các bài độc lập. Hãy tự trả lời trước khi xem phần tự đối chiếu.

### Bài 1 — Công cụ nào?

Level designer muốn (a) tạo 15 điểm spawn có cấu trúc giống nhau, (b) nhìn vùng hoạt động của mỗi điểm dù không chọn, (c) kéo tâm một điểm và tự lưu vào Component. Chọn MenuItem, Gizmo và Handle cho từng việc.

### Bài 2 — Undo đúng object

Trong OnSceneGUI, code đổi `marker.LocalCenter` nhưng chỉ gọi `Undo.RecordObject(marker.transform, ...)`. Undo có chắc khôi phục LocalCenter không? Cần ghi đối tượng nào?

### Bài 3 — Prefab override

Một Prefab instance `AreaMarker` có radius gốc 2,5. Designer kéo RadiusHandle thành 4. Sau khi Save Scene và mở lại, giá trị trở về 2,5. API hoặc cách chỉnh nào cần bổ sung?

### Bài 4 — World và local

Marker ở world `(10,0,4)`, không xoay/scale, `LocalCenter=(2,0,-1)`. WorldCenter bằng bao nhiêu? Nếu kéo world center sang `(13,0,5)` thì LocalCenter mới bằng bao nhiêu?

### Bài 5 — Snap grid

Menu snap X/Z tới số nguyên gần nhất, giữ Y. Một marker world position `(-1.6,2,0.2)` sẽ tới tọa độ nào? Nếu dùng Grid 2D XY, cần thay điều kiện gì?

### Bài 6 — Validation

Tại sao `[MenuItem("Tools/Example", true)]` nên chỉ kiểm Selection và không nên tìm mọi GameObject trong Scene? Hàm đó nên trả về kiểu gì?

### Bài 7 — Gizmo và collider

Designer thấy vòng xanh của Gizmo quanh spawn area và nghĩ enemy sẽ không bao giờ xuất hiện trong tường. Giả định đó đúng không? Cần bổ sung kiểm tra nào cho vị trí spawn thực?

### Bài 8 — Player build

Một file dùng `using UnityEditor;` nằm trong assembly runtime, sau đó Build Android lỗi compile. Nêu hai cách tổ chức code giúp tránh lỗi.

### Bài 9 — Multi-select

Bạn thêm `[CanEditMultipleObjects]` vào `LevelAreaMarkerEditor` nhưng code vẫn lấy `(LevelAreaMarker)target`. Khi chọn 10 marker, thay đổi handle có chắc áp dụng cho tất cả không? Nêu cách triển khai đúng.

### Bài 10 — Editor performance

Một level có 2.000 marker, mỗi OnDrawGizmos gọi `FindObjectsOfType` để dò toàn Scene, sau đó vẽ mọi vòng. Scene view rất chậm. Nêu ít nhất ba thay đổi không ảnh hưởng gameplay.

### Tự đối chiếu

1. **Bài 1:** MenuItem tạo hàng loạt theo lệnh và Undo; OnDrawGizmos hiển thị vùng; Handles trong CustomEditor.OnSceneGUI kéo tâm/bán kính và ghi field.
2. **Bài 2:** Không. Field `LocalCenter` nằm trong **Component marker**, nên dùng `Undo.RecordObject(marker)` trước khi đổi. Transform Undo chỉ xử lý Transform.
3. **Bài 3:** `PrefabUtility.RecordPrefabInstancePropertyModifications(marker)` sau khi sửa trực tiếp, hoặc dùng `SerializedObject/SerializedProperty.ApplyModifiedProperties` cho Undo + overrides.
4. **Bài 4:** WorldCenter = `(12,0,3)`; khi kéo tới `(13,0,5)`, LocalCenter = `(3,0,1)`.
5. **Bài 5:** `(-2,2,0)`. Với 2D XY, snap X/Y và giữ world Z hoặc chuyển qua cell coordinates của Grid thực.
6. **Bài 6:** Validate có thể bị gọi nhiều lần khi Unity cập nhật menu; hàm nên trả **bool** theo điều kiện chọn nhanh, không thực hiện việc nặng hoặc thay Scene.
7. **Bài 7:** Sai. Gizmo không tạo collider/NavMesh. Spawner phải kiểm Physics.Overlap/CheckSphere, Raycast xuống mặt đất, vùng đi được/NavMesh và khoảng cách với Player theo luật.
8. **Bài 8:** Đưa script Editor vào **Assets/Editor** theo hệ assembly mặc định; hoặc tạo **asmdef Editor-only** và đặt tham chiếu runtime → Editor đúng chiều (Editor tham chiếu runtime, không ngược lại).
9. **Bài 9:** Không. `target` chỉ là một target; cần xử lý `targets`, mixed values, Undo từng object hoặc SerializedProperty multi-edit, và chính sách cho Scene handles đa chọn.
10. **Bài 10:** Cache/loại quét Scene trong Gizmo, chỉ vẽ selected hoặc lọc nhóm/zoom, giới hạn preview trong camera, tránh allocation mỗi repaint và profile Editor.

## 16. Checklist và tài liệu tham khảo

- [ ] Runtime component và Editor scripts được tách assembly đúng; không có `UnityEditor` trong Player assembly.
- [ ] Menu command có tên rõ, chỉ thao tác khi người dùng chọn và thực hiện **một công việc có thể dự đoán**.
- [ ] Menu nhạy với Selection dùng validation nhanh, không scan Scene hoặc ghi dữ liệu trong Validate.
- [ ] Tạo GameObject bằng menu có `Undo.RegisterCreatedObjectUndo`; thêm Component/parent bằng API Undo phù hợp.
- [ ] Snap hoặc sửa Transform ghi `Undo.RecordObject(transform)`; sửa serialized field ghi Undo trên **Component**.
- [ ] Gizmos chỉ **vẽ**, không sinh object, không sửa Scene/Prefab khi repaint.
- [ ] Đã quyết định show always/selected, màu, world/local units và khôi phục `Gizmos.color/matrix`.
- [ ] Handles dùng `BeginChangeCheck/EndChangeCheck`, không ghi thay đổi mọi repaint.
- [ ] `PositionHandle` trả world position; dữ liệu local được cập nhật qua `InverseTransformPoint`.
- [ ] Bán kính/thể tích dùng cùng hệ đơn vị cho editor preview và gameplay.
- [ ] Prefab instance changes được ghi bằng `SerializedProperty` hoặc `RecordPrefabInstancePropertyModifications` phù hợp.
- [ ] Custom Editor chỉ xử lý những selection được hỗ trợ; không thêm multi-edit giả.
- [ ] UI custom handle không chặn mọi click/orbit Scene view; không tạo callback Editor bị đăng ký trùng.
- [ ] Đã thử Undo/Redo, Save/reopen Scene, Prefab overrides, Prefab Mode, Play Mode và Player build.
- [ ] Đã đo khi có nhiều gizmos/handles, loại thao tác nặng khỏi callback liên tục.
- [ ] Công cụ hỗ trợ đúng kiểu level (3D XZ hoặc 2D XY) và có validation gameplay khi spawn/trigger thật.

### Tài liệu Unity chính thức

- [Unity Scripting API — MenuItem](https://docs.unity.cn/2023.3/Documentation/ScriptReference/MenuItem.html): menu command, validation, shortcut.
- [Unity Scripting API — MenuItem constructor, priority](https://docs.unity.cn/6000.0/Documentation/ScriptReference/MenuItem-ctor.html).
- [Unity Scripting API — MonoBehaviour.OnDrawGizmos](https://docs.unity3d.com/ja/current/ScriptReference/MonoBehaviour.OnDrawGizmos.html).
- [Unity Scripting API — Handles.PositionHandle](https://docs.unity.cn/6000.0/Documentation/ScriptReference/Handles.PositionHandle.html).
- [Unity Scripting API — Handles.RadiusHandle](https://docs.unity3d.com/kr/6000.0/ScriptReference/Handles.RadiusHandle.html).
- [Unity Scripting API — Undo.RecordObject](https://docs.unity3d.com/ja/current/ScriptReference/Undo.RecordObject.html).
- [Unity Scripting API — PrefabUtility.RecordPrefabInstancePropertyModifications](https://docs.unity3d.com/cn/6000.0/ScriptReference/PrefabUtility.RecordPrefabInstancePropertyModifications.html).
- [Unity Scripting API — SceneView.duringSceneGui](https://docs.unity.cn/6000.0/Documentation/ScriptReference/SceneView-duringSceneGui.html).
- [Unity Scripting API — Handles.BeginGUI](https://docs.unity3d.com/kr/6000.0/ScriptReference/Handles.BeginGUI.html).

**Ghi nhớ:** **Menu command** chuẩn hóa một hành động, **Gizmo** giải thích dữ liệu thiết kế trên màn hình và **Handle** cho phép chỉnh dữ liệu ấy trực tiếp trong Scene view. Ba công cụ chỉ thực sự hữu ích khi **đúng world/local space, Undo/Redo đầy đủ, Prefab overrides không mất và Editor API không lọt vào Player build**.

Trong GAME_UNITY, áp dụng công cụ Editor cho spawn area, checkpoint, trigger, waypoint hoặc camera volume sẽ giúp dựng level nhanh và ít sai hơn. Hãy bắt đầu bằng **dữ liệu runtime nhỏ, hiển thị rõ, chỉnh sửa có Undo, rồi kiểm Save/reopen và build**; sau đó mới mở rộng thành Editor Tool/Overlay phức tạp khi khối lượng thiết kế thật sự cần.
