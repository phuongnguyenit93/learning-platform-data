# Runtime exception và nhánh xử lý lỗi nghiệp vụ

## 1. Vì sao cần chủ động kiểm thử ngoại lệ?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, ta sử dụng test double và Mockito để cô lập các phụ thuộc khi viết unit test Java. Ở chương **Ngoại lệ và phương thức void**, ngoài việc kiểm thử kết quả thành công, ta cần trả lời một câu hỏi quan trọng: **khi một phụ thuộc ném runtime exception, dịch vụ phải xử lý ra sao và tuyệt đối không được làm gì?**

Ví dụ, dịch vụ xử lý thanh toán có thể gặp ít nhất ba tình huống khác nhau:

- **Thanh toán bị từ chối:** cổng thanh toán có phản hồi hợp lệ nhưng kết quả nghiệp vụ là `DECLINED`. Dịch vụ có thể công bố một `PaymentDeclinedException`, không gửi biên nhận.
- **Cổng thanh toán timeout:** dịch vụ chưa biết giao dịch có hoàn tất hay không. Nó có thể ghi nhận yêu cầu đối soát/thử lại và trả trạng thái `RETRY_REQUIRED` theo một hợp đồng đã định.
- **Hệ thống gửi biên nhận lỗi:** tiền có thể đã được chấp nhận, nhưng việc gửi thông báo thất bại. Lỗi này không đồng nghĩa thanh toán thất bại và cần một chính sách xử lý riêng.

Unit test có mock giúp **tạo chính xác từng điều kiện lỗi** và quan sát nhánh xử lý của dịch vụ, không phải kết nối tới ngân hàng hoặc máy chủ email thật. Mockito cung cấp `thenThrow(...)` cho lời gọi trả giá trị và `doThrow(...)` cho phương thức `void`; JUnit Jupiter có `assertThrows(...)` để kiểm tra ngoại lệ đến được người gọi. Với các nhánh lỗi, `verify(...)` và `verifyNoInteractions(...)` giúp bảo vệ những tác dụng phụ quan trọng.

Sau bài học, bạn sẽ có thể:

1. Phân biệt **runtime exception phát sinh từ phụ thuộc** và **exception nghiệp vụ do dịch vụ quyết định ném ra**.
2. Dùng `when(...).thenThrow(...)` để mô phỏng lỗi từ phương thức trả giá trị.
3. Dùng `doThrow(...).when(mock).voidMethod(...)` để mô phỏng lỗi từ phương thức `void`.
4. Viết test `assertThrows` cho lỗi phải được truyền ra ngoài và assertion kết quả cho lỗi được dịch vụ xử lý.
5. Xác minh không gửi thông báo, không ghi dữ liệu hoặc không thu tiền khi nhánh lỗi cấm những hành động đó.
6. Tránh biến một test thành bản sao các bước triển khai nội bộ khiến nó dễ vỡ khi refactor.

> **Phạm vi:** ví dụ sử dụng Java 17+, JUnit Jupiter và Mockito. Quy tắc retry, bù trừ và đối soát ở đây được đơn giản hóa để tập trung vào kiểm thử; chúng không phải cách triển khai đầy đủ một hệ thống thanh toán production.

## 2. Nhận diện lỗi nghiệp vụ, lỗi kỹ thuật và ngoại lệ trong Java

Java phân biệt **checked exception** và **unchecked exception**. `RuntimeException` và các lớp con là **unchecked**: phương thức không bắt buộc khai báo `throws` và caller không bắt buộc `catch` khi biên dịch. Các lớp như `IOException` là **checked exception** (trừ những ngoại lệ thuộc nhánh unchecked), nên chữ ký hoặc caller phải tuân theo quy tắc biên dịch của Java.

Tuy nhiên, **"runtime exception" không đồng nghĩa "lỗi lập trình" hoặc "lỗi kỹ thuật"**. Một hệ thống có thể dùng một lớp kế thừa `RuntimeException` để diễn đạt kết quả nghiệp vụ bị từ chối; việc dùng exception hay kiểu kết quả như `Result` tùy hợp đồng API.

| Tình huống | Mô hình trong ví dụ | Dịch vụ nên làm |
| --- | --- | --- |
| Đơn có số tiền không hợp lệ | `IllegalArgumentException`, do dịch vụ ném | Từ chối trước khi gọi phụ thuộc |
| Cổng thanh toán trả `DECLINED` | Giá trị trả về hợp lệ | Chuyển thành `PaymentDeclinedException` theo hợp đồng và không gửi biên nhận |
| Cổng thanh toán ném `PaymentTimeoutException` | Runtime exception từ dependency | Ghi yêu cầu đối soát/thử lại; trả `RETRY_REQUIRED` |
| Bộ gửi biên nhận ném `ReceiptSendException` | Runtime exception từ phương thức `void` | Truyền ngoại lệ ra ngoài theo hợp đồng demo; không coi là timeout của cổng |
| Bộ ghi nhận đối soát ném lỗi | Runtime exception từ phương thức `void` | Nếu không được bắt, tiếp tục truyền ra ngoài |

Điểm then chốt: **cách ứng xử với mỗi lỗi là một quyết định nghiệp vụ**, phải được ghi rõ trước khi viết `when` hoặc `verify`. Không nên bắt mọi `RuntimeException` rồi trả một trạng thái thành công giả chỉ để test dễ qua.

### Chuỗi hành vi mong đợi

