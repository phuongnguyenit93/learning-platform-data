# Di chuyển từng nhóm test và đối chiếu khả năng phát hiện lỗi

Một dự án Java tồn tại lâu năm có thể đồng thời sử dụng EasyMock, Mockito cũ, JUnit 4, PowerMock, helper tự viết và các fake in-memory. Khi chuyển sang Mockito hiện đại và JUnit Jupiter, mục tiêu **không chỉ là thay tên API để tất cả test tiếp tục xanh**. Mục tiêu quan trọng hơn là giữ lại — hoặc cải thiện — khả năng phát hiện **những lỗi nghiệp vụ cụ thể** mà các test cũ từng bảo vệ.

Ví dụ, EasyMock có thể báo lỗi khi một mock nhận lời gọi chưa được ghi kỳ vọng; nếu đổi sang Mockito rồi chỉ giữ `when(...).thenReturn(...)` và assertion trên kết quả, lời gọi ngoài dự kiến có thể bị bỏ sót. Ngược lại, một bài test cũ kiểm tra quá nhiều method helper hoặc thứ tự không thuộc hợp đồng có thể được đơn giản hóa mà **không giảm** khả năng phát hiện bug quan trọng.

Bài này thuộc chương **Công cụ khác và mã cũ** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Trọng tâm của module là dùng test double và Mockito để cô lập phụ thuộc trong Java unit test, từ stubbing, argument matcher, `verify` đến `ArgumentCaptor`; hiểu mock, stub, fake, spy và hạn chế test dễ vỡ khi refactor. Ta sẽ xây một quy trình **di chuyển theo từng nhóm nhỏ**, dùng cùng một SUT để so sánh EasyMock/JUnit 4 với Mockito/JUnit 5, lập ma trận lỗi chủ ý (*fault matrix*), diễn giải mutation testing và đặt tiêu chí hoàn tất dựa trên năng lực phát hiện lỗi chứ không dựa vào số lượng assertion.

## 1. “Test xanh” và “phát hiện lỗi” là hai điều khác nhau

Giả sử một service gửi email khi khách hàng đã đồng ý nhận. Test trước chuyển đổi kiểm tra:

- Nếu chưa đồng ý, **không gọi cổng gửi email**.
- Nếu đã đồng ý, gửi đúng người nhận và nội dung.
- Nếu gateway lỗi, service không báo thành công giả.

Sau chuyển đổi, một test chỉ còn:

```java
when(consents.allowed("C-7")).thenReturn(false);
assertEquals(NotificationResult.SKIPPED, service.notifyPaid(order));
```

Đoạn này có thể xanh ngay cả khi service **gọi `mail.send(...)` trái phép rồi vẫn trả `SKIPPED`**. Nó giữ lại assertion trên return value nhưng đã mất một khả năng phát hiện lỗi ở ranh giới tác dụng phụ.

Vì vậy cần phân biệt:

| Tiêu chí | Câu hỏi | Vì sao chưa đủ nếu đứng một mình? |
| --- | --- | --- |
| **Biên dịch** | Mã test còn tương thích với thư viện/JDK? | Code biên dịch không nói lên hành vi |
| **Test xanh** | Trên implementation hiện tại, test pass? | Test quá yếu cũng có thể pass |
| **Coverage** | Những dòng/nhánh nào đã được chạy? | Đi qua một nhánh không bảo đảm assertion sẽ phát hiện lỗi |
| **Mutation/fault detection** | Khi cố ý thay đổi một hành vi sai, test có thất bại đúng lý do? | Cần chọn lỗi đại diện, xử lý mutant tương đương và nhiễu |
| **Độ ổn định** | Chạy nhiều lần, song song và trên CI có nhất quán? | Test timing/race có thể ngẫu nhiên |
| **Khả năng bảo trì** | Refactor không đổi hợp đồng có làm test vỡ? | Test kiểm tra chi tiết nội bộ có thể quá giòn |

**Nguyên tắc cốt lõi:** di chuyển thành công khi cùng hợp đồng nghiệp vụ vẫn được bảo vệ, những lỗi đáng quan tâm vẫn bị phát hiện và test không phải chịu thêm ràng buộc triển khai vô ích.

## 2. Phân loại test cũ trước khi đụng vào mã

Không chuyển toàn bộ suite chỉ theo thứ tự file trong thư mục. Hãy lập **nhóm kiểm thử** theo mục tiêu, kỹ thuật mocking và mức độ rủi ro.

| Nhóm | Dấu hiệu trong mã cũ | Chiến lược ban đầu | Rủi ro khi chuyển |
| --- | --- | --- | --- |
| **A. Hàm thuần và value object** | Assertion đơn giản, không có mock | Giữ JUnit assertion; chưa cần Mockito | Thấp; dễ chuyển JUnit 4 → 5 |
| **B. Service với dependency qua constructor** | `createMock`, `expect`, `replay` | Chuyển sang Mockito `mock`, `when`, `verify` | Trung bình: mất negative verification |
| **C. Kiểm thử void side effect** | `expectLastCall`, `times`, strict mocks | Tách rõ “được phép gọi”, “không được gọi” | Cao nếu thao tác gửi tiền/email |
| **D. Mock theo thứ tự** | `createStrictMock`, strict control | Chỉ giữ `InOrder` khi thứ tự là hợp đồng | Dễ tạo test giòn |
| **E. Spy/partial mocking** | Partial mock, gọi method thật | Ưu tiên tách dependency; dùng `doReturn` đúng chỗ | Method thật có thể chạy lúc stubbing |
| **F. Static/constructor/private legacy** | PowerMock, global state, `new` bên trong SUT | Ưu tiên tạo seam hoặc di chuyển adapter | Cao: classloader, mock maker, lifecycle |
| **G. Async và thread** | `sleep`, timeout, callback, worker | Đồng bộ bằng `Future`/latch trước rồi verify | Flaky và rò rỉ task |
| **H. Spring/context test** | Runner cũ, context, mock bean | Tách unit test khỏi test wiring | Có thể thay nhầm bean |

Một nhóm có thể gồm nhiều file test nhưng nên tập trung vào **một contract hoặc một seam** đủ nhỏ để đo được. Không cần chọn đúng số file cố định; ưu tiên nhóm có ranh giới rõ, ít phụ thuộc, dễ chạy độc lập.

### Hồ sơ kiểm thử cho từng nhóm

Mỗi nhóm nên có phiếu ngắn:

```text
Nhóm: EMAIL-CONSENT
SUT: PaidOrderEmailService
Framework cũ: JUnit 4 + EasyMock
Framework đích: JUnit Jupiter + Mockito
Dependency được thay: ConsentPort, MailGateway
Hợp đồng:
- Input sai: không gọi dependency
- Consent=false: không gọi gateway
- Consent=true: gửi đúng payload đúng một lần
- Gateway ném lỗi: lỗi được truyền ra
Lỗi phải bắt được: F1, F2, F3, F4, F5, F6
Hạ tầng thật: không truy cập SMTP/HTTP
Điều chưa kiểm tra: deliverability thật, cấu hình provider
```

Đây là **tài liệu làm việc cho nhóm**, không phải file metadata mới của module. Nó giúp người review biết test bảo vệ điều gì trước khi thay cú pháp.

