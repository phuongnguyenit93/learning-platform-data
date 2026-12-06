# Đặt tên, mô tả, đơn vị và kiểu giá trị long hoặc double

Khi tạo metric bằng OpenTelemetry Java, cần xác định rõ metric đo điều gì, dùng tên nào, đơn vị gì và giá trị là số nguyên `long` hay số thực `double`. Những thông tin này tạo nên ngữ nghĩa của metric. Nếu hai dịch vụ dùng cùng tên nhưng hiểu khác nhau về đơn vị hoặc ý nghĩa, dashboard và truy vấn có thể tổng hợp dữ liệu sai dù telemetry vẫn được gửi thành công.

OpenTelemetry Metrics API cho phép khai báo tên, mô tả và đơn vị trên builder của instrument. Kiểu số được chọn theo loại dữ liệu cần đo: `long` phù hợp với số đếm nguyên hoặc đại lượng rời rạc; `double` phù hợp với tỷ lệ, giá trị phân số và các phép đo cần độ chính xác thập phân. Lựa chọn phải phản ánh bản chất dữ liệu, không phải cách hiển thị trên dashboard.

## 1. Metric instrument có metadata gì?

Một instrument được định danh và mô tả bằng một số thông tin chính:

| Thành phần | Mục đích | Ví dụ |
| --- | --- | --- |
| Name | Tên ổn định cho đại lượng được đo | `orders.processed` |
| Description | Giải thích metric đo gì và cách hiểu giá trị | `Number of orders processed` |
| Unit | Đơn vị của giá trị | `{order}` |
| Numeric type | Kiểu số của phép đo | `long` hoặc `double` |
| Instrument kind | Cách giá trị được ghi nhận và tổng hợp | Counter, UpDownCounter, Histogram, Observable Gauge |
| Attributes | Các chiều phân nhóm phép đo | `order.channel=mobile` |

Tên, mô tả và đơn vị là metadata mô tả ý nghĩa của instrument. Attributes được cung cấp tại thời điểm ghi phép đo hoặc trong callback của observable instrument. Resource attributes mô tả dịch vụ phát telemetry; chúng không thay thế metric attributes.

Ví dụ, `orders.processed` có thể là một Counter đếm số đơn hàng đã xử lý. `orders.processing.duration` có thể là Histogram đo thời gian xử lý theo giây. Cả hai có thể dùng cùng Meter nhưng đại diện cho hai đại lượng khác nhau.

## 2. Đặt tên metric ổn định và có ngữ nghĩa

Tên metric nên mô tả đại lượng được đo, không mô tả cách code triển khai hoặc loại instrument. Nên chọn tên ổn định, dễ hiểu và nhất quán giữa các dịch vụ.

Ví dụ:

| Nên dùng | Tránh dùng | Lý do |
| --- | --- | --- |
| `orders.processed` | `orders.counter` | Tên mô tả sự kiện được đếm |
| `orders.processing.duration` | `orders.duration.seconds` | Đơn vị nên khai báo riêng |
| `http.server.request.duration` | `request_timer_histogram` | Tên mô tả đại lượng, không gắn với class triển khai |
| `queue.depth` | `queue.current_size_gauge` | Không cần đưa loại instrument vào tên |

Các nguyên tắc đặt tên:

- Dùng tên ngắn, ổn định và mô tả đúng đại lượng.
- Dùng quy ước nhất quán, thường là chữ thường và các phần phân cấp bằng dấu chấm.
- Ưu tiên semantic conventions khi đã có metric tương ứng.
- Không đưa ID request, user ID, order ID hoặc giá trị động vào tên metric.
- Không đưa đơn vị vào tên nếu đơn vị đã được khai báo bằng `setUnit()`.
- Không đổi tên chỉ vì dashboard muốn hiển thị một nhãn khác; xử lý cách hiển thị ở backend hoặc dashboard.

Tên metric là một phần của hợp đồng quan sát. Khi đổi tên hoặc thay đổi ngữ nghĩa, cần xem đó là thay đổi schema có thể ảnh hưởng dashboard, cảnh báo, truy vấn và dữ liệu lịch sử.

### 2.1 Không nhầm tên metric với instrumentation scope

