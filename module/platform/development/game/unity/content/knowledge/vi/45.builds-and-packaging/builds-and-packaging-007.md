# Phân tích build report, kích thước gói và dữ liệu không cần thiết

Một dự án Unity có thư mục `Assets` nặng 8 GB nhưng bản Android chỉ tải vài trăm MB; ở dự án khác, xóa 500 MB ảnh nguồn mà gói phát hành gần như không đổi. Điều này không mâu thuẫn: **dung lượng dự án, dữ liệu được đưa vào build, dung lượng tải xuống và dung lượng sau cài đặt là các phép đo khác nhau**. Muốn giảm gói game mà không làm mất sprite, âm thanh, scene hoặc shader đang dùng, trước tiên cần biết **tệp nào thực sự được đóng gói, vì sao nó được đưa vào và phần nào có thể bỏ hoặc chuyển ra khỏi gói ban đầu**.

Bài thuộc chương **Build và đóng gói** của module **GAME_UNITY**, gắn với scene, GameObject/prefab, C#/`MonoBehaviour`, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Ta sẽ đọc **Unity Build Report**, theo dấu asset dependency, phân tích `Resources`/`StreamingAssets`/Addressables, phân biệt kích thước APK, AAB, desktop và WebGL, dùng một script Editor để lấy số liệu và thực hiện thí nghiệm trước–sau có thể lặp lại. Nội dung tập trung vào **chẩn đoán dung lượng**; các menu, trường của report và công cụ Addressables có thể thay đổi theo Unity/package version.

## 1. Định nghĩa chính xác “build nặng” là nặng ở đâu

Trước khi tối ưu, ghi rõ câu hỏi của sản phẩm:

- Người chơi phải **tải nhiều dữ liệu từ cửa hàng** trước khi chơi?
- Bản game **chiếm nhiều dung lượng sau cài đặt**?
- Game phải **tải thêm quá nhiều content** trước khi vào màn đầu?
- Dữ liệu `StreamingAssets`/Addressables **không dùng đến nhưng vẫn được ship**?
- Hay vấn đề thực tế là **RAM, VRAM, thời gian tải hoặc độ trễ khi mở scene**? Những thứ này liên quan nhưng **không tương đương** dung lượng gói.

| Số đo | Phạm vi | Dùng để trả lời |
| --- | --- | --- |
| **Kích thước project** | `Assets`, `Packages`, `Library`, cache, source file | Đội phát triển phải lưu/build bao nhiêu; **không phải** kích thước tải game |
| **Dữ liệu asset đầu vào** | PNG/WAV/FBX/PSD, texture gốc, video, font | Nguồn nào nên được kiểm tra trước khi import |
| **Build Report total size** | Kết quả mà Unity báo cho Player build theo target/version | So sánh tương đối các build cùng cấu hình; kiểm chứng ý nghĩa bằng file thực tế |
| **Artifact phát hành** | APK, AAB, IPA, desktop folder/archive, WebGL build | Dữ liệu đang chuẩn bị upload/phát hành |
| **Dung lượng tải xuống** | Gói/delta/splits/CDN content thật người chơi nhận | Trải nghiệm download, phụ thuộc store/device/compression |
| **Dung lượng đã cài** | App và dữ liệu trích xuất, cache, content đã tải | Chỗ trống cần trên thiết bị |
| **Runtime memory** | Managed heap, native allocations, textures/meshes/audio đang resident | Nguy cơ thiếu RAM/VRAM và spike; **không suy ra từ file size** |

**Một nguyên tắc:** không cộng `Project Assets` + `BuildReport.totalSize` + `AAB` rồi gọi đó là tổng dữ liệu game. Các số đo có phạm vi chồng lấn hoặc biểu diễn cùng nội dung theo dạng nén khác nhau.

### 1.1. MB và MiB, dữ liệu nén và chưa nén

- `1 MB = 1.000.000 byte` (đơn vị thập phân).
- `1 MiB = 1.048.576 byte` (đơn vị nhị phân).
- `100 MiB ≈ 104,86 MB`.

Bảng benchmark phải **ghi đơn vị** nhất quán. Tệp `PNG` trên ổ đĩa có thể đã nén tốt, nhưng thành texture import dành cho GPU và trong AssetBundle có kích thước khác; texture chiếm VRAM lại là câu chuyện khác nữa.

**Ví dụ:** một texture RGBA32 2048 × 2048 chưa tính mipmaps có `2048 × 2048 × 4 = 16.777.216 byte = 16 MiB` dữ liệu pixel. Cùng hình có thể là một file PNG nhỏ hơn nhiều; sau import với format block compression, kích thước trên GPU thấp hơn tùy format. **Đừng dùng dung lượng PNG gốc** để dự đoán dung lượng Player hoặc VRAM.

## 2. Build Report là bản đồ khởi đầu, không phải lời giải duy nhất

Sau khi build Player, Unity cung cấp thông tin dưới dạng **Build Report**. Tùy Unity version có thể xem bằng cửa sổ Build Report/Build Profiles, phần thống kê trong Editor, hoặc dùng API `UnityEditor.Build.Reporting.BuildReport` từ script Editor.

### 2.1. Những dữ liệu quan trọng

