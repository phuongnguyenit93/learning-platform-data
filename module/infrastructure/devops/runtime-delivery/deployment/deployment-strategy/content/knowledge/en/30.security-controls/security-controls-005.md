# Kiểm soát dữ liệu cá nhân trong shadow traffic và công cụ phân tích

**Chương: Bảo mật và kiểm soát**

Bài học thuộc dịch vụ DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY. Khi so sánh và thực hành Recreate, Rolling Update, Blue-Green hoặc Canary trên Kubernetes/cloud, nhóm có thể sao chép một phần request production sang phiên bản Candidate để kiểm tra hành vi mà không chuyển response của Candidate cho người dùng. Cách làm này thường gọi là shadow traffic hoặc traffic mirroring. Các công cụ log, tracing, metrics và analytics cũng thu thập dữ liệu từ cùng request đó.

Request production có thể chứa tên, số điện thoại, email, địa chỉ, định danh tài khoản, nội dung trao đổi, token, cookie, dữ liệu thanh toán hoặc thông tin sức khỏe. Nếu sao chép nguyên payload sang Candidate, log collector, tracing backend hoặc analytics platform, dữ liệu cá nhân sẽ xuất hiện thêm ở nhiều hệ thống, nhiều bản sao và nhiều nhóm người có quyền truy cập. Một lần mirror có thể làm tăng đáng kể phạm vi xử lý dữ liệu dù người dùng không nhìn thấy response từ Candidate.

Mục tiêu của bài là thiết kế shadow traffic và analytics theo nguyên tắc bảo vệ dữ liệu ngay từ đầu: xác định mục đích, chỉ lấy trường cần thiết, biến đổi dữ liệu trước khi nhân bản, cô lập Candidate, chặn side effect, giới hạn người truy cập, đặt retention rõ ràng và kiểm chứng bằng policy gate. **Shadow traffic không phải lý do để sao chép toàn bộ dữ liệu production.** Chỉ dữ liệu đã được phê duyệt và giảm thiểu mới được đưa vào luồng kiểm thử.

## 1. Shadow traffic và analytics xử lý dữ liệu ở đâu?

Shadow traffic tạo một bản sao request để Candidate xử lý song song với Stable. Thông thường Stable vẫn tạo response gửi người dùng; response của Candidate bị bỏ đi. Cách triển khai có thể nằm ở gateway, reverse proxy, service mesh, application middleware hoặc nền tảng traffic replay.

Analytics có thể nhận dữ liệu từ:

- Access log ở gateway, load balancer và application.
- Application log và error report.
- Distributed trace, span attribute và baggage.
- Metrics label và event analytics.
- Profiling, crash dump và diagnostic bundle.
- Request/response capture hoặc session replay.
- Data warehouse, lakehouse, APM và observability SaaS.

Dữ liệu có thể được nhân bản nhiều lần: gateway mirror sang Candidate, Candidate ghi log, tracing SDK export span, collector gửi trace đến backend, analytics pipeline lưu event và dashboard tạo bản extract. Vì vậy, cần lập bản đồ toàn bộ data flow thay vì chỉ kiểm tra payload tại gateway.

## 2. Data flow và trust boundary

~~~mermaid
flowchart LR
    U["Production client"] --> G["Gateway / proxy"]
    G --> S["Stable service"]
    S --> R["Response to client"]
    G --> P["Privacy filter / allowlist"]
    P --> M["Shadow traffic controller"]
    M --> C["Isolated Candidate"]
    C --> X["Read-only / sandbox dependencies"]
    C --> D["Discard Candidate response"]
    S --> O["Telemetry filter"]
    C --> O
    O --> A["Logs / traces / metrics"]
    A --> T["Analytics platform"]
    P -.-> V["Policy and audit"]
    O -.-> V
~~~

Các trust boundary cần được xác định:

1. **Client → gateway:** dữ liệu người dùng và credential đi vào hệ thống.
2. **Gateway → mirror path:** bản sao request có thể rời khỏi luồng xử lý chính.
3. **Candidate → dependencies:** Candidate có thể truy cập database, queue, payment hoặc dịch vụ bên ngoài.
4. **Application → telemetry collector:** log/trace/metric có thể chứa dữ liệu nhạy cảm.
5. **Collector → analytics backend:** dữ liệu có thể được lưu, export hoặc chia sẻ với nhà cung cấp.
6. **Analytics → người dùng dashboard:** quyền truy cập có thể rộng hơn quyền truy cập production.

