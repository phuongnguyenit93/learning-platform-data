# Giới hạn dữ liệu trong URL, headers, truy vấn và ngoại lệ

Telemetry giúp chẩn đoán request và lỗi, nhưng URL, HTTP headers, câu truy vấn và exception có thể chứa token, thông tin cá nhân hoặc dữ liệu nghiệp vụ nhạy cảm. Khi Java Agent hoặc OpenTelemetry SDK ghi các giá trị này vào spans, logs hay attributes, dữ liệu có thể được chuyển qua Collector đến nhiều backend, nơi có chính sách truy cập và thời gian lưu khác nhau.

Cách an toàn là chỉ thu thập dữ liệu cần cho chẩn đoán, ưu tiên allow-list, chuẩn hóa URL thành route template, không ghi secret vào log hoặc span, và lọc bổ sung trước khi export. Collector là lớp phòng vệ thứ hai; dữ liệu nhạy cảm nên được loại bỏ ngay tại ứng dụng trước khi đi vào pipeline telemetry.

## 1. Vì sao URL, headers, truy vấn và exception có rủi ro?

Các trường này thường mang nội dung do người dùng, client hoặc hệ thống bên ngoài kiểm soát:

| Nguồn | Dữ liệu có thể xuất hiện | Rủi ro |
| --- | --- | --- |
| URL path/query | email, mã hồ sơ, access token, search term, session ID | Lộ định danh, thông tin cá nhân hoặc secret |
| HTTP headers | Authorization, Cookie, API key, session token, tenant metadata | Chiếm quyền truy cập hoặc liên kết danh tính |
| Database query | giá trị literal, email, số tài khoản, dữ liệu giao dịch | Lộ dữ liệu nghiệp vụ và thông tin cá nhân |
| Exception message | token, connection string, payload, dữ liệu đầu vào | Lộ secret qua error message |
| Stack trace | SQL, file path, internal host, cấu hình | Tiết lộ cấu trúc hệ thống và dữ liệu trong exception |
| Log body | request/response payload, object serialization | Thu thập quá mức dữ liệu không cần thiết |

Ví dụ một URL như /reset?token=... có thể làm lộ credential dùng một lần. Header Authorization có thể chứa bearer token. Một câu SQL được nối chuỗi có thể chứa email hoặc giá trị thanh toán. Exception từ thư viện HTTP có thể đưa URL đầy đủ hoặc một phần header vào message.

Không nên coi telemetry là dữ liệu vô hại chỉ vì nó phục vụ quan sát hệ thống. Cần áp dụng cùng nguyên tắc phân loại, giảm thiểu, kiểm soát truy cập và thời gian lưu như các hệ thống log/monitoring khác.

## 2. Bắt đầu bằng data minimization

Trước khi bật capture một trường, xác định câu hỏi vận hành mà trường đó giúp trả lời. Nếu chỉ cần biết request đi tới route nào, route template thường đủ; không cần lưu URL đầy đủ hoặc query string.

Một quy trình chọn dữ liệu:

1. Liệt kê các thuộc tính được phát ra bởi Java Agent, SDK và logging framework.
2. Xác định trường nào cần thiết cho debug, SLO hoặc điều tra sự cố.
3. Phân loại trường có thể chứa secret, PII hoặc dữ liệu nghiệp vụ.
4. Chọn allow-list các trường an toàn, có cardinality phù hợp.
5. Loại bỏ hoặc biến đổi các trường còn lại ngay tại nguồn.
6. Dùng Collector để áp dụng policy bổ sung trước khi export.
7. Kiểm tra dữ liệu thực tế ở backend sau thay đổi.

Không thu thập một trường chỉ vì instrumentation có khả năng ghi nó. Mọi attribute nên có mục đích rõ, owner và thời gian cần lưu.

## 3. URL: ưu tiên route template thay URL đầy đủ

URL có thể chứa dữ liệu nhạy cảm ở cả path lẫn query string. Ví dụ:

~~~text
https://api.example.com/customers/alice@example.com/orders?access_token=secret&email=alice@example.com
~~~

Giá trị hữu ích cho tracing thường là route template và method:

~~~text
http.request.method = GET
http.route = /customers/{customerId}/orders
http.response.status_code = 200
~~~

Route template giữ cấu trúc endpoint mà không đưa customer ID hoặc giá trị query vào telemetry. Không dùng URL đầy đủ làm span name vì mỗi giá trị động có thể tạo tên span khác nhau và làm trace khó nhóm.

Các quy tắc thực hành:

- Ưu tiên route template như /orders/{orderId}.
- Không ghi query string nếu không có nhu cầu được phê duyệt.
- Không đưa token, email hoặc dữ liệu tìm kiếm vào span name.
- Nếu cần phân biệt loại truy vấn, chỉ ghi một category có tập giá trị hữu hạn.
- Kiểm tra URL attributes thực tế vì tên trường có thể khác theo phiên bản semantic conventions và instrumentation.

Trong semantic conventions hiện hành, có thể gặp các thuộc tính như url.full, url.path, url.query và http.route. Instrumentation cũ có thể phát http.url hoặc http.target. Hãy kiểm tra payload thực tế và version đang dùng; không giả định mọi phiên bản đều phát cùng một key.

## 4. Query string thường chứa secret

Query string thường được ghi vào access log, proxy log hoặc URL attributes nếu cấu hình instrumentation thu thập URL đầy đủ. Những giá trị có rủi ro gồm:

- access_token, refresh_token, id_token.
- code hoặc state trong OAuth callback.
- email, phone, account hoặc customer identifier.
- Search terms có thể chứa thông tin cá nhân.
- Signed URL hoặc temporary credential.
- Session ID hoặc reset token.

Không nên dựa vào việc đổi tên parameter để bảo vệ dữ liệu. Hãy bỏ query string khỏi telemetry nếu không cần thiết. Nếu chỉ một số tham số được phép, tạo thuộc tính mới từ allow-list ở ứng dụng, thay vì ghi toàn bộ query rồi cố lọc sau.

Ví dụ thông tin nên giữ:

~~~text
url.path = /oauth/callback
http.route = /oauth/callback
oauth.flow = authorization_code
~~~

Không ghi authorization code, state value hoặc token thực tế. Ngay cả một giá trị có thời hạn ngắn cũng có thể bị sử dụng trong cửa sổ hiệu lực nếu bị lộ.

## 5. HTTP headers: mặc định không capture hàng loạt

Headers có thể chứa credential, cookie và thông tin định danh. Các header cần đặc biệt tránh thu thập gồm:

- Authorization và Proxy-Authorization.
- Cookie và Set-Cookie.
- X-API-Key hoặc các header API key riêng.
- X-Auth-Token, session token và CSRF token.
- Header chứa mật khẩu hoặc signed credential.
- Header nội bộ chứa dữ liệu cá nhân hay tenant secrets.

Chỉ bật capture header khi có mục tiêu cụ thể và danh sách allow-list. Ví dụ có thể cần một request ID không nhạy cảm để đối chiếu, nhưng cần xác nhận giá trị đó không chứa dữ liệu cá nhân hoặc token.

OpenTelemetry Java Agent có các tùy chọn capture request/response headers cho một số HTTP instrumentation. Ví dụ minh họa với hai header đã được đánh giá an toàn:

~~~bash
OTEL_INSTRUMENTATION_HTTP_SERVER_CAPTURE_REQUEST_HEADERS=x-request-id
OTEL_INSTRUMENTATION_HTTP_CLIENT_CAPTURE_REQUEST_HEADERS=x-request-id
~~~

Các property này phụ thuộc instrumentation và phiên bản agent. Chỉ cấu hình capture header cụ thể cần thiết; không dùng wildcard hoặc capture toàn bộ headers. Kiểm tra tên option trong tài liệu đúng phiên bản Java Agent và xác nhận dữ liệu đầu ra trước khi triển khai.

Nếu header chứa tenant identifier, cần xem đó có phải dữ liệu nhạy cảm hoặc có thể liên kết ngược đến cá nhân hay không. Tên header không quyết định mức độ an toàn của giá trị.

## 6. Truyền trace context không đồng nghĩa capture mọi header

