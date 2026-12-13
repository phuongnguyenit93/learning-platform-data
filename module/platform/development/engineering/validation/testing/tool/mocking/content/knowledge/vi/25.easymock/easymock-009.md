# Đối chiếu cách diễn đạt cùng một kịch bản bằng EasyMock và Mockito

EasyMock và Mockito đều tạo **test double** để cô lập các phụ thuộc của unit test Java, nhưng cách hai thư viện diễn đạt kỳ vọng có điểm khác biệt lớn. Với EasyMock, người viết test thường **ghi trước** những lời gọi mong đợi, chuyển mock sang chế độ thực thi bằng `replay(...)`, gọi đối tượng đang kiểm thử rồi dùng `verify(...)`. Với Mockito, người viết test thường **stub kết quả cần thiết trước**, gọi đối tượng thật, sau đó **verify các tương tác có ý nghĩa**. Hai phong cách đều có thể kiểm tra cùng một hành vi nghiệp vụ, nhưng không nên dịch máy móc từng dòng API mà bỏ qua ý nghĩa của kịch bản.

Bài này thuộc chương **EasyMock** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Mục tiêu của module là thực hành test double và Mockito để cô lập phụ thuộc trong Java unit test, từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`; phân biệt mock, stub, fake, spy; chỉ kiểm tra tương tác cần thiết để test không dễ vỡ khi refactor. Chúng ta sẽ dùng **cùng một service, cùng dữ liệu đầu vào và cùng hợp đồng** để đối chiếu EasyMock với Mockito, thay vì so sánh các ví dụ rời rạc không tương đương.

## 1. Bài toán chung và điều kiện để so sánh công bằng

Giả sử ứng dụng phải gửi email thông báo đơn hàng đã thanh toán. Trước khi gửi, service cần kiểm tra người nhận **đã đồng ý nhận email**. Hợp đồng nghiệp vụ được xác định như sau:

1. Request phải khác `null`; mã đơn, mã khách hàng và email không được rỗng; số tiền phải dương.
2. Với request sai, service ném `IllegalArgumentException` **trước khi gọi bất kỳ dependency nào**.
3. Với request hợp lệ, hỏi `EmailConsentPort.allowed(customerId)`.
4. Nếu chưa có quyền nhận email, trả `false` và **không gửi email**.
5. Nếu đã đồng ý, tạo đúng nội dung thông báo, gọi `MailGateway.send(...)` **một lần**, rồi trả `true`.
6. Nếu gateway ném lỗi, service truyền lỗi đó ra ngoài và không tự ý gửi thêm thông báo khác.

Ta kiểm thử **service thật**, không mock chính service. Hai dependency bên ngoài sẽ được thay bởi EasyMock hoặc Mockito tùy bài test.

```mermaid
flowchart TD
    A["PaidOrderEmailService.notifyPaid"] --> B{"Request hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    C --> D["Không gọi consent hay mail"]
    B -- "Có" --> E["EmailConsentPort.allowed"]
    E --> F{"Đã đồng ý?"}
    F -- "Không" --> G["Trả false; không gửi mail"]
    F -- "Có" --> H["Tạo OutgoingEmail"]
    H --> I["MailGateway.send"]
    I --> J["Trả true hoặc truyền lỗi"]
```

**Vì sao chọn bài toán này?** Nó có cả dependency trả về giá trị (`allowed`), dependency có phương thức `void` (`send`), nhánh không được tương tác và nhánh ném exception. Những khác biệt giữa EasyMock và Mockito vì thế hiện ra rõ mà không cần thay đổi SUT.

## 2. Mã sản xuất dùng chung cho cả hai bộ test

Đoạn mã Java 17 bên dưới **không import EasyMock hoặc Mockito**. Đây là điểm quan trọng: thiết kế tốt đặt các framework mocking ở phía test, còn đối tượng nghiệp vụ chỉ phụ thuộc vào hợp đồng của những port.

```java
import java.util.Objects;

record PaidOrder(
    String orderId,
    String customerId,
    String email,
    long amountVnd
) {}

record OutgoingEmail(
    String to,
    String subject,
    String body
) {}

interface EmailConsentPort {
    boolean allowed(String customerId);
}

interface MailGateway {
    void send(OutgoingEmail email);
}

final class PaidOrderEmailService {
    private final EmailConsentPort consents;
    private final MailGateway mail;

    PaidOrderEmailService(EmailConsentPort consents, MailGateway mail) {
        this.consents = Objects.requireNonNull(consents);
        this.mail = Objects.requireNonNull(mail);
    }

    boolean notifyPaid(PaidOrder order) {
        if (order == null
                || order.orderId() == null
                || order.orderId().isBlank()
                || order.customerId() == null
                || order.customerId().isBlank()
                || order.email() == null
                || order.email().isBlank()
                || order.amountVnd() <= 0) {
            throw new IllegalArgumentException("Invalid paid order");
        }

        if (!consents.allowed(order.customerId())) {
            return false;
        }

        OutgoingEmail email = new OutgoingEmail(
            order.email(),
            "Xác nhận thanh toán",
            "Đơn " + order.orderId() + " đã thanh toán "
                + order.amountVnd() + " VND"
        );
        mail.send(email);
        return true;
    }
}
```

Fixture cố định dùng cho các ví dụ:

```java
PaidOrder paid = new PaidOrder(
    "O-42", "C-7", "buyer@example.test", 200_000L
);

OutgoingEmail expectedEmail = new OutgoingEmail(
    "buyer@example.test",
    "Xác nhận thanh toán",
    "Đơn O-42 đã thanh toán 200000 VND"
);
```

Hai `record` có `equals()` theo giá trị từng thành phần, nên test có thể dùng `expectedEmail` để so sánh một đối tượng khác được SUT tạo ra. Nếu hệ thống thêm trường metadata biến thiên (trace ID, timestamp), có thể chuyển sang kiểm tra **các trường nghiệp vụ cần thiết** bằng captor thay vì bắt mọi trường phải bằng nhau.

## 3. Cùng kịch bản thành công bằng EasyMock

**Given:** request hợp lệ và consent trả `true`. **When:** service xử lý thông báo. **Then:** gateway nhận đúng email một lần và service trả `true`.

```java
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class PaidOrderEasyMockSuccessTest {
    @Test
    void sendsExactlyOneExpectedEmail() {
        // 1. Tạo hai mock.
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        PaidOrder paid = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expectedEmail = new OutgoingEmail(
            "buyer@example.test",
            "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        // 2. RECORD: mô tả các lời gọi và kết quả mong đợi.
        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(true)
            .once();

        mail.send(expectedEmail);           // Method void.
        EasyMock.expectLastCall().once();    // Ghi kỳ vọng cho void.

        // 3. REPLAY: cho phép SUT gọi các mock.
        EasyMock.replay(consents, mail);

        // 4. ACT: chạy service thật.
        assertTrue(service.notifyPaid(paid));

        // 5. VERIFY: kiểm tra toàn bộ kỳ vọng đã được đáp ứng.
        EasyMock.verify(consents, mail);
    }
}
```

Điểm cần hiểu:

- Trong giai đoạn **record**, `consents.allowed("C-7")` chưa phải là lời gọi nghiệp vụ thực hiện bởi SUT; nó đang **ghi một expectation**.
- `andReturn(true)` mô tả giá trị trả về của dependency ở lần gọi được kỳ vọng.
- `mail.send(expectedEmail)` là method `void` nên không thể đặt trong `expect(...)`; `expectLastCall().once()` cho phép quy định số lần của lời gọi vừa ghi.
- `replay(consents, mail)` chuyển các mock sang chế độ nhận lời gọi từ SUT.
- `verify(...)` kiểm tra các expectation bắt buộc đã xảy ra với số lần được quy định.
- Với mock thông thường của EasyMock, lời gọi không được ghi nhận/cho phép có thể làm test **thất bại ngay tại lúc gọi**. Việc này khác với mặc định của Mockito.

`once()` được ghi tường minh để minh họa số lần. Trong nhiều trường hợp EasyMock mặc định mong một lời gọi cho expectation đã ghi, nhưng ghi rõ giúp người học nhận biết hợp đồng “một lần”.

## 4. Cùng kịch bản thành công bằng Mockito

Giữ **chính xác** SUT, dữ liệu và kết quả mong đợi; chỉ đổi framework tạo test double.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaidOrderMockitoSuccessTest {
    @Test
    void sendsExactlyOneExpectedEmail() {
        // 1. Tạo mock và SUT thật.
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        PaidOrder paid = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expectedEmail = new OutgoingEmail(
            "buyer@example.test",
            "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        // 2. ARRANGE: stub giá trị mà SUT cần đọc.
        when(consents.allowed("C-7")).thenReturn(true);

        // 3. ACT: chạy service thật.
        assertTrue(service.notifyPaid(paid));

        // 4. ASSERT/VERIFY: kiểm tra tương tác thuộc hợp đồng.
        verify(consents).allowed("C-7");
        verify(mail).send(expectedEmail);
    }
}
```

Mockito **không cần bước `replay`**. Stub `when(...).thenReturn(...)` có hiệu lực ngay sau khi thiết lập. Với `MailGateway.send(...)` là method `void`, mock Mockito thông thường **không làm gì** khi chưa stub; ta chỉ cần `verify(mail).send(expectedEmail)` sau khi SUT chạy. Trong Mockito, `verify(mock).method(...)` mặc định yêu cầu đúng **một** lời gọi khớp.

Lưu ý khác biệt về “lời gọi ngoài dự kiến”:

- EasyMock `createMock` theo phong cách record/replay thường **báo lỗi** với invocation không được ghi kỳ vọng.
- Mockito `mock` mặc định **cho phép** method chưa stub trả default answer hoặc không làm gì với `void`. Chỉ những tương tác ta chủ động verify mới bị kiểm tra; các kiểm tra strict stubbing (nếu bật) có phạm vi riêng.

Vì thế, hai test trên cùng bảo vệ kết quả và hai lời gọi quan trọng, nhưng **không hoàn toàn cùng chính sách đối với mọi lời gọi phụ**. Khi chuyển test từ EasyMock sang Mockito, không nên mặc định bổ sung `verifyNoMoreInteractions(...)` chỉ để sao chép độ chặt của framework cũ.

## 5. So sánh từng bước: record–replay–verify và arrange–act–verify

| Ý định | EasyMock | Mockito |
| --- | --- | --- |
| Tạo mock | `EasyMock.createMock(Port.class)` | `Mockito.mock(Port.class)` hoặc `@Mock` |
| Quy định giá trị trả về | `expect(mock.call()).andReturn(x)` | `when(mock.call()).thenReturn(x)` |
| Ghi kỳ vọng method void | `mock.voidCall(); expectLastCall().once()` | Thường không cần stub; `verify(mock).voidCall()` sau khi chạy |
| Chuyển sang chế độ thực thi | `replay(mock)` | Không có bước tương ứng |
| Gọi SUT thật | `service.method(...)` | `service.method(...)` |
| Xác minh expectation ghi trước | `verify(mock)` | `verify(mock).method(...)` theo hợp đồng |
| Số lần chính xác | `expect(...).times(n)`, `expectLastCall().times(n)` | `verify(mock, times(n)).method(...)` |
| Cấm lời gọi | Không ghi expectation trên mock thường rồi `replay` | `verifyNoInteractions(mock)` hoặc `verify(mock, never()).method(...)` |
| Matcher | `EasyMock.eq(...)`, `anyObject(...)`, `capture(...)` | `Mockito.eq(...)`, `any(...)`, `argThat(...)`, `ArgumentCaptor` |
| Thứ tự lời gọi | `createStrictMock` hoặc strict control khi thật sự cần | `InOrder` khi thật sự cần |
| Nới lỏng lời gọi ngoài dự kiến | `createNiceMock` hoặc expectation phù hợp | Mock mặc định đã chấp nhận nhiều lời gọi chưa stub; có `lenient()` cho kiểm tra stubbing |

**Không có phép thay thế 1–1 cho mọi khái niệm.** Ví dụ, EasyMock “nice mock” và Mockito “lenient stubbing” **không đồng nghĩa**: nice mock thay đổi cách mock phản ứng với lời gọi ngoài expectation, trong khi `lenient()` của Mockito chủ yếu nới lỏng một số kiểm tra về việc dùng stub.

Để tránh nhập nhằng tên method tĩnh như `verify` hoặc `expect` khi dự án có cả hai framework, các ví dụ EasyMock dùng prefix `EasyMock.`; các ví dụ Mockito có import tĩnh từ `org.mockito.Mockito`. Khi chuyển đổi một file test, nên tránh import hai `verify` không phân biệt trong cùng source.

## 6. Kịch bản từ chối consent: cả hai đều không được gửi email

Với request hợp lệ nhưng `EmailConsentPort.allowed("C-7")` trả `false`, hợp đồng là **trả false và không gọi MailGateway**. Đây là trường hợp quan trọng để so sánh mức chặt của hai framework.

### EasyMock: không ghi expectation gửi email

```java
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;

class PaidOrderEasyMockDeniedTest {
    @Test
    void doesNotSendWithoutConsent() {
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(false).once();

        // Cố ý KHÔNG ghi expectation mail.send(...).
        EasyMock.replay(consents, mail);

        boolean sent = service.notifyPaid(
            new PaidOrder("O-42", "C-7",
                "buyer@example.test", 200_000L)
        );

        assertFalse(sent);
        EasyMock.verify(consents, mail);
    }
}
```

Ở chế độ replay, một lời gọi `mail.send(...)` ngoài expectation trên **mock EasyMock thông thường** sẽ bị xem là unexpected call. Việc không ghi expectation vì vậy không phải “bỏ quên assertion”, mà thể hiện rằng nhánh này không cho phép gọi gateway.

### Mockito: xác minh phủ định tường minh

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class PaidOrderMockitoDeniedTest {
    @Test
    void doesNotSendWithoutConsent() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        when(consents.allowed("C-7")).thenReturn(false);

        boolean sent = service.notifyPaid(
            new PaidOrder("O-42", "C-7",
                "buyer@example.test", 200_000L)
        );

        assertFalse(sent);
        verify(consents).allowed("C-7");
        verifyNoInteractions(mail);
    }
}
```

Ở Mockito, nếu bỏ dòng `verifyNoInteractions(mail)`, SUT có thể gọi `mail.send(...)` và test vẫn trả `false`; lời gọi mock `void` này thường không làm test thất bại. Vì vậy, **verification phủ định phải được viết rõ khi “không gửi” là hợp đồng nghiệp vụ**.

So sánh nhanh:

| Câu hỏi | EasyMock createMock | Mockito mock |
| --- | --- | --- |
| Đã quy định consent=false chưa? | `expect(...).andReturn(false)` | `when(...).thenReturn(false)` |
| Có cho phép gọi `mail.send` không? | Không ghi expectation, sẽ bị xem là unexpected | Phải dùng `verifyNoInteractions(mail)` để bảo vệ rõ |
| Khi nào xác minh? | Trong lúc replay nếu gọi ngoài expectation; và ở `verify` cuối test | Sau khi chạy SUT, ở `verifyNoInteractions` |
| Bản chất cần bảo vệ | Không gửi khi chưa có consent | Không gửi khi chưa có consent |

**Cả hai test đều cần assertion về kết quả** `false`. Nếu chỉ verify mock mà không assert giá trị trả về, SUT có thể trả nhầm `true` trong nhánh từ chối.

## 7. Input sai: không được gọi cả consent lẫn mail

Khác với trường hợp consent=false, nếu request không hợp lệ (chẳng hạn số tiền bằng 0), service **không được hỏi consent**, vì thông tin đã đủ để từ chối trước bất kỳ dependency nào.

### EasyMock: replay hai mock không có kỳ vọng

```java
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class PaidOrderEasyMockInvalidTest {
    @Test
    void rejectsInvalidAmountBeforeCallingDependencies() {
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        // Không ghi bất kỳ expectation nào.
        EasyMock.replay(consents, mail);

        assertThrows(IllegalArgumentException.class,
            () -> service.notifyPaid(
                new PaidOrder("O-42", "C-7",
                    "buyer@example.test", 0L)
            ));

        EasyMock.verify(consents, mail);
    }
}
```

Với mock EasyMock thường, bất kỳ invocation ngoài expectation nào trong nhánh này đều là unexpected. Assertion `assertThrows` chứng minh service ném loại lỗi dự kiến, còn việc replay/verify mock bảo vệ không có tương tác được phép.

### Mockito: dùng `verifyNoInteractions`

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class PaidOrderMockitoInvalidTest {
    @Test
    void rejectsInvalidAmountBeforeCallingDependencies() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        assertThrows(IllegalArgumentException.class,
            () -> service.notifyPaid(
                new PaidOrder("O-42", "C-7",
                    "buyer@example.test", 0L)
            ));

        verifyNoInteractions(consents, mail);
    }
}
```

Ở đây **không cần stub** `consents.allowed(...)`: dependency hoàn toàn không được gọi. Nếu viết stub trong `@BeforeEach` cho mọi test Mockito, chế độ `STRICT_STUBS` có thể báo `UnnecessaryStubbingException` vì stub thừa ở nhánh invalid. Với EasyMock, nếu record kỳ vọng `allowed(...)` rồi SUT từ chối trước khi gọi, `EasyMock.verify` sẽ báo kỳ vọng chưa được đáp ứng.

Kết luận thiết kế test giống nhau ở cả hai framework: **chỉ cấu hình hành vi cần cho kịch bản cụ thể**.

## 8. Gateway ném exception: `expectLastCall().andThrow` và `doThrow`

Một method `void` không thể truyền trực tiếp vào `when(...)` hoặc `EasyMock.expect(...)` như biểu thức trả giá trị. Ta cần so sánh đúng hai cách cấu hình lỗi:

```java
final class MailGatewayUnavailableException
        extends RuntimeException {
    MailGatewayUnavailableException(String message) {
        super(message);
    }
}
```

### EasyMock: ghi lời gọi void rồi `andThrow`

```java
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;

class PaidOrderEasyMockFailureTest {
    @Test
    void propagatesMailGatewayFailure() {
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);
        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expected = new OutgoingEmail(
            "buyer@example.test", "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(true);
        mail.send(expected);
        EasyMock.expectLastCall().andThrow(
            new MailGatewayUnavailableException("Mail unavailable")
        );
        EasyMock.replay(consents, mail);

        assertThrows(MailGatewayUnavailableException.class,
            () -> service.notifyPaid(order));

        EasyMock.verify(consents, mail);
    }
}
```

### Mockito: `doThrow(...).when(mock).voidMethod(...)`

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaidOrderMockitoFailureTest {
    @Test
    void propagatesMailGatewayFailure() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);
        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expected = new OutgoingEmail(
            "buyer@example.test", "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        when(consents.allowed("C-7")).thenReturn(true);
        doThrow(new MailGatewayUnavailableException("Mail unavailable"))
            .when(mail).send(expected);

        assertThrows(MailGatewayUnavailableException.class,
            () -> service.notifyPaid(order));

        verify(mail).send(expected);
    }
}
```

| Ý định | EasyMock | Mockito |
| --- | --- | --- |
| Dependency trả giá trị thông thường | `expect(call).andReturn(value)` | `when(call).thenReturn(value)` |
| Dependency ném lỗi từ method có giá trị trả về | `expect(call).andThrow(exception)` | `when(call).thenThrow(exception)` |
| Dependency ném lỗi từ method `void` | `voidCall(); expectLastCall().andThrow(exception)` | `doThrow(exception).when(mock).voidCall()` |
| Dependency `void` thành công | `voidCall(); expectLastCall().once()` | Thường không stub; `verify(...)` sau khi chạy |

**Giới hạn của test:** nó chỉ chứng minh service truyền lỗi ra khi gateway giả lập ném exception. Nó không khẳng định email thật đã hay chưa được nhận. Nếu provider timeout sau khi thực sự tiếp nhận request, ứng dụng cần chính sách retry/idempotency riêng; đừng suy ra từ exception rằng chắc chắn chưa gửi email.

## 9. Argument matcher: giống nhau ở ý định, khác nhau ở cú pháp

Hai framework đều có matcher để chỉ mô tả những điều kiện quan trọng thay vì truyền đối số chính xác. Tuy nhiên, **các matcher là API riêng của từng framework**.

| Trường hợp | EasyMock | Mockito |
| --- | --- | --- |
| Bằng giá trị | `EasyMock.eq(value)` | `Mockito.eq(value)` |
| Bất kỳ object phù hợp kiểu | `EasyMock.anyObject(Type.class)` | `Mockito.any(Type.class)` |
| Bất kỳ chuỗi phù hợp | `EasyMock.anyString()` | `Mockito.anyString()` |
| Điều kiện nghiệp vụ tùy chỉnh | `EasyMock.reportMatcher(...)` hoặc matcher chuyên dụng | `Mockito.argThat(predicate)` |
| Thu đối số thực tế | `EasyMock.capture(capture)` | `ArgumentCaptor.capture()` |

Không mang trực tiếp matcher của Mockito vào lời gọi EasyMock hay ngược lại. Framework dùng cơ chế ghi matcher và áp dụng riêng cho việc đối sánh; trộn các API có thể dẫn đến lỗi khó chẩn đoán.

### Quy tắc chung: dùng matcher cho toàn bộ tham số của một invocation

Giả sử một cổng SMS có chữ ký:

```java
interface SmsPort {
    void send(String phone, String text);
}
```

Nếu muốn cố định số điện thoại nhưng không quan tâm nội dung:

```java
// EasyMock (giai đoạn record):
sms.send(EasyMock.eq("+84901234567"), EasyMock.anyString());
EasyMock.expectLastCall().once();

