# UpDownCounter: ghi nhận biến thiên tăng hoặc giảm

`UpDownCounter` là metric instrument đồng bộ dùng để ghi nhận một đại lượng có thể tăng hoặc giảm theo sự kiện. Mỗi lần gọi `add()` có thể cộng một giá trị dương hoặc âm vào phép đo. Instrument này phù hợp với số request đang xử lý, số tác vụ đang chạy, số kết nối đang mở hoặc số phần tử đang chờ trong một hàng đợi khi ứng dụng quan sát đầy đủ các sự kiện làm thay đổi đại lượng đó.

Trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`, metrics bổ sung góc nhìn tổng hợp cho traces và logs của ứng dụng Java/Spring Boot. Bài này tập trung vào semantics của `UpDownCounter`, cách ghi nhận hai chiều, bảo đảm cân bằng giữa lúc bắt đầu và kết thúc operation, phân biệt nó với `Counter` và `ObservableGauge`, cũng như cách đọc dữ liệu và kiểm soát attributes.

## 1. UpDownCounter dùng để đo điều gì?

Một số đại lượng trong hệ thống không chỉ tăng. Khi request bắt đầu, số request đang xử lý tăng; khi request hoàn tất, số đó giảm. Khi một task được đưa vào hàng đợi, queue depth tăng; khi worker lấy task ra, queue depth giảm. Khi kết nối được mở, số kết nối hoạt động tăng; khi đóng, số đó giảm.

`UpDownCounter` ghi nhận các thay đổi đó bằng một instrument có phép tổng hợp không đơn điệu (non-monotonic sum). Giá trị được cộng dồn có thể tăng hoặc giảm. Nếu ứng dụng phát đủ các thay đổi theo đúng vòng đời, tổng hợp tại một thời điểm biểu diễn số lượng hiện hành của đại lượng đang theo dõi.

| Đại lượng | Sự kiện làm tăng | Sự kiện làm giảm |
|---|---|---|
| Request đang xử lý | Request bắt đầu | Request hoàn tất hoặc bị hủy |
| Task đang chạy | Worker bắt đầu thực thi task | Task kết thúc |
| Kết nối đang mở | Kết nối được mở | Kết nối được đóng |
| Công việc đang chờ | Công việc được enqueue | Công việc được dequeue hoặc loại khỏi queue |
| Reservation đang hoạt động | Reservation được tạo | Reservation được giải phóng hoặc hết hiệu lực |

Ví dụ, nếu có ba request bắt đầu và một request kết thúc, các lần ghi nhận là `+1`, `+1`, `+1`, `-1`; tổng hiện hành là 2 request. Khi hai request còn lại kết thúc, tổng trở về 0.

## 2. Phân biệt UpDownCounter với Counter và ObservableGauge

Ba instrument có thể trông giống nhau vì đều tạo ra dữ liệu số, nhưng semantics khác nhau:

| Instrument | Cách ghi nhận | Đại lượng phù hợp |
|---|---|---|
| `Counter` | Chỉ cộng giá trị không âm; tổng chỉ tăng trong vòng đời chuỗi dữ liệu | Tổng request, tổng đơn hàng hoàn tất, số lần retry |
| `UpDownCounter` | Cộng giá trị dương hoặc âm; tổng có thể tăng hoặc giảm | Request đang xử lý, kết nối đang mở, queue depth được theo dõi qua sự kiện |
| `ObservableGauge` | Đọc giá trị hiện tại từ callback khi SDK thu thập | Kích thước queue lấy trực tiếp từ queue, heap đang dùng, số worker hiện có |

Chọn instrument theo ý nghĩa của đại lượng, không chỉ theo việc giá trị có phải số nguyên hay không:

- Tổng số request đã nhận không giảm, nên dùng `Counter`.
- Số request đang xử lý tăng khi bắt đầu và giảm khi kết thúc, nên dùng `UpDownCounter`.
- Nếu queue có API `size()` đáng tin cậy và muốn đọc trực tiếp giá trị hiện tại tại mỗi lần collect, `ObservableGauge` có thể phù hợp hơn.

`UpDownCounter` không phải một gauge đọc trạng thái hiện tại. Nó ghi nhận các thay đổi mà ứng dụng báo cáo. Nếu bỏ sót một lần tăng hoặc giảm, tổng hợp có thể không còn khớp với trạng thái thật. Với nguồn dữ liệu chỉ cho phép đọc snapshot, hãy cân nhắc observable instrument thay vì cố mô phỏng mọi thay đổi.

## 3. Khởi tạo UpDownCounter trong OpenTelemetry Java

Lấy `Meter` từ `OpenTelemetry` instance đang được ứng dụng dùng chung, sau đó tạo `LongUpDownCounter` bằng `upDownCounterBuilder()`:

```java
Meter meter = openTelemetry.getMeter("com.example.checkout");

