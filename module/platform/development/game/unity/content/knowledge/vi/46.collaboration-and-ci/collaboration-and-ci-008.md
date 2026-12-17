# Kiểm tra hiệu năng và kích thước gói theo từng mốc phát hành

## 1. Bài toán: bản chạy nhanh hơn nhưng vẫn không đủ điều kiện phát hành

Một nhóm phát triển game Unity có nhiều Scene, Prefab nhân vật, C# `MonoBehaviour`, vật lý, hiệu ứng hình ảnh, âm thanh và nội dung tải thêm. Ở mốc `R2.4`, game ổn định trên hai máy kiểm thử. Đến mốc `R2.5`, một người báo “FPS ở máy của tôi không đổi”; một người khác phát hiện gói Android tăng đáng kể và game giật sau 20 phút. Nếu chỉ xem “CI build xanh” hoặc FPS trung bình của Editor, nhóm khó biết có nên phát hành không.

Vấn đề có ba lớp:

1. **Chất lượng thay đổi theo từng mốc:** cần một baseline có thể truy vết, không so với một con số ghi nhớ.
2. **Hiệu năng phụ thuộc thiết bị và điều kiện đo:** build trên CI runner khác việc đo trên Android/iOS/PC thật; instrumentation cũng có chi phí.
3. **Kích thước là nhiều đại lượng:** kích thước `.aab`/`.apk`, bytes tải về, dung lượng đã cài, dữ liệu sau tải bổ sung và bộ nhớ runtime không thể dùng thay nhau.

Trong chương **Cộng tác và CI** của module `GAME_UNITY`, bài này xây quy trình phối hợp giữa lập trình viên, người làm nội dung, build engineer và QA để kiểm tra **hiệu năng + kích thước gói** trước mỗi mốc phát hành. Mục tiêu là một **release gate** có tiêu chí rõ, bằng chứng đo được và cách xử lý sai lệch, thay vì phát hành dựa trên cảm giác.

### Sau bài, bạn sẽ làm được

- Định nghĩa mốc `baseline`, `candidate` và nhóm thiết bị/Scene dùng để so sánh.
- Thu và phân tích `frame time` P50/P95/P99, thời gian tải, GC, memory, thermal và các thước đo liên quan bằng công cụ phù hợp.
- Đọc `BuildReport`, lưu hash artifact, phân biệt kích thước gói nén, cài đặt và tải bổ sung.
- Tổ chức pipeline CI nhiều tầng: PR checks, nightly device runs, release-candidate validation và quyết định phát hành.
- Tạo metadata + báo cáo kết quả có thể tái hiện, hạn chế regression không có chủ sở hữu.
- Viết ví dụ C# đo frame intervals trong Player, Editor build Android AAB và đánh giá gate.
- Thử một bài toán tính toán có nhiều điều kiện cùng áp dụng, không đánh đồng PASS hiệu năng với PASS toàn bản.

**Lưu ý phiên bản:** Unity 6 thường dùng **Build Profiles**, phiên bản cũ dùng **Build Settings**; Build Pipeline, BuildReport, scripting backend, Profiler, Android/iOS/WebGL outputs và test automation phụ thuộc Unity/editor packages và nền tảng. Các script bên dưới là **mẫu kỹ thuật để điều chỉnh theo project**, chưa được biên dịch trên một phiên bản Unity cụ thể.

## 2. Mốc phát hành là một bộ bằng chứng, không chỉ một tag Git

Một mốc nên có **source revision, cấu hình build, nội dung được đóng gói, artifacts và kết quả QA**.

| Khái niệm | Định nghĩa | Cần giữ lại |
| --- | --- | --- |
| **Baseline** | Bản đã được chấp nhận làm chuẩn so sánh trên một target cụ thể | Build ID, artifact/hash, kết quả benchmark, danh sách thay đổi và môi trường. |
| **Candidate** | Bản chuẩn bị chấp nhận cho mốc tiếp theo | Cùng các trường baseline và diff có chủ sở hữu. |
| **Release channel** | Internal/QA/staging/production theo quy trình nhóm | Cấu hình identity, signing, endpoint, feature flags và quyền truy cập. |
| **Device tier** | Nhóm thiết bị đại diện cho mức hỗ trợ của sản phẩm | Mã thiết bị, OS, GPU/SoC khi cần, resolution, thermal/network constraints. |
| **Test scenario** | Đường đi được xác định: Scene, input, thời lượng, số NPC/VFX, camera | ID testcase, scripts, seed và expected behavior. |
| **Release gate** | Quy tắc quyết định PASS/FAIL/UNVERIFIED theo target và chỉ số | Ngưỡng tuyệt đối, mức regression, số lượt chạy, phương án xử lý ngoại lệ. |

**Không lấy build gần nhất làm baseline một cách tự động.** Nếu bản gần nhất đã có regression nhưng chưa được chấp thuận, việc dùng nó làm baseline sẽ âm thầm “hợp thức hóa” lỗi. Baseline phải là **mốc được lựa chọn có chủ đích** và được giữ nguyên cho tới khi policy cho phép đổi.

### Khóa của một phép so sánh công bằng

```text
(platform, device-tier, OS, graphics API, rendering pipeline,
 build variant, scripting backend, quality/render scale,
 target FPS/VSync, scenario ID, measurement phase)
```

Thay một biến trong khóa trên có thể làm số liệu khác. Ví dụ cùng Unity source nhưng chạy URP render scale 0,7 thay vì 1,0 thì GPU frame time thấp hơn **không chứng minh** code đã được tối ưu. Một benchmark Android khác OS hoặc khác trạng thái nhiệt cần ghi rõ và thường không so trực tiếp nếu chưa có phân tích.

## 3. Pipeline CI: phần nào tự động, phần nào cần máy thật?

```mermaid
flowchart TD
    PR[Pull request / change set] --> Validate[Static checks + EditMode/PlayMode tests]
    Validate --> Build[CI Build Player cho target]
    Build --> Artifacts[Artifact hash + BuildReport + manifest]
    Artifacts --> Inspect[Package inspection / content budgets]
    Inspect --> Device[Device lab: cold/warm/sustained performance]
    Device --> Compare[Compare to approved baseline]
    Compare --> Gate{PASS / FAIL / UNVERIFIED?}
    Gate -->|PASS| Approval[Release candidate approval]
    Gate -->|FAIL| Fix[Owner investigates + new candidate]
    Gate -->|UNVERIFIED| Evidence[Thu thêm bằng chứng / test thiếu]
    Fix --> PR
    Evidence --> Device
```

| Tầng | Trigger gợi ý | Đầu ra bắt buộc | Có cần thiết bị đích? |
| --- | --- | --- | --- |
| **PR validation** | Mỗi pull request | Compile, EditMode tests, lint/data validation, changed asset summary | Không nhất thiết. |
| **Nightly build** | Mỗi ngày hoặc sau đợt merge lớn | Player builds, BuildReport, size diff, smoke tests | Thường có một số target thiết bị. |
| **Performance benchmark** | Nightly/đổi Render Pipeline/asset lớn | P50/P95/P99, GC, load time, memory, device metadata | **Có** cho kết luận hiệu năng thiết bị. |
| **Release candidate** | Khi đóng scope phát hành | Full supported-device matrix, install/upgrade, package/signing checks | **Có**, đặc biệt mobile/console/XR. |
| **Production rollout** | Sau QA và phê duyệt | Final hashes, symbols, store metadata, rollout/rollback policy | Dựa vào bằng chứng đã duyệt + production monitoring. |

Một CI runner không có GPU/OS/thermal giống thiết bị phát hành. Nó có thể tự động **build, kiểm tra kích thước, khởi chạy một số test**, nhưng **không được tự ghi GPU P95 của điện thoại là PASS** chỉ vì Headless Editor hoàn thành nhanh.

**UNVERIFIED là trạng thái riêng:** khi device farm không chạy hoặc thiết bị mất kết nối, đừng đổi kết quả thành PASS. Chính sách có thể cho phép retry job và người có thẩm quyền phê duyệt ngoại lệ có thời hạn; phải có lịch sử rõ.

## 4. Chọn benchmark scenario ổn định

Một phép đo liên tục nhìn vào Main Menu thường không phản ánh trận chiến có AI/physics/VFX. Nên chọn một tập nhỏ các **scenario có tải khác nhau** và dùng chúng xuyên nhiều mốc:

