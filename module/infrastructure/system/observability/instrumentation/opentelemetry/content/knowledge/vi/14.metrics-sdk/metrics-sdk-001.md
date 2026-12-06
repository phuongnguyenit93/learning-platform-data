# SdkMeterProvider và luồng từ phép đo đến dữ liệu xuất

Trong ứng dụng Java/Spring Boot, việc gọi `counter.add()` hoặc `histogram.record()` mới chỉ tạo ra một phép đo trong OpenTelemetry Metrics API. Để phép đo trở thành dữ liệu có thể truy vấn trong backend, ứng dụng cần một **SdkMeterProvider** được cấu hình với Resource, MetricReader, aggregation, exporter và vòng đời phù hợp.

Luồng metrics tổng quát:

~~~text
Ứng dụng
  |
  +-- Meter
  |     |
  |     +-- Counter / UpDownCounter / Histogram
  |     |
  |     +-- record measurement + attributes
  |
  v
SdkMeterProvider
  |
  +-- Resource + instrumentation scope
  |
  +-- View và aggregation
  |
  v
MetricReader
  |
  +-- collection theo chu kỳ hoặc theo yêu cầu
  |
  v
MetricExporter
  |
  +-- OTLP
  |
  v
OpenTelemetry Collector
  |
  +-- receiver -> processor -> exporter
  |
  v
Metrics backend
~~~

MeterProvider là điểm tạo Meter và quản lý cấu hình metrics trong SDK. MetricReader quyết định lúc thu thập dữ liệu và cách đưa dữ liệu đến exporter. SDK tổng hợp measurements trước khi xuất; vì vậy, cấu hình provider ảnh hưởng trực tiếp đến độ chi tiết, lượng dữ liệu và khả năng truy vấn.

## 1. Phân biệt Metrics API và Metrics SDK

OpenTelemetry tách API khỏi SDK để thư viện có thể ghi metrics mà không phải phụ thuộc vào cách ứng dụng triển khai pipeline.

| Thành phần | Vai trò | Ví dụ |
|---|---|---|
| Metrics API | Giao diện mà code nghiệp vụ dùng để tạo instrument và ghi measurement | Meter, Counter, Histogram |
| Metrics SDK | Triển khai việc tổng hợp, thu thập và quản lý vòng đời metrics | SdkMeterProvider, View, MetricReader |
| MetricExporter | Chuyển MetricData ra giao thức hoặc hệ thống đích | OTLP metric exporter |
| Collector | Nhận, xử lý và chuyển tiếp telemetry | OTLP receiver, batch processor, exporter |

Một thư viện có thể nhận đối tượng `OpenTelemetry` hoặc `Meter` rồi ghi metrics mà không cần biết ứng dụng dùng OTLP, Prometheus hay exporter khác. Ứng dụng sở hữu SDK chọn provider và cấu hình reader/exporter ở cấp triển khai.

### 1.1. MeterProvider và Meter

`MeterProvider` là điểm vào để tạo `Meter`. Trong ứng dụng dùng SDK Java, `SdkMeterProvider` là implementation quản lý các Meter, Resource, View, MetricReader và trạng thái shutdown.

`Meter` đại diện cho một instrumentation scope. Nên dùng tên scope phản ánh thư viện hoặc module tạo metric, ví dụ `com.example.checkout`. Có thể cung cấp thêm phiên bản instrumentation để backend phân biệt nguồn tạo metric.

~~~java
Meter meter = openTelemetry.getMeter(
    "com.example.checkout",
    "1.4.0"
);
~~~

Không tạo Meter mới cho từng request. Hãy tạo Meter và instruments một lần khi khởi tạo component hoặc bean, sau đó tái sử dụng chúng để ghi measurements.

### 1.2. Instrument và measurement

Instrument xác định loại phép đo và cách SDK tổng hợp nó. Measurement là giá trị cụ thể được ghi vào instrument cùng attributes tại thời điểm thực thi.

Ví dụ:

~~~java
requestCounter.add(
    1,
    Attributes.of(
        AttributeKey.stringKey("checkout.result"),
        "success"
    )
);

requestDuration.record(
    0.145,
    Attributes.of(
        AttributeKey.stringKey("checkout.channel"),
        "web"
    )
);
~~~

