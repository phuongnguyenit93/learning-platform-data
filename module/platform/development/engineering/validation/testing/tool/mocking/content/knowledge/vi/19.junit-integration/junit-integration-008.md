# Phối hợp assertion ngoại lệ, assertion theo nhóm và verification

> **Kết hợp JUnit — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Unit test Java dùng JUnit Jupiter và Mockito thường phải kiểm tra **ba mặt khác nhau của cùng một kịch bản**: kết quả hoặc ngoại lệ do SUT (*System Under Test*) tạo ra, các thuộc tính liên quan cần cùng đúng, và những lời gọi sang phụ thuộc mà SUT được phép hoặc không được phép thực hiện. `assertThrows(...)`, `assertAll(...)` và `verify(...)` giải quyết những câu hỏi khác nhau, nhưng cần được phối hợp theo thứ tự phù hợp để test rõ nghĩa và không giòn khi refactor. Bài này sử dụng mock/stub để cô lập phụ thuộc, kiểm tra dữ liệu bằng assertion, quan sát request bằng `ArgumentCaptor` và giữ verification vừa đủ tại các ranh giới nghiệp vụ.

## 1. Ba lớp khẳng định trong một test

Giả sử một dịch vụ checkout giữ hàng, yêu cầu thu tiền và gửi biên nhận. Yêu cầu nghiệp vụ gồm:

- Đầu vào không hợp lệ phải bị từ chối **trước khi gọi bất kỳ cổng ngoài nào**.
- Nếu kho không giữ được hàng, SUT phải thông báo lỗi và **không yêu cầu thanh toán**.
- Nếu cổng thanh toán từ chối, SUT phải báo lỗi và **không gửi biên nhận thành công**.
- Nếu thành công, biên nhận phải đúng mã đơn, số tiền và mã giao dịch; cổng thanh toán và cổng thông báo nhận dữ liệu đúng.

Ta cần phân biệt:

| Công cụ | Điều test đang hỏi | Ví dụ |
| --- | --- | --- |
| `assertThrows(ExpectedException.class, executable)` | **SUT có ném loại ngoại lệ mong đợi không?** | Kho hết hàng → `OutOfStockException`. |
| `assertThrowsExactly(...)` | **Loại ngoại lệ có đúng chính xác class đã nêu không?** | Validation → đúng `IllegalArgumentException`, không chấp nhận subclass. |
| `assertAll("nhóm", ... )` | **Những thuộc tính độc lập nào phải cùng thỏa mãn?** | Biên nhận có ID, số tiền, payment reference đúng. |
| `verify(mock).method(...)` | **Tương tác cần thiết đã xảy ra với đúng đối số/số lần chưa?** | `payment.charge(...)` được gọi một lần. |
| `verifyNoInteractions(mock...)` | **Có chắc chắn không hề gọi những cổng bị cấm trên nhánh này?** | Đầu vào không hợp lệ → không gọi kho, thanh toán, email. |
| `verify(mock, never()).method(...)` | **Một method cụ thể không được gọi chưa?** | Không gửi thông báo thành công sau lỗi thanh toán. |
| `ArgumentCaptor<T>` | **Đối số thật mà SUT đã gửi là gì?** | Capture `ChargeRequest` và assert các trường. |

Không cần dùng tất cả công cụ ở mọi test. **Chọn công cụ theo câu hỏi nghiệp vụ**, không biến mỗi test thành mẫu boilerplate cứng.

## 2. Cách tổ chức Arrange – Act – Assert – Verify

Một test thành công có cấu trúc dễ đọc:

```java
// Arrange — stub phản hồi của phụ thuộc, tạo SUT thật.
when(inventory.reserve("ORD-21", "BOOK", 2)).thenReturn(true);
when(payment.charge(any(ChargeRequest.class)))
        .thenReturn("PAY-21");

// Act — chỉ gọi hành vi công khai của SUT.
Receipt actual = sut.checkout(validRequest());

// Assert — nhóm các giá trị trả về liên quan.
assertAll("receipt",
        () -> assertEquals("ORD-21", actual.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), actual.total()),
        () -> assertEquals("PAY-21", actual.paymentId())
);

// Verify — kiểm tra những hiệu ứng ngoài biên cần bảo vệ.
verify(inventory).reserve("ORD-21", "BOOK", 2);
verify(payment).charge(any(ChargeRequest.class));
```

Đây là **trích đoạn**; phần 6 có lớp, import và test hoàn chỉnh.

Nhánh lỗi cần tổ chức hơi khác:

```java
PaymentRejectedException failure = assertThrows(
        PaymentRejectedException.class,
        () -> sut.checkout(validRequest())
);

assertAll("payment failure",
        () -> assertEquals("CARD_DECLINED", failure.code()),
        () -> assertEquals("card declined", failure.getMessage())
);

verify(payment).charge(any(ChargeRequest.class));
verifyNoInteractions(notifications);
```

Ở đây **Act nằm trong lambda của `assertThrows`**. Nếu code không ném ngoại lệ hoặc ném sai loại, assertion thất bại. Nếu ném đúng, test tiếp tục assert thông tin lỗi và verify hiệu ứng.

### Sơ đồ quyết định

```mermaid
flowchart TD
    A[Arrange: tạo SUT thật + stub các cổng] --> B{Kịch bản mong đợi gì?}
    B -->|Giá trị trả về| C[Act: gọi SUT]
    B -->|Ngoại lệ| D[Act bằng assertThrows]
    C --> E[assertAll những field quan trọng]
    D --> F[Assert message / mã lỗi khi có hợp đồng]
    E --> G[Verify hiệu ứng cần thiết]
    F --> G
    G --> H{Nhánh lỗi có cổng bị cấm?}
    H -->|Có| I[verifyNoInteractions / never]
    H -->|Không| J[Kết thúc]
    I --> J
```

## 3. `assertThrows`: khẳng định ngoại lệ nhưng vẫn lấy được object lỗi

JUnit Jupiter có dạng:

```java
<T extends Throwable> T assertThrows(
        Class<T> expectedType, Executable executable);
```

Trong test thông thường:

```java
IllegalArgumentException failure = assertThrows(
        IllegalArgumentException.class,
        () -> sut.checkout(invalidRequest)
);

assertEquals("quantity must be positive", failure.getMessage());
```

Các điểm cần nhớ:

