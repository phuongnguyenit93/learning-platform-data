# Kiểm tra callback, temporality, histogram và tổ hợp thuộc tính

Kiểm thử metrics trong OpenTelemetry cần xác nhận cả cách đo lường lẫn cách SDK thu thập và xuất dữ liệu. Một counter có thể được gọi đúng nhưng không xuất hiện vì chưa đến chu kỳ collection; observable gauge có thể trả về giá trị cũ do callback không được gọi hoặc đọc snapshot sai; histogram có thể có count đúng nhưng bucket boundaries không khớp; và một metric có thể tạo quá nhiều data point do tổ hợp attributes ngoài dự kiến.

Trong Java/Spring Boot, nên kiểm thử theo từng lớp: instrument ghi nhận measurement, callback cung cấp giá trị khi collection, MeterProvider áp dụng View và aggregation, MetricReader thu thập, exporter chọn temporality và chuyển dữ liệu ra ngoài. Dùng reader trong bộ nhớ giúp kiểm tra MetricData một cách xác định trước khi chạy integration test với OTLP Collector hoặc backend.

## 1. Phân biệt instrument, measurement và MetricData

Các khái niệm này nằm ở những thời điểm khác nhau:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| Instrument | API mà code ứng dụng gọi để đo | Counter, Histogram, ObservableGauge |
| Measurement | Một giá trị được ghi vào instrument | request count + route |
| Aggregation | Cách SDK gộp measurement | Sum, LastValue, Histogram |
| MetricReader | Yêu cầu SDK thu thập aggregation | Manual reader hoặc periodic reader |
| MetricData | Dữ liệu đã được thu thập, sẵn sàng export | SumData, GaugeData, HistogramData |
| MetricExporter | Gửi MetricData đến đích | OTLP exporter |

Synchronous instrument như Counter hoặc Histogram ghi measurement ngay khi code gọi `add()` hoặc `record()`. Observable instrument khác ở chỗ ứng dụng đăng ký callback; SDK gọi callback khi collection để lấy snapshot mới nhất.

Vì vậy, test một observable gauge bằng cách chỉ tạo instrument rồi kiểm tra ngay không chứng minh callback đã chạy. Phải thực hiện collection qua reader.

## 2. Thiết lập InMemoryMetricReader cho unit test

OpenTelemetry Java SDK có `InMemoryMetricReader` trong module testing. Reader này cho phép thu thập MetricData trong tiến trình test mà không cần chạy Collector hoặc backend.

Ví dụ khung:

~~~java
import io.opentelemetry.sdk.testing.exporter.InMemoryMetricReader;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.api.metrics.Meter;

InMemoryMetricReader reader = InMemoryMetricReader.create();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerMetricReader(reader)
    .build();

Meter meter = meterProvider.get("com.example.orders", "1.0.0");
~~~

Sau khi ghi measurement hoặc đăng ký callback, gọi `reader.collectAllMetrics()` để yêu cầu collection và nhận các MetricData. Đóng MeterProvider sau test để giải phóng reader và tài nguyên liên quan.

API testing và package có thể thay đổi theo version. Đồng bộ các artifact OpenTelemetry Java bằng BOM và kiểm tra Javadoc của version dự án đang dùng.

## 3. Kiểm tra Counter và Histogram đồng bộ

Với synchronous instrument, measurement được ghi ngay tại thời điểm gọi. Ví dụ:

~~~java
LongCounter requests = meter.counterBuilder("app.requests")
    .setDescription("Number of processed requests")
    .setUnit("{request}")
    .build();

LongHistogram duration = meter.histogramBuilder("app.request.duration")
    .ofLongs()
    .setUnit("ms")
    .build();

Attributes attributes = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "GET",
    AttributeKey.stringKey("http.route"), "/orders/{orderId}"
);

requests.add(1, attributes);
duration.record(42, attributes);
~~~

Test nên xác nhận:

- Metric name, description và unit.
- Data type và aggregation mong đợi.
- Giá trị tổng hợp sau collection.
- Resource và Instrumentation Scope.
- Attribute set của từng data point.
- Không xuất hiện dimension động ngoài dự kiến.

