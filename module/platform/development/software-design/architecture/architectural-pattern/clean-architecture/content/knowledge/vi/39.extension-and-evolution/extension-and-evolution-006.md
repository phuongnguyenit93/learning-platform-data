# Đánh giá việc tách dịch vụ qua yêu cầu triển khai và nhất quán dữ liệu

Tách một module thành dịch vụ độc lập là quyết định về vận hành và quyền sở hữu dữ liệu, không chỉ là chuyển code sang một tiến trình khác. Một dịch vụ riêng có thể được triển khai, mở rộng, bảo mật và chịu lỗi độc lập; đổi lại, giao tiếp qua mạng có độ trễ, timeout, lỗi từng phần, phiên bản hợp đồng và dữ liệu nhất quán theo thời gian. Trong Clean Architecture, use case vẫn phụ thuộc vào port do phía ứng dụng sở hữu; adapter giao tiếp mạng và cơ chế lưu trữ nằm bên ngoài.

Hãy chỉ tách khi lợi ích triển khai hoặc quyền sở hữu đủ lớn để bù chi phí phân tán. Nếu các phần vẫn cần thay đổi cùng nhau và phải cập nhật dữ liệu nguyên tử thường xuyên, modular monolith có thể là lựa chọn phù hợp hơn. Ranh giới module rõ ràng là bước chuẩn bị hữu ích trước khi quyết định ranh giới dịch vụ.

## 1. Đánh giá nhu cầu triển khai độc lập

Một dịch vụ riêng thường có lý do thực tế như:

- **Nhịp phát hành khác nhau:** nhóm sở hữu cần phát hành thường xuyên mà không chờ toàn bộ ứng dụng.
- **Nhu cầu mở rộng khác nhau:** một năng lực có tải hoặc đặc tính tài nguyên khác biệt rõ rệt.
- **Cách vận hành riêng:** cần SLO, lịch bảo trì, khả năng phục hồi hoặc mức độ sẵn sàng khác.
- **Ranh giới bảo mật hoặc tuân thủ:** dữ liệu và quyền truy cập cần được cô lập.
- **Quyền sở hữu rõ:** một nhóm chịu trách nhiệm từ API, dữ liệu đến trực vận hành.

Không nên tách chỉ vì package lớn, muốn dùng công nghệ mới hoặc vì microservices đang phổ biến. Một dịch vụ độc lập cần pipeline build/deploy, cấu hình, secrets, quan sát hệ thống, cảnh báo, xử lý sự cố, quản lý hợp đồng và năng lực trực vận hành. Nếu nhóm chưa có khả năng duy trì các phần đó, chi phí có thể vượt lợi ích.

| Câu hỏi | Bằng chứng nên có trước khi tách |
| --- | --- |
| Có cần phát hành độc lập không? | Tần suất release, thời gian chờ phối hợp và tác động của release toàn hệ thống |
| Có cần scale độc lập không? | Số liệu tải, CPU, bộ nhớ, throughput và latency theo năng lực |
| Có cần cô lập lỗi không? | Sự cố trước đây, blast radius và SLO riêng |
| Ai sở hữu dịch vụ? | Nhóm chịu trách nhiệm API, dữ liệu, bảo mật và on-call |
| Có thể vận hành được không? | CI/CD, dashboard, alert, tracing, backup, restore và runbook |

## 2. Đánh giá yêu cầu nhất quán dữ liệu

Trước khi chia tiến trình, xác định invariant nào cần được bảo vệ và dữ liệu nào phải thay đổi cùng nhau. Nếu một thao tác cần cập nhật hai bảng trong cùng database và phải thành công hoặc rollback cùng lúc, đặt chúng ở hai dịch vụ sẽ làm mất transaction cục bộ đó.

Phân biệt ba dạng yêu cầu:

| Dạng nhất quán | Đặc điểm | Cách thường dùng |
| --- | --- | --- |
| Nguyên tử trong một ranh giới | Nhiều thay đổi phải cùng commit hoặc rollback | Một transaction cục bộ trong service sở hữu dữ liệu |
| Nhất quán theo thời gian | Các service cập nhật độc lập; trạng thái tạm thời được chấp nhận | Event, outbox, retry, consumer idempotent |
| Quy trình nhiều bước có bù trừ | Một bước sau có thể thất bại sau khi bước trước đã commit | Saga/process manager và hành động compensation |

