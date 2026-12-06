# MetricReader, PeriodicMetricReader và chu kỳ thu thập

Trong ứng dụng Java/Spring Boot, mã nghiệp vụ ghi measurements vào Counter, Histogram, UpDownCounter hoặc các observable instruments. Những lời gọi ghi nhận này chưa đồng nghĩa dữ liệu đã được gửi đến Collector. OpenTelemetry SDK cần một cơ chế đọc và thu thập các phép đo, tổng hợp chúng thành metric data rồi chuyển cho exporter. Cơ chế đó là **MetricReader**.

`PeriodicMetricReader` là một triển khai phổ biến: nó định kỳ yêu cầu SDK thu thập metrics rồi gọi `MetricExporter` để xuất dữ liệu. Chu kỳ thu thập quyết định độ trễ trước khi backend nhìn thấy điểm đo mới, lượng dữ liệu mỗi lần xuất và overhead của pipeline. Cấu hình reader phù hợp giúp cân bằng độ mới của dashboard với chi phí collection, serialization và vận chuyển.

## 1. Luồng dữ liệu metrics trong SDK

Các lớp tham gia vào pipeline có trách nhiệm riêng:

| Thành phần | Trách nhiệm |
|---|---|
| Metric API instruments | Nhận measurements từ mã ứng dụng hoặc callback observable |
| SDK aggregation | Kết hợp measurements theo instrument, attributes và aggregation phù hợp |
| `MetricReader` | Yêu cầu SDK collect, quyết định cách đọc dữ liệu và điều phối việc cung cấp metric data cho exporter |
| `PeriodicMetricReader` | Kích hoạt collection theo chu kỳ và gọi exporter cho mỗi lần export |
| `MetricExporter` | Chuyển metric data sang giao thức/định dạng đích, ví dụ OTLP |
| OpenTelemetry Collector | Nhận telemetry, xử lý qua pipeline và định tuyến đến backend |
| Backend | Lưu trữ, truy vấn, dashboard và cảnh báo |

```mermaid
flowchart LR
    A[Counter / Histogram / Observable instruments] --> B[SDK aggregation]
    B --> C[PeriodicMetricReader: MetricReader]
    C --> D[MetricExporter: OTLP]
    D --> E[OpenTelemetry Collector]
    E --> F[Metrics backend]
```

`MetricReader` thuộc pipeline trong tiến trình ứng dụng. Nó không phải Collector và không tự cung cấp nơi lưu trữ metrics. `MetricExporter` chịu trách nhiệm xuất dữ liệu ra ngoài; Collector là một dịch vụ riêng có thể nhận, lọc, batch và chuyển tiếp metrics.

## 2. MetricReader làm gì?

MetricReader là ranh giới giữa việc ghi measurements và việc đọc metric data đã được SDK tổng hợp. Khi collection diễn ra, SDK lấy dữ liệu từ các instruments và các callback observable, áp dụng aggregation cùng cấu hình liên quan, rồi reader cung cấp kết quả cho exporter hoặc cơ chế đọc tương ứng.

Với synchronous instruments như Counter và Histogram, mã ứng dụng ghi measurements khi sự kiện xảy ra. SDK tích lũy chúng trong cấu trúc aggregation cho đến khi reader collect. Với asynchronous instruments như ObservableGauge, callback được gọi trong quá trình collection để đọc snapshot tại thời điểm đó.

Điều này có nghĩa:

- Gọi `counter.add(1)` không lập tức gửi một request đến Collector.
- Gọi `histogram.record(duration)` ghi một measurement để SDK tổng hợp.
- Callback của ObservableGauge thường được gọi khi reader thu thập, không phải mỗi khi trạng thái nguồn thay đổi.
- Reader quyết định khi nào dữ liệu được đọc và chuyển đến exporter.
- Exporter có thể gửi thành công hoặc thất bại; việc collect không bảo đảm backend đã lưu dữ liệu.

## 3. PeriodicMetricReader: collection và export theo chu kỳ

`PeriodicMetricReader` gắn một `MetricExporter` với lịch thu thập định kỳ. Mỗi chu kỳ, reader yêu cầu SDK collect metric data và sau đó gọi exporter. Chu kỳ được cấu hình bằng `Duration`.

