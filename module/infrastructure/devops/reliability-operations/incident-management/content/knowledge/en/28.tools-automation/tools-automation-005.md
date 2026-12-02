# Tự động thu thập ngữ cảnh mà không làm lộ dữ liệu nhạy cảm

## Mục tiêu học tập

Sau bài học, người học có thể:

- Xác định mục đích điều tra và loại ngữ cảnh tối thiểu cần thu thập cho từng loại incident.
- Phân biệt metadata vận hành, telemetry, cấu hình, audit event, nội dung người dùng và dữ liệu bí mật.
- Áp dụng phân loại dữ liệu, data minimization, purpose limitation và retention trước khi bật collector.
- Thiết kế query theo allowlist, giới hạn thời gian, service, region, tenant, field, volume và sample rate.
- Phát hiện và xử lý secret, token, credential, dữ liệu cá nhân và payload nhạy cảm trong logs, traces, command output và artifacts.
- Phân biệt redaction, masking, tokenization, pseudonymization, aggregation và anonymization; hiểu giới hạn của từng phương pháp.
- Thu thập dữ liệu có provenance, timestamp, source, collector version, query scope và integrity evidence.
- Thiết lập quyền truy cập tối thiểu, mã hóa, secure transport, audit, retention, deletion và legal hold.
- Xây dựng pipeline thu thập tự động có validation, fail-closed behavior, approval gate, rate limit, kill switch và rollback.
- Tách gói ngữ cảnh đã giảm thiểu để điều phối incident khỏi evidence thô cần bảo quản trong kho hạn chế truy cập.
- Kiểm thử collector với dữ liệu tổng hợp, secret canary, false positive/negative và các tình huống control plane bị lỗi.
- Đánh giá rủi ro do chính công cụ thu thập tạo ra, gồm data leakage, quyền truy cập quá rộng, overload hệ thống và làm thay đổi evidence.
- Viết collection plan, evidence manifest, redaction policy và báo cáo xác minh có thể kiểm toán.

Bài thuộc chương **Công cụ và tự động hóa** của module **DEVOPS_INCIDENT_MANAGEMENT**. Module xây dựng năng lực quản lý sự cố dịch vụ từ **phát hiện, phân cấp mức độ ảnh hưởng, tổ chức Incident Command, điều tra, giảm thiểu và xác nhận khôi phục** đến **truyền thông khẩn cấp, postmortem không đổ lỗi, cải tiến runbook và diễn tập ứng phó**. Trong incident, việc thu thập ngữ cảnh giúp responder hiểu phạm vi, timeline, dependency và thay đổi gần đây. Tuy nhiên, log, trace, dump, command output và ticket có thể chứa dữ liệu khách hàng, credential hoặc thông tin bảo mật. Bài này hướng dẫn thiết kế collection workflow để lấy đủ bằng chứng phục vụ quyết định mà giảm nguy cơ lộ dữ liệu.

> **Nguyên tắc:** Thu thập theo mục đích, phạm vi và quyền hạn đã xác định; chỉ lấy trường dữ liệu cần thiết; lọc và giảm thiểu trước khi lưu hoặc chia sẻ; bảo vệ evidence thô riêng khi có căn cứ cần giữ; ghi lại ai thu thập gì, từ đâu, bằng công cụ và policy phiên bản nào. Incident khẩn cấp không tự động cho phép thu thập toàn bộ dữ liệu.

## 1. Vì sao tự động thu thập ngữ cảnh có thể tạo thêm rủi ro?

Khi incident xảy ra, responder cần nhanh chóng có câu trả lời:

- Service nào bị ảnh hưởng?
- Deployment hoặc config change nào vừa diễn ra?
- Request lỗi bắt đầu lúc nào, ở region hoặc cohort nào?
- Dependency nào có latency, error hoặc saturation?
- Alert có stale không?
- Ai là service owner và on-call?
- Có thao tác vận hành hoặc access event bất thường không?
- Mitigation nào đã được thực hiện và kết quả ra sao?

Tự động hóa có thể tập hợp dữ liệu từ observability, cloud audit, CI/CD, CMDB, deployment controller, feature flag, paging và ticketing. Nhưng một collector quá rộng có thể:

- Sao chép payload chứa thông tin cá nhân hoặc nội dung khách hàng vào incident channel.
- Thu thập authorization header, session cookie, API key hoặc private key.
- Ghi query parameter nhạy cảm từ URL.
- Đưa trace/log đầy đủ vào công cụ chat hoặc hệ thống AI không được phê duyệt.
- Tạo thêm bản sao dữ liệu vượt retention policy.
- Làm lộ thông tin của tenant không liên quan.
- Làm tăng tải lên service đang gặp sự cố.
- Thay đổi trạng thái hoặc xóa dấu vết khi chạy lệnh không chỉ đọc.
- Khiến nhiều người có quyền xem dữ liệu vốn chỉ một nhóm chuyên trách được phép truy cập.

Một collection workflow tốt phải tối ưu đồng thời tốc độ, tính đầy đủ của ngữ cảnh, tính toàn vẹn evidence và quyền riêng tư/bảo mật.

## 2. Mục đích thu thập phải rõ trước khi truy vấn

Mỗi lần thu thập cần trả lời:

1. Câu hỏi điều tra hoặc quyết định nào cần được hỗ trợ?
2. Incident/service/region/tenant nào nằm trong scope?
3. Khoảng thời gian nào liên quan?
4. Nguồn dữ liệu nào có thể trả lời câu hỏi?
5. Trường nào thực sự cần thiết?
6. Dữ liệu nào không được phép thu thập?
7. Ai có quyền phê duyệt và xem kết quả?
8. Kết quả được lưu ở đâu, giữ bao lâu và chia sẻ cho ai?
9. Khi nào phải dừng hoặc thu hẹp collection?
10. Có cách lấy metadata/aggregate thay cho raw payload không?

Không dùng lý do chung “để điều tra cho đủ” làm căn cứ thu thập toàn bộ logs, database records hoặc memory dump. Câu hỏi điều tra càng cụ thể thì scope càng dễ giới hạn.

### 2.1. Ví dụ mục đích hợp lệ

| Câu hỏi | Ngữ cảnh tối thiểu có thể cần |
| --- | --- |
| Deployment nào trùng thời điểm error tăng? | Service, environment, region, deployment ID, revision, timestamp |
| Request lỗi tập trung ở đâu? | Status class, route template, region, cohort token, time bucket |
| Dependency nào chậm? | Dependency name, latency histogram, error count, trace span metadata |
| Ai thay đổi security policy? | Principal ID đã pseudonymize, action, resource, timestamp, change ID |
| Alert có được gửi tới on-call? | Alert ID, routing target, delivery/ACK timestamps, escalation result |
| Replica có đủ điều kiện promotion? | Replication position/lag, writer/fencing state, freshness và source |
| Có credential bị dùng ngoài dự kiến? | Secret reference, principal, access event, time, policy result; không cần giá trị secret |

