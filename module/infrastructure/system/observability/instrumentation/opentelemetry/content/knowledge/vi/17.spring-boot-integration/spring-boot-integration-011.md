# Nguy cơ trùng SDK, span hoặc số đo khi bật nhiều cơ chế

Một ứng dụng Java/Spring Boot có thể đồng thời chứa OpenTelemetry Java Agent, OpenTelemetry Spring Boot starter, SDK được khởi tạo thủ công, Micrometer, Spring Observation và cấu hình xuất logs riêng. Mỗi thành phần đều có thể tạo hoặc chuyển tiếp telemetry. Nếu không xác định rõ thành phần nào sở hữu SDK và instrumentation ở từng ranh giới, ứng dụng có thể tạo span trùng, ghi một sự kiện nhiều lần, xuất cùng metric qua nhiều đường hoặc làm các dịch vụ dùng những OpenTelemetry instance khác nhau.

Với module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, mục tiêu là giữ traces, metrics và logs có ngữ cảnh thống nhất khi ứng dụng Java/Spring Boot gửi dữ liệu qua Collector. Muốn đạt điều đó, cần phân biệt ba vấn đề: nhiều SDK/provider cùng tồn tại, nhiều instrumentation cùng quan sát một thao tác và nhiều exporter cùng gửi một dữ liệu. Chúng có biểu hiện khác nhau và cần được xử lý ở đúng lớp.

## 1. Ba dạng chồng lấn cần phân biệt

Không phải cứ có nhiều dependency observability là chắc chắn bị trùng dữ liệu. Vấn đề xuất hiện khi hai cơ chế cùng sở hữu một trách nhiệm hoặc cùng đưa một phép đo vào một backend mà không có chủ đích.

| Dạng chồng lấn | Điều gì xảy ra | Hệ quả thường gặp |
|---|---|---|
| Nhiều SDK hoặc provider | Nhiều thành phần tạo `OpenTelemetrySdk`, provider hoặc global instance riêng | Telemetry bị tách pipeline, cấu hình khác nhau, lỗi global registration hoặc shutdown không rõ owner |
| Nhiều instrumentation | Agent, starter, bridge hoặc code thủ công cùng instrument một HTTP request, JDBC call hay message | Span trùng, metric đếm hai lần, trace tree khó đọc |
| Nhiều đường export | Cùng một dữ liệu được gửi tới cùng backend qua nhiều exporter/registry/pipeline | Backend nhận bản sao và tổng số liệu có thể bị nhân lên |

Ba dạng này có thể cùng xảy ra. Ví dụ, Java Agent và starter cùng khởi tạo pipeline, trong khi Micrometer Tracing và agent cùng tạo server span. Một registry Micrometer và một OTel metric exporter cũng có thể gửi phép đo tương đương tới cùng backend. Cần tìm đúng nguồn phát dữ liệu trước khi thay đổi cấu hình.

## 2. Bản đồ các thành phần có thể cùng tạo telemetry

Trong một ứng dụng Spring Boot, các thành phần sau có thể cùng xuất hiện:

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Java Agent]
    A --> C[OpenTelemetry Spring Boot starter]
    A --> D[SDK khởi tạo thủ công]
    A --> E[Micrometer / Spring Observation]
    A --> F[Logging appender hoặc bridge]
    B --> G[Instrumentation và SDK pipeline]
    C --> H[Instrumentation và SDK pipeline]
    D --> I[SDK pipeline tùy chỉnh]
    E --> J[Micrometer registry / Tracing bridge]
    F --> K[Log export pipeline]
    G --> L[Collector / Backend]
    H --> L
    I --> L
    J --> L
    K --> L
