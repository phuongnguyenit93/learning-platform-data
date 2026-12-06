# Số đo nghiệp vụ với Meter được quản lý đúng vòng đời

OpenTelemetry Metrics API cho phép ứng dụng ghi nhận những số đo phản ánh hoạt động nghiệp vụ như số đơn hàng được tạo, số lần thanh toán thành công, số lượt đặt chỗ tồn kho hoặc thời gian hoàn tất một quy trình. Để các số đo này nhất quán và không tạo overhead không cần thiết, ứng dụng cần quản lý đúng vòng đời của `Meter` và các instrument được tạo từ nó.

Trong Java/Spring Boot, `Meter` đại diện cho một instrumentation scope dùng để tạo các metric instrument. `Counter`, `UpDownCounter`, `Histogram` và các instrument khác nên được tạo một lần trong lúc khởi tạo bean hoặc thành phần instrumentation, sau đó được tái sử dụng khi nghiệp vụ chạy. Không tạo Meter hoặc instrument mới cho từng request. `Meter` và các synchronous instrument không cần đóng riêng; vòng đời SDK/provider do ứng dụng hoặc starter/agent sở hữu.

## Meter đại diện cho instrumentation scope

Một `Meter` được lấy từ `OpenTelemetry` với tên và tùy chọn version của thành phần tạo metric. Tên scope thường là tên package, thư viện hoặc module chịu trách nhiệm phát số đo. Nó giúp người đọc biết metric đến từ instrumentation nào.

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.Meter;

Meter meter = openTelemetry.getMeter(
        "com.example.orders.metrics",
        "1.0.0");
