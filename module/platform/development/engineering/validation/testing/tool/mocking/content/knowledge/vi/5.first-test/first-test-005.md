# Kiểm tra kết quả bằng assertion trước khi kiểm chứng tương tác

> **Bài kiểm thử đầu tiên — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Khi dùng Mockito để cô lập phụ thuộc trong unit test Java, người mới thường muốn bắt đầu với `verify(...)`: “Phương thức này có được gọi không?”. Câu hỏi quan trọng hơn là **“Kết quả quan sát được có đúng yêu cầu nghiệp vụ không?”**. Bài này hướng dẫn viết assertion bằng JUnit 5 trước, dùng stubbing để điều khiển dữ liệu đầu vào, rồi bổ sung verification chỉ khi tương tác với một phụ thuộc là phần cần bảo đảm của hành vi. Cách làm này cũng giúp phân biệt vai trò mock, stub, fake, spy và hạn chế test dễ vỡ khi refactor.

## 1. Hai câu hỏi của một unit test

Giả sử một dịch vụ tính tổng tiền, trả về biên nhận và gọi cổng thanh toán. Có hai điều ta có thể quan sát:

1. **Kết quả hoặc trạng thái:** biên nhận có đúng đơn hàng, số tiền, trạng thái không? Đối tượng/lưu trữ do người dùng quan sát có thay đổi đúng không?
2. **Tương tác có ý nghĩa:** cổng thanh toán có được yêu cầu thu đúng số tiền, và có bị gọi khi đơn hàng không hợp lệ không?

Hai câu hỏi này thường cần hai công cụ khác nhau:

| Công cụ | Nó khẳng định điều gì? | Ví dụ |
| --- | --- | --- |
| **Assertion** (`assertEquals`, `assertTrue`, `assertThrows`...) | Giá trị trả về, trạng thái hoặc lỗi có đúng kỳ vọng. | Tổng tiền trong biên nhận là `250.00`. |
| **Stubbing** (`when(...).thenReturn(...)`) | Khi SUT gọi phụ thuộc theo điều kiện, phản hồi đã được chuẩn bị. | Danh mục giá trả `125.00` cho mã `BOOK`. |
| **Verification** (`verify(...)`) | Có một tương tác với mock theo kỳ vọng. | Gọi `gateway.charge(...)` một lần với số tiền cần thu. |
| **Argument matcher** (`eq`, `any`, `argThat`) | Xác định tham số nào khớp trong stubbing/verification. | `eq("ORD-17")` khớp mã đơn được chờ đợi. |
| **`ArgumentCaptor`** | Lấy tham số đã gửi tới mock để kiểm tra các thuộc tính cụ thể. | Thu lại yêu cầu thanh toán và assert tổng tiền. |

**Nguyên tắc ưu tiên:** viết yêu cầu dưới dạng **đầu vào → hành vi quan sát được**. Nếu giá trị trả về hoặc trạng thái đã đủ chứng minh yêu cầu, hãy bắt đầu bằng assertion. Chỉ thêm `verify` khi lời gọi qua một ranh giới bên ngoài **bản thân nó là một phần của yêu cầu**.

Điều này không có nghĩa verification luôn thừa. Với thanh toán, gửi email hoặc ghi sự kiện, lời gọi có thể chính là hiệu ứng nghiệp vụ: dù phương thức trả về đúng, hệ thống vẫn sai nếu không thực hiện hiệu ứng đó.

## 2. Bắt đầu từ Arrange – Act – Assert, chưa cần Mockito

