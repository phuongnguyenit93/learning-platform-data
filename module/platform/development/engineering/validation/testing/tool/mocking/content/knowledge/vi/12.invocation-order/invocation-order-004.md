# Kiểm chứng một phần chuỗi tương tác bằng `InOrder`

> **Thứ tự lời gọi — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Trong unit test Java, Mockito giúp dùng *test double* để cô lập phụ thuộc, chuẩn bị dữ liệu bằng stubbing, kiểm tra đối số bằng argument matcher hoặc `ArgumentCaptor` và xác minh tương tác bằng `verify`. Có những hành vi mà **thứ tự thực hiện các hiệu ứng** quan trọng không kém việc chúng có xảy ra: giữ chỗ trước khi thu tiền, thu tiền trước khi công bố đã thanh toán, hoặc ghi dữ liệu trước khi gửi thông báo. `InOrder` của Mockito cho phép kiểm tra **một số mốc cần theo đúng thứ tự**, mà không nhất thiết khóa chặt mọi lời gọi phụ trợ. Bài này tập trung vào cách chọn *chuỗi con tương tác* đáng kiểm tra để test không dễ vỡ khi refactor.

## 1. Kiểm tra “đã gọi” khác kiểm tra “đã gọi đúng thứ tự”

Xét luồng xử lý thanh toán:

```text
1. Ghi log bắt đầu             (audit)
2. Giữ hàng trong kho          (stock.reserve)
3. Phát sự kiện đã giữ hàng    (events.publish RESERVED)
4. Yêu cầu thu tiền            (payment.charge)
5. Ghi log đã thu tiền         (audit)
6. Phát sự kiện đã thanh toán  (events.publish PAID)
```

Một test thông thường có thể xác nhận các lời gọi quan trọng đều xảy ra:

```java
verify(stock).reserve("ORD-41", "BOOK", 2);
verify(payment).charge("ORD-41", new BigDecimal("250.00"));
verify(events).publish("ORD-41", "PAID");
```

Những verification này nói rằng **mỗi lời gọi đã xảy ra**, nhưng **không chứng minh thứ tự giữa chúng**. Code có thể vô tình gọi `payment.charge(...)` trước `stock.reserve(...)` mà những dòng `verify` độc lập vẫn pass.

Nếu hợp đồng nghiệp vụ yêu cầu:

> Chỉ thu tiền sau khi giữ hàng, và chỉ công bố trạng thái `PAID` sau khi gọi cổng thu tiền.

thì thứ tự **reserve → charge → publish PAID** là một phần hành vi cần kiểm tra.

`InOrder` của Mockito giúp diễn đạt điều đó:

```java
InOrder order = inOrder(stock, payment, events);

order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(payment).charge("ORD-41", new BigDecimal("250.00"));
order.verify(events).publish("ORD-41", "PAID");
```

Đây là một **chuỗi con (subsequence)**, không nhất thiết là toàn bộ lịch sử. Việc có `events.publish("RESERVED")` hoặc log audit **nằm giữa** các mốc đã kiểm chứng không làm test thất bại.

## 2. `InOrder` ghi nhận điều gì và kiểm tra đến đâu?

Đối tượng `org.mockito.InOrder` được tạo bằng `Mockito.inOrder(mock1, mock2, ...)`. Sau đó ta gọi `order.verify(mock).method(...)` **theo thứ tự yêu cầu**.

```mermaid
flowchart LR
    A[Audit: started] --> B[Stock: reserve]
    B --> C[Event: RESERVED]
    C --> D[Payment: charge]
    D --> E[Audit: charged]
    E --> F[Event: PAID]
```

Ba mốc của hợp đồng là **B → D → F**. Các mốc A, C, E có thể tồn tại mà không phải là điều kiện của verification đang xét.

