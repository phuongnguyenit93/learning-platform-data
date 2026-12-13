# Mock cổng thanh toán và mô phỏng kết quả nghiệp vụ

Một service thanh toán thường không tự xử lý kết nối với ngân hàng hoặc nhà cung cấp PSP (*payment service provider*). Nó gửi một yêu cầu tới **cổng thanh toán**, nhận phản hồi và quyết định cập nhật trạng thái đơn hàng, gửi biên nhận hoặc yêu cầu đối soát. Trong unit test Java, ta cần kiểm tra **quyết định nghiệp vụ này**, không gửi giao dịch thật ra bên ngoài.

Mockito cho phép thay cổng thanh toán bằng mock và điều khiển kết quả: **thành công**, **bị từ chối**, **đang xử lý**, **cổng không khả dụng** hoặc **không xác định được kết quả**. Các kết quả đó **không tương đương nhau**. Một giao dịch timeout có thể đã được cổng tiếp nhận; gọi lại với khóa mới có thể gây thu tiền trùng. Vì vậy test phải mô phỏng đúng hợp đồng thay vì coi mọi exception là “thanh toán thất bại”.

> Mục tiêu của bài: **chạy service thật, mock cổng thanh toán ở ranh giới I/O, assert kết quả nghiệp vụ và verify tác dụng phụ đúng điều kiện**. Không mock để chứng minh ngân hàng đã thực sự thu tiền; điều đó cần contract/integration test và các cơ chế vận hành khác.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tách SDK/HTTP client thanh toán ra sau một interface `PaymentGateway` để unit test không cần mạng.
2. Mô hình hóa kết quả `APPROVED`, `DECLINED`, `PENDING` và ngoại lệ hạ tầng, không gộp nhầm chúng.
3. Stub phản hồi cổng bằng `when(...).thenReturn(...)` và `thenThrow(...)` trên Mockito.
4. Viết unit test Java 17 + JUnit 5 kiểm tra đầu vào, đơn vị tiền, mã giao dịch và mã từ chối.
5. Verify chính xác yêu cầu thanh toán, gồm order ID, số tiền, currency và **idempotency key**.
6. Kiểm chứng gửi biên nhận **chỉ sau khi được xác nhận thành công**, không gửi ở nhánh từ chối/chờ xử lý/lỗi.
7. Phân biệt lỗi kỹ thuật với kết quả nghiệp vụ được trả về; nhận biết **kết quả chưa xác định sau timeout**.
8. Hiểu giới hạn của mock với idempotency, retry, webhook, transaction và phân tán.
9. Chọn `ArgumentCaptor`, matcher và `InOrder` có chủ đích, tránh test dễ vỡ.
10. Biết khi nào cần fake, contract test hoặc integration test với sandbox PSP thay cho Mockito.

## 2. Các trạng thái không được đánh đồng

Hãy xác định **ngữ nghĩa nghiệp vụ** trước khi thiết kế stubbing:

| Kết quả quan sát từ cổng | Ý nghĩa | Service nên xử lý thế nào trong ví dụ |
| --- | --- | --- |
| `APPROVED`, có transaction ID | Cổng xác nhận thành công cho thao tác đang xét | Ghi nhận `PAID`, sau đó yêu cầu gửi biên nhận thành công |
| `DECLINED`, có mã lý do | Cổng trả kết quả từ chối rõ ràng | Ghi nhận `DECLINED`, **không** gửi biên nhận đã thanh toán |
| `PENDING` | Cổng đã tiếp nhận nhưng chưa có kết quả cuối | Ghi nhận `PENDING`, **không** tự coi là `PAID` |
| Không kết nối được và biết request chưa gửi | Lỗi kết nối xác định | Báo lỗi hạ tầng; hành vi retry theo hợp đồng |
| Timeout hoặc mất kết nối **sau khi có thể đã gửi** | **Không biết** tiền đã được thu hay chưa | Không ghi nhận `PAID`/`DECLINED` chỉ dựa vào timeout; cần tra cứu/đối soát |
| Phản hồi sai cấu trúc, thiếu transaction ID | Vi phạm hợp đồng của adapter | Fail-fast hoặc chuyển tới luồng xử lý lỗi được thiết kế; không gửi xác nhận sai |

Trong bài, tên `APPROVED` là phản hồi sau yêu cầu **thu tiền** (charge) mà hợp đồng adapter khẳng định đã thành công. Nếu SDK thực dùng cơ chế *authorize* rồi *capture*, trạng thái “đã được ủy quyền” **không mặc nhiên là đã capture hoặc settlement**. Phải điều chỉnh port và test theo quy trình thực tế.

### Kết quả nghiệp vụ khác ngoại lệ kỹ thuật

Không nên biến từ chối thanh toán bình thường thành lỗi “database unavailable”; ngược lại, không nên biến lỗi mạng thành một từ chối nghiệp vụ.

```text
DECLINED                  -> khách không được thu tiền; quyết định cuối
PENDING                   -> chưa có quyết định cuối; chờ cập nhật/đối soát
GatewayUnavailable        -> phụ thuộc lỗi, cần phân loại khả năng đã gửi
PaymentOutcomeUnknown     -> đã có khả năng xử lý; không kết luận thu/thất bại
APPROVED                  -> thành công theo hợp đồng charge của adapter
```

Đây là lý do một test suite chỉ có “trả true/false” thường không đủ cho nghiệp vụ thanh toán.

## 3. Ranh giới unit test: SUT thật và các port được mock

```mermaid
flowchart LR
    T["JUnit 5 + Mockito"] --> S["PaymentCheckoutService THẬT"]
    S --> G["PaymentGateway"]
    S --> O["OrderPaymentPort"]
    S --> R["PaidReceiptPort"]
    G -. "Unit test" .-> GM["Mockito mock"]
    O -. "Unit test" .-> OM["Mockito mock"]
    R -. "Unit test" .-> RM["Mockito mock"]
    G -. "Production" .-> GA["PaymentGatewayAdapter -> PSP"]
```

Trong thiết kế này:

- `PaymentCheckoutService` chứa validation và quyết định theo phản hồi; **không mock SUT**.
- `PaymentGateway` trừu tượng hóa request/response và lỗi từ nhà cung cấp.
- `OrderPaymentPort` là ranh giới cập nhật trạng thái đơn hàng.
- `PaidReceiptPort` là ranh giới thông báo thành công cho khách.