```

Trong ví dụ, `com.example.orders.metrics` là tên instrumentation scope; `1.0.0` là version của instrumentation module. Đây không phải `service.name`. `service.name` thuộc Resource và nhận diện dịch vụ đang chạy, ví dụ `order-service`; Meter scope nhận diện thành phần phát metric trong dịch vụ đó.

Một ứng dụng có thể có nhiều Meter cho các instrumentation scope khác nhau, nhưng không nên tạo Meter theo từng request hoặc theo từng đối tượng nghiệp vụ. Hãy chọn scope ổn định cho module hoặc thư viện và tái sử dụng Meter trong vòng đời ứng dụng.

## Phân biệt Meter, MeterProvider và instrument

| Thành phần | Trách nhiệm | Vòng đời |
| --- | --- | --- |
| `OpenTelemetry` | Điểm truy cập API traces, metrics, logs và propagators. | Thường tồn tại suốt vòng đời tiến trình. |
| `MeterProvider` | Cung cấp Meter và kết nối SDK với Resource, views, readers và aggregation. | Được khởi tạo một lần và shutdown khi ứng dụng dừng nếu ứng dụng sở hữu SDK. |
| `Meter` | Tạo các instrument trong một instrumentation scope. | Tái sử dụng; không cần đóng riêng. |
| Synchronous instrument | Ghi số đo khi nghiệp vụ gọi `add()` hoặc `record()`. | Tạo một lần và tái sử dụng; không cần đóng riêng. |
| Observable instrument | Đăng ký callback để SDK đọc giá trị lúc collection. | Cần giữ registration và đóng khi không còn dùng. |

Trong kiến trúc dùng Spring Boot starter hoặc Java Agent, provider có thể do thành phần tích hợp quản lý. Khi đó, ứng dụng nên dùng `OpenTelemetry` mà tích hợp cung cấp và tránh tạo thêm `SdkMeterProvider` độc lập. Nếu tự quản lý SDK, ứng dụng chịu trách nhiệm khởi tạo provider, cấu hình reader/exporter và đóng provider đúng lúc.

## Chọn instrument theo ý nghĩa nghiệp vụ

Mỗi instrument có ngữ nghĩa riêng. Chọn instrument dựa trên câu hỏi vận hành cần trả lời:

| Instrument | Dùng khi | Ví dụ nghiệp vụ |
| --- | --- | --- |
| `Counter` / `LongCounter` | Đếm sự kiện tích lũy, chỉ tăng. | Số đơn hàng được tạo, số thanh toán được chấp nhận. |
| `UpDownCounter` / `LongUpDownCounter` | Theo dõi tổng có thể tăng hoặc giảm bằng các delta. | Số đơn hàng đang xử lý, số tác vụ đang hoạt động. |
| `Histogram` / `DoubleHistogram` | Ghi nhận phân bố giá trị hoặc thời lượng. | Thời gian xử lý đơn hàng, giá trị giỏ hàng. |
| `Gauge` / `ObservableGauge` | Đọc giá trị hiện tại tại thời điểm collection. | Độ sâu queue hoặc số kết nối hiện có do hệ thống khác quản lý. |

Ví dụ, `orders.created` là counter vì mỗi đơn được tạo làm tổng tăng một đơn vị. `orders.active` có thể là UpDownCounter nếu ứng dụng tăng khi bắt đầu xử lý và giảm khi kết thúc. `order.processing.duration` là histogram vì nhóm cần xem phân bố thời gian thay vì chỉ một giá trị trung bình. `queue.depth` thường là observable gauge nếu callback đọc trạng thái hiện tại từ queue.

Không dùng Counter để ghi giá trị có thể giảm. Không dùng Gauge thay cho histogram khi cần phân tích phân bố. Không dùng metric để lưu từng định danh đơn hàng hoặc request; traces và logs phù hợp hơn cho điều tra một trường hợp cụ thể.

## Tạo instrument một lần và tái sử dụng

Tạo Meter và instrument trong constructor hoặc bước khởi tạo bean. Ví dụ một thành phần metrics cho quy trình đơn hàng:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.DoubleHistogram;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.LongUpDownCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("order.channel");
    private static final AttributeKey<String> RESULT =
            AttributeKey.stringKey("order.result");

    private final LongCounter ordersCreated;
    private final LongUpDownCounter ordersActive;
    private final DoubleHistogram processingDuration;

    public OrderMetrics(Meter meter) {
        this.ordersCreated = meter.counterBuilder("orders.created")
                .setDescription("Number of successfully created orders")
                .setUnit("{order}")
                .build();

        this.ordersActive = meter.upDownCounterBuilder("orders.active")
                .setDescription("Number of order processing operations in progress")
                .setUnit("{order}")
                .build();

        this.processingDuration = meter.histogramBuilder("order.processing.duration")
                .setDescription("Time spent processing an order")
                .setUnit("s")
                .build();
    }

    public void orderCreated(String channel) {
        ordersCreated.add(1, Attributes.of(
                CHANNEL, normalizeChannel(channel),
                RESULT, "created"));
    }

    public void processingStarted() {
        ordersActive.add(1);
    }

    public void processingFinished() {
        ordersActive.add(-1);
    }

    public void recordDuration(double seconds, String channel) {
        processingDuration.record(seconds, Attributes.of(
                CHANNEL, normalizeChannel(channel)));
    }

    private String normalizeChannel(String channel) {
        if ("web".equals(channel) || "mobile".equals(channel)
                || "store".equals(channel)) {
            return channel;
        }
        return "other";
    }
}
```

Các instrument được tạo một lần trong constructor rồi giữ ở field. Mỗi phương thức nghiệp vụ chỉ cập nhật instrument tương ứng. `normalizeChannel()` đưa giá trị về một tập hữu hạn để tránh tạo quá nhiều chuỗi số đo do dữ liệu đầu vào tùy ý.

Trong ví dụ, counter chỉ tăng khi đơn hàng đã được tạo thành công. Nếu cần đếm cả lần thử và lần thất bại, hãy định nghĩa metric riêng hoặc thuộc tính kết quả có tập giá trị hữu hạn, đồng thời đặt tên và mô tả rõ để người đọc không nhầm giữa request attempt và order created.

## Đăng ký Meter qua Spring Dependency Injection

