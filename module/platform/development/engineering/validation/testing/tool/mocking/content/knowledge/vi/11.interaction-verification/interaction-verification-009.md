# Kiểm chứng hành vi có ý nghĩa thay vì mọi chi tiết triển khai

Trong chương **Kiểm chứng tương tác** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java. Sau khi biết `when(...).thenReturn(...)`, argument matcher, `verify` và `ArgumentCaptor`, câu hỏi quan trọng hơn là: **Tương tác nào thực sự đáng kiểm tra?**

Một bài test có thể xác minh mọi lời gọi giữa các lớp và vẫn bỏ lọt lỗi nghiệp vụ. Chẳng hạn, test kiểm tra rằng `PriceCalculator.calculate()` được gọi đúng một lần nhưng không kiểm tra số tiền bị thu có đúng hay không. Khi triển khai được refactor để tính giá theo cách khác, test thất bại mặc dù kết quả khách hàng nhận được vẫn đúng. Ngược lại, khi hệ thống thu sai tiền nhưng vẫn gọi `calculate()` một lần, test lại có thể xanh.

Mục tiêu của bài này là viết **kiểm thử tương tác vừa đủ**: bảo vệ hợp đồng nghiệp vụ ở ranh giới đối tượng, đặc biệt là tác dụng phụ quan trọng, đồng thời cho phép cải tiến cách triển khai bên trong mà không phải sửa hàng loạt test.

## 1. Phân biệt hành vi quan sát được và chi tiết triển khai

**SUT (System Under Test)** là đối tượng/hành vi thật đang được kiểm thử. **Collaborator** là đối tượng SUT dùng để thực hiện công việc, ví dụ bộ tính giá, repository, cổng thanh toán hay dịch vụ gửi thông báo. Test double có thể thay collaborator để test chạy ổn định, cô lập I/O và điều khiển các tình huống khó tạo trong môi trường thật.

Ở đây, **hành vi có ý nghĩa** là điều mà bên sử dụng SUT hoặc hệ thống liên quan có quyền kỳ vọng. Có thể quan sát qua:

- **Kết quả trả về:** mã giao dịch, tổng tiền, trạng thái xử lý.
- **Ngoại lệ hoặc trạng thái:** đơn hết hàng bị từ chối, tài khoản không được tạo khi dữ liệu không hợp lệ.
- **Tác dụng phụ tại ranh giới:** yêu cầu thu đúng số tiền, gửi biên lai sau thanh toán, không phát sự kiện thành công khi giao dịch thất bại.
- **Số lần hoặc thứ tự gọi thực sự thuộc hợp đồng:** không thu tiền trùng, chỉ phát sự kiện sau khi thanh toán thành công.

Trong khi đó, các chi tiết như “đã gọi helper A trước helper B”, “mapper chạy đúng hai lần”, “logger ghi đúng một dòng debug” thường chỉ phản ánh cách mã nguồn hiện được tổ chức.

| Câu hỏi test cần trả lời | Mức kiểm tra thường hợp lý | Ví dụ |
| --- | --- | --- |
| Giá trị được trả về đúng chưa? | Assertion trên kết quả thật | `assertEquals(expected, actual)` |
| Một tác dụng phụ quan trọng đã xảy ra đúng chưa? | `verify` với đối số có ý nghĩa | `verify(payment).charge("C-01", 300_000L)` |
| Một thao tác nguy hiểm có bị chặn không? | `never()` hoặc `verifyNoInteractions` | Hết hàng thì không thu tiền |
| Đối tượng dữ liệu gửi ra có nội dung đúng không? | So sánh giá trị hoặc `ArgumentCaptor` | Biên lai có đúng mã giao dịch |
| Thứ tự thao tác là cam kết nghiệp vụ? | `InOrder` khi thật sự cần | Thu tiền trước khi phát biên lai |
| Một helper nội bộ được gọi bao nhiêu lần? | Thường không cần verify | Thay đổi số lần gọi cache khi refactor |

