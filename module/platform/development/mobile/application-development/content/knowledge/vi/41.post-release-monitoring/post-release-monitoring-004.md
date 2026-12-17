# Theo dõi startup, độ trễ màn hình và thành công của API

Ứng dụng di động có thể phát hành thành công, tỷ lệ crash thấp, nhưng người dùng vẫn cảm thấy “mở quá lâu”, “nhấn vào ghi chú rồi chờ mãi” hoặc “ứng dụng báo đã đồng bộ nhưng nội dung không xuất hiện trên máy khác”. Các trường hợp này không nhất thiết tạo crash, ANR hay HTTP 5xx rõ rệt. Sau khi phát hành, đội phát triển cần đo **thời gian từ khi khởi động đến lúc có thể thao tác**, **độ trễ của từng màn hình/tương tác**, và **tỷ lệ API thực sự hoàn thành tác vụ nghiệp vụ**, đồng thời biết **phiên bản nào, trên thiết bị nào, với chất lượng mạng nào** đã gặp vấn đề.

Bài học thuộc chương **Giám sát sau phát hành** trong mô-đun **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền, đồng thời đánh giá khi nào nên chọn giải pháp đa nền tảng. Đề bài trực tiếp là **“Theo dõi startup, độ trễ màn hình và thành công của API”**. Mục đích là xây được vòng giám sát có thể hỗ trợ quyết định release và xử lý sự cố, không chỉ là thêm một thư viện analytics.

> **Nguyên tắc xuyên suốt:** không được gọi một màn hình “đã load” khi người dùng chưa thể thao tác, gọi API “thành công” khi chỉ nhận HTTP 202 nhưng nghiệp vụ chưa hoàn tất, hoặc nói bản phát hành tốt hơn chỉ vì median đẹp trong khi p95 xấu. Mỗi chỉ số phải có **định nghĩa sự kiện, đồng hồ, cửa sổ, mẫu số, phiên bản app, nguồn dữ liệu và mức độ hoàn chỉnh**.

Các số liệu, IDs, versionCodes, thresholds, timestamps, mẫu event và kết quả mô phỏng trong bài đều là **dữ kiện học tập giả định**, không phải quan sát từ người dùng hay dashboard thật. Các API và giao diện đo của Android, iOS, Apple và thư viện giám sát thay đổi theo phiên bản; dự án cần đối chiếu tài liệu đúng SDK/toolchain đang dùng. Mọi lệnh/mã trong bài **chưa được biên dịch hoặc thực thi**.

## 1. Mục tiêu và kết quả cần đạt

Sau bài này, người học có thể:

1. Phân biệt **cold/warm/hot launch** và các thời điểm Android **time to initial display (TTID)**, **time to full display (TTFD)** với trải nghiệm màn hình “đã dùng được”.
2. Nêu các điểm tương đồng và khác biệt giữa Android app startup metrics và iOS app launch/scene activation/MetricKit.
3. Định nghĩa **screen transition latency**, **tap-to-interactive**, **content-ready**, **first meaningful content** và frame rendering/jank mà không trộn chúng.
4. Tính các percentile **p50/p90/p95/p99** theo phương pháp được công bố; hiểu tail latency, sample size và outliers.
5. Phân biệt **thành công của HTTP attempt**, **thành công của logical API request**, **thành công của user operation** và **thành công end-to-end của workflow ngoại tuyến**.
6. Xử lý đúng các trạng thái HTTP 200/201, 202, 204, 304, 401/403, 409, 429, 5xx, timeout, retry, cancel và background pending theo hợp đồng nghiệp vụ.
7. Phân tầng metrics theo **versionCode/build number, OS, thiết bị, RAM, mạng, khu vực, launch type, màn hình, route, feature flag và backend revision**.
8. Thiết kế instrumentation bảo vệ quyền riêng tư, không log token, note text, ảnh, vị trí hoặc dữ liệu phân biệt cá nhân không cần thiết.
9. Phân biệt latency trên máy, DNS/TLS/transport, server processing, cache và queued offline time; liên hệ nguồn Android/iOS và backend.
10. Tạo dashboard post-release có freshness, sampling/coverage, cỡ mẫu, numerator/denominator, threshold được phê duyệt và lịch sử hành động.
11. Chọn quyết định **GO/HOLD/HALT/INVESTIGATE/HOTFIX** theo bằng chứng, không giả halt sẽ rollback máy đã cập nhật.
12. Viết test cho metric aggregator/state machine, device scenarios, server receipts và tình huống khó như process death/account switch.

## 2. Tình huống xuyên suốt: “Nhật ký hiện trường”

App **Nhật ký hiện trường** cho kỹ thuật viên tạo ghi chú, chụp ảnh, xem danh sách công việc và lưu nháp ngoại tuyến. Tại công trường, mạng có thể rất yếu; khi có kết nối, ứng dụng đồng bộ bản nháp lên máy chủ và chỉ báo **SYNCED** khi nhận được bằng chứng kết quả hợp lệ từ server.

### 2.1. Định danh phát hành giả định

| Trường | Android | iOS |
|---|---|---|
| Application identity | `com.example.fieldjournal` | `com.example.fieldjournal.ios` |
| Bản nền `V0` | `3.6.0`, `versionCode=360100` | `3.6.0`, `CFBundleVersion=36010` |
| Bản mới `V1` | `3.7.0`, `versionCode=370100` | `3.7.0`, `CFBundleVersion=37010` |
| Release ID | `REL-MON-125-AND` | `REL-MON-125-IOS` |
| Thời gian đánh giá | `W0` trước, `W1` sau phát hành | Phân tích riêng từng OS |
| Luồng quan trọng | Splash → danh sách ghi chú → mở note → sync | Tương tự về nghiệp vụ, API đo riêng |
| Data fixture | `NOTE-125`, `OP-125` | Cùng tên **chỉ trong ví dụ**, không phải cùng thiết bị |
| Backend | `API-rev-18` | Có thể cùng backend, phân tích client riêng |

**Không cộng chung Android startup time với iOS startup time rồi gọi một p95 native hợp lệ.** TTID Android, launch metric iOS và screen-visible event trong app có thể khác điểm bắt đầu/kết thúc, khả năng thu và population.

### 2.2. Hai cửa sổ quan sát

```text
W0: baseline V0, same source and measurement contract
W1: post-release V1, later independent observation window

Client cohorts:
  Android V0/versionCode 360100
  Android V1/versionCode 370100
  iOS V0/build 36010
  iOS V1/build 37010

Workflow:
  open app -> notes list -> open NOTE-125
  -> edit offline -> enqueue OP-125
  -> reconnect -> server verifies and commits -> client shows SYNCED
```

W0 và W1 là **cửa sổ khác nhau**; một người dùng có thể xuất hiện trong cả hai. Tính unique users của từng ngày **không thể** cộng lại để suy ra unique users xuyên ngày nếu không có phép khử trùng lặp được phép. Số mẫu start, số sessions, số screen transitions, số API attempts và số unique operations cũng **khác nhau**.

### 2.3. Bảng vấn đề cần điều tra

| Câu người dùng nói | Metric có thể giúp | Điều không được tự suy |
|---|---|---|
| “Mở app chậm” | Cold/warm/hot startup, TTID/TTFD, first usable screen | Mọi launch đều cold |
| “Chạm ghi chú đứng hình” | Tap-to-content, main thread/rendering frames, database query | Lỗi chắc do mạng |
| “Chờ vòng quay mãi” | Screen data-ready, request latency, timeout/retry, offline state | Spinner không crash = bình thường |
| “Báo đã lưu nhưng máy khác không thấy” | Operation server receipt, outbox reconciliation, conflict state | HTTP 202 = SYNCED |
| “Hôm qua ổn, hôm nay chậm” | Version/build, backend deploy, feature flags, device/region/network | V1 chắc là nguyên nhân |
| “Máy cũ mới lỗi” | API level/RAM/OS/device cohort, memory, frame jank | Overall p50 đủ đánh giá |

## 3. Thiết lập hợp đồng đo trước khi cài instrumentation

### 3.1. Metric contract là gì?

Một metric contract phải ghi:

```yaml
schema: synthetic-perf-metric-contract-v1
name: notes_list_tap_to_usable_ms
platform: android
appVersionCode: 370100
startEvent: user_taps_notes_navigation
endEvent: notes_list_content_is_rendered_and_interactive
durationClock: monotonic_same_process
unit: millisecond
eligiblePopulation: actual_navigation_attempts
resultStates: [COMPLETED, CANCELED, FAILED, TIMED_OUT]
samplePolicy: document_rate_and_exclusions
window: UTC_calendar_day_with_source_freshness
privacyPolicy: no_note_text_no_auth_token
isSynthetic: true
```

**Đây là schema tự thiết kế để học**, không phải định dạng chính thức của Android vitals, MetricKit hoặc một vendor. Ở production, metric name phải có owner, schema version, tests và cảnh báo khi nguồn bị chặn/thiếu.

### 3.2. Bảy thuộc tính phải có

1. **Sự kiện bắt đầu:** app process creation, Activity start, scene activation, tap, route request, API attempt hay logical operation creation?
2. **Sự kiện kết thúc:** first window shown, meaningful data visible, input enabled, HTTP response, server ACK hay confirmed sync?
3. **Đơn vị/clock:** milliseconds hay seconds; wall-clock UTC để gắn thời điểm, monotonic để tính duration.
4. **Mẫu số/population:** launches, sessions, route transitions, requests, operations hay unique affected users?
5. **Bộ lọc:** platform, version/build, device, OS, network, source, feature flag, account migration/fresh install.
6. **Xử lý thất bại:** timeout/cancel/never-finished có bị loại khỏi latency success distribution hay tính vào failure rate riêng?
7. **Độ tin cậy:** sampling rate, consent coverage, data-as-of, completeness và minimum sample.

Khi đổi start/end event, không đặt hai điểm vào một biểu đồ không có annotation “metric contract changed”; biểu đồ sẽ tạo regression hoặc cải thiện giả.

### 3.3. Một số sự kiện không có duration hợp lệ

Ví dụ người dùng mở màn hình ghi chú, app bị hệ điều hành kill trước khi có `screen_usable`. Nếu chỉ lưu các durations có end event, distribution sẽ **bỏ sót những thao tác chậm và thất bại nhất**, tạo survivor bias. Cần thêm:

- `started_count` và `completed_count` theo cùng cohort.
- `failed/canceled/timeout/abandoned_count` với lý do.
- Time-to-complete percentile chỉ dành cho completed, kèm **completion rate**.
- Timeout threshold minh bạch; không thay failed duration bằng 0 ms.
- Link tới crash/ANR/jetsam nếu có mà không bắt buộc mọi sự kiện có stack.

Không biến “p95 completed=300 ms” thành “95% mọi thao tác hoàn thành trong 300 ms” khi 30% requests không hoàn thành.

### 3.4. Monotonic time và wall-clock

Khi đo cùng tiến trình, dùng clock monotonic phù hợp nền tảng để tính duration; hai timestamps UTC từ hệ thống/network khác nhau có thể lệch do clock sync. Wall-clock UTC dùng để gắn cửa sổ và điều tra timeline, không tự dùng để trừ latency nếu đồng hồ giữa client và server chưa đồng bộ.

Ví dụ:

```text
Client monotonic at tap:      10.000 seconds since boot
Client monotonic at usable:   11.450 seconds since boot
Duration:                    1.450 seconds = 1450 ms

Server wall-clock receive:    14:00:01.100 UTC
Client wall-clock tap:        14:00:00.200 UTC

Wrong:
  assume serverReceive - clientTap = network latency
  without clock sync and instrumentation semantics.
```

Duration qua process death/relaunch cần model **một attempt mới hoặc persisted span with safe semantics**, không so hai process-local timebases bừa bãi.

### 3.5. Release cohort không đồng nhất feature-exposed cohort

Một người cài V1 nhưng chỉ mở màn hình Settings **không có exposure** với tính năng lưu ảnh V1. Một người dùng V0 có thể đang chịu backend API-rev-18 thay đổi. Cần ghi **app binary identity**, **tính năng được sử dụng**, **flag/config revision** và **backend revision** khi được phép.

| Cohort | Định nghĩa | Dùng để |
|---|---|---|
| Released | Store cung cấp binary cho nhóm đủ điều kiện | Distribution scope, không trực tiếp đo latency |
| Installed | Thiết bị đã cài version/build | Adoption |
| Active | Người/thiết bị thực sự mở app trong window | User impact |
| Launch-attempted | Các lần khởi động đo được | Startup rate/latency |
| Screen-exposed | Các thao tác điều hướng thực sự bắt đầu | Tap-to-usable |
| API-attempted | HTTP/network attempts thực sự gửi | Transport/request outcomes |
| Operation-created | Ý định nghiệp vụ hình thành | End-to-end sync success |

**Không dùng số installed devices làm denominator cho API success** khi numerator là server ACK operations; không dùng số HTTP retry attempts làm denominator của user journey completion.

## 4. Startup trên Android: cold, warm, hot, TTID và TTFD

### 4.1. Ba loại startup không dùng chung một p95

| Loại launch | Bối cảnh điển hình | Vì sao khác nhau |
|---|---|---|
| **Cold** | Tiến trình app chưa tồn tại, hệ thống cần tạo process/application/activity | Tốn khởi tạo process, dependency graph, database, UI |
| **Warm** | Một số state/process còn, Activity/UI cần tái tạo hoặc phục hồi | Có thể tốn recreate view, restored state |
| **Hot** | App/process/Activity chủ yếu còn và quay lại foreground | Thường ít công việc hơn, nhưng vẫn có thể revalidate |

Các khái niệm cold/warm/hot do Android/tools định nghĩa trong ngữ cảnh đo. **Không giả “người dùng mở lần đầu trong ngày” luôn là cold launch**, hoặc lần trở về từ background luôn hot: OS có thể kill process do bộ nhớ, cấu hình, policy. Gắn loại launch từ nguồn SDK/measurement có định nghĩa, không suy bằng timestamp của lần trước.

### 4.2. TTID và TTFD có hai endpoint khác nhau

**TTID (time to initial display)** tập trung vào thời gian tới frame đầu tiên được hệ thống tính là hiển thị sau launch theo pipeline Android. **TTFD (time to full display)** thể hiện thời gian đến khi app báo **đã hiển thị đầy đủ theo logic của app**, thường liên quan `reportFullyDrawn()` hoặc API tương ứng, và yêu cầu app gọi **đúng điểm**. Không giả TTFD được tính tốt nếu app không instrument hoặc gọi sai.

```text
Cold launch begins
  |
  +--> process creation, Application init, Activity creation
  |
  +--> first visual frame / launch reported initially displayed
  |       TTID endpoint
  |
  +--> essential data loaded, critical content rendered
  |       app-defined full display checkpoint / TTFD endpoint
  |
  +--> user can tap, scroll, edit, save draft with stable behavior
          actual usability checkpoint (may differ from TTFD)
```

Một app có splash skeleton rất nhanh nhưng danh sách trống 4 giây có **TTID tốt và trải nghiệm kém**. Ngược lại, nếu yêu cầu download toàn bộ 100 ảnh trước khi gọi fully drawn, TTFD có thể tăng vô lý dù người dùng đã có thể sử dụng. Chọn điểm “fully drawn” theo **nội dung cần thiết cho tác vụ chính**, rõ cả trường hợp offline và cache.

### 4.3. Android vitals và công cụ đo trong dev

Các nguồn thường dùng:

- **Android vitals/Play Console:** phản ánh chất lượng khởi động và rendering trong population mà Play quan sát được theo khả năng/định nghĩa phiên bản sản phẩm; có độ trễ, giới hạn nhóm nhỏ.
- **Jetpack Macrobenchmark:** đo startup/performance trên thiết bị kiểm thử qua nhiều iterations, có thể dùng `StartupTimingMetric` và cấu hình startup mode phù hợp.
- **Perfetto/System Trace:** xem process scheduling, main thread, startup/render/IO, không chỉ một tổng duration.
- **Android Studio Profiler/CPU/Memory:** xem khởi tạo dependency, disk/network, allocations.
- **Custom app telemetry:** điểm “notes list usable” và business-ready nếu OS metrics không thể biểu diễn.

Đừng dùng một số Macrobenchmark trên một điện thoại trong lab như “production p95 Android” hoặc thay Play metrics; mục tiêu lab là **kiểm soát điều kiện và so regression**, production là **quan sát nhiều thiết bị với coverage đã biết**.

### 4.4. Mẫu Macrobenchmark minh họa

```kotlin
// Android benchmark module illustration; dependencies/config not shown.
@RunWith(AndroidJUnit4::class)
class FieldJournalStartupBenchmark {
    @get:Rule
    val benchmarkRule = MacrobenchmarkRule()

    @Test
    fun coldStartup() = benchmarkRule.measureRepeated(
        packageName = "com.example.fieldjournal",
        metrics = listOf(StartupTimingMetric()),
        iterations = 10,
        startupMode = StartupMode.COLD,
        setupBlock = {
            // Test setup must control app state and fixture data.
        }
    ) {
        pressHome()
        startActivityAndWait()
    }
}
```

Các imports/dependencies và baseline profile setup của project thật chưa được cung cấp; mã là **phác thảo test chưa chạy**, cần plugin androidx.benchmark.macro.junit4 và Android instrumentation/benchmark build đúng. Số 10 iterations là minh họa, không đủ để suy production p95. Benchmark instrumentation có thể cần API/device configuration và test rules riêng; không chạy trên device đang có dữ liệu cá nhân.

### 4.5. Gọi `reportFullyDrawn()` ở điểm nào?

Trong một Activity hiện đại:

```kotlin
// Illustrative Activity-style checkpoint.
private var fullyDrawnReported = false

fun onEssentialNotesVisibleAndInteractive() {
    if (!fullyDrawnReported) {
        fullyDrawnReported = true
        reportFullyDrawn()
    }
}
```

Đây **không phải toàn bộ Activity**; trạng thái thật cần gắn lifecycle và UI state, tránh gọi trước khi frame đã được render khi data chỉ mới đến repository. Với Jetpack Compose có cơ chế hỗ trợ report fully drawn theo Compose/lifecycle tùy phiên bản thư viện. Không đặt `reportFullyDrawn()` trong `onCreate` chỉ để số thấp hơn. Nếu app có các Activity/screens khác nhau hoặc UI sau login, thiết kế **launch scenario contract** riêng.

### 4.6. Điều gì làm Android startup chậm?

- `Application.onCreate` khởi tạo mọi SDK, tạo network clients/DB không cần ngay.
- Dependency injection eager init và disk IO trên main thread.
- Đọc/giải mã ảnh lớn cho màn hình đầu.
- Migration Room/SQLite đồng bộ thiếu tiến độ/UI fallback.
- Bắt người dùng chờ remote configuration không có timeout/cache.
- Khởi động WorkManager jobs không đúng lifecycle/context, tranh CPU/IO.
- Thiết lập logging/analytics SDK chậm.
- Layout inflation quá nặng hoặc Compose composition nhiều dữ liệu.
- Có permission dialog/session refresh chặn luồng chính mà measurement contract không tách.

**Không sửa bằng cách đơn thuần trì hoãn tất cả tác vụ mà không kiểm consistency**: trì hoãn auth/DB migration cần đúng owner và thứ tự; hiển thị dữ liệu cache của account A sau khi user B đăng nhập là rủi ro bảo mật.

### 4.7. Phân biệt startup đầu tiên sau update

Lần đầu chạy V1 có thể cần:

- DB migration/schema/Room cleanup.
- Refresh mã hóa/KeyStore state, không được log key material.
- Cache/index regeneration.
- Re-register background tasks hay reconcile pending outbox.
- Tải manifest/feature flags.

