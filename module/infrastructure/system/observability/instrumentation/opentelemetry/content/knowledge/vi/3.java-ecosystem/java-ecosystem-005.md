# Đo lường có sẵn trong thư viện và cơ chế cầu nối (bridge hoặc shim)

Ứng dụng Java/Spring Boot thường đã có nhiều số liệu trước khi tích hợp OpenTelemetry. JVM cung cấp thông tin về bộ nhớ, garbage collection và thread; web server có số liệu request và connection; connection pool có số liệu về kết nối đang dùng hoặc đang chờ; thư viện nghiệp vụ có thể cung cấp counter, timer và gauge thông qua Micrometer, Dropwizard Metrics hoặc JMX.

Khi đưa OpenTelemetry vào một hệ thống đang chạy, đội phát triển không nhất thiết phải viết lại toàn bộ instrumentation. Có thể tiếp tục dùng các phép đo đã có, rồi kết nối chúng vào pipeline telemetry chung bằng instrumentation tương thích, registry bridge hoặc shim. Cách làm này giúp bảo toàn hiểu biết và dashboard hiện tại, đồng thời đưa dữ liệu về cùng hệ thống quan sát với traces, metrics và logs.

Điều quan trọng là hiểu rõ dữ liệu đang được tạo ở đâu, API nào đang được dùng và bridge chuyển đổi những gì. Một bridge có thể thích ứng API của thư viện cũ sang API OpenTelemetry; một exporter chỉ vận chuyển dữ liệu đã được tạo; còn instrumentation có thể đọc hoặc tạo phép đo từ thư viện. Các vai trò này liên quan với nhau nhưng không thay thế cho nhau.

## 1. Những phép đo đã có trong hệ sinh thái Java

Các framework và thư viện thường cung cấp số liệu ở nhiều tầng:

| Thành phần | Ví dụ phép đo | Cách thu thập thường gặp |
|---|---|---|
| JVM | Heap/non-heap memory, GC count và pause, thread, class loading | Micrometer binder, runtime instrumentation hoặc JMX |
| Spring Boot và web server | Số request, thời gian xử lý, response status, số connection | Spring Boot Actuator, Micrometer và instrumentation HTTP |
| Connection pool | Connection active/idle, số lần chờ, thời gian lấy connection | Micrometer binder hoặc MBean của pool |
| Cơ sở dữ liệu và ORM | Connection, transaction, query hoặc cache statistics | Instrumentation của thư viện, Micrometer binder hoặc JMX |
| Messaging client | Số message, consumer lag, thời gian xử lý, retry | Metrics API của client, Micrometer hoặc instrumentation tương thích |
| Cache và thư viện nghiệp vụ | Hit/miss, eviction, số lần gọi, thời gian thao tác | API metrics riêng của thư viện hoặc Micrometer |

Ví dụ, một ứng dụng có thể đã dùng Spring Boot Actuator và Micrometer để đo request HTTP, JVM và HikariCP. Nếu chuyển sang OpenTelemetry, những phép đo đó vẫn có giá trị. Ta cần chọn cách đưa chúng vào pipeline OpenTelemetry hoặc gửi chúng tới cùng nền tảng quan sát, đồng thời kiểm tra tên metric và thuộc tính có nhất quán hay không.

### Micrometer trong Spring Boot

Micrometer cung cấp một facade metrics cho Java. Ứng dụng tạo counter, timer, gauge hoặc distribution summary qua API Micrometer; `MeterRegistry` tiếp nhận các meter và một registry cụ thể quyết định cách dữ liệu được lưu hoặc xuất. Spring Boot Actuator tích hợp với Micrometer và tự động cấu hình nhiều meter/binder khi có dependency và thành phần tương ứng.

Một số binder phổ biến có thể bổ sung phép đo cho JVM:

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.binder.MeterBinder;
import io.micrometer.core.instrument.binder.jvm.ClassLoaderMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmGcMetrics;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.jvm.ProcessorMetrics;