### Vì sao gọi `verify` không tự làm test tốt hơn?

Mockito kiểm tra **lời gọi tới mock**, không tự kiểm tra ý nghĩa nghiệp vụ. Một lời gọi đúng tên phương thức vẫn có thể mang sai dữ liệu. Ngược lại, một phương thức bên trong có thể bị thay thế hoàn toàn mà kết quả và tác dụng phụ vẫn đúng. Vì vậy, trước mỗi `verify(...)` hãy hỏi: **Nếu tương tác này sai hoặc biến mất, hợp đồng của SUT có bị vi phạm không?**

## 2. Vẽ ranh giới của tình huống checkout

Giả sử chức năng thanh toán phải kiểm tra số lượng, tính tiền, kiểm tra tồn kho, gọi cổng thanh toán và phát biên lai. Sơ đồ sau phân biệt logic thật và những cổng I/O được cô lập:

```mermaid
flowchart LR
    T["JUnit test"] --> S["CheckoutService<br/>SUT thật"]
    S --> C["PriceCalculator<br/>logic thuần thật"]
    S --> I["StockGateway<br/>stub dữ liệu tồn kho"]
    S --> P["PaymentGateway<br/>stub phản hồi + verify khoản thu"]
    S --> R["ReceiptPublisher<br/>verify biên lai"]
    P -.-> A["Dịch vụ thu tiền thật"]
    I -.-> D[("Kho dữ liệu thật")]
    R -.-> E["Hệ thống sự kiện thật"]
```

Giữ `PriceCalculator` thật vì phép tính thuần, nhanh và xác định. Thay `StockGateway`, `PaymentGateway` và `ReceiptPublisher` bằng test double vì chúng đại diện cho các ranh giới bên ngoài. Trong test, không gọi mạng hoặc database thật.

### Mã Java của SUT

Ví dụ sử dụng Java 17. Các kiểu có thể đặt trong những file khác nhau cùng package; để thuận tiện học tập, chúng được trình bày cạnh nhau:

```java
interface StockGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String customerId, long amountVnd);
}

interface ReceiptPublisher {
    void publish(Receipt receipt);
}

record Receipt(String customerId, String transactionId, long amountVnd) {}
record CheckoutResult(String transactionId, long totalVnd) {}

final class OutOfStockException extends RuntimeException {
    OutOfStockException() {
        super("Out of stock");
    }
}

final class PriceCalculator {
    long total(int quantity, long unitPriceVnd) {
        return Math.multiplyExact((long) quantity, unitPriceVnd);
    }
}

final class CheckoutService {
    private final StockGateway stock;
    private final PaymentGateway payment;
    private final ReceiptPublisher receipts;
    private final PriceCalculator prices;

    CheckoutService(
            StockGateway stock,
            PaymentGateway payment,
            ReceiptPublisher receipts,
            PriceCalculator prices) {
        this.stock = stock;
        this.payment = payment;
        this.receipts = receipts;
        this.prices = prices;
    }

    CheckoutResult checkout(
            String customerId, String sku, int quantity, long unitPriceVnd) {
        if (customerId == null || customerId.isBlank()
                || sku == null || sku.isBlank()
                || quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        long totalVnd = prices.total(quantity, unitPriceVnd);
        if (!stock.hasStock(sku, quantity)) {
            throw new OutOfStockException();
        }

        String transactionId = payment.charge(customerId, totalVnd);
        receipts.publish(new Receipt(customerId, transactionId, totalVnd));
        return new CheckoutResult(transactionId, totalVnd);
    }
}
```

Trong ví dụ này, giả định giá bán đến từ nguồn đáng tin cậy và cổng thanh toán trả mã giao dịch khi thành công, ném ngoại lệ khi thất bại. Ứng dụng thật có thể cần kiểm soát idempotency, giao dịch, outbox và chính sách lỗi. Bài tập trung vào mức kiểm chứng tương tác phù hợp trong **unit test của `CheckoutService`**.

