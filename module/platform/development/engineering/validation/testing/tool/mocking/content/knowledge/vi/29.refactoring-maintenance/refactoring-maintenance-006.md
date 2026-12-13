# Cập nhật test khi thay cấu trúc nội bộ nhưng giữ hành vi công khai

Một lần **refactor** đúng nghĩa thay đổi cách tổ chức code nhưng **không cố ý thay đổi hành vi mà người dùng hoặc các thành phần phụ thuộc được phép quan sát**. Ta có thể chuyển validation sang class riêng, gộp các helper, tách mapper, dùng cache, đổi cách tính nội bộ hoặc chuyển một bước xử lý vào một collaborator thuần túy. Khi đó, unit test tốt nên tiếp tục xanh nếu hợp đồng vẫn đúng; test chỉ nên đỏ khi có sai lệch thật sự về kết quả, exception hoặc tác dụng phụ nghiệp vụ.

Trong dự án Java dùng Mockito, nguyên nhân khiến test đỏ sau refactor thường là **test kiểm tra quá sát cấu trúc**: `verify` mọi lời gọi, stub helper riêng của SUT, bắt số lần truy vấn không quan trọng hoặc `verifyNoMoreInteractions(...)` với cả metrics/cache. Nhưng chiều ngược lại cũng nguy hiểm: nếu bỏ hết interaction verification, một service có thể **gửi hai lệnh thanh toán, gọi nhầm tài khoản hoặc phát thông báo khi bị từ chối** mà test chỉ kiểm tra return value vẫn xanh.

Bài học thuộc chương **Tái cấu trúc và bảo trì** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, nơi ta thực hành dùng mock, stub, fake, spy, argument matcher, `verify` và `ArgumentCaptor` để cô lập dependency trong JUnit 5 và Mockito. Mục tiêu là biết **phần nào của test phải giữ nguyên, phần nào được sửa khi cấu trúc nội bộ thay đổi**, đồng thời duy trì khả năng phát hiện lỗi nghiệp vụ mà không khiến test dễ vỡ khi refactor.

## 1. Phân định “hành vi công khai” trước khi sửa test

**Hành vi công khai** trong bài này không chỉ là giá trị trả về của Java method. Nó còn bao gồm những gì quan sát được **qua ranh giới nghiệp vụ** mà service cam kết:

| Thành phần | Ví dụ hành vi cần giữ | Có thể thay đổi tự do nếu không thuộc hợp đồng? |
| --- | --- | --- |
| **Return value** | Trả `PAID` cùng mã giao dịch khi thanh toán thành công | Không |
| **Exception** | Input không hợp lệ ném `IllegalArgumentException` trước khi thu tiền | Không |
| **Lệnh có tác dụng phụ** | Chỉ gửi một `charge` với đúng khách hàng, đơn hàng và số tiền | Không |
| **Negative behavior** | Không thu tiền khi không có quyền; không phát sự kiện sau lỗi thanh toán | Không |
| **Thứ tự nghiệp vụ bắt buộc** | Chỉ phát `PaidEvent` sau khi cổng thanh toán chấp nhận | Không |
| **Helper private** | Đổi tên/tách/gộp validation và mapper | Có |
| **Chi tiết tổ chức code** | Constructor của helper thuần túy, số method private | Có |
| **Read-only lookup không có giới hạn riêng** | Cache hoặc gộp truy vấn để tối ưu | Thường có |
| **Telemetry mở rộng** | Thêm metric tracing/latency được cho phép | Có nếu không phải hợp đồng của bài test này |

Trong hệ thống thật, một metric **cũng có thể** thuộc hợp đồng vận hành/SLO hoặc tuân thủ; khi ấy cần test riêng bảo vệ metric. Ở ví dụ này, ta **quy định rõ** `MetricsPort` chỉ chứa telemetry không phải API nghiệp vụ của `checkout`, nên test thanh toán không khóa số lần gọi metrics.

Một nguyên tắc dễ nhớ: **tính ổn định của test được đo theo hợp đồng, không theo số dòng code được giữ nguyên**.

## 2. Test giòn trông như thế nào?

Giả sử một test yêu cầu:

```java
verify(permissions).canPay("C-7");
verify(payments).charge(expectedCharge);
verify(events).emit(expectedEvent);
verify(metrics).increment("checkout.paid");
verifyNoMoreInteractions(permissions, payments, events, metrics);
```

Nếu thêm một metric hợp lệ `checkout.validated`, test có thể thất bại ở `verifyNoMoreInteractions(metrics)` mặc dù **khách hàng vẫn bị thu đúng một lần và sự kiện vẫn đúng**. Nếu service dùng một cache để tránh gọi cổng đọc nhiều lần, một test khóa số lần đọc cũng có thể đỏ vô ích.

Ngược lại, test sau **quá yếu**:

```java
assertEquals(CheckoutStatus.PAID,
             service.checkout(request).status());
```

Nếu một implementation sai gọi cổng thanh toán hai lần rồi vẫn trả `PAID`, assertion này có thể không phát hiện lỗi. Cần một nhóm test tối thiểu gồm: kết quả, tham số cổng thu tiền, số lần gửi lệnh và hành vi bị cấm ở nhánh không hợp lệ.

**Tối ưu cần đạt:** không bỏ verification, mà **chọn đúng verification có lý do nghiệp vụ**.

## 3. Xây hợp đồng chung cho một ví dụ xuyên suốt

Ta dùng dịch vụ checkout nhận yêu cầu thanh toán VND với các quy tắc minh họa:

1. Mã đơn và mã khách hàng phải có; số tiền VND nguyên phải lớn hơn 0 và không vượt **50.000.000 VND** cho một giao dịch trong bài này.
2. Input sai phải bị từ chối **trước khi** hỏi quyền, gọi thanh toán hay phát sự kiện.
3. `PermissionPort.canPay(customerId)` trả `false` thì kết quả `DECLINED`; không gọi cổng thanh toán và không phát `PaidEvent`.
4. Nếu có quyền, service gọi `PaymentPort.charge(...)` **đúng một lần** với ID/số tiền chính xác.
5. Provider từ chối thì kết quả `DECLINED`; không phát sự kiện đã thanh toán.
6. Provider chấp nhận thì kết quả `PAID` kèm mã giao dịch, đồng thời phát **một** `PaidEvent` đúng ID/mã giao dịch.
7. Nếu cổng thanh toán ném exception thì exception đi ra ngoài và **không phát PaidEvent**.
8. Việc phát thêm các metric được phép thay đổi; không tự động coi số lượng metrics là hợp đồng nghiệp vụ.

Hạn mức 50 triệu chỉ là **giả định của ví dụ**, không phải thông tin pháp lý về các ngân hàng. `long amountVnd` đại diện số VND nguyên và tránh sai lệch của `double`.

```mermaid
flowchart TD
    A["CheckoutRequest"] --> B{"Input hợp lệ?"}
    B -- "Không" --> C["IllegalArgumentException"]
    C --> D["Không gọi business ports"]
    B -- "Có" --> E["PermissionPort.canPay"]
    E --> F{"Được phép?"}
    F -- "Không" --> G["DECLINED; không charge/emit"]
    F -- "Có" --> H["PaymentPort.charge một lần"]
    H --> I{"Provider chấp nhận?"}
    I -- "Không" --> J["DECLINED; không emit"]
    I -- "Có" --> K["PaidEventPort.emit một lần"]
    K --> L["PAID + providerId"]
```