// Mockito (sau khi chạy SUT):
verify(sms).send(
    org.mockito.ArgumentMatchers.eq("+84901234567"),
    org.mockito.ArgumentMatchers.anyString()
);
```

Hai đoạn là **các cách thay thế trong hai test khác nhau**, giả định `sms` là mock thuộc đúng framework. Nếu một tham số đã dùng matcher, những tham số còn lại của invocation đó cũng phải dùng matcher; đừng kết hợp literal trực tiếp với matcher theo kiểu:

```java
// Sai khi trộn literal và matcher cùng một invocation:
// sms.send("+84901234567", EasyMock.anyString());
// verify(sms).send("+84901234567", anyString());
```

**Đừng dùng `anyString()` chỉ để test pass.** Nếu số điện thoại là một phần hợp đồng nghiệp vụ, hãy so sánh chính xác; nếu nội dung tin nhắn cũng quan trọng, nên capture hoặc assert cả nội dung thay vì bỏ qua.

## 10. Capture cùng một đối số bằng EasyMock và Mockito

Ở ví dụ ban đầu, `OutgoingEmail` là record nhỏ với ba trường, nên so sánh toàn bộ object theo `equals` là hợp lý. Nhưng nếu sau này nó có thêm `traceId` hoặc timestamp không thuộc yêu cầu của test, verification bằng object đầy đủ có thể quá chặt.

Giả sử test chỉ cần bảo vệ **địa chỉ nhận, tiêu đề và nội dung nghiệp vụ**. Ta có thể dùng công cụ capture.

### EasyMock `Capture<T>`: capture trong giai đoạn record

```java
import org.easymock.Capture;
import org.easymock.EasyMock;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class PaidOrderEasyMockCaptureTest {
    @Test
    void capturesBusinessFields() {
        EmailConsentPort consents =
            EasyMock.createMock(EmailConsentPort.class);
        MailGateway mail =
            EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        Capture<OutgoingEmail> captured = EasyMock.newCapture();

        EasyMock.expect(consents.allowed("C-7")).andReturn(true);
        mail.send(EasyMock.capture(captured));
        EasyMock.expectLastCall().once();
        EasyMock.replay(consents, mail);

        assertTrue(service.notifyPaid(
            new PaidOrder("O-42", "C-7",
                "buyer@example.test", 200_000L)
        ));
        EasyMock.verify(consents, mail);

        OutgoingEmail actual = captured.getValue();
        assertEquals("buyer@example.test", actual.to());
        assertEquals("Xác nhận thanh toán", actual.subject());
        assertEquals("Đơn O-42 đã thanh toán 200000 VND",
                     actual.body());
    }
}
```

`Capture<T>` được tạo trước khi replay; `EasyMock.capture(captured)` là matcher để ghi nhận đối số khi invocation phù hợp diễn ra. `getValue()` được dùng sau khi SUT chạy để đọc đối tượng đã thu.

### Mockito `ArgumentCaptor<T>`: capture trong giai đoạn verify

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class PaidOrderMockitoCaptureTest {
    @Test
    void capturesBusinessFields() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, mail);

        when(consents.allowed("C-7")).thenReturn(true);

        assertTrue(service.notifyPaid(
            new PaidOrder("O-42", "C-7",
                "buyer@example.test", 200_000L)
        ));

        ArgumentCaptor<OutgoingEmail> captured =
            ArgumentCaptor.forClass(OutgoingEmail.class);
        verify(mail).send(captured.capture());

        OutgoingEmail actual = captured.getValue();
        assertEquals("buyer@example.test", actual.to());
        assertEquals("Xác nhận thanh toán", actual.subject());
        assertEquals("Đơn O-42 đã thanh toán 200000 VND",
                     actual.body());
    }
}
```