Với logic thuần, đầu vào và kết quả có thể dự đoán được, nên dùng đối tượng thật và assert đầu ra. Ví dụ chính sách miễn phí vận chuyển từ `500.00` trở lên:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class ShippingPolicyTest {
    static final class ShippingPolicy {
        BigDecimal feeFor(BigDecimal subtotal) {
            if (subtotal.compareTo(new BigDecimal("500.00")) >= 0) {
                return BigDecimal.ZERO;
            }
            return new BigDecimal("30.00");
        }
    }

    @Test
    void mien_phi_van_chuyen_tu_500() {
        // Arrange: tạo SUT và đầu vào.
        ShippingPolicy sut = new ShippingPolicy();
        BigDecimal subtotal = new BigDecimal("500.00");

        // Act: gọi hành vi cần kiểm thử.
        BigDecimal fee = sut.feeFor(subtotal);

        // Assert: kiểm tra kết quả nghiệp vụ.
        assertEquals(BigDecimal.ZERO, fee);
    }

    @Test
    void tinh_phi_khi_duoi_nguong() {
        ShippingPolicy sut = new ShippingPolicy();

        assertEquals(new BigDecimal("30.00"),
                sut.feeFor(new BigDecimal("499.99")));
    }
}
```

Hai test bao phủ hai phía của ranh giới. Không cần tạo mock, không cần spy, cũng không cần `verify(sut).feeFor(...)`. Điều cần chứng minh là **kết quả phí vận chuyển**, không phải việc gọi một helper hay đi vào một nhánh nội bộ cụ thể.

### Đọc một assertion cho đúng

Trong JUnit 5, `assertEquals(expected, actual)` đặt **giá trị kỳ vọng trước, giá trị thực tế sau**. Khi assertion thất bại, thông báo sẽ giúp so sánh hai giá trị. Nên lưu một biến có tên rõ ràng cho kết quả nếu nó khiến test dễ đọc:

```java
BigDecimal expectedFee = new BigDecimal("30.00");
BigDecimal actualFee = sut.feeFor(new BigDecimal("499.99"));

assertEquals(expectedFee, actualFee);
```

Không nên viết `assertTrue(actualFee.equals(expectedFee))` khi `assertEquals` có thể diễn đạt ý định rõ và báo lỗi tốt hơn.

Với `BigDecimal`, `assertEquals` so sánh cả **giá trị và scale** (`250.0` khác `250.00` theo `equals`). Nếu nghiệp vụ quy định số chữ số thập phân, đó có thể là hành vi cần kiểm tra. Nếu chỉ yêu cầu bằng nhau về số học, có thể kiểm tra `compareTo(...) == 0` kèm thông điệp rõ ràng; đừng để chi tiết scale vô tình làm test thất bại.

## 3. Khi có phụ thuộc, stub để tạo dữ liệu kiểm thử

Một `CheckoutService` cần nguồn giá và cổng thanh toán:

```mermaid
flowchart LR
    T[Test JUnit] -->|dữ liệu test| S[CheckoutService - SUT]
    S -->|tra giá| C[PriceCatalog]
    S -->|yêu cầu thu tiền| P[PaymentGateway]
    S -->|trả kết quả| R[Receipt]
    T -->|assert dữ liệu| R
    T -->|verify nếu cần| P
```

Trong unit test, ta có thể thay `PriceCatalog` bằng một mock đóng **vai trò stub**: nó trả giá đã định sẵn. Đồng thời, ta có thể thay `PaymentGateway` bằng mock để ngăn việc thu tiền thật. **Đối tượng đang được kiểm tra (`CheckoutService`) phải là đối tượng thật** để logic nghiệp vụ vẫn được thực thi.

Một test double không phải lúc nào cũng là “mock” theo nghĩa kiểm tra tương tác. Trong cách phân loại thường dùng:

| Test double | Vai trò trong bài test | Ví dụ |
| --- | --- | --- |
| **Dummy** | Chỉ lấp tham số, hành vi không được sử dụng. | Thông tin ngữ cảnh mà nhánh test không đọc tới. |
| **Stub** | Cung cấp dữ liệu phản hồi được quy định trước. | `PriceCatalog` trả giá cho `BOOK`. |
| **Fake** | Có triển khai đơn giản nhưng dùng được, thường lưu trong bộ nhớ. | `InMemoryOrderRepository` với `Map`. |
| **Mock** | Ghi nhận để có thể kiểm tra tương tác quan trọng. | Kiểm tra cổng thanh toán được gọi đúng một lần. |
| **Spy** | Dùng một phần hành vi thật và có thể theo dõi/stub lời gọi. | Theo dõi đối tượng legacy trong tình huống đặc biệt. |

Mockito `mock(...)` tạo đối tượng có thể vừa được stub vừa được verify. Chỉ vì test gọi `mock(PriceCatalog.class)` không có nghĩa test cần `verify(catalog).priceOf(...)`: nếu mục tiêu chỉ là cấp giá đầu vào thì nó đang đảm nhiệm vai trò stub.

## 4. Ví dụ hoàn chỉnh: assert biên nhận trước, verify thanh toán sau

Ví dụ dùng **JUnit Jupiter (JUnit 5)** và **Mockito**. Toàn bộ các kiểu ứng dụng được khai báo trong cùng lớp test để người học thấy rõ phần nào là SUT, phần nào là phụ thuộc:

```java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;
import org.junit.jupiter.api.Test;