Đó là **first-launch-after-upgrade**, một cohort đáng theo dõi riêng; không trộn với “cold start thông thường” nếu nhiều users chỉ upgrade một lần. Nếu app chậm 5 giây đúng một lần do migration nhưng giữ được dữ liệu, cách xử lý khác crash kéo dài mọi lần mở.

### 4.8. Startup bị hủy, crash trước telemetry và missing data

Một app crash trước SDK init có thể không gửi `startup_complete`. Để tránh survivor bias:

1. Dùng nguồn OS/Play startup/crash khi có.
2. Count observed launch attempts/complete/canceled/failure trong nguồn telemetry hợp lệ.
3. Đo crash-on-launch và recovery sau process death riêng.
4. Kiểm first-frame screenshot/black screen bằng device QA.
5. Không gán duration 0ms cho launches thiếu end event.
6. Ghi những device/OS không có metrics vì quyền/cỡ mẫu.

Thời gian startup tốt trên **những launches hoàn tất** vẫn có thể che tỷ lệ launch success giảm.

## 5. Startup trên iOS: launch, scene lifecycle và MetricKit

### 5.1. Đường khởi động khác Android

App iOS có thể dựa UIKit (`UIApplicationDelegate`/`UISceneDelegate`) hoặc SwiftUI `App` với scene lifecycle. Một luồng launch có thể trải qua:

```text
Process launch by system
  -> app/scene initialization
  -> initial UIWindow / root view / first rendered content
  -> authentication/session restore or offline cache
  -> main screen data available, user interaction enabled
```

**`scenePhase == .active` không tự có nghĩa startup đã hoàn tất.** Scene có thể trở lại foreground với process còn sống, hoặc được tạo bổ sung trên iPad; một app có thể có nhiều scenes. Không gán mọi activation thành cold launch hay lấy `onAppear` của từng SwiftUI view làm toàn bộ app launch metric.

### 5.2. Các nguồn đo iOS

- **Xcode Instruments/App Launch** và các profiling tools phù hợp: kiểm cold launch trong môi trường có thể lặp lại.
- **Xcode Organizer metrics** cho app phân phối, nếu account/app/version cho phép.
- **MetricKit** (ví dụ nhóm app launch/response/display metrics theo API iOS hỗ trợ): OS-provided aggregates được gửi bất đồng bộ, không phải real-time guarantee.
- **`os_signpost`/OSLog và Instruments:** đo các spans app tự đặt cho load dữ liệu/màn hình/tương tác.
- **Custom telemetry có consent:** kết nối “tap notes” với “usable” và successful flow, ghi rõ sample/coverage.

Không giả Android `TTFD` và MetricKit iOS launch duration cùng một start/end và có thể được so trực tiếp mà không chuẩn hóa contract.

### 5.3. SwiftUI `onAppear` chưa phải “content ready”

```swift
// An illustration of an app-defined screen-ready event.
struct NotesView: View {
    @State private var hasUsableNotes = false

    var body: some View {
        Group {
            if hasUsableNotes {
                NotesListContent()
            } else {
                ProgressView()
            }
        }
        .task {
            // Repository work must be async and owner-safe.
            // Only mark usable once essential content is available.
            // A cached offline list may be usable even without network.
        }
    }
}
```

Đây là **phác thảo SwiftUI** chưa đầy đủ imports/models và **chưa biên dịch**. Chỉ bật `hasUsableNotes` sau khi render content và tương tác chính hoạt động theo metric contract. Nếu code chỉ bật sau callback mạng mà local cache đã usable từ trước, số liệu sẽ đo “fresh network content” chứ không phải screen-usable latency; hai metric cần tách.

### 5.4. MetricKit có độ trễ và điều kiện dữ liệu

Một subscriber thường nhận metrics/diagnostics từ OS theo lịch/khả năng hỗ trợ, không bảo đảm mọi launch gửi payload ngay. Nếu đội muốn biết trong **5 phút đầu** sau release có P0 hay không, **MetricKit aggregate không phải kênh duy nhất**; cần phối hợp custom safe telemetry/Apple diagnostics/crash support.

```swift
import MetricKit

final class PerformanceMetricSubscriber: NSObject, MXMetricManagerSubscriber {
    func didReceive(_ payloads: [MXMetricPayload]) {
        // Example only: aggregate supported launch/display metrics
        // after privacy review; not a real-time alert guarantee.
        for _ in payloads { }
    }

    func didReceive(_ payloads: [MXDiagnosticPayload]) {
        // Diagnose crashes/hangs when supported and available.
        for _ in payloads { }
    }
}
```

Phải giữ subscriber sống và đăng ký/huỷ phù hợp lifecycle. API availability, payload properties và metrics hạng mục cụ thể phụ thuộc iOS version; mã trên chỉ minh họa interface, không thay hướng dẫn triển khai đầy đủ.

### 5.5. Dùng signposts cho các đoạn app-controlled

Khi đo một route:

```swift
import Foundation
import os

private let perfLog = OSLog(
    subsystem: "com.example.fieldjournal.ios",
    category: "screen-perf"
)

func beginNotesMeasure() -> OSSignpostID {
    let id = OSSignpostID(log: perfLog)
    os_signpost(.begin, log: perfLog, name: "NotesUsable", signpostID: id)
    return id
}

func endNotesMeasure(id: OSSignpostID) {
    os_signpost(.end, log: perfLog, name: "NotesUsable", signpostID: id)
}
```

Đây là mã ví dụ; với toolchain hiện đại, có thể ưu tiên wrapper mới cho signposts theo OSLog framework/OSSignposter nếu phù hợp. Quan trọng là **đóng đúng span với cùng ID**, không log nội dung note/user ID vào signpost label. Signposts phục vụ Instruments/OS diagnostics theo khả năng thiết bị, **không tự upload dữ liệu sang dashboard**; nếu cần backend analytics, phải có pipeline riêng với privacy review.

### 5.6. Launch regression riêng trên iOS

Cần xét:

- Khôi phục session/Keychain và local database; không block main thread.
- SwiftUI initial composition/rendering, view hierarchy, image decoding.
- Scene transitions, navigation destination preloading.
- Cold app launch trên iPhone đời cũ, Low Power Mode, thermal state.
- Memory pressure/Jetsam hoặc watchdog khiến launch không hoàn thành.
- Thay đổi iOS deployment target/SDK/plugin.
- URLSession background transfer callbacks hoặc App Groups khi có extension.
- Người dùng mở app từ notification/deep link so với Home icon.

Không coi một số `viewDidAppear` hoặc `onAppear` là OS app launch latency. Với deep link vào NOTE-125, người dùng có thể ưu tiên **time-to-note-usable** hơn thời gian first root window.

### 5.7. Giám sát hai OS trong cùng release train

Một business release “3.7.0” có thể phân phối Android và iOS ở ngày khác nhau, với store reviews và user adoption khác. Mỗi OS cần:

| Thành phần | Android | iOS |
|---|---|---|
| Binary identity | versionCode, package, signed AAB/APK, digest | build number, bundle, IPA/Mach-O UUID/dSYM |
| Startup source | TTID/TTFD, Android vitals, Macrobenchmark | App launch metrics, MetricKit, Instruments |
| Rendering | Frame timing/JankStats/Perfetto | Instruments/OSLog signposts/display metrics |
| Network | OkHttp/Retrofit/URL APIs, per-operation receipt | URLSession/Alamofire, per-operation receipt |
| Distribution | Play production rollout state | App Store/TestFlight release state |
| App-specific metric | Screen usable + sync success contract | Cùng semantic business contract, instrument riêng |

**Có thể dùng một định nghĩa nghiệp vụ chung**, ví dụ “người dùng thấy NOTE-125 được đồng bộ” — nhưng không thể gộp startup TTID Android với iOS MetricKit launch p95 mà không nói rõ điều gì đang được đo.

## 6. Đo độ trễ màn hình và tương tác: từ nút chạm đến nội dung dùng được

### 6.1. Có ít nhất năm “thời gian load màn hình”

Với màn hình **Danh sách ghi chú**, các sự kiện có thể là:

```text
S0: User taps "Notes" tab
S1: Navigation command accepted by UI controller
S2: Destination view/Fragment/Compose screen created
S3: First frame of destination is visible
S4: Cached list with useful items is displayed
S5: Core controls are responsive and screen is usable
S6: Fresh network data reconciled, if network is available
```

| Metric | Khoảng thời gian | Câu hỏi |
|---|---|---|
| Navigation dispatch | S0→S1 | Lệnh được xử lý nhanh không? |
| First destination frame | S0→S3 | Có blank screen lâu không? |
| First meaningful content | S0→S4 | Có danh sách thật/cached hữu ích khi nào? |
| **Tap-to-usable** | **S0→S5** | Bao lâu người dùng có thể đọc, cuộn, tạo note? |
| Data freshness | S0→S6 | Bao lâu dữ liệu mới từ server được phản ánh? |

**S5 và S6 không nhất thiết có thứ tự cố định** trong mọi thiết kế; khi dùng offline-first, màn hình có thể usable với cache rất sớm, còn freshness chưa được bảo đảm. Nếu app dùng skeleton có animation, đừng lấy S3 làm bằng chứng nội dung đã usable. Tách kỹ thuật render thành công khỏi business correctness.

### 6.2. Khai báo screen contract cho những lối vào khác nhau

Ví dụ:

| Entry point | Start event | Usable endpoint | Khi offline |
|---|---|---|---|
| Tab Notes | User tap tab | Notes list cached & controls responsive | Dùng local DB hợp lệ |
| Deep link NOTE-125 | Link accepted | Note content owner-validated visible | Cache nếu đúng tài khoản |
| Create new note | Tap “+” | Editor accepts text, local draft can save | Không đợi network |
| View image | Tap thumbnail | Full image preview đủ rõ và UI responsive | Dùng sandbox file |
| Sync status | Tap sync detail | Progress/outbox state đúng và readable | Báo PENDING trung thực |
| Account switch | Switch confirmed | New account data ready, old data fenced | Không lộ notes account cũ |

Không gom deep link, fresh install, account switch và tab tap thành một `screen-load-ms` chung rồi so p95 nếu các điểm đầu/cuối khác nhau. Có thể xây dashboard theo route + journey type.

### 6.3. Screen usable phải là một trạng thái kiểm được

Một định nghĩa tốt cho danh sách offline:

1. View hierarchy/Compose tree đã được render cho nội dung cơ bản.
2. Local repository trả dữ liệu hoặc empty state hợp lệ, không spinner vô hạn.
3. Thao tác cuộn, mở note, tạo draft không bị khóa.
4. Nội dung thuộc đúng người dùng/tenant/account đang active.
5. Nếu dữ liệu đang stale, UI báo trạng thái hợp lý, không nói “synced”.
6. Không cần chờ toàn bộ ảnh đã preload hoặc tất cả background uploads hoàn tất.

Nếu chỉ có UI state emitted nhưng frame chưa render, metric nên tên `data_state_ready_ms`; đừng đặt thành “tap-to-first-render” để marketing số đẹp.

### 6.4. Frame time và jank khác thời gian load route

Một route có thể mở trong 300ms nhưng cuộn danh sách rất giật. Cần đo:

- Frame durations, dropped/missed deadlines, janky frames theo công cụ và render pipeline.
- Main/UI thread blocking, GC pauses, layout/recomposition/render passes.
- Memory allocations/bitmap decode, database IO.
- Long tasks khi cuộn và chuyển focus/keyboard.
- Animation jank trên màn 60Hz/90Hz/120Hz (theo hardware/OS).
- Energy/battery/thermal behavior trong session dài.

Ở 60Hz, **thời gian của một refresh interval** xấp xỉ:

\[
\frac{1000\ \text{ms}}{60}\approx16{,}67\ \text{ms}.
\]

Ở 120Hz:

\[
\frac{1000}{120}\approx8{,}33\ \text{ms}.
\]

Đây là **ngân sách frame danh nghĩa theo tần số**, **không** phải quy tắc mọi frame dài hơn số này đều được các OS/tool xác định jank như nhau. Variable refresh rate, scheduling, display pipeline và metrics definitions cần được xét.

### 6.5. Công cụ Android cho screen rendering

- Jetpack **JankStats**: thu trạng thái jank/frame data theo API/library hỗ trợ và gắn UI state một cách nhất quán.
- Android **FrameMetrics**/platform frame metrics: các timing categories theo mức OS hỗ trợ.
- **Perfetto**: main thread, render thread, GPU/IO, work scheduling.
- **Macrobenchmark FrameTimingMetric**: kiểm UI interactions trên test devices/release-like builds.
- Compose recomposition/layout tracing và Android Studio Profilers khi cần.

Đừng gán mọi frame jank cho Compose: thiết bị, decoder, database, network callbacks và background workers đều có thể chiếm CPU/IO. Một benchmark pass không chứng minh production low-RAM OEM performance.

### 6.6. Công cụ iOS cho screen rendering

- Instruments **Time Profiler**, **Core Animation** và các công cụ responsiveness phù hợp Xcode.
- **os_signpost** cho spans riêng của app như NotesUsable, MediaDecode.
- MetricKit display/hang/response-related metrics theo iOS API hỗ trợ.
- SwiftUI update/render/State invalidation profiling.
- UIKit collection/table prefetching, image decoding, constraints/layout và main-thread blocking.

Không nhầm **app hang** với **crash**: người dùng có thể thấy UI đứng vài giây mà process vẫn sống. Kết hợp hang diagnostics/crash data và route timing cho đúng context, không đếm một hang như một crash event chỉ vì tên alert chứa “slow”.

### 6.7. Những trường hợp làm metric screen sai

| Trường hợp | Lỗi đo phổ biến | Cách tránh |
|---|---|---|
| Screen lấy từ cache tức thì | Ghi thời gian network freshness thay usability | Hai spans riêng |
| Route bị hủy do user bấm Back | Không có end event; bỏ qua mà không count | `CANCELED` riêng |
| App sang background trong lúc load | Duration kéo dài không do UI | Flag lifecycle/interruption |
| Tải ảnh lớn sau list visible | Gọi list-ready quá muộn | Chỉ essential content |
| Login redirect giữa route | Dùng cùng timer qua auth flow | New journey type hoặc explicit states |
| Một note thuộc tài khoản cũ còn trong cache | Metric nhìn nhanh nhưng sai dữ liệu | Owner fencing/invariant |
| App killed trước end event | Chỉ xem completed durations | Start/completion/crash analysis |
| Animation skeleton chạy mượt | First-frame rất đẹp | Measure meaningful content |
| Screen đã usable nhưng remote sync chậm | Coi UI kém dù offline-first tốt | Đo data freshness riêng |
| Screen bị preload trong background | Timer start không phải user tap | Ghi prefetch vs user-visible latency |

### 6.8. Độ trễ theo người dùng có thể khác theo hành trình

Ví dụ trong cùng V1:

```text
Fresh install -> fetch initial list: 1.8s to usable
Returning with cached notes:   0.25s to usable
Account switch A to B:         1.1s to usable
Deep link to note with image:  2.9s to usable
```

Đây là các **giá trị giả định cho bốn hành trình khác nhau**, không thể tính một “p95 toàn app” bằng cách lấy trung bình bốn giá trị. Cần distribution raw samples hoặc histogram hợp lệ cùng metric definition, phân đoạn theo route/entry point.

## 7. Phân phối độ trễ: p50, p90, p95 và p99

### 7.1. Vì sao trung bình thường che tail?

Nếu 95% người dùng có startup dưới 2s nhưng 5% còn lại mất 8–20s, số trung bình có thể không phơi bày cảm giác của nhóm tail. Percentiles giúp hỏi “đến mức nào phần lớn mẫu nằm bên dưới?”. Cần trình bày:

- **p50**: trung vị theo cách tính đã chọn.
- **p90**: mốc mà khoảng 90% mẫu ở dưới hoặc bằng theo cách tính đó.
- **p95**: tail quan trọng cho user experience, vẫn phải xét cỡ mẫu.
- **p99**: tail sâu, nhạy khi sample ít/outliers.
- **Completion/failure rate**: bảo đảm không che những thao tác chưa hoàn thành.

Không gọi p95 là “95% users”, khi distribution là **launch attempts**: một heavy user có thể đóng góp nhiều launches. Nếu muốn per-user percentile, phải định nghĩa aggregate per user trước và lưu ý privacy.

### 7.2. Dữ liệu startup Android giả định — bộ START-125

Mỗi dòng có **20 cold-launch completed samples** (ms) trên một nhóm thiết bị/lab được chọn; đây là một bộ để **học phép tính**, không phải production dataset:

```text
V0 (n=20, sorted milliseconds):
  700, 800, 900, 950, 1000,
  1050, 1100, 1150, 1200, 1250,
  1300, 1350, 1400, 1450, 1500,
  1600, 1700, 1800, 1900, 2100

V1 (n=20, sorted milliseconds):
  750, 820, 900, 950, 1050,
  1100, 1200, 1300, 1400, 1500,
  1600, 1750, 1900, 2050, 2200,
  2450, 2700, 3100, 3500, 4700
```

**Hai dòng là hai cohort giả định độc lập; không kết luận người dùng/binary thật đã chạy.** Các giá trị được dùng theo **nearest-rank percentile**; các SDK/dashboard có thể dùng interpolation hoặc approximation (t-digest/HDR histogram), nên p95 hiển thị có thể khác dù cùng samples. So sánh phải dùng cùng estimator/method.

### 7.3. Cách tính nearest rank

Với n=20 mẫu sắp tăng dần, percentile thứ p chọn rank:

\[
r(p)=\left\lceil p\times n\right\rceil,\quad p\in(0,1].
\]

| Percentile | Rank | V0 | V1 | Chênh V1–V0 |
|---|---:|---:|---:|---:|
| p50 | `ceil(0,50×20)=10` | 1.250ms | 1.500ms | **+250ms** |
| p90 | `ceil(0,90×20)=18` | 1.800ms | 3.100ms | **+1.300ms** |
| p95 | `ceil(0,95×20)=19` | 1.900ms | 3.500ms | **+1.600ms** |
| p99 | `ceil(0,99×20)=20` | 2.100ms | 4.700ms | **+2.600ms** |

Với bộ n=20, p99 thực chất chính là **max** theo nearest rank; đây là một lý do không suy tail production chắc chắn từ 20 samples. Các công cụ có thể tính median là trung bình hai middle values, khác nearest-rank p50. Hãy ghi estimator trong báo cáo.

### 7.4. Chênh lệch tuyệt đối và tương đối

Với p95:

\[
3500-1900=1600\ \text{ms}=1{,}6\ \text{giây}.
\]

\[
\frac{3500-1900}{1900}\times100\%\approx84{,}21\%.
\]

Với p50:

\[
1500-1250=250\ \text{ms};
\quad\frac{250}{1250}\times100\%=20\%.
\]

**Diễn giải:** trong fixture, median tăng **20%**, nhưng p95 tăng khoảng **84,21%**. Nếu chỉ nhìn p50, đội sẽ bỏ sót tail regression. Đây là phép so toán học, **chưa chứng minh V1 gây ra regression** vì có thể khác device, OS, network hoặc start mix; muốn so thực phải stratify và xác minh cohort/measurement.

### 7.5. Một ví dụ screen latency không có raw samples

Một dashboard giả định báo p95 `NotesTapToUsable` **Android**:

| Build | Window | Observed completed transitions | p95 reported | Trạng thái nguồn |
|---|---|---:|---:|---|
| V0/360100 | W0 | 5.000 | 850ms | Complete trong fixture |
| V1/370100 | W1 | 6.000 | 1.450ms | Complete trong fixture |

Hiệu:

\[
1450-850=600\ \text{ms}.
\]

Tăng tương đối:

\[
\frac{600}{850}\times100\%\approx70{,}59\%.
\]