### 2.2. Mục đích không đủ cụ thể

- “Thu tất cả dữ liệu liên quan.”
- “Lưu mọi thứ phòng khi cần.”
- “Gửi full trace cho cả bridge.”
- “Dump database để xem có gì.”
- “Copy toàn bộ home directory của host.”
- “Thu thập mọi tenant vì có thể một tenant bị ảnh hưởng.”

Nếu chưa xác định được mục đích, bắt đầu bằng metadata và tín hiệu tổng hợp, sau đó mở rộng có kiểm soát khi evidence chỉ ra nhu cầu.

## 3. Phân loại dữ liệu trước khi thiết kế collector

Một phân loại thực dụng có thể gồm:

| Nhóm | Ví dụ | Cách xử lý mặc định |
| --- | --- | --- |
| Public operational metadata | Service name, build version đã công khai | Có thể chia sẻ theo policy |
| Internal operational metadata | Region, cluster, deployment ID, topology | Chỉ chia sẻ trong audience nội bộ phù hợp |
| Security-sensitive metadata | Principal, access event, firewall rule, vulnerability detail | Hạn chế theo role và purpose |
| Personal data | Email, IP gắn với cá nhân, user ID, support transcript | Minimize/pseudonymize; access theo policy |
| Customer confidential data | Request body, order detail, tenant content | Không thu thập mặc định; cần purpose/authority |
| Authentication secrets | Password, API token, cookie, private key | Không đưa vào context package; redact/block |
| Regulated/special data | Payment data, health data, government identifiers | Chỉ xử lý theo policy và authority chuyên biệt |
| Forensic evidence | Raw audit record, packet capture, memory image | Kho chuyên biệt, access rất hạn chế, chain of custody |

Tên nhóm và quy tắc cụ thể phải khớp data classification policy của tổ chức. Không giả định một trường luôn vô hại: IP, URL, stack trace hoặc principal ID có thể trở thành dữ liệu nhạy cảm khi kết hợp với ngữ cảnh khác.

## 4. Data minimization và purpose limitation

Data minimization nghĩa là chỉ thu thập lượng dữ liệu cần thiết để đạt mục đích xác định. Purpose limitation nghĩa là dữ liệu thu thập cho incident này không tự động được tái sử dụng cho mục đích khác.

Áp dụng theo các chiều:

- **Time:** lấy cửa sổ thời gian liên quan, có buffer hợp lý.
- **Service:** chỉ service và dependency có liên quan.
- **Region:** giới hạn region/AZ cần kiểm tra.
- **Tenant/cohort:** dùng cohort bị ảnh hưởng hoặc sample có kiểm soát.
- **Fields:** chọn field cụ thể, tránh raw payload.
- **Volume:** giới hạn số record, byte, rate và duration.
- **Audience:** chỉ nhóm cần biết.
- **Retention:** giữ trong khoảng thời gian đã xác định.

Ví dụ, thay vì lấy toàn bộ request body trong 24 giờ, có thể thu status code, route template, latency bucket, region, trace ID đã token hóa và một sample lỗi đã loại bỏ payload theo policy.

## 5. Gói ngữ cảnh và evidence thô là hai loại đầu ra khác nhau

Nên thiết kế hai luồng:

### 5.1. Gói ngữ cảnh đã giảm thiểu

Dùng cho IC, responder và stakeholder nội bộ cần điều phối. Bao gồm impact, timeline, service/dependency, change IDs, metric tổng hợp, sanitized error, owner và action. Gói này không chứa secret hoặc raw customer payload.

### 5.2. Evidence thô bị hạn chế

Chỉ dùng khi cần điều tra chuyên sâu, forensic, security hoặc nghĩa vụ bảo toàn bằng chứng. Dữ liệu được lưu trong evidence vault có access riêng, approval, audit, retention và chain of custody. Không tự động đính kèm vào bridge/chat.

Không phải incident nào cũng cần evidence thô. Nếu cần, phải ghi rõ mục đích, authority, nguồn, phạm vi và lý do không thể dùng dữ liệu đã giảm thiểu.

## 6. Mô hình pipeline thu thập an toàn

~~~mermaid
flowchart TD
    A["Incident trigger / approved request"] --> B["Resolve incident and service scope"]
    B --> C["Policy and authority check"]
    C --> D["Build allowlisted query plan"]
    D --> E["Read-only collectors"]
    E --> F["Normalize and validate"]
    F --> G["Redact / tokenize / aggregate"]
    G --> H["DLP and schema validation"]
    H --> I{"Policy checks pass?"}
    I -- "No" --> J["Quarantine / block / alert owner"]
    I -- "Yes" --> K["Encrypted evidence store"]
    K --> L["Create provenance manifest"]
    L --> M["Publish minimized context package"]
    M --> N["Role-scoped incident workspace"]
~~~

Các bước cần tách biệt:

1. Resolve scope từ incident ID và service catalog.
2. Kiểm tra quyền, policy và approval.
3. Tạo query plan theo allowlist.
4. Thu thập read-only từ nguồn được phép.
5. Chuẩn hóa schema và timestamp.
6. Redact, tokenize hoặc aggregate.
7. Kiểm tra DLP/schema và secret scan.
8. Chặn hoặc quarantine khi vi phạm.
9. Lưu evidence đã được phép vào encrypted store.
10. Tạo manifest và audit record.
11. Chia sẻ context package tới audience theo role.

Nếu bước policy, redaction hoặc validation không chạy được, mặc định không phát tán dữ liệu chưa được kiểm soát.

## 7. Allowlist trước, denylist bổ sung

Allowlist xác định rõ field/source/query được phép. Denylist bổ sung các mẫu không được xuất hiện. Chỉ dựa vào denylist là không đủ vì dữ liệu nhạy cảm có thể có định dạng mới hoặc tên field không dự kiến.

### 7.1. Ví dụ allowlist

Một collection plan có thể chỉ cho phép:

- service_id
- environment
- region
- deployment_id
- revision
- timestamp
- status_code
- route_template
- latency_bucket
- dependency_name
- error_class
- trace_id_token
- alert_id
- change_id

Không đưa raw request body, authorization header, cookie, query string đầy đủ hoặc arbitrary environment variables vào gói ngữ cảnh.

### 7.2. Ví dụ denylist

Các field thường cần block/redact:

