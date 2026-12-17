# Phân tích lỗi theo thiết bị, hệ điều hành, cấu hình và phân khúc

> **Chương:** Giám sát sau phát hành  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; vận dụng SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng khi phù hợp.  
> **Mục tiêu:** Biết biến báo cáo crash, ANR/hang, lỗi đồng bộ và hành vi nghiệp vụ thành phân tích **có mẫu số và phân khúc rõ ràng**, tìm đúng nhóm thiết bị/hệ điều hành/build/cấu hình đang chịu tác động, phân biệt tương quan với nguyên nhân, và chọn hành động có trách nhiệm sau phát hành.  
> **Phạm vi:** Android, iOS/iPadOS, ứng dụng native hoặc đa nền tảng có lớp native; Play Console/Android vitals, Android Studio, Apple/Xcode Organizer và MetricKit, crash monitoring SDK/backend observability. Tên trường, các ngưỡng benchmark và độ khả dụng của dashboard thay đổi theo phiên bản/cấu hình; các SQL/Kotlin/Swift trong bài là **mẫu thiết kế cần điều chỉnh và kiểm trên công cụ thật**, không phải lệnh đã chạy. Mọi số liệu bài tập là **dữ liệu tổng hợp giả**, không đại diện sản phẩm, người dùng hay tài khoản thật.

**Tình huống mở đầu.** Ứng dụng FieldNotes phát hành bản `2.7.0`. Trong báo cáo tổng, tỷ lệ phiên không crash tăng từ 99,4% lên 99,7%, nên nhóm định mở rộng rollout. Nhưng một tập nhỏ máy Android có RAM thấp liên tục bị đóng khi người dùng đính ảnh lớn; iPhone chạy iOS phiên bản cũ lại mắc luồng lưu nháp offline do schema migration; người dùng của một workspace B2B nhận kết quả đồng bộ giả thành công sau timeout. **Một con số tổng đẹp có thể che các lỗi nặng ở đúng nhóm cần được bảo vệ.**

Để ra quyết định, cần trả lời theo chuỗi: *“Lỗi nào, xảy ra ở **những bản cài nào**, trên thiết bị/OS/config gì, bao nhiêu **người hoặc phiên trong cùng phân khúc** bị ảnh hưởng, thu thập số liệu có đầy đủ không, thay đổi nào gây lỗi, có tái hiện được không, và hành động an toàn là gì?”* Không dừng ở bảng “top crashes” hay danh sách model có nhiều lỗi, vì model phổ biến thường tạo nhiều sự kiện hơn dù **tỷ lệ** có thể thấp.

## 1. Tư duy điều tra sau phát hành: từ sự kiện tới quyết định

### 1.1. Bốn câu hỏi thay vì một biểu đồ

1. **Tính đúng:** Có crash/ANR/hang, lỗi HTTP, dữ liệu mất, mất quyền hay chỉ analytics gửi chậm?
2. **Phạm vi:** Xảy ra trên release/build/track nào, OS/thiết bị nào, remote flag và backend version nào?
3. **Tác động:** Bao nhiêu người dùng duy nhất, phiên, request hoặc thao tác gặp lỗi, **trong tổng mẫu tương ứng**?
4. **Khắc phục:** Dừng mở rộng rollout, tắt feature rủi ro, thay backend, phát hotfix hay cần thêm bằng chứng?

Nếu hệ thống chỉ trả lời “có 500 exceptions” mà không có tổng số người hoặc số lần thao tác, chưa đủ để nói nhóm nào có rủi ro cao.

### 1.2. “Crash” không bao trùm mọi lỗi nghiêm trọng

| Loại | Dấu hiệu | Đơn vị đo hữu ích |
| --- | --- | --- |
| Crash kết thúc process | App đóng bất thường hoặc báo crash | Crash-affected users/sessions, fatal events |
| Android ANR | Luồng ứng dụng không đáp ứng theo cơ chế OS | User-perceived ANR rate, affected users |
| iOS hang | Giao diện bị chặn, phản hồi chậm | Hang duration, affected devices/users nếu đo được |
| OOM/memory pressure | OS kill hoặc allocation failure | OS memory signals, crash/termination class |
| HTTP/API failure | Server/timeouts/authorization | Failed operations / attempted operations |
| Logic/data failure | Outbox mất, trùng bản ghi, false ACK | Distinct affected operations/reports/accounts |
| Performance degradation | Startup, frame rendering, battery/drain | Latency p50/p95/p99, device cohorts |
| Silent failure | Không crash, nhưng tác vụ không hoàn thành | Business invariant counters, reconciled records |

Không trộn tất cả các loại vào một “crash rate”. iOS termination do system resource không mặc định cùng định nghĩa fatal exception; Android ANR không phải chỉ là một Java exception được bắt.

### 1.3. Signal, symptom, root cause khác nhau

~~~text
Signal: "Crash events increased on device class LOW_RAM."
Symptom: "App closes after attaching a high-resolution photo."
Hypothesis: "Bitmap decompression exceeds memory headroom."
Evidence: heap/OS termination + reproduction with same build/data.
Root cause: confirmed unbounded full-resolution decode in A1.
Action: cap sampling/dimensions + cleanup + regression tests.
~~~

Tỷ lệ cao trên một model **không tự chứng minh lỗi do model**. Có thể chính nhóm đó dùng phiên bản OS cũ, ABI khác, file lớn hoặc remote flag bật sớm hơn.

### 1.4. Phân khúc là tập có ranh giới

**Phân khúc (segment/cohort)** là tập các phiên/người/thao tác được xác định từ trường kiểm được: ví dụ `platform=android AND appBuild=207001 AND ramTier=low AND feature=photo_attach`. Định nghĩa phải rõ **thời gian quan sát, tiêu chí đủ điều kiện, đơn vị đếm và nguồn dữ liệu**. “Người dùng máy yếu” không phải định nghĩa đủ kiểm toán nếu không có phân loại RAM/dòng máy nhất quán.

### 1.5. Thiết bị phổ biến không nhất thiết dễ lỗi hơn

Ví dụ:

~~~text
Model A: 900 fatal events / 200,000 sessions.
Model B: 250 fatal events / 3,000 sessions.
~~~

Model A có **nhiều event** hơn nhưng chưa thể so risk nếu event count có thể nhiều lần trên một session/user. Nếu mỗi fatal event thuộc một session khác nhau (giả định riêng), affected-session rates sẽ là `900/200000=0,45%` so với `250/3000≈8,33%` — Model B có tỷ lệ cao hơn. Khi không biết dedup, phải dùng actual **distinct affected sessions**.

### 1.6. Sau phát hành là quan sát liên tục

~~~mermaid
flowchart TD
    B["Build/release + metadata baseline"] --> C["Collect quality and business signals"]
    C --> D["Normalize + assign valid denominators"]
    D --> E["Segment by app/OS/device/config/cohort"]
    E --> F["Identify regression and affected users"]
    F --> G["Reproduce + root-cause investigation"]
    G --> H{"Impact and confidence?"}
    H --> I["Contain, halt, flag off, hotfix or monitor"]
    I --> J["Verify fix and close incident"]
    J --> C
~~~

**Monitoring** không phải chỉ bật SDK rồi chờ email; vòng lặp cần owner, dữ liệu đáng tin, kỹ năng phân tích và phương án hành động có hiệu lực.

### 1.7. Quyết định phải cân bằng mẫu nhỏ và severity

Một nhóm có 2/8 users bị mất nháp là sự cố nghiêm trọng dù mẫu nhỏ và khoảng tin cậy rộng; không đợi đạt ngưỡng crash toàn app. Ngược lại 1 crash trên 2 phiên từ thiết bị debug có thể là outlier, cần tái hiện/truy xuất context trước khi kết luận đã có regression diện rộng. Mức độ **mất dữ liệu, tiền và quyền riêng tư** quyết định ưu tiên, không chỉ p-value.

### 1.8. Khác nhau giữa quan sát và thao tác trên production

Bảng giám sát chỉ đọc tín hiệu; thay đổi flag, tạm dừng rollout, disable API, revoke credential hay phát hotfix là **hành động có hậu quả**. Mỗi hành động phải có authorization/owner, scope, checklist bảo vệ dữ liệu và evidence sau triển khai. Một agent tự động không được tắt feature đang chứa dữ liệu chưa sync chỉ vì một biểu đồ vượt ngưỡng.

## 2. Thiết kế dữ liệu giám sát: event, identity, release và mẫu số

### 2.1. Chọn một sự kiện chất lượng có cấu trúc

~~~json
{
  "schemaVersion": 1,
  "eventType": "sync_failure",
  "platform": "android",
  "appVersion": "2.7.0",
  "buildId": "207001",
  "distributionChannel": "play-production",
  "osMajor": "15",
  "apiLevel": 35,
  "deviceClass": "low-memory",
  "networkClass": "cellular",
  "feature": "report-sync",
  "failureKind": "response_unknown",
  "operationId": "opaque-test-op-reference",
  "eventTimeUtc": "2030-01-02T10:00:00Z",
  "cohortConfigVersion": "cfg-42"
}
~~~

**Mẫu giả** — không đưa `operationId` thực, report content hay account secret vào analytics. `osMajor=15` trong bản Android ví dụ là một **nhãn giả định**; trên iOS dùng iOS major/minor riêng, không giả API-level Android có trên Apple. Không gửi các trường có cardinality rất cao tới mọi dashboard metric labels.

### 2.2. Sự kiện phải có schema và ngữ nghĩa

`sync_failure` phải phân biệt: *request chưa gửi*, *network timeout không biết server đã commit chưa*, *401 session hết hạn*, *403 ACL denied*, *409 conflict* và *server validation failure*. Một 403 hợp lệ vì người dùng B thử xem report A **không phải** lỗi backend availability; nó là security control đúng, nhưng có thể được đếm riêng trong abuse/UX monitoring theo privacy policy.

### 2.3. Event name, grouping key và correlation

~~~text
event_type        : low-cardinality taxonomy (sync_failure, crash, ...)
issue_fingerprint : normalized stack / code path for grouping
operation_ref     : scoped opaque event correlation, not report content
release_id        : immutable app/build artifact identity
config_snapshot   : feature flags and backend contract version at event
event_id          : dedup transport retries
timestamp         : occurrence and ingestion times separated
~~~

Crash SDK có thể tự grouping stack, nhưng business events cần **idempotent ingest**. Replayed analytics không được làm tăng numerator bất thường; một user retry 50 lần vẫn có thể là **một user affected** nhưng 50 attempts, hai thước đo khác nhau.

### 2.4. Phân biệt đơn vị mẫu số

| Metric | Tử số | Mẫu số | Đọc đúng |
| --- | --- | --- | --- |
| Crash-affected user rate | Distinct users có ≥1 fatal crash trong cửa sổ | Distinct observed eligible users cùng cửa sổ | Xác suất thực nghiệm user quan sát bị ảnh hưởng |
| Crash-affected session rate | Distinct sessions có ≥1 crash | Distinct eligible observed sessions | Tỷ lệ phiên có crash |
| Failure-per-attempt rate | Attempts failed | Attempts initiated/completed theo định nghĩa | Lỗi trên thao tác, không phải người |
| Fatal events per 1k sessions | Tổng fatal events | Sessions ×1.000 | Mật độ event, **không** tự là % session affected |
| Sync completion within X | Eligible sync operations confirmed ≤ X | Eligible attempted sync operations | Phải định nghĩa X và excluded reasons |
| API 5xx rate | 5xx responses | All relevant responses/requests | Không trộn client cancel/403 nếu mục tiêu server reliability |

Không chuyển metric từ `sessions` sang `users` mà giữ cùng tỷ lệ. Một user có 100 phiên và một user có 1 phiên tạo weighting khác nhau.

### 2.5. Cửa sổ thời gian thống nhất

Ghi `startUtc`, `endUtc`, `timezone`, và chọn **event time** hay ingestion time khi báo cáo. Nếu iOS MetricKit gửi diagnostics trễ, dashboard theo ingestion time có thể khiến crash của ngày trước xuất hiện sau hotfix. So sánh cohorts theo **cùng cửa sổ sau đủ thời gian nhận dữ liệu** hoặc ghi lag/censoring caveat; không kết luận vừa rollout một giờ đã không có crash nếu SDK chưa upload.

### 2.6. Mẫu số còn phụ thuộc độ phủ telemetry

App crash trước SDK initialization có thể không gửi event, thiết bị offline chưa upload, người dùng từ chối analytics theo policy hoặc hệ thống không có user ID bền. **Observed users** không đồng nghĩa tất cả installed users. Bất kỳ rate nào phải ghi source/coverage/censoring/sampling; không suy dữ liệu thu được là representative nếu nhóm OS cũ bị mất log nhiều hơn.

### 2.7. Correlation release → backend

Lưu `appBuild`, `configVersion`, `backendDeploymentId`, `featureFlagCohort` nếu được phép để phân biệt bug app và server. Không tin client-provided feature flag như dữ liệu authorization. Đối chiếu business event với server receipts/ledgers bằng reference scope phù hợp mà **không** đưa real tenant/report IDs vào crash SDK public dashboard.

### 2.8. Sampling dùng cho debug, không tự dùng cho tỷ lệ

Nếu chỉ thu 10% network debug traces nhưng crash events thu gần đầy đủ, đừng lấy debug event count / toàn bộ users rồi gọi failure rate. Sampling ngẫu nhiên có probability biết được có thể dùng kỹ thuật ước lượng với interval; sampling theo “người báo lỗi” tạo **selection bias**. Báo sampling plan và nguồn metric trước khi công bố con số.

### 2.9. Biến phân khúc phải được gắn đúng thời điểm

Một remote flag có thể bật lúc 10:00 rồi tắt 11:00; nếu join crash lúc 10:15 với **config hiện tại 12:00**, sẽ gán sai. Ghi effective config tại *event-time* hoặc giữ lịch sử assignment được kiểm, có thông tin version/rollout rules. Account plan/tenant tier có thể đổi sau sự kiện; dùng snapshot hoặc temporal join khi phân tích.

### 2.10. Không dùng PII làm tên nhãn metric

Tránh dùng email, tên workspace, report title, precise GPS, device advertising ID, tokens hoặc raw query URL làm Prometheus labels/Crashlytics custom keys. Dùng tier, region coarse, config cohort pseudonymous và phiên bản cố định; giữ raw personal data ở hệ thống phù hợp quyền truy cập/retention khi thực sự cần điều tra.

## 3. Android: Android vitals, crash SDK và chẩn đoán ứng dụng

### 3.1. Các nguồn quan sát có mục đích khác nhau

**Google Play Console / Android vitals** cung cấp thông tin chất lượng app phân phối qua Play và các thước đo **user-perceived** theo quy tắc/eligibility của Google; Android Studio/Logcat/profiler hỗ trợ tái hiện trong môi trường test; **Firebase Crashlytics** hoặc SDK lỗi khác có grouping, stack trace, custom keys và breadcrumbs theo cấu hình tích hợp. Backend logs/operations là nguồn kiểm tra trạng thái sync. **Không coi mẫu số hay crash definition của các công cụ giống nhau**.

### 3.2. Android vitals theo user/device/version

Dashboard Play có thể hỗ trợ phân tích crash/ANR, device model/Android version, app version và các chiều khác theo dữ liệu/permissions/policy tại thời điểm xem. Người phân tích cần ghi **metric chính xác từ UI hiện tại**: ví dụ một chart user-perceived crash rate không tương đương `fatal event count / sessions` tự tính trong Crashlytics. Các ngưỡng bad behavior và thời kỳ đo thay đổi; không chép số threshold cũ thành SLA cố định.

### 3.3. ANR không phải exception bình thường

Android ANR liên quan việc ứng dụng không phản hồi đủ điều kiện. Đọc traces/main thread, binder waits, disk/network I/O trên main thread, lock contention, input dispatch, broadcast/service receivers theo bối cảnh. Không chỉ truy dấu chỗ `throw`; một `try/catch` không sửa blocking main thread. So sánh ANR theo Android API, OEM và app build, đặc biệt khi có background restrictions hoặc thiết bị CPU/RAM thấp.

### 3.4. Kotlin: gắn custom key có cardinality thấp

~~~kotlin
// Minh họa khi dự án đã tích hợp Firebase Crashlytics phù hợp.
// Không phải đoạn chạy độc lập; phải kiểm SDK version và privacy policy.
import android.os.Build
import com.google.firebase.crashlytics.FirebaseCrashlytics

fun markReleaseContext(
    crashlytics: FirebaseCrashlytics,
    releaseChannel: String,
    configBucket: String,
    ramTier: String
) {
    // Chỉ cho phép giá trị đã chuẩn hóa, không nhận arbitrary user input.
    crashlytics.setCustomKey("release_channel", releaseChannel)
    crashlytics.setCustomKey("config_bucket", configBucket)
    crashlytics.setCustomKey("ram_tier", ramTier)
    crashlytics.setCustomKey("android_api", Build.VERSION.SDK_INT)
}

fun recordSyncDiagnostic(
    crashlytics: FirebaseCrashlytics,
    error: Throwable,
    status: String
) {
    crashlytics.setCustomKey("sync_state", status)
    crashlytics.log("sync_operation_failed") // Không gắn report ID/token.
    crashlytics.recordException(error)         // Non-fatal, không phải crash.
}
~~~

Hàm chỉ thể hiện **cách đặt context**, không bảo đảm production-ready: exception có thể chứa URL/token/body trong message/stack; cần **sanitize trước khi ghi**, phân loại lỗi và giới hạn tần suất. `recordException` ghi **non-fatal** chứ không biến exception đã bắt thành fatal crash của OS. `ramTier` và `configBucket` phải do code sở hữu theo policy, không nhận raw string từ user.

### 3.5. Giới hạn crash SDK và version metadata

Crash SDK có thể báo từ thiết bị không cài qua Play, kể cả test/enterprise build, và SDK có cohort/consent/network khác Android vitals. Trước khi so crash rates, ghi release channel, build/version, installation origin nếu có bằng chứng hợp lệ, debug vs release, uploader delay và sampling. Một dashboard không đồng ý với dashboard khác có thể do **different populations**, không chứng minh một công cụ sai.

### 3.6. Java/Kotlin crash, native crash và OOM

App Kotlin/Java có stack managed; native/JNI có tombstones/symbols, ABI khác biệt; OOM có thể hiện như managed exception hoặc system termination tùy tình huống. Nếu có NDK, cần symbol files đúng build/ABI. R8 minification cần mapping file khớp `versionCode`; mapping sai có thể biến nguyên nhân thật thành stack vô nghĩa.

### 3.7. Thiết bị và split APK

Android App Bundle cho phép Play tạo APKs theo device features/ABI/density/language. Nếu lỗi chỉ trên một ABI hoặc resource configuration, ghi `abi`, `supportedAbis`, installed split evidence khi thật sự cần. Không suy APK local từ developer machine giống byte-for-byte với artifact Play phân phối cho một model. Một native library chỉ build cho một ABI có thể tạo failure dù model cùng Android API.

### 3.8. RAM thấp và ảnh lớn

Giả thuyết decode bitmap độ phân giải gốc phải kiểm ảnh fixture, pixel dimensions, memory profile, heap allocations, resize pipeline và OS kill signals; tránh log ảnh/EXIF riêng tư. Phân loại `ramTier` theo quy tắc sản phẩm (ví dụ `low/medium/high/unknown`) và **báo định nghĩa threshold nội bộ**. Không chỉ hardcode danh sách model “rẻ” rồi đánh mọi model cùng bộ nhớ.

### 3.9. OEM/background constraints

Một lỗi sync background có thể tập trung ở thiết bị có chế độ tiết kiệm pin/aggressive process management, khác crash. Thu network constraints, WorkManager state/result, queue age, OS version và foreground/background, không tuyên bố worker sẽ chạy đúng phút. Nếu app retry liên tục vì `Doze`, sửa scheduling/retry strategy và UX pending; đừng xin quyền vô hạn hoặc bỏ battery optimization toàn bộ người dùng không có lý do phù hợp.

