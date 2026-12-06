# Chọn công cụ từ đại lượng và cách quan sát thực tế

Khi thêm metrics vào ứng dụng Java/Spring Boot, câu hỏi đầu tiên không phải là “dùng Counter hay Gauge?” mà là “đại lượng nào cần quan sát, nó thay đổi theo cách nào và ta cần tổng hợp dữ liệu ra sao?”. Một số đại lượng đếm sự kiện tăng dần, một số biểu diễn số lượng hiện có có thể tăng hoặc giảm, một số mô tả phân bố thời gian, còn một số chỉ là giá trị tức thời được đọc từ JVM hoặc thư viện.

OpenTelemetry Metrics API cung cấp các instrument tương ứng với những ý nghĩa đó. Chọn đúng instrument giúp SDK và backend diễn giải phép đo đúng, hỗ trợ aggregation phù hợp và tránh dashboard cho kết quả sai. Bài viết tập trung vào cách chọn instrument dựa trên đại lượng và cách quan sát, đồng thời chỉ ra khi nào nên ghi measurement đồng bộ, khi nào nên đọc giá trị qua callback bất đồng bộ.

## 1. Bắt đầu từ câu hỏi quan sát

Trước khi chọn API, hãy mô tả đại lượng bằng một câu hỏi cụ thể:

- Có bao nhiêu đơn hàng đã được tạo trong khoảng thời gian này?
- Có bao nhiêu request đang được xử lý ngay lúc này?
- Mỗi lần thanh toán mất bao lâu và phân bố latency ra sao?
- Hàng đợi hiện có bao nhiêu phần tử?
- JVM đang sử dụng bao nhiêu byte heap?
- Một thư viện bên ngoài đã ghi nhận tổng cộng bao nhiêu sự kiện?

Những câu hỏi này có thể nhắc tới cùng một chủ đề nhưng yêu cầu kiểu phép đo khác nhau. “Số request đã xử lý” là số sự kiện tích lũy; “số request đang hoạt động” là số lượng hiện có; “thời gian xử lý request” là phân bố duration; “heap đang sử dụng” là giá trị hiện tại. Không nên chọn instrument chỉ dựa trên tên đại lượng.

```mermaid
flowchart TD
    A[Đại lượng cần quan sát] --> B{Đang đo điều gì?}
    B -->|Sự kiện tăng đơn điệu| C[Counter]
    B -->|Số lượng có thể tăng và giảm| D[UpDownCounter]
    B -->|Phân bố giá trị hoặc thời lượng| E[Histogram]
    B -->|Giá trị hiện tại đọc bằng callback| F{Có thể cộng các instance?}
    F -->|Có, là tổng số lượng| G[ObservableUpDownCounter]
    F -->|Không, chỉ cần giá trị quan sát| H[ObservableGauge]
    B -->|Bộ đếm tích lũy bên ngoài| I[ObservableCounter]
```

Sơ đồ là điểm bắt đầu. Quyết định cuối cùng còn phụ thuộc vào cách dữ liệu được thu thập, có được cộng giữa các instance hay không, cách backend tổng hợp và semantic conventions đang áp dụng.

## 2. Phân biệt instrument đồng bộ và bất đồng bộ

OpenTelemetry Java Metrics API có hai cách ghi nhận chính:

- **Synchronous instrument:** mã ứng dụng gọi `add()` hoặc `record()` đúng lúc sự kiện xảy ra. Ví dụ Counter tăng khi đơn hàng được tạo, Histogram ghi duration khi thao tác kết thúc.
- **Asynchronous instrument:** ứng dụng đăng ký callback; SDK gọi callback khi thu thập metrics để đọc giá trị tại thời điểm đó. Ví dụ đọc heap đang dùng hoặc số kết nối hiện tại từ một thư viện.

