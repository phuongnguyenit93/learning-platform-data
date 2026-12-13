# Khai báo ngoại lệ, phương thức `void` và số lần gọi trong EasyMock

EasyMock là một thư viện tạo test double trên JVM. Giống Mockito, nó cho phép thay cộng tác viên bên ngoài của một service Java để unit test tập trung vào logic nghiệp vụ. Tuy nhiên, cách suy nghĩ khi viết test bằng **EasyMock** thường theo ba giai đoạn rõ rệt: **record kỳ vọng → replay (thực thi) → verify (kiểm tra)**. Với các method trả giá trị, method `void`, exception và số lần gọi, giai đoạn **record** quyết định phần lớn quy tắc test cần bảo vệ.

Bài học thuộc chương **EasyMock** trong module thực hành test double và Mockito để cô lập phụ thuộc trong unit test Java. Trọng tâm là:

- Khai báo method có giá trị trả về bằng `expect(...).andReturn(...)` hoặc `expect(...).andThrow(...)`.
- Khai báo method `void` bằng **gọi method trong pha record** rồi dùng `expectLastCall()`.
- Ràng buộc số lần gọi bằng `once()`, `times(n)`, `times(min, max)`, `atLeastOnce()` và `anyTimes()`.
- Dùng `replay(...)` và `verify(...)` đúng thời điểm; hiểu tại sao lời gọi không mong đợi và lời gọi còn thiếu được phát hiện khác nhau.
- Giữ **SUT thật**, chỉ mock cổng I/O, kết hợp assertion kết quả với verification những tương tác có ý nghĩa; tránh test dễ vỡ khi refactor.

Các ví dụ dùng Java 17 và JUnit Jupiter (JUnit 5). EasyMock và Mockito được so sánh để chuyển đổi tư duy, **không dùng lẫn matcher hoặc API của hai thư viện trong cùng một expectation**.

## 1. Mô hình record–replay–verify

EasyMock có hai trạng thái sử dụng quan trọng. Khi mới tạo, mock ở chế độ **record**: lời gọi vào mock dùng để **khai báo kỳ vọng**, không phải thực hiện nghiệp vụ. Sau `replay(mock)`, chính những lời gọi tương ứng từ SUT mới được so khớp với kỳ vọng đã khai báo.

~~~mermaid
flowchart LR
    A["createMock(...)"] --> B["Record: khai báo lời gọi<br/>+ return/throw/count"]
    B --> C["replay(mock)"]
    C --> D["Act: SUT thật gọi mock"]
    D --> E["Assert kết quả / exception"]
    E --> F["verify(mock)"]
    F --> G["Đối chiếu kỳ vọng<br/>đã được đáp ứng"]
~~~

Ví dụ nhỏ:

~~~java
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;

interface StockReader {
    int availableUnits(String sku);
}

StockReader stock = createMock(StockReader.class);

// RECORD: chưa phải lời gọi thực từ SUT.
expect(stock.availableUnits("SKU-7"))
    .andReturn(8)
    .once();

// REPLAY: chuyển mock sang chế độ nhận lời gọi thực.
replay(stock);

// ACT + ASSERT:
assertEquals(8, stock.availableUnits("SKU-7"));

// VERIFY: xác nhận kỳ vọng một lần gọi đã được đáp ứng.
verify(stock);
~~~

Đoạn trên chỉ minh họa cú pháp mock. Trong unit test thực tế, **không nên chỉ gọi trực tiếp mock để kiểm tra giá trị do chính test đặt ra**. Hãy inject `stock` vào một service thật, gọi service, assert kết quả nghiệp vụ rồi verify mock.

### So sánh nhanh với Mockito

| Mục đích | EasyMock | Mockito |
| --- | --- | --- |
| Tạo mock | `EasyMock.createMock(Port.class)` | `Mockito.mock(Port.class)` |
| Stub method trả giá trị | `expect(mock.read()).andReturn(value)` | `when(mock.read()).thenReturn(value)` |
| Stub method trả exception | `expect(mock.read()).andThrow(error)` | `when(mock.read()).thenThrow(error)` |
| Stub method `void` ném lỗi | `mock.write(); expectLastCall().andThrow(error)` | `doThrow(error).when(mock).write()` |
| Chỉ định số lần gọi | `expect(...).andReturn(x).times(2)` hoặc `expectLastCall().times(2)` | `verify(mock, times(2)).method(...)` |
| Chuyển sang chạy thật | `replay(mock)` | Không có pha `replay` riêng. |
| Kiểm tra kỳ vọng còn thiếu | `verify(mock)` | `verify(mock).method(...)` tường minh. |

**Không sao chép máy móc cú pháp:** Trong EasyMock, kỳ vọng số lần gọi thường được ghi **trước khi SUT chạy**. Trong Mockito, ta thường stub trước và verify **sau khi SUT chạy**. Sự khác biệt này giải thích vì sao một EasyMock test có thể fail do **lời gọi chưa được thực hiện** dù đã có assertion đúng.

## 2. Phân biệt method trả giá trị với method `void`

Java không cho phép dùng một biểu thức trả về `void` làm tham số của `expect(...)`. EasyMock vì vậy có hai lối khai báo.

### Method có return value

~~~java
interface InventoryPort {
    boolean available(String sku, int quantity);
}

InventoryPort inventory = createMock(InventoryPort.class);

expect(inventory.available("SKU-7", 2))
    .andReturn(true)
    .once();
~~~

`expect(...)` nhận **biểu thức lời gọi** có giá trị trả về, còn `andReturn(...)` mô tả kết quả EasyMock sẽ cấp ở pha replay.

### Method `void`

~~~java
interface OrderWriter {
    void save(String orderId);
}

OrderWriter writer = createMock(OrderWriter.class);

// RECORD: gọi method void để chỉ định invocation cần chờ.
writer.save("ORD-17");
expectLastCall().once();
~~~

