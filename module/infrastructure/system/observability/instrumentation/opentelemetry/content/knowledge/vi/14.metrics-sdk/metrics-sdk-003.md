# Thay đổi tên, mô tả và bộ thuộc tính qua View

OpenTelemetry Metrics SDK cho phép ứng dụng phát các phép đo bằng Counter, Histogram, Gauge và các instrument khác. Instrument được tạo trong code với tên, đơn vị và mô tả; mỗi lần ghi measurement có thể kèm attributes để phân nhóm dữ liệu. Khi metric đi vào production, tên hoặc tập thuộc tính ban đầu đôi khi không phù hợp với nhu cầu truy vấn, quy ước của nền tảng hoặc giới hạn cardinality.

**View** là cơ chế cấu hình cách SDK tạo metric stream từ instrument. Một View có thể thay đổi tên và mô tả của stream, chọn aggregation và lọc tập attribute keys được giữ lại. Nhờ đó, nhóm nền tảng có thể điều chỉnh dữ liệu metric tập trung mà không phải sửa mọi nơi đang ghi measurement. View áp dụng cho metrics; nó không đổi span attributes, log attributes hay Resource identity.

## 1. Instrument và metric stream

Instrument là API mà code ứng dụng gọi để ghi measurement. Ví dụ, `DoubleHistogram` ghi thời lượng xử lý đơn hàng và nhận attributes tại thời điểm record.

Metric stream là dữ liệu được SDK tổng hợp và export cho backend. Một instrument có thể tạo một hoặc nhiều stream tùy cấu hình View. View có thể đổi tên stream và chọn attributes dùng để phân biệt các chuỗi thời gian.

~~~mermaid
flowchart LR
    A["Application code"] --> B["Instrument<br/>app.orders.processing.duration"]
    B --> C["InstrumentSelector"]
    C --> D["View"]
    D --> E["Stream name + description"]
    D --> F["Aggregation"]
    D --> G["Attribute key filter"]
    E --> H["MetricReader / Exporter"]
    F --> H
    G --> H
    H --> I["Collector / Backend"]
~~~

Ví dụ, code vẫn ghi vào instrument `app.orders.processing.duration` nhưng View đổi tên stream xuất ra thành `app.orders.processing.duration.by_operation`. View cũng có thể đặt mô tả dễ hiểu hơn và chỉ giữ các keys như `app.operation`, `app.outcome`.

View thay đổi cấu hình stream trong SDK. Nó không tự đổi tên method hoặc biến instrument trong source code, và cũng không tự sửa tên các metric đã được lưu ở backend.

## 2. View và InstrumentSelector

Để đăng ký View, SDK dùng hai thành phần:

- **InstrumentSelector:** xác định instrument nào sẽ được View áp dụng.
- **View:** định nghĩa metric stream được tạo từ instrument đó.

Selector có thể lọc theo descriptor của instrument như tên, loại, đơn vị hoặc mô tả. Nếu selector chỉ định tên và loại, View chỉ áp dụng cho instrument khớp các điều kiện đó.

Ví dụ selector cho Histogram:

~~~java
InstrumentSelector selector =
    InstrumentSelector.builder()
        .setName("app.orders.processing.duration")
        .setType(InstrumentType.HISTOGRAM)
        .build();
~~~

Không nên tạo selector quá rộng nếu View đổi tên stream hoặc thay đổi aggregation. Một selector khớp nhiều instrument có thể tác động ngoài dự kiến đến các metric khác.

## 3. Đổi tên metric stream bằng View

Tên instrument được chọn trong code cần ổn định và có ý nghĩa đối với người viết instrumentation. Tên stream có thể được điều chỉnh cho phù hợp với quy ước của hệ thống quan sát.

~~~java
View orderDurationView = View.builder()
    .setName("app.orders.processing.duration.by_operation")
    .build();
~~~

Khi View này được áp dụng cho instrument khớp selector, stream được export sử dụng tên mới. Code ghi measurement vẫn dùng tên instrument ban đầu.

Đổi tên stream hữu ích khi:

- Chuẩn hóa tên metric qua nhiều service.
- Bổ sung phạm vi để phân biệt stream.
- Duy trì tên backend ổn định trong khi source instrumentation đang được chuyển đổi.
- Tạo một stream riêng cho mục đích dashboard hoặc cảnh báo.

Tên mới nên tuân theo quy ước đặt tên metric của nền tảng và tránh đưa giá trị động vào tên. Tên metric là metadata của stream, không phải nơi chứa route ID, customer ID hoặc request ID.

Nếu nhiều View cùng khớp một instrument, SDK có thể tạo nhiều stream từ cùng nguồn measurement. Khi làm vậy, hãy đặt tên stream riêng biệt và kiểm tra xem các stream có tạo dữ liệu trùng hoặc tăng chi phí không cần thiết hay không.

## 4. Đổi mô tả metric stream

Mô tả giúp người đọc hiểu metric đo điều gì, đơn vị ra sao và nên dùng trong tình huống nào. Một metric có tên đúng nhưng mô tả mơ hồ vẫn dễ bị sử dụng sai trong dashboard hoặc alert.

Có thể đặt mô tả qua View:

~~~java
View orderDurationView = View.builder()
    .setName("app.orders.processing.duration.by_operation")
    .setDescription(
        "Thời lượng xử lý đơn hàng theo loại operation và kết quả"
    )
    .build();
~~~

Mô tả nên trả lời:

- Measurement biểu diễn điều gì?
- Giá trị được ghi nhận ở ranh giới nào?
- Đơn vị là gì?
- Attributes nào có thể dùng để phân nhóm?
- Có giới hạn hoặc cách diễn giải nào cần biết?

Ví dụ, mô tả của histogram thời lượng cần nói rõ giá trị được ghi bằng giây hay mili giây. Không nên ghi mô tả chung như "order metric" hoặc "application duration" nếu người vận hành không thể hiểu phạm vi đo.

Nếu instrument đã có description trong builder, View có thể cung cấp description cho stream được tạo. Hãy thống nhất cách đặt mô tả giữa instrumentation và cấu hình View để tránh metadata mâu thuẫn.

## 5. Lọc bộ attribute keys

Mỗi measurement có thể chứa attributes như operation, outcome, route, tenant hoặc dependency. Tổ hợp các giá trị attribute tạo ra các time series riêng. Nếu giữ quá nhiều key hoặc key có giá trị gần như duy nhất, số chuỗi thời gian có thể tăng rất nhanh.

View có thể dùng attribute filter để chọn những key được giữ trong metric stream. Một allowlist rõ ràng giúp stream chỉ còn dimensions có giá trị phân tích.

Ví dụ View giữ hai key:

~~~java
Set<AttributeKey<?>> allowedKeys = Set.of(
    AttributeKey.stringKey("app.operation"),
    AttributeKey.stringKey("app.outcome")
);

View orderDurationView = View.builder()
    .setName("app.orders.processing.duration.by_operation")
    .setDescription(
        "Thời lượng xử lý đơn hàng theo operation và outcome"
    )
    .setAttributeFilter(allowedKeys::contains)
    .build();
~~~

Trong ví dụ, các attributes khác trên measurement không được đưa vào stream này. Các key còn lại vẫn có thể được dùng bởi những View khác khớp instrument, nếu cấu hình tạo stream riêng.

Allowlist hữu ích khi muốn:

- Giữ `app.operation` để phân biệt `validate`, `reserve` và `confirm`.
- Giữ `app.outcome` để phân biệt `success` và `failure`.
- Bỏ `request.id`, `user.id` hoặc giá trị không cần cho tổng hợp.
- Giảm số tổ hợp attributes và làm dashboard dễ đọc hơn.

Attribute filter chọn key; nó không đổi tên key, không thay giá trị và không che dữ liệu nhạy cảm. Nếu cần chuẩn hóa hoặc chuyển đổi giá trị, hãy làm tại instrumentation trước khi record hoặc dùng processor phù hợp ở tầng telemetry.

## 6. Lọc attributes và kiểm soát cardinality

Cardinality của metric là số tổ hợp giá trị attributes có thể tạo thành các time series riêng. Một metric có 3 giá trị operation, 2 outcome và 5 region có thể tạo tối đa 30 tổ hợp nếu các chiều kết hợp đầy đủ.

