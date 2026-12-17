# Xây dựng EditorWindow và công cụ thao tác hàng loạt

> **Chương:** Công cụ Editor  
> **Module:** GAME_UNITY — phát triển và phát hành trò chơi bằng Unity: tổ chức scene, GameObject và prefab, lập trình C# với MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Một level có hàng trăm GameObject môi trường. Technical artist muốn thêm tiền tố `ENV_` vào tên đối tượng và tạo `BoxCollider` cho các mesh 3D chưa có Collider. Sửa từng object qua Inspector mất thời gian; tìm–thay bằng một script chạy ngay ở runtime lại không giải quyết được cấu hình scene trước khi phát hành. **EditorWindow** cho phép xây công cụ chạy **trong Unity Editor**, thao tác đồng loạt lên dữ liệu đang biên tập, có giao diện, vùng xem trước và cơ chế **Undo**.

Thách thức lớn nhất của công cụ hàng loạt không phải là vòng lặp `foreach`. Nó là câu hỏi: **đối tượng nào được phép sửa, người dùng có biết điều gì sẽ thay đổi, có thể hủy giữa chừng không, và có thể Undo một lượt hay không?** Bài này xây một cửa sổ xử lý scene an toàn: lấy Selection, lọc asset/prefab ngoài phạm vi, xem trước việc đổi tên và thêm collider, xác nhận, thực thi với thanh tiến độ có thể hủy và hoàn tác khi lỗi.

Công cụ minh họa dành cho **GameObject trong scene thường**, không sửa trực tiếp prefab asset, không chạy trong Prefab Mode hoặc Play Mode. Những bài toán chỉnh texture/importer hay prefab asset có API và quyền sở hữu khác; phần cuối trình bày cách mở rộng mà không dùng lẫn chúng.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt mã **Editor-only** với mã **runtime**, biết vì sao không tham chiếu `UnityEditor` từ assembly được build cho player.
2. Tạo cửa sổ `EditorWindow` bằng `[MenuItem]`, `GetWindow<T>()` và giao diện **IMGUI** qua `OnGUI`.
3. Lấy lựa chọn từ `Selection.gameObjects`, tùy chọn xử lý các child và loại bỏ đối tượng trùng, asset trong Project hoặc scene không hợp lệ.
4. Thiết kế bước **Preview/Dry run** trước khi thay đổi hàng loạt, tránh thao tác ngoài ý muốn.
5. Sử dụng `Undo.RecordObject` khi sửa thuộc tính và `Undo.AddComponent<T>` khi thêm component; gom nhiều sửa đổi thành một nhóm Undo.
6. Hiểu vì sao cần `PrefabUtility.RecordPrefabInstancePropertyModifications` khi sửa trực tiếp thuộc tính của prefab instance.
7. Dùng `EditorUtility.DisplayCancelableProgressBar`, `ClearProgressBar` và rollback khi hủy/lỗi.
8. Xử lý vòng đời `EditorWindow.OnEnable/OnDisable`, `Selection.selectionChanged`, compile/domain reload và dữ liệu preview cũ.
9. Phân biệt thao tác scene object với thao tác asset qua `AssetDatabase`/`AssetImporter`/`SerializedObject`.
10. Kiểm thử chức năng, an toàn dữ liệu, Undo và chi phí xử lý trước khi dùng công cụ trong dự án GAME_UNITY thực tế.

## 2. Editor tool khác MonoBehaviour runtime ở đâu?

| Khía cạnh | `MonoBehaviour` runtime | `EditorWindow` |
| --- | --- | --- |
| Mục đích | Điều khiển hành vi game khi Play hoặc trong player build. | Hỗ trợ thao tác biên tập và pipeline làm nội dung. |
| Vòng đời | `Awake`, `OnEnable`, `Start`, `Update`, `OnDisable`... | `OnEnable`, `OnGUI`, `OnDisable` và các sự kiện Editor. |
| API thông dụng | `UnityEngine`, `SceneManager`, `Rigidbody`... | `UnityEditor`, `Selection`, `Undo`, `AssetDatabase`... |
| Giao diện | Canvas, UI Toolkit runtime hoặc nội dung trong game. | IMGUI hoặc UI Toolkit dành cho Editor. |
| Đầu ra | Thay đổi trạng thái phiên chơi. | Thay đổi dữ liệu scene, prefab, asset và công cụ Editor. |
| Trong bản build | Có thể được biên dịch vào player nếu phù hợp. | **Không** được đưa API `UnityEditor` vào player. |

Với workflow thông dụng, đặt script chỉ dành cho Editor trong thư mục có tên **`Editor`**:

```text
Assets/
├── Game/
│   ├── Runtime/
│   │   └── EnemyMovement.cs
│   └── Editor/
│       └── BatchSceneObjectsWindow.cs
└── Scenes/
    └── ToolLab.unity
```

Unity nhận biết thư mục `Editor` để biên dịch mã Editor-only theo quy tắc assembly của project. Nếu dự án dùng **Assembly Definition (.asmdef)**, cần tách assembly Editor, đặt **Include Platforms = Editor** và tham chiếu đúng các assembly runtime cần thiết. Không chỉ bọc một dòng `using UnityEditor;` bằng `#if UNITY_EDITOR` rồi cho rằng mọi dependency Editor đã được tách đúng.

Mã dưới đây sử dụng IMGUI (`OnGUI`) vì phù hợp một tiện ích nhỏ. Unity còn có **Editor UI Toolkit** với `CreateGUI()` và `VisualElement`; đây là **hai lựa chọn giao diện**, không phải hai cơ chế lưu Undo khác nhau. Dù dùng giao diện nào, việc sửa scene/prefab vẫn phải theo API Editor thích hợp.

## 3. Quy trình một công cụ hàng loạt an toàn

```mermaid
flowchart TD
    A["Người dùng chọn GameObject trong Hierarchy"] --> B["EditorWindow: Preview"]
    B --> C["Lọc: scene đang tải, không phải asset, không Prefab Mode"]
    C --> D["Tạo danh sách thay đổi dự kiến"]
    D --> E{"Người dùng xác nhận?"}
    E -- "Không" --> F["Không ghi gì"]
    E -- "Có" --> G["Kiểm tra preview còn hợp lệ"]
    G --> H["Bắt đầu nhóm Undo"]
    H --> I["Thực thi từng mục + thanh tiến độ"]
    I --> J{"Hủy hoặc có lỗi?"}
    J -- "Có" --> K["Rollback nhóm Undo"]
    J -- "Không" --> L["Gộp thành một bước Undo"]
    K --> M["Clear progress, bỏ preview cũ"]
    L --> M
```

Có bốn tầng bảo vệ:

