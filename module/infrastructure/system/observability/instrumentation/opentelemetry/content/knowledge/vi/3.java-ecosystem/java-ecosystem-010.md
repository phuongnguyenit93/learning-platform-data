# Quan hệ giữa OTel, Micrometer và Spring Observation

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt vai trò của OpenTelemetry, Micrometer và Spring Observation trong ứng dụng Java/Spring Boot.
- Giải thích cách một Observation có thể tạo metrics và traces thông qua các handler.
- Hiểu vai trò của Micrometer Tracing bridge khi dùng OpenTelemetry làm tracing implementation.
- Thiết kế đường xuất riêng cho traces, metrics và logs; tránh giả định cả ba tín hiệu luôn đi qua cùng một SDK hoặc exporter.
- Cấu hình instrumentation, context propagation, cardinality và kiểm thử để tránh dữ liệu trùng hoặc thiếu ngữ cảnh.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, từ thiết kế spans và propagation đến sampling, semantic conventions và xuất telemetry qua Collector.

Trong hệ sinh thái Spring, ứng dụng có thể dùng Spring Observation để mô tả một thao tác cần quan sát, Micrometer để ghi metrics và tracing, rồi dùng bridge để kết nối tracing với OpenTelemetry. Cùng lúc, Java agent của OpenTelemetry cũng có thể instrument HTTP, JDBC hoặc messaging. Nếu không hiểu ranh giới của từng lớp, nhóm dễ tạo hai span cho một lời gọi, xuất metrics trùng hoặc nghĩ rằng bật tracing bridge sẽ tự động chuyển mọi log sang OpenTelemetry.

## 1. Ba thành phần giải quyết ba lớp vấn đề

OpenTelemetry, Micrometer và Spring Observation liên quan chặt chẽ nhưng không phải ba tên gọi cho cùng một thư viện.

| Thành phần | Vai trò chính | Câu hỏi mà thành phần trả lời |
|---|---|---|
| Spring Observation | Abstraction trong hệ sinh thái Spring để mô tả một hoạt động cần quan sát và cung cấp ngữ cảnh cho các handler. | “Hoạt động nào đang diễn ra, có ngữ cảnh gì và khi nào nó bắt đầu/kết thúc?” |
| Micrometer | Facade/metrics instrumentation và tracing abstraction cho ứng dụng Java; cung cấp registry, instrument và tích hợp với nhiều hệ thống. | “Làm sao ghi và xuất phép đo hoặc tracing theo một API phù hợp với ứng dụng?” |
| OpenTelemetry (OTel) | Chuẩn mở cho telemetry, gồm data model, API/SDK, context propagation, semantic conventions và OTLP. | “Dữ liệu telemetry có cấu trúc và ngữ nghĩa nào, được truyền và xử lý ra sao?” |

Spring Observation được xây dựng trên hệ sinh thái Micrometer. Observation có thể được nhiều handler xử lý: một handler ghi metric, một handler tạo span, handler khác có thể bổ sung hành vi theo nhu cầu. Micrometer Tracing cung cấp abstraction tracing; bridge như `micrometer-tracing-bridge-otel` kết nối abstraction đó với OpenTelemetry.

OpenTelemetry có thể được dùng trực tiếp qua API/SDK, hoặc được dùng bên dưới một abstraction như Micrometer Tracing. Việc dùng Spring Observation không làm OpenTelemetry biến mất; nó tạo một lớp tích hợp phù hợp với ứng dụng Spring.

## 2. Observation: điểm bắt đầu ở cấp ứng dụng Spring

### 2.1. Observation mô tả một thao tác

Một Observation đại diện cho một hoạt động có ý nghĩa cần theo dõi. Hoạt động đó có thể là nhận HTTP request, gọi một dependency, xử lý message hoặc thực hiện nghiệp vụ như tạo đơn hàng.

Observation có tên, context và lifecycle. Tùy thao tác, context có thể chứa tên thao tác, thông tin đầu vào đã được chọn lọc, kết quả, exception và các key-value phục vụ metrics hoặc tracing. Observation thường đi qua các trạng thái như tạo, bắt đầu, kết thúc; có thể ghi nhận lỗi và sự kiện trong quá trình chạy.

