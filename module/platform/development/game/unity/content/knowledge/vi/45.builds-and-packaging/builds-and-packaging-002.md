# Phân biệt development build, release build và các lựa chọn chẩn đoán

## 1. Một game chạy tốt trong Editor nhưng giật trên bản phát hành

Nhóm phát triển game Unity chuẩn bị phát hành một màn chiến đấu có 40 NPC, nhiều Particle System, UI, âm thanh 3D và AssetBundle tải theo Scene. Trong Editor, nhóm thấy 55 FPS. Khi chạy **Development Build** có Profiler, bản Android đo được 30–35 FPS; bản **Release** lại có 50 FPS nhưng một hiệu ứng shader không xuất hiện. Người thử nghiệm đề nghị “bật hết lựa chọn debug vào bản phát hành để tiện tìm lỗi”.

Đề nghị đó đánh đồng ba nhu cầu khác nhau:

1. **Phát hiện và tái hiện lỗi:** cần log, debugger, Profiler, thông tin về build.
2. **Đo hiệu năng đại diện:** cần phép đo ít bị dụng cụ chẩn đoán làm chậm, trên phần cứng thật.
3. **Phân phối cho người chơi:** cần cấu hình đóng gói, bảo mật, kích thước, ổn định và khả năng thu thập crash theo chính sách dự án.

Trong chương **Build và đóng gói** của module `GAME_UNITY`, ta học cách chọn đúng cấu hình để biên dịch/phát hành game Unity sử dụng Scene, GameObject/Prefab, C# và `MonoBehaviour`, hình ảnh, vật lý, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. **Development** và **Release** không nên là hai tên file tùy tiện; chúng là **hai mục đích build với ranh giới rõ ràng về chẩn đoán và chất lượng**.

### Kết quả học tập

Sau bài, bạn có thể:

1. Phân biệt **Editor Play Mode**, **Development Build**, **Release-like Build** và **Release phân phối thực tế**.
2. Giải thích các lựa chọn **Autoconnect Profiler, Deep Profiling, Script Debugging, Wait for Managed Debugger** và thời điểm sử dụng.
3. Hiểu ảnh hưởng của scripting backend, managed stripping, symbol files, shader stripping, build target và Graphics API đến việc so sánh hai bản.
4. Tạo một quy trình build có **profile rõ ràng, log metadata, kết quả BuildReport** và tránh xuất nhầm development artifacts cho người chơi.
5. Đo CPU/GPU frame time, GC, memory và lỗi trên thiết bị đích mà không lấy Editor/Deep Profiling làm benchmark phát hành.
6. Xây ma trận thử nghiệm để chứng minh **Release đúng chức năng**, **Development đủ công cụ chẩn đoán** và cả hai có thể truy vết về cùng revision nguồn.

**Lưu ý theo phiên bản:** Unity 6 có quy trình **Build Profiles**; các phiên bản trước thường dùng cửa sổ **Build Settings**. Tên, vị trí checkbox và hỗ trợ của từng lựa chọn còn tùy build target, Unity Editor, scripting backend và package. Ví dụ Editor C# bên dưới dùng các API `UnityEditor`/`BuildPipeline` phổ biến; đối chiếu API tương ứng với phiên bản dự án đang khóa trước khi dùng trên CI.

## 2. Bốn môi trường chạy không thể coi là tương đương

| Môi trường | Mục đích chính | Điểm mạnh | Không thể kết luận |
| --- | --- | --- | --- |
| **Editor Play Mode** | Lặp thiết kế Scene/Prefab/C# nhanh, quan sát và sửa lỗi | Inspector, Console, Profiler, Frame Debugger và Domain Reload/Enter Play Mode | FPS, bộ nhớ, shader và input của Editor **không đại diện hoàn toàn** Player build. |
| **Development Build** | Điều tra lỗi xảy ra trong Player thật, gắn Profiler/debugger | Hỗ trợ chẩn đoán, development scripting define, kết nối công cụ theo cấu hình | Không mặc nhiên có frame time giống Release. |
| **Release-like Build** | Đo hiệu năng và hồi quy gần bản phát hành | Giữ backend, stripping, graphics, content như Release; hạn chế overhead chẩn đoán | Chưa chắc đáp ứng đóng gói/ký số, store, entitlement và chính sách phát hành. |
| **Release/Production Build** | Phân phối đến người chơi | Đóng gói, ký số, versioning, phát hành, crash reporting có kiểm soát | Không đồng nghĩa “không có lỗi” hoặc “không thể thu log/crash”. |

**Release-like** là **tên quy trình do nhóm đặt**, không phải một checkbox Unity cố định. Đó thường là Player không bật Development Build, chạy ở cấu hình gần hoặc giống bản phân phối; có thể cài cho nhóm QA nội bộ theo cơ chế của platform. **Release/Production** bổ sung các khâu phân phối thực tế như ký, kênh store, privacy và rollout.

**Development Build không phải “bản Debug của C#” theo nghĩa chung.** Unity có nhiều lớp cấu hình độc lập: Development Build, Script Debugging, managed debugging symbols, IL2CPP/Mono, C# compiler, engine profiling, native symbols và Player Settings. Không nên suy ra hành vi chỉ từ tên thư mục `Debug`.

## 3. Tư duy theo hai trục: bản phát hành và mức chẩn đoán

```mermaid
flowchart TD
    Source[Source revision + packages + Scene list] --> Select[Chọn Build Target / Profile]
    Select --> Runtime[Backend, Graphics API, stripping, content]
    Runtime --> Mode{Mục đích}
    Mode -->|Điều tra lỗi| Dev[Development Build]
    Mode -->|Xác nhận sản phẩm| Release[Release-like / Release]
    Dev --> Tools[Profiler / Script Debugging / Deep Profiling khi cần]
    Release --> Safe[Crash symbols, logs chọn lọc, telemetry an toàn]
    Tools --> QA[Player QA: bug reproduction và bottleneck]
    Safe --> QA2[Release QA: correctness, memory, FPS, packaging]
    QA --> Evidence[Build ID + kết quả thử nghiệm]
    QA2 --> Evidence
```

