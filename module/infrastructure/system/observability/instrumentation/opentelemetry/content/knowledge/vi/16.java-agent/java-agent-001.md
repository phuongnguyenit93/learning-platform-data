# Nguyên lý gắn đo lường bằng biến đổi bytecode

OpenTelemetry Java Agent tự động gắn instrumentation vào ứng dụng Java bằng cách biến đổi bytecode khi JVM nạp lớp. Agent chèn các lời gọi đo lường vào những thư viện và framework được hỗ trợ, nhờ đó có thể tạo span, ghi nhận thuộc tính và truyền trace context mà không cần sửa mã nguồn của các thư viện đó.

Cơ chế này hoạt động ở thời điểm chạy. JVM nạp agent trước khi gọi hàm `main`, agent đăng ký các bộ biến đổi lớp, rồi theo dõi quá trình nạp class. Khi class hoặc method phù hợp được phát hiện, instrumentation biến đổi bytecode để thêm logic quan sát. JVM xác minh và định nghĩa class đã biến đổi; các hook được thực thi khi ứng dụng gọi method tương ứng.

## 1. Bytecode và instrumentation ở thời điểm chạy

Mã Java thường được biên dịch thành bytecode trong file `.class`. JVM thực thi bytecode thay vì trực tiếp chạy mã nguồn Java.

Bytecode chứa các chỉ dẫn cho thao tác như:

- Gọi method và truy cập field.
- Tạo đối tượng và quản lý stack.
- Rẽ nhánh, lặp và xử lý exception.
- Gọi thư viện hoặc framework.
- Trả kết quả từ method.

Instrumentation có thể bổ sung các chỉ dẫn vào bytecode trước khi JVM định nghĩa class. Ví dụ, trước khi một HTTP server method chạy, agent có thể tạo span và thiết lập Context; khi method kết thúc, agent có thể ghi status, đóng Scope và kết thúc span.

```mermaid
flowchart LR
    A[Java source] --> B[Compiler]
    B --> C[.class bytecode]
    C --> D[JVM class loading]
    D --> E[Agent transformer]
    E --> F[Transformed bytecode]
    F --> G[JVM verification and definition]
    G --> H[Application execution with instrumentation]
```

Agent không cần sửa file source hoặc biên dịch lại thư viện. Thay đổi diễn ra trong luồng nạp class của JVM và thường chỉ tồn tại trong tiến trình đang chạy.

## 2. Java Agent được JVM nạp như thế nào?

Java Instrumentation API định nghĩa cơ chế nạp agent. Một agent được khởi chạy cùng ứng dụng thường khai báo entry point `premain` trong manifest của JAR.

Lệnh chạy:

```bash
java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar application.jar
```

JVM đọc tùy chọn `-javaagent`, nạp JAR agent và gọi phương thức `premain` trước khi gọi `main` của ứng dụng.

Chữ ký entry point điển hình:

```java
public static void premain(
        String agentArgs,
        Instrumentation instrumentation) {
    // Khởi tạo agent và đăng ký transformer.
}
```

Tham số `Instrumentation` là đối tượng JVM cung cấp để agent đăng ký transformer, kiểm tra khả năng retransformation và thực hiện một số thao tác instrumentation được JVM cho phép.

Agent có thể nhận cấu hình qua argument của `-javaagent`, system properties hoặc environment variables. OpenTelemetry Java Agent chủ yếu sử dụng cấu hình theo quy ước OpenTelemetry như `otel.service.name`, `otel.exporter.otlp.endpoint` và `otel.traces.sampler`.

## 3. Instrumentation API và ClassFileTransformer

Java Instrumentation API cung cấp cơ chế để agent đăng ký `ClassFileTransformer`. Transformer nhận bytecode của class và có thể trả về bytecode đã biến đổi.

Ví dụ khái niệm:

```java
public final class ExampleTransformer
        implements ClassFileTransformer {

    @Override
    public byte[] transform(
            ClassLoader loader,
            String className,
            Class<?> classBeingRedefined,
            ProtectionDomain protectionDomain,
            byte[] classfileBuffer) {

        if (className == null ||
                !className.startsWith("com/example/")) {
            return null;
        }

        // Phân tích và biến đổi classfileBuffer bằng thư viện bytecode.
        // Trả về bytecode mới nếu có thay đổi.
        return null;
    }
}
```

Đây là ví dụ minh họa giao diện transformer; nó chưa thực hiện phép biến đổi bytecode. Trong ứng dụng thật, agent dùng thư viện bytecode để đọc cấu trúc class, chọn method và tạo bytecode hợp lệ.

