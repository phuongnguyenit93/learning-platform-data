# Quy tắc dùng matcher cho toàn bộ danh sách tham số

## 1. Quy tắc cốt lõi của Mockito

Trong unit test Java, ta dùng **Mockito** tạo mock cho cộng tác viên như repository, API client hay cổng thanh toán. **Argument matcher** xác định lời gọi nào được áp dụng stubbing hoặc được coi là khớp khi `verify(...)`. Một số matcher phổ biến là `anyString()`, `anyInt()`, `eq(...)` và `argThat(...)`.

**Quy tắc bắt buộc:** nếu đã sử dụng **một matcher** cho một đối số của lời gọi phương thức mock, **mọi đối số khác trong cùng lời gọi phương thức đó cũng phải được truyền bằng matcher**.

Ví dụ, một cổng dự trữ hàng có ba tham số:

~~~java
interface StockPort {
    boolean reserve(String sku, int quantity, String warehouse);
}
~~~

Stubbing **đúng**:

~~~java
when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
    .thenReturn(true);
~~~

Stubbing **sai**:

~~~java
// SAI: đã dùng anyInt(), nhưng "BOOK-7" và "HCM" là literal.
when(stock.reserve("BOOK-7", anyInt(), "HCM"))
    .thenReturn(true);
~~~

Đoạn sai có thể **biên dịch**, nhưng Mockito sẽ báo `InvalidUseOfMatchersException` khi thực thi vì số matcher được ghi nhận không tương ứng với các đối số của lời gọi. Thông báo thường có dạng *3 matchers expected, 1 recorded*, trong ngữ cảnh lời gọi ba tham số này.

**Cách sửa:** giữ những điều kiện chính xác bằng `eq(...)` và dùng matcher cho tham số cần chấp nhận nhiều giá trị:

~~~java
when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
    .thenReturn(true);
~~~

Quy tắc áp dụng cho **một lời gọi phương thức cụ thể**, không bắt buộc tất cả phương thức khác trong test đều dùng matcher. Nếu **không dùng matcher nào**, truyền toàn bộ giá trị cụ thể là hợp lệ:

~~~java
when(stock.reserve("BOOK-7", 2, "HCM"))
    .thenReturn(true);  // ĐÚNG: tất cả là giá trị cụ thể.
~~~

## 2. Vì sao phải dùng matcher cho toàn bộ đối số?

Mockito lưu thông tin matcher thông qua cơ chế đăng ký matcher trong quá trình đánh giá biểu thức Java. Các hàm `anyInt()` hoặc `eq("HCM")` **không trả về một đối tượng predicate để truyền trực tiếp làm tham số của phương thức**. Chúng đăng ký điều kiện đối sánh và trả một giá trị giả phù hợp kiểu để biểu thức Java có thể biên dịch.

Khi lời gọi mock xảy ra, Mockito lấy các matcher đã đăng ký và đối chiếu với danh sách đối số. Nếu một tham số dùng matcher còn các tham số khác được truyền thẳng bằng literal, Mockito không thể xem đó là một danh sách matcher đầy đủ cho lời gọi. Nó phát hiện cấu hình không hợp lệ và ném lỗi.

Hình dung lời gọi có ba đối số:

| Vị trí | Sai: trộn literal với matcher | Đúng: mọi vị trí là matcher |
| --- | --- | --- |
| `sku` | `"BOOK-7"` | `eq("BOOK-7")` |
| `quantity` | `anyInt()` | `anyInt()` |
| `warehouse` | `"HCM"` | `eq("HCM")` |
| Kết quả | `InvalidUseOfMatchersException` | Stubbing hoặc verification hợp lệ |

Đây là quy tắc của Mockito, **không phải quy tắc cú pháp của Java**; vì vậy lỗi thường chỉ xuất hiện lúc chạy test. Ngoài ra, matcher phải được dùng trực tiếp trong ngữ cảnh Mockito hỗ trợ, chẳng hạn `when(mock.method(...))`, `verify(mock).method(...)`, hoặc `doReturn(...).when(mock).method(...)`. Đừng tính toán trước giá trị matcher để đưa vào biến rồi truyền sau.

## 3. Ví dụ JUnit 5 tự chứa: xác nhận đúng SKU, số lượng và kho

Xét một chức năng đặt hàng: `CheckoutService` chỉ xác nhận đơn khi `StockPort.reserve(...)` thành công. Nếu số lượng không hợp lệ, service phải từ chối trước khi gọi kho. **Service là đối tượng thật được kiểm thử**, còn `StockPort` là mock.