`expectLastCall()` gắn cấu hình với **lời gọi mock gần nhất đã được record**, ở đây là `writer.save("ORD-17")`.

Không thể viết:

~~~java
// KHÔNG BIÊN DỊCH: save(...) trả void.
// expect(writer.save("ORD-17")).andReturn(...);
~~~

Trong EasyMock, việc **ghi nhận lời gọi void trong record** không thực thi thân method của adapter thật. Lời gọi sẽ được so khớp khi test chuyển mock sang replay và SUT gọi `save(...)`.

### Không nên ghi nhiều lời gọi rồi mới dùng `expectLastCall()`

~~~java
writer.save("ORD-17");
expectLastCall().once();

writer.save("ORD-18");
expectLastCall().once();
~~~

Cấu trúc trên rõ ràng: mỗi cấu hình áp dụng cho **đúng lần gọi vừa record**. Nếu ghi hai method liền nhau rồi gọi `expectLastCall().andThrow(...)`, rất dễ gắn ngoại lệ nhầm phương thức.

## 3. Mô hình nghiệp vụ dùng xuyên suốt: thanh toán đơn hàng

Một quy trình đặt hàng đơn giản có ba cổng phụ thuộc ngoài:

- `StockPort`: kiểm tra còn hàng.
- `PaymentPort`: thực hiện thu tiền; có thể trả `false` khi bị từ chối hoặc ném lỗi **tạm không khả dụng**.
- `OrderStore`: ghi đơn thành công bằng method `void`.
- `ConfirmationSender`: gửi xác nhận bằng method `void`.

Định nghĩa Java 17:

~~~java
record CheckoutCommand(
    String orderId,
    String sku,
    int quantity,
    long totalMinorUnits
) {}

record StoredOrder(
    String orderId,
    String sku,
    int quantity,
    long totalMinorUnits
) {}

enum CheckoutStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    PAYMENT_DECLINED,
    RETRY_REQUIRED
}

record CheckoutResult(
    String orderId,
    CheckoutStatus status
) {}

interface StockPort {
    boolean available(String sku, int quantity);
}

interface PaymentPort {
    boolean charge(String orderId, long totalMinorUnits)
        throws PaymentUnavailableException;
}

interface OrderStore {
    void save(StoredOrder order);
}

interface ConfirmationSender {
    void sendConfirmation(String orderId);
}

final class PaymentUnavailableException extends Exception {
    PaymentUnavailableException(String message) {
        super(message);
    }
}

final class StorageUnavailableException extends RuntimeException {
    StorageUnavailableException(String message) {
        super(message);
    }
}

final class NotificationUnavailableException
        extends RuntimeException {
    NotificationUnavailableException(String message) {
        super(message);
    }
}
~~~

Ở đây `PaymentUnavailableException` là **checked exception** vì kế thừa `Exception` trực tiếp. Chữ ký `PaymentPort.charge(...)` khai báo `throws PaymentUnavailableException`, cho phép cả triển khai thật và test mô tả tình huống lỗi hợp lệ ở biên này.

Các exception `StorageUnavailableException` và `NotificationUnavailableException` là **unchecked exception**, phù hợp để minh họa `void` có thể ném lỗi ngay cả khi chữ ký không khai báo `throws`.

## 4. SUT thật: quyết định nhánh và thứ tự tác động

Service kiểm tra input, hỏi kho, thu tiền, lưu đơn rồi mới gửi xác nhận.

~~~java
import java.util.Objects;

final class CheckoutService {
    private final StockPort stock;
    private final PaymentPort payment;
    private final OrderStore orders;
    private final ConfirmationSender notifications;

    CheckoutService(
            StockPort stock,
            PaymentPort payment,
            OrderStore orders,
            ConfirmationSender notifications) {
        this.stock = Objects.requireNonNull(stock);
        this.payment = Objects.requireNonNull(payment);
        this.orders = Objects.requireNonNull(orders);
        this.notifications = Objects.requireNonNull(notifications);
    }

    CheckoutResult checkout(CheckoutCommand command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0
                || command.totalMinorUnits() <= 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }

        if (!stock.available(
                command.sku(), command.quantity())) {
            return new CheckoutResult(
                command.orderId(), CheckoutStatus.OUT_OF_STOCK
            );
        }

        boolean charged;
        try {
            charged = payment.charge(
                command.orderId(), command.totalMinorUnits()
            );
        } catch (PaymentUnavailableException failure) {
            return new CheckoutResult(
                command.orderId(), CheckoutStatus.RETRY_REQUIRED
            );
        }

        if (!charged) {
            return new CheckoutResult(
                command.orderId(), CheckoutStatus.PAYMENT_DECLINED
            );
        }

        orders.save(new StoredOrder(
            command.orderId(),
            command.sku(),
            command.quantity(),
            command.totalMinorUnits()
        ));

        notifications.sendConfirmation(command.orderId());

        return new CheckoutResult(
            command.orderId(), CheckoutStatus.CONFIRMED
        );
    }
}
~~~

Luồng xử lý:

~~~mermaid
flowchart TD
    A["checkout(command)"] --> B{"Input hợp lệ?"}
    B -->|Không| X["IllegalArgumentException"]
    B -->|Có| C{"stock.available?"}
    C -->|Không| D["OUT_OF_STOCK<br/>không charge/save/send"]
    C -->|Có| E{"payment.charge?"}
    E -->|Checked exception| F["RETRY_REQUIRED<br/>không save/send"]
    E -->|false| G["PAYMENT_DECLINED<br/>không save/send"]
    E -->|true| H["orders.save (void)"]
    H -->|Exception| I["Lan truyền lỗi<br/>không send"]
    H -->|Thành công| J["notifications.sendConfirmation (void)"]
    J -->|Exception| K["Lan truyền lỗi<br/>save đã được yêu cầu"]
    J -->|Thành công| L["CONFIRMED"]
~~~

