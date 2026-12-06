# Chi phí khởi động và giới hạn trong môi trường native image

OpenTelemetry Java agent tự động instrument ứng dụng chạy trên JVM bằng cách can thiệp vào quá trình nạp lớp và thay đổi bytecode tại runtime. Cách làm này giúp ứng dụng Java/Spring Boot có traces, metrics và logs mà không phải sửa nhiều mã nghiệp vụ, nhưng agent cũng cần thời gian khởi tạo, bộ nhớ và tài nguyên CPU để nạp instrumentation, theo dõi class và xử lý telemetry.

GraalVM Native Image tạo executable bằng cách phân tích ứng dụng và biên dịch ahead-of-time (AOT). Executable native không chạy trên JVM thông thường, nên không có cơ chế JVM runtime như Java Instrumentation API để nạp OpenTelemetry Java agent bằng tùy chọn -javaagent. Đây là giới hạn kiến trúc quan trọng: có thể chạy Java agent trong ứng dụng Spring Boot trên JVM, nhưng không thể gắn agent đó vào native executable như khi khởi động JVM.

Bài học thuộc module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, chương Java agent. Nội dung phân tích chi phí của agent trong JVM, giới hạn khi chuyển sang native image, phân biệt OpenTelemetry Java agent với GraalVM tracing agent, và các lựa chọn instrument phù hợp cho ứng dụng native.

## 1. Hai mô hình thực thi khác nhau

Trước khi so sánh chi phí, cần phân biệt ứng dụng chạy trên JVM và executable native.

| Đặc điểm | JVM với OpenTelemetry Java agent | GraalVM Native Image |
|---|---|---|
| Cách thực thi | Bytecode chạy trên JVM | Mã được biên dịch AOT thành executable |
| Java agent | Nạp khi khởi động JVM qua -javaagent | Không có JVM runtime để nạp agent theo cách đó |
| Instrumentation | Có thể biến đổi bytecode khi class được nạp | Phần lớn cấu trúc được quyết định trong quá trình build |
| Reflection/class loading | JVM hỗ trợ động rộng rãi | Cần cung cấp reachability metadata cho nhiều khả năng động |
| JIT | Có JIT và warm-up | Không có JIT của HotSpot trong executable native |
| Startup | Có chi phí khởi tạo JVM và agent | Thường khởi động nhanh hơn |
| Tùy biến telemetry runtime | Agent có nhiều cấu hình và extension | Thường cần instrumentation/API/SDK tương thích được tích hợp trước khi build |

~~~mermaid
flowchart TD
    A["Ứng dụng Java"] --> B{"Mô hình chạy"}
    B --> C["JVM"]
    B --> D["Native Image"]
    C --> E["JVM khởi động"]
    E --> F["-javaagent nạp"]
    F --> G["Instrument class tại runtime"]
    G --> H["Ứng dụng + OpenTelemetry SDK"]
    D --> I["Native Image build AOT"]
    I --> J["Executable native"]
    J --> K["Instrumentation đã tích hợp khi build"]
    K --> L["Ứng dụng + SDK tương thích native"]
~~~

Hai mô hình có thể cung cấp telemetry, nhưng cơ chế tích hợp khác nhau. Không nên lấy hướng dẫn triển khai agent trên JVM rồi áp dụng nguyên trạng cho native executable.

## 2. OpenTelemetry Java agent làm gì khi JVM khởi động?

Khi chạy JVM với agent, tùy chọn Java agent được xử lý trước khi gọi main method của ứng dụng. Agent đăng ký instrumentation với JVM, nạp cấu hình và chuẩn bị các module instrument phù hợp.

Ví dụ:

~~~bash
java \
  -javaagent:/opt/otel/opentelemetry-javaagent.jar \
  -Dotel.service.name=orders-api \
  -Dotel.exporter.otlp.endpoint=http://otel-collector:4317 \
  -jar orders-service.jar
~~~

Ở giai đoạn khởi động, agent có thể thực hiện các công việc:

1. Khởi tạo premain và đọc cấu hình.
2. Thiết lập class transformer và các cơ chế instrumentation.
3. Nạp helper classes, instrumentation modules và dependency cần thiết.
4. Đăng ký hook để nhận biết các class phù hợp khi JVM nạp chúng.
5. Khởi tạo hoặc cấu hình OpenTelemetry SDK, propagators, exporters và các thành phần liên quan.
6. Chuẩn bị pipeline export để nhận telemetry khi ứng dụng bắt đầu hoạt động.

Không phải mọi instrumentation đều biến đổi mọi class ngay khi JVM khởi động. Nhiều transformer hoạt động khi class tương ứng được nạp. Vì vậy, chi phí có thể xuất hiện rải rác trong giai đoạn startup và cả khi ứng dụng nhận loại request đầu tiên.

## 3. Các nguồn chi phí của Java agent

Chi phí không chỉ là thời gian chạy lệnh premain. Cần xem xét toàn bộ vòng đời.

### 3.1 Startup và class loading

Agent cần nạp cấu hình, instrumentation module và helper classes. Khi framework hoặc thư viện được nạp, transformer kiểm tra class có khớp instrumentation hay không và có thể tạo bytecode đã được biến đổi.

Tác động phụ thuộc vào:

- Số lượng instrumentation được bật.
- Framework và thư viện ứng dụng sử dụng.
- Số class được nạp trong quá trình startup.
- Số class khớp với instrumentation.
- Phiên bản JVM, agent và dependency.
- Cấu hình exporter, resource detector và propagator.

Ứng dụng Spring Boot có nhiều auto-configuration và thư viện có thể có startup profile khác ứng dụng Java nhỏ. Không có một con số overhead cố định áp dụng cho mọi service.

### 3.2 CPU trong runtime

Khi instrumentation hoạt động, một số lời gọi có thể tạo span, ghi attributes, inject/extract context hoặc ghi metric. Những thao tác này dùng CPU và có thể tăng số allocation.

Ví dụ, một request đi qua HTTP server, Spring MVC, JDBC và HTTP client có thể tạo nhiều span. Số lượng span, attributes, events và log records ảnh hưởng đến chi phí xử lý và export.

### 3.3 Bộ nhớ

Các nguồn tiêu thụ bộ nhớ có thể gồm:

- Class và helper classes được agent nạp.
- Trạng thái instrumentation và metadata.
- Span đang hoạt động cùng attributes/events.
- Batch queues của span/log processors.
- Metric aggregation state và cardinality.
- Export buffers, retry state và các object tạm.

Nếu queue exporter quá lớn hoặc attributes có cardinality cao, bộ nhớ có thể tăng đáng kể. Cần quan sát heap, allocation rate, queue utilization và dropped telemetry.

### 3.4 Network và Collector

Agent gửi telemetry qua exporter. Lượng dữ liệu phụ thuộc vào số span, kích thước attributes, sampling policy, metric collection và logging configuration. Exporter có thể tạo thêm network traffic và CPU cho serialization.

Collector cũng cần tài nguyên để nhận, batch, transform, tail-sample và export. Tối ưu chỉ ở ứng dụng mà không theo dõi Collector có thể chuyển bottleneck sang tầng telemetry.

## 4. Phân biệt startup overhead, warm-up và steady state

Khi đo chi phí, không gộp tất cả thành một chỉ số.

- **Process startup:** thời gian từ khi khởi chạy process đến khi ứng dụng sẵn sàng nhận traffic.
- **First request latency:** độ trễ của các request đầu tiên; có thể bao gồm class loading, lazy initialization và JIT compilation.
- **Warm-up:** giai đoạn JVM tối ưu mã qua JIT và cache được làm nóng.
- **Steady state:** hành vi khi ứng dụng đã ổn định dưới tải đại diện.

Java agent có thể tăng startup và first-request latency do nạp instrumentation. Trong steady state, chi phí phụ thuộc vào số lượng instrumentation thực sự được kích hoạt và mức telemetry được ghi.

Native image thường giảm thời gian startup và không cần JIT warm-up như JVM, nhưng không có nghĩa mọi request native đều nhanh hơn trong mọi workload. Mã native không có các tối ưu JIT thích nghi trong lúc chạy; hiệu năng steady state cần được đo riêng.

### 4.1 Bảng chỉ số nên đo