Đây là **contract testable**: cả cách triển khai trước và sau refactor phải đáp ứng cùng sơ đồ.

## 4. Khai báo model và các port dùng cho cả hai phiên bản

Các kiểu dưới đây được khai báo **một lần** trong package bài tập và không phụ thuộc Mockito. Ta sử dụng Java 17 `record` để giữ DTO bất biến theo những trường đã khai báo.

```java
enum CheckoutStatus {
    PAID, DECLINED
}

record CheckoutRequest(
    String orderId,
    String customerId,
    long amountVnd
) {}

record ChargeInstruction(
    String orderId,
    String customerId,
    long amountVnd
) {}

record ChargeReceipt(
    boolean accepted,
    String providerId
) {}

record PaidEvent(
    String orderId,
    String providerId
) {}

record CheckoutResult(
    CheckoutStatus status,
    String reference
) {}

interface PermissionPort {
    boolean canPay(String customerId);
}

interface PaymentPort {
    ChargeReceipt charge(ChargeInstruction instruction);
}

interface PaidEventPort {
    void emit(PaidEvent event);
}

interface MetricsPort {
    void increment(String key);
}

interface CheckoutUseCase {
    CheckoutResult checkout(CheckoutRequest request);
}
```

`PermissionPort` là cổng **đọc/quyết định**; `PaymentPort` và `PaidEventPort` là các cổng có **tác dụng phụ**. Khi test unit, ta sẽ mock cả ba và `MetricsPort`. Không gửi tiền thật hoặc sự kiện thật từ test.

Một `ChargeReceipt(true, "TX-900")` trong unit test chỉ thể hiện **cổng giả** trả về phản hồi chấp nhận; nó không chứng minh ngân hàng ngoài đời đã commit giao dịch. Tính nguyên tử với database/broker, retry/idempotency và kết quả thực tế cần được xác minh ở tầng phù hợp.

## 5. Trước refactor: mọi bước nằm trong `CheckoutService`

Đây là phiên bản ban đầu. Nó khá dài vì giữ cả validation và mapping ngay trong một method, nhưng hợp đồng vẫn rõ:

```java
import java.util.Objects;

final class CheckoutService implements CheckoutUseCase {
    static final long MAX_AMOUNT_VND = 50_000_000L;

    private final PermissionPort permissions;
    private final PaymentPort payments;
    private final PaidEventPort events;
    private final MetricsPort metrics;

    CheckoutService(
        PermissionPort permissions,
        PaymentPort payments,
        PaidEventPort events,
        MetricsPort metrics
    ) {
        this.permissions = Objects.requireNonNull(permissions);
        this.payments = Objects.requireNonNull(payments);
        this.events = Objects.requireNonNull(events);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public CheckoutResult checkout(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.amountVnd() <= 0
                || request.amountVnd() > MAX_AMOUNT_VND) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        if (!permissions.canPay(request.customerId())) {
            metrics.increment("checkout.denied");
            return new CheckoutResult(CheckoutStatus.DECLINED, null);
        }

        ChargeInstruction instruction = new ChargeInstruction(
            request.orderId(), request.customerId(), request.amountVnd());

        ChargeReceipt receipt = payments.charge(instruction);
        if (receipt == null) {
            throw new IllegalStateException("Missing payment receipt");
        }
        if (!receipt.accepted()) {
            metrics.increment("checkout.declined");
            return new CheckoutResult(CheckoutStatus.DECLINED, null);
        }

        events.emit(new PaidEvent(
            request.orderId(), receipt.providerId()));
        metrics.increment("checkout.paid");
        return new CheckoutResult(
            CheckoutStatus.PAID, receipt.providerId());
    }
}
```

Điểm ổn ở phiên bản này là **dependency được tiêm qua constructor**; ta có thể cô lập những ranh giới ngoài bằng Mockito. Điểm khó bảo trì là `checkout` đang gánh quá nhiều việc. Khi mở rộng điều kiện validation, định dạng command hoặc event, method sẽ dài hơn.

Một refactor hợp lý là chuyển **logic thuần túy** sang các helper nhỏ, trong khi giữ nguyên `CheckoutUseCase.checkout(...)`, kiểu trả về, các exception công khai và ranh giới thanh toán/phát sự kiện.

## 6. Một test cũ dễ vỡ ngay cả khi SUT vẫn đúng

Ví dụ sau giả định test đã khởi tạo SUT và gọi `checkout` thành công:

```java
// Mỗi lời gọi có thể đúng, nhưng cả tập assertion này quá chặt.
verify(permissions).canPay("C-7");
verify(payments).charge(
    new ChargeInstruction("O-42", "C-7", 4_000L));
verify(events).emit(new PaidEvent("O-42", "TX-900"));
verify(metrics).increment("checkout.paid");
verifyNoMoreInteractions(
    permissions, payments, events, metrics);
```

Hệ quả:

- Nếu thêm metric `checkout.validated` trước khi hỏi quyền, `verifyNoMoreInteractions(metrics)` sẽ thất bại.
- Nếu một đường refactor có thêm lookup đọc được phép, assertion về toàn bộ interaction có thể thất bại.
- Nếu chỉ thêm helper private nhưng test spy/verify helper đó, test cũng có thể thất bại dù hành vi công khai không đổi.

**Nhận xét công bằng:** `verify(payments).charge(expected)` và `verify(events).emit(expected)` có giá trị thật, nhưng **chỉ kiểm tra các invocation khớp `expected`**. Nếu SUT gửi thêm một lệnh khác payload, chúng chưa chắc bắt được. Thay vì quét mọi tương tác trên mọi mock, ta nên verify **tổng số lệnh nguy hiểm theo method** rồi dùng captor kiểm tra nội dung.

`verifyNoMoreInteractions(...)` không phải luôn sai. Nó có thể rất đúng khi hợp đồng quy định một cổng protocol chỉ cho phép một tập lệnh đóng. Sai lầm là **dùng nó như câu kết mặc định cho mọi test**, kể cả metrics và các query phụ được phép thay đổi.

## 7. Sau refactor: tách helper thuần túy, giữ nguyên public API

Phiên bản mới vẫn có class `CheckoutService`, constructor với bốn port như cũ, method `checkout(CheckoutRequest)` và tất cả kết quả quan trọng giữ nguyên. Ta bổ sung ba helper thuần túy `CheckoutGuard`, `ChargeMapper`, `PaidEventFactory`.

**Đọc hai khối ở mục 5 và 7 như hai phiên bản thay thế của cùng file production**, không chép cả hai class `CheckoutService` vào cùng package đồng thời.

```java
final class CheckoutGuard {
    static final long MAX_AMOUNT_VND = 50_000_000L;

    void requireValid(CheckoutRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.amountVnd() <= 0
                || request.amountVnd() > MAX_AMOUNT_VND) {
            throw new IllegalArgumentException("Invalid checkout request");
        }
    }
}

final class ChargeMapper {
    ChargeInstruction from(CheckoutRequest request) {
        return new ChargeInstruction(
            request.orderId(),
            request.customerId(),
            request.amountVnd()
        );
    }
}

final class PaidEventFactory {
    PaidEvent accepted(CheckoutRequest request, ChargeReceipt receipt) {
        return new PaidEvent(request.orderId(), receipt.providerId());
    }
}
```

