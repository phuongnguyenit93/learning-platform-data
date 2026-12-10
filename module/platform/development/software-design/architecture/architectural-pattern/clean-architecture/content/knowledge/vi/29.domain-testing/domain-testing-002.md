# Chuyển invariant và quy tắc chuyển trạng thái thành ca kiểm thử

Trong Clean Architecture, domain chứa các quy tắc nghiệp vụ cốt lõi. Một invariant là điều kiện phải luôn đúng đối với entity hoặc value object hợp lệ; quy tắc chuyển trạng thái xác định một hành động được phép thay đổi trạng thái hiện tại như thế nào. Chuyển hai loại quy tắc này thành ca kiểm thử giúp phát hiện lỗi ngay tại domain, nơi chính sách được sở hữu, thay vì chỉ phát hiện chúng qua API hoặc cơ sở dữ liệu.

## 1. Tách invariant khỏi quy tắc chuyển trạng thái

Ví dụ với đơn hàng:

- **Invariant:** tổng tiền phải lớn hơn 0; một đơn hàng luôn có trạng thái hợp lệ.
- **Quy tắc chuyển trạng thái:** chỉ đơn đã thanh toán mới được giao; chỉ đơn chưa giao mới được hủy.
- **Hành vi bị cấm:** giao đơn đang khởi tạo, thanh toán đơn đã hủy hoặc thay đổi đơn đã giao.

Invariant phải đúng sau khi tạo entity và sau mọi thao tác công khai thành công. Quy tắc chuyển trạng thái quyết định thao tác nào hợp lệ trong trạng thái hiện tại. Khi thao tác không hợp lệ, domain từ chối và giữ nguyên trạng thái trước đó.

Hãy viết các quy tắc thành bảng trước khi viết test. Bảng dưới đây là hợp đồng của ví dụ đơn hàng:

| Trạng thái hiện tại | Hành động | Trạng thái kế tiếp | Kết quả |
| --- | --- | --- | --- |
| CREATED | pay | PAID | Cho phép |
| CREATED | cancel | CANCELLED | Cho phép |
| PAID | ship | SHIPPED | Cho phép |
| PAID | cancel | CANCELLED | Cho phép |
| SHIPPED | deliver | DELIVERED | Cho phép |
| DELIVERED hoặc CANCELLED | Bất kỳ thay đổi nào | — | Từ chối |
| CREATED | ship hoặc deliver | — | Từ chối |

## 2. Mô hình hóa quy tắc trong domain

Entity nên bảo vệ trạng thái của chính nó. Không cung cấp setter công khai để adapter có thể gán tùy ý một trạng thái mới. Mỗi hành động kiểm tra điều kiện trước khi cập nhật:

```java
import java.math.BigDecimal;

enum OrderStatus {
    CREATED, PAID, SHIPPED, DELIVERED, CANCELLED
}

final class DomainRuleViolation extends RuntimeException {
    DomainRuleViolation(String message) {
        super(message);
    }
}

final class Order {
    private final BigDecimal total;
    private OrderStatus status;

    Order(BigDecimal total) {
        if (total == null || total.signum() <= 0) {
            throw new DomainRuleViolation("Tổng tiền phải lớn hơn 0");
        }
        this.total = total;
        this.status = OrderStatus.CREATED;
    }

    BigDecimal total() { return total; }
    OrderStatus status() { return status; }

    void pay() {
        requireStatus(OrderStatus.CREATED);
        status = OrderStatus.PAID;
    }

    void ship() {
        requireStatus(OrderStatus.PAID);
        status = OrderStatus.SHIPPED;
    }

    void deliver() {
        requireStatus(OrderStatus.SHIPPED);
        status = OrderStatus.DELIVERED;
    }

    void cancel() {
        if (status != OrderStatus.CREATED && status != OrderStatus.PAID) {
            throw new DomainRuleViolation("Không thể hủy đơn ở trạng thái " + status);
        }
        status = OrderStatus.CANCELLED;
    }

    private void requireStatus(OrderStatus expected) {
        if (status != expected) {
            throw new DomainRuleViolation(
                "Yêu cầu trạng thái " + expected + ", hiện tại là " + status
            );
        }
    }
}
```

Kiểm tra điều kiện trước khi gán trạng thái giúp thao tác thất bại không để lại entity ở trạng thái dở dang. Trong ứng dụng thực, thông báo lỗi có thể được thay bằng mã lỗi domain ổn định để adapter ánh xạ sang HTTP hoặc giao thức khác. Domain không cần biết mã HTTP hay framework xử lý request.

## 3. Viết test cho invariant