Mọi port là **interface** để test tạo mock và production có adapter riêng. Mock `PaymentGateway` chỉ chứng minh service **đã gọi phương thức** với tham số đúng; không chứng minh PSP thực sự xử lý hoặc hoàn tiền.

### Vì sao không dùng static SDK trực tiếp trong SUT?

Code như `ProviderSdk.charge(order, amount)` ở giữa method có thể buộc unit test sử dụng `mockStatic` và biết về tên SDK. Tách `PaymentGateway` qua constructor giúp service độc lập với nhà cung cấp, mock maker và phiên bản SDK. Adapter production vẫn có thể gọi static SDK, nhưng ranh giới đó được kiểm tra bằng test riêng.

## 4. Thiết kế DTO giữ tiền tệ và khóa chống trùng rõ ràng

Ví dụ sử dụng **Java 17** và `record`:

```java
record CheckoutRequest(
        String orderId,
        String customerEmail,
        long amountMinor,
        String currency,
        String idempotencyKey) {
}

record ChargeCommand(
        String orderId,
        long amountMinor,
        String currency,
        String idempotencyKey) {
}

enum GatewayChargeStatus {
    APPROVED,
    DECLINED,
    PENDING
}

record GatewayChargeResult(
        GatewayChargeStatus status,
        String transactionId,
        String declineCode) {
}
```

**Đơn vị tiền:** `amountMinor` là số đơn vị tiền nhỏ nhất theo **currency**. Trong ví dụ chỉ hỗ trợ `"VND"` với mức `250_000L` biểu diễn **250.000 đồng**. Với các đồng tiền khác, số chữ số thập phân có thể khác; đừng suy rằng mọi `amountMinor` đều có thể chia cho 100. Tránh `double` cho phép tính tiền do sai số biểu diễn.

**Khóa idempotency:** `idempotencyKey` phải ổn định cho **cùng một thao tác thanh toán logic**, kể cả khi cần retry theo chính sách. Đừng sinh khóa mới chỉ vì request HTTP lần trước timeout. Khóa không tự bảo đảm exactly-once: cần PSP hỗ trợ deduplication, phạm vi và TTL của khóa, cùng quy tắc lưu trạng thái ở phía ứng dụng.

### Tránh dữ liệu thẻ trong mock

Unit test orchestration nên dùng order ID, số tiền, currency, transaction ID và mã lý do. Không lưu số thẻ thật, CVV, access token hoặc secret vào fixture/log. Khi adapter cần thông tin nhạy cảm, hãy tách trách nhiệm xử lý, dùng dữ liệu sandbox/test theo hướng dẫn của nhà cung cấp và tuân thủ yêu cầu bảo mật.

## 5. Các interface và kết quả của service

```java
interface PaymentGateway {
    GatewayChargeResult charge(ChargeCommand command);
}

interface OrderPaymentPort {
    void markPaid(String orderId, String transactionId);
    void markDeclined(String orderId, String declineCode);
    void markPending(String orderId);
}

interface PaidReceiptPort {
    void sendPaidReceipt(
            String customerEmail,
            String orderId,
            String transactionId);
}

enum CheckoutStatus {
    PAID,
    DECLINED,
    PENDING
}

record PaymentOutcome(
        CheckoutStatus status,
        String transactionId,
        String declineCode) {
}

final class GatewayUnavailableException extends RuntimeException {
    GatewayUnavailableException(String message) {
        super(message);
    }
}

final class PaymentOutcomeUnknownException extends RuntimeException {
    PaymentOutcomeUnknownException(String message) {
        super(message);
    }
}
```

`GatewayChargeStatus` là kết quả **của PSP**; `CheckoutStatus` là trạng thái **service trả về**. Tách hai enum giúp service thực hiện việc ánh xạ theo hợp đồng. Đối với nhiều hệ thống, domain sẽ có thêm `REFUNDED`, `CANCELLED`, `AUTHORIZED` hoặc trạng thái đối soát; bài này cố ý giới hạn ba kết quả để tập trung vào mocking.

Phân biệt hai exception được dùng trong mô hình:

- `GatewayUnavailableException`: adapter biết không thể yêu cầu xử lý trong trường hợp đang mô phỏng. Trong hệ thống thật, chỉ phân loại chắc chắn như vậy khi có bằng chứng request chưa được PSP chấp nhận.
- `PaymentOutcomeUnknownException`: adapter không thể kết luận PSP đã xử lý hay chưa, ví dụ mất kết nối sau khi gửi request.

Nếu thư viện chỉ ném một exception timeout chung, **adapter không được tự suy ra kết quả cuối**. Thiết kế phân loại lỗi phải dựa trên khả năng quan sát của SDK/protocol và chính sách đối soát.

## 6. Service thật: validation, charge, cập nhật trạng thái và biên nhận

```java
import java.util.Objects;

final class PaymentCheckoutService {
    private final PaymentGateway gateway;
    private final OrderPaymentPort orders;
    private final PaidReceiptPort receipts;

    PaymentCheckoutService(
            PaymentGateway gateway,
            OrderPaymentPort orders,
            PaidReceiptPort receipts) {
        this.gateway = Objects.requireNonNull(gateway);
        this.orders = Objects.requireNonNull(orders);
        this.receipts = Objects.requireNonNull(receipts);
    }

    PaymentOutcome pay(CheckoutRequest request) {
        validate(request);

        ChargeCommand command = new ChargeCommand(
                request.orderId(),
                request.amountMinor(),
                request.currency(),
                request.idempotencyKey());

        GatewayChargeResult result = gateway.charge(command);
        if (result == null || result.status() == null) {
            throw new IllegalStateException(
                    "Cổng thanh toán trả phản hồi không hợp lệ");
        }

        return switch (result.status()) {
            case APPROVED -> {
                String transactionId = result.transactionId();
                if (transactionId == null || transactionId.isBlank()) {
                    throw new IllegalStateException(
                            "Thiếu mã giao dịch thành công");
                }

                orders.markPaid(request.orderId(), transactionId);
                receipts.sendPaidReceipt(
                        request.customerEmail(),
                        request.orderId(),
                        transactionId);

                yield new PaymentOutcome(
                        CheckoutStatus.PAID, transactionId, null);
            }

            case DECLINED -> {
                String code = result.declineCode();
                if (code == null || code.isBlank()) {
                    throw new IllegalStateException(
                            "Thiếu mã lý do từ chối");
                }

                orders.markDeclined(request.orderId(), code);
                yield new PaymentOutcome(
                        CheckoutStatus.DECLINED, null, code);
            }

            case PENDING -> {
                orders.markPending(request.orderId());
                yield new PaymentOutcome(
                        CheckoutStatus.PENDING, null, null);
            }
        };
    }

    private void validate(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.customerEmail() == null
                || request.customerEmail().isBlank()
                || request.amountMinor() <= 0
                || !"VND".equals(request.currency())
                || request.idempotencyKey() == null
                || request.idempotencyKey().isBlank()) {
            throw new IllegalArgumentException(
                    "Yêu cầu thanh toán không hợp lệ");
        }
    }
}
```