## 3. Kiểm thử thành công: khẳng định đầu ra và đúng tác dụng phụ

Giả sử dự án đã có JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. File `CheckoutServiceTest.java` dưới đây đặt cùng package với các kiểu sản xuất:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock StockGateway stock;
    @Mock PaymentGateway payment;
    @Mock ReceiptPublisher receipts;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // SUT và PriceCalculator thật, các cổng bên ngoài được mock.
        sut = new CheckoutService(
                stock, payment, receipts, new PriceCalculator());
    }

    @Test
    void chargesCorrectAmountAndPublishesReceipt() {
        // Arrange / Given: điều khiển phản hồi của collaborator.
        when(stock.hasStock("SKU-7", 2)).thenReturn(true);
        when(payment.charge("C-01", 300_000L)).thenReturn("TX-31");

        // Act / When: chạy logic thật của SUT.
        CheckoutResult result =
                sut.checkout("C-01", "SKU-7", 2, 150_000L);

        // Assert / Then: đầu ra và tác dụng phụ thuộc hợp đồng.
        assertEquals(new CheckoutResult("TX-31", 300_000L), result);
        verify(payment).charge("C-01", 300_000L);
        verify(receipts).publish(new Receipt("C-01", "TX-31", 300_000L));
    }

    @Test
    void outOfStockDoesNotChargeOrPublishReceipt() {
        // Arrange
        when(stock.hasStock("SKU-7", 2)).thenReturn(false);

        // Act + Assert: kết quả thất bại đúng loại.
        assertThrows(OutOfStockException.class,
                () -> sut.checkout("C-01", "SKU-7", 2, 150_000L));

        // Assert: cấm hai tác dụng phụ khi hết hàng.
        verifyNoInteractions(payment, receipts);
    }

    @Test
    void failedPaymentDoesNotPublishReceipt() {
        // Arrange
        when(stock.hasStock("SKU-7", 2)).thenReturn(true);
        when(payment.charge("C-01", 300_000L))
                .thenThrow(new IllegalStateException("Payment unavailable"));

        // Act + Assert
        assertThrows(IllegalStateException.class,
                () -> sut.checkout("C-01", "SKU-7", 2, 150_000L));

        // Không phát biên lai thành công khi cổng thu tiền báo lỗi.
        verifyNoInteractions(receipts);
    }

    @Test
    void invalidQuantityIsRejectedBeforeCallingGateways() {
        // Arrange: không stub gì vì validation phải dừng sớm.

        // Act + Assert
        assertThrows(IllegalArgumentException.class,
                () -> sut.checkout("C-01", "SKU-7", 0, 150_000L));
        verifyNoInteractions(stock, payment, receipts);
    }
}
```

**Điểm cần nhận ra:**

1. `when(...)` trong **Arrange** khiến các cổng bên ngoài phản hồi theo kịch bản; SUT vẫn thực hiện logic thật. Đối tượng Mockito `payment` đóng vai **stub** khi trả mã giao dịch và đóng vai **mock/test spy** khi được `verify`.
2. `assertEquals` kiểm tra dữ liệu trả về. `verify(payment).charge("C-01", 300_000L)` bảo vệ việc **thu đúng khách, đúng tiền**; `verify(receipts).publish(...)` bảo vệ nội dung biên lai. Vì `Receipt` là Java `record`, phép so sánh theo giá trị của các trường hoạt động với `verify`.
3. Ca **hết hàng** xác minh không được thu tiền hoặc phát biên lai. Đó là hành vi cấm có ý nghĩa; không cần đếm xem service đã hỏi tồn kho bao nhiêu lần.
4. Ca **thanh toán lỗi** chấp nhận việc `payment.charge(...)` đã được gọi và ném exception, nhưng cấm xuất biên lai. Không dùng `verifyNoInteractions(payment)` ở đây vì yêu cầu thu tiền đã thực sự được thử.
5. Ca **đầu vào không hợp lệ** không cần stubbing. `verifyNoInteractions(stock, payment, receipts)` chứng minh validation chặn các cổng bên ngoài ngay từ đầu.

Trong ca thành công, ta **không verify `PriceCalculator.total(...)`**. Phép tính thực được quan sát gián tiếp qua `CheckoutResult`, số tiền truyền tới cổng thanh toán và biên lai. Nếu tính giá sau này được tối ưu hoặc tách thành hàm con, các test trên vẫn nên xanh khi hành vi giữ nguyên.

## 4. Chọn cách `verify` theo yêu cầu nghiệp vụ

Mockito cho phép kiểm tra tương tác theo nhiều mức:

| API | Điều khẳng định | Khi nào có ý nghĩa |
| --- | --- | --- |
| `verify(mock).method(args)` | Lời gọi khớp đối số xảy ra **đúng một lần** (mặc định). | Một yêu cầu thu tiền hoặc gửi một biên lai trong một checkout thành công. |
| `verify(mock, times(n)).method(args)` | Có đúng `n` lời gọi khớp. | Nghiệp vụ yêu cầu một số lần xác định; không gọi trùng khi retry. |
| `verify(mock, never()).method(args)` | Không có lời gọi khớp **phương thức và đối số này**. | Có thể có tương tác đọc kho, nhưng không được gọi `reserve(...)` khi lỗi. |
| `verifyNoInteractions(mock)` | Mock chưa nhận **bất kỳ lời gọi** nào trong ca test. | Validation chặn trước khi gọi bất cứ gateway nào. |
| `verifyNoMoreInteractions(mock)` | Không còn lời gọi nào **chưa được verify** trên mock. | Chỉ khi toàn bộ phạm vi lời gọi là hợp đồng, thường cần cân nhắc kỹ. |
| `InOrder` | Xác minh các lời gọi liên quan xảy ra theo thứ tự đã nêu. | Chỉ phát biên lai sau khi yêu cầu thanh toán thành công. |
| `ArgumentCaptor` | Bắt đối số được SUT gửi cho collaborator để kiểm tra nội dung. | SUT tạo đối tượng sự kiện/biên lai với trường cần đối chiếu. |

`verify(...)` mặc định kiểm tra **đúng một lần cho một lời gọi khớp điều kiện**. Điều đó **không cấm** các lời gọi cùng phương thức nhưng mang đối số khác. Chẳng hạn, `verify(payment).charge("C-01", 300_000L)` có thể pass dù còn một lời gọi `charge("C-01", 100_000L)` khác. Nếu hợp đồng yêu cầu **không có khoản thu bổ sung**, cần thiết kế phép kiểm tra bao phủ mọi lời gọi thu tiền, đồng thời có thể kiểm tra đúng dữ liệu:

```java
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.times;

