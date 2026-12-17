# Quản lý tài nguyên trùng, không dùng và phụ thuộc gián tiếp

Một dự án Unity có thể chứa hai bản sao của cùng texture, nhiều prefab không còn đặt trong scene và một material chỉ được dùng **gián tiếp** qua prefab khác. Xóa nhầm một texture vì “không thấy GameObject nào tham chiếu trực tiếp” có thể làm hàng loạt mesh mất hình; ngược lại, giữ nhiều bản sao của cùng tài nguyên có thể tăng thời gian import, dung lượng source và kích thước dữ liệu tải xuống.

Bài thuộc chương **Import tài nguyên** của module **GAME_UNITY**. Khi phát triển và phát hành trò chơi bằng Unity, chúng ta cần quản lý mối liên hệ giữa **file gốc → asset đã import → scene/prefab/material → gói build → bộ nhớ runtime**. Mục tiêu là tìm đúng nguyên nhân của tình trạng tài nguyên trùng, không dùng và phụ thuộc gián tiếp, từ đó dọn dự án **không làm hỏng GUID, prefab, scene hoặc dữ liệu được tải động**.

Sau bài học, bạn có thể:

- Phân biệt trùng **file nguồn**, trùng **dữ liệu trong build/AssetBundle** và nhiều **instance runtime**.
- Truy vết phụ thuộc trực tiếp, phụ thuộc bắc cầu (*transitive dependency*) và các nguồn tải động mà phân tích tĩnh có thể bỏ sót.
- Hiểu vai trò của `.meta` và GUID khi di chuyển, đổi tên hoặc hợp nhất asset.
- Dùng `AssetDatabase.GetDependencies` và mã băm SHA-256 để tạo **báo cáo chỉ đọc**, không tự xóa dữ liệu.
- Thiết kế quy trình kiểm tra candidate “không dùng” bằng scene, Resources, Addressables, StreamingAssets và dữ liệu build thực tế.
- Đo kết quả qua Build Report, Addressables Build Layout và Profiler trên Player của thiết bị đích.

## 1. “Trùng” và “không dùng” là những khái niệm khác nhau

| Trường hợp | Ví dụ | Điều cần xác minh |
| --- | --- | --- |
| **Trùng file nguồn** | `Stone_A.png` và `Stone_Copy.png` có cùng bytes. | Có thật sự là bản sao vô ý? Import settings, license và mục đích sử dụng có khác? |
| **Trùng chức năng/hình ảnh** | Hai texture nhìn giống nhau nhưng khác định dạng/độ phân giải. | Chúng có phục vụ hai chất lượng, nền tảng hay style khác nhau không? |
| **Trùng dữ liệu được đóng gói** | Một texture phụ thuộc bị đưa vào nhiều AssetBundle. | Bundle layout và quy tắc chia sẻ dependency có tạo bản sao không? |
| **Nhiều instance trong scene/runtime** | Một prefab dùng cho 50 kẻ địch. | Nhiều GameObject **không đồng nghĩa** 50 bản copy texture trong build. |
| **Tài nguyên chưa được dùng** | Prefab thử nghiệm không còn có scene hoặc hệ load nào dùng. | Có được tải qua Addressables, Resources, string key hoặc DLC không? |
| **Phụ thuộc gián tiếp** | Scene dùng prefab → material → texture. | Không thấy reference trực tiếp từ scene tới texture nhưng texture vẫn cần thiết. |

**Không kết luận trùng dựa trên tên file.** Tên gần giống chỉ là dấu hiệu. **Không kết luận không dùng chỉ vì tìm kiếm text không thấy tên asset.** Unity thường lưu tham chiếu bằng GUID và local file ID, không phải luôn bằng đường dẫn dễ tìm.

### Bốn chỉ số nên tách riêng

1. **Dung lượng repository/source:** các tệp dưới `Assets/` và metadata được version control lưu lại.
2. **Thời gian import và dung lượng cache:** Unity xử lý nguồn để tạo dữ liệu phù hợp Editor/nền tảng. Cache có thể chứa nhiều phiên bản import, không đồng nghĩa có nhiều bản trong Player.
3. **Dung lượng build/download:** phụ thuộc nội dung được đóng gói trong Player, Addressables hoặc AssetBundle, cấu hình compression và phân phối.
4. **Bộ nhớ runtime:** những texture, mesh, clip, shader và instance thật sự đã load; còn phụ thuộc vào tải/giải phóng tài nguyên và nền tảng GPU/CPU.