Hai lời gọi trên ghi một measurement vào Counter và một measurement vào Histogram. Chúng chưa trực tiếp gửi một gói OTLP; SDK tiếp nhận và tổng hợp dữ liệu trước lần collection/export tiếp theo.

## 2. SdkMeterProvider quản lý những gì?

Một `SdkMeterProvider` có thể quản lý nhiều nhóm cấu hình:

- **Resource:** mô tả service, version, môi trường và instance tạo ra metrics.
- **MetricReader:** xác định cách SDK thu thập dữ liệu.
- **View:** chọn instrument, đổi tên hoặc áp dụng aggregation/attribute filter.
- **Aggregation:** quy định cách kết hợp measurements thành metric data point.
- **Cardinality limit:** giới hạn số chuỗi dữ liệu theo cấu hình SDK hỗ trợ.
- **Lifecycle:** dừng reader và exporter khi provider shutdown.

Các Meter lấy từ cùng provider dùng chung Resource và cấu hình reader/view tương ứng. Điều này giúp metrics từ nhiều module của một service được xuất trong cùng pipeline.

### 2.1. Resource gắn danh tính của service

Resource chứa các thuộc tính mô tả thực thể tạo telemetry. Với metrics của dịch vụ checkout, có thể khai báo:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.sdk.resources.Resource;

Resource serviceResource = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-service",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    )
);
~~~

Trong ứng dụng thực tế, thường merge Resource do SDK hoặc detector cung cấp với các thuộc tính do service khai báo, thay vì thay thế toàn bộ Resource mặc định.

Resource nên chứa thông tin ổn định theo service hoặc instance. Không đưa request ID, user ID, order ID hoặc giá trị thay đổi theo từng request vào Resource. Những giá trị này nếu cần thu thập nên nằm ở attributes của span/log hoặc metric dimension có cardinality được kiểm soát.

### 2.2. Instrumentation scope khác Resource

Resource trả lời câu hỏi “service hoặc instance nào tạo telemetry?”. Instrumentation scope trả lời “thư viện hoặc module nào tạo metric?”.

Ví dụ, cùng Resource `checkout-service` có thể chứa metrics từ:

- `com.example.checkout`: số đơn hàng và thời gian xử lý nghiệp vụ.
- `com.example.database`: metrics do lớp truy cập database tạo.
- `io.opentelemetry.instrumentation.tomcat`: metrics từ instrumentation server.

Giữ hai khái niệm riêng giúp backend nhóm metrics theo service, đồng thời xác định nguồn tạo từng nhóm metric.

## 3. MetricReader và thời điểm collection

Instrument nhận measurements khi code gọi `add()`, `record()` hoặc callback quan sát. MetricReader chịu trách nhiệm yêu cầu SDK thu thập dữ liệu và chuyển kết quả đến exporter.

Hai cách collection thường gặp:

| Reader | Cách hoạt động | Trường hợp sử dụng |
|---|---|---|
| PeriodicMetricReader | Tự động collect và export theo chu kỳ | Ứng dụng server chạy liên tục |
| ManualReader hoặc reader kiểm thử tương đương | Cho phép bên gọi chủ động yêu cầu collection | Kiểm thử hoặc pipeline cần điều khiển collection |

Trong ứng dụng Spring Boot phục vụ request liên tục, PeriodicMetricReader thường là lựa chọn phổ biến. Một chu kỳ export 30 giây có nghĩa SDK định kỳ thu thập và gửi các metric data point theo nhịp đó; dashboard có thể có độ trễ tương ứng.

### 3.1. Cấu hình chu kỳ export

Ví dụ tạo PeriodicMetricReader:

~~~java
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

import java.time.Duration;

OtlpGrpcMetricExporter exporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader reader =
    PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .build();
~~~

Đây là ví dụ OTLP/gRPC với endpoint Collector trong mạng nội bộ. Nếu dùng OTLP/HTTP, chọn exporter và endpoint phù hợp với protocol được Collector receiver mở. Không dùng nhầm cổng gRPC và HTTP.

Chu kỳ ngắn giúp dữ liệu đến backend nhanh hơn nhưng làm tăng số lần collection/export. Chu kỳ dài giảm overhead nhưng khiến dashboard và cảnh báo cập nhật chậm. Hãy chọn interval theo yêu cầu quan sát, lưu lượng và khả năng tiếp nhận của Collector.

