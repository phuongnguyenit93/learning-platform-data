# Classloader, nhiều agent và xung đột tích hợp

OpenTelemetry Java Agent tự động quan sát ứng dụng bằng cách can thiệp vào quá trình nạp class và biến đổi bytecode. Cách tích hợp này giúp thu thập telemetry từ HTTP server, HTTP client, JDBC, messaging và nhiều thư viện mà không cần sửa từng lời gọi trong code nghiệp vụ. Tuy nhiên, một JVM thực tế có thể chứa nhiều classloader, nhiều phiên bản thư viện và nhiều Java Agent cùng hoạt động. Nếu các thành phần không nhìn thấy cùng class, biến đổi cùng method hoặc khởi tạo nhiều pipeline instrumentation, ứng dụng có thể gặp lỗi khởi động, lỗi liên kết class, span trùng hoặc log bị gửi nhiều lần.

Trong module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, Java Agent là một cách tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot. Muốn vận hành ổn định, cần hiểu ranh giới classloader, thứ tự agent, phạm vi của từng instrumentation và cách tránh hai cơ chế cùng instrument một thư viện.

## 1. Java Agent hoạt động ở đâu trong vòng đời JVM?

Java Agent dùng Java Instrumentation API để nhận quyền quan sát và biến đổi class trong JVM. Agent được khai báo bằng tùy chọn -javaagent trên command line. JVM gọi phương thức premain của agent trước khi gọi main của ứng dụng.

Ví dụ khởi chạy:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
~~~

Trong giai đoạn khởi động, agent có thể:

- Khởi tạo cấu hình và thành phần runtime của agent.
- Đăng ký ClassFileTransformer để quan sát bytecode khi class được định nghĩa.
- Xác định class/method thuộc thư viện mà instrumentation hỗ trợ.
- Biến đổi bytecode để thêm lời gọi instrumentation.
- Khởi tạo exporter và gửi telemetry theo cấu hình.
- Cung cấp cơ chế để instrumentation tạo span, metric và log theo phiên bản agent hỗ trợ.

Java Agent không cần sửa source code hoặc đóng gói logic instrumentation trực tiếp vào từng class ứng dụng. Nó hoạt động ở cấp JVM và có thể quan sát cả thư viện bên thứ ba nếu phiên bản agent có instrumentation tương thích.

## 2. Classloader trong Java

JVM không chỉ có một classloader. Một class được xác định bởi tên đầy đủ và classloader đã định nghĩa class đó. Hai class cùng tên nhưng được định nghĩa bởi hai classloader khác nhau vẫn là hai kiểu khác nhau đối với JVM.

Các lớp classloader thường gặp gồm:

- **Bootstrap classloader:** nạp các class nền tảng cốt lõi của Java.
- **Platform classloader:** nạp các module/thư viện nền tảng được giao cho lớp này.
- **Application classloader:** nạp class từ classpath hoặc module path của ứng dụng.
- **Custom classloader:** được framework, plugin system, application server hoặc môi trường chạy tạo để cô lập ứng dụng và thư viện.

Mô hình đơn giản:

~~~mermaid
flowchart TD
    A["Bootstrap classloader"] --> B["Platform classloader"]
    B --> C["Application classloader"]
    C --> D["Application classes"]
    C --> E["Framework và dependencies"]
    F["Custom / plugin classloader"] --> G["Plugin hoặc deployment riêng"]
    H["Java Agent runtime"] --> I["Instrumentation helpers"]
    I -. "tương tác qua cơ chế agent" .-> C
    I -. "có thể hỗ trợ class mục tiêu" .-> F
~~~

Đây là sơ đồ khái niệm. Cấu trúc classloader cụ thể phụ thuộc JVM, agent và framework. Java Agent có thể dùng classloader riêng cho mã nội bộ, đồng thời dùng cơ chế hỗ trợ để các helper cần thiết có thể được nhìn thấy ở nơi bytecode đã biến đổi gọi đến.

## 3. Vì sao classloader quan trọng với instrumentation?

Instrumentation không chỉ cần tìm đúng class theo tên. Bytecode được thêm vào phải tham chiếu được các helper class, interface và method mà nó cần gọi.

