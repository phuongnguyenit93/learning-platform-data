# Tách mã Editor khỏi bản dựng runtime

Trong Unity, một công cụ có thể giúp nhà phát triển kiểm tra prefab, tạo scene mẫu, sinh asset hoặc bổ sung nút trong Inspector. Công cụ ấy chạy **trong Unity Editor**, còn trò chơi phát hành chạy trong **Player build** trên Windows, Android, iOS, Web hoặc thiết bị đích khác. Hai môi trường có quyền truy cập API và trách nhiệm hoàn toàn khác nhau.

Ví dụ, `AssetDatabase.FindAssets`, `EditorWindow`, `CustomEditor` và `BuildPipeline` thuộc **`UnityEditor`**: chúng hữu ích lúc biên tập, nhưng không phải API gameplay trong ứng dụng đã build. Nếu một `MonoBehaviour` thuộc scene vô tình phụ thuộc vào `UnityEditor`, project có thể chạy tốt trong Play Mode mà lại **không biên dịch được khi Build Player**. Tách mã đúng còn ngăn prefab chứa script Editor-only, giảm coupling giữa công cụ với logic gameplay và giúp kiểm thử trên thiết bị.

Bài thuộc chương **Công cụ Editor** của module `GAME_UNITY`. Mục tiêu là thiết kế ranh giới **Editor ↔ Runtime**, dùng thư mục `Editor`, **Assembly Definition** (`.asmdef`) và `#if UNITY_EDITOR` đúng trường hợp; thực hiện một validator asset bằng C# rồi kiểm tra ranh giới trong bản dựng thực tế.

## 1. Editor code và runtime code khác nhau ở đâu?

| Tiêu chí | Mã Editor | Mã runtime |
| --- | --- | --- |
| Mục đích | Tạo/kiểm tra nội dung, custom Inspector, menu công cụ, quy trình build | Gameplay, scene, GameObject, UI, physics, audio, save game |
| API thường gặp | `UnityEditor.AssetDatabase`, `EditorWindow`, `CustomEditor`, `PrefabUtility`, `MenuItem` | `UnityEngine.MonoBehaviour`, `SceneManager`, `AudioSource`, `Rigidbody`, `Application` |
| Nơi chạy | Trong Unity Editor và quá trình build/biên tập do Editor điều khiển | Trong Editor Play Mode **và** Player build |
| Dữ liệu đầu vào | Asset/project đang biên tập, đường dẫn `Assets/...`, cấu hình build | Nội dung được build/phân phối, dữ liệu runtime, dữ liệu lưu người chơi |
| Quyền thao tác | Có thể sửa/import asset và thay cấu hình dự án theo API Editor | Không có `AssetDatabase` để sửa project đã phát hành |
| Rủi ro khi đặt sai | Build lỗi do thiếu UnityEditor, thiếu script trên prefab, công cụ lẫn logic | Code gameplay khó kiểm thử, phụ thuộc nội dung chỉ tồn tại trong Editor |

**Điểm dễ nhầm:** `UnityEngine` vẫn được dùng trong Editor code (ví dụ dùng `GameObject` hoặc `Debug.Log`). Ngược lại, một script dùng `UnityEngine` chưa chắc chỉ là runtime nếu nó còn nhập `UnityEditor`. Tiêu chí là **assembly được build vào Player** và **API mà assembly ấy phụ thuộc**, không chỉ tên namespace của mọi dòng code.

### 1.1. Sơ đồ phụ thuộc đúng

```text
                UNITY EDITOR
┌────────────────────────────────────┐
│ Game.Editor                        │
│ Asset validator, CustomEditor,     │
│ EditorWindow, build checks         │
└───────────────┬────────────────────┘
                │ tham chiếu một chiều
                ▼
┌────────────────────────────────────┐
│ Game.Runtime                       │
│ Data model, ScriptableObject,      │
│ MonoBehaviour, gameplay components │
└───────────────┬────────────────────┘
                │
                ▼
         UNITY PLAYER BUILD
         chỉ dùng phần runtime
```

`Game.Editor` **được phép** tham chiếu kiểu dữ liệu/gameplay mà nó đang hỗ trợ. `Game.Runtime` **không được** tham chiếu ngược về `Game.Editor`; nếu gameplay cần kết quả từ công cụ, hãy để công cụ tạo **asset/serialized data dùng được ở runtime**, thay vì yêu cầu Player chạy `AssetDatabase`.

Ví dụ công cụ Editor quét prefab để xác minh enemy có cấu hình HP. Bản Player chỉ cần đọc `EnemyDefinition` đã được tạo sẵn; **không cần mang theo công cụ quét asset**.

