# Mock bộ phát sự kiện và phân biệt gửi với nhận thực tế

Trong chương **Phụ thuộc bên ngoài** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta học cách dùng **test double** và **Mockito** để cô lập phụ thuộc trong unit test Java. Một phụ thuộc thường gặp là **bộ phát sự kiện** (*event publisher*): sau khi hoàn tất một bước nghiệp vụ, SUT tạo sự kiện như `OrderCreatedEvent` và gọi `publisher.publish(event)` để thông báo cho hệ thống khác.

Mockito giúp kiểm tra rất rõ **SUT đã gọi publisher với nội dung gì**, gọi mấy lần, và có **không gọi** khi nghiệp vụ thất bại hay không. Nhưng cần phân biệt bằng chứng này với các mức xa hơn: **adapter đã gửi request ra broker**, **broker đã chấp nhận/lưu message**, **consumer đã nhận message**, hay **consumer đã xử lý và ghi trạng thái cuối cùng**. Một phép `verify(publisher).publish(...)` **không chứng minh** những điều phía sau ranh giới mock.

> **Thông điệp chính:** Mock publisher kiểm chứng **ý định và tương tác phát sự kiện tại ranh giới SUT**. Muốn chứng minh message thực sự đến broker, được consumer nhận và gây ra kết quả nghiệp vụ, cần các phép kiểm thử ở ranh giới adapter, broker và consumer phù hợp — không thể thay bằng một `verify` của Mockito.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định sự khác biệt giữa **gọi phương thức publish**, **gửi tới broker**, **broker acknowledgement**, **consumer nhận**, và **consumer xử lý thành công**.
2. Tạo mock `EventPublisher` và kiểm tra sự kiện bằng `verify`, `ArgumentCaptor` và assertion theo trường nghiệp vụ.
3. Kiểm tra nhánh không được phát sự kiện: input sai, hết hàng, thao tác lưu thất bại.
4. Dùng `doThrow(...)` với `publish(...)` trả `void` để mô phỏng lỗi ở ranh giới publisher; diễn giải đúng giới hạn của kết quả.
5. Hiểu nguy cơ gửi trùng, timeout không rõ kết quả, retry, **idempotency** và **transactional outbox**.
6. Chọn unit test, adapter test, integration/contract test và end-to-end test theo **bằng chứng cần thu thập**; tránh test dễ vỡ khi refactor.

## 2. Phân biệt năm mức “đã gửi” và “đã nhận”

Trong trao đổi hàng ngày, câu “đã phát sự kiện” có thể mang nhiều nghĩa. Khi thiết kế test, phải gọi tên rõ mức muốn kiểm chứng:

| Mức | Điều thực sự được chứng minh | Ví dụ kiểm thử phù hợp |
| --- | --- | --- |
| **L1 — SUT gọi port** | SUT đã gọi `EventPublisher.publish(event)` với đối số đúng. | Unit test Mockito, `verify`, `ArgumentCaptor`. |
| **L2 — Adapter gửi request** | Adapter thật biến event thành message và gọi API client của broker/transport. | Adapter unit/contract test với client fake/mock. |
| **L3 — Broker xác nhận** | Broker trả một loại acknowledgement theo cấu hình/contract của hệ thống. | Integration test với broker thật; kiểm tra kết quả gửi và chính sách ack. |
| **L4 — Consumer nhận** | Handler/subscriber nhận được message qua kênh sự kiện. | Consumer integration test hoặc test với broker và listener thật. |
| **L5 — Consumer xử lý** | Consumer đã thực hiện tác dụng phụ hoặc thay đổi trạng thái dự kiến. | Integration/end-to-end test có assertion trạng thái cuối, retry/idempotency khi cần. |

`Mocked EventPublisher` trong unit test thường chỉ giúp quan sát **L1**. Nó không mở kết nối, không tạo bản ghi trong topic/queue, không xác nhận offset, không gọi consumer thực và không bảo đảm một thao tác nghiệp vụ bên kia đã hoàn tất.

```mermaid
flowchart LR
    S["SUT thật"] -->|L1: publish(event)| P["EventPublisher port"]
    P -->|L2: gửi message| A["Adapter / client"]
    A -->|L3: acknowledgement| B["Broker"]
    B -->|L4: delivery| C["Consumer"]
    C -->|L5: nghiệp vụ| D["DB / trạng thái cuối"]
    T["Mockito unit test"] -. "verify / capture" .-> P
```

Sơ đồ là chuỗi **trách nhiệm**, không khẳng định tất cả hệ thống luôn có broker hoặc tất cả bước diễn ra đồng bộ. Một adapter có thể trả về ngay sau khi đẩy message vào buffer nội bộ; một hệ thống khác có thể chờ broker xác nhận. Consumer thường chạy độc lập và có thể nhận message **sau** khi publisher đã trả về.

### “Publisher không ném lỗi” có đồng nghĩa đã nhận không?

**Không.** Với giao diện:

```java
interface EventPublisher {
    void publish(OrderCreatedEvent event);
}
```

việc `publish(...)` trả về bình thường chỉ nói rằng **phương thức này không phát ra exception đồng bộ tại thời điểm đó**. Ý nghĩa của nó phụ thuộc **hợp đồng của adapter thật**:

- Có thể chỉ đưa message vào hàng đợi nội bộ và trả về.
- Có thể chờ một API gửi message đồng bộ.
- Có thể gửi thành công nhưng chưa có thông tin consumer xử lý.
- Có thể trả về rồi mới báo lỗi ở callback/future hoặc hệ thống monitoring.

Với **mock**, việc không có ngoại lệ còn yếu hơn: một method `void` trên mock Mockito thông thường **không làm gì** nếu chưa được stub. Đó không phải là “broker đã chấp nhận”.

## 3. Chọn đúng ranh giới mock

Giả sử quy trình đặt hàng gồm các bước: xác thực yêu cầu, kiểm tra còn hàng, tính tổng tiền, tạo đơn, gọi repository lưu và yêu cầu phát `OrderCreatedEvent`.

Những gì nên được giữ thật trong unit test này:

- **`OrderWorkflowService`:** SUT chứa logic kiểm tra đầu vào, tính tổng và điều phối thứ tự lưu/phát.
- **`PlaceOrderCommand`, `StoredOrder` và `OrderCreatedEvent`:** dữ liệu thật bằng Java record.
- **`Clock.fixed(...)`:** đồng hồ thật nhưng có giá trị xác định, tránh dựa vào thời gian máy.

Những gì nên được thay bằng test double:

- **`StockPort`:** stub trả đủ hàng/hết hàng.
- **`OrderIds`:** stub cung cấp mã đơn và mã sự kiện cố định.
- **`OrderStore`:** mock để xác minh bản ghi được yêu cầu lưu và mô phỏng lỗi.
- **`EventPublisher`:** mock để bắt sự kiện SUT yêu cầu phát.

```mermaid
flowchart TB
    Test["JUnit 5 + Mockito"] --> SUT["OrderWorkflowService thật"]
    SUT --> Stock["StockPort mock"]
    SUT --> IDs["OrderIds mock"]
    SUT --> Store["OrderStore mock"]
    SUT --> Publisher["EventPublisher mock"]
    Publisher -. "Không có broker/consumer thật" .-> Broker["Broker và consumer ngoài unit test"]
    Test -. "ArgumentCaptor + verify" .-> Publisher
```

`Mockito.mock(EventPublisher.class)` không phải consumer. Cũng không cần `Mockito.spy(...)` một publisher thật có I/O: spy có thể gọi hành vi thật và khiến unit test gửi message ngoài dự định.

## 4. Định nghĩa hợp đồng nghiệp vụ trước khi viết mock

Bài này dùng một chính sách đặt hàng tối giản nhưng có thể quan sát:

1. `customerId`, `sku` không được `null`/trắng; `quantity` và `unitPriceVnd` phải dương.
2. SUT hỏi `StockPort.available(sku, quantity)`; nếu hết hàng thì **không lưu và không phát sự kiện**.
3. Tổng tiền bằng `quantity * unitPriceVnd`, sử dụng `Math.multiplyExact` để không âm thầm tràn `long`.
4. Đơn mới được tạo với `OrderState.AWAITING_PAYMENT`. Sự kiện mang mã đơn, mã sự kiện, dữ liệu nghiệp vụ và thời gian xác định.
5. SUT gọi `OrderStore.save(order)` trước khi gọi `EventPublisher.publish(event)`.
6. Nếu `save` ném ngoại lệ đồng bộ, **không được gọi publisher**.
7. Nếu `publish` ném ngoại lệ, lời gọi `save` đã được thực hiện. Unit test **không khẳng định transaction commit hay rollback** ở tầng database/broker.

Bản ghi/order event có cùng `orderId` và `totalVnd` để downstream có thể đối chiếu. `eventId` riêng cho phép consumer triển khai deduplication theo contract. Trong hệ thống thật, cần quy định event ID nào được giữ nguyên khi retry, chứ không tạo ID mới cho mỗi nỗ lực gửi lại cùng một sự kiện.

## 5. Mã sản xuất Java 17

Đoạn sau gồm các định nghĩa có thể đặt trong các file riêng cùng package. Đây là code nghiệp vụ **thật** để các test Mockito ở mục tiếp theo chạy qua, không phải đối tượng được mock.

```java
import java.time.Clock;
import java.time.Instant;

enum OrderState {
    AWAITING_PAYMENT
}

record PlaceOrderCommand(
        String customerId,
        String sku,
        int quantity,
        long unitPriceVnd) {}

record StoredOrder(
        String orderId,
        String customerId,
        String sku,
        int quantity,
        long totalVnd,
        OrderState state,
        Instant createdAt) {}

record OrderCreatedEvent(
        String eventId,
        String orderId,
        String customerId,
        String sku,
        int quantity,
        long totalVnd,
        Instant occurredAt,
        int schemaVersion) {}

record OrderAccepted(String orderId, long totalVnd) {}

interface StockPort {
    boolean available(String sku, int quantity);
}

interface OrderIds {
    String nextOrderId();
    String nextEventId();
}

interface OrderStore {
    void save(StoredOrder order);
}

interface EventPublisher {
    void publish(OrderCreatedEvent event);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class OrderWorkflowService {
    private final StockPort stock;
    private final OrderIds ids;
    private final OrderStore store;
    private final EventPublisher publisher;
    private final Clock clock;

    OrderWorkflowService(
            StockPort stock,
            OrderIds ids,
            OrderStore store,
            EventPublisher publisher,
            Clock clock) {
        this.stock = stock;
        this.ids = ids;
        this.store = store;
        this.publisher = publisher;
        this.clock = clock;
    }

    OrderAccepted place(PlaceOrderCommand command) {
        if (command == null
                || command.customerId() == null
                || command.customerId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceVnd() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        if (!stock.available(command.sku(), command.quantity())) {
            throw new OutOfStockException(command.sku());
        }

        long total = Math.multiplyExact(
                (long) command.quantity(), command.unitPriceVnd());

        String orderId = ids.nextOrderId();
        String eventId = ids.nextEventId();
        Instant now = Instant.now(clock);

        StoredOrder order = new StoredOrder(
                orderId,
                command.customerId(),
                command.sku(),
                command.quantity(),
                total,
                OrderState.AWAITING_PAYMENT,
                now);

        OrderCreatedEvent event = new OrderCreatedEvent(
                eventId,
                orderId,
                command.customerId(),
                command.sku(),
                command.quantity(),
                total,
                now,
                1);

        store.save(order);
        publisher.publish(event);
        return new OrderAccepted(orderId, total);
    }
}
```

### Điều đoạn code này có và không có

**Có:** validation, kiểm tra còn hàng, tính tổng, tạo order/event, gọi `save` rồi `publish`, trả kết quả khi hai lời gọi hoàn tất bình thường.

**Không:** database thật, broker thật, transaction boundary, outbox, retry, consumer, bảo đảm exactly-once hay cơ chế xác nhận từ broker. Sự vắng mặt ấy **có chủ đích** để thấy chính xác unit test có thể khẳng định điều gì.

Ví dụ `OrderStore.save` trả `void` là một **port được thiết kế cho bài học**, không đại diện cho mọi Spring Data repository. Nếu repository thật trả entity với generated ID, cần một hợp đồng khác hoặc chuyển thao tác lưu sang adapter phù hợp.

## 6. Unit test hoàn chỉnh: capture sự kiện được yêu cầu phát

