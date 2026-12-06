# Counter: ghi nhận giá trị tăng đơn điệu

Trong ứng dụng Java/Spring Boot, nhiều câu hỏi vận hành bắt đầu bằng việc đếm: có bao nhiêu đơn hàng được tạo, bao nhiêu request hoàn tất, bao nhiêu lần retry đã xảy ra hoặc có bao nhiêu byte được gửi đi. OpenTelemetry Metrics API cung cấp **Counter** để ghi nhận các giá trị chỉ tăng theo thời gian. Mỗi lần ghi thêm một lượng không âm; ứng dụng không giảm giá trị Counter.

Counter phù hợp với sự kiện hoặc đại lượng tích lũy như số đơn hàng, số request hay tổng số byte. Nó giúp theo dõi xu hướng và tính tốc độ phát sinh sự kiện. Để dùng đúng, cần phân biệt Counter với UpDownCounter và Histogram, chọn kiểu số và đơn vị phù hợp, kiểm soát attributes, đồng thời hiểu cách SDK/exporter xuất dữ liệu theo delta hoặc cumulative temporality.

## 1. Counter biểu diễn điều gì?

Counter là synchronous metric instrument có tính **monotonic**: giá trị được cộng dồn và không giảm. Mã ứng dụng gọi `add(...)` khi một sự kiện xảy ra hoặc khi có thêm một lượng cần tích lũy.

Ví dụ:

- Mỗi đơn hàng được tạo: cộng `1` vào `orders.created`.
- Mỗi request hoàn tất: cộng `1` vào `requests.completed`.
- Mỗi lần retry: cộng `1` vào `requests.retried`.
- Mỗi byte được gửi: cộng số byte vào `network.bytes.sent`.

Nếu một dịch vụ đã ghi nhận 120 đơn hàng rồi ghi nhận thêm 5 đơn hàng, tổng tích lũy của Counter tăng từ 120 lên 125. Ứng dụng không ghi `-5` để sửa hoặc giảm số đếm; Counter được thiết kế cho các phép cộng không âm.

```mermaid
flowchart LR
    A[Sự kiện đơn hàng 1] --> C[orders.created Counter]
    B[Sự kiện đơn hàng 2] --> C
    D[Sự kiện đơn hàng 3] --> C
    C --> E[Giá trị tích lũy tăng]
```

Counter trả lời câu hỏi “đã có bao nhiêu?” hoặc “đã phát sinh thêm bao nhiêu?”. Nó không trực tiếp trả lời “hiện tại có bao nhiêu?” nếu đại lượng có thể tăng và giảm, cũng không mô tả phân bố thời gian của từng lần xử lý.

## 2. Phân biệt Counter với các instrument khác

Chọn instrument theo bản chất của đại lượng, không chỉ theo việc giá trị có phải là số hay không.

| Instrument | Quy tắc giá trị | Câu hỏi phù hợp | Ví dụ |
|---|---|---|---|
| Counter | Chỉ cộng lượng không âm | Tổng số sự kiện hoặc tổng lượng đã phát sinh là bao nhiêu? | Đơn hàng được tạo, request hoàn tất, byte đã gửi |
| UpDownCounter | Có thể tăng và giảm | Hiện có bao nhiêu đối tượng đang hoạt động? | Request đang xử lý, tác vụ đang chờ |
| Histogram | Ghi nhiều mẫu để tổng hợp phân bố | Thời gian hoặc kích thước thường nằm trong khoảng nào? | Request duration, payload size |
| Gauge/Observable Gauge | Quan sát giá trị hiện tại | Giá trị tại thời điểm thu thập là bao nhiêu? | Dung lượng hàng đợi, số kết nối hiện có |

Ví dụ, mỗi request bắt đầu thì số request đang chạy tăng một và khi kết thúc thì giảm một. Đại lượng này cần UpDownCounter vì nó có thể giảm. Trong khi đó, tổng số request đã nhận chỉ tăng, nên dùng Counter.

