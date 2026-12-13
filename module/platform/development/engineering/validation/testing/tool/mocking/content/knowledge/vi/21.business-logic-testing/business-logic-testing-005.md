# Kiểm chứng không lưu hoặc không gửi thông báo khi điều kiện thất bại

Trong các quy trình nghiệp vụ có nhiều bước, **một hành động không xảy ra** đôi khi quan trọng ngang với một hành động thành công. Khi đơn hàng không hợp lệ, tồn kho không đáp ứng hoặc thanh toán bị từ chối, service thường phải **dừng trước khi lưu đơn và gửi thông báo xác nhận**. Nếu chỉ kiểm tra trạng thái trả về là `OUT_OF_STOCK` hay `PAYMENT_DECLINED`, bài kiểm thử có thể bỏ sót lỗi nghiêm trọng: service đã vô tình ghi bản ghi hoặc phát một thông báo “đặt hàng thành công”.

Mockito giúp diễn đạt các yêu cầu phủ định bằng `verify(mock, never()).method(...)` hoặc `verifyNoInteractions(mock)`. Tuy vậy, verification phủ định chỉ đáng tin khi dùng đúng **ranh giới phụ thuộc**, **giai đoạn xử lý** và **phạm vi cấm**. Nó không tự chứng minh database thật chưa có bản ghi, không bù trừ tác động đã phát sinh và không mặc định bao quát tác vụ bất đồng bộ sẽ chạy về sau.

Bài thuộc chương **Kiểm thử nghiệp vụ** của module thực hành test double và Mockito cho Java. Mục tiêu là giữ service thật làm *system under test* (SUT), cô lập các cổng I/O bằng mock, kết hợp JUnit Jupiter assertion với verification “không lưu/không gửi” vừa đủ và tránh tạo test dễ vỡ khi refactor.

## 1. Xác định chính xác điều gì bị cấm theo từng nhánh

Hãy bắt đầu bằng **hợp đồng nghiệp vụ**, không bắt đầu từ cú pháp Mockito. Ví dụ quy trình thanh toán đơn hàng gồm kiểm tra input, kiểm tra tồn kho, thanh toán, lưu đơn và gửi thông báo:

~~~mermaid
flowchart TD
    A["Nhận yêu cầu đặt hàng"] --> B{"Input hợp lệ?"}
    B -->|Không| X["Ném lỗi input<br/>KHÔNG gọi các cổng ngoài"]
    B -->|Có| C{"Tồn kho đủ?"}
    C -->|Không| D["OUT_OF_STOCK<br/>KHÔNG thanh toán/lưu/gửi"]
    C -->|Có| E{"Thanh toán?"}
    E -->|Từ chối| F["PAYMENT_DECLINED<br/>KHÔNG lưu/gửi"]
    E -->|Lỗi tạm thời| G["RETRY_REQUIRED<br/>KHÔNG lưu/gửi"]
    E -->|Thành công| H["Lưu đơn"]
    H --> I{"Lưu thành công?"}
    I -->|Không| J["Lan truyền lỗi lưu<br/>KHÔNG gửi thông báo"]
    I -->|Có| K["Gửi xác nhận"]
    K --> L["CONFIRMED"]
~~~

Các nhánh khác nhau có **mức cấm khác nhau**:

| Tình huống | Kết quả SUT kỳ vọng | Điều không được xảy ra |
| --- | --- | --- |
| Input không hợp lệ | `IllegalArgumentException` | Không kiểm tra tồn kho, không thanh toán, không lưu, không gửi. |
| Không đủ tồn kho | `OUT_OF_STOCK` | Không thanh toán, không lưu đơn, không gửi xác nhận. |
| Thanh toán bị từ chối | `PAYMENT_DECLINED` | Không lưu đơn, không gửi xác nhận. |
| Cổng thanh toán tạm lỗi | `RETRY_REQUIRED` | Không lưu đơn, không gửi xác nhận. |
| Lưu đơn bị lỗi | Exception được lan ra | Không gửi xác nhận; **không thể khẳng định chưa từng gọi lưu**. |
| Đơn đã được lưu, gửi thông báo bị lỗi | Exception được lan ra | Không được suy luận “chưa lưu”; cần chính sách retry/outbox ở mức thiết kế. |
| Thành công | `CONFIRMED` | Phải có lệnh lưu đúng dữ liệu và lệnh gửi xác nhận. |

Bảng này là **hợp đồng minh họa**, không phải quy tắc bắt buộc cho mọi ứng dụng. Một hệ thống khác có thể ghi “đơn thất bại” vào audit, tạo bản ghi pending hoặc gửi cảnh báo riêng. Khi đó phải viết yêu cầu phủ định cụ thể: “không lưu đơn ở trạng thái CONFIRMED”, “không gửi thông báo thành công”, thay vì cấm tất cả hoạt động ghi dữ liệu.

## 2. Cô lập đúng ranh giới: SUT thật và các cổng bên ngoài

Để kiểm tra logic dừng sớm, ta cần chạy service thật nhưng tránh gọi inventory API, payment gateway, database và email service thật.

~~~mermaid
flowchart LR
    T["JUnit 5 test"] --> S["OrderCheckoutService<br/>SUT thật"]
    S --> I["StockPort<br/>Mockito mock"]
    S --> P["PaymentPort<br/>Mockito mock"]
    S --> R["OrderStore<br/>Mockito mock"]
    S --> N["ConfirmationSender<br/>Mockito mock"]
    I -. "production" .-> E1["Inventory API"]
    P -. "production" .-> E2["Payment API"]
    R -. "production" .-> E3["Database"]
    N -. "production" .-> E4["Email / message broker"]
~~~

Mockito mock ở đây đóng vai trò **test double ghi nhận tương tác**. SUT phải được inject đúng những instance mock mà test cấu hình và xác minh.