| Chỉ số | Cách đo | Mục đích |
|---|---|---|
| Startup-to-ready | Thời gian từ process start đến readiness thành công | Đánh giá thời gian sẵn sàng |
| First-request p50/p95 | Gửi request ngay sau readiness | Đo chi phí class loading/lazy initialization |
| Steady-state throughput | Tải ổn định trong khoảng đủ dài | So sánh năng lực xử lý |
| Request p95/p99 | Đo latency dưới cùng profile tải | Phát hiện tail latency |
| CPU usage | CPU time hoặc process CPU | Đánh giá overhead instrumentation |
| RSS và heap | Bộ nhớ process, heap và allocation | Đánh giá footprint |
| GC activity | Pause, frequency và allocation pressure | Nhận diện tác động bộ nhớ |
| Telemetry volume | Số span/record, bytes export, queue drops | Đánh giá chi phí quan sát |
| Collector load | CPU, memory, queue và export errors | Phát hiện bottleneck downstream |

## 5. Thiết kế benchmark công bằng

Một benchmark hữu ích cần so sánh các cấu hình có cùng điều kiện.

Có thể tạo ba nhóm:

1. JVM không có agent.
2. JVM có OpenTelemetry Java agent.
3. Native Image có instrumentation được tích hợp theo cách tương thích native.

Giữ nguyên logic nghiệp vụ, dataset, endpoint, dependency, profile tải và cấu hình môi trường càng nhiều càng tốt. Cần ghi rõ cấu hình telemetry ở nhóm native có thể khác agent JVM, vì vậy kết quả là so sánh giữa hai mô hình triển khai chứ không phải phép đo cô lập một biến duy nhất.

Quy trình:

1. Build artifact và native executable từ cùng source revision.
2. Dùng cùng phiên bản dependency và cấu hình service identity.
3. Chạy mỗi nhóm trên tài nguyên CPU/memory tương đương.
4. Đo startup-to-ready nhiều lần, loại bỏ lần build/cold environment bất thường theo quy tắc đã định.
5. Gửi workload đại diện cho cả first-request và steady-state.
6. Ghi throughput, p50/p95/p99, CPU, RSS, heap/GC và telemetry volume.
7. Lặp lại đủ lần để thấy biến động; báo median và khoảng dao động thay vì chỉ một lần chạy.
8. Kiểm tra dữ liệu telemetry có đầy đủ và tương đương về phạm vi trước khi so sánh.
9. Tăng/giảm instrumentation hoặc sampling từng bước để tìm nguồn chi phí.
10. Lưu lại phiên bản JVM/GraalVM, agent, SDK, Collector và các cờ build.

Không tắt exporter hoặc giảm sampling ở một nhóm mà không ghi rõ. Nếu một cấu hình export ít span hơn, nó có thể nhanh hơn vì thực hiện ít công việc quan sát hơn; so sánh đó không phản ánh overhead của cùng một lượng telemetry.

## 6. Giới hạn của Java agent trong Native Image

OpenTelemetry Java agent dựa trên cơ chế Java agent của JVM và khả năng instrument bytecode khi runtime nạp class. Native Image executable không chạy dưới một JVM thông thường và không cung cấp cùng cơ chế runtime Instrumentation để gắn agent.

Do đó, cách chạy sau dành cho JVM:

~~~bash
java -javaagent:opentelemetry-javaagent.jar -jar app.jar
~~~

không áp dụng cho executable native:

~~~bash
./app-native -javaagent:opentelemetry-javaagent.jar
~~~

Tham số -javaagent là tùy chọn của launcher JVM, không phải tùy chọn của executable native. Không thể bật OpenTelemetry Java agent bằng cách thêm biến môi trường hoặc đặt file JAR cạnh binary native.

### 6.1 Vì sao closed-world analysis ảnh hưởng instrumentation?

Native Image phân tích các thành phần có thể truy cập và biên dịch chúng thành executable. Nhiều khả năng động của JVM như reflection, dynamic class loading, resource lookup và proxy generation cần được biết trước hoặc mô tả bằng metadata.

Java agent runtime thường dựa vào việc quan sát class được nạp và biến đổi bytecode sau khi JVM khởi động. Trong native image, phần lớn mã đã được quyết định trong build process. Không có cùng điểm móc runtime để agent biến đổi các class như khi chạy JVM.

