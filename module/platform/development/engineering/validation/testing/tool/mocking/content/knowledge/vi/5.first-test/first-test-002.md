# Tổ chức Arrange–Act–Assert hoặc Given–When–Then

Trong chương **Bài kiểm thử đầu tiên** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta bắt đầu viết unit test Java có sử dụng **test double** và **Mockito** để cô lập phụ thuộc. Trước khi tìm hiểu nhiều API như stubbing, argument matcher, `verify` hay `ArgumentCaptor`, cần có một cách **sắp xếp bài test** để người đọc nhận ra ngay: bối cảnh nào đã được chuẩn bị, hành động nào được thực hiện, và kết quả nào chứng minh hành vi đúng.

Hai cách tổ chức phổ biến là:

- **Arrange–Act–Assert (AAA)**: chuẩn bị dữ liệu và phụ thuộc → thực hiện hành động → kiểm tra kết quả.
- **Given–When–Then (GWT)**: với một bối cảnh đã cho → khi xảy ra một hành động → thì hệ thống phải thể hiện hành vi mong đợi.

Chúng mô tả **cùng một luồng kiểm thử** nhưng nhấn mạnh hơi khác nhau: AAA tiện cho lập trình viên đọc code test; GWT tiện khi diễn đạt yêu cầu hành vi với người làm sản phẩm, QA hoặc chuyên gia nghiệp vụ. Bạn có thể dùng một trong hai; việc nhất quán và rõ nghĩa quan trọng hơn tên gọi.

## 1. Ba phần của một test nói lên điều gì?

| AAA | GWT | Câu hỏi cần trả lời | Thường bao gồm |
| --- | --- | --- | --- |
| **Arrange** | **Given** | Trước hành động, hệ thống ở trạng thái nào? | Dữ liệu đầu vào, tạo **SUT thật**, tạo mock/fake, cấu hình `when(...).thenReturn(...)`. |
| **Act** | **When** | Hành động cụ thể nào đang được kiểm thử? | Một lời gọi phương thức lên SUT, hoặc một yêu cầu gửi vào hệ thống. |
| **Assert** | **Then** | Quan sát nào chứng minh hành vi đúng? | Giá trị trả về, ngoại lệ, trạng thái, tác dụng phụ, và tương tác có ý nghĩa được xác minh bằng `verify(...)`. |

**SUT (System Under Test)** là đối tượng/hành vi thật đang được kiểm thử. **Collaborator** là những đối tượng SUT sử dụng, ví dụ repository, inventory gateway hoặc payment gateway. Một collaborator có thể được dùng thật hoặc thay bằng **test double**. Khi dùng Mockito, chúng ta có thể cấu hình phản hồi của collaborator ở phần Arrange và kiểm tra tương tác ở phần Assert.

Hình dung luồng chạy:

```mermaid
flowchart LR
    A["Arrange / Given<br/>Dựng SUT, dữ liệu, stubbing"] --> B["Act / When<br/>Gọi hành vi thật của SUT"]
    B --> C["Assert / Then<br/>Kiểm tra kết quả và tác dụng phụ"]
```

Ví dụ một yêu cầu bằng ngôn ngữ nghiệp vụ:

> **Given** sản phẩm còn đúng hai đơn vị và cổng thanh toán trả mã giao dịch `TX-101`.  
> **When** khách thanh toán hai đơn vị với đơn giá 150.000 VND.  
> **Then** hệ thống trả mã giao dịch `TX-101`, yêu cầu thu 300.000 VND và phát biên lai phù hợp.

Chuyển sang AAA: tạo mock cho tồn kho và thanh toán rồi stub chúng (**Arrange**); gọi `CheckoutService.checkout(...)` (**Act**); kiểm tra mã giao dịch, số tiền bị thu và biên lai (**Assert**).

## 2. Ví dụ xuyên suốt: đối tượng cần kiểm thử và các cộng tác viên

Giả sử `CheckoutService` có trách nhiệm kiểm tra số lượng, hỏi tồn kho, yêu cầu thu tiền và phát biên lai. Ba interface kết nối ra bên ngoài nên có thể được thay bằng Mockito trong unit test.

```mermaid
flowchart TB
    T["JUnit 5 test"] --> S["CheckoutService<br/>SUT chạy logic thật"]
    S --> I["InventoryGateway<br/>stub phản hồi tồn kho"]
    S --> P["PaymentGateway<br/>stub mã giao dịch,<br/>verify số tiền"]
    S --> R["ReceiptPublisher<br/>verify biên lai"]
```