| Scenario | Hoạt động | Chỉ số chính |
| --- | --- | --- |
| `PERF-01-Combat` | Scene chiến đấu, số lượng NPC cố định, lộ trình camera và input xác định | CPU/GPU P95, spikes, GC, batches/draw calls. |
| `PERF-02-Traversal` | Di chuyển qua các vùng có streaming, culling và LOD | Frame pacing, asset load latency, peak memory. |
| `PERF-03-UI` | Mở Inventory lớn, đổi tabs, cập nhật nhiều phần tử | UI rebuild, CPU, GC Alloc, navigation response. |
| `PERF-04-SceneTransition` | Từ lobby sang gameplay, tải/giải phóng resource | Load time, peak memory, missing asset, scene cleanup. |
| `PERF-05-Sustained` | Chơi lặp trong khoảng 20 phút trên mobile | P95 phút đầu/phút cuối, thermal state nếu có, memory trend. |
| `SIZE-01-Artifact` | Build cùng target/profile/content và đo kích thước gói | AAB/APK/IPA/WebGL archive bytes và diff. |

Mỗi scenario cần ghi **cách đặt lại trạng thái ban đầu**: random seed nếu dùng được, số lượng NPC, thời điểm spawn, asset cache cold/warm, tài khoản/sandbox, network giả lập, target FPS và thời điểm bắt đầu/kết thúc đo.

### Phân biệt cold và warm

- **Cold start/load:** dữ liệu chưa nằm trong cache theo định nghĩa bài thử, có thể bao gồm shader warm-up/Addressables download/disk reads.
- **Warm run:** nội dung và một số cache đã được làm nóng; dùng để so tải lặp ổn định.
- **Sustained test:** tải chạy đủ lâu để phát hiện memory growth, thay đổi workload và thermal/performance state.

Đừng so **candidate warm** với **baseline cold** rồi công bố tăng hiệu năng. Cache/reset phải được mô tả và áp như nhau; nếu muốn đo cả hai, tạo hai testcase riêng.

## 5. Frame time: KPI có thể kiểm tra chứ không chỉ FPS trung bình

Với FPS mục tiêu `F`, ngân sách thời gian mỗi frame xấp xỉ:

```text
frameBudgetMs = 1000 / targetFPS

30 FPS  -> 33,33 ms/frame
60 FPS  -> 16,67 ms/frame
90 FPS  -> 11,11 ms/frame
120 FPS ->  8,33 ms/frame
```

Một trò chơi có FPS trung bình 60 vẫn có thể giật nếu nhiều frame mất 40–80 ms. Bởi vậy cần thêm **P50/P95/P99 frame interval** và **tỷ lệ frame vượt ngân sách**.

### Cách hiểu percentile

Với danh sách thời gian khung đã sắp tăng dần, **P95** là một giá trị mà khoảng 95% mẫu không vượt quá (tùy định nghĩa nội suy). Một phương pháp minh họa là `nearest-rank`:

```text
P95 = sortedFrames[ceil(0.95 × N) − 1]

N = 10.000 frames:
index 0-based = ceil(9.500) − 1 = 9.499
```

**Cần chốt cách tính trong CI**: các công cụ dùng quy tắc percentile khác nhau có thể cho giá trị khác ở mẫu nhỏ. Khi chuyển công cụ profiler, không so các con số nếu thuật toán/window/sample exclusions khác nhau.

| Metric | Trả lời câu hỏi | Lưu ý |
| --- | --- | --- |
| FPS trung bình | Throughput tổng quát thế nào? | Dễ che hitch. |
| P50 frame interval | Đa số frame điển hình ra sao? | Không nói rõ tail latency. |
| P95/P99 | Bao nhiêu frame chậm ở phần đuôi phân phối? | Phụ thuộc window, sample count và frame pacing. |
| % frames over budget | Có bao nhiêu frame vượt 33,3/16,7 ms? | Nên ghi cả budget, thời điểm và số frame. |
| CPU Main/Render Thread time | CPU thread nào chặn hoặc bận? | Profiler instrumentation có overhead. |
| GPU frame time | Shader, fill rate, overdraw, bandwidth có bottleneck? | Chỉ có khi target/tool hỗ trợ; không lấy số CPU thay GPU. |
| GC Alloc + GC spikes | Có churn hoặc collection gây hitch? | Profiler có thể thay overhead. |
| Scene/Addressables load time | Loading có đáp ứng UX không? | Tách cold, warm và background. |

**Không cộng P95 CPU + P95 GPU để tính P95 frame interval:** CPU/GPU chạy pipeline, các percentile có thể thuộc những frame khác nhau. Frame pacing còn chịu VSync, OS compositor, targetFrameRate và GPU present behavior.

## 6. Vì sao Development Build và Profiler có thể làm lệch phép đo?

| Biến thể | Giá trị | Cảnh báo |
| --- | --- | --- |
| **Editor Play Mode** | Điều tra logic/Scene nhanh | Editor có overhead, viewport và runtime khác Player. |
| **Development Build + Profiler** | Xác định CPU Timeline/GC/memory hotspots trên thiết bị | Instrumentation/network profiler có thể tác động FPS. |
| **Deep Profiling** | Xem call paths managed chi tiết trong trường hợp cần | Có thể làm chậm đáng kể; không dùng làm KPI phát hành. |
| **Release-like Player** | Đo KPI cuối trên hardware gần/phù hợp bản phát hành | Cần telemetry ít xâm lấn và cấu hình gần Release thực. |
| **Signed/distributed Release** | Chứng minh gói người dùng nhận đúng phiên bản | Cần kiểm tra signing, platform options, startup/upgrade riêng. |

**Chọn công cụ theo câu hỏi:** dùng Development Profiler để tìm nguyên nhân; đo lại Release-like để quyết định gate. Nếu chỉ có bản Development, có thể ghi kết quả chẩn đoán nhưng không tự tuyên bố đã đạt release-level frame time.

Đừng thay `Application.targetFrameRate`, `QualitySettings.vSyncCount`, render scale, graphics API hoặc shader quality giữa hai mốc mà không khai báo. Một game bị cap 30 FPS có thể trông “đều 33 ms” ngay khi GPU nhàn; muốn biết headroom cần profiler/thí nghiệm có kiểm soát, không đơn giản tắt cap rồi coi đó là cùng kịch bản.

## 7. Memory: RAM của Player khác kích thước gói trên đĩa

Một gói 160 MiB **không** nói game dùng 160 MiB RAM. Texture được nén trên đĩa có thể giải nén/đưa vào GPU memory; mesh, animation, AudioClip và Scene streaming có lifetime riêng. Ngoài ra, số liệu “memory” có nhiều nguồn:

| Metric | Nguồn đo | Cần phân biệt |
| --- | --- | --- |
| **Unity Total Allocated Memory** | Unity Profiler API/Memory module | Phần Unity theo dõi; không tương đương toàn process RSS. |
| **Unity Total Reserved Memory** | Unity allocator/reserved stats | Reserved khác used/allocated; có thể giữ sau khi unload. |
| **Managed heap/GC memory** | Managed profiler/GC stats | Không tính đầy đủ textures/GPU/native memory. |
| **OS process footprint / PSS / working set** | Android/iOS/OS tools phù hợp | Định nghĩa và phép đo khác nhau theo OS; dùng làm gate khi đã thống nhất. |
| **Peak during Scene load** | Profile theo timeline hoặc OS memory sampling | Có thể cao hơn steady state vì asset cũ/mới cùng tồn tại. |
| **Graphics/texture memory** | Device GPU tools/Unity estimates khi có | Không nhất thiết được OS công bố như một số chính xác duy nhất. |

**Không dùng `Profiler.GetTotalReservedMemoryLong()` làm “peak RAM của cả thiết bị”**. API này cho biết bộ nhớ reserved do các vùng Unity theo dõi; khi đánh giá giới hạn OS như 800 MB, phải định nghĩa rõ **nguồn OS measurement** và giữ nhất quán giữa baseline/candidate.

Khi người dùng di chuyển giữa Scene, AssetBundles/Addressables reference counts, `Destroy`, GC, `Resources.UnloadUnusedAssets` (khi được dùng phù hợp) và GPU resource lifetime có thể tạo peak. Test memory cần lặp load/unload để tìm **leak hoặc giữ reference**, không kết luận từ một snapshot riêng lẻ.