1. **Phạm vi (scope):** chỉ sửa những GameObject scene mà người dùng thực sự chọn; không âm thầm sửa toàn bộ Project.
2. **Xem trước:** biết bao nhiêu object sẽ đổi tên, bao nhiêu collider sẽ được thêm và đối tượng nào sẽ bị bỏ qua.
3. **Tính nguyên tử ở mức thao tác Editor:** nếu bị hủy giữa lượt, cố gắng rollback nhóm Undo thay vì để lại nửa batch.
4. **Khả năng kiểm chứng:** thử trên scene nhỏ và dùng Undo trước khi chạy với một scene quan trọng.

**Giới hạn của Undo:** Undo xử lý tốt những thay đổi đối tượng Unity được ghi bằng API Undo, nhưng không tự hoàn tác mọi tác động bên ngoài như ghi file trực tiếp, gửi HTTP, xóa file bằng hệ điều hành hay build pipeline. Công cụ này **chỉ** đổi thuộc tính GameObject và thêm component qua API Undo.

## 4. Thiết kế bài thực hành

### 4.1. Hai thao tác mà cửa sổ hỗ trợ

Cửa sổ `Batch Scene Objects` có ba trường:

- **Name prefix:** tiền tố `ENV_`. Chỉ đổi tên đối tượng nếu tên hiện tại **chưa** bắt đầu bằng tiền tố; chạy lại công cụ không thêm `ENV_ENV_`.
- **Include children:** lấy cả Transform con, kể cả child đang inactive; deduplicate nếu người dùng chọn cả parent và child.
- **Add missing BoxCollider:** chỉ áp dụng lên GameObject có `MeshFilter` nhưng **không có bất kỳ `Collider` 3D nào**. Collider mới được chỉnh về local bounds của Mesh nếu có.

Ví dụ một scene:

```text
Environment
├── Rock01               (MeshFilter, MeshRenderer)
├── Wall01               (MeshFilter, MeshRenderer, BoxCollider)
├── Trigger01            (BoxCollider, isTrigger)
└── VFX
    └── SparkAnchor      (không có MeshFilter)

Player                   (ngoài Selection)
```

Nếu chọn `Environment`, bật **Include children**, bật **Add missing BoxCollider**, Preview dự kiến:

| Object | Đổi tên | Thêm BoxCollider? | Giải thích |
| --- | --- | --- | --- |
| `Environment` | `ENV_Environment` | Không | Root không có MeshFilter. |
| `Rock01` | `ENV_Rock01` | Có | Mesh 3D, chưa có Collider. |
| `Wall01` | `ENV_Wall01` | Không | Đã có BoxCollider. |
| `Trigger01` | `ENV_Trigger01` | Không | Đã có Collider; không thêm chồng. |
| `SparkAnchor` | `ENV_SparkAnchor` | Không | Không phải mesh mục tiêu. |
| `Player` | Không | Không | Không thuộc tập được chọn. |

Preview **chỉ mô tả**, không được sửa dữ liệu. Đến khi nhấn Apply mới có các lời gọi `Undo.RecordObject` và `Undo.AddComponent`.

### 4.2. Phạm vi loại trừ

Demo **không** thao tác với:

- Prefab asset được chọn trong Project window (khác với prefab **instance trong scene**);
- GameObject của scene không tải hoặc đối tượng gắn `HideFlags.NotEditable`;
- Nội dung đang ở **Prefab Mode/Prefab Stage**;
- GameObject lúc **Play Mode** hoặc khi Unity đang biên dịch;
- Asset import như texture, audio hay mesh file;
- `Collider2D`: đây là một công cụ **3D BoxCollider**, không tự thêm `BoxCollider2D` cho game 2D.

Nếu cần công cụ 2D, hãy thiết kế một tùy chọn riêng có điều kiện cụ thể (SpriteRenderer/Collider2D) thay vì dùng BoxCollider 3D cho mọi Sprite.

## 5. EditorWindow: tạo menu và giao diện IMGUI

### 5.1. Khung một cửa sổ tối thiểu

```csharp
using UnityEditor;
using UnityEngine;

public sealed class SimpleToolWindow : EditorWindow
{
    [MenuItem("Tools/GAME_UNITY/Simple Window")]
    private static void Open()
    {
        GetWindow<SimpleToolWindow>("Simple Tool");
    }

    private void OnGUI()
    {
        EditorGUILayout.LabelField(
            "Công cụ Editor",
            EditorStyles.boldLabel
        );

        if (GUILayout.Button("Hello"))
        {
            Debug.Log("Đã nhấn trong Editor.");
        }
    }
}
```

Đặt `SimpleToolWindow.cs` trong `Assets/Game/Editor`. Sau khi Unity compile, mở **Tools → GAME_UNITY → Simple Window**.

- `[MenuItem]` đăng ký một lệnh trong menu Unity Editor.
- `GetWindow<T>()` mở hoặc lấy cửa sổ EditorWindow phù hợp.
- `OnGUI` dùng **Immediate Mode GUI**: Unity có thể gọi nhiều lần cho layout, repaint và input. **Không sửa scene chỉ vì OnGUI được gọi**; thực thi chỉ từ một hành động người dùng rõ ràng như Button Apply.
- `EditorGUILayout` hỗ trợ các trường Inspector quen thuộc; `GUILayout` hỗ trợ bố cục tự động.

Đây là snippet để giải thích API. Công cụ hoàn chỉnh ở mục 7 có tên menu khác, nên bạn không cần tạo script SimpleToolWindow nếu chỉ làm bài thực hành chính.

### 5.2. Không tính lại toàn bộ preview mỗi lần OnGUI

`OnGUI` có thể được gọi nhiều lần trong một frame và cho các event khác nhau. Nếu bạn duyệt 10.000 GameObject ngay trong OnGUI, việc kéo cửa sổ hoặc gõ một ký tự sẽ gây chậm Editor.

Thiết kế hợp lý:

- Người dùng điền cấu hình;
- Nhấn **Preview Selection** → chỉ lúc đó duyệt đối tượng, tạo snapshot;
- OnGUI chỉ **vẽ danh sách snapshot**;
- Khi Selection hoặc cấu hình đổi → **vô hiệu preview**, buộc phân tích lại;
- Nhấn **Apply Preview** → xác minh snapshot còn đúng rồi thực thi.

## 6. Undo, Prefab overrides và progress bar

### 6.1. Sửa tên phải có Undo

```csharp
// go là một GameObject trong scene.
Undo.RecordObject(go, "Batch rename");
go.name = "ENV_" + go.name;
```

`Undo.RecordObject` ghi trạng thái object trước khi thay thuộc tính để Unity hỗ trợ Undo. Nếu bạn gọi `go.name = ...` mà không dùng Undo, người dùng có thể không quay lại được trạng thái trước khi chạy tool bằng Ctrl+Z.

**Không cần** gọi `EditorUtility.SetDirty(go)` để thay thế `Undo.RecordObject` trên scene object. Đối với dữ liệu asset/scriptable object, cách lưu có thể khác; đừng áp dụng `SetDirty` đại trà thay cho hệ Undo.