| Thành phần | Trong lịch sử thực tế | Có kiểm tra bằng `InOrder` trong ví dụ? |
| --- | --- | --- |
| `audit.record("started")` | Trước thao tác giữ hàng | Không |
| `stock.reserve(...)` | Sau log bắt đầu | **Có — mốc 1** |
| `events.publish(..., "RESERVED")` | Giữa giữ hàng và thu tiền | Không |
| `payment.charge(...)` | Sau giữ hàng | **Có — mốc 2** |
| `audit.record("charged")` | Giữa thu tiền và phát `PAID` | Không |
| `events.publish(..., "PAID")` | Sau thu tiền | **Có — mốc 3** |

Khi một test gọi `inOrder(stock, payment, events)`, Mockito có thể quan sát các invocation được ghi nhận trên **những mock được đưa vào đối tượng `InOrder`**. Những lời gọi của `audit` không nằm trong tập mock theo dõi của đối tượng `InOrder` này; còn sự kiện `RESERVED` được gửi qua `events` có trong lịch sử theo dõi nhưng ta chủ động **bỏ qua khi kiểm chứng**.

**Bỏ qua không có nghĩa cho phép sai nghiệp vụ.** Nếu `RESERVED` cũng có quy tắc bắt buộc phải xảy ra trước một mốc khác, hãy đưa nó vào những `verify` tương ứng. Chỉ loại những lời gọi mà thứ tự của chúng không thuộc hợp đồng đang kiểm tra.

### Ba đặc tính cần nhớ

1. **Tính tương đối:** những lời gọi đã kiểm tra phải xuất hiện theo thứ tự chỉ định, không nhất thiết liên tiếp sát nhau.
2. **Tính chọn lọc:** không cần verify tất cả invocation đã xảy ra.
3. **Phạm vi mock cụ thể:** `InOrder` chỉ làm việc với những mock/spy được chỉ định; nó không tự quan sát mọi lệnh gọi Java của ứng dụng.

Do đó, `InOrder` không chứng minh “mọi bước của thuật toán đúng thứ tự”; nó chứng minh **các invocation được chọn** đã xuất hiện theo quan hệ thứ tự mà test yêu cầu.

## 3. Ví dụ hoàn chỉnh JUnit 5 + Mockito