## 3. Chốt baseline trước khi chuyển

Trước khi sửa một nhóm, cần biết trạng thái thực của nhóm đó trong môi trường chạy có thể tái lập:

1. Ghi lại commit, JDK, dependency testing và lệnh chạy test nhóm.
2. Chạy riêng nhóm test cũ trên implementation hiện tại để có baseline pass/fail.
3. Phân loại test đỏ sẵn có: lỗi ứng dụng, test flaky, phụ thuộc môi trường, hay không còn hợp đồng đúng.
4. Ghi số lượt chạy lặp, thời gian và các lỗi phụ thuộc thứ tự nếu có.
5. Chỉ so sánh sau chuyển đổi với **cùng code nghiệp vụ và cùng dữ liệu**.

Nếu baseline đã đỏ, không gọi một bản Mockito mới xanh là “giữ nguyên khả năng phát hiện lỗi” khi chưa hiểu vì sao test cũ đỏ. Tương tự, test đỏ ngẫu nhiên không phải bằng chứng chắc chắn rằng framework mới phát hiện bug tốt hơn.

**Trong bước viết tài liệu này, các lệnh build/test được nêu để người học thực hành sau, không phải kết quả đã thực thi.** Tùy dự án dùng Maven/Gradle, cấu hình JUnit Platform/JUnit Vintage và plugin phù hợp với dependency hiện có.

## 4. Cùng một SUT: validation, consent và email

Để đối chiếu công bằng, ta sử dụng **một phiên bản mã sản xuất duy nhất** cho cả test cũ và test mới. Java 17 được dùng vì ví dụ có `record`.

```java
import java.util.Objects;

record PaidOrder(
    String orderId,
    String customerId,
    String recipientEmail,
    long amountVnd
) {}

record OutgoingMail(
    String recipient,
    String subject,
    String body
) {}

enum NotificationResult {
    SENT, SKIPPED
}

interface ConsentPort {
    boolean allowed(String customerId);
}

interface MailGateway {
    void send(OutgoingMail mail);
}

final class PaidOrderEmailService {
    private final ConsentPort consents;
    private final MailGateway gateway;

    PaidOrderEmailService(ConsentPort consents, MailGateway gateway) {
        this.consents = Objects.requireNonNull(consents);
        this.gateway = Objects.requireNonNull(gateway);
    }

    NotificationResult notifyPaid(PaidOrder order) {
        validate(order);

        if (!consents.allowed(order.customerId())) {
            return NotificationResult.SKIPPED;
        }

        gateway.send(new OutgoingMail(
            order.recipientEmail(),
            "Xác nhận thanh toán",
            "Đơn " + order.orderId()
                + " đã thanh toán " + order.amountVnd() + " VND"
        ));
        return NotificationResult.SENT;
    }

    private void validate(PaidOrder order) {
        if (order == null
                || order.orderId() == null
                || order.orderId().isBlank()
                || order.customerId() == null
                || order.customerId().isBlank()
                || order.recipientEmail() == null
                || order.recipientEmail().isBlank()
                || order.amountVnd() <= 0) {
            throw new IllegalArgumentException("Invalid paid order");
        }
    }
}

final class MailUnavailableException extends RuntimeException {
    MailUnavailableException(String message) {
        super(message);
    }
}
```

Fixture nghiệp vụ dùng chung:

```java
PaidOrder order = new PaidOrder(
    "O-42", "C-7", "buyer@example.test", 200_000L
);

OutgoingMail expected = new OutgoingMail(
    "buyer@example.test",
    "Xác nhận thanh toán",
    "Đơn O-42 đã thanh toán 200000 VND"
);
```

Hợp đồng service không hề biết EasyMock hay Mockito. Điều cần giữ khi chuyển test là:

- **Request sai:** `IllegalArgumentException` trước mọi lời gọi dependency.
- **Consent=false:** trả `SKIPPED`, không gọi gateway.
- **Consent=true:** trả `SENT`, gửi đúng email, đúng một lần.
- **Gateway lỗi:** không trả `SENT` giả; truyền exception.

Thứ tự **kiểm tra consent trước khi gửi** cũng được bảo vệ bởi nhánh consent=false, không nhất thiết phải viết một `InOrder` cho mọi test.

## 5. Baseline cũ: JUnit 4 + EasyMock trên nhánh thành công

Ví dụ test trước khi di chuyển:

```java
import org.easymock.EasyMock;
import org.junit.Test; // JUnit 4

import static org.junit.Assert.assertEquals;

public class LegacyPaidOrderSuccessTest {
    @Test
    public void sendsExpectedMail() {
        ConsentPort consents = EasyMock.createMock(ConsentPort.class);
        MailGateway gateway = EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingMail expected = new OutgoingMail(
            "buyer@example.test",
            "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(true).once();
        gateway.send(expected);
        EasyMock.expectLastCall().once();
        EasyMock.replay(consents, gateway);

        assertEquals(NotificationResult.SENT,
                     service.notifyPaid(order));

        EasyMock.verify(consents, gateway);
    }
}
```

Chu trình là **record → replay → act → verify**. EasyMock `createMock` thông thường kỳ vọng các invocation đúng những gì đã ghi; lời gọi ngoài expectation có thể gây lỗi ngay trong replay. Method `void` được record bằng lời gọi `gateway.send(expected)` rồi `expectLastCall().once()`.

**Điểm mạnh của test cũ:** kiểm tra payload và số lần gọi, không chỉ giá trị trả về. **Điểm yếu có thể có:** nếu expectation tương lai bị thêm cho log/metric/helper không thuộc hợp đồng, test sẽ dần khóa chặt vào cấu trúc nội bộ. Khi chuyển, giữ lại điểm mạnh nhưng xem lại những kỳ vọng thừa.

## 6. Bản mới: JUnit Jupiter + Mockito, giữ đúng oracle

