# Phong cách BDD: `then–should`

## Mục tiêu học tập

Khi viết unit test Java với Mockito, ta thường gặp câu lệnh `verify(mock).method(...)` để xác minh một tương tác đã xảy ra. Mockito còn cung cấp cú pháp theo phong cách **Behavior-Driven Development (BDD)**: `then(mock).should().method(...)`. Cả hai đều kiểm tra lời gọi, nhưng cách viết BDD giúp test kể câu chuyện **điều kiện ban đầu → hành động → kết quả mong đợi**.

Trong chương **Kiểm chứng tương tác** của module thực hành test double và Mockito, bài học này giúp bạn:

- Tổ chức test theo ba pha **Given – When – Then** mà không nhầm chúng với API `when(...)` của Mockito.
- Dùng `BDDMockito.given(...).willReturn(...)` để sắp đặt dữ liệu và `BDDMockito.then(mock).should()` để xác minh hành vi.
- Diễn đạt các trường hợp **một lần**, **nhiều lần**, **không được gọi** và **không có bất kỳ tương tác nào**.
- Kết hợp `then–should` với `eq(...)`, `ArgumentCaptor` và `InOrder` khi đúng hợp đồng nghiệp vụ.
- Biết khi nào nên kiểm tra **kết quả trả về** thay vì ràng buộc test vào lời gọi nội bộ dễ vỡ khi refactor.

## 1. Given – When – Then là cấu trúc test, không phải ba lệnh bắt buộc

BDD khuyến khích mô tả hành vi từ góc nhìn người sử dụng hệ thống:

| Pha | Câu hỏi | Việc thường làm trong unit test |
|---|---|---|
| **Given** (Cho trước) | Bối cảnh và điều kiện nào đã có? | Tạo SUT thật, khởi tạo mock/fake, thiết lập stubbing |
| **When** (Khi) | Hành động nào được thực hiện? | Gọi phương thức của SUT |
| **Then** (Thì) | Điều gì phải quan sát được? | `assertEquals`, `assertThrows`, `then(mock).should()...` |

Ví dụ đơn giản về hình thức:

```java
// Given: một phụ thuộc được cấu hình phản hồi.
given(gateway.charge("ORD-7", 50_000L)).willReturn("TX-9");

// When: SUT thật thực hiện hành động nghiệp vụ.
CheckoutResult result =
    service.checkout("ORD-7", 50_000L, "an@example.com");

// Then: kiểm tra cả kết quả và tương tác quan trọng.
assertEquals("TX-9", result.paymentReference());
then(gateway).should().charge("ORD-7", 50_000L);
```

Trong đoạn mã này, `given(...)` và `then(...)` là phương thức của `org.mockito.BDDMockito`. Từ **When** chỉ là tên pha sắp xếp test; đó **không phải** một hàm `when` bắt buộc phải gọi. Các lệnh `assertEquals` vẫn đến từ JUnit 5.

> **Ý chính:** BDD thay đổi cách diễn đạt **mục đích kiểm thử**, không làm Mockito chạy một cơ chế khác. `then(mock).should().method(...)` về bản chất tương đương `verify(mock).method(...)`.

## 2. Từ `Mockito.verify` sang `BDDMockito.then–should`

Hai cách viết sau kiểm tra cùng một lời gọi đến mock:

```java
// Phong cách Mockito quen thuộc:
verify(receipts).send("an@example.com", receipt);

// Phong cách BDD:
then(receipts).should().send("an@example.com", receipt);
```

Trong đó `receipts` phải là **mock hoặc spy do Mockito quản lý**; `then(...).should()` không biến một đối tượng Java thật thành mock để ghi lại lịch sử lời gọi.

Một bảng quy đổi thường dùng:

| Mockito thông thường | BDDMockito | Ý nghĩa |
|---|---|---|
| `when(mock.load(id)).thenReturn(value)` | `given(mock.load(id)).willReturn(value)` | Stub kết quả |
| `when(mock.load(id)).thenThrow(error)` | `given(mock.load(id)).willThrow(error)` | Stub ngoại lệ |
| `verify(mock).save(data)` | `then(mock).should().save(data)` | Đúng một lời gọi khớp |
| `verify(mock, times(2)).save(data)` | `then(mock).should(times(2)).save(data)` | Chính xác hai lời gọi khớp |
| `verify(mock, never()).save(data)` | `then(mock).should(never()).save(data)` | Không có lời gọi khớp |
| `verifyNoInteractions(mock)` | `then(mock).shouldHaveNoInteractions()` | Không có tương tác với mock |
| `verifyNoMoreInteractions(mock)` | `then(mock).shouldHaveNoMoreInteractions()` | Không còn tương tác chưa được xác minh |