## 2. Ba lớp bảo vệ ranh giới

### 2.1. Thư mục đặc biệt `Editor`

Trong các dự án dùng assembly mặc định, Unity nhận biết thư mục có tên **`Editor`** là nơi đặt script chỉ dành cho công cụ. Ví dụ:

```text
Assets/
└── Game/
    ├── Runtime/
    │   ├── EnemyDefinition.cs
    │   └── EnemySpawnPoint.cs
    └── Editor/
        └── EnemyDefinitionValidator.cs
```

Cách này đủ cho một dự án nhỏ **chưa phân tách assembly tùy chỉnh**. Nhưng với dự án có `.asmdef`, việc script thuộc assembly nào còn chịu ảnh hưởng ranh giới assembly và cấu hình platform của asmdef. **Không dựa duy nhất vào tên folder `Editor` để bảo đảm script bị loại khỏi Player trong mọi cấu trúc assembly.** Với hệ thống công cụ nghiêm túc, tạo **Editor-only asmdef** rõ ràng.

Đừng đặt `MonoBehaviour` bắt buộc cho gameplay bên trong thư mục/assembly Editor-only rồi gắn nó lên prefab hoặc scene: bản build không có loại script ấy, dẫn tới **Missing Script** hoặc chức năng bị mất.

### 2.2. Assembly Definition: tách ở mức biên dịch

**Assembly Definition** chia script thành những assembly có danh sách tham chiếu và nền tảng hợp lệ. Đây là lớp bảo vệ mạnh nhất trong workflow thông thường: tách Editor thành assembly được biên dịch **chỉ cho Editor**.

Ví dụ layout:

```text
Assets/Game/
├── Runtime/
│   ├── Game.Runtime.asmdef
│   ├── EnemyDefinition.cs
│   └── EnemySpawnPoint.cs
├── Editor/
│   ├── Game.Editor.asmdef
│   └── EnemyDefinitionValidator.cs
└── Content/Enemies/
    ├── Slime.asset
    └── Bat.asset
```

Nội dung minh họa của `Game.Runtime.asmdef`:

```json
{
  "name": "Game.Runtime",
  "rootNamespace": "Game.Runtime",
  "references": []
}
```

Nội dung minh họa của `Game.Editor.asmdef`:

```json
{
  "name": "Game.Editor",
  "rootNamespace": "Game.Editor",
  "references": ["Game.Runtime"],
  "includePlatforms": ["Editor"]
}
```

`Game.Editor` tham chiếu **`Game.Runtime`**, không phải ngược lại. `includePlatforms: ["Editor"]` giới hạn assembly công cụ vào môi trường Editor. Runtime asmdef không giới hạn nền tảng nên về nguyên tắc có thể biên dịch trên các target được dự án hỗ trợ, miễn là dependency của nó cũng tương thích.

**Chú ý:** `rootNamespace` chỉ hỗ trợ quy ước tạo mã; nó không tự đổi namespace trong những file C# đã viết. Ví dụ dưới đây khai báo rõ `namespace Game.Runtime` và `namespace Game.Editor` để code dễ theo dõi.

Khi tạo qua **Assets → Create → Assembly Definition**, hãy kiểm tra trong Inspector:
- `Game.Editor` có **Include Platforms = Editor**.
- `Game.Editor` có **Assembly Definition References = Game.Runtime**.
- `Game.Runtime` không tham chiếu `Game.Editor`, không phụ thuộc assembly chỉ dành Editor.
- Các package assembly được tham chiếu cũng phải hợp lệ trên nền tảng Player định phát hành.

Một asmdef không tự động đưa mọi script trong `Assets` vào nó; script phải nằm trong phạm vi thư mục/assembly đúng. Nếu một script vẫn được biên dịch trong assembly mặc định hoặc asmdef khác, cần sửa cấu trúc/references thay vì đoán từ tên file.

### 2.3. `#if UNITY_EDITOR`: chặn theo điều kiện biên dịch

Dùng preprocessor để chứa **một đoạn nhỏ** chỉ chạy/biên dịch trong Editor ở file runtime:

```csharp
using UnityEngine;

#if UNITY_EDITOR
using UnityEditor;
#endif

public sealed class SpawnDebugMarker : MonoBehaviour
{
    [SerializeField] private Transform spawnPoint;

#if UNITY_EDITOR
    [ContextMenu("Select Spawn Point")]
    private void SelectSpawnPoint()
    {
        if (spawnPoint != null)
            Selection.activeTransform = spawnPoint;
    }
#endif
}
```