Đặt privacy filter càng gần nguồn dữ liệu càng tốt, trước điểm nhân bản hoặc export. Redaction ở dashboard sau khi dữ liệu đã được lưu không ngăn dữ liệu gốc xuất hiện trong collector, index, archive hoặc backup.

## 3. Lập inventory dữ liệu cá nhân và phân loại

Trước khi bật mirror hoặc analytics mới, liệt kê các trường có thể xuất hiện trong request, response, log và trace.

| Nhóm dữ liệu | Ví dụ | Xử lý mặc định |
|---|---|---|
| Định danh trực tiếp | Họ tên, email, số điện thoại, số giấy tờ | Loại bỏ hoặc token hóa nếu thực sự cần liên kết |
| Định danh trực tuyến | User ID, device ID, IP, cookie, session ID | Giảm độ chính xác, token hóa hoặc bỏ |
| Dữ liệu vị trí | Địa chỉ, tọa độ, vị trí chính xác | Chỉ giữ vùng/khu vực cần thiết |
| Nội dung người dùng | Chat, ghi chú, file, nội dung tìm kiếm | Không mirror mặc định; dùng fixture/synthetic data |
| Dữ liệu tài chính | Tài khoản, thẻ, giao dịch, số dư | Loại bỏ hoặc dùng dữ liệu sandbox |
| Dữ liệu đặc biệt nhạy cảm | Sức khỏe, sinh trắc học, thông tin riêng tư khác | Không đưa vào shadow/analytics trừ khi có phê duyệt và biện pháp chuyên biệt |
| Credential/secret | Password, bearer token, API key, cookie auth | Luôn loại bỏ; không token hóa để dùng lại |
| Dữ liệu vận hành | Route, release, region, latency, status code | Có thể giữ nếu không chứa định danh cá nhân |

Không chỉ nhìn tên field. Một trường `metadata`, `context`, `payload`, `debug` hoặc `attributes` có thể chứa nội dung tự do, email, số điện thoại hoặc token. Phải kiểm tra schema, nested object, header, query string, multipart upload và error message.

## 4. Xác định mục đích và phạm vi sử dụng

Mỗi shadow experiment cần có mục đích cụ thể, ví dụ:

- So sánh response time và error rate giữa Stable và Candidate.
- Phát hiện khác biệt schema/serialization.
- Kiểm tra tương thích API và dependency.
- Đánh giá query plan hoặc cache behavior.
- Kiểm tra logic trên một tập dữ liệu giả lập đại diện.

Không dùng dữ liệu mirror để tạo mục đích mới như quảng cáo, profiling người dùng, đánh giá nhân viên hoặc phân tích hành vi ngoài phạm vi đã phê duyệt.

Trước khi bật, ghi lại:

- Owner của experiment và service.
- Mục đích, thời gian bắt đầu/kết thúc.
- Các trường dữ liệu cần thiết và lý do.
- Nguồn dữ liệu và nhóm người dùng bị ảnh hưởng.
- Candidate, analytics destination và region lưu trữ.
- Người/role được phép truy cập.
- Retention, deletion và incident contact.
- Privacy/security approval theo policy của tổ chức.

Nếu mục đích có thể đạt được bằng synthetic data, aggregate metric hoặc schema-only test, hãy chọn phương án ít dữ liệu cá nhân hơn.

## 5. Data minimization trước khi mirror

Chỉ mirror request sau khi áp dụng allowlist field. Không copy toàn bộ header, cookie, query string và body rồi hy vọng analytics tool sẽ tự che.

Các trường thường cần loại bỏ hoặc biến đổi:

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- API key, access token, refresh token, session secret.
- Email, phone, full name, postal address.
- Query parameter chứa token hoặc thông tin cá nhân.
- Request body tự do, file upload và attachment.
- User agent hoặc IP nếu không cần cho mục đích.
- Trace baggage có định danh.
- Internal debug fields chứa raw object.

Ví dụ policy cho một request catalog:

