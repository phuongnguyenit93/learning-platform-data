# Thu thập telemetry với mục đích rõ và dữ liệu tối thiểu

Một ứng dụng di động đã được phát hành cần có dữ liệu để trả lời những câu hỏi rất thực tế: “Bản Android mới có tăng crash/ANR không?”, “Có bao nhiêu lần lưu phiếu offline thất bại?”, “Bộ đồng bộ có gửi trùng mutation?”, “iOS mới có làm thời gian khởi động tăng không?”, “Nên dừng rollout hay tiếp tục?”. Nhưng telemetry cũng có thể trở thành một nguồn rủi ro: crash report chứa token, URL chứa note ID, event analytics lưu tọa độ GPS, console log chứa nội dung ảnh hoặc SDK thứ ba tự gắn persistent device ID.

Bài **“Thu thập telemetry với mục đích rõ và dữ liệu tối thiểu”** thuộc chương **Giám sát sau phát hành**, module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và cân nhắc giải pháp đa nền tảng. Trọng tâm là **purpose limitation, data minimization, privacy-preserving observability và khả năng hành động khi phát hiện regression**. Không coi việc “gắn SDK analytics rồi gửi tất cả dữ liệu có sẵn” là chiến lược quan sát hợp lệ.

Ví dụ xuyên suốt là **FieldNotes**, ứng dụng giả định cho kỹ thuật viên ghi phiếu, chụp ảnh, lưu trong database offline và đồng bộ qua outbox khi có mạng. Có nhiều tài khoản/tổ chức, nên mục tiêu telemetry là đánh giá **độ tin cậy của lưu offline, đồng bộ, quyền truy cập và chất lượng app sau rollout**, không thu tên khách, nội dung phiếu, ảnh công trường, tọa độ, địa chỉ hoặc token truy cập. Các ID, số liệu, mẫu thử và mục tiêu SLO trong bài đều là **dữ kiện học tập giả định**, không phải dữ liệu production của FieldNotes hay kết quả test đã chạy.

**Quy tắc gốc:** với mỗi telemetry event/metric, phải trả lời được **“câu hỏi vận hành nào cần nó, quyết định nào dựa vào nó, cần chính xác những trường nào, giữ bao lâu, gửi cho ai, ai có thể xem và tắt/xóa ra sao?”**. Không có câu trả lời đủ cụ thể thì **không thu thập**.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Định nghĩa telemetry và phân biệt **metrics, structured events, diagnostic logs, traces, crash reports và product analytics**.
2. Viết **purpose statement** có câu hỏi, người quyết định, metric, ngưỡng, action và thời hạn sử dụng.
3. Áp dụng **data minimization**: loại user content, bỏ high-cardinality labels, rút ngắn precision và chỉ giữ field đủ cho chẩn đoán.
4. Phân biệt dữ liệu cần cho **app functionality/security**, dữ liệu **diagnostics**, dữ liệu **analytics** và **advertising tracking**.
5. Thiết kế allowlisted event schema với tên, version, types, enum, cardinality, owner, purpose, retention và consent/processing policy.
6. Ghi build/platform/OS cohort tối thiểu để so regression giữa release, không thêm device fingerprint.
7. Không đưa note text, attachment names, camera image, GPS, email, phone, auth token, cookie, free-form search hoặc URL path đầy đủ vào telemetry.
8. Phân biệt **anonymous, aggregated, pseudonymous** và dữ liệu có thể liên kết lại với cá nhân.
9. Nắm các nguồn Android như **Android vitals (crash/ANR)**, in-app event instrumentation, structured Logcat và worker state.
10. Nắm nguồn iOS **MetricKit**, diagnostic payloads, system metrics và chuyển đổi API theo SDK hiện hành.
11. Biết App Store Connect App Analytics/Crashes, Google Play Console Android vitals và telemetry do app tự gửi **không cùng đối tượng/định nghĩa mẫu số**.
12. Chọn meaningful signals cho **startup, crash, ANR/hang, memory, energy, network latency, offline save, outbox retry, sync ACK**.
13. Định nghĩa tỷ lệ thành công và sample denominator đúng: unique operations, users, sessions hay attempts — không dùng lẫn.
14. Thiết kế **offline telemetry queue** có TTL, byte cap, retry/backoff, deduplication và ưu tiên dữ liệu nghiệp vụ.
15. Không để telemetry collector làm chậm UI, giữ wake lock lâu, tiêu hao pin/dữ liệu di động hoặc gây crash mới.
16. Áp dụng sampling, aggregation, percentile/histogram, suppression và **small-cohort privacy protections**.
17. Gắn event/trace với causal IDs ngắn hạn mà không tạo persistent cross-app tracking IDs.
18. Thiết kế server ingestion có TLS, schema validation, PII filtering, purpose authorization, rate limits và retention.
19. Phân biệt consent với App Tracking Transparency và các nghĩa vụ disclosure hiện hành.
20. Biết rà **Google Play Data safety** và **Apple App Privacy details/PrivacyInfo.xcprivacy**, kể cả dữ liệu do SDK thứ ba thu.
21. Thiết kế consent/opt-out/deletion lifecycle, account switch/isolation và thay đổi phiên bản privacy policy.
22. Biết tránh rò dữ liệu trong exception messages, stack frames, URLs, headers, breadcrumbs, screenshots và support exports.
23. Thiết lập **SLI/SLO, rollout guardrail, alert routing và incident playbook** dựa trên dữ liệu đủ tin.
24. Kiểm missing telemetry, sampling bias, duplicate events, backpressure và clock skew.
25. Lập ma trận 60 ca kiểm thử và giải 3 bài FieldNotes độc lập có đáp án.
26. Tạo release telemetry register giải thích data flow từ thiết bị tới collector/dashboards và quyết định retention/deletion.
27. Đọc chính sách Android/Apple theo phiên bản hiện hành mà không nhầm disclosure với một giấy phép thu mọi dữ liệu.
28. Nhận diện khi **không có telemetry** là hành vi đúng vì mục đích không được phê duyệt.
29. Xác minh khi người dùng thay đổi lựa chọn riêng tư, SDK không tiếp tục phát event thuộc phạm vi đã tắt.
30. Phân tích sự cố và cải tiến app dựa trên **dữ liệu tối thiểu nhưng đủ hành động**, thay vì lưu mọi log.

## 2. Telemetry là công cụ trả lời câu hỏi, không phải mục tiêu tự thân

### 2.1. Một mục đích đủ cụ thể

> “Sau mỗi lần rollout FieldNotes, phát hiện trong 24 giờ liệu tỷ lệ **local save failure** trên các thao tác ghi phiếu có vượt ngưỡng nội bộ hay không; nếu vượt, dừng rollout và điều tra theo phiên bản app/OS, không thu nội dung phiếu.”

Câu này nêu rõ **điều gì**, **khi nào**, **mẫu số**, **cohort**, **quyết định** và dữ liệu bị loại. Ngược lại “cải thiện trải nghiệm” hoặc “thu thập để phân tích sau” chưa đủ xác định mục đích.

### 2.2. Câu hỏi → tín hiệu → quyết định

| Câu hỏi | Tín hiệu tối thiểu | Điều KHÔNG cần | Quyết định |
|---|---|---|---|
| Có mất dữ liệu offline? | local_save_outcome, reason_enum, release | Note text, DB row content | Chặn rollout, hotfix |
| Sync có thất bại? | sync_terminal_outcome, attempt_count_bucket, app version | Request/response body | Cải thiện retry/backend |
| API chậm? | route template, duration bucket, status class | URL thật có note ID/query/token | Triage backend |
| Push ít đến? | delivery-state aggregates nếu có evidence | Raw APNs/FCM token | Kiểm token/topic/backend |
| App hay crash? | version, OS major, normalized error fingerprint | Email, screenshot toàn màn hình | Sửa stack/cấu hình |
| Camera import lâu? | latency bucket, media type enum, outcome | Ảnh, EXIF, file path | Tối ưu media pipeline |
| UX feature có được dùng? | Chỉ metrics được phê duyệt và hợp pháp | Full tapstream/typed input | Cân nhắc tính năng |
| Thiết bị có nóng/pin tụt? | Aggregate energy metric/provider cohort | Hardware serial/unique device ID | Tối ưu background |

### 2.3. Có thể quan sát mà không thu per-user event

Để biết phần trăm offline saves thất bại, app có thể tổng hợp **total_save_attempts** và **failed_save_count** tại client thành các counter theo release/OS cohort rồi gửi. Không cần danh sách từng note hoặc một UUID cho mỗi tác vụ. Với lỗi hiếm cần trace, tạo **diagnostic event cho operation thất bại** theo điều kiện đã duyệt, không bật full event stream suốt đời.

### 2.4. Mỗi mục đích có giới hạn sử dụng

Telemetry dành cho crash diagnostics không được tự dùng để xếp hạng hiệu suất nhân viên hoặc quảng cáo cá nhân hóa. **Purpose binding** nên được thực thi bằng data contracts, quyền truy cập, retention và review; chỉ thêm một dòng “for quality” trong privacy notice không ngăn secondary use.

### 2.5. Có tín hiệu nhưng không có hành động thì xem lại

Nếu dashboard hiển thị 50 biểu đồ mà không có owner/threshold/action hoặc thời điểm xóa, đội đang gánh chi phí và privacy risk không cần thiết. Có thể tạm **không thu** những fields chỉ để “phòng khi cần”. Khi incident mới phát sinh, thiết kế diagnostic mode có scope/TTL và approval riêng.

### 2.6. Telemetry sau phát hành khác business data

Phiếu công việc, ảnh, tọa độ, tên khách và nội dung ghi chú là **business data** phục vụ app functionality, không phải dữ liệu được phép tự động sao chép vào observability pipeline. Việc backend xử lý dữ liệu nghiệp vụ hợp lệ không đồng nghĩa telemetry vendor cũng có quyền xem.

## 3. Phân loại dữ liệu và các ranh giới quyền riêng tư

### 3.1. Những lớp dữ liệu

| Lớp | Ví dụ | Chiến lược |
|---|---|---|
| **Aggregate technical metrics** | Số local saves thành công/thất bại | Ưu tiên, có scope/cohort |
| **Structured diagnostic events** | save_failure(reason=DISK_FULL) | Allowlist field, TTL |
| **Crash/ANR diagnostics** | Sanitized stack symbol/fingerprint | Cẩn thận message/attachments |
| **Product analytics** | Đếm dùng feature đã khai báo | Tách purpose và choices |
| **Business/user content** | Note text, ảnh, PDF, khách hàng | Không đưa vào telemetry |
| **Credentials/security secrets** | Access/refresh token, API key, cookie | Không thu, block/redact |
| **Persistent identifiers** | Email, advertising ID, device ID, user ID | Tránh; cần cơ sở/chính sách riêng |
| **Location/sensitive data** | GPS, EXIF coordinates, sức khỏe | Mặc định loại |
| **Third-party SDK data** | SDK tự gửi device attributes | Audit data flow trước tích hợp |

### 3.2. “Hash email” vẫn có thể là dữ liệu cá nhân

Hash không salt của email/phone dễ bị từ điển đoán; hash có salt/HMAC vẫn có thể **liên kết lại** nếu giữ key hoặc join với mapping. Không gọi dữ liệu hash là anonymous tuyệt đối. Dùng **aggregate counts và short-lived scoped IDs** nếu mục đích cho phép, kèm retention/deletion rules.

### 3.3. Loại dữ liệu không được đưa vào event

Trong FieldNotes, deny-by-default gồm **note text, titles do người dùng đặt, filename, attachments, ảnh camera/thumbnail/EXIF, địa chỉ, GPS, user/tenant ID, email/số điện thoại, request body, Authorization/Cookie headers, full URL/query, raw exception.toString nếu chứa input**, và stack attachments không đã kiểm. Điều này áp cho error events, analytics và breadcrumbs.

### 3.4. Metadata có thể tái nhận diện

Kết hợp **OS patch exact + model hiếm + locale + timestamp chính xác + route độc nhất** có thể làm một record rất dễ gắn cá nhân dù không có email. Cần hạn chế tổ hợp/cohort, dùng OS major hoặc family có nhiều samples, làm tròn timestamp/latency và suppress small groups.

### 3.5. Giá trị enum tốt hơn free-form string

Thay vì exceptionMessage, lưu **reason_code** thuộc tập đã review: DISK_FULL, DB_LOCK, PERMISSION_DENIED, TIMEOUT, SERVER_5XX, UNKNOWN. UNKNOWN là enum, không phải nơi nhét message thô. Nếu cần chi tiết chuyên sâu, chỉ bật scoped diagnostics có redaction và thời hạn.

### 3.6. Tách môi trường production, internal và test

Crash/QA của test fixture không được trộn vào production SLO. Ghi **environment** với enum được duyệt, source release identity, và bảo đảm tester account không upload user content thật. Nếu một SDK tự suy production từ endpoint mà project flavor là staging, điều tra env drift.

## 4. Purpose register: một mục tiêu, một contract, một người chịu trách nhiệm

### 4.1. Mẫu register

~~~yaml
telemetryPurpose:
  id: "FN-OBS-LOCAL-SAVE"
  version: 1
  question: "Local note save có thất bại sau rollout không?"
  decisionOwner: "Mobile reliability on-call"
  action: "Pause rollout when verified critical threshold breached"
  dataSubjects: "App operations, not user identity"
  source: "Local storage repository return status"
  allowedFields:
    - event_name
    - schema_version
    - release_build_id
    - platform
    - os_major
    - result
    - reason_code
  deniedFields:
    - note_content
    - note_id
    - account_id
    - image_path
    - gps
    - authorization_header
  aggregation: "Counters by release/platform/OS cohort"
  retentionPolicy: "APPROVED_TTL_POLICY"
  accessRoles: "RELIABILITY_READ_ONLY"
  consentAndLegalReview: "REQUIRES_DOCUMENTED_DECISION"
  ownerReviewAt: "SCHEDULED_REVIEW_DATE"
~~~

Đây là **template**; APPROVED_TTL_POLICY không phải thời hạn lưu trữ thật, không có pháp lý/consent decision nào đã được thực hiện. Trường actual sẽ do tổ chức kiểm và phê duyệt.

### 4.2. Những câu hỏi của review

- Thiếu tín hiệu này thì quyết định nào bị mù?
- Có thể giải bằng **server metrics** hoặc Android vitals/MetricKit aggregated thay vì SDK client tự gửi không?
- Cần event từng thao tác hay chỉ counter/histogram?
- Có thể bỏ user ID, request ID, filename, precise timestamp không?
- Cần latency exact milliseconds hay bucket đủ?
- Một SDK thứ ba có nhận cùng dữ liệu không?
- Retention, access và deletion áp thế nào?
- Nếu tắt telemetry, app có còn lưu phiếu offline đúng không?

### 4.3. Khi không có purpose hợp lệ

Không cho phép field/event xuất hiện trong release binary theo mặc định. Một reviewer phát hiện “collect clipboard text for troubleshooting” mà không có purpose/authorization phải **reject**; đừng đưa vào SDK rồi “chưa bật dashboard”.

### 4.4. Version hóa purpose và policy

Nếu telemetry đổi từ chỉ crash metrics sang product interaction analytics, đó là **purpose change**, có thể cần cập nhật consent, disclosures, release review và test. Không silently thêm fields vào schema v1 rồi coi users đã đồng ý với mọi xử lý tương lai.

### 4.5. Owner và sunset

Mỗi purpose có owner, review date và exit condition. Khi bug đã được sửa và diagnostic event không còn cần, hạ sampling hoặc tắt collection, xóa theo retention. **Delete-by-design** không chỉ là xóa dashboard tile trong UI.

### 4.6. Không lấy việc có analytics vendor làm lý do

Vendor/SDK có thể mặc định thu “session start, device model, advertising ID, region” dù đội chỉ cần crash count. Audit từng auto-collection feature và opt-in/configuration; nếu không thể giảm scope theo policy, chọn source khác hoặc không dùng SDK.

## 5. Chọn metrics, events, logs, traces và crash reports theo câu hỏi

Không có một loại telemetry nào phù hợp cho mọi câu hỏi; mỗi loại có độ chi tiết, chi phí, privacy risk và phương pháp phân tích khác nhau.

### 5.1. Metrics — ưu tiên cho sức khỏe hệ thống