## 8. Kích thước gói: bốn đại lượng cần báo cáo riêng

```text
Package artifact size
  ≠ Download bytes qua store/CDN
  ≠ Installed disk footprint
  ≠ Runtime memory / GPU memory

Total delivered content =
  base package + additional downloaded assets theo đúng scope;
  KHÔNG tự cộng nếu có cache/dedup/chunks overlap.
```

| Chỉ số | Ví dụ | Dùng để quyết định |
| --- | --- | --- |
| **AAB/APK/IPA/archive bytes** | `Game.aab` = 160 MiB | Giới hạn artifact CI, theo dõi tăng/giảm sau thay asset/package. |
| **Store/device download size** | Split APKs, thinning, compression và delta update | Trải nghiệm người dùng khi tải/upgrade, khác artifact input. |
| **Installed footprint** | App binaries + resources được cài/giải nén, cache tùy OS | Dung lượng trống máy và yêu cầu cài đặt. |
| **Post-install content/downloads** | Addressables remote bundles, DLC, patch cache | Tổng lưu trữ và data usage sau chơi lần đầu. |
| **Runtime RAM / GPU** | Peak process footprint và texture buffers | Crash do thiếu bộ nhớ và frame pacing. |

**Đơn vị:** `1 MiB = 1.048.576 bytes`; `1 MB = 1.000.000 bytes`. Nếu CI ghi raw bytes, phải chuyển đổi nhất quán; đừng so 160 MB với 160 MiB như cùng số. Một mốc có thể đặt **ngưỡng absolute size** và **ngưỡng tăng so baseline** độc lập.

### APK, AAB, desktop và WebGL khác nhau

- **Android APK:** file APK là container nén có thể kiểm file length; khi cài, dung lượng và split config phụ thuộc đường phân phối.
- **Android AAB:** là upload artifact, **không** phải kích thước APK thực người dùng tải xuống; Play/bundletool có thể tạo split APKs theo ABI/language/density.
- **iOS IPA:** App Store thinning/slicing và signing làm kích thước tải/cài khác file IPA QA.
- **Desktop:** chỉ đo `Game.exe` là sai nếu nội dung nằm trong thư mục `Game_Data`, native libraries hoặc resource packs. Dùng thư mục/bản phân phối được quy định.
- **WebGL:** archive/build outputs `.wasm`, `.js`, `.data` và compression HTTP (`gzip`/`br`) ảnh hưởng transfer bytes. Kiểm response `Content-Encoding`, MIME type, cache và asset version chứ không chỉ đếm source output files.
- **Addressables:** package nhỏ có thể chuyển chi phí sang download lần chạy đầu. Gate phải có **budget cho nội dung phát hành đến tay người dùng**, không khuyến khích “giấu” asset lớn bằng remote bundle nếu mục tiêu là giảm data usage.

## 9. Đọc BuildReport để biết Unity đã đóng gói gì

`BuildPipeline.BuildPlayer` (Editor-only) trả `BuildReport`. Một số thông tin hữu ích:

| Trường/nguồn | Dùng để làm gì | Điểm dễ nhầm |
| --- | --- | --- |
| `BuildReport.summary.result` | Biết build succeeded/failed/cancelled | Không có exception không có nghĩa build succeeded. |
| `BuildReport.summary.totalSize` | Xem total size theo định nghĩa report của Unity | **Không mặc định bằng bytes file AAB/APK** hoặc store download. |
| `BuildReport.summary.totalTime` | Thời gian thực hiện build | Không phải thời gian load Scene khi game chạy. |
| `BuildReport.files` / details theo version | Xem files/dependencies trong report khi có | Chỉ hữu ích theo mức chi tiết/hỗ trợ của build report. |
| **Artifact file length** | Bytes thật của file được xuất | Cần xác nhận đúng output path/variant. |
| **SHA-256 artifact hash** | Ràng buộc báo cáo với đúng bytes đã kiểm thử | Không thay chữ ký, không chứng minh provenance nếu nguồn artifact không đáng tin. |
| **Platform installer/store estimate** | Kích thước tải/cài trên thiết bị | Cần đo/test theo distribution model. |

Trong Unity có thể yêu cầu **Detailed Build Report** (tùy phiên bản) để phân tích build asset categories/size. Tuy nhiên “đường nào chiếm nhiều MB” trong report có thể khác cách ZIP/AAB nén thực tế. Hãy dùng report để **tìm nghi vấn**, rồi kiểm packaged artifact và thiết bị.

### Nguyên nhân gói tăng thường gặp

| Thay đổi | Dấu hiệu | Kiểm chứng |
| --- | --- | --- |
| Texture 4K hoặc không nén phù hợp | Asset size/tải GPU tăng | Importer override theo Android/iOS, Texture Format và mipmaps. |
| AudioClip uncompressed/streaming settings | Gói và memory thay đổi | Audio import compression, mono/stereo, load type. |
| Font fallback/Localization tables | Tăng data/glyph atlas | Font asset bundles, duplicate languages, missing fallback. |
| Native SDK/AAR mới | Android binary lớn và manifest thêm components | Dependency graph, ABI .so, AAR transitive libs và packaged manifest. |
| Shader variants/URP assets | Build size tăng và startup hitch | Shader stripping policy/keyword usage, build report. |
| Resources và Addressables bị đưa hai lần | Duplicate content trong base/remote | Dependency ownership, group settings, bundle duplication analysis. |
| Scene hoặc test content vô tình bật | Scene/assets tăng | Scene list + asset references theo profile. |
| Compression/backend architecture đổi | Artifact bytes tăng/giảm không do gameplay | Giữ target/backend/compression comparable trước khi quy nguyên nhân. |

**Không giảm size bằng cách xóa ngẫu nhiên shader variant, localization fonts hoặc native libraries.** Mọi thay đổi cần test gameplay, render, âm thanh, ngôn ngữ, ABI và dynamic content trên target thật.

## 10. Editor C#: tạo Android AAB release candidate và lưu hash

Script mẫu `CiAndroidArtifactBuilder.cs` đặt trong `Assets/Editor` khi áp dụng vào một project học tập. Nó **không được chạy trong bước soạn bài này**. Ví dụ dùng target **Android**, đầu ra **AAB** và **không bật Development Build**; dự án cần được cấu hình Build Profile/Player Settings, signing và toolchain trước đó.

### `CiAndroidArtifactBuilder.cs`

```csharp
#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

[Serializable]
public sealed class ArtifactBuildManifest
{
    public string buildId;
    public string sourceRevision;
    public string unityVersion;
    public string target;
    public string buildVariant;
    public string artifactPath;
    public long artifactBytes;
    public string buildReportTotalSize;
    public string artifactSha256;
}

public static class CiAndroidArtifactBuilder
{
    [MenuItem("CI/Build Android Release Candidate (AAB)")]
    public static void BuildCandidate()
    {
        if (EditorUserBuildSettings.activeBuildTarget !=
            BuildTarget.Android)
            throw new InvalidOperationException(
                "Chuyển active target sang Android trước khi build.");

        if (!EditorUserBuildSettings.buildAppBundle)
            throw new InvalidOperationException(
                "Build Profile phải được cấu hình xuất AAB.");

        string[] scenes = EditorBuildSettings.scenes
            .Where(scene => scene.enabled)
            .Select(scene => scene.path)
            .ToArray();

        if (scenes.Length == 0)
            throw new InvalidOperationException(
                "Không có Scene nào được bật trong build.");

        string buildId =
            DateTime.UtcNow.ToString("yyyyMMddTHHmmssZ");
        string outputDirectory = Path.Combine(
            "Builds", "Android", "Candidate-" + buildId);
        Directory.CreateDirectory(outputDirectory);

        string outputPath = Path.Combine(
            outputDirectory, "Game.aab");
        var options = new BuildPlayerOptions
        {
            scenes = scenes,
            target = BuildTarget.Android,
            locationPathName = outputPath,
            // Detailed report hỗ trợ điều tra kích thước;
            // không bật Development / ConnectWithProfiler.
            options = BuildOptions.DetailedBuildReport
        };

        BuildReport report = BuildPipeline.BuildPlayer(options);
        if (report.summary.result != BuildResult.Succeeded)
            throw new InvalidOperationException(
                "Unity BuildReport báo build không thành công.");

        var file = new FileInfo(outputPath);
        if (!file.Exists || file.Length <= 0)
            throw new IOException("Thiếu AAB artifact sau build.");

        string sha256;
        using (SHA256 sha = SHA256.Create())
        using (FileStream stream = file.OpenRead())
        {
            sha256 = BitConverter.ToString(
                sha.ComputeHash(stream)).Replace("-", "");
        }

        string revision =
            Environment.GetEnvironmentVariable("BUILD_SOURCE_REVISION");

        var manifest = new ArtifactBuildManifest
        {
            buildId = buildId,
            sourceRevision = string.IsNullOrEmpty(revision)
                ? "UNSET" : revision,
            unityVersion = Application.unityVersion,
            target = BuildTarget.Android.ToString(),
            buildVariant = "ReleaseCandidateAAB",
            artifactPath = outputPath,
            artifactBytes = file.Length,
            buildReportTotalSize =
                report.summary.totalSize.ToString(),
            artifactSha256 = sha256
        };

        File.WriteAllText(
            outputPath + ".manifest.json",
            JsonUtility.ToJson(manifest, true));

        Debug.Log(
            $"[CI] result={report.summary.result}; " +
            $"sizeBytes={file.Length}; " +
            $"reportSize={report.summary.totalSize}; " +
            $"sha256={sha256}");
    }
}
#endif
```