### Hợp đồng của phiên bản minh họa

1. **Validation chạy trước mọi port**. Input sai không được gửi request thanh toán.
2. `ChargeCommand` chứa đúng order ID, số tiền, currency và idempotency key nhận từ yêu cầu hợp lệ.
3. `APPROVED` phải có transaction ID; sau đó service đánh dấu đơn đã trả tiền **trước khi** yêu cầu gửi biên nhận.
4. `DECLINED` cần decline code và không gửi biên nhận thành công.
5. `PENDING` được ghi là đang xử lý, không coi là đã thu tiền và không gửi biên nhận.
6. Nếu gateway ném exception, service **không ghi trạng thái cuối và không gửi receipt** trong lần gọi này.
7. Nếu trạng thái trả về `null` hoặc dữ liệu bắt buộc bị thiếu, service fail-fast.

**Giới hạn quan trọng:** Đây là mô hình **orchestration đồng bộ tối giản**. Nó chưa xử lý transaction phân tán, retry sau mất kết nối, callback/webhook đến trễ, deduplication ở database hay gửi email bất đồng bộ. Không dùng code này nguyên trạng như một hệ thống thu tiền production. Các vấn đề đó được phân tích ở phần sau để tránh hiểu sai các test.

## 7. Setup JUnit 5 và Mockito

Các test dùng `MockitoExtension` để khởi tạo mock cho ba port. `PaymentCheckoutService` luôn là **instance thật**.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.MethodSource;

import org.mockito.ArgumentCaptor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.stream.Stream;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PaymentCheckoutServiceTest {
    @Mock PaymentGateway gateway;
    @Mock OrderPaymentPort orders;
    @Mock PaidReceiptPort receipts;

    PaymentCheckoutService service;

    @BeforeEach
    void setUp() {
        service = new PaymentCheckoutService(
                gateway, orders, receipts);
    }

    private CheckoutRequest validRequest() {
        return new CheckoutRequest(
                "O-7",
                "buyer@example.test",
                250_000L,
                "VND",
                "pay-O-7-v1");
    }

    private ChargeCommand validCommand() {
        return new ChargeCommand(
                "O-7",
                250_000L,
                "VND",
                "pay-O-7-v1");
    }

    // Các test ở mục tiếp theo được đặt trong class này.
}
```

Trong code thực, hãy ghép các `@Test` được trình bày từ mục 8 trở đi **vào trong `PaymentCheckoutServiceTest`**. Các static imports đầu bài phục vụ toàn bộ các ví dụ. Không cần stub sẵn trong `@BeforeEach`: mỗi kịch bản tự quyết định gateway trả gì, để tránh unused stubbing khi input invalid.

`@Mock` trên interface là lựa chọn phù hợp. Không cần `@Spy` một SDK thật hoặc `@InjectMocks` cho service trong ví dụ, vì constructor injection đã hiển thị rõ ba dependency.

## 8. Kịch bản 1 — PSP xác nhận APPROVED

Đây là happy path: PSP xác nhận charge thành công cùng mã giao dịch.

```java
@Test
void thanhToanThanhCongThiDanhDauPaidVaGuiBienNhan() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.APPROVED,
                    "TX-99",
                    null));

    PaymentOutcome actual = service.pay(validRequest());

    assertEquals(
            new PaymentOutcome(
                    CheckoutStatus.PAID, "TX-99", null),
            actual);
    verify(gateway).charge(validCommand());
    verify(orders).markPaid("O-7", "TX-99");
    verify(receipts).sendPaidReceipt(
            "buyer@example.test", "O-7", "TX-99");
}
```

**Điều test bảo vệ:**

- Gateway nhận **đúng** order ID, số tiền, tiền tệ và idempotency key.
- Service trả trạng thái `PAID` và transaction ID theo phản hồi.
- Order được yêu cầu cập nhật thành công.
- Biên nhận chỉ được yêu cầu gửi với đúng khách hàng và mã giao dịch.

`ChargeCommand` là `record` nên Mockito so sánh giá trị bằng `equals(...)`: `validCommand()` tạo object mới nhưng vẫn khớp với command mà service xây từ request.

Đừng thay `verify(gateway).charge(validCommand())` bằng `verify(gateway).charge(any())` nếu mục tiêu là phát hiện việc gửi sai số tiền hoặc dùng khóa idempotency mới. Matcher quá rộng có thể làm test xanh dù contract bị vi phạm.

## 9. Kịch bản 2 — DECLINED là kết quả nghiệp vụ, không phải exception kỹ thuật

PSP có thể **từ chối một giao dịch hợp lệ về mặt kỹ thuật** vì hạn mức, chính sách hoặc lý do khác. Adapter trả mã từ chối an toàn thay vì ném `GatewayUnavailableException`.

```java
@Test
void biTuChoiThiGhiDeclinedVaKhongGuiBienNhan() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.DECLINED,
                    null,
                    "DO_NOT_HONOR"));

    PaymentOutcome actual = service.pay(validRequest());

    assertEquals(
            new PaymentOutcome(
                    CheckoutStatus.DECLINED, null, "DO_NOT_HONOR"),
            actual);
    verify(gateway).charge(validCommand());
    verify(orders).markDeclined("O-7", "DO_NOT_HONOR");
    verifyNoInteractions(receipts);
}
```

Không nên `assertThrows(...)` trong test này, vì **hợp đồng của service minh họa là trả một kết quả `DECLINED` bình thường**. Ứng dụng khác có thể dùng domain exception cho từ chối; điều quan trọng là phân biệt *từ chối rõ ràng* với *kết quả không biết do mất kết nối*.

Không gửi biên nhận “đã trả tiền” ở nhánh này. Hệ thống thực có thể gửi **thông báo thất bại riêng**, nhưng đó là một port và hợp đồng khác, không nên tái sử dụng `sendPaidReceipt(...)`.

## 10. Kịch bản 3 — PENDING không được coi là thành công

Một request có thể được tiếp nhận nhưng xử lý qua hàng đợi, xác thực bổ sung hoặc callback. Khi đó:

```java
@Test
void dangXuLyThiGhiPendingVaKhongGuiBienNhan() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.PENDING,
                    null,
                    null));

    PaymentOutcome actual = service.pay(validRequest());

    assertEquals(
            new PaymentOutcome(CheckoutStatus.PENDING, null, null),
            actual);
    verify(orders).markPending("O-7");
    verifyNoInteractions(receipts);
}
```

Điểm quan trọng là **PENDING không đồng nghĩa DECLINED hay PAID**. Một hệ thống thực cần cách đi tới trạng thái cuối như nhận webhook có xác thực, query API đối soát hoặc xử lý job định kỳ theo chính sách. Unit test này chỉ chứng minh service xử lý **phản hồi PENDING ngay lúc gọi**; không chứng minh tiến trình cập nhật sau đó hoạt động.

## 11. Kịch bản 4 — Đầu vào sai phải bị chặn trước charge

Không được gọi PSP với số tiền bằng 0, thiếu email/order ID, currency không được hỗ trợ hoặc idempotency key rỗng.

```java
static Stream<CheckoutRequest> invalidRequests() {
    return Stream.of(
            new CheckoutRequest(
                    "", "buyer@example.test", 250_000L,
                    "VND", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "   ", 250_000L,
                    "VND", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "buyer@example.test", 0L,
                    "VND", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "buyer@example.test", -1L,
                    "VND", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "buyer@example.test", 250_000L,
                    "USD", "pay-O-7-v1"),
            new CheckoutRequest(
                    "O-7", "buyer@example.test", 250_000L,
                    "VND", "")
    );
}