| Attribute key | Ví dụ giá trị | Cardinality | Đánh giá |
|---|---|---:|---|
| `app.operation` | `validate`, `reserve`, `confirm` | Thấp | Thường phù hợp |
| `app.outcome` | `success`, `failure` | Thấp | Thường phù hợp |
| `http.request.method` | `GET`, `POST`, `PUT` | Thấp | Thường phù hợp |
| `http.route` | `/orders/{id}` | Thấp nếu dùng route template | Phù hợp khi chuẩn hóa |
| `user.id` | ID người dùng | Rất cao | Tránh làm metric dimension |
| `request.id` | ID duy nhất mỗi request | Gần như duy nhất | Không giữ trong metric stream |
| `url.full` | URL có query và ID | Có thể rất cao | Tránh dùng trực tiếp |

Lọc key có cardinality cao giúp giảm số series, nhưng chỉ lọc key là chưa đủ. Một key có thể có cardinality cao dù tên của nó có vẻ hợp lý. Ví dụ `http.route` chỉ có cardinality thấp khi giá trị là route template; nếu instrumentation ghi URL đầy đủ với ID động thì số giá trị vẫn tăng theo request.

View cũng không phải cơ chế redaction. Nếu attributes có token, email hoặc thông tin cá nhân, hãy ngăn chúng được tạo hoặc lọc chúng trước khi rời ứng dụng. Không xem việc loại key khỏi một metric stream là bảo đảm dữ liệu đó đã bị xóa khỏi mọi signal.

## 7. Đăng ký View trong SdkMeterProvider

View được đăng ký trên `SdkMeterProvider.Builder` bằng `registerView(selector, view)`. Cấu hình cần được thiết lập trước khi build provider và trước khi ứng dụng bắt đầu ghi metrics.

Ví dụ hoàn chỉnh cho một histogram:

~~~java
Set<AttributeKey<?>> allowedKeys = Set.of(
    AttributeKey.stringKey("app.operation"),
    AttributeKey.stringKey("app.outcome")
);

InstrumentSelector selector =
    InstrumentSelector.builder()
        .setName("app.orders.processing.duration")
        .setType(InstrumentType.HISTOGRAM)
        .build();

View view = View.builder()
    .setName("app.orders.processing.duration.by_operation")
    .setDescription(
        "Thời lượng xử lý đơn hàng theo operation và outcome"
    )
    .setAttributeFilter(allowedKeys::contains)
    .setAggregation(
        Aggregation.explicitBucketHistogram(
            List.of(0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)
        )
    )
    .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerView(selector, view)
        .registerMetricReader(
            PeriodicMetricReader.builder(metricExporter)
                .setInterval(Duration.ofSeconds(30))
                .build()
        )
        .build();
~~~

Ví dụ dùng histogram boundaries theo giây. Hãy chọn bucket phù hợp với phân phối latency và SLO thực tế; các con số chỉ mang tính minh họa.

Các bước trong cấu hình:

1. Tạo allowlist attribute keys.
2. Chọn instrument bằng tên và loại.
3. Định nghĩa tên, mô tả, bộ attributes và aggregation của stream.
4. Đăng ký View với provider builder.
5. Đăng ký MetricReader để SDK export dữ liệu định kỳ.
6. Build provider và chia sẻ provider đó cho các module dùng chung.

Nếu không đăng ký View nào khớp instrument, SDK sử dụng cấu hình mặc định cho instrument đó. Không cần tạo View cho mọi instrument nếu không có nhu cầu thay đổi stream.

## 8. Ghi measurement bằng instrument name gốc

Code ứng dụng tiếp tục dùng tên instrument gốc khi lấy Meter và tạo Histogram:

~~~java
Meter meter = openTelemetry.getMeter(
    "com.example.orders",
    "2.1.0"
);

DoubleHistogram processingDuration =
    meter.histogramBuilder("app.orders.processing.duration")
        .setDescription("Thời lượng xử lý một operation của đơn hàng")
        .setUnit("s")
        .ofDoubles()
        .build();