| Cách quan sát | Đặc điểm | Instrument thường phù hợp |
|---|---|---|
| Ghi nhận mỗi sự kiện hoặc thao tác | Có thời điểm phát sinh rõ ràng | Counter, UpDownCounter, Histogram |
| Đọc trạng thái từ nguồn có sẵn | Không có sự kiện cập nhật qua API metrics; đọc tại thời điểm collection | ObservableCounter, ObservableUpDownCounter, ObservableGauge |

Instrument đồng bộ phù hợp khi ứng dụng kiểm soát sự kiện thay đổi. Instrument bất đồng bộ phù hợp khi giá trị nằm trong một nguồn khác và nên được đọc định kỳ. Không cần tạo một thread riêng để gọi callback; SDK điều phối callback trong chu kỳ collection của reader.

## 3. Counter: đếm sự kiện tăng đơn điệu

`Counter` dùng để đếm số lượng sự kiện mà giá trị chỉ tăng hoặc giữ nguyên. Mỗi lần sự kiện xảy ra, ứng dụng gọi `add()` với một giá trị không âm. Ví dụ: số đơn hàng được tạo, số lần gửi email thành công hoặc số message được xử lý.

```java
LongCounter ordersCreated = meter.counterBuilder("app.orders.created")
    .setDescription("Number of orders created")
    .setUnit("{order}")
    .build();

ordersCreated.add(1);
```

Counter đồng bộ thích hợp khi code biết chính xác thời điểm sự kiện xảy ra. Không dùng Counter để biểu diễn số đơn hàng đang chờ hoặc số request hiện hoạt vì những giá trị đó có thể giảm.

### Khi nào không nên tăng Counter?

Không tăng Counter trong mỗi lần đọc trạng thái. Ví dụ, nếu một lần scrape thấy tổng số message đã xử lý là 1200, lần sau thấy 1250, không nên cộng 1200 rồi lại cộng 1250 vào một Counter đồng bộ. Điều đó sẽ tạo tổng giả. Nếu nguồn đã cung cấp một bộ đếm tích lũy, dùng `ObservableCounter` để đọc giá trị tuyệt đối hiện tại.

Counter cũng không phải công cụ để lưu một giá trị tùy ý. Nếu cần ghi thời gian xử lý, kích thước payload hoặc số tiền giao dịch, hãy chọn Histogram hoặc một instrument phù hợp với ý nghĩa đại lượng.

## 4. UpDownCounter: đếm số lượng có thể tăng và giảm

`UpDownCounter` dùng cho đại lượng có thể tăng hoặc giảm theo sự kiện. Ứng dụng gọi `add()` với số dương khi số lượng tăng và số âm khi số lượng giảm. Ví dụ: số request đang hoạt động, số tác vụ đang chạy hoặc số phần tử trong hàng đợi khi ứng dụng kiểm soát được thao tác enqueue/dequeue.

```java
LongUpDownCounter activeRequests = meter.upDownCounterBuilder(
        "app.http.active_requests")
    .setDescription("Number of requests currently being processed")
    .setUnit("{request}")
    .build();

activeRequests.add(1);
try {
    handleRequest();
} finally {
    activeRequests.add(-1);
}
```

Đặt thao tác giảm trong `finally` để số lượng được điều chỉnh kể cả khi xử lý request thất bại. Nếu code có nhiều đường kết thúc hoặc cancellation, cần bảo đảm mỗi lần tăng có đúng một lần giảm.

### UpDownCounter và tổng hợp qua nhiều instance

UpDownCounter có ngữ nghĩa tổng không đơn điệu. Nếu mỗi pod ghi số request đang hoạt động, backend có thể cộng các phép đo để xem tổng request đang hoạt động của toàn service. Điều này khác với một giá trị riêng lẻ như nhiệt độ CPU hoặc tỷ lệ heap, vốn không nên cộng giữa các instance.

Không dùng UpDownCounter để ghi nhận số lần hoàn thành. Số lần hoàn thành là Counter; số đang hoạt động là UpDownCounter. Hai metric trả lời hai câu hỏi khác nhau và thường hữu ích khi xem cùng nhau.

## 5. Histogram: quan sát phân bố giá trị