~~~json
{
  "experiment": "catalog-shadow-2026-11",
  "allowed_headers": [
    "content-type",
    "accept-language",
    "x-request-class"
  ],
  "dropped_headers": [
    "authorization",
    "cookie",
    "set-cookie",
    "proxy-authorization"
  ],
  "allowed_body_fields": [
    "product_category",
    "sort_order",
    "page_size"
  ],
  "dropped_body_fields": [
    "email",
    "phone",
    "customer_name",
    "shipping_address",
    "payment_details"
  ],
  "response_capture": false
}
~~~

Đây là policy minh họa, không phải schema chuẩn của Envoy, Kubernetes hay một service mesh cụ thể. Cần chuyển thành policy/config được nền tảng triển khai hỗ trợ và kiểm thử bằng request có dữ liệu giả. Các header được allowlist như `x-request-class` vẫn phải được validate theo enum/giá trị cho phép; không chấp nhận nội dung tự do từ client. Với body, chỉ giữ field trong schema đã duyệt, xử lý đệ quy nested object và mặc định drop field lạ thay vì pass-through.

Nếu Candidate cần một field để thực hiện logic, cân nhắc token hóa hoặc tạo giá trị synthetic có cùng kiểu/độ dài/phân phối phù hợp. Không giữ field chỉ vì “có thể hữu ích về sau”.

## 6. Redaction, masking, tokenization và anonymization

Các kỹ thuật này không tương đương nhau:

| Kỹ thuật | Cách hoạt động | Giới hạn |
|---|---|---|
| Redaction | Xóa field hoặc thay bằng marker cố định | Mất dữ liệu field đó; cần xử lý cả nested field |
| Masking | Che một phần giá trị, ví dụ chỉ giữ vài ký tự | Phần còn lại vẫn có thể nhận diện hoặc liên kết |
| Tokenization | Thay giá trị bằng token thay thế; mapping có thể nằm trong vault | Có thể tái liên kết nếu giữ mapping hoặc token ổn định |
| Pseudonymization | Thay định danh bằng mã giả, giữ khả năng liên kết có kiểm soát | Vẫn có thể là dữ liệu cá nhân nếu có thể tái nhận diện |
| Anonymization | Biến đổi để không thể nhận diện lại bằng phương tiện hợp lý | Khó bảo đảm, nhất là khi kết hợp nhiều dataset |
| Aggregation | Chỉ xuất số liệu tổng hợp theo nhóm | Nhóm quá nhỏ hoặc chiều phân tích quá chi tiết vẫn có thể lộ |

Ví dụ che email bằng `a***@example.test` không đồng nghĩa dữ liệu đã ẩn danh. Hash SHA-256 của email hoặc số điện thoại cũng không đủ an toàn nếu không có secret key vì không gian giá trị có thể dò bằng dictionary.

Chọn kỹ thuật theo mục đích. Nếu chỉ cần latency theo route, không cần user token. Nếu cần so sánh nhiều request thuộc cùng một test subject, dùng synthetic subject ID hoặc token ngẫu nhiên theo experiment, có thời hạn và phạm vi rõ ràng.

## 7. Token hóa và pseudonymization có kiểm soát

Nếu cần liên kết một chuỗi request của cùng một subject trong experiment, dùng token được tạo bởi dịch vụ có kiểm soát hoặc HMAC với key quản lý riêng. Không dùng plain hash của email/phone.

Pseudocode:

~~~python
import hmac
import hashlib

def experiment_token(normalized_value: str, key: bytes) -> str:
    digest = hmac.new(
        key,
        normalized_value.encode("utf-8"),
        hashlib.sha256
    ).hexdigest()
    return digest[:24]
~~~

Ví dụ chỉ minh họa kỹ thuật. Key phải được lấy từ KMS/secret manager ở runtime, không hardcode trong source, image hoặc notebook. Cần cân nhắc:

- Token ổn định có thể liên kết hoạt động qua nhiều lần truy cập.
- Dùng key riêng theo experiment hoặc purpose để hạn chế liên kết chéo.
- Không dùng token làm authentication credential.
- Giới hạn người có thể truy cập mapping/re-identification vault.
- Có expiration và quy trình xóa token/mapping.
- Tránh dùng giá trị đầu vào có entropy thấp nếu thiết kế token không có key.
- Không đưa raw value vào exception, debug hoặc audit message.

Nếu không cần liên kết, dùng random token mới cho mỗi record/request. Nếu cần giữ quan hệ giữa các record, dùng synthetic mapping được tạo riêng cho dataset test.