Trong Player build, cả `using UnityEditor` và phương thức dùng `Selection` đều bị loại khỏi nhánh biên dịch. `SpawnDebugMarker` vẫn là một `MonoBehaviour` runtime hợp lệ nếu phần code còn lại không phụ thuộc Editor API.

**Không viết:**

```csharp
using UnityEditor; // Sai nếu dòng này luôn được compile trong runtime assembly.
using UnityEngine;

public sealed class BadSpawnLogic : MonoBehaviour
{
    private void Awake()
    {
        AssetDatabase.Refresh(); // Player không có AssetDatabase.
    }
}
```

`#if UNITY_EDITOR` là giải pháp thích hợp cho **đoạn nhỏ thực sự liên quan sát tới một kiểu runtime**. Nếu cả class là validator, custom Inspector, import processor hoặc build script, hãy chuyển nó sang **file/assembly Editor riêng**; không bọc cả dự án trong hàng trăm `#if`.

**Bẫy:** `UNITY_EDITOR` đúng **khi mã chạy trong Unity Editor**, kể cả Play Mode hoặc khi Inspector đang nhắm Build Target Android. Vì vậy Play Mode biên dịch thành công không chứng minh Player build sạch phụ thuộc Editor. Phải **Build Player thật** trên ít nhất target của dự án.

## 3. Ví dụ: Runtime sở hữu dữ liệu, Editor kiểm tra asset

Giả sử đội phát triển một game action có nhiều enemy prefab và asset định nghĩa chỉ số. Công cụ Editor cần tìm các `EnemyDefinition` thiếu prefab, ID hoặc HP không hợp lệ **trước khi build**. Trò chơi chạy không phải mang theo mã `AssetDatabase` để thực hiện việc ấy.

### 3.1. Runtime: EnemyDefinition.cs

Đặt trong `Assets/Game/Runtime/EnemyDefinition.cs`:

```csharp
using UnityEngine;

namespace Game.Runtime
{
    [CreateAssetMenu(
        fileName = "EnemyDefinition",
        menuName = "Game/Enemy Definition")]
    public sealed class EnemyDefinition : ScriptableObject
    {
        [SerializeField] private string enemyId;
        [SerializeField] private GameObject prefab;
        [SerializeField, Min(1)] private int maxHealth = 10;

        public string EnemyId => enemyId;
        public GameObject Prefab => prefab;
        public int MaxHealth => maxHealth;
    }
}
```

Các asset như `Slime.asset`, `Bat.asset` chứa **dữ liệu cấu hình**. `ScriptableObject` ở đây là loại runtime và có thể được Player đọc qua tham chiếu đã được đóng gói; **không cần `UnityEditor`** để truy cập giá trị của nó.

Một component runtime sử dụng định nghĩa:

```csharp
using UnityEngine;

namespace Game.Runtime
{
    public sealed class EnemySpawnPoint : MonoBehaviour
    {
        [SerializeField] private EnemyDefinition enemy;

        public void Spawn()
        {
            if (enemy == null || enemy.Prefab == null)
            {
                Debug.LogWarning(
                    "SpawnPoint thiếu enemy prefab.", this);
                return;
            }

            Instantiate(
                enemy.Prefab,
                transform.position,
                Quaternion.identity);
        }
    }
}
```

Gắn `EnemySpawnPoint` lên GameObject trong scene, gán `EnemyDefinition` ở Inspector. Prefab/scene tham chiếu tới asset runtime được Unity đưa vào Player theo quy tắc nội dung build. **Không đặt định nghĩa mà Player cần vào assembly Editor-only**, và không chỉ lấy nó qua `AssetDatabase.LoadAssetAtPath` lúc gameplay.

`MaxHealth` hiện thuộc cấu hình; khi tạo enemy thật, có thể tạo **runtime health state riêng cho mỗi instance**. Đừng viết máu hiện tại của enemy vào `EnemyDefinition` asset dùng chung.

### 3.2. Editor: EnemyDefinitionValidator.cs

Đặt trong `Assets/Game/Editor/EnemyDefinitionValidator.cs`, thuộc `Game.Editor.asmdef` đã giới hạn `Editor`:

```csharp
using System;
using System.Collections.Generic;
using Game.Runtime;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

namespace Game.Editor
{
    public static class EnemyDefinitionValidator
    {
        [MenuItem("Tools/Game/Validate Enemy Definitions")]
        public static void ValidateFromMenu()
        {
            int issues = CountIssues();

            if (issues == 0)
                Debug.Log("Enemy Definitions: hợp lệ.");
            else
                Debug.LogError(
                    "Enemy Definitions: " + issues + " vấn đề.");
        }

        public static int CountIssues()
        {
            string[] guids =
                AssetDatabase.FindAssets("t:EnemyDefinition");

            var ids = new HashSet<string>(
                StringComparer.OrdinalIgnoreCase);

            int issues = 0;

            foreach (string guid in guids)
            {
                string path =
                    AssetDatabase.GUIDToAssetPath(guid);

                EnemyDefinition definition =
                    AssetDatabase.LoadAssetAtPath<EnemyDefinition>(
                        path);

                if (definition == null)
                {
                    Debug.LogError(
                        "Không đọc được EnemyDefinition tại " + path);
                    issues++;
                    continue;
                }

                if (string.IsNullOrWhiteSpace(definition.EnemyId))
                {
                    Debug.LogError(
                        "Thiếu enemyId: " + path, definition);
                    issues++;
                }
                else if (!ids.Add(definition.EnemyId.Trim()))
                {
                    Debug.LogError(
                        "Trùng enemyId: " + definition.EnemyId,
                        definition);
                    issues++;
                }

                if (definition.Prefab == null)
                {
                    Debug.LogError(
                        "Thiếu prefab: " + path, definition);
                    issues++;
                }
                else if (!PrefabUtility.IsPartOfPrefabAsset(
                    definition.Prefab))
                {
                    Debug.LogError(
                        "Prefab phải là asset hợp lệ: " + path,
                        definition);
                    issues++;
                }

                if (definition.MaxHealth < 1)
                {
                    Debug.LogError(
                        "MaxHealth phải >= 1: " + path,
                        definition);
                    issues++;
                }
            }

            return issues;
        }
    }

    // Chỉ chạy trong Unity Editor, trước khi Build Player.
    public sealed class EnemyDefinitionPrebuild :
        IPreprocessBuildWithReport
    {
        public int callbackOrder => 0;

        public void OnPreprocessBuild(BuildReport report)
        {
            int issues = EnemyDefinitionValidator.CountIssues();

            if (issues > 0)
                throw new BuildFailedException(
                    "Build bị chặn: " + issues +
                    " EnemyDefinition chưa hợp lệ.");
        }
    }
}
```

**Luồng hoạt động:**

1. Lệnh **Tools → Game → Validate Enemy Definitions** hiện trong Unity Editor vì có `[MenuItem]`.
2. `AssetDatabase.FindAssets` tra các asset `EnemyDefinition`, kiểm tra ID, tham chiếu prefab và HP.
3. `Debug.LogError` nêu asset lỗi, giúp người làm nội dung sửa trong Inspector. Công cụ chỉ **đọc và thông báo**, không tự sửa asset hay thay đổi giá trị thiết kế.
4. `IPreprocessBuildWithReport` chạy trong quy trình build Editor; nếu có lỗi, nó ném `BuildFailedException` để dừng build trước khi phát hành.
5. `EnemyDefinitionPrebuild`, `AssetDatabase`, `PrefabUtility`, `MenuItem` và mã validator **không thuộc Player** do `Game.Editor.asmdef` chỉ có platform Editor.

Ví dụ cố tình minh họa **lỗi dữ liệu asset tĩnh**; nó không bảo đảm tất cả scene/prefab, ID spawn hay gameplay đã đúng. Có thể bổ sung kiểm tra catalog level, missing references, settings build và tính hợp lệ của scene bằng validator chuyên biệt khi dự án yêu cầu.

**Lưu ý phạm vi:** nếu game cố tình cho phép 0 `EnemyDefinition` (ví dụ scene/menu thử nghiệm), chương trình trên trả 0 vấn đề. Nếu dự án đòi ít nhất một asset, hãy thêm quy tắc `guids.Length > 0` rõ ràng thay vì mặc định mọi dự án phải có. Với nhiều nhóm/game mode, có thể cần ID duy nhất **trong từng catalog** thay vì toàn bộ project; đây là chính sách gameplay, không phải quy tắc của Unity.

### 3.3. Bước cấu hình để ví dụ chạy được

