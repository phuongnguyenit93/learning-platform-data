# Thu thập sự kiện và xác nhận nội dung được công bố

## Mục tiêu học tập

Một unit test dùng Mockito có thể xác nhận rằng SUT gọi `publisher.publish(...)`. Nhưng **có lời gọi publish** chưa đồng nghĩa với **sự kiện chứa dữ liệu đúng**. Ví dụ, service có thể gửi đúng một sự kiện nhưng đặt sai mã đơn hàng, tổng tiền, thời điểm, loại sự kiện hoặc danh sách sản phẩm. Khi business logic tạo payload động, ta cần **thu thập đối số thực sự được gửi** và kiểm tra các trường theo hợp đồng.

Trong chương **Thực hành tổng hợp** của module test double và Mockito, bài học này kết hợp stubbing, argument matcher, `verify`, `ArgumentCaptor`, fake có trạng thái, JUnit 5 và thiết kế dễ kiểm thử để giải quyết một bài toán hoàn chỉnh:

- Dùng `ArgumentCaptor<OrderEvent>` và `@Captor` để thu thập sự kiện đi qua một mock publisher.
- Phân biệt **`verify(publisher).publish(expected)`** với **capture để kiểm tra nội dung** khi payload được tạo trong SUT.
- Sử dụng `getValue()` cho một sự kiện và `getAllValues()` cho nhiều sự kiện, hiểu ý nghĩa **thứ tự invocation**.
- Kiểm tra loại sự kiện, event ID, order ID, customer ID, danh sách item, tổng tiền và `occurredAt`.
- Dùng `Clock.fixed(...)` và `Supplier<String>` để điều khiển thời gian/ID, tránh test phụ thuộc đồng hồ thật hoặc UUID ngẫu nhiên.
- Kết hợp **fake repository** giữ trạng thái với **Mockito mock cho payment gateway và event publisher**.
- Kiểm thử trường hợp thành công, replay thanh toán, trùng order ID, validation thất bại, lỗi payment và lỗi publish.
- Tạo một **collecting fake publisher** đơn giản khi mục tiêu là quan sát một luồng sự kiện qua nhiều bước.
- Hiểu khi nào `InOrder` có ích, khi nào việc kiểm tra thứ tự/chi tiết tương tác làm test dễ vỡ.
- Phân biệt **event được gửi cho mock** với **event đã đến message broker hoặc consumer thật**; nhận ra giới hạn transaction, outbox, async và concurrency.

Ví dụ sử dụng **Java 17+, JUnit Jupiter 5, Mockito với MockitoExtension**. Các type chính được khai báo đầy đủ trong bài. Đây là kiểm thử logic trên **SUT thật**; không khởi động Spring Context, không kết nối database hoặc broker thật.

## 1. Yêu cầu nghiệp vụ cần bảo vệ

Ta xét một workflow đơn hàng nhỏ có hai bước:

1. **`place(command)`**: tạo đơn hàng ở trạng thái `PLACED` và công bố `OrderPlaced`.
2. **`pay(orderId)`**: thu tiền qua payment port, chuyển đơn sang `PAID` và công bố `OrderPaid`.

Quy tắc:

- Mã đơn, mã khách hàng và danh sách hàng phải hợp lệ.
- Tổng tiền bằng tổng `quantity × unitPriceCents`, dùng phép toán phát hiện overflow.
- Cùng một order ID không được tạo hai đơn mới.
- Thanh toán thành công chỉ được công bố `OrderPaid` **sau khi payment port được gọi thành công**.
- Gọi `pay` lần thứ hai cho đơn đã `PAID` trả trạng thái hiện có, **không charge hoặc publish lại**.
- Nếu payment thất bại thì **không** tạo `OrderPaid`.
- Nếu publisher thất bại, unit test phải phản ánh lỗi và trạng thái hiện có; không được tự tuyên bố workflow đã rollback.

### Những gì một event cần chứa

| Trường | `OrderPlaced` | `OrderPaid` | Ý nghĩa |
|---|---|---|---|
| `eventId` | Có | Có | Mã định danh mỗi lần công bố |
| `orderId` | Có | Có | Khóa liên kết sự kiện với đơn hàng |
| `customerId` | Có | Không trong ví dụ | Bên nhận có thể cần biết chủ đơn |
| `lines` | Có | Không trong ví dụ | Snapshot các sản phẩm đã đặt |
| `totalCents` | Có | Có | Tổng tiền theo đơn vị cents |
| `occurredAt` | Có | Có | Thời điểm xảy ra sự kiện trong workflow |

Đây là một **hợp đồng mẫu**. Event production có thể cần thêm `schemaVersion`, correlation ID, tenant ID hoặc dữ liệu theo nhu cầu consumer. Chỉ nên công bố dữ liệu thực sự cần; **không đưa thông tin thẻ thanh toán, token hay secret vào event**.

## 2. Phân biệt các mức bằng chứng kiểm thử

| Phép kiểm tra | Bằng chứng nhận được | Điều chưa chứng minh |
|---|---|---|
| `verify(publisher).publish(any())` | Có một lời gọi khớp matcher | Payload đúng từng trường |
| `verify(publisher).publish(expected)` | Event bằng `expected` theo `equals` | Broker/consumer nhận sự kiện |
| `ArgumentCaptor` + assertion | Object SUT thực sự gửi tới publisher, kiểm tra chi tiết | Event được serialize và truyền thành công |
| Collecting fake publisher | Danh sách sự kiện mà SUT gửi cho fake | Message broker hoạt động thật |
| Contract/integration test | Adapter/serialization/broker theo môi trường thực | Không tự thay unit test các nhánh nghiệp vụ |

Một unit test chất lượng thường kết hợp **assert kết quả nghiệp vụ** và **kiểm tra sự kiện phát ra**. Nếu chỉ verify một lời gọi chung chung, sự kiện có thể thiếu dữ liệu quan trọng mà test vẫn PASS.

## 3. Mô hình dữ liệu và domain event

Dùng Java `record` để dữ liệu có semantics so sánh theo giá trị:

```java
import java.time.Instant;
import java.util.List;

record OrderLine(
    String sku,
    int quantity,
    long unitPriceCents
) {}

record PlaceOrder(
    String orderId,
    String customerId,
    List<OrderLine> lines
) {}

enum OrderStatus {
    PLACED,
    PAID
}

record Order(
    String orderId,
    String customerId,
    long totalCents,
    OrderStatus status
) {}
```

Để có hai loại sự kiện trên một port, dùng `sealed interface` của Java 17:

```java
import java.time.Instant;
import java.util.List;

sealed interface OrderEvent
        permits OrderPlaced, OrderPaid {
    String eventId();
    String orderId();
    Instant occurredAt();
}

record OrderPlaced(
    String eventId,
    String orderId,
    String customerId,
    List<OrderLine> lines,
    long totalCents,
    Instant occurredAt
) implements OrderEvent {
    public OrderPlaced {
        // Snapshot immutable, tránh caller sửa List sau publish.
        lines = List.copyOf(lines);
    }
}

record OrderPaid(
    String eventId,
    String orderId,
    long totalCents,
    Instant occurredAt
) implements OrderEvent {}
```

**Tại sao `OrderPlaced` sao chép `lines`?** Nếu event chỉ giữ tham chiếu tới một `ArrayList` mutable của caller, nội dung sự kiện có thể thay đổi **sau khi đã gọi publish**. `List.copyOf` tạo snapshot không thể chỉnh sửa qua list đó và đủ phù hợp vì `OrderLine` cũng là record chứa các giá trị bất biến.