@ParameterizedTest
@MethodSource("invalidRequests")
void requestSaiThiKhongGoiBatKyPortNao(
        CheckoutRequest invalid) {
    assertThrows(IllegalArgumentException.class,
            () -> service.pay(invalid));

    verifyNoInteractions(gateway, orders, receipts);
}

@Test
void requestNullThiKhongGoiPortNao() {
    assertThrows(IllegalArgumentException.class,
            () -> service.pay(null));

    verifyNoInteractions(gateway, orders, receipts);
}
```

`verifyNoInteractions(...)` là một **ràng buộc nghiệp vụ thật** ở nhánh này: dữ liệu không hợp lệ không được tạo giao dịch PSP hoặc tác dụng phụ trạng thái/email. Không cần stub cổng thanh toán vì service phải ném exception **trước khi đụng gateway**.

**Giới hạn validation:** ví dụ chỉ kiểm tra email không blank, chưa kiểm tra định dạng email theo chính sách hệ thống; currency chỉ hỗ trợ `VND` để giữ đơn vị tiền rõ ràng. Khi production thêm currency khác, cần sửa validation và test tương ứng; đừng âm thầm coi amountMinor cho mọi đồng tiền cùng một quy tắc.

## 12. Kịch bản 5 — GatewayUnavailableException

Giả sử adapter biết **request chưa được PSP tiếp nhận**, nên có thể phân loại lỗi `GatewayUnavailableException`:

```java
@Test
void congKhongKhaDungThiKhongCapNhatTrangThaiHayGuiMail() {
    GatewayUnavailableException unavailable =
            new GatewayUnavailableException("Connection unavailable");
    when(gateway.charge(validCommand()))
            .thenThrow(unavailable);

    RuntimeException actual = assertThrows(
            GatewayUnavailableException.class,
            () -> service.pay(validRequest()));

    assertSame(unavailable, actual);
    verify(gateway).charge(validCommand());
    verifyNoInteractions(orders, receipts);
}
```

Trong service minh họa, exception được **truyền lên caller**. Nó không tự đánh dấu từ chối và không gửi biên nhận. Đối với hệ thống thật, caller hoặc một workflow ở tầng cao hơn phải có chính sách xử lý lỗi ổn định.

Không nên viết `catch (Exception) { markDeclined(...); }` cho mọi lỗi mạng: kết quả sai có thể gây thông báo “thất bại” sau khi PSP đã xử lý.

## 13. Kịch bản 6 — Timeout với kết quả chưa xác định

Đây là kịch bản dễ bị bỏ sót nhất: request có thể đã đến PSP, tiền **có thể đã bị trừ**, nhưng client không nhận được phản hồi do timeout.

```java
@Test
void ketQuaKhongChacChanThiKhongTuKetLuanPaidHayDeclined() {
    PaymentOutcomeUnknownException unknown =
            new PaymentOutcomeUnknownException(
                    "Response lost after request was sent");
    when(gateway.charge(validCommand()))
            .thenThrow(unknown);

    assertSame(
            unknown,
            assertThrows(
                    PaymentOutcomeUnknownException.class,
                    () -> service.pay(validRequest())));

    verify(gateway).charge(validCommand());
    verifyNoInteractions(orders, receipts);
}
```

**Không có tương tác với `orders` trong test này** chỉ có nghĩa service minh họa **không đưa ra quyết định cuối ngay lập tức**. Nó **không** có nghĩa trạng thái thực tế ở PSP là “chưa thanh toán”.

Trong production, một cơ chế khác có thể ghi `UNKNOWN`/`RECONCILIATION_REQUIRED` trong DB, sử dụng cùng idempotency key để query/đối soát, hoặc nhận webhook có chữ ký để xác định trạng thái cuối. Các cơ chế đó nên được mô hình hóa bằng port riêng và có test của chính chúng.

Đừng tạo một retry với **idempotency key mới** chỉ vì exception được ném. Cần tuân thủ hợp đồng deduplication và cách xử lý giao dịch không chắc chắn của PSP.

## 14. Kịch bản 7 — Phản hồi PSP không hợp lệ

Không nên công bố thanh toán thành công nếu adapter trả:

- `null` thay vì `GatewayChargeResult`.
- `status == null`.
- `APPROVED` nhưng không có transaction ID.
- `DECLINED` nhưng không có decline code trong hợp đồng ví dụ.

```java
@Test
void approvedNhungKhongCoTransactionIdThiBaoLoi() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.APPROVED,
                    "",
                    null));

    assertThrows(IllegalStateException.class,
            () -> service.pay(validRequest()));

    verifyNoInteractions(orders, receipts);
}

