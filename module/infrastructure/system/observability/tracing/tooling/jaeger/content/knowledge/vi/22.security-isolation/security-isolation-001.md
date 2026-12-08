# Xác định dữ liệu nhạy cảm có thể nằm trong thuộc tính, sự kiện và lỗi

Trace giúp giải thích một request đã đi qua những service nào, mất bao lâu và lỗi xảy ra ở đâu. Nhưng span không chỉ chứa thời gian và quan hệ cha-con. Instrumentation có thể ghi URL, HTTP headers, thông tin người dùng, câu lệnh SQL, message lỗi, stack trace, baggage và các custom attributes do ứng dụng tự thêm. Những trường này có thể vô tình mang dữ liệu cá nhân, token, mật khẩu, dữ liệu giao dịch hoặc thông tin nội bộ vào Jaeger.

Trong Jaeger v2, trace được tiếp nhận qua pipeline dựa trên OpenTelemetry. Dữ liệu nhạy cảm có thể xuất hiện ở span attributes, Resource attributes, span events, exception fields, span name, status description và baggage đã được chuyển thành attributes. Nếu chỉ kiểm tra phần hiển thị trên Jaeger UI, đội vận hành có thể bỏ sót trường không được render nhưng vẫn được gửi và lưu trong backend.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Mục tiêu là nhận diện dữ liệu nhạy cảm trong toàn bộ trace model, xây dựng quy tắc thu thập tối thiểu, áp dụng allowlist và redaction tại SDK/Collector, bảo vệ đường truyền và storage, đồng thời kiểm thử để chứng minh dữ liệu nhạy cảm không lọt vào Jaeger.

## 1. Vì sao trace có thể chứa dữ liệu nhạy cảm?

OpenTelemetry cho phép gắn attributes vào span và Resource, thêm events, links, status và context. Các trường này rất hữu ích để điều tra, nhưng giá trị thường được lấy từ request hoặc exception thực tế.

Ví dụ một span HTTP có thể chứa:

~~~text
http.request.method = "POST"
http.route = "/checkout/{orderId}"
url.full = "https://shop.example/checkout/ORD-9182?email=alice@example.com"
enduser.id = "customer-2841"
http.request.header.authorization = "Bearer eyJ..."
http.request.header.cookie = "session=..."
~~~

Một trace khác có thể chứa exception event:

~~~text
exception.type = "PaymentException"
exception.message = "Payment failed for card 4111..."
exception.stacktrace = "..."
~~~

Các giá trị trên có thể giúp debug nhưng cũng có thể làm lộ thông tin thanh toán, định danh khách hàng hoặc credential. Dữ liệu nhạy cảm không chỉ đến từ code nghiệp vụ. Nó có thể được tạo tự động bởi agent, framework instrumentation, middleware, database client, HTTP client hoặc Collector processor.

### 1.1. Trace model có nhiều vị trí lưu dữ liệu

| Vị trí | Ví dụ | Rủi ro |
|---|---|---|
| Span name | POST /customers/alice@example.com | Định danh cá nhân trong tên operation |
| Span attributes | user.email, order.id, url.query | PII, định danh giao dịch, dữ liệu request |
| Resource attributes | host.name, k8s.pod.name, cloud.account.id | Thông tin hạ tầng hoặc tenant |
| Span events | exception.message, exception.stacktrace | Dữ liệu lỗi, query hoặc nội dung request |
| Status description | Error: invalid token abc... | Secret bị ghi vào mô tả lỗi |
| Baggage | customer.email, auth context | Dữ liệu được truyền qua nhiều service |
| Links | attributes gắn với span link | Metadata nhạy cảm đi kèm quan hệ trace |
| Logs correlated with trace | body, headers, trace_id | Dữ liệu nhạy cảm được liên kết giữa nhiều tín hiệu |

Một trường không xuất hiện trên màn hình mặc định vẫn có thể nằm trong payload OTLP hoặc được lưu trong storage. Việc ẩn một field khỏi UI không phải là redaction.

### 1.2. Dữ liệu có thể lan truyền qua nhiều service

Baggage và context propagation có thể mang giá trị từ service đầu tiên sang các service downstream. Nếu ứng dụng đưa email, user ID hoặc access token vào baggage, các service có thể tiếp tục truyền giá trị đó qua HTTP headers hoặc context.

Một service không chủ động ghi user.email vẫn có thể nhận baggage từ upstream và vô tình ghi nó vào span. Vì vậy, cần kiểm tra cả dữ liệu do service tự tạo và dữ liệu được kế thừa từ request context.

## 2. Phân loại dữ liệu trước khi instrument

Không thể bảo vệ dữ liệu nếu không biết trường nào được phép thu thập. Trước khi bật instrumentation, lập danh mục thuộc tính theo mục đích và mức độ nhạy cảm.

Một phân loại thực hành có thể gồm:

| Nhóm | Ví dụ | Cách xử lý mặc định |
|---|---|---|
| Public | HTTP method, route template công khai | Có thể thu thập nếu cần |
| Internal | service.name, deployment.environment, operation name | Thu thập theo nhu cầu vận hành |
| Confidential | tenant identifier, account reference, internal host | Chỉ thu thập khi có mục đích và quyền truy cập phù hợp |
| Restricted | password, access token, API key, session cookie, payment secret | Không đưa vào telemetry |