Meter được tạo từ MeterProvider với tên và có thể kèm phiên bản instrumentation:

```java
Meter meter = openTelemetry.getMeter(
    "com.example.orders",
    "1.0.0"
);
```

Tên `com.example.orders` là instrumentation scope, giúp nhận diện thư viện hoặc thành phần phát metric. Tên metric như `orders.processed` mô tả đại lượng được đo. Hai thông tin này có vai trò khác nhau và không nên gộp thành một chuỗi.

## 3. Viết description có ích

Description nên trả lời metric đo gì, đơn vị hoặc phạm vi nào quan trọng và cách diễn giải giá trị. Description không thay thế tên metric, nhưng giúp người đọc dashboard và người duy trì instrumentation hiểu dữ liệu mà không cần mở mã nguồn.

Ví dụ:

| Metric | Description gợi ý |
| --- | --- |
| `orders.processed` | `Number of orders successfully processed` |
| `orders.processing.duration` | `Time spent processing an order` |
| `queue.depth` | `Number of messages currently waiting in the queue` |
| `payment.authorization.failures` | `Number of payment authorization attempts that failed` |

Tránh description chung chung như `Order metric`, `Value` hoặc `Application statistics`. Nếu metric đếm số lần thử thay vì số giao dịch thành công, description phải nói rõ để tránh diễn giải sai.

Description nên giữ ổn định và ngắn gọn. Không đưa môi trường, phiên bản triển khai hoặc giá trị runtime vào description; những thông tin đó thuộc Resource hoặc attributes.

## 4. Chọn unit theo đại lượng thực tế

Unit mô tả đơn vị đo của giá trị được ghi. OpenTelemetry khuyến nghị dùng cách biểu diễn đơn vị nhất quán theo UCUM khi phù hợp.

Một số đơn vị thường gặp:

| Đại lượng | Unit thường dùng | Ví dụ |
| --- | --- | --- |
| Thời gian | `s` | Duration tính bằng giây |
| Byte | `By` | Kích thước bộ nhớ hoặc payload |
| Số request | `{request}` | Số request được đếm |
| Số message | `{message}` | Độ sâu hàng đợi |
| Số order | `{order}` | Số đơn hàng |
| Tỷ lệ không thứ nguyên | `1` | Tỷ lệ lỗi từ 0 đến 1 |
| Phần trăm | Thường lưu dạng tỷ lệ với unit `1` | 0.05 biểu thị 5% |

Với đại lượng đếm, đơn vị có thể dùng ký hiệu trong ngoặc nhọn như `{request}` hoặc `{order}`. Với thời gian, dùng `s` và ghi giá trị theo giây. Không ghi millisecond vào giá trị rồi khai báo unit `s`.

Ví dụ:

```java
DoubleHistogram duration = meter.histogramBuilder(
        "orders.processing.duration")
    .setDescription("Time spent processing an order")
    .setUnit("s")
    .build();

duration.record(0.245);
```

Giá trị `0.245` được hiểu là 0,245 giây. Nếu ứng dụng đo bằng nanosecond hoặc millisecond, cần chuyển đổi trước khi ghi.

### 4.1 Không nhúng đơn vị vào tên

Nên dùng:

```java
meter.histogramBuilder("http.server.request.duration")
    .setUnit("s");
```

Không cần tạo tên như `http.server.request.duration_ms` nếu cùng metric có thể khai báo unit `s`. Tên và unit được tách riêng giúp backend hiểu đại lượng và tránh các biến thể tên chỉ khác đơn vị.

Khi chuyển từ một unit sang unit khác, phải đổi cách chuyển đổi giá trị và xem xét tính tương thích của dữ liệu lịch sử. Không chỉ sửa `setUnit()` mà giữ nguyên giá trị cũ.

## 5. Chọn kiểu long hay double

OpenTelemetry Java Metrics API hỗ trợ instrument số nguyên và số thực cho các loại instrument phù hợp.

| Kiểu | Dùng khi | Ví dụ |
| --- | --- | --- |
| `long` | Số đếm nguyên, số lượng rời rạc hoặc giá trị nguyên lớn | Số request, số message trong queue, số byte |
| `double` | Giá trị phân số, tỷ lệ, thời gian hoặc phép đo cần phần thập phân | Duration theo giây, CPU ratio, tỷ lệ lỗi |