| Biến cấu hình | Đang quyết định điều gì? | Có phải chỉ bật ở Development? |
| --- | --- | --- |
| **Development Build** | Player có hỗ trợ/chế độ phát triển theo Unity | Thường là trục gốc của các lựa chọn diagnostic bổ sung. |
| **Autoconnect Profiler** | Player tự tìm/kết nối Unity Profiler khi chạy | Thường dùng cho Development Build; phụ thuộc target và cấu hình. |
| **Deep Profiling Support** | Thu thập chi tiết sâu hơn ở managed call path | Chủ yếu điều tra Development; overhead đáng kể. |
| **Script Debugging** | Hỗ trợ gắn managed debugger để breakpoint/inspect | Chủ yếu debug; có ràng buộc backend/target/version. |
| **Wait for Managed Debugger** | Player đợi debugger gắn trước khi chạy code khởi đầu theo cơ chế hỗ trợ | Chỉ dùng khi tái hiện lỗi khởi tạo; không dùng cho phân phối. |
| **Scripting Backend** | Mono hoặc IL2CPP theo hỗ trợ platform | Không đồng nhất với Development/Release; phải test backend phát hành. |
| **Managed Stripping / IL2CPP stripping** | Loại bỏ code không được xác định là cần dùng | Có thể ảnh hưởng cả hai; nên xác nhận trên cấu hình Release thực. |
| **Debug/crash symbols** | Ánh xạ stack trace native/managed tới tên phương thức/dòng khi khả dụng | Release vẫn nên có **symbol archive riêng** để phân tích crash. |
| **Quality/Graphics API/Scene list** | Nội dung render và nội dung được đóng gói | Không gắn mặc định với Development; dùng đúng target matrix. |

**Không “bật tất cả cho chắc”**: lựa chọn chẩn đoán có overhead, có thể mở thêm bề mặt kết nối debugger/profiler, tăng kích thước build và thay đổi nhịp chạy. Chọn một công cụ cho **một giả thuyết điều tra**, ghi lại cấu hình rồi tắt khi không còn cần.

## 4. Development Build: chức năng và giới hạn

Trong Build Settings/Build Profiles tương ứng, **Development Build** là lựa chọn dành cho vòng điều tra trên Player. Bản build vẫn chạy gameplay, graphics và nền tảng thực, nhưng cho phép một số hỗ trợ chẩn đoán và có define `DEVELOPMENT_BUILD` để lập trình viên giữ đường debug tách khỏi bản phân phối.

### Khi dùng Development Build

- Lỗi chỉ xuất hiện trên Android/iOS/PC Player, không tái hiện trong Editor.
- Cần gắn Profiler để xem **CPU Timeline**, Rendering, Physics, Audio, Memory và GC.
- Cần log vòng đời Scene, kết nối mạng, Addressables/asset loading hay Player callbacks.
- Muốn breakpoint vào đoạn C# đang chạy trên thiết bị thật, với backend/target hỗ trợ.
- Muốn chạy kiểm thử có marker và diagnostic HUD, sau đó đối chiếu với Release-like.

### Điều Development Build không tự giải quyết

- Không làm **NetworkTransform**, shader variant, Addressables catalog hay asset import **đúng tự động**.
- Không cho biết server/backend đã commit giao dịch đúng nếu chỉ log client callback.
- Không đảm bảo GPU performance giống Release: instrumentation, logging, profiler transport và debugger có thể thay đổi timing.
- Không thay thế crash reporting/symbolication của bản phân phối thực.
- Không bảo đảm công cụ kết nối được khi thiết bị bị chặn bởi firewall, policy mạng, sandbox hoặc platform SDK.

### Cạm bẫy conditional code

Một đoạn `#if DEVELOPMENT_BUILD` có thể thêm xử lý tốn CPU, mở console hoặc bỏ qua một nhánh nhạy cảm. Như vậy Development và Release **khác logic**. Nên giới hạn khác biệt ở **diagnostic-only**; không dùng macro để thay luật gameplay hay bypass kiểm tra quyền quan trọng.

## 5. Release Build: không có nghĩa bỏ mọi khả năng chẩn đoán

Release cần chạy các đường code, content và backend giống bản phát cho người chơi. Mục tiêu không chỉ tăng FPS mà còn **đảm bảo đúng chức năng và có thể truy vết lỗi ngoài thực tế**.

### Điều nên giữ ở bản Release

| Khả năng | Cách tiếp cận phù hợp |
| --- | --- |
| **Version/build ID** | Cho QA/support biết commit hoặc build number theo chính sách, không lộ secret. |
| **Crash reporting** | Dùng cơ chế của platform/dịch vụ được phê duyệt, tuân thủ quyền riêng tư; symbolicate offline. |
| **Critical error logging** | Ghi thông tin tối thiểu, redacted, có giới hạn tần suất và retention. |
| **Performance telemetry** | Thu thập số liệu tổng hợp khi được phép, tránh log mỗi frame hoặc lưu PII không cần. |
| **Feature flags an toàn** | Server/config kiểm soát có phân quyền, không cho client tự vô hiệu hóa chống gian lận. |
| **Fallback khi thiếu capability** | Khi thiếu texture format, compute, permission, network hoặc memory, dùng đường dự phòng hợp lệ. |

### Điều không nên mang nguyên sang Release

- Deep Profiling và luồng Profiler tự động kết nối.
- Debug console cho phép thao tác admin, spawn tiền/vật phẩm hoặc mở cheat commands.
- Managed debugger listener chờ kết nối.
- Ghi log mọi input, token, giao dịch, nhận dạng người dùng hay raw server response.
- Test credentials, API keys, private signing credentials trong file cấu hình Player.

**Lưu ý quan trọng:** một bản không chọn Development Build **vẫn có thể ghi log hoặc sinh crash report** tùy cách code, Player Settings, nền tảng và SDK. Vì vậy kiểm tra bằng **artifact và runtime thực**, không tuyên bố release “không bao giờ có debug log”.

## 6. Autoconnect Profiler: kết nối để đo, không phải một phép tăng tốc

**Autoconnect Profiler** giúp Player tự kết nối đến phiên Unity Profiler được hỗ trợ khi chạy. Có thể hữu ích khi đang debug Player trên cùng máy hoặc thiết bị được kết nối qua mạng/USB, nhưng vẫn phải biết:

1. Kết nối tự động có thể **thất bại** do mạng, firewall, địa chỉ, cổng, device permissions hoặc cơ chế Editor/Profiler target.
2. Một phiên **Editor** và một phiên **Player** có các tiến trình/counters khác nhau. Chọn đúng Player trong Profiler target dropdown.
3. Profiler transport và thu thập samples có overhead. Deep mode càng có thể thay frame time.
4. **Autoconnect không bắt buộc**: tùy API/platform, Player development có thể được tìm/gắn thủ công nếu hỗ trợ; test đúng connection workflow của Unity version đang dùng.
5. Để xác nhận performance Release, nên chạy **build gần phát hành không bật profiler connection**, sau đó đối chiếu số liệu ít xâm lấn.