### 6.2. Thêm component phải có Undo

```csharp
BoxCollider box = Undo.AddComponent<BoxCollider>(go);
```

Đừng dùng `go.AddComponent<BoxCollider>()` trong một công cụ Editor rồi mặc định Unity có đủ lịch sử Undo cho thao tác ấy. `Undo.AddComponent` đăng ký việc tạo component để có thể hoàn tác.

Nếu chỉnh collider vừa tạo, dùng `Undo.RecordObject(box, "...")` trước khi sửa các trường của nó. Với một Mesh có local bounds, `BoxCollider.center/size` có thể lấy theo bounds mesh, nhưng collider **chỉ là hộp xấp xỉ**, không thay thế thiết kế va chạm game phù hợp.

### 6.3. Prefab instance và prefab asset là hai mục tiêu khác nhau

- **Prefab asset** nằm trong Project: đây là tài nguyên gốc. Demo lọc bỏ bằng `EditorUtility.IsPersistent` và chặn Prefab Mode.
- **Prefab instance trong scene**: là đối tượng scene có liên kết tới prefab. Đổi `name` hoặc thêm component có thể tạo **override**.
- Khi sửa trực tiếp thuộc tính trên **prefab instance** bằng code, sau `Undo.RecordObject` nên dùng `PrefabUtility.RecordPrefabInstancePropertyModifications` để ghi nhận override.
- Nếu muốn sửa **prefab asset**, cần workflow riêng như `PrefabUtility.LoadPrefabContents` / `SaveAsPrefabAsset` / `UnloadPrefabContents` kèm backup, validation và giới hạn an toàn — **không dùng tool demo này** để sửa prefab asset.

### 6.4. Nhóm Undo và hủy hàng loạt

Một batch đổi 100 tên không nên đòi người dùng nhấn Undo 100 lần. Dùng:

```csharp
Undo.IncrementCurrentGroup();
int group = Undo.GetCurrentGroup();
Undo.SetCurrentGroupName("Batch Scene Objects");

// Ghi thay đổi bằng Undo.RecordObject/Undo.AddComponent...

Undo.CollapseUndoOperations(group);
```

Khi chạy lâu, `EditorUtility.DisplayCancelableProgressBar(title, info, progress)` trả về `true` nếu người dùng yêu cầu hủy. Luôn gọi `EditorUtility.ClearProgressBar()` trong `finally` để không để thanh tiến độ treo nếu có lỗi.

Với những thao tác đã được ghi đầy đủ bằng Undo, `Undo.RevertAllDownToGroup(group)` có thể phục hồi batch khi hủy hoặc gặp exception. Điều này chỉ đáng tin nếu **không có side effect nằm ngoài Undo**. Đừng thêm xóa file hoặc tác vụ mạng vào cùng nhóm rồi cho rằng Undo sẽ phục hồi được cả những việc đó.

## 7. Công cụ hoàn chỉnh: BatchSceneObjectsWindow.cs

Lưu **duy nhất một file script** `Assets/Game/Editor/BatchSceneObjectsWindow.cs` trong project thử. Đoạn code sau thuộc Editor-only, không chứa MonoBehaviour.

