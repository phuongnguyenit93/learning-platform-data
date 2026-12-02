# Đo lỗi xác minh: theo dõi sức khỏe password verification trong vận hành

## 1. Mục tiêu của việc đo lỗi xác minh

**Password verification** là bước kiểm tra password người dùng gửi có khớp với password verifier đã lưu hay không. Ứng dụng thường dùng Argon2id, bcrypt, scrypt hoặc PBKDF2 để thực hiện phép kiểm tra tốn chi phí; verifier chứa thông tin thuật toán, tham số, salt và kết quả dẫn xuất cần thiết cho lần xác minh sau.

Trong vận hành, một lần xác minh không thành công có thể mang nhiều ý nghĩa:

- Người dùng nhập sai password.
- Request bị chặn trước khi KDF chạy.
- Verifier trong database bị hỏng hoặc dùng format không được hỗ trợ.
- Thư viện KDF, native backend, secret manager hoặc database gặp lỗi.
- Hệ thống quá tải CPU/RAM, queue hoặc connection pool.
- Account bị khóa, vô hiệu hóa hoặc yêu cầu step-up.

Nếu gom tất cả thành một bộ đếm “login failed”, đội vận hành khó biết hệ thống đang bị password guessing, người dùng nhập sai, dữ liệu credential hỏng hay dependency đang outage. **Đo lỗi xác minh** giúp phân biệt các tình huống này, theo dõi hiệu năng KDF và phát hiện sớm lỗi có thể ảnh hưởng đến khả năng đăng nhập.

Trong module **SECURITY_CRYPTOGRAPHY_PASSWORD_HASHING**, mục tiêu là bảo vệ password verifier trước dò đoán ngoại tuyến và xác minh an toàn trong luồng đăng nhập. Telemetry cần chứng minh KDF đang hoạt động đúng, chi phí được kiểm soát, verifier được nâng cấp có kế hoạch và lỗi hạ tầng không bị nhầm thành password sai.

> **Nguyên tắc:** Đo riêng **kết quả xác minh**, **lỗi xử lý** và **request bị từ chối trước khi xác minh**. Không dùng log hoặc metric để lưu password, full verifier, salt, pepper hay token.

## 2. Phân biệt các kết quả của password verification

Một API login có thể kết thúc trước hoặc sau KDF. Cần định nghĩa outcome rõ ràng:

| Outcome nội bộ | Ý nghĩa | KDF đã chạy? | Cách diễn giải |
| --- | --- | --- | --- |
| `verified` | Password khớp verifier | Có | Xác minh thành công; còn phải kiểm tra account/MFA |
| `mismatch` | Verifier hợp lệ nhưng password không khớp | Có | Người dùng có thể nhập sai hoặc attacker đang đoán |
| `rate_limited` | Request bị chặn bởi quota | Không | Chưa có kết luận password đúng hay sai |
| `input_rejected` | Input sai cấu trúc/encoding/kích thước | Thường không | Request không đủ điều kiện để xác minh |
| `account_not_allowed` | Account state/policy không cho xác thực | Tùy thiết kế | Không đồng nghĩa password sai |
| `verifier_malformed` | Chuỗi verifier không parse được | Không thể xác minh an toàn | Lỗi integrity hoặc migration |
| `verifier_unsupported` | Scheme/version/parameters không được reader hỗ trợ | Không được fallback | Cần recovery hoặc migration có kiểm soát |
| `kdf_unavailable` | KDF backend/library không sẵn sàng | Không hoàn tất | Lỗi vận hành |
| `kdf_resource_error` | Không cấp được tài nguyên cần thiết hoặc bị giới hạn | Không hoàn tất | Có thể là quá tải hoặc cấu hình |
| `dependency_error` | DB, KMS, pepper store hoặc session dependency lỗi | Có thể chưa tới KDF | Lỗi hệ thống |
| `timeout` / `cancelled` | Request bị timeout/hủy | Có thể đang chạy | Phải xử lý tài nguyên và trạng thái cẩn thận |
| `step_up_required` | Password có thể đúng nhưng cần MFA/re-auth | Có | Chưa phải login hoàn tất |

**Không tính `rate_limited` là `mismatch`.** Nếu limiter chặn request trước KDF, password chưa được xác minh.

### Hai góc nhìn khác nhau

- **Verification result:** KDF có hoàn tất và password có khớp hay không?
- **Authentication result:** Sau khi xác minh, account state, MFA, risk policy và session issuance có cho phép đăng nhập hay không?

Ví dụ password có thể verify đúng nhưng account đang suspended. Đây là authentication rejection, không phải password verification failure.

## 3. Luồng xử lý và điểm phát telemetry