Đây là phiên bản Mockito của **chính kịch bản thành công**, dùng `ArgumentCaptor` để quan sát dữ liệu đi qua ranh giới gửi mail:

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class MigratedPaidOrderSuccessTest {
    @Test
    void sendsExactlyOneMailWithBusinessFields() {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        when(consents.allowed("C-7")).thenReturn(true);

        assertEquals(NotificationResult.SENT,
                     service.notifyPaid(order));

        ArgumentCaptor<OutgoingMail> captor =
            ArgumentCaptor.forClass(OutgoingMail.class);
        verify(gateway, times(1)).send(captor.capture());

        OutgoingMail sent = captor.getValue();
        assertEquals("buyer@example.test", sent.recipient());
        assertEquals("Xác nhận thanh toán", sent.subject());
        assertEquals("Đơn O-42 đã thanh toán 200000 VND",
                     sent.body());
    }
}
```

So với bản EasyMock:

1. Không có bước `replay`.
2. `when(...).thenReturn(...)` chỉ stub giá trị consent, không tự đặt số lần phải gọi.
3. Gateway `void` không cần stub nếu kịch bản thành công; Mockito ghi nhận invocation.
4. `verify(gateway, times(1)).send(captor.capture())` bảo vệ **đúng một lần gửi**, đồng thời captor kiểm tra payload.
5. Không tự thêm `verifyNoMoreInteractions(consents, gateway)` vì không có yêu cầu cấm mọi method khác; nếu sau này có ràng buộc **không có thêm bất kỳ lần gửi** nào thì `times(1)` trên method `send` đã bảo vệ điểm đó.

**Tại sao không chỉ dùng `verify(gateway).send(expected)`?** Cách đó ngắn và phù hợp với DTO bất biến. Nhưng nếu service gửi **một email đúng và một email sai khác**, verification theo `expected` vẫn có thể đạt vì chỉ kiểm tra số lần khớp **đối số kỳ vọng**. Ở đây `times(1).send(captor.capture())` kiểm tra tổng số lần gọi `send`, kể cả payload khác, rồi assert nội dung. Đây là lựa chọn có chủ đích vì **không được gửi trùng** là hợp đồng.

Nếu `MailGateway` còn các method phụ không liên quan, test trên không cấm chúng; điều đó giúp giảm coupling với refactor.

## 7. Kịch bản consent=false: nơi dễ mất khả năng phát hiện lỗi

Đây thường là sai khác lớn nhất khi chuyển từ EasyMock strict-by-expectation sang Mockito mặc định.

### Trước: EasyMock không ghi kỳ vọng gửi

```java
import org.easymock.EasyMock;
import org.junit.Test;

import static org.junit.Assert.assertEquals;

public class LegacyPaidOrderDeniedTest {
    @Test
    public void doesNotSendWithoutConsent() {
        ConsentPort consents = EasyMock.createMock(ConsentPort.class);
        MailGateway gateway = EasyMock.createMock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        EasyMock.expect(consents.allowed("C-7"))
            .andReturn(false);
        // Không có expectation cho gateway.send(...).
        EasyMock.replay(consents, gateway);

        assertEquals(NotificationResult.SKIPPED,
            service.notifyPaid(new PaidOrder(
                "O-42", "C-7", "buyer@example.test", 200_000L
            )));

        EasyMock.verify(consents, gateway);
    }
}
```

Với mock thông thường, nếu SUT gọi `gateway.send(...)` trái phép, EasyMock có thể báo unexpected invocation ngay trong lúc replay. Test không cần viết riêng một lời gọi phủ định cho method ấy.

### Bản chuyển đổi thiếu: chỉ giữ assertion

```java
when(consents.allowed("C-7")).thenReturn(false);

assertEquals(NotificationResult.SKIPPED,
             service.notifyPaid(order));

// Sai sót: không xác minh gateway chưa được gọi.
```

Đoạn mã trên giả định mock và SUT đã được khởi tạo. Một implementation sai **gửi mail rồi trả SKIPPED** có thể vẫn khiến test xanh, vì method `void` chưa stub trên Mockito mock mặc định không tự làm test thất bại.

### Sau: Mockito có negative verification tường minh

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class MigratedPaidOrderDeniedTest {
    @Test
    void doesNotTouchGatewayWithoutConsent() {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        when(consents.allowed("C-7")).thenReturn(false);

        assertEquals(NotificationResult.SKIPPED,
            service.notifyPaid(new PaidOrder(
                "O-42", "C-7", "buyer@example.test", 200_000L
            )));

        verifyNoInteractions(gateway);
    }
}
```

`verifyNoInteractions(gateway)` là **oracle** cho yêu cầu “không chạm cổng gửi nếu không được đồng ý”. Nếu hợp đồng chỉ cấm `send` nhưng cho phép `gateway.healthCheck()`, có thể chọn `verify(gateway, never()).send(any())` thay vì cấm mọi tương tác. Chọn theo ý nghĩa thật; không sao chép độ nghiêm ngặt của EasyMock một cách máy móc.

## 8. Input sai: không được gọi bất kỳ dependency nào

Với `amountVnd = 0`, service biết ngay request không hợp lệ; không cần hỏi consent hay gửi email. Bản Mockito mới nên diễn đạt cả **quyết định từ chối** và **không tác dụng phụ**:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class MigratedPaidOrderInvalidTest {
    @Test
    void invalidAmountStopsBeforeAnyDependency() {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        assertThrows(IllegalArgumentException.class,
            () -> service.notifyPaid(new PaidOrder(
                "O-42", "C-7", "buyer@example.test", 0L
            )));

        verifyNoInteractions(consents, gateway);
    }
}
```

Kịch bản này **không cần bất kỳ stub nào**. Nếu di chuyển hàng loạt mà giữ `when(consents.allowed(...)).thenReturn(true)` trong `@BeforeEach` của mọi test, các nhánh invalid sẽ không dùng stub ấy. Với `STRICT_STUBS`, Mockito có thể báo `UnnecessaryStubbingException`. Cách sửa nên là **bỏ stub thừa hoặc chuyển vào đúng test**, không dùng `lenient()` toàn lớp để che vấn đề.

### JUnit 5 parameterized tests thay cho nhiều case trùng cấu trúc

Sau khi bảo toàn hành vi, có thể gom những trường hợp input sai **cùng oracle**:

```java
import java.util.stream.Stream;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.Arguments;
import org.junit.jupiter.params.provider.MethodSource;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class MigratedInvalidInputsTest {
    static Stream<Arguments> invalidOrders() {
        return Stream.of(
            Arguments.of("null request", (PaidOrder) null),
            Arguments.of("blank orderId",
                new PaidOrder(" ", "C-7",
                    "buyer@example.test", 200_000L)),
            Arguments.of("missing customer",
                new PaidOrder("O-42", "",
                    "buyer@example.test", 200_000L)),
            Arguments.of("zero amount",
                new PaidOrder("O-42", "C-7",
                    "buyer@example.test", 0L)),
            Arguments.of("missing recipient",
                new PaidOrder("O-42", "C-7",
                    null, 200_000L))
        );
    }

    @ParameterizedTest(name = "{0}")
    @MethodSource("invalidOrders")
    void rejectsBeforeCallingPorts(
        String scenario, PaidOrder order
    ) {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);

        assertThrows(IllegalArgumentException.class,
            () -> new PaidOrderEmailService(consents, gateway)
                .notifyPaid(order));

        verifyNoInteractions(consents, gateway);
    }
}
```

Ở dự án thật, cần `junit-jupiter-params` nếu dùng parameterized test. Không nên hợp nhất các case có **oracle khác nhau** chỉ để giảm số test: nhánh consent=false cần hỏi consent, còn input sai không được hỏi.

## 9. Gateway ném lỗi: giữ nguyên failure mode

Khi gateway gửi mail ném `MailUnavailableException`, service hiện tại **truyền lỗi ra ngoài**; nó không tự ý báo `SENT` hoặc retry một cách không kiểm soát.

### EasyMock: expectation cho method void

```java
EasyMock.expect(consents.allowed("C-7")).andReturn(true);

gateway.send(expected);
EasyMock.expectLastCall().andThrow(
    new MailUnavailableException("Mail provider unavailable")
);

EasyMock.replay(consents, gateway);

assertThrows(MailUnavailableException.class,
    () -> service.notifyPaid(order));

