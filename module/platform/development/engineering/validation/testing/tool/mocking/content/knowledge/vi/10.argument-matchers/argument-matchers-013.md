# Chọn matcher vừa đủ chặt để phát hiện sai lệch nghiệp vụ

## 1. Mục tiêu: kiểm tra đúng hợp đồng, không khóa cứng chi tiết triển khai

Trong chương **Đối sánh tham số** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta sử dụng Mockito để cô lập phụ thuộc trong unit test Java. Khi đã biết `when(...)`, `verify(...)`, `eq(...)`, `any(...)` và `argThat(...)`, thử thách quan trọng nhất không còn là nhớ cú pháp. Đó là quyết định:

> **Đối số nào phải khớp tuyệt đối để phát hiện lỗi nghiệp vụ, và đối số nào có thể thay đổi mà không làm sai hợp đồng?**

Giả sử một dịch vụ gửi yêu cầu thu **14.500 cent** cho một đơn hàng. Test dùng:

~~~java
verify(paymentGateway).charge(
    anyString(),
    any(ChargeCommand.class)
);
~~~

có thể vẫn xanh khi code vô tình gửi **12.000 cent**, sai đơn vị tiền, hoặc dùng sai khóa chống xử lý trùng. Test chỉ chứng minh "có một lần gọi với chuỗi không null và một command không null", chứ không chứng minh yêu cầu thanh toán đúng.

Ở chiều ngược lại, nếu test so sánh chính xác một mã truy vết ngẫu nhiên hoặc bắt buộc DTO phải là *cùng instance*, nó có thể hỏng sau refactor hợp lệ dù số tiền, khóa giao dịch và kết quả không đổi.

**Matcher vừa đủ chặt** là matcher mà:

1. **Từ chối** những đầu vào vi phạm hợp đồng nghiệp vụ.
2. **Chấp nhận** những biến thể không quan trọng hoặc được hợp đồng cho phép.
3. Dễ đọc để đồng nghiệp hiểu **vì sao** một giá trị được kiểm tra.
4. Cho phép đổi cách dựng object, gọi helper hoặc sinh metadata mà không cần sửa test vô ích.

Bài này tập trung vào lựa chọn matcher trong cả **stubbing** và **verification**, kết hợp assertion trên kết quả, `ArgumentCaptor` và kiểm tra nhánh lỗi khi cần. Chúng ta không dùng Mockito chỉ để verify mọi lời gọi nội bộ.

### Kết quả học tập

Sau bài học, bạn có thể:

- Phân loại trường trong một request thành **bắt buộc chính xác**, **bắt buộc thỏa quy tắc**, hoặc **không liên quan tới test hiện tại**.
- Phát hiện vì sao `any()` quá rộng có thể che lỗi số tiền, ID, currency, quyền truy cập hoặc idempotency.
- Dùng literal, `eq(...)`, `argThat(...)` và `ArgumentCaptor` theo một tiêu chí thống nhất.
- Giải thích khác biệt giữa **stub rộng để điều khiển nhánh** và **verify chặt để bảo vệ hợp đồng**.
- Thiết kế test "đổi một lỗi nghiệp vụ nhỏ thì phải đỏ; refactor hợp lệ thì vẫn xanh".
- Tránh lỗi trộn matcher với literal, so sánh bằng identity, không xử lý null và kiểm tra thừa số lần gọi.

> Các ví dụ dùng **Java 17+**, **JUnit Jupiter** và **Mockito**, mô phỏng xử lý thanh toán bằng test double. Đây là ví dụ đào tạo: không gửi yêu cầu thu tiền thật và không chứng minh tính đúng đắn của cổng thanh toán ngoài hệ thống.

## 2. Bắt đầu từ ma trận ràng buộc nghiệp vụ

Trước khi viết một matcher, hãy liệt kê các trường của yêu cầu gửi qua ranh giới phụ thuộc. Ví dụ:

| Trường gửi tới cổng thanh toán | Ý nghĩa nghiệp vụ | Cần kiểm tra như thế nào? |
| --- | --- | --- |
| `merchantId` | Xác định tài khoản nhận tiền | **Đúng giá trị** của merchant được cấu hình |
| `orderId` | Gắn giao dịch với đơn hàng | **Đúng mã đơn** từ yêu cầu |
| `amountCents` | Số tiền thực tế yêu cầu thu | **Đúng tổng tiền** đã tính, không chỉ "lớn hơn 0" |
| `currency` | Đơn vị của số tiền | **Đúng mã tiền tệ** theo hợp đồng, ví dụ `VND` |
| `idempotencyKey` | Tránh xử lý một giao dịch trùng lặp theo chiến lược của hệ thống | **Đúng quy tắc tạo khóa**, ổn định với cùng đơn hàng |
| `traceId` | Theo dõi một lần xử lý trong log | Thường chỉ cần **khác null, không rỗng** nếu giá trị cụ thể không thuộc hợp đồng |

Từ bảng này, ta biết tại sao `any(ChargeCommand.class)` là quá rộng cho một test kiểm tra lệnh thu tiền. Ta cũng biết vì sao so sánh **toàn bộ** `ChargeCommand` bằng một object cố định có thể quá chặt nếu `traceId` thay đổi trong mỗi request.

Cách phân loại ba mức:

- **Mức A — giá trị chính xác:** mã đơn, số tiền, đơn vị tiền, khóa chống trùng. Đây là các trường mà sai một ký tự hoặc một cent có thể làm sai nghiệp vụ.
- **Mức B — quy tắc hoặc tập giá trị:** trace ID không rỗng, ngày giao hàng thuộc khoảng chấp nhận, tập quyền chứa quyền bắt buộc. Không nhất thiết biết chính xác giá trị.
- **Mức C — không thuộc kịch bản:** metadata tùy chọn của adapter, một trường ghi log không liên quan. Có thể không cần kiểm tra hoặc tách thành test riêng.

**Lưu ý:** A/B/C không cố định cho mọi dự án. Nếu hệ thống yêu cầu `traceId` phải được chuyển nguyên vẹn xuyên suốt một luồng, nó chuyển sang **Mức A**. Nếu currency đã được đảm bảo bởi một kiểu `Money` không cho phép giá trị khác, vẫn cần quyết định test ở ranh giới nào sẽ bảo vệ invariant đó.

## 3. Ví dụ xuyên suốt: CheckoutService gửi lệnh thu tiền

