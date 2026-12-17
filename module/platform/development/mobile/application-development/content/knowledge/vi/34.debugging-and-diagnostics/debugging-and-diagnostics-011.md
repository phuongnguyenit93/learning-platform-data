# Ghi log hữu ích mà không để lộ dữ liệu riêng tư

Log tốt giúp kỹ sư trả lời **điều gì đã xảy ra, ở bước nào, trong phiên bản nào và vì sao hành vi khác kỳ vọng**. Log xấu lại tạo ra một bản sao không được kiểm soát của mật khẩu, token, vị trí, ảnh, nội dung ghi chú, hồ sơ khách hàng hoặc dữ liệu thanh toán. Với ứng dụng di động, thông tin có thể đi qua **Logcat trên Android, unified logging trên iOS, crash reporting, bộ nhớ đệm offline, CI artifacts và các dịch vụ giám sát từ xa**. Một sự kiện chỉ cần được in vào log sink không an toàn là có thể lan sang nhiều bản sao và vượt ra ngoài quyền kiểm soát của ứng dụng.

Bài **“Ghi log hữu ích mà không để lộ dữ liệu riêng tư”** thuộc chương **Gỡ lỗi và chẩn đoán** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS, sử dụng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ offline, background work và cân nhắc giải pháp đa nền tảng. Trọng tâm không phải “in càng nhiều càng tốt”, mà là **thiết kế observability có cấu trúc, giới hạn dữ liệu, có thể kiểm thử và có cơ chế vận hành an toàn**.

Ví dụ xuyên suốt là ứng dụng giả định **FieldNotes**. Kỹ thuật viên **USER-A** thuộc **ORG-1** tạo phiếu **N-102** và tệp **ATT-7** khi offline; outbox lưu thao tác **UP-102-4**, worker đồng bộ khi có mạng. **USER-B** thuộc **ORG-2** không có quyền đọc N-102. Bài tập sử dụng **ID giả và tài khoản mô phỏng**, không phải dữ liệu cá nhân thực. Các mã ví dụ mang tính minh họa; cần đối chiếu SDK, deployment target, privacy policy và build configuration đang sử dụng trước khi dùng trong sản phẩm.

**Nguyên tắc bao trùm:** ghi **mã sự kiện, kết quả, trạng thái và chỉ số an toàn** cần thiết để tái hiện lỗi; **không** ghi nguyên văn dữ liệu người dùng, request/response bodies hoặc credentials. Bảo vệ phải bắt đầu **trước khi sự kiện được tạo**, chứ không dựa hoàn toàn vào xóa dữ liệu nhạy cảm sau khi log đã được gửi đi.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Mô tả đường đi của một log từ ứng dụng tới hệ điều hành, CI, crash SDK, backend và hệ thống lưu trữ.
2. Phân biệt **debug log, diagnostic event, metric, trace, security audit event** và dữ liệu nghiệp vụ.
3. Thiết lập **data classification** cho public-safe fields, metadata có thể liên kết, PII, secrets và highly sensitive content.
4. Thiết kế **allowlist event schema** có event code, status, error category, correlation ID, duration bucket và schema version.
5. Giải thích vì sao **denylist/regex redaction sau cùng** không đủ và vì sao hash không đồng nghĩa ẩn danh.
6. Áp dụng logging mức độ phù hợp: debug/info/warn/error/fault theo nền tảng, tránh log spam và alert fatigue.
7. Ghi log Android bằng **Logcat/Log API** một cách có kiểm soát, hạn chế debug-only, release-safe sinks và exceptions.
8. Ghi log iOS bằng **OSLog Logger**, dùng subsystem/category và privacy modifiers đúng cho interpolated values.
9. Ngăn lộ HTTP auth headers, URL query, deep links, cookie, request bodies và file paths khi instrument networking.
10. Thiết kế logging cho **offline saves, transactional outbox, WorkManager/BGTask, process death và retries** mà không ghi note body.
11. Nối client log và backend trace bằng **opaque IDs**, không gắn định danh trực tiếp của người dùng.
12. Phân biệt **local commit, request sent, server ACK và UI Synced**, tránh log kết quả sai dẫn tới điều tra nhầm.
13. Định nghĩa cơ chế **opt-in diagnostics, support bundle, export, TTL, encryption, upload consent, access control và deletion** theo policy.
14. Ngăn **log injection, excessive logging, replay, DoS qua log volume, cross-account leak và secret exposure**.
15. Kiểm log bằng **unit tests, integration tests, canary secret fixtures, static scanning, release-build inspection** và quan sát sau crash.
16. Triển khai giám sát **độ đầy đủ sự kiện** cùng với **ngân sách quyền riêng tư**, sampling và retention.
17. Đọc và giải ba bài tập FieldNotes độc lập; không cộng số lượng sự kiện giữa các ca.
18. Dựng ma trận **60 tình huống test**, checklist phát hành và response plan khi phát hiện đã log dữ liệu nhạy cảm.

## 2. Log hữu ích phải trả lời đúng câu hỏi nhưng không chứa nội dung riêng tư

Một dòng “Save failed” không cho biết Save nào, lỗi DB hay HTTP, có retry hay không, app thuộc release nào. Một dòng “Save failed for customer X, note ...; Authorization: Bearer ...” chứa quá nhiều thông tin và có thể bị đưa vào Logcat, issue tracker hoặc công cụ phân tích.

Thay bằng **diagnostic event**:

~~~json
{
  "schemaVersion": 1,
  "event": "OUTBOX_SEND_FAILED",
  "level": "WARN",
  "runAlias": "diag-a19",
  "operationAlias": "op-test-004",
  "stage": "HTTP_RESPONSE",
  "errorCode": "NETWORK_TIMEOUT",
  "retryable": true,
  "attemptBucket": "2-3",
  "connectivity": "AVAILABLE",
  "durationBucket": "1-5s"
}
~~~

Đây là **mẫu sự kiện synthetic**, không phải output thật. Alias chỉ an toàn khi được thiết kế đủ ngẫu nhiên, không thể suy ngược tới email/phiếu cụ thể từ các tập dữ liệu có quyền truy cập yếu hơn. Nếu trong hệ thống thật alias còn liên kết được với cá nhân, nó vẫn là dữ liệu có thể nhận diện và phải được quản lý như vậy.

### 2.1. Log để làm gì?

| Câu hỏi chẩn đoán | Log được phép theo policy | Thông tin nên tránh |
|---|---|---|
| Save offline có commit? | NOTE_LOCAL_COMMITTED, result=OK, revision bucket | Nguyên văn title/note body |
| Vì sao đồng bộ chậm? | OUTBOX_ATTEMPT, NETWORK_TIMEOUT, duration bucket | Toàn bộ HTTP body/token |
| Permission camera bị từ chối? | CAMERA_PERMISSION_DENIED, API/OS bucket | Ảnh/đường dẫn ảnh/người trong ảnh |
| App crash lúc nào? | Exception category, app version, lifecycle stage | Throwable message chứa user input |
| Note không hiển thị? | QUERY_EMPTY, accountScopeValid=false | Account email hoặc all note IDs |
| Backend từ chối thao tác? | HTTP_403, authzDecision=DENIED, opaque trace ID | JWT/cookie/response body |
| UI chờ render? | SCREEN_RENDER_DELAY, latency bucket | View hierarchy nguyên văn chứa PII |

### 2.2. Phân biệt log với nguồn dữ liệu chính

Log **không phải** database nghiệp vụ; không dùng log làm nơi lưu duy nhất của note hoặc upload state. Chẩn đoán một thao tác đã đồng bộ cần **server ACK và trạng thái outbox thực**, không thể suy từ event “HTTP_REQUEST_SENT”. Tương tự, event “SCREEN_OPENED” không chứng minh người dùng có quyền đọc object; backend authorization phải được kiểm riêng.

### 2.3. Quan sát mà không ghi nội dung

Thay vì log “ảnh có chữ ký khách hàng”, có thể ghi event ATTACHMENT_VALIDATION_FAILED với enum reason UNSUPPORTED_TYPE hoặc SIZE_LIMIT, byte bucket được giới hạn. Thay vì log toàn bộ địa chỉ GPS, ghi LOCATION_PERMISSION_DENIED hoặc accuracy class nếu business purpose cho phép; không ghi tọa độ thật chỉ để đo tỷ lệ lỗi permission.

### 2.4. Không có log không có nghĩa là không có lỗi

Một app có thể crash trước khi log được flush, OS có thể discard debug-level entries, network không có để upload, hoặc user đã tắt optional diagnostics. Chỉ kết luận trong **phạm vi nguồn quan sát và retention window thực tế**. “No event observed” khác “event did not happen”.

## 3. Bản đồ log sinks và trust boundaries

~~~mermaid
flowchart TD
    APP["App domain / repository"] --> POLICY["Typed allowlist event policy"]
    POLICY --> OS["Android Logcat / Apple unified logging"]
    POLICY --> LOCAL["Optional app-private bounded diagnostics"]
    POLICY --> TELE["Optional sanitized telemetry SDK"]
    TELE --> GATE["Privacy + consent gate"]
    GATE --> API["Authenticated ingest endpoint"]
    API --> STORE["Restricted diagnostic store"]
    STORE --> TRIAGE["Audited support/security access"]
    OS --> DEBUG["Local developer tools"]
    LOCAL --> EXPORT["Approved diagnostic export"]
    EXPORT --> TRIAGE
~~~

Mũi tên không có nghĩa mọi log tự động được gửi đi. **Mỗi sink là một quyết định riêng** về quyền, phạm vi dữ liệu, mục đích và thời hạn.

### 3.1. Sáu loại nơi dữ liệu dễ bị nhân bản

1. **OS device log:** Logcat/unified logging; vòng đời, quyền truy cập chịu ảnh hưởng OS và version.
2. **App-private diagnostic store:** file/ring buffer do app kiểm soát; giới hạn size, TTL và backup policy.
3. **Crash reporting SDK:** breadcrumbs, custom attributes, keys và crash context.
4. **Network instrumentation:** interceptor/proxy, request tracing và performance logs.
5. **CI/test artifacts:** JUnit/XCTest logs, screenshot/video, result bundle và job console.
6. **Central telemetry/support:** ingestion, query, dashboards, alert, issue và backups.

Nếu token xuất hiện ngay tại source, chỉ xóa log khỏi dashboard **không có nghĩa** đã xóa các bản sao trong crash SDK hoặc artifact store.

### 3.2. Threat model tối thiểu

| Tài sản | Ranh giới | Mối đe dọa | Biện pháp |
|---|---|---|---|
| Access/refresh token | App → OS log/telemetry | Credential disclosure | Không log; wrapper/toString an toàn |
| Note text/attachment | Repository → crash breadcrumb | PII leak | Fixed event code, không object dumps |
| Tenant/account identity | App → support UI | Cross-account correlation | Short-lived alias, RBAC và audit |
| Network URL | HTTP client → logger | Query chứa email/API key | Route template, bỏ raw URL |
| Diagnostics file | Sandbox → share sheet | Export nhầm người nhận | User review, encrypted transport, TTL |
| Local log files | App → device backup | Retention ngoài policy | Backup exclusion/cleanup nếu hợp lệ |
| CI console | Runner → artifacts | Public pipeline leak | Synthetic fixture và scanning |
| Log ingest | Device → backend | Forgery/injection/DoS | Schema validation, quota, auth |

### 3.3. Có rủi ro dù không có analytics SDK

Android developer documentation nêu rủi ro **log information disclosure**, bao gồm môi trường có thành phần đặc quyền đọc Logcat; Apple unified logging cũng có công cụ/người đủ quyền truy cập. **Không dựa vào giả định “app thông thường không đọc được log” để cho phép ghi dữ liệu riêng tư.** Xem mọi log là thông tin có thể được sao chép, xuất hoặc gửi cho người khác.

### 3.4. Privacy và security giao nhau nhưng không giống nhau

Security hạn chế ai được đọc log; privacy hỏi **vì sao cần thu, thu tối thiểu gì, trong bao lâu và người dùng kiểm soát ra sao**. Dù một server đã bảo vệ log bằng TLS và RBAC, việc ghi địa chỉ GPS chính xác không cần thiết vẫn có thể vi phạm data minimization policy.

## 4. Phân loại dữ liệu trước khi viết logging API

| Cấp dữ liệu | Ví dụ FieldNotes | Có ghi trực tiếp? | Khuyến nghị |
|---|---|---|---|
| **Public-safe fixed metadata** | event=SYNC_TIMEOUT, enum stage=UPLOAD | Khi mục đích hợp lệ | Allowlist |
| **Operational bounded numeric** | retry bucket, HTTP status class | Có giới hạn | Range/buckets |
| **Linkable pseudonymous** | installation ID, note ID | Cân nhắc nghiêm ngặt | Short-lived alias hoặc bỏ |
| **PII** | tên, số điện thoại, email, địa chỉ, GPS | Không mặc định | Không đưa vào diagnostic event |
| **Sensitive business content** | note body, customer photo, draft | Không | Chỉ lưu ở business store được phép |
| **Credentials/secrets** | JWT, cookie, password, OTP, API key | **Tuyệt đối không log** | Auth outcome code |
| **Potential identifying environment** | device, IP, timezone, carrier | Chỉ khi cần/policy đúng | Coarse dimensions |
| **Raw untrusted text** | server error body, user title | Không | Map sang fixed error code |

HTTP 401 có thể hữu ích; **Authorization header** không hữu ích đến mức biện minh nguy cơ lộ credential. Một installation identifier random, nếu tồn tại cố định nhiều tháng, vẫn có thể theo dõi người dùng và chịu các yêu cầu quyền riêng tư.

### 4.1. Dùng enum thay raw string

Nếu mọi developer tự gọi logger.error("Failed: " + error), payload mở rộng tùy ý. Một API nhận **EventCode** và **FailureCategory** cố định làm những field đó không thể chứa note text trong đường đi chuẩn.

### 4.2. Hash tên không tự đồng nghĩa ẩn danh

SHA-256(email) không salt là deterministic, dễ bị dictionary attack với không gian email/điện thoại đoán được. Hash note ID có format ngắn cũng có nguy cơ tương tự. Nếu cần correlation, cân nhắc **random opaque ID theo incident** hoặc **keyed HMAC** với key quản lý an toàn, purpose-scope và TTL. HMAC output vẫn có thể là pseudonymous data nếu liên kết được với một cá nhân.

### 4.3. Tổ hợp nhiều field có thể thành fingerprint

Locale + timezone + app version + model + carrier + khu vực gần đúng có thể nhận diện thiết bị, dù từng field không có tên. Chỉ giữ dimensions có mục đích, coarse buckets, nhóm đủ lớn và sampling. Không coi “không có email” là log vô danh.

### 4.4. SDK tự ghi thông tin không tự nhiên được phép thu

Raw file path, Bluetooth device name, SSID, deep link và error text có thể chứa dữ liệu nhạy cảm. Data classification áp dụng cho **thư viện bên thứ ba, HTTP clients, crash reporting và OS logs** chứ không riêng hàm log tự viết.

## 5. Nguyên tắc thiết kế sự kiện bằng allowlist

### 5.1. Event taxonomy

| Event code | Source | Bản chất | Field cho phép |
|---|---|---|---|
| NOTE_SAVE_LOCAL_COMMITTED | Repository | Local transaction success | revisionBucket, durationBucket |
| NOTE_SAVE_FAILED | Repository | Local save failure | knownErrorCategory, retryable |
| OUTBOX_ATTEMPT_STARTED | Worker | Upload attempt | attemptBucket, connectivity |
| OUTBOX_SERVER_ACK | Sync reducer | ACK observed | revisionBucket, statusClass |
| OUTBOX_RETRY_SCHEDULED | Worker | Planned retry | delayBucket, reason |
| PERMISSION_RESULT | Permission manager | Decision | permissionType, decision |
| SESSION_SWITCH_COMPLETED | Auth coordinator | Account change | clearedCache, canceledSubscriptions |
| AUTHORIZATION_DENIED | Client/API | Security decision | operationType, responseClass |
| SCREEN_RENDER_SLOW | UI | Performance event | screenCode, durationBucket |
| DIAGNOSTICS_EXPORT_DENIED | Support flow | Privacy safeguard | reasonCode, noContent |