Ví dụ sử dụng Java 17, JUnit Jupiter và Mockito. Với Maven, các dependency kiểm thử có thể là:

~~~xml
<dependency>
    <groupId>org.junit.jupiter</groupId>
    <artifactId>junit-jupiter</artifactId>
    <version>5.11.4</version>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.mockito</groupId>
    <artifactId>mockito-junit-jupiter</artifactId>
    <version>5.15.2</version>
    <scope>test</scope>
</dependency>
~~~

Đây là phiên bản minh họa được ghim; dự án thực tế nên tuân theo phiên bản do build quản lý và sử dụng test runner hỗ trợ JUnit Platform.

Tạo file `src/test/java/demo/AllArgumentsMatcherTest.java`:

~~~java
package demo;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class AllArgumentsMatcherTest {

    record CheckoutRequest(String sku, int quantity, String warehouse) {}

    interface StockPort {
        boolean reserve(String sku, int quantity, String warehouse);
    }

    static final class CheckoutService {
        private final StockPort stock;

        CheckoutService(StockPort stock) {
            this.stock = stock;
        }

        String checkout(CheckoutRequest request) {
            if (request.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "Số lượng phải lớn hơn 0");
            }
            boolean reserved = stock.reserve(
                request.sku(), request.quantity(), request.warehouse());
            if (!reserved) {
                throw new IllegalStateException("Không đủ hàng");
            }
            return "CONFIRMED";
        }
    }

    @Mock
    StockPort stock;

    @Test
    void allowsValidOrderAndPassesCorrectArguments() {
        // Arrange: matcher cho cả ba tham số của reserve.
        when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
            .thenReturn(true);
        CheckoutService service = new CheckoutService(stock);

        // Act: chạy logic thật.
        String result = service.checkout(
            new CheckoutRequest("BOOK-7", 2, "HCM"));

        // Assert: kết quả và dữ liệu gửi tới kho đều đúng.
        assertEquals("CONFIRMED", result);
        verify(stock).reserve(eq("BOOK-7"), eq(2), eq("HCM"));
    }

    @Test
    void rejectsInvalidQuantityWithoutCallingStock() {
        CheckoutService service = new CheckoutService(stock);

        assertThrows(IllegalArgumentException.class,
            () -> service.checkout(
                new CheckoutRequest("BOOK-7", 0, "HCM")));

        verifyNoInteractions(stock);
    }

    @Test
    void rejectsOrderWhenReservationFails() {
        // Không dùng matcher nào: các đối số cụ thể đều hợp lệ.
        when(stock.reserve("BOOK-7", 9, "HCM"))
            .thenReturn(false);
        CheckoutService service = new CheckoutService(stock);

        assertThrows(IllegalStateException.class,
            () -> service.checkout(
                new CheckoutRequest("BOOK-7", 9, "HCM")));

        verify(stock).reserve("BOOK-7", 9, "HCM");
    }
}
~~~

Đọc ba test theo hành vi:

1. **Đặt hàng thành công:** `when(...)` cho phép mọi số lượng kiểu `int` trong stub nhưng giữ cố định SKU và kho; `verify(...)` sau đó kiểm tra chính xác số lượng `2` mà service đã truyền. Điều kiện matcher trong stubbing và verification **không buộc phải giống nhau**.
2. **Số lượng không hợp lệ:** service tự từ chối trước khi đến kho; `verifyNoInteractions(stock)` xác nhận không có tác động qua cổng này.
3. **Kho từ chối:** toàn bộ đối số cụ thể đều hợp lệ trong `when(...)` và `verify(...)`; không cần `eq(...)` nếu không sử dụng matcher ở lời gọi đó.

Chạy tại dự án Maven đã có plugin Surefire tương thích JUnit Jupiter:

~~~powershell
mvn -Dtest=AllArgumentsMatcherTest test
~~~

Kết quả kỳ vọng của mã ví dụ là **3 test chạy, 0 failures, 0 errors**. Việc `StockPort` là mock giúp unit test không mở kết nối database thật; một test tích hợp khác mới chứng minh adapter tồn kho đáp ứng hợp đồng thật.

## 4. `eq(...)`: cách giữ giá trị cố định trong một lời gọi có matcher

`eq(expected)` là matcher kiểm tra **bằng nhau theo ngữ nghĩa `equals(...)`** của đối tượng, hoặc giá trị của kiểu nguyên thủy. Nó phù hợp khi muốn một số đối số chính xác trong khi các đối số khác linh hoạt:

~~~java
when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
    .thenReturn(true);

verify(stock).reserve(eq("BOOK-7"), eq(2), eq("HCM"));
~~~