@Test
void declinedKhongCoMaLyDoThiBaoLoi() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.DECLINED,
                    null,
                    null));

    assertThrows(IllegalStateException.class,
            () -> service.pay(validRequest()));

    verifyNoInteractions(orders, receipts);
}

@Test
void gatewayTraNullThiBaoLoiThayViKetLuanDeclined() {
    when(gateway.charge(validCommand()))
            .thenReturn(null);

    assertThrows(IllegalStateException.class,
            () -> service.pay(validRequest()));

    verifyNoInteractions(orders, receipts);
}
```

Với hệ thống thật, việc thiếu transaction ID dù PSP nói thành công có thể cần đưa vào **luồng điều tra/đối soát** thay vì chỉ ném lỗi. Bài này dùng `IllegalStateException` để dễ phân biệt **vi phạm hợp đồng** với một kết quả `DECLINED` rõ ràng. Unit test mô tả chính sách đã chọn, không tự quyết định chính sách thanh toán cho mọi doanh nghiệp.

## 15. Khi cập nhật đơn hàng lỗi sau khi charge thành công

Một lỗi tinh vi xảy ra khi PSP đã xác nhận `APPROVED` nhưng lưu trạng thái đơn hàng thất bại. Ví dụ:

```java
@Test
void capNhatPaidLoiThiKhongGuiBienNhanNgay() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.APPROVED,
                    "TX-99",
                    null));

    doThrow(new IllegalStateException("Order DB unavailable"))
            .when(orders).markPaid("O-7", "TX-99");

    assertThrows(IllegalStateException.class,
            () -> service.pay(validRequest()));

    verify(gateway).charge(validCommand());
    verify(orders).markPaid("O-7", "TX-99");
    verifyNoInteractions(receipts);
}
```

Test trên xác nhận **biên nhận không được gửi sau khi cập nhật order ném lỗi**, bởi chính implementation gọi `markPaid` trước `sendPaidReceipt`. Nhưng PSP **có thể đã thu tiền thành công**. Đừng dùng `assertThrows` để kết luận giao dịch chưa xảy ra rồi retry charge bằng khóa mới.

Trong production, cần thiết kế để **khôi phục sự nhất quán** sau khi PSP và DB không đồng bộ: idempotency, lưu yêu cầu thanh toán, trạng thái trung gian, outbox, job đối soát và các quy tắc bù trừ phù hợp. Mockito unit test không bảo đảm tính nguyên tử giữa hai hệ thống.

## 16. Khi nào cần kiểm tra thứ tự bằng InOrder?

Thứ tự **cập nhật đơn hàng thành công trước khi yêu cầu gửi biên nhận** có thể là một hợp đồng đáng bảo vệ. Khi đó, trên nhánh `APPROVED`:

```java
@Test
void daGhiPaidRoiMoiGuiBienNhan() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.APPROVED,
                    "TX-99",
                    null));

    service.pay(validRequest());

    InOrder critical = inOrder(orders, receipts);
    critical.verify(orders).markPaid("O-7", "TX-99");
    critical.verify(receipts).sendPaidReceipt(
            "buyer@example.test", "O-7", "TX-99");
}
```

Chỉ kiểm tra **quan hệ cần thiết** giữa hai port. Nếu sau này thêm audit và metric độc lập, không tự động kéo chúng vào một chuỗi `InOrder` chỉ vì source code hiện viết theo thứ tự nào đó. Test quá khớp chi tiết triển khai sẽ dễ đỏ khi refactor vô hại.

**Giới hạn:** `InOrder` chỉ chứng minh các lời gọi mock được ghi theo thứ tự trong một lần chạy test. Nó **không** chứng minh DB đã commit trước khi email đến khách hàng. Muốn kiểm tra mối quan hệ commit/event thực tế phải dùng integration/architecture test phù hợp, ví dụ outbox.

## 17. ArgumentCaptor: đọc đúng thông tin gửi tới PSP

Một command thanh toán thường có nhiều trường. Nếu muốn assert rõ từng field sau bước Act, dùng `ArgumentCaptor<ChargeCommand>`:

```java
@Test
void captureLenhThanhToanVaKiemTraKhoaChongTrung() {
    when(gateway.charge(validCommand()))
            .thenReturn(new GatewayChargeResult(
                    GatewayChargeStatus.PENDING,
                    null,
                    null));

    service.pay(validRequest());

    ArgumentCaptor<ChargeCommand> commandCaptor =
            ArgumentCaptor.forClass(ChargeCommand.class);
    verify(gateway).charge(commandCaptor.capture());

    ChargeCommand sent = commandCaptor.getValue();
    assertEquals("O-7", sent.orderId());
    assertEquals(250_000L, sent.amountMinor());
    assertEquals("VND", sent.currency());
    assertEquals("pay-O-7-v1", sent.idempotencyKey());
}
```

Captor đặc biệt hữu ích khi command phức tạp, chứa metadata hoặc được chuẩn hóa trước khi gửi. Nếu `ChargeCommand` là một record nhỏ và cần khớp chính xác toàn bộ, `verify(gateway).charge(validCommand())` thường ngắn gọn hơn.

**Không dùng captor để làm PSP thực sự có tính idempotent.** Test chỉ bảo đảm service đã truyền đúng khóa. Việc PSP bỏ qua giao dịch trùng, lưu trạng thái khi retry và thời gian hiệu lực của khóa phải được kiểm tra ở cấp adapter/contract và thiết kế hệ thống.

## 18. Idempotency: điều gì mock chứng minh được và không chứng minh được?

Một khách hàng nhấn nút “Thanh toán” hai lần, hoặc hệ thống retry sau timeout, có thể gửi lại cùng thao tác. Nguyên tắc **không thu tiền hai lần** thường đòi cả phía ứng dụng lẫn PSP:

1. Xác định một **business payment operation** ổn định (ví dụ order ID + payment version).
2. Sử dụng cùng `idempotencyKey` cho những lần lặp thuộc **cùng thao tác logic**.
3. PSP/adapter phải thực hiện hợp đồng idempotency tương ứng; không giả định tất cả nhà cung cấp giống nhau về TTL, scope, tham số có thể lặp.
4. Ứng dụng phải có chính sách cập nhật trạng thái và xử lý response trễ, retry, webhook trùng.
5. Side effect như gửi email cần cơ chế tránh lặp riêng (đặc biệt khi xử lý bất đồng bộ).

Ví dụ test đơn giản về **truyền khóa**:

```java
verify(gateway).charge(new ChargeCommand(
        "O-7", 250_000L, "VND", "pay-O-7-v1"));