Không chỉ kiểm tra instrument đã được tạo. Cần thu thập MetricData và xác nhận measurement đã đi qua SDK aggregation.

## 4. Observable instrument chỉ cung cấp giá trị khi collection

Observable instrument không nhận measurement theo từng lời gọi nghiệp vụ như Counter. Thay vào đó, callback cung cấp giá trị hiện tại khi reader thu thập metrics.

Ví dụ ObservableLongGauge:

~~~java
AtomicLong activeConnections = new AtomicLong(3);

ObservableLongGauge activeGauge = meter.gaugeBuilder("db.pool.active")
    .ofLongs()
    .setDescription("Active database connections")
    .setUnit("{connection}")
    .buildWithCallback(measurement -> {
        measurement.record(
            activeConnections.get(),
            Attributes.of(
                AttributeKey.stringKey("pool.name"), "primary"
            )
        );
    });
~~~

Callback được gọi trong quá trình collection. Nếu test chưa gọi reader hoặc chưa đến chu kỳ của PeriodicMetricReader, callback có thể chưa chạy.

Trong unit test với InMemoryMetricReader:

1. Đăng ký observable instrument.
2. Đặt giá trị trạng thái ban đầu.
3. Gọi collection.
4. Đọc Gauge MetricData và xác nhận giá trị.
5. Thay đổi trạng thái.
6. Gọi collection lần nữa.
7. Xác nhận giá trị mới được phản ánh.

## 5. Callback phải đọc trạng thái hiện tại, không tích lũy lặp

Callback thường được gọi nhiều lần trong vòng đời ứng dụng. Nó nên đọc snapshot hiện tại và ghi các observation tương ứng, không cộng dồn lại một giá trị mỗi lần callback chạy.

Ví dụ phù hợp:

~~~java
AtomicLong queueDepth = new AtomicLong();

ObservableLongGauge queueGauge = meter.gaugeBuilder("worker.queue.depth")
    .ofLongs()
    .buildWithCallback(measurement ->
        measurement.record(queueDepth.get())
    );
~~~

Ví dụ không phù hợp là callback tự tăng một counter hoặc cộng lại toàn bộ dữ liệu lịch sử vào một observable instrument mỗi lần collection. Điều đó khiến giá trị bị tăng lặp theo số lần reader thu thập.

Với counter đồng bộ, ứng dụng ghi phần tăng bằng `add()`. Với observable gauge, callback báo giá trị snapshot tại thời điểm collection. Chọn instrument theo semantics của dữ liệu, không theo cách thuận tiện để viết test.

## 6. Kiểm tra callback được gọi đúng thời điểm

Một test callback cần phân biệt đăng ký instrument và collection:

~~~java
AtomicInteger callbackCalls = new AtomicInteger();
AtomicLong currentValue = new AtomicLong(7);

meter.gaugeBuilder("worker.active")
    .ofLongs()
    .buildWithCallback(measurement -> {
        callbackCalls.incrementAndGet();
        measurement.record(currentValue.get());
    });

assertEquals(0, callbackCalls.get());

reader.collectAllMetrics();
assertEquals(1, callbackCalls.get());

currentValue.set(9);
reader.collectAllMetrics();
assertEquals(2, callbackCalls.get());
~~~

Ví dụ minh họa kỳ vọng với một lần collection mỗi lần gọi reader. Trong test thực tế, bảo đảm không có reader khác hoặc background collection đồng thời gọi callback, nếu không số lần gọi có thể lớn hơn dự kiến.

Không nên kiểm tra callback bằng cách sleep chờ một khoảng tùy ý. Với manual/in-memory reader, chủ động gọi collection để test có tính xác định hơn.

## 7. Callback phải nhanh, không chặn và an toàn đồng thời

Callback chạy trong đường collection của SDK. Không nên thực hiện HTTP call, query database, chờ lock lâu hoặc tính toán nặng bên trong callback. Một callback chậm có thể làm chậm collection/export của metrics.

Thực hành tốt:

- Đọc từ atomic value hoặc snapshot đã được cập nhật ở luồng nghiệp vụ.
- Không thực hiện I/O trong callback.
- Không giữ lock lâu.
- Tránh sửa đổi shared state trong callback.
- Xử lý dữ liệu đồng thời bằng AtomicLong, immutable snapshot hoặc cơ chế thread-safe.
- Không gọi collection lồng nhau từ callback.
- Đóng observable instrument khi không còn cần đăng ký callback nếu API/version hỗ trợ lifecycle đó.

Nếu callback cần dữ liệu tổng hợp từ nhiều thành phần, cập nhật snapshot ở background task riêng rồi để callback chỉ đọc snapshot.

## 8. Xử lý exception trong callback

Callback có thể gặp lỗi khi đọc trạng thái hoặc tính toán. Không để lỗi đó âm thầm làm metric biến mất mà không có dấu hiệu.

Kiểm thử các trường hợp:

- Callback chạy bình thường và ghi observation.
- Callback ném exception.
- Callback gặp dữ liệu null hoặc không hợp lệ.
- Callback bị gọi đồng thời trong môi trường có nhiều reader.
- Callback không trả observation trong một lần collection.

SDK có thể ghi log hoặc xử lý lỗi callback theo implementation/version. Không giả định exception trong callback sẽ được truyền thẳng về thread nghiệp vụ đã đăng ký instrument. Hãy kiểm tra logs và MetricData thực tế, đồng thời giữ callback nhỏ để lỗi dễ khoanh vùng.

Không ghi một giá trị giả như 0 để che lỗi đọc dữ liệu nếu 0 mang ý nghĩa nghiệp vụ khác. Nếu không có observation hợp lệ, cần quyết định semantics rõ ràng cho metric.

## 9. Kiểm tra ObservableCounter và ObservableUpDownCounter

ObservableCounter phù hợp với giá trị tích lũy chỉ tăng, được quan sát tại thời điểm collection. ObservableUpDownCounter phù hợp với giá trị có thể tăng hoặc giảm. ObservableGauge phù hợp với snapshot không mang semantics cộng dồn.

| Instrument | Semantics | Ví dụ |
| --- | --- | --- |
| Counter | Ghi delta tăng bằng add | Request hoàn tất |
| UpDownCounter | Ghi delta tăng/giảm | Job đang chạy được tăng/giảm |
| Histogram | Ghi từng giá trị để tổng hợp phân phối | Request duration |
| ObservableCounter | Callback đọc tổng tích lũy | Tổng bytes từ runtime |
| ObservableUpDownCounter | Callback đọc tổng hiện tại có thể tăng/giảm | Số connection đang mở |
| ObservableGauge | Callback đọc snapshot hiện tại | Queue depth hoặc heap usage |

Đừng dùng ObservableCounter để báo một giá trị có thể giảm như active connection count. Nếu cần biểu diễn số lượng đang hoạt động, ObservableGauge hoặc ObservableUpDownCounter thường phù hợp hơn tùy cách dữ liệu được đo.

## 10. Temporality quyết định cách đọc Sum và Histogram

Temporality mô tả khoảng thời gian mà aggregation đại diện:

- **Cumulative:** giá trị tích lũy từ start time của chuỗi.
- **Delta:** giá trị phát sinh trong interval hiện tại.

Ví dụ Counter có cùng hoạt động nhưng được biểu diễn khác nhau:

| Interval | Delta | Cumulative |
| --- | ---: | ---: |
| 10:00–10:01 | 10 | 10 |
| 10:01–10:02 | 4 | 14 |
| 10:02–10:03 | 3 | 17 |

Nếu backend đọc cumulative như delta và cộng các điểm lại, tổng sẽ bị đếm nhiều lần. Nếu backend đọc delta như cumulative, biểu đồ có thể bị hiểu sai.

Gauge không có aggregation temporality giống Sum/Histogram. Khi test, chỉ assert temporality cho metric type có trường temporality theo data model.

## 11. Kiểm tra temporality trong MetricData

Sau collection, kiểm tra aggregation temporality của MetricData cho Sum hoặc Histogram. Test nên xác nhận reader/exporter được cấu hình theo temporality mà backend yêu cầu.

Ví dụ khung kiểm tra:

~~~java
Collection<MetricData> metrics = reader.collectAllMetrics();

MetricData requestCount = metrics.stream()
    .filter(metric -> metric.getName().equals("app.requests"))
    .findFirst()
    .orElseThrow();

assertEquals(MetricDataType.LONG_SUM, requestCount.getType());
assertEquals(
    AggregationTemporality.CUMULATIVE,
    requestCount.getAggregationTemporality()
);
~~~

Đoạn assert cumulative chỉ đúng nếu reader/export path của test được cấu hình cumulative. Với delta reader/exporter, kỳ vọng phải là DELTA. Không mặc định InMemoryMetricReader của mọi version có thể cấu hình cả hai chế độ; kiểm tra API version và dùng MetricReader phù hợp nếu cần test delta.

## 12. Kiểm tra reset và start time

Với cumulative Sum, start time và giá trị tích lũy giúp backend nhận biết chuỗi bắt đầu hoặc reset. Nếu process restart, instrument có thể bắt đầu một aggregation mới. Khi test temporality, không chỉ so sánh giá trị cuối mà cần xem start/end timestamps và reset semantics.

Các trường hợp cần test:

- Chuỗi mới bắt đầu.
- Giá trị cumulative tăng bình thường.
- Process/provider được tạo lại.
- Delta interval bằng 0.
- Collection interval bị bỏ lỡ.
- Reader/exporter chuyển từ cumulative sang delta.
- Nhiều Resource hoặc attribute set cùng tên metric.

Không tạo test phụ thuộc chính xác timestamp wall-clock nếu không cần. Ưu tiên kiểm tra quan hệ start/end, temporality và giá trị tổng hợp với tolerance phù hợp.

## 13. Histogram: count, sum và bucket boundaries

Histogram ghi nhận phân phối các measurement. Khi dùng explicit bucket histogram, SDK phân loại mỗi giá trị vào một bucket theo boundaries đã cấu hình.

Ví dụ boundaries 5, 10 và 25 ms:

| Giá trị record | Bucket |
| ---: | --- |
| 3 | `[0, 5]` |
| 7 | `(5, 10]` |
| 18 | `(10, 25]` |
| 42 | `(25, +Inf)` |

Với bốn giá trị trên, count là 4, sum là 70 và mỗi bucket có một observation. Trong OTLP Histogram, bucket counts được biểu diễn theo từng bucket; cumulative bucket count trong Prometheus exposition có cách biểu diễn riêng.

Test phải xác nhận boundaries, counts, count và sum. Chỉ xác nhận p95 hoặc average ở backend có thể bỏ sót lỗi cấu hình bucket.

## 14. Cấu hình Histogram aggregation bằng View

View cho phép chọn aggregation cho một instrument hoặc nhóm instrument. Ví dụ explicit bucket boundaries:

~~~java
List<Double> boundaries = List.of(5.0, 10.0, 25.0, 50.0, 100.0);

View latencyView = View.builder()
    .setAggregation(
        Aggregation.explicitBucketHistogram(boundaries)
    )
    .build();

InstrumentSelector latencySelector = InstrumentSelector.builder()
    .setName("http.server.duration")
    .setType(InstrumentType.HISTOGRAM)
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .registerView(latencySelector, latencyView)
    .registerMetricReader(reader)
    .build();
~~~

Ví dụ minh họa View cho một histogram cụ thể. Nếu instrument name hoặc type không khớp selector, View có thể không được áp dụng. Test cần kiểm tra MetricData output để xác nhận boundaries thực sự là danh sách đã cấu hình.

Không đặt bucket boundaries chỉ dựa trên ví dụ mặc định. Chọn boundaries theo đơn vị instrument và SLO; duration tính bằng milliseconds không thể dùng boundaries được thiết kế cho seconds mà không đổi đơn vị.

## 15. Kiểm thử histogram với tập giá trị đã biết

Một test có thể ghi một tập giá trị nhỏ để tính expected output bằng tay:

~~~java
LongHistogram histogram = meter.histogramBuilder("http.server.duration")
    .ofLongs()
    .setUnit("ms")
    .build();