Cũng có thể giữ **mọi** giá trị cụ thể mà không cần matcher:

~~~java
verify(stock).reserve("BOOK-7", 2, "HCM");
~~~

Chọn cách dễ đọc nhất cho mục đích test. Nếu cần kiểm tra **đúng cùng một instance** thay vì bằng nhau theo `equals`, Mockito có `same(instance)`, nhưng chỉ dùng khi định danh đối tượng (identity) thật sự là một phần hợp đồng.

## 5. Từ `any()` đến matcher theo kiểu và xử lý `null`

Các matcher có ý nghĩa khác nhau. Chọn đúng matcher giúp test phản ánh đầu vào hợp lệ:

| Matcher | Phạm vi thường dùng | Lưu ý |
| --- | --- | --- |
| `any()` | Đối số tham chiếu bất kỳ, có thể gồm `null`. | Rất rộng; đôi khi che lỗi truyền sai dữ liệu. |
| `anyString()` | Chuỗi khác `null`. | Không khớp `null`. |
| `anyInt()` | Giá trị `int` bất kỳ, hoặc `Integer` không `null`. | Với `Integer`, không khớp `null`. |
| `any(MyType.class)` | Instance không `null` của `MyType`. | Kiểm tra kiểu và loại trừ `null`. |
| `eq(value)` | Giá trị bằng với `value`. | Hữu ích khi kết hợp với matcher khác. |
| `isNull()`, `notNull()` | Giá trị `null` hoặc khác `null`. | Dùng cho tham số tham chiếu. |
| `nullable(MyType.class)` | `null` hoặc một instance của `MyType`. | Chỉ dùng khi `null` thật sự thuộc hợp đồng. |
| `argThat(predicate)` | Điều kiện tùy chỉnh cho tham số tham chiếu. | Predicate nên xử lý `null` an toàn. |

Ví dụ một cổng có mã chiến dịch **có thể vắng mặt**:

~~~java
interface DiscountPort {
    boolean eligible(String sku, String campaignCode);
}

DiscountPort discounts = mock(DiscountPort.class);

when(discounts.eligible(eq("BOOK-7"), isNull()))
    .thenReturn(true);

when(discounts.eligible(eq("BOOK-8"), nullable(String.class)))
    .thenReturn(false);
~~~

Ở đây **cả hai tham số** trong mỗi lời gọi stubbing đều là matcher. `isNull()` phù hợp khi muốn đúng trường hợp không có mã chiến dịch; `nullable(String.class)` phù hợp khi muốn khớp cả `null` lẫn chuỗi. Nếu hợp đồng cấm `null`, đừng dùng matcher bao gồm `null` cho tiện.

Với phương thức chỉ có **một tham số**, dùng một matcher là đủ vì nó đã bao trọn danh sách tham số:

~~~java
when(repository.findById(anyString())).thenReturn(user);
~~~

Đoạn trên minh họa cú pháp; giả định `repository` và `user` đã được khai báo trong test có cổng phù hợp.

## 6. `argThat(...)` và matcher cho kiểu nguyên thủy

`argThat(...)` phù hợp khi điều kiện đầu vào mang ý nghĩa nghiệp vụ, ví dụ mã SKU phải thuộc một nhóm nhất định:

~~~java
when(stock.reserve(
        argThat(sku -> sku != null && sku.startsWith("BOOK-")),
        intThat(quantity -> quantity > 0 && quantity <= 10),
        eq("HCM")))
    .thenReturn(true);
~~~

Ở đây `argThat(...)` kiểm tra chuỗi theo tiền tố, `intThat(...)` kiểm tra số lượng nằm trong phạm vi, `eq(...)` giữ đúng kho. **Cả ba đối số** của `reserve` đều có matcher.

Với tham số primitive `int`, ưu tiên matcher dành riêng cho primitive như `intThat(...)` nếu cần predicate. Một số cách dùng `argThat(...)` không có kiểu rõ ràng có thể trả giá trị giả `null` rồi bị Java **unbox** sang `int`, dẫn tới `NullPointerException` ngay lúc thiết lập stubbing, thay vì lỗi nghiệp vụ cần kiểm tra.

Một predicate phức tạp có thể khiến test dễ vỡ vì nó kiểm tra quá nhiều thuộc tính không thuộc hợp đồng. Nếu chỉ cần xác nhận `quantity == 2` thì `eq(2)` dễ hiểu hơn `intThat(q -> q == 2)`.

## 7. Quy tắc cũng áp dụng cho `verify`, `never` và captor

Không chỉ `when(...)`, tất cả các lời gọi có matcher trong việc xác nhận tương tác đều chịu cùng quy tắc:

~~~java
// ĐÚNG: các đối số đều là matcher.
verify(stock).reserve(eq("BOOK-7"), anyInt(), eq("HCM"));

// ĐÚNG: kiểm tra không có lời gọi khớp cả ba điều kiện.
verify(stock, never())
    .reserve(eq("BOOK-7"), anyInt(), eq("HCM"));

// SAI: chỉ tham số đầu là matcher, hai tham số sau là literal.
// verify(stock).reserve(eq("BOOK-7"), 2, "HCM");
~~~

`ArgumentCaptor.capture()` cũng tham gia cơ chế đăng ký matcher. Khi dùng captor cho một tham số, các tham số còn lại của cùng lời gọi cần `eq(...)` hoặc matcher thích hợp:

~~~java
ArgumentCaptor<String> skuCaptor =
    ArgumentCaptor.forClass(String.class);

verify(stock).reserve(
    skuCaptor.capture(), eq(2), eq("HCM"));

assertEquals("BOOK-7", skuCaptor.getValue());
~~~

Đoạn captor là cách **thay thế** cho verification trong test thành công, không cần thêm cả hai vào cùng test nếu chỉ muốn xác nhận một tương tác. Với dữ liệu cần kiểm tra nhiều thuộc tính (ví dụ một object `Order`), captor hữu ích hơn; với một chuỗi cụ thể, `eq("BOOK-7")` thường là đủ.

`InOrder.verify(...)`, `BDDMockito.then(mock).should()` và `doReturn(...).when(mock).method(...)` cũng dùng cơ chế matcher khi nhận đối số; không có ngoại lệ “trộn literal” riêng cho các cú pháp này.

## 8. Những cách dùng matcher sai ngoài việc trộn đối số

### Đừng giữ kết quả matcher để dùng như dữ liệu thật

~~~java
// SAI: anyString() không sinh một SKU hợp lệ ngẫu nhiên.
// String sku = anyString();
// CheckoutRequest request = new CheckoutRequest(sku, 2, "HCM");
~~~

Matcher chỉ có ý nghĩa trong lời gọi mà Mockito đang stubbing hoặc verifying. Dùng nó để tạo dữ liệu cho service thật là sai mục đích, vì hàm matcher trả giá trị giả và để lại thông tin đối sánh ở nơi không phù hợp.

### Đừng dùng matcher như giá trị trả về

~~~java
// SAI: anyString() không phải giá trị để mock trả cho ứng dụng.
// when(mockedLabel.get()).thenReturn(anyString());
~~~

`thenReturn(...)` cần một **giá trị test cụ thể** đúng kiểu, chẳng hạn `"BOOK-7"`. Các matcher thuộc phần **tham số của lời gọi được stub**, không thay cho dữ liệu trả về.

### Đừng để literal bị thay thế bằng matcher quá rộng

~~~java
when(stock.reserve(anyString(), anyInt(), anyString()))
    .thenReturn(true);
~~~

Đoạn trên hợp lệ về Mockito nhưng có thể **quá rộng**: nếu service gửi nhầm kho hoặc SKU, stub vẫn trả thành công. Hãy giữ `eq("HCM")` hoặc `eq("BOOK-7")` khi các giá trị này thuộc hợp đồng cần kiểm tra. Có thể dùng `verify(...)` để xác nhận dữ liệu thực tế được truyền qua ranh giới.

## 9. Chẩn đoán `InvalidUseOfMatchersException`

Khi gặp `org.mockito.exceptions.misusing.InvalidUseOfMatchersException`, kiểm tra:

1. **Đếm số tham số của lời gọi mock** đang bị stub hoặc verify. Có matcher nào xuất hiện trong lời gọi đó không?
2. Nếu có matcher, **mọi tham số** của chính lời gọi ấy đã được bọc bằng matcher chưa? Đối với literal cần giữ chính xác, dùng `eq(...)`.
3. Có matcher nào được gọi **ngoài** `when`, `verify` hoặc cú pháp Mockito hỗ trợ, chẳng hạn khi tạo request thật hoặc truyền làm dữ liệu `thenReturn` không?
4. Có nhầm overload hoặc phương thức nhận `varargs` không? Với overload, matcher có kiểu rõ ràng có thể giúp compiler chọn đúng phương thức. Với `varargs`, cách đối sánh từng phần tử so với toàn bộ mảng phụ thuộc kiểu matcher và phiên bản Mockito; hãy thiết kế stub theo đúng chữ ký đang gọi.
5. Có dùng `argThat(...)` cho primitive rồi bị unboxing `null` không? Xem lại matcher chuyên biệt như `intThat(...)`.

