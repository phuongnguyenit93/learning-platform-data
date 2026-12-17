# Tự động hóa kiểm tra import bằng quy tắc của dự án Unity

> **Chương:** Import tài nguyên  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi Unity, tổ chức scene, GameObject và prefab, lập trình hành vi C# với `MonoBehaviour`, tích hợp vật lý, hình ảnh, animation, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển yêu cầu kỹ thuật dành cho texture, model và audio thành **quy tắc import có phạm vi, giá trị mong đợi và lý do**.
2. Sử dụng `AssetPostprocessor` để tự áp đặt cấu hình của `TextureImporter` và `ModelImporter` khi asset được import.
3. Viết công cụ **audit** đọc import settings đã lưu, phát hiện sai lệch và xuất kết quả PASS/FAIL trong Editor hoặc CI.
4. Phân biệt việc **tự áp quy tắc**, **kiểm tra độc lập** và **Reimport**; tránh sửa asset ngoài phạm vi hoặc gây vòng lặp import.
5. Quản lý ngoại lệ, quy tắc theo platform và thay đổi policy bằng version control.
6. Đánh giá hệ quả tới kích thước build, bộ nhớ, chất lượng hình ảnh và frame time thực tế.

## 1. Vấn đề: cùng nguồn ảnh nhưng import không nhất quán

Giả sử một game Unity có vài trăm texture HUD, mô hình 3D, normal map và âm thanh. Một thành viên nhập icon UI nhưng quên tắt mipmaps; người khác bật Read/Write trên toàn bộ model; normal map bị nhập như ảnh màu; asset được chuyển folder nhưng vẫn giữ cài đặt cũ. Kết quả có thể là **build nặng hơn, bộ nhớ tăng, hình ảnh sai** hoặc lỗi chỉ lộ ra trên Android.

Thay vì nhắc mọi người kiểm tra Import Settings bằng tay, dự án định nghĩa:

```text
Tài nguyên nguồn (PNG, FBX, WAV)
           |
           v
Unity AssetImporter
           |
           +-- AssetPostprocessor: áp quy tắc theo nhóm
           |
           v
Imported asset + .meta
           |
           +-- Project Import Audit: so sánh với policy
           |
           +--> PASS: được phép đi tiếp tới build
           |
           +--> FAIL: nêu asset path + field sai
```

**Phải có cả hai nhánh:** postprocessor giúp asset mới đúng mặc định; audit kiểm tra asset đã tồn tại từ trước, asset bị chỉnh thủ công và những thay đổi policy chưa được Reimport. Một công cụ chỉ **âm thầm sửa** sẽ khiến lỗi khó truy vết; một công cụ chỉ **cảnh báo** thì dễ làm tăng công sửa tay.

## 2. Xác định policy có thể kiểm chứng

Trong dự án thực hành, đặt tài nguyên dưới:

```text
Assets/
└── GameArt/
    ├── Textures/
    │   ├── UI/                  icon, HUD sprite
    │   └── World/
    │       ├── Normals/         normal map
    │       └── ...              albedo môi trường
    └── Models/
        └── Environment/         model tĩnh
```

Ví dụ **policy v1**:

| Nhóm | Kiểu/đặc điểm import | Mipmaps | Read/Write | Max size | Compression |
| --- | --- | --- | --- | ---: | --- |
| `Textures/UI/` | Sprite, sRGB | Off | Off | 1024 | Uncompressed (demo) |
| `Textures/World/` | Default, sRGB | On | Off | 2048 | Compressed |
| `Textures/World/Normals/` | NormalMap, dữ liệu tuyến tính | On | Off | 2048 | Compressed |
| `Models/Environment/` | Model tĩnh, không đọc vertex CPU | — | Off | — | Theo pipeline model |

Các giá trị chỉ để minh họa **cách định nghĩa và thực thi quy tắc**, không phải preset tối ưu cho mọi dự án. Icon UI rất lớn, 3D UI, atlas, lightmap, HDRI, texture mask và model phải đọc mesh runtime có thể cần chính sách riêng.

### 2.1. Ba đặc tính của một rule tốt

