# Theo dõi crash, lỗi tải, hiệu năng và hành vi trên thiết bị thực tế

Một game Unity có thể chạy trơn tru trên máy lập trình viên nhưng sau phát hành lại gặp **crash** trên một dòng Android nhất định, **màn hình tải vô hạn** ở mạng di động yếu, **frame time tăng đột biến** sau vài phút chơi hoặc **người chơi rời bỏ hướng dẫn** ở một bước cụ thể. Các lỗi này không thể giải quyết chỉ bằng một ảnh chụp FPS trong Unity Editor. Nhóm cần biết **bản build nào**, **thiết bị nào**, **lúc nào**, **đang tải nội dung gì**, **phiên chơi tiến đến đâu**, và **bằng chứng nào đủ để ra quyết định hotfix/rollback**.

Bài thuộc chương **Phát hành và vận hành** của **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức Scene/GameObject/Prefab, lập trình C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Nội dung tập trung vào một quy trình **observability sau phát hành** kết hợp crash/ANR reports, lỗi tải Addressables, frame-time/memory metrics và **hành vi gameplay** có quy tắc quyền riêng tư.

**Phạm vi và lưu ý:** API Unity/Analytics/Diagnostics và quy tắc cửa hàng thay đổi theo Editor, package, nền tảng và ngày phát hành. Mã trong bài là **harness minh họa có thể điều chỉnh trong Unity project**, không phải bằng chứng đã thử trên mọi máy và không thay crash/analytics SDK chính thức. Những **ngưỡng cảnh báo ví dụ** dưới đây do bài thực hành đặt, **không phải chuẩn mặc định của Unity/Google/Apple**.

> **Nguyên tắc vận hành:** “Không có báo cáo crash” **không đồng nghĩa** “game không crash”; một thiết bị có thể không có mạng, người chơi chưa đủ điều kiện telemetry, app bị OS kill hoặc symbol bị thiếu. Mọi kết luận phải nêu **mẫu đo, tỷ lệ bao phủ, build, thiết bị và thời gian**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **native crash**, **managed exception**, **ANR/hang**, **lỗi tải tài nguyên** và **giật/khựng hình**.
2. Tạo hợp đồng dữ liệu **build ID, content/catalog version, platform, device tier, scene, correlation ID, event schema version** để đối chiếu báo cáo.
3. Thiết lập **Unity Diagnostics** theo phiên bản: Cloud Diagnostics cũ đang deprecate; Unity 6.2+ có Developer Data/Diagnostics, các mức mặc định khác nhau.
4. Hiểu **symbolication** (native symbols, Android symbols, iOS dSYM) và tại sao cần giữ symbols khớp **đúng build**.
5. Theo dõi **load-start/load-success/load-failure/retry/recover**, xử lý `AsyncOperationHandle` và giải phóng tài nguyên đúng cách.
6. Đo **p50/p95/p99 frame time**, memory và hiệu năng trên **Player build thực**, không suy CPU bottleneck từ FPS một lần.
7. Định nghĩa sự kiện hành vi theo **allowlist**, biết tính **funnel**, phân biệt user/session/attempt và chống đếm trùng.
8. Bảo vệ dữ liệu người chơi: **privacy notice, consent theo mục đích, retention, sampling, không gửi PII/token** trong telemetry.
9. Đọc bảng điều khiển theo **version, device/OS, graphics API, region, content version** và đặt cảnh báo có mẫu số đúng.
10. Dùng quy trình **canary rollout, triage, reproduce, hotfix, rollback và xác nhận phục hồi** trên thiết bị đích.

## 2. Bốn tín hiệu cần quan sát, bốn cách khắc phục khác nhau

| Nhóm | Triệu chứng với người chơi | Dữ liệu cần thu | Công cụ/nguồn phù hợp |
| --- | --- | --- | --- |
| **Crash / exception / ANR** | App thoát bất ngờ, treo, UI không phản hồi. | Version, stack/callstack, crash signature, device/OS, thread, context trước lỗi. | Unity Diagnostics, Android vitals, Xcode Organizer/MetricKit, native logs. |
| **Lỗi tải** | Màn chờ vô hạn, thiếu Prefab/Texture, không vào được Scene. | Operation ID, key **không nhạy cảm**, catalog/build version, elapsed, status, failure class, retry count. | Addressables operation, resource/network logs, CDN/hosting logs. |
| **Hiệu năng** | Stutter, nóng máy, tụt khung hình, memory tăng, bị OS kill. | Frame time p50/p95/p99, CPU/GPU timing khi hỗ trợ, memory, GC, device tier, cảnh chơi. | ProfilerRecorder, Unity Profiler, Frame Debugger/GPU profilers, on-device traces. |
| **Hành vi gameplay** | Rời tutorial, bỏ trận, không trở lại game, lặp nút “Thử lại”. | Các mốc `tutorial_started`/`step_done`/`completed`, level progression, session lifecycle. | Event pipeline có consent phù hợp, Analytics, dashboard. |

**Không gộp hai biến khác nghĩa**: `load_failed` là kết quả của một thao tác tải, không phải native crash; `Application.logMessageReceivedThreaded` thấy exception không tự chứng minh app đã dừng; `Time.unscaledDeltaTime` cho frame elapsed không tự phân biệt CPU/GPU; `tutorial_abandoned` chỉ suy ra sau định nghĩa timeout/exit rõ, không thể coi mọi mất sự kiện hoàn thành là “người chơi bỏ”.

### 2.1. Mô hình hệ thống sau phát hành

```mermaid
flowchart LR
    A["Unity Player<br/>build + content version"]
    D["Crash/ANR diagnostics<br/>platform + Unity"]
    L["Load operation events<br/>Addressables + CDN"]
    P["Performance samples<br/>Profiler / frame time"]
    B["Behavioral events<br/>consent gate"]
    T["Privacy-aware telemetry adapter"]
    X["Dashboards by build/device"]
    I["Incident triage / rollback"]
    A --> D --> X
    A --> L --> T
    A --> P --> T
    A --> B --> T
    T --> X --> I
```

Một build có thể gửi **chẩn đoán thiết yếu** theo hợp đồng sản phẩm, đồng thời **Analytics hành vi tùy chọn** phải kiểm consent/cơ sở xử lý phù hợp. **Không tạo một bool “telemetryEnabled” duy nhất rồi mặc nhiên tắt/bật mọi dịch vụ**. Đọc rõ phần Diagnostics/Developer Data và Analytics SDK đang dùng.

## 3. Trước khi phát hành: xây hợp đồng định danh build

Nếu không định danh rõ bản build, một crash của hotfix 1.0.1 có thể bị gộp với bản 1.0.0; nếu content catalog cập nhật độc lập, cùng `Application.version` có thể xuất hiện các asset khác nhau.

| Trường | Ví dụ minh họa | Quy tắc |
| --- | --- | --- |
| `appVersion` | `1.2.3` | Version người dùng thấy; không đủ xác định từng lần build. |
| `buildId` | `android-1238-4f91a2c` | Tạo từ CI build number và commit SHA rút gọn, phải nhất quán trên logs. |
| `platform` | `Android` / `iOS` / `WindowsPlayer` | Dùng tên thống nhất, không trộn “Mobile” với OS. |
| `osVersion` | `Android-15` | Chỉ lấy version cần cho triage; không lấy device identifiers nhạy cảm. |
| `deviceTier` | `low` / `mid` / `high` | Do nhóm định nghĩa bằng benchmark/hardware classes; không suy chỉ từ RAM. |
| `graphicsApi` | `Vulkan` / `OpenGLES3` / `Metal` | Quan trọng khi lỗi GPU/shader có tính nền tảng. |
| `contentVersion` | `catalog-2026-12-a` | Theo Addressables catalog/remote content; **không đồng nhất buildId**. |
| `sceneId` | `Level_03` | Dùng ID hoặc tên scene đã allowlist, tránh tên dữ liệu do người chơi nhập. |
| `operationId` | `load-0007` | Correlation cho **một lượt tải**, retry có attempt khác. |
| `eventSchema` | `health-v1` | Dùng để migrate dashboard khi thêm/đổi ý nghĩa field. |

**Không lưu token, email, advertising ID, raw IP hoặc đường dẫn hệ thống riêng của người chơi vào event chỉ để “tăng khả năng tìm lỗi”.** Nếu cần đối chiếu nhiều log, dùng **correlation ID ngẫu nhiên/phạm vi phiên** hoặc key backend giả danh đã được kiểm về quyền riêng tư.

### 3.1. Build Manifest là tài liệu nguồn duy nhất

Ví dụ manifest **do CI phát hành**, không cần được người học tạo trong lượt worker này:

```json
{
  "appVersion": "1.2.3",
  "buildId": "android-1238-4f91a2c",
  "gitCommit": "4f91a2c",
  "unityEditor": "6000.x",
  "scriptingBackend": "IL2CPP",
  "platform": "Android",
  "contentVersion": "catalog-2026-12-a",
  "environment": "production",
  "telemetrySchema": "health-v1"
}
```

Tên/version là **minh họa**, không phải build có thật. Build manifest nên đi cùng **artifact ký số, debug symbols, package lock và release notes**. Nếu Client có **remote config**/content updates, log **trạng thái cấu hình hiệu lực** tại thời điểm lỗi thay vì suy từ mã binary.

## 4. Crash reporting: khác nhau theo phiên bản Unity

Theo tài liệu Unity hiện hành, **Unity Cloud Diagnostics** là dịch vụ cũ **đang bị ngừng dần**. Từ **Unity 6.2**, trải nghiệm **Diagnostics** mới dựa trên Developer Data cung cấp crash, exceptions, basic telemetry và **Android ANR trên thiết bị hỗ trợ**. **Không dùng tài liệu cũ “Cloud Diagnostics bật ở một nút” như thể áp dụng đúng mọi Unity 6.x.**

| Unity/nhánh | Quy tắc cấu hình phải kiểm |
| --- | --- |
| **Unity 6.2–6.6, project mới** | Thu thập diagnostics được bật mặc định nếu project mới linked với Unity Cloud theo điều kiện tài liệu. |
| **Unity 6.2–6.6, project cũ nâng cấp** | Cần **bật Diagnostics Data trong Editor** sau khi liên kết project theo tài liệu. |
| **Unity 6.7 trở lên, project linked Unity Cloud** | Diagnostics data collection bật mặc định **cả với project nâng cấp**, trừ khi cấu hình/Build Profile override. |
| **Cloud Diagnostics cũ** | Dịch vụ deprecate; xem hướng dẫn migrate và quy tắc retention của dữ liệu cũ. |
| **SDK/host khác** | Tự kiểm startup/configuration, dữ liệu thu thập, consent và tích hợp crash riêng. |

