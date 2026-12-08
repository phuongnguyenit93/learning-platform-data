# Giữ thông tin nhạy cảm ngoài tiêu đề, trường hiển thị và liên kết chia sẻ

## 1. Mục tiêu bài học

Trong chương **Hiển thị log** của module **OBSERVABILITY_VISUALIZATION_GRAFANA**, Grafana giúp truy vấn và trực quan hóa logs từ Loki hoặc nguồn tương thích, đối chiếu với metrics từ Prometheus và traces từ Tempo. Logs chứa ngữ cảnh hữu ích để tìm nguyên nhân sự cố, nhưng cũng có thể vô tình chứa mật khẩu, token, cookie, dữ liệu cá nhân, thông tin khách hàng hoặc chi tiết nội bộ. Vì vậy, thiết kế Logs panel cần trả lời hai câu hỏi: **người vận hành có đủ thông tin để điều tra không, và dữ liệu nào đang bị đưa ra bề mặt hiển thị/chia sẻ?**

Bài này tập trung vào việc giữ thông tin nhạy cảm ngoài **dashboard/panel titles, displayed fields, Log Details và các liên kết chia sẻ**. Trọng tâm là giảm dữ liệu nhạy cảm ngay từ nơi tạo log, kiểm soát những gì được ingest và hiển thị, bảo vệ quyền truy cập, và ngăn URL/export/screenshot vô tình làm lộ dữ liệu.

Sau bài học, người học có thể:

1. Nhận diện secrets, dữ liệu cá nhân, dữ liệu tài chính, thông tin vận hành nội bộ và các định danh có thể liên kết tới người dùng.
2. Phân biệt **không ghi dữ liệu**, **redaction trước ingest**, **lọc khi query** và **ẩn khi hiển thị**.
3. Thiết kế log schema theo allowlist, tránh đưa secret vào message, labels, parsed fields, structured metadata hoặc trace attributes.
4. Chọn labels có cardinality thấp và không nhạy cảm; hiểu vì sao structured metadata cũng cần được bảo vệ.
5. Đặt dashboard title, panel title, description, legend và displayed fields theo nguyên tắc tối thiểu cần thiết.
6. Kiểm soát Log Details, field statistics, Log Context, download và data links.
7. Chia sẻ dashboard theo quyền, không đưa secrets/PII vào query string, variable values hoặc URL.
8. Áp dụng RBAC, datasource permissions, tenant isolation, retention và quy trình ứng phó khi phát hiện log đã lộ dữ liệu.
9. Kiểm thử bằng dữ liệu giả lập và tài khoản có quyền tối thiểu trước khi đưa dashboard vào sử dụng.

> **Phạm vi:** ví dụ trong bài dùng dữ liệu giả lập và giá trị thay thế, không dùng thông tin xác thực thật. Tên menu và tính năng chia sẻ/phân quyền có thể khác theo phiên bản Grafana, edition và cấu hình tổ chức. Ẩn một trường trong giao diện không xóa dữ liệu khỏi Loki và không thay thế quyền truy cập ở backend.

## 2. Vì sao logs là bề mặt có nguy cơ lộ dữ liệu?

Log được tạo ở nhiều tầng: ingress, API gateway, ứng dụng, thư viện, database client, worker, collector và hạ tầng. Một dòng log có thể chứa:

- **Secrets:** password, API key, access/refresh token, private key, cookie, session ID, chuỗi kết nối có thông tin xác thực, header Authorization.
- **Thông tin cá nhân:** tên, email, số điện thoại, địa chỉ, ngày sinh, định danh cá nhân hoặc IP gắn với một người trong ngữ cảnh cụ thể.
- **Dữ liệu tài chính/thanh toán:** số tài khoản, mã giao dịch, dữ liệu thẻ hoặc thông tin thanh toán.
- **Dữ liệu nhạy cảm theo lĩnh vực:** hồ sơ sức khỏe, thông tin nhân sự, dữ liệu trẻ em hoặc dữ liệu được tổ chức phân loại hạn chế.
- **Thông tin nội bộ:** hostname, topology, tên tenant, endpoint quản trị, đường dẫn nội bộ, phiên bản dễ bị khai thác, cấu hình bảo mật.
- **Định danh có thể liên kết:** trace ID, request ID, order ID, customer ID, device ID. Chúng không nhất thiết là bí mật xác thực, nhưng có thể giúp liên kết hoạt động hoặc truy ngược tới dữ liệu cá nhân.

Một log line có thể không chứa password nhưng vẫn tiết lộ khách hàng nào gọi endpoint nào, ở thời điểm nào và gặp lỗi gì. Rủi ro phụ thuộc **loại dữ liệu, khả năng liên kết, người có quyền đọc và thời gian lưu giữ**.

### 2.1. Phân loại trước khi thiết kế field

| Nhóm dữ liệu | Ví dụ | Cách xử lý mặc định |
|---|---|---|
| Công khai/không nhạy cảm | Tên event chuẩn, HTTP status group, service name đã được duyệt | Có thể ghi theo schema |
| Nội bộ vận hành | Environment, cluster, route template, version | Ghi khi cần, giới hạn người xem theo chính sách |
| Định danh liên kết | Trace ID, request ID, order ID, account reference | Chỉ ghi khi có mục đích điều tra; hạn chế hiển thị/chia sẻ |
| Dữ liệu cá nhân | Email, số điện thoại, địa chỉ, IP trong ngữ cảnh cá nhân | Loại bỏ hoặc giảm định danh; chỉ giữ khi có căn cứ và quyền phù hợp |
| Bí mật xác thực | Password, token, cookie, API key, private key | **Không ghi log**; nếu đã ghi, xử lý như sự cố lộ secret |
| Dữ liệu bị hạn chế cao | Dữ liệu thanh toán, sức khỏe, định danh pháp lý | Không đưa vào logs vận hành trừ khi được phê duyệt và có kiểm soát chuyên biệt |