Giả sử dự án đã có JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. Lớp test cùng package với các kiểu trên:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class OrderWorkflowServiceTest {
    private static final Instant FIXED_NOW =
            Instant.parse("2026-10-15T09:30:00Z");

    @Mock StockPort stock;
    @Mock OrderIds ids;
    @Mock OrderStore store;
    @Mock EventPublisher publisher;
    @Captor ArgumentCaptor<OrderCreatedEvent> eventCaptor;

    private OrderWorkflowService sut;

    @BeforeEach
    void setUp() {
        Clock clock = Clock.fixed(FIXED_NOW, ZoneOffset.UTC);
        sut = new OrderWorkflowService(
                stock, ids, store, publisher, clock);
    }

    @Test
    void publishesEventWithCorrectBusinessFields() {
        // Arrange: stub chỉ những phụ thuộc SUT sẽ dùng.
        when(stock.available("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-101");
        when(ids.nextEventId()).thenReturn("EVT-101");

        // Act: thực thi service thật, không có broker thật.
        OrderAccepted actual = sut.place(new PlaceOrderCommand(
                "C-7", "SKU-BAG", 2, 150_000L));

        // Assert: kết quả trả về và order được yêu cầu lưu.
        assertEquals(new OrderAccepted("ORD-101", 300_000L), actual);
        verify(store).save(new StoredOrder(
                "ORD-101",
                "C-7",
                "SKU-BAG",
                2,
                300_000L,
                OrderState.AWAITING_PAYMENT,
                FIXED_NOW));

        // Bắt chính đối số SUT truyền cho publisher.
        verify(publisher).publish(eventCaptor.capture());
        OrderCreatedEvent published = eventCaptor.getValue();

        assertEquals("EVT-101", published.eventId());
        assertEquals("ORD-101", published.orderId());
        assertEquals("C-7", published.customerId());
        assertEquals("SKU-BAG", published.sku());
        assertEquals(2, published.quantity());
        assertEquals(300_000L, published.totalVnd());
        assertEquals(FIXED_NOW, published.occurredAt());
        assertEquals(1, published.schemaVersion());
    }

    @Test
    void invalidInputMustNotReachAnyCollaborator() {
        PlaceOrderCommand invalid =
                new PlaceOrderCommand(" ", "SKU-BAG", 2, 150_000L);

        assertThrows(
                IllegalArgumentException.class,
                () -> sut.place(invalid));

        verifyNoInteractions(stock, ids, store, publisher);
    }

    @Test
    void outOfStockMustNotSaveOrPublish() {
        when(stock.available("SKU-BAG", 2)).thenReturn(false);

        assertThrows(OutOfStockException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "C-7", "SKU-BAG", 2, 150_000L)));

        verify(stock).available("SKU-BAG", 2);
        verifyNoInteractions(ids, store, publisher);
    }

    @Test
    void saveFailureMustNotCallPublisher() {
        when(stock.available("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-103");
        when(ids.nextEventId()).thenReturn("EVT-103");

        // OrderStore.save(...) là void, nên dùng doThrow.
        doThrow(new IllegalStateException("Store unavailable"))
                .when(store).save(any(StoredOrder.class));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "C-7", "SKU-BAG", 2, 150_000L)));

        assertEquals("Store unavailable", error.getMessage());
        verify(store).save(any(StoredOrder.class));
        verifyNoInteractions(publisher);
    }

    @Test
    void publisherFailureDoesNotProveStoreRolledBack() {
        when(stock.available("SKU-BAG", 2)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-104");
        when(ids.nextEventId()).thenReturn("EVT-104");

        doThrow(new IllegalStateException("Publish unavailable"))
                .when(publisher).publish(any(OrderCreatedEvent.class));

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.place(new PlaceOrderCommand(
                        "C-7", "SKU-BAG", 2, 150_000L)));

        assertEquals("Publish unavailable", error.getMessage());

        // Chứng minh lời gọi save xảy ra trước khi publisher báo lỗi.
        verify(store).save(any(StoredOrder.class));
        verify(publisher).publish(any(OrderCreatedEvent.class));
    }

    @Test
    void multipleCallsProduceTwoCapturedEventValues() {
        when(stock.available("SKU-A", 1)).thenReturn(true);
        when(stock.available("SKU-B", 1)).thenReturn(true);
        when(ids.nextOrderId()).thenReturn("ORD-A", "ORD-B");
        when(ids.nextEventId()).thenReturn("EVT-A", "EVT-B");

        sut.place(new PlaceOrderCommand(
                "C-7", "SKU-A", 1, 100_000L));
        sut.place(new PlaceOrderCommand(
                "C-8", "SKU-B", 1, 200_000L));

        verify(publisher, times(2)).publish(eventCaptor.capture());
        List<OrderCreatedEvent> events =
                eventCaptor.getAllValues();

        assertEquals(2, events.size());
        assertEquals("EVT-A", events.get(0).eventId());
        assertEquals("ORD-A", events.get(0).orderId());
        assertEquals(100_000L, events.get(0).totalVnd());
        assertEquals("EVT-B", events.get(1).eventId());
        assertEquals("ORD-B", events.get(1).orderId());
        assertEquals(200_000L, events.get(1).totalVnd());

        // getValue() chỉ trả đối số được capture cuối cùng.
        assertEquals(events.get(1), eventCaptor.getValue());
    }
}
```

### Đọc ca kiểm thử thành công theo Arrange–Act–Assert

- **Arrange:** mock stock trả đủ hàng; ID source trả mã cố định; `Clock.fixed` giúp thời điểm ổn định. Không stub `publisher.publish(...)` chỉ để “cho nó thành công”: phương thức `void` trên mock thông thường mặc định không làm gì.
- **Act:** SUT thật tạo order, gọi `store.save(...)`, rồi gọi `publisher.publish(...)`.
- **Assert:** `verify(store).save(expected)` kiểm tra yêu cầu lưu đúng giá trị. `verify(publisher).publish(eventCaptor.capture())` xác minh lời gọi phù hợp và thu đối số. `getValue()` cho phép kiểm tra event ID, mã đơn, tổng tiền, timestamp và version.
- **Kết luận hợp lệ:** SUT đã gọi publisher mock với dữ liệu nghiệp vụ chính xác trong kịch bản này.
- **Kết luận không hợp lệ:** broker thật đã nhận một message, consumer đã xử lý hoặc giao dịch đã commit.

Với ca `publisherFailureDoesNotProveStoreRolledBack`, dù test thấy `store.save` đã được gọi, **không thể suy ra dữ liệu đã commit hoặc được rollback**. Mock repository không có transaction thật. Một phương thức `void` đã ném ngoại lệ từ publisher cũng không chứng minh broker có nhận message hay không: thực tế có những lỗi trả về trong trạng thái không rõ kết quả.

## 7. Tại sao nên capture đối tượng thay vì chỉ dùng any()?

`verify(publisher).publish(any(OrderCreatedEvent.class))` cho thấy mock nhận một event không phải `null`, nhưng bỏ qua nội dung. Trong hệ thống event-driven, **payload** thường là hợp đồng quan trọng cho consumer:

| Trường | Mục đích | Sai sót test nên phát hiện |
| --- | --- | --- |
| `eventId` | Nhận diện event, hỗ trợ deduplication | Tạo ID không ổn định hoặc thiếu ID. |
| `orderId` | Liên kết event với aggregate/đơn hàng | Gửi mã đơn khác với đơn được lưu. |
| `customerId` | Hỗ trợ liên kết nghiệp vụ | Gắn sai khách hàng. |
| `sku`, `quantity` | Dữ liệu nghiệp vụ cần downstream | Mất hoặc đảo dữ liệu. |
| `totalVnd` | Giá trị tiền của đơn | Gửi tổng tiền sai hoặc chưa được tính đúng. |
| `occurredAt` | Thời điểm nghiệp vụ | Sử dụng đồng hồ khó kiểm soát hoặc timestamp không nhất quán. |
| `schemaVersion` | Giúp consumer quản lý phiên bản hợp đồng | Không cập nhật version khi schema thay đổi tương thích theo chính sách. |

Một test chỉ cần kiểm tra **những trường thuộc hợp đồng**. Ví dụ, nếu `traceId` chỉ là metadata do adapter gắn vào lúc gửi, unit test SUT không cần giả định chính xác định dạng trace ID trừ khi nghiệp vụ có yêu cầu.

### Lựa chọn giữa verify trực tiếp, argThat và captor

**So sánh record trực tiếp** khi biết mọi giá trị:

```java
verify(publisher).publish(new OrderCreatedEvent(
        "EVT-101", "ORD-101", "C-7",
        "SKU-BAG", 2, 300_000L, FIXED_NOW, 1));
