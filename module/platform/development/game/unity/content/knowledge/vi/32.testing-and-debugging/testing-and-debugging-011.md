# Quản lý log, crash report và dữ liệu chẩn đoán phù hợp trong Unity

## Mục tiêu học tập

Trong **GAME_UNITY**, việc phát triển và phát hành trò chơi bằng Unity không dừng ở tổ chức scene, GameObject và prefab, viết C# với `MonoBehaviour` hay tích hợp vật lý, hình ảnh và âm thanh. Khi trò chơi chạy trên thiết bị đích, nhóm phát triển còn phải trả lời: **người chơi gặp lỗi gì, lỗi xảy ra trên phiên bản nào, có tái hiện được không và cần giữ những dữ liệu nào để sửa mà không xâm phạm quyền riêng tư?**

Bài thuộc chương **Kiểm thử và gỡ lỗi**, tập trung vào thiết kế hệ thống **quản lý log, báo cáo crash và dữ liệu chẩn đoán** theo vòng đời của một sản phẩm Unity. Đây không chỉ là thao tác mở Console: nó bao gồm quyết định **ghi gì, ghi lúc nào, lưu ở đâu, gửi cho ai, giữ trong bao lâu và xóa bằng cách nào**.

Sau bài, bạn có thể:

1. Phân biệt **application log**, **structured diagnostic event**, **breadcrumb**, **managed exception**, **native crash report** và **performance telemetry**.
2. Định nghĩa chính sách log theo **Editor, Development Build và Release Build**, tránh spam hoặc mất dấu vết quan trọng.
3. Tổ chức mã sự kiện, mức nghiêm trọng, session/build ID và thông tin phiên bản đủ để liên kết bằng chứng.
4. Thu thập đúng nguồn log/crash report trên **Windows, macOS, Linux, Android và iOS**, đồng thời hiểu khi nào cần symbols.
5. Viết một bộ ghi sự kiện C# có **dung lượng giới hạn, cấu trúc cố định và xuất file theo thao tác chủ động**, không tự upload.
6. Thiết kế ingestion có **bảo vệ dữ liệu, hạn mức, retry, consent, retention và quyền xóa** phù hợp sản phẩm.
7. Nhóm crash theo signature, đánh giá tác động và xác minh một bản vá qua các build.
8. Thực hiện bộ kiểm thử tình huống: mất mạng, app crash trước khi flush, log quá lớn, xung đột privacy và lỗi chỉ xảy ra trên thiết bị đích.

## 1. Phân biệt các loại bằng chứng trước khi thu thập

Một người chơi nói “game tự thoát lúc chuyển scene” không đủ để quyết định cần lấy file nào. Có thể đó là exception C#, crash native, Android ANR, iOS termination do thiếu bộ nhớ, hoặc game đã gọi quit theo logic.

| Nguồn | Nội dung điển hình | Giải đáp câu hỏi | Giới hạn |
| --- | --- | --- | --- |
| **Unity Console / Player log** | Log, Warning, Error, Exception, thông điệp runtime | Hệ thống đã làm gì trước khi lỗi? | Không đảm bảo còn nguyên khi process chết |
| **Structured event** | `SAVE_FAILED`, `SCENE_LOAD_STARTED`, mã lỗi, thời gian | Những bước nghiệp vụ nào đã xảy ra? | Phải instrument trước; không tự có call stack |
| **Breadcrumb** | Một số sự kiện gần nhất trước sự cố | Đường đi nào dẫn tới tình huống? | Có thể mất nếu chỉ giữ trong RAM |
| **Managed exception** | Tên exception, message, C# stack trace | Phép gọi nào ném lỗi managed? | Không mô tả đầy đủ native crash |
| **Native crash report** | Thread crashed, signal/exception code, địa chỉ và module | Process chết ở native/plugin/driver nào? | Cần symbols và đúng build để đọc |
| **Hang/ANR report** | Thread stacks, watchdog timeout, UI thread bận | Tại sao app không phản hồi? | Không nhất thiết có một exception |
| **Performance telemetry** | Frame time, memory, GC, load time, thiết bị theo nhóm | Có hồi quy hiệu năng hay không? | Không thay cho crash stack |
| **Support ticket/repro** | Các bước người chơi thực hiện, ảnh/video tự nguyện | Làm thế nào tái hiện? | Chất lượng phụ thuộc dữ liệu được cung cấp |

**Crash report không đồng nghĩa toàn bộ lịch sử thao tác.** Ngược lại, một chuỗi log đầy đủ không thay thế báo cáo hệ điều hành về signal/native stack khi Unity Player bị kết thúc.

### Một sơ đồ truy tìm bằng chứng

```mermaid
flowchart TD
    A["QA/người chơi báo sự cố"] --> B["Xác định build + thiết bị + thời điểm"]
    B --> C{"App còn chạy?"}
    C -->|"Có lỗi trong game"| D["Log, exception, structured events, profiler"]
    C -->|"Thoát/crash"| E["OS crash report, native symbols, last breadcrumbs"]
    C -->|"Treo/không phản hồi"| F["ANR/hang report, thread stacks, CPU/GPU traces"]
    D --> G["Đối chiếu mã sự kiện và bước tái hiện"]
    E --> G
    F --> G
    G --> H["Nhóm nguyên nhân, sửa, regression test"]
```

Không gán nhãn “native crash” chỉ vì không thấy `NullReferenceException`; còn cần kiểm tra OS report và bằng chứng lifecycle.

## 2. Thiết kế mục tiêu và chính sách theo môi trường

Mỗi môi trường có nhu cầu log khác nhau:

| Môi trường | Có thể ưu tiên | Không nên mặc định |
| --- | --- | --- |
| **Editor** | Thông tin source, object context, stack đầy đủ, assert, test harness | Dùng mọi Log mỗi frame trong scene lớn |
| **Development Build/QA** | Build ID, diagnostics cụ thể, profiler, deep trace trong thời gian giới hạn | Coi chi phí và timing giống release |
| **Release Build** | Error có cấu trúc, sự kiện chẩn đoán quan trọng, crash reports theo chính sách | Thu toàn bộ log debug, PII hay save data mặc định |
| **Support theo yêu cầu** | Gói log đã kiểm tra/redact, repro và mã ticket không nhạy cảm | Gửi tự động mọi file trên máy người chơi |

### Log levels nên có hợp đồng

- **Debug/Trace:** chỉ phục vụ điều tra chi tiết; thường tắt hoặc giới hạn trong release.
- **Info:** sự kiện vòng đời quan trọng, ví dụ scene load, save commit, login flow state.
- **Warning:** fallback hoặc điều kiện bất thường nhưng ứng dụng còn hoạt động.
- **Error:** một chức năng thất bại, cần xử lý/điều tra.
- **Fatal/Crash:** process chết hoặc một bất biến cốt lõi bị phá; cần crash pipeline phù hợp.

`Debug.LogWarning` không tự là mức “Warning của sản phẩm”; việc xác định severity cần đi cùng **tác động và cách xử lý**. Một mạng chập chờn có thể là warning có retry, không phải một incident crash.

### Bảng quy định tối thiểu cho một sự kiện