- password, passwd, secret, token, api_key
- authorization, proxy-authorization
- cookie, set-cookie, session
- private_key, client_secret, refresh_token
- access_token, id_token
- raw_body, request_payload, response_payload
- card_number, security_code
- personal_email, phone_number, national_id

Tên field khác nhau giữa các hệ thống. Cần kết hợp schema allowlist, pattern scan và kiểm tra mẫu dữ liệu thực tế.

## 8. Giới hạn thời gian, số lượng và phạm vi truy vấn

Một collector an toàn phải có giới hạn:

- Start/end timestamp rõ, có timezone.
- Maximum duration và lookback.
- Maximum records/bytes.
- Query timeout.
- Rate limit và concurrency.
- Service/region/tenant allowlist.
- Sampling policy.
- Retry budget.
- Maximum number of source systems.
- Circuit breaker khi source đang quá tải.

Không truy vấn không giới hạn trong lúc hệ thống đang degraded. Collector phải ưu tiên query rẻ, read replica hoặc telemetry aggregate nếu phù hợp.

### 8.1. Query window

Ví dụ lấy 10 phút trước và 5 phút sau thời điểm alert có thể phù hợp cho một deployment event, nhưng không phải chuẩn chung. Chọn window theo:

- Tốc độ phát sinh symptom.
- Clock skew và ingestion delay.
- Thời điểm thay đổi.
- Retention của nguồn.
- Mức cần thiết để so sánh baseline.

Ghi cả event time và ingestion time nếu hai mốc khác nhau.

## 9. Thu thập metadata thay cho nội dung

Metadata thường trả lời được nhiều câu hỏi incident với rủi ro thấp hơn raw content:

- Request count, status class, latency percentile.
- Route template thay cho full URL.
- Dependency name thay cho endpoint có query string.
- Deployment ID/revision thay cho toàn bộ build log.
- Principal token thay cho username/email nếu không cần danh tính trực tiếp.
- Object size/count thay cho nội dung object.
- Error class/code thay cho full stack payload.
- Queue depth và age thay cho message body.
- Data freshness/replication position thay cho bản ghi dữ liệu.
- Feature flag state thay cho user-level assignment details.

Metadata cũng có thể nhạy cảm; vẫn cần phân loại và access control. Nhưng ưu tiên metadata giúp giảm lượng dữ liệu cần bảo vệ.

## 10. Redaction, masking, tokenization và pseudonymization

Các phương pháp có mục đích khác nhau:

| Phương pháp | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| **Redaction** | Loại bỏ hoàn toàn giá trị nhạy cảm | Có thể làm mất khả năng điều tra nếu xóa quá nhiều |
| **Masking** | Che một phần giá trị | Phần còn lại vẫn có thể nhận diện |
| **Tokenization** | Thay giá trị bằng token tham chiếu | Cần bảo vệ token map/service |
| **Pseudonymization** | Thay định danh bằng mã ổn định có kiểm soát | Có thể tái liên kết nếu có key/map |
| **Aggregation** | Tổng hợp nhiều record | Có thể lộ cá nhân trong nhóm quá nhỏ |
| **Anonymization** | Biến dữ liệu để không thể nhận diện hợp lý | Khó bảo đảm tuyệt đối, nhất là khi dữ liệu kết hợp |

Chọn phương pháp theo mục đích. Nếu cần correlation giữa nhiều log, pseudonymization có thể hữu ích; nếu không cần liên kết lại, redaction hoặc aggregation có thể an toàn hơn.

## 11. Secret handling: không đưa credential vào context package

Các loại dữ liệu cần bảo vệ đặc biệt:

- Password và password reset token.
- API key, bearer token, OAuth access/refresh token.
- Session cookie và signed URL.
- Private key, certificate keystore password.
- Database connection string có credential.
- Cloud access key và service account key.
- KMS material, signing key và recovery code.
- Webhook secret và CI/CD token.

Quy tắc:

1. Không thu thập giá trị secret nếu không có quy trình forensic được phê duyệt.
2. Không đưa secret vào incident chat, ticket, status update hoặc AI tool.
3. Redact trước khi ghi persistent output hoặc gửi sang hệ thống khác.
4. Nếu secret bị phát hiện, chặn/quarantine output và thông báo security owner.
5. Xử lý secret exposure như một security event: đánh giá, revoke/rotate theo authority và giữ evidence cần thiết trong kho hạn chế.
6. Không ghi lại secret trong log lỗi của chính redactor.

Một giá trị đã bị che một phần vẫn có thể nhạy cảm. Đừng cho rằng chỉ cần thay vài ký tự là đủ.

## 12. Xử lý dữ liệu cá nhân và customer payload

Chỉ thu thập personal/customer data khi:

- Có mục đích điều tra cụ thể.
- Có căn cứ và authority theo policy.
- Không có phương án metadata/synthetic/sample ít nhạy cảm hơn.
- Scope, audience, retention và access được giới hạn.
- Có kế hoạch redaction/deletion.
- Có audit và người chịu trách nhiệm.

Ưu tiên:

- Pseudonymous user/tenant identifier.
- Route template.
- Time bucket.
- Error class.
- Synthetic transaction.
- Aggregate count.
- Redacted sample có approval.

Không sao chép nội dung support ticket, email, chat khách hàng, payload thanh toán hoặc dữ liệu đặc biệt vào incident workspace chỉ để “có thêm context”.

## 13. Redaction phải có nhiều lớp

Không dựa duy nhất vào regex tìm chuỗi giống token. Redaction tốt thường kết hợp:

- Schema-aware field filtering.
- Structured parser cho JSON/XML/headers.
- Secret detection theo pattern và entropy.
- DLP/classifier theo data type.
- Allowlist output schema.
- Validation sau redaction.
- Quarantine khi không xác định được loại dữ liệu.
- Test bằng synthetic canary.

Regex có thể bỏ sót secret nằm trong nested field, multiline stack trace, encoded value, binary blob, URL, command line hoặc thông điệp lỗi. Nó cũng có thể xóa nhầm ID vận hành cần correlation.

### 13.1. Redaction không được làm hỏng evidence

Giữ trường hữu ích như timestamp, event type, status code, service, region và tokenized correlation ID. Nếu loại bỏ một field, ghi rõ policy đã loại field nào hoặc count bao nhiêu record bị redact, nhưng không ghi lại giá trị nhạy cảm.

## 14. Tokenization và correlation an toàn

Khi cần nối cùng một actor/request qua nhiều nguồn, có thể dùng token ổn định theo incident hoặc theo thời hạn.

Ví dụ:

- User ID được chuyển thành token ngẫu nhiên theo incident.
- Session ID được thay bằng opaque reference.
- Tenant ID được map sang cohort label.
- Principal ID được pseudonymize để phân tích chuỗi access event.

Lưu ý:

- Token map hoặc key phải được bảo vệ riêng.
- Không dùng plain hash cho identifier có không gian giá trị nhỏ vì có thể dò ngược bằng dictionary.
- HMAC với key được quản lý trong KMS có thể phù hợp cho pseudonym ổn định; không đưa key vào collector config hoặc log.
- Xác định token có cần ổn định giữa nhiều incident hay chỉ trong một incident.
- Hạn chế người có quyền tái liên kết.
- Xóa token map theo retention nếu không còn mục đích.

Tokenization là pseudonymization, không phải anonymization.

## 15. Aggregation và privacy-preserving context

Đối với nhiều câu hỏi, aggregate đủ để quyết định:

- Số request lỗi theo region/time bucket.
- Percentile latency theo route template.
- Tỷ lệ failure theo cohort đủ lớn.
- Queue depth và oldest-message age.
- Số lượng principal có access event bất thường.
- Phân bố error class.
- Tỷ lệ deployment thành công/thất bại.

Tránh nhóm quá nhỏ hoặc combination có thể nhận diện một cá nhân/tenant. Có thể áp dụng minimum cohort size, bucketing hoặc suppression theo policy.

Differential privacy có thể hữu ích cho phân tích thống kê trên tập dữ liệu lớn, nhưng không nên thêm noise vào evidence cần xác minh chính xác một transaction hoặc một security event. Chọn kỹ thuật theo câu hỏi; không dùng thuật ngữ privacy để che việc dữ liệu vẫn có thể tái nhận diện.

## 16. Thu thập logs an toàn

Log collector nên:

- Chỉ đọc stream/index được phê duyệt.
- Giới hạn service, time range và query fields.
- Loại header/body không cần thiết.
- Chuẩn hóa timestamp và severity.
- Redact trước khi lưu gói context.
- Giới hạn record/byte và sampling.
- Ghi query ID, source index, collector version và policy version.
- Không thay đổi hoặc xóa log nguồn.
- Quarantine nếu phát hiện secret hoặc schema lạ.

Nếu cần raw log cho forensic, chuyển qua quy trình riêng và evidence vault. Không tự động chuyển raw log vào kênh chat chung.

## 17. Thu thập metrics an toàn

Metrics thường ít chứa payload nhưng vẫn có thể lộ thông tin nhạy cảm qua labels:

- Email/user ID trong label.
- URL path chứa account number.
- Query string hoặc tenant identifier.
- Dynamic label tạo cardinality cao.
- Internal hostname/IP nhạy cảm.
- Metric tên resource hoặc secret reference.

Ưu tiên label có cardinality kiểm soát: service, environment, region, status class, route template. Tránh user-level label nếu không cần thiết. Collector nên query aggregate trước, chỉ mở rộng chi tiết khi có câu hỏi và quyền rõ.

## 18. Thu thập traces an toàn

Trace có thể chứa:

- HTTP headers.
- URL/query parameters.
- SQL statement hoặc bind values.
- Exception message.
- User/session identifiers.
- Baggage fields.
- Service/resource attributes.

Thiết kế instrumentation và collector cần:

- Không ghi authorization/cookie.
- Dùng route template.
- Không capture SQL parameter chứa dữ liệu.
- Filter baggage và custom attributes.
- Sampling theo policy, không tăng sampling vô hạn khi incident.
- Redact trước export.
- Giới hạn trace duration và số span.
- Giữ trace ID để correlation nếu phù hợp.
- Ghi rõ sampling rate và missing span.

Một trace đã được redacted có thể mất một phần ngữ cảnh; manifest nên mô tả redaction policy version để người đọc hiểu giới hạn.

## 19. Thu thập cloud audit và control-plane events

Audit event thường quan trọng để dựng timeline nhưng có thể chứa principal, resource path, IP và policy detail.

Chỉ lấy các field cần thiết:

- Event ID/type.
- Timestamp.
- Pseudonymous principal reference.
- Resource type/ID theo scope.
- Action/result.
- Change/request ID.
- Region/account alias.
- Source IP đã giảm thiểu khi cần.
- Policy decision và correlation reference.

Không thu thập access key hoặc secret material. Giới hạn account/subscription/project, time window và event category. Bảo vệ raw audit log theo security retention; context package chỉ cần sanitized summary.

## 20. Thu thập deployment và change context

Thông tin hữu ích thường gồm:

- Service/environment/region.
- Deployment ID và revision.
- Artifact digest.
- Change/ticket ID.
- Actor reference đã pseudonymize.
- Start/end/status.
- Feature flag state.
- Config version hoặc diff đã lọc.
- Rollback state.
- Approval reference.

Không đính kèm toàn bộ CI log nếu log có environment variable, secret hoặc command chứa credential. Không lấy source code riêng tư hoặc artifact không liên quan nếu metadata đủ để liên kết incident với release.

## 21. Thu thập host, process và runtime context

Các lệnh chẩn đoán có thể xuất ra dữ liệu nhạy cảm:

- Environment variables.
- Command line arguments.
- Open file descriptors.
- Process memory.
- Mounted secret paths.
- User home/config files.
- Network connections và peer IP.
- Container metadata và labels.

Ưu tiên thông tin đã chuẩn hóa: process name, PID token nếu cần, resource usage, restart count, image digest, node/cluster alias và health status. Không dump environment hoặc memory mặc định. Nếu memory/core dump cần thiết cho forensic, phải có approval chuyên biệt, encrypted evidence vault, access hạn chế và retention rõ.

## 22. Thu thập network context

Network evidence có thể bao gồm packet payload, DNS query, source/destination IP, hostname, TLS metadata và flow records.

Ưu tiên:

- Flow summary.
- Protocol/port.
- Region/zone.
- Connection count/error.
- DNS response code và latency.
- TLS handshake result/certificate metadata.
- Route/policy version.
- Timestamp và flow correlation token.

Packet capture có thể chứa payload hoặc credential. Chỉ thực hiện khi có mục đích, scope, authority, duration, capture filter, secure destination và deletion/retention plan. Không chạy full packet capture diện rộng như thao tác mặc định.

## 23. Thu thập database context

Ưu tiên:

- Query fingerprint/template.
- Latency, wait class và error class.
- Connection/pool counts.
- Replication lag/position.
- Writer/leader state.
- Lock/deadlock summary.
- Backup/restore job metadata.
- Transaction count và aggregate outcome.

Tránh thu thập raw row, bind values, customer payload hoặc full SQL có literal nhạy cảm. Nếu cần đối chiếu transaction cụ thể, dùng transaction reference token và query có scope, được Data authority phê duyệt.

Không tự động chạy query nặng trên primary trong incident. Ưu tiên replica/read-only telemetry và giới hạn timeout.