Ví dụ sau dùng **JUnit Jupiter**, **MockitoExtension** và Java 17+ (do sử dụng `record`). Những cổng ngoài biên là interface để có thể tạo mock độc lập; `CheckoutService` là đối tượng thật.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.verifyNoInteractions;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface StockPort {
        void reserve(String orderId, String sku, int quantity);
    }

    interface PaymentPort {
        void charge(String orderId, BigDecimal amount);
    }

    interface EventPort {
        void publish(String orderId, String eventType);
    }

    interface AuditPort {
        void record(String message);
    }

    record Receipt(String orderId, BigDecimal total) { }

    static final class CheckoutService {
        private final StockPort stock;
        private final PaymentPort payment;
        private final EventPort events;
        private final AuditPort audit;

        CheckoutService(StockPort stock, PaymentPort payment,
                        EventPort events, AuditPort audit) {
            this.stock = stock;
            this.payment = payment;
            this.events = events;
            this.audit = audit;
        }

        Receipt checkout(String orderId, String sku,
                         int quantity, BigDecimal unitPrice) {
            if (quantity <= 0 || unitPrice == null
                    || unitPrice.signum() <= 0) {
                throw new IllegalArgumentException("invalid item");
            }

            BigDecimal total =
                    unitPrice.multiply(BigDecimal.valueOf(quantity));

            audit.record("checkout-started");
            stock.reserve(orderId, sku, quantity);
            events.publish(orderId, "RESERVED");
            payment.charge(orderId, total);
            audit.record("charged");
            events.publish(orderId, "PAID");

            return new Receipt(orderId, total);
        }
    }

    @Mock StockPort stock;
    @Mock PaymentPort payment;
    @Mock EventPort events;
    @Mock AuditPort audit;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(stock, payment, events, audit);
    }

    @Test
    void giu_hang_truoc_thu_tien_va_thu_tien_truoc_cong_bo_paid() {
        // Act: chạy đối tượng nghiệp vụ thật.
        Receipt actual = sut.checkout(
                "ORD-41", "BOOK", 2, new BigDecimal("125.00"));

        // Assert trước: tổng tiền và biên nhận phải đúng.
        assertEquals("ORD-41", actual.orderId());
        assertEquals(new BigDecimal("250.00"), actual.total());

        // Verify sau: chỉ kiểm tra ba mốc có thứ tự bắt buộc.
        InOrder sequence = inOrder(stock, payment, events);

        sequence.verify(stock).reserve("ORD-41", "BOOK", 2);
        sequence.verify(payment).charge(
                "ORD-41", new BigDecimal("250.00"));
        sequence.verify(events).publish("ORD-41", "PAID");

        // Không cần verify audit.record(...) hay sự kiện RESERVED
        // vì vị trí chính xác của chúng không thuộc hợp đồng này.
    }

    @Test
    void su_kien_reserved_phai_xuat_hien_truoc_paid() {
        sut.checkout(
                "ORD-42", "PEN", 3, new BigDecimal("20.00"));

        // Cùng một mock cũng có thể được verify theo thứ tự.
        InOrder eventOrder = inOrder(events);
        eventOrder.verify(events).publish("ORD-42", "RESERVED");
        eventOrder.verify(events).publish("ORD-42", "PAID");
    }

    @Test
    void dau_vao_loi_khong_duoc_goi_cac_cong_ben_ngoai() {
        IllegalArgumentException error = assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(
                        "ORD-43", "BOOK", 0, new BigDecimal("10.00"))
        );

        assertEquals("invalid item", error.getMessage());
        verifyNoInteractions(stock, payment, events, audit);
    }
}
```

### Điều mà các test vừa chứng minh

- **Test 1:** SUT trả kết quả đúng, và ba cổng liên quan được gọi theo thứ tự **giữ hàng → thu tiền → công bố đã thanh toán**. Sự kiện `RESERVED` và các log audit có thể xen giữa.
- **Test 2:** kiểm tra thứ tự của **hai lời gọi trên cùng mock** `events`, không cần nhiều mock mới sử dụng được `InOrder`.
- **Test 3:** kiểm tra nhánh lỗi không gây tác dụng phụ bằng `verifyNoInteractions`; không dùng `InOrder` khi không có lời gọi hợp lệ nào cần sắp thứ tự.

Trong ví dụ, `@Mock` và `MockitoExtension` tạo các test double; phương thức `void` chưa stub trên mock **không thực hiện hiệu ứng thật nhưng vẫn ghi nhận lời gọi**. Không cần `doNothing()` cho chúng. Mockito có thể kiểm tra thứ tự các invocation được ghi nhận mà không cần cấu hình `when(...)`.

Một giới hạn của ví dụ là các cổng mock không tự ném lỗi. Với nghiệp vụ thật, cần thêm test riêng cho trường hợp `stock.reserve` hoặc `payment.charge` thất bại nếu yêu cầu xử lý lỗi quan trọng. Kiểm tra thứ tự thành công không thay thế những kịch bản đó.

## 4. Thế nào là “kiểm chứng một phần”?

Kiểm chứng **toàn bộ** lịch sử tương tác của SUT có thể làm test trở thành bản sao cứng của code. Giả sử một phiên bản cũ chỉ có:

```text
reserve → charge → publish PAID
```

Sau đó developer thêm bước ghi log hoặc sự kiện phục vụ quan sát hệ thống:

```text
audit START → reserve → publish RESERVED
→ charge → audit CHARGED → publish PAID
```

Nếu test đã khóa **từng** lời gọi theo một chuỗi sát nhau, việc thêm tương tác hợp lệ có thể làm test gãy dù nghiệp vụ chính vẫn đúng. `InOrder` cho phép chọn ra các **mốc ổn định**:

```text
Mốc bắt buộc:  reserve ----------------> charge ----------> publish PAID
Tương tác khác:        publish RESERVED         audit CHARGED
```

Tương tác bị bỏ qua có thể xảy ra giữa các mốc. Chúng không cần là “ngoài hệ thống” hoặc “không quan trọng”; chúng chỉ **không thuộc yêu cầu thứ tự của test hiện tại**.

### Không đồng nghĩa với xác minh “sát nhau”

Nếu viết:

```java
InOrder sequence = inOrder(stock, payment, events);
sequence.verify(stock).reserve("ORD-41", "BOOK", 2);
sequence.verify(payment).charge("ORD-41", new BigDecimal("250.00"));
```

ta **không** khẳng định lời gọi `charge` xảy ra ngay lập tức sau `reserve`. Một hoặc nhiều lời gọi khác trên các mock đang theo dõi có thể xen giữa.

Đây là điểm khác biệt quan trọng giữa “**A trước B**” và “**B là bước kế tiếp ngay sau A**”. Chỉ khi hệ thống có quy tắc nghiêm ngặt hơn về các hành động được phép chen vào mới nên thêm những verification riêng về các lời gọi không được phép hoặc về trạng thái tương ứng.

## 5. `verify(...)` độc lập và `InOrder.verify(...)`

| Cách viết | Kiểm chứng gì? | Không kiểm chứng gì? |
| --- | --- | --- |
| `verify(payment).charge(...)` | Lời gọi khớp đã xảy ra theo số lần mong đợi. | Không xác định tương quan thời gian với `reserve`. |
| `verify(stock).reserve(...)` và `verify(payment).charge(...)` | Cả hai lời gọi đã xảy ra. | Không bảo đảm `reserve` đứng trước `charge`. |
| `sequence.verify(stock).reserve(...)` rồi `sequence.verify(payment).charge(...)` | Hai lời gọi khớp xuất hiện theo thứ tự yêu cầu. | Không bảo đảm chúng liên tiếp hoặc không có tương tác khác. |
| `sequence.verify(events).publish(..., "RESERVED")` rồi `sequence.verify(events).publish(..., "PAID")` | Thứ tự của hai sự kiện trên cùng mock. | Không kiểm tra các mock khác nếu không đưa vào. |

`Mockito.verify(mock).method(...)` mặc định kiểm tra lời gọi khớp **đúng một lần**. `InOrder.verify(mock).method(...)` cũng dùng chế độ xác minh mặc định tương tự, nhưng thêm điều kiện **vị trí tương đối trong chuỗi invocation**.

Không cần viết `times(1)` trong mọi câu lệnh chỉ để “rõ hơn”; mặc định đã là một lần. Nếu số lần gọi có ý nghĩa nghiệp vụ, hãy dùng số lần tường minh.

### Có thể kết hợp verification thường với `InOrder`

Một test có thể dùng:

```java
verify(audit).record("charged");