Các điểm quan trọng:

- JVM gọi transformer khi class được định nghĩa hoặc khi class được retransformation/redefinition theo khả năng đã đăng ký.
- Transformer có thể trả về bytecode mới hoặc không thay đổi class.
- Class được biến đổi vẫn phải vượt qua bước verification của JVM.
- Một lỗi biến đổi có thể gây lỗi nạp class hoặc lỗi liên kết trong ứng dụng.
- Thứ tự và tương tác giữa nhiều agent/transformer có thể ảnh hưởng kết quả cuối cùng.

## 4. Byte Buddy và Advice

OpenTelemetry Java Agent sử dụng Byte Buddy để hỗ trợ xây dựng instrumentation ở mức bytecode. Byte Buddy cung cấp API để chọn class, chọn method và áp dụng logic bổ sung; quá trình xử lý bytecode bên dưới dựa trên các công cụ như ASM.

Một instrumentation module có thể:

1. Xác định thư viện hoặc framework cần hỗ trợ.
2. Match class theo tên, hierarchy, annotation hoặc điều kiện khác.
3. Match method cần quan sát.
4. Áp dụng Advice hoặc interceptor để thêm logic trước/sau method.
5. Khai báo helper và dependency cần thiết.
6. Bảo đảm bytecode biến đổi tương thích với classloader và phiên bản thư viện.

Advice thường có hai vùng logic:

- **On method enter:** chạy trước thân method, ví dụ bắt đầu span, đọc tham số và thiết lập Context.
- **On method exit:** chạy khi method kết thúc, có thể nhận kết quả hoặc exception để ghi nhận status và đóng span.

Minh họa ý tưởng:

```java
// Pseudocode minh họa, không phải mã Advice hoàn chỉnh.
onEnter(methodArguments) {
    Span span = tracer.startSpan("http.server.request");
    Scope scope = span.makeCurrent();
}

onExit(returnValue, thrownException) {
    if (thrownException != null) {
        span.recordException(thrownException);
        span.setStatus(StatusCode.ERROR);
    }
    scope.close();
    span.end();
}
```

Instrumentation thực tế cần lưu state giữa entry và exit, xử lý return sớm, exception, nested call và các trường hợp method bất đồng bộ. Pseudocode trên chỉ diễn tả ý tưởng lifecycle.

## 5. Một method được instrument ra sao?

Giả sử framework có method xử lý request. Agent có thể thêm logic quan sát xung quanh method mà không sửa class nguồn.

Trước khi instrument, luồng logic đơn giản:

```java
public Response handle(Request request) {
    return controller.process(request);
}
```

Sau khi instrument, luồng thực thi có thể tương đương về mặt khái niệm:

```java
public Response handle(Request request) {
    Span span = startServerSpan(request);
    try (Scope scope = span.makeCurrent()) {
        Response response = controller.process(request);
        recordResponse(span, response);
        return response;
    } catch (Throwable error) {
        recordError(span, error);
        throw error;
    } finally {
        span.end();
    }
}
```

Đây là mô hình minh họa, không phải mã bytecode chính xác mà agent tạo ra. Instrumentation thực tế phải bảo toàn hành vi gốc, chữ ký method, exception semantics và quy tắc đóng tài nguyên.

Một method có thể được instrument ở nhiều điểm nếu nhiều module cùng quan sát nó. Vì vậy, agent cần điều kiện match và cơ chế phối hợp để tránh tạo span trùng hoặc đo lường cùng thao tác nhiều lần.

## 6. Luồng hoạt động của OpenTelemetry Java Agent

Luồng tổng quát:

```mermaid
sequenceDiagram
    participant JVM
    participant Agent
    participant Transformer
    participant App as Application class
    participant SDK as OpenTelemetry SDK
    participant Collector

    JVM->>Agent: Load -javaagent
    JVM->>Agent: Call premain(Instrumentation)
    Agent->>Transformer: Register instrumentation modules
    JVM->>Transformer: Class load event
    Transformer->>Transformer: Match class and methods
    Transformer-->>JVM: Return transformed bytecode
    JVM->>App: Verify and define class
    App->>SDK: Execute injected tracing hooks
    SDK->>Collector: Export spans/metrics/logs as configured
```

Ở bước cuối, dữ liệu được gửi theo pipeline đã cấu hình. Java Agent không tự bảo đảm Collector luôn sẵn sàng; exporter có queue, timeout và retry theo implementation, còn Collector cần receiver tương ứng.

