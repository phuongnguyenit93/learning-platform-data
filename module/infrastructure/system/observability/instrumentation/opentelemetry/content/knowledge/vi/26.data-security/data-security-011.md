# Dữ liệu trong nhật ký debug hoặc công cụ chẩn đoán

## Mục tiêu học tập

Sau bài học, người học có thể:

- Nhận diện dữ liệu nhạy cảm có thể xuất hiện trong debug logs và diagnostic artifacts.
- Phân biệt log ứng dụng, log nội bộ của OpenTelemetry, telemetry được export và dữ liệu do công cụ chẩn đoán tạo ra.
- Đánh giá rủi ro từ Spring Boot Actuator, Java agent debug mode, Collector debug exporter, zpages, pprof, JMX, heap dump, thread dump và JFR.
- Thiết kế cách bật debug có phạm vi, thời hạn và nơi lưu trữ được kiểm soát.
- Áp dụng data minimization, allowlist và redaction trước khi ghi hoặc export.
- Bảo vệ trace context, baggage, HTTP headers, URL, exception và dữ liệu nghiệp vụ.
- Giới hạn quyền truy cập, thời gian lưu và việc chia sẻ diagnostic artifacts.
- Xây dựng quy trình thu thập bằng chứng phục vụ xử lý sự cố mà không làm lộ bí mật.

## 1. Vì sao dữ liệu chẩn đoán cần được bảo vệ?

Khi tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot, nhóm vận hành thường bật log chi tiết, mở endpoint Actuator, tạo thread dump hoặc heap dump để tìm nguyên nhân lỗi. Những công cụ này có thể cung cấp bằng chứng quan trọng, nhưng cũng có thể thu thập dữ liệu vượt xa những gì cần cho một lần chẩn đoán.

Ví dụ, một request có thể mang:

- Authorization header, cookie hoặc API key.
- Query parameter chứa token, email hoặc mã định danh.
- Request/response body có thông tin khách hàng hoặc thanh toán.
- SQL statement và bind parameter.
- Exception message có chứa giá trị đầu vào.
- Trace attributes, baggage và log fields do ứng dụng tự thêm.

Những giá trị này có thể xuất hiện trong application logs, debug output của thư viện, trace/span attributes, Collector debug exporter, heap dump hoặc gói hỗ trợ gửi cho nhà cung cấp.

Một file heap dump có thể chứa nội dung bộ nhớ của JVM tại thời điểm chụp, bao gồm object đang giữ token, session, request body hoặc dữ liệu cache. Thread dump thường ít dữ liệu hơn heap dump nhưng vẫn tiết lộ tên lớp, phương thức, đường dẫn, trạng thái tác vụ và đôi khi cả thông tin nhạy cảm được đưa vào tên thread hoặc stack.

Vì vậy, debug output và diagnostic artifacts phải được xem là dữ liệu vận hành có thể chứa bí mật hoặc dữ liệu cá nhân. Chỉ bật, thu thập, lưu trữ và chia sẻ chúng trong phạm vi cần thiết.

## 2. Phân biệt các nguồn dữ liệu chẩn đoán

Không phải mọi dòng log hoặc công cụ chẩn đoán đều có cùng nội dung và rủi ro.

| Nguồn | Nội dung thường gặp | Rủi ro cần lưu ý |
|---|---|---|
| Application logs | Thông điệp nghiệp vụ, exception, request context | PII, token, nội dung giao dịch |
| Debug logs của framework/thư viện | Chi tiết xử lý, retry, protocol, cấu hình | Header, endpoint nội bộ, payload hoặc thông tin xác thực |
| OpenTelemetry Java agent diagnostics | Quá trình khởi tạo agent, instrumentation, exporter | Cấu hình, classpath, endpoint và dữ liệu chẩn đoán chi tiết |
| OpenTelemetry SDK internal logs | Lỗi exporter, reader, processor và SDK | Metadata vận hành; có thể kèm thông tin cấu hình |
| Collector internal logs | Receiver, processor, exporter và lỗi pipeline | Endpoint, tenant, lỗi xác thực hoặc thông tin vận hành |
| Collector debug exporter | Nội dung telemetry được gửi qua exporter | Span attributes, log body, metric labels và resource |
| Spring Boot Actuator | Environment, configuration, loggers, heap/thread dump | Secret, cấu hình nội bộ, dữ liệu trong bộ nhớ |
| JMX, JFR và profiler | Runtime state, class/method, event và allocation | Dữ liệu ứng dụng, tên tác vụ và thông tin nội bộ |
| Heap/core dump | Trạng thái bộ nhớ hoặc tiến trình | Có thể chứa bí mật và dữ liệu người dùng ở dạng rõ |
| Thread dump | Stack, lock, thread name và trạng thái thực thi | Lộ kiến trúc nội bộ và thông tin gắn trong thread/task |
| Support bundle | Log, config, dump và metadata được đóng gói | Gộp nhiều loại dữ liệu nhạy cảm vào một file |

