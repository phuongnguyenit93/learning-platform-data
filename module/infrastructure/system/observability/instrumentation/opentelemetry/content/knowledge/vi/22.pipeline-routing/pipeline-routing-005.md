# Phân biệt số đo tạo từ span với số đo ghi nhận trực tiếp

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích hai cách tạo metrics: chuyển đổi từ traces/spans và ghi trực tiếp qua OpenTelemetry Metrics API.
- Phân biệt dữ liệu đầu vào, đơn vị đo, ngữ nghĩa và vòng đời của hai loại metrics.
- Mô tả cách Span Metrics connector nối traces pipeline với metrics pipeline trong Collector.
- Cấu hình ví dụ để nhận cả metrics trực tiếp từ Java/Spring Boot và metrics được suy ra từ spans.
- Đánh giá ảnh hưởng của sampling, filter, tail sampling và thiếu span đến số đo suy ra từ trace.
- Chọn Counter, Histogram hoặc Gauge phù hợp khi ghi metrics trực tiếp.
- Thiết kế dimensions có cardinality phù hợp và tránh trùng lặp số đo.
- Hiểu vai trò của exemplars trong việc liên kết metric với trace.
- Chọn cách đo phù hợp với câu hỏi vận hành và nghiệp vụ.

## 1. Hai con đường tạo metrics

Trong hệ thống OpenTelemetry, metrics có thể đến từ nhiều nguồn. Với ứng dụng Java/Spring Boot, hai cách phổ biến là:

1. **Metrics suy ra từ span:** Collector đọc spans trong traces pipeline và tổng hợp thành metrics, thường thông qua Span Metrics connector.
2. **Metrics ghi trực tiếp:** ứng dụng dùng OpenTelemetry Metrics API để ghi measurement vào Counter, Histogram, UpDownCounter hoặc Observable instrument.

Hai cách có thể cùng tồn tại trong một hệ thống, nhưng chúng trả lời các câu hỏi khác nhau.

Metrics suy ra từ span cho biết những gì instrumentation đã mô tả trong trace, ví dụ số lần gọi HTTP client, số request server và phân bố thời gian xử lý theo route. Metrics ghi trực tiếp mô tả điều mà ứng dụng chủ động đo, ví dụ số đơn hàng được tạo, giá trị đơn hàng, số tác vụ đang chờ hoặc số lần một quy tắc nghiệp vụ được áp dụng.

~~~text
                         +--------------------------+
                         |  Java / Spring Boot      |
                         |                          |
                         |  Java agent / SDK        |
                         +-------------+------------+
                                       |
                         OTLP          |
                         +-------------+-------------+
                         |                           |
                    traces pipeline             metrics pipeline
                         |                           ^
                         v                           |
                  Span Metrics connector ------------+
                         |                  metrics ghi trực tiếp
                         |                  từ Metrics API
                         v                           |
                  metrics pipeline <----------------+
                         |
                         v
                  metrics backend
~~~

Trong sơ đồ, Span Metrics connector chuyển dữ liệu trace thành metrics. Metrics API tạo metrics độc lập với việc một span có được tạo hay không. Cả hai cuối cùng có thể được export bằng OTLP đến cùng một backend.

## 2. Metrics suy ra từ span là gì?

Một span mô tả một thao tác có thời điểm bắt đầu, thời điểm kết thúc, tên, kind, trạng thái và attributes. Khi nhận được nhiều span có cùng ngữ nghĩa, Collector có thể tổng hợp chúng thành các số đo.

Ví dụ, mỗi HTTP server span có thể cung cấp:

- Tên thao tác hoặc route.
- Loại span, chẳng hạn SERVER.
- Trạng thái kết thúc.
- Thời lượng.
- Resource attributes như service.name và deployment.environment.name.
- Span attributes như HTTP method, route và status code.

Từ các span này, Span Metrics connector thường tạo các metrics tổng hợp như:

