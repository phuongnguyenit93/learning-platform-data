# Kiểm thử công cụ và tránh thao tác gây thay đổi asset ngoài ý muốn

## 1. Vì sao một Editor Tool có thể nguy hiểm hơn một nút gameplay?

Một game Unity sử dụng `ScriptableObject` để cấu hình quái vật, Prefab để tạo nhân vật, Scene để sắp level và các texture/audio clip được nhập qua Importer. Một công cụ Editor giúp rà soát dữ liệu có vẻ vô hại: mở cửa sổ, tìm các asset lỗi, hiển thị nút “Fix All”. Nhưng nếu chỉ cần mở Inspector đã gọi `SetDirty`, hoặc nhấn “Preview” lại sửa `SerializedProperty`, một thao tác kiểm tra có thể làm thay đổi hàng trăm asset, tạo Prefab override hoặc khiến dữ liệu bị ghi khi nhóm lưu project.

Rủi ro không chỉ là mất thời gian sửa lại:

- Designer không biết dữ liệu nào đã bị đổi, nên khó review trên Git hoặc Plastic SCM/Unity Version Control.
- Một Prefab đang được nhiều Scene sử dụng bị sửa ngoài ý muốn, làm thay đổi hành vi của rất nhiều GameObject.
- Importer đổi cấu hình texture/audio có thể gây reimport, tăng kích thước build, đổi chất lượng hình/âm hoặc thay đổi nội dung Addressables.
- Tool có side effect khi `OnValidate`, `OnInspectorGUI`, `AssetPostprocessor` hay domain reload diễn ra, dù người dùng chưa nhấn nút.
- Một batch tool thất bại giữa chừng có thể để project ở trạng thái nửa mới, nửa cũ, trong khi log vẫn ghi “success”.

Trong chương **Công cụ Editor** của module `GAME_UNITY`, mục tiêu bài này là biến công cụ kiểm tra thành một quy trình **an toàn, có thể chứng minh và có thể hoàn tác**. Dữ liệu Scene, GameObject, Prefab, C# và `MonoBehaviour` được bảo toàn trong quá trình thiết kế; kết quả cuối cùng vẫn phải không gây lỗi gameplay hay build trên thiết bị đích.

Sau bài, bạn có thể:

1. Xác định ranh giới giữa **đọc**, **đề xuất thay đổi**, **ghi asset**, **reimport** và **thao tác Scene**.
2. Thiết kế công cụ **Dry Run → Review → Confirm → Apply** thay vì tự sửa dữ liệu khi kiểm tra.
3. Dùng `SerializedObject`/`SerializedProperty`, `Undo` và kiểm tra quyền ghi để chỉnh đúng field trên đúng asset.
4. Viết **EditMode tests** chứng minh Preview không sửa nội dung file hay dirty state, còn Apply chỉ sửa field đã phê duyệt.
5. Kiểm thử Prefab overrides, Scene dirty, GUID/`.meta`, domain reload, import callback và tình huống batch thất bại.
6. Tạo checklist trước khi đưa Editor Tool cho đội nội dung hoặc chạy trên CI.

## 2. Phân loại tác vụ trước khi viết một dòng Editor code

| Loại tác vụ | Ví dụ API / hành vi | Rủi ro | Chính sách mặc định |
| --- | --- | --- | --- |
| **Read-only** | Đọc `SerializedProperty`, `AssetDatabase.GetAssetPath`, kiểm tra null/range | Gần như không sửa dữ liệu nếu validation thuần | Được chạy từ Preview và báo cáo; không gọi API ghi. |
| **In-memory calculation** | Tính giá trị đề xuất từ dữ liệu cũ, lập danh sách lỗi | Thường chỉ tốn CPU/GC | Tạo **plan**, chưa áp dụng lên Unity Object. |
| **Serialized edit** | Ghi `intValue`/`objectReferenceValue` rồi `ApplyModifiedProperties` | Asset/Scene dirty, Undo và Prefab override | Chỉ sau xác nhận và với scope rõ ràng. |
| **Direct object mutation** | Gán property/field trên Unity Object, thêm/xóa Component | Có thể mất Undo/Prefab modifications | `Undo.RecordObject` hoặc API Undo thích hợp trước khi sửa. |
| **AssetDatabase mutation** | `CreateAsset`, `MoveAsset`, `DeleteAsset`, `ImportAsset` | Đổi GUID/reference/import trạng thái, thậm chí xóa dữ liệu | Đường dẫn chính xác, preview, backup/VCS và xác nhận riêng. |
| **Scene mutation** | `Undo.AddComponent`, thay Transform, tạo GameObject | Scene dirty, Prefab override, data người dùng đang mở | Xác nhận Scene, lựa chọn đối tượng và hỗ trợ Undo. |
| **Import/build hook** | `AssetPostprocessor`, `OnPreprocessTexture`, callback trước build | Có thể chạy ngoài thao tác người dùng | Không tự động ghi ngoài phạm vi, phải test idempotence. |

**Không nhầm** `EditorUtility.IsDirty(asset)` với câu trả lời “file trên đĩa đã thay đổi”. Dirty thường báo đối tượng có thay đổi cần lưu, trong khi nội dung file có thể chưa được ghi. Ngược lại, reimport hoặc một API ghi file có thể đổi disk state mà cách theo dõi một đối tượng cụ thể không phản ánh hết. Vì vậy cần kiểm tra **cả đối tượng trong bộ nhớ, trạng thái dirty, và thay đổi trên đĩa/version control**.

## 3. Hợp đồng an toàn của một công cụ Editor

Trước khi cho phép tool chạy, hãy viết một **hợp đồng hành vi** có thể kiểm thử:

| Hành động | Được phép | Không được phép |
| --- | --- | --- |
| Mở Inspector/cửa sổ tool | Tạo UI, đọc dữ liệu để hiển thị | Sửa ScriptableObject, prefab, scene hoặc gọi SaveAssets. |
| Bấm **Preview** | Quét đối tượng thuộc phạm vi, báo path + field + old/new value | Apply, Undo.RecordObject, SetDirty, đổi importer hay asset. |
| Bấm **Apply** | Chỉ sửa field trong danh sách đã duyệt, sau xác nhận, hỗ trợ Undo | Đụng tới asset ngoài lựa chọn hoặc silently “fix” lỗi không được chấp thuận. |
| Hủy Apply | Đóng hộp thoại, giữ mọi dữ liệu nguyên trạng | Ghi một phần thay đổi trước khi người dùng chọn Hủy. |
| Lỗi giữa batch | Báo asset thành công/thất bại và trạng thái phần việc | Báo hoàn tất toàn bộ nếu chưa thực sự hoàn tất. |
| Undo/Redo | Khôi phục dữ liệu theo thao tác người dùng | Thực hiện side effect ngầm vào asset khác khi Undo. |
| Đóng cửa sổ/đổi selection | Dọn preview, callback và đối tượng tạm do tool sở hữu | Giữ reference stale rồi sửa asset cũ trong lần chạy tiếp. |