LongUpDownCounter inFlightRequests = meter
    .upDownCounterBuilder("app.requests.in_flight")
    .setDescription("Số request hiện đang được xử lý")
    .setUnit("{request}")
    .build();
```

Các phần cấu hình:

- **Instrumentation scope:** `com.example.checkout` xác định module tạo metric.
- **Tên instrument:** `app.requests.in_flight` mô tả đại lượng được đo và nên ổn định.
- **Description:** giải thích metric để người dùng dashboard hiểu đúng ý nghĩa.
- **Unit:** `{request}` biểu thị số lượng request theo UCUM-style unit notation.
- **Build:** tạo instrument dùng chung trong vòng đời ứng dụng.

Nên tạo instrument một lần trong constructor hoặc bean singleton, rồi tái sử dụng. Không tạo meter hoặc instrument mới cho mỗi request. Nếu dùng Spring Boot starter, inject `OpenTelemetry` instance do starter quản lý; không khởi tạo thêm `SdkMeterProvider` chỉ để tạo một metric.

## 4. Ghi nhận biến thiên bằng add()

`LongUpDownCounter.add()` nhận một giá trị cần cộng vào phép đo. Giá trị dương làm tổng tăng; giá trị âm làm tổng giảm. Có thể truyền thêm `Attributes` để phân loại phép đo.

```java
inFlightRequests.add(1);
// Một request bắt đầu được xử lý.

inFlightRequests.add(-1);
// Request đã hoàn tất.
```

Với một đại lượng đếm theo sự kiện, thường dùng bước thay đổi `+1` hoặc `-1`. Nếu đại lượng có thể thay đổi theo số lượng lớn hơn, có thể cộng hoặc trừ số tương ứng, miễn là đơn vị và ý nghĩa của phép đo nhất quán.

### 4.1. Dùng Attributes

Attributes cho biết nhóm operation nào đang thay đổi. Ví dụ có thể phân biệt loại request bằng một tập giá trị hữu hạn:

```java
private static final Attributes CHECKOUT_ATTRIBUTES = Attributes.of(
    AttributeKey.stringKey("operation"), "checkout"
);

inFlightRequests.add(1, CHECKOUT_ATTRIBUTES);
// ... xử lý request ...
inFlightRequests.add(-1, CHECKOUT_ATTRIBUTES);
```

Phải dùng cùng bộ attributes cho lần tăng và lần giảm. Nếu tăng với `operation=checkout` nhưng giảm với `operation=payment`, hai phép đo thuộc hai chuỗi thời gian khác nhau; chuỗi checkout sẽ không được trừ đúng và chuỗi payment có thể trở thành số âm.

Không dùng `request.id`, `user.id`, email, URL đầy đủ hoặc giá trị tự do làm metric attributes. Mỗi tổ hợp attributes có thể tạo một chuỗi thời gian riêng. Ưu tiên dimension có cardinality thấp như `operation`, `request.class` hoặc `region` nếu các giá trị được giới hạn và thật sự cần cho phân tích.

## 5. Cân bằng tăng và giảm theo vòng đời operation

Điểm quan trọng nhất khi dùng `UpDownCounter` là mỗi lần tăng phải có một lần giảm tương ứng khi operation kết thúc. Nếu chỉ tăng mà không giảm, metric sẽ tiếp tục tăng dù số operation thực tế đã giảm. Nếu giảm hai lần, giá trị có thể âm hoặc thấp hơn thực tế.

### 5.1. Dùng try/finally cho xử lý đồng bộ

```java
@Service
class RequestTracker {
    private static final Attributes ATTRIBUTES = Attributes.of(
        AttributeKey.stringKey("operation"), "checkout"
    );