- **Calls:** đếm số span phù hợp với nhóm dimensions.
- **Duration:** ghi nhận phân bố thời lượng của các span.

Những metrics này giúp trả lời:

- Dịch vụ nhận bao nhiêu request trong một khoảng thời gian?
- Route nào có latency cao?
- Số lần gọi dịch vụ phụ thuộc tăng hay giảm?
- Thời lượng request có phân bố bất thường không?
- Số lượng thao tác lỗi thay đổi như thế nào, nếu trạng thái lỗi được đưa vào dimensions hoặc phép tổng hợp phù hợp?

Đây là số đo được suy ra từ tập span mà Collector nhận và xử lý. Nếu không có span đại diện cho một thao tác, connector không thể tự biết thao tác đó đã xảy ra.

## 3. Span Metrics connector trong Collector

Span Metrics connector là một Collector connector. Nó nhận spans từ traces pipeline và phát ra metrics để một metrics pipeline khác tiếp nhận. Vì connector tham gia hai phía, nó vừa là exporter của traces pipeline vừa là receiver của metrics pipeline.

Ví dụ cấu hình khung:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

connectors:
  spanmetrics:
    namespace: span.metrics
    metrics_flush_interval: 15s
    dimensions:
      - name: http.request.method
      - name: http.route
    histogram:
      explicit:
        buckets: [2ms, 5ms, 10ms, 50ms, 100ms, 500ms, 1s, 5s]
    exemplars:
      enabled: true

processors:
  batch:
    timeout: 5s

exporters:
  otlp/traces:
    endpoint: traces-backend.example:4317
    tls:
      insecure: false
  otlp/metrics:
    endpoint: metrics-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: []
      exporters: [spanmetrics, otlp/traces]

    metrics:
      receivers: [otlp, spanmetrics]
      processors: [batch]
      exporters: [otlp/metrics]
~~~

Đây là cấu hình minh họa; cần kiểm tra schema của Span Metrics connector trong đúng Collector distribution và phiên bản đang chạy. Connector có thể thuộc bản phân phối Contrib. Các tên metric đầu ra và thuộc tính mặc định cũng cần được xác nhận theo phiên bản.

Luồng xử lý:

1. OTLP receiver nhận spans do Java agent hoặc SDK gửi.
2. Traces pipeline chuyển spans đến Span Metrics connector.
3. Connector nhóm spans theo các dimensions và cập nhật các phép tổng hợp.
4. Connector phát metrics sang metrics pipeline.
5. Metrics pipeline có thể xử lý tiếp bằng processor và export đến backend.
6. Traces pipeline đồng thời có thể gửi spans đến traces backend.

Một connector có thể được dùng như exporter và receiver trong hai pipeline khác nhau. Nếu chỉ khai báo connector mà không tham chiếu trong cả hai phía, luồng chuyển đổi sẽ không được thiết lập đầy đủ.

## 4. Metrics ghi trực tiếp qua OpenTelemetry Metrics API

Metrics API cho phép code ứng dụng ghi số đo tại nơi sự kiện hoặc trạng thái thực sự xảy ra. Ứng dụng không cần tạo span cho mỗi measurement.

Các instrument thường dùng:

| Instrument | Phép đo | Ví dụ |
|---|---|---|
| Counter | Giá trị chỉ tăng | Số đơn hàng được tạo |
| UpDownCounter | Tăng hoặc giảm | Số tác vụ đang chờ |
| Histogram | Phân bố các giá trị | Giá trị đơn hàng, thời gian nghiệp vụ |
| Observable Gauge | Quan sát giá trị tại thời điểm callback | Dung lượng hoặc số kết nối hiện tại |
| Observable Counter | Quan sát tổng tích lũy | Một bộ đếm do thư viện bên ngoài cung cấp |
| Observable UpDownCounter | Quan sát tổng có thể tăng/giảm | Số tài nguyên đang sử dụng |