### Những gì script bảo đảm — và không bảo đảm

- Không tạo Development Build vì chỉ dùng `BuildOptions.DetailedBuildReport`; **nhưng** nó **không tự kiểm tra** mọi profile override, graphics API, IL2CPP, managed stripping, package ID, signing, keystore và môi trường dịch vụ.
- `EditorUserBuildSettings.buildAppBundle` phải được cấu hình và kiểm tra trước; example không cố sửa global project settings trong lúc CI build.
- `FileInfo.Length` đo bytes của file AAB tạo ra; `BuildReport.summary.totalSize` là thống kê build của Unity, **không bắt buộc trùng**.
- `SHA-256` giúp xác nhận cùng artifact đã chuyển tới device lab, **không thay signing hoặc hệ artifact provenance**.
- `Build_SOURCE_REVISION` phải được CI điền từ source checkout đáng tin và tốt nhất giữ **package lock/editor version** ở manifest riêng. Nếu `UNSET`, **không dùng manifest này làm bằng chứng traceability đầy đủ**.
- Ví dụ không tự upload artifacts, không chạy Gradle lại, không kiểm Android manifest, không chạy QA trên máy và **không quản lý secrets**. Các bước đó thuộc pipeline phù hợp của tổ chức.
- `BuildProfiles` trên Unity mới có thể giữ scene list/overrides riêng; cần điều chỉnh script lấy **cấu hình của đúng profile** nếu dự án không dùng global `EditorBuildSettings.scenes`.
- Với iOS, Windows, macOS, Linux và WebGL, output layout/extension khác nhau; **không tái dùng `Game.aab`** để quyết định package size.

### Ghi đúng unit

```text
artifactMiB = artifactBytes / 1_048_576
sizeGrowthPct = 100 × (candidateBytes − baselineBytes)
                       / baselineBytes
```

Với baseline file **152 MiB** và candidate **160 MiB**, tăng `8 MiB` hay khoảng `5,26%`. Nếu gate quy định “tăng **không quá 5%**”, candidate FAIL theo gate tăng trưởng dù vẫn có thể thấp hơn một giới hạn tuyệt đối, ví dụ 162 MiB.

## 11. Player C#: thu frame intervals sau warm-up và xuất báo cáo

Để đo mức tương đối ít xâm lấn trong **Player build**, có thể lấy `Time.unscaledDeltaTime` tại `Update`, thu một cửa sổ gameplay đủ dài và **chỉ sort/ghi file sau khi dừng đo**. Phương án này là **bộ đo frame intervals đơn giản**, không thay thế GPU Profiler, Frame Timing Manager, OS frame pacing tools hoặc báo cáo memory footprint của hệ điều hành.

### `PlayerFrameWindowRecorder.cs`

```csharp
using System;
using System.IO;
using UnityEngine;
using UnityEngine.Profiling;

public sealed class PlayerFrameWindowRecorder : MonoBehaviour
{
    [SerializeField] private string scenarioId = "PERF-01-Combat";
    [SerializeField, Min(1f)] private float warmupSeconds = 15f;
    [SerializeField, Min(5f)] private float captureSeconds = 60f;

    private const int MaxFrames = 200000;
    private float[] samplesMs;
    private int sampleCount;
    private float startTime;
    private bool complete;
    private bool invalidDueToPause;
    private long peakUnityReservedBytes;

    [Serializable]
    private sealed class FrameReport
    {
        public string scenarioId;
        public string appVersion;
        public string unityVersion;
        public string platform;
        public string deviceModel;
        public string os;
        public int frameCount;
        public float p50FrameMs;
        public float p95FrameMs;
        public float p99FrameMs;
        public long peakUnityReservedBytes;
        public bool invalidDueToPause;
        public bool truncated;
    }

    private void Awake()
    {
        // Cấp phát một lần trước warm-up, tránh List tự nới
        // dung lượng giữa lúc đo.
        samplesMs = new float[MaxFrames];
        startTime = Time.realtimeSinceStartup;
    }

    private void Update()
    {
        if (complete || invalidDueToPause)
            return;

        float elapsed = Time.realtimeSinceStartup - startTime;
        if (elapsed < warmupSeconds)
            return;

        if (sampleCount >= MaxFrames ||
            elapsed >= warmupSeconds + captureSeconds)
        {
            Finish(sampleCount >= MaxFrames);
            return;
        }

        // Cửa sổ này chỉ là Update-to-Update frame interval.
        samplesMs[sampleCount++] =
            Time.unscaledDeltaTime * 1000f;

        if ((sampleCount & 15) == 0)
        {
            long reserved = Profiler.GetTotalReservedMemoryLong();
            if (reserved > peakUnityReservedBytes)
                peakUnityReservedBytes = reserved;
        }
    }

    private void OnApplicationPause(bool paused)
    {
        // Một frame sau resume có thể chứa quãng ngừng dài,
        // không phù hợp cửa sổ benchmark gameplay steady.
        if (paused && !complete)
            invalidDueToPause = true;
    }

    private void Finish(bool truncated)
    {
        complete = true;
        if (sampleCount == 0)
        {
            Debug.LogWarning("Không có frame hợp lệ để đo.", this);
            return;
        }

        float[] sorted = new float[sampleCount];
        Array.Copy(samplesMs, sorted, sampleCount);
        Array.Sort(sorted);

        var result = new FrameReport
        {
            scenarioId = scenarioId,
            appVersion = Application.version,
            unityVersion = Application.unityVersion,
            platform = Application.platform.ToString(),
            deviceModel = SystemInfo.deviceModel,
            os = SystemInfo.operatingSystem,
            frameCount = sampleCount,
            p50FrameMs = Percentile(sorted, 0.50f),
            p95FrameMs = Percentile(sorted, 0.95f),
            p99FrameMs = Percentile(sorted, 0.99f),
            peakUnityReservedBytes = peakUnityReservedBytes,
            invalidDueToPause = invalidDueToPause,
            truncated = truncated
        };

        string fileName = "frame-window-" +
            DateTime.UtcNow.ToString("yyyyMMddTHHmmssZ") + ".json";
        string path = Path.Combine(
            Application.persistentDataPath, fileName);

        try
        {
            File.WriteAllText(path, JsonUtility.ToJson(result, true));
            Debug.Log($"[PERF] written={path}; " +
                      $"P95={result.p95FrameMs:F2} ms; " +
                      $"frames={sampleCount}", this);
        }
        catch (Exception exception)
        {
            Debug.LogError(
                $"Không thể ghi performance report: {exception.Message}",
                this);
        }
    }

    private static float Percentile(float[] sorted, float fraction)
    {
        int index = Mathf.Clamp(
            Mathf.CeilToInt(fraction * sorted.Length) - 1,
            0, sorted.Length - 1);
        return sorted[index];
    }
}
```

### Giới hạn cần ghi trong kết quả

