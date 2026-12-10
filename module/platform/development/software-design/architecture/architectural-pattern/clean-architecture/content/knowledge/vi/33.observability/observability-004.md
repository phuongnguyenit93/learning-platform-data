# Đo kết quả use case, thời gian xử lý và lỗi qua các ranh giới

## 1. Quan sát hệ thống từ góc nhìn use case

Một endpoint trả HTTP 200 chưa đủ để kết luận nghiệp vụ thành công. Request có thể hợp lệ nhưng use case không tìm thấy đơn hàng, từ chối thao tác theo quy tắc domain, hoặc gặp lỗi khi gọi database. Muốn hiểu hệ thống, cần quan sát **kết quả nghiệp vụ**, **thời gian xử lý** và **lỗi** ở các ranh giới.

Ba tín hiệu bổ sung cho nhau:

- **Metrics:** số lần chạy, tỷ lệ từng outcome, latency và số lỗi theo thời gian. Dùng để phát hiện xu hướng, đặt alert và theo dõi SLI/SLO.
- **Logs:** sự kiện có ngữ cảnh để điều tra một lần xử lý cụ thể.
- **Traces:** chuỗi span cho thấy request đi qua HTTP, use case, repository, database hoặc dịch vụ ngoài như thế nào.

```mermaid
flowchart LR
    HTTP["HTTP inbound adapter"]
    UC["Application use case"]
    PORT["Output port"]
    DB["Database adapter"]
    STORE[("Database")]
    HTTP --> UC --> PORT --> DB --> STORE
    HTTP -. server metrics / span .-> OBS["Metrics, logs, traces"]
    UC -. outcome / duration / error .-> OBS
    DB -. dependency duration / error .-> OBS
```

Bài thuộc chương **Quan sát hệ thống** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới việc tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể chọn metric cho outcome/latency/error, đặt instrumentation ở application và adapter boundary, nối log với trace, tránh metric cardinality cao và kiểm thử instrumentation bằng registry trong memory.

## 2. Định nghĩa outcome trước khi đo

Ví dụ use case hủy đơn hàng:

| Outcome | Ý nghĩa | Phân loại quan sát |
| --- | --- | --- |
| `success` | Đơn được hủy | Hoàn thành nghiệp vụ |
| `not_found` | Không có đơn mang ID yêu cầu | Kết quả nghiệp vụ không thành công |
| `rejected` | Đơn tồn tại nhưng trạng thái không cho phép hủy | Từ chối theo quy tắc domain |
| `error` | Database, dependency hoặc lỗi không dự kiến | Lỗi kỹ thuật |

Không gộp mọi trường hợp vào một metric `error`. Một yêu cầu bị từ chối vì đơn đã giao là kết quả nghiệp vụ có thể dự đoán; database timeout là lỗi kỹ thuật cần điều tra. Phân biệt chúng giúp dashboard và alert phản ánh đúng tình trạng dịch vụ.

Chọn một bộ metric nhỏ:

| Metric | Loại | Tags có kiểm soát | Mục đích |
| --- | --- | --- | --- |
| `use_case.executions` | Counter | `use_case`, `outcome` | Số lần chạy theo kết quả |
| `use_case.duration` | Timer | `use_case`, `outcome` | Phân phối thời gian xử lý |
| `adapter.calls` | Counter | `adapter`, `operation`, `outcome` | Số lần gọi dependency |
| `adapter.duration` | Timer | `adapter`, `operation`, `outcome` | Latency tại boundary ngoài |

Timer của Micrometer cũng cung cấp count và total time; counter riêng ở đây giúp dashboard thể hiện rõ số lần thực thi use case. Với latency, theo dõi p50/p95/p99 hoặc histogram thay vì chỉ nhìn trung bình: một số request rất chậm có thể bị che khuất trong average.

## 3. Đặt instrumentation ngoài chính sách nghiệp vụ

Application nên giữ nguyên contract và quy tắc nghiệp vụ. Có thể bọc input port bằng decorator ở adapter/observability layer:

- Inbound adapter gọi input port đã được instrument.
- Decorator đo thời gian, ghi outcome và ném lại exception gốc.
- Interactor vẫn chỉ phụ thuộc output port.
- Composition root nối decorator với interactor và `MeterRegistry`.

Như vậy, Micrometer không trở thành dependency của domain hoặc use case. Lớp ngoài phụ thuộc vào input port ở bên trong, phù hợp Dependency Rule.

### 3.1. Input port và outcome

```java
// example/application/CancelOrderCommand.java
package example.application;

public record CancelOrderCommand(String orderId) {
    public CancelOrderCommand {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Order ID không hợp lệ");
        }
    }
}
```

```java
// example/application/CancelOrderResult.java
package example.application;

public record CancelOrderResult(String orderId, String status) {}
```

```java
// example/application/CancelOrderInputPort.java
package example.application;

public interface CancelOrderInputPort {
    CancelOrderResult execute(CancelOrderCommand command);
}
```

Ví dụ giả định domain/application có hai exception mang ý nghĩa ổn định:

```java
// example/application/OrderNotFound.java
package example.application;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound(String orderId) {
        super("Không tìm thấy đơn hàng");
    }
}
```

```java
// example/domain/OrderCancellationRejected.java
package example.domain;

public final class OrderCancellationRejected extends RuntimeException {
    public OrderCancellationRejected() {
        super("Trạng thái đơn không cho phép hủy");
    }
}
```

```java
// example/domain/Order.java
package example.domain;

public record Order(String id, String status) {
    public Order cancel() {
        if (!"CREATED".equals(status) && !"CONFIRMED".equals(status)) {
            throw new OrderCancellationRejected();
        }
        return new Order(id, "CANCELLED");
    }
}
```

```java
// example/application/OrderRepository.java
package example.application;

import example.domain.Order;

public interface OrderRepository extends OrderReader {
    void save(Order order);
}
```

```java
// example/application/CancelOrderInteractor.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public final class CancelOrderInteractor implements CancelOrderInputPort {
    private final OrderRepository orders;

    public CancelOrderInteractor(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    @Override
    public CancelOrderResult execute(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));
        Order cancelled = order.cancel();
        orders.save(cancelled);
        return new CancelOrderResult(cancelled.id(), cancelled.status());
    }
}
```

Exception thể hiện kết quả theo contract. Không đưa nội dung exception, order ID, customer ID hay thông tin người dùng thành metric tag.

### 3.2. Decorator đo số lần, latency và outcome

Dùng Micrometer Core; với Spring Boot có thể lấy `MeterRegistry` từ Actuator/Micrometer configuration. Đặt decorator trong package adapter, không đặt trong domain:

Ví dụ dependency Gradle cho ứng dụng Spring Boot và test:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}
```

```java
// example/adapter/observability/MeasuredCancelOrderInputPort.java
package example.adapter.observability;

import example.application.CancelOrderCommand;
import example.application.CancelOrderInputPort;
import example.application.CancelOrderResult;
import example.application.OrderNotFound;
import example.domain.OrderCancellationRejected;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;