`Histogram` ghi nhận nhiều giá trị của cùng một đại lượng để SDK/backend tổng hợp thành phân bố. Các trường hợp phổ biến gồm thời gian xử lý, kích thước payload, số bản ghi trong batch hoặc kích thước response.

```java
DoubleHistogram paymentDuration = meter.histogramBuilder(
        "app.payment.authorization.duration")
    .setDescription("Duration of payment authorization")
    .setUnit("s")
    .build();

long startedAt = System.nanoTime();
try {
    paymentGateway.authorize(request);
} finally {
    double elapsedSeconds =
        (System.nanoTime() - startedAt) / 1_000_000_000.0;
    paymentDuration.record(elapsedSeconds);
}
```

Histogram thích hợp hơn Counter hoặc Gauge khi cần biết phân bố. Trung bình có thể che giấu một nhóm request rất chậm; histogram cho phép backend tính percentile hoặc hiển thị bucket theo cấu hình aggregation.

### Chọn unit đúng

Đơn vị phải mô tả đúng giá trị được ghi:

| Đại lượng | Unit gợi ý |
|---|---|
| Thời gian xử lý | `s` |
| Dung lượng bộ nhớ hoặc payload | `By` |
| Số request | `{request}` |
| Số đơn hàng | `{order}` |
| Tỷ lệ từ 0 đến 1 | `1` |

Không ghi milliseconds rồi khai báo unit là seconds. Nếu đo bằng `System.nanoTime()`, hãy tính hiệu trước, sau đó đổi sang đơn vị đã chọn. `System.nanoTime()` dùng để đo duration, không phải timestamp tuyệt đối.

### Histogram không phải Gauge

Histogram lưu phân bố của nhiều lần ghi nhận. Gauge quan sát một giá trị hiện tại. Nếu muốn biết “latency của các request trong 5 phút qua phân bố thế nào?”, dùng Histogram. Nếu muốn biết “số kết nối đang mở lúc này là bao nhiêu?”, dùng instrument quan sát trạng thái phù hợp.

## 6. ObservableCounter: đọc bộ đếm tích lũy từ nguồn bên ngoài

`ObservableCounter` dùng khi một nguồn khác đã duy trì bộ đếm tăng đơn điệu và ứng dụng chỉ có thể đọc giá trị hiện tại tại thời điểm collection. Ví dụ một MBean hoặc thư viện native cung cấp tổng số sự kiện kể từ khi tiến trình khởi động.

```java
ObservableLongCounter completedJobs = meter.counterBuilder(
        "app.jobs.completed")
    .ofLongs()
    .setDescription("Cumulative jobs completed from the worker runtime")
    .setUnit("{job}")
    .buildWithCallback(measurement ->
        measurement.record(workerRuntime.completedJobCount()));
```

Callback đọc giá trị tích lũy tuyệt đối, không ghi phần chênh lệch kể từ lần đọc trước. SDK và reader xử lý phép đo theo ngữ nghĩa của instrument và temporality được chọn. Không dùng ObservableCounter nếu nguồn có thể giảm hoặc reset theo cách không được mô hình hóa; khi nguồn reset, cần hiểu rõ vòng đời bộ đếm và start timestamp để backend không diễn giải sai.

Nếu ứng dụng kiểm soát từng sự kiện tăng, Counter đồng bộ thường đơn giản và rõ ràng hơn. ObservableCounter dành cho bộ đếm đã tồn tại trong nguồn khác và được đọc định kỳ.

## 7. ObservableUpDownCounter: đọc tổng số lượng có thể tăng hoặc giảm

`ObservableUpDownCounter` dùng callback để đọc một tổng số lượng hiện tại có thể tăng hoặc giảm. Ví dụ, số phần tử đang nằm trong queue do một thư viện quản lý, khi ứng dụng không nhận được sự kiện enqueue/dequeue riêng để cập nhật UpDownCounter đồng bộ.