### Công cụ chẩn đoán nào trả lời câu hỏi nào?

| Câu hỏi | Công cụ thường phù hợp | Cảnh báo diễn giải |
| --- | --- | --- |
| Main thread nào tốn nhiều thời gian? | CPU Profiler Timeline trên Player | Samples có overhead; không suy trực tiếp FPS Release. |
| Job System có chặn main thread? | CPU Timeline / job markers | Phân biệt `JobHandle.Complete` stall với job execution. |
| Nhiều draw calls hoặc overdraw? | Rendering Profiler, Frame Debugger/GPU capture | Frame Debugger step-by-step **không phải benchmark FPS**. |
| Có leak Native/Managed/Graphics? | Memory Profiler snapshot + OS memory | Snapshot có overhead/peak memory; reserved khác allocated. |
| Chậm do GPU? | GPU Profiler/công cụ graphics target phù hợp | Không phải graphics API/device nào cũng cung cấp đầy đủ GPU timings. |
| Lỗi C# logic chỉ xảy ra trên máy thật? | Script Debugging + logs có kiểm soát | Breakpoint làm thay đổi timing và có thể che lấp race condition. |
| Crash native/IL2CPP ở Release? | Platform crash report + matching symbols | Cần **đúng binary build ID**, không dùng symbols của phiên bản gần giống. |

## 7. Deep Profiling: đào sâu từng lời gọi nhưng làm méo phép đo

**Deep Profiling Support** giúp thu thập thông tin chi tiết về managed call paths hơn profiling thông thường, thích hợp khi CPU Timeline chỉ cho thấy một khối script lớn và bạn cần biết các method bên trong.

### Sử dụng đúng

1. Dùng **Development Build bình thường** trước, đo CPU Timeline/GC để biết nhóm nào đáng nghi.
2. Thu hẹp một Scenario: ví dụ mở Inventory 100 item gây hitch, nghi do `LayoutRebuilder` hoặc code update danh sách.
3. Tạo **một build Deep Profiling riêng** theo support của Unity target/version.
4. Tái hiện ở Scene ngắn, thu call hierarchy/hierarchy samples; tìm code path lặp bất thường.
5. Sửa hotspot; **đo lại trên Development thường và Release-like**.

**Không lấy FPS của Deep Profiling làm KPI phát hành.** Việc instrument nhiều method làm tăng CPU overhead, call count và memory pressure. Một hàm tốn 1 ms trong bản thường có thể trông chậm đáng kể trong Deep; hãy ưu tiên tìm **nguyên nhân và tần suất gọi**, không lấy trị tuyệt đối làm ngân sách Release.

### Ví dụ điều tra

Nếu một inventory UI gọi `UpdateItemVisual` cho 500 item mỗi `Update`, deep profiling có thể giúp nhìn ra 500 lần rebuild logic. Sau khi đổi sang event-driven updates và virtualization, **đo lại không deep** mới cho biết gain thật.

## 8. Script Debugging, symbols và Wait for Managed Debugger

**Script Debugging** là cơ chế cho phép kết nối debugger managed với Player trên những build targets/scripting backends được hỗ trợ. Nó thích hợp khi cần đặt breakpoint C#, xem call stack và kiểm tra biến của một lỗi khó tái hiện qua log.

### Quy trình an toàn

1. Bật Development Build, thêm Script Debugging nếu target/version hỗ trợ.
2. Nếu lỗi chỉ xuất hiện trong startup, xem lựa chọn **Wait for Managed Debugger** (hoặc tên tương đương) để debugger có thể attach trước khi game chạy tiếp.
3. Chạy Player trên thiết bị mục tiêu, kết nối từ IDE/Unity workflow phù hợp.
4. Debug đúng lỗi, ghi **stack trace + input/Scene/build ID**, sau đó tắt debugger/wait flag.
5. Tạo lại **Release-like** để xác minh lỗi đã được sửa khi không có breakpoint.

**Wait for Managed Debugger không phải giải pháp cho timeout:** Player có thể bị chặn ở startup cho tới khi kết nối debugger; nếu đóng gói nhầm cho người chơi, game có thể trông như không khởi động. Không bật ở profile phát hành.

### Symbols có hai loại cần phân biệt

| Loại | Hữu ích cho | Cách lưu |
| --- | --- | --- |
| Managed debug symbols/metadata tùy scripting backend và cấu hình | Source mapping và managed stack traces/debugger | Lưu theo build/debug policy; không giả định mọi platform hỗ trợ giống nhau. |
| Native/IL2CPP symbols (symbol files, mapping) | Giải mã crash native, stack frames ở Player phát hành | Lưu riêng theo **exact build ID/architecture/backend**, upload vào crash reporting khi được phép. |

**Không cần phát tán symbol archive cùng gói cho mọi người chơi** chỉ để support có thể phân tích crash. Mô hình phổ biến là giữ symbols trong CI/artifact storage được phân quyền và dùng chúng trên crash service. Đặc điểm bắt buộc phụ thuộc store, OS và build pipeline.

### Logging, exception và assertions

`Debug.Log`, `Debug.LogWarning` và `Debug.LogError` không phải tính năng chỉ có Development. Assertions và conditional diagnostics còn chịu ảnh hưởng của cấu hình compile/player. Không viết một quy tắc kiểu “release tự xóa toàn bộ log”; kiểm tra cụ thể `Debug.unityLogger.logEnabled`, policies của dự án và backend đang build.

## 9. So sánh lựa chọn chẩn đoán theo mục tiêu

| Profile do nhóm đặt | Development Build | Autoconnect Profiler | Deep Profiling | Script Debugging | Mục đích |
| --- | --- | --- | --- | --- | --- |
| **Dev-Log** | Bật | Tắt | Tắt | Tắt | Tái hiện Player lỗi, nhận log có kiểm soát. |
| **Dev-Profiler** | Bật | Bật nếu thuận tiện | Tắt | Tắt | CPU/GC/Memory/Rendering investigation. |
| **Dev-Deep** | Bật | Bật hoặc kết nối theo workflow | Bật | Tắt | Đào sâu managed call paths ở một cảnh ngắn. |
| **Dev-Debugger** | Bật | Tùy cần | Tắt | Bật | Breakpoint, stack, lỗi C# trong Player. |
| **Release-like** | Tắt | Tắt | Tắt | Tắt | Đo frame pacing, gameplay và shader giống sản phẩm. |
| **Production Release** | Tắt | Tắt | Tắt | Tắt | Phân phối đã ký, log/crash theo policy, bảo vệ dữ liệu. |