**Chú ý:** tài liệu Unity có trang “Get started” và trang cấu hình theo version; mặc định thực tế còn phụ thuộc **project linkage, Build Profile, loại dữ liệu và lựa chọn Developer Data trên Dashboard**. Từ Unity 6.2, kiểm Project Settings/Services/Diagnostics; trong Build Profiles có thể override **Diagnostics Data Enabled/Disabled** khi phiên bản hỗ trợ. Một bản release phải chụp lại **cấu hình thực** thay vì đoán theo số Editor. [Unity Diagnostics](https://docs.unity.com/en-us/cloud/developer-data/diagnostics), [Configure collection](https://docs.unity.com/en-us/cloud/developer-data/configure-diagnostics-editor).

### 4.1. Quy trình bật/kiểm tra thu thập

1. Xác minh **Unity Cloud Project ID** và môi trường đích, kết nối project đúng Dashboard; không gửi build production sang project staging.
2. Kiểm **Diagnostics Data** trong Editor/Build Profile và **Collection/Usage Settings** trên Unity Dashboard. Đánh giá privacy disclosure/retention cùng người phụ trách trước phát hành.
3. Build **Player thực**, chạy trên thiết bị và thực hiện **một managed exception có kiểm soát trong môi trường QA**, không làm sập máy người dùng thật.
4. Xác nhận báo cáo xuất hiện trong Dashboard đúng **Project ID/build/version/platform**, gồm callstack hoặc lỗi có đủ ngữ cảnh.
5. Thử **native crash test** trong build nội bộ khi có quy trình an toàn, kiểm symbols, không cố ý gửi crash vào production người dùng.
6. Kiểm Offline/OS kill/low-memory/hang: không phải trường hợp nào cũng tạo được cùng một loại crash report. Đối chiếu OS-level signals.

### 4.2. Phân biệt lỗi và crash trong Dashboard

- **Managed exception**: C# throw không được xử lý hoặc log exception; có thể được ghi nhận ngay cả khi ứng dụng tiếp tục chạy.
- **Native crash**: process kết thúc vì native exception/signal, ví dụ plugin C++/graphics backend; muốn có stack đọc được cần **symbolication**.
- **ANR** (Application Not Responding) trên Android: app không phản hồi trong điều kiện OS; **khác crash**. Unity Diagnostics có mức hỗ trợ theo thiết bị/Android version, Android vitals còn cung cấp một nguồn riêng.
- **OS kill / low memory termination**: có thể không có managed exception trước khi kết thúc; hãy đối chiếu platform memory/termination reports và phiên cuối.
- **Freeze/stutter**: game còn chạy nhưng frame chậm; phải có performance samples hoặc trace, không gọi mọi frame dài là ANR.

### 4.3. Symbolication: vì sao giữ symbols đúng build?

Một native stack như `0x00007ff...` không hữu ích bằng **function + symbol + file/line**, nhưng debugger chỉ dịch đúng khi có **symbols tương ứng với binary đã ship**.

- **Android IL2CPP**: lưu native symbols tương ứng với ABI/build; theo chính sách Play Console native debug symbols và Unity Diagnostics symbols.
- **iOS**: lưu **dSYM** của bản Archive thực phát hành và đối chiếu UUID; Xcode Organizer/Crash reports cần symbol của binary chính xác.
- **Windows/macOS**: dùng symbol artifacts phù hợp môi trường; tránh đưa debug secrets/path nhạy cảm cho người dùng.
- CI lưu **build ID → binary checksum → symbols archive → upload status**. Nếu symbol upload lỗi, không tự coi crash report “không có stack” là lỗi không thể tái hiện.
- Upload symbol files trên Unity Diagnostics Dashboard hoặc CI bằng công cụ được Unity hỗ trợ như `usymtool` theo version. **Không upload nhầm symbols build khác**.
- Symbols cần bảo quản ở storage có quyền truy cập; **không đưa file ký/phát hành bí mật vào Git hay Client chỉ để debug**.

Đường tham khảo: [Unity Upload symbols](https://docs.unity.com/en-us/cloud/developer-data/upload-symbol-files), [Unity CI upload symbols](https://docs.unity.com/en-us/cloud/developer-data/upload-symbol-files-ci).

## 5. Android và iOS: quan sát thực tế ngoài Unity Dashboard

**Đừng dựa vào một nguồn duy nhất.** Unity Diagnostics có thể có tập thiết bị/điều kiện khác Android vitals hoặc Apple Organizer.

| Nguồn | Thông tin nổi bật | Điều cần nhớ |
| --- | --- | --- |
| **Google Play Console / Android vitals** | Crash rate, user-perceived crash rate, ANR rate, device/model/build clusters. | Mẫu số thường là **daily active users trên thiết bị** theo định nghĩa Google, không phải số session hay số exceptions. |
| **Apple Xcode Organizer/Crash Reports** | Crash stacks, hang reports, responsiveness metrics và biến thể theo model/OS. | Symbolication phụ thuộc dSYM/UUID đúng archive; không gộp với Android vitals theo mẫu số. |
| **Unity Diagnostics** | Crash/exception/telemetry với Unity build context, Android ANR khi nền tảng hỗ trợ. | Phụ thuộc cấu hình collection, online/supported devices, symbols và retention. |
| **Backend/Network logs** | Authentication failures, CDN download status, asset bundle failures, request latency. | Có thể có request fail ngay cả khi Client không gửi telemetry. |
| **In-game health events** | Tên màn, load phase, retry, frame-time samples, user flow. | Phải qua privacy gate và data minimization; không thay native crash reports. |

**Android vitals hiện có các ngưỡng xếp hạng chất lượng của Play Console** (ví dụ ngưỡng crash/ANR có thể tác động khả năng hiển thị ứng dụng). Ngưỡng và cách tính có thể thay đổi, nên kiểm tài liệu [Android vitals crashes](https://developer.android.com/google/play/vitals/crash) và [ANR](https://developer.android.com/games/optimize/vitals/anr) **vào ngày xem dashboard**. Không tự dùng “số crash / số lần chạy” để giả làm **user-perceived crash rate**.

### 5.1. Số lượng báo cáo, người bị ảnh hưởng và tỷ lệ

| Metric | Cách tính | Hiểu đúng |
| --- | --- | --- |
| **Crash events** | Số sự kiện crash đã ghi nhận. | Một user có thể crash nhiều lần. |
| **Affected users** | Số user/device đủ điều kiện có ≥1 crash theo quy tắc measurement. | Không bằng số crash events. |
| **Crash-free users (%)** | `100 × (eligible active users − users with crash) / eligible active users`. | Phải định nghĩa eligible user/cohort và coverage. |
| **Crash-free sessions (%)** | `100 × (sessions without crash) / observed sessions`. | Mẫu số session, **không** đối chiếu trực tiếp với user-based metric. |
| **User-perceived ANR rate** | Theo định nghĩa **platform** cho foreground responsiveness. | Khác tỉ lệ timeout network do game tự gán. |

Ví dụ **do bài tạo**: quan sát 1.000 users đủ điều kiện, 18 users gặp ít nhất một crash và hệ ghi nhận 26 crash events. **Crash-free users = 982/1000 = 98,2%**; số crash events là **26**, không phải “26%”. Nếu chỉ có 70% thiết bị thực sự gửi được chẩn đoán, **không tuyên bố tỷ lệ đo là tỷ lệ của toàn bộ người chơi** mà không đánh giá thiên lệch.

## 6. Tải tài nguyên: state machine thay cho spinner vô hạn

Với game dùng **Addressables**, một tải có thể lỗi do key không tồn tại, catalog/bundle thiếu, remote CDN, mất mạng, cache sai version, hash/dependency mismatch, không đủ dung lượng hoặc deserialize/import thất bại. Một `AsyncOperationHandle` cần được kiểm tra **Status** và **OperationException**; cả operation thất bại cũng cần release handle sau khi xử lý.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Loading: start(operationId + attempt)
    Loading --> Succeeded: completed + valid result
    Loading --> Failed: completed failed
    Loading --> Abandoned: screen closed / stale request
    Failed --> Retrying: user retry with new attempt
    Retrying --> Loading
    Succeeded --> Released: scene/asset no longer needed
    Abandoned --> Released: handle completes and is discarded
    Released --> [*]
```

**Phân biệt:**

- **Error rate của lượt tải**: `failed attempts / all completed attempts`, có thể bao gồm retry.
- **User-visible failure rate**: `operations vẫn không thành công sau chính sách retry / user-visible operations`. Một lượt thất bại rồi retry thành công không nên đếm “người chơi bị chặn” nếu đã recover.
- **Thời gian tải**: phân tách **download/network**, **deserialize/asset load**, **instantiate**, **Scene activation** khi có instrumentation; một thời gian tổng thể không xác định bottleneck.
- **Timeout UI**: người chơi có thể hủy/chuyển Scene trước khi underlying Addressables handle hoàn tất. Cần **stale-request guard**, không tạo GameObject sau khi đã rời màn.
- **Addressables release**: khi `LoadAssetAsync` tạo handle, giữ handle trong lúc cần asset; khi không cần nữa, **Destroy instance tự Instantiate rồi Addressables.Release(handle)**. Với `InstantiateAsync`, có thể dùng **Addressables.ReleaseInstance** theo ownership API. **Không release trước khi tài nguyên đang dùng đã hết lifetime**.

### 6.1. Bảng schema sự kiện tải

| Event | Trường quan trọng | Điều kiện gửi |
| --- | --- | --- |
| `load_started` | `operationId, attempt, assetGroup, sceneId, buildId` | Bắt đầu một yêu cầu có người sở hữu. |
| `load_succeeded` | `operationId, attempt, elapsedMs, contentVersion` | Status succeeded và kết quả hợp lệ. |
| `load_failed` | `operationId, attempt, elapsedMs, failureClass` | Operation thất bại; mã lỗi được **phân loại**, không gửi raw exception text. |
| `load_abandoned` | `operationId, attempt, reason` | UI/Scene không còn cần kết quả; khi handle kết thúc phải cleanup. |
| `load_recovered` | `operationId, totalAttempts, elapsedMs` | Sau ít nhất một fail, thao tác cuối thành công. |

**Không gửi trực tiếp `OperationException.Message` hoặc URL CDN query có token vào analytics**. Tạo **failureClass allowlist** như `not_found`, `network`, `timeout`, `invalid_content`, `unknown`; lưu callstack thô trong **diagnostics provider được quản trị** khi phù hợp, không thêm payload nhạy cảm vào hành vi telemetry.

## 7. C# lab 1 — `HealthEvent.cs`: schema có ranh giới quyền riêng tư

Một thiết kế tốt làm rõ **event nào được phép gửi** thay vì để mọi MonoBehaviour tự gọi `AnalyticsService.Instance.RecordEvent` với bất kỳ chuỗi nào.

Tạo `Assets/Scripts/Operations/HealthEvent.cs`:

```csharp
using System;
using UnityEngine;

public enum HealthEventKind
{
    LoadStarted,
    LoadSucceeded,
    LoadFailed,
    LoadAbandoned,
    LoadRecovered,
    PerformanceWindow,
    ErrorPulse,
    ScreenViewed,
    TutorialStarted,
    TutorialStepCompleted,
    TutorialCompleted
}

// Dữ liệu nhỏ, chỉ dùng fields đã cho phép.
// Không có email/token/raw player profile.
[Serializable]
public struct HealthEvent
{
    public string EventName;
    public string BuildId;
    public string SceneId;
    public string CorrelationId;
    public int Attempt;
    public int ElapsedMs;
    public string FailureClass;
    public string DeviceTier;
    public string SchemaVersion;
    public int FrameCount;
    public float FrameP50Ms;
    public float FrameP95Ms;
    public float FrameP99Ms;
    public long GcUsedBytes;
    public int ErrorCount;
}

public interface IHealthEventSink
{
    void Emit(in HealthEvent healthEvent);
}

public sealed class HealthEventRouter : MonoBehaviour, IHealthEventSink
{
    [SerializeField] private string buildId = "lab-build-001";
    [SerializeField] private string deviceTier = "mid";

    // Lab: optional behavior/performance events require
    // an explicit reviewed privacy gate before real upload.
    [SerializeField] private bool optionalTelemetryPermitted;

    public void SetOptionalTelemetryPermission(bool permitted)
    {
        // Production: only set from verified consent/policy,
        // never automatically grant from Start/Awake.
        optionalTelemetryPermitted = permitted;
    }

    private static string EventNameFor(HealthEventKind kind)
    {
        switch (kind)
        {
            case HealthEventKind.LoadStarted:
                return "load_started";
            case HealthEventKind.LoadSucceeded:
                return "load_succeeded";
            case HealthEventKind.LoadFailed:
                return "load_failed";
            case HealthEventKind.LoadAbandoned:
                return "load_abandoned";
            case HealthEventKind.LoadRecovered:
                return "load_recovered";
            case HealthEventKind.PerformanceWindow:
                return "performance_window";
            case HealthEventKind.ErrorPulse:
                return "error_pulse";
            case HealthEventKind.ScreenViewed:
                return "screen_viewed";
            case HealthEventKind.TutorialStarted:
                return "tutorial_started";
            case HealthEventKind.TutorialStepCompleted:
                return "tutorial_step_completed";
            case HealthEventKind.TutorialCompleted:
                return "tutorial_completed";
            default:
                return "unknown";
        }
    }

    public void Emit(in HealthEvent item)
    {
        if (!optionalTelemetryPermitted)
            return;

#if UNITY_EDITOR || DEVELOPMENT_BUILD
        Debug.Log("HEALTH_EVENT " +
                  item.EventName +
                  " build=" + buildId +
                  " scene=" + item.SceneId +
                  " attempt=" + item.Attempt +
                  " ms=" + item.ElapsedMs +
                  " failure=" + item.FailureClass);
#endif
        // Production: send only via a reviewed SDK adapter.
        // Apply sampling, aggregation, offline queue limits
        // and schema validation before network upload.
    }

    public HealthEvent Create(
        HealthEventKind kind,
        string sceneId,
        string correlationId,
        int attempt = 0,
        int elapsedMs = 0,
        string failureClass = "")
    {
        return new HealthEvent
        {
            EventName = EventNameFor(kind),
            BuildId = buildId,
            SceneId = sceneId,
            CorrelationId = correlationId,
            Attempt = attempt,
            ElapsedMs = elapsedMs,
            FailureClass = failureClass,
            DeviceTier = deviceTier,
            SchemaVersion = "health-v1"
        };
    }
}
```

### 7.1. Tại sao Router trong lab không trực tiếp gọi UGS Analytics?

- API Unity Analytics thay đổi theo version, **không nên giả sử** mọi project có cùng package/consent API. Bài sử dụng **interface tự định nghĩa**, production cần adapter riêng xác minh.
- `optionalTelemetryPermitted` mặc định **false** và có thể cấu hình trong Inspector. Trong sản phẩm phải **fail closed** bằng quyền truy cập đáng tin, không cho phép giá trị boolean từ user-reachable script tự bypass consent.
- `Debug.Log` chỉ bật trong **Editor/Development Build** và **không phải crash reporter**. Build phát hành sẽ im lặng cho đến khi tích hợp sender thật.
- Không dùng `Application.deviceUniqueIdentifier`, raw IP, token hay nickname làm `CorrelationId`. Có thể cấp ID phạm vi phiên do hệ thống tin cậy, random/không liên kết quá mức, theo privacy policy.
- **Crash Diagnostics** có cấu hình data collection/retention riêng và không tự bật/tắt bởi `HealthEventRouter`. Không nói “tắt router = toàn bộ Unity không thu dữ liệu”.

### 7.2. Event schema governance

Giữ **event name + field type + đơn vị + sample/consent rule** trong một bảng/contract. Khi thay đổi `load_failed` từ “attempt failed” sang “user-visible load failed”, phải đổi **schema version/event name** hoặc update dashboard có kiểm soát. **Không trộn** hai cách tính trong cùng biểu đồ lịch sử.

## 8. C# lab 2 — `AddressableLoadProbe.cs`: đúng handle lifecycle

Script thử **load một Prefab Addressable rồi Instantiate** bằng `Addressables.LoadAssetAsync<GameObject>`. Nó giữ handle trong suốt lifetime của instance, cho phép người dùng **Cancel** khỏi màn chờ và **Retry** khi đã kết thúc. Khi bản tải cũ trả kết quả sau khi bị hủy, script **giải phóng handle thay vì sinh Prefab ở Scene không còn active**.

Tạo `Assets/Scripts/Operations/AddressableLoadProbe.cs`. Dự án phải cài package **Addressables** tương ứng Editor.

```csharp
using System;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressableLoadProbe : MonoBehaviour
{
    [SerializeField] private string addressKey = "level-demo";
    [SerializeField] private string sceneId = "LoadingScene";
    [SerializeField] private HealthEventRouter router;

    private AsyncOperationHandle<GameObject> pending;
    private AsyncOperationHandle<GameObject> activeAsset;
    private GameObject instance;

    private bool hasPending;
    private bool hasActive;
    private bool abandoned;
    private bool destroyed;
    private int attempt;
    private string operationId;
    private double startedAt;

    public void BeginNewOperation(string id)
    {
        if (destroyed || hasPending ||
            string.IsNullOrEmpty(id))
            return;

        ReleaseCurrentInstance();

        operationId = id; // Production: generated ID,
        attempt = 0;     // never raw user-identifying data.
        abandoned = false;
        TryLoad();
    }

    public void Retry()
    {
        if (destroyed || hasPending || hasActive ||
            abandoned || string.IsNullOrEmpty(operationId))
            return;

        TryLoad();
    }

    private void TryLoad()
    {
        attempt++;
        startedAt = Time.realtimeSinceStartupAsDouble;
        Emit(HealthEventKind.LoadStarted);

        try
        {
            pending = Addressables.LoadAssetAsync<GameObject>(
                addressKey);
            hasPending = true;

            // Callback cleans up even if GameObject is
            // destroyed before async operation completes.
            pending.Completed += OnLoadCompleted;
        }
        catch (Exception)
        {
            hasPending = false;
            Emit(HealthEventKind.LoadFailed, "start_failed");
            // No handle created: no Addressables.Release.
        }
    }

    private void OnLoadCompleted(
        AsyncOperationHandle<GameObject> handle)
    {
        hasPending = false;

        if (destroyed || abandoned)
        {
            Addressables.Release(handle);
            if (!destroyed)
                Emit(HealthEventKind.LoadAbandoned);
            return;
        }

        if (handle.Status != AsyncOperationStatus.Succeeded ||
            handle.Result == null)
        {
            // Classify based on inspected context/provider,
            // do not upload raw OperationException text.
            Emit(HealthEventKind.LoadFailed, "unknown");
            Addressables.Release(handle);
            return;
        }

        try
        {
            instance = Instantiate(handle.Result);
            activeAsset = handle;
            hasActive = true;

            Emit(HealthEventKind.LoadSucceeded);
            if (attempt > 1)
                Emit(HealthEventKind.LoadRecovered);
        }
        catch (Exception)
        {
            Emit(HealthEventKind.LoadFailed,
                 "instantiate_failed");
            Addressables.Release(handle);
        }
    }

    public void Abandon()
    {
        if (destroyed)
            return;

        abandoned = true;
        if (!hasPending)
            ReleaseCurrentInstance();

        // If pending, OnLoadCompleted later releases
        // that handle without instantiating anything.
    }

    private void ReleaseCurrentInstance()
    {
        if (instance != null)
        {
            Destroy(instance);
            instance = null;
        }

        if (hasActive)
        {
            Addressables.Release(activeAsset);
            hasActive = false;
        }
    }

    private void Emit(
        HealthEventKind kind, string failure = "")
    {
        if (router == null || destroyed)
            return;

        int elapsed = Mathf.Max(0, (int)
            ((Time.realtimeSinceStartupAsDouble -
              startedAt) * 1000.0));

        router.Emit(router.Create(
            kind, sceneId, operationId,
            attempt, elapsed, failure));
    }

    private void OnDestroy()
    {
        destroyed = true;
        ReleaseCurrentInstance();

        // pending.Completed is kept registered and
        // will release its handle in OnLoadCompleted.
        // Never release the same handle twice.
    }
}
```

**Lưu ý thực hành bắt buộc:**

- `BeginNewOperation` chỉ bắt đầu khi **không có pending handle**, tránh hai callback tranh nhau gán `instance`. Một lượt retry sau failure **giữ operationId** và tăng attempt; một lượt tải mới có **ID mới**.
- `OnLoadCompleted` luôn **release handle** khi fail, abandoned hoặc không thể Instantiate; khi success, giữ handle tới lúc Destroy instance để tránh asset lifetime sai.
- `OnDestroy` đặt `destroyed=true` rồi bỏ active instance; callback pending hoàn tất sau đó phải release handle. **Không tự Release pending handle thêm lần nữa**, vì sẽ double release khi callback đến.
- `OperationException` có thể được xem **cục bộ trong Diagnostics/Editor logs**; bản mẫu chưa tự phân loại chính xác network/HTTP/missing key. Production thêm error mapper từ SDK/provider và **không gửi raw exception string qua analytics**.
- `Abandon` **không thật sự hủy network transfer** đã bắt đầu, mà chỉ **ngăn dùng kết quả đến muộn** và giải phóng handle sau completion. Nếu SDK/version có hủy tải khác, dùng riêng theo contract.
- Nếu cần `Addressables.InstantiateAsync`, release instance bằng **`Addressables.ReleaseInstance`** tương ứng; đừng lẫn ownership model của `LoadAssetAsync` và `InstantiateAsync`.
- Mã chỉ demo **Prefab asset load**, chưa tự cập nhật catalog, chưa load Scene/remote content theo dependencies. Đối với Scene, dùng `Addressables.LoadSceneAsync`/`UnloadSceneAsync` và handle lifecycle tương ứng, tránh áp nguyên luồng `Instantiate` của Prefab.
- Nên hạn chế số retry, có backoff, nút “Quay lại”, trạng thái offline và thông báo dễ hiểu. **Retry vô hạn** tạo bão request/chi phí CDN và không thể hiện lỗi cho người chơi.

## 9. Tách lỗi tải từ trải nghiệm người chơi

Trong production, điểm cuối tải cần phân biệt **lỗi kỹ thuật** và **tác động lên người chơi**:

| Trạng thái | Đếm thế nào | Ví dụ |
| --- | --- | --- |
| **Attempt 1 failed, attempt 2 succeeded** | 1 failed attempt, 1 succeeded attempt; **0 blocked operation**. | Mạng rớt ngắn, retry hồi phục. |
| **Attempt 1/2/3 đều failed** | 3 failed attempts; **1 blocked operation** nếu user không thể vào level. | CDN trả lỗi hoặc bundle hỏng. |
| **User tự Back trong lúc tải** | 1 abandoned/canceled operation; không kết luận failed. | Người chơi đổi ý. |
| **App crash trong lúc tải** | Có thể không có `load_failed`; crash reporter + breadcrumb gần nhất. | Native crash/OS kill. |
| **Load thành công nhưng Scene activation treo** | `asset_download_succeeded` không chứng minh **ready-to-play**. | Mắc ở `Awake`, scene activation hoặc shaders. |

**Phân đoạn nên đo:** `start → catalog resolve → download → asset deserialize → instantiate → scene activation → ready-to-interact`. Addressables operation durations không luôn phản ánh chính xác **download-only**; dùng SDK-specific download metrics và network/CDN logs cho phân rã sâu. Mọi event phải mang **một operationId và attempt** để không đếm callback trùng là một lượt tải mới.

## 10. C# lab 3 — đo frame time trên Release Player

Để hiểu hiệu năng người chơi **thực sự trải nghiệm**, hãy đo **khoảng thời gian giữa các frame** trên Player build thay vì chỉ kiểm FPS trung bình trong Editor. Với frame time `T` tính bằng mili-giây:

\[
\mathrm{FPS}\approx \frac{1000}{T_{\mathrm{ms}}}.
\]

| Frame time | FPS tương đương (xấp xỉ) | Ý nghĩa |
| ---: | ---: | --- |
| 16,7 ms | 60 FPS | Ngân sách khung hình 60 Hz. |
| 33,3 ms | 30 FPS | Ngân sách khung hình 30 Hz. |
| 50 ms | 20 FPS | Một frame kéo dài có thể gây stutter. |
| 100 ms | 10 FPS | Một frame rất dài, cần xem bối cảnh. |

**Đừng đánh đồng frame time với riêng CPU time.** `Time.unscaledDeltaTime` đo elapsed giữa cập nhật frame, còn VSync, GPU wait, frame pacing và background throttling có thể ảnh hưởng. Muốn xác định nghẽn CPU/GPU, phải đối chiếu **ProfilerRecorder CPU markers, GPU timing nếu có, profiler timeline và thermal state trên thiết bị**.

### 10.1. Những phân vị cần đo

- **p50:** một nửa frame mẫu ngắn hơn hoặc bằng giá trị này; phản ánh trải nghiệm điển hình trong cửa sổ đo.
- **p95:** 95% frame không vượt quá mức đó, **5% chậm nhất** vượt mức; hữu ích để thấy giật ngắt quãng.
- **p99:** nhấn mạnh phần đuôi; cần đủ số mẫu và cảnh báo khi thống kê ít mẫu.
- **1% low FPS:** thường dựa trên những frame chậm nhất, nhưng **công thức có nhiều biến thể**. Đừng tự coi nó bằng p99 frame time nếu dashboard định nghĩa khác.
- **Frame time buckets:** chia số frame dưới 16,7/33,3/50 ms và theo scene/device tier để nhìn mức ảnh hưởng.

Mã `FrameTimeWindowProbe` dưới đây dùng buffer cố định, tính percentile theo nearest-rank cho một **cửa sổ 10 giây** hoặc khi buffer đầy; **không cấp phát mỗi frame**. `ProfilerRecorder` là API có thể sử dụng trong Player builds, kể cả Release khi counter khả dụng; ví dụ thêm chỉ số **GC Used Memory** để minh họa, không coi memory là nguyên nhân trực tiếp của frame drop.

Tạo `Assets/Scripts/Operations/FrameTimeWindowProbe.cs`:

```csharp
using System;
using Unity.Profiling;
using UnityEngine;

public sealed class FrameTimeWindowProbe : MonoBehaviour
{
    [SerializeField] private HealthEventRouter router;
    [SerializeField] private string sceneId = "Level_01";

    private const int Capacity = 2048;
    private const float WindowSeconds = 10f;

    private readonly float[] samples = new float[Capacity];
    private readonly float[] ordered = new float[Capacity];
    private int count;
    private int windowIndex;
    private float nextPublishTime;

    private ProfilerRecorder gcUsedRecorder;

    private void OnEnable()
    {
        count = 0;
        nextPublishTime =
            Time.realtimeSinceStartup + WindowSeconds;

        // Counter existence/availability varies by build.
        gcUsedRecorder = ProfilerRecorder.StartNew(
            ProfilerCategory.Memory, "GC Used Memory", 1);
    }

    private void Update()
    {
        // Includes pacing/waits: not CPU-only frame time.
        float ms = Time.unscaledDeltaTime * 1000f;

        if (!float.IsNaN(ms) && !float.IsInfinity(ms) &&
            ms >= 0f &&
            count < Capacity)
            samples[count++] = ms;

        if (count >= Capacity ||
            Time.realtimeSinceStartup >= nextPublishTime)
            PublishWindow();
    }

    private void PublishWindow()
    {
        if (count > 0 && router != null)
        {
            Array.Copy(samples, ordered, count);
            Array.Sort(ordered, 0, count);

            float p50 = Percentile(0.50f);
            float p95 = Percentile(0.95f);
            float p99 = Percentile(0.99f);

            HealthEvent evt = router.Create(
                HealthEventKind.PerformanceWindow,
                sceneId,
                "perf-window-" + windowIndex);

            evt.FrameCount = count;
            evt.FrameP50Ms = p50;
            evt.FrameP95Ms = p95;
            evt.FrameP99Ms = p99;
            evt.GcUsedBytes =
                gcUsedRecorder.Valid
                    ? gcUsedRecorder.LastValue : -1L;

            router.Emit(in evt);
            windowIndex++;
        }

        count = 0;
        nextPublishTime =
            Time.realtimeSinceStartup + WindowSeconds;
    }

    private float Percentile(float probability)
    {
        int rank = Mathf.Clamp(
            Mathf.CeilToInt(count * probability) - 1,
            0, count - 1);

        return ordered[rank];
    }

    private void OnDisable()
    {
        if (gcUsedRecorder.Valid)
            gcUsedRecorder.Dispose();
    }
}
```

**Thực hành:** gắn script vào một GameObject **chỉ tồn tại trong gameplay Scene**; không đưa vào Loading Screen ẩn nếu bạn muốn đo gameplay frame times. `FrameP50Ms/FrameP95Ms/FrameP99Ms` và `FrameCount` đã được khai báo trong `HealthEvent` ở mục 7.

### 10.2. Hợp đồng dữ liệu performance và error

Các trường `FrameCount`, `FrameP50Ms`, `FrameP95Ms`, `FrameP99Ms`, `GcUsedBytes` và `ErrorCount` **đã có sẵn** trong struct `HealthEvent` ở mục 7. Enum `HealthEventKind` cũng đã khai báo `ErrorPulse`, `TutorialStarted` và `TutorialCompleted` để các lab bên dưới cùng biên dịch, không cần tạo struct hoặc enum thứ hai.

Để schema JSON/network nhất quán, SDK adapter chỉ gửi **fields có ý nghĩa với event type**, thay vì gửi mọi field mặc định. Đối với build release, `FrameP95Ms` chỉ là kết quả đo từ những frame trong **một cửa sổ**, **không phải p95 toàn bộ người chơi**.

### 10.3. Giới hạn của phép đo

- `Time.unscaledDeltaTime` có thể bị ảnh hưởng khi app chuyển nền, pause, VSync và frame pacing. Dùng **lifecycle marker** để bỏ hoặc gắn nhãn những cửa sổ bị background, không kết luận GPU nghẽn từ `unscaledDeltaTime`.
- Cửa sổ 10s ở 60 FPS có khoảng 600 frame; ở 240 FPS buffer 2.048 có thể đầy sớm, lúc đó cửa sổ ngắn hơn. Ghi `FrameCount`/thời gian thực vào backend nếu so nhiều nhóm.
- `ProfilerRecorder.StartNew` và counter name/category phải **kiểm trên Unity version/Player thật**. Nếu `Valid=false`, mã gửi `GcUsedBytes = -1`, **không phải 0 byte**.
- `ProfilerRecorder` nên được **Dispose** trong `OnDisable`. Đừng tạo thêm recorder mỗi frame hoặc bật hàng trăm counters trên máy yếu.
- Một số công cụ GPU profiler cần **Development Build / Attach Profiler / tooling nền tảng**. Release Player telemetry nhẹ có thể nêu được **triệu chứng**, sau đó reproduce bằng profile build để tìm nguyên nhân sâu.
- Đo **CPU thread scheduling, GPU frame time, memory/GC, shader compilation và disk/cache IO** khi cần; p95 frame time là tín hiệu đầu vào, không phải nguyên nhân.

## 11. C# lab 4 — đếm exception/error mà không thu raw log

`Application.logMessageReceivedThreaded` được gọi cả khi log xuất phát từ thread khác và **callback có thể chạy song song**. Vì vậy **không gọi UI/MonoBehaviour/Unity API** hoặc đẩy raw stack vào analytics ngay trong callback. Chỉ tăng counters qua `Interlocked`, sau đó xử lý ở main thread theo nhịp đã giới hạn.

Tạo `Assets/Scripts/Operations/ErrorPulseCounter.cs`:

```csharp
using System.Threading;
using UnityEngine;

public sealed class ErrorPulseCounter : MonoBehaviour
{
    [SerializeField] private HealthEventRouter router;
    [SerializeField] private string sceneId = "Gameplay";
    [SerializeField] private float intervalSeconds = 15f;

    private int exceptionCount;
    private int errorCount;
    private float nextReportAt;

    private void OnEnable()
    {
        nextReportAt =
            Time.realtimeSinceStartup +
            Mathf.Max(1f, intervalSeconds);

        Application.logMessageReceivedThreaded += CountLog;
    }

    private void CountLog(
        string condition, string stackTrace, LogType type)
    {
        // This callback can run on worker threads.
        // Do not call Debug.Log, scene APIs or SDK upload.
        if (type == LogType.Exception)
            Interlocked.Increment(ref exceptionCount);
        else if (type == LogType.Error ||
                 type == LogType.Assert)
            Interlocked.Increment(ref errorCount);
    }

    private void Update()
    {
        if (Time.realtimeSinceStartup < nextReportAt)
            return;

        int exceptions =
            Interlocked.Exchange(ref exceptionCount, 0);
        int errors =
            Interlocked.Exchange(ref errorCount, 0);

        if (router != null && exceptions + errors > 0)
        {
            HealthEvent evt = router.Create(
                HealthEventKind.ErrorPulse,
                sceneId,
                "error-window");

            evt.ErrorCount = exceptions + errors;
            evt.FailureClass =
                exceptions > 0 ? "exception" : "error";

            router.Emit(in evt);
        }

        nextReportAt =
            Time.realtimeSinceStartup +
            Mathf.Max(1f, intervalSeconds);
    }

    private void OnDisable()
    {
        Application.logMessageReceivedThreaded -= CountLog;
    }
}
```

**Hạn chế:** đây là **pulse counter tổng hợp**, không chứa stack/cause, và `exception + error` có thể cùng liên quan một lỗi gốc. Crash reporting chính thức chịu trách nhiệm điều tra stack và native faults. Khi cần breadcrumbs có ID/step, tạo **allowlisted breadcrumb** trước điểm nguy hiểm; không chép nguyên `condition/stackTrace` vào Analytics. Nếu log từ cùng exception xuất hiện nhiều lần, cần **fingerprint/dedup** ở diagnostic pipeline, không xem `ErrorCount` là số crash.

### 11.1. Bản chất “silent crash”

Một process có thể bị kill trước khi chạy `Update` kế tiếp; bộ đếm trên Client chưa gửi sẽ **mất**, vì vậy “không nhận `ErrorPulse`” **không phải bằng chứng an toàn**. Native crash/ANR/OS termination cần nguồn **platform diagnostics** riêng; không dựa chỉ vào script.

## 12. C# lab 5 — sự kiện hành vi và funnel đúng mẫu số

Theo dõi hành vi giúp trả lời **người chơi có sử dụng được tính năng không**, chứ không chỉ “game không crash”. Ví dụ: một patch sửa lỗi tải Level 3, nhưng người chơi lại **rời tutorial trước khi đến Level 3**. Nếu chỉ đo crash-free sessions mà không đo progression/funnel, có thể bỏ sót vấn đề trải nghiệm.

### 12.1. Định nghĩa funnel trước khi gửi event

| Event | Khi phát | Định danh để dedup |
| --- | --- | --- |
| `tutorial_started` | Người chơi thực sự bắt đầu tutorial sau khi Scene sẵn sàng tương tác. | `tutorialRunId`. |
| `tutorial_step_completed` | Server/gameplay logic xác nhận step chuyển từ chưa xong → xong. | `tutorialRunId + stepIndex`. |
| `tutorial_completed` | Tất cả mục tiêu tutorial đã hoàn thành, không phải chỉ bấm Skip. | `tutorialRunId`. |
| `tutorial_skipped` | Người chơi chủ động bỏ tutorial theo UI. | `tutorialRunId`. |
| `level_entered` | Ready-to-interact, **không phải bắt đầu tải** level. | `levelRunId`. |
| `level_completed` | Game server/controller xác nhận điều kiện level thắng. | `levelRunId`. |

**Không suy “abandoned” chỉ từ thiếu `tutorial_completed`**: người chơi có thể offline, mất mạng, đóng app, tắt consent, background hoặc event upload thất bại. Nếu cần abandonment, quy định rõ khoảng chờ/cửa sổ quan sát, xử lý session stitching và đánh dấu **censored/unknown** khi dữ liệu thiếu.

### 12.2. Script `TutorialFunnelProbe.cs`: một lần cho mỗi step

```csharp
using System.Collections.Generic;
using UnityEngine;

public sealed class TutorialFunnelProbe : MonoBehaviour
{
    [SerializeField] private HealthEventRouter router;
    [SerializeField] private string sceneId = "Tutorial";
    [SerializeField, Min(1)] private int totalSteps = 4;

    private readonly HashSet<int> completedSteps =
        new HashSet<int>();

    private string tutorialRunId;
    private bool started;
    private bool finished;

    public void StartTutorial(string newRunId)
    {
        if (string.IsNullOrEmpty(newRunId) ||
            (started && tutorialRunId == newRunId))
            return;

        tutorialRunId = newRunId;
        completedSteps.Clear();
        started = true;
        finished = false;
        Send(HealthEventKind.TutorialStarted, 0);
    }

    public void CompleteStep(int stepIndex)
    {
        if (!started || finished ||
            stepIndex < 1 || stepIndex > totalSteps)
            return;

        // Only count a step once per tutorial run.
        if (!completedSteps.Add(stepIndex))
            return;

        Send(HealthEventKind.TutorialStepCompleted,
             stepIndex);

        if (completedSteps.Count == totalSteps)
        {
            finished = true;
            Send(HealthEventKind.TutorialCompleted,
                 totalSteps);
        }
    }

    private void Send(HealthEventKind kind, int step)
    {
        if (router == null)
            return;

        HealthEvent evt = router.Create(
            kind, sceneId, tutorialRunId);

        // In this example Attempt represents stepIndex
        // only for tutorial_step_completed events;
        // production schema should prefer StepIndex.
        evt.Attempt = step;
        router.Emit(in evt);
    }
}
```

**Thực hành:** chỉ gọi `CompleteStep` sau khi gameplay validation PASS. Nếu tutorial có bước **bắt buộc theo thứ tự**, bổ sung kiểm `stepIndex == nextExpectedStep` thay vì chỉ HashSet. Một người có thể làm lại tutorial nhiều lần: tạo **tutorialRunId mới**, không tái sử dụng ID cũ. Trên backend, dùng **(eventName, tutorialRunId, step)** hoặc key phù hợp làm idempotency key.

**Nâng cấp production:** bổ sung field `StepIndex` riêng vào schema, event `tutorial_skipped`, version tutorial, locale và accessibility setting dạng phân nhóm không nhận dạng. Không đưa raw clickstream vị trí từng nút hoặc hành vi nhạy cảm vào events nếu không thật sự cần.

### 12.3. Tính funnel bằng tập đủ điều kiện

Một ví dụ số liệu **do bài đặt**, với một cohort có **1.000 tutorial runs duy nhất** đã phát `tutorial_started` và đồng ý telemetry:

| Bước | Số tutorial runs duy nhất còn đi tới bước | Tỷ lệ trên Started |
| --- | ---: | ---: |
| Started | 1.000 | 100% |
| Step 1 completed | 880 | 88% |
| Step 2 completed | 700 | 70% |
| Step 3 completed | 640 | 64% |
| Tutorial completed | 610 | 61% |

**Tỷ lệ hoàn tất = 610 / 1.000 = 61%.** Chênh lệch **Step 1 → Step 2 là 180 runs**, nhưng **không tự suy 180 người ghét Step 2**; họ có thể mất kết nối, telemetry bị hạn chế, hoặc chưa đủ thời gian hoàn thành. Phân tích theo **platform/build/content version**, so với trước patch, rồi kiểm hành vi trên máy thử.

**Không dùng số event rows làm mẫu số** khi callback có thể lặp. Một run có thể gửi `tutorial_started` hai lần khi đổi Scene; backend dedup theo run ID trước khi tính funnel.

## 13. Dashboard: metrics, đơn vị, đoạn lọc và cảnh báo

### 13.1. Bảng dashboard mẫu

| Chart/KPI | Công thức/định nghĩa | Segment tối thiểu | Rủi ro khi diễn giải |
| --- | --- | --- | --- |
| Crash-free users | Users đủ điều kiện không crash / users quan sát được. | Build, OS, device model. | Missing diagnostics/opt-out tạo sample bias. |
| Native crash clusters | Số users/reports theo stack signature + symbolized build. | ABI, graphics API, Unity version. | Missing symbols chia sai clusters. |
| ANR / hang | Định nghĩa theo Android vitals/Apple metric. | OS/model, release. | Không đồng nhất ANR và timeout của app. |
| Load failure attempt rate | Failed attempts / completed attempts. | Content version, asset group, network class. | Retry làm tăng số failed attempts dù user recover. |
| Blocked load rate | User-visible operations không recover / operations. | Platform, content bundle, region. | “Abandon” không mặc định là failure. |
| Load p95 time | p95 của thời gian đủ điều kiện từ start đến ready. | Network type, storage tier, build. | Một percentile không cho biết download hay instantiate. |
| Frame p95/p99 | Percentile từ frame samples/cửa sổ. | Scene, device tier, battery/thermal context. | p95 của p95 windows **khác** p95 của mọi frame. |
| Memory trend / GC | Used memory và biến thiên trong session. | Device tier, level duration. | Không đồng nhất managed GC và tổng native GPU/system memory. |
| Tutorial funnel | Unique runs ở mỗi step / unique starts. | Build, locale, device/input type. | Missing events không đồng nghĩa bỏ cuộc. |
| Retry / recovery | Recovered operations / operations có failure. | FailureClass, CDN, network class. | Cần ID nhất quán qua attempts. |

**Percentiles phải ghi mẫu số và phương pháp**. Ví dụ: mỗi cửa sổ 10 giây có p95 riêng; nếu lấy median của các window-p95, đây là **median of window-p95**, không phải **global frame p95**. Muốn global p95 cần raw frame samples hoặc histogram/mergeable quantile sketch được định nghĩa đúng.

### 13.2. Thiết kế ngưỡng theo sản phẩm

Ngưỡng nội bộ **ví dụ** cho một game target 60 FPS trên thiết bị hỗ trợ:

| Tín hiệu | Ngưỡng đề xuất của lab (không phải Unity default) | Hành động |
| --- | --- | --- |
| Crash-free users | **≥ 99,5%** trên cohort đủ điều kiện. | Nếu thấp, phân tích crash clusters/canary. |
| Load blocked operations | **< 1%** trong số operations có kết quả đã xác định. | Kiểm CDN, Addressables catalog và retries. |
| Frame-time p95 | **≤ 33,3 ms** trên tier/Scene được nhóm định nghĩa. | Reproduce với Profiler/Frame Debugger. |
| Tutorial completion | Không giảm quá **5 điểm phần trăm** so baseline và cùng cohort. | Xem step funnel, accessibility/input/localization. |
| Alert confidence | Đủ **mẫu tối thiểu** và theo cửa sổ thời gian. | Tránh rollback từ 1 crash trên 3 sessions. |

Đây là **giả định thực hành**; game 30 FPS, thiết bị hỗ trợ yếu, VR/XR 90 Hz hay turn-based title sẽ cần budget và KPI khác. Chẳng hạn **90 Hz có ngân sách khoảng 11,1 ms**, trong khi một game mobile 30 FPS có ngân sách ~33,3 ms. Ngưỡng phải do **target hardware, thiết kế và SLA** xác nhận.

### 13.3. Tạo alert hữu dụng

- Alert theo **release/build**, không gộp cả phiên bản cũ trong mẫu.
- Có **minimum volume** (ví dụ ≥200 eligible sessions/24h) để giảm false positives; đây chỉ là ngưỡng lab.
- Chia **device/OS/graphics API**; một lỗi xảy ra với GPU riêng có thể bị che nếu xem overall.
- Dùng **baseline trước rollout** và so cùng phân bố platform. Canary 5% users chưa chắc đại diện đúng region/device mix.
- Khi alert nổ, nối tới **runbook + owner + buildId + top crashes + top load failures**, không gửi “CPU đỏ” mà thiếu bối cảnh.
- Có cơ chế **tạm dừng hoặc giảm sampling** khi sender gây overhead/network bất thường, không làm telemetry trở thành nguồn lỗi mới.

## 14. Rollout, sự cố và khôi phục: quy trình vận hành có đo lường

Giả sử team phát hành bản `1.2.3` có Addressables remote catalog mới. Sau canary, load-blocked rate của `Level_03` tăng; crash-free users vẫn tốt. **Không tuyên bố release lành mạnh chỉ dựa vào crash-free rate.**

```mermaid
flowchart TD
    A["Build + symbols + versioned manifest"]
    B["Internal device smoke tests"]
    C["Small canary rollout"]
    D{"Health & behavior gates PASS?"}
    E["Increase rollout gradually"]
    F["Freeze rollout + triage"]
    G{"Safe rollback available?"}
    H["Rollback config/content/app rollout"]
    I["Hotfix with verified repro"]
    J["Compare post-change cohorts"]
    A --> B --> C --> D
    D -->|"Yes"| E
    D -->|"No"| F
    F --> G
    G -->|"Yes"| H --> J
    G -->|"No"| I --> J
    J --> D
```

### 14.1. Triage theo mức ảnh hưởng

| Mức (minh họa) | Tình trạng | Hành động ban đầu |
| --- | --- | --- |
| **SEV-1** | Không thể mở game, mất save/data, phần lớn người chơi bị chặn. | Tạm dừng rollout, incident commander, rollback/hotfix và thông báo. |
| **SEV-2** | Crash/load blocked của một cohort đáng kể, nền tảng/thiết bị cụ thể. | Freeze nhóm bị ảnh hưởng, tìm repro và fix có targeted rollout. |
| **SEV-3** | Stutter hoặc một step tutorial giảm chuyển đổi, còn workaround. | Prioritize theo reach/severity, điều tra theo build và segment. |
| **SEV-4** | Telemetry field thiếu, dashboard mâu thuẫn nhưng gameplay ổn. | Sửa event schema/pipeline, tránh quyết định sai vì số liệu thiếu. |

**Tùy chọn rollout** phụ thuộc app store, platform, backend và remote config. Rollback **content catalog** chỉ an toàn khi catalog/bundles còn tương thích, save schema không phá backward compatibility và CDN còn giữ artifact cũ. **Không đảm bảo mobile store có thể “rollback binary” ngay lập tức**; có thể phải tạm dừng phased rollout, phát hotfix hoặc server-side mitigation.

### 14.2. Một vòng điều tra mẫu

1. **Detect:** alert cho `buildId=android-1238-4f91a2c`, `sceneId=Level_03`, `blocked_load_rate` tăng.
2. **Scope:** chỉ Android/Vulkan? Gặp tất cả catalog mới hay một asset group? Có xảy ra sau reconnect/offline?
3. **Correlate:** ghép `operationId`/`contentVersion` từ client với CDN status, server logs và Addressables provider errors (đã loại PII).
4. **Reproduce:** thiết bị tương đương, cold cache, slow network, low storage, background/resume, mở/đóng scene nhanh.
5. **Fix:** sửa asset key/catalog/CDN/cache/release config; thêm fallback UI và retry giới hạn; nếu cần hotfix có regression test.
6. **Verify:** trên cùng thiết bị/OS/build target, check blocked operations giảm, p95 load time không xấu đi, không phát sinh memory leak.
7. **Roll forward:** canary mới, so cùng cohort/version và thời gian; lưu incident timeline, owner và root-cause evidence.

**Đừng sửa một chỗ chỉ vì nó tạo log rõ nhất**. Một lỗi `Addressables.LoadAssetAsync` báo `InvalidKeyException` có thể là code trỏ sai key, nhưng cũng có thể do catalog mismatch sau một release. Cần đối chiếu **buildId + contentVersion + operation context** trước khi thay asset/Scene tùy tiện.

## 15. Quyền riêng tư, overhead và an toàn telemetry

### 15.1. Phân biệt Diagnostics và Analytics hành vi

Theo tài liệu Developer Data của Unity, Diagnostics có thể thu **Essential Data** khi Diagnostics Data được bật; các loại dữ liệu khác có **Collection Settings**, Usage Settings và end-user controls riêng. **Không tự giả định một Toggle trong game tắt được toàn bộ diagnostics của engine**. Các sự kiện **hành vi** như funnel có thể cần **đồng ý hoặc cơ sở pháp lý phù hợp tùy thị trường và SDK**, kiểm trước khi upload.

| Rủi ro | Thiết kế giảm thiểu |
| --- | --- |
| Event chứa email/token/save/đường dẫn thiết bị. | Schema allowlist, sanitizer, không gửi raw exception/stack qua analytics hành vi. |
| Thu ở người chưa đủ tuổi không đúng chính sách. | Eligibility gate theo khu vực/tuổi, SDK-specific configuration và parental rules. |
| Một SDK tự gửi dữ liệu trước UI consent. | Kiểm startup network flow và project-level SDK configuration từ lúc mở app. |
| Mỗi frame gửi một network request. | Aggregation theo cửa sổ, sampling, bounded offline queue và backoff. |
| Crash xảy ra trước khi flush queue. | Dùng native/platform diagnostics; không hứa telemetry client luôn complete. |
| Event ID không ổn định hoặc nhận dạng người dùng quá mức. | ID phạm vi cần thiết, retention, access control và request deletion workflow. |
| Remote telemetry server lỗi 500/timeout. | Không block main thread hoặc gameplay; giới hạn queue và retry có ngân sách. |
| Logs làm lộ bí mật/screenshot. | Ẩn/redact identifiers, role-based access và hạn chế retention. |
| Symbol files bị truy cập không đúng. | CI secret manager, artifact access, không nhúng symbols nhạy cảm vào Client vô tội vạ. |

### 15.2. Theo dõi chi phí của chính telemetry

- Số **events/second** và bytes uploaded/DAU, theo build.
- Thời gian xử lý callback/log hook, CPU và GC tăng khi bật/tắt telemetry.
- Số event bị **drop do sampling/quota/consent**; dashboard cần hiểu missingness.
- Tỷ lệ retries của upload, queue depth/offline backlog và độ trễ nhận dữ liệu.
- Sự kiện quá nhiều cardinality (mỗi URL/token/random string thành một dimension) dễ làm dashboard/chi phí bùng nổ.
- Đừng gửi raw screenshots/replay từ máy người chơi mặc định; cần consent riêng và kiểm dữ liệu nhạy cảm.

### 15.3. Thiết bị đích và những hoàn cảnh dễ bỏ sót

| Điều kiện | Vì sao phải kiểm |
| --- | --- |
| Máy Android RAM thấp + GPU yếu. | OOM/system kill, texture memory, shader startup, thermal throttling. |
| iOS sau update OS/GPU driver. | Lỗi native riêng nền tảng, dSYM và hang reports. |
| Điện thoại nóng/pin yếu/background. | CPU/GPU throttling và lifecycle/network session khác test Editor. |
| Wifi → 4G → mất mạng → có mạng lại. | Retry, Addressables cache, telemetry upload queue, login/session expiry. |
| Storage gần đầy, cache cũ. | Download/content catalog có thể fail và không còn chỗ ghi cache. |
| Đổi locale/quality/render pipeline setting. | Text fallback, shader permutations, asset group và memory budget khác. |
| Console/desktop ở ổ đĩa chậm. | Disk IO và antivirus có thể làm loading dài dù FPS gameplay tốt. |
| XR 72/90/120 Hz. | Ngân sách frame time khác, lỗi dropped/reprojected frames cần chỉ số chuyên biệt. |

## 16. Ma trận kiểm thử chấp nhận sau phát hành

Tất cả ca dưới đây nên được chạy trên **test project / sandbox telemetry** hoặc môi trường có quyền thích hợp; không tạo crash/test data trong pipeline của người dùng production nếu chưa có quy trình.

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| O01 | Build có commit mới nhưng cùng `Application.version`. | `buildId` khác, dashboards tách đúng cohort. |
| O02 | Remote Addressables catalog thay đổi, binary không đổi. | `contentVersion` xuất hiện đúng trong lỗi tải. |
| O03 | QA cố tình tạo managed exception có kiểm soát. | Diagnostics nhận đúng project/build/context, không lộ secrets. |
| O04 | Native crash thử trong environment an toàn. | Report symbolized bằng symbols khớp build. |
| O05 | Android main thread hang/ANR (test kiểm soát). | Android vitals/Diagnostics ghi nhận nếu thuộc platform coverage. |
| O06 | Build cũ Cloud Diagnostics nâng lên 6.2+. | Đường Diagnostics mới/config không mất dữ liệu đang cần theo retention; migration documented. |
| O07 | Dự án Unity 6.2–6.6 nâng cấp. | Diagnostics Collection được cấu hình rõ, không đoán default. |
| O08 | Dự án Unity 6.7+ linked Cloud. | Kiểm mặc định/Build Profile override đúng ý định. |
| O09 | Addressable key không tồn tại. | Emit load_failed có operationId, phân loại phù hợp, handle released. |
| O10 | Mất mạng giữa download, retry thành công. | Có fail attempt và recovered operation, **không** đếm blocked. |
| O11 | Người chơi Back trong khi load pending. | Không Instantiate Prefab khi callback muộn; handle released. |
| O12 | Load asset thành công, Scene activation vẫn bị treo. | Dashboard phân biệt asset load và ready-to-interact. |
| O13 | Thử load/cleanup 100 lần. | Không tăng retained references/memory theo từng attempt. |
| O14 | Frame sampler trên Player build target. | Có p50/p95/p99 và sample count hợp lệ; không ảnh hưởng FPS đáng kể. |
| O15 | Chuyển background/resume, frame dài. | Đánh dấu/lọc lifecycle, không báo GPU nghẽn mù quáng. |
| O16 | `ProfilerRecorder` counter không khả dụng. | -1/unknown, không gửi giả 0 byte memory. |
| O17 | Error được log ở worker thread. | Callback dùng Interlocked, không gọi Unity main-thread API. |
| O18 | Một exception log lặp 20 lần. | Pulse counts đúng; **không coi là 20 native crashes**. |
| O19 | Tutorial step callback lặp. | Unique per run-step, funnel không tăng ảo. |
| O20 | User rời app mà không gửi completion event. | Không tự coi abandoned không có logic/cửa sổ quan sát. |
| O21 | Telemetry tùy chọn bị từ chối. | SDK adapter không gửi hành vi; diagnostics riêng theo policy đúng. |
| O22 | App không có Internet nhiều giờ. | Queue bounded, không leak memory, có drop/backoff hợp lệ. |
| O23 | Mẫu canary nhỏ có một crash. | Không rollback chỉ từ tỷ lệ nhiễu nếu chưa đủ evidence/min volume. |
| O24 | Device tier thấp có p95 xấu dù overall tốt. | Alert/triage theo model/tier, không chỉ trung bình toàn cục. |
| O25 | iOS crash không có stack readable. | Kiểm dSYM/UUID và symbol upload của build chính xác. |
| O26 | Android vitals crash rate khác Dashboard event count. | Đối chiếu **mẫu số/coverage**, không kết luận một bên sai. |
| O27 | Server báo CDN 404 cho một catalog version. | Correlation build/content/operation chỉ ra nhóm bị ảnh hưởng. |
| O28 | Rollback content khi save schema đã đổi. | Gate chặn rollback không tương thích; có kế hoạch hotfix/forward. |
| O29 | UI gửi liên tục error events khi mạng không ổn định. | Sampling/aggregation giới hạn overhead và dữ liệu nhạy cảm. |
| O30 | Fix được canary và tăng rollout. | So chỉ số ở cohort tương đương, không chỉ sau một phiên test. |

### 16.1. Kế hoạch kiểm thực nghiệm

1. Chọn ít nhất **một Android RAM thấp**, **một Android trung/cao**, **một iPhone phù hợp** (nếu target hỗ trợ), và một PC cấu hình thấp.
2. Thử **cold launch, warm launch, offline load, corrupted/missing catalog, low storage, background/resume, low-memory pressure**.
3. Test **Developer/Profiling build** để tìm bottleneck; kiểm **Release build tương ứng** cho trải nghiệm thật, tránh so khác cấu hình.
4. Đối chiếu **Unity Diagnostics + Android vitals/Xcode Organizer + backend/CDN** theo build và thời điểm.
5. Tạo artifact kiểm thử: build manifest, symbols upload receipt, test device table, load failure log, frame percentile summary, funnel/cohort report.
6. Chỉ gọi **PASS** khi evidence đầy đủ; ghi rõ signal nào không quan sát được do quyền/SDK/platform coverage.

### 16.2. Lắp Scene `OperationsLab` và thử trong môi trường QA

1. Tạo Prefab nhẹ `Assets/Operations/LoadTestPrefab.prefab` rồi đánh dấu **Addressable** với address key `level-demo`. Kiểm Asset Groups đã build cho target Player cần thử.
2. Tạo GameObject `HealthRouter` gắn `HealthEventRouter`, rồi tạo `LoadProbe` (script `AddressableLoadProbe`, địa chỉ `level-demo`), `FrameProbe` (script `FrameTimeWindowProbe`), `ErrorProbe` (script `ErrorPulseCounter`) và `TutorialProbe` (script `TutorialFunnelProbe`). Kéo cùng reference `HealthRouter` vào các component.
3. Trong **sandbox QA đã duyệt quyền thu thập**, một thành phần test setup có thể gọi `SetOptionalTelemetryPermission(true)`. Không tự bật quyền này trong bản phát hành; code lab **chỉ in event ra Editor/Development Build** và không upload mạng.
4. Tạo UI Buttons **Start Load**, **Retry**, **Back/Abandon** gọi `BeginNewOperation("op-test-001")`, `Retry()`, `Abandon()`. Để chạy lượt khác, tạo **ID mới**, không dùng cùng ID cho hai hoạt động độc lập.
5. Đổi address key thành `missing-level-demo` để giả lập **failure**; thử Retry, kiểm console có event `load_failed`, handle được release và UI có đường Back. Khôi phục key thật, kiểm event `load_succeeded` và `load_recovered` khi cùng operation retry sau lỗi.
6. Dùng console/Play Mode test gọi `StartTutorial("tutorial-test-001")`, rồi `CompleteStep(1..N)` và gọi lặp một step để kiểm không đếm hai lần. Đo frame window khi vào Scene gameplay, kiểm các trường `FrameCount`/p95.
7. Khi đã chạy Play Mode ổn, tạo **Development Build trên Android/iOS/PC đích** để đo behavior và kiểm vòng đời background/reopen. Chỉ khi đã kiểm privacy, symbols và SDK configuration mới nối `IHealthEventSink` tới backend/Analytics thực.

**Với thao tác QA gây native crash/ANR**, dùng một **build nội bộ và thiết bị test**, không cố ý làm treo thiết bị người chơi thật hoặc phá dữ liệu production. Đối với crash injection, dùng phương pháp kiểm thử chính thức phù hợp SDK/platform.

## 17. Troubleshooting: từ triệu chứng đến root cause

| Triệu chứng | Nguyên nhân khả dĩ | Cách điều tra |
| --- | --- | --- |
| Không có crash reports dù người dùng báo game thoát. | Diagnostics chưa bật/link sai project, thiếu network, OS kill không report. | Build Profile/Cloud linkage, platform crash logs, test controlled exception. |
| Cloud Diagnostics cũ không hiện dữ liệu mới. | Project đã migrate sang Unity Diagnostics. | Xem Diagnostics Dashboard và hướng dẫn migration, không tìm nhầm trang cũ. |
| Stack native toàn địa chỉ hex. | Symbols chưa upload hoặc không khớp đúng binary/ABI. | Build manifest, dSYM UUID/Android symbols, upload status. |
| ANR tăng nhưng crash-free users vẫn cao. | Hang khác crash, báo cáo theo nguồn/platform khác. | Xem Android vitals/Diagnostics ANR, CPU/blocking thread. |
| Load thất bại với missing key. | Catalog/key/version mismatch hoặc key không có. | So build/content version và Addressables catalog. |
| Trên máy dev tải được, trên Player lỗi. | Remote URL/credentials/cache khác, missing catalog/bundle. | Clean Player, cold cache, network/CDN status. |
| Người chơi Back nhưng Prefab vẫn xuất hiện. | Async callback đến muộn không check stale/abandoned. | Guard operationId/state, release handle khi không còn owner. |
| Memory tăng sau mỗi retry. | Addressables handle hoặc GameObject chưa release/destroy. | Addressables refcount/lifecycle, Unity Memory Profiler. |
| Gameplay giật nhưng FPS trung bình đẹp. | p95/p99 frame time xấu, shader/GC spikes, GPU wait. | Frame time histograms, CPU/GPU profiles, device thermals. |
| Frame p95 của tier thấp xấu nhưng dashboard overall tốt. | Segment bị che trong aggregate. | Filter device tier/graphics API/scene. |
| GC Used Memory hiển thị 0/NaN bất ngờ. | Counter invalid hoặc units sai. | `ProfilerRecorder.Valid`, units, Unity version. |
| Bật instrumentation thì FPS giảm. | Logging/sending quá thường, allocations/callback overhead. | Bounded ring buffers, aggregate windows, sample rate. |
| Funnel báo người bỏ ở Step 2 nhưng chỉ có event mất. | Upload fail, consent denied, app background, thiếu data. | Coverage/censoring, session stitching, verify instrumentation. |
| Tutorial completed count lớn hơn started. | Duplicate events hoặc mixing cohorts. | Unique tutorialRunId + schema/build filtering. |
| Có token/email trong crash metadata. | Thêm raw exception/request headers. | Redaction, schema allowlist, access/retention audit. |
| Rollback không giảm lỗi tải. | CDN catalog cached, build incompatible, session vẫn dùng manifest cũ. | ContentVersion/ETag/cache, forward-compatible fix strategy. |
| Crash rate tăng sau rollout nhưng chỉ một model. | Native plugin, driver/API, memory khác. | Symbolized signature, graphics API/model/OS segment. |
| Dashboard hai nơi báo tỷ lệ khác. | Khác user/session denominators, consent/SDK sampling hoặc time windows. | Viết công thức và cohort rõ trước khi so. |
| Sự kiện gameplay báo thành công trước khi Scene có thể bấm. | Đo `load_completed` thay cho ready-to-interact. | Instrument scene activation + UI/input readiness. |

**Trình tự debug hữu ích:** **buildId/contentVersion → Diagnostics/platform coverage → crash signature/symbols → operation/scene breadcrumbs → on-device repro → Profiler/memory/network → event definitions/denominators → mitigation/release gates**. Không xóa cache hoặc thay shader trước khi xác định dữ liệu nào chứng minh giả thuyết.

## 18. Bài tập tự kiểm tra

Các tình huống độc lập và số liệu **do bài đặt**, không phải giá trị quan sát thực tế từ một game.

### Bài 1 — Crash-free users

Trong một ngày quan sát **1.000 users đủ điều kiện**, 18 users có ít nhất một crash và hệ ghi **26 crash events**. Tính crash-free users và giải thích vì sao 26 không phải số users bị ảnh hưởng.

### Bài 2 — Crash và ANR

Game Android không thoát nhưng giao diện đứng hình nhiều giây, người chơi thấy hộp thoại ứng dụng không phản hồi. Cần tìm **crash** hay **ANR**? Một exception log trong Unity có chứng minh ANR không?

### Bài 3 — Unity 6.2–6.6 upgrade

Một project cũ nâng lên Unity 6.4, linked Cloud nhưng chưa bật Diagnostics Data trong Editor. Team cho rằng “Unity 6 tự bật hết”. Cần kiểm gì?

### Bài 4 — Symbolication

iOS crash stack chỉ có địa chỉ máy; CI lưu dSYM của **build B** nhưng báo cáo thuộc **build A**. Có thể sử dụng dSYM B để giải đúng không? Phải đối chiếu gì?

### Bài 5 — Lỗi tải có retry

Một thao tác tải có **attempt 1 failed**, **attempt 2 succeeded**, người chơi vào Level được. Tính failed attempts, successful attempts và blocked operations.

### Bài 6 — Cancel trước callback

Người chơi rời Loading Screen khi Addressables operation chưa xong, callback success đến sau đó. Script nên Instantiate Prefab hay release handle? Nếu op vẫn đang chạy thì lúc rời Scene cần làm gì với ownership?

### Bài 7 — p95 frame time

Trong một cửa sổ gameplay, p50 = **16,8 ms**, p95 = **42 ms**, p99 = **90 ms**. FPS trung bình 60 có đủ kết luận trải nghiệm mượt không? Tín hiệu nào cho thấy stutter?

### Bài 8 — Tutorial funnel

Có 1.000 unique tutorial started và 610 unique completed theo cùng cohort. Completion là bao nhiêu? Vì sao không thể kết luận ngay tất cả 390 lượt còn lại là “người bỏ cuộc”?

### Bài 9 — Quyền riêng tư

Nhóm đề xuất gửi email, URL kèm token và toàn bộ stack exception vào Analytics để debug. Cần sửa cách thiết kế như thế nào? `Application.logMessageReceivedThreaded` có nên upload trực tiếp qua thread callback không?

### Bài 10 — Canary rollback

Sau canary patch, `Level_03` load-blocked tăng nhưng crash-free users vẫn bình thường. Nên kiểm gì trước khi tăng rollout? Nếu content catalog cũ không tương thích save schema mới, có được rollback đơn giản không?

### Tự đối chiếu

1. **Bài 1:** Crash-free users = `(1000−18)/1000×100%=98,2%`; 26 là **số crash events**, một user có thể crash nhiều lần.
2. **Bài 2:** Đây là **ANR/hang** theo OS, không phải crash. Một managed exception chỉ chứng minh có lỗi được log, không tự xác định ANR.
3. **Bài 3:** Unity 6.2–6.6 **existing upgraded projects** cần kiểm/bật Diagnostics Data trong Editor, kiểm Cloud linkage, Build Profile override và Dashboard settings.
4. **Bài 4:** Không. Dùng **đúng dSYM/UUID của binary build A**, lưu symbols cùng build manifest và xác minh upload/symbolication.
5. **Bài 5:** **1 failed attempt**, **1 successful attempt**, **0 blocked operations** nếu đã recover và người chơi vào Level.
6. **Bài 6:** Không Instantiate; đánh dấu abandoned/stale, để callback hoàn tất **release đúng handle một lần**. Không giả định hủy UI là hủy network transfer.
7. **Bài 7:** Không. **p95=42 ms, p99=90 ms** thể hiện tail frames dài dù FPS trung bình có thể đẹp; cần profile CPU/GPU/GC/thermal để tìm nguyên nhân.
8. **Bài 8:** `610/1000=61%`; 390 còn lại có thể chưa hoàn thành, thiếu mạng/consent, bị censor hoặc churn, phải định nghĩa cửa sổ quan sát.
9. **Bài 9:** Schema allowlist, dùng failure classes/correlation ID không nhận dạng, raw stack để trong diagnostics được kiểm quyền nếu cần. Threaded log callback chỉ cập nhật dữ liệu **thread-safe**, không gọi Unity/SDK không bảo đảm thread safety.
10. **Bài 10:** Tạm dừng rollout, đo `buildId + contentVersion + network/CDN + blocked operations + device cohorts`, tìm repro. Nếu không tương thích save/catalog, **không rollback mù quáng**; chọn fix/forward migration phù hợp.

## 19. Checklist bàn giao, nguồn tham khảo và tổng kết

### 19.1. Checklist trước khi mở rollout

- [ ] Có `appVersion`, **buildId duy nhất**, commit ID, Unity version, graphics API và `contentVersion` trong manifest.
- [ ] Unity Cloud Project đúng môi trường; Diagnostics Data **được cấu hình theo Unity 6.2–6.6/6.7+**, không suy theo tên “Unity 6”.
- [ ] Quyền thu thập/retention và **Diagnostics vs Analytics** được rà với privacy policy/SDK thực tế.
- [ ] Crash/exception/ANR được phân biệt; có test thu report trên **Player build thật**.
- [ ] Android native symbols và iOS dSYM khớp binary, CI giữ/upload receipts theo build ID.
- [ ] Android vitals/Apple Organizer và Unity Diagnostics được đối chiếu **đúng mẫu số và coverage**.
- [ ] Asset load có `operationId`, attempt, content version, elapsed, status và failure class đã chuẩn hóa.
- [ ] Có **Retry giới hạn, Abandon, stale callback guard, Release handle** cho thành công/thất bại.
- [ ] Phân biệt load asset, scene activation và **ready-to-interact**, không chỉ đo spinner.
- [ ] Đã đo **p50/p95/p99 frame time** trên device tiers, kiểm platform profiler khi nghi CPU/GPU bottleneck.
- [ ] Performance samples có frame/sample count và thời gian cửa sổ; counter không khả dụng được đánh dấu unknown.
- [ ] Log hook threaded không gọi Unity main-thread APIs, raw stack không bị đẩy vào behavior telemetry.
- [ ] Gameplay events có schema/consent/dedup và định nghĩa đúng **unique runs, sessions, users, attempts**.
- [ ] Funnel không gộp thiếu event vào churn nếu chưa có quan sát đủ thời gian/coverage.
- [ ] SDK sender có sampling, bounded queue, backoff, data minimization và không làm nghẽn gameplay.
- [ ] Canary/rollout có **baseline + segmentation + min volume + stop/go gates** do nhóm xác nhận.
- [ ] Rollback remote config/content được kiểm tương thích save schema, bundles và người chơi đang online.
- [ ] Có runbook triage: owner, incident severity, build/artifact/symbol IDs, mitigation và validation.
- [ ] Smoke test **Android, iOS (nếu target), PC, mạng yếu, offline, cold cache, low memory, background/resume** đã có evidence.
- [ ] Không tuyên bố release đạt chỉ vì Editor không có exceptions hoặc một dashboard không hiện crash.

### 19.2. Tài liệu chính thức (kiểm theo Editor/SDK và ngày phát hành)

- [Unity — View Diagnostics for your project](https://docs.unity.com/en-us/cloud/developer-data/diagnostics): crash/exception, telemetry, Android ANR và defaults theo Unity 6.2–6.6/6.7+.
- [Unity — Configure diagnostics in the Editor](https://docs.unity.com/en-us/cloud/developer-data/configure-diagnostics-editor): Project Settings và Build Profiles overrides.
- [Unity — Developer Data collection settings](https://docs.unity.com/en-us/cloud/developer-data/collection-settings): Essential Data, Additional Recommended Data, lựa chọn thu thập.
- [Unity — Migrate Cloud Diagnostics](https://docs.unity.com/en-us/cloud-diagnostics/migration): nhánh Cloud Diagnostics deprecation và Diagnostics mới.
- [Unity — Upload symbol files](https://docs.unity.com/en-us/cloud/developer-data/upload-symbol-files): symbolication, iOS dSYM/UUID.
- [Unity — Upload symbols through CI/CD](https://docs.unity.com/en-us/cloud/developer-data/upload-symbol-files-ci): service account và `usymtool`.
- [Unity — ProfilerRecorder API](https://docs.unity.com/en-us/engine/6000.7/script-reference/unity/profiling/profilerrecorder): counter API cho Editor/Player, kể cả Release khi hỗ trợ.
- [Unity — Application.logMessageReceivedThreaded](https://docs.unity3d.com/ScriptReference/Application-logMessageReceivedThreaded.html): callback có thể chạy nhiều thread.
- [Unity — Addressables async operation handles](https://docs.unity.cn/Packages/com.unity.addressables%403.0/manual/AddressableAssetsAsyncOperationHandle.html): status, completed, releasing failed handles.
- [Unity — Addressables AsyncOperationHandle API](https://docs.unity.cn/Packages/com.unity.addressables%403.1/api/UnityEngine.ResourceManagement.AsyncOperations.AsyncOperationHandle.html): OperationException, Status và handle lifetime.
- [Google — Android vitals crashes](https://developer.android.com/google/play/vitals/crash): user-perceived crash rates, cách tính và policy.
- [Google — Android ANRs](https://developer.android.com/games/optimize/vitals/anr): ANR và mức ảnh hưởng trải nghiệm.
- [Apple — Xcode Organizer responsiveness](https://developer.apple.com/documentation/xcode/analyzing-responsiveness-issues-in-your-shipping-app): hangs/metrics theo devices.
- [Apple — Symbolicating crash reports](https://developer.apple.com/documentation/xcode/adding-identifiable-symbol-names-to-a-crash-report): giải crash stacks bằng symbols.

**Ghi nhớ:** crash, lỗi tải, frame time và hành vi là **những tín hiệu khác nhau**. Crash reporter cần symbols đúng build, tải cần state machine/handle cleanup, performance cần phân vị trên thiết bị thật và funnel cần event schema/mẫu số được định nghĩa. Chỉ quan sát một số “FPS 60” hoặc “không thấy crash” **không đủ** để tuyên bố game ổn định sau phát hành.

Trong **GAME_UNITY**, vòng vận hành lặp lại là **build + symbols + content manifest → thiết bị thật/canary → Diagnostics/Addressables/performance/behavior telemetry → phân nhóm theo build/device → điều tra có bằng chứng → canary hotfix hoặc rollback an toàn → xác nhận lại trên cùng cohort**. Một đội vận hành tốt không chỉ thu thật nhiều dữ liệu: họ biết **dữ liệu nào có thể tin, dữ liệu nào bị thiếu, hành động nào giảm rủi ro cho người chơi và làm sao kiểm chứng kết quả**.