Ví dụ chuyển sai thành đúng:

~~~java
// Sai: 3 tham số nhưng chỉ đăng ký 1 matcher.
// when(stock.reserve("BOOK-7", anyInt(), "HCM"))
//     .thenReturn(true);

// Đúng: cả 3 tham số dùng matcher.
when(stock.reserve(eq("BOOK-7"), anyInt(), eq("HCM")))
    .thenReturn(true);

// Cũng đúng: không có matcher nào.
when(stock.reserve("BOOK-7", 2, "HCM"))
    .thenReturn(true);
~~~

Thông điệp `InvalidUseOfMatchersException` khác với `Wanted but not invoked` (không có lời gọi như mong đợi khi verify) và `PotentialStubbingProblem` (lời gọi không khớp stub trong một số cấu hình strictness). Đừng sửa lỗi matcher bằng cách tắt strict stubbing; hãy sửa cách truyền matcher trong lời gọi.

## 10. Kiểm thử tương tác vừa đủ để tránh test dễ vỡ

Quy tắc mọi tham số dùng matcher bảo đảm Mockito hiểu điều kiện đối sánh, nhưng **không tự bảo đảm điều kiện đó đúng về nghiệp vụ**. Một test tốt cần xác định giá trị nào thật sự quan trọng:

- **Giá trị phải chính xác:** mã hàng, ID người dùng, kho nguồn, số tiền hoặc quyền hạn. Dùng `eq(...)`, literal toàn bộ, hoặc captor nếu cần xem dữ liệu phức tạp.
- **Giá trị có thể thay đổi nhưng phải hợp lệ:** mã phát sinh, số lượng nằm trong khoảng hoặc đối tượng thỏa một điều kiện. Dùng `anyXxx()` hoặc `argThat(...)` có điều kiện rõ.
- **Tương tác cần kiểm tra:** ghi dữ liệu đúng khi thành công, không gửi thông báo khi thất bại, hoặc giới hạn số lần gọi nếu hợp đồng có giới hạn.
- **Chi tiết không cần khóa vào test:** getter, helper nội bộ, các lời gọi thuần túy về cấu trúc hoặc thứ tự không phải hợp đồng. Tránh xác minh mọi tương tác chỉ để tăng số assertion.

Khi adapter thật có validation, giao dịch hoặc giao thức riêng, mock chỉ chứng minh **hành vi của service dưới giả định test dựng lên**. Để kiểm tra repository, database hoặc HTTP client thật, vẫn cần integration test phù hợp; matcher đúng cú pháp không thay thế kiểm thử hợp đồng.

## 11. Bài luyện tập

Với `AllArgumentsMatcherTest`, thực hiện các thử nghiệm riêng biệt:

1. Trong test thành công, đổi stub thành `stock.reserve("BOOK-7", anyInt(), "HCM")` và chạy lại. Giải thích vì sao Mockito báo lỗi. Khôi phục bằng `eq("BOOK-7")` và `eq("HCM")`.
2. Thay `anyInt()` thành `eq(2)`; test với số lượng 2 vẫn đúng. Đổi request thành số lượng 3 và quan sát khác biệt giữa **không khớp stub** và **đã khớp nhưng kho từ chối**.
3. Thử dùng `anyString()` cho kho rồi đổi `"HCM"` thành `"DN"`. Stub vẫn có thể cho thành công. Chọn lại matcher để test phát hiện kho không đúng nếu đó là yêu cầu nghiệp vụ.
4. Viết một test mới dùng `argThat(s -> s != null && s.startsWith("BOOK-"))` cho SKU, `intThat(n -> n > 0)` cho số lượng và `eq("HCM")` cho kho. Đảm bảo cả ba tham số đều có matcher.
5. Thử `ArgumentCaptor<String>` thay cho `eq("BOOK-7")` ở `verify`, giữ hai tham số còn lại dưới dạng `eq(...)`. Kiểm tra giá trị capture có đúng SKU.

**Ghi nhớ:** **nếu một tham số dùng matcher, mọi tham số khác trong cùng lời gọi mock cũng phải dùng matcher**. `eq(...)` là cách giữ literal khi kết hợp với `anyXxx()` hoặc `argThat(...)`; dùng toàn bộ literal cũng hoàn toàn hợp lệ. Khi áp dụng quy tắc này cho `when`, `verify` và `ArgumentCaptor`, hãy tiếp tục chọn điều kiện đối sánh dựa trên hợp đồng nghiệp vụ để unit test rõ ràng, chính xác và ít vỡ khi refactor.
