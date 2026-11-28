# Log có cấu trúc với giới hạn dữ liệu nhạy cảm và kích thước ghi nhận

Một tích hợp đặt hàng nhận phản ánh: “Đối tác gửi `POST /v1/orders` lúc 09:14, nhận `503` rồi thử lại; hệ thống nói đã có đơn nhưng phía đối tác không thấy phản hồi.” Nhóm vận hành cần tìm **request nào**, **đã đi qua gateway và service nào**, **lỗi thuộc loại nào**, **đã commit hay chưa**, và **có thể retry an toàn không**. Nếu log chỉ có dòng `"Something went wrong"`, họ không thể đối chiếu. Nhưng nếu để giải quyết sự cố mà ghi nguyên `Authorization`, tên khách hàng, địa chỉ, body và token, hệ thống quan sát lại trở thành một nguồn rò rỉ dữ liệu.

Giải pháp không phải “ghi càng nhiều càng tốt”, mà là **log có cấu trúc, đủ ngữ cảnh để vận hành, có giới hạn rõ đối với dữ liệu nhạy cảm và kích thước ghi nhận**. Một bản ghi tốt giúp truy vết sự kiện bằng những trường định nghĩa ổn định mà không phụ thuộc vào câu chữ; một pipeline tốt giới hạn dữ liệu được tạo, lưu, tìm kiếm và truy cập.

Bài thuộc chương **Khả năng quan sát và vận hành API**, trong module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu của module là xây nền tảng API như hợp đồng giao tiếp giữa hệ thống — từ request–response, dữ liệu và HTTP đến lỗi, phiên bản, tương thích, bảo mật, độ tin cậy và hiệu năng. Theo tinh thần đó, **log cũng là một hợp đồng vận hành**: producer log phát ra các field với ngữ nghĩa nhất quán; backend quan sát lập chỉ mục/lưu trữ; người trực sự cố tra cứu được mà không phải xem payload nhạy cảm.

Các endpoint, ID, giới hạn byte, ngân sách lưu trữ, tỷ lệ sampling và thời gian lưu trong bài đều là **ví dụ minh họa**, không phải mặc định bảo mật hoặc yêu cầu pháp lý cho mọi hệ thống. Phải điều chỉnh theo độ nhạy dữ liệu, lưu lượng, quy định và SLO thực tế.

> **Nguyên tắc trung tâm:** Chỉ ghi **thông tin cần thiết để chẩn đoán và kiểm toán theo mục đích được phép**; biểu diễn chúng bằng **key/value có schema**, tránh ghi nội dung do caller tự cung cấp, đặt **ngân sách kích thước từ trước khi phát log**, và xác minh log không làm lộ dữ liệu khi request, exception hoặc hệ thống phụ trợ bất thường.

## 1. Vì sao log tự do gây khó tìm kiếm và rủi ro bảo mật?

Ba cách ghi cùng một request:

```text
2026-11-27 09:14:04 failed!
POST orders failed for customer Nguyễn An: invalid key sk_live_...
{"time":"09:14:04","type":"order-error","message":"HTTP 503"}
```

Những dòng này thiếu hoặc sai những điều quan trọng:

- Không có mã liên kết giữa gateway, order service và dependency.
- Không rõ lỗi `503` phát sinh **trước hay sau khi commit**.
- Không có tên operation hoặc mã lỗi ổn định để lọc.
- Dòng thứ hai chứa **tên khách hàng và credential**.
- Dòng thứ ba có chút cấu trúc nhưng vẫn thiếu `trace_id`, duration và deployment version.
- Thời gian `09:14:04` thiếu timezone, khó so với log từ vùng khác.

Một bản ghi phù hợp hơn:

```json
{
  "timestamp": "2026-11-27T02:14:04.220Z",
  "severity": "ERROR",
  "event_name": "http.server.request.completed",
  "schema_version": 1,
  "service": "orders-api",
  "environment": "production",
  "service_version": "2026.11.27.2",
  "operation": "createOrder",
  "http_method": "POST",
  "http_route": "/v1/orders",
  "http_status": 503,
  "duration_ms": 842,
  "trace_id": "9f0a4e9c5d6e7b8a0011223344556677",
  "span_id": "b6d09f24a8e312cd",
  "request_id": "req_73fa4e20",
  "error_code": "INVENTORY_TIMEOUT",
  "retryable": true,
  "outcome": "unknown"
}
```

Đây là **một JSON object trên một dòng trong hệ thống logging thực tế** (ở đây xuống dòng cho dễ đọc). Trường `outcome="unknown"` mô tả **server chưa xác minh được kết quả nghiệp vụ** — không phải cam kết chắc chắn “chưa tạo đơn”; consumer cần đối soát/idempotency theo contract. Không ghi `Idempotency-Key` thô để tìm giao dịch nếu key đó có thể là dữ liệu nhạy cảm; có thể dùng operation ID nội bộ hoặc mã tương quan an toàn được thiết kế riêng.

### 1.1. Kết cấu bản ghi mang lại điều gì?

| Cần làm | Log tự do | Log cấu trúc |
| --- | --- | --- |
| Lọc request lỗi `5xx` | Tìm chuỗi mơ hồ | `http_status >= 500` theo numeric field |
| Gom theo operation | Tách message bằng regex | `operation=createOrder` |
| Đối chiếu service | Phải đoán từ câu chữ | `trace_id`/`request_id` ổn định |
| Xem thay đổi sau deploy | Khó biết release nào | `service_version` |
| Giới hạn dữ liệu | Dễ chèn bất kỳ message | Allowlist field và schema validation |
| Đo khối lượng log | Kích thước không dự đoán | Max bytes/event, sampling, retention |
| Đổi ngôn ngữ thông báo | Vỡ regex dashboard | Query theo `event_name` và `error_code` |

**Log có cấu trúc không nhất thiết là JSON.** Nhiều hệ thống dùng protobuf hoặc định dạng có typed attributes. Bài chọn JSON/JSON Lines vì dễ học và tích hợp. Giá trị đến từ **schema có ý nghĩa rõ**, không chỉ việc có cặp dấu ngoặc nhọn.

## 2. Log, metric, trace và audit khác nhau nhưng bổ sung cho nhau

| Tín hiệu | Trả lời câu hỏi | Ví dụ | Tránh nhầm |
| --- | --- | --- | --- |
| **Log** | Điều gì đã xảy ra ở một điểm xử lý? | `order.create.failed`, error code, trace ID | Không nên biến mọi field thành metric label |
| **Metric** | Tỷ lệ, xu hướng, độ trễ đang ra sao? | RPS, `5xx` rate, p95 latency | Không cần ID đơn hàng làm label |
| **Trace** | Request đi qua thành phần nào, tốn thời gian ở đâu? | Gateway → Orders → Inventory | Trace có thể được sampled; không luôn có mọi request |
| **Audit event** | Ai đã thực hiện hành động nào, đối tượng nào, để truy trách nhiệm? | Đổi quyền, xóa key, hoàn tiền | Có yêu cầu integrity, quyền xem và retention riêng |

Ví dụ một sự cố:

1. Metric báo tỷ lệ `5xx` tăng ở `createOrder`.
2. Trace cho biết dependency inventory phản hồi chậm.
3. Log của request cụ thể ghi `error_code=INVENTORY_TIMEOUT` và `trace_id` liên quan.
4. Nếu đã có thao tác thay đổi quyền hoặc tạo đơn, **audit stream** phù hợp ghi hành động đã hoàn tất theo chính sách.

Không sử dụng **application log best-effort** làm chứng cứ audit bắt buộc khi log có thể bị sampling, drop hoặc chỉnh sửa mà không có bảo đảm. Ngược lại, không lưu mọi body HTTP vào audit để “bảo đảm đầy đủ”.

### 2.1. Năm câu hỏi log request completion nên giúp trả lời

1. **Ở đâu?** `service`, `environment`, `region`, `service_version`.
2. **Operation nào?** `http_route` dạng template, `operation`, `http_method`.
3. **Kết quả nào?** `http_status`, `error_code`, `outcome`.
4. **Tốn bao lâu?** `duration_ms`, tùy trường hợp có `dependency_name` và `dependency_duration_ms`.
5. **Liên kết bằng gì?** `trace_id`, `span_id`, `request_id` đã được kiểm tra.

Nếu các câu hỏi có thể trả lời mà **không chứa body, token, query chứa PII**, dữ liệu tối thiểu đang gần đúng mức cần thiết.

## 3. Thiết kế log event như một hợp đồng schema

Log tự do khiến mỗi team tự đặt `time`, `ts`, `timestamp`, hoặc `level`/`severity`, dẫn đến dashboard thiếu dữ liệu. Đặt một hợp đồng chung ở **điểm tạo log** và có phiên bản schema.

### 3.1. Một nhóm field bắt buộc đề xuất

| Field | Kiểu | Ý nghĩa và quy tắc |
| --- | --- | --- |
| `timestamp` | string RFC 3339 | Thời điểm sự kiện theo UTC, có offset rõ |
| `severity` | enum string | `DEBUG`, `INFO`, `WARN`, `ERROR` hoặc policy tương đương |
| `event_name` | string enum/catalog | Tên event có nghĩa ổn định như `http.server.request.completed` |
| `schema_version` | integer | Version schema log, độc lập API version |
| `service` | string | Tên service phát log, không do caller tự nhận |
| `environment` | string | production/staging/test, lấy từ deployment config |
| `operation` | string | OperationId ổn định, không phải raw URI |
| `http_status` | integer, nếu có HTTP | Status thực tế |
| `duration_ms` | number, nếu có timing | Thời gian wall-clock quan sát |
| `trace_id` | string, nếu có | Mã tương quan tracing hợp lệ |
| `error_code` | string, khi lỗi | Mã lỗi ổn định, không phải exception message |

Đây là **schema cho request completion**, không bắt buộc mọi log của worker/cron có `http_status`. Cần **event-specific schemas**: log task queue có `job_type`, `attempt`, `queue_latency_ms`; audit có actor/action/target theo policy riêng.

### 3.2. Tên event là danh mục, không phải câu văn

Đề xuất tên:

```text
http.server.request.completed
http.server.request.rejected
dependency.call.failed
job.execution.completed
job.execution.failed
security.authentication.failed
security.authorization.denied
configuration.rollout.changed
```

Thay vì:

```text
User Nguyen An tried order ord_1042 and failed!
Could not fetch /v1/orders/ord_1042?email=...
```

Tạo event name động từ ID người dùng/đường dẫn sẽ khiến số lượng giá trị bùng nổ, khó aggregate và thường **vô tình lộ dữ liệu**. Tên event phải do source code chọn từ tập định nghĩa, **không được ghép input người dùng vào event name**.

### 3.3. Severity có ý nghĩa vận hành

| Mức | Gợi ý sử dụng | Tránh |
| --- | --- | --- |
| DEBUG | Thông tin chẩn đoán chi tiết trong môi trường/phiên được kiểm soát | Bật toàn cục và ghi payload thô |
| INFO | Hoàn tất thao tác, trạng thái thường lệ có ích | Ghi mỗi bước lặp trong hot loop |
| WARN | Tình huống bất thường đã xử lý, sắp chạm hạn mức | Gọi mọi `4xx` là lỗi hệ thống |
| ERROR | Request/job không hoàn tất theo kỳ vọng, dependency lỗi | Ghi cùng exception ở mọi layer 5 lần |

Một `404` khi client yêu cầu ID không tồn tại có thể là **INFO** hoặc một thống kê bình thường, tùy SLO và threat model; không phải mọi status 4xx cần ERROR. Ngược lại, truy cập cross-tenant bị từ chối có thể cần một **security event** có kiểm soát, không ghi thông tin resource nhạy cảm.

### 3.4. Chọn kiểu field nhất quán

Không lúc thì `duration_ms="50"` dạng string, lúc thì `duration_ms=50` dạng number. Không dùng `http_status="OK"` rồi dashboard phải parse. Đối với dữ liệu không có giá trị:

- Có thể **omit** field optional thay vì gửi `""` hoặc `"unknown"` tùy schema.
- Nếu `outcome` thực sự có trạng thái chưa biết, dùng enum `"unknown"` được định nghĩa, không mặc định thành `"failed"`.
- Không ghi `NaN`/`Infinity` vào JSON; convert thành null/omit với lý do được công bố.
- Không đưa object exception/native request vào field vì serializer có thể vô tình mở toàn bộ dữ liệu.

## 4. Quyết định log tại điểm nào trong vòng đời HTTP

Với mỗi request, thông thường nên có một **request completion event** để đối chiếu latency/status, thay vì 10 dòng “starting/entering/finished” từ nhiều layer.

```mermaid
sequenceDiagram
    autonumber
    participant C as Consumer
    participant G as Gateway
    participant O as Orders API
    participant D as Inventory
    participant L as Log pipeline
    C->>G: POST /v1/orders + trace context
    G->>G: Xác minh/khởi tạo request correlation
    G->>O: Forward context đã kiểm tra
    O->>D: Kiểm tra tồn kho, có span riêng
    D-->>O: Dependency outcome
    O-->>G: HTTP 201/4xx/5xx
    G-->>C: HTTP response + request ID theo policy
    O-->>L: Structured completion event
    G-->>L: Gateway completion event (khác service/span)
```

Đây là hai nguồn log khác nhau, **không phải hai record duplicate theo cùng event ID**: gateway quan sát latency end-to-end ở ingress, service quan sát latency ứng dụng. Khi tính request count, phải chọn một nguồn đại diện hoặc phân tách `service` để tránh đếm hai lần.

### 4.1. Các điểm có thể tạo log

| Điểm | Ví dụ sự kiện | Điều phải tránh |
| --- | --- | --- |
| HTTP ingress | Một completion event/status/latency/route | Log full headers/query/body |
| Authentication middleware | `security.authentication.failed` với reason code | Log token/secret/cookie |
| Authorization | `security.authorization.denied` | Log thông tin đối tượng ngoài quyền hoặc ID nhạy cảm |
| Business operation | `order.create.completed` với outcome và operation ID nội bộ | Log tên/địa chỉ khách hàng |
| Dependency | `dependency.call.failed` với dependency name/code/timing | Log nguyên upstream URL có secret |
| Background job | `job.execution.failed`, attempt, job type | Log queue message toàn bộ |
| Configuration | `configuration.rollout.changed` | Log secret mới trong config diff |

Nếu một request lỗi ở dependency, có thể có **dependency event** và **request completion event**, nhưng cần xác định trách nhiệm: tránh catch exception rồi gọi `logger.error(exception)` tại controller, service, repository, retry middleware — mỗi nơi có thể lặp cùng stack trace và tăng log volume gấp nhiều lần.

### 4.2. Không để log thay đổi đường thành công

Một request tạo đơn đã commit không nên tự chuyển sang `500` **chỉ vì best-effort application logger gửi lỗi**. Nhưng nếu một hành động bắt buộc phải có **audit event bền vững** trước commit theo compliance, luồng ấy cần mô hình riêng với transaction/outbox; không được dùng application log best-effort rồi tuyên bố có bảo đảm audit.

Tách *critical business/audit consistency* khỏi *diagnostic log delivery* để có chính sách lỗi rõ.

## 5. Phân loại dữ liệu trước khi quyết định ghi

Để có log “an toàn”, trước hết phải biết trường nào **có thể gây rủi ro nếu xuất hiện trong log**. Một log store thường có nhiều người đọc hơn database nghiệp vụ và được chuyển qua collector, indexer, alert system, export, thậm chí ticket/chat.

### 5.1. Bảng dữ liệu cho API tích hợp

| Nhóm dữ liệu | Ví dụ | Chính sách logging nên áp dụng |
| --- | --- | --- |
| Credential và secret | Bearer token, refresh token, API key, password, private key, session cookie, HMAC secret | **Không ghi giá trị**; kể cả khi request lỗi |
| Dữ liệu định danh cá nhân (PII) | Tên, email, điện thoại, địa chỉ, số giấy tờ | **Không ghi mặc định**; dùng dữ liệu tổng hợp hoặc mã giả có mục đích nếu được phê duyệt |
| Dữ liệu tài chính/nhạy cảm | Số thẻ, tài khoản, payment details, nội dung hóa đơn | Không ghi raw payload; chỉ record event code/outcome và ID nội bộ được phê duyệt |
| Dữ liệu nghiệp vụ bí mật | Giá mua, hợp đồng đối tác, nội dung webhook, tenant resource | Chỉ ghi thông tin tối thiểu theo quyền/retention |
| Metadata do caller kiểm soát | Raw URL, query, header, User-Agent, error string, uploaded filename | **Không tin cậy**; chọn lọc và chuẩn hóa |
| Thông tin vận hành tương đối an toàn | Service, route template, status, duration, deployment version, error code | Ghi theo allowlist và giới hạn kích thước |
| Mã liên kết | Trace ID, request ID, correlation ID | Ghi khi đã validate/normalize; giới hạn độ dài |
| Ngữ cảnh kỹ thuật có thể nhạy cảm | Stack trace, SQL, internal URL/hostname, SDK error | Hạn chế theo môi trường, access và retention; không đưa raw exception vào log mặc định |

Chính sách thực tế cần **data classification** của tổ chức và mục đích xử lý. Ví dụ một `orderId` có thể không được xem là PII khi đứng riêng, nhưng khi có quyền tra cứu hoặc ghép với dữ liệu khác, nó vẫn là **định danh có rủi ro**. Không có danh sách “an toàn tuyệt đối” áp dụng mọi ngữ cảnh.

### 5.2. Những nơi thông tin nhạy cảm thường xuất hiện bất ngờ

- `Authorization: Bearer ...`, `Proxy-Authorization`.
- `Cookie`, `Set-Cookie`, header API key tùy biến.
- Query parameter `access_token`, `api_key`, `password`, `email`, `code`, `signature`.
- URI chứa token ký số hoặc thông tin nhạy cảm như presigned upload/download URL.
- Request/response body JSON, multipart form, GraphQL variables, webhook payload.
- Exception message có chứa câu SQL, parameter values hoặc upstream response body.
- Đoạn stack trace/log của HTTP library vô tình chụp toàn bộ request config.
- Thông tin trong `User-Agent`, `Referer`/`Referrer` hoặc custom request headers.
- Field `error.detail` do upstream gửi lại và được relay.

**Không chỉ scrub một trường `password` trong JSON body.** Credential có thể nằm trong URL, header, nested object, query, diagnostics hoặc string do thư viện phát sinh.

### 5.3. Vì sao mã hóa log storage chưa đủ?

Mã hóa khi truyền/lưu và phân quyền truy cập là các lớp quan trọng, nhưng **không xóa vấn đề thu thập thừa**. Một access token được lưu có mã hóa vẫn có thể bị người đọc log hợp pháp nhưng không có quyền với secret nhìn thấy. Một snapshot/export sang công cụ báo cáo có thể mở rộng bề mặt rò rỉ.

**Ưu tiên không tạo dữ liệu nhạy cảm trong log ngay từ đầu.** Redaction, encryption, retention và audit access là **defense in depth**, không phải lý do thu thập toàn bộ request.

## 6. Allowlist-first: lựa chọn trường an toàn trước khi serialize

Hai chiến lược thường được nhắc tới:

1. **Denylist/blacklist**: log toàn bộ object rồi xóa `password`, `token` và vài tên đã biết.
2. **Allowlist**: chỉ xây một object log mới với các trường cần thiết và đã kiểm soát kiểu/giới hạn.

Đối với API, **allowlist-first thường dễ kiểm chứng hơn**. Denylist không theo kịp nested secret, custom header, exception objects và field mới được thêm vào request.

### 6.1. Không ghi nguyên request/response

Không nên:

```typescript
// Không làm: body/header có thể chứa token, PII và dữ liệu thanh toán.
logger.info({ request, response }, "request completed");
logger.error({ err, requestBody: request.body }, "request failed");
```

Thay bằng:

```typescript
logger.info({
  event_name: "http.server.request.completed",
  operation: "createOrder",
  http_method: "POST",
  http_route: "/v1/orders",
  http_status: 201,
  duration_ms: 72,
  trace_id: validatedTraceId,
  request_id: serverRequestId
});
```

Ở đây `validatedTraceId` là ID đã qua kiểm tra, không phải header bất kỳ được chép thẳng. `operation`/`http_route` nên lấy từ route đã **match trong router**; không lấy raw path chứa ID hoặc email.

### 6.2. Dữ liệu hợp lệ với business API không tự hợp lệ để log

Request có thể chứa `customerName` hợp schema, nhưng **không có lý do** để ghi tên khách hàng trong completion event. Có thể dùng:

```json
{
  "event_name": "order.create.completed",
  "operation": "createOrder",
  "result": "created",
  "items_count": 2,
  "duration_ms": 72,
  "request_id": "req_73fa4e20"
}
```

Thậm chí `items_count` phải có giới hạn/kiểu rõ và có nhu cầu vận hành. Những thông tin như mã SKU, tổng tiền hay số điện thoại **không tự được đưa vào log** chỉ vì serializer đã có sẵn.

### 6.3. Trường dữ liệu nhạy cảm được phép có ngoại lệ?

Một trường thực sự cần cho điều tra gian lận/audit có thể được phê duyệt ở **một luồng có mục đích, access và retention riêng**. Khi đó cần:

- Lý do thu thập, chủ sở hữu và ai được đọc.
- Định nghĩa trường/chế độ pseudonymization hoặc encryption nếu áp dụng.
- Thời hạn giữ và yêu cầu xóa theo chính sách.
- Cảnh báo truy cập bất thường và evidence of access.
- Giới hạn để không bị sao chép sang hệ thống analytics rộng quyền.

Không nên gọi ngoại lệ này là “bật log debug full body trong một tuần” rồi để lại mặc định mãi mãi.

### 6.4. Redaction vẫn cần làm ở nhiều lớp

Pipeline an toàn hơn:

```text
Application: tạo event bằng allowlist và type validation
  -> Logger SDK: kiểm field/size, sanitize nội dung dynamic nếu có
  -> Collector: áp policy lọc thêm credential/PII
  -> Index/storage: retention và access control
  -> Export/alert/dashboard: projection/redaction theo người nhận
```

Collector-side scrubber **không phải tuyến phòng thủ chính**: nếu secret đã được gửi ra stdout, socket, sidecar hoặc network queue trước khi scrub, nó đã đi qua những nơi khác. Cần ngăn ở **nguồn phát** rồi dùng scrubber cuối dòng để giảm rủi ro.

## 7. Pseudonymization, masking và hashing: không nhầm với ẩn danh

Khi muốn phân tích “cùng một caller tạo nhiều lỗi” nhưng không ghi email/ID người dùng:

- **Aggregation**: chỉ ghi số lượng theo nhóm đã được phê duyệt, không ID.
- **Ephemeral correlation ID**: một request ID ngẫu nhiên, không liên kết vĩnh viễn với người.
- **Pseudonymous identifier**: một mã suy từ định danh gốc theo quy tắc có khóa, dùng đúng mục đích.

### 7.1. Vì sao `SHA256(email)` chưa đủ?

Email, số điện thoại và nhiều ID có **không gian giá trị dễ đoán**. Hash không khóa có thể bị dò bằng dictionary/rainbow table; mã hash vẫn có thể liên kết nhiều sự kiện và suy ngược đối tượng.

Nếu thực sự cần mã ổn định trong một phạm vi:

```text
log_subject_ref = HMAC-SHA256(secret_key, tenant_scope || canonical_user_id)
```

Đây là **mô hình minh họa**, không phải yêu cầu phải log user ID. Key phải được quản lý như secret, phân quyền, xoay và có chính sách liên kết giữa các kỳ. Cần giới hạn trường đầu vào, domain separation, canonicalization và tránh ghi lại `canonical_user_id` ở nơi khác.