Ví dụ Java tạo Counter và Histogram:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Counter;
import io.opentelemetry.api.metrics.Histogram;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final AttributeKey<String> PAYMENT_METHOD =
        AttributeKey.stringKey("payment.method");

    private final Counter ordersCreated;
    private final Histogram orderValue;

    public OrderMetrics(Meter meter) {
        ordersCreated = meter.counterBuilder("orders.created")
            .setDescription("Number of orders created")
            .setUnit("{order}")
            .build();

        orderValue = meter.histogramBuilder("orders.value")
            .setDescription("Value of created orders")
            .setUnit("USD")
            .build();
    }

    public void recordCreated(String paymentMethod, double value) {
        Attributes attributes = Attributes.of(
            PAYMENT_METHOD,
            paymentMethod
        );
        ordersCreated.add(1, attributes);
        orderValue.record(value, attributes);
    }
}
~~~

Meter nên được lấy từ OpenTelemetry instance do ứng dụng hoặc integration chính quản lý. Instrument được tạo một lần và tái sử dụng, không tạo mới trong từng request.

Khi nghiệp vụ tạo đơn hàng hoàn tất thành công, ứng dụng gọi recordCreated. Nếu thao tác thất bại trước khi tạo đơn, Counter không tăng. Đây là semantics do code nghiệp vụ xác định, không phụ thuộc vào việc một HTTP span có được export hay không.

## 5. So sánh ngữ nghĩa của hai loại metrics

| Tiêu chí | Metrics suy ra từ span | Metrics ghi trực tiếp |
|---|---|---|
| Nguồn | Traces pipeline trong Collector | Code ứng dụng hoặc thư viện qua Metrics API |
| Đơn vị đầu vào | Span | Measurement |
| Thời điểm đo | Theo vòng đời span đã được gửi | Tại điểm code ghi measurement hoặc callback quan sát |
| Câu hỏi phù hợp | Request, dependency call, latency của thao tác được instrument | Sự kiện nghiệp vụ, trạng thái nội bộ, số lượng và giá trị domain |
| Phụ thuộc span | Có | Không |
| Phụ thuộc sampling/filter trace | Có, nếu span bị loại trước khi connector xử lý | Không trực tiếp |
| Dimensions | Resource và span attributes được chọn | Attributes do ứng dụng chủ động cung cấp |
| Chi phí triển khai | Ít code đo bổ sung nếu span đã có | Cần xác định instrument và điểm ghi |
| Nguy cơ chính | Thiếu span, sai ranh giới span, cardinality | Ghi sai thời điểm, thiếu measurement, cardinality cao |

Không nên coi hai loại metrics là hai bản sao luôn có thể thay thế cho nhau. Một HTTP server span có thể cho biết request kết thúc trong 120 ms, nhưng không tự cho biết đơn hàng có được lưu thành công sau transaction hay không. Ngược lại, Counter orders.created có thể đếm chính xác đơn hàng đã tạo nhưng không cho biết request đã đi qua những dependency nào.

## 6. Chọn span-derived metrics khi nào?

Metrics suy ra từ span phù hợp khi câu hỏi vận hành gắn với các thao tác đã có instrumentation:

- Request rate theo service hoặc route.
- Thời lượng HTTP server/client operation.
- Số lần gọi database hoặc RPC.
- Phân bố latency của dependency.
- Số lượng thao tác theo span kind hoặc status.
- So sánh hành vi giữa các service có cùng semantic conventions.

Ưu điểm:

- Có thể tạo metrics cho nhiều thư viện được Java agent instrument mà không viết code đo riêng.
- Dùng lại span name, kind, resource và attributes đã có.
- Dễ liên kết metrics với traces thông qua exemplar nếu được cấu hình và hỗ trợ.
- Có thể chuẩn hóa metrics cho nhiều dịch vụ tại Collector.

Giới hạn:

- Chỉ phản ánh những thao tác đã được tạo span và được gửi đến connector.
- Nếu span không bao trọn thao tác, duration metric cũng không phản ánh toàn bộ thời gian cần đo.
- Sampling hoặc filter trước connector có thể làm thay đổi số lượng và phân bố.
- Dimensions lấy từ span attributes có thể tạo cardinality cao.
- Connector phải giữ trạng thái tổng hợp và có chi phí bộ nhớ/tính toán.