Ví dụ tạo reader xuất OTLP/gRPC đến Collector:

```java
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.export.MetricExporter;
import io.opentelemetry.sdk.metrics.export.MetricReader;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;

import java.time.Duration;

MetricExporter exporter = OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

MetricReader reader = PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .setTimeout(Duration.ofSeconds(10))
        .build();
```

Trong ví dụ, reader yêu cầu collection theo chu kỳ 30 giây và đặt timeout 10 giây cho thao tác export theo cấu hình của PeriodicMetricReader. Đây là giá trị minh họa; cần chọn theo lưu lượng, khả năng xử lý của Collector, kích thước metric batch và yêu cầu độ mới dữ liệu.

`setInterval(...)` điều chỉnh tần suất thu thập/xuất. `setTimeout(...)` giới hạn thời gian cho hoạt động export theo reader; nó không phải timeout của request HTTP nghiệp vụ và không hủy các thao tác nghiệp vụ đang chạy trong ứng dụng.

Không dựa vào một giá trị mặc định được nhớ từ phiên bản khác. Hãy cấu hình rõ interval và timeout nếu hệ thống có yêu cầu vận hành cụ thể, đồng thời kiểm tra API của đúng phiên bản OpenTelemetry Java đang dùng.

## 4. Chu kỳ collection ảnh hưởng điều gì?

Chu kỳ ngắn giúp dữ liệu xuất hiện nhanh hơn, nhưng làm tăng số lần collection và số lần export. Chu kỳ dài giảm tần suất gọi exporter và overhead vận chuyển, nhưng dashboard và cảnh báo nhận dữ liệu chậm hơn.

| Chu kỳ | Ưu điểm | Đánh đổi |
|---|---|---|
| Ngắn | Phát hiện thay đổi nhanh, dữ liệu gần thời gian thực hơn | Nhiều lần collection/export, tăng overhead và lượng request mạng |
| Dài | Giảm tần suất export, phù hợp khi ưu tiên tiết kiệm tài nguyên | Tăng độ trễ quan sát; biến động ngắn có thể không xuất hiện ở snapshot |

Ví dụ, với interval 30 giây, một thay đổi vừa xảy ra có thể phải chờ gần một chu kỳ mới được thu thập, chưa kể thời gian export và xử lý ở Collector/backend. Đây là độ trễ quan sát, không phải độ trễ xử lý request.

Không nên chọn interval cực ngắn chỉ để dashboard trông “real-time”. Nếu hệ thống có hàng nghìn chuỗi metric và nhiều instance, mỗi lần export có thể tạo payload đáng kể. Hãy đo thời gian collection/export, kích thước batch, số điểm dữ liệu và độ trễ đến backend trước khi điều chỉnh.

## 5. Kết hợp MetricReader với SdkMeterProvider

Ứng dụng đăng ký reader với `SdkMeterProvider`. Provider quản lý meters, instruments, aggregation và reader. Sau đó, `OpenTelemetrySdk` dùng provider này để cung cấp Metrics API cho các thành phần ứng dụng.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.MetricExporter;
import io.opentelemetry.sdk.metrics.export.MetricReader;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import io.opentelemetry.sdk.resources.Resource;

import java.time.Duration;

MetricExporter exporter = OtlpGrpcMetricExporter.builder()
        .setEndpoint("http://otel-collector:4317")
        .build();

MetricReader reader = PeriodicMetricReader.builder(exporter)
        .setInterval(Duration.ofSeconds(30))
        .setTimeout(Duration.ofSeconds(10))
        .build();

Resource resource = Resource.getDefault().merge(
        Resource.create(Attributes.of(
                AttributeKey.stringKey("service.name"), "checkout-api",
                AttributeKey.stringKey("service.version"), "1.4.2")));

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
        .setResource(resource)
        .registerMetricReader(reader)
        .build();

OpenTelemetry openTelemetry = OpenTelemetrySdk.builder()
        .setMeterProvider(meterProvider)
        .build();