Metrics là counters, gauges, histograms hoặc rates theo **dimensions ít và đã duyệt**. Ví dụ: số local save attempts theo version và outcome, histogram sync duration buckets, tỷ lệ operations có server ACK. Metrics giúp alert nhanh mà không cần định danh từng thao tác.

### 5.2. Structured events — chỉ cho transition quan trọng

Một event như **outbox_terminal_failure** có enum failure class, app release, platform và attempt bucket. Đừng gửi **outbox_heartbeat** mỗi giây hoặc toàn bộ state stream. Mỗi event nên tương ứng transition có nghĩa: started, local committed, retry scheduled, confirmed ACK hoặc permanent failure — nhưng có thể chỉ aggregate client side nếu không cần sequence từng operation.

### 5.3. Logs — dễ vô tình mang user input

Logcat trên Android, os.Logger trên iOS hoặc stdout của SDK có thể chứa exception message, URL, SQL, JSON body, filenames. Dùng structured allowlist và redaction; không log raw objects rồi hy vọng downstream parser xóa hết. Các logging APIs có khái niệm privacy (ví dụ os.Logger với interpolation privacy), nhưng **phải cấu hình rõ mức lộ dữ liệu** thay vì mặc định coi mọi chuỗi an toàn.

### 5.4. Traces — giới hạn bối cảnh và thời gian

Distributed traces giúp xem client→API→backend, nhưng **trace baggage/attributes** rất dễ mang token, URL path hoặc user ID. Dùng span name theo route template, error code enums, duration và **ephemeral trace ID**, không copy Authorization header, note ID hoặc full query. Trace ID là định danh liên kết sự kiện, vẫn có thể là personal data nếu kết hợp hệ khác.

### 5.5. Crash reports — tối thiểu nhưng có khả năng hành động

Một stacktrace được symbolicate và gắn **app build ID, OS major, exception class/fingerprint** thường đủ để tìm bug. Exception message có thể chứa note text/filename/URL; stack locals, attachments và screenshots còn nhạy cảm hơn. Với NDK crashes/Swift diagnostics, giữ symbols ở kho bảo vệ, không đính kèm file của user vào crash vendor.

### 5.6. Product analytics khác diagnostics

Đếm số người bấm “Xuất PDF” để quyết định roadmap là **product analytics**, không cùng purpose với “PDF exporter thất bại vì out-of-space”. Có thể cần choice/disclosure khác nhau. Không biến event reliability thành hidden tapstream để suy hành vi từng cá nhân.

## 6. Thiết kế event schema tối thiểu và có phiên bản

Một schema tốt phải dễ **kiểm tự động**, có vocabulary stable, ownership và đủ dữ liệu làm phép tính. Lưu fields có ý nghĩa, không lưu object model của app.

### 6.1. Event tối thiểu cho lưu offline

~~~json
{
  "event_name": "local_save_result",
  "schema_version": 1,
  "platform": "android",
  "release_build": "android-2.4.0-2408",
  "os_major": 15,
  "result": "failed",
  "reason_code": "DISK_FULL",
  "duration_bucket_ms": "100_499",
  "sampling_policy": "critical_failure_v1"
}
~~~

Đây là event fixture; **không chứa note ID, user/tenant ID, filename, GPS, request body hoặc free-form error**. Android OS major và version là ví dụ, không phải metrics đã quan sát.

### 6.2. Event contract fields

| Field | Kiểu | Allowed values | Vì sao được thu |
|---|---|---|---|
| event_name | enum | local_save_result, sync_result, app_launch_metric | Xác định metric |
| schema_version | small integer | Approved versions | Migration/parser |
| platform | enum | android, ios | Phân biệt SDK |
| release_build | enum/string allowlist | Published build labels | Regression cohort |
| os_major | bounded integer | Supported OS major | Tìm OS regression |
| result | enum | success, failed, deferred | Numerator/denominator |
| reason_code | enum | DISK_FULL, TIMEOUT, AUTH, UNKNOWN... | Triage |
| duration_bucket_ms | bucket enum | less_100, 100_499, 500_1999, 2000_plus | Performance |
| sampling_policy | enum | aggregate_v1, failures_v1 | Hiểu dữ liệu lấy mẫu |

### 6.3. Không có extra properties “cho tiện”

Collector phải **reject/drop unknown fields** và audit schema violations. Nếu app vô tình thêm raw_note_title hoặc raw_url vào payload thì schema validator dừng/quarantine/redact ở **client trước upload**, và server áp defense-in-depth. Đừng chỉ bỏ field khỏi dashboard trong khi data warehouse vẫn giữ.

### 6.4. Tránh tag có cardinality vô hạn

Metric labels không chứa **requestId, noteId, userId, exact timestamp, file path, raw URL**. Mỗi giá trị mới tạo series mới, gây chi phí cao và lộ danh tính. Dùng **route template** như PUT /notes/{id}/sync về mặt khái niệm; khi ghi chuỗi trong schema, phải bảo đảm không chứa actual ID.

### 6.5. Schema version và backwards compatibility

Khi đổi enum reason_code hoặc tách sync_result thành nhiều trạng thái, tăng schema_version, hỗ trợ đọc phiên bản cũ trong một thời gian có giới hạn và loại bỏ sau sunset. Nếu thay meaning của success nhưng giữ cùng event name/version thì dashboard sau release có thể đưa kết luận sai.

### 6.6. Contract phải có privacy review

Một code reviewer có thể kiểm event name và fields, nhưng người có trách nhiệm privacy/security cần review **mục đích, loại dữ liệu, legal basis/consent flow theo vùng, recipients, retention và khả năng join**. Mọi schema mới phải có traceable owner/approval, không chỉ merge PR.

## 7. Bảo vệ ở client: allowlist trước khi tạo payload

**Thu ít ngay tại nguồn** tốt hơn “thu tất cả, lọc ở server”, vì payload đã đi qua memory/log/network/vendor trước khi được loại.

### 7.1. Kotlin sketch: chỉ tạo từ enum và dữ liệu hạn chế

~~~kotlin
enum class SaveResult { SUCCESS, FAILED }
enum class SaveFailure { DISK_FULL, DB_LOCK, UNKNOWN }

data class SafeSaveMetric(
    val releaseBuild: String,
    val osMajor: Int,
    val result: SaveResult,
    val failure: SaveFailure?,
    val durationBucket: String
)

fun mapSaveMetric(
    releaseBuild: String,
    osMajor: Int,
    succeeded: Boolean,
    failure: SaveFailure?,
    durationMs: Long
): SafeSaveMetric {
    val bucket = when {
        durationMs < 100L -> "less_100"
        durationMs < 500L -> "100_499"
        durationMs < 2_000L -> "500_1999"
        else -> "2000_plus"
    }
    return SafeSaveMetric(
        releaseBuild = releaseBuild,
        osMajor = osMajor,
        result = if (succeeded) SaveResult.SUCCESS else SaveResult.FAILED,
        failure = if (succeeded) null else (failure ?: SaveFailure.UNKNOWN),
        durationBucket = bucket
    )
}
~~~

Code có chủ đích **không nhận Note, User, Throwable, URL hoặc Request** làm tham số, giảm khả năng vô tình serialize user content. Khi tích hợp thật cần validate releaseBuild allowlist, duration nonnegative, schema/version, consent/purpose gate và queue trước exporter.

### 7.2. Swift sketch: dữ liệu gửi có các kiểu đóng

~~~swift
enum SyncOutcome: String, Codable {
    case acked
    case deferred
    case failed
}

enum SyncReason: String, Codable {
    case offline
    case timeout
    case serverError
    case unknown
}

struct SafeSyncMetric: Codable {
    let schemaVersion: Int
    let releaseBuild: String
    let outcome: SyncOutcome
    let reason: SyncReason?
    let attemptBucket: String
}
~~~

Đây là **data model**, không phải lớp mạng đã có policy/consent. Nó không chứa Note object/Account ID/trace baggage. Production code cần kiểm stable releaseBuild và bucket labels, kiểm serialization output và zero unexpected keys trước gửi.

### 7.3. Không gọi Throwable.toString hoặc String(describing: Error) bừa bãi

Error messages của HTTP/DB/decoder có thể chứa **payload thực** hoặc path. Phân loại lỗi thành enum trong domain boundary; khi không phân loại được, dùng **UNKNOWN** và có incident diagnostics workflow tách biệt, không raw dump.

### 7.4. Deny fields ngoài schema ở mọi SDK boundary

Nếu một SDK muốn tự capture **screen name, UI text, full network body, IP** hoặc advertising ID, tắt modules tương ứng hoặc thay SDK. Wrapper nên là **cổng duy nhất** vào telemetry SDK; không cho mỗi ViewModel trực tiếp gọi vendor API với map tùy ý.

### 7.5. Test payload âm tính

Inject note title có email, URL có token, filename chứa tên cá nhân, GPS coordinate, emoji/Unicode, SQL exception chứa raw query. Assert serialized event **không có substring nhạy cảm, không có extra keys và mọi enum hợp lệ**. Test này quan trọng hơn chỉ test JSON parse success.

### 7.6. Tách telemetry failure khỏi business flow

Nếu telemetry encode/queue/export fail, **không được rollback local save, xóa outbox hay crash UI**. Có circuit breaker/fail-safe drop sau quota, duy trì business path. Đừng tạo vô hạn telemetry event báo “telemetry upload failed” rồi nhân đôi sự cố.

## 8. Release context: phân đoạn đủ chẩn đoán, không fingerprint

### 8.1. Những dimension hữu ích

Một metric sau phát hành thường chỉ cần **platform, app release/build, OS major, environment và coarse device family khi thật sự cần**. Release/build ID đủ nối tới CI commit/symbol files trong **internal release ledger**, không cần gửi full Git SHA cùng mọi event nếu không có lợi ích.

### 8.2. Những dimension dễ gây rủi ro

Đừng gắn **Android ID, IDFA, hardware serial, IDFV qua thời gian dài, full model string hiếm, locale cụ thể + time zone + minute timestamp** nếu mục tiêu là crash rate chung. Nếu cần tìm thiết bị bị ảnh hưởng bởi một lỗi model-specific, dùng OS/provider coarse aggregation và suppression, tránh raw serial/device fingerprint.

### 8.3. Không giữ user/tenant ID để “drill down”

Với FieldNotes multi-tenant, việc gắn tenantId vào mọi event có thể tiết lộ hoạt động từng doanh nghiệp. Khi thật sự cần cảnh báo theo tenant (ví dụ outage một khách hàng), nên **đo bằng backend operational counters được kiểm soát theo quyền**, không mở universal analytics dataset cho mọi nhân viên kỹ thuật. Có thể dùng aggregate cohort không định danh nếu đủ.

### 8.4. Thời gian và release cohort

Để đánh giá regression, lưu **event time bucket** (ví dụ 5 phút/giờ) hoặc observation window, không timestamp chính xác cho mọi action nếu không cần. Cần phân biệt **event_time vs received_time** do thiết bị offline/clock skew, và rollout exposure có thể bị trễ; không coi received time là thời điểm user thực hiện thao tác.

### 8.5. Device context nên lấy từ provider aggregate trước

Android vitals/Play Console có per-device/OS views theo privacy rules; Apple MetricKit/App Analytics có aggregates tùy khả năng. Nếu câu hỏi chỉ cần crash rate per OS, dùng các nguồn tổng hợp đã có trước khi cài client-side device fingerprint collector.

### 8.6. Khả năng join là một rủi ro

Ngay cả short-lived anonymous sessionId có thể liên kết khi một bảng khác giữ timestamp + account mapping. Privacy review phải hỏi **ai có thể join những datasets nào**, không chỉ mỗi schema riêng lẻ. Đối với telemetry thông thường, giảm cross-product/cross-tenant linkage theo thiết kế.

## 9. Android: Android vitals, crash/ANR và instrumentation có kiểm soát

### 9.1. Android vitals không phải mọi sự kiện trong app

**Google Play Android vitals** tổng hợp chất lượng kỹ thuật từ nguồn thiết bị/Play theo định nghĩa provider, bao gồm crash, ANR và các chỉ số khác. **User-perceived crash rate** và **user-perceived ANR rate** dùng mẫu số daily active users theo quy tắc Play; không phải số lượng callback, sessions hay toàn bộ thiết bị đã cài app. Một user trên nhiều thiết bị có thể được tính theo device-user granularity khác số account backend.

### 9.2. Theo dõi crash từ Play trước khi tạo thêm collector

Android vitals/Play Console có crash/ANR clusters, phân đoạn theo phiên bản/thiết bị và chính sách bảo vệ dữ liệu. Nếu đủ để phát hiện regression, hãy dùng chúng và tránh tự gửi raw stacktrace trên mọi launch. Nếu app cần real-time crash alerts nhanh hơn, có thể dùng SDK crash được duyệt với **opt-in/legal review, redaction, access và retention**; lưu ý unhandled crash có thể xảy ra trước khi event được upload.

### 9.3. ANR khác crash

ANR là trạng thái ứng dụng không phản hồi, không mặc định có Java exception/stacktrace như crash. Theo dõi **user-perceived ANR** cho UI responsiveness và nguyên nhân: main thread blocked, database query kéo dài, lock contention. Một app có crash rate thấp vẫn có ANR nghiêm trọng. Không gọi mỗi jank frame là ANR.

### 9.4. Android metrics từ code app

Nguồn phù hợp: **repository local save result**, **WorkManager WorkInfo states**, **network interceptor đã scrub**, **Activity lifecycle/startup instrumentation**, **FrameMetrics/JankStats khi relevant**, và **Performance APIs**. Mọi source phải đi qua safe telemetry wrapper, không để interceptors log full request/response body.

### 9.5. Android background restrictions và telemetry uploader

WorkManager phù hợp durable/deferred background work khi ứng dụng cần đồng bộ theo constraints, nhưng **không đảm bảo chạy chính xác thời điểm hoặc luôn chạy khi app bị force-stop**. Telemetry upload có priority thấp hơn outbox nghiệp vụ, không tạo foreground service chỉ để gửi analytics và không request quyền không liên quan để “giữ collector sống”.

### 9.6. Android Logcat và privacy

Logcat phục vụ debug nhưng có thể truy cập trong development/support logs và còn trong crash attachments. Không để **Log.d("Sync", requestBody)** hoặc **Log.e("Auth", token)**, kể cả chỉ trong debug nếu debug builds chứa dữ liệu thật. Release logging nên có structured error codes, redact và hạn chế retention; không giữ User/Note objects trong exception breadcrumbs.

## 10. iOS: MetricKit, app diagnostics và version-aware APIs

### 10.1. MetricKit là nguồn chẩn đoán hệ thống hữu ích

**MetricKit** cung cấp reports tổng hợp về performance/power và diagnostics do hệ thống ghi. Dữ liệu có thể giúp thấy app launch, hangs, memory/energy hoặc crashes tùy OS, hardware và API availability. Đây là **system-collected metrics**, không phải giấy phép thu user content. Nếu muốn xuất report ra backend, vẫn phải xem xét privacy policy, disclosure và scope.

### 10.2. Đừng dùng tài liệu MXMetricManager cũ làm mặc định mãi mãi

Theo tài liệu Apple cập nhật năm 2026, API **MXMetricManager/MXMetricManagerSubscriber** thuộc dòng cũ và **MetricManager** mới hỗ trợ **MetricReport/DiagnosticReport qua asynchronous sequences** trên các OS được chỉ định (iOS 27+ trong tài liệu mới). Với app còn hỗ trợ iOS cũ, kế hoạch migration phải phân nhánh availability: dùng API tương thích với deployment target, và không gọi API mới trên OS chưa hỗ trợ. **Không copy pseudocode giữa hai generations mà giả cùng signature.**

### 10.3. Report có tính trễ và không đồng nhất mọi thiết bị

MetricKit metric reports thường ở chu kỳ tổng hợp theo hệ thống, không phải stream event từng mili giây. Crash/hang diagnostics có đường delivery riêng. Không đặt SLO “MetricKit phải có report trong 5 giây sau crash” hay tính **unreported = no crash**. Phải biết OS version, app version, người dùng active/survivorship, reporting delay và privacy constraints.

### 10.4. Instrumentation iOS tối thiểu

Trong code Swift, nên phát metrics tại **domain boundary**: local DB commit result, outbox ACK/deferred, background task outcome, API response class, launch completion. Dùng **os.Logger** có privacy-aware formatting theo policy, nhưng không in raw note text/URL/token. Việc dùng API mới MetricManager hay cũ MXMetricManager phải gắn SDK availability và test.