- **Có phạm vi:** tên folder hoặc metadata xác định rõ asset nào chịu quy tắc. Không chỉnh `Assets/ThirdParty/` chỉ vì nó cũng là texture.
- **Có điều kiện đo được:** ví dụ `isReadable == false`, `mipmapEnabled == true`, `textureType == NormalMap`. “Nhập cho nhẹ” không đủ để audit.
- **Có thứ tự ưu tiên:** `World/Normals/` nằm bên trong `World/`, nên kiểm tra Normal **trước** World chung.

**Giá trị chuẩn khác giới hạn:** nếu yêu cầu “max size không vượt 1024”, giá trị 512 vẫn đạt. Bài này kiểm tra **bằng đúng** 1024 để đơn giản hóa quy tắc v1. Một dự án có chính sách “không vượt” nên dùng so sánh `<= 1024` thay vì equality.

## 3. Chọn hook đúng trong Unity Editor

| API/hook | Thời điểm | Trách nhiệm phù hợp |
| --- | --- | --- |
| `OnPreprocessTexture` | Trước khi Unity import texture. | Chỉnh `TextureImporter` của asset đang được nhập. |
| `OnPreprocessModel` | Trước khi Unity import model. | Chỉnh `ModelImporter` của asset đang được nhập. |
| `OnPostprocessAllAssets` | Sau một đợt import/move/delete. | Ghi nhận asset vừa đổi, lập lịch kiểm tra; không reimport đệ quy. |
| `AssetImporter.GetAtPath` | Khi audit hoặc tooling yêu cầu. | Đọc settings importer hiện có. |
| `AssetDatabase.FindAssets` | Trong Editor tooling. | Quét asset trong những folder được quản lý. |
| `AssetDatabase.ImportAsset` | Khi người dùng/tool thực hiện Reimport. | Áp lại policy cho asset cũ ở thời điểm có kiểm soát. |

Những API trong namespace `UnityEditor` không được chạy trong Player build. Đặt code minh họa trong `Assets/Editor/` hoặc Editor-only assembly definition. Không tham chiếu các kiểu này từ script gameplay, AI, camera hoặc `MonoBehaviour` dùng ở runtime.

**Tự sửa ≠ kiểm tra:** `OnPreprocessTexture` sẽ xử lý asset được import **vào thời điểm đó**. Nếu bạn sửa rule code, không nên giả định Unity tự Reimport tất cả asset đã có; kiểm tra bằng audit và Reimport có chủ đích.

## 4. Tạo nguồn quy tắc dùng chung

Trong project thực hành, tạo file **`Assets/Editor/GameImportPolicy.cs`**. Bài học chỉ minh họa mã; không yêu cầu tạo file ngoài cặp bài học đang được viết.