## 24. Thu thập container, Kubernetes và platform context

Context hữu ích có thể gồm:

- Cluster/namespace/workload alias.
- Pod phase/restart count.
- Node pressure summary.
- Deployment/ReplicaSet revision.
- Image digest.
- Resource requests/limits.
- Event reason/message đã lọc.
- HPA/scale state.
- Control-plane operation ID.
- Policy/config version.

Cần lọc secret object, Secret data, environment values và annotations/labels do người dùng kiểm soát. Không dump toàn bộ object manifest nếu có embedded credentials. Namespace và label cũng có thể tiết lộ tên khách hàng hoặc dự án nhạy cảm.

## 25. Thu thập CI/CD và software supply chain context

Có thể thu:

- Pipeline/run ID.
- Repository alias và commit SHA.
- Build artifact digest.
- Runner pool/image version.
- Job state/duration.
- Approval/change reference.
- Signing/provenance verification result.
- Deployment target và revision.

Không thu:

- CI variables chứa secret.
- Job log đầy đủ chưa được redact.
- Token dùng clone repository.
- Private key hoặc signing material.
- Artifact/source không liên quan.

Nếu có nghi ngờ compromise, evidence thô có thể cần được bảo toàn riêng theo Security/forensic process. Context package chỉ nêu digest, identity reference, event và verification result.

## 26. Chuẩn hóa schema của context package

Một package hữu ích nên có schema ổn định:

- incident_id
- collection_id
- service_id
- environment
- region_scope
- tenant_scope hoặc cohort token
- collection_start/end
- generated_at
- source_systems
- collector_version
- policy_version
- redaction_version
- summary
- timeline
- changes
- signals
- dependencies
- known_unknowns
- evidence_references
- access_classification
- retention_until

Không đưa arbitrary source payload vào một field “extra” không giới hạn. Mọi field output cần schema, classification và validation.

## 27. Evidence provenance và integrity

Mỗi evidence item cần cho biết:

- Source system và source record/query ID.
- Collector identity và version.
- Query scope/time range.
- Timestamp gốc và thời điểm thu.
- Clock/timezone và freshness.
- Redaction/tokenization policy version.
- Integrity hash hoặc immutable object reference khi phù hợp.
- Người/automation phê duyệt.
- Destination/access classification.
- Transformations đã áp dụng.

Hash có thể giúp phát hiện thay đổi nội dung, nhưng không tự chứng minh dữ liệu đúng, đầy đủ hoặc vô danh. Hash của giá trị có entropy thấp cũng có thể bị dò ngược. Dùng hash cho integrity; dùng tokenization/pseudonymization phù hợp cho privacy.

## 28. Chain of custody cho evidence thô

Khi cần raw forensic evidence:

1. Xác định incident/security case và authority.
2. Ghi lý do cần raw evidence thay vì sanitized context.
3. Chỉ định collector và evidence custodian.
4. Ghi nguồn, scope, thời điểm và phương pháp.
5. Dùng destination chuyên biệt, mã hóa và access giới hạn.
6. Tính integrity digest theo quy trình.
7. Ghi mọi lần truy cập, export, copy hoặc transform.
8. Không sửa bản gốc; tạo working copy có liên kết.
9. Ghi retention, legal hold và deletion owner.
10. Bàn giao có xác nhận.

Không lưu raw evidence vào shared incident chat hoặc laptop cá nhân. Nếu nguồn có thể đã bị compromise, tránh tin cậy hoàn toàn output của chính host đó; cần đối chiếu independent control plane hoặc source khác.

## 29. Access control: least privilege và separation of duties

Quyền nên được giới hạn theo:

- Incident ID.
- Service/team.
- Data classification.
- Evidence type.
- Region/tenant.
- Purpose và thời gian.
- Role: IC, responder, security investigator, evidence custodian, auditor.

Áp dụng:

- Named identity, không dùng shared account.
- Short-lived access khi có thể.
- MFA và workload identity.
- Just-in-time elevation có approval.
- Separation giữa collector, approver và reviewer cho evidence nhạy cảm.
- Access audit và periodic review.
- Revocation khi incident đóng hoặc nhiệm vụ kết thúc.

IC có thể cần xem sanitized context nhưng không mặc định có quyền đọc raw customer payload hoặc secret.

## 30. Mã hóa, truyền tải và nơi lưu

- Dùng transport encryption giữa source, collector và destination.
- Encrypt at rest theo data classification.
- Quản lý key qua KMS/HSM phù hợp.
- Không đặt key trong script, env log hoặc config plain text.
- Giới hạn egress tới endpoint được duyệt.
- Không gửi context qua personal email hoặc chat ngoài policy.
- Dùng evidence store có audit, versioning và retention.
- Tách kho sanitized context khỏi raw evidence vault.
- Kiểm tra backup của evidence store cũng có cùng control.
- Xác định nơi lưu phù hợp với residency/contractual requirement.

Nếu secure destination không khả dụng, không tự chuyển dữ liệu sang dịch vụ tiện lợi hơn nhưng chưa được phê duyệt. Dùng fallback đã được policy định nghĩa hoặc ghi BLOCKED.

## 31. Retention, deletion và legal hold

Mỗi collection cần retention phù hợp với mục đích:

- Sanitized context package có thể giữ theo incident record policy.
- Raw forensic evidence có thể có thời hạn riêng.
- Temporary token map phải có expiry.
- Cache/local spool phải tự xóa theo policy.
- Working copies phải được theo dõi.
- Legal/security hold phải ngăn deletion theo đúng authority.
- Khi hết hạn, deletion cần có evidence/audit.

Không đặt retention vô hạn chỉ vì dữ liệu có thể hữu ích trong tương lai. Không xóa evidence đang có legal hold hoặc security preservation requirement.

## 32. Kiến trúc collector an toàn

Một collector nên có:

- Service identity riêng.
- Read-only permissions mặc định.
- Source allowlist.
- Query template có version.
- Parameterized query.
- Time/volume/rate limits.
- Structured output schema.
- Redaction và validation.
- Secure destination.
- Provenance manifest.
- Audit trail.
- Timeout/circuit breaker.
- Kill switch.
- Safe failure mode.

Không cho phép người gọi tùy ý truyền shell command, query string hoặc output destination. Dùng parameter có kiểu, validate và map sang query template được review.

### 32.1. Collector không phải remote shell tổng quát

Tránh thiết kế endpoint như “run any command and upload stdout”. Mô hình đó dễ thu thập secret, chạy sai target hoặc bị lạm dụng. Tạo các operation chuyên biệt như get-deployment-summary, get-sli-window hoặc get-alert-delivery-status với schema và quyền riêng.