Đây là taxonomy minh họa. Tổ chức cần ánh xạ nó với chính sách phân loại dữ liệu và yêu cầu bảo mật hiện hành.

### 2.1. Đặt câu hỏi cho từng attribute

Với mỗi attribute, trả lời:

1. Trường này được tạo bởi SDK, framework, middleware hay code nghiệp vụ?
2. Nó trả lời câu hỏi điều tra cụ thể nào?
3. Giá trị có thể nhận dạng người dùng hoặc tài khoản không?
4. Giá trị có chứa secret, payload hoặc nội dung tự do không?
5. Cardinality và kích thước có thể tăng không giới hạn không?
6. Có thể thay bằng route template, enum hoặc nhóm giá trị không?
7. Có thể loại bỏ mà vẫn giữ khả năng điều tra không?
8. Ai được xem dữ liệu này và cần giữ trong bao lâu?

Nếu không có use case cụ thể, không thu thập trường đó. Việc thêm attribute vì “có thể hữu ích sau này” làm tăng cả rủi ro riêng tư, chi phí storage và cardinality.

### 2.2. Dùng data inventory

Tạo inventory cho instrumentation quan trọng:

| Field | Nguồn | Mục đích | Phân loại | Quyết định |
|---|---|---|---|---|
| service.name | Resource detector | Nhóm service | Internal | Allow |
| http.route | HTTP instrumentation | Phân tích latency theo route | Internal | Allow sau chuẩn hóa |
| url.query | HTTP request | Debug query | Có thể Confidential | Delete hoặc allowlist key đã duyệt |
| user.email | Business code | Nhận dạng khách hàng | Confidential/PII | Không ghi |
| authorization | HTTP header | Xác thực | Restricted | Không thu thập |
| exception.message | Exception handler | Debug lỗi | Có thể Confidential/Restricted | Sanitize hoặc thay bằng error code |
| exception.type | Exception instrumentation | Phân loại lỗi | Internal | Allow nếu không chứa dữ liệu động |

Inventory cần có owner và được cập nhật khi thêm instrumentation hoặc nâng cấp agent.

## 3. Dữ liệu nhạy cảm trong span attributes

Span attributes là vị trí phổ biến để gắn thông tin về request, operation, peer và kết quả. Cần đặc biệt chú ý các nhóm sau.

### 3.1. HTTP URL, route và query string

URL thực tế có thể chứa:

- Email hoặc số điện thoại trong path.
- Order ID, customer ID hoặc account number.
- Token trong query string.
- Search term hoặc nội dung người dùng nhập.
- Session identifier.
- Redirect URL chứa credential.

Không dùng URL đầy đủ làm span name hoặc metric label. Ưu tiên route template:

~~~text
POST /customers/{customerId}/orders/{orderId}
~~~

Thay vì:

~~~text
POST /customers/alice@example.com/orders/ORD-9182
~~~

Với URL attributes, xác định semantic conventions đang được SDK phát ra. Nếu không cần query string, loại bỏ phần query trước khi export. Nếu một số query parameter phục vụ điều tra, chỉ cho phép key đã được phê duyệt và bảo đảm value không chứa dữ liệu cá nhân hoặc secret.

Không giả định URL parser tự động loại bỏ token. Query string, fragment và path segment có thể đều chứa dữ liệu nhạy cảm.

### 3.2. HTTP headers

Các header không nên được thu thập tùy tiện:

| Header | Rủi ro | Hướng xử lý |
|---|---|---|
| Authorization | Bearer token, Basic credentials | Không capture |
| Cookie / Set-Cookie | Session ID và trạng thái đăng nhập | Không capture |
| X-Api-Key | API key | Không capture |
| Proxy-Authorization | Credential proxy | Không capture |
| X-Forwarded-For | IP người dùng | Chỉ giữ nếu có use case và policy |
| User-Agent | Có thể nhận dạng thiết bị | Đánh giá mục đích và retention |
| Content-Type | Thường có cardinality thấp | Có thể allow |
| Request ID | Có thể liên kết người dùng/request | Chỉ dùng nếu policy cho phép, không đưa vào metric label |

Nếu instrumentation hỗ trợ capture request/response headers, cấu hình allowlist rõ ràng. Không bật chế độ capture tất cả headers rồi chỉ loại một vài key đã biết; header mới có thể xuất hiện trong tương lai.

### 3.3. User, tenant và định danh giao dịch

Các trường như user.id, enduser.id, customer.id, tenant.id, order.id và payment.id có thể giúp liên kết trace với nghiệp vụ, nhưng có thể là dữ liệu cá nhân hoặc dữ liệu nhạy cảm theo chính sách tổ chức.

Các lựa chọn an toàn hơn:

- Không ghi định danh nếu không cần.
- Dùng nhóm giá trị có giới hạn như tenant tier hoặc account type.
- Dùng correlation ID ngẫu nhiên đã được thiết kế cho telemetry nếu policy cho phép.
- Giữ mapping giữa ID telemetry và danh tính thật trong hệ thống nghiệp vụ được kiểm soát riêng.
- Không đưa định danh vào metric labels.
- Không hash ID rồi mặc định coi là đã ẩn danh.

Hash ổn định vẫn có thể liên kết các hoạt động của cùng một người và có thể bị dò ngược nếu không gian đầu vào nhỏ. Pseudonymization không đồng nghĩa anonymization.

### 3.4. Database attributes

Các trường database có thể làm lộ dữ liệu:

- db.statement hoặc câu SQL đầy đủ.
- Query parameter/literal.
- Database name chứa tên khách hàng.
- Collection/table name mang thông tin nghiệp vụ.
- Connection string.
- Database username hoặc host nội bộ.

Ưu tiên ghi db.operation.name, db.system và tên operation đã chuẩn hóa. Dùng parameterized query và không ghi literal. Nếu cần câu SQL để điều tra, cân nhắc template đã chuẩn hóa hoặc fingerprint được thiết kế riêng; không đưa raw statement vào trace mặc định.

Không ghi connection string vào span. Nếu lỗi kết nối cần chẩn đoán, ghi loại lỗi, database system và dependency identity đã được phê duyệt.

### 3.5. Messaging và payload

Message attributes có thể chứa topic, routing key, message key, header và payload. Các trường này đôi khi mang email, order ID hoặc dữ liệu nghiệp vụ.

Chỉ ghi tên topic/operation cần thiết. Không capture message body mặc định. Nếu cần correlation, dùng một correlation identifier không nhạy cảm và có thời hạn/ownership rõ ràng.

## 4. Dữ liệu nhạy cảm trong Resource attributes

Resource mô tả entity tạo telemetry, ví dụ service, process, host, container hoặc Kubernetes workload. Resource attributes thường được gắn vào nhiều span, vì vậy một giá trị nhạy cảm có thể lặp lại trên rất nhiều trace.

Các trường cần xem xét:

- service.name và service.namespace.
- service.instance.id.
- deployment.environment.name.
- host.name và host.id.
- process.command_line.
- process.environment variables nếu được thu thập.
- cloud.account.id hoặc cloud.resource_id.
- k8s.pod.name, k8s.pod.uid, k8s.namespace.name.
- container.id và container.image.tag.
- custom tenant hoặc customer labels.

Không đưa command line chứa password hoặc environment variable chứa secret vào Resource. Kiểm tra Kubernetes labels/annotations do ứng dụng hoặc platform gắn vào pod; một số team có thể đặt customer name, email hoặc ticket data trong metadata.

### 4.1. Resource detection cần allowlist

Resource detector giúp bổ sung metadata hạ tầng, nhưng không nên bật mọi detector và mọi attribute mà không review. Chọn detector và field cần thiết cho vận hành. Đặc biệt chú ý cloud account, host identity, pod labels và process command line.

Nếu Collector enrich Resource, kiểm tra processor nào bổ sung dữ liệu và dữ liệu đó đến từ Kubernetes API, environment hay node metadata. Chỉ cấp RBAC cần thiết để đọc metadata; không cấp quyền rộng nếu chỉ cần một tập label.

## 5. Dữ liệu nhạy cảm trong span events và exception

Span event thường ghi các mốc xảy ra bên trong operation. Exception event là ví dụ quan trọng vì nội dung lỗi được tạo từ runtime và có thể chứa giá trị đầu vào.

### 5.1. Exception message

Một exception message có thể chứa:

- Email hoặc số điện thoại.
- Tên khách hàng.
- Giá trị SQL hoặc database parameter.
- URL có token.
- Request body hoặc field validation.
- Payment detail.
- Credential trong lỗi kết nối.
- Nội dung do người dùng cung cấp.

Ví dụ không an toàn:

~~~text
exception.message = "Invalid password for user alice@example.com: ..."
~~~

Nên ghi error.type hoặc error.code ổn định:

~~~text
error.type = "AuthenticationFailed"
error.code = "AUTH_INVALID_CREDENTIAL"
~~~

Nếu cần thêm thông tin, dùng mô tả đã sanitize và không chứa giá trị đầu vào. Không đưa nguyên exception message vào status description.

### 5.2. Stack trace

Stack trace hữu ích để tìm vị trí lỗi nhưng có thể chứa:

- Local variable hoặc giá trị được nối vào message.
- File path và cấu trúc repository nội bộ.
- Tên class/package nội bộ.
- SQL hoặc URL trong exception chain.
- Dữ liệu được nhúng trong custom exception.

Không phải stack trace nào cũng chứa PII, nhưng không nên giả định tất cả đều an toàn. Cần đánh giá framework và exception types, giới hạn quyền truy cập và retention. Nếu cần giữ stack trace, kiểm tra cách exception được tạo và bảo đảm message không mang dữ liệu đầu vào.

### 5.3. Custom span events

Các event như order.submitted, payment.authorized hoặc user.updated có thể mang business payload. Chỉ ghi metadata tối thiểu như event type, outcome và mã lỗi đã chuẩn hóa. Không ghi toàn bộ object hoặc JSON request vào event attributes.