1. Tạo hai `.asmdef` bằng menu của Unity ở đúng `Runtime/` và `Editor/`.
2. Đặt `Game.Editor` là Editor-only và thêm reference tới `Game.Runtime`.
3. Lưu hai script runtime và script Editor đúng vị trí; đợi Unity biên dịch xong, xem Console để xử lý sai assembly reference nếu có.
4. Tạo một `EnemyDefinition` từ **Assets → Create → Game → Enemy Definition**; gán ID, max HP, prefab asset.
5. Gọi **Tools → Game → Validate Enemy Definitions**; thử để prefab trống hoặc ID trùng để xem lỗi trong Console.
6. Gắn `EnemySpawnPoint` vào một scene có trong danh sách build, kéo asset vào Inspector rồi build Player theo target thật.
7. Xác nhận game có thể instantiate prefab mà **không cần UnityEditor/AssetDatabase**; khi sửa sai asset và build lại, prebuild validator phải dừng build.

Nếu một assembly không thấy `Game.Runtime.EnemyDefinition`, hãy kiểm tra **asmdef references và scope của file** trước khi thêm `using`. `using Game.Runtime;` chỉ import namespace; nó **không cấp quyền tham chiếu assembly** nếu `Game.Editor` chưa khai báo dependency.

## 4. Chọn Editor folder, asmdef hay #if trong tình huống nào?

| Tình huống | Cách nên dùng | Vì sao |
| --- | --- | --- |
| Dự án nhỏ, script CustomEditor đơn giản, không có asmdef tùy chỉnh | File trong thư mục `Editor/` | Theo quy ước đặc biệt của Unity trong assembly mặc định |
| Nhóm có công cụ riêng, nhiều module hoặc CI | **Editor-only asmdef** và references một chiều | Ranh giới biên dịch rõ; dễ kiểm tra dependency |
| Một vài dòng debug hỗ trợ biên tập ngay trong MonoBehaviour runtime | `#if UNITY_EDITOR` bao quanh đoạn sử dụng `UnityEditor` | Tránh tách file vì một đoạn nhỏ, Player không compile đoạn ấy |
| Validator asset, menu tools, `EditorWindow`, `CustomEditor`, importer | File/class trong Editor-only assembly | Toàn bộ trách nhiệm chỉ tồn tại lúc biên tập |
| Dữ liệu sinh từ Editor cần được game sử dụng | Editor tool **tạo/ghi asset runtime** hợp lệ | Player đọc dữ liệu đã build, không chạy công cụ sinh |
| Script chung về công thức/math/DTO cho editor và gameplay | Runtime assembly không tham chiếu Editor | Cả hai phía dùng một contract chung mà không kéo UnityEditor vào Player |

Dùng `#if UNITY_EDITOR` quá nhiều khiến một class khó đọc vì nhiều nhánh biên dịch. Ngược lại, tách một method chỉ vẽ chỉ báo debug thành một framework Editor lớn có thể làm tăng chi phí bảo trì. **Ranh giới phụ thuộc mới là nguyên tắc chính**; cách tổ chức file tùy quy mô dự án.

## 5. Những chỗ phụ thuộc Editor có thể bị ẩn

### 5.1. Dùng UnityEditor trong hàm runtime

Một lỗi dễ gặp:

```csharp
public void SaveGame()
{
    // Sai: AssetDatabase không tồn tại trong Player.
    // AssetDatabase.CreateAsset(saveState, "Assets/Save.asset");
}
```

Đây không chỉ là lỗi `using UnityEditor`. **Khái niệm lưu cũng sai chỗ**: asset trong `Assets/` là nội dung làm việc của Editor, không phải vùng lưu bền vững của người chơi. Khi game chạy, hãy thiết kế DTO và nơi lưu như `Application.persistentDataPath` hoặc API nền tảng phù hợp, không gọi công cụ tạo asset Editor.

### 5.2. Editor-only component bị gắn lên prefab/scene

`EditorWindow` và `CustomEditor` phục vụ công cụ, không nên là component gameplay. Nếu một class kế thừa `MonoBehaviour` chỉ được compile trong assembly Editor rồi bị gắn vào prefab, build có thể gặp **Missing Script** vì Player không có class ấy.

Hãy để prefab chứa **component runtime**. Editor tool có thể **chỉnh thuộc tính của component runtime** qua `SerializedObject`/`SerializedProperty` trong Editor nhưng không trở thành một thành phần bắt buộc của prefab khi game chạy.

### 5.3. API Editor bị che bởi interface hoặc reflection

Đổi `AssetDatabase` sang một phương thức `IAssetLookup.Find(...)` **không đủ** nếu implementation runtime vẫn gọi API Editor. Interface là cách tổ chức dependency, còn **assembly và implementation dùng trong Player** vẫn phải độc lập với UnityEditor.

