# Xây dựng entity đơn hàng, Value Object tiền tệ và quy tắc chuyển trạng thái

## 1. Bắt đầu từ quy tắc nghiệp vụ

Một đơn hàng không chỉ là một bản ghi gồm mã, tổng tiền và trạng thái. Nó là một thực thể có identity, chứa các dòng hàng và phải bảo vệ những quy tắc nhất quán trong suốt vòng đời.

Ví dụ, hệ thống bán hàng cần bảo đảm:

- Đơn hàng có mã định danh và khách hàng hợp lệ.
- Mỗi dòng hàng có mã sản phẩm, số lượng dương và đơn giá dương.
- Tổng tiền được tính từ các dòng hàng, không nhận một giá trị tùy ý từ caller.
- Các phép cộng tiền chỉ hợp lệ khi cùng loại tiền tệ.
- Chỉ đơn `DRAFT` mới được thêm dòng hàng.
- Chỉ đơn `DRAFT` có ít nhất một dòng hàng mới được xác nhận.
- Chỉ đơn `CONFIRMED` mới được chuyển sang `SHIPPED`.
- Đơn `SHIPPED` hoặc `CANCELLED` không thể bị hủy lần nữa.

Nếu những quy tắc này nằm rải rác trong controller, service và repository, mỗi caller có thể thực hiện chúng khác nhau. Đặt invariant trong domain entity và Value Object giúp mọi use case tuân theo cùng một hợp đồng.

```mermaid
classDiagram
    class Order {
        -OrderId id
        -String customerId
        -String currency
        -List~OrderLine~ lines
        -OrderStatus status
        +addLine(OrderLine) Order
        +total() Money
        +confirm() Order
        +ship() Order
        +cancel() Order
    }
    class OrderId {
        +String value
    }
    class OrderLine {
        +String productId
        +int quantity
        +Money unitPrice
        +lineTotal() Money
    }
    class Money {
        +String currency
        +long minorUnits
        +plus(Money) Money
        +multiply(int) Money
    }
    class OrderStatus {
        <<enumeration>>
        DRAFT
        CONFIRMED
        SHIPPED
        CANCELLED
    }
    Order *-- OrderId
    Order *-- OrderLine
    OrderLine *-- Money
    Order --> OrderStatus
```

Bài thuộc chương **Thực hành tình huống** của module SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE. Module tập trung tách chính sách nghiệp vụ khỏi giao diện, database và framework theo Dependency Rule; người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể phân biệt Entity với Value Object, tính tổng tiền an toàn, bảo vệ invariant của đơn hàng và kiểm thử các chuyển trạng thái hợp lệ/không hợp lệ mà không cần framework.

## 2. Entity và Value Object có vai trò khác nhau

**Entity** được nhận diện bằng identity xuyên suốt vòng đời. Hai object `Order` có cùng `OrderId` đại diện cùng một đơn hàng dù trạng thái hoặc danh sách dòng hàng đã thay đổi. Vì thế, equality của entity trong ví dụ được định nghĩa theo `OrderId`, không theo toàn bộ field.

**Value Object** được nhận diện bằng giá trị. `Money("VND", 125000)` bằng một Money khác có cùng currency và minor units; nó không có identity riêng. Value Object nên bất biến để có thể so sánh và tái sử dụng an toàn.

| Kiểu | Phân loại | Lý do |
| --- | --- | --- |
| `Order` | Entity | Có identity và vòng đời |
| `OrderId` | Value Object | Giá trị định danh, so sánh theo nội dung |
| `Money` | Value Object | So sánh theo tiền tệ và số đơn vị nhỏ |
| `OrderLine` | Value Object trong mô hình này | Được nhận diện bởi giá trị của dòng hàng trong đơn |
| `OrderStatus` | Enum | Tập trạng thái hữu hạn |

Một hệ thống cần theo dõi riêng identity của dòng hàng có thể đổi `OrderLine` thành entity con với `OrderLineId`. Quyết định dựa trên vòng đời và quy tắc nghiệp vụ, không dựa trên việc một class có nhiều field hay ít field.

## 3. Xây dựng Value Object

Ví dụ dùng Java 17 `record` để thể hiện object bất biến. `Money` lưu số nguyên theo đơn vị nhỏ nhất của currency, không dùng `double` hoặc `float` cho tiền. Với VND, minor unit thường chính là đồng; với currency có phần lẻ, quy ước minor unit phải được xác định nhất quán.

### 3.1. OrderId