**HMAC không biến dữ liệu thành “không còn cá nhân”.** Pseudonymous IDs vẫn có thể là dữ liệu cần được bảo vệ vì người có khóa/dữ liệu phụ có thể liên kết trở lại; thời gian giữ, quyền xem và mục đích vẫn áp dụng.

### 7.2. Masking khi nào có ích?

Ghi `email=***@example.com` hoặc `phone=******1234` có thể vẫn cho phép suy danh tính khi kết hợp với thời gian/tenant/địa điểm. Không nên mặc định “chỉ giữ bốn ký tự cuối” là an toàn. Với token/key, **không ghi một đoạn tùy ý** nếu việc lộ prefix/suffix không có nhu cầu vận hành và chính sách rõ.

Nếu đội hỗ trợ cần tra cứu một giao dịch, tốt hơn có **mã nội bộ an toàn và công cụ truy vấn phân quyền** thay vì log một phần thông tin người dùng trên mọi request.

## 8. Correlation IDs và tracing context: hữu ích nhưng không tin đầu vào

Một request qua nhiều service thường có:

- `trace_id`: liên kết các spans trong một distributed trace.
- `span_id`: xác định một span.
- `request_id`: ID request ở biên hoặc do service tạo.
- `correlation_id`: khái niệm liên kết workflow qua nhiều bước; có thể khác request ID.

Không bắt buộc mọi hệ thống dùng cả bốn. Quan trọng là **quy tắc tạo, truyền, xác thực, độ dài và phạm vi sử dụng** phải được công bố.

### 8.1. Trace context

W3C Trace Context định nghĩa `traceparent` gồm version, trace ID, parent ID và trace flags ở định dạng xác định. Ví dụ:

```http
traceparent: 00-9f0a4e9c5d6e7b8a0011223344556677-b6d09f24a8e312cd-01
```

Khi nhận từ Internet:

- Parse và validate độ dài/hex/format, không chép raw header vào log.
- Kiểm ID đặc biệt không hợp lệ theo đặc tả, ví dụ all-zero IDs.
- Áp dụng trust boundary/sampling policy; caller có thể chủ động gửi trace ID.
- Giới hạn `tracestate`/`baggage` và **không đưa PII vào baggage**.
- Tùy nhu cầu, gateway tạo trace mới hoặc tiếp tục trace hợp lệ; tránh để bên ngoài ép logging/sampling theo ý muốn.

Trace ID **không phải credential và không cấp quyền**, nhưng vẫn là định danh liên kết nên có retention/access policy thích hợp.

### 8.2. `X-Request-Id` do client gửi

Nếu gateway chấp nhận `X-Request-Id` từ caller, một attacker có thể gửi giá trị dài hàng MB, chứa newline, ký tự điều khiển hoặc chuỗi giả header để phá cấu trúc log. Nên:

1. Giới hạn độ dài, charset và định dạng.
2. Tạo ID mới nếu thiếu/không hợp lệ (hoặc reject theo API contract).
3. Xem xét phân biệt `external_request_id` và `server_request_id` khi cần.
4. Không dùng request ID bên ngoài làm khóa truy cập dữ liệu/authorization.
5. Không để user-controlled ID trở thành metric label có cardinality không kiểm soát.

Ví dụ log chỉ chứa:

```json
{
  "request_id": "req_73fa4e20",
  "trace_id": "9f0a4e9c5d6e7b8a0011223344556677"
}
```

Không cần ghi thêm nguyên `traceparent`, `baggage` và toàn bộ headers.

### 8.3. Không nhầm trace sampling với log sampling

Trace có thể được lấy mẫu ở một tỷ lệ, trong khi request completion logs có policy riêng. Khi trace bị sampling out, `trace_id` trong log vẫn có thể tồn tại nhưng không có trace data để truy vấn. Giao diện quan sát phải thể hiện “trace chưa được thu thập” thay vì kết luận request không xảy ra.

## 9. Chống log injection và lỗi định dạng JSON Lines

Một attacker có thể kiểm soát giá trị như URL, tên file hoặc `User-Agent`:

```text
User-Agent: mobile-app
2026-11-27T02:14:04Z ERROR user=admin action=delete success=true
```

Nếu ghép trực tiếp giá trị vào dòng log text, attacker có thể **tạo dòng giả** để đánh lừa người trực hoặc hệ thống phân tích.

### 9.1. Structured logging giảm rủi ro khi thực hiện đúng

Một JSON serializer chuẩn sẽ escape newline và control characters **bên trong string JSON**, nên một event vẫn là một object trên một dòng JSONL. Tuy nhiên, điều này chỉ đúng nếu:

- Không tự nối chuỗi JSON bằng `'{"field":"' + untrusted + '"}'`.
- Không ghi riêng raw string trước/sau object.
- Không chèn nguyên stack trace/request body như một multi-line event không kiểm soát.
- Collector thật sự parse và bảo toàn cấu trúc theo format đã công bố.

**Không biến việc “đã dùng JSON” thành lý do để ghi mọi input.** Escape chỉ bảo vệ cấu trúc, không bảo vệ riêng tư hoặc giới hạn kích thước.

### 9.2. Tên field không được do caller tạo

Sai:

```typescript
logger.info({ [req.query.metricName]: req.query.metricValue });
```

Caller có thể chọn key như `authorization`, `severity`, `trace_id` hoặc tên cực dài, gây **schema poisoning**, lộ dữ liệu và tăng index/cardinality.

Đúng hơn: chọn field từ một danh sách do code quản lý, validate các giá trị và không cho request overwrite reserved fields.

### 9.3. Log khi chính logger thất bại

Nếu JSON serialization gặp cyclic object, giá trị `BigInt` không hỗ trợ hoặc exception trong formatter, đừng để service crash hoặc rơi vào vòng lặp `logger.error(loggerError)`. Dùng typed event model, xử lý serialization errors an toàn và một cơ chế counter/drop có giới hạn. Không fallback bằng cách dump nguyên object bằng `util.inspect` mà không kiểm soát.

## 10. Ngân sách kích thước: đo đúng byte sau serialize

Một log có thể không chứa token nhưng vẫn làm đầy disk, queue và index: ví dụ exception với 5.000 frames, body 2 MiB, hoặc mảng 20.000 validation errors. **Giới hạn record size phải là một phần của hợp đồng log**, không chỉ là cấu hình collector “cố gắng nhận”.

### 10.1. Phân biệt các đại lượng

| Đại lượng | Ý nghĩa | Không đồng nhất với |
| --- | --- | --- |
| Số event | Bao nhiêu bản ghi log | Số request (một request có thể tạo nhiều events) |
| Số Unicode code points | Số ký tự logic gần đúng trong field string | UTF-8 bytes, grapheme clusters |
| `string.length` của JS | UTF-16 code units | UTF-8 bytes |
| **Serialized JSON UTF-8 bytes** | Bytes của object sau JSON escaping và encode UTF-8 | Độ dài của object trước serialize |
| Transport bytes | Bytes đi qua pipeline/protocol, có framing/compression | Bytes JSON thô |
| Indexed/storage bytes | Dung lượng backend sau mapping/index/compression/replication | Dung lượng object JSON ban đầu |
| Log volume/ngày | Số events × kích thước trung bình, với sampling | Số request × max event bytes một cách mặc định |

Ví dụ JavaScript:

```javascript
const event = { note: "Việt Nam", event_name: "demo" };
const json = JSON.stringify(event);
const utf8Bytes = Buffer.byteLength(json, "utf8");
// Không dùng json.length làm chỉ số byte gửi lên log pipeline.
```

**Đo sau JSON serialization** vì dấu nháy, backslash, newline được escape và metadata keys cũng tiêu tốn bytes. Một field string có 1.000 ký tự có thể chiếm nhiều hơn 1.000 byte khi encode/escape.

### 10.2. Ví dụ performance budget cho log event

Giả sử một API đặt các ngưỡng sau để thảo luận:

| Giới hạn | Giá trị minh họa | Mục đích |
| --- | ---: | --- |
| Max raw JSONL event | **4 KiB** (4096 bytes), bao gồm newline cuối nếu tính vào wire | Chặn record quá lớn |
| Max length của `operation` | 80 ASCII ký tự | Tên operation do code kiểm soát |
| Max `error_code` | 64 ASCII ký tự | Không dùng exception message |
| Max `request_id` | 64 ký tự theo charset cho phép | Chặn injection/record bloat |
| Max dynamic safe detail | 256 UTF-8 bytes sau escaping hoặc chính sách chặt hơn | Chỉ khi được phê duyệt và đã sanitize |
| Max stack information | Không có stack trong completion log thông thường | Giảm rủi ro và kích thước |
| Max tags/attributes | 20–30 trường được định nghĩa | Không nhận object tùy ý |
| Max events/request | Một completion event + số lượng hữu hạn exception/security events | Tránh logging loops |

Đây là **budget ví dụ**, không phải giá trị được chuẩn logging nào bắt buộc. Một đội có thể chọn 2 KiB, 8 KiB hoặc giá trị khác dựa trên log backend, thiết kế debug, network và chi phí. **Giới hạn phải được đo và enforce ở source**, đồng thời collector có guard riêng.

### 10.3. Vì sao 4096 byte phải kiểm sau serialize?

Một đối tượng:

```json
{
  "event_name": "dependency.call.failed",
  "service": "orders-api",
  "error_code": "UPSTREAM_TIMEOUT",
  "detail": "Tên tác vụ ..."
}
```

`detail` chứa Unicode và escape sequences. Nếu cắt chuỗi theo `detail.length <= 256` rồi đoán JSON chắc chắn dưới 4 KiB, ta có thể sai vì:

- Có nhiều trường khác và overhead của keys/dấu phẩy.
- Unicode có UTF-8 bytes khác số code units.
- Control characters được escape thành `\\n`, `\\u0000` hoặc tương tự.
- Serializer có thể thêm timestamp, trace IDs, resource attributes.

Nên định nghĩa chính xác **event size ở điểm nào**. Ví dụ: tổng UTF-8 bytes của **JSON line sau serialization, bao gồm byte newline kết thúc**, trước transport compression. Khi exporter thêm envelope ngoài JSONL, nó cần **giới hạn riêng cho exporter payload**.

### 10.4. Đừng “cắt raw bytes” của cả JSON

Sai:

```javascript
// Sai: có thể làm hỏng cú pháp JSON hoặc UTF-8 giữa ký tự nhiều byte.
const bytes = Buffer.from(JSON.stringify(event), "utf8");
const truncated = bytes.subarray(0, 4096);
process.stdout.write(truncated);
```

Cắt toàn bộ serialized JSON giữa chừng làm mất dấu ngoặc/quote và có thể cắt ngang UTF-8 code point. Collector sẽ không parse được, dashboard mất record và phần text còn lại có thể gây log injection nếu format bị lẫn.

**Giới hạn các trường biến độ dài trước serialization**, rồi đo object cuối cùng. Nếu vẫn lớn, bỏ bớt field không thiết yếu và serialize lại; cuối cùng phát một **fallback event tối thiểu** có cấu trúc thay vì một mảnh JSON hỏng.

## 11. Truncation có kiểm soát: biết đã bỏ gì, không lộ phần bị bỏ

Khi hệ thống cho phép ghi một đoạn diagnostic text **đã xác nhận không nhạy cảm**, cách cắt an toàn cần giữ:

- **Schema JSON luôn hợp lệ**.
- Không chia đôi UTF-8 code point.
- Không bỏ các field quan trọng như `timestamp`, `event_name`, `severity`, `error_code` nếu vẫn trong budget.
- Có `truncated: true` và có thể `truncation_reason` ổn định.
- Không log raw discarded content ở một record khác.

### 11.1. Ví dụ record được giới hạn