## 7. Chọn direct metrics khi nào?

Metrics ghi trực tiếp phù hợp khi cần đo một khái niệm không được biểu diễn tự nhiên bằng span hoặc cần semantics do domain xác định:

- Số đơn hàng đã commit.
- Giá trị thanh toán được xác nhận.
- Số lần áp dụng coupon thành công.
- Số tác vụ đang chờ trong hàng đợi.
- Số kết nối đang sử dụng.
- Dung lượng cache hoặc tỷ lệ hit/miss.
- Số lần retry ở tầng nghiệp vụ.
- Thời gian một quy trình nghiệp vụ gồm nhiều bước, nếu ranh giới đó không tương ứng với một span hiện có.

Ưu điểm:

- Đo đúng sự kiện nghiệp vụ tại điểm ứng dụng biết kết quả.
- Không phụ thuộc vào việc trace được sampling hay export.
- Có thể đo trạng thái hiện tại bằng observable instruments.
- Cho phép định nghĩa unit và attributes theo domain.

Giới hạn:

- Cần chọn điểm ghi đúng và bảo đảm chỉ ghi một lần theo semantics mong muốn.
- Code có thể bỏ sót measurement nếu có nhiều nhánh return hoặc exception.
- Phải duy trì instrument và quy ước tên/attributes trong ứng dụng.
- Attributes động có thể làm cardinality tăng mạnh.
- Observable callback cần tránh thao tác chậm, blocking hoặc truy cập trạng thái không an toàn.

## 8. Sampling và ảnh hưởng đến metrics suy ra từ span

Metrics suy ra từ span chỉ có thể tổng hợp những span mà connector nhận được. Vì vậy, các quyết định trước connector ảnh hưởng trực tiếp đến số đo.

~~~text
Span được tạo trong JVM
        |
        v
SDK head sampler
        |
        +---- DROP ------> không export span
        |
        v
OTLP exporter
        |
        v
Collector receiver
        |
        v
Processor / filter
        |
        +---- DROP ------> connector không thấy span
        |
        v
Span Metrics connector
        |
        v
Metrics được tổng hợp
~~~

Ví dụ, ứng dụng nhận 10.000 request nhưng head sampler chỉ export khoảng 10% trace. Nếu Span Metrics connector chỉ nhận các span đó, số calls và phân bố duration sẽ dựa trên tập được sample, không phải toàn bộ 10.000 request.

Không tự nhân metrics lên theo nghịch đảo sampling rate trừ khi có mô hình hiệu chỉnh rõ ràng, biết sampler và xác định được tính không chệch của phép ước lượng. Sampling có thể không ngẫu nhiên đơn giản, đặc biệt khi parent-based hoặc có policy giữ lỗi. Một phép nhân cố định có thể làm sai số liệu.

Nếu metrics request rate và latency phải đại diện cho toàn bộ lưu lượng, nên ghi trực tiếp qua Metrics API hoặc dùng một nguồn metrics độc lập không bị head sampling của traces chi phối.

## 9. Filter và tail sampling ảnh hưởng đến Span Metrics

Filter đặt trước Span Metrics connector có thể loại span khỏi phép tổng hợp. Ví dụ, nếu filter loại mọi span có route /health, calls và duration do connector tạo sẽ không bao gồm các request đó.

Tail sampling cũng cần được đặt có chủ đích:

- Nếu connector nhận spans trước tail sampling, metrics có thể được tổng hợp từ tập span đầu vào trước khi trace được quyết định giữ hay loại.
- Nếu tail sampling nằm trước connector, connector chỉ nhận spans thuộc trace được giữ.
- Nếu một pipeline gửi dữ liệu qua các nhánh hoặc processor khác nhau, hãy xác minh chính xác thứ tự và luồng thực tế.