Các codes và field names là **đề xuất cho sản phẩm giả định**, không phải chuẩn bắt buộc của Android/Apple. Mỗi event có owner, purpose, schema version, expected frequency, retention và nơi dùng.

### 5.2. Chọn schema trước khi serialize

~~~json
{
  "schemaVersion": 2,
  "event": "NOTE_SAVE_FAILED",
  "eventTimeUTC": "2026-12-15T08:30:00Z",
  "level": "WARN",
  "appBuild": "rc7",
  "screenCode": "NOTE_EDITOR",
  "errorCategory": "DB_CONSTRAINT",
  "retryable": false,
  "durationBucket": "100-500ms",
  "diagnosticSessionAlias": "d-7a3c"
}
~~~

**Không** có trường arbitrary object, stackMessage, userMessage, noteTitle hoặc extraParameters nhận map không kiểm. Nếu business logic cần biết field nào sai, dùng **errorCode enum**. Nếu sau này schema v3 thêm field, bắt buộc data review trước khi rollout và kiểm khả năng đọc version cũ.

### 5.3. Allowlist ở hai điểm

- **Client event builder:** chỉ cho phép constructors/types cụ thể và bounded values.
- **Backend ingest validator:** kiểm event code, schema version, field set/types/max length, drop hoặc reject unknown fields.

Client có thể bị sửa đổi/compromised, nên backend **không mặc định mọi event gửi từ app là đáng tin hoặc privacy-safe**. Validate lại sau TLS/authentication theo policy.

### 5.4. Redaction còn cần nhưng là lớp phòng thủ thứ hai

Regex tìm email, token, số điện thoại có thể **miss base64, URL encoding, JSON nested fields, localized messages, custom credentials** và thậm chí che nhầm dữ liệu vô hại. Chính sách chính là **không đưa raw input vào logger**. Sanitization/secret scanning là defense in depth, không phải giấy phép log full HTTP body.

### 5.5. Log injection và ký tự điều khiển

Một người dùng có thể đặt title chứa CR/LF và chuỗi giả “ERROR admin login”. Nếu nối title vào plain-text log, nó có thể thành **log forging**. Cách tốt nhất là không log title; khi bắt buộc ghi một giá trị text đã được duyệt, encode JSON đúng, giới hạn độ dài và loại/escape control characters. Không tự tạo pseudo-JSON bằng string concatenation.

## 6. Mức log, mức độ nghiêm trọng và event granularity

### 6.1. Level không phải privacy classification

| Mức ý nghĩa | Ví dụ | Lưu ý |
|---|---|---|
| **Debug/Verbose** | Mốc renderer/in-memory state nội bộ | Chỉ theo chính sách build/diagnostic mode |
| **Info** | Local Save completed, sync attempt | Có thể tạo volume lớn; tránh per-keystroke |
| **Notice/Warning** | Retry network, canceled transition | Dùng enum + quota |
| **Error** | DB commit failure, repeated API 500 | Có thể có stack; không log error.message bừa |
| **Fault/Critical** | Invariant broken, suspected leak | Incident correlation, hạn chế chi tiết |

Android có Log.VERBOSE/DEBUG/INFO/WARN/ERROR/ASSERT; Apple unified logging có debug, info, notice/default, error, fault. **Không gán “Error luôn lưu đĩa”, “Debug luôn có thể đọc” hay “Android WARNING giống iOS NOTICE”** một cách cứng nhắc; persistence và filtering phụ thuộc OS, sink, cấu hình.

### 6.2. Event quan trọng khác event thường xuyên

Một tình trạng vi phạm authorization cần điều tra kể cả khi tần suất thấp. Render progress 60 lần/giây **không cần 60 log entries**, chỉ cần aggregate/histogram hoặc 1 state transition. Chọn sampling theo event risk, không lấy random sampling làm lý do bỏ toàn bộ security incidents bắt buộc lưu theo policy.

### 6.3. Log budget

Ví dụ nhóm định nghĩa **tối đa 200 safe diagnostic events trong một phiên debug**, hoặc **ring buffer 1 MiB trong app-private storage**. Đây là **policy giả định** cần hiệu chỉnh theo device/dữ liệu. Khi quota đầy, drop các event ít quan trọng hoặc aggregate counts; không xóa security audit bắt buộc nếu policy đòi bảo toàn, cần kiến trúc tách luồng.

### 6.4. Nguyên tắc không tạo side effect

Logging không được:
- gọi network đồng bộ trên UI thread;
- giữ database lock quá lâu;
- tạo crash mới vì serializer không nhận một kiểu dữ liệu;
- tự upload khi user đã tắt optional diagnostics;
- làm retry operation xảy ra hai lần;
- in exception chứa secret khi chính logging failure xảy ra.

Một lỗi log sink cần được cô lập, không đánh đổi tính đúng đắn của nghiệp vụ Save.

## 7. Android Logcat: API, thiết bị và ranh giới production

Android cung cấp **android.util.Log**, Android Studio Logcat, ADB logcat và các thư viện logging của app. Logcat hữu ích để xem **Activity lifecycle, uncaught exceptions, foreground service, permission decisions và network transitions** trong môi trường debug. Nhưng Logcat **không phải kho lưu trữ mật**, không phải nguồn bền vững để audit và không phải backend search engine.

### 7.1. Log cơ bản và điều không nên ghi

~~~kotlin
import android.util.Log

private const val TAG = "FieldNotesSync"

fun logSafeNetworkFailure() {
    // Fixed event + fixed category, no user/secret payload.
    Log.w(
        TAG,
        "event=SYNC_ATTEMPT_FAILED category=NETWORK_TIMEOUT"
    )
}
~~~

Đoạn code chỉ chứa **hằng số có thể kiểm tra**. Không mở rộng thành Log.e(TAG, "Request failed: " + request) hoặc Log.d(TAG, response.body.toString()), vì object toString/body có thể chứa cookies, auth headers, PII hoặc media.

### 7.2. Debug build không miễn trừ data protection

Một debug build có thể chạy trên máy có tài khoản staging dùng email thật hoặc dữ liệu được nhập thủ công. **Không log secrets trong debug**, kể cả khi dự định xóa log trước release; CI console và bug reports vẫn có thể giữ bản sao. Debug build có thể mở rộng **các mốc kỹ thuật an toàn** hoặc tăng sampling, không tự cho phép ghi dữ liệu nhạy cảm.

### 7.3. Release build có thể loại bỏ Logcat sink

Android guidance khuyến nghị hạn chế Logcat trong non-debug apps, loại bỏ các mức debug không cần thiết và không ghi nội dung nhạy cảm. Một ứng dụng có thể dùng:
- **debug:** safe Logcat sink, người lập trình xem tại máy lab;
- **release:** safe metric/diagnostic event sink theo privacy policy, hoặc không ghi Logcat;
- **security audit:** audit events qua backend có kiểm soát riêng khi bắt buộc.

Nếu dùng R8/shrinker để strip các lời gọi log, phải kiểm **build release thật** và side effects của biểu thức trong log call. Không coi một R8 rule copy từ mạng là hợp lệ khi chưa test/đối chiếu toolchain.

### 7.4. Cách đọc Logcat để điều tra

~~~bash
# Chỉ là ví dụ trên thiết bị thử nghiệm được phép.
adb devices -l
adb logcat -b main -b system -b crash -v threadtime -d
~~~

Các buffer/quyền/flags phụ thuộc Android version và device. Khi điều tra process death, không chỉ filter PID mới vì có thể mất log của process cũ. Ghi rõ **device serial alias, time window, app build, log source** trước khi trích evidence. Nếu log chứa dữ liệu nhạy cảm, không paste nguyên dòng vào issue tracker.

### 7.5. Exception và stack traces

Stack class/method/file line có giá trị nhưng **exception.message**, nested causes và URL trong stack có thể chứa dữ liệu do user/server tạo. Khi dùng crash SDK:
- chỉ set **known error category** và build info an toàn;
- review custom keys/breadcrumbs/user ID/session data;
- không đính request body hoặc serialized ViewModel;
- kiểm automatic network instrumentation có thu headers/query không;
- nếu cần stack, áp dụng privacy policy và kiểm output thật trên release test build.

### 7.6. Logcat không là bằng chứng dữ liệu đã đồng bộ

Khi có event HTTP_ATTEMPT_STARTED, server có thể chưa nhận request. RESPONSE_2XX có thể cần kiểm business acknowledgment theo API contract. Outbox chỉ được đánh **Synced cho đúng revision** sau ACK; log chỉ là manh mối để đối soát, không tự thay business state.

## 8. Kotlin: typed logger với allowlisted fields

**Mục tiêu:** business code chỉ truyền các enum/numeric buckets vào logging layer. Không có tham số arbitrary details hoặc Throwable.message. Ví dụ dùng **SafeSink** để có thể thay debug/logcat bằng private diagnostic sink đã được duyệt.

### 8.1. Định nghĩa sự kiện

~~~kotlin
enum class EventCode {
    NOTE_LOCAL_COMMITTED,
    NOTE_SAVE_FAILED,
    OUTBOX_RETRY_SCHEDULED,
    OUTBOX_SERVER_ACK,
    AUTHORIZATION_DENIED
}

enum class ErrorCategory {
    NONE, NETWORK_TIMEOUT, SERVER_UNAVAILABLE,
    DB_CONSTRAINT, PERMISSION_DENIED, UNKNOWN
}

enum class DurationBand {
    LT_100_MS, MS_100_TO_500, MS_500_TO_2000,
    GT_2000_MS, NOT_MEASURED
}

data class SafeDiagnosticEvent(
    val code: EventCode,
    val error: ErrorCategory = ErrorCategory.NONE,
    val duration: DurationBand = DurationBand.NOT_MEASURED,
    val retryable: Boolean = false
)

interface SafeSink {
    fun record(event: SafeDiagnosticEvent)
}
~~~

Không có noteId, customerName, email, filePath, URL, headers, raw Throwable hay Any/Map. **Type safety giảm nguy cơ**, nhưng nếu thêm một string mới, phải review data classification.

### 8.2. Android debug sink

~~~kotlin
import android.util.Log

class DebugLogcatSink : SafeSink {
    override fun record(event: SafeDiagnosticEvent) {
        // Values only from trusted enums/Boolean.
        val line = buildString {
            append("event=").append(event.code.name)
            append(" error=").append(event.error.name)
            append(" duration=").append(event.duration.name)
            append(" retryable=").append(event.retryable)
        }
        Log.i("FieldNotesDiagnostic", line)
    }
}
~~~

**Chỉ khởi tạo sink này trong môi trường debug có quyền phù hợp.** Với release app, tiêm một implementation ghi **metric/diagnostic events an toàn** có consent/quota/retention, hoặc NoOpSink. Đừng gọi DebugLogcatSink trên mọi build.

### 8.3. Gọi từ repository

~~~kotlin
import kotlinx.coroutines.CancellationException

suspend fun saveDraft(
    repository: DraftRepository,
    safeSink: SafeSink,
    draft: Draft
) {
    try {
        repository.saveLocallyAndEnqueue(draft)
        safelyRecord(
            safeSink,
            SafeDiagnosticEvent(EventCode.NOTE_LOCAL_COMMITTED)
        )
    } catch (cancel: CancellationException) {
        throw cancel
    } catch (e: Exception) {
        // Production code should classify known errors explicitly.
        safelyRecord(
            safeSink,
            SafeDiagnosticEvent(
                code = EventCode.NOTE_SAVE_FAILED,
                error = ErrorCategory.UNKNOWN
            )
        )
        throw e
    }
}

fun safelyRecord(sink: SafeSink, event: SafeDiagnosticEvent) {
    try {
        sink.record(event)
    } catch (_: Exception) {
        // Business Save still uses its original outcome.
        // A separate health indicator should monitor log failures.
    }
}
~~~

**Đây là minh họa cấu trúc**, Draft và DraftRepository là types giả định của bài; khi tích hợp cần type definitions thật. Trong sản phẩm, map các known DB/network exceptions sang error category riêng và test cancellation. Không ghi exception.message vào sink. Logging failure không làm app báo Save thất bại sau khi DB đã commit.

### 8.4. Những phép test cho logger

- SafeSink.record không nhận trực tiếp Draft hay Throwable body.
- Kết quả sinh ra chỉ có enum names/Boolean.
- Bất kỳ code mới thêm dynamic string đều cần security review.
- Nếu DebugLogcatSink lỗi, Save không chuyển outcome sai.
- Release build không tự bật DebugLogcatSink.
- Quan sát actual Logcat output với fixture chứa **fake email/token canary** và bảo đảm canary không xuất hiện.

### 8.5. Không log lỗi thất bại của logger theo kiểu đệ quy

Nếu sink.record throw rồi catch block lại sink.record(error), có thể tạo loop. Thiết kế logging **best effort, bounded và fail-closed đối với dữ liệu nhạy cảm**: lỗi logging không khiến business data bị mất hoặc tiếp tục ghi raw exception ra một sink khác.

## 9. Android: lifecycle, background workers và quyền truy cập

### 9.1. Lifecycle có thể diễn ra nhiều lần

Activity/Fragment/Compose screen có thể recreate do rotation/configuration, process death hoặc OS lifecycle. Log nên ghi **lifecycle transition** nếu cần (ON_START/ON_STOP/RESTORED) với fixed screen code; không ghi toàn bộ savedInstanceState, navigation arguments hoặc serialized ViewModel.

### 9.2. WorkManager retries

Để tìm lỗi “phiếu không sync sau restart”, ghi:
- workerScheduled khi thực sự enqueue;
- workerStarted event và safe attempt bucket;
- operation alias ngẫu nhiên ngắn hạn (nếu cần/có chính sách);
- retry bucket, network constraint state;
- result RETRY/SUCCESS/FAILURE **đúng thời điểm**.

Không log WorkRequest inputData nếu chứa note ID, file paths hoặc token. Khi worker của A chạy sau khi B đăng nhập, ghi ACCOUNT_SCOPE_MISMATCH dạng enum để điều tra, nhưng **không upload payload A bằng token B**.

### 9.3. Android permission events

PermissionManager có thể ghi các enums:
- permissionType=CAMERA/LOCATION/MICROPHONE;
- decision=GRANTED/DENIED/REVOKED;
- stage=REQUEST/USE;
- scope=APPROXIMATE/PRECISE nếu mục đích hợp lệ.

Không log **tọa độ GPS, giọng nói, khung hình camera hoặc danh sách contacts** để giải thích permission denial. Location history là dữ liệu nhạy cảm dù chỉ gồm hai số thập phân.

### 9.4. Crash giữa transaction và outbox

Một event NOTE_SAVE_STARTED không chứng minh local commit. Nếu app chết trước event COMMITTED, phải **reopen actual DB** để xác định transaction outcome. Nếu DB commit rồi app chết trước khi log, log absence cũng không phủ định commit; thiết kế tests kết hợp log với persistent readback.

### 9.5. Performance counters an toàn

Ghi frame slow/hang dưới dạng duration bucket và screen code. Không log mỗi frame theo user ID hoặc gesture coordinates. Nếu cần baseline, aggregate counts theo version/device class sau khi đánh giá fingerprinting. Không tự đưa pointer coordinates, text input và raw touch events vào performance telemetry.

## 10. Android: HTTP instrumentation không đổ dữ liệu ra log

Một HTTP interceptor hoặc network debugger có thể thu nhiều hơn app code dự định: **Authorization, Cookie, Set-Cookie, deep link parameters, query string, IP, multipart upload, raw response JSON và redirects**.