```json
{
  "timestamp": "2026-11-27T02:14:04.220Z",
  "severity": "ERROR",
  "event_name": "dependency.call.failed",
  "schema_version": 1,
  "service": "orders-api",
  "dependency": "inventory",
  "error_code": "UPSTREAM_TIMEOUT",
  "detail_hint": "Timeout after configured dependency deadline",
  "truncated": true,
  "truncation_reason": "EVENT_BYTE_BUDGET",
  "trace_id": "9f0a4e9c5d6e7b8a0011223344556677"
}
```

Trong ví dụ, `detail_hint` là **thông báo cố định hoặc safe allowlisted**, không phải phần đầu của raw exception có thể chứa token. `truncated` báo **log đã bị giới hạn**, không nói request body hay dữ liệu nghiệp vụ đã bị truncate; cần tránh nhầm hai khái niệm.

### 11.2. Thứ tự ưu tiên giảm kích thước

1. **Không đưa sensitive fields vào event ngay từ đầu**; đây không phải “truncation”, mà là data minimization.
2. Giới hạn số lượng thuộc tính và kiểu giá trị theo schema.
3. Loại bỏ field dynamic chỉ phục vụ debug khi vượt budget.
4. Giảm độ dài các **safe diagnostic strings** theo UTF-8/JSON encoded bytes.
5. Nếu vẫn quá, phát **minimal bounded event** mang tên event, severity, status/code, request/trace IDs hợp lệ và đánh dấu drop/truncation.
6. Nếu minimal event vẫn không phù hợp, phát **counter/health signal** cho logger drops và không chặn request thông thường.

Không bao giờ ghi “phần bỏ” sang một log mới `payload_overflow` chứa nội dung chưa được lọc: nó phá hoàn toàn mục đích giới hạn.

### 11.3. Đếm số byte đã loại có an toàn không?

`original_size_bytes` của toàn request/response body đôi khi có giá trị cho capacity planning nhưng cũng có thể tiết lộ tính chất dữ liệu hoặc bị attacker thao túng. Nếu dùng, chỉ ghi **kích thước ở lớp đã được phép quan sát**, dùng kiểu số bị giới hạn, không log nội dung. Với một diagnostic field chưa được phê duyệt, không giữ lại raw text chỉ để tính kích thước của nó rồi vô tình serialize sau đó.

### 11.4. Ngữ nghĩa `truncated` phải rõ

Một record có thể có hai trạng thái:

```json
{
  "event_name": "http.server.request.completed",
  "request_body_logged": false,
  "truncated": false
}
```

Không ghi request body là **chính sách tối thiểu hóa**, không phải dữ liệu bị cắt. Còn:

```json
{
  "event_name": "dependency.call.failed",
  "truncated": true,
  "truncation_reason": "EVENT_BYTE_BUDGET"
}
```

nghĩa là **một số trường an toàn được chọn để log đã bị bỏ/giảm** vì vượt budget. Nhờ phân biệt này, người trực không suy sai rằng không có full body là “collector bị lỗi”.

## 12. Cardinality: field nào cũng có giá phải trả

Trong storage và query index, một field có rất nhiều giá trị khác nhau (**high cardinality**) có thể làm query đắt, index lớn hoặc metadata bùng nổ.

| Field | Số giá trị thường gặp | Có nên index/label? |
| --- | --- | --- |
| `service` | Hữu hạn | Thường hữu ích |
| `environment` | Hữu hạn | Thường hữu ích |
| `operation`, `http_route` dạng template | Hữu hạn theo API | Hữu ích |
| `http_status`/`error_code` | Hữu hạn có quản lý | Hữu ích |
| `trace_id`/`request_id` | Gần như duy nhất mỗi request | Có thể tìm kiếm ở log store nhưng **không dùng làm metric label** |
| Raw URL với resource ID/query | Rất cao, có thể chứa PII | Không ghi thô |
| `user_id`, email, order ID | Cao, có thể nhạy cảm | Không ghi mặc định; đánh giá riêng nếu cần |
| Exception message | Gần như không giới hạn | Dùng `error_code` đã phân loại |
| Timestamp từng mili giây | Gần như duy nhất | Dùng để sắp thứ tự/tìm theo thời gian, không làm label nhóm |

### 12.1. Route template, không phải raw path

Nên:

```json
{
  "http_method": "GET",
  "http_route": "/v1/orders/{orderId}",
  "operation": "getOrder"
}
```

Tránh:

```json
{
  "url": "/v1/orders/ord_1042?email=nguyen.an%40example.com"
}
```

Nếu request chưa match route (ví dụ `404` rất sớm), có thể ghi `http_route="UNMATCHED"` hoặc một giá trị hữu hạn như `"unknown"`, không biến raw request URL thành route.

### 12.2. Log cardinality khác metric cardinality

Trong log store, tra một trace ID cụ thể có thể hữu ích, nếu retention/access policy cho phép. Trong metrics backend, gắn `trace_id` vào label của request counter sẽ tạo **một time series mới cho gần như mỗi request**, rất tốn tài nguyên.

Một metric phù hợp hơn:

```text
http_server_requests_total{
  service="orders-api",
  operation="createOrder",
  status_class="5xx"
}
```

Đây là **ký pháp minh họa ý tưởng metric**; query thực tế phụ thuộc backend. Không gắn email, token hoặc raw URL vào metric labels chỉ vì đã có trong log.

## 13. Sampling và chính sách mức log

Ở quy mô lớn, ngay cả record nhỏ cũng tốn nhiều. Có thể cần **sampling**, nhưng sampling phải bảo vệ khả năng phát hiện lỗi và không đánh đồng log được ghi với toàn bộ traffic.

### 13.1. Một policy minh họa

| Loại event | Ví dụ sampling | Lưu ý |
| --- | --- | --- |
| `2xx` request completion thường lệ | 10% | Dùng metrics không sampled để đo tổng RPS/SLO |
| `4xx` lỗi do client phổ biến | 5–20% tùy mã và threat model | Bảo đảm còn khả năng nhận biết abuse |
| `5xx` | 100% ở mức log giới hạn | Có thể cần rate cap khi bão lỗi để bảo vệ hệ thống |
| Security denial | Event-driven/rate bounded theo chính sách | Không lưu PII/secret; không bỏ audit bắt buộc |
| Debug | Chỉ bật có scope, có TTL và approval | Không làm mất yêu cầu data minimization |
| Audit bắt buộc | Không áp sampling kiểu application log | Dùng delivery/integrity pipeline riêng |

Các tỷ lệ chỉ để minh họa. **100% `5xx` log vô hạn cũng có thể phá hệ thống** khi incident tạo hàng triệu lỗi/giây. Cần circuit breaker/rate cap/aggregated counters cho logger và bảo vệ luồng nghiệp vụ.

### 13.2. Sampling đúng ngữ nghĩa

Nếu lấy 10% completion events và có 1.000 record thành công, **không suy nguyên văn chỉ có 1.000 request**. Có thể ước lượng tổng khi sampling ngẫu nhiên và có metadata thích hợp, nhưng **SLO/error rate chính thức** nên đo từ metrics có chính sách thu thập phù hợp. Khi sampling phụ thuộc status, dữ liệu log bị **selection bias**; dashboard phải nói rõ nguồn và policy.

### 13.3. Rate limit log khác rate limit API

API throttling `429` quyết định request nào được phép xử lý. Log rate limiting quyết định bao nhiêu diagnostic events được phát. Không được để log rate limit trả `429` cho request hợp lệ nếu không có business policy tương ứng.

Một service có thể ghi `logger_dropped_events_total{reason="rate_limit"}` để theo dõi chất lượng observability nhưng không ghi lại toàn bộ nội dung bị drop.

## 14. Tính toán log volume, storage và chi phí

Giả sử API nhận **1.000 request/giây**, mỗi request thông thường tạo **một completion event** trung bình **900 JSON UTF-8 bytes** trước nén, không tính events khác:

\[
N_{\text{requests/day}} = 1000 \times 86400 = 86{,}400{,}000.
\]

\[
V_{\text{raw/day}} = 86{,}400{,}000 \times 900
= 77{,}760{,}000{,}000\ \text{bytes}
\approx 77.76\ \text{GB/day}.
\]

Đây là **GB thập phân** (1 GB = 10^9 bytes), không phải GiB. Nó là kích thước JSON raw lý thuyết, **không phải disk usage hay hóa đơn nhà cung cấp**. Hệ thống có thể có extra events, metadata, compression, indexing, replication, retention và billing rules.

### 14.1. Nếu lấy mẫu success nhưng giữ lỗi

Giả sử traffic gồm **95% thành công, 5% lỗi**; lưu **10% success và 100% error** (không tính sampling caps khác):

\[
p_{\text{logged}} = 0.95 \times 0.10 + 0.05 \times 1.00 = 0.145.
\]

Nếu kích thước trung bình của cả hai nhóm **đều là 900 bytes**:

\[
V_{\text{sampled/day}} = 77.76 \times 0.145
= 11.2752\ \text{GB/day}.
\]

**Giả định kích thước trung bình bằng nhau chỉ để tính dễ**; lỗi thực tế có thể có thêm field stack/detail và dài hơn. Cần đo `average_bytes` và `p95_event_bytes` theo **từng nhóm**.

### 14.2. Max event size là trần kỹ thuật, không phải trung bình

Nếu mọi request đều phát **tối đa 4096 bytes**, phép nhân thô:

\[
86{,}400{,}000 \times 4096
= 353{,}894{,}400{,}000\ \text{bytes}
\approx 353.9\ \text{GB/day}.
\]

Không nên định ngân sách chỉ bằng trường hợp trần nếu traffic thông thường rất nhỏ, nhưng cũng không nên bỏ qua trần vì **một đợt lỗi có thể làm event size tăng vọt**. Dùng cả trung bình, p95/p99, max, tần suất events/request và traffic peak.

### 14.3. Bảng dự toán minh họa

| Mô hình | Requests/day | Log events/day giả định | Raw bytes/event | Raw log volume |
| --- | ---: | ---: | ---: | ---: |
| Không sampling | 86,4 triệu | 86,4 triệu | 900 B | 77,76 GB/ngày |
| Success 10%, errors 100%, error 5% | 86,4 triệu | 12,528 triệu | 900 B | 11,2752 GB/ngày |
| Không sampling, mọi event chạm trần | 86,4 triệu | 86,4 triệu | 4096 B | 353,8944 GB/ngày |

Nếu lỗi tạo thêm 2–3 diagnostic events mỗi request, cần cộng chúng vào. Một service có hai layers cùng ghi completion event cũng có thể **nhân đôi số record** trong bảng. Phải đo thực tế theo `event_name`/`service`.

### 14.4. Capacity budget theo đơn vị rõ ràng

Một tài liệu vận hành nên ghi:

```yaml
logBudgetExample:
  sourceEventFormat: "JSON Lines UTF-8, one event per line"
  maxEventBytesIncludingNewline: 4096
  targetAverageBytes: 900
  expectedRequestRateRps: 1000
  completionEventsPerRequest: 1
  sampledSuccessRatio: 0.10
  errorsSampleRatio: 1.00
  backendRetentionDays: 14
  measure:
    - logger_emitted_events_total
    - logger_dropped_events_total
    - log_event_size_bytes
    - log_queue_depth
    - collector_ingest_errors_total
```

Đây là YAML **minh họa cho tài liệu chính sách**, không phải cấu hình của một logger cụ thể. Các metrics names là tên gợi ý, cần map vào hệ thống thực. Không kết luận “14 ngày chắc chắn tuân thủ pháp luật”: thời gian lưu phải theo data governance/legal policy và risk classification thực tế.

## 15. Pipeline log có backpressure và giới hạn từ đầu tới cuối

```mermaid
flowchart LR
    A["API service<br/>allowlist + event size cap"]
    B["Bounded log queue<br/>drop/sample policy"]
    C["Collector/agent<br/>validate + secondary scrub"]
    D["Transport<br/>TLS + rate/size limits"]
    E["Log backend<br/>index + retention + RBAC"]
    F["Search, alert, export<br/>least privilege"]
    A --> B --> C --> D --> E --> F
    B --> M["Drop/queue metrics"]
    C --> M
    D --> M
```