// Sau một checkout thành công, yêu cầu chỉ có một lần thu của C-01.
verify(payment, times(1)).charge(eq("C-01"), anyLong());

// Kiểm tra thêm số tiền chính xác (cùng một lời gọi được quan sát).
verify(payment).charge("C-01", 300_000L);
```

Đoạn trên là **lựa chọn thay thế** phần verify payment trong một test đã chạy SUT và có mock tương ứng; không phải chương trình độc lập. Nếu cần bảo đảm **không thu tiền nào khác**, kể cả khách hàng khác, phải kiểm tra toàn bộ tương tác của cổng hoặc sử dụng một spy/fake ghi lại mọi lần charge. Cần tránh suy diễn từ `times(1)` cho một bộ đối số sang “toàn hệ thống chỉ thu một lần”.

### `never()` khác `verifyNoInteractions(...)`

Giả sử `UserRepository` đã được gọi `existsByEmail(email)` để kiểm tra trùng. Nếu email đã tồn tại, yêu cầu nghiệp vụ là **không lưu**:

```java
// Có thể đã gọi existsByEmail; chỉ save bị cấm.
verify(repository, never()).save("an@example.test");
```

`verifyNoInteractions(repository)` sẽ sai nếu SUT đã hỏi `existsByEmail`. Chọn matcher đúng phạm vi: chỉ cấm thao tác bị cấm, không cấm cả những thao tác đọc đã được phép. Ngược lại, khi không được chạm tới bất kỳ gateway nào vì input sai, `verifyNoInteractions(...)` ngắn gọn và rõ nghĩa.

## 5. Kiểm tra dữ liệu được gửi đi bằng `ArgumentCaptor`

Khi đối tượng được SUT tạo mới và chứa nhiều trường, ta có thể bắt đối số truyền cho collaborator. Với ca checkout thành công, **thay** dòng `verify(receipts).publish(new Receipt(...))` bằng:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> captor =
        ArgumentCaptor.forClass(Receipt.class);
verify(receipts).publish(captor.capture());

Receipt published = captor.getValue();
assertEquals("C-01", published.customerId());
assertEquals("TX-31", published.transactionId());
assertEquals(300_000L, published.amountVnd());
```