~~~mermaid
flowchart TD
    A["Login request"] --> B["Gateway: input and rate limit"]
    B --> C{"Request allowed?"}
    C -->|"No"| R["rate_limited / input_rejected"]
    C -->|"Yes"| D["Resolve account and credential record"]
    D --> E{"Credential record available?"}
    E -->|"No / DB error"| S["dependency_error"]
    E -->|"Yes"| F["Parse verifier and validate scheme/cost"]
    F --> G{"Verifier supported?"}
    G -->|"No"| T["verifier_malformed / unsupported"]
    G -->|"Yes"| H["Run Argon2id / bcrypt / scrypt / PBKDF2"]
    H --> I{"KDF completed?"}
    I -->|"No"| U["kdf_unavailable / resource_error / timeout"]
    I -->|"Yes"| J{"Password matches?"}
    J -->|"No"| V["mismatch"]
    J -->|"Yes"| K["Account state + MFA + risk policy"]
    K --> L{"Authentication allowed?"}
    L -->|"No"| W["account_not_allowed / step_up_required"]
    L -->|"Yes"| M["Issue session"]
    M --> N["verified + authenticated"]
    R --> O["Counters / logs / traces"]
    S --> O
    T --> O
    U --> O
    V --> O
    W --> O
    N --> O
~~~

Điểm đo nên nằm tại boundary của từng bước. Nếu chỉ đo ở controller cuối cùng, một lỗi DB hoặc KDF có thể bị ghi chung thành login failure.

## 4. Thiết kế taxonomy lỗi ổn định

Nên định nghĩa một tập error class hữu hạn, có version và owner:

| Nhóm | Error class ví dụ | Có thể retry tự động? |
| --- | --- | --- |
| Kết quả xác minh | `mismatch` | Không retry KDF cùng input |
| Input | `malformed_input`, `too_large`, `unsupported_encoding` | Không; client cần sửa request |
| Limiter | `rate_limited` | Có thể sau thời gian chờ |
| Verifier | `malformed_verifier`, `unsupported_scheme`, `cost_rejected` | Không tự downgrade; cần xử lý dữ liệu |
| KDF runtime | `backend_unavailable`, `resource_exhausted`, `operation_failed` | Tùy lỗi và quota; có backoff |
| Dependency | `credential_store_timeout`, `kms_unavailable`, `session_store_error` | Có thể retry có giới hạn |
| Account policy | `locked`, `disabled`, `suspended`, `step_up_required` | Theo state/policy, không retry vô hạn |
| Request lifecycle | `timeout`, `cancelled` | Chỉ retry nếu operation an toàn và idempotent |

Không dùng message exception tự do làm metric label. Map lỗi thư viện vào error class ổn định, giữ exception detail đã redact ở log có quyền truy cập hạn chế.

### Không để lỗi nội bộ trở thành API contract công khai

Client thường chỉ cần biết xác thực không thành công, cần step-up, bị giới hạn hoặc dịch vụ tạm thời không khả dụng. Không trả về verifier malformed, tên bảng, scheme nội bộ hay stack trace. Nội bộ vẫn phải phân loại chính xác để đội vận hành điều tra.

## 5. Metric nền tảng cho password verification

Một bộ metric tối thiểu có thể gồm:

| Metric khái niệm | Kiểu | Nhãn hữu hạn gợi ý | Mục đích |
| --- | --- | --- | --- |
| `password_verify_started_total` | Counter | `scheme_family`, `service` | Số phép verify đã bắt đầu |
| `password_verify_completed_total` | Counter | `scheme_family`, `outcome` | Số phép verify đã hoàn tất |
| `password_verify_errors_total` | Counter | `error_class`, `scheme_family` | Lỗi KDF/format/dependency |
| `password_verify_duration_seconds` | Histogram | `scheme_family`, `cost_bucket`, `outcome` | Phân bố latency |
| `password_kdf_in_flight` | Gauge | `operation`, `service` | Số phép KDF đang chạy |
| `password_kdf_queue_wait_seconds` | Histogram | `operation`, `pool` | Thời gian chờ slot KDF |
| `password_kdf_queue_depth` | Gauge | `pool` | Backlog đang chờ |
| `password_verifier_parse_errors_total` | Counter | `error_class`, `scheme_family` | Lỗi đọc verifier |
| `password_rehash_needed_total` | Gauge/derived | `scheme_family`, `cost_bucket` | Số record cần nâng ở dạng aggregate |
| `password_rehash_attempts_total` | Counter | `source_scheme`, `target_scheme`, `result` | Tiến độ nâng verifier |
| `password_rehash_duration_seconds` | Histogram | `target_scheme` | Chi phí nâng cấp |
| `auth_login_attempts_total` | Counter | `outcome`, `auth_method` | Kết quả authentication tổng thể |
| `auth_rate_limited_total` | Counter | `limiter_scope` | Request bị chặn trước KDF |
| `auth_dependency_errors_total` | Counter | `dependency`, `error_class` | Sức khỏe DB/KMS/session |

Tên metric ở đây là tên khái niệm; hệ thống có thể dùng convention khác. Điều quan trọng là định nghĩa đơn vị, thời điểm tăng counter và ý nghĩa của nhãn nhất quán.

## 6. Định nghĩa mẫu số: đo đúng tỷ lệ lỗi

Một tỷ lệ phần trăm chỉ có ý nghĩa nếu tử số và mẫu số cùng phạm vi.

### Tỷ lệ mismatch trên các phép verify hoàn tất

