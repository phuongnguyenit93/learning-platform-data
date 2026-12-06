# Phạm vi thư viện và phiên bản được hỗ trợ

Một ứng dụng Java/Spring Boot thường kết hợp nhiều lớp thư viện: framework web, HTTP client, cơ sở dữ liệu, message broker, logging và các thư viện chạy nền. OpenTelemetry có thể tự động instrument nhiều thành phần trong số đó, nhưng mức hỗ trợ phụ thuộc vào phiên bản Java, phiên bản thư viện, phiên bản OpenTelemetry Java Agent hoặc instrumentation library và cách ứng dụng được đóng gói.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, việc chọn cách tích hợp cần bắt đầu từ hệ sinh thái thực tế của ứng dụng. Một agent có thể hỗ trợ một framework ở phiên bản này nhưng chưa hỗ trợ đầy đủ phiên bản khác; một instrumentation library có thể yêu cầu API hoặc runtime cụ thể; một ứng dụng Spring Boot dùng Jakarta APIs có thể khác ứng dụng cũ dùng Java EE `javax.*`. Vì vậy, không có một con số phiên bản OpenTelemetry duy nhất bảo đảm tương thích với mọi ứng dụng.

## 1. Hiểu đúng các lớp tương thích

Khi đánh giá một cấu hình OpenTelemetry, cần tách ít nhất bốn câu hỏi:

1. **Java runtime có được hỗ trợ không?** Phiên bản JDK, vendor, loại JVM và cách khởi chạy phải phù hợp với yêu cầu của Java Agent hoặc SDK đang dùng.
2. **Framework và thư viện có được instrument không?** Cần kiểm tra đúng phiên bản Spring, servlet container, HTTP client, driver cơ sở dữ liệu hoặc messaging client.
3. **Cách tích hợp có tương thích không?** Java Agent, SDK thủ công, Spring Boot integration và Micrometer bridge có vòng đời và yêu cầu phụ thuộc khác nhau.
4. **Tín hiệu có hoạt động đúng trong runtime thực tế không?** Trace context phải được truyền đúng, span phải phản ánh đúng thao tác, metric và log phải có resource identity phù hợp.

Một thư viện có thể chạy bình thường với ứng dụng nhưng chưa có auto-instrumentation. Ngược lại, instrumentation có thể tạo span nhưng thiếu ngữ nghĩa cần thiết hoặc không truyền context qua một ranh giới bất đồng bộ. Vì vậy, “ứng dụng khởi động thành công” chỉ là một phần của kiểm tra tương thích.

### Các lớp cần đối chiếu

| Lớp | Phiên bản cần biết | Điều cần xác nhận |
|---|---|---|
| JVM | Java runtime và vendor | Java Agent/SDK có hỗ trợ runtime đó; có giới hạn với module system, classloader hoặc native image không |
| OpenTelemetry Java Agent | Phiên bản file agent | Yêu cầu JDK, instrumentation có trong bản phát hành và dải phiên bản thư viện được hỗ trợ |
| OpenTelemetry API/SDK | Phiên bản các artifact | API, SDK, exporter và extension có cùng dòng phiên bản tương thích |
| Spring Boot | Phiên bản Boot và Spring Framework | Namespace `javax`/`jakarta`, servlet/reactive stack và cách cấu hình bean |
| Thư viện ứng dụng | Phiên bản thực tế khi chạy | Có instrumentation tương ứng và có nằm trong dải được kiểm thử không |
| Collector và backend | Phiên bản, giao thức, cấu hình | OTLP endpoint, tín hiệu, xác thực, semantic conventions và khả năng nhận dữ liệu |

Đừng suy ra phiên bản thư viện đang chạy chỉ từ phiên bản khai báo trực tiếp trong file build. Dependency management, starter, BOM và dependency bắc cầu có thể thay đổi phiên bản cuối cùng trên classpath. Hãy kiểm tra cây dependency đã được resolve và runtime thực tế.