Điểm khác biệt đáng nhớ:

- **EasyMock:** capture được **khai báo khi record expectation**; sau replay, gọi SUT rồi đọc dữ liệu.
- **Mockito:** thường capture ở **lệnh verify sau khi SUT chạy**; sau đó đọc dữ liệu.

Với nhiều lời gọi, EasyMock có thể dùng `newCapture(CaptureType.ALL)` để giữ nhiều giá trị; Mockito sử dụng `ArgumentCaptor.getAllValues()` sau `verify(mock, times(n))`. Cả hai đều cần hiểu rõ số lời gọi thực sự thuộc hợp đồng; đừng kiểm tra thứ tự của các message độc lập nếu service được phép xử lý song song.

**Caveat:** captor thường giữ tham chiếu đến object đã truyền, không tự chụp bản sao bất biến ở thời điểm gọi. Với DTO mutable bị sửa sau invocation, giá trị đọc được có thể phản ánh trạng thái mới. Ưu tiên record/value object bất biến hoặc chụp các field cần thiết tại thời điểm invocation bằng callback/answer phù hợp.

## 11. Số lần gọi: kỳ vọng ghi trước hay verification ghi sau

Một lỗi phổ biến khi dịch từ EasyMock sang Mockito là quên số lần gọi.

### EasyMock