```csharp
using System;
using System.Collections.Generic;
using UnityEditor;

internal enum TextureCategory
{
    None,
    Ui,
    WorldColor,
    WorldNormal
}

internal struct TextureRule
{
    public TextureImporterType Type;
    public bool Mipmaps;
    public bool Readable;
    public bool Srgb;
    public int MaxSize;
    public TextureImporterCompression Compression;
}

internal static class GameImportPolicy
{
    public const string TextureRoot = "Assets/GameArt/Textures";
    public const string EnvironmentModelRoot =
        "Assets/GameArt/Models/Environment/";

    private const string UiRoot =
        "Assets/GameArt/Textures/UI/";
    private const string WorldRoot =
        "Assets/GameArt/Textures/World/";
    private const string NormalRoot =
        "Assets/GameArt/Textures/World/Normals/";

    public static TextureCategory Classify(string assetPath)
    {
        // Rule đặc thù PHẢI đứng trước rule World chung.
        if (assetPath.StartsWith(
                NormalRoot, StringComparison.Ordinal))
            return TextureCategory.WorldNormal;

        if (assetPath.StartsWith(
                UiRoot, StringComparison.Ordinal))
            return TextureCategory.Ui;

        if (assetPath.StartsWith(
                WorldRoot, StringComparison.Ordinal))
            return TextureCategory.WorldColor;

        return TextureCategory.None;
    }

    public static bool IsEnvironmentModel(string assetPath)
    {
        return assetPath.StartsWith(
            EnvironmentModelRoot, StringComparison.Ordinal);
    }

    public static TextureRule RuleFor(TextureCategory category)
    {
        switch (category)
        {
            case TextureCategory.Ui:
                return new TextureRule
                {
                    Type = TextureImporterType.Sprite,
                    Mipmaps = false,
                    Readable = false,
                    Srgb = true,
                    MaxSize = 1024,
                    Compression =
                        TextureImporterCompression.Uncompressed
                };

            case TextureCategory.WorldNormal:
                return new TextureRule
                {
                    Type = TextureImporterType.NormalMap,
                    Mipmaps = true,
                    Readable = false,
                    Srgb = false,
                    MaxSize = 2048,
                    Compression =
                        TextureImporterCompression.Compressed
                };

            default: // WorldColor; chỉ gọi sau khi Classify.
                return new TextureRule
                {
                    Type = TextureImporterType.Default,
                    Mipmaps = true,
                    Readable = false,
                    Srgb = true,
                    MaxSize = 2048,
                    Compression =
                        TextureImporterCompression.Compressed
                };
        }
    }

    public static void Apply(TextureImporter importer, TextureRule rule)
    {
        importer.textureType = rule.Type;
        importer.mipmapEnabled = rule.Mipmaps;
        importer.isReadable = rule.Readable;
        importer.sRGBTexture = rule.Srgb;
        importer.maxTextureSize = rule.MaxSize;
        importer.textureCompression = rule.Compression;
    }

    public static List<string> Validate(
        TextureImporter importer, TextureRule rule)
    {
        var mismatches = new List<string>();

        if (importer.textureType != rule.Type)
            mismatches.Add("textureType");
        if (importer.mipmapEnabled != rule.Mipmaps)
            mismatches.Add("mipmapEnabled");
        if (importer.isReadable != rule.Readable)
            mismatches.Add("isReadable");
        if (importer.sRGBTexture != rule.Srgb)
            mismatches.Add("sRGBTexture");
        if (importer.maxTextureSize != rule.MaxSize)
            mismatches.Add("maxTextureSize");
        if (importer.textureCompression != rule.Compression)
            mismatches.Add("textureCompression");

        return mismatches;
    }
}
```

**Một nguồn chân lý:** `Apply` và `Validate` đều nhận cùng `TextureRule`. Khi đổi yêu cầu, không phải sửa một bộ điều kiện trong postprocessor rồi quên cập nhật audit.

**Giới hạn cố ý:** `Classify` dựa vào **đường dẫn chuẩn** và không phân biệt lightmap/HDRI/roughness mask nếu chúng nằm sai nhóm. Phân loại đó cần folder/rule khác hoặc ngoại lệ được xem xét. `Srgb` của normal map dùng `false` để mô tả mục đích dữ liệu; khi Unity đổi importer type, một số lựa chọn có thể được áp/giới hạn tự động theo phiên bản Editor, nên hãy kiểm tra importer thực tế sau Reimport.

## 5. Tự áp rule trước mỗi lần import

Tạo file **`Assets/Editor/GameAssetPostprocessor.cs`**:

```csharp
using UnityEditor;

public sealed class GameAssetPostprocessor : AssetPostprocessor
{
    private void OnPreprocessTexture()
    {
        TextureCategory category =
            GameImportPolicy.Classify(assetPath);

        if (category == TextureCategory.None)
            return;

        var importer = assetImporter as TextureImporter;
        if (importer == null)
            return;

        TextureRule rule = GameImportPolicy.RuleFor(category);
        GameImportPolicy.Apply(importer, rule);
    }

    private void OnPreprocessModel()
    {
        if (!GameImportPolicy.IsEnvironmentModel(assetPath))
            return;

        var importer = assetImporter as ModelImporter;
        if (importer == null)
            return;

        // Chỉ dành cho model cảnh trí không cần đọc mesh từ CPU.
        importer.isReadable = false;
    }
}
```

### 5.1. Tại sao cách này an toàn hơn chỉnh từng asset?

- Mọi texture trong cùng nhóm đều nhận giá trị chính sách như nhau.
- Không vô tình áp `Sprite` lên texture thế giới hoặc `NormalMap` lên icon UI.
- Model chỉ bị tắt Read/Write khi nằm đúng folder `Environment/`.
- Áp lặp một rule không làm giá trị tăng/giảm liên tục: đây là tính **idempotent**.
- Không cần gọi `AssetDatabase.Refresh` hay tạo một file mới trong callback.