W3C Trace Context thường dùng traceparent và tracestate để truyền context giữa các service. Đây là headers phục vụ propagation, khác với việc thu thập toàn bộ request headers làm span attributes.

Baggage có thể mang thêm key-value qua ranh giới dịch vụ. Không đưa access token, email, session ID hoặc dữ liệu nhạy cảm vào baggage. Baggage có thể được propagate qua nhiều service và có thể xuất hiện trong telemetry tùy cấu hình instrumentation.

Nguyên tắc:

- Chỉ propagate trace context cần cho tracing.
- Chỉ dùng baggage cho metadata nhỏ, không nhạy cảm và có mục đích rõ.
- Không capture toàn bộ header chỉ để bảo đảm trace propagation.
- Không đưa token vào traceparent, tracestate hoặc baggage.
- Kiểm tra proxy/gateway có xóa hoặc thay đổi header theo chính sách bảo mật hay không.

## 7. Database query: tránh ghi literal parameter values

Database instrumentation có thể ghi thuộc tính mô tả hệ quản trị, operation và câu truy vấn. Các key phụ thuộc semantic conventions và version, ví dụ db.system.name, db.operation.name, db.query.text hoặc key cũ như db.statement.

Câu truy vấn dạng parameterized thường an toàn hơn so với nối trực tiếp giá trị vào SQL:

~~~java
String sql = "SELECT id, status FROM orders WHERE customer_id = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, customerId);
    try (ResultSet result = statement.executeQuery()) {
        // Xử lý kết quả.
    }
}
~~~

Dù dùng prepared statement, hãy kiểm tra instrumentation thực tế có ghi query template hay bind parameter values không. Không giả định mọi driver hoặc instrumentation đều loại bỏ parameter values.

Tránh các pattern sau:

~~~java
String sql = "SELECT * FROM users WHERE email = '" + email + "'";
log.debug("Executing SQL: {}", sql);
~~~

Giá trị email đã bị ghép vào câu truy vấn và có thể xuất hiện trong log hoặc telemetry. Dùng prepared statement và không log SQL đã render với dữ liệu thật.

## 8. Chỉ ghi database metadata cần thiết

Để chẩn đoán, thường chỉ cần:

- Database system hoặc loại driver.
- Operation như SELECT, INSERT, UPDATE.
- Collection/table hoặc namespace nếu policy cho phép.
- Duration, status và error type.
- Một query template đã loại literal values nếu thật sự cần.

Tránh ghi:

- Bind parameters hoặc row data.
- Connection string chứa username/password.
- Database URL có credential.
- Query đầy đủ với literal values.
- Tên bảng/tenant nếu nó tiết lộ dữ liệu nhạy cảm.
- Exception message chứa SQL hoặc connection string.

Nếu cần query text để điều tra hiệu năng, ưu tiên template đã chuẩn hóa và giới hạn quyền truy cập. Query text có thể chứa comment, literal, tên bảng hoặc dữ liệu do ứng dụng ghép vào; cần review trước khi bật capture.

## 9. Exception message và stack trace có thể tiết lộ dữ liệu

Exception hữu ích để tìm nguyên nhân, nhưng message không phải lúc nào cũng an toàn. Thư viện có thể nhúng URL, header, query, payload hoặc connection string vào exception message.

Ví dụ rủi ro:

~~~java
throw new IllegalStateException(
    "Payment failed for card " + cardNumber +
    " using token " + accessToken
);
~~~

Cách tốt hơn là phát error type và mã lỗi nội bộ đã được chuẩn hóa:

~~~java
throw new PaymentGatewayException(
    "Payment authorization failed",
    "PAYMENT_PROVIDER_TIMEOUT"
);
~~~

Khi log lỗi:

~~~java
log.error(
    "Payment authorization failed provider={} errorCode={}",
    providerName,
    errorCode
);
~~~

Nếu cần stack trace để debug, chỉ gửi tới log sink có quyền truy cập và retention phù hợp. Kiểm tra message/stack trace của exception thực tế để bảo đảm chúng không chứa token, payload, thông tin thẻ hoặc dữ liệu cá nhân.