histogram.record(3);
histogram.record(7);
histogram.record(18);
histogram.record(42);

MetricData data = reader.collectAllMetrics().stream()
    .filter(metric -> metric.getName().equals("http.server.duration"))
    .findFirst()
    .orElseThrow();

HistogramPointData point = data.getHistogramData()
    .getPoints()
    .iterator()
    .next();

assertEquals(4, point.getCount());
assertEquals(70, point.getSum());
assertEquals(List.of(5.0, 10.0, 25.0), point.getBoundaries());
assertEquals(List.of(1L, 1L, 1L, 1L), point.getCounts());
~~~

Test này giả định View đã cấu hình đúng ba boundaries và không có attributes tạo thêm data point khác. API trả về collection và numeric type có thể khác nhẹ theo SDK version; điều chỉnh assertion theo kiểu thực tế mà version đang dùng trả về.

## 16. Histogram temporality và aggregation không giống nhau

Histogram có thể được export với cumulative hoặc delta temporality. Bucket boundaries là cấu hình aggregation, không phải temporality.

| Thuộc tính | Ý nghĩa |
| --- | --- |
| Boundaries | Các ngưỡng phân loại measurement |
| Bucket counts | Số observation trong mỗi bucket |
| Count | Tổng số observation |
| Sum | Tổng các giá trị đã ghi |
| Temporality | Các giá trị đại diện từ start time hay interval |

Nếu cumulative histogram có count 100 rồi 140, điểm thứ hai đại diện tổng từ start time. Nếu delta histogram có count 100 rồi 40, điểm thứ hai chỉ đại diện interval mới.

Test nên xác nhận cả boundaries và temporality. Một histogram có bucket đúng nhưng temporality sai vẫn có thể khiến backend tính rate hoặc tổng không chính xác.

## 17. Attribute set xác định các chuỗi dữ liệu riêng

Mỗi tổ hợp attribute khác nhau có thể tạo một data point/series riêng. Ví dụ:

~~~java
Attributes getOrders = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "GET",
    AttributeKey.stringKey("http.route"), "/orders/{orderId}"
);

Attributes postOrders = Attributes.of(
    AttributeKey.stringKey("http.request.method"), "POST",
    AttributeKey.stringKey("http.route"), "/orders"
);

requests.add(1, getOrders);
requests.add(1, postOrders);
~~~

Hai tổ hợp trên tạo hai điểm dữ liệu riêng cho cùng metric. Khi test, kiểm tra chính xác tập key-value thay vì chỉ xác nhận metric tồn tại.

Thứ tự khai báo attribute không làm thay đổi ý nghĩa của attribute set. Nhưng key, kiểu dữ liệu và value đều có ý nghĩa; `status_code=200` kiểu integer khác với `status_code="200"` kiểu string.

## 18. Kiểm tra tổ hợp attributes và cardinality

Một test nên tạo các trường hợp:

- Cùng attribute set được ghi nhiều lần thì aggregation gộp vào cùng điểm.
- Khác route template thì tạo điểm riêng nếu View giữ route.
- Khác HTTP method thì tạo điểm riêng nếu View giữ method.
- Attribute động như request ID không được thêm vào metric.
- Attributes không được phép bị loại hoặc chuẩn hóa theo View/policy.

Ví dụ kiểm tra tổng số điểm:

~~~java
Collection<MetricData> metrics = reader.collectAllMetrics();

MetricData data = metrics.stream()
    .filter(metric -> metric.getName().equals("app.requests"))
    .findFirst()
    .orElseThrow();

assertEquals(2, data.getLongSumData().getPoints().size());
~~~

Con số 2 chỉ đúng với dữ liệu thử đã tạo đúng hai tổ hợp attributes và không có Resource hoặc scope khác tạo thêm stream. Khi test, cô lập MeterProvider giữa các case để tránh dữ liệu từ test trước còn tồn tại.

## 19. View có thể loại hoặc giới hạn attributes

View cho phép kiểm soát aggregation và attribute set được giữ lại. Có thể dùng attribute filter để chỉ giữ các key cần thiết nếu SDK version hỗ trợ API đó.

Mục tiêu:

- Giữ `http.request.method` và `http.route` có tập giá trị hữu hạn.
- Loại `user.id`, `request.id` hoặc giá trị duy nhất không cần cho metrics.
- Giảm số tổ hợp series.
- Giữ semantics cần thiết cho dashboard và alert.

Kiểm tra View bằng MetricData sau collection. Đừng chỉ kiểm tra cấu hình đã đăng ký vì selector có thể không match hoặc filter không tác động như dự kiến.

Một số SDK/version có cardinality limit cho aggregation. Khi vượt giới hạn, SDK có thể đưa các tổ hợp vượt mức vào overflow aggregation theo specification/version. Test cần kiểm tra behavior thực tế thay vì giả định các attribute mới luôn bị drop hoàn toàn.

## 20. Phân biệt Resource, Instrumentation Scope và attributes

Khi một metric có nhiều data point, cần xác định dữ liệu đang được phân nhóm ở cấp nào:

| Phạm vi | Mô tả | Ví dụ |
| --- | --- | --- |
| Resource | Service/instance phát metric | `service.name=order-service` |
| Instrumentation Scope | Thư viện tạo instrument | `com.example.orders` |
| Metric descriptor | Tên, unit, description và type | `app.requests` |
| Data point attributes | Dimension của chuỗi đo | `http.route=/orders` |

Nếu test tạo hai Meter từ hai instrumentation scope khác nhau, kết quả có thể chứa hai MetricData streams dù metric name giống nhau. Nếu Resource khác nhau, chúng cũng là các nguồn khác nhau. Khi kiểm tra số điểm, phải tính đến các phạm vi này.

## 21. Test PeriodicMetricReader khác manual collection

PeriodicMetricReader thu thập theo interval và export định kỳ. Đây là hành vi production phổ biến nhưng test dựa trên sleep thường không ổn định.

Unit test nên ưu tiên manual/in-memory collection để chủ động thời điểm. Integration test mới kiểm tra:

- Interval được cấu hình.
- Exporter nhận dữ liệu sau chu kỳ.
- Timeout xử lý khi exporter chậm.
- Shutdown/force flush có thu thập dữ liệu còn lại.
- Exporter nhận đúng temporality.

Không dùng `Thread.sleep()` dài để chờ một metric nếu có thể trigger collection trực tiếp. Nếu cần test scheduler, dùng timeout ngắn, polling có deadline và dọn dẹp reader/provider sau test.

## 22. Kiểm tra temporality preference của OTLP exporter

Java Agent/SDK có thể chọn temporality preference cho metrics exporter. Ví dụ cấu hình qua environment variable:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative
~~~

Hoặc:

~~~bash
OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=delta
~~~

Các giá trị hỗ trợ và default phụ thuộc Java SDK/exporter version. Một số phiên bản có lựa chọn khác như lowmemory. Test cấu hình bằng cách thu metric tại exporter/Collector và kiểm tra aggregation temporality thực tế, không chỉ xác nhận environment variable đã được đặt.

Nếu dùng custom MetricReader, temporality có thể được quyết định bởi reader thay vì chỉ exporter. Cần hiểu component nào đang quyết định temporality trong cấu hình cụ thể.

## 23. Bộ test gợi ý cho metrics instrumentation

Một suite hữu ích có thể chia thành các nhóm độc lập:

| Nhóm test | Điều cần xác nhận |
| --- | --- |
| Synchronous counter | Số lần add và tổng aggregation |
| Observable callback | Callback chỉ được quan sát khi collection và phản ánh snapshot mới |
| Callback failure | Lỗi callback không tạo giá trị giả hoặc làm hỏng test |
| Temporality | Sum/Histogram có cumulative hoặc delta đúng yêu cầu |
| Histogram | Boundaries, counts, count, sum và unit |
| Attribute combinations | Số data point và key-value chính xác |
| View selection | Selector match đúng instrument |
| Cardinality | Dimension động bị loại/overflow theo policy |
| Resource/scope | Metric được gắn đúng service và instrumentation scope |
| Export integration | OTLP payload đến Collector với type/temporality mong muốn |