| Thành phần | Ý nghĩa | Cách dùng khi giảm size |
| --- | --- | --- |
| `BuildReport.summary.result` | Build thành công, lỗi hoặc bị hủy | Không lấy kích thước build thất bại làm baseline |
| `BuildReport.summary.platform` | Target của build | So Android với Android, không trộn WebGL/Windows |
| `BuildReport.summary.totalSize` | Tổng dung lượng được report cho kết quả build | Theo dõi xu hướng trong cùng pipeline và target |
| `BuildReport.summary.totalTime` | Thời gian build | Giúp phát hiện chi phí pipeline; **không phải** runtime loading |
| `BuildReport.files` | Danh sách các tệp **đầu ra** với đường dẫn/vai trò/kích thước, khi phiên bản hỗ trợ | Xem file thực sự chiếm dung lượng trong output |
| Thông tin **packed assets** (nếu report/version cung cấp) | Những asset được đóng gói và phân bổ | Truy ngược texture, audio, scene và dependencies |
| Editor build log / Editor.log | Thông báo build, thống kê assets và stripping ở một số version | Bổ sung nguyên nhân, cảnh báo, không thay báo cáo artifact |
| Addressables **Build Layout Report** (nếu dùng) | Bundle, group, asset, dependency, duplication | Phân tích riêng content đóng gói bằng Addressables |

Không phải phiên bản Unity nào cũng hiển thị **cùng một panel** hoặc chi tiết asset breakdown giống nhau. Một số thống kê “Used Assets and files from the Resources folder, sorted by uncompressed size” xuất hiện trong Editor.log ở các bản cũ; không viết hướng dẫn dựa trên giả định luôn có đúng câu ấy.

**Cần phân biệt:** `BuildReport.files` có thể liệt kê **các file build output** như dữ liệu Player và thư viện, chứ **không chứng minh** một asset nguồn `.png` cụ thể có nằm trong file đó hay không. Để truy ngược asset, phải xem phần packed-assets, công cụ Addressables hoặc báo cáo phụ thuộc phù hợp.

### 2.2. Quy trình đọc theo hai chiều

**Từ kết quả lớn nhất đi ngược về nguồn:**

```text
Artifact build quá lớn
    ├─ Player / engine / native libraries → build options, backend, architecture
    ├─ Data files / packed assets       → scenes, textures, audio, shaders
    ├─ StreamingAssets                  → file copy đi theo Player
    └─ AssetBundles / Addressables      → local, remote, dependency duplication
                                           │
                                    Truy nguyên vì sao có mặt
                                           │
                                 Sửa đúng gốc và build lại
```

**Từ asset nghi vấn đi xuôi ra build:** file audio 40 MiB trong project có thực sự được tham chiếu bởi scene/prefab hoặc có mặt trong `Resources`/`StreamingAssets`/Addressables không? Nếu **không được đưa vào Player**, xóa file ấy sẽ không giúp giảm kích thước Player hiện tại. Tuy vậy nó có thể có lý do để dọn repo, nhưng đây là mục tiêu **khác** và phải kiểm soát reference.

### 2.3. Chuẩn hóa thông số trước khi ghi baseline

Để so A và B, ghi ít nhất:

- Unity Editor version, render pipeline/package versions, platform/build target.
- Scripting Backend `Mono` hay `IL2CPP`, CPU architectures, managed stripping level và build options.
- Development Build/Script Debugging/Profiler connection có bật không; debug symbols có được ship không.
- Compression, texture formats, audio import settings, shader stripping/variants, Build App Bundle hay APK.
- Danh sách scene được bật, asset labels/groups, Addressables local/remote, content update mode.
- Cấu hình minify/web compression nếu là WebGL, store delivery splits nếu là mobile.
- Commit hoặc build ID, môi trường build, nguồn assets và các bước import/content build.

**Baseline** nên là build hoàn tất của cùng một pipeline **Release-like**, không lấy Development Build có thêm symbol/profiler làm chuẩn cho người chơi. Nếu project buộc có Development Build để đo một số dữ liệu, đo và báo cáo **riêng**, đừng so lẫn với Release.

## 3. Vì sao asset “không dùng” vẫn vào gói?

Một asset không xuất hiện trong gameplay hiện tại **chưa chắc** bị coi là không sử dụng bởi pipeline. “Không dùng” phải có nghĩa **không có luồng gameplay/scene/Addressables nào cần nó**, kể cả trong điều kiện đặc biệt hoặc trên thiết bị khác.

### 3.1. Scenes, prefab và dependency gián tiếp

Scene trong danh sách build có tham chiếu tới prefab; prefab kéo theo material, mesh, shader, texture, animation, audio. Một asset lớn có thể vào Player chỉ vì **một scene menu** hoặc một prefab biến thể còn tham chiếu nó.

```text
Scene: MainMenu
   └── MenuTheme prefab
         ├── AudioSource → long_intro.wav
         ├── Animator    → clips + controller
         └── RawImage    → 4K_background
                                    │
                                 Packed data
```

Nếu người chơi không cần video nền/nhạc dài ở menu, cân nhắc asset nhẹ hơn, stream/tải sau hoặc loại reference thực sự không sử dụng. **Đừng xóa asset** khi chưa biết còn scene, prefab variant, script hoặc asset catalog nào dựa vào nó.

