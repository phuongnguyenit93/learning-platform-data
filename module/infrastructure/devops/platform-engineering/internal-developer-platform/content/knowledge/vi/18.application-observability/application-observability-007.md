# Quản lý dữ liệu nhạy cảm, thời hạn lưu giữ và chi phí quan sát

Internal Developer Platform (IDP) giúp các nhóm phát triển triển khai và vận hành dịch vụ theo những lộ trình chuẩn. Để hiểu ứng dụng đang hoạt động ra sao, nền tảng thu thập logs, metrics, traces, profiles, events và các tín hiệu vận hành khác. Những dữ liệu này hỗ trợ debug, phát hiện bất thường, đo SLI/SLO, điều tra sự cố và cải thiện hiệu năng. Tuy nhiên, telemetry cũng có thể chứa thông tin cá nhân, token, session ID, dữ liệu nghiệp vụ, địa chỉ nội bộ hoặc nội dung request. Khối lượng telemetry tăng nhanh theo số service, lưu lượng và thời gian lưu giữ, làm chi phí ingest, lưu trữ, truy vấn và truyền dữ liệu tăng theo.

Vì vậy, năng lực application observability cần quản lý đồng thời ba vấn đề: dữ liệu nào được phép thu thập, dữ liệu được bảo vệ và lưu giữ trong bao lâu, và chi phí được kiểm soát như thế nào. Một hệ thống quan sát tốt không cố thu thập mọi thứ vô hạn. Nó thu thập đủ tín hiệu cần thiết, loại bỏ hoặc biến đổi dữ liệu nhạy cảm trước khi rời khỏi ranh giới tin cậy, áp dụng quyền truy cập theo mục đích, lưu giữ theo lớp dữ liệu và dùng sampling/aggregation để kiểm soát chi phí.

Trong IDP, chính sách cần được áp dụng nhất quán qua instrumentation SDK, application libraries, OpenTelemetry Collector, telemetry gateway, backend lưu trữ và portal. Application team chịu trách nhiệm không phát sinh dữ liệu nhạy cảm không cần thiết; platform team cung cấp pipeline, policy, storage tier, access control và cost visibility. Security, privacy và data owners xác định yêu cầu bảo vệ, retention và ngoại lệ.

## 1. Các loại dữ liệu quan sát

Telemetry gồm nhiều loại dữ liệu có đặc tính, chi phí và rủi ro riêng.

| Loại dữ liệu | Nội dung điển hình | Giá trị vận hành | Rủi ro thường gặp |
|---|---|---|---|
| Logs | Sự kiện, lỗi, thông điệp và context | Điều tra sự cố, audit kỹ thuật | Nội dung request, token, PII, stack trace có dữ liệu |
| Metrics | Giá trị số theo thời gian và nhãn | SLI/SLO, capacity, alerting | Nhãn chứa user ID, email, URL hoặc cardinality quá cao |
| Traces | Span, parent-child relationship, timing và attributes | Theo dõi request qua nhiều service | URL/query, baggage, header và payload nhạy cảm |
| Profiles | CPU, memory, allocation, stack samples | Tìm hotspot và tối ưu tài nguyên | Stack frame, symbol hoặc context có thể lộ thông tin nội bộ |
| Events | Deployment, config change, alert, audit signal | Tương quan thay đổi và hành vi hệ thống | Actor identity hoặc nội dung change request nhạy cảm |

Không nên áp dụng một retention hoặc access policy giống nhau cho tất cả loại dữ liệu. Logs phục vụ debug có thể cần giữ ngắn hơn audit records; metrics đã aggregate có thể giữ lâu hơn raw samples; traces có thể cần sampling; profiles thường có thời hạn ngắn và chỉ bật khi điều tra.

### 1.1. Telemetry khác với audit record

Telemetry phục vụ quan sát kỹ thuật và thường có thể sampling hoặc aggregate. Audit record ghi nhận hành động quan trọng như thay đổi quyền, phê duyệt production, truy cập dữ liệu hoặc thao tác quản trị. Audit record có thể chịu yêu cầu integrity, retention và access chặt hơn.

Không nên dùng log ứng dụng thông thường làm nguồn audit có thẩm quyền nếu log có thể bị sửa, sampling hoặc xóa theo retention ngắn. Nếu tổ chức cần audit trail, hãy ghi vào hệ thống audit riêng hoặc pipeline có integrity và quyền kiểm soát phù hợp.

### 1.2. Phân biệt dữ liệu gốc và dữ liệu dẫn xuất

Raw log, raw span và raw profile sample thường có nhiều chi tiết. Dữ liệu dẫn xuất như request count theo route, latency histogram hoặc error rate có thể giảm rủi ro và lưu lâu hơn. Tuy nhiên, aggregation không tự động loại bỏ mọi khả năng nhận diện. Một nhóm quá nhỏ hoặc một nhãn hiếm vẫn có thể tiết lộ hành vi của một cá nhân hoặc khách hàng.

## 2. Phân loại mức độ nhạy cảm

Trước khi đặt retention hoặc access policy, IDP cần phân loại dữ liệu. Một taxonomy đơn giản có thể gồm:

| Mức | Ví dụ | Nguyên tắc xử lý |
|---|---|---|
| Public | Phiên bản ứng dụng công khai, tên service public | Có thể chia sẻ theo policy |
| Internal | Service name, deployment event, cluster ID | Chỉ người dùng nội bộ được cấp quyền |
| Confidential | User ID nội bộ, tenant ID, request metadata, stack context chi tiết | Hạn chế theo team và mục đích |
| Restricted | Password, API token, session cookie, private key, payment data, dữ liệu cá nhân nhạy cảm | Không thu thập vào telemetry thông thường; nếu xuất hiện phải loại bỏ/che và xử lý sự cố |

Tên phân loại và định nghĩa phải phù hợp chính sách dữ liệu của tổ chức. Cần phân biệt dữ liệu nhận diện trực tiếp như email với dữ liệu có thể nhận diện gián tiếp khi kết hợp nhiều thuộc tính.

### 2.1. Dữ liệu nhạy cảm thường xuất hiện ở đâu?

- HTTP headers: Authorization, Cookie, Set-Cookie và custom authentication headers.
- URL: query parameter chứa email, access token, reset token hoặc search term.
- Request/response body: thông tin cá nhân, địa chỉ, số điện thoại, dữ liệu giao dịch.
- Exception message: SQL statement, connection string, input value hoặc secret.
- Stack trace: đường dẫn nội bộ, tên package, giá trị context và dữ liệu từ exception.
- Trace attributes và baggage: user ID, tenant, session, correlation context.
- Metric labels: customer ID, account ID, email hoặc URL đầy đủ.
- Profile labels: endpoint, tenant hoặc symbol có thông tin nội bộ.
- Deployment event: nội dung config diff, secret reference hoặc thông tin người phê duyệt.