```java
ObservableLongUpDownCounter queueDepth = meter.upDownCounterBuilder(
        "app.orders.queue.depth")
    .ofLongs()
    .setDescription("Current number of orders waiting in the queue")
    .setUnit("{order}")
    .buildWithCallback(measurement ->
        measurement.record(queueClient.currentDepth()));
```

Instrument này có ngữ nghĩa tổng không đơn điệu. Nếu mỗi instance quan sát queue riêng, backend có thể cộng các giá trị để xem tổng số phần tử đang chờ ở tất cả instance, khi phép cộng đó đúng với câu hỏi vận hành.

Nếu queue size chỉ là một giá trị cục bộ cần hiển thị theo từng instance và không có ý nghĩa cộng gộp, có thể dùng ObservableGauge. Hãy quyết định theo cách người vận hành sẽ tổng hợp dữ liệu, không chỉ theo việc giá trị có thể tăng hoặc giảm.

## 8. ObservableGauge: đọc giá trị hiện tại không mang ngữ nghĩa tổng

`ObservableGauge` dùng callback để ghi một hoặc nhiều giá trị quan sát tại thời điểm collection. Nó phù hợp với giá trị hiện tại không nên cộng dồn như một tổng, chẳng hạn nhiệt độ, tỷ lệ sử dụng, mức heap hoặc một giá trị trạng thái khác.

```java
ObservableDoubleGauge heapUtilization = meter.gaugeBuilder(
        "app.jvm.heap.utilization")
    .ofDoubles()
    .setDescription("Fraction of JVM heap currently in use")
    .setUnit("1")
    .buildWithCallback(measurement -> {
        MemoryUsage usage = memoryMxBean.getHeapMemoryUsage();
        long max = usage.getMax();
        if (max > 0) {
            measurement.record((double) usage.getUsed() / max);
        }
    });
```

Gauge phù hợp với tỷ lệ heap vì cộng tỷ lệ của nhiều JVM không có ý nghĩa. Nếu cần biết tổng heap đang dùng trên toàn bộ service, có thể quan sát `heap.used` theo từng instance rồi tổng hợp giá trị đó theo cách phù hợp ở backend; đừng cộng tỷ lệ phần trăm.

ObservableGauge có thể ghi nhiều quan sát trong một callback, mỗi quan sát có bộ attributes riêng, chẳng hạn một giá trị cho từng pool hoặc partition. Tập attributes cần ổn định và giới hạn để tránh cardinality tăng không kiểm soát.

## 9. Bảng chọn instrument theo đại lượng

| Câu hỏi | Instrument | Vì sao |
|---|---|---|
| Có bao nhiêu đơn hàng được tạo? | `Counter` | Sự kiện tăng đơn điệu, ghi tại lúc tạo |
| Có bao nhiêu request đang hoạt động? | `UpDownCounter` | Số lượng tăng khi bắt đầu và giảm khi kết thúc |
| Thời gian thanh toán phân bố ra sao? | `Histogram` | Cần phân bố và percentile |
| Nguồn runtime có tổng số job hoàn thành? | `ObservableCounter` | Đọc bộ đếm tích lũy từ nguồn bên ngoài |
| Một thư viện cung cấp số message hiện có và có thể tăng/giảm? | `ObservableUpDownCounter` | Đọc tổng số lượng không đơn điệu |
| Heap utilization hiện tại là bao nhiêu? | `ObservableGauge` | Giá trị hiện tại, không cộng qua instance |
| Nhiệt độ hoặc tỷ lệ CPU hiện tại? | `ObservableGauge` | Giá trị quan sát, không phải sự kiện tích lũy |
| Kích thước mỗi batch xử lý? | `Histogram` | Cần phân bố số phần tử mỗi lần xử lý |

Đây là hướng dẫn lựa chọn phổ biến. Một đại lượng có thể được quan sát ở nhiều cấp độ khác nhau. Ví dụ queue depth có thể dùng UpDownCounter nếu code nhận được từng thay đổi, ObservableUpDownCounter nếu đọc trạng thái tích lũy từ thư viện và ObservableGauge nếu chỉ quan tâm giá trị hiện tại theo từng instance mà không cần cộng.