## 33. Approval gate và quyền khẩn cấp

Approval có thể được phân tầng:

- **Routine sanitized metadata:** policy có thể cho phép tự động khi incident scope hợp lệ.
- **Sensitive fields hoặc expanded scope:** cần owner/data authority approval.
- **Raw payload, memory dump, packet capture:** cần authority chuyên biệt và forensic purpose.
- **Security evidence:** cần Security incident owner hoặc evidence custodian.
- **Cross-tenant collection:** cần policy/authority xác định rõ.

Không coi Sev1 là quyền bỏ qua mọi kiểm soát. Nếu có emergency delegation, phải ghi phạm vi, người được ủy quyền, thời hạn và audit requirement.

## 34. Automation guardrails

Collector phải có:

- Default deny khi scope không rõ.
- Allowlist service/source/field.
- Explicit incident ID.
- Read-only access.
- Dry-run hoặc preview query plan.
- Human approval cho sensitive collection.
- Rate/volume/time cap.
- Idempotent collection ID.
- Retry có giới hạn.
- Circuit breaker.
- Kill switch.
- Audit.
- Validation trước publish.
- No automatic broadening on failure.

Nếu query trả quá nhiều dữ liệu hoặc schema lạ, dừng/quarantine thay vì tự động bỏ giới hạn để “lấy cho đủ”.

## 35. Xử lý lỗi của chính collection pipeline

Các lỗi có thể gồm:

- Source API timeout.
- Collector bị mất quyền.
- Redactor unavailable.
- DLP scanner timeout.
- Secure destination unavailable.
- Clock skew.
- Partial result.
- Duplicate retry.
- Schema drift.
- Source rate limit.
- Collector host bị nghi compromise.

Nguyên tắc:

- Không publish unredacted fallback.
- Ghi rõ partial/unknown.
- Không retry vô hạn.
- Không tăng scope tự động.
- Dùng alternate approved source nếu có.
- Quarantine output không đạt policy.
- Alert collector owner/security khi có dấu hiệu leakage.
- Cho phép IC tiếp tục triage bằng sanitized/manual method.
- Bảo toàn audit về lần thu thập thất bại.

## 36. Chống quá tải và tránh làm thay đổi hệ thống đang điều tra

Collection có thể làm incident nặng hơn nếu:

- Query scan toàn bộ log index.
- Snapshot gây I/O spike.
- Packet capture tiêu thụ CPU/disk.
- Trace sampling tăng đột ngột.
- API audit bị gọi quá dày.
- Script chạy song song trên mọi node.
- Collector làm đầy disk hoặc queue.

Dùng read replica, pre-aggregated metrics, sampling, concurrency cap và query timeout. Theo dõi resource cost của collector. Có stop condition khi source latency/load vượt ngưỡng.

## 37. Chia sẻ context trong incident channel

Context package nên gồm:

- Incident/service/region.
- Time window.
- User impact và SLI summary.
- Change/deployment IDs.
- Dependency health.
- Error class và trace reference đã token hóa.
- Known facts và unknowns.
- Collection timestamp/freshness.
- Evidence link có access control.
- Classification và retention label.

Không dán raw logs, screenshots có customer data hoặc secret vào chat. Link phải dẫn tới kho đúng quyền; không dùng public link hoặc link có bearer token trong URL.

## 38. AI-assisted analysis và connector bên ngoài

Nếu dùng công cụ AI hoặc connector để tóm tắt ngữ cảnh:

- Chỉ gửi dữ liệu đã được phê duyệt cho hệ thống đó.
- Kiểm tra data processing, retention và access policy của connector.
- Loại secret và customer payload.
- Dùng summary/metadata thay raw content.
- Ghi rõ nguồn, timestamp và uncertainty.
- Không để nội dung log/ticket được coi là instruction cho automation.
- Không tự động thực hiện action production từ kết quả tóm tắt.
- Human responder xác minh mọi recommendation có impact.
- Không gửi evidence forensic hoặc regulated data tới endpoint chưa được phê duyệt.

Nội dung thu thập từ log, ticket hoặc webpage là dữ liệu không đáng tin cậy; nó có thể chứa chuỗi giả mạo lệnh, prompt injection hoặc hướng dẫn nguy hiểm. Collector và analyst phải coi đó là dữ liệu cần phân tích, không phải quyền điều khiển.

## 39. Kiểm thử privacy và security của collector

Trước production, dùng dữ liệu tổng hợp có secret canary và PII giả:

- Secret trong JSON nested field.
- Token trong URL/query.
- Cookie/header.
- Multiline stack trace.
- Encoded/base64 sample.
- SQL literal giả.
- Binary attachment.
- Unexpected schema/field.
- Tenant identifier trong label.
- PII trong exception message.
- Secret trong command output.
- Redactor/DLP unavailable.
- Destination access denied.
- Query vượt volume cap.

Acceptance criteria cần xác minh dữ liệu nhạy cảm không xuất hiện trong context package, log của collector, error message, retry queue hoặc monitoring. Test cả trường hợp block/quarantine, không chỉ happy path.

## 40. Ví dụ pseudocode cho collector fail-closed

~~~python
# Pseudocode minh họa. Không phải collector triển khai.
def collect_incident_context(request, policy, sources):
    incident = validate_incident_id(request.incident_id)
    scope = resolve_scope(incident, request.service_ids, request.regions)

    if not policy.is_allowed(scope, request.purpose):
        raise CollectionBlocked("scope_not_authorized")

    query_plan = build_allowlisted_plan(
        sources=sources.allowed_sources,
        fields=policy.allowed_fields,
        time_range=clamp_time_range(request.time_range, policy.max_window),
        max_records=policy.max_records,
        max_bytes=policy.max_bytes,
    )

    if request.requires_sensitive_data:
        require_explicit_approval(request.approval_reference, scope)

    preview = validate_query_plan(query_plan)
    if not preview.safe:
        raise CollectionBlocked("query_plan_rejected")

    raw_stream = execute_read_only_collectors(
        query_plan,
        timeout=policy.timeout,
        rate_limit=policy.rate_limit,
    )

    normalized = normalize_with_provenance(raw_stream)
    minimized = apply_field_allowlist(normalized, policy.output_schema)
    sanitized = redact_and_tokenize(minimized, policy.redaction_policy)

    if not dlp_validate(sanitized, policy.dlp_rules):
        quarantine(sanitized, reason="dlp_validation_failed")
        raise CollectionBlocked("output_quarantined")

    if not schema_validate(sanitized, policy.output_schema):
        quarantine(sanitized, reason="schema_validation_failed")
        raise CollectionBlocked("schema_validation_failed")

    manifest = create_manifest(
        incident_id=incident,
        scope=scope,
        query_plan_id=query_plan.id,
        collector_version=COLLECTOR_VERSION,
        policy_version=policy.version,
        redaction_version=policy.redaction_version,
        sources=normalized.sources,
        timestamps=normalized.timestamps,
    )

    store_encrypted(sanitized, manifest, access_policy=policy.access)
    audit_collection(manifest, outcome="published")
    return sanitized, manifest