1. Lambda `() -> sut.checkout(...)` chứa **lời gọi SUT thật**, không phải gọi một mock đã stub để ném lỗi.
2. `assertThrows` **trả về object ngoại lệ** vừa bắt được để test kiểm tra mã lỗi, message hoặc cause.
3. Nếu code không ném lỗi, assertion thất bại.
4. Nếu code ném lỗi **không thuộc loại mong đợi**, assertion thất bại.
5. `assertThrows(BaseException.class, ...)` chấp nhận ngoại lệ là **subclass của `BaseException`**.

### `assertThrowsExactly` khác ở đâu?

`assertThrowsExactly(Expected.class, ...)` yêu cầu **đúng class**, không chấp nhận subclass. Ví dụ:

```java
// Chấp nhận IllegalArgumentException hoặc lớp con:
assertThrows(IllegalArgumentException.class, () -> sut.checkout(bad));

// Chỉ chấp nhận chính IllegalArgumentException:
assertThrowsExactly(IllegalArgumentException.class,
        () -> sut.checkout(bad));
```

Nên dùng loại nào?

| Ý định | Nên chọn |
| --- | --- |
| Hợp đồng cho phép các ngoại lệ con chuyên biệt của một loại lỗi chung. | `assertThrows(BaseException.class, ...)` |
| API quy định chính xác loại exception, subclass khác là sai hợp đồng. | `assertThrowsExactly(SpecificException.class, ...)` |
| Muốn kiểm tra message/mã lỗi/cause. | Lấy giá trị trả về của một trong hai phương thức rồi dùng assertion. |

Trong đa số unit test, `assertThrows` đủ linh hoạt. Đừng bắt exact class nếu subtype cũng là cách triển khai hợp lệ của API. Tương tự, đừng chỉ assert `RuntimeException.class` khi yêu cầu thật sự là `PaymentRejectedException`, bởi loại quá rộng có thể khiến lỗi `NullPointerException` ngoài ý muốn làm test qua.

### Chọn đúng phạm vi lambda

Nên làm:

```java
PaymentRejectedException error = assertThrows(
        PaymentRejectedException.class,
        () -> sut.checkout(validRequest())
);

verifyNoInteractions(notifications);
```

Không nên gom toàn bộ test vào lambda:

```java
// Sai thiết kế kiểm thử:
assertThrows(RuntimeException.class, () -> {
    sut.checkout(validRequest());
    verify(notifications).sendReceipt(
            "buyer@example.test", "ORD-21",
            new BigDecimal("250.00"));
});
```

Nếu bỏ kiểm tra loại ngoại lệ cụ thể và thêm assertion/verification vào vùng bắt lỗi, một lỗi ngoài ý muốn từ dòng khác có thể khiến test được hiểu sai. Nguyên tắc tốt là **lambda của `assertThrows` chỉ bao quanh thao tác được kỳ vọng ném ngoại lệ**.

## 4. `assertAll`: gom những assertion độc lập theo một ý nghĩa

Không phải lúc nào một lỗi cũng chỉ có một điều kiện cần kiểm tra. Sau checkout, một biên nhận có nhiều thuộc tính cùng quan trọng:

```java
assertAll("checkout receipt",
        () -> assertEquals("ORD-21", receipt.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), receipt.total()),
        () -> assertEquals("PAY-21", receipt.paymentId())
);
```

Các biểu thức đều là `Executable` của JUnit Jupiter. `assertAll` cố gắng thực thi **tất cả những assertion trong nhóm**, rồi tổng hợp các thất bại thông thường thành một lỗi kiểm thử (thường là `MultipleFailuresError`). Điều này có lợi khi nhiều field sai: test báo được nhiều thông tin trong một lần chạy thay vì dừng ngay ở field đầu tiên.

### Phân biệt `assertAll` với nhiều `assertEquals` nối tiếp

```java
// Nếu ID sai, những assertion sau sẽ không chạy:
assertEquals("ORD-21", receipt.orderId());
assertEquals(new BigDecimal("250.00"), receipt.total());
assertEquals("PAY-21", receipt.paymentId());
```

```java
// Trong nhóm, JUnit tiếp tục kiểm tra các field khác:
assertAll("receipt",
        () -> assertEquals("ORD-21", receipt.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), receipt.total()),
        () -> assertEquals("PAY-21", receipt.paymentId())
);
```

`assertAll` **không có nghĩa cả nhóm chạy nguyên tử** và cũng không rollback tác dụng phụ. Nó chỉ là cách **nhóm assertion** và trình bày nhiều lỗi. Những thứ như `OutOfMemoryError` có thể khiến việc thực thi bị ngắt theo cơ chế JUnit, không nên dựa vào tính “luôn chạy hết” tuyệt đối cho mọi `Throwable`.

### Nhóm những thuộc tính thật sự liên quan

Hợp lý:

```java
assertAll("payment request",
        () -> assertEquals("ORD-21", request.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), request.amount()),
        () -> assertEquals("VND", request.currency())
);
```

Ít hữu ích:

```java
// Không nên dồn cả việc gọi SUT, kiểm tra ngoại lệ,
// nhiều verify có tác dụng phụ và cleanup vào một assertAll.
```

Giữ ranh giới **Arrange/Act** ra ngoài và **assertions về một kết quả** trong nhóm. Khi cần nhiều nhóm độc lập, có thể dùng `assertAll` lồng nhau với tên dễ đọc, nhưng tránh cấu trúc quá sâu khiến thông báo lỗi khó theo dõi.

### Group assertion cho exception

Nếu một loại lỗi nghiệp vụ có cả `code()` và message:

```java
PaymentRejectedException error = assertThrows(
        PaymentRejectedException.class,
        () -> sut.checkout(validRequest())
);

assertAll("payment rejection",
        () -> assertEquals("CARD_DECLINED", error.code()),
        () -> assertEquals("card declined", error.getMessage())
);
```

Không cần nhóm riêng nếu chỉ có **một assertion ngắn**. Lợi ích của `assertAll` lớn nhất khi nhiều thuộc tính của cùng một object đều là hợp đồng quan trọng.

## 5. Mockito verification: kiểm tra hiệu ứng, không thay cho assertion

Mockito cung cấp:

```java
verify(payment).charge(expectedCharge);
verify(notifications).sendReceipt(
        "buyer@example.test",
        "ORD-21",
        new BigDecimal("250.00")
);
```

Hai dòng trên chứng minh **những lời gọi đã xảy ra với đối số mong đợi**. Chúng không tự chứng minh biên nhận do `checkout(...)` trả về có đúng tổng tiền hoặc mã giao dịch. Vì vậy hãy **assert kết quả công khai trước**, rồi verify những hiệu ứng qua cổng ngoài.