```mermaid
flowchart TD
    S[Chọn asset/phạm vi] --> P[Preflight: đúng type, đúng path, quyền ghi]
    P --> R[Read-only: Analyze]
    R --> Plan[Change Plan: path, field, old, new]
    Plan --> Review[Người dùng kiểm tra Preview]
    Review --> Choice{Xác nhận Apply?}
    Choice -->|Không| End[Không có thay đổi]
    Choice -->|Có| Recheck[Kiểm tra lại dữ liệu & quyền ghi]
    Recheck --> Apply[SerializedProperty / Undo]
    Apply --> Verify[Readback + diff theo phạm vi]
    Verify --> Report[PASS / PARTIAL / FAILED]
```

Ba quy tắc bảo vệ nên coi như tiêu chuẩn: **read-only là thật sự không ghi**, **scope là danh sách tường minh**, và **apply có thể chứng minh đã đổi đúng những gì người dùng duyệt**.

## 4. Thiết kế dữ liệu ví dụ: cấu hình số lượng quái và nhịp spawn

Giả sử trò chơi có các file `SpawnBalanceConfig.asset` cho từng level. Designer có thể nhập sai số quái tối đa hoặc thời gian giữa các đợt. Tool sẽ **đề xuất** chuẩn hóa hai giá trị số, nhưng không tự thay Prefab còn thiếu.

Đặt mã sau ở assembly runtime, **không** tham chiếu `UnityEditor`.

### `SpawnBalanceConfig.cs`

```csharp
using UnityEngine;

[CreateAssetMenu(
    fileName = "SpawnBalance_",
    menuName = "GAME_UNITY/Spawn Balance")]
public sealed class SpawnBalanceConfig : ScriptableObject
{
    [SerializeField] private int maxEnemies = 8;
    [SerializeField] private float spawnInterval = 0.75f;
    [SerializeField] private GameObject enemyPrefab;
    [SerializeField] private string designerNote = "Không tự sửa";

    public int MaxEnemies => maxEnemies;
    public float SpawnInterval => spawnInterval;
    public GameObject EnemyPrefab => enemyPrefab;
    public string DesignerNote => designerNote;

    // Chỉ đọc. Dùng được trong Editor, bài test và runtime.
    public bool TryValidate(out string reason)
    {
        if (maxEnemies < 1 || maxEnemies > 100)
        {
            reason = "maxEnemies phải trong [1, 100].";
            return false;
        }

        if (float.IsNaN(spawnInterval) ||
            float.IsInfinity(spawnInterval) ||
            spawnInterval < 0.05f)
        {
            reason = "spawnInterval phải hữu hạn và >= 0,05 s.";
            return false;
        }

        if (enemyPrefab == null)
        {
            reason = "Chưa gán Enemy Prefab.";
            return false;
        }

        reason = "Hợp lệ.";
        return true;
    }
}
```

Trong ví dụ, `[SerializeField]` cho phép asset lưu dữ liệu, getter dùng cho hệ spawn runtime. `designerNote` là **field đối chứng**: khi tool chỉ được sửa hai thông số số học, giá trị ghi chú và `enemyPrefab` phải còn nguyên.

`[Min]` hoặc `[Range]` trên Inspector có thể giúp nhập liệu, nhưng không đủ bảo đảm dữ liệu lấy từ import, code, asset cũ hoặc serialization luôn hợp lệ. Hàm `TryValidate` là lớp kiểm tra nghiệp vụ bổ sung, **không mutate** giá trị để “chữa” dữ liệu khi chỉ đọc.

## 5. Tạo một Change Plan trước khi đụng vào asset

Plan phải là **dữ liệu độc lập** với Unity Object. Nó lưu giá trị cũ/mới và giúp so sánh lại trước lúc Apply để tránh lỗi **stale plan**: trong lúc hộp thoại đang mở, asset có thể đã bị sửa bởi Undo, script khác hoặc thao tác người dùng.

### Luồng tính giá trị đề xuất

| Field | Điều kiện hợp lệ | Cách đề xuất sửa | Có tự đoán prefab không? |
| --- | --- | --- | --- |
| `maxEnemies` | Từ 1 đến 100 | Giới hạn về [1, 100] | Không liên quan. |
| `spawnInterval` | Số hữu hạn, ít nhất 0,05 giây | NaN/Infinity → 0,5 giây; nhỏ hơn 0,05 → 0,05 | Không liên quan. |
| `enemyPrefab` | Có reference | Báo cảnh báo, yêu cầu designer chọn thủ công | **Không.** |
| `designerNote` | Dữ liệu hướng dẫn của designer | Giữ nguyên | Không. |

**Vì sao không tự gán Enemy Prefab đầu tiên tìm được?** Tool không thể biết quái đúng cho level nào. Một thay đổi “chữa null” thiếu ngữ cảnh có thể tạo bug gameplay khó phát hiện hơn một cảnh báo rõ ràng.

## 6. Editor command an toàn: Preview và Apply là hai lệnh riêng

Đặt mã sau vào thư mục `Editor` hoặc một **Editor-only assembly definition** có quyền tham chiếu tới assembly runtime. Để ví dụ tự chứa, struct plan và command nằm trong cùng một file.

### `SpawnBalanceTool.cs`