Không đặt tail sampling trước connector chỉ để giảm metrics volume nếu yêu cầu là metrics phản ánh toàn bộ span đã đến Collector. Ngược lại, có thể cố ý dùng tập trace đã chọn để tạo metrics nếu mục tiêu là phân tích một nhóm trace đặc biệt; khi đó phải ghi rõ semantics của metric.

## 10. Chọn dimensions cho Span Metrics

Span Metrics connector nhóm span dựa trên resource và dimensions được chọn. Dimensions thường có thể gồm:

- service.name
- span.name
- span.kind
- status.code
- HTTP method
- HTTP route
- Các thuộc tính ổn định khác có ý nghĩa vận hành

Dimensions quyết định số lượng chuỗi thời gian được tạo. Nếu thêm một attribute có nhiều giá trị như user ID, order ID, request ID hoặc URL đầy đủ, số lượng time series có thể tăng rất lớn.

Ví dụ:

~~~yaml
connectors:
  spanmetrics:
    dimensions:
      - name: http.request.method
      - name: http.route
~~~

Ưu tiên route template như /orders/{orderId} thay vì path cụ thể /orders/847291. Route template tạo nhóm ổn định và giúp so sánh latency theo endpoint.

Trước khi thêm dimension, hãy hỏi:

1. Có bao nhiêu giá trị khác nhau trong một giờ hoặc một ngày?
2. Giá trị có ổn định giữa các request không?
3. Dimension có giúp trả lời một câu hỏi dashboard hoặc alert cụ thể không?
4. Có thể dùng resource attribute thay cho datapoint dimension không?
5. Nếu bỏ dimension, phép tổng hợp có còn hữu ích không?

Cardinality tăng có thể làm tăng RAM của connector, số time series ở backend và chi phí lưu trữ. Cần dùng giới hạn cardinality nếu phiên bản connector hỗ trợ và theo dõi overflow/aggregation behavior.

## 11. Dimensions của direct metrics

Với Metrics API, ứng dụng tự quyết định attributes cho từng measurement. Quyền chủ động này hữu ích nhưng cũng đặt trách nhiệm cardinality lên nhóm phát triển.

Ví dụ tốt:

- payment.method: cash, card, bank_transfer.
- order.channel: web, mobile, partner.
- result: success, rejected, failed.
- region: một tập mã vùng giới hạn.

Ví dụ nên tránh:

- user.id.
- order.id.
- request.id.
- Email hoặc số điện thoại.
- URL đầy đủ có path parameter.
- Exception message tùy biến theo từng request.

Attributes phải là những chiều phân tích có tập giá trị được kiểm soát. Nếu cần điều tra một giao dịch cụ thể, trace hoặc log có kiểm soát truy cập phù hợp hơn metric label.

## 12. Exemplars liên kết metrics với traces

Exemplar là mẫu measurement có thể giữ tham chiếu đến trace context. Khi backend metrics hỗ trợ exemplar, người vận hành có thể đi từ một điểm latency hoặc bucket bất thường đến trace đại diện.

Có hai tình huống:

- **Direct metrics:** SDK có thể ghi exemplar khi measurement được record trong Context có span hợp lệ và cấu hình exemplar phù hợp.
- **Span-derived metrics:** Span Metrics connector có thể cung cấp exemplar từ span được dùng để tổng hợp, nếu connector được bật tính năng này và backend hỗ trợ.

Ví dụ, Histogram orders.processing.duration có thể hiển thị một exemplar trỏ đến trace của một lần xử lý chậm. Điều đó giúp điều tra chi tiết mà không cần gắn trace ID làm metric attribute.

Không thêm trace ID vào attributes của mọi datapoint để tạo liên kết. Trace ID có cardinality rất cao và có thể làm bùng nổ số time series. Exemplar được thiết kế để giữ một số tham chiếu mẫu mà không biến trace ID thành dimension thông thường.