Đoạn code là phần thân của một test đã có `receipts` và đã thực hiện `sut.checkout(...)`; import đặt ở đầu file test.

**Khi nào dùng captor?** Khi cần kiểm tra một vài trường có ý nghĩa hoặc quan hệ giữa nhiều dữ liệu mà `equals` không biểu đạt dễ dàng. Nếu biết chính xác toàn bộ `Receipt` và nó có `equals` theo giá trị, `verify(receipts).publish(new Receipt(...))` ngắn hơn. Không nên dùng `ArgumentCaptor` chỉ vì API này có sẵn.

`argThat(...)` cũng có thể dùng với điều kiện gọn, ví dụ kiểm tra `receipt.amountVnd() > 0`. Nhưng nếu cần đúng **300.000 VND**, dùng matcher quá rộng sẽ bỏ lọt lỗi. Hãy gắn điều kiện với hợp đồng thật:

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(receipts).publish(argThat(r ->
        r != null
        && "C-01".equals(r.customerId())
        && "TX-31".equals(r.transactionId())
        && r.amountVnd() == 300_000L));
```

Ví dụ này cũng là **cách thay thế** cho một dòng verify tương tác ở ca thành công.

## 6. Chỉ kiểm tra thứ tự khi thứ tự thuộc hợp đồng

`InOrder` có thể xác minh việc thu tiền được yêu cầu trước khi phát biên lai:

```java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

// Đặt sau khi đã gọi sut.checkout(...) thành công.
InOrder order = inOrder(payment, receipts);
order.verify(payment).charge("C-01", 300_000L);
order.verify(receipts).publish(new Receipt("C-01", "TX-31", 300_000L));
```

Tương tác “charge rồi publish” trong ví dụ có ý nghĩa nghiệp vụ vì phát biên lai thành công trước khi cổng thanh toán chấp nhận giao dịch là sai. `InOrder` chỉ kiểm tra **các lời gọi được nêu** theo thứ tự; nó không tự chứng minh không có lời gọi khác xen vào. Muốn có ràng buộc mạnh hơn cần hợp đồng rõ ràng và assertion tương ứng.

Ngược lại, ép thứ tự giữa việc chuẩn hóa chuỗi, tính giá và đọc cấu hình thường làm test phụ thuộc quá nhiều vào implementation. Một phép refactor có thể hợp lệ dù thứ tự helper thay đổi.

## 7. Vì sao kiểm chứng mọi tương tác gây ra test dễ vỡ?

Xét một test viết quá chi tiết:

```java
// Minh họa cách kiểm tra dễ vỡ — giả sử có các mock tương ứng.
verify(customerNormalizer).normalize(" C-01 ");
verify(priceCalculator, times(1)).total(2, 150_000L);
verify(stock, times(1)).hasStock("SKU-7", 2);
verify(payment, times(1)).charge("C-01", 300_000L);
verify(receipts, times(1)).publish(expectedReceipt);
verifyNoMoreInteractions(
        customerNormalizer, priceCalculator, stock, payment, receipts);