Một số dữ liệu không nhạy cảm khi đứng riêng nhưng trở nên nhạy cảm khi kết hợp. Ví dụ timestamp chính xác, IP, endpoint hiếm và tenant nhỏ có thể giúp suy ra hoạt động của một người.

### 2.2. Data inventory và owner

Mỗi loại telemetry cần có owner, mục đích và phân loại. IDP có thể duy trì metadata như:

- Service ID và owner team.
- Telemetry signal type.
- Data classification.
- Attributes được phép và bị cấm.
- Backend và region lưu trữ.
- Retention class.
- Access groups.
- Sampling/aggregation policy.
- Cost center hoặc billing owner.

Không nên chỉ dựa vào tên index hoặc tên bucket để suy ra phân loại. Metadata cần được quản lý có cấu trúc và được kiểm tra trong onboarding.

## 3. Nguyên tắc giảm thiểu dữ liệu

Data minimization là chỉ thu thập dữ liệu cần thiết cho mục đích đã xác định. Cách giảm rủi ro hiệu quả nhất là không đưa dữ liệu nhạy cảm vào telemetry ngay từ đầu.

Các nguyên tắc:

1. Không log toàn bộ request/response body theo mặc định.
2. Không ghi credential, token, cookie hoặc private key.
3. Chỉ ghi field cần thiết để hiểu hành vi và lỗi.
4. Dùng mã tham chiếu hoặc identifier giả danh khi cần tương quan.
5. Giới hạn attribute và label theo schema.
6. Không thu thập dữ liệu cá nhân chỉ để tiện debug.
7. Tách telemetry vận hành khỏi audit/business records.
8. Xác định mục đích trước khi bật debug logging hoặc profiling.

Ví dụ, thay vì log toàn bộ request tạo đơn hàng, ứng dụng có thể log operation ID, service ID, kết quả, thời lượng và một mã tham chiếu đơn hàng đã được kiểm soát. Người vận hành vẫn có thể truy vấn hệ thống nghiệp vụ theo quyền riêng khi cần.

### 3.1. Thiết kế log có cấu trúc

Structured logging giúp định nghĩa field rõ ràng và kiểm soát schema. Một log record có thể gồm:

~~~json
{
  "timestamp": "2026-12-01T09:15:20Z",
  "severity": "ERROR",
  "service.name": "order-api",
  "service.version": "1.8.2",
  "environment": "production",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "operation": "CreateOrder",
  "error.code": "PAYMENT_PROVIDER_TIMEOUT",
  "duration_ms": 2300
}
~~~

Ví dụ không chứa raw user input, token hoặc payment payload. Schema thực tế nên thống nhất field names, type, cardinality và data classification. Không đưa message tự do chứa dữ liệu người dùng vào field có retention/access rộng nếu không có lý do rõ ràng.

### 3.2. Không dùng log message để truyền payload

Log message như “request failed: {toàn bộ object}” rất dễ làm lộ dữ liệu. Nên log error code, operation, dependency, status và một correlation ID. Khi cần xem payload, người có thẩm quyền truy cập hệ thống nghiệp vụ hoặc bản ghi được bảo vệ theo quy trình riêng.

## 4. Che, loại bỏ và biến đổi dữ liệu nhạy cảm

Redaction loại bỏ hoặc thay thế giá trị nhạy cảm. Có thể thực hiện ở nhiều lớp:

- Application code hoặc logging library.
- Instrumentation SDK.
- OpenTelemetry Collector hoặc telemetry gateway.
- Ingestion pipeline của backend.
- Query/render layer trước khi hiển thị.

Làm sạch tại nguồn là lớp quan trọng nhất vì dữ liệu đã rời process có thể được ghi vào buffer, queue, retry log hoặc exporter trước khi tới backend. Collector-side redaction là lớp phòng vệ bổ sung, không phải lý do để ứng dụng ghi mọi dữ liệu.

### 4.1. Các kỹ thuật biến đổi

| Kỹ thuật | Cách hoạt động | Khi phù hợp | Hạn chế |
|---|---|---|---|
| Drop | Loại bỏ field hoặc record | Token, password, payload không cần thiết | Mất dữ liệu có thể hữu ích cho debug |
| Mask | Thay một phần bằng ký tự che | Email hoặc số điện thoại cần nhận biết một phần | Có thể vẫn nhận diện được |
| Redact | Thay giá trị bằng marker cố định | Secret, credential, PII | Không thể dùng giá trị gốc để phân tích |
| Hash | Băm giá trị | Tương quan một chiều khi có kiểm soát | Giá trị ít entropy có thể bị dò; hash không luôn là ẩn danh |
| HMAC | Băm có khóa bí mật | Pseudonymous correlation ổn định trong phạm vi | Phải quản lý key và rotation |
| Tokenize | Thay bằng token tra cứu riêng | Tương quan qua hệ thống được kiểm soát | Token vault trở thành thành phần nhạy cảm |
| Aggregate | Tổng hợp nhiều record | Metrics và xu hướng | Có thể mất chi tiết hoặc rò rỉ qua nhóm nhỏ |

Không nên dùng hash thường cho email, số điện thoại hoặc identifier có miền giá trị nhỏ nếu mục tiêu là ngăn dò ngược. HMAC hoặc tokenization có kiểm soát thường phù hợp hơn khi cần liên kết record mà không lưu giá trị gốc.

### 4.2. Redaction theo field, không chỉ theo regex

Regex có thể giúp phát hiện mẫu như bearer token hoặc số thẻ, nhưng không thể nhận biết mọi định dạng và ngữ cảnh. Field-level allow-list an toàn hơn: chỉ xuất các field đã được phê duyệt. Nếu cần regex, dùng như lớp phát hiện bổ sung và kiểm thử với dữ liệu đại diện.

Không nên giả định mọi token đều có tiền tố dễ nhận biết. Custom secret, signed URL và session cookie có thể có định dạng tùy ứng dụng. Application team phải xác định nơi dữ liệu nhạy cảm được tạo và loại bỏ nó trước khi logging.

### 4.3. Ví dụ redaction tại Collector

Ví dụ dưới đây mô tả ý tưởng cấu hình processor cho pipeline OpenTelemetry. Tên processor, cú pháp và khả năng thực tế phụ thuộc bản phân phối Collector và phiên bản đang sử dụng:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: user.email
        action: hash
      - key: url.query
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [otlp/observability_backend]
    logs:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [otlp/observability_backend]
