# MeterProvider, Meter và công cụ đo (instrument)

OpenTelemetry Metrics API cung cấp cách thống nhất để ứng dụng Java/Spring Boot ghi nhận số lượng request, số lỗi, thời gian xử lý, số tác vụ đang hoạt động và trạng thái tài nguyên. API được tổ chức quanh ba khái niệm: **MeterProvider**, **Meter** và **instrument**. MeterProvider quản lý việc tạo Meter và là điểm cấu hình cấp cao của metrics SDK; Meter đại diện cho một instrumentation scope; instrument là công cụ cụ thể mà mã ứng dụng dùng để ghi nhận measurement.

Hiểu rõ quan hệ này giúp nhóm phát triển chọn đúng loại instrument, tránh tạo quá nhiều MeterProvider hoặc Meter, đặt tên và unit nhất quán, đồng thời giữ các metrics có thể tổng hợp và truy vấn ở backend. Bài này tập trung vào Metrics API trong OpenTelemetry Java, cách thiết lập SDK cho Spring Boot, chọn Counter, UpDownCounter, Histogram và các observable instruments, cũng như cách quản lý thuộc tính và vòng đời.

## Mô hình MeterProvider → Meter → instrument

Metrics API tách việc khởi tạo pipeline khỏi mã ghi nhận measurement:

- **MeterProvider** là điểm truy cập để tạo Meter. Trong SDK, nó quản lý Resource, Views, MetricReaders và các cấu hình liên quan đến aggregation/export.
- **Meter** đại diện cho instrumentation scope tạo ra metrics. Scope thường xác định thư viện hoặc thành phần mã nguồn đang instrument, có thể kèm version và schema URL.
- **Instrument** mô tả loại phép đo và cách ghi nhận, ví dụ đếm request, đo thời lượng hoặc quan sát số kết nối đang mở.
- **Measurement** là giá trị được ghi tại thời điểm thực thi, thường đi kèm attributes để phân nhóm.

~~~mermaid
flowchart TD
    A["MeterProvider"] --> B["Meter: com.example.orders"]
    A --> C["Meter: com.example.inventory"]
    B --> D["Counter: orders.created"]
    B --> E["Histogram: orders.processing.duration"]
    B --> F["UpDownCounter: orders.in_flight"]
    C --> G["ObservableGauge: inventory.stock.level"]
    D --> H["Measurements + attributes"]
    E --> H
    F --> H
    G --> H
    H --> I["SDK aggregation / Views"]
    I --> J["MetricReader"]
    J --> K["Exporter → Collector / backend"]
~~~

MeterProvider không phải một instrument và Meter cũng không phải nơi lưu từng điểm dữ liệu. Ứng dụng gọi instrument để ghi measurement; SDK tổng hợp measurements theo loại instrument, attributes và cấu hình aggregation, sau đó MetricReader thu thập và chuyển dữ liệu đến exporter.

## MeterProvider: điểm quản lý metrics

Trong một ứng dụng, thường nên có một MeterProvider dùng chung cho các thành phần cần ghi metrics. Khi tự quản lý SDK, có thể cấu hình Resource, MetricReader và exporter rồi gắn MeterProvider vào OpenTelemetrySdk.

Ví dụ gửi metrics qua OTLP/gRPC đến OpenTelemetry Collector:

~~~java
OtlpGrpcMetricExporter metricExporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader metricReader =
    PeriodicMetricReader.builder(metricExporter)
        .setInterval(Duration.ofSeconds(30))
        .build();

Resource resource = Resource.getDefault().merge(
    Resource.create(Attributes.of(
        AttributeKey.stringKey("service.name"), "orders-service",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    ))
);

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(metricReader)
    .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
    .setMeterProvider(meterProvider)
    .build();
~~~

Đây là ví dụ khởi tạo SDK độc lập. Các import cần thiết thuộc OpenTelemetry API/SDK, SDK exporter OTLP và Java time API. Trong ứng dụng Spring Boot, có thể đăng ký OpenTelemetry và MeterProvider dưới dạng bean, rồi inject vào service cần ghi metrics. Nếu Java Agent hoặc Spring Boot starter đã tạo SDK và MeterProvider, hãy sử dụng provider mà integration cung cấp thay vì tạo thêm một provider cạnh tranh.