### 10.5. App Store Connect App Analytics và Crashes

Nguồn Apple App Store Connect có app analytics, crash/diagnostic views và coverage theo chính sách provider; định nghĩa có thể khác MetricKit hoặc event SDK trong app. Không so “crash rate 0,4%” từ App Store với “crash events / network requests” rồi kết luận một bên sai. Ghi nguồn, mẫu số, cohort/time window và sampling.

### 10.6. Không ép MetricKit như SDK tracking

MetricKit không tự là một third-party advertising SDK. Tuy vậy nếu app truyền reports/diagnostics lên vendor, phải review nội dung, purpose, recipients và quyền người dùng. Cấu hình dữ liệu tổng hợp và tránh full diagnostic payload nếu câu hỏi chỉ cần counts hoặc latency buckets.

## 11. Định nghĩa SLI/denominator rõ ràng trước khi vẽ biểu đồ

### 11.1. Năm cách đếm không tương đương

- **Events:** số record sau sampling/dedup.
- **Attempts:** mỗi lần retry hoặc send thử.
- **Unique operations:** mỗi logical note save/sync operation, có operation identity tạm.
- **Sessions:** khoảng sử dụng app theo định nghĩa instrumenter.
- **Active devices/users:** tập theo provider identity/consent/observation window.

Ví dụ một sync operation retry 4 lần rồi ACK: **4 attempts, 1 unique operation thành công**. Nếu tính retry attempts làm mẫu số “tỷ lệ sync thất bại”, tỷ lệ sẽ bị thổi phồng.

### 11.2. SLI local save success

\[
\text{SaveSuccessRate} =
\frac{\text{unique local save operations committed}}{\text{unique local save operations attempted}}
\times 100\%.
\]

Một operation được counted committed chỉ khi DB transaction durable/acknowledged theo contract, **không phải UI Snackbar “Saved”**. Denominator dùng attempted operations với clear inclusion/exclusion (user-cancelled trước commit có tính hay không theo spec).

### 11.3. SLI sync confirmed, không nhầm queued

\[
\text{SyncConfirmedRate} =
\frac{\text{unique outbox operations server-confirmed}}{\text{unique outbox operations eligible in window}}
\times100\%.
\]

Eligible window phải xác định **online/network permitted và đủ thời gian retry**. Nếu user offline, operation DEFERRED không nhất thiết là FAILED; phân biệt **pending, deferred, terminal failure, ACKED**. Không tính “HTTP request returned 200” luôn đồng nghĩa server applied mutation nếu contract yêu cầu ACK/revision.

### 11.4. Crash rate của Play và app-defined crash fraction

Android vitals **user-perceived crash rate** thường là tỷ lệ daily active users chịu crash theo provider. App SDK có thể tính **crash sessions / observed sessions**, metric khác hoàn toàn và còn bị sampling/consent bias. Đặt tên dashboard có source và denominator rõ, ví dụ **play_user_perceived_crash_rate** và **sdk_observed_crash_session_fraction**.

### 11.5. Percentiles và histogram

P50/P95/P99 latency là thống kê theo **phân phối operation durations**, không phải average của per-device P95 hoặc trung bình bucket labels. Nếu chỉ gửi histogram buckets, tính percentile gần đúng theo phương pháp được công bố; không biến “500_1999 ms” thành exact 500 hay 1999. Với small sample, percentile có uncertainty cao và không nên tự kích hoạt critical rollout gate.

### 11.6. Incomplete numerator/denominator

Client telemetry thiếu một phần do user offline, opt-out, app force-stop, sampling hoặc exporter crash. Dashboard phải có **observability coverage** và trạng thái data freshness; không dùng denominator toàn bộ active users nhưng numerator chỉ từ users đã opt-in như thể tỷ lệ đại diện chính xác.

## 12. Theo dõi startup, jank, hangs, memory và energy

### 12.1. Startup có nhiều cột mốc

Android có initial display và fully drawn concepts; iOS có launch/resume paths và MetricKit launch metrics. Định nghĩa **cold/warm/hot start** theo platform/test harness, tránh trộn. Chọn một user-relevant milestone, gắn release + coarse OS, không thu screen hierarchy/user content.

### 12.2. Jank/frames không là một crash

UI frame delay/jank phản ánh trải nghiệm mượt; có thể dùng JankStats/FrameMetrics hoặc MetricKit state metrics khi available. Dùng aggregate durations/frame counts, không cần record tọa độ từng tap hoặc screenshot. Frame deadline phụ thuộc refresh rate/device, tránh hardcode mọi thiết bị cùng một con số.

### 12.3. Hangs/ANR và main-thread contention

Android ANR, iOS hangs và watchdog terminations có definitions khác nhau. Một common dashboard nên giữ labels **source + metric semantics**; không cộng trực tiếp “Android ANR cases + iOS hangs” thành global crash rate. Triage cần normalized stack fingerprint và build/version evidence.

### 12.4. Memory và low-memory signals

OS memory usage và app terminations có privacy/API restrictions; đo aggregates qua supported frameworks, không cố thu danh sách process khác. Với FieldNotes attachments, dùng **import peak memory bucket** và failure enum, không đưa kích thước/filename/EXIF từng ảnh nếu không cần.

### 12.5. Energy/battery footprint

Một telemetry SDK có thể làm pin/network usage tăng và tự gây regression. Đo **telemetry overhead budget**: requests/day, bytes/day, CPU work, wakeups, foreground latency. MetricKit/Android power diagnostics tùy OS; không hứa energy metric luôn có cho mọi thiết bị.

### 12.6. Đặt ngưỡng theo baseline chính mình

Một mục tiêu như “p95 launch không tăng quá 20% so với stable release” có thể là **policy giả định** nhưng cần sample/cohort, confidence interval và regression budget được owner phê duyệt. Không tự lấy thresholds Android vitals hiện tại làm ngưỡng cho mọi SLI custom. Threshold vendor có thể thay theo policy.

## 13. FieldNotes offline-first: đo độ bền dữ liệu mà không lấy nội dung phiếu

### 13.1. Những state machine quan trọng

~~~mermaid
flowchart TD
    EDIT["User edits note locally"] --> SAVE["Atomic local DB transaction"]
    SAVE -->|success| LOCAL["LOCAL_COMMITTED"]
    SAVE -->|failure| SFAIL["LOCAL_SAVE_FAILURE"]
    LOCAL --> QUEUE["Outbox pending"]
    QUEUE -->|offline / constrained| DEFER["DEFERRED"]
    DEFER --> QUEUE
    QUEUE -->|network send| SENT["SENT_ATTEMPT"]
    SENT -->|server ACK| ACK["SERVER_CONFIRMED"]
    SENT -->|retriable| RETRY["RETRY_SCHEDULED"]
    RETRY --> QUEUE
    SENT -->|terminal| DEAD["TERMINAL_FAILURE"]
~~~

Với FieldNotes, **local commit** và **server-confirmed ACK** là hai mục tiêu chất lượng khác nhau. UI “Saved locally” không được hiểu là “Synced”. Telemetry có thể đếm trạng thái kết thúc theo operation, nhưng không cần copy note object/DB row vào collector.

### 13.2. Các counters tối thiểu

~~~text
local_save_attempts_total
local_save_committed_total
local_save_failed_total{reason_bucket}

outbox_eligible_operations_total
outbox_server_confirmed_total
outbox_deferred_total{reason_bucket}
outbox_terminal_failed_total{reason_bucket}

outbox_pending_count_bucket
outbox_backlog_age_bucket
retry_attempt_count_bucket
~~~

Đây là **tên metric đề xuất**, không phải Prometheus schema bắt buộc. Nếu không cần per-device backlog, có thể aggregate client trước upload. Không gắn note ID, operation ID hoặc tenant ID làm labels. Với backend outbox, **idempotency enforcement** là trách nhiệm xử lý nghiệp vụ, không đặt vào telemetry pipeline.

### 13.3. Không log nội dung khi save thất bại

Một exception khi Room/Core Data/SwiftData insert lỗi có thể chứa SQL statement/bind args. Thay vì gửi exception.message, map thành **DB_LOCK, DISK_FULL, DATA_CORRUPTION_SUSPECTED, SCHEMA_MISMATCH, UNKNOWN**. Với ảnh import, chỉ cần **IMPORT_FAILED(enum)** hoặc **size bucket** nếu phân tích media limits; không gửi EXIF/GPS/filename/thumbnail.

### 13.4. Đếm unique operations và retries

Một mutation có 3 retries rồi ACK phải đếm **1 logical operation confirmed**, không 3 confirmed operations. Có thể tổng hợp ở backend nơi đã có idempotency key trong business system, rồi xuất **aggregate counters** riêng. Không cần gửi chính idempotency key của từng phiếu tới analytics.

### 13.5. Offline không đồng nghĩa lỗi

Nếu user lưu offline và outbox chờ 2 ngày vì thiết bị không có mạng, đếm **deferred** theo network state, không đẩy hết thành terminal failure. Khi tính latency từ local commit tới ACK, cần tránh so timestamp từ các đồng hồ khác nhau mà không xử lý clock skew, và phải công bố cohort eligible/observed.

### 13.6. Khi phát hiện dấu hiệu mất dữ liệu

Tín hiệu P0: **local DB transaction trả success nhưng dữ liệu không tồn tại sau process restart**, hoặc **server ACK giả** khiến queue xóa operation chưa được server apply. Đây là lỗi cần test/device/backend audit, không suy từ client telemetry một mình. Incident có thể bật diagnostics được bảo vệ, **không mở thu toàn bộ phiếu khách** để điều tra.

## 14. Networking và API telemetry: giữ route class, không giữ request content

### 14.1. Chỉ đo contract-level outcome

Một HTTP call có thể được biểu diễn bởi **route_template=POST /sync/batch**, **status_class=5xx**, **duration_bucket=500_1999**, **network_type=wifi/cellular/offline** nếu được duyệt. Không lưu full URL, query, cookies, JSON body, custom headers, raw error string hoặc file upload path.

### 14.2. Route templates phải do code định nghĩa

Không replace digits bằng regex trên raw URL rồi cho rằng an toàn: URLs có thể chứa UUID, email, base64 token, free-form path, query. Dùng **enum route name** từ API client method, ví dụ NOTE_SYNC, AUTH_REFRESH, MEDIA_UPLOAD. Nếu cần template, bảo đảm fixed allowlist và loại query trước khi telemetry materialization.

### 14.3. Status code và outcome

HTTP 401/403 có thể đại diện expired token, unauthorized tenant, policy denial; telemetry chỉ cần **status_class hoặc sanitized reason enum**. Để phân biệt security failures, backend có thể tổng hợp authorization denied counts theo scope đã kiểm soát, không expose subject IDs trong mobile analytics. HTTP 200 chưa hẳn là business ACK nếu API trả lỗi domain trong body.

### 14.4. Network duration measurement

Chỉ đo từ **monotonic clock** cho elapsed time; wall clock có thể đổi khi user chỉnh thời gian hoặc timezone. Android có elapsedRealtime/monotonic timing, iOS có monotonic time APIs thích hợp; không cần gửi absolute start timestamp ở precision microsecond cho mọi request. Tránh đưa request context PII vào span names.

### 14.5. Retry/backoff và traffic economics

Telemetry phải ưu tiên budget/quotas riêng. Khi HTTP 429/503 từ collector, dùng **Retry-After khi đáng tin, exponential backoff với jitter, bounded queue và age TTL**. Không gửi thêm một error event cho mỗi exporter retry, gây feedback loop. Nếu user dùng roaming/mobile network hoặc low-power mode, policy có thể giảm gửi diagnostics không thiết yếu.

### 14.6. Server-side observability thường có lợi hơn client raw traffic

Backend đã có API route template, response code, request duration và operation outcome. Nếu câu hỏi là backend 5xx rate, tốt hơn đo **server aggregate** thay vì client gửi full request bodies. Chỉ client-only signals như **time-to-first-render sau response**, local cache hit hoặc offline deferral mới cần instrument app.

## 15. Apple privacy: App Privacy details, privacy manifest và ATT

Đây là **ba phạm vi khác nhau**; việc đáp ứng một phạm vi không tự thay các phạm vi còn lại. Cần đọc chính sách Apple/luật áp dụng theo thời điểm release, vì chúng có thể thay đổi.

### 15.1. App Privacy details trong App Store Connect

Apple yêu cầu nhà phát triển mô tả dữ liệu **app và third-party partners** thu, purposes, khả năng liên kết với người dùng và tracking status. **Diagnostics** cũng có thể phải khai báo; không chỉ advertising analytics mới được xem xét. Dữ liệu xử lý **chỉ trên thiết bị** có rules disclosure khác dữ liệu gửi off-device; nếu có transfer/store, phải xem official definition.

### 15.2. PrivacyInfo.xcprivacy là resource/metadata, không là consent

**Privacy manifest** mô tả data types collected và required-reason APIs của app/SDK theo quy định. Một số third-party SDKs cần privacy manifest và signature theo yêu cầu Apple. Việc manifest hợp lệ **không chứng minh user đã đồng ý**, không tự ngăn SDK gửi dữ liệu ngoài danh sách và không thay policy về App Privacy labels.

### 15.3. Required-reason APIs và fingerprinting

Apple có danh sách **required-reason APIs**, với approved reasons và các yêu cầu về manifest. **Fingerprinting bị cấm** theo platform policy, kể cả khi user đồng ý ATT; không dùng các API signals để tạo persistent device identifier phục vụ telemetry. Manifest phải nêu reasons phù hợp actual use, không chọn reason ngẫu nhiên để vượt build review.

### 15.4. ATT không phải hộp “cho phép mọi telemetry”

**App Tracking Transparency** liên quan việc tracking theo định nghĩa của Apple, ví dụ liên kết dữ liệu app với third-party data cho targeted advertising/measurement. Nó **không tự là cùng loại** với user choice cho diagnostics hoặc App Privacy disclosure. Một app không tracking không vì vậy được phép thu mọi diagnostics hay free-form user content. Phải xác định chính xác purpose và luật/chính sách riêng.

### 15.5. Quyền chọn diagnostics/analytics

Nếu FieldNotes cung cấp toggle **“Gửi số liệu cải thiện ứng dụng”**, định nghĩa rõ mục đích, categories, mặc định, opt-in/out và exceptions phải dựa pháp lý/review, không đoán. **Tắt optional analytics** phải thực sự chặn client instrumentation/upload và xử lý queued payloads theo policy; không chỉ ẩn UI toggle trong khi vendor tiếp tục auto-send.

### 15.6. Apple system diagnostics không cùng dữ liệu app vendor tự thu

Apple App Analytics/MetricKit/OS diagnostics có provider reporting/aggregation riêng. Nếu app tự thu/transmit event từ MetricKit tới server/vendor, đó là **luồng dữ liệu mới** cần data mapping và disclosures. Không nói “MetricKit là Apple nên chắc không tính thu thập” khi đội còn upload reports.

## 16. Google Play Data safety: SDKs và loại dữ liệu truyền off-device

### 16.1. Phải bao gồm SDK bên thứ ba

Google Play **Data safety form** bao gồm dữ liệu người dùng được truyền khỏi thiết bị bởi **app hoặc libraries/SDKs**, không chỉ endpoint của nhà phát triển. Nếu crash SDK gửi device metadata/email, developer cần đánh giá và khai báo theo categories/purposes. Không trả “không thu gì” chỉ vì app code không trực tiếp gọi analytics API.

### 16.2. Ephemeral processing và on-device processing khác nhau

Theo Play guidance, dữ liệu chỉ xử lý **on-device không truyền ra ngoài** không được coi là collected trong Data safety scope. Dữ liệu truyền ra để xử lý ephemeral có rules riêng, và Google còn yêu cầu xem xét khai trong form theo định nghĩa. Không lấy việc server xóa ngay làm cớ bỏ mọi disclosure.

### 16.3. Pseudonymous vẫn là user data

Play nêu rõ **pseudonymous data có thể liên kết lại** vẫn cần xem xét disclosure. Hashed email, stable app instance ID, analytics session histories có thể tạo liên kết cá nhân, không gọi chúng là anonymous một cách tùy tiện.

### 16.4. Purpose và optionality phải đúng

