# Kiểm thử use case thông qua input port và kết quả nghiệp vụ

## Mục tiêu

Sau bài học, người học có thể:

- Gọi use case qua **input port** thay vì phụ thuộc lớp triển khai cụ thể.
- Kiểm tra kết quả nghiệp vụ và các side effect quan trọng qua output port.
- Dùng fake, dữ liệu thời gian/ID xác định để test nhanh và ổn định.
- Chứng minh nhánh từ chối không gây ghi dữ liệu ngoài ý muốn.
- Phân biệt unit test use case với integration test của adapter.

## 1. Kiểm thử hợp đồng mà caller thực sự sử dụng

Input port là hợp đồng mà inbound adapter gọi. Test nên giữ tham chiếu dưới kiểu interface đó để kiểm tra hành vi công khai:

~~~java
public interface PlaceOrderInputPort {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
~~~

Use case triển khai input port; controller, CLI hoặc message handler đều gọi cùng hợp đồng. Unit test không cần tạo HTTP request, Spring context hoặc database để kiểm tra chính sách đặt hàng.

Một test tốt trả lời được ba câu hỏi:

1. Với input này, caller nhận **kết quả nghiệp vụ nào**?
2. Use case đã gọi các output port cần thiết với dữ liệu đúng chưa?
3. Khi từ chối, use case có tránh side effect không cần thiết không?

## 2. Ví dụ use case đặt hàng

Giả định chính sách minh họa: khách hàng và sản phẩm phải có ID; số lượng phải dương; chỉ tạo đơn khi tồn kho đủ. Use case đọc tồn kho qua port và lưu đơn qua repository port.

~~~java
// application/PlaceOrderCommand.java
package example.application;

public record PlaceOrderCommand(
    String customerId, String productId, int quantity
) {}
~~~

~~~java
// application/PlaceOrderResult.java
package example.application;

public sealed interface PlaceOrderResult
    permits PlaceOrderResult.Placed, PlaceOrderResult.Rejected {
    record Placed(String orderId) implements PlaceOrderResult {}
    record Rejected(Reason reason) implements PlaceOrderResult {}

    enum Reason {
        INVALID_CUSTOMER,
        INVALID_PRODUCT,
        INVALID_QUANTITY,
        OUT_OF_STOCK
    }
}
~~~

~~~java
// application/StockReader.java
package example.application;

public interface StockReader {
    boolean hasAvailable(String productId, int quantity);
}
~~~

~~~java
// application/OrderRepository.java
package example.application;

public interface OrderRepository {
    void save(Order order);
}
~~~

~~~java
// application/Order.java
package example.application;

import java.time.Instant;

public record Order(
    String id, String customerId, String productId,
    int quantity, Instant placedAt
) {}
~~~

~~~java
// application/OrderIdSource.java
package example.application;

public interface OrderIdSource {
    String nextId();
}
~~~

~~~java
// application/PlaceOrderUseCase.java
package example.application;

import java.time.Clock;
import java.util.Objects;

public final class PlaceOrderUseCase implements PlaceOrderInputPort {
    private final StockReader stock;
    private final OrderRepository orders;
    private final OrderIdSource ids;
    private final Clock clock;

    public PlaceOrderUseCase(
        StockReader stock, OrderRepository orders,
        OrderIdSource ids, Clock clock
    ) {
        this.stock = Objects.requireNonNull(stock);
        this.orders = Objects.requireNonNull(orders);
        this.ids = Objects.requireNonNull(ids);
        this.clock = Objects.requireNonNull(clock);
    }

    @Override
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        if (command.customerId() == null || command.customerId().isBlank()) {
            return new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.INVALID_CUSTOMER);
        }
        if (command.productId() == null || command.productId().isBlank()) {
            return new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.INVALID_PRODUCT);
        }
        if (command.quantity() <= 0) {
            return new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.INVALID_QUANTITY);
        }
        if (!stock.hasAvailable(command.productId(), command.quantity())) {
            return new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.OUT_OF_STOCK);
        }

        var order = new Order(
            ids.nextId(), command.customerId(), command.productId(),
            command.quantity(), clock.instant()
        );
        orders.save(order);
        return new PlaceOrderResult.Placed(order.id());
    }
}
~~~