@Bean
MeterBinder jvmMetrics() {
    return registry -> {
        new JvmMemoryMetrics().bindTo(registry);
        new JvmGcMetrics().bindTo(registry);
        new ProcessorMetrics().bindTo(registry);
        new ClassLoaderMetrics().bindTo(registry);
    };
}
```

Đây là ví dụ binder Micrometer. Trong Spring Boot, một số binder có thể đã được tự động cấu hình; cần kiểm tra registry hiện tại trước khi đăng ký thêm để tránh tạo meter trùng. Những binder cần tài nguyên hoặc thư viện cụ thể chỉ có thể cung cấp số liệu khi thành phần đó thực sự có mặt trong ứng dụng.

Micrometer cũng cho phép ghi nhận phép đo nghiệp vụ:

```java
Counter ordersCreated = Counter.builder("orders.created")
    .description("Number of orders created")
    .tag("channel", "web")
    .register(meterRegistry);

Timer paymentTimer = Timer.builder("payment.authorization")
    .description("Time spent authorizing a payment")
    .register(meterRegistry);

ordersCreated.increment();
paymentTimer.record(() -> paymentGateway.authorize(request));
```

Counter phù hợp để đếm sự kiện tăng đơn điệu; Timer ghi nhận thời gian và số lần thực hiện; Gauge quan sát giá trị có thể tăng hoặc giảm, chẳng hạn số phần tử đang chờ trong hàng đợi. Khi tích hợp với OpenTelemetry, cần giữ ý nghĩa của từng loại phép đo thay vì chỉ đổi tên metric.

## 2. Ba cách đưa số liệu hiện có vào OpenTelemetry

Có ba hướng tích hợp thường gặp. Việc chọn hướng nào phụ thuộc thư viện đang dùng, mức độ kiểm soát mã nguồn và khả năng tương thích của phiên bản.

### Dùng instrumentation có sẵn

OpenTelemetry Java Agent và các instrumentation library có thể tự động instrument nhiều framework và thư viện phổ biến. Chúng tạo span cho thao tác HTTP, database, messaging hoặc framework được hỗ trợ; một số instrumentation còn có thể tạo metrics. Cách này phù hợp khi muốn quan sát hoạt động của thư viện mà không sửa mã nghiệp vụ.

Tuy nhiên, instrumentation tự động không đồng nghĩa với việc mọi meter mà thư viện đã công bố đều được thu thập. Một agent có thể tạo span cho lời gọi JDBC nhưng không nhất thiết xuất toàn bộ metric riêng của connection pool. Hãy xem danh sách instrumentation và tính năng được hỗ trợ ở đúng phiên bản agent đang triển khai.

### Dùng bridge cho registry hoặc API metrics

Bridge kết nối hai mô hình API. Ví dụ, ứng dụng và thư viện tiếp tục gọi Micrometer `MeterRegistry`, trong khi một registry tương thích chuyển các meter đó thành instruments của OpenTelemetry `MeterProvider`. Từ góc nhìn mã ứng dụng, API Micrometer vẫn được giữ; từ góc nhìn pipeline, dữ liệu có thể được xử lý và xuất bằng OpenTelemetry SDK.

Trong hệ sinh thái OpenTelemetry Java có module tích hợp Micrometer theo các phiên bản tương ứng. Một số phiên bản cung cấp `OpenTelemetryMeterRegistry`, đóng vai trò registry thích ứng giữa Micrometer và OpenTelemetry. Tên artifact, package và API khởi tạo phụ thuộc phiên bản Micrometer/OpenTelemetry; cần dùng tài liệu của phiên bản được quản lý trong dependency BOM của dự án.

Sơ đồ dưới đây mô tả ý tưởng của registry bridge:

```mermaid
flowchart LR
    A[Thư viện và mã Spring Boot] --> B[Micrometer Meter API]
    B --> C[OpenTelemetry MeterRegistry bridge]
    C --> D[OpenTelemetry MeterProvider]
    D --> E[MetricReader và OTLP exporter]
    E --> F[OpenTelemetry Collector]
    F --> G[Metrics backend]