```java
import java.util.Objects;

final class CheckoutService implements CheckoutUseCase {
    private final PermissionPort permissions;
    private final PaymentPort payments;
    private final PaidEventPort events;
    private final MetricsPort metrics;

    // Các helper thuần túy được tạo thật, KHÔNG mock trong unit test.
    private final CheckoutGuard guard = new CheckoutGuard();
    private final ChargeMapper mapper = new ChargeMapper();
    private final PaidEventFactory eventFactory = new PaidEventFactory();

    CheckoutService(
        PermissionPort permissions,
        PaymentPort payments,
        PaidEventPort events,
        MetricsPort metrics
    ) {
        this.permissions = Objects.requireNonNull(permissions);
        this.payments = Objects.requireNonNull(payments);
        this.events = Objects.requireNonNull(events);
        this.metrics = Objects.requireNonNull(metrics);
    }

    @Override
    public CheckoutResult checkout(CheckoutRequest request) {
        guard.requireValid(request);

        // Telemetry bổ sung, KHÔNG đổi hợp đồng thanh toán của ví dụ.
        metrics.increment("checkout.validated");

        if (!permissions.canPay(request.customerId())) {
            metrics.increment("checkout.denied");
            return new CheckoutResult(CheckoutStatus.DECLINED, null);
        }

        ChargeReceipt receipt = payments.charge(mapper.from(request));
        if (receipt == null) {
            throw new IllegalStateException("Missing payment receipt");
        }
        if (!receipt.accepted()) {
            metrics.increment("checkout.declined");
            return new CheckoutResult(CheckoutStatus.DECLINED, null);
        }

        events.emit(eventFactory.accepted(request, receipt));
        metrics.increment("checkout.paid");
        return new CheckoutResult(
            CheckoutStatus.PAID, receipt.providerId());
    }
}
```

Thay đổi quan sát được ở tầng telemetry: bản mới thêm metric `checkout.validated` **sau validation thành công**. Ta đã khai báo metric có thể mở rộng và không thuộc contract nghiệp vụ của các test thanh toán. Các bất biến cần giữ:

- Input sai vẫn ném `IllegalArgumentException` trước permission/payment/event.
- Permission bị từ chối vẫn không có charge/event.
- Đúng ID/số tiền vẫn được gửi tới `PaymentPort` đúng một lần.
- Receipt từ chối/lỗi vẫn không phát `PaidEvent`.
- Receipt chấp nhận vẫn tạo đúng một event và trả mã giao dịch.

**Không cần sửa assertion trong unit test hợp đồng** chỉ vì `CheckoutGuard`/`ChargeMapper`/`PaidEventFactory` xuất hiện. Đây là dấu hiệu tốt: test đang bám vào kết quả thực sự chứ không bám vào việc nội bộ phải làm mọi thứ trong một method.

## 8. Một bộ JUnit 5 + Mockito dùng được cho cả trước và sau

Ta tạo mock **chỉ cho các port ngoài**; không tạo `@Mock CheckoutGuard` hay `@Spy CheckoutService`.

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceContractTest {
    @Mock PermissionPort permissions;
    @Mock PaymentPort payments;
    @Mock PaidEventPort events;
    @Mock MetricsPort metrics;

    CheckoutService service;

    @BeforeEach
    void createSut() {
        service = new CheckoutService(
            permissions, payments, events, metrics);
    }

    // Những @Test ở các mục sau được đặt vào class này.
}
```

Chọn `@BeforeEach` chỉ để **tạo SUT và dependency**, không stub mọi nhánh trong một fixture chung. Nếu có `MockitoExtension`, annotation `@Mock` được xử lý qua extension; không cần đồng thời gọi `MockitoAnnotations.openMocks(this)`.

**Điều kiện đối chiếu:** chạy cùng bộ test với implementation cũ ở mục 5, rồi thay implementation bằng bản mới ở mục 7 và chạy lại. Ta không khẳng định đã chạy build trong tài liệu này; các ví dụ mô tả cấu trúc test có thể thực hành ở dự án Java phù hợp.

## 9. Happy path: kiểm tra kết quả, tổng số charge và nội dung event

Test quan trọng nhất bắt được cả lỗi gửi nhầm dữ liệu và lỗi **charge trùng với payload khác**. Nó không verify metrics hay các helper thuần túy.

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

// Thêm phương thức này vào CheckoutServiceContractTest.
@Test
void paidCheckoutChargesOnceAndEmitsOneCorrectEvent() {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(new ChargeReceipt(true, "TX-900"));

    CheckoutResult result = service.checkout(
        new CheckoutRequest("O-42", "C-7", 4_000L));

    assertEquals(
        new CheckoutResult(CheckoutStatus.PAID, "TX-900"),
        result
    );

    ArgumentCaptor<ChargeInstruction> charges =
        ArgumentCaptor.forClass(ChargeInstruction.class);
    verify(payments, times(1)).charge(charges.capture());

    ChargeInstruction instruction = charges.getValue();
    assertEquals("O-42", instruction.orderId());
    assertEquals("C-7", instruction.customerId());
    assertEquals(4_000L, instruction.amountVnd());

    ArgumentCaptor<PaidEvent> emitted =
        ArgumentCaptor.forClass(PaidEvent.class);
    verify(events, times(1)).emit(emitted.capture());
    assertEquals(
        new PaidEvent("O-42", "TX-900"),
        emitted.getValue()
    );
}
```

Vì sao không chỉ viết `verify(payments).charge(eq(expected))`? Vì một lần gọi đúng **cộng** một lần gọi sai khác có thể vẫn thỏa verification khớp một `expected`. Dùng `times(1)` trên **toàn method** cùng captor bảo vệ số lượng bất kể payload, sau đó assert nội dung thật.

Mockito mock `PaymentPort` đã cô lập ngân hàng; mock `PaidEventPort` đã cô lập broker/notification. Test chỉ xác minh SUT **ra lệnh** đúng, không chứng minh hệ thống ngoài thực sự hoàn tất thanh toán hay giao event.

**Không cần `verifyNoMoreInteractions(permissions, payments, events, metrics)`.** Ở đây số lần charge và số event đã được ràng buộc; việc thêm metric mới không phải bug của hợp đồng checkout.

## 10. Nhánh không được phép: kiểm tra hành vi bị cấm

Trong nhánh permission=false, quyền cần được hỏi; nhưng **không được thu tiền hoặc phát event**.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Thêm vào CheckoutServiceContractTest.
@Test
void deniedPermissionNeverChargesOrPublishes() {
    when(permissions.canPay("C-7")).thenReturn(false);

    CheckoutResult result = service.checkout(
        new CheckoutRequest("O-42", "C-7", 4_000L));

    assertEquals(
        new CheckoutResult(CheckoutStatus.DECLINED, null),
        result
    );
    verifyNoInteractions(payments, events);
}
```

**Không viết** `verifyNoInteractions(permissions, payments, events, metrics)`: quyền cần được đọc để quyết định và metrics được phép chạy. Việc thay đổi cách thu thập telemetry hoặc tách validator không làm mất giá trị của test này.

Đây là verification phủ định **đúng và cần thiết**, khác với thói quen verify mọi lời gọi: nếu một refactor làm service vô tình charge trước khi kiểm tra quyền, test phải đỏ.

## 11. Input sai: không truy vấn các port nghiệp vụ

Với request sai ngay từ đầu, service đủ dữ liệu để ném exception. Không cần stub `permissions`.

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Thêm vào CheckoutServiceContractTest.
@Test
void invalidAmountIsRejectedBeforeBusinessPorts() {
    CheckoutRequest invalid =
        new CheckoutRequest("O-42", "C-7", 0L);

    assertThrows(IllegalArgumentException.class,
        () -> service.checkout(invalid));

    verifyNoInteractions(permissions, payments, events);
}
```