## 8. Synthetic data và dữ liệu đại diện

Synthetic data thường là lựa chọn ưu tiên cho kiểm thử Candidate. Dữ liệu cần giữ cấu trúc và đặc tính cần thiết mà không sao chép record thật.

Có thể tạo:

- Customer ID giả.
- Email thuộc domain dành riêng cho test.
- Số điện thoại giả theo dải test được cấp.
- Địa chỉ giả hoặc khu vực tổng quát.
- Sản phẩm, đơn hàng và trạng thái nghiệp vụ mẫu.
- Payload có độ dài và encoding tương tự production.
- Phân phối giá trị và quan hệ dữ liệu gần với workload thực.

Synthetic data phải tránh vô tình tạo ra thông tin trùng với người thật hoặc gửi thông báo ra ngoài. Dùng mail sink, payment sandbox và endpoint mock. Không dùng số thẻ hoặc credential giả theo dạng có thể được hệ thống thật chấp nhận.

Nếu cần đánh giá hiệu năng với phân phối production, có thể dùng dữ liệu tổng hợp từ thống kê đã được kiểm soát: tỷ lệ field null, độ dài chuỗi, phân phối kích thước payload, tần suất route và tỷ lệ trạng thái. Tránh công bố nhóm có số lượng quá nhỏ hoặc phân phối quá chi tiết có thể tiết lộ cá nhân.

## 9. Kiểm soát request replay và side effect

Candidate shadow thường không được phép tạo side effect giống Stable. Nếu mirror một request POST, Candidate có thể lặp lại thao tác thanh toán, tạo đơn hàng, gửi email, phát webhook hoặc ghi database.

Các biện pháp:

- Chạy Candidate với database read-only hoặc database clone/sandbox.
- Tắt outbound write tới payment, email, SMS, webhook và hệ thống đối tác.
- Chặn producer publish vào production queue/topic.
- Dùng sink/mock cho external API.
- Chuyển job scheduler và cron sang disabled.
- Cấu hình dry-run cho thao tác mutation nếu ứng dụng hỗ trợ.
- Tạo idempotency namespace riêng cho experiment.
- Dùng network egress allowlist để Candidate chỉ truy cập dependency được duyệt.
- Kiểm tra cả side effect gián tiếp như trigger, CDC, event hook và stored procedure.

Không dựa vào HTTP method để quyết định request có an toàn hay không. Một GET có thể kích hoạt tracking hoặc thay đổi trạng thái trong ứng dụng thiết kế sai; một POST có thể là thao tác truy vấn. Phải đánh giá semantics của endpoint và dependency.

Nếu cần kiểm tra write path, gửi request synthetic vào sandbox có reset/cleanup. Không replay raw production write vào database production.

## 10. Response của Candidate cũng có thể chứa dữ liệu cá nhân

Dù response Candidate không gửi cho người dùng, nó vẫn có thể chứa dữ liệu cá nhân hoặc bí mật:

- Response body chứa profile, địa chỉ hoặc lịch sử giao dịch.
- Error message có SQL, path hoặc request fragment.
- Debug header chứa internal identifier.
- Trace/span ghi response preview.
- Diff tool lưu cả Stable response và Candidate response.

Mặc định không capture response body. Nếu cần so sánh:

1. Chỉ bật ở endpoint và experiment đã phê duyệt.
2. Redact cả hai response trước khi lưu.
3. Chỉ so sánh field cần thiết hoặc checksum sau chuẩn hóa.
4. Không lưu body raw trong diff artifact.
5. Giới hạn sample và retention.
6. Kiểm tra tool so sánh có tự upload dữ liệu sang SaaS hay không.

Có thể so sánh status code, response size, schema validity, latency và normalized field diff mà không lưu toàn bộ nội dung.

## 11. Bảo vệ log ứng dụng và access log

Logging nên theo allowlist. Không log toàn bộ request object, environment hoặc payload chỉ để debug shadow experiment.

Các trường thường có thể giữ:

- Timestamp đã giảm độ chính xác nếu không cần mili/microsecond.
- Service, release, route template và region.
- HTTP status, latency và retry count.
- Random request/correlation ID.
- Experiment ID và traffic cohort tổng quát.
- Error category đã chuẩn hóa.

Các trường cần loại bỏ hoặc redact:

- Authorization, Cookie và session token.
- Query string nhạy cảm.
- Request/response body.
- Email, phone, name và address.
- Database connection string.
- Raw exception chứa request payload.
- Raw IP nếu không có mục đích và policy cho phép.

Ví dụ log đã giảm thiểu:

~~~json
{
  "event": "shadow_request_completed",
  "service": "catalog-api",
  "release": "candidate-4.8.2",
  "experiment": "catalog-shadow-2026-11",
  "route": "/v1/catalog/search",
  "status": 200,
  "duration_ms": 84,
  "request_id": "req-test-8f21",
  "subject_token": "exp-7b19a0c4",
  "response_capture": false
}
~~~

Token trong ví dụ là dữ liệu giả. Nếu không cần liên kết subject, bỏ luôn `subject_token`. Log an toàn nhất là log không thu thập field nhạy cảm ngay từ đầu.

## 12. Bảo vệ distributed traces, baggage và span attributes

Tracing có thể tự động thu thập HTTP header, URL, query, exception và database statement. Kiểm tra instrumentation mặc định của SDK, agent và collector; không giả định chỉ application logger mới có thể lộ dữ liệu.

Quy tắc:

- Không đưa Authorization/Cookie vào span attribute.
- Không đưa email, phone, raw user ID hoặc token vào baggage.
- Không dùng full URL có query string làm span name.
- Dùng route template thay cho URL thực tế.
- Không ghi request/response body mặc định.
- Redact header ở SDK hoặc collector trước khi export.
- Tắt auto-capture field không cần.
- Giới hạn quyền truy cập trace và retention.
- Không dùng PII làm metric label hoặc trace index.

Baggage có thể được truyền xuyên nhiều service và nhân bản theo mỗi hop. Một field đưa vào baggage ở gateway có thể xuất hiện trong trace của hàng chục service. Chỉ truyền correlation metadata đã được phê duyệt.

## 13. Thiết kế metrics không nhận diện cá nhân

Metrics nên đo hành vi hệ thống, không theo dõi từng người dùng.

Nên dùng:

- Request count theo route template, status class và release.
- Latency histogram theo service/route.
- Error rate và retry rate theo version.
- Resource usage theo workload.
- Queue lag và processing duration.
- Shadow sample count và mirror success/failure.
- Candidate/Stable comparison theo cohort tổng quát.

Tránh:

- Email, phone, raw user ID hoặc session ID làm label.
- Full URL hoặc query string.
- Token hoặc cookie.
- Label có cardinality rất cao.
- Kết hợp nhiều dimension nhỏ đến mức một người có thể bị suy ra.

Nếu cần phân tích cohort, đặt ngưỡng kích thước nhóm tối thiểu và gộp nhóm hiếm. Không tạo dashboard lọc đến một cá nhân nếu mục đích không yêu cầu và chưa được phê duyệt.

## 14. Kiểm soát analytics platform và data pipeline

Analytics backend có thể sao chép dữ liệu sang raw landing zone, staging table, warehouse, search index, dashboard cache, export và backup.

Kiểm soát từng bước:

- Chỉ nhận schema đã được duyệt.
- Validate và redact ở ingestion edge.
- Phân vùng dữ liệu theo purpose/experiment.
- Tách raw restricted data khỏi sanitized analytics.
- Dùng RBAC/ABAC và row/column-level access khi phù hợp.
- Mã hóa khi truyền và khi lưu.
- Tắt public sharing và export mặc định.
- Audit query, download, API token và sharing action.
- Giới hạn connector/plugin có thể đọc dataset.
- Kiểm tra cache, extract, notebook và local download.
- Đặt retention riêng cho raw, sanitized và aggregate dataset.

Không xem dashboard là nơi dữ liệu đã được bảo vệ. Raw event có thể vẫn nằm trong ingestion bucket hoặc warehouse table mà dashboard đọc từ đó.

## 15. Retention, deletion và data residency

Mỗi experiment cần thời hạn lưu rõ ràng. Không giữ raw shadow payload “để sau này phân tích” nếu không có mục đích và thời hạn được phê duyệt.

Retention plan nên nêu:

- Raw request/response có được lưu không; mặc định nên tắt.
- Sanitized event giữ bao lâu.
- Trace và log retention.
- Aggregate metrics retention.
- Backup/archive retention.
- Deletion propagation tới index, cache, export và downstream copy.
- Người chịu trách nhiệm xác nhận deletion.