Đây là mã Java 17 tối giản cho ví dụ; các kiểu có thể nằm trong các file riêng cùng package:

```java
interface InventoryGateway {
    boolean hasStock(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String orderId, long amountVnd);
}

interface ReceiptPublisher {
    void publish(Receipt receipt);
}

record Receipt(String orderId, String transactionId, long amountVnd) {}

final class CheckoutService {
    private final InventoryGateway inventory;
    private final PaymentGateway payment;
    private final ReceiptPublisher publisher;

    CheckoutService(
            InventoryGateway inventory,
            PaymentGateway payment,
            ReceiptPublisher publisher) {
        this.inventory = inventory;
        this.payment = payment;
        this.publisher = publisher;
    }

    String checkout(
            String orderId, String sku, int quantity, long unitPriceVnd) {
        if (quantity <= 0 || unitPriceVnd <= 0) {
            throw new IllegalArgumentException("Invalid quantity or price");
        }

        if (!inventory.hasStock(sku, quantity)) {
            throw new IllegalStateException("Out of stock");
        }

        long amountVnd = Math.multiplyExact((long) quantity, unitPriceVnd);
        String transactionId = payment.charge(orderId, amountVnd);
        publisher.publish(new Receipt(orderId, transactionId, amountVnd));
        return transactionId;
    }
}
```

Giả định trong ví dụ: dữ liệu `unitPriceVnd` đã được xác thực ở tầng gọi, và việc phát biên lai là đồng bộ. Phần production thực tế còn cần xử lý lỗi cổng thanh toán, giao dịch, idempotency, nguồn giá đáng tin cậy và việc gửi sự kiện không bị thất lạc. Những chi tiết đó nằm ngoài mục tiêu của bài **tổ chức test**.

## 3. Unit test đầu tiên theo Arrange–Act–Assert

Giả sử dự án đã có JUnit Jupiter, `mockito-core` và `mockito-junit-jupiter`. Tạo file `CheckoutServiceTest.java` cùng package với các kiểu trên:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock InventoryGateway inventory;
    @Mock PaymentGateway payment;
    @Mock ReceiptPublisher publisher;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // Mỗi test được cung cấp SUT thật và các mock mới.
        sut = new CheckoutService(inventory, payment, publisher);
    }

    @Test
    void chargesCorrectAmountAndPublishesReceiptWhenStockExists() {
        // Arrange: xác định dữ liệu và phản hồi của collaborator.
        when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
        when(payment.charge("ORD-07", 300_000L)).thenReturn("TX-101");

        // Act: chỉ một lời gọi hành vi đang kiểm thử.
        String transactionId =
                sut.checkout("ORD-07", "BOOK-01", 2, 150_000L);

        // Assert: những điều quan sát được theo hợp đồng.
        assertEquals("TX-101", transactionId);
        verify(payment).charge("ORD-07", 300_000L);
        verify(publisher).publish(
                new Receipt("ORD-07", "TX-101", 300_000L));
    }
}
```

Đọc test này theo đúng ba giai đoạn:

1. **Arrange**: `@Mock` tạo các đối tượng thay thế cho collaborator. `when(inventory.hasStock(...)).thenReturn(true)` mô phỏng tồn kho đủ; `when(payment.charge(...)).thenReturn("TX-101")` quy định phản hồi thanh toán. `@BeforeEach` giúp tạo SUT thật ở mỗi test mà không lặp đoạn constructor.
2. **Act**: gọi `sut.checkout(...)` một lần. Đây là hành động mà tên test tuyên bố muốn kiểm thử; **không mock phương thức `checkout`** của SUT.
3. **Assert**: `assertEquals` kiểm tra kết quả trả về. `verify(payment)...` kiểm tra đúng số tiền yêu cầu thu, và `verify(publisher)...` kiểm tra biên lai được phát. Vì `Receipt` là `record`, Mockito sử dụng so sánh `equals` theo giá trị các thành phần.

**Tại sao stubbing thuộc Arrange, còn verify thuộc Assert?** Stubbing quy định cách môi trường phản hồi **để hành vi của SUT có thể chạy**. Verify chỉ hỏi **sau khi SUT chạy** rằng một tương tác có ý nghĩa đã xảy ra hay chưa. Trộn lẫn hai mục tiêu khiến bài test khó đọc, nhất là khi có nhiều phụ thuộc.

**Vì sao không cần `verify(inventory).hasStock("BOOK-01", 2)`?** Trong ví dụ này, điều nghiệp vụ cần bảo vệ là thu đúng tiền và phát đúng biên lai. Việc kiểm tra thêm mọi lời gọi nội bộ là thừa nếu chưa có ràng buộc cụ thể về số lần hỏi tồn kho.

## 4. Viết tương đương theo Given–When–Then

GWT là cách đặt **câu chuyện hành vi** lên trước. Có thể biểu diễn bằng comment `// Given`, `// When`, `// Then` mà không cần thêm thư viện. Mockito còn có API theo phong cách BDD là `BDDMockito.given(...)` và `BDDMockito.then(...)`.