~~~mermaid
flowchart TD
    A["process(order)"] --> V{"Đơn hợp lệ?"}
    V -->|Không| E["Ném IllegalArgumentException"]
    V -->|Có| P["PaymentPort.charge(...)"]
    P -->|APPROVED| R["ReceiptSender.sendReceipt(...)"]
    R -->|Thành công| S["Trả COMPLETE"]
    R -->|ReceiptSendException| X["Truyền lỗi gửi biên nhận"]
    P -->|DECLINED| D["Ném PaymentDeclinedException"]
    P -->|PaymentTimeoutException| L["RetryAudit.recordRetryRequired(...)"]
    L -->|Thành công| T["Trả RETRY_REQUIRED"]
    L -->|Ném lỗi| U["Truyền lỗi ghi nhận đối soát"]
~~~

Sơ đồ là **hợp đồng của ví dụ**, không phải một quy trình thanh toán có khả năng phục hồi đầy đủ. Khi timeout xảy ra, trạng thái giao dịch ngoài có thể chưa xác định; triển khai thật cần mã giao dịch duy nhất, idempotency và đối soát trước khi quyết định thu tiền lần nữa.

## 3. Ví dụ ứng dụng: PurchaseService và ba ranh giới phụ thuộc

Để giữ unit test tập trung vào logic điều phối, ta định nghĩa các cổng phụ thuộc nhỏ. `PaymentPort` trả về kết quả thanh toán hoặc có thể ném runtime exception. `ReceiptSender` và `RetryAudit` đều là các phương thức `void` có tác dụng phụ trong production.

~~~java
package example.purchase;

record PurchaseOrder(String id, long totalCents) {}

enum PaymentOutcome {
    APPROVED, DECLINED
}

enum ProcessStatus {
    COMPLETE, RETRY_REQUIRED
}

interface PaymentPort {
    PaymentOutcome charge(String orderId, long amountCents);
}

interface ReceiptSender {
    void sendReceipt(String orderId);
}

interface RetryAudit {
    void recordRetryRequired(String orderId, String reason);
}

final class PaymentTimeoutException extends RuntimeException {
    PaymentTimeoutException(String message) {
        super(message);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}

final class ReceiptSendException extends RuntimeException {
    ReceiptSendException(String message) {
        super(message);
    }
}
~~~

Dịch vụ cần phân biệt một timeout của **cổng thanh toán** với lỗi của bộ gửi biên nhận. Vì vậy, `try/catch` chỉ bao quanh lời gọi `payments.charge(...)`, thay vì bao quanh tất cả các tác dụng phụ:

~~~java
package example.purchase;

final class PurchaseService {
    private final PaymentPort payments;
    private final ReceiptSender receipts;
    private final RetryAudit audit;

    PurchaseService(
        PaymentPort payments,
        ReceiptSender receipts,
        RetryAudit audit
    ) {
        this.payments = payments;
        this.receipts = receipts;
        this.audit = audit;
    }