EasyMock.verify(consents, gateway);
```

Đoạn minh họa EasyMock giả định `consents`, `gateway`, `service`, `order` và `expected` đã khởi tạo; `assertThrows` cần import của JUnit 4.13+ hoặc JUnit Jupiter tùy test cũ. Trong bản JUnit 4 lâu hơn, có thể kiểm tra exception bằng cấu trúc tương ứng với phiên bản hiện tại của dự án.

### Mockito: dùng `doThrow` cho method void

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class MigratedMailFailureTest {
    @Test
    void exposesGatewayFailure() {
        ConsentPort consents = mock(ConsentPort.class);
        MailGateway gateway = mock(MailGateway.class);
        PaidOrderEmailService service =
            new PaidOrderEmailService(consents, gateway);

        PaidOrder order = new PaidOrder(
            "O-42", "C-7", "buyer@example.test", 200_000L
        );
        OutgoingMail expected = new OutgoingMail(
            "buyer@example.test",
            "Xác nhận thanh toán",
            "Đơn O-42 đã thanh toán 200000 VND"
        );

        when(consents.allowed("C-7")).thenReturn(true);
        doThrow(new MailUnavailableException("Mail provider unavailable"))
            .when(gateway).send(expected);

        assertThrows(MailUnavailableException.class,
            () -> service.notifyPaid(order));
    }
}
```

Với Mockito, method `void` không dùng cú pháp `when(gateway.send(...))`. Ngoài `assertThrows`, nếu cần bảo vệ đúng dữ liệu đã cố gửi, có thể `verify(gateway).send(expected)`. Tuy nhiên, không cần verify lại mọi helper chỉ để làm test “chặt hơn”.

**Chú ý:** timeout của nhà cung cấp không chứng minh email chưa được nhận. Test đơn vị chỉ kiểm tra chính sách xử lý exception của service, không chứng minh kết quả giao mail thật.

## 10. Ma trận lỗi chủ ý để so sánh khả năng phát hiện

Trước khi xóa test cũ, hãy thống nhất một **bộ sai lệch giả định** (*faults*) đại diện cho rủi ro nghiệp vụ. Mỗi dòng mô tả một cách implementation có thể bị hỏng và test nào **phải thất bại** nếu lỗi đó được tạo ra.

| Mã | Sai lệch cố ý trong SUT | Test/Oracle mong đợi phát hiện | Hậu quả nếu lọt |
| --- | --- | --- | --- |
| **F1** | Bỏ validation cho amount bằng 0 | `invalidAmountStopsBeforeAnyDependency`: exception và không tương tác | Thông báo cho đơn không hợp lệ |
| **F2** | Consent=false nhưng vẫn gọi `gateway.send(...)` | `doesNotTouchGatewayWithoutConsent`: `verifyNoInteractions` | Gửi email không có quyền |
| **F3** | Gửi tới email khác request | `sendsExactlyOneMailWithBusinessFields`: captor assert recipient | Gửi nhầm người |
| **F4** | Đổi mã đơn hoặc số tiền trong body | Test thành công assert body | Thông báo sai dữ liệu |
| **F5** | Gọi `gateway.send` hai lần với payload khác nhau | `times(1)` trên **toàn bộ method send** | Gửi trùng |
| **F6** | Bỏ lời gọi `send` nhưng vẫn trả `SENT` | `verify(gateway, times(1))` | Báo đã gửi dù chưa gửi |
| **F7** | Nuốt exception của gateway rồi trả `SENT` | `assertThrows(MailUnavailableException.class, ...)` | Che lỗi vận chuyển |
| **F8** | Khi request sai vẫn hỏi consent trước khi ném lỗi | `verifyNoInteractions(consents, gateway)` | I/O không cần thiết, sai thứ tự validation |
| **F9** | Gọi thêm helper thuần túy không đổi kết quả | Thường **không cần test thất bại** | Đây có thể là refactor hợp lệ |

Các dòng F1–F8 là **mục tiêu phát hiện lỗi**; F9 là **bài kiểm tra độ bền khi refactor**. Nếu một test thất bại vì F9, đó không hẳn là thành công — nó có thể đang bám vào chi tiết triển khai.

### Mẫu ghi kết quả thật sau khi chạy

| Fault | Test cũ có bắt? | Test mới có bắt? | Kết luận |
| --- | --- | --- | --- |
| F1 | Chưa đo | Chưa đo | Đánh giá sau khi tạo lỗi kiểm soát |
| F2 | Chưa đo | Chưa đo | Đặc biệt quan trọng khi đổi EasyMock → Mockito |
| F3 | Chưa đo | Chưa đo | Kiểm tra đúng địa chỉ người nhận |
| F4 | Chưa đo | Chưa đo | Kiểm tra body |
| F5 | Chưa đo | Chưa đo | Kiểm tra duplicate với payload khác nhau |
| F6 | Chưa đo | Chưa đo | Kiểm tra thiếu side effect |
| F7 | Chưa đo | Chưa đo | Kiểm tra exception |
| F8 | Chưa đo | Chưa đo | Kiểm tra validation trước I/O |

**Không điền “đã phát hiện” dựa trên suy đoán.** Cần chạy test thực tế với từng sai lệch hoặc dùng mutation tool phù hợp rồi ghi bằng chứng. Bài học này thiết kế phương pháp và ví dụ; không giả định những kiểm thử đó đã được thực thi.

## 11. Tạo lỗi kiểm soát như thế nào mà không làm bẩn nhánh chính?

Cách thủ công an toàn là dùng **nhánh hoặc worktree tạm dành riêng cho thí nghiệm**, chỉ thay một hành vi rồi chạy cả hai nhóm test, ghi kết quả và khôi phục code trước thử nghiệm tiếp theo.

Một số biến thể SUT **cố ý sai** để hình dung:

```java
// F2: Sai - gửi dù consent không được phép:
if (!consents.allowed(order.customerId())) {
    gateway.send(new OutgoingMail(
        order.recipientEmail(), "Xác nhận thanh toán", "Không nên gửi"
    ));
    return NotificationResult.SKIPPED;
}

// F3: Sai - gửi nhầm người:
gateway.send(new OutgoingMail(
    "other@example.test", "Xác nhận thanh toán", body
));

// F5: Sai - gửi thêm một thông báo khác:
gateway.send(expected);
gateway.send(new OutgoingMail(
    "other@example.test", "Xác nhận thanh toán", body
));

// F6: Sai - bỏ send rồi báo thành công:
return NotificationResult.SENT;
```

Đây là **các đoạn minh họa thay thế**, không phải code để ghép liên tiếp vào implementation đúng. Chúng dùng biến `body`, `expected` trong ngữ cảnh giả định của từng thí nghiệm. Một lần thử chỉ nên áp dụng **một sai lệch**.

Quy trình thí nghiệm:

1. Lưu commit gốc, test baseline xanh.
2. Tạo một mutant F1…F8.
3. Chạy **cùng phạm vi** test cũ rồi test mới với mutant đó.
4. Đánh dấu `KILLED` khi test fail do đúng hành vi đã thay; `SURVIVED` khi test pass; `ERROR/INCONCLUSIVE` khi build, môi trường hoặc timing không cho kết luận.
5. Khôi phục implementation chuẩn rồi mới thử mutant kế tiếp.
6. Nếu test mới bỏ lọt mutant mà test cũ bắt, sửa oracle test mới trước khi xóa test cũ.
7. Nếu test cũ fail với một thay đổi hợp lệ không thuộc hợp đồng, xem xét loại ràng buộc thừa trong bản mới.