Giả sử agent biến đổi một method của thư viện HTTP để gọi helper:

~~~java
public Response execute(Request request) {
    // Bytecode được agent biến đổi có thể gọi helper trước/sau lời gọi gốc.
    return originalExecute(request);
}
~~~

Nếu class mục tiêu nhìn thấy helper qua một classloader khác với classloader đang định nghĩa helper, JVM có thể không liên kết được bytecode.

Các lỗi có thể xuất hiện:

| Lỗi | Nguyên nhân có thể |
|---|---|
| ClassNotFoundException | Classloader được dùng để tìm class không nhìn thấy class cần thiết |
| NoClassDefFoundError | Class từng được tìm thấy nhưng không thể định nghĩa/liên kết ở lần dùng hiện tại, hoặc khởi tạo trước đó thất bại |
| ClassCastException giữa hai class cùng tên | Hai class được định nghĩa bởi các classloader khác nhau |
| LinkageError | Xung đột định nghĩa, chữ ký hoặc ràng buộc liên kết class |
| NoSuchMethodError | Bytecode được biên dịch theo chữ ký không khớp phiên bản class thực tế |
| IllegalAccessError | Truy cập class/member bị giới hạn bởi visibility hoặc module boundary |

Một thông báo như `com.example.Type cannot be cast to com.example.Type` thường gợi ý rằng hai bản Type đến từ hai classloader khác nhau. Kiểm tra tên class là chưa đủ; cần kiểm tra cả defining classloader.

## 4. Cô lập classloader của agent

Java Agent thường đóng gói các thư viện nội bộ và instrumentation riêng. Việc cô lập này giảm nguy cơ dependency của agent xung đột trực tiếp với dependency mà ứng dụng sử dụng.

Tùy thiết kế và phiên bản, agent có thể:

- Nạp phần lớn mã nội bộ bằng classloader riêng.
- Dùng các helper class được đưa vào vùng classloader mà class đã biến đổi có thể nhìn thấy.
- Dùng API hoặc bridge để trao đổi dữ liệu giữa mã ứng dụng và runtime agent.
- Shading một số dependency nội bộ để giảm xung đột tên class.

Không nên giả định mọi class của agent đều nằm trong application classloader hoặc mọi helper đều nằm trong bootstrap classloader. Chi tiết triển khai là nội bộ của agent và có thể thay đổi giữa các phiên bản.

Điều cần kiểm tra khi viết extension hoặc instrumentation riêng là class nào được nạp bởi classloader nào, class mục tiêu có thể nhìn thấy helper hay không và dependency nào được chia sẻ qua ranh giới đó.

## 5. Classloader trong Spring Boot và application server

Ứng dụng Spring Boot chạy bằng executable JAR thường có cơ chế nạp thư viện riêng của launcher. Một số môi trường còn dùng classloader tùy chỉnh cho nested JAR, plugin hoặc DevTools restart.

Trong application server như Tomcat, Jetty hoặc máy chủ Jakarta EE, mỗi deployment có thể có classloader riêng. Một số server áp dụng parent-first, một số hỗ trợ child-first hoặc chính sách riêng cho package được chia sẻ.

Các tình huống cần chú ý:

- Hai ứng dụng cùng server có thể đóng gói hai phiên bản của một thư viện.
- Một thư viện có thể được server cung cấp ở shared classloader và đồng thời có bản trong WAR.
- Plugin hoặc module có thể nạp class theo thread context classloader.
- DevTools có thể tạo restart classloader để nạp lại code ứng dụng.
- Undeploy/redeploy có thể giữ classloader cũ nếu thread, static registry hoặc listener vẫn giữ tham chiếu đến class của deployment.

Khi agent instrument một thư viện được chia sẻ, cần kiểm tra nó đang được nạp ở shared loader hay loader của từng ứng dụng. Nếu mỗi deployment có một classloader riêng, telemetry cần giữ đúng Resource/service identity để phân biệt các service hoặc ứng dụng.

## 6. Parent-first và child-first delegation

Trong mô hình parent-first, classloader thường hỏi parent trước khi tự tìm class. Cách này khuyến khích chia sẻ các class nền tảng và thư viện chung.