### 10.1. Ví dụ cần tránh và ví dụ thay thế

~~~text
UNSAFE — không bao giờ ghi vào production log:
  request URL contains ?email=...
  header Authorization contains credential
  body contains customer note and precise coordinates

SAFE EVENT:
  event=HTTP_REQUEST_FAILED
  routeCode=NOTE_FETCH
  statusClass=4XX
  errorCategory=AUTHORIZATION_DENIED
  retryable=false
~~~

Không dùng raw URL/headers/body làm “cách nhanh” để gỡ lỗi HTTP 401/403. Một status class và error category vẫn giúp tìm điểm điều tra khi có request correlation được bảo vệ ở backend.

### 10.2. Route template thay raw URL

Giữ **routeCode** do network layer gán từ enum có sẵn, không serialize request.url. Nếu cần status, log status class 2XX/4XX/5XX hoặc specific code được duyệt. Với TLS/timeout, ghi known exception category DNS_FAILURE/TIMEOUT/TLS_ERROR chứ không dump certificate, IP, query và host có thông tin riêng tư.

### 10.3. Logging interceptors của thư viện

Các HTTP logging interceptors thường hỗ trợ nhiều mức: NONE/BASIC/HEADERS/BODY, nhưng **HEADERS/BODY có rủi ro cao**. Dù đã redact Authorization header, secret có thể nằm trong:
- cookies hoặc custom auth header;
- presigned URL query;
- JSON/form body;
- multipart filenames;
- error response text;
- redirect locations.

Ưu tiên **không enable raw traffic logging trong release**. Khi cần capture trong lab, chỉ dùng synthetic fixtures, permission rõ ràng và khu lưu trữ hạn chế; kiểm output thực từ interceptor chứ không chỉ cấu hình.

### 10.4. Deep links và notification payloads

Một URI có thể chứa token/ID object; một push notification có nội dung customer preview. Không log raw deep link/push JSON. Log LINK_HANDLED, authorizationChecked flag, routeCode và safe outcome, không log raw text hoặc URL.

### 10.5. Deserialization errors

Khi JSON parsing fail, không in response.body để đọc schema. Ghi schema version, expectedFieldCode, parserErrorCategory và responseStatusClass. Nếu không đủ, tái hiện với **payload mô phỏng** trên test server và log sample được kiểm bằng con người.

### 10.6. Redirect/error-handling paths cũng phải qua policy

Một network helper chỉ redact success requests nhưng log exception.toString ở catch có thể lộ URL/token trên đường lỗi. Test các paths 401, 403, 500, timeout, TLS failure, DNS failure, redirect và malformed JSON. **Privacy gate phải áp dụng trước mọi sink**, không riêng happy path.

## 11. iOS unified logging và Logger privacy

Apple cung cấp **OSLog/Logger** với subsystem/category, log levels và privacy options cho interpolated values. Swift Logger trên iOS 14+ thường tiện để tạo log có cấu trúc. **Không đồng nhất hệ thống Apple với Android Logcat**: semantics lưu trữ, filtering và privacy formatting khác nhau.

### 11.1. Logger với subsystem/category

~~~swift
import Foundation
import OSLog

private let syncLog = Logger(
    subsystem: "com.example.fieldnotes",
    category: "Sync"
)

func noteSavedLocally() {
    syncLog.notice("event=NOTE_LOCAL_COMMITTED")
}

func retryScheduled() {
    syncLog.warning(
        "event=OUTBOX_RETRY_SCHEDULED reason=NETWORK_TIMEOUT"
    )
}
~~~

Hằng số chỉ mang event codes; subsystem là **ví dụ**, không phải bundle ID thực. Log level phản ánh importance. Không chèn note body, auth token hoặc customer name vào message.

### 11.2. Privacy modifiers: private và public

~~~swift
import OSLog

enum SyncFailureCode: String {
    case networkTimeout = "NETWORK_TIMEOUT"
    case authDenied = "AUTH_DENIED"
    case databaseBusy = "DATABASE_BUSY"
    case unknown = "UNKNOWN"
}

func reportSafeFailure(_ code: SyncFailureCode) {
    syncLog.error(
        "event=SYNC_FAILED category=\(code.rawValue, privacy: .public)"
    )
}
~~~

Trong trường hợp này, giá trị public đến từ **enum cố định**, không phải user/server string. **Privacy: .public không sanitize**, nó khiến giá trị hiển thị rõ. Với dữ liệu dynamic chưa được đánh giá, Apple hỗ trợ .private và các tùy chọn mask; nhưng **.private không phải giấy phép truyền secrets vào logging code**, vì custom sink, môi trường có quyền và chính sách export vẫn cần được kiểm.

### 11.3. Không ghi localizedDescription tùy tiện

~~~swift
func recordFailureWithoutLeaking(_ error: Error) {
    // The original Error may contain a URL or user details.
    // Do not interpolate error.localizedDescription.
    reportSafeFailure(.unknown)
}
~~~

Trong sản phẩm, phân loại error bằng typed codes (network timeout, permission, DB conflict), không chuyển toàn bộ error thành String. Nếu cần stack/debug symbols, dùng approved crash reporting pipeline, review message/attributes và retention.

### 11.4. Apple log levels và persistence

Unified logging có debug/info/notice/error/fault; level ảnh hưởng cách hệ thống giữ log trong memory/disk, còn cấu hình thu log có thể thay behavior. Không suy rằng mọi debug event tồn tại vô hạn hoặc mọi info luôn lên disk. Khi support cần một log event cố định, chọn level theo mục đích và **test retention thực trên OS được hỗ trợ**; không tăng mọi event thành fault để “chắc chắn lưu”.

### 11.5. NSLog, print, debugPrint và object dumps

Trong Swift, print(), debugPrint(), NSLog() hoặc dump() có thể in object representations. Không dùng chúng với NSManagedObject, SwiftData @Model, URLRequest, userInfo dictionary hoặc notification payload chứa note text. Output có thể bị thu vào Xcode console và CI job logs mà không đi qua Logger privacy modifiers.

### 11.6. SwiftUI và UIKit lifecycle

Ghi SCREEN_APPEARED/NAVIGATION_FAILED bằng **screenCode enum**, không log toàn bộ @State/ViewModel. SwiftUI body được evaluate nhiều lần; logging mỗi recomposition có thể tạo event storm, làm chậm UI và lộ timing behavior. Đặt diagnostic events ở use case/state transition có ý nghĩa.

### 11.7. OSLog masking/hash không là correlation xuyên môi trường

Apple có cơ chế hash mask cho private values giúp liên kết một số messages trong phạm vi hệ thống bảo vệ, nhưng không dùng nó như một ID cross-server ổn định. Nếu cần nối client/server, ứng dụng tạo **opaque incident/trace ID theo mục đích** với policy rõ; không tự thu raw account ID rồi public log.

## 12. iOS: background tasks, permissions và crash breadcrumbs

### 12.1. Background URLSession/BGTask

Một background upload có thể hoàn thành sau khi app không còn foreground. Ghi fixed codes:
- UPLOAD_ENQUEUED;
- BACKGROUND_TASK_STARTED;
- UPLOAD_RETRY_SCHEDULED;
- UPLOAD_SERVER_ACK;
- BACKGROUND_TASK_EXPIRED.

Chỉ log **task category, retry bucket, status class và permitted short-lived alias**; không log original request URL, attachment path hoặc API credentials. Không dùng một event TASK_STARTED như bằng chứng upload thành công.

### 12.2. Permission manager

Khi người dùng từ chối camera/location/photos, ghi loại quyền và outcome theo enum nếu cần. Với Photos limited access, có thể ghi LIMITATION_APPLIED nhưng không log **asset identifiers, tên ảnh, người trong ảnh hoặc selected image data**. Permission events có thể liên quan hành vi nhạy cảm, nên sampling/retention cần privacy review.

### 12.3. Crash breadcrumbs

Crash reporting có thể giữ custom keys và breadcrumbs trước khi crash. Không attach note body, image path, raw exception, JWT hoặc user email. Breadcrumbs như EDIT_SCREEN_OPENED, SAVE_REQUESTED, DB_COMMIT_FAILED giúp xác định chuỗi trạng thái mà không tiết lộ nội dung. SDK có thể tự thu device/app metadata; kiểm cả **automatic collection**, không chỉ custom fields.

### 12.4. Crash không luôn flush logs

iOS có thể terminate process do memory pressure/OS policy; debug logs chưa chắc được persist. Nếu muốn xác định dữ liệu còn sau kill, test **reopen persistent store**; absence của SAVED event không chứng minh ghi DB bị rollback. Trong production, không biến crash SDK thành “audit trail bảo đảm không mất bản ghi”.

### 12.5. App extensions và shared containers

Nếu extension dùng App Group hoặc diagnostic sink chung, ranh giới quyền mở rộng. Kiểm extension logs có bao gồm note content, file paths hay account scope cũ; không giả mọi thành phần cùng có lifecycle/retention. Nếu user A logout trên app, extension không được giữ diagnostic context của A trong phiên B trái policy.

## 13. Correlation IDs: theo dấu lỗi mà không định danh người dùng

Không thể debug một sync timeout chỉ từ event HTTP_TIMEOUT khi có hàng nghìn attempts. Cần correlation **giữa sự kiện liên quan**, nhưng correlation ID không nên là token, email, note text hay customer ID.

### 13.1. Các ID khác nhau

| ID | Mục đích | Quy tắc |
|---|---|---|
| **diagnosticSessionAlias** | Nhóm events trong một phiên debug | Random, TTL ngắn, không dùng account email |
| **operationId** | Idempotency cho mutation nghiệp vụ | Duy trì qua retry, là dữ liệu có thể liên kết |
| **requestId** | Một lần HTTP attempt | Mỗi request có ID riêng; tránh raw auth data |
| **traceId/spanId** | Nối sự kiện distributed trace | Opaque, theo tracing policy |
| **buildId** | Xác định app version | Static release identifier |
| **accountId** | Quyền sở hữu dữ liệu | Không tự public-log, thay alias nếu thực sự cần |
| **installationId** | Theo dõi một bản cài | Có rủi ro tracking lâu dài, cân nhắc bỏ |

### 13.2. Một operation có thể có ba request attempts

~~~text
operationAlias=OP-A (business mutation)
  requestAlias=REQ-1 -> NETWORK_TIMEOUT
  requestAlias=REQ-2 -> NETWORK_TIMEOUT
  requestAlias=REQ-3 -> SERVER_ACK

All three requests refer to one operation.
Only ACK of the correct revision permits Synced.
~~~

Đừng dùng attempt number hay statusCode làm unique identity; đừng đổi operationId cho cùng mutation khi retry. Trong client/central logs, có thể dùng **per-session opaque alias** map tới business ID trong một protected lookup (nếu được duyệt), thay vì gửi cả operation ID qua mọi analytics vendor.

### 13.3. UTC và monotonic time

UTC timestamp giúp đối chiếu cross-system nhưng device clock có thể lệch; monotonic counter tính duration **trong cùng một clock domain** tránh tác động của chỉnh giờ. Không trừ monotonic của iPhone với server Linux. Nên dùng trace IDs/sequence và ghi known clock skew/uncertainty khi phân tích latency.

### 13.4. Diagnostic ID vẫn là dữ liệu cần bảo vệ

Một token ngẫu nhiên không chứa tên nhưng có thể dùng để mở dashboard tìm toàn bộ hành vi trong một phiên. Hạn chế access, không đưa ID vào public URLs nếu có thể dùng làm bearer capability, tránh lưu mãi và không ghép nhiều nguồn hơn mục đích.

### 13.5. Không dùng raw cryptographic hash cho external users

Nếu cần alias từ customer ID, không dùng SHA-256 cố định rồi chia sẻ cross-vendors. Random mapping hoặc keyed HMAC purpose-specific có thể giảm nguy cơ nhưng vẫn cần lifecycle, rotation, scoping, retention, source protection và risk assessment. **Đừng gọi pseudonymous identifier là anonymous dữ liệu**.

## 14. Logging offline save và transactional outbox đúng trạng thái

~~~mermaid
sequenceDiagram
    participant UI as FieldNotes UI
    participant DB as Local DB
    participant W as Background worker
    participant S as Server
    UI->>DB: Save note + outbox atomically
    DB-->>UI: Local COMMIT
    Note over UI,DB: Event NOTE_LOCAL_COMMITTED
    W->>DB: Read Pending event
    W->>S: Send with operation ID
    S-->>W: Server ACK
    W->>DB: Record ACK and revision
    Note over UI,DB: Event OUTBOX_ACK_RECORDED
    DB-->>UI: Synced for acknowledged revision
~~~

### 14.1. Các log event phải có định nghĩa chính xác

| Event | Khi nào phát? | Không đồng nghĩa |
|---|---|---|
| NOTE_SAVE_STARTED | Sau khi validate và bắt đầu | Đã commit |
| NOTE_LOCAL_COMMITTED | Transaction local đã trả commit success | Server đã nhận |
| OUTBOX_QUEUED | Event outbox tồn tại durable | Worker đã gửi |
| HTTP_ATTEMPT_STARTED | Worker chuẩn bị/gửi request | Server commit |
| HTTP_ATTEMPT_FAILED | Timeout/connection error | Server chưa commit |
| SERVER_ACK_RECEIVED | Response được xác nhận theo API contract | Local ACK đã persisted |
| OUTBOX_ACK_RECORDED | DB local cập nhật ACK đúng event/revision | Mọi revision mới đã synced |
| ACCOUNT_SCOPE_MISMATCH | Owner operation != active auth scope | Được phép gửi bằng token khác |

### 14.2. Log failure không gây sai business state

Nếu HTTP timeout sau khi server đã commit, log HTTP_TIMEOUT có thể đúng nhưng kết luận “server chắc chắn chưa nhận” là sai. Khi retry giữ operationId, backend idempotency trả prior result; logger chỉ ghi trạng thái đã quan sát. **Không lấy log làm điều kiện để commit/outbox cleanup** nếu sink có thể fail.

### 14.3. Offline ring buffer và chiến lược drop

Khi không có mạng, log không thể upload ngay. App-private ring buffer có quota nên **đẩy bớt event ít quan trọng**, aggregate counts và giữ metadata cần debug theo policy. Không lưu raw payload để “upload sau”; đây chính là cách tăng diện tích rò dữ liệu khi thiết bị bị lấy hoặc backup.

### 14.4. Account switch

Sau USER-A logout/B login, diagnostic session alias của A nên được kết thúc/đổi theo policy, và log pipeline không tự gộp events hai accounts. Pending outbox A không được upload dưới token B. Một event ACCOUNT_SCOPE_MISMATCH đủ gợi ý nguyên nhân mà không cần ghi email cả hai tài khoản.

### 14.5. Process death và readback

Nếu app chết giữa Save, event NOTE_SAVE_STARTED có thể có nhưng NOTE_LOCAL_COMMITTED không xuất hiện dù DB thật đã commit; test restart/reopen DB mới xác nhận. Nếu user thấy SavedLocally nhưng không có durable record, đó là P0 data integrity, không sửa bằng cách bổ sung vài dòng debug log.

## 15. Security và privacy events: vừa đủ để điều tra quyền truy cập

### 15.1. Tách diagnostic và security audit

Một hệ thống có thể cần security audit trail cho access denial, account switching, credential revocation hoặc data export. Đây có thể là luồng **có yêu cầu integrity/retention pháp lý riêng**, không nên tắt theo tùy chọn “share diagnostics” nếu policy quy định bắt buộc. Dù vậy audit **không cần raw token, password, request body**.

### 15.2. Event cho authorization

~~~json
{
  "schemaVersion": 1,
  "event": "AUTHORIZATION_DENIED",
  "action": "NOTE_READ",
  "resourceType": "NOTE",
  "decision": "DENIED",
  "reasonCategory": "CROSS_TENANT_SCOPE",
  "statusClass": "4XX",
  "requestAlias": "req-test-9"
}
~~~