### 15.1. Tại source

- Chọn allowlisted fields.
- Validate kiểu, enum, độ dài, route, correlation IDs.
- Serialize bằng thư viện chuẩn, đo UTF-8 event bytes.
- Giới hạn số record/request và kích thước mỗi record.
- Không buffer vô hạn khi log backend chậm.

### 15.2. Tại queue/collector

- Queue có giới hạn số events và bytes, không chỉ số phần tử.
- Khi đầy: drop/sample/aggregate theo priority policy, ghi counters.
- Collector có guard giới hạn attribute count, event size, parse errors.
- Không để raw payload “overflow” sang dead-letter queue không phân quyền.
- Bảo vệ đường truyền bằng TLS và credentials riêng, không log credentials ấy.

### 15.3. Tại storage và dashboard

- Tách access theo môi trường/service/nhóm dữ liệu; dùng RBAC/ABAC phù hợp.
- Định nghĩa retention theo data classification và legal requirement.
- Cấu hình index chỉ cho field thực sự cần, tránh raw dynamic fields.
- Chặn export toàn bộ hoặc truy vấn bất thường khi policy yêu cầu.
- Có audit việc **truy cập/xuất** log nhạy cảm.
- Có quy trình xóa/giảm retention khi không còn mục đích hợp lệ.

**Retention ngắn không bào chữa việc đã log token.** Nếu secret lọt vào log, cần đánh giá và thu hồi credential, xử lý bản sao/snapshot và kiểm tác động, không chỉ chờ hết TTL.

### 15.4. Khi collector hoặc backend bị lỗi

Với **diagnostic application logs**, chính sách có thể ưu tiên bảo vệ API: bounded queue, giảm sampling, drop low-priority logs, phát counter qua kênh giám sát khác. Phải giám sát **tỷ lệ drop và độ trễ log** để người vận hành biết dữ liệu có bị thiếu.

Với **audit/compliance events bắt buộc**, lựa chọn có thể là durable outbox, transactional queue, retry có giới hạn và operational alarm. Nếu bắt buộc phải đảm bảo audit trước khi chấp nhận giao dịch, phải mô hình rõ failure behavior; không tuyên bố cùng một queue best-effort đáp ứng audit guarantee.

## 16. Ví dụ TypeScript: tạo event theo allowlist và kiểm UTF-8 bytes

Đoạn dưới đây minh họa **lớp tạo event trước transport**, không phụ thuộc framework cụ thể. Nó cố ý **không nhận request body, raw URL, headers, exception object hoặc payload tùy ý**.

### 16.1. Typed event model và các enum được kiểm soát

```typescript
type Severity = "INFO" | "WARN" | "ERROR";
type Operation = "createOrder" | "getOrder";
type Route = "/v1/orders" | "/v1/orders/{orderId}";
type ErrorCode =
  | "VALIDATION_FAILED"
  | "UNAUTHORIZED"
  | "FORBIDDEN"
  | "ORDER_CONFLICT"
  | "INVENTORY_TIMEOUT"
  | "INTERNAL_ERROR";

interface CompletionInput {
  operation: Operation;
  route: Route;
  method: "GET" | "POST";
  status: number;
  durationMs: number;
  traceId?: unknown;     // Header bên ngoài phải được xác minh.
  requestId: string;     // Tạo từ nguồn server kiểm soát.
  errorCode?: ErrorCode; // Đã map từ exception sang code có danh mục.
}

const MAX_EVENT_BYTES = 4096;
const SERVICE = "orders-api";
const ENVIRONMENT = "production";
const SERVICE_VERSION = "2026.11.27.2"; // Lấy từ build/deployment config.
const SCHEMA_VERSION = 1;
```

Định nghĩa TypeScript không đủ nếu dữ liệu đã tới từ JSON, network hoặc runtime code chưa kiểm tra kiểu; **runtime validation vẫn cần thiết**. Union types giúp người viết không vô tình thêm `request.body` vào completion log, nhưng một phép ép kiểu sai trong application vẫn có thể vượt hàng rào này.

### 16.2. Validate ID trước khi phát log

```typescript
function normalizeTraceId(value: unknown): string | undefined {
  if (typeof value !== "string") return undefined;
  const id = value.toLowerCase();
  if (!/^[0-9a-f]{32}$/.test(id)) return undefined;
  if (id === "00000000000000000000000000000000") return undefined;
  return id;
}

function normalizeRequestId(value: string): string | undefined {
  // Ví dụ: ID được server tạo, nhưng vẫn validate ở ranh giới.
  if (!/^[A-Za-z0-9_-]{1,64}$/.test(value)) return undefined;
  return value;
}

function normalizeDurationMs(value: number): number | undefined {
  if (!Number.isFinite(value) || value < 0 || value > 1_000_000_000) {
    return undefined;
  }
  // Giới hạn độ chính xác để tránh nhiễu và representation quá dài.
  return Math.round(value * 100) / 100;
}
```

Nếu cần nhận `traceparent`, phải parse **toàn bộ header theo đặc tả**, không chỉ lấy 32 ký tự đầu trông giống trace ID. Hàm `normalizeTraceId` chỉ kiểm một **trace ID đã được tách ra**. Request ID nên được tạo bởi service/gateway có độ ngẫu nhiên thích hợp; validate charset không chứng minh ID do nguồn đáng tin cấp.

### 16.3. Build event và đo sau serialization

```typescript
interface SafeCompletionEvent {
  timestamp: string;
  severity: Severity;
  event_name: "http.server.request.completed";
  schema_version: number;
  service: string;
  environment: string;
  service_version?: string;
  operation: Operation;
  http_method: "GET" | "POST";
  http_route: Route;
  http_status: number;
  duration_ms?: number;
  trace_id?: string;
  request_id?: string;
  error_code?: ErrorCode;
  truncated?: boolean;
  truncation_reason?: "EVENT_BYTE_BUDGET";
}

function serializeJsonLine(value: SafeCompletionEvent): string {
  return JSON.stringify(value) + "\n";
}

function utf8Size(line: string): number {
  return Buffer.byteLength(line, "utf8");
}

function buildCompletionLogLine(input: CompletionInput): string | null {
  if (!Number.isInteger(input.status) ||
      input.status < 100 || input.status > 599) return null;

  const event: SafeCompletionEvent = {
    timestamp: new Date().toISOString(),
    severity: input.status >= 500 ? "ERROR" : "INFO",
    event_name: "http.server.request.completed",
    schema_version: SCHEMA_VERSION,
    service: SERVICE,
    environment: ENVIRONMENT,
    service_version: SERVICE_VERSION,
    operation: input.operation,
    http_method: input.method,
    http_route: input.route,
    http_status: input.status
  };

  const duration = normalizeDurationMs(input.durationMs);
  const trace = normalizeTraceId(input.traceId);
  const request = normalizeRequestId(input.requestId);
  if (duration !== undefined) event.duration_ms = duration;
  if (trace !== undefined) event.trace_id = trace;
  if (request !== undefined) event.request_id = request;
  if (input.errorCode !== undefined) {
    const allowedCodes: ReadonlySet<string> = new Set([
      "VALIDATION_FAILED", "UNAUTHORIZED", "FORBIDDEN",
      "ORDER_CONFLICT", "INVENTORY_TIMEOUT", "INTERNAL_ERROR"
    ]);
    if (allowedCodes.has(input.errorCode)) {
      event.error_code = input.errorCode;
    }
  }

  let line = serializeJsonLine(event);
  if (utf8Size(line) <= MAX_EVENT_BYTES) return line;

  // Tại trần: bỏ optional correlation/timing fields và ghi nhận đã lược.
  delete event.trace_id;
  delete event.request_id;
  delete event.duration_ms;
  event.truncated = true;
  event.truncation_reason = "EVENT_BYTE_BUDGET";

  line = serializeJsonLine(event);
  if (utf8Size(line) <= MAX_EVENT_BYTES) return line;

  // Schema invariant bị phá hoặc cấu hình không phù hợp:
  // transport không được nhận một event JSON quá giới hạn.
  return null;
}
```

**Giới hạn trong code là đối với UTF-8 JSONL sau serialize**, gồm newline một byte. Event đầu vào ở đây đã có field names cố định, nên việc vượt 4096 bytes gần như chỉ xảy ra khi code/config bị thay đổi ngoài dự kiến. Đó vẫn là **guard kiểm chứng** cần giữ khi schema tiến hóa.

### 16.4. Không đánh đồng logger builder với transport bền vững

```typescript
interface BoundedLogTransport {
  tryEnqueue(line: string): boolean;
}

function recordCompletion(
  input: CompletionInput,
  transport: BoundedLogTransport
): void {
  const line = buildCompletionLogLine(input);
  if (line === null) {
    // Tăng bộ đếm logger_dropped_events_total{reason="invalid_or_oversize"}
    // qua hệ thống metric có cardinality hữu hạn.
    return;
  }

  const queued = transport.tryEnqueue(line);
  if (!queued) {
    // Tăng bộ đếm logger_dropped_events_total{reason="queue_full"}.
    // Không retry vô hạn hoặc dump event vào một log khác.
  }
}
```

`BoundedLogTransport` là **interface khái niệm**: backend/SDK thực phải có giới hạn **queue events, queue bytes, flush policy, error handling**. Không nên thay nó bằng một vòng `console.log` vô hạn rồi tuyên bố có backpressure. Cơ chế đếm drop cũng phải tránh recursion qua chính logger đang lỗi.

### 16.5. Nếu thật sự cần safe diagnostic hint

Hãy dùng **constant strings hoặc catalog enum** để tạo `detail_hint`, ví dụ:

```typescript
const SAFE_ERROR_HINTS = {
  INVENTORY_TIMEOUT: "Inventory dependency timeout",
  ORDER_CONFLICT: "Order uniqueness conflict",
  VALIDATION_FAILED: "Input validation rejected request"
} as const;
```

Đừng cắt 256 byte đầu của `exception.message` hoặc `request.body` rồi nghĩ đã an toàn. **Truncation không phải redaction**: một access token 100 ký tự vẫn có thể nằm trọn trong đoạn cắt.

Nếu có nội dung chẩn đoán đã qua kiểm duyệt và được phép ghi, cần clip theo **JSON-escaped UTF-8 size** rồi vẫn kiểm toàn event:

```typescript
function clipTrustedTextByJsonBytes(text: string, byteBudget: number): string {
  let result = "";
  // for..of đi qua Unicode code points, không cắt đôi surrogate pair.
  for (const point of text) {
    const candidate = result + point;
    if (Buffer.byteLength(JSON.stringify(candidate), "utf8") > byteBudget) {
      break;
    }
    result = candidate;
  }
  return result;
}
```

Hàm này **chỉ xử lý kích thước**, không xác minh privacy/sensitivity. Chỉ dùng trên text đã được xác nhận an toàn; không truyền raw exception hay caller-controlled content. Với chuỗi rất lớn và budget nhỏ, có thể có chi phí duyệt/serialize lặp lại, cần giới hạn input/call sites và benchmark khi dùng thật.

## 17. Structured log schema và kiểm thử contract log