Để đo độ trễ, không cộng thời gian vào Counter rồi cố suy ra phân bố. Dùng Histogram để ghi từng mẫu thời gian; backend có thể tính percentile, trung bình hoặc bucket theo cấu hình aggregation.

## 3. Chọn kiểu số: LongCounter hay DoubleCounter

OpenTelemetry Java cung cấp hai dạng Counter phổ biến:

- `LongCounter` dùng số nguyên 64-bit, phù hợp với số lượng sự kiện rời rạc như đơn hàng, request, lần retry hoặc byte.
- `DoubleCounter` dùng số thực, phù hợp khi đại lượng tích lũy có thể có phần thập phân, ví dụ một số lượng quy đổi hoặc giá trị đo được cộng dồn theo đơn vị phù hợp.

Với số lượng sự kiện, ưu tiên `LongCounter` để tránh sai số làm tròn của số thực. Dùng `DoubleCounter` khi miền đo thực sự cần giá trị thập phân. Dù chọn kiểu nào, ý nghĩa monotonic vẫn giữ nguyên: chỉ cộng giá trị không âm.

## 4. Tạo Counter trong OpenTelemetry Java

Counter được tạo từ `Meter`. Tên, mô tả và đơn vị nên được khai báo ổn định; sau đó tái sử dụng instrument ở nhiều lần ghi nhận.

```java
import io.opentelemetry.api.GlobalOpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private static final Meter METER = GlobalOpenTelemetry.get()
            .getMeter("com.acme.orders", "1.0.0");

    private static final LongCounter ORDERS_CREATED =
            METER.counterBuilder("orders.created")
                    .setDescription("Tổng số đơn hàng được tạo")
                    .setUnit("{order}")
                    .build();

    private static final AttributeKey<String> CHANNEL =
            AttributeKey.stringKey("order.channel");

    public static void recordCreated(String channel) {
        ORDERS_CREATED.add(1, Attributes.of(CHANNEL, channel));
    }
}
```

`counterBuilder(...).build()` tạo `LongCounter`. Mỗi lần `recordCreated` được gọi, instrument cộng thêm một đơn hàng vào chuỗi dữ liệu có attribute `order.channel` tương ứng. `Meter` và Counter nên được tạo một lần cho instrumentation scope rồi tái sử dụng; không tạo instrument mới cho từng request.

Trong ứng dụng Spring Boot, có thể đóng gói logic này trong một bean `@Component` hoặc `@Service` và inject `OpenTelemetry` đã được ứng dụng cấu hình qua constructor. Lớp nghiệp vụ gọi phương thức ghi nhận của bean. Thư viện dùng chung thường chỉ cần phụ thuộc OpenTelemetry API; ứng dụng sở hữu SDK, sampler, reader và exporter.

### Ghi Counter dạng số thực

Khi cần cộng một đại lượng có phần thập phân, có thể tạo `DoubleCounter`:

```java
import io.opentelemetry.api.metrics.DoubleCounter;

DoubleCounter processedWeight = meter.counterBuilder("orders.processed.weight")
        .setDescription("Tổng khối lượng hàng đã xử lý")
        .setUnit("kg")
        .ofDoubles()
        .build();

processedWeight.add(2.5);
```

Đơn vị trong ví dụ chỉ phù hợp nếu nghiệp vụ thực sự đo khối lượng bằng kilogram và convention của hệ thống chấp nhận đơn vị đó. Không dùng DoubleCounter chỉ vì Java API có kiểu `double`; chọn kiểu dựa trên ý nghĩa đại lượng.

## 5. Attributes dùng để phân nhóm Counter

Attributes cho phép phân tích Counter theo các chiều có ý nghĩa. Với `orders.created`, có thể phân nhóm theo kênh bán hàng, vùng hoặc loại đơn hàng nếu tập giá trị được kiểm soát.

```java
ORDERS_CREATED.add(1, Attributes.of(
        AttributeKey.stringKey("order.channel"), "web",
        AttributeKey.stringKey("order.type"), "express"));
```