Khi điều tra, cần xác định chính xác nguồn nào được bật và dữ liệu nào được ghi ra. Không suy luận rằng debug logs chỉ chứa thông tin kỹ thuật hoặc diagnostic bundle đã được tự động làm sạch.

## 3. Những trường dữ liệu dễ bị lộ

### 3.1. HTTP headers và cookies

Các header cần được xem là nhạy cảm trừ khi đã đánh giá rõ:

- Authorization
- Cookie và Set-Cookie
- Proxy-Authorization
- X-API-Key
- Header chứa session token hoặc credential riêng của hệ thống
- Header tùy chỉnh chứa email, tenant ID hoặc thông tin người dùng

Không log toàn bộ header map để chẩn đoán lỗi HTTP. Nếu cần kiểm tra protocol, chỉ ghi allowlist những header không nhạy cảm như content type hoặc một mã phiên bản đã được phê duyệt.

Với OpenTelemetry instrumentation, không bật capture toàn bộ request/response headers nếu chưa có chính sách lọc. Việc capture header ở Java agent hoặc instrumentation thư viện có thể đưa giá trị header vào span attributes, sau đó được export qua OTLP.

### 3.2. URL và query parameters

URL có thể chứa token, email, mã giao dịch hoặc dữ liệu định danh:

~~~text
/reset-password?token=eyJ...&email=user@example.com
/orders/847291?customer=alice
~~~

Ưu tiên ghi route template như /orders/{orderId} thay vì URL đầy đủ. Nếu cần chẩn đoán query parameter, chỉ giữ tên tham số đã được cho phép và bỏ giá trị nhạy cảm.

Không đưa URL thô vào exception hoặc log message nếu request có thể chứa credential trong query string.

### 3.3. Request/response body

Body có thể chứa dữ liệu thanh toán, thông tin cá nhân, hồ sơ, địa chỉ, thông tin đăng nhập hoặc payload nghiệp vụ. Ghi toàn bộ body để tìm lỗi thường tạo rủi ro lớn hơn giá trị chẩn đoán.

Ưu tiên:

- Ghi kích thước payload, content type và kết quả xử lý.
- Ghi mã lỗi hoặc reason code đã chuẩn hóa.
- Dùng một mẫu dữ liệu tổng hợp trong môi trường staging.
- Nếu bắt buộc lấy mẫu payload production, giới hạn trường, người truy cập và thời gian lưu.

Không dùng log body làm bản sao lưu request hoặc bằng chứng giao dịch lâu dài.

### 3.4. SQL và dữ liệu database

SQL debug logs có thể ghi câu lệnh cùng bind parameters. Các tham số có thể chứa email, số tài khoản, token hoặc nội dung người dùng. Khi cần chẩn đoán query, ưu tiên query template, thời gian thực thi, số dòng ảnh hưởng và mã truy vấn đã chuẩn hóa.

Không bật log bind parameter toàn cục trong production nếu chưa xác định dữ liệu nào có thể xuất hiện và nơi lưu log có quyền truy cập tương ứng.

### 3.5. Exception và stack trace

Stack trace giúp tìm vị trí lỗi nhưng exception message có thể chứa dữ liệu đầu vào. Ví dụ lỗi parse hoặc lỗi gọi dịch vụ đôi khi đưa nguyên URL, payload hoặc response body vào message.

Ở lớp API, trả về error code và correlation ID an toàn; không trả stack trace hoặc nội dung exception nội bộ cho client. Trong log nội bộ, dùng exception type, mã lỗi và thông tin đã được lọc. Chỉ lưu stack trace đầy đủ ở nơi có quyền truy cập hạn chế khi thực sự cần.

### 3.6. Trace attributes, baggage và resource

Span attributes có thể do agent tự động tạo hoặc do code ứng dụng thêm. Resource attributes mô tả service, host, container và môi trường. Baggage được propagate giữa các dịch vụ và có thể mang giá trị do upstream cung cấp.

Không đưa password, token, email, số điện thoại, session ID hoặc dữ liệu giao dịch vào:

- Span name hoặc span attributes.
- Resource attributes.
- Baggage.
- Metric dimensions.
- Log fields được tự động liên kết với trace.

Trace ID và span ID thường không phải credential, nhưng vẫn có thể liên kết hoạt động của một người dùng hoặc giao dịch. Bảo vệ quyền truy vấn traces và logs theo cùng nguyên tắc truy cập tối thiểu.

## 4. Application debug logs trong Spring Boot

Spring Boot dùng logging facade và logging implementation như Logback hoặc Log4j2. Việc tăng log level ở root có thể làm tăng nhanh lượng dữ liệu được ghi, kể cả từ thư viện bên thứ ba.