Một lỗi thiết kế bài test phổ biến là mock luôn `OrderCheckoutService` rồi stub `checkout(...)` trả `PAYMENT_DECLINED`. Bài test như vậy chỉ kiểm tra Mockito trả lời theo lệnh, **không chứng minh service dừng trước bước lưu hoặc gửi**.

## 3. Mô hình Java dùng xuyên suốt bài học

Ví dụ sử dụng Java 17+, với `record` để tạo dữ liệu đơn hàng bất biến và có `equals` theo giá trị.

~~~java
import java.util.Locale;
import java.util.Objects;

record CheckoutCommand(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalCents
) {}

record StoredOrder(
    String orderId,
    String customerId,
    String sku,
    int quantity,
    long totalCents
) {}

enum PaymentDecision {
    APPROVED,
    DECLINED
}

enum CheckoutStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    PAYMENT_DECLINED,
    RETRY_REQUIRED
}

record CheckoutResult(String orderId, CheckoutStatus status) {}

interface StockPort {
    boolean available(String sku, int quantity);
}

interface PaymentPort {
    PaymentDecision pay(String orderId, long totalCents);
}

interface OrderStore {
    void save(StoredOrder order);
}

interface ConfirmationSender {
    void sendConfirmation(String orderId, String customerId);
}

final class PaymentUnavailableException extends RuntimeException {
    PaymentUnavailableException(String message) {
        super(message);
    }
}

final class StorageUnavailableException extends RuntimeException {
    StorageUnavailableException(String message) {
        super(message);
    }
}
~~~

Ở ví dụ này, `StockPort.available(...)` chỉ **kiểm tra khả dụng**, không giữ tồn kho thật. Điều đó giúp ta tập trung vào chính sách “không ghi/không thông báo” sau khi không đạt điều kiện. Nếu hệ thống thật có bước **reserve inventory** tạo tác động, cần bổ sung kiểm thử hủy giữ hàng hoặc compensation sau thanh toán thất bại; việc không lưu đơn **không đủ** để chứng minh toàn bộ workflow an toàn.

Service thực hiện đúng thứ tự các nhánh:

~~~java
final class OrderCheckoutService {
    private final StockPort stock;
    private final PaymentPort payment;
    private final OrderStore orders;
    private final ConfirmationSender notifications;

    OrderCheckoutService(
            StockPort stock,
            PaymentPort payment,
            OrderStore orders,
            ConfirmationSender notifications) {
        this.stock = Objects.requireNonNull(stock);
        this.payment = Objects.requireNonNull(payment);
        this.orders = Objects.requireNonNull(orders);
        this.notifications = Objects.requireNonNull(notifications);
    }

    CheckoutResult checkout(CheckoutCommand cmd) {
        Objects.requireNonNull(cmd, "cmd");

        if (cmd.orderId() == null || cmd.orderId().isBlank()
                || cmd.customerId() == null
                || cmd.customerId().isBlank()
                || cmd.sku() == null || cmd.sku().isBlank()
                || cmd.quantity() <= 0 || cmd.totalCents() <= 0) {
            throw new IllegalArgumentException(
                "Yêu cầu thanh toán không hợp lệ"
            );
        }

        String normalizedSku = cmd.sku()
            .trim()
            .toUpperCase(Locale.ROOT);

        if (!stock.available(normalizedSku, cmd.quantity())) {
            return new CheckoutResult(
                cmd.orderId(), CheckoutStatus.OUT_OF_STOCK
            );
        }

        final PaymentDecision decision;
        try {
            decision = Objects.requireNonNull(
                payment.pay(cmd.orderId(), cmd.totalCents()),
                "PaymentPort trả về null"
            );
        } catch (PaymentUnavailableException failure) {
            return new CheckoutResult(
                cmd.orderId(), CheckoutStatus.RETRY_REQUIRED
            );
        }

        if (decision == PaymentDecision.DECLINED) {
            return new CheckoutResult(
                cmd.orderId(), CheckoutStatus.PAYMENT_DECLINED
            );
        }

        orders.save(new StoredOrder(
            cmd.orderId(),
            cmd.customerId(),
            normalizedSku,
            cmd.quantity(),
            cmd.totalCents()
        ));

        notifications.sendConfirmation(
            cmd.orderId(), cmd.customerId()
        );

        return new CheckoutResult(
            cmd.orderId(), CheckoutStatus.CONFIRMED
        );
    }
}
~~~

Chính sách ở đây cố ý hẹp:

- **Không có `catch` bao trùm mọi exception.** Chỉ lỗi tạm thời của cổng thanh toán được đổi thành `RETRY_REQUIRED`.
- Nếu `orders.save(...)` ném lỗi, lệnh `notifications.sendConfirmation(...)` phía sau **không được gọi**; exception tiếp tục lan ra caller.
- Nếu lệnh gửi thông báo ném lỗi sau khi lưu đơn, không thể suy ra thao tác lưu chưa xảy ra. Workflow production có thể cần outbox, idempotency và retry riêng; phần đó nằm ngoài minh họa unit test hiện tại.
- `OrderCheckoutService` là **mã thật cần kiểm tra**. Các phụ thuộc được tạo mock trong test.

## 4. Ba kiểu xác minh phủ định của Mockito

Mockito cung cấp các API khác nhau; nên chọn theo phạm vi nghiệp vụ.

| API | Phạm vi kiểm chứng | Ví dụ mục tiêu |
| --- | --- | --- |
| `verify(mock, never()).method(args)` | Không có lời gọi **khớp method và đối số** đã chỉ định. | Không gửi email xác nhận cho một đơn cụ thể. |
| `verifyNoInteractions(mock)` | Không có **bất kỳ lời gọi** nào trên mock trong phần tương tác đã được ghi nhận. | Không dùng cổng lưu đơn trong nhánh hết hàng. |
| `verifyNoMoreInteractions(mock)` | Không còn tương tác **chưa được xác minh** sau các verification khác. | Trường hợp hiếm khi hợp đồng cấm mọi lời gọi bổ sung. |