**Không đưa mutant cố ý sai vào nhánh production hoặc chia sẻ cùng lúc cho đồng đội mà không có cách ly rõ.** Đây là công cụ đánh giá test, không phải một thay đổi tính năng.

## 12. Mutation testing tự động: hữu ích nhưng không phải đáp án duy nhất

Các công cụ mutation testing Java như **PIT (PITest)** có thể tự thay một số cấu trúc mã, ví dụ điều kiện, giá trị trả về hoặc toán tử, rồi chạy test để xem mutant có bị phát hiện không. Đây là cách bổ sung cho fault matrix thủ công.

Một cách hiểu kết quả:

- **Killed:** mutant khiến ít nhất một test thất bại vì hành vi biến đổi.
- **Survived:** mutant vẫn pass; có thể thiếu assertion, thiếu kịch bản hoặc mutant không đổi hành vi trên các input đang test.
- **No coverage:** phần mã bị thay chưa được chạy bởi nhóm test trong phạm vi đánh giá.
- **Timed out / error:** cần đọc nguyên nhân; có thể là mutant làm treo, lỗi test hạ tầng hoặc vấn đề thực thi, không nên mặc định tính là thắng về chất lượng.
- **Equivalent mutant:** biến đổi cú pháp nhưng **không làm đổi hành vi quan sát được** trong ngữ nghĩa được xét; không thể yêu cầu test hợp lý phải giết mọi mutant tương đương.

Mutation score thường tính theo số mutant bị giết trên tập mutant đủ điều kiện, nhưng **không phải một thước đo tuyệt đối**. Nếu đổi tập class được kiểm tra, bộ mutator, phạm vi test hoặc cách loại mutant, hai tỷ lệ trước/sau sẽ không còn so sánh trực tiếp.

### Cách dùng trong một đợt di chuyển

1. Giữ nguyên code sản xuất.
2. Chọn đúng class nghiệp vụ và nhóm test của đợt.
3. Chạy cùng cấu hình mutation với **bộ test cũ** và **bộ test mới** ở các lần đánh giá riêng.
4. So sánh **mutant cụ thể nào sống sót hoặc bị giết**, không chỉ nhìn một con số phần trăm.
5. Đối chiếu kết quả với F1–F8: tool có thể không tạo ra đúng sai lệch “gửi nhầm người” hoặc “gửi thêm lần thứ hai”.
6. Bổ sung fault thủ công hoặc test chuyên biệt cho các rủi ro nghiệp vụ mà bộ mutator không thể biểu diễn.

**Quan trọng:** mutation testing chạy bằng plugin/tool chỉ nên được cấu hình trong môi trường phù hợp về dependency, hiệu năng và cách ly. Nó **không** thay việc review xem assertion có đúng hợp đồng hay không; và không phải nhiệm vụ chạy trong bước soạn Markdown này.

## 13. Từ EasyMock sang Mockito: các khác biệt phải rà kỹ

| Trường hợp cũ | Nếu chuyển máy móc sang Mockito | Cách giữ khả năng phát hiện |
| --- | --- | --- |
| Không ghi expectation cho method void bị cấm | Mockito mặc định cho lời gọi void trôi qua | `verifyNoInteractions(mock)` hoặc `never()` đúng phạm vi |
| EasyMock `expect(...).once()` | `when(...).thenReturn(...)` không giới hạn số lần | `verify(mock, times(1))` **nếu số lần là hợp đồng** |
| EasyMock strict control qua nhiều mock | Mockito verify riêng lẻ không xác minh thứ tự | `InOrder` **chỉ nếu thứ tự quan trọng** |
| EasyMock capture dùng khi record | Mockito capture ở verify sau khi gọi SUT | `ArgumentCaptor` và assertion trường nghiệp vụ |
| Nice mock cho phép gọi ngoài expectation | Mockito mock mặc định cũng linh hoạt nhưng semantics khác | So sánh kết quả test, không coi nice = lenient |
| Expectation ghi ở setup cho mọi nhánh | Stub Mockito không dùng sẽ bị strictness cảnh báo | Chuyển stub về test thật sự cần |
| Static/constructor mock legacy | API/cơ chế instrument có khác biệt | Ưu tiên tiêm dependency; nếu cần scoped mock thì đóng đúng hạn |
| `@RunWith` JUnit 4 | Chép nguyên sang JUnit Jupiter không còn cơ chế runner | Dùng extension phù hợp hoặc chạy Vintage giai đoạn chuyển tiếp |

**Điểm đối xứng quan trọng:** có những kiểm tra của EasyMock cũ cần **chuyển thành negative verify rõ ràng**; nhưng có những ràng buộc EasyMock cũ chỉ là kỹ thuật ghi kỳ vọng, không cần mang sang Mockito nếu không nằm trong hợp đồng nghiệp vụ.

## 14. Strict stubbing giúp gì và không giúp gì khi di chuyển?

JUnit Jupiter và `MockitoExtension` có thể quản lý các mock và strictness:

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class MigratedWithExtensionTest {
    @Mock
    ConsentPort consents;

    @Mock
    MailGateway gateway;

    // Các @Test chỉ stub những gì kịch bản cần.
}
```

`STRICT_STUBS` có thể phát hiện:

- **`UnnecessaryStubbingException`:** stub được khai báo nhưng không được dùng.
- **`PotentialStubbingProblem`:** trong một số ngữ cảnh, invocation có đối số khác với stubbing đã khai báo; detection có tính heuristic.
- Hỗ trợ xử lý lời gọi đã khớp stub khi dùng `verifyNoMoreInteractions`.

Nó **không** biến Mockito thành EasyMock strict mock. Một lời gọi `gateway.send(...)` không stub có thể vẫn không gây lỗi nếu không có assertion hoặc verification phù hợp. Vì vậy, `verifyNoInteractions(gateway)` trên nhánh consent=false vẫn cần thiết, ngay cả khi bật `STRICT_STUBS`.

### Cách xử lý stub thừa

Ví dụ ở `@BeforeEach`:

```java
@BeforeEach
void setUp() {
    when(consents.allowed("C-7")).thenReturn(true);
}
```

Khi test input sai, service không gọi consent, nên stub trên không được dùng. **Không vội dùng `lenient()` để che lỗi**. Tốt hơn là chỉ đặt stub trong test thành công hoặc test cần consent. Nếu nhóm legacy có fixture buộc phải giữ stub tùy chọn, `lenient()` trên đúng một stub có thể là biện pháp chuyển tiếp có giải thích, không phải trạng thái đích.

## 15. Rà soát spy và code khó mock ở hệ thống cũ

Một số nhóm test legacy dùng partial mock để vượt qua thiết kế khó tiêm dependency. Để tránh test mới chạy tác dụng phụ thật:

```java
// Spy có thể chạy method thật ngay trong giai đoạn stubbing:
// when(spyClient.fetch()).thenReturn(fakeValue);