```

Vì Java record có `equals` theo giá trị của các component trong ví dụ, cách này ngắn và đủ mạnh.

**Dùng `argThat` cho một điều kiện rõ ràng:**

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(publisher).publish(argThat(event ->
        event != null
                && event.orderId().equals("ORD-101")
                && event.totalVnd() == 300_000L));
```

Điều kiện trên cố ý chỉ bảo vệ hai trường. Nó không phát hiện `customerId` hay `schemaVersion` sai. Không nên giấu nhiều assertion lớn vào một lambda khó đọc.

**Dùng `ArgumentCaptor`** khi muốn tên assertion giúp chẩn đoán trường sai, hoặc khi cần so sánh nhiều thông tin giữa event, order lưu và kết quả:

```java
ArgumentCaptor<OrderCreatedEvent> events =
        ArgumentCaptor.forClass(OrderCreatedEvent.class);

verify(publisher).publish(events.capture());

OrderCreatedEvent sent = events.getValue();
assertEquals("ORD-101", sent.orderId());
assertEquals(300_000L, sent.totalVnd());
```

Đoạn này là trích đoạn **sau khi SUT đã chạy**. `@Captor` chỉ giúp Mockito khởi tạo captor; nó không tự thu được lời gọi cho đến khi ta `verify(...capture())`.

## 8. Kiểm tra sự kiện không được phát: verification âm tính đúng chỗ

Trong nghiệp vụ, **không phát sự kiện** có thể quan trọng hơn cả phát:

- Đơn sai dữ liệu → không hỏi kho, không lưu, không publish.
- Hết hàng → không lưu, không publish.
- Kho lưu thất bại đồng bộ → không publish event thông báo đơn đã tạo.
- Lỗi nghiệp vụ được xác định trước bước lưu → không được phát sự kiện thành công.

Mockito cung cấp:

```java
verifyNoInteractions(publisher);
```

Nó chứng minh rằng **trong lịch sử tương tác của publisher mock chưa có lời gọi** tại thời điểm kiểm tra. Nếu chỉ cấm một loại event nhưng cho phép loại khác, dùng `never()` cho phương thức hoặc đối số phù hợp:

```java
import static org.mockito.Mockito.never;

// Ví dụ minh họa nếu mock có thể được gọi ở nơi khác:
verify(publisher, never()).publish(any(OrderCreatedEvent.class));
```

**Phân biệt với hệ thống thực:** test Mockito không chứng minh “message sẽ không bao giờ xuất hiện ở broker”. Nó chỉ chứng minh SUT không gọi publisher mock trong luồng kiểm thử cụ thể. Hệ thống thật có thể có job/outbox đang chạy, producer khác hoặc message trễ từ trước; chúng không nằm trong phạm vi mock hiện tại.

### Đừng clear/reset mock trước khi verify âm tính

`Mockito.clearInvocations(publisher)` xóa lịch sử cũ; `reset(publisher)` xóa cả stubbing lẫn lịch sử. Nếu gọi một trong hai rồi `verifyNoInteractions(publisher)`, test có thể báo xanh dù **publisher đã được gọi trước khi xóa**. Để bảo vệ hành vi “không phát trong kịch bản này”, dùng mock mới cho từng test và verify trước khi xóa bất kỳ dấu vết nào.

## 9. Kiểm tra thứ tự save rồi publish: hữu ích nhưng có giới hạn

Trong ví dụ, hợp đồng đơn giản quy định **không publish trước khi `save` hoàn tất bình thường**. Ta có thể kiểm tra thứ tự hai lời gọi:

```java
import org.mockito.InOrder;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.inOrder;

// Đặt sau khi SUT đã hoàn thành kịch bản thành công.
InOrder sequence = inOrder(store, publisher);

sequence.verify(store).save(any(StoredOrder.class));
sequence.verify(publisher).publish(any(OrderCreatedEvent.class));
```

Đoạn trên thuộc một test có đủ biến `store`, `publisher`. Nó chỉ kiểm tra **thứ tự những lời gọi tại boundary của Mockito**, không chứng minh transaction đã commit trước lúc message được gửi. Với nhiều hệ thống, `save(...)` có thể chỉ đăng ký thay đổi trong persistence context; SQL/commit diễn ra sau đó.

**Khi nào dùng `InOrder`?** Khi hợp đồng thực sự yêu cầu tuần tự tương tác (ví dụ một bước không được chạy trước bước khác). Nếu code refactor sang lưu cả order lẫn outbox trong một transaction, quy trình phát message sẽ chuyển sang worker riêng và unit test cũ kiểm tra `save → publish` có thể không còn thích hợp. **Test nên thay đổi theo hợp đồng mới**, không khóa cứng implementation cũ vô thời hạn.

Đối với quy tắc “save lỗi đồng bộ thì không gọi publisher”, test `saveFailureMustNotCallPublisher` ở mục 6 thường diễn đạt trực tiếp hơn.

## 10. Publisher trả void và publisher bất đồng bộ khác nhau thế nào?

Giao diện `void publish(Event)` là đơn giản nhất, nhưng **không biểu đạt bằng kiểu Java** việc chờ broker xác nhận. Nếu nghiệp vụ cần biết khi nào thao tác gửi được hoàn tất theo một điều kiện cụ thể, có thể dùng một API bất đồng bộ:

```java
import java.util.concurrent.CompletionStage;

record SendAck(String brokerRecordId) {}

interface AsyncEventPublisher {
    CompletionStage<SendAck> publish(OrderCreatedEvent event);
}

final class AsyncOrderNotifier {
    private final AsyncEventPublisher publisher;

    AsyncOrderNotifier(AsyncEventPublisher publisher) {
        this.publisher = publisher;
    }

    CompletionStage<String> notifyBroker(OrderCreatedEvent event) {
        return publisher.publish(event)
                .thenApply(SendAck::brokerRecordId);
    }
}
```

Trong thiết kế này, **`SendAck` phải có định nghĩa rõ**: nó là thông tin *adapter cho biết đã đáp ứng điều kiện gửi nào*, không tự là “consumer đã xử lý”. Nếu adapter hoàn thành future ngay khi đưa message vào buffer thì kết quả chỉ có mức tương ứng. Nếu adapter hoàn thành sau broker ack, kết quả có thể nói nhiều hơn, nhưng vẫn chưa chứng minh xử lý downstream.

### Unit test mô phỏng acknowledgement theo thời gian

```java
import java.time.Instant;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class AsyncOrderNotifierTest {
    @Test
    void completesWhenPublisherFutureCompletes() {
        AsyncEventPublisher publisher =
                mock(AsyncEventPublisher.class);
        AsyncOrderNotifier sut = new AsyncOrderNotifier(publisher);

        OrderCreatedEvent event = new OrderCreatedEvent(
                "EVT-201", "ORD-201", "C-7",
                "SKU-BAG", 2, 300_000L,
                Instant.parse("2026-10-15T09:30:00Z"), 1);

        CompletableFuture<SendAck> pending = new CompletableFuture<>();
        when(publisher.publish(event)).thenReturn(pending);

        CompletionStage<String> result = sut.notifyBroker(event);
        assertFalse(result.toCompletableFuture().isDone());

        // Test điều khiển thời điểm hoàn tất future; KHÔNG có broker thật.
        pending.complete(new SendAck("BROKER-REC-7"));

        assertEquals("BROKER-REC-7",
                result.toCompletableFuture().join());
        verify(publisher).publish(event);
    }
}
```

Test chứng minh `AsyncOrderNotifier` kết nối phản hồi của một collaborator **đã được mock** với kết quả trả về đúng cách. Nó **không chứng minh broker phát ra một ack thật**. Để xác minh hành vi adapter khi client gửi thành công/thất bại hoặc broker xác nhận, cần test adapter/broker thật theo contract của transport đã chọn.

### Timeout và trạng thái không xác định

Một publisher thật có thể gửi message thành công nhưng không nhận được acknowledgement do mất kết nối. Nếu phía producer thấy timeout và retry, broker có thể đã giữ message lần đầu. Do đó:

- **“Timeout” không luôn tương đương “chắc chắn chưa gửi”.**
- **“Đã có broker ack” không luôn tương đương “consumer đã xử lý”.**
- **“Consumer nhận message” không luôn tương đương “tác dụng phụ đã commit”.**

Đừng viết unit test `thenThrow(new TimeoutException(...))` rồi kết luận hệ thống không có message trùng; kết luận đó cần một chiến lược delivery/idempotency và kiểm thử hệ thống thực.

## 11. Retry, gửi trùng và idempotency: điều Mockito không tự bảo đảm

Trong nhiều hệ thống message, retry và redelivery là thực tế cần chấp nhận. Các khái niệm hay bị lẫn:

| Thuật ngữ | Ý nghĩa | Ví dụ câu hỏi cần kiểm tra |
| --- | --- | --- |
| **At-most-once** | Một cố gắng có thể mất message nhưng hạn chế gửi lại. | Có chấp nhận mất event không? |
| **At-least-once** | Gửi lại khi chưa chắc thành công; consumer có thể thấy trùng. | Handler có xử lý event ID lặp an toàn không? |
| **Idempotency** | Xử lý lại cùng ý định/event không làm nhân đôi tác dụng phụ. | Event `EVT-101` được nhận hai lần có tạo hai khoản thu không? |
| **Exactly-once** | Thuộc về một phạm vi bảo đảm cụ thể của hệ thống/transport. | Bảo đảm áp dụng cho broker, stream processing hay cả DB ngoài? |

Không nên dùng câu “Kafka/RabbitMQ bảo đảm exactly once nên khỏi cần idempotency” như một nguyên tắc phổ quát. Từng broker, cơ chế transaction và phía consumer có phạm vi bảo đảm khác nhau; tác dụng phụ ở database/dịch vụ bên ngoài có thể nằm **ngoài** phạm vi đó.

### Vì sao eventId đáng kiểm tra?

Giả sử `OrderCreatedEvent` có `eventId = "EVT-101"`. Khi retry **chính sự kiện này**, producer nên giữ ID đó theo thiết kế, thay vì tạo `EVT-102` chỉ vì đây là lần thử thứ hai, nếu downstream dùng ID để deduplicate. Unit test có thể bắt lỗi sinh ID sai tại SUT, nhưng **không chứng minh** consumer đã triển khai dedup đúng.

Một consumer muốn idempotent có thể:

1. Nhận event với ID ổn định.
2. Kiểm tra ID đã xử lý chưa theo một cơ chế lưu trữ có tính nhất quán phù hợp.
3. Thực hiện nghiệp vụ và ghi nhận event đã xử lý **trong ranh giới transaction đáng tin cậy**, nếu có thể.
4. Xác nhận/commit việc nhận message theo hợp đồng transport.

Nếu kiểm tra “đã xử lý?” rồi thực hiện nghiệp vụ trong hai bước không atomic, hai worker vẫn có thể race. Đây là lý do cần test concurrency/transaction trong phạm vi integration; Mockito `verify(publisher, times(1))` không thể bảo đảm downstream không xử lý hai lần.

## 12. Transactional outbox: khi lưu DB và gửi broker không atomic

Trong ví dụ `OrderWorkflowService`, SUT gọi:

```java
store.save(order);
publisher.publish(event);
```

Hai bước có thể tạo ra **dual-write problem**:

- Database lưu đơn thành công nhưng publisher/broker thất bại → đơn tồn tại nhưng event mất hoặc chưa gửi.
- Publisher gửi thành công nhưng commit database thất bại → downstream nhận event về một đơn chưa commit.
- Publisher timeout sau khi broker đã nhận → retry có thể tạo message trùng.