`PlaceOrder` là input record chứa list được caller truyền vào. SUT sẽ validate trước khi tạo sự kiện; ví dụ này không dùng command như dữ liệu dùng chung giữa nhiều thread. Nếu cần snapshot input ngay lúc nhận request, production có thể bổ sung defensive copy ở boundary.

## 4. Khai báo các dependency ports

```java
import java.util.Optional;

interface OrderRepository {
    Optional<Order> findById(String orderId);
    void insert(Order order);
    void update(Order order);
}

interface PaymentGateway {
    void capture(String orderId, long totalCents);
}

interface EventPublisher {
    void publish(OrderEvent event);
}
```

`OrderRepository` quản lý trạng thái đơn, `PaymentGateway` là side effect thu tiền, còn `EventPublisher` là **điểm phát sự kiện**.

Trong test:

- Repository có thể dùng **fake in-memory**, vì bài thực hành kiểm thử một luồng `place → pay → pay lại` và cần giữ trạng thái.
- Payment gateway dùng **Mockito mock**, để không charge thật và quan sát số lần capture.
- Event publisher dùng **Mockito mock** để capture đối số hoặc một **collecting fake** nếu muốn đọc danh sách event như một stream.

Không mock `OrderWorkflowService`: chính nó chứa quy tắc cần kiểm tra.

## 5. SUT thật: tạo đơn và phát hai loại sự kiện

```java
import java.time.Clock;
import java.util.List;
import java.util.Objects;
import java.util.function.Supplier;

final class OrderWorkflowService {
    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final EventPublisher publisher;
    private final Clock clock;
    private final Supplier<String> eventIds;

    OrderWorkflowService(
            OrderRepository orders,
            PaymentGateway payments,
            EventPublisher publisher,
            Clock clock,
            Supplier<String> eventIds) {
        this.orders = Objects.requireNonNull(orders);
        this.payments = Objects.requireNonNull(payments);
        this.publisher = Objects.requireNonNull(publisher);
        this.clock = Objects.requireNonNull(clock);
        this.eventIds = Objects.requireNonNull(eventIds);
    }

    Order place(PlaceOrder command) {
        validate(command);

        long totalCents = 0L;
        for (OrderLine line : command.lines()) {
            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(),
                (long) line.quantity()
            );
            totalCents = Math.addExact(
                totalCents, lineTotal
            );
        }

        if (orders.findById(command.orderId()).isPresent()) {
            throw new IllegalStateException("Order already exists");
        }

        Order created = new Order(
            command.orderId(),
            command.customerId(),
            totalCents,
            OrderStatus.PLACED
        );

        orders.insert(created);

        publisher.publish(new OrderPlaced(
            eventIds.get(),
            created.orderId(),
            created.customerId(),
            command.lines(),
            created.totalCents(),
            clock.instant()
        ));

        return created;
    }

    Order pay(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Invalid order ID");
        }

        Order current = orders.findById(orderId)
            .orElseThrow(() ->
                new IllegalArgumentException("Order not found")
            );

        if (current.status() == OrderStatus.PAID) {
            return current; // Replay an toàn trong luồng tuần tự.
        }

        payments.capture(
            current.orderId(),
            current.totalCents()
        );

        Order paid = new Order(
            current.orderId(),
            current.customerId(),
            current.totalCents(),
            OrderStatus.PAID
        );

        orders.update(paid);

        publisher.publish(new OrderPaid(
            eventIds.get(),
            paid.orderId(),
            paid.totalCents(),
            clock.instant()
        ));

        return paid;
    }

    private void validate(PlaceOrder command) {
        if (command == null
                || command.orderId() == null
                || command.orderId().isBlank()
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.lines() == null
                || command.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid order");
        }

        for (OrderLine line : command.lines()) {
            if (line == null
                    || line.sku() == null
                    || line.sku().isBlank()
                    || line.quantity() <= 0
                    || line.unitPriceCents() <= 0) {
                throw new IllegalArgumentException(
                    "Invalid order line"
                );
            }
        }
    }
}
```

Các quyết định cần chú ý:

1. **Validation** và tính toán chạy trên SUT thật.
2. `Math.multiplyExact`/`Math.addExact` tránh tràn số âm thầm. Với overflow, `ArithmeticException` xảy ra trước khi repository bị ghi hoặc event được tạo.
3. `eventIds` và `clock` được **inject**, giúp test kiểm soát các giá trị nếu chúng là một phần payload.
4. `OrderPlaced` được tạo **sau khi gọi `insert`**, `OrderPaid` sau `capture` và `update`.
5. Nếu publisher ném lỗi sau khi repository đã thay đổi, mã mẫu **không tự rollback**. Đây là một giới hạn cần test và có thể phải xử lý bằng transaction/outbox trong production.
6. Kiểm tra trùng ID và replay thanh toán chỉ minh họa luồng **tuần tự**. Không suy ra tính atomic trong concurrency.

## 6. Fake repository nhỏ để thử nhiều bước

Một Mockito mock repository trả `Optional.empty()` ở mọi lần đọc nếu không được stub theo trạng thái. Để giữ đúng quan hệ giữa `insert`, `update` và `findById`, tạo fake:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

final class InMemoryOrderRepository
        implements OrderRepository {
    private final Map<String, Order> state = new HashMap<>();

    @Override
    public Optional<Order> findById(String orderId) {
        return Optional.ofNullable(state.get(orderId));
    }

    @Override
    public void insert(Order order) {
        Objects.requireNonNull(order);
        if (state.putIfAbsent(order.orderId(), order) != null) {
            throw new IllegalStateException("Duplicate order ID");
        }
    }

    @Override
    public void update(Order order) {
        Objects.requireNonNull(order);
        if (!state.containsKey(order.orderId())) {
            throw new IllegalStateException("Missing order");
        }
        state.put(order.orderId(), order);
    }

    int size() {
        return state.size();
    }
}
```

Fake thực hiện **đúng vài quy tắc của port**, không giả lập SQL, database transaction, version checking hay locking. Vì chỉ dựa trên `HashMap`, nó không được thiết kế để bảo đảm concurrency.

### Vì sao dùng fake thay chuỗi `thenReturn`?

Nếu dùng:

```java
when(orders.findById("ORD-7"))
    .thenReturn(
        Optional.empty(),
        Optional.of(placedOrder),
        Optional.of(paidOrder)
    );
```

test phụ thuộc chính xác **số lần đọc**. Khi SUT đọc thêm để log/kiểm tra, phản hồi có thể chuyển sang trạng thái tiếp theo quá sớm. Fake trả theo **state thực sự đã insert/update**, nên phù hợp hơn với test tích hợp nhiều bước.

Nếu một test chỉ cần một lần đọc hiện trạng, mock/stub đơn giản vẫn hợp lý; không bắt buộc dùng fake cho mọi repository.

## 7. Fixture JUnit 5: mock, fake, Clock và ID cố định

Tạo fixture dùng trong các test bên dưới:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderWorkflowServiceEventsTest {
    @Mock PaymentGateway payments;
    @Mock EventPublisher publisher;

    @Captor ArgumentCaptor<OrderEvent> eventCaptor;

    private InMemoryOrderRepository orders;
    private OrderWorkflowService service;
    private Instant frozen;
    private AtomicInteger eventSequence;

    @BeforeEach
    void setUp() {
        orders = new InMemoryOrderRepository();
        frozen = Instant.parse("2026-01-02T03:04:05Z");
        eventSequence = new AtomicInteger();

        service = new OrderWorkflowService(
            orders,
            payments,
            publisher,
            Clock.fixed(frozen, ZoneOffset.UTC),
            () -> "EVT-" + eventSequence.incrementAndGet()
        );
    }

    private PlaceOrder sampleCommand() {
        return new PlaceOrder(
            "ORD-7",
            "CUS-3",
            List.of(
                new OrderLine("SKU-A", 2, 2_000L),
                new OrderLine("SKU-B", 1, 1_500L)
            )
        );
    }

    // Thêm các @Test ở mục 8–14 vào class này.
}
```