Mỗi tổ hợp attributes có thể tạo một chuỗi dữ liệu riêng. Vì vậy, chỉ thêm các chiều cần thiết cho dashboard hoặc cảnh báo. Tránh dùng định danh có giá trị gần như duy nhất cho mỗi sự kiện.

| Attribute | Dùng với Counter? | Lý do |
|---|---|---|
| `order.channel=web/mobile/store` | Phù hợp | Tập giá trị nhỏ, có ý nghĩa phân tích |
| `http.request.method=GET/POST/...` | Phù hợp | Tập giá trị giới hạn và có convention |
| `order.type=standard/express` | Phù hợp | Tập giá trị được kiểm soát |
| `order.id=...` | Không phù hợp | Mỗi đơn hàng có thể tạo một chuỗi riêng |
| `user.email=...` | Không phù hợp | Cardinality cao và có dữ liệu cá nhân |
| URL đầy đủ có query động | Thường không phù hợp | Giá trị biến thiên lớn, có thể chứa thông tin nhạy cảm |

Cardinality cao làm tăng số chuỗi thời gian, dung lượng lưu trữ và chi phí truy vấn. Nếu cần điều tra một đơn hàng cụ thể, dùng trace hoặc log có kiểm soát thay vì biến ID đơn hàng thành metric attribute.

## 6. Tên metric, mô tả và đơn vị

Tên Counter nên mô tả rõ đại lượng tích lũy, dùng chữ thường và namespace nhất quán. Ví dụ:

| Tên | Đơn vị | Ý nghĩa |
|---|---|---|
| `orders.created` | `{order}` | Số đơn hàng được tạo |
| `requests.completed` | `{request}` | Số request hoàn tất |
| `requests.retried` | `{retry}` | Số lần retry |
| `network.bytes.sent` | `By` | Tổng số byte đã gửi |
| `cache.evictions` | `{entry}` | Số entry bị loại khỏi cache |

`setDescription(...)` cung cấp diễn giải cho người dùng telemetry. `setUnit(...)` khai báo đơn vị theo quy ước đo lường; dùng ký hiệu phù hợp và giữ nguyên ý nghĩa giữa các phiên bản. Với số lượng đối tượng, đơn vị dạng `{order}` hoặc `{request}` làm rõ đại lượng đang được đếm. Với byte, dùng `By`.

Không nhúng tên môi trường, tên instance hoặc service vào metric name nếu các giá trị đó có thể đặt ở Resource attributes như `service.name`, `service.version` và `deployment.environment.name`. Điều này giúp cùng một metric được tổng hợp giữa nhiều instance hoặc dịch vụ theo thiết kế.

Khi có Semantic Convention chuẩn cho metric hoặc thuộc tính, hãy ưu tiên đúng tên, kiểu và đơn vị được định nghĩa. Với metric riêng của nghiệp vụ, tài liệu hóa ý nghĩa và tập attributes để các nhóm dùng chung không hiểu khác nhau.

## 7. Counter và cách diễn giải tốc độ

Counter tích lũy tổng lượng đã ghi nhận. Trong thực tế, người vận hành thường muốn biết tốc độ phát sinh sự kiện, ví dụ số đơn hàng mỗi giây hoặc số request mỗi phút. Tốc độ không phải một giá trị mà ứng dụng cần tự ghi vào Counter; backend metrics thường tính từ chênh lệch Counter trong một cửa sổ thời gian.

Nếu Counter tăng từ 1.000 lên 1.300 trong 60 giây, mức tăng trong khoảng đó là 300 và tốc độ trung bình là 5 đơn hàng/giây. Với chuỗi dữ liệu thực tế, backend có thể tính rate hoặc increase theo các điểm thu thập và xử lý reset.

Không nên tự tính rate bằng cách lưu giá trị Counter trước đó trong biến static của ứng dụng rồi ghi chênh lệch vào một Counter khác. Cách đó dễ sai khi có nhiều instance, restart, concurrency hoặc chu kỳ thu thập không đều. Hãy xuất tổng lượng tích lũy và dùng phép toán rate/increase của backend phù hợp.

## 8. Delta và cumulative temporality