Điểm quan trọng là mã nghiệp vụ có thể tạo Observation mà không phải tự tạo một timer và một span riêng. Các handler được đăng ký trong `ObservationRegistry` quyết định dữ liệu nào được tạo từ Observation đó.

### 2.2. ObservationRegistry và handlers

`ObservationRegistry` là nơi điều phối Observation và các handler đã đăng ký. Một handler nhận các callback trong lifecycle và chuyển ngữ cảnh thành một loại dữ liệu hoặc hành vi cụ thể.

Các vai trò thường gặp:

- **Meter observation handler:** tạo hoặc cập nhật meter, thường là timer hoặc các phép đo liên quan đến thời gian và số lần thực hiện.
- **Tracing observation handler:** dùng Micrometer Tracing để tạo span và cập nhật trạng thái span.
- **Observation convention:** chuẩn hóa tên Observation và các key-value được dùng cho một loại thao tác.
- **Observation filter:** bổ sung hoặc điều chỉnh context khi Observation được xử lý.
- **Observation predicate:** quyết định Observation nào được phép tạo, dựa trên chính sách của ứng dụng.

Một Observation có thể được xử lý bởi nhiều handler. Nhờ đó, một thao tác có thể vừa tạo timer vừa tạo span. Các handler được cấu hình bởi framework hoặc ứng dụng; nếu không có handler phù hợp thì Observation không tự động trở thành dữ liệu gửi đến backend.

### 2.3. Ví dụ tạo Observation nghiệp vụ

Ví dụ sau mô tả thao tác tạo đơn hàng:

```java
public Order createOrder(String channel, String orderId, OrderRequest request) {
    return Observation.createNotStarted("order.create", observationRegistry)
        .lowCardinalityKeyValue("order.channel", channel)
        .highCardinalityKeyValue("order.id", orderId)
        .observe(() -> orderRepository.save(map(request)));
}
```

Ví dụ giả định `observationRegistry` đã được inject vào service. Observation được đặt tên ổn định là `order.create`; `order.channel` là low-cardinality key nếu tập giá trị kênh hữu hạn. `order.id` là high-cardinality key, chỉ nên ghi khi thật sự cần cho trace hoặc chẩn đoán và phải được kiểm soát về quyền truy cập, retention và dữ liệu nhạy cảm.

Không phải mọi high-cardinality key đều tự động trở thành metric tag. Tuy nhiên, quy ước nên rõ ràng để tránh một handler hoặc convention đưa giá trị thay đổi liên tục vào metrics. Metrics cần tập dimensions giới hạn; trace có thể mang thêm chi tiết có chọn lọc.

## 3. Micrometer Metrics và Micrometer Tracing

### 3.1. Micrometer Metrics

Micrometer cung cấp các loại meter quen thuộc như counter, timer, gauge, distribution summary và các instrument quan sát được. Các meter được đăng ký vào `MeterRegistry`. Registry cụ thể quyết định cách ghi nhận và xuất dữ liệu đến hệ thống đích.

Trong Spring Boot, Actuator và Micrometer thường cung cấp các metric cho JVM, HTTP server, connection pool và một số thành phần framework. Spring Observation có thể kết nối với Micrometer để tạo timer và tags cho các thao tác được instrument.

Một số khái niệm cần phân biệt:

- **Meter:** phép đo được đăng ký, ví dụ số request hoặc thời gian xử lý.
- **MeterRegistry:** nơi quản lý meter và kết nối với registry/exporter cụ thể.
- **Tag:** chiều phân loại của metric. Tập giá trị nên hữu hạn và có ý nghĩa.
- **Timer:** ghi số lần và thời gian thực hiện; có thể cung cấp phân bố tùy cấu hình registry.
- **Counter:** ghi giá trị tăng dần, ví dụ số thao tác thành công.

Micrometer Metrics có thể xuất đến nhiều backend tùy registry được dùng. Khi cần OTLP, hãy chọn registry hoặc đường tích hợp OTLP tương thích với phiên bản Spring Boot/Micrometer. Không nên mặc định mọi metric của Micrometer đều tự động đi qua OpenTelemetry SDK metrics exporter.

### 3.2. Micrometer Tracing

Micrometer Tracing cung cấp abstraction tracing để ứng dụng hoặc framework tạo span, lấy current span, truyền context và tương tác với tracer mà không phải gắn chặt với một tracing implementation cụ thể.