Nếu user không thể dùng app mà không gửi telemetry ngoài necessity hợp lệ, không khai optional chỉ vì có link privacy policy. Nếu app đưa choice, cần bảo đảm tất cả users thuộc declared scope có thể thực sự opt-out, và SDK honor lựa chọn. Data safety còn có categories như diagnostics, app activity, identifiers, location và privacy/security practices.

### 16.5. Android vitals và custom SDK là hai nguồn khác nhau

Play Console Android vitals có provider-defined collection/availability, trong khi SDK custom có endpoint/vendor và categories riêng. App developer cần xét **dữ liệu do chính app/third party thu** trong Data safety; không diễn dịch Play vitals provider aggregate làm quyền miễn khai mọi custom diagnostics.

### 16.6. Disclosure phải cập nhật khi code/SDK đổi

Khi bổ sung logging framework, crash SDK, network instrumentation, custom breadcrumb, remote config analytics, hoặc chuyển dữ liệu từ EU region sang vendor khác, rà **Data safety/Privacy policy/data map**. Nhãn đã được duyệt ở version trước không đủ nếu SDK upgrade thay auto-collection.

## 17. Consent, privacy choices, logout và account switch

### 17.1. Không có một boolean áp cho mọi mục đích

Một app có thể xử lý **security/audit logs cần cho service**, **optional crash diagnostics**, **product analytics** và **tracking** theo các căn cứ/chính sách khác nhau. Không dùng cờ duy nhất telemetryEnabled=true để ngầm chấp thuận quảng cáo, identity joining và full crash attachments. Thiết kế **purpose-specific policy** được privacy/legal review.

### 17.2. Ba trạng thái tại client

~~~text
Purpose: OPTIONAL_PRODUCT_ANALYTICS

UNKNOWN / NOT_ASKED
    -> no optional analytics sent until permitted
ALLOWED
    -> only allowlisted events, retention and processing
DENIED / REVOKED
    -> stop new collection, disable vendor exporters
    -> delete unsent queued optional events
    -> follow approved deletion workflow for already received data
~~~

Đây là ví dụ cho một **purpose cần opt-in** theo policy giả định, không phải khẳng định mọi diagnostics ở mọi quốc gia đều đòi đúng một cơ chế consent. Ở các trường hợp có legal basis khác, cần ghi quyết định, notices và user controls đúng yêu cầu áp dụng.

### 17.3. Chặn trước SDK initialization và auto-capture

Một số SDK tự thu launch/session/device metadata khi initialize, dù UI privacy choice chưa hiển thị. Kiểm vendor docs và **disable auto collection by default khi policy yêu cầu**; chỉ enable sau purpose gate. Nếu SDK không hỗ trợ tắt theo mục đích, không dùng cho optional data flow đó.

### 17.4. Revoke phải đi đến storage

Khi user tắt optional analytics:
1. Stop new instrumentation ở source.
2. Stop scheduled exports/in-flight traffic khi khả thi.
3. Delete/quarantine local queued optional events ngay theo policy.
4. Mark purpose consent revision timestamp tại local state.
5. Request deletion/restriction với backend/vendor cho dữ liệu đã thu khi yêu cầu áp dụng, có audit.
6. Không cho buffered event bị flush sau app restart rồi vi phạm lựa chọn.

Không hứa xóa ngay mọi aggregate đã được thực sự anonymize nếu legal/technical policy khác; phải giải thích khả năng xóa dữ liệu còn liên kết danh tính, retention và scope.

### 17.5. Account switch không phải user-identity join tự động

FieldNotes nhiều tài khoản: sau khi USER-A logout và USER-B login, không giữ sessionId/userId A trong telemetry context của B. Có thể **dùng telemetry không gắn account từ đầu** là thiết kế tốt nhất. Nếu có short-lived scoped ID cho support session được user chấp thuận, phải rotate on logout, clear buffers và enforce tenant isolation.

### 17.6. Consent receipts và privacy của chính receipt

Nếu cần lưu consent evidence, chỉ giữ **purpose, policy version, timestamp, result và authorized source** theo legal review; đừng đưa raw user identity hay consent clickstream vào analytics dataset. Audit receipt bảo mật riêng, không copy sang mọi crash/event.

## 18. Offline telemetry queue: bounded, encrypted và thấp ưu tiên

### 18.1. Vì sao cần hàng đợi riêng?

Mobile app có thể offline hàng giờ/ngày, process chết, mạng yếu hoặc user giới hạn dữ liệu. Nếu mỗi telemetry event bắt app chờ HTTP request thì local save bị chậm; nếu đệm vô hạn thì telemetry chiếm storage, pin, network hoặc dữ liệu nhạy cảm. **Queue telemetry tách biệt và thấp ưu tiên hơn outbox nghiệp vụ**.

### 18.2. Sơ đồ luồng

~~~mermaid
flowchart LR
    SOURCE["Business boundary produces safe metric"] --> POLICY{"Purpose and schema gate"}
    POLICY -->|disallowed| DROP["Drop without payload"]
    POLICY -->|allowed| AGG["Aggregate/sample in memory"]
    AGG --> CAP["Bounded local buffer + TTL"]
    CAP -->|network allowed| SEND["TLS exporter with backoff"]
    CAP -->|quota exceeded| DISCARD["Drop old optional events"]
    SEND --> INGEST["Strict server collector"]
    INGEST --> METRIC["Aggregate/suppress, then store"]
    CAP -->|consent revoked| DELETE["Purge queued events"]
~~~

### 18.3. Quota phải đo được

Một **policy fixture** có thể đặt telemetry buffer **tối đa 200 events hoặc 64 KiB**, TTL **24 giờ** cho optional diagnostics, batch upload khi mạng phù hợp và device không low-power. Đây là số minh họa, không phải chuẩn chung. Chọn budget qua test pin/storage/network, nêu behavior khi quota vượt. **Business outbox không được bị xóa** chỉ vì telemetry buffer đầy.

### 18.4. Bảo vệ dữ liệu khi lưu tại thiết bị

Nếu payload có diagnostic metadata nhạy cảm, dùng **platform-protected storage**, encryption at rest phù hợp threat model, tránh plaintext trong cache có backup/shared-container ngoài ý muốn. Không đặt telemetry queue cùng App Group folder nếu không có lý do và entitlement review. Tắt backup khi phù hợp privacy/retention.

### 18.5. Upload theo lifecycle và OS scheduler

Android WorkManager có constraints/backoff, iOS background URLSession/BGTaskScheduler có semantics riêng; **không bảo đảm chạy ngay khi offline→online hoặc khi app bị force-stop**. Gửi khi foreground/app lifecycle cho phép, dùng scheduler phù hợp nhưng **không đánh thức thiết bị liên tục chỉ vì telemetry**. Điều này đặc biệt quan trọng nếu app offline-first dành cho công trường.

### 18.6. Circuit breaker và dead-letter

Khi collector 503/429, tăng backoff và bounded attempts/TTL; khi schema invalid, **drop/quarantine sanitized metadata** chứ không retry payload lỗi mãi. Một queue có thể tự đo **dropped_count theo reason** cục bộ và gửi aggregate sau khi phục hồi, nhưng tránh endless self-report loop.

## 19. Sampling, aggregation và privacy-aware cohort

### 19.1. Sampling không phải “lấy đại 10%” rồi gọi representative

Sampling giúp giảm volume/privacy exposure nhưng có thể tạo bias theo OS, địa lý, network hoặc consent. Cần xác định **sampling unit**: event, session, device, operation hay time window. Không tính rate từ sampled numerator nhưng unsampled denominator.

### 19.2. Một chính sách ví dụ

- Local save **counters/histograms tổng hợp** ở client theo release window.
- **Terminal failures** gửi categorized events với sample rate đã duyệt nếu cần điều tra.
- Success operation raw events mặc định **không gửi**, chỉ aggregate.
- Network telemetry có thể sample low-priority measurements.
- Security P0 phải được đo bằng **backend/business integrity tests** và incident channels, không lệ thuộc optional analytics sampling.

Các lựa chọn là policy minh họa; lựa chọn thực tùy legal review và capacity.

### 19.3. Weighted estimates phải dùng đúng inclusion probability

Nếu sampling events 10% độc lập, 100 observed events không trực tiếp là 100 total events. Có thể ước tính 100/0,1 = 1.000 **nếu sampling design/bias assumptions hợp lệ**, nhưng variance lớn với rare failures. Muốn rate, numerator và denominator phải có same sampling units/probability hoặc dùng estimators được kiểm chứng; tốt nhất aggregate counters đầy đủ tại nguồn nếu phạm vi cho phép.

### 19.4. Small cohorts và suppression

Dù release/OS coarse, một cohort gồm chỉ 1–2 users vẫn có rủi ro nhận diện. Có thể đặt **k-anonymity-like minimum cohort threshold** trước hiển thị analytics, ví dụ 20 eligible observations trong fixture; k không tự bảo đảm anonymity tuyệt đối. Suppress/merge “Other” khi ít samples, hạn chế analyst drill-down.

### 19.5. Percentiles không thể lấy trung bình

Nếu app gửi p95 latency per-device rồi backend tính mean(p95), kết quả không là global p95. Gửi bounded histogram với counts/buckets và merge theo thống kê phù hợp; nếu dữ liệu sparse, báo “insufficient sample”. Không cố vẽ p99 chính xác từ 5 operations.

### 19.6. Ingestion và dashboard phải biết coverage

Mỗi series nên có **source/provider, sampling policy version, observed count, expected coverage, data freshness, analysis window** và unavailable flags. Đừng để “0 events” tự được diễn giải “0 crashes” khi SDK disabled hoặc collector outage.

## 20. Idempotency, clock skew và data quality

### 20.1. At-least-once delivery dễ có duplicates

Mobile exporters có thể retry sau timeout khi server đã nhận batch. Nếu client gửi event_id short-lived ngẫu nhiên theo batch, backend dedup theo **event ID + TTL** hoặc collector-generated receipt. Không cần dùng **business note ID hoặc device ID** để deduplicate telemetry. Nếu event_id là identifier, quản lý TTL/visibility đúng purpose.

### 20.2. Đếm lần thử và operation khác nhau

Một HTTP request attempt thất bại rồi retry có thể tạo hai telemetry observations; với SLI **requests** điều này hợp lệ, với SLI **unique sync operations** thì phải dedup theo logical operation trong nguồn nghiệp vụ và xuất aggregate. Không xóa retries khỏi metric retry_health vì chúng là đúng những gì cần đếm.

### 20.3. Source vs received time

~~~text
event_time_bucket: 2026-12-15T07:00Z..07:59Z
received_at_utc:  2026-12-16T09:30Z
release_build:    ios-2.4.0-2408
delivery_delay:   "over_24h"
source:           "client_offline_aggregate"
~~~

Đây là fixture: user offline có thể gửi muộn. Nếu dashboard dùng received_at để quy toàn bộ failures cho ngày hôm sau, kết luận rollout regression sẽ sai. Đồng hồ client không đáng tin hoàn toàn; backend có ingestion time và clock-skew constraints.

### 20.4. Idempotency window/TTL

Nếu batch được retry sau khi dedup store hết TTL, backend có thể đếm lại. Cân bằng **queue TTL và dedup retention** theo policy, có unique IDs tạm và bounded retries; quá TTL nên drop stale optional telemetry thay vì giữ vô hạn. **Không sử dụng universal device identifier để chống duplicates**.

### 20.5. Schema drift và impossible values

Collector cần phát hiện **negative duration, status code ngoài range, enum reason không có, release build unknown, timestamp quá xa tương lai, nested JSON object trái allowlist**. Mismatch thường phản ánh bug trong instrumentation. Không tự normalize mọi invalid value thành “success”.

### 20.6. Integrity và completeness metrics

Theo dõi **ingest_rejected_count, dropped_on_client_count, collector_unavailable, consent_denied_count** theo aggregated form mà không lập danh sách ai đã từ chối. Khi coverage giảm, dashboard phải có warning **DATA_INCOMPLETE**, không tự báo green. Collector failure không được đẩy xuống app business flow.

## 21. Collector/backend ingestion: bảo vệ dữ liệu ngay từ ranh giới mạng

### 21.1. Kiến trúc tối thiểu

~~~mermaid
flowchart LR
    APP["Mobile: allowlisted aggregate/events"] --> TLS["TLS + bounded exporter"]
    TLS --> API["Ingest gateway: auth, rate limit, size limit"]
    API --> VAL["Schema + purpose + privacy validation"]
    VAL -->|invalid| REJECT["Reject/quarantine minimal error metadata"]
    VAL -->|valid| DEDUP["Dedup, aggregate and suppress"]
    DEDUP --> STORE["Retention-scoped metric storage"]
    STORE --> DASH["Role-scoped dashboard/alerts"]
    STORE --> PURGE["TTL/erasure pipeline"]
~~~

### 21.2. Authentication không đồng nghĩa nhận user credentials

Collector cần bảo vệ chống spam/poisoning và spoofed metrics. Nhưng không nhất thiết phải gửi **nguyên bearer token của API nghiệp vụ** vào telemetry payload. Có thể dùng endpoint auth phù hợp deployment, short-lived scoped credential hoặc server-collected metrics; bảo đảm không log token trong gateway/proxy và không tạo universal user tracker.

### 21.3. Schema + purpose enforcement tại server

Server chỉ nhận approved event names/versions/fields, fixed types, max body size, allowed reason enums và release ID thuộc cohort. Nếu payload có email, note text, full URL, GPS hoặc unknown keys, **reject/drop và alert theo aggregated failure reason**; không giữ raw forbidden payload trong quarantine log khiến sự cố privacy lan rộng.

### 21.4. Transport và vendor boundary

Dùng HTTPS/TLS, certificate validation, principle of least privilege, endpoint allowlist và xử lý proxy logs. IP address có thể được gateway tự ghi trong access logs; xem đó là **data flow cần privacy review**, không giả IP không tồn tại chỉ vì event JSON không có field ip. Hạn chế retention của proxy logs và third-party CDN.

### 21.5. Rate limits và poisoning

Telemetry endpoints có thể bị spoofed clients/bots làm dashboard sai hoặc tiêu tài nguyên. Áp per-client/coarse aggregate controls và statistical sanity checks, **không thu stable device IDs chỉ để chống bot** nếu có biện pháp ít xâm phạm hơn. Dữ liệu từ mobile client về bản chất có thể bị giả; đối chiếu backend authoritative metrics trước khi ra quyết định P0.

### 21.6. Không dùng observability datastore làm customer support database

Dashboard nhân viên support không được drill trực tiếp tới một khách hàng và đọc toàn bộ hành vi/notes nếu purpose chỉ là reliability. Nếu cần hỗ trợ một incident của người dùng, thiết kế **opt-in diagnostic export** riêng, scope hẹp, expiry ngắn và review, không mở data warehouse analytics thành hồ sơ cá nhân vĩnh viễn.

## 22. Retention, deletion và kiểm soát secondary use

### 22.1. Dữ liệu có vòng đời, không phải kho vô hạn

Mỗi purpose cần thời hạn: **client buffer TTL, raw event retention, aggregate retention, backup retention, vendor retention, access log retention**. Không dùng một TTL duy nhất cho mọi loại nếu yêu cầu khác nhau. Cần lưu approved policy và chứng minh scheduler thực xóa, không chỉ ẩn bảng khỏi UI.

### 22.2. Policy minh họa, không phải tiêu chuẩn pháp luật

~~~yaml
retention:
  localQueue:
    maxBytes: 65536
    maxItems: 200
    ttlHours: 24
  sanitizedRawEvents:
    policy: "SHORT_TERM_DIAGNOSTIC_WINDOW"
  aggregateCounters:
    policy: "APPROVED_SLO_HISTORY_WINDOW"
  vendorCopy:
    policy: "CONTRACTUALLY_VERIFIED_TTL"
  deletion:
    process: "AUTOMATED_PURGE_AND_AUDIT"
    owner: "PRIVACY_PLATFORM_TEAM"
  caveat: "All numbers are examples, not a legal retention rule"
~~~

Chỉ **64 KiB/200 events/24 giờ** là values minh họa cho local queue; các policy names là placeholders. Nếu storage policy thực không hỗ trợ TTL hoặc user erasure, phải block purpose rollout hay đổi công cụ.

### 22.3. Thay quyền riêng tư

Consent revoked có thể yêu cầu xóa queued optional telemetry và xóa hoặc hạn chế những datasets còn liên kết với user theo policy/pháp luật. Nếu đã aggregate/thực sự anonymize, khả năng xóa per-user có thể không còn; phải trung thực trong notice và không tạo nhiều join keys “phòng khi xóa”.