## 10. Chọn theo cách quan sát: sự kiện, trạng thái hay phân bố

Một cách kiểm tra hữu ích là phân loại dữ liệu trước khi viết code:

| Cách quan sát | Câu hỏi điển hình | Cách ghi |
|---|---|---|
| Sự kiện xảy ra | Có bao nhiêu lần thao tác được thực hiện? | Ghi `add(1)` vào Counter |
| Số lượng đang tồn tại | Có bao nhiêu request/tác vụ đang mở? | Tăng/giảm UpDownCounter hoặc đọc ObservableUpDownCounter |
| Giá trị hiện tại | Heap, tỷ lệ hoặc nhiệt độ hiện tại là bao nhiêu? | ObservableGauge |
| Phân bố nhiều mẫu | Latency hoặc payload size phân bố thế nào? | Ghi từng mẫu vào Histogram |
| Tổng tích lũy do nguồn khác quản lý | MBean/thư viện đã đếm được bao nhiêu? | ObservableCounter |

Không dùng Gauge để thay thế mọi loại instrument chỉ vì Gauge có thể hiển thị một con số. Backend có thể áp dụng aggregation khác nhau tùy instrument. Nếu chọn sai, phép cộng giữa instance, rate hoặc percentile có thể không còn ý nghĩa.

## 11. Tổ chức Meter và instrument trong Spring Boot

`Meter` đại diện cho instrumentation scope tạo ra các instrument. Trong ứng dụng Spring Boot, có thể lấy `OpenTelemetry` qua dependency injection rồi tạo meter và instrument một lần trong bean quản lý metrics. Không tạo instrument mới trong mỗi request.

```java
@Component
public class OrderMetrics {
    private final LongCounter ordersCreated;
    private final LongUpDownCounter activeRequests;
    private final DoubleHistogram orderDuration;

    public OrderMetrics(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter(
            "com.example.orders", "1.0.0");

        ordersCreated = meter.counterBuilder("app.orders.created")
            .setDescription("Number of orders created")
            .setUnit("{order}")
            .build();

        activeRequests = meter.upDownCounterBuilder(
                "app.orders.active_requests")
            .setDescription("Number of order requests in progress")
            .setUnit("{request}")
            .build();

        orderDuration = meter.histogramBuilder(
                "app.orders.processing.duration")
            .setDescription("Order processing duration")
            .setUnit("s")
            .build();
    }

    public void orderCreated() {
        ordersCreated.add(1);
    }

    public void requestStarted() {
        activeRequests.add(1);
    }

    public void requestFinished() {
        activeRequests.add(-1);
    }

    public void recordDuration(double seconds) {
        orderDuration.record(seconds);
    }
}
```

Bean giữ các instrument dùng chung trong suốt vòng đời ứng dụng. Các service nghiệp vụ gọi method có ý nghĩa như `orderCreated()` thay vì tự tạo meter. Nếu muốn thêm attributes, method có thể nhận các thuộc tính đã chuẩn hóa hoặc dùng `Attributes` được tạo từ một tập giá trị giới hạn.

## 12. Attributes quyết định khả năng phân tích và cardinality

Instrument cho biết loại phép đo; attributes cung cấp các chiều để nhóm dữ liệu. Ví dụ, số đơn hàng có thể phân tích theo kênh bán hoặc loại đơn hàng:

```java
AttributeKey<String> channelKey =
    AttributeKey.stringKey("order.channel");

ordersCreated.add(1, Attributes.of(channelKey, "web"));
```

Attributes nên có tập giá trị hữu hạn và ý nghĩa rõ ràng. Các chiều phổ biến gồm route template, HTTP method, status class, loại nghiệp vụ hoặc tên pool. Tránh gắn user ID, order ID, session ID, request ID, email hoặc URL chứa giá trị động vào metric attributes.

