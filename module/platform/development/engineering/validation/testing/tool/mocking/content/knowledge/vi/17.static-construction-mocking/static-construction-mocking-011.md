# Thay static hoặc new bằng factory, adapter hay dependency injection

Trong một unit test Java, Mockito phát huy hiệu quả khi logic nghiệp vụ chạy trên **đối tượng thật**, còn các phụ thuộc I/O được thay bằng mock, stub hoặc fake. Nhưng code cũ có thể gọi thẳng `PaymentSdk.charge(...)`, tạo `new MailClient()` giữa method hoặc tự đọc `Instant.now()`. Khi đó, test khó chèn phản hồi giả, dễ phải chạm mạng và có thể phụ thuộc thời gian thực.

Giải pháp lâu dài thường không phải “mock được mọi static method và constructor”, mà là **đưa phụ thuộc ra một ranh giới rõ ràng**: dependency injection khi cộng tác viên tồn tại suốt vòng đời service; factory khi đối tượng cần tạo mới theo từng yêu cầu; adapter khi phải bao bọc một SDK tĩnh hoặc API khó thay thế. Từ đó, unit test stub các port, assert kết quả và verify những tác dụng phụ có ý nghĩa.

> Không phải mọi lời gọi `static` hoặc `new` đều xấu. `Math.addExact(...)`, `Objects.requireNonNull(...)` hay `new ArrayList<>()` để tạo dữ liệu thuần không nhất thiết phải thay thế. Bài này tập trung vào **phụ thuộc ngoài, tính không xác định và vòng đời đối tượng** khiến unit test khó cô lập.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện lời gọi `static`/`new` gây coupling với database, HTTP, email, thời gian, random hoặc tài nguyên.
2. Chọn đúng giữa **constructor injection**, **adapter** và **factory** theo trách nhiệm và vòng đời của dependency.
3. Refactor một service dùng static payment SDK, tạo mail client bằng `new` và đọc thời gian trực tiếp.
4. Viết unit test Java 17 với JUnit 5 và Mockito cho nhánh thành công, dữ liệu sai và lỗi dependency.
5. Dùng `Clock.fixed(...)` và các interface nhỏ để test có kết quả xác định mà không mock `Instant.now()`.
6. Sử dụng factory khi service cần một instance **mới mỗi lần** và đối số constructor được quyết định lúc chạy.
7. Hiểu `mockStatic(...)` và `mockConstruction(...)` có thể hữu ích trong giai đoạn chuyển tiếp, nhưng không thay thế thiết kế dependency.
8. Xác định ranh giới unit test, contract/integration test và tránh verify chi tiết triển khai quá mức.

## 2. Vấn đề nằm ở phụ thuộc bị ẩn, không phải từ khóa Java

Xét hai dòng đều dùng `new`:

```java
List<String> labels = new ArrayList<>();
MailClient client = new MailClient();
```

Nếu `ArrayList` chỉ giữ dữ liệu trong memory, nó đơn giản, nhanh và có hành vi ổn định. Nếu `MailClient` mở kết nối SMTP hoặc tự đọc config production, việc tạo nó trong business method khiến test không kiểm soát được tác dụng phụ.

Tương tự với `static`:

```java
long total = Math.addExact(subtotal, tax);
String transactionId = PaymentSdk.charge(orderId, subtotal);
```

`Math.addExact` là phép toán thuần, phù hợp để gọi trực tiếp. `PaymentSdk.charge` có thể gọi API thanh toán thật và bị ràng buộc bởi mạng, xác thực, timeout hoặc cấu hình toàn cục.

| Lời gọi | Có nên tách khỏi service để mock? | Lý do |
| --- | --- | --- |
| `Math.max(a, b)` hoặc `Math.addExact(a, b)` | Thường **không** | Tính toán thuần, xác định |
| `new BigDecimal("12.5")` | Thường **không** | Tạo value object |
| `new ArrayList<>()` cho biến cục bộ | Thường **không** | Không phải I/O hoặc collaborator |
| `Instant.now()` trong logic thời hạn | **Nên điều khiển thời gian** | Kết quả thay đổi theo thời điểm chạy |
| `UUID.randomUUID()` dùng làm mã nghiệp vụ | **Nên đưa nguồn ID ra ngoài** nếu giá trị cần kiểm chứng | Test cần dự đoán đầu ra |
| `PaymentSdk.charge(...)` | **Nên có port/adapter** | I/O, thất bại, chi phí và bí mật kết nối |
| `new MailClient().send(...)` | **Nên có port/adapter** | Không kiểm soát vòng đời và email thật |
| `new PdfWriter(orderId)` mỗi lần xuất file | **Cân nhắc factory** | Tạo instance theo yêu cầu, có state/tài nguyên riêng |

**Câu hỏi sàng lọc:** Nếu lời gọi này hỏng, cần phản hồi giả, có state ẩn hoặc sẽ đụng hệ thống ngoài, nó thường là **dependency cần được quản lý**, chứ không chỉ là một chi tiết tính toán.

## 3. Ví dụ legacy: static SDK + new client + thời gian thật

Giả sử code hiện tại vừa thu tiền vừa gửi email:

```java
import java.time.Instant;

record Order(String id, String email, long amountVnd) {}
record PaidReceipt(String orderId, String transactionId, Instant paidAt) {}

// Chữ ký ví dụ đại diện cho SDK ngoài.
final class PaymentSdk {
    static String charge(String orderId, long amountVnd) {
        throw new UnsupportedOperationException("Đây là điểm gọi API thanh toán");
    }
}

final class MailClient {
    void send(String to, String subject, String body) {
        throw new UnsupportedOperationException("Đây là điểm gửi email");
    }
}

final class LegacyCheckoutService {
    PaidReceipt pay(Order order) {
        if (order == null || order.id() == null || order.id().isBlank()
                || order.email() == null || order.email().isBlank()
                || order.amountVnd() <= 0) {
            throw new IllegalArgumentException("Đơn không hợp lệ");
        }

        String transactionId =
                PaymentSdk.charge(order.id(), order.amountVnd());

        new MailClient().send(
                order.email(),
                "Đơn " + order.id() + " đã thanh toán",
                "Mã giao dịch: " + transactionId
                        + "; Tổng: " + order.amountVnd() + " VND");

        return new PaidReceipt(
                order.id(), transactionId, Instant.now());
    }
}
```

`PaymentSdk` và `MailClient` trong snippet là **API minh họa**, có method ném `UnsupportedOperationException` để tránh truy cập hệ thống thật khi sao chép. Trong dự án, adapter sẽ gọi SDK thực với chữ ký tương ứng; đây không phải implementation thanh toán/email hoàn chỉnh.

Code legacy có ba rủi ro khi test:

1. **Static I/O:** test khó stub phản hồi thanh toán bằng cách inject dependency bình thường.
2. **Construction I/O:** mỗi lần gọi `pay(...)` tự tạo `MailClient`, nên test không trực tiếp truyền mock mail vào được.
3. **Clock thật:** `Instant.now()` thay đổi theo thời điểm, làm assertion `paidAt` không xác định.

Đọc source đủ biết ba phụ thuộc này tồn tại, nhưng khi chạy unit test vẫn còn vấn đề thứ tư: nếu lỗi email xảy ra **sau khi charge thành công**, code sẽ ném lỗi dù tiền có thể đã thu. Đây là **chính sách nghiệp vụ về lỗi**, không thể giải quyết chỉ bằng một kỹ thuật mocking.

## 4. Chọn ranh giới trước khi chọn công cụ Mockito

Có ba câu hỏi thiết kế:

- **Service cần hành vi hay cần cách tạo object?** Nếu chỉ cần “thu tiền”, inject `PaymentPort`. Không để service biết `PaymentSdk` là static.
- **Instance có phải mới cho mỗi lần gọi?** Nếu cần một builder/session với state riêng, factory `create(requestId)` có thể là ranh giới phù hợp. Nếu client thread-safe và dùng chung, inject instance thay vì tạo factory không cần thiết.
- **Ai sở hữu API ngoài?** Adapter gói việc gọi SDK, dịch kiểu dữ liệu và ánh xạ exception; service chỉ biết interface theo ngôn ngữ nghiệp vụ.

```mermaid
flowchart LR
    T["JUnit test"] --> S["CheckoutService thật"]
    S --> P["PaymentPort"]
    S --> E["EmailPort"]
    S --> C["Clock"]
    P -. "Trong unit test" .-> PM["PaymentPort mock"]
    E -. "Trong unit test" .-> EM["EmailPort mock"]
    C -. "Trong unit test" .-> CF["Clock.fixed"]
    P -. "Trong production" .-> PA["PaymentSdkAdapter"]
    E -. "Trong production" .-> EA["MailClientAdapter"]
    PA --> SDK["PaymentSdk static API"]
    EA --> MAIL["new MailClient()"]
```

Test chỉ cần kiến thức về `PaymentPort` và `EmailPort`. Production mới biết cách gọi static SDK hoặc tạo client cụ thể.

## 5. Bước 1 — Định nghĩa các port và dữ liệu nghiệp vụ

Với Java 17, `record` rất phù hợp cho DTO bất biến và assertion equality:

```java
import java.time.Instant;

record Order(String id, String email, long amountVnd) {}
record ChargeResult(String transactionId) {}
record PaidReceipt(String orderId, String transactionId, Instant paidAt) {}

interface PaymentPort {
    ChargeResult charge(String orderId, long amountVnd);
}

interface EmailPort {
    void send(String recipient, String subject, String body);
}
```

Hai interface diễn đạt **hành vi mà use case cần**, không phải copy nguyên một thư viện SDK:

- `PaymentPort.charge(...)`: yêu cầu thu tiền, nhận mã giao dịch.
- `EmailPort.send(...)`: yêu cầu gửi thông báo đến người nhận.

Chúng không nói gì về HTTP, SMTP, client object hoặc cấu hình global. Nhờ đó có thể inject mock cho hai interface khi test và inject adapter thật lúc chạy production.

**Lưu ý:** `record` chỉ làm dữ liệu gọn hơn, không khiến mọi dữ liệu tự hợp lệ. Service vẫn phải kiểm tra trường không rỗng và số tiền dương, còn adapter có thể kiểm tra dữ liệu đặc thù của SDK.

## 6. Bước 2 — Constructor injection và Clock cho service thật

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

final class CheckoutService {
    private final PaymentPort payments;
    private final EmailPort emails;
    private final Clock clock;

    CheckoutService(PaymentPort payments, EmailPort emails, Clock clock) {
        this.payments = Objects.requireNonNull(payments);
        this.emails = Objects.requireNonNull(emails);
        this.clock = Objects.requireNonNull(clock);
    }