```csharp
using System;
using UnityEditor;
using UnityEngine;

public readonly struct BalanceFixPlan
{
    public readonly int OldMax;
    public readonly int NewMax;
    public readonly float OldInterval;
    public readonly float NewInterval;

    public BalanceFixPlan(
        int oldMax, int newMax,
        float oldInterval, float newInterval)
    {
        OldMax = oldMax;
        NewMax = newMax;
        OldInterval = oldInterval;
        NewInterval = newInterval;
    }

    public bool HasChanges =>
        OldMax != NewMax || !OldInterval.Equals(NewInterval);
}

public static class SpawnBalanceTool
{
    private const string MenuRoot =
        "Tools/GAME_UNITY/Spawn Balance/";

    // PREVIEW: chỉ đọc; không tạo SerializedObject để ghi.
    public static BalanceFixPlan CreatePlan(SpawnBalanceConfig asset)
    {
        if (asset == null)
            throw new ArgumentNullException(nameof(asset));

        int newMax = Mathf.Clamp(asset.MaxEnemies, 1, 100);
        float value = asset.SpawnInterval;
        float newInterval =
            float.IsNaN(value) || float.IsInfinity(value)
            ? 0.5f
            : Mathf.Max(0.05f, value);

        return new BalanceFixPlan(
            asset.MaxEnemies, newMax, value, newInterval);
    }

    [MenuItem(MenuRoot + "Preview Selected")]
    private static void PreviewSelected()
    {
        if (!TryGetSelection(out SpawnBalanceConfig asset,
                out string path))
            return;

        BalanceFixPlan plan = CreatePlan(asset);
        asset.TryValidate(out string reason);

        Debug.Log(
            $"PREVIEW ONLY: {path}; " +
            $"maxEnemies {plan.OldMax} -> {plan.NewMax}; " +
            $"spawnInterval {plan.OldInterval} -> " +
            $"{plan.NewInterval}; validation: {reason}",
            asset);
    }

    [MenuItem(MenuRoot + "Apply Selected")]
    private static void ApplySelected()
    {
        if (!TryGetSelection(out SpawnBalanceConfig asset,
                out string path))
            return;

        if (!AssetDatabase.IsOpenForEdit(path))
        {
            Debug.LogWarning(
                $"Asset không sẵn sàng để ghi: {path}", asset);
            return;
        }

        BalanceFixPlan plan = CreatePlan(asset);
        if (!plan.HasChanges)
        {
            Debug.Log($"Không cần sửa: {path}", asset);
            return;
        }

        bool approved = EditorUtility.DisplayDialog(
            "Xác nhận sửa Spawn Balance",
            $"Asset: {path}\n" +
            $"maxEnemies: {plan.OldMax} -> {plan.NewMax}\n" +
            $"spawnInterval: {plan.OldInterval} -> " +
            $"{plan.NewInterval}\n" +
            "Chỉ sửa hai field này. Prefab/ghi chú giữ nguyên.",
            "Áp dụng", "Hủy");

        if (!approved) return;

        // Không dùng plan đã cũ nếu object bị thay trong lúc duyệt.
        if (ApplyApprovedPlan(asset, plan))
            Debug.Log($"Đã áp dụng thay đổi: {path}", asset);
    }

    // Hàm ghi riêng, gọi trong command SAU khi người dùng xác nhận.
    // Có thể test độc lập với cửa sổ xác nhận.
    public static bool ApplyApprovedPlan(
        SpawnBalanceConfig asset, BalanceFixPlan plan)
    {
        if (asset == null)
            throw new ArgumentNullException(nameof(asset));

        if (asset.MaxEnemies != plan.OldMax ||
            !asset.SpawnInterval.Equals(plan.OldInterval))
        {
            throw new InvalidOperationException(
                "Asset đã thay đổi từ lúc lập plan; cần Preview lại.");
        }

        if (!plan.HasChanges) return false;

        var serialized = new SerializedObject(asset);
        serialized.Update();

        SerializedProperty max =
            serialized.FindProperty("maxEnemies");
        SerializedProperty interval =
            serialized.FindProperty("spawnInterval");

        if (max == null || interval == null)
            throw new InvalidOperationException(
                "Schema asset đã thay đổi; không thể sửa an toàn.");

        max.intValue = plan.NewMax;
        interval.floatValue = plan.NewInterval;

        // Được Unity theo dõi Undo/dirty theo hệ serialization.
        return serialized.ApplyModifiedProperties();
    }

    private static bool TryGetSelection(
        out SpawnBalanceConfig asset, out string path)
    {
        asset = null;
        path = null;

        // Không âm thầm chọn target đầu trong multi-selection.
        if (Selection.objects.Length != 1)
        {
            Debug.LogWarning(
                "Hãy chọn đúng một SpawnBalanceConfig asset.");
            return false;
        }

        asset = Selection.activeObject as SpawnBalanceConfig;
        if (asset == null)
        {
            Debug.LogWarning(
                "Đối tượng đang chọn không phải SpawnBalanceConfig.");
            return false;
        }

        path = AssetDatabase.GetAssetPath(asset);
        if (string.IsNullOrEmpty(path) ||
            !path.StartsWith("Assets/", StringComparison.Ordinal))
        {
            Debug.LogWarning(
                "Chỉ hỗ trợ asset trong thư mục Assets/, không sửa Package.");
            return false;
        }

        return true;
    }
}
```

### Cách thử thủ công

1. Trong Project, tạo một `SpawnBalanceConfig.asset` từ **Create → GAME_UNITY → Spawn Balance**.
2. Để `maxEnemies = 8` và `spawnInterval = 0,75`. Mở **Tools → GAME_UNITY → Spawn Balance → Preview Selected**: log phải cho biết không có thay đổi số học; asset không tự trở thành dirty.
3. Để kiểm tra dữ liệu lỗi, tạo một **test asset riêng** rồi dùng SerializedObject trong EditMode test (mục 8) để đặt giá trị như `maxEnemies = -3`, `spawnInterval = -0,4`; không phá dữ liệu dự án thật.
4. Bấm **Preview Selected**: kết quả phải nêu rõ `-3 → 1` và `-0,4 → 0,05` nhưng **chưa sửa** asset.
5. Bấm **Apply Selected** rồi chọn **Hủy**: không thay đổi gì.
6. Bấm lại và chọn **Áp dụng**: chỉ hai field số được cập nhật; `enemyPrefab` và `designerNote` không bị đổi.
7. Thử **Ctrl+Z/Undo** và **Redo**. Đóng/mở Inspector và lưu dự án theo quy trình thông thường; kiểm tra các giá trị mới được giữ.

**Giới hạn ví dụ:** command xử lý **đúng một asset đang chọn** và không tự `SaveAssets()`. Đây là lựa chọn an toàn: thay đổi được Unity ghi nhận như edit từ Inspector; người dùng/quy trình save quyết định khi nào ghi ra đĩa. Trong một công cụ batch phát hành thực tế, nên hiển thị change plan thành bảng, kiểm tra quyền ghi từ version control và có kết quả từng asset thay vì mở rộng trực tiếp script một-asset thành “Fix All”.

### Ranh giới quan trọng trong hàm ghi

`ApplyApprovedPlan` là **API có tác dụng ghi**; các script khác không được gọi nó trong OnGUI/OnValidate rồi cho rằng vẫn là Preview. Dữ liệu old/new được kiểm tra ngay trước khi ghi; nếu phát hiện plan cũ, tool dừng và yêu cầu Preview lại. Đoạn minh họa so sánh hai field liên quan; nếu ứng dụng có yêu cầu **khóa cả version/guid hoặc hash tất cả dependency**, cần thêm vào plan và preflight.

## 7. Vòng đời IMGUI, OnValidate và các callback gây side effect

### 7.1. `OnInspectorGUI` không phải chỉ được gọi khi người dùng thao tác

Trong IMGUI, `OnInspectorGUI` có thể chạy cho `Layout`, `Repaint` và nhiều sự kiện input. Đừng gắn lệnh đổi asset vào việc Inspector đang hiện:

```csharp
// SAI: có thể sửa asset mỗi lần Inspector repaint.
public override void OnInspectorGUI()
{
    var asset = (SpawnBalanceConfig)target;
    SpawnBalanceTool.ApplyApprovedPlan(
        asset, SpawnBalanceTool.CreatePlan(asset));
    DrawDefaultInspector();
}
```

Thiết kế đúng là đưa lệnh Apply vào **nút có ý định rõ**, hiện kế hoạch thay đổi trước và có xác nhận. Các callback hiển thị chỉ nên đọc, vẽ và lấy input. `SerializedObject.Update()` để đồng bộ dữ liệu trong Inspector **không** phải hành động cho phép sửa tùy ý.

### 7.2. `OnValidate` không phải nơi chạy “Fix All”

`OnValidate` có thể được gọi khi Inspector sửa field, asset load/import hoặc khi Unity deserialize dữ liệu. Một số tình huống gọi callback không giống một nút người dùng và có các giới hạn thread/API theo Unity. Không nên ở đây:

- Duyệt toàn Project bằng `AssetDatabase.FindAssets` rồi sửa tất cả.
- `CreateAsset`/`DeleteAsset`, `Instantiate` Prefab hoặc thay Scene.
- Import lại chính asset đang được xử lý, gây vòng lặp callback.
- Thực hiện I/O nặng, tạo textures, chỉnh importer hoặc phụ thuộc trạng thái UI đang mở.

Nếu cần invariant nhỏ, có thể clamp một field **trong chính object** trong phạm vi an toàn được Unity khuyến nghị, nhưng đó vẫn là **mutation có chủ đích** và phải test Undo/serialization. Với tool audit có yêu cầu “không đổi dữ liệu khi xem”, ưu tiên một hàm **TryValidate chỉ đọc** và command Preview riêng.

### 7.3. `AssetPostprocessor` và reimport

Một `AssetPostprocessor` có thể được gọi với nhiều asset trong quá trình import, cả lúc người dùng thêm file, thay platform settings hoặc mở Project. Nếu callback cứ sửa importer rồi `SaveAndReimport()` vô điều kiện, có nguy cơ **reimport loop**, tốn thời gian và tạo thay đổi `.meta` liên tục.

Quy tắc: tính **giá trị mong muốn → so với hiện tại → chỉ ghi nếu thực sự khác**; giới hạn đúng loại/path được dự án phê duyệt; ghi log thưa; không đọc/ghi asset không liên quan. Khi test, import hai lần cùng một texture với thiết lập ổn định: lần thứ hai không được làm thay đổi trạng thái asset ngoài dự kiến.

### 7.4. `InitializeOnLoad` và domain reload

Các hook khởi tạo Editor có thể chạy khi biên dịch lại script, domain reload hoặc Editor start. Không dùng chúng để tự sửa một loạt asset nếu chưa có lựa chọn người dùng. Với tool đăng ký sự kiện, hủy đăng ký khi không còn owner; tránh mỗi lần reload/đổi selection lại thêm listener mới dẫn đến lệnh Apply bị gọi hai lần.

## 8. EditMode tests: chứng minh Preview không ghi và Apply đúng phạm vi

Một bài test tốt cần nhiều hơn việc “không xuất hiện exception”. Ít nhất nó phải chứng minh:

- **Preview** không đổi giá trị field, trạng thái dirty hoặc bytes của asset thử nghiệm trên đĩa.
- **Apply** đổi đúng `maxEnemies`/`spawnInterval`, **không** sửa `designerNote`/`enemyPrefab`.
- **Plan cũ** bị từ chối nếu dữ liệu thay đổi trước khi Apply.
- Các file thử nghiệm là **tạm thời, duy nhất**, được dọn đúng path kể cả khi assertion fail.

### Cấu hình test assembly

Sử dụng **Unity Test Framework**, tạo thư mục `Tests/Editor` hoặc test assembly chỉ chạy **EditMode**, tham chiếu assembly có `SpawnBalanceConfig` và assembly Editor có `SpawnBalanceTool`. Namespace `UnityEditor` và API `AssetDatabase` không được đưa vào bài test PlayMode chạy trên thiết bị.

Lưu ý: ví dụ dùng `AssetDatabase.CreateAsset` và `DeleteAsset` **chỉ trên một đường dẫn asset test mới, có tên GUID riêng**. Không xóa cả folder Project, không gọi `AssetDatabase.SaveAssets()` để tránh vô tình lưu những asset mà designer khác đang chỉnh.

### `SpawnBalanceToolTests.cs`

```csharp
using System;
using System.IO;
using NUnit.Framework;
using UnityEditor;
using UnityEngine;

public sealed class SpawnBalanceToolTests
{
    private string testAssetPath;
    private SpawnBalanceConfig asset;

    [SetUp]
    public void SetUp()
    {
        // Dùng chính xác một asset tạm mới trong Assets/.
        testAssetPath =
            "Assets/__SpawnBalanceToolTest_" +
            Guid.NewGuid().ToString("N") + ".asset";

        var created = ScriptableObject
            .CreateInstance<SpawnBalanceConfig>();
        AssetDatabase.CreateAsset(created, testAssetPath);
        asset = AssetDatabase
            .LoadAssetAtPath<SpawnBalanceConfig>(testAssetPath);
        Assert.IsNotNull(asset);
    }

    [TearDown]
    public void TearDown()
    {
        // Xóa ĐÚNG đường dẫn asset test được tạo, không xóa folder.
        if (!string.IsNullOrEmpty(testAssetPath))
            AssetDatabase.DeleteAsset(testAssetPath);

        asset = null;
        testAssetPath = null;
    }

    [Test]
    public void PreviewDoesNotModifyAsset()
    {
        string diskPath = Path.Combine(
            Application.dataPath, Path.GetFileName(testAssetPath));

        byte[] bytesBefore = File.ReadAllBytes(diskPath);
        bool dirtyBefore = EditorUtility.IsDirty(asset);
        int oldCount = asset.MaxEnemies;
        float oldInterval = asset.SpawnInterval;

        BalanceFixPlan plan = SpawnBalanceTool.CreatePlan(asset);
        asset.TryValidate(out string reason);

        byte[] bytesAfter = File.ReadAllBytes(diskPath);
        CollectionAssert.AreEqual(bytesBefore, bytesAfter);
        Assert.AreEqual(dirtyBefore, EditorUtility.IsDirty(asset));
        Assert.AreEqual(oldCount, asset.MaxEnemies);
        Assert.AreEqual(oldInterval, asset.SpawnInterval);
        Assert.IsFalse(plan.HasChanges);
        Assert.IsNotNull(reason);
    }

    [Test]
    public void ApplyChangesOnlyApprovedFields()
    {
        // Chuẩn bị dữ liệu lỗi TRONG asset thử nghiệm.
        var setup = new SerializedObject(asset);
        setup.FindProperty("maxEnemies").intValue = -3;
        setup.FindProperty("spawnInterval").floatValue = -0.4f;
        setup.FindProperty("designerNote").stringValue =
            "Phải giữ nguyên";
        setup.ApplyModifiedPropertiesWithoutUndo();

        string noteBefore = asset.DesignerNote;
        GameObject prefabBefore = asset.EnemyPrefab;
        BalanceFixPlan plan = SpawnBalanceTool.CreatePlan(asset);
        Assert.IsTrue(plan.HasChanges);

        bool changed = SpawnBalanceTool.ApplyApprovedPlan(
            asset, plan);

        Assert.IsTrue(changed);
        Assert.AreEqual(1, asset.MaxEnemies);
        Assert.AreEqual(0.05f, asset.SpawnInterval, 0.0001f);
        Assert.AreEqual(noteBefore, asset.DesignerNote);
        Assert.AreSame(prefabBefore, asset.EnemyPrefab);
    }

    [Test]
    public void StalePlanIsRejected()
    {
        var setup = new SerializedObject(asset);
        setup.FindProperty("maxEnemies").intValue = -3;
        setup.ApplyModifiedPropertiesWithoutUndo();

        BalanceFixPlan stale = SpawnBalanceTool.CreatePlan(asset);

        var changedElsewhere = new SerializedObject(asset);
        changedElsewhere.FindProperty("maxEnemies").intValue = -9;
        changedElsewhere.ApplyModifiedPropertiesWithoutUndo();

        Assert.Throws<InvalidOperationException>(() =>
            SpawnBalanceTool.ApplyApprovedPlan(asset, stale));
        Assert.AreEqual(-9, asset.MaxEnemies);
    }
}
```