Một bridge triển khai abstraction này bằng thư viện tracing bên dưới. Các lựa chọn phổ biến trong hệ sinh thái Micrometer gồm bridge đến Brave hoặc OpenTelemetry. Khi chọn `micrometer-tracing-bridge-otel`, Micrometer Tracing sử dụng OpenTelemetry làm tracing implementation.

Bridge không đồng nghĩa với toàn bộ OpenTelemetry SDK và mọi signal đều đã được cấu hình. Cần phân biệt:

- Micrometer Tracing bridge kết nối API tracing của Micrometer với OpenTelemetry.
- OpenTelemetry SDK và exporter chịu trách nhiệm xử lý/xuất traces theo cấu hình của hệ thống tích hợp.
- Micrometer MeterRegistry quản lý metrics và có đường xuất riêng.
- Logging framework tiếp tục quản lý log record; tracing integration có thể bổ sung trace/span ID vào MDC.

### 3.3. OpenTelemetry trực tiếp và qua Micrometer

Có hai kiểu tích hợp thường gặp:

1. **Spring Observation/Micrometer làm lớp instrumentation:** mã ứng dụng tạo Observation hoặc dùng instrumentation Spring có sẵn; handler tạo metrics và tracing; Micrometer Tracing bridge kết nối spans với OpenTelemetry.
2. **OpenTelemetry API trực tiếp:** mã ứng dụng lấy `Tracer`, `Meter` hoặc API tương ứng để tạo telemetry; SDK quản lý xử lý và export.

Hai cách có thể cùng tồn tại nếu ranh giới được phân chia rõ. Ví dụ, dùng Observation cho HTTP và nghiệp vụ theo quy ước Spring, nhưng dùng OpenTelemetry API trực tiếp cho một thư viện độc lập hoặc trường hợp cần tính năng chưa được abstraction cung cấp. Tránh instrument cùng một thao tác bằng cả Observation và custom span nếu không chủ ý tạo quan hệ cha-con riêng.

## 4. Luồng dữ liệu trong ứng dụng Spring Boot

Một kiến trúc điển hình có thể diễn giải như sau:

```mermaid
flowchart TD
    APP[Spring Boot application]
    OBS[Spring Observation]
    REG[ObservationRegistry]
    MH[Micrometer meter handler]
    TH[Micrometer tracing handler]
    MET[MeterRegistry]
    BRIDGE[Micrometer Tracing bridge for OTel]
    OSDK[OpenTelemetry tracing SDK]
    OTLP[OTLP exporter]
    COL[OpenTelemetry Collector]
    BACKEND[Telemetry backend]
    LOG[Logging framework / MDC]
    APP --> OBS
    OBS --> REG
    REG --> MH
    REG --> TH
    MH --> MET
    TH --> BRIDGE
    BRIDGE --> OSDK
    OSDK --> OTLP
    OTLP --> COL
    COL --> BACKEND
    APP --> LOG
    TH -. trace context .-> LOG
```

Sơ đồ cho thấy Observation có thể tạo hai luồng dữ liệu: metrics qua MeterRegistry và traces qua Micrometer Tracing bridge. Log vẫn do logging framework quản lý; tracing integration có thể thêm trace context để log liên kết với span. Đường xuất metrics phụ thuộc registry được cấu hình. Đường traces phụ thuộc bridge, SDK và exporter.

Collector thường nhận OTLP, áp dụng processor và chuyển dữ liệu đến backend. Nếu metrics đang được xuất qua một registry khác, cần cấu hình thêm receiver/exporter phù hợp hoặc chuyển sang một đường OTLP thống nhất theo kiến trúc đã chọn.

## 5. Tích hợp với Spring Boot

### 5.1. Auto-configuration

Spring Boot có thể tự cấu hình nhiều phần của observability dựa trên các dependency có mặt trong classpath và cấu hình ứng dụng. Actuator cung cấp endpoint và hạ tầng quan sát; Micrometer cung cấp metrics; Spring Observation kết nối instrumentation của Spring với handlers; Micrometer Tracing có thể cung cấp tracing abstraction và bridge.