**Không bật Deep + Script Debugging + Autoconnect như một “benchmark chuẩn”**. Dùng mỗi cấu hình để trả lời câu hỏi cụ thể. Nếu cần đo bằng Profiler, ghi rõ đó là **Development Player profiling**, còn bản Release-like dùng để kiểm chứng KPI ở đường chạy thực tế.

## 10. Backend Mono, IL2CPP và code stripping là trục độc lập

Một Build Development có thể chạy trên backend khác Release nếu vô tình thay Player Settings. Khi đó không thể quy mọi khác biệt cho checkbox Development.

### Những khác biệt cần kiểm chứng

| Chủ đề | Rủi ro | Cách giảm sai số |
| --- | --- | --- |
| **Mono / IL2CPP** | AOT, code generation, native crashes, profile/debug support khác | Dùng backend phát hành cho build kiểm thử quan trọng; ghi backend trong build metadata. |
| **Managed Stripping Level** | Reflection, JSON serializer, dependency injection hoặc generic types bị strip | Thử Release với stripping thực, dùng `[Preserve]`/`link.xml` theo nhu cầu đã chứng minh. |
| **Scripting Defines** | `DEVELOPMENT_BUILD` bật đường code riêng; logic có thể khác | Giới hạn code khác biệt ở diagnostics; test behavior của Release. |
| **Architecture** | ARM64/x86_64 và native plugins có khác biệt | Build và test đúng kiến trúc thiết bị đích. |
| **Graphics API** | Shader Variant/compute/format không tương thích backend | Test Graphics API dự định cho từng target, không chỉ Editor. |
| **Shader stripping** | Shader trong Editor có nhưng Player mất variant | Validation material/keywords/quality variants trên release build. |
| **Code optimization và symbols** | Breakpoint/traces và timing thay đổi | Không dùng trace Dev để khẳng định Release có cùng timing. |

**Không khuyến nghị giảm stripping về tối thiểu chỉ để che lỗi Release.** Nếu reflection yêu cầu một type không thể được linker suy ra, phải khai báo giữ đúng type hoặc đổi kiến trúc, rồi xác nhận bằng Player build. Managed stripping giảm size nhưng cần QA phù hợp.

### Khi nào lỗi chỉ có ở Release?

- AOT/IL2CPP khác backend đang dùng để debug.
- Reflection hoặc serializer động bị stripping bỏ type/member.
- Shader keyword/variant chỉ xuất hiện trong một Quality level không được đưa vào Player.
- Timing khác làm lộ race/lifecycle bug trong `MonoBehaviour`/async jobs.
- Code quan trọng nằm dưới `#if DEVELOPMENT_BUILD` nên bị loại khỏi Release.

Không sửa bằng cách “luôn bật Development Build cho người chơi”; cần **giải quyết root cause trong cấu hình Release**.

## 11. Editor C#: tách diagnostic code khỏi gameplay

Một đoạn code runtime có thể cung cấp thông tin build/thiết bị cho màn hình QA nhưng không tự mở các khả năng debug nguy hiểm trong Release.

### `BuildVariantInfo.cs`

```csharp
using UnityEngine;

public static class BuildVariantInfo
{
    public static bool IsDevelopmentContext
    {
        get
        {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
            return true;
#else
            return false;
#endif
        }
    }

    public static string Describe()
    {
        return $"Unity={Application.unityVersion}; " +
               $"GameVersion={Application.version}; " +
               $"Platform={Application.platform}; " +
               $"DevContext={IsDevelopmentContext}; " +
               $"GraphicsAPI={SystemInfo.graphicsDeviceType}";
    }

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.AfterSceneLoad)]
    private static void ReportInDevelopment()
    {
#if UNITY_EDITOR || DEVELOPMENT_BUILD
        Debug.Log("[BUILD-INFO] " + Describe());
#endif
    }
}
```

**Giải thích:** `DEVELOPMENT_BUILD` là scripting symbol dành cho Development Player; `UNITY_EDITOR` dành cho code đang được biên dịch trong Editor. Hai trường hợp được gộp vào `IsDevelopmentContext` vì màn hình QA có thể cần xác định cả Editor lẫn Dev Player. **Không dùng biến này làm cơ chế chống gian lận, cấp quyền server hoặc xác nhận license**: client đã phát hành vẫn có thể bị thay đổi.

Một bản Release nếu cần version để support có thể gọi `Describe()` theo UI diagnostics được thiết kế, **không bắt buộc Debug.Log lúc khởi động**.

### `ProfilerMarker` cho một vùng code nghi ngờ

```csharp
using Unity.Profiling;
using UnityEngine;

public sealed class EnemyTargetSelection : MonoBehaviour
{
    private static readonly ProfilerMarker SelectMarker =
        new ProfilerMarker("Gameplay.Enemy.SelectTargets");

    [SerializeField] private int enemyCount = 200;

    public void SelectTargets()
    {
        using (SelectMarker.Auto())
        {
            for (int i = 0; i < enemyCount; i++)
            {
                // Ví dụ workload độc lập để minh họa marker.
                // Production: truy dữ liệu target/physics thực.
                float score = Mathf.Sqrt(i + 1f);
                if (score < 0f) Debug.Log(score);
            }
        }
    }
}
```

Marker giúp cô lập work trong Profiler khi chế độ profiling của Player hỗ trợ. **Nó không biến một Release Build thành Development Build**, không bật remote debugger và không tự gửi metrics ra server. Kết quả marker có thể thay đổi theo cấu hình profiling; dùng build ID để đối chiếu.

## 12. Editor script: hai cấu hình build có guard rõ ràng

Đặt file sau trong thư mục `Assets/Editor` của project **khi tự áp dụng bài học** (bài tài liệu này không tạo thêm file nào). Script là ví dụ cho **Standalone Windows 64-bit**, dùng `BuildPipeline.BuildPlayer` và `BuildReport`. Không cố sử dụng cùng một đường dẫn `Game.exe` cho Android/iOS/macOS/WebGL: mỗi platform có kiểu output khác.

### `WorkshopBuildVariants.cs`