### 22.4. Backups và replicas

Xóa trong primary DB nhưng giữ raw events vô thời hạn trong object backups/BI exports không đáp ứng retention design. Tạo documented deletion propagation, bounded backups lifecycle và vendor data deletion support. Không ghi dữ liệu nhạy cảm vào dead-letter queue rồi quên TTL.

### 22.5. Retention ảnh hưởng phân tích dài hạn

Muốn so 6 tháng startup performance, có thể giữ **aggregate histogram by release/month** lâu hơn raw crash attachments, không cần giữ per-device/session history. Chọn resolution đủ cho phân tích, suppress small cohorts. Data retention dài phải có mục đích rõ và policy review.

### 22.6. Kiểm privacy bằng định kỳ audit thực

Dùng synthetic canary data, kiểm collector, storage, vendor export và scheduled deletion. Audit **query all tables/logs** thuộc data flow theo scope được phê duyệt, không chỉ kiểm một dashboard. Kết quả cần evidence về schema, TTL, deleted rows/objects và owner follow-up.

## 23. Third-party SDK governance: không chỉ đọc privacy policy vendor

### 23.1. Inventory SDK và data flow thực

| Câu hỏi | Bằng chứng |
|---|---|
| SDK thu gì auto lúc init? | Docs + traffic capture trong sandbox |
| Có gửi device ID/IP/locale/network? | Network inspection/SDK settings |
| Có capture UI text/screenshots/breadcrumbs? | Default config và runtime tests |
| Có tích hợp advertising/tracking? | SDK modules, sharing contracts |
| Endpoint/region/vendor nào nhận dữ liệu? | Data flow map/processor contract |
| Có opt-out/delete API không? | Test + contract |
| Retention và subprocessors? | DPA/vendor docs/policy approval |
| Apple PrivacyInfo/Play Data safety mapping? | Build report + app disclosures |
| Có emergency kill switch không? | Remote disable/feature flag test |
| Có supply-chain/signature risk? | SDK version/hash/attestation and audit |

### 23.2. SDK defaults có thể bị thay sau upgrade

Upgrade minor version có thể thay default auto-capture, log levels, identifiers hoặc endpoints. CI nên có **network capture regression tests với synthetic data** và review manifest/data safety changes, không tin rằng app-level wrapper tự chặn telemetry do SDK phát thẳng.

### 23.3. Processor contract và privacy notices

Một third-party observability vendor xử lý dữ liệu hộ app vẫn có contractual/security obligations, retention và geographic transfer review. Không đưa cá nhân/tenant data vào vendor trước khi approval. Nếu user-facing privacy notice nói “chỉ crash counts” mà SDK gửi replay session/screenshots, đó là mismatch nghiêm trọng.

### 23.4. SDK attribution khi incident xảy ra

Nếu có user report dữ liệu xuất hiện trong log vendor, xác định **app build + SDK version + event type + endpoint + config + data recipients**. Kill-switch telemetry module, rotate exposed secrets nếu cần, rà disclosure/notification obligations theo policy và giữ incident evidence nhưng không nhân bản dữ liệu lộ.

### 23.5. Cross-platform wrapper không bảo đảm parity

Flutter/Kotlin Multiplatform/React Native dùng chung API telemetry nhưng Android/iOS SDKs có mặc định, permissions và privacy manifests khác nhau. Cần test **actual network payloads trên từng platform**, không chỉ unit test Dart/Kotlin shared interface.

### 23.6. Có thể chọn không cài SDK mới

Nếu câu hỏi vận hành đã được Android vitals, MetricKit/App Store Connect và backend counters giải đáp, việc tích hợp SDK mới tăng attack surface/privacy/energy cost mà chưa chắc thêm giá trị. **Chọn không thu** là một quyết định kỹ thuật hợp lý khi dữ liệu hiện có đủ.

## 24. Dashboards, SLI/SLO và alerts: dữ liệu để ra quyết định

### 24.1. Dashboard tối thiểu cho FieldNotes

~~~text
Release health
  [Android] Play user-perceived crash and ANR by build / OS cohort
  [iOS] App diagnostic/performance aggregates by build
  [Both] Local save success rate by platform and release
  [Both] Sync ACK-eligible confirmed rate
  [Both] Outbox terminal failure and backlog age bucket
  [Both] Startup p95 per defined cohort
  [Both] Telemetry availability/coverage/dropped events

Privacy health
  Schema violations blocked
  Unexpected field leakage tests
  SDK auto-collection checks
  Consent revoke/queue purge success
  TTL deletion verification
~~~

Mỗi widget phải có **source, numerator/denominator, window, sampling, freshness, owner**. Dữ liệu từ Play, MetricKit và custom collector không nên vẽ chung “crash rate” khi chưa chuẩn hóa definitions.

### 24.2. SLO nên gắn user outcome

“99,9% collectors HTTP 200” không đủ nếu app mất note. Mục tiêu tốt hơn là **local commit success**, **sync confirmed**, **startup p95** và **low user-perceived crash/ANR**. Collector availability là guardrail riêng; nếu collector down, dữ liệu chất lượng sản phẩm bị mất và dashboard phải ghi UNKNOWN.

### 24.3. Ví dụ alert policy rõ

Một policy giả định:
- **Stop/hold rollout** nếu observed local-save terminal failure rate **vượt 2% trong cohort candidate với ít nhất 500 eligible unique operations**, và tín hiệu được source/quality verified;
- **Chỉ xem xét advance rollout** nếu có **ít nhất 1.000 eligible operations** và failure rate **không quá 2%**, cùng các security/crash/sync gates khác;
- Nếu sample quá nhỏ, missing data hoặc SLI không reliable, trạng thái **HOLD/PENDING**, không tự GO.

Ngưỡng 2%, 500, 1.000 là **fixtures phục vụ bài tập**, không phải industry standard hay Google/Apple threshold.

### 24.4. Alert phải có người chịu trách nhiệm và runbook

Alert policy gồm owner, severity, response, affected platform/build, rollback/pause control, evidence links và communication. Nếu alert không dẫn đến hành động cụ thể, cân nhắc hạ level sang dashboard. Tránh paging theo raw event volumes vì collector retry/duplicates có thể gây ồn.

### 24.5. Comparison phải kiểm bias

Candidate mới có thể chỉ phân phối cho internal testers dùng iPhone đời mới hoặc Android OS mới. So candidate với stable cần **match cohort/time/rollout exposure**, không lấy stable 6 tháng trước so một giờ của candidate rồi kết luận nhân quả. Confidence/denominator và observability coverage phải có.

### 24.6. Privacy dashboard cũng có SLO

Ví dụ: **0 forbidden fields transmitted** trong synthetic canary tests, 100% optional queue purges successful trong test, đúng retention TTL. Không cần gắn user ID vào privacy dashboard để chứng minh không rò dữ liệu; dùng synthetic fixtures và aggregated compliance evidence.

## 25. Incident response, rollout và mức tin của telemetry

### 25.1. Khi tín hiệu có P0 impact

Nếu FieldNotes có nghi ngờ **note mất sau process death**, **cross-account photo leak** hoặc **server ACK sai**, đừng chờ optional telemetry sample đủ lớn mới điều tra. Stop rollout/disable risky feature nếu policy cho phép, dùng backend audit và controlled reproduction. Telemetry là chỉ dấu, không thay bằng chứng nghiệp vụ.

### 25.2. Dựng timeline release

~~~text
Release build -> rollout cohort -> user-observed SLI
    -> backend authoritative counters
    -> confirmed incident/triage
    -> pause rollout / hotfix / safe feature flag
    -> new build and verification
    -> monitoring window and closeout
~~~

Ghi exact build ID từ release ledger, source and symbol file references nếu cần, timestamps UTC, affected cohort và confidence. Không gắn raw note IDs vào incident dashboard public.

### 25.3. Tách collector outage và app bug

Nếu từ 12:00 mọi metrics về 0 đồng thời telemetry exporter errors tăng, có thể là **collector outage**, không phải ứng dụng đột nhiên hết crashes/sync issues. Cần data availability indicator và fallback như Play Android vitals, App Store diagnostics, backend counters; tất cả đều có sampling/delay riêng.

### 25.4. Emergency diagnostics phải bounded

Khi cần diagnostic mode sâu hơn:
- Document exact question, owner, users/cohort/period;
- Ưu tiên synthetic or internal QA reproduction;
- Chỉ thu fields đã review, TTL ngắn và permissions hạn chế;
- Khi user-generated diagnostic export, có explanation/choice riêng;
- Không thu full screen replay/note text/token mặc định;
- Có kill-switch và tự tắt khi incident đóng.

### 25.5. Rollback action không tự rollback cài đặt

Tạm dừng staged rollout, đổi server feature flag hoặc phát hotfix là các actions khác nhau, tùy Google Play/App Store constraints. Một user offline có thể vẫn chạy bản cũ. Telemetry và support dashboards phải hiển thị **release build thực**, không tự coi Git revert là thiết bị đã rollback.

### 25.6. Postmortem và giảm dữ liệu không cần thiết

Sau incident, review cả **hiệu quả của telemetry**: trường nào giúp xử lý, trường nào không dùng và có thể xóa, đoạn nào làm collector unreliable, có SDK nào thu quá mức. Cập nhật purpose register, tests, retention và runbook. Mục tiêu không phải “sau mỗi sự cố bật thêm 100 events”.

## 26. Ma trận 60 test cases về telemetry tối thiểu và reliability

Đây là **bộ đề kiểm thử**, không có 60 tests nào đã được chạy trong production chỉ vì được liệt kê. Mỗi case cần **Test ID, purpose/schema version, build/OS scope, expected, observed, PASS/FAIL/BLOCKED/NOT_RUN, privacy review và evidence**. Tất cả payload injection dùng **synthetic note/customer data**; không đưa credentials/ảnh khách thật vào tool để test redaction.

### 26.1. Taxonomy, minimization và consent — T01 đến T20

| ID | Thử nghiệm | Kết quả kỳ vọng |
|---|---|---|
| **T01** | Event có note text tự do | Reject trước serialization/upload |
| **T02** | Crash exception chứa bearer token | Sanitize; không có token trong exporter |
| **T03** | HTTP URL chứa note ID và query | Chỉ route enum/templated class |
| **T04** | Ảnh/EXIF GPS xuất hiện trong diagnostic attachment | Reject attachment hoặc disable capture |
| **T05** | Event thêm unknown JSON field | Strict allowlist fail |
| **T06** | Reason enum UNKNOWN nhưng message chứa user data | Không upload message |
| **T07** | High-cardinality userId label trong metric | Schema/policy block |
| **T08** | Hashed email được gắn là anonymous | Privacy review rejects label |
| **T09** | User declines optional analytics trước SDK init | Không có auto-send optional events |
| **T10** | User revokes optional analytics | Stop events và purge local optional queue |
| **T11** | SDK exporter vẫn gửi sau opt-out | Test FAIL; kill-switch/vendor review |
| **T12** | Logout USER-A/login USER-B | No A context/identifier in B payload |
| **T13** | Purpose ID không có owner/decision | Schema registry reject |
| **T14** | PrivacyInfo.xcprivacy thiếu actual third-party SDK obligations | Compliance gate REVIEW/BLOCK |
| **T15** | Play Data safety bỏ dữ liệu SDK truyền khỏi thiết bị | Disclosure gate FAIL |
| **T16** | Product analytics purpose dùng diagnostic data cho ad targeting | Unauthorized secondary use blocked |
| **T17** | PII nằm trong Logcat/os.Logger breadcrumbs | Redaction test FAIL |
| **T18** | Data retention TTL hết hạn | Erasure/audit proves deletion |
| **T19** | Privacy cohort chỉ 1 observation | Suppress/merge before display |
| **T20** | Approved schema với chỉ safe fields | Serialization + ingest pass đúng scope |

### 26.2. Android/iOS và offline telemetry — M01 đến M20

| ID | Thử nghiệm | Kết quả kỳ vọng |
|---|---|---|
| **M01** | Android user-perceived crash rate từ Play | Dùng Play DAU denominator |
| **M02** | Android ANR được tính nhầm crash | Giữ metric semantics riêng |
| **M03** | Crash SDK unhandled exception khi offline | Báo missing/delayed, không giả no crash |
| **M04** | iOS legacy MXMetricManager trên OS mới | Version-aware migration/availability |
| **M05** | iOS MetricKit daily payload đến trễ | Không buộc real-time SLA |
| **M06** | iOS diagnostic payload chứa free-form user content | Sanitize or block export |
| **M07** | Local DB commit failure | Count failure reason; no note text |
| **M08** | UI Saved trước DB durability | Product test FAIL; telemetry không che |
| **M09** | Server ACK cần sau local save | Ghi separate local vs synced outcomes |
| **M10** | Retry 4 HTTP sends cho 1 logical operation | 4 attempts nhưng 1 unique operation |
| **M11** | User offline 2 ngày | Deferred, không terminal failure |
| **M12** | App process death khi queue có optional events | Bounded recovery, business data unaffected |
| **M13** | Telemetry queue đầy trong khi outbox lưu phiếu đang chờ | Drop telemetry, retain outbox |
| **M14** | Telemetry 429/503 | Backoff/jitter, no retry storm |
| **M15** | Missing camera permission | Graceful app flow, no sensitive photo logs |
| **M16** | OS kills background telemetry worker | No false promise of timed upload |
| **M17** | GPS/device serial lộ qua default SDK field | Runtime network audit detects/block |
| **M18** | Startup p95 từ các thiết bị refresh rates khác nhau | Context-aware metric/aggregation |
| **M19** | App low power/roaming | Respect upload policy/budget |
| **M20** | Collector failed nhưng local save thành công | Business operation unaffected |

### 26.3. Ingestion, metrics, alerting và lifecycle — R01 đến R20

| ID | Thử nghiệm | Kết quả kỳ vọng |
|---|---|---|
| **R01** | Unknown event schema_version | Reject/quarantine sanitized metadata |
| **R02** | Duration âm hoặc impossible outcome | Reject invalid metric |
| **R03** | 80 duplicate sends trong batch 480 | Dedup 400 unique events/operations theo scope |
| **R04** | Retry event dùng new business note ID làm dedup label | Reject raw business identifier |
| **R05** | Client timestamp lệch/ngày khác received time | Preserve both/time bucket with confidence |
| **R06** | Collector unavailable 2 giờ | Data freshness UNKNOWN, not green zero |
| **R07** | Sampled numerator vs full denominator | Refuse misleading raw rate |
| **R08** | Histogram p95 calculated as avg of device p95 | Statistical validation FAIL |
| **R09** | Small cohort dưới privacy threshold | Suppress/merge group |
| **R10** | Client buffer 230 events với max 200 | Drop 30 optional per policy |
| **R11** | Quota TTL expired queued events | Expired items purged |
| **R12** | Vendor data copy persists after allowed TTL | Compliance issue, deletion escalation |
| **R13** | Ingest unknown field có token | Reject without raw token in server logs |
| **R14** | Gateway/proxy logs full IP + bearer token | Security/privacy audit FAIL |
| **R15** | Unauthorized dashboard role reads sensitive events | Denied and audited |
| **R16** | Alert crash rate từ Play bị nhầm SDK session rate | Source/denominator gate blocks |
| **R17** | Candidate 600 eligible/18 failures, gate 2% after min500 | STOP/PAUSE rollout |
| **R18** | Hotfix 900 eligible/9 failures nhưng min1000 để advance | HOLD/PENDING despite 1% |
| **R19** | Hotfix 1100 eligible/10 failures, other gates verified | Eligible for owner GO review |
| **R20** | P0 tenant leak confirmed nhưng metrics healthy | NO-GO; security overrides score |

**Tổng 60 ca:** T01–T20, M01–M20, R01–R20. Đây là test catalog theo mục đích và rủi ro, **không** là execution report. Test M01/M04 dùng provider definitions/APIs có thể thay theo phiên bản; implementer phải đọc tài liệu hiện hành và pin test environment.

### 26.4. Execution evidence record

~~~text
TEST_ID                  : T02
PURPOSE_ID               : FN-OBS-DIAGNOSTICS
SCHEMA_VERSION           : 1
PLATFORM_BUILD           : ios / approved build
INPUT_FIXTURE            : synthetic token embedded in exception
EXPECTED                 : no token ever leaves client
OBSERVED_NETWORK_PAYLOAD : only after test
OBSERVED_SERVER_LOG      : only after test
RESULT                   : NOT_RUN
EVIDENCE                 : redacted restricted test report ID
OWNER                    : privacy + mobile platform
~~~