### 5.4. Span status và description

Status code ERROR có thể giữ lại mà không cần mô tả chi tiết chứa dữ liệu. Dùng description ngắn, ổn định và không có secret. Chi tiết điều tra nên nằm trong log an toàn có kiểm soát hoặc hệ thống nghiệp vụ thích hợp, không đẩy toàn bộ nội dung vào trace.

## 6. Baggage và context propagation

Baggage là tập key/value được truyền theo context giữa các service. Nó hữu ích để truyền thông tin phục vụ routing hoặc xử lý, nhưng có thể lan rộng dữ liệu nhạy cảm.

Không đưa các giá trị sau vào baggage:

- Access token hoặc session cookie.
- Email, phone hoặc tên người dùng.
- Password, API key hoặc credential.
- Nội dung request.
- Payment details.
- Customer profile.
- Authorization claims không cần cho telemetry.

Chỉ truyền key/value cần cho xử lý downstream. Baggage có thể được chuyển thành span attributes hoặc HTTP headers tùy instrumentation/configuration; kiểm tra cả đường đi và nơi ghi lại.

### 6.1. Baggage propagation không phải cơ chế phân quyền

Không dùng baggage để quyết định quyền truy cập trace hoặc storage. Một client có thể gửi header baggage do chính nó kiểm soát. Nếu ứng dụng dùng baggage cho business routing, phải validate value và không tin cậy dữ liệu từ bên ngoài.

Nếu cần tenant context, xác thực tenant ở application gateway và authorization layer. Không chỉ dựa vào tenant.id trong span để cô lập dữ liệu.

## 7. Nguyên tắc thu thập tối thiểu và allowlist

Cách an toàn nhất là tránh đưa dữ liệu nhạy cảm vào telemetry ngay từ đầu. Redaction ở Collector là lớp bảo vệ bổ sung, không phải lý do để SDK thu thập mọi thứ.

### 7.1. Allowlist thay vì blacklist

Blacklist chỉ xóa các key đã biết. Một instrumentation update có thể thêm header hoặc attribute mới mà blacklist không nhận ra.

Allowlist xác định rõ trường nào được phép đi vào telemetry. Với HTTP headers, chỉ capture Content-Type hoặc header correlation đã được phê duyệt nếu thực sự cần. Với business attributes, dùng schema nhỏ, enum hoặc outcome code.

### 7.2. Chuẩn hóa thay vì ghi raw value

| Raw value | Dạng phù hợp hơn |
|---|---|
| /users/alice@example.com/profile | /users/{userId}/profile |
| status message chứa email | error.type=ValidationFailed |
| SQL có literal | db.operation.name=SELECT |
| request body JSON | request.size hoặc request.type |
| customer ID | customer.segment nếu có use case |
| IP address đầy đủ | region/network class nếu policy cho phép |
| full URL có query token | scheme/host/route template đã làm sạch |

Chỉ giữ phần cần để phân tích latency, lỗi và dependency. Không giữ raw data chỉ vì có thể cần trong tương lai.

### 7.3. Không dùng hash như biện pháp duy nhất

Hash email hoặc user ID vẫn tạo định danh ổn định và có thể liên kết hoạt động giữa các trace. Với email hoặc số điện thoại, không gian giá trị có thể bị dò bằng dictionary. Nếu cần pseudonymous identifier, dùng thiết kế riêng có key management, rotation và đánh giá rủi ro; vẫn áp dụng access control và retention.

### 7.4. Không ghi request/response body theo mặc định

Body thường chứa dữ liệu có độ nhạy cảm cao và kích thước lớn. Nếu một use case đặc biệt cần payload, phải có phê duyệt, schema allowlist, redaction trước khi export, giới hạn kích thước và thời hạn lưu ngắn. Không bật body capture trên toàn hệ thống để phục vụ debug một incident.

## 8. Redaction tại ứng dụng và OpenTelemetry SDK

Redaction sớm giảm khả năng dữ liệu nhạy cảm rời khỏi process. Đặt logic tại instrumentation hoặc middleware nơi biết rõ ý nghĩa dữ liệu.

### 8.1. Chỉ tạo span attributes an toàn

Ví dụ Java:

~~~java
Span span = tracer.spanBuilder("checkout.submit").startSpan();

try (Scope scope = span.makeCurrent()) {
    span.setAttribute("http.request.method", "POST");
    span.setAttribute("http.route", "/checkout/{orderId}");
    span.setAttribute("checkout.outcome", "accepted");

    // Không gắn email, token, raw URL hoặc request body vào span.
    submitOrder();
} catch (PaymentException exception) {
    span.setAttribute("error.type", "PaymentFailed");
    span.setStatus(StatusCode.ERROR, "Payment operation failed");
    throw exception;
} finally {
    span.end();
}
~~~

Ví dụ minh họa việc chọn attributes đã chuẩn hóa. Nếu cần ghi exception, hãy kiểm tra message/stacktrace trước khi thêm event; không mặc định ghi nguyên exception chứa dữ liệu đầu vào.