```java
// src/main/java/example/domain/OrderId.java
package example.domain;

public record OrderId(String value) {
    public OrderId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Order ID không hợp lệ");
        }
    }
}
```

### 3.2. Money

```java
// src/main/java/example/domain/Money.java
package example.domain;

import java.util.Objects;

public record Money(String currency, long minorUnits) {
    public Money {
        if (currency == null || !currency.matches("[A-Z]{3}")) {
            throw new IllegalArgumentException("Currency phải là mã 3 chữ hoa");
        }
        if (minorUnits < 0) {
            throw new IllegalArgumentException("Money không thể âm");
        }
    }

    public static Money zero(String currency) {
        return new Money(currency, 0);
    }

    public Money plus(Money other) {
        Objects.requireNonNull(other, "other");
        if (!currency.equals(other.currency)) {
            throw new IllegalArgumentException(
                    "Không thể cộng hai loại tiền tệ khác nhau");
        }
        return new Money(currency, Math.addExact(minorUnits, other.minorUnits));
    }

    public Money multiply(int quantity) {
        if (quantity < 0) {
            throw new IllegalArgumentException("Số lượng không thể âm");
        }
        return new Money(currency, Math.multiplyExact(minorUnits, quantity));
    }
}
```

`Math.addExact` và `Math.multiplyExact` phát hiện tràn số thay vì âm thầm tạo ra tổng tiền sai. Việc cộng hai currency khác nhau bị từ chối; quy đổi ngoại tệ phải là một use case/policy riêng với tỷ giá và thời điểm quy đổi rõ ràng.

`Money` cho phép giá trị zero để biểu diễn tổng của đơn chưa có dòng hàng. Nhưng `OrderLine` sẽ yêu cầu đơn giá lớn hơn zero. Nhờ vậy, quy tắc của giá trị tiền và quy tắc của một dòng hàng không bị trộn lẫn.

## 4. Mô hình dòng hàng và trạng thái

### 4.1. OrderLine

```java
// src/main/java/example/domain/OrderLine.java
package example.domain;

import java.util.Objects;

public record OrderLine(
        String productId,
        int quantity,
        Money unitPrice) {

    public OrderLine {
        if (productId == null || productId.isBlank()) {
            throw new IllegalArgumentException("Product ID không hợp lệ");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Số lượng phải lớn hơn 0");
        }
        Objects.requireNonNull(unitPrice, "unitPrice");
        if (unitPrice.minorUnits() <= 0) {
            throw new IllegalArgumentException("Đơn giá phải lớn hơn 0");
        }
    }

    public Money lineTotal() {
        return unitPrice.multiply(quantity);
    }
}
```

### 4.2. OrderStatus và lỗi chuyển trạng thái

```java
// src/main/java/example/domain/OrderStatus.java
package example.domain;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    SHIPPED,
    CANCELLED
}
```

```java
// src/main/java/example/domain/InvalidOrderTransition.java
package example.domain;

public final class InvalidOrderTransition extends RuntimeException {
    public InvalidOrderTransition(OrderStatus current, String action) {
        super("Không thể thực hiện " + action
                + " khi đơn hàng ở trạng thái " + current);
    }
}
```

Enum giới hạn tập trạng thái có thể biểu diễn. Exception riêng giúp caller phân biệt lỗi chuyển trạng thái với lỗi kỹ thuật như database unavailable.

## 5. Xây dựng Order entity bảo vệ invariant

`Order` giữ identity, khách hàng, currency, danh sách dòng hàng và trạng thái. Constructor được giới hạn để object chỉ được tạo qua factory và các hành vi domain.