```

Sơ đồ cho thấy nhiều đường có thể tồn tại. Điều đó không tự động sai: một hệ thống có thể chủ đích gửi metrics và traces từ những nguồn khác nhau, hoặc fan-out telemetry tới hai backend riêng. Rủi ro là các đường đó cùng đo một sự kiện hoặc cùng gửi một bản sao vào một đích mà backend không phân biệt được.

## 3. Nhiều SDK và provider: vấn đề ownership

`OpenTelemetry` API là điểm truy cập tới tracer, meter và propagator. SDK cung cấp các provider, processor, reader, sampler và exporter thực thi việc thu thập, xử lý và xuất dữ liệu. Trong ứng dụng thông thường, nên có một chủ sở hữu rõ ràng cho pipeline SDK chính.

Ví dụ, Java Agent thường khởi tạo SDK runtime và đăng ký OpenTelemetry instance toàn cục để instrumentation và API ứng dụng dùng chung. Spring Boot starter cũng có thể auto-configure SDK và cung cấp bean trong ApplicationContext. Nếu ứng dụng tự tạo thêm `OpenTelemetrySdk` trong `@Configuration`, có thể xuất hiện nhiều provider hoặc nhiều pipeline độc lập.

Các biểu hiện có thể gặp:

- Startup log cảnh báo hoặc báo lỗi khi một thành phần cố đăng ký `GlobalOpenTelemetry` sau khi instance toàn cục đã được thiết lập.
- Code lấy `GlobalOpenTelemetry.get()` thấy instance khác với bean `OpenTelemetry` được inject từ Spring.
- Span tạo thủ công đi tới một exporter, còn span do agent tạo đi tới exporter khác.
- Sampler, Resource hoặc propagator khác nhau giữa các pipeline.
- Một provider được shutdown trong khi thành phần khác vẫn đang dùng nó.
- Flush/shutdown không đầy đủ vì nhiều thành phần không rõ ai chịu trách nhiệm đóng provider.

Không phải mọi trường hợp dùng nhiều provider đều gây lỗi ngay lập tức. Có ứng dụng chủ đích dùng SDK riêng cho một subsystem hoặc test. Tuy nhiên, nếu các provider cùng phục vụ một luồng request, cần xác định cách context và exporter được nối với nhau. Hai `Tracer` lấy từ cùng một `OpenTelemetry` instance là bình thường; hai SDK độc lập cùng instrument một thao tác là tình huống cần xem xét.

### Ví dụ khởi tạo SDK thủ công chồng với auto-configuration

Đoạn code sau minh họa một SDK tự tạo và đăng ký global:

```java
SdkTracerProvider tracerProvider = SdkTracerProvider.builder()
    .addSpanProcessor(SimpleSpanProcessor.create(spanExporter))
    .build();

OpenTelemetrySdk sdk = OpenTelemetrySdk.builder()
    .setTracerProvider(tracerProvider)
    .buildAndRegisterGlobal();
```

Nếu Java Agent hoặc starter đã sở hữu global instance và SDK pipeline, việc đăng ký thêm có thể thất bại hoặc tạo một cấu trúc mà code trong ứng dụng không dùng thống nhất. Đừng thêm đoạn khởi tạo này chỉ để lấy `Tracer`. Hãy lấy API từ instance do cơ chế tích hợp đã chọn cung cấp.

Nếu thực sự cần SDK tùy chỉnh, cần xác định auto-configuration nào được thay thế, ai sở hữu exporter/provider và ai gọi `shutdown()`. Cấu hình thay thế phải theo tài liệu của đúng phiên bản starter/agent đang dùng.

## 4. Java Agent và Spring Boot starter cùng instrument một request

Java Agent instrument thư viện ở runtime. Spring Boot starter có thể kích hoạt các instrumentation tích hợp trong hệ sinh thái Spring. Nếu cả hai cùng quan sát một ranh giới như HTTP server, HTTP client, JDBC hoặc messaging, có thể xuất hiện hai span mô tả cùng một thao tác.

Ví dụ một request đi vào Spring MVC có thể được quan sát bởi servlet instrumentation của agent và một instrumentation dựa trên Spring Observation/bridge. Trace có thể xuất hiện hai server span gần như cùng thời gian, hoặc hai span có tên khác nhau nhưng cùng mô tả một request.

```mermaid
sequenceDiagram
    participant Client
    participant App as Spring Boot service
    participant Agent as Java Agent instrumentation
    participant Bridge as Spring/Observation instrumentation
    Client->>App: HTTP request
    App->>Agent: Servlet/server hook
    App->>Bridge: Spring observation hook
    Agent-->>Client: Server span A được xuất
    Bridge-->>Client: Server span B được xuất