### 8.2. Kiểm soát HTTP header capture

Nếu Java agent hoặc framework instrumentation hỗ trợ capture headers, cấu hình allowlist theo tài liệu của đúng agent version. Không bật wildcard capture. Kiểm tra tên semantic attribute được phát ra vì convention có thể thay đổi giữa phiên bản.

Sau khi đổi cấu hình, tạo request test có giá trị giả ở Authorization, Cookie và một header an toàn. Xác minh chỉ header được phê duyệt xuất hiện trong payload trace.

### 8.3. Kiểm soát URL

Ưu tiên route template do framework cung cấp. Nếu ứng dụng tự tạo span, không đặt span name bằng raw URL. Loại query string có thể chứa token hoặc dữ liệu người dùng trước khi ghi attribute.

Đối với route có ID trong path, không dùng ID thực làm span name. Route template giữ khả năng nhóm operation và giảm cardinality.

### 8.4. Exception handling

Tạo error code ổn định và log chi tiết theo chính sách riêng. Nếu SDK/framework tự động tạo exception event, kiểm tra cách cấu hình để không capture message hoặc stacktrace nhạy cảm nếu không cần.

Không xóa toàn bộ exception telemetry một cách mù quáng nếu đội vận hành cần phân biệt loại lỗi. Giữ error.type hoặc error.code đã chuẩn hóa để hỗ trợ alert và phân tích.

## 9. Redaction tại OpenTelemetry Collector

Collector là lớp bảo vệ bổ sung trước khi trace đến Jaeger hoặc exporter khác. Processor cần được đặt đúng pipeline và trước mọi exporter có thể lưu dữ liệu.

### 9.1. Xóa span attributes bằng attributes processor

Ví dụ cấu hình minh họa cho Collector Contrib:

~~~yaml
processors:
  attributes/sanitize:
    actions:
      - key: http.request.header.authorization
        action: delete
      - key: http.request.header.cookie
        action: delete
      - key: enduser.id
        action: delete
      - key: user.email
        action: delete
      - key: url.query
        action: delete
      - key: db.statement
        action: delete
      - key: session.id
        action: delete
~~~

Tên key cần khớp dữ liệu instrumentation thực tế. Attributes processor và component availability phụ thuộc distribution/version. Kiểm tra config schema của Collector binary trước khi deploy.

Không chỉ xóa một tên attribute cũ. Semantic conventions có thể dùng key khác nhau giữa agent versions; kiểm tra payload thực tế và cập nhật allowlist/redaction policy khi nâng cấp.

### 9.2. Xử lý Resource attributes

Resource attributes cần được xử lý bằng component/context phù hợp, ví dụ resource processor hoặc transform processor theo Collector distribution. Kiểm tra các trường như process.command_line, host.id, cloud.account.id, k8s.pod.labels và custom tenant metadata.

Không xóa service.name hoặc deployment.environment.name nếu chúng cần cho truy vấn và vận hành. Hãy giữ metadata có giá trị nhưng loại bỏ field nhạy cảm hoặc không cần thiết.

### 9.3. Xử lý span event attributes

Exception event có thể chứa exception.message và exception.stacktrace. Cần kiểm tra processor có hỗ trợ chỉnh sửa span event attributes trong đúng phiên bản không. OTTL transform processor trong Collector Contrib có thể dùng context span event khi distribution và version hỗ trợ.

Ví dụ ý tưởng OTTL:

~~~yaml
processors:
  transform/sanitize-events:
    error_mode: ignore
    trace_statements:
      - context: spanevent
        statements:
          - delete_key(attributes, "exception.message")
          - delete_key(attributes, "exception.stacktrace")
~~~

Đây là ví dụ cấu hình theo OTTL, cần kiểm tra parser, context và component version của Collector đang triển khai. Nếu không có transform processor tương ứng, xử lý ở SDK/instrumentation hoặc chọn một distribution có component được kiểm chứng.

### 9.4. Đặt processor trước exporter

Pipeline phải áp dụng redaction trước mọi nơi dữ liệu được lưu hoặc chuyển tiếp:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, attributes/sanitize, transform/sanitize-events, batch]
      exporters: [otlp/jaeger]
~~~

Đoạn này minh họa thứ tự logic. Component names, availability và exporter phải khớp binary/config thực tế. Nếu pipeline có nhiều exporter hoặc nhiều nhánh, bảo đảm mọi nhánh lưu trữ đều nhận dữ liệu đã sanitize. Không để một exporter raw bypass processor.

### 9.5. Fan-out và nhiều Collector pipeline

Một receiver có thể được dùng trong nhiều pipeline. Nếu một nhánh đã redaction nhưng nhánh khác gửi raw spans tới backend, dữ liệu vẫn bị lộ. Kiểm tra toàn bộ service.pipelines và exporters, không chỉ pipeline Jaeger chính.

Nếu cần một nhánh debug tạm thời, không gửi raw trace sang storage không được bảo vệ. Hãy dùng dữ liệu synthetic hoặc môi trường cô lập.

### 9.6. Filter và redaction có mục đích khác nhau