Giảm 50 MB trong `Assets/` **không tự bảo đảm** build giảm 50 MB hay RAM giảm 50 MB. Phải đo đúng chỉ số mình muốn tối ưu.

## 2. Phụ thuộc trực tiếp và gián tiếp

Giả sử scene `Arena.unity` đặt prefab `Crate.prefab`. Prefab dùng `Wood.mat`; material dùng `Wood_BaseColor.png` và một shader. Đồ thị phụ thuộc:

```mermaid
flowchart LR
    S["Arena.unity"] --> P["Crate.prefab"]
    P --> M["Wood.mat"]
    M --> T["Wood_BaseColor.png"]
    M --> H["Shader"]
    S --> E["Enemy.prefab"]
    E --> M
```

Đối với `Crate.prefab`:

- **Phụ thuộc trực tiếp:** `Wood.mat` được prefab tham chiếu.
- **Phụ thuộc gián tiếp:** `Wood_BaseColor.png` được material tham chiếu; prefab cần texture theo đường `Prefab → Material → Texture`.
- **Tài nguyên dùng chung:** `Enemy.prefab` cũng tham chiếu `Wood.mat`, nên hai prefab có thể dùng cùng một asset material/texture.

Các thành phần gián tiếp vẫn cần thiết dù **không được kéo thả trực tiếp lên GameObject trong scene**. Nếu chỉ kiểm tra danh sách component hoặc tên file trong scene, bạn dễ đánh dấu nhầm texture là không dùng.

**Định nghĩa ngắn:** nếu `A → B` và `B → C` thì `C` là phụ thuộc bắc cầu của `A`. Với Unity, hãy xét **đồ thị tham chiếu asset** chứ không chỉ một file đơn lẻ.

## 3. GUID và .meta: điều kiện để dọn asset an toàn

Unity tạo file `.meta` đi kèm nhiều asset và folder để lưu **GUID** và thông tin importer. Tham chiếu đã serialize trong scene, prefab hay material thường dựa trên **GUID + local file identifier** và các dữ liệu liên quan.

Ví dụ minh họa về ý nghĩa:

```text
Assets/Art/Wood.png
Assets/Art/Wood.png.meta       ← chứa GUID và thiết lập importer

Assets/Props/Crate.prefab      ← tham chiếu tới asset qua ID
Assets/Materials/Wood.mat      ← tham chiếu tới texture qua ID
```

Các nguyên tắc:

- **Di chuyển/đổi tên trong Unity Editor** là cách thuận tiện để Unity duy trì tham chiếu và `.meta` tương ứng.
- Nếu thao tác bằng hệ thống file hoặc Git, phải **di chuyển/commit cả asset lẫn `.meta`** và kiểm tra lại reference.
- **Không xóa `.meta` chỉ để “làm sạch cache”**. Để Unity tạo GUID mới có thể làm prefab, scene, material hoặc asset khác mất tham chiếu.
- **Không tự ý copy `.meta` để hai file khác nhau có cùng GUID**. GUID trùng gây nhập nhằng và có thể dẫn tới reference sai.
- Khi hợp nhất hai bản sao, phải **chuyển những reference cần thiết sang asset giữ lại**, rồi mới xóa bản dư. Một bản sao có hash giống hệt nhưng GUID khác vẫn là **hai danh tính asset khác nhau**.

Trong source control, thông thường lưu `Assets/`, `Packages/`, `ProjectSettings/` và các `.meta` cần thiết, còn `Library/` là cache có thể tái tạo (theo cấu hình quản lý dự án). Dọn asset trong một nhánh Git riêng giúp kiểm tra diff và khôi phục khi phát hiện reference hỏng.

## 4. Tài nguyên nào thực sự được đưa vào bản build?

Một asset **không xuất hiện trong scene đang mở** vẫn có thể được đóng gói, hoặc chỉ được tải từ nguồn bên ngoài.

| Nguồn đưa tài nguyên vào sản phẩm | Điều phải xem |
| --- | --- |
| **Scene bật trong Build Settings/Build Profiles** | Scene là root; asset được scene/prefab/material tham chiếu có thể được kéo vào build theo dependency. |
| **Thư mục Resources** | Asset có thể được gọi bằng `Resources.Load` theo đường dẫn runtime; nhiều nội dung Resources được đưa vào Player dù không có reference từ scene. |
| **Addressables** | Asset là entry trong group, được tham chiếu hoặc dùng address/label/AssetReference; dữ liệu có thể nằm trong local/remote bundles. |
| **AssetBundle tùy chỉnh** | Nội dung xuất theo cấu hình bundle và pipeline build; không nhất thiết đi qua danh sách scene của Player. |
| **StreamingAssets** | Dữ liệu được phân phối như file thô theo cơ chế của nền tảng, không theo cùng quy trình import asset thông thường. |
| **Code tải động theo key/path** | `Resources.Load("Enemy/Scout")`, `Addressables.LoadAssetAsync<GameObject>(key)` hay hệ file tùy chỉnh có thể không xuất hiện dưới dạng tham chiếu trực tiếp trong scene. |
| **Cấu hình build/plugin** | Shader, font, localization, dữ liệu plugin hoặc tài nguyên được giữ theo cấu hình riêng có thể không suy ra được bằng một phép quét scene. |