### 5.1 Khi dùng long

Dùng `long` khi đại lượng có ý nghĩa là số nguyên và không cần phần thập phân:

- Số request được xử lý.
- Số đơn hàng hoàn tất.
- Số message đang chờ.
- Số byte đọc hoặc ghi.
- Số kết nối đang hoạt động.

Java `long` là số nguyên 64-bit có dấu. Nó phù hợp với các bộ đếm có giá trị lớn hơn phạm vi an toàn của `int`.

Không chuyển số đếm nguyên sang `double` chỉ vì backend hiển thị số thực. Giữ kiểu `long` giúp biểu diễn số lượng chính xác trong phạm vi kiểu dữ liệu.

### 5.2 Khi dùng double

Dùng `double` khi phép đo có thể có phần thập phân:

- Thời gian xử lý tính bằng giây.
- Tỷ lệ CPU hoặc tỷ lệ lỗi.
- Tỷ lệ cache hit.
- Giá trị trung bình hoặc phép đo vật lý có phần thập phân.
- Kích thước hoặc tốc độ khi ngữ nghĩa cho phép giá trị phân số.

`double` dùng biểu diễn dấu phẩy động nhị phân, vì vậy không phải mọi số thập phân đều được biểu diễn chính xác tuyệt đối. Với số đếm nguyên lớn, `double` cũng có giới hạn độ chính xác. Chọn kiểu theo ngữ nghĩa của đại lượng, không dùng double như kiểu chung cho mọi metric.

### 5.3 Không trộn kiểu cho cùng một metric

Nếu các service cùng phát một metric name, chúng cần thống nhất kiểu, unit, ý nghĩa và cách aggregation. Không để một service phát `orders.processed` bằng long còn service khác dùng double để biểu diễn tỷ lệ hoặc một đơn vị khác.

Khi cần đại lượng khác, hãy dùng metric name riêng. Ví dụ:

- `orders.processed`: số lượng order, unit `{order}`, kiểu long.
- `orders.processing.duration`: thời gian xử lý, unit `s`, kiểu double.
- `orders.success.ratio`: tỷ lệ thành công, unit `1`, kiểu double.

### 5.4 Chọn kiểu ngay trên builder

Với các synchronous instruments, Java API cung cấp builder để chọn kiểu số. Counter và UpDownCounter thường dùng kiểu long mặc định; có thể chọn double bằng `ofDoubles()`. Histogram thường dùng double mặc định; có thể chọn long bằng `ofLongs()`.

```java
LongCounter requestCount = meter
    .counterBuilder("http.server.requests")
    .setUnit("{request}")
    .build();

DoubleCounter responseRatio = meter
    .counterBuilder("responses.weighted")
    .ofDoubles()
    .setUnit("1")
    .build();

LongHistogram payloadBytes = meter
    .histogramBuilder("http.request.body.size")
    .ofLongs()
    .setUnit("By")
    .build();

DoubleHistogram requestDuration = meter
    .histogramBuilder("http.server.request.duration")
    .setUnit("s")
    .build();
```

Với Observable instruments, chọn kiểu trên builder tương ứng, ví dụ `gaugeBuilder(...).ofLongs()` cho số lượng nguyên. Hãy kiểm tra chữ ký API của phiên bản OpenTelemetry Java đang dùng nếu nâng cấp dependency, vì các builder và overload có thể thay đổi theo phiên bản.

## 6. Chọn instrument kind cùng với kiểu số

Kiểu `long` hoặc `double` không quyết định cách metric được tổng hợp. Cần chọn đúng instrument kind.