Mỗi tổ hợp attribute có thể tạo một chuỗi thời gian riêng. Một metric có `route`, `status` và `tenantId` với số lượng giá trị lớn có thể tạo cardinality rất cao. Điều đó làm tăng bộ nhớ, chi phí ingest và thời gian truy vấn. Nếu cần điều tra từng request, dùng trace/log correlation; không dùng metric label có giá trị duy nhất cho mỗi request.

Không thêm `trace_id` hoặc `span_id` làm attributes thông thường. Khi SDK và exporter hỗ trợ exemplar, exemplar có thể giữ tham chiếu tới trace đại diện mà không tạo một chuỗi thời gian cho mỗi trace.

## 13. Instrument, aggregation và temporality là các lớp khác nhau

Instrument định nghĩa ý nghĩa phép đo ở API. SDK aggregation chuyển các measurement thành dạng tổng hợp như Sum, Histogram hoặc LastValue. Metric reader/exporter quyết định cách đọc và xuất dữ liệu, bao gồm temporality phù hợp với backend. Views có thể tùy chỉnh aggregation, bucket boundaries, attribute filtering hoặc cardinality limit.

| Lớp | Quyết định |
|---|---|
| Instrument API | Counter, UpDownCounter, Histogram, ObservableCounter, ObservableUpDownCounter, ObservableGauge |
| SDK aggregation | Sum, Histogram, LastValue và cấu hình tương ứng |
| MetricReader/exporter | Chu kỳ collection, định dạng và temporality khi xuất |
| View | Đổi aggregation, histogram boundaries, lọc attributes hoặc giới hạn cardinality |

Ví dụ, Histogram có thể được cấu hình bucket boundaries phù hợp với latency mục tiêu bằng View. Điều này không làm thay đổi ý nghĩa instrument: nó vẫn ghi nhận phân bố thời gian. Tương tự, chọn Delta hay Cumulative temporality không biến Counter thành Gauge. Cần giữ đúng ngữ nghĩa instrument trước khi tinh chỉnh cách xuất.

Không giả định mọi backend hỗ trợ mọi aggregation hoặc temporality. Hãy kiểm tra SDK, exporter, Collector và backend đang dùng. Nếu dashboard cần p95, xác nhận pipeline giữ histogram data phù hợp thay vì chỉ xuất một giá trị trung bình.

## 14. Callback của asynchronous instruments cần nhẹ và ổn định

Callback của Observable instruments được gọi trong chu kỳ collection. Vì vậy, callback cần thực hiện nhanh, không chặn và không gây tác động phụ.

Nên:

- Đọc giá trị từ nguồn trong bộ nhớ hoặc API có thời gian phản hồi dự đoán được.
- Lấy snapshot nhất quán nếu nhiều trường liên quan cần được quan sát cùng lúc.
- Ghi các attributes cần thiết và có cardinality giới hạn.
- Xử lý trường hợp nguồn chưa sẵn sàng hoặc trả về giá trị không hợp lệ theo chính sách rõ ràng.
- Giữ callback đơn giản, dễ kiểm thử và không thay đổi trạng thái nghiệp vụ.

Tránh:

- Gọi dịch vụ mạng hoặc truy vấn database chậm trong callback.
- Thực hiện phép tính nặng hoặc duyệt cấu trúc dữ liệu lớn mỗi lần collection.
- Ghi log liên tục cho từng lần callback chạy thành công.
- Tạo instrument hoặc đăng ký callback mới trong chính callback.
- Trả về giá trị giả như `0` khi không đọc được nguồn nếu điều đó khiến dashboard hiểu nhầm là trạng thái thật.

Nếu cần lấy trạng thái từ một API chậm, hãy cập nhật cache/snapshot bằng một cơ chế riêng và để callback đọc snapshot gần nhất. Cần ghi nhận độ mới của snapshot nếu dữ liệu cũ có thể làm sai quyết định vận hành.

## 15. Tránh đo trùng và chọn một nguồn có thẩm quyền