`verify(mock).method(...)` mặc định yêu cầu **đúng một lần gọi khớp**; có thể biểu đạt tường minh `times(1)` khi muốn nhấn mạnh hợp đồng.

### Kiểm tra lời gọi bị cấm trên nhánh lỗi

Hai API có ý nghĩa khác nhau:

```java
verifyNoInteractions(payment, notifications);
```

nghĩa là những mock này **chưa nhận bất kỳ invocation nào được ghi nhận**. Nếu thanh toán và thông báo đều bị cấm trên nhánh hết hàng, đây là câu khẳng định rõ nhất.

```java
verify(notifications, never()).sendReceipt(
        anyString(), anyString(), any(BigDecimal.class));
```

nghĩa là **method này với những đối số khớp điều kiện** không được gọi. Các invocation khác trên `notifications` vẫn có thể đã xảy ra; thậm chí `sendReceipt` với đối số không khớp matcher cũng không bị câu này phát hiện.

**Không mặc định thay `verifyNoInteractions` bằng `never()`.** Nếu toàn bộ cổng bị cấm, chọn `verifyNoInteractions`; nếu chỉ **một thao tác** bị cấm nhưng thao tác khác trên cùng cổng được phép, dùng `never()` cho method cụ thể.

### Đừng lạm dụng `verifyNoMoreInteractions`

`verifyNoMoreInteractions(mock)` yêu cầu không còn invocation **chưa được verify** trong lịch sử mock; dùng bừa sẽ khóa chặt những tương tác không thuộc hợp đồng. Test có thể gãy khi SUT thêm log, metric hoặc query phụ trợ hợp lệ. Chỉ dùng khi **tất cả lời gọi khác thực sự bị cấm**, không thêm sau mọi `verify` như một nghi thức.

## 6. Ví dụ hoàn chỉnh: JUnit Jupiter + Mockito cho checkout

Đoạn test dưới đây tự chứa, dùng Java 17+ (`record`), JUnit Jupiter và `mockito-junit-jupiter`. SUT là object thật, ba phụ thuộc được cô lập bằng Mockito mock.

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertThrowsExactly;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {

    interface InventoryPort {
        boolean reserve(String orderId, String sku, int quantity);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface NotificationPort {
        void sendReceipt(String email, String orderId,
                         BigDecimal amount);
    }

    record CheckoutRequest(
            String orderId,
            String sku,
            int quantity,
            BigDecimal unitPrice,
            String email) { }

    record ChargeRequest(
            String orderId, BigDecimal amount, String currency) { }

    record Receipt(
            String orderId, BigDecimal total, String paymentId) { }

    static final class OutOfStockException extends RuntimeException {
        private final String sku;

        OutOfStockException(String sku) {
            super("insufficient stock for " + sku);
            this.sku = sku;
        }

        String sku() {
            return sku;
        }
    }

    static final class PaymentRejectedException
            extends RuntimeException {
        private final String code;

        PaymentRejectedException(String code, String message) {
            super(message);
            this.code = code;
        }

        String code() {
            return code;
        }
    }

    static final class CheckoutService {
        private final InventoryPort inventory;
        private final PaymentPort payment;
        private final NotificationPort notifications;

        CheckoutService(
                InventoryPort inventory,
                PaymentPort payment,
                NotificationPort notifications) {
            this.inventory = inventory;
            this.payment = payment;
            this.notifications = notifications;
        }

        Receipt checkout(CheckoutRequest request) {
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.email() == null
                    || request.email().isBlank()) {
                throw new IllegalArgumentException(
                        "invalid checkout request");
            }

            if (request.quantity() <= 0) {
                throw new IllegalArgumentException(
                        "quantity must be positive");
            }
            if (request.unitPrice() == null
                    || request.unitPrice().signum() <= 0) {
                throw new IllegalArgumentException(
                        "unit price must be positive");
            }

            BigDecimal total = request.unitPrice()
                    .multiply(BigDecimal.valueOf(request.quantity()));

            if (!inventory.reserve(
                    request.orderId(),
                    request.sku(),
                    request.quantity())) {
                throw new OutOfStockException(request.sku());
            }

            ChargeRequest charge = new ChargeRequest(
                    request.orderId(), total, "VND");
            String paymentId = payment.charge(charge);

            notifications.sendReceipt(
                    request.email(), request.orderId(), total);

            return new Receipt(request.orderId(), total, paymentId);
        }
    }

    @Mock InventoryPort inventory;
    @Mock PaymentPort payment;
    @Mock NotificationPort notifications;

    @Captor ArgumentCaptor<ChargeRequest> chargeCaptor;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // SUT thật; phụ thuộc giả được tạo cho từng test.
        sut = new CheckoutService(
                inventory, payment, notifications);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest(
                "ORD-21", "BOOK", 2,
                new BigDecimal("125.00"),
                "buyer@example.test");
    }

    @Test
    void thanh_cong_assert_nhom_va_verify_request() {
        // Arrange
        when(inventory.reserve("ORD-21", "BOOK", 2))
                .thenReturn(true);
        when(payment.charge(any(ChargeRequest.class)))
                .thenReturn("PAY-21");

        // Act
        Receipt actual = sut.checkout(validRequest());

        // Assert nhóm các thuộc tính của giá trị trả về.
        assertAll("receipt",
                () -> assertEquals("ORD-21", actual.orderId()),
                () -> assertEquals(new BigDecimal("250.00"),
                        actual.total()),
                () -> assertEquals("PAY-21", actual.paymentId())
        );

        // Verify tương tác qua đúng những cổng nghiệp vụ.
        verify(inventory).reserve("ORD-21", "BOOK", 2);
        verify(payment).charge(chargeCaptor.capture());

        ChargeRequest sent = chargeCaptor.getValue();
        assertAll("charge request",
                () -> assertEquals("ORD-21", sent.orderId()),
                () -> assertEquals(new BigDecimal("250.00"),
                        sent.amount()),
                () -> assertEquals("VND", sent.currency())
        );

        verify(notifications).sendReceipt(
                "buyer@example.test",
                "ORD-21",
                new BigDecimal("250.00"));
    }

    @Test
    void dau_vao_sai_assert_ngoai_le_va_khong_tuong_tac() {
        CheckoutRequest invalid = new CheckoutRequest(
                "ORD-21", "BOOK", 0,
                new BigDecimal("125.00"),
                "buyer@example.test");

        // Validation phải dừng trước mọi tác dụng phụ.
        IllegalArgumentException failure = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> sut.checkout(invalid));

        assertEquals("quantity must be positive",
                failure.getMessage());

        verifyNoInteractions(inventory, payment, notifications);
    }

    @Test
    void het_hang_assert_thong_tin_loi_va_chan_thanh_toan() {
        when(inventory.reserve("ORD-21", "BOOK", 2))
                .thenReturn(false);

        OutOfStockException failure = assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(validRequest()));

        assertAll("out of stock",
                () -> assertEquals("BOOK", failure.sku()),
                () -> assertEquals(
                        "insufficient stock for BOOK",
                        failure.getMessage())
        );

        // Kho đã được hỏi; thanh toán/email chưa được gọi.
        verify(inventory).reserve("ORD-21", "BOOK", 2);
        verifyNoInteractions(payment, notifications);
    }

    @Test
    void thanh_toan_tu_choi_khong_duoc_gui_bien_nhan() {
        when(inventory.reserve("ORD-21", "BOOK", 2))
                .thenReturn(true);
        when(payment.charge(any(ChargeRequest.class)))
                .thenThrow(new PaymentRejectedException(
                        "CARD_DECLINED", "card declined"));

        PaymentRejectedException failure = assertThrows(
                PaymentRejectedException.class,
                () -> sut.checkout(validRequest()));

        assertAll("payment rejection",
                () -> assertEquals(
                        "CARD_DECLINED", failure.code()),
                () -> assertEquals(
                        "card declined", failure.getMessage())
        );

        // Một số tương tác trước lỗi là hợp lệ.
        verify(inventory).reserve("ORD-21", "BOOK", 2);
        verify(payment).charge(new ChargeRequest(
                "ORD-21", new BigDecimal("250.00"), "VND"));

        // Nhưng biên nhận thành công không được gửi.
        verifyNoInteractions(notifications);
    }
}
```

### Điều gì đã được kiểm tra?

| Kịch bản | Loại assertion | Verification quan trọng |
| --- | --- | --- |
| Thành công | `assertAll` trên `Receipt` và `ChargeRequest`. | Đã giữ hàng, đã charge đúng request và đã gửi biên nhận. |
| Đầu vào số lượng `0` | `assertThrowsExactly` + assert message. | `verifyNoInteractions` cả ba cổng. |
| Hết hàng | `assertThrows` + `assertAll` với SKU/message. | Có gọi kho; không gọi thanh toán và thông báo. |
| Thanh toán từ chối | `assertThrows` + `assertAll` với code/message. | Có giữ hàng, có yêu cầu charge; không gửi biên nhận. |

Các test có tính **phân đoạn theo trạng thái nghiệp vụ**: nhánh lỗi sớm không cần thiết lập stubbing cho cổng mà SUT không được phép gọi. Điều này giúp làm việc tốt với strict stubbing và khiến setup phản ánh đúng kịch bản.

### Một giới hạn nghiệp vụ của ví dụ

Ở test thanh toán từ chối, kho đã được yêu cầu giữ hàng trước khi gateway ném lỗi. SUT minh họa **chưa triển khai hoàn trả số lượng kho** hay một giao thức saga/compensation. Test chỉ chứng minh **không gửi biên nhận thành công sau lỗi**, không được diễn giải rằng toàn bộ giao dịch đã được rollback.

Trong ứng dụng thực, nếu yêu cầu “khôi phục đặt chỗ khi charge thất bại”, cần **thiết kế hành vi đó trong SUT** (hoặc bộ điều phối phù hợp) và bổ sung test về hủy giữ hàng. Không nên thêm verification `release(...)` khi code minh họa chưa có API hoặc hành vi đó.

## 7. Vì sao phải tách assertion kết quả và verification?

Giả sử test chỉ viết:

```java
sut.checkout(validRequest());