Một lỗi phổ biến: bỏ GameObject khỏi màn hình bằng `SetActive(false)` nhưng nó vẫn là **dependency được serialize** trong scene/prefab; inactive ở runtime **không tự khiến texture/audio không được đóng gói**.

### 3.2. Resources: đường dẫn dễ dùng nhưng dễ làm gói phình

Asset nằm trong một thư mục **`Resources`** sẽ thuộc tập tài nguyên runtime do Unity quản lý và thường **được đưa vào Player** dù không có scene nào tham chiếu trực tiếp. `Resources.Load("path")` tạo sự tiện lợi nhưng làm khó phân tích đường phụ thuộc và có thể đóng gói cả bản cũ.

Ví dụ:

```text
Assets/Game/Resources/
  ├── Enemies/goblin.prefab
  ├── Audio/unused_boss_voice.wav   ← chưa có code gọi
  ├── Tutorials/old_screen.png      ← đã bỏ menu
  └── Localization/legacy_fonts...  ← bản dự phòng cũ
```

Các file không gọi trong code **vẫn có thể đi vào build** vì cùng nằm trong Resources. Khi dọn: kiểm tra `Resources.Load` theo key, kiểm tra prefab/source đã dùng, tách file thực sự không cần khỏi thư mục Resources và **build lại để đo**. Đừng chuyển toàn bộ dữ liệu sang Addressables rồi giả định gói sẽ tự nhỏ; asset Addressables đặt trong **local groups** vẫn có thể được đóng vào ứng dụng.

### 3.3. StreamingAssets: tài nguyên được đóng gói theo thư mục

`Assets/StreamingAssets` dùng cho nội dung cần giữ dạng file/đường dẫn riêng, ví dụ video, JSON hoặc dữ liệu plugin. Nhiều loại file trong thư mục này **được đưa vào Player theo nền tảng** dù không được truy cập trong một lần chơi. Mức nén và đường dẫn truy cập khác theo Android, iOS, desktop và WebGL; không giả định `StreamingAssets` luôn là thư mục bình thường có thể đọc bằng `File.ReadAllBytes` trên mọi target.

Kiểm tra những thứ dễ bị ship nhầm:

- Video hướng dẫn 4K bị thay bằng video ngắn nhưng file cũ còn trong StreamingAssets.
- Bản JSON debug, log benchmark hoặc dataset nội bộ được copy từ quy trình test.
- Âm thanh/asset đã có trong Addressables lại được copy thêm trong StreamingAssets.
- File có thông tin nhạy cảm, key test, token hoặc chứng chỉ private không nên xuất hiện trong bản phát hành.

**Chuyển file sang remote download** chỉ có ý nghĩa khi gameplay/khả năng chơi offline được thiết kế cho điều đó. Nếu asset cần ngay ở màn đầu, việc tải sau có thể chỉ chuyển chi phí từ cửa hàng sang màn loading và làm UX tệ hơn.

### 3.4. Addressables và AssetBundles: thêm cơ hội tối ưu, thêm rủi ro trùng

Addressables cho phép nhóm dữ liệu theo **local/remote content**, tải theo key, quản lý phụ thuộc và phiên bản. Nhưng cấu hình groups/AssetBundles có thể đóng **cùng dependency vào nhiều bundle** nếu không được chia sẻ và quản lý hợp lý.

```text
Bundle_A: Enemy_A.prefab → Shared_Material.mat → Texture_Common.png
Bundle_B: Enemy_B.prefab → Shared_Material.mat → Texture_Common.png
                               │
                  Có thể trùng dependency trong hai bundles
                               │
                     Initial download tăng bất ngờ
```

Sau khi build Addressables, dùng **Build Layout Report** (nếu package hỗ trợ), nhóm Analyze/`Check Duplicate Bundle Dependencies` hoặc công cụ tương đương để xem bundle nào chứa dependency trùng. Xem cả **group packing mode**, labels và content-update policy.

**Không sửa bằng cách chuyển bừa tất cả assets sang một bundle khổng lồ**: có thể giảm trùng nhưng làm tăng thời gian tải, khó cập nhật và khiến một thay đổi nhỏ phải phát hành lại bundle lớn. Đánh giá cả **cấu trúc phụ thuộc, tần suất cập nhật và thời điểm cần tải**.

**Local vs remote:** một Addressables remote group có thể **không nằm trong tải ứng dụng ban đầu**, nhưng vẫn là chi phí download và cache khi người chơi truy cập. Một asset được tham chiếu trực tiếp trong scene và đồng thời được đánh địa chỉ riêng **có thể** tạo bản đóng gói trùng tùy pipeline/config; xác minh trên Build Layout thay vì đoán.

## 4. Những loại dữ liệu thường chiếm kích thước lớn

### 4.1. Texture và Sprite Atlas

Với texture, giá trị ảnh gốc không quyết định dung lượng cuối cùng. Quy trình import có thể thay kích thước, định dạng GPU, mipmap và khả năng nén theo từng target.