Resource mô tả nguồn phát telemetry, chẳng hạn service.name, service.version, service.namespace và deployment environment. Những thuộc tính này được gắn vào metrics do MeterProvider quản lý. Resource không phải nơi đặt các giá trị biến thiên theo từng request như order ID hoặc customer ID.

MeterProvider có thể tạo nhiều Meter cho nhiều instrumentation scope. Tuy nhiên, không nên tạo MeterProvider mới cho từng request hoặc từng service method. Việc đó làm pipeline phức tạp, tăng tài nguyên và khiến dữ liệu bị chia thành nhiều nơi quản lý.

## Meter: xác định instrumentation scope

Meter được lấy từ MeterProvider bằng tên scope:

~~~java
Meter meter = openTelemetry.getMeter(
    "com.example.orders",
    "1.4.0"
);
~~~

Tên scope nên xác định thành phần phần mềm tạo metrics, thường là package, thư viện hoặc module. Version giúp người phân tích biết phiên bản instrumentation nào tạo ra dữ liệu. Tên Meter không thay thế service.name:

| Thông tin | Mục đích | Ví dụ |
|---|---|---|
| Resource service.name | Xác định service phát telemetry | orders-service |
| Instrumentation scope name | Xác định thư viện hoặc thành phần tạo metric | com.example.orders |
| Instrumentation scope version | Phiên bản của instrumentation scope | 1.4.0 |
| Instrument name | Xác định đại lượng được đo | orders.created |

Một service có thể có nhiều Meter từ các thư viện khác nhau nhưng thường chia sẻ cùng Resource. Ví dụ HTTP instrumentation, JDBC instrumentation và mã nghiệp vụ đều phát metrics cho cùng orders-service nhưng mỗi scope có thể có tên riêng.

Nên tạo Meter một lần ở constructor, bean hoặc lớp quản lý instrumentation, sau đó tái sử dụng. Không lấy Meter mới trong từng lần xử lý request chỉ để tạo instrument. Instrument cũng nên được tạo một lần và giữ lại để ghi measurement nhiều lần.

## Instrument là gì?

Instrument định nghĩa cách ứng dụng ghi nhận một loại dữ liệu. Loại instrument cần phù hợp với ý nghĩa đại lượng, vì SDK sử dụng loại đó để chọn aggregation và cách xuất metric.

Các loại thường dùng trong Java:

| Instrument | Hướng thay đổi | Cách ghi | Trường hợp phù hợp |
|---|---|---|---|
| Counter | Chỉ tăng | add(value) | Số request, số đơn hàng tạo, số lần lỗi |
| UpDownCounter | Tăng hoặc giảm | add(value) | Số request đang xử lý, số kết nối đang mở, số tác vụ đang chờ |
| Histogram | Ghi các giá trị quan sát | record(value) | Thời lượng request, kích thước payload, thời gian truy vấn |
| ObservableCounter | Chỉ tăng, đọc tại thời điểm thu thập | Callback record(value) | Tổng tích lũy lấy từ hệ thống bên ngoài |
| ObservableUpDownCounter | Có thể tăng hoặc giảm, đọc khi thu thập | Callback record(value) | Số lượng hiện tại lấy từ một nguồn trạng thái |
| ObservableGauge | Giá trị hiện tại, không mang ý nghĩa cộng dồn | Callback record(value) | Mức sử dụng, độ sâu hàng đợi hoặc trạng thái hiện tại |

Counter thích hợp với đại lượng tích lũy đơn điệu. Không dùng Counter để ghi số lượng đang hoạt động vì số đó có thể giảm; hãy dùng UpDownCounter hoặc ObservableGauge tùy cách cập nhật. Histogram phù hợp với phân bố giá trị và percentile; không nên tự tạo một gauge cho mỗi request duration.

Observable instruments đọc trạng thái tại thời điểm SDK thu thập metrics. Callback không chạy ở mỗi request mà chạy theo chu kỳ collection. Vì vậy, callback nên ngắn, không block, không gọi hệ thống bên ngoài chậm và không tạo side effect.

## Tạo Counter để đếm sự kiện

Counter là instrument đồng bộ chỉ tăng. Ví dụ đếm số đơn hàng được tạo:

~~~java
LongCounter ordersCreated = meter.counterBuilder("orders.created")
    .setDescription("Số đơn hàng được tạo thành công")
    .setUnit("{order}")
    .build();
~~~

Khi thao tác nghiệp vụ thành công:

~~~java
ordersCreated.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order.channel"), channel,
        AttributeKey.stringKey("order.type"), orderType
    )
);
~~~

Counter ghi lượng tăng thêm, không ghi giá trị tổng hiện tại. SDK và backend tổng hợp các phép cộng thành metric tích lũy hoặc delta tùy cấu hình reader/exporter. Không gửi giá trị âm vào Counter. Nếu cần đếm lỗi, có thể tạo counter riêng hoặc dùng attribute outcome có miền giá trị nhỏ và ổn định.

Không đặt order ID, user ID, email hoặc URL đầy đủ vào attributes của Counter. Mỗi tổ hợp attribute tạo một chuỗi dữ liệu riêng trong backend; giá trị có độ đa dạng lớn làm tăng cardinality và chi phí lưu trữ. Nếu cần truy vết một đơn hàng cụ thể, dùng trace hoặc log phù hợp thay vì metric dimension.

## UpDownCounter cho số lượng đang hoạt động

UpDownCounter hỗ trợ giá trị tăng và giảm, phù hợp với đại lượng có thể biến động theo thời gian:

~~~java
LongUpDownCounter activeRequests = meter.upDownCounterBuilder(
        "http.server.active_requests")
    .setDescription("Số request đang được xử lý")
    .setUnit("{request}")
    .build();
~~~

Có thể tăng khi bắt đầu xử lý và giảm khi kết thúc:

~~~java
activeRequests.add(1);
try {
    handleRequest();
} finally {
    activeRequests.add(-1);
}
~~~

Đặt thao tác giảm trong finally để số lượng được cập nhật kể cả khi request ném exception. Nếu tăng mà quên giảm, metric sẽ tăng dần và không còn phản ánh số request thực sự đang chạy.

Với ứng dụng đa luồng, UpDownCounter được thiết kế cho việc ghi measurement đồng thời. Tuy nhiên, cần bảo đảm mỗi lần tăng có một lần giảm tương ứng ở cùng ranh giới nghiệp vụ. Nếu giá trị được lấy từ một nguồn trạng thái đã có sẵn, ObservableGauge có thể phù hợp hơn so với việc tự duy trì các phép tăng/giảm.

## Histogram để đo phân bố

Histogram ghi nhận nhiều giá trị của cùng một đại lượng, ví dụ thời lượng xử lý đơn hàng:

~~~java
LongHistogram orderDuration = meter.histogramBuilder(
        "orders.processing.duration")
    .ofLongs()
    .setDescription("Thời gian xử lý một đơn hàng")
    .setUnit("ms")
    .build();
~~~

Đo thời gian bằng monotonic clock của System.nanoTime():

~~~java
long startedAt = System.nanoTime();
try {
    orderService.process(order);
} finally {
    long elapsedNanos = System.nanoTime() - startedAt;
    long elapsedMillis = TimeUnit.NANOSECONDS.toMillis(elapsedNanos);
    orderDuration.record(elapsedMillis);
}
~~~

System.nanoTime() phù hợp để đo khoảng thời gian vì không bị điều chỉnh theo đồng hồ lịch. Nếu cần giữ độ phân giải cao hơn, có thể dùng DoubleHistogram với đơn vị seconds và ghi giá trị giây. Hãy chọn unit nhất quán, ghi rõ trong metadata và tránh trộn millisecond với second trong cùng một metric.

Histogram có thể tổng hợp count, sum và bucket theo cấu hình aggregation hoặc View. Backend có thể dùng dữ liệu này để tính phân vị như p50, p95 và p99. Không nên ghi một measurement cho mỗi request vào metric có attribute request ID; histogram được thiết kế để tổng hợp nhiều quan sát theo nhóm thuộc tính có cardinality thấp.

## Observable instruments để đọc trạng thái khi collection

Observable instrument phù hợp khi ứng dụng đã có một nguồn trạng thái và chỉ cần đọc giá trị khi SDK thu thập. Ví dụ quan sát độ sâu hàng đợi:

~~~java
AtomicLong queueDepth = new AtomicLong();

ObservableLongGauge queueGauge = meter.gaugeBuilder("worker.queue.depth")
    .ofLongs()
    .setDescription("Số tác vụ hiện đang chờ trong hàng đợi")
    .setUnit("{task}")
    .buildWithCallback(measurement -> {
        measurement.record(queueDepth.get());
    });
~~~

Callback được gọi khi MetricReader thu thập metrics. Không cần gọi record() từ mỗi lần enqueue/dequeue; cập nhật queueDepth trong mã quản lý hàng đợi, còn callback chỉ đọc snapshot hiện tại.

Ví dụ ObservableCounter dùng một bộ đếm tích lũy do hệ thống khác quản lý:

~~~java
AtomicLong completedJobs = new AtomicLong();

meter.counterBuilder("worker.jobs.completed")
    .setDescription("Tổng số tác vụ đã hoàn tất")
    .setUnit("{job}")
    .buildWithCallback(measurement ->
        measurement.record(completedJobs.get())
    );
~~~

Chỉ dùng ObservableCounter nếu giá trị quan sát là đơn điệu không giảm trong vòng đời của nguồn dữ liệu. Nếu nguồn có thể giảm hoặc reset, cần chọn loại instrument và cách thể hiện reset phù hợp. Với giá trị hiện tại có thể tăng giảm như số worker đang sống, dùng ObservableUpDownCounter hoặc ObservableGauge theo ý nghĩa của metric.

Callback phải nhanh và không gây thay đổi trạng thái. Tránh truy vấn database, gọi HTTP hoặc khóa lâu trong callback collection vì việc đó có thể làm chậm chu kỳ export và ảnh hưởng ứng dụng. Nếu cần đọc trạng thái tốn kém, cập nhật snapshot định kỳ ở luồng riêng và để callback chỉ đọc snapshot.

## Attributes: phân nhóm measurement

Attributes cung cấp chiều phân tích cho metric, chẳng hạn method HTTP, status class, loại đơn hàng hoặc vùng triển khai. Cùng một instrument có thể ghi nhiều measurement với các bộ attributes khác nhau:

~~~java
ordersCreated.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("order.channel"), "web",
        AttributeKey.stringKey("order.type"), "standard"
    )
);
~~~

Attributes nên có số lượng giá trị hữu hạn và ổn định. Ví dụ order.channel có thể chỉ gồm web, mobile và partner; order.type có thể gồm standard và express. Các giá trị như request ID, trace ID, customer ID, email, địa chỉ IP hoặc URL có path động thường tạo cardinality cao hoặc chứa dữ liệu nhạy cảm.

Một số nguyên tắc:

- Chọn attribute phản ánh chiều phân tích thật sự cần dùng.
- Dùng kiểu dữ liệu và tên attribute nhất quán theo Semantic Conventions khi có quy ước chuẩn.
- Giới hạn miền giá trị; chuẩn hóa route thành route template thay vì URL đầy đủ.
- Không ghi dữ liệu cá nhân hoặc secret vào metric attributes.
- Tránh thêm attribute chỉ để phân biệt từng request.
- Đánh giá cardinality trước khi thêm dimension mới vào metric production.

Nếu metric có nhiều attribute, số time series có thể tăng theo tích số tổ hợp giá trị của từng attribute. Ví dụ 10 route, 5 method và 6 status group có thể tạo tối đa 300 tổ hợp trước khi tính thêm Resource dimensions. Cần giữ tập dimensions nhỏ và có chủ đích.

## Instrument name, description và unit

Tên instrument nên mô tả đại lượng, không mô tả cách triển khai. Ưu tiên tên ngắn, rõ nghĩa và tuân theo Semantic Conventions nếu metric thuộc một domain đã được chuẩn hóa.

| Thành phần | Mục đích | Ví dụ |
|---|---|---|
| Name | Định danh đại lượng | orders.processing.duration |
| Description | Giải thích đại lượng và cách diễn giải | Thời gian xử lý một đơn hàng |
| Unit | Đơn vị vật lý hoặc đơn vị đếm | ms, s, By, {order} |
| Attributes | Các chiều phân tích | order.type, order.channel |