OpenTelemetry exception semantic conventions có thể biểu diễn exception type, message và stack trace. Không bật hoặc export các trường này một cách mặc định mà chưa đánh giá dữ liệu có thể chứa.

## 10. Không serialize toàn bộ request/response object vào log

Một lỗi phổ biến là log nguyên object request hoặc response để debug nhanh. Object có thể chứa nested fields, credentials, cookies, personal data và payload lớn. Schema thay đổi theo thời gian cũng khiến việc lọc thủ công dễ bỏ sót field mới.

Thay vì:

~~~java
log.info("Incoming request: {}", objectMapper.writeValueAsString(request));
~~~

Hãy ghi các field đã được chọn:

~~~java
log.info(
    "Order request received channel={} operation={}",
    safeChannel,
    "order.submit"
);
~~~

Tạo một DTO/log view chỉ chứa trường được phép. Không dùng toString() của domain object làm log format nếu không kiểm soát được các field mà nó in ra.

## 11. Cấu hình Java Agent theo allow-list

Java Agent hỗ trợ một số tùy chọn capture HTTP headers cho instrumentation tương ứng. Nên bắt đầu bằng allow-list rỗng hoặc chỉ có trường an toàn cần thiết, sau đó mở rộng qua review.

Ví dụ cấu hình capture một correlation header:

~~~bash
OTEL_INSTRUMENTATION_HTTP_SERVER_CAPTURE_REQUEST_HEADERS=x-request-id
OTEL_INSTRUMENTATION_HTTP_SERVER_CAPTURE_RESPONSE_HEADERS=x-request-id
OTEL_INSTRUMENTATION_HTTP_CLIENT_CAPTURE_REQUEST_HEADERS=x-request-id
~~~

Đây chỉ là ví dụ về cách chọn header, không phải khuyến nghị capture mọi hệ thống. Header có thể được forward đến backend và nhiều người dùng telemetry có thể truy cập nó. Hãy xác minh option name và behavior của agent version, đồng thời kiểm tra xem header có bị ghi thêm vào logs bởi logging framework hay proxy hay không.

Không cấu hình các giá trị như authorization, cookie, set-cookie hoặc api-key vào danh sách capture.

## 12. Lọc bổ sung tại OpenTelemetry Collector

Collector có thể xóa record attributes trước khi export. Ví dụ dùng attributes processor để loại bỏ một số key đã biết:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: url.query
        action: delete
      - key: url.full
        action: delete
      - key: http.url
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: db.query.text
        action: delete
      - key: db.statement
        action: delete

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/sanitize, batch]
      exporters: [otlp/backend]
~~~

Ví dụ minh họa các key có thể cần lọc; chỉ giữ những key thật sự xuất hiện trong telemetry của phiên bản đang dùng. Nếu xóa url.full, vẫn có thể giữ http.route hoặc url.path đã được chuẩn hóa để nhóm request.

Attributes processor chỉ sửa attributes trong record. Nó không tự xóa dữ liệu nằm trong log Body, exception message hoặc một field khác không được action chỉ định. Với logs, cần kiểm tra cả attributes lẫn Body. Với Resource attributes, dùng resource processor riêng nếu cần xử lý metadata ở cấp Resource.

Collector filter là lớp phòng vệ bổ sung. Nếu ứng dụng đã gửi dữ liệu qua một exporter khác hoặc log được ghi ra file trước khi tới Collector, việc xóa tại Collector không thu hồi các bản sao đã phát ra.

## 13. Xử lý log Body và exception bằng policy riêng

Log Body có thể là chuỗi tự do hoặc cấu trúc phức tạp. Xóa một attribute tên authorization không ảnh hưởng đến Body chứa cùng token.

Để bảo vệ Body:

- Tránh đưa request/response payload vào log.
- Dùng structured logging với field allow-list.
- Chuẩn hóa exception message tại ứng dụng.
- Nếu Collector transform Body, chỉ dùng OTTL/processor đã được xác nhận hỗ trợ cho đúng kiểu body và phiên bản.
- Kiểm tra cả string body, map body và nested fields.
- Test với token giả có thể nhận diện rõ để xác minh đã bị loại bỏ.