\[
\text{Mismatch Rate} =
\frac{\text{Completed verifies with outcome=mismatch}}
{\text{All completed verifies}}
\]

Mẫu số gồm `verified` và `mismatch`; không gồm request bị rate limit hoặc KDF không hoàn tất.

### Tỷ lệ lỗi xử lý KDF

\[
\text{KDF Error Rate} =
\frac{\text{Started verifies ending in KDF/runtime error}}
{\text{Started verifies}}
\]

Định nghĩa cụ thể cần thống nhất: có tính timeout/cancel không, có tính malformed verifier không, có tính DB lookup lỗi trước KDF không. Tốt nhất theo dõi riêng các error class và có một SLI tổng hợp được tài liệu hóa.

### Tỷ lệ authentication rejection

\[
\text{Auth Rejection Rate} =
\frac{\text{Login requests not authenticated}}
{\text{Login requests processed}}
\]

Chỉ số này rộng hơn mismatch: nó có thể tăng do MFA, disabled account, policy, rate limit hoặc dependency.

**Không dùng một tỷ lệ “login failure” duy nhất để kết luận password verifier đang lỗi.**

## 7. Counter và event phải có semantics rõ ràng

Tránh tăng counter hai lần khi một request đi qua nhiều middleware. Xác định:

- Counter attempt tăng khi request vào verifier hay khi KDF bắt đầu?
- Counter completed tăng khi KDF hoàn tất hay khi toàn bộ authentication xong?
- Retry nội bộ có tính là một attempt hay nhiều KDF operations?
- Request timeout sau khi KDF đã chạy được ghi nhận thế nào?
- Client disconnect có hủy KDF thật không?
- Duplicate event từ retry/outbox được deduplicate bằng event ID ở đâu?

Một cách rõ ràng là tách:

- `password_verify_started_total`
- `password_verify_completed_total`
- `password_verify_errors_total`

Sau đó đối chiếu started với completed/error theo cửa sổ và theo dõi operation đang in-flight. Nếu chỉ có một counter tăng ở cuối, các request treo hoặc process crash có thể biến mất khỏi phép đo.

## 8. Theo dõi latency theo scheme và cost bucket

KDF được thiết kế tốn tài nguyên để làm chậm việc dò password. Vì vậy latency cần được đo theo scheme family (Argon2id, bcrypt, scrypt, PBKDF2), cost bucket hoặc policy version, operation (hash, verify, rehash), outcome và deployment version/region/service khi hữu ích và cardinality thấp.

Theo dõi p50, p95 và p99 thay vì chỉ average. Một số ít request chậm có thể ảnh hưởng trải nghiệm hoặc tạo backlog dù trung bình vẫn tốt.

### Tách queue wait khỏi KDF execution

Total latency có thể được phân rã:

\[
\text{Total Verify Time} =
\text{Queue Wait} + \text{KDF Execution} + \text{Other Processing}
\]

Nếu queue wait tăng nhưng KDF execution ổn định, vấn đề có thể là concurrency/capacity. Nếu KDF execution tăng đồng loạt, xem CPU throttling, memory pressure, cost policy hoặc native backend.

Không đặt mục tiêu latency duy nhất cho mọi scheme/cost. Argon2id memory cost và scrypt memory parameters làm thay đổi tài nguyên; bcrypt/PBKDF2 có profile khác. Benchmark trên phần cứng và concurrency production-like.

## 9. Theo dõi tài nguyên KDF và nguy cơ quá tải

Password KDF tiêu thụ CPU và/hoặc memory. Endpoint verify có thể bị lạm dụng để gây DoS nếu không có quota, giới hạn đồng thời và kiểm soát tham số.

Theo dõi CPU utilization/throttling/run queue, RSS/working set/memory pressure/OOM, KDF concurrency/queue depth, queue wait p95/p99, request rate theo outcome/limiter scope, KDF timeout/cancel/resource errors, DB connection pool/query latency, worker saturation và thread pool starvation.

### Không cho verifier tự quyết định chi phí vô hạn

Khi parse encoded verifier, validate scheme và cost theo **reader allowlist** trước khi chạy KDF. Một record bị sửa với memory/time cost cực lớn có thể làm worker cạn tài nguyên.

Metric nên phân biệt `cost_rejected` với `mismatch`. Không cố chạy verifier vượt giới hạn rồi mới ghi lỗi.

## 10. Baseline trước khi đặt ngưỡng cảnh báo

Login mismatch thay đổi theo giờ, mùa vụ, rollout, UX và nguồn traffic. Trước khi đặt alert, đo mismatch rate theo ngày/giờ và tenant ở mức aggregate; tỷ lệ success/failure theo auth method; password reset/change; KDF latency theo scheme/cost; KDF/dependency errors; queue depth/concurrency/CPU/RAM/OOM; verifier malformed/unsupported và rehash-needed.

Baseline cần đánh dấu incident, deployment và migration window. Nếu một cuộc tấn công kéo dài được đưa vào baseline, hệ thống có thể học rằng lưu lượng bất thường là bình thường.

