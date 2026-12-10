# Bao phủ luồng thành công, điều kiện bị từ chối và dữ liệu không tồn tại

## 1. Kiểm thử use case qua boundary

Một use case thường có ba nhóm kết quả cần được kiểm thử độc lập:

1. **Thành công:** dữ liệu đầu vào hợp lệ, quy tắc nghiệp vụ cho phép và các output port nhận đúng yêu cầu ghi.
2. **Bị từ chối:** dữ liệu có tồn tại nhưng trạng thái hoặc điều kiện nghiệp vụ không cho phép hành động.
3. **Không tồn tại:** dữ liệu cần thiết không có trong hệ thống; use case trả lỗi phù hợp và không tạo side effect.

Ví dụ xuyên suốt bài là use case hủy đơn hàng. Đơn ở trạng thái `CREATED` hoặc `CONFIRMED` có thể hủy; đơn đã `SHIPPED` không thể hủy; mã đơn không có trong repository phải trả `OrderNotFound`.

Kiểm thử use case nên gọi **input port** như một caller thực sự và thay các **output port** bằng fake hoặc mock. Test không cần khởi động HTTP server, Spring context, database hay message broker để kiểm tra chính sách nghiệp vụ.

Bài thuộc chương **Kiểm thử use case** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module tập trung tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể thiết kế test cho luồng thành công, điều kiện bị từ chối và dữ liệu không tồn tại; chọn fake/mock phù hợp; kiểm tra kết quả và side effect qua boundary; nhận biết khi nào cần integration test.

## 2. Xác định hành vi cần bảo vệ

| Kịch bản | Đầu vào/trạng thái | Kết quả mong đợi | Side effect |
| --- | --- | --- | --- |
| Hủy thành công | Đơn tồn tại, trạng thái `CONFIRMED` | Trả kết quả `CANCELLED` | Lưu đơn đã hủy đúng một lần |
| Bị từ chối | Đơn tồn tại, trạng thái `SHIPPED` | Ném `OrderCancellationRejected` | Không lưu thay đổi |
| Không tồn tại | Repository không tìm thấy mã đơn | Ném `OrderNotFound` | Không lưu thay đổi |

Ba kịch bản này không thể thay thế cho nhau. `SHIPPED` là dữ liệu có thật nhưng hành động vi phạm quy tắc; `OrderNotFound` có nghĩa không có đối tượng để áp dụng quy tắc. Không nên biến mọi lỗi thành một exception chung hoặc trả về thành công giả.

Một test tốt mô tả điều caller quan sát được: kết quả, lỗi theo hợp đồng và các lời gọi qua output port có ý nghĩa. Nó không cần kiểm tra method private, thứ tự gọi các helper nội bộ hay cấu trúc class không thuộc contract.

## 3. Thiết kế ví dụ theo Clean Architecture

```mermaid
flowchart LR
    TEST["JUnit test / caller"]
    INPUT["CancelOrderInputPort"]
    UC["CancelOrderInteractor"]
    REPO["OrderRepository output port"]
    FAKE["Fake / Mockito"]
    TEST --> INPUT --> UC --> REPO
    REPO -. test double .-> FAKE
```

| Thành phần | Tầng | Vai trò |
| --- | --- | --- |
| `CancelOrderInputPort` | Application | Hợp đồng caller sử dụng |
| `CancelOrderInteractor` | Application | Điều phối use case |
| `OrderRepository` | Output port của application | Hợp đồng đọc/ghi đơn |
| `Order.cancel()` | Domain | Quyết định trạng thái có thể hủy |
| Fake/mock repository | Test | Thay adapter lưu trữ trong unit test |

### 3.1. Domain model và quy tắc

```java
// example/domain/OrderId.java
package example.domain;

public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order ID không hợp lệ");
        }
    }
}
```

```java
// example/domain/OrderStatus.java
package example.domain;

public enum OrderStatus {
    CREATED, CONFIRMED, SHIPPED, CANCELLED
}
```

```java
// example/domain/OrderCancellationRejected.java
package example.domain;

public final class OrderCancellationRejected extends RuntimeException {
    public OrderCancellationRejected(OrderStatus currentStatus) {
        super("Không thể hủy đơn ở trạng thái " + currentStatus);
    }
}
```

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(OrderId id, OrderStatus status) {
    public Order {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(status, "status");
    }

    public Order cancel() {
        if (status != OrderStatus.CREATED
                && status != OrderStatus.CONFIRMED) {
            throw new OrderCancellationRejected(status);
        }
        return new Order(id, OrderStatus.CANCELLED);
    }
}
```

Domain sở hữu quy tắc trạng thái vì đây là bất biến nghiệp vụ. `Order.cancel()` trả một object mới; nếu không thể hủy, nó ném lỗi domain và không làm thay đổi object ban đầu.

### 3.2. Application ports và interactor

```java
// example/application/CancelOrderCommand.java
package example.application;