void recordProcessing(
        String operation,
        String outcome,
        double elapsedSeconds) {

    Attributes attributes = Attributes.of(
        AttributeKey.stringKey("app.operation"), operation,
        AttributeKey.stringKey("app.outcome"), outcome,
        AttributeKey.stringKey("request.id"), currentRequestId()
    );

    processingDuration.record(elapsedSeconds, attributes);
}
~~~

View lọc `request.id` khỏi stream đã đăng ký. Metric backend chỉ nhận các dimensions được View giữ lại cho stream đó. Instrumentation vẫn có thể tạo measurement với attributes khác; View quyết định bộ attributes của stream.

Nếu cần `request.id` để điều tra từng request, trace hoặc log thường là nơi phù hợp hơn metrics. Không giữ ID duy nhất trong metric chỉ để có thể tìm một request cụ thể.

## 9. View thay đổi stream, không thay đổi mọi metadata của SDK

View hoạt động trong phạm vi metric stream được tạo từ instrument. Cần phân biệt các loại metadata:

| Thành phần | Vai trò | View có thay đổi không? |
|---|---|---|
| Instrument name | Tên code dùng để tạo instrument | Có thể đổi tên stream xuất ra; tên instrument trong code giữ nguyên |
| Stream description | Mô tả metric stream | Có |
| Stream aggregation | Cách SDK tổng hợp measurement | Có |
| Stream attribute keys | Các key dùng để phân biệt series | Có thể lọc bằng attribute filter |
| Instrumentation scope | Tên và phiên bản thư viện/module tạo instrument | Không |
| Resource attributes | Định danh service, version, environment | Không |
| Span attributes | Metadata của trace span | Không |
| Log attributes | Metadata của log record | Không |
| Metric unit | Đơn vị measurement do instrument khai báo | Không nên dùng View để đổi ý nghĩa hoặc đơn vị |

Không đổi đơn vị bằng cách chỉ đổi tên hoặc mô tả View. Nếu measurement được ghi bằng giây, stream phải tiếp tục có semantics là giây. Muốn đổi đơn vị, hãy đổi cách ghi hoặc chuyển đổi giá trị ở nơi có chủ đích và kiểm thử.

## 10. View và aggregation

Ngoài tên, mô tả và attribute keys, View còn có thể thay đổi aggregation. Ví dụ, histogram có thể dùng explicit bucket boundaries phù hợp với latency; một instrument không cần export có thể được drop bằng aggregation tương ứng nếu SDK hỗ trợ.

Aggregation ảnh hưởng cách measurement được tổng hợp, không thay đổi sự kiện nghiệp vụ đã xảy ra. Khi thay đổi aggregation, dashboard và alert có thể cần cập nhật vì các điểm dữ liệu hoặc bucket được export có thể khác trước.

Không nên thay đổi aggregation chỉ để làm metric trông đẹp hơn. Hãy chọn theo câu hỏi vận hành:

- Counter phù hợp để đếm sự kiện tích lũy.
- UpDownCounter phù hợp với giá trị có thể tăng và giảm như số tác vụ đang hoạt động.
- Histogram phù hợp để quan sát phân phối như latency hoặc payload size.
- Observable instruments phù hợp khi SDK thu thập giá trị qua callback.

View có thể giúp chuẩn hóa aggregation cho các instrument khớp selector. Cần bảo đảm loại aggregation tương thích với instrument type.

## 11. Nhiều View cùng khớp một instrument

Một instrument có thể được chọn bởi nhiều View. Điều này có thể tạo các stream khác nhau từ cùng measurement, ví dụ một stream chỉ giữ `app.operation` cho dashboard tổng quan và một stream giữ cả `app.operation` lẫn `app.outcome` cho phân tích lỗi.

Ví dụ đăng ký nhiều View:

~~~java
SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerView(
            selector,
            View.builder()
                .setName("app.orders.duration.by_operation")
                .setAttributeFilter(key ->
                    key.equals(AttributeKey.stringKey("app.operation")))
                .build()
        )
        .registerView(
            selector,
            View.builder()
                .setName("app.orders.duration.by_operation_outcome")
                .setAttributeFilter(key ->
                    key.equals(AttributeKey.stringKey("app.operation"))
                        || key.equals(AttributeKey.stringKey("app.outcome")))
                .build()
        )
        .build();