Ví dụ, giới hạn DEBUG vào package cần điều tra:

~~~yaml
logging:
  level:
    root: INFO
    com.example.checkout: DEBUG
    org.springframework: INFO
~~~

Không nên bật DEBUG cho toàn bộ ứng dụng trong thời gian dài. Một package hẹp giúp giảm volume, giảm khả năng lộ dữ liệu từ thư viện và làm log dễ đọc hơn.

### 4.1. Ghi log theo cấu trúc và allowlist

Ưu tiên log các trường có mục đích rõ:

~~~java
logger.info(
    "Checkout completed: result={}, paymentMethod={}, durationMs={}",
    "success",
    paymentMethod,
    durationMs
);
~~~

Ví dụ này ghi kết quả, phương thức thanh toán đã chuẩn hóa và thời lượng. Không truyền toàn bộ request object, customer object hoặc payment object vào logger vì toString() có thể chứa nhiều trường hơn dự kiến.

Không nên log:

~~~java
logger.debug("Request headers: {}", request.getHeaders());
logger.debug("Request body: {}", requestBody);
logger.error("Payment failed for request: {}", request);
~~~

Các câu lệnh trên có thể đưa Authorization header, cookie, body hoặc dữ liệu thanh toán vào log sink.

### 4.2. Parameterized logging không phải redaction

Parameterized logging giúp tránh tạo chuỗi khi log level bị tắt và giảm chi phí nối chuỗi. Nó không tự che dữ liệu nhạy cảm.

~~~java
logger.debug("Customer lookup failed: customerId={}", customerId);
~~~

Đoạn code vẫn ghi customerId nguyên dạng. Trước khi log, cần quyết định trường đó có được phép ghi không, có cần biến đổi không và người nhận log có được phép xem không.

Masking hoặc hashing chỉ có ý nghĩa khi thiết kế theo mục tiêu. Hash không khóa có thể bị dò ngược với tập giá trị nhỏ; HMAC dùng khóa bí mật có thể tạo mã giả danh ổn định nhưng vẫn cần bảo vệ như dữ liệu có thể liên kết.

## 5. Bật debug có phạm vi và thời hạn

Khi cần bật debug trong production, hãy giới hạn:

- Package hoặc component cụ thể.
- Một instance hoặc một nhóm nhỏ.
- Một khoảng thời gian xác định.
- Một loại tín hiệu hoặc một câu hỏi điều tra.
- Một log sink đã được kiểm soát quyền truy cập.

Quy trình gợi ý:

1. Ghi lại lỗi cần điều tra và thông tin tối thiểu cần thu thập.
2. Chọn package/logger hoặc component cần tăng log level.
3. Xác nhận log pattern và redaction trước khi bật.
4. Bật ở một instance hoặc một khoảng traffic giới hạn.
5. Theo dõi volume, latency, disk usage và dữ liệu nhạy cảm.
6. Tắt debug ngay khi đủ bằng chứng hoặc hết thời hạn.
7. Xác nhận logger đã trở về mức ban đầu.
8. Xóa hoặc rút ngắn retention của file chẩn đoán tạm theo chính sách.

Không bật debug vô thời hạn chỉ vì chưa biết lỗi có tái xuất hiện hay không. Nếu cần quan sát lâu dài, thiết kế metric, trace attributes hoặc log fields có cấu trúc với allowlist rõ ràng.

## 6. OpenTelemetry Java agent và SDK diagnostics

Java agent có cơ chế debug riêng để hỗ trợ chẩn đoán quá trình khởi tạo, instrumentation và cấu hình agent. Tùy phiên bản, có thể bật bằng system property:

~~~bash
-Dotel.javaagent.debug=true
~~~

Debug mode có thể tạo lượng log lớn và tiết lộ thông tin về class loading, instrumentation, exporter hoặc môi trường chạy. Chỉ bật trong thời gian ngắn, thu output vào nơi hạn chế truy cập và kiểm tra trước khi gửi log ra ngoài.

Cần phân biệt:

- Log level của ứng dụng Spring Boot điều khiển logger của ứng dụng/framework.
- Java agent debug điều khiển thông tin chẩn đoán của agent.
- OpenTelemetry SDK internal logger phản ánh hoạt động của SDK như exporter hoặc metric reader.
- Telemetry do ứng dụng export là traces, metrics và logs đi qua Collector.

Tăng log level của ứng dụng không nhất thiết bật agent debug. Ngược lại, bật agent debug không đồng nghĩa mọi span attributes đều được ghi vào file log. Mỗi nguồn có cấu hình và nơi xuất riêng.