Tại sao không kiểm tra `metrics`? Với SUT minh họa, request sai chưa có metric; nhưng nhóm test này chỉ cam kết không chạm **các cổng nghiệp vụ**. Nếu product yêu cầu không được phát *bất kỳ* telemetry nào khi input sai, đó phải là hợp đồng được nêu và kiểm tra riêng.

Một refactor di chuyển `validate` sang helper khác **không yêu cầu thay đổi test**: điều test muốn giữ là **từ chối trước những I/O bị cấm**, không phải tên method private đang làm validation.

## 12. Provider từ chối hoặc ném lỗi: giữ nguyên hợp đồng thất bại

Với `ChargeReceipt(false, ...)`, service không được nói đã thanh toán và không được phát `PaidEvent`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Thêm vào CheckoutServiceContractTest.
@Test
void rejectedChargeDoesNotEmitPaidEvent() {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(new ChargeReceipt(false, "TX-DECLINED"));

    CheckoutResult result = service.checkout(
        new CheckoutRequest("O-42", "C-7", 4_000L));

    assertEquals(
        new CheckoutResult(CheckoutStatus.DECLINED, null),
        result
    );
    verifyNoInteractions(events);
}
```

Khi dependency trả `null` trái hợp đồng, cả hai implementation minh họa đều ném `IllegalStateException`. Test sau kiểm tra giá trị công khai được quy định, **không** kiểm tra method nội bộ đã phát hiện `null`:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Thêm vào CheckoutServiceContractTest.
@Test
void nullReceiptFailsWithoutPaidEvent() {
    when(permissions.canPay("C-7")).thenReturn(true);
    // Trả null tường minh để diễn đạt một phản hồi bất thường.
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(null);

    assertThrows(IllegalStateException.class,
        () -> service.checkout(
            new CheckoutRequest("O-42", "C-7", 4_000L)));

    verifyNoInteractions(events);
}
```

Khi provider ném exception, dùng `thenThrow` vì method `charge` **có giá trị trả về**:

```java
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Thêm vào CheckoutServiceContractTest.
@Test
void paymentFailureNeverPublishesPaidEvent() {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenThrow(new IllegalStateException("Provider unavailable"));

    assertThrows(IllegalStateException.class,
        () -> service.checkout(
            new CheckoutRequest("O-42", "C-7", 4_000L)));

    verifyNoInteractions(events);
}
```

**Giới hạn:** exception ở cổng thanh toán không chứng minh giao dịch thực tế chưa xảy ra; timeout có thể xảy ra sau khi provider đã nhận lệnh. Chính sách retry, idempotency và reconciliation cần thiết kế và kiểm thử riêng. Ở đây chỉ kiểm tra service **không phát sự kiện đã thanh toán khi nó không nhận được phản hồi thành công**.

## 13. Dùng parameterized tests bảo vệ ranh giới trước và sau refactor

Một helper validator mới dễ vô tình đổi toán tử `<`/`<=` hoặc `>`/`>=`. Trước khi refactor, cần có test ranh giới:

| Số tiền `amountVnd` | Hành vi mong đợi | Port được gọi? |
| --- | --- | --- |
| `-1` | `IllegalArgumentException` | Không có business port |
| `0` | `IllegalArgumentException` | Không có business port |
| `1` | Request hợp lệ; xét tiếp quyền | Có nếu cần |
| `50_000_000` | Request hợp lệ ở đúng hạn mức | Có nếu cần |
| `50_000_001` | `IllegalArgumentException` | Không có business port |

Test phía không hợp lệ:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Thêm vào CheckoutServiceContractTest.
@ParameterizedTest
@ValueSource(longs = {-1L, 0L, 50_000_001L})
void invalidAmountBoundariesNeverReachBusinessPorts(long amount) {
    assertThrows(IllegalArgumentException.class,
        () -> service.checkout(
            new CheckoutRequest("O-42", "C-7", amount)));

    verifyNoInteractions(permissions, payments, events);
}
```

Test phía hợp lệ:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

// Thêm vào CheckoutServiceContractTest.
@ParameterizedTest
@ValueSource(longs = {1L, 50_000_000L})
void validBoundaryAmountsAreChargedUnchanged(long amount) {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(new ChargeReceipt(true, "TX-BOUNDARY"));

    CheckoutResult result = service.checkout(
        new CheckoutRequest("O-42", "C-7", amount));

    assertEquals(CheckoutStatus.PAID, result.status());

    org.mockito.ArgumentCaptor<ChargeInstruction> captor =
        org.mockito.ArgumentCaptor.forClass(ChargeInstruction.class);
    verify(payments, times(1)).charge(captor.capture());
    assertEquals(amount, captor.getValue().amountVnd());
}
```

JUnit Jupiter cần dependency `junit-jupiter-params` tương thích để dùng `@ParameterizedTest`. Những test này bảo vệ điều kiện biên **bất kể** validation được viết inline, tách `CheckoutGuard` hay đổi cấu trúc hàm thuần túy.

## 14. Điều gì được sửa trong test khi thay đổi cấu trúc nội bộ?

Không phải “không được sửa test” một cách cứng nhắc. Có các thay đổi test **hợp lệ và cần thiết** nếu cách lắp ráp SUT hoặc hạ tầng test đã thay đổi:

| Thành phần test | Có thể cần cập nhật? | Ví dụ |
| --- | --- | --- |
| **Fixture/SUT construction** | Có | Constructor của service nhận thêm dependency thật mới |
| **Mock ngoài tại seam mới** | Có, nếu collaborator có I/O thật | Thay `PaymentPort` bằng `PaymentFacade` mới |
| **Dữ liệu xây test** | Có thể | Một DTO mới cho hợp đồng nội bộ, nhưng đầu vào public vẫn thế |
| **Tên helper private trong verification** | Nên **bỏ** verification đó | `validate()` chuyển sang `CheckoutGuard.requireValid()` |
| **Stub internal mapper** | Nên **bỏ**, chạy mapper thật | Không mock `ChargeMapper` thuần túy |
| **Assertion result public** | Không, nếu contract giữ nguyên | `PAID`, `DECLINED`, exception |
| **Assertion charge/event ở cổng nghiệp vụ** | Không, nếu contract giữ nguyên | Một charge, đúng amount, một `PaidEvent` |
| **Verify metrics nội bộ** | Chỉ giữ nếu metrics là hợp đồng test | Không bắt metric `checkout.validated` từ test thanh toán |

**Tư duy bảo trì đúng:** sửa cách *dựng hệ thống dưới test* khi cần, nhưng giữ nguyên cách *đánh giá hành vi công khai* trừ khi yêu cầu nghiệp vụ đã được phê duyệt thay đổi.