```java
// src/main/java/example/domain/Order.java
package example.domain;

import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final String customerId;
    private final String currency;
    private final List<OrderLine> lines;
    private final OrderStatus status;

    private Order(
            OrderId id,
            String customerId,
            String currency,
            List<OrderLine> lines,
            OrderStatus status) {
        this.id = Objects.requireNonNull(id, "id");
        if (customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Customer ID không hợp lệ");
        }
        this.customerId = customerId;
        Money.zero(currency); // xác thực currency bằng cùng quy tắc của Money
        this.currency = currency;
        this.lines = List.copyOf(lines);
        this.status = Objects.requireNonNull(status, "status");

        for (OrderLine line : this.lines) {
            if (!currency.equals(line.unitPrice().currency())) {
                throw new IllegalArgumentException(
                        "Mọi dòng hàng phải cùng currency với đơn hàng");
            }
        }
    }

    public static Order create(
            OrderId id, String customerId, String currency) {
        return new Order(
                id, customerId, currency, List.of(), OrderStatus.DRAFT);
    }

    public Order addLine(OrderLine line) {
        requireStatus(OrderStatus.DRAFT, "thêm dòng hàng");
        Objects.requireNonNull(line, "line");
        if (!currency.equals(line.unitPrice().currency())) {
            throw new IllegalArgumentException(
                    "Currency của dòng hàng không khớp đơn hàng");
        }

        List<OrderLine> updatedLines = new ArrayList<>(lines);
        updatedLines.add(line);
        return new Order(id, customerId, currency,
                updatedLines, status);
    }

    public Money total() {
        return lines.stream()
                .map(OrderLine::lineTotal)
                .reduce(Money.zero(currency), Money::plus);
    }

    public Order confirm() {
        requireStatus(OrderStatus.DRAFT, "xác nhận");
        if (lines.isEmpty()) {
            throw new InvalidOrderTransition(
                    status, "xác nhận đơn hàng rỗng");
        }
        return new Order(
                id, customerId, currency, lines, OrderStatus.CONFIRMED);
    }

    public Order ship() {
        requireStatus(OrderStatus.CONFIRMED, "giao hàng");
        return new Order(
                id, customerId, currency, lines, OrderStatus.SHIPPED);
    }

    public Order cancel() {
        if (status != OrderStatus.DRAFT && status != OrderStatus.CONFIRMED) {
            throw new InvalidOrderTransition(status, "hủy");
        }
        return new Order(
                id, customerId, currency, lines, OrderStatus.CANCELLED);
    }

    private void requireStatus(OrderStatus expected, String action) {
        if (status != expected) {
            throw new InvalidOrderTransition(status, action);
        }
    }

    public OrderId id() { return id; }
    public String customerId() { return customerId; }
    public String currency() { return currency; }
    public List<OrderLine> lines() { return lines; }
    public OrderStatus status() { return status; }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Order order)) return false;
        return id.equals(order.id);
    }

    @Override
    public int hashCode() {
        return id.hashCode();
    }
}
```

Các hành vi trả về một `Order` mới. Danh sách dòng hàng được sao chép và không thể sửa từ bên ngoài. Vì vậy, caller không thể thêm hàng vào đơn đã xác nhận bằng cách giữ một reference tới list cũ.

Quy tắc chuyển trạng thái trong ví dụ:

| Trạng thái hiện tại | Hành vi | Trạng thái mới |
| --- | --- | --- |
| `DRAFT` có dòng hàng | `confirm()` | `CONFIRMED` |
| `DRAFT` rỗng | `confirm()` | Bị từ chối |
| `CONFIRMED` | `ship()` | `SHIPPED` |
| `DRAFT` hoặc `CONFIRMED` | `cancel()` | `CANCELLED` |
| `SHIPPED` hoặc `CANCELLED` | `cancel()` | Bị từ chối |
| Trạng thái khác `DRAFT` | `addLine()` | Bị từ chối |

Đây là chính sách ví dụ. Hệ thống thật có thể cần thêm `PAID`, `PACKING`, `DELIVERED` hoặc `RETURNED`. Chỉ thêm trạng thái khi nghiệp vụ cần phân biệt chúng và xác định rõ transition hợp lệ.

## 6. Kiểm thử Value Object bằng JUnit 5

Value Object được kiểm thử qua giá trị, phép toán và invariant. Không cần database hoặc framework:

```java
// src/test/java/example/domain/MoneyTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class MoneyTest {
    @Test
    void addsAmountsInSameCurrency() {
        var total = new Money("VND", 12_500)
                .plus(new Money("VND", 7_500));

        assertEquals(new Money("VND", 20_000), total);
    }

    @Test
    void rejectsDifferentCurrencies() {
        var vnd = new Money("VND", 10_000);
        var usd = new Money("USD", 100);

        assertThrows(IllegalArgumentException.class, () -> vnd.plus(usd));
    }

    @Test
    void multipliesWithoutFloatingPointRounding() {
        var lineTotal = new Money("VND", 12_500).multiply(3);

        assertEquals(new Money("VND", 37_500), lineTotal);
    }

    @Test
    void detectsArithmeticOverflow() {
        var money = new Money("VND", Long.MAX_VALUE);

        assertThrows(
                ArithmeticException.class,
                () -> money.plus(new Money("VND", 1)));
    }

    @Test
    void rejectsNegativeMoneyAndInvalidCurrency() {
        assertAll(
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> new Money("VND", -1)),
                () -> assertThrows(
                        IllegalArgumentException.class,
                        () -> new Money("vnd", 1)));
    }
}
```