Ứng dụng nhận đơn hàng có tổng tiền hàng và phí giao hàng. `CheckoutService` tính tổng, yêu cầu cổng thanh toán thu tiền, sau đó yêu cầu gửi biên nhận khi thanh toán được chấp nhận.

Ta tạo một cổng thanh toán `PaymentGateway` và bộ gửi biên nhận `ReceiptSender`. Hai interface này được mock; logic của `CheckoutService` được chạy thật.

~~~java
package example.checkout;

record OrderRequest(
    String orderId,
    String buyerEmail,
    long itemsCents,
    long deliveryCents
) {}

record ChargeCommand(
    String orderId,
    long amountCents,
    String currency,
    String idempotencyKey,
    String traceId
) {}

record ChargeResult(boolean approved, String reference) {}

record CheckoutReceipt(
    String orderId,
    long paidCents,
    String paymentReference
) {}

interface PaymentGateway {
    ChargeResult charge(String merchantId, ChargeCommand command);
}

interface ReceiptSender {
    void send(String email, CheckoutReceipt receipt);
}

interface RequestIdGenerator {
    String nextId();
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String orderId) {
        super("Payment declined: " + orderId);
    }
}
~~~

Dịch vụ:

~~~java
package example.checkout;

final class CheckoutService {
    private final PaymentGateway payments;
    private final ReceiptSender receipts;
    private final RequestIdGenerator requestIds;
    private final String merchantId;

    CheckoutService(
        PaymentGateway payments,
        ReceiptSender receipts,
        RequestIdGenerator requestIds,
        String merchantId
    ) {
        this.payments = payments;
        this.receipts = receipts;
        this.requestIds = requestIds;
        this.merchantId = merchantId;
    }

    CheckoutReceipt checkout(OrderRequest order) {
        if (order == null
                || order.orderId() == null
                || order.orderId().isBlank()
                || order.buyerEmail() == null
                || order.buyerEmail().isBlank()
                || order.itemsCents() < 0
                || order.deliveryCents() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        long total = Math.addExact(
            order.itemsCents(), order.deliveryCents()
        );

        ChargeCommand command = new ChargeCommand(
            order.orderId(),
            total,
            "VND",
            "order:" + order.orderId(),
            requestIds.nextId()
        );

        ChargeResult result = payments.charge(merchantId, command);
        if (!result.approved()) {
            throw new PaymentDeclinedException(order.orderId());
        }

        CheckoutReceipt receipt = new CheckoutReceipt(
            order.orderId(), total, result.reference()
        );
        receipts.send(order.buyerEmail(), receipt);
        return receipt;
    }
}
~~~

Các giả định của ví dụ:

- Tiền được mô hình hóa bằng `long` có đơn vị cent để minh họa phép cộng chính xác; trong hệ thống thật phải kiểm soát overflow, currency và invariant của số tiền.
- Trong code này, khóa `"order:" + orderId` là quy tắc idempotency **được chọn cho bài tập**. Triển khai production phải xem xét khả năng xử lý lại, thay đổi số tiền và yêu cầu của cổng thanh toán.
- `RequestIdGenerator` mô phỏng nguồn sinh trace ID, không phải một cổng thanh toán khác.
- Nếu `payments.charge(...)` trả `null`, ví dụ có thể ném `NullPointerException`; kiểm thử giao thức lỗi hoặc timeout cần bổ sung hợp đồng riêng.

Sơ đồ ranh giới:

~~~mermaid
flowchart LR
    T[JUnit test] --> S[CheckoutService thật]
    S --> G[PaymentGateway mock]
    S --> R[ReceiptSender mock]
    S --> I[RequestIdGenerator mock]
    G --> C["merchantId + ChargeCommand"]
    C --> A["A: orderId, amount, currency, idempotencyKey"]
    C --> B["B: traceId hợp lệ"]
~~~

## 4. Test quá rộng: xanh ngay cả khi số tiền gửi đi sai

Giả sử trong lớp test JUnit Jupiter có các mock:

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock PaymentGateway payments;
    @Mock ReceiptSender receipts;
    @Mock RequestIdGenerator requestIds;

    // Các test ở các mục tiếp theo đặt trong lớp này.
}
~~~

Một test kém bảo vệ hợp đồng có thể viết:

~~~java
@Test
void weakTestOnlyChecksThatGatewayWasCalled() {
    when(requestIds.nextId()).thenReturn("trace-001");
    when(payments.charge(
        anyString(), any(ChargeCommand.class)
    )).thenReturn(new ChargeResult(true, "PAY-1"));

    CheckoutService service = new CheckoutService(
        payments, receipts, requestIds, "merchant-main"
    );

    service.checkout(new OrderRequest(
        "ORD-101", "buyer@example.test", 12_000L, 2_500L
    ));

    // Quá rộng: không kiểm tra mã đơn, amount, currency,
    // idempotency key hay traceId.
    verify(payments).charge(
        anyString(), any(ChargeCommand.class)
    );
}
~~~

Test trên chứng minh có một lời gọi khớp loại đối số, nhưng **không bảo vệ việc thu đủ 14.500 cent**.

Để thấy nguy cơ, giả sử một lần refactor vô tình làm sai `ChargeCommand`:

~~~java
// MINH HỌA BUG: không cộng phí giao hàng vào số tiền thu.
ChargeCommand command = new ChargeCommand(
    order.orderId(),
    order.itemsCents(), // SAI: phải là total = items + delivery
    "VND",
    "order:" + order.orderId(),
    requestIds.nextId()
);
~~~

Với stubbing và verify rộng trong test yếu, lệnh thu tiền vẫn được chấp nhận và phép verify vẫn có thể pass. Nếu kết quả mà service trả về vẫn được tạo từ `total` đúng thì assertion trên `CheckoutReceipt` cũng **chưa chắc phát hiện** số tiền sai được gửi tới payment gateway.

Đó là **lỗ hổng quan sát ở ranh giới**: lệnh gửi ra ngoài sai, còn kết quả trả về trong bộ nhớ có thể đúng. Chúng ta cần một phép verify kiểm tra nội dung command.

## 5. Test đúng hợp đồng: stubbing đủ rộng, verification đủ chặt

Một phương pháp dễ đọc là:

1. **Arrange:** stubbing rộng vừa đủ để mock trả phản hồi cho nhánh đang kiểm thử.
2. **Act:** gọi hành vi thật một lần.
3. **Assert:** kiểm tra kết quả công khai của dịch vụ.
4. **Verify:** kiểm tra chính xác các trường nghiệp vụ ở cổng thanh toán.

