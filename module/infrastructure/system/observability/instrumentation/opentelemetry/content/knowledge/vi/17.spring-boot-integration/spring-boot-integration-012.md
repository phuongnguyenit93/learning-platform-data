# Kiểm chứng ứng dụng Servlet, reactive hoặc native theo mức hỗ trợ

## Mục tiêu học tập

Sau bài này, người học có thể:

- Xác định ứng dụng Spring Boot đang chạy theo mô hình Servlet/Spring MVC hay reactive/Spring WebFlux.
- Xây dựng kiểm thử ở nhiều lớp: kiểm tra cấu hình, HTTP end-to-end, trace propagation, metrics, logs và Collector export.
- Kiểm chứng các điểm khác nhau giữa Servlet thread model và Reactor context model.
- Phân biệt kiểm thử ứng dụng trên JVM với kiểm thử executable được biên dịch thành GraalVM Native Image.
- Đánh giá giới hạn của Java agent và chọn cách instrument phù hợp cho native executable.
- Kiểm tra tính đầy đủ của traces, metrics và logs mà không tạo dữ liệu trùng hoặc làm lộ thông tin nhạy cảm.
- Thiết kế test matrix theo framework, phiên bản, runtime và mức hỗ trợ thực tế.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, đồng thời xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Spring Boot có thể chạy ứng dụng web theo mô hình Servlet (thường là Spring MVC), reactive (thường là Spring WebFlux) hoặc được biên dịch thành native executable. Các mô hình này có runtime, cách quản lý context và mức tương thích instrumentation khác nhau. Vì vậy, một bài test thành công khi chạy `java -jar` chưa đủ chứng minh agent, framework instrumentation hay exporter hoạt động trong mọi runtime.

Kiểm chứng cần trả lời ba câu hỏi:

1. **Ứng dụng đang chạy theo mô hình nào?** Servlet hay reactive; JVM hay native image?
2. **Instrumentation nào thực sự được hỗ trợ?** Java agent, Spring Boot starter, Micrometer bridge hay instrumentation API do ứng dụng sở hữu?
3. **Telemetry có đúng và đi hết pipeline không?** Span, metric, log có đúng ngữ nghĩa, có context liên kết và đến được Collector/backend không?

## 1. Xác định loại ứng dụng trước khi kiểm thử

Không chọn bộ kiểm thử chỉ dựa vào tên project hoặc dependency xuất hiện trong file build. Hãy xác định application context và web server thực sự được Spring Boot khởi tạo.

### 1.1. Servlet và Spring MVC

Ứng dụng thường dùng `spring-boot-starter-web`, Spring MVC và Servlet container như Tomcat, Jetty hoặc Undertow. Request được xử lý qua Servlet filter, `DispatcherServlet`, controller và các thành phần đồng bộ hoặc async dựa trên Servlet API.

Các điểm cần kiểm chứng:

- Servlet container thực sự được khởi động.
- Filter/interceptor và controller được gọi theo thứ tự dự kiến.
- Server span được tạo cho request và có `SpanKind.SERVER`.
- Context hiện hành được giữ đúng qua các ranh giới xử lý async mà ứng dụng sử dụng.
- Trace context được inject vào HTTP client khi request gọi downstream.

### 1.2. Reactive và Spring WebFlux

Ứng dụng thường dùng `spring-boot-starter-webflux` với Reactor Netty hoặc một reactive server khác. Request được biểu diễn qua Reactor Publisher và có thể chuyển thread giữa các scheduler.

Các điểm cần kiểm chứng:

- Spring Boot khởi động reactive web application context và reactive server.
- `WebFilter`, handler và controller reactive được thực thi.
- OpenTelemetry Context được giữ qua các operator và scheduler switch.
- Span không kết thúc trước khi asynchronous operation hoàn tất.
- Context không bị lấy nhầm từ ThreadLocal của thread đang chạy trước đó.

### 1.3. Khi có cả Spring MVC và WebFlux