**Cẩn trọng:** `AssetDatabase.GetDependencies` truy vết những quan hệ mà cơ sở dữ liệu asset/import của Unity biết được. Nó **không chứng minh** một asset không được sử dụng bởi code gọi tải động theo string, bởi build pipeline riêng hoặc nội dung phân phối sau đó.

Vì vậy hãy phân biệt hai câu hỏi:

1. **“Asset này có được các scene bật trong build tham chiếu bắc cầu không?”** Có thể phân tích tĩnh bằng các scene root và dependency graph.
2. **“Asset này có thể cần ở bất kỳ luồng runtime/build nào không?”** Phải xét thêm Resources, Addressables, Bundles, StreamingAssets, cấu hình và hệ thống tải động; **không thể kết luận chỉ từ câu 1**.

## 5. Báo cáo phụ thuộc chỉ đọc bằng AssetDatabase

Unity cung cấp `AssetDatabase.GetDependencies` trong **Editor** để hỏi dependency từ asset path. Với `recursive = false`, nó lấy các phụ thuộc gần; với `recursive = true`, nó xét cả phụ thuộc bắc cầu. Kết quả có thể chứa chính asset đầu vào nên hãy loại nó ra khi so sánh.

Ví dụ đặt file **`AssetAuditReadOnly.cs`** trong **`Assets/Editor/`** của **dự án thực hành**. Đây chỉ là mã tham khảo để học cách kiểm tra, **không tự xóa, di chuyển hoặc sửa asset**:

```csharp
using System;
using System.Collections.Generic;
using System.Linq;
using UnityEditor;
using UnityEngine;

public static class AssetAuditReadOnly
{
    private static readonly StringComparer PathComparer =
        StringComparer.OrdinalIgnoreCase;

    [MenuItem("Tools/Asset Audit/Selected Dependencies")]
    private static void ReportSelectedDependencies()
    {
        UnityEngine.Object selected = Selection.activeObject;
        string path = selected != null
            ? AssetDatabase.GetAssetPath(selected)
            : null;

        if (string.IsNullOrEmpty(path) ||
            AssetDatabase.IsValidFolder(path))
        {
            Debug.LogWarning(
                "[ASSET_AUDIT] Hãy chọn một asset, không chọn folder.");
            return;
        }

        var direct = new HashSet<string>(
            AssetDatabase.GetDependencies(path, false), PathComparer);
        var all = new HashSet<string>(
            AssetDatabase.GetDependencies(path, true), PathComparer);

        direct.Remove(path);
        all.Remove(path);

        string[] indirect = all
            .Except(direct, PathComparer)
            .OrderBy(x => x)
            .ToArray();

        Debug.Log(
            $"[ASSET_DEPENDENCIES] asset={path} " +
            $"direct={direct.Count} indirect={indirect.Length} " +
            $"all={all.Count}");

        foreach (string dependency in indirect.Take(30))
            Debug.Log("[INDIRECT] " + dependency);

        if (indirect.Length > 30)
            Debug.Log(
                "[ASSET_AUDIT] Chỉ hiển thị 30 dependency đầu.");
    }

    [MenuItem("Tools/Asset Audit/Enabled Scene Reachability")]
    private static void ReportEnabledSceneReachability()
    {
        string[] scenes = EditorBuildSettings.scenes
            .Where(s => s.enabled && s.path.StartsWith(
                "Assets/", StringComparison.OrdinalIgnoreCase))
            .Select(s => s.path)
            .ToArray();

        if (scenes.Length == 0)
        {
            Debug.LogWarning(
                "[ASSET_AUDIT] Không có scene được bật trong build.");
            return;
        }

        var reachable = new HashSet<string>(
            AssetDatabase.GetDependencies(scenes, true),
            PathComparer);

        string[] outsideSceneGraph = AssetDatabase.GetAllAssetPaths()
            .Where(p => p.StartsWith(
                "Assets/", StringComparison.OrdinalIgnoreCase))
            .Where(p => !AssetDatabase.IsValidFolder(p))
            .Where(p => !reachable.Contains(p))
            .OrderBy(p => p)
            .ToArray();

        Debug.Log(
            $"[SCENE_REACHABILITY] scenes={scenes.Length} " +
            $"reachable={reachable.Count} " +
            $"outsideSceneGraph={outsideSceneGraph.Length}");

        foreach (string path in outsideSceneGraph.Take(30))
            Debug.Log("[NOT_FROM_ENABLED_SCENES] " + path);

        Debug.LogWarning(
            "[ASSET_AUDIT] Đây KHÔNG phải danh sách có thể xóa. " +
            "Nó còn gồm Resources, Addressables, Editor scripts, " +
            "StreamingAssets và tài nguyên tải động.");
    }
}
```