| Cách đặt ngưỡng | Ưu điểm | Giới hạn |
| --- | --- | --- |
| Ngưỡng tĩnh | Dễ giải thích và kiểm thử | Không tự thích ứng với traffic |
| So với baseline | Phát hiện độ lệch theo chu kỳ | Baseline có thể bị đầu độc hoặc drift |
| SLO/error budget | Gắn với trải nghiệm và độ tin cậy | Không thay thế security detection |
| Kết hợp nhiều tín hiệu | Giảm cảnh báo đơn lẻ | Cần owner, review và tuning |

## 11. SLI/SLO cho password verification

SLI nên đo một hành vi người dùng hoặc capability vận hành rõ ràng:

| SLI | Định nghĩa gợi ý |
| --- | --- |
| **Verification availability** | Tỷ lệ request đủ điều kiện mà verifier service hoàn tất xử lý, không tính mismatch là unavailable |
| **KDF runtime reliability** | Tỷ lệ KDF operation kết thúc bằng verified/mismatch thay vì runtime error |
| **Verification latency** | p95/p99 thời gian verify theo scheme/cost bucket |
| **Credential read availability** | Tỷ lệ credential lookup thành công |
| **Rehash reliability** | Tỷ lệ rehash cần thiết hoàn tất hoặc được retry an toàn |
| **Session issuance availability** | Tỷ lệ xác minh thành công có thể tiếp tục cấp session khi account policy cho phép |

### Ví dụ SLO minh họa

- 99.9% các phép verify đủ điều kiện hoàn tất trong cửa sổ tháng.
- 99% phép verify trong một scheme/cost bucket nằm dưới latency objective đã benchmark.
- Không có lỗi integrity verifier không được phân loại hoặc không được theo dõi.

Đây chỉ là ví dụ về cách viết mục tiêu, **không phải cam kết hay chuẩn phù hợp cho mọi hệ thống**. Chọn SLO dựa trên workload, kiến trúc, mức quan trọng của đăng nhập và năng lực vận hành.

**Đừng tính password mismatch vào availability error** nếu KDF đã hoàn tất. Người dùng nhập sai password là kết quả nghiệp vụ bình thường. Ngược lại, đừng bỏ qua `verifier_malformed` khỏi dashboard: đây có thể là lỗi integrity cần điều tra.

## 12. Dashboard vận hành nên có gì?

| Panel | Câu hỏi cần trả lời |
| --- | --- |
| **Verification volume** | Có bao nhiêu verify started/completed/error? |
| **Outcome distribution** | Verified, mismatch, rate limited, policy reject phân bố thế nào? |
| **KDF errors** | Backend, resource, malformed verifier và unsupported scheme có tăng không? |
| **Latency** | p50/p95/p99 theo scheme/cost bucket? |
| **Capacity** | CPU, RAM, concurrency, queue wait/depth, OOM? |
| **Dependency health** | DB, KMS/pepper, session store có lỗi không? |
| **Verifier inventory** | Scheme/cost legacy và rehash-needed còn bao nhiêu? |
| **Migration progress** | Rehash thành công, lỗi, conflict và retry? |
| **Security signals** | Mismatch burst, spraying, distributed source và success-after-failure? |
| **Telemetry health** | Event lag/drop, metric scrape failure, exporter error? |

Không đưa email, account ID, password, verifier, token hoặc IP thô làm metric label. Nếu cần điều tra account cụ thể, dùng event store có kiểm soát quyền và pseudonymous reference.

## 13. Alert: mismatch tăng đột biến

Mismatch rate tăng có thể do người dùng gặp UX/keyboard/layout issue, password change/reset rollout không nhất quán, client gửi sai encoding/normalization, password spraying/credential stuffing hoặc một phiên bản ứng dụng dùng sai verifier adapter.

Alert nên kết hợp mismatch rate tăng so với baseline, số lượng verify đủ lớn, phân bố theo source cluster/tenant/region ở mức aggregate, login success rate, KDF latency/error và rollout password policy/normalization gần đây.

**Mismatch tăng không đồng nghĩa KDF hỏng.** Nếu KDF hoàn tất và trả mismatch, hãy điều tra credential traffic, client behavior và migration trước khi kết luận backend lỗi.

## 14. Alert: KDF runtime errors tăng

Đây là tín hiệu sức khỏe service trực tiếp hơn mismatch. Theo dõi backend/library unavailable, native module load failure, resource exhausted/OOM, operation timeout/cancel, unsupported parameters/internal KDF error và pepper/KMS dependency unavailable.

Alert khi tỷ lệ hoặc số lượng vượt baseline/error budget, đồng thời xét phạm vi scheme/cost bucket, host/cluster, deployment, CPU/RAM pressure, queue growth và dependency.

Nếu KDF errors tăng, **không fallback sang SHA-256 hoặc thuật toán nhanh** để giữ login. Fail closed đối với xác minh không đáng tin cậy, bảo vệ capacity và xử lý dependency.

## 15. Alert: verifier malformed hoặc unsupported

Các trường hợp thường gặp:

- Encoded string thiếu field hoặc delimiter.
- Prefix/scheme không được nhận diện.
- Salt/derived key decode thất bại.
- Cost âm, quá thấp hoặc vượt allowlist.
- Version không hỗ trợ.
- DB column bị truncate.
- Migration/serialization làm hỏng record.

Theo dõi `password_verifier_parse_errors_total` theo `error_class` và `scheme_family`, không gắn account ID vào label.

Điều tra bằng cách xác định deployment/migration liên quan, kiểm tra schema column length/encoding, writer/reader compatibility, số record ảnh hưởng ở dạng aggregate và recovery/reset cho account liên quan.

Không dump full verifier vào log/alert để debug. Có thể ghi record reference pseudonymous và parser error category, rồi truy cập record qua công cụ điều tra được phân quyền.

## 16. Theo dõi rehash và nâng cấp tham số

Một verifier legacy có thể được nâng opportunistically sau khi password verify thành công. Telemetry nên đo số record theo scheme/cost bucket, số lần needs-rehash, rehash attempted/succeeded/failed/conflict, thời gian hash mới và verify cũ, số request bị ảnh hưởng bởi KDF writer mới.

### Rehash không phải password mismatch

Luồng rehash điển hình:

1. Verify password bằng metadata của verifier hiện tại.
2. Nếu password đúng và policy yêu cầu, tạo verifier mới bằng writer config.
3. Cập nhật bằng CAS dựa trên credential revision.
4. Nếu conflict do reset/change đồng thời, không ghi đè; đọc lại và xử lý theo state mới.

Nếu rehash lỗi sau khi password đã verify đúng, policy có thể cho phép login tiếp tục với verifier cũ **chỉ khi verifier vẫn được chấp nhận và việc rehash là best-effort**. Nếu reader/cost không còn an toàn hoặc policy yêu cầu nâng cấp bắt buộc, phải có luồng recovery rõ. Không giả vờ rehash thành công khi write thất bại.

## 17. Theo dõi scheme và cost distribution

| Dimension | Ví dụ giá trị |
| --- | --- |
| Scheme family | `argon2id`, `bcrypt`, `scrypt`, `pbkdf2` |
| Policy generation | `legacy`, `current`, `migration_candidate` |
| Cost bucket | `below_target`, `at_target`, `above_target`, `rejected` |
| Reader support | `supported`, `deprecated_supported`, `unsupported` |
| Rehash state | `not_needed`, `needed`, `attempted`, `completed`, `conflict`, `failed` |

Cost bucket phải được tính từ parser an toàn và policy version; không cần đưa full encoded verifier vào telemetry. Tránh label chứa giá trị tự do có cardinality cao.

Một mục tiêu vận hành có thể là giảm dần tỷ lệ verifier legacy mà không tạo đợt login failure lớn. Không batch rehash bằng cách cố suy password từ verifier; chỉ nâng khi password hợp lệ có mặt hoặc qua reset được xác minh.

## 18. Kiểm tra consistency giữa database và telemetry

Metrics có thể sai nếu counter tăng trước khi transaction commit, event phát thành công nhưng DB rollback, retry tạo duplicate event, request timeout sau commit nhưng trước response, hoặc node ghi metric theo scheme khác với record thực.

Nên định nghĩa semantics:

- Metric KDF operation phản ánh operation thực đã bắt đầu/kết thúc.
- Event credential change/rehash success chỉ phát sau commit hoặc qua transactional outbox.
- Event có ID để deduplicate.
- Rehash conflict là outcome riêng, không tính thành success hoặc KDF error.
- Dashboard so sánh event count với DB aggregate theo chu kỳ kiểm tra.

Không dùng telemetry để làm nguồn dữ liệu authoritative thay database credential state.

## 19. Không làm lộ bí mật trong metric, log và trace

Tuyệt đối không ghi password plaintext hoặc normalized bytes, full PHC/bcrypt verifier hoặc derived key, pepper/HMAC/KMS key, reset/session/access/refresh token, OTP/MFA seed/recovery code, Authorization/Cookie header hoặc toàn bộ request body.

Log có cấu trúc nên chứa event name, request ID, pseudonymous account reference nếu cần, scheme family, outcome, error class, duration và service version.

Không dùng email, username, account ID, IP đầy đủ, device ID hoặc session ID làm metric label. Nếu cần liên kết event, dùng HMAC reference với key telemetry riêng, quản lý rotation và quyền mapping. Không tái sử dụng password pepper.

## 20. Timing và phân tích sai khác success/mismatch

KDF verify thường có chi phí tương tự giữa password đúng và sai khi cùng verifier/config, nhưng toàn bộ login path có thể khác do account lookup, dummy verification, MFA hoặc account state.

Đo KDF execution duration riêng khỏi total request duration, phân bố theo scheme/cost bucket, error path có trả sớm trước KDF không, unknown account path có policy dummy verification phù hợp không và có khác biệt lớn giữa account state khiến lộ account enumeration không.

Không yêu cầu mọi request có latency tuyệt đối giống nhau. Hãy kiểm tra những nhánh có thể tạo timing signal rõ rệt và dùng biện pháp phù hợp với threat model.