Giữ unit test độc lập với Collector để phản hồi nhanh. Dùng một số integration test để xác minh serialization, OTLP transport và behavior của backend.

## 24. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Observable metric không có data point | Chưa gọi collection hoặc callback không ghi observation | Trigger reader và kiểm tra callback |
| Callback chỉ chạy một lần | Test chỉ thu thập một lần hoặc reader không chạy định kỳ | Collect nhiều lần và kiểm tra lifecycle |
| Giá trị gauge bị tăng lặp | Callback cộng dồn thay vì đọc snapshot | Đọc state hiện tại, không tích lũy trong callback |
| Callback test không ổn định | Có periodic reader chạy đồng thời | Dùng manual reader và cô lập provider |
| Counter tổng khác mong đợi | Temporality hoặc attributes tạo nhiều series | Kiểm tra aggregation và attribute set |
| Delta bị hiểu như cumulative | Backend/query giả định sai temporality | Kiểm tra reader/exporter preference |
| Histogram bucket sai | View không match hoặc boundaries sai đơn vị | Kiểm tra selector, unit và MetricData |
| Histogram count đúng nhưng p95 sai | Bucket quá thưa hoặc query sai | Chọn boundaries theo SLO và xác nhận histogram semantics |
| Data point tăng ngoài dự kiến | Attribute value động hoặc Resource/Scope khác | Kiểm tra toàn bộ identity và dimensions |
| MetricData không xuất hiện | Instrument chưa được thu thập hoặc reader chưa đăng ký | Kiểm tra MeterProvider/MetricReader lifecycle |
| Test pass nhưng production khác | Agent config, reader hoặc exporter khác test | Thêm integration test với cấu hình gần production |

## 25. Checklist kiểm thử callback, temporality, histogram và attributes

- [ ] Dùng InMemoryMetricReader hoặc manual reader để kiểm thử collection xác định.
- [ ] Phân biệt synchronous measurement với observable callback.
- [ ] Xác nhận callback chạy khi collection, không chỉ khi đăng ký instrument.
- [ ] Gọi collection nhiều lần để kiểm tra snapshot mới.
- [ ] Bảo đảm callback nhanh, không block và thread-safe.
- [ ] Kiểm tra exception path của callback.
- [ ] Chọn đúng ObservableGauge, ObservableCounter hoặc ObservableUpDownCounter.
- [ ] Kiểm tra MetricData type và aggregation.
- [ ] Xác nhận cumulative/delta temporality cho Sum/Histogram.
- [ ] Kiểm tra reset/start time và interval behavior.
- [ ] Kiểm tra Histogram count, sum, boundaries và bucket counts.
- [ ] Xác nhận View selector thực sự match instrument.
- [ ] Kiểm tra tổ hợp attributes và số data point.
- [ ] Kiểm soát cardinality và loại bỏ dimension động.
- [ ] Phân biệt Resource, Instrumentation Scope và data point attributes.
- [ ] Kiểm tra unit và semantic meaning của metric.
- [ ] Đóng MeterProvider/reader sau test.
- [ ] Bổ sung integration test cho OTLP export và Collector khi cần.

Kiểm thử metrics không dừng ở việc gọi instrument mà phải xác nhận dữ liệu sau collection. Callback chỉ cung cấp observation khi reader thu thập; temporality quyết định cách hiểu Sum/Histogram theo thời gian; View quyết định aggregation và histogram boundaries; attribute set quyết định các data point riêng. Khi dùng reader trong bộ nhớ, dữ liệu đầu vào có kiểm soát và assertion trên MetricData, nhóm có thể phát hiện sớm lỗi callback, temporality, bucket và cardinality trước khi đưa cấu hình vào Java/Spring Boot production.

## Tài liệu tham khảo

- [OpenTelemetry Metrics API specification](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry Metrics SDK specification](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Metrics data model](https://opentelemetry.io/docs/specs/otel/metrics/data-model/)
- [OpenTelemetry Java SDK](https://opentelemetry.io/docs/languages/java/)
- [OpenTelemetry Java SDK testing](https://javadoc.io/doc/io.opentelemetry/opentelemetry-sdk-testing/latest/index.html)