InOrder order = inOrder(stock, payment, events);
order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(payment).charge(
        "ORD-41", new BigDecimal("250.00"));
order.verify(events).publish("ORD-41", "PAID");
```

Điều đó có nghĩa test quan tâm **việc audit ghi nhận "charged"**, nhưng **không đặt audit vào ràng buộc thứ tự**. Hãy chỉ giữ `verify(audit)` nếu việc ghi audit là một phần hợp đồng cần được đảm bảo; nếu nó là log nội bộ thuần túy, bỏ verification này sẽ ít ràng buộc hơn.

## 6. `InOrder.verifyNoMoreInteractions()` không có nghĩa “không còn bất kỳ tương tác nào”

`InOrder` có API `verifyNoMoreInteractions()`, nhưng cần hiểu **phạm vi theo thứ tự**. Với một đối tượng `InOrder`, nó kiểm tra **không còn tương tác chưa verify xảy ra *sau* tương tác được verify cuối cùng trong chuỗi**. Những lời gọi chưa verify **nằm trước hoặc xen giữa** các mốc đã kiểm chứng có thể vẫn tồn tại.

Ví dụ:

```java
events.publish("ORD-50", "RESERVED");
payment.charge("ORD-50", new BigDecimal("50.00"));
events.publish("ORD-50", "PAID");