## 7. Kiểm thử invariant và state transition của Order

Các test nên đi qua public behavior của entity. Không sửa field bằng reflection hoặc kiểm tra chi tiết private:

```java
// src/test/java/example/domain/OrderTest.java
package example.domain;

import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderTest {
    private Order draftWithOneLine() {
        return Order.create(new OrderId("O-100"), "C-10", "VND")
                .addLine(new OrderLine(
                        "SKU-1", 2, new Money("VND", 15_000)));
    }

    @Test
    void calculatesTotalFromOrderLines() {
        var order = draftWithOneLine()
                .addLine(new OrderLine(
                        "SKU-2", 1, new Money("VND", 20_000)));

        assertEquals(new Money("VND", 50_000), order.total());
    }

    @Test
    void rejectsLineWithDifferentCurrency() {
        var order = Order.create(new OrderId("O-101"), "C-10", "VND");

        assertThrows(
                IllegalArgumentException.class,
                () -> order.addLine(new OrderLine(
                        "SKU-USD", 1, new Money("USD", 100))));
    }

    @Test
    void confirmsNonEmptyDraftOrder() {
        var draft = draftWithOneLine();

        var confirmed = draft.confirm();

        assertEquals(OrderStatus.CONFIRMED, confirmed.status());
        assertEquals(OrderStatus.DRAFT, draft.status());
        assertEquals(draft, confirmed); // cùng identity dù state đã đổi
        assertEquals(draft.hashCode(), confirmed.hashCode());
    }

    @Test
    void cannotConfirmEmptyOrder() {
        var empty = Order.create(new OrderId("O-102"), "C-10", "VND");

        assertThrows(InvalidOrderTransition.class, empty::confirm);
    }

    @Test
    void followsConfirmedToShippedTransition() {
        var shipped = draftWithOneLine().confirm().ship();

        assertEquals(OrderStatus.SHIPPED, shipped.status());
    }

    @Test
    void cannotShipDraftOrder() {
        var draft = draftWithOneLine();

        assertThrows(InvalidOrderTransition.class, draft::ship);
    }

    @Test
    void cannotAddLineAfterConfirmation() {
        var confirmed = draftWithOneLine().confirm();

        assertThrows(
                InvalidOrderTransition.class,
                () -> confirmed.addLine(new OrderLine(
                        "SKU-2", 1, new Money("VND", 5_000))));
    }

    @Test
    void cannotCancelShippedOrder() {
        var shipped = draftWithOneLine().confirm().ship();

        assertThrows(InvalidOrderTransition.class, shipped::cancel);
    }

    @Test
    void canCancelConfirmedOrder() {
        var cancelled = draftWithOneLine().confirm().cancel();

        assertEquals(OrderStatus.CANCELLED, cancelled.status());
    }
}
```

Các test kiểm tra kết quả quan sát được: tổng tiền, trạng thái mới, trạng thái object cũ và các hành vi bị từ chối. Điều này bảo vệ contract của domain mà không khóa test vào cách triển khai nội bộ.

## 8. Tích hợp entity vào Clean Architecture

Use case thuộc application sẽ nhận command, tải aggregate qua output port, gọi hành vi domain và lưu kết quả qua repository. Adapter database hiện thực repository; nó không tự quyết định transition nghiệp vụ.

```java
// application/ConfirmOrderInputPort.java
package example.application;

public interface ConfirmOrderInputPort {
    void execute(String orderId);
}
```

```java
// application/OrderRepository.java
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
// application/OrderNotFound.java
package example.application;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound(OrderId id) {
        super("Không tìm thấy đơn hàng: " + id.value());
    }
}
```

```java
// application/ConfirmOrderInteractor.java
package example.application;

import example.domain.Order;
import example.domain.OrderId;
import java.util.Objects;

public final class ConfirmOrderInteractor
        implements ConfirmOrderInputPort {
    private final OrderRepository orders;

    public ConfirmOrderInteractor(OrderRepository orders) {
        this.orders = Objects.requireNonNull(orders);
    }

    @Override
    public void execute(String orderId) {
        OrderId id = new OrderId(orderId);
        Order order = orders.findById(id)
                .orElseThrow(() -> new OrderNotFound(id));
        orders.save(order.confirm());
    }
}
```