| Hạng mục | Cần hỏi | Tác động/đánh đổi |
| --- | --- | --- |
| **Max Size** | Hình nền 4096 px có cần thiết trên điện thoại nhỏ? | Giảm pixel có thể giảm bộ nhớ/size, nhưng ảnh bị mờ |
| **Format** | ASTC/ETC2/BCn hoặc format khác có được thiết bị hỗ trợ? | Size và quality thay đổi; format sai gây fallback/tăng memory |
| **Mipmaps** | Texture 3D cần mipmap, icon UI luôn hiện một kích thước? | Mipmap tăng dữ liệu nhưng cải thiện sampling, giảm aliasing |
| **Read/Write Enabled** | Script có thật sự đọc pixel CPU không? | Thường tác động RAM/runtime, không nên gọi là giải pháp giảm gói chắc chắn |
| **Sprite Atlas** | Nhiều sprite có bị đóng thành atlas/texture lớn hoặc trùng atlas không? | Có thể giảm state changes nhưng thêm padding/unused pixels |
| **Platform Overrides** | Android và desktop có format/max size khác nhau? | Cùng project có hai kết quả build khác nhau |

**Minh họa số học:** texture RGBA32 2048×2048 chưa mipmap khoảng **16 MiB** raw pixel; nếu downscale còn 1024×1024, raw pixel khoảng **4 MiB**. Đây là **tiềm năng giảm dữ liệu pixel khoảng 75%**, không phải lời hứa APK/AAB giảm 12 MiB vì các định dạng nén, metadata và việc đóng gói khác nhau.

Với texture có mipmaps đầy đủ, dữ liệu thô thường tăng khoảng **1/3** so với level 0 (tùy kích thước/format); không tắt mipmaps hàng loạt trên texture 3D chỉ vì muốn giảm size rồi gây shimmering hoặc hiệu ứng thị giác kém.

### 4.2. Audio và video

- `AudioClip` với **Load Type** và **Compression Format** ảnh hưởng dung lượng gói, CPU decode, RAM và latency; kiểm tra chất lượng âm thanh sau khi đổi.
- Một file WAV nguồn có thể lớn nhưng Unity có thể nén sang Vorbis/ADPCM tùy import settings; đừng chỉ nhìn WAV trong thư mục `Assets`.
- BGM dài thường đáng thử streaming thay vì giải nén hoàn toàn vào RAM, nhưng streaming không đồng nghĩa loại bài nhạc khỏi build.
- Một đoạn thoại lồng tiếng được dịch nhiều ngôn ngữ có thể tạo nhiều `AudioClip`; cân nhắc tải theo locale, fallback và chính sách tải offline.
- Video/tutorial cinematic lớn nên cân nhắc độ phân giải, codec, bitrate và việc tải theo nhu cầu; kiểm tra nền tảng có hỗ trợ codec và chế độ streaming đã chọn không.

**Đừng giảm bitrate mọi clip theo một thông số cố định**: tiếng nói có thể cần độ rõ, âm ngắn (SFX) có thể thích hợp nén khác nhạc dài. Thử nghe trên thiết bị/loa/ tai nghe của nhóm người dùng mục tiêu.

### 4.3. Mesh, animation, shader và fonts

- **Mesh:** số vertices/normals/tangents/UV, blend shapes, skinning và mesh compression ảnh hưởng size; đặt độ chính xác hợp lý, kiểm tra lỗi biến dạng và LOD.
- **Animation:** clip dài, keyframes dày và controller ít dùng có thể chiếm data; tối ưu đường animation nhưng kiểm tra nhân vật vẫn chạy đúng.
- **Shader variants:** nhiều keyword và graphics settings có thể khiến build chứa nhiều variant; dùng shader stripping chính xác, tránh strip nhầm material/quality path chỉ có ở Player.
- **TextMeshPro fonts:** atlas kích thước lớn hoặc fallback fonts cho nhiều ngôn ngữ có thể tăng gói; giảm không có chiến lược khiến chữ Việt/Nhật bị thiếu glyph.
- **Native plugins:** .so/.a/.dll, kiến trúc ARM, thư viện quảng cáo/analytics và runtime backend có chi phí cố định; rà Plugin Import Settings, architectures và SDK thực sự dùng.

**Không nhầm mục tiêu:** giảm poly count có thể giúp rendering nhưng **không chắc làm APK giảm nhiều**; giảm shaders variants có thể giúp build size nhưng có rủi ro nghiêm trọng nếu một shader chỉ được dùng trong prefab tải động rồi bị strip.

## 5. Kích thước gói thay đổi theo cách phân phối

### 5.1. Android: APK khác AAB và tải qua cửa hàng

`APK` là một artifact cài đặt; `AAB` là **định dạng phân phối** cho cửa hàng tạo APK splits/asset delivery phù hợp thiết bị. Dung lượng tệp AAB trên máy build **không phải** số MB chính xác một người chơi sẽ tải xuống. Architecture, texture compression, language splits, asset packs và cơ chế store đều ảnh hưởng.

Khi muốn biết “người chơi tải bao nhiêu”, đo hoặc dùng công cụ phân tích/phân phối của **cửa hàng hoặc bundle analyzer tương ứng**, trên cấu hình thiết bị đại diện. Đừng so kích thước một APK debug universal với dung lượng tải từ một AAB Release được chia theo ABI rồi tuyên bố tối ưu thành công.