| Trường | Ví dụ | Vì sao cần |
| --- | --- | --- |
| `eventCode` | `SAVE_UPLOAD_FAILED` | Ổn định khi đổi ngôn ngữ message |
| `severity` | `Warning` | Ưu tiên lọc và cảnh báo |
| `occurredAtUtc` | ISO 8601 UTC | Sắp thứ tự và so với server, có giới hạn độ tin cậy |
| `buildId` | `android-qa-152` | Ánh xạ binary, symbols và source revision |
| `sessionId` | ID ngẫu nhiên theo lượt chơi | Nối các event trong một lượt, không định danh account |
| `sceneId` | Mã scene cho phép | Tìm ngữ cảnh mà không ghi nội dung người chơi |
| `resultCode` | `NETWORK_TIMEOUT` | Phân biệt nguyên nhân có thể hành động |
| `metricValue` | `loadTimeMs=2410` | Số liệu kỹ thuật, có đơn vị và ngữ nghĩa rõ |

Không phải event nào cũng cần mọi field. **Ít trường có ích và được phép thu** thường tốt hơn một log raw dài chứa dữ liệu không dùng để sửa lỗi.

## 3. Log có cấu trúc: mã sự kiện, tương quan và thứ tự

Một message tự do như `"Something failed!"` hầu như không giúp điều tra. Dùng các **mã sự kiện nhất quán** cho các ranh giới của gameplay.

Ví dụ một lần chuyển scene:

```text
12:03:10.125  SCENE_LOAD_REQUESTED  target=arena-02
12:03:10.142  SAVE_LOCAL_COMMITTED  slot=slot-debug-1
12:03:11.907  ASSET_LOAD_FAILED     reason=NOT_FOUND
12:03:11.925  SCENE_LOAD_ABORTED    reason=DEPENDENCY_MISSING
```

Từ đó có thể đặt giả thuyết rằng scene không hoàn tất vì một asset phụ thuộc bị thiếu. Nhưng chuỗi thời gian **chưa đủ chứng minh**: cần đối chiếu request/asset ID, stack, kết quả API và build data.

### Correlation ID và session ID

- **Session ID:** tạo một ID ngẫu nhiên mới khi người chơi mở ứng dụng; không dùng email, account token hoặc device identifier làm ID.
- **Operation ID:** một ID cho một thao tác như tải scene hoặc lưu checkpoint; nhiều event chia sẻ nó.
- **Build ID:** định danh **bản build** và nên liên kết được tới source revision, scripting backend, symbol artifacts.

Ví dụ `SCENE_LOAD_REQUESTED` và `ASSET_LOAD_FAILED` có cùng operation ID để truy ra một lần load cụ thể khi nhiều scene được tải song song.

**Không dựa hoàn toàn vào thứ tự UTC từ nhiều thiết bị.** Đồng hồ client có thể lệch hoặc bị sửa. Trong cùng process có thể thêm số thứ tự monotonic `sequence=1,2,3...` để phân biệt các event cùng mili giây; server lưu **receivedAt** riêng nhưng không thay thế thời gian xảy ra thực tế.

### Event code phải ổn định

Đừng dùng nguyên câu tiếng Việt làm key phân tích vì localization và sửa wording có thể phá dashboard. Dùng code như `ASSET_LOAD_FAILED`; thông điệp hiển thị cho QA hoặc người chơi có thể dịch riêng.

Một danh mục mã nhỏ dùng trong lesson:

| Code | Trạng thái | Payload cho phép |
| --- | --- | --- |
| `SESSION_STARTED` | Info | Build/session metadata |
| `SCENE_LOAD_STARTED` | Info | Scene code từ danh sách an toàn |
| `SCENE_LOAD_FAILED` | Error | Reason enum |
| `SAVE_LOCAL_SUCCEEDED` | Info | Thời lượng ghi theo nhóm/mili giây |
| `SAVE_LOCAL_FAILED` | Error | Error category, không ghi JSON save |
| `CLOUD_RETRY_SCHEDULED` | Warning | Retry count/backoff bucket |
| `VFX_BUDGET_EXCEEDED` | Warning | Quality tier và nhóm thiết bị |
| `SESSION_RECOVERY_SHOWN` | Info | Có hiển thị UI phục hồi phiên lỗi |

**Không log toàn bộ đường dẫn file, URL có query token, payload API hay chat message** chỉ vì muốn biết một thao tác đã xảy ra.

## 4. Breadcrumb trước crash: giúp gì và không giúp gì?

**Breadcrumb** là một dấu vết ngắn về các bước ngay trước sự cố. Ví dụ:

```text
SESSION_STARTED (build android-qa-152)
SCENE_LOAD_STARTED (arena-02)
SAVE_LOCAL_SUCCEEDED (durationBucket=0-50ms)
CLOUD_RETRY_SCHEDULED (retryCount=2)
SCENE_LOAD_FAILED (reason=ASSET_MISSING)
[process terminated]
```

Breadcrumb giúp khoanh vùng nơi cần xem stack/crash report. Tuy vậy:

- Breadcrumb **không chứng minh** `CLOUD_RETRY` gây crash vì nó xảy ra ngay trước crash.
- Nếu chỉ lưu trong **RAM**, dữ liệu có thể mất hoàn toàn khi process chết.
- Nếu ghi ra đĩa **mỗi frame**, có thể gây I/O, hao pin, giảm FPS hoặc tăng rủi ro file hỏng.
- Nếu ghi quá nhiều text raw, nó có thể chứa thông tin cá nhân.

### Chính sách ghi phù hợp

1. Chỉ ghi những **mốc có ý nghĩa** (scene load, checkpoint, tải asset thất bại, thay đổi đồ họa có thể gây crash).
2. Giới hạn **số event trong bộ đệm** và độ dài/kiểu payload.
3. Lưu snapshot cục bộ ở những **mốc quan trọng** hoặc theo chu kỳ hợp lý nếu có yêu cầu crash recovery.
4. Ghi theo cách chịu được app bị kill: file tạm, kiểm tra định dạng và backup khi phù hợp; không khẳng định `File.Move` hay rename luôn atomic trên mọi OS.
5. Chỉ đẩy lên server theo chính sách quyền riêng tư, đồng ý hoặc cơ sở xử lý dữ liệu phù hợp sản phẩm và nền tảng.

**Không đồng nhất việc capture managed exception với hệ crash reporter native.** Callback C# có thể không chạy trước khi OS kết thúc process hoặc GPU/driver crash.

## 5. Crash report, exception và báo cáo treo ứng dụng

Để quản lý đúng, cần phân loại sự cố:

| Hiện tượng | Nguồn báo cáo | Cần biết thêm |
| --- | --- | --- |
| `NullReferenceException` nhưng game vẫn chạy | Unity log/managed stack | Tác động gameplay, số lần lặp, frame dự án |
| Managed exception không xử lý | Log, crash pipeline nếu nền tảng/backend tạo report | Exception có gây process chết thực hay chỉ log? |
| **SIGSEGV / access violation** | Native crash/tombstone/minidump/OS crash report | Thread, module, symbols, thiết bị |
| **ANR** (Android App Not Responding) | Android vitals/ANR traces, logcat, thread state | Main thread bị block/lock/I/O lâu hay không |
| iOS **watchdog termination** | iOS termination/crash report | App kẹt launch/background hoặc main thread? |
| **Out-of-memory termination** | OS memory report/low-memory indicators | Peak memory, textures, native allocations, platform |
| **GPU device lost/hang** | Driver/OS logs, GPU capture, render pipeline | API, device/driver, shader/resource pressure |
| **Logic soft failure** | Structured events + test assertion | Không cần native crash để chứng minh lỗi |

