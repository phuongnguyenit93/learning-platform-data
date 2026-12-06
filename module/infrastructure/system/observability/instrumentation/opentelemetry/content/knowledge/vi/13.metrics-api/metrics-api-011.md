# Vòng đời callback và giải phóng công cụ quan sát

OpenTelemetry Metrics API có hai cách ghi nhận số đo. Với instrument đồng bộ, mã ứng dụng chủ động gọi `add()` hoặc `record()` tại thời điểm sự kiện xảy ra. Với instrument bất đồng bộ (observable instrument), ứng dụng đăng ký một callback để SDK đọc giá trị khi thực hiện lần thu thập metrics. Callback tồn tại trong một khoảng thời gian và cần được giải phóng đúng lúc để không tiếp tục giữ tham chiếu tới service, cache hoặc tài nguyên đã dừng.

Trong Java/Spring Boot, cần quản lý ba vòng đời riêng biệt: vòng đời của **callback registration**, vòng đời của **nguồn dữ liệu mà callback đọc**, và vòng đời của **MeterProvider/SDK cùng reader-exporter**. Đóng nhầm đối tượng hoặc đóng sai thứ tự có thể gây callback chạy sau khi dependency đã dừng, tạo registration trùng sau khi ứng dụng khởi động lại hoặc làm mất những metrics cuối cùng khi shutdown.

## Instrument đồng bộ và callback bất đồng bộ

Instrument đồng bộ được cập nhật ngay trong luồng nghiệp vụ:

```java
LongCounter ordersCreated = meter.counterBuilder("orders.created")
        .setDescription("Number of created orders")
        .setUnit("{order}")
        .build();

ordersCreated.add(1, Attributes.of(
        AttributeKey.stringKey("order.channel"), "web"));
```

Mỗi lần đơn hàng được tạo thành công, ứng dụng gọi `add(1)`. Histogram cũng được cập nhật trực tiếp bằng `record(duration)`. Những instrument này không cần callback thu thập.

Với observable instrument, ứng dụng đăng ký callback:

```java
ObservableLongGauge queueDepth = meter.gaugeBuilder("queue.depth")
        .ofLongs()
        .setDescription("Current number of queued messages")
        .setUnit("{message}")
        .buildWithCallback(measurement -> {
            measurement.record(queueService.currentDepth());
        });
```

Callback cung cấp giá trị hiện tại khi SDK thu thập metrics. Đây là ý nghĩa của “asynchronous” trong Metrics API: giá trị được quan sát theo callback tại thời điểm collection, thay vì được ghi đồng bộ ở từng sự kiện nghiệp vụ. Nó không có nghĩa callback nhất thiết chạy trên một thread nền do ứng dụng tự tạo, cũng không có nghĩa callback tự chạy theo một lịch độc lập với MetricReader.

## Khi nào callback được gọi?

SDK gọi callback khi một reader thực hiện thu thập metrics. Với `PeriodicMetricReader`, việc thu thập và export thường diễn ra theo chu kỳ đã cấu hình. Với reader kiểu pull hoặc reader dùng trong kiểm thử, callback được gọi khi reader yêu cầu thu thập dữ liệu.

Do đó:

- Callback không nhất thiết chạy mỗi khi một request HTTP đến ứng dụng.
- Một callback có thể được gọi nhiều lần trong suốt vòng đời registration.
- Thời điểm callback chạy phụ thuộc reader và quá trình collection.
- Callback nên đọc trạng thái hiện tại, không giả định lần gọi trước đã xảy ra đúng một chu kỳ trước đó.
- Không dùng callback để thực hiện hành động nghiệp vụ hoặc cập nhật trạng thái của ứng dụng.

Ví dụ, `queue.depth` phù hợp với observable gauge vì nó mô tả số message đang chờ tại thời điểm collection. Nếu cần đếm tổng số message đã được xử lý, một synchronous counter được tăng tại mỗi lần xử lý thường phù hợp hơn. Nếu cần ghi lại phân bố thời gian xử lý, dùng histogram và gọi `record()` ngay khi một lần xử lý kết thúc.

## Chọn observable instrument phù hợp

Các observable instrument phổ biến có ngữ nghĩa khác nhau:

| Instrument | Dùng khi | Ví dụ |
| --- | --- | --- |
| `ObservableGauge` | Đọc một giá trị hiện tại, có thể tăng hoặc giảm. | Độ sâu queue, số kết nối đang mở, mức sử dụng bộ nhớ. |
| `ObservableCounter` | Đọc một tổng tích lũy chỉ tăng từ nguồn bên ngoài hoặc trạng thái đã được tổng hợp. | Tổng số lần retry được thư viện khác duy trì. |
| `ObservableUpDownCounter` | Đọc một tổng có thể tăng hoặc giảm. | Số tác vụ đang hoạt động được quản lý bởi thành phần khác. |

Không dùng observable gauge để mô tả một tổng tích lũy chỉ tăng nếu counter thể hiện ngữ nghĩa rõ hơn. Không dùng observable counter cho giá trị hiện tại có thể giảm như queue depth. Chọn đúng instrument giúp backend hiểu cách tổng hợp và hiển thị số đo.

## Callback cần ngắn, an toàn và không có side effect

Callback chạy trong quá trình SDK thu thập metrics. Vì vậy, callback nên thực hiện một thao tác đọc nhanh và ghi một hoặc vài measurement. Không nên biến callback thành một công việc nền tổng quát.

Các nguyên tắc quan trọng:

- **Không chặn lâu:** tránh gọi HTTP, truy vấn database chậm, chờ lock lâu hoặc đợi future hoàn tất trong callback.
- **Không thay đổi nghiệp vụ:** callback chỉ đọc số đo, không gửi message, cập nhật database hoặc tăng counter nghiệp vụ.
- **Không tạo instrument mới:** đăng ký instrument một lần khi khởi tạo bean, không tạo lại trong mỗi lần callback.
- **Không tạo cardinality không giới hạn:** dùng tập thuộc tính ổn định; tránh user ID, request ID hoặc message ID làm metric attributes.
- **An toàn khi truy cập đồng thời:** đọc snapshot hoặc cấu trúc dữ liệu thread-safe; không giả định callback chỉ chạy trên một thread.
- **Xử lý dependency có vòng đời ngắn:** callback không được tiếp tục truy cập service hoặc client đã đóng.

Nếu cần gọi hệ thống bên ngoài để lấy số đo, hãy cập nhật snapshot ở một cơ chế riêng có timeout và lịch chạy được kiểm soát. Callback chỉ đọc snapshot mới nhất. Cách này tách công việc thu thập dữ liệu có thể chậm khỏi luồng collection của SDK.

## Callback registration có vòng đời riêng

Lệnh `buildWithCallback()` vừa tạo observable instrument vừa đăng ký callback với meter. Registration tiếp tục tồn tại cho tới khi instrument được đóng hoặc MeterProvider bị shutdown. Trong OpenTelemetry Java API, observable instrument cung cấp `close()` để hủy đăng ký callback.

Ví dụ một bean quản lý queue gauge:

```java
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.Meter;
import io.opentelemetry.api.metrics.ObservableLongGauge;

public final class QueueMetrics implements AutoCloseable {
    private final ObservableLongGauge queueDepth;

    public QueueMetrics(Meter meter, QueueService queueService) {
        this.queueDepth = meter.gaugeBuilder("queue.depth")
                .ofLongs()
                .setDescription("Current number of queued messages")
                .setUnit("{message}")
                .buildWithCallback(measurement -> measurement.record(
                        queueService.currentDepth(),
                        Attributes.of(AttributeKey.stringKey("queue.name"),
                                "notifications")));
    }

    @Override
    public void close() {
        queueDepth.close();
    }
}
```

`QueueMetrics` sở hữu observable instrument và đóng nó trong `close()`. Khi registration được đóng, callback không còn được đăng ký cho các lần collection tiếp theo. Việc đóng instrument không đồng nghĩa với đóng `Meter` hoặc `MeterProvider`; mỗi đối tượng có trách nhiệm và vòng đời riêng.

Trong Spring, có thể khai báo bean với destroy method rõ ràng:

```java
@Bean(destroyMethod = "close")
QueueMetrics queueMetrics(Meter meter, QueueService queueService) {
    return new QueueMetrics(meter, queueService);
}
```

Spring gọi `close()` khi bean bị hủy trong quá trình đóng application context. Nếu dùng `@PreDestroy` thay cho `AutoCloseable`, hãy chọn package phù hợp với phiên bản Spring Boot (`jakarta.annotation` ở các phiên bản mới hoặc `javax.annotation` ở ứng dụng cũ).