import example.domain.OrderId;
import java.util.Objects;

public record CancelOrderCommand(OrderId orderId) {
    public CancelOrderCommand {
        Objects.requireNonNull(orderId, "orderId");
    }
}
```

```java
// example/application/CancelOrderResult.java
package example.application;

import example.domain.OrderId;
import example.domain.OrderStatus;

public record CancelOrderResult(OrderId orderId, OrderStatus status) {}
```

```java
// example/application/OrderRepository.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

```java
// example/application/CancelOrderInputPort.java
package example.application;

public interface CancelOrderInputPort {
    CancelOrderResult execute(CancelOrderCommand command);
}
```

```java
// example/application/OrderNotFound.java
package example.application;

import example.domain.OrderId;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound(OrderId id) {
        super("Không tìm thấy đơn hàng: " + id.value());
    }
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
        Objects.requireNonNull(command, "command");

        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));
        Order cancelled = order.cancel();
        orders.save(cancelled);

        return new CancelOrderResult(cancelled.id(), cancelled.status());
    }
}
```

Use case phụ thuộc vào `OrderRepository` do application định nghĩa. Adapter JDBC/JPA sẽ hiện thực interface này trong production; test có thể cung cấp fake hoặc mock mà không cần thay đổi interactor.

## 4. Fake repository để kiểm thử hành vi

**Fake** là một implementation đơn giản có hành vi đủ thật cho test, thường lưu dữ liệu trong memory. Fake hữu ích khi muốn kiểm tra trạng thái trước/sau và nhiều tương tác mà không phải cấu hình nhiều stubbing.