Test constructor để xác nhận entity không thể được tạo với dữ liệu vi phạm invariant:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderInvariantTest {
    @Test
    void rejects_zero_total() {
        assertThrows(
            DomainRuleViolation.class,
            () -> new Order(BigDecimal.ZERO)
        );
    }

    @Test
    void rejects_negative_total() {
        assertThrows(
            DomainRuleViolation.class,
            () -> new Order(new BigDecimal("-10.00"))
        );
    }

    @Test
    void valid_order_starts_in_created_state() {
        var order = new Order(new BigDecimal("100.00"));

        assertEquals(OrderStatus.CREATED, order.status());
        assertEquals(new BigDecimal("100.00"), order.total());
    }
}
```

Với value object như `Email`, `Money` hoặc `DateRange`, áp dụng cùng cách tiếp cận: kiểm tra các giá trị biên, dữ liệu rỗng và những tổ hợp không hợp lệ tại điểm khởi tạo. Mỗi test nên mô tả một điều kiện nghiệp vụ cụ thể.

## 4. Viết test cho chuyển trạng thái hợp lệ và bị cấm

Test đường đi hợp lệ để xác nhận chuỗi hành động làm thay đổi trạng thái đúng thứ tự:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class OrderTransitionTest {
    @Test
    void follows_created_paid_shipped_delivered_path() {
        var order = new Order(new BigDecimal("100.00"));

        order.pay();
        assertEquals(OrderStatus.PAID, order.status());

        order.ship();
        assertEquals(OrderStatus.SHIPPED, order.status());

        order.deliver();
        assertEquals(OrderStatus.DELIVERED, order.status());
    }

    @Test
    void cannot_ship_before_payment_and_keeps_original_state() {
        var order = new Order(new BigDecimal("100.00"));

        assertThrows(DomainRuleViolation.class, order::ship);

        assertEquals(OrderStatus.CREATED, order.status());
    }

    @Test
    void cannot_cancel_after_shipping() {
        var order = new Order(new BigDecimal("100.00"));
        order.pay();
        order.ship();

        assertThrows(DomainRuleViolation.class, order::cancel);

        assertEquals(OrderStatus.SHIPPED, order.status());
    }
}
```

Nên có test cho cả nhánh được phép và nhánh bị từ chối: hủy khi `CREATED`, hủy khi `PAID`, giao khi chưa thanh toán, thanh toán hai lần, giao hai lần và thay đổi đơn đã kết thúc. Với mỗi hành động bị từ chối, kiểm tra trạng thái vẫn giữ nguyên. Điều này xác nhận cả điều kiện từ chối lẫn tính toàn vẹn của entity sau lỗi.

## 5. Tổ chức ca kiểm thử từ quy tắc nghiệp vụ

Một quy trình thực tế:

1. Liệt kê invariant của entity và value object, bao gồm điều kiện khởi tạo và điều kiện phải đúng sau thao tác.
2. Liệt kê các trạng thái và hành động, sau đó lập bảng chuyển trạng thái được phép và bị cấm.
3. Viết test cho giá trị biên, từng chuyển đổi hợp lệ, từng nhóm chuyển đổi không hợp lệ và trạng thái kết thúc.
4. Với thao tác thất bại, xác nhận entity không bị thay đổi một phần.
5. Đặt test ở tầng domain, gọi API công khai của entity hoặc value object và dùng dữ liệu xác định.

Domain test thường không cần database, web server, mock framework hay Spring context. Nếu quy tắc phụ thuộc thời gian, truyền `Clock` hoặc một nguồn thời gian qua abstraction để test có thể cố định thời điểm. Nếu quy tắc phụ thuộc một chính sách bên ngoài, kiểm thử riêng quyết định domain và hợp đồng của cổng tương ứng.

Test nên tập trung vào kết quả quan sát được và ngôn ngữ nghiệp vụ, tránh phụ thuộc vào tên method private, cấu trúc collection nội bộ hoặc số lần gọi helper. Khi quy tắc thay đổi, bảng chuyển trạng thái và test phải được cập nhật cùng nhau.

## 6. Tiêu chí hoàn thành

- Mỗi invariant quan trọng có ít nhất một test cho trường hợp hợp lệ và trường hợp vi phạm.
- Mỗi chuyển đổi trạng thái được phép có test xác nhận trạng thái kế tiếp.
- Các chuyển đổi nguy hiểm hoặc bị cấm có test xác nhận domain từ chối.
- Thao tác thất bại không làm entity rơi vào trạng thái không hợp lệ.
- Test chạy độc lập, lặp lại được và không cần hạ tầng bên ngoài.

Khi invariant và chuyển trạng thái được thể hiện thành test, bộ kiểm thử domain trở thành đặc tả có thể chạy của chính sách nghiệp vụ. Các adapter có thể thay đổi theo framework hoặc giao thức, trong khi những quy tắc cốt lõi vẫn được bảo vệ.