~~~

Đây là cấu hình minh họa, không phải bản cấu hình dùng trực tiếp cho mọi Collector. Processor hash minh họa cần được kiểm tra khả năng hỗ trợ; nếu không có, thực hiện HMAC/tokenization trong ứng dụng hoặc processor đã được tổ chức phê duyệt. Không chuyển một giá trị nhạy cảm qua collector rồi mới kỳ vọng backend tự che ở giao diện.

### 4.4. Redaction phải có test

Tạo test cases chứa các giá trị giả lập đại diện cho:

- Authorization header và cookie.
- Email, số điện thoại và địa chỉ.
- Token trong query string.
- Secret trong exception message.
- Custom field trong trace baggage.
- Dữ liệu nhạy cảm trong log multiline.

Kiểm tra cả đường đi thành công, lỗi, retry, batch và exporter fallback. Test phải xác nhận dữ liệu không xuất hiện trong payload gửi tới backend, không chỉ xác nhận giao diện che nó.

## 5. Bảo vệ metrics khỏi dữ liệu nhạy cảm và cardinality

Metrics thường có dạng time series được phân biệt bởi metric name và labels/attributes. Một label có nhiều giá trị khác nhau tạo cardinality cao, làm tăng memory, index, ingestion và query cost.

Ví dụ label phù hợp:

- service.name
- environment
- region
- operation hoặc route template
- status class
- dependency name

Ví dụ label cần tránh:

- user ID hoặc customer ID duy nhất.
- email, phone number hoặc session ID.
- request ID hoặc trace ID.
- URL đầy đủ chứa path ID và query.
- exception message tự do.

### 5.1. Dùng route template thay URL cụ thể

Thay vì tạo series riêng cho từng URL như /orders/12345, hãy dùng route template /orders/{orderId}. Như vậy metric vẫn phân biệt operation nhưng không tạo series theo từng đối tượng.

### 5.2. Giới hạn cardinality

IDP có thể áp dụng:

- Schema registry hoặc allow-list cho metric labels.
- Giới hạn số label và độ dài label value.
- Cardinality budget theo service.
- Cảnh báo khi số series tăng đột biến.
- Drop hoặc normalize label không được phép.
- Aggregation ở collector hoặc backend.

Không nên drop mọi series vượt ngưỡng một cách im lặng. Cần phát metric về dropped series và thông báo owner để sửa instrumentation.

### 5.3. Histogram và aggregation

Histogram thường hữu ích hơn việc gửi từng request duration như một metric label. Histogram bucket, count và sum giúp tính phân vị theo phương pháp backend hỗ trợ. Cần chọn bucket phù hợp với SLO để giữ độ phân giải ở vùng latency quan trọng mà không tạo quá nhiều series.

Aggregation có thể giảm dữ liệu nhưng cần giữ dimension phục vụ quyết định. Ví dụ error rate theo service, environment và operation thường hữu ích hơn dữ liệu theo từng user.

## 6. Bảo vệ traces và context propagation

Distributed tracing liên kết spans qua nhiều service. Trace context giúp nối request, nhưng baggage và span attributes có thể truyền dữ liệu qua nhiều ranh giới trust.

Các nguyên tắc:

- Không đưa secret, token, email hoặc raw payload vào span attributes.
- Không copy toàn bộ HTTP headers vào span.
- Không đưa dữ liệu người dùng vào baggage nếu không có mục đích và kiểm soát.
- Chuẩn hóa URL và loại bỏ query string nhạy cảm.
- Giới hạn attribute count và value length.
- Chỉ propagate context qua các boundary được tin cậy.
- Không coi trace ID là cơ chế xác thực.

### 6.1. Baggage có thể lan rộng

Baggage được propagate giữa service nên một giá trị được thêm ở đầu request có thể xuất hiện trong nhiều spans và nhiều backend. Chỉ cho phép các key cần thiết, có schema và data classification rõ. Nếu một service nhận baggage từ client bên ngoài, cần lọc hoặc thay thế trước khi chuyển tiếp nội bộ.

### 6.2. Trace sampling

Sampling giảm số trace được lưu. Có hai cách phổ biến:

- Head sampling quyết định ở đầu trace dựa trên tỷ lệ hoặc thuộc tính sẵn có. Chi phí thấp và dễ mở rộng nhưng có thể bỏ lỡ trace lỗi hiếm.
- Tail sampling quyết định sau khi thu thập một phần hoặc toàn bộ trace, có thể giữ trace có lỗi, latency cao hoặc thuộc nhóm quan trọng. Cần buffer và capacity cho collector.

Có thể kết hợp head sampling cho lưu lượng thông thường với tail sampling ưu tiên lỗi và latency cao. Policy phải tránh vô tình giữ lại dữ liệu nhạy cảm chỉ vì trace bị đánh dấu lỗi.

### 6.3. Sampling không phải redaction

Sampling giảm số record được lưu, nhưng record được chọn vẫn có thể chứa secret. Redaction phải diễn ra độc lập với sampling và trước khi dữ liệu đi vào storage hoặc queue ngoài phạm vi tin cậy.

## 7. Profiles và dữ liệu chẩn đoán chuyên sâu

Continuous profiling giúp xác định CPU hotspot, allocation, lock contention và memory behavior. Profiles có thể chứa stack traces, function names, file paths, symbol names, labels và metadata từ request context.

Để quản lý an toàn:

- Chỉ bật profile types cần thiết.
- Không gắn user-specific identifier vào profile labels.
- Giới hạn thời gian và tần suất profiling chi tiết.
- Giữ raw profile trong thời gian ngắn.
- Hạn chế quyền xem profile của production.
- Xóa hoặc aggregate dữ liệu sau khi hoàn thành điều tra.
- Kiểm tra symbol files và source paths trước khi chia sẻ ra ngoài.

Profiling liên tục ở sampling rate cao có thể tạo overhead và chi phí đáng kể. Nên dùng baseline nhẹ, tăng mức thu thập theo incident hoặc performance investigation có thời hạn.

## 8. Phân quyền truy cập telemetry

Telemetry thường chứa thông tin về kiến trúc, hành vi người dùng, lỗi nội bộ và dependency. Quyền truy cập cần dựa trên vai trò, service ownership, environment và data classification.