**Hợp đồng bảo vệ:** Khi kho thiếu hoặc thanh toán bị từ chối/lỗi, không được lưu đơn và không gửi xác nhận. Khi lưu thất bại, không được gửi xác nhận. Nhưng nếu gửi xác nhận thất bại **sau khi đã gọi lưu**, test không thể nói “chưa lưu”.

Tách I/O thành interface cho phép unit test chạy `CheckoutService` thật mà không kết nối thanh toán, database hoặc email thật.

## 5. Bộ fixture JUnit Jupiter thuần EasyMock

Không cần `MockitoExtension` để dùng EasyMock. Trong mỗi test, ta tạo **mock mới**, record kỳ vọng, replay, gọi SUT rồi verify.

~~~java
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutServiceEasyMockTest {
    private StockPort stock;
    private PaymentPort payment;
    private OrderStore orders;
    private ConfirmationSender notifications;
    private CheckoutService service;

    @BeforeEach
    void setUp() {
        stock = createMock(StockPort.class);
        payment = createMock(PaymentPort.class);
        orders = createMock(OrderStore.class);
        notifications = createMock(ConfirmationSender.class);

        service = new CheckoutService(
            stock, payment, orders, notifications
        );
    }

    private CheckoutCommand command() {
        return new CheckoutCommand(
            "ORD-17", "SKU-7", 2, 100_000L
        );
    }

    private StoredOrder storedOrder() {
        return new StoredOrder(
            "ORD-17", "SKU-7", 2, 100_000L
        );
    }

    private void replayAll() {
        replay(stock, payment, orders, notifications);
    }

    private void verifyAll() {
        verify(stock, payment, orders, notifications);
    }

    // Các method @Test ở các mục tiếp theo thuộc class này.
}
~~~

Mỗi test mới có các mock và SUT riêng. `replayAll()` chỉ là helper nhỏ gọi EasyMock `replay(...)` cho đủ bốn mock; `verifyAll()` tương tự cho `verify(...)`. Tránh đặt sẵn mọi expectation vào `@BeforeEach` vì các nhánh thất bại không gọi đến một số cổng.

**Lưu ý về cú pháp Java:** các đoạn `@Test` ở mục 6–11 là những method **thêm vào class `CheckoutServiceEasyMockTest` ở trên**, dùng các field và helper đã khai báo. Chúng không phải các file Java độc lập.

## 6. Kịch bản thành công: method trả giá trị và hai method `void`

Ta cần kho trả `true`, thanh toán trả `true`, lệnh lưu xảy ra một lần và lệnh gửi xác nhận xảy ra một lần.

~~~java
@Test
void thanhCongThiLuuVaGuiMoiThuMotLan()
        throws PaymentUnavailableException {
    // RECORD: method có return value.
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .once();

    expect(payment.charge("ORD-17", 100_000L))
        .andReturn(true)
        .once();

    // RECORD: method void. Gọi method rồi expectLastCall.
    orders.save(storedOrder());
    expectLastCall().once();

    notifications.sendConfirmation("ORD-17");
    expectLastCall().once();

    // REPLAY: chuyển tất cả mock sang chế độ so khớp.
    replayAll();

    // ACT: gọi đúng SUT thật.
    CheckoutResult actual = service.checkout(command());

    // ASSERT: bảo vệ kết quả nghiệp vụ.
    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.CONFIRMED),
        actual
    );

    // VERIFY: đủ số lần gọi đã khai báo.
    verifyAll();
}
~~~

Vì `StoredOrder` là Java `record` có `equals` theo giá trị, expectation `orders.save(storedOrder())` có thể khớp một object `StoredOrder` khác instance do service tạo, miễn các trường có giá trị bằng nhau.

### Vì sao `expectLastCall().once()` nằm sau method `void`?

`orders.save(storedOrder())` ở pha **record** giúp EasyMock biết **chính method void nào** sẽ được gọi với **đối số nào**. `expectLastCall().once()` đặt số lần gọi cho kỳ vọng ấy. Nếu service không gọi lưu, `verifyAll()` sẽ phát hiện kỳ vọng chưa được đáp ứng. Nếu service gọi lưu thêm một lần ngoài số lần cho phép, mock thông thường có thể báo lỗi ngay khi lời gọi dư xảy ra trong pha replay.

**Đừng nhầm:** `orders.save(...)` trong record chưa ghi database; nó chỉ ghi một kỳ vọng. Lời gọi thực từ `CheckoutService` trong replay cũng đi vào **mock**, không vào adapter database thật.

## 7. Khai báo ngoại lệ cho method **có giá trị trả về**

Để mô phỏng cổng thanh toán tạm không khả dụng, dùng `expect(...).andThrow(exception)`:

~~~java
@Test
void thanhToanBaoLoiThiTraRetryVaKhongLuuKhongGui()
        throws PaymentUnavailableException {
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .once();

    expect(payment.charge("ORD-17", 100_000L))
        .andThrow(
            new PaymentUnavailableException("Gateway timeout")
        )
        .once();

    // Không record orders.save hoặc notifications.sendConfirmation:
    // hợp đồng nhánh này tuyệt đối không cho phép chúng được gọi.
    replayAll();

    CheckoutResult actual = service.checkout(command());

    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.RETRY_REQUIRED),
        actual
    );
    verifyAll();
}
~~~

Điểm cần hiểu:

1. `PaymentPort.charge(...)` có return type `boolean`; khi gặp exception, không có kết quả boolean nào được trả về.
2. Exception được cấu hình **ở pha record**, chỉ thật sự được ném khi SUT gọi đúng method/arguments trong pha replay.
3. Service bắt `PaymentUnavailableException` và trả `RETRY_REQUIRED`, vì thế test **assert kết quả**, không dùng `assertThrows` đối với chính service.
4. Không có expectation dành cho `orders` và `notifications`. Với **mock thường**, một lời gọi không được phép tới hai cổng này là **unexpected invocation**, làm bài test thất bại.