Có thể tạo một Meter cho module nghiệp vụ và inject vào bean metrics:

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.metrics.Meter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderMetricsConfiguration {

    @Bean
    Meter orderMeter(OpenTelemetry openTelemetry) {
        return openTelemetry.getMeter("com.example.orders.metrics", "1.0.0");
    }

    @Bean
    OrderMetrics orderMetrics(Meter orderMeter) {
        return new OrderMetrics(orderMeter);
    }
}
```

Ví dụ giả định tích hợp OpenTelemetry đang dùng cung cấp một bean `OpenTelemetry` để inject. Cơ chế cung cấp bean có thể khác theo starter và phiên bản. Nếu Java Agent quản lý SDK, dùng API/global instance theo hướng dẫn của agent; không khởi tạo provider thứ hai chỉ để tạo Meter. Trong ứng dụng lớn có nhiều Meter, nên đặt qualifier hoặc tên bean rõ ràng để tránh inject nhầm scope.

Một cách khác là inject `OpenTelemetry` trực tiếp vào `OrderMetrics` rồi gọi `getMeter()` một lần trong constructor. Dù chọn cách nào, nguyên tắc vẫn là tạo Meter/instrument một lần ở bước khởi tạo và tái sử dụng trong suốt vòng đời bean.

## Kết nối MeterProvider với reader và OTLP exporter

`Meter` chỉ tạo instrument và ghi số đo; nó không tự gửi dữ liệu ra mạng. SDK cần một `MetricReader` và exporter để thu thập rồi xuất metrics. Ví dụ khi tự quản lý SDK, có thể dùng `PeriodicMetricReader` cùng OTLP/gRPC exporter:

```java
import java.time.Duration;