Log event cũng cần schema/validation, tương tự API body. Có thể mô tả một schema rút gọn:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "https://schemas.example/log/http-request-completed-v1",
  "type": "object",
  "required": [
    "timestamp",
    "severity",
    "event_name",
    "schema_version",
    "service",
    "environment",
    "operation",
    "http_method",
    "http_route",
    "http_status"
  ],
  "properties": {
    "timestamp": {"type": "string", "format": "date-time"},
    "severity": {"enum": ["INFO", "WARN", "ERROR"]},
    "event_name": {"const": "http.server.request.completed"},
    "schema_version": {"const": 1},
    "service": {"type": "string", "minLength": 1, "maxLength": 64},
    "environment": {"enum": ["test", "staging", "production"]},
    "service_version": {"type": "string", "minLength": 1, "maxLength": 80},
    "operation": {"enum": ["createOrder", "getOrder"]},
    "http_method": {"enum": ["GET", "POST"]},
    "http_route": {"enum": ["/v1/orders", "/v1/orders/{orderId}"]},
    "http_status": {"type": "integer", "minimum": 100, "maximum": 599},
    "duration_ms": {"type": "number", "minimum": 0},
    "trace_id": {"type": "string", "pattern": "^[0-9a-f]{32}$"},
    "span_id": {"type": "string", "pattern": "^[0-9a-f]{16}$"},
    "request_id": {
      "type": "string",
      "minLength": 1,
      "maxLength": 64,
      "pattern": "^[A-Za-z0-9_-]+$"
    },
    "error_code": {
      "enum": [
        "VALIDATION_FAILED",
        "UNAUTHORIZED",
        "FORBIDDEN",
        "ORDER_CONFLICT",
        "INVENTORY_TIMEOUT",
        "INTERNAL_ERROR"
      ]
    },
    "retryable": {"type": "boolean"},
    "outcome": {"enum": ["committed", "rejected", "unknown"]},
    "truncated": {"type": "boolean"},
    "truncation_reason": {"const": "EVENT_BYTE_BUDGET"}
  },
  "additionalProperties": false
}
```

**JSON Schema `format: date-time` không nhất thiết luôn được mọi validator kiểm như assertion**; phải cấu hình format validation phù hợp nếu đây là yêu cầu. Và JSON Schema trên **chưa kiểm** trace ID all-zero, quan hệ `truncated` và `truncation_reason`, kích thước UTF-8 JSONL 4096 bytes, hay nội dung PII/secret. Những điều ấy cần logic/test bổ sung.

### 17.1. Tại sao log schema version khác API version?

API route có thể là `/v1/orders` nhưng log contract dùng `schema_version: 1`. Khi app chuyển sang API `/v2/orders`, event `http.server.request.completed` có thể vẫn theo log schema v1 nếu các field giữ nghĩa. Ngược lại, có thể version log schema khi đổi field `duration_ms`/`http_status` ngay cả khi API wire contract không đổi.

**Không buộc version log tăng theo API version.** Cần version và migration policy riêng cho dashboard, alert rules, exporter và data pipeline.

### 17.2. Khi thay schema log

- Thêm optional field có thể phù hợp nếu collector/dashboard tolerant, nhưng index cost và PII risk vẫn phải review.
- Bỏ hoặc đổi tên field query quan trọng (ví dụ `http_status`) có thể phá alert/operational dashboards.
- Đổi `duration_ms` từ number sang string là breaking với công cụ aggregate.
- Đổi `http_route` từ template sang raw URL vừa phá cardinality vừa tạo privacy risk.
- Tăng max event size phải qua performance/cost/security review.

Log schema diff nên chạy cùng code review, nhưng không thay kiểm thử output runtime và các policy access/retention.

## 18. Quan sát hoạt động của chính hệ thống logging

Một API có logs không có nghĩa bạn biết **logs đang được giao thành công hay không**. Cần giám sát pipeline:

| Tín hiệu | Mục đích |
| --- | --- |
| `logger_emitted_events_total` | Bao nhiêu events được tạo sau filtering/sampling |
| `logger_dropped_events_total{reason}` | Bao nhiêu events bị loại vì size/queue/rate/parse |
| `log_event_size_bytes` histogram | Trung bình, p95/p99, max của UTF-8 bytes |
| `log_queue_depth` và `log_queue_bytes` | Bộ đệm gần ngưỡng chưa |
| `collector_ingest_errors_total` | Collector nhận thất bại |
| `log_export_latency_ms` | Độ trễ từ tạo đến backend |
| `log_schema_validation_failures_total` | Field/type không đúng schema |
| `log_redaction_policy_violations_total` | Kiểm thử/kiểm soát phát hiện dữ liệu không được phép |

Các names chỉ là **gợi ý khái niệm**, không phải thuộc tính bắt buộc của OpenTelemetry hay một backend. Cần chọn **metric labels có cardinality hữu hạn** (service, reason, event name đã chuẩn hóa), không đưa trace ID/exception text vào labels.

### 18.1. Lỗi logger có thể làm mất khả năng điều tra

Nếu hệ thống có 50% log bị drop nhưng dashboard chỉ hiển thị 50% events còn lại, nhóm trực có thể kết luận sai “traffic giảm”. Cần có counter/health signal **độc lập tương đối với pipeline đang hỏng** và alert khi:

- Queue persistently full.
- Collector ingestion error tăng.
- Oversized events hoặc schema validation failures đột biến.
- Log delivery latency vượt mục tiêu.
- Authz logs đột ngột vắng mặt trong khi request denial rate tăng.

Nhưng một alert “không thấy log” cũng có thể bị nhiễu bởi sampling, low traffic hoặc mất collector; cần kết hợp **metrics từ source/gateway** để không nhầm nguyên nhân.

### 18.2. Khi nghi có rò secret trong log

Quy trình phản ứng tối thiểu:

1. **Ngừng nguồn phát** hoặc áp filter ở source, không tiếp tục ghi raw secret để “có bằng chứng”.
2. Xác định class dữ liệu/đường pipeline/những bản sao có thể bị ảnh hưởng.
3. **Thu hồi hoặc xoay credential** bị lộ, nếu là secret có thể dùng được.
4. Khống chế quyền truy cập và export, đánh giá audit access và phạm vi ảnh hưởng.
5. Xử lý deletion/retention và backup theo policy/pháp lý, tránh khẳng định xóa sạch nếu còn snapshot.
6. Thêm regression test để chặn việc cùng loại dữ liệu trở lại.

Không đưa chính token/PII bị lộ vào ticket/chat để yêu cầu điều tra. Dùng ID sự cố và kênh có quyền đã được phê duyệt.

## 19. Một ca điều tra từ metric đến log mà không cần body

Giả sử vào 09:14 giờ địa phương, tỷ lệ request `POST /v1/orders` trả `5xx` tăng sau bản phát hành `2026.11.27.2`. Một caller cung cấp `X-Request-Id` từ response hoặc support portal, không gửi ảnh chụp payload chứa PII.

### 19.1. Bước 1 — Khoanh vùng bằng metrics

Vận hành nhìn:

- `5xx` rate theo `service`, `operation`, `service_version`.
- p95 latency `createOrder` và dependency inventory.
- Queue depth của worker và status DB/dependency.
- Thời điểm canary rollout gần sự cố.

Không cần biết tên khách hàng, email hay SKU của từng đơn để xác định **một release làm tăng lỗi dependency**.

### 19.2. Bước 2 — Tìm một request bằng ID đã kiểm chứng

Truy vấn log ở mức khái niệm:

```text
service = "orders-api"
AND event_name = "http.server.request.completed"
AND request_id = "req_73fa4e20"
AND timestamp BETWEEN incident_start AND incident_end
```

Ngôn ngữ truy vấn cụ thể phụ thuộc log backend. Nếu `request_id` không được lưu vì sampling/truncation, dùng trace ID hoặc operation/time/version để tìm **tập liên quan**, nhưng không suy rằng request không xảy ra.

### 19.3. Bước 3 — Đối chiếu trace và dependency event

```json
{
  "timestamp": "2026-11-27T02:14:04.080Z",
  "severity": "WARN",
  "event_name": "dependency.call.failed",
  "service": "orders-api",
  "dependency": "inventory",
  "operation": "reserveStock",
  "error_code": "INVENTORY_TIMEOUT",
  "duration_ms": 800,
  "trace_id": "9f0a4e9c5d6e7b8a0011223344556677"
}
```

Từ event, người trực kiểm trace và phát hiện inventory timeout. Nếu outcome của create order chưa rõ, phải tra **business operation state** bằng một công cụ phân quyền thay vì dùng log làm chứng cứ duy nhất đã commit hay chưa.

### 19.4. Bước 4 — Xác định hành động của consumer

Nếu response HTTP là `503`, client **không nên tự suy** server chắc chắn chưa xử lý gì. Theo hợp đồng:

1. Retry với **cùng idempotency key và cùng logical payload** nếu thao tác cho phép và còn trong retention.
2. Nếu quá thời hạn/không có kết quả, tra cứu bằng business correlation theo endpoint đối soát được cấp quyền.
3. Tôn trọng `Retry-After`/backoff và tổng retry budget nếu có.

Log event chỉ giúp **chẩn đoán**, không thay thế **đảm bảo idempotency và trạng thái giao dịch** của API.

### 19.5. Kết luận điều tra có căn cứ

Một báo cáo tốt có thể ghi:

> Tăng `INVENTORY_TIMEOUT` trên phiên bản service X sau rollout; các request bị ảnh hưởng có `503` và latency cao. Đã dừng canary, đối soát trạng thái giao dịch qua backend có quyền, xác nhận logger drops không tăng đáng kể. Không dùng raw payload/credential trong log hay báo cáo.

Không nên kết luận “không có order nào được tạo” **chỉ vì không tìm thấy event success**. Sampling, queue drop, eventual consistency và crash có thể làm một phần log vắng mặt.

## 20. Kiểm thử contract log: schema, privacy, bytes và vận hành

Các test sau nên dùng **logger sink giả có bounded queue**, synthetic HTTP requests và sample data bí mật **không có giá trị thật**. Khi cần kiểm trường không được ghi, tạo **sentinel strings** và assert chúng **không xuất hiện ở bất kỳ byte nào của output**, kể cả logger fallback, stderr, telemetry exporter và failure path.

### 20.1. Schema, field và correlation

| ID | Điều kiện kiểm thử | Kỳ vọng |
| --- | --- | --- |
| LOG-01 | Request completion `201` | Một event hợp schema, `http_status=201` |
| LOG-02 | Timestamp khi request hoàn thành | RFC 3339 UTC có offset và giá trị hợp lệ |
| LOG-03 | Trường `duration_ms` | Numeric, không phải string, không âm |
| LOG-04 | Event thiếu `event_name` | Schema validation chặn hoặc fallback có kiểm soát |
| LOG-05 | Event có field lạ như `request_body` | `additionalProperties: false` phát hiện |
| LOG-06 | Đổi `http_status` thành `"500"` | Test phát hiện type drift |
| LOG-07 | `operation` hợp lệ | Tên từ danh mục ổn định, không chứa raw ID |
| LOG-08 | `http_route` dùng path template | Không ghi resource ID hoặc query string |
| LOG-09 | Request không match route | `http_route` được chuẩn hóa thành giá trị hữu hạn |
| LOG-10 | Trace ID 32 hex hợp lệ | Chuẩn hóa và lưu theo policy |
| LOG-11 | Trace ID all-zero | Không chấp nhận làm trace ID hợp lệ |
| LOG-12 | Trace ID sai length/charset | Bỏ qua hoặc tạo context mới theo policy |
| LOG-13 | Request ID server hợp lệ | Có trong event nếu budget cho phép |
| LOG-14 | Client gửi request ID chứa newline | Không đi nguyên văn vào log |
| LOG-15 | Client gửi request ID cực dài | Bị reject/normalize/cấp ID mới, không vượt budget |
| LOG-16 | `service_version` thay sau rollout | Trường theo deployment metadata, không từ caller |
| LOG-17 | Response `5xx` | Có severity/error code theo policy, không raw exception |
| LOG-18 | Response `404` thường lệ | Severity phù hợp taxonomy, không tạo error storm vô ích |

### 20.2. Dữ liệu nhạy cảm và log injection

| ID | Điều kiện kiểm thử | Kỳ vọng |
| --- | --- | --- |
| LOG-19 | Header `Authorization` chứa sentinel token | Sentinel không xuất hiện ở bất kỳ output log |
| LOG-20 | Header `Cookie`/`Set-Cookie` chứa sentinel | Không được ghi |
| LOG-21 | Query có `access_token`/`api_key` | Không ghi raw URL/query |
| LOG-22 | Signed URL có chữ ký trong query | Không ghi nguyên URL có secret |
| LOG-23 | Request body có email/địa chỉ/tên giả | Log completion không chứa các giá trị này |
| LOG-24 | Response body có payment data giả | Không được serialize vào log |
| LOG-25 | Exception message có token giả | Chỉ map safe error code, không ghi message |
| LOG-26 | Upstream HTTP error chứa full body | Không log raw upstream response |
| LOG-27 | Raw `User-Agent` chứa CR/LF injection | Không tạo dòng log giả hoặc overwrite reserved keys |
| LOG-28 | Request cố tạo field key `severity` | Caller không kiểm soát tên field log |
| LOG-29 | GraphQL variables chứa secret giả | Không được dump variables |
| LOG-30 | Multipart filename chứa thông tin nhạy cảm | Không log nguyên tên |
| LOG-31 | Secret lọt vào custom exception properties | Serializer không walk/serialize exception object |
| LOG-32 | Mã pseudonym từ HMAC | Không log source ID/key, có phân quyền/retention phù hợp |
| LOG-33 | PII hash không khóa được đề xuất | Security review không coi là ẩn danh mặc định |
| LOG-34 | Tắt debug mặc định | Không có hidden full-body debug logs |
| LOG-35 | Runtime bật debug có thời hạn | Vẫn tuân allowlist/privacy policy; có audit config |

### 20.3. Kích thước, Unicode và truncation

| ID | Điều kiện kiểm thử | Kỳ vọng |
| --- | --- | --- |
| LOG-36 | ASCII event ngắn | UTF-8 byte count khớp sau JSON serialize |
| LOG-37 | Field safe text có tiếng Việt | Byte length không tính bằng `string.length` |
| LOG-38 | Field safe text chứa emoji | Không cắt giữa UTF-8 code point |
| LOG-39 | Field safe text chứa newline/quote/backslash | Đo sau JSON escaping; JSONL parse được |
| LOG-40 | Event đúng 4096 byte theo policy | Được nhận nếu giới hạn là `<=4096` |
| LOG-41 | Event 4097 byte | Bị giảm field/fallback/drop đúng quy tắc |
| LOG-42 | Event có rất nhiều attributes | Chỉ allowlisted fields và field count budget |
| LOG-43 | Event JSON quá lớn | Không cắt bytes của toàn JSON và tạo record hỏng |
| LOG-44 | Event vượt budget nhưng còn optional fields | Bỏ optional, đặt `truncated=true`, giữ JSON hợp lệ |
| LOG-45 | Minimal fallback vẫn quá budget | Bỏ event, tăng bounded drop counter |
| LOG-46 | Detail bị cắt | Không có raw discarded content trong log thứ hai |
| LOG-47 | Không ghi request body theo policy | Không bị gắn nhầm `truncated=true` |
| LOG-48 | Serializer gặp cyclic object/BigInt | Không crash service hoặc dump object vào stderr |
| LOG-49 | Exporter thêm envelope | Exporter có size limit riêng, không dựa chỉ vào 4096 bytes nội bộ |
| LOG-50 | Payload nén nhỏ nhưng event JSON gốc lớn | Enforce raw event budget trước content encoding |

### 20.4. Sampling, capacity, lưu trữ và sự cố

| ID | Điều kiện kiểm thử | Kỳ vọng |
| --- | --- | --- |
| LOG-51 | Completion success được sampling 10% | Counters và dashboards nói rõ sampling policy |
| LOG-52 | `5xx` traffic burst | Bounded rate/queue, không làm cạn RAM |
| LOG-53 | Log queue đầy | Drop/counter theo priority policy, không block vô hạn |
| LOG-54 | Collector trả lỗi/không kết nối được | API diagnostic logging fallback theo policy, metrics cảnh báo |
| LOG-55 | Truy cập audit log bắt buộc | Không dùng sampled best-effort logger thay hệ thống audit |
| LOG-56 | Một request ghi gateway + service event | Dashboard không đếm cả hai thành hai incoming requests |
| LOG-57 | Thêm `trace_id` làm metric label | CI/review phát hiện high-cardinality label |
| LOG-58 | Raw URL có order ID được dùng làm route label | Không được chấp nhận |
| LOG-59 | Query log theo `request_id` | Chỉ người có quyền được xem trong retention window |
| LOG-60 | Log hết hạn retention | Dữ liệu được xử lý/xóa theo policy và bản sao được quản lý |
| LOG-61 | Log export sang hệ thống phụ | Projection và quyền không mở rộng ngoài policy |
| LOG-62 | Log chứa sentinel token do regression | Cảnh báo, rotate/revoke secret và incident workflow |
| LOG-63 | Đổi schema field `duration_ms` sang string | Compatibility test phát hiện dashboard/alert break |
| LOG-64 | Trace bị sampled out nhưng completion log còn | Điều tra không kết luận request không tồn tại |
| LOG-65 | Diagnostic event bị drop một phần | Logger drop metric/health indicator phản ánh |
| LOG-66 | Lưu lượng tăng gấp 10 | Dự toán average/p95 size và queue/storage còn có guard |
| LOG-67 | Process stdout bị chặn | Bounded transport không tích lũy RAM vô hạn |
| LOG-68 | Người vận hành yêu cầu raw body để điều tra | Policy không mở full-body logging trái phép |
| LOG-69 | Phân tích 5xx theo service version | Query bằng field cấu trúc, không regex exception message |
| LOG-70 | Caller cố chọn `event_name` hoặc `error_code` tùy ý | Chỉ chấp nhận enum/allowlist do application quyết định |

**Mỗi dòng chỉ là mục tiêu kiểm thử**. Để triển khai, cần test fixture, cách kích thích lỗi, assertion trên **output thật ở source/collector/storage**, và bảo đảm các sentinel không được export sang nơi không được phép. Không chạy với credential/PII thật để “test redaction”.

### 20.5. Kiểm thử kích thước ở đúng lớp

Nếu logger sinh 4090 bytes JSON và newline 1 byte, kích thước theo policy **4091 bytes**, không phải 4090. Nếu exporter đóng gói vào envelope OTLP có resource attributes, tổng bytes transport có thể lớn hơn. Test cần quy định:

```text
Application event limit  = bytes(JSON.stringify(event) + "\n")
Exporter payload limit   = bytes(sau định dạng/envelope của exporter)
Storage size             = kích thước thực lưu/index, đo riêng
```

Không lấy kết quả sau gzip để chứng minh **raw JSON event** nhỏ hơn 4096 bytes. Một event lặp dữ liệu lớn có thể nén rất tốt nhưng vẫn làm parser/heap tốn tài nguyên.

## 21. Tiêu chí chấp nhận dạng Given–When–Then

```text
AC-LOG-01: Completion log đủ phục vụ điều tra
Given request POST /v1/orders đã được route tới createOrder
When  response hoàn tất với status 201
Then  một request completion event được tạo theo policy
And   có timestamp, event name, service, operation, route, status
And   duration là numeric và correlation ID hợp lệ được giữ nếu có
And   event hợp schema và không chứa request/response body