Tương tự, dùng reflection để gọi một lớp Editor-only trong Player không biến API đó thành hợp lệ. Nếu runtime cần dữ liệu, hãy chuyển dữ liệu thành **ScriptableObject/serialized asset/Addressables hoặc cơ chế phân phối nội dung phù hợp** ngay từ bước build.

### 5.4. Đường dẫn asset không phải dữ liệu runtime

Editor tool có thể gọi:

```csharp
string path = AssetDatabase.GUIDToAssetPath(guid);
```

`path` thường là đường dẫn tương đối như `Assets/Game/Content/Enemies/Slime.asset`, có ý nghĩa đối với AssetDatabase trong dự án Editor. Player **không phải một bản sao có thể duyệt nguyên vẹn thư mục Assets**. Nếu game cần load nội dung động, hãy dùng **tham chiếu serialized, Resources (khi có chủ đích), Addressables/AssetBundle hoặc content catalog** phù hợp thay vì mang đường dẫn `Assets/...` sang runtime.

### 5.5. Các callback chạy ngoài Play Mode

`[InitializeOnLoad]`, `AssetPostprocessor`, `EditorApplication.update`, `[ExecuteAlways]` và `OnValidate` phục vụ những lifecycle khác nhau. Một số script/callback có thể chạy khi mở project, thay asset hoặc cập nhật Inspector, **không cần nhấn Play**. Hãy tránh để công cụ âm thầm sửa asset hoặc lưu scene ngoài ý muốn:

- Editor callbacks cần kiểm tra điều kiện, hạn chế thao tác tốn kém.
- Nếu subscribe `EditorApplication.update`, phải có chính sách unsubscribe và tránh đăng ký trùng khi domain reload/khởi tạo lại.
- Để người dùng chủ động chọn lệnh khi công cụ có thể thay hàng loạt prefab.
- Nếu tự động sửa serialized properties, sử dụng quy trình Undo/dirty/save thích hợp và có test trên bản copy project/asset.

**`OnValidate` không phải vòng kiểm tra bắt buộc trên Player.** Nó hỗ trợ phát hiện dữ liệu không hợp lệ trong Editor, nhưng không thể thay thế validation runtime cho dữ liệu đến từ save game, mạng hay thiết bị người chơi.

## 6. Kiểm chứng việc tách mã khi build và chạy Player

Đừng dừng ở thông báo “Compile succeeded” trong Unity Editor. Một bài kiểm chứng có giá trị gồm ba tầng:

### 6.1. Kiểm tra cấu trúc trước build

- `Game.Runtime` không có reference tới `Game.Editor` hoặc assembly Editor-only.
- `Game.Editor` có platform **Editor**, không phải Any Platform.
- Mọi `UnityEditor` import/type đều ở assembly Editor-only hoặc trong nhánh `#if UNITY_EDITOR` đúng.
- Scene và prefab chỉ gắn component **runtime** mà Player cần.
- Asset/scene cần cho gameplay được tham chiếu, nằm trong danh sách scene/content build thích hợp; không chỉ tồn tại trong thư mục dự án Editor.

Không chỉ dùng tìm kiếm chuỗi `UnityEditor` rồi tuyên bố an toàn: phụ thuộc có thể đến từ package, asmdef reference, kiểu trong serialized field hoặc code sinh tự động.

### 6.2. Thử Build Player thật

1. Chọn **một target phát hành thực tế**, ví dụ Windows Standalone, Android hoặc iOS, trong Build Profiles/Build Settings tùy phiên bản Unity.
2. Cho Editor biên dịch các assembly hợp lệ với target; chạy validator trước build và sửa các asset báo lỗi.
3. Thực hiện **Build/Development Build**. Nếu xuất hiện lỗi `The type or namespace name 'UnityEditor' could not be found`, tìm script runtime đang dùng API Editor hoặc assembly/reference bị cấu hình sai.
4. Chạy Player, mở scene, spawn enemy, chuyển scene và thử các hệ thống `MonoBehaviour`, physics, audio, UI, save game cơ bản.
5. Kiểm tra **Player log và Console build**: không có Missing Script hoặc tham chiếu asset thất lạc. Nếu game dùng IL2CPP, xác nhận build và chạy trên backend đó thay vì chỉ dựa vào Mono Editor.
6. Nếu hỗ trợ nhiều nền tảng, lặp lại trên mỗi target quan trọng; một API/file I/O/plugin có thể tương thích Windows nhưng không hợp lệ trên mobile/WebGL/console.