1. `Time.unscaledDeltaTime` ghi thời gian giữa các `Update`, **không tách CPU/GPU**, không đo riêng render-thread, VSync present latency hay GPU execution. Muốn xác định bottleneck, dùng Unity Profiler/Frame Timing Manager/OS GPU tools phù hợp.
2. `Profiler.GetTotalReservedMemoryLong()` là **Unity reserved memory**, không phải physical memory peak của OS. Bài release gate giới hạn process footprint phải dùng **nguồn số liệu khác** có quy ước rõ.
3. Mỗi frame thu một `float` và sample memory cách quãng, nhằm giảm overhead; bản thân script vẫn có chi phí, nên **đo cả mức overhead của recorder** ở một A/B kiểm soát.
4. Nếu app bị đưa vào nền, `invalidDueToPause` = true và recorder dừng lấy samples: **không dùng báo cáo đó cho PASS**. Một phiên test background/resume là testcase riêng.
5. Khi đạt `MaxFrames` thì báo `truncated=true`; không giả định đã thu đủ 20 phút nếu frame rate cao.
6. `File.WriteAllText` có thể bị hạn chế theo platform, quyền hoặc storage path (đặc biệt WebGL/console). Production nên có cơ chế xuất report riêng theo platform, không log đường dẫn nhạy cảm.
7. Đừng kết luận “P95 16,7 ms” nếu `Application.targetFrameRate` bị cap khác kỳ vọng; phải đọc FPS/VSync/refresh policy.
8. Các mô tả máy/OS trong file không được coi là nguồn duy nhất để phân loại device tier; mã máy thử nghiệm và build hash nên được CI/lab đính kèm từ dữ liệu đã quản lý.

### Từ dữ liệu frame tới release gate

Đầu ra `frame-window*.json` có `p95FrameMs`, nhưng cần kết hợp với **build ID, target/device, test scenario, số lượt hợp lệ, OS memory peak và package size**. Một con số đọc được không đồng nghĩa tự động PASS. Nếu chỉ dùng profiler dành cho Development Build để thu kết quả, ghi rõ **diagnostic measurement** thay vì release-candidate KPI.

## 12. Gate policy: ngưỡng tuyệt đối, ngưỡng hồi quy và tính đầy đủ

Một release gate tốt không chỉ có `p95 < 33.3`. Nó thường gồm **ba loại tiêu chí**:

| Loại | Ví dụ | Lý do |
| --- | --- | --- |
| **Absolute budget** | P95 ≤33,3 ms; peak OS process memory ≤800 MB; base AAB ≤162 MiB | Không vượt khả năng thiết bị/giới hạn phát hành. |
| **Relative regression** | P95 không tăng quá 20% so baseline; AAB không tăng quá 5% | Bắt các thay đổi tăng nhanh dù vẫn trong absolute budget. |
| **Completeness / correctness** | Đủ 3 runs hợp lệ/thiết bị; install/upgrade, Scene/load, input, save, no critical crash | Không thông qua khi thiếu bằng chứng hoặc mất chức năng. |

**Ví dụ policy minh họa**, không phải chuẩn bắt buộc của mọi game:

```text
For each critical supported device tier:
  P95 at sustained window ≤ 33.3 ms
  P95 regression vs approved baseline ≤ +20%
  OS process peak memory ≤ 800 MB

For Android release candidate:
  AAB artifact ≤ 162 MiB
  AAB growth vs approved baseline ≤ +5%

For release readiness:
  ≥ 3 valid runs per scenario/tier
  Critical install/upgrade/data tests PASS
  No unknown build variant or missing provenance
  Missing evidence => UNVERIFIED, not PASS
```

Nếu một tính năng mới làm tăng size hợp lý, nhóm có thể phê duyệt **budget change có chủ sở hữu**, nhưng không được sửa ngưỡng trong CI một cách âm thầm để biến FAIL thành PASS. Với thiết bị/Platform được khai báo hỗ trợ, thay đổi baseline phải đi qua review và lưu được lịch sử.

### Không làm mất tính khách quan bằng “một lần chạy may mắn”

Thiết bị mobile có biến động do nhiệt, lịch CPU, network và background services. Thực hiện nhiều lượt có reset policy, ghi cả raw runs, dùng thống kê của các lượt như **median of P95**, khoảng dao động và worst case theo policy. Nếu một lượt khác biệt lớn, điều tra nguyên nhân thay vì loại nó không có lý do.

**Không chuyển một cảnh 20 phút thành 20 lượt 1 phút rồi tuyên bố đã kiểm tra thermal sustained.** Các lượt ngắn không thay thế lần chơi liên tục.

## 13. Mẫu bộ dữ liệu so sánh mốc R2.4 → R2.5

Để luyện kỹ thuật, giả định game nhắm **30 FPS**, quy định `P95 ≤ 33,3 ms` và **regression P95 ≤+20%**, OS process peak memory **≤800 MB**, kích thước AAB **≤162 MiB** và tăng so baseline **≤5%**. Hai build dùng **cùng graphics API, render scale, Scene route, quality, OS, device IDs và cùng release-like profile**.

| Chỉ số | Baseline R2.4 | Candidate R2.5 | So với gate |
| --- | ---: | ---: | --- |
| Android A, sustained P95 | 27,0 ms | 31,2 ms | Còn 2,1 ms tới 33,3; tăng khoảng 15,56%. |
| Android B, sustained P95 | 31,0 ms | 38,6 ms | Vượt 5,3 ms; tăng khoảng 24,52%. |
| Android A, OS process peak | 710 MB | 735 MB | Candidate còn 65 MB so budget 800. |
| Android B, OS process peak | 760 MB | 845 MB | Candidate vượt 45 MB so budget 800. |
| Android AAB artifact | 152 MiB | 160 MiB | Không vượt 162 MiB; tăng 8 MiB ≈5,26%. |

Ở đây **Android A** đạt hai điều kiện performance của riêng máy A (absolute và +20%) và memory. **Android B** không đạt cả P95 absolute, P95 regression và peak memory. Còn **Android AAB** đạt giới hạn absolute 162 MiB nhưng **không đạt mức tăng +5%**. Nếu các gate là bắt buộc, **R2.5 chưa được phát hành** mặc dù một số chỉ số riêng lẻ đạt.

### Tính toán kiểm tra

```text
Android A P95 growth = (31.2 − 27.0) / 27.0 × 100
                     ≈ 15.56%   (≤20%: PASS)

Android B P95 growth = (38.6 − 31.0) / 31.0 × 100
                     ≈ 24.52%   (>20%: FAIL)

Size growth = (160 − 152) / 152 × 100
            ≈ 5.263%  (>5%: FAIL)

Android B memory overrun = 845 − 800 = 45 MB
```

**Các số trên là dữ liệu minh họa**, không phải benchmark Unity hoặc một thiết bị cụ thể. Đặc biệt số memory dùng **MB theo định nghĩa OS process memory của bài**, không đánh đồng với `MiB` trong AAB size. Cần có đủ số lượt đo và bằng chứng phụ trợ trước khi đưa kết luận tương tự cho dự án thật.

## 14. C# thuần: hàm gate không được coi thiếu dữ liệu là PASS

Một lớp đánh giá đơn giản cho **một thiết bị/variant đã đo đủ** có thể dùng để minh họa logic. Trong sản phẩm, metric schema phải có đơn vị, confidence/run count, provenance và nhiều scenario.

### `ReleaseGateEvaluator.cs`

```csharp
using System;

public enum ReleaseGateStatus
{
    Pass,
    Fail,
    Unverified
}

public sealed class ReleaseGateMetrics
{
    public double BaselineP95Ms;
    public double CandidateP95Ms;
    public double CandidateOsPeakMb;
    public double BaselinePackageMiB;
    public double CandidatePackageMiB;
    public int ValidRunCount;
    public bool CriticalFunctionalTestsPass;
}

public static class ReleaseGateEvaluator
{
    public static ReleaseGateStatus Evaluate(
        ReleaseGateMetrics m)
    {
        if (m == null || m.ValidRunCount < 3)
            return ReleaseGateStatus.Unverified;

        // Chỉ đánh giá được khi baseline/candidate đều hữu hạn,
        // kích thước và thời gian có đơn vị, nguồn đo hợp lệ.
        double[] values =
        {
            m.BaselineP95Ms,
            m.CandidateP95Ms,
            m.CandidateOsPeakMb,
            m.BaselinePackageMiB,
            m.CandidatePackageMiB
        };

        foreach (double value in values)
        {
            if (double.IsNaN(value) ||
                double.IsInfinity(value) || value <= 0d)
                return ReleaseGateStatus.Unverified;
        }

        if (!m.CriticalFunctionalTestsPass)
            return ReleaseGateStatus.Fail;

        double p95GrowthPct = 100d *
            (m.CandidateP95Ms - m.BaselineP95Ms) /
            m.BaselineP95Ms;
        double packageGrowthPct = 100d *
            (m.CandidatePackageMiB - m.BaselinePackageMiB) /
            m.BaselinePackageMiB;

        if (m.CandidateP95Ms > 33.3d ||
            p95GrowthPct > 20d ||
            m.CandidateOsPeakMb > 800d ||
            m.CandidatePackageMiB > 162d ||
            packageGrowthPct > 5d)
            return ReleaseGateStatus.Fail;

        return ReleaseGateStatus.Pass;
    }
}
```