**Cách chạy:**

1. Chọn prefab `Crate.prefab` trong Project window.
2. Chọn menu **Tools → Asset Audit → Selected Dependencies**.
3. Xem Console: số phụ thuộc trực tiếp/gián tiếp và tối đa 30 đường dẫn gián tiếp.
4. Chọn **Enabled Scene Reachability** để biết tập asset thuộc đồ thị của các scene **được bật** trong danh sách build.

**Cách diễn giải:** `[NOT_FROM_ENABLED_SCENES]` nghĩa là “không truy vết được từ những scene root đã chọn”, **không có nghĩa `UNUSED`**. Danh sách có thể rất nhiều do script, editor-only asset, Resources, Addressables, scene thử nghiệm hoặc dynamic loading; nó chỉ giúp **ưu tiên điều tra bằng tay**. Với dự án lớn, lọc theo một folder/loại asset trước khi in log để tránh Console quá tải.

Các API trên thuộc namespace `UnityEditor`, chỉ chạy trong Editor. Đặt script trong thư mục `Editor` hoặc editor-only assembly, **không** đưa vào mã runtime của Player. Phiên bản Unity có thể dùng **Build Profiles** thay cho một phần UI của Build Settings; hãy xác minh các scene thực sự được build theo profile đích trước khi tin báo cáo.

## 6. Dò file nguồn giống hệt bằng hash

Hai file có tên khác nhau nhưng **cùng bytes** có thể được phát hiện bằng hash SHA-256. Tuy nhiên:

- Hash giống nhau chỉ chứng minh **nội dung file nguồn giống nhau**, không chứng minh hai GUID có thể thay thế nhau mà không sửa reference.
- Hash khác nhau **không chứng minh hai texture nhìn khác**; cùng hình ảnh có thể được nén/lưu lại ở định dạng khác.
- File nguồn giống nhau nhưng `.meta`/TextureImporter settings khác có thể tạo kết quả import khác (Max Size, Compression, sRGB, Read/Write, Texture Type, Platform Overrides).
- Không nên tự động xóa asset trùng chỉ vì hash bằng nhau; có khi hai bản phục vụ mục đích versioning, license hoặc phân phối riêng.

Ví dụ thêm file **`DuplicateSourceAudit.cs`** trong `Assets/Editor/`:

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEngine;