~~~java
@Test
void chargesCorrectAmountCurrencyAndIdempotencyKey() {
    when(requestIds.nextId()).thenReturn("trace-001");
    when(payments.charge(
        anyString(), any(ChargeCommand.class)
    )).thenReturn(new ChargeResult(true, "PAY-1"));

    CheckoutService service = new CheckoutService(
        payments, receipts, requestIds, "merchant-main"
    );

    OrderRequest order = new OrderRequest(
        "ORD-101", "buyer@example.test", 12_000L, 2_500L
    );

    CheckoutReceipt actual = service.checkout(order);

    // Kết quả công khai của service.
    CheckoutReceipt expectedReceipt = new CheckoutReceipt(
        "ORD-101", 14_500L, "PAY-1"
    );
    assertEquals(expectedReceipt, actual);

    // Dữ liệu gửi ra ranh giới thanh toán phải đúng hợp đồng.
    verify(payments).charge(
        eq("merchant-main"),
        argThat(command ->
            command != null
                && "ORD-101".equals(command.orderId())
                && command.amountCents() == 14_500L
                && "VND".equals(command.currency())
                && "order:ORD-101".equals(command.idempotencyKey())
                && command.traceId() != null
                && !command.traceId().isBlank()
        )
    );

    // Biên nhận gửi đi cũng phải đúng dữ liệu.
    verify(receipts).send(
        "buyer@example.test", expectedReceipt
    );
}
~~~

**Vì sao stubbing ở đầu lại dùng `anyString()` và `any(ChargeCommand.class)`?** Mục tiêu của stubbing là đưa dịch vụ qua nhánh `APPROVED` để sau đó có thể quan sát lệnh gửi ra. Nếu sử dụng một expected command cực kỳ chính xác ngay trong stubbing, khi code gửi sai số tiền, stub có thể **không khớp** và trả `null`, khiến test hỏng ở `NullPointerException` trước khi tới verification. Stubbing rộng có chủ đích và verification chặt giúp thông báo thất bại chỉ rõ **hợp đồng đầu vào sai**.

**Vì sao `traceId` chỉ cần không rỗng?** Trong hợp đồng minh họa, trace token dùng phục vụ truy vết; exact token được sinh ra không phải giá trị mà nghiệp vụ thu tiền cần cố định. Nếu hệ thống yêu cầu trace được truyền nguyên vẹn từ request tới gateway, hãy thay điều kiện bằng equality với trace gốc.

**Vì sao `eq("merchant-main")`?** Phương thức `charge` có hai tham số. Khi tham số command dùng `argThat`, tất cả tham số còn lại của **cùng lời gọi** phải dùng matcher. `eq` giúp giữ kiểm tra merchant chính xác và tuân thủ quy tắc Mockito.

Không cần thêm `verifyNoMoreInteractions(payments, receipts, requestIds)` theo thói quen. Nếu hợp đồng chỉ quan tâm một yêu cầu thu tiền đúng và một yêu cầu gửi biên nhận đúng, cấm mọi lời gọi khác có thể làm test dễ vỡ khi bổ sung một tương tác hợp lệ.

## 6. Thang độ chặt: từ quá rộng đến không cần thiết

Đối với `ChargeCommand`, những cách viết này có ý nghĩa khác nhau:

| Cách verify | Bảo vệ được gì? | Vấn đề |
| --- | --- | --- |
| `verify(payments).charge(anyString(), any())` | Có lời gọi phù hợp về hình thức | Quá rộng, có thể chấp nhận command null và merchant tùy ý |
| `verify(payments).charge(anyString(), any(ChargeCommand.class))` | Có command đúng kiểu, không null | Vẫn che sai số tiền, currency, idempotency |
| `verify(payments).charge(eq("merchant-main"), any(ChargeCommand.class))` | Đúng merchant và command có kiểu phù hợp | Chưa bảo vệ dữ liệu trong command |
| `verify(payments).charge(eq("merchant-main"), argThat(rule))` | Kiểm tra đúng các bất biến đã chọn | Phù hợp khi chỉ một số trường cần ràng buộc |
| `verify(payments).charge(eq("merchant-main"), eq(expectedCommand))` | Kiểm tra toàn bộ theo `equals()` | Tốt khi mọi trường (kể cả trace) phải chính xác và ổn định |
| `verify(payments).charge(eq("merchant-main"), same(expectedCommand))` | Đúng cùng instance | Thường quá chặt khi service tự tạo command mới |

Mức "đúng" không phải luôn là hàng dùng `argThat`. Nếu một record có toàn bộ trường cố định và quan trọng, **giá trị cụ thể** hoặc `eq(expectedCommand)` thường ngắn gọn và rõ nhất. Nếu chỉ một số trường thuộc hợp đồng, `argThat` hoặc captor thích hợp hơn.

### Giá trị cụ thể khi không cần matcher nào

Với `ReceiptSender`, cả email và receipt đều đã biết:

~~~java
verify(receipts).send(
    "buyer@example.test",
    new CheckoutReceipt("ORD-101", 14_500L, "PAY-1")
);
~~~

Mockito sẽ so sánh đối số theo `equals()` thông thường. `CheckoutReceipt` là `record` nên hai object mới có cùng các component vẫn bằng nhau. Không cần dùng `eq` nếu **không có matcher nào khác trong cùng invocation**.

### Khi cần ghép literal với matcher

Ví dụ chỉ cần email chính xác, còn reference được service tạo và test này không quan tâm nội dung:

~~~java
verify(receipts).send(
    eq("buyer@example.test"),
    any(CheckoutReceipt.class)
);
~~~

Cú pháp này hợp lệ nhưng **yếu hơn** ví dụ literal; chỉ dùng nếu nội dung receipt thực sự nằm ngoài mục tiêu của test. Đừng nới rộng chỉ để cho test pass.

Sai:

~~~java
// Sai: trộn literal và matcher trong cùng invocation.
verify(receipts).send(
    "buyer@example.test",
    any(CheckoutReceipt.class)
);
~~~

Sai lầm này thường dẫn đến `InvalidUseOfMatchersException`.

## 7. Khi nào dùng eq, argThat hoặc ArgumentCaptor?

Cùng một hợp đồng có thể diễn đạt bằng vài công cụ. Chọn cái **ngắn nhất mà vẫn rõ điều đang bảo vệ**.