Có thể dùng build automation/CI với `BuildPipeline.BuildPlayer`, nhưng script tự động hóa build **phải nằm ở Editor-only assembly**. CI cần trả kết quả thất bại rõ nếu validator hoặc Player compilation lỗi; không chỉ dựa vào log “tool chạy xong”.

### 6.3. Phân biệt “đã loại mã khỏi build” và “đã tối ưu Player”

Việc đặt validator vào Editor-only assembly giúp mã `AssetDatabase`/Inspector tool không được biên dịch vào Player. Tuy nhiên:

- **Asset runtime do tool tạo** vẫn có thể được đưa vào build nếu được tham chiếu hoặc được cơ chế phân phối nội dung chọn.
- Texture, AudioClip, prefab và scene mới là nguồn chi phí bộ nhớ/kích thước đáng kể; loại script Editor không tự giải quyết mọi vấn đề hiệu năng.
- Runtime `ScriptableObject` và `MonoBehaviour` vẫn có CPU/memory cost theo cách game dùng chúng.
- Sử dụng **Build Report, Unity Profiler và Memory Profiler** theo phiên bản hiện tại để đo kích thước nội dung, thời gian load, CPU/GC và đỉnh bộ nhớ trên thiết bị đích.

Tách Editor/runtime chủ yếu giúp **đúng kiến trúc và tính tương thích Player**, sau đó mới có thể hỗ trợ giảm những phụ thuộc/kích thước mã không cần thiết.

## 7. Quy trình sửa lỗi và kiểm tra nhanh

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Play Mode tốt nhưng Build Player lỗi `UnityEditor` | Editor API nằm trong runtime assembly | Chuyển code sang Editor-only asmdef hoặc bọc nhánh nhỏ với `#if UNITY_EDITOR` |
| Script Editor không thấy `EnemyDefinition` | Thiếu reference `Game.Editor → Game.Runtime` | Sửa asmdef references; kiểm tra namespace |
| Sau build prefab báo Missing Script | Prefab gắn MonoBehaviour chỉ compile trong Editor | Đặt component gameplay trong runtime assembly và sửa prefab |
| Mã `MenuItem` không xuất hiện | File không thuộc Editor assembly, lỗi compile hoặc menu khai báo sai | Kiểm tra Console, asmdef platform và tên phương thức static |
| Validator hoạt động nhưng build vẫn có dữ liệu sai | Validator chưa chạy trong pipeline hoặc kiểm tra thiếu quy tắc | Dùng prebuild hook/CI và kiểm thử dữ liệu phù hợp |
| Player không load asset theo đường dẫn `Assets/...` | Dùng AssetDatabase path như runtime path | Dùng reference/content distribution runtime đúng |
| Tắt Editor-only asmdef làm mất gameplay | Một phần logic thực đã đặt trong công cụ | Di chuyển logic gameplay vào runtime; Editor tool chỉ hỗ trợ |
| Mã đã bọc `#if` nhưng vẫn build lỗi | Type/attribute/using khác vẫn tham chiếu Editor ngoài nhánh | Kiểm tra toàn bộ declaration và assembly phụ thuộc |
| Công cụ tự chạy rồi làm bẩn prefab hàng loạt | Editor callback có side effect khi import/domain reload | Thêm điều kiện, Undo, xác nhận và hạn chế auto-write |
| Sửa Editor code mỗi lần làm recompile quá nhiều | Runtime và Editor chưa chia assembly hợp lý | Dùng asmdef và dependency graph đơn giản, đo thời gian biên dịch |

## 8. Bài thực hành: đưa công cụ kiểm tra prefab ra khỏi Player

### 8.1. Bối cảnh và dữ kiện

Một trò chơi Unity có:

- `Assets/Game/Runtime/EnemyDefinition.cs`: asset cấu hình với `enemyId`, `prefab`, `maxHealth`.
- `Assets/Game/Runtime/EnemySpawnPoint.cs`: tạo enemy trong scene bằng `Instantiate`.
- `Assets/Game/Tools/EnemyDefinitionValidator.cs`: đang gọi `AssetDatabase.FindAssets` và `PrefabUtility`, nhưng chưa có thư mục `Editor` hoặc asmdef riêng.
- Trong thư mục cấu hình có ba asset: `Slime.asset` ID `slime`, HP 20, prefab hợp lệ; `Bat.asset` ID `bat`, HP 12, **không có prefab**; `SlimeElite.asset` ID `SLIME`, HP 40, prefab hợp lệ.
- Dự án coi `enemyId` là **không phân biệt chữ hoa/chữ thường** và yêu cầu duy nhất trong toàn project. Player build dự kiến chạy trên Windows và Android.