Một `Debug.LogError` tạo dòng đỏ trong Console **không tự khiến ứng dụng crash**. Cũng không được đếm mọi Error là “một crash” trong dashboard.

### Bộ trường nên có của crash report

Một crash report hữu ích có thể gồm:

- **Crash report ID** riêng cho sự cố, không dùng làm account ID.
- Build ID, app version, Unity version, scripting backend, platform/architecture.
- Exception class hoặc native signal/code.
- Thread stack, module addresses, symbols nếu có.
- OS/graphics API và **nhóm thông tin thiết bị** đủ để phân tích tương thích, không thu quá mức.
- Một vài breadcrumb gần nhất nếu đã được cho phép/cấu hình.
- Dấu thời gian và trạng thái app (launch/scene loading/background) theo nguồn báo cáo.
- Cờ `symbolicated`/`unsymbolicated`; đừng trộn hai loại như cùng mức chi tiết.

**Crash report phải được so với source của đúng build.** Một backtrace chỉ có tên file/dòng từ bản Development khác không đủ để khẳng định vị trí crash của Release.

## 6. Thu log theo nền tảng: nơi lấy bằng chứng

### Editor và desktop Player

Trong Editor, mở **Window > General > Console** để xem Log/Warning/Error, stack trace, object context. Bản build desktop thường có **Player log riêng**.

| Nền tảng | Vị trí log thường gặp | Ghi chú |
| --- | --- | --- |
| Windows | `%USERPROFILE%\AppData\LocalLow\<CompanyName>\<ProductName>\Player.log` | Company/Product Name theo Player Settings |
| macOS | `~/Library/Logs/<CompanyName>/<ProductName>/Player.log` | Có thể khác theo sandbox/phân phối |
| Linux | `~/.config/unity3d/<CompanyName>/<ProductName>/Player.log` | Có thể khác do môi trường/XDG |
| Editor | Console và Editor log theo cấu hình Editor | Không phải log của Player đã phát hành |

Các đường dẫn trên là **thường gặp**, không phải bảo đảm cho mọi version/runtime/sandbox. Không xây tính năng production bằng cách hardcode truy cập thư mục hệ thống bên ngoài quyền ứng dụng. Nếu dùng file log chẩn đoán do game tạo, ưu tiên `Application.persistentDataPath` và quota riêng.

### Android: Logcat và báo cáo crash native

Với thiết bị Android đã cho phép debug và có Android SDK Platform Tools, QA có thể dùng:

```bash
adb devices
adb logcat -v time
```

Lọc theo đúng **package/process/PID** và mốc thời gian. Lệnh ví dụ hiển thị stream rộng, có thể rất nhiều log của thiết bị; khi thu cần chọn phần liên quan và **lọc dữ liệu nhạy cảm**.

Có thể dùng Unity Android Logcat package/editor window nếu dự án có hỗ trợ. Lưu ý:

- Các dòng tag `Unity` chỉ là một phần; crash Java/Kotlin thường có `AndroidRuntime`, native fault có thể có `libc`, `DEBUG`, tombstone hoặc tag hệ điều hành khác.
- `Fatal signal` và thông tin backtrace cần **native symbols của đúng APK/AAB và ABI**.
- Android **ANR** không nhất thiết là crash có stack managed; cần thông tin main thread bị chặn.
- Logcat có buffer giới hạn; sau khi app restart nhiều lần, thông tin cũ có thể bị ghi đè.

### iOS: Xcode, device reports và dSYM

Trên macOS, chạy game qua Xcode hoặc lấy device crash reports tương ứng:

1. Xác nhận **build/architecture/UUID** của app và dSYM.
2. Xem thiết bị trong Xcode, console và crash log có sẵn.
3. Phân biệt managed stack, native exception, watchdog termination và memory termination.
4. **Symbolicate** bằng dSYM phù hợp đúng binary để biến địa chỉ thành tên hàm có ý nghĩa.
5. Kiểm tra trên **thiết bị thật**, không chỉ simulator, nếu lỗi phụ thuộc GPU/CPU/memory.

### IL2CPP, managed stripping và symbols

Với IL2CPP, C# được chuyển thành mã native trước khi chạy. Một crash có thể chỉ cho địa chỉ/native module mà không có dòng C# rõ ràng. Vì vậy pipeline phát hành phải giữ:

- Build ID/commit source, Unity version và cấu hình build.
- Symbol artifacts đúng version, platform, architecture.
- Mapping debug/IL2CPP symbols phù hợp cách Unity tạo build.
- Phiên bản native plugins, graphics API và các package quan trọng.

**Đừng phát hành toàn bộ symbol nội bộ cùng game để “giúp debug” nếu không có lý do nền tảng/chính sách rõ ràng.** Lưu chúng trong kho artifact có quyền truy cập và thời hạn phù hợp.

## 7. Chọn công cụ và đường thu dữ liệu theo vòng đời

Một sản phẩm có thể dùng các hệ crash analytics của nền tảng, dịch vụ ngoài hoặc backend nội bộ. Tên SDK và khả năng tích hợp thay đổi theo Unity version/đối tác, nên trước khi tích hợp cần kiểm tra tài liệu của **dịch vụ được dự án chọn**.

| Cách thu | Phù hợp | Yêu cầu |
| --- | --- | --- |
| **Unity Console/Profiler** | Debug ở Editor | Không thay được báo cáo crash từ máy người chơi |
| **Development Build + platform logs** | QA, tái hiện lỗi trên thiết bị | Debug settings, symbols, repro |
| **OS crash reporting** | Native crash/ANR/termination | Cơ chế nền tảng, đúng app build |
| **Crash reporting SDK** | Nhóm crash theo build/device, nhận exception/report | Consent/config, dữ liệu, rate limits, symbols |
| **Custom structured events** | Đường đi nghiệp vụ, breadcrumbs, domain failures | Schema, sampling, quota, privacy, retry |
| **Support export thủ công** | Lỗi hiếm gặp và người chơi tự báo | Preview/redaction, giới hạn nội dung, hướng dẫn gửi |

Một **Crash SDK** thường không tự hiểu ý nghĩa của `SAVE_LOCAL_FAILED` hoặc `BOSS_PHASE_CHANGED`. Bạn cần instrument structured event nếu những bước gameplay đó quan trọng. Ngược lại, custom log buffer C# **không thay** crash reporter native.

### Các câu hỏi cần trả lời trước khi bật SDK

- SDK gửi dữ liệu **tự động lúc nào**, kể cả trước khi người chơi đồng ý?
- Loại dữ liệu nào tự thu: device ID, IP, thread info, breadcrumbs, screenshots?
- Dữ liệu được truyền tới quốc gia/vùng nào, bên xử lý là ai và retention bao lâu?
- Có nút tắt thu thập, xóa dữ liệu, xóa cache và đáp ứng yêu cầu người dùng không?
- SDK có phù hợp chính sách của storefront/nền tảng và quy định áp dụng không?
- Có thể tách analytics tùy chọn khỏi crash diagnostics cần thiết, theo chính sách sản phẩm không?
- Cách upload symbols có an toàn, đúng build và đúng project không?