Phương thức dưới đây có thể thêm vào chính lớp `CheckoutServiceTest` ở ví dụ trước; nó dùng lại ba trường `@Mock` và `sut`. Để sử dụng các API mới, bổ sung các import sau:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.then;
```

Sau đó viết test:

```java
@Test
void givenOutOfStock_whenCheckingOut_thenDoesNotChargeOrPublish() {
    // Given: tồn kho không đủ.
    given(inventory.hasStock("BOOK-01", 2)).willReturn(false);

    // When + Then: khẳng định lời gọi ném ngoại lệ.
    assertThrows(
            IllegalStateException.class,
            () -> sut.checkout("ORD-07", "BOOK-01", 2, 150_000L));

    // Then: không được thực hiện hai tác dụng phụ nguy hiểm.
    then(payment).shouldHaveNoInteractions();
    then(publisher).shouldHaveNoInteractions();
}
```

Đây vẫn là ba phần như AAA:

- **Given** tương ứng với Arrange: ta quyết định điều kiện ban đầu là “hết hàng”.
- **When** tương ứng với Act: ta thực hiện `checkout`. Vì kỳ vọng là ngoại lệ, **JUnit chỉ thực thi lambda khi `assertThrows` chạy**, nên thao tác Act và khẳng định Then nằm trong cùng một biểu thức.
- **Then** tương ứng với Assert: ta kiểm tra đúng loại ngoại lệ và xác minh cổng thanh toán lẫn bộ phát biên lai chưa được gọi.

`BDDMockito.given(mock.method(...)).willReturn(value)` có ý nghĩa tương đương `Mockito.when(mock.method(...)).thenReturn(value)` trong kịch bản thông thường; `then(mock).should()` có ý nghĩa tương tự `verify(mock)`. Đổi API không tự làm test trở thành BDD; điểm cốt lõi vẫn là diễn đạt **điều kiện, hành động và hành vi kỳ vọng**.

### Khi muốn tách rõ When và Then của trường hợp ném ngoại lệ

Ta có thể tạo một hành động trì hoãn bằng `Executable` của JUnit:

```java
import org.junit.jupiter.api.function.Executable;

// Given
given(inventory.hasStock("BOOK-01", 2)).willReturn(false);

// When: mô tả hành động, chưa thực thi.
Executable checkout = () ->
        sut.checkout("ORD-07", "BOOK-01", 2, 150_000L);