### `never()` là không gọi method, không phải không làm gì

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

// Dùng sau khi SUT đã chạy:
verify(orders, never()).save(any());
verify(notifications, never())
    .sendConfirmation(any(), any());
~~~

`any()` generic trong hai verification trên có thể khớp cả `null` và giá trị tham chiếu thích hợp, nên phản ánh ý định **không có bất kỳ lời gọi nào đến các method đó**. Trái lại, `any(StoredOrder.class)` chỉ khớp đối tượng `StoredOrder` không null; nếu có bug `save(null)`, verification phủ định với `any(StoredOrder.class)` có thể bỏ lọt.

Nếu API có nhiều overload, cần dùng matcher **đủ kiểu** để Java chọn đúng method. Cần nhớ matcher chỉ dành cho **lời gọi mock trong stubbing hoặc verification**, không phải dữ liệu tạo `CheckoutCommand`.

### `verifyNoInteractions(...)` mạnh hơn khi toàn bộ cổng bị cấm

~~~java
import static org.mockito.Mockito.verifyNoInteractions;

verifyNoInteractions(orders, notifications);
~~~

Câu này có nghĩa test không mong đợi bất kỳ lời gọi nào đến hai mock. Với cổng lưu chỉ có method `save(...)` và cổng thông báo chỉ có `sendConfirmation(...)`, nó diễn đạt ý định rất ngắn.

Nhưng nếu `OrderStore` còn method `findById(...)` và nhánh thất bại được phép **đọc** đơn, `verifyNoInteractions(orders)` sẽ quá chặt: yêu cầu thực sự có thể chỉ là **không gọi `save(...)`**. Khi đó dùng `never()` trên đúng method là phù hợp hơn.

### Không dùng `verifyNoMoreInteractions` theo thói quen

~~~java
// Có thể xác minh tác động nghiệp vụ trong test thành công:
verify(orders).save(expectedOrder);

// Không nhất thiết phải có:
// verifyNoMoreInteractions(orders, notifications);
~~~

Một tương tác logging, metrics hoặc tra cứu hợp lệ được thêm sau refactor có thể làm test thất bại dù hợp đồng nghiệp vụ không đổi. Chỉ kiểm tra “không còn tương tác nào khác” nếu đó là **một quy tắc cần bảo vệ**, không phải khẩu hiệu kiểm thử nghiêm ngặt.

## 5. Bộ test JUnit Jupiter: fixture sạch cho từng kịch bản

JUnit Jupiter và `MockitoExtension` giúp tạo các mock cho từng lượt test. Dùng `@BeforeEach` để dựng SUT thật với đúng các mock đó.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderCheckoutServiceTest {
    @Mock StockPort stock;
    @Mock PaymentPort payment;
    @Mock OrderStore orders;
    @Mock ConfirmationSender notifications;

    private OrderCheckoutService service;

    @BeforeEach
    void setUp() {
        service = new OrderCheckoutService(
            stock, payment, orders, notifications
        );
    }

    private CheckoutCommand command() {
        return new CheckoutCommand(
            "ORD-17", "CUSTOMER-5", " sku-7 ", 2, 100_000L
        );
    }

    // Các @Test dưới đây thuộc class này.
}
~~~

Trong các mục sau, những method test có thể được đặt **vào cùng class trên**. Không cần đưa tất cả stubbing vào `@BeforeEach`: mỗi kịch bản chỉ stub **đúng lời gọi nó thực sự đi qua**, giúp chẩn đoán rõ và tránh cảnh báo `UnnecessaryStubbingException`.

## 6. Kịch bản 1: input sai không được chạm vào phụ thuộc

Input thiếu mã đơn hoặc số lượng không hợp lệ phải bị từ chối trước khi kiểm tra kho, thanh toán, lưu hay gửi.

~~~java
@Test
void soLuongSaiThiKhongGoiBatKyCongTacVienNao() {
    CheckoutCommand invalid = new CheckoutCommand(
        "ORD-17", "CUSTOMER-5", "SKU-7", 0, 100_000L
    );

    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(invalid)
    );

    assertEquals(
        "Yêu cầu thanh toán không hợp lệ",
        error.getMessage()
    );

    verifyNoInteractions(stock, payment, orders, notifications);
}
~~~

**Giải thích:**

1. `assertThrows(...)` chứng minh SUT thực sự từ chối request.
2. `verifyNoInteractions(...)` chứng minh không có cổng ngoài nào được yêu cầu thực hiện công việc.
3. Test **không stub bất kỳ dependency nào**, vì theo hợp đồng không được gọi đến chúng.

Đây là ví dụ hợp lý để cấm **toàn bộ tương tác**. Tuy nhiên, nếu nghiệp vụ yêu cầu ghi audit về request sai thông qua một cổng `AuditSink`, việc cấm mọi phụ thuộc sẽ không còn đúng; hãy điều chỉnh verification theo hợp đồng thực.

## 7. Kịch bản 2: hết hàng thì không thanh toán, không lưu, không thông báo

Với tồn kho không đủ, service trả `OUT_OF_STOCK` và dừng sớm.

~~~java
@Test
void hetHangThiDungTruocThanhToanLuuVaThongBao() {
    // Arrange: chỉ có một lời gọi stock được phép.
    when(stock.available("SKU-7", 2)).thenReturn(false);

    // Act
    CheckoutResult actual = service.checkout(command());

    // Assert: caller thấy đúng nhánh thất bại.
    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.OUT_OF_STOCK),
        actual
    );

    // Verify: các cổng về sau không hề được đụng đến.
    verifyNoInteractions(payment, orders, notifications);
}
~~~