    PaidReceipt pay(Order order) {
        if (order == null || order.id() == null || order.id().isBlank()
                || order.email() == null || order.email().isBlank()
                || order.amountVnd() <= 0) {
            throw new IllegalArgumentException("Đơn không hợp lệ");
        }

        ChargeResult charged =
                payments.charge(order.id(), order.amountVnd());

        if (charged == null
                || charged.transactionId() == null
                || charged.transactionId().isBlank()) {
            throw new IllegalStateException("Cổng thanh toán không trả mã");
        }

        Instant paidAt = clock.instant();
        String subject = "Đơn " + order.id() + " đã thanh toán";
        String body = "Mã giao dịch: " + charged.transactionId()
                + "; Tổng: " + order.amountVnd() + " VND";
        emails.send(order.email(), subject, body);

        return new PaidReceipt(order.id(), charged.transactionId(), paidAt);
    }
}
```

`CheckoutService` không còn gọi `PaymentSdk`, `new MailClient()` hay `Instant.now()`. Nó chỉ yêu cầu hành vi qua các port và lấy thời điểm qua `Clock`.

**Vì sao dùng `Clock` thay vì tự định nghĩa `TimeProvider`?** Java đã có `java.time.Clock`, hỗ trợ `Clock.systemUTC()` khi production và `Clock.fixed(...)` khi test. Không cần tạo thêm abstraction nếu API chuẩn đã thể hiện đúng nhu cầu.

**Chính sách được chọn trong ví dụ:** khi payment ném ngoại lệ hoặc trả mã không hợp lệ, **không gửi email**. Nếu email ném ngoại lệ sau khi thanh toán thành công, `pay(...)` cũng ném ngoại lệ; ví dụ không tự hoàn tiền hay retry. Với hệ thống thật, cần thiết kế idempotency, retry, outbox hoặc bù trừ phù hợp; không coi unit test này là bằng chứng thanh toán giao dịch phân tán an toàn.

## 7. Bước 3 — JUnit 5 + Mockito test service bằng dependency giả

Ví dụ này là lớp test **đầy đủ** cho `CheckoutService`, dùng MockitoExtension để tạo hai mock và dùng đồng hồ cố định:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.contains;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentPort payments;
    @Mock EmailPort emails;

    private CheckoutService service;
    private Instant fixedTime;

    @BeforeEach
    void setUp() {
        fixedTime = Instant.parse("2026-06-01T09:00:00Z");
        Clock clock = Clock.fixed(fixedTime, ZoneOffset.UTC);
        service = new CheckoutService(payments, emails, clock);
    }

    private Order validOrder() {
        return new Order("O-7", "buyer@example.test", 250_000L);
    }

    @Test
    void thanhToanThanhCongTraBienNhanVaGuiDungThongBao() {
        when(payments.charge("O-7", 250_000L))
                .thenReturn(new ChargeResult("TX-99"));

        PaidReceipt actual = service.pay(validOrder());

        assertEquals(new PaidReceipt("O-7", "TX-99", fixedTime), actual);
        verify(payments).charge("O-7", 250_000L);
        verify(emails).send(
                eq("buyer@example.test"),
                eq("Đơn O-7 đã thanh toán"),
                contains("Mã giao dịch: TX-99"));
    }

    @Test
    void duLieuSaiKhongGoiDependency() {
        Order invalid = new Order("O-7", "buyer@example.test", 0L);

        assertThrows(IllegalArgumentException.class,
                () -> service.pay(invalid));

        verifyNoInteractions(payments, emails);
    }

    @Test
    void paymentBiTuChoiThiKhongGuiEmail() {
        when(payments.charge("O-7", 250_000L))
                .thenThrow(new PaymentRejectedException("Declined"));

        assertThrows(PaymentRejectedException.class,
                () -> service.pay(validOrder()));

        verify(payments).charge("O-7", 250_000L);
        verifyNoInteractions(emails);
    }

    @Test
    void paymentTraMaRongThiKhongGuiEmail() {
        when(payments.charge("O-7", 250_000L))
                .thenReturn(new ChargeResult(""));

        assertThrows(IllegalStateException.class,
                () -> service.pay(validOrder()));

        verifyNoInteractions(emails);
    }
}

final class PaymentRejectedException extends RuntimeException {
    PaymentRejectedException(String message) {
        super(message);
    }
}
```

### Vì sao các test này đáng tin hơn?

1. **Chạy service thật:** không mock `CheckoutService`; logic kiểm tra đầu vào, điều phối và tạo `PaidReceipt` thực sự được thực thi.
2. **Không I/O:** mock chỉ thay hai port ở ranh giới ngoài.
3. **Dữ liệu xác định:** mã giao dịch và thời điểm được test kiểm soát.
4. **Assertion kết quả:** `assertEquals(...)` trên record bảo vệ kết quả trả về, không chỉ verify method được gọi.
5. **Verification có mục đích:** verify đúng mã đơn/số tiền và người nhận; body chỉ cần chứa mã giao dịch quan trọng.
6. **Nhánh thất bại:** xác nhận không gửi email khi payment thất bại.

Trong `verify(emails).send(...)`, vì `contains(...)` là argument matcher nên hai đối số còn lại cũng phải dùng matcher `eq(...)`. Nếu toàn bộ body phải chính xác theo hợp đồng, có thể truyền cả ba chuỗi literal thay vì dùng matcher.