**Vì sao cấu hình này giúp test đáng tin cậy?**

- `@ExtendWith(MockitoExtension.class)` khởi tạo `@Mock` và `@Captor` trước mỗi test.
- Fake repository mới được tạo ở `@BeforeEach`, tránh trạng thái rò giữa các test.
- `Clock.fixed(...)` đưa ra cùng một `Instant` xác định; không cần `Thread.sleep`.
- `AtomicInteger` dùng làm **nguồn ID giả chỉ trong test**: `"EVT-1"`, `"EVT-2"`. Nó không đại diện cho chiến lược tạo ID production.
- Test chỉ stub những dependency cần phản hồi. `PaymentGateway.capture` trả `void`; Mockito mock mặc định **không thực hiện charge thật**, nên happy-path test không cần `doNothing(...)`.

## 8. Bài thực hành 1: thu một sự kiện bằng `@Captor`

Thêm phương thức sau vào `OrderWorkflowServiceEventsTest`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void publishesFullOrderPlacedPayload() {
    Order created = service.place(sampleCommand());

    assertEquals(
        new Order("ORD-7", "CUS-3", 5_500L, OrderStatus.PLACED),
        created
    );
    assertEquals(1, orders.size());
    verifyNoInteractions(payments);

    // Thu object SUT thực sự đưa vào EventPublisher.publish.
    verify(publisher).publish(eventCaptor.capture());

    OrderPlaced published = assertInstanceOf(
        OrderPlaced.class,
        eventCaptor.getValue()
    );

    assertEquals("EVT-1", published.eventId());
    assertEquals("ORD-7", published.orderId());
    assertEquals("CUS-3", published.customerId());
    assertEquals(5_500L, published.totalCents());
    assertEquals(frozen, published.occurredAt());
    assertEquals(
        sampleCommand().lines(),
        published.lines()
    );
}
```

Đây là **trọng tâm của bài học**:

1. `verify(publisher).publish(eventCaptor.capture())` khai báo một verification trên **mock publisher**.
2. `capture()` đóng vai trò argument matcher để ghi lại **đối số của lời gọi khớp**.
3. `getValue()` trả đối số được capture; ở kịch bản chỉ có một event, đó là event duy nhất.
4. `assertInstanceOf(OrderPlaced.class, ...)` kiểm tra đúng loại và trả về giá trị đã được cast theo kiểu.
5. Assert từng trường giúp phát hiện payload sai dù publish đã được gọi.
6. Assert trên `Order` trả về và fake state bảo vệ logic ngoài việc tạo event.

**Lưu ý:** gọi `eventCaptor.capture()` khi `verify`, **không phải một lời gọi bên trong production code**. Captor chỉ quan sát cuộc gọi đã xảy ra trên Mockito mock.

## 9. Khi nào direct `verify(expected)` rõ ràng hơn captor?

Vì `OrderPlaced` là `record`, Java tự cung cấp `equals` theo giá trị cho các trường. Với `Clock` và ID generator cố định, có thể xây expected event trực tiếp:

```java
OrderPlaced expected = new OrderPlaced(
    "EVT-1",
    "ORD-7",
    "CUS-3",
    sampleCommand().lines(),
    5_500L,
    frozen
);

service.place(sampleCommand());

verify(publisher).publish(expected);
```

Đoạn này là **phần thân một test** sử dụng fixture mục 7.

Đây thường là cách ngắn nhất khi:

- Event có `equals` đúng nghĩa; `record` phù hợp.
- Mọi giá trị thời gian và ID đều có thể điều khiển.
- Hợp đồng yêu cầu **toàn bộ payload** bằng nhau, không chỉ một vài trường.

**Dùng captor khi** payload có trường động, cần kiểm tra nhiều event, hoặc cần assertion chuyên biệt như quan hệ giữa các trường. Không dùng captor chỉ vì “đã học `ArgumentCaptor`” nếu `verify(expected)` đã rõ ràng và đầy đủ.

## 10. Bài thực hành 2: thu hai sự kiện bằng `getAllValues()`

Bây giờ thực hiện **place → pay** trên cùng SUT thật và fake repository:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.util.List;
import org.junit.jupiter.api.Test;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void publishesPlacedThenPaidWithCorrectContent() {
    Order placed = service.place(sampleCommand());
    Order paid = service.pay("ORD-7");

    assertEquals(OrderStatus.PLACED, placed.status());
    assertEquals(OrderStatus.PAID, paid.status());
    assertEquals(
        OrderStatus.PAID,
        orders.findById("ORD-7").orElseThrow().status()
    );

    verify(payments).capture("ORD-7", 5_500L);

    // Cả hai event đi qua cùng một method publish(OrderEvent).
    verify(publisher, times(2))
        .publish(eventCaptor.capture());

    List<OrderEvent> published =
        eventCaptor.getAllValues();

    assertEquals(
        List.of(
            new OrderPlaced(
                "EVT-1",
                "ORD-7",
                "CUS-3",
                sampleCommand().lines(),
                5_500L,
                frozen
            ),
            new OrderPaid(
                "EVT-2",
                "ORD-7",
                5_500L,
                frozen
            )
        ),
        published
    );
}
```

Ở đây:

- `times(2)` kiểm tra có **đúng hai lần gọi `publish`** vì mọi lời gọi tới phương thức này nhận `OrderEvent` và captor khớp chúng.
- `getAllValues()` trả **danh sách các đối số được capture** theo thứ tự invocation tương ứng khi verify trên cùng mock.
- Hai record dùng `equals` để kiểm tra đồng thời **số lượng, thứ tự, loại và nội dung**.
- Fake repository xác minh trạng thái cuối là `PAID`, còn mock payment bảo vệ lệnh charge.
- `eventSequence` chỉ tăng khi SUT tạo event; test có thể phát hiện event bị thiếu hoặc thừa bằng danh sách expected.

**Không nên hiểu** thứ tự này là thứ tự consumer nhận message qua broker. Nó chỉ là thứ tự SUT đã gọi **mock publisher** trong test tuần tự.

### `getValue()` khác `getAllValues()`

| API | Mục tiêu | Cẩn thận |
|---|---|---|
| `getValue()` | Lấy giá trị capture gần nhất | Với nhiều invocation có thể bỏ qua những event trước |
| `getAllValues()` | Lấy danh sách giá trị đã capture | Cần verify đúng số lượt và phân biệt thứ tự |
| `ArgumentCaptor.forClass(...)` | Tạo captor bằng Java code | Phù hợp test không dùng `MockitoExtension` |
| `@Captor` | Khai báo captor qua annotation | Cần Mockito init/extension phù hợp |

Nếu đang test **hai event**, chỉ gọi `eventCaptor.getValue()` rồi assert rằng đó là `OrderPaid` sẽ không bảo vệ nội dung `OrderPlaced` đầu tiên.