### 3.2. Collection không đồng nghĩa với export thành công

MetricReader thu thập dữ liệu từ SDK, sau đó exporter thực hiện việc chuyển dữ liệu. Collection có thể thành công trong khi export gặp lỗi mạng hoặc Collector từ chối request.

Khi điều tra metrics bị thiếu, cần phân biệt:

1. Code chưa ghi measurement.
2. Instrument bị View loại bỏ hoặc aggregation không như mong muốn.
3. Reader chưa chạy hoặc chưa collect.
4. Exporter không gửi được dữ liệu.
5. Collector nhận nhưng processor/exporter phía sau làm mất dữ liệu.
6. Backend nhận dữ liệu nhưng truy vấn hoặc nhãn lọc không đúng.

Chỉ kiểm tra dashboard là chưa đủ để xác định lỗi nằm ở bước nào.

## 4. Aggregation: từ measurements đến MetricData

SDK không nhất thiết giữ từng measurement riêng lẻ. Aggregation kết hợp các phép đo theo instrument và attributes thành data point có cấu trúc.

Một số aggregation thường gặp:

| Aggregation | Cách tổng hợp | Instrument thường dùng |
|---|---|---|
| Sum | Cộng các giá trị | Counter, UpDownCounter |
| Last Value | Giữ giá trị quan sát mới nhất | ObservableGauge |
| Explicit Bucket Histogram | Đếm phép đo theo các khoảng định nghĩa trước | Histogram |
| Exponential Histogram | Tổng hợp vào bucket theo thang lũy thừa | Histogram |
| Drop | Loại dữ liệu khỏi output aggregation | Instrument được View chọn để loại |

Ví dụ, Counter có thể tạo một Sum data point; Histogram tạo Histogram data point chứa count, sum và bucket data. ObservableGauge thường tạo Last Value cho mỗi tập attributes được quan sát.

### 4.1. Synchronous và asynchronous instruments

Synchronous instruments được code gọi trực tiếp khi có sự kiện:

- Counter: `add()`.
- UpDownCounter: `add()` với giá trị dương hoặc âm.
- Histogram: `record()`.

Asynchronous instruments được SDK đọc thông qua callback trong lúc collection. Callback cung cấp giá trị quan sát tại thời điểm reader thu thập, phù hợp với trạng thái như bộ nhớ JVM hoặc số kết nối hiện tại.

Không dùng callback asynchronous để ghi lại sự kiện đã xảy ra trong quá khứ. Nếu cần đếm sự kiện, hãy dùng Counter đồng bộ. Callback nên đọc trạng thái hiện tại nhanh, không chặn và không thực hiện truy vấn mạng nặng trong lúc collection.

### 4.2. Attributes tạo ra các chuỗi dữ liệu riêng

Mỗi tổ hợp attributes có thể tạo một data point riêng. Với metric `checkout.orders.created`, nếu có hai thuộc tính `checkout.channel` và `checkout.result`, số chuỗi có thể tăng theo tích số lượng giá trị của từng thuộc tính.

Ví dụ:

| `checkout.channel` | `checkout.result` | Chuỗi metric |
|---|---|---|
| web | success | 1 |
| web | rejected | 2 |
| mobile | success | 3 |
| mobile | rejected | 4 |

Attributes có tập giá trị nhỏ giúp metric dễ tổng hợp. Không đưa ID động như order ID, customer ID, trace ID hoặc email vào metric attributes vì cardinality có thể tăng theo số request.

## 5. Dùng View để kiểm soát metric output

View cho phép ứng dụng chọn instrument và định nghĩa cách SDK hiển thị hoặc tổng hợp dữ liệu đó. View có thể áp dụng cho một instrument theo tên, loại, Meter scope hoặc các điều kiện selector được SDK hỗ trợ.

Các mục đích thường gặp:

- Đổi tên metric trong output.
- Thay đổi description hoặc unit metadata theo cấu hình View hỗ trợ.
- Chọn aggregation cho Histogram.
- Giữ lại hoặc loại bỏ một số attributes.
- Loại bỏ instrument không cần xuất.

### 5.1. Cấu hình bucket cho Histogram

Ví dụ View đặt bucket boundaries cho histogram thời lượng checkout:

~~~java
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;

import java.util.Arrays;

InstrumentSelector selector =
    InstrumentSelector.builder()
        .setType(InstrumentType.HISTOGRAM)
        .setName("checkout.operation.duration")
        .build();

View latencyView =
    View.builder()
        .setAggregation(
            Aggregation.explicitBucketHistogram(
                Arrays.asList(
                    0.01, 0.025, 0.05, 0.1,
                    0.2, 0.3, 0.5, 1.0, 2.5
                )
            )
        )
        .build();
~~~

Sau đó đăng ký View vào provider:

~~~java
SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .registerView(selector, latencyView)
        .build();
~~~

Ranh giới nên phản ánh miền thời lượng thực tế và ngưỡng SLO. Nếu SLO là 300 ms, một bucket boundary tại 0.3 giây giúp truy vấn tỷ lệ request dưới ngưỡng dễ và chính xác hơn.

### 5.2. Giới hạn attributes bằng View

Nếu một instrument chỉ cần phân tích theo method và route, có thể dùng attribute filter trong View để loại các chiều không cần thiết. Cách này giảm cardinality và ngăn dữ liệu không cần thiết đi vào backend.

Cần nhớ rằng filter chỉ tác động đến metric output; nó không phải cơ chế bảo vệ dữ liệu nhạy cảm duy nhất. Không nên ghi credential, thông tin cá nhân hoặc payload bí mật vào metric ngay từ đầu.

### 5.3. Selector phải khớp instrument thực tế

Một View có selector theo tên `checkout.operation.duration` sẽ không áp dụng cho instrument có tên khác. Nếu selector quá rộng, View có thể tác động đến nhiều instrument ngoài ý muốn.

Sau khi cấu hình View, kiểm tra metric output để xác nhận:

- Instrument đã được chọn.
- Tên metric và aggregation đúng.
- Attributes được giữ hoặc loại như dự kiến.
- Các instrument khác không bị ảnh hưởng ngoài ý muốn.

## 6. Temporality: Delta và Cumulative

Temporality mô tả cách data point biểu diễn measurements theo thời gian.

- **Cumulative:** data point chứa thống kê tích lũy từ điểm bắt đầu của chuỗi metric.
- **Delta:** data point chứa thống kê mới phát sinh trong khoảng kể từ lần collection trước.

Ví dụ một Counter tăng thêm 5, rồi tăng thêm 3:

| Lần collection | Delta | Cumulative |
|---|---:|---:|
| Lần 1 | 5 | 5 |
| Lần 2 | 3 | 8 |
| Lần 3, không có sự kiện mới | 0 | 8 |

Với Histogram, count, sum và bucket counts cũng tuân theo temporality tương ứng. Backend cần hiểu temporality để tính rate, tổng hoặc phân vị chính xác.

### 6.1. Vì sao temporality quan trọng?

Nếu backend hiểu cumulative như delta và cộng các điểm liên tiếp, dữ liệu sẽ bị đếm lặp. Nếu backend hiểu delta như cumulative, phép tính có thể bỏ sót hoặc diễn giải sai tốc độ tăng.

OTLP MetricExporter và MetricReader phối hợp theo temporality mà SDK/exporter hỗ trợ. Không nên tự chuyển đổi bằng cách cộng hoặc trừ số liệu ở ứng dụng nếu exporter và backend đã xử lý đúng giao thức.

### 6.2. Reset và nhận diện chuỗi metric

Cumulative data có thể bắt đầu lại khi process khởi động lại hoặc khi identity của metric stream thay đổi. Backend cần dùng Resource, attributes và thông tin thời gian để phân biệt chuỗi mới với chuỗi cũ.

Nếu dashboard có spike hoặc counter reset, hãy kiểm tra restart của pod, Resource identity, temporality và cách backend tính rate. Không diễn giải mọi thay đổi giảm của cumulative counter như một sự kiện nghiệp vụ giảm.

## 7. Cấu hình SdkMeterProvider hoàn chỉnh

Ví dụ sau ghép Resource, View và PeriodicMetricReader với OTLP exporter:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.InstrumentSelector;
import io.opentelemetry.sdk.metrics.InstrumentType;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.View;
import io.opentelemetry.sdk.metrics.Aggregation;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.sdk.resources.Resource;