```

Đây là ví dụ cấu hình phần metrics. Ứng dụng production còn cần quản lý provider theo vòng đời và cấu hình các tín hiệu khác nếu dùng traces hoặc logs. Nếu Java agent hoặc Spring Boot starter đã khởi tạo SDK, hãy dùng cơ chế cấu hình của integration đó thay vì tạo thêm một `SdkMeterProvider` toàn cục cạnh tranh.

## 6. Synchronous và asynchronous instruments được collect ra sao?

Reader thu thập cả dữ liệu từ synchronous và asynchronous instruments, nhưng cách tạo measurements khác nhau.

**Synchronous instruments** như Counter, UpDownCounter và Histogram nhận lời gọi trực tiếp từ mã ứng dụng:

```java
LongCounter requests = meter.counterBuilder("http.server.requests")
        .setUnit("{request}")
        .build();

requests.add(1, Attributes.of(
        AttributeKey.stringKey("http.request.method"), "POST"));
```

Lời gọi `add` cập nhật aggregation trong SDK. Đến chu kỳ collection, reader đọc kết quả đã tổng hợp.

**Asynchronous instruments** như ObservableGauge đăng ký callback:

```java
meter.gaugeBuilder("worker.queue.depth")
        .ofLongs()
        .setUnit("{task}")
        .buildWithCallback(measurement ->
                measurement.record(queue.size()));