## 11. `ArgumentCaptor.forClass` khi không dùng annotation

Một cách tương đương cho một test nhỏ:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

ArgumentCaptor<OrderEvent> captor =
    ArgumentCaptor.forClass(OrderEvent.class);

service.place(sampleCommand());

verify(publisher).publish(captor.capture());

OrderPlaced event = org.junit.jupiter.api.Assertions
    .assertInstanceOf(OrderPlaced.class, captor.getValue());

assertEquals("ORD-7", event.orderId());
assertEquals(5_500L, event.totalCents());
```

Đây là **đoạn thân test** sử dụng fixture ở mục 7; có thể thay field `@Captor` bằng biến local. Không cần đồng thời tạo cả hai captor cho cùng một assertion.

### Có nên capture để stub không?

Không. Captor dành chủ yếu cho **verification sau Act**. Để stub phản hồi dựa trên đầu vào, dùng matcher hoặc `thenAnswer` phù hợp; không dùng `capture()` như công cụ giả lập dữ liệu trả về từ publisher.

Một test có thể cần `ArgumentMatcher.argThat(...)` để chỉ ra predicate cần khớp:

```java
verify(publisher).publish(
    org.mockito.ArgumentMatchers.argThat(
        event -> event instanceof OrderPlaced placed
            && placed.totalCents() == 5_500L
    )
);
```

Nhưng matcher như vậy chỉ kiểm tra **một trường**. Nó có thể bỏ sót `orderId`, `customerId` hoặc `lines` sai. Khi nội dung event là hợp đồng chính, nên dùng record equality hoặc captor kèm assertion đủ trường.

## 12. Bài thực hành 3: request ID trùng không tạo thêm sự kiện

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void duplicateOrderIdDoesNotPublishAgain() {
    service.place(sampleCommand());

    IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> service.place(sampleCommand())
    );

    assertEquals("Order already exists", error.getMessage());
    assertEquals(1, orders.size());

    verify(publisher, times(1))
        .publish(eventCaptor.capture());
    assertEquals(
        "EVT-1",
        eventCaptor.getValue().eventId()
    );
    verifyNoInteractions(payments);
}
```

Kịch bản này bảo vệ hai điều:

1. **Trạng thái:** fake chỉ có một order.
2. **Event:** không phát `OrderPlaced` lần thứ hai cho cùng order ID.

Lệnh `verify(publisher, times(1)).publish(eventCaptor.capture())` đếm tất cả lời gọi tới `publish(OrderEvent)` của publisher mock, nên không chỉ khớp một payload cụ thể. Khi mục tiêu là “chỉ được một event”, cách này mạnh hơn chỉ viết `verify(publisher).publish(expected)` mà không xem có event khác với đối số khác hay không.

**Lưu ý nghiệp vụ:** `place` ở ví dụ này chọn **từ chối** order ID đã tồn tại. Một API khác có thể chọn trả lại đơn cũ theo cơ chế idempotency; test phải phản ánh **hợp đồng thực tế**, không áp dụng quy tắc chung cho mọi service.

## 13. Bài thực hành 4: thanh toán lặp không charge hoặc publish lần nữa

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void paidReplayDoesNotProduceSecondPaidEvent() {
    service.place(sampleCommand());

    Order paidFirst = service.pay("ORD-7");
    Order paidAgain = service.pay("ORD-7");

    assertEquals(paidFirst, paidAgain);
    assertEquals(OrderStatus.PAID, paidAgain.status());

    verify(payments, times(1))
        .capture("ORD-7", 5_500L);

    verify(publisher, times(2))
        .publish(eventCaptor.capture());

    assertEquals(2, eventCaptor.getAllValues().size());
    assertEquals(
        OrderPaid.class,
        eventCaptor.getAllValues().get(1).getClass()
    );
}
```

Test này kiểm tra **không phát event/charge trùng** trong chuỗi tuần tự. `times(2)` là **tổng** số lần publish (`OrderPlaced` + `OrderPaid`), không phải hai `OrderPaid`.

Nếu cần bảo vệ toàn bộ payload, dùng assertion danh sách expected ở mục 10 thay vì chỉ kiểm tra class event thứ hai. Một test có thể ngắn hơn khi **mỗi kịch bản tập trung vào một yêu cầu**, nhưng không nên bỏ những trường có ý nghĩa.

## 14. Bài thực hành 5: validation thất bại không phát event

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.List;
import org.junit.jupiter.api.Test;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void invalidOrderDoesNotTouchExternalPorts() {
    PlaceOrder invalid = new PlaceOrder(
        " ", "CUS-3",
        List.of(new OrderLine("SKU-A", 2, 2_000L))
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(invalid)
    );

    assertEquals(0, orders.size());
    assertEquals(0, eventSequence.get());
    verifyNoInteractions(payments, publisher);
}
```

Vì repository là fake chứ không phải Mockito mock, `verifyNoInteractions(orders)` sẽ không dùng được. Với fake, ta assert **trạng thái vẫn rỗng**. Với hai side-effect ports là mock, `verifyNoInteractions` bảo vệ quy tắc **input sai không được charge hoặc publish**.

### Test overflow

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

import java.util.List;
import org.junit.jupiter.api.Test;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void arithmeticOverflowCannotPublishAnOrder() {
    PlaceOrder huge = new PlaceOrder(
        "ORD-OVERFLOW",
        "CUS-3",
        List.of(new OrderLine(
            "SKU-A", 2, Long.MAX_VALUE
        ))
    );

    assertThrows(
        ArithmeticException.class,
        () -> service.place(huge)
    );

    assertEquals(0, orders.size());
    verifyNoInteractions(payments, publisher);
}
```

`Math.multiplyExact` phát hiện số tiền vượt phạm vi `long` **trước** thao tác insert hoặc publish. Đây là ví dụ kiểm thử **sự vắng mặt của một sự kiện** khi nghiệp vụ chưa hoàn tất hợp lệ.

## 15. Bài thực hành 6: payment lỗi thì không có `OrderPaid`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertInstanceOf;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void paymentFailureDoesNotPublishPaidEvent() {
    service.place(sampleCommand());

    doThrow(new IllegalStateException("payment declined"))
        .when(payments).capture("ORD-7", 5_500L);

    IllegalStateException error = assertThrows(
        IllegalStateException.class,
        () -> service.pay("ORD-7")
    );

    assertEquals("payment declined", error.getMessage());
    assertEquals(
        OrderStatus.PLACED,
        orders.findById("ORD-7").orElseThrow().status()
    );
    verify(payments).capture("ORD-7", 5_500L);

    // Chỉ OrderPlaced đã được publish trước đó.
    verify(publisher, times(1))
        .publish(eventCaptor.capture());
    assertInstanceOf(
        OrderPlaced.class,
        eventCaptor.getValue()
    );
}
```

**Cách đọc:** Mockito stub exception trên payment gateway, không mock `OrderWorkflowService`. SUT chạy nhánh lỗi thật và không tới đoạn tạo `OrderPaid`.

Một số test chỉ verify rằng `capture` được gọi rồi tuyên bố payment thành công. Đó là **suy luận sai**: lời gọi mock có thể ném exception, hoặc gateway thật có thể thất bại. Ở đây, ta kiểm tra **trạng thái đơn và loại sự kiện** sau lỗi, không chỉ interaction.

## 16. Publisher lỗi: lời gọi publish không đồng nghĩa event đã được chuyển đi