import java.time.Duration;
import java.util.Arrays;

Resource resource = Resource.create(
    Attributes.of(
        AttributeKey.stringKey("service.name"), "checkout-service",
        AttributeKey.stringKey("service.version"), "1.4.0",
        AttributeKey.stringKey("deployment.environment.name"), "production"
    )
);

OtlpGrpcMetricExporter exporter =
    OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

PeriodicMetricReader reader =
    PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .build();

InstrumentSelector latencySelector =
    InstrumentSelector.builder()
        .setType(InstrumentType.HISTOGRAM)
        .setName("checkout.operation.duration")
        .build();

View latencyView =
    View.builder()
        .setAggregation(
            Aggregation.explicitBucketHistogram(
                Arrays.asList(
                    0.01, 0.025, 0.05, 0.1,
                    0.2, 0.3, 0.5, 1.0, 2.5
                )
            )
        )
        .build();

SdkMeterProvider meterProvider =
    SdkMeterProvider.builder()
        .setResource(resource)
        .registerMetricReader(reader)
        .registerView(latencySelector, latencyView)
        .build();
~~~

Provider này quản lý pipeline metrics cho ứng dụng tự sở hữu SDK. Nếu ứng dụng đang dùng Java agent hoặc Spring Boot starter đã tạo MeterProvider, hãy cấu hình qua integration đó. Tạo thêm một provider độc lập có thể làm metric bị chia thành hai pipeline, hai Resource hoặc hai exporter.

### 7.1. Tạo OpenTelemetrySdk và lấy Meter

Sau khi tạo provider, gắn nó vào OpenTelemetry SDK:

~~~java
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.sdk.OpenTelemetrySdk;

OpenTelemetrySdk openTelemetrySdk =
    OpenTelemetrySdk.builder()
        .setMeterProvider(meterProvider)
        .build();

Meter meter = openTelemetrySdk.getMeter(
    "com.example.checkout",
    "1.4.0"
);
~~~

Từ Meter, tạo instruments một lần và lưu chúng trong component hoặc Spring bean. Các service nghiệp vụ dùng lại instrument để ghi measurements.

### 7.2. Ghi metrics trong Spring Boot

Có thể đóng gói instruments trong một bean:

~~~java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;
import org.springframework.stereotype.Component;

@Component
public class CheckoutMetrics {
    private final LongCounter completedOrders;

    public CheckoutMetrics(Meter meter) {
        this.completedOrders = meter
            .counterBuilder("checkout.orders.completed")
            .setDescription("Number of completed checkout orders")
            .setUnit("{order}")
            .build();
    }

    public void recordCompleted(String channel) {
        completedOrders.add(
            1,
            Attributes.of(
                AttributeKey.stringKey("checkout.channel"),
                channel
            )
        );
    }
}
~~~

Trong ví dụ, bean nhận Meter đã được cấu hình từ provider. Cách đăng ký Meter thành Spring bean tùy thuộc integration và cấu trúc ứng dụng; không tự tạo provider trong mỗi bean. Một cấu hình trung tâm nên sở hữu provider, reader và exporter.

## 8. Luồng export qua OTLP và Collector

Khi MetricReader collect, SDK tạo MetricData theo Resource, instrumentation scope, instrument và aggregation. Exporter chuyển dữ liệu qua OTLP đến Collector.

~~~text
Measurement
   |
   v
Instrument
   |
   v
Aggregation trong SDK
   |
   v
MetricReader.collect()
   |
   v
MetricData
   |
   v
OTLP MetricExporter
   |
   v
Collector OTLP Receiver
   |
   v
Processors
   |
   v
Backend Exporter
~~~

Collector có thể bổ sung batch, memory limiter, transform hoặc filter trước khi gửi dữ liệu đến backend. Vì vậy, việc ứng dụng export thành công chỉ xác nhận bước gửi đến endpoint đã hoàn tất theo phản hồi nhận được; không tự chứng minh backend đã lưu mọi metric.

### 8.1. Kiểm tra theo từng chặng

Khi metric không xuất hiện, kiểm tra theo thứ tự:

1. Code có gọi `add()`, `record()` hoặc callback observable không?
2. Instrument có thuộc MeterProvider đang chạy không?
3. View có chọn instrument hoặc loại bỏ attributes ngoài ý muốn không?
4. Reader có collection theo interval và không bị shutdown sớm không?
5. Exporter có endpoint, protocol, TLS và quyền truy cập đúng không?
6. Collector receiver có nhận metric không?
7. Processor có drop hoặc transform dữ liệu không?
8. Backend có nhận đúng Resource, scope, metric name và attributes không?

Kiểm tra log exporter và Collector giúp xác định dữ liệu dừng ở đâu. Với môi trường phát triển, có thể dùng exporter/reader kiểm thử để xác nhận SDK tạo MetricData trước khi kiểm tra mạng.

### 8.2. Cổng và protocol OTLP

Các cổng mặc định thường gặp:

| Protocol | Cổng mặc định | Ghi chú |
|---|---:|---|
| OTLP/gRPC | 4317 | Dùng exporter gRPC |
| OTLP/HTTP | 4318 | Dùng exporter HTTP/protobuf |

Collector có thể cấu hình cổng khác. Endpoint phải khớp receiver đang mở và exporter phải dùng đúng protocol. Khi triển khai production, cần cấu hình TLS và xác thực nếu đường truyền đi qua mạng không tin cậy.

## 9. Cardinality và giới hạn bộ nhớ

Mỗi tổ hợp Resource và metric attributes có thể tạo một chuỗi dữ liệu. Nếu attributes chứa giá trị gần như duy nhất cho mỗi request, số chuỗi có thể tăng nhanh và làm tăng bộ nhớ SDK, lượng dữ liệu export cùng chi phí backend.

Ví dụ nên dùng:

- `checkout.channel`: web, mobile, partner.
- `checkout.result`: success, rejected, failed.
- `http.request.method`: GET, POST, PUT.
- `http.route`: route template đã chuẩn hóa.

Tránh dùng:

- order ID, customer ID hoặc user ID.
- Trace ID hoặc Span ID.
- URL đầy đủ có query string.
- Exception message hoặc nội dung payload.
- Giá trị timestamp hoặc UUID thay đổi theo request.

Có thể dùng View để lọc attributes và giới hạn cardinality theo khả năng SDK. Tuy nhiên, biện pháp tốt nhất là thiết kế dimensions có tập giá trị nhỏ ngay từ đầu.

## 10. Shutdown và vòng đời Metrics SDK

MetricReader và exporter thường sở hữu worker nền hoặc tài nguyên mạng. Khi ứng dụng dừng, cần shutdown `SdkMeterProvider` để reader ngừng collection, exporter hoàn tất phần dữ liệu đang chờ theo khả năng và giải phóng tài nguyên.

Ví dụ:

~~~java
import io.opentelemetry.sdk.common.CompletableResultCode;

import java.util.concurrent.TimeUnit;

CompletableResultCode result = meterProvider.shutdown();
result.join(5, TimeUnit.SECONDS);

if (!result.isSuccess()) {
    // Ghi nhận lỗi shutdown bằng logging pipeline còn hoạt động.
}
~~~

Trong Spring Boot, nên để một thành phần duy nhất sở hữu lifecycle của provider. Dừng nhận công việc mới và chờ các request/worker cần thiết hoàn tất trước khi shutdown metrics. Nếu dùng Java agent hoặc starter quản lý SDK, hãy để integration đó đóng provider theo lifecycle được hỗ trợ.

Không đóng exporter riêng lẻ nếu MetricReader đang sở hữu exporter đó. Shutdown provider là điểm điều phối đóng các reader và exporter được đăng ký với provider.

## 11. Kiểm thử Metrics SDK

Có thể kiểm thử pipeline metrics mà không cần Collector thật bằng reader hoặc exporter kiểm thử trong môi trường test. Mục tiêu là xác nhận instrument tạo ra data point đúng trước khi kiểm tra transport.

Một bài kiểm thử nên xác minh:

- Resource có đúng `service.name` và `service.version`.
- Instrumentation scope có tên và phiên bản mong muốn.
- Counter có Sum và giá trị đúng.
- Histogram có count, sum và bucket boundaries theo View.
- Attributes được giữ hoặc lọc đúng.
- Reader collect được dữ liệu.
- Shutdown không làm test treo hoặc để worker nền chạy tiếp.