### 7.1. `eq(value)` — khi phải chính xác toàn bộ giá trị

Nếu mọi trường của `ChargeCommand` đều biết và đáng kiểm tra (bao gồm trace nếu đã cố định theo hợp đồng):

~~~java
ChargeCommand expected = new ChargeCommand(
    "ORD-101", 14_500L, "VND",
    "order:ORD-101", "trace-001"
);

verify(payments).charge(
    eq("merchant-main"), eq(expected)
);
~~~

Dùng `eq(expected)` không có nghĩa cùng instance. Nó dùng equality phù hợp với type; `record` cung cấp `equals` theo component. Với class legacy không override `equals`, hai object nhìn giống nhau vẫn có thể không bằng nhau; khi đó hãy cân nhắc value object, `argThat` hoặc captor thay vì dùng `same` một cách máy móc.

Nhược điểm nếu trace thật sự là metadata không quan trọng: verify này sẽ fail khi một implementation hợp lệ sinh `trace-002`. Khi đó `argThat` hoặc captor có thể diễn đạt hợp đồng tốt hơn.

### 7.2. `argThat(predicate)` — khi chỉ một phần trường phải đúng

~~~java
verify(payments).charge(
    eq("merchant-main"),
    argThat(command ->
        command != null
            && command.amountCents() == 14_500L
            && "VND".equals(command.currency())
            && "ORD-101".equals(command.orderId())
            && "order:ORD-101".equals(command.idempotencyKey())
    )
);
~~~

Predicate nên **ngắn, dễ hiểu, null-safe và phản ánh hợp đồng**. Nếu logic điều kiện quá dài, hãy chuyển sang một helper matcher có tên hoặc dùng captor và các assertion riêng.

Cũng cần cẩn thận: ví dụ này chưa kiểm tra `traceId` hợp lệ. Nó chỉ đúng nếu trace ID thực sự không thuộc hợp đồng đang thử. Khi nó phải khác null/không rỗng, thêm điều kiện rõ như test ở mục 5; không vô tình bỏ điều kiện vì muốn predicate gọn.

### 7.3. `ArgumentCaptor` — khi nhiều assertion cần thông báo rõ

Đôi khi một predicate với năm trường khó đọc và khó biết trường nào sai. Có thể capture command rồi assert từng bất biến:

~~~java
ArgumentCaptor<ChargeCommand> captor =
    ArgumentCaptor.forClass(ChargeCommand.class);

verify(payments).charge(
    eq("merchant-main"), captor.capture()
);

ChargeCommand sent = captor.getValue();

assertNotNull(sent);
assertNotNull(sent.traceId());

assertAll(
    () -> assertEquals("ORD-101", sent.orderId()),
    () -> assertEquals(14_500L, sent.amountCents()),
    () -> assertEquals("VND", sent.currency()),
    () -> assertEquals("order:ORD-101", sent.idempotencyKey()),
    () -> assertFalse(sent.traceId().isBlank())
);
~~~

Đặt đoạn này **sau bước Act** và thay thế phần `verify(payments).charge(...argThat...)` trong test ở mục 5. Không nên dùng cả hai cách chỉ để kiểm tra lặp cùng yêu cầu.

Ở đây, `assertNotNull(sent)` và `assertNotNull(sent.traceId())` được đặt **trước** `assertAll` để trường hợp không có command/trace hợp lệ không biến thành `NullPointerException` trong các assertion đọc trường. Các assertion còn lại có thông báo riêng, giúp xác định trường nghiệp vụ bị sai.

Captor chỉ chứng minh **đối số truyền tới mock**, không chứng minh tiền được thu thật. Và captor không tự thay thế assertion kết quả `CheckoutReceipt`.

### 7.4. Không cần captor nếu có record mong đợi đơn giản

Khi dữ liệu đã biết hoàn toàn và có `equals` đúng, đoạn:

~~~java
verify(receipts).send(
    "buyer@example.test",
    new CheckoutReceipt("ORD-101", 14_500L, "PAY-1")
);
~~~

thường tốt hơn tạo captor, capture, rồi assert cả ba field. Chọn captor vì **đọc nhiều trường hữu ích**, không phải vì nghĩ nó luôn "mạnh hơn" `eq`.

## 8. Một phép thử hữu ích: cố tình tạo lỗi nghiệp vụ (mutation thinking)

Để đánh giá matcher, hãy tưởng tượng các lỗi nhỏ trong `CheckoutService`. Một test tốt phải **đỏ** khi lỗi vi phạm hợp đồng, nhưng vẫn **xanh** nếu chỉ đổi chi tiết triển khai hợp lệ.

| Thay đổi có chủ đích | Có vi phạm nghiệp vụ? | Matcher nên phản ứng |
| --- | --- | --- |
| `amountCents = itemsCents`, bỏ phí giao hàng | Có | **Fail**: số tiền phải là 14.500 |
| `currency = "USD"` thay vì `"VND"` | Có | **Fail**: sai currency |
| `orderId = "ORD-999"` | Có | **Fail**: giao dịch gắn sai đơn |
| `idempotencyKey = "order:ORD-999"` | Có | **Fail**: khóa không khớp đơn |
| `merchantId = "merchant-test"` | Có nếu cấu hình yêu cầu merchant chính | **Fail** |
| `traceId = ""` | Có nếu trace bắt buộc có giá trị | **Fail** |
| `traceId` thay từ `"trace-001"` sang ID hợp lệ khác | Không, nếu giá trị cụ thể không bắt buộc | **Pass** |
| Thay cách dựng `ChargeCommand` bằng factory cho cùng dữ liệu | Không | **Pass** |
| Đổi thứ tự các helper thuần túy mà command cuối vẫn đúng | Không | **Pass** |
| Đổi implementation từ class sang record tương đương với hợp đồng dữ liệu | Không nhất thiết | **Pass** nếu test chỉ bảo vệ dữ liệu ở ranh giới |

Điểm quan trọng là **khả năng phân biệt**. Một matcher kiểm tra "amount dương" sẽ không phát hiện 12.000 khác 14.500. Một matcher kiểm tra "chuỗi currency không null" sẽ không phân biệt VND và USD. Ngược lại, matcher dựa trên `same(expectedCommand)` có thể fail ngay cả khi dữ liệu không thay đổi.