~~~

Nhiều stream tăng số lượng metric được export và có thể tăng chi phí ingest. Tên stream cần duy nhất trong phạm vi backend và phải có mục đích sử dụng rõ ràng. Tránh tạo các View gần như giống nhau nhưng không có dashboard, alert hoặc câu hỏi vận hành cụ thể.

## 12. Tích hợp với Spring Boot

Nếu ứng dụng tự quản lý OpenTelemetry SDK, có thể cấu hình `SdkMeterProvider` ở cấp Spring context và đăng ký View trước khi các service lấy Meter.

Ví dụ cấu trúc bean:

~~~java
@Configuration
public class MetricsConfiguration {

    @Bean(destroyMethod = "close")
    SdkMeterProvider sdkMeterProvider(
            MetricExporter metricExporter) {

        InstrumentSelector selector =
            InstrumentSelector.builder()
                .setName("app.orders.processing.duration")
                .setType(InstrumentType.HISTOGRAM)
                .build();

        View view = View.builder()
            .setName("app.orders.processing.duration.by_operation")
            .setDescription(
                "Thời lượng xử lý đơn hàng theo operation"
            )
            .setAttributeFilter(key ->
                key.equals(AttributeKey.stringKey("app.operation")))
            .build();

        return SdkMeterProvider.builder()
            .registerView(selector, view)
            .registerMetricReader(
                PeriodicMetricReader.builder(metricExporter).build()
            )
            .build();
    }
}
~~~

Trong ứng dụng đầy đủ, `MetricExporter` cần được tạo từ cấu hình endpoint, protocol và bảo mật của môi trường. Provider nên là bean singleton và được đóng khi Spring context dừng để flush dữ liệu đang chờ và giải phóng tài nguyên.

Nếu Java Agent hoặc Spring Boot starter đã sở hữu SDK, không tạo một `SdkMeterProvider` thứ hai chỉ để đăng ký View. Hãy dùng cơ chế cấu hình View mà agent/starter đang hỗ trợ hoặc cấu hình SDK tập trung theo cách triển khai được chọn. Có nhiều MeterProvider độc lập có thể khiến metric bị chia thành nhiều pipeline và Resource không nhất quán.

## 13. View không thay thế Resource và MetricReader

View điều chỉnh stream được tạo từ instrument. Resource xác định service hoặc process tạo telemetry; MetricReader quyết định cách thu thập và chuyển dữ liệu đến exporter.

Một pipeline metrics thường gồm:

1. Ứng dụng ghi measurement qua Meter và instruments.
2. View chọn instrument và cấu hình metric stream.
3. Aggregation tổng hợp các measurement theo attributes còn lại.
4. MetricReader thu thập dữ liệu theo chu kỳ hoặc cơ chế phù hợp.
5. Exporter chuyển metric đến Collector hoặc backend.

Resource nên có các thuộc tính như `service.name`, `service.version` và deployment environment. View không thay thế các thuộc tính Resource này. MetricReader/exporter cũng không tự lọc attributes theo ý nghĩa View; View được áp dụng trong SDK khi cấu hình stream.

Nếu dùng OTLP exporter, cần xác định endpoint, protocol, TLS, timeout và chu kỳ export theo hạ tầng. Không hardcode credentials trong source code.

## 14. Các lỗi thường gặp khi dùng View

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Backend vẫn thấy tên instrument cũ | View không khớp selector hoặc provider khác đang export | Kiểm tra name/type selector và provider thực sự được dùng |
| View không đổi description | View chưa đăng ký hoặc instrument được tạo từ pipeline khác | Đăng ký trước khi build provider và kiểm tra stream metadata |
| Attributes không bị lọc | Attribute filter không khớp key hoặc View không match instrument | Kiểm tra chính xác AttributeKey và selector |
| Metric biến mất | View dùng aggregation drop hoặc selector match ngoài dự kiến | Kiểm tra View và InstrumentSelector |
| Cardinality vẫn cao | Key còn giữ có giá trị động hoặc có View khác giữ thêm key | Chuẩn hóa giá trị và kiểm tra mọi View match |
| Dashboard không còn dữ liệu sau rename | Query vẫn dùng tên metric cũ | Cập nhật dashboard, alert và recording rule |
| Metric bị nhân đôi | Nhiều View tạo stream hoặc nhiều provider export cùng instrument | Kiểm tra số View, provider và exporter |
| Resource bị khác nhau | Có nhiều MeterProvider hoặc cấu hình Resource không thống nhất | Dùng một provider cấp ứng dụng hoặc cấu hình rõ từng pipeline |