## 21. Ví dụ PromQL minh họa

Các truy vấn dưới đây giả định metric và label như phần trước. Cần điều chỉnh theo tên metric, scrape interval, histogram bucket và backend thực tế.

### Mismatch rate trên verify hoàn tất

~~~promql
sum(rate(password_verify_completed_total{outcome="mismatch"}[5m]))
/
clamp_min(
  sum(rate(password_verify_completed_total{outcome=~"verified|mismatch"}[5m])),
  1
)
~~~

### KDF runtime error rate

~~~promql
sum(rate(password_verify_errors_total[5m]))
/
clamp_min(
  sum(rate(password_verify_started_total[5m])),
  1
)
~~~

Truy vấn thứ hai chỉ đúng nếu `password_verify_errors_total` có cùng semantics với started operations và không tính lỗi xảy ra trước khi KDF bắt đầu. Trong hệ thống thực, nên tách error class và denominator chính xác.

### p95 verify latency theo scheme

~~~promql
histogram_quantile(
  0.95,
  sum by (le, scheme_family) (
    rate(password_verify_duration_seconds_bucket[5m])
  )
)
~~~

### Queue depth

~~~promql
max by (pool) (password_kdf_queue_depth)
~~~

Không đưa account ID, email hoặc token vào label chỉ để viết truy vấn dễ hơn.

## 22. Python minh họa: phân loại outcome và ghi metric

Ví dụ dưới đây dùng interface metric giả định. Mục tiêu là cho thấy chỉ ghi **nhãn hữu hạn**, không truyền password/verifier vào metric.

~~~python
from enum import Enum


class VerifyOutcome(str, Enum):
    VERIFIED = "verified"
    MISMATCH = "mismatch"
    RATE_LIMITED = "rate_limited"
    INPUT_REJECTED = "input_rejected"
    VERIFIER_MALFORMED = "verifier_malformed"
    VERIFIER_UNSUPPORTED = "verifier_unsupported"
    KDF_UNAVAILABLE = "kdf_unavailable"
    KDF_RESOURCE_ERROR = "kdf_resource_error"
    DEPENDENCY_ERROR = "dependency_error"


ALLOWED_SCHEMES = {"argon2id", "bcrypt", "scrypt", "pbkdf2"}


def record_verify_result(
    metrics,
    *,
    scheme_family: str,
    outcome: VerifyOutcome,
    duration_seconds: float,
) -> None:
    safe_scheme = (
        scheme_family if scheme_family in ALLOWED_SCHEMES else "unknown"
    )

    metrics.verify_attempts.labels(
        scheme_family=safe_scheme,
        outcome=outcome.value,
    ).inc()

    metrics.verify_duration.labels(
        scheme_family=safe_scheme,
        outcome=outcome.value,
    ).observe(duration_seconds)


def test_metric_labels_do_not_accept_account_or_secret():
    # Contract test: metric adapter chỉ nhận scheme/outcome hữu hạn.
    assert set(VerifyOutcome) == {
        VerifyOutcome.VERIFIED,
        VerifyOutcome.MISMATCH,
        VerifyOutcome.RATE_LIMITED,
        VerifyOutcome.INPUT_REJECTED,
        VerifyOutcome.VERIFIER_MALFORMED,
        VerifyOutcome.VERIFIER_UNSUPPORTED,
        VerifyOutcome.KDF_UNAVAILABLE,
        VerifyOutcome.KDF_RESOURCE_ERROR,
        VerifyOutcome.DEPENDENCY_ERROR,
    }
    assert ALLOWED_SCHEMES == {"argon2id", "bcrypt", "scrypt", "pbkdf2"}
~~~

Đây là ví dụ minh họa, không phải code production hoàn chỉnh. Trong ứng dụng thật, metric adapter cần kiểm soát thêm duration hợp lệ, operation type, error mapping và không cho caller truyền field tùy ý.

## 23. Kiểm thử instrumentation

| Scenario | Metric/event mong đợi |
| --- | --- |
| Password đúng | Một verify completed với `verified` |
| Password sai | Một verify completed với `mismatch` |
| Rate limit trước KDF | `rate_limited`, không tăng KDF started |
| Input quá lớn | `input_rejected`, không tăng KDF completed |
| Verifier malformed | Parse error riêng, không tính mismatch |
| Scheme unsupported | Unsupported riêng, không fallback |
| KDF backend error | KDF error, không tính mismatch |
| DB timeout trước lookup | Dependency error, không tính verify completed |
| Account suspended sau password đúng | Verify `verified`, auth outcome `account_not_allowed` |
| MFA cần step-up | Verify `verified`, auth outcome `step_up_required` |
| Rehash CAS conflict | Rehash conflict, verify outcome vẫn giữ nguyên |

Test thêm:

- Counter không tăng hai lần khi middleware và service cùng ghi.
- Histogram observe đúng một lần cho mỗi KDF operation.
- Started/completed/error có thể đối chiếu trong cửa sổ.
- Metric labels chỉ nằm trong allowlist.
- Metric exporter không ghi marker password/token.
- Không tạo label mới từ exception message hoặc account identifier.