```csharp
#if UNITY_EDITOR
using System;
using System.IO;
using System.Linq;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEngine;

public static class WorkshopBuildVariants
{
    private const BuildTarget Target =
        BuildTarget.StandaloneWindows64;

    [MenuItem("Workshop/Build Windows/Development Profiled")]
    public static void BuildDevelopmentProfiled()
    {
        BuildWindows(
            "Development",
            BuildOptions.Development |
            BuildOptions.ConnectWithProfiler |
            BuildOptions.DetailedBuildReport);
    }

    [MenuItem("Workshop/Build Windows/Release-like")]
    public static void BuildReleaseLike()
    {
        BuildWindows(
            "ReleaseLike",
            BuildOptions.DetailedBuildReport);
    }

    private static void BuildWindows(
        string variant, BuildOptions flags)
    {
        string[] scenes = EditorBuildSettings.scenes
            .Where(scene => scene.enabled)
            .Select(scene => scene.path)
            .ToArray();

        if (scenes.Length == 0)
            throw new InvalidOperationException(
                "Chưa có Scene được bật trong build profile/list.");

        // Đường output dành cho Windows, không tái dùng cho mobile.
        string path = Path.Combine(
            "Builds", "Windows", variant, "Game.exe");
        string directory = Path.GetDirectoryName(path);
        if (!string.IsNullOrEmpty(directory))
            Directory.CreateDirectory(directory);

        var options = new BuildPlayerOptions
        {
            scenes = scenes,
            locationPathName = path,
            target = Target,
            options = flags
        };

        BuildReport report = BuildPipeline.BuildPlayer(options);
        BuildSummary summary = report.summary;

        Debug.Log(
            $"[BUILD] variant={variant}, result={summary.result}, " +
            $"bytes={summary.totalSize}, " +
            $"duration={summary.totalTime}, target={Target}");

        if (summary.result != BuildResult.Succeeded)
            throw new InvalidOperationException(
                "Build thất bại, kiểm tra BuildReport.");
    }
}
#endif
```

### Những gì script có và chưa có

- Hai mục menu cố ý chỉ khác **Development/Profiler flags** và đường output. Không thể tự kết luận hai bản có **hoàn toàn cùng backend/Graphics API/stripping** nếu project profile hoặc Player Settings thay đổi giữa các lần build.
- `BuildOptions.DetailedBuildReport` giúp có thêm thông tin build **ở quá trình tạo Player**, không phải bật deep CPU profiling trong runtime.
- `BuildReport.summary.result` cần được kiểm tra; “BuildPipeline.BuildPlayer không ném exception” **không đủ để đánh dấu Success**.
- Script không tự đổi build target/backend. Nó yêu cầu **Windows Build Support**, build target/active profile và scene list hợp lệ. Trước khi dùng CI, xác minh build profile đang áp dụng, Platform Switch và Player Settings đã được pin.
- `ConnectWithProfiler` giúp kết nối theo workflow hỗ trợ, nhưng nếu môi trường không có Profiler/Player discovery thì cần cấu hình hoặc attach thủ công. Không để CI phát hành luôn nhận profiler flag.
- Code **không ký số, không upload store, không lưu symbols, không tạo manifest/hash**, không cấp authentication hay phân phối sản phẩm. Đây là bài học về **build variants**, không phải pipeline phát hành hoàn chỉnh.
- Với Unity 6 Build Profiles, build scene list/target/profile overrides có thể được quản lý bởi từng profile; khi dùng profile workflow chuyên biệt hãy lấy **đúng cấu hình profile** thay vì âm thầm dựa vào global settings.

### Script Debugging và Deep Profiling

Ví dụ tránh tự bật những flags này vì chúng đòi hỏi hỗ trợ target/version và mục tiêu điều tra cụ thể. Khi cần, tạo **variant riêng** trong Build Settings/Profiles tương ứng, bật **Script Debugging** hoặc **Deep Profiling Support** được support, ghi lựa chọn vào manifest và chạy phép thử ngắn. Không sửa `BuildDevelopmentProfiled()` thành “bật mọi thứ” cho mọi lần build.

## 13. Build manifest: phải biết chính xác mình đang thử bản nào

Một lỗi phổ biến của QA là so bản Dev commit A với Release commit B hoặc dùng symbols của bản C. Hãy tạo một **manifest** trong quy trình build (không nhất thiết đưa nguyên bản chứa thông tin nội bộ cho người chơi) với các trường:

```text
buildId           : game-0.9.4-win64-2026xxxx
sourceRevision    : <commit hash / source artifact ID>
unityEditor       : <exact editor version>
buildTarget       : StandaloneWindows64 / Android / iOS ...
buildProfile      : DevelopmentProfiled / ReleaseLike ...
developmentBuild  : true / false
profilerAutoConnect: true / false
deepProfiling     : true / false
scriptDebugging   : true / false
scriptingBackend  : Mono / IL2CPP theo target
architecture      : x86_64 / ARM64 ...
managedStripping  : <setting>
graphicsAPI       : <actual configured API list>
sceneListHash     : <hash of included scenes>
contentCatalogId  : <Addressables/asset catalog version nếu dùng>
artifactHash      : <hash of delivered executable/package>
symbolsArtifact   : <separate symbols ID>
```

**Không có nghĩa cần lưu mọi thứ trong `PlayerPrefs` hoặc Console.** Metadata phục vụ CI/QA nên nằm trong hệ artifact đã được phân quyền, phiên bản rút gọn hiển thị trong game khi cần. Không đưa private signing keys, API tokens hoặc secret environment variables vào manifest phát hành.

### Những biến đổi “ngoài checkbox Development”

Nếu hai profile đồng thời thay `QualitySettings`, `Application.targetFrameRate`, scripting backend, graphic API, render scale, scene list hoặc Addressables catalog, phép so FPS **không còn kiểm tra riêng overhead Development**.

Để làm một phép A/B công bằng, bắt đầu bằng **cùng source revision, cùng target/backend/quality/content/thiết bị** và chỉ thay các diagnostic options cần kiểm nghiệm. Nếu muốn so một profile release tối ưu thật sự với Dev tiện debug, vẫn làm được, nhưng phải **nói rõ nhiều biến cùng đổi**, không gán nguyên nhân duy nhất cho một checkbox.

## 14. Quy trình chẩn đoán sự cố trên Player

### Trường hợp A: tụt FPS khi có 40 NPC

1. Tạo **Dev-Profiler** với cùng Scene và graphics/backend dự kiến cho Release.
2. Chạy trên **thiết bị đích**, làm nóng Scene rồi ghi 60–120 giây combat, không mở Profiler chart nhiều module không cần.
3. Xem **CPU Main Thread, Render Thread, GPU work** khi có, draw calls, physics, GC Alloc và `JobHandle.Complete`.
4. Nếu CPU script có một khối lớn, dùng marker hoặc **Dev-Deep riêng** để tìm số lần gọi bất thường.
5. Sửa code/asset, build lại Dev-Profiler và **Release-like** cùng revision mới.
6. Đo Release-like để xác nhận **P50/P95/P99 frame interval**, không dùng FPS khi đang deep profile làm kết quả cuối.