Một ứng dụng Spring Boot có thể đồng thời bật OpenTelemetry Java Agent, Micrometer binder, Spring Boot Actuator và instrument thủ công. Nhiều thành phần có thể đo cùng một đại lượng, chẳng hạn JVM memory hoặc HTTP request duration.

Trước khi thêm instrument mới, hãy xác định:

1. Đại lượng đã được Java Agent, Spring Boot/Micrometer hoặc thư viện cung cấp chưa?
2. Nếu có, tên metric, unit và attributes hiện tại là gì?
3. Có cần metric riêng vì quy ước hoặc phạm vi nghiệp vụ khác không?
4. Hai nguồn có cùng đo một đại lượng hay chỉ có tên gần giống?
5. Cả hai có đang xuất vào cùng backend hoặc được cộng gộp không?

Nếu hai instrument cùng đếm số request nhưng một cái đo request server và một cái đo request client, chúng có ý nghĩa khác nhau. Nếu cả hai cùng đếm một sự kiện nghiệp vụ tại cùng ranh giới, dữ liệu có thể bị nhân đôi. Hãy xác định nguồn có thẩm quyền và tắt hoặc phân biệt nguồn còn lại.

Không đổi tên metric để che việc đo trùng. Cần giải quyết ở nguồn instrumentation hoặc pipeline và giữ dashboard diễn giải đúng ý nghĩa.

## 16. Ví dụ chọn instrument cho một dịch vụ thương mại điện tử

Giả sử `order-service` cần theo dõi quá trình nhận và xử lý đơn hàng. Một bộ metrics có thể gồm:

| Đại lượng | Instrument | Thời điểm ghi/đọc | Mục tiêu |
|---|---|---|---|
| Số đơn hàng tạo thành công | Counter | Ghi `add(1)` sau khi tạo thành công | Throughput theo thời gian |
| Số request xử lý đồng thời | UpDownCounter | `+1` khi bắt đầu, `-1` khi kết thúc | Tải hiện tại |
| Thời gian xử lý đơn | Histogram | Ghi duration khi hoàn tất | Phân bố latency và percentile |
| Số đơn đang chờ trong queue do broker quản lý | ObservableUpDownCounter | Đọc queue depth ở mỗi collection | Backlog tổng qua các worker/instance nếu cộng có ý nghĩa |
| Heap utilization | ObservableGauge | Đọc used/max từ JVM | Trạng thái bộ nhớ hiện tại theo instance |
| Tổng số retry do thư viện runtime quản lý | ObservableCounter | Đọc cumulative retry count | Theo dõi tích lũy từ nguồn bên ngoài |

Từ bộ metrics này, người vận hành có thể xem số đơn tạo thành công tăng hay giảm, request hiện hoạt có vượt năng lực xử lý không, latency p95 thay đổi thế nào, queue backlog có tăng kéo dài không và heap utilization có bất thường ở một instance hay không.

Nếu queue được quản lý trực tiếp trong code và ứng dụng nhận được từng enqueue/dequeue, có thể dùng UpDownCounter thay cho ObservableUpDownCounter. Nếu chỉ cần hiển thị queue depth từng instance và không cộng qua các instance, ObservableGauge có thể phù hợp hơn. Câu hỏi tổng hợp quyết định lựa chọn.

## 17. Kiểm tra instrument có phản ánh đúng đại lượng

Sau khi triển khai, hãy xác minh ý nghĩa của phép đo chứ không chỉ xác nhận metric đã xuất hiện:

1. Kiểm tra tên, description và unit đúng với đại lượng.
2. Tạo một số sự kiện đã biết và xác nhận Counter tăng đúng số lần.
3. Bắt đầu/kết thúc request và xác nhận UpDownCounter trở về mức trước đó sau cả đường thành công và lỗi.
4. Ghi các duration có giá trị biết trước và kiểm tra Histogram count, sum, bucket.
5. Thay đổi giá trị nguồn của Observable instruments và xác nhận callback đọc giá trị mới ở chu kỳ collection kế tiếp.
6. Xác nhận ObservableCounter không giảm ngoài quy tắc vòng đời nguồn; kiểm tra reset nếu nguồn có thể khởi động lại.
7. Kiểm tra ObservableGauge không bị cộng sai khi tổng hợp nhiều instance.
8. Kiểm tra attributes có tập giá trị giới hạn và không chứa ID duy nhất theo request.
9. Xác nhận không có instrumentation khác xuất cùng phép đo ngoài ý muốn.
10. Kiểm tra backend hỗ trợ aggregation, temporality và percentile mà dashboard cần.

Khi một metric có giá trị sai, hãy lần ngược từ backend về aggregation, exporter, instrument và nơi ghi measurement. Ví dụ Counter tăng gấp đôi có thể do hai nguồn instrumentation; UpDownCounter luôn dương có thể do thiếu thao tác giảm trong nhánh exception; Histogram có latency sai bậc độ lớn có thể do unit không khớp; ObservableGauge đứng yên có thể do callback đọc một snapshot không được cập nhật.

## 18. Các lỗi lựa chọn thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng Counter cho số lượng đang hoạt động | Giá trị chỉ tăng và không phản ánh số hiện tại | Dùng UpDownCounter hoặc ObservableUpDownCounter |
| Dùng Gauge cho số sự kiện tích lũy | Mất ngữ nghĩa đếm và aggregation không phù hợp | Dùng Counter hoặc ObservableCounter |
| Dùng Counter để ghi giá trị cumulative đã đọc | Mỗi lần collection cộng lại toàn bộ giá trị, gây đếm lặp | Dùng ObservableCounter |
| Dùng Gauge cho latency từng request | Không có phân bố mẫu | Dùng Histogram |
| Dùng ObservableGauge cho tổng có thể cộng qua instance | Backend có thể áp dụng LastValue thay vì Sum | Cân nhắc ObservableUpDownCounter |
| Dùng ObservableCounter cho nguồn có thể giảm | Vi phạm ngữ nghĩa monotonic | Dùng instrument không đơn điệu phù hợp hoặc mô hình lại nguồn |
| Đo duration bằng wall clock | Clock adjustment có thể làm duration sai | Dùng `System.nanoTime()` để tính elapsed time |
| Đặt callback gọi database/network chậm | Collection bị chặn và ảnh hưởng pipeline metrics | Đọc snapshot/cache có thời gian phản hồi dự đoán được |
| Gắn request ID vào metric attributes | Cardinality tăng mạnh | Dùng trace/log correlation hoặc exemplar |
| Tạo instrument trong mỗi request | Tốn tài nguyên và khó quản lý identity | Tạo instrument một lần trong bean/factory |

## 19. Nguyên tắc thiết kế

Hãy phân loại đại lượng trước khi chọn API: sự kiện tăng đơn điệu dùng Counter; số lượng tăng/giảm dùng UpDownCounter; phân bố nhiều mẫu dùng Histogram; bộ đếm tích lũy do nguồn ngoài quản lý dùng ObservableCounter; tổng số lượng hiện tại đọc qua callback dùng ObservableUpDownCounter; giá trị hiện tại không mang ngữ nghĩa tổng dùng ObservableGauge. Chọn synchronous instrument khi ứng dụng biết lúc sự kiện xảy ra và asynchronous instrument khi cần đọc trạng thái từ nguồn khác.

Sau đó xác định unit, attributes, cardinality và cách backend sẽ tổng hợp dữ liệu. Tạo instrument một lần, giữ callback nhẹ và không chặn, tránh đo trùng với Java Agent/Micrometer, rồi kiểm tra bằng các giá trị có thể dự đoán. Khi instrument phản ánh đúng đại lượng và cách quan sát, metrics trong ứng dụng Java/Spring Boot sẽ cung cấp số liệu có thể so sánh, tổng hợp và sử dụng để chẩn đoán hiệu năng đáng tin cậy.