```

Bridge giúp tái sử dụng instrumentation Micrometer đã có, nhưng không tự động biến mọi API riêng của một thư viện thành metric. Nếu thư viện chưa đăng ký meter với Micrometer, registry bridge không có dữ liệu để chuyển. Khi đó cần binder hoặc instrumentation phù hợp trước.

### Dùng shim để thích ứng API cũ

Shim thường cung cấp một lớp tương thích để mã dùng API cũ có thể hoạt động với implementation mới. Trong Java, ví dụ nổi bật ở mảng tracing là OpenTracing shim: ứng dụng hoặc thư viện vẫn gọi API OpenTracing, còn shim chuyển các thao tác đó sang OpenTelemetry. Cách này hỗ trợ di chuyển từng phần khi chưa thể thay toàn bộ thư viện instrumented.

Shim OpenTracing là cầu nối cho tracing, không phải registry metrics. Nó không tự chuyển counter hoặc timer của Micrometer sang OpenTelemetry. Khi tích hợp, cần xác định chính xác shim đang thích ứng API nào và loại tín hiệu nào được hỗ trợ.

## 3. Phân biệt bridge, shim, instrumentation và exporter

Các thuật ngữ đôi khi được dùng lẫn nhau, nhưng chúng mô tả những điểm khác nhau trong đường đi dữ liệu.

| Thành phần | Trách nhiệm | Ví dụ trong ứng dụng Java |
|---|---|---|
| Instrumentation | Quan sát lời gọi thư viện hoặc mã ứng dụng và tạo telemetry | Java Agent instrument HTTP client, JDBC hoặc framework |
| Binder | Đọc số liệu từ một thành phần và đăng ký meter vào registry | Micrometer JVM binder hoặc binder cho connection pool |
| Bridge | Chuyển tiếp hoặc ánh xạ một API/registry sang API khác | Registry Micrometer tương thích với OpenTelemetry MeterProvider |
| Shim | Cung cấp API tương thích để mã cũ gọi vào implementation mới | OpenTracing shim chuyển tracing API sang OpenTelemetry |
| Exporter | Mã hóa và gửi telemetry tới điểm nhận | OTLP exporter gửi dữ liệu từ SDK tới Collector |

Một đường đi có thể kết hợp nhiều thành phần. Ví dụ, HikariCP cung cấp số liệu; Micrometer binder đăng ký chúng vào `MeterRegistry`; registry bridge ánh xạ các meter sang OpenTelemetry; metric reader và OTLP exporter gửi chúng tới Collector. Nếu bỏ qua binder, bridge không thể tự suy ra các số liệu nội bộ của pool.

Một hướng khác là dùng registry Micrometer xuất OTLP trực tiếp. Trong mô hình đó, Micrometer registry là thành phần xuất metrics tới Collector; dữ liệu không nhất thiết đi qua `MeterProvider` của OpenTelemetry SDK trong ứng dụng. Đây là một đường xuất hợp lệ, nhưng cần phân biệt với registry bridge đưa meter vào SDK OpenTelemetry. Chọn một kiến trúc rõ ràng để tránh vô tình gửi cùng một metric qua hai pipeline.

## 4. Chọn bridge phù hợp với thư viện đang dùng

Trước khi thêm dependency, hãy xác định API và nguồn dữ liệu hiện tại:

1. Nếu thư viện đã được OpenTelemetry Java Agent hỗ trợ và cần span cho các lời gọi của nó, kiểm tra instrumentation tự động trước.
2. Nếu thư viện công bố số liệu qua Micrometer, kiểm tra các meter/binder đang hoạt động và chọn registry bridge hoặc registry exporter phù hợp.
3. Nếu thư viện dùng Dropwizard Metrics, JMX hoặc API riêng, tìm instrumentation/adapter tương thích với đúng phiên bản. Nếu không có, cân nhắc viết binder mỏng đọc số liệu công khai của thư viện.
4. Nếu mã cũ dùng OpenTracing, dùng shim tracing trong giai đoạn chuyển tiếp và lên kế hoạch thay API dần bằng OpenTelemetry API.
5. Nếu chỉ cần gửi metrics tới Collector, xác định liệu cần đưa dữ liệu vào OTel SDK hay một registry hiện có có thể xuất OTLP trực tiếp.

Không nên thêm bridge chỉ vì tên thư viện có chữ OpenTelemetry. Hãy kiểm tra hướng chuyển đổi của nó: Micrometer sang OpenTelemetry, OpenTelemetry sang Micrometer, OpenTracing sang OpenTelemetry hay OpenTelemetry sang backend. Bridge sai chiều có thể khiến dữ liệu không xuất hiện hoặc tạo thêm một pipeline độc lập.

## 5. Ví dụ tích hợp Micrometer trong Spring Boot

Giả sử dịch vụ `order-service` đã dùng Spring Boot Actuator và Micrometer để đo request, JVM và số đơn hàng. Mục tiêu là đưa những meter này vào hệ thống quan sát tập trung đang dùng OpenTelemetry Collector.

Trước hết, kiểm tra meter đã được đăng ký:

- `MeterRegistry` có những meter nào và tên/tag ra sao?
- Các binder JVM, web server, database pool đã được Spring Boot tự cấu hình chưa?
- Metric nghiệp vụ nào được tạo thủ công?
- Có registry khác đang xuất metrics ra Prometheus hoặc một backend riêng không?

Nếu chọn registry bridge Micrometer-to-OpenTelemetry, cấu trúc tích hợp là:

```text
Spring Boot / thư viện
        |
        v