Đây là phân loại kỹ thuật gợi ý. Tổ chức cần dùng chính sách phân loại dữ liệu, yêu cầu hợp đồng và quy định áp dụng cho hệ thống của mình. Không tự kết luận rằng một loại dữ liệu được phép ghi chỉ vì nó không phải password.

### 2.2. Threat model: dữ liệu có thể lộ ở đâu?

~~~mermaid
flowchart TD
    A[Ứng dụng / thư viện tạo log] --> B[Agent / Collector]
    B --> C[Loki hoặc log backend]
    C --> D[Grafana Explore / Logs panel]
    D --> E[Log Details / Context / field stats]
    D --> F[Dashboard title / description / legend]
    D --> G[Data link / Share URL]
    E --> H[Copy / Download / Screenshot]
    G --> H
    H --> I[Ticket / chat / email / browser history]
~~~

Mỗi bước có thể tạo một bản sao hoặc bề mặt truy cập mới. Nếu secret đã được lưu trong Loki, chỉ ẩn nó ở Grafana không xử lý được các bản sao trong backend, backup, export, ticket hoặc screenshot.

## 3. Nguyên tắc quan trọng: đừng ghi secret ngay từ đầu

**Không ghi dữ liệu nhạy cảm không cần thiết** là biện pháp hiệu quả nhất. Redaction sau khi ingest hữu ích để giảm hiển thị hoặc xử lý dữ liệu đã phát sinh, nhưng không tốt bằng ngăn dữ liệu đi vào hệ thống log.

### 3.1. Dùng allowlist cho log schema

Thay vì ghi toàn bộ request/response object rồi cố xóa các field nhạy cảm, hãy xác định rõ những field được phép ghi:

- Event name đã chuẩn hóa.
- Service và environment theo danh mục nội bộ.
- HTTP method, route template, status code.
- Duration và retry count.
- Error type hoặc mã lỗi đã chuẩn hóa.
- Trace context nếu có mục đích điều tra và quyền truy cập phù hợp.

Không serialize nguyên request headers, request body, response body, session object hoặc database record vào logs. Một thư viện debug có thể ghi object đầy đủ dù đoạn code ứng dụng không chủ ý làm vậy; cần kiểm tra cả framework, middleware và exception handler.

### 3.2. Ví dụ log an toàn hơn

Một record minh họa có thể giữ đủ thông tin vận hành:

~~~json
{
  "timestamp": "2026-12-08T03:15:22.481Z",
  "level": "error",
  "service": "checkout",
  "environment": "prod",
  "event": "payment_authorization_failed",
  "route": "/checkout",
  "method": "POST",
  "status_code": 503,
  "duration_ms": 840,
  "error_type": "UpstreamTimeout",
  "provider": "payment-provider-a",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736"
}
~~~

Record này không ghi authorization header, cookie, payment credentials hoặc request body. **trace_id** là định danh tương quan, không phải token đăng nhập; tuy vậy nó vẫn có thể liên kết tới hoạt động nội bộ nên chỉ chia sẻ trong phạm vi được phép.

### 3.3. Nếu bắt buộc ghi một định danh

1. Dùng **opaque event ID** hoặc correlation ID được thiết kế cho mục đích vận hành.
2. Nếu cần đối chiếu một đối tượng nghiệp vụ, cân nhắc mã tham chiếu đã được tổ chức phê duyệt thay vì email/số tài khoản trực tiếp.
3. Nếu cần pseudonymization, dùng cơ chế có khóa và quản trị tập trung; không tự hash tùy tiện rồi coi là ẩn danh. Hash giá trị ít biến thiên có thể bị dò ngược.
4. Lưu mapping giữa mã giả và danh tính thật trong hệ thống riêng có quyền hạn chặt chẽ.

Không đưa dữ liệu cá nhân vào labels chỉ vì muốn tìm kiếm nhanh hơn. Hãy đánh giá mục đích, khả năng tái nhận dạng và chính sách lưu trữ trước.

## 4. Redaction: xử lý ở nguồn, collector và query khác nhau

Redaction là loại bỏ hoặc thay thế một phần dữ liệu nhạy cảm. Vị trí thực hiện quyết định dữ liệu gốc có được lưu hay không.

| Lớp | Thời điểm | Có bảo vệ dữ liệu lưu trong Loki? | Vai trò |
|---|---|---|---|
| **Application/source sanitization** | Trước khi phát log | Có, nếu mọi đường ghi đều được kiểm soát | Tốt nhất; ngăn secret rời khỏi ứng dụng |
| **Collector/agent redaction** | Trước khi gửi tới Loki | Có đối với dữ liệu đi qua pipeline đó | Lớp phòng vệ bổ sung, cần kiểm tra mọi route ingest |
| **Query-time filtering/formatting** | Khi truy vấn | Không; dữ liệu gốc vẫn được lưu | Giảm kết quả hoặc thay cách trình bày |
| **Grafana display settings** | Khi render UI | Không; người có quyền khác vẫn có thể truy vấn/export | Giảm phơi bày trên một panel |
| **Access control** | Khi người dùng truy cập | Không tự xóa dữ liệu, nhưng giới hạn ai đọc được | Bắt buộc để bảo vệ dữ liệu đã lưu |

### 4.1. Redact tại ứng dụng

Đây là vị trí ưu tiên vì ứng dụng biết ngữ cảnh và loại dữ liệu. Ví dụ:

- Không log field password, authorization, cookie hoặc refresh_token.
- Không log nguyên payload thanh toán; chỉ ghi event type và kết quả đã chuẩn hóa.
- Không log URL chứa ID động; dùng route template.
- Không ghi exception object có thể chứa connection string hoặc header.
- Chỉ log các thuộc tính allowlist đã được review.