Nếu classpath chứa cả `spring-boot-starter-web` và `spring-boot-starter-webflux`, Spring Boot thường chọn Spring MVC làm web application type mặc định; WebFlux vẫn có thể được dùng cho reactive HTTP client. Nếu ứng dụng thực sự cần WebFlux server, hãy cấu hình rõ `spring.main.web-application-type=reactive` và kiểm tra application context sau khi khởi động.

Không kết luận ứng dụng là reactive server chỉ vì project có dependency Reactor hoặc `WebClient`. Cần xác minh server type và request path thực tế.

### 1.4. Kiểm tra loại ApplicationContext

Trong test, có thể kiểm tra loại context được Spring Boot tạo:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class WebApplicationTypeTest {

    @Autowired
    ApplicationContext applicationContext;

    @Test
    void startsTheExpectedWebApplicationContext() {
        assertThat(applicationContext)
            .isInstanceOf(ServletWebServerApplicationContext.class);
    }
}
```

Với ứng dụng reactive, thay assertion bằng `ReactiveWebServerApplicationContext`. Ví dụ này kiểm tra loại context; nó chưa chứng minh instrumentation đã tạo span hoặc export metrics. Nên kiểm tra thêm server factory/handler và gửi request HTTP thật.

## 2. Xác định cách OpenTelemetry được khởi tạo

Trước khi viết test, ghi rõ một cơ chế sở hữu việc khởi tạo telemetry trong mỗi cấu hình chạy:

| Cơ chế | Cách hoạt động | Phù hợp để kiểm chứng |
|---|---|---|
| OpenTelemetry Java agent | Instrument bytecode khi JVM khởi động và tự cấu hình nhiều framework. | Ứng dụng JVM chạy với `-javaagent`; kiểm tra auto instrumentation và propagation. |
| OpenTelemetry Spring Boot starter/autoconfiguration | Tạo SDK và instrumentation thông qua Spring Boot configuration/dependency injection. | Ứng dụng JVM dùng starter; kiểm tra bean, properties và framework instrumentation đã hỗ trợ. |
| Manual API/SDK instrumentation | Ứng dụng tạo spans/metrics/logs và cấu hình provider/exporter rõ ràng. | Kiểm tra logic instrumentation do ứng dụng sở hữu và khả năng tương thích runtime. |
| Micrometer bridge/registry | Thu thập metrics qua hệ sinh thái Micrometer và chuyển đến backend tương ứng. | Kiểm tra metrics mapping, registry và tránh export trùng với OTel SDK. |

Không bật Java agent, starter và một SDK tự tạo độc lập cùng instrument một request nếu chưa có thiết kế rõ ràng. Có thể tạo server span, client span hoặc metric trùng; kết quả test sẽ không phản ánh hành vi production.

### 2.1. Cấu hình JVM với Java agent

Ví dụ cấu hình chạy ứng dụng JVM:

```bash
export OTEL_SERVICE_NAME=orders-api
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_TRACES_EXPORTER=otlp
export OTEL_METRICS_EXPORTER=otlp
# Chi bat khi agent/distro co Logs SDK va logging appender/bridge tuong ung
export OTEL_LOGS_EXPORTER=otlp
export OTEL_PROPAGATORS=tracecontext,baggage