**Kiểm tra giới hạn của test:**

- Test đầu so cả **bytes trên đĩa** và dirty state trước/sau Preview; test không giả định asset mới tạo luôn có dirty=false, mà so với baseline ngay sau setup.
- Test Apply viết trên asset tạm do **chính test tạo**, không động đến dữ liệu nội dung thật; nó xác minh hai field số và các field không được phép đổi.
- Test stale plan cố tình sửa dữ liệu sau Preview, kiểm tra hàm Apply từ chối; UI phải yêu cầu người dùng Preview lại thay vì áp một kết quả cũ.
- Mã test kiểm tra field cùng disk/dirty, nhưng **không chứng minh đầy đủ Undo hoặc prefab instance**. Những điều đó cần case chuyên biệt ở mục 10 và 14.
- Trong một dự án có test chạy song song hoặc Editor đang mở nhiều instance, cần cách cô lập đường dẫn và tài nguyên mạnh hơn; ví dụ dùng GUID giảm nguy cơ trùng nhưng không thay thế sandbox dành riêng cho CI.

**Ghi chú tương thích:** tên assembly, cách tạo EditMode Test, API Editor hoặc hành vi serialization có thể khác theo phiên bản Unity. Test phải compile trên phiên bản Unity của project và sửa những khác biệt về assembly references/tính năng test runner theo thực tế; không bỏ qua bài test hỏng để báo PASS.

## 9. Quan sát state: value, dirty, disk bytes, GUID và version control

Một công cụ kiểm tra có thể không sửa giá trị hai field được nhìn thấy nhưng vẫn tạo tác dụng khác như đổi `.meta`, tạo sub-asset, reorder danh sách hoặc đánh dấu Scene dirty. Vì vậy cần nhiều lớp bằng chứng:

| Dấu hiệu | Công cụ/biện pháp | Trả lời câu hỏi |
| --- | --- | --- |
| **Giá trị object** | `SerializedObject`/`SerializedProperty`, getters, snapshot mô hình dữ liệu | Field nào trong memory thay đổi? |
| **Dirty state** | `EditorUtility.IsDirty(asset)`; `Scene.isDirty` cho Scene | Asset/Scene có trở thành “cần lưu” không? |
| **File bytes** | Hash SHA-256 hoặc so bytes file trước/sau khi save | Tệp đã lưu thực sự thay đổi không? |
| **GUID và reference** | `AssetDatabase.AssetPathToGUID`, so file `.meta`, asset dependency | ID/references có còn ổn không? |
| **Prefab modifications** | Inspector Overrides, `PrefabUtility` và các EditMode tests chuyên biệt | Có override mới ngoài ý muốn không? |
| **VCS diff/status** | Git/Unity Version Control, báo file mới/sửa/xóa | Có file nào ngoài phạm vi dự kiến bị đụng tới không? |
| **Build/runtime** | Chạy Scene/Prefab/Addressables trong Player test | Dữ liệu sửa có khiến gameplay sai không? |

### Vì sao chỉ so bytes chưa đủ?

Nếu tool sửa dữ liệu trong memory nhưng **chưa Save**, bytes trên đĩa chưa đổi; so hash có thể cho PASS giả. Vì vậy cần đối chiếu **serialized values và dirty state**. Ngược lại, một file asset được serialize lại nhưng giá trị logic không đổi có thể khác thứ tự/format bytes; khi tool được phép save thì nên so cả **diff có ý nghĩa** lẫn byte hash.

Với Editor tool chỉ đọc, tiêu chí mạnh hơn là: không có serialized field nào đổi; dirty state giữ nguyên; không thêm/xóa asset; sau hoạt động không xuất hiện diff ngoài phạm vi trên version control.

### Kiểm tra `.meta` và GUID

Unity dùng `.meta` để giữ GUID và thông tin import. Nếu tool xóa rồi tạo lại asset thay vì chỉnh nội dung hiện có, reference từ Scene/Prefab/ScriptableObject khác có thể gãy. Vì vậy:

- Tránh “fix” bằng `DeleteAsset` rồi `CreateAsset` tại cùng đường dẫn khi một serialized field là đủ.
- So GUID trước/sau thao tác di chuyển/đổi tên; dùng API AssetDatabase phù hợp nếu mục đích thật sự là move/rename.
- Không xóa file `.meta` của asset đang được tham chiếu.
- Khi sửa Import Settings, kiểm tra diff của `.meta` và tình trạng reimport; đổi format texture/AudioClip có thể thay cả output build.

## 10. Undo/Redo, Prefab override và multi-object editing

### 10.1. Dùng Serialization hoặc Undo đúng loại thao tác

Khi ghi một field serialized qua `SerializedProperty` rồi `ApplyModifiedProperties`, Unity quản lý nhiều hành vi Undo và dirty. Khi sửa trực tiếp Unity Object, ghi Undo **trước** khi đổi giá trị:

```csharp
// Ví dụ cho một Component trên GameObject trong Scene.
Undo.RecordObject(component, "Adjust Component Value");
component.SomeSerializedValue = newValue;

// Nếu component nằm trên Prefab instance và sửa trực tiếp:
PrefabUtility.RecordPrefabInstancePropertyModifications(component);
```