```

Đây là **mẫu phản ví dụ** cho một thiết kế khác, không phải đoạn chạy trực tiếp với `CheckoutService` đã định nghĩa (ở đó `PriceCalculator` chạy thật). Nó áp đặt rất nhiều thứ không nằm trong hợp đồng đối với người mua: bộ chuẩn hóa có phải được gọi hay không, bộ tính giá được gọi mấy lần, có được tối ưu bằng cache hoặc thay đổi cách tính không.

Một lần sửa code có thể thay:

- `priceCalculator.total(...)` bằng phép tính thuần tương đương nhưng test fail vì lời gọi biến mất.
- Việc tra tồn kho một lần bằng hai truy vấn cần thiết để giải quyết chính sách dự trữ mới nhưng test fail vì `times(1)`.
- Thứ tự các helper nội bộ trong khi số tiền và biên lai không đổi, làm các kiểm tra thứ tự thừa bị đỏ.

Trong khi đó, các test phần 3 chỉ bảo vệ **số tiền cần thu, thông tin biên lai, ngoại lệ và việc chặn tác dụng phụ khi lỗi**. Đó là các quy tắc vẫn cần đúng sau refactor.

### So sánh hai kiểu test

| Test bám vào implementation | Test bảo vệ hợp đồng |
| --- | --- |
| `verify(calculator).total(2, 150_000L)` | `assertEquals(300_000L, result.totalVnd())` |
| `verify(stock, times(1)).hasStock(...)` trong mọi ca | Khi hết hàng, `assertThrows` và `verifyNoInteractions(payment, receipts)` |
| `verify(logger).debug("checkout started")` | Kiểm tra kết quả và tác dụng phụ mà hệ thống bên ngoài sử dụng |
| `verifyNoMoreInteractions(...)` trên tất cả mock | Chỉ chặn các tương tác thực sự bị cấm |
| `verify(payment).charge(anyString(), anyLong())` | `verify(payment).charge("C-01", 300_000L)` |
| Mock cả bộ tính giá thuần | Dùng `PriceCalculator` thật và kiểm tra số tiền |

Điều này không có nghĩa là `verify` trên lời gọi tới repository hoặc service luôn sai. Ví dụ, nếu **hợp đồng nghiệp vụ** là “khi hoàn tất đăng ký phải lưu tài khoản một lần”, một phép verify lưu có thể hoàn toàn phù hợp. Vấn đề là xác minh sự kiện quan trọng **vì sao** xảy ra, thay vì dựng lại bản sao của source code dưới dạng kỳ vọng.

## 8. Khi nào nên dùng fake, stub, mock hay spy?

**Test double** là tên chung. Vai trò của đối tượng trong test mới quyết định nên gọi nó là gì:

| Loại | Phù hợp với mục tiêu nào? | Ví dụ |
| --- | --- | --- |
| **Stub** | Cho SUT nhận dữ liệu phản hồi xác định. | `when(stock.hasStock(...)).thenReturn(false)` |
| **Fake** | Dùng logic đơn giản, có trạng thái thật để quan sát kết quả. | Repository in-memory cho test nghiệp vụ đọc/ghi. |
| **Mock** | Xác minh tương tác thuộc hợp đồng. | `verify(payment).charge("C-01", 300_000L)` |
| **Test spy** | Ghi lại dữ liệu/các lời gọi để kiểm tra sau. | Bắt `Receipt` bằng `ArgumentCaptor`; một fake publisher lưu danh sách biên lai. |
| **Dummy** | Chỉ cần truyền đối tượng vào, ca test không sử dụng nó. | Một dependency không được gọi trong nhánh đang kiểm tra. |

Chính `@Mock PaymentGateway` có thể vừa **stub** phản hồi khi `charge(...)` trả mã giao dịch, vừa **mock/test spy** khi test xác minh khoản tiền phải thu. Tên class hay annotation không cố định vai trò.

Ngoài ra, **`Mockito.spy(realObject)`** là API tạo spy dựa trên đối tượng thật, mặc định có thể gọi phương thức thật. Nó không phải công cụ bắt buộc để viết “test spy”. Khi chỉ cần xác minh tương tác trên mock, `verify` hoặc `ArgumentCaptor` thường đủ; spy trên đối tượng có I/O cần đặc biệt cẩn thận với tác dụng phụ.

## 9. Kiểm chứng tương tác có giới hạn gì?

Test verify trên mock là một **quan sát tại ranh giới đã giả lập**. Nó không chứng minh hệ thống thật đã hoàn tất tác dụng bên ngoài:

- `verify(payment).charge(...)` chứng minh SUT đã **yêu cầu** cổng thanh toán charge với dữ liệu đó; nó không chứng minh ngân hàng đã xử lý chính xác một giao dịch.
- `verify(receipts).publish(...)` chứng minh SUT đã gọi publisher; nó không chứng minh broker đã giao thành công hoặc consumer đã nhận sự kiện.
- `verify(repository).save(...)` chứng minh lời gọi lưu; nó không chứng minh transaction của DB đã commit với constraint đúng.

Để kiểm tra hợp đồng bên ngoài, cần thêm integration test, contract test hoặc end-to-end test phù hợp. Trong unit test, test double giúp chủ động tạo kịch bản và kiểm tra **cách SUT quyết định điều gì nên hoặc không nên xảy ra**.

### Trường hợp hệ thống chạy bất đồng bộ

Nếu SUT gửi công việc qua queue, callback hoặc executor, `verifyNoInteractions(...)` ngay sau một lời gọi **chưa bảo đảm** tác dụng phụ sẽ không xảy ra sau đó. Khi kiểm thử hành vi bất đồng bộ, cần đồng bộ điểm quan sát qua một cơ chế xác định: executor kiểm thử điều khiển được, future/completion signal hoặc công cụ kiểm thử thời gian phù hợp. Đừng thêm `Thread.sleep(...)` ngẫu nhiên để làm test “có vẻ ổn”.

### Trường hợp retry và idempotency

Nếu nghiệp vụ là “cùng một yêu cầu thanh toán có thể được gửi lại nhưng chỉ tạo một giao dịch”, một test chỉ gọi `checkout(...)` một lần rồi `verify(payment, times(1))` **chưa chứng minh được idempotency**. Cần thiết kế định danh yêu cầu, lưu trạng thái hoặc cơ chế chống trùng rồi kiểm tra ít nhất hai lần gọi cùng định danh, cùng trạng thái và các hiệu ứng được phép. Thường cần cả unit test và integration test về ranh giới lưu trữ/thanh toán.

## 10. Quy trình lựa chọn assertion trước khi viết `verify`

Với mỗi yêu cầu kiểm thử, hãy làm theo thứ tự:

1. **Viết hợp đồng bằng một câu:** “Nếu hết hàng thì từ chối checkout và không thu tiền”.
2. **Chọn SUT thật:** giữ logic nghiệp vụ thuần chạy thật; mock/stub các cổng bên ngoài khó điều khiển.
3. **Xác định đầu ra quan sát được:** giá trị trả về, ngoại lệ, trạng thái. Assert các kết quả này trước.
4. **Liệt kê tác dụng phụ có ý nghĩa:** charge, gửi thư, phát sự kiện, ghi dữ liệu. Chỉ verify tương tác cần bảo vệ.
5. **Chọn mức độ khẳng định:** đối số cụ thể, matcher, `ArgumentCaptor`, `never()`, `times(n)` hoặc `InOrder` tùy đúng hợp đồng.
6. **Tự hỏi về refactor:** Nếu thay cách cài đặt nhưng giữ nguyên hành vi người dùng quan sát được, test có tiếp tục xanh không?

Quy tắc nhanh: **assert kết quả trước, verify hợp đồng tương tác sau; không kiểm tra mọi lời gọi chỉ vì mock có ghi lại chúng**.

## 11. Tự kiểm tra

**Câu 1.** Test checkout đã assert mã giao dịch trả về đúng, nhưng chưa xác minh số tiền được gửi tới cổng thanh toán. Có cần thêm `verify` không?

**Gợi ý trả lời:** Có, nếu “thu đúng số tiền” là hợp đồng. `verify(payment).charge("C-01", 300_000L)` giúp phát hiện lỗi mà chỉ assert mã giao dịch không phát hiện.

**Câu 2.** SUT gọi `stock.hasStock(...)` hai lần sau refactor thay vì một lần; kết quả vẫn đúng và không phát sinh charge sai. Test đỏ vì `verify(stock, times(1))`. Có nên sửa test?

**Gợi ý trả lời:** Xem số lần hỏi kho có phải yêu cầu nghiệp vụ hay không. Nếu không, bỏ ràng buộc `times(1)` và giữ các assertion về kết quả, ngoại lệ và khoản thu. Nếu số lần truy vấn là một ràng buộc hiệu năng quan trọng, nên có test riêng với tiêu chí rõ.

**Câu 3.** Lỗi thanh toán xảy ra **sau khi** `payment.charge(...)` được gọi nhưng trước `receipts.publish(...)`. Có thể dùng `verifyNoInteractions(payment, receipts)` không?

**Gợi ý trả lời:** Không. `payment` đã nhận lời gọi dù lời gọi ném ngoại lệ. Chỉ cần chứng minh `receipts` không nhận tương tác và ngoại lệ phù hợp được đưa ra bên gọi.

**Câu 4.** `verify(payment).charge("C-01", 300_000L)` có tự bảo đảm không còn một khoản charge `100_000L` khác không?

**Gợi ý trả lời:** Không. Xác minh đó chỉ nói về lời gọi có đối số khớp. Nếu cần cấm mọi khoản thu bổ sung, mở rộng phạm vi kiểm tra và cân nhắc test cơ chế idempotency.

**Câu 5.** Trường hợp nào nên dùng `InOrder`: xác minh gửi biên lai sau charge, hay xác minh logger chạy trước mapper?

**Gợi ý trả lời:** Thứ tự “thu tiền rồi mới phát biên lai” có thể là hợp đồng nghiệp vụ. Thứ tự logger và mapper thông thường là chi tiết triển khai, chỉ nên kiểm tra nếu thật sự có yêu cầu đặc biệt.

**Câu 6.** Biên lai là một `record` có `equals` theo giá trị. Khi nào nên chọn `ArgumentCaptor`?

**Gợi ý trả lời:** Khi cần phân tích riêng các trường, kiểm tra quan hệ dữ liệu hoặc SUT tạo một đối tượng phức tạp khó đối chiếu bằng `equals`. Nếu đã biết toàn bộ biên lai cần gửi, `verify(receipts).publish(new Receipt(...))` rõ và ngắn hơn.

## Ghi nhớ

**Kiểm chứng tương tác tốt là kiểm tra những điều nghiệp vụ đòi hỏi, không phải toàn bộ cách triển khai hiện tại.** Với Mockito, hãy dùng `verify` cho tác dụng phụ quan trọng, `never` hoặc `verifyNoInteractions` để chặn hành vi sai, `ArgumentCaptor` khi cần xem dữ liệu được gửi đi và `InOrder` chỉ khi thứ tự là hợp đồng. Kết hợp chúng với assertion trên kết quả thật và lựa chọn test double phù hợp sẽ tạo ra unit test vừa phát hiện lỗi nghiệp vụ, vừa đủ bền khi refactor.