java -javaagent:/opt/otel/opentelemetry-javaagent.jar -jar app.jar
```

Các biến trên minh họa cấu hình OTLP và W3C propagation. Endpoint/protocol thực tế phải khớp Collector đang chạy. `OTEL_LOGS_EXPORTER=otlp` chỉ có tác dụng khi distribution/SDK đang dùng có Logs pipeline và logging appender/bridge tương ứng; chỉ đặt biến này không tự chuyển logback/SLF4J event thành LogRecord. Khi test, dùng một service name và deployment environment riêng để phân biệt dữ liệu kiểm thử với production.

### 2.2. Kiểm tra starter hoặc SDK tự cấu hình

Nếu ứng dụng dùng Spring Boot starter, xác minh:

- Dependency và phiên bản tương thích với Spring Boot, Java và OpenTelemetry API/SDK.
- SDK/provider chỉ được tạo một lần theo thiết kế.
- Properties cho Resource, sampler, exporter và propagator được nạp đúng profile.
- Bean instrumentation được tạo và không bị thay thế ngoài ý muốn.
- Shutdown của ứng dụng flush và đóng provider/exporter theo lifecycle.

Nếu ứng dụng tự tạo SDK, biến `OTEL_*` không nhất thiết tự động có tác dụng. Kiểm tra cách cấu hình reader, exporter và provider thực tế thay vì chỉ kiểm tra environment variable đã được đặt.

## 3. Các lớp kiểm chứng telemetry

Một test tốt phân tách được lỗi ở ứng dụng, instrumentation, exporter, Collector và backend.

| Lớp | Điều cần xác minh | Công cụ hoặc cách làm |
|---|---|---|
| Build/configuration | Dependency, agent, starter, profile và runtime đúng. | Build output, application context, startup logs. |
| Framework runtime | Servlet hoặc reactive server thực sự được khởi tạo. | Spring context assertion và HTTP request. |
| Instrumentation | Server/client spans và attributes được tạo đúng. | In-memory exporter cho manual SDK hoặc OTLP test receiver cho agent. |
| Propagation | Trace ID và parent relationship xuyên HTTP/RPC. | Gửi `traceparent` và kiểm tra trace/parent IDs. |
| Metrics | Instrument, unit, attributes và aggregation đúng. | In-memory metric reader hoặc Collector/backend test. |
| Logs | Severity, Resource và trace context được gắn đúng. | Log capture, OTLP Logs receiver và kiểm tra LogRecord. |
| Export pipeline | Dữ liệu đến Collector và backend. | Collector telemetry, debug exporter trong test, backend query. |
| Runtime/deployment | JVM hoặc native executable khởi động và hoạt động trong môi trường đích. | Integration test và smoke test trên artifact triển khai. |

Mock test chỉ xác nhận code được gọi theo kịch bản test. Nó không chứng minh bytecode instrumentation, server network stack, TLS, DNS hoặc OTLP export hoạt động khi chạy thật.

## 4. Kiểm chứng ứng dụng Servlet/Spring MVC

### 4.1. Dùng embedded server thật

Với Servlet application, ưu tiên ít nhất một integration test khởi động embedded server trên cổng ngẫu nhiên:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.RANDOM_PORT)
class OrdersHttpIntegrationTest {

    @LocalServerPort
    int port;

    @Test
    void servesAnHttpRequest() throws Exception {
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create("http://localhost:" + port + "/health/ready"))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString());

        assertThat(response.statusCode()).isEqualTo(200);
    }
}
```

Ví dụ xác minh HTTP server thật được khởi động và xử lý request. Endpoint readiness chỉ là ví dụ; dùng endpoint test phù hợp của ứng dụng. Để kiểm tra telemetry, cần bổ sung assertion trên span/metric/log hoặc quan sát OTLP receiver.

### 4.2. Kiểm tra server span

Với mỗi request được instrument, kiểm tra:

- Có một server span đại diện cho request, không có hai server span trùng do agent và filter thủ công cùng chạy.
- Span có `SpanKind.SERVER` và tên dựa trên route ổn định.
- HTTP method, route template, status code và các thuộc tính semantic convention phù hợp với phiên bản instrumentation.
- Span kết thúc sau khi response được hoàn tất; lỗi nghiệp vụ/HTTP được biểu diễn đúng.
- Resource có `service.name`, version và instance/environment mong đợi.

Không khẳng định tên span hoặc toàn bộ attribute key giống nhau giữa mọi phiên bản agent. Semantic conventions và instrumentation có thể thay đổi theo version; hãy cố định phiên bản trong test và kiểm tra schema tương ứng.

### 4.3. Kiểm tra filter và async Servlet

Nếu ứng dụng dùng Servlet filter, `Callable`, `DeferredResult`, `AsyncContext` hoặc executor:

- Xác nhận Context được capture trước khi rời request thread.
- Xác nhận callback tiếp tục cùng trace và tạo child span đúng parent.
- Xác nhận span không kết thúc ngay khi controller trả về một handle async.
- Xác nhận MDC/ThreadLocal được khôi phục khi worker thread hoàn tất.
- Kiểm tra timeout, exception và client disconnect.

Không dùng một test controller đồng bộ để kết luận async instrumentation đã đúng. Tạo riêng một endpoint test có asynchronous completion và kiểm tra span lifecycle.

## 5. Kiểm chứng ứng dụng reactive/Spring WebFlux

### 5.1. Test qua reactive server thật

Với WebFlux server, dùng `@SpringBootTest(webEnvironment = RANDOM_PORT)` kết hợp HTTP client hoặc `WebTestClient.bindToServer()` để gửi request đến server đang chạy. `WebTestClient.bindToController()` hoặc `bindToApplicationContext()` có thể hữu ích cho test handler/filter, nhưng không thay thế test qua network khi cần kiểm tra server instrumentation và transport.

Kiểm tra:

- Reactive web application context và server thực sự được khởi động.
- Server span tồn tại đến khi Publisher hoàn tất.
- Downstream WebClient call tạo client span và giữ đúng parent/trace ID.
- Exception, timeout, cancellation và retry không tạo span mồ côi hoặc span kết thúc sai thời điểm.
- Trace context vẫn đúng sau `publishOn`, `subscribeOn` và scheduler switch.

### 5.2. Reactor Context khác ThreadLocal

Reactor có thể chuyển signal qua nhiều thread. `ThreadLocal` hoặc MDC đơn thuần không phải cơ chế lưu context an toàn cho toàn reactive chain. OpenTelemetry cần Reactor instrumentation hoặc context-propagation integration tương thích để gắn OTel Context với từng subscription/signal.

Một test cần tạo chain có scheduler switch và xác minh:

1. Span được tạo trước khi chain chuyển scheduler.
2. Trong callback sau `publishOn`, current span vẫn thuộc trace mong đợi.
3. Span con được tạo trong callback có parent đúng.
4. Log phát sinh trong callback có trace ID tương ứng nếu logging integration được bật.
5. Khi chain kết thúc hoặc lỗi, context không rò sang subscription khác.

### 5.3. Dùng StepVerifier cho logic reactive

`StepVerifier` hữu ích để kiểm tra signal, lỗi và completion của Publisher. Có thể dùng nó để xác minh logic tạo span trong các operator, nhưng test chỉ dùng `StepVerifier` chưa chứng minh Reactor Netty server hoặc HTTP auto instrumentation hoạt động. Kết hợp unit-level reactive tests với ít nhất một HTTP integration test qua server thật.

### 5.4. Tránh tự tạo span cho mọi operator

Không cần tạo một span cho từng `map`, `filter` hoặc operator nhỏ. Tạo span cho ranh giới nghiệp vụ có ý nghĩa, dependency call hoặc công đoạn tốn thời gian. Quá nhiều span làm trace khó đọc và tăng chi phí. Dùng instrumentation framework cho server/client boundary, thêm manual span ở nơi cần thêm ngữ cảnh nghiệp vụ.

## 6. Kiểm chứng trace propagation xuyên service

Một test end-to-end nên xác minh trace identity và parent relationship, không chỉ xác minh rằng backend có một trace bất kỳ.

Có thể gửi request với W3C `traceparent` cố định trong test:

```text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
```

Khi ingress chấp nhận remote parent theo policy, xác minh:

- Server span giữ trace ID `4bf92f3577b34da6a3ce929d0e0e4736`.
- Parent span ID của server span là `00f067aa0ba902b7`.
- Downstream client/server spans tiếp tục cùng trace ID.
- Không có trace mới bị tạo ngoài ý muốn ở ranh giới HTTP.

Nếu ingress chủ động bắt đầu trace mới theo trust policy, kết quả mong đợi sẽ khác; test phải phản ánh đúng policy. Không dùng trace ID do client gửi để xác thực hoặc phân quyền.