**Yêu cầu:**

1. Phân loại file nào thuộc runtime, file nào thuộc Editor, giải thích hướng tham chiếu assembly.
2. Đề xuất layout folder và nội dung chính của `Game.Runtime.asmdef`, `Game.Editor.asmdef`; chỉ ra assembly nào có `includePlatforms = ["Editor"]`.
3. Xác định các lỗi mà validator trong ví dụ ở mục 3 sẽ phát hiện từ ba asset đã cho.
4. Nếu `EnemySpawnPoint` gọi `AssetDatabase.LoadAssetAtPath` trong `Start()`, vì sao Play Mode có thể hoạt động nhưng Android Player không biên dịch hoặc không chạy như mong đợi? Sửa bằng cách nào?
5. Nêu tình huống có thể dùng `#if UNITY_EDITOR` ngay trong class runtime mà không cần chuyển toàn bộ class sang Editor assembly.
6. Thiết kế checklist kiểm tra **build thật** để xác nhận không còn `UnityEditor` dependency, Missing Script và asset tham chiếu sai.

### 8.2. Tự đối chiếu

**Câu 1.** `EnemyDefinition` và `EnemySpawnPoint` thuộc runtime; validator thuộc Editor. `Game.Editor` cần tham chiếu `Game.Runtime` để đọc `EnemyDefinition`, nhưng `Game.Runtime` **không tham chiếu ngược** tới `Game.Editor`.

**Câu 2.** Đặt runtime scripts trong `Assets/Game/Runtime`, validator trong `Assets/Game/Editor`. Tạo asmdef `Game.Runtime` không giới hạn Editor-only; tạo asmdef `Game.Editor` có `includePlatforms: ["Editor"]` và `references: ["Game.Runtime"]`. Kiểm tra assembly references trong Inspector.

**Câu 3.** `Bat.asset` bị lỗi **thiếu prefab**. `SlimeElite.asset` có ID `SLIME` trùng `slime` theo `StringComparer.OrdinalIgnoreCase`, nên phát hiện lỗi **trùng ID**. `Slime.asset` hợp lệ theo dữ kiện; `maxHealth` cả ba đều lớn hơn 0 nên không lỗi ở quy tắc HP.

**Câu 4.** `AssetDatabase` chỉ thuộc UnityEditor, không có trong Player; `Assets/...` là đường dẫn dự án lúc biên tập, không phải API load asset runtime. Sửa bằng cách kéo `EnemyDefinition` vào serialized field của `EnemySpawnPoint`, hoặc dùng cơ chế phân phối dữ liệu runtime (Addressables/asset references) phù hợp.

**Câu 5.** Một nút `ContextMenu` hoặc thao tác chọn object chỉ dành Editor có thể được bọc đúng cả `using UnityEditor` và method liên quan trong `#if UNITY_EDITOR`. GameObject vẫn cần component runtime nên không tách toàn bộ class sang assembly Editor.

**Câu 6.** Kiểm tra references và platforms của hai asmdef; build Windows **và** Android; xem compile errors và Player logs; mở scene có enemy, spawn prefab, kiểm tra không Missing Script; chạy validator cố ý với asset lỗi để xác nhận prebuild chặn, sau khi sửa thì build thành công; đo memory/CPU cơ bản trong Development Build.

### 8.3. Tiêu chí hoàn thành

- Phân biệt được **API Editor** và **API runtime** cùng quyền truy cập/đường dẫn của từng môi trường.
- Tạo được thư mục `Editor`, cấu hình asmdef Editor-only và dependency **một chiều**.
- Dùng `#if UNITY_EDITOR` đúng phạm vi, không dựa vào Play Mode để xác nhận Player compilation.
- Chuyển dữ liệu công cụ sinh thành **asset runtime hợp lệ**, không dùng `AssetDatabase` trong gameplay.
- Viết và chạy được validator bằng `MenuItem`/prebuild hook, không đưa công cụ vào bản dựng.
- Kiểm tra build trên thiết bị đích, scene/prefab, Player log và các lỗi tham chiếu assembly.

**Kết quả cần đạt:** người học biết tổ chức các công cụ biên tập Unity tách khỏi gameplay bằng ranh giới assembly và compile condition rõ ràng, xây dựng validator asset chỉ chạy trong Editor, cho runtime truy cập dữ liệu đã phát hành mà không cần `UnityEditor`, đồng thời chứng minh tính đúng đắn qua Build Player thật và kiểm thử scene/prefab trên thiết bị đích.