Nếu cần ghi nhận việc một credential tồn tại, có thể ghi cờ boolean hoặc loại credential, không ghi giá trị:

~~~json
{
  "event": "credential_validation_failed",
  "credential_type": "service_token",
  "credential_present": true,
  "failure_reason": "expired"
}
~~~

### 4.2. Redact tại collector

Collector/agent như Grafana Alloy hoặc OpenTelemetry Collector có thể xử lý log trước khi gửi tới backend, tùy pipeline và phiên bản:

- Parse JSON để nhận diện field cần bỏ hoặc thay thế.
- Xóa header/field nhạy cảm theo allowlist/denylist đã kiểm tra.
- Chuẩn hóa severity, timestamp và tên field.
- Giữ labels cần thiết và chuyển thuộc tính có cardinality cao sang structured metadata khi backend hỗ trợ.

Hãy kiểm thử mọi loại input: JSON, logfmt, plain text, multiline stack trace và log từ thư viện. Một regex chỉ bắt được tên field token có thể bỏ sót accessToken, Authorization: Bearer, biến thể chữ hoa/thường hoặc dữ liệu nằm trong object lồng nhau.

**Cấu hình minh họa về ý nghĩa, không phải cú pháp Alloy/OTel có thể copy chạy:**

~~~text
parse record
remove fields: password, authorization, cookie, refresh_token
replace approved personal identifiers with approved pseudonymous references
forward only allowlisted attributes
~~~

Không coi collector redaction là lý do để ứng dụng tiếp tục log secret. Collector có thể bị bypass bởi một đường ingest khác, và lỗi parser có thể khiến field không được redact.

### 4.3. Query-time filter không phải redaction lưu trữ

~~~logql
{service_name="checkout", environment="prod"}
| json
| level="error"
~~~

Query này chỉ lọc log theo field level. Nó không xóa password khỏi raw line. line_format có thể tạo dòng hiển thị đã rút gọn, nhưng người có quyền query raw data vẫn có thể xem nội dung gốc.

Không dùng line_format, displayed fields hoặc transformations để tuyên bố rằng secret đã được xóa khỏi Loki.

## 5. Labels, parsed fields và structured metadata đều cần kiểm soát

Loki phân biệt indexed stream labels, parsed fields và structured metadata. **Không có lớp nào tự động an toàn chỉ vì nó không hiển thị trong panel.**

| Vị trí dữ liệu | Ví dụ | Rủi ro | Cách xử lý |
|---|---|---|---|
| Indexed labels | service, environment, cluster | Lộ topology; cardinality nếu có ID động | Chỉ chọn labels được duyệt, ít giá trị |
| Parsed fields | email, status, duration, trace ID | Có thể lộ trong Log Details/filters | Parse khi cần; không hiển thị field nhạy cảm |
| Structured metadata | pod, trace ID, tenant attribute | Không index như label nhưng vẫn query được | Phân loại và giới hạn quyền như dữ liệu log |
| Raw log line | message, stack trace, request payload | Có thể chứa secret/PII đầy đủ | Sanitize tại nguồn/collector |

### 5.1. Indexed labels không phải nơi chứa định danh cá nhân

Ví dụ labels phù hợp thường có thể gồm:

~~~text
{service_name="checkout", environment="prod", cluster="cluster-a"}
~~~

Tránh:

- user_email, customer_name, account_number.
- session_id, request_id, trace_id làm stream labels.
- URL đầy đủ chứa query string hoặc ID động.
- Nội dung error message làm label.

Những label có cardinality cao vừa làm Loki tốn tài nguyên, vừa làm nhiều định danh xuất hiện trong metadata/query UI.

### 5.2. Structured metadata không phải vùng bí mật

Structured metadata tránh index cardinality cao nhưng vẫn được gắn với record và có thể xuất hiện trong kết quả truy vấn/Log Details. Không đưa password, token hoặc PII vào đây với lý do “không phải label”.

Nếu dùng trace ID hoặc request ID làm structured metadata, giới hạn quyền đọc log và link tới trace tương ứng. Nếu hệ thống có multi-tenant, bảo đảm metadata không làm lộ tenant khác qua truy vấn hoặc liên kết.

### 5.3. Field parser không bảo vệ raw log

LogQL json tạo extracted fields tại query time. Khi không hiển thị field email, raw JSON có thể vẫn chứa email. Một người khác chạy query không có filter/formatter có thể nhìn thấy nó nếu có quyền đọc stream.

## 6. Giữ thông tin nhạy cảm ngoài titles, descriptions và legends

Dashboard title, panel title, description và legend thường xuất hiện trong danh sách dashboard, tab trình duyệt, screenshot, notification hoặc liên kết chia sẻ. Chúng cần ngắn gọn và không chứa thông tin nhạy cảm.

### 6.1. Ví dụ tên an toàn hơn

| Tránh dùng | Có thể dùng |
|---|---|
| Payment failed for Nguyen Van A - account 0088... | Checkout — payment authorization errors |
| Customer email login trace | Identity service — authentication failures |
| Token value expired on prod | API gateway — credential validation failures |
| Order ID and user ID | Order processing — timeout events |
| Incident for VIP customer at 03:15 | Checkout — production incident review |

Không đưa vào title:

- Email, tên đầy đủ, số điện thoại, account/order/customer ID.
- Token, cookie, password, API key hoặc giá trị từ request.
- Trace ID/request ID nếu link công khai hoặc title có thể xuất hiện ở nơi rộng hơn quyền log.
- Chi tiết lỗ hổng, hostname quản trị hoặc tên tenant nhạy cảm.

### 6.2. Variable interpolation trong title

Dashboard có thể dùng variables trong panel title. Chỉ nội suy các giá trị **đã được duyệt để hiển thị** như environment, service hoặc region. Không nội suy free-text variable có thể chứa email, raw URL, customer ID hoặc dữ liệu do người dùng nhập.