Không dùng distributed transaction như giả định mặc định. Two-phase commit có thể phù hợp với một số hệ thống và nền tảng cụ thể, nhưng làm tăng coupling vận hành và thường không sẵn có giữa các dịch vụ độc lập. Với nhiều hệ thống, local transaction kết hợp outbox và saga dễ kiểm soát hơn.

Hãy hỏi nghiệp vụ có chấp nhận trạng thái trung gian hay không. Ví dụ, đơn hàng có thể ở `PENDING_STOCK` trong vài giây khi kho xác nhận giữ hàng. Nếu nghiệp vụ yêu cầu khách chỉ thấy đơn đã xác nhận sau khi giữ được hàng, API có thể trả trạng thái đang xử lý và cung cấp truy vấn trạng thái; không nên giả vờ rằng hai database đã cập nhật nguyên tử.

## 3. Ví dụ: có nên tách Inventory khỏi Ordering?

Giả sử hệ thống hiện tại có module `Ordering` và `Inventory` trong cùng một ứng dụng, cùng database. Tạo đơn hiện thực hiện trong một transaction: ghi đơn, giảm tồn kho và xác nhận đơn. Nhóm kho muốn phát hành thuật toán phân bổ tồn kho độc lập và tải tăng mạnh theo mùa, trong khi nhóm đơn hàng có nhịp phát hành khác.

Đây là bằng chứng ủng hộ việc cân nhắc tách. Tuy nhiên, sau khi tách, không thể dựa vào một transaction SQL để ghi đơn và giữ hàng. Cần thiết kế lại luồng nghiệp vụ:

```mermaid
sequenceDiagram
    participant O as Ordering Service
    participant OD as Order DB + Outbox
    participant B as Message Broker
    participant I as Inventory Service
    participant ID as Inventory DB + Outbox
    O->>OD: Lưu Order(PENDING_STOCK) + StockReservationRequested
    OD-->>B: Outbox relay publish event
    B->>I: StockReservationRequested
    I->>ID: Reserve stock + lưu kết quả + Outbox
    ID-->>B: Publish StockReserved / StockRejected
    B->>O: Kết quả giữ hàng
    O->>OD: Chuyển Order sang CONFIRMED / REJECTED
```

Ordering sở hữu đơn hàng; Inventory sở hữu số lượng tồn và reservation. Ordering không cập nhật trực tiếp bảng tồn kho. Inventory không thay đổi trạng thái nội bộ của đơn hàng. Event là hợp đồng tích hợp, không phải entity của service phát event.

Luồng này có thể tạm thời hiển thị `PENDING_STOCK`. Nếu Inventory từ chối, Ordering chuyển đơn sang `REJECTED`. Nếu giữ hàng thành công nhưng thanh toán sau đó thất bại, Ordering gửi yêu cầu giải phóng reservation; Inventory xử lý lệnh giải phóng idempotent. Hành động bù trừ là một nghiệp vụ riêng, không phải rollback database xuyên service.

## 4. Giữ boundary Clean Architecture trong từng service

Trong Ordering, use case phụ thuộc vào port để lưu đơn và phát yêu cầu giữ hàng:

```java
import java.util.List;
import java.util.UUID;

record OrderId(String value) {}
record OrderLine(String sku, int quantity) {}
record PlaceOrderCommand(String customerId, List<OrderLine> lines) {
    PlaceOrderCommand { lines = lines == null ? List.of() : List.copyOf(lines); }
}
enum OrderStatus { PENDING_STOCK, CONFIRMED, REJECTED }
record StockReservationRequested(
    String eventId, String reservationId, String orderId, List<OrderLine> lines
) {
    StockReservationRequested { lines = List.copyOf(lines); }
}

interface OrderRepository {
    void save(Order order);
}

interface Outbox {
    void append(StockReservationRequested event);
}

interface TransactionBoundary {
    void run(Runnable work);
}

final class Order {
    private final OrderId id;
    private final String customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    private Order(OrderId id, String customerId, List<OrderLine> lines) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.status = OrderStatus.PENDING_STOCK;
    }

    static Order pending(String customerId, List<OrderLine> lines) {
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Thiếu khách hàng");
        }
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException("Đơn hàng phải có dòng hàng");
        }
        for (var line : lines) {
            if (line == null || line.sku() == null || line.sku().isBlank()
                    || line.quantity() <= 0) {
                throw new IllegalArgumentException("Dòng hàng không hợp lệ");
            }
        }
        return new Order(new OrderId(UUID.randomUUID().toString()), customerId, lines);
    }

    OrderId id() { return id; }
    String customerId() { return customerId; }
    List<OrderLine> lines() { return lines; }
    OrderStatus status() { return status; }

    void stockReserved() {
        requirePendingStock();
        status = OrderStatus.CONFIRMED;
    }

    void stockRejected() {
        requirePendingStock();
        status = OrderStatus.REJECTED;
    }

    private void requirePendingStock() {
        if (status != OrderStatus.PENDING_STOCK) {
            throw new IllegalStateException("Đơn không còn chờ giữ hàng");
        }
    }
}

final class PlaceOrderService {
    private final TransactionBoundary transaction;
    private final OrderRepository orders;
    private final Outbox outbox;

    PlaceOrderService(TransactionBoundary transaction, OrderRepository orders, Outbox outbox) {
        this.transaction = transaction;
        this.orders = orders;
        this.outbox = outbox;
    }

    OrderId execute(PlaceOrderCommand command) {
        Order order = Order.pending(command.customerId(), command.lines());
        String reservationId = "reservation-" + order.id().value();
        String eventId = UUID.randomUUID().toString();

        transaction.run(() -> {
            orders.save(order);
            outbox.append(new StockReservationRequested(
                eventId, reservationId, order.id().value(), order.lines()
            ));
        });
        return order.id();
    }
}
```

`OrderRepository`, `Outbox` và `TransactionBoundary` là port của ứng dụng. Adapter database triển khai repository và outbox trong cùng local transaction; relay đọc outbox sau commit rồi gửi message. `PlaceOrderService` không phụ thuộc Kafka, RabbitMQ, JDBC hay framework. Inbound adapter có thể là REST controller hoặc message consumer khác.

Trong Inventory, consumer nhận event, dùng `reservationId` làm khóa idempotency, ghi reservation và kết quả vào outbox trong một transaction cục bộ. Broker có thể giao message nhiều lần; consumer phải nhận diện `eventId` đã xử lý và không trừ tồn kho lần nữa. Ordering cũng phải xử lý `StockReserved` hoặc `StockRejected` idempotent trước khi cập nhật đơn.

## 5. Kiểm thử use case và tính idempotent

Unit test của Ordering xác nhận đơn và event được tạo trong cùng transaction boundary. Fake dưới đây giúp kiểm tra hợp đồng mà không cần broker hoặc database:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class PlaceOrderServiceTest {
    static class FakeOrders implements OrderRepository {
        final List<Order> saved = new ArrayList<>();
        public void save(Order order) { saved.add(order); }
    }

    static class FakeOutbox implements Outbox {
        final List<StockReservationRequested> events = new ArrayList<>();
        public void append(StockReservationRequested event) { events.add(event); }
    }

    @Test
    void creates_pending_order_and_reservation_event() {
        var orders = new FakeOrders();
        var outbox = new FakeOutbox();
        var useCase = new PlaceOrderService(Runnable::run, orders, outbox);

        var id = useCase.execute(new PlaceOrderCommand(
            "customer-1", List.of(new OrderLine("SKU-1", 2))
        ));

        assertEquals(1, orders.saved.size());
        assertEquals(OrderStatus.PENDING_STOCK, orders.saved.get(0).status());
        assertEquals(id, orders.saved.get(0).id());
        assertEquals("customer-1", orders.saved.get(0).customerId());
        assertEquals(1, outbox.events.size());
        assertEquals(id.value(), outbox.events.get(0).orderId());
        assertEquals("SKU-1", outbox.events.get(0).lines().get(0).sku());
    }

    @Test
    void rejects_empty_order_before_persisting_or_publishing() {
        var orders = new FakeOrders();
        var outbox = new FakeOutbox();
        var useCase = new PlaceOrderService(Runnable::run, orders, outbox);

        assertThrows(IllegalArgumentException.class, () -> useCase.execute(
            new PlaceOrderCommand("customer-1", List.of())
        ));

        assertTrue(orders.saved.isEmpty());
        assertTrue(outbox.events.isEmpty());
    }
}
```

Trong test thực tế, fake transaction nên ghi nhận việc gọi `orders.save` và `outbox.append` trong cùng callback; integration test phải xác nhận rollback cả hai khi ghi outbox thất bại. Không dùng `Runnable::run` để chứng minh tính nguyên tử của database; nó chỉ giúp unit test chạy callback đồng bộ.

Một consumer Inventory có thể kiểm tra idempotency theo cách sau:

```java
import java.util.List;