Nếu **guardrail nội bộ synthetic** cho p95 route ≤1.200ms, V1 vượt:

\[
1450-1200=250\ \text{ms}.
\]

**Không thể tính lại p95 chính xác từ chỉ hai con số n=5.000 và n=6.000**: chúng là outputs giả định của nguồn đo, không phải raw measurements. Cần raw samples hoặc histogram/percentile source đã được xác minh để điều tra confidence và segments. Không gộp 850 với 1450 rồi lấy trung bình thành p95 chung.

### 7.6. Không trộn p95 Android và iOS

Một nhánh độc lập IOS-SCREEN-125 có p95 theo **cùng contract business usable** nhưng SDK pipeline khác:

| iOS build | p95 NotesTapToUsable | Nguồn |
|---|---:|---|
| 36010 | 900ms | App instrumented synthetic |
| 37010 | 980ms | Cùng instrumented contract |

Chênh = **80ms**, tăng ≈**8,89%** trong fixture riêng. Không nói “Android+ iOS trung bình p95 tăng 39,74%”: lấy trung bình percentages không có mẫu số/weight/estimator và không phản ánh platform distribution.

### 7.7. Sample size, sampling và bias

Mỗi source có thể:

- Chỉ thu một số sessions/users theo sampling/consent.
- Loại launches không hoàn thành.
- Có launch type mix cold/warm/hot thay đổi.
- Phân bố device model/OS/network khác sau release.
- Có nhiệt độ/low-power/thermal throttling khác giữa ngày.
- Mất events khi app crash/offline, nhất là tail.
- Thu dữ liệu từ debug builds hoặc QA devices nếu không lọc.

Một p95 tăng cần kiểm **n và coverage**, không chỉ điểm màu đỏ. Đồng thời một issue P0 có thể cần containment dù n nhỏ; yêu cầu sample minimum không được vô hiệu hóa cảnh báo mất dữ liệu.

### 7.8. Aggregation không thể lấy trung bình các percentile

Nếu khu vực A có p95 500ms trên 100 samples, B có p95 2.000ms trên 10.000 samples, **không có công thức “p95 tổng = (500+2000)/2”**. Percentile của tập gộp phải tính từ raw/histogram được merge đúng theo estimator, có trọng số dữ liệu thực; trung bình p95 các cohorts **không** tương đương percentile chung.

Khi chỉ có per-cohort p95, hãy hiển thị **separate segment percentiles** kèm n/coverage, hoặc yêu cầu histogram/raw data phù hợp; đừng phát minh p95 toàn app để hợp báo cáo.

## 8. “API thành công” có ít nhất bốn cấp độ

### 8.1. Bốn tầng outcome

| Tầng | Ví dụ | Khi nào thành công |
|---|---|---|
| **Transport** | DNS/TLS/HTTP round trip hoàn tất | Network request nhận response hợp lệ hoặc transport completed theo định nghĩa |
| **HTTP/API attempt** | `POST /notes/sync` một lần | HTTP status/response đáp ứng **contract của attempt** |
| **Logical operation** | Đồng bộ `OP-125` có retry sau timeout | Server đã commit idempotent operation và client nhận/đối chiếu receipt |
| **User workflow** | Tạo note ngoại tuyến rồi thấy trên thiết bị khác | Dữ liệu được xác nhận và hiển thị đúng account/revision trong thời hạn đo |

Không nên gọi `HTTP 200` = “mọi thứ thành công”: response body có thể báo validation/business error; hay server trả cached/outdated dữ liệu không được phép. Ngược lại, `HTTP 202 Accepted` là kết quả hợp lệ ở tầng **acceptance** nhưng thường **chưa chứng minh xử lý bất đồng bộ đã hoàn thành**.

### 8.2. Một bảng trạng thái HTTP không có quy tắc “mọi 2xx đều SYNCED”

| Trạng thái | Có thể hiểu theo hợp đồng | Không tự suy |
|---|---|---|
| **200 OK** | Thành công HTTP, thường có representation | Nội dung đúng owner/revision nếu chưa kiểm |
| **201 Created** | Server tạo resource theo hợp đồng | UI đã hiển thị/cache mới và persist đủ |
| **202 Accepted** | Server nhận yêu cầu để xử lý tiếp | Background job đã commit final result |
| **204 No Content** | Thành công HTTP không có body | Nếu contract đòi receipt body thì vẫn đủ evidence |
| **304 Not Modified** | Conditional GET dùng cache còn hợp lệ | HTTP body mới đã được tải |
| **400/422** | Client validation không hợp lệ theo contract | Mọi 4xx là server outage |
| **401 Unauthorized** | Chưa có/xác thực không hợp lệ | Có thể retry vô hạn mà không reauth |
| **403 Forbidden** | Không có quyền thực hiện | Nhẹ hơn 401 và nên âm thầm sync lại |
| **404 Not Found** | Resource không thấy theo scope | Được phép hiển thị dữ liệu cache của account khác |
| **409 Conflict** | Conflict/version mismatch theo contract | Operation đã thành công |
| **408/429** | Request timeout/rate limiting theo semantics | Retry ngay liên tục không backoff |
| **5xx** | Lỗi server/proxy/upstream | Chắc chắn server chưa commit write trước khi trả lỗi |
| **Transport timeout/TLS failure** | Không có response đáng tin hoặc connection failed | Operation chắc chắn chưa commit |

**Phải đọc API contract**: cùng 409 có thể nghĩa “revision conflict cần merge”, hoặc “duplicate idempotency key” với receipt cho một operation đã commit nếu server định nghĩa như vậy. Không cài quy tắc “HTTP 2xx = SYNCED; non-2xx = FAILED” thiếu nghiệp vụ.

### 8.3. HTTP request success khác network availability

Một người dùng offline không gửi request nào. Nếu dashboard chỉ tính success của các requests **đã được gửi**, có thể báo 100% trong khi hàng nghìn drafts tồn tại mà chưa sync. Do đó:

- **Request attempt success rate** phản ánh chất lượng attempts đã được thử.
- **Operation terminal success rate** phản ánh operations đã được đưa qua attempt/retry trong cohort định nghĩa.
- **Timely workflow completion rate** phản ánh số operations được tạo và commit trong SLA/thời hạn.
- **Pending backlog** phản ánh trạng thái chưa thể thử vì offline/OS scheduling.

Các metrics bổ sung nhau; không lấy một metric xanh che metric pending backlog đỏ.

### 8.4. Cancellation khác failure

Khi user chuyển màn hình, một request GET tìm kiếm có thể được hủy có chủ ý. Với upload note do outbox quản lý, user rời màn hình không nhất thiết phải hủy operation. Cần phân loại:

```text
ATTEMPT_OUTCOMES:
  HTTP_SUCCESS
  API_BUSINESS_REJECTED
  AUTH_REQUIRED
  CONFLICT
  RATE_LIMITED
  SERVER_ERROR
  TRANSPORT_ERROR
  CLIENT_CANCELED
  TIMED_OUT

OPERATION_OUTCOMES:
  PENDING_LOCAL
  QUEUED_FOR_NETWORK
  IN_FLIGHT
  ACKNOWLEDGED
  CONFLICT_REVIEW
  RETRYABLE_FAILURE
  TERMINAL_FAILURE
```

Không ghi `CLIENT_CANCELED` thành network failure do server nếu user chủ ý đóng search, nhưng phải đo tỷ lệ cancellations khi do spinner chậm khiến người dùng bỏ cuộc. Phải phân biệt **explicit user cancellation**, **lifecycle cancellation** và **client bug tự hủy request**.

### 8.5. Nhiều attempts của cùng logical operation

Giả sử `OP-125` có idempotency key riêng:

```text
Client creates operation OP-125 (account A)
  -> Attempt #1: timeout (server may have committed or not)
  -> Client queries/retries safely under same operation key
  -> Attempt #2: HTTP 200 with verified server receipt
  -> Local outbox state ACKNOWLEDGED
  -> User sees "Synced" for NOTE-125
```

Đây là **một operation thành công**, hai HTTP attempts (một fail/unknown, một success), và một business receipt. Không đếm hai notes được tạo. Nếu server trả 202, client phải poll/subscribe/reconcile theo hợp đồng, **không tự chuyển SYNCED ngay**.

### 8.6. Một lỗi timeout có thể đã commit trên server

Nếu server commit note rồi response packet bị mất, client thấy timeout. Lần retry có thể:

- Gây duplicate note nếu không có idempotency.
- Trả lại receipt cũ nếu server xử lý idempotent.
- Trả conflict có reference để resolve.

Do đó operation outcome sau timeout lúc đầu là **UNKNOWN/NEEDS_RECONCILIATION** chứ không chắc FAILED. Muốn đo success đúng, cần **server-side receipt và reconciliation**. Mốc “API response received” và “server committed” có thể khác; không lấy latency client của timeout để kết luận server processing time nếu thiếu tracing.

## 9. Bài toán API attempts, retries và operation success

### 9.1. Fixture API-SYNC-125: W0 và W1 độc lập

Tất cả là **dữ liệu synthetic**, mỗi cửa sổ có 1.000 **logical operations đã bắt đầu thử network** (không phải tổng notes được tạo hay số users). Bảng được thiết kế để cùng nhất quán:

| Thành phần | W0/V0 | W1/V1 |
|---|---:|---:|
| Distinct logical operations có attempt | 1.000 | 1.000 |
| First attempts (mỗi op một lần) | 1.000 | 1.000 |
| First-attempt HTTP+business success | 900 | 800 |
| First attempts failed/unknown | 100 | 200 |
| Operations retry đúng một lần | 90 | 160 |
| Retry attempts succeed với receipt | 80 | 100 |
| Retry attempts không thành công cuối window | 10 | 60 |
| Operations có first failure và không retry | 10 | 40 |
| Tổng HTTP attempts | **1.090** | **1.160** |
| Successful attempts | **980** | **900** |
| Failed/unknown attempts | **110** | **260** |
| Logical operations thành công | **980** | **900** |
| Logical operations chưa thành công cuối window | **20** | **100** |

Kiểm phép cộng cho W0: `900+100=1000` first; `80+10=90` retries; `90+10=100` ops first-fail; `1000+90=1090` total attempts; `100+10=110` failed attempts; `900+80=980` successes; `980+20=1000` operations.

W1: `800+200=1000` first; `100+60=160` retries; `160+40=200` ops first-fail; `1000+160=1160` total attempts; `200+60=260` failed attempts; `800+100=900` successes; `900+100=1000` operations.

“Retry attempt thành công” ở đây nghĩa **server receipt cho operation được xác minh**; không chỉ HTTP 202. Failed/unknown attempts có thể bao gồm timeout chưa đủ evidence, và terminal operation outcome sẽ được reconcile trong các cửa sổ sau. Tất cả 1.000 operations ở mẫu là attempted; các drafts **chưa từng có network attempt** thuộc một cohort khác.

### 9.2. First-attempt success rate

W0:

\[
\frac{900}{1000}\times100\%=90\%.
\]

W1:

\[
\frac{800}{1000}\times100\%=80\%.
\]

Chênh **−10 điểm phần trăm**; thay đổi tương đối là `(80−90)/90≈−11,11%`. Không nói “API success giảm 10%” khi muốn nói chênh **10 điểm phần trăm**; phần trăm tương đối khác.

### 9.3. Attempt-level success rate

W0:

\[
\frac{980}{1090}\times100\%\approx89{,}91\%.
\]

W1:

\[
\frac{900}{1160}\times100\%\approx77{,}59\%.
\]

Tổng attempts **lớn hơn** operations do retry. Nếu một user/device retry 20 lần thì request-level success rate có thể bị kéo bởi retry storm; do đó cần metric per-operation riêng.

### 9.4. Logical operation success rate

W0:

\[
\frac{980}{1000}\times100\%=98\%.
\]

W1:

\[
\frac{900}{1000}\times100\%=90\%.
\]

Tỷ lệ operation thành công giảm **8 điểm phần trăm**. Đây không phải một phép đo Apple/Google chính thức mà là **custom server-receipt definition** trong fixture. Nếu 20 operations ở W0 và 100 ở W1 vẫn chờ retry sau window, cần nói rõ **“thành công đến cuối cửa sổ”** thay vì gắn nhãn failed vĩnh viễn cho toàn bộ.

### 9.5. Vì sao W1 có thể trông ổn theo HTTP 2xx

Giả sử backend trả 202 cho 80% `POST /notes/sync` ngay sau khi enqueue, nhưng queue worker đang chậm 15 phút. Dashboard tính `2xx/attempts` có thể rất đẹp dù người dùng không thấy note trên máy khác. Để biết thành công:

1. Ghi `ACCEPTED` khi 202.
2. Chờ xử lý/trả receipt bằng polling/subscription hoặc reconcile thích hợp.
3. Xác minh note/revision/owner và idempotency key.
4. Đánh `ACKNOWLEDGED` khi commit được xác nhận.
5. Đo elapsed create→ACK, backlog age và stale pending.
6. Khi quá thời hạn, ghi `OVERDUE/UNKNOWN` thay vì “đã sync”.

Không bắt buộc mọi API đều có bước ACK bất đồng bộ; GET 200 với valid cache có success contract khác POST operation lâu chạy.

### 9.6. End-to-end pending là nhánh độc lập

**Nhánh OFFLINE-125**, *không cộng vào W1 API-SYNC-125*: trong một ngày có **1.200 distinct operations được tạo**, 1.000 đã được attempted, trong đó 900 ACK, 100 attempted chưa ACK và **200 vẫn chưa từng thử vì offline/OS constraints**.

| Trạng thái đến cuối ngày | Số operations |
|---|---:|
| ACKNOWLEDGED | 900 |
| Attempted but not acknowledged | 100 |
| Pending unattempted | 200 |
| **Created** | **1.200** |

Timely end-to-end completion rate:

\[
\frac{900}{1200}\times100\%=75\%.
\]

Trong khi đó completion rate **của attempted cohort** = `900/1000 = 90%`. Không chọn 90% để nói với product rằng “90% mọi offline notes đã lên server trong ngày”, vì còn 200 notes chưa hề được gửi.

### 9.7. API latency p95 cũng có survivorship bias

Giả sử 900 attempted operations thành công có p95 request-response 400ms, nhưng 100 operations timeout mỗi cái sau 10 giây. **p95 success-only=400ms** không có nghĩa 95% operations đều hoàn thành dưới 400ms. Phải hiển thị:

- Tỷ lệ completion thành công trong window: 900/1000 = 90%.
- Distribution latency **của 900 successful operations**.
- Tỷ lệ/đếm timeouts và attempts thất bại.
- Deadline/timeout policy, retry delay và total operation latency.
- Pending offline operations (nếu xét end-to-end).

Đừng tự gán timeout 10.000ms vào successful latency distribution; nên xây **time-to-terminal-outcome with censoring/timeouts** theo định nghĩa riêng. Nếu cần phân tích survival curve, nhờ thống kê chính thức và ghi giả định.

### 9.8. Một API thành công nhưng UI vẫn sai

Server trả receipt cho `OP-125`, nhưng client chưa persist `ACKNOWLEDGED` vì app bị kill đúng lúc. Lúc mở lại, UI có thể hiện pending dù server đã commit. Vì vậy user-visible outcome cần:

- Outbox persisted before request.
- Idempotency key ổn định qua retries/process death.
- Receipt reconciliation vào local DB trong transaction hợp lệ.
- UI phản ánh đúng state sau reconnect/process recreation.
- Account owner fencing, không hiển thị receipt A trong màn hình B.

Phân tích post-release phải kết hợp **server success** với **client UX correctness**, không chỉ HTTP status.

## 10. Android/Kotlin: đo screen latency an toàn theo lifecycle

### 10.1. Dùng đồng hồ monotonic và một span có ID

Một lớp timer minh họa:

```kotlin
import android.os.SystemClock

enum class UiSpanOutcome {
    COMPLETED, CANCELED, FAILED, TIMED_OUT
}

data class ScreenSample(
    val route: String,
    val durationMs: Double?,
    val outcome: UiSpanOutcome
)

class ScreenTimer(
    private val nowNanos: () -> Long = {
        SystemClock.elapsedRealtimeNanos()
    }
) {
    private var startedAt: Long? = null
    private var routeName: String? = null

    // Call from one owner thread or protect concurrency externally.
    fun start(route: String) {
        startedAt = nowNanos()
        routeName = route
    }

    fun finish(outcome: UiSpanOutcome): ScreenSample? {
        val start = startedAt ?: return null
        val route = routeName ?: return null
        startedAt = null
        routeName = null

        val elapsed = nowNanos() - start
        val durationMs = if (outcome == UiSpanOutcome.COMPLETED &&
            elapsed >= 0L
        ) elapsed / 1_000_000.0 else null

        return ScreenSample(
            route = route,
            durationMs = durationMs,
            outcome = outcome
        )
    }
}
```

**Giới hạn:** lớp này quản một span tại một thời điểm. Nếu hai navigation flows chạy đồng thời hoặc owner bị thay khi configuration change, cần tracker theo `spanId` và lifecycle/owner semantics. Mọi sample phải ghi **start event count** (không chỉ khi finish được gọi), để không lờ đi luồng crash/kill. Không gọi `finish(COMPLETED)` trong callback repository khi UI chưa render đúng checkpoint.