### 5.2. iOS: IPA và dung lượng cài đặt

`IPA` là artifact đóng gói từ quy trình Xcode/signing; App Store có cơ chế xử lý và phân phối riêng. Kích thước IPA, download và installed size không nhất thiết giống nhau. Kiểm tra phần resources, native frameworks, architectures và build options trong pipeline chính thức.

### 5.3. Windows/macOS/Linux và WebGL

- **Desktop:** folder Player có executable, dữ liệu game và thư viện/plugin. Nếu phát hành archive/installer có nén, cần đo **cả output folder lẫn installer/tải xuống**, ghi compression.
- **WebGL:** file wasm, data files, loader/framework và các file nén theo cấu hình thường chi phối tải trang; CDN compression, browser cache, Addressables remote và memory runtime khác kích thước file chuyển qua mạng.
- **Server/headless:** nếu có Server build, đừng để logic server bắt buộc kéo toàn bộ client-only texture/audio/UI chỉ vì references; kiểm tra pipeline/scene phụ thuộc thực tế, không cho rằng một define tự strip hết presentation.

Mọi phép đo phải ghi **artifact nào, ở giai đoạn nào, trên target nào**.

## 6. Ghi số liệu tự động bằng BuildReport trong Editor

Script ví dụ dưới đây chạy **chỉ trong Unity Editor**. Nó triển khai `IPostprocessBuildWithReport` để in thống kê sau mỗi Player build thành công. Không thêm file log tùy ý và không sửa nội dung build; chỉ hỗ trợ quan sát.

Đặt file tại `Assets/Editor/GameBuildSizeAudit.cs` **hoặc** trong một Editor-only assembly. File này **không được đưa vào assembly runtime**, vì namespace `UnityEditor` không tồn tại trong Player.

```csharp
using System;
using System.Globalization;
using System.Linq;
using UnityEditor;
using UnityEditor.Build;
using UnityEditor.Build.Reporting;
using UnityEngine;

public sealed class GameBuildSizeAudit : IPostprocessBuildWithReport
{
    public int callbackOrder => 100;

    public void OnPostprocessBuild(BuildReport report)
    {
        if (report == null ||
            report.summary.result != BuildResult.Succeeded)
            return;

        BuildSummary summary = report.summary;

        Debug.Log(
            "[BuildAudit] Target=" + summary.platform +
            " | Size=" + ToMiB(summary.totalSize) + " MiB" +
            " | Time=" + summary.totalTime.TotalSeconds.ToString(
                "F1", CultureInfo.InvariantCulture) + " s");

        if (report.files == null)
            return;

        // Đây là file đầu ra của build, KHÔNG phải danh sách
        // toàn bộ source PNG/AudioClip trong Assets.
        var largestFiles = report.files
            .Where(file => file.size > 0)
            .OrderByDescending(file => file.size)
            .Take(12);

        foreach (BuildFile file in largestFiles)
        {
            Debug.Log(
                "[BuildAudit] " + ToMiB(file.size) + " MiB | " +
                file.role + " | " + file.path);
        }
    }

    private static string ToMiB(double bytes)
    {
        return (bytes / (1024d * 1024d))
            .ToString("F2", CultureInfo.InvariantCulture);
    }
}
```

### 6.1. Đọc kết quả từ script đúng cách

Ví dụ log **giả định**:

```text
[BuildAudit] Target=Android | Size=168.40 MiB | Time=135.0 s
[BuildAudit] 92.10 MiB | ... | .../data...
[BuildAudit] 32.50 MiB | ... | .../lib...
[BuildAudit] 18.20 MiB | ... | .../assets...
```

Con số này chỉ cho biết **phân bổ output được report**, không chứng minh 92,10 MiB dữ liệu file `data` đều là texture và càng không khẳng định store download đúng 168,40 MiB. Muốn thấy **asset nguồn** chiếm bao nhiêu, tiếp tục xem packed assets, Addressables Build Layout hoặc hệ thống đo của pipeline.

**Lưu ý version:** script dựa vào các API `BuildReport.files`/`BuildFile.size`/`BuildSummary` có ở những dòng Unity hỗ trợ build reporting; nếu bản Unity đang dùng có khác biệt API, kiểm tra docs/IDE của **chính phiên bản** và điều chỉnh. `IPostprocessBuildWithReport` chỉ chạy khi build hoàn tất và không thay thế kiểm tra trạng thái trước build. Không nên sửa data hoặc xóa file output ngay trong callback báo cáo khi chưa có yêu cầu của pipeline.

### 6.2. Mẫu bảng baseline để lưu trong công cụ QA

| Trường | Giá trị ví dụ | Tại sao cần |
| --- | --- | --- |
| Build ID/commit | `release-android-021` | Gắn với nguồn đã đóng gói |
| Unity version | Theo project | Cùng bộ công cụ import/build |
| Target + ABI | Android, arm64 | So cùng kiến trúc |
| Build type | Release-like, IL2CPP | Tránh so khác options |
| Artifact | AAB | Cùng định dạng phân phối |
| Artifact size | 96 MiB | Số đo file AAB cụ thể |
| Download estimate | Theo store/device | Không lấy tự động từ file AAB |
| Installed footprint | Theo thiết bị sau cài | So app/data/cache thực tế |
| BuildReport summary | Theo API Unity | So trend cùng pipeline |
| Addressables local/remote | Ghi group/build version | Biết data nằm trong gói hay tải sau |
| Đường thay đổi | Compression/texture/asset removal | Liên hệ nguyên nhân và kết quả |
| QA result | Scene/Audio/Shader/Locale PASS/FAIL | Không chấp nhận size giảm nhưng game hỏng |