Không áp dụng regex tổng quát lên mọi log message mà không kiểm thử. Một pattern quá rộng có thể xóa dữ liệu chẩn đoán; pattern quá hẹp có thể bỏ lọt secret.

## 14. Bảo vệ URL ở proxy và access log

Dữ liệu URL có thể được ghi trước khi đến Java Agent, chẳng hạn tại ingress controller, reverse proxy, API gateway hoặc load balancer.

Cần rà soát toàn bộ đường đi:

- Access log của ingress có ghi query string không?
- Gateway có ghi URL đầy đủ khi request lỗi không?
- Proxy có ghi request headers hay upstream headers không?
- Error log có đưa URL hoặc payload vào message không?
- APM agent khác có capture URL riêng không?

Nếu chỉ xóa url.query tại Collector, bản URL đầy đủ vẫn có thể tồn tại trong access log của proxy hoặc trong log file của ứng dụng. Chính sách dữ liệu phải bao phủ tất cả nơi ghi nhận, không chỉ OTLP pipeline.

## 15. Retention, quyền truy cập và truyền dữ liệu

Ngay cả khi telemetry đã được giảm thiểu, backend vẫn cần chính sách vận hành:

- Dùng TLS giữa ứng dụng, Collector và backend khi qua mạng không tin cậy.
- Hạn chế quyền đọc traces/logs có exception detail.
- Phân quyền theo team, environment và tenant.
- Thiết lập retention theo mục đích sử dụng.
- Ghi nhận audit cho truy cập dữ liệu nhạy cảm.
- Không dùng telemetry backend làm nơi lưu dữ liệu nghiệp vụ gốc.
- Kiểm soát export sang vendor hoặc vùng địa lý khác theo policy của tổ chức.

Trace ID và correlation ID thường không phải secret xác thực, nhưng có thể cho phép liên kết nhiều sự kiện về cùng một người hoặc giao dịch. Cần xem xét khả năng liên kết và quyền truy cập khi lưu chúng lâu dài.

## 16. Kiểm thử dữ liệu nhạy cảm trước khi rollout

Tạo dữ liệu kiểm thử giả, không dùng token hoặc thông tin cá nhân thật. Ví dụ dùng chuỗi dễ tìm như TEST_SECRET_123 và TEST_EMAIL@example.invalid.

Quy trình:

1. Gửi request có query parameter giả lập token.
2. Gửi request có Authorization/Cookie giả lập.
3. Chạy một database query có tham số thử nghiệm.
4. Tạo exception message có chứa chuỗi đánh dấu.
5. Phát log có Body và attributes theo các trường hợp cần kiểm tra.
6. Thu telemetry tại Collector và backend thử nghiệm.
7. Tìm các chuỗi đánh dấu trong span attributes, Resource, events, log attributes, log Body và exporter debug output.
8. Xác minh trường được phép như route template vẫn còn.
9. Kiểm tra proxy/access logs và log file của ứng dụng.
10. Lưu kết quả test như một phần của thay đổi instrumentation.

Test phải xác minh cả trường hợp dữ liệu bị capture ngoài ý muốn và trường hợp filter loại bỏ nhầm thuộc tính cần cho chẩn đoán.

## 17. Bảng chọn xử lý theo nguồn dữ liệu

| Nguồn | Cách ưu tiên | Lớp lọc bổ sung |
| --- | --- | --- |
| URL path/query | Route template, bỏ query nhạy cảm tại nguồn | Collector attributes/filter theo key thực tế |
| HTTP headers | Không capture mặc định; allow-list rõ ràng | Xóa header attributes nhạy cảm |
| SQL/database | Parameterized query, không capture bind values | Lọc query attributes nếu policy yêu cầu |
| Exception | Error type/code an toàn, message đã chuẩn hóa | Kiểm tra exception attributes và log Body |
| Request/response body | Không log payload toàn phần | Transform có kiểm thử nếu thật sự cần |
| Baggage | Chỉ truyền metadata không nhạy cảm | Giới hạn propagator và kiểm tra baggage |
| Resource | Chỉ service/instance/environment metadata | Resource processor để chuẩn hóa, không thay thế data minimization |