### 10.2. Unit tests không cần thiết bị cho phép tính timer

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ScreenTimerTest {
    @Test
    fun completedScreenMeasuresTapToUsable() {
        var now = 10_000_000_000L
        val timer = ScreenTimer(nowNanos = { now })
        timer.start("notes")

        now = 11_450_000_000L
        val result = requireNotNull(timer.finish(UiSpanOutcome.COMPLETED))

        assertEquals("notes", result.route)
        assertEquals(1450.0, result.durationMs!!, 0.001)
        assertEquals(UiSpanOutcome.COMPLETED, result.outcome)
    }

    @Test
    fun canceledNavigationIsNotZeroMillisecondCompletion() {
        var now = 10_000_000_000L
        val timer = ScreenTimer(nowNanos = { now })
        timer.start("notes")

        now = 10_200_000_000L
        val result = requireNotNull(timer.finish(UiSpanOutcome.CANCELED))

        assertNull(result.durationMs)
        assertEquals(UiSpanOutcome.CANCELED, result.outcome)
    }
}
```

Các test là **mã minh họa chưa chạy**. Khi đưa vào dự án thật phải xử lý imports/Android test environment cho `SystemClock` default, threading, event emission và state restoration; dùng fake clock để unit-test deterministic. Một pass JUnit không chứng minh frame đã render hoặc pipeline analytics nhận đúng event.

### 10.3. Tích hợp Activity/Fragment và Compose

Với Activity/Fragment, có thể:

1. Ghi start khi user thực sự nhấn điều hướng.
2. Truyền span ID qua navigation context được phép, không đưa user ID vào route.
3. Khi destination render **essential content** và input controls hoạt động, đánh completed.
4. Nếu destination bị hủy, user chuyển tab hoặc navigation lỗi, đánh canceled/failed.
5. Nếu render không kết thúc trong deadline policy, ghi timed out/abandoned.
6. Khi process death, phần start event không có end cần có phương án data/OS coverage, không tự suy 0ms.

Với Compose, `LaunchedEffect` hoặc side effect báo `UiState.Ready` **không nhất thiết đồng bộ với frame thật đã hiển thị**. Có thể cần callback sau frame/draw hoặc một checkpoint được test bằng UI instrumentation. Đừng đánh `CONTENT_READY` ngay khi flow repository trả list nhưng Compose đang render list 500 ảnh.

### 10.4. Gắn trạng thái loading để tránh đổi định nghĩa

```kotlin
sealed interface NotesUiState {
    data object Loading : NotesUiState
    data class Usable(
        val visibleNoteCount: Int,
        val dataFreshness: String
    ) : NotesUiState
    data class Error(val reasonClass: String) : NotesUiState
}
```

Các loại này là mẫu minh họa Kotlin language level hiện đại; nếu project dùng Kotlin cũ, điều chỉnh `data object` tương thích. `visibleNoteCount` là aggregate, không cần gửi note titles. `dataFreshness` có thể là `CACHED`/`FRESH`/`STALE`; màn hình cached vẫn usable nếu đúng owner và UI báo trạng thái trung thực.

### 10.5. Lấy frame timing theo UI state

Một jank event nên có:

```json
{
  "event": "frame_jank_summary",
  "platform": "android",
  "versionCode": 370100,
  "route": "notes_list",
  "window": "W1",
  "displayRefreshCategory": "120Hz",
  "frameMetricSource": "jankstats_or_os_tool",
  "observedFrames": 500,
  "jankyFramesBySourceDefinition": 24,
  "isSynthetic": true
}
```

Nếu nguồn cụ thể xác định 24/500 là janky frames, ta có:

\[
\frac{24}{500}\times100\%=4{,}8\%.
\]

Đây là **tỷ lệ frame** theo định nghĩa nguồn, **không phải 4,8% users gặp jank**, và không suy mỗi user chỉ có một frame. Một màn hình 120Hz có nhiều frames hơn 60Hz; cần chuẩn hóa/tách nhóm khi so. Thu đủ source flags để biết hệ thống đo “jank” theo tiêu chí nào.

### 10.6. Đừng đặt analytics trên main thread thành nguồn regression

Instrumentation không nên:

- Serialize payload JSON lớn trong callback render.
- Query toàn bộ SQLite trên main để lấy “số notes” làm tag.
- Ghi file/log đồng bộ mỗi frame.
- Upload network ngay khi mỗi frame jank.
- Giữ strong references tới Activity/View trong global tracker.
- Tạo high-cardinality metrics tags chứa note ID/user ID.

Nên aggregate/buffer an toàn, áp sample rate, giới hạn payload và xử lý bất đồng bộ mà không phá lifecycle. Đo overhead bằng device/profile; telemetry tự làm startup chậm là một dạng Heisenberg effect.

### 10.7. Hợp đồng đo cold start không được chỉ chạy trên benchmark

Khi phát hành V1, cần đo:

- Real user startup sample source/versionCode và coverage.
- Macrobenchmark cold/warm/hot release-like trên thiết bị phù hợp.
- Journey time-to-first-usable screen với cached notes, first-launch upgrade.
- Phần trăm launch failures/crash-on-start.
- Progress/empty/loading nếu network chậm hoặc offline.
- Account switch và optional permission denied.

Một macrobenchmark ghi median 800ms nhưng người dùng báo 5s vì phải chờ login/network không phải mâu thuẫn: **metric endpoints khác nhau**. Đổi tên metric hoặc bổ sung business-ready measurement, không ép mọi số vào “startup”.

## 11. iOS/Swift: đo route spans và network timing

### 11.1. Dùng đồng hồ phù hợp trong một quá trình

Swift minh họa đo thời gian cùng process:

```swift
import Foundation

enum ScreenOutcome {
    case completed
    case canceled
    case failed
}

struct ScreenResult {
    let route: String
    let durationMilliseconds: Double?
    let outcome: ScreenOutcome
}

@MainActor
final class ScreenTimingTracker {
    private var beganAt: TimeInterval?
    private var route: String?

    func begin(route: String) {
        self.route = route
        self.beganAt = ProcessInfo.processInfo.systemUptime
    }

    func finish(_ outcome: ScreenOutcome) -> ScreenResult? {
        guard let start = beganAt, let route else { return nil }
        self.beganAt = nil
        self.route = nil

        let delta = ProcessInfo.processInfo.systemUptime - start
        let value = outcome == .completed && delta >= 0
            ? delta * 1000.0
            : nil
        return ScreenResult(
            route: route,
            durationMilliseconds: value,
            outcome: outcome
        )
    }
}
```

Đây là ví dụ **chưa build**, đo trên một owner actor/single span; `ProcessInfo.systemUptime` không được tự so giữa các devices. Trong implementation thực, giữ `spanID`, thu start count, app lifecycle interruptions và UI readiness. Trường `ScreenOutcome` cần ngữ nghĩa để phân biệt process suspension/background và user cancel.

### 11.2. MetricKit vs custom spans vs Instruments

| Công cụ | Loại thông tin | Hạn chế |
|---|---|---|
| MetricKit | Aggregated system app launch/display/responsiveness metrics trong phạm vi API | Bất đồng bộ; không thay per-route business success |
| Instruments | CPU, launch, main thread, rendering, allocations trên device lab | Lab sample không đại diện production |
| OSLog/os_signpost | App-defined spans điều tra bằng Xcode tools | Không tự là analytics ingestion |
| Custom privacy-reviewed SDK | Per-route spans, API outcomes, version/flag context | Sampling, consent, overhead và thiếu crash-before-init |
| Server tracing | Handler/DB/queue timings và API receipts | Không biết app UI đã render đúng nếu client không báo |

Nếu một user đang offline, MetricKit hay signposts có thể giúp thấy UI delay nhưng không chứng minh server sync đã hoàn thành. Sự thành công của nghiệp vụ cần server receipt và client data state.

### 11.3. URLSessionTaskMetrics: tách request phases khi được hỗ trợ

Với iOS networking:

```swift
import Foundation

final class MetricsDelegate: NSObject, URLSessionTaskDelegate {
    func urlSession(
        _ session: URLSession,
        task: URLSessionTask,
        didFinishCollecting metrics: URLSessionTaskMetrics
    ) {
        // Consult transactionMetrics according to OS/API availability.
        // DNS/TCP/TLS/response timing can vary by caching/reuse/proxy.
        // Aggregate approved durations; never log Authorization headers.
        let count = metrics.transactionMetrics.count
        _ = count
    }
}
```

**Mã chỉ mô tả callback**, chưa tạo `URLSession` hoặc triển khai metrics aggregator. URLSession có thể có redirects, cached responses, reused connections và nhiều transaction metrics; không dùng `first.transactionMetrics` rồi cho rằng luôn là một request có DNS/TLS mới. Nếu connection reused, các phase có thể thiếu; “missing TLS duration” không đồng nghĩa insecure connection. Cần kiểm ATS/TLS riêng.

### 11.4. Swift concurrency và cancellation

Trong SwiftUI:

- Một `.task` có thể bị hủy khi view biến mất; cần ghi outcome đúng.
- Kết quả async trả muộn không được update UI của tài khoản đã logout.
- Timeouts cần policy và cancellation handling thực, không chỉ timer UI.
- Background URLSession transfers có lifecycle khác và có thể hoàn tất khi app không foreground.
- Retry-safe operation phải persist trước network và có server idempotency key.

Không log cancellation vô hại như server outage. Ngược lại, nếu app tự hủy request mỗi lần người dùng cuộn nhanh khiến note không lưu, đó vẫn là **user experience/business bug**, dù HTTP metrics “canceled” trông vô hại.

### 11.5. Cùng contract nghiệp vụ, khác instrumentation platform

Nếu cả Android/iOS dùng endpoint `/notes/sync`:

```text
Shared logical operation contract:
  CREATED -> PENDING -> ATTEMPTED -> ACKNOWLEDGED
  or RETRYABLE/CONFLICT/TERMINAL according to server evidence

Android:
  WorkManager + OkHttp/Retrofit + Room/outbox + Android clocks

iOS:
  URLSession + BGTaskScheduler/background transfers when appropriate
  + local persistence + Swift clocks
```

**WorkManager hay BGTaskScheduler không hứa tác vụ sẽ chạy ngay.** Khi OS hoãn chạy, operation end-to-end latency có thể tăng dù mỗi HTTP attempt xử lý nhanh. Không dùng `queued_at` và `request_started_at` làm cùng một event.

## 12. Backend traces và đối chiếu latency API

### 12.1. Request-response time có những thành phần nào?

Một sơ đồ đơn giản:

```text
tap -> UI state -> local repository/cache
  -> client request queue/retry delay
  -> network DNS/TCP/TLS/connection reuse (when relevant)
  -> proxy/load balancer
  -> server auth + handler + database/queue
  -> response network transfer
  -> client parsing + persistence + state reconciliation
  -> first usable UI frame
```

**Các đoạn có thể chồng lấn** do concurrency/cache/prefetch, nên không nhất thiết cộng mọi phase độc lập = tổng screen latency. Một request có HTTP response sau 300ms nhưng UI parse ảnh mất 900ms thì tap-to-usable có thể lớn hơn network request. Ngược lại, dùng cache có thể usable **trước** khi request response.

### 12.2. Phân biệt client RTT và server processing time

| Metric | Start/end | Đọc được gì |
|---|---|---|
| Client request elapsed | Gửi attempt → nhận/kết thúc attempt | Tác động transport/proxy/server/response |
| Server handler elapsed | Server nhận request → handler hoàn tất | Server processing theo instrumentation |
| Queue wait | Accepted/queued → worker start | Tắc hàng đợi |
| DB query elapsed | Start/end một query | DB slow path |
| Receipt completion | Operation created → server commit verified | End-to-end business outcome |
| Screen usable elapsed | User action → usable screen | User-visible latency, gồm client work |

Không trừ trực tiếp “server UTC receive - client UTC send” để ra network time khi clock lệch. Có thể dùng distributed tracing có contextual spans và monotonic clocks cho mỗi process, cộng với alignment/clock-skew handling của tracing system.

### 12.3. Một correlation model ít lộ thông tin

```json
{
  "schema": "synthetic-operation-trace-v1",
  "traceId": "TRACE-125",
  "spanName": "notes.sync.attempt",
  "platform": "android",
  "appVersion": "370100",
  "serverRevision": "API-rev-18",
  "operationRef": "OP-125",
  "attemptIndex": 2,
  "outcome": "SERVER_RECEIPT_VERIFIED",
  "elapsedMs": 420,
  "retryReason": "PRIOR_TIMEOUT",
  "accountOwnerValidated": true,
  "noteBody": "NOT_COLLECTED",
  "accessToken": "NOT_COLLECTED",
  "isSynthetic": true
}
```

Đây không phải raw W3C trace payload. Trong sản phẩm, dùng tracing conventions/`traceparent` khi phù hợp; validate input tracing không thành quyền truy cập backend. Không gắn raw account ID/note content vào span attributes hoặc metrics labels. IDs phải có privacy/retention/access policy; số `TRACE-125` chỉ là ví dụ.

### 12.4. Link client trace tới backend một cách có kiểm soát

Một operation có thể có:

1. Local `operation_ref` random/opaque thuộc tài khoản đang active.
2. Server idempotency key theo account/workspace + operation.
3. Trace ID per HTTP attempt, có thể thay mỗi retry.
4. Server receipt ID xác nhận committed revision.
5. Client state transaction ghi ACK + revision.

Trong analytics aggregate, không cần giữ đầy đủ raw operation/user IDs. Trong incident forensics có quyền, có thể truy một operation cụ thể bằng correlation refs **đã được bảo vệ**. Không tạo metric tag `userId=...` có cardinality rất cao và rò dữ liệu.

### 12.5. Khi 5xx tăng sau một backend deploy

Trước khi kết luận V1 lỗi:

- So cùng endpoint trên **Android V0/V1, iOS V0/V1** và cùng region/time.
- Xem server revision, database migrations, response types và saturation.
- Kiểm client retry storm có đang làm 5xx tăng không.
- Phân biệt API success theo operation vs HTTP attempt.
- Kiểm timeout threshold/connection reuse/mobile network drop.
- Nếu hệ thống chặn 429 hợp lệ, không gọi nó “server crash”; vẫn là user impact.
- Theo dõi queue lag/pending drafts, không chỉ response 2xx.

Một backend outage có thể tác động các clients đồng thời; vẫn cần containment cho users và không tăng rollout khi business success xấu, dù code client chưa chắc lỗi.

### 12.6. Cảnh báo mismatch giữa client và server receipts

Một bug có thể tạo:

```text
Server committed OP-125 at revision 91.
Client still shows PENDING after app relaunch.

Server receipt metric:
  SUCCESS

Client user-visible workflow:
  NOT_YET_CONFIRMED / RECONCILIATION_PENDING

Action:
  query/reconcile by validated owner and operation key
  persist ACK atomically
  update UI after local state commit
```

Nếu user A logout và user B login trong lúc response OP-125 đến, không được ghi server receipt của A vào B; coi đây là **data isolation invariant**, ưu tiên cao hơn việc giảm latency. Cần test race/process death/account switch trên cả hai OS.

## 13. Phân đoạn số liệu sau phát hành để không đổ lỗi nhầm

### 13.1. Các chiều phân đoạn cần chọn theo cơ chế lỗi

| Chiều | Ví dụ | Vì sao quan trọng |
|---|---|---|
| Platform | Android/iOS | API đo và lifecycle khác nhau |
| Exact build | Android `370100`, iOS `37010` | Không trộn hai binaries |
| Startup type | Cold/warm/hot | Work required khác |
| Entry point | Icon/deep link/push/share extension | Khác screen readiness |
| Screen route | Notes list/editor/image preview | Khác UI/data footprint |
| Device class | Low-RAM/flagship/tablet/OEM | CPU/GPU/memory khác |
| OS version | Android API/ iOS major version | Permission, scheduling và rendering khác |
| Thermal/power | Low Power Mode/thermal throttling | CPU performance khác |
| Network | Offline/Wi-Fi/cellular/slow/roaming | Request, retry, backlog |
| Region | Country/backend region | Latency, availability, cache behavior |
| User journey | First launch after update/returning/new install | DB migration/cache khác |
| Backend version | API-rev-17/18 | Server canary độc lập với client |
| Feature flags | Sync-v2/offline-cache-v3 | Khác code paths trong cùng binary |
| Data size | 0–50 notes, 500+ notes, media-heavy | List/migration/search latency |

**Không đưa account IDs hoặc vị trí GPS chính xác làm metrics tags.** Segmentation phải đủ để chẩn đoán nhưng vẫn đáp ứng privacy và tránh high-cardinality cost. Khi sample nhóm nhỏ bị ẩn do privacy, ghi limitation chứ không kết luận “nhóm đó không gặp lỗi”.

### 13.2. Cùng version nhưng launch mix thay đổi

Giả sử hôm trước V0 có nhiều hot starts, hôm sau V1 có nhiều cold starts vì OS memory pressure. Startup overall p95 V1 có thể cao hơn do **loại launch** chứ không phải code. Cách phân tích:

1. Xem tỷ lệ cold/warm/hot và định nghĩa nguồn có đổi không.
2. So p95 **cold với cold**, warm với warm, hot với hot.
3. Xem cùng model/RAM/OS và app version.
4. Xem first-launch-after-update vs thông thường.
5. Kiểm DB migration, background work và app foreground timeline.
6. Sau đó mới đưa giả thuyết regression mã.

Không có đủ exposed starts ở nhóm nào thì đánh **LOW_SAMPLE**, không trộn nhóm để ép ra một kết luận chắc chắn.

### 13.3. SIMP-125 — ví dụ cơ cấu mạng làm đánh lừa tỷ lệ API

**Fixture độc lập**, *không cộng vào API-SYNC-125*, có hai nhóm:

| Version | Network | Logical operations attempted | Operations success | Rate |
|---|---|---:|---:|---:|
| V0 | Mạng tốt | 1.000 | 900 | 90% |
| V0 | Mạng chậm | 100 | 40 | 40% |
| V1 | Mạng tốt | 100 | 95 | 95% |
| V1 | Mạng chậm | 1.000 | 500 | 50% |

Trong **cả hai nhóm network**, V1 có success rate tốt hơn V0 (90→95% và 40→50%). Nhưng tổng:

\[
\text{V0}=\frac{900+40}{1000+100}\times100\%\approx85{,}45\%.
\]

\[
\text{V1}=\frac{95+500}{100+1000}\times100\%\approx54{,}09\%.
\]

Một overall dashboard có thể nói V1 xấu hơn mạnh do tỷ trọng **slow network** trong cohort V1 lớn. Đây là ví dụ của **Simpson's paradox**, có chủ ý minh họa composition bias, **không chứng minh V1 tốt hơn thật**. Với app ngoại tuyến, thay đổi tỷ lệ users mạng yếu vẫn gây **user impact thực** ngay cả nếu tỷ lệ mỗi nhóm cải thiện; phải vừa triage causality vừa bảo vệ người dùng.

### 13.4. Không biến phép phân đoạn thành tra cứu người dùng

Nếu nhóm `iOS build 37010 + model hiếm + huyện nhỏ + route note 125 + timestamp chính xác` chỉ còn 1 người, dashboard có thể vô tình tái nhận diện. Giải pháp:

- Aggregate theo model families/RAM tiers/region rộng vừa đủ.
- Áp minimum bucket size/threshold phù hợp.
- Phân quyền riêng cho incident-forensic details.
- Không hiển thị user IDs trong biểu đồ.
- Dùng secure correlation references khi thực sự cần support một người cụ thể.
- Có retention/consent/analytics privacy policy.

Phân đoạn sâu giúp tìm lỗi nhưng phải giới hạn các trường nhận diện và query access.

### 13.5. “Có telemetry” khác “đại diện người dùng”

Không phải tất cả users đồng ý analytics, luôn online hoặc có SDK được init. Một mô hình thực tế:

```text
Eligible store devices:
  may not have installed V1

Updated devices:
  may not have opened app

Observed sessions:
  may be sampled/consented only

Completed operations:
  exclude timeouts/cancellations unless tracked separately

Server receipts:
  represent committed operations but not necessarily UI visible
```

Đừng lấy crash/session/attempt numerator từ một nguồn rồi chia cho user count của Play/Apple từ nguồn khác trừ khi metric contract và population intersection được chứng minh.

### 13.6. So sánh W0 và W1 cần kiểm cùng time-of-week

Một app làm việc ngoài công trường có tải khác giữa ngày làm việc và cuối tuần. Nếu W0 vào Chủ nhật có ít notes, W1 thứ Hai có 20 lần sync attempts nhiều hơn, p95 API và startup có thể tăng vì:

- Lượng dữ liệu/ảnh cần migrate nhiều.
- Backend queue saturation.
- Network connectivity ở địa điểm làm việc.
- Remote feature flag khác.
- Cold-start ratio thay đổi.

Chọn cửa sổ thời gian có ý nghĩa và dùng counterfactual/controls nếu muốn kết luận nguyên nhân; **không coi một trước-sau comparison là randomized experiment**.

## 14. Pipeline telemetry: đúng dữ liệu trước khi vẽ biểu đồ

### 14.1. Một tuyến dữ liệu đủ tin

```mermaid
flowchart TD
  A["Android/iOS client spans and outcomes"] --> B["Privacy-reviewed event queue"]
  B --> C["Authenticated ingestion and schema validation"]
  C --> D["Deduplicate events and normalize units"]
  D --> E["Partition by platform/build/window/source"]
  E --> F["Compute counts, histograms, percentile and failures"]
  F --> G["Freshness/coverage and quality checks"]
  G --> H["Dashboards and authorized alerts"]
  I["Backend receipts/traces"] --> E
  J["OS/Store performance aggregates"] --> G
  H --> K["Release decision / incident owner"]