Khi thêm dependency, cần hiểu dependency đó kích hoạt phần nào. Ví dụ, thêm bridge OpenTelemetry nhằm cung cấp tracing implementation cho Micrometer Tracing. Thêm OTLP exporter hỗ trợ đường xuất traces. Một registry metrics OTLP, nếu được chọn và hỗ trợ trong bộ phiên bản đang dùng, đảm nhiệm xuất metrics theo đường của Micrometer.

Không nên chỉ kiểm tra ứng dụng khởi động thành công. Cần kiểm tra thực tế có Observation được tạo, có span/metric xuất hiện, resource đúng và Collector nhận dữ liệu.

### 5.2. Dependency minh họa

Ví dụ Gradle dưới đây mô tả các nhóm dependency thường gặp; phiên bản nên được quản lý bởi Spring Boot dependency management/BOM tương thích:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")

    // Micrometer Tracing dùng OpenTelemetry làm tracing implementation
    implementation("io.micrometer:micrometer-tracing-bridge-otel")

    // OTLP exporter cho OpenTelemetry tracing
    runtimeOnly("io.opentelemetry:opentelemetry-exporter-otlp")
}
```

Đây là nhóm dependency minh họa cho đường tracing. Metrics cần một `MeterRegistry` phù hợp với backend mong muốn; nếu dùng OTLP metrics qua Micrometer, bổ sung registry tương ứng theo tài liệu phiên bản đang dùng. Logging correlation cũng cần cấu hình logging/MDC phù hợp. Không thêm đồng thời nhiều registry hoặc exporter chỉ vì chúng cùng hỗ trợ OTLP.

### 5.3. Cấu hình service và export

Các cấu hình service identity và endpoint nên được cung cấp theo môi trường, thường qua biến môi trường hoặc cấu hình triển khai. Với OpenTelemetry, các giá trị như service name, resource attributes, OTLP endpoint, protocol và TLS phải nhất quán với Collector.

Ví dụ các biến thường gặp khi đường tracing dùng OpenTelemetry:

```bash
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=service.namespace=commerce,deployment.environment.name=staging
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
OTEL_EXPORTER_OTLP_PROTOCOL=grpc
```

Tên biến và cách bridge đọc cấu hình phụ thuộc phiên bản Micrometer Tracing bridge, OpenTelemetry SDK, Spring Boot và cách ứng dụng khởi tạo SDK. Hãy xác nhận cấu hình được tiêu thụ bởi đúng thành phần. Endpoint nội bộ không mã hóa chỉ phù hợp môi trường thử nghiệm được kiểm soát; production cần TLS, xác thực, quản lý secret và network policy.

## 6. Convention, tên metric và semantic conventions

### 6.1. ObservationConvention

ObservationConvention chuẩn hóa tên và các key-value của Observation cho một loại thao tác. Ví dụ, convention cho HTTP server có thể chọn tên observation và các thuộc tính HTTP cần thiết. Convention cho nghiệp vụ có thể định nghĩa tên `order.create` cùng các key-value ổn định.

Convention giúp các dịch vụ cùng loại tạo dữ liệu nhất quán. Nếu mỗi nhóm tự đặt tên metric và span, dashboard và truy vấn dùng chung sẽ khó duy trì. Hãy xác định convention cho các thao tác nghiệp vụ quan trọng và giữ tên ổn định qua các phiên bản.

### 6.2. Low-cardinality và high-cardinality key-values

Micrometer Observation phân biệt low-cardinality và high-cardinality key-value. Sự phân biệt này giúp handler quyết định dữ liệu nào phù hợp cho metrics và dữ liệu nào chỉ nên có ở tracing hoặc ngữ cảnh chi tiết.

| Loại | Ví dụ | Hướng sử dụng |
|---|---|---|
| Low-cardinality | HTTP method, route template, status class, order channel từ tập hữu hạn | Có thể dùng làm metric tags và span attributes nếu phù hợp. |
| High-cardinality | Request ID, order ID, user ID, URL chứa mã động | Không đưa vào metric tags; chỉ cân nhắc cho trace/log có kiểm soát. |

Ví dụ, route `/orders/{id}` có thể là dimension hữu hạn; `/orders/983721` tạo giá trị khác nhau theo từng đơn hàng. Nên chuẩn hóa route trước khi đưa vào metrics.

### 6.3. Mapping sang semantic conventions của OpenTelemetry

Micrometer và Spring có naming convention riêng cho meter/Observation; OpenTelemetry có semantic conventions cho span attributes, metrics và resource. Không nên giả định tên metric Micrometer và tên metric OTel luôn giống nhau hoặc được ánh xạ một-một.

Khi bridge hoặc instrumentation chuyển dữ liệu, cần kiểm tra mapping thực tế của phiên bản đang dùng. Với telemetry được tạo trực tiếp qua OTel API, ưu tiên semantic conventions tương ứng. Với Observation của Spring, sử dụng convention và tags do framework cung cấp hoặc tùy chỉnh theo hướng dẫn của phiên bản. Khi đổi bridge hoặc nâng cấp, cần kiểm tra dashboard, alert và truy vấn vì tên hoặc thuộc tính có thể thay đổi.

## 7. Context propagation và liên kết logs

### 7.1. Context qua HTTP và messaging

Micrometer Tracing cung cấp abstraction cho tracer và propagator. Khi dùng bridge OpenTelemetry, context tracing có thể được truyền bằng cơ chế propagation của OpenTelemetry, thường dùng W3C Trace Context cho HTTP. Ở phía gửi, context được inject vào carrier; phía nhận extract context để tiếp tục trace.

Với messaging, cần xác định cách truyền context qua message headers và mô hình quan hệ span phù hợp. Một consumer có thể xử lý message sau một khoảng thời gian dài; trong trường hợp batch hoặc nhiều message đầu vào, span links có thể mô tả quan hệ tốt hơn một parent duy nhất.

### 7.2. Context trong tác vụ bất đồng bộ

Khi tác vụ chuyển thread hoặc chạy trong executor, context hiện hành có thể không tự truyền nếu framework/instrumentation chưa hỗ trợ. Hãy kiểm tra propagation của executor, `@Async`, scheduler, reactive pipeline và callback mà ứng dụng dùng. Nếu cần, capture context tại thời điểm submit và khôi phục trong tác vụ theo API phù hợp.

Không tạo span mới ở worker mà không giữ quan hệ với context ban đầu. Nếu context bị mất, trace sẽ bị chia đoạn và người vận hành không thể nhìn thấy toàn bộ đường đi của request.

### 7.3. Trace ID trong logs

Micrometer Tracing và logging integration có thể đưa trace ID/span ID vào MDC. Logging framework sau đó có thể đưa các trường này vào log pattern hoặc structured log. Đây là cơ chế tương quan log với trace; nó không tự động có nghĩa log đã được chuyển thành OpenTelemetry Log Record hoặc xuất qua OTLP.

Hãy kiểm tra log thực tế có trace ID/span ID khi đang trong span, và các trường đó được xóa/khôi phục đúng khi thread được tái sử dụng. Tránh ghi token, mật khẩu, nội dung request nhạy cảm hoặc định danh cá nhân vào MDC và log.

## 8. Tránh instrumentation trùng lặp

Một ứng dụng Spring Boot có thể đồng thời bật Spring Observation, Micrometer Tracing, OpenTelemetry Java agent và instrumentation thủ công. Nếu nhiều cơ chế cùng instrument một ranh giới, dữ liệu có thể bị trùng.

Các trường hợp cần chú ý:

- Spring MVC tạo Observation cho HTTP server, trong khi Java agent cũng instrument servlet container và tạo server span.
- Micrometer Tracing tạo client span cho HTTP client, trong khi agent instrument cùng client library.
- Observation handler tạo timer, trong khi một instrumentation khác cũng xuất metric tương đương.
- Micrometer Tracing bridge và custom OTel API cùng tạo span cho một thao tác nghiệp vụ mà không phân cấp rõ.
- Một log record được gửi qua appender OTLP đồng thời được thu gom từ stdout.

Để xử lý, lập bảng xác định instrumentation owner cho từng ranh giới: HTTP server, HTTP client, database, messaging và nghiệp vụ. Chọn một cơ chế chính cho mỗi thao tác. Nếu cần kết hợp, hãy xác định quan hệ parent/child mong muốn và kiểm tra trace thực tế. Tắt instrumentation dư thừa theo cấu hình agent hoặc framework có hỗ trợ, thay vì xóa tùy tiện các span hữu ích.

## 9. Sampling, tài nguyên và chi phí

Sampling của traces thường được cấu hình ở tracing SDK hoặc thành phần quản lý tracing. Khi dùng Micrometer Tracing bridge với OpenTelemetry, cần xác định nơi sampler được cấu hình và xác nhận bridge/SDK thực sự nhận cấu hình đó. Không cho rằng cấu hình sampling của một thành phần tự động áp dụng cho tất cả SDK nếu ứng dụng có nhiều tracing implementation.

Metrics cần quản lý cardinality, số meter, số tag combinations và chu kỳ xuất. Logs cần quản lý volume, retention, redaction và quyền truy cập. Collector có thể batch, lọc, giới hạn bộ nhớ hoặc định tuyến dữ liệu, nhưng không thay thế việc kiểm soát ngay tại ứng dụng.

Resource attributes nên mô tả dịch vụ và môi trường một cách ổn định: `service.name`, `service.namespace`, `service.version`, `deployment.environment.name`. Tránh gắn request ID hoặc user ID vào resource; các giá trị đó thuộc phạm vi request và có cardinality cao.

## 10. Kiểm thử tích hợp Observation, Micrometer và OpenTelemetry

Kiểm thử cần xác minh từng đường dữ liệu riêng và quan hệ giữa chúng.

### 10.1. Kiểm thử Observation

Tạo `ObservationRegistry` kiểm thử và đăng ký handler phù hợp để xác nhận Observation được bắt đầu, kết thúc và ghi nhận lỗi. Với Observation nghiệp vụ, kiểm tra tên, low-cardinality key-values và high-cardinality key-values. Xác nhận Observation không được tạo khi predicate chủ động loại bỏ thao tác.

### 10.2. Kiểm thử metrics

Dùng registry phù hợp cho test để xác nhận meter được tạo với tên, đơn vị và tags mong muốn. Kiểm tra tag không chứa ID riêng lẻ hoặc giá trị động. Xác minh một thao tác chỉ làm tăng phép đo một lần, tránh metric bị ghi từ hai instrumentation owner.

### 10.3. Kiểm thử traces

Với Micrometer Tracing bridge OpenTelemetry, kiểm tra span được tạo từ Observation và được export đến exporter/Collector. Xác minh trace ID, parent span, span name, kind, status và attributes. Gửi một request qua ít nhất hai dịch vụ để kiểm tra propagation.

### 10.4. Kiểm thử logs

Phát log trong một span đang hoạt động và kiểm tra trace ID/span ID xuất hiện trong structured log hoặc MDC pattern theo thiết kế. Nếu log được gửi qua OTLP, kiểm tra log record trong pipeline riêng. Xác nhận không có bản ghi trùng do đồng thời thu gom stdout và appender.

### 10.5. Kiểm thử khi bật Java agent

Chạy integration test với đúng Java agent và phiên bản framework dự kiến triển khai. So sánh trace trước/sau khi bật agent để phát hiện span trùng ở HTTP, JDBC hoặc messaging. Kiểm tra metric count và log correlation khi bật đồng thời Observation và agent.

## 11. Ví dụ kiến trúc và quy trình lựa chọn

Giả sử `orders-service` là ứng dụng Spring Boot đã dùng Actuator. Nhóm muốn có metrics HTTP/JVM, traces xuyên dịch vụ, span nghiệp vụ cho thao tác tạo đơn hàng và logs có trace ID.

Một cách phân công trách nhiệm có thể là:

| Nhu cầu | Thành phần đảm nhiệm | Kiểm tra |
|---|---|---|
| HTTP Observation và metric timer | Spring Observation + Micrometer MeterRegistry | Tên meter, tags, số lượng chuỗi thời gian. |
| Tracing từ Observation | Micrometer Tracing + OpenTelemetry bridge | Span có đúng parent, attributes và status. |
| Span nghiệp vụ | Spring Observation hoặc OTel API, chọn theo convention của nhóm | Không tạo span trùng; tên ổn định và context đúng. |
| Export traces | OpenTelemetry SDK/exporter qua bridge đến Collector | OTLP, TLS, retry, batch và lỗi export. |
| Export metrics | Registry được chọn, ví dụ registry hỗ trợ OTLP hoặc backend metrics riêng | Xác nhận chỉ có một đường export chính. |
| Logs có trace ID | Logging framework + MDC integration | Trace ID/span ID có mặt và không rò rỉ giữa request. |

Quy trình triển khai:

1. Kiểm kê dependency và instrumentation hiện tại, gồm Actuator, Micrometer, tracing bridge, Java agent và logging integration.
2. Chọn Observation làm abstraction mặc định cho các thao tác Spring và nghiệp vụ phù hợp.
3. Chọn tracing bridge OpenTelemetry; xác định nơi cấu hình SDK, sampler, exporter và resource.
4. Chọn registry metrics và đường export; kiểm tra xem metrics có thực sự đi qua OTel SDK hay qua Micrometer registry.
5. Xác định cách tạo logs, cách gắn trace context và cách xuất log record nếu cần OTLP Logs.
6. Tắt hoặc điều chỉnh instrumentation bị trùng ở agent hoặc framework.
7. Chạy integration test qua HTTP, database và messaging; đối chiếu traces, metrics và logs trong backend.
8. Thiết lập sampling, cardinality budget, redaction, TLS, retention và cảnh báo cho Collector/exporter.

## 12. Những nhầm lẫn thường gặp

- **Spring Observation là OpenTelemetry API.** Observation là abstraction của Spring/Micrometer; bridge và handler mới kết nối nó với tracing implementation hoặc metrics registry.
- **Micrometer và OpenTelemetry cạnh tranh để làm cùng một việc.** Micrometer cung cấp abstraction/registry phù hợp Java; OpenTelemetry cung cấp chuẩn và implementation telemetry có thể được dùng bên dưới.
- **Thêm `micrometer-tracing-bridge-otel` là mọi metrics tự động thành OTel metrics.** Bridge này kết nối tracing; metrics vẫn cần MeterRegistry và đường export tương ứng.
- **Có trace ID trong log nghĩa là log đã được xuất bằng OTLP.** MDC correlation chỉ thêm ngữ cảnh vào log; đường xuất log là một cấu hình riêng.
- **Một Observation luôn chỉ tạo một loại dữ liệu.** Nhiều handler có thể tạo metrics và traces từ cùng Observation.
- **Bật Spring Observation và Java agent luôn an toàn.** Cả hai có thể instrument cùng HTTP/JDBC boundary và tạo span hoặc metric trùng.
- **Low-cardinality và high-cardinality chỉ là nhãn mô tả.** Sự phân biệt ảnh hưởng trực tiếp đến việc dữ liệu nào phù hợp để làm metric tag và dữ liệu nào nên giới hạn ở trace/log.

## 13. Checklist tự đánh giá

- [ ] Tôi giải thích được vai trò của Spring Observation, Micrometer và OpenTelemetry.
- [ ] Tôi hiểu ObservationRegistry và cách handlers tạo metrics/traces.
- [ ] Tôi phân biệt Micrometer MeterRegistry với Micrometer Tracing bridge.
- [ ] Tôi biết bridge OpenTelemetry kết nối tracing và xác định được nơi cấu hình SDK/exporter.
- [ ] Tôi biết đường xuất metrics riêng và không mặc định chúng đi qua OTel tracing bridge.
- [ ] Tôi phân biệt trace correlation trong MDC với việc xuất OpenTelemetry Logs.
- [ ] Tôi chọn low-cardinality/high-cardinality key-values đúng mục đích.
- [ ] Tôi kiểm tra propagation qua HTTP, executor và messaging.
- [ ] Tôi có instrumentation owner cho từng boundary và đã kiểm tra span/metric trùng.
- [ ] Tôi kiểm thử được traces, metrics, logs và Collector bằng dữ liệu thực tế.

## Kết luận

Spring Observation cung cấp abstraction để mô tả hoạt động cần quan sát trong ứng dụng Spring. Micrometer xử lý metrics và cung cấp tracing abstraction; bridge OpenTelemetry kết nối tracing của Micrometer với OpenTelemetry. OpenTelemetry SDK/exporter và Collector đảm nhiệm xử lý, truyền và định tuyến telemetry theo kiến trúc đã chọn. Metrics, traces và logs có thể đi qua những đường khác nhau, vì vậy cần xác định rõ registry, bridge, exporter và logging integration cho từng signal. Khi nắm rõ các ranh giới này, nhóm có thể tận dụng instrumentation của Spring, duy trì chuẩn OpenTelemetry và tránh dữ liệu trùng hoặc mất ngữ cảnh.