Không dùng cùng một tên metric cho hai đại lượng có ý nghĩa hoặc unit khác nhau. Không ghi số byte nhưng khai báo unit là ms. Khi thay đổi tên hoặc unit, cần xem đó là thay đổi hợp đồng dữ liệu và cập nhật dashboard, alert, query cùng consumer.

## Instrumentation scope không phải service identity

Một ứng dụng Spring Boot có thể có Meter từ mã nghiệp vụ, thư viện HTTP, JDBC và framework. Resource xác định service phát telemetry, trong khi instrumentation scope xác định thành phần tạo metric.

Ví dụ:

~~~java
Meter ordersMeter = openTelemetry.getMeter(
    "com.example.orders",
    "1.4.0"
);

Meter jdbcMeter = openTelemetry.getMeter(
    "io.opentelemetry.jdbc",
    "2.10.0"
);
~~~

Hai Meter có thể cùng phát metrics với Resource service.name là orders-service nhưng có scope name/version khác nhau. Điều này giúp phân biệt nguồn instrument trong backend mà không phải gắn tên thư viện vào mọi metric attribute.

## Views và aggregation

Instrument xác định loại phép đo, còn View cho phép SDK điều chỉnh cách metric được thu thập và xuất. Tùy SDK, View có thể:

- Chọn instrument theo tên hoặc instrumentation scope.
- Đổi tên metric đầu ra hoặc description.
- Chọn aggregation, ví dụ explicit histogram buckets.
- Giới hạn tập attributes được giữ lại.

Ví dụ một histogram thời lượng có thể cần bucket tập trung quanh ngưỡng latency của hệ thống. Nếu chỉ dùng bucket mặc định mà không phù hợp phân bố thực tế, p95/p99 có thể khó phân tích. Hãy chọn bucket theo SLO và đặc điểm lưu lượng, đồng thời kiểm soát số lượng chuỗi dữ liệu.

View không thay thế việc chọn đúng instrument. Không nên dùng View để biến Counter thành đại lượng có thể giảm hoặc để che một thiết kế metric sai ý nghĩa. Chọn instrument đúng ngay từ API, rồi dùng View để kiểm soát aggregation và tập thuộc tính.

## Tích hợp Meter trong Spring Boot

Một cách tổ chức phổ biến là đăng ký Meter hoặc instrument như bean dùng chung:

~~~java
@Configuration
public class MetricsConfiguration {

    @Bean
    public OrderMetrics orderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.orders",
            "1.4.0"
        );
        return new OrderMetrics(meter);
    }
}
~~~

Lớp quản lý instrument:

~~~java
public class OrderMetrics {
    private final LongCounter ordersCreated;

    public OrderMetrics(Meter meter) {
        this.ordersCreated = meter.counterBuilder("orders.created")
            .setDescription("Số đơn hàng được tạo thành công")
            .setUnit("{order}")
            .build();
    }

    public void recordCreated(String channel) {
        ordersCreated.add(1, Attributes.of(
            AttributeKey.stringKey("order.channel"), channel
        ));
    }
}
~~~

Service nghiệp vụ chỉ gọi recordCreated() sau khi giao dịch tạo đơn đã hoàn tất thành công. Cách này giữ logic nghiệp vụ tách khỏi chi tiết cấu hình exporter và MeterProvider. Trong ứng dụng dùng Java Agent hoặc Spring Boot starter, inject OpenTelemetry instance mà integration đã cấu hình.

Tránh khởi tạo MeterProvider hoặc instrument trong mỗi lần gọi controller/service. Khởi tạo một lần khi ứng dụng khởi động, tái sử dụng trong suốt vòng đời và để SDK quản lý collection/export.

## Vòng đời và shutdown

MeterProvider thường sống cùng vòng đời ứng dụng. Khi ứng dụng dừng, cần đóng SDK/provider để reader có cơ hội flush dữ liệu còn chờ và giải phóng tài nguyên exporter.

Với Spring, có thể quản lý provider bằng bean có lifecycle hoặc phương thức shutdown phù hợp. Nếu tự tạo SdkMeterProvider, gọi close() khi ứng dụng dừng theo đúng cơ chế của phiên bản SDK. Không đóng MeterProvider sau từng request hoặc khi một service method kết thúc.