Counter có semantics monotonic, nhưng SDK/exporter có thể biểu diễn dữ liệu đã tổng hợp theo hai temporality phổ biến:

- **Cumulative temporality**: mỗi điểm dữ liệu thể hiện tổng tích lũy từ thời điểm bắt đầu của chuỗi dữ liệu đến lần thu thập hiện tại.
- **Delta temporality**: mỗi điểm dữ liệu thể hiện lượng mới phát sinh kể từ lần thu thập trước.

Ví dụ Counter ghi lần lượt thêm 4, 3 và 5:

| Khoảng thu thập | Lượng mới | Giá trị cumulative | Giá trị delta |
|---|---:|---:|---:|
| Lần 1 | 4 | 4 | 4 |
| Lần 2 | 3 | 7 | 3 |
| Lần 3 | 5 | 12 | 5 |

Hai dạng biểu diễn mô tả cùng một phép đo. Temporality được quyết định bởi cấu hình metric reader/exporter và hệ thống nhận; ứng dụng vẫn gọi `counter.add(...)` theo cùng semantics. Không tự giả định mọi backend nhận cumulative hoặc mọi exporter luôn xuất delta. Hãy kiểm tra hỗ trợ của exporter, Collector và backend trong cấu hình đang dùng.

### Reset khi tiến trình khởi động lại

Counter trong tiến trình có thể bắt đầu lại khi process restart. Với cumulative data, điểm dữ liệu có thể có start time mới hoặc thể hiện reset theo semantics của nguồn. Backend cần nhận diện reset thay vì diễn giải nó như một lượng âm. Với delta data, mỗi khoảng thu thập báo lượng mới kể từ mốc tương ứng.

Không cố giữ Counter Java qua lần restart bằng một biến toàn cục hay tự trừ giá trị để che reset. Nếu cần một tổng bền vững xuyên restart, nguồn sự thật phải là hệ thống nghiệp vụ hoặc kho dữ liệu bền vững; metric là tín hiệu quan sát, không phải sổ cái giao dịch.

## 9. Ghi Counter an toàn trong môi trường đa luồng

Các instrument OpenTelemetry được thiết kế để có thể dùng từ nhiều thread. Nhiều request đồng thời có thể gọi `add` trên cùng Counter. Không cần tạo một Counter riêng cho mỗi thread hoặc tự đồng bộ hóa quanh mỗi lần ghi chỉ để bảo vệ instrument.

Ví dụ trong Spring service:

```java
@Service
public class OrderService {
    private final LongCounter created;

    public OrderService(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.acme.orders", "1.0.0");
        this.created = meter.counterBuilder("orders.created")
                .setDescription("Tổng số đơn hàng được tạo")
                .setUnit("{order}")
                .build();
    }

    public Order create(CreateOrderCommand command) {
        Order order = persist(command);
        created.add(1, Attributes.of(
                AttributeKey.stringKey("order.channel"), command.channel()));
        return order;
    }

    private Order persist(CreateOrderCommand command) {
        // Logic nghiệp vụ lưu đơn hàng.
        return new Order();
    }
}
```

Ví dụ giả định ứng dụng đã cung cấp bean `OpenTelemetry` được cấu hình và các kiểu `OpenTelemetry`, `Meter`, `Attributes`, `AttributeKey`, `LongCounter` đã được import. Counter được tạo trong constructor và dùng lại. Ghi nhận sau khi thao tác nghiệp vụ thành công giúp tên `orders.created` phản ánh đúng sự kiện; nếu cần đếm cả lần tạo thất bại, hãy định nghĩa metric riêng với semantics rõ ràng.

Không đặt side effect nghiệp vụ vào quá trình tạo attribute. Việc ghi metric nên là thao tác quan sát nhẹ; nếu không có SDK hoặc instrument đang ở chế độ no-op, logic nghiệp vụ vẫn phải hoạt động bình thường.

## 10. Counter và lỗi thường gặp