Trong mô hình child-first, classloader có thể ưu tiên tìm class trong vùng của chính nó trước. Cách này hỗ trợ cô lập dependency nhưng có thể tạo nhiều bản của cùng một API hoặc thư viện.

| Mô hình | Hành vi khái quát | Rủi ro cần lưu ý |
|---|---|---|
| Parent-first | Ưu tiên class từ parent | Ứng dụng có thể nhận phiên bản shared thay vì phiên bản đóng gói |
| Child-first | Ưu tiên class từ child | Cùng một API có thể tồn tại ở nhiều loader |
| Package-specific delegation | Một số package dùng quy tắc riêng | Khó dự đoán nếu không biết chính sách server |

Nếu OpenTelemetry API hoặc thư viện instrumentation xuất hiện ở nhiều classloader, các static global, context storage hoặc registry có thể không được chia sẻ như mong đợi. Hãy tránh đóng gói các dependency trùng lặp không cần thiết và kiểm tra chính sách classloader của runtime.

## 7. Module system và quyền truy cập class

Từ Java 9, Java Platform Module System đặt thêm ranh giới truy cập giữa các module. Một instrumentation có thể cần truy cập class hoặc member vốn không được export/open cho module của agent.

Triệu chứng thường gặp là lỗi truy cập phản chiếu hoặc IllegalAccessError khi bytecode biến đổi gọi vào API không được phép.

Cách xử lý cần có căn cứ:

- Xác định module và package cụ thể đang bị chặn.
- Kiểm tra phiên bản Java Agent có hỗ trợ JDK và framework mục tiêu không.
- Chỉ thêm tùy chọn mở module khi tài liệu của agent hoặc lỗi runtime chỉ rõ yêu cầu.
- Giữ phạm vi mở ở mức package/module tối thiểu cần thiết.
- Kiểm tra lại sau khi nâng cấp JDK hoặc agent vì yêu cầu truy cập có thể thay đổi.

Không thêm hàng loạt tùy chọn mở toàn bộ module chỉ để che lỗi. Quyền truy cập quá rộng làm giảm tính cô lập và khiến nguyên nhân thực sự khó xác định.

## 8. Bytecode transformer và thời điểm class được nạp

Java Instrumentation API cho phép agent đăng ký ClassFileTransformer. Khi JVM định nghĩa một class, transformer có thể nhận bytecode và trả về bytecode đã biến đổi.

Quá trình khái quát:

~~~mermaid
sequenceDiagram
    participant JVM
    participant A as Agent A transformer
    participant O as OpenTelemetry transformer
    participant C as Classloader
    JVM->>A: Bytecode gốc
    A-->>JVM: Bytecode đã biến đổi
    JVM->>O: Kết quả từ bước trước
    O-->>JVM: Bytecode tiếp tục được biến đổi
    JVM->>C: Định nghĩa class
    C-->>JVM: Class sẵn sàng thực thi
~~~

Sơ đồ chỉ minh họa một chuỗi transformer. JVM có quy tắc gọi transformer theo loại transformer và thứ tự đăng ký; chi tiết còn phụ thuộc khả năng retransformation và cách các agent đăng ký transformer.

Instrumentation thường phải nhận diện đúng:

- Tên class và package.
- Interface hoặc superclass.
- Chữ ký method.
- Phiên bản thư viện.
- Classloader định nghĩa class.
- Điều kiện runtime hoặc module liên quan.

Nếu class đã được nạp trước khi transformer được đăng ký, agent có thể cần retransformation/redefinition nếu JVM và transformer hỗ trợ. Không phải mọi class đều có thể được biến đổi lại; có giới hạn về schema class và khả năng của transformer.

## 9. Nhiều Java Agent trong cùng một JVM

Một tiến trình Java có thể khởi chạy nhiều agent:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -javaagent:/opt/security/security-agent.jar \
  -javaagent:/opt/profiler/profiler-agent.jar \
  -jar application.jar
~~~

Các agent có thể phục vụ mục đích khác nhau:

- OpenTelemetry thu thập traces, metrics và logs.
- Security agent kiểm tra hành vi hoặc phát hiện rủi ro.
- Profiler đo CPU, allocation hoặc lock contention.
- Code coverage agent đo độ bao phủ khi test.
- APM agent khác tự động instrument thư viện và gửi telemetry đến nền tảng riêng.

Mỗi agent có thể đăng ký transformer, thêm helper, dùng classloader riêng và thay đổi hành vi của cùng một thư viện. Việc nhiều agent cùng tồn tại không mặc nhiên sai, nhưng phải kiểm tra tương thích.

Thứ tự khai báo -javaagent trên command line ảnh hưởng thứ tự khởi tạo premain và có thể ảnh hưởng thứ tự đăng ký transformer. Vì vậy, thứ tự có thể làm thay đổi bytecode cuối cùng. Không có một thứ tự duy nhất phù hợp với mọi tổ hợp agent; hãy thử nghiệm đúng phiên bản và cấu hình sẽ chạy production.

## 10. Xung đột khi nhiều agent instrument cùng thư viện

Hai agent có thể cùng instrument một method của HTTP client, servlet container, JDBC driver hoặc framework. Nếu cả hai biến đổi bytecode, kết quả phụ thuộc vào khả năng phối hợp transformer và giả định của từng agent.

Các dạng xung đột:

1. **Biến đổi chồng lấn:** hai transformer cùng sửa một method hoặc vùng bytecode.
2. **Helper visibility:** bytecode của agent này tham chiếu helper mà classloader mục tiêu không nhìn thấy.
3. **Giả định thứ tự:** agent sau giả định bytecode chưa bị agent trước thay đổi.
4. **Retransformation:** agent cố biến đổi lại class đã được agent khác thay đổi.
5. **Dependency mismatch:** agent mang dependency khác phiên bản với thư viện trong ứng dụng.
6. **Duplicate instrumentation:** cả hai agent tạo span hoặc log cho cùng một hoạt động.

Triệu chứng có thể là ứng dụng khởi động thất bại, lỗi verifier, LinkageError, request không hoàn tất, latency tăng hoặc telemetry bị nhân đôi.

Nếu xung đột chỉ xảy ra khi bật hai agent cùng lúc, hãy thử từng agent độc lập để xác định tương tác. Đừng vội kết luận lỗi thuộc về OpenTelemetry hoặc agent còn lại khi chưa có bản tái hiện tối thiểu.

## 11. Xung đột giữa OpenTelemetry Java Agent và SDK/starter trong ứng dụng

Một ứng dụng có thể được instrument theo nhiều cách:

- OpenTelemetry Java Agent tự động instrument framework.
- OpenTelemetry Spring Boot starter hoặc instrumentation starter cấu hình SDK và instrumentation.
- Ứng dụng tự tạo SDK và exporter.
- Thư viện instrumentation được thêm trực tiếp vào dependency.
- Code nghiệp vụ tự tạo span bằng OpenTelemetry API.

Các cách này có thể phối hợp, nhưng nếu cùng instrument một thư viện hoặc cùng khởi tạo pipeline thì sẽ gây trùng lặp.

Ví dụ, agent đã tạo SERVER span cho request Spring MVC, nhưng ứng dụng lại cài thêm instrumentation khác cũng tạo SERVER span cho cùng request. Trace có thể xuất hiện hai span đại diện cho một lần nhận request.

Một trường hợp khác là agent export qua OTLP trong khi SDK tự tạo trong ứng dụng cũng export cùng span hoặc log qua exporter thứ hai. Backend có thể nhận dữ liệu trùng hoặc service identity không nhất quán.

Nguyên tắc triển khai:

- Chọn một cơ chế sở hữu auto instrumentation cho mỗi thư viện/framework.
- Nếu dùng Java Agent, code custom thường chỉ cần OpenTelemetry API và lấy instance đã được cấu hình theo cơ chế mà agent hỗ trợ.
- Không tự tạo SDK/exporter thứ hai nếu agent hoặc starter đã sở hữu pipeline, trừ khi có kiến trúc nhiều pipeline được thiết kế rõ ràng.
- Kiểm tra dependency tree để tránh vô tình thêm nhiều phiên bản API/SDK/instrumentation.
- So sánh số span, parentage và exporter traffic trước/sau khi thêm starter hoặc instrumentation library.