// Nếu buộc dùng spy, doReturn tránh chạy fetch() khi thiết lập:
// doReturn(fakeValue).when(spyClient).fetch();
```

Tuy nhiên, `doReturn` chỉ tránh chạy method **đang stub**; những method khác của spy chưa stub vẫn có thể thực thi thật. Không spy HTTP client/SMTP/database thật chỉ để tránh refactor constructor. Ưu tiên tạo **seam**:

```java
interface MailGateway {
    void send(OutgoingMail mail);
}

// SUT nhận MailGateway qua constructor.
// Adapter production gọi SDK ngoài; test chỉ mock MailGateway.
```

Khi test cũ dùng PowerMock để chặn static, constructor hoặc method khó thay, hãy phân loại:

- **Có thể thay bằng injected port?** Ưu tiên tách dependency.
- **Phải mock static/constructor tạm thời?** Dùng API Mockito được hỗ trợ bởi phiên bản đang chọn, chẳng hạn `mockStatic`/`mockConstruction`, trong `try-with-resources`.
- **Liên quan thread bất đồng bộ?** Scope static/constructor mock có thể gắn với thread tạo scope, không tự áp dụng cho worker thread.
- **Có logic private không?** Kiểm thử hành vi công khai của SUT thay vì ép test truy cập method private.

Đừng giả định thay PowerMock bằng Mockito là một phép đổi import đơn giản. Có thể có hạn chế JDK, instrumentation, mock maker, module access hoặc mockability của một số kiểu; cần thử nghiệm trong nhóm nhỏ trước.

## 16. Di chuyển test bất đồng bộ mà không tăng flaky

Một test cũ có thể dùng:

```java
service.startAsync();
Thread.sleep(100);
EasyMock.verify(listener);
```

Nó có hai vấn đề:

1. 100 ms có thể chưa đủ trên CI chậm.
2. `sleep` không chứng minh task đã hoàn thành; verifier có thể chạy khi worker đang xử lý.

Nếu SUT trả `Future`:

```java
Future<?> task = service.startAsync();
task.get(1, TimeUnit.SECONDS);
verify(listener).onCompleted("O-42");
```

Trong đoạn minh họa, `verify` là Mockito verification khi test mới được viết bằng Mockito; `service`, `listener` và kiểu trả về `Future` phải được định nghĩa phù hợp API thực tế. Chờ completion trước rồi verify thường đáng tin hơn dùng delay.

Nếu SUT chỉ fire-and-forget và không có completion handle, `verify(listener, timeout(500)).onCompleted("O-42")` có thể dùng để đợi invocation. Nhưng **`timeout(...).times(1)` có thể pass sớm**, bỏ sót duplicate đến sau. Nếu cần chính xác số lời gọi đến cuối cửa sổ, cân nhắc `after(...).times(1)` hoặc tốt hơn là chờ lifecycle worker hoàn tất rồi dùng verification thông thường.

Mọi test có executor/thread riêng phải dọn tài nguyên trong `finally` hoặc cơ chế lifecycle phù hợp; không để worker tiếp tục gọi mock sau khi test kết thúc.

## 17. JUnit 4 và JUnit 5: chuyển runner, rule và assertion có kiểm soát

Trong một dự án lớn, không nhất thiết phải chuyển **framework mocking** và **framework test runner** cho mọi file cùng lúc.

| Nội dung cũ | Phương án ở JUnit Jupiter | Điểm cần kiểm tra |
| --- | --- | --- |
| `org.junit.Test` | `org.junit.jupiter.api.Test` | Import đúng package |
| `@Before`/`@After` | `@BeforeEach`/`@AfterEach` | Khởi tạo/teardown theo từng test |
| `@RunWith(MockitoJUnitRunner.class)` | `@ExtendWith(MockitoExtension.class)` | Cơ chế khởi tạo `@Mock`/`@Captor` và strictness |
| `@Rule ExpectedException` | `assertThrows(...)` | Kiểu exception và điều kiện nhánh lỗi |
| `@RunWith(Parameterized.class)` | `@ParameterizedTest` và source phù hợp | Mỗi case nhận mock/fixture sạch |
| Test dùng JUnit 4 chạy dưới JUnit Platform | Có thể cần Vintage engine khi chuyển tiếp | Không bỏ sót test cũ trong discovery |
| Static/constructor mocking cũ | Mockito scoped mocking hoặc seam injection | Đóng scope và kiểm tra compatibility |

Một chiến lược an toàn:

1. Đảm bảo **test cũ vẫn được discovery và chạy** trong giai đoạn chuyển tiếp.
2. Tạo test Mockito/JUnit 5 song song cho **một nhóm**, không xóa test cũ ngay.
3. So sánh khả năng bắt lỗi và tính ổn định.
4. Xóa test cũ trong cùng commit/PR với bằng chứng nhóm mới thay thế.
5. Sau khi không còn test JUnit 4 của dự án, mới cân nhắc dọn Vintage/dependency cũ theo quy trình dependency management.

**Không dùng việc số lượng test được report tăng/giảm làm tiêu chí duy nhất.** JUnit 4 và Jupiter có cách báo parameterized case khác nhau; số test case hiển thị có thể đổi dù kịch bản nghiệp vụ không đổi.

## 18. Các nhóm test cần giữ khác biệt giữa unit và integration

Legacy suite thường gọi tất cả là “unit test” dù một số test khởi tạo Spring context, dùng database in-memory, HTTP stub hoặc message broker thật.

| Tầng | Nên chuyển/kiểm tra gì? | Điều không được kết luận |
| --- | --- | --- |
| **Pure unit test** | Logic của SUT với mock port qua constructor | Không chứng minh wiring Spring |
| **Spring wiring test** | Qualifier, bean name, override đúng bean | Mock bean không chứng minh hạ tầng thật |
| **Adapter contract test** | Map dữ liệu, HTTP request/response, lỗi provider | Không đồng nghĩa end-to-end delivery |
| **Integration test** | Transaction, DB, broker, tính tương thích thật | Không cần verify mọi lời gọi nội bộ |

Ví dụ, một test chuyển từ Spring `@MockBean` cũ sang `@MockitoBean` mới cần kiểm tra **bean đang được SUT dùng** thực sự là bean bị override. Việc tạo một field Mockito mock thành công chưa đủ, đặc biệt khi context có nhiều implementation cùng interface. API cụ thể phụ thuộc phiên bản Spring Test/Spring Boot; không nên chuyển annotation theo thói quen mà không đọc cấu hình đang dùng.

## 19. Quy trình chuyển theo từng nhóm và cổng kiểm soát

```mermaid
flowchart TD
    A["Chọn một nhóm test theo hợp đồng"] --> B["Chạy baseline test cũ"]
    B --> C["Ghi contract + fault matrix"]
    C --> D["Tạo test mới trên cùng SUT"]
    D --> E["Chạy old và new với implementation chuẩn"]
    E --> F{"Cùng pass ổn định?"}
    F -- "Không" --> G["Sửa fixture, lifecycle, hoặc hiểu lại contract"]
    G --> D
    F -- "Có" --> H["Thử mutant/fault có kiểm soát"]
    H --> I{"New có giữ lỗi old bắt được?"}
    I -- "Không" --> J["Bổ sung oracle/negative verification"]
    J --> H
    I -- "Có" --> K["Review over-verification và test flaky"]
    K --> L["Merge một nhóm; dọn test cũ"]
    L --> M["Chọn nhóm kế tiếp"]