Nếu analytics SaaS hoặc cloud region nằm ngoài vùng dữ liệu được phép, cần kiểm tra policy về data residency, transfer và subprocessor trước khi gửi dữ liệu. Không suy luận rằng dữ liệu đã token hóa chắc chắn được miễn mọi yêu cầu bảo vệ dữ liệu.

Khi có yêu cầu xóa hoặc incident, cần truy vết dataset theo experiment ID, time range và token scope; xóa hoặc hạn chế truy cập các bản sao theo quy trình được duyệt. Backup immutable có thể không xóa từng record ngay được; phải có retention/expiry và biện pháp ngăn restore làm dữ liệu đã xóa quay lại production.

## 16. Identity, access control và separation of duties

Candidate không nên dùng cùng quyền production với Stable chỉ vì chạy cùng code.

Thiết kế quyền:

- Service account riêng cho Candidate.
- Database role read-only hoặc sandbox database.
- Không cấp quyền đọc toàn bộ customer table nếu chỉ cần catalog data.
- Không cấp quyền publish production queue.
- Không cấp quyền gọi payment/email/webhook thật.
- Analytics reader chỉ truy cập dataset sanitized.
- Raw restricted data chỉ có role chuyên biệt và phê duyệt.
- Tách người tạo experiment khỏi người cấp quyền truy cập raw data.
- Dùng short-lived identity và audit mọi truy cập.

Khi kết thúc experiment, thu hồi token, service account, temporary role và access grant. Không để Candidate deployment tồn tại lâu với quyền thử nghiệm chưa được rà soát.

## 17. Encryption và quản lý key

Mã hóa là lớp bảo vệ bổ sung; nó không thay thế minimization và access control.

Yêu cầu:

- TLS cho traffic mirror và telemetry export.
- Encryption at rest cho queue, object storage, log, trace và warehouse.
- Key riêng theo môi trường hoặc data class khi phù hợp.
- Key access qua KMS/secret manager và identity có scope nhỏ.
- Rotation và audit key usage.
- Không ghi encryption key hoặc tokenization key vào manifest/log.
- Không dùng chung key dev/staging/production nếu policy yêu cầu phân tách.
- Có kế hoạch backup/recovery key phù hợp retention.

Nếu Candidate và analytics dùng chung một key có quyền rộng, compromise Candidate có thể mở rộng ảnh hưởng sang dữ liệu analytics. Phân tách key giúp giới hạn blast radius.

## 18. DLP, schema validation và policy gate

DLP/secret scanning nên kiểm tra dữ liệu trước khi mirror và trước khi export sang analytics. Pattern scanner không thể phát hiện mọi dữ liệu cá nhân, vì vậy phải kết hợp schema allowlist, field classifier và kiểm thử.

Các gate tham khảo:

| Gate | Kiểm tra | Điều kiện PASS |
|---|---|---|
| Source schema | Field allowlist/denylist | Không có field cấm |
| Header filter | Auth/cookie/secret | Không được copy |
| Body transform | PII và nested object | Chỉ giữ field đã duyệt |
| Candidate isolation | DB, queue, egress | Không có side effect production |
| Response capture | Body capture | Tắt hoặc đã redact/phê duyệt |
| Telemetry | Log/trace/metric schema | Không có PII/secret cấm |
| Analytics destination | Region, access, retention | Khớp policy |
| DLP scan | Payload và artifact mẫu | Không có finding chưa xử lý |
| Access review | User/role/token | Đúng owner và scope |
| Deletion | TTL và downstream copies | Có bằng chứng cleanup |

Nếu gate trả về UNKNOWN, STALE hoặc INCONCLUSIVE, không coi đó là PASS. Tạm dừng mirror/export và điều tra nguồn dữ liệu hoặc policy engine.

## 19. Quan sát privacy signal trong thời gian experiment

Theo dõi cả hiệu năng và chỉ số bảo vệ dữ liệu:

- Số request được mirror và tỷ lệ bị policy filter.
- Số field bị drop/tokenize theo schema.
- DLP finding theo severity và source.
- Số event bị reject vì schema không hợp lệ.
- Candidate egress attempt bị chặn.
- Truy cập raw dataset và export event.
- Retention/deletion job success.
- Telemetry source freshness và coverage.
- Thay đổi schema ngoài allowlist.
- Experiment hết hạn nhưng còn resource/access.