## Đảm bảo callback không sống lâu hơn nguồn dữ liệu

Callback thường giữ tham chiếu tới service hoặc object mà nó đọc. Nếu service đó đã đóng connection pool, cache hoặc client nhưng callback vẫn còn đăng ký, lần collection tiếp theo có thể gây exception hoặc truy cập tài nguyên không còn hợp lệ.

Thứ tự shutdown cần phản ánh quan hệ phụ thuộc:

1. Ngừng nhận công việc mới và dừng các tác vụ có thể thay đổi nguồn số liệu.
2. Đóng observable instrument registration để hủy callback.
3. Giải phóng nguồn dữ liệu mà callback sử dụng, ví dụ client hoặc cache riêng.
4. Flush và shutdown MeterProvider/SDK cùng reader-exporter theo vòng đời ứng dụng.

Thứ tự cụ thể phụ thuộc dependency giữa các bean và kiến trúc ứng dụng. Điều quan trọng là không để reader tiếp tục gọi callback sau khi nguồn dữ liệu đã bị đóng. Với Spring, khai báo dependency bean rõ ràng và cấu hình destroy method để framework có thể quản lý thứ tự hủy phù hợp.

Nếu callback chỉ đọc một `AtomicLong` hoặc snapshot trong bộ nhớ, vòng đời có thể đơn giản hơn. Nếu callback gọi một client có thể đóng hoặc một service có background worker, cần xác định rõ thời điểm registration được đóng so với các dependency đó.

## Meter, MeterProvider và SDK không phải cùng một đối tượng

Các đối tượng trong Metrics API có vai trò khác nhau:

| Đối tượng | Trách nhiệm | Có nên đóng trực tiếp? |
| --- | --- | --- |
| `ObservableLongGauge` hoặc observable instrument khác | Đại diện registration và callback của instrument. | Có, gọi `close()` khi không còn cần callback. |
| `Meter` | Tạo instruments trong một instrumentation scope. | Thông thường không; vòng đời do provider quản lý. |
| `SdkMeterProvider` | Quản lý meters, metric readers, views và cấu hình aggregation của SDK metrics. | Có, shutdown/close khi ứng dụng kết thúc. |
| `MetricReader` và exporter | Thu thập và xuất metric tới đích. | Được quản lý qua provider/reader lifecycle theo cấu hình SDK. |

Không tạo `MeterProvider` mới cho mỗi request hoặc mỗi callback. Trong một ứng dụng, provider thường được khởi tạo một lần và dùng xuyên suốt vòng đời tiến trình. Các bean nghiệp vụ nhận `Meter` hoặc instrument cần dùng thông qua dependency injection.

## Flush và shutdown MeterProvider

Khi ứng dụng dừng, SDK cần có cơ hội hoàn tất các lần export đang chờ. `SdkMeterProvider` cung cấp `forceFlush()` để yêu cầu reader flush dữ liệu và `shutdown()` để kết thúc vòng đời provider. Các thao tác này trả về kết quả bất đồng bộ của SDK; ứng dụng nên chờ trong một giới hạn thời gian phù hợp trước khi tiến trình kết thúc.

Ví dụ cấu hình provider như một bean Spring:

```java
@Bean(destroyMethod = "close")
SdkMeterProvider sdkMeterProvider(MetricReader metricReader) {
    return SdkMeterProvider.builder()
            .registerMetricReader(metricReader)
            .build();
}
```

`close()` là điểm giải phóng provider khi Spring context đóng. Nếu cần chủ động flush trước một mốc shutdown cụ thể, gọi `forceFlush()` và chờ kết quả trong thời gian giới hạn, sau đó shutdown provider. Không gọi `forceFlush()` trong callback hoặc sau mỗi request vì sẽ làm mất lợi ích của batching và có thể tăng độ trễ.

Đóng `SdkMeterProvider` không thay thế việc quản lý registration của bean nghiệp vụ khi bean đó có vòng đời ngắn hơn provider. Nếu một module có thể được tạo/hủy trong lúc ứng dụng vẫn chạy, module đó cần tự đóng observable instrument của mình.

## Tránh đăng ký callback lặp