Ví dụ title:

~~~text
Checkout — error logs · environment
~~~

Đây là cách viết minh họa. Trong Grafana có thể nội suy variable vào title theo tính năng hiện có, nhưng cần thử với multi-value và All. Một Text box variable có thể chứa bất kỳ chuỗi nào; không đưa nó vào title, description, legend hoặc link nếu chưa xác thực và giới hạn.

### 6.3. Description và annotations

Description nên mô tả metric/log query đo gì, data source và environment theo cách không tiết lộ endpoint/credentials, ý nghĩa No data và cách drilldown, owner/runbook link nội bộ có kiểm soát.

Không dán stack trace, raw log line, customer context hoặc nội dung ticket vào dashboard description. Annotations của incident cũng cần áp dụng cùng chính sách phân loại dữ liệu như logs.

## 7. Kiểm soát displayed fields và Log Details

Logs visualization có thể hiển thị timestamp, labels, các fields được chọn, raw line, JSON formatting và phần Log Details. Việc chọn field ảnh hưởng **những gì dễ nhìn thấy**, không nhất thiết giới hạn dữ liệu mà người dùng có thể truy vấn.

### 7.1. Chọn displayed fields theo allowlist

| Field | Có nên hiển thị thường xuyên? | Lý do |
|---|---|---|
| timestamp | Có | Xác định thời điểm |
| level | Có | Nhận diện severity |
| service/environment | Có nếu người xem được phép | Xác định phạm vi |
| event/error_type | Có | Phân loại sự kiện |
| route template/status_code | Có khi cần | Điều tra request mà không lộ URL thô |
| duration_ms | Có khi cần | Đánh giá độ trễ |
| trace_id | Chỉ khi có nhu cầu và quyền phù hợp | Định danh nội bộ có thể liên kết |
| email/phone/account number | Không hiển thị mặc định | Dữ liệu cá nhân/định danh |
| authorization/cookie/password | Không ghi; nếu đã có thì không hiển thị | Bí mật xác thực |
| raw request/response body | Không hiển thị mặc định | Có thể chứa dữ liệu không kiểm soát |

### 7.2. Log Details vẫn có thể mở rộng dữ liệu

Người dùng có thể mở Log Details để xem raw log line, labels, parsed fields, structured metadata và các link. Vì vậy:

- Chỉ hiển thị field an toàn trong log list.
- Kiểm tra raw line có chứa dữ liệu bị loại khỏi displayed fields không.
- Kiểm tra field search/stats có làm lộ giá trị nhạy cảm không.
- Không cho rằng field bị bỏ khỏi columns là đã bị xóa khỏi response.
- Quyền đọc logs phải giới hạn từ Grafana/data source/backend, không chỉ từ panel.

### 7.3. Prettify JSON và line formatting

~~~logql
{service_name="checkout", environment="prod"}
| json
| line_format "{{.level}} {{.event}} status={{.status_code}} duration={{.duration_ms}}ms"
~~~

Ví dụ này không hiển thị message/raw payload trong dòng format, nhưng **raw record vẫn còn trong Loki**. Người thiết kế phải kiểm tra raw record, parsed fields và structured metadata với tài khoản có quyền phù hợp.

## 8. Data links và URL: không đưa secret vào query string

Liên kết Grafana thường truyền dashboard variables, time range hoặc field values. URL có thể được lưu trong browser history, proxy/access logs, ticket, chat, analytics hoặc referrer context tùy môi trường. Vì vậy, **không truyền bí mật hoặc dữ liệu cá nhân trong URL**.

### 8.1. Ví dụ URL chỉ mang ngữ cảnh vận hành

~~~text
/d/abc123/checkout-logs?var-environment=prod&var-service=checkout&from=now-30m&to=now
~~~

Ví dụ này truyền các giá trị hữu hạn, đã chuẩn hóa và time range tương đối. Nó không chứa token, email, account ID hay raw log content.

### 8.2. Những gì tuyệt đối không đưa vào URL

- Password, API key, access token, refresh token, cookie, private key.
- Authorization header hoặc credential của data source.
- Email, phone, customer name, account number hoặc dữ liệu thanh toán.
- Raw request body, error stack chứa dữ liệu cá nhân.
- Free-text search có thể chứa thông tin người dùng hoặc secret.

Không đặt token trong query parameter, path segment hoặc fragment. Fragment không gửi như query tới server theo cùng cách, nhưng vẫn có thể tồn tại trong browser history, screenshot và client-side code; nó không phải kho bí mật.

### 8.3. Data link từ trace ID

Trace ID không phải credential, nhưng có thể liên kết đến hoạt động nội bộ và log có quyền hạn. Chỉ tạo link tới Tempo/Explore trong môi trường có xác thực và quyền phù hợp. Tránh biến trace ID thành link công khai hoặc đưa vào title/screenshot không được kiểm soát.

Khi cấu hình data link:

1. Chỉ dùng field đã được phê duyệt.
2. Encode URL values đúng cách.
3. Không nối raw free-text vào URL.
4. Dùng dashboard UID/data source UID đã được cấu hình, không đưa credential.
5. Kiểm thử với Viewer và tenant đúng.
6. Xác nhận link không vô tình mang các biến nhạy cảm từ dashboard cha.

## 9. Chia sẻ dashboard, snapshot, export và screenshot

“Share” có nhiều dạng và mức rủi ro khác nhau. Cần biết mình đang chia sẻ **cấu hình**, **quyền truy cập** hay **dữ liệu log đã truy vấn**.