public static class DuplicateSourceAudit
{
    private static readonly HashSet<string> Extensions =
        new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            ".png", ".jpg", ".jpeg", ".tga",
            ".wav", ".mp3", ".fbx"
        };

    [MenuItem("Tools/Asset Audit/Identical Source Files")]
    private static void FindByteIdenticalFiles()
    {
        var groups = new Dictionary<string, List<string>>();
        int inspected = 0;

        foreach (string path in AssetDatabase.GetAllAssetPaths())
        {
            // Phạm vi minh họa: source Assets, không đọc Packages.
            if (!path.StartsWith(
                    "Assets/", StringComparison.OrdinalIgnoreCase) ||
                !Extensions.Contains(Path.GetExtension(path)) ||
                !File.Exists(path))
                continue;

            using (var stream = File.OpenRead(path))
            using (var sha = SHA256.Create())
            {
                string digest = BitConverter.ToString(
                    sha.ComputeHash(stream)).Replace("-", "");
                string key = stream.Length + ":" + digest;

                if (!groups.TryGetValue(key, out List<string> files))
                {
                    files = new List<string>();
                    groups.Add(key, files);
                }
                files.Add(path);
                inspected++;
            }
        }

        var duplicates = groups.Values
            .Where(files => files.Count > 1)
            .OrderByDescending(files => files.Count)
            .ToArray();

        Debug.Log(
            $"[DUPLICATE_SOURCES] inspected={inspected} " +
            $"groups={duplicates.Length}");

        foreach (List<string> files in duplicates.Take(20))
            Debug.Log("[SAME_BYTES]\n" + string.Join("\n", files));

        if (duplicates.Length > 20)
            Debug.Log(
                "[DUPLICATE_SOURCES] Chỉ hiển thị 20 nhóm đầu.");
    }
}
```

**Giới hạn hiệu năng:** mã này đọc nội dung các file thuộc các định dạng đã liệt kê. Với nhiều texture/FBX dung lượng lớn, thao tác có thể mất thời gian và chặn Editor trong lúc kiểm tra. Chỉ chạy theo yêu cầu; khi áp dụng thật, nên giới hạn folder hoặc xây công cụ báo cáo có tiến trình/hủy, không hash toàn dự án trong `Update` hay mỗi lần import.

**Bước tiếp theo sau khi thấy một nhóm trùng:** so sánh thiết lập importer và các reference của từng GUID; chọn **asset chuẩn** theo yêu cầu sử dụng rồi di chuyển reference bằng Editor. Chỉ xóa bản dư khi đã xác minh tất cả nơi sử dụng.

## 7. Phụ thuộc gián tiếp trong Addressables và AssetBundles

Một loại trùng đặc biệt chỉ xuất hiện ở **giai đoạn đóng gói**: cùng một asset được dùng bởi nhiều bundle nhưng chưa được tổ chức thành dependency dùng chung.

Giả sử:

```text
Addressables Group A
└── Sword.prefab ──> SharedMetal.mat ──> Metal.png