`should()` không có tham số dùng chế độ kiểm chứng mặc định `times(1)`. Lưu ý rằng `should(times(2))` **đếm lời gọi khớp với biểu thức kiểm chứng**, không nhất thiết đếm mọi lời gọi đến mock.

`shouldHaveNoMoreInteractions()` có thể làm test nhạy với những tương tác mới không thuộc yêu cầu. Đừng dùng nó như bước kết thúc bắt buộc trong mọi test; chỉ dùng khi **không được phép có thêm tương tác** là một phần hợp đồng.

## 3. Ví dụ xuyên suốt: thanh toán và gửi biên lai

Ta cần kiểm thử dịch vụ có hành vi:

1. Nếu mã đơn hàng, email không hợp lệ hoặc số tiền không dương: báo lỗi **trước khi gọi phụ thuộc**.
2. Nếu cổng thanh toán thu tiền thành công: trả về mã giao dịch và yêu cầu gửi một biên lai.
3. Nếu cổng thanh toán từ chối: truyền ngoại lệ và **không gửi biên lai**.

Các thành phần gateway và sender là ranh giới có thể gây side effect thật. Trong unit test, dùng mock cho chúng nhưng vẫn giữ **`CheckoutService` là đối tượng thật**.

**Mã ứng dụng (Java 17+):**

```java
record Receipt(String orderId, String paymentReference, long amount) {}

record CheckoutResult(String paymentReference, long chargedAmount) {}

interface PaymentGateway {
    String charge(String orderId, long amount);
}

interface ReceiptSender {
    void send(String email, Receipt receipt);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptSender receipts;

    CheckoutService(PaymentGateway gateway, ReceiptSender receipts) {
        this.gateway = gateway;
        this.receipts = receipts;
    }

    CheckoutResult checkout(String orderId, long amount, String email) {
        if (orderId == null || orderId.isBlank()
                || email == null || email.isBlank()
                || amount <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        String reference = gateway.charge(orderId, amount);
        receipts.send(email, new Receipt(orderId, reference, amount));
        return new CheckoutResult(reference, amount);
    }
}
```

Mã trên đủ để thấy điều cần kiểm thử: thanh toán phải xảy ra, biên lai phải chứa thông tin của kết quả thanh toán và những yêu cầu không hợp lệ không được phép gây tác dụng phụ.

## 4. Test BDD cho đường đi thành công