## 12. Dùng OpenTelemetry API cho instrumentation thủ công

Khi Java Agent đã tự động instrument HTTP server, HTTP client hoặc JDBC, ứng dụng vẫn có thể tạo span nghiệp vụ riêng bằng OpenTelemetry API.

Ví dụ:

~~~java
OpenTelemetry openTelemetry = GlobalOpenTelemetry.get();
Tracer tracer = openTelemetry.getTracer("com.example.orders");

Span span = tracer.spanBuilder("order.validate")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder(order);
} catch (RuntimeException exception) {
    span.recordException(exception);
    span.setStatus(StatusCode.ERROR);
    throw exception;
} finally {
    span.end();
}
~~~

Span nghiệp vụ này bổ sung thông tin cho hoạt động validate. Nó không thay thế hoặc lặp lại SERVER span do agent tạo.

Khi dùng Java Agent, hãy xác minh cách truy cập OpenTelemetry instance do agent cung cấp và phiên bản API tương thích. Tránh gọi SDK builder để tạo một provider mới chỉ vì cần một tracer. Việc tạo SDK riêng có thể tách context, Resource và exporter khỏi pipeline mà agent quản lý.

## 13. Tránh duplicate span và duplicate telemetry

Duplicate span có thể xuất hiện khi cùng một hoạt động được instrument ở nhiều lớp. Ví dụ:

- Java Agent và Spring starter cùng instrument Spring MVC.
- Java Agent và HTTP client instrumentation thủ công cùng tạo CLIENT span.
- Hai APM agent cùng instrument JDBC.
- Một appender OpenTelemetry và Collector file receiver cùng gửi một log event.
- Hai MeterProvider cùng export một metric instrument.

Dấu hiệu nhận biết:

| Dấu hiệu | Cách kiểm tra |
|---|---|
| Hai SERVER span cho một request | So sánh span name, kind, start time và parent |
| Hai CLIENT span cho cùng outbound call | Kiểm tra instrumentation agent và thư viện client được thêm |
| Trace có hai nhánh gần như giống nhau | Kiểm tra nhiều agent hoặc context bị tạo lại |
| Metric/log tăng gấp đôi sau tích hợp | Kiểm tra provider, exporter, appender và receiver |
| Hai service identity cho cùng process | Kiểm tra Resource được tạo ở nhiều SDK/provider |

Cách khắc phục thường là tắt một instrumentation cụ thể, bỏ integration trùng hoặc thống nhất pipeline export. Tên tùy chọn tắt instrumentation có thể thay đổi theo phiên bản agent; tra danh sách cấu hình của đúng bản đang chạy trước khi áp dụng.

## 14. Extension và custom instrumentation của Java Agent

Khi instrumentation mặc định chưa hỗ trợ một thư viện hoặc hành vi riêng, có thể viết extension cho OpenTelemetry Java Agent. Extension có thể bổ sung instrumentation, cấu hình hoặc thành phần tích hợp theo cơ chế extension được agent hỗ trợ.

Extension cần được xây dựng theo đúng API/extension SPI và phiên bản tương thích với agent. Cần kiểm tra:

- Extension API version và agent version.
- Dependency nào được đóng gói cùng extension.
- Classloader dùng để nạp extension và helper.
- Package nào được instrument.
- Có instrumentation mặc định đã bao phủ cùng thư viện không.
- Có cần helper class visibility hoặc module access không.
- Cách cấu hình và triển khai extension trong runtime.

Không đưa toàn bộ agent JAR vào dependency của ứng dụng để dùng một extension. Extension là artifact riêng được agent nạp theo cơ chế cấu hình của nó. Giữ dependency tối thiểu và tránh đóng gói trùng các thư viện nội bộ của agent.

## 15. Classloader leak khi redeploy ứng dụng

Trong application server hoặc môi trường hỗ trợ hot reload, classloader của ứng dụng có thể cần được thu hồi sau khi undeploy. Nếu một thread hoặc static registry vẫn giữ tham chiếu đến class của deployment cũ, classloader có thể không được garbage collector thu hồi.