## 24. Runbook: mismatch tăng nhưng KDF khỏe

Nếu mismatch rate tăng còn KDF latency/error ổn định:

1. Xác nhận metric denominator và event pipeline không đổi.
2. So sánh traffic với baseline theo giờ/tenant/region.
3. Kiểm tra password spraying/credential stuffing và source cluster.
4. Kiểm tra rollout client, keyboard/input, Unicode normalization hoặc SSO integration.
5. Kiểm tra password change/reset gần đây và migration writer/reader.
6. Nếu có attack signal, áp rate limit/challenge/MFA theo policy.
7. Không giảm KDF cost hoặc fallback thuật toán nhanh.
8. Theo dõi success rate, support reports và false positives sau điều chỉnh.

## 25. Runbook: KDF errors hoặc latency tăng

Nếu KDF runtime errors, queue hoặc p99 tăng:

1. Xác định phạm vi scheme, cost bucket, host, region và deployment version.
2. Kiểm tra CPU throttling, memory pressure, OOM, concurrency và queue wait.
3. Kiểm tra native library load, runtime version và KDF configuration.
4. Kiểm tra DB lookup, KMS/pepper provider và connection pool.
5. Tạm dừng rollout cost mới hoặc rehash batch nếu đang gây saturation.
6. Bảo vệ endpoint bằng limiter/concurrency cap; không bypass KDF.
7. Giảm traffic bằng throttling hoặc degraded response đã phê duyệt, không cấp session khi verify chưa hoàn tất.
8. Khôi phục dependency/capacity, sau đó replay/retry có giới hạn nếu an toàn.
9. Xác nhận started/completed/error counters hội tụ và queue backlog giảm.
10. Ghi incident, root cause và regression test.

Nếu lỗi chỉ ở verifier malformed/unsupported, không mở rộng allowlist mù quáng. Kiểm tra nguồn tạo record và dùng recovery có xác minh cho account bị ảnh hưởng.

## 26. Rollout cost và capacity có kiểm soát

Tăng work factor làm mỗi phép hash/verify tốn tài nguyên hơn. Trước rollout:

- Benchmark trên hardware và concurrency gần production.
- Đo p50/p95/p99, memory per operation và throughput.
- Xác định concurrency cap và queue capacity.
- Canary một phần traffic hoặc tenant.
- Theo dõi KDF error, latency, CPU/RAM, OOM và login completion.
- Có rollback về writer policy trước đó nếu reader vẫn tương thích và rollback không làm verifier mới không đọc được.

### Rollback không có nghĩa downgrade verifier

Nếu writer mới tạo verifier mà reader cũ không hỗ trợ, rollback application có thể khiến user mới không đăng nhập được. Trước rollout cần backward/forward compatibility plan:

1. Reader được triển khai trước và hiểu format mới.
2. Writer mới bật sau khi reader coverage đủ.
3. Nếu rollback writer, vẫn giữ reader hỗ trợ verifier mới.
4. Không sửa cost metadata của verifier đã tạo.

## 27. Những sai lầm thường gặp

**“Mọi login failure đều là password sai.”** Sai. Có rate limit, input rejection, account policy và dependency errors.

**“KDF error có thể trả như mismatch trong metric.”** Sai. Điều đó che giấu lỗi hạ tầng và làm sai SLI.

**“Tỷ lệ mismatch càng thấp thì hệ thống càng khỏe.”** Không nhất thiết. Mismatch thấp bất thường có thể là instrumentation hỏng hoặc bỏ qua KDF.

**“Tính rate limit vào mismatch denominator.”** Sai. Password chưa được verify.

**“Chỉ theo dõi average latency.”** Sai. p95/p99 và queue wait mới bộc lộ tail latency/saturation.

**“Cost trong verifier có thể chạy trực tiếp mà không validate.”** Sai. Cost không giới hạn có thể gây DoS.

**“Rehash failure nghĩa là password sai.”** Sai. Đó là operation riêng; verifier cũ có thể vẫn hợp lệ tùy policy.

**“Có thể fallback sang SHA-256 nếu Argon2id lỗi.”** Sai. Fail closed khi không thể xác minh an toàn.

**“Dùng account ID làm metric label để debug.”** Sai. Cardinality và privacy risk tăng cao; dùng event store có kiểm soát.

**“SLO availability nên tính mismatch là error.”** Sai. Mismatch là kết quả nghiệp vụ bình thường khi KDF hoàn tất.

**“Rollback writer là đủ để rollback migration.”** Sai. Reader cũ có thể không đọc verifier mới đã được tạo.

**“Nếu dashboard xanh thì telemetry chắc chắn đúng.”** Sai. Cần test instrumentation, denominator và pipeline delivery.

## 28. Checklist đo lỗi xác minh