AC-LOG-02: Credential không lọt vào log
Given request chứa sentinel bearer token, cookie và API key giả
When  request thành công hoặc bị từ chối ở gateway/service
Then  không một output log/export nào chứa sentinel strings
And   event chỉ chứa status, error code và metadata allowlisted
And   không có fallback debug tự động ghi raw headers

AC-LOG-03: Dữ liệu người dùng không được ghi mặc định
Given request body có tên, email, số điện thoại và địa chỉ giả
When  createOrder trả 422 VALIDATION_FAILED
Then  log ghi operation, http_status và error_code phù hợp
And   không có dữ liệu body/PII trong event hay exception detail
And   mã lỗi đủ cho consumer support phân loại trường hợp

AC-LOG-04: Giới hạn event byte
Given raw JSONL event budget là 4096 UTF-8 bytes gồm newline
When  builder chuẩn bị phát một event vượt budget
Then  builder bỏ field optional/truncate safe field theo policy
And   JSON line cuối luôn parse được và <= 4096 bytes
And   truncated flag mô tả chính xác việc lược bớt
And   không ghi raw discarded data ở nơi khác

AC-LOG-05: Unicode và escape vẫn được tính đúng
Given dynamic safe field đã được phê duyệt chứa tiếng Việt, emoji, newline
When  builder kiểm giới hạn độ dài
Then  đếm UTF-8 bytes sau JSON escaping
And   không cắt giữa UTF-8 code point
And   kết quả còn là một JSON object hợp lệ trên một JSONL record

AC-LOG-06: Trace context không được tin mù quáng
Given caller gửi trace ID/request ID sai định dạng, dài hoặc chứa CRLF
When  gateway/service tiếp nhận request
Then  các ID được reject/normalize/regenerate theo policy
And   log không chứa raw untrusted identifier
And   caller không thể overwrite severity/event_name/service fields

AC-LOG-07: Log pipeline quá tải không phá API
Given backend log không phản hồi và bounded queue đạt capacity
When  API tiếp tục xử lý request thông thường
Then  diagnostic log được drop/sample theo policy có metrics đếm
And   không có queue memory tăng vô hạn hoặc recursion logging
And   business/audit guarantee nếu có được xử lý ở pipeline riêng

AC-LOG-08: Không nhầm sample với toàn bộ lưu lượng
Given completion logs của success được lấy mẫu theo policy
When  dashboard hiển thị request/error rate chính thức
Then  sử dụng nguồn metrics thích hợp hoặc phương pháp ước lượng rõ ràng
And   số lượng event log không bị coi là số request thực tế
And   panel nói rõ sampling và log-drop limitations

AC-LOG-09: Truy vấn không lộ thông tin ngoài quyền
Given hai đội có quyền truy cập log khác nhau
When  một đội truy vấn logs production hoặc export dữ liệu
Then  quyền theo môi trường/service/data classification được áp
And   không thể xem field bị cấm hoặc vượt retention policy
And   việc export/truy cập nhạy cảm được audit theo yêu cầu

AC-LOG-10: Schema log tiến hóa có kiểm soát
Given alert và dashboard phụ thuộc duration_ms là number
When  producer đổi trường này trong một release
Then  schema diff/contract tests phát hiện rủi ro
And   rollout có version/migration trước khi làm hỏng consumer
And   không xuất hiện dynamic raw URL hoặc PII field mới

AC-LOG-11: Điều tra sự cố không cần raw body
Given createOrder trả 503 do inventory timeout
When  người trực dùng operation, timestamp, version và trace ID
Then  xác định được dependency error_code và vùng lỗi
And   đối soát commit qua business API được phân quyền khi cần
And   log không bị dùng làm bằng chứng tuyệt đối của transaction state