Ở đây `verifyNoInteractions(stock)` là **sai**, vì gọi kho là bước cần thực hiện. Nếu yêu cầu định tuyến SKU và quantity chính xác cũng là hợp đồng quan trọng, có thể thêm:

~~~java
verify(stock).available("SKU-7", 2);
~~~

Nhưng không bắt buộc verify mọi lần gọi kho trong mọi test. Assertion trên status kết hợp việc không gọi ba cổng tiếp theo đã cung cấp bằng chứng chính cho mục tiêu “dừng khi hết hàng”.

Một bug như “service vẫn gọi payment khi stock trả false” sẽ làm `verifyNoInteractions(payment)` thất bại, ngay cả khi status cuối cùng vẫn là `OUT_OF_STOCK`. Đó là lý do assertion kết quả và verification phủ định **bổ sung cho nhau**.

## 8. Kịch bản 3: thanh toán từ chối thì không lưu và không gửi

Khác với hết hàng, khi thanh toán bị từ chối thì service **phải có lời gọi thanh toán** trước khi dừng. Vì vậy không được áp `verifyNoInteractions(payment)`.

~~~java
@Test
void thanhToanTuChoiThiKhongLuuVaKhongGuiXacNhan() {
    when(stock.available("SKU-7", 2)).thenReturn(true);
    when(payment.pay("ORD-17", 100_000L))
        .thenReturn(PaymentDecision.DECLINED);

    CheckoutResult actual = service.checkout(command());

    assertEquals(
        new CheckoutResult(
            "ORD-17", CheckoutStatus.PAYMENT_DECLINED
        ),
        actual
    );

    verifyNoInteractions(orders, notifications);
}
~~~

Test này bảo vệ hai điều:

- **Đầu ra đúng:** payment declined → `PAYMENT_DECLINED`.
- **Không có tác động bị cấm:** không `save(...)` và không `sendConfirmation(...)`.

Không nên gọi `when(orders.save(...))` vì method trả `void` và branch này vốn **không được gọi đến store**. Tương tự, không cần `doNothing().when(notifications).sendConfirmation(...)`: method `void` trên mock đã không tạo tác động thật, còn điều ta muốn chứng minh là **không có lời gọi**.

Nếu không muốn cấm tất cả method trên hai cổng (ví dụ store vẫn được phép tra cứu), có thể thay verification bằng dạng hẹp:

~~~java
import static org.mockito.Mockito.never;

verify(orders, never()).save(any());
verify(notifications, never())
    .sendConfirmation(any(), any());
~~~

Trong cả hai cách, `verify` được thực hiện **sau** `service.checkout(...)`. Đặt verification trước bước Act không chứng minh SUT không làm điều gì: tại thời điểm đó SUT chưa chạy.

## 9. Kịch bản 4: thanh toán lỗi tạm thời vẫn không lưu hay gửi

Ngoại lệ từ cổng thanh toán khác với kết quả `DECLINED`. Service minh họa bắt `PaymentUnavailableException` và chuyển thành `RETRY_REQUIRED`.

~~~java
@Test
void congThanhToanLoiThiTraRetryVaKhongLuuKhongGui() {
    when(stock.available("SKU-7", 2)).thenReturn(true);
    when(payment.pay("ORD-17", 100_000L)).thenThrow(
        new PaymentUnavailableException("Gateway unavailable")
    );

    CheckoutResult actual = service.checkout(command());

    assertEquals(
        new CheckoutResult(
            "ORD-17", CheckoutStatus.RETRY_REQUIRED
        ),
        actual
    );

    verifyNoInteractions(orders, notifications);
}
~~~

Vì SUT **đã xử lý** loại exception này, test không dùng `assertThrows(PaymentUnavailableException.class, ...)` trên `service.checkout(...)`. Nếu hợp đồng một service khác yêu cầu lỗi lan ra ngoài, khi đó mới kiểm tra exception trực tiếp.

Cũng không nên tắt strict stubbing chỉ vì thấy mock không được gọi: trong nhánh này, `stock.available(...)` và `payment.pay(...)` đều **được gọi**, còn `orders` và `notifications` không cần stub.

Một test chỉ assert `RETRY_REQUIRED` có thể bỏ lọt lỗi “lưu đơn pending thành công” hoặc “gửi email thành công” nếu service bị triển khai sai. Verification phủ định trên hai cổng giúp bắt đúng tác động không được phép.

## 10. Kịch bản 5: lưu đơn lỗi thì chỉ cấm thông báo

Đây là một điểm phân biệt quan trọng: khi method `orders.save(...)` bị gọi nhưng ném ngoại lệ, **không thể nói “không hề gọi lưu”**. Ta chỉ biết rằng câu lệnh gửi thông báo nằm sau nó không được thực hiện nếu code dừng tại exception.

Đối với method `void`, cấu hình ném exception bằng `doThrow(...).when(mock).method(...)`:

~~~java
@Test
void luuDonNemLoiThiKhongGuiThongBaoXacNhan() {
    when(stock.available("SKU-7", 2)).thenReturn(true);
    when(payment.pay("ORD-17", 100_000L))
        .thenReturn(PaymentDecision.APPROVED);

    doThrow(new StorageUnavailableException("Storage down"))
        .when(orders).save(any());

    StorageUnavailableException error = assertThrows(
        StorageUnavailableException.class,
        () -> service.checkout(command())
    );

    assertEquals("Storage down", error.getMessage());

    // Save đã được gọi; không được verifyNoInteractions(orders)!
    verify(orders).save(new StoredOrder(
        "ORD-17", "CUSTOMER-5", "SKU-7", 2, 100_000L
    ));

    // Không được xác nhận thành công sau khi save ném lỗi.
    verifyNoInteractions(notifications);
}
~~~