| Vai trò | Quyền gợi ý |
|---|---|
| Application developer | Xem telemetry của service/team trong môi trường được phép |
| On-call/SRE | Xem telemetry phục vụ incident trong phạm vi trách nhiệm |
| Platform operator | Quản lý collector, pipeline và backend; không mặc định đọc mọi payload |
| Security/privacy | Truy cập dữ liệu cần thiết để điều tra theo quy trình |
| Auditor | Xem audit evidence và access history |
| Data administrator | Quản lý retention, storage tier và deletion |
| External support | Quyền tạm thời, giới hạn dữ liệu và thời hạn rõ |

### 8.1. RBAC và ABAC

RBAC cấp quyền theo vai trò, ví dụ team developer hoặc SRE. ABAC bổ sung điều kiện theo service, tenant, environment, region, classification và purpose.

Một truy vấn production logs có thể yêu cầu người dùng thuộc on-call group, có incident ID và chỉ truy cập service liên quan. Quyền break-glass cần thời hạn, lý do và audit.

### 8.2. Tách quyền query và quyền quản trị

Người xem dashboard không cần quyền xóa index hoặc thay retention policy. Người quản lý backend không mặc nhiên cần xem raw payload. Tách quyền query, export, admin, delete và policy management giúp giảm rủi ro.

### 8.3. Audit truy cập telemetry

Ghi nhận:

- Principal hoặc workload identity.
- Dataset, service và environment được truy cập.
- Loại hành động: query, export, share, delete, policy change.
- Thời điểm và mục đích/incident reference nếu cần.
- Kết quả và phạm vi dữ liệu.

Audit log không nên chứa query result nhạy cảm. Cần lưu metadata đủ để điều tra việc truy cập bất thường.

## 9. Retention policy theo mục đích

Retention là thời gian dữ liệu được giữ trước khi xóa hoặc chuyển sang lớp lưu trữ khác. Không có một thời hạn chung phù hợp mọi telemetry. Thời hạn cần dựa trên mục đích, data classification, chi phí, yêu cầu pháp lý và thời gian điều tra sự cố.

Một bảng policy tham khảo:

| Dữ liệu | Hot retention | Warm/cold retention | Mục đích |
|---|---:|---:|---|
| Debug/application logs | 3–7 ngày | 14–30 ngày nếu cần | Debug và incident gần đây |
| Error/security telemetry | 14–30 ngày | Theo policy điều tra | Phân tích lỗi và security signal |
| SLI metrics raw | 7–30 ngày | Aggregate 6–13 tháng | Alerting, trend và capacity |
| Traces | 3–7 ngày | Chọn lọc theo incident | Distributed debugging |
| Profiles | 1–7 ngày | Giữ profile được chọn theo case | Performance investigation |
| Deployment/config events | 30–90 ngày | Theo yêu cầu audit/change | Tương quan thay đổi |
| Audit records | Theo policy audit | Có thể dài hơn telemetry thường | Truy vết hành động có thẩm quyền |

Các khoảng thời gian là ví dụ thiết kế, không phải khuyến nghị pháp lý hoặc mặc định cho mọi tổ chức. Owner dữ liệu, security/privacy và compliance cần xác định thời hạn chính thức.

### 9.1. Retention theo lớp lưu trữ

Có thể dùng các lớp:

- Hot: truy vấn nhanh, chi phí cao, dữ liệu mới.
- Warm: truy vấn chậm hơn, chi phí thấp hơn, dữ liệu cần điều tra định kỳ.
- Cold/archive: lưu lâu với chi phí thấp, truy vấn hiếm hoặc cần khôi phục.
- Deleted: hết thời hạn hoặc không còn mục đích lưu giữ.

Chuyển tier không phải xóa dữ liệu. Quyền truy cập và classification vẫn áp dụng ở mọi tier, kể cả backup và archive.

### 9.2. Retention không phải backup

Retention xác định vòng đời dữ liệu vận hành. Backup phục vụ phục hồi sau lỗi. Một bản backup có thể giữ dữ liệu lâu hơn retention của hệ thống chính, nên phải có policy riêng về encryption, access và expiration.

Nếu một record được xóa theo yêu cầu privacy, tổ chức cần xác định cách xử lý trong backup, replica, cache, index và archive theo nghĩa vụ áp dụng. Không nên tuyên bố đã xóa hoàn toàn nếu các bản sao vẫn còn theo retention hợp lệ.

### 9.3. Legal hold và incident hold

Một số dữ liệu cần giữ lâu hơn thời hạn thường vì incident, điều tra hoặc yêu cầu pháp lý. Hold phải có owner, lý do, phạm vi dataset, thời điểm bắt đầu và điều kiện kết thúc. Hold không nên vô thời hạn hoặc áp dụng rộng hơn phạm vi cần thiết.

Khi hold kết thúc, dữ liệu trở lại retention policy bình thường và được xóa hoặc chuyển tier theo lịch.

## 10. Xóa dữ liệu và quyền riêng tư

Quy trình deletion cần xem xét toàn bộ đường đi của telemetry:

1. Application buffer và local disk.
2. Collector queue và retry storage.
3. Message broker hoặc ingestion gateway.
4. Primary backend và replicas.
5. Search index, cache và query acceleration layer.
6. Export, dashboard snapshot và saved query result.
7. Backup và archive.

Không phải mọi backend đều hỗ trợ xóa một record theo identifier với cùng semantics. Có hệ thống xóa theo index hoặc partition, có hệ thống chỉ hết hạn theo TTL. Thiết kế instrumentation nên giảm việc đưa PII vào telemetry để tránh phụ thuộc vào việc tìm và xóa từng record sau này.

### 10.1. Pseudonymization và deletion

Nếu telemetry dùng pseudonymous identifier, cần biết mapping hoặc key được lưu ở đâu. Việc xóa mapping không nhất thiết làm dữ liệu còn lại trở thành anonymous nếu vẫn có thể liên kết qua các thuộc tính khác.

Không nên coi pseudonymization là lý do để lưu vô thời hạn. Retention vẫn cần giới hạn theo mục đích.

### 10.2. Xóa theo tenant hoặc service

Trong IDP đa tenant, cần hỗ trợ xóa hoặc export dữ liệu theo tenant/service khi hết vòng đời hoặc có yêu cầu hợp lệ. Metadata phải đủ để xác định dataset, index, partition và backup scope. Không để tenant có quyền tự xóa dữ liệu audit hoặc dữ liệu dùng chung của tenant khác.

## 11. Các nguồn chi phí observability

Chi phí quan sát không chỉ là dung lượng lưu trữ. Một hệ thống có thể tính theo ingestion volume, số time series, span count, query compute, retention, egress, archive retrieval hoặc số user.