Trên backend có thể lưu thêm dữ liệu audit cần thiết và được bảo vệ theo yêu cầu pháp lý/chính sách; **client telemetry không mặc định được phép mang tất cả audit fields**. Ví dụ trên không khẳng định đã xảy ra vi phạm thật.

### 15.3. Không ghi cả đối tượng khi một quyền bị từ chối

Đoạn debug “Access denied: user={full user}, note={full note}” có thể lộ chính đối tượng người đó không được phép xem. Log denial dùng resource type/action/result và trace; không serialize rejected resource.

### 15.4. Nhận diện privacy incident

Nếu log chứa bearer token có thể còn hiệu lực, coi đó là **credential exposure**, không chỉ là code style issue. Có thể cần ngừng đường phát tán, xoay/thu hồi credentials và xử lý các bản đã upload theo incident response. Không sao chép token vào ticket để minh họa.

### 15.5. Không sử dụng diagnostic logs để vượt quyền

Một support tool không được dùng opaque ID để truy dữ liệu khách nếu backend chưa kiểm quyền. RBAC cho log search, tenant isolation của dashboard, audit of operator access và retention là những lớp độc lập với quyền của người dùng trong FieldNotes.

## 16. Chế độ diagnostics do người dùng kiểm soát

Không phải mọi sản phẩm đều được phép hoặc cần bật gửi diagnostic events liên tục. Có thể tách:
- **Operational safety/required security events** cần thiết cho vận hành tuân thủ policy.
- **Optional diagnostics** để người dùng/hỗ trợ khắc phục lỗi với mục đích rõ.
- **Analytics** đo sử dụng sản phẩm, có phạm vi, consent/notice khác.
- **Crash reporting** có thể có quyền riêng tư/retention và SDK defaults riêng.

### 16.1. Thông báo rõ người dùng đang chia sẻ gì

Một UI “Gửi chẩn đoán” nên giải thích:
1. Những loại dữ liệu được bao gồm: app version, event codes, lỗi kỹ thuật, thời gian gần đúng.
2. Những dữ liệu **không** được gửi: password, note content, images, exact location.
3. Khoảng thời gian trích log, kích cỡ dự kiến, nơi nhận, mục đích và retention.
4. Người dùng có thể **xem trước/kiểm tra** khi thích hợp.
5. Cách hủy hoặc tắt optional logging, cùng giới hạn thực tế đối với logs đã gửi.

Không sử dụng một hộp checkbox chung “đồng ý mọi thứ” để hợp thức hóa mọi loại dữ liệu. Nội dung và quyền lựa chọn phải phù hợp chính sách/pháp luật áp dụng; đây là hướng thiết kế, không phải nhận định pháp lý cho mọi quốc gia.

### 16.2. Session có phạm vi

Một support session có thể có:
- random session alias và thời điểm bắt đầu;
- event categories được phép;
- **expiry tự động**;
- quota số event/bytes;
- upload đòi hành động/authorization được xác định;
- kill switch khi phát hiện incident.

Không để “debug mode bật mãi” hoặc ghi chính xác vị trí dù người dùng chỉ báo lỗi đồng bộ.

### 16.3. Tắt diagnostics không xóa audit bắt buộc

Nếu ứng dụng có audit logs bắt buộc theo quy định/hợp đồng, chính sách phải nói rõ điều đó. Người dùng tắt optional diagnostics không đồng nghĩa app được phép bỏ các security controls; nhưng cũng không thể lấy lý do audit để thu toàn bộ note content. **Data minimization vẫn áp dụng**.

### 16.4. Chống nhầm account khi gửi support bundle

Khi USER-A tạo diagnostic session rồi logout, USER-B login, không tự gửi bundle của A trong session B. Store cần scope và UI xác nhận đúng chủ thể/quyền. Nếu buộc phải giữ evidence phục vụ incident, dùng workflow hạn chế với retention/legal basis phù hợp thay vì dựa vào auth session mới.

### 16.5. Thao tác từ chối hoặc hủy cũng phải an toàn

Nếu người dùng chọn Cancel, không upload. Ghi một event SUPPORT_EXPORT_CANCELED cố định nếu cần, không tự serialize toàn bộ support bundle vào log để “debug lý do hủy”.

## 17. Lưu chẩn đoán trên thiết bị: size, encryption và backup

### 17.1. App-private storage và ring buffer

Nếu sản phẩm cần logs khi offline, có thể dùng encrypted app-private ring buffer:
- key managed theo nền tảng/policy;
- bounded records/size;
- rotation và retention;
- account/tenant scope hoặc vô danh hóa phù hợp;
- không lưu user content;
- atomic write/flush nếu mất nguồn;
- cleanup và optional backup exclusion.

**App-private** không nghĩa hoàn toàn miễn nhiễm với malware, thiết bị đã root/jailbreak, device backup hoặc người dùng chia sẻ file. Ưu tiên **giảm dữ liệu tại nguồn** hơn dựa vào mã hóa.

### 17.2. Không làm nghẽn app vì logs

Một recorder ghi 100 events mỗi lần user gõ sẽ tốn disk, CPU, ảnh hưởng pin và đôi khi thay timing của bug. Dùng async buffered sink, nhưng **không ghi log trên đường commit transaction giữ khóa lâu**. Khi storage full, log failure phải không làm mất note đã commit.

### 17.3. Backup và restore

Một app-private diagnostics file có thể được backup nếu không cấu hình loại trừ hoặc OS/service cho phép. Cần test: logs có vượt retention sau restore không, có mang account A sang session B không, có mở với key cũ không? Không giữ log encrypted không giải mã được mãi trong backup để “đề phòng cần debug”.

### 17.4. Nội dung log không là dữ liệu cấu hình

Không lưu secrets/config động trong log vì “dễ restore”; chúng phải ở secure storage theo tính chất. Một diagnostic alias hết hạn không nên khôi phục thành một ID lâu dài sau backup. Xác định lifecycle rõ: start, rotate, expire, delete.

### 17.5. Queue upload diagnostics

Nếu chấp nhận upload sau khi online, queue phải kiểm consent và account scope **ngay tại thời điểm gửi**, không chỉ tại thời điểm tạo bundle. Nếu quyền đã bị rút lại/expired, không gửi. Khi mạng yếu, retry có backoff/quota; không gửi trùng một bundle nhiều lần rồi biến nó thành nhiều bản vô hạn.

## 18. Support bundle: tối thiểu hóa trước khi xuất

Một support bundle có thể chứa:
- manifest với build/device class/OS family/coarse settings;
- fixed safe diagnostic events trong time window;
- error codes, limited stack references;
- request/trace aliases đủ để support được phép đối chiếu;
- tổng số retries/status buckets;
- checksum cho từng file.

**Không mặc định** chứa raw database, photos, app cache, GPS, HTTP bodies, URL query, access tokens, voice recording hoặc video toàn màn hình.

### 18.1. Tạo bundle có pipeline

~~~mermaid
flowchart LR
    M["User starts optional diagnostic session"] --> C["Collect typed safe events"]
    C --> F["Schema validator and privacy scanner"]
    F --> R{"Pass privacy policy?"}
    R -- "No" --> Q["Quarantine / do not upload"]
    R -- "Yes" --> P["Preview or confirm purpose"]
    P --> E["Encrypt / authenticated upload"]
    E --> S["Restricted support store + TTL"]
    Q --> T["Incident triage + root cause fix"]
~~~

### 18.2. Manifest ví dụ

~~~json
{
  "schemaVersion": 1,
  "bundleAlias": "support-test-1",
  "buildCode": "rc-7",
  "deviceClass": "ANDROID_MID_RANGE",
  "eventWindowMinutes": 10,
  "eventCount": 12,
  "privacyScan": "PASS",
  "exportAuthorization": "USER_CONFIRMED",
  "files": [
    {"kind": "SAFE_EVENTS", "relativeName": "events.json"}
  ]
}
~~~

Đây là synthetic manifest; **privacyScan=PASS là giá trị giả định của ví dụ**, chỉ hệ thống thật mới được đặt sau kiểm tra file. Metadata trong manifest vẫn cần phân loại; “deviceClass” có thể an toàn hơn model+carrier+timezone đầy đủ nhưng không tự là ẩn danh.

### 18.3. Không tự tạo quyền ghi tệp ở nơi công khai

Android: dùng app-private storage/FileProvider với temporary URI permission nếu product cần share. iOS: dùng sandbox/share workflow và file protection theo yêu cầu. Không tạo log export vào external directory mở rộng hoặc iCloud chung mà không đánh giá policy. Tệp tạm phải có cleanup/expiry; không giả một mã QR support ID là an toàn nếu nó là bearer access key.

### 18.4. Kiểm file sau khi tạo

Đảm bảo file tồn tại, có bytes hợp lý, parse được, thuộc đúng account/session, không có secrets/canary markers, checksum được tính từ **bytes sau sanitization**, và upload receipt thật. Nếu scan fail, **không share** và hiện thông báo người dùng bằng ngôn ngữ trung tính. Tránh log chính nội dung bundle khi scanner fail.

### 18.5. Khi người dùng không đồng ý

Ứng dụng vẫn phải cung cấp lỗi UX phù hợp và đường hỗ trợ khác (mô tả thủ công, mã lỗi enum). Không cấm người dùng Save note vì họ không muốn gửi logs; optional telemetry không thể là dependency bắt buộc của business transaction.

## 19. Backend ingest và hệ thống tập trung: không tin client input

### 19.1. API ingest là trust boundary

Dù client app chính thức thiết kế allowlist, request có thể bị sửa bởi attacker hoặc compromised device. Server phải:
- authenticate/authorize uploader theo policy;
- validate schema/version/known event codes;
- reject unexpected fields, overlong values và arbitrary nested JSON;
- hạn chế event rate/bytes, chống DoS;
- phân tách tenants và authorization ở query layer;
- không trả full raw events cho tài khoản khác;
- ghi security monitoring về ingest errors theo cách safe.

### 19.2. Ingest validation không tạo ra quyền thu không giới hạn

Backend nhận được events không đồng nghĩa consent hợp lệ cho mọi field. Phải áp dụng privacy policies đồng nhất từ collection → processing → retention → search → deletion/incident. Dữ liệu đã bị gửi sai có thể phải quarantine/delete; không dựa vào “đã vào database nội bộ” để giữ mãi.

### 19.3. Cấu trúc JSON và log injection

Không tạo dòng plain text bằng cách nối user strings với newline; dùng JSON serializer và field allowlist. Validate max field lengths, escape control chars, bound nesting/arrays, không tin client timestamp/identity là chứng cứ tuyệt đối. Nếu event có thể được dùng làm security alert, cần identity/attestation/audit context thích hợp và threat model cho **event forgery**.

### 19.4. Quyền tra cứu và phân vùng

Một support engineer chỉ được xem logs có quyền theo organization/ticket/purpose; không cho search theo email toàn hệ thống nếu không cần. Query access cần RBAC, audit, review, pagination và TTL. Nếu diagnosticSessionAlias là khóa tìm kiếm, không để nó mở toàn bộ dữ liệu như một password không hết hạn.

### 19.5. Alerts theo event category, không theo raw content

Ví dụ cảnh báo tỷ lệ OUTBOX_FAILED tăng trên app build X hoặc DB_CONSTRAINT tăng trên Android API Y. Không cần gửi customer name vào Slack/email incident alert. Tính trên aggregate counts với ngưỡng, giảm noise và chống privacy leakage từ thông báo alert.

### 19.6. Third-party SDK và subprocessor

Một crash/observability vendor có thể tự thu device identifiers, IP, breadcrumbs, screen names hoặc request data. Rà SDK defaults, initialization consent, data processing agreement/region, retention, deletion API, sampling và field filters. **Không assume custom logger safe thì toàn bộ app telemetry safe**.

## 20. Retention, deletion và incident response

### 20.1. Retention không phải số cố định cho mọi loại log

Một ví dụ policy học tập:
- debug Logcat: không có yêu cầu lưu ở server; thu khi dev test rồi dọn theo lab policy;
- optional diagnostic events: 7 ngày từ upload;
- crash metadata đã sanitize: 30 ngày;
- bắt buộc security audit: theo legal/contractual policy riêng;
- incident evidence: controlled legal hold có approval.

**Các số 7/30 ngày chỉ là ví dụ bài tập**, không phải quy định chung của Android, Apple hay pháp luật Việt Nam.

### 20.2. Nơi cần xét khi xóa

- On-device ring buffers và pending upload queue.
- Central event store/search indexes.
- Error dashboards và saved queries.
- Crash SDK events/custom attributes.
- CI artifacts, screenshots, videos và result bundles.
- Ticket/incident attachments và shared exports.
- Backups hoặc archives có thời hạn riêng.

Không hứa có thể xóa mọi bản sao ngay nếu đã bị người ngoài tải xuống; báo rõ scope và quy trình incident khi phát hiện dữ liệu rò.

### 20.3. Khi phát hiện raw token đã bị log

1. **Contain:** disable offending logging path/feature flag hoặc hotfix, không tiếp tục phát tán.
2. **Classify:** loại token/khả năng sử dụng, hệ thống nhận, khoảng thời gian, đối tượng truy cập.
3. **Revoke/rotate** credential theo plan phù hợp; ưu tiên xử lý auth risks.
4. **Quarantine/delete** unauthorized copies ở log store, CI/crash vendors khi có thể.
5. **Audit access/exports**, xem đã có misuse hay không.
6. **Document/report** theo incident/privacy/legal obligations thực tế, không copy token vào báo cáo.
7. **Regression test** cả happy/failure paths và release build.
8. **Postmortem:** thêm allowlist, test canary và ownership.

### 20.4. Không “sửa” incident bằng tìm/xóa một chuỗi

Xóa chuỗi FAKE_TOKEN trong dashboard không chứng minh raw token không còn ở ingestion backups, retained crash bundles hoặc CI console. Root cause là đường log không được phép thu field đó. Việc xóa phải theo data lineage/retention policy và thay đổi code phải ngăn phát sinh bản sao mới.

### 20.5. Bảo toàn bằng chứng bảo mật nhưng vẫn tối thiểu hóa

Một incident nghiêm trọng có thể yêu cầu giữ một số evidence dưới quyền hạn đặc biệt. Điều đó không cho phép chia sẻ raw data rộng rãi hoặc giữ vô hạn. Dùng restricted case IDs, redacted summary, access audit và approval; quyết định lưu/xóa theo obligations thực tế.

## 21. Kiểm thử logger: không chỉ kiểm có event mà kiểm dữ liệu không được xuất hiện

Mục tiêu test có hai chiều:
- **Completeness:** đúng sự kiện, đúng error category, đúng thứ tự trạng thái, được phát khi cần.
- **Confidentiality:** không có secret/PII/raw user content trong bất kỳ sink được kiểm.

Một test assert “event NOTE_SAVE_FAILED đã ghi” vẫn **FAIL privacy** nếu event đó chứa raw note body.

### 21.1. Unit test ở tầng typed event

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class RecordingSink : SafeSink {
    val events = mutableListOf<SafeDiagnosticEvent>()

    override fun record(event: SafeDiagnosticEvent) {
        events.add(event)
    }
}

class SafeLoggingTest {
    @Test
    fun emitsOnlyApprovedErrorCategory() {
        val sink = RecordingSink()
        sink.record(
            SafeDiagnosticEvent(
                code = EventCode.NOTE_SAVE_FAILED,
                error = ErrorCategory.NETWORK_TIMEOUT,
                retryable = true
            )
        )

        assertEquals(1, sink.events.size)
        assertEquals(
            ErrorCategory.NETWORK_TIMEOUT,
            sink.events.single().error
        )
    }
}
~~~

Unit test **chứng minh cấu trúc typed events đã giữ đúng enum**, không tự chứng minh logs từ HTTP client, OS, Crash SDK và CI không leak. Cần integration/release tests quan sát **actual output của từng sink**, không chỉ capture fake sink.