Với Mockito, `doThrow(...)` chỉ khiến **mock method ném lỗi**. Nó không kiểm chứng database đã rollback transaction hay chưa. Một adapter thật có thể ghi dữ liệu rồi mới thất bại (ví dụ lỗi trong lúc commit hoặc lỗi mạng sau khi server xử lý yêu cầu). Vì thế:

- `verify(orders).save(...)` chứng minh **lệnh lưu đã được SUT yêu cầu**.
- `verifyNoInteractions(notifications)` chứng minh SUT **không yêu cầu gửi xác nhận** trong đường gọi đồng bộ này.
- Không thể kết luận “database không có bản ghi” chỉ từ mock. Nếu yêu cầu là rollback/transaction atomicity, cần bài **integration test** với database và transaction thực, hoặc thiết kế outbox/compensation tương ứng.

Nhận định “exception xảy ra nên mọi tác động trước đó đều bị hoàn tác” là **sai** nếu không có cơ chế transaction/rollback bảo đảm điều đó.

## 11. Kịch bản thành công làm đối chứng

Để test các nhánh thất bại có ý nghĩa, hãy có ít nhất một test **nhánh thành công**. Nó xác nhận rằng khi đủ điều kiện, SUT thực sự được phép và cần gọi lưu/gửi.

~~~java
@Test
void duDieuKienThiLuuDungDonVaGuiXacNhan() {
    when(stock.available("SKU-7", 2)).thenReturn(true);
    when(payment.pay("ORD-17", 100_000L))
        .thenReturn(PaymentDecision.APPROVED);

    CheckoutResult actual = service.checkout(command());

    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.CONFIRMED),
        actual
    );

    verify(orders).save(new StoredOrder(
        "ORD-17", "CUSTOMER-5", "SKU-7", 2, 100_000L
    ));
    verify(notifications).sendConfirmation(
        "ORD-17", "CUSTOMER-5"
    );
}
~~~

Vì `StoredOrder` là `record`, Mockito có thể so sánh đúng dữ liệu qua `equals`. Nếu SUT tạo một object phức tạp không có `equals` phù hợp, có thể dùng `ArgumentCaptor` để đọc payload từ lệnh `save(...)`:

~~~java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<StoredOrder> saved =
    ArgumentCaptor.forClass(StoredOrder.class);

verify(orders).save(saved.capture());

assertEquals("SKU-7", saved.getValue().sku());
assertEquals(100_000L, saved.getValue().totalCents());
~~~

Captor ở đây là **một cách xác minh thay thế** cho `verify(orders).save(expectedOrder)`, không cần chạy thêm cả hai chỉ để kiểm tra lặp lại. Trong nhánh thất bại **không có lời gọi lưu**, captor không cung cấp bằng chứng phủ định tốt hơn `never()`/`verifyNoInteractions(...)`.

### Nếu thông báo lỗi sau khi đã lưu?

Trong thứ tự đang thiết kế, `orders.save(...)` chạy **trước** `notifications.sendConfirmation(...)`. Nếu notifier ném exception, lời gọi lưu đã diễn ra. Do đó, không nên viết test kỳ vọng “không lưu” cho nhánh này.

~~~java
// Đoạn minh họa trong một @Test thành công đến bước gửi.
// Giả định hai stub stock/payment đã được cấu hình APPROVED.
doThrow(new IllegalStateException("Email service unavailable"))
    .when(notifications)
    .sendConfirmation("ORD-17", "CUSTOMER-5");

assertThrows(
    IllegalStateException.class,
    () -> service.checkout(command())
);

// Hợp đồng hiện tại: lưu đã được yêu cầu trước khi gửi lỗi.
verify(orders).save(new StoredOrder(
    "ORD-17", "CUSTOMER-5", "SKU-7", 2, 100_000L
));
~~~

Nếu nghiệp vụ yêu cầu “đơn đã lưu thì phải gửi xác nhận **cuối cùng** dù email tạm lỗi”, cần chính sách retry/outbox/idempotency; một test kiểm tra `verify(...)` đồng bộ không chứng minh được bảo đảm giao nhận ở môi trường phân tán.

## 12. Matcher và phạm vi cấm: những bẫy dễ bỏ lọt lỗi

### Cấm một ID cụ thể chưa chắc là cấm mọi thông báo

Giả sử test viết:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

// Chỉ cấm thông báo với đúng orderId này:
verify(notifications, never()).sendConfirmation(
    eq("ORD-17"), anyString()
);
~~~

Nếu SUT gửi nhầm `"ORD-18"`, verification trên vẫn có thể pass, mặc dù yêu cầu nghiệp vụ là **không gửi xác nhận nào** trong nhánh thất bại.

Khi hợp đồng cấm mọi thông báo, hãy viết:

~~~java
verifyNoInteractions(notifications);
// Hoặc, nếu chỉ cấm method xác nhận:
verify(notifications, never()).sendConfirmation(any(), any());
~~~

Kiểm tra phủ định phải rộng **đủ để bắt bug**, nhưng không rộng đến mức cấm tương tác khác hợp lệ. Đó là lý do chọn `never()` hay `verifyNoInteractions(...)` theo hợp đồng thay vì theo thói quen.

### `any(Class)` khác `any()` ở giá trị null

~~~java
verify(orders, never()).save(any(StoredOrder.class));
~~~

Dòng này chỉ phủ định lời gọi lưu với đối tượng `StoredOrder` **không null**. Nó không đồng nghĩa “không có bất cứ `save(...)` nào” nếu SUT có thể gọi `save(null)`. Khi cần kiểm tra toàn bộ tương tác, `verifyNoInteractions(orders)` là cách rất rõ. Khi chỉ cấm method save, `verify(orders, never()).save(any())` phù hợp với interface minh họa.