Đối với kiểm thử tích hợp, có thể chạy Collector thử nghiệm và xác nhận OTLP receiver nhận metric. Bài test này kiểm tra cả exporter và protocol; nó bổ sung cho kiểm thử aggregation trong SDK.

Không nên chỉ kiểm tra rằng bean hoặc instrument được khởi tạo. Cần kích hoạt phép đo, collect và xác nhận MetricData hoặc dữ liệu thực nhận ở endpoint kiểm thử.

## 12. Những lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Code ghi measurement nhưng backend không có metric | Provider không có reader hoặc exporter | Kiểm tra pipeline của SdkMeterProvider |
| Metric xuất hiện chậm | PeriodicMetricReader có interval dài | Điều chỉnh interval theo yêu cầu |
| Histogram không có bucket mong muốn | View selector không khớp hoặc aggregation mặc định đang dùng | Kiểm tra selector và View |
| Counter bị đếm lặp | Nhầm Delta và Cumulative hoặc query backend sai | Xác minh temporality và phép tính rate |
| Số time series tăng mạnh | Attributes có cardinality cao | Chuẩn hóa và lọc dimensions |
| Metrics thiếu Resource attributes | Provider dùng Resource không đúng hoặc bị thay thế | Kiểm tra Resource của provider |
| Có hai bộ metrics tương tự | Ứng dụng vừa dùng agent vừa tạo provider riêng | Xác định một pipeline sở hữu instrument |
| Exporter báo lỗi kết nối | Sai endpoint, protocol, TLS hoặc DNS | Kiểm tra receiver Collector và network |
| Metrics mất khi shutdown | Provider bị đóng trước khi collection/export hoàn tất | Điều phối graceful shutdown và deadline |
| Metric có dữ liệu nhưng dashboard trống | Query sai tên, unit hoặc labels | Kiểm tra MetricData và metadata ở backend |

## 13. Nguyên tắc vận hành SdkMeterProvider

- Tạo một provider trung tâm cho pipeline metrics mà ứng dụng sở hữu.
- Dùng Meter và instruments lâu dài; không tạo mới trên mỗi request.
- Gắn Resource phản ánh đúng service, version và environment.
- Chọn MetricReader và interval phù hợp với yêu cầu cập nhật.
- Dùng View để kiểm soát aggregation và dimensions cần thiết.
- Giữ cardinality thấp và tránh attributes chứa ID động.
- Hiểu rõ Delta/Cumulative trước khi viết truy vấn backend.
- Dùng OTLP exporter có protocol khớp receiver của Collector.
- Theo dõi lỗi collection/export và trạng thái Collector.
- Shutdown provider đúng thứ tự khi ứng dụng dừng.
- Không tạo pipeline thứ hai nếu Java agent hoặc Spring Boot starter đã quản lý provider.
- Kiểm thử MetricData trước, sau đó kiểm thử export đến Collector.

## 14. Checklist triển khai

- [ ] Đã xác định code dùng Metrics API và provider nào triển khai SDK.
- [ ] SdkMeterProvider có Resource đúng.
- [ ] Meter có instrumentation scope rõ ràng.
- [ ] Instruments được tạo một lần và tái sử dụng.
- [ ] MetricReader được đăng ký với provider.
- [ ] Exporter và OTLP protocol khớp Collector receiver.
- [ ] View/aggregation phù hợp loại instrument và SLO.
- [ ] Attributes có cardinality được kiểm soát.
- [ ] Đã xác định Delta hoặc Cumulative temporality.
- [ ] Đã kiểm tra MetricData sau collection.
- [ ] Đã kiểm tra Collector nhận và chuyển tiếp metrics.
- [ ] Lifecycle shutdown có deadline và không đóng exporter quá sớm.

## Kết luận

`SdkMeterProvider` quản lý pipeline metrics của ứng dụng: Resource và Meter, View, aggregation, MetricReader cùng vòng đời exporter. Instrument nhận measurements; SDK tổng hợp chúng thành MetricData; reader thu thập theo chu kỳ hoặc theo yêu cầu; exporter chuyển dữ liệu đến Collector qua OTLP. Khi cấu hình nhất quán, kiểm soát cardinality và shutdown đúng thứ tự, metrics từ Java/Spring Boot có thể được xuất ổn định và truy vấn chính xác ở backend.