```

Các nguồn OS/store có định nghĩa và reporting cadence riêng; **không đổ nguyên số vào chung một histogram** khi không cùng start/end contract. Backend receipts có thể xác nhận operation thành công, nhưng UI readiness cần nguồn client. Join chỉ trong phạm vi privacy và stable identifiers được phép.

### 14.2. Mẫu event tối thiểu

```json
{
  "schemaVersion": "perf-v1",
  "eventType": "notes_screen_transition",
  "platform": "android",
  "appBuild": "370100",
  "route": "notes_list",
  "journey": "tab_navigation",
  "measurement": "tap_to_usable_ms",
  "durationMs": 1450,
  "outcome": "COMPLETED",
  "source": "client_monotonic",
  "osMajor": "android-api-35",
  "deviceClass": "mid_range",
  "networkClass": "wifi",
  "featureFlagRevision": "sync-v2",
  "serverRevision": "API-rev-18",
  "windowUTC": "W1-synthetic",
  "samplingPolicy": "demo-sample",
  "synthetic": true
}
```

Event này **chưa phải event đã xảy ra**. Trong production, có thể không gửi device model mỗi event; có thể aggregate ở SDK/provider. Nếu error/cancel, `durationMs` có thể null hoặc dùng field khác theo contract. Không chèn `NOTE-125` content, URL query, account IDs, email, access tokens, raw GPS vào event.

### 14.3. Server ingestion không tin mọi field từ client

App có thể gửi `versionCode`/device/elapsed tự khai. Backend **không nên dùng các field tự khai để cấp quyền đọc hoặc commit operation**. Kiểm authorization trên session identity, data owner và server-side state; telemetry labels chỉ phục vụ phân tích và có thể giả mạo/spoof.

Trong aggregator:

- Validate schema version và units (ms vs seconds).
- Reject impossible values theo policy (negative duration, NaN, huge counters).
- Deduplicate event IDs/idempotency khi SDK retry upload.
- Ghi valid/invalid/drop counts để nhận ra telemetry mất.
- Phân tách test environments và release builds.
- Phân vùng theo data source/metric definition.
- Bảo vệ raw events và retention.

Đừng silently clip mọi duration lớn về threshold thấp: đó có thể là **tail regression** cần giữ dưới hình thức histogram safe. Đặt giới hạn chống corruption và ghi số bị loại để không che dữ liệu.

### 14.4. Event loss và delivery delay

Một event có thể được ghi khi app offline, chỉ upload sau 2 ngày. Nếu dashboard nhóm theo **ingest date** thay event time, W1 có thể bị dời sang W3. Cần:

- `eventOccurredAt` theo nguồn client (có caveat clock skew).
- `ingestedAtUTC` từ server đáng tin.
- `dataAsOfUTC`/watermark cho completeness.
- Late-arrival correction/recompute policy.
- Deduplication theo event ID.
- Awareness rằng client event clock có thể sai hoặc bị thay.
- Không khẳng định số liệu ổn định ngay khi store rollout bắt đầu.

Với request/operation backend, có thể dùng authoritative server timestamps; với screen latency trên device, duration phải từ monotonic client clock. Timeline incidents nên ghi rõ nguồn clock.

### 14.5. Sampling ảnh hưởng rates và percentile

Nếu một SDK lấy ngẫu nhiên 10% sessions, có thể ước lượng phân phối khi sampling không thiên lệch theo outcome/route và đủ n, nhưng:

- Crash-before-init có xác suất thu thấp hơn.
- Người offline có thể không gửi event cho tới sau window.
- Low-RAM devices có thể kill app/SDK nhiều hơn.
- High-volume users có thể đóng góp nhiều attempts.
- User consent phân bố khác theo region.
- Dynamic sampling on error có thể làm raw error rate sai nếu không có weights/contract.

**Sampling chưa được mô tả không đủ** để suy production KPI. Dashboard cần source, sample policy, attempted/observed counts và uncertainty.

### 14.6. Không giữ raw durations mãi mãi nếu không cần

Một pipeline trưởng thành có thể:

1. Bảo lưu raw events trong thời hạn privacy-approved để debug.
2. Aggregate vào histograms/counters theo app version/route/device class.
3. Dùng quantile sketches phù hợp merge/distribution.
4. Giữ source schema/version và collection metadata cho reproducibility.
5. Xóa/ẩn groups quá nhỏ và high-cardinality identifiers.
6. Lưu audit kết quả release decisions mà không cần toàn bộ payload cá nhân.

Không thể tái tạo p95 chính xác nếu chỉ lưu p95 của từng phân đoạn; cần histograms/sketches có đặc tính merge được hoặc raw samples đã bảo vệ.

### 14.7. Dashboard phải kiểm sức khỏe của chính telemetry

Theo dõi:

| Telemetry health | Dấu hiệu | Hành động |
|---|---|---|
| Missing end events | Starts tăng, completions giảm | Xem crash/cancel/process death |
| Sudden sample drop | App adoption tăng nhưng events giảm | Kiểm SDK/consent/network |
| Schema reject spike | Build V1 gửi field sai | Fix parser/client |
| Late arrivals | Event W1 chỉ thấy ở W3 | Dùng watermarks/recompute |
| Duplicates | Retries tạo nhiều event IDs giống nhau | Deduplicate |
| Clock anomalies | Negative/very large elapsed | Monotonic & input validation |
| Wrong version tag | V0/V1 bị gộp | Source identity validation |
| Privacy suppression | Nhóm nhỏ không hiển thị | LOW_SAMPLE/UNKNOWN, không 0 lỗi |
| Vendor outage | Third-party dashboard trống | Alternate sources và on-call |

Nếu pipeline telemetry hỏng sau release, **không được báo green** chỉ vì chart không cập nhật; trạng thái đúng là **INSUFFICIENT_EVIDENCE/BLOCKED**.

## 15. Dashboard theo dõi startup, màn hình và API trên từng bản

### 15.1. Bốn khu vực của dashboard

```text
RELEASE CONTEXT
  platform, exact build/version, store stage, source/CI artifact,
  rollout fraction if supported, backend/flag revision

PERFORMANCE
  startup cold/warm/hot p50/p95/p99 and completion rate
  tap-to-usable p50/p95/p99 by route
  frame jank/hang by device/OS

API + BUSINESS
  first-attempt success, attempt success, operation ACK success,
  created-to-ACK within window, pending backlog, error classes

EVIDENCE QUALITY + ACTIONS
  source freshness, sampling, valid n, cohort coverage, known gaps,
  guardrail results, owners, release approval, incident decisions
```

Nên hiện **n, numerator/denominator, đơn vị và source** bên cạnh mỗi metric. Một số p95 không có sample count, hoặc biểu đồ `API success=90%` không nói cách tính, không đủ để duyệt rollout.

### 15.2. Bảng đánh giá tổng hợp fixture

Các dữ liệu sau là **các nguồn synthetic riêng**, không tự kết hợp bằng trung bình hay diễn giải thành một experiment:

| Chỉ số | Baseline V0/W0 | V1/W1 | Kết luận giới hạn |
|---|---:|---:|---|
| Android cold launch nearest-rank p50 | 1.250ms, n=20 | 1.500ms, n=20 | +20%, mẫu nhỏ |
| Android cold launch nearest-rank p95 | 1.900ms, n=20 | 3.500ms, n=20 | +84,21%, cần confirm trên production |
| Android NotesTapToUsable p95 | 850ms, n=5.000 | 1.450ms, n=6.000 | +600ms, vượt ngưỡng giả định 1.200ms |
| Android logical API op ACK success | 980/1.000=98% | 900/1.000=90% | −8pp, cần xem request/receipt |
| Android attempt success | 980/1.090≈89,91% | 900/1.160≈77,59% | Retry/failure tăng |
| iOS NotesTapToUsable p95 | 900ms | 980ms | +80ms, nhánh iOS riêng |
| Android frame jank sample | Không cho | 24/500=4,8% | Không suy baseline hoặc user rate |
| Offline created→ACK | Không cho | 900/1.200=75% | Nhánh OFFLINE-125 độc lập |

**Không giả 1.200 offline operations và 1.000 attempted ops trong bảng API là cùng tập**, vì OFFLINE-125 đã được định nghĩa là nhánh riêng. Android cold launch n=20 lab sample không đủ kết luận population thật. iOS 900/980ms thuộc instrumented contract, không phải MetricKit OS launch.

### 15.3. Biểu đồ hữu ích cho điều tra

- Time-series p50/p95 startup **theo cold/warm/hot**, versionCode và device class.
- Per-route tap-to-usable p95, completion/cancellation/timed out counts.
- Frame jank % theo source definition và scroll/camera/list state.
- API attempts per operation, error class, retry count, 429/5xx/timeout.
- Created→ACK duration và pending backlog age histograms.
- V0 vs V1 và backend revision overlays có annotation deploy/flag changes.
- Heatmap route × device/OS/network có sample counts, ẩn buckets quá nhỏ.
- Data quality (late events, source delay, event loss, instrumentation coverage).

Một chart có nhiều đường nhưng không có reference version/metric contract sẽ dẫn tới so sai. Dùng annotations mốc release, backend deploy, flag changes và monitoring outage, **không giả correlation là causation**.

### 15.4. Thresholds là chính sách nội bộ, không phải OS guarantee

Policy học thuật **REL-MON-125**:

```yaml
policyId: perf-monitoring-synthetic-v1
android:
  notesTapToUsableP95MaxMs: 1200
  notesTransitionMinCompletedSamples: 2000
  logicalSyncSuccessMinPct: 95.0
  logicalSyncMinAttemptedOperations: 500
  coldStartupLabSamplesForReleaseDecision: "INSUFFICIENT_ALONE"
ios:
  notesTapToUsableP95MaxMs: 1200
requireValidSourceAndWindow: true
requireFailureAndCancellationCounts: true
severeDataLossOrSecurity: "HALT_OR_CONTAIN_IMMEDIATELY"
onMissingTelemetry: "HOLD_EXPANSION_AND_INVESTIGATE"
independentApprovalForExpansion: true
```

Những con số là **tự chọn để dạy cách đo**, không phải chỉ tiêu chính thức Android vitals/Apple MetricKit, không phải SLA phù hợp mọi app. Trước khi áp thật, cần baseline/impact/error-budget risk analysis và review. Với app dùng hàng tuần, một window 24h có thể không đủ; với incident P0, không chờ sample minimum.

### 15.5. Khi một metric xanh nhưng nghiệp vụ đỏ

Giả sử iOS p95 route 980ms dưới guardrail 1200ms, nhưng 100 notes đã bị gửi nhầm owner do bug account switch. Kết luận **không phải iOS đủ điều kiện phát hành**: data isolation invariant có severity cao hơn performance score.

Ngược lại, Android screen p95 1450ms vượt guardrail nhưng crash/ANR không tăng, vẫn có ảnh hưởng user experience đáng kể; có thể cần **hold rollout/triage** thay vì giả không có crash thì không vấn đề.

## 16. Release gate và cảnh báo dựa trên trải nghiệm thực

### 16.1. Bốn mức quyết định

| Trạng thái | Khi nào | Hành động |
|---|---|---|
| **READY_FOR_REVIEW** | Dữ liệu đủ, health trong policy, không có severe incident | Người có quyền xem lại và phê duyệt tăng release |
| **HOLD** | Metric performance/API không đạt hoặc rủi ro cần triage | Giữ phạm vi phân phối, điều tra, không tự mở rộng |
| **BLOCKED/UNKNOWN** | Nguồn thiếu, sample ít, filter/build sai, snapshot chưa complete | Sửa monitoring/quan sát thêm, không tự coi PASS |
| **HALT/CONTAIN** | Data loss, privacy/security incident hoặc degradation nghiêm trọng theo policy | Kích hoạt response đúng store/platform/backend |

Không phải mọi phát hiện p95 chậm đều yêu cầu halt ngay; severity và user impact quyết định. Ngược lại, data leakage có thể cần **halt/contain ngay** dù không có metrics đủ n. Cần owner và policy exception theo quyền rõ ràng.

### 16.2. Mẫu hàm quyết định Kotlin thuần

```kotlin
data class ReleaseQuality(
    val sourceValid: Boolean,
    val windowComplete: Boolean,
    val outcomesCovered: Boolean,
    val completedNotesTransitions: Int,
    val notesTapToUsableP95Ms: Double?,
    val attemptedSyncOperations: Int,
    val acknowledgedSyncOperations: Int,
    val severeDataLossOrSecurity: Boolean
)

enum class ReleaseDecision {
    HALT_OR_CONTAIN,
    HOLD_AND_TRIAGE,
    BLOCK_INSUFFICIENT_EVIDENCE,
    READY_FOR_INDEPENDENT_REVIEW
}

fun decideQuality(q: ReleaseQuality): ReleaseDecision {
    if (q.severeDataLossOrSecurity) {
        return ReleaseDecision.HALT_OR_CONTAIN
    }

    val p95 = q.notesTapToUsableP95Ms
    if (!q.sourceValid || !q.windowComplete || !q.outcomesCovered ||
        q.completedNotesTransitions < 0 ||
        q.attemptedSyncOperations <= 0 ||
        q.acknowledgedSyncOperations < 0 ||
        q.acknowledgedSyncOperations > q.attemptedSyncOperations ||
        p95 == null || !p95.isFinite() || p95 < 0.0
    ) {
        return ReleaseDecision.BLOCK_INSUFFICIENT_EVIDENCE
    }

    // Demo-only minimum samples for this local policy.
    if (q.completedNotesTransitions < 2_000 ||
        q.attemptedSyncOperations < 500
    ) {
        return ReleaseDecision.BLOCK_INSUFFICIENT_EVIDENCE
    }

    val operationSuccessPct =
        100.0 * q.acknowledgedSyncOperations /
        q.attemptedSyncOperations

    // Demo-only guardrails, not Google or Apple thresholds.
    if (p95 > 1200.0 || operationSuccessPct < 95.0) {
        return ReleaseDecision.HOLD_AND_TRIAGE
    }

    // Release/store actions require a separate authorized gate.
    return ReleaseDecision.READY_FOR_INDEPENDENT_REVIEW
}
```

**Giới hạn:** hàm không xác minh histogram, traffic mix, input truth, sampling hay provider rollout state; các thuộc tính `sourceValid/windowComplete/outcomesCovered` phải đến từ hệ thống kiểm data quality đáng tin. `p95` là đầu vào từ estimator đã xác thực, không tính bằng averaging per-device p95. Hàm chỉ **đề xuất**; không có credential gọi Google Play hoặc App Store.

### 16.3. Unit tests cho chính sách

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ReleaseDecisionTest {
    private fun w1() = ReleaseQuality(
        sourceValid = true,
        windowComplete = true,
        outcomesCovered = true,
        completedNotesTransitions = 6_000,
        notesTapToUsableP95Ms = 1450.0,
        attemptedSyncOperations = 1_000,
        acknowledgedSyncOperations = 900,
        severeDataLossOrSecurity = false
    )

    @Test fun postReleaseRegressionHoldsExpansion() {
        assertEquals(
            ReleaseDecision.HOLD_AND_TRIAGE,
            decideQuality(w1())
        )
    }

    @Test fun healthySnapshotOnlyAllowsReview() {
        assertEquals(
            ReleaseDecision.READY_FOR_INDEPENDENT_REVIEW,
            decideQuality(
                w1().copy(
                    notesTapToUsableP95Ms = 900.0,
                    acknowledgedSyncOperations = 980
                )
            )
        )
    }

    @Test fun missingTelemetryBlocksExpansion() {
        assertEquals(
            ReleaseDecision.BLOCK_INSUFFICIENT_EVIDENCE,
            decideQuality(w1().copy(windowComplete = false))
        )
    }

    @Test fun smallSamplesAreNotAutomaticPass() {
        assertEquals(
            ReleaseDecision.BLOCK_INSUFFICIENT_EVIDENCE,
            decideQuality(w1().copy(completedNotesTransitions = 30))
        )
    }

    @Test fun dataLossOverridesMissingSamples() {
        assertEquals(
            ReleaseDecision.HALT_OR_CONTAIN,
            decideQuality(
                w1().copy(
                    completedNotesTransitions = 2,
                    severeDataLossOrSecurity = true
                )
            )
        )
    }
}
```

Các unit tests trên là **source minh họa chưa chạy** và chưa bao gồm setup Gradle/JVM/JUnit. Tập test phải bổ sung NaN/infinity, zero attempts, operation count sai, data sources mismatched, concurrent release actions, backdated telemetry, P0 override và UI/device/production integration. Một unit test xanh **không chứng minh backend receipts hoặc app user experience đúng**.

### 16.4. Tính quyết định từ fixture

Ở W1 Android:

- Notes screen p95 = **1.450ms**, n=6.000, ngưỡng ≤1.200ms → **vượt 250ms**.
- Sync logical operation success = **900/1.000 = 90%**, ngưỡng ≥95% → **thiếu 5 điểm phần trăm**.
- Source completeness giả định đã đạt ở bảng này.

Kết quả: **HOLD_AND_TRIAGE**, không mở rộng release fraction/channels tự động. Vì W1 này **không có evidence P0** được cung cấp, không tự tuyên bố đã phải halt mọi user hay đã xảy ra data loss; cần triage. Nếu trong nhánh khác có mất note/owner leakage, **HALT_OR_CONTAIN** ưu tiên hơn số p95/success.

### 16.5. Vì sao không cho controller auto-halt theo một điểm dữ liệu?

Một p95 thay đổi mạnh có thể do schema metric mới, measurement outage hoặc device mix. Điều đó **không** nghĩa nên bỏ qua cảnh báo; đúng hơn:

- Kiểm source freshness, metric contract, version/build filter.
- Kiểm device/OS/network strata và startup type.
- Kiểm main-thread traces, backend deploy và retry policy.
- Có deadline cho hold, không trì hoãn vô hạn.
- Nếu severe data/security incident, có đường emergency halt với audit.
- Nếu automation được cấp quyền, cần được thiết kế/diễn tập để **không halt nhầm app/track** và không làm tăng release sau một lệnh halt stale.

Một controller có thể tự kích hoạt containment theo policy khi high-confidence severe signal, nhưng phải có explicit permission scopes, audit và đường manual override.

### 16.6. Mỗi lần tăng release cần evidence mới

Trước khi tăng phân phối:

1. Đúng app binary/version/build và release channel.
2. Đúng backend revision/feature flags; không che đổi config.
3. Đủ exposure và complete snapshot **sau giai đoạn hiện tại**.
4. Performance, API operation success và safety invariants đạt.
5. Không có P0/P1 chưa giải quyết, quan sát các device/OS trọng yếu.
6. Có human/independent approval theo risk.
7. Có operator với quyền đúng store và rescue plan.
8. Verify provider receipt và actual release state sau thao tác.

**Không lấy dữ liệu của giai đoạn 10% để suy giai đoạn 50% đã ổn**, vì người mới update có device/region/usage mix khác.

## 17. Runbook điều tra startup, màn hình và API sau phát hành

### 17.1. Bước 0: triage mức độ ảnh hưởng

| Tín hiệu | Có thể là | Phản ứng ban đầu |
|---|---|---|
| Startup p95 tăng, launch success ổn | Perf regression/lab mix | HOLD expansion, điều tra trace |
| Notes screen p95 chậm riêng low-RAM | Decode/DB/layout | Device repro, segment, perf fix |
| HTTP attempt success giảm mạnh | Transport/server/auth/retry storm | Phân tích error classes và backend |
| Logical sync ACK giảm, 202 tăng | Queue lag/process async | Kiểm server receipts/outbox age |
| Pending offline tăng, attempts vẫn thành công | OS scheduling/network constraints | Theo dõi backlog/UX; không kết luận server khỏe hoàn toàn |
| User báo NOTE-125 mất dữ liệu | Data integrity P0 tiềm ẩn | Bảo vệ dữ liệu/contain ngay, không chờ p95 |
| Telemetry trống sau update | SDK/consent/ingestion failure | BLOCKED, khôi phục observability |
| iOS chỉ có Jetsam/hang, không crash | Memory/UI responsiveness | MetricKit/Instruments/device diagnostics |