**Tránh vòng lặp:** trong `OnPreprocessTexture` hay `OnPreprocessModel`, **không gọi `AssetImporter.SaveAndReimport` hoặc `AssetDatabase.ImportAsset` cho chính asset đang import**. Unity đã bắt đầu xử lý asset đó; tự kích hoạt thêm import có thể gây lỗi reentrancy hoặc lặp vô hạn.

**Không ép mọi model:** model phải đọc mesh CPU để biến dạng, trích vertex, sinh hình học runtime hoặc một thuật toán riêng có thể cần Read/Write bật. Hãy đặt chúng trong nhóm khác hoặc đưa vào danh sách ngoại lệ. Tương tự, đừng tắt import animation/materials của mọi FBX chỉ để tiết kiệm bộ nhớ nếu pipeline chưa xác nhận nhu cầu.

## 6. Audit độc lập để phát hiện asset cũ hoặc bị sửa tay

Tạo file **`Assets/Editor/GameImportAudit.cs`**:

```csharp
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

public static class GameImportAudit
{
    [MenuItem("Tools/Game/Import/Audit Rules")]
    public static void RunFromMenu()
    {
        int issues = Audit();
        if (issues == 0)
            Debug.Log("Import audit PASS");
        else
            Debug.LogError("Import audit FAIL: " + issues + " lỗi.");
    }

    // Public static entry point để chạy bằng -executeMethod.
    public static void RunCi()
    {
        int issues = Audit();
        EditorApplication.Exit(issues == 0 ? 0 : 1);
    }

    private static int Audit()
    {
        int inspected = 0;
        int issues = 0;

        if (!AssetDatabase.IsValidFolder(
                GameImportPolicy.TextureRoot))
        {
            Debug.LogError(
                "Folder không tồn tại: " +
                GameImportPolicy.TextureRoot);
            return 1;
        }

        string[] textureGuids = AssetDatabase.FindAssets(
            "", new[] { GameImportPolicy.TextureRoot });

        foreach (string guid in textureGuids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            TextureCategory category =
                GameImportPolicy.Classify(path);

            if (category == TextureCategory.None)
                continue;

            var importer = AssetImporter.GetAtPath(path)
                as TextureImporter;
            if (importer == null)
                continue;

            inspected++;
            TextureRule expected =
                GameImportPolicy.RuleFor(category);
            List<string> mismatches =
                GameImportPolicy.Validate(importer, expected);

            if (mismatches.Count > 0)
            {
                issues += mismatches.Count;
                Debug.LogError(
                    "[IMPORT_RULE] " + path +
                    " | field sai: " +
                    string.Join(", ", mismatches));
            }
        }

        string modelFolder =
            GameImportPolicy.EnvironmentModelRoot.TrimEnd('/');
        if (!AssetDatabase.IsValidFolder(modelFolder))
        {
            issues++;
            Debug.LogError("Folder không tồn tại: " + modelFolder);
        }
        else
        {
            string[] modelGuids = AssetDatabase.FindAssets(
                "", new[] { modelFolder });

            foreach (string guid in modelGuids)
            {
                string path = AssetDatabase.GUIDToAssetPath(guid);
                if (!GameImportPolicy.IsEnvironmentModel(path))
                    continue;

                var importer = AssetImporter.GetAtPath(path)
                    as ModelImporter;
                if (importer == null)
                    continue;

                inspected++;
                if (importer.isReadable)
                {
                    issues++;
                    Debug.LogError(
                        "[IMPORT_RULE] " + path +
                        " | isReadable phải = false");
                }
            }
        }

        Debug.Log("Audit inspected=" + inspected +
            "; issues=" + issues);
        return issues;
    }
}
```

### 6.1. Đọc kết quả và sửa đúng cách

1. Tạo đủ folder policy trong scene/project thực hành.
2. Import ít nhất một asset thuộc mỗi nhóm, chạy **Tools > Game > Import > Audit Rules**.
3. Nếu báo lỗi, mở asset được nêu, kiểm tra đường dẫn, loại importer và field sai.
4. Nếu asset **đáng ra** thuộc nhóm đó, chọn **Reimport** hoặc chạy một lệnh reimport riêng trên danh sách đã review.
5. Nếu asset **cần ngoại lệ**, tạo policy/nhóm riêng chứ không lén thay field sau mỗi lần import.
6. Chạy audit lại và xem Console. PASS khi không còn vấn đề trong phạm vi đã khai báo.