## 2. Ba cách tích hợp chính trong Java

### Java Agent: tự động instrument thư viện

OpenTelemetry Java Agent được nạp vào JVM bằng tùy chọn `-javaagent`. Agent dùng cơ chế instrumentation ở runtime để bổ sung khả năng quan sát cho các thư viện được hỗ trợ, thường không cần sửa mã nguồn của ứng dụng. Nó có thể tạo span cho server request, lời gọi HTTP, truy vấn JDBC, message producer/consumer và một số framework khác tùy phiên bản agent.

Ví dụ cách khởi chạy:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -jar application.jar
```

Có thể cấu hình bằng system properties hoặc biến môi trường. Khi dùng biến môi trường, các thuộc tính thường có tiền tố `OTEL_`; cần tham khảo danh sách cấu hình của đúng phiên bản agent. Agent có thể được bật trong container bằng cách đưa JAR vào image và thêm tham số JVM vào lệnh khởi chạy.

Ưu điểm của agent là triển khai nhanh, bao phủ nhiều thư viện phổ biến và có thể bổ sung instrumentation mà không sửa mã nguồn. Giới hạn là phạm vi tự động phụ thuộc vào danh sách instrumentation của từng bản agent. Agent cũng có thể ảnh hưởng tới thời gian khởi động, bộ nhớ, class loading và hành vi ứng dụng; cần thử trên đúng runtime và tải đại diện.

### SDK: instrument thủ công trong mã ứng dụng

OpenTelemetry API/SDK phù hợp khi cần mô tả ngữ nghĩa nghiệp vụ mà agent không thể tự suy ra, chẳng hạn `order.validate`, `payment.authorize` hoặc một bước xử lý nội bộ. SDK cũng là lựa chọn khi muốn kiểm soát rõ quá trình khởi tạo, cấu hình exporter và vòng đời telemetry.

Ví dụ một span thủ công:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Scope;

public class PaymentService {
    private final Tracer tracer;
    private final PaymentGateway gateway;

    public PaymentService(Tracer tracer, PaymentGateway gateway) {
        this.tracer = tracer;
        this.gateway = gateway;
    }

    public PaymentResult authorize(PaymentCommand command) {
        Span span = tracer.spanBuilder("payment.authorize")
                .setSpanKind(SpanKind.INTERNAL)
                .startSpan();

        try (Scope scope = span.makeCurrent()) {
            span.setAttribute("app.payment.method", command.method());
            return gateway.authorize(command);
        } catch (RuntimeException exception) {
            span.recordException(exception);
            span.setStatus(StatusCode.ERROR);
            throw exception;
        } finally {
            span.end();
        }
    }
}
```

Ví dụ giả định ứng dụng đã cung cấp `Tracer` được cấu hình đúng và có các lớp nghiệp vụ tương ứng. Trong ứng dụng thực tế, không đưa số thẻ, token, dữ liệu cá nhân hoặc nội dung thanh toán vào span attributes. Dùng `Scope` để đặt span hiện tại trong lúc thực thi và luôn kết thúc span, kể cả khi có exception.

SDK cho phép instrument chính xác ranh giới nghiệp vụ, nhưng nhóm phát triển phải chịu trách nhiệm khởi tạo SDK, resource, exporter, context propagation và shutdown đúng cách. Nếu đã dùng agent, vẫn có thể tạo span thủ công bằng API; cần tránh instrument thủ công trùng với span mà agent đã tạo cho cùng một thao tác thư viện.

### Spring Boot integration và Micrometer

Ứng dụng Spring Boot có thể nhận OpenTelemetry thông qua Java Agent, SDK được cấu hình trong ứng dụng hoặc một integration dành cho Spring Boot. Một số hệ thống dùng Spring Boot Actuator và Micrometer Observation/Tracing; bridge tương ứng có thể chuyển dữ liệu tracing từ Micrometer sang OpenTelemetry.