### Checked exception phải phù hợp chữ ký method

Ở ví dụ, `PaymentUnavailableException` kế thừa `Exception` và `charge(...)` khai báo `throws PaymentUnavailableException`. Khi viết integration/adapter test thực tế, hãy giữ kiểu checked exception đúng với interface.

Không cố dùng một checked exception tùy ý trên method không khai báo nó. EasyMock áp dụng quy tắc tính hợp lệ của checked exception cho method bị mock; một exception không hợp lệ với chữ ký có thể bị từ chối khi thiết lập expectation. Với lỗi không kiểm tra (*unchecked*), các loại `RuntimeException` và `Error` không cần khai báo `throws` trong chữ ký Java.

### Lời gọi void cũng có thể ném checked exception

Nếu chữ ký như sau:

~~~java
interface RemoteAuditPort {
    void append(String event) throws java.io.IOException;
}
~~~

thì exception checked tương ứng phải được xử lý ở nơi gọi. Cú pháp `expectLastCall().andThrow(new IOException(...))` sẽ được minh họa cùng một SUT thật ở mục 9.

## 8. Khai báo ngoại lệ cho method `void`

Với method `void`, **không dùng `expect(voidMethod())`**, mà gọi method trong record rồi gắn `andThrow(...)` bằng `expectLastCall()`.

~~~java
@Test
void luuNemLoiThiKhongGuiXacNhan()
        throws PaymentUnavailableException {
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .once();
    expect(payment.charge("ORD-17", 100_000L))
        .andReturn(true)
        .once();

    // Method void được gọi trong RECORD.
    orders.save(storedOrder());

    // Khi lời gọi này diễn ra trong REPLAY, ném exception.
    expectLastCall()
        .andThrow(new StorageUnavailableException("Database down"))
        .once();

    // Không record notifications.sendConfirmation(...).
    replayAll();

    StorageUnavailableException thrown = assertThrows(
        StorageUnavailableException.class,
        () -> service.checkout(command())
    );

    assertEquals("Database down", thrown.getMessage());
    verifyAll();
}
~~~

Kết quả mong đợi:

- `orders.save(...)` đã được **gọi một lần** trong quá trình service xử lý, và mock ném exception.
- Vì lệnh gửi đặt sau lệnh lưu, `notifications.sendConfirmation(...)` **không được gọi**.
- `verifyAll()` kiểm tra đủ kỳ vọng đã record; một lời gọi notification ngoài dự kiến sẽ bị EasyMock mock thường từ chối khi replay.

**Không nên kết luận “không có bản ghi trong database” chỉ từ bài test này.** Mock không chạy transaction, commit/rollback hoặc network. Một repository thật có thể gặp lỗi sau khi server đã xử lý yêu cầu. Khi cần bằng chứng rollback, hãy viết integration test ở ranh giới database.

### Khi gửi thông báo `void` ném lỗi

Nếu service đã lưu rồi mới gửi, lỗi ở sender **không hoàn tác** kỳ vọng đã gọi lưu:

~~~java
@Test
void guiXacNhanNemLoiThiKhongTraConfirmed()
        throws PaymentUnavailableException {
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .once();
    expect(payment.charge("ORD-17", 100_000L))
        .andReturn(true)
        .once();

    orders.save(storedOrder());
    expectLastCall().once();

    notifications.sendConfirmation("ORD-17");
    expectLastCall()
        .andThrow(new NotificationUnavailableException("Mail down"))
        .once();

    replayAll();

    NotificationUnavailableException thrown = assertThrows(
        NotificationUnavailableException.class,
        () -> service.checkout(command())
    );

    assertEquals("Mail down", thrown.getMessage());
    verifyAll();
}
~~~

Test này bảo vệ việc lỗi được lan ra đúng nhánh, nhưng không chứng minh hệ thống đã có retry/outbox. Nếu quy tắc nghiệp vụ yêu cầu thông báo *eventually delivered*, phải thiết kế và test **cơ chế đảm bảo giao nhận** riêng thay vì chỉ mock method void rồi assert một exception.

## 9. Ví dụ riêng: checked exception ở method `void`

Một ngoại lệ checked thường xuất hiện ở cổng file, socket hoặc một thư viện I/O. Để tránh biến bài test thành việc tự kiểm tra chính mock, ta tạo SUT thật:

~~~java
import java.io.IOException;
import java.util.Objects;

interface RemoteAuditPort {
    void append(String event) throws IOException;
}

final class AuditService {
    private final RemoteAuditPort audit;

    AuditService(RemoteAuditPort audit) {
        this.audit = Objects.requireNonNull(audit);
    }

    boolean recordEvent(String event) {
        try {
            audit.append(event);
            return true;
        } catch (IOException failure) {
            return false;
        }
    }
}
~~~

Bài test EasyMock + JUnit Jupiter:

~~~java
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;
import static org.junit.jupiter.api.Assertions.assertFalse;

import java.io.IOException;
import org.junit.jupiter.api.Test;

class AuditServiceEasyMockTest {
    @Test
    void ghiAuditLoiIoThiTraFalse() throws IOException {
        RemoteAuditPort remote = createMock(RemoteAuditPort.class);
        AuditService service = new AuditService(remote);

        // RECORD: void method có khai báo throws IOException.
        remote.append("ORDER-17:CONFIRMED");
        expectLastCall()
            .andThrow(new IOException("Disk is full"))
            .once();

        replay(remote);

        // ACT/ASSERT: gọi logic thật xử lý IOException.
        assertFalse(service.recordEvent("ORDER-17:CONFIRMED"));

        verify(remote);
    }
}
~~~

Ví dụ phân biệt rõ:

- `expectLastCall()` dùng cho method trả `void`.
- `andThrow(new IOException(...))` mô phỏng checked exception **được khai báo**.
- `assertFalse(...)` chứng minh `AuditService` áp dụng chính sách nghiệp vụ khi I/O lỗi.
- `verify(remote)` chứng minh đúng invocation đã xảy ra trong pha replay.