Kiểm tra cả trường hợp không có `traceparent`, malformed header và remote context không được tin cậy. Request nghiệp vụ thường vẫn phải chạy; ứng dụng tạo root trace mới theo chính sách thay vì làm request thất bại chỉ vì telemetry header lỗi.

## 7. Kiểm chứng metrics và logs

### 7.1. Metrics

Kiểm tra metrics ở cấp semantic, không chỉ kiểm tra metric name xuất hiện:

- Counter tăng đúng theo số sự kiện nghiệp vụ.
- Histogram có unit, bucket/aggregation và measurement phù hợp.
- Observable instruments trả snapshot đúng khi reader collection.
- Attributes có cardinality thấp, không chứa request ID hoặc user ID.
- Temporality, Resource và instrumentation scope đúng với reader/exporter đang dùng.
- Không có metric trùng do Micrometer registry và OTel SDK cùng instrument một đại lượng.

Với manual SDK, có thể dùng in-memory metric reader để kiểm tra data point. Với Java agent hoặc starter auto-configured, nên thu nhận OTLP metrics qua test receiver/Collector để kiểm tra pipeline thật.

### 7.2. Logs

Kiểm tra log event có severity, body, Resource và attributes đúng. Khi log nằm trong span đang active, xác minh LogRecord có TraceId/SpanId/TraceFlags nếu logging bridge được kỳ vọng truyền context.

Nếu test console MDC, kiểm tra `trace_id`/`span_id` trong log pattern riêng. MDC correlation không chứng minh OTLP Logs exporter hoạt động; ngược lại, OTLP export không chứng minh console pattern hiển thị trace ID. Kiểm tra hai đường riêng biệt và phát hiện duplicate.

### 7.3. Không phụ thuộc vào một backend duy nhất

Để kiểm tra đúng tầng, có thể dùng:

- In-memory exporter/reader cho manual instrumentation unit test.
- OTLP receiver hoặc Collector test pipeline cho exporter integration test.
- Backend test instance cho truy vấn end-to-end và liên kết logs/traces.

Nếu chỉ truy vấn backend, một lỗi index/retention có thể bị nhầm thành lỗi SDK. Nếu chỉ dùng in-memory exporter, không phát hiện lỗi endpoint, TLS, DNS, batching hoặc Collector.

## 8. Native Image: hiểu đúng mức hỗ trợ

Native Image là executable được biên dịch trước bằng GraalVM Native Image hoặc buildpack tương thích. Runtime này không phải JVM đang nạp và transform bytecode theo cách Java agent hoạt động.

### 8.1. Java agent không chạy bên trong native executable

OpenTelemetry Java agent dựa trên JVM instrumentation và bytecode transformation khi JVM khởi động. Một native executable không có JVM agent startup path như `-javaagent`; do đó không thể coi test JVM với Java agent là bằng chứng auto instrumentation sẽ hoạt động trong native image.

Với native image, cần chọn instrumentation tương thích với AOT/native compilation, thường là OpenTelemetry API/SDK và instrumentation được liên kết trực tiếp vào ứng dụng hoặc starter đã xác nhận hỗ trợ native. Không thêm `-javaagent` vào lệnh chạy native binary.

### 8.2. Native support phụ thuộc toàn bộ dependency graph

Việc Spring Boot có thể tạo native image không có nghĩa mọi thư viện OpenTelemetry hoặc exporter đều tương thích tự động. Kiểm tra:

- Spring Boot và GraalVM Native Build Tools version.
- OpenTelemetry API/SDK, instrumentation và exporter version.
- Reachability metadata cho reflection, resources, serialization và service loading.
- Proxy, TLS provider, DNS, gRPC/Netty hoặc HTTP client được exporter sử dụng.
- Các auto-configuration condition có chạy trong AOT context.
- Resource attributes và endpoint được cấu hình đúng ở runtime.

Native build có thể thành công nhưng runtime export vẫn lỗi vì resource/service metadata không được đưa vào image hoặc TLS/network dependency chưa tương thích.

### 8.3. Không suy rộng từ một native smoke test