Ví dụ dùng **JUnit Jupiter (JUnit 5)**, **Mockito Core** và module **`mockito-junit-jupiter`**. `MockitoExtension` khởi tạo các field `@Mock` và `@Captor` trước khi test chạy.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceBddTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptSender receipts;
    @Captor ArgumentCaptor<Receipt> receiptCaptor;

    @Test
    void sendsReceiptWithPaymentReferenceAfterSuccessfulCharge() {
        // Given
        given(gateway.charge("ORD-7", 50_000L)).willReturn("TX-9");
        CheckoutService service = new CheckoutService(gateway, receipts);

        // When
        CheckoutResult result = service.checkout(
            "ORD-7", 50_000L, "an@example.com"
        );

        // Then: kết quả nghiệp vụ trả về đúng.
        assertEquals(new CheckoutResult("TX-9", 50_000L), result);

        // Then: các tương tác nằm trong hợp đồng đã xảy ra.
        then(gateway).should().charge("ORD-7", 50_000L);
        then(receipts).should().send(
            eq("an@example.com"),
            receiptCaptor.capture()
        );

        // Then: kiểm tra dữ liệu do SUT tạo và gửi đi.
        assertEquals(
            new Receipt("ORD-7", "TX-9", 50_000L),
            receiptCaptor.getValue()
        );
    }
}
```

Các điểm quan trọng của ví dụ:

- **Given:** `given(...).willReturn(...)` chỉ điều khiển phản hồi của mock gateway. Nó **không tự xác minh** rằng mã đã dùng phản hồi đúng.
- **When:** test gọi `CheckoutService` thật, không gọi trực tiếp `gateway.charge(...)` như đối tượng đang kiểm thử.
- **Then:** `assertEquals` kiểm tra đầu ra của SUT, còn `then(...).should()` kiểm tra tương tác ở ranh giới thanh toán/gửi biên lai.
- **Captor:** `receiptCaptor.capture()` thu một `Receipt` do SUT tạo, cho phép xác minh các trường cụ thể thay vì chỉ kiểm tra `any(Receipt.class)`.

Vì đã dùng matcher `receiptCaptor.capture()` cho đối số thứ hai của `send`, đối số email đầu tiên cũng phải được diễn đạt bằng matcher `eq("an@example.com")`. Nếu trộn literal trực tiếp và matcher, Mockito có thể báo `InvalidUseOfMatchersException`.

Ở ví dụ này, hoàn toàn có thể viết ngắn hơn:

```java
then(receipts).should().send(
    "an@example.com",
    new Receipt("ORD-7", "TX-9", 50_000L)
);
```

Vì `Receipt` là `record`, phép so sánh bằng giá trị sẽ kiểm tra các thành phần. Chỉ sử dụng `ArgumentCaptor` khi việc kiểm tra nhiều trường, đối số được tạo động hoặc nhiều lần gọi khiến nó thực sự giúp test rõ hơn.

## 5. Test BDD cho thất bại: không gửi biên lai

Nếu cổng thanh toán từ chối, SUT phải **không** gọi `ReceiptSender`. Đây là trường hợp kiểm chứng tương tác quan trọng: gửi biên lai khi chưa thu tiền sẽ sai nghiệp vụ.

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class CheckoutDeclinedBddTest {
    @Mock PaymentGateway gateway;
    @Mock ReceiptSender receipts;

    @Test
    void doesNotSendReceiptWhenPaymentIsDeclined() {
        // Given
        given(gateway.charge("ORD-7", 50_000L))
            .willThrow(new PaymentDeclinedException("declined"));
        CheckoutService service = new CheckoutService(gateway, receipts);

        // When
        PaymentDeclinedException failure = assertThrows(
            PaymentDeclinedException.class,
            () -> service.checkout("ORD-7", 50_000L, "an@example.com")
        );

        // Then
        org.junit.jupiter.api.Assertions.assertEquals(
            "declined", failure.getMessage()
        );
        then(gateway).should().charge("ORD-7", 50_000L);
        then(receipts).shouldHaveNoInteractions();
    }
}
```

`then(receipts).shouldHaveNoInteractions()` yêu cầu **không có bất cứ lời gọi nào** đến mock `receipts`. Vì biên lai hoàn toàn không được gửi nếu thanh toán thất bại, đây là một yêu cầu nghiệp vụ hợp lý.

Trong trường hợp chỉ cấm gửi **một loại thông báo cụ thể** nhưng vẫn cho phép tương tác khác, dùng `should(never())` để kiểm tra lời gọi đó thay vì cấm toàn bộ tương tác:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.never;

// Ví dụ: kiểm tra không gửi biên lai cho địa chỉ này.
then(receipts).should(never()).send(
    eq("an@example.com"),
    any(Receipt.class)
);
```

`should(never())` chỉ áp dụng cho **lời gọi khớp các đối số**; các lời gọi khác vẫn có thể đã diễn ra. Còn `shouldHaveNoInteractions()` kiểm tra cả mock, không cần chỉ rõ phương thức hay matcher.

## 6. Test BDD cho đầu vào không hợp lệ

Đầu vào chưa hợp lệ phải bị từ chối **trước khi kết nối thanh toán hoặc gửi thông báo**. Không cần stub gateway trong trường hợp này:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.Test;

class CheckoutValidationBddTest {
    @Test
    void rejectsInvalidAmountWithoutCallingCollaborators() {
        // Given
        PaymentGateway gateway = mock(PaymentGateway.class);
        ReceiptSender receipts = mock(ReceiptSender.class);
        CheckoutService service = new CheckoutService(gateway, receipts);

        // When
        assertThrows(
            IllegalArgumentException.class,
            () -> service.checkout("ORD-7", 0, "an@example.com")
        );

        // Then
        then(gateway).shouldHaveNoInteractions();
        then(receipts).shouldHaveNoInteractions();
    }
}
```

Trong test này, `assertThrows` kiểm tra quy tắc validation; hai câu `then(...).shouldHaveNoInteractions()` kiểm tra **không phát sinh side effect**. Đây là một lý do chính đáng để kiểm chứng **không có tương tác**, thay vì chỉ mong test PASS với giá trị mặc định của mock.