Đầu tiên xác minh **ai bị ảnh hưởng, phiên bản nào, mức nghiêm trọng**, rồi mới đổ lỗi cho phần client/server. Cảnh báo cần link incident owner, not just a dashboard screenshot.

### 17.2. Bước 1: kiểm version/source/time

```text
App: Field Journal (synthetic)
Platform: Android
Build: versionCode 370100
Window: W1, complete in the exercise
Notes screen p95: 1450 ms (n=6000)
Sync ACK success: 900 / 1000
Backend revision: API-rev-18
Feature revision: sync-v2
Release action: NONE_EXECUTED
```

Kiểm source data có stale không, filtered đúng V1 không, iOS/Android separated, telemetry SDK changed không. Nếu W1 là window theo UTC nhưng backend dùng giờ local, điều chỉnh window alignment trước khi so.

### 17.3. Bước 2: khoanh vùng startup

Kiểm:

- Cold/warm/hot mix có thay đổi?
- Suy giảm trên first-launch-after-update hay mọi launch?
- `Application.onCreate`, dependency injection, database migration có work mới?
- Main thread blocked by disk IO/network/image decode?
- OS/thermal/RAM/device models nào nổi bật?
- Có SDK tự làm chậm trước first frame?
- Launch crash/black screen làm mất các end events?

Nếu chỉ slow cold launch sau update, có thể optimize migration/cache với safety checks; không “fix” bằng việc bỏ qua schema consistency hoặc hiển thị dữ liệu sai account.

### 17.4. Bước 3: khoanh vùng screen route

Kiểm:

- S0→S3 first frame và S0→S5 usable khác nhau bao nhiêu?
- Cache có sẵn mà UI vẫn chờ network không?
- DB query/index/search/decoding gây delay?
- UI rendering/jank khi list xuất hiện?
- Nút interaction đã enable nhưng thao tác save có hoạt động?
- Deep link route khác tab route không?
- Note/media count, low-RAM, permission state, account switching?

Một screen p95 cao vì **cache bị bỏ** sau refactor là hướng điều tra khác với jank do ảnh; cùng chỉ số 1450ms không chỉ ra root cause duy nhất.

### 17.5. Bước 4: khoanh vùng API

Tách:

```text
DEVICE:
  radio/network, DNS/TLS, client timeout, battery/OS constraints

CLIENT:
  request queue, retries/backoff, cancellation, parsing, persistence

BACKEND:
  auth/rate-limit, service handler, DB/queue, idempotency, receipt

USER WORKFLOW:
  note visible locally, ACK persisted, synchronized to other device
```

Truy `OP-125` qua correlation refs theo quyền, không log nội dung note. Với timeout, hỏi **server đã commit chưa**. Với HTTP 202, hỏi **job hoàn tất hay vẫn queue**. Với 409, hỏi **conflict cần merge**. Với 401, hỏi **session/reauth**. Với 429, kiểm `Retry-After`/backoff theo contract. Không retry 403 vô hạn.

### 17.6. Bước 5: chọn containment theo loại lỗi

| Nguồn lỗi có bằng chứng | Mitigation khả thi | Cảnh báo |
|---|---|---|
| Main-thread image decode | Disable nonessential preload/ship client fix | Client offline có thể không nhận flag |
| DB migration blocking | Client hotfix với migration an toàn | Không phá dữ liệu cũ |
| Remote config đòi fresh network để mở screen | Cache/fallback/default sửa khi an toàn | Flag có TTL và owner |
| Backend queue lag | Scale/repair queue, improve receipts | Không nói 202 = commit |
| Retry storm từ V1 | Rate/backoff/kill switch + hotfix | Đừng làm mất outbox |
| 401 do session expiry | Reauth/token refresh UX hợp lệ | Không log credentials |
| 409 conflict | Server/client merge policy | Không overwrite last-write |
| P0 data exposure | Block unsafe operation/incident response | Phải bảo vệ nhiều app versions |

Một server kill switch có thể dừng hành vi mới nhưng không sửa binary đã cài hoặc local DB. Android Play rollout halt và iOS phased release pause (khi provider hỗ trợ) không tự downgrade mọi thiết bị; phải theo dõi người đã update và phát hành bản sửa có provenance riêng.

### 17.7. Bước 6: xác minh fix bằng cùng metric contract

Sau fix phải:

1. Test source/commit và artifact riêng, đúng store/distribution identity.
2. Re-run lab cold/warm/hot and route macros trên device nguy cơ cao.
3. Giữ metric start/end và percentile estimator để comparison hợp lệ.
4. Test server operation ACK, retry/idempotency và offline backlog.
5. Reproduce lỗi trên V1/fixture, verify V2 sửa nhưng không hỏng V0.
6. Kiểm battery/memory/privacy/accessibility không regress.
7. Đọc production metrics V2 sau đủ exposure, có source completeness.
8. Kiểm user data recovery/trạng thái pending, không chỉ đồ thị p95.

Không đóng incident chỉ vì V2 p95 nhìn đẹp khi V2 mới có 30 launches hoặc event source bị tắt.

### 17.8. Biên bản quyết định mô phỏng

```text
INCIDENT: PERF-125 (SYNTHETIC)
Platform/build: Android V1, versionCode 370100
Snapshot: W1, data complete in exercise
Notes route: 1450 ms p95 (6000 completed)
Sync operations: 900/1000 = 90% acknowledged
Policy: route <=1200ms, sync >=95%
Decision: HOLD_AND_TRIAGE
Severity: UNDER_REVIEW; no P0 evidence supplied in this branch
Likely domains: UI cache/render + retry/backend receipts
Android/iOS store action: NOT_EXECUTED
Owner: release on-call + Android/backend leads
Next evidence: per-device routes, 4xx/5xx/retry breakdown,
               OS traces, user cancellation, offline backlog
```

Biên bản trên chỉ là **recommendation của fixture**, không phải Google Play/App Store đã bị dừng. Trong sự cố thật, sau khi operator có quyền hành động phải lưu provider receipt, applied state và người phê duyệt.

## 18. Bài thực hành tổng hợp: `REL-MON-125`

### 18.1. Đề chung và quy ước chấm

Bạn phụ trách giám sát sau phát hành hai ứng dụng native của **Nhật ký hiện trường**. Hãy đọc các bảng và phân biệt:

- Điều gì thuộc **Android startup/screen**?
- Điều gì thuộc **iOS startup/screen**?
- Điều gì thuộc **HTTP attempts**, **logical sync operations**, **operations đã tạo nhưng pending**?
- Dữ liệu nào là raw samples đủ tính percentile và dữ liệu nào chỉ là **p95 đã đo do dashboard cung cấp**?
- Khi nào có thể đưa release sang review; khi nào phải hold, block hoặc contain?
- Làm sao phản ứng mà không xóa bản nháp hoặc upload secret/PII?

Tất cả các nhánh A–L dưới đây là **tình huống độc lập**, trừ khi có câu yêu cầu dùng dữ liệu chung được chỉ rõ. Không cộng một nhánh `SIMP-125` với `API-SYNC-125` hoặc `OFFLINE-125`. Các số liệu chỉ dùng thực hành; không có users/Play/App Store/MetricKit data thật.

### 18.2. Nhánh A — p50 nhìn ổn nhưng p95 startup xấu

**Đề:** với 20 cold-launch samples V0/V1 ở mục 7, tính p50, p90, p95, p99 bằng **nearest-rank**. So mức tăng p50 và p95.

**Tự đối chiếu:**

| Percentile | V0 | V1 | V1−V0 |
|---|---:|---:|---:|
| p50 | 1.250ms | 1.500ms | +250ms (+20%) |
| p90 | 1.800ms | 3.100ms | +1.300ms |
| p95 | 1.900ms | 3.500ms | +1.600ms (≈+84,21%) |
| p99 | 2.100ms | 4.700ms | +2.600ms |

Kết luận: **tail regression đáng kiểm**, nhưng chỉ có 20 samples/cohort nên không suy production p95 chắc chắn tăng 84,21%. Cần sample đủ, cùng launch type/device/OS và OS/SDK measurement contract; không tự đặt `HALT` chỉ từ một test nhỏ nếu không có severity khác.

### 18.3. Nhánh B — màn hình Notes chậm trong production

**Đề:** Android p95 `NotesTapToUsable` V0=850ms (n=5.000), V1=1.450ms (n=6.000). Guardrail synthetic ≤1.200ms. Tính absolute/relative difference, policy decision.

**Tự đối chiếu:**

\[
1450-850=600\text{ ms},
\quad \frac{600}{850}\times100\%\approx70{,}59\%.
\]

V1 vượt guardrail **250ms**. Nếu nguồn/window valid, đủ n và không có P0 evidence, trạng thái gợi ý **HOLD_AND_TRIAGE**, không mở rộng fraction tự động. Điều tra cached content, main-thread DB/bitmap decode, frame jank, first-launch migration và OS/device cohorts. Nếu đang xảy ra P0 data loss, xử lý severity cao hơn.

### 18.4. Nhánh C — retries làm hai tỷ lệ success khác nhau

**Đề:** từ bảng API-SYNC-125 W1, tính first-attempt success, attempt-level success, logical-operation success.

**Tự đối chiếu:**

```text
W1 first success: 800 / 1000 = 80%.
W1 attempt success: 900 / 1160 ~= 77.59%.
W1 operation success by deadline: 900 / 1000 = 90%.

Counts:
  800 first successful attempts
  200 first failed/unknown attempts
  160 retry attempts
  100 successful retries
  60 failed retries
  40 failed without retry
  900 acknowledged operations
  100 not acknowledged by deadline
```

Không gọi 90% là HTTP attempt success; cũng không gọi 77,59% là “77,59% users”. Phải ghi denominator và nguồn có receipt xác thực.

### 18.5. Nhánh D — so với baseline API V0

**Đề:** W0 logical success=980/1.000, W1=900/1.000. Chênh theo **điểm phần trăm** và tương đối?

**Tự đối chiếu:**

\[
98\%-90\%=8\ \text{điểm phần trăm suy giảm}.
\]

\[
\frac{90-98}{98}\times100\%\approx-8{,}16\%
\]

là thay đổi tương đối trong fixture. Nếu policy cần ≥95% success, W1 **thiếu 5pp**. Cần phân tích 401/403, 409 conflicts, 429, 5xx, timeout và retries; không quy ngay lỗi cho V1 nếu backend deploy thay đổi.

### 18.6. Nhánh E — thao tác được tạo nhưng chưa từng gửi

**Nhánh độc lập OFFLINE-125:** 1.200 operations được tạo; 900 có ACK, 100 attempted chưa ACK, 200 unattempted vì offline/OS constraints.

**Tự đối chiếu:**

\[
\text{Created-to-ACK within window}=\frac{900}{1200}\times100\%=75\%.
\]

Tỷ lệ của operations **đã attempted** = `900/1000 = 90%`, nhưng không được nói “90% tất cả notes đã sync”. UI còn 300 not-ACK operations; phải theo dõi backlog age, UX pending và reconciliation chứ không xóa nháp.

### 18.7. Nhánh F — HTTP 202 và queue lag

**Nhánh độc lập:** 500 POSTs trả HTTP 202 nhanh trong 150ms; job server chỉ commit 320 operations sau 10 phút, 180 còn queued.

**Tự đối chiếu:** API acceptance rate theo contract có thể là **500/500=100%**, nhưng **final operation completion within 10 minutes=320/500=64%**. Không chuyển cả 500 notes sang SYNCED. Cần queue monitoring, receipts, timeout/deadline policy và telemetry cách ly từ server. Nếu user offline chờ hơn 10 phút, cần thông báo trạng thái và tiếp tục reconcile.

### 18.8. Nhánh G — completion-only p95 gây hiểu nhầm

**Nhánh độc lập:** trong 1.000 navigation attempts, 700 hoàn thành với p95 completed=300ms, 200 bị user cancel và 100 timeout/crash; dashboard hiện “300ms p95”.

**Tự đối chiếu:**

\[
\text{Completion rate}=\frac{700}{1000}\times100\%=70\%.
\]

Không nói “95% mọi người thấy màn hình trong 300ms” vì chỉ 700 completed trong 1.000 attempts. Cần hiển thị `700 completed, 200 canceled, 100 timed-out/crashed`, phân tích nguyên nhân cancellation, và có riêng latency của successful completions.

### 18.9. Nhánh H — network mix và Simpson's paradox

**Nhánh độc lập SIMP-125:** bảng mạng tốt/mạng chậm ở mục 13.3.

**Tự đối chiếu:** V0 overall ≈85,45%; V1 overall ≈54,09%, dù V1 cải thiện success trong từng nhóm 90→95% và 40→50%. Sự thay đổi tỷ trọng mạng chậm có thể giải thích khác biệt overall. Không dùng nghịch lý để tự tuyên bố V1 an toàn; absolute user impact và severity vẫn quan trọng.

### 18.10. Nhánh I — iOS p95 dưới guardrail không bảo đảm toàn release

**Nhánh độc lập IOS-SCREEN-125:** iOS p95 route V0=900ms, V1=980ms; guardrail 1.200ms.

**Tự đối chiếu:** tăng **80ms (~8,89%)**, dưới guardrail synthetic. Đây chỉ là **một metric của iOS route**; vẫn cần completion/cancellation, MetricKit/launch/hang, API receipts và data integrity. Không suy iOS “đã vượt mọi gate” hoặc gộp p95 Android/iOS thành một số.

### 18.11. Nhánh J — ứng dụng crash trước analytics initialization

**Nhánh độc lập:** V1 bị crash khi mở app trên một model RAM thấp; dashboard custom chỉ có 20 startup completed events với p95 500ms.

**Tự đối chiếu:** nguồn custom có **survivorship bias**; crash trước SDK init không được ghi. Phải kiểm OS/Play/Apple crash/Jetsam/ANR/watchdog diagnostics và các device tests; status **INSUFFICIENT_EVIDENCE/INCIDENT_TRIAGE**, không gọi “startup tốt 500ms”. Nếu crash làm mất dữ liệu nhạy cảm, escalate severity dù n thấp.

### 18.12. Nhánh K — client response thành công, UI chưa cập nhật

**Nhánh độc lập:** server đã commit OP-125 và trả receipt revision 91. App bị kill trước khi lưu local ACK; sau relaunch UI vẫn báo pending.

**Tự đối chiếu:** server operation có thể thành công, nhưng **user-visible completion/reconciliation chưa xong**. App cần query receipt theo owner/operation key, persist ACK atomically và cập nhật UI; không retry blind tạo duplicate note. Nếu user A logout rồi B login, phải fence receipt A. Không sửa bằng cách gán tất cả pending=SYNCED.

### 18.13. Nhánh L — sample thiếu nhưng có data-loss

**Nhánh độc lập:** chỉ có 50 transitions V1, p95 dưới guardrail, API attempt success 100%, nhưng có bằng chứng verified server commit đã ghi note của account A vào B.

**Tự đối chiếu:** đây là **P0 security/data isolation**. Kết quả **HALT_OR_CONTAIN ngay** theo incident policy, không chờ 2.000 samples hoặc p95 vượt. Bảo vệ dữ liệu, chặn operation xấu trên backend khi có thể, lưu forensic evidence tối thiểu, thông báo security/privacy owners và kiểm các versions cũ. Không tiết lộ raw notes/token trong dashboard.

### 18.14. Bảng tóm tắt không trộn nhánh

| Nhánh | Dữ kiện chính | Cách xử lý |
|---|---|---|
| A | 20 startup samples, p95 V1 +84,21% | Verify tail regression, chưa suy production |
| B | Route p95 1.450ms >1.200ms | HOLD_AND_TRIAGE |
| C | 900/1.160 attempts vs 900/1.000 operations | Ghi hai denominators |
| D | Op success 98→90% | −8pp, triage |
| E | 900 ACK/1.200 created | 75% timely E2E |
| F | 500 accepted, 320 committed | 64% final within deadline |
| G | 700 completed/1.000 started | 70% completion, p95 chỉ completed |
| H | Network mix đảo hướng overall | Stratify, don't claim causation |
| I | iOS p95=980ms | Metric pass chưa đủ toàn release |
| J | Startup crash before SDK | Data incomplete, OS evidence |
| K | Server ACK, client pending | Reconcile owner-safe |
| L | Verified cross-account data leak | HALT_OR_CONTAIN ngay |

### 18.15. Phiếu thực hành ghi số liệu trung thực

```text
EXERCISE: REL-MON-125 / BRANCH [A-L]
DATA CLASSIFICATION: SYNTHETIC
Platform and exact app version/build: [...]
Release channel / exposure: [...]
Window and timezone: [...]
Metric schema/version/start/end: [...]
Data source, sample/consent coverage, freshness: [...]

PERFORMANCE
  startup type and valid n: [...]
  p50/p95, estimator: [...]
  route, first usable checkpoint: [...]
  started/completed/canceled/timeouts: [...]

API + BUSINESS
  logical operation count: [...]
  HTTP attempts and retries: [...]
  confirmed ACK count: [...]
  pending/overdue count: [...]
  error classes and backend revision: [...]

RELEASE DECISION
  READY / HOLD / BLOCKED / HALT-OR-CONTAIN: [...]
  source validation and uncertainty: [...]
  user impact and owner: [...]
  store action receipt: NOT_EXECUTED in exercise
  unit/device/server/store test results: NOT_RUN
  next evidence and follow-up: [...]
```

**Chấm điểm theo lý do và bằng chứng**, không theo con số đẹp: đúng event/denominator (3 điểm), tính p95/rates/pp đúng (2), phân biệt platform/route/cohort (1), nhận biết source/bias (1), containment & data safety (2), ghi trung thực tests/uncertainty (1). Tổng **10 điểm** chỉ là thang đánh giá bài tập, không phải score chất lượng sản phẩm thật.

## 19. Ma trận 80 ca kiểm thử giám sát sau phát hành

Các mã **`MON-01…MON-80`** là **thiết kế kiểm thử, chưa được thực thi**. Mỗi case nên có `platform, exact build, event schema, source/window, actor, test fixture, expected, actual evidence ref, result`. Nếu thiếu quyền/tool/data để thực thi thì ghi **NOT_RUN** hoặc **BLOCKED**, không chuyển thành PASS.

### 19.1. Startup Android/iOS và identity (MON-01…MON-16)

| Mã | Tình huống | Expected result | Lớp |
|---|---|---|---|
| **MON-01** | Android cold launch V0 trên test device | Ghi đúng launch type, TTID/TTFD source và versionCode | Android |
| **MON-02** | Warm start bị nhầm cold vì user mở lại app | Source contract phân loại theo OS/tool, không suy theo ngày | Android |
| **MON-03** | Hot start sau foreground return | Không gộp vào cold-start percentile | Cohort |
| **MON-04** | Splash skeleton render rất nhanh, notes chưa usable | TTID và usable screen đo riêng | Startup |
| **MON-05** | Gọi `reportFullyDrawn()` trong `onCreate` | QA phát hiện full-display checkpoint sai | Android |
| **MON-06** | First launch sau nâng cấp V0→V1 cần DB migration | Phân đoạn riêng first-upgrade startup | Migration |
| **MON-07** | Android process crash trước SDK init | Không đánh 0ms, tra OS/Play crash source | Observability |
| **MON-08** | Macrobenchmark cold startup n=20 | Không claim p95 đại diện production | Benchmark |
| **MON-09** | iOS SwiftUI `onAppear` trước data usable | Không đánh NotesUsable chỉ vì onAppear | iOS |
| **MON-10** | iOS scene active sau background | Không tự gán cold launch | iOS lifecycle |
| **MON-11** | iOS MetricKit data tới muộn | Freshness flag, không realtime assumption | MetricKit |
| **MON-12** | App Store build khác TestFlight build | Phân đoạn bằng build/UUID/source phù hợp | Distribution |
| **MON-13** | Android versionCode 370100 nhưng app ở internal track | Không mặc định production cohort | Distribution |
| **MON-14** | iOS build 37010 và Android versionCode 370100 | Không cộng startup durations thành một OS p95 | Cross-platform |
| **MON-15** | Login/reauth nằm giữa launch và usable | Measurement contract ghi rõ endpoint/redirect | UX |
| **MON-16** | App nhận deep link NOTE-125 khi lạnh | Track riêng deep-link-to-note-usable | Journey |