| Thành phần chi phí | Yếu tố làm tăng |
|---|---|
| Log ingestion | Log volume, verbosity, payload lớn, retry |
| Log storage | Retention dài, index nhiều field, replication |
| Metrics | Cardinality, số series, scrape frequency, label count |
| Traces | Request rate, spans/request, attribute size, sampling |
| Profiles | Sampling rate, profile duration và số workload |
| Query/analytics | Query rộng, dashboard refresh dày, scan dữ liệu lớn |
| Egress | Export cross-region, cross-account hoặc sang vendor |
| Archive | Retention dài, replication và retrieval |
| Collector/agent | CPU, memory, network và buffer overhead |

### 11.1. Ước lượng khối lượng dữ liệu

Một ước lượng đơn giản cho logs:

**Dung lượng ingest/ngày ≈ số event/giây × kích thước trung bình/event × 86.400**

Ví dụ, service phát 500 log events mỗi giây, trung bình 1,2 KB/event:

500 × 1,2 KB × 86.400 ≈ 51,8 GB/ngày trước compression và overhead.

Nếu giữ 30 ngày, dữ liệu raw tương đương khoảng 1,55 TB trước replication, index và các chi phí khác. Con số thực tế phụ thuộc compression, encoding, index structure và cách backend tính billable volume.

Với traces, có thể ước lượng:

**Spans/ngày ≈ requests/giây × spans/request trung bình × 86.400**

Sampling 10% có thể giảm số span lưu gần tương ứng trong điều kiện head sampling đơn giản, nhưng tail sampling, retry, buffering và các trace được ưu tiên giữ có thể làm tỷ lệ thực tế khác.

### 11.2. Cardinality và chi phí metrics

Số series có thể tăng theo tích của số giá trị label. Nếu metric có 5 status values, 20 regions, 100 route templates và 50.000 user IDs, tổ hợp lý thuyết có thể rất lớn dù mỗi chiều riêng lẻ có vẻ hợp lý.

Không nên dùng label có giá trị không giới hạn. Hãy dùng route template, status class và service-level dimension; đưa identifier chi tiết vào log/trace có kiểm soát nếu thật sự cần.

### 11.3. Chi phí truy vấn

Dashboard refresh mỗi vài giây, truy vấn wildcard trên toàn bộ log history hoặc group-by trên cardinality cao có thể tạo chi phí đáng kể. Cần cache, recording rules, downsampling và dashboard refresh interval phù hợp.

## 12. Sampling, aggregation và điều chỉnh chi phí

Sampling và aggregation là công cụ kiểm soát khối lượng telemetry, nhưng phải bảo toàn tín hiệu cần cho SLO và incident response.

### 12.1. Log sampling

Có thể giữ toàn bộ error logs có giá trị, giữ một tỷ lệ success logs và tăng sampling khi có incident. Tuy nhiên, sampling cần được áp dụng theo loại log và mục đích:

- Audit/security events: không sampling nếu policy yêu cầu ghi đầy đủ.
- Error logs: thường giữ đầy đủ hoặc có quota riêng, tránh làm mất lỗi hiếm.
- High-volume success logs: có thể sampling hoặc aggregate.
- Debug logs: chỉ bật trong thời gian ngắn, có approval nếu dữ liệu nhạy cảm.

Nếu log sampling xảy ra, cần ghi metadata về sampling rate để người truy vấn hiểu dữ liệu không đầy đủ.

### 12.2. Trace sampling

Head sampling dễ mở rộng và giảm chi phí sớm. Tail sampling có thể giữ trace lỗi hoặc latency cao nhưng cần collector buffer và memory. Một policy kết hợp có thể:

- Lấy mẫu nhỏ cho success traffic thông thường.
- Giữ toàn bộ trace có error status trong phạm vi được phép.
- Giữ trace vượt latency threshold.
- Giới hạn tỷ lệ tối đa theo service và tenant.
- Không giữ trace chứa data classification bị cấm.

Tail sampling không thể cứu dữ liệu đã bị drop ở upstream. Cần thiết kế propagation và collector topology phù hợp để các spans của một trace được xử lý nhất quán.

### 12.3. Metrics aggregation và downsampling

Raw high-resolution metrics có thể giữ ngắn hạn, sau đó aggregate thành 1 phút, 5 phút hoặc bucket dài hơn. Downsampling cần giữ đúng semantics cho metric:

- Counter cần tính delta/rate đúng cách.
- Gauge có thể cần min/max/average hoặc last value tùy mục đích.
- Histogram cần merge bucket đúng định dạng.
- SLO metrics cần độ phân giải phù hợp với cửa sổ đo.

Không nên downsample quá sớm dữ liệu cần điều tra spike ngắn hoặc alert theo latency tail.

### 12.4. Giữ tín hiệu quan trọng

Chi phí giảm không nên làm mất khả năng phát hiện sự cố. Trước khi thay sampling hoặc retention, kiểm tra:

- SLO/SLI có còn tính được không.
- Alert có đủ dữ liệu không.
- Trace lỗi hiếm có được giữ không.
- Incident investigation có đủ thời gian nhìn lại không.
- Security/audit records có bị sampling không.
- Dashboard có bị thay đổi semantics không.

## 13. Budget, quota và cost allocation

IDP nên biến chi phí observability thành dữ liệu mà service owner có thể hiểu và hành động. Có thể phân bổ theo service, team, environment, signal type và backend.

Các cơ chế:

- Ingestion budget theo service hoặc team.
- Cardinality budget cho metrics.
- Trace span budget hoặc sampling target.
- Retention class theo criticality.
- Query budget hoặc dashboard refresh policy.
- Cảnh báo khi usage tăng đột biến.
- Showback hoặc chargeback theo cost center.

### 13.1. Showback và chargeback

Showback hiển thị chi phí cho owner nhưng không trực tiếp tính phí. Chargeback phân bổ chi phí vào budget/cost center. Nên bắt đầu bằng showback để cải thiện chất lượng metadata và hiểu usage trước khi áp dụng chargeback.

Chi phí shared collector, control plane và storage overhead cần có quy tắc phân bổ. Không nên tính toàn bộ chi phí shared infrastructure cho một service chỉ vì service đó phát sinh nhiều log trong một giai đoạn.

### 13.2. Cost attribution

Mỗi telemetry record nên có metadata đủ để phân bổ:

- Service ID.
- Team/cost center.
- Environment.
- Signal type.
- Retention class.
- Region/backend.
- Profile hoặc instrumentation version.

Metadata cần được gắn ở source hoặc collector theo nguồn tin cậy. Không cho client tự khai báo team ID tùy ý để chuyển chi phí sang team khác.

### 13.3. Ngưỡng và hành động

Khi service vượt budget, IDP có thể:

1. Cảnh báo owner và platform team.
2. Hiển thị nguồn tăng chi phí theo signal và dimension.
3. Đề xuất giảm log verbosity, loại bỏ field lớn hoặc sửa cardinality.
4. Áp dụng sampling theo policy đã công bố.
5. Yêu cầu approval cho debug mode hoặc retention mở rộng.
6. Giữ nguyên telemetry bắt buộc cho security và SLO.

Không nên âm thầm drop telemetry khi vượt budget. Cần cảnh báo và metric về dropped data để owner biết mức độ quan sát đã bị suy giảm.

## 14. Chính sách theo service và environment

Một policy observability có thể được định nghĩa theo service tier, environment và data classification.

Ví dụ:

~~~yaml
apiVersion: observability.platform.example/v1
kind: TelemetryPolicy
metadata:
  serviceId: svc-order
spec:
  classification: internal
  signals:
    logs:
      allowedFields:
        - timestamp
        - severity
        - service.name
        - trace_id
        - error.code
      retention:
        hot: 7d
        warm: 21d
      successSampling: 0.25
    metrics:
      allowedLabels:
        - service
        - environment
        - region
        - route_template
        - status_class
      cardinalityBudget: 50000
      rawRetention: 15d
      aggregateRetention: 180d
    traces:
      retention: 5d
      headSampling: 0.05
      keepErrors: true
      maxAttributeBytes: 4096
    profiles:
      enabled: false
  cost:
    monthlyBudget: 1200
    currency: USD
~~~

Đây là schema minh họa. Giá trị thực tế cần dựa trên backend, SLO, criticality và chính sách tổ chức. Policy phải được version hóa, có owner và được validate trước khi áp dụng. Không nên cho service owner tự hạ retention của audit/security telemetry hoặc mở quyền truy cập vượt phạm vi.

### 14.1. Profile theo tier

IDP có thể cung cấp profile:

| Profile | Mục đích | Logs | Metrics | Traces | Retention |
|---|---|---|---|---|---|
| Basic | Development và service ít critical | Error + operational summary | SLI cơ bản | Sampling thấp | Ngắn |
| Standard | Service production thông thường | Structured logs | Golden signals | Head/tail sampling | Trung bình |
| Critical | Dịch vụ có SLO nghiêm ngặt | Error và audit tách riêng | SLI/SLO đầy đủ | Giữ lỗi và latency cao | Theo policy |
| Investigation | Điều tra có thời hạn | Debug chi tiết đã sanitize | Độ phân giải cao | Sampling tăng có kiểm soát | TTL ngắn |

Investigation profile cần tự hết hạn và tự quay về cấu hình bình thường. Việc bật debug không nên tự động mở rộng quyền đọc telemetry.

## 15. Pipeline telemetry và các điểm kiểm soát

Một pipeline quan sát tham khảo:

~~~mermaid
flowchart LR
    A["Application SDKs"] --> B["Source-side filtering"]
    B --> C["Local/Regional Collector"]
    C --> D["Redaction and validation"]
    D --> E["Sampling and aggregation"]
    E --> F["Tenant routing and access policy"]
    F --> G["Telemetry backend"]
    G --> H["Query, dashboard and alert"]
    F --> I["Cost and usage accounting"]
    D --> J["Drop/quarantine metrics"]
~~~

Mỗi lớp cần có trách nhiệm:

- SDK/application: chỉ tạo field cần thiết, không ghi secret và áp dụng schema.
- Collector: validate, enrich metadata tin cậy, redaction bổ sung, batch và sampling.
- Gateway: xác thực sender, phân tenant, áp dụng quota và routing.
- Backend: mã hóa, access control, retention, query isolation và audit.
- Portal: hiển thị usage, policy, SLO và cost attribution.

### 15.1. Buffer và retry

Collector có thể buffer dữ liệu khi backend chậm hoặc mất kết nối. Buffer trên disk có thể lưu telemetry lâu hơn dự kiến và chứa dữ liệu nhạy cảm. Cần mã hóa storage, giới hạn TTL, giới hạn dung lượng và quyền truy cập.

Khi retry, tránh tạo duplicate volume hoặc giữ dữ liệu vượt retention. Cần có backpressure và dropped-data metrics. Nếu pipeline bị nghẽn, ứng dụng không nên bị block vô hạn vì telemetry.

### 15.2. Multi-tenant isolation

Trong IDP nhiều tenant, routing phải gắn với tenant identity từ nguồn tin cậy. Không dựa vào tenant label do workload tự gửi nếu workload có thể giả mạo. Gateway cần xác thực workload identity rồi ánh xạ sang tenant/service scope.

Backend query cần đảm bảo người dùng tenant A không truy vấn được telemetry tenant B. Access control phải được thực thi cả ở API, index/dataset và export path.

## 16. Kiểm soát chi phí mà không làm mất SLO

Chi phí cần được tối ưu theo mục đích sử dụng. Một metric được dùng cho alert SLO cần độ tin cậy khác với debug log chỉ dùng khi điều tra.

Các câu hỏi trước khi giảm dữ liệu:

- Tín hiệu này phục vụ alert, SLO, debug, audit hay analytics?
- Ai sử dụng và quyết định nào dựa trên nó?
- Độ phân giải tối thiểu cần thiết là bao nhiêu?
- Bao lâu sau incident mới cần dữ liệu?
- Có thể aggregate hoặc sampling mà không làm sai kết luận không?
- Có dữ liệu khác thay thế với chi phí thấp hơn không?
- Việc drop có tạo khoảng trống trong incident investigation không?

### 16.1. Tối ưu từ nguồn

Các thay đổi thường hiệu quả:

- Giảm log success lặp lại.
- Chuyển log message tự do sang structured fields có kích thước nhỏ.
- Loại bỏ payload và header không cần thiết.
- Dùng route template thay URL cụ thể.
- Giảm metric labels và loại identifier duy nhất.
- Giảm scrape frequency với metric ít thay đổi.
- Chọn span instrumentation có giá trị.
- Chỉ bật profiling chi tiết khi có mục đích.

### 16.2. Tối ưu ở collector/backend

- Batch và compression.
- Sampling theo service tier và error status.
- Aggregation/downsampling.
- Drop attribute không được phép.
- Partition theo tenant và retention class.
- Tách hot/warm/cold storage.
- Cache query và dùng recording rules.
- Giới hạn dashboard refresh.

### 16.3. Không đánh đổi audit và security signal

Không sampling hoặc rút ngắn retention của audit records, security events hay dữ liệu bắt buộc theo policy chỉ để đạt budget. Nếu chi phí vượt ngưỡng, cần tối ưu cách lưu, phân lớp và access thay vì âm thầm bỏ bằng chứng.