Đừng tự làm rối test bằng cách cố tình sửa code production để học mọi tổ hợp. Bảng trên là công cụ **review ý nghĩa của assertion**. Trong quy trình kiểm thử trưởng thành, mutation testing có thể tự động đưa một số thay đổi vào code để xem test có bắt được không; nhưng bài này chỉ cần lập luận, không yêu cầu chạy công cụ đó.

## 9. Stubbing và verification có vai trò khác nhau

Mockito cho phép cùng một matcher xuất hiện trong `when` và `verify`, nhưng **mục đích khác nhau**.

~~~java
// ARRANGE: đưa service vào nhánh thành công.
when(payments.charge(
    anyString(), any(ChargeCommand.class)
)).thenReturn(new ChargeResult(true, "PAY-1"));

// ACT:
CheckoutReceipt receipt = service.checkout(order);

// ASSERT kết quả:
assertEquals(14_500L, receipt.paidCents());

// VERIFY hợp đồng gửi ra cổng:
verify(payments).charge(
    eq("merchant-main"),
    argThat(command ->
        command != null
            && command.amountCents() == 14_500L
            && "VND".equals(command.currency())
            && "ORD-101".equals(command.orderId())
            && "order:ORD-101".equals(command.idempotencyKey())
    )
);
~~~

Nếu dùng matcher **rộng ở phần stubbing**, không có nghĩa test sẽ yếu: phép verify phía sau có thể kiểm tra đúng dữ liệu. Nhưng **nếu không có assertion/verification đủ chặt**, stubbing rộng dễ che lỗi.

Ngược lại, đôi khi stubbing **chính xác** là điều nên làm, ví dụ khi gọi với mã tài khoản khác phải được xem là sai điều kiện test:

~~~java
when(payments.charge(
    eq("merchant-main"),
    any(ChargeCommand.class)
)).thenReturn(new ChargeResult(true, "PAY-1"));
~~~

Cách này sẽ không trả thành công nếu merchant sai. Tuy nhiên, khi test cần báo lỗi cụ thể về sai merchant cùng các trường còn lại, verification riêng vẫn giúp diễn đạt mục tiêu rõ hơn.

### Strict stubbing không thay thế matcher đúng hợp đồng

`MockitoExtension` thường giúp phát hiện một số stub không được sử dụng hoặc lời gọi không khớp cấu hình. Nó không tự biết **14.500 cent** là tổng tiền đúng. Một stub `any(ChargeCommand.class)` được dùng hợp lệ vẫn có thể nhận command sai tiền. Đừng coi build xanh dưới strict stubbing là bảo đảm hợp đồng nghiệp vụ đúng.

Tương tự, khi Mockito báo lỗi stubbing lệch tham số, đừng lập tức thay mọi matcher bằng `any()` để làm test xanh. Hãy xác định sai lệch là:

- Một bug ở code: sai số tiền, mã đơn hoặc currency.
- Một fixture test cũ: số tiền mong đợi đã thay đổi theo yêu cầu hợp lệ.
- Một chi tiết triển khai không thuộc hợp đồng: token truy vết mới, DTO được xây dựng lại nhưng dữ liệu tương đương.

Chỉ nới matcher trong trường hợp cuối nếu hợp đồng thực sự cho phép.

## 10. Null, equality và matcher theo kiểu: chọn đúng ý nghĩa

Mockito có một số matcher dễ nhầm:

| Matcher | Ý nghĩa chính | Lưu ý |
| --- | --- | --- |
| `any()` | Bất kỳ object, **có thể null** | Không phù hợp khi command bắt buộc không null |
| `any(ChargeCommand.class)` | Instance tương thích kiểu `ChargeCommand`, không null | Không kiểm tra các component |
| `anyString()` | Chuỗi không null | Không khớp null |
| `eq("merchant-main")` | Giá trị bằng chuỗi mong đợi | Cần khi cùng invocation có matcher khác |
| `isNull()` | Chính null | Chỉ dùng nếu trường null có ý nghĩa |
| `notNull()` | Không null | Không kiểm tra nội dung |
| `nullable(String.class)` | Null hoặc String tương thích | Dùng cho API thực sự cho phép null |
| `argThat(rule)` | Giá trị phù hợp predicate | Predicate nên xử lý null nếu cần |

Ví dụ:

~~~java
when(payments.charge(
    anyString(), any(ChargeCommand.class)
)).thenReturn(new ChargeResult(true, "PAY-1"));
~~~

Nó sẽ **không khớp** nếu merchant là `null` hoặc command là `null`. Khi đó mock thông thường có thể trả giá trị mặc định hoặc strict stubbing có thể báo cấu hình không khớp.

**Đừng nhầm `any()` với một dữ liệu mẫu được tạo thật.** Matcher chỉ tham gia vào cơ chế đối sánh của Mockito; dùng `any()` bên ngoài `when/verify` để truyền vào code thật không tạo đối tượng hợp lệ.

### Giá trị bằng nhau không có nghĩa cùng instance

`ChargeCommand` là Java `record`, có `equals` dựa trên các component:

~~~java
ChargeCommand a = new ChargeCommand(
    "ORD-101", 14_500L, "VND", "order:ORD-101", "trace-001"
);
ChargeCommand b = new ChargeCommand(
    "ORD-101", 14_500L, "VND", "order:ORD-101", "trace-001"
);

assertEquals(a, b);
assertNotSame(a, b);
~~~

Nếu toàn bộ field phải chính xác, `eq(a)` hoặc truyền trực tiếp `a` vào verify sẽ khớp `b` theo giá trị. `same(a)` thì không, vì `b` là đối tượng khác.

Với class thường không override `equals`, so sánh bằng giá trị có thể không hoạt động như mong muốn. Nếu object là DTO/value object đúng nghĩa, hãy cân nhắc định nghĩa equality phù hợp. Nếu không thể đổi class, `argThat` hoặc captor giúp kiểm tra những trường thuộc hợp đồng mà không dựa vào identity.

### Trường hợp giá trị số thập phân

Trong hệ thống dùng `BigDecimal`, hai số biểu diễn cùng giá trị có thể không bằng nhau theo `equals`:

~~~java
new java.math.BigDecimal("10.0")
    .equals(new java.math.BigDecimal("10.00")); // false

new java.math.BigDecimal("10.0")
    .compareTo(new java.math.BigDecimal("10.00")); // 0
~~~