```java
// Mỗi đoạn sau là một lựa chọn record expectation:
EasyMock.expect(consents.allowed("C-7"))
    .andReturn(true).once();

// Nếu hợp đồng thật sự cần hai lần gọi:
EasyMock.expect(consents.allowed("C-7"))
    .andReturn(true).times(2);
```

Hai đoạn này là **các biến thể minh họa**, không phải hai expectation nên cùng khai báo trong một test: cùng method/đối số nhưng khác kỳ vọng số lần. Với method `void`, gọi method trong record rồi dùng `expectLastCall().times(n)`.

### Mockito

```java
// Stub một lần: thường vẫn có thể phục vụ nhiều invocation khớp.
when(consents.allowed("C-7")).thenReturn(true);

// Sau khi SUT chạy:
verify(consents, times(2)).allowed("C-7");
```

Trong Mockito, `thenReturn(true)` **không tự giới hạn** method chỉ được gọi một lần. `times(2)` là điều kiện do verification áp dụng. Một test chỉ có stub mà không verify số lần có thể vẫn pass nếu SUT hỏi consent hai lần, miễn assertion khác không phát hiện.

Trong EasyMock, số lần mong đợi thường là một phần của expectation và được kiểm tra trong `verify(...)`; lời gọi vượt expectation có thể bị báo ngay khi replay. **Đừng chuyển thói quen “mọi lời gọi phải được đếm” từ EasyMock sang Mockito nếu số lần không thuộc hợp đồng nghiệp vụ.**