### Không trộn matcher và literal

~~~java
// SAI nếu dùng anyString() cho một tham số,
// nhưng để literal trực tiếp ở tham số còn lại:
// verify(notifications, never())
//     .sendConfirmation("ORD-17", anyString());
~~~

Khi trong cùng một lời gọi mock đã dùng matcher, dùng matcher cho **mọi đối số**:

~~~java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyString;

verify(notifications, never()).sendConfirmation(
    eq("ORD-17"), anyString()
);
~~~

Lỗi `InvalidUseOfMatchersException` là do cách dùng matcher, **khác** với bug nghiệp vụ về việc thông báo có xảy ra hay không.

## 13. Khi nào test phủ định trở nên quá chặt?

Kiểm thử “không lưu/không gửi” nhằm bảo vệ **bất biến nghiệp vụ** (*business invariant*), không nhằm đóng băng từng bước nội bộ.

Ví dụ, giả sử một phiên bản mới của `OrderStore` có thêm method `exists(String orderId)` để kiểm tra đơn trùng trước khi thanh toán. Trong nhánh thất bại, việc **đọc** để xác minh mã đơn có thể hợp lệ, dù vẫn tuyệt đối không được `save(...)`.

Nếu test cũ dùng:

~~~java
verifyNoInteractions(orders);
~~~

nó sẽ fail sau khi service thêm `orders.exists(...)`. Nếu yêu cầu thật là “không **ghi** đơn”, test phù hợp hơn là:

~~~java
verify(orders, never()).save(any());
~~~

Ngược lại, nếu nghiệp vụ bảo mật quy định khi validation fail thì **không được chạm vào database dù chỉ đọc**, `verifyNoInteractions(orders)` là lựa chọn đúng.

Bảng chọn mức kiểm chứng:

| Yêu cầu nghiệp vụ | Verification phù hợp | Không nên dùng |
| --- | --- | --- |
| Input sai không được truy cập bất kỳ cổng nào | `verifyNoInteractions(allPorts)` | Stub rồi verify từng method một cách thừa thãi. |
| Thanh toán thất bại thì không được ghi đơn, vẫn cho phép đọc | `verify(orders, never()).save(any())` | `verifyNoInteractions(orders)` nếu cổng được phép đọc. |
| Hết hàng thì không thanh toán hoặc thông báo | `verifyNoInteractions(payment, notifications)` | `verifyNoInteractions(stock)` vì stock phải được hỏi. |
| Lưu lỗi thì tuyệt đối không gửi xác nhận | `verifyNoInteractions(notifications)` | `verifyNoInteractions(orders)` vì lời gọi lưu có xảy ra. |
| Thông báo chỉ được gửi một lần khi thành công | `verify(notifications).sendConfirmation(id, customerId)` | `times(n)` cho mọi method nội bộ không liên quan. |
| Toàn bộ workflow không được tạo bất kỳ side effect nào | Kiểm tra từng cổng phù hợp **và** integration test cho tài nguyên thật | Chỉ dựa vào mock để kết luận trạng thái DB thật. |

Mỗi verification nên trả lời một câu hỏi có thể diễn đạt như yêu cầu nghiệp vụ. Nếu một phép kiểm tra chỉ tồn tại vì đó là thứ dễ gọi trong Mockito, hãy cân nhắc bỏ nó.

## 14. Những giới hạn cần biết: giao dịch, side effect và bất đồng bộ

### 14.1. Không có tương tác trên mock khác với không có tác động trên hệ thống thật

`verifyNoInteractions(orders)` chứng minh **test không ghi nhận lời gọi nào lên mock `orders`** trong thời điểm kiểm tra. Điều này có giá trị nếu SUT thực sự dùng đúng mock đó. Nó không chứng minh một bean khác, một static helper hoặc một tác vụ chạy nền không ghi dữ liệu qua đường khác.

Để tăng độ tin cậy:

- Inject đúng cổng vào SUT qua constructor.
- Không để SUT tự `new` một adapter database hoặc email ngoài tầm kiểm soát của test.
- Giữ số lượng cổng side effect rõ ràng, không che giấu I/O trong domain object.
- Có integration/contract test cho adapter thật, DB transaction, outbox hoặc broker khi cần.

### 14.2. Mock không chứng minh rollback

Nếu repository mock ném exception, nó không thể mô phỏng đầy đủ transaction isolation, commit, rollback hoặc trường hợp database ghi xong nhưng client mất kết nối. Test nên xác minh chính sách của **service tại ranh giới cộng tác viên**, không suy diễn kết quả vật lý ở database.

Với các thao tác phân tán, ý định “chỉ gửi sau khi lưu thành công” thường cần outbox hoặc cơ chế tương đương để tránh mất thông báo hay gửi trùng. Test Mockito ở đây là **một tầng** bằng chứng, không phải toàn bộ bảo đảm hệ thống.

### 14.3. `verifyNoInteractions` ngay sau khi submit async là chưa đủ

Giả sử service đặt việc gửi email lên executor:

~~~java
CompletableFuture<Void> sendTask = asyncService.checkoutAsync(command);

// Chưa đủ: task có thể chưa chạy khi verify.
verifyNoInteractions(notifications);
~~~

Test có thể pass chỉ vì thread phụ chưa được scheduler cho chạy, rồi email vẫn được gửi **sau khi test kết thúc**. Đừng dùng `Thread.sleep(...)` tùy ý để “đợi cho chắc”.

Khi kiểm thử workflow async, hãy điều khiển điểm hoàn thành bằng `CompletableFuture` pending, fake executor hoặc scheduler có thể kiểm soát. Chỉ thực hiện negative verification **sau khi luồng nghiệp vụ chịu trách nhiệm cho tác động đó đã hoàn thành theo hợp đồng**, và hiểu rằng một future hoàn thành cũng không mặc nhiên bao phủ mọi tác vụ tách rời (*fire-and-forget*) nếu thiết kế không liên kết chúng.