### 26.5. Có lỗi không thể “chữa” bằng tăng sampling

Lỗi UI mất dữ liệu, cross-tenant leak hay signing compromised không thể coi an toàn vì optional telemetry chỉ ghi 1/1.000. Dùng backend integrity tests, incident evidence và mandatory rollout gates riêng.

### 26.6. Bộ test phải kiểm absence of data

Một telemetry event “PASS” không chỉ là JSON parse success; phải assert **không có** forbidden keys/values trong client buffer, network, collector logs, vendor exports và BI tables theo scope. Có thể dùng canary strings giả **SECRET_CANARY_TEST_ONLY** để kiểm data egress nhưng tuyệt đối không dùng token thật.

### 26.7. Platform compatibility

Android native Kotlin/Compose và iOS Swift/MetricKit cần kiểm riêng. Với shared telemetry abstraction, implementer phải test actual SDK config/network capture hai platform. Không suy có cùng event class nghĩa cùng OS privacy behavior.

### 26.8. Mốc thực thi

Khi triển khai thật, mỗi test phải ghi status **PASS/FAIL/BLOCKED/NOT_RUN**; không xóa NOT_RUN khỏi mandatory denominator để báo tỷ lệ xanh. Test purpose policy cần được review sau mỗi SDK/vendor upgrade, không chỉ một lần trước app release.

## 27. Bài tập FieldNotes: ba ca độc lập về minimization, offline và rollout

Các ca A/B/C **độc lập**. Không cộng số fields, unique operations hay release cohorts giữa các ca; dữ kiện là **fixtures có đủ số liệu** để giải bài, không là production telemetry. Kết quả được tính đúng theo quy tắc mỗi ca. Đọc đề rồi tự tính trước khi xem đáp án mục 28.

### 27.1. Quy tắc chung

1. Chỉ **VERIFIED** có evidence mới tính pass; FAIL/UNKNOWN/NOT_RUN chưa pass.
2. Khi sửa payload schema/SDK config, các checks trước đó cần **re-verify trên build mới**. Đề ghi rõ điều này được thực hiện sau mỗi lần sửa.
3. Không để P0 privacy/security leak thành GO chỉ vì đa số checks pass.
4. Event delivery duplicates không tạo **logical operations** mới.
5. Deferred vì offline không tự được coi là terminal failure.
6. Chỉ so release cohorts khi metric source/denominator/window thực sự tương thích.
7. Sampling/consent và ingestion gaps phải được báo, không giả dữ liệu quan sát hoàn toàn đại diện.
8. Các thresholds và queue budgets là **policy giả định**, không thuộc chuẩn Apple/Google.
9. Không dùng identifiers business hoặc user IDs để “chữa” thiếu chi tiết trong analytics.
10. Đạt 100% internal evidence scope chưa đồng nghĩa production rollout đã hoàn tất.

### 27.2. Ca A — audit schema và SDK dữ liệu tối thiểu

Nhóm FieldNotes chuẩn bị thêm diagnostics cho **local_save_result**. Có **18 mandatory telemetry privacy checks**. Baseline:

| Nhóm | Số checks | Trạng thái | Chi tiết |
|---|---:|---|---|
| **A-V** | **10** | VERIFIED | Purpose/owner, enum reason, release cohort, OS major, count aggregation, TLS, schema version, access roles và các checks an toàn khác |
| **A-X** | **4** | FAIL | Client/SDK còn gửi **note title**, raw URL với note ID, **stable device identifier** và **photo EXIF GPS** |
| **A-U** | **2** | UNKNOWN | Chưa xác minh SDK subprocessors/data recipients; chưa xác minh retention/deletion API của vendor |
| **A-N** | **2** | NOT_RUN | Chưa test xóa local queued events khi revoke optional analytics; chưa test clear old telemetry context khi USER-A logout/USER-B login |

**Tổng 10+4+2+2=18**. Các checks ban đầu VERIFIED là độc lập và không chứa các bốn lỗi A-X.

**A1:** SDK config/schema được thay để **không tạo/gửi** bốn fields nhạy cảm. Team dùng synthetic canary test kiểm traffic, local buffer và collector; re-verify đủ **10 A-V** trên build mới. Bốn checks A-X thành VERIFIED, hai A-U và hai A-N còn nguyên.

**A2:** Vendor security/privacy review cung cấp evidence về **data recipients/subprocessors** và **retention/deletion API**; team kiểm bằng sandbox/dry-run phù hợp, hai A-U thành VERIFIED. Không thay các groups khác.

**A3:** Hai tests optional analytics revoked và account switch PASS, với queued optional events bị purge và không có context USER-A trong payload USER-B. Hai A-N thành VERIFIED, không có issue mới.

**Câu hỏi Ca A:**

1. Có bao nhiêu mandatory checks?
2. Baseline có bao nhiêu VERIFIED và unresolved?
3. Baseline verified coverage là bao nhiêu?
4. Vì sao gửi title/URL/device ID/EXIF không được coi “đã ẩn danh”?
5. Sau A1 có bao nhiêu VERIFIED và coverage?
6. Vì sao A1 phải reverify cả 10 A-V trên build mới?
7. Sau A2 có bao nhiêu VERIFIED và coverage?
8. Sau A3 có bao nhiêu VERIFIED và coverage?
9. Nếu A3 đạt 18/18, đã có quyền thu thêm full notes để support chưa?
10. Có thể dùng một “consent” cho analytics để bỏ qua việc chặn user content và token không?

### 27.3. Ca B — unique operations, offline deferral và queue cap

Một source **đã được purpose/privacy review** đo **terminal state của logical sync operations**. Không thu note ID, user ID hay body. Trong một cửa sổ quan sát, pipeline nhận **480 deliveries**; có **80 deliveries trùng** do exporter retry. Dedupe theo **ephemeral telemetry event IDs** đã verified cho ra unique observations tương ứng **400 logical operations** trong fixture. Chúng có **terminal/deferral outcomes loại trừ nhau**:

| State | Unique operations | Giải thích |
|---|---:|---|
| **SERVER_ACKED** | **300** | Đã có server authoritative confirmation |
| **DEFERRED_OFFLINE** | **80** | Thiết bị offline, chưa eligible/terminal |
| **TERMINAL_FAILED** | **20** | Đã hết retries theo policy/failed terminal |
| **Tổng** | **400** | 300+80+20, không đếm 80 duplicates |

**Định nghĩa để tính** trong bài: eligible operations = **SERVER_ACKED + TERMINAL_FAILED**. **DEFERRED_OFFLINE** loại khỏi eligible denominator của confirmed rate, nhưng vẫn theo dõi riêng để phát hiện backlog.

Trong một **batch queue kiểm thử độc lập về storage**, client có sẵn **180 optional telemetry events** chưa gửi. Có **50 events mới** tới trước flush. Policy max **200 events**, không đè/xóa business outbox, và khi vượt ngưỡng sẽ drop **oldest optional telemetry events**. Không có TTL expiry khác trong fixture; mỗi event có cùng đơn vị đếm.

**Câu hỏi Ca B:**

1. Tổng raw deliveries là bao nhiêu?
2. Có bao nhiêu duplicate deliveries?
3. Có bao nhiêu unique logical observations/operations sau dedup?
4. Eligible operations để tính confirmed rate là bao nhiêu?
5. Server-confirmed rate trên eligible là bao nhiêu phần trăm?
6. Terminal-failure rate trên eligible là bao nhiêu phần trăm?
7. Deferred-offline fraction trên toàn bộ unique operations là bao nhiêu?
8. Sau khi thêm 50 vào 180, queue sẽ giữ bao nhiêu và drop bao nhiêu?
9. Vì sao không nên gửi note IDs hoặc user IDs để dedup telemetry?
10. Nếu exporter bị outage làm thiếu dữ liệu, có thể xem tỷ lệ tính từ số events nhận được là toàn bộ sản phẩm không?

### 27.4. Ca C — rollout guardrail dựa sample đủ và data tối thiểu

Đội FieldNotes giám sát **local save terminal failures trên unique eligible save attempts**. Các counters được thu theo **release/platform cohort, đã qua purpose/privacy review, không có note/user IDs**. Theo policy fixture:
- **STOP/PAUSE** candidate nếu observed failure rate **> 2%** và ít nhất **500 eligible operations** trong cohort được xác minh.
- **Xem xét ADVANCE** nếu candidate có ít nhất **1.000 eligible operations**, failure rate **≤ 2%**, dữ liệu mới/đủ coverage và các **security/crash/approval gates** độc lập PASS.
- Nếu samples dưới ngưỡng ADVANCE hoặc data incomplete, **HOLD/PENDING**, không tự GO.
- Không cộng các cohorts/release versions làm một denominator.

Số liệu:

| Release cohort | Eligible unique saves | Terminal failures | Ghi chú |
|---|---:|---:|---|
| **Stable 2.4.0** | **5.000** | **25** | Comparator, không trộn vào candidate |
| **Candidate 2.4.1** | **600** | **18** | Cohort mới khi rollout |
| **Hotfix 2.4.2 — phase 1** | **900** | **9** | Bản đã sửa, khác binary |
| **Hotfix 2.4.2 — bổ sung** | **200** | **1** | Additional unique saves không trùng phase 1 |

Giả định các operations đúng scope, không sampling bias/ingestion missing data trong fixture, đủ freshness; P0 security không phát sinh, nhưng **chưa có thông tin Apple/Google store đã publish cho toàn bộ user**. Hotfix 2.4.2 phase bổ sung **cộng vào chính cohort 2.4.2**, không cộng vào stable/candidate.

**Câu hỏi Ca C:**

1. Failure rate stable 2.4.0 là bao nhiêu?
2. Failure rate candidate 2.4.1 là bao nhiêu?
3. Candidate có failure rate gấp bao nhiêu lần stable?
4. Candidate đáp ứng điều kiện STOP/PAUSE không, và vì sao?
5. Failure rate hotfix phase 1 là bao nhiêu?
6. Sau phase 1, có được ADVANCE theo policy không? Vì sao?
7. Sau 200 saves bổ sung, hotfix có tổng bao nhiêu eligible và failures?
8. Failure rate hotfix sau bổ sung là bao nhiêu (làm tròn hai chữ số)?
9. Hotfix có đủ điều kiện **được cân nhắc** ADVANCE chưa, còn gates gì?
10. Nếu collector outage/opt-out bias làm số liệu không tin cậy, có được lấy 0 observed failures hoặc số liệu hiện có để GO không?

### 27.5. Hồ sơ bài thực hành nộp

Ngoài 30 câu trả lời, nộp:
1. Purpose register có owner, question, decision và TTL.
2. Data flow map client→collector→vendor/warehouse→purge.
3. Event schema v1 với allowed fields/enum/categorization.
4. Danh sách forbidden fields và synthetic canary tests.
5. Sự khác biệt diagnostics, product analytics và tracking.
6. Android vitals vs SDK denominator guide.
7. iOS MetricKit version-aware metrics/diagnostics plan.
8. Offline save vs server ACK definitions.
9. Bounded telemetry queue/policy so với business outbox.
10. Sampling/bucket/privacy cohort rules.
11. Retry/dedup design không dùng business identifiers.
12. Consent/opt-out/user switch state transitions.
13. Apple PrivacyInfo.xcprivacy và App Privacy details mapping.
14. Google Play Data safety/third-party SDK audit.
15. Collector schema reject/quarantine design.
16. TTL/backup/vendor deletion verification plan.
17. Release dashboard có confidence/coverage.
18. Rollout STOP/HOLD/ADVANCE decision record.
19. Ít nhất 12 test IDs mục 26 có executed evidence từ sandbox nếu triển khai.
20. One-page privacy+reliability postmortem giả định.

### 27.6. Phân biệt các ca

**Ca A** là 18 checks privacy/schema, **Ca B** là 400 unique operations và một queue budget độc lập, **Ca C** là cohorts của các release khác nhau. Không lấy 18/18 của Ca A làm mẫu số cho sync rate Ca B, hoặc cộng stable saves vào candidate để giảm failure rate Ca C.

## 28. Đáp án và giải thích: minh bạch về mẫu số, consent và release action

### 28.1. Ca A — 10/18, 14/18, 16/18, 18/18

Baseline có **18 required checks**, **10 VERIFIED**, 4 FAIL, 2 UNKNOWN và 2 NOT_RUN.

\[
\text{Baseline coverage} = \frac{10}{18}\times100\% \approx 55{,}56\%.
\]

**Unresolved = 4+2+2=8**. Bốn fields đang gửi gồm **note title, raw URL/note ID, stable device identifier, EXIF GPS**; những trường này có thể trực tiếp hoặc gián tiếp tái nhận diện, một hash hoặc lời nói “for diagnostics” không tự làm chúng anonymous. **NO-GO** cho collector/SDK optional vì vi phạm data minimization và thiếu consent/vendor evidence.

**A1:** loại bốn fields ở source và SDK, synthetic leak tests PASS, 10 checks cũ reverify trên build mới → **14/18 = 77,78%**. Nếu 10 checks cũ không reverified, không được kế thừa kết quả vào build đã đổi.

**A2:** vendor recipients/subprocessors và deletion/retention contract được xác minh → **16/18 = 88,89%**.

**A3:** revoke optional analytics purge queue và account switch không giữ context cũ → **18/18 = 100%** trong scope purpose/schema/privacy checks của fixture.

| Giai đoạn | VERIFIED | Unresolved | Coverage | Quyết định |
|---|---:|---:|---:|---|
| Baseline | **10** | **8** | **55,56%** | NO-GO |
| A1 | **14** | **4** | **77,78%** | Chưa đủ vendor/choice checks |
| A2 | **16** | **2** | **88,89%** | Chưa verify revoke/account switch |
| A3 | **18** | **0** | **100%** | Eligible for separate approved telemetry rollout |

18/18 **không cấp quyền gửi thêm raw notes**; mọi field/purpose mới cần review. Consent cho optional analytics **không** cho phép lưu tokens hoặc tiết lộ data tenant khác; cần security/data minimization independent gates.

### 28.2. Ca B — dedup và mẫu số đúng

**Raw deliveries:** 480. **Duplicates:** 80. **Unique:** 480−80 = **400**.

Ba outcomes unique: **300 ACKED + 80 DEFERRED + 20 TERMINAL_FAILED = 400**. Theo định nghĩa bài, **eligible = 300 + 20 = 320**.

\[
\text{ServerConfirmedRate}_{eligible} =
\frac{300}{320}\times100\% = 93{,}75\%.
\]

\[
\text{TerminalFailureRate}_{eligible} =
\frac{20}{320}\times100\% = 6{,}25\%.
\]

\[
\text{DeferredFraction}_{allUnique} =
\frac{80}{400}\times100\% = 20\%.
\]

**Không** tính 300/480 = 62,5% như confirmed unique operation rate vì 480 là **delivery attempts có duplicate**. Cũng không gọi 80 offline deferrals là terminal failures; chúng thuộc nhóm pending/deferred và phải theo dõi backlog riêng.

**Queue kiểm thử độc lập:** 180 + 50 = **230 optional events**, max 200 → **giữ 200**, **drop 30 oldest optional telemetry events** theo policy. **Không xóa business outbox**.

| Đại lượng | Kết quả |
|---|---:|
| Raw deliveries | **480** |
| Duplicate deliveries | **80** |
| Unique operations | **400** |
| Eligible operations | **320** |
| ACKED/eligible | **93,75%** |
| TERMINAL_FAILED/eligible | **6,25%** |
| DEFERRED/all unique | **20%** |
| Queue before cap | **230 events** |
| Queue retained | **200 events** |
| Queue dropped | **30 events** |

Dedupe telemetry dùng **ephemeral event IDs + TTL** hoặc aggregate logic; không gửi raw note/user IDs để join. Nếu exporter outage/consent exclusions khiến nhiều observations thiếu, tỷ lệ trên observed sample không tự đại diện toàn bộ installed user base; cần report coverage/bias/source freshness.

### 28.3. Ca C — stable 0,5%, candidate 3%, hotfix 1% rồi 0,91%

**Stable 2.4.0:** 25 failures / 5.000 eligible operations = **0,5%**.