## 7. `should(times(n))`: khi số lần gọi là hợp đồng

Với `should()`, một lời gọi khớp được mong đợi **chính xác một lần**. Khi dịch vụ có logic retry hoặc giới hạn số lần gửi, ta có thể nêu rõ số lần gọi:

```java
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.times;

// Sau khi SUT thực sự thử gửi hai lần trong một kịch bản retry:
then(receipts).should(times(2)).send(
    "an@example.com",
    new Receipt("ORD-7", "TX-9", 50_000L)
);
```

Đoạn code trên **giả định SUT của kịch bản retry đã gọi `send` hai lần**; `CheckoutService` mẫu ở mục trước không tự retry nên không dùng đoạn này vào các test của lớp đó. `times(2)` có ý nghĩa khi việc giới hạn số lượt thử thuộc hợp đồng.

Các chế độ khác như `atLeastOnce()` và `atMost(n)` chỉ nên được chọn theo điều người dùng hệ thống kỳ vọng. Ví dụ, `atLeastOnce()` quá rộng sẽ không phát hiện trường hợp gửi thông báo trùng lặp nếu yêu cầu thực sự là “gửi đúng một lần”.

## 8. `InOrder`: chỉ kiểm tra thứ tự khi thứ tự quan trọng

Trong nghiệp vụ thanh toán, **thu tiền trước khi gửi biên lai** là một thứ tự có ý nghĩa. Nếu test thực sự cần bảo vệ thứ tự này, Mockito cho phép phối hợp `InOrder` với cú pháp BDD:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.then;
import static org.mockito.Mockito.inOrder;

import org.mockito.InOrder;

// Sau khi CheckoutService.checkout(...) đã chạy thành công:
InOrder ordered = inOrder(gateway, receipts);

then(gateway).should(ordered).charge("ORD-7", 50_000L);
then(receipts).should(ordered).send(
    eq("an@example.com"),
    any(Receipt.class)
);
```

Đây là kiểm tra **thứ tự tương đối** của hai tương tác trên các mock đã đăng ký. Đừng dùng `InOrder` để khẳng định thứ tự gọi từng helper hoặc từng thao tác đọc dữ liệu nếu thứ tự ấy không phải yêu cầu. Một phép refactor hợp lệ có thể thay đổi thứ tự nội bộ mà không làm sai kết quả nghiệp vụ.

Nếu mục tiêu chỉ là “đã gửi đúng biên lai sau khi thu tiền thành công”, test ở mục 4 với assertion kết quả và `then(...).should()` có thể đã đủ. Thêm kiểm tra thứ tự khi bạn muốn bảo vệ **quy tắc thu tiền rồi mới gửi**, không chỉ vì API cho phép làm vậy.

## 9. Stubbing theo BDD cho phương thức `void` và spy

`given(mock.method()).willReturn(value)` phù hợp với phương thức **có giá trị trả về**. Với phương thức `void`, không thể đặt trực tiếp `send(...)` vào `given(...)`. Mockito có cú pháp BDD dạng **`willDoNothing()`**, **`willThrow(...)`**:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.willThrow;

// ReceiptSender.send(...) trả void.
willThrow(new IllegalStateException("mail service unavailable"))
    .given(receipts)
    .send(eq("an@example.com"), any(Receipt.class));
```

Trong ví dụ trên, loại lỗi là **unchecked exception**, phù hợp với chữ ký `void send(...)` không khai báo checked exception. Nếu thử `willThrow(new IOException(...))` cho phương thức không có `throws IOException`, Mockito sẽ từ chối vì **checked exception không phù hợp hợp đồng**.

Đối với mock thuần, phương thức `void` mặc định **không làm gì**; không cần `willDoNothing()` chỉ để tái lập hành vi mặc định. Với spy, `willDoNothing().given(spy).someVoidMethod(...)` có thể giúp chặn phương thức thật gây side effect, nhưng hãy cân nhắc mock hẳn dependency khi mục tiêu là cô lập I/O.

Đặc biệt với spy, lệnh `given(spy.realMethod()).willReturn(value)` vẫn có thể **gọi phương thức thật trong giai đoạn Given**. Muốn stub spy mà không chạy phương thức đó lúc thiết lập, dùng dạng:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.BDDMockito.willReturn;
import static org.mockito.Mockito.spy;

import java.util.ArrayList;
import java.util.List;