Không gửi nguyên stdout/stderr của JVM cho bên thứ ba nếu chưa kiểm tra nội dung. Log startup có thể chứa JVM arguments, classpath, endpoint, tên secret reference hoặc cấu hình triển khai.

## 7. Spring Boot Actuator là một bề mặt chẩn đoán

Actuator cung cấp các endpoint để xem trạng thái và quản lý ứng dụng. Một số endpoint rất hữu ích nhưng có thể tiết lộ cấu hình hoặc dữ liệu runtime.

| Endpoint | Công dụng | Rủi ro |
|---|---|---|
| /actuator/health | Trạng thái health | Có thể tiết lộ chi tiết dependency nếu bật show-details |
| /actuator/info | Thông tin ứng dụng/build | Lộ version, commit hoặc metadata nội bộ |
| /actuator/loggers | Xem và thay đổi log level | Có thể bật DEBUG hoặc thay đổi hành vi logging |
| /actuator/env | Environment và property sources | Lộ tên biến, endpoint hoặc giá trị cấu hình nếu hiển thị |
| /actuator/configprops | Configuration properties | Có thể tiết lộ cấu trúc cấu hình và giá trị |
| /actuator/heapdump | Tải heap dump | Có thể chứa secret và dữ liệu trong bộ nhớ |
| /actuator/threaddump | Thread dump | Lộ stack, tên lớp, tên thread và trạng thái runtime |
| /actuator/mappings | Các route được đăng ký | Lộ cấu trúc API và endpoint nội bộ |
| /actuator/httpexchanges | Thông tin HTTP exchange nếu được cấu hình | Có thể chứa URL, header hoặc metadata request |
| /actuator/conditions | Điều kiện auto-configuration | Lộ cấu trúc framework và cấu hình ứng dụng |

Chỉ expose endpoint thật sự cần thiết. Không mở rộng tất cả endpoints chỉ để tiện debug.

### 7.1. Cấu hình exposure theo allowlist

Ví dụ cấu hình chỉ expose health, info và loggers:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,loggers
  server:
    port: 8081
~~~

Port quản lý riêng giúp tách traffic quản trị khỏi traffic ứng dụng, nhưng không tự tạo bảo mật. Cần giới hạn network path bằng NetworkPolicy/firewall và xác thực/ủy quyền bằng Spring Security hoặc cơ chế quản lý tương đương.

Endpoint loggers cho phép thay đổi mức log ở runtime. Chỉ cấp quyền này cho vai trò vận hành được phép và ghi audit thay đổi.

### 7.2. Ẩn giá trị environment và configuration

Ở các phiên bản Spring Boot hỗ trợ thuộc tính show-values, có thể giữ giá trị ở chế độ không hiển thị:

~~~yaml
management:
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
~~~

Tên thuộc tính và hành vi sanitize phụ thuộc phiên bản Spring Boot. Với phiên bản cũ hơn, cần kiểm tra các tùy chọn sanitize tương ứng và cấu hình security cho endpoint. Không giả định mọi secret đều tự động bị che chỉ vì key có chữ password hoặc token.

Ngay cả khi value được che, endpoint vẫn có thể tiết lộ tên property, nguồn cấu hình, tên secret hoặc cấu trúc hệ thống. Hãy coi quyền truy cập Actuator là quyền truy cập thông tin vận hành.

## 8. Heap dump, core dump và thread dump

### 8.1. Heap dump

Heap dump ghi lại object graph trong heap JVM. Nó rất hữu ích khi điều tra memory leak, retained objects hoặc object tăng bất thường.

Heap dump có thể chứa:

- String và byte array đang giữ request/response body.
- Access token, refresh token hoặc credential.
- Session và cache entries.
- Dữ liệu người dùng hoặc giao dịch.
- Cấu hình runtime và object chứa secret.

Hãy lưu heap dump trong vùng lưu trữ riêng, mã hóa, hạn chế người đọc và đặt retention ngắn. Không đính kèm heap dump trực tiếp vào ticket công khai hoặc email hỗ trợ không được bảo vệ.

### 8.2. Core dump

Core dump có thể chứa ảnh chụp bộ nhớ tiến trình ở cấp hệ điều hành. Tùy runtime và cách tạo, nó có thể bao gồm dữ liệu nhạy cảm tương tự heap dump cùng thông tin tiến trình khác.

Kiểm soát core dump như một bản sao dữ liệu production. Hạn chế quyền đọc trên host, volume và hệ thống thu thập crash artifacts. Không bật upload core dump tự động đến dịch vụ ngoài nếu chưa đánh giá luồng dữ liệu.

### 8.3. Thread dump

Thread dump thường dùng để tìm deadlock, thread starvation, lock contention hoặc tác vụ bị treo. Nó ít có khả năng chứa toàn bộ heap hơn heap dump, nhưng vẫn có thể tiết lộ:

- Tên lớp, package và phương thức nội bộ.
- URL hoặc tên queue nếu được dùng trong thread name.
- Stack của thư viện bảo mật, database và messaging.
- Thread context hoặc metadata được đưa vào tên tác vụ.

Thread dump thường đủ cho nhiều tình huống chẩn đoán hiệu năng mà không cần thu heap dump. Tuy vậy, vẫn phải giới hạn nơi lưu và người truy cập.

## 9. Java Flight Recorder và profiler

Java Flight Recorder (JFR) thu thập sự kiện runtime để phân tích CPU, allocation, lock, GC và hoạt động của JVM. JFR recording có thể chứa class/method names, thread names, stack traces, event payload và metadata ứng dụng tùy event settings.

Khi dùng JFR:

- Chọn profile/settings phù hợp với câu hỏi điều tra.
- Không bật custom event chứa request body hoặc secret.
- Giới hạn thời gian ghi và dung lượng recording.
- Lưu file ở vùng được bảo vệ.
- Xóa recording sau thời hạn đã xác định.
- Kiểm tra file trước khi chia sẻ với nhóm khác hoặc nhà cung cấp.

Profiler hoặc allocation tracker có thể làm tăng overhead và tạo artifact chứa thông tin runtime. Đánh giá chi phí và rủi ro trên staging trước khi bật liên tục ở production.

## 10. JMX và endpoint quản trị

JMX có thể expose MBeans để xem metrics JVM, thread, memory pool và trạng thái thư viện. Nếu JMX remote không được bảo vệ, người không có quyền có thể xem thông tin nội bộ hoặc thực hiện thao tác quản trị tùy MBean được expose.

Thực hành an toàn:

- Không expose JMX remote trực tiếp ra Internet.
- Bật authentication và TLS theo cấu hình môi trường.
- Giới hạn network access đến host/port quản trị.
- Dùng tài khoản có quyền tối thiểu.
- Không expose MBean tùy chỉnh có thể trả secret hoặc dữ liệu người dùng.
- Audit các thao tác quản trị nếu nền tảng hỗ trợ.

Một endpoint chẩn đoán chỉ nên truy cập được từ mạng quản trị hoặc qua cơ chế truy cập có kiểm soát. Đổi port không phải biện pháp bảo mật.

## 11. Collector debug exporter có thể in toàn bộ telemetry

OpenTelemetry Collector có debug exporter để hiển thị telemetry trong log của Collector. Nó hữu ích khi xác nhận receiver và processor đang tạo ra dữ liệu nào.

Ví dụ:

~~~yaml
exporters:
  debug:
    verbosity: detailed

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp/backend, debug]
~~~

Với verbosity chi tiết, output có thể chứa span name, resource attributes, span attributes, events và status. Với metrics/logs, output có thể chứa metric attributes, datapoint values hoặc log body.

Khi bật debug exporter:

- Chỉ dùng trong staging hoặc một instance production được kiểm soát khi thật sự cần.
- Hạn chế verbosity và chỉ giữ output cần cho câu hỏi điều tra.
- Đưa stdout/stderr vào sink riêng có quyền truy cập hạn chế.
- Kiểm tra redaction trước khi debug exporter nhận dữ liệu.
- Giới hạn thời gian và volume.
- Gỡ exporter khỏi pipeline sau khi chẩn đoán xong.

debug exporter là một exporter trong pipeline. Nếu pipeline đã có processor redaction trước exporter, debug exporter sẽ nhìn thấy dữ liệu sau các processor đó. Tuy nhiên, nếu redaction chưa đầy đủ hoặc dữ liệu nhạy cảm nằm trong trường khác, debug output vẫn có thể làm lộ dữ liệu.

### 11.1. Phân biệt debug exporter và Collector internal debug logs

Debug exporter in nội dung telemetry mà nó nhận. Collector internal debug logs phản ánh hoạt động bên trong Collector như khởi tạo component, retry, lỗi cấu hình hoặc kết nối exporter.

Hai nguồn này không giống nhau:

- Bật log level DEBUG của Collector không đồng nghĩa tự động in mọi span.
- Thêm debug exporter có thể in payload telemetry chi tiết.
- Bật cả hai có thể tăng volume và bề mặt dữ liệu được ghi.

Khi chẩn đoán lỗi exporter, ưu tiên metrics/logs nội bộ trước. Chỉ thêm debug exporter khi cần xem payload cụ thể và đã có kiểm soát dữ liệu.

## 12. zpages và pprof của Collector

Collector có các extension phục vụ chẩn đoán runtime:

- zpages cung cấp trang thông tin nội bộ về hoạt động của Collector và pipeline.
- pprof cung cấp endpoint profiling để phân tích CPU, heap và runtime.

Ví dụ cấu hình giới hạn ở loopback:

~~~yaml
extensions:
  zpages:
    endpoint: 127.0.0.1:55679
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [zpages, pprof]
~~~

Port và schema có thể thay đổi theo Collector distribution/version. Hãy kiểm tra tài liệu của component đang dùng.

Không expose các endpoint này qua public Service. zpages có thể tiết lộ trạng thái pipeline và thông tin chẩn đoán; pprof có thể tạo profile chứa tên hàm, stack và thông tin phân bổ bộ nhớ. Chỉ cho phép truy cập từ máy quản trị hoặc tunnel được kiểm soát, và tắt extension khi không cần.

## 13. Bảo vệ dữ liệu trước khi ghi log

Lớp bảo vệ tốt nhất là không tạo log chứa dữ liệu nhạy cảm ngay từ đầu. Redaction tại Collector có thể làm lớp phòng thủ bổ sung, nhưng dữ liệu đã được ghi ra stdout, file hoặc debug sink trước khi tới Collector thì Collector không thể thu hồi.

Áp dụng theo thứ tự:

1. Xác định mục tiêu chẩn đoán và trường tối thiểu cần có.
2. Chọn allowlist các field được phép log.
3. Không ghi secret, credential hoặc payload đầy đủ.
4. Chuẩn hóa giá trị động thành nhóm hoặc mã lỗi.
5. Mask hoặc pseudonymize identifier khi thật sự cần liên kết.
6. Kiểm tra toString() của object và exception message.
7. Kiểm thử bằng dữ liệu tổng hợp có chứa canary secret để xác nhận không bị ghi.

Ví dụ log an toàn hơn:

~~~java
logger.warn(
    "Payment authorization rejected: provider={}, reasonCode={}, traceId={}",
    providerName,
    reasonCode,
    traceId
);
~~~

Ví dụ này dùng provider và reason code đã chuẩn hóa. traceId chỉ nên ghi nếu chính sách log cho phép correlation ID; không ghi access token hoặc toàn bộ response từ payment provider.

## 14. Redaction và lọc ở Collector

Collector có thể thêm lớp kiểm soát cho telemetry trước khi export. Ví dụ attributes processor xóa một số span/log attributes:

~~~yaml
processors:
  attributes/redact:
    actions:
      - key: user.email
        action: delete
      - key: http.request.header.authorization
        action: delete
      - key: session.token
        action: delete
~~~

Pipeline:

~~~yaml
service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [attributes/redact, batch]
      exporters: [otlp/backend]
    logs:
      receivers: [otlp]
      processors: [attributes/redact, batch]
      exporters: [otlp/backend]
~~~

Đây là ví dụ khung. Cần kiểm tra đúng processor và tín hiệu được hỗ trợ, đồng thời cấu hình các trường thực tế trong dữ liệu.

Attributes processor không tự động xóa secret khỏi mọi nơi. Dữ liệu có thể nằm trong:

- Resource attributes.
- Span attributes hoặc span events.
- Log record attributes.
- Log body.
- Exception message hoặc stack trace.
- Baggage được chuyển thành attributes.
- Metric datapoint attributes.

Với trường phức tạp hoặc dữ liệu nằm trong body, cần dùng transform/redaction phù hợp hoặc loại bỏ ngay tại nguồn. Filter processor loại cả record khi điều kiện khớp; nó không phải công cụ xóa riêng một trường.

Nếu debug exporter được thêm vào pipeline sau redaction, nó vẫn có thể in những trường còn lại. Nếu ứng dụng tự ghi debug log trước khi gửi OTLP, Collector không kiểm soát được log đó.

## 15. Không để baggage trở thành kênh truyền secret

Baggage được thiết kế để truyền context key/value giữa các service. Nếu upstream đưa thông tin nhạy cảm vào baggage, giá trị có thể được propagate qua nhiều hop và được instrumentation đưa vào span hoặc log tùy cấu hình.

Không dùng baggage cho:

- Access token hoặc session secret.
- Email, số điện thoại hoặc dữ liệu nhận dạng trực tiếp.
- Dữ liệu thanh toán.
- Request body hoặc thông tin xác thực.
- Giá trị chỉ một service có quyền xem.

Chỉ truyền metadata cần thiết, có tập giá trị giới hạn và được phê duyệt. Khi gửi request ra bên ngoài trust boundary, cân nhắc xóa hoặc giới hạn baggage trước khi propagate.

## 16. Bảo vệ log sink và diagnostic artifacts

Ngay cả khi nội dung đã được giảm thiểu, nơi lưu log và dump vẫn cần được bảo vệ.