Observable instruments có callback gắn với instrument. Nếu API/version cho phép đóng hoặc hủy đăng ký callback, hãy quản lý vòng đời callback cùng component sở hữu nó; không đăng ký callback lặp lại mỗi lần request.

## Kiểm thử Metrics API

Nên kiểm thử instrument ở cấp hành vi:

- Counter tăng đúng số lượng khi nghiệp vụ thành công và không tăng khi giao dịch thất bại trước commit.
- UpDownCounter tăng khi bắt đầu và giảm trong finally.
- Histogram ghi đúng đơn vị và giá trị thời lượng.
- Observable callback trả về snapshot hiện tại, không tạo side effect.
- Attributes có tên, kiểu và miền giá trị mong đợi.
- Resource và instrumentation scope được gắn đúng.
- View không làm mất dimensions cần thiết và aggregation phù hợp.

Có thể dùng InMemoryMetricReader trong module kiểm thử của OpenTelemetry Java SDK để thu metrics mà không cần kết nối backend. Test tạo MeterProvider với reader trong bộ nhớ, ghi measurement, gọi collection rồi kiểm tra MetricData, datapoints, attributes và aggregation. API cụ thể của test reader phụ thuộc phiên bản SDK; cần dùng artifact testing cùng version line với SDK đang kiểm thử.

## Những lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không thấy metric ở backend | Chưa đăng ký MetricReader/exporter hoặc SDK không phải provider đang được instrument dùng | Kiểm tra MeterProvider, reader, exporter và OpenTelemetry instance |
| Metric bị chia thành nhiều nhóm | Tên instrument, unit hoặc attributes không nhất quán | Chuẩn hóa name, unit và dimensions |
| Cardinality tăng mạnh | Có request ID, user ID hoặc URL động trong attributes | Loại bỏ dimension biến thiên cao và dùng trace/log để điều tra chi tiết |
| Số request đang hoạt động tăng mãi | UpDownCounter tăng nhưng không giảm ở nhánh lỗi | Đặt phép giảm trong finally và kiểm thử exception |
| Histogram không thể hiện latency tail | Unit hoặc bucket không phù hợp | Chọn unit nhất quán và cấu hình View/bucket theo SLO |
| Observable callback làm chậm export | Callback block, gọi mạng hoặc truy vấn database | Dùng snapshot đã cập nhật sẵn và callback chỉ đọc nhanh |
| Tạo nhiều MeterProvider | Khởi tạo provider ở nhiều component hoặc theo request | Dùng một provider được quản lý ở cấp ứng dụng |
| Metrics trùng lặp | Java Agent, starter và SDK thủ công cùng instrument một đại lượng | Xác định một cơ chế sở hữu và tránh tạo pipeline trùng |

## Checklist thiết kế Metrics API

- Một MeterProvider được quản lý ở cấp ứng dụng và có MetricReader/exporter phù hợp.
- Meter được tạo theo instrumentation scope ổn định, có version khi cần.
- Instrument được tạo một lần và tái sử dụng.
- Counter chỉ dùng cho đại lượng tích lũy đơn điệu.
- UpDownCounter dùng cho đại lượng có thể tăng/giảm.
- Histogram dùng để ghi phân bố các giá trị như thời lượng hoặc kích thước.
- Observable instruments chỉ đọc snapshot nhanh khi collection.
- Tên, description và unit phản ánh đúng đại lượng.
- Attributes có cardinality thấp, không chứa secret hoặc dữ liệu cá nhân.
- Resource mô tả service; instrumentation scope mô tả thành phần tạo metric.
- Views và aggregation được cấu hình theo nhu cầu phân tích/SLO.
- Kiểm thử success, failure, concurrency, callback và shutdown.
- Không tạo MeterProvider hoặc callback lặp theo request.

MeterProvider quản lý pipeline metrics và tạo các Meter; Meter xác định instrumentation scope; instrument định nghĩa cách ghi measurement. Chọn đúng loại Counter, UpDownCounter, Histogram hoặc observable instrument giúp dữ liệu có ý nghĩa và được tổng hợp phù hợp. Khi kết hợp Resource, scope, attributes, unit và MetricReader nhất quán, ứng dụng Java/Spring Boot có thể phát metrics dễ phân tích, kiểm soát cardinality và vận hành ổn định qua Collector đến backend.