```

Callback được gọi khi collection diễn ra và đọc snapshot hiện tại. Vì callback chạy trong đường collection, nó cần ngắn, không blocking và tránh gọi dịch vụ mạng hoặc database.

Nếu reader collection quá dày, callback chạy thường xuyên hơn và có thể tăng overhead. Nếu quá thưa, trạng thái thay đổi giữa hai lần collection có thể không được quan sát. Chọn interval cần xét cả số synchronous measurements lẫn chi phí callback asynchronous.

## 7. Temporality và aggregation do reader/exporter phối hợp

MetricReader và exporter tham gia quyết định cách dữ liệu được biểu diễn khi xuất. Một khác biệt quan trọng là **temporality**:

- **Cumulative**: điểm dữ liệu biểu diễn tổng tích lũy từ thời điểm bắt đầu của chuỗi đến lần collection hiện tại.
- **Delta**: điểm dữ liệu biểu diễn lượng mới phát sinh kể từ lần collection trước.

Ví dụ Counter nhận thêm 4, 3 và 5 ở ba khoảng:

| Lần collection | Lượng mới | Cumulative | Delta |
|---|---:|---:|---:|
| 1 | 4 | 4 | 4 |
| 2 | 3 | 7 | 3 |
| 3 | 5 | 12 | 5 |

Ứng dụng vẫn gọi `counter.add(...)` theo cùng semantics; cách biểu diễn do SDK reader/exporter và khả năng backend quyết định. Không giả định mọi exporter hoặc backend hỗ trợ cùng một temporality. Kiểm tra cấu hình và tài liệu phiên bản để bảo đảm downstream hiểu đúng loại dữ liệu.

Aggregation cũng quyết định measurements được tổng hợp thành Sum, Histogram hoặc dạng dữ liệu phù hợp. Views và cấu hình SDK có thể điều chỉnh aggregation, thuộc tính được giữ lại hoặc giới hạn cardinality. Reader thu thập kết quả aggregation; nó không biến một Counter thành Gauge theo ý nghĩa nghiệp vụ.

## 8. Có thể đăng ký nhiều MetricReader không?

Một `SdkMeterProvider` có thể đăng ký nhiều readers. Điều này hữu ích khi cần xuất cùng metrics đến nhiều đích hoặc dùng reader có cách thu thập khác nhau. Mỗi reader có thể có exporter, interval và yêu cầu aggregation/temporality riêng.

Tuy nhiên, nhiều reader cũng có chi phí:

- Mỗi reader có thể yêu cầu collection riêng.
- Mỗi exporter tạo thêm lưu lượng mạng và công việc serialization.
- Các reader có thể tạo dữ liệu với temporality hoặc aggregation khác nhau.
- Cấu hình lặp có thể làm backend nhận metric trùng nếu hai pipeline cùng ghi vào một đích mà không có chủ đích.

Chỉ đăng ký nhiều reader khi có yêu cầu rõ ràng. Nếu một Collector có thể định tuyến metrics đến nhiều backend, thường có thể giữ một reader/exporter ở ứng dụng và tập trung routing ở Collector.

## 9. Reader, exporter và Collector không thay thế nhau

Ba thành phần thường bị nhầm vì đều nằm trên đường dữ liệu:

| Thành phần | Chạy ở đâu? | Việc chính | Ví dụ cấu hình |
|---|---|---|---|
| MetricReader | Trong tiến trình ứng dụng | Collect dữ liệu từ SDK theo cách reader hỗ trợ | `PeriodicMetricReader` |
| MetricExporter | Trong tiến trình ứng dụng | Serialize và gửi metric data ra ngoài | `OtlpGrpcMetricExporter` |
| Collector | Tiến trình/dịch vụ riêng | Nhận, xử lý, lọc, batch và định tuyến telemetry | OTLP receiver + processors + exporters |

Địa chỉ trong `OtlpGrpcMetricExporter.setEndpoint(...)` là endpoint của Collector hoặc backend nhận OTLP, không phải địa chỉ của MetricReader. Reader không cần biết backend lưu trữ nào được dùng; exporter chịu trách nhiệm giao thức vận chuyển.

## 10. Timeout, lỗi export và dữ liệu bị mất

PeriodicMetricReader có thể đặt timeout cho thao tác export. Nếu Collector không phản hồi trong thời hạn hoặc kết nối bị lỗi, lần export có thể thất bại. Điều đó không có nghĩa mã nghiệp vụ ngừng ghi metrics; ứng dụng vẫn có thể tiếp tục cập nhật aggregation trong SDK.

Không nên giả định mọi exporter tự retry vô hạn hoặc giữ mọi batch đến khi Collector hoạt động lại. Chính sách retry, queueing, timeout và khả năng mất dữ liệu phụ thuộc exporter, reader và các lớp downstream. Với pipeline OTLP, cần quan sát log/diagnostic của exporter, Collector receiver/exporter và các chỉ số nội bộ của pipeline.

Các điểm cần kiểm tra:

- Endpoint, port và giao thức OTLP có khớp không (gRPC thường dùng 4317, HTTP thường dùng 4318 theo cấu hình Collector phổ biến).
- DNS, network policy, TLS và authentication có cho phép kết nối không.
- Export timeout có quá ngắn so với kích thước batch và tải thực tế không.
- Collector có nhận được request nhưng drop do memory limit, queue đầy hoặc processor/filter không?
- Backend có nhận dữ liệu nhưng truy vấn sai Resource, metric name hoặc temporality không?

## 11. Flush và shutdown theo vòng đời ứng dụng

Metrics có thể đang nằm trong aggregation hoặc chờ reader/exporter xử lý khi ứng dụng dừng. Ứng dụng cần cho SDK thời gian thực hiện flush/shutdown theo lifecycle. `SdkMeterProvider` cung cấp `forceFlush()` và `close()`/shutdown để yêu cầu xử lý dữ liệu còn chờ và kết thúc reader.

Trong Spring Boot, nếu ứng dụng tự sở hữu SDK, đăng ký provider như bean có destroy method hoặc dùng lifecycle hook phù hợp để provider được đóng khi ApplicationContext dừng. Không đóng provider ngay sau khi khởi tạo hoặc sau mỗi request.

Ví dụ khai báo bean quản lý provider:

```java
@Configuration
public class MetricsConfiguration {
    @Bean(destroyMethod = "close")
    public SdkMeterProvider sdkMeterProvider() {
        MetricExporter exporter = OtlpGrpcMetricExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .build();

        MetricReader reader = PeriodicMetricReader.builder(exporter)
                .setInterval(Duration.ofSeconds(30))
                .setTimeout(Duration.ofSeconds(10))
                .build();

        return SdkMeterProvider.builder()
                .registerMetricReader(reader)
                .build();
    }