Addressables Group B
└── Shield.prefab ──> SharedMetal.mat ──> Metal.png
```

Nếu `SharedMetal.mat` và `Metal.png` chỉ là dependency **implicit** của các asset ở nhiều bundle, cấu hình đóng gói có thể khiến dữ liệu đó được đưa vào nhiều bundle. Kết quả có thể tăng kích thước download và lưu trữ, dù chỉ có **một file** `Metal.png` trong `Assets/`.

### Cách kiểm tra đúng

1. Xác định asset nào là **Addressables entry** và cách nhóm/pack của chúng.
2. Dùng công cụ **Analyze** của Addressables, chẳng hạn rule **Check Duplicate Bundle Dependencies** nếu có trong package/phiên bản đang dùng.
3. Xem **Build Layout Report** của Addressables/AssetBundles để biết asset được đóng gói vào bundle nào và xuất hiện mấy lần. Tên menu và định dạng báo cáo có thể thay đổi theo phiên bản.
4. Khi có duplication thật, cân nhắc đưa tài nguyên chia sẻ vào **một địa chỉ/group dùng chung** với quy tắc đóng gói hợp lý, rồi build lại và so sánh layout.
5. Thử **load/release** prefab từ các group khác nhau để xác nhận dependency vẫn hợp lệ và không bị giải phóng sớm.

**Không tự động gom mọi asset vào một bundle lớn.** Ít trùng dữ liệu hơn nhưng bundle quá lớn có thể làm tăng dữ liệu phải tải khi chỉ cần một màn chơi nhỏ, gây khó cập nhật nội dung và ảnh hưởng cache. Quyết định tổ chức bundle cần dựa trên **mô hình tải, cập nhật và sử dụng chung**.

### Một số trường hợp dễ nhầm

- **Nhiều prefab dùng cùng Material/Texture trong một scene:** bình thường là chia sẻ reference, không mặc định gây bản sao trong build.
- **Sprite Atlas và sprite nguồn:** asset đóng gói atlas, các reference sprite trực tiếp và cấu hình group có thể ảnh hưởng cách texture được đưa vào build. Hãy đọc build layout, không kết luận chỉ từ dung lượng `.png` gốc.
- **Texture platform overrides:** cùng file nguồn có thể được import theo định dạng/nén khác nhau cho Android, iOS hoặc PC. Đó là **biến thể build theo nền tảng**, không nhất thiết là hai file nguồn trùng.
- **Addressables remote content:** asset có thể không nằm trong phần data của Player chính nhưng vẫn phải tính vào **tổng dung lượng phân phối** cho người dùng.

## 8. Quy trình xác định asset “không dùng” an toàn

Không tồn tại một phép kiểm tra tĩnh đơn giản nào chứng minh **mọi trường hợp** một asset sẽ không được dùng. Hãy chuyển từ “xóa những gì không nằm trong scene” sang một quy trình có bằng chứng:

| Bước | Thao tác | Bằng chứng cần ghi |
| --- | --- | --- |
| 1. Xác định phạm vi | Đang tối ưu repo, build Player, một bundle hay RAM runtime? | Nền tảng, cấu hình build, phiên bản package, chỉ số gốc. |
| 2. Tìm ứng viên | Tìm asset trùng bytes, bản sao importer, prefab thử nghiệm hoặc asset ngoài đồ thị scene. | Đường dẫn, GUID, loại asset, người sở hữu nội dung. |
| 3. Kiểm tra tham chiếu | Dùng `AssetDatabase.GetDependencies` và công cụ tra reference GUID trong Editor. | Danh sách scene/prefab/material/asset đang dùng nó. |
| 4. Kiểm tra đường tải động | Resources, Addressables, AssetBundle, StreamingAssets, localization, key từ config/server. | Danh sách root runtime, group/label/key đang được gọi. |
| 5. Xác nhận chủ sở hữu | Hỏi người thiết kế, art, audio hoặc QA về asset được dành cho level, DLC, event tương lai. | Quyết định giữ/hợp nhất/xóa và lý do. |
| 6. Thay reference | Chỉ khi hợp nhất: chuyển tất cả reference sang asset giữ lại, kiểm tra importer. | Diff prefab/scene/material và các GUID còn lại. |
| 7. Loại bỏ có kiểm soát | Xóa bằng Unity Editor, commit cả thay đổi `.meta` phù hợp trong nhánh riêng. | Diff dễ review, có khả năng revert. |
| 8. Kiểm chứng | Reimport/reopen scene, chạy build, thử đường tải động và profile. | Không Missing reference, không mất tài nguyên, số đo trước/sau. |

### Dấu hiệu chưa đủ để xóa

- `Find References In Scene` không tìm thấy nhưng asset nằm trong prefab chưa được instantiate.
- Asset không nằm trong **Enabled Build Scenes** nhưng có địa chỉ Addressables.
- Không có GameObject nào trong scene dùng texture nhưng material được tải từ `Resources.Load`.
- Không thấy file trong profiler khi chạy menu đầu tiên nhưng nó chỉ được tải ở màn cuối.
- Một bản sao texture khác tên đang có importer settings riêng phục vụ UI và normal map/linear data.
- Asset trông cũ nhưng thuộc một prefab/bundle của DLC chưa được build ở cấu hình đang thử.

**Quy tắc an toàn:** khi chưa chắc, ghi thành **candidate cần xác minh**; không tự chuyển thành lệnh `DeleteAsset` hay xóa hàng loạt bằng script.

## 9. Đo ảnh hưởng tới build và runtime

Một vòng dọn tài nguyên cần có **đường đo** trước/sau, không chỉ đếm file:

| Công cụ/quan sát | Dùng để trả lời |
| --- | --- |
| **Build Report / Editor Build Log** | Kích thước bản build và thành phần được đưa vào gói; cần đối chiếu đúng phiên bản Unity, cấu hình và nền tảng. |
| **Addressables Build Layout / Analyze** | Asset nằm trong những bundle nào, có dependency bị đóng gói trùng không. |
| **Unity Profiler – Memory** | Những loại bộ nhớ nào tăng khi vào scene, bật effect hoặc tải prefab. |
| **Memory Profiler package** (nếu dùng) | Snapshot các object/tài nguyên đang sống và những reference giữ chúng trong bộ nhớ. |
| **Profiler – CPU/Asset Loading** | Chi phí load, instantiate, giải nén, GC và thao tác import/runtime liên quan. |
| **Version control diff** | Những asset, `.meta`, prefab, scene và file cấu hình nào đã thay đổi. |

**Ba trường hợp khác nhau:**

1. Xóa prefab cũ không được đưa vào build: **repository nhỏ đi**, nhưng kích thước Player có thể **không thay đổi**.
2. Sửa duplication giữa hai Addressables bundles: **download/cache bundle** có thể giảm; RAM có thể thay đổi theo cách tải/release.
3. Giảm `Max Size` hoặc đổi compression texture: có thể giảm kích thước import/build và GPU memory nhưng làm giảm chất lượng hình ảnh; phải kiểm tra bằng mắt trên màn hình và thiết bị đích.

Khi đo, dùng **cùng một tập scene, cùng build profile, cùng mức nén/chất lượng, cùng thiết bị**. Không so sánh số của build Development với Release rồi quy mọi chênh lệch cho việc dọn asset.

## 10. Bài thực hành: hợp nhất texture trùng nhưng giữ reference

**Tình huống:** trong scene `Workshop` có hai prefab `CrateA` và `CrateB`. Mỗi prefab dùng một material riêng nhưng cả hai texture nguồn là bản sao bytes:

```text
Assets/Workshop/
├── CrateA.prefab
├── CrateB.prefab
├── CrateA.mat  → Wood_A.png
├── CrateB.mat  → Wood_Copy.png
├── Wood_A.png
└── Wood_Copy.png
```

**Đề bài:** sau khi xác minh hai texture có cùng mục đích và import settings tương thích, chỉ giữ `Wood_A.png` làm nguồn chuẩn, nhưng cả hai prefab vẫn hiển thị đúng trong Editor và Player. Không xóa material nếu hai material còn có tham số khác nhau (tint, roughness, shader).

**Các bước:**

1. Trong một dự án Unity thử nghiệm, tạo hai bản sao texture thật sự giống bytes, hai material và hai prefab như sơ đồ. Gán cả hai prefab vào scene và lưu.
2. Chọn menu **Tools → Asset Audit → Identical Source Files**. Ghi nhận đường dẫn hai texture trong cùng nhóm `SAME_BYTES`.
3. So sánh Inspector của hai texture: `Texture Type`, `sRGB`, `Alpha Source`, `Max Size`, `Compression`, `Read/Write` và `Platform Overrides`. Nếu khác có ý nghĩa, **không** hợp nhất vô điều kiện.
4. Chọn `CrateA.prefab` rồi `CrateB.prefab`, chạy **Selected Dependencies**. Xem đường phụ thuộc gián tiếp tới texture qua material.
5. Trong Inspector của `CrateB.mat`, chuyển slot texture sang **`Wood_A.png`**. Lưu material/prefab/scene; xác minh cả hai prefab hiển thị đúng.
6. Kiểm tra không còn reference cần thiết nào trỏ tới `Wood_Copy.png`, bao gồm asset được load động hoặc bundle riêng nếu có. **Chỉ sau khi xác minh**, xóa `Wood_Copy.png` bằng Editor và xem diff có xóa đúng `.meta` của nó.
7. Reopen scene, chạy Play Mode, build Player cho một nền tảng đích và quan sát mesh/material. Nếu có Addressables, build lại bundle và kiểm tra layout.
8. Ghi nhận dung lượng source/build trước–sau và mô tả vì sao hai số có thể không giảm giống nhau.

### Bảng tự đối chiếu

| Kiểm tra | Kết quả cần đạt |
| --- | --- |
| Hai file trước khi hợp nhất | SHA-256 giống nhau; GUID có thể khác. |
| `CrateB.mat` sau khi đổi reference | Dùng `Wood_A.png`, không còn phụ thuộc asset copy trong đường liên quan. |
| `CrateA` và `CrateB` trong scene | Hiển thị đúng; không có Missing (Texture/Material). |
| Unity import và Play Mode | Không có lỗi tham chiếu mới phát sinh. |
| Build/Addressables | Asset được tải đúng theo cơ chế phân phối thực tế; không phát sinh duplication ngoài ý muốn. |
| Git diff | Chỉ thay reference cần thiết và xóa asset dư cùng `.meta` tương ứng. |

**Bài tập mở rộng:** cho `CrateB.mat` dùng cùng texture nhưng khác tùy chọn nén/độ phân giải có chủ đích. Trình bày vì sao không thể tùy tiện thay một importer bằng một importer khác nếu mục tiêu là chất lượng khác nhau trên từng nền tảng. Cân nhắc chuyển khác biệt đó sang **platform override** của asset chuẩn hoặc giữ asset riêng khi có lý do kỹ thuật rõ ràng.

## 11. Sai lầm thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách khắc phục |
| --- | --- | --- |
| Xóa texture, prefab chuyển màu hồng/trắng hoặc mất hình | Material mất reference hoặc shader/texture liên quan. | Kiểm tra chuỗi Prefab → Material → Texture/Shader trước khi xóa. |
| Di chuyển file rồi nhiều prefab báo Missing | `.meta` không đi kèm, GUID bị tạo mới. | Khôi phục từ version control, di chuyển trong Editor để giữ identity. |
| Script audit báo hàng trăm asset “không dùng” | Chỉ kiểm tra graph từ enabled scenes. | Đọc đó là **ngoài scene graph**, xét thêm Resources/Addressables/build pipelines. |
| Hai texture hash giống nhưng trong game nhìn khác | Import settings, sRGB, compression, material/shader khác. | So sánh `.meta`/Importer settings, chất lượng nền tảng và material. |
| Repository giảm nhưng build không giảm | Asset bị xóa vốn không nằm trong build. | Đo đúng phạm vi, không coi đây là thất bại nếu mục tiêu là dọn source. |
| Một texture xuất hiện ở nhiều bundle | Implicit dependency được pack lặp trong các nhóm khác nhau. | Dùng Analyze/Build Layout và quy tắc tài nguyên dùng chung. |
| Gộp bundle làm thời gian tải màn chơi tăng | Bundle dùng chung quá lớn, tải thêm tài nguyên không cần thiết. | Tối ưu theo nhóm nội dung tải cùng nhau; so sánh download/cache. |
| Xóa asset mà Editor vẫn chạy nhưng Player lỗi | Tài nguyên được tải theo string key ở scene hoặc runtime branch chưa thử. | Kiểm tra mọi code path, build Player và test ở màn chơi liên quan. |
| Dung lượng RAM cao dù không còn file trùng | Asset còn được giữ bởi reference/runtime instance hoặc release không đúng. | Snapshot Memory Profiler, kiểm tra lifecycle Addressables/asset. |
| Tool hash làm Editor đứng khi dự án lớn | Đọc hàng GB file nguồn trên main thread. | Chỉ chạy khi cần, giới hạn loại file/folder và có tiến trình/hủy. |

## 12. Tự kiểm tra kiến thức

1. Hai `.png` có cùng SHA-256 có đồng nghĩa chúng là **cùng một Unity asset** không? Vì sao?
2. Tại sao `Wood_BaseColor.png` vẫn được dùng dù scene chỉ tham chiếu `Crate.prefab`?
3. `AssetDatabase.GetDependencies(path, true)` và `false` khác nhau về độ sâu tìm kiếm thế nào?
4. Vì sao “không có trong dependency graph của enabled scenes” chưa đủ để kết luận một asset có thể xóa?
5. Tài nguyên `Resources` khác dữ liệu `StreamingAssets` ở cơ chế quản lý/tải như thế nào?
6. Một texture nguồn duy nhất có thể bị đóng gói vào hai Addressables bundles không? Kiểm tra bằng gì?
7. Nếu xóa file `.meta` rồi Unity tạo GUID mới, lỗi nào có thể xảy ra?
8. Nếu mục tiêu là giảm RAM runtime, xóa một prefab Editor-only cũ có đủ bằng chứng giúp RAM giảm không?
9. Vì sao cần kiểm tra TextureImporter settings trước khi hợp nhất hai bản sao cùng bytes?
10. Khi audit phát hiện một asset nghi ngờ không dùng, các bước xác minh quan trọng nhất trước khi xóa là gì?

**Gợi ý đối chiếu:**

1. **Không.** Chúng có thể có **GUID khác nhau** và reference độc lập, dù nội dung file bằng nhau.
2. Vì đồ thị phụ thuộc **Scene → Prefab → Material → Texture** là quan hệ bắc cầu.
3. `true` bao gồm phụ thuộc bắc cầu; `false` tập trung vào phụ thuộc gần/trực tiếp.
4. Vì asset có thể được đưa vào build/tải qua **Resources, Addressables, AssetBundle, StreamingAssets, dynamic key** hoặc cấu hình khác.
5. Resources được Unity xử lý theo cơ chế asset và có thể gọi qua `Resources.Load`; StreamingAssets chủ yếu được phân phối như file dữ liệu thô theo quy tắc nền tảng.
6. **Có thể.** Xem **Addressables Analyze** và **Build Layout** để xác minh duplication ở cấp bundle.
7. Scene/prefab/material có thể **mất reference** vì ID của asset đã đổi.
8. **Không.** Cần đo snapshot runtime; file không nằm trong build không nhất thiết tác động tới RAM Player.
9. Vì cùng bytes nhưng importer settings khác có thể tạo kết quả GPU/CPU, màu sắc hoặc tính năng khác nhau.
10. Xác định nơi sử dụng/tải động, xem GUID/reference, xác nhận người sở hữu nội dung, thay reference cần thiết, xóa trong nhánh version control và kiểm thử build.

**Nguyên tắc cốt lõi:** quản lý tài nguyên Unity là quản lý **đồ thị tham chiếu và vòng đời phân phối**, không chỉ xóa file giống tên. Hãy phân biệt nguồn trùng, dữ liệu đóng gói trùng và dữ liệu đang load; kiểm tra phụ thuộc gián tiếp, bảo toàn GUID/`.meta`, không tự xóa ứng viên “không dùng”, và chứng minh hiệu quả bằng Build Report/Profiler trên Player của thiết bị đích.