    private final LongUpDownCounter inFlight;

    RequestTracker(OpenTelemetry openTelemetry) {
        Meter meter = openTelemetry.getMeter("com.example.checkout");
        this.inFlight = meter.upDownCounterBuilder("app.requests.in_flight")
            .setDescription("Số request checkout đang được xử lý")
            .setUnit("{request}")
            .build();
    }

    <T> T track(Supplier<T> operation) {
        inFlight.add(1, ATTRIBUTES);
        try {
            return operation.get();
        } finally {
            inFlight.add(-1, ATTRIBUTES);
        }
    }
}
```

`finally` chạy khi operation trả về bình thường hoặc ném exception, vì vậy phép giảm vẫn được ghi nhận. Nếu có nhiều nhánh return, không đặt `add(-1)` riêng ở từng nhánh vì dễ bỏ sót hoặc giảm trùng.

### 5.2. Xử lý lỗi và hủy

Đối với request bị lỗi, timeout hoặc bị hủy, cần xác định chính xác thời điểm operation được xem là kết thúc. Nếu request đã được tính là in-flight, mọi đường kết thúc đều phải giảm số lượng một lần.

```java
inFlight.add(1, ATTRIBUTES);
try {
    return paymentGateway.authorize(command);
} catch (PaymentGatewayException error) {
    // Xử lý hoặc ném lại exception theo logic nghiệp vụ.
    throw error;
} finally {
    inFlight.add(-1, ATTRIBUTES);
}
```

Không giảm ngay khi gửi một tác vụ bất đồng bộ nếu tác vụ vẫn đang chạy. Với async operation, phép giảm cần xảy ra khi task thực sự hoàn tất, thất bại hoặc bị hủy theo semantics của ứng dụng.

### 5.3. Tác vụ bất đồng bộ

Với `CompletableFuture`, có thể gắn phép giảm vào callback hoàn tất:

```java
inFlight.add(1, ATTRIBUTES);
CompletableFuture<PaymentResult> future;
try {
    future = CompletableFuture.supplyAsync(
        () -> paymentGateway.authorize(command),
        executor
    );
} catch (RuntimeException submitError) {
    // Submit thất bại trước khi future được tạo.
    inFlight.add(-1, ATTRIBUTES);
    throw submitError;
}
return future.whenComplete((result, error) -> inFlight.add(-1, ATTRIBUTES));
```

Trong ví dụ, `whenComplete` được gọi khi future hoàn tất bình thường, exceptional hoặc bị hủy. Khối `catch` xử lý trường hợp submit thất bại đồng bộ trước khi callback được đăng ký. Cần bảo đảm chỉ có một đường hoàn tất chịu trách nhiệm giảm; không thêm một lần giảm ở cả callback và tầng gọi.

Lưu ý rằng `CompletableFuture.cancel()` không bảo đảm mã đang chạy bên trong tác vụ đã dừng ngay lập tức. Nếu metric biểu diễn số công việc thực sự đang chạy, hãy giảm khi tác vụ thực sự thoát khỏi phần thực thi; nếu metric biểu diễn số future còn pending, callback hoàn tất/hủy có thể là ranh giới phù hợp. Chọn semantics trước khi đặt tên metric.

## 6. Ví dụ theo dõi số request đang xử lý trong Spring Boot

Một service có thể dùng `UpDownCounter` để ghi nhận số operation đang hoạt động:

```java
@Service
class OrderService {
    private static final Attributes ATTRIBUTES = Attributes.of(
        AttributeKey.stringKey("operation"), "order.submit"
    );