## 7. Instrumentation module và phạm vi hỗ trợ

OpenTelemetry Java Agent tổ chức instrumentation theo các thư viện/framework được hỗ trợ. Ví dụ các nhóm phổ biến:

- Servlet và Spring Web MVC cho HTTP server.
- WebClient, Apache HttpClient hoặc OkHttp cho HTTP client.
- JDBC cho database calls.
- Kafka hoặc messaging libraries cho producer/consumer.
- Executor và một số asynchronous framework cho context propagation.
- Các thư viện RPC hoặc framework khác theo danh sách hỗ trợ của phiên bản agent.

Mỗi module thường có điều kiện kích hoạt, matcher và cách trích xuất metadata riêng. Một module có thể tạo span, ghi metric hoặc thực hiện context propagation tùy chức năng.

Không phải mọi phiên bản của một thư viện đều được hỗ trợ. Khi nâng cấp Spring Boot, Reactor, HTTP client hoặc driver database, hãy kiểm tra compatibility matrix của đúng phiên bản Java Agent đang dùng.

## 8. ClassLoader và khả năng nhìn thấy class

Java ứng dụng có thể có nhiều classloader: bootstrap, platform, system/application và các classloader riêng của framework hoặc application server. Một class chỉ có thể tham chiếu trực tiếp đến những class mà classloader của nó nhìn thấy.

Instrumentation phải xử lý cẩn thận vấn đề này. Nếu bytecode đã biến đổi gọi helper class mà classloader của ứng dụng không thể tìm thấy, ứng dụng có thể gặp `NoClassDefFoundError`, `ClassNotFoundException` hoặc lỗi liên kết.

OpenTelemetry Java Agent có kiến trúc classloader riêng và cơ chế cung cấp các API/helper cần thiết cho instrumentation. Chi tiết nội bộ có thể thay đổi theo phiên bản, nhưng mục tiêu là giữ implementation của agent tách biệt với dependency của ứng dụng trong khi các hook được chèn vẫn có thể gọi đúng API.

Các nguyên tắc:

- Không tự đóng gói một bản SDK độc lập trong mọi instrumentation module.
- Tránh để nhiều classloader nạp các bản API không tương thích.
- Kiểm tra lỗi class visibility khi dùng application server hoặc plugin classloader.
- Đảm bảo helper được instrument có thể truy cập ở thời điểm method chạy.
- Không giả định classloader của Spring Boot executable JAR giống mọi application server.

## 9. Context propagation trong instrumentation

Instrumentation không chỉ đo thời gian method. Nó còn giúp Context đi qua các ranh giới xử lý.

Với HTTP server:

1. Agent extract trace context từ inbound headers.
2. Tạo server span với parent phù hợp.
3. Kích hoạt span trong Context hiện hành.
4. Mã controller và service chạy trong Context đó.

Với HTTP client:

1. Agent đọc Context hiện hành.
2. Tạo client span làm con của span đang current.
3. Inject trace context vào outbound headers.
4. Gọi client library.
5. Kết thúc client span khi call hoàn tất.

Với executor hoặc callback, instrumentation có thể capture Context và khôi phục nó khi task chạy trên thread khác, nếu integration tương ứng được bật.

Nếu propagation mất ở một ranh giới, trace có thể bị tách thành nhiều root hoặc span con không có parent mong muốn. Cần kiểm tra cả instrumentation của framework lẫn cơ chế async propagation.

## 10. Từ span được tạo đến Collector

Bytecode instrumentation thường gọi OpenTelemetry API hoặc helper của agent để tạo dữ liệu. SDK thực hiện sampling, xử lý span và export.

```mermaid
flowchart TD
    A[Instrumented method] --> B[OpenTelemetry API]
    B --> C[Sampler]
    C --> D[Span]
    D --> E[SpanProcessor]
    E --> F[OTLP exporter]
    F --> G[OpenTelemetry Collector]
    G --> H[Backend]
```

Sampler quyết định recording/sampled state khi span bắt đầu. SpanProcessor nhận span theo lifecycle. Exporter chuyển dữ liệu ra ngoài. Nếu trace bị DROP bởi head sampler, Collector không thể khôi phục span đó bằng tail sampling.

Java Agent có thể tự cấu hình SDK và exporter qua environment variables hoặc system properties. Khi dùng agent, tránh khởi tạo thêm một SDK toàn cục khác trong ứng dụng nếu không có thiết kế rõ ràng.

## 11. Chạy Java Agent với Spring Boot