```

### Cổng 1 — Đủ dữ liệu để bắt đầu

- Nhóm có SUT, dependency và hợp đồng nghiệp vụ rõ.
- Baseline của test cũ đã được hiểu; test đỏ tồn tại không bị giấu.
- Có test command phù hợp để chạy riêng nhóm.
- Không yêu cầu sửa đồng thời hàng chục thư viện ngoài phạm vi.

### Cổng 2 — Tương đương hành vi trong implementation đúng

- Test mới xanh với cùng SUT và dữ liệu.
- Nhánh thành công, từ chối, exception và tác dụng phụ quan trọng đều có oracle.
- Không gọi mạng/database thật từ unit test.
- Không nhân bản fixture hoặc khởi tạo Mockito annotation hai lần.

### Cổng 3 — Năng lực phát hiện lỗi

- Với fault thuộc nhóm, mutant đáng quan tâm gây thất bại đúng lý do.
- Nếu test cũ bắt được F2 mà test mới không bắt, **không xóa test cũ**.
- Nếu test cũ hỏng do helper đổi tên nhưng không có bug nghiệp vụ, bản mới **có thể bỏ kiểm tra đó**.
- Không tính mutant tương đương hoặc lỗi hạ tầng ngẫu nhiên là thắng lợi chất lượng.

### Cổng 4 — Sẵn sàng đưa vào CI

- Test chạy ổn định ở nhiều lần lặp và dưới chế độ song song mà dự án hỗ trợ.
- Resource, static mock, construction mock và executor được đóng đúng phạm vi.
- Dependency/JUnit engine còn lại không khiến nhóm test bị bỏ qua.
- Review đã chấp nhận xóa test cũ và hiểu giới hạn của test mới.

Sau cổng 4, chỉ **nhóm đó** được coi là hoàn thành. Không suy luận toàn bộ dự án đã chuyển chỉ từ thành công một nhóm.

## 20. Theo dõi tiến độ bằng bằng chứng thay vì đếm file

Một bảng theo dõi có thể ghi:

| Nhóm | Baseline | Oracle chính | Fault cần bắt | Bằng chứng mới | Trạng thái |
| --- | --- | --- | --- | --- | --- |
| Input validation | Chưa chạy | Exception + no interactions | F1, F8 | Chưa đo | Chưa kết luận |
| Consent và side effect | Chưa chạy | SKIPPED + cấm gửi | F2 | Chưa đo | Chưa kết luận |
| Gửi email thành công | Chưa chạy | SENT + đúng payload, đúng một lần | F3–F6 | Chưa đo | Chưa kết luận |
| Gateway exception | Chưa chạy | Exception không bị nuốt | F7 | Chưa đo | Chưa kết luận |
| Static/legacy hard-to-mock | Chưa chạy | Hành vi public, scope cleanup | Do nhóm chọn | Chưa đo | Chưa kết luận |
| Async workflow | Chưa chạy | Completion + đúng ranh giới | Do nhóm chọn | Chưa đo | Chưa kết luận |

Khi chạy thật, thay “Chưa đo” bằng commit/test run và kết quả quan sát được. Đây là **mẫu báo cáo**, không phải số liệu thực nghiệm. Nếu nhóm có thêm fault ngoài F1–F8, thêm dòng tương ứng thay vì ép tất cả vào cùng ma trận minh họa.

### Chỉ số theo dõi hữu ích

- **Số nhóm đã qua cổng**, không chỉ số test file đã chuyển.
- **Tỷ lệ fault quan trọng được bắt** trên một tập lỗi cố định và có giải thích.
- **Thời gian chạy + flaky rate** của nhóm.
- **Số test cũ cần giữ** vì chưa có oracle tương đương.
- **Số ràng buộc implementation được loại bỏ** mà không mất khả năng phát hiện lỗi.
- **Số dependency legacy có thể gỡ** sau khi toàn bộ người dùng của chúng đã chuyển.

Không đặt chỉ tiêu “mutation score phải luôn tăng” nếu phạm vi, tập mutant hoặc chiến lược test đã thay đổi. Cần so sánh trên một mẫu cố định và đọc những trường hợp cụ thể.

## 21. Rủi ro khi chạy song song test cũ và mới

Trong giai đoạn chuyển tiếp, hai nhóm test có thể cùng tồn tại. Điều đó an toàn nếu chúng **độc lập và không có tác dụng phụ**. Các nguồn xung đột thường gặp:

1. **Static/global state:** test cũ thay singleton hoặc system property mà không restore.
2. **Mockito static/constructor scope:** thiếu `close()` nên test sau bị intercept sai.
3. **Thread/executor còn sống:** worker của test cũ gọi mock sau khi test mới đã bắt đầu.
4. **Dữ liệu cố định chung:** hai test ghi cùng database/file/queue.
5. **Spring context cache:** nhiều test override bean theo cấu hình khác nhau, phải hiểu context isolation.
6. **JUnit discovery không hoàn chỉnh:** bỏ Vintage quá sớm khiến test JUnit 4 biến mất khỏi kết quả chạy.

Không được coi “suite mới xanh nhanh hơn” là thành công nếu một phần test cũ không được discovery hoặc bị skip. Nên đối chiếu **số case thực sự được chạy**, danh sách test bị skip và báo cáo lỗi trước/sau ở cấp nhóm.

## 22. Bài tập đọc diff và đánh giá test mới

### Bài tập A — Mockito test thiếu negative verification

```java
when(consents.allowed("C-7")).thenReturn(false);
assertEquals(NotificationResult.SKIPPED,
             service.notifyPaid(order));