// Then: assertThrows sẽ thực thi hành động trên.
assertThrows(IllegalStateException.class, checkout);
then(payment).shouldHaveNoInteractions();
then(publisher).shouldHaveNoInteractions();
```

Đoạn này là **cách viết thay thế phần thân của test hết hàng**, không phải một test độc lập để chạy ngoài lớp. Nó rõ ba nhãn nhưng nhiều dòng hơn. Chọn cách giúp người đọc hiểu nhanh nhất, không cần ép mọi trường hợp phải có đúng ba khối cú pháp tách biệt.

## 5. Gắn phần Assert với loại kết quả cần kiểm tra

Trong unit test Java, không phải mọi kết quả đều là giá trị trả về. `Then` / `Assert` có thể kiểm tra nhiều dạng quan sát:

| Điều muốn chứng minh | Cách kiểm tra phù hợp | Ví dụ |
| --- | --- | --- |
| Giá trị trả về đúng | `assertEquals`, `assertTrue`, `assertFalse` | Mã giao dịch là `TX-101`. |
| Ngoại lệ đúng nhánh | `assertThrows` và, nếu cần, kiểm tra message/type | Hết hàng làm checkout thất bại. |
| Trạng thái đối tượng đổi đúng | Đọc state công khai và assert | Số dư sau chuyển tiền. |
| Tác dụng phụ quan trọng đã xảy ra | `verify(...)` hoặc `then(mock).should(...)` | Thu đúng 300.000 VND. |
| Tác dụng phụ nguy hiểm không xảy ra | `verifyNoInteractions(...)`, `never()` | Hết hàng không thu tiền. |
| SUT tạo dữ liệu mới rồi gửi ra ngoài | `ArgumentCaptor` hoặc matcher có điều kiện | Biên lai chứa đúng mã đơn, mã giao dịch và số tiền. |

Với kết quả đơn giản, ưu tiên assert trên dữ liệu trả về. Với những ranh giới gây tác dụng phụ như payment, email, event publishing, việc verify một lời gọi quan trọng là hữu ích. Không nên biến `Assert` thành việc kiểm tra tất cả các bước thực thi bên trong.

### Khi nào cần ArgumentCaptor?

Ở test thành công, `Receipt` đã là `record` có phép so sánh theo giá trị nên `verify(publisher).publish(new Receipt(...))` rất gọn. Nếu SUT gửi một đối tượng phức tạp và chỉ vài trường quan trọng, `ArgumentCaptor` có thể làm kỳ vọng rõ ràng hơn. Ví dụ **thay** dòng verify publisher trong test thành công bằng:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> receiptCaptor =
        ArgumentCaptor.forClass(Receipt.class);

verify(publisher).publish(receiptCaptor.capture());
Receipt sent = receiptCaptor.getValue();
assertEquals("ORD-07", sent.orderId());
assertEquals("TX-101", sent.transactionId());
assertEquals(300_000L, sent.amountVnd());
```

Đây là đoạn minh họa đặt **trong thân phương thức test**, với `publisher` đã được tạo như trước và import `ArgumentCaptor` ở đầu file. Captor dùng để **kiểm tra dữ liệu được SUT gửi ra**, không nên dùng chỉ để sao chép các tham số đầu vào vốn đã biết rõ.

## 6. Một hành vi mỗi test: thêm các ca khác như thế nào?

Sau ca “thành công”, ta cần ca lỗi. Mỗi ca vẫn có Arrange–Act–Assert rõ ràng.

### Ca kiểm tra đầu vào không hợp lệ

Thêm import `verifyNoInteractions` và `assertThrows` cho lớp test:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

@Test
void rejectsInvalidQuantityBeforeContactingGateways() {
    // Arrange: không cần stub vì sẽ từ chối ngay từ đầu.

    // Act + Assert: assertThrows kích hoạt lời gọi bị kiểm tra.
    assertThrows(
            IllegalArgumentException.class,
            () -> sut.checkout("ORD-07", "BOOK-01", 0, 150_000L));

    // Assert: không có I/O khi dữ liệu bị từ chối.
    verifyNoInteractions(inventory, payment, publisher);
}
```

Ở đây không cần tạo stub “để cho đủ phần Arrange”. Không có stubbing là hoàn toàn hợp lệ khi mục tiêu là chứng minh SUT từ chối trước khi sử dụng phụ thuộc.

### Ca lỗi từ cổng thanh toán

Với mã sản xuất ở ví dụ, khi `charge(...)` ném ngoại lệ thì `publish(...)` không được gọi. Viết thêm:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@Test
void doesNotPublishReceiptWhenPaymentFails() {
    // Arrange
    when(inventory.hasStock("BOOK-01", 2)).thenReturn(true);
    when(payment.charge("ORD-07", 300_000L))
            .thenThrow(new IllegalStateException("Payment unavailable"));

    // Act + Assert: lỗi được truyền ra cho bên gọi.
    assertThrows(
            IllegalStateException.class,
            () -> sut.checkout("ORD-07", "BOOK-01", 2, 150_000L));

    // Assert: không phát biên lai của giao dịch thất bại.
    verifyNoInteractions(publisher);
}
```

Đây là minh họa cho hợp đồng của implementation hiện tại, **không khẳng định đây là cơ chế xử lý thanh toán hoàn chỉnh**. Test cố ý không verify các lời gọi tính toán nội bộ. Trọng tâm là quy tắc quan sát được: thất bại khi thanh toán không được phát biên lai thành công.

## 7. Đặt tên test để diễn đạt Given–When–Then

Tên test nên diễn đạt hành vi theo ngôn ngữ nghiệp vụ. Hai kiểu phổ biến:

| Kiểu tên | Ví dụ | Điểm mạnh |
| --- | --- | --- |
| `method_condition_expectedResult` | `checkout_outOfStock_throwsAndDoesNotCharge` | Dễ tìm theo phương thức và nhánh. |
| `givenCondition_whenAction_thenOutcome` | `givenOutOfStock_whenCheckingOut_thenDoesNotChargeOrPublish` | Rõ điều kiện, hành động, kết quả. |
| Câu mô tả tự nhiên | `doesNotPublishReceiptWhenPaymentFails` | Gọn, tập trung vào ý nghĩa. |

Tránh tên mơ hồ như `testCheckout`, `shouldWork` hay `testCase2`. Khi fail, tên test nên đủ thông tin để đoán yêu cầu nào bị vi phạm mà không cần mở code ngay.

Không nhất thiết phải thêm ba comment `// Arrange`, `// Act`, `// Assert` trong mọi test ngắn. Khoảng trắng và cách chia khối có thể đủ rõ. Khi test bắt đầu dài, comment ba phần là công cụ tổ chức hữu ích.

## 8. Những điểm dễ sai khi viết bài test đầu tiên

### 8.1. Mock chính SUT

Ví dụ **không kiểm tra logic thật**:

```java
CheckoutService sut = org.mockito.Mockito.mock(CheckoutService.class);
when(sut.checkout("ORD-07", "BOOK-01", 2, 150_000L))
        .thenReturn("TX-101");

assertEquals(
        "TX-101", sut.checkout("ORD-07", "BOOK-01", 2, 150_000L));
```

Test này chỉ chứng minh Mockito trả giá trị đã stub; nó không chạy quy tắc kiểm tra kho, tính tổng hay gửi biên lai. Hãy dùng **SUT thật** và mock những collaborator cần cô lập.

### 8.2. Đặt nhiều hành động không liên quan vào cùng một test

Một test gọi `checkout` ba lần cho ba tình huống khác nhau rồi kiểm tra hàng loạt kết quả khiến khó biết nhánh nào fail và stubbing nào phục vụ điều gì. Hãy tách thành các test độc lập như “đủ hàng”, “hết hàng”, “sai số lượng”, “thanh toán lỗi”. Một test có thể có nhiều assert nếu chúng cùng xác nhận **một hành vi**.

### 8.3. Kiểm tra từng bước nội bộ thay vì hợp đồng

Ví dụ ép `verify(inventory, times(1)).hasStock(...)` trong mọi test, kiểm tra thứ tự mọi lời gọi hoặc bắt buộc `verifyNoMoreInteractions(...)` với mọi mock sẽ khiến refactor nhỏ làm test đỏ dù hành vi nghiệp vụ không đổi. Chỉ dùng `times(1)` hoặc `InOrder` khi số lần/thứ tự **thật sự thuộc hợp đồng**; ví dụ cấm thu tiền hai lần hoặc phải thanh toán thành công trước khi phát biên lai.

### 8.4. Dùng matcher quá rộng, làm yếu Assert

`verify(payment).charge(anyString(), anyLong())` chỉ chứng minh có yêu cầu thu tiền, không phát hiện sai đơn hàng hoặc sai số tiền. Nếu hợp đồng yêu cầu đúng giá trị, hãy dùng giá trị cụ thể hoặc `eq(...)`:

```java
verify(payment).charge("ORD-07", 300_000L);
```

Khi dùng matcher cho một đối số trong cùng lời gọi Mockito, các đối số còn lại cũng phải dùng matcher. Ví dụ `charge(eq("ORD-07"), anyLong())` hợp lệ; `charge("ORD-07", anyLong())` không hợp lệ. `anyString` và `anyLong` là các phương thức từ `org.mockito.ArgumentMatchers`; `eq` cũng vậy. Matcher là công cụ so khớp đối số, không phải loại test double.

### 8.5. Trộn Arrange và Assert

Đừng giấu `when(...).thenReturn(...)` ở nửa sau test chỉ để làm một `verify` nào đó thành công. Mọi phản hồi cần thiết để SUT đi qua nhánh kiểm thử nên được chuẩn bị trước Act. Assert phải dựa trên kết quả của **hành vi vừa thực thi**, không phải kết quả của một hành vi mới chạy ngay trong giai đoạn xác minh.

### 8.6. Tạo nhiều stubbing không cần thiết

Nếu test đang kiểm tra số lượng `0` bị từ chối ngay từ đầu, không cần stub tồn kho hay thanh toán. Stubbing thừa vừa che mục tiêu, vừa có thể bị Mockito strict stubbing cảnh báo vì không sử dụng. Chỉ cấu hình các phản hồi mà test thực sự cần.