### 19.2. Màn hình, frame và percentile (MON-17…MON-32)

| Mã | Tình huống | Expected result | Lớp |
|---|---|---|---|
| **MON-17** | Tap Notes, first frame trước cached content | First frame và tap-to-usable khác span | UI |
| **MON-18** | Cached notes hiển thị, network pending | Screen có thể usable, data freshness metric riêng | Offline UX |
| **MON-19** | Data flow Ready nhưng frame chưa render | Không đánh rendered/usable trước checkpoint hợp lệ | Compose |
| **MON-20** | SwiftUI route task bị cancel khi user quay lại | Count canceled, không gán duration 0ms success | iOS |
| **MON-21** | 1.000 spans started, 700 completed | Completion rate=70%, p95 chỉ của completed | Denominator |
| **MON-22** | 200 canceled, 100 timeout/crashed | Ghi failure/cancel breakdown bên cạnh latency | Analytics |
| **MON-23** | START-125 V0 20 cold samples sorted | p50=1250, p95=1900 theo nearest rank | Math |
| **MON-24** | START-125 V1 20 cold samples sorted | p50=1500, p95=3500 theo nearest rank | Math |
| **MON-25** | Startup p95 V0→V1 | Tăng 1600ms, ≈84,21% tương đối | Math |
| **MON-26** | Startup p50 V0→V1 | Tăng 250ms, 20% tương đối | Math |
| **MON-27** | p99 với 20 samples, nearest rank | Rank 20=max; ghi high uncertainty | Stats |
| **MON-28** | Android Notes p95 850→1450ms | +600ms, ≈70,59% tương đối | Math |
| **MON-29** | Guardrail screen p95 1200ms | V1 vượt 250ms, HOLD when evidence valid | Policy |
| **MON-30** | iOS p95 900→980ms | +80ms, ≈8,89%, phân OS riêng | Math |
| **MON-31** | 24 janky frames/500 frames | 4,8% frames; không phải users affected | Rendering |
| **MON-32** | Per-region p95 được lấy trung bình | Reject, require raw/histogram merge strategy | Aggregation |

### 19.3. HTTP, retries, API và logical operations (MON-33…MON-48)

| Mã | Tình huống | Expected result | Lớp |
|---|---|---|---|
| **MON-33** | W0 900 first successes/1000 operations | First-attempt success=90% | Math |
| **MON-34** | W1 800 first successes/1000 operations | First-attempt success=80% | Math |
| **MON-35** | W0 980 successful/1090 attempts | Attempt success≈89,91% | Math |
| **MON-36** | W1 900 successful/1160 attempts | Attempt success≈77,59% | Math |
| **MON-37** | W0 980 ACK/1000 operations | Logical success=98% | Math |
| **MON-38** | W1 900 ACK/1000 operations | Logical success=90% | Math |
| **MON-39** | Logical success V0→V1 | −8 điểm phần trăm, không phải −8% tương đối | Reporting |
| **MON-40** | POST trả HTTP 202 accepted | Chưa SYNCED, phải chờ commit/receipt | Contract |
| **MON-41** | GET trả 304 với valid cache | Success theo conditional read contract, không có response body mới | HTTP |
| **MON-42** | HTTP 204 nhưng operation đòi receipt | Validate contract, không tự gán ACK | Contract |
| **MON-43** | HTTP 401/403 liên tục | Reauth/permission flow, không retry vô hạn | Security |
| **MON-44** | HTTP 409 revision conflict | Ghi conflict resolution, không overwrite note | Sync |
| **MON-45** | HTTP 429 có Retry-After | Backoff, không retry storm | Rate limiting |
| **MON-46** | Transport timeout sau server commit | Reconcile idempotency receipt trước retry | Reliability |
| **MON-47** | HTTP response 200 nhưng business payload error | Classification không tự tính logical success | Contract |
| **MON-48** | User cancel GET search | CANCELED riêng, kiểm abandonment, không quy server 5xx | UX |

### 19.4. Offline-first, telemetry và cohorts (MON-49…MON-64)

| Mã | Tình huống | Expected result | Lớp |
|---|---|---|---|
| **MON-49** | OFFLINE-125 900 ACK/1200 created | Timely E2E completion=75% | Math |
| **MON-50** | 200 unattempted vì offline/OS constraints | Pending backlog riêng, không bỏ khỏi created cohort | Offline |
| **MON-51** | OP-125 pending khi app kill rồi mở lại | Persist state, không đánh SYNCED trước ACK | Lifecycle |
| **MON-52** | Server ACK OP-125 nhưng local DB chưa update | Reconcile by owner/idempotency key | Sync |
| **MON-53** | User A logout, B login trước callback A | Owner fencing; không ghi nhầm dữ liệu A cho B | Security |
| **MON-54** | Backend 202 accepted, 180 jobs chưa commit | Final operation success riêng với acceptance | Queue |
| **MON-55** | Server 5xx tăng cùng lúc trên V0 và V1 | Kiểm backend revision, không đổ ngay cho V1 | Causality |
| **MON-56** | Android Doze hoãn WorkManager | Không coi delay bình thường = bug server | Background |
| **MON-57** | iOS BGTask được OS hoãn khi offline | Không hứa background sync ngay lập tức | Background |
| **MON-58** | Device timestamp clock skew âm | Dùng monotonic duration, server UTC ingress riêng | Time |
| **MON-59** | Event W1 tới hệ thống ở W3 | Watermark/late-arrival and recompute | Pipeline |
| **MON-60** | SDK gửi duplicate metric event khi retry | Deduplicate, không đếm thêm samples | Pipeline |
| **MON-61** | Event schema duration seconds bị đọc thành ms | Validation/unit normalization FAIL | Data contract |
| **MON-62** | Telemetry drop tăng sau V1 | Data health BLOCKED, không giả performance tốt | Monitoring |
| **MON-63** | SIMP-125 network mix thay đổi | Stratify, overall 85,45→54,09% không suy causation | Stats |
| **MON-64** | Rare device×region segment có một user | Privacy suppression/LOW_SAMPLE, không re-identify | Privacy |

### 19.5. Decision gate, incident, privacy và cross-platform (MON-65…MON-80)

| Mã | Tình huống | Expected result | Lớp |
|---|---|---|---|
| **MON-65** | W1 screen p95 1450/threshold 1200 | HOLD_AND_TRIAGE, không mở rộng tự động | Policy |
| **MON-66** | W1 operation ACK 900/1000, min95% | HOLD_AND_TRIAGE, thiếu 5pp | Policy |
| **MON-67** | Source window chưa complete nhưng số đẹp | BLOCK_INSUFFICIENT_EVIDENCE | Gate |
| **MON-68** | Route n=30, p95 thấp | Sample insufficiency, chưa READY | Gate |
| **MON-69** | P0 account A data visible to B | HALT_OR_CONTAIN ngay, không chờ n | Security |
| **MON-70** | Controller được yêu cầu đổi threshold sau breach | Đòi approval/versioned policy, audit | Governance |
| **MON-71** | Two operators increase vs emergency halt đồng thời | Safe locking/reconciliation, halt không bị stale increase lật | Concurrency |
| **MON-72** | Android Play rollout halt nhưng V1 users vẫn active | Tiếp tục monitoring/support, không tự downgrade | Distribution |
| **MON-73** | iOS phased release pause nhưng users đã cập nhật | Không claim uninstall/revert app | Distribution |
| **MON-74** | Test source logs chứa access token/note body | Privacy gate FAIL; scrub/revoke if leaked | Privacy |
| **MON-75** | Metrics labels gắn raw userID/location | Reject high-cardinality sensitive tags | Privacy |
| **MON-76** | Crash before SDK init nhưng OS reports signal P1 | Cross-source incident triage, không báo 0 crash | Observability |
| **MON-77** | V2 hotfix chỉ có 40 active users | Không claim production p95 repaired toàn bộ | Verification |
| **MON-78** | Flutter/RN/KMP shared code nhưng native startup khác | Giữ Android/iOS build/source/metric identity riêng | Cross-platform |
| **MON-79** | p95 giảm nhưng data loss NOTE-125 còn | Incident chưa close, cần recovery evidence | Business correctness |
| **MON-80** | Bài tập A–L gồm các fixture độc lập | Không cộng denominators hoặc bịa test execution | Full exercise |

### 19.6. Chọn tầng kiểm thử và bằng chứng

| Tầng | Phạm vi | Có thể chứng minh | Không thể chứng minh |
|---|---|---|---|
| **Pure unit** | Percentile nearest-rank, state machine, ratios, policy | Math/logic từ fixture | App render/OS provider thật |
| **Contract test** | Metric schema/units, HTTP receipt, idempotency, data validation | Client-server contract behavior trong test | Population production thật |
| **Android device** | Cold start, Compose, Macrobenchmark, WorkManager | Performance trên thiết bị/OS test | Toàn bộ OEM/regions |
| **iOS device** | Instruments, SwiftUI/UIKit, MetricKit/URLSession instrumentation | Behavior trên thiết bị iPhone/iPad test | Tất cả TestFlight/App Store users |
| **CI integration** | Source/digest/build identity, telemetry pipeline test | Release provenance, event ingestion in test | Vendor prod dashboard availability |
| **Backend integration** | Server ACK, 202 queue, timeout/retry, owner fencing | Logical operation semantics | UI visible state nếu chưa kiểm client |
| **Post-release monitoring** | Android vitals/Apple sources/client/backend/support | Số liệu trong population được quan sát | Người offline/opt-out/metrics missing |

Một JUnit pass cho `decideQuality()` chỉ chứng minh **logic nhận input như fixture**. Nó không chứng minh `sourceValid=true` phản ánh dữ liệu thật hay Play/App Store action đã diễn ra. Trong báo cáo kiểm thử, gắn **run ID, source snapshot ID, device/OS, version/build, outcome và người kiểm**; không đánh PASS cho live store nếu mới chạy mock.

## 20. Checklist vận hành giám sát sau phát hành

### 20.1. Trước release: định nghĩa và kiểm instrumentation

- [ ] Mỗi metric có owner, start/end event, unit, clock, metric schema version.
- [ ] Startup có định nghĩa cold/warm/hot theo nguồn và cơ chế đúng Android/iOS.
- [ ] Android TTID, TTFD và app “first usable screen” được ghi riêng.
- [ ] iOS app launch/scene activation và NotesUsable không bị gọi cùng một metric.
- [ ] Screen route có user tap, first content, usable và data freshness checkpoints hợp lệ.
- [ ] Completion/cancel/failed/timeout counters được đo cùng nguồn/window.
- [ ] Frame jank/hang metrics được đặt theo định nghĩa source/platform.
- [ ] API attempt outcome và logical operation outcome có schema khác nhau.
- [ ] 202 accepted không tự biến thành server committed.
- [ ] 304/204/409/401/403/429 xử lý theo API contract, không theo generic code màu xanh.
- [ ] Outbox giữ state PENDING/IN_FLIGHT/ACK, idempotency key và owner fencing.
- [ ] Android/iOS platform/build IDs và backend/flag revisions được instrument.
- [ ] Performance tags không chứa note text, media images, raw locations, tokens, account IDs.
- [ ] Sample/consent/coverage/excluded groups được công bố.
- [ ] Telemetry pipeline có schema validation, dedup, unit checks và late events handling.
- [ ] Data-as-of/completeness/watermark và missing-event alerts tồn tại.
- [ ] QA test cold/warm/hot, cached/offline/deep link/account switch trên thiết bị thật.
- [ ] CI tests có versioned source/metric contract và báo NOT_RUN rõ.
- [ ] Ghi provenance của AAB/IPA/OS toolchain; không dựa duy nhất marketing version.
- [ ] Guardrails SLO/SLI nội bộ được phê duyệt và có đường P0/P1 override.

### 20.2. Sau phát hành: xác minh có người dùng thực sự được đo

- [ ] Đúng platform/app/build/distribution channel, store state và exposure.
- [ ] Không giả 10% rollout = 10% users đã cài/đã active.
- [ ] Không trộn internal/closed testers với production users nếu filter có thể.
- [ ] Đọc source freshness, app version, OS/device/network mix.
- [ ] Ghi số starts/completions/cancellations bên cạnh startup p95.
- [ ] Ghi số screen route starts/completions bên cạnh tap-to-usable p95.
- [ ] Ghi percentiles p50/p95/p99 theo estimator phù hợp, kèm n.
- [ ] Không lấy trung bình p95 các cohort để suy p95 tổng.
- [ ] Android OS TTID/TTFD và custom usable screen ở biểu đồ riêng.
- [ ] iOS MetricKit data đến muộn được đánh as-of, không xem số chưa về là 0.
- [ ] Kiểm jank/hang/ANR/Crash/Jetsam bổ trợ khi p95 xấu hoặc completion giảm.
- [ ] Đối chiếu API first-attempt success, attempt success, logical ACK success.
- [ ] Đo created-to-ACK trong hạn, pending backlog và error breakdown.
- [ ] HTTP 5xx/429/401/409/timeout có category riêng; không gộp retry storm.
- [ ] Kiểm server receipt/idempotency trên sample synthetic/restricted case.
- [ ] Có annotation backend deployments/flag changes trong window.
- [ ] Kiểm user journeys: saved drafts, cached notes, media decode và owner isolation.
- [ ] Giữ privacy suppression/low sample indicator trên các nhóm nhỏ.
- [ ] Ghi operator, timestamp, snapshot/approval/incident ID khi ra quyết định.

### 20.3. Khi metrics xấu và cần quyết định

- [ ] Xác minh source/metric contract không thay, window complete.
- [ ] Không claim source xanh nếu SDK/crash reporting không gửi data.
- [ ] Đủ n cho percentile/operation rate theo chính sách hoặc ghi LOW_SAMPLE.
- [ ] So **cùng start/end/clock/population** của V0 và V1.
- [ ] Cold/warm/hot mix không bị trộn vào một số startup không giải thích.
- [ ] So low-RAM/device/OS/network/region/feature exposure.
- [ ] Phân biệt performance regression với backend outage.
- [ ] Kiểm route latency **thực sự usable**, không chỉ spinner/first frame.
- [ ] Kiểm server final commit khác HTTP acceptance.
- [ ] Kiểm pending operations chưa thử vì offline.
- [ ] Với W1 example, 1.450ms p95 >1.200ms và 900/1.000=90% <95% → HOLD.
- [ ] Với data loss/cross-owner issue, kích hoạt containment không cần đợi n tối thiểu.
- [ ] Không tăng store rollout theo cron khi gate BLOCKED/HOLD.
- [ ] Nếu halt/pause, xác minh provider state, không claim users đã rollback.
- [ ] Giữ support/telemetry cho users đã cài bản lỗi.
- [ ] Ghi owner, root-cause hypotheses, next evidence và deadline review.

### 20.4. Khi có hotfix hoặc server mitigation

- [ ] Fix có full SHA, build/version mới, artifact digest và QA release riêng.
- [ ] Android/iOS symbols/mapping phù hợp nếu crash/hang điều tra.
- [ ] Regression tests chạy lại trên low-RAM/slow network/offline/reconnect.
- [ ] Notes/attachments/outbox từ bản cũ được migrate/repair an toàn.
- [ ] V0↔V1↔V2 vẫn tương thích API/backend trong giai đoạn overlap.
- [ ] Flag/kill-switch có safe default và không phá pending persisted operations.
- [ ] Client retry/timeout policy được test với server receipt idempotent.
- [ ] Người dùng A→B không nhìn thấy dữ liệu hoặc ACK của A.
- [ ] Re-run performance measurements với **cùng metric contract**.
- [ ] New source/version được đưa vào dashboard; không trộn V1/V2 samples.
- [ ] Dữ liệu đủ exposure/freshness và có approval trước khi kết luận fix thành công.
- [ ] Theo dõi những users vẫn đang chạy V1 và support data recovery.
- [ ] Incident postmortem ghi instrumentation gaps/false greens.
- [ ] Raw telemetry/forensic data được giữ/xóa theo privacy policy.

### 20.5. Checklist chất lượng “một dòng số”

Trước khi dán “Startup p95 = 3,5s” vào release review, người viết nên trả lời:

```text
WHAT:
  metric name, start event, end event, unit, estimator

WHO / WHICH:
  platform, exact build, launch type, route, source population

WHEN:
  window start/end, timezone, as-of/data completeness

HOW MANY:
  sample count, starts/completions, failures/cancellations

HOW TRUSTWORTHY:
  sampling/consent, invalid/missing data, device mix, OS filters

SO WHAT:
  baseline, threshold policy, user impact, owner, next decision
```

Nếu một hàng không có đủ ngữ cảnh, không thể coi đó là evidence mạnh để ra quyết định phát hành.

## 21. Những sai lầm phổ biến và cách sửa

| Sai lầm | Vì sao sai | Cách sửa |
|---|---|---|
| “App start nhanh vì splash hiện trong 100ms” | Splash chưa usable | TTID vs TTFD vs business usable |
| Gọi `reportFullyDrawn` quá sớm | Tạo metric đẹp giả | Chốt essential content/visible checkpoint |
| Lấy iOS `onAppear` làm cold launch | Scene/view khác OS launch | Dùng launch metrics + route custom spans |
| Trộn cold/warm/hot | Workload khác | Segmentation theo launch type |
| Chỉ lấy completed durations | Bỏ cancel/timeout/crash tail | Count started/completed/fail/cancel |
| Dùng UTC client-server để trừ network latency | Clock skew | Monotonic per process, tracing time source |
| Cộng sample durations xuyên process death tùy ý | Clock/owner mất context | Span lifecycle/persisted states rõ |
| Trung bình p95 của các regions | Percentile không tuyến tính | Raw/mergeable histogram |
| Coi p99 với 20 samples là production truth | Nearest-rank p99=max ít mẫu | Nhiều data và confidence |
| Kết luận V1 code lỗi từ W1-W0 | Time/OS/network mix khác | Stratify và kiểm backend changes |
| Không kiểm dark/low-power/thermal | Performance condition khác | Device matrix |
| Đo frame time rồi gọi screen ready | UI vẫn spinner | Business usability checkpoint riêng |
| Jank frames / total frames = % users | Mẫu số khác | Frame metrics và user impact riêng |
| Đo API 200 là sync success | Server có thể chưa commit | Validated receipt/operation outcome |
| Đo HTTP 202 là SYNCED | Accepted != committed | Poll/receipt/reconciliation |
| Coi HTTP timeout chắc chưa commit | Response lost after commit có thể | Idempotency + reconcile |
| Retry tạo duplicate note | Không có stable idempotency | Outbox + server key/unique op |
| Gọi 409 luôn là 5xx outage | Thường conflict nghiệp vụ | Merge/reconciliation policy |
| Retry 401/403/429 vô hạn | Auth/rate limitation | Reauth/permission/backoff |
| Gộp HTTP attempts và logical ops | Retries nhân mẫu số | Hai metrics riêng |
| Bỏ offline pending khỏi denominator created | Overstates success | Created-to-ACK timely rate |
| Dùng 2xx rate khi UI not updated | Client state lag | User-visible outcome/reconciliation |
| Server ACK cho account A dùng trong B | Data isolation breach | Owner/session fencing |
| Bỏ qua missing telemetry khi chart xanh | Survivorship/ingest gap | Data health BLOCKED |
| Đồng nhất test lab và production p95 | Population khác | Benchmark + RUM/device cohorts |
| Dùng raw note text trong trace | Privacy violation | Opaque refs, aggregate safe labels |
| Dùng client-provided version label để cấp quyền | Telemetry có thể giả mạo | Server authorization independent |
| Tăng rollout tự động vì đến giờ | Không có fresh evidence | Gate + approval + provider state check |
| Halt Android/iOS rồi nói mọi máy quay về bản cũ | Halt không downgrade | Existing users support/hotfix |
| V2 p95 đẹp khi chỉ có 40 mẫu | Sample insufficiency | Coverage/freshness/segments |
| 0 crash nhưng mất notes | Crash không đo data correctness | Business safety invariant |