**Transactional outbox** là một hướng thiết kế: thay vì publish trực tiếp trong transaction tạo đơn, ứng dụng ghi **order và outbox event record** vào cùng transaction database; một worker sau đó đọc outbox và gửi message. Khi broker xác nhận theo contract, worker đánh dấu đã gửi hoặc lên lịch retry. Điều này giảm nguy cơ đơn được commit mà không có dấu vết event cần phát, nhưng **không tự loại bỏ duplicate delivery**.

```mermaid
flowchart LR
    S["Order service"] --> T["DB transaction"]
    T --> O["Order row"]
    T --> X["Outbox row"]
    X --> W["Outbox worker"]
    W --> B["Broker"]
    B --> C["Consumer"]
    W -. "retry nếu cần" .-> X
```

### Unit test thay đổi thế nào với outbox?

Hợp đồng SUT có thể chuyển từ “gọi publisher trực tiếp” thành “ghi event vào outbox”:

```java
interface OutboxStore {
    void append(OrderCreatedEvent event);
}
```

Trong unit test của luồng tạo đơn mới, có thể capture:

```java
ArgumentCaptor<OrderCreatedEvent> eventCaptor =
        ArgumentCaptor.forClass(OrderCreatedEvent.class);

// Sau khi SUT gọi outbox.append(event):
verify(outbox).append(eventCaptor.capture());

assertEquals("ORD-101", eventCaptor.getValue().orderId());
assertEquals("EVT-101", eventCaptor.getValue().eventId());
```

Đây là **trích đoạn cho thiết kế outbox thay thế**, không chạy trực tiếp với `OrderWorkflowService` ở mục 5 vì class đó đang gọi `publisher`. Test unit chỉ chứng minh SUT **yêu cầu ghi outbox**. Muốn chứng minh order và outbox **commit atomic**, cần integration test của transaction/DB thực. Sau đó test worker riêng cho việc gửi/retry, và consumer riêng cho idempotency.

**Đừng tiếp tục giữ `verify(publisher).publish(...)` trong unit test tạo đơn** nếu sau refactor hợp đồng đã chuyển sang outbox, bởi publisher khi ấy thuộc về worker khác.

## 13. Kiểm thử consumer: gọi handler trong unit test vẫn chưa phải nhận từ broker

Để minh họa đối tượng cần kiểm tra ở phía nhận, giả sử có handler:

```java
interface NotificationPort {
    void enqueueOrderNotice(String customerId, String orderId);
}

final class OrderCreatedHandler {
    private final NotificationPort notifications;

    OrderCreatedHandler(NotificationPort notifications) {
        this.notifications = notifications;
    }

    void onEvent(OrderCreatedEvent event) {
        notifications.enqueueOrderNotice(
                event.customerId(), event.orderId());
    }
}
```

Unit test sau là **test của logic handler**, không phải test đường đi của message:

```java
import java.time.Instant;

import org.junit.jupiter.api.Test;

import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class OrderCreatedHandlerTest {
    @Test
    void convertsReceivedEventIntoNotificationRequest() {
        NotificationPort notifications = mock(NotificationPort.class);
        OrderCreatedHandler sut =
                new OrderCreatedHandler(notifications);

        OrderCreatedEvent event = new OrderCreatedEvent(
                "EVT-101", "ORD-101", "C-7",
                "SKU-BAG", 2, 300_000L,
                Instant.parse("2026-10-15T09:30:00Z"), 1);

        // Test trực tiếp gọi handler: KHÔNG có broker.
        sut.onEvent(event);

        verify(notifications)
                .enqueueOrderNotice("C-7", "ORD-101");
    }
}
```

Test này chứng minh: **nếu** handler nhận một event hợp lệ, nó gọi notification port với dữ liệu đúng. Nó **không chứng minh** listener đã subscribe đúng topic, serializer/deserializer tương thích, broker cấp message, ack sau xử lý hay redelivery hoạt động.

Để kiểm tra **message thực sự tới consumer**, cần chạy listener/adapter và transport cần thiết, gửi message qua cùng cơ chế production rồi chờ điều kiện quan sát được (ví dụ một bản ghi trạng thái hoặc một thông báo được enqueue), thay vì chỉ gọi `onEvent(...)` từ test.

## 14. Thang kiểm thử phù hợp cho hệ thống có broker

| Loại test | Thành phần thật | Có thể kết luận | Không nên kết luận |
| --- | --- | --- | --- |
| **Producer unit test** | SUT + record/event thật; publisher mock | Event đúng trường, đúng nhánh phát/không phát. | Message được broker nhận. |
| **Producer adapter test** | Adapter serialization/mapping thật; transport giả hoặc embedded phù hợp | Topic/key/header/payload đưa cho client đúng. | Broker sản xuất hay consumer đã nhận. |
| **Broker integration test** | Adapter và broker test thật | Kết nối, serialization, gửi/ack/đọc theo broker và cấu hình test. | Tất cả môi trường production đều giống test. |
| **Consumer unit test** | Handler thật; downstream port mock/fake | Logic xử lý event hợp lệ và nhánh lỗi. | Listener được kích hoạt từ broker. |
| **Consumer integration test** | Listener, serializer, broker và persistence phù hợp | Event được nhận và có kết quả quan sát được, xử lý retry theo kịch bản. | Mọi tình huống lỗi mạng/production đã được bao phủ. |
| **End-to-end test** | Các thành phần cần thiết của workflow | Đơn được tạo, message đi qua và thay đổi nghiệp vụ ở đích. | Tính đúng đắn tuyệt đối với mọi race/failure chưa kiểm thử. |

### Chờ sự kiện bất đồng bộ đúng cách

Trong integration test, consumer có thể xử lý sau một độ trễ không xác định. Không nên `Thread.sleep(1000)` rồi giả định một giây luôn đủ: trên CI chậm, test sẽ flake; trên máy nhanh, test sẽ chờ thừa.

Hãy chờ đến **một điều kiện quan sát được** với timeout có giới hạn, ví dụ “repository của consumer có bản ghi cho `orderId`”, hoặc sử dụng cơ chế lắng nghe/đếm completion do test kiểm soát. Timeout ở đây là giới hạn test, **không phải chứng minh chắc chắn message đã mất**; khi test timeout, cần thu thập log, correlation ID và trạng thái broker để tìm nguyên nhân.

Nếu cần kiểm tra delivery guarantee, hãy mô phỏng những điều kiện có ý nghĩa: broker unavailable, consumer lỗi giữa xử lý và ack, redelivery cùng `eventId`, hoặc publisher timeout nhưng broker đã ghi nhận. Các trường hợp này thuộc integration/contract test, không nên cố tái tạo toàn bộ bằng một mock object trả giá trị cố định.