class CheckoutServiceTest {

    interface PriceCatalog {
        BigDecimal priceOf(String sku);
    }

    interface PaymentGateway {
        void charge(String orderId, BigDecimal amount);
    }

    static final class Receipt {
        private final String orderId;
        private final BigDecimal total;

        Receipt(String orderId, BigDecimal total) {
            this.orderId = orderId;
            this.total = total;
        }

        String orderId() { return orderId; }
        BigDecimal total() { return total; }
    }

    static class CheckoutService {
        private final PriceCatalog catalog;
        private final PaymentGateway gateway;

        CheckoutService(PriceCatalog catalog, PaymentGateway gateway) {
            this.catalog = catalog;
            this.gateway = gateway;
        }

        Receipt checkout(String orderId, String sku, int quantity) {
            if (quantity <= 0) {
                throw new IllegalArgumentException("quantity must be positive");
            }

            BigDecimal unitPrice = catalog.priceOf(sku);
            BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(quantity));

            gateway.charge(orderId, total);
            return new Receipt(orderId, total);
        }
    }

    @Test
    void tra_bien_nhan_dung_va_yeu_cau_thu_dung_tien() {
        // Arrange: stub giá, cô lập cổng thanh toán.
        PriceCatalog catalog = mock(PriceCatalog.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        when(catalog.priceOf("BOOK"))
                .thenReturn(new BigDecimal("125.00"));
        CheckoutService sut = new CheckoutService(catalog, gateway);

        // Act: gọi phương thức công khai của SUT.
        Receipt actual = sut.checkout("ORD-17", "BOOK", 2);

        // Assert trước: khẳng định hợp đồng kết quả.
        assertAll(
                () -> assertEquals("ORD-17", actual.orderId()),
                () -> assertEquals(new BigDecimal("250.00"), actual.total())
        );

        // Verify sau: thanh toán là hiệu ứng nghiệp vụ cần được thực hiện.
        verify(gateway).charge("ORD-17", new BigDecimal("250.00"));
    }

    @Test
    void so_luong_khong_hop_le_thi_bao_loi_va_khong_thanh_toan() {
        PriceCatalog catalog = mock(PriceCatalog.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        CheckoutService sut = new CheckoutService(catalog, gateway);

        // Assert lỗi là kết quả mong đợi của nhánh không hợp lệ.
        assertThrows(IllegalArgumentException.class,
                () -> sut.checkout("ORD-18", "BOOK", 0));

        // Quy tắc nghiệp vụ: không được liên lạc cổng thanh toán.
        verifyNoInteractions(gateway);
    }
}
```

Các phần đóng vai trò khác nhau:

1. `when(catalog.priceOf("BOOK")).thenReturn(...)` là **stubbing**. Nó thiết lập đầu vào, không khẳng định SUT đã gọi `priceOf`.
2. `Receipt actual = sut.checkout(...)` là **Act**. `sut` là lớp thật, vì ta muốn chính logic nhân đơn giá với số lượng chạy.
3. `assertAll(...)` chứa **assertion** trên biên nhận. Nếu phép nhân bị sửa sai, test phát hiện qua `total`.
4. `verify(gateway).charge(...)` là **verification trên ranh giới thanh toán**. Nó đảm bảo code thật đã yêu cầu thu đúng đơn, đúng số tiền.
5. `assertThrows(...)` trước hết kiểm tra kết quả nhánh lỗi. Sau đó `verifyNoInteractions(gateway)` bảo đảm **không có hành động thanh toán** khi đầu vào không hợp lệ.

Tính chất quan trọng: `verify(gateway).charge(...)` mặc định mong đợi lời gọi khớp **đúng một lần**. Với cổng thanh toán, số lần gọi là yêu cầu đáng kiểm tra vì thu hai lần là sai nghiệp vụ. Không cần viết `times(1)` nếu một lần đã là mặc định.

### Vì sao assertion cần được viết trước verification?

Nếu chỉ kiểm tra `verify(gateway).charge(anyString(), any(BigDecimal.class))`, test có thể vẫn pass khi dịch vụ tạo biên nhận sai hoặc truyền sai số tiền. Nếu chỉ assert biên nhận, test có thể pass khi lập trình viên vô tình xóa dòng `gateway.charge(...)`. Kết hợp theo thứ tự **kết quả trước, hiệu ứng quan trọng sau** làm rõ cả hai điều kiện thành công.

Thứ tự này là một **quy ước tư duy và cách trình bày test**, không phải quy định bắt buộc của framework. Khi assertion thất bại, các dòng `verify` phía sau thường chưa chạy; đó là tín hiệu cần sửa kết quả trước. Nếu nhiều lỗi độc lập cần được báo cùng lúc, có thể cân nhắc `assertAll` và tách các hành vi thành những test tập trung khác nhau.

## 5. Phân biệt hợp đồng nghiệp vụ với chi tiết triển khai

Giả sử code đang có đoạn:

```java
BigDecimal unitPrice = catalog.priceOf(sku);
BigDecimal total = unitPrice.multiply(BigDecimal.valueOf(quantity));
gateway.charge(orderId, total);
```

Một bài test dễ vỡ có thể cố xác nhận mọi thao tác nội bộ:

```java
// Cách kiểm chứng quá chi tiết, thường không cần thiết:
verify(catalog).priceOf("BOOK");
verify(gateway).charge("ORD-17", new BigDecimal("250.00"));
```

Nếu sau này `CheckoutService` nhận bảng giá đã được cache hoặc dùng chính sách giá khác nhưng vẫn trả biên nhận đúng và thanh toán đúng, assertion kết quả vẫn phù hợp. Kiểm tra `catalog.priceOf(...)` có thể làm test thất bại chỉ vì thuật toán đổi cách lấy giá. Trong khi đó, việc yêu cầu thanh toán **đúng một lần** vẫn là hợp đồng có ý nghĩa.

Hãy tự hỏi trước mỗi `verify`:

- Nếu lời gọi này biến mất mà kết quả và mọi hiệu ứng yêu cầu vẫn đúng, test có nên thất bại không?
- Có cần ràng buộc số lần/thứ tự gọi vì nghiệp vụ, hay chỉ vì hôm nay code đang gọi như vậy?
- Có thể thay `verify` bằng assertion trên một kết quả hoặc trạng thái gần người dùng hơn không?

| Tình huống | Ưu tiên | Khi nào nên verify? |
| --- | --- | --- |
| Hàm tính tổng, tính thuế, chuyển đổi dữ liệu | Assert giá trị trả về. | Thường không cần. |
| Dịch vụ tạo biên nhận và yêu cầu thanh toán | Assert biên nhận. | Verify lời gọi thanh toán; tránh thu sai hoặc thu hai lần. |
| Dịch vụ sửa hồ sơ trong repository fake | Assert trạng thái cuối trong fake. | Chỉ khi việc gọi một API cụ thể là yêu cầu hợp đồng. |
| Gửi email/đẩy sự kiện không có kết quả trả về hữu ích | Assert dữ liệu truyền ra hoặc kiểm tra effect qua fake. | Verify `send`/`publish` với nội dung quan trọng. |
| Validate input và từ chối thanh toán | `assertThrows` hoặc assert kết quả lỗi. | Verify không gọi cổng thanh toán nếu đó là điều kiện an toàn nghiệp vụ. |

`verifyNoMoreInteractions(...)` và `InOrder` đôi khi hữu ích, nhưng dùng chúng cho mọi mock sẽ ràng buộc test vào các bước trung gian. Chỉ kiểm tra **không còn tương tác** hoặc **thứ tự tương tác** khi đây là yêu cầu thật sự; ví dụ không gửi email trước khi thanh toán thành công.

## 6. Matcher và ArgumentCaptor: kiểm tra nội dung thay vì chỉ biết “đã gọi”

Không phải mọi `verify` đều đảm bảo dữ liệu đúng. Lời gọi dưới đây chỉ nói gateway được gọi với **một chuỗi không `null` và một `BigDecimal` không `null`**:

```java
verify(gateway).charge(anyString(), any(BigDecimal.class));
```

Nó không chứng minh đã thu đúng đơn hàng hay số tiền. Khi đối số chính là một phần của hợp đồng nghiệp vụ, dùng giá trị cụ thể hoặc matcher phù hợp:

```java
verify(gateway).charge(
        eq("ORD-17"),
        eq(new BigDecimal("250.00"))
);
```

`eq(...)`, `anyString()` và `any(...)` là **argument matcher** của Mockito, được import từ `org.mockito.ArgumentMatchers`. Với một lời gọi có nhiều tham số, nếu một tham số dùng matcher thì **mọi tham số trong cùng lời gọi phải dùng matcher**: `charge(eq("ORD-17"), any(BigDecimal.class))` hợp lệ; `charge("ORD-17", any(BigDecimal.class))` không hợp lệ.

Nếu SUT tự tạo một đối tượng yêu cầu có nhiều trường, `ArgumentCaptor` cho phép đọc đối tượng sau khi verify. Ví dụ phương thức cổng thanh toán được thiết kế là `charge(PaymentRequest request)`:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(gateway).charge(captor.capture());

PaymentRequest sentRequest = captor.getValue();
assertEquals("ORD-17", sentRequest.orderId());
assertEquals(new BigDecimal("250.00"), sentRequest.amount());
```

Đây là **biến thể API một tham số** khác với `PaymentGateway` trong ví dụ hoàn chỉnh; `PaymentRequest` là kiểu do ứng dụng định nghĩa. Cần import `org.mockito.ArgumentCaptor`. Không cần tạo captor cho mọi dữ liệu đơn giản: với hai tham số trong ví dụ chính, `verify(gateway).charge("ORD-17", expectedTotal)` đã đủ rõ.

Nên dùng captor chủ yếu ở **giai đoạn xác minh**. Dùng captor trong stubbing có thể khiến test khó đọc và khó chẩn đoán khi SUT không gọi tới stub; với dữ liệu trả về, hãy chuẩn bị bằng `when(...).thenReturn(...)` rồi assert kết quả sau khi Act.

## 7. Assertion cho lỗi, kết quả nhiều trường và trạng thái

JUnit 5 có nhiều assertion; chọn theo điều thực sự muốn chứng minh:

| Assertion | Câu hỏi nó trả lời | Lưu ý |
| --- | --- | --- |
| `assertEquals(expected, actual)` | Giá trị có đúng không? | Ưu tiên cho dữ liệu và object có `equals` phù hợp. |
| `assertTrue(condition)` / `assertFalse(condition)` | Điều kiện boolean có đúng không? | Dùng khi không có kỳ vọng giá trị rõ hơn. |
| `assertNull(value)` / `assertNotNull(value)` | Có/không có dữ liệu? | Không thay thế việc kiểm tra nội dung dữ liệu. |
| `assertThrows(Type.class, executable)` | Lời gọi có ném lỗi thuộc kiểu mong đợi không? | Có thể lấy exception trả về để assert message/code nghiệp vụ. |
| `assertAll(...)` | Nhiều điều kiện độc lập của cùng một kết quả có đúng không? | Tổng hợp thất bại của các assertion được nhóm. |

Ví dụ kiểm tra lỗi có thông điệp nghiệp vụ, thay vì chỉ verify một lời gọi helper:

```java
IllegalArgumentException exception = assertThrows(
        IllegalArgumentException.class,
        () -> sut.checkout("ORD-18", "BOOK", -1)
);

assertEquals("quantity must be positive", exception.getMessage());
```

Thông điệp lỗi chỉ nên được khẳng định chính xác nếu đó là hợp đồng quan trọng; nếu chỉ là mô tả nội bộ có thể thay đổi, assert loại lỗi hoặc mã lỗi ổn định sẽ bền hơn.

Trạng thái cũng là kết quả có thể quan sát được. Ví dụ khi `OrderService` lưu đơn vào `InMemoryOrderRepository` (một **fake** có thể đọc dữ liệu), test có thể khẳng định repository chứa đơn đúng. Cách này gần với kết quả nghiệp vụ hơn việc verify mọi lời gọi `save` và `findById` của thuật toán lưu trữ. Ngược lại, với cổng thanh toán thật có tác dụng phụ bên ngoài, mock và verify là cách cô lập an toàn trong unit test.

## 8. Ba lỗi phổ biến khi viết unit test Mockito đầu tiên

**Lỗi 1 — Test chỉ dùng verification:**

```java
// Biết đã gọi phụ thuộc, nhưng không kiểm tra kết quả trả về.
sut.checkout("ORD-17", "BOOK", 2);
verify(catalog).priceOf("BOOK");
```

Test có thể pass khi phép tính tổng sai hoặc đối tượng trả về sai. Hãy lưu kết quả và assert các thuộc tính nghiệp vụ trước; chỉ giữ verification nếu tương tác phải được bảo đảm.

**Lỗi 2 — Mock cả SUT:**

```java
CheckoutService sut = mock(CheckoutService.class);
when(sut.checkout("ORD-17", "BOOK", 2))
        .thenReturn(new Receipt("ORD-17", new BigDecimal("250.00")));

assertEquals(new BigDecimal("250.00"),
        sut.checkout("ORD-17", "BOOK", 2).total());
```

Đoạn này chỉ kiểm tra Mockito trả lại dữ liệu mà test tự đặt, **không kiểm thử phép tính trong `CheckoutService`**. Hãy khởi tạo SUT thật và mock các cộng tác viên phù hợp của nó.

**Lỗi 3 — Stub và verify mọi thứ:**

```java
when(catalog.priceOf("BOOK")).thenReturn(new BigDecimal("125.00"));
// Tệ nếu thêm nhiều stub không dùng và verify từng helper của SUT.
```

Stubbing chỉ nên thiết lập các phản hồi cần cho kịch bản. Trong chế độ strict stubbing, Mockito có thể phát hiện stub không được dùng; đây thường là tín hiệu test đang có thiết lập thừa. Tránh `lenient()` đại trà để che những cảnh báo mà chưa hiểu nguyên nhân.

Ngoài ra, spy mặc định có thể gọi phương thức thật và phát sinh tác dụng phụ; đừng dùng `spy(sut)` chỉ để quan sát từng phương thức nội bộ. Nếu phụ thuộc khó cô lập, cân nhắc constructor injection hoặc một adapter với interface nhỏ.

## 9. Trình tự thực hành một kịch bản mới

Khi mở test mới, có thể làm theo trình tự sau:

1. **Viết tên test theo kết quả:** ví dụ `tra_bien_nhan_dung_va_yeu_cau_thu_dung_tien` thay vì `goi_priceOf_mot_lan`.
2. **Xác định input và expected output:** trường hợp tiêu chuẩn, biên, đầu vào không hợp lệ.
3. **Tạo SUT thật**, truyền mock/stub/fake chỉ cho phụ thuộc bên ngoài cần cô lập.
4. **Stub tối thiểu** để kịch bản chạy theo dữ liệu dự định.
5. **Act một lần** qua hành vi công khai của SUT khi có thể.
6. **Assert kết quả trước:** giá trị trả về, trạng thái hoặc exception; cân nhắc các trường quan trọng của DTO.
7. **Verify tương tác nghiệp vụ sau:** thanh toán, gửi thông báo, ghi sự kiện; khẳng định đúng số lần và dữ liệu khi cần.
8. **Đọc lại test bằng góc nhìn refactor:** nếu thay thuật toán nhưng giữ nguyên hợp đồng, test có tiếp tục pass không?

Không cần viết mọi test theo đúng thứ tự dòng tuyệt đối: test có thể dùng các helper hoặc fixture để gọn hơn. Điều quan trọng là mỗi assertion hoặc verification trả lời **một câu hỏi có ý nghĩa** về yêu cầu.

## 10. Bài tập tự kiểm tra

**1. Test một hàm tính giảm giá thuần túy nên dùng mock và verify không?**  
Thông thường không. Cấp đầu vào đại diện và dùng `assertEquals` trên giá sau giảm.

**2. `when(catalog.priceOf("BOOK")).thenReturn(...)` đã chứng minh `priceOf` được gọi chưa?**  
Chưa. Stubbing chỉ chuẩn bị phản hồi. Nếu thật sự cần chứng minh có tương tác, phải có verification; nhưng với bài toán tính tổng, assertion đầu ra thường có giá trị hơn.

**3. Biên nhận trả về có tổng đúng, nhưng dịch vụ không gọi `PaymentGateway`. Có cần test thất bại không?**  
Có, nếu yêu cầu nghiệp vụ quy định phải thực hiện thanh toán. Bổ sung `verify(gateway).charge(...)` với dữ liệu chính xác.

**4. Vì sao `verify(gateway).charge(anyString(), any(BigDecimal.class))` chưa đủ cho thanh toán?**  
Vì nó không bảo đảm đúng mã đơn và số tiền. Dùng đối số kỳ vọng, `eq(...)`, `argThat(...)` hoặc `ArgumentCaptor` khi cần đọc cấu trúc request.

**5. Refactor từ gọi `catalog.priceOf(...)` sang dùng cache, nhưng tổng tiền và thanh toán vẫn đúng. Test nên thế nào?**  
Test về hợp đồng kết quả và hiệu ứng nên tiếp tục pass. Nếu test thất bại chỉ vì một `verify(catalog).priceOf(...)` không cần thiết, hãy cân nhắc bỏ ràng buộc triển khai đó.

**6. Số lượng bằng 0: assert gì trước, verify gì sau?**  
`assertThrows(IllegalArgumentException.class, ...)` để chứng minh yêu cầu validate; tiếp theo kiểm tra không có lệnh thu tiền, ví dụ `verifyNoInteractions(gateway)` nếu gateway chỉ được dùng cho hiệu ứng đó.

**Ghi nhớ:** Mockito giúp cô lập phụ thuộc; JUnit assertion chứng minh kết quả. Hãy viết test quanh **giá trị trả về, trạng thái và lỗi** trước; sau đó dùng `verify` cho **tương tác ngoài biên có ý nghĩa nghiệp vụ**. Khi chỉ kiểm tra những điều phải đúng với người dùng hoặc hệ thống liên quan, test sẽ rõ mục đích và ít bị ảnh hưởng bởi thay đổi cách triển khai.