InOrder order = inOrder(payment, events);
order.verify(payment).charge(
        "ORD-50", new BigDecimal("50.00"));
order.verify(events).publish("ORD-50", "PAID");

// Không còn tương tác mới sau mốc PAID được verify cuối cùng:
order.verifyNoMoreInteractions(); // PASS.

// Nhưng interaction RESERVED chưa được verify:
// verifyNoMoreInteractions(payment, events); // FAIL.
```

Đoạn mã là minh họa trực tiếp trên hai mock có interface phù hợp, không phải một test nghiệp vụ hoàn chỉnh. `Mockito.verifyNoMoreInteractions(...)` kiểm tra những invocation chưa được verify **ở toàn bộ lịch sử của các mock được nêu**, do đó sẽ phát hiện `RESERVED` còn lại. Ngược lại, `order.verifyNoMoreInteractions()` không đòi hỏi đã verify tất cả invocation ở trước mốc cuối.

**Đừng thêm `order.verifyNoMoreInteractions()` máy móc** chỉ vì đã dùng `InOrder`. Nó có thể khóa luôn phần cuối của luồng và cản trở thay đổi hợp lệ, ví dụ thêm sự kiện `CHECKOUT_COMPLETED` sau `PAID`. Chỉ kiểm tra “không còn lời gọi sau mốc X” khi đó là quy tắc nghiệp vụ thực sự.

### Phân biệt thêm với `verifyNoInteractions(... )`

- `verifyNoInteractions(mock)`: mock **chưa có lời gọi nào được ghi nhận**.
- `verifyNoMoreInteractions(mock)`: không còn **lời gọi chưa được verify** ở bất kỳ vị trí nào trong lịch sử mock.
- `order.verifyNoMoreInteractions()`: không còn **lời gọi chưa verify sau mốc cuối** của kiểm chứng có thứ tự.

Chúng phục vụ những câu hỏi khác nhau; không nên hoán đổi.

## 7. Matcher và `ArgumentCaptor` khi kiểm tra thứ tự

Việc dùng `InOrder` không thay đổi quy tắc argument matcher của Mockito. Nếu một tham số trong lời gọi dùng matcher, **mọi tham số khác của cùng lời gọi cũng phải dùng matcher**.

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.argThat;

InOrder order = inOrder(stock, payment, events);

order.verify(stock).reserve(eq("ORD-41"), eq("BOOK"), eq(2));
order.verify(payment).charge(
        eq("ORD-41"),
        argThat(amount ->
                amount != null
                && amount.compareTo(new BigDecimal("250.00")) == 0)
);
order.verify(events).publish(eq("ORD-41"), eq("PAID"));
```

Ở đây `argThat` so sánh `BigDecimal` bằng `compareTo` để chấp nhận số bằng nhau về mặt số học khi scale khác nhau. Nếu yêu cầu phải đúng cả scale, dùng literal `new BigDecimal("250.00")` hoặc `eq(...)` sẽ phù hợp hơn.

### Khi request là DTO do SUT tạo

Giả sử một phiên bản khác của `PaymentPort` có chữ ký `void charge(PaymentRequest request)`. Muốn lấy request thực tế tại đúng mốc thứ tự:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

InOrder order = inOrder(stock, payment, events);
order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(payment).charge(captor.capture());
order.verify(events).publish("ORD-41", "PAID");

PaymentRequest sent = captor.getValue();
assertEquals("ORD-41", sent.orderId());
assertEquals(new BigDecimal("250.00"), sent.amount());
```

Đây là **biến thể interface** khác với `charge(String, BigDecimal)` ở mục 3; `PaymentRequest` là DTO ứng dụng giả định có các accessor tương ứng, cần import `org.mockito.ArgumentCaptor`. Captor không tự chứng minh “đúng thứ tự”; **vị trí của `order.verify(...)`** mới làm điều đó, còn captor giúp assert dữ liệu đi qua mốc.

Không cần dùng captor cho mọi lời gọi đơn giản. Nếu giá trị literal biểu đạt đủ hợp đồng, `order.verify(payment).charge("ORD-41", expectedTotal)` ngắn và dễ đọc hơn.

## 8. Đừng tự biến test thành sơ đồ trình tự triển khai

Một test giòn có thể liệt kê toàn bộ lời gọi:

```java
InOrder order = inOrder(audit, stock, events, payment);