Nếu sau refactor class service đổi tên nhưng interface `CheckoutUseCase` còn nguyên, có thể chỉ thay một dòng trong factory fixture:

```java
CheckoutUseCase service = new RefactoredCheckoutService(
    permissions, payments, events, metrics);
```

Đây là ví dụ **một class thay thế theo giả định**, không phải class đã được khai báo ở mục 7. Ý nghĩa: test dùng kiểu interface công khai có thể giữ các assertion còn phần lắp ráp thay đổi.

## 15. Kiểm tra xem test đỏ là “đúng” hay “giòn”

Sau refactor, khi một test đỏ, đừng lập tức sửa assertion cho xanh. Hãy phân loại:

1. **Kết quả public khác:** trả `PAID` khi permission=false, hoặc bỏ exception input sai. Đây thường là regression thật; **sửa production code hoặc xác nhận yêu cầu mới**.
2. **Tác dụng phụ sai:** charge thêm lần, amount bị biến đổi, phát event trước khi provider chấp nhận. Regression thật; **giữ oracle**.
3. **Fixture không tạo được SUT:** constructor thêm collaborator. Có thể cần sửa cách setup **mà không sửa oracle**.
4. **Stub không dùng vì call graph thay đổi:** cảnh báo `UnnecessaryStubbingException`. Xóa/move stub thừa, không tắt strictness toàn bộ.
5. **Verification gắn helper/metrics bị sai:** đánh giá xem đó có phải hợp đồng không; nếu không, **bỏ verification thừa**.
6. **Lỗi timing khi có async:** xem completion, cleanup executor và lịch thread. Không tăng `sleep` tùy tiện.
7. **Test phụ thuộc static/global state:** cô lập nguồn trạng thái và vòng đời, không “reset cho hết lỗi”.

| Triệu chứng | Bước chẩn đoán đầu |
| --- | --- |
| `Wanted but not invoked` | Invocation đó là hợp đồng hay chỉ là helper cũ? |
| `TooManyActualInvocations` | Số lần có ý nghĩa ở ranh giới này không? |
| `NoInteractionsWanted` | Mock nào nhận lời gọi? Lời gọi đó có hợp lệ sau refactor? |
| `UnnecessaryStubbingException` | Stub cũ còn cần cho test nào? |
| `PotentialStubbingProblem` | SUT gọi đối số nào; stub mới/cũ có khớp contract? |
| `ClassCastException` trong generic | Có raw type/unchecked cast hoặc sai dữ liệu mock? |
| Test chạy riêng xanh, CI đỏ | Có shared mock, resource leak, async race hay fixture cạnh tranh? |

Không được ngộ nhận “test đỏ vì thay cấu trúc” nghĩa là test giòn. Nó có thể đang phát hiện **bug thật do refactor**. Phải xem **hành vi bị thay đổi** trước khi quyết định chỉnh test.

## 16. `verifyNoMoreInteractions`: bảo vệ protocol hay khóa toàn implementation?

Hai lựa chọn này không tương đương:

```java
// Thường quá rộng khi service có telemetry và lookup hợp lệ:
verifyNoMoreInteractions(permissions, payments, events, metrics);
```

và:

```java
// Bảo vệ một requirement cụ thể:
verify(payments, times(1)).charge(chargeCaptor.capture());
verify(events, times(1)).emit(eventCaptor.capture());
```

Đoạn thứ hai giả định `chargeCaptor` và `eventCaptor` đã được khai báo bằng `ArgumentCaptor` trong test trước khi verification. Nó ràng buộc **mỗi method nguy hiểm chỉ được gọi một lần**, bất kể payload, sau đó test đọc nội dung đã capture.

`verifyNoMoreInteractions` vẫn có ý nghĩa khi hợp đồng của một **port protocol hẹp** quy định rõ “ngoài đúng những lời gọi đã kiểm tra, không được có lời gọi nào khác trên port này”. Khi đó giới hạn nó vào **đúng mock có tập interaction đóng**; không truyền mọi mock chỉ để “test chặt hơn”.

Lưu ý:

- `verifyNoInteractions(mock)`: mock chưa có **bất kỳ invocation** nào.
- `verify(mock, never()).method(...)`: cấm **một invocation pattern**.
- `verifyNoMoreInteractions(mock)`: không còn invocation **chưa được xác minh** tại thời điểm gọi.
- `verify(mock, only()).method(...)`: method với đối số khớp là **tương tác duy nhất trên mock**.

Nếu SUT bất đồng bộ còn task chưa hoàn thành, các verification trên không tự cấm lời gọi **trong tương lai**.

## 17. `STRICT_STUBS` giúp giữ setup sạch khi refactor

JUnit 5 và MockitoExtension có thể sử dụng `Strictness.STRICT_STUBS` để phát hiện stub không dùng hoặc một số bất nhất giữa stub và invocation.

```java
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.junit.jupiter.MockitoExtension;
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@ExtendWith(MockitoExtension.class)
@MockitoSettings(strictness = Strictness.STRICT_STUBS)
class CheckoutStrictContractTest {
    // @Mock fields, @BeforeEach và @Test methods như ví dụ trước.
}
```

Một setup dễ vỡ trước refactor:

```java
@BeforeEach
void setUp() {
    when(permissions.canPay("C-7")).thenReturn(true);
    when(payments.charge(any(ChargeInstruction.class)))
        .thenReturn(new ChargeReceipt(true, "TX-DEFAULT"));
    service = new CheckoutService(
        permissions, payments, events, metrics);
}
```

Những stub trên thừa ở test invalid input hoặc permission=false; dưới `STRICT_STUBS` có thể gây `UnnecessaryStubbingException`. Nếu refactor bỏ một lời gọi từng dùng stub, lỗi strictness là tín hiệu để **rà lại fixture**.

**Cách sửa nên ưu tiên:** giữ `@BeforeEach` chỉ tạo SUT, đưa `when(...)` vào đúng test cần phản hồi đó. Đừng dùng `lenient()` ở mọi mock hoặc đổi sang `LENIENT` toàn suite chỉ vì code mới ít gọi một dependency hơn.

**Đừng nhầm strict stubs với kiểm tra mọi interaction.** Một method `void` chưa stub có thể bị gọi mà không mặc nhiên làm test thất bại; phải thêm `verifyNoInteractions`/`never` ở nơi quy tắc nghiệp vụ cấm.

## 18. Khi helper được tách thành dependency: mock hay dùng thật?

Giả sử `CheckoutGuard` hoặc `ChargeMapper` sau refactor được tiêm vào constructor:

```java
CheckoutService(
    PermissionPort permissions,
    PaymentPort payments,
    PaidEventPort events,
    MetricsPort metrics,
    CheckoutGuard guard,
    ChargeMapper mapper
) { /* ... */ }
```

Với các helper **thuần túy và chạy nhanh**, tạo instance thật:

```java
CheckoutGuard guard = new CheckoutGuard();
ChargeMapper mapper = new ChargeMapper();
// Truyền cả hai vào constructor mới khi lắp ráp fixture.
```

Nếu mock `CheckoutGuard` rồi stub `requireValid` cho “đúng”, test có thể ngừng kiểm tra validation thật. Nếu mock `ChargeMapper` và stub luôn command chuẩn, test không phát hiện SUT/mapper đang gửi sai amount. **Lạm dụng mock khi tách class có thể làm giảm khả năng phát hiện lỗi ngay trong một refactor tưởng như vô hại.**