```

Điều này là cần thiết nhưng **không đủ** để nói ứng dụng đảm bảo exactly-once charge. Hai lần gọi `service.pay(...)` trong code demo sẽ tạo **hai lần gọi gateway**, dù gửi cùng idempotency key; Mockito không tự loại bỏ tương tác trùng. Nếu nghiệp vụ yêu cầu chỉ gọi PSP một lần, hãy bổ sung logic kiểm tra payment state/locking/idempotency ở SUT hoặc tầng điều phối tương ứng rồi test riêng hành vi ấy.

### Retry không phải “cứ lỗi là gọi lại”

`GatewayUnavailableException` hoặc `PaymentOutcomeUnknownException` cần chính sách khác nhau tùy khả năng request đã đến PSP. Một retry hợp lệ có thể dùng cùng khóa và tra cứu transaction, nhưng phải dựa vào **hợp đồng PSP và trạng thái lưu trữ**, không chỉ `catch (Exception)` rồi gửi lại charge ngay.

Đừng giả lập retry bằng `thenReturn(APPROVED)` sau `thenThrow(timeout)` mà quên đặt câu hỏi: **timeout lần đầu có thể đã charge hay chưa?** Test phải thể hiện chiến lược idempotency/reconciliation, không chỉ đạt nhánh code mong đợi.

## 19. Adapter thực tế: chỗ xử lý HTTP/SDK và ánh xạ phản hồi

Một adapter production có thể triển khai `PaymentGateway` và gọi SDK thật:

```java
final class ProviderPaymentAdapter implements PaymentGateway {
    private final ProviderClient client;

    ProviderPaymentAdapter(ProviderClient client) {
        this.client = java.util.Objects.requireNonNull(client);
    }

    @Override
    public GatewayChargeResult charge(ChargeCommand command) {
        ProviderResponse response = client.charge(
                command.orderId(),
                command.amountMinor(),
                command.currency(),
                command.idempotencyKey());

        // Các hàm chuyển đổi dưới đây chỉ mô tả trách nhiệm;
        // SDK thật phải có kiểu dữ liệu/cách phân loại tương ứng.
        return mapProviderResponse(response);
    }