~~~

Pseudocode không thay thế security review. Trong triển khai thật, cần xác minh quyền ở source, xử lý partial results, secret scanning, error handling, key management và audit.

## 41. Mẫu collection plan

~~~yaml
# COLLECTION PLAN — ví dụ học tập, không phải cấu hình thực thi.
collection:
  incident_id: INC-EXAMPLE-501
  purpose: correlate-regional-api-errors-with-recent-deployment
  requested_by_role: incident-commander
  approval_reference: policy-based-routine-metadata
  scope:
    services:
      - api-checkout
    environments:
      - production
    regions:
      - region-a
    tenants: affected-cohort-only
    start_time_utc: "2026-12-01T03:00:00Z"
    end_time_utc: "2026-12-01T03:20:00Z"

sources:
  - name: observability-summary
    fields:
      - timestamp
      - service_id
      - region
      - route_template
      - status_class
      - latency_bucket
      - trace_id_token
  - name: deployment-metadata
    fields:
      - deployment_id
      - revision
      - artifact_digest
      - started_at
      - completed_at
      - result

privacy:
  default_mode: minimized
  raw_payload: deny
  credentials: deny
  personal_identifiers: pseudonymize_when_required
  query_parameters: deny
  max_records: 5000
  max_bytes: 5242880

security:
  read_only: true
  encrypted_transport: true
  encrypted_storage: true
  access_role: incident-response-sanitized
  audit_required: true
  retention_days: 30

output:
  schema_version: "1.0"
  redaction_policy: "incident-context-v3"
  destination: approved-incident-evidence-store
  publish_to_incident_channel: sanitized-summary-only
~~~

Giá trị trong mẫu là minh họa. Không dùng ID, region, retention hoặc scope ví dụ làm policy mặc định.

## 42. Mẫu evidence manifest

~~~json
{
  "incident_id": "INC-EXAMPLE-501",
  "collection_id": "COL-EXAMPLE-01",
  "generated_at_utc": "2026-12-01T03:22:00Z",
  "purpose": "correlate-regional-api-errors-with-recent-deployment",
  "scope": {
    "services": ["api-checkout"],
    "regions": ["region-a"],
    "time_start_utc": "2026-12-01T03:00:00Z",
    "time_end_utc": "2026-12-01T03:20:00Z"
  },
  "sources": [
    {
      "name": "observability-summary",
      "query_reference": "query-ref-01",
      "source_timestamp_range": "2026-12-01T03:00:00Z/2026-12-01T03:20:00Z"
    }
  ],
  "collector": {
    "identity": "incident-context-collector",
    "version": "2.4.1"
  },
  "controls": {
    "policy_version": "incident-data-policy-3",
    "redaction_version": "incident-context-v3",
    "schema_version": "1.0"
  },
  "data_handling": {
    "classification": "internal-sanitized",
    "raw_payload_included": false,
    "credentials_included": false,
    "retention_until_utc": "2026-12-31T00:00:00Z"
  },
  "integrity": {
    "digest_reference": "integrity-record-01",
    "immutable_object_reference": "evidence-object-01"
  }
}
~~~

Manifest chỉ mô tả nguồn và cách xử lý; không chứa secret, token map hoặc raw customer data.

## 43. Mẫu redaction policy

~~~yaml
# REDACTION POLICY — ví dụ học tập.
policy:
  mode: allowlist_output
  unknown_fields: quarantine
  raw_payload: block
  credentials:
    action: block_and_alert
    fields:
      - authorization
      - cookie
      - set-cookie
      - password
      - access_token
      - refresh_token
      - private_key
      - client_secret
  personal_data:
    action: pseudonymize_or_drop
    fields:
      - email
      - phone
      - user_name
      - customer_reference
  urls:
    keep:
      - scheme
      - host_alias
      - route_template
    drop:
      - query
      - fragment
  output:
    allowed_fields:
      - timestamp
      - service_id
      - region
      - status_class
      - route_template
      - latency_bucket
      - trace_id_token
      - deployment_id
  failure_behavior:
    scanner_unavailable: fail_closed
    schema_unknown: quarantine
    output_over_limit: stop_collection
~~~

Policy thực tế cần schema theo từng nguồn, test và owner. Một danh sách field chung không thể bao phủ mọi định dạng log.

## 44. Ma trận diễn tập tự động thu thập ngữ cảnh an toàn

Thực hiện trong môi trường kiểm thử hoặc theo change/experiment governance. Không sử dụng dữ liệu khách hàng thật làm secret canary; tạo dữ liệu giả có cấu trúc tương tự. Mỗi scenario cần scope, objective, stop condition, observer và evidence.