Một binary khởi động thành công chỉ chứng minh một phần. Cần gửi request thật, tạo span, export metrics/logs và xác nhận Collector nhận được dữ liệu. Nếu chỉ test readiness endpoint, có thể chưa kích hoạt code path hoặc exporter cần kiểm chứng.

## 9. Xây dựng và chạy native executable

Các lệnh cụ thể phụ thuộc Maven/Gradle, GraalVM và plugin của dự án. Ví dụ thường gặp với GraalVM Native Build Tools:

```bash
# Maven
./mvnw -Pnative native:compile

# Gradle
./gradlew nativeCompile
```

Với Spring Boot buildpacks, có thể dùng goal/task build image native nếu project đã cấu hình builder và profile phù hợp. Đọc output build để xác định đúng binary hoặc image artifact.

Chạy executable đã tạo:

```bash
# Ví dụ đường dẫn Maven; đường dẫn thực tế phụ thuộc artifactId/build plugin
./target/application
```

Không chạy lại bằng `java -jar` rồi gọi đó là native verification. Cần thực thi binary native hoặc container image đã được build ở native mode. Lệnh trên chỉ minh họa; thay bằng đường dẫn artifact thật trong project.

### 9.1. Tách build-time và runtime configuration

Native image có thể cố định một phần cấu hình tại build time. Không bake OTLP credentials, access token hoặc secret vào binary/image. Giữ endpoint, TLS material, service name và environment-specific values ở runtime config/secret management khi thư viện hỗ trợ.

Kiểm tra Resource và exporter endpoint trong chính môi trường chạy native. Không giả định profile JVM và native nhận cùng properties hoặc auto-configuration path nếu build profile khác nhau.

### 9.2. Kiểm tra exporter/network

Native test cần xác nhận:

- DNS resolve Collector endpoint.
- TCP connection và TLS handshake thành công.
- OTLP protocol/port khớp với Collector receiver.
- Batch processor flush khi shutdown hoặc test kết thúc.
- Retry/timeout không giữ ứng dụng dừng quá lâu.
- Collector nhận traces, metrics và logs từ native service name/instance mong đợi.

Nếu native executable dùng exporter dựa trên gRPC/Netty và gặp lỗi metadata hoặc TLS, hãy kiểm tra native compatibility của đúng phiên bản dependency; có thể chọn exporter/protocol khác nếu được hỗ trợ và phù hợp kiến trúc.

## 10. Ma trận kiểm thử theo runtime

| Kịch bản | Servlet/JVM | Reactive/JVM | Native image |
|---|---|---|---|
| Khởi tạo đúng application context | Bắt buộc | Bắt buộc | Bắt buộc sau AOT build |
| HTTP request qua server thật | Bắt buộc | Bắt buộc | Bắt buộc trên binary/image |
| Server span và HTTP attributes | Kiểm tra | Kiểm tra | Kiểm tra với instrumentation native-compatible |
| Context qua async/thread switch | Servlet async/executor | Reactor scheduler/Context | Theo async model thực tế của ứng dụng |
| Trace propagation sang downstream | Kiểm tra | Kiểm tra | Kiểm tra |
| Metrics export | Kiểm tra | Kiểm tra | Kiểm tra exporter/native support |
| Logs và trace correlation | Kiểm tra | Kiểm tra | Kiểm tra logging bridge/native support |
| Java agent | Có thể dùng nếu version hỗ trợ | Có thể dùng nếu version hỗ trợ | Không dùng trong native executable |
| Manual API/SDK | Có thể dùng | Có thể dùng | Chỉ dùng khi dependency graph/AOT support đã xác minh |
| OTLP Collector end-to-end | Nên có | Nên có | Nên có |

Không đánh dấu “đã hỗ trợ native” chỉ vì Servlet hoặc WebFlux test trên JVM đã pass. Native là một runtime dimension riêng.

## 11. Kiểm thử theo tầng trong CI

Một pipeline CI thực tế có thể chia thành các nhóm:

1. **Unit tests:** kiểm tra logic instrumentation thủ công, tên span, attributes và metric semantics.
2. **Application context tests:** xác nhận auto-configuration và web application type.
3. **JVM HTTP integration tests:** chạy embedded server, gửi request thật và kiểm tra telemetry.
4. **Collector integration tests:** gửi OTLP đến Collector test stack và kiểm tra nhận đủ signals.
5. **Native build tests:** build binary/image trong toolchain được hỗ trợ.
6. **Native smoke/integration tests:** chạy binary, gửi request, xác minh telemetry đến Collector.
7. **Compatibility tests:** chạy trên các version Spring Boot, Java, agent/starter và exporter được hỗ trợ trong ma trận phát hành.

Không nhất thiết chạy native build ở mọi vòng unit test. Có thể đặt native build/integration test ở job riêng, nhưng phải có gate trước khi phát hành artifact native.

### 11.1. Dữ liệu test phải có thể nhận diện

Dùng service name hoặc deployment environment riêng, ví dụ `orders-api-it` và `test`. Tạo trace ID xác định cho test propagation. Xóa/expire dữ liệu test theo retention ngắn để tránh ảnh hưởng dashboard và cảnh báo production.

### 11.2. Không chỉ kiểm tra “có span”

Một assertion tối thiểu cần kiểm tra:

- Trace ID và parent span ID đúng.
- Server/client span kind và span name phù hợp.
- Status/error và HTTP attributes đúng.
- Resource/service identity đúng.
- Số span không tăng gấp đôi do instrumentation trùng.
- Export hoàn tất trước khi test dọn Collector hoặc kết thúc process.

Với metrics, kiểm tra giá trị và aggregation; với logs, kiểm tra severity, body và trace fields. Có telemetry nhưng sai context hoặc sai semantics vẫn là test thất bại.

## 12. Chẩn đoán lỗi theo tầng

| Triệu chứng | Nguyên nhân có thể | Cách điều tra |
|---|---|---|
| Application context không đúng loại | Cả MVC/WebFlux cùng có trên classpath hoặc property web type sai. | Kiểm tra dependency và `spring.main.web-application-type`. |
| Không có server span | Agent/starter chưa chạy, instrumentation không hỗ trợ version hoặc request không đi qua server được instrument. | Kiểm tra startup logs, instrumentation config và request path. |
| Có hai server spans cho một request | Java agent và manual filter/starter cùng instrument. | Xác định instrumentation owner và tắt đường trùng. |
| Reactive trace bị đứt sau scheduler switch | Reactor Context propagation không được bật hoặc version không tương thích. | Kiểm tra Reactor instrumentation và test sau `publishOn`. |
| Async Servlet span kết thúc quá sớm | Async lifecycle không được instrument hoặc custom executor làm mất Context. | Kiểm tra callback completion và context wrapping. |
| Có span nhưng không thấy Collector | Sampler drop, exporter lỗi, endpoint/TLS/protocol sai hoặc process chưa flush. | Kiểm tra recording/sampled state, exporter logs và Collector receiver. |
| Native binary build thành công nhưng không export | Thiếu reachability metadata, service loading/resource hoặc network/TLS dependency không tương thích. | Chạy binary với diagnostics và test OTLP endpoint. |
| Native image không có agent spans | Java agent không chạy trong native executable. | Dùng instrumentation native-compatible đã link vào ứng dụng. |
| Logs có trace ID ở console nhưng OTLP không liên kết trace | MDC chỉ nằm trong text/event map, chưa được ánh xạ vào LogRecord trace fields. | Kiểm tra logging appender và LogRecord context. |
| Metrics trùng hoặc cardinality tăng | Micrometer và OTel cùng export hoặc attributes động. | Kiểm tra registry ownership và attribute schema. |

## 13. Quy trình kiểm chứng trước khi phát hành