Application chỉ phụ thuộc `OrderRepository` do nó định nghĩa. Domain không biết repository, ORM hoặc transaction manager. Trong production, thao tác đọc và lưu cần nằm trong transaction phù hợp; concurrency có thể cần optimistic locking/version để ngăn hai request cùng chuyển trạng thái dựa trên một phiên bản cũ.

Nếu repository adapter lưu entity bằng ORM, hãy cân nhắc mapping giữa domain model và persistence model. Không cần gắn annotation JPA vào domain chỉ để tiện lưu trữ nếu điều đó làm domain phụ thuộc framework. Mapping là trách nhiệm của adapter.

## 9. Lỗi thiết kế thường gặp

| Phản mẫu | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng `double` cho tiền | Sai số làm tròn trong phép tính | Dùng minor units hoặc decimal có quy tắc làm tròn rõ |
| So sánh Money chỉ bằng số tiền | Cộng nhầm hai currency | Equality và phép toán xét cả currency |
| Cho caller truyền tổng tiền tùy ý | Tổng không khớp dòng hàng | Tính tổng từ `OrderLine` |
| Public setter cho status | Bỏ qua transition hợp lệ | Dùng method domain như `confirm`, `ship`, `cancel` |
| Cho phép sửa list từ bên ngoài | Invariant có thể bị phá sau khi validate | Defensive copy và collection bất biến |
| Nhét mọi quy tắc vào controller | Caller khác có thể bỏ qua quy tắc | Bảo vệ invariant trong entity/value object |
| Dùng enum nhưng không kiểm tra transition | Enum vẫn cho phép chuyển tùy tiện | Kiểm tra trạng thái hiện tại trong mỗi hành vi |
| Gắn ORM vào domain mà không cân nhắc | Domain bị kéo theo persistence framework | Để adapter mapping khi cần giữ domain độc lập |

## 10. Checklist thiết kế và kiểm thử

1. Entity có identity ổn định và chịu trách nhiệm bảo vệ invariant?
2. Value Object bất biến và equality dựa trên giá trị?
3. Money luôn mang currency; phép cộng có kiểm tra currency?
4. Phép tính tiền có phát hiện overflow và tránh floating point?
5. Tổng đơn được tính từ dòng hàng?
6. Số lượng, đơn giá và customer/order ID được xác thực?
7. Mỗi transition có điều kiện rõ ràng theo trạng thái hiện tại?
8. Hành vi bị từ chối không làm thay đổi entity ban đầu?
9. Unit test bao phủ cả transition hợp lệ và không hợp lệ?
10. Application phụ thuộc repository port; domain không phụ thuộc ORM/framework?

## 11. Bài tập tự đánh giá

**Bài tập A — Entity hay Value Object?** Vì sao `Order` là entity còn `Money` là Value Object?

*Gợi ý:* Order có identity và vòng đời; Money được xác định hoàn toàn bằng currency và số đơn vị nhỏ.

**Bài tập B — Tiền tệ.** Vì sao không cho phép cộng `Money("VND", 10000)` với `Money("USD", 100)`?

*Gợi ý:* Số lượng không cùng đơn vị đo; cần use case quy đổi với tỷ giá và thời điểm xác định.

**Bài tập C — Transition.** Đơn `DRAFT` rỗng có thể chuyển sang `CONFIRMED` không? Quy tắc nên được kiểm tra ở đâu?

*Gợi ý:* Theo chính sách ví dụ, không. Entity Order phải bảo vệ quy tắc này để mọi caller dùng chung.

**Bài tập D — Persistence.** Adapter JPA có nên tự đổi status từ `DRAFT` sang `SHIPPED` khi lưu không?

*Gợi ý:* Không. Adapter lưu trạng thái đã được domain quyết định; use case gọi hành vi domain trước khi lưu.

## 12. Ghi nhớ

**Entity bảo vệ identity và vòng đời; Value Object bảo vệ tính đúng đắn của giá trị.** `Order` quản lý dòng hàng, tính tổng và chỉ cho phép những transition hợp lệ. `Money` giữ currency cùng minor units, kiểm tra phép toán và không dùng floating point.

Đặt invariant trong domain để mọi use case cùng tuân thủ; kiểm thử trực tiếp bằng JUnit mà không cần framework. Application điều phối qua repository port, còn adapter chịu trách nhiệm lưu/đọc và mapping. Cách tổ chức này giữ chính sách đơn hàng độc lập với database và framework theo Dependency Rule.