Audit **không tự sửa asset** và không tự Reimport. Kết quả trả về là **số field sai**, không nhất thiết bằng số asset sai: một texture sai ba field được tính là ba vấn đề. Phần mềm quản lý có thể bổ sung đếm số asset vi phạm riêng.

**Tình huống kiểm chứng:** nếu một icon trong `Textures/UI/` đang lưu `textureType = Default`, audit phải báo `textureType`. Khi Reimport, postprocessor chuyển về Sprite; audit sau đó nên PASS. Nếu asset đổi folder từ World sang UI, cần kiểm tra việc Reimport để settings được áp theo nhóm mới.

## 7. Chạy audit trong CI

Unity Editor hỗ trợ **batchmode** và `-executeMethod` gọi một phương thức C# public static trong Editor assembly. Cú pháp PowerShell minh họa, viết một dòng để tránh phụ thuộc dấu nối dòng:

```powershell
& "C:\Program Files\Unity\Hub\Editor\VERSION\Editor\Unity.exe" -batchmode -nographics -projectPath "D:\Projects\MyUnityGame" -executeMethod GameImportAudit.RunCi -logFile "D:\CI\Logs\import-audit.log" -quit
```

Thay `VERSION`, đường dẫn project và nơi lưu log bằng giá trị của máy CI; bảo đảm folder log đã tồn tại. Trên macOS/Linux cần executable và cú pháp shell tương ứng.

```text
Checkout source + .meta
        |
        v
Unity import + compile Editor assembly
        |
        v
GameImportAudit.RunCi
       / \
   PASS   FAIL (exit code khác 0)
    |       |
    v       v
Build    Log tên asset + field vi phạm
```

Pipeline phải xét **exit code lẫn log**: script có thể chưa được gọi nếu Unity bị lỗi biên dịch, package hoặc license. CI không nên trả PASS khi không tìm thấy kết quả audit.

### 7.1. Khi policy đổi version

Giả sử nhóm đổi World texture max size **2048 → 1024**:

1. Ghi policy change và lý do (ví dụ ngân sách texture memory Android).
2. Tạo nhánh kiểm thử, sửa một nguồn quy tắc trong `GameImportPolicy`.
3. Chạy audit. Asset cũ chưa reimport có thể FAIL, đó là **phát hiện mong muốn**.
4. Reimport **những asset thuộc nhóm bị ảnh hưởng** bằng thao tác có kiểm soát.
5. Kiểm tra diff `.meta`, thử hình ảnh mẫu và đo lại build/memory trên thiết bị.
6. Chạy audit lần nữa, review và merge nếu đạt.

Một số phiên bản Unity có cơ chế version của `AssetPostprocessor` phục vụ quản lý import dependency; cần tra tài liệu phiên bản đang dùng trước khi sử dụng. **Không mặc định** sửa code postprocessor là Unity sẽ Reimport toàn bộ asset cũ ngay lập tức.

## 8. Quy tắc ngoại lệ và platform overrides

### 8.1. Ngoại lệ cần lý do và người sở hữu

Nếu `UI/WorldMap.png` cần zoom lớn, quy tắc mipmaps off/max 1024 có thể không phù hợp. Các lựa chọn:

| Phương án | Khi dùng | Lưu ý |
| --- | --- | --- |
| Chuyển sang folder `Textures/Maps/` có rule riêng. | Có cả nhóm asset cùng đặc điểm. | Dễ audit và giải thích. |
| Danh sách ngoại lệ theo asset path/ID. | Chỉ vài trường hợp. | Phải cập nhật khi rename/move. |
| Metadata/label có kiểm soát. | Tooling lớn, nhiều vai trò. | Đảm bảo dữ liệu đã có đúng thời điểm preprocess. |

Một ngoại lệ nên có **lý do, người duyệt, ngày/phiên bản và giới hạn**. Tránh “file tên `big` thì bỏ qua” không có ràng buộc. Những asset chưa được phân loại nên được báo riêng nếu thuộc folder mà chính sách yêu cầu quản lý toàn bộ.

### 8.2. Default settings không đủ cho Android

Các trường `textureCompression`, `maxTextureSize` của importer là một phần cấu hình, nhưng texture thực trong build còn phụ thuộc `TextureImporterPlatformSettings`, định dạng nén và thiết bị:

- PC có thể sử dụng các format thuộc nhóm **BC**, Android thường cần cân nhắc **ASTC/ETC2** và độ hỗ trợ GPU thực tế.
- UI có alpha, icon pixel art và normal map có thể cần cách nén khác albedo.
- Mipmap streaming, sprite atlas, texture filter mode và asset load lifetime thay đổi **bộ nhớ thực**.
- Một format không hỗ trợ có thể dẫn tới fallback hoặc kết quả chất lượng/bộ nhớ khác mong muốn.

Muốn kiểm tra sản phẩm PC/Android, hãy mở rộng rule để kiểm tra **GetPlatformTextureSettings** và format/override theo mục tiêu. Mã bài học cố ý kiểm tra **Default importer fields**, không tuyên bố PASS của nó đồng nghĩa platform build đã tối ưu.

### 8.3. Mở rộng sang audio, model và animation

| Asset | Rule có thể có | Rủi ro khi áp hàng loạt |
| --- | --- | --- |
| **AudioClip** | Load Type, Compression Format, Quality, Force To Mono, sample rate. | Nhạc nền cần streaming có thể khác SFX rất ngắn. |
| **FBX/Model** | Read/Write, scale, rig/animation import, materials. | Tắt import animation trên character hoặc làm lệch skeleton. |
| **Animation** | Loop, compression, rig compatibility, root motion. | Nén mạnh khiến clip lệch pose/footstep. |
| **Sprite** | Pixels Per Unit, Sprite Mode, filter, atlas. | Thay PPU hàng loạt có thể làm sai bố cục UI hoặc 2D collider. |

Ưu tiên rule nhỏ, có chỉ số chứng minh hiệu quả hơn là hệ thống áp đặt quá rộng mà phải ngoại lệ hàng trăm lần.

## 9. Độ tin cậy và bảo trì

### 9.1. Những nguyên tắc không nên vi phạm

- **Idempotent:** nhập lại cùng asset với cùng policy tạo cùng giá trị; không “chia đôi max size” sau mỗi lần import.
- **Deterministic:** đầu vào là asset path, loại asset và policy; không phụ thuộc thời điểm chạy, Editor selection hoặc trạng thái scene.
- **Scoped:** không sửa package/vendor assets, không đoán rule từ tên file mơ hồ.
- **One owner per field:** nếu hai postprocessor cùng sửa `mipmapEnabled`, kết quả có thể phụ thuộc thứ tự callback.
- **No recursive import:** không `ImportAsset/Refresh` lặp trong import callback.
- **Observable:** log path, field vi phạm và đường sửa; audit không âm thầm đổi giá trị.
- **Reversible:** mọi thay đổi policy và metadata có version control, có rollback.

### 9.2. Asset + .meta và Library

Unity quản lý GUID và phần lớn import settings thông qua **file `.meta`** của asset. Team cần commit asset nguồn **kèm `.meta`** vào version control để các scene/prefab giữ reference và máy khác có thể import nhất quán. Thư mục `Library` chứa dữ liệu sinh ra/cached, **không** là nguồn thiết kế thay thế `.meta`.

Nếu máy dev khác CI:

1. So Unity Editor và package version.
2. Kiểm tra asset nguồn và `.meta` có đồng bộ.
3. Xem asset đã reimport sau khi rule đổi chưa.
4. So platform override, cấu hình build và import target.
5. Kiểm tra các công cụ cache như Unity Accelerator nếu project có sử dụng.

**Tính tái lập của settings** không có nghĩa dữ liệu texture nén chắc chắn bit-for-bit giống nhau trên mọi phiên bản Unity/GPU/backend.

## 10. Hiệu năng: đo sau import trên build đích

Một texture `1024 × 1024` RGBA32 không nén dùng khoảng:

\[
1024 \times 1024 \times 4
= 4\,194\,304\ \text{bytes}
\approx 4\ \text{MiB}
\]

Nếu có đủ chuỗi mipmap 2D không nén, dữ liệu pixel lý thuyết thường tăng khoảng **1/3** so với mip lớn nhất. Nhưng **kích thước runtime thực** còn phụ thuộc format nén, atlas, alignment, streaming và phần cứng.