Một bài học quan trọng về phạm vi unit test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.isA;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void publisherFailureLeavesInsertedStateInThisExample() {
    doThrow(new IllegalStateException("bus unavailable"))
        .when(publisher).publish(isA(OrderPlaced.class));

    assertThrows(
        IllegalStateException.class,
        () -> service.place(sampleCommand())
    );

    // Repository fake đã insert trước khi publish lỗi.
    assertEquals(1, orders.size());
    verify(publisher).publish(isA(OrderPlaced.class));
    verifyNoInteractions(payments);
}
```

**Test này không chứng minh database production sẽ commit hay rollback.** Nó chỉ phản ánh SUT mẫu chạy với fake không có transaction: `insert` đã thay đổi state trong RAM trước khi `publish` ném lỗi.

Tình huống tương tự với payment:

- Payment có thể đã được capture ở bên ngoài trước khi repository update thất bại.
- Repository có thể chuyển sang `PAID` nhưng event publish thất bại.
- Retry thiếu idempotency key tại payment gateway có thể tạo charge trùng.

Với workflow yêu cầu tính nhất quán mạnh, thiết kế production có thể cần **transactional outbox**, idempotency key, retry/dedup, unique constraints hoặc compensation. Unit test dùng Mockito không thay thế kiểm thử tích hợp với transaction/broker thật.

## 17. Kiểm tra snapshot: tránh nội dung event thay đổi sau publish

Vì `PlaceOrder` giữ tham chiếu đến danh sách được truyền vào, ta cần chắc rằng `OrderPlaced` lưu một snapshot bất biến:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;

import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void publishedLinesAreNotAffectedByCallerMutation() {
    List<OrderLine> mutable = new ArrayList<>();
    mutable.add(new OrderLine("SKU-A", 2, 2_000L));

    service.place(
        new PlaceOrder("ORD-7", "CUS-3", mutable)
    );

    // Caller sửa list SAU khi SUT đã publish.
    mutable.clear();

    verify(publisher).publish(eventCaptor.capture());
    OrderPlaced event = org.junit.jupiter.api.Assertions
        .assertInstanceOf(OrderPlaced.class, eventCaptor.getValue());

    assertEquals(
        List.of(new OrderLine("SKU-A", 2, 2_000L)),
        event.lines()
    );

    // List của event không cho sửa qua API list thông thường.
    assertThrows(
        UnsupportedOperationException.class,
        () -> event.lines().clear()
    );
}
```

Test bảo vệ một đặc tính dữ liệu: **event không bị thay đổi bởi caller sau khi phát**. Nhưng nó không đảm bảo mọi object lồng bên trong event là immutable nếu một field chứa class mutable; ở đây `OrderLine` là record của primitive/String nên đủ phù hợp.

Không nên capture rồi sửa chính payload trong test để bắt SUT phản ứng. Thay vào đó, kiểm tra event đã có snapshot đúng.

## 18. Thứ tự sự kiện: `getAllValues` và `InOrder`

Có hai loại thứ tự cần phân biệt:

1. **Thứ tự các event trên cùng publisher mock:** `getAllValues()` cho phép so sánh `[OrderPlaced, OrderPaid]`.
2. **Thứ tự giữa các ports khác nhau:** `InOrder` hữu ích nếu yêu cầu là **không công bố đã thanh toán trước khi yêu cầu capture được thực hiện**.

Ví dụ kiểm tra thứ tự có ý nghĩa nghiệp vụ:

```java
import static org.mockito.ArgumentMatchers.isA;
import static org.mockito.Mockito.inOrder;

import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

// Bên trong OrderWorkflowServiceEventsTest:
@Test
void paidEventComesAfterPaymentCapture() {
    service.place(sampleCommand());
    service.pay("ORD-7");

    InOrder order = inOrder(publisher, payments);

    order.verify(publisher)
        .publish(isA(OrderPlaced.class));
    order.verify(payments)
        .capture("ORD-7", 5_500L);
    order.verify(publisher)
        .publish(isA(OrderPaid.class));
}
```

Đoạn test không ép thứ tự giữa mọi thao tác của repository fake, không đếm helper validation, không buộc service phải dùng một loại collection nội bộ. Nó chỉ xác nhận **một thứ tự quan trọng cho ý nghĩa “PAID”**.

**Cẩn thận:** `InOrder` kiểm tra invocation theo cơ chế Mockito và lịch thực thi của test này, không phải thứ tự consumer nhận message trên broker phân tán. Với SUT đa luồng, thứ tự ghi nhận sự kiện có thể khác thứ tự business mà bạn giả định; cần đồng bộ và hợp đồng delivery riêng.

## 19. Collecting fake publisher: một lựa chọn khác captor

Đôi khi bài test cần xem **cả danh sách sự kiện** theo một luồng dài. Thay vì gắn captor vào Mockito mock, ta có thể tạo fake publisher chuyên thu thập:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

final class CollectingEventPublisher implements EventPublisher {
    private final List<OrderEvent> published =
        new ArrayList<>();

    @Override
    public void publish(OrderEvent event) {
        published.add(Objects.requireNonNull(event));
    }

    List<OrderEvent> events() {
        // Không trả reference mutable của list nội bộ.
        return List.copyOf(published);
    }

    int count() {
        return published.size();
    }
}
```

Đây là **collecting fake**: method `publish` thực sự ghi vào list in-memory. Nó không phải một message broker và không giả lập network acknowledgments.

### Unit test dùng collecting fake

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class OrderWorkflowCollectingPublisherTest {
    @Test
    void collectsCompleteEventStream() {
        InMemoryOrderRepository orders =
            new InMemoryOrderRepository();
        PaymentGateway payments = mock(PaymentGateway.class);
        CollectingEventPublisher events =
            new CollectingEventPublisher();

        Instant frozen = Instant.parse(
            "2026-01-02T03:04:05Z"
        );
        AtomicInteger seq = new AtomicInteger();
        OrderWorkflowService service = new OrderWorkflowService(
            orders,
            payments,
            events,
            Clock.fixed(frozen, ZoneOffset.UTC),
            () -> "EVT-" + seq.incrementAndGet()
        );

        List<OrderLine> lines =
            List.of(new OrderLine("SKU-A", 2, 2_000L));
        service.place(
            new PlaceOrder("ORD-7", "CUS-3", lines)
        );
        service.pay("ORD-7");

        assertEquals(
            List.of(
                new OrderPlaced(
                    "EVT-1", "ORD-7", "CUS-3",
                    lines, 4_000L, frozen
                ),
                new OrderPaid(
                    "EVT-2", "ORD-7", 4_000L, frozen
                )
            ),
            events.events()
        );
        assertEquals(2, events.count());
        verify(payments).capture("ORD-7", 4_000L);
    }
}
```

Ưu điểm của collecting fake:

- Không cần `verify(...)` hay `ArgumentCaptor` để đọc các event.
- Phù hợp test nhiều bước mà **danh sách sự kiện là một đầu ra quan sát được**.
- `events()` trả list immutable, hạn chế test vô tình sửa trạng thái fake.

Nhược điểm:

- Đây là một implementation cần duy trì; nó **không ghi Mockito invocations**.
- Nếu chỉ cần kiểm chứng một lời gọi và một payload, `verify(publisher).publish(expected)` thường gọn hơn.
- `ArrayList` không thread-safe; khi SUT publish từ nhiều worker, fake cần được thiết kế lại có đồng bộ theo yêu cầu, hoặc chọn công cụ kiểm thử khác.