Filter loại toàn bộ span/trace theo điều kiện; redaction giữ span nhưng loại hoặc biến đổi một số giá trị. Ưu tiên redaction khi cần giữ latency và dependency information mà không lưu payload nhạy cảm.

Nếu filter một span vì privacy, xác nhận điều đó không làm trace thiếu quan hệ quan trọng hoặc khiến tail sampling/dependency analysis sai lệch.

## 10. Bảo vệ dữ liệu trên đường truyền OTLP

Redaction không thay thế bảo vệ transport. OTLP giữa ứng dụng, Collector và Jaeger cần được bảo vệ bằng TLS và xác thực phù hợp với kiến trúc.

Kiểm tra:

- TLS certificate và hostname validation.
- mTLS nếu yêu cầu nhận diện workload hai chiều.
- Authentication token/service identity.
- NetworkPolicy giới hạn nguồn gửi.
- Không expose OTLP receiver công khai nếu không có gateway bảo vệ.
- Proxy/load balancer không ghi request body hoặc headers nhạy cảm.
- Không truyền credentials trong query string.
- Rotation và thu hồi certificate/token.
- Log của proxy không ghi Authorization/Cookie.

Nếu dùng service mesh, xác nhận mTLS thực sự áp dụng cho hop cần bảo vệ và không có bypass path. OTLP endpoint nội bộ vẫn cần network isolation; private network không đồng nghĩa đáng tin cậy tuyệt đối.

## 11. Bảo vệ storage và Query API

Sau khi trace đã được ghi, cần kiểm soát ai có thể đọc và export dữ liệu.

### 11.1. Least privilege

Cấp quyền theo vai trò:

- Ingest identity: chỉ gửi telemetry tới receiver.
- Query identity: chỉ truy vấn dữ liệu cần thiết.
- Storage identity: quyền backend tối thiểu để đọc/ghi index.
- Admin identity: thay đổi cấu hình, retention và lifecycle.
- Backup identity: tạo/đọc snapshot theo policy.

Không dùng một tài khoản admin chung cho SDK, Collector, Query UI và backup job.

### 11.2. Authentication và authorization

Jaeger Query UI/API có thể được đặt sau ingress, identity-aware proxy hoặc gateway có authentication/authorization. Cơ chế cụ thể phụ thuộc deployment; không giả định Jaeger Query service tự cung cấp multi-tenant authorization trong mọi cấu hình.

Nếu cần tenant isolation, enforce ở gateway hoặc storage architecture đã được kiểm chứng. Không chỉ dựa vào query parameter service.name hoặc tenant.id vì client có thể thay đổi filter.

### 11.3. Storage encryption và network isolation

Bảo vệ kết nối Jaeger tới Elasticsearch/OpenSearch hoặc backend khác bằng TLS. Dùng encryption at rest và snapshot repository protection theo khả năng nền tảng. Giới hạn network access để chỉ workload cần thiết có thể truy cập storage.

Kiểm tra cả backup và archive. Snapshot có thể chứa raw attributes và exception events giống primary storage; phải áp dụng access control, encryption và retention tương ứng.

### 11.4. Audit và export

Ghi audit cho truy vấn hoặc export dữ liệu nếu nền tảng hỗ trợ. Theo dõi ai truy vấn, phạm vi thời gian, service/tenant scope và hành động export. Không ghi trace payload vào audit log.

Nếu cung cấp nút download trace, kiểm soát quyền, giới hạn kích thước và ghi nhận hoạt động. Một endpoint export không nên cho phép truy xuất toàn bộ dữ liệu chỉ vì người dùng có quyền mở UI.

## 12. Retention, sampling và xóa dữ liệu

### 12.1. Retention giảm thời gian tồn tại, không ngăn thu thập

Nếu credential đã được ghi vào trace, retention ngắn hơn chỉ giảm thời gian lưu. Nó không ngăn credential bị nhìn thấy trong khoảng thời gian trước khi hết hạn hoặc trong bản sao backup.

Redaction cần diễn ra trước storage. Retention và backup lifecycle là lớp quản lý vòng đời tiếp theo.

### 12.2. Sampling không phải biện pháp privacy

Sampling có thể giảm số trace được lưu nhưng không bảo đảm dữ liệu nhạy cảm không xuất hiện. Trace được chọn vẫn có thể chứa token hoặc PII. Không dùng tỷ lệ sampling thấp làm lý do cho phép thu thập dữ liệu không cần thiết.

### 12.3. Xóa và xử lý sự cố lộ dữ liệu

Nếu phát hiện secret hoặc PII đã vào trace:

1. Dừng nguồn tạo thêm dữ liệu nhạy cảm bằng cách sửa instrumentation hoặc redaction policy.
2. Nếu credential có thể sử dụng được, xử lý rotation/revocation theo quy trình credential incident.
3. Xác định thời gian, service, trace và backend bị ảnh hưởng.
4. Hạn chế quyền truy cập hoặc export trong lúc điều tra.
5. Xác định primary index, replica, snapshot, archive và downstream exporter có bản sao.
6. Thực hiện xóa theo cơ chế được hỗ trợ và policy của tổ chức.
7. Kiểm tra backup lifecycle và bản sao ở hệ thống khác.
8. Ghi nhận audit và xác minh dữ liệu không còn được truy vấn ở phạm vi cần xử lý.
9. Bổ sung test để ngăn tái diễn.