| Hình thức | Nội dung có thể lộ | Quy tắc |
|---|---|---|
| Dashboard URL thông thường | UID, variables, time range, cấu trúc panel | Chỉ chia sẻ cho người có quyền; URL không chứa secret |
| Link Explore | Query, labels, time range và có thể field values | Kiểm tra query/variables trước khi gửi |
| Dashboard snapshot | Bản snapshot có thể chứa dữ liệu panel tại thời điểm tạo | Chỉ tạo/chia sẻ nếu được phê duyệt; xem kỹ dữ liệu đã nhúng |
| Public dashboard/shared view | Có thể mở rộng người xem ngoài nhóm tùy cấu hình | Không dùng cho logs nhạy cảm nếu chưa có phê duyệt bảo mật |
| Dashboard JSON export | Query, datasource UID, variable definitions, links, descriptions | Review file trước khi commit/gửi |
| Logs download CSV/JSON | Nội dung log và các field trả về | Xử lý như dữ liệu nhạy cảm; lưu ở nơi có kiểm soát |
| Screenshot | Titles, displayed fields, raw line, tooltip, URL, account context | Rà soát cả nội dung và thanh trình duyệt trước khi chia sẻ |

### 9.1. Dashboard URL không tự cấp quyền

Một URL Grafana thường chỉ trỏ tới dashboard và ngữ cảnh; người mở vẫn cần xác thực/quyền theo cấu hình. Nhưng không được suy ra rằng link “không công khai” luôn an toàn: public dashboard, anonymous access, shared snapshot hoặc reverse proxy có thể thay đổi phạm vi truy cập.

Trước khi gửi:

- Mở link bằng tài khoản người nhận hoặc role tương đương.
- Kiểm tra folder/dashboard permissions và datasource access.
- Xác nhận tenant/environment được chọn.
- Xem query string có dữ liệu ngoài allowlist không.
- Không đính kèm snapshot hoặc export chứa raw logs nếu không cần.

### 9.2. Snapshot và public sharing

Snapshot có thể đóng gói dữ liệu panel để người nhận xem mà không truy vấn backend gốc. Vì vậy, snapshot có thể lưu lại dữ liệu tại thời điểm tạo, kể cả khi dashboard sau đó đổi filter hoặc dữ liệu nguồn hết retention. Chỉ sử dụng snapshot khi chính sách tổ chức cho phép và đã review nội dung.

Public dashboard/shared view có thể mở dữ liệu cho người không có tài khoản Grafana tùy cấu hình/edition. Không dùng chúng để chia sẻ log có thông tin cá nhân, nội bộ hạn chế hoặc trace context nhạy cảm nếu chưa có đánh giá và phê duyệt.

### 9.3. Export và screenshot

CSV/JSON download có thể chứa nhiều field hơn phần cột đang nhìn thấy, tùy thao tác export. Dashboard JSON có thể chứa query, links, variable defaults và mô tả nội bộ. Screenshot có thể lộ:

- Dòng log đang mở trong Log Details.
- Tooltip chứa field không nằm trong columns.
- URL query string.
- Tên tenant, cluster, customer hoặc service nội bộ.
- Tab trình duyệt, user identity hoặc notification.

Trước khi export/chụp, thu hẹp time range, dùng dữ liệu giả lập khi có thể và kiểm tra toàn bộ vùng ảnh/tệp.

## 10. Phân quyền: bảo vệ ở Grafana và backend

Ẩn một field, panel, variable hoặc tab **không phải access control**. Một người có quyền query Loki có thể tạo Explore query khác, mở Log Details hoặc tải dữ liệu nếu backend cho phép.

### 10.1. Áp dụng least privilege

- Cấp quyền theo folder/dashboard và vai trò cần thiết.
- Giới hạn quyền chỉnh sửa, chia sẻ, export và quản lý datasource.
- Dùng datasource credentials/service accounts với quyền đọc tối thiểu.
- Tách datasource hoặc tenant cho môi trường/dữ liệu có ranh giới bảo mật.
- Kiểm tra RBAC và datasource permissions theo edition/version của Grafana.
- Bảo vệ Loki tenant/backend bằng authentication, authorization và network controls.
- Không nhúng credential vào dashboard JSON, variable defaults hoặc URL.

### 10.2. Multi-tenancy và tenant identity

Nếu Loki dùng multi-tenancy, request có thể được định tuyến theo tenant identity/header do datasource/backend cấu hình. Không đưa tenant token hoặc header xác thực vào link chia sẻ. Kiểm tra rằng người dùng Viewer chỉ truy vấn tenant họ được phép và không thể đổi tenant bằng cách sửa variable/URL.

**Data source UID không phải quyền truy cập.** UID xác định nguồn trong Grafana; authorization vẫn cần được thực thi ở Grafana và backend.

### 10.3. Kiểm thử bằng role thực

1. **Viewer hợp lệ:** đọc đúng logs trong tenant được cấp; không thấy dữ liệu ngoài phạm vi.
2. **Viewer không có quyền:** không thể mở folder/datasource/tenant khác bằng cách sửa URL hoặc variable.
3. **Editor:** có thể sửa dashboard trong phạm vi cho phép nhưng không thể xem secret mà backend đã loại/không cấp.

Nếu tất cả users dùng chung một datasource credential quá rộng, quyền folder không nhất thiết đủ để tách dữ liệu ở backend. Cần thiết kế credentials/tenant tương ứng với mô hình quyền.

## 11. Retention, export và bản sao dữ liệu

Sau khi log nhạy cảm đã được ingest, nó có thể tồn tại ở nhiều nơi:

- Loki chunks/index hoặc object storage.
- Replicas, caches và query result caches.
- Backups/snapshots của storage.
- Download trên máy người dùng.
- Ticket, chat, email và screenshot.
- Hệ thống SIEM/analytics khác nhận cùng log.

Redaction trong Grafana không xóa các bản sao này.

### 11.1. Retention phải phù hợp mục đích và chính sách