Nguồn giữ tham chiếu thường gặp:

- Thread do ứng dụng tạo nhưng không dừng.
- ThreadLocal còn giữ object của deployment.
- Scheduled task chưa hủy.
- Static singleton hoặc registry lưu callback của classloader cũ.
- Logging appender hoặc listener chưa unregister.
- MBean hoặc service registration chưa được gỡ.
- Agent extension giữ cache gắn với classloader ứng dụng.

Hậu quả có thể là tăng bộ nhớ sau nhiều lần redeploy, classloader cũ tồn tại hoặc log cảnh báo memory leak khi server dừng ứng dụng.

Khi viết instrumentation hoặc extension, tránh lưu Class, ClassLoader hoặc object ứng dụng trong static cache sống lâu nếu không có cơ chế cleanup. Hãy gắn lifecycle của listener, hook và task với deployment tương ứng.

## 16. Cấu hình agent và thứ tự khởi chạy

Một cấu hình khởi chạy tối thiểu cho Spring Boot:

~~~bash
OTEL_SERVICE_NAME=orders-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc

java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
~~~

Khi cần agent khác, thêm agent vào command line theo thứ tự đã kiểm thử:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -javaagent:/opt/security/security-agent.jar \
  -jar application.jar
~~~

Một số cấu hình hữu ích:

| Cấu hình | Mục đích |
|---|---|
| OTEL_SERVICE_NAME | Đặt service.name cho Resource |
| OTEL_EXPORTER_OTLP_ENDPOINT | Địa chỉ Collector hoặc OTLP endpoint |
| OTEL_EXPORTER_OTLP_PROTOCOL | Chọn protocol OTLP phù hợp |
| OTEL_TRACES_SAMPLER | Chọn chiến lược sampling trace |
| OTEL_LOG_LEVEL | Điều chỉnh mức log của thành phần OpenTelemetry có hỗ trợ cấu hình này |
| OTEL_JAVAAGENT_EXTENSIONS | Chỉ định extension JAR theo cơ chế agent hỗ trợ |
| otel.javaagent.debug | Bật log chẩn đoán chi tiết của Java Agent |

Tên biến môi trường và khả năng hỗ trợ phụ thuộc phiên bản agent. Với cấu hình extension hoặc debug, kiểm tra tài liệu đúng phiên bản đang triển khai. Không ghi credentials hoặc token vào command line nếu môi trường có thể lưu lại process arguments.

## 17. Chẩn đoán lỗi classloader và agent conflict

Khi ứng dụng gặp lỗi sau khi thêm Java Agent, cần thu thập bằng chứng theo từng lớp.

### 17.1. Kiểm tra cấu hình và phiên bản

Ghi nhận:

- Phiên bản JDK và vendor.
- Phiên bản OpenTelemetry Java Agent.
- Phiên bản Spring Boot và framework chính.
- Danh sách toàn bộ -javaagent theo đúng thứ tự.
- Các extension JAR.
- Cấu hình classloader của application server.
- Dependency versions của OpenTelemetry API/SDK và instrumentation thủ công.

Không chỉ kiểm tra file agent có tồn tại; cần xác nhận đúng file được JVM nạp.

### 17.2. Đọc startup log của agent

Startup log giúp xác nhận agent đã khởi tạo, exporter đã được cấu hình và instrumentation nào được bật hoặc tắt. Bật debug theo cấu hình được phiên bản agent hỗ trợ để lấy thông tin chi tiết.

Nếu agent không xuất hiện trong log, kiểm tra command line, quyền đọc file JAR, khả năng tương thích JDK và lỗi premain.

### 17.3. Kiểm tra class loading

Trên các JDK hiện đại, có thể bật log class loading để biết class được nạp từ đâu và bởi classloader nào:

~~~bash
java -Xlog:class+load=info \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -jar application.jar
~~~

Log này có thể rất lớn. Dùng nó trong môi trường thử nghiệm hoặc lọc theo package/class cần điều tra. Với JDK cũ, tùy chọn verbose class có thể cung cấp thông tin tương tự.