import io.opentelemetry.exporter.otlp.metrics.OtlpGrpcMetricExporter;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;
import io.opentelemetry.sdk.metrics.export.PeriodicMetricReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MetricsSdkConfiguration {

    @Bean(destroyMethod = "close")
    SdkMeterProvider sdkMeterProvider() {
        var exporter = OtlpGrpcMetricExporter.builder()
                .setEndpoint("http://otel-collector:4317")
                .setTimeout(Duration.ofSeconds(10))
                .build();

        var reader = PeriodicMetricReader.builder(exporter)
                .setInterval(Duration.ofSeconds(30))
                .build();

        return SdkMeterProvider.builder()
                .registerMetricReader(reader)
                .build();
    }
}
```

Đoạn mã chỉ dành cho trường hợp ứng dụng tự sở hữu SDK. Nếu starter hoặc Java Agent đã tạo provider, không khai báo thêm provider/exporter song song; hãy dùng cấu hình exporter và extension point của cơ chế tích hợp đang dùng. Hostname `otel-collector` phải phân giải được từ network của ứng dụng; nếu chạy trên host ngoài Docker network, endpoint có thể là `localhost` với cổng đã publish.

Collector cần có OTLP receiver và pipeline `metrics` để nhận dữ liệu. Sau khi khởi động ứng dụng, tạo một thao tác nghiệp vụ có gọi `ordersCreated.add(1)` rồi kiểm tra metric tại Collector/backend. Việc thấy Meter và instrument được tạo trong JVM chưa chứng minh reader đã export thành công.

## Cập nhật số đo tại đúng thời điểm nghiệp vụ

Metric nghiệp vụ chỉ hữu ích khi phép đo được ghi ở đúng thời điểm và theo đúng ngữ nghĩa:

```java
public Order createOrder(CreateOrderCommand command) {
    long startedAt = System.nanoTime();
    orderMetrics.processingStarted();

    try {
        Order order = repository.save(create(command));
        orderMetrics.orderCreated(command.channel());
        return order;
    } finally {
        orderMetrics.processingFinished();
        double seconds = (System.nanoTime() - startedAt) / 1_000_000_000.0;
        orderMetrics.recordDuration(seconds, command.channel());
    }
}
```

Ví dụ này minh họa thời điểm cập nhật counter, UpDownCounter và histogram. Trong ứng dụng thật, cần quyết định duration có bao gồm thời gian thất bại hay không; nếu cần phân tích riêng kết quả, thêm thuộc tính `order.result` với tập giá trị giới hạn như `success`, `validation_error`, `dependency_error`. Không ghi exception message hoặc order ID vào metric attributes.

Đảm bảo cặp tăng/giảm của UpDownCounter nằm trong các nhánh kết thúc tương ứng. Nếu tác vụ được chuyển sang async, chỉ giảm khi công việc thực sự hoàn tất, không giảm ngay khi request submit task. Nếu process crash giữa chừng, một UpDownCounter trong bộ nhớ có thể mất tính cân bằng sau khi khởi động lại; không diễn giải nó như một nguồn dữ liệu bền vững.

## Quản lý attributes và cardinality

Mỗi tập attributes khác nhau có thể tạo một data point/series riêng trong metric stream. Vì vậy, attributes nên có miền giá trị hữu hạn và phục vụ câu hỏi vận hành cụ thể.

Nên dùng các chiều như:

- `order.channel`: `web`, `mobile`, `store`, `other`.
- `order.result`: `success`, `validation_error`, `dependency_error`.
- `payment.method`: một tập phương thức thanh toán được chuẩn hóa.
- `region`: mã vùng thuộc danh sách cấu hình.

Tránh dùng `order.id`, `user.id`, `request.id`, `trace_id`, email, URL path thô hoặc exception message làm metric attributes. Những giá trị này có thể có hàng nghìn/hàng triệu biến thể, làm cardinality tăng nhanh và có nguy cơ chứa dữ liệu nhạy cảm. Dùng traces/logs để truy tìm một đơn hàng hoặc request cụ thể.

Resource attributes nhận diện service/instance, ví dụ `service.name=order-service`; instrumentation scope nhận diện module tạo metric; data point attributes mô tả chiều nghiệp vụ của phép đo. Không lặp lại `service.name` trên từng metric measurement nếu Resource đã cung cấp thông tin đó.

## Phân biệt synchronous instrument và observable instrument

Synchronous instrument được ứng dụng cập nhật tại thời điểm sự kiện nghiệp vụ xảy ra. Ví dụ `orders.created.add(1)` được gọi ngay sau khi đơn hàng được lưu thành công.

Observable instrument đăng ký callback để SDK đọc trạng thái hiện tại khi reader thu thập metrics. Ví dụ `queue.depth` có thể đọc số message đang chờ từ một queue service. Callback registration có thể được đóng khi bean không còn dùng, nhưng Meter và synchronous instruments không có vòng đời close riêng.

Không dùng observable callback để thực hiện hành động nghiệp vụ hoặc gọi dependency chậm. Callback nên đọc snapshot an toàn, ngắn và không có side effect. Nếu nguồn dữ liệu cần truy vấn bên ngoài, hãy cập nhật snapshot bằng một cơ chế riêng rồi để callback đọc snapshot đó.

## Vòng đời Meter và SDK trong Spring Boot

Với starter hoặc Java Agent quản lý SDK, ứng dụng không nên tự đóng `Meter`, instrument đồng bộ hoặc provider toàn cục do thành phần tích hợp sở hữu. Các bean nghiệp vụ chỉ giữ tham chiếu tới Meter/instrument và dừng sử dụng chúng khi bean bị hủy.

Nếu tự quản lý SDK, provider thường được khởi tạo một lần và đóng khi Spring application context dừng:

```java
@Bean(destroyMethod = "close")
SdkMeterProvider sdkMeterProvider(MetricReader metricReader) {
    return SdkMeterProvider.builder()
            .registerMetricReader(metricReader)
            .build();
}
```

Trong cấu hình đầy đủ, provider còn cần Resource, views, reader và exporter phù hợp. `Meter` lấy từ OpenTelemetry sử dụng provider đó. Khi shutdown, provider flush/đóng reader theo lifecycle của SDK. Không gọi shutdown provider trong mỗi request hoặc trong `OrderMetrics.close()` nếu bean nghiệp vụ không sở hữu provider.

Observable instrument là ngoại lệ cần chú ý: nếu bean tự đăng ký callback, bean phải giữ handle và đóng registration khi không còn sử dụng. Việc này ngăn callback tiếp tục đọc dependency đã dừng. Synchronous instrument không có callback registration tương tự.

## Kiểm thử việc tái sử dụng Meter và instrument

Một kiểm thử có thể dùng `SdkMeterProvider` cùng reader dành cho test để xác nhận số đo được ghi đúng:

1. Khởi tạo một provider và Meter cho instrumentation scope của module.
2. Tạo `OrderMetrics` một lần.
3. Gọi các phương thức nghiệp vụ với tập thuộc tính đại diện.
4. Thu thập metrics và xác minh tên instrument, unit, description, giá trị và attributes.
5. Gọi nhiều request liên tiếp để xác nhận instrument được tái sử dụng thay vì đăng ký mới cho mỗi request.
6. Kiểm tra số lượng data point khi attributes có nhiều giá trị và xác nhận cardinality được kiểm soát.
7. Shutdown provider một lần ở cuối test; không đóng Meter riêng.

Trong integration test Spring, khởi tạo ApplicationContext, gọi service qua bean được inject và kiểm tra reader nhận được số đo. Sau khi context đóng, xác nhận provider do ứng dụng sở hữu đã shutdown. Nếu dùng starter hoặc agent, kiểm tra theo lifecycle của integration đó và tránh đóng global SDK từ test bean.

## Lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Số lượng instrument tăng theo số request | Tạo Meter/instrument trong method nghiệp vụ. | Chuyển khởi tạo vào constructor hoặc bean lifecycle. |
| Metrics không có Resource mong đợi | Provider được tạo riêng với Resource khác hoặc starter không sở hữu provider đó. | Dùng provider tích hợp và kiểm tra Resource thống nhất. |
| Counter giảm hoặc reset bất thường | Dùng sai instrument hoặc tạo provider mới nhiều lần. | Chọn Counter cho tổng chỉ tăng; quản lý provider một lần. |
| UpDownCounter không về giá trị hợp lý | Thiếu decrement ở nhánh lỗi/cancel hoặc decrement quá sớm khi async. | Đặt cập nhật ở mọi đường kết thúc thực tế. |
| Cardinality tăng nhanh | Attributes chứa ID hoặc chuỗi tự do. | Chuẩn hóa giá trị và loại bỏ chiều không cần. |
| Metrics không export | Reader/exporter không được đăng ký hoặc provider bị shutdown sớm. | Kiểm tra SDK lifecycle và OTLP pipeline. |
| Callback còn chạy sau khi bean dừng | Observable registration chưa được close. | Đóng observable instrument trước dependency mà callback sử dụng. |

## Nguyên tắc triển khai

- Tạo Meter một lần cho mỗi instrumentation scope ổn định.
- Tạo Counter, UpDownCounter, Histogram hoặc Gauge một lần trong bean initialization.
- Tái sử dụng instrument trong code nghiệp vụ; không tạo instrument theo request hoặc theo entity.
- Đặt tên, description và unit rõ ràng, theo quy ước metric của hệ thống.
- Ghi số đo đúng thời điểm nghiệp vụ và chọn instrument đúng ngữ nghĩa.
- Dùng attributes có miền giá trị hữu hạn; không đưa định danh từng request/entity vào metrics.
- Dùng Resource để nhận diện service và instrumentation scope để nhận diện module phát metric.
- Để starter/agent quản lý SDK nếu đã chọn cơ chế đó; nếu tự quản lý, shutdown provider đúng vòng đời.
- Đóng observable callback registration riêng; không cố đóng Meter hoặc synchronous instrument.
- Kiểm thử metric values, attributes, cardinality và lifecycle trong môi trường test.

Quản lý Meter đúng vòng đời giúp metric nghiệp vụ phản ánh hoạt động ứng dụng mà không tạo instrument trùng hoặc tiêu tốn tài nguyên theo số request. Với Java/Spring Boot, hãy lấy Meter từ OpenTelemetry đã được cấu hình, tạo instruments trong lúc khởi tạo bean và tái sử dụng chúng trong nghiệp vụ. Giữ Resource và instrumentation scope rõ ràng, chọn instrument đúng ý nghĩa, kiểm soát attributes và để provider được shutdown bởi đúng thành phần sở hữu. Khi đó, các số đo nghiệp vụ có thể được tổng hợp ổn định cùng traces và logs để giải thích hiệu năng và kết quả xử lý.