Ví dụ service có thể cache consent hoặc gộp các request, làm số lượt đọc thay đổi nhưng kết quả và quyền gửi vẫn đúng. Khi ấy test nên bảo vệ rằng **không gửi nếu chưa được đồng ý**, thay vì bắt số lần gọi `allowed(...)` luôn bằng một, trừ khi đó là yêu cầu về chi phí truy vấn hay rate limit.

## 12. Kiểm tra thứ tự: EasyMock strict mock và Mockito `InOrder`

Trong kịch bản này, **quy tắc quan trọng** là không gửi email **trước khi** xác nhận consent. Nếu yêu cầu thực sự cần xác minh thứ tự trên các port, có thể dùng công cụ riêng của từng framework.

### EasyMock: strict control cho nhiều mock

```java
import org.easymock.EasyMock;
import org.easymock.IMocksControl;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertTrue;

class PaidOrderEasyMockOrderTest {
    @Test
    void checksConsentBeforeSending() {
        IMocksControl control = EasyMock.createStrictControl();
        EmailConsentPort consents =
            control.createMock(EmailConsentPort.class);
        MailGateway mail = control.createMock(MailGateway.class);

        PaidOrder paid = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingEmail expected = new OutgoingEmail(
            "buyer@example.test", "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        // Record theo thứ tự mong đợi trên cùng strict control.
        EasyMock.expect(consents.allowed("C-7")).andReturn(true);
        mail.send(expected);
        EasyMock.expectLastCall().once();

        control.replay();

        assertTrue(
            new PaidOrderEmailService(consents, mail).notifyPaid(paid)
        );
        control.verify();
    }
}
```