verify(payment).charge(any(ChargeRequest.class));
```

Test có thể pass khi SUT gửi request số tiền sai, trả biên nhận sai hoặc gửi thông báo đến email khác. `any(ChargeRequest.class)` chỉ nói rằng có một request không `null` được gửi.

Ngược lại, nếu chỉ assert:

```java
Receipt receipt = sut.checkout(validRequest());
assertEquals(new BigDecimal("250.00"), receipt.total());
```

thì có thể bỏ sót việc SUT **không hề yêu cầu thanh toán** hoặc gửi biên nhận không đúng đích, nếu code sản phẩm được sửa mà vẫn tạo receipt bằng dữ liệu nội bộ.

**Test đúng mục tiêu có thể cần cả hai góc nhìn:** giá trị trả về và hiệu ứng ở ranh giới hệ thống. Nhưng không nhất thiết phải verify từng helper nội bộ; chỉ chọn cổng có tác dụng thực tế hoặc hợp đồng tương tác rõ ràng.

### Công thức ba câu hỏi

Trước mỗi test, hãy viết ra ba câu:

1. **Kết quả công khai là gì?** Value, state hay exception?
2. **Những thuộc tính nào của kết quả cần cùng đúng?** Có cần `assertAll` không?
3. **Những hiệu ứng nào bắt buộc xảy ra hoặc bị cấm?** Dùng `verify` hay `verifyNoInteractions` trên cổng nào?

Nếu không xác định được hiệu ứng ngoài biên cần bảo vệ, không cần ép thêm một `verify` chỉ cho đủ bộ ba công cụ.

## 8. `ArgumentCaptor` và assertion theo nhóm

Khi SUT tự tạo request để gửi sang phụ thuộc, test có thể không biết chính xác object nào đã được tạo. `ArgumentCaptor` giúp thu request đó tại bước verification:

```java
ArgumentCaptor<ChargeRequest> captor =
        ArgumentCaptor.forClass(ChargeRequest.class);

verify(payment).charge(captor.capture());

ChargeRequest actual = captor.getValue();
assertAll("payment command",
        () -> assertEquals("ORD-21", actual.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), actual.amount()),
        () -> assertEquals("VND", actual.currency())
);
```

Thứ tự quan trọng:

1. **SUT thực hiện lời gọi** trước khi capture.
2. `verify(payment).charge(captor.capture())` vừa xác nhận lời gọi khớp, vừa lưu đối số.
3. `getValue()` lấy **giá trị đã thu** để dùng trong `assertAll`.
4. Không cần thêm `verify(payment).charge(any(...))` nữa nếu đã verify cùng invocation bằng captor.

Nếu `ChargeRequest` là `record` có equality phù hợp, có thể thay toàn bộ capture bằng:

```java
verify(payment).charge(new ChargeRequest(
        "ORD-21", new BigDecimal("250.00"), "VND"));