### 17.4. Cô lập agent để tìm tương tác

Thử lần lượt:

1. Chạy ứng dụng không có agent để xác nhận baseline.
2. Chỉ bật OpenTelemetry Java Agent.
3. Chỉ bật agent còn lại.
4. Bật cả hai với thứ tự thứ nhất.
5. Đổi thứ tự agent trong môi trường thử nghiệm.
6. Tắt instrumentation cụ thể nếu đã xác định được điểm trùng.
7. So sánh lỗi khởi động, class loading, span count và exporter traffic.

Thay đổi một yếu tố mỗi lần giúp xác định tương tác gây lỗi. Không xóa toàn bộ agent hoặc dependency trước khi biết thành phần nào gây ra vấn đề.

## 18. Kiểm thử tương thích trước production

Một bài kiểm thử tương thích cần bao phủ cả JVM và dữ liệu telemetry.

- Khởi động ứng dụng bằng đúng JDK, agent và command line production.
- Kiểm tra Spring context khởi tạo và endpoint chính hoạt động.
- Gọi một request xuyên nhiều service và xác minh trace context.
- Kiểm tra không có SERVER/CLIENT span trùng ngoài thiết kế.
- Kiểm tra Resource và service.name.
- Xác nhận log có trace ID/span ID khi nằm trong span scope.
- Kiểm tra metrics không bị export từ nhiều provider ngoài chủ đích.
- Thử các classloader/plugin/deployment nếu runtime sử dụng chúng.
- Thực hiện redeploy nếu chạy trên application server và kiểm tra classloader cũ được giải phóng.
- Theo dõi startup time, CPU, memory và latency khi bật từng agent.

Nên chạy smoke test sau mỗi lần nâng cấp JDK, OpenTelemetry Agent, Spring Boot, framework hoặc agent khác. Các thay đổi bytecode và classloader thường chỉ lộ ra ở một tổ hợp phiên bản cụ thể.

## 19. Checklist vận hành nhiều agent

- [ ] Đã xác định đầy đủ các Java Agent được nạp trong JVM.
- [ ] Thứ tự -javaagent đã được thử nghiệm với đúng phiên bản production.
- [ ] OpenTelemetry Agent tương thích với JDK và framework.
- [ ] Đã hiểu classloader của application, plugin và application server.
- [ ] Không đóng gói trùng API/SDK/instrumentation ngoài chủ đích.
- [ ] Chỉ có một cơ chế auto instrumentation cho mỗi thư viện/framework.
- [ ] Custom instrumentation dùng API tương thích và không tạo SDK/exporter thứ hai ngoài thiết kế.
- [ ] Extension được build theo phiên bản agent tương ứng.
- [ ] Helper class có thể được nhìn thấy từ classloader của class mục tiêu.
- [ ] Module access chỉ được mở khi có yêu cầu cụ thể.
- [ ] Đã kiểm tra duplicate spans, metrics và logs.
- [ ] Thread, listener, appender và cache được cleanup khi undeploy.
- [ ] Startup log và class loading log có thể dùng để chẩn đoán.
- [ ] Smoke test chạy với tổ hợp agent và JDK thực tế.

## 20. Kết luận

OpenTelemetry Java Agent dùng Java Instrumentation API và classloader để tự động bổ sung telemetry vào ứng dụng. Trong JVM có nhiều classloader, plugin hoặc application server, class identity, helper visibility và module access ảnh hưởng trực tiếp đến khả năng liên kết bytecode đã biến đổi.

Khi nhiều Java Agent cùng hoạt động, transformer có thể cùng thay đổi một class hoặc method; thứ tự khởi chạy và các giả định của từng agent có thể tạo ra lỗi liên kết hoặc telemetry trùng. Hãy xác định rõ agent nào sở hữu auto instrumentation, dùng một pipeline SDK/exporter nhất quán, kiểm tra extension theo phiên bản agent và thử nghiệm tổ hợp JDK/framework/agent trước production. Với cách quản lý classloader và instrumentation có chủ đích, Java Agent có thể bổ sung observability mà vẫn giữ ứng dụng Spring Boot ổn định.