## 20. Chọn mock + captor hay collecting fake?

| Tình huống | Nên cân nhắc |
|---|---|
| Một sự kiện với record có `equals` tốt | Direct `verify(publisher).publish(expected)` |
| Payload có trường động hoặc cần nhiều assertion cụ thể | `ArgumentCaptor` |
| Cùng method publish nhiều event cần kiểm tra thứ tự/nội dung | Captor `getAllValues()` hoặc collecting fake |
| Cần tương tác với mock side-effect khác và `InOrder` | Mockito mocks + `InOrder` |
| Cần xem event stream như trạng thái sau nhiều bước | Collecting fake |
| Cần chứng minh serializer/broker/consumer thật | Contract/integration test, **không chỉ mock/fake** |
| Chỉ cần biết không có publish ở negative path | `verifyNoInteractions(publisher)` với mock hoặc `events().isEmpty()` với fake |

**Không biến collecting fake thành broker giả khổng lồ.** Một `List<OrderEvent>` là đủ để thu thập event; không cần tự thêm retry queue, partition, offset, ack, dead-letter hoặc transaction chỉ để viết unit test.

## 21. Một số bẫy khi dùng `ArgumentCaptor`

### 21.1. Capture không phải assert

```java
verify(publisher).publish(eventCaptor.capture());
```

chỉ xác nhận invocation và ghi đối số. Nếu test **không gọi `getValue()` rồi assert nội dung**, nó chưa bảo vệ những trường event quan trọng. Khi mục tiêu là nội dung publish, thêm assertion thích hợp.

### 21.2. Đừng capture từ nhầm mock

```java
// SAI mục tiêu: orders là fake, không phải Mockito mock.
// verify(orders).insert(...);
```

Captor phải gắn vào method invocation của **Mockito mock/spy**, không tự ghi những hành vi trên mọi object Java. Với fake repository, kiểm tra state qua `findById` và `size`.

### 21.3. Một `verify` với matcher quá hẹp có thể bỏ sót event khác

```java
verify(publisher).publish(
    org.mockito.ArgumentMatchers.isA(OrderPlaced.class)
);
```

Nếu SUT còn publish `OrderPaid` sai thời điểm, phép verify một `OrderPlaced` đơn lẻ **có thể vẫn PASS**. Nếu hợp đồng cấm event bổ sung, kiểm tra **toàn bộ số lần/lưu lượng** bằng captor `times(n)` và danh sách giá trị, hoặc một verification có chủ đích khác.

### 21.4. Tránh tái sử dụng captor giữa các pha không rõ ràng

```java
verify(publisher).publish(eventCaptor.capture());
// ... rồi verify lại cùng các invocation với cùng captor ...
```

Captor có thể tích lũy các giá trị qua nhiều lần capture/verification trên cùng instance. Khi viết test nhiều pha, nên **capture một lần sau khi Act hoàn tất**, hoặc dùng captor local mới cho từng nhóm kiểm chứng. Đừng suy ra `getAllValues()` luôn chỉ gồm các lời gọi mới nhất nếu chính test capture lặp lại.

### 21.5. Matcher `eq` không phải thay thế cho kiểm tra payload

Với `OrderPlaced`, dùng `verify(...).publish(expected)` đã gọi `equals`. Nếu chọn `argThat` chỉ kiểm tra `totalCents`, test có thể bỏ qua sai `orderId`. Khi công bố event là một hợp đồng, hãy chọn mức assert tương xứng.

## 22. Sự kiện động: điều khiển ID và thời gian để test ít flaky

Một thiết kế kém thuận lợi cho unit test là gọi trực tiếp:

```java
new OrderPlaced(
    java.util.UUID.randomUUID().toString(),
    orderId,
    customerId,
    lines,
    totalCents,
    java.time.Instant.now()
);
```

Test không thể đoán trước `eventId` và `occurredAt`, nên người viết có thể bỏ qua hai trường quan trọng hoặc assert một cửa sổ thời gian dễ flaky.

Trong SUT mẫu, ta inject:

```java
private final Clock clock;
private final java.util.function.Supplier<String> eventIds;
```

và sử dụng:

```java
eventIds.get();
clock.instant();
```

Với test:

```java
Clock.fixed(frozen, ZoneOffset.UTC);
() -> "EVT-" + eventSequence.incrementAndGet();
```

**Điều này không bắt production dùng ID tuần tự đơn giản.** Khi wiring production, có thể dùng `Clock.systemUTC()` và `() -> UUID.randomUUID().toString()` hoặc một generator bảo đảm phù hợp hơn. Test chỉ cần **thay đúng nguồn không xác định** bằng bản dự đoán được.

Nếu không được sửa legacy SUT, captor vẫn có thể kiểm tra:

- `eventId` không rỗng, đúng định dạng.
- `occurredAt` không null.
- Các trường nghiệp vụ còn lại chính xác.

Nhưng **ưu tiên injection** khi nguồn thời gian/ID là một dependency tự nhiên; kiểm tra trong khoảng thời gian trước/sau thường mong manh hơn một `Clock.fixed`.

## 23. Sự kiện bất đồng bộ: chờ completion trước khi capture

Giả sử production thực hiện:

```java
CompletableFuture<Void> task =
    CompletableFuture.runAsync(
        () -> publisher.publish(event),
        workerExecutor
    );
```

Nếu test gọi ngay:

```java
verify(publisher).publish(event);
```

trước khi task chạy, verification có thể FAIL dù task sẽ publish đúng ngay sau đó.

Cách an toàn hơn nếu `task` thực sự đại diện cho **completion của công việc publish**:

```java
task.get(3, java.util.concurrent.TimeUnit.SECONDS);
verify(publisher).publish(event);
```

**Chú ý:**

- `get(timeout)` chỉ đợi stage/future tương ứng. Nếu SUT trả future hoàn tất **trước khi publish**, thì future đó không chứng minh việc publish đã xong.
- Mockito **instance mock** có thể được worker gọi khi cùng tham chiếu mock đã được inject; nên stub trước khi submit và verify sau khi task kết thúc.
- `verify(publisher, timeout(500)).publish(...)` đợi **sự xuất hiện của invocation**, không chứng minh toàn bộ pipeline thành công.
- `MockedStatic`/`MockedConstruction` mở trên JUnit thread **không tự truyền scope sang worker thread**.
- Với async publisher thật, cần contract rõ ràng: “method được gọi”, “message được enqueue”, “broker ack” hay “consumer xử lý” là những mức hoàn tất khác nhau.

Không dùng `Thread.sleep(100)` như điều kiện đồng bộ chính. Kiểm soát executor/future hoặc primitive đồng bộ phù hợp sẽ xác định hơn.

## 24. Chuyện gì xảy ra khi publish ném exception?

Trong ví dụ đồng bộ, `publisher.publish(...)` trả `void` và có thể ném exception. Tuy nhiên, trong hệ thống thật:

- Một lần gọi có thể thành công tại ứng dụng nhưng broker chưa ack.
- Một lệnh publish có thể được retry, dẫn tới duplicate delivery.
- Network timeout có thể khiến caller **không biết** broker đã nhận event hay chưa.
- Consumer có thể xử lý một event nhiều lần, cần idempotent consumer.

Vì vậy cần phân biệt:

| Khái niệm | Ý nghĩa | Unit test Mockito có chứng minh được không? |
|---|---|---|
| **Invoked** | SUT gọi `EventPublisher.publish` | Có, qua `verify`/captor |
| **Payload built** | Object event có trường đúng | Có, qua record equality/captor |
| **Persisted to outbox** | Bản ghi event được lưu trong transaction | Chỉ với fake/port ở unit level; transaction thật cần integration |
| **Sent to broker** | Adapter đã giao tiếp với broker | Cần contract/integration của adapter |
| **Broker acknowledged** | Broker xác nhận nhận event | Cần adapter/integration/runtime semantics |
| **Consumed/processed** | Consumer thực hiện nghiệp vụ | Cần consumer test hoặc end-to-end phù hợp |

Không viết trong báo cáo “đã phát sự kiện lên Kafka” chỉ vì `verify(publisher).publish(...)` PASS khi `publisher` là Mockito mock.

## 25. Transactional outbox: giới hạn của ví dụ đồng bộ

`OrderWorkflowService.place` làm:

```text
orders.insert(created)
         ↓
publisher.publish(OrderPlaced)
```

Nếu bước thứ hai lỗi, fake đã chứa order. Nếu hai thao tác này là **database write và broker publish thật**, không thể coi chúng là một transaction tự động.

Một cách thiết kế thường dùng là **transactional outbox**:

```mermaid
flowchart TD
    A["OrderWorkflowService"] --> B["Transaction: save Order + OutboxEvent"]
    B --> C["Commit trong cùng database"]
    C --> D["Outbox publisher chạy riêng"]
    D --> E["Message broker"]
    E --> F["Consumer có dedup/idempotency"]
```

Ý tưởng là commit **đơn hàng và bản ghi event** trong một transaction database, sau đó worker phát event từ outbox. Nếu publisher thất bại, bản ghi outbox còn đó để retry.

**Nhưng outbox không tự bảo đảm exactly-once end-to-end**: publisher có thể gửi lại sau một timeout, consumer cần dedup/idempotency. Bài học hiện tại tập trung kiểm tra **payload được tạo và gửi tới port**, không kiểm tra toàn bộ hạ tầng outbox.

Nếu production chuyển sang outbox, bài test business nên xác nhận đúng **event payload được ghi vào outbox port** thay vì buộc phải gọi broker trực tiếp; adapter/outbox có test riêng.

## 26. Độ bền khi refactor: verify vừa đủ

Không nên verify những điều không phải hợp đồng, chẳng hạn:

```java
// Ví dụ minh họa over-verification; orders đang là fake.
verify(orders).findById("ORD-7"); // Không hợp lệ với fake.
verify(orders).insert(created);
verify(orders).update(paid);
verifyNoMoreInteractions(orders, payments, publisher);
```

Với fake repository, những lời verify này còn **không hợp lệ về công cụ**. Ngay cả khi đổi repository thành Mockito mock, chúng có thể ràng buộc số lần đọc/ghi nội bộ.

Nên ưu tiên:

1. **Kết quả trả về** của SUT: `Order` đúng tổng tiền/trạng thái.
2. **Trạng thái** trong fake: order được lưu/chuyển `PAID`.
3. **Event content**: đúng loại, ID, order, amount, lines, timestamp.
4. **Side effect quan trọng**: payment capture đúng một lần; không có event/charge ở nhánh lỗi.
5. **Thứ tự chỉ khi có ý nghĩa**: `OrderPaid` không xuất hiện trước payment capture.

Một refactor thay đổi số lần gọi `findById` nhưng giữ hành vi đúng không nên làm business unit test thất bại. Ngược lại, bỏ phát `OrderPaid` hay gửi sai tiền phải khiến test FAIL.

## 27. Bài tập mutation: liệu test có bảo vệ event contract?

Sau khi viết test, tạm thay production code theo từng mutation rồi khôi phục lại.

### Mutation A — thay amount trong event bằng 0

```diff
- created.totalCents(),
+ 0L,
  clock.instant()
```

Test `publishesFullOrderPlacedPayload` và `publishesPlacedThenPaidWithCorrectContent` phải FAIL vì `OrderPlaced.totalCents` sai, dù `publish` vẫn được gọi.

### Mutation B — bỏ publish `OrderPaid`

```diff
- publisher.publish(new OrderPaid(
-     eventIds.get(), paid.orderId(),
-     paid.totalCents(), clock.instant()
- ));
  return paid;
```

Test multi-event phải FAIL: `times(2)` không đạt và danh sách expected thiếu sự kiện. Test chỉ assert `paid.status()==PAID` có thể bỏ sót bug này.

### Mutation C — đổi customer ID trong event

```diff
- created.customerId(),
+ "UNKNOWN",
  command.lines(),
```

Nếu test chỉ verify `publish(any())`, mutation có thể không bị phát hiện. Captor kiểm tra `customerId` sẽ FAIL.

### Mutation D — publish `OrderPaid` trước payment capture

```diff
+ publisher.publish(new OrderPaid(
+     eventIds.get(), current.orderId(),
+     current.totalCents(), clock.instant()
+ ));
  payments.capture(current.orderId(), current.totalCents());
```

Test `paidEventComesAfterPaymentCapture` phải FAIL ở `InOrder`; test payment failure cũng có thể phát hiện việc vẫn có event paid khi capture ném lỗi.

### Mutation E — bỏ defensive copy của lines

```diff
  public OrderPlaced {
-     lines = List.copyOf(lines);
  }
```

Test `publishedLinesAreNotAffectedByCallerMutation` phải FAIL: danh sách trong event có thể bị `clear()` sau khi service trả về. Đây là lỗi về **snapshot của payload**.

### Mutation F — bỏ nhánh replay cho order đã thanh toán

```diff
- if (current.status() == OrderStatus.PAID) {
-     return current;
- }
```

Test `paidReplayDoesNotProduceSecondPaidEvent` phải FAIL vì payment và publish xảy ra thêm lần nữa.

**Không để mutation cố ý sai trong source code sau bài tập.** Mục tiêu là đánh giá test có phát hiện đúng lỗi nghiệp vụ/event contract hay chỉ chạy qua một lời gọi mock.

## 28. Bảng lỗi thường gặp khi thu thập sự kiện

| Triệu chứng | Nguyên nhân có thể | Cách sửa |
|---|---|---|
| `ArgumentCaptor.getValue()` không có dữ liệu | Chưa `verify(...capture())` hoặc không có invocation khớp | Gọi SUT thật rồi verify/capture |
| Captor chỉ thấy event cuối | Dùng `getValue()` khi có nhiều invocation | Dùng `getAllValues()` và assert toàn bộ danh sách |
| Captor list có event lặp | Capture lại cùng invocation nhiều lần | Tạo captor local hoặc capture một lần sau Act |
| Test PASS nhưng customer ID sai | Chỉ `verify(publish(any()))` | Assert payload bằng record equality hoặc captor |
| Test FAIL vì thời gian lệch mili giây | Dùng `Instant.now()` thật | Inject `Clock.fixed` |
| Test FAIL ngẫu nhiên vì ID | Dùng UUID random rồi assert literal | Inject ID generator hoặc assert invariant hợp lý |
| Fake repository không thấy update | Fake chỉ trả stubbing cố định | Fake in-memory với `insert/update/find` thật |
| `verify(orders)` báo NotAMock | `orders` là fake Java thật | Assert state, không Mockito.verify(fake) |
| Thanh toán lặp vẫn có event paid thứ hai | SUT thiếu nhánh replay | Test `pay` hai lần, kiểm tra gateway và stream |
| Event payload đổi sau publish | Event giữ list mutable của caller | `List.copyOf` và test snapshot |
| `verify(timeout(...))` PASS nhưng task lỗi | Chỉ thấy invocation, chưa chờ completion | Đợi future đúng hợp đồng và assert outcome |
| Test nói broker đã nhận dù chỉ dùng mock | Nhầm mức bằng chứng | Contract/integration test thật |
| `verifyNoMoreInteractions` fail sau refactor hợp lệ | Test over-verify helper | Giữ kiểm tra output/side effect thuộc hợp đồng |
| Publisher lỗi nhưng state vẫn thay đổi | Không có transaction/outbox trong SUT mẫu | Thiết kế workflow và integration test phù hợp |