order.verify(audit).record("checkout-started");
order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(events).publish("ORD-41", "RESERVED");
order.verify(payment).charge(
        "ORD-41", new BigDecimal("250.00"));
order.verify(audit).record("charged");
order.verify(events).publish("ORD-41", "PAID");
order.verifyNoMoreInteractions();
```

Nếu **mọi dòng trên đều là ràng buộc nghiệp vụ**, kiểm tra chặt có thể đúng. Tuy nhiên, với phần lớn unit test, vị trí chính xác của `audit.record` hoặc sự kiện phục vụ telemetry không thuộc hợp đồng chính của thanh toán.

Bản kiểm chứng chọn lọc thường bền hơn:

```java
InOrder order = inOrder(stock, payment, events);
order.verify(stock).reserve("ORD-41", "BOOK", 2);
order.verify(payment).charge(
        "ORD-41", new BigDecimal("250.00"));
order.verify(events).publish("ORD-41", "PAID");
```

Bản thứ hai vẫn phát hiện lỗi đảo thứ tự giữa ba hành động quan trọng, nhưng **cho phép thêm bước phụ trợ hợp lệ**. Đây chính là lợi ích của kiểm chứng **một phần chuỗi**.

### Một cách chọn các mốc cần kiểm tra

Trước khi viết `InOrder`, hãy hỏi:

1. Nếu đảo A và B, hệ thống có thể sai nghiệp vụ hay gây tác dụng phụ nguy hiểm không?
2. Thứ tự này có được mô tả trong yêu cầu, giao thức hoặc hợp đồng của dịch vụ không?
3. Nếu thêm một log hoặc helper ở giữa mà giữ nguyên kết quả, test có nên tiếp tục pass không?
4. Có thể kiểm tra thứ tự qua trạng thái hoặc một fake rõ ràng hơn không?

Nếu A và B là những lời gọi nội bộ không có yêu cầu về thứ tự, **không cần dùng `InOrder`**. Nếu chỉ cần biết hai hiệu ứng đều xảy ra, `verify` thường đã đủ.

## 9. Những giới hạn khi kiểm tra thứ tự

### `InOrder` không thay thế kiểm tra kết quả

Test chỉ verify `reserve → charge → publish` vẫn có thể pass nếu SUT tính sai số tiền nhưng bạn dùng matcher quá rộng, hoặc trả một biên nhận sai. Trong unit test, hãy **assert kết quả quan sát được trước**, rồi verify hiệu ứng và thứ tự cần thiết.

### Nó không xác minh mọi trạng thái trung gian

`InOrder` kiểm tra thứ tự invocation ghi trên mock, không tự chứng minh kho đã giữ hàng thành công hay giao dịch đã thực sự được thanh toán. Với những yêu cầu này, cần test xử lý ngoại lệ, fake có trạng thái hoặc integration test thích hợp. Ví dụ, chỉ gọi `stock.reserve(...)` trước `payment.charge(...)` chưa đủ nếu `reserve` báo thất bại mà SUT vẫn charge.

### Đa luồng và bất đồng bộ

Các invocation trên nhiều thread có thể có thứ tự quan sát khó xác định nếu không có cơ chế đồng bộ. `InOrder` không tự tạo bảo đảm *happens-before* trong Java Memory Model và không thay thế việc thiết kế quy tắc đồng bộ.

Nếu SUT trả `CompletableFuture`, hãy đợi công việc hoàn thành bằng `join()` hoặc một tín hiệu xác định **trước khi verify**:

```java
CompletableFuture<Receipt> future = sut.checkoutAsync(...);