- [ ] Định nghĩa outcome riêng cho verified, mismatch, rate limited, input rejected, account policy, malformed verifier, unsupported scheme, KDF error và dependency error.
- [ ] Phân biệt password verification result với authentication/session result.
- [ ] Định nghĩa metric started/completed/error và mẫu số của từng tỷ lệ.
- [ ] Không tính request bị chặn trước KDF là mismatch.
- [ ] Có counter, histogram, gauge cho verify volume, latency, concurrency và queue.
- [ ] Theo dõi p50/p95/p99 theo scheme/cost bucket.
- [ ] Theo dõi CPU, memory, OOM, throttling, DB/KMS/session dependencies.
- [ ] Validate scheme và cost bằng reader allowlist trước khi chạy KDF.
- [ ] Có baseline theo thời gian, tenant/region và đánh dấu incident/rollout.
- [ ] Tách mismatch spike khỏi KDF runtime error và verifier integrity error.
- [ ] Theo dõi scheme/cost distribution, needs-rehash, rehash success/failure/conflict.
- [ ] Không ghi password, full verifier, salt, pepper, OTP hoặc token vào telemetry.
- [ ] Metric labels có cardinality hữu hạn; không chứa account/email/IP/session identifier.
- [ ] Có SLI/SLO định nghĩa mismatch riêng khỏi availability error.
- [ ] Có alert cho KDF errors, latency, saturation, malformed verifier và dependency outage.
- [ ] Test instrumentation cho từng outcome, counter semantics và duplicate events.
- [ ] Có dashboard cho volume, outcomes, latency, capacity, migration và telemetry health.
- [ ] Có runbook cho mismatch spike và KDF/dependency degradation.
- [ ] Rollout cost theo canary, benchmark, concurrency cap và reader compatibility.
- [ ] Không fallback sang hash nhanh hoặc cấp session khi verify không hoàn tất.
- [ ] Theo dõi event/metric pipeline lag, dropped samples và exporter failure.
- [ ] Có regression test cho lỗi phân loại và denominator từng gây incident.

## 29. Câu hỏi tự kiểm tra

1. **Mismatch khác KDF error thế nào?** Mismatch là KDF hoàn tất nhưng password không khớp; KDF error là phép xác minh không hoàn tất đáng tin cậy.
2. **Request bị rate limit trước KDF có phải password sai không?** Không, password chưa được kiểm tra.
3. **Password đúng nhưng account suspended được tính là gì?** Verification thành công, authentication bị từ chối do account policy.
4. **Vì sao phải có started/completed/error counters?** Để nhận ra request treo, process crash hoặc operation chưa có kết quả.
5. **Mismatch rate nên dùng mẫu số nào?** Các phép verify hoàn tất, thường gồm verified và mismatch.
6. **Có nên tính mismatch vào availability SLO không?** Không nếu KDF đã hoàn tất; đó là kết quả nghiệp vụ.
7. **Vì sao p95/p99 quan trọng hơn average trong nhiều tình huống?** Chúng cho thấy tail latency ảnh hưởng một nhóm request.
8. **Queue wait tăng còn KDF execution ổn định gợi ý gì?** Concurrency/capacity hoặc worker pool đang nghẽn.
9. **Tại sao phải validate cost trước khi chạy KDF?** Verifier bị sửa có thể yêu cầu tài nguyên cực lớn và gây DoS.
10. **Rehash conflict có phải password mismatch không?** Không; đó là cập nhật verifier không thắng CAS.
11. **Vì sao không dùng account ID làm metric label?** Cardinality cao và dữ liệu cá nhân bị phổ biến.
12. **KDF errors tăng thì có fallback SHA-256 được không?** Không; fail closed và khắc phục dependency/capacity.
13. **Tại sao cần theo dõi scheme/cost distribution?** Để thấy verifier legacy, tiến độ migration và tác động của writer policy.
14. **Rollback writer có thể gây vấn đề gì?** Reader cũ có thể không đọc được verifier mới đã tạo.
15. **Nếu mismatch tăng nhưng KDF latency ổn định, điều tra gì?** Traffic guessing, client/encoding, reset/change rollout và normalization.
16. **Nếu DB lookup lỗi trước KDF, metric nào cần tăng?** Dependency error; không phải verify mismatch hoặc completed verify.
17. **Tại sao cần kiểm tra counter duplicate?** Middleware/service retry có thể đếm một request nhiều lần và làm sai dashboard.
18. **Một dashboard xanh có chứng minh instrumentation đúng không?** Không; phải test semantics, denominator, pipeline và event delivery.

**Ghi nhớ:** Đo lỗi xác minh phải phân biệt **password mismatch** với **input/rate limit, verifier integrity, KDF runtime và dependency errors**. Dùng metric có semantics rõ, mẫu số đúng, histogram latency theo scheme/cost, queue và tài nguyên để phát hiện saturation. **Mismatch không phải availability error** nếu KDF hoàn tất; request bị rate limit chưa được xác minh. Theo dõi verifier legacy/rehash, validate cost bằng allowlist và giữ telemetry không chứa password, full verifier, pepper hay token. Khi có sự cố, chẩn đoán theo error class và fail closed; không hạ KDF hoặc bỏ qua xác minh để làm dashboard đẹp hơn.