| Instrument | Hành vi | Ví dụ phù hợp |
| --- | --- | --- |
| Counter | Giá trị tích lũy chỉ tăng | Tổng số request hoặc order |
| UpDownCounter | Giá trị tích lũy có thể tăng và giảm | Số tác vụ đang hoạt động |
| Histogram | Ghi nhận phân phối các giá trị | Thời gian xử lý hoặc kích thước payload |
| Observable Counter | Đọc giá trị tích lũy qua callback | Tổng số sự kiện do hệ thống bên ngoài quản lý |
| Observable UpDownCounter | Đọc giá trị tích lũy có thể tăng/giảm | Tổng số tài nguyên đang được sử dụng |
| Observable Gauge | Quan sát giá trị tại thời điểm callback | Độ sâu queue hoặc số worker đang bận |

Counter không phù hợp để ghi giá trị hiện tại có thể giảm. Nếu cần số lượng hiện thời, dùng UpDownCounter hoặc Observable Gauge tùy cách thu thập. Histogram phù hợp khi cần phân tích phân phối thay vì chỉ một giá trị cuối cùng.

## 7. Ví dụ LongCounter cho số order

```java
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.api.common.AttributeKey;
import io.opentelemetry.api.common.Attributes;
import io.opentelemetry.api.metrics.LongCounter;
import io.opentelemetry.api.metrics.Meter;

public final class OrderMetrics {
    private final LongCounter processedOrders;

    public OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.orders",
            "1.0.0"
        );

        this.processedOrders = meter
            .counterBuilder("orders.processed")
            .setDescription("Number of orders successfully processed")
            .setUnit("{order}")
            .build();
    }

    public void recordProcessed(String channel) {
        processedOrders.add(
            1,
            Attributes.of(
                AttributeKey.stringKey("order.channel"),
                channel
            )
        );
    }
}
```

Counter này đếm mỗi lần một order được xử lý thành công. Nếu muốn đếm số lần thử xử lý, kể cả thất bại, hãy tạo metric khác với tên và description phản ánh đúng ngữ nghĩa.

Attribute `order.channel` nên có tập giá trị giới hạn như `web`, `mobile` hoặc `partner`. Không thêm `order.id` vào metric vì mỗi order có thể tạo một chuỗi thời gian riêng.

## 8. Ví dụ DoubleHistogram cho thời gian xử lý

Histogram ghi nhận nhiều phép đo để backend có thể tính phân phối, bucket hoặc percentile theo cấu hình aggregation.

```java
import io.opentelemetry.api.metrics.DoubleHistogram;

private final DoubleHistogram processingDuration;

public OrderMetrics(OpenTelemetry openTelemetry) {
    Meter meter = openTelemetry.getMeter("com.example.orders", "1.0.0");

    this.processingDuration = meter
        .histogramBuilder("orders.processing.duration")
        .setDescription("Time spent processing an order")
        .setUnit("s")
        .build();
}

public void recordDuration(long startedAtNanos, String result) {
    double seconds =
        (System.nanoTime() - startedAtNanos) / 1_000_000_000.0;

    processingDuration.record(
        seconds,
        Attributes.of(
            AttributeKey.stringKey("order.result"),
            result
        )
    );
}
```

Dùng `System.nanoTime()` để đo khoảng thời gian trong cùng tiến trình, vì nó phù hợp cho elapsed time hơn đồng hồ lịch. Chuyển nanosecond sang giây trước khi ghi vì unit đã khai báo là `s`.

Không ghi một giá trị trung bình vào Histogram nếu mục tiêu là quan sát phân phối từng thao tác. Hãy record mỗi lần xử lý và để aggregation tính phân phối. Nếu cần percentile, backend và aggregation pipeline phải hỗ trợ cách tính tương ứng.

## 9. Ví dụ UpDownCounter cho số request đang hoạt động

UpDownCounter cho phép cộng số dương khi bắt đầu và số âm khi kết thúc một thao tác:

```java
LongUpDownCounter activeRequests = meter
    .upDownCounterBuilder("http.server.active_requests")
    .setDescription("Number of HTTP requests currently being processed")
    .setUnit("{request}")
    .build();

public void processRequest() {
    activeRequests.add(1);

    try {
        handleRequest();
    } finally {
        activeRequests.add(-1);
    }
}
```

Cần bảo đảm mọi đường đi đều ghi giảm, kể cả khi có exception hoặc return sớm. Với một giá trị hiện tại được đọc từ nguồn trạng thái sẵn có, Observable Gauge có thể phù hợp hơn.