Nếu hợp đồng chỉ quan tâm **giá trị số**, matcher có thể dùng `compareTo(...) == 0`. Nếu hợp đồng quan tâm cả scale/độ chính xác biểu diễn, `equals` lại là ràng buộc có ý nghĩa. Không tự động nới lỏng so sánh cho tiền tệ; trước tiên hãy xác định quy tắc đơn vị, làm tròn và precision của domain.

## 11. Khi nào dữ liệu động nên kiểm tra theo quy tắc thay vì giá trị?

Ngoài `traceId`, nhiều command có trường động: timestamp, request nonce, UUID, correlation ID, tên file tạm hoặc danh sách metadata. Matcher quá chính xác trên những trường này tạo test không ổn định.

Ví dụ hợp đồng của trace chỉ yêu cầu **không rỗng**:

~~~java
argThat(command ->
    command != null
        && command.traceId() != null
        && !command.traceId().isBlank()
        && command.amountCents() == 14_500L
)
~~~

Nếu trace phải tuân theo cấu trúc cụ thể (chẳng hạn UUID), matcher có thể kiểm tra định dạng theo hợp đồng, nhưng đừng kiểm tra một UUID sinh ngẫu nhiên chính xác trừ khi được inject có chủ đích.

Với timestamp, có ít nhất ba lựa chọn:

1. **Inject `Clock`** và cố định thời điểm trong test nếu giá trị timestamp chính xác là yêu cầu.
2. **Kiểm tra một khoảng hợp lệ** nếu hợp đồng chỉ yêu cầu thời điểm gần hiện tại hoặc thuộc cửa sổ xử lý.
3. **Không kiểm tra timestamp** trong unit test đang nhắm tới một hợp đồng khác, và kiểm tra nó ở test chuyên biệt.

Không dùng "mọi timestamp đều được" nếu chính thời hạn thanh toán, ngày hiệu lực hay expiry là yếu tố cốt lõi của nghiệp vụ. Khi giá trị thời gian ảnh hưởng số tiền, quyền truy cập hoặc tính hợp lệ, nó chuyển sang trường cần bảo vệ.

### Collection: thứ tự có thực sự quan trọng?

Nếu đối số là `List<Item>`, `equals` của list kiểm tra **nội dung và thứ tự**. Nếu hợp đồng cho phép đổi thứ tự, một verify với list theo đúng thứ tự fixture có thể quá chặt. Có thể capture và so sánh dưới dạng set/multiset phù hợp, tùy việc phần tử trùng có ý nghĩa không.

Đừng chuyển từ list sang set một cách máy móc: `Set` loại bỏ thông tin số lần xuất hiện. Ví dụ một đơn hàng có hai dòng cùng SKU nhưng khác số lượng cần một so sánh giữ đúng multiplicity. Chọn phép so sánh phản ánh hợp đồng thật.

## 12. Nhánh âm cũng cần độ chặt phù hợp

Matcher không chỉ phục vụ nhánh thành công. Khi thanh toán bị từ chối, một yêu cầu thường là **không gửi bất kỳ biên nhận nào**.

~~~java
@Test
void declinedPaymentDoesNotSendReceipt() {
    when(requestIds.nextId()).thenReturn("trace-002");
    when(payments.charge(
        anyString(), any(ChargeCommand.class)
    )).thenReturn(new ChargeResult(false, "DECLINED"));

    CheckoutService service = new CheckoutService(
        payments, receipts, requestIds, "merchant-main"
    );

    assertThrows(
        PaymentDeclinedException.class,
        () -> service.checkout(new OrderRequest(
            "ORD-102", "buyer@example.test", 12_000L, 2_500L
        ))
    );

    verify(payments).charge(
        eq("merchant-main"),
        argThat(command ->
            command != null
                && "ORD-102".equals(command.orderId())
                && command.amountCents() == 14_500L
                && "VND".equals(command.currency())
                && "order:ORD-102".equals(command.idempotencyKey())
        )
    );
    verifyNoInteractions(receipts);
}
~~~

Ở nhánh này, dùng:

~~~java
verify(receipts, never()).send(
    eq("buyer@example.test"),
    any(CheckoutReceipt.class)
);
~~~

có thể **quá hẹp** để diễn đạt yêu cầu "không gửi biên nhận nào". Nếu code lỡ gửi tới email khác, phép `never()` với email cụ thể có thể vẫn pass; `verifyNoInteractions(receipts)` sẽ fail khi có bất kỳ tương tác nào với bộ gửi biên nhận.

Còn với các phụ thuộc có nhiều chức năng, `verifyNoInteractions` có thể quá chặt vì có tương tác khác được phép. Khi đó hãy cấm **đúng phương thức có tác dụng phụ** bằng matcher phù hợp.

### Input sai: kiểm tra ranh giới không được gọi

~~~java
@Test
void invalidOrderNeverStartsPayment() {
    CheckoutService service = new CheckoutService(
        payments, receipts, requestIds, "merchant-main"
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(new OrderRequest(
            "ORD-103", "buyer@example.test", -1L, 2_500L
        ))
    );

    verifyNoInteractions(payments, receipts, requestIds);
}
~~~

Không cần stub gì: validation phải kết thúc trước khi gọi các phụ thuộc. Test này bảo vệ điều kiện có giá trị nghiệp vụ "không được thử thanh toán với đơn không hợp lệ".

## 13. Đếm lời gọi: vừa đủ, không bỏ qua việc thu tiền lặp

`verify(payments).charge(...)` mặc định có nghĩa **đúng một lần khớp** với điều kiện đã đưa ra. Điều đó hữu ích nhưng chưa tự cấm một lời gọi khác **không khớp** matcher.

Ví dụ, nếu service gửi hai yêu cầu thu tiền:

- Lần đầu: đúng `ORD-101` và 14.500 cent.
- Lần hai: sai amount hoặc order ID.

Một verify đúng một lần cho **lời gọi khớp** vẫn có thể pass; nó không tự chứng minh tổng cộng cổng thanh toán chỉ được gọi một lần.

Nếu hợp đồng yêu cầu **mỗi `checkout(...)` chỉ gửi một request thu tiền tổng cộng**, có thể kết hợp verify có ý nghĩa với một phép kiểm tra tổng số lời gọi, chẳng hạn:

~~~java
// Sau ACT và phép verify đúng command trong test:
verify(payments, times(1)).charge(
    anyString(), any(ChargeCommand.class)
);
~~~

Điều này chỉ đếm những lời gọi khớp hai matcher; nó không bao trùm các lời gọi có đối số null hoặc phương thức khác. Nếu muốn cấm **mọi tương tác bổ sung chưa được verify** trên mock `payments`, có thể dùng:

~~~java
verifyNoMoreInteractions(payments);
~~~

sau khi đã verify lời gọi đúng. Nhưng chỉ nên làm vậy nếu hợp đồng thực sự cấm tất cả tương tác khác; test có thể trở nên dễ vỡ nếu bổ sung một lời gọi hợp lệ vào cổng.

**Lựa chọn hợp lý:** khi rủi ro là thu tiền lặp, cần một quy tắc phát hiện lời gọi thứ hai rõ ràng (không chỉ verify một lần khớp). Có thể kiểm tra số lời gọi đến phương thức bằng captor và `times(1)` cùng matcher đúng phạm vi, hoặc kiểm chứng ở integration test rằng idempotency được thực thi thật. Một unit test Mockito **không tự bảo đảm** giao dịch ngoài hệ thống không bị xử lý hai lần.

## 14. Phân biệt lỗi của implementation với lỗi của test

Khi `verify(...argThat(...))` thất bại, không nên lập tức nới predicate. Hãy chẩn đoán theo thứ tự:

1. **Lời gọi có diễn ra không?** Test đã thực thi `service.checkout(order)` trước verify chưa?
2. **Đúng mock chưa?** `payments` đang verify có phải instance truyền vào `CheckoutService` không?
3. **Đúng phương thức và merchant?** Có đang gọi `charge` với merchant bị thay đổi ngoài ý muốn?
4. **Trường quan trọng sai gì?** Kiểm tra `orderId`, `amountCents`, `currency` và `idempotencyKey`.
5. **Có ràng buộc thừa không?** Trace ID thay giá trị nhưng vẫn hợp lệ có thể không cần exact match.
6. **Matcher có xử lý null?** Predicate dereference object null sẽ gây exception, không chỉ kết quả false.
7. **Có lời gọi bổ sung?** Verify đúng một lần khớp không cấm những lời gọi không khớp.
8. **Test có assert kết quả công khai?** Verify đúng interaction không thay thế assertion về receipt hoặc trạng thái.
9. **Có stubbing không khớp?** Nếu `when(...)` quá chính xác, test có thể dừng ở default answer trước verify.
10. **Mục tiêu test có đổi hợp lệ?** Nếu requirement thực sự đổi số tiền hoặc merchant, cần sửa expected theo hợp đồng mới, không tùy tiện nới matcher.

### Giúp lỗi chỉ ra chính xác field sai

Nếu predicate dài, có thể ưu tiên captor với từng assertion:

~~~java
ArgumentCaptor<ChargeCommand> captor =
    ArgumentCaptor.forClass(ChargeCommand.class);

verify(payments).charge(
    eq("merchant-main"), captor.capture()
);

ChargeCommand command = captor.getValue();
assertNotNull(command);

assertEquals("ORD-101", command.orderId(), "orderId");
assertEquals(14_500L, command.amountCents(), "amountCents");
assertEquals("VND", command.currency(), "currency");
assertEquals(
    "order:ORD-101",
    command.idempotencyKey(),
    "idempotencyKey"
);
assertNotNull(command.traceId(), "traceId");
assertFalse(command.traceId().isBlank(), "traceId");
~~~

Khi amount sai, assertion báo rõ giá trị thực và mong đợi của `amountCents`. Đây là lợi ích của captor trong test nhiều trường quan trọng. Tuy nhiên, vẫn cần kiểm tra mock có được gọi đúng số lần và đúng merchant.

## 15. Lỗi thường gặp khi chọn matcher

| Dấu hiệu | Lý do gốc | Cách chọn lại |
| --- | --- | --- |
| Test xanh dù gửi sai tiền | `any(ChargeCommand.class)` trong verify quá rộng | `eq(expected)`, `argThat` đúng amount hoặc captor |
| Test đỏ khi trace ID đổi | So sánh toàn bộ DTO khi trace không cần exact | Kiểm tra trace không rỗng thay vì equality toàn bộ |
| `InvalidUseOfMatchersException` | Trộn literal và matcher cùng một invocation | `eq(...)` cho literal khi tham số khác dùng matcher |
| Test đỏ khi service tạo DTO mới giống dữ liệu cũ | Dùng `same(...)` sai mục tiêu | Dùng equality hoặc kiểm tra thuộc tính |
| Test xanh dù currency là USD | Chỉ kiểm tra amount dương hoặc DTO không null | Kiểm tra currency chính xác |
| Sai idempotency key không bị phát hiện | Bỏ qua khóa giao dịch trong matcher | Kiểm tra khóa đúng quy tắc |
| Predicate ném `NullPointerException` | Không kiểm tra null trước khi đọc field | Dùng `command != null && ...` |
| Test không phát hiện lệnh thanh toán thứ hai | Chỉ verify một lời gọi khớp, bỏ qua tương tác khác | Kiểm tra tổng số lần hoặc tương tác bổ sung đúng hợp đồng |
| Test dễ hỏng khi đổi thuật toán nội bộ | Verify helper/getter hoặc thứ tự không có ý nghĩa | Assert kết quả và ranh giới ngoài |
| Stubbing báo lệch tham số | Stub cố định một DTO bao gồm metadata động | Stub đủ rộng, sau đó verify các trường quan trọng |
| Matcher quá phức tạp khó tìm lỗi | Predicate chứa nhiều nhánh nghiệp vụ | Tách test hoặc dùng captor và assertion có tên |

Không có matcher nào "đúng nhất" chỉ vì nó kiểm tra nhiều trường nhất. Một matcher tốt phải từ chối các bug mà test có trách nhiệm bắt, đồng thời tránh tạo ràng buộc không được yêu cầu.

## 16. Bài tập thực hành có tiêu chí đánh giá

**Bài tập A — nhận diện điểm yếu:** Test đang dùng:

~~~java
verify(payments).charge(
    anyString(), any(ChargeCommand.class)
);
~~~

Hãy nêu ít nhất **bốn lỗi nghiệp vụ** mà test này có thể bỏ sót. Viết lại verification dùng `eq` và `argThat` cho đơn `ORD-101` có tổng 14.500 cent, tiền tệ VND và khóa `order:ORD-101`.

**Bài tập B — mutation số tiền:** Giữ đúng code ở mục 3, thay một dòng tạo command để gửi `itemsCents` thay vì `total`. Dự đoán test yếu ở mục 4 và test có `argThat` ở mục 5 phản ứng thế nào. Vì sao assertion `CheckoutReceipt.paidCents()` một mình vẫn có thể chưa đủ?