```

Hai cách biểu đạt hợp đồng tương tự nhau trong trường hợp này. Captor hữu ích hơn khi cần kiểm tra **nhiều field độc lập**, có thông báo lỗi rõ hoặc DTO không implement `equals` theo nội dung.

### Captor không tạo snapshot đối tượng mutable

`ArgumentCaptor` lưu reference đến object đã được gửi. Nếu SUT gọi mock rồi sửa object mutable, dữ liệu từ `getValue()` có thể phản ánh **trạng thái sau mutation**, không phải trạng thái đúng tại thời điểm gửi. Dùng DTO bất biến (`record` với các thành phần bất biến) hoặc snapshot trong một `Answer` nhỏ nếu test thực sự cần quan sát dữ liệu tại đúng thời điểm invocation.

### Khi nào nên dùng `argThat` thay captor?

Một predicate ngắn có thể gọn:

```java
verify(payment).charge(argThat(command ->
        command != null
        && command.amount().compareTo(
                new BigDecimal("250.00")) == 0));
```

Lưu ý `BigDecimal.equals` còn xét scale; `compareTo` bằng `0` chỉ khẳng định giá trị số học tương đương. Nếu tiền tệ, order ID hay scale cũng là hợp đồng, thêm điều kiện thích hợp hoặc dùng captor cùng nhiều assertion.

## 9. Kết hợp `assertThrows` với `verifyNoInteractions` ở nhánh lỗi

Một exception đúng **chưa đủ** chứng minh không có tác dụng phụ.

Ví dụ phương thức xử lý input sai:

```java
IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> sut.checkout(invalid));

assertEquals("quantity must be positive",
        error.getMessage());

verifyNoInteractions(inventory, payment, notifications);
```

Nếu code vô tình gọi `inventory.reserve(...)` trước khi validation rồi mới ném `IllegalArgumentException`, assertion ngoại lệ có thể vẫn pass, nhưng `verifyNoInteractions(inventory,...)` sẽ thất bại. Đây là giá trị thực tế của **phối hợp assertion ngoại lệ và verification**.

Ngược lại, ở nhánh hết hàng:

```java
OutOfStockException error = assertThrows(
        OutOfStockException.class,
        () -> sut.checkout(validRequest()));

verify(inventory).reserve("ORD-21", "BOOK", 2);
verifyNoInteractions(payment, notifications);
```

Không nên gọi `verifyNoInteractions(inventory,...)` cho nhánh này, bởi một tương tác với inventory **là yêu cầu** để biết hàng hết.

### Chọn tập mock cho verification âm

| Bối cảnh | Cách kiểm tra phù hợp |
| --- | --- |
| Validation thất bại trước mọi thao tác hạ tầng. | `verifyNoInteractions(inventory, payment, notifications)`. |
| Đã hỏi kho nhưng không còn hàng. | `verify(inventory)...` + `verifyNoInteractions(payment, notifications)`. |
| Đã hỏi kho và thử charge nhưng gateway từ chối. | `verify(inventory)...` + `verify(payment)...` + `verifyNoInteractions(notifications)`. |
| Có log lỗi trên một cổng audit nhưng tuyệt đối không gửi email. | Chỉ `verifyNoInteractions(notifications)`; không cấm audit hợp lệ. |
| Cổng thông báo có nhiều method, chỉ không được gọi `sendReceipt`. | `verify(notifications, never()).sendReceipt(...)` với matcher đúng hợp đồng. |

Một verification âm quá rộng có thể làm test sai mục tiêu: cấm cả những lời gọi được phép. Hãy xác định ranh giới bị cấm dựa trên **trạng thái nghiệp vụ**, không dựa vào việc “nhánh lỗi thì cấm hết”.

## 10. `assertAll` có gom được verification không?

Về mặt API, `verify(...)` của Mockito thường ném lỗi assertion khi không đạt, và `assertAll` của JUnit có thể tổng hợp những thất bại này cùng assertion JUnit:

```java
assertAll("public contract",
        () -> assertEquals(new BigDecimal("250.00"),
                receipt.total()),
        () -> verify(payment).charge(expectedCharge),
        () -> verify(notifications).sendReceipt(
                "buyer@example.test", "ORD-21",
                new BigDecimal("250.00"))
);
```

**Có thể làm, nhưng không nên mặc định.** Có ba lý do:

- Nó trộn **assertion trên giá trị** với **verification trên collaborator**, khiến ý định kiểm thử khó đọc khi nhóm lớn.
- Nếu verification đầu tiên thất bại, những verification sau vẫn có thể chạy để tổng hợp lỗi; điều đó chỉ có ý nghĩa nếu các kiểm tra thực sự độc lập và không cần setup lẫn nhau.
- Nếu test còn dùng captor, cần `verify(...capture())` hoàn tất **trước khi** gọi `captor.getValue()`; đưa cả hai vào những lambda độc lập nhưng phụ thuộc thứ tự sẽ khó hiểu.

Cách viết mặc định dễ bảo trì hơn:

```java
Receipt receipt = sut.checkout(validRequest());

assertAll("receipt",
        () -> assertEquals("ORD-21", receipt.orderId()),
        () -> assertEquals(new BigDecimal("250.00"),
                receipt.total())
);

verify(payment).charge(expectedCharge);
verify(notifications).sendReceipt(
        "buyer@example.test", "ORD-21",
        new BigDecimal("250.00"));
```

Trường hợp thật sự cần **báo cáo nhiều lỗi tương tác độc lập trong một lần chạy**, có thể nhóm verification riêng và đặt tên rõ, nhưng vẫn giữ việc gọi SUT và thu dữ liệu trước đó bên ngoài.

## 11. Tránh false positive khi kiểm tra exception

Một test chỉ cần ngoại lệ bất kỳ rất dễ cho cảm giác an toàn giả:

```java
// Quá rộng nếu hợp đồng là từ chối thanh toán:
// assertThrows(RuntimeException.class,
//         () -> sut.checkout(validRequest()));
```

Nếu SUT bị `NullPointerException` do quên stub giá trị trả về, test trên vẫn pass vì `NullPointerException` là `RuntimeException`. Nên bắt **loại lỗi nghiệp vụ cụ thể**:

```java
PaymentRejectedException failure = assertThrows(
        PaymentRejectedException.class,
        () -> sut.checkout(validRequest()));