## 10. Observable Gauge cho giá trị hiện tại

Observable instrument đọc giá trị tại thời điểm SDK thu thập metrics thông qua callback. Đây là cách phù hợp để quan sát trạng thái hiện thời mà ứng dụng không cần tự cộng/trừ mỗi khi trạng thái thay đổi.

```java
meter.gaugeBuilder("queue.depth")
    .ofLongs()
    .setDescription("Number of messages currently waiting in the queue")
    .setUnit("{message}")
    .buildWithCallback(measurement -> {
        measurement.record(queue.size());
    });
```

Callback được gọi khi metric reader thu thập dữ liệu. Vì vậy:

- Callback nên nhanh và không block lâu.
- Chỉ đọc trạng thái hiện tại; tránh thực hiện truy vấn mạng hoặc công việc nặng.
- Không tạo instrument mới trong mỗi lần callback.
- Không ghi một giá trị tích lũy như Counter nếu ngữ nghĩa thực tế là giá trị hiện tại.
- Quản lý vòng đời observable instrument theo vòng đời thành phần sở hữu nó.

Nếu cần ghi số lượng tại thời điểm thay đổi, UpDownCounter có thể phù hợp hơn. Nếu cần lấy mẫu trạng thái từ một nguồn bên ngoài theo chu kỳ, Observable Gauge thường dễ diễn đạt hơn.

## 11. Unit và type phải nhất quán với semantic conventions

Semantic conventions chuẩn hóa tên metric, attributes, unit và ý nghĩa của các phép đo. Nếu đã có metric chuẩn tương ứng, hãy dùng đúng tên và unit thay vì tự tạo biến thể riêng.

Ví dụ, HTTP server request duration trong semantic conventions hiện hành dùng metric `http.server.request.duration` với unit giây. Khi tích hợp instrumentation HTTP, tránh phát một metric tùy chỉnh khác tên nhưng đo cùng đại lượng mà không có lý do rõ ràng.

Khi định nghĩa metric nghiệp vụ riêng:

- Chọn namespace rõ ràng như `orders.*`, `payments.*` hoặc `inventory.*`.
- Dùng unit phù hợp với giá trị record.
- Giữ kiểu dữ liệu thống nhất giữa các phiên bản ứng dụng.
- Dùng attributes có kiểu và miền giá trị được kiểm soát.
- Đặt description giúp phân biệt số lần thử, số lần thành công và số trạng thái hiện tại.

## 12. Attributes và cardinality

Metric attributes tạo các chiều phân nhóm dữ liệu. Mỗi tổ hợp thuộc tính có thể tạo một time series riêng ở backend, vì vậy cardinality cần được kiểm soát.

Nên dùng thuộc tính có tập giá trị giới hạn:

- `order.channel=web|mobile|partner`
- `order.result=success|rejected|failed`
- `payment.method=card|bank_transfer`

Tránh dùng các giá trị gần như duy nhất cho mỗi phép đo:

- `order.id`
- `user.id`
- `request.id`
- URL đầy đủ chứa mã định danh.
- Nội dung exception hoặc query động.

Không nên thêm mọi thuộc tính của span vào metric. Metric được dùng để tổng hợp và theo dõi xu hướng; trace và log phù hợp hơn cho việc điều tra một request cụ thể.

## 13. Metric name, unit hoặc type không nhất quán gây vấn đề gì?

Nếu nhiều thành phần phát cùng metric name nhưng khác unit, type hoặc semantics, backend có thể báo conflict, tạo stream riêng hoặc diễn giải dữ liệu không đúng tùy exporter và hệ thống lưu trữ.

Ví dụ sai:

| Service | Name | Unit | Kiểu | Ý nghĩa |
| --- | --- | --- | --- | --- |
| `order-service` | `orders.processed` | `{order}` | long | Số order thành công |
| `payment-service` | `orders.processed` | `s` | double | Thời gian xử lý thanh toán |

Hai service đang dùng cùng tên cho hai đại lượng khác nhau. Cách sửa là dùng metric name riêng, ví dụ `orders.processed` và `payments.authorization.duration`.