## 17. Xử lý sự cố rò rỉ dữ liệu trong telemetry

Nếu phát hiện secret hoặc PII đã đi vào logs/traces/metrics, cần xử lý như một data incident.

Runbook tham khảo:

1. Xác định loại dữ liệu, service, signal, backend và thời gian bị ảnh hưởng.
2. Dừng nguồn phát sinh hoặc tạm thời loại bỏ field/pipeline liên quan.
3. Nếu có credential/token, thu hồi hoặc rotate ngay theo quy trình.
4. Xác định các bản sao: collector buffer, queue, primary backend, replica, export, dashboard và backup.
5. Hạn chế quyền truy cập và bảo toàn audit cần thiết.
6. Đánh giá phạm vi người dùng hoặc hệ thống có thể đã truy cập.
7. Thực hiện deletion/redaction theo khả năng backend và yêu cầu privacy.
8. Ghi nhận giới hạn xóa trong backup/archive nếu còn tồn tại.
9. Sửa instrumentation, schema và test redaction.
10. Xác minh bằng canary/test payload rằng dữ liệu không còn xuất hiện.
11. Thông báo owner, security/privacy và compliance theo quy trình.

Không nên chỉ xóa dashboard hoặc che dữ liệu ở giao diện. Raw data, index, export và backup có thể vẫn còn.

### 17.1. Khi telemetry backend bị truy cập trái phép

Thu thập audit log truy cập, xác định principal và dataset, thu hồi token, giới hạn export, kiểm tra saved queries và dashboard sharing. Nếu backend có cross-tenant exposure, cần đánh giá toàn bộ tenant bị ảnh hưởng chứ không chỉ service đầu tiên phát hiện.

## 18. Governance và vòng đời chính sách

Chính sách observability cần có owner và quy trình thay đổi. Một policy có thể được định nghĩa ở cấp tổ chức, sau đó service profile bổ sung các yêu cầu cụ thể trong giới hạn cho phép.

Các thành phần governance:

- Data classification taxonomy.
- Allowed/denied attribute schema.
- Retention class và deletion rule.
- Access role và purpose limitation.
- Sampling/aggregation policy.
- Cost budget và attribution rule.
- Exception process.
- Policy version và effective date.
- Audit và periodic review.

### 18.1. Ngoại lệ có thời hạn

Một team có thể cần debug log chi tiết trong một incident. Exception cần:

- Incident hoặc change reference.
- Service và environment scope.
- Loại dữ liệu được bật.
- Người phê duyệt.
- Thời gian bắt đầu và tự hết hạn.
- Giới hạn sampling/volume.
- Kế hoạch quay về profile bình thường.

Không cấp quyền thu thập payload nhạy cảm chỉ vì cần debug nhanh. Nếu cần xem dữ liệu nghiệp vụ, dùng hệ thống có quyền truy cập và audit riêng.

### 18.2. Rà soát định kỳ

Định kỳ đánh giá:

- Field nào không còn được sử dụng?
- Service nào vượt budget hoặc cardinality budget?
- Retention có dài hơn mục đích không?
- Có dataset nào không còn owner?
- Dashboard/query nào không được dùng?
- Có quyền truy cập rộng hơn nhu cầu?
- Policy exception nào đã hết hạn nhưng chưa thu hồi?

## 19. Metrics đánh giá năng lực quản lý telemetry

| Chỉ số | Ý nghĩa |
|---|---|
| Telemetry ingestion volume | Khối lượng ingest theo signal/service |
| Sensitive data detection rate | Tỷ lệ record bị phát hiện có field nhạy cảm |
| Redaction success rate | Tỷ lệ test payload được sanitize đúng |
| Policy violation count | Số record hoặc pipeline vi phạm schema |
| Retention compliance | Tỷ lệ dataset tuân thủ retention |
| Deletion completion time | Thời gian hoàn tất yêu cầu xóa |
| Access review coverage | Tỷ lệ dataset được rà soát quyền |
| Metric cardinality | Số series và tốc độ tăng |
| Trace sampling ratio | Tỷ lệ trace giữ lại theo policy |
| Dropped telemetry rate | Tỷ lệ dữ liệu bị drop do quota/backpressure |
| Observability cost per service | Chi phí theo service và signal |
| Cost per environment-hour | Chi phí quan sát theo thời gian môi trường |
| SLO signal completeness | Mức đầy đủ dữ liệu phục vụ SLI/SLO |

Không tối ưu một chỉ số riêng lẻ. Ví dụ dropped telemetry rate thấp không có nghĩa hệ thống tốt nếu ingestion cost quá cao; cost thấp cũng không tốt nếu SLO signal completeness giảm.

## 20. Ví dụ end-to-end: order-api phát telemetry an toàn

Giả sử order-api chạy trên production và xử lý thông tin đơn hàng. Service cần logs, metrics và traces để đo latency, error rate và dependency health.

**Bước 1: Chọn data schema.** Application team định nghĩa các field được phép: operation, error code, route template, status class, duration và trace ID. Raw request body, authorization header, email và payment details bị cấm.

**Bước 2: Instrumentation.** SDK tạo spans theo operation. Logging library chỉ ghi structured fields. Metrics dùng route template và status class, không dùng order ID hoặc customer ID làm label.

**Bước 3: Source-side sanitization.** Ứng dụng loại bỏ query string nhạy cảm, không ghi token và lọc baggage từ request bên ngoài.

**Bước 4: Collector policy.** Collector kiểm tra schema, loại field cấm, thêm service/environment metadata từ workload identity và áp dụng trace sampling.

**Bước 5: Backend routing.** Gateway xác thực workload, gắn tenant scope và gửi dữ liệu tới dataset production có access control.

**Bước 6: Retention.** Error logs giữ hot 7 ngày và warm 21 ngày theo policy nội bộ; raw metrics giữ 15 ngày, aggregate metrics giữ 180 ngày; traces giữ 5 ngày với sampling ưu tiên lỗi. Audit events đi theo pipeline riêng.

**Bước 7: Cost attribution.** Usage được phân bổ cho team Commerce theo signal type. Dashboard cho thấy logs chiếm phần lớn ingestion và metrics cardinality đang tăng.

**Bước 8: Tối ưu.** Team giảm success log lặp lại, sửa route label, giữ nguyên error telemetry và SLO metrics. Chi phí giảm mà không làm mất tín hiệu cảnh báo.

**Bước 9: Incident.** Nếu phát hiện token trong một exception, team dừng nguồn phát sinh, rotate token, xác định các bản sao và thực hiện deletion theo runbook.