## 9. Quy trình ngắn để tự viết một test mới

Trước khi gõ `when(...)` hay `verify(...)`, hãy làm lần lượt:

1. **Viết một câu kết quả kỳ vọng**: “Khi hết hàng thì không thu tiền và không phát biên lai.”
2. **Chọn SUT thật** và liệt kê các collaborator. Phụ thuộc thuần, nhanh, xác định có thể dùng thật; cổng mạng/DB/I/O thường cần test double trong unit test.
3. **Lập Given/Arrange**: xác định dữ liệu đầu vào và stub vừa đủ để tạo nhánh. Không cần stub toàn bộ collaborator.
4. **Chọn When/Act**: một hành động trọng tâm trên SUT. Đặt kết quả vào biến nếu cần kiểm tra.
5. **Viết Then/Assert**: ưu tiên kết quả trả về/ngoại lệ/trạng thái; thêm verify khi tương tác có ý nghĩa nghiệp vụ.
6. **Đọc lại như một câu chuyện**: nếu đổi cách triển khai nội bộ mà kết quả nghiệp vụ giữ nguyên, test có tiếp tục đúng không?

Mẫu phác thảo:

```java
@Test
void behaviorUnderCondition() {
    // Arrange / Given
    // Dữ liệu, SUT thật, stubbing cần thiết.

    // Act / When
    // Gọi một hành vi của SUT.

    // Assert / Then
    // Kiểm tra kết quả và các tương tác nghiệp vụ quan trọng.
}
```

Mẫu này là **khung ý tưởng**, cần thay comment bằng mã test thật; không phải mục tiêu cuối cùng của bài kiểm thử.

## 10. Tự kiểm tra

**Câu 1.** Với kịch bản “Sản phẩm hết hàng; khi checkout thì không được thu tiền”, viết Given, When, Then bằng lời.

**Gợi ý:** Given `inventory.hasStock(...)` trả `false`; When gọi `sut.checkout(...)`; Then có `IllegalStateException` và `payment`, `publisher` không nhận tương tác.

**Câu 2.** Trong đoạn `when(payment.charge(...)).thenReturn("TX-101")`, đâu là Arrange? `verify(payment).charge(...)` nằm ở đâu?

**Gợi ý:** `when(...).thenReturn(...)` thuộc **Arrange/Given** vì quy định phản hồi của môi trường; `verify(...)` thuộc **Assert/Then** vì kiểm tra tương tác đã xảy ra.

**Câu 3.** Test gọi `sut.checkout(...)` hai lần, lần đầu đủ hàng, lần sau hết hàng, rồi kiểm tra kết quả cả hai. Bạn sẽ sửa cấu trúc thế nào?

**Gợi ý:** Tách thành hai phương thức test độc lập với tên và setup riêng. Khi fail sẽ dễ xác định chính xác hợp đồng nào hỏng.

**Câu 4.** Một test kiểm tra chính xác mã giao dịch được trả, nhưng không kiểm tra khoản tiền phải thu. Nó đã đủ để bảo vệ quy tắc “khách thanh toán đúng tổng tiền” chưa?

**Gợi ý:** **Chưa.** Cần kiểm tra đối số `amountVnd` truyền vào cổng thanh toán, ví dụ `verify(payment).charge("ORD-07", 300_000L)`. Đây là tương tác nghiệp vụ đáng kiểm tra, khác với việc verify mọi lời gọi nội bộ.

**Câu 5.** Có bắt buộc dùng `BDDMockito.given(...)` để viết test theo Given–When–Then không?

**Gợi ý:** **Không.** GWT là cách diễn đạt hành vi và cấu trúc test. Có thể dùng `when(...).thenReturn(...)` của Mockito cùng comment `Given/When/Then` hoặc dùng `BDDMockito` nếu muốn cú pháp đồng nhất.

## Ghi nhớ

**Arrange–Act–Assert** và **Given–When–Then** đều hướng tới một bài test dễ đọc: **chuẩn bị bối cảnh → thực hiện một hành vi thật → kiểm tra điều đáng quan tâm**. Mockito hỗ trợ dựng collaborator ở phần Arrange và xác minh tác dụng phụ ở phần Assert; JUnit hỗ trợ các assertion như `assertEquals` và `assertThrows`. Giữ test tập trung vào hợp đồng hành vi, stubbing vừa đủ và verify có chủ đích để bài test vẫn hữu ích sau khi refactor.