Khi thay đổi type hoặc unit của metric đang tồn tại, cần xem đó là thay đổi hợp đồng dữ liệu. Kiểm tra dashboard, alert, query và compatibility trước khi rollout.

## 14. Kiểm tra metric sau khi instrument

Sau khi tạo instrument và ghi dữ liệu:

1. Xác nhận tên, description và unit đúng với ngữ nghĩa.
2. Xác nhận kiểu long/double tương ứng với giá trị record.
3. Kiểm tra instrument kind có phù hợp với dữ liệu tích lũy, giá trị hiện tại hoặc phân phối.
4. Xác nhận attributes có kiểu ổn định và cardinality giới hạn.
5. Kiểm tra Resource để biết metric đến từ service, version và instance nào.
6. Xác nhận MetricReader và exporter được cấu hình.
7. Kiểm tra Collector nhận metric và backend hiển thị đúng unit.
8. So sánh số liệu với nguồn nghiệp vụ hoặc bộ đếm độc lập để phát hiện ghi trùng hoặc thiếu.
9. Kiểm tra dashboard và cảnh báo dùng đúng tên, unit và aggregation.

Nếu metric không xuất hiện, kiểm tra SDK và MetricReader trước khi thay đổi instrument code. Nếu metric xuất hiện nhưng giá trị sai, kiểm tra conversion, unit và cách ghi instrument.

## 15. Lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Duration lớn hơn dự kiến 1.000 lần | Ghi millisecond nhưng khai báo unit giây | Chuyển đổi giá trị trước khi record |
| Metric cùng tên có nhiều stream | Các thành phần dùng unit hoặc type khác nhau | Chuẩn hóa descriptor và semantic conventions |
| Counter giảm | Dùng Counter cho giá trị có thể tăng/giảm | Dùng UpDownCounter hoặc Observable Gauge |
| Không thấy phân phối latency | Dùng Counter/Gauge thay vì Histogram | Record từng duration vào Histogram |
| Metric có quá nhiều series | Attributes chứa ID duy nhất | Loại bỏ ID động khỏi metric dimensions |
| Gauge không cập nhật | Callback không được reader gọi hoặc callback đọc nguồn sai | Kiểm tra MetricReader và callback lifecycle |
| Giá trị long bị mất phần lẻ | Dùng instrument long cho đại lượng phân số | Chọn instrument double |
| Giá trị double không chính xác tuyệt đối | Dùng số dấu phẩy động cho phép tính cần chính xác tuyệt đối | Chọn kiểu/đại lượng phù hợp và tránh kỳ vọng decimal exact |
| Metric trùng với instrumentation tự động | Tự tạo metric đo cùng đại lượng đã có | Dùng metric chuẩn hoặc bổ sung metric nghiệp vụ khác ý nghĩa |

## 16. Checklist định nghĩa metric

- [ ] Tên metric mô tả đại lượng, ổn định và không chứa giá trị động.
- [ ] Description nói rõ metric đếm hoặc đo điều gì.
- [ ] Unit phù hợp với giá trị thực sự được record.
- [ ] Chọn long cho số đếm nguyên và double cho giá trị phân số khi phù hợp.
- [ ] Instrument kind phản ánh đúng Counter, UpDownCounter, Histogram hoặc Observable.
- [ ] Không trộn unit, type hoặc semantics cho cùng metric name.
- [ ] Dùng semantic conventions khi đã có metric tương ứng.
- [ ] Attributes có kiểu ổn định và cardinality được kiểm soát.
- [ ] Không đưa dữ liệu nhạy cảm vào metric attributes.
- [ ] Xác nhận Meter, MetricReader và exporter hoạt động.
- [ ] Kiểm tra giá trị tại Collector/backend sau khi triển khai.

Tên, description, unit và numeric type là hợp đồng ngữ nghĩa của một metric. Khi định nghĩa chúng nhất quán, ứng dụng Java/Spring Boot có thể phát số liệu dễ hiểu và so sánh được giữa các service. Chọn long cho số lượng nguyên, double cho phép đo phân số, dùng đúng instrument kind và kiểm soát attributes giúp metrics phản ánh đúng hành vi hệ thống mà không tạo ra xung đột hoặc cardinality không cần thiết.