Ví dụ nguyên tắc:

~~~java
// Khung khái niệm: asyncService được định nghĩa để future
// đại diện cho toàn bộ workflow và mọi side effect dự kiến.
CompletableFuture<CheckoutResult> done =
    asyncService.checkoutAsync(command);

CheckoutResult actual = done.join();
assertEquals(CheckoutStatus.PAYMENT_DECLINED, actual.status());

verifyNoInteractions(orders, notifications);
~~~

Nếu `checkoutAsync(...)` chỉ hoàn thành khi tất cả bước có thể ghi/gửi đã kết thúc, test có cơ sở kiểm tra phủ định. Nếu nó chỉ “đã nhận request và sẽ xử lý sau”, test cần chờ tín hiệu hoàn tất xử lý theo thiết kế hoặc kiểm tra dữ liệu ở ranh giới tương ứng.

### 14.4. Không reset mock để xóa dấu vết một lỗi

Gọi `Mockito.reset(mock)` ngay trước negative verification có thể làm test pass sai vì đã xóa lịch sử tương tác. Điều tương tự xảy ra nếu test dựng mock A nhưng SUT dùng mock B: verification trên A không nói gì về hoạt động thật của B.

Không dùng `reset(...)` hoặc `clearInvocations(...)` chỉ để sửa bài test đang fail. Ưu tiên mock mới trong từng test và xác minh đúng instance được inject.

## 15. Dùng fake trong bộ nhớ khi cần kiểm tra trạng thái cuối

Đôi khi một fake đơn giản dễ hiểu hơn việc verify quá nhiều method. Ví dụ một cổng lưu đơn trong bộ nhớ:

~~~java
import java.util.ArrayList;
import java.util.List;

final class InMemoryOrderStore implements OrderStore {
    private final List<StoredOrder> saved = new ArrayList<>();

    @Override
    public void save(StoredOrder order) {
        saved.add(order);
    }

    List<StoredOrder> allSaved() {
        return List.copyOf(saved);
    }
}
~~~

Test có thể dùng `InMemoryOrderStore` thay Mockito mock và assert:

~~~java
// Đoạn dùng trong test với SUT được inject fake store.
CheckoutResult result = service.checkout(command);

assertEquals(CheckoutStatus.PAYMENT_DECLINED, result.status());
assertEquals(List.of(), store.allSaved());
~~~

Đây là assertion **trạng thái fake**. Nó chứng minh fake không chứa bản ghi sau chạy, trong khi `verify(mock, never()).save(...)` chứng minh method không bị gọi. Hai cách có mục đích gần nhau nhưng không hoàn toàn đồng nhất:

- Fake có thể bỏ qua một lời gọi `save(...)` sai dữ liệu mà không lưu; assert list rỗng **không nhất thiết** chứng minh method chưa từng được gọi.
- Mockito mock phù hợp khi chính **lệnh gọi bị cấm** là điều cần bảo vệ.
- Fake phù hợp khi trạng thái dữ liệu cuối cùng và các quy tắc hoạt động của fake là điều cần quan sát.

Nếu test dùng fake mutable, phải tạo fake mới cho mỗi kịch bản hoặc dọn sạch dữ liệu đúng cách. Không tái dùng list/map giữa các test rồi khiến kết quả phụ thuộc thứ tự thực thi.

## 16. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Test báo thành công dù SUT có ghi dữ liệu | Chỉ assert status, không verify tác động bị cấm. | Thêm `never()` hoặc `verifyNoInteractions(...)` ở đúng cổng. |
| `Wanted but not invoked` khi verify hành động thành công | SUT không chạy nhánh, mock sai instance hoặc đối số khác kỳ vọng. | Kiểm tra input/stubbing và đối tượng đã inject. |
| `NeverWantedButInvoked` | Một lời gọi bị cấm đã xảy ra trên mock. | Đọc stack trace để tìm đường gọi; xác định bug nghiệp vụ hay verification quá chặt. |
| `NoInteractionsWanted` | `verifyNoInteractions(...)` gặp tương tác đã xảy ra. | Nếu lời gọi đó hợp lệ, thu hẹp sang `never()` cho method bị cấm. |
| `UnnecessaryStubbingException` | Stub được cấu hình nhưng kịch bản không dùng. | Chỉ stub các bước service thực sự đi qua; không ép `lenient()` theo thói quen. |
| `InvalidUseOfMatchersException` | Trộn matcher và literal hoặc dùng matcher ngoài Mockito. | Dùng `eq(...)` cho literal khi cần matcher, hoặc bỏ matcher nếu có thể. |
| Test “không lưu” fail ở nhánh lưu ném lỗi | Service **đã gọi** `save(...)` rồi method ném exception. | Chỉ cấm thông báo sau lỗi; phân biệt lệnh gọi và ghi thành công vật lý. |
| Test phủ định pass nhưng email gửi sau khi test kết thúc | Tác vụ bất đồng bộ chưa hoàn tất lúc verify. | Điều khiển hoàn thành/scheduler và kiểm tra ở ranh giới đồng bộ hóa đúng. |
| Test pass vì verify mock không được sử dụng | SUT được tạo bằng dependency instance khác. | Constructor injection, dựng SUT bằng chính mock trong test. |
| Test dễ vỡ sau khi thêm logging hoặc read-only call | `verifyNoInteractions` hoặc `verifyNoMoreInteractions` quá rộng. | Chỉ cấm hành động nghiệp vụ thực sự cần cấm. |
| Mockito pass nhưng DB vẫn có bản ghi | Một adapter thật, tác vụ khác hoặc transaction nằm ngoài mock. | Integration test và kiểm tra kiến trúc I/O thực. |