~~~mermaid
sequenceDiagram
    participant App as order-api
    participant SDK as Telemetry SDK
    participant OTel as OTel Collector
    participant GW as Telemetry Gateway
    participant Store as Observability Backend
    participant IDP as IDP Policy and Cost
    App->>SDK: Emit log, metric and span
    SDK->>SDK: Source-side filtering
    SDK->>OTel: Export sanitized telemetry
    OTel->>OTel: Validate, redact and sample
    OTel->>GW: Batch with trusted service identity
    GW->>GW: Enforce tenant and quota policy
    GW->>Store: Route to approved dataset
    GW->>IDP: Usage and dropped-data metrics
    Store-->>IDP: Retention and storage usage
    IDP-->>App: Policy and cost feedback
~~~

## 21. Những sai lầm thường gặp

- **Log toàn bộ request/response:** dễ làm lộ PII, secret và dữ liệu nghiệp vụ.
- **Chỉ redaction ở giao diện:** raw data vẫn còn trong backend và export.
- **Dùng regex làm lớp bảo vệ duy nhất:** bỏ sót secret có định dạng tùy ứng dụng.
- **Hash email bằng hash thường:** có thể dò ngược bằng dictionary hoặc brute force.
- **Đưa user ID hoặc request ID vào metric labels:** cardinality tăng mạnh và có thể lộ hành vi.
- **Propagate baggage không kiểm soát:** dữ liệu từ client có thể lan qua nhiều service.
- **Coi sampling là bảo mật:** record được giữ vẫn có thể chứa dữ liệu nhạy cảm.
- **Dùng chung retention cho mọi signal:** audit, debug log, metrics và traces có mục đích khác nhau.
- **Không tính collector buffer và backup:** dữ liệu đã xóa ở backend vẫn có thể còn bản sao.
- **Bật debug vô thời hạn:** volume và rủi ro tăng mà không có owner.
- **Âm thầm drop khi vượt budget:** developer không biết dữ liệu quan sát bị thiếu.
- **Chỉ tối ưu chi phí ingest:** bỏ qua query, cardinality, egress, storage và collector overhead.
- **Không gắn owner/cost center:** không thể phân bổ chi phí hoặc xử lý vi phạm.
- **Dùng application logs làm audit trail:** sampling hoặc retention có thể làm mất bằng chứng.

## 22. Checklist thiết kế

Trước khi bật telemetry cho một service, hãy xác nhận:

- [ ] Service có owner và mục đích thu thập dữ liệu rõ ràng.
- [ ] Logs, metrics, traces, profiles và events được phân loại riêng.
- [ ] Data classification và allowed-field schema đã được định nghĩa.
- [ ] Không log token, password, cookie, private key hoặc raw payload mặc định.
- [ ] Redaction được thực hiện ở nguồn và có lớp kiểm soát tại collector.
- [ ] Redaction test bao phủ log, trace, baggage, exception và retry.
- [ ] Metrics không dùng identifier có cardinality cao làm label.
- [ ] Trace attributes và baggage được allow-list.
- [ ] Sampling không thay thế redaction và không làm mất SLO/security signals.
- [ ] Dataset có access policy theo service, tenant, environment và purpose.
- [ ] Query, export, admin và delete permissions được tách biệt.
- [ ] Retention có owner, mục đích, hot/warm/cold tier và deletion rule.
- [ ] Backup, buffer, replica và archive nằm trong retention governance.
- [ ] Legal/incident hold có phạm vi và thời hạn.
- [ ] Cost attribution có service/team/environment metadata tin cậy.
- [ ] Có ingestion, cardinality, query và storage budget.
- [ ] Vượt budget có cảnh báo và không âm thầm drop dữ liệu bắt buộc.
- [ ] Có runbook xử lý telemetry leak và unauthorized access.
- [ ] Có metrics về policy, retention, dropped telemetry và cost.
- [ ] Exception có approval, scope và tự hết hạn.

## 23. Lộ trình triển khai trong IDP

Đội nền tảng có thể triển khai theo các giai đoạn:

1. **Kiểm kê telemetry:** xác định service, signal, backend, region, owner và volume hiện tại.
2. **Định nghĩa data classification:** thống nhất loại dữ liệu được phép, hạn chế và cấm.
3. **Chuẩn hóa schema:** cung cấp logging/metrics/tracing libraries và attribute allow-list.
4. **Bảo vệ tại nguồn:** loại bỏ secret, payload và identifier không cần thiết.
5. **Triển khai collector policy:** validation, redaction bổ sung, sampling, batching và tenant routing.
6. **Thiết lập access control:** RBAC/ABAC, export permission, audit và break-glass.
7. **Đặt retention class:** hot/warm/cold, deletion, backup, legal hold và data residency.
8. **Thiết lập cost controls:** ingestion/cardinality budget, showback và usage alerts.
9. **Tích hợp service catalog:** hiển thị owner, policy profile, usage, retention và cost.
10. **Kiểm thử incident:** secret leak, cross-tenant access, collector outage, backpressure và deletion.
11. **Đo lường và cải tiến:** theo dõi chất lượng telemetry, SLO signal completeness, cost và policy compliance.

Nên bắt đầu với một nhóm service đại diện cho các loại dữ liệu và mức criticality khác nhau. Chuẩn hóa schema và redaction trước khi áp dụng retention/cost optimization rộng rãi. Sau đó đưa policy vào Golden Path để service mới có cấu hình observability an toàn ngay từ đầu.

## 24. Kết luận

Quản lý dữ liệu nhạy cảm, thời hạn lưu giữ và chi phí là một phần thiết yếu của application observability trong IDP. Logs, metrics, traces, profiles và events có giá trị vận hành khác nhau, vì vậy cần được phân loại theo mục đích, độ nhạy cảm và vòng đời. Cách bảo vệ hiệu quả bắt đầu từ data minimization và source-side sanitization, sau đó bổ sung validation/redaction tại collector, access control theo tenant và purpose, cùng audit cho truy cập và thay đổi policy.

Retention cần được xác định theo loại tín hiệu, mục đích điều tra, yêu cầu bảo vệ dữ liệu và chi phí; backup, buffer, replica và archive cũng phải nằm trong governance. Sampling, aggregation, cardinality control và cost allocation giúp kiểm soát tăng trưởng nhưng cần bảo toàn SLI/SLO, security và audit signals. Khi IDP cung cấp schema, policy profile, usage visibility và runbook chuẩn, các nhóm có thể quan sát hệ thống hiệu quả mà vẫn giảm rủi ro dữ liệu và chi phí.