Exemplar không đảm bảo mọi datapoint đều có trace reference. Việc có exemplar phụ thuộc sampling, Context tại thời điểm record, cấu hình SDK/connector và khả năng lưu/hiển thị của backend.

## 13. Tránh đếm cùng một sự kiện hai lần

Một thao tác có thể tạo cả span và direct metric. Đây không phải lúc nào cũng là duplicate; cần xác định hai số đo có cùng semantics hay không.

Ví dụ:

- Span Metrics connector đếm HTTP server spans.
- Direct Counter orders.created đếm đơn hàng đã commit thành công.

Hai số đo này khác nhau: một request có thể không tạo đơn hàng; một đơn hàng có thể được tạo qua tác vụ nền mà không có HTTP server span.

Trường hợp dễ gây nhầm:

- Span order.create được connector đếm thành calls.
- Direct Counter orders.created cũng tăng mỗi khi endpoint được gọi, kể cả khi transaction rollback.

Nếu hai metric được đặt tên gần giống và dùng như cùng một chỉ số, dashboard có thể đếm sai. Hãy đặt tên mô tả semantics:

| Metric | Ý nghĩa |
|---|---|
| span.metrics.calls | Số span được connector tổng hợp |
| orders.created | Số đơn hàng được tạo thành công theo nghiệp vụ |
| http.server.request.duration | Thời lượng request server theo instrumentation/semantics tương ứng |
| orders.processing.duration | Thời lượng xử lý nghiệp vụ theo điểm đo do ứng dụng định nghĩa |

Không cộng hai metric chỉ vì cả hai đều đếm sự kiện liên quan đến một endpoint. Xác định rõ đơn vị, ranh giới và điều kiện tăng của từng metric.

## 14. Direct metric có thể ghi trong span hiện hành

Metrics API không cần span để hoạt động, nhưng có thể ghi measurement trong Context của một span hiện hành. Khi SDK hỗ trợ exemplar, measurement có thể giữ trace context làm exemplar.

~~~java
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Histogram;
import io.opentelemetry.context.Context;

public void recordDuration(Histogram duration, double millis) {
    duration.record(
        millis,
        Attributes.empty(),
        Context.current()
    );
}
~~~

Đây là overload có Context tường minh của Metrics API. Nếu dùng overload lấy Context hiện hành theo cơ chế API của phiên bản SDK, hãy bảo đảm measurement được ghi khi span mong muốn vẫn đang current.

Điểm cần phân biệt:

- Measurement vẫn là metric độc lập; nó không trở thành span.
- Trace context chỉ có thể được dùng làm exemplar hoặc ngữ cảnh liên kết.
- Nếu span bị sampling drop, metric direct vẫn có thể được ghi và export.
- Nếu không có span hiện hành, metric vẫn có thể hợp lệ nhưng không có exemplar gắn trace.

Không trì hoãn ghi measurement chỉ để chờ một trace được export. Metrics và traces có pipeline, sampling và độ bền khác nhau.

## 15. Observable instruments cho trạng thái hiện tại

Span-derived metrics phù hợp với thao tác đã kết thúc. Chúng không tự nhiên thể hiện trạng thái hiện tại như số connection đang mở hoặc số task đang chờ nếu không có span tương ứng cho từng trạng thái.

Với trạng thái hiện tại, có thể dùng Observable Gauge:

~~~java
import io.opentelemetry.api.metrics.Meter;

public final class QueueMetrics {
    public QueueMetrics(Meter meter, QueueState queueState) {
        meter.gaugeBuilder("jobs.queue.size")
            .ofLongs()
            .setDescription("Current number of queued jobs")
            .setUnit("{job}")
            .buildWithCallback(measurement ->
                measurement.record(queueState.currentSize())
            );
    }
}
~~~

QueueState là thành phần ứng dụng cung cấp số lượng hiện tại. Callback cần nhanh, không block và không thực hiện I/O chậm. Lifecycle của observable instrument gắn với Meter/SDK; không đăng ký callback mới mỗi request.