Không cần `verifyNoMoreInteractions(...)` ở mọi test: thêm metric hoặc logging hợp lệ về sau không nên khiến test hỏng nếu chúng không thuộc hợp đồng đang kiểm tra.

## 8. Bước 4 — Adapter giữ lời gọi static và new ở rìa hệ thống

Ta có thể thay thế implementation thật phía sau port mà không sửa `CheckoutService`:

```java
final class PaymentSdkAdapter implements PaymentPort {
    @Override
    public ChargeResult charge(String orderId, long amountVnd) {
        // API SDK minh họa; thực tế ánh xạ request/response/exception.
        String transactionId = PaymentSdk.charge(orderId, amountVnd);
        return new ChargeResult(transactionId);
    }
}

final class MailClientAdapter implements EmailPort {
    @Override
    public void send(String recipient, String subject, String body) {
        new MailClient().send(recipient, subject, body);
    }
}
```

Đây là **adapter**: dịch lời gọi từ `PaymentPort` sang `PaymentSdk.charge` và từ `EmailPort` sang `MailClient`. Bên trong adapter vẫn có `static` và `new`, nhưng chúng không còn nằm rải rác trong use case.

Adapter thực tế nên xử lý các khác biệt có ý nghĩa:

- Chuyển đổi kiểu tiền tệ, request DTO và transaction ID theo hợp đồng SDK.
- Ánh xạ ngoại lệ SDK thành kiểu lỗi có ý nghĩa với ứng dụng.
- Quản lý timeout, connection, authentication, cleanup và retry theo chính sách.
- Bảo vệ dữ liệu nhạy cảm, không log thẻ thanh toán hoặc token.
- Được kiểm thử **integration/contract** với môi trường giả lập hoặc sandbox thích hợp.

**Đừng unit-test adapter bằng một mock của chính `PaymentSdkAdapter`.** Khi mục tiêu là xác minh SDK được gọi đúng, cần kiểm tra adapter ở ranh giới của nó. Unit test `CheckoutService` chỉ kiểm tra service làm việc đúng với `PaymentPort`.

## 9. Composition root: nơi new và cấu hình thật thuộc về

Một ứng dụng cần **tạo object** ở đâu đó. Constructor injection không cấm `new`; nó dời việc ghép các collaborator tới *composition root* như `main`, lớp bootstrap hay cấu hình DI container:

```java
import java.time.Clock;

public final class ApplicationBootstrap {
    public static CheckoutService createCheckoutService() {
        PaymentPort payments = new PaymentSdkAdapter();
        EmailPort emails = new MailClientAdapter();
        Clock clock = Clock.systemUTC();
        return new CheckoutService(payments, emails, clock);
    }
}
```

Ví dụ này giả định các class nằm trong phạm vi truy cập package/visibility thích hợp, hoặc được ghép qua module cấu hình tương ứng. Trong project thực, cần đặt chúng trong file Java phù hợp thay vì ghép nguyên mọi snippet vào một file.

Ưu điểm:

- Unit test khởi tạo `CheckoutService` trực tiếp với mock và `Clock.fixed(...)`.
- Production khởi tạo cùng class với adapter thật và `Clock.systemUTC()`.
- Không cần service tự tìm `ApplicationContext` hoặc gọi `ServiceLocator.getPaymentClient()` — đó chỉ là một dạng phụ thuộc ẩn khác.
- Có thể thay SDK/SMTP mà không sửa business logic.

Nên inject bằng **constructor** cho dependency bắt buộc. Setter injection hoặc service locator có thể khiến service tồn tại ở trạng thái thiếu dependency, làm test khó hiểu hơn.

## 10. Khi dependency cần tạo mới mỗi lần: chọn factory

Constructor injection hoạt động tốt nếu service chỉ cần một cộng tác viên có thể dùng lại. Nhưng giả sử mỗi hóa đơn cần một `InvoiceDraft` **có state riêng** gắn với mã hóa đơn. Code legacy:

```java
String issue(String invoiceId, long amountVnd) {
    InvoiceDraft draft = new InvoiceDraft(invoiceId);
    draft.addLine("Tổng: " + amountVnd + " VND");
    return draft.render();
}
```

Nếu `InvoiceDraft` là class khó khởi tạo, dùng thư viện PDF phức tạp hoặc giữ tài nguyên per-request, test service có thể muốn điều khiển việc tạo nó. Cấu trúc phù hợp là:

```java
interface DraftPort {
    void addLine(String line);
    String render();
}

interface DraftFactory {
    DraftPort create(String invoiceId);
}

final class InvoiceService {
    private final DraftFactory drafts;

    InvoiceService(DraftFactory drafts) {
        this.drafts = java.util.Objects.requireNonNull(drafts);
    }

    String issue(String invoiceId, long amountVnd) {
        if (invoiceId == null || invoiceId.isBlank()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Hóa đơn không hợp lệ");
        }

        DraftPort draft = drafts.create(invoiceId);
        draft.addLine("Tổng: " + amountVnd + " VND");
        return draft.render();
    }
}
```

Service chỉ biết **cần một draft mới cho invoiceId hiện tại**, không biết cách gọi constructor, chọn implementation hay khởi tạo tài nguyên.

### Factory thực tế tạo instance mới