public final class MeasuredCancelOrderInputPort
        implements CancelOrderInputPort {
    private static final String USE_CASE = "cancel_order";

    private final CancelOrderInputPort delegate;
    private final MeterRegistry metrics;

    public MeasuredCancelOrderInputPort(
            CancelOrderInputPort delegate, MeterRegistry metrics) {
        this.delegate = Objects.requireNonNull(delegate);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public CancelOrderResult execute(CancelOrderCommand command) {
        Timer.Sample sample = Timer.start(metrics);
        String outcome = "error";
        try {
            CancelOrderResult result = delegate.execute(command);
            outcome = "success";
            return result;
        } catch (OrderNotFound ex) {
            outcome = "not_found";
            throw ex;
        } catch (OrderCancellationRejected ex) {
            outcome = "rejected";
            throw ex;
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            metrics.counter(
                    "use_case.executions",
                    "use_case", USE_CASE,
                    "outcome", outcome).increment();
            sample.stop(metrics.timer(
                    "use_case.duration",
                    "use_case", USE_CASE,
                    "outcome", outcome));
        }
    }
}
```

Decorator không nuốt exception: caller vẫn nhận đúng lỗi mà interactor ném ra. `outcome` chỉ nhận bốn giá trị cố định, nên số time series bị giới hạn. `Timer.Sample` bắt đầu trước khi gọi delegate và dừng trong `finally`, vì vậy cả success lẫn failure đều được đo.

Trong hệ thống lớn, chuẩn hóa danh sách outcome/error category dùng chung để dashboard không xuất hiện các tag gần giống nhau như `not-found`, `not_found` và `missing`.

## 4. Đo thêm tại outbound adapter boundary

Metric use case cho biết toàn bộ nghiệp vụ mất bao lâu. Nó không tự chỉ ra thời gian nằm ở database, cache hay API ngoài. Bọc output port ở adapter để đo riêng dependency:

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

public interface OrderReader {
    Optional<Order> findById(String orderId);
}
```

```java
// example/adapter/observability/MeasuredOrderReader.java
package example.adapter.observability;

import example.application.OrderReader;
import example.domain.Order;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.Optional;

public final class MeasuredOrderReader implements OrderReader {
    private final OrderReader delegate;
    private final MeterRegistry metrics;

    public MeasuredOrderReader(OrderReader delegate, MeterRegistry metrics) {
        this.delegate = Objects.requireNonNull(delegate);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public Optional<Order> findById(String orderId) {
        Timer.Sample sample = Timer.start(metrics);
        String outcome = "error";
        try {
            Optional<Order> result = delegate.findById(orderId);
            outcome = result.isPresent() ? "found" : "not_found";
            return result;
        } catch (RuntimeException ex) {
            outcome = "error";
            throw ex;
        } finally {
            metrics.counter(
                    "adapter.calls",
                    "adapter", "order_reader",
                    "operation", "find_by_id",
                    "outcome", outcome).increment();
            sample.stop(metrics.timer(
                    "adapter.duration",
                    "adapter", "order_reader",
                    "operation", "find_by_id",
                    "outcome", outcome));
        }
    }
}
```

`not_found` ở adapter mô tả kết quả truy vấn rỗng; nó không nhất thiết là lỗi kỹ thuật. Nếu adapter gọi nhiều database hoặc API khác nhau, dùng tên adapter/operation cố định để phân biệt. Không thêm URL đầy đủ, SQL, order ID hoặc tên bảng theo từng tenant vào tags.

### 4.1. Nối decorator tại composition root

Composition root là nơi duy nhất cần biết implementation cụ thể và decorator:

```java
// example/bootstrap/ObservabilityConfiguration.java
package example.bootstrap;

import example.adapter.observability.MeasuredCancelOrderInputPort;
import example.application.CancelOrderInputPort;
import example.application.CancelOrderInteractor;
import example.application.OrderRepository;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class ObservabilityConfiguration {
    @Bean
    CancelOrderInputPort cancelOrderInputPort(
            OrderRepository orders, MeterRegistry metrics) {
        CancelOrderInputPort interactor = new CancelOrderInteractor(orders);
        return new MeasuredCancelOrderInputPort(interactor, metrics);
    }
}
```

`CancelOrderInteractor` và `OrderRepository` là contract/implementation của module application. Ví dụ này chỉ minh họa điểm nối decorator; cấu hình production phải đăng ký đúng repository adapter và tránh khai báo thêm một bean `CancelOrderInputPort` thứ hai gây mơ hồ.

## 5. Trace và log để lần theo một request

Metrics cho biết **điều gì đang xảy ra trên diện rộng**; trace và log giúp trả lời **một request cụ thể đã đi qua đâu**.

Một trace thường có các span:

1. HTTP server span tại inbound adapter.
2. Use case span khi chạy application interactor.
3. Database/client span tại outbound adapter.
4. Remote service hoặc messaging span nếu use case phát sinh lời gọi ngoài.

Giữ trace context xuyên các lời gọi bằng instrumentation/propagation của hệ thống (ví dụ W3C Trace Context với `traceparent`). Khi publish message, inject trace context vào message headers; consumer extract context để trace tiếp tục qua bất đồng bộ. Không tự tạo một trace ID mới ở mỗi adapter vì sẽ mất liên kết giữa các span.

Log có cấu trúc tại các mốc có ích:

```json
{
  "event": "use_case.completed",
  "use_case": "cancel_order",
  "outcome": "rejected",
  "duration_ms": 18,
  "trace_id": "trace-id-from-context"
}
```

Đây là ví dụ minh họa; `trace_id` phải lấy từ tracing context hiện tại, không tự sinh một giá trị giả. Log lỗi kỹ thuật với stack trace ở boundary phù hợp; không log toàn bộ request body, access token, secret, dữ liệu thanh toán hoặc exception message có thể chứa thông tin nhạy cảm.

Không đưa `trace_id`, `span_id`, order ID, user ID, email hoặc request ID vào metric labels. Những giá trị có vô số khả năng sẽ tạo **high cardinality**, làm tăng bộ nhớ/time series và khiến hệ thống metrics khó vận hành. Chúng phù hợp hơn trong logs/traces có chính sách lưu trữ và kiểm soát truy cập.

## 6. Chọn chỉ số và đặt alert có ý nghĩa

Với mỗi use case, bắt đầu bằng các câu hỏi:

- Bao nhiêu lần được gọi trong một khoảng thời gian?
- Bao nhiêu phần trăm thành công, bị từ chối, không tìm thấy hoặc lỗi kỹ thuật?
- p95/p99 latency có vượt mục tiêu không?
- Boundary nào chiếm nhiều thời gian nhất?
- Lỗi dependency có tăng cùng thời điểm với lỗi use case không?

| Quan sát | Có thể chỉ ra | Bước điều tra |
| --- | --- | --- |
| Use case latency tăng, adapter latency ổn định | Logic, lock hoặc xử lý trong application chậm | Xem trace span nội bộ và profiling |
| Use case và database adapter cùng chậm | Database hoặc query là bottleneck | Kiểm tra query, connection pool, lock và DB telemetry |
| Tỷ lệ `rejected` tăng, latency bình thường | Dữ liệu/trạng thái nghiệp vụ thay đổi hoặc client gọi sai | Phân tích outcome theo loại thao tác và log đã lọc |
| Tỷ lệ `error` tăng cùng dependency timeout | Hệ thống phụ thuộc đang suy giảm | Xem trace và metric của dependency |
| p99 tăng nhưng p50 ổn định | Một nhóm nhỏ request bị chậm | Phân tích trace mẫu và phân phối payload đã ẩn danh |

Đừng đặt alert chỉ dựa vào một spike ngắn. Kết hợp error rate, latency và cửa sổ thời gian phù hợp với SLO. Outcome `rejected`/`not_found` chỉ nên bị coi là lỗi nếu hợp đồng sản phẩm quy định đó là bất thường.

## 7. Kiểm thử instrumentation với SimpleMeterRegistry

Test decorator bằng `SimpleMeterRegistry` để kiểm tra counter, timer và tag mà không cần Prometheus server hay Spring context.

### 7.1. Test success, rejection và technical error

```java
// test/example/adapter/observability/MeasuredCancelOrderInputPortTest.java
package example.adapter.observability;

import example.application.CancelOrderCommand;
import example.application.CancelOrderInputPort;
import example.application.CancelOrderResult;
import example.application.OrderNotFound;
import example.domain.OrderCancellationRejected;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MeasuredCancelOrderInputPortTest {
    private static final CancelOrderCommand COMMAND =
            new CancelOrderCommand("O-100");

    @Test
    void recordsSuccessfulExecutionAndDuration() {
        var registry = new SimpleMeterRegistry();
        CancelOrderInputPort delegate =
                command -> new CancelOrderResult(command.orderId(), "CANCELLED");
        var measured = new MeasuredCancelOrderInputPort(delegate, registry);

        CancelOrderResult result = measured.execute(COMMAND);

        assertEquals("CANCELLED", result.status());
        assertEquals(1.0, registry.counter(
                "use_case.executions",
                "use_case", "cancel_order",
                "outcome", "success").count());
        assertEquals(1L, registry.timer(
                "use_case.duration",
                "use_case", "cancel_order",
                "outcome", "success").count());
        registry.close();
    }

    @Test
    void recordsBusinessRejectionAndRethrowsOriginalException() {
        var registry = new SimpleMeterRegistry();
        var expected = new OrderCancellationRejected();
        CancelOrderInputPort delegate = command -> { throw expected; };
        var measured = new MeasuredCancelOrderInputPort(delegate, registry);

        OrderCancellationRejected actual = assertThrows(
                OrderCancellationRejected.class,
                () -> measured.execute(COMMAND));

        assertSame(expected, actual);
        assertEquals(1.0, registry.counter(
                "use_case.executions",
                "use_case", "cancel_order",
                "outcome", "rejected").count());
        assertEquals(1L, registry.timer(
                "use_case.duration",
                "use_case", "cancel_order",
                "outcome", "rejected").count());
        registry.close();
    }

    @Test
    void recordsMissingOrderSeparatelyFromTechnicalError() {
        var registry = new SimpleMeterRegistry();
        CancelOrderInputPort delegate =
                command -> { throw new OrderNotFound(command.orderId()); };
        var measured = new MeasuredCancelOrderInputPort(delegate, registry);

        assertThrows(OrderNotFound.class, () -> measured.execute(COMMAND));

        assertEquals(1.0, registry.counter(
                "use_case.executions",
                "use_case", "cancel_order",
                "outcome", "not_found").count());
        assertEquals(0.0, registry.counter(
                "use_case.executions",
                "use_case", "cancel_order",
                "outcome", "error").count());
        registry.close();
    }

    @Test
    void recordsUnexpectedFailureAndRethrowsIt() {
        var registry = new SimpleMeterRegistry();
        var expected = new IllegalStateException("database unavailable");
        CancelOrderInputPort delegate = command -> { throw expected; };
        var measured = new MeasuredCancelOrderInputPort(delegate, registry);

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> measured.execute(COMMAND));

        assertSame(expected, actual);
        assertEquals(1L, registry.timer(
                "use_case.duration",
                "use_case", "cancel_order",
                "outcome", "error").count());
        registry.close();
    }
}
```

Các test xác nhận instrumentation không đổi kết quả hoặc thay exception của use case, đồng thời mỗi nhánh được ghi bằng outcome riêng. Có thể thêm assertion `totalTime` hoặc histogram khi test cấu hình percentile; không nên assert một duration chính xác vì thời gian chạy phụ thuộc môi trường.

### 7.2. Test adapter boundary

```java
// test/example/adapter/observability/MeasuredOrderReaderTest.java
package example.adapter.observability;

import example.application.OrderReader;
import io.micrometer.core.instrument.simple.SimpleMeterRegistry;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MeasuredOrderReaderTest {
    @Test
    void recordsEmptyLookupAtRepositoryBoundary() {
        var registry = new SimpleMeterRegistry();
        OrderReader delegate = id -> Optional.empty();
        var measured = new MeasuredOrderReader(delegate, registry);

        assertTrue(measured.findById("O-404").isEmpty());
        assertEquals(1.0, registry.counter(
                "adapter.calls",
                "adapter", "order_reader",
                "operation", "find_by_id",
                "outcome", "not_found").count());
        assertEquals(1L, registry.timer(
                "adapter.duration",
                "adapter", "order_reader",
                "operation", "find_by_id",
                "outcome", "not_found").count());
        registry.close();
    }

    @Test
    void recordsDependencyFailureAndPropagatesIt() {
        var registry = new SimpleMeterRegistry();
        var expected = new IllegalStateException("database unavailable");
        OrderReader delegate = id -> { throw expected; };
        var measured = new MeasuredOrderReader(delegate, registry);

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> measured.findById("O-500"));

        assertSame(expected, actual);
        assertEquals(1L, registry.timer(
                "adapter.duration",
                "adapter", "order_reader",
                "operation", "find_by_id",
                "outcome", "error").count());
        registry.close();
    }
}
```

Hai test xác nhận adapter phân biệt kết quả truy vấn rỗng với dependency failure và không thay exception gốc. Chúng không kiểm tra SQL; integration test riêng mới xác nhận query/database thực tế.

## 8. Lỗi thường gặp

| Phản mẫu | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ đo HTTP status | Không thấy outcome nghiệp vụ hoặc lỗi ở dependency | Đo tại input port và outbound boundary |
| Gộp rejection với exception kỹ thuật | Alert báo sai và khó hiểu sản phẩm | Dùng outcome category rõ ràng |
| Tag bằng order/user/trace ID | Cardinality tăng không giới hạn | Chỉ dùng dimension có tập giá trị nhỏ |
| Ghi toàn bộ payload vào log | Có thể lộ PII/secret | Log event type, outcome và ID đã được phê duyệt |
| Chỉ nhìn average latency | Che khuất request chậm ở tail | Theo dõi p95/p99 và histogram |
| Tạo trace ID riêng ở mỗi adapter | Mất liên kết giữa các span | Propagate context xuyên HTTP/message |
| Instrument domain bằng framework API | Domain bị phụ thuộc hạ tầng | Dùng decorator ở adapter/composition root |
| Nuốt exception để metric không báo lỗi | Caller tưởng xử lý thành công | Ghi metric rồi ném lại exception gốc |

## 9. Checklist triển khai

1. Mỗi use case có outcome thành công, từ chối, không tìm thấy và lỗi kỹ thuật được định nghĩa rõ?
2. Có counter/timer cho số lần thực thi và latency?
3. Có metric riêng tại repository/client boundary để định vị bottleneck?
4. Tags chỉ dùng giá trị cố định, không chứa ID hoặc dữ liệu người dùng?
5. Decorator giữ nguyên result và rethrow exception gốc?
6. Trace context đi xuyên inbound, use case và outbound adapter?
7. Logs có cấu trúc, correlation/trace ID và không chứa secret/PII không cần thiết?
8. Dashboard theo dõi p95/p99, error rate và outcome nghiệp vụ?
9. Unit test dùng `SimpleMeterRegistry` kiểm tra success/rejection/not-found/error?
10. Integration/production telemetry xác nhận instrumentation của database và remote client?

## 10. Bài tập tự đánh giá

**Bài tập A — Phân loại outcome.** Đơn đã giao nên được gắn outcome `error` hay `rejected` khi khách yêu cầu hủy?

*Gợi ý:* Đây là `rejected` theo quy tắc nghiệp vụ; không đồng nhất với lỗi database.

**Bài tập B — Cardinality.** Vì sao không thêm `order_id` và `trace_id` làm metric tag?

*Gợi ý:* Hai giá trị có thể gần như duy nhất cho mỗi request, làm tăng số time series. Đưa chúng vào log/trace.

**Bài tập C — Tìm bottleneck.** Use case p95 tăng nhưng database adapter p95 không đổi. Nên xem thêm dữ liệu nào?

*Gợi ý:* Trace spans và thời gian xử lý nội bộ giữa các boundary; xem lock, CPU hoặc logic ứng dụng.

**Bài tập D — Exception.** Decorator đo lỗi rồi trả `null` để request không thất bại. Vì sao sai?

*Gợi ý:* Nó thay đổi contract và che lỗi với caller. Ghi nhận telemetry rồi ném lại exception gốc.

## 11. Ghi nhớ

**Đo observability ở boundary giúp biết use case đã cho kết quả gì, mất bao lâu và lỗi xuất hiện ở đâu.** Metrics tổng hợp outcome/latency/error; logs lưu ngữ cảnh có cấu trúc; traces nối các span từ inbound adapter qua use case tới dependency.

Đặt instrumentation bằng decorator ở vòng ngoài để domain/application không phụ thuộc Micrometer hoặc tracing framework. Dùng outcome và tags có cardinality thấp, giữ nguyên result/exception, truyền trace context xuyên boundary và kiểm thử metric bằng registry trong memory. Khi đó dashboard phản ánh cả sức khỏe kỹ thuật lẫn kết quả nghiệp vụ mà không làm rò rỉ dữ liệu hoặc phá vỡ Dependency Rule.