Không giả định xóa trace khỏi Jaeger UI sẽ xóa dữ liệu khỏi mọi index, snapshot, replica hoặc log. Việc xử lý cần theo đúng backend và quy trình bảo mật của tổ chức.

## 13. Kiểm thử redaction và ngăn rò rỉ

Một policy chỉ được coi là có hiệu lực khi có test chứng minh dữ liệu nhạy cảm không xuất hiện ở mọi nơi cần bảo vệ.

### 13.1. Synthetic canary

Tạo một giá trị giả không phải credential thật, ví dụ:

~~~text
SENSITIVE_CANARY_DO_NOT_STORE_7F3A
~~~

Gửi giá trị này có chủ đích vào các vị trí test:

- Span attribute.
- Resource attribute.
- Span event.
- Exception message.
- Status description.
- Baggage.
- HTTP header giả.
- URL query parameter.

Sau redaction, xác minh canary không xuất hiện trong OTLP payload sau processor, Jaeger Query, storage và các exporter khác. Dùng môi trường test cô lập và không đưa secret thật vào canary.

### 13.2. Test ở nhiều lớp

| Lớp | Cách kiểm tra |
|---|---|
| SDK | Unit/integration test xác nhận attribute không được tạo |
| Instrumentation | Test HTTP headers, URL, exception và baggage |
| Collector | Test processor với span, Resource và span event fixtures |
| OTLP boundary | Capture payload test trước/sau processor trong môi trường cô lập |
| Jaeger | Query trace test và kiểm tra toàn bộ span/events |
| Storage | Kiểm tra field/index nếu backend cho phép |
| Backup/export | Xác nhận redaction xảy ra trước khi tạo bản sao hoặc chuyển tiếp |

Không chỉ kiểm tra UI. Một field có thể không hiển thị trong UI nhưng vẫn còn trong storage hoặc snapshot.

### 13.3. Regression test theo version

Chạy test khi:

- Nâng OpenTelemetry SDK hoặc Java agent.
- Thay đổi semantic conventions.
- Nâng Collector distribution.
- Thay đổi attributes/transform processor.
- Nâng Jaeger v2.
- Thay đổi storage schema.
- Thêm instrumentation cho HTTP/database/messaging.
- Thay đổi proxy hoặc service mesh.

Tên attribute có thể đổi theo convention hoặc agent version. Regression test giúp phát hiện field mới lọt qua allowlist.

### 13.4. Kiểm tra policy bằng fixture

Duy trì fixture có giá trị synthetic cho từng loại dữ liệu. Test cần kiểm tra cả key bị xóa và key an toàn vẫn còn. Nếu xóa quá rộng, trace có thể mất service.name, route hoặc error.type cần cho vận hành.

## 14. Tình huống thực tế

### 14.1. Authorization token xuất hiện trong HTTP span

**Triệu chứng:** Trace hiển thị một attribute header chứa bearer token.

**Nguyên nhân có thể:** Java agent hoặc instrumentation được cấu hình capture request headers rộng.

**Xử lý:**

1. Tắt capture toàn bộ headers.
2. Dùng allowlist cho header thực sự cần.
3. Redact key Authorization ở Collector như lớp phòng vệ bổ sung.
4. Xác định trace và bản sao đã lưu.
5. Xử lý token theo quy trình rotation/revocation.
6. Thêm canary test cho header và kiểm tra storage.

### 14.2. Email xuất hiện trong span name

**Triệu chứng:** Jaeger liệt kê hàng nghìn operation name có email hoặc user ID.

**Nguyên nhân:** Span name được tạo từ raw URL hoặc business identifier.

**Xử lý:** Dùng route template, operation name ổn định và error code. Không đưa email vào span name hoặc metric label. Kiểm tra instrumentation tự động và custom span.

### 14.3. Exception message chứa SQL literal

**Triệu chứng:** Exception event lưu câu SQL cùng dữ liệu đầu vào.

**Nguyên nhân:** Database driver hoặc application exception đưa query vào message.

**Xử lý:** Dùng parameterized query, ghi db.operation.name và error.type. Sanitize exception message/event trước storage. Giữ stack trace chỉ khi đã đánh giá nội dung và quyền truy cập.

### 14.4. Baggage mang tenant/user data qua nhiều service

**Triệu chứng:** Một service không tạo user attribute nhưng span vẫn có customer identifier.

**Nguyên nhân:** Upstream gửi baggage và downstream instrumentation ghi nó thành attribute.

**Xử lý:** Inventory baggage keys, loại key không cần, validate nguồn và giới hạn propagation. Không dùng baggage làm authorization context đáng tin cậy.

### 14.5. Resource chứa process command line

**Triệu chứng:** Nhiều span có command line chứa tham số kết nối hoặc credential.

**Nguyên nhân:** Resource detector thu thập process.command_line.