```csharp
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;

public sealed class BatchSceneObjectsWindow : EditorWindow
{
    private sealed class ProposedChange
    {
        public GameObject Target;
        public string OriginalName;
        public string NewName;
        public bool AddBoxCollider;

        public bool Rename => OriginalName != NewName;
    }

    private readonly List<ProposedChange> preview =
        new List<ProposedChange>();

    private string namePrefix = "ENV_";
    private bool includeChildren = true;
    private bool addMissingBoxCollider = true;
    private bool previewReady;
    private Vector2 scroll;

    [MenuItem("Tools/GAME_UNITY/Batch Scene Objects")]
    private static void Open()
    {
        GetWindow<BatchSceneObjectsWindow>(
            "Batch Scene Objects"
        );
    }

    private void OnEnable()
    {
        Selection.selectionChanged += OnSelectionChanged;
    }

    private void OnDisable()
    {
        Selection.selectionChanged -= OnSelectionChanged;
        InvalidatePreview();
    }

    private void OnSelectionChanged()
    {
        InvalidatePreview();
        Repaint();
    }

    private void InvalidatePreview()
    {
        preview.Clear();
        previewReady = false;
    }

    private bool CanEditScene()
    {
        return !EditorApplication.isPlayingOrWillChangePlaymode
            && !EditorApplication.isCompiling
            && PrefabStageUtility.GetCurrentPrefabStage() == null;
    }

    private void OnGUI()
    {
        EditorGUILayout.LabelField(
            "Batch Scene Objects",
            EditorStyles.boldLabel
        );

        EditorGUILayout.HelpBox(
            "Chỉ sửa scene objects đang chọn. "
            + "Preview trước, Apply sau. "
            + "Không chạy trong Play Mode/Prefab Mode.",
            MessageType.Info
        );

        EditorGUI.BeginChangeCheck();

        namePrefix = EditorGUILayout.TextField(
            "Name prefix", namePrefix
        );

        includeChildren = EditorGUILayout.Toggle(
            "Include children", includeChildren
        );

        addMissingBoxCollider = EditorGUILayout.Toggle(
            "Add missing BoxCollider", addMissingBoxCollider
        );

        if (EditorGUI.EndChangeCheck())
            InvalidatePreview();

        bool canEdit = CanEditScene();

        if (!canEdit)
        {
            EditorGUILayout.HelpBox(
                "Hãy quay lại Scene Edit mode, "
                + "thoát Prefab Mode và chờ compile xong.",
                MessageType.Warning
            );
        }

        using (new EditorGUI.DisabledScope(!canEdit))
        {
            if (GUILayout.Button("Preview Selection"))
                BuildPreview();
        }

        if (!previewReady)
            return;

        EditorGUILayout.Space();

        EditorGUILayout.LabelField(
            "Đối tượng có thay đổi: " + preview.Count,
            EditorStyles.boldLabel
        );

        scroll = EditorGUILayout.BeginScrollView(
            scroll,
            GUILayout.Height(240)
        );

        foreach (ProposedChange change in preview)
        {
            if (change.Target == null)
            {
                EditorGUILayout.LabelField(
                    "(Object đã bị xóa)"
                );
                continue;
            }

            string summary = change.OriginalName
                + " -> " + change.NewName;

            if (change.AddBoxCollider)
                summary += " | +BoxCollider";

            EditorGUILayout.LabelField(summary);
        }

        EditorGUILayout.EndScrollView();

        using (new EditorGUI.DisabledScope(
            !canEdit || preview.Count == 0))
        {
            if (GUILayout.Button("Apply Preview..."))
                ApplyPreview();
        }
    }

    private void BuildPreview()
    {
        InvalidatePreview();

        if (!CanEditScene())
            return;

        string prefix = namePrefix.Trim();

        if (prefix.Length == 0 && !addMissingBoxCollider)
        {
            EditorUtility.DisplayDialog(
                "Không có thay đổi",
                "Nhập prefix hoặc bật Add missing BoxCollider.",
                "OK"
            );
            return;
        }

        List<GameObject> targets = CollectTargets();

        foreach (GameObject go in targets)
        {
            bool rename = prefix.Length > 0 &&
                !go.name.StartsWith(
                    prefix,
                    StringComparison.Ordinal
                );

            bool addBox = addMissingBoxCollider &&
                go.GetComponent<MeshFilter>() != null &&
                go.GetComponent<Collider>() == null;

            if (!rename && !addBox)
                continue;

            preview.Add(new ProposedChange
            {
                Target = go,
                OriginalName = go.name,
                NewName = rename
                    ? prefix + go.name
                    : go.name,
                AddBoxCollider = addBox
            });
        }

        previewReady = true;
        Repaint();
    }

    private List<GameObject> CollectTargets()
    {
        List<GameObject> result = new List<GameObject>();
        HashSet<int> seen = new HashSet<int>();

        foreach (GameObject selected in Selection.gameObjects)
        {
            if (selected == null)
                continue;

            if (!includeChildren)
            {
                AddCandidate(selected, result, seen);
                continue;
            }

            // true: tính cả child đang inactive.
            Transform[] hierarchy =
                selected.GetComponentsInChildren<Transform>(true);

            foreach (Transform item in hierarchy)
            {
                if (item != null)
                    AddCandidate(item.gameObject, result, seen);
            }
        }

        // Thứ tự cố định trong một Editor session.
        result.Sort((a, b) =>
            a.GetInstanceID().CompareTo(b.GetInstanceID())
        );

        return result;
    }

    private static void AddCandidate(
        GameObject go,
        List<GameObject> result,
        HashSet<int> seen)
    {
        if (go == null)
            return;

        if (EditorUtility.IsPersistent(go))
            return; // Project asset, không phải scene instance.

        if (!go.scene.IsValid() || !go.scene.isLoaded)
            return;

        if ((go.hideFlags & HideFlags.NotEditable) != 0)
            return;

        if (seen.Add(go.GetInstanceID()))
            result.Add(go);
    }

    private bool PreviewStillValid()
    {
        foreach (ProposedChange change in preview)
        {
            GameObject go = change.Target;

            if (go == null ||
                EditorUtility.IsPersistent(go) ||
                !go.scene.IsValid() ||
                !go.scene.isLoaded ||
                go.name != change.OriginalName)
            {
                return false;
            }

            bool shouldAddBox = addMissingBoxCollider &&
                go.GetComponent<MeshFilter>() != null &&
                go.GetComponent<Collider>() == null;

            if (shouldAddBox != change.AddBoxCollider)
                return false;
        }

        return true;
    }

    private void ApplyPreview()
    {
        if (!previewReady || preview.Count == 0 ||
            !CanEditScene())
        {
            return;
        }

        if (!PreviewStillValid())
        {
            InvalidatePreview();

            EditorUtility.DisplayDialog(
                "Preview đã cũ",
                "Scene đã thay đổi. Hãy Preview lại.",
                "OK"
            );
            return;
        }

        bool confirmed = EditorUtility.DisplayDialog(
            "Xác nhận chỉnh sửa",
            "Áp dụng tới " + preview.Count
                + " GameObject trong scene?",
            "Apply",
            "Cancel"
        );

        if (!confirmed)
            return;

        Undo.IncrementCurrentGroup();
        int undoGroup = Undo.GetCurrentGroup();
        Undo.SetCurrentGroupName("Batch Scene Objects");

        bool cancelled = false;
        Exception failure = null;

        try
        {
            for (int i = 0; i < preview.Count; i++)
            {
                ProposedChange change = preview[i];

                bool requestCancel =
                    EditorUtility.DisplayCancelableProgressBar(
                        "Batch Scene Objects",
                        change.OriginalName,
                        (float)i / preview.Count
                    );

                if (requestCancel)
                {
                    cancelled = true;
                    break;
                }

                ApplyOne(change);
            }
        }
        catch (Exception exception)
        {
            failure = exception;
        }
        finally
        {
            EditorUtility.ClearProgressBar();
        }

        if (cancelled || failure != null)
        {
            // Toàn bộ thay đổi trong batch dùng Undo API.
            Undo.RevertAllDownToGroup(undoGroup);

            if (failure != null)
                Debug.LogException(failure);
            else
                Debug.LogWarning("Đã hủy và hoàn tác batch.");
        }
        else
        {
            Undo.CollapseUndoOperations(undoGroup);

            Debug.Log(
                "Đã áp dụng batch cho "
                + preview.Count + " GameObject."
            );
        }

        InvalidatePreview();
        Repaint();
    }

    private static void ApplyOne(ProposedChange change)
    {
        GameObject go = change.Target;

        if (change.Rename)
        {
            Undo.RecordObject(go, "Batch rename");
            go.name = change.NewName;

            if (PrefabUtility.IsPartOfPrefabInstance(go))
            {
                PrefabUtility
                    .RecordPrefabInstancePropertyModifications(go);
            }
        }

        if (!change.AddBoxCollider)
            return;

        BoxCollider box =
            Undo.AddComponent<BoxCollider>(go);

        MeshFilter meshFilter = go.GetComponent<MeshFilter>();

        if (box != null &&
            meshFilter != null &&
            meshFilter.sharedMesh != null)
        {
            Bounds bounds = meshFilter.sharedMesh.bounds;

            Undo.RecordObject(box, "Fit BoxCollider");

            box.center = bounds.center;
            box.size = new Vector3(
                Mathf.Max(0.01f, bounds.size.x),
                Mathf.Max(0.01f, bounds.size.y),
                Mathf.Max(0.01f, bounds.size.z)
            );

            if (PrefabUtility.IsPartOfPrefabInstance(go))
            {
                PrefabUtility
                    .RecordPrefabInstancePropertyModifications(box);
            }
        }
    }
}
```

### 7.1. Cách dùng chính xác

1. Lưu script vào thư mục `Editor`; chờ Unity compile, sửa mọi compiler error nếu project dùng Unity quá cũ/chưa có API Prefab Stage phù hợp.
2. Mở scene thử có khoảng 5–20 GameObject môi trường, lưu scene trước khi thao tác.
3. Chọn `Environment` trong **Hierarchy**.
4. Mở **Tools → GAME_UNITY → Batch Scene Objects**.
5. Đặt **Name prefix = ENV_**, bật **Include children**, bật **Add missing BoxCollider**.
6. Nhấn **Preview Selection**. Kiểm tra danh sách tên và ký hiệu `+BoxCollider`.
7. Nhấn **Apply Preview...**, xác nhận.
8. Kiểm tra tên và Inspector của Rock01. Dùng **Edit → Undo** hoặc Ctrl+Z/Cmd+Z: một lượt Undo phải phục hồi batch.
9. Nhấn Redo nếu cần; rồi chạy lại Preview: những object đã đổi tên/có collider không được thay đổi thêm lần nữa.
10. Thử chọn **Prefab asset trong Project** hoặc mở **Prefab Mode**: công cụ không được âm thầm thay asset gốc.

