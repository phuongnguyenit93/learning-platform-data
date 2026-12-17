# Viết AssetPostprocessor và quy tắc import trong Unity Editor

> **Chương:** Công cụ Editor  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi Unity bằng scene, GameObject/prefab và C# với MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích các bước cơ bản của **Asset Import Pipeline** và vai trò của `AssetPostprocessor` khi Unity nhập ảnh, mô hình và tài nguyên khác.
2. Thiết kế quy tắc import theo **loại tài nguyên và thư mục cụ thể**, có kiểm soát ngoại lệ.
3. Viết `OnPreprocessTexture` và `OnPreprocessModel`, biết `OnPostprocessAllAssets` được gọi khi nào.
4. Tách **policy** khỏi **callback thi hành** để kiểm tra được bằng công cụ audit không sửa dữ liệu.
5. Kiểm soát **idempotence, rule version, reimport, .meta/GUID và lỗi vòng lặp**.
6. Dùng menu Editor và batchmode/CI để kiểm tra, rồi xác minh bằng player build PC/Android.

## 1. Tại sao cần viết AssetPostprocessor?

Một game Unity có hàng trăm sprite UI, texture môi trường và model FBX. Người thiết kế có thể quên chọn **Normal map**, để texture mask bật sRGB hoặc nhập mesh tĩnh với **Read/Write Enabled** dù không có code nào đọc đỉnh ở CPU. Khi asset được thêm từ nhiều nguồn, các lỗi cấu hình này dễ lặp lại.

**AssetPostprocessor** là lớp C# chạy trong **Unity Editor**, có những callback được gọi trong quá trình import. Nó cho phép chuẩn hóa **importer settings** trước khi Unity tạo asset đã nhập.

```text
File ảnh/FBX được thêm hoặc sửa trong Assets/
                      |
                      v
                 Unity Import
                      |
           OnPreprocessTexture/Model
                      |
            Policy có giới hạn scope
                      |
              Importer thực thi
                      |
            Imported asset + .meta
                      |
              Audit / CI / Build
                      |
                 PC / Android
```

| Thành phần | Trách nhiệm | Không nên nhầm |
| --- | --- | --- |
| **Source asset** | File `.png`, `.tga`, `.fbx` do artist giao. | File gốc không phải TextureImporter. |
| **Importer** | `TextureImporter`, `ModelImporter` và các tùy chọn nhập. | Không phải dữ liệu gameplay trong MonoBehaviour. |
| **Imported asset** | Texture2D, Mesh, Model... mà Unity dùng trong scene/build. | Không nhất thiết giống byte của source. |
| **AssetPostprocessor** | Áp quy tắc lúc Unity import. | Không phải component phải gắn GameObject. |
| **`.meta` và GUID** | Metadata/tham chiếu asset ổn định giữa scene, prefab, version control. | Không được viết lại thủ công để “reset import”. |
| **Import audit** | Đối chiếu importer hiện tại với policy. | Không tự động sửa mọi lỗi khi audit chỉ read-only. |

**AssetPostprocessor không chạy như `Update()` trong player.** Script Editor nên đặt trong thư mục `Editor` hoặc assembly definition dành riêng cho Editor. Thay rule có thể ảnh hưởng hàng nghìn tài nguyên; phạm vi an toàn quan trọng hơn số dòng code ngắn.

## 2. Chốt hợp đồng thư mục và nhóm tài nguyên

Ví dụ nhóm đang làm game **3D stylized trên PC/Android**, giao diện 2D và model môi trường:

```text
Assets/GameArt/
├── Textures/
│   ├── UI/
│   └── World/
│       ├── Albedo/
│       ├── Masks/
│       └── Normals/
└── Models/
    ├── Static/
    └── Characters/
```

Đây là **quy ước minh họa** của dự án, không phải thư mục cố định của Unity.

| Thư mục | Quy tắc import minh họa | Rủi ro nếu áp sai |
| --- | --- | --- |
| `Textures/UI/` | Sprite, mipmaps off, sRGB on, alpha transparency on, PPU 100. | Pixel art có thể cần PPU 16; world-space UI có thể cần mipmaps. |
| `Textures/World/Albedo/` | Default, sRGB on, mipmaps on. | Ảnh dữ liệu gán nhầm thành albedo sẽ bị decode sai. |
| `Textures/World/Masks/` | Default, sRGB off, mipmaps on. | Mask metallic/AO/roughness không phải texture màu. |
| `Textures/World/Normals/` | Normal map, mipmaps on. | Normal không được xử lý giống albedo. |
| `Models/Static/` | Import Cameras/Lights off; mesh `isReadable=false` khi không cần CPU. | Mesh dùng runtime sampling/deformation có thể hỏng. |
| `Models/Characters/` | **Không can thiệp** ở bài này. | Rig, animation và blendshape có yêu cầu riêng. |
| Ngoài `Assets/GameArt/` | **Không can thiệp**. | Tránh sửa plugin, package, asset của nhóm khác. |