| Lỗi thiết kế | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng Counter cho số request đang chạy | Không thể giảm khi request kết thúc | Dùng UpDownCounter hoặc Observable Gauge |
| Ghi giá trị âm để giảm Counter | Vi phạm semantics monotonic | Chọn instrument cho đại lượng tăng/giảm |
| Dùng Counter để đo latency | Không có phân bố thời gian | Dùng Histogram và đơn vị thời gian phù hợp |
| Tạo instrument ở mỗi request | Tốn tài nguyên và làm cấu trúc instrumentation khó quản lý | Tạo một lần rồi tái sử dụng |
| Đưa ID đơn hàng hoặc email vào attributes | Cardinality cao, tăng chi phí và rủi ro dữ liệu | Dùng chiều phân nhóm có tập giá trị nhỏ |
| Ghi Counter trước khi nghiệp vụ hoàn tất nhưng đặt tên là `created` | Số liệu có thể đếm cả thao tác thất bại | Ghi tại điểm thành công hoặc đổi tên theo ý nghĩa thực |
| Tự tính rate trong mã ứng dụng | Sai khi restart, nhiều instance hoặc lấy mẫu không đều | Để backend tính rate/increase |
| Coi metric là nguồn dữ liệu bền vững | Mất khả năng đối soát khi process restart hoặc telemetry bị drop | Dùng kho nghiệp vụ làm nguồn sự thật |
| Cho rằng `add` đồng nghĩa backend đã nhận dữ liệu | Bỏ qua reader, processor, exporter và Collector | Kiểm tra pipeline xuất riêng khi chẩn đoán |

## 11. Kiểm thử Counter

Có thể kiểm thử instrumentation bằng SDK test hoặc metric reader trong bộ nhớ, không cần backend production:

1. Tạo SDK/MeterProvider dành cho test và lấy `Meter`.
2. Tạo Counter với tên, mô tả, đơn vị và attributes dự kiến.
3. Gọi `add` với một vài giá trị không âm.
4. Thu thập metric và xác nhận instrument name, kiểu sum, monotonic flag, đơn vị và attributes.
5. Xác nhận các nhóm attributes khác nhau tạo các điểm dữ liệu riêng như mong đợi.
6. Kiểm tra đường chạy khi không có SDK để bảo đảm nghiệp vụ không phụ thuộc vào việc metric được ghi.

Ở tầng tích hợp, kiểm tra exporter và Collector nhận đúng tín hiệu metrics, temporality và Resource. Không dùng một unit test để khẳng định backend production đã lưu dữ liệu; đó là một bước kiểm thử pipeline riêng.

## Checklist sử dụng Counter

- [ ] Đại lượng cần đo chỉ tăng và không cần giảm.
- [ ] Mỗi sự kiện hoặc lượng mới được ghi bằng `add` với giá trị không âm.
- [ ] Chọn `LongCounter` cho số lượng rời rạc và `DoubleCounter` khi cần phần thập phân.
- [ ] Tên, mô tả và đơn vị phản ánh đúng đại lượng tích lũy.
- [ ] Instrument được tạo một lần và tái sử dụng giữa các request/thread.
- [ ] Attributes có cardinality thấp, kiểu ổn định và không chứa dữ liệu nhạy cảm.
- [ ] Dùng UpDownCounter cho đại lượng tăng/giảm và Histogram cho phân bố.
- [ ] Hiểu exporter/backend có thể dùng delta hoặc cumulative temporality.
- [ ] Backend xử lý reset khi process restart; metric không thay thế nguồn dữ liệu bền vững.
- [ ] Kiểm thử cả phép đo trong SDK và đường xuất qua Collector.

Counter là công cụ ghi nhận tổng lượng sự kiện hoặc đại lượng chỉ tăng. Mã ứng dụng chỉ cần ghi thêm giá trị không âm tại đúng thời điểm nghiệp vụ; SDK và pipeline metrics xử lý aggregation, temporality và export. Khi chọn đúng instrument, đặt tên/đơn vị rõ ràng và giữ attributes có cardinality thấp, Counter giúp ứng dụng Java/Spring Boot theo dõi tốc độ phát sinh request, đơn hàng, retry hoặc lưu lượng một cách nhất quán.