    private GatewayChargeResult mapProviderResponse(
            ProviderResponse response) {
        throw new UnsupportedOperationException(
                "Cần adapter cụ thể của PSP");
    }
}
```

`ProviderClient` và `ProviderResponse` là **kiểu giả định của SDK**, không phải API của một PSP xác định. Snippet chỉ minh họa trách nhiệm adapter, không phải code sẵn sàng chạy: muốn compile cần định nghĩa hai kiểu SDK cùng logic `mapProviderResponse`.

Adapter thực tế nên:

- Ánh xạ trạng thái response của PSP sang các kết quả **APPROVED/DECLINED/PENDING** đúng ngữ nghĩa charge.
- Ánh xạ lỗi vận chuyển có khả năng biết chắc chưa gửi khác với lỗi **kết quả chưa xác định**.
- Truyền idempotency key theo tiêu chuẩn SDK.
- Bảo vệ thông tin nhạy cảm; không log token hoặc dữ liệu thẻ.
- Thiết lập timeout và retry theo hợp đồng của nhà cung cấp.
- Được kiểm thử **contract/integration** bằng sandbox hoặc test double hạ tầng phù hợp.

Một unit test của `PaymentCheckoutService` **không chứng minh adapter hoạt động đúng**. Nó chỉ chứng minh service phản ứng đúng trước các giá trị mà adapter **được giả định** sẽ cung cấp.

## 20. Mock, stub, fake, spy: chọn loại test double phù hợp

| Tình huống | Cách làm | Lý do |
| --- | --- | --- |
| Một charge trả `APPROVED` | Mockito `when(...).thenReturn(...)` | Kịch bản nhỏ, cố định |
| Một charge trả `DECLINED` hoặc `PENDING` | Stubbing có chủ đích | Điều khiển nhánh nghiệp vụ rõ |
| Gateway ném timeout/transport error | `thenThrow(...)` | Kiểm thử đường lỗi mà không phụ thuộc mạng |
| Muốn xác minh chính xác request tới PSP | `verify(...)` hoặc `ArgumentCaptor` | Kiểm tra số tiền, currency, key |
| Nhiều giao dịch có state/khóa idempotency giả lập | Fake in-memory theo hợp đồng hẹp | Dễ quản lý state hơn một Answer dài |
| Kiểm tra SDK HTTP thật | Contract/integration test | Mock không kiểm tra serialization/auth/timeout |
| Spy client mạng thật | Thường **tránh** | Có thể gây I/O ngoài ý muốn |

Mock và stub **không nhất thiết là hai class khác nhau**: một Mockito mock được cấu hình `thenReturn` đang đóng vai trò stub cho phản hồi. Một fake có state có thể cần thiết nếu bài test theo dõi nhiều yêu cầu/khóa, nhưng fake càng phức tạp càng dễ khác semantics PSP thật.

## 21. Thiết kế test dữ liệu: chọn kịch bản không chồng lấp

| Input/request | Gateway mock | Kỳ vọng trạng thái | Order port | Receipt port |
| --- | --- | --- | --- | --- |
| Hợp lệ | `APPROVED, TX-99` | `PAID` | `markPaid` | Gửi đúng 1 biên nhận |
| Hợp lệ | `DECLINED, DO_NOT_HONOR` | `DECLINED` | `markDeclined` | Không |
| Hợp lệ | `PENDING` | `PENDING` | `markPending` | Không |
| Số tiền bằng 0 | **Không gọi** | `IllegalArgumentException` | Không | Không |
| Currency không được hỗ trợ | **Không gọi** | `IllegalArgumentException` | Không | Không |
| Idempotency key rỗng | **Không gọi** | `IllegalArgumentException` | Không | Không |
| Hợp lệ | `GatewayUnavailableException` | Ngoại lệ | Không | Không |
| Hợp lệ | `PaymentOutcomeUnknownException` | Ngoại lệ, cần đối soát ở hệ thống lớn | Không trong service demo | Không |
| Hợp lệ | `APPROVED` thiếu transaction ID | `IllegalStateException` | Không | Không |
| Hợp lệ | `DECLINED` thiếu decline code | `IllegalStateException` | Không | Không |
| Hợp lệ | `null` | `IllegalStateException` | Không | Không |
| Hợp lệ | `APPROVED`, ghi order lỗi | Ngoại lệ ghi order | `markPaid` được thử | Không |

Bảng này giúp đảm bảo **hai loại lỗi khác nhau không bị gộp**: lỗi đầu vào được chặn trước cổng, còn lỗi gateway xảy ra **sau khi request được gửi**. Các tác dụng phụ bị cấm được verify tương ứng.

Test nên thất bại nếu:

- Service gắn `PAID` khi phản hồi vẫn `PENDING`.
- Service gửi biên nhận khi PSP từ chối hoặc chưa có transaction ID.
- Service gửi sai số tiền/tiền tệ hoặc làm mất idempotency key.
- Service tự đổi timeout thành `DECLINED` mặc dù chưa biết kết quả.
- Service gọi PSP với dữ liệu sai trước validation.

Test **không** nhất thiết thất bại khi developer thay tên helper nội bộ, đổi cấu trúc DTO bên trong adapter mà vẫn giữ contract, hoặc thêm metric độc lập được phép.

## 22. Các lỗi Mockito dễ gặp trong kiểm thử thanh toán

| Triệu chứng | Nguyên nhân phổ biến | Cách sửa |
| --- | --- | --- |
| Service nhận `null` từ gateway dù đã stub | `ChargeCommand` không khớp, thiếu key/currency/amount | Kiểm tra wanted/actual; stub đúng record và verify command |
| Test `APPROVED` xanh nhưng sai số tiền | Stub `any(ChargeCommand.class)` quá rộng, không verify command | Dùng literal record hoặc captor |
| `UnnecessaryStubbingException` ở test invalid input | Stub gateway trong `@BeforeEach` nhưng service dừng sớm | Dời stub vào đúng test |
| Test đòi exception cho `DECLINED` | Lẫn kết quả nghiệp vụ và lỗi kỹ thuật | Assert `PaymentOutcome.DECLINED` theo hợp đồng |
| Test dùng `thenReturn(null)` để giả lập DECLINED | Gây lỗi contract thay vì nhánh từ chối | Trả `GatewayChargeResult(DECLINED, ...)` |
| Biên nhận được gửi ở nhánh `PENDING` nhưng test không bắt lỗi | Chỉ assert trạng thái, quên side effect | `verifyNoInteractions(receipts)` |
| Test chỉ verify gateway, không assert PaymentOutcome | Không chứng minh service ánh xạ đúng trạng thái | Thêm `assertEquals(...)` |
| Test bị thay đổi khi refactor audit/metrics | `InOrder` hoặc `verifyNoMoreInteractions` ràng buộc quá rộng | Chỉ kiểm tra thứ tự/tập hành vi nghiệp vụ bắt buộc |
| `doThrow` không được gọi khi stub method void | Method/args không khớp hoặc SUT không đi tới | Kiểm tra flow, dùng `verify(...)` |
| Timeout bị xem là từ chối thanh toán | Thiếu phân loại outcome unknown | Tách trạng thái/chính sách đối soát |
| Retry dùng khóa idempotency mới | Mỗi attempt sinh UUID mới | Chọn khóa ổn định cho cùng payment operation |
| Unit test pass nhưng PSP thật trả trạng thái khác | Adapter mapping/SDK contract chưa được kiểm tra | Viết contract/integration test với sandbox |
| Test thất bại ngẫu nhiên khi dùng network sandbox | Unit test đang truy cập hạ tầng thật | Mock port, chuyển SDK test sang suite integration |

**Mẹo chẩn đoán:** trước khi thêm matcher `any()` cho test xanh, in/xem giá trị `ChargeCommand` **không nhạy cảm** và kiểm tra các trường. Một sai số tiền 250.000 → 25.000 hay một key khác là bug nghiêm trọng, không phải lỗi nhỏ về stubbing.

## 23. Giới hạn: webhook, đối soát, idempotency và transaction phân tán

Mockito unit test rất có ích nhưng **không thể một mình chứng minh**:

1. PSP đã ghi nhận **đúng một** giao dịch thực.
2. Một request timeout không bị charge hai lần.
3. Webhook đến trễ, trùng, đảo thứ tự vẫn được xử lý an toàn.
4. Event email được gửi đúng một lần khi DB commit và worker retry.
5. Adapter serialize amountMinor/currency và header idempotency đúng định dạng PSP.
6. Thông tin xác thực và chữ ký webhook được kiểm chứng đúng.
7. Số tiền cuối đã settlement, có hoàn tiền/chargeback hay không.

Một kế hoạch kiểm thử nhiều lớp:

```mermaid
flowchart TD
    U["Unit test PaymentCheckoutService + Mockito"] --> C["Contract test PaymentGatewayAdapter"]
    C --> I["Integration test với sandbox / test PSP"]
    I --> E["Workflow test: webhook, retry, outbox, đối soát"]
```

- **Unit test:** kiểm tra nhánh business logic khi adapter trả trạng thái hoặc exception đã mô tả.
- **Contract test:** kiểm tra chuyển đổi command/response/exception của adapter với SDK hoặc stub HTTP có kiểm soát.
- **Integration test:** kiểm tra tương tác với sandbox PSP, xác thực, serialization, callback, kết nối và lỗi hạ tầng.
- **Workflow/system test:** kiểm tra idempotency, out-of-order webhook, delayed response, xử lý retry và nhất quán trạng thái.

Với hệ thống thanh toán, ranh giới giữa “có một lời gọi `verify(gateway).charge(...)`” và “khách thực sự bị trừ tiền một lần” là rất lớn. Đừng dùng unit test để khẳng định tính chất mà chỉ môi trường tích hợp và thiết kế trạng thái mới có thể chứng minh.

## 24. Bài tập thực hành: cổng thanh toán vé xem sự kiện

Cho dịch vụ bán vé với interface:

```java
record TicketPaymentCommand(
        String bookingId,
        long amountVnd,
        String idempotencyKey) {
}