| Metric | Cách kiểm tra | Ý nghĩa |
| --- | --- | --- |
| Số vấn đề import | Audit report | Chính sách có được tuân thủ không? |
| Thời gian import/reimport | Editor logs/Profiler | Có làm vòng làm việc của artist chậm đi? |
| Kích thước build | Build Report | Compression/max size có giảm gói phát hành? |
| Texture/mesh memory | Memory Profiler trên player build | Có giảm bộ nhớ thật, hay chỉ giảm số trong Inspector? |
| CPU/GPU frame time | Unity Profiler, p95/p99 frame | Có gây spike, tăng streaming hoặc overdraw? |
| Chất lượng nhìn | Chụp so sánh trên PC/Android | UI mờ, normal bị lỗi hoặc texture nén có artefact? |

Texture compressed có thể **tăng thời gian import nhưng giảm bộ nhớ runtime**. Ngược lại, UI Uncompressed có thể đẹp nhưng rất tốn nếu có nhiều atlas lớn. Không tối ưu theo một chỉ số duy nhất. Game nhắm 60 FPS có khoảng **16,67 ms/frame cho toàn bộ frame**, không phải ngân sách dành riêng cho texture import.

## 11. Ma trận kiểm thử

| Test | Input | Mong đợi |
| --- | --- | --- |
| UI mới | `Textures/UI/HudHeart.png` | Sprite, mipmaps off, Read/Write off, max 1024. |
| World albedo | `Textures/World/Wall.png` | Default, mipmaps on, compressed. |
| Normal map | `Textures/World/Normals/Wall_n.png` | NormalMap, không bị rule World chung ghi đè. |
| Model môi trường | `Models/Environment/Rock.fbx` | ModelImporter.isReadable false. |
| Ngoài phạm vi | `Assets/ThirdParty/Icon.png` | Không tự sửa. |
| Texture cũ sai settings | UI icon có mipmaps on | Audit FAIL; Reimport rồi audit PASS. |
| Di chuyển folder | World texture chuyển sang UI | Sau Reimport thành Sprite; audit phát hiện nếu còn settings cũ. |
| Đổi policy | World max 2048 → 1024 | Audit tìm được sai lệch, reimport có kiểm soát. |
| Nhập hai lần | Reimport cùng một texture | Cùng settings, không có vòng lặp. |
| Ngoại lệ | WorldMap 4096 | Được phân loại và review bằng rule riêng. |
| CI lỗi | Cố ý bật Read/Write trên texture | Runner FAIL, log rõ asset và field. |
| Thiết bị thật | Build PC/Android | Chất lượng, bộ nhớ, kích thước và frame time đạt ngưỡng dự án. |

**Đừng chỉ kiểm tra PASS của audit.** Còn phải kiểm tra asset có dùng đúng vào gameplay hay không: model tĩnh có bị script đòi truy cập vertex CPU, normal map có bị sai màu, UI có bị mờ hoặc atlas quá nặng trên điện thoại.

## 12. Bài thực hành: quy chuẩn import cho một game mobile

**Bối cảnh giả định:** Game Unity 3D phát hành PC/Android có **120 icon UI**, **300 texture World**, **80 normal map** ở `World/Normals/` và **50 model Environment**. Tổng dữ liệu được quản lý theo đúng folder của bài. Audit ban đầu phát hiện: **15 icon UI bật mipmaps**, **12 texture World bật Read/Write** và **5 model Environment bật Read/Write**. Giả định các nhóm lỗi không trùng nhau, mỗi asset lỗi một field.

**Yêu cầu:**

1. Vẽ cây folder và thứ tự rule để normal map không bị rule albedo ghi đè.
2. Viết bảng expected settings cho bốn nhóm; nêu hai trường hợp ngoại lệ hợp lý.
3. Giải thích `OnPreprocessTexture` khác audit `AssetImporter.GetAtPath` như thế nào.
4. Tính tổng số asset và **tỷ lệ asset sai lúc đầu**.
5. Lập quy trình khắc phục: audit baseline → reimport theo nhóm → audit lại → kiểm tra `.meta` → build Android và Profile.
6. Vì sao không gọi `SaveAndReimport` từ chính `OnPreprocessTexture`? Vì sao không tự chỉnh asset vendor?
7. Đề xuất ít nhất **sáu test** bao gồm asset mới, asset cũ, chuyển folder, ngoại lệ, CI fail, lỗi format Android và kiểm tra texture memory.

### Gợi ý tự đối chiếu