List<String> names = spy(new ArrayList<String>());

// given(names.get(0)).willReturn("An") sẽ gọi get(0) thật
// và ném IndexOutOfBoundsException do danh sách đang rỗng.
willReturn("An").given(names).get(0);
assertEquals("An", names.get(0));
```

Đây là ví dụ cụ thể của cú pháp BDD tương ứng `doReturn("An").when(names).get(0)`. Mockito không gọi `get(0)` thật khi thiết lập stub bằng `willReturn(...).given(...)`. Cách viết BDD không loại bỏ những rủi ro khác của partial mocking: các phương thức chưa stub vẫn chạy logic thật.

## 10. Khi test BDD trở nên dễ vỡ: kiểm chứng “vừa đủ”

Phong cách BDD không bắt buộc bạn dùng `then(...).should()` trong mọi test. Một test có thể hoàn toàn hợp lệ khi **Then chỉ có assertion** trên kết quả:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class DiscountCalculator {
    int discount(int subtotal) {
        return subtotal / 10;
    }
}

class DiscountCalculatorBddTest {
    @Test
    void calculatesTenPercentDiscount() {
        // Given
        DiscountCalculator calculator = new DiscountCalculator();

        // When
        int discount = calculator.discount(1_000);

        // Then
        assertEquals(100, discount);
    }
}
```

Ví dụ trên minh họa thuật toán thuần với `DiscountCalculator` thật. Vì không có side effect hay hợp đồng tương tác, việc thêm mock chỉ làm test khó đọc hơn.

Những dấu hiệu test BDD đang kiểm chứng quá mức:

- Sau khi assert kết quả nghiệp vụ, test còn `then(...).should()` cho mọi lần gọi repository hoặc helper, dù các lời gọi đó có thể được thay đổi tự do khi refactor.
- Dùng `shouldHaveNoMoreInteractions()` trên mọi mock chỉ để “đảm bảo sạch”, làm test thất bại khi bổ sung một lời gọi hợp lệ.
- Dùng `InOrder` để ràng buộc thứ tự từng bước tính toán không được quy định trong hợp đồng.
- Chỉ có `then(mock).should().method(...)` mà không kiểm tra đầu ra cần thiết; ví dụ cổng trả đúng mã giao dịch nhưng SUT trả mã sai, test vẫn có thể PASS.
- Dùng matcher `anyString()`, `any(Receipt.class)` ở những đối số quan trọng, khiến test không phát hiện sai email, ID hoặc số tiền.

Hãy phân loại rõ **hành vi quan sát được** và **chi tiết triển khai**:

| Điều cần bảo vệ | Kiểm tra thường phù hợp | Tránh |
|---|---|---|
| `CheckoutService` trả mã giao dịch đúng | `assertEquals(expected, result)` | Chỉ verify gateway được gọi |
| Không gửi biên lai nếu thu tiền lỗi | `then(receipts).shouldHaveNoInteractions()` | Chỉ assert ngoại lệ rồi bỏ qua side effect |
| Biên lai phải gửi đến email đúng với dữ liệu đúng | `then(receipts).should().send(...)` hoặc captor | `anyString()` cho email nếu email là hợp đồng |
| Retry tối đa ba lần | `then(gateway).should(times(3)).charge(...)` nếu SUT có retry | `atLeastOnce()` khi phải có giới hạn |
| Một helper được gọi hai lần do cấu trúc code hiện tại | Thường **không cần verify** | Ràng buộc với số lần gọi nội bộ |

### BDD vẫn cần kiểm thử kết quả bên ngoài

Xác nhận `then(receipts).should().send(...)` chỉ chứng minh rằng **SUT gọi mock** với đối số khớp. Nó **không chứng minh email thật đã đến hộp thư**. Việc gửi qua SMTP, HTTP, database hay message broker cần các bài kiểm thử tích hợp thích hợp với adapter thật.

Tương tự, Mockito không tự quyết định test đúng yêu cầu. Nếu bạn stub `given(gateway.charge(...)).willReturn("TX-9")` rồi chỉ verify rằng gateway được gọi, một lỗi như `return new CheckoutResult("WRONG", amount)` có thể lọt qua. Assertion trên `CheckoutResult` mới bảo vệ đầu ra SUT.

## 11. Checklist khi chuyển test sang BDD