### Ranh giới của ví dụ

- `m.ValidRunCount >=3` chỉ là điều kiện số lượng; code **không tự xác minh** ba runs có cùng scenario, device, build hash, thời lượng hay đủ sustained measurement. Một tầng **data validation** phải kiểm trước.
- `CriticalFunctionalTestsPass=false` được xem là FAIL khi test **đã chạy và fail**. Nếu test chưa chạy, trạng thái phải là **UNVERIFIED**, nhưng cấu trúc đơn giản trên không biểu diễn đầy đủ; production dùng trạng thái enum thay một `bool`.
- Gate đang đánh giá một **gói artifact chung** và một **device measurement**. Đối với nhiều thiết bị, gọi evaluator với từng device/tier (cùng package size) rồi **tổng hợp**, không cho một máy PASS che một máy FAIL.
- Đây chỉ là công thức threshold. CI còn cần lưu **detailed reasons**, baselines, approvals và người chịu trách nhiệm; không nên chỉ xuất một từ `FAIL` không có số liệu.
- Khi thiếu nền tảng hoặc số liệu từ OS, không tự điền `0` hoặc dữ liệu của máy khác để được PASS.

## 15. Tích hợp gate với CI mà không giả vờ có GPU farm

Một pipeline minh họa ở mức **các bước logic**, không phải YAML chạy trực tiếp của một nhà cung cấp:

```yaml
pipeline:
  source_validation:
    - validate_lockfiles_and_unity_version
    - compile_and_run_editmode_tests
    - validate_enabled_scenes_and_asset_references
  build_candidate:
    - build_release_like_player
    - archive_buildreport_manifest_and_artifact
    - verify_hash_target_variant_and_symbols_mapping
  static_package_gates:
    - measure_AAB_APK_or_platform_artifact_bytes
    - compare_with_approved_target_specific_baseline
    - inspect_manifest_and_native_dependencies
  device_benchmarks:
    - run_fixed_scenarios_on_supported_device_tiers
    - collect_raw_frame_intervals_OS_memory_and_app_logs
    - repeat_valid_runs_and_export_attachments
  decision:
    - validate_data_completeness
    - compare_absolute_and_relative_thresholds
    - publish_PASS_FAIL_UNVERIFIED_and_owner
    - request_release_approval_if_all_required_gates_pass
```

**Các thao tác trên không phải lệnh Unity/CI có sẵn.** Chúng mô tả hợp đồng giữa các nhóm; người triển khai phải chọn CI provider, Unity licensing, test runner, Gradle/Xcode/signing và device service thích hợp. Không tạo pipeline giả lập luôn “đạt” khi tool báo lỗi.

### Vì sao PR không nên bắt mọi developer đợi benchmark 20 phút?

PR checks cần phản hồi đủ nhanh để nhóm không né CI. Có thể dùng **smoke performance thresholds** hoặc sanity checks ở pull request, còn benchmark 20 phút chạy nightly hoặc theo mốc release candidate. Tuy vậy, với một thay đổi rủi ro cao (thay render pipeline, scene streaming hoặc native SDK), nhóm có thể yêu cầu device gate trước merge theo chính sách.

**Không dùng một giá trị của CI runner để thay cho kết quả device test còn thiếu** nhằm hoàn tất job sớm. Một job cần phần cứng mà chưa chạy phải là `UNVERIFIED` hoặc pending review.

## 16. Phân tích regression theo thay đổi của nhóm

Khi một release gate FAIL, câu hỏi tiếp theo là **thành phần nào làm số liệu thay đổi**, không phải “ai có commit cuối”:

| Regression | Giả thuyết ưu tiên | Phép thử tách nguyên nhân |
| --- | --- | --- |
| AAB tăng 8 MiB | Texture/audio/native SDK/shader variants hoặc included Scene tăng | So BuildReport, dependencies, file sizes, assets mới và package content. |
| P95 tăng khi combat | AI Update loops, animation/physics, GPU VFX, overdraw | Profiler Timeline + GPU measurements trên cùng device. |
| Chỉ B tăng sau 20 phút | Thermal **hoặc** memory pressure/workload leak/asset streaming | Thu thermal state nếu OS cung cấp, GPU/CPU clocks, memory trend, log scene/asset. |
| Peak memory tăng qua mỗi lần Scene load | Asset không được release, Addressables handle còn giữ, static cache | So snapshots sau cùng chu kỳ, asset lifecycle và OS memory. |
| P95 giảm nhưng image chất lượng giảm | Quality/render scale/asset stripping bị thay | So manifest/profile, screenshot target và render settings. |
| Gói giảm nhưng download lớn hơn | Remote assets chuyển từ base sang first-run download | Báo cáo end-to-end content delivery, CDN cache và mạng. |
| Build Windows tăng size nhưng Android không đổi | Scripting backend/native libs/desktop data folder | So đúng target, architecture, distribution folder. |

### Triển khai bisection có kiểm soát

1. Chốt **mốc baseline và candidate** có build IDs/manifest/hash đáng tin.
2. Thu dữ kiện cho cùng device/scenario; nếu chưa tái hiện ổn định, không bisection bằng noise.
3. Xem **thay đổi asset, package, graphics, code, quality** theo khoảng revision — không chỉ diff C#.
4. Khi cần, tạo intermediate builds giữa baseline/candidate, dùng **cùng profile/device test**.
5. Xác nhận root cause bằng thay đổi một biến và benchmark lặp.
6. Đưa regression fix vào PR có evidence + link test, cập nhật release candidate.

**Đừng tối ưu mù theo một mẫu profiler:** một hàm C# tốn 2 ms có thể không phải bottleneck nếu GPU có 40 ms/present. Một thay đổi giảm CPU nhưng tăng GPU memory quá mức cũng không nên được công bố là “tối ưu thành công” toàn diện.

## 17. Quyền sở hữu, phê duyệt ngoại lệ và cách ghi nhận minh bạch

Một gate có ích khi có **người chịu trách nhiệm và cơ chế khép vòng**:

| Vai trò | Trách nhiệm |
| --- | --- |
| **Gameplay engineer** | Tái hiện regression CPU/physics/AI/network và sửa code. |
| **Technical artist / rendering engineer** | Kiểm shader/texture/VFX/overdraw/asset import và image quality. |
| **Audio/content designer** | Giải thích growth do AudioClip, localization/asset packs; tránh xóa content thiết yếu. |
| **Build/CI engineer** | Giữ profile, toolchain, scripts, artifacts, hashes, signing separation và machine access ổn định. |
| **QA/device lab** | Chạy cùng scenario, kiểm P95/memory/install/upgrade và thiết bị thực. |
| **Release owner** | Đánh giá toàn bộ PASS/FAIL/UNVERIFIED, phê duyệt hoặc chặn rollout theo policy. |

### Ngoại lệ có kiểm soát

Đôi khi candidate vượt size 0,5 MiB nhưng có tính năng bắt buộc. Một **waiver** hợp lệ cần ghi:

- Gate nào không đạt, **giá trị đo**, baseline và nguyên nhân đã xác định.
- Mốc, platform, device tier và phạm vi chịu ảnh hưởng.
- Người phê duyệt/owner và lý do chấp nhận rủi ro.
- Thời hạn hiệu lực và issue để xử lý hoặc cập nhật budget.
- Có ảnh hưởng đến compatibility, save progress, bảo mật, crash hay không — các lỗi nghiêm trọng này không tự được thông qua chỉ bằng tăng size budget.

Không âm thầm xóa bài benchmark B khỏi danh sách hỗ trợ hoặc sửa baseline thành candidate chỉ vì nó đang FAIL. Nếu thay phạm vi thiết bị hỗ trợ, đó là **quyết định sản phẩm** có review riêng.