**Không giả định một SDK “chỉ thu lỗi” thì không chứa dữ liệu cá nhân.** Stack trace, message hoặc custom attributes có thể vô tình nhúng token, URL và ID người dùng.

## 8. Ví dụ C#: bộ ghi breadcrumb có schema cố định và dung lượng giới hạn

Mục tiêu của ví dụ là tạo **dấu vết kỹ thuật an toàn hơn log tự do**:

- Chỉ nhận **mã sự kiện kiểu enum** và một giá trị số có ngữ nghĩa đã quy định.
- Không chấp nhận message, stack trace, tên người chơi, đường dẫn hoặc JSON save từ caller.
- Giữ tối đa **64 event** trong bộ nhớ.
- Tạo **session ID ngẫu nhiên**, không dùng thiết bị hay account ID.
- Xuất file JSON **khi người kiểm thử/người chơi chủ động yêu cầu**; không upload tự động.
- Báo thất bại export mà không đánh dấu “đã gửi” khi chưa có server.

Tạo `SafeDiagnosticTrail.cs`:

```csharp
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using UnityEngine;

public sealed class SafeDiagnosticTrail : MonoBehaviour
{
    public enum Code
    {
        SessionStarted,
        SceneLoadStarted,
        SceneLoadFailed,
        LocalSaveSucceeded,
        LocalSaveFailed,
        CloudRetryScheduled,
        RecoveryScreenShown
    }

    [Serializable]
    private sealed class EventRecord
    {
        public string code;
        public string occurredAtUtc;
        public int metric;
        public int sequence;
    }

    [Serializable]
    private sealed class Report
    {
        public int schemaVersion = 1;
        public string sessionId;
        public string appVersion;
        public string unityVersion;
        public string platform;
        public string generatedAtUtc;
        public List<EventRecord> events;
    }

    private const int Capacity = 64;

    private readonly Queue<EventRecord> recent =
        new Queue<EventRecord>(Capacity);

    private string sessionId;
    private int sequence;

    private void Awake()
    {
        sessionId = Guid.NewGuid().ToString("N");
        Record(Code.SessionStarted);
    }

    public void Record(Code code, int metric = 0)
    {
        // Chỉ dùng metric là số không định danh
        // và được quy ước theo từng event code.
        if (!Enum.IsDefined(typeof(Code), code))
            return;

        if (recent.Count == Capacity)
            recent.Dequeue();

        recent.Enqueue(new EventRecord
        {
            code = code.ToString(),
            occurredAtUtc =
                DateTime.UtcNow.ToString("o"),
            metric = metric,
            sequence = ++sequence
        });
    }

    [ContextMenu("Diagnostics/Export Local Report")]
    public void ExportForSupport()
    {
        if (string.IsNullOrEmpty(sessionId))
            return;

        Report report = new Report
        {
            sessionId = sessionId,
            appVersion = Application.version,
            unityVersion = Application.unityVersion,
            platform = Application.platform.ToString(),
            generatedAtUtc =
                DateTime.UtcNow.ToString("o"),
            events = new List<EventRecord>(recent)
        };

        try
        {
            string directory = Path.Combine(
                Application.persistentDataPath,
                "support-diagnostics");

            Directory.CreateDirectory(directory);

            // Không nhận tên file hoặc đường dẫn từ user input.
            string filename =
                "diag-" + sessionId + ".json";

            string path = Path.Combine(
                directory, filename);

            string json =
                JsonUtility.ToJson(report, true);

            File.WriteAllText(
                path, json, new UTF8Encoding(false));

            Debug.Log(
                "[DIAG] Local report exported. " +
                "Review/redact before sharing.", this);
        }
        catch (Exception ex)
        {
            // Không ghi nội dung path, token hoặc
            // raw exception message vào telemetry.
            Debug.LogWarning(
                "[DIAG] Local export failed: " +
                ex.GetType().Name, this);
        }
    }

    public void ClearMemory()
    {
        recent.Clear();
    }
}
```

### Cách đưa vào scene

1. Tạo GameObject `DiagnosticsRoot`, gắn `SafeDiagnosticTrail`. Giữ **một instance** có owner rõ ràng; nếu muốn qua scene, đặt dưới bootstrap/manager có lifecycle phù hợp.
2. Khi bắt đầu chuyển scene, gọi `trail.Record(SafeDiagnosticTrail.Code.SceneLoadStarted)`.
3. Khi load trả lỗi đã được xử lý, gọi `trail.Record(SafeDiagnosticTrail.Code.SceneLoadFailed, 1)` với **metric=1** là mã lý do đã được quy ước, không phải ID người chơi.
4. Khi local save hoàn tất, ghi `LocalSaveSucceeded` và giá trị metric như **thời gian theo mili giây đã làm tròn** nếu schema của sản phẩm quy định vậy.
5. Trong Editor/QA, chọn menu context **Diagnostics/Export Local Report**. Với sản phẩm thực, chỉ gọi từ một nút **Xuất dữ liệu chẩn đoán** sau thông báo/đồng ý phù hợp.
6. Mở file JSON trong vùng lưu của ứng dụng, xem các event và **kiểm tra/redact trước khi chia sẻ**. Không gửi file tự động từ script.

### Vì sao ví dụ không tự gọi Debug.Log cho mọi event?

Vì đó là **hai kênh phục vụ mục đích khác nhau**:

- `Record` ghi dấu vết có cấu trúc, giới hạn dung lượng và không phụ thuộc Console.
- `Debug.Log` hữu ích lúc gỡ lỗi Editor nhưng có thể tạo dữ liệu lớn và chứa message tự do.

Mẫu này **không tự thu stack trace, log native hoặc crash report**, vì những thông tin đó cần công cụ riêng ở mục 6–7.

### Giới hạn kỹ thuật quan trọng

- `DateTime.UtcNow` chịu đồng hồ thiết bị; `sequence` hỗ trợ thứ tự event trong **một phiên**, không so sánh thứ tự giữa hai thiết bị.
- `Guid.NewGuid()` là session ID tạm thời, không tự cho phép nhận diện tài khoản.
- `Queue<>` không thread-safe. Script giả định `Record` được gọi trên **main thread**; nếu event đến từ background thread, phải dispatch/synchronize đúng cách.
- JSON chỉ được tạo khi bấm export. Nếu **crash trước đó**, queue trong RAM có thể mất; cần thêm chiến lược persist breadcrumbs tại mốc quan trọng hoặc crash SDK phù hợp.
- `File.WriteAllText` là ví dụ xuất file dễ hiểu, **không phải quy trình lưu atomic**. Một bản crash recovery cần temp file, backup, flush/rename phù hợp nền tảng và thử nghiệm thực tế.
- Script không dọn các báo cáo từ các session cũ; game thật cần chính sách **quota, retention và xóa**. Không để thư mục diagnostic tăng vô hạn.
- Report chỉ chứa mã sự kiện, nhưng việc gửi nó cho bên khác vẫn cần thông tin về mục đích sử dụng, quyền riêng tư và chính sách xử lý phù hợp.

**Không lưu `Application.persistentDataPath` hoặc nội dung stack trace tùy ý thành một field report** chỉ vì path thuận tiện để debug. Các đường dẫn có thể chứa username hoặc cấu trúc thư mục nhạy cảm trên một số nền tảng.

## 9. Ví dụ riêng cho QA: bắt một số Error/Exception từ Unity