1. **Ghi rõ runtime target.** Servlet/JVM, reactive/JVM hay native image.
2. **Cố định dependency versions.** Spring Boot, Java, OpenTelemetry agent/starter/SDK, Reactor và exporter.
3. **Xác minh web application type.** Kiểm tra context và server thực tế.
4. **Chọn một cơ chế instrumentation chủ đạo.** Tránh agent/starter/manual instrumentation trùng nhau.
5. **Chạy HTTP integration test.** Dùng embedded server thật và request qua network.
6. **Kiểm tra traces.** Server/client spans, parent-child, status, attributes và Resource.
7. **Kiểm tra metrics/logs.** Giá trị, aggregation, severity, trace correlation và duplicate.
8. **Kiểm tra async/reactive behavior.** Bao gồm thread switch, cancellation, timeout và error path.
9. **Chạy Collector end-to-end.** Xác nhận OTLP protocol, TLS, batching, retry và flush.
10. **Nếu phát hành native, build và chạy binary thật.** Không dùng JVM agent; xác minh từng dependency và exporter native-compatible.
11. **Đặt gate theo test matrix.** Chỉ công bố runtime/framework combination đã được kiểm chứng.

## 14. Những nhầm lẫn thường gặp

- **Có WebFlux dependency nghĩa là ứng dụng chạy reactive.** Spring Boot có thể chọn MVC nếu cả hai web starter cùng có mặt.
- **MockMvc pass chứng minh Servlet agent hoạt động end-to-end.** MockMvc không khởi động embedded Servlet server như test HTTP qua cổng thật.
- **StepVerifier pass chứng minh WebFlux server instrumentation hoạt động.** Nó kiểm tra Publisher; cần thêm HTTP integration test.
- **ThreadLocal là đủ cho Reactor.** Reactive chain có thể đổi thread; dùng Context propagation phù hợp.
- **Java agent có thể gắn vào native binary.** Agent cần JVM startup và bytecode instrumentation; native executable cần cách instrument tương thích AOT.
- **Native build thành công nghĩa là telemetry export hoạt động.** Phải chạy binary và kiểm tra Collector nhận dữ liệu.
- **Mọi OpenTelemetry exporter đều native-compatible.** Khả năng phụ thuộc exporter, network stack, reflection, service loading và phiên bản.
- **Có một trace trong backend là đủ.** Cần kiểm tra parent, attributes, status, Resource và duplicate.
- **Metrics/logs được kiểm chứng khi traces pass.** Mỗi signal có pipeline và semantics riêng.

## 15. Checklist tự đánh giá

- [ ] Tôi xác định được ứng dụng đang dùng Servlet hay reactive server.
- [ ] Tôi biết Spring Boot xử lý thế nào khi cả MVC và WebFlux cùng có trên classpath.
- [ ] Tôi kiểm tra application context và HTTP server thật.
- [ ] Tôi phân biệt test mock/context với HTTP end-to-end test.
- [ ] Tôi kiểm tra Reactor Context qua scheduler switch.
- [ ] Tôi kiểm tra Servlet async lifecycle và thread pool propagation.
- [ ] Tôi xác định rõ Java agent, starter hay manual SDK là instrumentation owner.
- [ ] Tôi kiểm tra traces, metrics và logs độc lập.
- [ ] Tôi xác nhận OTLP export đến Collector và không có dữ liệu trùng.
- [ ] Tôi hiểu Java agent không chạy trong native executable.
- [ ] Tôi build và chạy native binary thật trước khi tuyên bố native support.
- [ ] Tôi ghi rõ các tổ hợp framework/version/runtime đã được kiểm chứng.

## Kết luận

Kiểm chứng OpenTelemetry cho Spring Boot phải dựa trên web stack và runtime thực tế. Với Servlet, hãy kiểm tra embedded server, filter/async lifecycle và server/client spans; với WebFlux, hãy kiểm tra Reactor Context qua scheduler switch, completion và cancellation; với native image, hãy build và chạy binary thật bằng instrumentation tương thích AOT vì Java agent JVM không chạy bên trong native executable. Ở mọi cấu hình, cần kiểm tra riêng traces, metrics, logs, propagation và OTLP export đến Collector. Một test pass chỉ chứng minh tổ hợp framework, dependency, instrumentation và runtime đã được chạy trong test đó; hãy ghi rõ ma trận hỗ trợ và dùng nó làm gate trước khi phát hành.