**Candidate 2.4.1:** 18/600 = **3%**. So same SLI definitions, 3% / 0,5% = **6 lần stable rate** trong fixture. Candidate có **600 ≥ 500** và **3% > 2%**, nên **STOP/PAUSE** theo giả định policy.

**Hotfix 2.4.2 phase 1:** 9/900 = **1%**. Dù dưới 2%, **900 chưa đạt 1.000** eligible để được xét advance → **HOLD/PENDING**. Không gọi 1% là GO khi denominator chưa đủ.

**Hotfix sau bổ sung:** tổng **900+200 = 1.100 eligible**, **9+1 = 10 failures**.

\[
\text{HotfixFailureRate} =
\frac{10}{1100}\times100\% \approx 0{,}91\%.
\]

Với dữ liệu đầy đủ/tin cậy như đề giả định, **1.100 ≥ 1.000** và **0,91% ≤ 2%**, hotfix **đủ điều kiện ĐƯỢC XEM XÉT ADVANCE**, chưa tự động GO. Vẫn phải xác minh crash/ANR, privacy/security P0, App Store/Play review, approval/rollout action và quan sát trên cohort phù hợp. Một collector outage hoặc opt-out bias khiến data không đại diện cần **HOLD/INVESTIGATE**, không điền 0 failures hay cộng stable cohort để làm đẹp tỷ lệ.

| Release / mốc | Eligible | Failures | Rate | Decision theo fixture |
|---|---:|---:|---:|---|
| Stable 2.4.0 | **5.000** | **25** | **0,50%** | Comparator |
| Candidate 2.4.1 | **600** | **18** | **3,00%** | **STOP/PAUSE** |
| Hotfix 2.4.2 — phase 1 | **900** | **9** | **1,00%** | **HOLD** (dưới 1.000) |
| Hotfix 2.4.2 — cumulative | **1.100** | **10** | **0,91%** | Eligible for owner review |

Không tính \(\frac{18+25}{600+5000}\) làm tỷ lệ candidate: đó là trộn hai releases. Không dùng error rate thấp làm lý do bỏ P0 tenant data leakage.

### 28.4. Bảng tự đối chiếu ngắn gọn

~~~text
CA A — Privacy/schema checks:
  Total 18; baseline 10 VERIFIED, 8 unresolved
  10/18=55.56%
  A1 14/18=77.78%
  A2 16/18=88.89%
  A3 18/18=100% in approved purpose scope

CA B — Offline telemetry counting:
  Deliveries 480; duplicates 80; unique 400
  ACKED 300; DEFERRED_OFFLINE 80; TERMINAL_FAILED 20
  Eligible 300+20=320
  Confirmed 300/320=93.75%
  Terminal failed 20/320=6.25%
  Deferred 80/400=20%
  Optional telemetry queue 180+50=230; max 200; drop 30

CA C — Independent release cohorts:
  Stable 25/5000=0.50%
  Candidate 18/600=3.00% (6x stable): STOP
  Hotfix phase 1 9/900=1.00%: HOLD
  Hotfix cumulative 10/1100=0.91%: eligible review
  Not an actual Play/App Store release decision.
~~~

### 28.5. Thang đánh giá bài tập

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Ca A: minimization, vendor review, consent | **25%** | Đúng 10,14,16,18/18; không thu sensitive fields |
| Ca B: dedup, eligible denominator, queue | **25%** | 400 unique, 320 eligible, 93,75%, 6,25%, 20%, drop 30 |
| Ca C: STOP/HOLD/ADVANCE | **25%** | 0,5%; 3%; 6x; 1%; 0,91% và quyết định |
| Android/iOS telemetry semantics | **10%** | Phân biệt Android vitals/MetricKit/SDK measurements |
| Privacy/security/SDK lifecycle | **10%** | Purpose register, no PII, retention, choices |
| Trung thực về dữ liệu | **5%** | Không gọi fixtures là executed telemetry |

Tổng **100%**. Không đạt nếu dùng 480 deliveries làm mẫu số unique operations, gộp stable/candidate cohorts, hoặc cho phép user-content SDK data chỉ vì đã bật analytics consent.

## 29. 50 anti-patterns của telemetry sau phát hành

1. **Gắn analytics SDK trước khi có purpose statement**, thu trước rồi mới tìm việc dùng.
2. **Gửi Note object toàn bộ thay vì reason enum**, vô tình thu nội dung phiếu.
3. **Đưa ảnh công trường/thumbnail/EXIF vào crash report**, lộ dữ liệu nhạy cảm.
4. **Log Authorization token/Cookie khi API fail**, lộ credentials.
5. **Ghi full URL có note ID, query, email vào network trace**, path trở thành identifier.
6. **Thêm userId/tenantId vào mọi metric label**, tạo privacy/cardinality risk.
7. **Coi hashed email là anonymous tuyệt đối**, không xét re-identification.
8. **Lấy stable device identifier để dedup exporter retries**, purpose không cần.
9. **Dùng IDFA hoặc hardware fingerprint cho crash diagnostics**, sai phạm vi.
10. **Thu GPS chỉ vì kỹ thuật viên ở công trường**, không liên quan reliability metric.
11. **Gắn timestamps microsecond cùng model/locale chi tiết**, tạo quasi-identifier.
12. **Thu mọi tap/click để chẩn đoán crash**, hidden product tracking.
13. **Dùng free-form exceptionMessage thay enum**, error có thể chứa payload.
14. **Gửi HTTP body/response body từ interceptor mặc định**, có customer data.
15. **Tự động chụp screenshot/session replay khi lỗi**, không có consent/purpose rõ.
16. **Chỉ redact ở dashboard, raw data vẫn nằm warehouse**, data leak vẫn xảy ra.
17. **Server collector nhận unknown fields và lưu để phân tích sau**, schema drift.
18. **Log invalid payload có secret nguyên văn khi reject**, tạo leak ở gateway.
19. **Coi HTTPS tự xóa nghĩa vụ minimization**, transport không giải quyết scope.
20. **Bật toàn bộ vendor auto-collection mà không audit SDK**, trái privacy mapping.
21. **Chỉ rà app source, bỏ dữ liệu SDK third-party tự gửi**, disclosure thiếu.
22. **Coi PrivacyInfo.xcprivacy là user consent**, nhầm manifest và choice.
23. **Coi Play Data safety form là giấy phép thu mọi thứ đã khai**, purpose creep.
24. **Coi ATT prompt là permission cho toàn bộ diagnostics**, hiểu sai tracking.
25. **Dùng optional analytics opt-in để hợp thức hóa upload secrets**, không hợp lệ.
26. **Tắt UI analytics toggle nhưng exporter vẫn gửi**, lựa chọn bị bỏ qua.
27. **Không xóa optional buffered events khi opt-out**, old payload vẫn bị flush.
28. **Giữ USER-A telemetry context khi USER-B login**, account linkage/leak.
29. **Không kiểm vendor deletion/retention**, data tồn tại ngoài policy.
30. **Đặt raw event retention vô hạn “phòng sự cố tương lai”**, thiếu sunset.
31. **Backup lưu user diagnostics lâu hơn primary**, erasure gap.
32. **Dùng analytics warehouse làm customer support identity timeline**, secondary use.
33. **Dùng failed telemetry upload làm lý do fail local note save**, phá business path.
34. **Để telemetry buffer lấp đầy disk và đẩy mất outbox**, sai ưu tiên.
35. **Tạo foreground service chỉ để gửi optional analytics**, tốn pin/quyền.
36. **Retry collector 503 liên tục không backoff**, gây traffic storm.
37. **Để event bị retry sinh telemetry error event mới vô hạn**, feedback loop.
38. **Đếm mọi delivery retry là một unique sync operation**, double count.
39. **Tính failures/attempts rồi gọi user-perceived crash rate**, sai denominator.
40. **Cộng Android Play crash rate với iOS MetricKit hangs**, khác nguồn/semantics.
41. **Coi MetricKit daily reports là real-time event stream**, kỳ vọng sai.
42. **Chỉ dùng MXMetricManager legacy khi SDK mới đã đổi API**, không có availability plan.
43. **Tính mean(per-device p95) rồi gọi global p95**, sai thống kê.
44. **Lấy sampled numerator chia total denominator**, rate biased.
45. **Hiển thị cohort chỉ một user mà không suppression**, nguy cơ nhận diện.
46. **Dùng collector zero events như bằng chứng zero crashes**, data unavailable.
47. **Đặt alert không có owner/threshold/action**, ồn mà không giúp ra quyết định.
48. **Gộp stable/candidate release cohorts để giảm visible failure rate**, che regression.
49. **Bỏ P0 cross-tenant leak vì telemetry dashboard vẫn xanh**, quyết định sai.
50. **Tuyên bố đã chạy telemetry tests/rollout chỉ vì đã viết tài liệu này**, báo cáo không trung thực.

### 29.1. Không phải anti-pattern nào cũng cùng độ nghiêm trọng

Một metric name thiếu version có thể là maintainability issue; **token leak, raw user content gửi vendor, wrong consent handling hoặc P0 tenant leak** có thể cần immediate stop/incident. Severity dựa impact, exposure, khả năng liên kết dữ liệu và legal/policy obligations; không tính bằng số dòng checklist PASS.

### 29.2. Sửa lỗi ở đúng boundary

- Raw Note/URL leak → thay event source/schema, không chỉ redaction ở dashboard.
- Vendor auto-capture → disable/config hoặc thay SDK, network audit.
- Missing consent revoke → stop exporter, purge queue, audit server deletion.
- Duplicate deliveries → telemetry event TTL/dedup, không dùng business user ID.
- SLI denominator sai → sửa definition/aggregation, không làm tròn dashboard.
- Low-power issues → giảm samples/batches/priority, không tăng wakeups.
- MetricKit timing assumption → version-aware API và data freshness notice.
- P0 data loss/tenant incident → backend/device triage, pause rollout, không đợi optional analytics.

### 29.3. Tối giản không có nghĩa không điều tra được

Để điều tra crash, đủ **build ID, normalized stack fingerprint, OS major, symbol file link và occurrence count** có thể mang lại giá trị lớn. Khi cần chi tiết, dùng **narrow, time-bound, user-informed diagnostic workflow** với dữ liệu tổng hợp/synthetic ưu tiên trước; không đặt full session replay luôn bật “phòng khi cần”.

### 29.4. Tính minh bạch là một SLI vận hành

Nếu một tool không thể giải thích **ai nhận data, mục đích gì, có identifiers nào và TTL bao lâu**, thì chính telemetry pipeline chưa đủ điều kiện release. “SDK phổ biến” không thay được evidence của actual network payload và hợp đồng xử lý dữ liệu.

## 30. Checklist trước khi bật telemetry trong release thật

Checklist là **các yêu cầu cần evidence**, không chứng minh chúng đã thực thi trên FieldNotes. Những trường nào không áp dụng phải ghi NOT_APPLICABLE có lý do; trường nào bắt buộc nhưng chưa verified phải PENDING/BLOCKED. Không coi cả checklist chỉ là thao tác marketing.

### 30.1. Purpose và data contract

- [ ] Mỗi event/metric có purpose ID duy nhất và owner.
- [ ] Có câu hỏi vận hành và quyết định cụ thể dựa vào signal.
- [ ] Có document về necessary fields và bị cấm thu.
- [ ] Có data subjects/categories theo platform/legal review.
- [ ] Có danh sách recipients/processors và transfer locations.
- [ ] Có lawful processing/consent policy được xác nhận theo vùng áp dụng.
- [ ] Có release/sunset/review date cho purpose.
- [ ] Có schema version và migration policy.
- [ ] Có allowed event names và strongly typed enum values.
- [ ] Không dùng generic Map<String, Any> từ domain object mà không validate.
- [ ] Unknown fields bị block ở client và server.
- [ ] Không auto-send event chỉ vì SDK được initialize.
- [ ] Có owner cho exceptions và escalation route.
- [ ] Có quá trình review khi thêm field/mục đích mới.

### 30.2. Data minimization và identifier audit

- [ ] Không thu note body/title, ảnh, thumbnail hoặc EXIF.
- [ ] Không thu filename/path tùy người dùng đặt.
- [ ] Không gửi GPS/precise location vào reliability telemetry.
- [ ] Không log access/refresh tokens, cookies, API keys.
- [ ] Không gửi raw Authorization headers, HTTP bodies hoặc SQL args.
- [ ] Không dùng full URLs/query; dùng route enums/allowlisted templates.
- [ ] Không đưa userId/tenantId vào metric labels khi không cần.
- [ ] Không coi hash email/deviceId là anonymous tự động.
- [ ] Không tạo cross-app persistent device fingerprint.
- [ ] Mọi labels cardinality có upper bound và owner.
- [ ] Release/build/OS dimensions đủ chẩn đoán nhưng coarse.
- [ ] Timestamp/latency có độ chính xác tối thiểu cần thiết.
- [ ] Small cohort có suppression/merge rule.
- [ ] Crash breadcrumbs không chứa UI text/replay mặc định.
- [ ] Symbol file access hạn chế; không public raw diagnostic payload.
- [ ] Synthetic PII canaries không ra ngoài approved telemetry boundary.
- [ ] Có unit/network payload tests cho cả Android và iOS.

### 30.3. Android monitoring và app performance

- [ ] Android vitals crash/ANR provider metrics được đọc đúng định nghĩa.
- [ ] User-perceived crash rate không bị đổi tên thành app session crash fraction.
- [ ] Đã kiểm version/device cohort và data freshness của Play Console.
- [ ] Crash/ANR symptoms có normalized stack fingerprint/build reference.
- [ ] Local save metrics chỉ từ DB transaction outcome.
- [ ] Sync confirmed chỉ từ server ACK/verified outcome.
- [ ] WorkManager states và background constraints được hiểu đúng.
- [ ] Không hứa WorkManager sẽ gửi telemetry trong đúng 1 phút.
- [ ] App instrumentation không log raw HTTP/DB payload.
- [ ] App foreground path không chờ telemetry HTTP.
- [ ] Đo overhead/bytes/energy và không vượt approved budget.
- [ ] Telemetry queue độc lập với Room/business outbox.
- [ ] Force-stop/offline/low-power path không gây crash hoặc mất dữ liệu.

### 30.4. iOS monitoring và system diagnostics

- [ ] MetricKit API selection phù hợp deployment target/Xcode SDK.
- [ ] Legacy MXMetricManager vs new MetricManager availability documented.
- [ ] Metric/diagnostic reports có delivery delay expectation thực tế.
- [ ] Không coi thiếu MetricKit payload là zero crash.
- [ ] iOS app version/build identity được gắn đúng release ledger.
- [ ] os.Logger không expose user strings/tokens trong interpolation.
- [ ] Crash/hang/launch/performance metrics có OS-supported source.
- [ ] Không log photo/attachment path từ picker/camera import.
- [ ] Background URLSession/BGTask constraints được tôn trọng.
- [ ] Telemetry exporter không tự bật audio/location permissions.
- [ ] PrivacyInfo.xcprivacy và SDK privacy manifests được kiểm khi applicable.
- [ ] App Privacy details mô tả đúng collected data/third parties.
- [ ] ATT rules được xét nếu có tracking; không dùng ATT như generic analytics consent.
- [ ] App Store Connect/MetricKit/source definitions được ghi rõ dashboard.
- [ ] Consent/opt-out works on actual iOS build (not simulator assumption only).

### 30.5. Consent, SDK governance và user lifecycle

- [ ] Optional analytics purpose có choices đúng approved legal/policy flow.
- [ ] SDK auto-collection disabled cho chưa được phép nếu required.
- [ ] Revocation ngăn instrumentation mới.
- [ ] Revocation purge queued optional events.
- [ ] In-flight exports và backend/vendor deletion được xử lý theo policy.
- [ ] User/account switch clear old context and short-lived identifiers.
- [ ] Không có USER-A event trong telemetry payload USER-B.
- [ ] Consent receipt được lưu tối thiểu và restricted.
- [ ] Privacy choices accessible theo platform/policy.
- [ ] SDK inventory/version có thông tin recipient/retention.
- [ ] Vendor SDK default collection được test qua network capture.
- [ ] SDK upgrade kích hoạt privacy/security review.
- [ ] External processors/delete API có hợp đồng và test.
- [ ] Có kill-switch SDK module/emergency privacy incident path.
- [ ] Play Data safety bao gồm SDK user data transmitted off-device.
- [ ] App Privacy labels và privacy manifest phù hợp actual build/data flows.