### Trường hợp B: shader hỏng chỉ ở Release

1. Xác minh **Graphics API, Render Pipeline Asset, Quality level, shader keyword/variant stripping** và build target.
2. Đối chiếu Player log/Frame Debugger hoặc graphics capture ở cấu hình hỗ trợ.
3. Kiểm tra material/Prefab thực tế đã được đưa vào build, AssetBundle/Addressables catalog có khớp shader settings không.
4. Thử thay đổi **một biến** (ví dụ bắt buộc giữ variant cần thiết), build Release-like.
5. Không giải quyết bằng cách bật Development cho bản phân phối; đó chỉ che khác biệt cấu hình.

### Trường hợp C: crash chỉ ở khâu tải Scene

1. Dùng Dev-Log/Dev-Debugger để xác định thứ tự load/unload Scene, asset dependencies, callbacks và memory.
2. Nếu có dấu hiệu native crash trong release, lấy **crash report + symbols của đúng build**, không dựa riêng C# exception.
3. Chụp Memory Profiler khi có đủ headroom; so peak memory trước/giữa/sau transition.
4. Tái chạy **Release-like** cùng build content/IL2CPP/stripping để đảm bảo sửa lỗi thật.
5. Thử pause/resume, mất mạng, thiếu permission và cold/warm startup theo nền tảng.

## 15. Đo FPS đúng: frame time, P95 và profiling overhead

Chỉ số `FPS trung bình` hữu ích cho cảm nhận tổng quan nhưng có thể che giật khung hình. Dùng **frame time** tính bằng millisecond và phân phối thời gian khung:

| FPS mục tiêu | Ngân sách mỗi frame |
| --- | ---: |
| 30 FPS | `1000/30 ≈ 33,33 ms` |
| 40 FPS | `1000/40 = 25,00 ms` |
| 60 FPS | `1000/60 ≈ 16,67 ms` |
| 90 FPS | `1000/90 ≈ 11,11 ms` |
| 120 FPS | `1000/120 ≈ 8,33 ms` |

**Ví dụ đo giả định** trên cùng máy Android ở mục tiêu 60 FPS:

| Bản | CPU Main Thread P95 | GPU P95 | Frame interval P95 | Ghi chú |
| --- | ---: | ---: | ---: | --- |
| Dev-Profiler | 15,2 ms | 14,6 ms | 18,5 ms | Instrumentation và kết nối Profiler có overhead. |
| Dev-Deep | 29,8 ms | 14,7 ms | 34,2 ms | Deep Profiling làm CPU work tăng mạnh. |
| Release-like | 12,1 ms | 14,5 ms | 16,8 ms | Gần mức 60 FPS, nhưng P95 vượt 16,67 ms nhẹ. |

Đây là **số liệu bài học tự đặt**, không đại diện Unity hoặc một SoC thực. Không cộng CPU P95 + GPU P95 để tính frame interval; CPU/GPU thường chạy **pipeline** và chờ VSync/frame pacing. Cũng không thể suy từ bảng rằng **mọi** Development Build chậm hơn Release đúng 3 ms.

### Các điều kiện bắt buộc khi so

- Cùng **Scene, seed/AI count, camera path, resolution/render scale, quality, graphics API, backend**.
- Cùng **device, OS, pin/nguồn điện, thermal state**; với mobile chạy sustained 15–20 phút.
- Có giai đoạn **warm-up** để tránh so shader compilation/cold loading với cảnh đã cache.
- Chọn **P50/P95/P99**, tỷ lệ frames vượt budget và worst hitch; ghi cả **số frame**.
- Tách đo **steady gameplay**, **Scene transition**, **cold start**, **UI** và **background/resume**.
- Ghi build ID và profiling options đang bật; không so Editor Profiler với Release Player mà không chú thích.

**Quan trọng:** FPS có thể bị khóa bởi `Application.targetFrameRate`, `QualitySettings.vSyncCount`, OS display refresh hoặc nền tảng. Khi frame interval gần 33,33 ms, kiểm tra frame cap trước khi kết luận CPU/GPU không đủ 60 FPS. Không tự ý tắt VSync trong bản đo nếu sản phẩm dự kiến bật VSync mà không ghi đổi điều kiện.

## 16. Release validation: chức năng phải đúng trên đúng backend

Nhiều nhóm chỉ xem “Development Build chạy được” rồi phát hành bản Release. Điều này bỏ qua các lỗi xuất hiện **khi instrumentation/defines/stripping khác nhau**:

| Lĩnh vực | Một lỗi chỉ xuất hiện ở Release | Bài kiểm tra |
| --- | --- | --- |
| **C# reflection/serialization** | Type bị strip, dữ liệu save không load | Kiểm tra IL2CPP/stripping và dữ liệu thật trên Player. |
| **Addressables/Scene** | Catalog/Bundle khác build, thiếu dependency | Cold start, load/unload, offline/online và clean cache. |
| **Shader/material** | Missing variant, sai Graphics API, render đen/hồng | Kiểm tra hiệu ứng trên từng tier/graphics API được hỗ trợ. |
| **Audio** | Streaming/compression khác, route AudioMixer sai | Phát Voice/SFX/Music và đổi output device. |
| **Input** | Input System/Legacy Input handling khác, touch/controller lỗi | Kiểm tra trên thiết bị thật, permission và focus. |
| **Networking** | Timeout, TLS/CA, service endpoint production khác | Kiểm tra HTTPS, auth, reconnect và config không chứa secret. |
| **Analytics/IAP/Ads** | Sandbox và production khác nhau | Thử nghiệm theo môi trường provider được phép; không dùng giao dịch thật cho negative tests. |
| **Crash/suspend** | OS kill, app resume, stack chỉ có native symbols | Memory pressure, pause/resume, symbol mapping và recovery. |

### Tránh Release bật debug vô tình

Kiểm tra output artifact chứ không chỉ checkbox trước build:

1. File/package đúng build target, architecture, app ID/bundle identifier.
2. Build marker `DevelopmentBuild` **không bật** ở bản phân phối.
3. Script debugging/deep profiling/Profiler auto-connection được **tắt**.
4. Diagnostic UI, cheat commands, test endpoints, developer account không có trong luồng production.
5. Crash symbols lưu trong kho riêng và mapping đúng hash/version.
6. Build report cho thấy đúng included Scenes và content asset.
7. QA smoke test sau khi ký/đóng gói (artifact đã ký có thể khác build tạm).