interface ProcessedEvents {
    boolean contains(String eventId);
    void mark(String eventId);
}

interface Inventory {
    boolean reserve(String reservationId, List<OrderLine> lines);
}

record StockReservationResult(
    String eventId, String reservationId, String orderId, boolean reserved
) {}

interface InventoryOutbox {
    void append(StockReservationResult result);
}

final class ReserveStockHandler {
    private final TransactionBoundary transaction;
    private final ProcessedEvents processed;
    private final Inventory inventory;
    private final InventoryOutbox outbox;

    ReserveStockHandler(TransactionBoundary transaction, ProcessedEvents processed,
                        Inventory inventory, InventoryOutbox outbox) {
        this.transaction = transaction;
        this.processed = processed;
        this.inventory = inventory;
        this.outbox = outbox;
    }

    void handle(StockReservationRequested event) {
        transaction.run(() -> {
            if (processed.contains(event.eventId())) return;
            boolean reserved = inventory.reserve(event.reservationId(), event.lines());
            outbox.append(new StockReservationResult(
                event.eventId(), event.reservationId(), event.orderId(), reserved
            ));
            processed.mark(event.eventId());
        });
    }
}
```

`ProcessedEvents.mark` và thay đổi tồn kho phải commit cùng transaction trong Inventory. `reservationId` cũng cần unique constraint để bảo vệ trước trường hợp hai consumer xử lý đồng thời cùng reservation. Nếu inventory nằm ở hệ thống ngoài, adapter cần dùng idempotency key của hệ thống đó và có cơ chế đối soát.

Test consumer nhận cùng event hai lần nhưng chỉ thực hiện reservation một lần:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.HashSet;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;
import org.junit.jupiter.api.Test;

class ReserveStockHandlerTest {
    static class FakeProcessedEvents implements ProcessedEvents {
        final Set<String> ids = new HashSet<>();
        public boolean contains(String eventId) { return ids.contains(eventId); }
        public void mark(String eventId) { ids.add(eventId); }
    }

    static class FakeInventory implements Inventory {
        int reservations;
        public boolean reserve(String reservationId, List<OrderLine> lines) {
            reservations++;
            return true;
        }
    }

    static class FakeInventoryOutbox implements InventoryOutbox {
        final List<StockReservationResult> results = new ArrayList<>();
        public void append(StockReservationResult result) { results.add(result); }
    }

    @Test
    void duplicate_delivery_does_not_reserve_stock_twice() {
        var processed = new FakeProcessedEvents();
        var inventory = new FakeInventory();
        var outbox = new FakeInventoryOutbox();
        var handler = new ReserveStockHandler(Runnable::run, processed, inventory, outbox);
        var event = new StockReservationRequested(
            "event-1", "reservation-1", "order-1", List.of(new OrderLine("SKU-1", 2))
        );

        handler.handle(event);
        handler.handle(event);

        assertEquals(1, inventory.reservations);
        assertEquals(Set.of("event-1"), processed.ids);
        assertEquals(1, outbox.results.size());
        assertEquals("order-1", outbox.results.get(0).orderId());
    }
}
```

Đây là unit test cho nhánh deduplication. Integration test vẫn cần xác nhận việc lưu processed event và thay đổi tồn kho thực sự nằm trong cùng transaction, đồng thời có unique constraint để bảo vệ khi hai consumer chạy đồng thời.

## 6. Ma trận quyết định: giữ modular monolith hay tách dịch vụ