Khi thay đổi tên stream, cần cập nhật truy vấn ở dashboard, alert, SLO và tài liệu vận hành. Trong giai đoạn chuyển đổi, có thể cần giữ stream cũ và stream mới song song trong thời gian giới hạn, nhưng cần tính đến chi phí và tránh tạo dữ liệu trùng ngoài ý muốn.

## 15. Kiểm thử View trước khi triển khai

Nên kiểm tra View bằng exporter hoặc reader phù hợp với test để xác nhận metadata và attributes thực sự được thay đổi như mong muốn.

Quy trình kiểm thử:

1. Tạo một `SdkMeterProvider` test và đăng ký View.
2. Tạo instrument bằng tên gốc khớp selector.
3. Record measurement với cả attributes được allowlist và attributes cần loại.
4. Thu thập metric qua reader hoặc exporter test.
5. Xác nhận stream name và description đúng với View.
6. Xác nhận chỉ các attribute keys được cho phép xuất hiện.
7. Record thêm nhiều giá trị khác nhau để kiểm tra cardinality sau lọc.
8. Tạo một instrument không khớp selector và xác nhận nó vẫn dùng cấu hình mặc định.
9. Kiểm tra nhiều View cùng match không tạo tên stream trùng.
10. Đóng provider để xác minh lifecycle và flush.

Trong test, cần dùng đúng metric name mà instrument tạo và đúng stream name sau View. Hai tên này có thể khác nhau. Nếu test chỉ truy vấn tên instrument gốc, có thể kết luận nhầm rằng View không hoạt động.

## 16. Checklist thiết kế View

- [ ] Selector xác định đúng instrument theo tên và loại.
- [ ] Tên stream mới ổn định và không chứa giá trị động.
- [ ] Description giải thích rõ ý nghĩa và đơn vị của metric.
- [ ] Attribute filter giữ đúng các dimensions cần cho dashboard và alert.
- [ ] Không giữ request ID, user ID hoặc key có cardinality cao nếu không có lý do rõ ràng.
- [ ] Không xem View là cơ chế redaction dữ liệu nhạy cảm.
- [ ] Aggregation tương thích với instrument type và câu hỏi vận hành.
- [ ] Nhiều View cùng match có tên stream riêng và mục đích cụ thể.
- [ ] View được đăng ký trước khi build MeterProvider.
- [ ] Spring quản lý MeterProvider theo lifecycle cấp ứng dụng nếu tự khởi tạo SDK.
- [ ] Không tạo MeterProvider thứ hai khi Agent/starter đã sở hữu SDK.
- [ ] Dashboard, alert, SLO và truy vấn backend được cập nhật khi rename.
- [ ] Có kiểm thử stream name, description, attribute set và cardinality.

## 17. Kết luận

View cho phép điều chỉnh metric stream tại OpenTelemetry Metrics SDK mà không phải sửa mọi nơi ghi measurement. `InstrumentSelector` chọn instrument cần áp dụng; `View` có thể đổi tên, mô tả, aggregation và lọc tập attribute keys được giữ lại.

Trong Java/Spring Boot, hãy đăng ký View trên `SdkMeterProvider.Builder` trước khi build provider và chia sẻ provider theo lifecycle của ứng dụng. Chọn allowlist attributes theo nhu cầu phân tích, chuẩn hóa các giá trị có cardinality cao và kiểm tra dashboard sau khi đổi tên stream. View là công cụ cấu hình metric stream; Resource, MetricReader, exporter và việc lọc dữ liệu nhạy cảm vẫn cần được thiết kế riêng.