| Kiểm soát | Mục đích |
|---|---|
| RBAC/least privilege | Chỉ người cần chẩn đoán mới xem được dữ liệu |
| TLS khi truyền | Bảo vệ log và artifact khi chuyển giữa hệ thống |
| Encryption at rest | Giảm rủi ro khi storage hoặc backup bị truy cập trái phép |
| Network segmentation | Tách endpoint quản trị khỏi traffic công khai |
| Audit access | Biết ai xem, tải hoặc chia sẻ artifact |
| Retention có giới hạn | Giảm thời gian dữ liệu nhạy cảm tồn tại |
| Secure deletion | Xử lý bản sao tạm và file dump sau khi hết mục đích |
| Redacted support bundle | Chỉ chia sẻ phần cần thiết cho bên nhận |

Không mặc định log sink nội bộ là nơi an toàn. Quyền đọc log thường rộng hơn quyền truy cập database hoặc hệ thống nghiệp vụ, nên log có thể trở thành đường rò rỉ dữ liệu mới.

## 17. Chia sẻ support bundle an toàn

Support bundle thường được tạo khi cần gửi bằng chứng cho nhóm nền tảng hoặc nhà cung cấp. Một bundle có thể bao gồm application logs, Collector logs, configuration, environment metadata, heap/thread dump, JFR và profile.

Trước khi chia sẻ:

1. Liệt kê file và nguồn tạo ra từng file.
2. Xác định dữ liệu có thể chứa credential, PII hoặc thông tin nội bộ.
3. Loại file không cần thiết.
4. Redact endpoint, token, header, body và identifier theo chính sách.
5. Kiểm tra lại nội dung sau redaction.
6. Dùng kênh chia sẻ được phê duyệt và quyền truy cập theo người nhận.
7. Đặt thời hạn tải xuống và xóa bản chia sẻ sau khi hoàn tất.
8. Ghi lại mục đích, người nhận và thời điểm chia sẻ.

Không gửi heap dump hoặc core dump qua ticket công khai. Nếu nhà cung cấp cần artifact đầy đủ, dùng kênh hỗ trợ bảo mật được phê duyệt và xác nhận điều khoản xử lý dữ liệu.

## 18. Môi trường staging và dữ liệu tổng hợp

Nhiều lỗi instrumentation có thể tái hiện bằng dữ liệu tổng hợp mà không cần sao chép dữ liệu production.

Một môi trường staging an toàn nên:

- Dùng account và token giả lập.
- Dùng email, số điện thoại và định danh tổng hợp.
- Thay dữ liệu thanh toán bằng fixture.
- Giữ cấu trúc payload giống production nhưng không chứa dữ liệu thật.
- Bật debug exporter và zpages chỉ trong thời gian thử nghiệm.
- Xác minh log output và telemetry output trước khi áp dụng cấu hình tương tự ở production.

Nếu cần tái hiện một lỗi production, tạo bản sao tối thiểu đã loại hoặc biến đổi dữ liệu nhạy cảm. Không sao chép toàn bộ heap, request body hoặc log file sang staging nếu không có mục đích và quyền rõ ràng.

## 19. Quy trình điều tra sự cố an toàn

Một quy trình có thể áp dụng cho ứng dụng Spring Boot và Collector:

1. Mô tả triệu chứng, thời điểm và phạm vi service bị ảnh hưởng.
2. Kiểm tra metrics, trace và log hiện có trước khi bật debug.
3. Chọn một giả thuyết và xác định bằng chứng tối thiểu cần thu.
4. Ưu tiên tăng log level cho một package hoặc instance cụ thể.
5. Kiểm tra logger không ghi header, body, token hoặc exception message nhạy cảm.
6. Nếu cần Actuator, chỉ expose endpoint cần thiết qua mạng quản trị và tài khoản phù hợp.
7. Nếu cần Collector debug exporter, chỉ thêm trong thời gian ngắn và kiểm tra payload sau redaction.
8. Nếu cần heap/thread dump hoặc JFR, lưu vào storage hạn chế quyền và retention.
9. Thu thập bằng chứng, ghi lại cấu hình debug đã thay đổi.
10. Tắt debug, đóng endpoint tạm và khôi phục cấu hình ban đầu.
11. Xóa hoặc bảo vệ artifacts theo chính sách retention.
12. Ghi lại nguyên nhân gốc và cải thiện metric/trace/log có cấu trúc để lần sau không cần thu thập rộng.

Không thu thập mọi loại artifact cùng lúc. Bắt đầu bằng dữ liệu ít xâm lấn như metrics và log đã được lọc; chỉ tăng mức chẩn đoán khi bằng chứng chưa đủ.

## 20. Kiểm thử rò rỉ dữ liệu trong debug output

Có thể dùng synthetic canary values để xác minh dữ liệu nhạy cảm không xuất hiện trong log hoặc artifact.

Ví dụ fixture:

~~~text
Authorization: Bearer CANARY_SECRET_DO_NOT_LOG
Cookie: session=CANARY_SESSION_DO_NOT_LOG
email: canary-user@example.invalid
request-body: CANARY_PRIVATE_PAYLOAD
~~~