    private final LongUpDownCounter activeOperations;
    private final OrderRepository repository;

    OrderService(OpenTelemetry openTelemetry, OrderRepository repository) {
        Meter meter = openTelemetry.getMeter("com.example.orders");
        this.activeOperations = meter
            .upDownCounterBuilder("app.operations.in_flight")
            .setDescription("Số operation submit đơn hàng đang hoạt động")
            .setUnit("{operation}")
            .build();
        this.repository = repository;
    }

    Order submit(OrderCommand command) {
        activeOperations.add(1, ATTRIBUTES);
        try {
            return repository.save(Order.from(command));
        } finally {
            activeOperations.add(-1, ATTRIBUTES);
        }
    }
}
```

Đây là ví dụ instrumentation nghiệp vụ; nếu HTTP server instrumentation đã cung cấp metric active requests theo Semantic Conventions, hãy xác định rõ metric riêng này đo operation nào để tránh tạo hai metric cùng ý nghĩa. `operation=order.submit` là dimension có giá trị ổn định; không thêm `order.id` vào metric.

## 7. Aggregation và cách đọc dữ liệu

`UpDownCounter` được tổng hợp bằng Sum không đơn điệu (`is_monotonic=false`). Mỗi lần `add()` đóng góp một phần thay đổi vào tổng. SDK/reader/exporter có thể xuất dữ liệu theo temporality được hỗ trợ, chẳng hạn delta hoặc cumulative; backend cần xử lý đúng semantics của Sum không đơn điệu.

Một chuỗi sự kiện minh họa:

| Thời điểm | Sự kiện | Giá trị add | Tổng sau sự kiện |
|---|---|---:|---:|
| T1 | Request A bắt đầu | +1 | 1 |
| T2 | Request B bắt đầu | +1 | 2 |
| T3 | Request A kết thúc | -1 | 1 |
| T4 | Request C bắt đầu | +1 | 2 |
| T5 | Request B kết thúc | -1 | 1 |
| T6 | Request C kết thúc | -1 | 0 |

Với cumulative temporality, datapoint biểu diễn tổng tích lũy kể từ thời điểm bắt đầu chuỗi dữ liệu. Với delta temporality, mỗi datapoint biểu diễn tổng các thay đổi trong một khoảng; backend cần tích lũy các delta theo đúng chuỗi thời gian và xử lý reset để dựng giá trị hiện hành. Dashboard phải dùng truy vấn hiểu semantics của non-monotonic sum; một phép tính rate hoặc tổng trên cửa sổ tùy ý không tự động biểu diễn số request đang xử lý tại thời điểm hiện tại.

Khi ứng dụng restart, chuỗi metric của instance có thể reset hoặc bắt đầu lại tùy temporality và backend. Dùng Resource như `service.instance.id` để phân biệt các instance, và hiểu cách backend xử lý reset trước khi tổng hợp ở cấp service.

### 7.1. Thu thập và export qua MetricReader

`add()` ghi measurement vào SDK; nó không gửi một request mạng cho mỗi lần gọi. `SdkMeterProvider` quản lý instrument và `MetricReader` thu thập dữ liệu theo cơ chế đã cấu hình. Ví dụ dùng `PeriodicMetricReader` và OTLP/gRPC exporter:

```java
OtlpGrpcMetricExporter metricExporter = OtlpGrpcMetricExporter.builder()
    .setEndpoint("http://otel-collector:4317")
    .build();

PeriodicMetricReader reader = PeriodicMetricReader.builder(metricExporter)
    .setInterval(Duration.ofSeconds(30))
    .build();