### 3.10. Gắn API-level với behavior thay vì coi là nguyên nhân

Nếu targetSdk đổi, một permission/media/background behavior có thể thay; test so **same build across OS** và **same OS across builds** để phân biệt. Android API-level và OEM firmware/patch cùng ảnh hưởng; cần exact OS build fingerprint hoặc coarse build class trong test lab khi privacy policy cho phép. Không đưa raw device serial/Android ID vào public crash keys.

### 3.11. Độ trễ dữ liệu Android vitals

Play quality metrics có pipeline và window riêng; sau khi halt rollout, dữ liệu có thể tiếp tục xuất hiện từ users đã cài hoặc uploads trễ. Báo occurrence time/window, installation exposure và version cohort; không kết luận hotfix thất bại chỉ từ aggregate toàn app chưa tách build mới/cũ.

### 3.12. Bộ câu hỏi khi thấy Android fatal spike

~~~text
App build/versionCode, installed channel and rollout percentage?
Crash vs ANR vs native termination?
Event time or SDK upload time?
Affected users/sessions and eligible denominator in same window?
Android API/OS patch/OEM/ABI/RAM/GPU/storage status?
New permission/targetSdk/feature flag or dependency?
Same issue fingerprint or multiple unrelated issues?
R8 mapping/NDK symbols for exact build?
Only fresh install or also in-place update with old local data?
Can reproduce using synthetic device/OS and network conditions?
~~~

## 4. iOS/iPadOS: crashes, hangs, MetricKit và lớp quan sát của Apple

### 4.1. Apple crash sources không đồng nhất

**Xcode Organizer** và các công cụ Apple dành cho crash/energy/performance có độ phủ và quy tắc thu thập riêng; **MetricKit** cho ứng dụng đăng ký nhận diagnostics/metrics khi hệ thống cung cấp; crash/telemetry SDK bên thứ ba có cơ chế khác. Cần xác định phiên bản app/build, iOS release, thiết bị, symbolication/dSYM, nguồn dữ liệu và sampling/consent trước khi so với Android. Không giả MetricKit gửi crash ngay lập tức như client network log.

### 4.2. Symbolication và dSYM theo build

Swift/Objective-C backtrace phải được symbolicate với dSYM/build UUID tương ứng, đặc biệt khi dùng frameworks/native libraries. Nếu dSYM không khớp binary `2.7.0 (127)`, issue grouping/stack line có thể sai. Không đăng dSYM/source/memory dump công khai; lưu bảo vệ theo policy. Crash “ở Swift concurrency” chỉ là vị trí stack, không tự chứng minh actor/data race.

### 4.3. MetricKit là nguồn theo chu kỳ do hệ thống quyết định

MetricKit aggregates/diagnostics có thể được hệ thống chuyển tới app qua subscriber callback theo khả năng OS, không bảo đảm callback cho từng event ngay lập tức hoặc đủ trên mọi thiết bị. Dùng để tìm crash diagnostics/hang/OOM/launch/energy patterns theo dữ liệu được hỗ trợ; lưu ý OS version availability và private-data handling. **Không dùng MetricKit làm bộ đếm realtime duy nhất cho P0 data loss.**

### 4.4. Swift: cấu trúc subscriber khái niệm

~~~swift
import MetricKit
import Foundation

// Ví dụ mô tả API: cần kiểm deployment target và Swift concurrency.
final class DeviceMetricsObserver: NSObject, MXMetricManagerSubscriber {
    func beginObserving() {
        MXMetricManager.shared.add(self)
    }

    func stopObserving() {
        MXMetricManager.shared.remove(self)
    }

    func didReceive(_ payloads: [MXMetricPayload]) {
        // Aggregate metrics: validate allowed fields and privacy.
        // Queue for bounded, consent-aware upload when appropriate.
    }

    func didReceive(_ payloads: [MXDiagnosticPayload]) {
        // Diagnostics arrive according to system scheduling.
        // Associate supported version/build and scrub identifiers.
    }
}
~~~

Code không tự đăng ký lifecycle hoặc upload diagnostics; phải giữ observer tồn tại đủ lâu, kiểm API availability và error handling. Đặc biệt **không serialize toàn bộ raw payload sang server** nếu chưa xác minh privacy/storage/retention, và không gọi callback arrival là thời gian crash xảy ra.

### 4.5. Memory pressure và jetsam

iOS có thể chấm dứt process vì memory pressure; cơ chế và dữ liệu chẩn đoán khác với một `fatalError()` managed crash. Khi ảnh hưởng tập trung trên iPhone RAM thấp, xem memory footprints, ảnh/attachment decoding, autorelease pools, cache policy, multitasking state và OS version. Không suy mọi process kill là jetsam/OOM khi thiếu evidence.

### 4.6. iOS hangs và main actor

UI bị treo có thể do blocking MainActor/main thread, synchronous disk/database I/O, deadlock, semaphore wait hay code xử lý ảnh CPU-heavy. Phân biệt crash event với hang/jank. Dùng Instruments/Xcode diagnostic tools và repro synthetic, không ghi raw photos hoặc account data. Thay vì chỉ tăng timeout, sửa ownership/concurrency/cancellation.

### 4.7. BGTaskScheduler, push và app lifecycle

Một lỗi “không đồng bộ khi ở nền” có thể do iOS trì hoãn tác vụ theo budget, Low Power Mode, network, app force-quit, token auth hoặc Work scheduling; không mặc định là crash. Thu `appState`, pending outbox age, actual scheduler callback, network class và backend receipt. Test trên thiết bị thật, process death, offline/online; không hứa background task chạy trong số phút cố định.

### 4.8. iPhone/iPad và cấu hình màn hình

Với iPadOS, multitasking/split view, Stage Manager hoặc size classes có thể gây lỗi layout/lifecycle không tái hiện trên iPhone; Dynamic Type, VoiceOver, orientation và locale cũng là dimensions. Nếu issue chỉ iPad, kiểm UI family/size class riêng thay vì nói “iOS 18 lỗi”. Một iPad chạy cùng OS version với iPhone không có nghĩa app đi cùng code path.

### 4.9. Phiên bản iOS major/minor/build

OS major giúp dashboard tổng quát, nhưng một lỗi có thể xuất hiện ở minor update; lưu `osMajor` và `osMinor` khi cho phép, thận trọng với cardinality/identifiability. Beta OS/dev builds nên tách khỏi production segment. Sử dụng version string chuẩn hóa, không so chuỗi lexicographic (`"17.10"` vs `"17.9"`) để quyết định OS mới hơn.

### 4.10. App Store/TestFlight channel

TestFlight testers có behavior/engagement khác production, build availability/expiry và review flow riêng. Khi phân tích lỗi iOS, biết build thuộc TestFlight internal/external hay App Store production; không so raw crashes từ 30 testers và hàng nghìn users như cùng population. App Store phased release nếu dùng có installed-base lag; dừng phát hành không tự gỡ bản đã cài.

### 4.11. Khi so Android với iOS

Tránh kết luận “Android có 1,2% crash còn iOS 0,2%, nên Android xấu hơn 6 lần” nếu một bên dùng affected sessions, bên kia dùng user/device daily rate. Muốn so phải định nghĩa **metric chung và population hợp lệ** hoặc công bố riêng các số native platform; có thể so **business outcomes** như `confirmed sync / eligible attempts` nếu backend định nghĩa nhất quán và privacy cho phép.

### 4.12. Bộ câu hỏi khi iOS report lỗi tăng

~~~text
App Store or TestFlight? Exact version/build and install baseline?
iOS/iPadOS major/minor, iPhone/iPad family, low-memory class?
Fatal exception, hang, jetsam, launch termination or logical failure?
Xcode/MetricKit/SDK source and collection delay?
dSYM UUID and symbolication correct?
Only on upgrade with local database or fresh install too?
Permission/PhotosPicker/BGTask/account state at event time?
Feature flag/server deploy/SDK version change?
Reproduction with synthetic fixture and authorized test device?
Number of affected users and exposure denominator?
~~~

## 5. Phân khúc thiết bị và hệ điều hành: taxonomy có thể so sánh

### 5.1. Thiết kế dimension hierarchy

~~~text
platform
  -> appRelease + build + channel
      -> OS major/minor/API class
          -> device family/model/OEM
              -> RAM tier / ABI / GPU class / storage headroom
                  -> network / power / permission state
                      -> feature and account/rollout cohort
~~~

Thứ tự trên là cách **drill down phân tích**, không phải yêu cầu lưu một nhãn metric với mọi tổ hợp (cardinality sẽ nổ). Chỉ lưu dimension cần thiết, chuẩn hóa thành buckets, sử dụng event records có kiểm soát cho các tổ hợp sâu.

### 5.2. Phân khúc Android thiết bị

Android có model/manufacturer, API level, OS build, ABI, RAM class, GPU/SoC, Play services presence và custom OEM power policy. Hai máy cùng brand có hardware rất khác; một model có nhiều hardware revisions. Ghi `modelClass`/OS/API, sau đó tra actual device models cho cohort bất thường; tránh khai báo “mọi Samsung đều lỗi” từ một thiết bị Samsung cũ.

### 5.3. Phân khúc iOS thiết bị

iOS có device family (iPhone/iPad), generation/hardware identifiers theo nguồn khả dụng, OS major/minor, memory class, app size class và foreground/background state. Một lỗi ảnh lớn trên iPad có thể do split view memory pressure, còn một crash trên iPhone cùng OS có thể do camera permission. Không dùng model name như đại diện đầy đủ GPU/RAM khi hardware internals chưa được xác minh.

### 5.4. Định nghĩa RAM tier nhất quán

Ví dụ chính sách phân loại **giả định nội bộ**:

~~~text
LOW     : measured physical memory < 4 GiB
MEDIUM  : 4 GiB <= memory < 8 GiB
HIGH    : memory >= 8 GiB
UNKNOWN : measurement unavailable / permission/privacy restricted
~~~

Các ngưỡng là ví dụ để hiểu **stable buckets**, không phải tiêu chuẩn cho mọi Android/iOS hoặc API đo device memory chính thức. Android `ActivityManager.isLowRamDevice` là tín hiệu low-RAM theo OS, **không tương đương** cắt vật lý dưới 4 GiB; iOS có các API/entitlements/caveats khác. Chọn chính sách phù hợp và tài liệu hóa nguồn tín hiệu. Nếu hệ thống không thể đo hợp lệ, dùng `UNKNOWN` thay vì đoán.

### 5.5. OS version cần canonical form

~~~text
Android:
  osFamily="android", apiLevel=34, osMajor="14"

iOS:
  osFamily="ios", osMajor=17, osMinor=6, osPatch=1

Invalid comparison:
  "17.10" < "17.9" by lexicographic order

Valid comparison:
  (17, 10, 0) > (17, 9, 0) by numeric tuple
~~~

Không dùng Android API level làm trường của iOS; `targetSdk` thuộc build, `device OS API` thuộc thiết bị. Sau đổi `targetSdk` nhưng thiết bị không đổi, behavior có thể đổi dù `device API` giữ nguyên.

### 5.6. Unknown bucket phải có mặt

Nếu 15% lỗi thiếu `ramTier` do app crash trước init, loại `unknown` có thể làm đẹp nhóm low-RAM giả tạo. Đếm missingness by build/OS và kiểm xem missing có tương quan severity không. **Báo phần trăm records/denominators thiếu dimension** trong dashboard thay vì chỉ plot các nhóm đã đủ data.

### 5.7. Phân khúc network có ý nghĩa nghiệp vụ

Không suy mạng “tốt/xấu” chỉ từ Wi-Fi vs cellular: captive portals, packet loss, roaming, DNS, backend latency và battery saver mới ảnh hưởng sync. Dùng `offline/wifi/cellular/unknown` khi đủ; network quality có thể là buckets dựa đo thực với consent. Không log SSID, IP chính xác, BSSID, GPS hoặc raw request URLs trong public dashboard để phân tích network errors.

### 5.8. State của permission là phân khúc quan trọng

Feature location/photo/notifications có trạng thái `granted/denied/limited/not-requested/revoked/unknown` theo API, nhưng không ép một taxonomy giả rằng mọi OS có cùng exact states. Lỗi permission thường xuất hiện trong **đường bị từ chối hoặc bị thu hồi**, không chỉ grant. Nếu chỉ đo người cấp quyền, bỏ sót nhóm dễ gặp UX failure.

### 5.9. Feature surface và business operation

So `photo_attach` trên các thiết bị là hợp lệ hơn so global crash rate, vì không phải người dùng nào cũng đính ảnh. Khi đo `photo_attach_failure_rate`, mẫu số nên là **attempts bắt đầu đính ảnh đủ điều kiện**, không phải toàn bộ app sessions. Với outbox, measure `sync_operation_completion` cần phân biệt eligible operations đã online/auth với pending offline chờ OS.

### 5.10. Tình trạng storage và process memory

Low storage có thể gây lỗi DB/file write dù OS/model không cũ; memory pressure khiến app bị kill khi đang background. Ghi coarse `storageHeadroomTier`, `memoryPressureSignal`, app foreground/background và bản cài sau restore theo privacy guidance. Không thu danh sách file/photos từ user như “diagnostic” nếu không có nhu cầu và consent rõ.

### 5.11. Đơn vị nhóm nhỏ và quyền riêng tư

Một model rất hiếm trong một workspace nhỏ có thể làm lộ người dùng khi kết hợp region/time/feature. Với dashboard chia sẻ rộng, đặt ngưỡng aggregate, giảm chi tiết, hạn chế truy cập/retention và không public raw participant IDs. Không cố “deanonymize” crash records để truy người bị ảnh hưởng khi không có căn cứ pháp lý/chính sách.

### 5.12. Khi nào dừng drill-down?

Nếu phân khúc có mẫu 3 users, 2 bị lỗi, tỷ lệ 66,7% **có thể báo để điều tra severity** nhưng không thể suy population rate ổn định. Dừng chia nhỏ để tránh noise/identification; ưu tiên tái hiện bằng fixture, quan sát thêm window hoặc gộp nhóm dựa trên rủi ro kỹ thuật đã định nghĩa trước.

## 6. Phiên bản, kênh phân phối, remote config và experiment cohort

### 6.1. Release build là điểm neo không thể thay thế

`marketingVersion` có thể trùng giữa các builds khác nhau; Android `versionCode` và iOS `CFBundleVersion`/build number giúp phân biệt artifact. Lưu app platform/package/Bundle ID và build identifier; nếu có nhiều CI artifacts khác nhau cùng build string, thêm artifact digest/provenance theo policy. Một dashboard chỉ hiển thị “v2.7” có thể trộn 3 hotfix candidates.

### 6.2. Kênh phát hành thay đổi population

| Channel | Thành phần mẫu | Rủi ro so sánh |
| --- | --- | --- |
| Android internal/closed/open test | QA/pilot/voluntary testers | Hành vi và thiết bị không đại diện production |
| Android Play production staged | User production đủ điều kiện nhận bản | Exposure theo thời điểm, thiết bị, region |
| Android enterprise/MDM | Đội thiết bị tổ chức quản lý | Chính sách OS/MDM, signer và network khác |
| iOS TestFlight | Internal/external beta testers | Tập người và builds khác App Store |
| iOS App Store/phased | Users production đủ điều kiện | Delayed install, old versions còn hoạt động |

Đừng so tổng số crashes trên TestFlight với App Store nếu không chuẩn hóa exposure và usage. Một beta có log verbose/có nhiều manual testers chuyên làm stress test sẽ có tỷ lệ lỗi khác.

### 6.3. Rollout percentage không phải tỷ lệ máy đã cài

Một target `10%` staged rollout là **cấu hình phân phối**, không chứng minh đúng 10% installed users đang chạy build mới. Users có thể chưa update, offline, không eligible, chọn auto-update khác nhau. Theo dõi `eligible`, `offered` (nếu đo được), `installed observed` và `active on build`; dùng **actual observed exposure** làm denominator khi báo crash impact.

### 6.4. Flags phân thành assignment, exposure, activation

~~~text
Assignment:
  user/device is bucketed into flag ON by backend config.

Exposure:
  app actually fetched/applied ON config while using feature.

Activation:
  user reached code path that performs the risky operation.
~~~

Một user được assign ON nhưng chưa mở ảnh **không** nên nằm trong denominator của `image_decode_failure_per_attempt`. Ghi effective flag version và khi assignment trở nên active. Đổi flag server khi app offline có độ trễ; snapshot theo thời điểm của event.

### 6.5. Remote config không phải identity/authorization

Client flag `isBeta` hoặc `featureEnabled` không chứng minh user có quyền xem workspace khác. Backend phải kiểm ACL/tenant. Khi tắt feature gây lỗi, tránh để pending uploads/nháp bị mất hoặc orphaned; thiết kế safe-disable semantics: UI có fallback, outbox giữ bền, backend trả trạng thái rõ.

### 6.6. Config version và backend deployment

Một release `A1` được bật trên iOS trước, nhưng server `S41` deploy sau; lỗi spike có thể liên quan `S41` chứ không phải iOS `A1`. Gắn `appBuild`, `backendRelease`, `featureFlagVersion`, `schemaVersion` và timestamps vào timeline. Cần truy xuất config lịch sử **không sửa được** khi phân tích hồi cứu, không join tất cả events với config hiện tại.

### 6.7. Multi-dimensional confounding

Ví dụ flag ON được bật trước cho Android API 35 và iPhone mới, còn flag OFF trên OS cũ. Khi thấy ON có ít crashes hơn, có thể do thiết bị khỏe hơn, không phải flag có lợi. Cần so trong từng OS/device/usage cohort, randomization cân bằng (nếu có thử nghiệm hợp lệ) hoặc phương pháp điều chỉnh phù hợp. Không tự tuyên bố causal effect chỉ từ dashboard filter.

### 6.8. Mỗi hotfix có baseline riêng

~~~text
Baseline A0: previous production, no image decoder change.
Candidate A1: decoder rewrite, 10% staged rollout.
Hotfix A2: bounded decode with same API, targeted validation.
Backend S41: independent deployment, separate timeline.
~~~

Khi đánh giá A2, **không** gộp lỗi còn phát sinh từ A1 đã cài vào mẫu A2; đồng thời theo dõi residual users trên A1 để có support. Bản cũ có thể tiếp tục sinh crash ngay cả khi rollout đã dừng.

### 6.9. Feature-flag kill switch có preconditions

Trước khi tắt `photo_attach`, hỏi user có draft chứa ảnh đang pending không; nếu disable khiến UI không thể xem/xóa ảnh hoặc worker ngầm xóa attachment, mitigation có thể gây data loss. Thiết kế `read-only access`, `queue persist`, `defer upload` và user messaging. Dừng error spike không đủ nếu tạo incident khác.

### 6.10. Thời gian hoạt động của cohort

Nếu A1 phát lúc 14:00 và A0 đã chạy 30 ngày, so `A1 first 2 hours` với `A0 last 30 days` có seasonality/usage bias. So equal post-install windows, cùng vùng/timezone mix, hoặc dùng normalized exposure. Việc backfill trễ cần ghi `as_of` và revision history của dashboard.

### 6.11. Account plan và tenant tiers

Premium vs free/enterprise, tenant có upload quota lớn, workspace chứa nhiều reports hoặc permission model khác có thể làm đường lỗi khác nhau. Dùng **coarse approved tiers** trong dashboard; không nhúng real organization IDs hay usernames vào shared metrics. Một lỗi ảnh hưởng một tenant nhỏ nhưng phá quyền truy cập dữ liệu vẫn là P0/P1 tùy severity, không chờ global rate.

### 6.12. Kiểm lại segment assignment bằng nguồn độc lập

Client telemetry ghi `flag=ON` có thể lỗi do stale cache; backend config delivery logs/experiment assignment và một reproduction test giúp xác minh. Đối với feature có security consequences, **backend truth** phải quyết định quyền; metrics là observation, không nguồn authority cho ACL.