Khi collaborator mới **thật sự chứa I/O**, thời gian, randomness hoặc một API không ổn định, có thể tạo port riêng và mock nó. Nhưng phải xác định:

- Giá trị từ port mới có thuộc đầu vào nghiệp vụ không?
- Những tương tác nào với port mới là một phần contract?
- Những assertion cũ trên result, charge, event còn phát hiện được lỗi nếu port mới stub sai/không được gọi không?

**Quy tắc chọn test double:** mock dependency ngoài để giữ test xác định; chạy logic nghiệp vụ thuần túy thật để test có ý nghĩa.

## 19. Đừng spy SUT để verify helper đã bị refactor

Anti-pattern:

```java
CheckoutService spyService = spy(new CheckoutService(
    permissions, payments, events, metrics));

// Đừng verify một helper private/implementation detail.
// verify(spyService).validate(request);
```

Ví dụ trên chỉ minh họa một ý định sai: `validate` của code cũ không phải public method có thể verify trực tiếp trên class ở mục 5. Để ép test kiểm tra method private, đôi khi legacy code dùng reflection hoặc framework hỗ trợ partial mocking, làm test lệ thuộc nặng vào cấu trúc.

Ngoài ra:

```java
when(spyService.checkout(request)).thenReturn(expectedResult);
```

có thể **thực thi `checkout` thật ngay trong lúc stubbing spy**, gây side effect lên `PaymentPort`. Và vì đã stub `checkout`, lúc test gọi lại có thể không còn kiểm tra logic SUT thật.

Nếu bắt buộc spy để chặn một method có tác dụng phụ trong legacy code, `doReturn(...).when(spy).method(...)` tránh chạy method được stub trong lúc setup — nhưng không làm constructor hoặc các method khác trở nên vô hại. Với ví dụ checkout, **không spy service**; mock `PermissionPort`, `PaymentPort` và `PaidEventPort` qua constructor là đủ.

## 20. Thứ tự lời gọi: giữ khi là hợp đồng, bỏ khi là chi tiết

Đôi khi thứ tự **là yêu cầu thật**. Chẳng hạn, chỉ được phát `PaidEvent` **sau khi** nhận receipt chấp nhận từ cổng thanh toán. Với SUT đồng bộ, có thể test thêm:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

// Nằm trong test happy path đã chạy SUT:
InOrder order = inOrder(payments, events);
order.verify(payments).charge(
    new ChargeInstruction("O-42", "C-7", 4_000L));
order.verify(events).emit(new PaidEvent("O-42", "TX-900"));
```

Nhưng `InOrder` chỉ kiểm tra **thứ tự invocation**, không tự chứng minh transaction ngoài đã commit hoặc task bất đồng bộ đã hoàn thành. Và không cần cố định thứ tự của metrics, cache hay formatter nếu hợp đồng không yêu cầu.

Test provider-denied và provider-exception với `verifyNoInteractions(events)` đã bảo vệ một số nhánh quan trọng của quan hệ **chỉ phát event khi charge thành công**. Việc thêm `InOrder` vào mọi test có thể làm suite dài hơn mà không tăng nhiều độ nhạy.

**Nếu refactor chuyển sang async**, thứ tự invocation không tự đảm bảo completion: phải có `CompletableFuture`/`Future`/latch và semantics rõ ràng cho hai bước.

## 21. Khi refactor thay đổi thời gian hoặc bất đồng bộ

Một refactor có thể giữ phương thức public `checkout` nhưng chuyển nội bộ sang worker/queue. Cần xem lại **hợp đồng đồng bộ**:

- Nếu `checkout` trước đây chỉ trả `PAID` **sau khi PaymentPort chấp nhận**, không thể tùy tiện trả `PAID` ngay khi enqueue nếu người gọi dựa vào kết quả cuối. Đó là **thay đổi hành vi**, không chỉ thay cấu trúc.
- Nếu contract ngay từ đầu là `submit` trả trạng thái `ACCEPTED/QUEUED`, chuyển worker có thể là refactor nội bộ, nhưng test cần chờ đúng completion signal của giai đoạn đang kiểm tra.
- Một lời gọi mock được ghi nhận không đồng nghĩa tác vụ đã hoàn thành; `verify(mock, timeout(...))` chỉ chờ invocation có điều kiện.

Ví dụ phương thức **khác**, có completion handle:

```java
java.util.concurrent.CompletionStage<CheckoutResult> stage =
    asyncCheckout.checkoutAsync(request);

CheckoutResult result = stage.toCompletableFuture()
    .get(1, java.util.concurrent.TimeUnit.SECONDS);