**Lưu ý giao diện:** `Preview Selection` chỉ liệt kê **đối tượng có ít nhất một thay đổi**. Không có dòng cho object đã đúng tiền tố và đã có collider là hành vi dự kiến, không phải công cụ làm mất selection.

### 7.2. Vì sao phần preview không sửa scene?

`BuildPreview` chỉ **đọc**:

- tên GameObject;
- presence của `MeshFilter` và `Collider`;
- cấu trúc hierarchy, scene hợp lệ và trạng thái persist;
- cấu hình prefix/include children.

Không gọi `Undo.RecordObject`, `AddComponent`, `DestroyImmediate` hay set `go.name` trong Preview. Vì vậy nhấn Preview nhiều lần **không tạo scene dirty** từ các thao tác nội dung của tool.

### 7.3. Deduplicate tránh sửa object hai lần

Nếu chọn đồng thời `Environment` và `Rock01` rồi bật Include children, `Rock01` sẽ xuất hiện trong hai lần duyệt:

- Lần duyệt con của Environment;
- Lần duyệt Rock01 do người dùng chọn trực tiếp.

`HashSet<int> seen` ghi `GetInstanceID()` để mỗi GameObject chỉ có **một** mục tiêu. Nếu không deduplicate, một vòng công cụ có thể thêm hai tiền tố hoặc tính số đối tượng sửa sai.

`GetInstanceID()` chỉ dùng để phân biệt object trong **phiên Editor hiện tại**. Không lưu nó vào file dài hạn hoặc coi là GUID bền vững sau khi khởi động Unity.

### 7.4. Tính lặp lại và độ đúng của collider

Tên đã bắt đầu bằng `ENV_` sẽ không bị thêm tiếp prefix. Object có bất kỳ `Collider` 3D nào sẽ không bị thêm `BoxCollider` thứ hai.

Với một `MeshFilter` đã nhập từ DCC, collider được gán **local bounds** từ `sharedMesh.bounds`, không phải world bounds của Renderer. Điều này giúp collider đi theo Transform của object. Tuy vậy, một hình lõm hoặc mesh có nhiều khoảng trống **không thể được mô tả chính xác chỉ bằng BoxCollider**: mục tiêu là một bước chuẩn bị sơ bộ để level designer kiểm tra, không phải tự động hóa mọi yêu cầu va chạm.

**Không dùng `MeshCollider` tràn lan** như giải pháp thay BoxCollider cho mọi mesh: mesh collision có chi phí/giới hạn khác; cần xét Rigidbody, static geometry, convex và loại game.

### 7.5. Nhận diện preview cũ

Nếu người dùng đổi Selection, prefix hay checkbox, công cụ xóa preview. Trước Apply còn kiểm tra:

- GameObject chưa bị xóa, vẫn thuộc scene đang tải;
- Tên hiện tại vẫn khớp tên lúc phân tích;
- Điều kiện thêm BoxCollider vẫn giống lúc Preview.

Nếu một hệ Editor khác sửa scene sau Preview, công cụ **từ chối** và yêu cầu phân tích lại thay vì đè trên dữ liệu không còn đúng.

Cần hiểu giới hạn: snapshot này không so sánh **toàn bộ** mọi property của GameObject. Với công cụ quan trọng trong production, có thể bổ sung kiểm tra stage, scene identity, lock trạng thái selection và version token cho dữ liệu liên quan.

### 7.6. Cancel và rollback

Hàm `ApplyPreview` bắt đầu nhóm Undo trước khi thực thi từng mục. Nếu người dùng bấm Cancel trên progress bar hoặc một thao tác ném exception:

- `finally` luôn xóa progress bar;
- `Undo.RevertAllDownToGroup(undoGroup)` quay về trước batch đối với những thay đổi **đã được ghi qua Undo API**;
- Không báo áp dụng thành công;
- Preview bị hủy vì trạng thái scene có thể khác trước khi chạy.

Đây không phải một **database transaction** bảo đảm khôi phục mọi hành vi của custom Editor script khác. Nếu một script khác phản ứng với `OnValidate`, thực hiện I/O ngoài Unity hoặc phát sinh side effect không đăng ký Undo, phải có kế hoạch phục hồi riêng. Khi dữ liệu có giá trị, vẫn nên commit version control trước thao tác lớn.

### 7.7. Cờ PrefabStage và tương thích phiên bản

Trong Unity sử dụng workflow Prefab Mode hiện đại, `PrefabStageUtility.GetCurrentPrefabStage()` có thể dùng để xác định đang mở Prefab Mode; tool demo chặn thao tác tại đó. Một dự án Unity cũ hơn có thể đặt API Prefab Stage khác namespace/phiên bản. Nếu compiler báo không tìm thấy `PrefabStageUtility`, kiểm tra API của phiên bản Unity đó và cập nhật phần điều kiện **trong mã Editor**, không bỏ toàn bộ kiểm tra an toàn chỉ để hết lỗi.

Công cụ cho phép **prefab instance trong scene**. Việc đổi tên instance là override; không có nghĩa asset Prefab nguồn đã bị đổi tên.

## 8. Bẫy vòng đời EditorWindow

### 8.1. Đăng ký và gỡ sự kiện Selection

Cặp code:

```csharp
private void OnEnable()
{
    Selection.selectionChanged += OnSelectionChanged;
}

private void OnDisable()
{
    Selection.selectionChanged -= OnSelectionChanged;
}
```

là đối xứng. Nếu không gỡ trong OnDisable, cửa sổ bị đóng hoặc reload có thể để lại callback không còn phù hợp, nhất là khi có event tĩnh và nhiều instance tool.

`OnGUI` không nên tự thêm listener mỗi lần vẽ. Đăng ký `Selection.selectionChanged` trong OnGUI sẽ khiến một thay đổi selection kích hoạt cùng handler nhiều lần sau vài lượt repaint.

### 8.2. Domain reload và state được cache

Unity có thể reload assemblies khi compile script, làm các instance EditorWindow, callback và field không serialized thay đổi. Preview là **dữ liệu tạm**: khi reload hoặc mất đối tượng, an toàn nhất là yêu cầu người dùng nhấn Preview lại.

Nếu muốn giữ các tùy chọn như prefix qua nhiều phiên:

- Dùng `EditorPrefs` cho **sở thích cá nhân của Editor**, không chứa dữ liệu nhạy cảm.
- Dùng `ScriptableSingleton<T>` hoặc `ScriptableObject` tool settings theo workflow Editor phù hợp nếu cần trạng thái dùng chung.
- Không persist danh sách `GameObject` tham chiếu như một hợp đồng chắc chắn giữa các lần mở dự án.