Để kiểm soát CI, có thể chọn **ngưỡng cảnh báo** đối với đúng artifact của từng target, ví dụ AAB tăng quá **5 MiB** so với baseline thì yêu cầu giải thích. Đây là chính sách đội tự đặt; không có “chuẩn Unity” yêu cầu mọi game dưới một dung lượng cố định.

## 7. Quy trình tối ưu có bằng chứng

Một quy trình ít rủi ro:

1. **Cố định target và phương pháp đo.** Build Release-like, lưu commit, cấu hình, kích thước file, report và danh sách local/remote bundles.
2. **Xếp hạng đầu ra lớn.** Dùng Build Report, packed assets, Build Layout; chọn một nhóm có đóng góp đủ lớn: texture, audio, video, plugin, font, shader hoặc Assets/Resources.
3. **Truy nguồn và phân loại.** Asset đang được dùng, dùng hiếm, trùng bundle, nằm trong Resources không cần thiết, file test lạc vào StreamingAssets hay package dư?
4. **Chọn một thay đổi nhỏ và có thể đảo ngược.** Ví dụ giảm max size của ba tutorial textures không cần 4K, loại file WAV cũ khỏi Resources sau khi xác minh references, sửa nhóm dependency Addressables.
5. **Build lại cùng cấu hình.** Đo cùng đơn vị và artifact; tính chênh tuyệt đối và phần trăm.
6. **Kiểm tra chức năng.** Load tất cả scene, spawn prefab, âm thanh đa locale, textures/sprites/shaders, màn loading, save, DLC, offline/reconnect nếu có.
7. **Đo runtime.** Trên Player đích, xem frame time, RAM/VRAM, GC, loading và nguy cơ hitch sau khi chuyển content sang remote.
8. **Chốt hoặc hoàn tác.** Ghi hiệu quả và đánh đổi; không giữ thay đổi chỉ vì một số MiB giảm mà ảnh bị vỡ, âm thanh lỗi hoặc asset thiếu.

Đặc biệt: **đừng xóa trực tiếp `Library` hoặc build cache rồi coi file project giảm là game phát hành nhẹ hơn**. Cache giúp tốc độ import/build; nó thường không phải dữ liệu được phát hành. Dọn cache có thể chỉ làm build tiếp theo chậm hơn và không giải quyết nguyên nhân gói lớn.

### 7.1. Ví dụ thử tối ưu có kiểm soát

Giả sử hai build **Android AAB Release-like cùng cấu hình** được đo:

| Lần đo | AAB artifact | Installed footprint trên cùng thiết bị |
| --- | ---: | ---: |
| **Trước** – baseline B-101 | 120 MiB | 260 MiB |
| **Sau** – B-102, đã sửa dependencies và import settings | 99 MiB | 242 MiB |

Phép tính:

- AAB giảm `120 - 99 = 21 MiB`, tỷ lệ `21 / 120 × 100% = 17,5%`.
- Installed footprint giảm `260 - 242 = 18 MiB`, tỷ lệ `18 / 260 × 100% ≈ 6,9%`.
- **Không cộng** `21 + 18` thành “tiết kiệm 39 MiB”, vì đó là hai số đo **khác phạm vi**.
- Chưa thể tuyên bố **download qua store** giảm 21 MiB nếu chưa đo cách cửa hàng phân phối AAB cho thiết bị cụ thể.

Sau khi sửa, game cần qua QA nội dung và hiệu năng; nếu missing texture ở một scene ít gặp, thay đổi **không đạt**, dù file nhỏ hơn.

### 7.2. Quy tắc ưu tiên đơn giản

Khi backlog có nhiều ý tưởng, đánh giá:

```text
Giá trị kỳ vọng = size reduction có bằng chứng
                  × mức quan trọng của gói ban đầu
                  − rủi ro gameplay/quality
                  − chi phí bảo trì/update/QA
```

Đây là cách suy nghĩ định tính, không phải công thức số học cố định. Xóa 30 MiB audio không dùng có thể đáng ưu tiên hơn viết hệ thống tải remote phức tạp để tiết kiệm 2 MiB ban đầu. Mặt khác, một localization pack hiếm dùng nhưng bắt buộc theo chính sách offline không được tự loại chỉ vì ít người mở.

## 8. Lỗi suy luận thường gặp