**Xử lý:** Tắt hoặc lọc field không cần; không truyền command line chứa secret vào telemetry. Kiểm tra process environment và deployment arguments để tránh secret ở command line.

## 15. Quy trình xây dựng chính sách bảo vệ trace

1. **Inventory:** liệt kê SDK, agent, Collector, Jaeger, storage và exporter.
2. **Data discovery:** thu thập payload synthetic để xác định attributes, Resource, events và exception fields thực tế.
3. **Classification:** gắn mức độ nhạy cảm và owner cho từng field.
4. **Minimization:** loại dữ liệu không có use case vận hành.
5. **Source control:** cấu hình SDK và instrumentation không tạo secret/PII.
6. **Collector redaction:** áp dụng allowlist, transform và filter đúng context.
7. **Transport protection:** TLS, authentication và network policy.
8. **Storage protection:** encryption, least privilege, retention và backup policy.
9. **Query protection:** authentication, authorization, audit và export controls.
10. **Validation:** synthetic canary, regression test và kiểm tra mọi backend.
11. **Incident response:** quy trình xử lý khi phát hiện dữ liệu nhạy cảm.
12. **Review:** xem xét lại khi nâng SDK, Collector, Jaeger hoặc thay đổi schema.

Mỗi lớp cần owner. Application team chịu trách nhiệm không tạo dữ liệu nhạy cảm; platform team chịu trách nhiệm pipeline và storage; security/privacy xác định policy; service owner xác nhận nhu cầu truy vấn và retention.

## 16. Nguyên tắc vận hành

- Chỉ thu thập attributes có mục đích điều tra rõ ràng.
- Không ghi password, access token, API key, cookie hoặc private key.
- Không capture toàn bộ HTTP headers hoặc request/response body mặc định.
- Dùng route template thay raw URL và path identifier.
- Không ghi raw SQL statement hoặc query literal nếu không có phê duyệt.
- Kiểm tra exception.message, exception.stacktrace và status description.
- Review Resource attributes, Kubernetes labels và process.command_line.
- Kiểm soát baggage propagation và không dùng baggage làm authorization.
- Dùng allowlist, chuẩn hóa và redaction tại SDK/Collector.
- Đặt redaction trước mọi exporter và mọi nhánh lưu trữ.
- Kiểm tra span attributes, Resource và span event bằng đúng processor context.
- Bảo vệ OTLP bằng TLS, identity và network isolation.
- Bảo vệ Query UI/API, storage và snapshot bằng least privilege.
- Không coi sampling, hash hoặc UI hiding là biện pháp privacy đầy đủ.
- Có retention, backup lifecycle và quy trình xóa dữ liệu.
- Dùng synthetic canary và regression test sau mỗi lần nâng cấp.
- Không dùng dữ liệu cá nhân hoặc credential thật trong test.

## 17. Checklist hoàn thành

- [ ] Hiểu các vị trí dữ liệu trong span, Resource, events, status và baggage.
- [ ] Có data inventory và phân loại attributes.
- [ ] Xác định các field nhạy cảm từ HTTP, database, messaging và exception.
- [ ] Không capture Authorization, Cookie, API key hoặc request body mặc định.
- [ ] Dùng route template thay raw URL.
- [ ] Không ghi email, user ID hoặc order ID nếu không có use case được duyệt.
- [ ] Không ghi raw SQL hoặc connection string.
- [ ] Kiểm tra exception message và stack trace.
- [ ] Kiểm tra Resource attributes và Kubernetes metadata.
- [ ] Review baggage propagation giữa các service.
- [ ] Có allowlist và redaction policy tại SDK/Collector.
- [ ] Redaction xảy ra trước mọi exporter và storage.
- [ ] Xác minh processor hỗ trợ đúng span/resource/event context.
- [ ] OTLP transport có TLS và authentication phù hợp.
- [ ] Jaeger Query và storage có access control.
- [ ] Backup/archive được bảo vệ và có retention riêng.
- [ ] Có quy trình xử lý khi phát hiện secret/PII trong trace.
- [ ] Có synthetic canary và test ở SDK, Collector, Jaeger, storage.
- [ ] Regression test chạy khi nâng SDK, Collector hoặc Jaeger.
- [ ] Có owner và lịch review cho chính sách dữ liệu.

## Tài liệu tham khảo

- [OpenTelemetry — Trace API and SDK](https://opentelemetry.io/docs/specs/otel/trace/)
- [OpenTelemetry — Trace semantic conventions](https://opentelemetry.io/docs/specs/semconv/general/trace/)
- [OpenTelemetry — HTTP semantic conventions](https://opentelemetry.io/docs/specs/semconv/http/)
- [OpenTelemetry — Database semantic conventions](https://opentelemetry.io/docs/specs/semconv/db/)
- [OpenTelemetry — Exception conventions](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-spans/)
- [OpenTelemetry Collector — Attributes processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/attributesprocessor)
- [OpenTelemetry Collector — Transform processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/transformprocessor)
- [OpenTelemetry Collector — Filter processor](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/processor/filterprocessor)
- [OpenTelemetry — Baggage](https://opentelemetry.io/docs/concepts/signals/baggage/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