assertEquals(CheckoutStatus.PAID, result.status());
verify(payments, times(1)).charge(any());
```

Đây là snippet minh họa cho một `asyncCheckout` **giả định**, không phải method của `CheckoutService` đồng bộ đã khai báo. Nó chỉ cho thấy cách chờ completion trước khi verify; stage phải thực sự đại diện cho **toàn bộ thao tác muốn kiểm tra**. Nếu stage chỉ báo “đã enqueue”, test không được suy thành “đã thu tiền”.

Không khắc phục test flaky bằng `Thread.sleep(...)` tùy tiện. Đối với async lifecycle cần dùng future/latch, executor kiểm soát được và teardown giải phóng tài nguyên.

## 22. Mô tả lỗi chủ ý: test sau refactor có bắt được không?

Một cách đánh giá chất lượng là lập **fault matrix** thay vì đếm số dòng `verify`.

| Mã | Sai lệch cố ý sau refactor | Hợp đồng bị vi phạm | Test cần bắt |
| --- | --- | --- | --- |
| F1 | `CheckoutGuard` cho phép amount = 0 | Input sai phải từ chối | Invalid + boundary test |
| F2 | `ChargeMapper` chuyển amount 4.000 thành 400 | Thu đúng số tiền | Captor của `ChargeInstruction` |
| F3 | `ChargeMapper` gán customerId khác | Không thu nhầm khách | Captor của `ChargeInstruction` |
| F4 | Gọi `charge` hai lần với hai command khác nhau | Chỉ một charge | `times(1)` toàn method charge |
| F5 | Permission=false nhưng vẫn charge | Không thu khi bị cấm | `verifyNoInteractions(payments, events)` |
| F6 | Receipt declined nhưng vẫn emit event | Chỉ phát sự kiện khi accepted | `verifyNoInteractions(events)` |
| F7 | Đổi providerId trong `PaidEvent` | Event đúng giao dịch | Captor hoặc `equals` trên event |
| F8 | Nuốt exception provider rồi trả `PAID` | Lỗi không được báo thành công | `assertThrows` |
| F9 | Chỉ thêm metric `checkout.validated` | **Không** vi phạm contract checkout | Test nghiệp vụ **nên vẫn xanh** |
| F10 | Tách formatter thành 2 helper nhưng output giống nhau | **Không** vi phạm contract | Test nghiệp vụ **nên vẫn xanh** |

F1–F8 là mục tiêu **phát hiện bug**. F9–F10 là mục tiêu **độ bền trước refactor**. Một suite tốt nên thất bại với F1–F8 và vẫn đạt với F9–F10, trong phạm vi các kịch bản đã định.

**Không gọi bảng này là kết quả mutation testing đã chạy.** Nó là kế hoạch kiểm tra. Muốn kết luận mutant bị “killed”, phải tạo sai lệch trong môi trường cách ly, chạy test, ghi kết quả và khôi phục code.

### Mutation testing và giới hạn diễn giải

Công cụ như PIT có thể thay điều kiện hoặc giá trị trả về rồi chạy test. Nhưng:

- Không phải mọi lỗi nghiệp vụ như `charge` hai lần đều được mutator mặc định tạo ra.
- Mutant tương đương về hành vi có thể không bị test nào giết được.
- Mutation score tăng không có nghĩa test bền trước refactor vô hại.
- Không so sánh phần trăm nếu phạm vi class/mutator/test đã thay đổi.

Kết hợp mutation testing với **fault matrix thủ công** và review hợp đồng thường cho thông tin hữu ích hơn một con số bao phủ đơn lẻ.

## 23. Characterization tests cho code cũ thiếu tài liệu

Trong legacy code, có thể chưa biết hành vi thực tế đang được xem là hợp đồng. **Characterization test** ghi lại những hành vi quan sát được của hệ thống trước khi refactor để giảm rủi ro làm mất tính tương thích.

Quy trình:

1. Chọn một đường public API `checkout(...)` và một bộ input đại diện.
2. Ghi lại return value, exception, command/event quan trọng trên các port.
3. Xác định với chủ sở hữu nghiệp vụ **hành vi nào phải giữ** và **hành vi nào đang sai**.
4. Viết test vào hành vi đã được xác nhận là hợp đồng.
5. Refactor từng bước nhỏ, chạy test liên tục.
6. Sau khi hiểu domain hơn, loại test đang ghi nhớ một chi tiết implementation không có giá trị.

**Cảnh báo:** không mặc định “behavior hiện tại” luôn đúng. Nếu code cũ gửi hai email do bug, một characterization test cố định “hai email” sẽ bảo vệ bug đó. Khi gặp khác biệt, cần quyết định đó là **compatibility requirement**, **bug cần sửa** hay **telemetry có thể thay đổi**, không chỉ chép lại mọi lời gọi mock.

## 24. Tách tầng test để giảm thay đổi lan truyền

Một dự án có thể kiểm tra cùng một luồng qua các tầng:

| Tầng | Điều nên bảo vệ | Tác động khi chỉ refactor helper nội bộ |
| --- | --- | --- |
| **Unit test SUT** | Return/exception, lệnh tới port, dữ liệu payload, cấm side effect | Thường giữ nguyên |
| **Pure helper test** | Quy tắc/phép chuyển đổi phức tạp nếu được tách thành thành phần ổn định | Có thể thêm hoặc chuyển trách nhiệm |
| **Wiring test** | Spring bean/qualifier/constructor injection đúng implementation | Cập nhật nếu cấu hình DI đổi |
| **Adapter contract test** | Chuyển `ChargeInstruction` thành HTTP/SDK request đúng | Chỉ sửa nếu adapter hoặc contract provider đổi |
| **Integration test** | DB/broker/transaction/idempotency thật theo môi trường test | Không nên phụ thuộc tên helper trong service |

Ví dụ: nếu tách `ChargeMapper` thành class thuần, unit test `CheckoutService` đã có captor trên `PaymentPort` để bảo vệ amount và ID. **Không cần tạo test mới cho mọi getter/setter của mapper**. Nhưng nếu mapper có logic phức tạp, chẳng hạn làm tròn hoặc chuyển đơn vị tiền, test riêng tại ranh giới của mapper có thể hữu ích.

Nếu đổi Spring constructor/wiring, chỉ cần sửa các test khởi tạo context/fixture liên quan, không nhất thiết sửa expectation về thanh toán. Không nhầm `@InjectMocks` với Spring DI: Mockito injection không thay bean resolution của Spring, đặc biệt khi có nhiều implementation cùng interface.

## 25. Chiến lược refactor nhỏ, kiểm tra liên tục

```mermaid
flowchart TD
    A["Viết/đọc contract của SUT"] --> B["Chạy baseline trên code cũ"]
    B --> C["Nhận diện brittle verifies & thiếu oracle"]
    C --> D["Bổ sung test kết quả/side effect quan trọng"]
    D --> E["Refactor một phần nhỏ"]
    E --> F{"Test contract còn đạt?"}
    F -- "Không" --> G["Phân loại regression hay test quá chặt"]
    G --> H{"Hợp đồng có đổi?"}
    H -- "Có, ngoài phạm vi" --> I["Sửa production / thống nhất yêu cầu"]
    H -- "Không" --> J["Sửa fixture hoặc bỏ verify implementation"]
    I --> E
    J --> E
    F -- "Có" --> K["Chạy boundary + error + fault checks"]
    K --> L["Review và hợp nhất từng bước"]
```

**Gợi ý triển khai theo bước:**

1. Trước khi refactor, chạy những test hiện có và hiểu test đỏ sẵn.
2. Bổ sung những oracle còn thiếu: no charge khi denied, no event khi provider lỗi, payload đúng.
3. Tách **một helper thuần** như validation; chạy lại test contract.
4. Tách mapper; chạy lại test, nhất là amount/customerId.
5. Tách event factory; chạy lại happy/declined tests.
6. Chỉ sửa fixture nếu thực sự có thay đổi constructor/seam.
7. Bỏ các verification vào helper/metrics không thuộc hợp đồng; **không bỏ assertion bảo vệ side effect**.
8. Chạy test tích hợp cần thiết nếu thay đổi wiring, transaction hoặc adapter.
9. Review diff để chắc chắn không cố ý đổi public API hoặc chính sách lỗi mà chưa có yêu cầu.

Không đánh giá chất lượng bằng “ít dòng test hơn là tốt hơn” một cách tuyệt đối. Mục tiêu là **số assertion đúng hợp đồng đủ để phát hiện lỗi**, đồng thời không bị ảnh hưởng bởi thay đổi triển khai hợp lệ.

## 26. Bảng kiểm dành cho pull request refactor

| Câu hỏi review | Nếu chưa rõ cần làm gì? |
| --- | --- |
| Contract public trước/sau được viết ở đâu? | Nêu return, exception, lệnh và negative behavior |
| Có thay đổi nghĩa của `PAID`/`DECLINED`? | Nếu có, không còn là refactor thuần túy |
| Các lệnh có tác dụng phụ giữ đúng số lần không? | Dùng captor/`times` với method nguy hiểm |
| Input sai vẫn từ chối trước I/O? | Test validation và `verifyNoInteractions` |
| Provider declined/error có phát event sai không? | Test negative + exception |
| Test đang verify helper private, metrics, cache? | Xem lại coupling với implementation |
| `STRICT_STUBS` báo unused stub? | Chuyển/bỏ stub thừa, không lenient hàng loạt |
| Có mock cả helper thuần vừa tách? | Cân nhắc dùng object thật để kiểm tra logic |
| Có constructor/bean wiring mới? | Cập nhật fixture hoặc wiring test, giữ oracle |
| Có worker/thread mới? | Chờ completion, cleanup resource, kiểm tra semantics |
| Có dữ liệu timestamp/ID ngẫu nhiên? | Tiêm nguồn hoặc assert các trường thuộc hợp đồng |
| Có lỗi quan trọng bị lọt sau khi bỏ verification? | Thử fault matrix/mutation, bổ sung oracle cụ thể |
| Test xanh chỉ vì đã sửa expectation theo SUT? | So lại hợp đồng trước khi chấp nhận PR |

Checklist này là công cụ review, **không thay thế** yêu cầu nghiệp vụ hoặc quy trình CI của dự án.

## 27. Các anti-pattern thường gặp sau refactor

### 27.1. Sửa test cho giống implementation mới mà không hỏi nghiệp vụ

```java
// Production vô tình gửi 2 charges.
// Không nên sửa:
verify(payments, times(2)).charge(any());
```

Nếu hợp đồng là **một charge cho mỗi checkout**, test phải tiếp tục thất bại; sửa production, không sửa expectation.

### 27.2. Xóa toàn bộ verification vì “test brittle”

Chỉ giữ `assertEquals(PAID, result.status())` có thể bỏ sót việc thu nhầm tiền hoặc phát event sai. Giữ những verification quan trọng tại ranh giới nghiệp vụ, đặc biệt lệnh thanh toán.

### 27.3. Thêm `verifyNoMoreInteractions` trên tất cả mock cho “an toàn”

Điều này thường khóa metrics/cache và làm test đỏ khi tối ưu vô hại. Dùng khi **tập tương tác đóng** là yêu cầu trên một port hẹp, không phải một thói quen cuối test.

### 27.4. Dùng `lenient()` để che tất cả unused stubs

Sau refactor, nhiều stub cũ không còn dùng. Hãy xóa hoặc chuyển stub về test cần nó; `lenient` chỉ dành cho ngoại lệ có giải thích, không phải mục tiêu mặc định.

### 27.5. Stub chính method cần kiểm tra trên spy

```java
// Không bảo vệ logic checkout:
doReturn(new CheckoutResult(CheckoutStatus.PAID, "TX-900"))
    .when(spyService).checkout(request);