**Không dùng `assetPath.Contains("UI")`:** nó có thể bắt nhầm tên asset như `BuildUIAtlas` ở một thư mục không phải giao diện. So sánh **prefix đầy đủ và kết thúc bằng dấu /** giúp phân định folder. Không nên bắt đầu bằng một rule áp lên toàn bộ `Assets` rồi mới thêm ngoại lệ khi đã phá cấu hình.

### 2.1. Ngoại lệ cần lý do rõ ràng

Giả sử có `Assets/GameArt/Models/Static/RuntimeMeshSample.fbx` được hệ gameplay đọc `Mesh.vertices`. Nó cần được **loại khỏi quy tắc tắt Read/Write** hoặc tách sang nhóm có chính sách riêng. Trong dự án thực, ngoại lệ nên ghi **asset GUID/path, lý do, owner, issue ID và thời hạn rà soát**; code dưới dùng path để dễ học.

## 3. Chọn callback theo đúng giai đoạn

| Callback | Khi nào được gọi? | Nên làm gì? |
| --- | --- | --- |
| `OnPreprocessTexture()` | Trước khi TextureImporter nhập texture. | Đặt Texture Type, sRGB, mipmaps, PPU theo rule. |
| `OnPreprocessModel()` | Trước khi ModelImporter nhập model. | Cấu hình cameras, lights, mesh readability theo rule. |
| `OnPostprocessTexture(Texture2D)` | Sau nhập texture. | Xử lý hậu import thực sự cần thiết; không dùng cho các importer flags đơn giản. |
| `OnPostprocessModel(GameObject)` | Sau nhập model. | Kiểm tra/chỉnh nội dung model có kiểm soát. |
| `OnPostprocessAllAssets(...)` | Sau một đợt import/move/delete. | Theo dõi thay đổi hoặc xếp việc audit nhẹ. |
| `GetVersion()` | Unity kiểm phiên bản postprocessor. | Tăng version có chủ đích khi rule thay đổi. |

`assetPath` và `assetImporter` là dữ liệu của asset đang được import, cung cấp từ `AssetPostprocessor`. Đừng dùng callback cho các việc nặng như quét toàn `Assets`, mở scene, gọi `AssetDatabase.Refresh`, `ImportAsset` hoặc `SaveAndReimport` đối với **chính asset đang import**. Việc reimport trong import callback có thể tạo vòng lặp.

### 3.1. Idempotent

Policy `P` phải đạt:

\[
P(P(x)) = P(x)
\]

Ví dụ mask `Rock_MRA.png` đã tắt sRGB: áp rule lần nữa **không tự đảo lại** sRGB. Tương tự, không xóa các platform overrides không thuộc phạm vi rule. **Idempotence không biến reimport thành miễn phí**: Editor vẫn có thể phải đọc/chuyển đổi nguồn, vì vậy phải kiểm soát thời điểm reimport.

## 4. Tổ chức script Editor theo trách nhiệm

```text
Assets/Editor/GameImportTools/
├── GameImportRules.cs          (policy + so sánh)
├── GameAssetPostprocessor.cs   (Unity callbacks)
└── GameImportAudit.cs          (kiểm toán không sửa)
```

Đặt ba script dưới `Editor`; nếu dùng `.asmdef` phải chọn nền tảng **Editor only**. Không đặt `using UnityEditor` trong assembly runtime rồi hy vọng `#if UNITY_EDITOR` ở vài dòng sẽ giải quyết toàn bộ quan hệ reference. Build Player phải không chứa hoặc tham chiếu những lớp Editor.

Tách lớp giúp **một nguồn quy tắc** được cả preprocess và audit sử dụng, tránh chuyện callback yêu cầu mipmap off còn auditor báo mipmap on là đúng.

## 5. C# phần 1: GameImportRules với phạm vi và ngoại lệ

Tạo file **`GameImportRules.cs`**:

```csharp
// Assets/Editor/GameImportTools/GameImportRules.cs
using System;
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

internal struct GameTextureRule
{
    public TextureImporterType Type;
    public bool Mipmaps;
    public bool? Srgb;
    public bool? AlphaIsTransparency;
    public float? PixelsPerUnit;

    public GameTextureRule(
        TextureImporterType type, bool mipmaps,
        bool? srgb = null, bool? alpha = null,
        float? ppu = null)
    {
        Type = type;
        Mipmaps = mipmaps;
        Srgb = srgb;
        AlphaIsTransparency = alpha;
        PixelsPerUnit = ppu;
    }
}

internal static class GameImportRules
{
    internal const uint Version = 3u;
    private const string TextureRoot =
        "Assets/GameArt/Textures/";
    private const string StaticModelRoot =
        "Assets/GameArt/Models/Static/";

    // NGOẠI LỆ minh họa: model này cần CPU mesh access.
    private static readonly HashSet<string> Excluded =
        new HashSet<string>(
            StringComparer.OrdinalIgnoreCase)
        {
            "Assets/GameArt/Models/Static/RuntimeMeshSample.fbx"
        };

    internal static bool IsExcluded(string path)
        => Excluded.Contains(path);

    private static bool InFolder(
        string path, string folder)
        => path.StartsWith(
            folder, StringComparison.OrdinalIgnoreCase);

    internal static bool TryTextureRule(
        string path, out GameTextureRule rule)
    {
        rule = default(GameTextureRule);
        if (string.IsNullOrEmpty(path)
            || !InFolder(path, TextureRoot)
            || IsExcluded(path))
            return false;

        if (InFolder(path, TextureRoot + "UI/"))
        {
            rule = new GameTextureRule(
                TextureImporterType.Sprite, false,
                srgb: true, alpha: true, ppu: 100f);
            return true;
        }

        if (InFolder(
                path, TextureRoot + "World/Albedo/"))
        {
            rule = new GameTextureRule(
                TextureImporterType.Default, true,
                srgb: true);
            return true;
        }

        if (InFolder(
                path, TextureRoot + "World/Masks/"))
        {
            rule = new GameTextureRule(
                TextureImporterType.Default, true,
                srgb: false);
            return true;
        }

        if (InFolder(
                path, TextureRoot + "World/Normals/"))
        {
            // NormalMap importer xử lý dữ liệu normal;
            // không ép sRGB bằng rule này.
            rule = new GameTextureRule(
                TextureImporterType.NormalMap, true);
            return true;
        }

        return false;
    }

    internal static bool IsStaticModel(string path)
        => !string.IsNullOrEmpty(path)
            && InFolder(path, StaticModelRoot)
            && !IsExcluded(path);

    internal static int ApplyTexture(
        TextureImporter texture, GameTextureRule rule)
    {
        int changed = 0;

        if (texture.textureType != rule.Type)
        {
            texture.textureType = rule.Type;
            changed++;
        }
        if (texture.mipmapEnabled != rule.Mipmaps)
        {
            texture.mipmapEnabled = rule.Mipmaps;
            changed++;
        }
        if (rule.Srgb.HasValue
            && texture.sRGBTexture != rule.Srgb.Value)
        {
            texture.sRGBTexture = rule.Srgb.Value;
            changed++;
        }
        if (rule.AlphaIsTransparency.HasValue
            && texture.alphaIsTransparency
                != rule.AlphaIsTransparency.Value)
        {
            texture.alphaIsTransparency =
                rule.AlphaIsTransparency.Value;
            changed++;
        }
        if (rule.PixelsPerUnit.HasValue
            && !Mathf.Approximately(
                texture.spritePixelsPerUnit,
                rule.PixelsPerUnit.Value))
        {
            texture.spritePixelsPerUnit =
                rule.PixelsPerUnit.Value;
            changed++;
        }
        return changed;
    }

    internal static int ApplyStaticModel(
        ModelImporter model)
    {
        int changed = 0;
        if (model.importCameras)
        {
            model.importCameras = false;
            changed++;
        }
        if (model.importLights)
        {
            model.importLights = false;
            changed++;
        }
        if (model.isReadable)
        {
            model.isReadable = false;
            changed++;
        }
        return changed;
    }

    internal static List<string> TextureViolations(
        TextureImporter texture, GameTextureRule rule)
    {
        var errors = new List<string>();

        if (texture.textureType != rule.Type)
            errors.Add("Texture Type");
        if (texture.mipmapEnabled != rule.Mipmaps)
            errors.Add("Mipmaps");
        if (rule.Srgb.HasValue
            && texture.sRGBTexture != rule.Srgb.Value)
            errors.Add("sRGB");
        if (rule.AlphaIsTransparency.HasValue
            && texture.alphaIsTransparency
                != rule.AlphaIsTransparency.Value)
            errors.Add("Alpha Is Transparency");
        if (rule.PixelsPerUnit.HasValue
            && !Mathf.Approximately(
                texture.spritePixelsPerUnit,
                rule.PixelsPerUnit.Value))
            errors.Add("Pixels Per Unit");

        return errors;
    }

    internal static List<string> ModelViolations(
        ModelImporter model)
    {
        var errors = new List<string>();
        if (model.importCameras)
            errors.Add("Import Cameras");
        if (model.importLights)
            errors.Add("Import Lights");
        if (model.isReadable)
            errors.Add("Read/Write Enabled");
        return errors;
    }
}
```

### 5.1. Ý nghĩa của `bool?` trong rule

`Srgb = false` nghĩa là policy **bắt buộc tắt** sRGB. `Srgb = null` nghĩa là policy **không sở hữu** cờ sRGB; trường hợp này dùng cho Normal Map để importer xử lý. Không ép mọi field trong Inspector về một giá trị nếu team chưa quyết định. Chỉ can thiệp vào thuộc tính policy quản lý, giữ những tùy chọn khác và platform overrides.

**Ngoại lệ ở code chỉ là ví dụ.** Dự án thực nên có danh sách được review, ghi lý do và kiểm tra GUID/path khi di chuyển asset. Không âm thầm cho cả folder `Characters` hưởng policy Static.

## 6. C# phần 2: AssetPostprocessor làm ít việc nhất có thể

Tạo file **`GameAssetPostprocessor.cs`**:

```csharp
// Assets/Editor/GameImportTools/GameAssetPostprocessor.cs
using UnityEditor;

internal sealed class GameAssetPostprocessor
    : AssetPostprocessor
{
    public override uint GetVersion()
        => GameImportRules.Version;

    private void OnPreprocessTexture()
    {
        TextureImporter importer =
            assetImporter as TextureImporter;
        if (importer == null)
            return;

        if (!GameImportRules.TryTextureRule(
                assetPath, out GameTextureRule rule))
            return;

        GameImportRules.ApplyTexture(importer, rule);
        // Không ImportAsset/SaveAndReimport tại đây.
    }

    private void OnPreprocessModel()
    {
        ModelImporter importer =
            assetImporter as ModelImporter;
        if (importer == null)
            return;

        if (!GameImportRules.IsStaticModel(assetPath))
            return;

        GameImportRules.ApplyStaticModel(importer);
    }
}
```

Khi import `Textures/World/Masks/Rock_MRA.png`, callback nhận `TextureImporter` và áp sRGB false. Khi import `Models/Static/Wall.fbx`, callback tắt import Cameras/Lights và mesh readability, nếu không nằm trong danh sách ngoại lệ.

**Không tự gọi `AssetDatabase.ImportAsset` hoặc `AssetImporter.SaveAndReimport` trong callback preprocess.** Unity đang import asset đó rồi. Gọi lại import có thể sinh vòng lặp hoặc kéo dài quá trình import. Thay logic chính thức thì tăng `Version` có chủ đích và lên kế hoạch reimport ngoài callback. Thay đổi version có thể làm Unity nhập lại nhiều asset liên quan, không mặc định chỉ đúng một thư mục.

## 7. So với việc chỉnh Import Settings thủ công

| Cách làm | Ưu điểm | Hạn chế |
| --- | --- | --- |
| **Inspector thủ công** | Rõ tác động từng asset, linh hoạt ngoại lệ. | Dễ bỏ sót khi nhiều nguồn nhập file, khó giữ chuẩn thống nhất. |
| **Preset của importer** | Hỗ trợ cấu hình mẫu và quy tắc áp dụng theo Editor. | Cần kiểm tra điều kiện áp preset, thứ tự áp và quản trị ngoại lệ. |
| **AssetPostprocessor** | Chính sách có code review, tự chạy khi import, điều kiện hóa theo project. | Rule sai có thể làm hỏng hàng loạt importer; cần test/CI/versioning. |
| **Audit read-only** | Phát hiện drift mà không thay metadata/asset. | Không tự sửa cấu hình; chỉ kiểm các field đã được khai báo. |

Với một dự án nhỏ chỉ vài texture, chỉnh Inspector có thể đủ. Khi quy mô lớn và nhiều người đóng góp, kết hợp **AssetPostprocessor + audit + review** đáng tin hơn một script tự sửa mọi thứ. Phần kế tiếp xây audit dùng chung với `GameImportRules`.

## 8. C# phần 3: audit importer không sửa dữ liệu

**Vấn đề:** postprocessor chỉ áp rule khi Unity **import/reimport**. Asset tồn tại từ trước hoặc được chỉnh bởi công cụ khác có thể chưa tuân thủ. Audit đọc cấu hình hiện có qua `AssetImporter.GetAtPath`, đối chiếu với **cùng nguồn policy**, báo vi phạm mà **không thay asset hoặc gọi reimport**.

Tạo file **`GameImportAudit.cs`**:

```csharp
// Assets/Editor/GameImportTools/GameImportAudit.cs
using System.Collections.Generic;
using UnityEditor;
using UnityEngine;

public static class GameImportAudit
{
    private static readonly string[] ManagedFolders =
    {
        "Assets/GameArt/Textures",
        "Assets/GameArt/Models/Static"
    };

    [MenuItem("Tools/Game Unity/Imports/Audit (Read Only)")]
    public static void AuditFromMenu()
    {
        int count = CountViolations();
        if (count == 0)
            Debug.Log("Import audit PASS.");
        else
            Debug.LogError(
                "Import audit FAIL: " + count + " vấn đề.");
    }

    // Dành cho Unity -batchmode -executeMethod.
    public static void AuditForCI()
    {
        int count = CountViolations();
        if (count > 0)
            Debug.LogError("CI import audit FAIL: " + count);

        EditorApplication.Exit(count == 0 ? 0 : 2);
    }

    private static int CountViolations()
    {
        int violations = 0;
        int checkedAssets = 0;
        int shown = 0;
        var folders = new List<string>();

        foreach (string folder in ManagedFolders)
        {
            if (AssetDatabase.IsValidFolder(folder))
                folders.Add(folder);
            else
            {
                violations++;
                Debug.LogError("Thiếu thư mục: " + folder);
            }
        }

        if (folders.Count == 0)
            return violations;

        string[] guids = AssetDatabase.FindAssets(
            "", folders.ToArray());

        foreach (string guid in guids)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            if (string.IsNullOrEmpty(path)
                || GameImportRules.IsExcluded(path))
                continue;

            AssetImporter importer =
                AssetImporter.GetAtPath(path);
            List<string> differences = null;

            if (importer is TextureImporter texture
                && GameImportRules.TryTextureRule(
                    path, out GameTextureRule rule))
            {
                differences = GameImportRules.TextureViolations(
                    texture, rule);
                checkedAssets++;
            }
            else if (importer is ModelImporter model
                && GameImportRules.IsStaticModel(path))
            {
                differences = GameImportRules.ModelViolations(model);
                checkedAssets++;
            }

            if (differences == null || differences.Count == 0)
                continue;

            // Một asset sai nhiều field chỉ đếm một lần.
            violations++;
            if (shown < 20)
            {
                Debug.LogError(
                    path + " | sai: " +
                    string.Join(", ", differences));
                shown++;
            }
        }

        // Không báo PASS giả nếu folder được tạo nhưng rỗng.
        if (checkedAssets == 0)
        {
            violations++;
            Debug.LogError(
                "Không tìm thấy asset nào thuộc policy.");
        }

        Debug.Log(
            "Import audit checked=" + checkedAssets +
            ", violating assets/issues=" + violations +
            ", details shown=" + shown);
        return violations;
    }
}
```

### 8.1. Audit PASS chứng minh điều gì?

**PASS** nghĩa là những importer được kiểm tra khớp các field được policy khai báo. Nó **không chứng minh** pixel/alpha đúng, mask channels tương thích shader, model không bị code gameplay đọc tại runtime, asset ngoài scope tuân thủ hay Android đạt FPS. Đây là **conformance check**, không phải visual/performance QA.

Để kiểm chứng tính read-only, chạy audit hai lần và so Git diff: audit **không được sửa `.meta`**. Nếu thấy file đổi sau audit, điều tra tác động của import pipeline/Editor khác; đừng lập tức cho rằng audit là nguyên nhân duy nhất.

### 8.2. Vì sao audit không chạy từ OnPreprocessTexture?

`AssetDatabase.FindAssets` có thể tốn thời gian với dự án lớn. Nếu chạy từ **mỗi lần import một asset**, chi phí tăng theo số asset. Audit nên chạy từ **menu** hoặc **CI**, còn callback chỉ xử lý asset đang import.

## 9. Reimport có kiểm soát và quy tắc version

**Đổi code policy không mặc định có nghĩa mọi asset hiện có đã được chuyển sang settings mới.** Nhóm cần phân biệt:

- **Audit:** so setting hiện tại; chỉ đọc.
- **Reimport:** Unity chạy importer và postprocessor trở lại, có thể thay đổi kết quả/metadata.
- **`GetVersion()`:** version hậu xử lý tăng làm Unity nhận biết một số asset liên quan cần reimport theo cơ chế Editor; có thể gây đợt xử lý lớn.

### 9.1. Quy trình nâng rule an toàn

1. Tạo branch, ghi lý do thay đổi, danh sách folder/asset chịu ảnh hưởng, ngoại lệ và kết quả mong đợi.
2. Chọn vài mẫu UI, Albedo, Mask, Normal và Static Model; chạy **reimport có mục tiêu**.
3. Chạy audit, so Importer Inspector và **Git diff của `.meta`**. Không sửa GUID thủ công.
4. So screenshot và materials trên cùng scene; kiểm tra model runtime có cần đọc `Mesh.vertices` hay không.
5. Đo import time, build time, memory và visual regression trong PC/Android player build.
6. Khi quyết định áp diện rộng, tăng `GameImportRules.Version` một cách có chủ đích, dự trù thời gian import/cache/CI.
7. Chỉ merge khi vừa đạt conformance vừa giữ đúng gameplay và art direction.

**Không gọi `AssetDatabase.ImportAsset` từ `OnPreprocessTexture` hoặc `OnPreprocessModel`**: Unity đang thực thi import; gọi lặp lại có thể thành import loop. Tách reimport sang Editor command độc lập.

### 9.2. Ví dụ reimport chính asset đang chọn

Đây là **snippet Editor riêng**, dùng cho số lượng nhỏ, không chạy trong callback:

```csharp
using UnityEditor;

public static class SelectedAssetReimport
{
    [MenuItem("Tools/Game Unity/Imports/Reimport Selected")]
    public static void Run()
    {
        foreach (string guid in Selection.assetGUIDs)
        {
            string path = AssetDatabase.GUIDToAssetPath(guid);
            bool texture =
                GameImportRules.TryTextureRule(
                    path, out GameTextureRule ignored);
            bool model = GameImportRules.IsStaticModel(path);

            if (!texture && !model)
                continue;

            AssetDatabase.ImportAsset(
                path, ImportAssetOptions.ForceUpdate);
        }
    }
}
```

Công cụ production nên thêm xác nhận, tiến trình/hủy, giới hạn số asset, log và handling lỗi. `AssetDatabase.StartAssetEditing`/`StopAssetEditing` có thể hỗ trợ một số thao tác batch nhưng **phải bọc Stop trong `finally`**: nếu exception làm quên Stop, Editor có thể kẹt trong trạng thái import bị hoãn.

## 10. OnPostprocessAllAssets: hậu import không phải trigger import lại

`OnPostprocessAllAssets` được gọi sau một đợt import/move/delete. Chữ ký bốn mảng dưới đây là phiên bản callback thông dụng; trong các Unity version mới có thể có overload khác. Callback phải khai báo **static**.

```csharp
using UnityEditor;
using UnityEngine;

public sealed class ImportMoveObserver : AssetPostprocessor
{
    private static void OnPostprocessAllAssets(
        string[] importedAssets,
        string[] deletedAssets,
        string[] movedAssets,
        string[] movedFromAssetPaths)
    {
        for (int i = 0; i < movedAssets.Length; i++)
        {
            string destination = movedAssets[i];
            if (!destination.StartsWith(
                "Assets/GameArt/",
                System.StringComparison.OrdinalIgnoreCase))
                continue;

            Debug.Log(
                "GameArt moved: " + movedFromAssetPaths[i]
                + " -> " + destination);
        }

        // Không gọi ImportAsset hoặc Refresh ở đây.
    }
}
```

Ví dụ chỉ dùng để hiểu luồng. Nếu một `OnPostprocessAllAssets` tạo asset mới hoặc chỉnh importer rồi gọi `ImportAsset`, Unity có thể lại gửi callback tương tự. Nếu thực sự cần hậu xử lý, hãy thiết kế **deferred queue**, guard chống reentry, so sánh nội dung trước khi ghi và giới hạn số vòng theo tài liệu Unity version. Trong production tránh log mỗi lần move nếu không có mục tiêu.

## 11. Platform overrides và rủi ro chuyên môn

### 11.1. Texture không phải loại dữ liệu đồng nhất

- **Albedo** chứa màu: thường dùng sRGB.
- **Metallic/Roughness/AO Masks** chứa dữ liệu: thường tắt sRGB để giữ ý nghĩa giá trị.
- **Normal Map** phải được import đúng Texture Type để Unity giải mã/đóng gói phù hợp.
- **UI Sprite** không mặc nhiên cần PPU 100/mipmap off nếu là pixel art hoặc UI nhìn xa trong 3D.

Mã mẫu **không ép Android texture format/max size**. Platform overrides phải căn cứ vào GPU/graphics API, bộ nhớ, alpha, ASTC/ETC support, normal map compression và device screenshots. Với Unity Editor version thích hợp, dùng `TextureImporterPlatformSettings`/importer API thay vì sửa byte của source texture.

### 11.2. Read/Write của model không chỉ là tối ưu bộ nhớ

`ModelImporter.isReadable = false` có thể giảm memory khi runtime không cần CPU mesh, nhưng code dùng `Mesh.vertices`, `triangles`, CPU mesh deformation hoặc một số workflow mesh/physics có thể bị ảnh hưởng. Muốn giảm RAM cần **kiểm thử chính gameplay liên quan mesh** trong build. Đừng áp rule Static cho `Models/Characters` có rig/blendshape/animation.

### 11.3. AssetPostprocessor không tự chuyển render pipeline

Importer đúng không đảm bảo material hoạt động trong Built-in/URP/HDRP; nó không tự đổi shader, channel packing, Lighting Settings hoặc VFX. Một texture mask qua audit vẫn có thể sai kênh R/G/B/A; vấn đề này thuộc **asset art/shader contract** và cần test riêng.

## 12. Chạy kiểm toán trong CI/batchmode

Ví dụ lệnh **Windows PowerShell**, thay đường dẫn Editor và project bằng môi trường CI thật:

```powershell
& "C:\Path\To\Unity.exe" `
  -batchmode -nographics -quit `
  -projectPath "C:\Work\MyUnityGame" `
  -executeMethod GameImportAudit.AuditForCI `
  -logFile "C:\Work\Logs\unity-import-audit.log"
```

| Bước | Điều kiện cần đạt |
| --- | --- |
| **Checkout** | Có source assets, `.meta`, scripts, manifest/package lock. |
| **Editor version** | Đúng Unity version nhóm phát triển đã chọn. |
| **Compile/import** | Không có lỗi compile, Package Manager, import. |
| **Audit** | Không vi phạm → exit **0**, có vi phạm → exit **2** theo code mẫu. |
| **Build/smoke** | Shader, sprite/model, prefab/scene hiển thị đúng trên PC/Android. |
| **Profiling** | Texture/mesh memory, GPU/CPU frame time và build size đạt ngân sách. |

**CI không được thông báo PASS nếu Unity không khởi động hoặc script không compile**. Xem cả process exit code và Editor log. Job chỉ audit không sửa `.meta`; nếu muốn reimport diện rộng, hãy tạo workflow riêng để review diff và tác động thời gian nhập asset.

## 13. Bảng kiểm thử trước khi merge

| Tình huống | Asset/thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| UI mới | `Textures/UI/Button.png` | Sprite, sRGB on, mipmaps off, PPU 100. |
| Albedo | `Textures/World/Albedo/Rock_Base.png` | Default, sRGB on, mipmaps on. |
| Mask | `Textures/World/Masks/Rock_MRA.png` | Default, sRGB off, mipmaps on. |
| Normal | `Textures/World/Normals/Rock_N.png` | Normal Map, mipmaps on. |
| Static | `Models/Static/Wall.fbx` | Cameras/lights off, isReadable off. |
| Ngoại lệ | `Models/Static/RuntimeMeshSample.fbx` | Policy bỏ qua; CPU mesh vẫn đọc được trong build. |
| Character | `Models/Characters/Hero.fbx` | Không bị Static policy can thiệp. |
| Plugin | `Assets/Plugins/SDK/Icon.png` | Không bị rule GameArt sửa. |
| Reimport lặp | `Rock_MRA.png` nhập 2 lần. | Settings không đảo qua lại, không có loop. |
| Move asset | Từ Albedo sang Masks. | Reimport lại theo policy mới; xem lại ý nghĩa asset. |
| Audit read-only | Menu Audit chạy 2 lần. | Không thay importer/`.meta`; chỉ báo lỗi. |
| Rule version | Tăng Version trên branch thử. | Theo dõi reimport count/time, không có side effects. |
| Platform | Android mask/normal/alpha. | Player build hiển thị đúng, memory phù hợp. |
| CI fail | Một importer cố ý sai. | Log path + field và exit code khác 0. |

**Kết luận kỹ thuật:** asset nằm **sai thư mục** có thể bị postprocessor áp **đúng rule của folder nhưng sai mục đích sử dụng**. Vì vậy audit PASS không đủ; cần cả kiểm tra phân loại asset, xem hình, kiểm GPU/CPU/memory trên thiết bị thật.

## 14. Bài thực hành: chuẩn hóa asset của game SkyHarbor

**Bối cảnh giả định:** Game Unity `SkyHarbor` dùng URP, phát hành PC và Android. Team art có 120 UI textures, 320 albedo, 220 mask maps, 180 normal maps và 80 static models. Trong 80 static models có **một `RuntimeMeshSample.fbx`** cần CPU mesh access nên được loại khỏi rule. Đội đã phát hiện 15 masks bật nhầm sRGB, 10 UI sprites bật mipmaps và 5 static models còn Read/Write Enabled. Ba tập vi phạm **không chồng nhau**, không bao gồm ngoại lệ.

| Nhóm | Số asset | Rule |
| --- | ---: | --- |
| UI | 120 | Sprite, sRGB on, mipmaps off, PPU 100. |
| Albedo | 320 | Default, sRGB on, mipmaps on. |
| Masks | 220 | Default, sRGB off, mipmaps on. |
| Normals | 180 | Normal Map, mipmaps on. |
| Static Models | 80 | Cameras/lights off, Read/Write off trừ ngoại lệ. |

**Yêu cầu:**

1. Liệt kê callback cho texture/model và giải thích vì sao không dùng `OnPostprocessTexture` để sửa toàn bộ importer flags.
2. Tính tổng **asset thuộc policy** sau khi trừ ngoại lệ; không tính plugin hoặc Characters ngoài scope.
3. Tính số **asset vi phạm tối thiểu**; phân biệt số asset và số field vi phạm.
4. Giải thích vì sao model được loại trừ không nên bị tắt `isReadable`; nêu bài test runtime xác minh.
5. Mô tả luồng **import mới**, **audit cũ**, **reimport có kiểm soát** và **review .meta/GUID**.
6. Nêu rủi ro khi gọi `AssetDatabase.ImportAsset` ngay trong preprocess callback.
7. Thiết kế lệnh batchmode gọi `AuditForCI`, điều kiện fail khi Unity compile/import lỗi.
8. Đề xuất ít nhất tám test: UI/Mask/Normal, ngoại lệ, outside scope, idempotence, model runtime, Android overrides, shader/material và CI.

### Gợi ý tự đối chiếu

- `120 + 320 + 220 + 180 + 80 = 920`; trừ **một** model ngoại lệ → **919 asset thuộc policy**.
- `15 + 10 + 5 = 30` asset vi phạm khác nhau. Số **field** sai có thể lớn hơn nếu một asset sai nhiều thiết lập.
- Preprocess áp rule khi import; audit chỉ đọc cấu hình cũ; targeted reimport kiểm chứng rule và tránh vòng lặp.
- Check model exception trong **player build**; test hình ảnh/texture quality trên Android, không chỉ Inspector.

## 15. Checklist triển khai Editor import tools

- [ ] Có folder contract rõ ràng; không dùng `Contains` cho path dễ bắt nhầm.
- [ ] Toàn bộ code dùng `UnityEditor` nằm trong `Editor`/Editor-only asmdef.
- [ ] Policy có scope nhỏ, rõ intent và ngoại lệ có lý do, chủ sở hữu.
- [ ] UI/Albedo/Masks/Normals được phân biệt theo loại dữ liệu và shader.
- [ ] Models Static chỉ tắt Read/Write khi không cần CPU mesh access.
- [ ] Không tự ImportAsset/Refresh/SaveAndReimport từ callback đang import chính asset.
- [ ] Reimport lặp là idempotent; không tạo vòng lặp hoặc đảo cấu hình.
- [ ] `GetVersion` được tăng có chủ đích và có kế hoạch import/cache.
- [ ] Audit read-only dùng chung policy, ghi asset checked và path/field vi phạm.
- [ ] CI fail nếu rule không đạt hoặc Unity compile/import gặp lỗi.
- [ ] Reimport theo nhánh, review `.meta`/GUID và screenshot/material.
- [ ] Không ép Android overrides khi chưa thử trên phần cứng đích.
- [ ] Plugin, Characters, Audio và asset ngoài phạm vi không bị chỉnh.
- [ ] Đã test add/move/reimport/audit/build và profile texture/mesh memory.

**Ghi nhớ:** `AssetPostprocessor` tốt không phải script sửa mọi Import Settings. Nó là **bộ thi hành quy tắc nhỏ, idempotent, có version, scope và ngoại lệ rõ**. Kết hợp policy dùng chung, audit read-only, reimport có kiểm soát và player-build QA giúp nhóm Unity duy trì asset nhất quán mà không phá gameplay, prefab hoặc hiệu năng thiết bị.

## Tài liệu tham khảo chính thức

- [Unity Scripting API — AssetPostprocessor](https://docs.unity3d.com/ScriptReference/AssetPostprocessor.html): vòng đời callback Editor.
- [Unity Scripting API — OnPreprocessTexture](https://docs.unity3d.com/ScriptReference/AssetPostprocessor.OnPreprocessTexture.html): cấu hình TextureImporter.
- [Unity Scripting API — OnPreprocessModel](https://docs.unity3d.com/ScriptReference/AssetPostprocessor.OnPreprocessModel.html): cấu hình ModelImporter.
- [Unity Scripting API — OnPostprocessAllAssets](https://docs.unity3d.com/ScriptReference/AssetPostprocessor.OnPostprocessAllAssets.html): callback sau import/move.
- [Unity Scripting API — AssetPostprocessor.GetVersion](https://docs.unity3d.com/ScriptReference/AssetPostprocessor.GetVersion.html): thay đổi version.
- [Unity Scripting API — TextureImporter](https://docs.unity3d.com/ScriptReference/TextureImporter.html): texture flags/platform settings.
- [Unity Scripting API — ModelImporter](https://docs.unity3d.com/ScriptReference/ModelImporter.html): mesh, lights và cameras.
- [Unity Scripting API — AssetImporter.GetAtPath](https://docs.unity3d.com/ScriptReference/AssetImporter.GetAtPath.html): đọc importer theo đường dẫn.
- [Unity Scripting API — AssetDatabase.FindAssets](https://docs.unity3d.com/ScriptReference/AssetDatabase.FindAssets.html): tìm GUID theo folder.
- [Unity Scripting API — AssetDatabase.ImportAsset](https://docs.unity3d.com/ScriptReference/AssetDatabase.ImportAsset.html): reimport có kiểm soát.
- [Unity Manual — Asset Database](https://docs.unity3d.com/Manual/AssetDatabase.html): import và metadata.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): kiểm tra CPU/GPU/memory trên thiết bị.

> Các callback/importer properties, reimport và platform overrides phụ thuộc Unity Editor version. Trước khi triển khai thật, tra tài liệu **đúng phiên bản dự án**, review `.meta` trên branch và xác minh bằng player build PC/Android hoặc nền tảng mục tiêu.