Các kiểu trên thuộc application và dùng Java thuần. Ví dụ tập trung vào cách test input port; hệ thống thật cần xử lý cạnh tranh tồn kho bằng thao tác reserve/conditional update nguyên tử, không chỉ đọc hasAvailable rồi mới lưu đơn.

## 3. Dùng fake để kiểm tra kết quả và tương tác

Fake là implementation nhỏ của output port dành cho test. Nó lưu trạng thái hoặc đếm lời gọi để test quan sát được hành vi bên ngoài use case.

~~~java
// src/test/java/example/application/PlaceOrderUseCaseTest.java
package example.application;

import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class PlaceOrderUseCaseTest {
    static final class FakeStockReader implements StockReader {
        boolean available = true;
        int calls;
        String lastProductId;
        int lastQuantity;

        @Override
        public boolean hasAvailable(String productId, int quantity) {
            calls++;
            lastProductId = productId;
            lastQuantity = quantity;
            return available;
        }
    }

    static final class FakeOrderRepository implements OrderRepository {
        final List<Order> saved = new ArrayList<>();

        @Override
        public void save(Order order) {
            saved.add(order);
        }
    }

    private PlaceOrderInputPort newUseCase(
            FakeStockReader stock, FakeOrderRepository orders
    ) {
        return new PlaceOrderUseCase(
            stock, orders, () -> "order-42",
            Clock.fixed(
                Instant.parse("2026-12-10T10:00:00Z"),
                ZoneOffset.UTC
            )
        );
    }

    @Test
    void availableStockCreatesOrderAndReturnsItsId() {
        var stock = new FakeStockReader();
        var orders = new FakeOrderRepository();
        PlaceOrderInputPort input = newUseCase(stock, orders);

        var result = input.execute(
            new PlaceOrderCommand("customer-7", "book-3", 2)
        );

        assertEquals(
            new PlaceOrderResult.Placed("order-42"), result
        );
        assertEquals(1, stock.calls);
        assertEquals("book-3", stock.lastProductId);
        assertEquals(2, stock.lastQuantity);
        assertEquals(1, orders.saved.size());
        assertEquals("customer-7", orders.saved.get(0).customerId());
        assertEquals(
            Instant.parse("2026-12-10T10:00:00Z"),
            orders.saved.get(0).placedAt()
        );
    }

    @Test
    void outOfStockReturnsBusinessRejectionWithoutSaving() {
        var stock = new FakeStockReader();
        stock.available = false;
        var orders = new FakeOrderRepository();
        PlaceOrderInputPort input = newUseCase(stock, orders);

        var result = input.execute(
            new PlaceOrderCommand("customer-7", "book-3", 2)
        );

        assertEquals(
            new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.OUT_OF_STOCK
            ),
            result
        );
        assertTrue(orders.saved.isEmpty());
    }

    @Test
    void invalidQuantityDoesNotCallOutputPorts() {
        var stock = new FakeStockReader();
        var orders = new FakeOrderRepository();
        PlaceOrderInputPort input = newUseCase(stock, orders);

        var result = input.execute(
            new PlaceOrderCommand("customer-7", "book-3", 0)
        );

        assertEquals(
            new PlaceOrderResult.Rejected(
                PlaceOrderResult.Reason.INVALID_QUANTITY
            ),
            result
        );
        assertEquals(0, stock.calls);
        assertTrue(orders.saved.isEmpty());
    }
}
~~~

`Clock.fixed` và ID source giả giúp test không phụ thuộc thời gian thực hoặc UUID ngẫu nhiên. Test giữ tham chiếu kiểu `PlaceOrderInputPort`, không gọi method riêng hoặc kiểm tra field nội bộ của `PlaceOrderUseCase`. Nó quan sát kết quả và tương tác có ý nghĩa với các port.

## 4. Chọn fake, mock và assertion đúng mức