| Kết luận sai | Vì sao sai | Cách xác minh đúng |
| --- | --- | --- |
| “`Assets` tăng 1 GB nên APK tăng 1 GB” | Project chứa dữ liệu nguồn/cache không nhất thiết vào build | Đọc build output/asset references |
| “`BuildReport.totalSize` chính là download store” | AAB/splits/compression/store có đường tính khác | Đo artifact và download theo thiết bị |
| “Đã xóa prefab khỏi Hierarchy nên asset không còn trong build” | Scene khác, prefab ref hoặc Resources còn kéo dependency | Truy mọi nguồn đóng gói |
| “Asset trong `Resources` không ai gọi nên Unity tự bỏ” | Resources thường đưa vào build theo vị trí thư mục | Loại/di chuyển có kiểm soát và rebuild |
| “Remote Addressables không chiếm dung lượng nữa” | Nó chuyển sang tải về/cache khi cần | Đo initial + subsequent download và storage |
| “Chia bundle giúp mọi thứ nhỏ hơn” | Shared deps có thể bị đóng trùng ở nhiều bundle | Xem Build Layout/duplicate dependencies |
| “PNG 2 MiB thì VRAM cũng 2 MiB” | Pixel format/mipmaps khác nén của PNG | Xem texture import, Memory Profiler/target GPU |
| “Tắt mọi shader variant đều tốt” | Shader/quality path cần thiết có thể mất | Kiểm render từng Player/quality level |
| “WebGL gzip file nhỏ nên RAM cũng nhỏ” | Runtime data/wasm được giải nén, phân bổ khác | Đo browser memory và loading |
| “Build Development lớn hơn nên Unity bị lỗi” | Debugging/profiler/symbols khác Release | So cùng build options |
| “Chuyển một video sang remote luôn tăng UX” | Người chơi có thể bị chờ tải khi vừa vào màn | Test offline, cache và tốc độ mạng thật |
| “Sau tối ưu dung lượng, FPS chắc tốt hơn” | Size file không chứng minh CPU/GPU workload giảm | Profile runtime trên thiết bị đích |

## 9. Bài thực hành: truy tìm dữ liệu thừa của game Unity

### 9.1. Dữ kiện

Game co-op `SkyHarbor` có ba scene `MainMenu`, `Harbor` và `Arena`, dùng prefab nhân vật, Sprite Atlas UI, texture môi trường, tiếng hiệu ứng, nhạc nền và một tutorial video. Team chuẩn bị **Android AAB Release-like (IL2CPP arm64)** để phát hành. Các số liệu dưới đây **hoàn toàn giả định** và đã được đo trên **cùng pipeline/cùng thiết bị**:

| Số đo | Build B-101 | Mục tiêu của nhóm |
| --- | ---: | --- |
| File AAB đã xuất | **120 MiB** | Giảm ít nhất **15%** |
| Installed footprint | **260 MiB** | Không được tăng |
| Thời gian từ mở app đến Main Menu | **9,0 giây** | Không vượt **10,0 giây** |
| p95 frame time ở Arena | **19 ms** | Không được xấu hơn baseline |
| Player code/engine/plugins | Đã bao gồm trong build | Không xóa plugin chưa xác minh |

Nhóm phát hiện trong project:

- `Assets/Game/Resources/Audio/old_boss_dialogue.wav` là lời thoại cũ đã bỏ, nhưng còn trong Resources.
- `Assets/StreamingAssets/Tutorial/old_intro_4k.mp4` là video thử nghiệm, không còn được gọi trong game.
- Một texture môi trường độ phân giải 4096 còn bị tham chiếu bởi prefab ở `Arena`, dù phiên bản 2048 đã đủ nhìn rõ trên thiết bị đích.
- Hai Addressables local bundles tham chiếu cùng texture/material; báo cáo Build Layout chỉ ra dependency đóng trùng.
- Có bốn file PNG 300 MB trong thư mục làm việc của họa sĩ **không tham chiếu bởi bất kỳ scene, Resources, StreamingAssets, Addressables hay preloaded assets nào**.
- Đội đang so một **Windows Development Build** với AAB Release và định dùng chênh lệch để kết luận Android tối ưu hơn.

Sau khi sửa **chỉ các dữ liệu có bằng chứng** và build lại với cùng cấu hình, nhóm thu được số đo giả định B-102: **AAB 99 MiB; installed footprint 242 MiB; thời gian mở app 9,4 giây; p95 Arena 19 ms**.

**Yêu cầu:**

1. Giải thích sự khác nhau giữa dung lượng `Assets`, `BuildReport.summary.totalSize`, file AAB, download store, installed footprint và RAM/VRAM.
2. Trong các phát hiện trên, hãy phân loại asset **có khả năng làm AAB lớn** và asset **không có bằng chứng được đóng vào Player**. Nêu thao tác kiểm tra trước khi xóa.
3. Trình bày cách xác minh `old_boss_dialogue.wav`, `old_intro_4k.mp4` và texture môi trường 4096 có thật sự hiện diện trong gói qua đường nào.
4. Với hai local Addressables bundles cùng dependency, hãy đề xuất kiểm tra và sửa **không tạo một bundle khổng lồ**.
5. Vì sao không được so Windows Development Build với AAB Release để kết luận về tối ưu?
6. Tính số MiB và phần trăm giảm AAB B-101 → B-102. Có đạt mục tiêu giảm ít nhất 15% không?
7. Tính thay đổi installed footprint, thời gian khởi động và p95; đánh giá mục tiêu chức năng/hiệu năng với **đúng phạm vi số liệu đã cho**.
8. Thiết kế tối thiểu tám bước QA sau chỉnh sửa, gồm prefab/scene, âm thanh, texture, Addressables, offline, locale, thiết bị và đo bộ nhớ.
9. Nêu cách để tránh “xóa nhầm” assets hoặc chỉ giảm bundle download bằng cách chuyển chi phí sang thời gian tải content bắt buộc.