## 7. Tính tỷ lệ lỗi đúng mẫu số, đơn vị và thời gian

### 7.1. Event count so với affected population

Một người bị crash năm lần tạo **5 crash events** nhưng chỉ **1 crash-affected user**; nếu người đó mở ba phiên, có thể tạo 1–3 crash-affected sessions tùy phân bổ. Không chia events cho users rồi gọi tỷ lệ người dùng bị crash; giá trị events/users có thể trên 100% và là **frequency**, không phải probability.

### 7.2. Công thức cơ bản

\[
\text{Affected-user rate}=\frac{\#\text{distinct eligible users with failure}}{\#\text{distinct eligible observed users}}\times100\%.
\]

\[
\text{Affected-session rate}=\frac{\#\text{distinct sessions with failure}}{\#\text{eligible observed sessions}}\times100\%.
\]

\[
\text{Failure-per-attempt rate}=\frac{\#\text{failed attempts}}{\#\text{eligible attempts}}\times100\%.
\]

**Eligible** phải được định nghĩa từ workflow. Nếu upload chỉ chạy khi online/đã auth, pending offline không nên tự được tính là network failure; nếu đánh giá “người dùng muốn đồng bộ trong 24 giờ”, lại cần một metric thời gian chờ riêng.

### 7.3. Ví dụ hai nhóm thiết bị

Giả định trong cùng 24 giờ, telemetry đủ và mỗi user nằm đúng một nhóm:

| Segment | Observed users | Users có ít nhất một fatal crash | Affected-user rate |
| --- | ---: | ---: | ---: |
| Android RAM-low | 1.200 | 96 | **8,00%** |
| Android RAM-normal | 8.800 | 88 | **1,00%** |
| Tổng | 10.000 | 184 | **1,84%** |

Vì cả hai nhóm có cùng định nghĩa user/window, tổng `184/10000=1,84%` hợp lệ. Đây là **dữ liệu giả**, và `RAM-low` cần được định nghĩa nhất quán. Một tổng 1,84% có thể che 8% ở nhóm ít người hơn.

### 7.4. Relative risk và absolute gap

Với ví dụ trên, `RR = 8% / 1% = 8`. Tỷ lệ affected-user ở nhóm RAM-low **cao gấp 8 lần** nhóm normal; **absolute difference = 8% - 1% = 7 điểm phần trăm**. Đó là **mối liên hệ quan sát**, chưa chứng minh RAM thấp là nguyên nhân; có thể ảnh hưởng bởi OS, build, loại thao tác hoặc video/photo usage.

### 7.5. Sessions không bằng users

~~~text
Observed users: 100
Observed sessions: 1,000
Fatal crash events: 30
Distinct crash-affected users: 10
Distinct crash-affected sessions: 20
~~~

Các metric là `10/100=10%` users affected, `20/1000=2%` sessions affected và `30/1000×1000=30` fatal events/1.000 sessions. **Không** ghi “crash rate = 30%”. Một session có thể có nhiều events do SDK/restart semantics; phải xác định.

### 7.6. Cận trên/cận dưới khi dữ liệu thiếu

Giả sử có 100 eligible observed sessions, 10 xác nhận failure, 20 chưa biết outcome do telemetry bị drop và 70 confirmed success. Failure fraction **tối thiểu** 10% và **tối đa** 30% nếu 20 unknown đều fail. Không tự ghi tỷ lệ 10% là đầy đủ; có thể báo `confirmed failures / known outcomes = 10/80=12,5%` **kèm unknown 20%**, tùy mục đích. Không thay unknown bằng success để làm dashboard đẹp.

### 7.7. Đếm unique bằng khóa ổn định nhưng riêng tư

Để đếm distinct users/sessions, cần ID có lifecycle và scope: anonymous installation/session pseudonym hoặc server-derived opaque metric ID có quyền phù hợp. Không gắn trực tiếp email/phone/tenant ID vào event SDK. Khi logout/account switch, phải ngăn dữ liệu account A gắn sang B; identity reset có thể khiến một user bị đếm thành hai, cần ghi giới hạn thống kê.

### 7.8. Exact vs approximate distinct counts

Warehouse có `COUNT(DISTINCT user_ref)` chính xác theo nguồn ingest; một số monitoring systems dùng approximate sketch (HyperLogLog) với sai số. Khi số user ít hoặc quyết định compliance/incident, ưu tiên exact từ nguồn có quyền hoặc báo approximation error; không so chênh 1–2 users giữa hai approximate charts như bug chắc chắn.

### 7.9. Confidence interval và cỡ mẫu

Tỷ lệ `1/2=50%` không có cùng độ ổn định với `5000/10000=50%`; cần báo denominator, biến động theo ngày và confidence interval hợp lệ khi so cohorts. Nhưng một P0 privacy leak dù mẫu 1 người **không chờ đủ n lớn**: inference và incident containment là hai việc khác nhau.

### 7.10. Quy tắc báo số

~~~text
Metric name + exact numerator/denominator
Time window (UTC event occurrence)
Source (Android vitals / SDK / backend)
Population (build/channel/eligible criteria)
Segment filters and UNKNOWN dimension share
Sampling, ingestion lag, missingness
Confidence/severity; issue fingerprint
Decision and owner
~~~

Nếu thiếu bất kỳ một trong `unit, window, population, source`, không nên diễn giải khác biệt tỷ lệ như kết luận chắc chắn về chất lượng phiên bản.

## 8. Simpson's paradox, selection bias và cách chuẩn hóa cơ cấu thiết bị

### 8.1. Vì sao tỷ lệ tổng có thể đảo ngược kết luận?

Nếu app A có phần lớn người dùng trên thiết bị ít rủi ro, app B được thử chủ yếu trên thiết bị rủi ro cao, tỷ lệ tổng có thể khiến B trông tệ hơn **dù B tốt hơn trong từng phân khúc**. Hiện tượng này thường được gọi là **Simpson's paradox** trong ví dụ hai lớp không có yếu tố khác.

### 8.2. Bảng ví dụ giả độc lập

Giả định hai bản `A0` và `A1` có hai nhóm rủi ro, metrics là **distinct affected users / eligible users** với definition và observation window tương đương:

| Build | Device risk tier | Observed users | Affected users | Affected-user rate |
| --- | --- | ---: | ---: | ---: |
| A0 | LOW-RISK | 9.000 | 90 | **1,00%** |
| A0 | HIGH-RISK | 1.000 | 100 | **10,00%** |
| A1 | LOW-RISK | 1.000 | 8 | **0,80%** |
| A1 | HIGH-RISK | 9.000 | 810 | **9,00%** |

`A1` tốt hơn A0 trong **cả LOW-RISK và HIGH-RISK** theo tỷ lệ quan sát, nhưng hai build có cơ cấu 90/10 và 10/90 ngược nhau.

### 8.3. Tính tỷ lệ tổng

~~~text
A0: (90 + 100) / (9,000 + 1,000) = 190/10,000 = 1.90%.
A1: (8 + 810) / (1,000 + 9,000) = 818/10,000 = 8.18%.
~~~

Nếu chỉ xem aggregate, A1 **tệ hơn 6,28 điểm phần trăm**; nếu xem từng stratum, A1 lại giảm 0,20 pp trên LOW-RISK và 1,00 pp trên HIGH-RISK. Cả hai mô tả đều đúng theo mẫu, nhưng phản ánh **cơ cấu** khác nhau. **Chưa chứng minh A1 thực sự gây giảm crash**: có thể còn confounders khác.

### 8.4. Chuẩn hóa trực tiếp theo một cơ cấu mục tiêu

Để so trong cùng distribution giả `50%` LOW-RISK / `50%` HIGH-RISK:

~~~text
Standardized A0 = 0.5*1.00% + 0.5*10.00% = 5.50%.
Standardized A1 = 0.5*0.80% + 0.5*9.00%  = 4.90%.
Difference = -0.60 percentage points under this chosen weighting.
~~~

Đây là **standardization minh họa**; weights 50/50 không tự đại diện production. Nên chọn reference distribution có ý nghĩa (population mục tiêu, baseline cohort) và công khai weights, confidence/coverage. Không tùy chọn weights sau khi xem kết quả để làm một release trông thắng.

### 8.5. Selection bias theo người opt-in

TestFlight/closed testers thường nhiều kỹ sư dùng OS mới hoặc cố gắng gây lỗi, khác production. Nếu so beta vs production, ảnh hưởng từ **user behavior, setup, session count, hardware và willingness to report**. Tốt hơn dùng controlled comparison cùng population/feature, đồng thời kết hợp regression test trên thiết bị ở ranh giới rủi ro.

### 8.6. Survivorship bias

Nếu app crash ngay khi start, phiên có thể không ghi `session_started`; dashboard dựa trên sessions do analytics gửi sẽ loại bớt thất bại khỏi mẫu. Tương tự, người gặp lỗi login không đến được funnel thao tác sync, nên `sync success among signed-in users` đẹp bất thường. Bổ sung nguồn độc lập (OS/store, backend/release exposure), kiểm signal loss và trình bày missingness.

### 8.7. Confounding do thời gian

OS mới rollout ở một số quốc gia trước, backend deploy đồng thời, ngày lễ làm usage ít hơn. So trước/sau phải điều chỉnh calendar effects và rollout exposure, ít nhất phân tầng theo OS/device/version/region và same time-of-day khi có cơ sở. Một spike vào 12:00 sau deploy không đủ chứng minh deploy là nguyên nhân nếu traffic có peak hằng ngày.

### 8.8. Multiple comparisons và false alarms

Nếu phân tích 200 model × 20 phiên bản × 5 flags × 10 metric, hàng chục khác biệt ngẫu nhiên có thể xuất hiện. Xác định **primary metrics và cohorts** trước, dùng minimum sample counts, multiple-testing-aware evidence khi thử giả thuyết thống kê; sau khi thấy spike mới, cần reproducibility/independent validation. Nhưng privacy/data-loss P0 vẫn phải điều tra ngay bất kể alpha.

### 8.9. Không điều chỉnh qua biến là hậu quả

Ví dụ build mới làm giảm số lần người dùng mở feature (do UX khó dùng), nếu so only sessions đã hoàn thành feature, có thể che lỗi trước activation. Phân biệt metric funnel `feature_reached`, `attempt_started`, `attempt_completed`; đôi khi conditioning on a post-treatment variable gây selection bias. Báo cả **drop-off trước thao tác** chứ không chỉ success giữa những người sống sót tới bước cuối.

### 8.10. Kết luận từ phân tích phân khúc

Nói: “Ở same OS/device risk strata quan sát được, A1 có affected-user rate thấp hơn, nhưng data là observational và rollout composition khác; cần tái hiện/hotfix gate trước khi mở rộng.” Không nói: “A1 chắc chắn tốt hơn và không còn lỗi” chỉ dựa bảng chuẩn hóa.

## 9. SQL và pipeline tổng hợp có mẫu số đúng

### 9.1. Chọn một mô hình bảng

~~~text
session_exposure(
  session_ref, user_ref, platform, app_build,
  os_major, device_tier, release_channel,
  started_at_utc, eligible_for_quality_metric
)

fatal_events(
  event_ref, session_ref, occurred_at_utc, issue_fingerprint
)

sync_attempts(
  op_ref, user_ref, platform, app_build, feature_flag_version,
  attempt_started_utc, terminal_state, terminal_at_utc
)
~~~

Đây là **schema tổng hợp minh họa**. `user_ref`, `session_ref` phải là opaque IDs có policy; bảng nguồn không tự chứa PII. Một số OS SDK không có đủ session-level observations — khi đó không dùng SQL này để tự tái tạo Android vitals official rate.

### 9.2. Query crash-affected session rate

~~~sql
-- Generic SQL skeleton; DATE/TIMESTAMP syntax varies by warehouse.
WITH eligible AS (
  SELECT DISTINCT
    session_ref, platform, app_build, os_major, device_tier
  FROM session_exposure
  WHERE started_at_utc >= TIMESTAMP '2030-01-02 00:00:00'
    AND started_at_utc <  TIMESTAMP '2030-01-03 00:00:00'
    AND eligible_for_quality_metric = TRUE
),
affected AS (
  SELECT DISTINCT e.session_ref
  FROM eligible e
  INNER JOIN fatal_events f ON f.session_ref = e.session_ref
  WHERE f.occurred_at_utc >= TIMESTAMP '2030-01-02 00:00:00'
    AND f.occurred_at_utc <  TIMESTAMP '2030-01-03 00:00:00'
)
SELECT e.platform, e.app_build, e.os_major, e.device_tier,
       COUNT(*) AS eligible_sessions,
       COUNT(a.session_ref) AS affected_sessions,
       100.0 * COUNT(a.session_ref) / NULLIF(COUNT(*),0)
         AS affected_session_pct
FROM eligible e
LEFT JOIN affected a ON a.session_ref = e.session_ref
GROUP BY e.platform, e.app_build, e.os_major, e.device_tier;
~~~

**Đọc cảnh báo:** (1) query giả một session có một hàng `eligible`; `SELECT DISTINCT` theo cùng session+dimension không bảo vệ nếu dimension đổi trong session; cần canonical session attributes; (2) có thể có fatal event đầu cửa sổ thuộc session bắt đầu **trước** window, nên session-start window và event-time window tạo bias, phải quyết định temporal eligibility; (3) nếu `session_ref` không globally unique, join cần app/installation scope; (4) đây là **ví dụ học thuật**, phải chỉnh source schema/time partition/ingest dedup trước production.

### 9.3. SQL kiểm user-vs-session rate

~~~sql
-- Pseudocode SQL; deduplicate user_ref per build/window.
SELECT app_build,
       COUNT(DISTINCT user_ref) AS observed_users,
       COUNT(DISTINCT CASE WHEN has_fatal_crash
                      THEN user_ref END) AS affected_users
FROM joined_session_user_crash_view
WHERE eligible_for_quality_metric = TRUE
GROUP BY app_build;
~~~

Nếu user cùng `app_build` ở nhiều sessions, distinct user vẫn đếm một. Nếu người dùng xuất hiện trên **nhiều builds** trong cùng window, họ có thể thuộc cả hai cohorts — metric cho từng build vẫn hợp lệ với định nghĩa đó nhưng tổng across builds **không được cộng distinct users** một cách cơ học.

### 9.4. Business operations cần idempotent identifiers

~~~sql
-- Mẫu khái niệm, không chạy trên production.
SELECT platform, app_build, config_version,
       COUNT(DISTINCT op_ref) AS attempted_ops,
       COUNT(DISTINCT CASE WHEN terminal_state = 'CONFIRMED'
                     THEN op_ref END) AS confirmed_ops
FROM reconciled_sync_operations
WHERE eligible_at_utc >= TIMESTAMP '2030-01-02 00:00:00'
  AND eligible_at_utc <  TIMESTAMP '2030-01-03 00:00:00'
GROUP BY platform, app_build, config_version;
~~~

`CONFIRMED` chỉ khi backend verified receipt; một `HTTP 200` cho validation endpoint khác không chứng minh business write. Nếu operation vẫn pending tại time window end, phải gọi censored/pending, không tự coi là success hay failure khi chưa đến deadline.

### 9.5. Dedup ingest trước aggregation

Analytics transport retry có thể gửi cùng `event_ref` nhiều lần. Dedupe bằng immutable event identifier/scoped app+installation, ngăn cùng process phát event duplicate do listener đăng ký hai lần; **đừng** dedup hai users thật chỉ vì stack trace cùng issue fingerprint. Grouping `issue_fingerprint` phục vụ root-cause clustering, còn affected users/sessions phải đếm theo identities.

### 9.6. Không gán crash vào build theo thời điểm upload

Một client có thể crash lúc đang ở A1, sau khi upgrade A2 mới gửi pending diagnostics. Nếu join `install.current_build` lúc ingest, crash A1 sẽ bị gán A2. Lưu `event.app_build` từ occurrence payload hoặc attribution đáng tin; khi nguồn không có, giữ `UNKNOWN_BUILD`, không tự điền version mới nhất.

### 9.7. Sắp xếp dimension theo hypothesis

Bắt đầu với release build/issue signature, rồi OS/ABI/RAM, tiếp tục feature flag/operation/network nếu có dấu hiệu. Đừng mở ngay 7 filters nhỏ khiến denominator gần 0. So chart exposure và affected count song song, ghi missingness. Nếu sự cố nghi privacy, hạn chế truy cập theo role thay vì mở raw table cho cả team.

### 9.8. Performance percentile khác average

Cho latency values đã sắp: `100, 110, 120, 130, 140, 150, 160, 170, 180, 1000 ms`. Với phương pháp **nearest rank** \(\lceil0{,}9\times10\rceil=9\), `P90=180ms`, trong khi P99 rank 10 = `1000ms`. Công cụ có thể dùng interpolation khác; luôn ghi **method, sample count, window, device cohort**. Average 226ms bị kéo bởi outlier; median có thể không phản ánh tail users.

### 9.9. Không dùng dashboard labels có độ phân giải quá cao

Metrics labels thích hợp: `platform`, `app_build`, `os_major`, `ram_tier`, `failure_kind`. Tránh raw `user_id`, `operation_id`, `request_url`, `stack_trace` làm label hàng triệu cardinal values. Giữ detailed events trong trace/warehouse có quyền/retention, rồi aggregate phục vụ dashboards.

### 9.10. Kết quả query phải có provenance

~~~text
Query revision/owner:
Source tables and data retention/coverage:
Window [UTC start, UTC end), as-of ingestion cutoff:
Eligibility and denominator definition:
Dedup rules and identity scope:
Dimension canonicalization / missing values:
Output checksum or query-run ID:
Privacy access class and approved audience:
~~~

Nếu product manager copy screenshot “fatal rate tăng 30%” mà không kèm query/source/denominator, nhóm khác rất dễ diễn giải thành 30% users bị crash. Gắn context vào mọi hình/slide báo cáo.

## 10. Gom nhóm issue, symbolication và phân tích dấu hiệu hồi quy

### 10.1. Issue grouping là bài toán tìm cùng nguyên nhân

Nhiều stack traces có thể cùng root cause; ngược lại cùng top frame `CoroutineScope.launch` hoặc Swift concurrency entry có thể chứa các lỗi khác nhau. Dùng stack normalization, exception type, code path, business operation, OS/build và behavior. Không gộp hai lỗi chỉ vì cùng thông báo `timeout` nếu backend status/operation khác.

### 10.2. Phân loại “new, regressed, existing”

~~~text
NEW:
  no matching issue in earlier comparable releases
REGRESSED:
  issue existed, disappeared/low, then increased after candidate
EXISTING:
  present at similar rate across comparable releases
UNKNOWN:
  insufficient baseline, symbols or sampling
~~~

“New in SDK dashboard” không đồng nghĩa code lỗi vừa xuất hiện: thay Crashlytics initialization, R8 mapping hoặc taxonomy có thể tạo issue fingerprint mới. Ghi normalization changes.

### 10.3. Canary timeline

~~~text
10:00  Android A1 5% rollout starts.
10:15  Config cfg42 enables photo optimization for target cohort.
10:30  Backend S41 deployed for all clients.
10:50  Fatal crash spike among Android API 29, RAM-low.
11:10  Config cfg42 disabled; fatal crash changes only after ingest lag.
~~~

Có ít nhất **ba changes** trước spike; chưa thể quy lỗi trực tiếp cho A1. Dùng device reproduction/feature exposure evidence và backend traces để tách. Thời gian trên chỉ là fixture, không phải timeline thật.

### 10.4. Chẩn đoán crash sau nâng cấp dữ liệu

Nếu crash chỉ khi `appBuild=A1 AND installType=upgrade`, xem schema migration, saved-state serialization, secure storage/keychain access, DB/Room/Core Data versions, background workers còn pending. Fresh install PASS có thể che migration defect. Test từ **old installed artifact và real old schema fixture**; đừng tạo DB mới A1 rồi gọi đó là upgrade.

### 10.5. Phân tích symbolication

Android R8 mapping/NDK symbols và Apple dSYM phải khớp exact artifact. Một stack nonsymbolicated không đủ để khẳng định một dòng code; trước khi mở P1 root-cause ticket, xác minh mapping/UUID và release tags. Mapping sai có thể tạo cùng issue signature giả trên nhiều builds.

### 10.6. Lỗi backend có thể hiển thị như mobile error

HTTP 503 sau backend deploy có thể làm app hiển thị retry; nếu client lại delete outbox trong `catch`, root cause data loss vẫn nằm ở **client error-handling** dù trigger là server outage. Chia incident theo trigger, primary fault và user-visible impact; tránh đổ hoàn toàn cho backend.

### 10.7. Lỗi không crash cần synthetic invariant

~~~text
Invariant I1: local saved draft survives process death.
Invariant I2: pending op remains until verified server receipt.
Invariant I3: one operation ID yields at most one business effect.
Invariant I4: account B cannot see account A report.
Invariant I5: permission denial has a safe fallback.
~~~

Theo dõi vi phạm invariant bằng aggregate counters/controlled audit trên test backend, không log report bodies. Một release có 0 crashes nhưng phá I4 là nghiêm trọng hơn một lỗi UI không thường xuyên.

### 10.8. Triage issue phải có owner và reproduce recipe

~~~text
Issue ID / severity / affected workflow:
Platform/build/OS/device cohort:
Affected numerator, valid denominator and window:
Issue fingerprint and symbolication status:
First observed event time vs release/config timeline:
Synthetic reproduction precondition/action/expected/actual:
Privacy/security implications and account ownership:
Containment and testable fix hypothesis:
Owner, next evidence and GO/NO-GO decision:
~~~

Nếu không tái hiện được ngay nhưng tác động là P0 data loss/PII, vẫn containment trước. Nếu chỉ có một crash stack không có denominator, ghi uncertainty thay vì tự “giải quyết” bằng suy đoán.

## 11. Thiết kế dashboard có thể dẫn tới hành động

### 11.1. Bảng điều khiển ba tầng

~~~text
L1 — Release health
  Active builds, installed exposure by platform/track,
  crash-affected users/sessions, ANR/hang, critical business failures,
  ingestion lag, and incident/rollout state.

L2 — Segmented diagnosis
  OS/API, device/RAM/ABI, release/build, feature config,
  fresh vs upgrade, network, region/coarse account cohort.

L3 — Issue details (restricted)
  Symbolicated stack, synthetic repro, operation correlation,
  allowed diagnostics, rollout/config timeline, owner/fix status.
~~~

**L1** đủ để on-call nhận diện bất thường; **L2** giúp tìm nhóm có rủi ro; **L3** cần phân quyền vì có thể chứa dữ liệu chẩn đoán nhạy cảm. Không nhét full stack/request bodies vào dashboard công khai.

### 11.2. Luôn đặt numerator cạnh denominator

Một chart `8%` phải cho thấy `96/1200`; `50%` từ `1/2` cần dấu sample-small. Nếu metric dùng user-perceived Android vitals từ Play, giữ thuật ngữ/denominator chính thức, không đổi tên thành `all sessions`. Các waterfall/heatmap thiếu exposure counts có thể hướng điều tra sai.

### 11.3. Dashboard cần “unknown/uncaptured”

Bên cạnh các bars phân khúc Android RAM, hiển thị tỷ lệ records không có RAM tier và coverage của source. Nếu missingness tăng sau bản A1, có thể SDK initialization crash hoặc pipeline bị mất log. Tăng lỗi mà log giảm là **observability incident**, không tự là cải thiện chất lượng.

### 11.4. Timeline phải phân biệt UTC event và ingest

Gắn release/deploy/flag changes lên chart theo **UTC thực**. Đánh dấu thời điểm data warehouse cập nhật, giới hạn late arrivals và source delays. Nếu dashboard hiển thị local timezone cho team nhiều nơi, ghi rõ offset; lỗi xếp thời gian có thể khiến nhóm đổ bug vào deploy sai.

### 11.5. Bộ filter ưu tiên

1. `platform + channel + appBuild`.
2. `failureKind/issueFingerprint`.
3. `OS major/API + device family/RAM tier`.
4. `feature flag/config effective state`.
5. `fresh/upgrade + network/power/permission`.

Mục tiêu là **funnel phân tích** từ tổng quan đến hypothesis, không mở hàng trăm filter rồi tìm p-value nổi bật tùy ý.

### 11.6. Biểu đồ tương tác theo cohorts

Chart cohort hữu ích: trục X là số ngày từ first exposure của build, trục Y affected-user rate, các đường `A0/A1/A2`, facet theo OS/RAM. Không gộp ngày calendar của A1 mới với 30 ngày A0; period alignment quan trọng. Nếu build cũ bị cài ít dần, denominator sụt có thể làm rate dao động mạnh.

### 11.7. Bảng heatmap có chú thích

| OS/RAM cohort giả | Build A0 affected/observed | Build A1 affected/observed | Điều tra |
| --- | --- | --- | --- |
| Android API 29 / LOW | 2/300 | 28/310 | Spike mới, ưu tiên ảnh/heap |
| Android API 35 / NORMAL | 8/2.000 | 5/2.100 | Chưa thấy regression lớn |
| iOS 17 / iPhone | 6/1.500 | 7/1.480 | So lại symbols/window |
| iOS 18 / iPad | 1/60 | 2/70 | Mẫu nhỏ, test split view |

Số liệu chỉ minh họa, **không cùng một cơ chế crash-collection xuyên Android/iOS**, nên khi triển khai không dùng một bảng để suy platform nào tốt hơn nếu sources khác nhau. Trong mỗi hàng, cần kiểm cùng metric/window.

### 11.8. Lưu dashboard version như code

Đổi query từ `COUNT(events)` sang `COUNT(DISTINCT user_ref)` thay nghĩa biểu đồ. Version control definitions, release notes cho metric changes và rà lại alerts; nếu không, một “regression” có thể do đổi query. Không cắt nguồn dữ liệu cũ trước khi đối chiếu side-by-side trong một window hợp lệ.

### 11.9. Access level cho dashboard

L1 aggregate có thể chia sẻ rộng khi privacy-safe; L2 coarse cohorts cần quyền theo nhóm; L3 raw diagnostics/operation correlation chỉ cho incident responders được cấp phép, có audit và retention. Không đưa `tenant_ref` hay tên tổ chức vào URL có thể chia sẻ vô hạn. Thường một screenshot từ analytics là nguồn rò thông tin nếu thiếu kiểm soát.

### 11.10. Dashboard không tự quyết định rollback

Mỗi panel nên có **người sở hữu, runbook, alert threshold có mẫu số tối thiểu, link tới actual incident status**. Nếu không có đường hành động, một “red chart” dễ bị bỏ qua hoặc gây hoảng loạn. Ngay cả với ngưỡng tự động, P0 phải có người chịu trách nhiệm, và server kill switch không được làm mất nháp.

## 12. Alerts, SLO, error budget và quyết định dừng rollout

### 12.1. Chọn mục tiêu trước khi chọn ngưỡng

Ví dụ **mục tiêu nội bộ giả định** của FieldNotes: với các thao tác sync **eligible** (network có, auth hợp lệ, server có thể tiếp nhận), ít nhất 99,5% có verified receipt trong cửa sổ dịch vụ phù hợp. Metric cần mô tả loại trừ pending offline và cách xử lý timeout unknown, còn `SLO` **không hứa iOS background sync chạy đúng hạn**. Đây là thước đo riêng, không phải Android Vitals/Apple guideline.

### 12.2. Tính error budget của một cửa sổ

Giả định cửa sổ 7 ngày có **10.000 eligible attempts**, mục tiêu success `99,5%`, ghi nhận **70 failed finalized attempts** (không có unknown, retry dedup). Khi đó:

~~~text
Allowed failures = 10,000 * (1 - 0.995) = 50.
Observed failure rate = 70 / 10,000 = 0.70%.
Observed success rate = 99.30%.
Error budget consumed = 70 / 50 * 100 = 140%.
Exceeded allowance by 20 failed attempts.
~~~

Đây là **fixture học tập**, không phải service availability thực. Nếu có unknown/pending, phải tách hoặc xác định `deadline expired` theo SLI; đừng tự đẩy unknown vào success.

### 12.3. Alert theo mức tác động

| Loại | Ví dụ trigger **nội bộ**, phải điều chỉnh | Hành động |
| --- | --- | --- |
| Critical security/data | Một verified cross-account disclosure hoặc durable draft loss | Incident P0, containment ngay, không chờ sample n |
| Fatal crash regression | Affected-user rate cohort tăng mạnh, đủ exposure/mẫu | Freeze expansion, reproduce, compare baseline |
| ANR/hang sustained | Long-running elevated affected rate trong high-risk device cohort | Inspect thread traces, degrade costly feature |
| Business sync degradation | Error budget burn qua nhiều windows | Backend+mobile joint investigation |
| Data pipeline outage | Event coverage/ingest lag bất thường | Sửa observability, đánh trạng thái metric UNKNOWN |

Threshold cụ thể không thay thế severity judgement. Một mẫu nhỏ có P0 vẫn dừng; một cohort 2 users có một crash không tự trigger tất cả hotfix nếu không có thêm evidence.

### 12.4. Multi-window alerts

Một alert ở 5 phút có thể nhiễu vì traffic thấp; 1 giờ/24 giờ ổn định hơn nhưng phản ứng chậm. Có thể dùng **fast burn cho severe failures** và slow burn cho sustained degradation, với minimum eligible count và OS/build segmentation. Không trộn fatal crash, 403 hợp lệ và timeout unknown vào một counter “all errors”.

### 12.5. Alert phải ghi rõ owner và response

~~~yaml
alertId: FN-ANDROID-LOWRAM-FATAL
metric: "distinct affected users / eligible observed users"
population: "android + build A1 + RAM_LOW"
window: "1h event time, when mature enough"
comparison: "baseline A0 same cohort/window"
minPopulation: "<internally approved threshold>"
severity: "P1 unless data/privacy impact upgrades to P0"
notify: "mobile-oncall + release-owner"
runbook: "collect symbols, confirm exposure, pause rollout if warranted"
dataSource: "approved crash telemetry + OS evidence"
~~~

Không viết email/password, private tenant list hoặc exact customer location trong alert configuration. Nếu auto-disable, verify app UX/data lifecycle trước bật automation.

### 12.6. Noise reduction không được che sự cố

Group multiple alerts cùng issue fingerprint/platform, suppress duplicate notifications trong interval, nhưng vẫn tăng affected counts và theo dõi spread. Đừng tắt mọi alert của build sau khi acknowledge một lỗi nếu xuất hiện **root cause khác**. Incident summary phải ghi số người, không chỉ số notifications.

### 12.7. Khi nào “halt rollout” có ích?

Halt/stop staged distribution trên Google Play/App Store theo khả năng và state thực có thể giảm **new exposure**, nhưng không thu hồi binary đã cài. Nếu lỗi nằm ở backend chung, halt chỉ bản client mới **không đủ**. Cần đánh giá affected users đã cập nhật, remote config safety, API compatibility và hotfix. Các state/quy tắc Store phải kiểm trong Console hiện hành.

### 12.8. Rollback khác forward-fix trên mobile

Mobile binaries thường không thể tự downgrade in place tùy Store/OS/signing/version policy. **Forward-fix build mới** thường là đường chính cho users đã cài lỗi, còn feature flag/targeted server mitigation giảm tác động trước đó. Khi có outbox/draft chưa sync, mọi rollback/database downgrade cần data migration an toàn; không dùng uninstall/reset như default.

### 12.9. Xác minh mitigation

Sau tắt flag `photo_attach_full_decode`, kiểm: affected-user rate theo **actual flag exposure** giảm, UI attachment fallback hoạt động, nháp/ảnh pending không mất, backend queues không bị orphaned, old clients còn tương thích. Vì event upload trễ, cần đủ observation window và kiểm trên test device; không đóng incident ngay khi chart chuyển xanh.

### 12.10. Khi không có tín hiệu đáng tin

Nếu crash SDK down, Store metrics cập nhật chậm và backend không có denominator, ghi **MONITORING_DEGRADED/UNKNOWN**, không suy “0 crash”. Đối với P0 nghi mất dữ liệu, chọn containment thận trọng và test độc lập; với lỗi nhẹ, có thể trì hoãn rollout để khôi phục observability trước khi quyết định.

## 13. Quy trình truy nguyên nguyên nhân theo thiết bị, OS và thay đổi cấu hình

### 13.1. Một quy trình điều tra tám bước

~~~text
1. State symptom and user impact precisely.
2. Verify measurement source/denominator/window and data maturity.
3. Identify build/channel and issue signature.
4. Segment by OS/device/RAM/config/feature/upgrade/permission.
5. Overlay release/flag/backend timeline; list competing hypotheses.
6. Reproduce on controlled devices with synthetic input.
7. Fix root cause or apply safe containment; validate invariants.
8. Monitor matched cohorts and document residual installed exposure.
~~~

Đừng bỏ bước 2: một alert từ `recordException` nonfatal có thể bị nhầm fatal; một chart events-per-user có thể bị đặt nhãn users affected.

### 13.2. Hypothesis table giảm xác nhận thiên lệch

| Hypothesis | Evidence ủng hộ | Evidence phản bác/cần đo |
| --- | --- | --- |
| Full-resolution decode làm OOM trên RAM-low | Photo path, memory spike, OS termination | Cũng lỗi khi không mở ảnh? Giới hạn image size có hết? |
| Android API behavior thay đổi | Spike tập trung API sau targetSdk bump | Same OS khác build có lỗi không? |
| Backend S41 timeout | Cùng thời điểm trên Android/iOS và server p95 tăng | Offline-only failures có liên quan? |
| Remote flag cfg42 tạo lỗi | Affected users actually exposed ON | Flag OFF cùng device/OS có lỗi không? |
| Room/Core Data migration defect | Chỉ upgrade baseline cũ, fresh install OK | Có tái hiện với old schema fixture không? |

Hypothesis phải có **test có thể bác bỏ**. Đừng viết RCA “nghi do máy yếu” chỉ vì RAM-low chiếm đa số lỗi.

### 13.3. Phân biệt correlation và causation

Nếu crash tăng sau release, cần cân nhắc traffic shift, SDK update, OEM patch, backend deploy hoặc changed telemetry sampling. Repro thay đúng một biến có thể tăng confidence; controlled experiment/rollout cohort comparison với assignment được kiểm có thể hỗ trợ causal inference. **Không coi timestamp trùng nhau là proof**.

### 13.4. Tái hiện trên device cluster

Chọn tối thiểu một affected device/OS, một gần giống không affected, một fresh install và một upgrade với old local data nếu nghi migration. Dùng synthetic high-res photo, OS low-memory simulation/instrumentation khi phù hợp, permission/Doze/background constraints. Không lấy production user report/ảnh làm fixture.

### 13.5. Binary search phạm vi thay đổi

Nếu hai builds A0 và A1 khác nhiều dependencies/config, ghi diff: targetSdk, Kotlin/Swift/Compose/SwiftUI libraries, image decoder, DB migration, background scheduler, server API. Có thể tạo test-only candidate cô lập từng thay đổi; không tự phát nhiều builds production để “thử xem lỗi nào mất” khi rủi ro dữ liệu cao.

### 13.6. Platform parity không phải giả định

Một feature image upload có Kotlin implementation Android và Swift implementation iOS khác; lỗi chỉ Android có thể là bitmap allocation, chỉ iOS có thể là autorelease/Task cancellation. Nếu dùng Flutter/React Native, native bridge, rendering engine và plugin versions cũng là dimensions. **Code shared không tự đảm bảo failure shared**; phải kiểm từng platform binary và OS.

### 13.7. Mô tả bug bằng precondition–action–expected–actual

~~~text
Precondition: Android A1, API 29, low-memory, location denied,
              feature photo_full_decode=ON, synthetic 12 MP image.
Action: open R-DEMO-101 -> attach sample photo -> save draft.
Expected: preview created within memory budget; draft durable.
Actual: process terminated or OOM in image decode (if reproduced).
Control: same build/OS with downsampled image or flag OFF.
Evidence: memory trace, matched crash signature and app build.
~~~

Một test nhân tạo FAIL không chứng minh mọi production crashes cùng root cause nếu stack khác; nó chứng minh **một đường lỗi có thể tái hiện**. Dùng matched issue signature và validation sau fix.

### 13.8. Thay đổi backend trong lúc offline

Một app offline không nhận flag ngay; user có pending operations từ config cũ. Khi mạng trở lại, backend có thể đã nâng schema; test versioned operation contract/migration, idempotency and ownership. Nếu không, một error spike gắn vào “Android A1” có thể thực tế do backend từ chối payload cũ.

### 13.9. Bảo toàn bằng chứng và chủ động khôi phục

Khi có nghi P0 security/data loss, giữ sanitized audit trails, release artifacts, config snapshots và relevant backend receipts theo retention/legal policy. Đừng hướng dẫn affected users xóa cache/storage trước khi backup và điều tra; đó có thể phá bằng chứng hoặc dữ liệu duy nhất còn lại.

### 13.10. Kết luận RCA phải tách đã chứng minh/chưa chứng minh

~~~text
Observed: A1 Android API 29 RAM-low affected rate increased.
Verified: crash fingerprint maps to image decoder;
          sample fixture reproduces OOM on target device.
Likely trigger: cfg42 enables full-resolution decode.
Unverified: whether all production affected users used 12 MP images.
Mitigation: flag OFF with draft/attachment preservation test.
Permanent fix: bounded bitmap decode in A2, replay matched cohort.
Residual risk: A1 installed base and telemetry lag under observation.
~~~

“Likely” và “verified” phải có mức confidence rõ, không viết postmortem như đã xác minh mọi giả thuyết.

## 14. Theo dõi lỗi nghiệp vụ không crash: offline, đồng bộ, account và quyền truy cập

### 14.1. FieldNotes có những trạng thái nào?

~~~mermaid
stateDiagram-v2
    [*] --> DraftEditing
    DraftEditing --> LocalSaved: Durable local commit
    LocalSaved --> PendingSync: Outbox op persisted
    PendingSync --> Sending: Network + eligible auth
    Sending --> Confirmed: Verified server receipt
    Sending --> PendingSync: Timeout / unknown remote result
    Sending --> Conflict: Server revision differs
    Sending --> AuthRequired: Token expired/revoked
    PendingSync --> AuthRequired: Account switched / no authorization
~~~

App có thể **không crash lần nào** nhưng vẫn sai nghiêm trọng nếu đánh `Confirmed` khi response timeout hoặc xóa `PendingSync` sau process death. Giám sát phải có counters/invariants cho việc giữ nháp và server receipts, không chỉ throwable.

### 14.2. Operational success phải được xác minh

Đối với report sync, một event client `upload_done` không phải bằng chứng business effect; backend phải trả receipt hoặc query idempotency ledger. Nên ghi **tỷ lệ operations có receipt hợp lệ**, pending age distribution và số duplicate attempts/logical effects. Không thu contents của report làm metric để kiểm ACK.

### 14.3. Chậm đồng bộ là lỗi hay hành vi đúng?

Khi user offline hoặc iOS/Android hạn chế background work, outbox pending có thể đúng thiết kế. Định nghĩa:

~~~text
PENDING_ALLOWED: no network or auth, OS scheduling not guaranteed.
ELIGIBLE_PENDING: network/auth available, user requested sync.
SENDING: request in-flight.
UNKNOWN_REMOTE: timeout after request may have reached server.
CONFIRMED: authenticated server receipt for exact operation.
~~~

Metric `sync_stuck_eligible_30m` chỉ đo operations thỏa điều kiện eligible liên tục trong 30 phút **theo internal target đã duyệt**; không bắt background task chạy đúng lịch nếu OS không cam kết. Phân nhóm by `foreground/background`, app build, network và device/OS.

### 14.4. Idempotency và duplicate side effects

Một operation `OP-17` retry 4 lần nhưng server tạo đúng **1 report** thì metric attempts=4, logical operations=1, duplicate business effects=0. Nếu backend tạo 4 reports, dù HTTP success rate 100%, đó là logic failure. Cần giám sát `duplicate_receipt_for_op`, `logical_effect_count_per_op` và user-visible duplicate reports theo privacy-safe aggregation.

### 14.5. Account switching khi callback đến muộn

~~~text
10:00  Account A -> creates OP-17 for W-1/R-101.
10:02  A logs out.
10:03  Account B -> opens W-2/R-202.
10:04  Late A sync callback returns success-like response.
Expected: no A details in B UI, no B token sent for OP-17.
~~~

Lỗi cross-account leak là **security/data incident** dù chỉ một device và không crash. Telemetry nên phân biệt `stale_callback_discarded` (hành vi phòng vệ đúng), `wrong_owner_access_blocked` (backend deny đúng) và `owner_isolation_violation` (P0). Không ghi `A email/B email` vào Crashlytics custom keys; kiểm trên controlled test backend.

### 14.6. 401/403/404/409 không cùng nghĩa

401 có thể cần reauthenticate; 403 phản ánh quyền bị từ chối đúng; 404 có thể là item gone/not visible, theo backend semantics; 409 có thể là revision conflict. Đếm **unexpected responses per eligible operation** và phân nhóm by server error code/business reason. Một spike 403 sau server ACL hardening có thể là hành vi **chặn truy cập trái phép**, không nên “fix” bằng nới ACL cho beta users.

### 14.7. Feature flags và pending local data

Nếu một remote flag tắt attachment upload vì OOM, UI nên vẫn cho user xem ảnh/draft đã chọn, giữ file bền và giải thích “tạm hoãn gửi ảnh” thay vì tự xóa operation. Một mitigation chỉ đo “fatal crash giảm” chưa đủ; test `pending attachments`/quota/worker consistency và dữ liệu của users đã cài bản cũ.

### 14.8. Lỗi migration chỉ trên installed base

Số users gặp crash có thể ít vì chỉ nhóm đã cài app từ schema `v2` upgrade lên `v4` mới gặp. Segment bằng **pre-upgrade schema/version**, `installType=upgrade`, `accountEncryptedDataState` theo bucket thích hợp; không chỉ `current appBuild`. Test old DB fixture, transaction rollback và Core Data/Room migrations; fresh install thành công không giải thích được installed-base regression.

### 14.9. Observability của tasks nền

Android WorkManager, iOS BackgroundTasks và platform schedulers có policy khác, nên thiết kế dữ liệu tương đương về mặt business: `queuedAt`, `eligibleAt`, `attemptStartedAt`, `remoteReceiptAt`, `blockedReason`, `authState`. Không giả cả hai OS đều phát callback chính xác khi app bị kill, và không dùng `worker_started` làm denominator cho “tất cả sync jobs”.

### 14.10. Metric “user chưa sync” cần hiểu ý nghĩa

Nếu 100 reports ở trạng thái PENDING, 90 user cố ý làm việc offline cả ngày, không nhất thiết dịch vụ lỗi. Chia `expected offline pending`, `eligible pending after tolerance`, `auth required`, `conflict`, `unknown remote outcome`. Một alert pending count tăng nên được so với **app active users, feature usage, work schedule** và quyền, không chỉ một số tuyệt đối.

### 14.11. Cảnh báo xóa dữ liệu do người dùng

Nếu user tự xóa report, metric `deletion` không tự là data loss bug. Cần phân biệt explicit user action authorized, retention cleanup, migration cleanup và unexpected deletion. Một event `draft_missing_after_upgrade` nên xác minh trên device fixture/DB trước khi kết luận “xóa dữ liệu”, nhất là nếu UI filter/owner partition khiến report tạm không thấy.

### 14.12. Kết luận đúng về non-crash failure

**Crash-free user rate cao** chỉ nói app hiếm crash trong population quan sát; không chứng minh nháp có thể phục hồi, dữ liệu không trùng, phiên không rò hoặc receipts chính xác. Release dashboard nên có **critical correctness SLI** song song các crash/ANR/latency panels.

## 15. Quyền riêng tư, consent, cardinality và điều tra có kiểm soát

### 15.1. Telemetry cũng là hoạt động xử lý dữ liệu

Crash stack, device characteristics, user/installation IDs, network endpoints, breadcrumbs và logs có thể chứa thông tin cá nhân/nhạy cảm. Trước tích hợp SDK hoặc bật trường mới, kiểm App Store App Privacy, Google Play Data safety, privacy policy, regional/legal rules, SDK contract/data processors, consent/opt-out khi áp dụng. **Giám sát phục vụ bảo vệ chất lượng, không tự miễn yêu cầu bảo vệ dữ liệu**.

### 15.2. Nguyên tắc dữ liệu tối thiểu theo mục tiêu

| Câu hỏi kỹ thuật | Thông tin thường đủ | Thông tin không nên thu mặc định |
| --- | --- | --- |
| Lỗi tập trung OS nào? | OS major/API và build | Device advertising ID, serial |
| Lỗi do RAM thấp? | Coarse RAM tier/OS low-memory signal | Danh sách app đang chạy hoặc ảnh bộ nhớ |
| Lỗi chỉ khi upload ảnh? | Feature key + size bucket, stage | Raw photo, EXIF, khách hàng |
| Lỗi chỉ workspace tier nào? | Approved service tier | Tên công ty, contract, danh sách user |
| Server tạo trùng? | Pseudonymous op reference trong restricted trace | Full report contents/auth token |
| Lỗi sau config? | Config version và flag bucket | Full user targeting rules/password |

Một stack exception có thể chứa input raw do message `IllegalArgumentException("Invalid URL: ...token...")`, vì thế **không mặc định stack trace là không có PII**.

### 15.3. Data classification và quyền xem

Đặt `PUBLIC_AGGREGATE`, `INTERNAL_AGGREGATE`, `RESTRICTED_DIAGNOSTIC` và `SENSITIVE_INCIDENT` theo chính sách tổ chức. L1 dashboard có thể dùng coarse segment; restricted trace có owner, access audit/expiration, không chia sẻ link public. Nếu người gửi issue có quyền xem report, không có nghĩa cả engineering group được download toàn bộ attachment/report.

### 15.4. Kiểm label cardinality

~~~text
Low-cardinality: platform, app_build, os_major, ram_tier.
Moderate: bounded OEM/device family, issue_fingerprint.
High-cardinality: exact user IDs, operation refs, URLs, raw messages.
~~~

Để tìm một operation cụ thể, dùng **trace lookup trong hệ thống có quyền**, không đặt `op_ref` lên metric label. High cardinality không chỉ tốn chi phí; còn dễ leak và tăng rủi ro định danh khi join.

### 15.5. Hashing không tự biến PII thành anonymous

Hash email không có salt có thể bị dò, còn stable hashed ID kết hợp region/device/time có thể reidentify; pseudonymization vẫn có privacy duties. Tham chiếu bằng **server-issued opaque IDs có scope/rotation/retention phù hợp**. Không tuyên bố dữ liệu vô danh hoàn toàn nếu còn join được với customer table.

### 15.6. Consent và telemetry coverage bias

Người dùng từ chối analytics hoặc OS hạn chế collection có thể tập trung trong một region/cohort, khiến crash rate observed thiên lệch. Bản báo cáo phải nêu **population không được quan sát và giới hạn**. Không lách lựa chọn privacy bằng cách gửi cùng user/device IDs dưới tên `essential_diagnostic` khi policy không cho phép.

### 15.7. Data retention và xóa theo yêu cầu

Log có thời gian lưu ngắn khác nhau cho hot diagnostics vs long-term aggregates. Nếu user thực hiện deletion request, xử lý joinable identifiers và vendors theo policy; thống kê tổng hợp không thể định danh có thể có quy chế khác tùy luật. Không giữ raw crash stack mãi vì “có thể cần tương lai”.

### 15.8. Crash logs không phải kênh lấy credentials

Không dùng `setUserId(email)`, raw access token/cookie, precise location, order/payment token, signed URLs hay authorization header để “dễ truy người báo lỗi”. Dùng issue references/redacted support codes. Khi gặp secret leak trong telemetry, xử lý như incident: hạn chế quyền, revoke token và sửa instrumentation trước khi tiếp tục mở rollout.

### 15.9. Truy vết tập trung phải có thao tác chặn P0

Nếu logs cho thấy B token được gửi cho `OP-17` của A, không chỉ viết Jira bug; cần account/session security incident, điều tra blast radius và revoke/mitigate theo policy. Đừng công bố raw event IDs có thể truy về tên người dùng trong báo cáo release public.

### 15.10. Rủi ro dữ liệu của công cụ bên thứ ba

Crash SDK có thể lưu logs ngoài region mong muốn hoặc áp dụng retention/account sharing rules. Check vendor contract, data residency, DPA, SDK collected fields và privacy manifests. Khi nâng SDK hoặc bật session replay, đánh giá lại App Privacy/Data safety; **session replay** có nguy cơ ghi nội dung nháp/ảnh nên không bật mặc định cho app nghiệp vụ nhạy cảm.

### 15.11. On-call cần redaction và least privilege

Một runbook phải chỉ cách xem sanitized stack/device bins, request restricted trace khi thật cần, xác minh account owner bằng support workflow chứ không trực tiếp xem báo cáo của khách hàng. Nếu P0 đòi forensic evidence, sử dụng kênh bảo mật và thời hạn hợp lệ; không yêu cầu affected users gửi database có token bằng email thường.

### 15.12. Privacy-safe reporting cho nhóm nhỏ

Một cohort `enterprise-tier + rare-device + region + 02:00` chỉ một người, dữ liệu có thể lộ hành vi làm việc. Với báo cáo ngoài nhóm đáp ứng incident, giảm chi tiết/gộp region/thời gian hoặc suppress small counts theo policy. Không dùng privacy suppression để **giấu P0** trong hệ thống restricted; phải có kênh điều tra có quyền.

## 16. Phân khúc người dùng, severity và quyết định theo tác động

### 16.1. “Phân khúc” không chỉ là thiết bị

Có thể dùng `first-run vs upgrade`, `new vs returning`, `account role tier`, `online vs offline`, `feature activation`, `locale`, `region coarse`, `subscription plan` hoặc `enterprise managed device` theo mục đích và privacy. **Không được đánh giá mọi thuộc tính nhạy cảm của user là nhãn miễn phí**; chỉ dùng nếu có lý do hợp lệ, sự đồng ý/quyền cần thiết và cách aggregate không định danh.

### 16.2. Một user có thể thuộc nhiều groups

Một user vừa `iPhone` vừa `iOS18` vừa `account-tier=enterprise` — các nhóm overlap; cộng affected counts của từng slice sẽ **double count** khi tính global total. Chỉ cộng segments nếu chúng tạo **partition** (mutually exclusive và exhaustive theo universe) hoặc dùng `COUNT(DISTINCT user_ref)` trên union từ nguồn. Báo `UNKNOWN` để partition không bỏ sót.

### 16.3. Phân khúc theo hành trình sử dụng

~~~text
Launch -> Login -> Open report -> Edit -> Save local
    -> Queue sync -> Attempt network -> Server receipt
~~~

Người rớt ở `Login` không nằm trong mẫu số `Save local` nếu chỉ xét attempts; nhưng họ có thể thuộc **overall user journey failure**. Lựa chọn mẫu số phải phục vụ câu hỏi đúng, không loại user fail early để làm success rate cao.

### 16.4. Region và locale tách riêng

`locale=vi-VN` không chứng minh người dùng ở Việt Nam; user có thể sử dụng ngôn ngữ khác nơi cư trú và VPN. Region store/network coarse cũng khác location precise. Khi một lỗi chỉ một vùng, kiểm backend region/DNS/latency/currency/formatting theo allowed evidence thay vì suy người dùng thuộc dân tộc/quốc tịch nhất định.

### 16.5. Feature adoption và crash rates

Nếu `photo_attach` chỉ dùng bởi 10% users, global crash-affected rate có thể nhỏ dù 20% attachment attempts bị lỗi. Báo `fatal crashes per eligible photo-attach session` và `failed photo attach attempts / photo attach attempts`, cùng overall impact. Không tuyên bố feature an toàn vì phần lớn users không sử dụng.

### 16.6. Business tier không bằng ưu tiên con người

Một enterprise workspace có thể có báo cáo pháp lý quan trọng dù ít users; một nhóm free-tier có thể có nhiều người chịu ảnh hưởng. Severity dựa **mức độ thiệt hại, data loss, privacy, tính không hồi phục và reach**, không chỉ doanh thu hoặc tier. Khách hàng trả nhiều tiền có thể có SLA riêng, nhưng nghĩa vụ bảo vệ dữ liệu không biến mất với tier còn lại.

### 16.7. Rubric severity nội bộ

| Mức | Ví dụ | Quyết định mặc định |
| --- | --- | --- |
| P0 | Rò dữ liệu chéo account, mất nháp không thể phục hồi, thu tiền/entitlement sai diện rộng | Contain/incident, NO-GO expansion |
| P1 | Fatal crash spike rõ ở supported OS cohort; upload trùng bản ghi; sync stuck hàng giờ khi eligible | Pause affected rollout, fix/test |
| P2 | Performance degradation có fallback, limited OS/feature impact | Mitigation và risk owner |
| P3 | Visual/cosmetic không ảnh hưởng dữ liệu/nghiệp vụ | Backlog theo release policy |

Đây là **ví dụ nội bộ**, không phải threshold chính thức của Android vitals/Apple. Một P0 1 user vẫn là P0; một 1/2 crash in rare device chưa tự chứng minh P1 toàn app, cần severity/context.

### 16.8. Impact = magnitude × exposure × duration? Không chỉ nhân máy móc

Một công thức điểm rủi ro có thể hỗ trợ triage, nhưng `data leakage` và `draft loss` thường không thể quy gọn một tỷ lệ có trọng số. Cần cả **absolute affected count, affected rate, duration, recoverability và user harm**. Không chuyển kết quả mô hình thành “điểm” để né quyết định bảo mật.

### 16.9. Disabled feature có thể gây failure khác

Tắt camera/photo upload bảo vệ khỏi OOM nhưng có thể chặn nghiệp vụ. Kiểm read-only drafts, queued attachments, fallback, pending state, customer messaging. Nếu không có giải pháp an toàn, không tự bật kill switch; dùng app hotfix hoặc server buffering có rollback thử nghiệm.

### 16.10. Phân khúc protected test vs production

Một QA cohort có 100% crash vì cố inject corrupt images không đại diện production, nhưng nó là evidence reproducible vulnerability/performance bug; vẫn cần fix theo impact. Ngược lại release production có 0 fatal SDK events không chứng minh mọi account được bảo vệ. Báo **channel/test objective** kèm mọi metric.

### 16.11. Khi ra quyết định thiếu dữ liệu

Nếu OS 29 users thấp mà crash severe, có thể **LIMITED GO** chỉ khi region/device eligibility/policy cho phép loại cohort một cách không vi phạm hỗ trợ đã cam kết, kèm fix path và approval; không bỏ người đang dùng old app. Nếu thiếu denominator/symbolication cho P0, ưu tiên giữ dữ liệu và xác minh theo incident runbook. “Chờ thêm dữ liệu” không phải lúc nào cũng an toàn.

### 16.12. Hồ sơ quyết định

~~~text
Decision ID:
Build, platform, release channel and exposure window:
Primary issue and suspected/confirmed root cause:
Metric with numerator/denominator/source and missingness:
Affected cohorts, coverage and installed-base size:
Cross-account, data-loss, billing/security implications:
Mitigation alternatives and their side effects:
GO / LIMITED GO / NO-GO / HALT / FORWARD-FIX:
Approvers and next review criteria:
Residual unknowns and support communication:
~~~

## 17. Ma trận 80 ca PM01–PM80: đo lường, phân tích, bảo mật và hành động

**PM01–PM80 là kế hoạch kiểm thử/diễn tập, không phải kết quả đã chạy.** Mỗi mã độc lập theo fixture/metric/window của hàng; không cộng data, sự kiện, users hoặc releases giữa các ca trừ khi mô tả kịch bản riêng trong hàng. Ghi `source, app build, OS/device cohort, numerator, denominator, event-time window, ingestion lag, expected, actual, status, evidence, owner`. Nếu chưa có runtime/production source thì status `NOT RUN`; không lấy lý thuyết hoặc đoạn SQL chưa chạy thành `PASS`.

### 17.1. PM01–PM10 — phân loại lỗi và nguồn signal

| ID | Tình huống độc lập | Expected |
| --- | --- | --- |
| **PM01** | Kotlin app uncaught exception khiến process đóng. | Fatal crash; phân nhóm stack + affected sessions/users. |
| **PM02** | Android main thread bị block, hệ thống báo ANR. | ANR signal/traces, không gộp với Kotlin throw. |
| **PM03** | iOS UI không phản hồi 8s nhưng không fatal. | Hang/performance investigation, không ghi fatal crash. |
| **PM04** | iOS process bị kill khi memory pressure. | Kiểm jetsam/termination evidence, không giả có Swift exception. |
| **PM05** | HTTP sync timeout sau server commit. | Unknown remote outcome, reconcile receipt/idempotency. |
| **PM06** | B token thử report A, backend trả 403 đúng. | ACL works; phân biệt deny event và service availability failure. |
| **PM07** | Ảnh đính kèm bị mất nhưng app không crash. | Business/data incident, không “0 crash = PASS”. |
| **PM08** | `recordException` cho exception đã bắt. | Non-fatal diagnostic, không cộng fatal OS crash. |
| **PM09** | Android vitals rate khác Crashlytics rate. | Kiểm population/units/delay, không gọi một nguồn sai ngay. |
| **PM10** | MetricKit callback đến sau vài giờ/ngày. | Attribute theo event/source context, không hiểu là crash thời điểm ingest. |

### 17.2. PM11–PM20 — thiết bị, OS và symbolication

| ID | Tình huống độc lập | Expected |
| --- | --- | --- |
| **PM11** | Top fatal count thuộc device phổ biến nhưng tỷ lệ thấp. | Chia đúng eligible exposure; không rank bằng count. |
| **PM12** | Android API 29 low-memory có crash ảnh tăng. | Bổ sung heap/image repro và same-device comparator. |
| **PM13** | Hai máy cùng OEM nhưng ABI khác. | Giữ ABI/device class, kiểm native symbols/splits. |
| **PM14** | Crash R8 stack khó đọc vì thiếu mapping. | Lấy đúng mapping theo release; root cause chưa xác nhận. |
| **PM15** | Native crash trên một ABI, symbol file của ABI khác. | Symbolication invalid; chỉnh symbols trước khi kết luận. |
| **PM16** | iOS stack mang dSYM build 126, app bị crash build 127. | Không dùng mismatch dSYM để kết luận source line. |
| **PM17** | iPad lỗi split view còn iPhone cùng iOS không lỗi. | Segment family/size class và test iPad multitasking. |
| **PM18** | Android battery saver hoãn WorkManager. | Pending state/constraints, không tự gắn fatal crash. |
| **PM19** | `"17.10"` bị sort thấp hơn `"17.9"`. | Parse semantic numeric OS versions. |
| **PM20** | RAM tier thiếu ở crash before SDK init. | Báo UNKNOWN/missingness, tránh impute normal RAM. |

### 17.3. PM21–PM30 — build, rollout, flags và attribution

| ID | Tình huống độc lập | Expected |
| --- | --- | --- |
| **PM21** | `v2.7` có ba builds khác nhau. | Phân tách artifact/build, không trộn release. |
| **PM22** | Crash A1 gửi log sau khi đã cài A2. | Event gắn A1, không join current installed build. |
| **PM23** | Target 10% rollout, actual installs không biết. | Không suy 10% đã cài; tìm observed exposure. |
| **PM24** | Flag ON assignment 600, chỉ 200 dùng feature. | Per-feature denominator dùng actual eligible attempts/exposures. |
| **PM25** | Dashboard join events hôm qua với flag state hiện tại. | Temporal join/config snapshot, không gán flag sai. |
| **PM26** | Backend S41 deploy cùng lúc Android A1. | Tách change timeline và competing hypotheses. |
| **PM27** | Kill switch tắt upload rồi xóa pending images. | Mitigation FAIL vì gây data loss. |
| **PM28** | A1 chỉ ở TestFlight còn A0 production lớn. | Không so raw event counts làm relative quality. |
| **PM29** | User giữ A1 sau khi rollout bị halt. | Vẫn hỗ trợ installed cohort/forward-fix. |
| **PM30** | Same feature flag bucket khác nhau giữa client và server. | Verify actual config/exposure from authoritative source. |

### 17.4. PM31–PM40 — metric units, denominator và coverage

| ID | Tình huống độc lập | Expected |
| --- | --- | --- |
| **PM31** | 30 fatal events trong 20 affected sessions/1.000 sessions. | Affected-session 2%; event density 30/1k sessions, không 3%. |
| **PM32** | 10 affected users /100 observed users. | Affected-user 10%, khác affected-session. |
| **PM33** | 96/1.200 RAM-low vs 88/8.800 RAM-normal. | 8% vs 1%, RR=8, gap=7 pp. |
| **PM34** | 10 failures + 20 unknown /100 attempts. | Bounds 10–30%; ghi missing outcomes. |
| **PM35** | User A mở 100 sessions, B mở một. | Distinct users vs sessions có weighting khác. |
| **PM36** | Crash không gửi vì process chết trước SDK init. | Telemetry missing-not-at-random; dùng OS/store source. |
| **PM37** | Lỗi ngày 1 upload diagnostic ngày 2. | Report occurrence vs ingestion clocks riêng. |
| **PM38** | SDK sampling 10% traces nhưng mẫu số toàn users. | Rate invalid nếu không điều chỉnh/thiết kế sampling. |
| **PM39** | Approximate distinct users 101 vs 100. | Không suy meaningful delta khi sai số chưa rõ. |
| **PM40** | Hai cohort overlap `iOS18` và `iPhone`. | Không cộng distinct user counts để suy global total. |

### 17.5. PM41–PM50 — Simpson, confounding và thống kê

| ID | Tình huống độc lập | Expected |
| --- | --- | --- |
| **PM41** | A0 aggregate 1,90%, A1 8,18% nhưng A1 tốt hơn ở cả hai risk strata. | Nhận diện Simpson's paradox, không suy causal. |
| **PM42** | Chuẩn hóa hai strata theo 50/50. | A0 5,50%; A1 4,90%; ghi weight giả. |
| **PM43** | Beta testers cố stress crash hơn production users. | Selection bias, so comparable populations. |
| **PM44** | Chỉ đo users hoàn thành login mới tính sync success. | Survivorship bias, cần funnel pre-login. |
| **PM45** | So A1 2 giờ với A0 30 ngày. | Cửa sổ/usage khác, alignment needed. |
| **PM46** | 1 crash trong 2 users rare-device. | 50% observed nhưng confidence thấp; severity vẫn điều tra. |
| **PM47** | 200 model filters phát hiện một nhóm p nhỏ. | Multiple comparisons, cần confirmation/reproduction. |
| **PM48** | Flag ON chỉ bật OS mới nên ít lỗi. | Confounding by OS; so within valid cohorts. |
| **PM49** | New analytics SDK đổi issue grouping sau release. | Measurement artifact possible; không gọi NEW bug ngay. |
| **PM50** | Latency `100..180,1000` ms, nearest-rank P90. | P90=180ms, P99=1.000ms với 10 mẫu; disclose method. |

### 17.6. PM51–PM60 — offline, quyền và dữ liệu

| ID | Tình huống độc lập | Expected |
| --- | --- | --- |
| **PM51** | D-17 rev5 tồn tại trước update, biến mất sau. | P0/P1 theo impact, contain và restore/migration investigation. |
| **PM52** | OP-17 retry 4 lần, server tạo một business effect. | No duplicate logical effect; attempts=4, ops=1. |
| **PM53** | OP-17 retry 4 lần, server tạo 4 reports. | Duplicate business effect, fail idempotency dù HTTP 2xx. |
| **PM54** | Client báo synced khi server chưa ACK. | False ACK invariant failure, không cần app crash. |
| **PM55** | B login, late A callback hiện R-101. | P0 privacy; owner/session generation guard và ACL. |
| **PM56** | B token dùng gửi OP-17 của A. | Cross-account authorization failure, revoke/contain. |
| **PM57** | 403 do B không được phép đọc report A. | Backend correct, monitor as deny not 5xx outage. |
| **PM58** | iOS BGTask không chạy 30 giây sau background. | Không tự lỗi; kiểm OS constraints và pending age. |
| **PM59** | Client offline 12 giờ, ops chưa có eligible network. | Không gộp vào eligible sync failure SLO. |
| **PM60** | Permission location denied nhưng UI vẫn cho nhập địa chỉ. | Fallback expected; no permission-error severity. |

### 17.7. PM61–PM70 — dashboard, alerts và incident

| ID | Tình huống độc lập | Expected |
| --- | --- | --- |
| **PM61** | L1 chart 8% không có `n`. | Gắn numerator/denominator/window/source. |
| **PM62** | Missing RAM tier tăng từ 1% lên 25% sau A1. | Investigate telemetry before trend claim. |
| **PM63** | Backend eligible ops 10.000, SLO 99,5%, failure 70. | Budget 50, consumed 140%, excess 20. |
| **PM64** | Alert 5 phút có 1/2 fatal ở rare cohort. | High uncertainty; check severity/repro, avoid automatic global halt. |
| **PM65** | Một verified privacy leak user. | P0 containment ngay, không chờ minimum sample. |
| **PM66** | Store rollout target 10% nhưng active build count thấp. | Use observed installs/exposure, not target fraction. |
| **PM67** | Halt rollout rồi fatal events A1 vẫn đến. | Old installed users/ingest lag; support + forward-fix. |
| **PM68** | Flag OFF làm ảnh pending bị xóa. | Mitigation introduces data loss, gate FAIL. |
| **PM69** | Crash SDK outage khiến dashboard hiển thị 0. | MONITORING_DEGRADED, not “0 crashes”. |
| **PM70** | Same issue alert gửi 50 notifications. | Group by signature nhưng giữ affected counts/incident owner. |

### 17.8. PM71–PM80 — quyền riêng tư, báo cáo và release decisions

| ID | Tình huống độc lập | Expected |
| --- | --- | --- |
| **PM71** | Crash custom key chứa email và access token. | Incident, revoke/sanitize/retention; không public logs. |
| **PM72** | Hash email không salt được gọi hoàn toàn anonymous. | Sai; re-identification risk và privacy duties. |
| **PM73** | Metric label là raw operation ID của mọi request. | High-cardinality/privacy FAIL; dùng restricted traces. |
| **PM74** | Segment chỉ có một doanh nghiệp ở một region. | Suppress/coarsen public reporting, restricted incident review. |
| **PM75** | SDK mới bật session replay trên màn báo cáo. | Privacy review và user-data protection trước deploy. |
| **PM76** | Report ghi “Android crash 6× iOS” với khác denominators. | Invalid cross-platform comparison. |
| **PM77** | Issue stack thuộc A1 nhưng mapping dùng A2. | Symbolication/release attribution chưa hợp lệ. |
| **PM78** | Root cause report chỉ nêu “do máy yếu”. | Chưa đủ: reproducible hypothesis và evidence cần có. |
| **PM79** | P0 dữ liệu mất, product muốn mở tiếp rollout vì total crash rate giảm. | NO-GO/contain, correctness ưu tiên average. |
| **PM80** | Bảng 80 ca chỉ có Expected, không có Actual. | Toàn bộ execution NOT RUN; không claim validation PASS. |

### 17.9. Evidence mẫu PM33

~~~yaml
caseId: PM33
status: NOT_RUN
platform: android
appBuild: "<actual release if executed>"
windowUtc: "<start/end, actual>"
source: "<approved telemetry source>"
ramTierPolicy: "<versioned definition>"
fixtures:
  low: {observedUsers: 1200, affectedUsers: 96}
  normal: {observedUsers: 8800, affectedUsers: 88}
expected: "8.00% vs 1.00%; RR=8, difference=7 pp"
actual: "<NOT_RUN until verified test data exists>"
evidence: "<sanitized query/device references>"
owner: "<quality analyst role>"
~~~

### 17.10. Không báo “80 PASS” từ việc viết test

Ma trận này bao gồm test schema/analytics, Android/iOS diagnostics, number math, data privacy, root-cause methodology, release decisions. Một phép tính `96/1200=8%` có thể xác minh bằng số học, nhưng **không** chứng minh production event data thực có 96 users, hay Crashlytics/Android vitals đã gửi đầy đủ. Phân biệt `ANALYTICAL_EXPECTED`, `ACTUAL_OBSERVED`, `REPRODUCED` và `RELEASE_DECISION`.

## 18. Bài thực hành FieldNotes A–M: điều tra lỗi theo build, OS, thiết bị và phân khúc

### 18.1. Bối cảnh và nguyên tắc độc lập

FieldNotes có Android `com.example.fieldnotes` và iOS `com.example.fieldnotes.ios`, đều cho nhân viên workspace ghi báo cáo, lưu nháp offline và đồng bộ bằng operation ID. Các tên, số lượng, phiên bản, thời gian và lỗi trong bài là **fixtures giả**, không phải telemetry thật.

| Thành phần | Giá trị giả | Vai trò |
| --- | --- | --- |
| Android baseline `A0` | versionCode `207000` | Bản cũ đã cài trong một số ca |
| Android candidate `A1` | versionCode `207001` | Candidate có image optimization/flag |
| Android hotfix `A2` | versionCode `207002` | Candidate sửa sau incident nếu được thử |
| iOS baseline `I0` | `2.6.0 (126)` | Old schema/runtime |
| iOS candidate `I1` | `2.7.0 (127)` | New offline migration |
| Server deployment | `S41` | Backend changes tách khỏi app builds |
| Remote configuration | `cfg42` | Có cohort ON/OFF tùy kịch bản |
| Account A | `A/W-1` | Chủ `R-101`, nháp `D-17 rev5` |
| Account B | `B/W-2` | Chủ `R-202`; không có quyền `R-101` |
| Operation | `OP-17 PENDING` | Chưa có server ACK khi bắt đầu một ca |
| Receipt | `REC-17` | Chỉ có sau verified backend commit |

**Mỗi phần A–M là ca độc lập**: reset account/operation/build/cohort và các trạng thái không được nêu khác. Không cộng affected users, operations, timestamps hoặc failed attempts từ phần nọ sang phần kia. Khi một phần có nhiều subcases, chỉ gộp nếu đề **nói rõ** population partition và cùng window. Không đưa PII, report thực, token hoặc production crash logs vào bài; không gọi số liệu giả là Android vitals/Apple MetricKit thực.

### 18.2. Phần A — Phân loại tín hiệu

Sáu hiện tượng ở sáu ca **độc lập**:

~~~text
A1: Android app closes from uncaught exception.
A2: Android UI stops responding; OS reports ANR.
A3: iPad freezes for several seconds but stays alive.
A4: Sync POST times out; backend may have committed.
A5: Account B can see A's R-101 without any app crash.
A6: iOS app terminated under memory pressure; no Swift exception found.
~~~

Hãy phân loại fatal/ANR/hang/unknown remote outcome/privacy incident/system termination và xác định nguồn evidence hợp lý. Trường hợp nào có thể nghiêm trọng dù dashboard crash-free đẹp?

### 18.3. Phần B — Event, session và user không cùng mẫu số

Một tập độc lập, cùng app build/cửa sổ, có:

~~~text
Distinct observed eligible users: 240.
Distinct crash-affected users: 36.
Observed eligible sessions: 1,600.
Distinct crash-affected sessions: 48.
Fatal crash events: 100.
Collection assumed complete for this exercise.
~~~

Tính `affected-user rate`, `affected-session rate`, `fatal events per 1,000 sessions`. Giải thích vì sao không gọi cả ba là “crash rate 100/240”.

### 18.4. Phần C — Top event count và nguy cơ theo model

Trong cùng window/metric, mỗi user chỉ thuộc đúng một model group:

| Model group | Observed users | Users có fatal crash |
| --- | ---: | ---: |
| M-POPULAR | 3.000 | 30 |
| M-RARE | 200 | 24 |

Tính rate từng nhóm, relative risk `M-RARE / M-POPULAR`, chênh tuyệt đối theo **điểm phần trăm**. Model nào có count nhiều hơn, model nào có tỷ lệ cao hơn? Tại sao chưa thể kết luận phần cứng là nguyên nhân?

### 18.5. Phần D — iPad và iPhone cùng nguồn iOS

Một nguồn telemetry iOS nhất quán, cửa sổ như nhau:

~~~text
iPhone I1: 5,000 observed users, 25 crash-affected users.
iPad   I1:   500 observed users, 30 crash-affected users.
~~~

Tính hai rates, relative risk, absolute difference. Đề xuất hai thử nghiệm native iPad để tách `size class/multitasking` với lỗi OS chung; không được suy tất cả iPad đều gặp lỗi.

### 18.6. Phần E — Hai bản và Simpson's paradox

Fixture E là **dữ liệu độc lập**, cùng định nghĩa user affected:

| Build | Risk tier | Observed users | Affected users |
| --- | --- | ---: | ---: |
| A0 | LOW-RISK | 8.000 | 80 |
| A0 | HIGH-RISK | 2.000 | 200 |
| A1 | LOW-RISK | 2.000 | 16 |
| A1 | HIGH-RISK | 8.000 | 720 |

Tính rates theo bốn rows, aggregate rates của A0/A1 và standardized rates nếu hai risk tiers cùng trọng số **50/50 giả định**. Phân biệt association và causal inference; cho biết cần check gì trước khi khẳng định A1 tốt hơn.

### 18.7. Phần F — Thiếu kết quả

Một batch `200` eligible attempts:

~~~text
Confirmed failures: 10.
Confirmed successes: 150.
Outcome unknown because telemetry/receipt missing: 40.
All attempts unique; the 3 states are mutually exclusive.
~~~

Tính tỷ lệ failures trong **tổng attempts tối thiểu/tối đa**, tỷ lệ failure **trong 160 known outcomes**, percentage unknown. Có được báo chính thức failure rate là 5% mà bỏ qua 40 unknown?

### 18.8. Phần G — Error budget sau release

Một service-level mục tiêu giả:

~~~text
Eligible sync attempts over 7-day window: 20,000.
Target confirmed success: >= 99.5%.
Confirmed failed attempts: 130.
Unknown outcomes: 0 (fixture only).
~~~

Tính failure budget cho phép, observed failure/success %, phần trăm budget đã dùng và số failure vượt budget. Đây có phải threshold Apple/Google chính thức không?

### 18.9. Phần H — Event time khác ingestion time

Một client Android A1 gặp crash lúc **09:00 UTC ngày 02/01/2030**, chỉ gửi diagnostic lúc **12:00 UTC**, sau khi đã update lên A2 lúc **10:00 UTC**. Dashboard join event với `current installed build` tại 12:00. Hãy xác định lỗi attribution, cách sửa query/source và tại sao delay có thể làm chart A2 trông xấu dù code không gây crash đó.

### 18.10. Phần I — Flag assignment, exposure và activation

Một feature ảnh trên Android:

~~~text
Flag ON assigned users: 600.
Flag ON actual exposed users: 400.
Flag ON photo-attach attempts: 200, failed attempts: 24.
Flag OFF photo-attach attempts: 250, failed attempts: 5.
No proof the ON/OFF OS/device populations are balanced.
~~~

Tính failure per **photo-attach attempt** ON/OFF, relative risk, absolute difference. Có được dùng `24/600` làm photo-attach failure rate không? Có được khẳng định flag gây crash không? Cần thêm hai nguồn evidence nào?

### 18.11. Phần J — Retry và quyền tài khoản

Fixture J độc lập:

~~~text
Account A owns D-17 and OP-17 in workspace W-1.
Client retries OP-17 four times after network errors.
Backend idempotency ledger returns one logical report effect.
A logs out; B logs in and opens R-202.
Late A worker is awakened while B session is active.
~~~

Tính attempts vs logical operations/effects. Nêu cách monitor duplicate business effects và hành vi đúng của worker A; tại sao `B token` không được dùng gửi `OP-17`?

### 18.12. Phần K — Bảo mật log và mẫu nhỏ

Một exception record chứa `user.email`, `Authorization: Bearer ...`, exact GPS và tên khách hàng trong URL, rồi được chia sẻ trong dashboard team. Cùng dashboard có nhóm `rare device + region + tenant tier` chỉ đúng một nhân viên. Hãy xác định rủi ro, hành động containment, cách thay labels và quyền truy cập để tiếp tục RCA mà không mở rộng lộ dữ liệu.

### 18.13. Phần L — Rollout 10% không bằng 10% đã cài

Scenario L:

~~~text
Target production staged rollout: 10% of eligible population.
Observed active installed A1 users: 1,000.
Distinct A1 users with fatal crash in the window: 50.
Underlying total eligible population size: UNKNOWN.
Some A1 users remain installed after rollout is halted.
~~~

Tính `50/1000` và cho biết có thể suy `10% installed` từ target rollout không. Nếu lỗi gắn P1 và cohort high-risk, thiết kế bước halt/forward-fix/support và theo dõi old installed exposure.

### 18.14. Phần M — Hội đồng release trước dữ liệu mâu thuẫn

Một tập dữ liệu **độc lập**:

~~~text
A1 has 99.9% crash-free sessions (valid aggregate metric).
An offline-upgrade test cohort has 8 users with old local drafts.
Two of eight users lose unsynced D-17 after migration.
No verified backup or server receipt exists for lost drafts.
Rollout expansion is scheduled for tomorrow.
No approved remediation yet.
~~~

Tính tỷ lệ affected users **trong đúng test cohort 8 người**; xác định severity/GO-NO-GO và cách bảo vệ dữ liệu; có được suy 25% của toàn bộ production users sẽ mất draft không? Hãy điền mẫu quyết định:

~~~text
Incident ID, build, timestamp and data source:
Affected workflow and cohort:
Numerator / denominator / rate / scope limits:
Crash signal and missing business signal:
Containment, reproduction and reversible fix:
Owner and next evidence:
Decision GO / LIMITED GO / NO-GO:
~~~

## 19. Đáp án tự đối chiếu A–M: số học, lập luận và giới hạn bằng chứng

### 19.1. Đáp án A — Đúng loại signal

| Ca | Phân loại | Nguồn evidence ưu tiên |
| --- | --- | --- |
| A1 | Android fatal crash | Android vitals/Crashlytics + symbolicated exception |
| A2 | Android ANR | OS ANR traces/Android vitals, main-thread reproduction |
| A3 | iOS UI hang | MetricKit/Xcode diagnostics/Instruments + replay |
| A4 | Unknown remote outcome | Backend idempotency ledger/receipt, client op state |
| A5 | Privacy/ACL violation | Restricted security audit, session ownership, backend ACL tests |
| A6 | Suspected system memory termination | iOS OS/MetricKit termination signals, memory profiler |

`A4` và `A5` có thể cực kỳ nghiêm trọng dù app không crash. Không kết luận A6 là jetsam chắc chắn khi thiếu OS evidence.

### 19.2. Đáp án B — Ba metric khác nhau

~~~text
Affected-user rate = 36 / 240 = 15.00%.
Affected-session rate = 48 / 1,600 = 3.00%.
Fatal events per 1,000 sessions = 100 / 1,600 * 1,000 = 62.5.
~~~

`100/240≈41,67` là **events per user ×100** nếu dùng, không phải 41,67% crash-affected users. Có thể nhiều events cùng user/session. Số 15%, 3% và 62,5 events/1.000 sessions trả lời ba câu hỏi khác nhau; không thay tên metric tùy ý.

### 19.3. Đáp án C — Count không phải risk

`M-POPULAR: 30/3000=1,00%`; `M-RARE:24/200=12,00%`. Relative risk quan sát `12/1=12`, chênh tuyệt đối **11 điểm phần trăm**. Popular có **30 vs 24 affected users** nên count nhiều hơn, nhưng Rare có tỷ lệ cao hơn. Mẫu `M-RARE=200` nhỏ hơn và có thể khác OS/feature/exposure; hãy kiểm cùng build, usage, RAM, network, issue fingerprint và reproduction để xem phần cứng/driver có liên quan không. Không quy kết model chỉ từ tỷ lệ.

### 19.4. Đáp án D — Trong cùng nguồn iOS

`iPhone=25/5000=0,50%`; `iPad=30/500=6,00%`, relative risk `6/0,5=12`, chênh tuyệt đối **5,50 điểm phần trăm**. Tái hiện trên iPad ở **split view/Stage Manager size class** và trên iPad **full screen/landscape** cùng I1 build; thêm đối chứng iPhone nếu cần. Kiểm dSYM/OS version, không kết luận mọi iPad đều lỗi hoặc lỗi do hệ điều hành khi chưa phân tầng hardware.

### 19.5. Đáp án E — Simpson's paradox có số cụ thể

| Build/risk | Phép tính | Tỷ lệ |
| --- | --- | --- |
| A0 LOW | 80/8000 | **1,00%** |
| A0 HIGH | 200/2000 | **10,00%** |
| A1 LOW | 16/2000 | **0,80%** |
| A1 HIGH | 720/8000 | **9,00%** |
| A0 toàn mẫu | 280/10000 | **2,80%** |
| A1 toàn mẫu | 736/10000 | **7,36%** |

**Aggregate A1 cao hơn A0 4,56 điểm phần trăm** vì tỉ trọng HIGH-RISK tăng từ 20% lên 80%. Với reference weights **50% LOW / 50% HIGH**:

~~~text
Standardized A0 = 0.5*1.00 + 0.5*10.00 = 5.50%.
Standardized A1 = 0.5*0.80 + 0.5*9.00  = 4.90%.
Difference = -0.60 percentage points under this assumed reference mix.
~~~

A1 thấp hơn trong từng stratum và ở mix chuẩn hóa này, **nhưng chưa có bằng chứng causal**. Kiểm cùng issue type, source, exposure, OS/model within tiers, feature activation, backend/flag changes, time windows, confidence/repro và distribution weights phù hợp production. Không lựa weights sau khi xem kết quả để chọn câu chuyện có lợi.

### 19.6. Đáp án F — Khoảng có thể xảy ra khi outcome thiếu

~~~text
Known outcomes = 10 failures + 150 successes = 160.
Confirmed failure / all attempts = 10 / 200 = 5.00% (lower bound).
Worst case: (10 + 40) / 200 = 25.00% (upper bound).
Failure / known outcomes = 10 / 160 = 6.25%.
Unknown share = 40 / 200 = 20.00%.
~~~

`5%` không được gọi là **observed true total failure rate** nếu 20% unknown và unknown có thể fail. Báo khoảng 5–25% theo giả định, hoặc 6,25% among known **kèm coverage/selection caveat**; điều tra telemetry loss/server receipts trước release decision.

### 19.7. Đáp án G — Error budget bị vượt

~~~text
Target failed fraction = 100% - 99.5% = 0.5%.
Allowed failures = 20,000 * 0.005 = 100.
Observed failure rate = 130 / 20,000 = 0.65%.
Observed success rate = 99.35%.
Error budget consumed = 130 / 100 * 100 = 130%.
Exceeded allowance by 30 failed attempts.
~~~

Đây là **SLO nội bộ của fixture**, không phải ngưỡng chính thức từ Google Play hay Apple. Chỉ xem xét operations eligible và known outcomes theo định nghĩa; nếu iOS background tasks bị OS trì hoãn, không mặc định toàn bộ ops pending bị tính failure.

### 19.8. Đáp án H — Attribute theo thời điểm crash

Crash xảy ra lúc **09:00 UTC khi chạy A1**, build A2 chỉ được cài lúc 10:00, diagnostics upload lúc 12:00. Join `current installed build` lúc 12:00 gây **misattribution A1→A2**. Sửa bằng occurrence-time build trong crash event/payload hoặc trusted build attribution, `event_time` khác `ingestion_time`, temporal joins có lịch sử version. Nếu source không cho biết build xảy ra crash, gắn `UNKNOWN` và không giả A2 có lỗi. Theo dõi late-arrival window khi so hotfix.

### 19.9. Đáp án I — Đúng denominator theo thao tác

`ON:24/200=12,00%`, `OFF:5/250=2,00%`; **relative risk = 6**, chênh tuyệt đối **10 điểm phần trăm** theo attempted photo attachment. `24/600=4%` dùng ON assigned **users** làm mẫu số cho failed **attempts** là sai đơn vị, cũng bỏ qua 400 actually exposed/200 attempts. Chưa thể gọi flag là root cause vì ON/OFF có thể khác OS/RAM/ảnh size. Cần at least: (1) actual event-time config/exposure + OS/device/size stratification; (2) reproducible synthetic image test trên same device/build ON vs OFF với matched stack/memory signals. Randomized/controlled comparison nếu thích hợp giúp tăng confidence.

### 19.10. Đáp án J — Retry không đồng nghĩa duplicate effect

Có **4 network attempts** cho **1 unique operation `OP-17`** và **1 logical business effect**, nên **0 duplicate business effects** theo fixture. Backend ledger phải trả consistent receipt, client giữ same op ID cho retry, không tạo report lần mới chỉ vì timeout. Khi B login, worker A bị hoãn/ủy quyền lại theo owner/session generation; **không dùng B token** vì B thuộc workspace khác và không có quyền R-101. Giám sát violations bằng restricted security events, không log report content hoặc token.

### 19.11. Đáp án K — Contain secret leak trước báo cáo

Email, bearer token, precise GPS, customer name là sensitive data; chia sẻ trong dashboard tạo leak/privacy incident. Giới hạn quyền, xóa/hạn chế copy theo response policy, revoke token bị lộ, phân tích exposure, thay instrumentation bằng coarse `device_tier/os_major/issue_fingerprint` và operation ref chỉ trong restricted trace; không coi hash email đơn giản là anonymous. Nhóm chỉ một nhân viên phải **suppress/coarsen public report** để tránh inference, trong khi đội incident được quyền có thể giữ evidence tối thiểu theo retention/audit.

### 19.12. Đáp án L — Rollout target khác actual impact

\(50/1000\times100=\) **5,00% affected users trong observed A1 active installs** theo fixture. Target `10%` chỉ là fraction configuration, không biết total eligible population và actual installer behavior nên **không** suy chính xác bao nhiêu devices đã cài. Nếu P1 cao trên supported device cohort, halt expansion theo quyền/store state, giữ draft/pending data, triage/hotfix A2 cao hơn, validate cùng OS/RAM, monitor users vẫn dùng A1 và thông báo support; halt không tự downgrade devices.

### 19.13. Đáp án M — Critical business failure vượt crash-free chart

\(2/8\times100=\) **25% trong đúng test cohort** có nháp cũ, không phải 25% toàn production. Nháp chưa có backup/receipt bị mất có thể là **P0 data-loss incident** theo rubric bài này: **NO-GO mở rộng**, stop distribution, bảo tồn bằng chứng/device data còn lại, điều tra migration/rollback-safe fix, test trên old schema fixture và xây recovery/communication plan. `99,9%` crash-free sessions không chứng minh data correctness. Release dossier phải ghi `2/8, 25%, synthetic test cohort, not production prevalence`, owner, issue severity, retest criteria, NOT RUN production risk và phương án forward-fix/khôi phục.

### 19.14. Rubric chấm chất lượng phân tích

| Tiêu chí | Điều kiện đạt |
| --- | --- |
| Metric definitions | Đúng users/sessions/events/attempts, source/window |
| Segmentation | Đúng build, OS, RAM/device, flag activation và unknown |
| Math | Tính đúng tỷ lệ, relative risk, pp, Simpson standardized, error budget |
| Bias | Nêu selection/sampling/ingest delay, không suy nhân quả khi thiếu kiểm |
| Privacy | Không log token/email/raw reports, phân quyền small cohorts |
| Business correctness | Nháp/outbox, idempotency, ACL không bị che bởi crash-free |
| Decision | P0/P1 xử lý theo impact, có rollback/forward-fix ownership |
| Evidence | Actual/NOT RUN rõ, không gọi fixture là dữ liệu đã thực thi |

Một câu trả lời chỉ tìm “model có nhiều crash nhất” mà không có mẫu số, hoặc chỉ nói “tắt flag” mà không bảo toàn nháp, chưa đạt mục tiêu bài. Cần chỉ ra **quyết định nào có thể làm ngay và điều gì còn phải xác minh**.

## 20. Runbooks thực chiến: từ alert theo phân khúc đến phục hồi an toàn

### 20.1. Runbook A — Fatal crash spike trên Android low-RAM

~~~text
1. Identify affected app build and exact fatal issue fingerprint.
2. Verify source (Android vitals vs Crashlytics), metric unit/window.
3. Count distinct affected users and eligible observed users.
4. Segment Android API, OEM, RAM tier, ABI and image feature exposure.
5. Verify R8 mapping/native symbols for the candidate build.
6. Reproduce with approved synthetic high-resolution photo.
7. Compare same device/build with feature ON vs safe OFF path.
8. If severe, pause expansion and enable tested non-destructive fallback.
9. Release bounded decode fix after old-state and memory regression.
10. Monitor both new build and residual installed faulty build.
~~~

Đừng tự gọi crash là OOM nếu chưa có heap/termination/stack evidence. **Tắt photo upload** phải giữ lại ảnh/nháp pending, không xóa dữ liệu để làm đồ thị fatal xanh.

### 20.2. Runbook B — Android ANR tập trung trên một API/OEM

Kiểm Android vitals ANR definition, available traces, main-thread stack, binder/wait locks, disk/network I/O và service/broadcast lifecycle. Phân nhóm build/targetSdk/API/OEM/background state; reproduce device thật có power restrictions. Nếu một API behavior change gây hạn chế task, sửa scheduling/foreground UX hợp lệ thay vì vô điều kiện xin bỏ battery optimization. Khi fix, so cùng target OS/window/denominator.

### 20.3. Runbook C — iOS crash/hang sau đổi build

~~~text
1. Identify App Store vs TestFlight, app version/build and OS cohort.
2. Determine fatal crash vs hang vs jetsam/system termination.
3. Check event time, MetricKit/Organizer/SDK ingest delays.
4. Verify dSYM UUID and symbolication for exact binary.
5. Split iPhone vs iPad/size class and old vs new OS minors.
6. Reproduce with Instruments and synthetic inputs, including upgrade.
7. Contain without losing local drafts/Keychain/account isolation.
8. Fix and validate on affected iOS devices and old installed baseline.
9. Submit approved hotfix and watch already-installed cohorts.
~~~

Không tái tạo được trên Simulator **không** chứng minh không có lỗi real iPad/iPhone; quyền camera/media, app memory pressure, background budgets khác.

### 20.4. Runbook D — Outbox pending sau cập nhật phiên bản

Xác định pending nào **đúng vì offline/auth/OS scheduling** và pending nào **bất thường sau khi eligible**. Kiểm `OP-17`, stored draft `D-17 rev5`, migration, outbox scheduling, backend idempotency ledger và remote receipt. Khi response mất sau server commit, retry cùng op ID; không tạo business effect mới. Ghi metric `eligible_pending_age`, loại trừ offline expected và báo coverage. Không xóa outbox để làm pending count bằng 0.

### 20.5. Runbook E — Account A/B lẫn dữ liệu sau logout

Nếu A callback hiển thị report trên B UI, tạm dừng mở rộng/triage P0, kiểm session generation/owner checks, local cache partitions và backend ACL; hạn chế dữ liệu và revoke token bị lộ theo policy. Ghi event anonymized `owner_isolation_violation` trong restricted security pipeline, không đẩy account IDs/RAW reports vào crash dashboard. Kiểm fix bằng test A→logout→B với delayed callback và pending worker.

### 20.6. Runbook F — 403 spike sau security hardening

Trước khi rollback backend, phân biệt `403 expected deny` do ACL đúng với `403 unexpected deny` cho user hợp lệ. Chia by operation/role/account plan/endpoint; kiểm chính sách mới, token state, client UX và backend audit theo quyền. Nếu B cố xem A report và bị 403, **đừng mở quyền cho B chỉ để giảm error count**; sửa taxonomy và UX. Nếu user hợp lệ bị từ chối diện rộng, xử lý authorization regression.

### 20.7. Runbook G — Telemetry pipeline hụt mẫu

~~~text
1. Detect sudden crash/log volume drop without exposure drop.
2. Check SDK init, consent/collection configuration and network.
3. Compare Android vitals/Apple diagnostics/backend independent signals.
4. Inspect ingestion queue, processing lag, dedup and schema changes.
5. Mark affected dashboards MONITORING_DEGRADED/UNKNOWN.
6. Prevent risky rollout decisions based on misleading zero events.
7. Backfill with correct event-time/version attribution when permitted.
8. Document data gaps; do not infer success for missing population.
~~~

Không bật thu thập trái consent/policy để “bù coverage”; dùng nguồn hợp lệ và báo limitation.

### 20.8. Runbook H — Spike sau hai thay đổi đồng thời

Timeline Android A1/cfg42/backend S41 trùng nhau. Khoanh vùng bằng event-time configuration, cohort exposures, same-build flag ON/OFF và same-backend old/new app clients. Reproduce one factor at a time trên test backend/device; không điều chỉnh production flag bừa bãi. Nếu có P0 data-loss, containment an toàn trước điều tra causal đầy đủ.

### 20.9. Runbook I — Rollout halt nhưng metric còn xấu

Check số users vẫn chạy build lỗi, telemetry upload delay, cohort cài mới còn nhận phiên bản theo Store state, app caching/remote flags offline và backend compatibility. Hành động gồm **forward-fix build cao hơn, targeted safe feature mitigation, support messaging và installed-base monitoring**. Không hứa halt tự downgrade thiết bị hoặc đã hết rủi ro ngay.

### 20.10. Runbook J — Metrics chỉ có count, thiếu mẫu số

Không phát ngôn “model X xấu nhất” từ số event. Truy xuất eligible sessions/users hay attempts từ cùng source/window, phân biệt missing/unknown, xem collector sampling và so với exposure. Nếu không thể lập denominator hợp lệ, báo `COUNT_ONLY / RATE_UNAVAILABLE` và thiết kế instrumentation để sửa, không tự chia cho tổng tải App Store.

### 20.11. Runbook K — Cross-platform rate mâu thuẫn

Ghi Android metric là `user-perceived crash rate` theo Google Play hay Crashlytics `crash-free sessions`; iOS metric là `MetricKit diagnostics`, Xcode Organizer hay một SDK session rate. Đối chiếu population, units, event definition, consent, time delay. Nếu không thể tương thích, **trình bày hai platform riêng** và so common business SLI từ server khi hợp lệ. Không tạo một tỷ lệ chuẩn hóa giả bằng cách đổi label.

### 20.12. Runbook L — Lộ PII/secret trong crash telemetry

Ngay khi phát hiện, hạn chế quyền dashboard/export, ngăn phát tán, revoke exposed tokens khi cần, phân loại ảnh hưởng/retention, sửa source `log()`/exception serialization/custom keys, kiểm third-party vendor data processing và re-review privacy declarations. Nếu cần forensic evidence, giữ bản tối thiểu trong restricted repository đúng policy; **không thêm dữ liệu thật vào Jira/Slack công khai để tái hiện**.

### 20.13. Runbook M — Một OS cohort nhỏ nhưng dữ liệu mất

Ví dụ 2/8 old-schema device users mất nháp sau upgrade: dù population rate không ước lượng được chính xác, sự kiện có thể là P0. Dừng rollout expansion, giữ app data/DB và old schema fixtures, tìm migration fault, bảo toàn receipt/backup state và hỗ trợ người dùng. Không giảm severity vì Android vitals đang xanh; không đề nghị uninstall/clear storage để “làm sạch test”.

### 20.14. Runbook N — Regression sau hotfix

Đối chiếu exact build `A2` với `A1` và A0 baseline **trên cùng device/OS/flag/exposure**; kiểm issue fingerprint biến mất, không sinh issue mới, pending drafts/attachments vẫn intact. Không dừng quan sát A1 vì còn users cài; ghi release/flag timeline và data maturity window. Nếu A2 vẫn lỗi, cần hypothesis mới thay vì tự kết luận fix đã đạt vì số event ít trong 30 phút.

### 20.15. Runbook O — Performance tail latency tăng

Kiểm p95/p99 với sample count/method, phân nhóm Android low-memory vs iOS iPad, foreground/background, network/server latency và image size tier. Tách long-tail của một device group khỏi aggregate; remeasure on-device Instruments/Android Studio profiler. Không gọi network p99 = app startup p99 hoặc ghép distributions khác nhau thành một percentile chung.

### 20.16. Mẫu postmortem không phỏng đoán

~~~text
Incident ID / UTC event start / detection time:
Users/sessions/operations affected and denominator definition:
Platform/build/channel/device/OS/config cohorts:
Detection source and missingness/ingestion-lag caveat:
User impact (crash, data loss, privacy, support load):
Confirmed root cause vs competing/unverified hypotheses:
Containment, why chosen, data-preservation verification:
Fix build/server deployment/flag version:
Matched-cohort before/after evidence and confidence limits:
Residual installed base and follow-up monitoring owner:
Systemic prevention (tests, alerts, review, rollback design):
Communication and closure approval:
~~~

Đừng ghi “lỗi do Android 15” khi không có regression test và chứng cứ API behavior; cũng đừng viết “không có impact” chỉ vì chưa nhận ticket. Nếu exact count không biết, ghi `UNKNOWN/PENDING_INVESTIGATION` với kế hoạch thu thập hợp lệ.

## 21. Checklist nghiệm thu giám sát theo phân khúc và phản ứng sau phát hành

### 21.1. Checklist định nghĩa metric và đối tượng

- [ ] Mỗi signal có tên, ngữ nghĩa, platform/source, error class và owner.
- [ ] Crash/ANR/hang/OOM/nonfatal logic/API failures được phân loại riêng.
- [ ] Tử số là **events, distinct users, sessions hay attempts** đúng câu hỏi.
- [ ] Mẫu số từ **cùng nguồn/population/window/eligibility** khi tính tỷ lệ.
- [ ] Không chia fatal event count cho distinct user rồi gọi crash-affected user%.
- [ ] Dùng event occurrence UTC và lưu ingestion delay/cutoff.
- [ ] Unknown/missing outcomes không tự chuyển thành success.
- [ ] Có sampling/consent/source coverage note cho cohort phân tích.
- [ ] Query/definition versioned, tương thích với dashboard alert.
- [ ] Từng số công bố có numerator, denominator và absolute count.

### 21.2. Checklist Android

- [ ] Play/Android vitals population và user-perceived metric đúng nghĩa.
- [ ] Crashlytics/custom SDK population/consent/source không gộp với Android vitals.
- [ ] `versionCode`, release track, `targetSdk`, Android API và OS major tách biệt.
- [ ] Model/OEM/RAM/ABI/GPU/storage và permission/network được bucket có policy.
- [ ] Java/Kotlin R8 mapping và NDK symbols đúng artifact.
- [ ] ANR main-thread/binder/disk/network evidence, không chỉ exception.
- [ ] Low-memory image decoding có test device/heap và synthetic high-res photo.
- [ ] WorkManager/Doze/OEM background constraints được ghi đúng.
- [ ] Fresh install và in-place upgrade từ DB schema cũ đều có coverage.
- [ ] Không coi Play internal/closed testers đại diện toàn production.

### 21.3. Checklist iOS/iPadOS

- [ ] App Store/TestFlight, version/build và iOS minor được phân tách.
- [ ] iPhone/iPad family, size classes/multitasking và memory pressure có scope.
- [ ] Xcode Organizer/MetricKit/SDK source và latency được chú thích.
- [ ] dSYM UUID/symbolication đúng binary, không dùng mapping bản khác.
- [ ] Crash/hang/jetsam/system termination không gộp vô cớ.
- [ ] BGTaskScheduler time uncertainty và foreground/power conditions rõ.
- [ ] PhotosPicker/attachment, login/session và Core Data migration có test.
- [ ] Không gọi MetricKit callback time là time crash occurrence.
- [ ] TestFlight external sample bias không bị gộp mù với App Store users.
- [ ] Không lấy một iPhone PASS thay cho iPad supported cohort.

### 21.4. Checklist release/config attribution

- [ ] Artifact build identity gắn tại thời điểm event, không join current build.
- [ ] App, backend, schema, SDK và remote config deploy timeline riêng.
- [ ] `assigned/exposed/activated` feature flag rõ ràng.
- [ ] Flags ON/OFF được so trong cohorts hardware/OS phù hợp.
- [ ] Rollout target fraction không bị nhầm actual installed exposure.
- [ ] Old faulty build users vẫn được theo dõi sau halt/forward-fix.
- [ ] A/B assignment timestamp, app offline config staleness và missing flags được ghi.
- [ ] Cắt phân khúc quá nhỏ bị xử lý sampling/privacy phù hợp.

### 21.5. Checklist phân tích tỷ lệ và sai lệch

- [ ] Tính affected users/sessions/attempts trên tập **eligible** và cùng window.
- [ ] Relative risk và absolute percentage-point difference được tách.
- [ ] Simpson/composition effects được kiểm trước khi kết luận build tốt/xấu.
- [ ] Reference weights cho standardization được công bố, không tùy tiện chọn sau.
- [ ] Sample size, confidence/censoring/missingness được xem xét.
- [ ] Không biến correlation thành causation khi không có repro/control.
- [ ] Không cherry-pick từ hàng trăm model/flag slices không có xác minh.
- [ ] Tương quan latency p95/p99 có method/sample count và cohort.
- [ ] Metrics giữa Android/iOS chỉ so khi cùng definition/population thật.
- [ ] Nhóm overlap không bị cộng distinct counts để thành tổng.

### 21.6. Checklist SQL/pipeline

- [ ] Event transport retry dedup bằng event ID có scope.
- [ ] Operation ID riêng cho idempotent backend, không làm label public.
- [ ] Session/user pseudonyms có lifecycle, privacy, cross-account guard.
- [ ] Event timestamp và ingestion timestamp tách biệt.
- [ ] Data backfill không chuyển lỗi A1 sang build A2 đã cài sau đó.
- [ ] Eligibility window, sessions xuyên midnight và unknown sources xử lý có chủ đích.
- [ ] `COUNT(DISTINCT ...)` không giả chính xác nếu upstream sampling/sketch.
- [ ] Invalid dimensions/UNKNOWN giữ và báo tỷ lệ.
- [ ] High-cardinality labels không làm nổ time-series/cost/rò PII.
- [ ] Query revision/sources/owners có provenance.

### 21.7. Checklist tính đúng nghiệp vụ offline

- [ ] Local `D-17` durable sau process death và app update.
- [ ] `OP-17 PENDING` không biến mất trước verified server receipt.
- [ ] Timeout response unknown được reconcile với **same operation ID**.
- [ ] Backend idempotency bảo đảm không có duplicate business effects.
- [ ] Offline pending hợp lệ không bị đếm service failure do không có mạng.
- [ ] iOS BackgroundTasks/Android WorkManager không bị gắn deadline giả.
- [ ] Account B không thấy data A hoặc dùng B token cho A outbox.
- [ ] 401/403/409 có taxonomy/UX đúng, không tính mọi 403 là backend outage.
- [ ] Kill switch bảo toàn pending draft/file và có read-only/fallback mode.
- [ ] Migration test dùng old installed baseline/schema, không chỉ fresh install.

### 21.8. Checklist quyền riêng tư và tiếp cận thông tin

- [ ] Privacy policy/Data safety/App Privacy/SDK data handling được kiểm khi thêm telemetry.
- [ ] Không log email, full GPS, access tokens, cookies, photos, report contents.
- [ ] Nếu stack/error message có raw input, có sanitize/scrub/redaction.
- [ ] Remote flag segmentation không tiết lộ tenant/customer identity.
- [ ] Dashboard L1 coarse, L2 aggregate, L3 restricted diagnostics.
- [ ] Rare small cohorts có suppression/coarsening trên báo cáo share rộng.
- [ ] Pseudonymous identifiers vẫn được quản lý như dữ liệu có khả năng liên kết.
- [ ] Có retention/deletion/access audit và vendor handling/region phù hợp.
- [ ] On-call chỉ được truy xuất customer-level traces khi có lý do/quyền.
- [ ] Lộ secret trong telemetry kích hoạt incident/revocation, không chờ deploy sau.

### 21.9. Checklist alerts và rollout

- [ ] Có owner/on-call, severity và runbook cho mỗi alert.
- [ ] Multi-window thresholds có minimum exposure và nguồn metric rõ.
- [ ] P0 data/privacy loss kích hoạt containment không phụ thuộc statistical n.
- [ ] Error budget/SLO định nghĩa eligibility, outcome deadline và window.
- [ ] Không auto rollback/downversion binary khi Store/OS không hỗ trợ.
- [ ] Halt rollout không tự xem là gỡ installed users.
- [ ] Feature kill switch được test giữ offline draft, không tạo incident mới.
- [ ] A2 fix được kiểm đúng affected device/OS/flag/upgrade cohort.
- [ ] Backfilled diagnostics và event lag được xét trước đóng incident.
- [ ] Support/communication giúp người dùng giữ dữ liệu chưa đồng bộ.

### 21.10. Checklist QA kết luận root cause

- [ ] Hypothesis có test phản bác, không chỉ suy từ correlation.
- [ ] Release/OS/config/backend timeline được chốt với UTC timestamps.
- [ ] Stack symbolication/memory/ANR traces đúng build.
- [ ] Có synthetic reproduction trên affected hardware/OS khi khả thi.
- [ ] So reproduction control cùng device/OS khác flag hoặc khác build.
- [ ] Có business invariant tests trước và sau mitigation.
- [ ] Điều chưa kiểm được phân loại `UNKNOWN`, không suy “đã sửa hết”.
- [ ] Incident report nêu affected actual counts, denominators và privacy impact.
- [ ] Owners cho long-term prevention, metrics/schema tests và installed-base support.
- [ ] Không đưa raw production PII vào postmortem public.

### 21.11. Checklist chương trình kiểm thử PM01–PM80

- [ ] Mỗi mã PM01–PM80 có Expected riêng; tình huống độc lập được reset.
- [ ] Số liệu fixture không bị copy thành số liệu production.
- [ ] Actual/Status `PASS/FAIL/NOT RUN/N/A` có evidence và thời điểm.
- [ ] Test Android vitals cần actual Play source; MetricKit cần actual iOS evidence.
- [ ] SQL skeleton được kiểm trên schema thật trước khi công bố dashboard.
- [ ] Test privacy/authorization có môi trường riêng và kiểm server.
- [ ] Gate còn NOT RUN/UNKNOWN không được biến thành GO mặc định.
- [ ] Decision record có `release owner`, approver, severity và follow-up.

### 21.12. Tám câu hỏi cần có trước khi phát hotfix

1. **Lỗi gì:** Fatal, ANR, hang, OOM hay sai nghiệp vụ không crash?
2. **Bản nào:** Artifact/build/channel/feature config và backend nào đang gây lỗi?
3. **Ai chịu ảnh hưởng:** Segment thiết bị/OS/account/feature nào, bao nhiêu người thực bị ảnh hưởng?
4. **Mẫu số nào:** Eligible users, sessions hay attempts, với event-time window nào?
5. **Dữ liệu thiếu bao nhiêu:** Có sampling, source delay hoặc cohort UNKNOWN nào không?
6. **Cơ chế nào:** Đã xác minh stack/ledger/repro hay chỉ thấy correlation?
7. **Khắc phục có an toàn không:** Có giữ nháp/outbox, quyền session, subscription/ACL đúng không?
8. **Nếu hotfix vẫn lỗi:** Có monitor users còn A1, halt/communication và forward-fix plan không?

**Checklist là kế hoạch kiểm soát**, không phải evidence runbook đã được thực hiện. Khi chưa có actual verification ở môi trường phù hợp, ghi `NOT RUN` chứ không đánh PASS chỉ vì hướng dẫn có đầy đủ các mục.

## 22. Tài liệu chính thức, cây quyết định và kết luận

### 22.1. Android performance, vitals và Crashlytics

- [Android Developers — Android vitals](https://developer.android.com/topic/performance/vitals): nguồn tham khảo cơ chế chất lượng ứng dụng Android, các chỉ số và hướng chẩn đoán.
- [Android Developers — Diagnose ANRs](https://developer.android.com/topic/performance/vitals/anr): giới hạn main thread, ANR traces, cách tái hiện và xử lý.
- [Android Developers — Android Studio Profilers](https://developer.android.com/studio/profile): CPU/memory/network performance profiling trên thiết bị.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền, điều kiện lịch chạy và giới hạn scheduler.
- [Firebase — Crashlytics](https://firebase.google.com/docs/crashlytics): crash reporting/grouping, mapping và tích hợp ứng dụng.
- [Firebase — Customize Crashlytics crash reports](https://firebase.google.com/docs/crashlytics/customize-crash-reports): custom keys, breadcrumbs và các cơ chế tùy chỉnh phù hợp SDK.
- [Android Developers — App quality](https://developer.android.com/quality): hướng dẫn về chất lượng, khả dụng và thiết bị.

**Lưu ý:** Android vitals có thể có ngưỡng chất lượng/định nghĩa chính thức thay đổi; thông tin cần được **đọc từ dashboard/tài liệu đang áp dụng cho app**, không suy từ tỷ lệ fixture hoặc copy thresholds trong bài này. `Crashlytics.recordException` ghi non-fatal đã bắt, không phải Android OS fatal crash.

### 22.2. Apple diagnostics, MetricKit, Instruments

- [Apple Developer — MetricKit](https://developer.apple.com/documentation/metrickit): metrics/diagnostics do iOS cung cấp, cơ chế subscriber và nguồn dữ liệu.
- [Apple Developer — MXMetricManager](https://developer.apple.com/documentation/metrickit/mxmetricmanager): subscription/lifecycle và cách metric payload được phân phối.
- [Apple Developer — Xcode](https://developer.apple.com/documentation/xcode): organizer, diagnostics, crash symbolication, debug và performance analysis.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): CPU/memory/hangs/performance investigations trên thiết bị.
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks): system scheduling và giới hạn execution cho tác vụ nền.
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata): dữ liệu local/migration và lỗi có thể phát sinh qua app upgrades.
- [Apple Developer — App Store Connect](https://developer.apple.com/help/app-store-connect/): phân phối, TestFlight/App Store versions, analytics và trạng thái release theo tài khoản.

**Lưu ý:** MetricKit là một nguồn quan sát theo điều kiện và scheduling của iOS; không có SLA realtime cho mỗi crash trong mọi phiên bản iOS. Khi phân tích iPad/iPhone phải dùng đúng dSYM/build và OS cohort có actual evidence.

### 22.3. Phương pháp quan sát, reliability và quyền riêng tư

- [OpenTelemetry — Documentation](https://opentelemetry.io/docs/): khái niệm traces/metrics/logs, context và instrumentation.
- [Google SRE — Service Level Objectives](https://sre.google/sre-book/service-level-objectives/): định nghĩa SLI/SLO, risk/error budget và cách tránh nhầm metric.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): trace context propagation, có giới hạn bảo mật và privacy khi triển khai.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security requirements cho storage/auth/network/privacy.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): mobile security testing guidance.
- [NIST Privacy Framework](https://www.nist.gov/privacy-framework): governance/privacy risk management cho dữ liệu/quan sát.

Các nguồn này hỗ trợ thiết kế, **không phải chứng nhận** FieldNotes đạt SLO hay privacy compliance. Khi triển khai thật, đánh giá version SDK, OS, region và nghĩa vụ tổ chức hiện hành cùng owners.

### 22.4. Cây quyết định phân tích lỗi

~~~text
An alert appears:
  |
  +-- Is it a security/data-loss or wrong-entitlement incident?
  |      -> Contain immediately, preserve evidence, verify ACL/ledger.
  |
  +-- Is it fatal crash, Android ANR, iOS hang or system termination?
  |      -> Identify source, symbols, build and issue signature.
  |      -> Segment device/OS/RAM/ABI and feature state.
  |
  +-- Is it sync/API business failure without a crash?
  |      -> Check offline eligibility, auth, receipt and idempotency.
  |
  +-- Is the observed rate unexpectedly different?
  |      -> Verify numerator/denominator/time/source/sampling.
  |      -> Check unknown outcomes and Simpson/composition bias.
  |
  +-- Is telemetry missing or delayed?
         -> Mark monitoring degraded, use independent evidence.

Then:
  -> match release/flag/backend timeline
  -> reproduce with synthetic controlled fixture
  -> apply authorized safe containment/forward-fix
  -> verify same high-risk cohort and business invariants
  -> monitor residual installed users and document RCA.
~~~

### 22.5. Mười sáu hiểu lầm dễ gây sai quyết định

~~~text
"More crash events means a higher crash rate."             -> FALSE
"Fatal events / distinct users is always affected-user %."-> FALSE
"Android ANR is just a caught Kotlin exception."          -> FALSE
"iOS MetricKit always reports every crash immediately."  -> FALSE
"Crashlytics and Android vitals use the same population." -> FALSE
"Same Android API means the same hardware behavior."      -> FALSE
"Every iOS system process kill is a Swift fatal error."   -> FALSE
"App versionName is enough to identify a signed build."   -> FALSE
"A 10% rollout means exactly 10% of devices installed it."-> FALSE
"Current remote flag equals the flag at crash time."      -> FALSE
"A lower aggregate rate proves every cohort improved."    -> FALSE
"One rare-model crash proves a universal hardware bug."   -> FALSE
"No SDK crash event means no data loss or privacy leak."   -> FALSE
"All pending offline operations mean the backend failed." -> FALSE
"Hashing an email always makes it anonymous."             -> FALSE
"Stopping rollout downgrades already-installed devices."  -> FALSE
~~~

Mỗi hiểu lầm đánh đồng **đơn vị đếm, population, thời điểm, nguyên nhân hoặc mức tác động**. Khi dashboard có kết quả bất thường, hỏi “định nghĩa/scope nào đã đổi?” trước khi chỉ tìm lỗi trong code.

### 22.6. Mẫu bản tin chất lượng sau phát hành

~~~text
Release health report ID:
As-of timestamp and event-time window (UTC):
Platform/build/channel, backend/flag versions:
Eligible installed exposure by cohort:
Crash users/sessions, Android ANR and iOS hangs:
Critical business invariants (draft, receipt, ACL):
Top affected OS/device/ABI/RAM/feature cohorts:
Numerators/denominators and source per metric:
Missingness, consent/sampling/ingestion lag:
Compared baseline with matching definitions:
Hypotheses, reproduced evidence and symbolication:
Severity/ongoing incidents and installed users still exposed:
Mitigation/hotfix state and safe-data checks:
GO / LIMITED GO / NO-GO / HALT recommendation:
Approvers, support/communication and next review:
~~~

Một bản tin tốt **không xếp hạng model chỉ theo số event**. Nó cho biết group nào có tỷ lệ cao, group nào đang thiếu dữ liệu, liệu lỗi có ảnh hưởng quyền/dữ liệu hay không, và bước xử lý an toàn đã được xác minh.

### 22.7. Giới hạn của bài học

1. Tài liệu được **viết kỹ thuật**; không có Android vitals/Crashlytics/MetricKit/Apple Console thực được đọc, không chạy SQL, Kotlin, Swift, Gradle, Xcode hoặc instrumentation trên thiết bị.
2. Dataset `PM01–PM80`, `A0/A1/A2`, `I0/I1`, `S41`, `cfg42`, `A/W-1`, `D-17`, `OP-17`, `REC-17` đều là **fixture tổng hợp**. Các số tỷ lệ và phép chuẩn hóa là bài toán học, không phải giá trị sản phẩm thật.
3. Thresholds `SLO=99,5%`, severity P0–P3, RAM tier hay metric windows là **chính sách ví dụ nội bộ**, không đại diện yêu cầu chính thức của Google/Apple.
4. Sources/metrics của từng nền tảng khác nhau nên không được lấy con số cùng tên nhưng khác population làm comparison trực tiếp.
5. **STEP 4** kết thúc khi Markdown được ghi/readback và YAML được cập nhật theo quy trình worker; **STEP 6 academic/content QA** là bước độc lập, không được ngầm coi đã hoàn thành.

### 22.8. Tóm tắt theo vai trò vận hành

| Vai trò | Trách nhiệm |
| --- | --- |
| Mobile Android/iOS | Cài instrumentation an toàn, chuẩn hóa version/OS/device, tái hiện/hotfix |
| Backend/SRE | Operation receipts, ACL, idempotency, API reliability, server rollout |
| Data/analytics | Numerator/denominator, temporal joins, sampling bias, cohort standardization |
| Privacy/security | Data minimization, consent/vendor/retention, P0 incident response |
| QA/product | Device/OS matrix, business workflow invariants, severity và support impacts |
| Release manager | Rollout gates, halt/forward-fix approvals, installed-base monitoring và communication |

Nhóm nhỏ có thể kết hợp vai trò, nhưng phải xác định **chủ thể phê duyệt hành động** và người tiếp nhận alert. Một crash dashboard không thể thay cuộc diễn tập về dữ liệu offline/quyền backend.

### 22.9. Kết luận

**Phân tích lỗi theo thiết bị, hệ điều hành, cấu hình và phân khúc** là quá trình chuyển tín hiệu rời rạc thành **quyết định phát hành có bằng chứng**, chứ không phải xếp hạng số crash theo model. Trước tiên phải xác định loại lỗi và nguồn telemetry; sau đó gắn đúng bản build, OS/API, thiết bị/RAM/ABI, remote flags, backend deployment và hành trình người dùng tại *thời điểm sự kiện*. Tỷ lệ chỉ có nghĩa khi **tử số và mẫu số cùng đơn vị, cùng population và cùng window**; missing data, delayed ingestion, selection bias và Simpson's paradox có thể làm thay đổi hoặc đảo ngược kết luận.

Android vitals/Crashlytics, iOS MetricKit/Xcode và backend operation ledgers có vai trò khác nhau; không thể dùng một chỉ số crash-free để chứng minh an toàn của nháp offline, idempotency hay phân quyền workspace. Cần báo **số người bị ảnh hưởng, OS/device cohort, mức độ mất dữ liệu/quyền riêng tư, độ tin cậy của nguyên nhân và phạm vi còn chưa biết**. Khi có P0, an toàn dữ liệu và containment đi trước việc chờ một mẫu thống kê đẹp; với lỗi ít nghiêm trọng hơn, tránh phản ứng toàn cục từ một nhóm quá nhỏ chưa được tái hiện.

Ma trận **PM01–PM80**, bài tập **FieldNotes A–M**, SQL/dashboards, SLO và runbooks đưa ra một phương pháp thống nhất: `Observe → Validate denominator → Segment → Reproduce → Mitigate safely → Verify on same cohort → Monitor installed base`. Phân tích đúng không hứa không còn lỗi; nó giúp đội Android/iOS **phát hiện đúng người chịu ảnh hưởng, sửa đúng nguyên nhân và không gây thêm thiệt hại khi khắc phục**.