```

Đây là tình huống minh họa. Span thực tế phụ thuộc các module và phiên bản được bật; không phải mọi cấu hình agent + starter đều tạo duplicate. Cần kiểm tra support matrix và trace thực tế trước khi kết luận.

### Dấu hiệu nhận biết span trùng

- Một request đơn giản tạo nhiều server span cùng vai trò ở cùng service.
- Hai span có thời gian bắt đầu/kết thúc gần như trùng nhau và cùng route/method.
- Trace tree có hai nhánh song song cùng mô tả một HTTP call hoặc JDBC operation.
- Một lần gọi downstream tạo nhiều client span tương đương.
- Số span/request tăng mạnh sau khi thêm starter, agent hoặc Micrometer bridge.
- Các span trùng có instrumentation scope hoặc thuộc tính mô tả nguồn khác nhau.

Span cùng tên chưa chắc là duplicate: một request có thể gọi cùng operation nhiều lần hoặc retry. Hãy so sánh parent, thời gian, attributes, endpoint và số lần gọi thực tế. Ngược lại, span trùng có thể mang tên khác nhau nếu hai instrumentation dùng quy ước đặt tên khác nhau.

## 5. Micrometer Tracing và Spring Observation có thể tạo span trùng

Spring Boot có hệ sinh thái Observation và Micrometer Tracing. Micrometer Tracing có thể dùng bridge tới OpenTelemetry để tạo trace/span từ các observation. Nếu đồng thời bật Java Agent hoặc một instrumentation khác cũng quan sát cùng Spring MVC, WebFlux hoặc HTTP client, một thao tác có thể được ghi nhận hai lần.

Trước khi bật bridge, hãy xác định:

- Spring Observation đang được dùng ở những ranh giới nào.
- Micrometer Tracing bridge nào đang hoạt động.
- Có registry hoặc exporter nào đang xuất metrics Micrometer.
- Java Agent/starter có instrumentation tương ứng cho cùng thư viện không.
- Code thủ công có tự tạo span bao quanh observation đã được instrument không.

Không nên tắt toàn bộ Micrometer hoặc toàn bộ agent chỉ vì thấy hai span. Hãy xác định chính xác ranh giới bị chồng lấn rồi chọn một thành phần làm owner cho ranh giới đó. Những instrumentation khác vẫn có thể cần thiết nếu chúng quan sát các thư viện hoặc nghiệp vụ riêng.

## 6. Trùng metrics giữa Micrometer và OpenTelemetry

Metrics có thể được ghi từ nhiều API. Ví dụ Spring Boot Actuator/Micrometer có thể ghi HTTP server request count và JVM metrics; OpenTelemetry Java Agent hoặc starter cũng có thể cung cấp metrics từ instrumentation tương ứng. Một ứng dụng còn có thể tạo metric thủ công qua OTel API.

Nếu hai nguồn ghi cùng một đại lượng vào cùng backend, có thể gặp:

- Tổng request hoặc số lần lỗi cao gấp đôi.
- Hai metric có tên khác nhau nhưng cùng semantics, khiến dashboard chọn nhầm hoặc cộng cả hai.
- Cùng tên metric nhưng khác unit, attributes hoặc temporality.
- Cardinality tăng vì hai nguồn dùng bộ attributes khác nhau.
- Một registry xuất OTLP trong khi OTel SDK cũng xuất OTLP tới cùng Collector, làm backend nhận hai luồng tương đương.

### Ví dụ đếm request hai lần

Giả sử một HTTP request làm tăng metric A từ instrumentation của agent và metric B từ Micrometer Observation. Nếu dashboard cộng A và B để tính tổng request, mỗi request có thể bị tính hai lần. Nếu cả hai được ánh xạ vào cùng metric identity, backend có thể hợp nhất hoặc lưu thành các series cạnh tranh tùy định dạng và exporter.

Không chỉ nhìn tên metric. So sánh description, unit, type, Resource, attributes, instrumentation scope và cách tăng giá trị. Hai metric có tên khác nhau vẫn có thể đo cùng một sự kiện; hai metric cùng tên cũng có thể khác semantics.

### Chọn một nguồn có thẩm quyền

Với mỗi đại lượng, hãy ghi rõ nguồn sở hữu:

| Đại lượng | Ví dụ owner | Điều cần tránh |
|---|---|---|
| HTTP server request duration | OTel instrumentation hoặc Micrometer Observation/bridge | Hai nguồn cùng ghi một request duration rồi dashboard cộng cả hai |
| JVM heap và GC | Một bộ instrumentation/binder đã chọn | Đồng thời xuất hai bộ metric cùng ý nghĩa mà không phân biệt nguồn |
| Metric nghiệp vụ như đơn hàng tạo thành công | Một bean metrics nghiệp vụ | Tăng cả Counter và một Micrometer counter tương đương cho cùng sự kiện |
| Queue depth | Một nguồn đọc trạng thái có thẩm quyền | Đọc cùng queue qua nhiều binder và cộng trùng |

Có thể giữ hai hệ metrics nếu chúng phục vụ mục đích khác nhau, nhưng cần tên, scope hoặc attributes đủ rõ và dashboard phải truy vấn đúng một nguồn cho mỗi phép tính.

## 7. Nhiều exporter không luôn là duplicate

Một SDK có thể gửi cùng telemetry tới nhiều backend theo chủ đích, ví dụ một đích lưu trữ dài hạn và một đích phục vụ điều tra nhanh. Đây là fan-out. Nó không phải lỗi nếu mỗi backend chỉ nhận một bản sao theo thiết kế.

Duplicate xuất hiện khi cùng dữ liệu tới cùng backend qua nhiều đường. Ví dụ:

- OTel SDK gửi OTLP trực tiếp tới backend A, đồng thời gửi tới Collector rồi Collector lại export về backend A.
- Hai Collector pipeline nhận cùng một stream và cùng export tới một tenant/backend.
- Micrometer OTLP registry và OTel OTLP exporter cùng gửi một metric tương đương tới một endpoint.
- Logback appender gửi log OTLP trực tiếp, trong khi log collector/agent cũng thu cùng log file và export vào cùng nơi.

Hãy vẽ đường đi cho từng tín hiệu và ghi rõ nguồn, exporter, Collector pipeline, đích cuối. Nếu cần fan-out, nên thực hiện tại một điểm được quản lý rõ ràng, chẳng hạn Collector, hoặc ghi nhận rõ mỗi SDK exporter gửi tới backend nào.

## 8. Log correlation khác với log export

Java Agent hoặc logging integration có thể đưa `trace_id` và `span_id` vào MDC để log gắn với trace. Đây là log correlation. Nó không nhất thiết có nghĩa log record đã được xuất bằng OpenTelemetry Logs SDK.

Log có thể đi qua nhiều đường:

- Logback/Log4j appender ghi file hoặc stdout.
- OpenTelemetry appender/exporter gửi log record trực tiếp qua OTLP.
- Collector agent đọc stdout/file và chuyển log tới backend.
- Platform logging driver thu log container và forward tới hệ thống log tập trung.

Nếu một log vừa được appender gửi OTLP trực tiếp vừa được thu từ stdout/file rồi export lại vào cùng backend, log có thể xuất hiện hai lần. Trường hợp chỉ có MDC correlation nhưng không có log exporter thì log vẫn có trace ID trong file, nhưng chưa chắc có log record trong OTLP pipeline.

Chọn một đường export chính cho mỗi nguồn log. Nếu cần nhiều đích, xác định fan-out có chủ đích và bảo đảm backend không nhận cả bản trực tiếp lẫn bản qua Collector như hai sự kiện độc lập. Kiểm tra timestamp, body, severity, Resource và trace context để nhận diện log trùng.

## 9. Rủi ro khi có nhiều Resource và propagator

Nhiều SDK có thể tạo Resource khác nhau cho cùng một service: một pipeline có `service.name=order-service`, pipeline khác dùng tên mặc định hoặc thiếu `service.instance.id`. Backend khi đó có thể chia một service thành nhiều nhóm hoặc gộp nhầm nhiều instance.

Nhiều instrumentation cũng có thể cấu hình propagator hoặc sampler khác nhau. Nếu hai pipeline tạo span độc lập, một span có thể được sample và export trong khi span kia bị drop; context downstream có thể không nhất quán. Nếu hai cơ chế cùng inject headers, giá trị ghi sau có thể thay thế giá trị trước hoặc làm mất metadata cần thiết.

Các trường cần đối chiếu:

- `service.name`, `service.namespace`, `service.version`, `service.instance.id`.
- Instrumentation scope name/version.
- Trace ID, span ID, parent span ID và trace flags.
- Sampler và sampling decision.
- Propagator đang dùng, đặc biệt W3C Trace Context và Baggage.
- OTLP endpoint, protocol và exporter identity.

Đừng dùng Resource khác nhau để che giấu duplicate. Resource phải mô tả đúng service/instance; việc phân biệt nguồn instrumentation nên dựa vào scope hoặc thuộc tính có chủ đích, không làm sai identity của service.

## 10. Chọn một SDK owner cho ứng dụng

Trong cấu hình thông thường, hãy chọn một trong các phương án làm owner chính:

| Phương án | SDK owner | Cách ứng dụng lấy API |
|---|---|---|
| Java Agent | Java Agent runtime | `GlobalOpenTelemetry.get()` hoặc adapter bean chỉ tham chiếu instance đó |
| Spring Boot starter | Starter auto-configuration | Inject bean `OpenTelemetry` và lấy `Tracer`/`Meter` từ bean |
| SDK tự cấu hình | Configuration do ứng dụng sở hữu | Inject bean do cấu hình tạo; quản lý provider/exporter/shutdown tập trung |

Không khởi tạo SDK thủ công chỉ để bổ sung một span nghiệp vụ. API instrumentation có thể dùng chung với SDK owner đã chọn. Nếu cần cấu hình SDK tùy chỉnh, thay thế auto-configuration theo cơ chế được tài liệu của phiên bản đang dùng hỗ trợ.

### Quy tắc khi dùng Java Agent

- Để agent sở hữu SDK và instrumentation runtime.
- Code nghiệp vụ dùng OpenTelemetry API từ global instance hoặc adapter bean.
- Không thêm starter chỉ để lấy bean `OpenTelemetry` nếu điều đó tạo một pipeline SDK thứ hai.
- Nếu cần instrumentation Spring bổ sung, kiểm tra agent đã instrument ranh giới đó chưa và chọn module phù hợp.

### Quy tắc khi dùng Spring Boot starter

- Để starter sở hữu SDK và các bean theo cấu hình đã chọn.
- Inject `OpenTelemetry` thay vì tự tạo provider khác trong mỗi service.
- Không thêm Java Agent cùng instrument các ranh giới mà starter/bridge đã sở hữu nếu chưa có kế hoạch tránh overlap.
- Dùng dependency instrumentation bổ sung chỉ khi starter chưa bao phủ thư viện cần thiết và đã kiểm tra tương thích.

### Quy tắc khi tự cấu hình SDK

- Tạo provider, processor, reader và exporter ở một composition root.
- Đăng ký global instance đúng một lần nếu kiến trúc cần global access.
- Xác định rõ component gọi `forceFlush()` và `shutdown()`.
- Không để Spring context và shutdown hook của agent cùng đóng provider không thuộc quyền sở hữu của chúng.

## 11. Chọn một instrumentation owner cho từng ranh giới

SDK owner và instrumentation owner là hai khái niệm liên quan nhưng khác nhau. Một SDK có thể nhận span từ nhiều instrumentation scope; điều đó bình thường. Vấn đề là hai instrumentation cùng tạo span cho cùng một thao tác.

Hãy lập bảng ownership cho các ranh giới chính:

| Ranh giới | Owner đã chọn | Thành phần cần kiểm tra overlap |
|---|---|---|
| HTTP server | Agent hoặc Spring/Observation bridge | Servlet instrumentation, Spring MVC/WebFlux instrumentation, custom filter |
| HTTP client | Agent hoặc client instrumentation tương ứng | Micrometer observation, interceptor tự viết, agent module |
| JDBC | Agent hoặc JDBC instrumentation thủ công | DataSource proxy, JDBC agent module, ORM instrumentation |
| Messaging | Agent hoặc messaging instrumentation | Producer/consumer interceptor và custom wrapper |
| Business operation | Code nghiệp vụ | Span thủ công lặp ở service và repository cùng mô tả một bước |
| JVM/runtime metrics | Một binder/instrumentation được chọn | Micrometer binder, agent metrics, custom JMX reader |
| Logs | Appender/exporter hoặc platform collector được chọn | OTLP appender, stdout/file collector, logging agent integration |

Owner có thể khác nhau giữa các ranh giới. Ví dụ agent sở hữu JDBC và HTTP client, còn code nghiệp vụ sở hữu span `order.validate`. Điều quan trọng là mỗi thao tác chỉ được instrument một lần theo ý nghĩa đã định.

## 12. Kiểm tra trace để xác định span trùng

Chọn một request đơn giản có thể tái hiện, ví dụ `GET /orders/{id}` chỉ gọi một service và một truy vấn database. Sau đó kiểm tra trace tree:

1. Có bao nhiêu server span đại diện request ở service nhận?
2. Có bao nhiêu client span cho một outbound HTTP call thực tế?
3. Có bao nhiêu span JDBC cho một lần truy vấn?
4. Hai span nghi trùng có cùng route, method, peer, database operation và khoảng thời gian không?
5. Parent span ID của chúng có hợp lý hay cùng nằm song song dưới một parent?
6. Instrumentation scope của mỗi span là gì?
7. Số span thay đổi thế nào khi tắt từng module instrumentation trong môi trường thử nghiệm?

Một trace đúng có thể chứa nhiều span cùng tên nếu ứng dụng thực sự gọi thao tác nhiều lần. Dấu hiệu duplicate mạnh hơn là hai span mô tả cùng một invocation, có thời gian chồng lấn và cùng attributes nhưng được tạo bởi hai scope khác nhau.

Không xóa span chỉ vì tên giống nhau. So sánh trace với log ứng dụng, số request, số lần gọi downstream và instrumentation scope. Nếu một filter thủ công và servlet instrumentation cùng tạo server span, chọn một trong hai làm owner.

## 13. Kiểm tra metrics để xác định số đo bị nhân đôi

Đối với metric, tạo một kịch bản có số sự kiện biết trước. Ví dụ gửi 10 request thành công và 2 request lỗi. So sánh count mong đợi với dữ liệu ở:

- Micrometer registry hoặc OTel SDK aggregation.
- OTLP payload gửi từ ứng dụng.
- Collector sau receiver và processor.
- Backend sau ingest.
- Query/dashboard đang sử dụng.

Kiểm tra tên, unit, type, Resource, attributes và instrumentation scope. Nếu count tăng từ 12 lên 24 ngay sau khi bật một bridge, hãy kiểm tra hai nguồn có cùng ghi một request không. Nếu có hai metric names, kiểm tra dashboard có cộng chúng vào cùng biểu đồ không.

Đối với Histogram, kiểm tra `count`, `sum` và bucket boundaries; đối với Counter, kiểm tra monotonicity và temporality. Không cộng các chuỗi cumulative qua các lần collection như thể chúng là delta. Cũng không gộp các metric có unit khác nhau chỉ vì tên gần giống.

## 14. Kiểm tra logs và đường export

Gửi một log marker duy nhất trong request thử nghiệm, ví dụ `otel-duplicate-check-<request-id>` dùng trong môi trường kiểm thử. Kiểm tra log marker xuất hiện bao nhiêu lần trong backend và qua đường nào.

Đối chiếu:

- Appender đang hoạt động trong Logback/Log4j.
- Agent có bật logging instrumentation hoặc log exporter liên quan không.
- Có OpenTelemetry appender được khai báo riêng không.
- Container runtime có thu stdout/stderr và forward qua Collector/agent không.
- Collector có nhận cùng log qua hai receiver/pipeline không.
- Trace correlation fields được thêm một lần hay bị ghi đè.

Không nhầm việc log có `trace_id` trong MDC với việc log được xuất bằng OTLP. Một đường có thể chỉ thêm correlation; đường khác mới gửi record. Khi cấu hình nhiều đích, ghi rõ fan-out và kiểm tra backend không hợp nhất sai hoặc lưu trùng.

## 15. Cách giảm overlap theo từng tình huống

| Tình huống | Cách xử lý |
|---|---|
| Agent và starter cùng tạo SDK/instrumentation | Chọn một cơ chế chính; nếu kết hợp, chỉ rõ module nào thuộc mỗi bên và tắt phần chồng lấn theo tài liệu đúng phiên bản |
| SDK thủ công bên cạnh starter | Dùng bean từ starter hoặc thay thế auto-configuration có chủ đích; không tạo provider thứ hai để lấy API |
| Agent và Micrometer Tracing cùng instrument HTTP | Chọn một bridge/instrumentation owner cho ranh giới HTTP; kiểm tra trace sau thay đổi |
| Micrometer và OTel cùng ghi một metric nghiệp vụ | Chọn một API/source of truth hoặc phân biệt rõ hai metric có mục tiêu khác nhau |
| Hai exporter gửi cùng stream tới cùng backend | Giữ một đường export hoặc cấu hình fan-out tại một điểm có quản lý |
| OTLP appender và stdout collector cùng export một log | Chọn một đường export cho nguồn log hoặc phân biệt các đích một cách chủ đích |
| Code thủ công tạo span bao quanh HTTP/JDBC đã auto-instrument | Bỏ span trùng; giữ span cho bước nghiệp vụ có ý nghĩa riêng |
| Resource khác nhau giữa các pipeline | Đồng bộ service identity và Resource detector; không dùng Resource giả để phân biệt instrumentation |

Không áp dụng một thuộc tính tắt instrumentation chung cho mọi phiên bản. Tên property, module và điều kiện auto-configuration thay đổi theo agent/starter release. Hãy kiểm tra đúng tài liệu và chỉ thay đổi module có overlap.

## 16. Ví dụ: chọn một cấu hình chính cho Spring Boot

### Phương án A: Java Agent làm owner

Ứng dụng được chạy với agent JAR và cấu hình OTLP qua environment. Code nghiệp vụ dùng `GlobalOpenTelemetry.get()` hoặc một adapter bean tham chiếu cùng instance. Không khởi tạo thêm OTel SDK trong `@Configuration`. Nếu dùng Micrometer, chỉ giữ bridge/registry cho những phép đo mà agent không sở hữu và xác nhận không ghi trùng.

```bash
OTEL_SERVICE_NAME=order-service
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4318