Chỉ giữ logs trong thời gian cần thiết cho vận hành, điều tra và nghĩa vụ được phê duyệt. Retention ngắn hơn có thể giảm thời gian phơi bày, nhưng không thay thế việc không ghi secret và phân quyền đúng.

Với Loki, retention phụ thuộc schema, storage, compactor và cấu hình tenant/rule theo kiến trúc. Thay đổi retention không đồng nghĩa dữ liệu bị xóa tức thì khỏi mọi bản sao/backup. Hãy dùng quy trình quản trị và kiểm tra kết quả trên storage thực tế.

### 11.2. Khi cần xóa log đã ingest

Quy trình deletion của Loki phụ thuộc phiên bản/cấu hình và cơ chế compactor/delete requests. Không tự sửa object store bằng cách xóa file tùy tiện vì có thể làm index/chunk không nhất quán. Thực hiện theo quy trình vận hành được phê duyệt:

1. Xác định tenant, stream, time range và phạm vi record.
2. Hạn chế quyền truy cập trong thời gian xử lý.
3. Dùng cơ chế deletion được hỗ trợ và xác nhận trạng thái.
4. Xem xét replicas, caches, backups, exports và downstream systems.
5. Ghi lại bằng chứng xử lý mà không sao chép secret vào ticket.

Nếu credential đã lộ, **rotate/revoke credential** ngay theo quy trình, đánh giá nơi đã truy cập và điều tra việc sử dụng trái phép. Xóa log không làm credential cũ mất hiệu lực.

## 12. Phát hiện và ứng phó khi logs đã chứa thông tin nhạy cảm

~~~mermaid
flowchart TD
    A[Phát hiện log có secret/PII] --> B[Hạn chế truy cập và chia sẻ]
    B --> C{Có credential còn hiệu lực?}
    C -->|Có| D[Revoke/rotate theo quy trình]
    C -->|Không| E[Đánh giá loại dữ liệu và phạm vi]
    D --> E
    E --> F[Xác định tenant, time range,<br/>replicas và bản sao]
    F --> G[Redact/delete theo cơ chế được duyệt]
    G --> H[Kiểm tra ticket, export,<br/>snapshot, backup và downstream]
    H --> I[Sửa source/collector và kiểm thử]
~~~

Các bước cần thực hiện:

1. **Không copy lại giá trị bị lộ** vào tin nhắn, ticket hoặc báo cáo.
2. Hạn chế người có thể xem query/log liên quan.
3. Nếu là password/token/key còn hiệu lực, revoke/rotate theo quy trình bảo mật.
4. Xác định dữ liệu đã vào những tenant, streams, time ranges, exports và nơi lưu nào.
5. Thực hiện deletion/redaction theo cơ chế hỗ trợ; xác minh các bản sao có liên quan.
6. Rà soát application, middleware, collector và các đường ingest khác để chặn tái diễn.
7. Kiểm tra audit/access logs theo quyền để xác định phạm vi truy cập.
8. Ghi nhận sự cố bằng mã tham chiếu và loại dữ liệu, không ghi lại secret.

Nếu có dữ liệu cá nhân hoặc dữ liệu thuộc diện hạn chế, chuyển theo quy trình incident/privacy/compliance của tổ chức. Không tự kết luận nghĩa vụ thông báo hoặc thời hạn pháp lý nếu chưa được bộ phận có thẩm quyền xác nhận.

## 13. Thiết kế dashboard Logs an toàn

### 13.1. Bố cục gợi ý

~~~text
Checkout — Production error logs

[Environment: prod] [Service: checkout] [Time: Last 30 minutes]

+-------------------------------------------------------------+
| Error count / rate (aggregate metrics, no customer fields)  |
+-------------------------------------------------------------+
| Time | Level | Event | Route template | Status | Duration   |
+-------------------------------------------------------------+
| [Selected log line — sanitized message]                     |
| Log Details: approved fields only; trace link internal      |
+-------------------------------------------------------------+
| Runbook / Explore link (authenticated, scoped)              |
+-------------------------------------------------------------+
~~~

Không cần hiển thị customer name, email, account number hoặc request body để dashboard hữu ích. Khi cần điều tra theo đối tượng cụ thể, dùng hệ thống nghiệp vụ được cấp quyền và cơ chế lookup phù hợp, không mở rộng log dashboard thành màn hình dữ liệu cá nhân.

### 13.2. Cấu hình panel

1. Dùng Loki stream selector giới hạn service/environment và time range.
2. Chỉ parse field cần cho điều tra, ví dụ level, event, status_code, duration_ms.
3. Đặt displayed fields theo allowlist.
4. Giữ raw message đã sanitize; không bật toàn bộ fields một cách mặc định.
5. Dùng title mô tả loại log và phạm vi, không chứa record values.
6. Kiểm tra Log Details để bảo đảm không có secret trong raw line/metadata.
7. Chỉ bật data links tới dashboard/Tempo đã được xác thực.
8. Hạn chế download nếu người dùng không cần export.

### 13.3. Query minh họa

~~~logql
{service_name="checkout", environment="prod"}
| json
| level=~"warn|error"
| line_format "{{.level}} {{.event}} status={{.status_code}} duration={{.duration_ms}}ms"
~~~

Query chỉ trả về dòng đã format để đọc nhanh. Nó **không chứng minh raw log đã sạch**. Người thiết kế phải kiểm tra raw record, parsed fields và structured metadata với tài khoản có quyền phù hợp.

## 14. Lab: rà soát dữ liệu nhạy cảm trước khi chia sẻ dashboard

### 14.1. Chuẩn bị

Cần:

- Grafana dashboard lab và Loki data source có dữ liệu giả lập.
- Một log JSON đã sanitize, không chứa thông tin xác thực thật.
- Một tài khoản Viewer và một tài khoản Editor trong phạm vi lab.
- Nếu thử trace link, Tempo lab có trace giả lập và quyền truy cập tương ứng.