## 16. Kết hợp hai loại metrics trong cùng pipeline

Ứng dụng có thể gửi direct metrics qua OTLP receiver trong metrics pipeline. Span Metrics connector cũng có thể đưa metrics vào chính pipeline đó. Vì vậy, backend có thể nhận cả hai nhóm:

~~~text
Java/Spring Boot
   |
   +---- traces -----------------> Collector traces pipeline
   |                                      |
   |                                      v
   |                              Span Metrics connector
   |                                      |
   +---- direct metrics -----------------+
                                          |
                                          v
                                Collector metrics pipeline
                                          |
                                          v
                                      OTLP exporter
                                          |
                                          v
                                    Metrics backend
~~~

Khi cấu hình receiver metrics pipeline gồm cả otlp và spanmetrics, Collector có thể nhận hai nguồn metrics:

- OTLP receiver nhận metrics được Java SDK ghi trực tiếp.
- Span Metrics connector nhận spans từ traces pipeline và phát metrics tổng hợp.

Hai nguồn nên được phân biệt bằng tên metric, resource và conventions. Đừng giả định chúng có cùng temporality, flush interval hoặc sampling behavior.

## 17. Kiểm thử và xác minh metrics

Với Span Metrics connector:

1. Gửi một số span mẫu có tên, kind, status và attributes đã biết.
2. Xác nhận connector nhận đúng pipeline traces.
3. Kiểm tra calls tăng đúng số span được gửi.
4. Kiểm tra duration histogram có đơn vị và bucket mong đợi.
5. Thay đổi dimensions và xác nhận số chuỗi thời gian không tăng bất thường.
6. Thử filter/sampling trước connector để thấy ảnh hưởng đến metrics.
7. Nếu bật exemplars, xác nhận backend hiển thị trace reference khi có hỗ trợ.

Với direct metrics:

1. Kiểm tra instrument được tạo một lần và tái sử dụng.
2. Xác nhận Counter chỉ tăng khi sự kiện đúng semantics xảy ra.
3. Xác nhận Histogram đo đúng khoảng thời gian hoặc giá trị.
4. Kiểm tra attributes và cardinality.
5. Kiểm tra observable callback nhanh và an toàn khi chạy đồng thời.
6. Kiểm tra metrics vẫn xuất hiện khi trace sampling drop.
7. Xác nhận unit, description, temporality và aggregation ở backend.

Với cả hai:

- So sánh số đo với nguồn dữ liệu nghiệp vụ hoặc test fixture.
- Kiểm tra không có metric trùng tên nhưng khác semantics.
- Xác nhận resource attributes nhất quán.
- Kiểm tra exporter và Collector pipeline riêng cho metrics.
- Theo dõi dropped data, cardinality và độ trễ export.

## 18. Lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Span Metrics không tạo metric | Connector chưa được nối giữa traces và metrics pipeline | Kiểm tra connector ở exporter traces và receiver metrics |
| Calls thấp hơn số request | Head sampling, filter hoặc thiếu instrumentation span | Kiểm tra số span đến connector và sampling |
| Duration metric không khớp nghiệp vụ | Span không bao đúng ranh giới cần đo | Tạo direct Histogram tại ranh giới nghiệp vụ |
| Metrics direct không phụ thuộc trace nhưng vẫn thiếu | SDK metrics exporter/reader hoặc pipeline metrics lỗi | Kiểm tra Metrics SDK, OTLP exporter và Collector |
| Cardinality tăng mạnh | Dimension có giá trị động | Bỏ ID động, dùng route template và tập giá trị giới hạn |
| Dashboard đếm đơn hàng cao hơn hệ thống nghiệp vụ | Counter tăng trước khi transaction commit hoặc bị gọi nhiều lần | Ghi ở điểm xác nhận thành công và bảo đảm idempotency |
| Trace sampling làm calls giảm | Span-derived metrics chỉ nhận spans được export | Dùng direct metrics cho tổng lưu lượng cần đầy đủ |
| Không thấy exemplar | Không có Context span hợp lệ hoặc backend không hỗ trợ | Kiểm tra Context, cấu hình exemplar và backend |
| Hai metric cùng biểu diễn một thao tác | Span metrics và direct counter có semantics gần giống | Đặt tên, đơn vị và điều kiện ghi rõ ràng |
| Metrics flush trễ | Flush interval hoặc batch/exporter latency | Kiểm tra connector flush, batch và pipeline metrics |

