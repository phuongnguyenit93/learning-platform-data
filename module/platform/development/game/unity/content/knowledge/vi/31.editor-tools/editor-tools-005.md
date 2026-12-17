# Tự động hóa kiểm tra scene, prefab và tham chiếu tài nguyên trong Unity

Một Scene có thể chạy bình thường trên máy người tạo nhưng lỗi trên máy khác vì prefab thiếu script, một tham chiếu trong Inspector trỏ đến asset đã bị xóa, hoặc hai cánh cửa lưu tiến trình vô tình mang cùng ID sau thao tác Duplicate. Nếu chỉ mở từng Scene và bấm Play bằng tay, những lỗi ở nội dung ít được kiểm thử dễ lọt vào bản build. **Editor validation** giúp kiểm tra các quy tắc có thể xác định được trước khi phát hành và trả về một báo cáo có đường dẫn rõ ràng để sửa.

Bài thuộc chương **Công cụ Editor** của **GAME_UNITY**, gắn với quy trình phát triển game trong Unity: tổ chức Scene, GameObject/prefab, lập trình C#/MonoBehaviour, tham chiếu hình ảnh/âm thanh/tài nguyên và kiểm tra build trên thiết bị đích. Trọng tâm là **công cụ kiểm tra chỉ đọc, không âm thầm sửa nội dung**; tích hợp nút menu, kiểm thử EditMode và chạy kiểm tra tự động trong CI. Ví dụ dùng API Unity Editor; tên một số API/giao diện có thể thay đổi theo phiên bản Unity nên cần đối chiếu Editor đang dùng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích khác biệt giữa **kiểm tra asset ở Editor**, **kiểm tra trạng thái runtime** và **kiểm thử trên Player build**.
2. Dùng `AssetDatabase.FindAssets` để tìm các asset Scene/prefab trong phạm vi rõ ràng.
3. Dùng `EditorSceneManager.OpenScene` ở chế độ Additive và `PrefabUtility.LoadPrefabContents` để kiểm tra nội dung, đồng thời dọn tài nguyên do công cụ mở.
4. Phát hiện **Missing MonoBehaviour Script**, tham chiếu object **nghi bị đứt**, ID gameplay trùng và các vấn đề cấu hình theo quy tắc dự án.
5. Phân biệt **reference chủ động để trống (optional)** với **serialized reference bị mất**; tránh báo lỗi giả.
6. Thiết kế báo cáo có đường dẫn, vị trí trong Hierarchy, mức độ nghiêm trọng và mã quy tắc; không gọi `ApplyModifiedProperties` hoặc `SaveScene` khi chỉ kiểm tra.
7. Chạy kiểm tra từ menu, EditMode Test Runner và CI/batchmode, có điều kiện fail build rõ ràng.
8. Biết giới hạn của kiểm tra tĩnh: Addressables/AssetBundles remote, shader variants, tài nguyên sinh bằng code và luồng gameplay vẫn cần kiểm thử tích hợp.

## 2. Kiểm tra điều gì trước khi build?

Các lỗi cần được định nghĩa thành **quy tắc có thể quan sát và tái hiện**, không chỉ “Scene trông ổn”.

| Nhóm | Dấu hiệu có thể kiểm tra | Hướng xử lý |
| --- | --- | --- |
| **Scene** | GameObject thiếu script; ID của hai object tồn tại lâu dài trùng nhau; Scene được mở mà chưa lưu thay đổi. | Báo Error và đường dẫn Scene/Hierarchy; yêu cầu xử lý trước build. |
| **Prefab** | Component script bị thiếu; reference đã serialize nhưng asset đích không còn resolve. | Báo Error tại prefab và GameObject con. |
| **Tham chiếu** | `SerializedProperty` kiểu ObjectReference không resolve nhưng còn dấu hiệu ID tham chiếu. | Báo **nghi mất reference** để người sở hữu xác minh. |
| **Quy ước dự án** | Thiếu dependency bắt buộc trên một component, ID rỗng hoặc duplicate. | Chỉ báo lỗi khi luật được định nghĩa **rõ**; không coi mọi field null là lỗi. |
| **Build/config** | Scene cần chơi chưa được đưa vào danh sách build, đường dẫn Addressables sai, shader không hỗ trợ target. | Tạo checker chuyên biệt; xác nhận bằng Player build. |

**Không phải mọi `null` đều là lỗi.** Một `AudioSource.clip` có thể để trống vì game gọi `PlayOneShot(clip)` bằng code. Một trường `targetTransform` có thể optional và được gán lúc `Awake`. Nếu rule “mọi ObjectReference null là lỗi” được áp đại trà, báo cáo sẽ quá nhiều false positive và người dùng bắt đầu bỏ qua cả lỗi thật.

### 2.1. Mức độ nghiêm trọng

| Mức | Ý nghĩa | Chính sách ví dụ |
| --- | --- | --- |
| **Error** | Cấu hình chắc chắn vi phạm quy tắc thiết yếu: Missing Script, ID cần duy nhất nhưng trùng. | CI trả mã lỗi, chặn merge/build. |
| **Warning** | Cần con người xem: reference có thể do plugin quản lý, asset không có trong phạm vi quét, Scene mang quy ước đặc biệt. | Ghi log và xử lý theo checklist; không tự động coi là lỗi nghiêm trọng. |
| **Info** | Thống kê số Scene, Prefab, dependency hoặc thời gian quét. | Phục vụ đo xu hướng và theo dõi. |

Đầu tiên nên kiểm tra **ít quy tắc đáng tin cậy**. Khi hệ thống ổn định, thêm quy tắc riêng cho Gameplay, Animation, Audio, UI hoặc Render Pipeline thay vì tạo một công cụ khổng lồ kiểm mọi thứ mà không có chủ sở hữu.

## 3. Vì sao kiểm tra Editor khác kiểm tra PlayMode?

~~~text
Project assets trên đĩa
      |
      +-- Scene assets (.unity)
      +-- Prefab assets (.prefab)
      +-- ScriptableObject / Texture / AudioClip / Material ...
      |
      v