Đoạn trên là **mã minh họa**, với `component` và `SomeSerializedValue` là ví dụ về một component/API do dự án định nghĩa, không phải code hoàn chỉnh có thể compile độc lập. Cần chọn API Undo phù hợp thao tác: tạo GameObject có `Undo.RegisterCreatedObjectUndo`, thêm Component có `Undo.AddComponent`, xóa Object có `Undo.DestroyObjectImmediate`; đừng thay chúng bằng `DestroyImmediate` trong một tool mà người dùng trông đợi Undo.

Đối với ScriptableObject asset, khi sửa qua `SerializedObject` thường **không** cần gọi thêm `EditorUtility.SetDirty` cho cùng edit. Nếu workflow ghi trực tiếp asset mà không dùng Undo (ví dụ migration riêng), phải có cơ chế dirty/save thích hợp; tuy nhiên lựa chọn “không cần Undo” nên được chỉ rõ vì người dùng có thể không hoàn tác được.

### 10.2. Prefab asset và Prefab instance không giống nhau

| Đích sửa | Phép thử |
| --- | --- |
| Prefab **asset** | Kiểm tra diff của file .prefab và các instance đang phụ thuộc. |
| Prefab **instance** trong Scene | Kiểm tra Overrides, Revert/Apply và Scene dirty. |
| Nested Prefab / Prefab Variant | Đảm bảo override không bị viết lên parent hoặc variant sai cấp. |
| Scene GameObject không phải Prefab | Undo + Scene dirty + save/reload Scene. |
| ScriptableObject asset dùng bởi nhiều Scene | Asset sửa đúng một lần, Scene khác nhận giá trị mới mà không bị đổi reference. |

**Quan trọng:** gọi một Property Drawer cho field trên Prefab instance có thể tạo override khi người dùng thực sự sửa field. Nhưng **mở/đóng foldout, repaint, kéo chuột qua Inspector** không được tạo override mới.

### 10.3. Multi-selection và giới hạn phạm vi

Trong một Custom Inspector có `[CanEditMultipleObjects]`, `targets` có thể chứa nhiều asset/Component. Một nút Apply viết bằng `(MyType)target` rồi giả định nó đại diện cho cả selection có thể sửa **đối tượng đầu tiên** hoặc gây nhầm lẫn cho người dùng.

Mẫu ở mục 6 **yêu cầu chọn một asset**. Nếu muốn batch-edit an toàn, cần:

1. Hiển thị **danh sách path/GUID cụ thể** sắp được sửa và số field của từng asset.
2. Bỏ các asset không đúng kiểu, chỉ đọc hoặc nằm trong `Packages/`; không tự mở rộng sang cả thư mục/Scene.
3. Tạo plan riêng cho từng asset, tổng hợp số đổi, số bỏ qua, số lỗi.
4. Xác nhận tổng phạm vi; kiểm tra lại quyền ghi và old value trước khi Apply từng asset.
5. Dùng Undo grouping có chủ đích; nếu lệnh không hỗ trợ rollback toàn phần, **không gọi đó là atomic transaction**.

## 11. Xử lý AssetDatabase, import và batch operation an toàn

### 11.1. Quy tắc với `AssetDatabase`

`AssetDatabase.FindAssets` có thể tìm nhiều asset hơn người dùng dự định. Nếu tool chỉ cần quét một thư mục được duyệt, truyền **searchInFolders** theo đường dẫn cụ thể và báo số lượng tìm thấy. Một bộ lọc tên không phải quyền cho phép tool sửa tất cả asset cùng kiểu ở toàn bộ Project.

Đối với các API có side effect:

- `CreateAsset` chỉ được dùng với path mới và được phép; xác minh không ghi đè asset đã tồn tại.
- `MoveAsset`/`RenameAsset` cần giữ tham chiếu và phản ánh trong Preview, không tự di chuyển file chỉ vì tên chưa đúng quy ước.
- `DeleteAsset` phải yêu cầu xác nhận rõ asset và dependency; không xóa folder chứa file không thuộc tool.
- `ImportAsset` có thể kích hoạt AssetPostprocessor và ghi dữ liệu importer; không phải phép “đọc lại” vô hại.
- `SaveAssets` có thể lưu **nhiều asset đang dirty**, không chỉ target hiện tại. Với sửa một asset, cân nhắc API lưu **asset cụ thể** khi Unity version hỗ trợ (`SaveAssetIfDirty`) hoặc để người dùng quyết định thời điểm lưu.

### 11.2. `StartAssetEditing` phải luôn có `StopAssetEditing`

Với batch import/edit có nhiều asset, Unity cung cấp cơ chế gom thao tác AssetDatabase. Nếu dùng `AssetDatabase.StartAssetEditing()` thì phải bảo đảm gọi `StopAssetEditing()` trong `finally`, kể cả khi có exception:

```csharp
// Chỉ là khung cho một batch ghi đã được xác nhận.
AssetDatabase.StartAssetEditing();
try
{
    foreach (string path in approvedPaths)
    {
        // Kiểm tra đúng path / quyền ghi / plan trước.
        // Thực hiện thao tác ghi được phép trên đúng asset.
    }
}
finally
{
    AssetDatabase.StopAssetEditing();
}
```

Đoạn này **không phải cơ chế rollback**. `StopAssetEditing` chỉ kết thúc chế độ gom AssetDatabase changes; nếu một asset đã bị sửa/xóa và asset tiếp theo gặp exception, các thay đổi đã xảy ra không tự biến mất. Để có tính toàn vẹn cao, cần backup/version control, phương án restore cụ thể và báo cáo trạng thái từng asset.

Không để `StartAssetEditing` bao lấy toàn bộ UI tương tác nhiều phút hoặc chờ người dùng bấm xác nhận, vì điều đó có thể làm hệ nhập asset bị giữ ở trạng thái không mong muốn.

### 11.3. Quyền ghi và version control

`AssetDatabase.IsOpenForEdit(path)` là một tín hiệu hữu ích, nhưng không thay thế quy định checkout/lock của hệ quản lý mã nguồn. Trước Apply trên asset có tính chia sẻ:

- Xác nhận asset ở đúng project/branch và path.
- Kiểm tra trạng thái checkout/lock nếu VCS yêu cầu.
- Không ghi đè file mà người khác đang sửa hoặc file được đánh dấu read-only.
- Ghi danh sách asset sẽ đổi trong log để người dùng review diff trước commit.
- Đối với migration lớn, chạy trên **nhánh/clone thử nghiệm** với backup, không chạy trực tiếp trên nhánh phát hành.

## 12. Kiểm thử GUI, domain reload và lỗi đứt quãng

### 12.1. Manual GUI tests vẫn cần thiết

EditMode unit test chứng minh một hàm có hành vi đúng trong môi trường thử, nhưng không tự kiểm tra mọi chi tiết giao diện. Bài test thủ công cần:

1. Mở Inspector/cửa sổ nhiều lần, chuyển selection qua lại, mở/gấp foldout.
2. Thử click **Preview**, **Cancel Apply**, **Confirm Apply**, Undo/Redo.
3. Thử chọn nhiều asset, chọn không có gì, chọn Scene object, chọn asset trong package.
4. Recompile C#/domain reload khi cửa sổ đang mở; callback/delegate không nhân đôi.
5. Đóng cửa sổ giữa thao tác chưa xác nhận; asset phải còn nguyên.
6. Thử assets có reference thiếu, giá trị NaN/Infinity, danh sách rỗng/nested và prefab instance.

### 12.2. Khi mất power hoặc lệnh batch lỗi giữa chừng

Nếu lệnh tác động 100 asset mà lỗi ở asset thứ 37, thông báo “Apply success” là sai. Tool cần ghi:

- **Planned:** tổng số asset và field trong change plan.
- **Applied:** asset nào đã apply thành công, nhận diện bằng path/GUID.
- **Skipped:** asset bị khóa, hết quyền hoặc dữ liệu thay đổi.
- **Failed:** asset xảy ra exception, lý do và khả năng dọn dẹp.
- **Recovery:** cách hoàn tác qua Undo khi còn trong phiên Editor; cách restore qua VCS/backup sau Editor restart.

Undo group của Unity có ích trong cùng phiên làm việc, nhưng không đảm bảo phục hồi sau Editor crash hay máy tắt. Với batch migration dài, nên tách thành các lô nhỏ có điểm kiểm chứng, không sửa hàng chục nghìn asset chỉ trong một giao dịch không có checkpoint.

### 12.3. Phép thử “hai lần Apply”

Sau Apply thành công, tạo lại plan cho chính asset đó: `HasChanges` phải bằng false. Nhấn Apply lần nữa phải là **no-op**, không thêm thay đổi asset hoặc dirty state không cần thiết.

Với tool import, chạy cùng thao tác import lại lần hai cũng không được gây vòng sửa/import vô tận. Đây là tính chất **idempotence**: chạy lặp lại cùng thao tác trên dữ liệu đã hợp lệ không tiếp tục tạo thay đổi.

## 13. Ma trận kiểm thử regression

| Ca | Điều kiện | Tiêu chí PASS |
| --- | --- | --- |
| A01 | Mở/đóng cửa sổ tool 10 lần, không nhấn gì | Không asset/Scene nào dirty mới, không file diff. |
| A02 | Preview một asset hợp lệ | Log đúng, bytes và serialized values không đổi. |
| A03 | Preview asset có count âm và interval âm | Plan đúng, asset vẫn giữ dữ liệu cũ. |
| A04 | Nhấn Apply nhưng chọn Hủy | Không field, dirty state hay file nào đổi. |
| A05 | Xác nhận Apply một asset lỗi | Chỉ sửa hai field số được duyệt; prefab/note giữ nguyên. |
| A06 | Undo/Redo trên asset sau Apply | Hai field phục hồi/áp lại đúng, không đổi field khác. |
| A07 | Chọn hai asset rồi gọi Apply | Tool từ chối/đề xuất thao tác batch riêng, không âm thầm sửa một asset. |
| A08 | Thay asset sau Preview rồi thử Apply plan cũ | Tool từ chối vì stale plan, không ghi đè dữ liệu mới. |
| A09 | Asset bị VCS lock/read-only | Dừng và giải thích; không tạo file thay thế trái phép. |
| A10 | Asset thuộc `Packages/` | Không được ghi bằng lệnh chỉ hỗ trợ `Assets/`. |
| A11 | Prefab instance có field custom drawer tương tự | Không sinh override khi repaint; edit có Undo và revert đúng. |
| A12 | Prefab Variant/Nested Prefab | Không ghi override sai cấp hoặc thay Prefab parent ngoài ý muốn. |
| A13 | Scene đang mở có thay đổi chưa lưu | Chạy audit không tự `SaveAssets`/save Scene hoặc thay dirty state. |
| A14 | Recompile/domain reload khi tool đang mở | Không còn callback stale/duplicate; Preview vẫn read-only. |
| A15 | Reimport một texture hai lần | Không vòng reimport, không `.meta` diff khi cấu hình đã ổn. |
| A16 | Batch giả lập lỗi ở asset 37/100 | Báo đúng applied/skipped/failed, không giả vờ rollback. |
| A17 | Apply lặp lại trên asset đã sửa | Lần 2 không cần thay gì, không tạo diff mới. |
| A18 | Test Play Mode và Player Build | Dữ liệu runtime đúng; code `UnityEditor` không lọt vào build. |
| A19 | Đổi máy/branch, mở lại Project | GUID, references, asset serialization không lỗi. |
| A20 | Stress 500 assets ở chế độ Preview | Không ghi file, memory/CPU Editor trong ngân sách dự án. |

Đối với mỗi case, ghi **phiên bản Unity, tool version, asset path/GUID, bước thực hiện, expected/actual, diff hoặc dirty flag và kết quả PASS/FAIL**. Một case N/A phải ghi rõ lý do, ví dụ project không dùng Prefab Variant, không được đánh dấu PASS khi chưa kiểm thử.

## 14. CI và kiểm thử tự động không làm bẩn repository

Unity Test Framework có thể chạy **EditMode tests** qua Test Runner và chế độ dòng lệnh theo phiên bản Unity. Một lệnh minh họa (đường dẫn và flag cần xác nhận với Editor version/cấu hình CI):

```text
Unity -batchmode -nographics -projectPath <PROJECT_PATH> \
  -runTests -testPlatform EditMode \
  -testResults <RESULTS_XML_PATH> -quit
```

Đây chỉ là **mẫu cách gọi**, không phải lệnh được chạy trong bài này. Khi sử dụng trên CI:

1. Clone repository vào **workspace tạm** dành riêng cho job, không chạy test ghi/xóa trực tiếp trên thư mục designer đang làm việc.
2. Checkout đúng commit và ghi Unity version/Build Target/Package lock để kết quả lặp lại.
3. Test chỉ tạo asset tạm với GUID/path riêng; xóa đúng path trong `TearDown`/`finally`. Nếu test crash, workspace tạm có thể bị dọn bằng chính sách CI mà không đe dọa Project thật.
4. Chạy EditMode tests; thu báo cáo XML, Editor.log và exit code. Nếu test thất bại, không gộp “tool finished” với “tests passed”.
5. Sau test, kiểm tra `git status`/VCS diff. Các file thay đổi ngoài những artifact test/CI cho phép phải làm job FAIL hoặc được xem xét tường minh.
6. Nếu có asset migration, chạy job riêng sau backup/checkout rõ ràng; không dùng chính job “dry run audit” để ghi dữ liệu.