| Công cụ | Khi phù hợp | Điều nên xác minh |
| --- | --- | --- |
| Fake | Cần mô phỏng trạng thái nhỏ, nhiều test dùng lại | Dữ liệu đã lưu, số lần ghi, kết quả truy vấn |
| Mock | Cần xác minh một tương tác cụ thể hoặc lỗi hiếm | Port được gọi/không được gọi với tham số quan trọng |
| Stub | Chỉ cần cung cấp câu trả lời cố định | Nhánh kết quả tương ứng |

Không cần verify mọi getter hoặc mọi lời gọi nội bộ. Hãy xác minh **contract và side effect quan trọng**. Nếu test thất bại chỉ vì đổi cách chia private method nhưng hành vi không đổi, test đang gắn quá chặt với implementation.

## 5. Kiểm tra lỗi hạ tầng khác với từ chối nghiệp vụ

OUT_OF_STOCK là kết quả nghiệp vụ dự kiến. Nếu repository ném lỗi database, use case không nên biến lỗi đó thành OUT_OF_STOCK hoặc Rejected một cách tùy tiện.

~~~java
import java.time.Clock;
import java.time.Instant;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertThrows;

class PlaceOrderInfrastructureFailureTest {
    @Test
    void repositoryFailureIsNotConvertedToBusinessRejection() {
        StockReader stock = (productId, quantity) -> true;
        OrderRepository failingRepository = order -> {
            throw new IllegalStateException("database unavailable");
        };
        PlaceOrderInputPort input = new PlaceOrderUseCase(
            stock, failingRepository, () -> "order-42",
            Clock.fixed(Instant.EPOCH, java.time.ZoneOffset.UTC)
        );

        assertThrows(
            IllegalStateException.class,
            () -> input.execute(
                new PlaceOrderCommand("customer-7", "book-3", 1)
            )
        );
    }
}
~~~

Nếu application có hợp đồng lỗi kỹ thuật riêng, test exception/result theo đúng hợp đồng đó. Không bắt Exception chung rồi giả vờ thao tác đã được xử lý thành công.

## 6. Phạm vi của unit test và integration test

Unit test qua input port chứng minh use case phối hợp đúng với output port giả. Nó **không** chứng minh:

- SQL mapping hoặc transaction database hoạt động đúng;
- tồn kho được reserve nguyên tử khi hai request đồng thời;
- controller ánh xạ request, principal và HTTP status đúng;
- dependency injection đăng ký đúng implementation.

Giữ các bằng chứng đó ở test tương ứng:

| Loại test | Nội dung |
| --- | --- |
| Use-case unit | Business result, port calls, không có side effect khi từ chối |
| Repository integration | SQL, transaction, unique/optimistic lock |
| HTTP adapter | Request validation, actor mapping, response status/body |
| Composition-root test | Wiring đúng input port với adapter |
| Concurrency test | Hai lệnh tranh tồn kho không tạo vượt số lượng |

## 7. Checklist review test use case

- [ ] Test khởi tạo use case bằng dependency qua constructor.
- [ ] Biến được khai báo theo input port mà inbound adapter sử dụng.
- [ ] Kết quả nghiệp vụ được so sánh rõ ràng, không chỉ kiểm tra not null.
- [ ] Các output port quan trọng được fake/mock và quan sát.
- [ ] Nhánh từ chối xác minh không có write/side effect ngoài ý muốn.
- [ ] Clock, ID và dữ liệu đầu vào có tính xác định.
- [ ] Lỗi hạ tầng không bị chuyển thành business rejection.
- [ ] Test không cần Spring, HTTP server hoặc database khi không kiểm tra adapter.
- [ ] Có integration test riêng cho transaction, concurrency và wiring.

## Ghi nhớ

**Kiểm thử use case qua input port là kiểm tra hợp đồng mà mọi inbound adapter cùng sử dụng.** Test tập trung vào kết quả nghiệp vụ và các tương tác output port có ý nghĩa, dùng fake/mock nhỏ để giữ tốc độ và tính xác định. Các nhánh từ chối phải chứng minh không tạo side effect trái phép.

Unit test không thay thế kiểm thử database, HTTP hay composition root. Tách đúng phạm vi giúp lỗi được định vị nhanh và bảo vệ chính sách nghiệp vụ mà không buộc test phụ thuộc framework.