Trong lúc điều tra nội bộ, bạn có thể muốn giữ cả message và managed stack của lỗi gần nhất. Điều này **nhạy cảm hơn** breadcrumb enum và phù hợp hơn trong **Editor/Development Build**.

Tạo `QaErrorCapture.cs`:

```csharp
#if UNITY_EDITOR || DEVELOPMENT_BUILD

using System.Collections.Generic;
using UnityEngine;

public sealed class QaErrorCapture : MonoBehaviour
{
    private const int MaxRecords = 16;
    private readonly Queue<string> recentErrors =
        new Queue<string>(MaxRecords);

    private void OnEnable()
    {
        Application.logMessageReceived += HandleLog;
    }

    private void OnDisable()
    {
        Application.logMessageReceived -= HandleLog;
    }

    private void HandleLog(
        string condition, string stackTrace, LogType type)
    {
        if (type != LogType.Error &&
            type != LogType.Exception &&
            type != LogType.Assert)
            return;

        if (recentErrors.Count == MaxRecords)
            recentErrors.Dequeue();

        // Chỉ lưu RAM cho QA. Không tự export/upload.
        string message = condition ?? string.Empty;
        string stack = stackTrace ?? string.Empty;

        if (message.Length > 256)
            message = message.Substring(0, 256);

        if (stack.Length > 2048)
            stack = stack.Substring(0, 2048);

        recentErrors.Enqueue(
            type + ": " + message + "\n" + stack);

        // Không Debug.Log trong callback này,
        // tránh tự tạo vòng log đệ quy.
    }

    public int ErrorCount
    {
        get { return recentErrors.Count; }
    }
}

#endif
```

### Phải hiểu đúng giới hạn

- `Application.logMessageReceived` cung cấp callback log trên **main thread**. Nếu cần cả log từ nhiều thread, Unity có `Application.logMessageReceivedThreaded`, nhưng callback đó có thể chạy đồng thời; **không** dùng nguyên `Queue<>` và gọi API Unity không thread-safe trong handler của nó.
- `ErrorCount` chỉ đếm **số record còn giữ**, không phải tổng số lỗi đã xảy ra; giới hạn `16` sẽ bỏ bản cũ.
- Cắt chuỗi ở 256/2048 ký tự **không loại bỏ PII**. Dù code chỉ biên dịch trong Editor/Development Build, log QA vẫn phải được bảo vệ.
- Script này không tạo crash dump, không thay native crash handler và không đảm bảo callback được gọi khi process bị kill.
- Đừng gắn script này lên nhiều GameObject rồi cho mỗi instance thu cùng log; sẽ tốn bộ nhớ và làm số liệu dễ nhầm.

Để kiểm tra, tạo một lỗi `NullReferenceException` có kiểm soát trong scene test hoặc gọi `Debug.LogError("[TEST-ERR]...")`. Kết quả `ErrorCount` tăng không chứng minh rằng toàn bộ crash native đều đã được thu.

## 10. Dung lượng, sampling, deduplication và rate limiting

Một hệ thu dữ liệu có thể làm hỏng hiệu năng nếu ghi quá nhiều, đặc biệt trên điện thoại dung lượng lưu trữ nhỏ hoặc mạng yếu.

### Giới hạn theo lớp

| Lớp | Chính sách thử nghiệm minh họa | Mục đích |
| --- | --- | --- |
| **Trong RAM** | 64 breadcrumbs/session | Không tăng bộ nhớ vô hạn |
| **File local** | Ví dụ tối đa 5 report, mỗi file không quá 1 MiB | Tránh đầy `persistentDataPath` |
| **Sự kiện lặp** | Gộp theo code/reason trong cửa sổ 60 giây | Tránh spam 60 lần/giây |
| **Upload** | Chỉ khi được phép, ưu tiên Wi-Fi hoặc quy tắc sản phẩm | Kiểm soát data/battery/network |
| **Retry** | Exponential backoff + jitter, giới hạn số lần | Không tạo bão request |
| **Retention server** | Ví dụ 7 ngày cho log thô, lâu hơn cho tổng hợp đã giảm nhận diện nếu phù hợp | Giảm tồn dư dữ liệu |

**Đây là giá trị giả định để xây lab, không phải mặc định của Unity hay yêu cầu pháp lý chung.** Độ dài retention thực tế phụ thuộc mục đích, hạ tầng, quy định và chính sách sản phẩm.

### Ví dụ tính hạn mức

Giả sử một breadcrumb trung bình **200 byte khi đã serialize** và có **64 record**:

\[
64\times200=12\,800\ \text{byte}
\approx12.5\ \text{KiB}
\]

Đây là **kích thước JSON ước lượng**, chưa tính metadata/report format, allocation runtime hay UTF-8 biến thiên theo ký tự. Nếu mỗi file cho phép tối đa **1 MiB** và giữ **5 file**, hạn mức nội dung danh nghĩa là **5 MiB**, chưa tính filesystem overhead. Một số liệu thực phải đo trên file JSON sinh ra và trên device.

### Sampling khác deduplication

- **Sampling:** chỉ lấy một tỷ lệ phiên/sự kiện để giảm tải. Không lấy mẫu một loại lỗi hiếm mà nhóm đang cần điều tra nếu không có lý do rõ.
- **Deduplication:** nhiều lần cùng một lỗi được gộp theo **fingerprint** có ý nghĩa; vẫn giữ số lần và thời gian đầu/cuối.
- **Rate limiting:** ngăn producer/client/server tạo hoặc nhận quá nhiều event trong khoảng ngắn.
- **Batching:** gửi nhiều event trong một request để giảm overhead network.

Ví dụ một error xuất hiện 600 lần trong 10 giây có thể được báo thành **một nhóm**, với `count=600` và `firstSeen/lastSeen`, thay vì 600 uploads. Nhưng nếu message thay đổi chỉ vì số HP hoặc vị trí, đừng dùng toàn bộ message raw làm fingerprint; cần code/stack đã chuẩn hóa.

## 11. Xây pipeline gửi report an toàn

Một hệ thống production có thể dùng workflow:

```text
Unity runtime
  ├── Structured events/breadcrumbs
  ├── Platform crash reporter
  └── QA/support manual export
          │
          ▼
    Local bounded queue
    + consent/privacy policy
          │
          ▼
    Upload worker
    - network/auth checks
    - backoff + jitter
    - idempotency
    - batch limits
          │
          ▼
    Ingestion service
    - schema validation
    - rate limits / auth
    - field allowlist
    - size limits
    - PII filtering
          │
          ▼
    Restricted crash/log storage
          │
          ▼
    Symbolication + grouping + triage
          │
          ▼
    Fix / regression / retention deletion
```

### Thời điểm upload

- Không upload tự động **raw Player.log** chỉ vì file tồn tại.
- Nếu người chơi tắt chẩn đoán tùy chọn, worker không gửi những dữ liệu thuộc phạm vi đã tắt; chính sách với crash diagnostics thiết yếu cần được trình bày rõ theo sản phẩm.
- Nếu ứng dụng offline, giữ một queue **có giới hạn**, hoặc chỉ giữ local theo policy; không lặp request mỗi frame.
- Khi OS chuyển app xuống background, **không hứa** upload sẽ hoàn tất trước khi process bị suspend.
- Khi gửi thành công, chỉ xóa bản local sau **xác nhận server** nếu hệ thống yêu cầu bảo đảm giao nhận.