```java
// test/example/application/FakeOrderRepository.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

final class FakeOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();
    private int saveCalls;

    void add(Order order) {
        data.put(order.id(), order);
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Order order) {
        saveCalls++;
        data.put(order.id(), order);
    }

    int saveCalls() {
        return saveCalls;
    }

    Optional<Order> stored(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

Fake chỉ triển khai contract cần cho use case. Nó không mô phỏng SQL, transaction isolation, index hoặc concurrency; những đặc tính đó thuộc integration test của persistence adapter.

## 5. Ba unit test cốt lõi với JUnit 5

```java
// test/example/application/CancelOrderInteractorTest.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import example.domain.OrderStatus;
import example.domain.OrderCancellationRejected;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CancelOrderInteractorTest {
    @Test
    void cancelsConfirmedOrderAndPersistsNewState() {
        var id = new OrderId("O-100");
        var repository = new FakeOrderRepository();
        repository.add(new Order(id, OrderStatus.CONFIRMED));
        CancelOrderInputPort useCase =
                new CancelOrderInteractor(repository);

        CancelOrderResult result =
                useCase.execute(new CancelOrderCommand(id));

        assertEquals(id, result.orderId());
        assertEquals(OrderStatus.CANCELLED, result.status());
        assertEquals(
                OrderStatus.CANCELLED,
                repository.stored(id).orElseThrow().status());
        assertEquals(1, repository.saveCalls());
    }

    @Test
    void rejectsShippedOrderWithoutSaving() {
        var id = new OrderId("O-200");
        var repository = new FakeOrderRepository();
        repository.add(new Order(id, OrderStatus.SHIPPED));
        CancelOrderInputPort useCase =
                new CancelOrderInteractor(repository);

        assertThrows(
                OrderCancellationRejected.class,
                () -> useCase.execute(new CancelOrderCommand(id)));

        assertEquals(
                OrderStatus.SHIPPED,
                repository.stored(id).orElseThrow().status());
        assertEquals(0, repository.saveCalls());
    }

    @Test
    void reportsMissingOrderWithoutSaving() {
        var id = new OrderId("O-404");
        var repository = new FakeOrderRepository();
        CancelOrderInputPort useCase =
                new CancelOrderInteractor(repository);

        assertThrows(
                OrderNotFound.class,
                () -> useCase.execute(new CancelOrderCommand(id)));

        assertTrue(repository.stored(id).isEmpty());
        assertEquals(0, repository.saveCalls());
    }
}
```

Ba test xác nhận ba kết quả ở cấp use case:

- Thành công: caller nhận result `CANCELLED`, repository giữ trạng thái mới và có một lần save.
- Bị từ chối: domain exception được truyền ra, trạng thái cũ còn nguyên và không save.
- Không tồn tại: application exception được truyền ra, không có dữ liệu mới và không save.

Các assertion về `saveCalls` là kiểm tra side effect có ý nghĩa ở output port. Chúng không phụ thuộc vào method private hoặc thứ tự gọi helper nội bộ.

## 6. Khi nào dùng mock?

**Mock** phù hợp khi điều cần xác minh là một tương tác cụ thể với boundary: ví dụ use case phải đọc repository nhưng tuyệt đối không được gọi `save` nếu domain từ chối. Mock cũng hữu ích khi output port có nhiều tham số hoặc side effect khó mô phỏng bằng fake.

```java
// test/example/application/CancelOrderBoundaryTest.java — JUnit 5 + Mockito
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import example.domain.OrderStatus;
import example.domain.OrderCancellationRejected;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class CancelOrderBoundaryTest {
    @Mock
    OrderRepository orders;

    @Test
    void rejectedOrderNeverCrossesSaveBoundary() {
        var id = new OrderId("O-300");
        when(orders.findById(id))
                .thenReturn(Optional.of(new Order(id, OrderStatus.SHIPPED)));
        CancelOrderInputPort useCase = new CancelOrderInteractor(orders);

        assertThrows(
                OrderCancellationRejected.class,
                () -> useCase.execute(new CancelOrderCommand(id)));

        verify(orders).findById(id);
        verify(orders, never()).save(any(Order.class));
    }
}
```

Test này xác minh đúng điều kiện quan trọng tại output boundary: use case đọc đơn, domain từ chối và không gửi lệnh ghi. Nó bổ sung cho fake-based test; không cần dùng mock cho mọi dependency.

### 6.1. Fake và mock khác nhau thế nào?

| Test double | Đặc điểm | Dùng khi |
| --- | --- | --- |
| Fake | Có implementation đơn giản, lưu/trả dữ liệu | Cần kiểm tra state trước/sau hoặc nhiều thao tác |
| Mock | Khai báo phản hồi và xác minh lời gọi | Cần xác minh tương tác boundary cụ thể |
| Stub | Trả dữ liệu dựng sẵn, không xác minh tương tác | Cần điều khiển một nhánh đầu vào |
| Spy | Bọc object thật và theo dõi một số lời gọi | Chỉ khi không thể quan sát hành vi bằng assertion thông thường |

Đừng mock `Order` hoặc gọi trực tiếp `Order.cancel()` để thay cho test use case. Mục tiêu là kiểm tra luồng từ input port qua interactor đến output port và kết quả caller nhận được. Quy tắc domain vẫn nên có unit test riêng nếu logic phức tạp.

## 7. Kiểm tra các nhánh mà test dễ bỏ sót

Ngoài ba test cơ bản, hãy xem xét:

- Đơn `CREATED` cũng hủy được nếu chính sách cho phép.
- Đơn `CANCELLED` không thể hủy lần nữa nếu domain không coi thao tác này là idempotent.
- `command` hoặc `orderId` null bị từ chối ngay ở constructor boundary.
- Repository trả đúng order ID và status theo contract.
- Khi `save` ném lỗi persistence, use case không trả result thành công.
- Nếu use case phát domain event/outbox, test xác nhận event chỉ được append sau khi quy tắc domain cho phép và trong cùng unit of work cần thiết.

Không cần tạo test cho mọi tổ hợp dữ liệu. Chọn các trường hợp đại diện cho từng nhánh quyết định, các ranh giới rủi ro và các quy tắc có hậu quả nghiệp vụ.

### 7.1. Test tham số hóa cho quy tắc domain

Nếu nhiều trạng thái đều bị cấm, JUnit 5 parameterized test giúp tránh lặp:

```java
// test/example/domain/OrderCancellationTest.java
package example.domain;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.EnumSource;
import static org.junit.jupiter.api.Assertions.*;