SdkMeterProvider meterProvider = SdkMeterProvider.builder()
    .setResource(resource)
    .registerMetricReader(reader)
    .build();
```

Chu kỳ 30 giây chỉ là giá trị minh họa. Chu kỳ ngắn giúp metric cập nhật nhanh hơn nhưng tăng tần suất export; chu kỳ dài giảm tải nhưng dữ liệu đến backend chậm hơn. Nếu Spring Boot starter hoặc Java agent đã quản lý meter provider và exporter, dùng `Meter` từ SDK đó thay vì tạo provider thứ hai.

## 8. UpDownCounter có an toàn khi nhiều thread cùng ghi?

SDK được thiết kế để nhiều thread có thể ghi measurements vào cùng instrument. Ứng dụng không cần tạo một `AtomicLong` chỉ để cộng/trừ rồi gửi lại mỗi lần thay đổi; có thể gọi `add()` trực tiếp từ các thread đang xử lý công việc.

Tuy nhiên, thread-safe ở instrument không bảo đảm logic vòng đời của ứng dụng đúng. Những lỗi sau vẫn có thể làm tổng sai:

- Hai callback cùng kết thúc một task và đều gọi `add(-1)`.
- Task bị hủy nhưng callback giảm không được gọi.
- Task được tính tăng trước khi submit nhưng submit thất bại và không giảm.
- Lần tăng và giảm dùng attributes khác nhau.
- Một đường xử lý tăng hai lần do retry nhưng chỉ giảm một lần.

Thiết kế một điểm tăng và một điểm hoàn tất duy nhất cho mỗi operation. Với async task, kiểm tra cả success, exception, cancellation và submit failure. Không dùng metric để điều khiển tính đúng đắn của hệ thống; metric phục vụ quan sát, không phải nguồn trạng thái có thẩm quyền.

## 9. Khi nào nên dùng ObservableGauge thay thế?

Nếu ứng dụng có thể đọc trạng thái hiện tại trực tiếp từ một nguồn đáng tin cậy, `ObservableGauge` thường phù hợp hơn việc tự cộng/trừ mọi sự kiện.

Ví dụ, một queue implementation có phương thức `size()`:

```java
ObservableLongGauge queueSize = meter.gaugeBuilder("app.queue.size")
    .ofLongs()
    .setDescription("Số phần tử hiện có trong queue")
    .setUnit("{item}")
    .buildWithCallback(observer -> observer.record(queue.size()));