## 29. Checklist hoàn thành bài thực hành

1. **SUT là object thật**, không dùng `mock(OrderWorkflowService.class)` để tự trả đúng kết quả.
2. **Event schema rõ**: mỗi loại sự kiện chứa đúng dữ liệu consumer cần.
3. **Đúng test double cho từng port**: fake repository cho state, mock payment/publisher cho side effect.
4. **Đầu vào cụ thể**: tenant/customer/order/SKU/amount đủ phân biệt đúng–sai.
5. **Không stub giá trị mặc định không cần thiết**; chỉ stubbing khi dependency có phản hồi.
6. **Dùng `@Captor` hoặc `forClass` đúng vòng đời**; capture từ Mockito mock sau Act.
7. **Một event:** `getValue()` và assert type, ID, business fields, timestamp.
8. **Nhiều event:** `getAllValues()` + `times(n)` + expected list nếu thứ tự thuộc hợp đồng.
9. **Đừng chỉ kiểm tra event count**: sai nội dung vẫn là bug.
10. **Đừng chỉ kiểm tra payload**: nhánh duplicate/payment failure cần kiểm tra **không có event dư**.
11. **Chặn non-determinism**: inject `Clock` và event ID generator.
12. **Kiểm tra mutation của collection**: event cần snapshot phù hợp khi chứa dữ liệu mutable.
13. **Không over-verify** nội bộ repository, formatter hoặc helper.
14. **Đừng dùng `Thread.sleep` làm điều kiện async**, chờ future/completion đúng hợp đồng.
15. **Không gọi mock là broker thật**: unit test không chứng minh delivery/commit/consumer.
16. **Bổ sung cấp kiểm thử khác** cho transaction, outbox, retry, persistence và concurrency khi cần.

## 30. Tự kiểm tra kiến thức

**Câu 1.** Vì sao `verify(publisher).publish(any())` chưa đủ để chứng minh nội dung sự kiện được công bố chính xác?

**Đáp án:** Vì matcher rộng chỉ xác nhận có invocation phù hợp, không bảo vệ `orderId`, `customerId`, tổng tiền, event type hay thời điểm. Cần direct equality hoặc captor với assertion.

**Câu 2.** Khi nào `verify(publisher).publish(expected)` rõ hơn `ArgumentCaptor`?

**Đáp án:** Khi event là record/value object có `equals` đúng nghĩa và các trường động đã được test kiểm soát, ví dụ bằng `Clock.fixed` và ID generator cố định.

**Câu 3.** `@Captor` làm gì và cần điều kiện gì?

**Đáp án:** Nó khai báo `ArgumentCaptor` được Mockito khởi tạo. Với JUnit Jupiter, `MockitoExtension` hoặc cách khởi tạo Mockito tương đương cần được dùng; nếu không field có thể chưa được khởi tạo.

**Câu 4.** Khi publisher nhận hai event, dùng `getValue()` có kiểm tra được cả hai không?

**Đáp án:** Không. Nó chỉ cho giá trị capture cuối; `getAllValues()` cho danh sách đầy đủ để assert số lượng, thứ tự và nội dung.

**Câu 5.** Vì sao dùng fake repository thay chuỗi `thenReturn(empty, placed, paid)`?

**Đáp án:** Vì fake đọc theo state thực sự đã insert/update, không phụ thuộc cứng vào số lần SUT gọi repository.

**Câu 6.** Vì sao test payment failure cần kiểm tra publisher chỉ nhận `OrderPlaced`?

**Đáp án:** Vì nghiệp vụ không được nói “đã thanh toán” khi `PaymentGateway.capture` ném lỗi. Chỉ verify payment được gọi không chứng minh kết quả payment.

**Câu 7.** `getAllValues()` thể hiện thứ tự consumer nhận event trên broker không?

**Đáp án:** Không. Nó thể hiện thứ tự lời gọi Mockito đã capture trên mock trong test; broker/consumer có hợp đồng delivery riêng.

**Câu 8.** Tại sao `OrderPlaced` nên dùng `List.copyOf(lines)`?

**Đáp án:** Để event giữ snapshot immutable của danh sách ở thời điểm tạo, tránh caller sửa mutable list sau publish rồi làm nội dung event thay đổi.

**Câu 9.** Nếu event publisher ném exception sau `orders.insert`, fake còn dữ liệu có chứng minh transaction production đã commit không?

**Đáp án:** Không. Nó chỉ cho thấy thứ tự và trạng thái trong bộ fake không có transaction; production cần integration test cho DB/outbox semantics.

**Câu 10.** Khi nào dùng `InOrder` thay vì chỉ xem danh sách event?

**Đáp án:** Khi cần xác minh thứ tự **giữa nhiều collaborator**, ví dụ payment capture phải xảy ra trước `OrderPaid`. Không nên ép mọi bước nội bộ nếu thứ tự không thuộc hợp đồng.

**Câu 11.** `verify(publisher, times(1)).publish(expected)` có bắt mọi event sai khác được gửi thêm không?

**Đáp án:** Không chắc. Nó đếm số invocation **khớp `expected`**; một lời publish khác payload có thể vẫn tồn tại. Muốn cấm event dư, kiểm tra tổng số lời gọi `publish` bằng captor hoặc verification phù hợp.

**Câu 12.** Mục tiêu cuối cùng của thực hành thu thập event là gì?

**Đáp án:** **Giữ workflow thật, cô lập port ngoài và kiểm tra cả event content lẫn các trường hợp không được công bố**, sao cho test phát hiện bug nghiệp vụ mà không sao chép implementation nội bộ.

### Ghi nhớ

- **`ArgumentCaptor` kiểm tra dữ liệu SUT thực sự đưa vào mock publisher**, không chỉ xác nhận có lời gọi.
- Với một event, dùng `getValue()`; với nhiều event, dùng **`getAllValues()` và kiểm tra số lượng/nội dung/thứ tự** phù hợp hợp đồng.
- **Record equality** thường ngắn hơn captor nếu payload xác định; đừng dùng kỹ thuật phức tạp hơn khi direct verify đã đủ.
- **Fake repository cho trạng thái; Mockito mock cho payment và event side effect** giúp kiểm tra một workflow nhiều bước mà không cần database/broker thật.
- **`Clock.fixed` và ID generator được inject** giúp event có dữ liệu ổn định, tránh flaky tests.
- Kiểm tra cả **event phải có** (thành công) và **event không được có** (validation, duplicate, payment failure).
- **Publish tới mock không phải broker ack hoặc consumer xử lý**; transaction, outbox, dedup và async cần kiểm thử đúng cấp.
- Unit test tốt bảo vệ **payload và hành vi quan sát được** nhưng không ràng buộc quá mức cách SUT tổ chức helper nội bộ.