class OrderCancellationTest {
    @ParameterizedTest
    @EnumSource(
            value = OrderStatus.class,
            names = {"SHIPPED", "CANCELLED"})
    void rejectsStatusesThatCannotBeCancelled(OrderStatus status) {
        var order = new Order(new OrderId("O-500"), status);

        assertThrows(OrderCancellationRejected.class, order::cancel);
        assertEquals(status, order.status());
    }
}
```

Parameterized test chỉ tập trung vào domain rule. Nó không thay thế test use case vì không kiểm tra `OrderNotFound`, input port hoặc repository boundary.

## 8. Unit test không thay thế integration test

Unit test dùng fake/mock trả lời câu hỏi: **use case có điều phối đúng chính sách và gọi boundary đúng không?** Nó không chứng minh adapter production thực hiện đúng SQL hoặc ánh xạ đúng dữ liệu.

Với persistence adapter, thêm integration test dùng database test để xác nhận:

1. `findById` trả `Optional.empty()` khi không có row.
2. `save` cập nhật trạng thái và transaction commit đúng.
3. Lỗi constraint/connection được dịch theo contract đã định nghĩa.
4. Transaction rollback nếu ghi thất bại.

Với inbound adapter/controller, kiểm tra:

1. Request hợp lệ được map sang command và gọi input port.
2. Lỗi `OrderNotFound` được ánh xạ sang HTTP 404 theo API contract.
3. Lỗi nghiệp vụ bị từ chối được ánh xạ đúng status/error code đã công bố.
4. Không trả stack trace hoặc thông tin database cho client.

Không khởi động toàn bộ ứng dụng trong mọi unit test. Dùng integration test ở đúng ranh giới cần kiểm chứng; giữ unit test nhanh và cô lập để phản hồi khi quy tắc nghiệp vụ thay đổi.

## 9. Lỗi thường gặp khi kiểm thử use case

| Cách làm | Vấn đề | Cách cải thiện |
| --- | --- | --- |
| Chỉ test luồng thành công | Nhánh từ chối/không tìm thấy dễ bị hỏng | Có ít nhất một test cho mỗi loại kết quả |
| Chỉ assert exception chung | Có thể che nhầm lỗi hoặc lỗi sai tầng | Assert đúng exception theo contract |
| Assert message thay vì loại lỗi | Message dễ đổi do diễn đạt | Ưu tiên type, error code và hành vi |
| Mock mọi object | Test gắn chặt vào implementation và khó đọc | Dùng fake cho state, mock cho tương tác cần xác minh |
| Verify mọi lời gọi nội bộ | Refactor nhỏ cũng làm test hỏng | Chỉ verify boundary có ý nghĩa |
| Test trực tiếp method private | Không kiểm tra caller contract | Gọi qua input port |
| Dùng fake thay cho database integration test | Không phát hiện lỗi SQL/transaction | Bổ sung test adapter với database thực |
| Bắt exception rồi trả success mặc định | Che lỗi nghiệp vụ | Để lỗi theo contract truyền tới inbound adapter |

## 10. Checklist thiết kế bộ test

1. Test gọi use case qua input port?
2. Mỗi test có một hành vi và một lý do thất bại rõ?
3. Có luồng thành công với kết quả và state được lưu đúng?
4. Có điều kiện nghiệp vụ bị từ chối với đúng exception?
5. Có dữ liệu không tồn tại với đúng application error?
6. Các nhánh thất bại xác nhận không có side effect ngoài ý muốn?
7. Fake/mock thay output port, không thay domain rule?
8. Assertion kiểm tra contract/hành vi thay vì helper nội bộ?
9. Integration test riêng xác nhận adapter, database và transaction?
10. Test độc lập, có dữ liệu riêng và chạy lặp lại cho cùng kết quả?

## 11. Bài tập tự đánh giá

**Bài tập A — Luồng thành công.** Với đơn `CONFIRMED`, hãy xác định ba assertion tối thiểu để chứng minh use case hủy đơn đúng.

*Gợi ý:* Result có trạng thái `CANCELLED`, repository lưu trạng thái mới và output port save được gọi đúng một lần.

**Bài tập B — Điều kiện bị từ chối.** Đơn `SHIPPED` tồn tại. Vì sao đây không phải `OrderNotFound`? Hãy kiểm tra side effect nào không được xảy ra.

*Gợi ý:* Repository tìm thấy đơn; domain từ chối chuyển trạng thái; không gọi save.

**Bài tập C — Dữ liệu không tồn tại.** Repository trả `Optional.empty()`. Use case nên trả kết quả gì và vì sao không được gọi `save`?

*Gợi ý:* Ném `OrderNotFound`; không có aggregate để thay đổi.

**Bài tập D — Chọn test double.** Bạn cần xác minh trạng thái sau khi lưu và số lần save. Nên dùng fake hay mock?

*Gợi ý:* Fake repository có map và bộ đếm giúp kiểm tra state; mock phù hợp nếu chỉ cần xác minh một lời gọi boundary cụ thể.

## 12. Ghi nhớ

**Bộ test use case cần bảo vệ cả kết quả thành công lẫn các nhánh thất bại có ý nghĩa nghiệp vụ.** Gọi qua input port, thay output port bằng fake/mock, kiểm tra result hoặc exception và xác nhận side effect đúng. Phân biệt dữ liệu không tồn tại với dữ liệu tồn tại nhưng vi phạm điều kiện.

Fake giúp kiểm tra state với implementation nhỏ; mock giúp xác minh tương tác boundary có chủ đích. Giữ unit test độc lập với framework và database, rồi bổ sung integration test cho SQL, transaction và HTTP mapping. Nhờ vậy, test kiểm tra contract của use case mà vẫn cho phép thay adapter hoặc refactor nội bộ.