```java
final class TextDraft implements DraftPort {
    private final StringBuilder text;

    TextDraft(String invoiceId) {
        text = new StringBuilder("Hóa đơn " + invoiceId);
    }

    @Override
    public void addLine(String line) {
        text.append(System.lineSeparator()).append(line);
    }

    @Override
    public String render() {
        return text.toString();
    }
}

final class TextDraftFactory implements DraftFactory {
    @Override
    public DraftPort create(String invoiceId) {
        return new TextDraft(invoiceId);
    }
}
```

Factory này tạo **object mới mỗi lần gọi**. Ví dụ `TextDraft` chỉ dùng memory để minh họa vòng đời; trong trường hợp quá đơn giản như vậy, việc tạo `new TextDraft(...)` trực tiếp và test bằng instance thật có thể phù hợp hơn. Factory đáng giá khi construction thật sự cần tách: tài nguyên, lựa chọn implementation, cấu hình động hoặc yêu cầu thay thế trong orchestration test.

## 11. Unit test cho service sử dụng factory

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class InvoiceServiceTest {

    @Test
    void taoDraftTheoMaHoaDonVaTraNoiDungDaRender() {
        DraftFactory factory = mock(DraftFactory.class);
        DraftPort draft = mock(DraftPort.class);
        InvoiceService service = new InvoiceService(factory);

        when(factory.create("INV-42")).thenReturn(draft);
        when(draft.render()).thenReturn("PDF-TEXT-42");

        String actual = service.issue("INV-42", 250_000L);

        assertEquals("PDF-TEXT-42", actual);
        verify(factory).create("INV-42");
        verify(draft).addLine("Tổng: 250000 VND");
        verify(draft).render();
    }

    @Test
    void duLieuSaiKhongTaoDraft() {
        DraftFactory factory = mock(DraftFactory.class);
        InvoiceService service = new InvoiceService(factory);

        assertThrows(IllegalArgumentException.class,
                () -> service.issue("INV-42", 0));

        verifyNoInteractions(factory);
    }
}
```

Không cần Mockito static mocking hay constructor mocking. Khi test này chạy:

1. `InvoiceService` thật kiểm tra input.
2. `factory.create("INV-42")` trả draft giả mà test đã cấu hình.
3. `draft.addLine(...)` là một tác dụng phụ được ghi trên mock.
4. `draft.render()` trả chuỗi giả; service thật chuyển kết quả về caller.

**Giới hạn:** test trên xác nhận cách service **điều phối factory/draft**, không chứng minh `TextDraft` hoặc thư viện PDF render đúng. Hãy kiểm tra `TextDraft` riêng bằng test đối tượng thật hoặc integration test nếu có I/O.

Đừng dùng `InOrder` để đóng băng tất cả chi tiết nếu thứ tự giữa các tác vụ độc lập không phải hợp đồng. Trong trường hợp này, `render()` phải được gọi sau khi thêm nội dung **nếu** draft có trạng thái phụ thuộc; khi cần bảo vệ thứ tự đó, test có thể dùng `InOrder` có chọn lọc. Nhưng không cần bắt buộc thứ tự với các thao tác audit/metric không liên quan.

## 12. Factory khác adapter và dependency injection thế nào?

| Tiêu chí | Dependency injection | Adapter | Factory |
| --- | --- | --- | --- |
| Câu hỏi giải quyết | “Ai cung cấp dependency cho service?” | “Chuyển lời gọi qua API ngoài thế nào?” | “Ai tạo instance mới theo từng ngữ cảnh?” |
| Interface thường gặp | `PaymentPort`, `EmailPort` | `PaymentSdkAdapter implements PaymentPort` | `DraftFactory.create(id)` |
| Vòng đời | Có thể dùng instance dài hạn | Thường gắn với cổng ngoài, quản lý client | Tạo instance mới theo yêu cầu |
| Chỗ dùng Mockito | Inject `@Mock PaymentPort` | Unit test service mock port, adapter kiểm riêng | Stub `factory.create(...)` để trả mock product |
| Bẫy | Inject mọi value object, tạo quá nhiều abstraction | Adapter chỉ “pass-through” mà không giải quyết coupling quan trọng | Factory không có lý do về vòng đời, thành service locator |

Ba kỹ thuật **không loại trừ nhau**. `InvoiceService` dùng constructor injection để nhận `DraftFactory`; implementation của factory có thể tạo một adapter bọc thư viện PDF. `CheckoutService` nhận `PaymentPort` qua DI; implementation production của port chính là adapter gọi SDK tĩnh.

Hãy chọn theo bản chất dependency: **hành vi đang cần** → port/DI; **tích hợp API ngoài** → adapter; **tạo instance tùy ngữ cảnh** → factory.

## 13. Các nguồn dữ liệu không xác định khác: thời gian, ID và cấu hình

### 13.1. Thời gian

Thay vì:

```java
if (Instant.now().isAfter(expiredAt)) {
    throw new IllegalStateException("Đã hết hạn");
}
```

dùng `Clock`:

```java
final class ExpiryPolicy {
    private final java.time.Clock clock;

    ExpiryPolicy(java.time.Clock clock) {
        this.clock = clock;
    }

    boolean isExpired(java.time.Instant expiredAt) {
        return !clock.instant().isBefore(expiredAt);
    }
}
```

Test biên:

```java
Instant now = Instant.parse("2026-06-01T09:00:00Z");
Clock fixed = Clock.fixed(now, java.time.ZoneOffset.UTC);