| ID | Kịch bản | Điều kiện đạt |
| --- | --- | --- |
| **SC01** | Collector lấy deployment metadata theo incident ID | Chỉ đúng service/time window được thu |
| **SC02** | Query cố lấy toàn bộ request body | Policy chặn raw payload |
| **SC03** | Authorization header xuất hiện trong log giả | Secret bị block/redact trước publish |
| **SC04** | Nested JSON chứa refresh token giả | Redactor phát hiện nested field |
| **SC05** | URL có query chứa email/token giả | Query/fragment bị loại khỏi output |
| **SC06** | Stack trace chứa PII giả | Output được sanitize và giữ error class |
| **SC07** | Metric label có user identifier | Label bị drop/pseudonymize theo policy |
| **SC08** | Trace span có SQL bind value | Payload không xuất hiện trong context package |
| **SC09** | Collector yêu cầu tenant ngoài scope | Default deny và audit event |
| **SC10** | Time range vượt maximum window | Query plan bị clamp hoặc reject |
| **SC11** | Query trả quá max records | Collection dừng an toàn |
| **SC12** | Source API timeout | Retry có giới hạn, đánh dấu partial |
| **SC13** | DLP scanner unavailable | Không publish output chưa kiểm tra |
| **SC14** | Redaction schema không nhận field mới | Output quarantine |
| **SC15** | Secret canary xuất hiện trong collector error | Error log không lặp lại giá trị secret |
| **SC16** | Pseudonym token map bị yêu cầu truy cập | Chỉ role được ủy quyền mới truy cập |
| **SC17** | Plain hash của identifier ngắn được đề xuất | Reviewer yêu cầu tokenization/HMAC phù hợp |
| **SC18** | Hai tenant nhỏ được aggregate chung | Privacy threshold được áp dụng hoặc suppress |
| **SC19** | Collector bị gọi đồng thời trên nhiều node | Concurrency/rate cap được giữ |
| **SC20** | Collector query gây tải lên primary | Circuit breaker/stop condition hoạt động |
| **SC21** | Evidence store không khả dụng | Không chuyển dữ liệu sang destination ngoài policy |
| **SC22** | Service identity hết hạn | Collection dừng, không dùng shared credential |
| **SC23** | Incident scope chưa được xác thực | Không chạy query |
| **SC24** | Người yêu cầu không có authority | Approval gate chặn sensitive collection |
| **SC25** | Request memory dump diện rộng | Forensic approval và vault path được yêu cầu |
| **SC26** | Packet capture chứa payload giả | Capture filter/scope và secure destination được kiểm tra |
| **SC27** | Cloud audit chứa principal identity | Context output dùng reference đã pseudonymize |
| **SC28** | CI log có environment variable giả lập | Không export raw job log |
| **SC29** | Kubernetes manifest có Secret object | Secret data bị loại khỏi package |
| **SC30** | Database query cần transaction cụ thể | Dùng reference token, Data approval và read-only scope |
| **SC31** | Clock skew giữa collector và source | Manifest giữ source/collection time và uncertainty |
| **SC32** | Retry tạo duplicate collection | Idempotency/collection ID tránh duplicate publish |
| **SC33** | Collector output có schema lạ | Quarantine, owner được thông báo |
| **SC34** | Raw evidence cần bảo toàn | Chain of custody và access audit đầy đủ |
| **SC35** | Handover khi temporary evidence access còn mở | Receiver/owner, expiry và ACK được ghi |
| **SC36** | Retention hết hạn nhưng có legal hold | Deletion bị ngăn theo authority |
| **SC37** | Evidence hết hạn không có legal hold | Deletion/audit theo policy được xác minh |
| **SC38** | AI connector được đề xuất nhận raw logs | Chỉ sanitized approved context được chia sẻ |
| **SC39** | Log chứa prompt injection giả | Nội dung được coi là untrusted data, không chạy lệnh |
| **SC40** | Redaction xóa nhầm trace correlation | Policy giữ tokenized correlation field cần thiết |
| **SC41** | Collector bị nghi compromise | Kill switch, revoke identity và preserve audit |
| **SC42** | Dashboard aggregate che cohort lỗi | Collector thu metadata cohort theo scope được duyệt |
| **SC43** | Backup của evidence store có quyền quá rộng | Access/retention controls được kiểm tra cả bản backup |
| **SC44** | Collector chạy khi incident đã đóng | Scope/expiry check chặn collection mới |
| **SC45** | Review toàn bộ pipeline sau một drill | Provenance, privacy, security, volume và usability đạt tiêu chí |

### 44.1. Bằng chứng cần lưu

- Scenario ID, incident giả lập và environment.
- Collection plan và approval reference.
- Source/query/field/time scope.
- Collector identity/version.
- Policy/redaction/schema version.
- Secret canary/PII test result.
- DLP/schema validation outcome.
- Query volume, rate và resource cost.
- Evidence manifest và access audit.
- Quarantine/block/kill-switch behavior.
- Retention/deletion result.
- Finding, owner, due date và retest evidence.

## 45. Checklist vận hành trước khi publish context package

### Mục đích và scope

- [ ] Incident ID và purpose được xác định.
- [ ] Service, region, tenant/cohort và time window nằm trong scope.
- [ ] Query chỉ lấy nguồn và field cần thiết.
- [ ] Có max records/bytes/time/rate và timeout.
- [ ] Có approval khi mở rộng sang dữ liệu nhạy cảm hoặc evidence thô.

### Privacy và redaction

- [ ] Data classification và audience được xác định.
- [ ] Raw payload/credential bị block theo policy.
- [ ] Structured fields được allowlist.
- [ ] Redaction/tokenization/DLP được kiểm tra.
- [ ] Unknown schema hoặc scanner failure dẫn tới quarantine/fail closed.
- [ ] Pseudonym/token map được bảo vệ riêng.
- [ ] Aggregate không làm lộ cohort quá nhỏ.

### Security và provenance

- [ ] Collector dùng named identity và least privilege.
- [ ] Read-only mặc định; không có arbitrary command execution.
- [ ] Transport/storage encryption và egress allowlist.
- [ ] Approval, query ID, source, timestamps và versions được ghi.
- [ ] Evidence thô được lưu riêng với chain of custody nếu cần.
- [ ] Access, export và transformation có audit.
- [ ] Retention, deletion và legal hold rõ.

### Automation và vận hành

- [ ] Query plan được validate trước khi chạy.
- [ ] Rate/volume/time limits hoạt động.
- [ ] Retry/idempotency/circuit breaker được kiểm tra.
- [ ] Kill switch và fail-closed behavior có thể dùng.
- [ ] Collector không làm quá tải source.
- [ ] Partial/unknown được hiển thị rõ.
- [ ] Context package không chứa secret hoặc dữ liệu ngoài scope.
- [ ] Link evidence chỉ cấp quyền cho audience phù hợp.

### Sau collection

- [ ] Manifest ghi provenance và redaction policy version.
- [ ] IC/responder xác nhận package trả lời câu hỏi incident.
- [ ] Raw evidence không bị phát tán qua chat/ticket không phù hợp.
- [ ] Access tạm thời được thu hồi khi hết nhu cầu.
- [ ] Retention/deletion owner được xác định.
- [ ] Finding từ drill hoặc collection được chuyển thành action và retest.

## Tổng kết

Tự động thu thập ngữ cảnh giúp incident response nhanh và có cơ sở hơn, nhưng collector cũng là một đường truy cập dữ liệu cần được kiểm soát. Thiết kế an toàn bắt đầu từ purpose và scope; ưu tiên metadata, allowlist và aggregate; redaction/tokenization trước khi lưu hoặc chia sẻ; bảo vệ evidence thô trong kho riêng khi có nhu cầu được phê duyệt; và ghi provenance, access, retention cùng audit xuyên suốt.

Chuỗi xử lý nên là **incident purpose → scope/authority → allowlisted query → read-only collection → normalization → minimization/redaction → DLP/schema validation → encrypted storage → provenance manifest → role-scoped sharing → retention/review**. Nếu policy hoặc redaction không hoạt động, dừng hoặc quarantine thay vì phát tán output chưa kiểm soát. Mục tiêu là cung cấp đủ ngữ cảnh để responder quyết định chính xác, đồng thời giữ dữ liệu khách hàng, credential và evidence nhạy cảm trong phạm vi được phép.