Một lỗi phổ biến là tạo observable instrument trong phương thức xử lý request hoặc trong một hàm được gọi mỗi lần refresh cấu hình. Mỗi lần gọi có thể đăng ký thêm một callback mới, khiến cùng một giá trị được ghi nhiều lần hoặc callback cũ tiếp tục giữ tham chiếu.

Hãy tạo instrument một lần trong constructor hoặc bước khởi tạo bean. Nếu cấu hình cần thay đổi, đóng registration cũ trước khi tạo registration mới. Không tạo callback mới ở mỗi lần collection.

Ví dụ không nên làm:

```java
public void handleRequest() {
    meter.gaugeBuilder("queue.depth")
            .ofLongs()
            .buildWithCallback(measurement ->
                    measurement.record(queueService.currentDepth()));
}
```

Ví dụ đúng là giữ `ObservableLongGauge` trong field của bean như `QueueMetrics` ở trên và đóng field đó trong lifecycle callback của bean.

## Kiểm thử vòng đời callback

Kiểm thử nên xác nhận cả giá trị đo và thời điểm callback còn được đăng ký:

1. Tạo MeterProvider và reader kiểm thử có thể thu thập metrics.
2. Đăng ký observable instrument và cung cấp nguồn dữ liệu có giá trị xác định.
3. Yêu cầu reader thu thập; xác minh callback được gọi và metric có giá trị mong đợi.
4. Thay đổi snapshot nguồn rồi thu thập lần nữa; xác minh callback trả giá trị mới.
5. Gọi `close()` trên observable instrument.
6. Thu thập lại; xác minh callback đã bị hủy và instrument không tiếp tục báo giá trị.
7. Shutdown MeterProvider; xác minh tài nguyên reader/exporter được giải phóng và không còn collection mới.

Với Spring integration test, có thể đóng application context và kiểm tra bean registration đã được giải phóng. Tránh dựa vào `Thread.sleep()` dài để đoán thời điểm callback; dùng reader kiểm thử hoặc cơ chế đồng bộ rõ ràng để kích hoạt collection.

## Các lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Callback tiếp tục chạy sau khi service dừng | Observable instrument chưa được đóng. | Giữ handle và gọi `close()` trước khi đóng dependency. |
| Metric xuất hiện nhiều lần | Callback bị đăng ký lặp trong mỗi request hoặc mỗi lần refresh. | Đăng ký một lần trong bean lifecycle; đóng registration cũ khi thay thế. |
| Collection bị chậm | Callback thực hiện I/O hoặc chờ lock lâu. | Chuyển việc lấy dữ liệu sang snapshot có timeout; callback chỉ đọc nhanh. |
| Callback ném exception khi shutdown | Nguồn dữ liệu đã đóng trước registration. | Điều chỉnh thứ tự destroy và đóng callback sớm hơn. |
| Metric không còn cập nhật | Registration bị đóng quá sớm hoặc provider đã shutdown. | Kiểm tra lifecycle bean và thời điểm đóng provider. |
| Dữ liệu cuối cùng không được export | Ứng dụng dừng trước khi reader/provider flush xong. | Dùng graceful shutdown, force flush có giới hạn thời gian và shutdown provider. |

## Nguyên tắc thiết kế cho Java/Spring Boot

- Dùng synchronous counter/histogram cho sự kiện xảy ra ngay trong luồng nghiệp vụ.
- Dùng observable instruments cho trạng thái cần đọc tại thời điểm collection.
- Đăng ký callback một lần trong vòng đời bean; không tạo registration trong mỗi request.
- Giữ callback ngắn, thread-safe, không có side effect và tránh I/O chậm.
- Giữ handle của observable instrument và gọi `close()` khi bean hoặc module kết thúc.
- Đóng callback trước khi giải phóng nguồn dữ liệu mà callback truy cập.
- Quản lý `SdkMeterProvider`, reader và exporter ở cấp ứng dụng; flush/shutdown khi application context dừng.
- Kiểm thử collection trước và sau khi close để phát hiện callback bị rò rỉ hoặc registration trùng.

Callback của Metrics API chỉ nên tồn tại trong khoảng thời gian nguồn dữ liệu mà nó quan sát còn hợp lệ. Khi tách bạch vòng đời registration, dependency và MeterProvider, ứng dụng Java/Spring Boot có thể thu thập trạng thái hiện tại mà không giữ callback mồ côi, truy cập tài nguyên đã đóng hoặc làm mất metrics trong quá trình shutdown.