java -javaagent:/otel/opentelemetry-javaagent.jar -jar /app/order-service.jar
```

### Phương án B: Spring Boot starter làm owner

Ứng dụng khai báo starter tương thích trong dependency management, cấu hình Resource và OTLP bằng thuộc tính được starter hỗ trợ, rồi inject bean `OpenTelemetry` vào service. Không thêm agent để instrument lại cùng HTTP/JDBC boundary. Nếu cần instrumentation thư viện chưa được starter bao phủ, đánh giá module instrumentation bổ sung trước khi thêm agent.

```java
@Configuration
public class OrderTelemetryConfiguration {
    @Bean
    public OrderTracer orderTracer(OpenTelemetry openTelemetry) {
        return new OrderTracer(openTelemetry.getTracer("com.example.orders"));
    }
}
```

Bean trên chỉ tạo adapter cho tracer từ cùng `OpenTelemetry` instance; không khởi tạo SDK hoặc exporter mới.

### Phương án C: SDK do ứng dụng sở hữu

Chỉ chọn khi có yêu cầu cấu hình đặc thù mà agent/starter không đáp ứng. Tạo SDK ở một nơi, cung cấp bean duy nhất cho ứng dụng, xác định Resource, sampler, processors, readers và exporters; tắt hoặc thay thế các auto-configuration liên quan theo tài liệu phiên bản. Ứng dụng phải quản lý shutdown/flush và bảo đảm instrumentation tự động nào còn hoạt động đều dùng đúng instance.

## 17. Quy trình kiểm tra trước và sau khi thay đổi

Thực hiện trên môi trường thử nghiệm hoặc canary với một request có thể tái hiện:

1. **Kiểm kê:** liệt kê Java Agent, starter, SDK thủ công, Micrometer Tracing, registries, logging appenders và Collector pipelines.
2. **Chọn SDK owner:** xác định thành phần tạo provider, Resource, sampler và exporter chính.
3. **Chọn instrumentation owner:** lập bảng owner cho HTTP, JDBC, messaging, business spans, JVM metrics và logs.
4. **Ghi baseline:** gửi một request và một số measurement đã biết; lưu trace tree, metric values và số log record.
5. **Thay đổi một cơ chế:** chỉ bật/tắt một module hoặc một đường export mỗi lần để xác định quan hệ nhân quả.
6. **Đối chiếu trace:** kiểm tra server/client/database spans, parent IDs, instrumentation scopes và thời gian.
7. **Đối chiếu metrics:** kiểm tra count, sum, buckets, unit, temporality, Resource và attributes.
8. **Đối chiếu logs:** kiểm tra log marker, correlation fields và số bản ghi tại backend.
9. **Kiểm tra lifecycle:** xác nhận flush/shutdown của SDK owner và không còn lỗi global registration.
10. **Triển khai canary:** theo dõi dropped telemetry, CPU, memory, startup errors và thay đổi số lượng series/span.

Khi kiểm tra, thay đổi từng nguồn giúp xác định thành phần tạo duplicate. Nếu tắt nhiều thành phần cùng lúc, có thể làm mất cả instrumentation cần thiết và khó biết nguyên nhân.

## 18. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Kiểm tra tiếp theo |
|---|---|---|
| Lỗi đăng ký `GlobalOpenTelemetry` | Agent, starter hoặc SDK thủ công cùng đăng ký global | Kiểm tra startup logs và xác định SDK owner |
| Trace có hai server spans cho một request | Agent và Spring/Micrometer instrumentation cùng quan sát HTTP | So sánh instrumentation scope và tắt một module tại boundary đó |
| Client span bị nhân đôi | Agent, interceptor hoặc Observation client cùng instrument | Kiểm tra client library, interceptor và bridge |
| Span thủ công không cùng trace với agent span | Code lấy instance từ SDK khác hoặc context không được truyền | So sánh global instance, bean và trace context |
| Request count tăng gấp đôi | Micrometer và OTel instrumentation cùng ghi một request | So sánh metric scope, Resource, attributes và registry/exporter |
| Metric có hai tên nhưng cùng ý nghĩa | Hai API/bridge dùng convention khác nhau | Chọn nguồn dashboard có thẩm quyền và chuẩn hóa tên/semantic |
| Log marker xuất hiện hai lần | OTLP appender và stdout/file collector cùng export | Lần theo receiver và exporter path |
| Resource service name không nhất quán | Nhiều SDK hoặc cấu hình khác nhau | Đồng bộ Resource và loại bỏ pipeline không cần thiết |
| Trace bị chia thành hai pipeline | Instrumentation dùng SDK/context instance khác nhau | Kiểm tra SDK owner, propagator và exporter |
| Shutdown báo lỗi hoặc mất dữ liệu cuối | Nhiều thành phần cùng đóng hoặc không flush provider | Giao lifecycle cho một owner và kiểm tra shutdown order |

Nếu trace và metrics đều xuất hiện hai lần, đừng vội sửa Collector. Hãy so sánh dữ liệu ngay sau SDK và ở Collector. Nếu đã trùng trước khi tới Collector, lỗi nằm ở instrumentation hoặc SDK; nếu chỉ trùng sau Collector, kiểm tra pipeline, routing và exporter.

## 19. Checklist cấu hình an toàn

- [ ] Đã xác định một SDK owner chính cho ứng dụng.
- [ ] Không tạo `OpenTelemetrySdk` thủ công bên cạnh agent/starter nếu không có thiết kế thay thế rõ ràng.
- [ ] Đã lập owner cho HTTP server/client, JDBC, messaging và business spans.
- [ ] Micrometer Tracing/Observation bridge không instrument trùng ranh giới đã có owner.
- [ ] Mỗi metric nghiệp vụ có một nguồn ghi chính hoặc có phân biệt rõ mục đích.
- [ ] Không có hai exporter gửi cùng stream vào cùng backend ngoài fan-out có chủ đích.
- [ ] Log correlation được phân biệt với log export; mỗi log source có đường export rõ ràng.
- [ ] Resource, sampler, propagator và OTLP endpoint nhất quán.
- [ ] Trace thử nghiệm không có span trùng và parent/trace IDs hợp lệ.
- [ ] Metric thử nghiệm có count, sum, unit và temporality đúng.
- [ ] Log marker xuất đúng số lần.
- [ ] SDK có một lifecycle owner chịu trách nhiệm flush/shutdown.
- [ ] Các thuộc tính bật/tắt instrumentation được kiểm tra theo đúng phiên bản.
- [ ] Có baseline, canary và phương án rollback.

## 20. Nguyên tắc thiết kế

Phân biệt SDK ownership, instrumentation ownership và export routing. Chọn một SDK owner chính; xác định một instrumentation owner cho từng ranh giới; và chỉ fan-out telemetry khi các đích được phân định rõ. Java Agent, Spring Boot starter, SDK thủ công, Micrometer, Observation và logging integration có thể cùng xuất hiện, nhưng phải có trách nhiệm riêng và không cùng ghi một thao tác vào một pipeline ngoài chủ đích.

Khi phát hiện dữ liệu trùng, lần theo trace, metric hoặc log từ nguồn tạo tới backend. So sánh instrumentation scope, Resource, attributes, timestamps, temporality và exporter path trước khi thay đổi cấu hình. Với cách ownership rõ ràng và kiểm thử bằng request/measurement có thể dự đoán, ứng dụng Java/Spring Boot có thể kết hợp các công cụ observability mà vẫn giữ trace tree dễ hiểu, số đo chính xác và log correlation nhất quán.