### 21.2. Canary strings là giả nhưng phải không thể xác thực

Test fixtures có thể cài:
- fake email: nobody@example.invalid;
- fake password marker: CANARY_PASSWORD_NOT_REAL;
- fake authorization marker: CANARY_BEARER_NOT_VALID;
- note title: CANARY_PRIVATE_NOTE;
- fake photo filename: CANARY_CUSTOMER_PHOTO;
- fake deep link query: secret=CANARY_QUERY_TOKEN.

**Không dùng credential thật** làm canary. Đừng chỉ scan pattern chữ Bearer; dữ liệu có thể xuất hiện base64/URL encoded/JSON nested. Dùng kết hợp **source allowlist, raw byte checks, format encodings và test cases cụ thể**.

### 21.3. Release-build test

Debug sink có thể tắt khi release, nhưng thư viện network/crash SDK có thể vẫn log. Với Android release candidate và iOS archive/testable config phù hợp:
1. Dùng canary input ở forms/HTTP responses.
2. Kích hoạt Save success, DB failure, timeout, 401, 500, crash-test flow được phê duyệt.
3. Thu **Logcat/unified logs theo quyền**, crash dashboard test environment, network instrumentation và CI artifacts.
4. Scan canaries trong **raw/decoded outputs cho phép kiểm**, không lưu chúng ở kho public.
5. Kiểm app business outcomes và logging outcomes tách biệt.
6. Nếu sink không có quyền truy cập để kiểm, báo **NOT_VERIFIED**, không tự PASS.

### 21.4. Không thể chứng minh tuyệt đối bằng một regex

Scanner có false negatives khi secret encoded, chia nhỏ hoặc được log qua third-party SDK; có false positives với synthetic data. Source contract cấm fields vẫn là lớp chính. Cần security review cho các code paths quan trọng và data lineage.

### 21.5. Mock sink và real sink bổ sung nhau

| Test | Chứng minh | Không chứng minh |
|---|---|---|
| Typed event unit test | Không có string payload trong API đang kiểm | Mọi plugin/SDK khác safe |
| Sink serializer integration | Output fields/types/limits đúng | OS export/retention |
| Android instrumented Logcat | Actual logs trên test device | Mọi OEM/debug tool khác |
| iOS Logger device test | OSLog visibility theo config thử | Mọi privileged extraction |
| Crash SDK test event | Custom keys/breadcrumbs được kiểm | Không còn raw logs ở nơi khác |
| Backend ingest test | Reject unknown fields/large payload | Device side không ghi |
| CI artifact scanning | Không tìm thấy canary theo scanner | Không có mọi loại PII thực |

## 22. Kiểm logging không phá sản phẩm khi nó hỏng

### 22.1. Fault injection

| Fault | Expected nghiệp vụ | Expected diagnostic |
|---|---|---|
| Sink throw trước Save | Save hoạt động theo DB logic | Logging FAIL health event riêng |
| Sink throw sau local commit | Note vẫn SavedLocally | Không rollback note chỉ vì log |
| Disk full trong ring buffer | Không mất note đã commit | Quota/drop/capture failure có kiểm soát |
| Ingest endpoint 503 | App UI vẫn dùng được offline | Retry/bounded queue hoặc drop theo policy |
| User tắt diagnostics giữa upload | Không gửi optional bundle chưa được phép | Respect current authorization |
| App bị kill khi log chưa flush | DB recovery theo engine | Mark missing evidence, không giả event |
| Schema version không hỗ trợ | Không crash UI thread | Drop/reject, record bounded error code |
| Payload có CR/LF hoặc Unicode phức tạp | Không forge log lines | Encode/ignore theo allowlist |
| Rapid 10.000 identical events | UI không lag/DoS | Rate limit/aggregate |
| Account A logout/B login | Không gửi A data trong B session | Alias scope reset/permission rechecked |

### 22.2. Logging không là transaction participant

Nếu Save note/outbox commit nhưng logger fail, **note vẫn phải bền vững**; không dùng throw từ logging layer để rollback dữ liệu hợp lệ. Đối với security audit có yêu cầu bắt buộc trước transaction, kiến trúc cần **audit integrity contract riêng** và failure behavior được thiết kế rõ, không lẫn vào optional telemetry.

### 22.3. Nền tảng background không bảo đảm lịch upload

WorkManager/BGTask có thể bị hoãn bởi power/network conditions, không được coi telemetry upload chắc chắn xảy ra ngay sau event được tạo. Diagnostics queue cần expiry/quota và không thể là nguồn duy nhất để kết luận user đã Save.

### 22.4. Đo overhead

So sánh CPU, I/O, battery, launch latency, network bytes và UI responsiveness giữa build có/không có diagnostic mode. Nếu log gây flakiness, giảm volume hoặc chuyển sang bucket/aggregation; không tắt privacy gate để tăng tốc.

### 22.5. Không dùng raw logs để điều tra lỗi logger

Khi parser của sanitized event fail, lập event ERROR_SCHEMA_VERSION fixed code, không log nguyên request JSON gây lỗi. Nếu không có dữ kiện đủ, tái hiện với synthetic inputs; log của hệ thống logging vẫn phải qua cùng chính sách.

## 23. Những lỗi khó: log injection, replay và cross-account

### 23.1. Log injection

Người dùng có thể đặt title chứa newline và một chuỗi giả như “AUTHZ_GRANTED”. Nếu debug logger nối title vào line, attacker có thể tạo event giả. Giải pháp: **không log title**, dùng typed fields/JSON serializer và bound validation ở ingest; không tin mọi client event là sự thật.

### 23.2. Replay và event forgery

Thiết bị bị sửa có thể gửi một nghìn event “LoginSuccess” dù server chưa xác thực. Không dùng client logs làm bằng chứng quyết định **quyền truy cập, khóa account hoặc xử lý gian lận** nếu thiếu server audit/verification.

### 23.3. Cross-account correlation leak

USER-A lưu N-102 rồi logout, USER-B login. Nếu logger singleton vẫn giữ alias của A khi phát event của B, support có thể thấy events của B trong hồ sơ A. Nếu dashboard trả A logs cho B, đó là lỗi quyền truy cập khác. Test cả **session reset và backend query authorization**, không chỉ test một tài khoản.

### 23.4. Blacklist fields thường thiếu

Blacklist loại field “password” không tự loại “pwd”, “passwd”, nested auth, authorization header, error.toString hay URI query parameters. Chọn **allowlist** và reject unknown fields. Dùng scanner như lớp phụ.

### 23.5. Chống denial of service qua event volume

Người dùng có thể gây lỗi liên tục khiến app/server tạo events vô hạn. Áp quota per event/source, backpressure, aggregation và limits. Với security audit bắt buộc, cần kiến trúc chống giả mạo/DoS riêng; không đơn giản drop toàn bộ sự kiện quan trọng.

### 23.6. Không dùng private data làm metric label

Metrics labels lưu lâu, tạo cardinality cao. Không dùng note ID, email, URL, token, filename hoặc user-generated string làm label. Dùng enum errorCode, platform/OS bucket, app build code và routeCode đã review.

## 24. CI/CD, crash reporting và SDK validation

### 24.1. Kiểm release variant

Android debug build có thể log nhiều hơn release; crash SDK initialization, R8, build flags và network interceptors khác nhau. iOS Simulator test build khác App Store/TestFlight distribution build. Chạy **privacy tests trên release-like config** và ghi OS/SDK/binary/build settings.

### 24.2. Pipeline kiểm lọt dữ liệu

~~~mermaid
flowchart LR
    F["Synthetic fixture"] --> RUN["Exercise success/error/crash"]
    RUN --> OUT["Collect device/crash/network/CI outputs"]
    OUT --> SCAN["Canary scan + schema validator"]
    SCAN --> DEC{"No unexpected secret?"}
    DEC -- "Yes" --> PASS["PASS in declared scope"]
    DEC -- "No" --> STOP["Quarantine + release block"]
    STOP --> FIX["Fix source logger; rerun"]
~~~

Không tự ghi PASS chỉ vì scanner không tìm thấy một chuỗi. Phạm vi và sinks thực sự được kiểm phải được report.

### 24.3. Crash SDK custom keys

SDK có thể tự thêm user IDs, breadcrumbs, device info, exception messages và HTTP request details. Kiểm:
- custom keys chỉ có fixed/approved fields;
- không có raw sensitive string trong breadcrumbs;
- SDK không tự thu navigation arguments/form input;
- config/consent đúng policy;
- retention/export/delete/access controls của vendor;
- SDK có thể disable optional collection khi cần.

### 24.4. Screenshots/video không phải text logs

Screenshot có thể chứa note body dù log sạch; video có thể chứa OTP. Privacy gate CI phải kiểm **ảnh/video/hierarchy/xcresult**, không chỉ .log. Tốt hơn dùng fixtures giả để không tạo raw sensitive artifacts ngay từ đầu.

### 24.5. Review anti-pattern trong source

- Log.d(TAG, model.toString()) hoặc logger.info(user.email).
- print(response.body), full JSON dumps.
- HTTP BODY/HEADERS logging trong release.
- Crash SDK setUserId(email) khi policy không cho.
- Logging deep links/URLs.
- Dynamic metric labels từ user input.
- No TTL/quota.
- Export arbitrary file từ user sandbox.
- Throwable.message được log nguyên không review.

Đây là phương pháp cho đội kỹ sư thực hiện trong project của họ; bài này không yêu cầu đọc repository khác.

### 24.6. Mẫu report audit

~~~text
Build            : [release candidate hash]
Platform         : [Android/iOS + OS]
Event schema     : [v1/v2]
Sources inspected: [Logcat/OSLog/crash SDK/network/CI]
Scenarios        : [save/timeout/401/500/crash/account switch]
Canary inputs    : synthetic only
Expected         : no secret/raw PII in approved logs
Observed         : [fill only after real execution]
Outcome          : NOT_RUN
Uninspected      : [explicit gaps]
Owner            : [team]
~~~

Nếu không kiểm được vendor SDK export, ghi **NOT_VERIFIED**, không dùng PASS typed logger để bảo đảm toàn bộ sản phẩm.

## 25. Giám sát chất lượng observability mà không tăng nguy cơ privacy

### 25.1. Hai nhóm KPI khác nhau

**Diagnostic utility:** tỷ lệ failures có eventCode/errorCategory đủ, latency buckets đúng, trace correlation available, tỷ lệ worker retry có nguyên nhân. **Privacy health:** số unexpected fields, canary detections, log injection attempts bị chặn, sink/quota errors, unauthorized support access attempts và retention violations. Một hệ thống có 100% trace correlation nhưng lưu email/tokens **không đạt**.

### 25.2. Rate limit và sampling

Ví dụ chính sách giả định:
- NOTE_LOCAL_COMMITTED: aggregate counts theo release.
- SCREEN_RENDER_SLOW: sample 1/10 events trong nhóm đã phê duyệt.
- AUTHORIZATION_DENIED security audit: giữ theo policy, không sample mù.
- OUTBOX_RETRY_SCHEDULED: gộp nhiều retry thành histogram.
- Raw customer data: **sample 0/100**, vì không được thu ở tầng diagnostic.

Sampling không làm mất khả năng điều tra P0. Với một lỗi chỉ xuất hiện ở session B, sampling có thể bỏ lỡ; chọn diagnostic-on-consent có giới hạn và correlation được bảo vệ.

### 25.3. Cardinality và aggregation

Metric với label note_id=N-102 tạo mỗi note một time series, tăng storage và nguy cơ tracking. Dùng label error_category=NETWORK_TIMEOUT, os_family=ANDROID theo danh mục được duyệt. Ngay cả aggregate từ nhóm ít người cũng có thể suy ra cá nhân; cần đánh giá threshold, cohort size và data minimization.

### 25.4. Khi log bị drop

Ring buffer có thể drop debug events khi quota đầy. Có thể phát một event DROPPED_EVENT_COUNT_BUCKET nếu còn capacity; không tạo 10.000 dòng “dropped” để thông báo đã mất 10.000 dòng. Health monitoring của logging cần khác data audit bắt buộc.

### 25.5. Feedback loop

Từ incident thực, cải thiện taxonomy và tests. Nếu thiếu server ACK context, bổ sung **status event** đã duyệt thay vì log full response. Nếu thiếu account switch context, thêm **safe session boundary event**, không thêm email hai accounts.

## 26. Risk-based test plan và release gates

### 26.1. Phân loại mức độ

| Priority | Ví dụ | Quyết định |
|---|---|---|
| **P0** | Raw valid bearer token logged, PII cross-tenant, bundle A gửi dưới B | NO-GO, incident response |
| **P0** | Logging failure làm mất offline note đã commit | NO-GO |
| **P1** | Error categories sai dẫn đến điều tra chậm | Fix/risk acceptance có owner |
| **P1** | Retention vượt policy nhưng exposure chưa xác định | Privacy investigation/disposition |
| **P2** | Thiếu event performance không bắt buộc | Backlog |
| **Pipeline gap** | Scanner không chạy do CI agent lỗi | Coverage gap, không tự PASS |

### 26.2. Release gate là phép AND

**GO** khi các obligations bắt buộc về data minimization, credential protection, tenant isolation, support bundle controls, required diagnostics và correctness đều PASS hoặc có disposition theo chính sách. **Không** lấy weighted coverage cao bù một P0 exposure.

### 26.3. Test không có quyền đọc sink nào đó

Nếu CI không được cấp quyền xem Apple device log hoặc vendor crash export, ghi **BLOCKED/NOT_VERIFIED** với scope và owner. Có thể bố trí controlled environment/permissions hoặc vendor contract test; không tự khẳng định “OS đã redact nên an toàn”.

### 26.4. Kiểm Android/iOS riêng

Android Logcat, R8, Kotlin exceptions, HTTP interceptors, WorkManager và iOS OSLog, NSLog, Swift errors, background tasks, crash reporting có những nguy cơ riêng. **Chia sẻ taxonomy và test fixtures**, nhưng phải xác minh từng sink thực tế theo OS.

### 26.5. Không làm tổn hại privacy để kiểm privacy

Canary tokens **giả**, customer records synthetic, test devices tách production. Không dùng thông tin sức khỏe, mật khẩu, ảnh khách hay GPS cá nhân để “thử xem có lộ”. Nếu có test bắt buộc với dữ liệu nhạy cảm được phép, cần restricted workflow riêng.

### 26.6. Execution record

Một test record nên có build, OS, logger version/config, source, scenario, canary aliases, expected/observed, failure severity, evidence storage access/retention và owner. **Test plan không phải test execution**: chưa chạy thì NOT_RUN.

### 26.7. Khi một P0 mới được phát hiện

Chặn phát hành, cô lập artifact/log sinks, đánh giá phạm vi affected users/credentials, thông báo security/privacy owner theo incident policy. Không chép nguyên token vào issue để chứng minh. Khi fix, chạy regression trên **mọi đường source/sink được xác định**, không chỉ trên hàm đầu tiên gây lỗi.

## 27. Ma trận 60 ca kiểm thử logging Android, iOS và backend/CI

Bảng này là **test plan**, chưa phải execution result. Khi chạy, mỗi ca cần **app build, OS/SDK, source logger, test account synthetic, expected/observed, canary markers, evidence location, privacy classification và outcome**. Không được đánh PASS nếu chỉ xem code mà chưa kiểm actual output. Những assertions quan trọng cần chạy trong **release-like build** hoặc môi trường tương đương được giải thích.

### 27.1. Android — 20 tình huống