### 21.1. Câu nói “p95 tăng 50%” cần thêm gì?

Ví dụ nếu p95 từ 1.000ms lên 1.500ms, tăng tương đối 50%, nhưng điều đó không nói:

- Số mẫu bao nhiêu?
- Đã so cùng route/start/end source chưa?
- Có bao nhiêu lần timeout không nằm trong percentile?
- Vùng mạng/thiết bị nào đóng góp?
- Có ảnh hưởng đến tương tác chính hay chỉ prefetch nội dung không bắt buộc?
- Có backend outage chồng thời điểm?

Viết tốt hơn: “Trên Android V1 versionCode 370100, NotesTapToUsable p95 theo source X/window W1 là 1.450ms với n=6.000 completed transitions, tăng 600ms (~70,59%) so V0/W0 same contract; completion/timeout breakdown đang được kiểm.” Đó vẫn là observation, **chưa phải root cause**.

### 21.2. Một dashboard đẹp có thể che sự cố nghiêm trọng

Nếu app bỏ qua `NOTE-125` khi database corrupted, chỉ mở empty state rất nhanh, thì screen latency có thể **cải thiện**, nhưng trải nghiệm và dữ liệu **tệ đi**. Do đó:

- Screen-ready phải có invariant content/owner hợp lệ.
- Data correctness và crash/hang/ANR alerts độc lập performance.
- Server ACK không chứng minh local note còn nguyên.
- Feature flag không tự khôi phục dữ liệu đã xóa.
- Incident chỉ được đóng sau khi có user/business recovery evidence.

**Đừng tối ưu metric bằng cách thay đổi định nghĩa hoặc bỏ task quan trọng**. Tối ưu performance phải giữ đúng hành vi sản phẩm.

### 21.3. Khi sự kiện bị hủy không nhất thiết là lỗi

Một người tìm kiếm `note` rồi xóa query có thể hủy network GET cũ để lấy GET mới; điều đó đúng UX. Nhưng nếu mỗi khi chuyển sang background app hủy cả upload nghiệp vụ chưa commit, mất offline outbox, đó là lỗi. Cần phân biệt:

- Search/navigation request cancel hợp lệ.
- App background/suspension theo OS constraints.
- Timeout do network kém.
- Operation bị hủy có chủ đích và được server xác nhận.
- Client bug khiến mọi request bị cancel.

Chỉ số “cancel rate 20%” không tự chứng minh lỗi; định nghĩa operation và user journey quyết định severity.

### 21.4. Không chữa API success bằng “retry mọi thứ”

Retry 5xx hoặc timeout có thể có lợi khi transient, nhưng:

- Non-idempotent POST có thể tạo duplicate nếu không có operation key.
- Retry dày tạo **thundering herd** làm server xấu hơn.
- 401/403 cần auth/permission state, không chỉ retry.
- 409 cần merge/contract handling.
- 429 cần retry-after/backoff và fair scheduling.
- Mạng offline cần giữ queue bền vững, không loop nóng tốn pin.
- Tăng attempts làm attempt-level success nhìn khác operation-level success.

Chọn retry policy theo error class và deadline, dùng bounded exponential backoff/jitter khi phù hợp, cùng server idempotency và queue observability. Không khẳng định background scheduler sẽ thực thi đúng phút đã định.

## 22. Khi ứng dụng dùng Flutter, React Native, Kotlin Multiplatform hoặc nhiều kênh phát hành

### 22.1. Dùng chung nghiệp vụ không có nghĩa dùng chung runtime

Một sản phẩm đa nền tảng có thể dùng một backend `API-rev-18`, cùng contract `OP-125` và cùng nghiệp vụ ghi chú nhưng nhiều tầng performance riêng:

```text
Shared business:
  NOTE-125 created / OP-125 queued / server ACK / other-device visible
               |
      +--------+--------+
      |                 |
   Android            iOS
      |                 |
  OS startup         OS launch
  Compose/View       SwiftUI/UIKit
  frame jank         hang/display metrics
  WorkManager        BGTaskScheduler/URLSession
  Android build      iOS build UUID/build
      |                 |
      +------ Backend API-rev-18 -----+
```

API success **theo server receipt** có thể dùng định nghĩa business chung nếu schema giống nhau, nhưng startup/rendering và process lifecycle phụ thuộc OS. Không cộng một Android TTID với một iOS scene activation để lập “startup p95 cross-platform” không diễn giải.

### 22.2. Flutter và Dart AOT

Flutter có thêm các lớp cần quan sát:

- Dart app/engine initialization so với native Android/iOS startup.
- Widget build/layout/rasterization và shader-related performance.
- Native plugin calls (camera, SQLite, media) và bridge overhead.
- Dart isolate workload nếu có.
- Backend API layer và offline outbox.

Một “Flutter first frame” có thể không phải “danh sách note usable”. Sử dụng công cụ phù hợp Flutter framework + native profilers và custom user journey metric cùng semantic. Nếu app dùng deferred components hoặc plugin update, version build/feature flags cần ghi để giải thích cohort.

### 22.3. React Native và JavaScript engine

React Native có thể gặp:

- JS bundle loading và Hermes/JSC initialization.
- React rendering/bridge hoặc JSI native modules.
- Main-thread UIKit/Android View work, image decode/animations.
- Native network/SQLite/permission lifecycle.
- OTA JS updates nếu product thật dùng cơ chế này; không suy mặc định.

Nếu OTA update thay JS behavior mà Android/iOS binary version không đổi, phải có **JS bundle/update ID** trong performance cohort. Một crash native vẫn cần symbols native của đúng build; một JS error có mapping riêng. Không đặt JS bundle update IDs vào cơ chế authorization server.

### 22.4. Kotlin Multiplatform và native UI

Kotlin Multiplatform có thể dùng chung logic API/repository, nhưng:

- Android UI dùng Compose/View và Android startup/WorkManager.
- iOS UI dùng SwiftUI/UIKit và native app/scene lifecycle.
- Shared Kotlin/native frameworks có performance/interop overhead riêng.
- Networking/serialization library có thể dùng implementation khác trên mỗi OS.
- Shared business flow cần server receipt/owner fencing như nhau.

Không suy một bài unit test shared Kotlin đồng nghĩa startup/screen p95 hai OS đã đạt. Cần device QA và metric contracts native ở nơi xử lý render/lifecycle.

### 22.5. Release stages và monitor per-platform

| Thuộc tính | Android | iOS | Gợi ý |
|---|---|---|---|
| Store distribution | Play tracks/staged rollout | App Store/TestFlight/phased release khi hỗ trợ | Không gộp provider states |
| Binary identity | Application ID/versionCode/digest | Bundle ID/build/Mach-O UUID/dSYM | Map riêng |
| Source of OS performance | Android vitals/Perfetto/benchmark | MetricKit/Organizer/Instruments | Giữ source definitions |
| UI metric | Compose/View screen usable | SwiftUI/UIKit screen usable | Có thể chung semantic, tách platform |
| API logical op | OP-125 acknowledged by backend | Cùng receipt schema | Có thể so theo contract nếu populations phù hợp |
| Rollout halt | Play state theo provider | App Store provider-specific release pause | Không hứa auto-downgrade |

Release train V1 Android có thể tới users trước iOS vài ngày. Nếu backend thay trước khi iOS được phát, phải bảo đảm version V0 iOS vẫn hoạt động; có thể cần monitor V0/iOS và V1/Android đồng thời. Không suy deployment đồng thời chỉ vì marketing version là 3.7.0.

### 22.6. Bảo vệ pin, dữ liệu và quyền riêng tư khi giám sát

Một hệ thống đo performance tự tạo regression nếu gửi sự kiện liên tục:

- Không gửi mỗi frame dưới dạng HTTP request.
- Aggregate frame counts trong device/SDK nếu có thể.
- Batch events có bounded buffer/retention; xử lý offline đúng quota.
- Không chạy timer/network chỉ để upload telemetry khi app bị suspend.
- Tắt high-cost tracing sau investigation bằng policy/flag có audit.
- Không giữ raw notes/media/EXIF/sessions trong metric tags.
- Bảo đảm app vẫn hữu ích khi user từ chối optional analytics.
- Thiết lập purge/retention và quyền truy cập dữ liệu theo pháp luật/chính sách áp dụng.

Performance instrumentation cần **đo được overhead của chính nó**. Nếu một SDK thêm 300ms vào startup rồi báo app chậm hơn, nguyên nhân có thể nằm ở monitoring library; phải benchmark có/không có SDK theo thiết kế kiểm soát và không bỏ observability chỉ để làm đẹp số.

### 22.7. Chi phí mạng và server observability

Khi đo API:

- Đừng log full URLs có PII query parameters.
- Sử dụng route templates như `/notes/{id}` thay raw path.
- High-cardinality IDs nên đưa vào restricted traces, không metrics labels.
- Sampling tracing theo risk và giữ coverage metadata.
- Tách active network requests khỏi offline queued operations.
- Xem TLS errors/certificate trust riêng với HTTP failures.
- Tránh ghi request/response bodies mặc định để “debug 409”.
- Không share bearer token hoặc private signing credentials qua dashboards.

Một API call trên mạng cellular có thể tạo nhiều DNS/TCP/TLS phases hoặc connection reuse khác nhau; phải để transport tool theo đúng semantics mà không giả mọi request có handshake riêng. Cache/HTTP 304 cũng có latency/success contract khác GET 200 full response.

### 22.8. Dashboard tốt phải có đường giải thích cho non-engineers

Một biên bản product nên diễn đạt:

> “Ở Android build 370100, màn hình Danh sách ghi chú cần p95 1,45 giây cho nhóm 6.000 thao tác hoàn tất, cao hơn ngưỡng thử nghiệm 1,20 giây 250ms. Tỷ lệ operation đồng bộ có server receipt trong cửa sổ là 900/1.000 = 90%, thấp hơn ngưỡng nội bộ 95%. Chúng tôi giữ phạm vi phân phối, phân tích nhóm máy/mạng và backlog, không đánh các notes đang pending là đã đồng bộ.”

Đây là ví dụ **báo cáo giả định**, không phải trạng thái của sản phẩm thực. Chỉ nên kèm khẳng định “đã halt Play/App Store” khi có **provider receipt thực**. Một báo cáo đủ tốt phải trung thực với phần chưa biết: sampling, delay, device coverage, bản build và mức độ nghiêm trọng đang đánh giá.

## 23. Câu hỏi tự kiểm tra

1. Vì sao tỷ lệ crash thấp chưa chứng minh app mở nhanh hoặc đồng bộ thành công?
2. Cold/warm/hot startup khác nhau ở việc OS phải làm gì?
3. Android TTID và TTFD có thể phản ánh hai endpoint nào?
4. Vì sao skeleton splash nhanh chưa đồng nghĩa màn hình dùng được?
5. Khi nào một cached offline notes list được coi usable dù server chưa phản hồi?
6. Android `reportFullyDrawn()` gọi quá sớm sẽ tạo sai lệch metric thế nào?
7. Vì sao launch sau nâng cấp database cần cohort riêng?
8. MetricKit trên iOS có bảo đảm gửi metrics tới server ngay sau mỗi app launch không?
9. SwiftUI `onAppear` có tự là app cold-launch completion không?
10. Dùng wall-clock của client và server để trừ latency network có rủi ro gì?
11. Vì sao tính elapsed time trong một process nên dùng monotonic clock?
12. Một screen span bắt đầu khi tap nhưng app bị kill trước completion phải ghi nhận ra sao?
13. Sự khác nhau giữa first frame, first meaningful content và tap-to-usable?
14. Tại sao p95 của completed screens chưa nói đủ nếu completion rate thấp?
15. Một màn 60Hz có refresh interval khoảng bao nhiêu mili-giây?
16. Một màn 120Hz có refresh interval khoảng bao nhiêu mili-giây?
17. Vì sao 24 janky frames/500 frames = 4,8% không phải 4,8% người dùng bị jank?
18. Với nearest rank và 20 samples, p50 lấy giá trị thứ mấy?
19. Với nearest rank và 20 samples, p95 và p99 lấy giá trị thứ mấy?
20. Tính V0 p95 START-125 và V1 p95 START-125.
21. Android cold startup p95 tăng từ 1.900 lên 3.500ms là tăng bao nhiêu ms và % tương đối?
22. Android cold startup p50 tăng 1.250→1.500ms tương đối bao nhiêu %?
23. Vì sao n=20 không đủ chứng minh population p99 chính xác?
24. Vì sao không thể lấy trung bình p95 của hai khu vực để có p95 toàn quốc?
25. Android NotesTapToUsable p95 850→1.450ms tăng bao nhiêu ms và %?
26. Ngưỡng nội bộ 1.200ms, p95 V1=1.450ms vượt bao nhiêu?
27. Vì sao metric p95 từ dashboard không thể tính lại chỉ bằng n=5.000 và n=6.000?
28. HTTP 202 có tự xác nhận ghi chú đã commit không?
29. Khi một POST timeout, có thể kết luận server chắc chắn chưa tạo note không?
30. HTTP 409 conflict cần xử lý khác 5xx như thế nào?
31. HTTP 401 và 403 có nên retry liên tục khi chưa giải quyết quyền/xác thực?
32. Điều kiện nào khiến 304 Not Modified là kết quả thành công của GET theo cache contract?
33. Phân biệt first-attempt success, attempt-level success và logical operation success.
34. Trong W1, 800/1.000 first attempts thành công tương đương bao nhiêu %?
35. Trong W1, 900/1.160 successful attempts tương đương bao nhiêu %?
36. Trong W1, 900/1.000 operations có ACK tương đương bao nhiêu %?
37. So operation success W0 98% với W1 90% giảm bao nhiêu điểm phần trăm và % tương đối?
38. Nếu 1.200 operations được tạo nhưng 900 có ACK, tỷ lệ timely end-to-end là bao nhiêu?
39. Vì sao 200 operations chưa từng được attempted không nên bị loại khỏi created-to-ACK completion rate?
40. Có 500 requests trả 202 nhưng mới 320 server commits: final completion trong hạn là bao nhiêu?
41. Nếu 700/1.000 route attempts hoàn tất, completion rate bao nhiêu và tại sao p95 completed chưa đủ?
42. Simpson's paradox ở SIMP-125 chứng minh điều gì về network mix và overall success?
43. Những trường nào cần lưu để gắn event với version/build, window, source, sampling và device class?
44. Tại sao metric tag không nên chứa raw note text, account ID hoặc location chính xác?
45. Backend có thể dùng client-reported versionCode để cấp quyền truy cập note không? Vì sao?
46. Khi source telemetry đột ngột không gửi events, release gate nên phản ứng ra sao?
47. Nhánh W1 có p95 Notes 1.450ms và logical sync 90%: tại sao nên HOLD thay vì mở rộng tự động?
48. Nếu có verified data leak A→B dù n=50 và performance xanh, hành động nào ưu tiên?
49. Với Flutter, React Native, Kotlin Multiplatform, chỉ có chung code nghĩa là startup metrics hai OS giống nhau không?
50. Cần những điều kiện/bằng chứng nào để nói một bản mobile đã được giám sát đủ tin cậy về startup, screen latency và API success?

## 24. Kết luận: theo dõi đúng người dùng, đúng thời điểm và đúng kết quả

Ba câu hỏi **“mở app có nhanh không?”, “chuyển màn hình có mượt và dùng được không?”, “giao tiếp API có thực sự hoàn thành nghiệp vụ không?”** liên quan nhưng **không đồng nhất**:

```text
STORE RELEASE + EXACT BUILD ID
   |
   v
EXPOSURE BY PLATFORM / VERSION / DEVICE / NETWORK / JOURNEY
   |
   +--> STARTUP
   |      cold/warm/hot, Android TTID/TTFD, iOS launch/MetricKit
   |      app first usable content, success/fail/cancel counts
   |
   +--> SCREEN EXPERIENCE
   |      tap -> first frame -> meaningful content -> usable
   |      p50/p95/p99, jank/hang, source/sample/route
   |
   +--> API + OFFLINE WORKFLOW
          attempts/retries/statuses -> logical operation
          -> server receipt -> client ACK state -> user-visible sync
   |
   v
TRUSTED DATA PIPELINE
   schema + monotonic duration + UTC window + dedup
   sampling/consent + freshness + coverage + privacy
   |
   v
RELEASE DECISION
   READY_FOR_REVIEW / HOLD / BLOCKED / HALT_OR_CONTAIN
   |
   v
FIX + REAL DEVICE VERIFICATION + NEW BUILD METRICS
```

Trong fixture Android V1 có bộ cold-start **p50 tăng 20%** nhưng **p95 tăng khoảng 84,21%** trên 20 mẫu dùng để luyện tính percentile; chưa đủ coi là production regression đã được đo chắc chắn. Dashboard giả định cho route Notes báo **p95 tăng từ 850 lên 1.450ms** (vượt guardrail thử nghiệm 1.200ms **250ms**). Trong cùng ví dụ độc lập API-SYNC-125, logical operations có ACK giảm từ **980/1.000=98%** xuống **900/1.000=90%**, trong khi attempt-level success V1 chỉ **900/1.160≈77,59%** do retries. Với nhánh OFFLINE-125 độc lập, **900/1.200=75%** operations được tạo có ACK trong cửa sổ; 200 vẫn pending chưa thử vì offline/OS constraints.

Không được trộn các tỷ lệ này vào một “health score” không định nghĩa; p95, successful attempts, logical ACK và offline workflow completion có **mẫu số, outcome và cửa sổ khác nhau**. iOS cần MetricKit/Instruments/URLSession/SwiftUI instrumentation theo platform; Android cần Android vitals/TTID/TTFD/Compose hoặc View/Macrobenchmark/WorkManager theo API và build. Khi một phần dữ liệu chưa về hoặc sample thiếu, **không suy “0 lỗi”**; khi có verified data loss hoặc cross-account exposure, **bảo vệ người dùng trước cả khi metric đạt n tối thiểu**.

Các mã `REL-MON-125`, `NOTE-125`, `OP-125`, versions/builds, 12 nhánh thực hành, ngưỡng nội bộ và **80 ca MON-01…MON-80** là **dữ liệu synthetic**, không xác nhận đã có release, dashboard, test, alert hay hành động store nào được thực thi. Mã Kotlin/Swift được trình bày để hiểu cách đo và kiểm logic, chưa build/chạy.

**Nguyên tắc cuối:** chỉ kết luận chất lượng sau phát hành khi có thể truy từ **người dùng/thao tác hợp lệ → đúng phiên bản/thiết bị/cửa sổ → nguồn metrics với mẫu số rõ → kết quả nghiệp vụ đã xác minh → quyết định có trách nhiệm**, và vẫn có phương án phục hồi dữ liệu, giảm tác hại cho người đã cập nhật nếu phát hiện regression. Một biểu đồ p95 thấp hoặc HTTP 2xx nhiều không thể thay thế sự thật rằng người dùng **đã mở được ứng dụng, đã thao tác được, và dữ liệu của họ đã được lưu đúng cách**.