Không dùng production logs chứa PII/secret làm dữ liệu thực hành. Tạo record tổng hợp với giá trị giả như example.invalid hoặc REDACTED_TEST_VALUE.

### 14.2. Bước 1 — Phân loại fields

Cho record giả lập:

~~~json
{
  "timestamp": "2026-12-08T03:15:22.481Z",
  "level": "error",
  "service": "checkout",
  "environment": "prod",
  "event": "payment_authorization_failed",
  "route": "/checkout",
  "status_code": 503,
  "duration_ms": 840,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "customer_email": "person@example.invalid",
  "authorization": "REDACTED_TEST_VALUE"
}
~~~

Đánh dấu từng field là:

- Hiển thị được: timestamp, level, service/environment, event, route template, status, duration.
- Cần kiểm soát: trace_id.
- Không ingest trong log vận hành: customer_email và authorization.

Đây là bài tập phân loại, không phải khuyến nghị ghi field authorization rồi redact sau. Trong hệ thống thật, hãy loại field đó tại source trước khi phát log.

### 14.3. Bước 2 — Thiết kế record allowlist

Tạo một record sạch chỉ gồm các field đã duyệt. Xác nhận không còn customer email, credential, cookie hoặc raw payload. Nếu cần liên kết trace, giữ trace ID theo chính sách truy cập.

### 14.4. Bước 3 — Ingest và query

1. Gửi record giả lập qua pipeline lab.
2. Chọn stream bằng indexed labels an toàn như service/environment.
3. Parse JSON và xem các field đã được ingest.
4. Kiểm tra Log Details: raw line, labels, parsed fields và structured metadata.
5. Xác nhận field bị loại khỏi source không xuất hiện ở raw line hoặc các nhóm field.

### 14.5. Bước 4 — Rà soát dashboard presentation

1. Đặt title **Checkout — Production error logs**.
2. Chỉ hiển thị timestamp, level, event, route, status và duration.
3. Mở Log Details và kiểm tra raw line.
4. Kiểm tra title/description/legend không nội suy customer values hoặc free-text variables.
5. Kiểm tra data links chỉ truyền environment, service và time range đã chuẩn hóa.

### 14.6. Bước 5 — Rà soát chia sẻ

1. Tạo dashboard URL authenticated trong lab.
2. Kiểm tra query string không chứa secret/PII.
3. Nếu thử snapshot, xem kỹ dữ liệu panel được đóng gói và chỉ dùng môi trường lab.
4. Thử export logs và xác nhận file chỉ chứa dữ liệu giả.
5. Chụp screenshot và rà soát cả tooltip, Log Details, URL và tên tenant.

### 14.7. Bước 6 — Kiểm thử quyền

1. Mở dashboard bằng Viewer có quyền.
2. Mở bằng Viewer không có quyền datasource/folder/tenant.
3. Thử sửa variable hoặc URL để trỏ sang phạm vi không được cấp.
4. Xác nhận backend/Grafana từ chối truy cập; không chỉ dựa vào dropdown bị ẩn.

**Điều kiện hoàn thành:** record nguồn đã sạch, displayed fields đúng allowlist, titles/links không chứa dữ liệu nhạy cảm, export/snapshot được kiểm soát và quyền được kiểm chứng bằng role thực.

## 15. Checklist trước khi publish hoặc chia sẻ

### Nguồn log và ingest

- [ ] Ứng dụng không log password, token, cookie, private key hoặc credential.
- [ ] Request/response body và exception được kiểm tra, không serialize nguyên object.
- [ ] Schema dùng allowlist và route template.
- [ ] Collector redaction là lớp bổ sung, không phải biện pháp duy nhất.
- [ ] Labels có cardinality thấp và không chứa PII/secret.
- [ ] Structured metadata và parsed fields đã được phân loại.

### Dashboard và Log Details

- [ ] Dashboard/panel titles không chứa customer identifiers hoặc raw values.
- [ ] Descriptions/annotations không chứa secrets hoặc stack trace nhạy cảm.
- [ ] Displayed fields chỉ gồm các trường cần thiết.
- [ ] Log Details/raw line đã được kiểm tra; không giả định field ẩn là field đã xóa.
- [ ] Log Context, field statistics và filters không làm lộ dữ liệu vượt quyền.
- [ ] Trace ID/link chỉ được hiển thị trong phạm vi được phép.

### URL, share và export

- [ ] URL không có token, cookie, password, PII hoặc raw search text nhạy cảm.
- [ ] Data links chỉ truyền values allowlist và đã encode.
- [ ] Snapshot/public sharing đã được phê duyệt nếu có sử dụng.
- [ ] Export CSV/JSON và screenshot đã được rà soát.
- [ ] Link được thử bằng tài khoản người nhận.

### Quyền và vòng đời dữ liệu

- [ ] Folder/dashboard/datasource permissions theo least privilege.
- [ ] Backend tenant/auth/network controls đã được xác minh.
- [ ] Viewer không thể sửa URL để vượt tenant boundary.
- [ ] Retention và deletion policy đã được xác định.
- [ ] Có quy trình xử lý secret/PII đã ingest và các bản sao.
- [ ] Có owner chịu trách nhiệm cho schema và kiểm tra định kỳ.

## 16. Bài tập tự kiểm tra

### Bài tập A — Hidden field có an toàn không?

Một Logs panel không hiển thị authorization trong displayed fields, nhưng JSON raw line vẫn chứa header đó. Có thể coi dashboard đã bảo vệ secret chưa?

**Đáp án:** chưa. Người có quyền đọc raw line/Explore có thể xem lại. Cần ngăn ghi secret ở source hoặc redact trước ingest, rồi xử lý dữ liệu đã lưu nếu có.

### Bài tập B — Title có thể làm lộ dữ liệu không?