## 18. Các lỗi CI/build cần phân biệt với lỗi game runtime

| Hiện tượng | Loại lỗi | Hướng xử lý |
| --- | --- | --- |
| Unity Editor license/login không sẵn | CI infrastructure | Khôi phục quyền chạy/secret qua hệ quản lý an toàn; **không** đánh FAIL hiệu năng. |
| BuildPipeline trả failed | Build/config/compiler | Xem BuildReport, Editor log, plugin/asset errors; không xuất artifact giả. |
| Không tìm thấy APK/AAB | Artifact/config | Kiểm output path, Build Target, profile và thư mục/extension phù hợp. |
| SHA-256 artifact ở lab khác CI | Artifact integrity | Dừng test trên gói không khớp, xác định gói đã cài. |
| Device farm mất kết nối | Test infrastructure | Mark **UNVERIFIED**, retry có giới hạn, không lấy số cũ. |
| Scene không tải trên Player | Runtime/content correctness | FAIL chức năng, xem Addressables/catlog, stripping và assets. |
| P95 vượt ngân sách | Performance regression hoặc môi trường đo bất thường | Rerun có kiểm soát + profiler evidence, không tự sửa threshold. |
| iOS build missing signing | Packaging/distribution | Sửa config/entitlements và dùng secrets vault; không commit key. |
| WebGL tải sai compressed content | Deployment/HTTP | Kiểm headers, encoding/MIME/cache version, không quy ngay shader. |

**Đừng ghi `success` chỉ vì lệnh build kết thúc exit code 0 mà artifact không tồn tại**, cũng đừng đánh `performance FAIL` khi benchmark runner chưa hề khởi động app.

## 19. Từ pull request tới release notes có bằng chứng

Một PR liên quan tối ưu hiệu năng hoặc asset budget nên có một bảng ngắn:

```text
PR / Issue:
Source revision:
Baseline build -> Candidate build:
Platforms / device tiers:
Scenario IDs:
Measurement mode: Dev-Profiler | Release-like | Production telemetry
Target FPS + VSync/quality/render scale:
P50/P95/P99 before / after + valid sample counts:
OS memory peak before / after (source + unit):
Artifact bytes + compressed/download/install size where available:
Functional regressions (Scene/save/input/audio):
Raw trace/report/artifact links and SHA-256:
Decision: PASS | FAIL | UNVERIFIED | WAIVED
Owner / reviewer / expiry:
```

Ở cấp release notes, nên mô tả điều đã xác minh, ví dụ “giảm P95 khoảng 3 ms trên thiết bị tier B trong scene combat cố định” nếu thật sự có đủ bằng chứng. Không biến kết quả một máy thành lời hứa cho mọi thiết bị, cũng không gọi giảm package bytes là giảm RAM.

### Baseline và artifact retention

- Giữ build manifest, artifact/hash, report thô và symbols cần thiết theo **retention policy**.
- Nếu cần tái hiện một issue 2 tháng sau, phải tìm được chính xác **build từng thử**, không chỉ Git tag.
- Tôn trọng quyền truy cập: signing keys, certificate private material, CI tokens, test account secrets và người dùng thật không nằm trong báo cáo công khai.
- Mọi môi trường third-party/device farm phải tuân thủ chính sách dữ liệu và chi phí.

## 20. Ma trận QA cho việc đo qua các mốc

| ID | Bài thử | Tiêu chí PASS |
| --- | --- | --- |
| C01 | PR build và EditMode tests | Không lỗi compile/test blocking, không dùng scene test ngoài ý muốn. |
| C02 | Build cùng source/profile hai lần ở CI | Đều thành công; khác bytes do nondeterminism nếu có được ghi, không tự giả định giống hash. |
| C03 | BuildReport và output file | `summary.result` thành công, artifact tồn tại và không rỗng, hash lưu đúng. |
| C04 | Target/build variant metadata | Unity/package/scene list/backend/graphics API/build flags được xác minh. |
| C05 | Android AAB size vs baseline | Raw bytes → MiB đúng, không vượt ngưỡng absolute/relative của policy. |
| C06 | Android install vs AAB | Download/installed footprint được đo riêng, không dùng AAB length thay thế. |
| C07 | Desktop distribution folder | Đo toàn bộ data/native libraries, không chỉ executable. |
| C08 | WebGL compressed transfer | Content-Encoding/Type/cache/version và transfer bytes đúng trên browser. |
| C09 | PERF combat Release-like | P95/P99 và frames-over-budget đúng cửa sổ, cùng quality/device. |
| C10 | Cold/Warm Scene load | Có kết quả riêng, không trộn cached và uncached. |
| C11 | Sustained 20 phút mobile | Thu P95 đầu/cuối, sample count và nhiệt nếu thiết bị báo. |
| C12 | OS peak memory | Đúng memory metric/source/đơn vị, không nhầm Unity reserved. |
| C13 | Profiler Dev vs Release-like | Ghi tool overhead/flags, dùng Release-like cho release KPI. |
| C14 | Thay FPS cap/VSync cố ý | Gate dùng profile mới có review; không so mù với baseline cũ. |
| C15 | Memory growth sau load/unload lặp | Không leak ngoài budget, OS memory/Unity snapshots có đối chiếu. |
| C16 | AAB thay SDK/texture | Có diff asset/package và kiểm render/permissions/native ABI. |
| C17 | Một run fail do device farm offline | Kết quả UNVERIFIED, không coi PASS hay FAIL hiệu năng. |
| C18 | P95 vượt budget trong một tier critical | Release blocked hoặc có quyết định exception hợp lệ; không bỏ tier. |
| C19 | Build size absolute PASS nhưng growth FAIL | Gate tổng thể FAIL theo cả hai rule; hiện rõ hai kết quả. |
| C20 | Baseline có vấn đề trước đó | Baseline selection được review; không tự động lấy build mới nhất. |
| C21 | Candidate thay Addressables remote content | Ghi cả package và first-run download/disk cache. |
| C22 | Regression sau 3 vòng Scene reload | Không memory leak, stale callbacks hoặc resource giữ ngoài dự kiến. |
| C23 | Device mới/OS update | Có baseline mới theo protocol, không so bừa với thiết bị khác. |
| C24 | Installation/upgrade smoke | Save data, input, audio, launch và scene đúng trên gói phát hành. |
| C25 | Release gate waiver | Có owner, phạm vi, lý do, hạn xử lý; không sửa ngưỡng âm thầm. |
| C26 | Final signed artifact | Hash/build ID/variant khớp artifact QA, không phát nhầm Development. |

**Mỗi test record:** build IDs, source revision, device code, OS, Unity version, target/profile, scenario và route, measurement time/window, sample count, raw artifact links, expected vs actual, PASS/FAIL/UNVERIFIED, reviewer/owner. Nếu target không có số liệu, ghi lý do và ảnh hưởng tới quyết định phát hành.

## 21. Bài tập: quyết định có chấp nhận R2.5 không?

### Dữ kiện

Một game Unity theo mục tiêu **30 FPS** có release candidate **R2.5** và baseline được duyệt **R2.4**, chạy cùng Scene, đường camera, số NPC/VFX, quality, graphics API và build variant. Chính sách:

- **P95 sustained ≤33,3 ms** trên mọi tier bắt buộc.
- **P95 regression ≤20%** so với đúng baseline của từng thiết bị.
- **OS process peak memory ≤800 MB** trên từng máy.
- **Android AAB ≤162 MiB** và **tăng size ≤5%**.
- **Ít nhất ba lượt đo hợp lệ** cho mỗi scenario/device, đủ install/upgrade/smoke và source metadata; thiếu chứng cứ thì UNVERIFIED.

Kết quả mẫu (tất cả **giả lập**, riêng hai con số memory là **OS process peak** và size dùng **MiB**):

| Chỉ số | R2.4 | R2.5 |
| --- | ---: | ---: |
| Android A sustained P95 | 27,0 ms | 31,2 ms |
| Android B sustained P95 | 31,0 ms | 38,6 ms |
| Android A peak memory | 710 MB | 735 MB |
| Android B peak memory | 760 MB | 845 MB |
| AAB artifact size | 152 MiB | 160 MiB |