Các lựa chọn này có thể phối hợp, nhưng phải xác định rõ ai sở hữu việc tạo span, quản lý context và xuất dữ liệu. Ví dụ, nếu agent đã tạo server span cho Spring MVC và Micrometer bridge cũng tạo span cho cùng request, trace có thể có các span trùng hoặc lồng nhau không cần thiết. Hãy kiểm tra cấu hình auto-configuration, bridge và instrumentation của agent trước khi bật đồng thời.

Không nên mặc định một starter hoặc bridge tương thích với mọi dòng Spring Boot. Hãy đối chiếu phiên bản Spring Boot, Spring Framework, Micrometer, OpenTelemetry API/SDK và integration artifact theo tài liệu phát hành tương ứng. Với ứng dụng dùng WebFlux, cần xác minh context propagation trong reactive chain; cơ chế ThreadLocal truyền thống không tự động bảo đảm context đi qua mọi operator hoặc scheduler.

## 3. Phạm vi thư viện thường gặp

OpenTelemetry Java Agent có danh sách instrumentation theo thư viện và phiên bản. Bảng sau là bản đồ những nhóm thường cần kiểm tra trong một ứng dụng Spring Boot; nó không khẳng định mọi phiên bản của các thư viện đều được hỗ trợ.

| Nhóm | Thư viện/công nghệ thường gặp | Điều cần kiểm tra |
|---|---|---|
| Spring và web | Spring MVC, Spring WebFlux, Servlet API, Tomcat, Jetty, Undertow, Netty | Phiên bản Spring/Servlet, `javax` hay `jakarta`, server span và propagation ở reactive flow |
| HTTP client | RestTemplate, WebClient, Apache HttpClient, OkHttp, JDK HttpClient | Phiên bản client, client span, header injection và timeout/error attributes |
| Cơ sở dữ liệu | JDBC, một số driver PostgreSQL/MySQL và connection pool | JDBC driver, câu lệnh SQL được capture đến mức nào, query sanitization và pool instrumentation |
| Messaging | Kafka clients, JMS, RabbitMQ hoặc thư viện messaging được hỗ trợ | Producer/consumer span, message headers, async processing và quan hệ parent/link |
| RPC | gRPC và các thư viện RPC có instrumentation | Phiên bản runtime, metadata propagation và trạng thái lỗi |
| Logging | SLF4J, Logback, Log4j 2 và logging appender/bridge | Tự động thêm trace context vào MDC hay log record, cách xuất logs và nguy cơ ghi trùng |
| Runtime và nền tảng | Executor, scheduled task, servlet container, application server | Context propagation qua thread pool, scheduler, classloader và cách triển khai agent |

Tên thư viện trong bảng là ví dụ để xác định phạm vi kiểm tra. Có thể có instrumentation riêng cho một thư viện, instrumentation chung qua API nền tảng hoặc không có auto-instrumentation. Một HTTP client không nằm trong danh sách agent vẫn có thể được instrument thủ công bằng API hoặc bằng một instrumentation library phù hợp.

### Spring MVC và Spring WebFlux

Spring MVC thường xử lý request theo mô hình servlet và thread gắn với request. Spring WebFlux có thể chạy theo mô hình reactive, trong đó một request đi qua nhiều operator và scheduler. Cần kiểm tra agent version có instrumentation cho đúng stack và phiên bản framework hay không. Với WebFlux, xác nhận trace context được giữ khi chuyển scheduler, thực hiện callback hoặc gọi service bất đồng bộ.

Nếu dùng cả Spring MVC lẫn WebFlux trong cùng ứng dụng, không suy ra rằng hỗ trợ cho một stack đồng nghĩa hỗ trợ đầy đủ cho stack còn lại. Hãy tạo smoke test cho từng endpoint và xác nhận span cha-con trong trace.

### HTTP client và server