Trong bài này, các tùy chọn và preview chỉ phục vụ **một phiên cửa sổ**, tránh tạo thêm file cấu hình ngoài nhiệm vụ học tập.

### 8.3. Không sửa scene từ nhánh Repaint

IMGUI gọi OnGUI nhiều lần cho một thao tác người dùng. Chỉ nút `Apply Preview...` được phép chạy `ApplyPreview`; không thay tên ngay khi một `TextField` được vẽ hoặc khi UI redraw.

Với tác vụ dài, progress bar và apply loop chạy **trên main thread Editor**. Công cụ minh họa xử lý khoảng vài trăm/một vài nghìn object với thể tích hợp lý, nhưng một batch lớn vẫn có thể khóa Editor giữa các bước. Khi cần xử lý hàng chục nghìn assets, cân nhắc API Editor dành riêng asset và chia công việc thành các bước nhỏ có kiểm soát.

## 9. Scene object, prefab asset và importer là ba loại công việc

Không phải API Editor nào cũng phù hợp cho cùng dữ liệu.

| Mục tiêu | API thường dùng | Ghi chú |
| --- | --- | --- |
| Đổi tên GameObject trong scene | `Undo.RecordObject` và `go.name` | Scene object, có Undo. |
| Thêm component vào scene object | `Undo.AddComponent<T>` | Có Undo cho việc tạo component. |
| Sửa property của prefab instance | `Undo.RecordObject` + `PrefabUtility.RecordPrefabInstancePropertyModifications` | Ghi override vào instance. |
| Chỉnh asset `ScriptableObject` | `SerializedObject/SerializedProperty` hoặc Undo và dirty handling phù hợp | Không nhầm với GameObject trong scene. |
| Chỉnh TextureImporter | `AssetImporter.GetAtPath`/`TextureImporter` và reimport | Có thể tốn thời gian, cần backup/kiểm chứng. |
| Tìm asset trong Project | `AssetDatabase.FindAssets`, GUID→asset path | Khác Selection của Hierarchy. |
| Sửa prefab asset | Workflow `PrefabUtility` riêng | Load, chỉnh, save và unload theo quy trình rõ. |
| Thay đổi file ở hệ điều hành | `System.IO` khi thật sự cần | Undo của Unity không tự đảo ngược I/O ngoài Editor. |

### 9.1. SerializedObject khi nào hữu ích?

`SerializedObject` và `SerializedProperty` giúp chỉnh những serialized field theo hệ thống của Unity, có khả năng Undo và xử lý multi-object editing khi dùng đúng API. Ví dụ một CustomEditor nhiều đối tượng có thể dùng:

```csharp
// Snippet trong mã Editor; targetObject là đối tượng Unity
// có serialized field "moveSpeed" phù hợp.
SerializedObject serialized =
    new SerializedObject(targetObject);

SerializedProperty speed =
    serialized.FindProperty("moveSpeed");

if (speed != null)
{
    speed.floatValue = 5f;
    serialized.ApplyModifiedProperties();
}
```

Đoạn này **chỉ minh họa kỹ thuật**; `targetObject` và serialized field thực tế phải tồn tại. Không chép nguyên snippet vào một file rồi kỳ vọng biên dịch khi chưa khai báo đối tượng và ngữ cảnh.

Nếu đang sửa prefab instance bằng đường đi trực tiếp, nhớ kiểm tra recording prefab overrides. Nếu dùng SerializedObject/ApplyModifiedProperties trong workflow prefab, cũng kiểm tra thay đổi đã thành override như mong muốn và Undo hoạt động.

### 9.2. AssetDatabase.StartAssetEditing không dành cho sửa GameObject scene

Khi thao tác **import hàng loạt asset**, Unity có cơ chế:

```csharp
AssetDatabase.StartAssetEditing();
try
{
    // Sửa import settings cho các asset hợp lệ.
    // Chỉ làm những thao tác đã được xác định phạm vi.
}
finally
{
    AssetDatabase.StopAssetEditing();
}
```

**Luôn** có `finally` để StopAssetEditing ngay cả khi có exception; nếu bỏ quên, các hoạt động import/refresh có thể bị trì hoãn làm Editor khó sử dụng.

Cơ chế này dùng cho **asset pipeline**, không phải “tăng tốc” bắt buộc khi đổi tên GameObject trong scene. Với import hàng nghìn texture, còn phải xét backup, Editor-only lock, progress/cancellation, reimport, platform overrides và việc Undo không tự khôi phục mọi import side effect.

Không tự xóa/di chuyển file asset bằng `System.IO` để đổi đường dẫn trong Unity Project; điều đó có thể gây mất liên kết metadata/GUID. Khi cần quản lý asset path, dùng `AssetDatabase.MoveAsset` hoặc API Unity tương ứng và kiểm tra kết quả.

## 10. Mở rộng một EditorWindow cho nhiều loại thao tác

Sau khi đã chứng minh preview/Undo, có thể phát triển theo hướng các operation rõ ràng:

```text
BatchToolWindow
    ├── CollectTargets()     - tập đối tượng
    ├── ValidateTargets()    - điều kiện an toàn
    ├── BuildPreview()       - thay đổi dự kiến
    ├── ApplyPreview()       - xác nhận, Undo, progress
    └── Operations
        ├── RenameWithPrefix
        ├── EnsureBoxCollider
        ├── AssignStaticFlags   (nếu có chính sách)
        └── ChangeTagOrLayer    (sau validation)
```

Một lớp operation lý tưởng có:

- **CanApply**: kiểm tra điều kiện;
- **Describe**: trình bày chính xác điều gì thay đổi;
- **ApplyWithUndo**: thực thi qua API có Undo;
- **ValidateAfter**: so sánh kết quả với mục tiêu;
- **Error handling**: báo lý do skip/fail theo object.

Không xây một công cụ “Do Everything” tự động bật `Static`, đổi Layer, thêm collider, đổi material và sửa prefab chỉ sau một click. Mỗi thay đổi có tác động riêng đến physics, rendering, GI và build pipeline. Cần chia operation theo mục đích và quyền xác nhận.

### 10.1. Sự khác biệt giữa thao tác idempotent và thao tác tích lũy

- **Idempotent:** “Nếu chưa có BoxCollider thì thêm”, “nếu chưa có prefix thì thêm”. Chạy lần hai không đổi thêm nội dung.
- **Tích lũy:** “Tăng X thêm 1”, “Thêm hậu tố `_1`”, “Tạo một child mới mỗi lần”. Chạy lại sẽ tiếp tục thay đổi.

Một công cụ hàng loạt đáng tin nên **ưu tiên operation idempotent**, hoặc cảnh báo rõ ràng khi đó là operation tích lũy.

### 10.2. Làm sao tránh sửa prefab/scene ngoài ý định?

Ngoài việc lọc `IsPersistent`, công cụ production có thể cần:

- Danh sách scene được phép sửa; không tự tác động mọi loaded scene trong multi-scene editing;
- Kiểm tra `PrefabStage` và stage handle của mỗi object theo API Unity version;
- Tránh sửa các object thuộc package/scene lock hoặc scene không có quyền ghi;
- Cảnh báo khi đổi tên object được script tìm bằng string path (mặc dù code gameplay nên tránh phụ thuộc tên);
- Cập nhật scene/prefab status và kiểm tra diff sau khi lưu.

Thay tên GameObject có thể làm hỏng logic runtime kiểu `GameObject.Find("Rock01")` hoặc đường dẫn animation/serialization dựa vào tên. Đây là một **tác động logic** phải được review, dù rename có Undo hợp lệ.

## 11. Kiểm thử chức năng và an toàn dữ liệu

### 11.1. Ma trận thử nghiệm

| Test | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| **T1 — Tạo cửa sổ** | Mở Tools → GAME_UNITY → Batch Scene Objects | Có text field, hai checkbox, Preview và Apply. |
| **T2 — Preview không ghi** | Chọn 5 object, nhấn Preview nhiều lần | Scene chưa đổi tên/thêm component; không dirty từ tool. |
| **T3 — Batch rename** | Prefix ENV_, chọn vài object | Đúng đối tượng đổi tên, không có object ngoài Selection bị sửa. |
| **T4 — Chống lặp prefix** | Apply xong, Preview lại | Không thêm `ENV_ENV_`. |
| **T5 — Collider** | MeshFilter chưa có Collider | Có BoxCollider; local bounds phù hợp mesh, cần review gameplay collider. |
| **T6 — Bỏ qua collider sẵn có** | Object đã có SphereCollider | Không thêm BoxCollider thứ hai. |
| **T7 — Child selection trùng** | Chọn parent + child, bật Include children | Một child chỉ có một preview entry/operation. |
| **T8 — Inactive child** | Tắt active một child trong Hierarchy | Vẫn được tính khi Include children bật. |
| **T9 — Prefab asset** | Chọn prefab từ Project | Không sửa file prefab asset gốc. |
| **T10 — Prefab instance** | Chọn instance trong scene | Thay đổi có Undo và override hợp lệ, asset nguồn giữ nguyên. |
| **T11 — Prefab Mode** | Mở prefab trong Prefab Mode | Nút Preview/Apply không cho sửa theo scope của demo. |
| **T12 — Play Mode** | Nhấn Play, mở cửa sổ | Không áp batch lên scene runtime. |
| **T13 — Preview stale** | Preview rồi đổi tên object bằng Inspector | Apply từ chối, yêu cầu Preview lại. |
| **T14 — Cancel progress** | Chạy batch lớn vừa đủ, nhấn Cancel | Những thay đổi đã ghi bằng Undo được rollback. |
| **T15 — Undo/Redo** | Apply rồi Ctrl+Z, Ctrl+Y | Batch quay lại/phục hồi đúng, gồm cả Collider được thêm. |
| **T16 — Domain reload** | Đổi/compile Editor script khi cửa sổ mở | Không callback Selection gắn nhiều lần; preview có thể phải tạo lại. |
| **T17 — Nhiều scene** | Mở hai scene, chọn object ở một hoặc cả hai | Chỉ sửa những object thật sự được chọn; không quét scene chưa chọn. |
| **T18 — Build** | Build game sau khi chỉnh scene | Không có script `UnityEditor` trong player build; dữ liệu scene vẫn hợp lệ. |

### 11.2. Kiểm tra bằng diff và Undo

Một workflow an toàn khi chỉnh scene lớn:

1. Lưu các scene/prefab và đảm bảo working tree ở trạng thái biết trước.
2. Chạy **Preview**; đối chiếu số object/chức năng với mục tiêu.
3. Apply một batch nhỏ **5–20 object**, kiểm tra Inspector và game chạy đúng.
4. Thử **Undo một lần**, xác nhận name/collider trở về như cũ.
5. Thử Redo nếu cần; lưu scene.
6. Xem diff trên version control, nhất là các `.unity` và `.prefab` bị thay đổi.
7. Mở lại scene/project nếu cần, xác minh dữ liệu vẫn còn và gameplay/physics không bị lệch.
8. Sau khi tin tưởng công cụ, mới tăng batch size.

**Không xem Undo thay thế version control.** Lịch sử Undo có thể mất sau khi tắt Editor, import lớn hoặc thay đổi assembly; scene file đã lưu trong source control mới là lớp phục hồi bền vững.

## 12. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| `using UnityEditor` làm player build lỗi | Script Editor nằm trong runtime assembly hoặc ngoài folder Editor khi chưa tách asmdef. | Chuyển vào assembly/folder Editor-only. |
| Menu Tools không hiện | Compiler error, `[MenuItem]` thiếu hoặc script chưa compile. | Kiểm tra Console và thuộc tính static method. |
| `OnGUI` bị lag | Quét toàn Project mỗi lần Repaint. | Chỉ phân tích khi nhấn Preview, cache kết quả. |
| Chọn parent + child bị rename hai lần | Không deduplicate hierarchy. | Dùng HashSet theo instance ID trong một session. |
| Preview không khớp kết quả | Selection/config/scene đổi sau Preview. | Invalidate và validate snapshot trước Apply. |
| Chỉ muốn sửa scene nhưng prefab asset bị đổi | Dùng AssetDatabase/PrefabUtility không lọc scope hoặc sửa asset trực tiếp. | Chặn Prefab Mode, loại IsPersistent, xác định rõ target. |
| Đổi tên prefab instance nhưng override không lưu đúng | Quên record prefab instance property modification khi sửa trực tiếp. | Undo.RecordObject + PrefabUtility.RecordPrefabInstancePropertyModifications. |
| Ctrl+Z không hoàn tác việc thêm Collider | Dùng AddComponent thường thay vì Undo.AddComponent. | Chuyển sang API Undo dành cho tạo component. |
| Undo cần bấm hàng trăm lần | Không gom nhóm Undo. | IncrementCurrentGroup, SetCurrentGroupName và CollapseUndoOperations. |
| Cancel để lại scene sửa một nửa | Không có rollback hoặc dùng API ngoài Undo. | Ghi mọi thay đổi qua Undo; RevertAllDownToGroup khi hủy/lỗi. |
| Thanh tiến độ bị treo | Không gọi ClearProgressBar khi exception. | Dùng finally. |
| Unity báo missing PrefabStageUtility | Khác phiên bản Unity/namespace API. | Kiểm tra API của Editor version đang dùng và cập nhật import/guard. |
| Scene bị dirty ngay sau Preview | Code đã sửa dữ liệu trong BuildPreview hoặc OnGUI. | Tách phân tích chỉ-đọc khỏi ApplyWithUndo. |
| BoxCollider quá rộng hoặc hẹp | Mesh bounds không tương đương hình va chạm muốn dùng. | Review collider thủ công hoặc xây operation dựa trên art/gameplay. |
| Đổi tên làm script runtime không tìm thấy object | Game dùng GameObject.Find theo tên hard-code. | Dùng serialized reference/ID bền hơn; review phụ thuộc trước rename. |
| Batch import làm Editor đứng | StartAssetEditing không có Stop trong finally, hoặc reimport quá nhiều. | StopAssetEditing trong finally, chia batch và đo. |
| Sau reload công cụ giữ callback cũ | Đăng ký trong OnGUI hoặc không gỡ OnDisable. | Bind/unbind đối xứng và reset preview. |