assertEquals("CARD_DECLINED", failure.code());
```

### Đừng assert thông báo lỗi quá chi tiết nếu không là hợp đồng

Có hai mức:

- **Thông tin nghiệp vụ ổn định:** `code() == "CARD_DECLINED"`, mã tài nguyên hoặc nguyên nhân có cấu trúc.
- **Chuỗi thông báo trình bày:** có thể đổi do bản địa hóa, thay wording hoặc thêm context.

Nếu message phải có nội dung chính xác theo API, `assertEquals(...)` phù hợp. Nếu message chỉ để hỗ trợ debug, có thể kiểm tra một phần có ý nghĩa hoặc không kiểm tra. Không nên làm test gãy vì thay dấu câu hay cách diễn đạt không ảnh hưởng tới hành vi.

### Phân biệt ngoại lệ của SUT với lỗi assertion trong test

`assertThrows` bắt ngoại lệ mà **khối executable** ném ra. Nếu executable vô tình bao gồm cả `verify(...)` hoặc assertion khác, lỗi có thể phát sinh ở nơi không đúng mục tiêu. Nên để nó chỉ chứa **một lời gọi SUT** (hoặc một thao tác hẹp thực sự được kỳ vọng ném lỗi).

Đối với tác vụ sử dụng `CompletionStage`/`CompletableFuture`, ngoại lệ có thể được bọc bởi `CompletionException` khi gọi `join()`; test phải phân biệt loại lỗi lớp ngoài và `getCause()` nếu API bất đồng bộ có hợp đồng như vậy. Không dùng `assertThrows(PaymentRejectedException.class, () -> future.join())` nếu API thực sự bọc ngoại lệ.

## 12. MockitoExtension, strict stubbing và vòng đời test

Tổ chức test nhất quán giúp ba nhóm kiểm tra hoạt động đáng tin cậy:

```java
@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock InventoryPort inventory;
    @Mock PaymentPort payment;
    @Mock NotificationPort notifications;
    @Captor ArgumentCaptor<ChargeRequest> chargeCaptor;

    @BeforeEach
    void setUp() {
        sut = new CheckoutService(
                inventory, payment, notifications);
    }
}
```

Với JUnit 5 + Mockito hiện đại, `MockitoExtension` tự khởi tạo mock/captor và quản lý strict stubbing. Những stub không được dùng có thể gây `UnnecessaryStubbingException`; invocation không khớp với stub có thể gây `PotentialStubbingProblem`, tùy ngữ cảnh.

### Vì sao không stub tất cả trong `@BeforeEach`?

Sai ý định:

```java
@BeforeEach
void setUp() {
    sut = new CheckoutService(inventory, payment, notifications);

    // Không phải mọi test đều đi qua kho và payment.
    when(inventory.reserve("ORD-21", "BOOK", 2))
            .thenReturn(true);
    when(payment.charge(any(ChargeRequest.class)))
            .thenReturn("PAY-21");
}
```

Test validation không gọi cổng nào, nhưng hai stub vẫn tồn tại và có thể bị đánh dấu **không được sử dụng** khi phiên strict kết thúc.

Tốt hơn: để `@BeforeEach` chỉ tạo SUT, rồi **stub cục bộ theo nhánh test**. Với nhánh hết hàng chỉ cần stub inventory; với nhánh thanh toán từ chối cần cả inventory và payment; với input sai không cần stub.

Không nên dùng `lenient()` hoặc `reset(...)` đại trà để che stub thừa. `reset` còn xóa lịch sử invocation và stubbing, khiến test khó đọc và có thể bỏ qua dấu vết lỗi. Tạo fixture độc lập theo từng test và khai báo đúng dữ liệu cần thiết là lựa chọn dễ duy trì hơn.

### Mock, stub, fake và spy trong ví dụ

- `InventoryPort` và `PaymentPort` đóng vai trò **stub** khi `when(...).thenReturn/thenThrow` chuẩn bị phản hồi; cũng là **mock** khi test `verify` tương tác.
- `NotificationPort` là mock quan sát hiệu ứng; phương thức `void` không stub trên Mockito mock mặc định không thực hiện tác dụng phụ thật.
- **Fake** (ví dụ kho trong bộ nhớ) có thể hợp lý nếu test cần đọc/ghi trạng thái tồn kho qua nhiều lần thao tác; khi đó assert trạng thái fake thường ổn định hơn verify toàn bộ chuỗi thao tác nội bộ.
- **Spy** trên một object thật có thể chạy phương thức thật và gây tác dụng phụ. Không cần spy SUT trong ví dụ; hãy kiểm thử SUT thật với dependency được inject.

## 13. Khi nào verification làm test dễ vỡ?

Một test thành công có thể viết hàng chục lệnh:

```java
verify(inventory).reserve(...);
verify(payment).charge(...);
verify(notifications).sendReceipt(...);
// verify logger, metric, formatter, mapper, helper,
// và verifyNoMoreInteractions(...) trên tất cả...
```

Nhưng giả sử SUT thay helper tính tiền hoặc thêm một metric mà đầu ra và hiệu ứng vẫn đúng. Những verification nội bộ có thể làm test thất bại vô ích.

Chọn **ranh giới nghiệp vụ** để kiểm tra:

| Hành vi | Nên assert/verify? | Lý do |
| --- | --- | --- |
| Tổng tiền trả về | Assert bằng JUnit. | Đầu ra công khai, ổn định. |
| Mã giao dịch trả về | Assert bằng JUnit. | Dữ liệu quan trọng với caller. |
| Request gửi cổng thanh toán | Verify hoặc captor khi thật sự cần. | Hiệu ứng có ý nghĩa tài chính. |
| Không gửi biên nhận nếu charge thất bại | `verifyNoInteractions` cổng thông báo. | Bảo vệ điều kiện lỗi. |
| Formatter nội bộ gọi đúng một lần | Thường không cần. | Chi tiết triển khai. |
| Logger ghi một thông điệp debug | Thường không cần. | Không phải hợp đồng checkout. |
| Thứ tự **giữ hàng → thu tiền → gửi receipt** | `InOrder` nếu đó là ràng buộc nghiệp vụ. | Cần bảo đảm trình tự hiệu ứng. |

**Không dùng `InOrder` chỉ vì đã có ba mock.** Nếu thứ tự là hợp đồng quan trọng, hãy xác minh các mốc cần thiết; nếu không, các verification độc lập thường ít giòn hơn.

## 14. Tách nhiều kịch bản bằng test có mục tiêu rõ

Một test “tất cả trong một” vừa kiểm tra invalid input, vừa hết hàng, vừa charge failure và success thường khó bảo trì vì mỗi nhánh cần stub khác nhau. Tách:

```text
checkout_success()
  → assertAll(receipt)
  → verify charge + notification