Server instrumentation tạo span ở biên nhận request; client instrumentation tạo span cho lời gọi đi. Khi cả hai phía hỗ trợ W3C Trace Context hoặc propagator đã cấu hình, trace có thể đi qua nhiều dịch vụ. Nếu chỉ có server span, ta thấy thời gian xử lý tổng thể nhưng khó phân biệt thời gian chờ ở downstream. Nếu chỉ có client span, thiếu ngữ cảnh của request đầu vào.

Khi một ứng dụng dùng nhiều HTTP client, kiểm tra từng client implementation và phiên bản được resolve. Việc đổi từ RestTemplate sang WebClient hoặc từ Apache HttpClient sang JDK HttpClient có thể làm thay đổi instrumentation được kích hoạt.

### JDBC, messaging và xử lý nền

Instrumentation JDBC thường tạo span cho thao tác cơ sở dữ liệu, nhưng mức chi tiết SQL phụ thuộc cấu hình và chính sách bảo vệ dữ liệu. Không nên mặc định câu lệnh đầy đủ hoặc tham số bind sẽ được thu thập an toàn. Với messaging, producer và consumer cần truyền context qua message headers. Với scheduled job hoặc executor, cần kiểm tra cách context được capture và restore khi công việc chuyển sang thread khác.

## 4. Phân biệt supported, tested và hoạt động tình cờ

Khi đọc danh sách instrumentation, cần phân biệt các mức độ:

- **Supported:** dự án instrumentation công bố hỗ trợ một thư viện hoặc dải phiên bản cụ thể trong bản phát hành đó.
- **Tested:** có kiểm thử tự động hoặc kiểm thử tương thích cho tổ hợp phiên bản. Đây là bằng chứng tốt hơn việc chỉ thấy mã instrumentation tồn tại.
- **Works in current environment:** ứng dụng đã chạy được trong một thử nghiệm cục bộ, nhưng chưa chắc nằm trong dải hỗ trợ chính thức hoặc được kiểm thử.
- **Not instrumented:** thư viện không được tự động instrument trong cấu hình hiện tại. Điều này không đồng nghĩa ứng dụng không tương thích với OpenTelemetry; có thể cần instrumentation thủ công.

Một danh sách hỗ trợ thường gắn với phiên bản agent hoặc instrumentation library. Khi nâng agent, phạm vi thư viện có thể thay đổi; khi nâng framework, instrumentation có thể bắt đầu hỗ trợ, thay đổi cách tạo span hoặc cần điều chỉnh cấu hình. Hãy lưu lại phiên bản agent, SDK, Spring Boot và các thư viện quan trọng trong hồ sơ phát hành để có thể tái hiện kết quả.

Không nên dùng một danh sách tương thích được chụp ở thời điểm cũ để kết luận cho bản phát hành mới. Hãy mở danh sách instrumentation, release notes và yêu cầu runtime của đúng phiên bản đang cân nhắc. Nếu thư viện nằm ngoài dải hỗ trợ, cần ghi nhận rõ mức rủi ro và kiểm thử thực tế trước khi đưa vào sản xuất.

## 5. Quản lý phiên bản OpenTelemetry trong build

Các artifact của OpenTelemetry API, SDK và exporter thường được phát hành theo phiên bản. Dùng BOM giúp căn chỉnh những dependency thuộc cùng bộ phát hành, giảm nguy cơ ghép các module không tương thích.

Ví dụ Maven minh họa cách import BOM; giá trị `${otel.version}` là phiên bản tổ chức chọn sau khi kiểm tra yêu cầu của Java runtime và các integration đang dùng:

```xml
<dependencyManagement>
  <dependencies>
    <dependency>
      <groupId>io.opentelemetry</groupId>
      <artifactId>opentelemetry-bom</artifactId>
      <version>${otel.version}</version>
      <type>pom</type>
      <scope>import</scope>
    </dependency>
  </dependencies>
</dependencyManagement>

<dependencies>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-api</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-sdk</artifactId>
  </dependency>
</dependencies>
```

Exporter OTLP, SDK autoconfigure và instrumentation library có thể cần được khai báo riêng theo mô hình tích hợp. Java Agent là một JAR chạy ở cấp JVM và có vòng phát hành riêng; không quản lý agent bằng cách giả định nó tự động theo BOM của các dependency trong ứng dụng.