Micrometer MeterRegistry API
        |
        v
OpenTelemetry-backed Micrometer registry
        |
        v
OpenTelemetry MeterProvider
        |
        v
MetricReader -> OTLP exporter -> Collector
```

Ví dụ khởi tạo registry dưới đây thể hiện ý tưởng API; tên lớp, package và constructor cần khớp với phiên bản bridge được chọn:

```java
// Ví dụ khái niệm: registry Micrometer được nối với OTel MeterProvider.
MeterRegistry registry = createOpenTelemetryBackedMicrometerRegistry(
    openTelemetry.getMeterProvider());

// Các binder và mã nghiệp vụ tiếp tục đăng ký meter qua Micrometer.
new JvmMemoryMetrics().bindTo(registry);
new JvmGcMetrics().bindTo(registry);

Counter ordersCreated = Counter.builder("orders.created")
    .register(registry);
ordersCreated.increment();
```

Hàm `createOpenTelemetryBackedMicrometerRegistry` là tên minh họa, không phải API chuẩn. Dự án phải thay nó bằng constructor hoặc builder thực tế của module bridge đã chọn. Ví dụ này nhấn mạnh điểm tích hợp: binder và mã nghiệp vụ vẫn dùng `MeterRegistry`, còn registry chuyển meter sang OpenTelemetry SDK.

Khi triển khai Spring Boot, quản lý registry và `OpenTelemetry` theo vòng đời application context. Không tạo registry mới cho mỗi request hoặc mỗi lần gọi service. Đảm bảo meter dùng cùng registry được quản lý; nếu Actuator đã tạo registry mặc định, cần cấu hình bean/auto-configuration theo hướng dẫn của phiên bản Spring Boot để tránh tồn tại hai registry không chủ ý.

## 6. Micrometer Tracing bridge không phải metrics bridge

Spring Boot thường sử dụng Micrometer Observation và Micrometer Tracing để kết nối instrumentation của framework với tracing backend. Dependency `micrometer-tracing-bridge-otel` là một ví dụ bridge đưa Micrometer Tracing sang OpenTelemetry Tracer. Nó giúp các thành phần tích hợp với Micrometer Tracing tạo spans được xử lý bởi OpenTelemetry.

Bridge này phục vụ tracing. Nó không tự động chuyển toàn bộ `Counter`, `Timer` hoặc `Gauge` của Micrometer sang OpenTelemetry Metrics API. Nếu mục tiêu là hợp nhất metrics, cần cấu hình đường metrics riêng, chẳng hạn Micrometer registry bridge hoặc registry/exporter phù hợp.

Điểm này quan trọng khi đọc cấu hình Spring Boot: một ứng dụng có thể đã có traces qua Micrometer Tracing bridge nhưng metrics vẫn được gửi bằng một registry khác. Việc traces xuất hiện trong Collector không chứng minh rằng metrics Micrometer cũng đang đi qua OTel SDK.

## 7. Ánh xạ loại meter và thuộc tính

Bridge phải ánh xạ khái niệm của API nguồn sang loại instrument OpenTelemetry phù hợp. Cần xem tài liệu bridge để biết quy tắc cụ thể; bảng sau mô tả cách ánh xạ khái niệm thường gặp:

| Micrometer | Khái niệm OpenTelemetry thường tương ứng | Điều cần giữ |
|---|---|---|
| Counter | Counter | Giá trị tăng đơn điệu và đơn vị đếm |
| Timer | Histogram thời lượng và số lần ghi nhận | Đơn vị thời gian, count, histogram buckets và ý nghĩa phép đo |
| DistributionSummary | Histogram giá trị | Đơn vị và phân bố của giá trị được ghi nhận |
| Gauge | Observable gauge hoặc instrument quan sát phù hợp | Giá trị hiện tại, không cộng dồn theo thời gian |
| Long task timer | Các phép đo thời lượng đang hoạt động tùy bridge | Số tác vụ đang chạy và thời gian tác vụ còn mở |

Không phải mọi kiểu meter đều có phép ánh xạ một-một. Một bridge có thể chuyển Timer thành histogram, trong khi backend hiển thị count, sum và bucket theo cách riêng. Gauge cần được đọc tại thời điểm thu thập; không nên biến giá trị hiện tại thành counter cộng dồn. Hãy kiểm tra đơn vị, aggregation, temporality và histogram boundaries sau khi dữ liệu qua bridge.

### Tên metric và semantic conventions

Micrometer và OpenTelemetry có quy tắc đặt tên và chuẩn hóa thuộc tính khác nhau. Bridge có thể chuẩn hóa dấu chấm, dấu gạch dưới, đơn vị hoặc tên tag. Không nên giả định tên metric ở backend giống hệt chuỗi được truyền vào `Counter.builder()` hoặc `Timer.builder()`.

Với metrics hệ thống và thư viện, ưu tiên semantic conventions hiện hành khi đã có thuộc tính chuẩn tương ứng. Với metrics nghiệp vụ riêng, chọn tên mô tả đại lượng và đơn vị; giữ tag ổn định như `payment.method` hoặc `order.channel` nếu số lượng giá trị được kiểm soát. Tránh tag chứa user ID, order ID, session ID hoặc URL đầy đủ vì chúng làm cardinality tăng nhanh.

### Cardinality và chi phí lưu trữ

Mỗi tổ hợp thuộc tính có thể tạo thành một chuỗi thời gian riêng. Nếu một metric có các tag `service`, `route`, `status` và `customerId`, số chuỗi thời gian có thể tăng theo tích số lượng giá trị của từng tag. Bridge không tự giảm cardinality nếu API nguồn đã gắn quá nhiều tag.

Hãy dùng route template thay cho URL chứa ID thực tế; nhóm status theo mã hoặc lớp phù hợp; giới hạn tag theo tenant hoặc customer ở mức có thể kiểm soát. Không thêm `trace_id` hay `span_id` thành metric tag thông thường. Khi cần đi từ metric tới một trace cụ thể, hãy dùng exemplar nếu pipeline và backend hỗ trợ.

## 8. Tránh thu thập trùng lặp

Một ứng dụng có thể vô tình tạo cùng một phép đo qua nhiều đường:

- Spring Boot Actuator đã đăng ký Micrometer binder cho JVM.
- OpenTelemetry Java Agent cũng có thể được cấu hình để xuất runtime metrics cho JVM.
- Một bridge chuyển meter Micrometer sang OTel SDK.
- Một registry Micrometer khác vẫn xuất trực tiếp cùng metric tới Collector hoặc backend.

Kết quả có thể là hai chuỗi thời gian tương tự, hai tên metric khác nhau cho cùng đại lượng hoặc dữ liệu bị cộng gộp ngoài ý muốn. Trước khi bật một nguồn mới, lập danh sách metric theo nguồn tạo và đường xuất. Với mỗi đại lượng, xác định một nguồn có thẩm quyền hoặc quy tắc phân biệt rõ ràng.

Các dấu hiệu cần kiểm tra gồm:

- Hai metric có tên gần giống nhau nhưng cùng ý nghĩa, đơn vị và thuộc tính.
- Cùng metric xuất hiện với Resource hoặc service identity khác nhau do registry được khởi tạo độc lập.
- Counter tăng gấp đôi sau khi thêm agent hoặc bridge.
- Histogram có count/sum bất thường do hai pipeline cùng ghi dữ liệu.
- Dashboard phải dùng phép cộng hoặc lọc thủ công để loại dữ liệu trùng.

Không loại bỏ metric chỉ dựa trên tên. Trước hết xác nhận hai nguồn có thực sự đo cùng đại lượng, cùng phạm vi và cùng đơn vị hay không. Ví dụ request duration ở server và client là hai góc nhìn khác nhau dù cùng liên quan một HTTP call.

## 9. JMX, Dropwizard và các API metrics khác

Không phải thư viện Java nào cũng dùng Micrometer. Một số ứng dụng cũ dùng Dropwizard Metrics, JMX MBeans hoặc API metrics do nhà cung cấp định nghĩa.

Với JMX, có thể thu thập MBean qua instrumentation trong tiến trình hoặc qua OpenTelemetry Collector JMX receiver tùy kiến trúc. Nếu dùng Collector, dữ liệu được lấy từ MBean bên ngoài tiến trình ứng dụng; cần bảo đảm quyền truy cập JMX, mạng và xác thực được cấu hình an toàn. JMX receiver không đồng nghĩa với việc ứng dụng đã đưa các meter đó vào OpenTelemetry SDK.

Với Dropwizard Metrics, kiểm tra có instrumentation hoặc adapter tương thích với phiên bản thư viện đang dùng hay không. Nếu không có, có thể viết adapter đọc các metric công khai và đăng ký chúng vào OTel Meter API hoặc Micrometer registry. Adapter nên giới hạn ở các loại phép đo cần thiết, giữ đúng đơn vị và tránh phụ thuộc vào trường nội bộ không ổn định của thư viện.

Với API riêng của nhà cung cấp, ưu tiên API công khai hoặc MBean chính thức. Tránh đọc cấu trúc nội bộ bằng reflection vì nâng cấp thư viện có thể làm hỏng adapter mà không có cảnh báo. Nếu cần duy trì adapter tùy chỉnh, đóng gói và kiểm thử nó theo từng phiên bản thư viện.

## 10. Kiểm tra bridge hoạt động đúng

Một bridge được xem là hoạt động tốt khi meter nguồn được chuyển thành telemetry đúng nghĩa, xuất tới đúng pipeline và truy vấn được ở backend. Có thể kiểm tra theo quy trình sau:

1. Xác định nguồn tạo metric: binder, framework, thư viện hay mã nghiệp vụ.
2. Kiểm tra meter xuất hiện trong registry nguồn với tên, đơn vị và tag dự kiến.
3. Xác nhận bridge hoặc shim đúng loại tín hiệu và đúng chiều chuyển đổi.
4. Kiểm tra `MeterProvider`/reader/exporter hoặc registry exporter đã được cấu hình và có endpoint hợp lệ.
5. Xác nhận Collector nhận metric; kiểm tra Resource, attributes, unit, aggregation và temporality.
6. So sánh một phép đo có giá trị biết trước giữa registry nguồn và backend để phát hiện mất hoặc nhân đôi dữ liệu.
7. Kiểm tra cardinality và hành vi khi tải tăng, Collector tạm ngừng hoặc ứng dụng shutdown.

Ví dụ, có thể tăng counter `orders.created` đúng 10 lần trong một bài kiểm tra tích hợp. Kiểm tra registry nguồn ghi nhận 10 lần tăng và backend nhận giá trị tương ứng theo temporality/aggregation đang cấu hình. Với Timer, ghi một số lần thực hiện có thời lượng biết trước rồi xác nhận count, sum và histogram buckets. Với Gauge, thay đổi giá trị đang được quan sát và kiểm tra lần thu thập kế tiếp phản ánh giá trị mới.

Khi metric không xuất hiện, kiểm tra theo thứ tự từ nguồn tới đích: binder đã bind chưa, meter có được đăng ký không, registry bridge có nhận meter không, reader/exporter có chạy không, Collector có nhận đúng pipeline không và backend có hỗ trợ cách biểu diễn đó không. Khi dữ liệu bị trùng, so sánh các đường xuất và Resource identity trước khi sửa tên metric hoặc dashboard.

## 11. Lộ trình chuyển đổi an toàn

Với một hệ thống đang dùng nhiều thư viện metrics, có thể chuyển đổi theo từng phần:

1. **Lập bản đồ hiện trạng:** ghi lại API metrics, registry, binder, exporter, dashboard và các metric quan trọng đang dùng.
2. **Chọn nguồn chuẩn cho từng đại lượng:** xác định metric nào do Micrometer, OTel instrumentation, JMX hoặc adapter tạo.
3. **Thử bridge trên một dịch vụ:** tích hợp một registry hoặc shim, rồi so sánh dữ liệu trước và sau chuyển đổi.
4. **Chuẩn hóa Resource và thuộc tính:** thống nhất `service.name`, phiên bản, môi trường, tên metric, đơn vị và tag.
5. **Kiểm soát đường xuất:** quyết định dữ liệu đi qua OTel SDK hay registry exporter trực tiếp; tắt đường trùng sau khi xác nhận đường mới hoạt động.
6. **Mở rộng có giám sát:** triển khai sang các dịch vụ khác, theo dõi dropped measurements, export failures, cardinality và chi phí lưu trữ.

Không cần thay API của tất cả thư viện trong một lần triển khai. Bridge và shim tạo đường chuyển tiếp để ứng dụng tiếp tục sử dụng instrumentation hiện có trong khi hệ thống quan sát dần thống nhất trên OpenTelemetry. Khi thư viện được nâng cấp hoặc mã cũ được refactor, có thể thay từng phần bằng OpenTelemetry API hoặc instrumentation native.

## 12. Nguyên tắc lựa chọn

Khi đã có số liệu trong thư viện Java, hãy bắt đầu từ nguồn đo và API đang cung cấp nó. Dùng instrumentation tự động khi cần quan sát lời gọi thư viện được hỗ trợ; dùng binder khi cần đọc metric của thành phần; dùng registry bridge khi muốn đưa meter Micrometer vào OpenTelemetry SDK; dùng shim khi cần giữ API cũ trong giai đoạn chuyển đổi; và dùng exporter khi cần vận chuyển dữ liệu tới Collector hoặc backend.

Một kiến trúc tốt giữ được ý nghĩa, đơn vị, Resource và thuộc tính của phép đo, đồng thời có một đường xuất dễ vận hành. Bridge hoặc shim chỉ có ích khi chuyển đổi đúng loại dữ liệu, đúng chiều và không tạo bản sao ngoài ý muốn. Khi những điều kiện đó được bảo đảm, các số liệu sẵn có của JVM, Spring Boot và thư viện Java có thể cùng tham gia vào hệ thống quan sát OpenTelemetry để giải thích hiệu năng và hành vi của ứng dụng.