Giả định A đã có **ba lượt đo hợp lệ**, còn trên B hiện chỉ có **hai** lượt hợp lệ vì một lượt bị mất kết nối thiết bị. Smoke gameplay trên A đã PASS; kiểm tra nâng cấp trên B **chưa được chạy**. Đây là tình huống có cả **số liệu cho thấy nguy cơ FAIL** và **bằng chứng chưa đủ**; đừng tự bổ sung số đo B còn thiếu.

### Yêu cầu

1. Tính ngân sách frame time của 30 FPS và so A/B với ngưỡng P95 33,3 ms; nêu phần dư/vượt theo millisecond.
2. Tính phần trăm thay đổi P95 A và B từ R2.4 sang R2.5; xác định máy nào vi phạm `+20%`.
3. Tính phần dư/vượt memory từng máy so ngân sách 800 MB.
4. Tính mức tăng AAB theo MiB và %, xác định tại sao ngưỡng tuyệt đối 162 MiB có thể PASS nhưng tăng trưởng 5% FAIL.
5. Vì B thiếu lượt thứ ba và upgrade test, bạn báo trạng thái **đo đã có**, **test completeness** và **release readiness** như thế nào? Không chuyển thiếu chứng cứ thành PASS.
6. Liệt kê ít nhất bốn khả năng khiến AAB tăng 8 MiB, cách đối chiếu BuildReport với artifact thực và cách không bỏ sót Addressables remote download.
7. Giả sử trên một máy chỉ có Developer Profiler build, nêu dữ liệu nào được dùng để điều tra và phép đo nào còn cần làm trên Release-like.
8. Thiết kế workflow PR → artifact hash → device lab → gate → release approval, kèm quy tắc giữ baseline và owner khi FAIL.
9. Viết sáu ca QA gồm cold/warm, sustained 20 phút, package size, OS memory, Scene-load regression và install/upgrade.
10. Nếu tình huống khác có P95 cải thiện nhưng gói giảm nhờ chuyển asset sang download đầu tiên, hãy giải thích vì sao vẫn cần **end-to-end user download budget**.

### Tự đối chiếu sau khi giải

- **30 FPS** có budget xấp xỉ `1000/30 ≈33,33 ms`, policy dùng **33,3 ms**.
- **Android A:** P95 `31,2` còn **2,1 ms**; tăng `(31,2−27,0)/27,0≈15,56%`, đạt hai gate P95. Memory `735` còn **65 MB**.
- **Android B:** P95 `38,6` **vượt 5,3 ms**; tăng `(38,6−31,0)/31,0≈24,52%`, vi phạm cả absolute và relative P95. Memory `845` **vượt 45 MB**.
- **AAB:** `160−152 = 8 MiB`, tăng `8/152×100≈5,26%`. Absolute size `160 ≤162 MiB` PASS nhưng **growth >5%** FAIL.
- **Completeness:** B chỉ có hai runs và chưa có upgrade test, nên **UNVERIFIED** cho độ tin cậy và chức năng cần thử. Kết quả mẫu đã đo cho thấy **dấu hiệu FAIL mạnh**, nhưng không được bịa lượt thứ ba hoặc ghi đã kiểm chứng upgrade. **Release readiness = chưa đạt**, không chỉ vì một gate mà vì nhiều rủi ro.
- **Việc tiếp theo:** chặn phát hành R2.5, thu lại đủ ba lượt B trên cùng cấu hình, lấy memory/time traces, phân tích AAB content growth, chạy đầy đủ install/upgrade trước khi đánh giá lại. A PASS riêng lẻ không cứu toàn bộ candidate.

## 22. Những hiểu nhầm cần tránh

| Hiểu nhầm | Sửa cách hiểu |
| --- | --- |
| “CI xanh là hiệu năng trên thiết bị tốt.” | Build thành công không chứng minh P95/GPU/memory trên hardware thật. |
| “FPS trung bình đủ để kiểm tra chất lượng.” | Cần frame intervals, P95/P99, over-budget frames và sustained. |
| “P95 trong Editor có thể so trực tiếp với Player Release.” | Runtime, instrumentation và rendering path khác. |
| “AAB file length là số MB người dùng tải.” | Store split/thinning/compression/delta làm transfer size khác. |
| “Một bản 160 MiB nghĩa là dùng 160 MiB RAM.” | Disk artifact và memory runtime là hai đại lượng khác. |
| “Dùng Unity reserved memory làm OS process peak.” | Phải thống nhất nguồn memory; reserved không phải process footprint. |
| “Baseline là commit mới nhất.” | Baseline phải được duyệt, cố định và gắn device/scenario/profile. |
| “Một lần chạy nhanh nhất là đủ PASS.” | Cần repeatability, sample counts, validity rules và thermal control. |
| “Một device FAIL thì loại device khỏi matrix.” | Phạm vi hỗ trợ là quyết định sản phẩm, không sửa ngầm gate. |
| “P95 tăng sau 20 phút chắc chắn do nóng.” | Có thể còn workload, memory, streaming, OS scheduling; cần bằng chứng. |
| “Gói giảm nhờ chuyển asset sang remote là đã giảm data usage.” | Phải đo download/caching sau cài và update path. |
| “BuildReport.totalSize là bytes AAB ngoài đĩa.” | Kiểm `FileInfo.Length` của artifact thật và report definitions. |
| “Device lab không chạy nên tự ghi PASS.” | Thiếu chứng cứ = UNVERIFIED; release policy quyết định tiếp. |
| “Thay threshold ngay trong PR là sửa regression.” | Cần review, waiver có owner và mức rủi ro cụ thể. |
| “Build hash khớp là đủ chứng minh có ký và an toàn.” | Hash xác định bytes; signing/provenance/access control cần kiểm riêng. |

## 23. Checklist bàn giao theo từng mốc phát hành

| Kiểm tra | Điều kiện hoàn thành |
| --- | --- |
| Mốc baseline/candidate có được khóa không? | Có build ID, revision, artifact hash và baseline approval. |
| Platform/device/OS/quality có so được không? | Cùng key so sánh hoặc ghi khác biệt không thể đối chiếu. |
| Có test scenario ổn định không? | Có Scene, đường đi, seed/workload, warm-up, windows và reset state. |
| Frame time có phản ánh Player thật không? | Release-like trên thiết bị, P50/P95/P99/frames over budget. |
| Nhiệt/độ ổn định dài hạn đã được xử lý không? | Sustained window, thermal state khi có; không tự suy nguyên nhân. |
| Memory có đúng nguồn và đơn vị không? | OS process peak tách Unity reserved/GC/GPU estimates. |
| Package size có đúng scope không? | Raw artifact bytes, download/install và remote assets khi liên quan. |
| CI có lưu BuildReport và manifest không? | Có target, profile, Unity, source, hash và QA links. |
| Test/failures có phân biệt infrastructure không? | Không lấy CI offline làm performance PASS hoặc FAIL. |
| Có đủ runs/thiết bị không? | Missing case = UNVERIFIED, có owner và kế hoạch lấy số liệu. |
| Các gate có cả absolute/relative/correctness không? | Không dùng một chỉ số PASS để bỏ qua regression khác. |
| Các thay đổi size/performance được giải thích không? | Có root cause, ảnh hưởng asset/SDK/config và bằng chứng. |
| Release approval có minh bạch không? | Ghi PASS/FAIL/UNVERIFIED, waivers, reviewer và expiry. |
| Final artifact trùng bản QA không? | Hash/variant/signing/target khớp, không phát nhầm Development. |

**Ghi nhớ:** CI giúp team Unity tạo build và so sánh các mốc phát hành một cách **lặp lại được**, nhưng một dòng “BUILD SUCCESSFUL” không thay thế phép đo trên thiết bị. Hãy giữ **baseline có chủ đích**, đo **frame time và bộ nhớ với nguồn thống nhất**, phân biệt **artifact size, download size, installed footprint và runtime RAM**, rồi áp cả **ngưỡng tuyệt đối, ngưỡng hồi quy và kiểm tra đầy đủ**. Khi R2.5 có một máy vượt P95/memory và AAB tăng hơn budget, quyết định đúng là **chặn mở rộng, điều tra và đo lại**, không sửa baseline hoặc coi thiếu dữ kiện là PASS. Quy trình có build hash, reports, device evidence và chủ sở hữu rõ ràng mới giúp nhóm phát hành Unity vừa nhanh vừa đáng tin.