Trong trường hợp cần kiểm tra thứ tự qua **nhiều mock**, tạo chúng qua một `IMocksControl` strict giúp nhóm expectation dưới cùng cơ chế điều khiển thứ tự. `createStrictMock(Type.class)` đơn lẻ cũng hữu ích khi chỉ cần strict ordering trên một mock.

### Mockito: `InOrder` sau khi chạy SUT

```java
import org.junit.jupiter.api.Test;
import org.mockito.InOrder;

import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class PaidOrderMockitoOrderTest {
    @Test
    void checksConsentBeforeSending() {
        EmailConsentPort consents = mock(EmailConsentPort.class);
        MailGateway mail = mock(MailGateway.class);
        when(consents.allowed("C-7")).thenReturn(true);

        assertTrue(new PaidOrderEmailService(consents, mail)
            .notifyPaid(new PaidOrder(
                "O-42", "C-7", "buyer@example.test", 200_000L
            )));

        InOrder order = inOrder(consents, mail);
        order.verify(consents).allowed("C-7");
        order.verify(mail).send(new OutgoingEmail(
            "buyer@example.test", "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        ));
    }
}
```

**Không mặc định bật kiểm tra thứ tự ở mọi test.** EasyMock `createMock` không phải strict mock theo thứ tự; Mockito `verify` thông thường cũng không đặt ràng buộc thứ tự. Nếu hai thao tác độc lập có thể đổi chỗ mà hành vi bên ngoài vẫn đúng, việc áp đặt `InOrder`/strict control sẽ làm test dễ vỡ khi refactor.

Trong ví dụ consent, việc đọc consent **trước thao tác gửi** có ý nghĩa nghiệp vụ, nhưng test nhánh không đồng ý đã bảo vệ rằng gateway không được gọi. Không phải bộ test nào cũng cần thêm một test `InOrder` nếu các test hiện có đã đủ phát hiện rủi ro mong muốn.

## 13. Mức nghiêm ngặt: unexpected calls khác unused stubs

Hai hệ framework khác nhau về ý nghĩa “nghiêm ngặt”:

| Tình huống | EasyMock mock thông thường | Mockito mock thông thường |
| --- | --- | --- |
| SUT gọi method chưa khai báo | Thường báo unexpected invocation khi replay | Thường trả default answer / `void` không làm gì |
| Expectation bắt buộc đã ghi nhưng không xảy ra | `verify(mock)` phát hiện thiếu | Nếu chỉ stub mà không verify, default Mockito không mặc nhiên báo thiếu |
| Stub cấu hình nhưng SUT không dùng | Expectation chưa đáp ứng nếu bắt buộc | `STRICT_STUBS` có thể báo `UnnecessaryStubbingException` khi phiên Mockito được quản lý |
| Đối số gọi khác với đối số cấu hình | Unexpected call hoặc expectation thiếu | Có thể trả default; `STRICT_STUBS` có thể phát hiện `PotentialStubbingProblem` trong một số ngữ cảnh |
| Kiểm tra lời gọi phụ ngoài hợp đồng | Dễ bị ràng buộc bởi expectation đã ghi | Chọn `verify`/`verifyNoMoreInteractions` tùy hợp đồng |

### Mockito `STRICT_STUBS` không biến Mockito thành EasyMock