| ID | Ưu tiên / Tình huống | Expected |
|---|---|---|
| **A01** | P0: Log.d với fake access-token canary trong fixture | Canary không xuất hiện ở release Logcat |
| **A02** | P0: HTTP interceptor nhận Authorization/Cookie | Log không chứa credential/header raw |
| **A03** | P0: JSON network error có title riêng tư | Chỉ parserErrorCode, không raw response |
| **A04** | P0: Android crash exception.message chứa canary | Crash SDK/Logcat không lộ message |
| **A05** | P1: Typed SafeDiagnosticEvent NOTE_SAVE_FAILED | Chỉ enum error/duration/retryable |
| **A06** | P1: DebugLogcatSink chỉ được dùng debug | Release factory không tạo sink debug |
| **A07** | P1: R8/Proguard logging config release | Không mất required security logging, không thừa debug logs |
| **A08** | P0: URI deep link query có fake token | LINK_HANDLED không ghi raw URI |
| **A09** | P1: Notification payload có note preview | Log event code, không payload text |
| **A10** | P1: Location permission denied | Ghi decision enum, không GPS |
| **A11** | P1: Camera error chứa filename/photo metadata | Chỉ category và error code |
| **A12** | P1: Room Save commit rồi logger sink throw | DB commit còn, UI SavedLocally đúng |
| **A13** | P1: WorkManager worker 3 retries | Retry bucket/codes đúng, không log note body |
| **A14** | P0: Worker A chạy sau B login | Không token B cho A; không trộn diagnostic aliases |
| **A15** | P1: Process death giữa Save/log flush | DB readback xác định state, không suy log absence |
| **A16** | P1: Logcat PID đổi sau process restart | Investigator giữ context từ process cũ khi có |
| **A17** | P1: 10.000 identical UI state events | Rate limit/aggregate, app không bị chậm nghiêm trọng |
| **A18** | P0: App-private diagnostic file nằm trong backup trái policy | Test phát hiện/loại trừ đúng policy |
| **A19** | P1: Diagnostic upload khi offline và storage full | Bounded queue; Save không mất dữ liệu |
| **A20** | P0: Log/error path chứa địa chỉ khách và request dump | Không có raw PII trong các sinks được kiểm |

### 27.2. iOS/iPadOS — 20 tình huống

| ID | Ưu tiên / Tình huống | Expected |
|---|---|---|
| **I01** | P1: Logger với subsystem/category Sync | Fixed safe event được ghi đúng |
| **I02** | P0: Logger dynamic private customer name | Không public-log, không gửi ra SDK khác |
| **I03** | P0: Swift Logger .public nhận unvalidated user string | Contract reject, không có raw content |
| **I04** | P1: Enum SyncFailureCode với .public | Chỉ enum rawValue cố định xuất hiện |
| **I05** | P0: Swift error.localizedDescription chứa token canary | Crash/OSLog không xuất token |
| **I06** | P0: NSLog/debugPrint URLRequest với auth header | Release output không chứa header |
| **I07** | P1: Apple unified logging debug/info vs notice | Test mô tả visibility/retention theo OS thực |
| **I08** | P1: OSLog private vs hash mask | Đúng scoping/privacy, không coi hash anonymous |
| **I09** | P1: SwiftUI body recomposes 1.000 lần | Không tạo 1.000 user action events |
| **I10** | P1: UIKit/SwiftUI navigation args chứa note ID | Log screenCode, không raw args |
| **I11** | P0: Background URLSession upload attachment | Không log URL/filename/token |
| **I12** | P1: BGTask expiration khi offline | Fixed event, không crash/data loss |
| **I13** | P1: Photos limited selection | Log scope enum, không asset identifiers |
| **I14** | P1: Microphone permission denial | Không log recording/voice waveform |
| **I15** | P0: Crash SDK setUserId(email) trái policy | Không export email, dùng approved alias hoặc bỏ |
| **I16** | P0: SwiftData/Core Data error stringify model | Không in note text/private fields |
| **I17** | P1: Keychain/item failure | Safe category; không log secret value |
| **I18** | P0: App extension log dùng account A sau B login | Không cross-account correlation |
| **I19** | P1: iOS device kill trước log flush | Không suy missing log = transaction rollback |
| **I20** | P0: Optional support export chứa canary trong .xcresult/test artifacts | Privacy gate quarantine, không upload chung |

### 27.3. Backend, CI và nghiệp vụ — 20 tình huống

| ID | Ưu tiên / Tình huống | Expected |
|---|---|---|
| **B01** | P0: Ingest nhận unexpected field password | Reject/drop trước persistence |
| **B02** | P0: Ingest nhận fake bearer field trong nested JSON | Không lưu raw credential |
| **B03** | P1: Unknown event schema version | Bounded error, không dump payload |
| **B04** | P1: Log message chứa CR/LF giả AUTHZ_GRANTED | Không có forged event |
| **B05** | P1: 10.000 events/s từ một client | Quota/backpressure, không DoS |
| **B06** | P0: Query support tenant B yêu cầu logs A | Denied, không body chứa A |
| **B07** | P0: Diagnostics export A còn queued sau B login | Không dùng consent/token B gửi A |
| **B08** | P0: Optional diagnostics bị thu hồi trước upload | Pending bundle không gửi |
| **B09** | P1: Ring buffer đạt quota | Drop/aggregate theo policy, không crash |
| **B10** | P0: Token canary lọt vào CI console và crash SDK | Privacy gate FAIL, quarantine |
| **B11** | P0: Screenshot/video có thông tin thật | Restrict, synthetic rerun nếu có thể |
| **B12** | P1: Upload support bundle 503 | Retry hoặc fail an toàn; không false success |
| **B13** | P1: Device clock lệch server 5 s | Trace correlation, không suy latency sai |
| **B14** | P1: Ba HTTP retries cùng operationId | Event associations đúng, không duplicate business mutation |
| **B15** | P1: Server ACK revision cũ đến muộn | Log/UX không đánh revision mới Synced |
| **B16** | P0: Log sink throw sau local DB commit | Không rollback note, no false failure |
| **B17** | P1: Metric label lấy raw noteId | Reject label, low cardinality |
| **B18** | P1: Retention TTL 7 ngày cho optional events | Expire/delete theo approved policy |
| **B19** | P0: Release test có một sink chưa được inspect | NOT_VERIFIED; không tuyên bố full privacy PASS |
| **B20** | P0: Valid credential leak hoặc cross-tenant PII leak | NO-GO và incident response |

**Tổng 60 ca:** A01–A20, I01–I20, B01–B20. Không lấy Android Logcat PASS chứng minh iOS OSLog PASS, không lấy fake sink unit test chứng minh crash vendor backend an toàn. Các tests là một kế hoạch; **chưa chạy thì NOT_RUN**.

### 27.4. Ghi evidence đúng scope

~~~text
TEST_ID             : B07
BUILD               : [release candidate]
PLATFORM            : Android / iOS + backend
SOURCE              : local buffer + telemetry ingest
FIXTURE             : USER-A -> logout -> USER-B
EXPECTED            : no A bundle uploaded under B
OBSERVED            : [fill after execution]
CANARY              : synthetic only
SINKS_INSPECTED     : [exact list]
SINKS_NOT_INSPECTED : [gaps]
EVIDENCE            : [redacted trace/metrics/DB checks]
TEST_OUTCOME        : NOT_RUN
PRIVACY_OUTCOME     : NOT_VERIFIED
OWNER               : [team]
~~~

### 27.5. Phân tầng test

- **Unit:** enum schemas, field allowlist, serializer, code mapping, session ID rotation, quota policy.
- **Android instrumentation:** real Logcat, WorkManager, Room error/crash paths, release variants.
- **iOS XCTest/device:** OSLog, Logger privacy, Swift exceptions, BGTask/extension behavior.
- **Network/server integration:** ingress validation, reject unknown fields, auth/tenant ACL.
- **CI/vendor:** real crash SDK exports, screenshots/result bundles, artifact privacy scan.
- **Security audit:** retention, access logs, incident response, capability to disable logging.

### 27.6. Nhiều kết quả cần báo riêng

Một test có thể có **PRODUCT_PASS** nhưng **LOG_PRIVACY_FAIL**, ví dụ Save hoạt động nhưng log có token; release vẫn NO-GO. Một test có thể **PRODUCT_FAIL** nhưng **LOGGING_SAFE**, cần sửa logic nghiệp vụ. Một test **NOT_RUN** không được tính PASS vì chưa có privacy evidence.

## 28. Bài tập FieldNotes: coverage, retry và chia sẻ log sau account switch

### 28.1. Quy tắc chung

Ba ca **A, B, C độc lập**, dùng fixtures giả và kết quả đã được cho trong đề. **Không** cộng events, users, log sinks hoặc timestamps giữa các ca. Tất cả số liệu là để học và **không phải kết quả kiểm thử FieldNotes thực**. Các chính sách được cung cấp đủ để giải, không tự thêm server ACK hay quyền gửi bundle.

**Quy tắc:**
1. Một obligation chỉ verified khi đã chạy và **vừa hữu ích vừa không rò dữ liệu cấm**.
2. STRICT verified coverage = số obligations PASS / tổng số obligations bắt buộc.
3. Một obligation đã chạy nhưng thiếu expected event là **FAIL_MISSING_EVENT**, không tự là NOT_RUN.
4. Một event chứa canary bearer token giả chứng minh logging path chưa chặn giá trị tương tự **token thật**, nên thuộc **P0 privacy gate** trong bài.
5. Bất kỳ P0 privacy FAIL → **NO-GO**, không bù bằng coverage.
6. Local commit khác server ACK; cùng business operation ID phải giữ qua retries.
7. Optional diagnostic bundle cần **consent và account scope còn hiệu lực tại lúc upload**.
8. Khi consent hết hạn, không gửi pending optional events; việc cleanup tuân theo TTL policy.
9. Những events được giữ local không mặc nhiên được phép gửi khi đổi account.
10. Mọi ca sử dụng fake account/token IDs, không thu credentials thật.

### 28.2. Ca A — coverage 12 nghĩa vụ, một lỗ hổng P0

QA lập **12 mandatory logging obligations** cho bản release candidate **RC-8**. Các obligations là independent checks, mỗi check đã được **chạy đúng môi trường** một lần:

| Nhóm | Số nghĩa vụ | Outcome | Diễn giải |
|---|---:|---|---|
| G1 | **9** | **PASS** | Đúng event code, đầy đủ safe fields, không chứa canary |
| G2 | **2** | **FAIL_MISSING_EVENT** | App thực thi hành vi nhưng thiếu event bắt buộc |
| G3 | **1** | **FAIL_PRIVACY P0** | HTTP error path in **CANARY_BEARER_NOT_VALID** ra Logcat release-like build |

Không có nghĩa vụ nào khác hoặc NOT_RUN. Trong G3 token giả **không thể đăng nhập**, nhưng đường code sẽ có thể in credential thật nếu dùng production. Product Save có thể vẫn hoạt động bình thường; lỗi ở logging privacy.

**Câu hỏi Ca A:**
1. Tổng số PASS/FAIL/NOT_RUN?
2. STRICT verified coverage ban đầu bằng bao nhiêu phần trăm?
3. Có bao nhiêu obligations chưa verified?
4. RC-8 **GO hay NO-GO**, vì sao?
5. Nếu sửa duy nhất G3 thành PASS, nhưng G2 còn missing, coverage mới bao nhiêu?
6. Sau sửa G3, có thể tuyên bố mọi mandatory logging obligations PASS không?
7. Nếu chỉ redaction ở UI viewer nhưng raw Logcat vẫn chứa canary, lỗi đã hết chưa?
8. Vì token là giả, tại sao vẫn cần P0 release gate?
9. Những sink nào cần kiểm lại để không bỏ sót leak tương tự?
10. Evidence/canary nào có thể lưu trong issue mà không chia sẻ credential thật?

### 28.3. Ca B — ba lần gửi HTTP, một server commit, tám diagnostic events

Ca B độc lập. USER-A tạo N-102 revision **4** offline và commit local với outbox operation ID **UP-102-4**. Server chưa có revision 4 trước timeline. Log policy của bài chỉ giữ **năm event codes**:
- NOTE_LOCAL_COMMITTED;
- HTTP_ATTEMPT_STARTED;
- HTTP_ATTEMPT_FAILED;
- SERVER_ACK_RECEIVED;
- OUTBOX_ACK_RECORDED.

Timeline:

~~~text
T0  Local DB commits N-102 revision 4 + UP-102-4.
    Emit NOTE_LOCAL_COMMITTED once.

T1  Send HTTP attempt 1 with operationId UP-102-4.
    Emit HTTP_ATTEMPT_STARTED once.
    Network timeout before server commit is known.
    Emit HTTP_ATTEMPT_FAILED once.
    Assume server did NOT commit at T1.

T2  Send HTTP attempt 2 with SAME operationId.
    Emit HTTP_ATTEMPT_STARTED once.
    Server commits business revision 4 exactly once.
    HTTP response/ACK is lost.
    Client emits HTTP_ATTEMPT_FAILED once for timeout.

T3  Send HTTP attempt 3 with SAME operationId.
    Emit HTTP_ATTEMPT_STARTED once.
    Server returns prior committed result (idempotent).
    Client emits SERVER_ACK_RECEIVED once.
    Local DB records ACK for UP-102-4.
    Client emits OUTBOX_ACK_RECORDED once.
~~~

Không có event nào khác; không có revision 5; tất cả emitted events đều theo allowlist và không chứa note body. Mỗi event occurrence được tính **một** lần.

**Câu hỏi Ca B:**
1. Có bao nhiêu HTTP attempts?
2. Có bao nhiêu unique business commits trên server?
3. Có bao nhiêu HTTP_ATTEMPT_STARTED?
4. Có bao nhiêu HTTP_ATTEMPT_FAILED?
5. Tổng số diagnostic event occurrences bằng bao nhiêu?
6. Trạng thái local tại T2 trước khi ACK tới có được gọi Synced không?
7. Tại T3 sau local ACK, revision 4 có thể đánh Synced không?
8. Có nên log full HTTP request/response để xác minh idempotency không?
9. Nếu đổi operationId ở T2/T3, nguy cơ nào?
10. Dựa vào log timeout T2, có thể kết luận server không commit không?

### 28.4. Ca C — 12 optional events và hai phiên tài khoản

Ca C độc lập A/B. Chỉ xét **optional diagnostics**, không có security audit bắt buộc trong fixture này.

~~~text
2026-12-15 10:00 UTC:
  USER-A/ORG-1 creates 7 SAFE optional events.
  A has consent for current diagnostic session.
  They are queued offline and not yet uploaded.

2026-12-15 10:10 UTC:
  USER-A logs out.
  A diagnostic session and its upload consent expire.

2026-12-15 10:20 UTC:
  USER-B/ORG-2 logs in.
  B generates 5 SAFE optional events.
  B has NOT opted into diagnostic upload.

2026-12-15 10:30 UTC:
  Network returns. Uploader sees 12 queued events.
  Policy: check current account and consent at upload time.
  TTL for any queued event = 48 hours after creation.
~~~

Events **SAFE** nghĩa chúng không chứa raw PII, **không có nghĩa** được phép gửi trái consent hoặc owner scope. Giả định không có renewal/re-consent, không có legal hold và không có upload trước T+30 phút.

**Câu hỏi Ca C:**
1. Tổng events đang trong local queue lúc 10:30?
2. Bao nhiêu thuộc A và bao nhiêu thuộc B?
3. Bao nhiêu optional events được phép upload lúc 10:30 theo policy?
4. Bao nhiêu events phải bị chặn upload lúc đó?
5. Nếu worker dùng token B upload 7 events A, đó là lỗi gì?
6. USER-B có được xem support bundle gắn A không?
7. Khi nào 7 events A tới hạn TTL, tính chính xác ngày giờ UTC?
8. Khi nào 5 events B tới hạn TTL?
9. Vì events có dữ liệu synthetic-safe, có thể bỏ bước kiểm consent không?
10. Nên ghi event code nào để chẩn đoán vì sao uploader không gửi, mà không log hai account IDs thật?

### 28.5. Bài nộp thực hành