1. **Đặt tên hành vi:** `doesNotSendReceiptWhenPaymentIsDeclined` rõ hơn `testCheckout2`.
2. **Given đủ rõ:** chỉ stub các phụ thuộc SUT thực sự dùng, không stub tràn lan hoặc phụ thuộc vào giá trị mặc định `null`/`0` một cách vô tình.
3. **When chỉ gọi hành vi cần test:** giữ SUT thật, mock các dependency bên ngoài.
4. **Then kiểm tra hợp đồng:** assertion kết quả/trạng thái trước; xác minh tương tác khi nó mang ý nghĩa nghiệp vụ.
5. **Chọn matcher chặt vừa đủ:** giá trị cụ thể hoặc `eq` cho ID/email; captor khi cần xem object do SUT tạo.
6. **Kiểm tra trường hợp phủ định:** ví dụ không được gửi biên lai khi payment bị từ chối.
7. **Không đo độ tốt theo số dòng `should()`:** test tốt là test bắt được sai lệch cần thiết mà vẫn không bị đỏ vì refactor hợp lệ.

Bạn cũng có thể áp dụng cách kiểm tra **mutation thủ công**: tạm thời bỏ lời gọi `receipts.send(...)` trong nhánh thành công. Test ở mục 4 phải FAIL ở `then(receipts).should().send(...)`. Hoặc đổi mã giao dịch trong `CheckoutResult`; test `assertEquals` phải FAIL. Sau khi quan sát, **khôi phục mã đúng** và xác nhận test PASS. Mỗi thay đổi làm lộ một loại hợp đồng khác nhau.

## 12. Tự kiểm tra kiến thức

**Câu 1.** Cú pháp nào tương đương về ý nghĩa với `verify(notifier).send(email, message)`?

**Đáp án:** `then(notifier).should().send(email, message)`, với `then` import từ `org.mockito.BDDMockito`. Cả hai yêu cầu một lời gọi khớp.

**Câu 2.** Trong cấu trúc Given–When–Then, `BDDMockito.given(...)` và `BDDMockito.then(...)` có bắt buộc phải xuất hiện trong mọi test không?

**Đáp án:** Không. Given–When–Then là cách sắp xếp nội dung; với hàm thuần, Given có thể chỉ tạo dữ liệu và Then chỉ cần `assertEquals`.

**Câu 3.** Test cần bảo vệ việc **không có lời gọi nào** đến sender khi payment thất bại. Nên dùng gì?

**Đáp án:** `then(sender).shouldHaveNoInteractions()`. Nếu chỉ cấm một lời gọi nhất định, dùng `then(sender).should(never()).send(...)`.

**Câu 4.** `then(gateway).should(times(2)).charge("ORD-7", 50_000L)` kiểm tra điều gì?

**Đáp án:** Chính xác hai lời gọi `charge` với các đối số khớp. Chỉ dùng nếu số lần gọi là yêu cầu, chẳng hạn giới hạn retry.

**Câu 5.** Có thể viết `given(sender.send(...)).willThrow(error)` cho `send` trả `void` không?

**Đáp án:** Không. Với `void`, dùng `willThrow(error).given(sender).send(...)`, và ngoại lệ checked phải tương thích với `throws` của phương thức.

**Câu 6.** Vì sao `then(receipts).should().send(anyString(), any(Receipt.class))` có thể chưa đủ cho yêu cầu gửi biên lai?

**Đáp án:** Nó không kiểm tra **đúng email và nội dung biên lai**. Nếu các đối số là hợp đồng, dùng so sánh cụ thể, `eq` hoặc `ArgumentCaptor`.

### Ghi nhớ

- **Given – When – Then** là cách kể chuyện kiểm thử: điều kiện → hành động → kết quả.
- `BDDMockito.given(...).willReturn(...)` là **stubbing**; `BDDMockito.then(mock).should()...` là **verification**. Chúng không thay thế assertion JUnit.
- `then(mock).should()` có ý nghĩa tương đương `verify(mock)`; `should(times(n))`, `should(never())` và `shouldHaveNoInteractions()` diễn đạt các hợp đồng tương tác khác nhau.
- Kiểm chứng **SUT thật** trên kết quả nghiệp vụ và những side effect có ý nghĩa; tránh verify mọi helper hoặc dùng `shouldHaveNoMoreInteractions()` không cần thiết.
- `ArgumentCaptor`, matcher và `InOrder` là công cụ bổ sung khi dữ liệu hoặc thứ tự là một phần hợp đồng, không phải những thứ bắt buộc có trong mọi test BDD.