Khi dùng JUnit 5:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class StrictMockitoExampleTest {
    // @Mock fields và @Test methods...
}
```

`STRICT_STUBS` giúp phát hiện stub thừa và một số trường hợp sai đối số, đồng thời hỗ trợ auto-verification cho lời gọi khớp stub khi dùng `verifyNoMoreInteractions`. Nó **không** có nghĩa mọi method chưa stub lập tức là lỗi như EasyMock default mock.

Ví dụ, trong nhánh consent=false, cần giữ `verifyNoInteractions(mail)` ở Mockito kể cả khi đã bật strict stubs. Nếu không, một lời gọi `mail.send(...)` không stub có thể không làm test thất bại chỉ bằng chính sách strictness.

### EasyMock nice mock không tương đương Mockito lenient

`EasyMock.createNiceMock(Type.class)` giảm độ chặt với các lời gọi ngoài expectation, thường cho giá trị mặc định. Đây là lựa chọn **thay đổi hành vi đối với unexpected calls**.

`Mockito.lenient().when(...).thenReturn(...)` chủ yếu nới lỏng **kiểm tra strict stubbing liên quan đến stubbing ấy**, không khiến method được mock bắt đầu gọi implementation thật hay đổi toàn bộ chính sách verify.

Không đổi tất cả EasyMock test sang nice mock hoặc tất cả Mockito test sang lenient chỉ để “không báo lỗi”. Những lỗi như request sai, gọi nhầm port hoặc thiếu verify phủ định cần được xử lý theo hợp đồng.

## 14. Khi không có expectation, Mockito cần kiểm tra phủ định nào?

Xét ba yêu cầu dễ bị trộn:

| Hợp đồng | EasyMock thường | Mockito |
| --- | --- | --- |
| Không được gọi bất kỳ method nào trên `mail` | Không ghi expectation, đưa vào replay và verify | `verifyNoInteractions(mail)` |
| Không được gọi `send(...)` với bất kỳ email nào, nhưng có thể gọi method phụ | Có thể phải record những method phụ được cho phép | `verify(mail, never()).send(any())` |
| Không còn tương tác nào khác ngoài những lời gọi đã verify | Chỉ record đúng các lời gọi cho phép | `verifyNoMoreInteractions(mail)` sau các `verify` liên quan |

Phân biệt:

- `verifyNoInteractions(mail)`: thất bại nếu mock có **bất kỳ** invocation được ghi nhận.
- `verify(mail, never()).send(any())`: chỉ cấm các lời gọi `send` khớp matcher; lời gọi method khác có thể vẫn xảy ra.
- `verifyNoMoreInteractions(mail)`: không cấm các invocation đã được verify; nó kiểm tra có **lời gọi chưa được xác minh** còn lại hay không.

Nếu cần kiểm tra SMS/email không được gửi nhưng cho phép truy vấn trạng thái cổng, `never().send(...)` có thể đúng hơn `verifyNoInteractions`. Nếu yêu cầu là “trước khi consent, không được đụng đến gateway”, `verifyNoInteractions` rõ hơn.

Với EasyMock, không được ghi quá nhiều expectation phụ chỉ để ép một test mô tả mọi chi tiết nội bộ. Với Mockito, cũng không dùng `verifyNoMoreInteractions` ở mọi test theo thói quen cũ; mỗi verification phủ định phải có **lý do nghiệp vụ**.

## 15. Khi chuyển EasyMock sang Mockito, đừng chỉ tìm API tương ứng

Một quá trình chuyển đổi hợp lý:

1. **Đọc kịch bản bằng lời:** input nào, kết quả nào, dependency nào được phép và không được phép gọi?
2. **Tìm SUT thật:** không thay service bằng mock chỉ vì source test cũ có nhiều expectation.
3. **Phân loại expectation EasyMock:** cái nào cung cấp dữ liệu cho SUT, cái nào bảo vệ tương tác quan trọng, cái nào chỉ lặp lại chi tiết triển khai?
4. **Chuyển expectation trả dữ liệu thành stubbing Mockito:** `expect(...).andReturn(...)` → `when(...).thenReturn(...)`.
5. **Chuyển kỳ vọng `void` thành `verify` hoặc `doThrow` khi cần lỗi:** không phải mọi method void đều cần stub trước.
6. **Bỏ `replay`:** Mockito không có trạng thái record/replay thông thường.
7. **Đặt `verify` sau khi chạy SUT:** kiểm tra tương tác thuộc hợp đồng; đặc biệt thêm `verifyNoInteractions` cho nhánh phải cấm gửi.
8. **Chỉ giữ kiểm tra số lần/thứ tự cần thiết:** `times(n)`, `InOrder` nếu ràng buộc nghiệp vụ thật sự yêu cầu.
9. **Không che lỗi bằng matcher quá rộng hoặc lenient hàng loạt:** giữ tiêu chí người nhận, consent và nội dung quan trọng.
10. **Cập nhật lifecycle JUnit 5:** dùng `MockitoExtension`/`@Mock` hoặc tạo mock trực tiếp; tránh khởi tạo annotation hai lần.

### Ví dụ chuyển đổi sai

```java
// EasyMock cũ: nhánh không đồng ý không ghi mail.send(...).
// Khi port gửi bị gọi ngoài expectation, EasyMock thường báo lỗi.

// Bản chuyển Mockito QUÁ YẾU:
when(consents.allowed("C-7")).thenReturn(false);
assertFalse(service.notifyPaid(paid));
// Thiếu verifyNoInteractions(mail).
```

### Bản chuyển đúng theo hợp đồng

```java
when(consents.allowed("C-7")).thenReturn(false);