checkout_invalid_quantity()
  → assertThrowsExactly(validation)
  → verifyNoInteractions(all dependencies)

checkout_out_of_stock()
  → assertThrows(out of stock)
  → verify inventory
  → verifyNoInteractions(payment, notification)

checkout_payment_rejected()
  → assertThrows(payment rejected)
  → assertAll(error code + message)
  → verify charge attempted
  → verifyNoInteractions(notification)
```

Mỗi test bảo vệ **một nhánh nghiệp vụ rõ**, nhờ vậy khi thất bại có thể xác định nguyên nhân từ tên test, assertion hay verification cụ thể.

### Có cần test mọi ngoại lệ có thể phát sinh không?

Không nhất thiết. Hãy chọn **failure mode thuộc hợp đồng**: validation, hết hàng, cổng thanh toán từ chối, hoặc hiệu ứng bị cấm. Không viết một test cho từng exception ngẫu nhiên mà implementation có thể ném như `NullPointerException` hoặc `ArrayIndexOutOfBoundsException`, trừ khi hệ thống có chính sách xử lý chúng rõ ràng.

## 15. Khi kiểm thử bất đồng bộ

Với SUT bất đồng bộ, cần chờ hoàn thành trước khi assert hoặc verify. Ví dụ giả định một API:

```java
CompletableFuture<Receipt> future =
        asyncCheckout.checkout(validRequest());

// Chờ giao thức hoàn thành để kết quả và invocation ổn định.
Receipt result = future.join();

assertAll("receipt",
        () -> assertEquals("ORD-21", result.orderId()),
        () -> assertEquals(new BigDecimal("250.00"), result.total())
);

verify(payment).charge(any(ChargeRequest.class));
```

Đây là **khung minh họa khác** với `CheckoutService` đồng bộ ở mục 6; `asyncCheckout` giả định một SUT có method trả `CompletableFuture<Receipt>`.

Nếu future hoàn thành ngoại lệ:

```java
CompletionException wrapped = assertThrows(
        CompletionException.class,
        () -> future.join()
);

assertInstanceOf(PaymentRejectedException.class, wrapped.getCause());
verifyNoInteractions(notifications);
```

Cần import `java.util.concurrent.CompletionException` và `Assertions.assertInstanceOf`. Đây là trường hợp `join()` bọc ngoại lệ thành `CompletionException`; hợp đồng API bất đồng bộ cụ thể có thể khác.

**Thận trọng:** `future.join()` chỉ bảo đảm future đã hoàn thành; nếu SUT chủ động khởi chạy thêm hiệu ứng “fire-and-forget” không nằm trong future, việc verify ngay vẫn có thể tạo race. Thiết kế API cần có tín hiệu hoàn thành cho những hiệu ứng thuộc hợp đồng. `Thread.sleep(...)` không phải cách đồng bộ hóa đáng tin cậy.

## 16. Các lỗi phổ biến và hướng sửa

| Lỗi hoặc anti-pattern | Vấn đề | Hướng tốt hơn |
| --- | --- | --- |
| `assertThrows(RuntimeException.class, ...)` quá rộng. | Lỗi code không liên quan cũng có thể làm test qua. | Bắt đúng exception nghiệp vụ. |
| Lambda `assertThrows` chứa nhiều bước kiểm tra. | Không rõ bước nào ném lỗi. | Chỉ bao quanh thao tác được kỳ vọng ném. |
| `assertAll` chứa cả Arrange/Act/Verify phụ thuộc lẫn nhau. | Lỗi khó đọc, thứ tự phụ thuộc mơ hồ. | Group assertion trên cùng kết quả sau Act. |
| Chỉ verify `payment.charge(any())`. | Không biết request có đúng amount hay không. | Captor, `eq` hoặc `argThat` đúng hợp đồng. |
| Chỉ assert exception trên input sai. | Có thể đã gọi cổng ngoài trước khi ném. | Kết hợp `verifyNoInteractions`. |
| Gọi `verifyNoInteractions(inventory)` trong nhánh hết hàng. | Inventory được phép và cần được hỏi. | Verify inventory; cấm payment/notification. |
| Đặt mọi stub vào `@BeforeEach`. | Stub thừa, strictness báo lỗi. | Stub theo từng test. |
| Dùng `verifyNoMoreInteractions` sau mọi test. | Khóa cả lời gọi không quan trọng. | Verify các hiệu ứng thuộc hợp đồng. |
| Dùng captor trước khi SUT chạy. | Không có invocation hợp lệ để capture. | Act → verify/capture → assert. |
| Spy SUT rồi stub chính phương thức cần kiểm thử. | Không kiểm tra logic thật. | SUT thật, mock các cổng. |
| Coi `assertAll` là rollback hoặc kiểm tra nguyên tử. | Nó chỉ tổng hợp failure. | Thiết kế trạng thái/transaction ở SUT, test riêng. |
| Không chờ asynchronous completion. | Verification chạy trước hiệu ứng. | Chờ kết quả/hoàn tất có xác định. |

### Một trường hợp dễ bỏ sót: exception của mock không được SUT xử lý

Nếu test khai báo:

```java
when(payment.charge(any(ChargeRequest.class)))
        .thenThrow(new PaymentRejectedException(
                "CARD_DECLINED", "card declined"));