| Điều kiện thực tế | Nên ưu tiên |
| --- | --- |
| Các năng lực phát hành cùng nhau, tải tương tự, cần transaction nguyên tử thường xuyên | Modular monolith với module boundary rõ |
| Một năng lực cần scale hoặc release độc lập, có owner và pipeline riêng | Cân nhắc dịch vụ độc lập |
| Hai phần dùng chung nhiều bảng và thường xuyên cập nhật cùng invariant | Giữ cùng ranh giới dữ liệu; chưa tách service |
| Nghiệp vụ chấp nhận trạng thái pending và xử lý eventual consistency | Có thể tách qua event/outbox |
| Chưa có tracing, alert, retry, backup/restore và on-call | Củng cố vận hành trước khi tách |
| Lý do duy nhất là codebase hoặc package lớn | Tái cấu trúc module trước, đo lại rồi quyết định |

Một quyết định tách dịch vụ nên có bằng chứng định lượng: mức độc lập release, tỷ lệ sử dụng tài nguyên, độ trễ tích hợp, tần suất lỗi và chi phí phối hợp. Cũng cần định lượng độ trễ mới có chấp nhận được và thời gian trạng thái trung gian mà nghiệp vụ chịu được.

## 7. Lộ trình tách an toàn

1. **Làm rõ ownership:** xác định module sở hữu dữ liệu, invariant, API và event; loại bỏ truy cập trực tiếp vào bảng của module khác.
2. **Ổn định hợp đồng:** tạo port/API hoặc event schema có versioning; thêm contract test cho consumer và provider.
3. **Tách trong cùng ứng dụng:** triển khai boundary và adapter riêng khi vẫn còn chung process; kiểm chứng luồng và transaction.
4. **Thêm outbox/inbox:** bảo đảm event được ghi cùng local transaction, consumer dedupe và xử lý retry.
5. **Triển khai tiến trình mới:** chuyển adapter của module sang service riêng; quản lý secrets, network policy, health check và pipeline.
6. **Chuyển traffic có kiểm soát:** dùng feature flag hoặc route theo nhóm request; tránh dual-write hai nơi nếu chưa có cơ chế đồng bộ được thiết kế.
7. **Quan sát và đối soát:** theo dõi pending quá lâu, message lag, duplicate, lỗi consumer, latency và sai lệch dữ liệu.
8. **Loại bỏ đường cũ:** chỉ xóa truy cập hoặc bảng cũ khi không còn consumer và dữ liệu đã được đối soát.

Không chuyển một luồng ghi sang service mới rồi tự động fallback sang implementation cũ sau timeout: service mới có thể đã commit dù response bị mất. Dùng idempotency key, truy vấn trạng thái và quy trình đối soát để quyết định kết quả. Nếu cần bù trừ, biểu diễn nó thành một command nghiệp vụ có thể retry.

## 8. Checklist trước khi tách

- Có lý do triển khai độc lập được chứng minh bằng dữ liệu tải, release, bảo mật hoặc vận hành.
- Một nhóm chịu trách nhiệm toàn bộ dịch vụ và có năng lực trực vận hành.
- Dịch vụ sở hữu dữ liệu riêng; không có ghi trực tiếp vào database của dịch vụ khác.
- Invariant và yêu cầu nhất quán đã được phân loại: local atomicity, eventual consistency hoặc saga.
- API/event có versioning, timeout, retry, idempotency và quy tắc xử lý lỗi.
- Outbox/inbox, deduplication và đối soát được kiểm thử.
- Có tracing, metrics, logs, alert, backup/restore và runbook.
- Có lộ trình chuyển traffic, dừng mở rộng và phục hồi khi phát hiện sai lệch.

Tách dịch vụ có giá trị khi quyền triển khai và quyền sở hữu dữ liệu thực sự cần độc lập. Giữ module boundary rõ trong Clean Architecture trước, sau đó chỉ đưa giao tiếp qua mạng vào nơi nghiệp vụ chấp nhận được tính nhất quán theo thời gian và nhóm có thể vận hành thêm một dịch vụ. Quyết định dựa trên yêu cầu triển khai cùng invariant dữ liệu sẽ giúp tránh phân tán hệ thống sớm và giảm chi phí phối hợp về sau.