**Đừng để unit test xóa các thư mục `Assets/Editor`, `Assets/Tests` hoặc một prefix chung** chỉ để dọn đồ test. Dùng một tên asset/path được tạo mới và lưu lại, rồi xóa **đúng tài nguyên do test sở hữu**.

### Các phép kiểm thử tự động nên có

- **Unit:** hàm tính plan chuẩn hóa số học cho 0, âm, ngưỡng, NaN/Infinity và giá trị đã hợp lệ.
- **EditMode integration:** tạo asset tạm, Preview không mutate, Apply chỉ sửa đúng field, stale plan từ chối.
- **Regression UI:** mở Inspector, Undo, multi-selection, Prefab overrides khi có framework/công cụ test GUI phù hợp; bổ sung manual nếu automation không bao phủ.
- **Asset integrity:** so file/GUID/meta và VCS diff theo allowlist, kiểm tra asset reference không gãy.
- **Player smoke test:** Build/Play để biết C# runtime không phụ thuộc UnityEditor và dữ liệu đã sửa vẫn đọc đúng.

## 15. Tình huống thực hành: audit 60 cấu hình trong một game Unity

**Bối cảnh:** nhóm game 3D có **60 asset `SpawnBalanceConfig`**. Mỗi asset thuộc một Scene/chế độ khó. Trong đợt rà soát đầu, tool phát hiện **12 asset** có `maxEnemies = 0`, **5 asset** có `spawnInterval = -0,2` và **3 asset** thiếu Enemy Prefab. Giả định ba tập này **không giao nhau**, mỗi asset chỉ có đúng một lỗi. Nhóm chuẩn bị phát hành bản Android, không muốn tool làm thay đổi dữ liệu không thuộc phạm vi.

Quy trình mong muốn: **Preview** toàn bộ 60 asset, designer chọn các lỗi số học được phép sửa, **Apply** có xác nhận, lỗi thiếu Prefab để designer xử lý thủ công, chạy validation và build smoke test.

### Yêu cầu

1. Phân loại ba loại lỗi theo hướng **có thể đề xuất sửa tự động** và **cần quyết định của con người**. Giải thích vì sao không chọn ngẫu nhiên Prefab cho ba asset thiếu reference.
2. Tính số asset có lỗi, số asset có thể sửa tự động theo quy tắc trên, và số asset cần xử lý thủ công. Không cộng chồng những nhóm lỗi vì giả định chúng rời nhau.
3. Đề xuất định dạng báo cáo Preview gồm GUID/path, field, old/new value, reason, policy và status; nêu cách xác nhận phạm vi trước khi Apply.
4. Viết phép kiểm thử chứng minh Preview **không đổi dữ liệu trong memory, dirty state, file bytes và meta GUID**.
5. Nếu tool sửa trực tiếp một field trên Prefab instance thay vì SerializedProperty, cần dùng những API Undo/Prefab nào và kiểm tra Revert như thế nào?
6. Mô tả chính sách xử lý khi batch bị lỗi ở asset thứ 14 trong số 17 asset cần sửa, sao cho người dùng biết chính xác phần nào đã được áp dụng.
7. Thiết kế tám ca kiểm thử có Cancel, multi-selection, stale plan, read-only asset, Undo, domain reload, reimport và build.
8. Nêu cách chứng minh sau hai lần chạy Apply liên tiếp rằng lần thứ hai **không tạo thêm diff**.

### Tự đối chiếu

- Tổng lỗi = `12 + 5 + 3 = 20 asset`; **17 asset** có lỗi số học có thể **đề xuất** chuẩn hóa; **3 asset** thiếu Prefab cần người phụ trách nội dung quyết định. Số đúng ngay từ đầu = `60 - 20 = 40 asset`.
- Preview chỉ **đọc/đề xuất**; không gọi Apply, SaveAssets, SetDirty hay ImportAsset. Test cần đối chiếu cả memory, dirty và disk, không dùng một hash làm bằng chứng duy nhất.
- Apply chỉ sửa **17 asset đã được chọn/xác nhận** khi dữ liệu, quyền ghi và VCS không thay đổi; mỗi asset có kết quả riêng. Nếu batch không atomic, không giả vờ rollback 13 asset đã áp dụng trước khi gặp lỗi thứ 14.
- Prefab instance direct mutation dùng `Undo.RecordObject`/API Undo phù hợp và `PrefabUtility.RecordPrefabInstancePropertyModifications`; verify Overrides/Revert trên đúng cấp Prefab.
- Sau Apply, plan mới phải không còn thay đổi cho những field đã chuẩn hóa; lần thứ hai là no-op và VCS không có diff mới.
- Build Android kiểm tra dữ liệu được serialize và code Editor không lọt vào Player, không dùng Game View trong Editor làm bằng chứng duy nhất.

## 16. Checklist bàn giao công cụ cho đội nội dung

| Câu hỏi | Tiêu chí đạt |
| --- | --- |
| Có phân biệt Preview và Apply một cách thực chất không? | Preview không mutate, Apply cần xác nhận và có thay đổi tường minh. |
| Scope có phải danh sách asset chính xác không? | Path/GUID được xem trước; package và multi-selection không bị sửa ngoài ý muốn. |
| Đã dùng SerializedProperty/Undo đúng chưa? | Undo/Redo, dirty state và Prefab override được kiểm thử. |
| Có ngăn stale plan và double-apply không? | Kiểm tra old values trước Apply; lần chạy lại là no-op. |
| Các callback có tránh tác dụng phụ không? | OnGUI/OnValidate/OnEnable/import không ghi dữ liệu ngoài ý định. |
| Batch có báo PARTIAL/FAILED đúng không? | Có applied/skipped/failed và hướng dẫn restore từ VCS. |
| Đã kiểm tra asset bytes, .meta, GUID và diff không? | Không thay asset/Scene ngoài allowlist, reference còn nguyên. |
| Test có dọn tài nguyên đúng phạm vi không? | Chỉ xóa asset test do test tạo; không ảnh hưởng Project thật. |
| Tool có chạy được sau reload và trên CI không? | EditMode tests, build test và VCS diff audit đạt. |
| Người dùng có thể tin kết quả Preview không? | Dữ liệu không đổi cho tới khi họ chủ động xác nhận. |

**Ghi nhớ:** với Editor Tool, sự an toàn không được suy ra từ việc “chỉ kiểm tra”. Hãy xây **phân tích thuần → Change Plan → xác nhận → ghi có Undo → readback và diff**, kiểm thử bằng asset tạm cùng các ca Prefab/Scene/import, và coi mỗi thao tác ngoài phạm vi là lỗi. Công cụ chỉ thực sự giúp dự án Unity phát triển nhanh hơn khi người làm nội dung có thể mở và dùng nó **mà không lo dữ liệu âm thầm bị thay đổi**.