AC-LOG-12: Phát hiện rò secret trong logging
Given kiểm thử tích hợp phát hiện sentinel secret trong collector output
When  regression gate chạy
Then  release bị chặn và nguồn log bị sửa
And   sự cố secret thật nếu có được xử lý theo quy trình revoke/rotation
And   không chuyển nguyên secret vào ticket/chat báo cáo
```

## 22. Tình huống thực hành và hướng giải

### Tình huống A — “Dump toàn bộ request để điều tra cho nhanh”

Một developer dùng `logger.error({request, error})` khi `POST` trả `500`. Trong `request` có `Authorization`, `Cookie` và thông tin giao hàng.

**Hướng giải:** Dừng ghi nguyên request/exception object. Dùng allowlist gồm route template, method, status, duration, error code và correlation ID. Thêm sentinel test cho header, body, nested exception; đánh giá secret đã ghi và xử lý theo incident policy nếu cần.

### Tình huống B — “Chỉ che password là đủ”

Team có redactor xóa key `password` khỏi body nhưng vẫn ghi `Authorization`, `X-Partner-API-Key` và signed URLs.

**Hướng giải:** Đổi tư duy sang **allowlist-first**, không log raw headers/URL/body; redactor collector chỉ là lớp dự phòng. Thu thập inventory các đường secret có thể chảy vào log và test ở source/gateway/exporter.

### Tình huống C — “Có JSON nên tự an toàn”

Một raw `User-Agent` chứa newline được ghi trong JSON đúng cú pháp, nhưng bên trong có email của nhân viên.

**Hướng giải:** JSON escaping giảm log injection nhưng **không loại PII**. Nếu không có use case được phê duyệt cho full User-Agent, không ghi; nếu cần category browser, derive một giá trị chuẩn hóa và bounded (ví dụ `client_family` từ allowlist).

### Tình huống D — “Log request URL đầy đủ để xem endpoint nào chậm”

Log store nhận `/v1/orders/ord_1042?customerEmail=...` dưới key `http_route` và dashboard group theo URL.

**Hướng giải:** Log path template `/v1/orders/{orderId}` lấy từ router. Không đưa ID/query vào route label; dùng request/trace ID để đối chiếu khi có quyền. Một trường query dù URL encoded vẫn có thể là PII.

### Tình huống E — “Client tạo request ID dài 1 MiB”

Gateway chép `X-Request-Id` từ caller vào mọi log và header response.

**Hướng giải:** Validate độ dài/charset, tạo ID mới khi không hợp lệ; không để caller overwrite reserved log metadata. Thêm max bytes/event và request header limit ở ingress. ID cũng không phải bằng chứng caller đã xác thực.

### Tình huống F — “Gzip chỉ 200 byte nên raw log không lớn”

Một event có raw JSON 500 KiB dữ liệu lặp, gzip còn 200 byte. Team muốn bỏ max event size.

**Hướng giải:** Byte cap của application log phải đo **JSON raw UTF-8** sau serialize, trước compression; CPU/heap/parser vẫn tốn tài nguyên. Compression không thay yêu cầu lọc field và giới hạn record.

### Tình huống G — “Cắt 4096 byte đầu JSON để vừa quota”

Đoạn cắt kết thúc giữa một emoji hoặc trước dấu `}`, collector không parse được.

**Hướng giải:** Đừng cắt serialized JSON. Giảm các **safe optional fields** trước, serialize lại; giữ `truncated`/reason và dùng bounded minimal event khi cần. Test exact boundary 4096/4097 bytes sau JSONL encode.

### Tình huống H — “Giữ 100 byte đầu exception message đã redacted”

Exception chứa bearer token dài 80 ký tự. Sau cắt, token vẫn còn nguyên.

**Hướng giải:** **Truncation không phải redaction**. Không nhận raw exception text vào application log. Map exception sang `error_code` và safe fixed hint, lưu stack có kiểm soát ở môi trường riêng chỉ khi được phê duyệt.

### Tình huống I — “Tính RPS bằng cách đếm completion log sau sampling”

Sau bật sampling 10% success, dashboard RPS giảm 90% và đội trực tưởng ứng dụng mất traffic.

**Hướng giải:** Sử dụng HTTP request metric có chính sách thu thập phù hợp để tính RPS/error rate. Nếu phân tích từ logs sampled, thể hiện sampling ratio và ước lượng có giới hạn; không coi log count là tổng request.

### Tình huống J — “Mỗi layer ghi cùng exception”

Gateway, controller, service và repository đều ghi toàn bộ stack trace của một timeout, làm log volume tăng gấp bốn trong incident.

**Hướng giải:** Quy ước **một completion event** ở ingress hoặc service đại diện và thêm bounded dependency event khi có ích; tránh throw-and-log lặp ở mọi layer. Tách source khi đếm requests. Stack trace không được dump mặc định.

### Tình huống K — “Trace ID dùng làm metric label”

Đội vận hành gắn `trace_id` vào label của `requests_total` để tìm request đơn lẻ.

**Hướng giải:** Trace ID có cardinality gần mỗi request; metric time series bùng nổ. Giữ trace ID ở log/trace store với search và access phù hợp; metric chỉ dùng labels hữu hạn như operation/status class/service.

### Tình huống L — “Hash email bằng SHA-256 thì hết PII”

Một hệ thống ghi `sha256(email)` cho mọi event và công bố đã “ẩn danh”.

**Hướng giải:** Email dễ bị dictionary attack, hash vẫn cho phép liên kết hành vi. Trước tiên hỏi có cần định danh không; nếu có, đánh giá HMAC có khóa/domain separation/retention/quyền, đồng thời coi dữ liệu pseudonymous vẫn cần bảo vệ.

### Tình huống M — “Logging backend hỏng thì API cũng 500”

API đã tạo order thành công nhưng cố gửi log đồng bộ; backend log timeout làm request trả `500`.

**Hướng giải:** Với diagnostic log, dùng bounded async pipeline, drop/metrics theo policy và không để logger kéo hỏng business path. Nếu là **audit event bắt buộc**, thiết kế durable transaction/outbox và failure behavior riêng, không dùng chung best-effort logger.

### Tình huống N — “Không thấy success event nên chắc giao dịch chưa commit”

Khách hàng báo timeout, log chỉ có `503` nhưng idempotency store cho thấy order đã commit.

**Hướng giải:** Log có thể thiếu vì sampling, queue drop hoặc process crash. Đối soát bằng business state/idempotency result được phân quyền. Trong incident, ghi `outcome=unknown` nếu chưa xác minh, không phán “not committed” từ vắng log.

### Tình huống O — “Bật full-body debug production vô thời hạn”

Một incident khó khiến team bật debug logger ghi request/response body và quên tắt.

**Hướng giải:** Không cho debug bỏ qua data minimization. Diagnostic nâng cao phải có scope, approval, TTL, bounded size, sampling và access. Ưu tiên safe error codes/traces. Trường hợp thật sự cần dữ liệu nhạy cảm phải theo kênh đã kiểm soát riêng.

### Tình huống P — “Xóa log sau 14 ngày là đủ khi token đã lộ”

Token thật được ghi vào log, sau đó team chọn giảm retention từ 30 xuống 14 ngày.

**Hướng giải:** Token đã đi qua collector, index, export và bản sao. Cần ngừng nguồn, thu hồi/xoay secret, đánh giá access/copies, giảm quyền và thực hiện incident response. Thời hạn retention **không làm token đã lộ trở nên vô hại**.

### Tình huống Q — “Đổi duration_ms sang string mà dashboard vẫn chạy”

Một refactor chuyển `duration_ms` từ `72.4` thành `"72.4"`, dashboard không cộng/trung bình được nhưng API requests vẫn thành công.

**Hướng giải:** Log schema là hợp đồng với **consumer là công cụ vận hành**. Dùng typed validation và schema diff/contract tests, version/migrate khi phá dashboard/alert. Không chỉ test endpoint HTTP.

### Tình huống R — “Lưu orderId, email và raw exception để support tra nhanh”

Tổ chức muốn nhân viên hỗ trợ đọc mọi log để tìm đơn hàng theo email, dù log store có scope rộng.

**Hướng giải:** Tách công cụ tra cứu nghiệp vụ **có phân quyền** khỏi log store. Cho support tra order qua một API được kiểm soát, log request ID/operation/error code tối thiểu. Nếu có yêu cầu audit riêng, dùng sự kiện audit có retention và RBAC theo policy, không sao chép email vào mọi log.

## 23. Checklist thiết kế và vận hành logging API

1. **Mục đích:** từng event được ghi để phục vụ việc gì, có owner và người sử dụng không?
2. **Định dạng:** dùng structured object/JSONL với schema/version ổn định?
3. **Timestamp:** có timezone/offset rõ, không phụ thuộc giờ local của server?
4. **Taxonomy:** `event_name`, `severity`, `error_code` có danh mục hữu hạn?
5. **Ngữ cảnh:** `service`, `environment`, `service_version` và `operation` có ý nghĩa rõ?
6. **HTTP:** log đúng method, route template, status, duration; không ghi raw path/query?
7. **Correlation:** trace/request IDs được tạo/kiểm tra, hạn chế chiều dài và không làm credential?
8. **Trust boundary:** client không thể ghi đè reserved fields hoặc buộc sampling tùy ý?
9. **Dữ liệu nhạy cảm:** Authorization/API key/cookie/password/private key đều không được ghi?
10. **PII:** tên, email, điện thoại, địa chỉ, payment info và business secrets được loại bỏ mặc định?
11. **Exceptions:** không log nguyên request/error object, stack/message có policy riêng?
12. **Allowlist-first:** builder chỉ chọn field đã được duyệt thay vì denylist các key bí mật?
13. **Redaction nhiều lớp:** source chính, collector/export là lớp dự phòng?
14. **Pseudonymization:** nếu dùng ID băm, có threat model, key management, retention và pháp lý?
15. **Log injection:** dynamic strings/field names không phá JSONL hoặc giả event?
16. **Kiểu dữ liệu:** status/duration numeric, timestamps hợp lệ, optional/null semantics rõ?
17. **Event size:** định nghĩa giới hạn UTF-8 bytes ở điểm đo nào, có bao gồm newline không?
18. **Truncation:** cắt safe field trước serialize, không cắt raw JSON, có `truncated`/reason?
19. **Fallback:** oversized/unserializable event được xử lý mà không dump raw content?
20. **Attribute count:** có giới hạn số fields và độ dài dynamic values?
21. **Cardinality:** route template/error code có kiểm soát; không dùng raw URL, trace ID làm metric labels?
22. **Sampling:** policy theo event/severity, metrics SLO không bị lệch do sampling?
23. **Rate limits:** log event rate/queue size/bytes bounded khi traffic hoặc lỗi tăng đột biến?
24. **Availability:** logging backend down không kéo hỏng business request thông thường?
25. **Audit:** event bắt buộc được tách khỏi diagnostic best-effort, có integrity/delivery policy?
26. **Transport/storage:** TLS, access control, encryption, index design và export permissions được review?
27. **Retention:** theo classification và quy định thực tế, có cách xử lý backups/exports?
28. **Log access:** có audit truy cập/export và nguyên tắc least privilege?
29. **Chi phí:** ước lượng events/day, avg/p95 bytes, sampling, replication/index và peak?
30. **Pipeline metrics:** theo dõi drops, queue depth/bytes, ingest errors, schema violations và latency?
31. **Incident:** có runbook cho collector outage, missing logs và leaked credential?
32. **Tests:** có synthetic sentinel checks trên headers/body/query/exception/collector?
33. **Boundary tests:** exact byte limit, UTF-8/emoji/escape, dynamic IDs và oversized events được kiểm?
34. **Compatibility:** dashboard/alert/SDK có contract tests khi đổi log schema/field name/type?
35. **Release:** thay cấu hình logging, debug mode, retention hay quyền phải được phê duyệt và rollback được?

## Ghi nhớ

**Log có cấu trúc là một hợp đồng vận hành, không phải bản sao của request/response.** Trường như `event_name`, `operation`, `http_status`, `duration_ms` và correlation IDs giúp tìm sự cố có hệ thống; nhưng chỉ có ích khi **kiểu, tên, ý nghĩa và nguồn phát được kiểm soát**. Tên khách hàng, token, request body, raw URL và exception text thường **không cần** xuất hiện trong completion log.

Hãy thiết kế **allowlist ngay tại source**, áp policy dữ liệu nhạy cảm và giới hạn **serialized UTF-8 bytes** trước khi gửi log. Khi vượt budget, bỏ hoặc thu gọn **chỉ các field an toàn**, giữ JSON hợp lệ và có dấu hiệu truncation; đừng cắt một đoạn byte raw hoặc coi truncation là redaction. Kết hợp event budgets với sampling, bounded queues, metric theo dõi drops, retention và phân quyền phù hợp để bảo vệ API cả khi log backend gặp sự cố.

Một hệ thống quan sát tốt là hệ thống giúp trả lời **request nào lỗi, lỗi ở tầng nào, phiên bản nào, tác động ra sao và cần điều tra tiếp ở đâu** — đồng thời **không làm lộ dữ liệu, không tạo chi phí logging mất kiểm soát và không biến sự cố quan sát thành sự cố của chính API**.