```

Khi test gọi `checkout`, nó có thể chỉ nhận giá trị từ stub thay vì thực thi logic thật. Mock các port ngoài, không mock method nghiệp vụ đang kiểm tra.

### 27.6. Chỉ verify đúng payload, bỏ sót payload phụ

`verify(payments).charge(expected)` không tự cấm `charge(unexpected)`. Nếu số lần tổng là hợp đồng, dùng `verify(payments, times(1)).charge(captor.capture())` rồi assert dữ liệu.

### 27.7. Dùng `Thread.sleep` để “ổn định” các test sau refactor async

Sleep không chứng minh worker hoàn thành, có thể gây flaky. Dùng completion signal phù hợp; cũng không suy rằng `verify(timeout(...))` là timeout của toàn tác vụ.

## 28. Câu hỏi tự kiểm tra

**Câu 1.** Một refactor tách `CheckoutGuard` và `ChargeMapper` nhưng giữ toàn bộ kết quả checkout. Có cần sửa mọi test để verify hai helper mới không?

**Trả lời:** Không. Test nên giữ assertion trên public result, exception, charge và event. Chỉ sửa fixture nếu constructor/seam thực sự đổi; helper thuần nên chạy thật.

**Câu 2.** Vì sao `verify(payments).charge(expected)` có thể bỏ sót một lệnh charge thứ hai?

**Trả lời:** Nó đếm những lời gọi **khớp expected**. Nếu còn một lời gọi khác payload, verification này vẫn có thể đạt. Với hợp đồng chỉ một charge tổng cộng, dùng `times(1)` trên toàn method và captor.

**Câu 3.** Thêm `metrics.increment("checkout.validated")` làm test đỏ ở `verifyNoMoreInteractions(metrics)`. Có nhất thiết phải sửa production code không?

**Trả lời:** Không. Nếu metric bổ sung được phép và không thuộc contract checkout, test có thể đã over-verify. Nên bỏ ràng buộc metrics khỏi test nghiệp vụ hoặc tách test chuyên biệt về telemetry.

**Câu 4.** Permission=false nhưng sau refactor lại có lời gọi `PaymentPort.charge`. Test phải xanh hay đỏ?

**Trả lời:** Đỏ. Đây là regression tác dụng phụ có thể gây thu tiền trái phép; `verifyNoInteractions(payments, events)` phải phát hiện được.

**Câu 5.** `STRICT_STUBS` báo một stub cũ không còn được dùng. Giải pháp mặc định là gì?

**Trả lời:** Kiểm tra kịch bản, xóa hoặc chuyển stub vào test thực sự cần. Không mặc định tắt strictness hoặc dùng `lenient()` toàn bộ.

**Câu 6.** Thay đổi constructor nhưng giữ `CheckoutUseCase.checkout` và mọi hành vi public. Có được sửa test không?

**Trả lời:** Có. Có thể sửa phần **assembly/fixture** để tạo SUT với collaborator mới. Các assertion hợp đồng nên giữ nguyên trừ khi yêu cầu đã thay đổi.

**Câu 7.** Khi refactor chuyển từ đồng bộ sang bất đồng bộ, chỉ cần thêm `verify(timeout(500))` có đủ không?

**Trả lời:** Không. Cần xác định contract đồng bộ/async có thực sự giữ nguyên không, chờ completion ở đúng phạm vi, quản lý executor và phân biệt invocation với hoàn thành công việc.

**Câu 8.** Nếu characterization test ghi lại behavior sai của code cũ, có nên bắt code mới lặp lại bug đó không?

**Trả lời:** Không tự động. Phải xác nhận hành vi nào là hợp đồng được chấp nhận và hành vi nào là bug cần sửa. Characterization test là bằng chứng hiện trạng, không thay thế quyết định nghiệp vụ.

**Câu 9.** Làm sao nhận biết một verification có ý nghĩa hay chỉ ràng buộc implementation?

**Trả lời:** Hỏi nó phát hiện bug nghiệp vụ cụ thể nào. Một charge trùng hoặc sai amount là bug đáng bắt; thêm metric hoặc đổi tên helper thường không phải.

**Câu 10.** Vì sao không thể chỉ dựa vào việc unit test Mockito xanh để kết luận ngân hàng đã thu tiền và broker đã ghi event thành công?

**Trả lời:** Vì mock thay thế các hệ thống ngoài. Unit test chứng minh SUT ra lệnh đúng; tương tác thực tế, transaction, idempotency và delivery phải có kiểm thử tích hợp/contract tương ứng.

**Ghi nhớ:** Refactor thành công **thay cấu trúc mà giữ hợp đồng**. Bảo vệ return value, exception, dữ liệu và số lần lệnh có tác dụng phụ; dùng `verifyNoInteractions`/`never` cho nhánh bị cấm, `ArgumentCaptor` để xem payload thật và `STRICT_STUBS` để giữ fixture sạch. Không bắt tên/số lần helper, metrics hoặc lookup không thuộc hợp đồng. Khi test đỏ sau refactor, hãy phân biệt **regression cần sửa ở production** với **verification gắn chặt implementation cần sửa ở test**. Cách tiếp cận này cho phép tái cấu trúc Java tự tin mà không đánh đổi khả năng phát hiện lỗi nghiệp vụ và không làm unit test dễ vỡ khi bảo trì.