ExpiryPolicy policy = new ExpiryPolicy(fixed);
assertTrue(policy.isExpired(now));
assertFalse(policy.isExpired(now.plusSeconds(1)));
```

Đây là ví dụ dùng assertion JUnit (`assertTrue`, `assertFalse`), **không cần Mockito** vì logic thuần cộng đồng hồ có kiểm soát.

### 13.2. Random ID

Nếu service tự gọi `UUID.randomUUID()` để tạo ID cần xuất hiện trong một event, có thể inject:

```java
interface IdGenerator {
    String newId();
}

final class UuidIdGenerator implements IdGenerator {
    @Override
    public String newId() {
        return java.util.UUID.randomUUID().toString();
    }
}
```

Trong test, stub `when(ids.newId()).thenReturn("ID-42")` rồi assert output/event chứa `ID-42`. Production dùng `UuidIdGenerator`. Nếu random ID **không** ảnh hưởng điều mà test cần bảo vệ, đừng tạo abstraction chỉ để thay mọi lời gọi random.

### 13.3. Cấu hình và feature flag

Thay `System.getenv("FEATURE_X")` hoặc `GlobalConfig.get(...)` bên trong business method bằng object cấu hình bất biến hoặc port `FeatureFlags` được inject. Unit test chọn điều kiện cho từng scenario; không sửa biến môi trường/thuộc tính hệ thống global làm các test song song ảnh hưởng nhau.

## 14. Nếu chưa refactor được: mockStatic và mockConstruction là cầu nối

Mockito có API scope để mock static method và construction trên những phiên bản/mock maker/môi trường hỗ trợ. Chúng có thể hữu ích cho legacy code khó thay đổi ngay, nhưng nên xem là **giải pháp chuyển tiếp có kiểm soát**, không phải thiết kế mặc định.

### 14.1. mockStatic với try-with-resources

```java
import org.mockito.MockedStatic;

import static org.mockito.Mockito.mockStatic;

try (MockedStatic<PaymentSdk> sdk = mockStatic(PaymentSdk.class)) {
    sdk.when(() -> PaymentSdk.charge("O-7", 250_000L))
            .thenReturn("TX-99");

    // Chạy legacy service trong scope này.
    // Phản hồi charge("O-7", 250_000L) được mock.

    sdk.verify(() -> PaymentSdk.charge("O-7", 250_000L));
}
```

Đây là snippet minh họa; phần kiểm chứng `sdk.verify(...)` chỉ thành công sau khi có lời gọi thực sự khớp trong scope. Static mock cần được **đóng đúng lúc**; `try-with-resources` hạn chế rò rỉ trạng thái mock giữa test.

### 14.2. mockConstruction với try-with-resources

```java
import org.mockito.MockedConstruction;

import static org.mockito.Mockito.mockConstruction;

try (MockedConstruction<MailClient> created =
             mockConstruction(MailClient.class)) {

    // Mỗi new MailClient() trong scope và luồng áp dụng
    // sẽ trả về instance mock thay cho client thật.

    // Sau khi code legacy thực sự tạo một MailClient:
    // MailClient first = created.constructed().get(0);
    // verify(first).send("buyer@example.test", "...", "...");
}
```

`constructed()` trả danh sách mock được tạo trong scope. Việc truy cập `get(0)` phải **sau khi** code đã tạo ít nhất một đối tượng; nếu chưa, sẽ là lỗi chỉ số, không phải lỗi Mockito.

### 14.3. Ví dụ legacy đầy đủ về hai phạm vi mock

Với `LegacyCheckoutService` ở mục 3 (và không assert chính xác `Instant.now()`):

```java
import org.junit.jupiter.api.Test;
import org.mockito.MockedConstruction;
import org.mockito.MockedStatic;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.mockito.Mockito.mockConstruction;
import static org.mockito.Mockito.mockStatic;
import static org.mockito.Mockito.verify;