Lọc tại nguồn làm giảm khả năng dữ liệu nhạy cảm bị sao chép sang nhiều hệ thống. Lọc tại Collector giúp áp dụng policy tập trung nhưng không thể bảo vệ các bản ghi đã được ghi ở nơi khác trước đó.

## 18. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Token xuất hiện trong trace | URL query hoặc header đã được capture | Tắt capture không cần thiết, lọc ở nguồn và Collector |
| Secret vẫn xuất hiện sau attributes processor | Secret nằm trong log Body hoặc exception message | Xử lý tại logger/exception hoặc transform đúng field |
| URL có ID người dùng | Span name hoặc url.full dùng giá trị động | Dùng http.route/route template |
| SQL chứa email hoặc số tài khoản | Query literal hoặc instrumentation capture query text | Dùng prepared statement, bỏ query text nhạy cảm |
| Stack trace lộ connection string | Exception message chứa config | Chuẩn hóa message và giới hạn nơi lưu stack trace |
| Baggage chứa dữ liệu cá nhân | Ứng dụng propagate metadata quá rộng | Chỉ propagate key không nhạy cảm |
| Header capture tăng đột biến | Dùng wildcard hoặc capture toàn bộ | Chuyển sang allow-list nhỏ |
| Collector filter không có tác dụng | Sai key hoặc pipeline chưa tham chiếu processor | Kiểm tra payload thực tế và service pipeline |
| Access log vẫn có token | Proxy ghi URL trước Collector | Cấu hình redaction tại ingress/gateway |
| Không tìm được lỗi sau khi lọc | Policy xóa cả trường chẩn đoán cần thiết | Giữ error type, route template và status an toàn |

## 19. Checklist bảo vệ dữ liệu telemetry

- [ ] Xác định trường nào có thể chứa secret, PII hoặc dữ liệu nghiệp vụ.
- [ ] Chỉ thu thập attributes có mục đích vận hành rõ ràng.
- [ ] Dùng route template thay URL đầy đủ có ID động.
- [ ] Bỏ query string nếu không cần thiết.
- [ ] Không capture Authorization, Cookie, API key hoặc session token.
- [ ] Dùng allow-list khi capture HTTP headers.
- [ ] Không đưa secret hoặc PII vào baggage.
- [ ] Dùng prepared statements và tránh ghi bind parameter values.
- [ ] Kiểm tra db.query.text/db.statement theo version instrumentation.
- [ ] Chuẩn hóa exception message và review stack trace.
- [ ] Không serialize toàn bộ request/response object vào log.
- [ ] Kiểm tra log Body riêng; attributes processor không tự làm sạch Body.
- [ ] Lọc bổ sung ở Collector theo key thực tế.
- [ ] Rà soát ingress, proxy, gateway và access logs.
- [ ] Bảo vệ OTLP bằng TLS, authentication và network policy phù hợp.
- [ ] Giới hạn quyền truy cập và retention ở backend.
- [ ] Kiểm thử bằng secret giả trên traces, metrics, logs và proxy logs.

Giới hạn dữ liệu trong URL, headers, truy vấn và ngoại lệ là một phần của thiết kế instrumentation, không phải bước dọn dẹp sau cùng. Với Java/Spring Boot, hãy ưu tiên route template, header allow-list, query parameterized, exception message đã chuẩn hóa và log field có chọn lọc. Collector có thể loại bỏ các attributes đã biết trước khi export, nhưng không thể thay thế việc ngăn secret xuất hiện trong Body, log file hoặc hệ thống trung gian. Khi kiểm thử toàn bộ đường đi telemetry và áp dụng quyền truy cập/retention phù hợp, nhóm có thể giữ đủ ngữ cảnh để chẩn đoán mà không thu thập dữ liệu vượt nhu cầu.

## Tài liệu tham khảo

- [OpenTelemetry HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/)
- [OpenTelemetry database semantic conventions](https://opentelemetry.io/docs/specs/semconv/db/)
- [OpenTelemetry Collector attributes processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor)
- [OpenTelemetry Java Agent configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Logs data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/)