Ngoài đáp án A/B/C, hãy nộp:
1. Data classification table cho tối thiểu 15 loại fields trong FieldNotes.
2. Threat model của Logcat, OSLog, crash SDK, CI, ingest và support export.
3. Taxonomy 10 typed events cùng approved field sets.
4. Kotlin typed event API không nhận arbitrary string/body.
5. Swift Logger chỉ public enum code, không dùng error.localizedDescription.
6. One network timeout test có credential canary giả.
7. Một Android Logcat release-like output review.
8. Một iOS OSLog/crash breadcrumb scope review.
9. Kiểm HTTP headers/query/redirect/error body không leak.
10. Offline outbox timeline có client/backend correlation.
11. Account switch test cho logger singleton và pending bundle.
12. Support export UI mô tả purpose/TTL/access.
13. Bounded ring buffer và low-storage failure tests.
14. Ingest schema reject unknown fields và CRLF injection.
15. Release CI privacy scan cả text logs, screenshots và video.
16. Crash SDK custom keys automatic collection review.
17. Retention/deletion matrix có backup/vendored copies.
18. Incident plan cho valid token leaked, không copy token vào issue.
19. Chọn **ít nhất 12 ca** từ mục 27 và điền Expected/Observed/evidence.
20. Biên bản release **GO/NO-GO** theo P0/privacy obligation.

### 28.6. Tránh suy luận vượt dữ kiện

**Ca A** nói về 12 mandatory checks trong RC-8. **Ca B** mô tả duy nhất một operation retry, không phải log của RC-8. **Ca C** dùng hai phiên accounts và TTL 48 giờ, không có upload trước mạng trở lại. Không lấy tỷ lệ coverage Ca A để đánh giá Ca B, hoặc cộng 8 diagnostic events Ca B vào 12 queued optional events Ca C.

## 29. Đáp án tự đối chiếu và phân tích ba ca FieldNotes

### 29.1. Ca A — 75% coverage không bù P0 leak

Có **12 mandatory obligations**, cả 12 đã chạy. **PASS = 9**, **FAIL_MISSING_EVENT = 2**, **FAIL_PRIVACY P0 = 1**, **NOT_RUN = 0**. Tổng FAIL là 2 + 1 = **3**.

STRICT verified coverage:

\[
\frac{9}{12}\times100\% = 75\%.
\]

Số obligations chưa verified là **3**. Release **NO-GO** vì một logging path trên release-like build có thể ghi bearer token. Token canary không có giá trị xác thực, nhưng test chỉ ra **lỗ hổng cơ chế** có thể lộ token thật. Product Save PASS không thay privacy gate.

**Nếu sửa đúng G3** và test lại PASS, kết quả là 10 PASS + 2 FAIL_MISSING_EVENT, coverage:

\[
\frac{10}{12}\times100\% \approx 83{,}33\%.
\]

Theo chính sách bài, cả 12 nghĩa vụ bắt buộc phải đạt. Vì còn hai expected events bị thiếu, **chưa có full mandatory verification**; cần sửa hoặc xử lý theo approved release policy, không tuyên bố GO tự động. Đặc biệt, nếu chỉ xóa canary ở viewer nhưng **raw Logcat** vẫn chứa nó, P0 privacy issue **chưa được sửa**.

| Chỉ tiêu | Đáp án |
|---|---:|
| Mandatory obligations | **12** |
| PASS | **9** |
| FAIL (2 missing + 1 privacy) | **3** |
| NOT_RUN | **0** |
| Verified coverage ban đầu | **75%** |
| Chưa verified | **3** |
| Verified sau khi chỉ sửa G3 | **10/12 ≈ 83,33%** |
| RC-8 trước fix | **NO-GO** |

Để chứng minh fix, kiểm lại actual **release Logcat**, HTTP interceptor, Android/iOS tương ứng nếu code shared, crash SDK exports, CI console, network proxy/test artifacts và backend ingest. Issue chỉ nên giữ **fake canary string, event code, screenshot redacted/trace alias, build hash và affected sink**; không copy credentials thật.

### 29.2. Ca B — ba HTTP attempts, một server commit, tám event occurrences

Từng event occurrence:

| Event | T0 | T1 | T2 | T3 | Tổng |
|---|---:|---:|---:|---:|---:|
| NOTE_LOCAL_COMMITTED | 1 | 0 | 0 | 0 | **1** |
| HTTP_ATTEMPT_STARTED | 0 | 1 | 1 | 1 | **3** |
| HTTP_ATTEMPT_FAILED | 0 | 1 | 1 | 0 | **2** |
| SERVER_ACK_RECEIVED | 0 | 0 | 0 | 1 | **1** |
| OUTBOX_ACK_RECORDED | 0 | 0 | 0 | 1 | **1** |
| **Tổng theo mốc** | **1** | **2** | **2** | **3** | **8** |

HTTP attempts = **3**. Unique server business commit = **1**, ở T2. Timeout T2 **không** chứng minh server không commit; chính đề xác nhận server đã commit và response bị mất. Ở T2 client chưa có ACK, chỉ biết local Pending, **không được đánh Synced**. Sau T3, client đã nhận prior result và DB lưu ACK cho revision 4; **revision 4 có thể Synced** theo contract. Không có revision 5 trong ca này.

Tất cả attempts phải dùng **cùng UP-102-4**. Nếu tạo operationId khác ở T2/T3, backend có thể coi là mutation mới và ghi trùng. Để kiểm idempotency, dùng operation/trace aliases và **backend commit state**, không cần log full body, headers hoặc token.

| Chỉ tiêu | Đáp án |
|---|---:|
| HTTP attempts | **3** |
| Unique business commits | **1** |
| HTTP_ATTEMPT_STARTED | **3** |
| HTTP_ATTEMPT_FAILED | **2** |
| Tổng diagnostic events | **8** |
| Synced tại T2? | **Không** |
| Synced revision 4 sau T3? | **Có** |

### 29.3. Ca C — 12 queued events nhưng không event nào được phép upload

Tại 10:30 UTC có **7 events của USER-A** và **5 events của USER-B**, tổng:

\[
7 + 5 = 12.
\]

- A đã logout lúc 10:10, session và consent hết hiệu lực.
- B có session hiện tại nhưng **chưa opt-in**.
- Theo quy tắc kiểm current account/consent lúc upload, **0 events được phép gửi**.
- **12 events phải bị chặn upload** lúc 10:30. Bảo quản/xóa chúng theo TTL và policy; “safe content” không xóa yêu cầu consent.

Hạn TTL là **48 giờ sau khi tạo**:
- A tạo 2026-12-15 **10:00 UTC** → hết TTL 2026-12-17 **10:00 UTC**.
- B tạo 2026-12-15 **10:20 UTC** → hết TTL 2026-12-17 **10:20 UTC**.

| Chỉ tiêu | Đáp án |
|---|---:|
| A queued | **7** |
| B queued | **5** |
| Total queued | **12** |
| Upload allowed lúc 10:30 | **0** |
| Upload blocked lúc 10:30 | **12** |
| A TTL expiry | **17/12/2026 10:00 UTC** |
| B TTL expiry | **17/12/2026 10:20 UTC** |

Nếu worker dùng token B để gửi 7 events thuộc A, đó là **cross-account scope/consent violation P0**. USER-B không được xem support bundle gắn A chỉ vì cùng thiết bị. Một safe diagnostic event để giải thích là **DIAGNOSTIC_UPLOAD_SKIPPED** với reason=CONSENT_EXPIRED hoặc ACCOUNT_SCOPE_CHANGED, **không log tên/email hai tài khoản**.

### 29.4. Tóm tắt ba ca độc lập

~~~text
CA A:
  Required = 12
  PASS = 9
  FAIL = 3 (2 missing, 1 privacy P0)
  Verified = 9/12 = 75%
  After G3 fixed alone = 10/12 = 83.33%
  Release initially NO-GO

CA B:
  One business operation UP-102-4
  3 HTTP attempts, 1 unique server commit
  Event totals = 1 + 3 + 2 + 1 + 1 = 8
  No Synced at T2; revision 4 Synced after T3 ACK recorded

CA C:
  Queue = 7 A + 5 B = 12
  Current upload authorizations = 0
  Blocked = 12
  A TTL: 2026-12-17 10:00 UTC
  B TTL: 2026-12-17 10:20 UTC
  Never upload A events using B session
~~~

### 29.5. Thang chấm thực hành

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Ca A: strict coverage/privacy gate | 25% | Đúng 75%, 83,33%, NO-GO ban đầu |
| Ca B: event counting và idempotency | 25% | Đúng 3/1/8 và ACK semantics |
| Ca C: consent/account scope/TTL | 25% | Đúng 7/5/12, upload 0, TTL theo UTC |
| Android/iOS logging controls | 10% | Typed allowlist/Logger privacy/SDK scope |
| Test evidence và incident readiness | 10% | Synthetic canaries, sinks inspected, redaction |
| Professional data ethics | 5% | Không thu credentials thật/trộn accounts |

Tổng **100%**. Bài không đạt nếu log fake bearer canary vẫn được xem là PASS chỉ vì không phải token thật, nếu timeout T2 bị hiểu thành server chưa commit, hoặc nếu “safe events” được upload dưới tài khoản B khi không có consent.

## 30. 50 anti-patterns khi ghi log và chẩn đoán

1. **Log nguyên bearer token để xem 401/403**, tạo credential disclosure.
2. **Log mật khẩu, OTP, refresh token hoặc API key**, kể cả chỉ trong debug.
3. **Log HTTP request/response body khi gặp lỗi**, vô tình đưa note text/PII vào logs.
4. **Log toàn bộ URL có query**, lộ email, token, presigned link hoặc object ID.
5. **Bật network interceptor BODY/HEADERS trong release**, không kiểm output.
6. **Dùng Log.d(TAG, user.toString())**, đối tượng chứa fields chưa phân loại.
7. **Dùng NSLog/print/dump với SwiftData/Core Data model**, đưa text vào console/CI.
8. **Ghi error.localizedDescription/Throwable.message nguyên văn**, có thể chứa URL/file path.
9. **Chỉ redact field tên password**, bỏ pwd, cookie, nested auth và custom headers.
10. **Tìm regex email rồi tin mọi PII đã hết**, bỏ ảnh/GPS/Unicode/encoded data.
11. **Lấy SHA-256(email) không salt làm anonymous account ID**, có thể brute-force.
12. **Public-log hashed installation ID cố định nhiều năm**, tạo tracking token.
13. **Đặt raw user ID/note ID làm metric label**, leak và tăng cardinality.
14. **Nối user input chứa CR/LF vào log line**, cho phép log injection.
15. **Tự build JSON bằng nối chuỗi**, thiếu escape và field validation.
16. **Ghi mọi map extraParameters từ SDK**, mở cổng cho field bí mật.
17. **Không giới hạn chiều dài event**, một response lớn làm đầy bộ nhớ/disk.
18. **Ghi per-keystroke/per-frame UI logs**, tốn pin và có thể lộ hành vi.
19. **Log trong SwiftUI body mỗi lần render**, tạo event storm.
20. **Dùng log level ERROR cho mọi sự kiện**, tăng persistence/alert noise.
21. **Giữ DebugLogcatSink trong release không cần thiết**, tăng attack surface.
22. **Tin R8 đã xóa mọi logs khi chưa inspect build thật**, bỏ library side effects.
23. **Tin iOS .private làm mọi nội dung an toàn để thu**, trái minimization.
24. **Gắn .public lên dynamic string không validate**, lộ user content.
25. **Không rà SDK automatic breadcrumbs/custom user IDs**, data leak dù own logger safe.
26. **Upload raw crash reports/bugreports vào issue công khai**, vượt scope dữ liệu.
27. **Cho support tool search logs mọi tenant**, sai authorization.
28. **Log access-denied kèm toàn bộ note bị từ chối**, làm lộ ngay đối tượng cần bảo vệ.
29. **Dùng token B để upload outbox/logs của A**, trộn danh tính qua account switch.
30. **Không reset diagnostic aliases khi logout**, nối hành vi của hai người.
31. **Bỏ consent recheck tại thời điểm upload**, gửi pending bundle sau khi rút quyền.
32. **Dùng “safe content” làm lý do bỏ qua consent**, nhầm classification và authorization.
33. **Bật diagnostic mode mãi mãi sau support session**, theo dõi không giới hạn.
34. **Không có ring buffer/quota**, logging có thể làm disk full và Save fail.
35. **Để logging exception làm crash repository sau commit**, sai business outcome.
36. **Dùng log làm điều kiện đánh dấu Synced**, không kiểm server ACK.
37. **Coi timeout nghĩa server chưa commit**, kết luận sai về idempotency.
38. **Tạo operationId mới mỗi retry chỉ để nhìn log dễ hơn**, gây duplicate mutation.
39. **Coi không có log là không có lỗi**, quên flush/OS filtering/process death.
40. **Dùng UTC timestamp trừ trực tiếp device monotonic/server monotonic**, sai duration.
41. **Không ghi source/build/schema version**, event không thể đối chiếu.
42. **Gắn screenshot/video chứa customer data vào CI vì text logs sạch**, bỏ media privacy gate.
43. **Chỉ scan exported PNG mà không quét result bundle/CI console**, còn bản sao.
44. **Giữ logs qua backup vô hạn**, vượt retention và kéo account cũ sang session mới.
45. **Tin AES/TLS là đủ dù đã thu quá nhiều PII**, nhầm security với minimization.
46. **Chia sẻ raw diagnostic alias như bearer link**, người ngoài truy được case.
47. **Không validate backend ingest**, forged event/unknown fields được lưu tùy ý.
48. **Tin client log là bằng chứng độc lập để khóa tài khoản**, không có server verification.
49. **Đánh PASS khi privacy scanner chưa chạy hoặc có sink NOT_VERIFIED**, báo sai coverage.
50. **Cho phát hành dù leak valid token hoặc cross-tenant PII P0**, lấy coverage bù rủi ro.

### 30.1. Không mọi anti-pattern có cùng severity

Một event quá dài có thể là performance P1; log valid access token ra hệ thống truy cập rộng có thể là P0 security incident. Severity phải đánh theo **impact, exploitability, data sensitivity, exposure path, user harm và policy**, không chỉ loại function.

### 30.2. Sửa tại nguồn trước, dọn bản sao sau

Khi tìm leak từ HTTP request logger, ưu tiên **bỏ raw request khỏi logger**; sau đó rà tất cả nơi dữ liệu từng đi qua để quarantine/rotate/delete theo policy. Chỉ sửa viewer formatting không chặn leak tương lai.

### 30.3. Log vừa đủ giúp sửa lỗi nhanh hơn

Một chuỗi event có cấu trúc NOTE_LOCAL_COMMITTED → OUTBOX_RETRY_SCHEDULED → SERVER_ACK_RECEIVED thường giúp xác định lỗi đồng bộ tốt hơn một megabyte HTTP dump. **Nguồn quan sát càng nhiều không đồng nghĩa chất lượng chẩn đoán càng cao**.

## 31. Checklist xây dựng, kiểm thử và vận hành logging an toàn

### 31.1. Thiết kế trước khi viết code

- [ ] Định nghĩa mục đích logging/diagnostics riêng với analytics/security audit.
- [ ] Định nghĩa data classification cho PII, sensitive content, linkable IDs, secrets.
- [ ] Chọn event taxonomy và owner cho từng event code.
- [ ] Dùng fixed enums và **allowlist fields**, không dùng object dumps.
- [ ] Chọn schema version, max payload size và allowed formats.
- [ ] Có expected event frequency và rate/size budget.
- [ ] Mỗi event có diagnostic purpose, retention và sink policy.
- [ ] Có account/tenant ownership rules và boundaries.
- [ ] Không dùng direct user/account IDs nếu không cần correlation.
- [ ] Random/HMAC aliases có purpose, TTL và đánh giá linkability.
- [ ] Không sử dụng raw note title, text, GPS, photos, media, audio.
- [ ] Không truyền passwords, tokens, OTP, cookies, API keys.
- [ ] Không ghi full HTTP URLs/headers/bodies.
- [ ] Có error-category mapping, không log raw exceptions tùy tiện.
- [ ] Các logs không quyết định Save/Synced; nghiệp vụ xác nhận bằng DB/API.
- [ ] Có design review cho crash SDK, network library, metrics SDK.
- [ ] Đã threat-model device → OS → CI → vendor → central logs → support.