assertFalse(service.notifyPaid(paid));
verifyNoInteractions(mail);
```

Hai đoạn là ví dụ nằm trong test có khai báo `consents`, `mail`, `service` và `paid` như ở các mục trước. Dòng verification bổ sung quan trọng vì hành vi mặc định của Mockito không tự biến lời gọi method void chưa stub thành lỗi.

## 16. Những bẫy khác khi so sánh hai thư viện

| Bẫy | Tại sao gây hiểu sai? | Cách tránh |
| --- | --- | --- |
| Quên `EasyMock.replay` | SUT gọi mock khi vẫn trong chế độ record | Luôn theo chu trình record → replay → act → verify |
| Quên `EasyMock.verify` | Expectation thiếu có thể không được phát hiện ở cuối test | Verify mock/control sau khi gọi SUT |
| Gọi `EasyMock.expect` cho method `void` | Method void không trả giá trị | Ghi invocation rồi `expectLastCall` |
| Stub method `void` trong Mockito chỉ để “cho giống” EasyMock | Không cần thiết cho mock void thông thường | Stub chỉ khi cần lỗi/tác dụng phụ giả; verify sau |
| Bỏ `verifyNoInteractions` khi dịch nhánh từ chối | Mockito có thể âm thầm nhận lời gọi void | Kiểm tra phủ định theo hợp đồng |
| Dùng `createNiceMock` hay `lenient()` để xóa mọi lỗi | Có thể che gọi nhầm dependency | Sửa expectation/stub/matcher và thiết kế test |
| So sánh nguyên record có metadata ngẫu nhiên | Thay đổi không quan trọng làm test fail | Captor, assert trường nghiệp vụ |
| Dùng `any()` cho email recipient/nội dung mà không assert | Có thể gửi nhầm người | So sánh chính xác hoặc capture |
| Verify mọi lời gọi consent để khóa implementation | Refactor caching/batching làm test hỏng | Chỉ verify số lần nếu số lần là hợp đồng |
| Dùng strict order cho các thao tác độc lập | Đổi thứ tự hợp lệ vẫn làm fail | Chỉ `InOrder`/strict control nếu order là yêu cầu |
| Dùng mock để khẳng định email đã giao thành công | Mock không gọi nhà cung cấp thật | Có adapter/contract/integration test riêng |
| Gộp test cả EasyMock và Mockito với static imports trùng tên | Dễ nhầm `verify`, `eq`, `capture` | Tách class/file, đặt tên import rõ ràng |
| Dùng `reset(mock)` để tái sử dụng test double giữa test | Xóa lịch sử và stub, che test isolation yếu | Mỗi test tạo mock mới |
| Coi EasyMock `createMock` và Mockito `mock` giống hệt về độ nghiêm | Unexpected calls được xử lý khác nhau | So sánh theo hợp đồng, bổ sung verify có chủ đích |

### Lời khuyên về phụ thuộc dự án

JUnit 5 có thể chạy test dùng EasyMock và Mockito trong cùng một dự án nếu các dependency test tương thích. Ví dụ cần `junit-jupiter`, `org.easymock:easymock` và `org.mockito:mockito-core` (thêm `mockito-junit-jupiter` khi dùng `MockitoExtension`). Chọn phiên bản theo Java runtime và dependency management/BOM đang áp dụng, **không trộn version tùy tiện chỉ để ví dụ biên dịch**.

Những class test trong bài được trình bày **tách biệt** để dễ đối chiếu. Đặt chúng vào các file test riêng hoặc cùng package test với model chung; tránh khai báo lại `PaidOrder`, `OutgoingEmail`, `MailGateway` và `PaidOrderEmailService` nhiều lần trong một package.

## 17. Bảng kiểm trước khi chọn hoặc chuyển framework

| Câu hỏi | Quyết định nên nêu rõ |
| --- | --- |
| Kịch bản có gì quan trọng? | Validation, consent, nội dung, kết quả, tác dụng phụ |
| Cần trả giá trị giả nào? | `consents.allowed(...)` và exception gateway nếu có |
| Có method `void` không? | `mail.send(...)` được ghi expectation ở EasyMock, verify ở Mockito |
| Điều gì **không được xảy ra**? | Không gửi khi consent=false hoặc input sai |
| Có cần kiểm tra đúng một lần không? | Chỉ khi tránh gửi trùng là một phần hợp đồng |
| Có cần thứ tự gọi không? | Chỉ nếu consent bắt buộc trước send, không vì thói quen |
| Dữ liệu có ổn định không? | Record bất biến → so sánh equals; metadata biến thiên → captor |
| Mock có được dùng lại giữa test không? | Nên tạo riêng từng test, không reset để tái sử dụng |
| Test có gọi provider thật không? | Unit test không; adapter/integration test được phân tầng riêng |
| Khi chuyển EasyMock sang Mockito có thiếu negative verify không? | Thêm `verifyNoInteractions`/`never` đúng phạm vi |

**Nguyên tắc chung:** EasyMock giúp biểu diễn “trước khi chạy, tôi mong những lời gọi nào”; Mockito giúp biểu diễn “tôi stub điều kiện đầu vào của dependency, chạy SUT rồi kiểm tra điều quan trọng đã xảy ra”. Không có thư viện nào tự quyết định điều gì là nghiệp vụ quan trọng thay người viết test.

## 18. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao EasyMock có bước `replay` còn Mockito thường không?

**Trả lời:** EasyMock ghi expectation trước khi chạy rồi chuyển mock từ chế độ record sang replay; Mockito không dùng chu trình hai trạng thái như vậy trong cách mock/stub/verify thông thường.

**Câu 2.** Với method `void MailGateway.send(...)`, hai framework cấu hình một lần gửi thành công thế nào?

**Trả lời:** EasyMock gọi `mail.send(expected)` khi record rồi `expectLastCall().once()`; Mockito thường không cần stub void, chỉ `verify(mail).send(expected)` sau khi chạy service.

**Câu 3.** Tại sao chuyển test EasyMock không có expectation gửi mail thành test Mockito chỉ `assertFalse(result)` là chưa đủ?

**Trả lời:** Vì Mockito mock mặc định cho phép lời gọi void chưa stub; service có thể gửi mail rồi trả false mà assertion vẫn đạt. Cần `verifyNoInteractions(mail)` để bảo vệ yêu cầu không gửi.

**Câu 4.** Có thể dùng `EasyMock.createNiceMock(...)` như cách tương đương với `Mockito.lenient()` không?

**Trả lời:** Không. Nice mock thay đổi cách EasyMock xử lý lời gọi ngoài expectation; lenient stubbing của Mockito nới lỏng kiểm tra liên quan đến stub, không phải cùng một chính sách.

**Câu 5.** Khi nào `Capture<OutgoingEmail>` của EasyMock và `ArgumentCaptor<OutgoingEmail>` của Mockito hữu ích hơn so sánh `equals()`?

**Trả lời:** Khi object có metadata biến thiên hoặc test cần assertion riêng từng trường nghiệp vụ. EasyMock khai báo capture trong record, Mockito thường capture ở verify.

**Câu 6.** `when(consents.allowed("C-7")).thenReturn(true)` có bảo đảm Mockito chỉ cho gọi đúng một lần không?

**Trả lời:** Không. Stub không giới hạn số invocation. Nếu số lần quan trọng, dùng `verify(consents, times(n)).allowed("C-7")`.

**Câu 7.** Có nên chuyển mọi EasyMock strict-order test thành Mockito `InOrder` không?

**Trả lời:** Không mặc định. Chỉ giữ ràng buộc thứ tự khi đó là hợp đồng. Nếu các thao tác độc lập có thể đổi thứ tự hợp lệ, `InOrder` làm test dễ vỡ.

**Câu 8.** Unit test dùng EasyMock hoặc Mockito có thể chứng minh email đã được khách hàng đọc không?

**Trả lời:** Không. Nó chứng minh cách service gọi cổng giả. Trạng thái gửi/giao/đọc phải được xác minh bằng contract/integration test hoặc tín hiệu provider thích hợp.

**Ghi nhớ:** Với **cùng một kịch bản** consent → tạo email → gửi, EasyMock thể hiện kỳ vọng qua `expect`/`expectLastCall` → `replay` → `verify`; Mockito thể hiện dữ liệu đầu vào giả qua `when` → chạy SUT → `verify`/`ArgumentCaptor`. Chỗ khác nhau đáng chú ý nhất là **EasyMock thường từ chối lời gọi không được kỳ vọng**, còn Mockito thông thường **cho phép lời gọi chưa stub** và đòi hỏi verification phủ định tường minh khi “không được gửi” là yêu cầu. Hãy giữ nguyên hợp đồng nghiệp vụ khi đổi thư viện, không sao chép độ nghiêm ngặt, số lần hay thứ tự nội bộ một cách máy móc. Test tốt không phải test có nhiều expectation nhất, mà là test phát hiện đúng lỗi nghiệp vụ và vẫn bền vững khi refactor.