## 15. Test double: mock, stub, fake, spy trong bối cảnh event

Một số lựa chọn có thể phù hợp tùy phạm vi:

| Loại/ vai trò | Ví dụ | Khi phù hợp |
| --- | --- | --- |
| **Mock publisher** | `@Mock EventPublisher publisher` + `verify(...)` | Kiểm tra SUT phát/không phát với payload đúng. |
| **Stub publisher** | `doThrow(...).when(publisher).publish(...)` | Kiểm thử nhánh xử lý exception đồng bộ. |
| **Fake publisher** | In-memory publisher thu event vào `List` | Test nhiều bước muốn xem các event được yêu cầu phát; không có broker thật. |
| **Spy publisher** | `spy(realPublisher)` | Thường **không nên** với publisher có I/O: có thể gửi thật. |
| **Real adapter + broker** | Publisher triển khai thật trong integration test | Cần chứng minh gửi, ack, serialization và delivery thực tế. |

### Fake ghi nhận sự kiện không phải broker

Ví dụ fake in-memory tối giản:

```java
import java.util.ArrayList;
import java.util.List;

final class RecordingEventPublisher implements EventPublisher {
    private final List<OrderCreatedEvent> published =
            new ArrayList<>();

    @Override
    public void publish(OrderCreatedEvent event) {
        published.add(event);
    }

    List<OrderCreatedEvent> publishedEvents() {
        return List.copyOf(published);
    }
}
```

Trong một test đồng bộ, bạn có thể tiêm fake này vào SUT và assert danh sách sự kiện. Tuy nhiên, fake chỉ ghi vào RAM **trong tiến trình test**; nó không serialize, không kết nối broker, không phản ánh partition, offset, ack, retention, redelivery, authorization hay lỗi mạng.

**Cẩn trọng:** `ArrayList` không thread-safe. Nếu SUT publish từ nhiều luồng, phải thiết kế fake an toàn luồng và có điểm đồng bộ xác định, hoặc dùng test infrastructure phù hợp. Không suy từ fake này rằng broker production đảm bảo ordering.

## 16. Những lỗi phổ biến và cách sửa

| Dấu hiệu test | Sai lầm | Cách điều chỉnh |
| --- | --- | --- |
| `verify(publisher).publish(any())` pass rồi báo “consumer đã nhận” | Đồng nhất lời gọi port với delivery | Chỉ kết luận L1; thêm integration test L3–L5. |
| Không stub publisher `void` và cho rằng broker đã gửi thành công | Mock `void` mặc định không làm gì | Dùng mock để kiểm tra tương tác; adapter test cho gửi thật. |
| Test chỉ kiểm tra số lần publish | Payload có thể sai | So sánh event record hoặc dùng `ArgumentCaptor` kiểm tra trường. |
| Assertion event có timestamp thay đổi theo máy | SUT gọi `Instant.now()` trực tiếp | Inject `Clock.fixed(...)`. |
| `doThrow` rồi kết luận message chắc chắn chưa tới broker | Timeout/lỗi có thể không rõ kết quả ngoài thực tế | Xem contract của adapter, kiểm thử retry/idempotency. |
| `verifyNoInteractions(publisher)` sau `clearInvocations` | Xóa lịch sử cần kiểm tra | Dùng mock mới và verify trước khi xóa. |
| Chỉ verify publisher mà không verify nhánh save lỗi | Có thể phát event dù lưu thất bại | Test store throw, assert không publish. |
| `verify(publisher, times(1))` rồi tuyên bố exactly-once | Mockito chỉ đếm lời gọi SUT trong test | Thiết kế dedup, kiểm tra consumer/transaction. |
| Mock consumer trong producer test rồi verify consumer | Hai object không tự nối qua broker | Kiểm tra consumer riêng hoặc tích hợp qua broker thật. |
| Spy một producer adapter thật | Có thể tạo I/O/tác dụng phụ | Mock interface; chỉ chạy adapter thật ở integration test. |
| Test yêu cầu thứ tự save/publish sau khi đã dùng outbox | Khóa implementation cũ | Cập nhật test theo hợp đồng mới: ghi order + outbox atomic. |
| Event mutable bị sửa sau publish | Captor giữ tham chiếu, không snapshot | Ưu tiên immutable record hoặc snapshot tại thời điểm gọi. |

### ArgumentCaptor giữ tham chiếu, không ghi snapshot

Trong bài này `OrderCreatedEvent` là record với những component bất biến, nên việc capture khá an toàn. Nhưng nếu publisher nhận một event object mutable rồi SUT sửa nó **sau** lời gọi `publish`, captor sẽ thấy object ở trạng thái cuối. `capture()` **không tự tạo bản sao tại thời điểm publish**.

Để kiểm tra dữ liệu **ngay khi lời gọi xảy ra**, có thể dùng `doAnswer(...)` để snapshot những trường quan trọng vào một record bất biến, hoặc thiết kế event immutable từ đầu. Không nên xây một Answer quá phức tạp chỉ để thay thế `ArgumentCaptor` khi payload vốn đã bất biến.

### Có cần verifyNoMoreInteractions không?

Không dùng `verifyNoMoreInteractions(publisher)` như bước mặc định ở mọi test. Chỉ kiểm tra **không có lời gọi ngoài dự kiến** nếu đó thực sự là yêu cầu, ví dụ một thao tác được phép phát **đúng một event** và không được phát thêm loại khác. `verify(publisher).publish(expected)` mặc định kiểm tra có đúng một lời gọi **khớp với đối số đó**, nhưng không tự chứng minh mọi phương thức/lời gọi khác trên mock đều vắng mặt.

Nếu mục tiêu là không phát sự kiện trùng, hãy định nghĩa rõ **trùng trong phạm vi nào**: một lời gọi SUT, một transaction, một message gửi lại hay một side effect tại consumer. Mỗi phạm vi có cách kiểm thử khác nhau.

## 17. Checklist khi kiểm thử bộ phát sự kiện

Trước khi kết luận một ca test event-driven thành công, hãy tự hỏi:

1. **Tôi đang chứng minh mức L1, L2, L3, L4 hay L5?** Đặt tên test và báo cáo khớp phạm vi.
2. **SUT có chạy thật không?** Đừng mock `OrderWorkflowService.place(...)` rồi lại xác minh mock trả đúng giá trị mình đã stub.
3. **Publisher có thật sự là boundary cần cô lập?** Dùng mock interface thay vì spy adapter có I/O.
4. **Đã kiểm tra payload chưa?** Event ID, aggregate ID, giá trị tiền, trường miền nghiệp vụ, timestamp/version theo contract.
5. **Dữ liệu kỳ vọng độc lập chưa?** Tránh lấy expected từ chính SUT hoặc dùng `any()` che dữ liệu sai.
6. **Nhánh không phát đã được kiểm tra?** Validation, hết hàng, lỗi save.
7. **Khi publish lỗi, test có kết luận đúng mức?** Chỉ biết exception/tương tác tại mock; không tự suy DB rollback hoặc broker chưa nhận.
8. **API đồng bộ hay bất đồng bộ?** Nếu dùng future, test sự hoàn thành và thất bại theo contract; không tự hiểu là consumer đã xử lý.
9. **Có nguy cơ trùng message không?** Event ID ổn định, retry và consumer idempotency phải được thiết kế/kiểm tra ở đúng tầng.
10. **Có dual-write không?** Xem xét transactional outbox và integration test cho tính atomic của order/outbox.
11. **Test có quá chặt implementation không?** Chỉ verify tương tác quan trọng; hạn chế đếm helper/order không thuộc hợp đồng.
12. **Cần test consumer thật không?** Tạo test qua listener/adapter và broker khi yêu cầu là “đã nhận/xử lý”.
13. **Tài nguyên/asynchronous task có được chờ có giới hạn không?** Tránh sleep tùy ý, kiểm tra điều kiện cuối.
14. **Khi refactor sang outbox, hợp đồng test có thay đổi tương ứng không?** Đừng giữ verify gọi publisher trực tiếp nếu service mới chỉ ghi outbox.

## 18. Bài tập tự kiểm tra

**Bài 1.** `verify(publisher).publish(new OrderCreatedEvent(...))` pass. Kết luận nào là chính xác?

**Đáp án:** SUT đã gọi method `publish` trên mock với đối số khớp trong lượt test. Không thể kết luận broker thật đã nhận hoặc consumer đã xử lý.

**Bài 2.** Publisher là interface có `void publish(OrderCreatedEvent event)`. Có cần `doNothing()` chỉ để test một ca phát thành công không?

**Đáp án:** Không. `void` trên mock thông thường mặc định không làm gì. Hãy chạy SUT rồi `verify`/capture đúng payload.

**Bài 3.** Muốn biết `orderId` và `totalVnd` thực SUT gửi, thay vì chỉ verify `any()`, dùng gì?

**Gợi ý:**

```java
ArgumentCaptor<OrderCreatedEvent> captor =
        ArgumentCaptor.forClass(OrderCreatedEvent.class);

verify(publisher).publish(captor.capture());

assertEquals("ORD-101", captor.getValue().orderId());
assertEquals(300_000L, captor.getValue().totalVnd());
```

**Bài 4.** SUT từ chối đơn hết hàng trước khi lưu. Vì sao cần `verifyNoInteractions(publisher)`?

**Đáp án:** Vì không được thông báo tạo đơn thành công khi chưa có đơn hợp lệ. Đây là kiểm chứng một **tác dụng phụ bị chặn** ở ranh giới SUT; không phải kiểm chứng broker không có message nào từ các nguồn khác.

**Bài 5.** `store.save(order)` đã được gọi; sau đó publisher mock ném `IllegalStateException`. Có thể kết luận DB tự rollback không?

**Đáp án:** Không. Mock repository không có transaction thật. Cần xem transaction/adapter và integration test để biết commit/rollback thực tế.

**Bài 6.** Một publisher thật timeout nhưng broker đã ghi message. Retry có thể gây gì?

**Đáp án:** Message trùng hoặc tác dụng phụ lặp ở consumer. Cần event ID ổn định, chiến lược retry và xử lý idempotent theo contract, kèm test phù hợp.

**Bài 7.** Một test gọi trực tiếp `handler.onEvent(event)` rồi verify notification port. Nó chứng minh điều gì?

**Đáp án:** Chứng minh logic handler khi **được gọi trực tiếp với event đó**. Nó không chứng minh broker giao message, listener subscribe đúng hay consumer ack đúng.

**Bài 8.** Với transactional outbox, unit test của service tạo đơn thường nên verify gì thay vì `publisher.publish(...)`?

**Đáp án:** Đúng yêu cầu ghi order và outbox event, kiểm tra payload/ID. Việc order + outbox **commit cùng transaction** cần integration test của database.

**Bài 9.** Hai lời gọi `publish` được capture trong một test. Nên dùng `getValue()` hay `getAllValues()` để kiểm tra cả hai?

**Đáp án:** `getAllValues()` sau `verify(publisher, times(2)).publish(captor.capture())`; `getValue()` chỉ lấy đối số cuối cùng.

**Bài 10.** Có nên dùng `verifyNoMoreInteractions(publisher)` trong mọi ca để bảo đảm exactly-once không?

**Đáp án:** Không. Nó kiểm tra các tương tác mock chưa verify trong phạm vi test, không bảo đảm delivery/processing exactly-once trên broker/consumer. Chỉ dùng khi việc cấm lời gọi bổ sung là hợp đồng thực sự.

**Bài 11.** Nếu adapter trả `CompletionStage<SendAck>`, future đã hoàn tất có chắc chắn nghĩa là consumer đã xử lý nghiệp vụ chưa?

**Đáp án:** Không. Phải đọc contract `SendAck` của adapter: có thể chỉ tương ứng với gửi/ghi nhận ở broker. Consumer processing là bước khác.

**Bài 12.** Một yêu cầu nghiệp vụ nói “gửi event OrderCreated để downstream tạo thông báo”. Nên có những tầng test nào?

**Gợi ý:** Unit test producer xác minh event; adapter/broker integration test xác minh gửi/ack và serializer; consumer unit test xác minh logic handler; integration/end-to-end test quan sát thông báo thực sự được tạo nếu yêu cầu đòi bằng chứng xuyên hệ thống.

## Ghi nhớ

**Mockito mock của `EventPublisher` chỉ quan sát ranh giới lời gọi từ SUT.** Dùng `verify(publisher).publish(expected)` hoặc `ArgumentCaptor` để khẳng định payload, `verifyNoInteractions` cho nhánh không được phát và `doThrow` để kiểm tra lỗi đồng bộ. Đừng đồng nhất **đã gọi publish** với **broker đã nhận**, **consumer đã nhận** hoặc **nghiệp vụ downstream đã hoàn tất**. Với yêu cầu delivery, retry, idempotency và giao dịch giữa DB/broker, cần thiết kế ranh giới rõ (có thể dùng outbox) và bổ sung adapter, integration/contract hoặc end-to-end test phù hợp. Kiểm thử đúng mức đem lại bằng chứng đáng tin hơn và tránh khiến Mockito test dễ vỡ vì những chi tiết ngoài phạm vi của SUT.