Ví dụ khởi chạy ứng dụng:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=order-service \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -Dotel.exporter.otlp.protocol=grpc \
  -Dotel.traces.exporter=otlp \
  -jar application.jar
```

Có thể dùng environment variables thay cho system properties:

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
OTEL_TRACES_EXPORTER=otlp
OTEL_METRICS_EXPORTER=otlp
OTEL_LOGS_EXPORTER=none
```

Cần đặt `-javaagent` trong command line của JVM trước `-jar`. Với Docker hoặc Kubernetes, có thể đưa tùy chọn vào entrypoint hoặc `JAVA_TOOL_OPTIONS`, nhưng phải xác nhận biến đó được truyền vào đúng tiến trình JVM.

Trong production, nên ghim phiên bản agent và cấu hình endpoint qua deployment settings hoặc secret/config management. Không dùng endpoint thử nghiệm không mã hóa nếu telemetry đi qua network không tin cậy.

## 12. Bật/tắt instrumentation module

Agent thường cho phép bật hoặc tắt từng module để điều chỉnh phạm vi instrumentation. Tên property cụ thể phụ thuộc module và phiên bản.

Ví dụ minh họa:

```bash
OTEL_INSTRUMENTATION_JDBC_ENABLED=false
OTEL_INSTRUMENTATION_KAFKA_ENABLED=true
```

Tắt JDBC instrumentation sẽ ngừng các hook JDBC tương ứng, nhưng không nhất thiết tắt mọi span liên quan đến database do ứng dụng tự tạo. Tương tự, tắt một module không làm mất các instrumentation khác.

Trước khi tắt module:

- Xác định span nào đang được tạo bởi module đó.
- Kiểm tra module khác có phụ thuộc hoặc chồng lấn không.
- Xác nhận tên cấu hình đúng với phiên bản agent.
- Đánh giá ảnh hưởng đến dashboard và alert.
- Thử ở môi trường staging rồi mới rollout.

Không nên tắt toàn bộ agent chỉ để loại bỏ một span trùng. Hãy điều chỉnh module hoặc ranh giới custom instrumentation cụ thể.

## 13. Kết hợp auto-instrumentation và manual instrumentation

Java Agent phù hợp để quan sát các ranh giới kỹ thuật đã được hỗ trợ. Mã ứng dụng vẫn có thể dùng OpenTelemetry API để bổ sung span cho quy trình nghiệp vụ mà agent không biết.

Ví dụ, agent tự tạo span HTTP server và JDBC; ứng dụng tạo span `order.submit` bao quanh quy trình:

```java
Span span = tracer.spanBuilder("order.submit")
    .setSpanKind(SpanKind.INTERNAL)
    .startSpan();

try (Scope scope = span.makeCurrent()) {
    validateOrder();
    inventoryService.reserve();
    orderRepository.save();
} catch (RuntimeException error) {
    span.recordException(error);
    span.setStatus(StatusCode.ERROR);
    throw error;
} finally {
    span.end();
}
```

Các span JDBC và HTTP được agent tạo có thể trở thành span con của span nghiệp vụ nếu Context được truyền đúng.

Tránh tạo custom span lặp lại đúng cùng một thao tác mà agent đã instrument. Ví dụ, không tạo thêm span `http.client.call` quanh một HTTP call đã có client span tự động nếu hai span chỉ đo cùng một request. Thay vào đó, tạo span nghiệp vụ rộng hơn nếu cần giải thích quy trình.

## 14. Ảnh hưởng hiệu năng

Instrumentation bổ sung công việc vào các điểm method được match. Chi phí có thể đến từ:

- Phân tích và biến đổi bytecode lúc khởi động hoặc khi class được nạp.
- Các hook chạy khi method được gọi.
- Tạo SpanContext, attributes và events.
- Sampling, SpanProcessor và exporter.
- Context propagation qua thread, executor hoặc callback.
- Serialization và gửi telemetry.

Chi phí thực tế phụ thuộc số module được bật, số method được instrument, lưu lượng request, sampling, số attributes và exporter pipeline.

Một số cách kiểm soát:

- Chỉ bật instrumentation cần thiết cho mục tiêu quan sát.
- Dùng sampling phù hợp với throughput.
- Tránh attributes có cardinality cao hoặc payload lớn.
- Không tạo custom span quá vụn.
- Theo dõi CPU, heap, allocation, startup time và exporter queue.
- Đo overhead trên traffic đại diện trước khi rollout diện rộng.

Không nên đánh giá chi phí chỉ bằng thời gian JVM khởi động. Hook chạy trên đường xử lý request có thể ảnh hưởng latency khi tải cao.