Editor asset audit (không Play, không sửa asset)
      |
      +-- Thấy serialized components và references
      +-- Phát hiện quy tắc cấu hình tĩnh
      +-- Trả report Errors / Warnings
      |
      v
PlayMode integration test
      |
      +-- Awake/OnEnable/Start, Instantiate, scene load
      +-- Kiểm tra logic runtime và object sinh động
      |
      v
Player build / thiết bị đích
             +-- IL2CPP, Graphics API, Addressables, memory,
                 nền tảng, quyền truy cập và hiệu năng
~~~

Editor audit **không được giả định** object runtime sẽ tồn tại giống hệt Scene asset. Một prefab có tham chiếu hợp lệ nhưng hệ gameplay không spawn nó đúng lúc; một asset Addressable có thể chỉ được tải qua địa chỉ tạo bằng code. Do đó, báo cáo Editor **PASS không đồng nghĩa game đã được QA hoặc build sẽ chạy đúng**.

### 3.1. Hạn chế quyền thay đổi

Trong công cụ *kiểm tra*:

- **Không** dùng `DestroyImmediate` để xóa component lỗi, `PrefabUtility.SaveAsPrefabAsset` để sửa prefab hay `EditorSceneManager.SaveScene` để ghi Scene.
- **Không** gọi `SerializedObject.ApplyModifiedProperties` sau khi chỉ đọc field.
- **Không** tự động gắn script, điền reference hay đổi stable ID. Đó là những thay đổi gameplay cần review và có thể phá tương thích save cũ.
- **Có** thể dùng các API mở nội dung **tạm thời**, nhưng phải đóng/unload trong `finally` và ghi nhận tác dụng phụ của Editor callbacks.
- Chạy quét toàn dự án trong **Editor process sạch hoặc CI** khi cần kết quả reproducible; mở Scene/prefab có thể kích hoạt `OnValidate` hoặc `ExecuteAlways` của tool khác trong bộ nhớ.

Vì một Scene đang có thay đổi chưa lưu không hoàn toàn phản ánh nội dung trên đĩa, công cụ ví dụ sẽ **từ chối quét Scene đang mở và dirty**. Hãy commit/save theo quy trình làm việc hoặc thử trong một bản sao sạch thay vì âm thầm lưu thay người dùng.

## 4. Thiết kế phạm vi, ID và đường dẫn báo cáo