// Chờ theo giao thức của ứng dụng, không đoán bằng Thread.sleep(...).
Receipt result = future.join();

assertEquals(expectedTotal, result.total());

InOrder order = inOrder(stock, payment, events);
// Verify các mốc có thứ tự tại đây.
```

Đoạn này là khung ý tưởng: `checkoutAsync`, `expectedTotal` và `CompletableFuture` giả định code ứng dụng có một API async trả `Receipt`, không phải API `checkout` đồng bộ ở ví dụ mục 3. Nếu thứ tự trên nhiều thread không được đặc tả, đừng bắt test phụ thuộc vào một lịch chạy ngẫu nhiên.

### Mock phải là phụ thuộc thật được SUT dùng

Nếu SUT bí mật tự tạo cổng thanh toán khác thay vì dùng `payment` mock đã inject, `InOrder` trên mock đó không quan sát được hoạt động thật. Constructor injection giúp test kiểm soát đúng ranh giới. Test tốt không tự suy ra thứ tự của toàn ứng dụng từ một tập mock không được dùng.

## 10. Khi `InOrder` báo thất bại: cách điều tra

| Triệu chứng | Khả năng cần xem xét | Bước xử lý |
| --- | --- | --- |
| `Wanted but not invoked` hoặc lời gọi mong đợi không xuất hiện | SUT chưa chạy nhánh cần thiết, sai mock hoặc sai đối số. | Kiểm tra đầu vào, mock được inject, cách match tham số. |
| Invocation có tồn tại nhưng không đúng thứ tự | SUT thực hiện mốc sau trước mốc trước, hoặc test chọn nhầm thứ tự. | Đối chiếu yêu cầu nghiệp vụ và luồng thực tế. |
| Test cũ fail sau khi thêm một log/event | Test đã verify quá nhiều chi tiết hoặc dùng `verifyNoMoreInteractions` không cần thiết. | Giữ lại những mốc nghiệp vụ bắt buộc. |
| Số lần gọi lặp khác dự kiến | Có retry, callback hoặc một nhánh chạy nhiều lần. | Kiểm tra yêu cầu số lần; dùng `times(n)` nếu cần. |
| Test lúc pass lúc fail trong CI | Có chia sẻ mock, state global, hoặc xử lý async chưa hoàn thành. | Cô lập test, đợi hoàn tất, làm rõ thứ tự giữa thread. |

### Lời gọi lặp và `times(n)`

Nếu API yêu cầu thử lại, thứ tự giữa các lần có thể quan trọng. Mockito hỗ trợ:

```java
InOrder order = inOrder(gateway, audit);
order.verify(gateway, times(2)).attempt("ORD-52");
order.verify(audit).record("retried");
```

Đây là ví dụ khái niệm của một giao thức retry: giả định mock `gateway` có `attempt(String)` và `audit` có `record(String)`; cần import `Mockito.times`. Chỉ ràng buộc **đúng hai lần thử** khi đó thực sự là hợp đồng, không phải chi tiết thuật toán retry hiện tại. Với tương tác lặp phức tạp, nên tách các pha hoặc test riêng để lịch sử invocation dễ hiểu hơn.

### Cách đọc lại test khi refactor

Khi đổi cách thực thi `CheckoutService`, xem những dòng `InOrder` còn biểu đạt **mốc nghiệp vụ** hay chỉ phản ánh cách viết Java hôm trước. Nếu thay helper hoặc thêm logging mà ba mốc giữ hàng, charge, phát `PAID` vẫn đúng, test chọn lọc nên tiếp tục pass.

## 11. Checklist thực hành

1. **Ghi rõ hợp đồng thứ tự:** ví dụ “giữ hàng trước thu tiền”, không chỉ “gọi theo thứ tự code hiện tại”.
2. **Xác định các cổng bên ngoài:** mock/fake cho stock, payment, event; để SUT là code thật.
3. **Tạo mock mới theo từng test:** tránh trạng thái invocation còn lại từ test khác.
4. **Stub tối thiểu:** chuẩn bị phản hồi theo kịch bản nếu có phương thức trả giá trị hoặc ném lỗi.
5. **Act trước:** gọi SUT rồi assert kết quả/ngoại lệ mà người dùng hoặc hệ thống quan sát được.
6. **Chọn các mốc cần thiết:** xác định *chuỗi con* có thứ tự cần bảo đảm.
7. **Dùng `InOrder` đúng tập mock:** có thể kiểm tra trên một hoặc nhiều mock.
8. **Không khóa lời gọi xen giữa:** bỏ qua log, helper, telemetry nếu chúng không thuộc hợp đồng thứ tự.
9. **Không thêm `verifyNoMoreInteractions` tự động:** hiểu phạm vi và chỉ dùng khi cần.
10. **Với async, chờ completion:** không suy diễn thứ tự từ một test chạy trước khi công việc hoàn thành.

## 12. Tự kiểm tra

**1. Hai dòng `verify(stock).reserve(...)` và `verify(payment).charge(...)` có chứng minh stock được gọi trước payment không?**  
Không. Hai verification độc lập chỉ chứng minh các lời gọi xảy ra. Dùng `InOrder` nếu thứ tự là yêu cầu.

**2. Có thể chỉ verify `reserve → charge → PAID` dù giữa chúng còn log và sự kiện `RESERVED` không?**  
Có. `InOrder` cho phép kiểm tra chuỗi con; những invocation khác có thể xen giữa.

**3. Nếu một lời gọi bị bỏ qua nằm trên mock đã đưa vào `inOrder(...)`, test sẽ tự động fail không?**  
Không. `InOrder` không mặc định buộc verify tất cả invocation; nó chỉ kiểm tra những mốc được gọi qua `order.verify(...)` và các điều kiện bổ sung nếu test chủ động thêm.

**4. `order.verifyNoMoreInteractions()` có bảo đảm không còn lời gọi chưa verify ở mọi vị trí không?**  
Không. Nó quan tâm những lời gọi chưa verify **sau tương tác đã verify cuối cùng**. Muốn xét toàn bộ lịch sử mock, dùng `Mockito.verifyNoMoreInteractions(...)` khi hợp đồng thực sự cần.

**5. Có thể kiểm tra thứ tự trên cùng một mock không?**  
Có. Ví dụ `order.verify(events).publish(..., "RESERVED")` rồi `order.verify(events).publish(..., "PAID")`.

**6. Vì sao không nên verify thứ tự của mọi log, helper, và telemetry?**  
Vì thường đó là chi tiết triển khai có thể thay đổi mà không làm sai nghiệp vụ; test sẽ dễ vỡ khi refactor.

**7. Nếu SUT xử lý bất đồng bộ, có nên gọi `InOrder.verify` ngay khi khởi tạo future?**  
Không. Cần chờ công việc hoàn tất theo giao thức xác định; `InOrder` không tự đồng bộ hóa ứng dụng.

**8. Nếu phải xác minh số tiền đi qua `payment.charge(PaymentRequest)` đúng tại mốc thứ hai, dùng gì?**  
Có thể dùng `ArgumentCaptor` trong `order.verify(payment).charge(captor.capture())`, rồi assert các field của request. Thứ tự do `InOrder` kiểm tra; dữ liệu do assertion kiểm tra.

**Ghi nhớ:** `InOrder` dùng để xác nhận **những tương tác có ý nghĩa xuất hiện theo đúng thứ tự**, không phải để chép lại toàn bộ lịch sử gọi hàm của SUT. Hãy chọn *chuỗi con* ổn định theo hợp đồng, assert kết quả nghiệp vụ trước rồi verify những mốc cần thiết; cho phép các tương tác phụ trợ hợp lệ xen giữa để test vừa phát hiện đảo thứ tự nguy hiểm vừa bền khi refactor.