```

Ví dụ này minh họa observable gauge đọc snapshot khi SDK collect. API cụ thể của builder cần khớp phiên bản OpenTelemetry Java đang dùng. Với nguồn queue bên ngoài, hãy cân nhắc chi phí và độ trễ của `size()`; callback không nên thực hiện thao tác mạng chậm hoặc block.

So sánh lựa chọn:

- Dùng `UpDownCounter` khi ứng dụng kiểm soát đầy đủ các sự kiện làm thay đổi số lượng.
- Dùng `ObservableGauge` khi muốn đọc giá trị hiện tại từ nguồn trạng thái có sẵn.
- Dùng `Counter` khi chỉ quan tâm tổng số sự kiện tăng dần.

## 10. Cardinality và thiết kế attributes

Attributes quyết định cách backend phân chia metric thành các chuỗi thời gian. Với `UpDownCounter`, cùng một đại lượng nhưng mỗi tổ hợp attributes là một chuỗi riêng. Vì vậy, attributes ở lần tăng và giảm phải khớp, đồng thời tập giá trị cần được kiểm soát.

Ví dụ dimension phù hợp:

- `operation`: `order.submit`, `payment.authorize`.
- `worker.pool`: `default`, `batch`.
- `outcome`: `success`, `error`, nếu phép đo thực sự được chia theo outcome và giá trị được kiểm soát.

Ví dụ dimension không phù hợp:

- `request.id`, `trace.id`, `user.id`.
- `order.id`, `customer.email`.
- URL thực có path parameter hoặc query string.
- Tên exception tự do hoặc nội dung request.

Không phải lúc nào cũng cần gắn `outcome` vào metric in-flight: operation đã kết thúc mới biết outcome, trong khi đại lượng đang hoạt động cần được tăng và giảm bằng cùng attributes. Nếu muốn đo số operation thất bại, hãy dùng một `Counter` riêng cho sự kiện lỗi thay vì cố đổi attribute ở lần giảm của `UpDownCounter`.

## 11. Lỗi thường gặp và cách điều tra

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Giá trị tăng mãi | Thiếu `add(-1)` ở một nhánh kết thúc | Đặt phép giảm trong `finally` hoặc callback hoàn tất |
| Giá trị âm | Giảm trùng, tăng bị bỏ sót hoặc sai attributes | Kiểm tra lifecycle và đối chiếu cặp tăng/giảm |
| Từng operation có số liệu rời rạc | Attributes lúc tăng và giảm khác nhau | Dùng cùng Attributes bất biến cho cả hai lần |
| Queue depth không khớp thực tế | Bỏ lỡ event hoặc nguồn trạng thái thay đổi ngoài ứng dụng | Dùng ObservableGauge đọc snapshot nếu phù hợp |
| Metric tạo quá nhiều chuỗi thời gian | Attributes chứa ID hoặc URL động | Giảm cardinality, dùng dimension hữu hạn |
| Số liệu đổi bất thường sau restart | Resource/instance thay đổi hoặc backend xử lý reset khác nhau | Kiểm tra `service.instance.id` và temporality |
| Async task vẫn bị tính in-flight sau hủy | Callback hoàn tất không xử lý cancellation | Gắn phép giảm vào completion path bao gồm cancellation |

## 12. Quy trình triển khai

Khi thêm `UpDownCounter` vào ứng dụng Java/Spring Boot:

1. Xác định đại lượng có thể tăng và giảm, cùng các sự kiện chính xác làm thay đổi nó.
2. Kiểm tra xem `Counter` hoặc `ObservableGauge` có phù hợp hơn không.
3. Tạo instrument một lần với tên, description và unit rõ ràng.
4. Chọn attributes có cardinality thấp và dùng cùng bộ attributes cho cả tăng lẫn giảm.
5. Ghi `add(+n)` tại thời điểm operation bắt đầu thực sự.
6. Ghi `add(-n)` đúng một lần khi operation hoàn tất, lỗi hoặc bị hủy.
7. Với async task, xử lý cả submit failure và mọi completion path.
8. Xác nhận aggregation là non-monotonic sum và dashboard truy vấn đúng semantics.
9. Kiểm tra concurrency, restart, Resource instance và metric cardinality.
10. So sánh metric với nguồn trạng thái thực tế trong một bài kiểm thử tải đại diện.

## 13. Những điểm cần ghi nhớ

- `UpDownCounter` ghi nhận các thay đổi dương hoặc âm của một đại lượng.
- Dùng cho số request đang xử lý, task đang chạy, kết nối đang mở hoặc queue depth được theo dõi qua sự kiện.
- `Counter` phù hợp với tổng sự kiện chỉ tăng; `ObservableGauge` phù hợp khi đọc snapshot trạng thái hiện tại.
- Mỗi lần tăng cần một lần giảm tương ứng; dùng `finally` hoặc completion callback để tránh bỏ sót.
- Tăng và giảm phải dùng cùng attributes để cùng cập nhật một chuỗi thời gian.
- SDK hỗ trợ ghi đồng thời, nhưng logic async/cancellation vẫn phải bảo đảm chỉ giảm đúng một lần.
- `UpDownCounter` được tổng hợp thành non-monotonic sum; backend cần diễn giải đúng temporality.
- Không dùng ID hoặc dữ liệu có cardinality cao làm metric attributes.
- Metric phục vụ quan sát, không thay thế nguồn trạng thái có thẩm quyền của ứng dụng.