## 15. Tương thích và giới hạn

Bytecode transformation phụ thuộc JVM, phiên bản bytecode, classloader và cấu trúc thư viện. Một số giới hạn thường gặp:

- Thư viện hoặc framework chưa nằm trong danh sách hỗ trợ.
- Method bị thay đổi giữa các phiên bản thư viện.
- Module Java/JPMS hạn chế truy cập reflective hoặc package.
- Một agent khác cũng biến đổi cùng class.
- Class được nạp quá sớm hoặc không thể retransformation theo khả năng JVM.
- Native method hoặc mã chạy ngoài bytecode Java không thể được instrument theo cách thông thường.
- Native image không có cơ chế class loading/runtime transformation như JVM thông thường; Java Agent không phải cách instrumentation mặc định cho GraalVM native executable.

Hãy xem compatibility matrix và release notes của agent. Với hệ thống quan trọng, kiểm thử trên đúng JDK, Spring Boot, server runtime, driver và client library đang triển khai.

## 16. Nhiều Java Agent trong cùng JVM

Một tiến trình có thể khởi chạy với nhiều tùy chọn `-javaagent`. Các agent có thể đăng ký transformer và biến đổi cùng một class. Kết quả phụ thuộc thứ tự khởi tạo, khả năng phối hợp và cách mỗi transformer xử lý bytecode đã biến đổi.

Rủi ro:

- Hai agent cùng instrument một method và tạo span hoặc metric trùng.
- Một transformer không tương thích với bytecode do transformer khác tạo.
- Thay đổi classloader hoặc helper injection gây lỗi liên kết.
- Tăng startup time và overhead khi method chạy.

Nếu phải dùng nhiều agent, hãy kiểm thử thứ tự khởi chạy và xem log của từng agent. Không thêm agent mới vào production chỉ dựa trên giả định rằng transformer luôn tương thích.

## 17. Debug khi instrumentation không hoạt động

Khi không thấy span tự động, kiểm tra theo thứ tự:

1. JVM có nhận đúng tham số `-javaagent` không?
2. Agent JAR có tồn tại và đúng phiên bản không?
3. Agent có khởi động thành công trước ứng dụng không?
4. Thư viện đang dùng có nằm trong phạm vi instrumentation được hỗ trợ không?
5. Phiên bản thư viện có tương thích với module instrumentation không?
6. Module có bị tắt bởi property hoặc environment không?
7. Classloader có nhìn thấy helper/API cần thiết không?
8. Span có bị DROP bởi sampler không?
9. Exporter có kết nối được Collector không?
10. Collector có nhận và chuyển tiếp dữ liệu không?

Có thể bật log debug của Java Agent trong môi trường thử nghiệm:

```bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.javaagent.debug=true \
  -jar application.jar
```

Debug log có thể rất nhiều và chứa tên class, method hoặc metadata nội bộ. Chỉ bật trong thời gian điều tra cần thiết; không để chế độ debug rộng kéo dài trong production.

## 18. Checklist triển khai Java Agent

- [ ] Chọn phiên bản Java Agent tương thích với JDK và framework.
- [ ] Khởi chạy JVM bằng `-javaagent` trước `-jar`.
- [ ] Xác nhận `premain` và transformer được cài đặt thành công.
- [ ] Kiểm tra instrumentation module cần thiết được bật.
- [ ] Cấu hình service name, Resource, sampler và OTLP endpoint.
- [ ] Xác nhận trace context được extract/inject ở HTTP và messaging boundary.
- [ ] Kết hợp custom spans cho nghiệp vụ mà không trùng auto spans.
- [ ] Kiểm tra classloader và compatibility khi dùng application server.
- [ ] Kiểm thử tương tác nếu có nhiều Java Agent.
- [ ] Đo startup time, CPU, heap và request latency.
- [ ] Xác minh span ở Collector và backend.
- [ ] Ghim version agent và có phương án rollback.

Java Agent dùng biến đổi bytecode để đưa logic quan sát vào các thư viện và framework khi JVM nạp class. Cơ chế `premain`, Instrumentation API và transformer tạo nền tảng cho việc match class/method, chèn Advice và thực thi hook trong lúc ứng dụng chạy. Khi hiểu classloader, lifecycle, context propagation và giới hạn compatibility, nhóm Java/Spring Boot có thể dùng auto-instrumentation để thu thập telemetry nhất quán, đồng thời bổ sung manual instrumentation cho nghiệp vụ mà không tạo span trùng hoặc làm tăng overhead không cần thiết.