### Timeout sau khi server nhận dữ liệu

Một request có thể timeout **sau khi server đã nhận batch**, nên retry có thể tạo bản sao. Dùng `reportId`/`operationId` làm **idempotency key**, server kiểm tra trùng và trả trạng thái phù hợp. Một retry không nên sinh ID mới cho cùng report.

### Cảnh giác upload lỗi mạng

Phân biệt:

- Mất mạng/timeout/5xx: có thể retry với backoff.
- 401/403: xác thực/quyền truy cập, không spam retry như lỗi tạm thời.
- 413 Payload Too Large: cần giảm kích thước report, không retry nguyên payload.
- 400 Schema Invalid: lỗi client/schema, cần sửa version.
- 429 Too Many Requests: tôn trọng rate limit và thời gian retry khi backend cung cấp.

**Telemetry không được làm kẹt gameplay.** Không dùng HTTP đồng bộ chặn main thread trước khi cho player vào scene hoặc khi `OnApplicationQuit` đang kết thúc.

## 12. Quyền riêng tư, consent và khả năng xóa dữ liệu

Log có thể chứa dữ liệu nhạy cảm một cách **gián tiếp**:

- Exception message có URL chứa access token hoặc query account ID.
- Stack/OS report có đường dẫn thư mục chứa tên người dùng.
- Crash SDK có thể thu device identifiers, IP hoặc thông tin plugin.
- Một `Debug.Log(saveJson)` có thể chứa vị trí, inventory hoặc nội dung chơi của người dùng.
- Ảnh chụp màn hình đính kèm có thể chứa chat, tên hoặc thông tin riêng tư.

### Data minimization theo mục đích

| Nhu cầu điều tra | Dữ liệu nên ưu tiên | Tránh thu |
| --- | --- | --- |
| Crash khi load scene | Build, scene code, reason, stack | Toàn bộ save, tên nhân vật |
| Lỗi asset import trên Android | GPU/graphics API theo mức cần thiết, asset code, backend | ID thiết bị định danh lâu dài nếu không cần |
| Sync failure | Error category, retry count, operation ID ngẫu nhiên | Access token, raw response chứa PII |
| Lỗi gameplay balance | Aggregate counter/seed test nếu phù hợp | Replay chi tiết của người chơi mặc định |
| Hiệu năng VFX | Frame time, quality tier, nhóm thiết bị | Danh bạ, vị trí chính xác |
| Support ticket tự nguyện | Report preview đã lọc, ID ticket | Tự upload file cá nhân ngoài phạm vi game |

**Redaction là cả quá trình**, không phải một hàm `Replace("password", "***")`. Token/PII có thể nằm ở nhiều key và định dạng khác nhau. Dùng **allowlist schema trước**, rồi lọc/masking dữ liệu còn lại, kiểm tra bằng test và review.

### Consent và điều khiển cho người dùng

Tùy chính sách và quy định áp dụng, UI có thể cần:

1. Giải thích loại dữ liệu, mục đích và thời hạn lưu.
2. Cho người chơi bật/tắt **diagnostic uploads tùy chọn** độc lập với thao tác gameplay.
3. Cho xem/duyệt nội dung trước khi **xuất hoặc gửi thủ công**.
4. Cung cấp cách xóa report local/đề nghị xóa server theo chính sách dịch vụ.
5. Ghi nhận lựa chọn mà không tự biến dữ liệu analytics thành điều kiện để chơi.

Không đưa ra khẳng định pháp lý chung rằng “mọi crash report luôn cần cùng một loại consent”. Điều đó phụ thuộc nền tảng, nơi cung cấp sản phẩm và mục đích xử lý. **Kỹ sư phải phối hợp với nhóm sản phẩm/pháp lý/quyền riêng tư** trước khi bật telemetry cho người dùng thật.

### Bảo mật lưu trữ và truy cập

- Dùng kết nối bảo mật (ví dụ TLS) và xác thực phù hợp cho upload.
- Giới hạn quyền truy cập vào report raw; không để mọi nhà phát triển tải log tất cả người chơi khi không cần.
- Có audit log cho thao tác truy cập/xóa nhạy cảm.
- Không nhúng API secret quản trị trong build Unity.
- Tự động xóa theo retention và thực hiện yêu cầu xóa ở các kho liên quan, bao gồm cache/backup theo quy trình.
- Không đưa symbol artifacts hoặc access token vào cùng bundle report công khai.

## 13. Symbolication, grouping và phân loại mức ưu tiên

Một dashboard không hữu ích nếu mọi crash của mọi build được gộp thành “UnityPlayer.dll crashed”.

### Quản lý symbol theo build

Mỗi lần phát hành cần liên kết:

```text
Build ID: android-release-152
Source revision: <commit-id trong hệ build>
Unity version: <phiên bản project>
Scripting backend: IL2CPP
Architecture: arm64
Build artifacts: APK/AAB (hash)
Symbols: arm64-native-symbols của đúng build
Privacy policy: diagnostic schema version
```

Đây là các **trường mô tả**, không phải giá trị của dự án đang dùng. Khi report chỉ chứa địa chỉ `0x...`, hệ symbolication phải dùng **đúng binary và symbols** trước khi suy ra hàm.

**Các mã hash và build ID phải ổn định** để có thể trả lời “lỗi xảy ra ở bản nào”. Đừng dùng nhãn “latest” làm build ID vì nó thay đổi theo thời gian.

### Fingerprint lỗi

Một fingerprint có thể dựa trên:

- Exception/signal type.
- Một số top frames **đã symbolicate** thuộc dự án.
- Module/plugin có liên quan.
- Event/error code ổn định.
- Platform/backend nếu nguyên nhân có thể khác theo môi trường.

**Không fingerprint chỉ theo toàn bộ raw stack text:** địa chỉ native, line numbers và phần đường dẫn thay đổi giữa build có thể làm cùng một lỗi bị tách thành nhiều nhóm. Cũng không gộp quá mức chỉ theo `NullReferenceException` vì nhiều nguyên nhân khác nhau có thể ném cùng loại exception.

### Mức ưu tiên

| Tiêu chí | Câu hỏi cần trả lời |
| --- | --- |
| **Tác động** | Crash mất tiến trình, softlock, mất âm thanh, lỗi trang trí? |
| **Tần suất** | Số sessions/thiết bị ảnh hưởng, không chỉ số dòng log |
| **Độ mới** | Xuất hiện từ build nào, có hồi quy không? |
| **Khả năng tái hiện** | Có test/repro scene cụ thể không? |
| **Tính lan rộng** | Chỉ một GPU/OS hay nhiều nền tảng? |
| **Rủi ro dữ liệu** | Có thể mất save hoặc rò dữ liệu không? |
| **Khả năng khắc phục** | Có workaround/fallback hay cần hotfix? |

Nếu một lỗi lặp 500 lần trong **một session**, không nên báo “500 người chơi bị crash”. Đếm **crash events, affected sessions, affected users (nếu được phép), total sessions và build cohorts** riêng biệt.

## 14. Lập bug report và kết nối với quy trình sửa lỗi

Khi nhóm QA xác nhận một sự cố, cần một bộ thông tin tối thiểu có thể làm việc được.

### Mẫu báo cáo kỹ thuật