**Bài tập C — dữ liệu động:** `RequestIdGenerator` bắt đầu trả một trace ID khác nhưng hợp lệ. Test xác minh thanh toán nên pass hay fail? Trường hợp nào yêu cầu pass và trường hợp nào bắt buộc fail?

**Bài tập D — chọn mức độ:** Với từng trường `merchantId`, `amountCents`, `currency`, `idempotencyKey`, `traceId`, hãy chọn "đúng giá trị", "thỏa quy tắc" hoặc "không cần kiểm tra trong test này". Giải thích theo hợp đồng bạn giả định.

**Bài tập E — captor:** Thay `argThat` bằng `ArgumentCaptor<ChargeCommand>`, assert rõ từng trường. Khi command sai currency nhưng đúng số tiền, test phải đỏ tại assertion nào?

**Bài tập F — matcher rule:** Sửa đoạn sau cho hợp lệ mà vẫn giữ merchant chính xác:

~~~java
verify(payments).charge(
    "merchant-main",
    argThat(command -> command.amountCents() == 14_500L)
);
~~~

Đồng thời làm predicate null-safe.

**Bài tập G — lệnh thu tiền lặp:** Nếu service gọi gateway hai lần, một lần đúng và một lần sai amount, tại sao `verify(payments).charge(eq("merchant-main"), argThat(...đúng tiền...))` có thể vẫn pass? Hãy đề xuất thêm kiểm tra nào để bảo vệ yêu cầu "chỉ một lệnh thu tiền".

**Bài tập H — nhánh bị từ chối:** Viết test mà gateway trả `approved=false`. Yêu cầu là không gửi **bất kỳ** biên nhận nào, kể cả email khác. Chọn `verifyNoInteractions(receipts)` hay `never().send(eq(expectedEmail), any())`? Giải thích.

**Bài tập I — refactor hợp lệ:** Trong service, thay cách tạo `ChargeCommand` bằng factory mà các trường chính vẫn giữ nguyên; trace mới hợp lệ. Matcher nên thay đổi không? Nếu test sử dụng `same` với command dựng bên ngoài, vấn đề gì xảy ra?

### Đáp án định hướng

| Bài | Tiêu chí đáp án |
| --- | --- |
| A | Ít nhất: sai merchant, order ID, số tiền, currency, idempotency; verify theo field quan trọng |
| B | Test yếu có thể xanh; matcher chặt đỏ ở amount; receipt có thể vẫn phản ánh `total` đúng |
| C | Pass nếu trace exact không thuộc contract; fail nếu không rỗng/định dạng/lan truyền trace là invariant bắt buộc mà bị vi phạm |
| D | Merchant, amount, currency, key thường chính xác; trace thường thỏa quy tắc không rỗng |
| E | Captor capture trong `verify`; `assertEquals("VND", command.currency())` phải fail |
| F | `eq("merchant-main")` kết hợp `argThat(command -> command != null && command.amountCents() == 14_500L)` |
| G | Verify chỉ đếm lời gọi khớp; cần cấm/capture thêm lời gọi hoặc kiểm tra số lần theo toàn bộ phương thức |
| H | `verifyNoInteractions(receipts)` bảo vệ yêu cầu không gửi gì; `never` theo một email có thể bỏ sót email khác |
| I | Nên pass nếu command vẫn thỏa hợp đồng; `same` có thể fail do khác instance dù dữ liệu tương đương |

## 17. Checklist review matcher trước khi merge test

- [ ] Tôi đã ghi rõ **hợp đồng** của lời gọi qua phụ thuộc.
- [ ] Những trường có rủi ro nghiệp vụ cao được kiểm tra chính xác: mã đơn, số tiền, currency, khóa giao dịch.
- [ ] Trường động chỉ bị ràng buộc theo quy tắc mà hợp đồng thực sự yêu cầu.
- [ ] Matcher đủ chặt để test đỏ khi cố tình làm sai một cent hoặc sai đơn vị tiền.
- [ ] Matcher không đòi cùng instance trừ khi identity là yêu cầu thật.
- [ ] Nếu kết hợp matcher với giá trị cụ thể trong cùng invocation, mọi tham số đều là matcher hợp lệ.
- [ ] `argThat` có kiểm tra null và không mang thuật toán nghiệp vụ quá phức tạp.
- [ ] Khi nhiều trường cần đối chiếu, tôi cân nhắc `ArgumentCaptor` cùng các assertion dễ chẩn đoán.
- [ ] Stubbing có chủ đích phục vụ nhánh chạy; verification có chủ đích chứng minh hợp đồng.
- [ ] Tôi không nhầm một lời gọi khớp với bảo đảm không có lời gọi bổ sung.
- [ ] Với nhánh bị cấm, tôi chọn `never` hoặc `verifyNoInteractions` đúng phạm vi.
- [ ] Test có assertion trên kết quả/trạng thái quan sát được khi cần.
- [ ] Test sẽ tiếp tục xanh sau một refactor hợp lệ giữ nguyên dữ liệu ranh giới.
- [ ] Tôi hiểu mock chỉ xác minh lệnh đã gửi tới test double, không xác minh giao dịch thật.

### Tài liệu tham khảo

- [Mockito ArgumentMatchers — eq, any, argThat, same, null và quy tắc phối hợp matcher](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentMatchers.html)
- [Mockito API — stubbing và verify](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito ArgumentCaptor](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [JUnit Jupiter User Guide — Assertions](https://docs.junit.org/current/user-guide/)
- [Java SE 17 — Records](https://docs.oracle.com/en/java/javase/17/language/records.html)

---

**Ghi nhớ:** Matcher tốt không phải matcher chấp nhận nhiều nhất hay so sánh nhiều trường nhất. Hãy chọn mức kiểm tra **vừa đủ chặt để một thay đổi sai nghiệp vụ làm test đỏ**, đồng thời **vừa đủ linh hoạt để một refactor hợp lệ không làm test hỏng**. Dùng literal/`eq` cho các giá trị bắt buộc chính xác, `argThat` cho bất biến theo thuộc tính và `ArgumentCaptor` khi nhiều assertion riêng giúp chẩn đoán tốt hơn. Luôn kết hợp kiểm chứng tương tác với kết quả công khai và với yêu cầu không tạo tác dụng phụ ngoài ý muốn.