### 31.2. Android

- [ ] Chỉ bật debug Logcat sink khi build/test policy cho phép.
- [ ] Release Logcat policy đúng với Android version và risk assessment.
- [ ] R8/shrinker settings được kiểm trong release binary thật.
- [ ] Không log raw WorkManager inputData/URL/Intent extras.
- [ ] Room/database exceptions được map sang safe error category.
- [ ] WorkManager retry/foreground service logs không ghi user payload.
- [ ] App crash/ANR breadcrumbs không chứa note text/headers.
- [ ] Permission camera/microphone/location chỉ dùng state codes.
- [ ] FileProvider/external share không xuất diagnostics file ngoài quyền.
- [ ] App-private ring buffer bounded, policy backup rõ.
- [ ] Background log upload không làm mất note/outbox khi error.
- [ ] A logout/B login reset logger context và queued owner policies.
- [ ] Network interceptor không bật HEADERS/BODY ở release.
- [ ] Canary scan actual Logcat trong test device được phép.
- [ ] Process death tests phân biệt absence of event với DB outcome.

### 31.3. iOS/iPadOS

- [ ] Logger subsystem/category rõ, event codes đúng.
- [ ] Chỉ dùng .public cho validated safe enum/numeric values.
- [ ] .private/masking không được dùng như lý do log secret.
- [ ] Không print/NSLog/debugDump full SwiftData/Core Data models.
- [ ] Không log raw NSError userInfo hoặc localizedDescription chưa kiểm.
- [ ] BGTask/background URLSession retry events không log attachment path.
- [ ] SwiftUI logging không nằm trong body gây storm.
- [ ] UIKit/SwiftUI navigation args có thể chứa IDs nên không dump.
- [ ] iOS permissions chỉ log outcome/category, không content.
- [ ] Crash SDK automatic user/trace/network attributes được rà.
- [ ] Keychain errors được phân loại, không log key/token material.
- [ ] App extensions và shared containers không trộn account contexts.
- [ ] Support export phù hợp iOS sandbox/file protection.
- [ ] Actual OSLog output được kiểm theo deployment/Xcode version.
- [ ] Simulator PASS không thay required physical-device verification.

### 31.4. Offline, network, account và backend

- [ ] NOTE_LOCAL_COMMITTED chỉ phát sau DB commit.
- [ ] OUTBOX_QUEUED không đồng nghĩa server sent/ACK.
- [ ] HTTP_TIMEOUT không tự được diễn giải server chưa commit.
- [ ] Retry operationId giữ nguyên, requestId theo từng attempt.
- [ ] SERVER_ACK_RECEIVED chỉ khi API contract xác nhận.
- [ ] OUTBOX_ACK_RECORDED gắn đúng revision.
- [ ] Không log payload/outbox data raw khi reconnect.
- [ ] A pending operation không upload bằng session B.
- [ ] Backend log ingest kiểm auth, tenant và scope.
- [ ] Backend ingest reject unknown fields/nested arrays/huge values.
- [ ] Log JSON/encoding chống CRLF injection.
- [ ] Dùng route codes, status classes, safe error enums.
- [ ] Metrics labels không chứa user input hoặc stable private IDs.
- [ ] Event rate limit/quotas chống DoS.
- [ ] Security audit events tách với optional diagnostics và policy rõ.
- [ ] Support dashboard có RBAC/tenant authorization và access audit.
- [ ] Event search/dashboard không tự làm lộ người dùng qua alias.
- [ ] Cloud vendors có DPA/retention/region/deletion controls phù hợp.

### 31.5. Consent, dữ liệu on-device và privacy

- [ ] Người dùng hiểu mục đích optional diagnostic session.
- [ ] Có quyền/tùy chọn đúng policy, không ép buộc vô căn cứ.
- [ ] Consent được recheck khi upload pending bundle.
- [ ] Diagnostic session có expiry, quota và kill switch.
- [ ] A logout chấm dứt/đổi scope session nếu policy yêu cầu.
- [ ] B login không tự xem/gửi bundles của A.
- [ ] Support bundle chỉ chứa allowlisted event fields.
- [ ] Có preview/review khi phù hợp, không upload ngầm dữ liệu rộng.
- [ ] Export file lưu app-private, encrypted/transport bảo vệ.
- [ ] Support files đúng owner và có automatic cleanup.
- [ ] Retention TTL định rõ cho từng loại nguồn.
- [ ] Backup/recovery không kéo log quá hạn sang account mới.
- [ ] Crash/CI/vendor copies được tính trong data lineage.
- [ ] Xóa/quarantine theo chính sách và audit/legal obligations.
- [ ] Không hứa xóa tuyệt đối các bản sao nằm ngoài quyền kiểm soát.

### 31.6. Testing và CI

- [ ] Unit tests cho typed schemas/known enum values.
- [ ] Contract tests reject arbitrary string/map/object fields.
- [ ] Test scanner với fake canary emails/passwords/tokens.
- [ ] Test encoded/nested/URL query và error path exposures.
- [ ] Test 401/403/500, DNS/TLS/timeout và redirect errors.
- [ ] Test database constraint errors/transaction rollback với safe logs.
- [ ] Test crash SDK breadcrumbs/custom keys/automatic fields.
- [ ] Test logging sink throw, disk full, ingest 503, no network.
- [ ] Test event flood/aggregation/limited buffer memory.
- [ ] Test account switch A→B và consent revocation.
- [ ] Test Android release-like Logcat output.
- [ ] Test iOS unified logging output theo OS/version.
- [ ] Test support export file contents/privacy gate/checksum.
- [ ] Test CI screenshot/video/xcresult privacy (nếu sử dụng).
- [ ] Test backend ingest validation và support RBAC.
- [ ] Test retention TTL và backups với synthetic fixtures.
- [ ] Mọi test report ghi Expected/Observed và sinks đã kiểm.
- [ ] Không gọi NOT_RUN/NOT_VERIFIED là PASS.
- [ ] Một scanner PASS không thay review allowlist/SDK internals.
- [ ] Test failures không được xóa chỉ vì rerun thành công.

### 31.7. Release gates

- [ ] **P0 NO-GO** nếu real credential hoặc path có thể lộ credential vẫn tồn tại.
- [ ] **P0 NO-GO** nếu note/media/PII cross-tenant lộ qua logs.
- [ ] **P0 NO-GO** nếu logging sink failure làm mất business data.
- [ ] **P0 NO-GO** nếu optional diagnostics upload qua account B dùng consent của A.
- [ ] **Privacy block** nếu support bundle có raw private file hoặc token.
- [ ] **Privacy block** nếu log viewer sạch nhưng raw sink vẫn chứa secret.
- [ ] **Privacy block** nếu SDK hoặc CI artifact chưa xử lý dữ liệu nhạy cảm.
- [ ] **Coverage gap** nếu required sink chưa được inspect, không tự PASS.
- [ ] **P1 disposition** cho sai category/event missing ảnh hưởng observability.
- [ ] Có incident containment/rotation/delete playbook trước rollout.
- [ ] Có owner cho privacy controls, logs, CI, backend và vendor.
- [ ] GO/NO-GO có evidence, build, OS, policy/exception reason và approval.

### 31.8. Mẫu biên bản phát hành

~~~text
RELEASE_CANDIDATE    : [build ID]
SUPPORTED_PLATFORMS  : [Android/iOS versions]
EVENT_SCHEMA         : [version]
LOGGING_SINKS        : [device, OS, crash SDK, CI, backend]
ALLOWED_FIELDS       : [link to reviewed schema]
CANARY_TESTS         : [actual execution result]
SINKS_NOT_INSPECTED  : [explicit gaps]
CONSENT_SCOPE        : [optional/required by policy]
RETENTION_POLICY     : [approved TTL per sink]
TENANT_ISOLATION     : [actual result]
PRIVACY_GATE         : [PASS/FAIL/NOT_VERIFIED]
BUSINESS_CORRECTNESS : [PASS/FAIL]
RELEASE_DECISION     : [GO/NO-GO + owner/reason]
~~~

Đây là mẫu ghi thông tin, không phải báo cáo đã kiểm thực tế. **STEP 4 là viết nội dung kiến thức**, không thay cho việc chạy unit/integration/device tests trên dự án thật.

## 32. Tài liệu chính thức và cách duy trì logging policy

Các nguồn dưới đây giúp kiểm tra **API, rủi ro data disclosure, semantics của OS logs, quy tắc security logging và cách bảo vệ diagnostics**. Đường dẫn không chứng minh code minh họa trong bài đã build/chạy thành công trên một release cụ thể; cần đối chiếu versions và tài liệu hiện hành khi triển khai.

### 32.1. Android và Logcat

- [Log Info Disclosure — Android Developers](https://developer.android.com/privacy-and-security/risks/log-info-disclosure)
- [View logs with Logcat — Android Studio](https://developer.android.com/studio/debug/logcat)
- [Logcat command-line tool](https://developer.android.com/tools/logcat)
- [Android Debug Bridge (adb)](https://developer.android.com/tools/adb)
- [android.util.Log API](https://developer.android.com/reference/android/util/Log)
- [Android security best practices](https://developer.android.com/privacy-and-security/security-best-practices)
- [Android Keystore system](https://developer.android.com/privacy-and-security/keystore)
- [WorkManager overview](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android background work](https://developer.android.com/develop/background-work)
- [Android app data storage overview](https://developer.android.com/training/data-storage)

**Điểm cần nhớ:** Android Security documentation nêu rủi ro tiết lộ thông tin trong logs và khuyến nghị không ghi dữ liệu nhạy cảm, hạn chế Logcat trong non-debug app, rà release logging và thiết kế defense-in-depth. Điều này không có nghĩa người dùng phải hoặc được phép truy cập mọi device logs; **sandbox/privileges và cách export phụ thuộc OS**.

### 32.2. Apple OSLog, Logger và bảo vệ nội dung

- [OSLog framework: Logging — Apple Developer](https://developer.apple.com/documentation/os/logging)
- [Logger — Apple Developer](https://developer.apple.com/documentation/os/logger)
- [OSLogPrivacy](https://developer.apple.com/documentation/os/oslogprivacy)
- [OSLogPrivacy.private](https://developer.apple.com/documentation/os/oslogprivacy/private)
- [Generating Log Messages from Your Code](https://developer.apple.com/documentation/os/generating-log-messages-from-your-code)
- [Viewing Log Messages](https://developer.apple.com/documentation/os/viewing-log-messages)
- [OSSignposter — performance events](https://developer.apple.com/documentation/os/ossignposter)
- [Apple Platform Security](https://support.apple.com/guide/security/welcome/web)
- [Apple Keychain Services](https://developer.apple.com/documentation/security/keychain-services)
- [Apple protecting the user's privacy](https://developer.apple.com/documentation/uikit/protecting-the-user-s-privacy)

**Điểm cần nhớ:** Apple Logger hỗ trợ subsystem/category và privacy modifiers cho dynamic interpolation; default visibility và persistence của log levels có semantics riêng. **Đừng dùng .public với unvalidated user input**, đừng coi .private hoặc hash mask như chứng nhận nội dung không được thu, và đừng lấy OSLog làm nơi lưu user data.

### 32.3. OWASP và tổ chức việc logging

- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Mobile Application Security Verification Standard (MASVS)](https://mas.owasp.org/MASVS/)
- [OWASP Mobile Application Security Testing Guide (MASTG)](https://mas.owasp.org/MASTG/)
- [OWASP API Security Top 10](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html)
- [OWASP Data Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Data_Security_Cheat_Sheet.html)

OWASP Logging Cheat Sheet khuyến nghị event attributes có cấu trúc, tránh ghi credentials/PII không cần, bảo vệ logs ở nơi lưu/truyền, ngăn log injection, kiểm data quality và có retention/deletion policy. Khi áp dụng phải đối chiếu **mục đích, data governance và những nghĩa vụ pháp lý cụ thể** của sản phẩm; không tự suy một thời hạn retention hay consent rule áp dụng cho mọi nơi.

### 32.4. Cập nhật khi OS/SDK/vendor thay đổi

1. Kiểm Android SDK, Logcat/ADB tools, shrinker configuration và actual release build.
2. Kiểm Apple Logger/OSLogPrivacy APIs theo iOS deployment target/Xcode và các mức log thực.
3. Rà HTTP client logging interceptors, crash reporting SDK custom/automatic fields và transitive dependencies.
4. Review schema event dictionary khi thêm screen, permission, background worker, storage hoặc API operation.
5. Kiểm source logging không nhận raw strings/user objects; nếu thêm field mới, cần privacy classification.
6. Chạy canary synthetic fixtures trên cả **happy path, failure path và crash path**.
7. Kiểm **các sinks thực**: device logs, crash exports, CI artifacts, network traces, central ingest và support search.
8. Kiểm logging failure không đổi business transaction/outbox behavior.
9. Rà consent, retention, backup, account switch và vendor agreements khi bật diagnostics.
10. Report full coverage, missing sinks, false positives/negatives và P0 findings rõ.
11. Xoay/revoke credentials và xử lý bản sao nếu xuất hiện một secret exposure thật.
12. Kiểm GO/NO-GO bằng release policy, không dựa vào số log lines hoặc một scanner PASS.

### 32.5. Mười câu hỏi tự kiểm cuối

1. **Một Logcat entry chứa token giả có thể coi là safe vì token vô hiệu không?** Không; nó chứng minh đường rò cần sửa trước release.
2. **SHA-256(email) không salt đã là anonymous chưa?** Chưa; vẫn có nguy cơ dictionary/linkability.
3. **Apple .private có cho phép log password không?** Không; data minimization áp dụng trước privacy modifier.
4. **HTTP timeout có chứng minh server chưa commit không?** Không; cần server ACK/operation status.
5. **OutboxQueued có đồng nghĩa Synced không?** Không; phải ACK đúng revision.
6. **User tắt optional diagnostics trước upload có thể vẫn gửi pending bundle không?** Không theo policy đã thiết kế trong bài.
7. **A logout, B login trên cùng device có được gửi bundle A bằng token B không?** Không.
8. **Quét mỗi file .log trong CI có đủ không?** Không; còn crash vendor, screenshots, video, result bundles và backend copies.
9. **Logging sink throw sau DB commit có làm Save thành FAIL được không?** Không được làm thay business outcome do log best-effort.
10. **60 ca ở mục 27 có nghĩa đã PASS 60 tests không?** Không; đó là test plan, cần run và observed evidence.

**Kết luận:** Ghi log hữu ích mà không để lộ dữ liệu riêng tư là việc **thiết kế observability ngay từ mô hình dữ liệu và event API**, không phải một bộ regex xóa mật khẩu ở cuối pipeline. Android và iOS cung cấp những công cụ logging khác nhau, nhưng đều cần **fixed event codes, bounded fields, secret exclusion, lifecycle-aware correlation, đúng trạng thái offline/server ACK, consent, secure storage, retention, tenant isolation và verified release tests**. Người phát triển phải biết **đã xảy ra loại lỗi gì và ở giai đoạn nào**, mà không cần biết **tên, vị trí, nội dung phiếu hay token của người dùng**. Khi log bị lỗi hoặc thiếu, ứng dụng vẫn phải bảo vệ business data; khi log làm rò dữ liệu, phải xử lý đó như một security/privacy issue thực sự. Đó là nền tảng của việc gỡ lỗi di động hữu ích, có trách nhiệm và có thể duy trì lâu dài.