## 17. Lưu trữ artifact và tái hiện bản phát hành

Một build đạt không chỉ là file `.exe` hoặc `.apk`; nhóm còn cần biết **lấy lại đúng gói** khi lỗi xuất hiện:

```text
Source revision + locked packages + Unity Editor version
   -> Deterministic build inputs (ở mức thực hiện được)
   -> Build output + BuildReport + build manifest
   -> SHA-256 artifact hash + signature/status
   -> Symbol archive (restricted)
   -> QA result + device/build matrix
   -> Distribution channel / rollout identifier
```

**Không giả định BuildPipeline luôn tạo bit-for-bit reproducible binaries**: timestamps, asset packaging, platform toolchain, code signing và những input khác có thể làm bytes khác nhau. Tuy nhiên **manifest, source revision, package lock, artifact hash** giúp xác định chính xác bản đang thử và bản thực sự đã giao.

### Build số lần thử nghiệm lớn

Nếu mỗi developer tạo thủ công một Development Build và đổi Player Settings theo nhu cầu, rủi ro cấu hình lệch rất cao. Hãy dùng **build profiles/CI pipelines đã được quản lý phiên bản** và kiểm tra flags bằng script, thay vì chọn từng checkbox bằng tay trước mỗi lần phát hành.

Một pipeline có thể tạo `Dev-Profiler` cho QA, `Release-like` cho performance và `Production Release` sau khi kiểm tra chất lượng. **Mỗi variant cần metadata riêng**, nhưng chỉ Release đã qua tiêu chí mới được đưa vào phân phối.

## 18. Ma trận kiểm thử build và chẩn đoán

| Mã | Tình huống | Tiêu chí PASS |
| --- | --- | --- |
| B01 | Editor Play Mode vs Windows Development | Scene/GameObject/Prefab và logic C# đúng; khác FPS được ghi là điều kiện đo khác. |
| B02 | Development Build không bật Autoconnect | Chạy Player, log/debug path hoạt động; không chờ Profiler vô hạn. |
| B03 | Dev-Profiler gắn Unity Profiler | Chọn đúng Player, thu Timeline/GC/Memory với build ID rõ. |
| B04 | Dev-Deep điều tra một hotspot | Có thêm call path, ghi rõ overhead; không lấy Deep FPS làm KPI Release. |
| B05 | Dev-Debugger breakpoint ở Player | Breakpoint/stack hoạt động trên target được hỗ trợ; không đưa debugger vào Release. |
| B06 | Wait for Managed Debugger (khi hỗ trợ) | Có thể attach ở startup, tắt cờ sau khi điều tra. |
| B07 | Release-like cùng source revision | Không bật Development/Profiler/Debugger, gameplay đúng. |
| B08 | BuildReport thành công và scene list | Summary/result chính xác; không có Scene ngoài ý muốn. |
| B09 | Android IL2CPP/stripping như phát hành | Không missing types/reflection crash khi vào Scene/deserialize. |
| B10 | Release shaders trên GPU/API được hỗ trợ | Không variant missing/material sai, fallback nếu thiếu feature. |
| B11 | Cold start và AssetBundle/Addressables load | Catalog đúng, không thiếu dependency, peak memory trong budget. |
| B12 | Device 60 FPS steady vs Dev Profiled | So P50/P95/P99 frame time, nhiệt và profiling options được ghi. |
| B13 | Sustained 20 phút mobile | Không thermal drop nghiêm trọng ngoài ngưỡng dự án, không memory growth bất thường. |
| B14 | Release crash trên build sandbox | Có crash report và symbolication với **đúng** symbols artifact. |
| B15 | Mất mạng/OS background/resume | Build vẫn xử lý lifecycle, auth, lưu data và recovery. |
| B16 | Development-only diagnostics | Không có đường bypass gameplay hoặc debug console nhạy cảm trong Release. |
| B17 | Ký số và package distribution | App ID, version, permissions, architecture, signing/installer hợp lệ. |
| B18 | So CI artifact với bản QA | Build manifest/source/flags/hash khớp, không phát hành nhầm Dev. |
| B19 | Windows/Mac/Linux build trong scope | Scripting backend, Graphics API, native plugins và input đúng trên mỗi target. |
| B20 | Performance test không gắn Profiler | Kết quả release-like đạt mục tiêu frame pacing và được lưu làm baseline. |

**Không ghi PASS cho nền tảng không có thiết bị/SDK để kiểm thử.** Ghi `N/A` kèm lý do, phạm vi ảnh hưởng và test cần thực hiện trước release. Không chạy các phép thử crash/negative security trên tài khoản người chơi hoặc build production đang phục vụ người dùng.

## 19. Bài tập: chọn cấu hình và diễn giải khác biệt 30/60 FPS

**Bối cảnh:** một game Unity 3D dùng URP, chạy trên thiết bị Android mục tiêu; giả sử dự án có build backend/Graphics API thống nhất giữa các variant, cùng Scene, cùng quality preset, một camera, 40 NPC. Nhóm tạo ba bản **cùng một source revision**:

- **A — Development + Autoconnect Profiler:** CPU Main Thread P95 = `17,5 ms`, GPU P95 = `14,2 ms`, frame interval P95 = `20,0 ms`.
- **B — Development + Deep Profiling:** CPU Main Thread P95 = `31,0 ms`, GPU P95 = `14,4 ms`, frame interval P95 = `35,0 ms`.
- **C — Release-like:** CPU Main Thread P95 = `12,9 ms`, GPU P95 = `14,0 ms`, frame interval P95 = `16,9 ms`.

Nhóm đặt mục tiêu sản phẩm **60 FPS**, màn hình hỗ trợ 60 Hz. Trong một lượt khác **hoàn toàn độc lập**, máy mobile phổ thông được chọn chạy **30 FPS** để ổn định nhiệt. Các giá trị trên là **bộ số liệu giả định**, không phải benchmark chính thức của Unity hay một thiết bị thật.

### Yêu cầu