Không đưa giá trị PII vào label của privacy metric. Có thể đếm theo loại field hoặc rule ID, không ghi nội dung bị phát hiện.

## 20. Xử lý khi phát hiện dữ liệu cá nhân bị lộ

Khi phát hiện raw PII trong shadow payload, log, trace hoặc analytics:

1. Tạm dừng mirror hoặc ingestion liên quan để ngăn phát tán thêm.
2. Xác định dataset, field, experiment, thời gian và destination bị ảnh hưởng.
3. Hạn chế quyền truy cập và export theo incident procedure.
4. Bảo toàn audit evidence cần thiết, tránh phát tán thêm bản sao.
5. Xác định dữ liệu đã vào index, cache, backup, notebook hoặc downstream export nào.
6. Thực hiện xóa/ẩn/rotate token theo policy và yêu cầu của incident owner.
7. Nếu credential bị lộ, revoke/rotate credential; redaction không thay thế revoke.
8. Đánh giá scope, người có thể truy cập và khả năng sử dụng dữ liệu.
9. Thông báo privacy/security/legal owner theo quy trình nội bộ.
10. Khắc phục filter/policy, thêm regression test và chỉ bật lại sau approval.

Không xóa log audit phục vụ điều tra. Phân biệt bản dữ liệu bị lộ cần hạn chế/xóa với audit metadata cần giữ theo retention policy. Ghi nhận quyết định và người phê duyệt.

## 21. Runbook bật shadow traffic an toàn

**Bước 1 – Phê duyệt experiment**

- Ghi mục đích, owner, service, Candidate và thời hạn.
- Liệt kê field cần dùng và data class.
- Chọn synthetic data nếu đáp ứng mục đích.
- Xác nhận privacy/security review và destination.

**Bước 2 – Chuẩn bị filter**

- Cấu hình allowlist header/body.
- Loại bỏ Authorization, Cookie, token và PII không cần.
- Token hóa field chỉ khi cần liên kết.
- Tắt response body capture mặc định.
- Kiểm thử bằng fixture chứa dữ liệu giả.

**Bước 3 – Cô lập Candidate**

- Dùng service account riêng.
- Database read-only hoặc sandbox.
- Chặn production queue publish và external side effect.
- Dùng egress allowlist, mock và sink.
- Tắt scheduler/worker nếu chưa được thiết kế cho shadow.

**Bước 4 – Kiểm soát analytics**

- Chọn dataset/region đã duyệt.
- Kiểm tra RBAC, encryption và retention.
- Bật schema validation và DLP.
- Kiểm tra log/trace/metric auto-capture.
- Tắt public share và export không cần thiết.

**Bước 5 – Chạy canary shadow**

- Bắt đầu với sample nhỏ.
- Xác minh số request mirror và filter count.
- Kiểm tra Candidate không tạo write/side effect production.
- Kiểm tra analytics chỉ nhận field đã duyệt.
- Theo dõi resource, latency và privacy signals.

**Bước 6 – Mở rộng hoặc dừng**

- Chỉ tăng sample khi tất cả privacy/security gate PASS.
- Dừng ngay khi phát hiện PII/secret ngoài allowlist hoặc egress bất thường.
- Nếu telemetry stale, giữ ở trạng thái hold.
- Ghi quyết định và người chịu trách nhiệm.

**Bước 7 – Kết thúc experiment**

- Tắt mirror và xác minh không còn request mới.
- Thu hồi identity/token tạm.
- Xóa dataset/raw sample theo retention plan.
- Xác minh downstream index, cache, export và backup handling.
- Lưu aggregate result và audit evidence đã được duyệt.

## 22. Bài thực hành: xây dựng shadow pipeline không chứa PII

Thực hiện trong lab/staging với request fixture giả, Candidate cô lập và analytics sandbox.

**Bước 1 – Tạo fixture**

- Tạo request mẫu có email, phone, user ID, cookie và Authorization giả.
- Tạo payload có nested object và free-text field.
- Đánh dấu field được phép và bị cấm.

**Bước 2 – Thiết kế filter**