Ví dụ kiểm tra asset dưới `Assets/` trong một dự án mẫu. Nó **không tự quét Packages/** và không xem object tải từ server ở thời điểm chạy game. Với dự án lớn, đổi phạm vi thành các thư mục đã được phê duyệt như `Assets/Game/Scenes`, `Assets/Game/Prefabs` để giảm thời gian.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Asset path** | Đường dẫn asset do Unity quản lý. | `Assets/Game/Scenes/Forest.unity` |
| **GUID** | Định danh asset trong file `.meta`; ổn định nếu giữ metadata đúng. | Dùng `AssetDatabase.GUIDToAssetPath` để tìm path. |
| **Hierarchy path** | Vị trí để báo lỗi bên trong Scene/Prefab. | `ForestRoot/Gates/WestGate` |
| **Persistent object ID** | Định danh gameplay do dự án cấp; có thể lưu trong save. | `gate-west-entrance` |

**Không nhầm GUID asset với ID của một instance trong Scene.** Khi đặt hai instance cùng prefab vào Scene, cả hai có thể tham chiếu đến cùng prefab GUID, nhưng nếu mỗi cổng cần lưu trạng thái độc lập thì **hai instance phải có persistent ID riêng**.

### 4.1. Component đánh dấu object cần ID

Tạo `StableSceneId.cs` trong thư mục mã gameplay (không phải thư mục `Editor`), để các đối tượng cần lưu tiến trình có trường ID riêng:

~~~csharp
using UnityEngine;

public sealed class StableSceneId : MonoBehaviour
{
    [SerializeField] private string persistentId;
    public string PersistentId => persistentId;
}
~~~

Điền ID ở **Scene instance** bằng Inspector, ví dụ `gate-west-entrance`. Nếu duplicate cổng và ID được copy sang instance mới, checker sẽ phát hiện hai ID giống nhau trong **cùng Scene**. Những prefab chỉ đóng vai trò mẫu có thể để field rỗng cho đến khi instance được đặt vào Scene; vì vậy công cụ **không bắt buộc ID trên prefab asset**.

### 4.2. Vì sao cần báo đường dẫn chi tiết?

Thông báo “Missing reference” chung chung không giúp sửa dự án có hàng nghìn prefab. Một thông báo tốt có đủ:

~~~text
ERROR | MISSING_SCRIPT
Assets/Game/Prefabs/EnemyBoss.prefab
Root: EnemyBoss/Visual/Weapon
Missing MonoBehaviour count: 1
~~~

Với SerializedProperty, bổ sung `propertyPath`, chẳng hạn `fireEffectPrefab` hoặc `waves.Array.data[2].enemyPrefab`. Tránh phụ thuộc vào dòng số trong file YAML bởi Unity có thể serialize lại asset và thay thứ tự dòng.

## 5. Các API Editor cần dùng

| API | Vai trò | Lưu ý |
| --- | --- | --- |
| `AssetDatabase.FindAssets("t:Scene", folders)` | Tìm Scene theo GUID trong phạm vi folder. | Trả GUID, không trả GameObject runtime. |
| `AssetDatabase.GUIDToAssetPath(guid)` | Đổi GUID thành project asset path. | Không tự kiểm tra nội dung Scene. |
| `EditorSceneManager.OpenScene(path, OpenSceneMode.Additive)` | Mở Scene bổ sung để đọc object. | Phải bảo vệ Scene đang mở và đóng Scene do công cụ tự mở. |
| `SceneManager.GetSceneByPath(path)` | Tìm Scene đã được load. | Tránh đóng Scene mà người dùng đang chỉnh sửa. |
| `Scene.GetRootGameObjects()` | Lấy các root của Scene đã mở. | Phải quét cả các child inactive. |
| `PrefabUtility.LoadPrefabContents(path)` | Nạp nội dung prefab vào một Scene cô lập phục vụ chỉnh/kiểm tra. | Kết thúc bằng `UnloadPrefabContents`; **không save**. |
| `GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(go)` | Đếm script component mất kiểu trên một GameObject. | Áp dụng cho từng object, không tự đi hết hierarchy. |
| `SerializedObject` và `SerializedProperty` | Duyệt các field được Unity serialize. | Chỉ đọc trong audit; property thiếu không luôn nhận diện được bằng một heuristic. |
| `AssetDatabase.GetDependencies(path, true)` | Liệt kê asset dependencies mà Unity resolve được. | Không bảo đảm phát hiện mọi GUID bị đứt. |

Những API trong bảng thuộc **UnityEditor** (trừ các API runtime như SceneManager); đặt mã trong **`Assets/Editor/`** hoặc assembly có `Include Platforms = Editor`. Nếu đặt `using UnityEditor` trong assembly runtime được build vào Player, build sẽ lỗi.

## 6. Ví dụ hoàn chỉnh: công cụ quét Scene/Prefab chỉ đọc

Trong một dự án đã có `StableSceneId`, tạo file **`Assets/Editor/ProjectContentAudit.cs`**. Công cụ:

1. Tìm tất cả Scene/Prefab dưới `Assets`.
2. Duyệt cả GameObject **inactive**.
3. Báo Missing MonoBehaviour Script và serialized ObjectReference **nghi bị đứt**.
4. Riêng Scene, kiểm tra `StableSceneId` rỗng hoặc trùng.
5. Chỉ đóng Scene do chính công cụ mở; luôn unload prefab sau khi kiểm tra.
6. Cung cấp menu và entrypoint CI. Không tự sửa Scene/prefab.

~~~csharp
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

public static class ProjectContentAudit
{
    public sealed class Report
    {
        public readonly List<string> Errors = new List<string>();
        public readonly List<string> Warnings = new List<string>();
        public int SceneCount;
        public int PrefabCount;

        public void Error(string code, string detail)
        {
            Errors.Add("ERROR | " + code + " | " + detail);
        }

        public void Warning(string code, string detail)
        {
            Warnings.Add("WARN | " + code + " | " + detail);
        }

        public void Print()
        {
            foreach (string e in Errors) Debug.LogError(e);
            foreach (string w in Warnings) Debug.LogWarning(w);

            Debug.Log(
                $"Asset audit: {SceneCount} scenes, " +
                $"{PrefabCount} prefabs, " +
                $"{Errors.Count} errors, {Warnings.Count} warnings.");
        }
    }

    [MenuItem("Tools/GAME_UNITY/Validate Scenes and Prefabs")]
    public static void RunFromMenu()
    {
        Report report = Scan();
        report.Print();

        EditorUtility.DisplayDialog(
            "Asset Validation",
            $"Errors: {report.Errors.Count}\n" +
            $"Warnings: {report.Warnings.Count}\n" +
            "Xem Console để biết đường dẫn.",
            "OK");
    }

    // Dùng với Unity -batchmode -executeMethod.
    public static void RunForCI()
    {
        Report report = Scan();
        report.Print();

        if (report.Errors.Count > 0)
        {
            throw new InvalidOperationException(
                "Asset validation failed: " +
                report.Errors.Count + " errors.");
        }
    }

    public static Report Scan()
    {
        var report = new Report();
        if (EditorApplication.isPlayingOrWillChangePlaymode)
        {
            report.Error("EDITOR_STATE",
                "Không quét khi Editor đang vào/chạy Play Mode.");
            return report;
        }

        string[] sceneGuids = AssetDatabase.FindAssets(
            "t:Scene", new[] { "Assets" });
        string[] prefabGuids = AssetDatabase.FindAssets(
            "t:Prefab", new[] { "Assets" });

        if (sceneGuids.Length == 0)
            report.Error("NO_SCENES", "Không tìm thấy Scene trong Assets.");
        if (prefabGuids.Length == 0)
            report.Error("NO_PREFABS", "Không tìm thấy Prefab trong Assets.");

        foreach (string guid in sceneGuids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            try
            {
                ScanScene(path, report);
            }
            catch (Exception e)
            {
                report.Error("SCENE_SCAN_FAILED",
                    path + " | " + e.Message);
            }
        }

        foreach (string guid in prefabGuids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            try
            {
                ScanPrefab(path, report);
            }
            catch (Exception e)
            {
                report.Error("PREFAB_SCAN_FAILED",
                    path + " | " + e.Message);
            }
        }

        return report;
    }

    private static void ScanScene(
        string path, Report report)
    {
        Scene scene = SceneManager.GetSceneByPath(path);
        bool openedByTool =
            !scene.IsValid() || !scene.isLoaded;

        if (!openedByTool && scene.isDirty)
        {
            report.Error("DIRTY_SCENE",
                path + " đang có thay đổi chưa lưu.");
            return;
        }

        Scene priorActive = SceneManager.GetActiveScene();
        try
        {
            if (openedByTool)
            {
                scene = EditorSceneManager.OpenScene(
                    path, OpenSceneMode.Additive);
            }

            var ids = new Dictionary<string, string>(
                StringComparer.Ordinal);

            foreach (GameObject root in scene.GetRootGameObjects())
            {
                ScanHierarchy(root, path, report, ids);
            }

            report.SceneCount++;
        }
        finally
        {
            // Không đóng Scene người dùng đã mở trước khi quét.
            if (openedByTool && scene.IsValid() && scene.isLoaded)
                EditorSceneManager.CloseScene(scene, true);

            if (priorActive.IsValid() && priorActive.isLoaded)
                SceneManager.SetActiveScene(priorActive);
        }
    }

    private static void ScanPrefab(
        string path, Report report)
    {
        GameObject prefabRoot = null;
        try
        {
            prefabRoot = PrefabUtility.LoadPrefabContents(path);
            if (prefabRoot == null)
            {
                report.Error("PREFAB_OPEN", path);
                return;
            }

            // Không yêu cầu StableSceneId duy nhất trên prefab mẫu:
            // từng instance Scene sẽ được kiểm tra riêng.
            ScanHierarchy(prefabRoot, path, report, null);
            report.PrefabCount++;
        }
        finally
        {
            if (prefabRoot != null)
                PrefabUtility.UnloadPrefabContents(prefabRoot);
        }
    }

    private static void ScanHierarchy(
        GameObject root,
        string assetPath,
        Report report,
        Dictionary<string, string> sceneIds)
    {
        foreach (Transform node in
            root.GetComponentsInChildren<Transform>(true))
        {
            GameObject go = node.gameObject;
            string location = assetPath + " :: " +
                HierarchyPath(node, root.transform);

            int missing =
                GameObjectUtility.GetMonoBehavioursWithMissingScriptCount(go);

            if (missing > 0)
            {
                report.Error("MISSING_SCRIPT",
                    location + " | count=" + missing);
            }

            if (sceneIds != null)
            {
                StableSceneId tag = go.GetComponent<StableSceneId>();
                if (tag != null &&
                    !SceneIdRules.TryRegister(
                        sceneIds, tag.PersistentId, location,
                        out string error))
                {
                    report.Error("STABLE_ID", location + " | " + error);
                }
            }

            foreach (Component component in go.GetComponents<Component>())
            {
                if (component == null) continue;

                var serialized = new SerializedObject(component);
                SerializedProperty property = serialized.GetIterator();

                while (property.Next(true))
                {
                    if (property.propertyType !=
                        SerializedPropertyType.ObjectReference)
                        continue;

                    // Heuristic: unresolved reference with a nonzero ID.
                    if (property.objectReferenceValue == null &&
                        property.objectReferenceInstanceIDValue != 0)
                    {
                        report.Error("SUSPECT_BROKEN_REFERENCE",
                            location + " | " +
                            component.GetType().Name + "." +
                            property.propertyPath);
                    }
                }
            }
        }
    }

    private static string HierarchyPath(
        Transform node, Transform root)
    {
        var names = new List<string>();
        Transform current = node;

        while (current != null)
        {
            names.Add(current.name);
            if (current == root) break;
            current = current.parent;
        }

        names.Reverse();
        return string.Join("/", names);
    }
}
~~~

### 6.1. Quy tắc ID dùng chung và có thể kiểm thử

Trong file Editor **`Assets/Editor/SceneIdRules.cs`**, tạo quy tắc tách khỏi Unity object. Nó sẽ được `ProjectContentAudit` gọi để phân biệt ID rỗng và ID trùng theo từng Scene:

~~~csharp
using System;
using System.Collections.Generic;

public static class SceneIdRules
{
    public static bool TryRegister(
        Dictionary<string, string> used,
        string id,
        string objectPath,
        out string error)
    {
        if (used == null)
            throw new ArgumentNullException(nameof(used));

        if (string.IsNullOrWhiteSpace(id))
        {
            error = "Persistent ID rỗng.";
            return false;
        }

        if (used.TryGetValue(id, out string firstOwner))
        {
            error = "ID '" + id + "' đã dùng ở " +
                firstOwner;
            return false;
        }

        used.Add(id, objectPath);
        error = null;
        return true;
    }
}
~~~

Hàm dùng dictionary có `StringComparer.Ordinal` ở bên gọi, nên `Gate_A` và `gate_a` được coi là **hai ID khác nhau**. Nếu dự án muốn bỏ qua hoa/thường, dùng `StringComparer.OrdinalIgnoreCase` một cách **nhất quán cả khi lưu và khi load**, không chỉ trong checker. Mỗi Scene có một dictionary mới, vì ví dụ thiết kế ID **duy nhất trong phạm vi một level**; nếu game load nhiều Scene additive thành một world và đòi ID duy nhất toàn thế giới, phải tăng phạm vi kiểm tra.

### 6.2. Những điều công cụ vừa làm và chưa làm

**Đã thực hiện trong mã:**

- Quét Scene/Prefab dưới `Assets` bằng Unity Editor API.
- Đếm Missing Script trên cả object đang inactive.
- Tìm một số **unresolved ObjectReference** dựa trên `objectReferenceValue` và `objectReferenceInstanceIDValue`.
- Kiểm tra ID rỗng/trùng của `StableSceneId` trong Scene và log đúng đường dẫn.
- Không save Scene/Prefab hoặc sửa serialized property; giải phóng prefab contents và đóng Scene do công cụ mở.
- Khi chạy CI, **throw exception** nếu có Error để làm thất bại bước kiểm tra tự động.

**Chưa được bảo đảm:**

- Heuristic ObjectReference **không phải bộ phát hiện đầy đủ mọi GUID/fileID bị đứt** trên mọi loại asset và phiên bản Unity. Một số reference missing được biểu diễn khác; một số trường null thật sự là optional.
- Những asset không phải Scene/Prefab (ví dụ ScriptableObject, Material, Animator Controller) **chưa được quét toàn bộ field** trong ví dụ.
- Không tự kiểm tra Addressables remote catalog, AssetBundle có được build đúng target, shader variants hay prefab tạo động qua code.
- Không tự bảo đảm an toàn khi các `ExecuteAlways`/`OnValidate` khác làm thay đổi Scene trong quá trình mở nội dung. Chạy trên workspace sạch/CI và kiểm tra git diff sau quét.
- Không tự xác nhận Scene có thể chơi được, UI hiển thị đúng hoặc không có exception khi chạy; cần PlayMode/Player build.

**Phạm vi Error/Warning là chính sách của dự án:** trong ví dụ, reference nghi bị đứt được nâng thành Error để ưu tiên sửa. Với dự án có false positive, có thể đưa quy tắc này về Warning tạm thời nhưng phải gắn owner/nhật ký điều tra; không nên xóa quy tắc mà không xem nguyên nhân.

## 7. Kiểm tra tham chiếu: đừng chỉ so sánh với null

Trong Unity, có ít nhất **ba trạng thái cần phân biệt** khi nhìn một trường ObjectReference được serialize:

| Trạng thái | Ví dụ | Diễn giải |
| --- | --- | --- |
| **Có reference hợp lệ** | `enemyPrefab` trỏ đến một prefab còn tồn tại. | Có thể kiểm tra sâu prefab/asset đích nếu rule yêu cầu. |
| **Để trống có chủ đích** | `optionalImpactSound` chưa gán vì chỉ dùng khi có âm thanh. | Không tự động báo lỗi. |
| **Reference từng được lưu nhưng không resolve được** | Asset/`.meta` bị xóa, GUID hoặc fileID không còn tìm thấy. | Cần báo và kiểm tra nội dung serialization thật. |

Đoạn kiểm tra:

~~~csharp
property.propertyType ==
    SerializedPropertyType.ObjectReference &&
property.objectReferenceValue == null &&
property.objectReferenceInstanceIDValue != 0
~~~

là một **heuristic hữu ích**, không phải định nghĩa hình thức của *mọi* Missing Asset. Cách Unity báo `objectReferenceInstanceIDValue` có thể khác theo loại tham chiếu, phiên bản và tình trạng import; một số GUID bị đứt không được bắt bằng điều kiện này. Vì vậy:

1. Dùng kết quả để **chỉ ra nơi cần xác minh**, không tự động điền một asset khác “cho hết đỏ”.
2. Khi biết trường nào **bắt buộc**, viết một quy tắc cụ thể theo component, ví dụ `EnemyProjectileConfig.projectilePrefab` không được null sau import.
3. Với tham chiếu asset có metadata bất thường, kiểm tra `.meta`/GUID, Asset Database, prefab variant/nested prefab và báo lỗi import/Console.
4. Với tham chiếu **được thiết lập tại runtime** qua Addressables, dependency injection hoặc scene loading, không yêu cầu Inspector phải điền một `UnityEngine.Object` cố định.

### 7.1. Tham chiếu asset với `AssetDatabase.GetDependencies`

Muốn **kiểm kê dependency Unity đã resolve** cho một Scene/Prefab, có thể dùng:

~~~csharp
using UnityEditor;
using UnityEngine;

public static class AssetDependencyInventory
{
    [MenuItem("Tools/GAME_UNITY/Inspect Selected Dependencies")]
    private static void InspectSelected()
    {
        foreach (Object selected in Selection.objects)
        {
            string path = AssetDatabase.GetAssetPath(selected);
            if (string.IsNullOrEmpty(path))
                continue;

            string[] dependencies =
                AssetDatabase.GetDependencies(path, true);

            Debug.Log(
                path + " -> " + dependencies.Length +
                " resolved asset paths (including self if present)");

            foreach (string dependency in dependencies)
                Debug.Log("  " + dependency);
        }
    }
}
~~~

Đoạn này **chỉ in ra danh sách dependency**; `GetDependencies` trả đường dẫn mà Asset Database có thể xác định, không hứa phát hiện một `GUID` không còn resolve. Nó cũng không biết string address được dựng lúc chạy, remote catalog chưa tải hoặc texture được lấy bằng tên ở runtime. Với dự án lớn, nên lọc những dependency ngoài thư mục đã phê duyệt hoặc bất thường về kích thước/loại tài nguyên để báo **Warning**, không phán “asset hỏng” chỉ vì đường dẫn nằm ngoài một folder.

### 7.2. Prefab variant và nested prefab

Một instance nested prefab có thể kế thừa reference từ prefab gốc và có thêm **property overrides**. Khi quét nội dung đã nạp bằng `PrefabUtility.LoadPrefabContents`, công cụ nhìn trạng thái mà Unity resolve được tại thời điểm đó. Để biết một reference đến từ **prefab source** hay một **override**, kiểm tra hệ Prefab Overrides trong Inspector/Prefab Mode và API `PrefabUtility` tương ứng; không tự xóa override chỉ vì nó khác giá trị của source.

Một prefab mẫu có `StableSceneId` rỗng có thể **hợp lệ**; hai instance trong Scene mang cùng ID mới là lỗi của quy tắc duy nhất theo level. Ngược lại, nếu dự án quy định mọi prefab spawn động phải có `prefabId` trong catalog, cần một quy tắc khác: **ID của loại prefab** không đồng nghĩa **ID instance trong Scene**.

## 8. Thêm quy tắc đặc thù mà không phá toàn dự án

Checker cốt lõi chỉ làm các việc có phạm vi rõ. Muốn mở rộng, ưu tiên thêm các quy tắc **nhỏ, có owner và mức độ lỗi minh bạch**.

| Quy tắc mở rộng | Ví dụ áp dụng | Lưu ý |
| --- | --- | --- |
| **Required reference** | Prefab projectile bắt buộc có `Rigidbody2D` và `Collider2D`. | Dùng kiểu component/quy tắc cụ thể; tránh kiểm tra mọi null. |
| **Prefab contract** | Prefab Enemy bắt buộc có Health component và điểm bắn. | Kiểm prefab root và child cần thiết, không phụ thuộc tên ngẫu nhiên. |
| **Scene contract** | Level playable phải có PlayerSpawn và service điều phối. | Test scenes/UI-only scenes có thể cần profile khác. |
| **Build scene list** | MainMenu và ForestArena có mặt trong cấu hình build được dùng. | Project dùng Addressables Scene hoặc Build Profiles cần cách kiểm phù hợp. |
| **Resource policy** | Không tham chiếu nhầm texture chất lượng cao vào nhóm mobile UI. | Kết hợp importer settings/Build Report, không đoán bằng tên file. |
| **Audio policy** | Game không được có nhiều listener active khi chạy Scene độc lập. | Scene additive và hệ camera/cutscene cần ngoại lệ rõ. |
| **Shader compatibility** | Material UI và Sprite dùng shader hỗ trợ pipeline hiện tại. | Kiểm tra thêm trong Player build theo Graphics API/quality level. |
| **Save ID** | Không trùng persistentId trong một level. | Nếu world gồm nhiều Scene additive thì quét hợp nhất các Scene cùng lúc. |

### 8.1. Không nên sửa tự động các lỗi có ý nghĩa gameplay

**Auto-fix an toàn** có thể là định dạng lại tên asset theo một quy tắc đã duyệt, nhưng việc gán lại reference, tạo ID mới hay xóa component thiếu script có thể làm hỏng:

- Liên kết prefab instance và overrides.
- File save cũ dựa trên persistentId.
- Sự kiện `UnityEvent` đang trỏ đến đối tượng/component cũ.
- Logic spawn, AI, Animation và hệ thống âm thanh.

Nếu cần nút **Fix**, tách hẳn lệnh `Validate` khỏi `Fix`, chạy preview/diff, chỉ thay các asset người dùng xác nhận, dùng `Undo.RecordObject`/API sửa asset đúng loại và có test/rollback. Ví dụ của bài **không triển khai Fix** để giữ quy tắc kiểm tra chỉ đọc.

### 8.2. Cấu hình phạm vi nên rõ ràng

Không dùng `AssetDatabase.FindAssets` trên toàn bộ project ở mọi lần người dùng nhập một ký tự trong Inspector. Quét dự án lớn có thể mở hàng trăm Scene, tạo allocations và kích hoạt callbacks. Có thể thiết kế hai chế độ:

**Quick check:** chỉ asset đang chọn hoặc tài nguyên vừa import; dùng cho phản hồi sớm. **Full check:** toàn bộ Scene/Prefab trong phạm vi build, chạy trên CI hay trước release. Khi tối ưu dần, lưu ý `AssetPostprocessor` có thể nhận sự kiện import, nhưng checker chạy trong callback import không được tùy ý gọi lại import/refresh rồi tạo **vòng lặp import vô tận**.

## 9. Chạy từ menu và trong CI

### 9.1. Chạy bằng Editor Menu

Sau khi code biên dịch thành công, chọn:

`Tools > GAME_UNITY > Validate Scenes and Prefabs`.

Mở Console và lọc **Error/Warning**. Với mỗi vấn đề, dựa vào asset path và Hierarchy path để tìm đúng object. Trong ví dụ, nhóm Scene đã có thay đổi chưa lưu được gắn `DIRTY_SCENE` thay vì bị lưu lại âm thầm. Khi có thông báo lỗi do component third-party, xác minh xem nó thực sự vi phạm rule, hoặc cần ngoại lệ đã được tài liệu hóa.

### 9.2. Chạy bằng Unity batchmode

Trong pipeline build trên máy CI đã cài Unity Editor phù hợp với dự án, gọi entrypoint tĩnh:

~~~powershell
& "<UnityEditorExecutable>" -batchmode -nographics -quit -projectPath "<absolute-path-to-project>" -executeMethod ProjectContentAudit.RunForCI -logFile "<absolute-path-to-validation-log>"
~~~

**Ý nghĩa flags:** `-batchmode` chạy không tương tác, `-quit` thoát khi hoàn thành, `-executeMethod` gọi phương thức `public static` trong Editor assembly, `-logFile` lưu kết quả để CI thu thập. `-nographics` phù hợp với một số tác vụ không cần GPU, nhưng **không** dùng kết quả này để khẳng định shader/rendering trên thiết bị đã được test.

Điều kiện gate của ví dụ:

~~~text
0 Errors, 0 Warnings  -> PASS
0 Errors, N Warnings  -> PASS kèm mục cần review
N Errors              -> FAIL, không tiếp tục build/release
Không có Scene/Prefab -> FAIL theo policy dự án mẫu
Unity không compile   -> FAIL trước khi checker chạy
~~~

Trong `RunForCI()`, exception được ném ra nếu có Error. Unity batchmode với `-executeMethod` cần được CI kiểm tra **exit code và log**; không bỏ qua exit code khác 0 hoặc lỗi biên dịch trước khi method bắt đầu. Bản production nên kèm mã lỗi/đường dẫn trong artefact log hoặc xuất báo cáo cấu trúc riêng, nhưng **bài này không tạo thêm file log vào source tree**.

### 9.3. Trình tự CI khuyến nghị

~~~text
Checkout repository cùng .meta + package lockfile
            |
            v
Unity import / compile hoàn tất
            |
            v
Editor asset validation (bài này)
            |
         Error > 0 ?
          /     \
        Có      Không
        |         |
        v         v
      FAIL     EditMode Tests
                  |
                  v
             PlayMode Tests
                  |
                  v
            Build Player/Content
                  |
                  v
        Test trên thiết bị đích
~~~

Không chỉ dựa vào lỗi trong Console ở máy lập trình viên. CI cần một **bước kiểm tra có mã kết quả**. Đồng thời, tránh đưa scanner mở Scene tạm thời vào `IPreprocessBuildWithReport` một cách máy móc: hãy chạy nó **trước build** trong một Editor process riêng nếu dự án có callbacks phức tạp, để không ảnh hưởng lifecycle Scene/build. Nếu sau này dùng build preprocessor, phải test đầy đủ trong đúng Unity version.

## 10. Kiểm thử quy tắc và tích hợp Editor

### 10.1. NUnit EditMode cho kiểm tra ID

Tạo `SceneIdRulesTests.cs` trong một **EditMode Test Assembly** có quyền tham chiếu tới assembly chứa `SceneIdRules`. Nếu dự án tổ chức code bằng `asmdef`, thêm **Assembly Definition Reference** tới assembly Editor checker; không để mã UnityEditor bị đóng gói vào Player.

~~~csharp
using System;
using System.Collections.Generic;
using NUnit.Framework;

public sealed class SceneIdRulesTests
{
    private static Dictionary<string, string> NewIndex()
    {
        return new Dictionary<string, string>(
            StringComparer.Ordinal);
    }

    [Test]
    public void DistinctIds_AreAccepted()
    {
        var used = NewIndex();

        Assert.IsTrue(SceneIdRules.TryRegister(
            used, "gate-west", "Forest/WestGate", out _));
        Assert.IsTrue(SceneIdRules.TryRegister(
            used, "gate-east", "Forest/EastGate", out _));
        Assert.AreEqual(2, used.Count);
    }

    [Test]
    public void SameIdTwice_IsRejected()
    {
        var used = NewIndex();
        SceneIdRules.TryRegister(
            used, "gate-west", "Forest/WestGate", out _);

        bool valid = SceneIdRules.TryRegister(
            used, "gate-west", "Forest/Duplicate", out string error);

        Assert.IsFalse(valid);
        StringAssert.Contains("Forest/WestGate", error);
        Assert.AreEqual(1, used.Count);
    }

    [Test]
    public void EmptyId_IsRejected()
    {
        var used = NewIndex();

        Assert.IsFalse(SceneIdRules.TryRegister(
            used, " ", "Forest/Unnamed", out _));
        Assert.AreEqual(0, used.Count);
    }

    [Test]
    public void CaseSensitivity_IsExplicit()
    {
        var used = NewIndex();

        Assert.IsTrue(SceneIdRules.TryRegister(
            used, "GateWest", "A", out _));
        Assert.IsTrue(SceneIdRules.TryRegister(
            used, "gatewest", "B", out _));
    }
}
~~~

Những test này chỉ xác minh **logic Dictionary/ID**, không mở Scene, không chứng minh `GameObjectUtility` phát hiện Missing Script và không xác nhận dữ liệu trên máy CI là sạch. Việc kiểm các rule dựa trên asset cần một tầng **Editor integration test** riêng với fixture được dựng có chủ đích.

### 10.2. Test tích hợp bằng asset mẫu trong nhánh thử

Tạo Scene/prefab thử trong một dự án hoặc branch dành riêng cho QA. Không phá các component nguồn đang dùng bởi cả dự án chỉ để “tạo Missing Script”.

| Fixture | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| Scene A | Hai `StableSceneId` khác nhau. | Không có `STABLE_ID` Error. |
| Scene B | Hai object có `persistentId = gate-west`. | Có `STABLE_ID` Error với đường dẫn object thứ nhất. |
| Scene C | Có object inactive mang Missing MonoBehaviour Script. | Có `MISSING_SCRIPT` Error, vì quét `GetComponentsInChildren(true)`. |
| Prefab D | Có child mang Missing MonoBehaviour Script. | Có `MISSING_SCRIPT` Error với asset path/Hierarchy. |
| Prefab E | Field ObjectReference thật sự bị đứt. | Nếu heuristic nhận diện được, có `SUSPECT_BROKEN_REFERENCE`; kiểm bổ sung bằng Inspector/serialization nếu không báo. |
| Prefab F | Field optional hợp lệ để null. | Không báo chỉ vì để trống. |
| Scene G | Scene mở và `isDirty = true`. | Có `DIRTY_SCENE`, không tự save. |
| Clean project | Không có lỗi theo rule. | Menu và CI PASS; Unity Player build/test chạy ở bước sau. |

**Lưu ý:** một fixture có Missing Script thực sự có thể cần được tạo bằng tài nguyên thử được kiểm soát phiên bản; không xóa script dùng chung khỏi codebase đang phát triển. Test fixture nên được cô lập, xóa hoặc hoàn nguyên sau khi xác minh. Nếu CI đang quét toàn `Assets`, **đừng để các fixture cố tình hỏng nằm trong phạm vi của bản build chính**.

## 11. Bài thực hành: kiểm tra cổng và prefab địch

### Bối cảnh

Game 3D `ForestRunner` có Scene `Forest_Arena` với một Player, hai cổng `WestGate`/`EastGate` và prefab `GuardEnemy`. Cả hai cổng có `StableSceneId` để lưu trạng thái tiến trình. Một prefab địch có AudioSource và component phụ trợ để phát hiệu ứng, một số reference là optional.

Giả định khi bắt đầu:

| Mục | Dữ liệu |
| --- | --- |
| WestGate ID | `gate-west` |
| EastGate ID | `gate-west` *(cố tình trùng)* |
| GuardEnemy child | Một `MonoBehaviour` đã mất script trong fixture thử nghiệm. |
| `optionalImpactClip` | `null` có chủ đích; game có thể không phát âm impact. |
| `requiredAttackPrefab` | Trong bài nâng cao, phải có reference theo luật riêng của team. |
| Scan scope | `Assets`; dùng những Scene/Prefab thử nghiệm nằm trong phạm vi đó. |

### Yêu cầu

1. Tạo `StableSceneId.cs`, `SceneIdRules.cs`, `ProjectContentAudit.cs` ở đúng thư mục (runtime/Editor) như đã nêu. Sửa lỗi compile trước khi chạy checker.
2. Gán hai cổng với ID trùng `gate-west`. Chạy `Tools > GAME_UNITY > Validate Scenes and Prefabs`.
3. Ghi lại ít nhất một lỗi `STABLE_ID` cho cổng thứ hai. Sửa EastGate thành `gate-east`, chạy lại và xác nhận lỗi đó biến mất.
4. Tạo fixture Prefab có Missing Script một cách an toàn trên nhánh thử. Xác nhận `MISSING_SCRIPT` được báo cả khi GameObject chứa script bị inactive.
5. Để trống một reference optional hợp lệ và xác nhận tool **không** coi mọi null là Missing Reference.
6. Tạo một reference thực sự mất asset ở fixture; kiểm tra Console/Inspector. Nếu heuristic không nhận diện, ghi lại **giới hạn kỹ thuật** thay vì giả báo PASS toàn diện.
7. Kiểm tra Scene đang có unsaved changes. Công cụ phải báo `DIRTY_SCENE` thay vì ghi lên file Scene.
8. Chạy `SceneIdRulesTests`. Hoàn nguyên hoặc loại bỏ fixture bị lỗi; sau đó chạy menu validator tới khi không còn Error thuộc phạm vi dự án.
9. Trong CI, dùng `-executeMethod ProjectContentAudit.RunForCI`. Xác nhận một phiên bản có Error làm bước CI fail và một phiên bản sạch PASS.

### Câu hỏi và đáp án tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| Hai cổng cùng `gate-west` được tính thế nào? | **Trùng ID trong cùng Scene**, phải báo Error theo `SceneIdRules`. |
| Đổi `GameObject.name` của WestGate có tự đổi ID không? | **Không**; PersistentId là field riêng. |
| Prefab mẫu và hai instance cùng dùng GUID asset? | Bình thường; **GUID prefab không phải ID instance** của hai cổng. |
| Missing Script trên child inactive có được kiểm tra? | **Có**, vì scanner quét Transform với `includeInactive = true`. |
| Một AudioClip để null có chắc là lỗi? | **Không**; phải xem nó optional hay bắt buộc theo contract component. |
| `GetDependencies` có xác định mọi GUID đã mất không? | **Không**, nó chỉ liệt kê dependency Unity resolve được theo khả năng API. |
| Checker có tự sửa Scene/prefab không? | **Không**; không gọi SaveScene, SaveAsPrefabAsset hay ApplyModifiedProperties. |
| Vì sao Scene dirty bị từ chối? | Để tránh quét dữ liệu không đại diện cho asset đã lưu và tránh tự save thay người dùng. |
| PASS ở Editor có bảo đảm Addressables remote chạy tốt? | **Không**; cần kiểm tra content catalog/bundle và Player build riêng. |
| CI có Error thì làm gì? | Trả kết quả không thành công và chặn bước build/release theo pipeline. |

### Tiêu chí hoàn thành

- Kết quả có **mã rule + asset path + vị trí Hierarchy/property** đủ để sửa.
- Công cụ **chỉ đọc**, không tự làm mất overrides hoặc thay ID trong Scene.
- Chỉ những trường optional thực sự bị bỏ trống không bị báo lỗi giả; Missing Script và duplicate ID được xử lý nhất quán.
- Chạy được trong **Editor và CI**, có đường xác nhận failure và success.
- Có test EditMode cho rule thuần; phạm vi thiếu của heuristic reference được ghi rõ và có test tích hợp riêng khi cần.

## 12. Lỗi thường gặp khi làm Editor validator

| Hiện tượng | Nguyên nhân phổ biến | Cách khắc phục |
| --- | --- | --- |
| `UnityEditor` gây lỗi khi build Player | Để mã Editor trong runtime assembly. | Chuyển vào `Assets/Editor` hoặc Editor-only asmdef. |
| Checker bỏ sót child bị tắt | Dùng `GetComponentsInChildren` không bật `includeInactive`. | Quét `GetComponentsInChildren<Transform>(true)`. |
| Scene của người dùng bị đóng sau quét | Luôn gọi `CloseScene` dù Scene đã được mở sẵn. | Theo dõi `openedByTool`, chỉ đóng những Scene mình mở. |
| Thay đổi Scene bị lưu ngoài ý muốn | Validator gọi SaveScene/ApplyModifiedProperties hoặc auto-fix. | Giữ audit chỉ đọc, tách command sửa và có review. |
| Prefab contents giữ lại trong Editor | Không dùng `try/finally` để unload. | Luôn `PrefabUtility.UnloadPrefabContents`. |
| Dự án có nhiều false positive reference null | Coi mọi trường null là mất reference. | Phân biệt optional và broken, viết rule có ngữ cảnh. |
| Broken asset không bị checker báo | Heuristic instanceID không bao phủ mọi GUID/fileID lỗi. | Kiểm tra meta/import/Inspector và rule sâu hơn. |
| Duplicate ID lọt qua kiểm thử | Chỉ kiểm prefab nguồn, không kiểm instances trong Scene. | Check ID trong phạm vi Scene thực; xét cả additive world nếu cần. |
| CI PASS dù thiếu Scene quan trọng | Quét sai folder hoặc Scene không nằm trong scope. | Định nghĩa scope và check build scene list/catalog riêng. |
| Scene load Additive làm Editor xuất hiện cảnh báo listener | Hai Scene tạm cùng có listener trong Editor. | Phân biệt cảnh báo do audit với Scene runtime thật; chạy trong Editor process sạch. |
| Scan chậm khi dự án lớn | Mở quá nhiều Scene/Prefab, quét mọi field mỗi lần import. | Phân Quick/Full, giới hạn folder, tối ưu incremental scan. |
| Unity không chạy entrypoint CI | Method không public static, compile fail hoặc tên method sai. | Xác nhận Editor build compile, `-executeMethod` và CI log. |
| Editor asset PASS nhưng Player lỗi | Asset remote/shader variants/runtime dependency không được kiểm tra. | Thêm PlayMode, content build và target-device validation. |

## 13. Quy tắc triển khai trong dự án GAME_UNITY

- **Xác định phạm vi và rule trước khi quét:** Scene/Prefab nào thuộc build, ID nào bắt buộc, reference nào optional.
- **Giữ validator chỉ đọc:** không auto-fix để làm mất dữ liệu; luôn cleanup nội dung tạm bằng `finally`.
- **Báo cáo có thể hành động:** mã lỗi, asset path, Hierarchy/property path, mức độ và owner rõ ràng.
- **ID đúng phạm vi:** prefab GUID, scene instance ID và ID lưu tiến trình là ba khái niệm khác nhau.
- **Chạy sớm và thường xuyên:** quick check khi tạo nội dung, full check tại CI; không quét nặng mỗi frame/Inspector update.
- **Có test cho rule thuần và tích hợp:** tránh tự tin giả vì một hàm tính ID đúng mà quá trình quét asset không chạy.
- **Đừng đồng nhất audit với build test:** shader, audio, UI, Addressables và hiệu năng vẫn phải kiểm trên Player/thiết bị đích.
- **Theo dõi khác biệt sau quét:** công cụ không chủ động save, nhưng callback bên thứ ba có thể ảnh hưởng bộ nhớ Editor; trên CI sạch, kiểm tra source control diff nếu cần.

## Ghi nhớ

**Editor validation biến những quy ước của Scene, prefab và tài nguyên thành kiểm tra có thể chạy lặp lại và chặn lỗi trước build.** Dùng `AssetDatabase` để tìm asset, `EditorSceneManager` và `PrefabUtility` để đọc nội dung có cleanup rõ, `SerializedObject/SerializedProperty` để kiểm tham chiếu và quy tắc ID để phát hiện object trùng. Hãy **phân biệt null hợp lệ với reference bị đứt**, không tự sửa asset khi audit và dùng kết quả CI có **mã thành công/thất bại**. Cuối cùng, nhớ rằng checker tĩnh chỉ là một lớp bảo vệ: game vẫn cần **EditMode/PlayMode tests và Player build trên thiết bị đích** trước khi phát hành.