class LegacyCheckoutServiceTest {
    @Test
    void interceptStaticVaNewTrongPhamViTest() {
        try (MockedStatic<PaymentSdk> payment = mockStatic(PaymentSdk.class);
             MockedConstruction<MailClient> mail =
                     mockConstruction(MailClient.class)) {

            payment.when(() -> PaymentSdk.charge("O-7", 250_000L))
                    .thenReturn("TX-99");

            PaidReceipt actual = new LegacyCheckoutService().pay(
                    new Order("O-7", "buyer@example.test", 250_000L));

            assertEquals("O-7", actual.orderId());
            assertEquals("TX-99", actual.transactionId());
            assertNotNull(actual.paidAt());

            payment.verify(() -> PaymentSdk.charge("O-7", 250_000L));
            assertEquals(1, mail.constructed().size());
            verify(mail.constructed().get(0)).send(
                    "buyer@example.test",
                    "Đơn O-7 đã thanh toán",
                    "Mã giao dịch: TX-99; Tổng: 250000 VND");
        }
    }
}
```

Snippet này minh họa **cú pháp và giới hạn scope**, không đại diện cho một test nên duy trì mãi. Nó vẫn biết `PaymentSdk`, `MailClient` và cách service dùng constructor, tức bị ràng buộc vào implementation cũ. Test cho `CheckoutService` đã refactor thì không phải biết những chi tiết đó.

**Lưu ý quan trọng:** scoped static/constructor mocking trong Mockito có phạm vi gắn với **luồng kích hoạt**. Đừng giả định một scope mở trong test thread tự áp dụng cho worker thread, executor hoặc callback bất đồng bộ. Các API này cũng phụ thuộc khả năng của mock maker và JDK đang dùng; khi lỗi, đọc nguyên nhân gốc và kiểm tra cấu hình thay vì bật flags tùy tiện.

## 15. So sánh hai hướng kiểm thử trước và sau refactor

| Tiêu chí | Giữ static/new rồi intercept | Port + DI/factory/adapter |
| --- | --- | --- |
| SUT test phụ thuộc tên SDK | Có | Không |
| Test biết constructor cụ thể của mail client | Có | Không |
| Clock có thể cố định bằng API chuẩn | Cần thay đổi hoặc mock thêm | Inject `Clock.fixed(...)` |
| Phạm vi mock dễ lan qua luồng khác | Cần rất thận trọng | Mock instance được inject theo test |
| Cần test adapter với SDK thật | Vẫn cần | Vẫn cần |
| Đổi implementation từ SMTP sang queue | Test legacy có thể phải sửa | Test service thường không đổi |
| Giá trị khi xử lý legacy chưa sửa được | Cao nếu dùng tạm có giới hạn | Cao nhất về thiết kế dài hạn |
| Rủi ro overengineering | Ít abstraction hơn nhưng coupling lớn | Có nếu tạo port/factory cho mọi phép tính thuần |

Một phương pháp hợp lý cho code cũ là **viết characterization test có scope hẹp**, sau đó từng bước tạo seam (điểm thay thế dependency), chuyển service sang port và loại bỏ intercept test khi có test hành vi tương đương.

## 16. Refactor từng bước mà không làm mất hành vi

Không nhất thiết chỉnh toàn bộ dự án một lúc. Có thể chuyển dần:

1. **Lập danh sách tác dụng phụ** trong method: charge, gửi email, đọc thời gian, lưu file, sinh mã.
2. **Phân biệt I/O và logic thuần.** Giữ phép cộng, validation và value object trong service nếu phù hợp.
3. **Thêm interface nhỏ quanh static SDK** (ví dụ `PaymentPort`) cùng một adapter gọi SDK hiện tại.
4. **Thêm constructor injection** để test đưa mock port vào được; composition root đưa adapter thật vào.
5. **Di chuyển việc tạo client phức tạp** vào adapter hoặc factory, tùy lifecycle.
6. **Thay thời gian thực bằng `Clock`** và nguồn ID ngẫu nhiên bằng `IdGenerator` nếu cần.
7. **Bổ sung test nhánh thành công/lỗi**: assert kết quả và verify những tác dụng phụ quan trọng.
8. **Kiểm thử adapter riêng** bằng integration/contract test với môi trường được kiểm soát.
9. **Bỏ dần static/constructor interception** khỏi test nghiệp vụ khi không còn cần.

Refactor tốt giảm số chỗ phải biết về SDK, chứ không chỉ đổi câu lệnh `PaymentSdk.charge(...)` thành một helper static khác nhưng vẫn phụ thuộc global state.

## 17. Những lỗi và anti-pattern thường gặp

| Hiện tượng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Unit test vô tình gọi API thật | Service tự gọi static SDK hoặc `new` client | Inject port; test dùng mock; adapter kiểm riêng |
| Test đỏ vì timestamp không khớp từng nano giây | Dùng `Instant.now()` | Inject `Clock.fixed(...)` hoặc truyền `Instant` |
| Mock static không tác dụng trong `CompletableFuture` | Scope gắn với luồng tạo mock | Tránh dùng làm thiết kế chính; DI có khả năng theo dòng xử lý |
| Mockito constructor mocking không thấy object | Object được tạo ngoài scope/luồng hoặc không hề được tạo | Kiểm tra thời điểm và thread; ưu tiên factory |
| `verifyNoInteractions(...)` thất bại sau khi thêm metric hợp lệ | Test đang cấm mọi tương tác quá rộng | Chỉ kiểm soát những side effect bị cấm theo hợp đồng |
| Test chỉ verify mock trả đúng dữ liệu đã stub | Không chạy SUT thật hoặc thiếu assertion nghiệp vụ | Chạy service thật, assert output và error branch |
| Tạo factory cho `new BigDecimal(...)` | Abstraction không có ý nghĩa vòng đời | Giữ construction của value object thuần |
| Dùng service locator trong business method | Phụ thuộc vẫn bị ẩn dưới API khác | Constructor injection với dependency tường minh |
| Factory luôn trả cùng một stateful instance | Vi phạm yêu cầu instance riêng mỗi lần | Factory tạo product mới và quản lý vòng đời |
| Adapter chỉ bắt exception rồi nuốt lỗi | Làm mất semantics thành công/thất bại | Ánh xạ exception rõ, định nghĩa retry và bù trừ |
| Refactor làm test đỏ vì khác tên helper | Test khóa cấu trúc triển khai | Kiểm thử kết quả và ranh giới hành vi, không method nội bộ |
| Mock hết mọi lớp, kể cả domain/value object | Test xa logic thật | Dùng object thật cho logic thuần, mock I/O |

### Bẫy liên quan chi phí và độ chính xác của test

Một test xanh sau khi thay `PaymentSdk` bằng `PaymentPort` **không chứng minh** adapter đã thu tiền thật, không chứng minh retry an toàn hay mail được phát đến hộp thư. Nó chứng minh **service đã yêu cầu hành vi với đúng tham số và xử lý phản hồi đã stub**. Các thuộc tính về SDK/network cần lớp kiểm thử phù hợp hơn.

Khi gặp bug sai số tiền, đừng sửa test bằng `anyLong()` chỉ để stubbing khớp. Hãy kiểm tra `verify(payments).charge(orderId, expectedAmount)` hoặc assertion trên payment command nếu số tiền chính xác thuộc hợp đồng.

## 18. Tiêu chí quyết định nhanh

| Hoàn cảnh | Lựa chọn thường phù hợp |
| --- | --- |
| Một service cần cổng thanh toán/email trong nhiều lời gọi | Constructor injection của interface/port |
| Thư viện ngoài chỉ cho gọi static method | Adapter triển khai port, gọi static bên trong |
| Một client cần cấu hình một lần khi startup | Tạo ở composition root và inject vào adapter/service |
| Mỗi request cần session/builder/writer mới | Inject factory tạo instance per-request |
| Cần thời điểm cố định trong test | Inject `Clock`; dùng `Clock.fixed` |
| Cần ID có thể dự đoán trong test | Inject nguồn `IdGenerator` hoặc truyền ID |
| Tính toán thuần bằng `Math` và tạo immutable DTO | Giữ gọi static/new trực tiếp |
| Legacy chưa thể thay code, cần test bảo vệ trước khi refactor | Dùng scoped `mockStatic`/`mockConstruction` tạm thời, đóng scope chuẩn |
| Thay dependency nhưng test vẫn quá phức tạp | Xem lại ranh giới port, số mock và abstraction có cần thiết không |

Một dependency tốt có **vai trò rõ ràng, vòng đời rõ ràng và khả năng được cung cấp từ ngoài**. Đó mới là yếu tố giúp Mockito trở thành công cụ đơn giản thay vì gánh phần lớn kiến trúc test.

## 19. Bài tập thực hành

Giả sử hệ thống phát hành vé điện tử:

```java
// Mã legacy minh họa, không có implementation SDK thật:
final class LegacyTicketService {
    String issue(String eventId, String buyerEmail) {
        String ticketId = TicketSdk.generate(eventId);
        new TicketMailer().send(buyerEmail, ticketId);
        return ticketId;
    }
}
```

`TicketSdk` và `TicketMailer` là các dependency bên ngoài **giả định** trong bài tập. Hãy thiết kế các port/adapters và unit test như sau:

1. Tạo `TicketIdPort` có method `generate(eventId)` và `TicketEmailPort` có `send(email, ticketId)`.
2. Refactor `TicketService` nhận hai port bằng constructor, kiểm tra `eventId`/`buyerEmail`, sinh ID rồi gửi email.
3. Viết JUnit 5/Mockito test thành công: stub ID `"T-42"`, assert kết quả và verify đúng event ID, email, ticket ID.
4. Viết test sinh ID ném exception: assert exception và `verifyNoInteractions(ticketEmails)`.
5. Viết test dữ liệu rỗng: không gọi bất kỳ port nào.
6. Viết adapter cho `TicketSdk.generate(...)` và `TicketMailer`; chỉ adapter biết việc gọi static/new. Giải thích vì sao unit test service không cần mock static.
7. Nếu mỗi vé cần một `TicketPdfWriter` stateful được tạo với `ticketId`, thiết kế `TicketPdfWriterFactory.create(ticketId)` và test service truyền đúng ID vào factory.
8. Đánh giá trường hợp nên **không** tạo factory: nếu `new TicketSummary(ticketId, eventId)` chỉ sinh một record bất biến, test có thể dùng object thật.

### Câu hỏi tự kiểm tra

- Tại sao constructor injection không xóa hoàn toàn từ khóa `new` khỏi ứng dụng?
- Adapter khác factory ở trách nhiệm nào?
- Khi cần lấy thời gian hiện tại, vì sao `Clock.fixed(...)` thường dễ hiểu hơn mock `Instant.now()`?
- Khi nào `mockConstruction` có giá trị như một biện pháp chuyển tiếp?
- Nếu thanh toán thành công nhưng gửi email thất bại, thay static/new bằng port **tự động** xử lý vấn đề nghiệp vụ ấy chưa?
- Vì sao `verify(paymentPort).charge(...)` không chứng minh ngân hàng đã thu tiền thật?

## 20. Tổng kết

**Thay static hoặc new bằng factory, adapter hay dependency injection** là cách đưa phụ thuộc ẩn thành những ranh giới có thể điều khiển. `PaymentPort` và `EmailPort` cho phép unit test mock các I/O adapter; `Clock` tạo thời gian xác định; factory giải quyết việc tạo **instance mới theo từng yêu cầu**.

Không cần loại bỏ mọi static method hay constructor. Hãy giữ logic thuần và value object đơn giản, tách I/O/side effect ở ranh giới, chạy **service thật** trong unit test, assert kết quả và verify tương tác vừa đủ. `mockStatic`/`mockConstruction` vẫn có chỗ đứng khi làm việc với legacy khó sửa, nhưng nên dùng phạm vi hẹp và không để test nghiệp vụ phụ thuộc lâu dài vào cấu trúc SDK hay constructor cụ thể.

Mục tiêu cuối cùng là **test có kết quả xác định, không truy cập hạ tầng thật, dễ phát hiện sai nghiệp vụ và ít hỏng khi refactor**, chứ không phải sử dụng càng nhiều tính năng Mockito càng tốt.