## 10. Số lần gọi: `once` và `times(n)`

Trong EasyMock, **cardinality là một phần của kỳ vọng ở pha record**. Nếu không ghi rõ số lần cho một expectation thông thường, cách dùng mặc định thường yêu cầu **một lần**; với bài kiểm thử nghiệp vụ, thêm `once()` có thể làm ý định rõ hơn.

### Một lần

~~~java
expect(stock.available("SKU-7", 2))
    .andReturn(true)
    .once();

orders.save(storedOrder());
expectLastCall().once();
~~~

### Chính xác nhiều lần

~~~java
expect(stock.available("SKU-7", 2))
    .andReturn(true)
    .times(2);

orders.save(storedOrder());
expectLastCall().times(2);
~~~

Hai dòng này nghĩa là **lời gọi khớp được phép/được yêu cầu chính xác hai lần**, không phải “tối đa hai lần”. Nếu chỉ một lần xảy ra, `verify(...)` có thể phát hiện thiếu; nếu thêm lần thứ ba, EasyMock mock thường có thể báo lỗi ngay khi gọi.

### Bài test hoàn chỉnh với hai lần checkout

Trong fixture `CheckoutServiceEasyMockTest` ở mục 5, SUT không giữ state, nên có thể gọi cùng một command hai lần để minh họa hợp đồng **hai tác động độc lập**:

~~~java
@Test
void haiYeuCauThanhCongThiMoiCongDuocGoiHaiLan()
        throws PaymentUnavailableException {
    expect(stock.available("SKU-7", 2))
        .andReturn(true)
        .times(2);

    expect(payment.charge("ORD-17", 100_000L))
        .andReturn(true)
        .times(2);

    orders.save(storedOrder());
    expectLastCall().times(2);

    notifications.sendConfirmation("ORD-17");
    expectLastCall().times(2);

    replayAll();

    CheckoutResult first = service.checkout(command());
    CheckoutResult second = service.checkout(command());

    CheckoutResult expected =
        new CheckoutResult("ORD-17", CheckoutStatus.CONFIRMED);

    assertEquals(expected, first);
    assertEquals(expected, second);

    verifyAll();
}
~~~

**Chú ý về nghiệp vụ:** Đây là ví dụ **đếm lời gọi**, không phải khuyến nghị charge cùng mã đơn hai lần trong hệ thống thanh toán thật. Trong production, thanh toán có thể yêu cầu **idempotency key** và không được tạo tác động trùng. Khi kiểm thử quy tắc “một đơn chỉ charge một lần”, hãy thiết kế service và expected interactions theo chính sách chống trùng, thay vì sao chép bài thử đếm gọi này vào code thật.

Đếm lời gọi chỉ có giá trị nếu số lần là **hợp đồng quan trọng**. Nếu service đổi từ một truy vấn batch sang hai truy vấn con mà kết quả nghiệp vụ không đổi, một test `times(2)` không có lý do nghiệp vụ có thể trở nên giòn.

## 11. Khoảng số lần: `times(min, max)`, `atLeastOnce`, `anyTimes`

EasyMock cho phép diễn đạt số lần gọi linh hoạt hơn khi yêu cầu không đòi chính xác một con số:

~~~java
import static org.easymock.EasyMock.createMock;
import static org.easymock.EasyMock.expect;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

interface MetricsPort {
    int sampleCount(String jobId);
}

MetricsPort metrics = createMock(MetricsPort.class);

// Một hoặc hai lời gọi đều chấp nhận.
expect(metrics.sampleCount("JOB-7"))
    .andReturn(10)
    .times(1, 2);

replay(metrics);

// SUT thật có thể gọi một hoặc hai lần theo contract.
// Sau khi SUT hoàn tất:
verify(metrics);
~~~

Các lựa chọn:

| API | Số lần khớp chấp nhận | Khi có ý nghĩa |
| --- | --- | --- |
| `once()` | Chính xác 1. | Một lệnh lưu/ghi/gửi có tính hợp đồng. |
| `times(2)` | Chính xác 2. | Có lý do nghiệp vụ cần hai lần. |
| `times(1, 3)` | Từ 1 đến 3, bao gồm hai đầu. | Có giới hạn dao động được hợp đồng chấp nhận. |
| `atLeastOnce()` | Từ 1 trở lên. | Bắt buộc có tương tác nhưng không quy định số tối đa. |
| `anyTimes()` | 0 hoặc nhiều lần. | Tương tác phụ được phép tùy ý, không phải tiêu chí thành công. |

Ví dụ với method `void`:

~~~java
interface AuditSink {
    void observe(String key);
}

AuditSink audit = createMock(AuditSink.class);

audit.observe("CHECKOUT");
expectLastCall().anyTimes();

replay(audit);

// SUT thật có thể không gọi, gọi một lần hoặc nhiều lần.
verify(audit);
~~~

**Phân biệt:** `anyTimes()` chỉ cho phép một invocation nếu nó xảy ra; **không chứng minh rằng invocation phải xảy ra**. Nếu yêu cầu “ít nhất phải ghi một audit event”, `atLeastOnce()` đúng hơn.

Tránh cấu hình `anyTimes()` cho cổng ghi tiền, gửi email hoặc cập nhật database chỉ để test bớt fail: như vậy có thể che lỗi phát tác động quá nhiều lần. Cũng không nên dùng khoảng `times(1, 100)` để che flakiness của code đa luồng; cần tìm nguyên nhân số lần không ổn định.

## 12. Khi không được gọi: kỳ vọng **không có** lời gọi

Một khác biệt đáng chú ý so với Mockito: EasyMock mock thường trong replay **không mặc định chấp nhận mọi tương tác không record**. Vì vậy, để kiểm tra “không lưu, không gửi” khi hết hàng, ta chỉ record hành vi **được phép** ở cổng tồn kho:

~~~java
@Test
void hetHangThiKhongChargeKhongSaveKhongSend() {
    expect(stock.available("SKU-7", 2))
        .andReturn(false)
        .once();

    // Không có expectation trên payment/orders/notifications.
    replayAll();

    CheckoutResult result = service.checkout(command());

    assertEquals(
        new CheckoutResult("ORD-17", CheckoutStatus.OUT_OF_STOCK),
        result
    );

    verifyAll();
}
~~~

Nếu SUT gọi `payment.charge(...)`, `orders.save(...)` hoặc `notifications.sendConfirmation(...)`, EasyMock **mock thường** có thể ném `AssertionError` do **unexpected invocation**. Test không cần phương thức `verify(mock, never())` như Mockito để diễn đạt cùng hợp đồng ở ví dụ này.

Điểm cần tránh: **không dùng `createNiceMock(...)` rồi suy ra việc thiếu expectation cũng cấm tương tác.** Nice mock cho phép những lời gọi không dự kiến và trả giá trị mặc định, nên phù hợp mục đích khác; nó có thể làm test “không được gọi” pass sai nếu không có kiểm chứng thích hợp.

### Input sai thì hoàn toàn không gọi cổng nào

~~~java
@Test
void inputSaiThiKhongGoiBatKyCongNgoaiNao() {
    replayAll();

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(
            new CheckoutCommand("ORD-17", "SKU-7", 0, 100_000L)
        )
    );

    verifyAll();
}
~~~

Bốn mock đều không có expectation. Với mock thường, mọi lời gọi ngoài dự kiến đều là lỗi, nên test kiểm soát được ranh giới.

**Không nhầm với việc chỉ gọi `verifyAll()` trước khi SUT chạy**: ở thời điểm đó không có lời gọi gì; bài test phải thực hiện bước Act trước khi xác minh.

## 13. `createMock`, `createStrictMock` và `createNiceMock`

EasyMock có các kiểu mock với mức độ nghiêm ngặt khác nhau:

| Kiểu | Lời gọi đã record | Lời gọi ngoài expectation | Thứ tự giữa các lời gọi |
| --- | --- | --- | --- |
| `createMock(Port.class)` (mock thường) | Phải đáp ứng các expectation bắt buộc và số lần gọi. | Thường là lỗi trong replay. | Không bắt buộc đúng thứ tự giữa các expectation thông thường. |
| `createStrictMock(Port.class)` | Phải đáp ứng expectation và số lần gọi. | Là lỗi. | **Thứ tự các lời gọi được kỳ vọng cũng có ý nghĩa.** |
| `createNiceMock(Port.class)` | Các expectation bắt buộc vẫn có thể được verify. | Cho phép lời gọi không dự kiến, trả default value. | Không ép thứ tự như strict mock. |

Ví dụ tạo strict mock cho một cổng có thứ tự giao thức:

~~~java
import static org.easymock.EasyMock.createStrictMock;
import static org.easymock.EasyMock.expectLastCall;
import static org.easymock.EasyMock.replay;
import static org.easymock.EasyMock.verify;

interface TransactionPort {
    void begin();
    void commit();
}

TransactionPort transaction =
    createStrictMock(TransactionPort.class);

transaction.begin();
expectLastCall().once();

transaction.commit();
expectLastCall().once();

replay(transaction);

// Khi SUT thật gọi transaction.begin() rồi commit():
verify(transaction);
~~~

`createStrictMock(...)` có ý nghĩa nếu **thứ tự bắt đầu rồi commit** là một phần của giao thức. Đừng ép thứ tự kiểm tra kho, ghi metrics hay log nếu yêu cầu nghiệp vụ không quan tâm thứ tự. Khi nhiều mock phối hợp, cần xem liệu **thứ tự xuyên qua các mock** có thật sự là hợp đồng hay chỉ là chi tiết triển khai; strict mock riêng lẻ không phải lựa chọn mặc định để kiểm thử toàn bộ workflow.

### Vì sao `createNiceMock(...)` nguy hiểm cho negative path?

~~~java
import static org.easymock.EasyMock.createNiceMock;

ConfirmationSender sender =
    createNiceMock(ConfirmationSender.class);

// Nếu không record sendConfirmation(...),
// một lời gọi gửi ngoài dự kiến có thể được "nuốt".
~~~

Nếu mục tiêu là “payment declined → tuyệt đối không gửi xác nhận”, hãy dùng **mock thường**, hoặc một cơ chế kiểm tra rõ ràng khác, thay vì nice mock chỉ để test không báo lỗi.

## 14. Matcher với EasyMock: đúng kiểu và đúng phạm vi

Khi đối số không thể biết trước chính xác hoặc chỉ một số trường quan trọng, EasyMock cung cấp matcher như `eq(...)`, `anyString()`, `anyInt()`, `anyObject(...)` và matcher tùy biến. Sử dụng matcher **của EasyMock** trong pha record; không trộn `org.mockito.ArgumentMatchers` vào kỳ vọng EasyMock.

Ví dụ:

~~~java
import static org.easymock.EasyMock.anyInt;
import static org.easymock.EasyMock.eq;
import static org.easymock.EasyMock.expect;

expect(stock.available(eq("SKU-7"), anyInt()))
    .andReturn(true)
    .once();
~~~

Ở đây EasyMock ghi một expectation có matcher, không gọi cổng tồn kho thật.

### Không trộn matcher và literal trong cùng lời gọi

~~~java
// Dễ sai quy tắc matcher:
// expect(stock.available("SKU-7", anyInt())).andReturn(true);

// Dùng matcher cho cả hai đối số:
expect(stock.available(eq("SKU-7"), anyInt()))
    .andReturn(true);
~~~

Khi đã dùng matcher, các đối số cùng lời gọi cần tuân thủ quy tắc matcher tương ứng của EasyMock. Điều này khác với Java so sánh object bình thường; literal `"SKU-7"` trong ví dụ đầu không phải matcher.