Đây là khác biệt kiến trúc, không phải chỉ là thiếu một dependency. Thêm JAR agent vào classpath native image cũng không tạo ra cơ chế premain/bytecode transformer tương đương.

### 6.2 Không nhầm với GraalVM Native Image tracing agent

GraalVM cung cấp một tracing agent có thể chạy trên ứng dụng JVM để quan sát các truy cập động, ví dụ reflection, resource, JNI hoặc proxy, rồi tạo reachability metadata phục vụ Native Image build.

Ví dụ minh họa:

~~~bash
java \
  -agentlib:native-image-agent=config-output-dir=./native-config \
  -jar app.jar
~~~

Cơ chế này khác OpenTelemetry Java agent:

| Tiêu chí | OpenTelemetry Java agent | GraalVM Native Image tracing agent |
|---|---|---|
| Mục đích | Tự động instrument và xuất telemetry | Ghi nhận truy cập động để tạo metadata cho native build |
| Dữ liệu đầu ra | Traces, metrics, logs qua SDK/exporter | Cấu hình reachability/reflection/resource/proxy |
| Vai trò khi chạy JVM | Thu thập telemetry | Quan sát hành vi để hỗ trợ build |
| Thay thế cho nhau? | Không | Không |

GraalVM tracing agent không tự tạo traces, metrics hoặc logs cho OpenTelemetry. Việc chạy nó cũng không làm cho OpenTelemetry Java agent tương thích với native executable.

## 7. Lựa chọn observability cho ứng dụng native

Native Image vẫn có thể phát telemetry nếu instrumentation và SDK được tích hợp vào ứng dụng trước khi build, với điều kiện các thư viện và exporter cần thiết tương thích với môi trường native đang dùng.

Các hướng tiếp cận:

| Cách tiếp cận | Ưu điểm | Giới hạn/công việc cần làm |
|---|---|---|
| Chạy JVM với OpenTelemetry Java agent | Auto instrumentation rộng, ít sửa mã | Có chi phí JVM/agent; không phải native executable |
| Native Image với OpenTelemetry API/SDK | Chủ động chọn instrumentation và exporter | Cần kiểm tra native compatibility, reachability metadata và code instrumentation |
| Spring Boot + Micrometer Observation/Tracing | Tích hợp với abstraction observability của Spring | Chọn bridge/exporter phù hợp; kiểm tra hỗ trợ native theo phiên bản |
| Logs stdout + Collector filelog/container runtime | Đơn giản, phù hợp log text/JSON | Không tự tạo trace spans; cần correlation fields nếu muốn nối logs |
| Metrics scrape từ endpoint | Collector/Prometheus có thể thu thập metric endpoint | Không thay thế distributed traces |

Không có lựa chọn nào tự động tương đương đầy đủ với mọi instrumentation của Java agent. Phạm vi cần quan sát phải được xác định trước: HTTP server/client, database, messaging, cache, logs, metrics hay business spans.

## 8. Tích hợp OpenTelemetry SDK tường minh trong native executable

Một cách tiếp cận là instrument thủ công những ranh giới nghiệp vụ quan trọng bằng OpenTelemetry API và cấu hình SDK rõ ràng. Điều này tránh phụ thuộc vào runtime bytecode transformation của agent.

Ví dụ khởi tạo tracing provider:

~~~java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.exporter.otlp.trace.OtlpGrpcSpanExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.resources.Resource;
import io.opentelemetry.sdk.trace.SdkTracerProvider;
import io.opentelemetry.sdk.trace.export.BatchSpanProcessor;

Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-api",
        AttributeKey.stringKey("service.version"), "1.4.0"
    ))
);

OtlpGrpcSpanExporter exporter =
    OtlpGrpcSpanExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

SdkTracerProvider tracerProvider =
    SdkTracerProvider.builder()
        .setResource(resource)
        .addSpanProcessor(BatchSpanProcessor.builder(exporter).build())
        .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .build();

Tracer tracer = openTelemetry.getTracer("com.example.orders");
~~~