### 9.2. Tự đối chiếu và lời giải

**Câu 1.** Project Assets gồm cả source không được build; BuildReport là thống kê theo cách Unity report; AAB là artifact phân phối; store download phụ thuộc splits/device; installed size là app/data sau cài, còn RAM/VRAM là dữ liệu runtime resident. Không dùng một số thay cho số khác.

**Câu 2.** Resources WAV cũ, StreamingAssets video cũ, texture 4096 đang được prefab dùng và Addressables duplicate **đều có khả năng góp vào dữ liệu đóng gói**. Bốn PNG tổng 300 MB được mô tả là **không có nguồn tham chiếu/đóng gói**, nên không có bằng chứng chúng làm Player lớn; dọn khỏi repo có thể hữu ích nhưng chưa chứng minh giảm AAB. Phải kiểm tra assets/scene references, Build Report/Build Layout, test sau khi xóa trong source control.

**Câu 3.** `Resources` thường được ship theo thư mục; kiểm tra key/load path rồi BuildReport/packed-assets. `StreamingAssets` được đóng gói theo platform; kiểm artifact/báo cáo và lệnh copy/content build. Texture 4096 nằm trong dependency của prefab `Arena`, nên kiểm import override/packing; nếu giảm max size, so render chất lượng thực trên device.

**Câu 4.** Dùng Addressables Build Layout và Analyze duplicate bundle dependencies, xem texture/material dùng chung thuộc group nào, cân nhắc tách shared dependency thành bundle riêng **vừa đủ**, hoặc điều chỉnh packing/label theo thời điểm sử dụng; build content lại và so local bundles/update behavior. Không gom tất cả content vào một bundle lớn.

**Câu 5.** Khác platform, scripting backend/ABI, debug symbols, compression và phân phối nên **không cùng cơ sở so sánh**. Muốn so size, dùng cùng Android AAB Release-like và chỉ thay yếu tố đang tối ưu.

**Câu 6.** AAB giảm `120 − 99 = 21 MiB`. Tỷ lệ giảm `21 / 120 × 100% = 17,5%`, **đạt** mục tiêu ít nhất 15%. Không khẳng định store download cũng giảm 21 MiB nếu chưa đo.

**Câu 7.** Installed giảm `260 − 242 = 18 MiB` (≈ `6,9%`) và không tăng; khởi động tăng `9,4 − 9,0 = 0,4 giây` nhưng vẫn ≤ 10,0 giây; p95 Arena `19 → 19 ms` không xấu hơn baseline. **Các mục tiêu định lượng đã cho đạt**, nhưng còn cần QA chức năng và nhiều thiết bị trước khi phát hành.

**Câu 8.** Ví dụ: (a) mở từng scene và spawn prefab/variant; (b) phát đúng âm thanh boss hiện tại, không thiếu clip; (c) texture 2048 vẫn đủ sắc nét ở thiết bị và quality levels; (d) shader/material không hồng; (e) Build Layout hết duplicate dự kiến và local/remote labels đúng; (f) chơi offline/connection yếu, không chặn tutorial bắt buộc; (g) locale/font/subtitles/audio; (h) cold start và p95 trên Android mục tiêu; (i) memory/VRAM và streaming/caching; (j) Android AAB artifact và install/download theo cách phát hành thật.

**Câu 9.** Xóa bằng thay đổi có kiểm soát trong source control, rà references, build và chơi lại nội dung liên quan. Chuyển remote chỉ khi gameplay chịu được tải sau; đo **initial download + subsequent downloads + installed/cache + startup**. Nếu video cần trước màn đầu, remote có thể chỉ tạo một màn chờ mới.

### 9.3. Tiêu chí hoàn thành

- Biết đo riêng `BuildReport`, artifact, download và installed size, không nhầm với project cache hay runtime memory.
- Đọc các trường `BuildSummary`/`BuildFile` và sử dụng các báo cáo phụ trợ/Addressables Build Layout để truy nguồn asset.
- Phát hiện các nguyên nhân thường gặp: `Resources`, `StreamingAssets`, scene dependencies, Addressables duplicate, texture/audio/video/shader/plugin.
- Tối ưu một nhóm asset có đo lường, giữ platform/build options nhất quán và không phá nội dung.
- Dùng script Editor-only để audit build; không để `UnityEditor` vào Player runtime.
- Kiểm thử chức năng, tải scene, offline/localization, CPU/GPU/memory và chất lượng hình/âm trên thiết bị đích.

**Kết quả cần đạt:** người học phân tích được Build Report và kích thước gói Unity theo từng nền tảng, truy nguyên dữ liệu được đóng gói nhưng không còn cần thiết, biết giảm dung lượng qua import settings/asset dependencies và Addressables mà không làm hỏng scene, prefab, hình ảnh hay âm thanh, đồng thời dùng số liệu trước–sau và Player QA để chứng minh cải thiện thật thay vì suy đoán từ dung lượng thư mục project.