```text
BUG ID: DIAG-EXAMPLE-014
Summary: App thoát khi chuyển từ Menu sang Arena
Build ID: android-qa-152
Platform: Android / arm64 / IL2CPP
Device cohort: Mobile-mid (không cần device ID)
Repro steps:
  1. Khởi động ứng dụng với save test.
  2. Vào Menu -> Continue.
  3. Chuyển scene Arena.
Expected: Arena tải và hiện player.
Actual: App thoát trong lúc loading.
First useful breadcrumb: SCENE_LOAD_FAILED
Crash report: native signal / unsymbolicated
Artifacts: redacted logcat + matching symbols request
Frequency: 3/10 lần trong test điều kiện này
Privacy review: raw tokens/paths đã được loại bỏ
Hypothesis: chưa kết luận, cần symbolicate và test A/B
```

**Không nhầm “3/10 lượt tái hiện nội bộ” với crash rate của toàn bộ người chơi.** Đây chỉ là số liệu cho một kịch bản và thiết bị thử cụ thể.

### Tách dữ liệu và giả thuyết

- **Đã xác nhận:** build, số lần tái hiện, vị trí scene transition, signal/crash report.
- **Giả thuyết:** một asset load/scene callback hay plugin native có liên quan.
- **Thử nghiệm tiếp theo:** symbolicate đúng build, tắt một plugin trong bản QA, chụp log trước–sau.

Khi sửa, liên kết bug ID với commit/test/build mới. Chỉ đóng lỗi khi đã chứng minh điều kiện **repro không còn xảy ra** và chức năng gameplay liên quan hoạt động đúng.

## 15. Quy trình triển khai từng bước cho một dự án GAME_UNITY

### Bước 1 — Chọn phạm vi thu thập

Trả lời: dữ liệu nào cần để sửa crash/load/save/performance? Hệ nào là debug-only, hệ nào có thể vận hành trong Release theo chính sách?

### Bước 2 — Định nghĩa schema

Tạo danh mục event code, metric và đơn vị có ý nghĩa. Ví dụ `LocalSaveSucceeded(metric=42)` = 42 ms theo hợp đồng. **Không** để cùng field metric lúc thì là save size, lúc lại là account ID.

### Bước 3 — Gắn build metadata

Tạo build ID từ pipeline build, liên kết source revision và symbols. Nếu không có pipeline tự động, ít nhất ghi một định danh build rõ trong gói QA và báo cáo.

### Bước 4 — Instrument ranh giới quan trọng

Gắn sự kiện tại những bước như:

- Bắt đầu/kết thúc scene loading.
- Kết quả asset load.
- Checkpoint save local thành công/thất bại.
- Cloud retry/failed authentication theo error category.
- Thay đổi graphics settings cần khởi tạo lại renderer.
- Hiển thị Recovery UI sau phiên trước lỗi.

Không đặt `Record` trong `Update` của mỗi enemy.

### Bước 5 — Bảo đảm bộ đệm có giới hạn

Dùng ring buffer và hạn mức file. Khi cần breadcrumb còn sau crash, persist có chọn lọc **trước thời điểm rủi ro**, không đợi crash callback. Test kill app khi đang ghi file.

### Bước 6 — Chọn nguồn crash native

Với desktop/mobile, tích hợp báo cáo hệ điều hành hoặc crash SDK được duyệt, giữ symbols theo bản build. Xác minh một crash test cô lập có đủ thông tin để symbolicate.

### Bước 7 — Thiết kế export/upload

Có UX và chính sách phù hợp để gửi, retry/backoff, quota, xử lý lỗi 413/429, idempotency và xác nhận server. Không dùng gameplay main thread làm uploader đồng bộ.

### Bước 8 — Privacy review

Test dữ liệu không có token, account identifiers, raw save payload hoặc nội dung chat. Kiểm tra quyền truy cập backend, retention, cơ chế xóa và mô tả trong sản phẩm.

### Bước 9 — Chạy thử trên device

Dùng Editor + Development Build để điều tra kỹ thuật; cuối cùng xác minh chính sách log trong Release và tiêu thụ RAM/CPU/network trên thiết bị đích.

### Bước 10 — Duy trì vận hành

Định kỳ xem top crash theo build, lỗi tái phát, volume report, chi phí ingest và hiệu quả symbolication. Khi đổi schema hoặc dịch vụ, kiểm tra migration, hợp đồng dữ liệu và quyền riêng tư trước khi phát hành.

## 16. Ma trận kiểm thử hệ quản lý chẩn đoán

Tạo scene `DiagnosticLab` với `SafeDiagnosticTrail` và, trong bản QA, `QaErrorCapture`. Các phép thử có gửi mạng phải dùng **server thử nghiệm** và không chứa dữ liệu người chơi thật.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| **DG-01** | Ghi `SceneLoadStarted` và `SceneLoadFailed` | Có mã event và thứ tự tăng dần |
| **DG-02** | Ghi 100 breadcrumbs | Queue giữ tối đa 64 event |
| **DG-03** | Tạo session mới | Session ID mới, không phụ thuộc account/device |
| **DG-04** | Xuất report thủ công | Tạo JSON hợp schema trong `persistentDataPath` |
| **DG-05** | Không bấm export | Không có thao tác upload hoặc xuất mới tự động |
| **DG-06** | Lỗi file write/thiếu quyền | Catch báo loại lỗi, game vẫn tiếp tục nếu phù hợp |
| **DG-07** | QA script bật/tắt nhiều lần | Không giữ subscription log nhân đôi |
| **DG-08** | Ghi hơn 16 Error/Exception ở QA | Buffer QA giữ tối đa 16 records |
| **DG-09** | Native crash test trong môi trường cô lập | Thu OS report; không kỳ vọng C# callback luôn chạy |
| **DG-10** | Android native crash test có kiểm soát | Có Logcat/tombstone và symbols arm64 đúng build |
| **DG-11** | iOS crash test trên thiết bị mục tiêu | Có crash report/dSYM đúng UUID |
| **DG-12** | Dev vs Release cùng kịch bản | Hiểu chênh lệch log/stack/performance |
| **DG-13** | Mất mạng khi upload | Queue được xử lý theo giới hạn/retry, không block gameplay |
| **DG-14** | Timeout sau khi server đã ingest | Retry cùng reportId không tạo bản trùng |
| **DG-15** | Payload vượt quota/HTTP 413 | Giảm kích thước/báo lỗi, không retry nguyên payload |
| **DG-16** | Có lỗi lặp 600 lần/10 giây | Dedup/rate limit nhưng vẫn giữ count quan trọng |
| **DG-17** | Log có token/query PII trong môi trường test | Không đưa raw log lên cloud, redaction kiểm chứng |
| **DG-18** | Người chơi tắt chẩn đoán tùy chọn | Không gửi dữ liệu thuộc phạm vi đã tắt |
| **DG-19** | Xóa report local/retention hết hạn | Dữ liệu được dọn theo chính sách có thể kiểm chứng |
| **DG-20** | Build trên thiết bị đích | Crash diagnostics, quota và chi phí CPU/RAM/network đạt yêu cầu |

**DG-09–DG-11** chỉ tiến hành trong **môi trường QA cô lập, có quyền và quy trình an toàn**, không cố gây crash trên máy người dùng. Nếu không có thiết bị, SDK hay backend phù hợp, ghi **Chưa kiểm chứng/N/A kèm lý do**, không tự đánh dấu PASS.