### 30.6. Offline queue, sampling và data quality

- [ ] Queue có max items/bytes và TTL approved.
- [ ] Overflow drop optional telemetry chứ không đụng outbox nghiệp vụ.
- [ ] Encryption/platform storage protections phù hợp threat model.
- [ ] Optional queue không backup vượt retention.
- [ ] Export batches nhỏ, network/roaming/battery policy phù hợp.
- [ ] Retry có exponential backoff/jitter và bounded attempts.
- [ ] Collector 429/503 không tạo feedback loop.
- [ ] Consent revoke xảy ra trong offline mode vẫn purge đúng.
- [ ] Event/operation dedup definitions được documented.
- [ ] Không dùng business IDs cho metric dedup.
- [ ] Source/received time được lưu rõ, xử lý clock skew.
- [ ] Sampling units/rates/versions được ghi.
- [ ] Sampled numerator/denominator compatible.
- [ ] Unknown/missing data được báo DATA_INCOMPLETE.
- [ ] No events không tự được hiểu zero failures.
- [ ] Percentiles/histograms được merge thống kê phù hợp.
- [ ] Small samples có confidence/hold rule.
- [ ] SDK overhead được đo so với baseline không telemetry.

### 30.7. Collector, storage, access và deletion

- [ ] Export TLS/certificate validation/endpoint allowlist.
- [ ] Collector auth/rate-limit/size limit phù hợp.
- [ ] Server strict schema+purpose validator bật.
- [ ] Unknown field/personal data bị reject mà không lưu raw payload.
- [ ] Proxy/access logs được redact token/IP theo approved policy.
- [ ] Data warehouse tables scoped purpose and access role.
- [ ] Không có unsafe join của telemetry với account/customer tables.
- [ ] Raw diagnostic retention ngắn và có documented owner.
- [ ] Aggregate history retention được review/suppress small cohorts.
- [ ] Backup/dead-letter/vendor stores tuân deletion/TTL.
- [ ] Có privacy erasure test dùng synthetic canary.
- [ ] Read/download access vào crash detail/symbols được audit.
- [ ] Incidents có correction/retention history và owner.
- [ ] Pipeline có health metric về rejected/dropped/late events.
- [ ] Collector outage không làm local business operation fail.

### 30.8. Dashboards và release action

- [ ] Mỗi chart hiển thị source, denominator, window, cohort, sampling.
- [ ] Android vitals/MetricKit/custom collector metrics không trộn semantics.
- [ ] Local save success dùng durable commit đúng định nghĩa.
- [ ] Outbox sync confirmed dùng server ACK đúng định nghĩa.
- [ ] Deferred offline tách terminal failure.
- [ ] Retry attempts tách unique operation count.
- [ ] Candidate vs stable cohorts so cùng metric/eligible definitions.
- [ ] Alert có threshold, minimum sample, owner, severity, action.
- [ ] Data freshness/coverage gate phải PASS trước GO.
- [ ] P0 tenant data/security incident luôn có independent gate.
- [ ] Release cohort/OS device mix có bias review.
- [ ] Rollout stop/hold/advance action có authorized actor.
- [ ] Play/App Store provider state được xác minh riêng dashboard.
- [ ] Telemetry missing không làm hệ thống tự ghi green.
- [ ] Postmortem đánh giá trường có ích và remove fields dư thừa.

### 30.9. Template telemetry decision record

~~~yaml
purposeId: "FN-OBS-SYNC-HEALTH"
purposeVersion: 1
question: "Outbox sync có đang mất ACK sau rollout?"
decision: "Hold rollout and investigate if approved SLI breached"
owner: "MOBILE_ON_CALL_TEAM"
platformScope: ["android", "ios"]
allowedSignals:
  - "aggregate_sync_eligible"
  - "aggregate_sync_confirmed"
  - "aggregate_terminal_failed"
  - "deferred_offline_bucket"
allowedDimensions:
  - "platform"
  - "release_build"
  - "os_major"
forbiddenExamples:
  - "note_id"
  - "note_content"
  - "tenant_id"
  - "bearer_token"
  - "raw_url"
  - "gps"
consentAndDisclosure: "REQUIRES_APPROVED_POLICY_AND_USER_CHOICE"
collector: "RESTRICTED_TELEMETRY_INGEST"
retention:
  localBufferMaxEvents: 200
  localBufferMaxBytes: 65536
  localBufferTtlHours: 24
  serverPolicy: "APPROVED_MINIMAL_RETENTION"
security:
  schemaAllowlist: true
  accessRole: "RELIABILITY_READER"
  suppressSmallCohorts: true
releaseBinding:
  actualBuildId: "OBSERVED_PLATFORM_BUILD"
  testEvidence: "RESTRICTED_REPORTS"
  privacyReview: "PENDING"
currentStatus: "NOT_VERIFIED"
~~~

Mẫu **không chứa secrets hoặc user content**, và những giá trị in hoa là placeholders. Số 200 events/64 KiB/24 giờ là fixture, không là default vendor hoặc pháp luật. **currentStatus chưa verified** vì đây là tài liệu, không phải cấu hình FieldNotes đã được deploy/test.

### 30.10. Template GO / NO-GO / HOLD

~~~text
RELEASE_BUILD           : [verified build and platform]
SOURCE_OBSERVATION      : [Play vitals, MetricKit, approved aggregate]
PURPOSE_ID              : [specific purpose]
SLI_DEFINITION          : [numerator and denominator]
OBSERVATION_WINDOW      : [UTC time window]
SAMPLING_POLICY         : [unit, rate, version]
ELIGIBLE_COUNT          : [observed, verified]
FAILURE_COUNT           : [observed, verified]
DATA_FRESHNESS          : [PASS / UNKNOWN]
PRIVACY_GATE            : [PASS / FAIL / BLOCKED]
SECURITY_P0_GATE        : [PASS / FAIL]
APPROVAL                : [owner and release policy]
DECISION                : STOP / HOLD / ELIGIBLE_ADVANCE
EVIDENCE_REF            : [immutable restricted source]
~~~

Đừng ghi **ELIGIBLE_ADVANCE = PUBLISHED**. Còn provider review/rollout approval và các constraints riêng; khi không có trustable telemetry sample hoặc đang incident P0, không tự động phát hành.

## 31. Nguồn chính thức và cách giữ telemetry đúng khi nền tảng thay đổi

Những liên kết sau là nguồn kiểm **Android vitals metrics/denominator, Apple MetricKit APIs, logging privacy, data collection disclosures và SDK instrumentation**. Đối với luật bảo vệ dữ liệu, chỉ kết luận sau khi privacy/legal team xác định **khu vực, user base, purpose, processors và phiên bản luật/chính sách** đang áp dụng; bài không đưa ra tư vấn pháp lý cá nhân hóa.

### 31.1. Android: chất lượng app và background telemetry

- [Android Developers — Android vitals crashes](https://developer.android.com/google/play/vitals/crash)
- [Android Developers — Android vitals ANRs](https://developer.android.com/games/optimize/vitals/anr)
- [Google Play Console — Monitor technical quality with Android vitals](https://support.google.com/googleplay/android-developer/answer/9844486)
- [Google Play Console — View crashes and ANRs](https://support.google.com/googleplay/android-developer/answer/9859174)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Test WorkManager](https://developer.android.com/develop/background-work/background-tasks/testing/persistent)
- [Android Developers — App startup time](https://developer.android.com/topic/performance/vitals/launch-time)
- [Android Developers — JankStats](https://developer.android.com/topic/performance/jankstats)

**Điểm quan trọng:** Android vitals có nhiều rates theo **daily active users** và user-perceived definitions; không gán tên đó cho custom events/HTTP attempts. Google Play có thể thay thresholds, guidance và surfaces; kiểm số liệu/chính sách hiện hành thay vì lấy một threshold cũ làm default SLO cho FieldNotes.

### 31.2. Apple: MetricKit, diagnostics và os.Logger

- [Apple Developer — MetricKit overview](https://developer.apple.com/documentation/metrickit)
- [Apple Developer — MetricKit updates](https://developer.apple.com/documentation/updates/metrickit)
- [Apple Developer — MXMetricManager (legacy)](https://developer.apple.com/documentation/metrickit/mxmetricmanager)
- [Apple Developer — OSLogPrivacy](https://developer.apple.com/documentation/os/oslogprivacy)
- [Apple Developer — Generating log messages](https://developer.apple.com/documentation/os/generating-log-messages-from-your-code)
- [Apple Developer — Logging](https://developer.apple.com/documentation/os/logging)
- [Apple Developer — App Store Connect Help](https://developer.apple.com/help/app-store-connect/)
- [Apple Developer — Improving app performance](https://developer.apple.com/documentation/xcode/improving-your-app-s-performance)

**Đã kiểm theo Apple documentation cập nhật năm 2026:** dòng **MXMetricManager** cũ được đánh deprecated và tài liệu MetricKit nói **MetricManager** mới cung cấp báo cáo qua async sequences trên **iOS 27+**. Code target iOS cũ cần availability handling/version-aware integration. MetricKit aggregated metrics có delivery cadence/delay; không dùng như SLA nhận crash trong vài giây.

### 31.3. Apple: App Privacy, privacy manifests và tracking

- [Apple Developer — App Privacy details](https://developer.apple.com/app-store/app-privacy-details/)
- [Apple Developer — Privacy manifest files](https://developer.apple.com/documentation/bundleresources/privacy-manifest-files)
- [Apple Developer — Adding a privacy manifest](https://developer.apple.com/documentation/bundleresources/adding-a-privacy-manifest-to-your-app-or-third-party-sdk)
- [Apple Developer — Describing data use in privacy manifests](https://developer.apple.com/documentation/bundleresources/describing-data-use-in-privacy-manifests)
- [Apple Developer — Required reason APIs](https://developer.apple.com/documentation/bundleresources/describing-use-of-required-reason-api)
- [Apple Developer — User privacy and data use](https://developer.apple.com/app-store/user-privacy-and-data-use/)

**Điểm quan trọng:** App Privacy details, PrivacyInfo.xcprivacy và ATT/tracking rules khác nhau. Dữ liệu truyền off-device tới app/backend/vendor có thể là collected theo Apple definitions; một manifest hợp lệ không tự là consent, và SDK auto-collection phải được phản ánh đúng. Không dùng required-reason API để fingerprint user/device.

### 31.4. Google Play Data safety và SDK disclosures

- [Google Play Console — Provide information for Data safety](https://support.google.com/googleplay/android-developer/answer/10787469)
- [Google Play Developer Policy Center — User data](https://support.google.com/googleplay/android-developer/answer/10144311)
- [Android Developers — Privacy and security](https://developer.android.com/privacy-and-security)
- [Google Play Console — SDK Index](https://play.google.com/sdks)

**Điểm quan trọng:** Data safety gồm **user data truyền khỏi thiết bị bởi SDKs**, không chỉ app code. Pseudonymous data có thể liên kết lại vẫn phải xét disclosure. On-device-only và ephemeral processing có quy định riêng. Khi bổ sung/upgrade SDK, kiểm actual network payload/processor contract và cập nhật data safety/notice.

### 31.5. OpenTelemetry và observability contracts

- [OpenTelemetry — Documentation](https://opentelemetry.io/docs/)
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/)
- [OpenTelemetry — Collector](https://opentelemetry.io/docs/collector/)
- [OpenTelemetry Swift — Instrumentation](https://opentelemetry.io/docs/languages/swift/instrumentation/)
- [OpenTelemetry — Specification](https://opentelemetry.io/docs/specs/otel/)

OpenTelemetry cung cấp cấu trúc **metrics, logs, traces**, không tự làm dữ liệu an toàn. Các span attributes, baggage, HTTP instrumentation và resource IDs cần **allowlist/redaction/purpose policy**. OpenTelemetry Swift SDK có exporter behavior theo cấu hình; không giả mọi instrumenter mặc định đã gửi hay không gửi dữ liệu nếu chưa kiểm runtime.

### 31.6. Checklist cập nhật sau thay đổi hệ thống

1. Đổi **AGP/Android SDK/Play Console vitals** → kiểm denominator/source/cohort and thresholds.
2. Đổi **Xcode/Swift/iOS SDK** → rà MetricKit API generation, availability và diagnostic payload shape.
3. Đổi **Android WorkManager/iOS Background tasks** → kiểm queue/TTL/backoff và overhead.
4. Đổi **network APIs** → rà URL templating, status enums, interception raw body.
5. Đổi **crash/analytics SDK vendor** → kiểm auto-collection, IP, ID, retention, data processors, endpoint.
6. Đổi **event schema** → bump version và consent/purpose review nếu có new fields.
7. Đổi **privacy policy/choice** → cập nhật client purpose gating và deletion tests.
8. Đổi **third-party SDK** → kiểm Apple privacy manifest/Google Data safety mapping và network egress.
9. Đổi **collector/warehouse** → kiểm RBAC, retention, backups, dedup TTL và leakage tests.
10. Đổi **release strategy** → kiểm SLI minimum sample/sampling bias, data freshness và incident runbook.
11. Dừng **diagnostic investigation mode** khi scope kết thúc, xóa optional data theo TTL.
12. Trước mỗi release, kiểm rằng **mọi purpose còn cần thiết** và không thu dữ liệu chưa có permission/policy.

## 32. Kết luận: ít trường dữ liệu hơn, quyết định đáng tin hơn

Một hệ thống giám sát sau phát hành tốt **không phải hệ thống biết nhiều nhất về từng người dùng**, mà là hệ thống có thể trả lời những câu hỏi **có mục đích vận hành** với **dữ liệu tối thiểu, đúng mẫu số, đúng nguồn và mức tin rõ ràng**.

### 32.1. Năm nguyên tắc cốt lõi

1. **Thu đúng mục đích:** event/metric phải gắn câu hỏi, owner, action và thời hạn; không có mục đích rõ thì không thu.
2. **Giảm dữ liệu ở nguồn:** gửi reason enums, histograms và release cohorts; không gửi note/ảnh/GPS/token/identity theo mặc định.
3. **Phân biệt nguồn và mẫu số:** Android vitals, MetricKit, crash SDK, backend counters và custom events khác definitions/bias/delay.
4. **Tôn trọng lựa chọn và toàn bộ vòng đời:** consent/opt-out, SDK default, offline queue, recipients, retention, erasure và quyền truy cập cần được kiểm thực.
5. **Dùng telemetry để hành động nhưng không thần thánh hóa nó:** STOP/HOLD/ADVANCE dựa dữ liệu đủ sample/freshness, kết hợp security/privacy P0 và provider release approvals.

### 32.2. Quy trình ra quyết định tối thiểu

~~~text
1. State one concrete reliability question and responsible owner.
2. Choose the least-data source (provider aggregate/backend/client counter).
3. Define event schema, numerator, denominator, sampling and cohort.
4. Reject user content, secrets, identifiers and high-cardinality labels.
5. Confirm privacy choices/disclosures, vendor boundaries and TTL.
6. Test actual Android+iOS network payloads and offline/revoke behavior.
7. Deploy a bounded collector with schema validation and data health.
8. Review release dashboards with freshness and sample limitations.
9. Act via approved STOP/HOLD/ADVANCE policy, never by raw green counts.
10. Sunset unnecessary fields and preserve only allowed audit evidence.
~~~

### 32.3. Áp dụng cho FieldNotes

FieldNotes cần biết liệu **phiếu có lưu cục bộ bền vững**, **outbox có được backend xác nhận**, **crash/ANR có tăng** và **release mới có gây lỗi import, quyền truy cập hay mất dữ liệu không**. Những câu hỏi đó có thể trả lời bằng **aggregate counters, categorized failures, release/build/OS cohorts và provider diagnostics**. Không cần biết nội dung phiếu, vị trí công trường hay người kỹ thuật viên đã bấm đâu từng giây.

**Mục tiêu của “Thu thập telemetry với mục đích rõ và dữ liệu tối thiểu” là đưa dữ liệu giám sát trở thành bằng chứng phục vụ chất lượng sản phẩm mà không biến observability thành hệ thống theo dõi cá nhân.** Kết quả của bài này là **tài liệu hướng dẫn STEP 4**; không có telemetry thật, privacy review thật, Android/iOS build, test, app rollout hay incident action nào được thực hiện. Chỉ tuyên bố PASS/GO cho release khi **actual evidence và người có thẩm quyền** xác nhận đầy đủ các gates liên quan.