```

thì Mockito chỉ **mô phỏng lỗi từ dependency**. Việc SUT có xử lý lỗi, đổi mã lỗi, rollback hoặc truyền ngoại lệ ra ngoài hay không **phải được kiểm tra qua code SUT thật**. Đừng kết luận “SUT xử lý đúng” chỉ vì `thenThrow` hoạt động. Trong ví dụ mục 6, SUT truyền `PaymentRejectedException` ra caller; test ghi nhận đúng hành vi đó và xác nhận không gửi receipt. Một chính sách retry/compensation khác cần code và test riêng.

## 17. Checklist áp dụng vào một unit test mới

1. **Xác định hợp đồng:** với input đang xét, đầu ra hay ngoại lệ nào đúng? Hiệu ứng nào được phép?
2. **Dùng SUT thật**, thay đúng cổng phụ thuộc bằng mock, stub hoặc fake.
3. **Arrange tối thiểu:** chỉ stub những lời gọi nhánh này thực sự sử dụng.
4. **Act đúng một hành vi công khai:** với failure dùng `assertThrows` hoặc `assertThrowsExactly`.
5. **Assert lỗi có cấu trúc** (mã/chi tiết có ý nghĩa) và không phụ thuộc quá mức vào message.
6. **Với kết quả có nhiều field quan trọng**, dùng `assertAll` để tổng hợp lỗi và giúp chẩn đoán.
7. **Verify những hiệu ứng bắt buộc**: thanh toán, gửi email, ghi sự kiện hoặc giữ hàng.
8. **Dùng `verifyNoInteractions` cho những cổng hoàn toàn bị cấm**, không cấm cả những cổng hợp lệ.
9. **Nếu chỉ một method bị cấm**, cân nhắc `never()` với matcher đúng mức.
10. **Dùng `ArgumentCaptor` khi SUT tạo request cần kiểm tra**, rồi assert các field; không capture thay cho assertion.
11. **Không khóa helper/logging nội bộ** bằng verification khi chúng không thuộc hợp đồng.
12. **Đọc và sửa lỗi strict stubbing**, không vội bật `lenient()` cho toàn suite.
13. **Giữ fixture độc lập theo test** và chờ tác vụ async theo giao thức xác định.
14. **Kiểm tra test thực sự bắt được lỗi**, ví dụ đổi tạm amount, bỏ gửi receipt hoặc tạo side effect trước validation để thấy assertion/verification phù hợp thất bại (kỹ thuật mutation testing khi có quy trình cho phép).

## 18. Tự kiểm tra

**1. `assertThrows` có trả lại ngoại lệ cho test kiểm tra thông tin không?**  
Có. Nó trả về đối tượng ngoại lệ được ném và khớp loại kỳ vọng. Sau đó có thể dùng `assertEquals` hoặc `assertAll` để kiểm tra mã lỗi, message, cause theo hợp đồng.

**2. `assertThrows(IllegalArgumentException.class, ...)` khác `assertThrowsExactly(...)` như thế nào?**  
`assertThrows` chấp nhận subtype của class kỳ vọng; `assertThrowsExactly` yêu cầu đúng loại chính xác.

**3. Vì sao nên giữ một lời gọi SUT trong lambda của `assertThrows`?**  
Để biết chắc ngoại lệ xuất phát từ thao tác đang được kiểm tra, không phải từ assertion hoặc verification đặt chung trong lambda.

**4. `assertAll` có khiến các thao tác sản phẩm chạy như một transaction không?**  
Không. Nó nhóm các assertion JUnit và tổng hợp nhiều failure, không rollback side effect hay bảo đảm tính nguyên tử.

**5. Sau khi test bắt được `OutOfStockException`, có cần verify payment không xảy ra không?**  
Nếu hợp đồng cấm thu tiền khi hết hàng, có. Dùng `verifyNoInteractions(payment)`; còn kho vẫn đã được hỏi nên không cấm mọi tương tác với inventory.

**6. Nhánh input sai không được đụng đến bất kỳ cổng ngoài nào. Dùng kiểm tra nào?**  
`assertThrows` hoặc `assertThrowsExactly` cho lỗi validation, rồi `verifyNoInteractions(inventory, payment, notifications)`.

**7. `verify(payment).charge(any(ChargeRequest.class))` có chứng minh amount đúng không?**  
Không. Nó chỉ khẳng định một request có kiểu phù hợp được gửi. Dùng request expected cụ thể, `argThat` hoặc `ArgumentCaptor` kèm assertion.

**8. Có nhất thiết đặt `verify(...)` bên trong `assertAll(...)` không?**  
Không. Thường dễ đọc hơn khi nhóm các assertion về cùng một kết quả, rồi verify tương tác riêng bên dưới. Chỉ nhóm verification nếu các kiểm tra thật sự độc lập và việc tổng hợp lỗi mang lại lợi ích.

**9. Vì sao không stub payment trong test validation?**  
Vì nhánh validation phải dừng trước payment; stub payment sẽ không dùng và có thể gây cảnh báo strict stubbing. Arrange nên phù hợp với nhánh đang test.

**10. Nếu SUT trả đúng `Receipt` nhưng không gọi `payment.charge(...)`, test chỉ assert receipt có đủ không?**  
Không, nếu yêu cầu là thực sự yêu cầu thu tiền. Cần verify cổng thanh toán như một hiệu ứng nghiệp vụ riêng.

**11. Nếu `PaymentRejectedException` đã được ném, có thể kết luận kho đã được hoàn lại không?**  
Không. Ngoại lệ chỉ cho biết lỗi thanh toán; trạng thái kho hay hành vi compensation phải được triển khai và kiểm tra riêng.

**12. Trong async API, `CompletableFuture.join()` ném loại nào khi tác vụ thất bại?**  
Thông thường là `CompletionException` bọc nguyên nhân gốc (trừ những trường hợp đặc biệt như cancellation). Test nên kiểm tra loại bao ngoài và cause theo hợp đồng, đồng thời đợi completion trước khi verify.

**13. `verifyNoInteractions` và `never()` có tương đương không?**  
Không. `verifyNoInteractions` cấm tất cả invocation trên mock được chỉ định, còn `never()` chỉ cấm invocation khớp một method/đối số cụ thể.

**14. Nguyên tắc quan trọng nhất khi phối hợp JUnit và Mockito là gì?**  
**Assert hành vi quan sát được của SUT trước, verify các hiệu ứng quan trọng sau.** Với nhánh lỗi, kết hợp ngoại lệ đúng loại với việc cấm những tác dụng phụ không được phép; với nhánh thành công, dùng `assertAll` cho các field liên quan và captor khi cần xem request thực tế.

**Kết luận:** `assertThrows` xác nhận **đường lỗi**, `assertAll` giúp kiểm tra **nhiều thuộc tính của cùng một kết quả hoặc ngoại lệ**, còn Mockito `verify`/`verifyNoInteractions` kiểm tra **hiệu ứng tại ranh giới phụ thuộc**. Khi dùng đúng thứ tự **Arrange → Act → Assert → Verify**, stub riêng theo nhánh, tránh matcher quá rộng và không khóa mọi tương tác nội bộ, unit test Java sẽ vừa bắt được lỗi nghiệp vụ vừa ít dễ vỡ khi refactor.