    ProcessStatus process(PurchaseOrder order) {
        if (order == null
                || order.id() == null
                || order.id().isBlank()
                || order.totalCents() <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        PaymentOutcome outcome;
        try {
            outcome = payments.charge(
                order.id(), order.totalCents()
            );
        } catch (PaymentTimeoutException ex) {
            audit.recordRetryRequired(order.id(), ex.getMessage());
            return ProcessStatus.RETRY_REQUIRED;
        }

        if (outcome == PaymentOutcome.DECLINED) {
            throw new PaymentDeclinedException(order.id());
        }
        if (outcome != PaymentOutcome.APPROVED) {
            throw new IllegalStateException("Unexpected payment result");
        }

        receipts.sendReceipt(order.id());
        return ProcessStatus.COMPLETE;
    }
}
~~~

Đọc `process(...)` từ góc độ hợp đồng:

- Dữ liệu không hợp lệ bị chặn **trước khi** gọi bất kỳ cổng ngoài nào.
- Nếu nhận `DECLINED`, dịch vụ ném ngoại lệ nghiệp vụ; đây **không phải exception do PaymentPort ném**.
- Chỉ `PaymentTimeoutException` từ `charge(...)` được chuyển thành yêu cầu ghi nhận đối soát và trạng thái `RETRY_REQUIRED`.
- `ReceiptSendException` phát sinh ở `sendReceipt(...)` nằm ngoài `try/catch`; nó được truyền lên người gọi.
- Lỗi tại `audit.recordRetryRequired(...)` cũng được truyền lên người gọi vì ví dụ chưa định nghĩa cơ chế phục hồi cho audit failure.

Trong unit test, ta không tạo adapter thanh toán thật, không gửi email và không ghi hệ thống audit thật. Ta sử dụng **đối tượng `PurchaseService` thật** cùng Mockito mock cho ba phụ thuộc. Như vậy, test chạy chính logic phân nhánh mà không phụ thuộc I/O.

## 4. Cấu hình môi trường kiểm thử ngắn gọn

Các test phía dưới dùng JUnit Jupiter (JUnit 5 hoặc nhánh tương thích với Java đang chạy) và Mockito cùng `mockito-junit-jupiter`. Nếu dự án dùng Spring Boot, các test dependency thường được quản lý qua `spring-boot-starter-test`. Trong dự án Java thuần cần khai báo test dependencies, test runner và JUnit Platform tương thích.

Ví dụ lớp test trong `src/test/java/example/purchase/PurchaseServiceTest.java`:

~~~java
package example.purchase;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PurchaseServiceTest {
    @Mock PaymentPort payments;
    @Mock ReceiptSender receipts;
    @Mock RetryAudit audit;

    private PurchaseService service;

    @BeforeEach
    void setUp() {
        service = new PurchaseService(payments, receipts, audit);
    }

    // Các phương thức @Test ở những mục dưới đặt tại đây.
}
~~~

`MockitoExtension` khởi tạo các trường `@Mock` cho mỗi test; `setUp()` dựng dịch vụ thật với đúng các mock đó. Có thể tự gọi `mock(PaymentPort.class)` và truyền qua constructor nếu không muốn sử dụng extension. **Không cần `@SpringBootTest`** để kiểm tra nhánh lỗi của lớp Java thuần.

## 5. Kiểm thử nhánh thành công trước khi thử lỗi

Hãy xác định một hành vi bình thường để đối chiếu. Khi cổng thanh toán trả `APPROVED`, dịch vụ phải trả `COMPLETE` và gửi đúng một yêu cầu biên nhận:

~~~java
@Test
void approvedPaymentSendsReceiptOnce() {
    PurchaseOrder order = new PurchaseOrder("ORD-1", 9_000L);
    when(payments.charge("ORD-1", 9_000L))
        .thenReturn(PaymentOutcome.APPROVED);

    ProcessStatus status = service.process(order);

    assertEquals(ProcessStatus.COMPLETE, status);
    verify(payments).charge("ORD-1", 9_000L);
    verify(receipts).sendReceipt("ORD-1");
    verifyNoInteractions(audit);
}
~~~

Ở test này:

- `when(...).thenReturn(...)` cung cấp phản hồi cố định; đó là **stubbing**, không phải assertion.
- `assertEquals(...)` kiểm tra kết quả công khai.
- `verify(receipts).sendReceipt(...)` mặc định xác minh đúng một lời gọi khớp. Đây là yêu cầu nghiệp vụ đáng kiểm tra vì không được gửi biên nhận nhiều lần cho một lần xử lý.
- `verifyNoInteractions(audit)` diễn đạt quy tắc: thanh toán thành công không cần ghi yêu cầu retry.

Không cần stub phương thức `void` `sendReceipt` để nó "chạy được" trên Mockito mock thông thường. Mặc định lời gọi `void` không tạo tác dụng phụ thật, nhưng vẫn được ghi nhận để verify.

## 6. Nhánh lỗi nghiệp vụ: phản hồi DECLINED và exception do dịch vụ ném

Cổng thanh toán có thể xử lý yêu cầu bình thường nhưng **từ chối thanh toán**. Trong hợp đồng ví dụ, PaymentPort trả `PaymentOutcome.DECLINED`; chính `PurchaseService` chuyển phản hồi đó thành `PaymentDeclinedException`.

~~~java
@Test
void declinedPaymentThrowsBusinessExceptionAndSendsNothing() {
    PurchaseOrder order = new PurchaseOrder("ORD-2", 9_000L);
    when(payments.charge("ORD-2", 9_000L))
        .thenReturn(PaymentOutcome.DECLINED);

    PaymentDeclinedException thrown = assertThrows(
        PaymentDeclinedException.class,
        () -> service.process(order)
    );

    assertEquals("Payment declined: ORD-2", thrown.getMessage());
    verify(payments).charge("ORD-2", 9_000L);
    verifyNoInteractions(receipts, audit);
}
~~~

Vì sao test cần nhiều phép kiểm tra?

1. `assertThrows(PaymentDeclinedException.class, ...)` xác minh **loại ngoại lệ đã đi tới người gọi**, không chỉ xác minh code test có chạy.
2. `assertEquals(...)` kiểm tra một chi tiết ổn định của hợp đồng ngoại lệ trong ví dụ: mã đơn được đưa vào thông báo.
3. `verifyNoInteractions(receipts, audit)` xác minh **không có tác dụng phụ bị cấm**: không gửi biên nhận thành công, không ghi yêu cầu retry cho trường hợp đã biết là bị từ chối.

**Chỉ dùng `verifyNoInteractions` với những phụ thuộc thực sự phải không được gọi.** `payments` đương nhiên đã được gọi để biết thanh toán bị từ chối, nên `verifyNoInteractions(payments)` ở đây sẽ sai.

Nếu hệ thống của bạn chọn trả một kiểu kết quả `DECLINED` thay vì ném ngoại lệ, test cũng phải bám vào hợp đồng đó. Đừng ép exception vào service chỉ để sử dụng `assertThrows`.

### assertThrows nhận subclass

`assertThrows(PaymentDeclinedException.class, ...)` sẽ thành công nếu code ném đúng kiểu hoặc **một lớp con** của kiểu được kỳ vọng. Khi yêu cầu bắt buộc đúng chính xác lớp, JUnit Jupiter có `assertThrowsExactly(...)`:

~~~java
assertThrowsExactly(
    PaymentDeclinedException.class,
    () -> service.process(new PurchaseOrder("ORD-2", 9_000L))
);
~~~

Đoạn minh họa trên giả định stubbing `DECLINED` đã được thiết lập trong cùng test. Chỉ dùng phiên bản `Exactly` khi loại exception chính xác là một phần quan trọng của hợp đồng; đa số test không cần ràng buộc chặt đến mức đó.

## 7. Dùng thenThrow để tạo runtime exception từ phương thức trả giá trị

Khi cổng thanh toán timeout, ta muốn **chính phụ thuộc `payments.charge(...)` ném lỗi**, không phải trả `DECLINED`. Với phương thức có giá trị trả về, Mockito hỗ trợ:

~~~java
when(payments.charge("ORD-3", 9_000L))
    .thenThrow(new PaymentTimeoutException("gateway timeout"));
~~~

Đây là một **runtime exception** mà test chủ động đặt làm phản hồi của mock. Khi service gọi đúng `charge("ORD-3", 9_000L)`, Mockito ném exception và code thật trong `PurchaseService` sẽ chạy nhánh `catch (PaymentTimeoutException ex)`.

Test đầy đủ:

~~~java
@Test
void gatewayTimeoutRecordsRetryAndReturnsPending() {
    PurchaseOrder order = new PurchaseOrder("ORD-3", 9_000L);
    when(payments.charge("ORD-3", 9_000L))
        .thenThrow(new PaymentTimeoutException("gateway timeout"));

    ProcessStatus status = service.process(order);

    assertEquals(ProcessStatus.RETRY_REQUIRED, status);
    verify(payments).charge("ORD-3", 9_000L);
    verify(audit).recordRetryRequired(
        "ORD-3", "gateway timeout"
    );
    verifyNoInteractions(receipts);
}
~~~

Điểm đáng chú ý: **test không dùng `assertThrows`** vì hợp đồng quy định `PurchaseService` **bắt** `PaymentTimeoutException` và trả `RETRY_REQUIRED`. Nếu test viết `assertThrows(PaymentTimeoutException.class, () -> service.process(order))`, nó sẽ thất bại đối với code đúng; exception chỉ xảy ra **bên trong phụ thuộc** rồi đã được service xử lý.

Đây là khác biệt quan trọng giữa:

| Lời gọi được cấu hình | Điều unit test cần quan sát |
| --- | --- |
| `payments.charge(...)` **ném** `PaymentTimeoutException` | Service chuyển lỗi thành `RETRY_REQUIRED` và yêu cầu ghi nhận đối soát |
| `service.process(...)` **ném ra ngoài** `PaymentDeclinedException` | Caller nhận đúng exception; các tác dụng phụ bị cấm không xảy ra |
| `receipts.sendReceipt(...)` **ném** `ReceiptSendException` | Service có truyền lỗi đó ra ngoài theo hợp đồng không? |

### Khi muốn kiểm tra chi tiết được gửi qua nhánh lỗi

Với hai tham số đơn giản, `verify(audit).recordRetryRequired("ORD-3", "gateway timeout")` là đủ. Nếu lý do được tạo động và test chỉ quan tâm nội dung cần thiết, có thể dùng `ArgumentCaptor`:

~~~java
ArgumentCaptor<String> reason =
    ArgumentCaptor.forClass(String.class);

verify(audit).recordRetryRequired(
    eq("ORD-3"), reason.capture()
);

assertTrue(reason.getValue().contains("timeout"));
~~~

Đoạn này thay thế phần verify audit bằng literal trong test trên, không dùng cả hai cách cùng lúc khi không cần. Vì `capture()` là argument matcher, tham số mã đơn cũng phải dùng `eq("ORD-3")`. Captor cho ta **dữ liệu đã truyền đến mock**; nó không chứng minh hệ thống audit thật đã ghi log thành công.

## 8. Dùng doThrow cho phương thức void

Giả sử cổng thanh toán đã chấp nhận giao dịch, nhưng bộ gửi biên nhận gặp lỗi. Vì `ReceiptSender.sendReceipt(...)` là `void`, không thể viết:

~~~java
// Không biên dịch: when(...) yêu cầu một biểu thức trả giá trị.
when(receipts.sendReceipt("ORD-4"))
    .thenThrow(new ReceiptSendException("mailer unavailable"));
~~~

Với Mockito, hãy sử dụng họ phương thức `doThrow(...).when(mock).voidMethod(...)`:

~~~java
doThrow(new ReceiptSendException("mailer unavailable"))
    .when(receipts)
    .sendReceipt("ORD-4");
~~~

Khi dịch vụ gọi `sendReceipt("ORD-4")`, Mockito ném `ReceiptSendException`. Đây không phải "gửi biên nhận thật bị hỏng" mà là **điều kiện kiểm thử được tạo ra tại ranh giới**.

~~~java
@Test
void receiptFailurePropagatesAfterApprovedPayment() {
    PurchaseOrder order = new PurchaseOrder("ORD-4", 9_000L);
    when(payments.charge("ORD-4", 9_000L))
        .thenReturn(PaymentOutcome.APPROVED);
    doThrow(new ReceiptSendException("mailer unavailable"))
        .when(receipts).sendReceipt("ORD-4");

    ReceiptSendException thrown = assertThrows(
        ReceiptSendException.class,
        () -> service.process(order)
    );

    assertEquals("mailer unavailable", thrown.getMessage());
    verify(payments).charge("ORD-4", 9_000L);
    verify(receipts).sendReceipt("ORD-4");
    verifyNoInteractions(audit);
}
~~~

**Hai điều quan trọng:**

- `verify(receipts).sendReceipt("ORD-4")` vẫn thành công dù mock đã ném lỗi tại lời gọi. Mockito có ghi nhận **một tương tác đã được thực hiện**; việc lời gọi kết thúc bằng exception không làm nó biến mất khỏi lịch sử.
- Test trên **không chứng minh thanh toán đã được hoàn nguyên** hoặc thư có thực sự được gửi. Phương thức `payments.charge(...)` đã trả `APPROVED` trước khi lỗi ở `receipts`; nếu production cần cơ chế bù trừ, phải có hợp đồng, code và test riêng cho cơ chế đó.

### doNothing có cần thiết không?

Với một Mockito mock thông thường, phương thức `void` chưa stub **không làm gì** theo mặc định:

~~~java
ReceiptSender receipts = mock(ReceiptSender.class);

receipts.sendReceipt("ORD-5");
verify(receipts).sendReceipt("ORD-5");
~~~

Vì vậy, `doNothing().when(receipts).sendReceipt("ORD-5")` thường là stubbing **thừa**. Dùng `doNothing()` có ý nghĩa hơn khi làm việc với spy hoặc cần thiết lập chuỗi hành vi rõ ràng theo các lần gọi.

## 9. Kiểm tra dữ liệu không hợp lệ: lỗi phải xảy ra trước tác dụng phụ

Nếu đơn hàng không hợp lệ, dịch vụ không được gọi cổng thanh toán, không được gửi biên nhận và không được ghi audit:

~~~java
@Test
void invalidOrderFailsBeforeTouchingDependencies() {
    PurchaseOrder invalid = new PurchaseOrder("ORD-0", 0L);

    IllegalArgumentException thrown = assertThrows(
        IllegalArgumentException.class,
        () -> service.process(invalid)
    );

    assertEquals("Invalid order", thrown.getMessage());
    verifyNoInteractions(payments, receipts, audit);
}
~~~

Ở đây, **không cần stub** bất kỳ mock nào. Nếu test stub một kết quả thanh toán rồi code chặn đơn trước khi gọi cổng, MockitoExtension ở strict mode có thể báo **unnecessary stubbing**. Việc báo đó giúp phát hiện setup dư thừa.

Test này minh họa lý do cần kết hợp **exception** và **kiểm tra tương tác âm**. Chỉ `assertThrows` có thể xanh ngay cả khi service lỡ gửi yêu cầu thu tiền rồi mới xác thực dữ liệu. Với một thao tác có rủi ro, `verifyNoInteractions(payments, receipts, audit)` mới xác nhận được điều kiện "không có tác dụng phụ ở bên ngoài".

Khi chỉ **một** hành động bị cấm, `verify(mock, never()).method(...)` có thể diễn đạt đúng hơn. `verifyNoInteractions(mock)` thì cấm **mọi tương tác** với mock đó. Chọn phép kiểm tra tương ứng với yêu cầu, tránh cấm các lời gọi khác vốn được phép xảy ra.

## 10. Nếu chính phương thức void của nhánh xử lý lỗi ném exception?

Trong nhánh timeout, `RetryAudit.recordRetryRequired(...)` cũng là phương thức `void`. Ta có thể mô phỏng lỗi từ hệ thống audit bằng `doThrow`:

~~~java
@Test
void auditFailurePropagatesWhenRecordingRetry() {
    PurchaseOrder order = new PurchaseOrder("ORD-5", 9_000L);
    when(payments.charge("ORD-5", 9_000L))
        .thenThrow(new PaymentTimeoutException("gateway timeout"));
    doThrow(new IllegalStateException("audit unavailable"))
        .when(audit)
        .recordRetryRequired("ORD-5", "gateway timeout");

    IllegalStateException thrown = assertThrows(
        IllegalStateException.class,
        () -> service.process(order)
    );

    assertEquals("audit unavailable", thrown.getMessage());
    verify(payments).charge("ORD-5", 9_000L);
    verify(audit).recordRetryRequired(
        "ORD-5", "gateway timeout"
    );
    verifyNoInteractions(receipts);
}
~~~

Trong ví dụ, `PurchaseService` không có `try/catch` cho `audit.recordRetryRequired(...)`, vì vậy ngoại lệ audit được truyền ra ngoài. **Test này không nên kỳ vọng `RETRY_REQUIRED`**, do phương thức `process(...)` đã thoát bằng exception trước dòng `return`.

Trong ứng dụng thật, nếu việc ghi nhận đối soát thất bại mà hệ thống vẫn phải duy trì thông tin giao dịch, cần một thiết kế tin cậy (ví dụ cơ chế lưu bền vững, retry, outbox hoặc đối soát ngoài băng) cùng các integration test tương ứng. Unit test với mock chỉ xác nhận **logic điều phối của lớp**.

## 11. thenThrow, doThrow, doAnswer và checked exception

### Chọn cú pháp theo loại phương thức

| Nhu cầu | Cú pháp thường dùng | Ghi chú |
| --- | --- | --- |
| Phương thức **trả giá trị** cần ném lỗi | `when(mock.method(...)).thenThrow(exception)` | Rõ ràng và tự nhiên |
| Phương thức **void** cần ném lỗi | `doThrow(exception).when(mock).voidMethod(...)` | Không thể dùng `when(voidCall)` |
| Spy hoặc lời gọi khi stub có thể thực thi phương thức thật | `doThrow(...).when(spy).method(...)` | Tránh gọi method thật ngay lúc cấu hình |
| Phản hồi thay đổi theo tham số | `thenAnswer(invocation -> ...)` hoặc `doAnswer(...)` | Chỉ dùng khi logic phản hồi đơn giản và có chủ đích |
| Một lời gọi lần đầu ném lỗi, lần sau thành công | Chuỗi `thenThrow(...).thenReturn(...)` | Phù hợp khi **chính hành vi theo lượt** là điều cần kiểm thử |

Ví dụ phương thức trả giá trị có hai phản hồi theo lượt:

~~~java
when(payments.charge("ORD-6", 9_000L))
    .thenThrow(new PaymentTimeoutException("temporary failure"))
    .thenReturn(PaymentOutcome.APPROVED);
~~~

Hai phản hồi trên áp dụng cho **hai lời gọi khớp cùng bộ đối số**. Chúng không tự làm cho `PurchaseService.process(...)` thử gọi lại lần thứ hai, vì code dịch vụ hiện tại chỉ có một lần gọi `charge(...)` trong mỗi lần `process(...)`. Đừng tạo test "retry" chỉ bằng chuỗi phản hồi rồi kết luận dịch vụ đã thực thi retry; muốn kiểm tra retry, code thật phải thực hiện retry và test phải quan sát hành vi đó.

Một ví dụ phản hồi phụ thuộc đầu vào:

~~~java
when(payments.charge(anyString(), anyLong()))
    .thenAnswer(invocation -> {
        long amount = invocation.getArgument(1, Long.class);
        if (amount > 100_000L) {
            throw new PaymentTimeoutException("simulated timeout");
        }
        return PaymentOutcome.APPROVED;
    });
~~~

`getArgument(1, Long.class)` lấy tham số thứ hai (giá trị `long` được boxed thành `Long`). Nếu test chỉ cần một mã đơn và một exception, `thenThrow(...)` đơn giản hơn; không cần dùng `Answer` để xây dựng lại cả hệ thống giả.

### Checked exception phải phù hợp chữ ký

Với phương thức `PaymentPort.charge(...)` **không khai báo checked exception**, Mockito không cho phép stubbing nó bằng một checked exception tùy ý:

~~~java
// Không hợp lệ với chữ ký charge(...) của ví dụ:
// Mockito sẽ báo checked exception không hợp lệ cho method này.
when(payments.charge("ORD-7", 9_000L))
    .thenThrow(new java.io.IOException("I/O error"));
~~~

Muốn kiểm thử `IOException`, cần một interface thực sự khai báo `throws IOException` hoặc xử lý lỗi đó bên trong adapter rồi chuyển thành exception thuộc hợp đồng, chẳng hạn `PaymentTimeoutException`. Với `RuntimeException` và các lớp con, Java không bắt buộc khai báo `throws`.

### Spy có thể gọi code thật ngay khi stub

Với `spy(realObject)`, cú pháp `when(spy.method()).thenThrow(...)` có thể **gọi phương thức thật tại thời điểm thiết lập**, trước bước Act. Nếu phương thức có I/O hoặc thay đổi trạng thái, test sẽ khó dự đoán. Khi thật sự cần spy, cân nhắc `doThrow(...).when(spy).method(...)`. Đừng spy trực tiếp cả `PurchaseService` chỉ để điều khiển một private/helper method; tách phụ thuộc ở ranh giới thường cho test dễ đọc và ít mong manh hơn.

## 12. Những điều assertThrows có và không thể chứng minh

JUnit Jupiter cung cấp `assertThrows(ExpectedType.class, executable)`. Nếu executable:

- **Ném đúng exception hoặc subtype:** assertion thành công và trả exception để kiểm tra thêm.
- **Không ném exception:** assertion thất bại.
- **Ném một kiểu khác không thuộc subtype:** assertion thất bại.

Ví dụ:

~~~java
PaymentDeclinedException thrown = assertThrows(
    PaymentDeclinedException.class,
    () -> service.process(order)
);

assertEquals("Payment declined: ORD-2", thrown.getMessage());
~~~

Lời gọi `assertThrows` sẽ **thực thi lambda đúng một lần**; nếu sau đó gọi lại `service.process(order)` để verify thông báo thì bạn có thể vô tình tạo thêm lần gọi đến dependency. Hãy kiểm tra lịch sử tương tác **sau chính lần thực thi trong lambda**, không chạy lại hành vi chỉ vì muốn kiểm tra thêm.

`assertThrows` không tự chứng minh:

- Không có thao tác ngoài nào được thực hiện trước khi exception xuất hiện.
- Trạng thái database được rollback.
- Exception có nguồn từ dependency nào.
- Yêu cầu retry hoặc thông báo ngoài hệ thống đã hoàn thành.

Những điều đó cần thêm assertion trạng thái, `verify`, fake hoặc integration test tùy hợp đồng.

### Khi cần kiểm tra cause

Trong hệ thống, service có thể wrap một exception công nghệ thành exception domain:

~~~java
try {
    return externalCall();
} catch (PaymentTimeoutException ex) {
    throw new PaymentProcessingException("Cannot process payment", ex);
}
~~~

Nếu code thật có hợp đồng **giữ nguyên nguyên nhân**, test có thể:

~~~java
PaymentProcessingException thrown = assertThrows(
    PaymentProcessingException.class,
    () -> service.process(order)
);

assertInstanceOf(PaymentTimeoutException.class, thrown.getCause());
~~~

Các đoạn code này chỉ minh họa một phương án thiết kế khác: `externalCall` và `PaymentProcessingException` cần được định nghĩa nếu triển khai; **không ghép nguyên xi vào PurchaseService của mục 3**, vì service hiện tại xử lý timeout bằng `RETRY_REQUIRED`. Mục tiêu là phân biệt **bắt/đổi ngoại lệ** với **truyền ngoại lệ nguyên trạng**.

## 13. Kiểm tra tương tác vừa đủ để test không dễ vỡ

Nhánh lỗi là nơi cần quan tâm đến thứ tự hoặc sự vắng mặt của tác dụng phụ. Tuy nhiên, không nên verify mọi lời gọi chỉ vì có thể.

| Yêu cầu có giá trị nghiệp vụ | Test nên kiểm tra | Ràng buộc thường không cần |
| --- | --- | --- |
| Đơn sai không được thu tiền | `verifyNoInteractions(payments)` | Verify từng bước validation nội bộ |
| Bị từ chối không gửi biên nhận | `verifyNoInteractions(receipts)` | Cấm mọi getter hoặc đối tượng value |
| Timeout cần ghi yêu cầu đối soát | `verify(audit).recordRetryRequired(id, reason)` | Verify thứ tự xử lý chuỗi thông báo nội bộ |
| Chỉ gửi biên nhận khi đã được chấp nhận | Assert kết quả và verify `sendReceipt` trên nhánh thành công | Verify mọi helper tính số tiền |
| Lỗi gửi biên nhận không biến thành "timeout thanh toán" | `assertThrows(ReceiptSendException.class, ...)` | Bắt buộc tên private method/nhánh code giống hiện tại |

**Kiểm tra thứ tự** chỉ khi hợp đồng thật sự yêu cầu thứ tự. Ví dụ, gửi biên nhận trước khi cổng thanh toán trả `APPROVED` là hành vi sai. Có thể kiểm tra bằng Mockito `InOrder`:

~~~java
InOrder orderOfCalls = inOrder(payments, receipts);

orderOfCalls.verify(payments).charge("ORD-1", 9_000L);
orderOfCalls.verify(receipts).sendReceipt("ORD-1");
~~~

Đoạn này chỉ minh họa việc kiểm tra thứ tự sau khi `service.process(...)` đã chạy trên nhánh thành công. Nếu phép verify ban đầu và trạng thái nghiệp vụ đã diễn đạt đủ yêu cầu, không cần thêm `InOrder` chỉ để khóa mọi bước triển khai.

**Không lạm dụng `verifyNoMoreInteractions(...)`.** Nó phù hợp khi hợp đồng cấm mọi lời gọi chưa được verify, nhưng nếu thêm một thao tác hợp lệ trong tương lai, một test quá nghiêm ngặt sẽ hỏng dù hành vi người dùng không đổi.

### Lưu ý về giao dịch và tính nguyên tử

Mock không có transaction thực sự. Khi `ReceiptSender` ném lỗi sau khi `PaymentPort` trả `APPROVED`, test chỉ biết **thứ tự và tương tác trong PurchaseService**. Nếu hệ thống phải đảm bảo "hoặc tất cả thành công, hoặc không gì xảy ra", cần thiết kế giao dịch, outbox hoặc saga phù hợp và kiểm thử trên môi trường tích hợp có khả năng quan sát trạng thái thật. Đừng dùng một phép verify để tuyên bố đã có rollback.

## 14. Lỗi thường gặp và cách chẩn đoán

| Biểu hiện | Nguyên nhân có thể | Cách sửa đúng mục tiêu |
| --- | --- | --- |
| `when(receipts.sendReceipt(...))` không biên dịch | `sendReceipt` trả `void` | Dùng `doThrow(...).when(receipts).sendReceipt(...)` |
| Test `assertThrows` thất bại vì "nothing was thrown" | Service **bắt** exception và trả kết quả | Assert trạng thái `RETRY_REQUIRED` cùng tương tác audit |
| `PaymentTimeoutException` không được mô phỏng | `thenThrow` stub sai mã đơn hoặc số tiền | Kiểm tra đối số; stub đúng; tận dụng strict stubbing |
| `verifyNoInteractions(receipts)` thất bại | Service gửi biên nhận ở nhánh sai | Kiểm tra điều kiện nghiệp vụ và thời điểm gửi |
| Mockito báo `Wanted but not invoked` | Service không gọi mock hoặc inject nhầm instance | Kiểm tra Arrange/Act, constructor và tham số |
| `verifyNoInteractions(payments)` thất bại trong test DECLINED | Cổng phải được gọi để có phản hồi từ chối | Chỉ cấm phụ thuộc gây tác dụng phụ không được phép |
| Test dùng `thenThrow(new IOException(...))` báo lỗi | Checked exception không hợp lệ với method | Dùng exception hợp đồng phù hợp, hoặc sửa interface nếu cần checked exception |
| Stub thừa bị MockitoExtension báo | Nhánh validation kết thúc trước khi dùng stub | Bỏ stubbing không cần thiết, không vội dùng `lenient()` |
| Test không rõ khác biệt DECLINED và timeout | Gộp lỗi nghiệp vụ với lỗi kỹ thuật | Viết test riêng với phản hồi/exception và kết quả mong đợi |
| Test kiểm tra rollback chỉ bằng `verify` | Mock không mô phỏng giao dịch thật | Dùng fake có trạng thái hoặc integration test |
| Test chạy lại `service.process(...)` sau `assertThrows` | Lặp hành động và tạo thêm tương tác | Chỉ chạy một lần; verify ngay lịch sử đã ghi |

Khi điều kiện thất bại không như dự đoán, hãy đọc **cause đầu tiên liên quan đến ứng dụng** trong stack trace, sau đó kiểm tra cả ba yếu tố: bộ đối số stubbing, nhánh catch/throw của code thật, và instance mock đã được inject. Không nên sửa bằng `any()` cho tất cả tham số hay tắt strict stubbing trước khi hiểu nguyên nhân.

## 15. Bài tập thực hành

**Bài A — exception nghiệp vụ:** Stub cổng thanh toán trả `DECLINED` cho đơn `ORD-8` số tiền `11_000` cent. Viết test khẳng định `PaymentDeclinedException` và không gọi `ReceiptSender` hoặc `RetryAudit`. Vì sao `assertThrows` một mình chưa chứng minh đủ?

**Bài B — timeout:** Stub `payments.charge("ORD-9", 11_000L)` ném `PaymentTimeoutException("slow gateway")`. Kiểm tra service trả `RETRY_REQUIRED`, audit nhận đúng mã đơn/lý do và bộ gửi biên nhận không được gọi. Có nên viết `assertThrows(PaymentTimeoutException.class)` trên `service.process(...)` không?

**Bài C — void:** Sau khi mock cổng trả `APPROVED`, dùng `doThrow` để khiến `ReceiptSender.sendReceipt("ORD-10")` ném `ReceiptSendException`. Kiểm tra ngoại lệ đến caller và xác nhận cổng thanh toán đã được gọi trước đó.

**Bài D — lỗi trước tác dụng phụ:** Tạo `PurchaseOrder` có tổng tiền bằng 0. Hãy kiểm tra `IllegalArgumentException` và `verifyNoInteractions(payments, receipts, audit)`. Vì sao không cần stub gì trong phần Arrange?

**Bài E — audit lỗi:** Trên nhánh timeout, cấu hình `RetryAudit.recordRetryRequired(...)` ném `IllegalStateException`. Test nên kỳ vọng ngoại lệ nào đi ra từ `process(...)`? Có trả `RETRY_REQUIRED` không?

**Bài F — chuỗi lỗi rồi thành công:** Cấu hình `when(payments.charge("ORD-11", 11_000L)).thenThrow(...).thenReturn(APPROVED)`. Nếu gọi `service.process(order)` một lần, kết quả là gì? Nếu gọi lần thứ hai, bạn cần lưu ý điều gì về tính an toàn của việc lặp giao dịch trong ứng dụng thật?

**Bài G — giải thích lỗi checked:** Vì sao `thenThrow(new IOException(...))` không hợp lệ nếu `PaymentPort.charge` không khai báo checked exception? Hãy đề xuất cách biểu diễn lỗi hạ tầng qua hợp đồng của port.

**Bài H — bảo trì test:** Đồng nghiệp muốn `verifyNoMoreInteractions(payments, receipts, audit)` sau mọi test và kiểm tra thứ tự tất cả phương thức. Hãy chỉ ra các ràng buộc nào thực sự bảo vệ nghiệp vụ và các ràng buộc có thể làm test dễ vỡ khi refactor.

### Đáp án định hướng

| Bài | Điểm cần nắm |
| --- | --- |
| A | `assertThrows(PaymentDeclinedException.class, ...)` và `verifyNoInteractions(receipts, audit)`; ngoại lệ chưa chứng minh không có tác dụng phụ |
| B | Timeout được bắt và chuyển thành `RETRY_REQUIRED`; verify audit và cấm gửi biên nhận, không dùng `assertThrows` với service |
| C | `doThrow(...).when(receipts).sendReceipt(...)`; exception được truyền ra ngoài và lời gọi mock vẫn verify được |
| D | Validation chạy trước phụ thuộc; không có stubbing cần thiết |
| E | Lỗi audit không được bắt nên `IllegalStateException` truyền ra ngoài; dòng `return RETRY_REQUIRED` không được chạy |
| F | Lần đầu yêu cầu đối soát, lần sau gateway trả APPROVED; **không suy ra** retry an toàn khi giao dịch thật có thể đã được xử lý |
| G | Checked exception cần thuộc `throws` của method; port có thể khai báo checked exception hoặc chuyển lỗi sang runtime exception đã định nghĩa |
| H | Chỉ verify tác dụng phụ hoặc thứ tự thuộc hợp đồng; không khóa mọi lời gọi nội bộ |

## 16. Checklist trước khi hoàn thành test

- [ ] Tôi đã phân loại tình huống: đầu vào sai, nghiệp vụ bị từ chối, timeout, hay phụ thuộc `void` lỗi.
- [ ] Tôi biết phương thức nào **ném** exception và phương thức nào **bắt/chuyển** exception.
- [ ] Với non-void, tôi dùng `thenThrow` cho lỗi có chủ đích.
- [ ] Với void, tôi dùng `doThrow` khi cần lỗi, không viết `when(voidCall)`.
- [ ] Runtime exception trong stubbing phù hợp với hợp đồng của phương thức.
- [ ] Test dùng `assertThrows` chỉ khi ngoại lệ phải đi ra ngoài caller.
- [ ] Khi service đã xử lý ngoại lệ, tôi assert **kết quả xử lý** cùng các tương tác cần thiết.
- [ ] Tôi đã xác minh tác dụng phụ nào phải xảy ra và tác dụng phụ nào bị cấm ở nhánh lỗi.
- [ ] Không tạo stubbing dư thừa cho nhánh lỗi được chặn trước I/O.
- [ ] Không gọi lại service ngoài ý muốn trong quá trình kiểm tra.
- [ ] Tôi không coi mock interaction là bằng chứng thanh toán, email, transaction hoặc rollback thật.
- [ ] Các verify thể hiện hợp đồng quan sát được, không ràng buộc mọi helper khi refactor.

### Tài liệu tham khảo

- [Mockito API — `when`, `thenThrow`, `doThrow`, `verify`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito API — `OngoingStubbing`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/stubbing/OngoingStubbing.html)
- [Mockito API — `ArgumentCaptor`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide — kiểm tra ngoại lệ](https://docs.junit.org/current/user-guide/)
- [Java SE — `RuntimeException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/lang/RuntimeException.html)

---

**Ghi nhớ:** Đầu tiên hãy xác định **hợp đồng của từng nhánh lỗi**. Dùng `thenThrow` để mô phỏng runtime exception từ phương thức trả giá trị, `doThrow` cho phương thức `void`, `assertThrows` khi ngoại lệ cần tới người gọi, và assertion kết quả khi service đã chủ động xử lý lỗi. Kết hợp `verify` có chọn lọc để bảo đảm các tác dụng phụ cần thiết diễn ra và các tác dụng phụ nguy hiểm bị ngăn chặn, đồng thời giữ test đủ ổn định khi triển khai được refactor.