Panel title được đặt là “Failed payment for customer@example.invalid”. Dù người xem không mở panel, tên vẫn xuất hiện trong dashboard list và screenshot. Cách sửa?

**Đáp án:** dùng title theo loại sự kiện như “Checkout — payment authorization failures”; không đưa định danh khách hàng vào title.

### Bài tập C — Có nên dùng trace ID làm label?

Một nhóm muốn tìm trace nhanh bằng cách đưa trace ID vào indexed label.

**Đáp án:** không nên trong Loki stream labels vì mỗi trace có thể tạo giá trị gần như duy nhất, gây cardinality cao. Dùng parsed field hoặc structured metadata nếu được hỗ trợ, rồi giới hạn quyền truy cập.

### Bài tập D — URL có token

Một data link dùng query parameter token để mở dashboard không cần đăng nhập lại. Vì sao nguy hiểm?

**Đáp án:** URL có thể lưu trong browser history, proxy logs, tickets, chat và các bản sao khác. Authentication phải dùng cơ chế được hỗ trợ, không truyền credential trong URL.

### Bài tập E — Collector redaction đã đủ chưa?

Một pipeline Alloy thay thế field password, nhưng ứng dụng còn một đường gửi logs trực tiếp tới Loki. Rủi ro gì?

**Đáp án:** đường ingest trực tiếp bypass collector redaction; secret vẫn có thể vào Loki. Cần ngăn secret tại source, kiểm soát mọi đường ingest và xác minh raw data.

### Bài tập F — Snapshot và dashboard URL

Người dùng chia sẻ dashboard URL cho đồng nghiệp; người khác tạo snapshot chứa các log records hiện trên panel. Hai hình thức có rủi ro giống nhau không?

**Đáp án:** không. Dashboard URL thường yêu cầu quyền truy cập và query lại nguồn; snapshot có thể chứa dữ liệu panel được đóng gói tại thời điểm tạo. Phải review snapshot riêng.

### Bài tập G — Secret đã được ingest

Một API token còn hiệu lực xuất hiện trong Loki. Chỉ xóa log là đủ không?

**Đáp án:** không. Revoke/rotate credential theo quy trình, hạn chế truy cập, xác định phạm vi và bản sao, xóa theo cơ chế được hỗ trợ, kiểm tra audit/downstream và sửa nguồn phát log.

### Bài tập H — Structured metadata

Nhóm đưa email và token vào structured metadata vì chúng không phải indexed labels. Cách làm này có an toàn không?

**Đáp án:** không. Structured metadata vẫn gắn với record và có thể query/hiển thị; nó không phải vùng bí mật. Không ghi token; loại bỏ hoặc xử lý dữ liệu cá nhân theo chính sách.

### Checklist hoàn thành

- [ ] Nhận diện được nhóm secret, PII, dữ liệu tài chính và định danh liên kết.
- [ ] Phân biệt source redaction, collector redaction, query filtering và display hiding.
- [ ] Thiết kế log schema theo allowlist.
- [ ] Không đưa dữ liệu nhạy cảm vào labels, structured metadata hoặc titles.
- [ ] Chọn displayed fields và Log Details theo nhu cầu tối thiểu.
- [ ] Kiểm soát data links, variables và URL query strings.
- [ ] Phân biệt dashboard URL, snapshot, export và screenshot.
- [ ] Kiểm tra RBAC, datasource permissions và tenant isolation.
- [ ] Hiểu retention/deletion và xử lý bản sao dữ liệu.
- [ ] Biết quy trình ứng phó khi secret đã được ingest.

## 17. Tài liệu tham khảo chính thức

- [Grafana — Logs visualization](https://grafana.com/docs/grafana/latest/panels-visualizations/visualizations/logs/).
- [Grafana — View logs and Log Details](https://grafana.com/docs/grafana/latest/visualizations/simplified-exploration/logs/view-logs/).
- [Grafana — Loki labels](https://grafana.com/docs/loki/latest/get-started/labels/).
- [Grafana Loki — Structured metadata](https://grafana.com/docs/loki/latest/get-started/labels/structured-metadata/).
- [Grafana Loki — Log queries and LogQL](https://grafana.com/docs/loki/latest/query/log_queries/).
- [Grafana — Loki data source configuration](https://grafana.com/docs/grafana/latest/datasources/loki/configure/).
- [Grafana — Manage dashboard links](https://grafana.com/docs/grafana/latest/visualizations/dashboards/build-dashboards/manage-dashboard-links/).
- [Grafana — Share dashboards and panels](https://grafana.com/docs/grafana/latest/visualizations/dashboards/share-dashboards-panels/).
- [Grafana — Dashboard permissions](https://grafana.com/docs/grafana/latest/administration/user-management/manage-dashboard-permissions/).
- [Grafana — Data source permissions](https://grafana.com/docs/grafana/latest/administration/data-source-management/data-source-permissions/).
- [Grafana Loki — Retention](https://grafana.com/docs/loki/latest/operations/storage/retention/).
- [Grafana Alloy — Process logs](https://grafana.com/docs/alloy/latest/reference/components/loki/loki.process/).

**Ghi nhớ:** thông tin nhạy cảm phải được **ngăn ghi vào logs ngay từ nguồn**; collector redaction là lớp bổ sung. Labels, parsed fields và structured metadata đều cần phân loại và kiểm soát. Titles, displayed fields, Log Details, data links, snapshots, exports và screenshots là những bề mặt có thể làm lộ dữ liệu. Ẩn một field không xóa raw record, URL không phải nơi chứa credential, và dashboard permission không thay thế quyền backend/tenant. Thiết kế log dashboard an toàn là giữ đúng dữ liệu cần cho vận hành, loại bỏ phần không cần thiết và xác minh quyền truy cập trên toàn đường đi của dữ liệu.