    @Bean
    public OpenTelemetry openTelemetry(SdkMeterProvider meterProvider) {
        return OpenTelemetrySdk.builder()
                .setMeterProvider(meterProvider)
                .build();
    }
}
```

Đây là mẫu cho ứng dụng tự cấu hình SDK. Nếu Spring Boot starter hoặc Java agent quản lý provider, không tạo bean thứ hai như ví dụ này. `close()` không thể bảo đảm dữ liệu đã được backend lưu thành công nếu network hoặc Collector đang lỗi; cần cấu hình shutdown grace period phù hợp và kiểm tra trạng thái export.

## 12. Chọn interval theo nhu cầu vận hành

Không có một chu kỳ tối ưu cho mọi metrics. Có thể bắt đầu bằng các câu hỏi:

1. Dashboard hoặc alert cần dữ liệu mới trong bao lâu?
2. Metric thay đổi nhanh đến mức nào? Có đỉnh ngắn cần quan sát không?
3. Có bao nhiêu instance và bao nhiêu chuỗi metric được xuất?
4. Callback asynchronous có tốn thời gian đọc snapshot không?
5. Collector/backend xử lý được bao nhiêu request và data points mỗi giây?
6. Mức mất dữ liệu có thể chấp nhận khi ứng dụng restart hoặc export timeout là bao nhiêu?

Sau khi chọn interval ban đầu, đo collection duration, export duration, batch size, lỗi export và độ trễ backend. Điều chỉnh theo dữ liệu thực tế thay vì chỉ giảm interval để làm dashboard cập nhật nhanh hơn.

## 13. Troubleshooting MetricReader và PeriodicMetricReader

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Có lời gọi `counter.add` nhưng backend không thấy metric | Chưa đăng ký reader, SDK chưa được nối với API hoặc exporter chưa hoạt động | Kiểm tra MeterProvider, reader registration và exporter |
| Metric chỉ xuất hiện sau một khoảng trễ | Interval collection dài hoặc export/backend chậm | Đối chiếu interval, export duration và backend ingestion delay |
| ObservableGauge không có điểm | Callback chưa chạy, reader chưa collect hoặc callback không record | Kiểm tra reader và callback execution |
| Metrics bị trùng | Nhiều reader/exporter hoặc hai SDK cùng xuất | Kiểm tra số provider, reader và endpoint |
| Export timeout | Collector/network chậm, batch lớn hoặc timeout quá ngắn | Kiểm tra collector load, payload và timeout |
| Counter giảm về giá trị thấp sau restart | Cumulative stream có start time mới/reset | Kiểm tra process restart và cách backend xử lý reset |
| Dashboard tính tổng sai | Backend diễn giải temporality hoặc aggregation không đúng | Kiểm tra Sum temporality, aggregation và query |
| Ứng dụng dừng mất điểm cuối | Provider không được flush/close đúng lifecycle hoặc shutdown grace period quá ngắn | Kiểm tra Spring bean destruction và shutdown logs |

Khi chẩn đoán, đi theo thứ tự: instrument có ghi không; SDK có nhận measurement không; reader có collect không; exporter có gửi không; Collector có nhận và xử lý không; backend có lưu và truy vấn đúng không. Cách kiểm tra theo ranh giới này giúp phân biệt lỗi instrument với lỗi collection hoặc vận chuyển.

## Checklist triển khai

- [ ] `SdkMeterProvider` đăng ký ít nhất một MetricReader phù hợp.
- [ ] Dùng `PeriodicMetricReader` khi cần collection/export định kỳ.
- [ ] Interval và timeout được cấu hình rõ theo nhu cầu quan sát và tải hệ thống.
- [ ] Hiểu synchronous measurements được SDK aggregation và asynchronous callbacks được gọi khi collection.
- [ ] MetricExporter trỏ đến đúng OTLP endpoint; Collector có receiver/pipeline tương ứng.
- [ ] Temporality và aggregation tương thích với backend.
- [ ] Không đăng ký nhiều reader/exporter trùng lặp ngoài chủ đích.
- [ ] Callback observable nhanh, không blocking và không gọi dịch vụ từ xa.
- [ ] SDK provider được flush/close theo lifecycle ứng dụng.
- [ ] Theo dõi collection duration, export timeout, lỗi exporter và độ trễ ingestion.

MetricReader quyết định cách SDK thu thập metric data; PeriodicMetricReader bổ sung lịch collect/export định kỳ; MetricExporter chuyển dữ liệu đến Collector hoặc backend. Khi cấu hình rõ chu kỳ, timeout, temporality và lifecycle, ứng dụng Java/Spring Boot có thể xuất metrics đều đặn mà vẫn kiểm soát được độ trễ quan sát, overhead và rủi ro mất dữ liệu khi shutdown.