Với Gradle, dùng dependency platform/BOM phù hợp để căn chỉnh API và SDK. Sau khi thay đổi, kiểm tra dependency resolution để phát hiện phiên bản bị kéo lệch bởi starter hoặc thư viện bắc cầu. Tránh ép một phiên bản chỉ để làm build thành công nếu chưa kiểm tra API binary compatibility và yêu cầu của instrumentation.

### Chú ý về Java và Spring Boot

Phiên bản Java tối thiểu của ứng dụng có thể khác phiên bản Java tối thiểu mà một bản OpenTelemetry Agent yêu cầu. Nếu ứng dụng chạy trên JDK cũ, một agent mới có thể không còn phù hợp; nếu ứng dụng nâng JDK, các thư viện nền tảng khác cũng cần tương thích. Kiểm tra riêng:

- JDK được dùng khi build và JRE/JVM thực tế khi chạy.
- Phiên bản Java tối thiểu của agent và SDK/instrumentation library.
- Phiên bản Spring Boot, Spring Framework và namespace Servlet/Jakarta.
- Phiên bản của HTTP client, database driver, messaging client và logging backend.
- Cấu hình classloader của application server, container và cách agent được nạp.

Không giả định Spring Boot quản lý mọi dependency OpenTelemetry chỉ vì ứng dụng dùng Spring Boot dependency management. Hãy kiểm tra dependency tree sau khi resolve.

## 6. Các tình huống triển khai đặc biệt

### Ứng dụng đóng gói trong container

Java Agent phải có mặt trong image hoặc được mount từ một vị trí được kiểm soát, và lệnh khởi chạy JVM phải nạp agent trước khi ứng dụng bắt đầu. Nên pin phiên bản agent và kiểm tra checksum hoặc nguồn phát hành theo quy trình supply chain của tổ chức. Khi cập nhật agent, kiểm thử image mới cùng ứng dụng và runtime thực tế.

### Application server và classloader

Ứng dụng chạy trên application server có thể dùng classloader riêng hoặc chia sẻ thư viện giữa nhiều ứng dụng. Agent cần được nạp ở đúng JVM process; instrumentation có thể ảnh hưởng đến nhiều ứng dụng cùng server. Kiểm tra hướng dẫn tương thích của server, cách nạp agent và nguy cơ một thư viện dùng chung bị instrument nhiều lần.

### GraalVM Native Image

Java Agent dựa trên instrumentation ở runtime và thường không thể áp dụng theo cách thông thường cho executable đã biên dịch thành native image. Ứng dụng native image cần kiểm tra hỗ trợ OpenTelemetry của runtime, extension và native-image metadata; có thể phải dùng SDK hoặc integration được thiết kế cho native image. Không suy luận rằng một instrumentation chạy tốt trên JVM cũng chạy được trên native image.

### Ứng dụng phản ứng và tác vụ bất đồng bộ

ThreadLocal context thuận tiện trong luồng đồng bộ nhưng không tự bảo đảm context được truyền qua mọi scheduler, callback hoặc message consumer. Dùng instrumentation phù hợp với reactive framework hoặc capture/restore context theo API được hỗ trợ. Kiểm tra bằng trace thực tế có ít nhất một lần chuyển scheduler hoặc một message được xử lý bất đồng bộ.

## 7. Tránh instrumentation trùng lặp

Có thể kết hợp auto-instrumentation và span thủ công, nhưng cần xác định ranh giới rõ ràng. Ví dụ, agent tạo server span cho `POST /orders`; mã nghiệp vụ tạo thêm span `order.create`; agent tạo client span cho lời gọi inventory. Đây là cách phối hợp hữu ích vì mỗi lớp mô tả một cấp độ khác nhau.