- Xây dựng allowlist cho header và body.
- Redact hoặc token hóa field cần thiết.
- Kiểm tra query string, multipart và exception path.
- Xác nhận không có raw credential trong output.

**Bước 3 – Chạy shadow request**

- Gửi fixture qua Stable.
- Mirror bản đã lọc sang Candidate.
- Xác minh Stable response không bị ảnh hưởng.
- Xác minh Candidate response bị discard.
- Xác minh Candidate không ghi production DB/queue hoặc gọi external side effect.

**Bước 4 – Kiểm tra analytics**

- Thu log/trace/metric từ cả hai version.
- Kiểm tra span attributes, baggage, URL và labels.
- Chạy DLP/schema scan trên dữ liệu export.
- Xác nhận chỉ có route/release/latency/status và token giả đã duyệt.

**Bước 5 – Thử policy failure**

- Cố ý thêm field PII ngoài allowlist.
- Xác minh request bị drop/reject hoặc field bị redact trước mirror.
- Làm telemetry source stale và xác minh gate không PASS.
- Tạo egress attempt tới endpoint không được phép và xác minh bị chặn.

**Bước 6 – Retention và deletion**

- Ghi thời điểm ingest và TTL.
- Chạy deletion workflow trong sandbox.
- Kiểm tra raw event, index, cache và export đã được xử lý.
- Xác nhận audit metadata cần giữ vẫn còn theo policy.

**Bước 7 – Đối chiếu**

- So sánh số request Stable, mirrored, filtered và Candidate processed.
- Xác minh không có side effect hoặc dữ liệu thật.
- Ghi DLP result, access audit và privacy gate.
- Đưa ra kết luận PASS/FAIL/INCONCLUSIVE.

### Phiếu ghi nhận

| Nội dung | Kết quả cần ghi |
|---|---|
| Experiment | ID, owner, mục đích, thời hạn |
| Data inventory | Field, classification và lý do cần |
| Filter | Header/body allowlist, redaction/tokenization |
| Shadow | Sample rate, mirrored count, Candidate result |
| Side effects | DB, queue, payment, email, webhook và egress |
| Telemetry | Log, trace, baggage, metric labels |
| Analytics | Destination, region, RBAC, encryption |
| DLP | Rule, finding, severity và disposition |
| Retention | TTL, deletion scope và downstream copies |
| Access | Role, export, audit và approval |
| Result | PASS / FAIL / INCONCLUSIVE và action item |

## 23. Tiêu chí hoàn thành

Một shadow traffic/analytics pipeline đạt yêu cầu khi nhóm vận hành chứng minh được:

- Mục đích, owner, scope, thời hạn và destination của experiment đã được xác định.
- Data flow và trust boundary từ gateway đến Candidate và analytics đã được lập bản đồ.
- Field được phân loại; dữ liệu cá nhân chỉ được dùng khi có nhu cầu và phê duyệt phù hợp.
- Request được allowlist/minimize trước khi nhân bản.
- Authorization, cookie, token, secret và PII không cần thiết bị loại bỏ.
- Redaction, masking, tokenization, pseudonymization và anonymization được phân biệt đúng.
- Synthetic data được ưu tiên khi có thể.
- Candidate được cô lập bằng identity, database, queue và network policy phù hợp.
- Side effect production bị chặn; response Candidate không được gửi cho người dùng.
- Log, trace, baggage, metric và analytics event không thu thập field ngoài policy.
- Analytics destination có access control, encryption, residency và retention rõ ràng.
- DLP/schema gate có thể chặn hoặc hold dữ liệu không hợp lệ.
- Telemetry UNKNOWN/STALE không được coi là PASS.
- Có quy trình incident, deletion và audit evidence.
- Experiment kết thúc sẽ tắt mirror, thu hồi quyền và xử lý downstream copies.

Shadow traffic hữu ích để quan sát Candidate bằng workload gần thực tế, nhưng mỗi bản sao request tạo thêm một nơi có thể xử lý dữ liệu cá nhân. Khi nhóm giảm thiểu dữ liệu trước mirror, cô lập Candidate, loại side effect và chỉ export telemetry đã được duyệt, có thể kiểm tra release behavior mà không mở rộng không cần thiết phạm vi dữ liệu. Privacy control phải được kiểm chứng xuyên suốt gateway, application, collector và analytics backend, không chỉ ở dashboard cuối cùng.