## 19. Quy trình lựa chọn

Khi cần một metric mới, hãy đi theo các bước:

1. Viết câu hỏi vận hành hoặc nghiệp vụ mà metric cần trả lời.
2. Xác định đơn vị đo và điều kiện measurement được ghi.
3. Kiểm tra đã có span instrumentation phản ánh đúng thao tác chưa.
4. Nếu cần request rate hoặc latency từ span đã có, cân nhắc Span Metrics connector.
5. Nếu cần kết quả nghiệp vụ hoặc trạng thái nội bộ, dùng Metrics API trực tiếp.
6. Nếu cần trạng thái hiện tại, cân nhắc Observable Gauge.
7. Chọn instrument, unit, description và attributes.
8. Đánh giá sampling, filter, cardinality và aggregation.
9. Xác định có cần exemplar để liên kết metrics với trace không.
10. Kiểm tra không có hai metric trùng semantics.
11. Xác minh số đo với dữ liệu kiểm thử hoặc nguồn nghiệp vụ.

## 20. Nguyên tắc áp dụng cho Java/Spring Boot

Dùng Span Metrics connector khi muốn chuyển các span đã được Java agent hoặc SDK tạo thành metrics về số lần gọi và phân bố thời gian. Dùng OpenTelemetry Metrics API khi cần đo sự kiện nghiệp vụ, giá trị domain hoặc trạng thái nội bộ mà span không thể mô tả chính xác. Hai nguồn có thể cùng đi qua Collector metrics pipeline, nhưng cần tên, unit, dimensions và semantics rõ ràng.

Đặc biệt, span-derived metrics phụ thuộc vào spans mà connector nhận được. Head sampling, filter và tail sampling đặt trước connector có thể làm thay đổi số đo. Nếu cần request count hoặc business count đầy đủ, hãy đo trực tiếp bằng Metrics API hoặc một nguồn độc lập với trace sampling. Giữ dimensions có cardinality thấp, dùng exemplar thay vì trace ID làm label và xác minh ranh giới measurement trước khi đưa metric vào dashboard hoặc alert.

## Tài liệu tham khảo

- [OpenTelemetry Collector — Connectors](https://opentelemetry.io/docs/collector/building/connector/)
- [OpenTelemetry Collector Contrib — Span Metrics Connector](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/connector/spanmetricsconnector)
- [OpenTelemetry Java — Metrics API](https://opentelemetry.io/docs/languages/java/api/)
- [OpenTelemetry Metrics API specification](https://opentelemetry.io/docs/specs/otel/metrics/api/)
- [OpenTelemetry Metrics SDK specification](https://opentelemetry.io/docs/specs/otel/metrics/sdk/)
- [OpenTelemetry Exemplar specification](https://opentelemetry.io/docs/specs/otel/metrics/data-model/#exemplars)

## Kết luận

Metrics suy ra từ span tổng hợp những thao tác mà traces pipeline đã nhận, thường cho biết calls và duration theo service, route hoặc dependency. Metrics ghi trực tiếp qua Metrics API đo sự kiện và trạng thái mà ứng dụng hiểu rõ, kể cả khi trace không được sample hoặc không tồn tại. Span Metrics connector nối traces pipeline với metrics pipeline; direct metrics đi vào metrics pipeline qua OTLP receiver. Hãy chọn nguồn theo semantics cần đo, kiểm soát dimensions và cardinality, hiểu ảnh hưởng của sampling/filter và dùng exemplar để liên kết metric với trace mà không đưa trace ID thành metric label.