Một anti-pattern quan trọng: **không viết `verifyNoInteractions(...)` ngay sau Arrange** rồi coi đó là bằng chứng. Khi ấy SUT chưa chạy, nên test chỉ khẳng định trạng thái ban đầu của mock.

## 17. Bài tập tình huống: đăng ký khóa học và thông báo chấp nhận

Một `EnrollmentService` làm việc với:

~~~java
interface EligibilityPort {
    boolean eligible(String studentId, String courseId);
}

interface TuitionPort {
    boolean paymentSucceeded(String studentId, String courseId);
}

interface EnrollmentStore {
    void save(String studentId, String courseId);
}

interface AcceptanceNotifier {
    void sendAcceptance(String studentId, String courseId);
}
~~~

Chính sách:

- Sinh viên **không đủ điều kiện**: trả `INELIGIBLE`, không thu học phí, không lưu đăng ký, không gửi thông báo chấp nhận.
- Học phí **chưa thanh toán**: trả `PAYMENT_PENDING`, không lưu đăng ký, không gửi thông báo chấp nhận.
- Đủ điều kiện và đã trả học phí: lưu đăng ký và gửi thông báo; trả `ENROLLED`.
- Lưu đăng ký ném lỗi: không được gửi thông báo chấp nhận, nhưng không thể nói `save(...)` chưa từng được gọi.

**Yêu cầu:**

1. Viết test nhánh `INELIGIBLE` với `when(eligibility.eligible(...)).thenReturn(false)`, assert status và `verifyNoInteractions(tuition, store, notifier)`.
2. Viết test `PAYMENT_PENDING`: eligibility `true`, tuition `false`, assert status và verify không có thao tác lưu hoặc gửi.
3. Viết test thành công có `verify(store).save(studentId, courseId)` và `verify(notifier).sendAcceptance(...)`.
4. Dùng `doThrow(...)` cho method `void` `store.save(...)`; viết `assertThrows(...)` và chứng minh notifier chưa được gọi.
5. Nếu `EnrollmentStore` có thêm `find(...)`, hãy giải thích khi nào dùng `verify(store, never()).save(any(), any())` thay cho `verifyNoInteractions(store)`.
6. Nếu `AcceptanceNotifier.sendAcceptance(...)` được thực hiện bất đồng bộ, cần chờ tín hiệu nào để kiểm tra việc không gửi đáng tin?
7. Test kiểm tra database thật không có bản ghi sau transaction rollback thuộc loại unit test Mockito hay integration test?

**Gợi ý cho nhánh chưa thanh toán:**

~~~java
when(eligibility.eligible("ST-7", "COURSE-2"))
    .thenReturn(true);
when(tuition.paymentSucceeded("ST-7", "COURSE-2"))
    .thenReturn(false);

// Chạy EnrollmentService thật để lấy status ở bước Act.
assertEquals(EnrollmentStatus.PAYMENT_PENDING, result.status());

// Nếu hai cổng không được dùng trong nhánh này:
verifyNoInteractions(store, notifier);
~~~

Đoạn code là **khung hướng dẫn**, giả định `EnrollmentService` và `EnrollmentStatus` đã được người học định nghĩa trong bài tập. Khi viết test hoàn chỉnh, cần gọi service thật và gán `result` trước assertion. Không xem khung code này là một class có thể biên dịch độc lập.

## 18. Checklist trước khi kết luận “không lưu/không gửi”

- **Yêu cầu cụ thể:** Nhánh thất bại nào phải dừng? Cấm method nào, trên đối tượng nào và trong giai đoạn nào?
- **SUT thật:** Bài test có chạy service thật với đúng các mock được inject không?
- **Kết quả:** Có assert status/exception mà caller quan sát được không?
- **Tác động phủ định:** Có verify **đúng cổng** không lưu hoặc không gửi sau bước Act?
- **Mức cấm:** Có dùng `never()` cho đúng method khi cổng khác vẫn được phép hoạt động?
- **Không bỏ lọt null:** Matcher có phủ cả lời gọi sai đối số hoặc `null` nếu hợp đồng cấm mọi lời gọi?
- **Không nhầm ranh giới:** Nhánh lưu ném exception đã gọi `save(...)`; test có tránh `verifyNoInteractions(orders)` sai không?
- **Không stubbing thừa:** Chỉ mock phản hồi ở các bước SUT thực sự đi qua?
- **Fixture độc lập:** Mỗi test có mock/SUT phù hợp, không dùng `reset(...)` để xóa lịch sử cần kiểm tra?
- **Async:** Đã chờ workflow kết thúc theo hợp đồng, thay vì verify quá sớm hoặc ngủ tùy ý?
- **Side effect thật:** Nếu cần biết database đã rollback/email chưa gửi ngoài hệ thống, có integration/contract test riêng?
- **Đủ nhưng không giòn:** Mỗi verification bảo vệ một bất biến nghiệp vụ, không khóa test vào logging, metrics hoặc thứ tự gọi tùy tiện?

**Ghi nhớ:** Để bảo vệ quy tắc “điều kiện thất bại thì **không lưu** hoặc **không gửi thông báo**”, hãy viết một kịch bản có **đầu vào rõ ràng**, chạy SUT thật, assert kết quả thất bại, rồi verify tác động bị cấm trên đúng Mockito mock. Chọn `never()` khi chỉ cấm một method và `verifyNoInteractions(...)` khi cấm toàn bộ cổng. Luôn phân biệt **không gọi method**, **method đã gọi nhưng ném lỗi**, **đã rollback dữ liệu thật** và **chưa có tác vụ async chạy**. Những phân biệt này giúp unit test Java có giá trị bảo vệ nghiệp vụ mà vẫn ít vỡ khi refactor.