- Tổng asset: `120 + 300 + 80 + 50 = 550`. Số asset sai: `15 + 12 + 5 = 32`. Tỷ lệ sai ban đầu: `32 / 550 × 100 ≈ 5,82%`. Đây là tỷ lệ **asset**, không mặc định bằng tỷ lệ số field nếu một asset sai nhiều field.
- `World/Normals/` phải được phân loại trước `World/`. Asset ngoài folder quản lý giữ nguyên; atlas, HDRI hoặc model có runtime mesh access cần nhóm/ngoại lệ riêng.
- Preprocess **áp settings trước import**; audit **đọc settings đã lưu**; asset cũ chưa reimport vẫn có thể không đạt. CI kiểm soát PASS/FAIL thay vì tự sửa âm thầm.
- Reimport trong import callback có nguy cơ vòng lặp. Metadata `.meta` phải được review cùng asset nguồn; kết quả cuối cần đo trên PC/Android thực.

## 13. Checklist triển khai import rules

- [ ] Có policy ghi rõ nhóm asset, thứ tự ưu tiên, expected values, lý do và người sở hữu.
- [ ] C# xử lý importer nằm trong **Editor-only** assembly/folder.
- [ ] Preprocess chỉ chỉnh importer của asset hiện tại; không tự gọi Refresh/ImportAsset đệ quy.
- [ ] Rule lặp lại cho cùng kết quả và không chỉnh asset ngoài phạm vi.
- [ ] Audit đọc settings hiện tại, báo path + field sai và **không tự sửa**.
- [ ] Có quy trình Reimport asset cũ, review diff `.meta` và rollback khi đổi policy.
- [ ] Ngoại lệ có lý do, phạm vi, người duyệt và được kiểm tra trong audit.
- [ ] Có rule/validator riêng cho format và compression trên platform mục tiêu.
- [ ] CI kiểm tra exit code và log sau import/compile.
- [ ] Đã thử asset mới, asset cũ, đổi folder, thiếu folder, package bên thứ ba và nhiều lần Reimport.
- [ ] Kiểm tra chất lượng hình ảnh, Build Report, texture/mesh memory và frame time trên player build.

**Ghi nhớ:** Tự động hóa import đáng tin cần **một chính sách rõ**, **postprocessor áp default có giới hạn phạm vi**, **audit độc lập để phát hiện sai lệch** và **quy trình Reimport/rollback có kiểm soát**. Cài đặt đúng trong Inspector chỉ là bước đầu; hiệu quả cuối cùng phải được xác nhận bằng bộ nhớ, chất lượng hình ảnh và hiệu năng trên thiết bị phát hành.

## Tài liệu tham khảo chính thức

- [Unity Scripting API — AssetPostprocessor](https://docs.unity3d.com/ScriptReference/AssetPostprocessor.html): hook trước/sau import và các lưu ý xử lý.
- [Unity Scripting API — TextureImporter](https://docs.unity3d.com/ScriptReference/TextureImporter.html): texture type, mipmaps, Read/Write, compression và platform settings.
- [Unity Scripting API — ModelImporter](https://docs.unity3d.com/ScriptReference/ModelImporter.html): mesh import và Read/Write.
- [Unity Scripting API — AssetImporter](https://docs.unity3d.com/ScriptReference/AssetImporter.html): lấy importer từ đường dẫn asset.
- [Unity Scripting API — AssetDatabase.FindAssets](https://docs.unity3d.com/ScriptReference/AssetDatabase.FindAssets.html): quét tài nguyên theo folder.
- [Unity Manual — Unity Editor command line arguments](https://docs.unity3d.com/Manual/EditorCommandLineArguments.html): batchmode, executeMethod và log CI.
- [Unity Manual — Texture Import Settings](https://docs.unity3d.com/Manual/class-TextureImporter.html): các lựa chọn texture theo platform.
- [Unity Manual — Asset Import Pipeline](https://docs.unity3d.com/Manual/AssetDatabase.html): import, metadata và cache.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): đo hiệu năng và bộ nhớ trên thiết bị đích.

> Tên field và hành vi importer có thể thay đổi theo phiên bản Unity. Khi triển khai thật, hãy đọc tài liệu **đúng phiên bản Editor/package**, thử quy tắc trên một nhánh riêng trước khi reimport hàng loạt, và xác minh chất lượng/bộ nhớ bằng player build trên thiết bị mục tiêu.