Đây là ví dụ API/SDK tối thiểu cho traces. Ứng dụng cần cấu hình shutdown đúng lifecycle để flush exporter. Nếu dùng logs và metrics, cấu hình LoggerProvider và MeterProvider tương ứng trong cùng OpenTelemetrySdk.

Với native image, không thể kết luận toàn bộ dependency chain tương thích chỉ từ việc mã Java biên dịch thành công. Cần xác minh exporter, gRPC/HTTP transport, Resource detectors, service loading, reflection và các thư viện phụ thuộc trong chính executable được build.

### 8.1 Ưu tiên cấu hình tường minh khi cần native

Các điểm cần kiểm tra:

- Dùng API/SDK và exporter có phiên bản đồng bộ qua BOM.
- Ưu tiên khởi tạo provider tường minh nếu auto-configuration dựa vào reflection/service loading không được hỗ trợ trong build.
- Xác minh OTLP transport, TLS và DNS hoạt động trong executable native.
- Cung cấp reachability metadata cho reflection, resource hoặc proxy khi thư viện yêu cầu.
- Kiểm tra shutdown hook và flush processor trong vòng đời ứng dụng.
- Kiểm thử trên đúng OS/architecture của image phát hành.
- Không giả định native compatibility từ kết quả chạy test trên JVM.

### 8.2 Reachability metadata

Reachability metadata mô tả những thành phần mà phân tích tĩnh có thể không nhận diện được, như class được truy cập qua reflection, resource được nạp theo tên, proxy hoặc JNI. Một số thư viện cung cấp metadata đi kèm hoặc qua metadata repository; một số trường hợp cần cấu hình bổ sung của ứng dụng.

Nếu thiếu metadata, lỗi có thể chỉ xuất hiện trong native executable, ví dụ:

- Không tìm thấy class hoặc constructor được gọi qua reflection.
- Resource cấu hình không được đóng gói.
- Proxy/interface động không được tạo.
- Service provider không được phát hiện.
- TLS hoặc native transport thiếu thành phần cần thiết.

Không thêm metadata tùy tiện cho toàn bộ classpath. Dùng build output và runtime error để xác định chính xác thành phần cần được giữ lại.

## 9. Spring Boot native và Micrometer

Spring Boot hỗ trợ tạo native executable thông qua GraalVM Native Image và AOT processing. Trong ứng dụng Spring, Micrometer Observation/Tracing có thể là abstraction phù hợp để instrument HTTP, service và các thao tác nghiệp vụ.

Một kiến trúc có thể gồm:

~~~mermaid
flowchart TD
    A["Spring Boot application"] --> B["Micrometer Observation / Tracing"]
    B --> C["OpenTelemetry bridge / exporter"]
    C --> D["OpenTelemetry Collector"]
    D --> E["Trace / metric backend"]
    A --> F["Structured logs"]
    F --> D
~~~

Cần chọn phiên bản Spring Boot, Micrometer, bridge và exporter có hỗ trợ native theo ma trận tương thích của chúng. Không mặc định rằng tất cả auto-configuration hoặc third-party instrumentation đều có thể chạy native chỉ vì Spring Boot app đã build thành công.

### 9.1 Phân biệt auto-configuration với Java agent

Auto-configuration của Spring hoặc Micrometer chạy trong ứng dụng và cấu hình bean/SDK theo cơ chế framework. Java agent can thiệp vào JVM từ bên ngoài ứng dụng và instrument bytecode. Hai cách này có phạm vi, lifecycle và giới hạn khác nhau.

Native image có thể chạy một số auto-configuration đã được AOT xử lý, nhưng không có nghĩa Java agent runtime cũng hoạt động. Khi chọn Spring integration, kiểm tra riêng:

- Bean được tạo trong AOT processing.
- Reflection và resource metadata.
- Exporter transport.
- Instrumentation cho từng thư viện.
- Trace context propagation qua executor và messaging.
- Shutdown/flush.

### 9.2 Giữ trace context qua async

Khi tự instrument ứng dụng native, cần giữ propagation qua các ranh giới async. Thread-local Context không tự động truyền qua mọi executor hoặc callback. Dùng context propagation mechanism của thư viện/framework hoặc wrap task theo OpenTelemetry Context API, và kiểm tra trên native executable.