## 17. Bài tập tổng hợp: quản lý một sự cố chuyển scene

**Bối cảnh:** game arena trong **GAME_UNITY** có scene Menu và Arena. Một nhóm QA thử bản `android-qa-152` trên Android/arm64/IL2CPP. Trong 10 lượt chuyển Menu → Arena ở điều kiện thử cố định, ứng dụng thoát **3 lần**. Log do instrumentation tạo ra cho một lần thất bại:

```text
12:03:10.125 SESSION_STARTED          session=QA-S01
12:03:10.330 SCENE_LOAD_STARTED       scene=arena-02
12:03:11.907 SCENE_LOAD_FAILED        reason=ASSET_MISSING
12:03:11.925 [app exits]
```

Nguồn crash native chỉ hiển thị một số địa chỉ trong module và chưa được symbolicate. Hai nhóm kỹ thuật đang tranh luận: nhóm A nói “asset bị thiếu gây crash”, nhóm B nói “plugin native gây crash”. Chưa có đủ bằng chứng để khẳng định cả hai.

**Giả định quản lý dữ liệu cho lab:** tối đa 64 breadcrumb trong RAM, 200 byte trung bình/event khi serialize; export JSON thủ công; giới hạn tối đa 5 file × 1 MiB ở local; không tự upload; không có thông tin account/token trong event payload.

### Đề bài

1. Phân biệt **sự kiện đã xác nhận** với **giả thuyết** trong ba dòng log.
2. Xác định ít nhất bốn metadata cần thêm để kết nối crash report với đúng bản build.
3. Chạy `SafeDiagnosticTrail`, ghi hơn 64 event rồi xuất report; mô tả vì sao file chỉ giữ các event gần nhất.
4. Tính dung lượng thô ước lượng của 64 event, mỗi event 200 byte.
5. Với 5 file × 1 MiB, tính tổng hạn mức nội dung danh nghĩa theo MiB; nêu hai khoản overhead chưa tính.
6. Giải thích vì sao `Application.logMessageReceived` hoặc bộ nhớ Queue không bảo đảm lưu được crash cuối.
7. Thiết kế một lần export gửi support có bước **preview/redaction**; không đưa PlayerPrefs cloud token vào report.
8. Mô tả cách lấy Logcat của Android và vì sao không được chỉ lọc tag Unity khi nghi ngờ native crash.
9. Giải thích cách dùng **symbols đúng build/ABI** để symbolicate stack thay vì suy đoán từ địa chỉ.
10. Nếu hệ báo lỗi 600 lần trong 10 giây, đề xuất cách dedup mà vẫn giữ firstSeen, lastSeen và count.
11. Đặt một **thử nghiệm A/B** để phân biệt asset failure và plugin crash mà không đổi đồng thời nhiều biến.
12. Lập báo cáo bug có build ID, test conditions, 3/10 nội bộ, expected/actual, log và kế hoạch regression. Không gọi 3/10 là crash rate của tất cả người chơi.
13. Chạy DG-01 đến DG-20 theo khả năng môi trường; ghi rõ những ca chưa triển khai backend/crash SDK là **chưa kiểm chứng**.

### Tự đối chiếu

**A. Điều gì đã biết chắc?**

Ba lần app thoát trong 10 lượt test nội bộ; một lần có `SCENE_LOAD_STARTED`, rồi `SCENE_LOAD_FAILED/ASSET_MISSING` trước khi app thoát; native report chưa symbolicate. **Chưa đủ bằng chứng** để nói asset failure hay plugin là nguyên nhân crash gốc.

**B. Cần metadata nào?**

Tối thiểu build ID, source revision, Unity version, IL2CPP/backend, ABI/architecture, OS/device cohort, native symbol artifacts và phiên bản plugin liên quan. Điều quyết định để giải địa chỉ là **symbols khớp binary**.

**C. Ước lượng 64 breadcrumb × 200 byte?**

\[
64\times200=12\,800\ \text{byte}
=12.5\ \text{KiB}
\]

Chưa tính metadata JSON, ký tự UTF-8 thực tế, object allocations và hệ thống file.

**D. Hạn mức file danh nghĩa?**

`5 × 1 MiB = 5 MiB` cho nội dung files theo chính sách giả định; metadata/filesystem overhead hoặc file đang ghi dở có thể làm lượng dùng thực tế cao hơn.

**E. Vì sao log thời gian chưa chứng minh nguyên nhân?**

Sự kiện `ASSET_MISSING` có thể dẫn tới path xử lý lỗi, nhưng cũng có thể crash xảy ra vì một plugin/đường code độc lập hoặc do việc xử lý fallback sai. Cần source stack, repro và thử thay **một yếu tố mỗi lượt**.

**F. Làm sao giảm 600 lỗi trùng trong 10 giây?**

Nhóm theo fingerprint ổn định như error code + một số top frames đã chuẩn hóa; giữ `count=600`, `firstSeen`, `lastSeen`, build ID. Không upload 600 bản full stack nếu quota không cho phép.

**G. Vì sao không gửi thẳng raw Player.log?**

Raw log có thể chứa token, URL có query nhạy cảm, tên người dùng trong path hoặc nội dung save. Cần schema allowlist, redaction, xem trước và chính sách chia sẻ.

**H. Khi nào có thể nói đã sửa được lỗi?**

Khi nguyên nhân được xác minh bằng bằng chứng tương ứng, bản vá có regression test trên bản build/thiết bị liên quan, và crash không tái hiện trong điều kiện test đủ hữu ích. **Sự vắng mặt của một dòng Error** không tự chứng minh bug đã hết.

## 18. Ghi nhớ

- **Log, breadcrumb, exception, native crash và performance telemetry** bổ sung cho nhau, không thay thế nhau.
- **Bắt đầu từ mục đích điều tra**, không từ ý định thu “mọi thứ có thể”.
- **Mã sự kiện ổn định, build ID, session ID và correlation ID** giúp nối các mảnh bằng chứng.
- **Managed exception và native crash/ANR** cần pipeline khác nhau; IL2CPP/native symbols phải khớp binary.
- **Dữ liệu trong RAM có thể mất khi process chết**; muốn phục hồi sau crash cần đường persist/crash reporter có chủ đích.
- **Quota, dedup, sampling và backoff** giúp giảm tác động tới CPU, bộ nhớ, pin, network và server.
- **Data minimization, consent, redaction, retention và quyền xóa** là một phần của thiết kế kỹ thuật, không phải bước trang trí cuối cùng.
- **Không nhầm số dòng log với số người gặp crash**; cần session/build cohort và metric có định nghĩa.
- **Bản vá hoàn tất khi có chứng cứ**: symbolication đúng, bước tái hiện, test A/B và regression trên thiết bị đích.

Câu hỏi cốt lõi của một hệ chẩn đoán tốt là: **“Dữ liệu ít nhất nào giúp tái hiện, phân loại và sửa sự cố, ai được phép sử dụng dữ liệu ấy, và sau bao lâu phải xóa?”** Giải được cả ba câu hỏi đó giúp **GAME_UNITY** xử lý log, crash report và telemetry hiệu quả mà vẫn bảo vệ người chơi và hiệu năng của trò chơi đã phát hành.