Vấn đề xuất hiện khi nhiều cơ chế cùng tạo span cho cùng một ranh giới. Ví dụ, agent instrument Spring MVC trong khi một starter hoặc bridge khác cũng tạo server span cho cùng request. Hệ quả có thể là span trùng, trace tree khó đọc, metric request bị đếm hai lần hoặc context bị tạo lại.

Để kiểm soát:

1. Liệt kê tất cả cơ chế instrumentation được bật: Java Agent, SDK, Spring Boot integration, Micrometer bridge và thư viện instrumentation riêng.
2. Xác định thành phần nào tạo server span, client span, database span và messaging span.
3. Tắt instrumentation dư thừa theo cấu hình của đúng phiên bản agent hoặc integration.
4. Giữ span thủ công cho ranh giới nghiệp vụ mà instrumentation tự động không mô tả.
5. Kiểm tra một request mẫu để xác nhận số span, tên span, quan hệ cha-con và số liệu metric hợp lý.

Không tắt toàn bộ agent chỉ vì một span trùng. Trước hết xác định integration nào tạo span và phạm vi cấu hình cần điều chỉnh.

## 8. Quy trình xác minh phiên bản được hỗ trợ

Một quy trình kiểm tra có thể lặp lại giúp tránh chọn phiên bản theo cảm tính:

1. **Ghi nhận runtime.** Thu thập JDK/JRE thực tế, vendor, phiên bản Spring Boot và cách đóng gói ứng dụng.
2. **Lập danh sách thư viện quan trọng.** Ghi phiên bản đã resolve của web framework, servlet container, HTTP client, JDBC driver, messaging client và logging backend.
3. **Chọn mô hình instrumentation.** Quyết định dùng Java Agent, SDK thủ công, Spring Boot integration hoặc phối hợp có kiểm soát.
4. **Kiểm tra yêu cầu agent/SDK.** Đối chiếu Java runtime, phiên bản artifact và release notes của đúng bản phát hành.
5. **Kiểm tra danh sách instrumentation.** Với từng thư viện, xác nhận tên module, dải phiên bản hỗ trợ, tín hiệu được tạo và giới hạn đã biết.
6. **Kiểm tra dependency resolution.** Xác nhận API, SDK, exporter, bridge và starter không bị kéo về các phiên bản lệch nhau.
7. **Chạy smoke test.** Gửi một request qua web layer, HTTP client, database và messaging nếu ứng dụng có dùng; xác nhận trace context đi qua các thành phần.
8. **Kiểm tra tải và lỗi.** Đo overhead, kiểm tra exception, timeout, async propagation, log correlation và metric cardinality.
9. **Ghi nhận kết quả.** Lưu ma trận phiên bản đã kiểm chứng cùng phiên bản agent/SDK và cấu hình để lần nâng cấp sau có thể so sánh.

Các lệnh sau giúp xem phiên bản runtime và dependency đã resolve. Chạy chúng trong repository ứng dụng tương ứng:

```bash
java -version

# Maven: xem dependency tree đã resolve
mvn dependency:tree

# Gradle: xem runtime classpath đã resolve
./gradlew dependencies --configuration runtimeClasspath
```

Các lệnh này chỉ cung cấp bằng chứng về runtime và dependency. Chúng không tự xác nhận OpenTelemetry instrumentation có hoạt động. Cần đối chiếu kết quả với danh sách hỗ trợ của đúng agent/library version và chạy smoke test đầu-cuối.

### Mẫu ma trận tương thích cho một dịch vụ