Việc dùng SDK tường minh không tự động instrument mọi thư viện. Các span cho business operation và những ranh giới cần thiết phải được tạo bởi API hoặc instrumentation đã được tích hợp.

## 10. Các giới hạn khác khi chuyển sang Native Image

Ngoài Java agent runtime, còn các giới hạn cần đánh giá:

### 10.1 Dynamic instrumentation và extension

Các extension dựa vào transformer hoặc class loading runtime có thể không hoạt động trong native image. Cần xác định extension có cung cấp instrumentation tương thích native hay chỉ hỗ trợ JVM.

### 10.2 ServiceLoader và reflection

Một số thành phần exporter, detector hoặc propagator được phát hiện qua ServiceLoader. Native build có thể cần metadata hoặc cấu hình build để đóng gói service descriptors và implementation được dùng.

### 10.3 Resource detection

Resource detector có thể đọc environment, system properties, file hoặc metadata từ runtime platform. Native executable vẫn có thể đọc một số nguồn này, nhưng detector cụ thể cần được kiểm thử. Không phải detector nào cũng hoạt động giống nhau trong container, Kubernetes hoặc môi trường serverless.

### 10.4 Native transport và TLS

OTLP exporter có thể phụ thuộc HTTP/gRPC transport, DNS, certificate store và native libraries. Cần kiểm tra kết nối đến Collector trong đúng runtime image, đặc biệt khi dùng distroless hoặc image tối giản.

### 10.5 Sampling và export queue

Head sampling và batch processor vẫn có thể được dùng nếu SDK/exporter tương thích. Tuy nhiên, tài nguyên process native và đặc điểm workload có thể khác JVM. Đo queue capacity, export timeout, dropped spans và shutdown flush trên executable thực tế.

### 10.6 Không có JIT warm-up

Native executable không có JIT compilation như HotSpot. Điều này có thể cải thiện thời gian sẵn sàng, nhưng hiệu năng steady state phụ thuộc chất lượng AOT compilation, profile, compiler options và workload. Không suy ra rằng overhead của instrumentation bằng 0 chỉ vì startup nhanh.

## 11. Chiến lược giảm chi phí Java agent trên JVM

Nếu vẫn chọn JVM vì cần auto instrumentation rộng, có thể tối ưu theo từng lớp:

1. Bắt đầu với tập instrumentation cần thiết cho framework và thư viện đang dùng.
2. Tắt instrumentation không liên quan đến ứng dụng.
3. Dùng sampling phù hợp để kiểm soát số trace export.
4. Giới hạn số lượng và kích thước span attributes/events.
5. Tránh ghi payload lớn hoặc dữ liệu có cardinality cao.
6. Chọn batch processor và exporter timeout phù hợp.
7. Theo dõi queue drops và export failures.
8. Dùng Resource detectors cần thiết thay vì bật mọi detector.
9. So sánh overhead trước/sau từng thay đổi.
10. Cập nhật agent có kiểm soát và benchmark lại khi đổi phiên bản.

Tắt instrumentation không cần thiết có thể giảm class transformation, số span và dữ liệu export. Tuy nhiên, nếu tắt instrumentation ở một ranh giới quan trọng, trace có thể mất các span client/server hoặc database mà người vận hành cần để chẩn đoán.

## 12. Chọn JVM agent hay Native Image?

| Tiêu chí quyết định | Nghiêng về JVM + agent | Nghiêng về Native Image + SDK |
|---|---|---|
| Cần auto instrumentation rộng | Có | Cần kiểm tra từng integration hoặc instrument thủ công |
| Startup rất ngắn là ưu tiên | Phụ thuộc workload | Thường có lợi thế |
| Muốn thay đổi instrumentation runtime | Linh hoạt hơn | Cần build lại nếu thay đổi mã/tích hợp |
| Có nhiều thư viện động | JVM thường thuận lợi hơn | Cần đánh giá reachability metadata |
| Muốn giảm phụ thuộc JVM runtime | Không | Có |
| Đội ngũ chấp nhận manual instrumentation | Không bắt buộc | Thường cần nhiều chủ động hơn |
| Native compatibility của exporter | Không áp dụng theo cùng cách | Phải xác minh từng dependency |