### Tránh matcher quá rộng che lỗi

~~~java
// Không nên dùng nếu hợp đồng bắt buộc đúng số lượng 2:
expect(stock.available(anyString(), anyInt()))
    .andReturn(true);
~~~

Nếu SUT vô tình gửi `quantity = 1` thay vì `2`, expectation quá rộng vẫn khớp. Khi đối số đã xác định, dùng giá trị cụ thể là lựa chọn rõ ràng hơn.

### Overload được Java chọn ở compile time

Nếu interface có cả `find(String)` và `find(UUID)`, matcher như `anyString()` giúp chọn overload `String`. Matcher generic không đủ cụ thể có thể dẫn tới ambiguous method call. EasyMock không thể “đoán” ý định của test khi mã Java không biên dịch.

## 15. Sai lầm phổ biến với exception, `void` và số lần gọi

| Dấu hiệu | Nguyên nhân có thể gặp | Cách sửa |
| --- | --- | --- |
| `expect(writer.save(...))` không biên dịch | `save` trả `void`. | Gọi `writer.save(...)` trong record rồi `expectLastCall()`. |
| Test gọi SUT nhưng mock báo đang ở record state | Quên `replay(...)`. | Replay **mọi mock** trước bước Act. |
| `Unexpected method call` | SUT gọi method/arguments không được record, hoặc số lần vượt mức. | Kiểm tra branch, argument, mock được inject và expectation. |
| `Verification failed` | Thiếu lời gọi bắt buộc hoặc chưa đạt số lần tối thiểu. | Kiểm tra kịch bản và `once()/times(...)`; không thêm call giả vào test để “đủ số”. |
| Checked exception không hợp lệ | `andThrow(...)` dùng exception không được chữ ký method cho phép. | Dùng exception phù hợp `throws` hoặc thiết kế lại contract. |
| `expectLastCall()` gắn vào method sai | Gọi nhiều method record trước khi cấu hình lời gọi cuối. | Đặt `expectLastCall()` ngay sau method `void` cần chỉnh. |
| `assertThrows(...)` không thấy exception | SUT đã bắt exception và đổi thành status. | Assert output theo hợp đồng của SUT; đừng mong exception lan ra. |
| Test “không gửi” xanh dù có gửi | Dùng nice mock nuốt invocation không record. | Dùng mock thường cho cổng bị cấm gọi. |
| Test chỉ kiểm tra giá trị trực tiếp từ mock | Không chạy logic thật của SUT. | Tạo SUT bằng chính mock, gọi SUT và assert kết quả. |
| Test fail do thứ tự không liên quan | Lạm dụng `createStrictMock`. | Dùng mock thường, chỉ kiểm tra thứ tự khi nghiệp vụ đòi hỏi. |
| Test vỡ khi đổi số truy vấn nội bộ | Ràng buộc `times(n)` cho chi tiết triển khai. | Assert output, chỉ giữ count có nghĩa nghiệp vụ. |
| Test pass nhưng adapter database/email thật lỗi | I/O bị thay bằng mock. | Bổ sung integration/contract test đúng ranh giới. |

Đừng “sửa” một test thất bại bằng cách chuyển toàn bộ mock sang `createNiceMock(...)` hoặc dùng `anyTimes()` ở mọi method. Cách đó có thể che cả **lỗi nghiệp vụ thật** lẫn cấu hình test sai.

## 16. Các cấp độ số lần gọi và mức độ mong muốn kiểm chứng

Cùng một service có thể có nhiều hợp đồng khác nhau về số lần:

| Bất biến nghiệp vụ | Cách diễn đạt EasyMock | Lý do |
| --- | --- | --- |
| Mỗi đơn thành công phải ghi đúng một lần | `orders.save(order); expectLastCall().once()` | Ghi trùng có thể tạo dữ liệu trùng. |
| Payment chưa thành công tuyệt đối không gửi xác nhận | Không record sender call, dùng mock thường. | Bất kỳ lời gọi gửi nào đều bị cấm. |
| Chỉ cho phép tối đa ba lần thử lại | `expect(port.send(...)).andReturn(...).times(1, 3)` trong mô hình phù hợp. | Cần cả giới hạn số lần và kết quả. |
| Metrics có thể được cập nhật tùy số lần | `expectLastCall().anyTimes()` nếu đó là giao thức mong muốn. | Không nên khóa test vào metrics nội bộ. |
| Phải có ít nhất một audit event | `expectLastCall().atLeastOnce()` | Có tương tác là yêu cầu, không cố định số tối đa. |
| Request bắt buộc đi qua validation trước I/O | Mock thường không có expectation cho I/O khi input sai. | Không có tương tác nào được phép. |

Nếu yêu cầu cần **chuỗi phản hồi khác nhau theo từng lần gọi**, ví dụ timeout lần 1 rồi thành công lần 2, hãy khai báo expectation rõ cho mỗi lần theo API EasyMock tương ứng và kiểm tra chính **chính sách retry**. Không dùng `times(2)` với một return value duy nhất nếu nghiệp vụ yêu cầu hai kết quả khác nhau.

Trong hệ thống async, số lần gọi có thể xảy ra sau khi bước Act trả về. EasyMock `verify(...)` không tự đợi tác vụ nền hoàn thành; phải **đợi future/latch/completion signal** thích hợp rồi mới verify. `Thread.sleep(...)` tùy ý không phải bằng chứng rằng tất cả invocation đã kết thúc.

## 17. Bài tập: viết lại một kịch bản thanh toán bằng EasyMock

Cho bốn cổng của `CheckoutService` đã định nghĩa ở mục 3. Hãy xây bộ test với các nhánh sau:

1. **Thành công:** kho còn hàng, payment trả `true`, lưu và gửi xác nhận **chính xác một lần**.
2. **Hết hàng:** kho trả `false`; payment, store và sender không được gọi.
3. **Từ chối:** kho còn hàng, payment trả `false`; store và sender không được gọi.
4. **Gateway timeout:** `PaymentPort.charge(...)` ném `PaymentUnavailableException`; service trả `RETRY_REQUIRED`, không lưu/gửi.
5. **Lưu lỗi:** `OrderStore.save(...)` (void) ném `StorageUnavailableException`; service lan lỗi, không gửi.
6. **Sender lỗi:** lệnh lưu được gọi rồi sender (void) ném `NotificationUnavailableException`; test không được kết luận “chưa lưu”.
7. **Hai lần gọi:** dùng `times(2)` cho một kịch bản hai lần thực thi để hiểu semantics; giải thích vì sao không nên áp dụng nguyên xi cho charge tiền thật.
8. **Tự sửa test:** chuyển `ConfirmationSender` thành nice mock trong nhánh từ chối; mô tả rủi ro test có thể bỏ lọt lời gọi gửi ngoài dự kiến.
9. **Đối chiếu Mockito:** viết lại một test với `when–thenReturn`, `doThrow(...).when(...)` và `verify(..., times(1))`; chỉ ra đâu là phần record/replay/verify tương ứng.

### Khung bài làm cho method `void` ném lỗi

~~~java
OrderStore orders = createMock(OrderStore.class);

StoredOrder expected = new StoredOrder(
    "ORD-17", "SKU-7", 2, 100_000L
);

// RECORD:
orders.save(expected);
expectLastCall()
    .andThrow(new StorageUnavailableException("Write failed"))
    .once();

// Bổ sung kỳ vọng trên stock/payment trước khi replay.
// REPLAY tất cả mock.
// ACT bằng CheckoutService thật.
// ASSERT exception lan ra và không gọi ConfirmationSender.
// VERIFY tất cả mock.
~~~

### Tự kiểm tra tư duy

- Nếu quên `replay(orders)`, lỗi xảy ra ở giai đoạn nào?
- Nếu SUT gọi `orders.save(...)` hai lần khi kỳ vọng `once()`, bài test bị phát hiện lúc replay hay lúc verify?
- Nếu SUT **không gọi** `orders.save(...)` lần nào, cơ chế nào phát hiện expectation còn thiếu?
- Vì sao `expectLastCall().andThrow(...)` mới dùng được cho `void`, còn `expect(voidMethod())` không thể biên dịch?
- Khi dùng `createNiceMock(...)`, “không khai báo expectation” có còn đủ để chứng minh không gửi email không?
- Nếu service bắt một checked exception rồi trả `RETRY_REQUIRED`, test nên `assertThrows` hay `assertEquals(status)`?

Các câu hỏi này quan trọng hơn việc nhớ cú pháp máy móc: chúng buộc người học xác định **lời gọi nào là hợp đồng**, **lúc nào exception phải xuất hiện** và **số lần gọi nào là cần thiết**.

## 18. Checklist trước khi hoàn tất một EasyMock test

- **SUT:** Có chạy service thật với đúng mock được inject qua constructor?
- **Record:** Mọi lời gọi được phép/cần thiết đã được khai báo **trước** `replay`?
- **Return:** Method có return value đã dùng `expect(...).andReturn(...)` hoặc `andThrow(...)` đúng kiểu?
- **Void:** Method `void` được record bằng lời gọi trực tiếp rồi `expectLastCall()`?
- **Exception:** Checked exception có hợp lệ với `throws` của method? SUT bắt hay lan lỗi?
- **Count:** `once/times/min-max/atLeastOnce/anyTimes` có phản ánh hợp đồng, không che bug?
- **Replay:** Đã replay **tất cả mock** trước bước Act?
- **Assert:** Có kiểm tra kết quả/exception nghiệp vụ mà caller quan sát được?
- **Verify:** Đã verify tất cả mock sau khi workflow hoàn tất?
- **Negative path:** Không có expectation cho cổng bị cấm gọi và dùng mock thường, không nice mock?
- **Strictness:** Có tránh ép thứ tự khi thứ tự không phải hợp đồng?
- **Matcher:** Có dùng matcher của EasyMock đúng ngữ cảnh và đúng kiểu?
- **Isolation:** Mỗi test có fixture mới, không chia sẻ lịch sử invocation hoặc dữ liệu mutable?
- **Async:** Nếu có worker/future, đã đợi completion signal chứ không dùng `Thread.sleep` tùy ý?
- **Boundary:** Có hiểu EasyMock chỉ kiểm tra lời gọi Java, không chứng minh transaction, HTTP protocol hoặc delivery thật?
- **Maintainability:** Test ưu tiên kết quả nghiệp vụ và tác động quan trọng, không khóa mọi chi tiết triển khai?

**Tài liệu tham khảo:** [EasyMock User Guide](https://easymock.org/user-guide.html), [EasyMock API Documentation](https://easymock.org/api/), [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/) và [Mockito Javadoc](https://javadoc.io/doc/org.mockito/mockito-core/latest/org/mockito/Mockito.html). Đối chiếu API với phiên bản EasyMock/JUnit/Mockito thực tế của dự án; không chuyển lời gọi giữa các thư viện bằng cách thay mỗi import.

**Ghi nhớ:** EasyMock dùng chu trình **record → replay → verify**. Với method có return value, khai báo `expect(methodCall).andReturn(...)` hoặc `andThrow(...)`; với method **`void`**, gọi method ở pha record rồi dùng `expectLastCall().once()` hoặc `andThrow(...)`. Các ràng buộc `once()`, `times(n)`, `atLeastOnce()` và `anyTimes()` phải dựa trên **hợp đồng nghiệp vụ**, không phải số lần tình cờ trong implementation. Hãy giữ SUT thật, dùng mock thường để phát hiện tương tác bị cấm và kiểm tra kết quả trước khi verify; như vậy unit test Java đáng tin và ít vỡ khi refactor.