| Hạng mục | Phiên bản đang dùng | Phiên bản OpenTelemetry đã kiểm chứng | Kết quả |
|---|---|---|---|
| JDK/JVM | Ghi từ môi trường chạy | Ghi phiên bản agent/SDK đã thử | Supported / Needs test / Unsupported |
| Spring Boot / Spring Framework | Ghi từ dependency resolution | Ghi agent/integration version | Supported / Needs test / Unsupported |
| Servlet container hoặc WebFlux runtime | Ghi từ runtime classpath | Ghi instrumentation version | Supported / Needs test / Unsupported |
| HTTP client | Ghi implementation và version | Ghi agent instrumentation version | Supported / Needs test / Unsupported |
| JDBC driver / connection pool | Ghi driver và pool version | Ghi instrumentation version | Supported / Needs test / Unsupported |
| Messaging client | Ghi Kafka/JMS/RabbitMQ client version nếu có | Ghi instrumentation version | Supported / Needs test / Unsupported |
| Logging backend | Ghi SLF4J binding/backend version | Ghi logging integration version | Supported / Needs test / Unsupported |
| Collector và OTLP | Ghi endpoint, protocol và Collector version | Ghi exporter/SDK version | End-to-end pass / Needs test |

Không điền `Supported` chỉ vì ứng dụng khởi động thành công. Chỉ ghi trạng thái đó khi có bằng chứng từ danh sách hỗ trợ hoặc kiểm thử tương thích đủ rõ. Nếu chưa có bằng chứng, ghi `Needs test` và mô tả phạm vi cần kiểm tra.

## 9. Ví dụ đánh giá một thay đổi framework

Giả sử nhóm phát triển nâng một dịch vụ từ một dòng Spring Boot cũ lên dòng mới. Thay đổi này có thể đồng thời nâng Spring Framework, chuyển namespace từ `javax.*` sang `jakarta.*`, cập nhật servlet container và thay đổi phiên bản HTTP client bắc cầu.

Không nên chỉ kiểm tra ứng dụng có khởi động hay không. Hãy so sánh dependency tree trước và sau nâng cấp, kiểm tra agent có instrumentation cho các phiên bản mới, rồi gửi một request mẫu qua các thành phần chính. Trong trace, xác nhận server span xuất hiện đúng một lần, client span được tạo khi gọi dịch vụ phụ thuộc và database span có quan hệ cha-con đúng. Với WebFlux, thử một luồng reactive có chuyển scheduler. Với logs, xác nhận trace ID và span ID được ghi đúng; với metrics, kiểm tra request count và duration không bị nhân đôi.

Nếu một thư viện mới chưa nằm trong dải instrumentation được hỗ trợ, có thể giữ phần auto-instrumentation cho các thành phần còn lại và bổ sung span thủ công cho ranh giới cần thiết. Ghi lại giới hạn đó trong ma trận tương thích để lần nâng cấp agent tiếp theo có thể đánh giá lại.

## 10. Checklist trước khi phát hành

- Phiên bản JDK/JVM ở môi trường build và runtime đã được ghi nhận.
- Phiên bản Java Agent hoặc API/SDK/exporter đã được pin và kiểm tra yêu cầu tương thích.
- Phiên bản Spring Boot, Spring Framework và namespace Servlet/Jakarta đã được đối chiếu.
- Các thư viện HTTP, JDBC, messaging và logging quan trọng nằm trong phạm vi đã hỗ trợ hoặc đã kiểm thử.
- Không có nhiều integration cùng instrument một ranh giới theo cách tạo span hoặc metric trùng lặp.
- Context propagation hoạt động qua request đồng bộ, reactive flow và tác vụ bất đồng bộ có liên quan.
- Resource attributes và semantic conventions nhất quán giữa các dịch vụ.
- Logs có trace context khi đã bật integration; dữ liệu nhạy cảm không bị xuất.
- Collector nhận được tín hiệu qua OTLP và backend hiển thị dữ liệu như mong đợi.
- Ma trận tương thích lưu phiên bản, kết quả kiểm thử và giới hạn đã biết.

Phạm vi thư viện được hỗ trợ luôn gắn với một tổ hợp phiên bản cụ thể. Khi nâng Java, Spring Boot, driver hoặc agent, hãy lặp lại quy trình đối chiếu và smoke test trên đúng runtime triển khai. Cách làm đó giúp ứng dụng Java/Spring Boot giữ được traces, metrics và logs nhất quán khi hệ sinh thái thư viện thay đổi.