## 13. Bài tập tự luyện

### Bài 1 — Preview và số thao tác

Scene có 6 object chọn:

- A: tên `Rock`, có MeshFilter, chưa có Collider.
- B: tên `ENV_Wall`, có MeshFilter + BoxCollider.
- C: tên `LightAnchor`, không có MeshFilter.
- D: tên `RockChild`, có MeshFilter + SphereCollider.
- E: tên `ENV_Bush`, không có MeshFilter.
- F: tên `Ground`, có MeshFilter, chưa có Collider.

Với prefix `ENV_` và bật Add missing BoxCollider, **bao nhiêu object đổi tên** và **bao nhiêu BoxCollider mới** sẽ được thêm? Giải thích vì sao B, D và E không được thêm collider.

### Bài 2 — Undo đúng cách

Code Editor:

```csharp
go.name = "ENV_" + go.name;
go.AddComponent<BoxCollider>();
```

Hãy viết lại để Undo hoàn tác được cả việc đổi tên và thêm component. Nếu `go` là prefab instance trong scene, cần cân nhắc API nào để record override?

### Bài 3 — Scope parent + child

Người dùng chọn cả `Environment` và `Environment/Rock01`, bật Include children. Nếu code duyệt `GetComponentsInChildren<Transform>(true)` từ cả hai Selection mà không deduplicate, Rock01 xuất hiện mấy lần? Tại sao nên dùng một tập `HashSet<int>`?

### Bài 4 — Hủy giữa batch

Bạn có 300 object, code đã sửa được 130 object thì người dùng hủy. Mọi thay đổi đều sử dụng Undo API và thuộc cùng một Undo group. Cần làm gì để không để lại 130 object bị sửa dở? Tại sao `ClearProgressBar` phải nằm trong `finally`?

### Bài 5 — Scene và asset khác nhau

Một đồng đội yêu cầu: “Tạo EditorWindow đổi Compression của mọi PNG trong Project.” Có nên sửa `TextureImporter` bằng chính vòng lặp `Selection.gameObjects` và `Undo.RecordObject(GameObject)` của bài này không? Nêu API thích hợp hơn và tối thiểu hai biện pháp an toàn cần thêm.

### Gợi ý tự đối chiếu

**Bài 1:** A, C, D và F đổi tên: **4 object** (B/E đã có prefix). A và F được thêm BoxCollider: **2 collider**. B đã có BoxCollider; D đã có SphereCollider; E không có MeshFilter.

**Bài 2:** dùng `Undo.RecordObject(go, "Rename")` trước khi đổi tên, `Undo.AddComponent<BoxCollider>(go)` khi cần, gom chúng vào một Undo group. Với prefab instance, dùng `PrefabUtility.RecordPrefabInstancePropertyModifications` sau khi sửa trực tiếp thuộc tính tương ứng.

**Bài 3:** nếu Rock01 vừa là child của Environment vừa được chọn riêng, nó bị duyệt **hai lần**. `HashSet<int>` giữ mỗi GameObject một lần, bảo đảm Preview và Apply không nhân đôi thao tác.

**Bài 4:** gọi `Undo.RevertAllDownToGroup(group)` cho những thay đổi đã ghi trong batch, sau đó hủy preview. `ClearProgressBar` trong finally bảo đảm dọn UI kể cả khi operation ném exception.

**Bài 5:** **Không**. PNG là asset/importer, không phải GameObject scene. Dùng `AssetDatabase.FindAssets` hoặc GUID/path được chọn, `AssetImporter.GetAtPath`/`TextureImporter`, cấu hình import và reimport đúng cách; backup/diff, preview, kiểm tra platform overrides, dùng `StartAssetEditing`/`StopAssetEditing` có finally khi phù hợp.

## 14. Checklist hoàn thành

- [ ] Script EditorWindow nằm trong folder/asmdef **Editor-only**, không mang `UnityEditor` vào player build.
- [ ] Biết dùng `[MenuItem]`, `GetWindow<T>()`, `OnGUI` mà không chạy batch trong Repaint.
- [ ] Selection được lọc đúng scope; include children có deduplicate và tính cả inactive khi được chọn.
- [ ] Preview chỉ đọc, không sửa scene; thay cấu hình hoặc Selection làm preview cũ mất hiệu lực.
- [ ] Có hộp thoại xác nhận trước khi Apply lên nhiều object.
- [ ] Mỗi thay đổi thuộc tính có `Undo.RecordObject`; mỗi component thêm mới có `Undo.AddComponent`.
- [ ] Batch được gom thành một nhóm Undo; Cancel/exception có rollback và ClearProgressBar trong finally.
- [ ] Prefab instance được ghi override đúng; prefab asset và Prefab Mode không bị sửa ngoài ý định.
- [ ] Không tự sửa mesh/sprite/collider runtime nếu không có yêu cầu gameplay cụ thể.
- [ ] Công cụ có quy tắc lặp lại an toàn, tránh gắn tiền tố hoặc component hai lần.
- [ ] Có cặp đăng ký/gỡ callback Selection trong OnEnable/OnDisable.
- [ ] Đã kiểm tra việc reload script, preview stale, scene unload, multi-scene và Undo/Redo.
- [ ] Biết khi nào phải dùng `AssetDatabase`, `AssetImporter`, `SerializedObject` thay vì API scene object.
- [ ] Đã thử batch nhỏ, lưu scene, xem diff và chạy Play Mode để kiểm tra physics/rendering.
- [ ] Với dự án lớn, đã cân nhắc chi phí thao tác Editor, progress/cancel và giữ backup bằng version control.

**Kết luận:** một `EditorWindow` hữu ích không chỉ giúp nhấn ít nút hơn mà còn **làm thay đổi hàng loạt theo cách có thể dự đoán và hoàn tác**. Bằng cách tách scope, preview, xác nhận, thực thi qua Undo và kiểm tra prefab overrides, bạn có thể tạo công cụ chuẩn hóa scene, prefab và tài nguyên cho GAME_UNITY mà không gây ra các sửa đổi âm thầm. Khi mở rộng sang asset importer hoặc pipeline phát hành, hãy giữ nguyên các nguyên tắc an toàn ấy nhưng chọn đúng API Editor cho từng loại dữ liệu.