1. Tính ngân sách 30 và 60 FPS theo ms. Với bản C, P95 frame interval có đạt mục tiêu 60 FPS theo phép thử không?
2. Vì sao không lấy kết quả B rồi khẳng định “game thực tế chỉ đạt 28 FPS”? Deep Profiling gây thay đổi phép đo ở đâu?
3. Từ ba bản, có thể kết luận chính xác “Autoconnect Profiler làm tăng CPU 4,6 ms” hay chưa? Nêu điều kiện cần để phép so A/C có ý nghĩa.
4. Nếu thêm Dev-Debugger với **Wait for Managed Debugger**, việc giao nhầm bản đó cho người chơi có thể gây vấn đề gì?
5. Một shader chỉ lỗi trên C nhưng chạy đúng A: hãy liệt kê tối thiểu bốn khác biệt nên điều tra ngoài development checkbox.
6. Chọn công cụ thích hợp cho: phát hiện GC spike; debug hàm C#; xác định managed call path; symbolicate native crash release; tìm draw pass bị thiếu.
7. Phác thảo **BuildManifest** ít nhất tám trường để chứng minh ba bản cùng revision/backend nhưng khác diagnostic options.
8. Lập sáu test release validation bao gồm shader stripping, IL2CPP reflection, Scene loading, FPS trên thiết bị, crash symbol và debug console.

### Tự đối chiếu

- `1000/60 ≈ 16,67 ms`; `1000/30 ≈ 33,33 ms`. Bản C có **P95 frame interval 16,9 ms > 16,67 ms**, nên chưa đạt tiêu chí nghiêm ngặt “P95 ở hoặc dưới ngân sách 60 FPS”, dù chỉ vượt 0,23 ms.
- B có frame interval P95 35,0 ms khi Deep Profiling bật; nó không đại diện throughput release. Muốn biết bản thực tế có đạt 60 FPS không phải dùng C/Release-like.
- A/C có CPU Main P95 chênh **17,5 − 12,9 = 4,6 ms**, nhưng đó là **chênh lệch quan sát được giữa hai variant**, chưa chứng minh đúng 4,6 ms hoàn toàn do Autoconnect, vì còn Development flag/instrumentation, thermal, scheduling và điều kiện đo.
- `Wait for Managed Debugger` có thể làm Player chờ debugger ở startup, không phù hợp phát hành.
- Shader chỉ lỗi Release có thể do **stripping, Graphics API, Quality/URP asset, shader keywords, content/catalog hoặc backend configuration**. Kiểm các biến thực thay vì bật Dev.
- CPU Profiler/GC dùng cho spike; Script Debugger cho breakpoint; Deep Profiler cho managed call path; matching native symbols + crash report cho symbolication; Frame Debugger/GPU capture cho draw pass.
- Không cộng P95 CPU và GPU để suy ra P95 frame interval: các giai đoạn có thể chạy pipeline và percentile của từng dòng không chắc thuộc cùng frame.

## 20. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
| --- | --- |
| “Editor đạt 60 FPS thì Android chắc đạt 60 FPS.” | Editor và Player khác runtime, graphics, thermal, input và profiling overhead. |
| “Development Build là cấu hình dành cho người chơi beta, không sao.” | Có thêm chẩn đoán/overhead và nguy cơ để lộ công cụ; beta production nên có profile có kiểm soát. |
| “Release không thể log hoặc phân tích crash.” | Release có thể dùng crash reporting, symbols archive và log chọn lọc. |
| “Autoconnect Profiler giúp Player chạy nhanh hơn.” | Là công cụ kết nối đo; bản đo có thể chậm hơn. |
| “Deep Profiling FPS chính là FPS thực của game.” | Deep instrument managed calls, thường làm sai lệch timing đáng kể. |
| “Script Debugging phải bật để đọc Player log.” | Log và debugger là cơ chế khác nhau; không cần debugger để thu mọi loại log. |
| “Wait for Managed Debugger giúp game đợi tải asset.” | Nó chờ debugger theo API hỗ trợ, không phải loading screen. |
| “Có managed symbols là đã symbolicate được mọi native crash.” | Native/IL2CPP crash có thể cần symbols riêng của đúng binary. |
| “Không chọn Development là tự bảo đảm bảo mật.” | Còn debug console, secrets, APIs, network authority và server validation. |
| “Build thành công là bản Release đúng.” | Phải QA gameplay, stripped code, shader, ký số, permissions và memory. |
| “Development và Release chỉ khác một checkbox.” | Backend, quality, stripping, content và các overrides có thể khác. |
| “Có BuildReport là biết hiệu năng runtime.” | BuildReport cho thông tin **build process/artifacts**, không thay Profiler/Player test. |

## 21. Checklist trước khi bàn giao

| Câu hỏi | Tiêu chí hoàn thành |
| --- | --- |
| Có phân biệt Dev, Release-like và Production chưa? | Mỗi variant có mục đích, flags và người sử dụng rõ. |
| Development options có được bật đúng nhu cầu không? | Autoconnect/Deep/Debugger/Wait được chọn có chủ đích. |
| Có guard tránh nhầm output Release thành Dev không? | CI/build script kiểm tra flags, target, path và manifest. |
| Source revision/Unity/packages có được pin không? | Tái hiện hoặc truy vết được build cụ thể. |
| Backend, stripping, Graphics API có khớp thiết bị đích không? | QA Release-like trên target thật, không chỉ Editor. |
| Đã tách instrumentation và phép đo phát hành chưa? | Có Profiler để tìm nguyên nhân và Release-like để kết luận KPI. |
| Có kiểm tra Scene, shader và asset content không? | Cold/warm loading, Addressables và render variants đạt. |
| Crash symbols được lưu đúng build ID chưa? | Có thể symbolicate crash theo architecture/binary. |
| Log/telemetry và debug UI có an toàn với dữ liệu người dùng không? | Không secrets, không bypass quyền, có privacy/rate limits. |
| QA mobile có đo bền vững, không chỉ frame đầu không? | Có P50/P95/P99, sustained thermal, peak memory và frame pacing. |
| Bản đóng gói cuối đã được smoke test chưa? | Kiểm app ID, version, signing, input, âm thanh, lưu game và network. |

**Ghi nhớ:** **Development Build** dành cho việc **quan sát và sửa lỗi trong Player**, có thể kết hợp Profiler, Deep Profiling hoặc Script Debugging tùy tình huống. **Release-like Build** dành cho việc **xác nhận hiệu năng và chức năng gần thực tế**, trong khi **Production Release** phải qua cả ký số, đóng gói, chính sách nền tảng và khả năng truy vết crash. Không dùng FPS Deep Profiling để kết luận FPS phát hành, không phát hành nhầm debugger, và không tin một bản Release là đúng chỉ vì build thành công. Hãy lưu build metadata, dùng đúng công cụ cho câu hỏi cần trả lời, rồi kiểm chứng gameplay, đồ họa, âm thanh, tài nguyên và frame time trên **thiết bị đích**.