Không chọn native image chỉ vì startup benchmark của ứng dụng rỗng nhanh hơn. Cần đo cùng workload và bao gồm chi phí instrumentation, exporter, Collector, bộ nhớ và độ đầy đủ của telemetry.

## 13. Checklist trước khi phát hành native executable

### Build và dependency

- Xác nhận Java agent không được dùng làm runtime agent cho executable native.
- Chọn OpenTelemetry API/SDK/exporter có native compatibility phù hợp.
- Đồng bộ phiên bản bằng BOM.
- Kiểm tra reachability metadata cho reflection, resource, proxy và service loading.
- Build đúng OS và architecture của môi trường phát hành.

### Telemetry

- Xác nhận Resource có service.name, service.version và environment phù hợp.
- Kiểm tra traces, metrics và logs đến Collector.
- Kiểm tra OTLP gRPC/HTTP, TLS và authentication.
- Kiểm tra sampling và batch processor.
- Kiểm tra trace context qua HTTP, messaging và async execution.
- Xác minh log correlation và metric aggregation.

### Hiệu năng và vận hành

- Đo startup-to-ready và first-request latency.
- Đo steady-state throughput và p95/p99.
- Theo dõi RSS, CPU, export queue và dropped telemetry.
- Kiểm tra shutdown flush.
- So sánh cùng workload với JVM baseline.
- Có rollback về JVM deployment nếu một integration chưa tương thích native.

## 14. Các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Executable native không nhận -javaagent | Đây là tùy chọn của JVM launcher | Tích hợp SDK/instrumentation vào app trước khi build native |
| Thêm JAR agent vào image nhưng không có telemetry | Native executable không chạy premain như JVM | Dùng JVM mode hoặc native-compatible instrumentation |
| Native build báo thiếu reflection metadata | Dependency dùng reflection/dynamic access | Thêm reachability metadata cần thiết và build lại |
| SDK khởi tạo được trên JVM nhưng lỗi trong native | Một dependency chưa tương thích native | Thu hẹp dependency và kiểm thử native executable |
| Collector không nhận spans | Exporter transport, endpoint, TLS hoặc network lỗi | Kiểm tra OTLP receiver và exporter trong runtime image |
| Logs có nhưng không có trace context | Context không được truyền qua execution boundary | Kiểm tra instrumentation và propagation trong async flow |
| Native image nhanh lúc startup nhưng chậm dưới tải | AOT code/workload khác JVM steady state | Benchmark runtime và profile workload thực |
| Telemetry bị drop | Queue, memory hoặc export throughput không đủ | Điều chỉnh batch, queue và sampling sau khi đo |

## 15. Quy trình ra quyết định và triển khai

Khi đánh giá Java agent cho một service có khả năng chuyển sang native image:

1. Xác định yêu cầu auto instrumentation và các thư viện cần instrument.
2. Benchmark JVM baseline không agent.
3. Benchmark JVM có agent với tập instrumentation dự kiến.
4. Đo startup, first request, steady state, CPU, memory và telemetry volume.
5. Nếu cần native image, xây dựng executable không gắn runtime Java agent.
6. Chọn OTel API/SDK hoặc Spring/Micrometer integration có native compatibility.
7. Bổ sung reachability metadata theo lỗi/build analysis thực tế.
8. Kiểm tra traces, metrics, logs và propagation trên native executable.
9. Đo lại cùng workload và xác minh telemetry không bị thiếu so với mục tiêu.
10. Chọn mô hình triển khai theo tổng chi phí vận hành và khả năng chẩn đoán.

OpenTelemetry Java agent đem lại auto instrumentation tiện lợi trên JVM nhưng có chi phí khởi động, bộ nhớ và xử lý telemetry. GraalVM Native Image thay đổi mô hình thực thi nên không thể nạp Java agent runtime theo cách thông thường. Nếu cần native executable, hãy tích hợp OpenTelemetry API/SDK hoặc framework instrumentation tương thích trước khi build, kiểm tra reachability metadata và đo hiệu năng cùng độ đầy đủ của telemetry. GraalVM tracing agent chỉ hỗ trợ thu thập metadata cho native build, không thay thế OpenTelemetry Java agent.