```

**Câu hỏi:** Fault F2 (gửi mail dù consent=false rồi trả SKIPPED) có bị phát hiện chắc chắn không?

**Đáp án:** Không. Vì gateway mock `void` không mặc nhiên ném lỗi khi bị gọi, test có thể pass. Thêm `verifyNoInteractions(gateway)` khi yêu cầu là không được chạm tới cổng gửi.

### Bài tập B — Chỉ verify payload đúng một lần theo matcher quá hẹp

```java
verify(gateway).send(expected);
```

**Câu hỏi:** Nếu SUT gửi `expected` một lần và gửi thêm **một email khác**, dòng verify có phát hiện F5 không?

**Đáp án:** Không chắc. Verification ở đây chỉ đếm invocation **khớp `expected`**; lời gọi `send(otherEmail)` có thể vẫn tồn tại. Nếu hợp đồng là **chỉ một email được gửi tổng cộng**, dùng `verify(gateway, times(1)).send(captor.capture())` rồi kiểm tra payload, hoặc thêm verification thích hợp về không còn lần `send` khác.

### Bài tập C — Stub dùng chung gây lỗi strictness

```java
@BeforeEach
void setUp() {
    when(consents.allowed("C-7")).thenReturn(true);
}
```

**Câu hỏi:** Test request `null` không gọi consent; làm gì khi `STRICT_STUBS` báo unused stubbing?

**Đáp án:** Chuyển stub về test cần consent. Không tắt `STRICT_STUBS` cho cả lớp chỉ để né thiết lập thừa.

### Bài tập D — Mutation score tăng nhưng test trở nên giòn

Sau khi chuyển, nhóm test mới verify chính xác thứ tự tất cả helper nội bộ; mutation score tăng nhẹ, nhưng refactor an toàn làm nhiều test thất bại.

**Câu hỏi:** Có nên mặc định giữ mọi verification này không?

**Đáp án:** Không. Xem lại hợp đồng quan sát được. Lỗi nghiệp vụ nào bị bắt thêm? Nếu chỉ bắt sự đổi thứ tự của hai helper độc lập, đó có thể không phải cải thiện thực chất. Chọn oracle phù hợp và ghi quyết định trong review.

### Bài tập E — Test cũ bị bỏ discovery

Sau khi thêm JUnit Platform và viết test Jupiter, báo cáo hiển thị ít test hơn trước, tất cả còn lại đều xanh.

**Câu hỏi:** Có thể tuyên bố chuyển đổi thành công không?

**Đáp án:** Không. Có thể JUnit 4 test chưa chạy vì thiếu engine thích hợp. Cần xác minh danh sách test thực sự được discovery và so với baseline trước khi xóa test cũ.

## 23. Checklist review một pull request chuyển đổi

1. **Nhóm test có ranh giới cụ thể?** Một contract/SUT/seam, không phải cả repo trong một PR.
2. **Baseline đã được ghi nhận?** Trạng thái test cũ trước khi đổi được hiểu rõ.
3. **Cùng implementation?** Test cũ và mới đang kiểm tra cùng logic, không lén sửa nghiệp vụ trong lúc chuyển.
4. **SUT chạy thật?** Chỉ mock dependency ngoài, không stub logic đang kiểm tra.
5. **Negative verification được giữ?** Không gửi email/SMS, không ghi DB hoặc không gọi gateway ở nhánh bị cấm.
6. **Số lần gọi có ý nghĩa?** Không quên kiểm tra duplicate thật, cũng không verify mọi call vô ích.
7. **Payload được bảo vệ?** Recipient, order ID, amount và các trường nghiệp vụ đã có oracle.
8. **Exception path còn đúng?** Gateway lỗi không bị nuốt hoặc biến thành thành công giả.
9. **Strictness được hiểu đúng?** `STRICT_STUBS` không tự bắt mọi unexpected void invocation.
10. **Không làm test giòn vô cớ?** `InOrder`, `verifyNoMoreInteractions`, matcher quá chặt chỉ dùng khi hợp đồng yêu cầu.
11. **Không tạo mock trùng hay leak?** Extension/session, `MockedStatic`/`MockedConstruction`, executor có lifecycle rõ.
12. **JUnit engine chạy đủ test?** Cả old và new được discovery đúng khi còn cùng tồn tại.
13. **Fault matrix có bằng chứng?** Một số lỗi đại diện đã được kiểm tra, phân biệt `KILLED` và `INCONCLUSIVE`.
14. **Flaky được kiểm soát?** Không dựa vào `Thread.sleep`/shared state; CI chạy ổn định.
15. **Giới hạn kết luận rõ?** Unit test với mock không thay contract test của provider và hạ tầng thật.
16. **Xóa test cũ có cơ sở?** Chỉ xóa sau khi nhóm mới đủ oracle; nếu còn thiếu, giữ test cũ hoặc bổ sung test.

## 24. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao hai bộ test đều xanh chưa chứng minh khả năng phát hiện lỗi tương đương?

**Trả lời:** Vì test xanh chỉ nói implementation hiện tại thỏa những assertion đang có. Test mới có thể bỏ mất kiểm tra tác dụng phụ hoặc payload. Cần dùng hợp đồng/fault matrix hoặc mutation test để đánh giá những sai lệch cụ thể có bị phát hiện không.

**Câu 2.** Một EasyMock test cũ không ghi kỳ vọng `mail.send(...)` khi consent=false. Khi chuyển sang Mockito cần chú ý gì?

**Trả lời:** Mockito mock thường cho phép lời gọi `void` chưa stub. Nếu việc **không gửi** là yêu cầu, phải thêm `verifyNoInteractions(gateway)` hoặc `never().send(...)` đúng phạm vi.

**Câu 3.** Vì sao `verify(gateway).send(expected)` chưa chắc chặn một email thứ hai gửi đến người khác?

**Trả lời:** Vì nó chỉ đếm những lời gọi khớp `expected`; một lời gọi khác payload có thể không được đếm. Nếu không được gửi trùng dưới mọi payload, kiểm tra tổng `times(1)` cho `send` và capture giá trị thực.

**Câu 4.** `STRICT_STUBS` có thay thế mọi negative verification không?

**Trả lời:** Không. Nó tập trung vào stub thừa, mismatch có thể phát hiện và một số hỗ trợ verification; nó không tự biến mọi lời gọi chưa stub thành lỗi.

**Câu 5.** Mutation score tăng có đồng nghĩa test tốt hơn trong mọi trường hợp không?

**Trả lời:** Không. Cần cùng phạm vi/mutator, loại mutant tương đương, đọc lỗi từng mutant và xem test có tăng độ dễ vỡ vì verify chi tiết nội bộ không.

**Câu 6.** Tại sao nên chuyển theo nhóm thay vì đổi tất cả file test trong một lần?

**Trả lời:** Nhóm nhỏ cho phép kiểm tra baseline, so sánh oracle, khoanh vùng sai khác, xử lý compatibility và rollback mà không làm mất khả năng phát hiện lỗi của toàn suite cùng lúc.

**Câu 7.** Một test async cũ dùng `Thread.sleep` rồi EasyMock verify. Bản mới nên ưu tiên gì?

**Trả lời:** Dùng completion signal như `Future`/`CompletableFuture`/`CountDownLatch` và quản lý executor. Chỉ dùng timed Mockito verification khi đó đúng là hợp đồng quan sát cần kiểm tra, không dùng sleep như cơ chế đồng bộ.

**Câu 8.** Khi nào có thể xóa test cũ?

**Trả lời:** Khi nhóm test mới đã kiểm tra cùng hợp đồng, có bằng chứng bắt các fault quan trọng, chạy ổn định, mọi test được discovery và các giới hạn đã được review. Không xóa chỉ vì code mới biên dịch và xanh một lần.

**Ghi nhớ:** Di chuyển test legacy là quá trình **giữ và cải thiện khả năng phát hiện lỗi**, không phải đổi `expect` thành `when` một cách cơ học. Hãy chia bộ test thành những nhóm có hợp đồng rõ, ghi baseline, tạo bản mới trên cùng SUT, so sánh bằng fault matrix/mutation testing, chú ý đặc biệt tới **negative interactions**, **payload**, **số lần gửi** và **đường exception**, rồi mới xóa test cũ. Kết hợp Mockito với stubbing vừa đủ, `verify`/`ArgumentCaptor` đúng ranh giới và thiết kế dependency dễ cô lập sẽ giúp test Java bắt được lỗi nghiệp vụ quan trọng mà vẫn ít vỡ khi refactor.