Gửi fixture qua một luồng kiểm thử rồi tìm các giá trị canary trong:

- Application stdout/stderr.
- File log và log aggregator.
- OpenTelemetry spans, events và attributes.
- Collector internal logs và debug exporter output.
- Actuator response.
- Support bundle được tạo.

Kết quả mong đợi:

- Secret và payload không xuất hiện.
- Trường được phép xuất hiện ở dạng đã chuẩn hóa hoặc giả danh.
- Trace/log correlation vẫn hoạt động bằng ID được phê duyệt.
- Redaction không xóa mất toàn bộ thông tin cần chẩn đoán.

Không dùng secret production thật làm canary. Dùng chuỗi tổng hợp dễ tìm và không có quyền truy cập hệ thống.

## 21. Chẩn đoán vấn đề thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Log volume tăng đột biến | Root logger hoặc nhiều package cùng bật DEBUG | Thu hẹp logger, giới hạn thời gian và instance |
| Token xuất hiện trong log | Log toàn bộ headers hoặc request object | Dùng allowlist và redaction tại nguồn |
| Actuator lộ cấu hình | Expose env/configprops hoặc show-values quá rộng | Thu hẹp exposure, sanitize và áp dụng RBAC |
| Người dùng có thể đổi log level | /actuator/loggers không được bảo vệ | Giới hạn network và quyền quản trị |
| Debug exporter in dữ liệu người dùng | Verbosity chi tiết và pipeline chưa redaction đầy đủ | Gỡ exporter, kiểm tra sink và sửa redaction |
| Heap dump có credential | Secret hoặc request data còn trong heap | Bảo vệ artifact như dữ liệu nhạy cảm; hạn chế chia sẻ |
| Exemplar/log liên kết đến người dùng | Attributes hoặc baggage chứa identifier | Giảm thiểu dữ liệu và dùng correlation ID được phê duyệt |
| Support bundle bị từ chối | Chứa dữ liệu không được phép chia sẻ | Tạo bundle tối thiểu và kiểm tra sau redaction |
| zpages/pprof truy cập được từ bên ngoài | Endpoint bind public hoặc thiếu NetworkPolicy | Bind loopback và giới hạn mạng quản trị |
| Debug mode vẫn bật sau sự cố | Không có thời hạn hoặc bước rollback | Khôi phục log level và thêm cơ chế hết hạn |

## 22. Nguyên tắc bảo vệ dữ liệu chẩn đoán

Debug logs và diagnostic artifacts cần được xem là dữ liệu có thể chứa bí mật. Bắt đầu bằng việc xác định mục tiêu điều tra, thu thập ít nhất có thể và tránh ghi trực tiếp credential, header, body, query parameter hoặc exception message chưa được kiểm tra. Dùng allowlist và redaction tại nguồn; coi Collector redaction là lớp phòng thủ bổ sung.

Spring Boot Actuator, Java agent debug, Collector debug exporter, zpages, pprof, JMX, heap dump, thread dump và JFR đều cần phạm vi truy cập, thời hạn và nơi lưu rõ ràng. Bật debug có mục tiêu, tắt ngay sau khi đủ bằng chứng, bảo vệ artifact bằng RBAC, mã hóa, audit và retention giới hạn. Trước khi chia sẻ support bundle, kiểm tra từng file và loại dữ liệu không cần thiết.

## Tài liệu tham khảo

- [Spring Boot Actuator — Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot Actuator — Monitoring and Management over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html)
- [OpenTelemetry Java — Agent Configuration](https://opentelemetry.io/docs/zero-code/java/agent/configuration/)
- [OpenTelemetry Collector — Debug Exporter](https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/debugexporter)
- [OpenTelemetry Collector Contrib — zPages Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/zpagesextension)
- [OpenTelemetry Collector Contrib — pprof Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/pprofextension)
- [OpenTelemetry Baggage Specification](https://opentelemetry.io/docs/specs/otel/baggage/)
- [OpenJDK — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf)

## Kết luận

Nhật ký debug và công cụ chẩn đoán có thể ghi lại nhiều dữ liệu hơn telemetry thông thường, bao gồm credential, request/response body, exception, cấu hình và trạng thái bộ nhớ. Hãy giới hạn dữ liệu ngay tại nguồn, chỉ bật logger hoặc endpoint cần thiết, bảo vệ Actuator và các công cụ như debug exporter, zpages, pprof, JMX, heap dump và JFR. Diagnostic artifacts cần được mã hóa, giới hạn người truy cập, audit và xóa theo retention. Quy trình điều tra tốt thu thập bằng chứng tối thiểu, kiểm tra rò rỉ bằng dữ liệu canary và tắt mọi chế độ debug sau khi hoàn tất.