enum TicketGatewayStatus {
    ACCEPTED,
    REJECTED,
    WAITING
}

record TicketGatewayResult(
        TicketGatewayStatus status,
        String transactionId,
        String reasonCode) {
}

interface TicketPaymentGateway {
    TicketGatewayResult charge(TicketPaymentCommand command);
}

interface TicketBookingPort {
    void markPaid(String bookingId, String transactionId);
    void markRejected(String bookingId, String code);
    void markWaiting(String bookingId);
}

interface TicketIssuer {
    void issue(String bookingId);
}
```

Thiết kế `TicketCheckoutService` nhận ba port qua constructor, chặn `bookingId` rỗng/số tiền không dương/idempotency key rỗng. Hợp đồng trong bài tập:

- `ACCEPTED` có transaction ID → `markPaid` rồi `issue` đúng một lần, trả trạng thái thành công.
- `REJECTED` có reason code → `markRejected`, không phát vé.
- `WAITING` → `markWaiting`, không phát vé.
- Gateway ném `PaymentOutcomeUnknownException` → không tự đánh dấu rejected/paid; không phát vé; hệ thống thực cần đối soát.
- `ACCEPTED` thiếu transaction ID → báo lỗi hợp đồng và không phát vé.

### Bài test bắt buộc

1. **Thành công:** stub `ACCEPTED/TX-55`, assert kết quả và verify `charge` nhận đúng booking ID, amount, key.
2. **Bị từ chối:** stub `REJECTED/DO_NOT_HONOR`, verify `markRejected` và `verifyNoInteractions(ticketIssuer)`.
3. **Chờ xử lý:** stub `WAITING`, assert trạng thái chưa cuối và không phát vé.
4. **Đầu vào sai:** `@ParameterizedTest` với số tiền `0`, số tiền âm, booking ID chỉ khoảng trắng, key rỗng; verify không tương tác với port nào.
5. **Gateway timeout không rõ kết quả:** `thenThrow(new PaymentOutcomeUnknownException(...))`, verify không phát vé, không đánh dấu rejected.
6. **Phản hồi thiếu transaction ID:** assert lỗi; không phát vé.
7. **Lỗi markPaid:** dùng `doThrow(...)` trên port cập nhật booking; verify không phát vé, giải thích rủi ro tiền đã thu.
8. **Captor:** capture `TicketPaymentCommand`, assert giá trị key ổn định và không chứa thông tin thẻ.
9. **Thứ tự quan trọng:** dùng `InOrder` kiểm tra `markPaid` trước `issue`.
10. **Tự đánh giá:** chỉ ra test nào vẫn xanh nếu đổi PSP nhưng giữ nguyên `TicketPaymentGateway`, và test nào phải viết riêng cho adapter mới.

### Câu hỏi tự kiểm tra

- Vì sao `DECLINED` không nhất thiết phải được mô phỏng bằng exception?
- Vì sao timeout không đồng nghĩa “giao dịch thất bại”?
- Điều gì phân biệt `PENDING` với `APPROVED`?
- Vì sao dùng `long amountMinor` thay vì `double amount`?
- `verify(gateway).charge(command)` chứng minh được điều gì và **không** chứng minh được điều gì?
- Retry cùng khóa idempotency có bảo đảm exactly-once ở mọi PSP không?
- Vì sao test cần verify không gửi receipt hoặc phát vé ở nhánh đang chờ?
- Khi nào dùng `ArgumentCaptor` thay cho so sánh nguyên `record`?

## 25. Checklist trước khi đưa unit test cổng thanh toán vào suite

1. **SUT thật** có đang được gọi không, hay bạn vô tình mock cả service?
2. Các **port I/O** đã được inject qua constructor thay vì gọi static SDK/ngầm tạo client chưa?
3. **APPROVED, DECLINED, PENDING** có test tách biệt không?
4. **Lỗi đầu vào** có bị chặn trước khi gọi PSP không?
5. Test có khẳng định **đúng amountMinor và currency** bằng `verify`/Captor không?
6. Test có bảo vệ **idempotency key đúng và ổn định theo thao tác logic** không?
7. **APPROVED phải có transaction ID**, còn mã từ chối có được kiểm tra theo hợp đồng không?
8. **Không gửi receipt/issue ticket** ở nhánh từ chối, pending và lỗi chưa rõ kết quả chưa?
9. Nếu **ghi order fail sau charge thành công**, test và thiết kế vận hành có xem xét đối soát không?
10. Test có **strict stubbing hợp lý**, không stub sẵn mọi nhánh rồi bật lenient toàn cục không?
11. `InOrder` chỉ khóa những thứ tự nghiệp vụ bắt buộc chưa?
12. Các tính chất về **PSP thực, webhook, idempotency, retry và bảo mật** đã có kế hoạch integration/contract test riêng chưa?

Khi một dòng chưa rõ, cần xác định lại hợp đồng của gateway/adapter và trạng thái đơn hàng trước khi mở rộng Mockito stubbing. Thêm nhiều mock không thay thế được thiết kế nhất quán.

## 26. Tổng kết

**Mock cổng thanh toán để kiểm tra quyết định nghiệp vụ, không để giả vờ kiểm thử giao dịch ngân hàng thật.** Một `PaymentGateway` được inject giúp unit test điều khiển kết quả `APPROVED`, `DECLINED`, `PENDING`, lỗi kết nối và kết quả chưa chắc chắn. Trên **service thật**, ta assert `PaymentOutcome`, verify request chứa đúng số tiền/currency/idempotency key và kiểm tra những tác dụng phụ được phép.

Ba nguyên tắc cần nhớ: **không coi timeout là từ chối**, **không phát biên nhận khi chưa có xác nhận thành công**, và **không mặc định retry với khóa mới khi kết quả chưa rõ**. Mockito giúp phát hiện lỗi điều phối; contract/integration test và thiết kế idempotency, outbox, đối soát, webhook mới bảo vệ toàn bộ vòng đời thanh toán trong sản phẩm thực tế.
