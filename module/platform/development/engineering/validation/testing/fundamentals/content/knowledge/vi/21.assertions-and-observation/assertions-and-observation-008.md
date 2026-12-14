# Phân biệt assertion của framework với từ khóa assert trong Java

Một tester viết test cho hàm tính phí và muốn xác minh kết quả phải bằng 125.000 đồng. Trong test, họ viết câu lệnh Java `assert actual == 125_000;`. Test chạy trên máy cá nhân và pass. Nhưng trên pipeline, một lỗi tính phí xuất hiện mà test vẫn pass. Nguyên nhân là Java có thể tắt các câu lệnh `assert` khi chạy nếu không bật tùy chọn assertions. Khi bị tắt, biểu thức điều kiện không được đánh giá và test không thực hiện phép kiểm tra mà người viết tưởng rằng mình đã tạo.

Trong cùng dự án, thư viện JUnit cung cấp các phương thức như `assertEquals`, `assertTrue` và `assertThrows`. Những phương thức này là assertion của framework kiểm thử. Chúng được gọi khi test chạy và báo thất bại nếu kết quả không thỏa điều kiện. Chúng không phụ thuộc vào tùy chọn bật Java assertions của JVM.

Hai cách dùng có tên gần giống nhau nhưng thuộc hai cơ chế khác nhau. **Từ khóa `assert` là một cấu trúc của ngôn ngữ Java, có thể bị vô hiệu hóa khi chạy. Assertion của framework là API kiểm thử được gọi trong test để so sánh actual với expected và báo kết quả.** Nhầm lẫn hai cơ chế có thể tạo ra test không kiểm tra gì nhưng vẫn được báo pass.

Bài học thuộc chương **Assertion và quan sát** của mô-đun **VALIDATION_TESTING_FUNDAMENTALS**. Nội dung tập trung vào sự khác nhau về cú pháp, thời điểm thực thi, mục đích và cách báo lỗi; cách dùng Java assertion để kiểm tra bất biến nội bộ; cách dùng JUnit assertions để kiểm chứng hành vi; và cách bảo đảm test thực sự thực thi các phép kiểm tra cần thiết.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích assertion trong kiểm thử và phân biệt khái niệm assertion với các cơ chế cụ thể.
2. Nhận diện từ khóa `assert` của Java và các assertion API của framework như JUnit.
3. Mô tả khi nào Java assertion được thực thi, khi nào bị bỏ qua và cách bật bằng tùy chọn JVM.
4. Dùng Java assertion để kiểm tra bất biến nội bộ trong code khi phù hợp.
5. Dùng JUnit assertions để kiểm tra expected result, exception, nhiều điều kiện và giá trị có tolerance.
6. Tránh dùng Java `assert` để xác thực input hoặc thay thế assertion của framework trong test.
7. Chọn thông báo lỗi và bằng chứng đủ rõ để chẩn đoán khi assertion thất bại.
8. Phân biệt assertion failure, exception ngoài dự kiến và test không được thực thi.
9. Review cấu hình chạy test để phát hiện trường hợp Java assertions bị tắt hoặc test framework không chạy.

## 2. Assertion trong kiểm thử là gì?

**Assertion** là một mệnh đề có thể đánh giá được, dùng để khẳng định một điều kiện phải đúng tại một điểm trong chương trình hoặc trong phép kiểm thử. Nếu điều kiện không đúng, assertion báo rằng một giả định hoặc expected result đã bị vi phạm.

Ví dụ:

- Tổng tiền của đơn hàng phải bằng expected total.
- Người dùng chưa xác thực không được nhận access token.
- Sau khi thanh toán thành công, booking phải ở trạng thái CONFIRMED.
- Hàm parse phải từ chối định dạng ngày không hợp lệ.
- Một callback lặp không được tạo thêm giao dịch logic.

Assertion giúp biến mục tiêu kiểm thử thành điều kiện có thể đánh giá. Một test có các bước thao tác nhưng không kiểm tra kết quả có thể chỉ chứng minh rằng chương trình đã chạy qua các bước, chứ chưa chứng minh hành vi đúng.

### 2.1. Assertion và expected result

Expected result là kết quả hoặc hành vi được mong đợi theo test basis. Assertion là phép kiểm tra được thực hiện để đối chiếu actual result với expected result hoặc một property.

Ví dụ:

| Thành phần | Nội dung |
|---|---|
| Test objective | Xác minh mã giảm giá không làm giảm phí giao hàng |
| Test data | Tiền hàng 800.000đ, phí giao 30.000đ, giảm 10% tiền hàng |
| Expected result | Giảm 80.000đ, tổng tiền 750.000đ |
| Actual result | Ứng dụng trả tổng tiền 747.000đ |
| Assertion | Kiểm tra actual total bằng 750.000đ |
| Kết quả | Assertion thất bại vì actual khác expected |

Expected phải có căn cứ từ requirement, business rule, API contract hoặc oracle đáng tin. Assertion chỉ thực hiện phép so sánh; nó không tự làm cho expected trở nên đúng.

### 2.2. Assertion không đồng nghĩa với log

Log ghi lại sự kiện hoặc dữ liệu để quan sát và điều tra. Assertion quyết định một điều kiện có được đáp ứng hay không.

Ví dụ:

- Log: payment status=DECLINED.
- Assertion: kết quả checkout phải là PAYMENT_FAILED.
- Log: session created for user 123.
- Assertion: session không được tạo khi tài khoản bị khóa.

Một test có log nhưng không có assertion có thể kết thúc mà không phát hiện sai lệch. Ngược lại, assertion có thể báo fail nhưng thiếu log hoặc context khiến việc tìm nguyên nhân khó khăn. Test tốt thường kết hợp kiểm tra có mục tiêu với bằng chứng đủ dùng.

## 3. Hai cơ chế khác nhau: Java assert và framework assertion

Java có từ khóa `assert` trong ngôn ngữ. Các framework kiểm thử như JUnit cung cấp phương thức assertion riêng. Cả hai đều có thể làm chương trình báo lỗi khi điều kiện sai, nhưng cách vận hành và mục đích khác nhau.

| Tiêu chí | Từ khóa `assert` của Java | Assertion của framework |
|---|---|---|
| Bản chất | Cấu trúc ngôn ngữ Java | API/thư viện kiểm thử |
| Cú pháp | `assert condition;` | `assertEquals(expected, actual);` |
| Mục đích chính | Kiểm tra giả định/bất biến trong code | Kiểm tra kết quả test theo expected hoặc property |
| Có thể bị tắt bằng JVM? | Có | Không phụ thuộc cờ Java assertions |
| Khi điều kiện sai | Ném `AssertionError` nếu assertions được bật | Ném lỗi assertion của framework; runner đánh dấu test thất bại |
| Thông tin chẩn đoán | Thường cần tự cung cấp detail | Thường có expected, actual và overload thông báo |
| Vị trí dùng điển hình | Code ứng dụng để kiểm tra invariant nội bộ | Test method |
| Có nên dùng để validate input bên ngoài? | Không | Có thể kiểm tra input trong test; validation của ứng dụng vẫn cần logic nghiệp vụ rõ ràng |

### 3.1. Nhìn vào cú pháp để nhận biết

Java language assertion:

~~~java
assert total >= 0 : "total must not be negative";
~~~

Framework assertion với JUnit:

~~~java
assertEquals(125_000, actualTotal);
assertTrue(order.isConfirmed());
assertNotNull(response.getBody());
~~~

Trong ví dụ đầu, `assert` là từ khóa của Java. Trong các ví dụ sau, `assertEquals`, `assertTrue` và `assertNotNull` là các phương thức được import từ thư viện kiểm thử.

### 3.2. Tên giống nhau không có nghĩa là cùng cơ chế

Một test method có thể chứa cả hai dạng:

~~~java
@Test
void calculatesTotal() {
    int actual = calculator.total(100_000, 25_000);

    assert actual >= 0;
    assertEquals(125_000, actual);
}
~~~

Ở đây, dòng `assert actual >= 0` có thể bị JVM bỏ qua nếu Java assertions chưa được bật. Dòng `assertEquals` vẫn là lời gọi JUnit và được thực thi khi test method chạy. Trong test thông thường, nên dùng assertion API của framework cho các phép kiểm tra để tránh phụ thuộc cấu hình JVM.

## 4. Từ khóa assert của Java hoạt động thế nào?

Java hỗ trợ hai dạng câu lệnh assertion:

~~~java
assert condition;
assert condition : detailExpression;
~~~

`condition` phải là biểu thức boolean. Dạng thứ hai cung cấp biểu thức tạo thông tin chi tiết khi điều kiện sai.

### 4.1. Khi điều kiện đúng

Nếu Java assertions đang được bật và condition đánh giá thành `true`, chương trình tiếp tục thực thi sau câu lệnh assert. Detail expression, nếu có, không cần được đánh giá.

### 4.2. Khi điều kiện sai

Nếu Java assertions đang được bật và condition đánh giá thành `false`, JVM ném `AssertionError`. Nếu có detail expression, giá trị của nó được dùng làm thông tin chi tiết cho lỗi.

~~~java
int remainingSeats = inventory.remaining("TRIP-01");
assert remainingSeats >= 0 : "remaining seats became negative";
~~~

Nếu remainingSeats âm, giả định nội bộ bị vi phạm và AssertionError được ném ra.

### 4.3. Khi Java assertions bị tắt

Nếu assertions bị tắt, câu lệnh assert không thực hiện phép kiểm tra. Biểu thức condition và detail expression không được đánh giá.

Đây là điểm quan trọng nhất khi dùng Java `assert` trong test: một test có thể chạy đến cuối mà không kiểm tra điều kiện đã viết bằng từ khóa này.

Ví dụ:

~~~java
int actual = calculator.total(100_000, 25_000);
assert actual == 125_000;
System.out.println("test method continued");
~~~

Khi Java assertions bị tắt, dòng assert bị bỏ qua. Dòng in thông báo vẫn chạy dù actual có thể sai.

### 4.4. Bật Java assertions

JVM cung cấp tùy chọn `-ea` hoặc `-enableassertions` để bật assertions khi chạy:

~~~bash
java -ea -cp target/classes com.example.Main
~~~

Có thể bật cho một package hoặc class cụ thể:

~~~bash
java -ea:com.example.service... -cp target/classes com.example.Main
java -ea:com.example.service.OrderService -cp target/classes com.example.Main
~~~

Tùy chọn `-da` hoặc `-disableassertions` có thể dùng để tắt assertions theo phạm vi. Nếu không có cấu hình bật, Java assertions mặc định không được kích hoạt cho code ứng dụng.

Việc bật/tắt áp dụng theo class loader và phạm vi được chỉ định. Khi chẩn đoán, cần xem đúng lệnh JVM mà pipeline hoặc môi trường thực thi đang sử dụng, không chỉ xem cấu hình trên IDE.

### 4.5. Bật assertions không biến Java assert thành JUnit assertion

Ngay cả khi pipeline dùng `-ea`, Java `assert` vẫn là cấu trúc ngôn ngữ, không cung cấp đầy đủ API so sánh và chẩn đoán của framework. Nó không tự tạo test method, không đăng ký test với JUnit và không thay thế lifecycle của framework.

`-ea` chỉ bật việc thực thi các câu lệnh Java assert trong phạm vi áp dụng. Nó không phải tùy chọn cần có để `assertEquals` của JUnit hoạt động.

## 5. Assertion của framework kiểm thử hoạt động thế nào?

Framework kiểm thử cung cấp API để viết điều kiện pass/fail trong test. Khi test method được runner thực thi, assertion method đánh giá actual so với expected hoặc property. Nếu không thỏa, framework ném assertion failure và runner ghi nhận test thất bại.

Ví dụ JUnit Jupiter:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceCalculatorTest {
    @Test
    void addsShippingFeeAfterDiscount() {
        PriceCalculator calculator = new PriceCalculator();

        int actual = calculator.total(800_000, 30_000, 10);

        assertEquals(750_000, actual,
                "shipping fee must not be discounted");
    }
}
~~~

Khi actual không bằng 750.000, JUnit báo assertion failure với expected, actual và thông điệp. Phép kiểm tra vẫn được thực thi khi JVM không bật Java assertions.

### 5.1. Framework assertion chỉ chạy khi test được thực thi

Assertion API không tự bảo đảm test đã chạy. Nếu test class không được discover, test bị disabled, tag/filter loại khỏi suite hoặc pipeline chạy sai task, assertion sẽ không được gọi.

Vì vậy cần phân biệt:

- Java `assert` bị vô hiệu hóa ở JVM.
- Framework assertion không được gọi vì test method không chạy.
- Framework assertion được gọi và pass.
- Framework assertion được gọi và fail.
- Test ném exception ngoài dự kiến trước khi đến assertion.

Một báo cáo “0 tests found” không phải là test pass.

### 5.2. Framework assertion có thông tin chẩn đoán

Các API thường cung cấp:

- Expected và actual.
- Thông báo tùy chỉnh.
- So sánh collection, object hoặc exception.
- Nhóm nhiều assertion.
- Assertion có message supplier để chỉ tạo thông báo khi cần.
- Matchers hoặc fluent assertions tùy thư viện.

Thông tin chẩn đoán tốt giúp xác định điều kiện nào sai và dữ liệu nào liên quan.

## 6. Các assertion API thường dùng trong JUnit

Ví dụ trong phần này sử dụng JUnit Jupiter. Tên API và overload có thể khác giữa các framework, nhưng mục tiêu kiểm tra tương tự.

### 6.1. So sánh expected và actual

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

assertEquals(125_000, actualTotal);
assertEquals("CONFIRMED", order.getStatus());
assertEquals(expectedItems, actualItems);
~~~

Đối với assertion so sánh, convention của JUnit là truyền expected trước, actual sau. Viết đúng thứ tự giúp thông báo lỗi dễ đọc.

### 6.2. Kiểm tra boolean

~~~java
assertTrue(order.isConfirmed());
assertFalse(order.isCancelled());
~~~

Nếu có thể, assertion cụ thể như `assertEquals("CONFIRMED", status)` có thể cho chẩn đoán tốt hơn một boolean chung chung.

### 6.3. Kiểm tra null

~~~java
assertNotNull(response.getBody());
assertNull(payment.getFailureReason());
~~~

Chỉ kiểm tra not-null chưa chứng minh object có nội dung đúng. Khi mục tiêu yêu cầu, cần kiểm tra thêm các trường quan trọng.

### 6.4. Kiểm tra exception

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

assertThrows(
    IllegalArgumentException.class,
    () -> calculator.total(-1, 100)
);
~~~

`assertThrows` xác minh hành động ném exception thuộc loại mong đợi. Nếu cần kiểm tra thông điệp hoặc thuộc tính của exception:

~~~java
var exception = assertThrows(
    IllegalArgumentException.class,
    () -> calculator.total(-1, 100)
);

assertEquals("amount must be non-negative", exception.getMessage());
~~~

Expected exception phải theo contract. Không nên chỉ assert rằng “có bất kỳ exception nào” nếu mục tiêu yêu cầu một lỗi cụ thể.

### 6.5. Kiểm tra nhiều điều kiện với assertAll

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

assertAll("confirmed order",
    () -> assertEquals("CONFIRMED", order.getStatus()),
    () -> assertNotNull(order.getConfirmationCode()),
    () -> assertEquals(750_000, order.getTotal())
);
~~~

JUnit Jupiter `assertAll` thực thi các assertion trong nhóm và báo cáo các assertion thất bại sau khi nhóm chạy xong. Nó hữu ích khi nhiều điều kiện cùng mô tả một trạng thái hoặc mục tiêu. Không gom các kiểm tra độc lập không liên quan chỉ để chạy chung.

### 6.6. So sánh số thực

Số dấu phẩy động có thể có sai số biểu diễn. Với giá trị floating point, nên dùng tolerance/delta phù hợp:

~~~java
assertEquals(0.3, calculator.add(0.1, 0.2), 0.000001);
~~~

Không chọn delta quá rộng khiến test bỏ qua sai lệch có ý nghĩa. Với tiền tệ, thường nên dùng kiểu decimal hoặc đơn vị nhỏ nhất dạng số nguyên theo quy tắc nghiệp vụ thay vì `double`.

### 6.7. Kiểm tra collection

~~~java
assertEquals(List.of("A12", "A13"), availableSeats);
assertTrue(availableSeats.contains("A12"));
assertEquals(2, availableSeats.size());
~~~

Nếu thứ tự không thuộc contract, so sánh trực tiếp hai list có thể quá chặt. Có thể chuyển sang tập hợp hoặc kiểm tra nội dung theo semantics cần bảo vệ. Không bỏ qua thứ tự nếu thứ tự là một phần của yêu cầu.

### 6.8. Thông điệp lỗi và message supplier

~~~java
assertEquals(
    expectedTotal,
    actualTotal,
    () -> "orderId=" + orderId + ", coupon=" + couponCode
);
~~~

Message supplier cho phép tạo thông điệp khi assertion cần báo lỗi, hữu ích khi việc dựng thông tin tốn chi phí. Thông điệp nên chứa context đủ để tìm test data và lần chạy, nhưng không chứa password, token hoặc dữ liệu nhạy cảm.

## 7. Cách dùng Java assert trong code ứng dụng

Java `assert` có mục đích riêng: kiểm tra các giả định hoặc bất biến nội bộ mà lập trình viên kỳ vọng luôn đúng tại một điểm trong chương trình.

### 7.1. Kiểm tra invariant nội bộ

Ví dụ một cấu trúc dữ liệu nội bộ duy trì số phần tử không âm:

~~~java
class SeatCounter {
    private int remaining;

    void releaseOne() {
        remaining++;
        assert remaining >= 0 : "remaining must not be negative";
    }
}
~~~

Ví dụ này chỉ minh họa cú pháp. Invariant phải được đặt ở điểm mà trạng thái đã được cập nhật và điều kiện có ý nghĩa. Nếu một trạng thái âm có thể xuất hiện do input không hợp lệ từ bên ngoài, cần validation và xử lý nghiệp vụ rõ ràng, không dựa vào assert.

### 7.2. Kiểm tra giả định về trạng thái nội bộ

Một thuật toán nội bộ có thể giả định rằng một nhánh đã được kiểm tra trước đó:

~~~java
void finalizePayment(Payment payment) {
    // Caller must have verified that payment is approved.
    assert payment.status() == PaymentStatus.APPROVED;

    // Continue with internal finalization.
}
~~~

Nếu trạng thái không đúng, có thể có defect trong luồng gọi nội bộ. Tuy nhiên, nếu phương thức được gọi qua API công khai hoặc có thể nhận trạng thái sai từ bên ngoài, cần kiểm tra tường minh và trả lỗi phù hợp.

### 7.3. Không dùng Java assert để validate input

Không viết:

~~~java
public void transfer(Account source, Account target, long amount) {
    assert amount > 0;
    assert source != null;
    // Transfer money.
}
~~~

Nếu assertions bị tắt, các điều kiện trên không được kiểm tra. Hàm có thể tiếp tục với amount âm hoặc source null và gây sai dữ liệu.

Hãy dùng validation tường minh:

~~~java
public void transfer(Account source, Account target, long amount) {
    if (source == null || target == null) {
        throw new IllegalArgumentException("accounts are required");
    }
    if (amount <= 0) {
        throw new IllegalArgumentException("amount must be positive");
    }
    // Transfer money.
}
~~~

Validation tường minh luôn chạy và là một phần của contract đối với caller. Tùy thiết kế, ứng dụng có thể trả lỗi validation, exception hoặc response phù hợp.

### 7.4. Không dùng Java assert cho điều kiện có thể xảy ra bình thường

Các trường hợp sau thường cần xử lý bằng logic nghiệp vụ:

- Người dùng nhập sai mật khẩu.
- Số dư không đủ.
- Mã khuyến mãi hết hạn.
- Tài nguyên không còn.
- Request thiếu trường bắt buộc.
- Người dùng không có quyền.

Đây là các tình huống có thể xảy ra trong vận hành, không phải invariant nội bộ mà lập trình viên có thể mặc định luôn đúng.

### 7.5. Tránh side effect trong biểu thức assert

Không viết:

~~~java
assert repository.save(order);
~~~

Nếu Java assertions bị tắt, lời gọi `save` không xảy ra. Side effect bị gắn vào biểu thức có thể bị bỏ qua.

Hãy tách hành động và kiểm tra:

~~~java
boolean saved = repository.save(order);
assert saved : "order should be saved";
~~~

Nếu việc lưu là hành vi bắt buộc phải kiểm tra trong test, dùng framework assertion:

~~~java
boolean saved = repository.save(order);
assertTrue(saved, "order should be saved");
~~~

Quy tắc chung: không đặt hành động thay đổi trạng thái, gọi mạng, ghi database hoặc tạo dữ liệu bên trong biểu thức Java `assert`.

## 8. Vì sao framework assertion phù hợp hơn trong test?

### 8.1. Không phụ thuộc JVM assertion flag

JUnit assertion API được gọi như phương thức Java thông thường. Khi test method chạy, các phương thức assertion được thực thi mà không cần `-ea`.

### 8.2. Expected và actual rõ ràng

Các API như `assertEquals(expected, actual)` thể hiện trực tiếp phép so sánh. Runner có thể hiển thị expected/actual riêng trong báo cáo.

### 8.3. Có nhiều phép kiểm tra chuyên dụng

Framework thường cung cấp assertion cho:

- Equality và inequality.
- Boolean.
- Null.
- Exception.
- Timeout.
- Iterable/collection.
- Nhóm assertion.
- Các kiểu dữ liệu và matcher mở rộng.

### 8.4. Tích hợp với test runner

Assertion failure được runner gắn với test method, stack trace, thời gian và báo cáo. Công cụ CI có thể tổng hợp số test pass/fail/skip và liên kết với kết quả build.

### 8.5. Dễ mở rộng và thống nhất

Nhóm có thể tạo assertion helper dùng lại cho domain:

~~~java
static void assertConfirmedBooking(Booking booking) {
    assertAll("confirmed booking",
        () -> assertEquals(BookingStatus.CONFIRMED, booking.status()),
        () -> assertNotNull(booking.ticketId()),
        () -> assertNotNull(booking.confirmedAt())
    );
}
~~~

Helper nên gom các điều kiện có ý nghĩa domain, có thông báo rõ và không che giấu quá nhiều chi tiết khiến test khó hiểu.

## 9. Phân biệt assertion failure, exception và test không chạy

Khi một test không cho kết quả như mong đợi, cần phân loại đúng.

| Tình huống | Ý nghĩa | Ví dụ |
|---|---|---|
| Assertion failure | Một điều kiện kiểm tra được đánh giá là sai | Expected total 125.000, actual 120.000 |
| Unexpected exception | Code ném exception ngoài dự kiến trước/sau assertion | NullPointerException trong service |
| Test setup failure | Không chuẩn bị được môi trường/dữ liệu | Database container không khởi động |
| Test skipped/disabled | Test được phát hiện nhưng không thực thi | Annotation disabled hoặc điều kiện skip |
| Test not discovered | Runner không tìm thấy test | Sai naming/configuration hoặc task |
| Java assert disabled | Câu lệnh Java assert không thực thi | Thiếu JVM option `-ea` |

Các tình huống này cần hành động khác nhau. Không sửa expected để làm test pass khi nguyên nhân thực ra là setup failure; không báo pass khi test bị skip; không coi Java assert bị bỏ qua là bằng chứng.

### 9.1. Java AssertionError và framework failure

Khi Java assert được bật và condition sai, JVM ném `AssertionError`. JUnit và các framework thường nhận lỗi assertion và đánh dấu test thất bại. JUnit Jupiter dùng các kiểu assertion failure của hệ sinh thái JUnit/OpenTest4J để cung cấp thông tin expected/actual.

`AssertionError` là một loại `Error`, không phải `Exception`. Vì vậy, `catch (Exception e)` không bắt được nó. Không nên bắt hoặc nuốt `AssertionError` trong test để làm test tiếp tục như thể pass.

### 9.2. Không bắt lỗi assertion để che thất bại

Tránh:

~~~java
try {
    assertEquals(expected, actual);
} catch (Throwable ignored) {
    // Continue.
}
~~~

Cách này che giấu failure và làm báo cáo sai. Nếu muốn kiểm tra exception, dùng `assertThrows` để chỉ bắt đúng hành vi được mong đợi.

## 10. Ví dụ đầy đủ: cùng một test với hai loại assertion

Giả sử hàm tính tổng trả về tiền hàng trừ giảm giá cộng phí giao. Expected được tính theo rule đã duyệt:

~~~text
item amount   = 800000
discount      = 80000
shipping fee  = 30000
expected total = 750000
~~~

### 10.1. Cách viết không phù hợp trong test

~~~java
@Test
void calculatesTotal() {
    int actual = calculator.total(800_000, 30_000, 10);
    assert actual == 750_000;
}
~~~

Test này dựa vào Java assertion. Nếu JVM không bật assertions, điều kiện không được đánh giá và test có thể pass dù actual sai.

### 10.2. Cách viết với JUnit

~~~java
@Test
void calculatesTotal() {
    int actual = calculator.total(800_000, 30_000, 10);

    assertEquals(
        750_000,
        actual,
        "shipping fee must not be discounted"
    );
}
~~~

JUnit assertion luôn được gọi khi test method chạy. Nếu actual sai, test fail với expected, actual và message.

### 10.3. Dùng Java assert cho invariant nội bộ, JUnit cho expected

Trong code ứng dụng, một invariant nội bộ có thể được kiểm tra bằng Java assert:

~~~java
int total = itemAmount - discount + shippingFee;
assert total >= 0 : "calculated total must be non-negative";
return total;
~~~

Trong test, dùng JUnit để xác minh kết quả:

~~~java
int actual = calculator.total(800_000, 30_000, 10);
assertEquals(750_000, actual);
~~~

Hai cơ chế có thể cùng tồn tại vì chúng phục vụ hai mục tiêu khác nhau. Java assert kiểm tra giả định nội bộ; JUnit assertion xác minh kết quả test.

## 11. Assertion có chất lượng

Assertion cần kiểm tra điều có ý nghĩa, đủ cụ thể và có thể chẩn đoán.

### 11.1. Assertion phải bám mục tiêu

Nếu mục tiêu là “khách bị khóa không thể đăng nhập”, assertion chính có thể kiểm tra:

- Response bị từ chối theo contract.
- Không cấp access/refresh token.
- Không tạo session mới.
- Tài khoản vẫn giữ trạng thái LOCKED.

Không cần assert màu sắc của nút hoặc thứ tự gọi helper nội bộ nếu chúng không thuộc mục tiêu.

### 11.2. Kiểm tra cả trạng thái và side effect

Một response báo lỗi không chứng minh hệ thống không tạo giao dịch ở phía sau. Với rủi ro quan trọng, kiểm tra thêm trạng thái và side effect:

- Không tạo payment transaction.
- Không phát hành ticket.
- Không gửi email xác nhận thành công.
- Không thay đổi inventory.

Chọn các quan sát có thể chứng minh bằng dữ liệu hoặc contract đáng tin.

### 11.3. Tránh assertion quá yếu

Assertion yếu:

~~~java
assertTrue(response != null);
~~~

Nếu mục tiêu là xác minh thanh toán bị từ chối đúng cách, kiểm tra not-null không đủ. Có thể cần status, error code, trạng thái order và side effect.

### 11.4. Tránh assertion quá chặt

Assertion quá chặt có thể khóa test vào chi tiết không thuộc contract:

- So sánh toàn bộ JSON khi một số trường ID/timestamp được phép thay đổi.
- Kiểm tra thứ tự collection khi API không bảo đảm thứ tự.
- Kiểm tra chính xác thông điệp nội bộ không được công bố.
- Assert số lần gọi helper private.

Hãy so sánh các trường và semantics thuộc mục tiêu. Chuẩn hóa giá trị không ổn định chỉ khi contract cho phép; không bỏ qua trường quan trọng để test pass.

### 11.5. Một mục tiêu có thể có nhiều assertion

Không cần giới hạn một assertion cho mỗi test. Một test case có một mục tiêu chính và có thể cần nhiều assertion liên quan để chứng minh:

- Kết quả trả về.
- Trạng thái được lưu.
- Side effect bắt buộc.
- Side effect bị cấm.

Nếu các assertion kiểm tra các mục tiêu độc lập, cân nhắc tách test để dễ chẩn đoán.

## 12. Assertion cho bất biến và property

Không phải assertion nào cũng so sánh một giá trị cụ thể. Một số kiểm tra bất biến hoặc quan hệ giữa các giá trị.

### 12.1. Invariant

Invariant là điều kiện phải luôn đúng trong một phạm vi trạng thái:

- Số ghế còn lại không âm.
- Một booking không có hai vé đang hiệu lực cho cùng ghế/chuyến.
- Tổng phân bổ không vượt tổng nguồn.
- Một giao dịch logic có idempotency key chỉ được ghi nhận một lần.

Có thể dùng Java assert trong code nội bộ để phát hiện invariant bị vi phạm khi assertions được bật; trong test, dùng framework assertion để kiểm tra invariant trên kết quả.

### 12.2. Property-based assertion

Một property có thể được kiểm tra trên nhiều input:

~~~java
@ParameterizedTest
@ValueSource(ints = {0, 1, 10, 99})
void discountNeverExceedsCap(int itemAmount) {
    int discount = calculator.discount(itemAmount);

    assertTrue(discount >= 0);
    assertTrue(discount <= 100_000);
    assertTrue(discount <= itemAmount);
}
~~~

Ví dụ này dùng JUnit parameterized test. Với miền rộng, có thể kết hợp framework property-based để sinh input. Property cần được xác định từ quy tắc nghiệp vụ và toán học.

### 12.3. Metamorphic relation

Khi không dễ biết output chính xác cho mọi input, có thể kiểm tra quan hệ giữa các lần chạy:

- Nếu phí giao tăng 1.000 đồng và không có quy tắc giảm phí, tổng phải tăng 1.000 đồng.
- Nếu số lượng tăng trong điều kiện giá không âm và không có chiết khấu bậc, tổng tiền không giảm.
- Nếu cùng idempotency key và cùng request được gửi lại, không tạo thêm giao dịch logic.

Assertion phải kiểm tra quan hệ được đặc tả; không giả định property hiển nhiên nếu nghiệp vụ có quy tắc ngoại lệ.

## 13. Assertion trong test bất đồng bộ

Với xử lý bất đồng bộ, assertion có thể chạy trước khi hệ thống hoàn tất công việc.

Ví dụ, sau khi publish event, worker cần thời gian xử lý để cập nhật trạng thái booking. Kiểm tra ngay lập tức có thể tạo false failure.

### 13.1. Tránh sleep cố định thiếu căn cứ

~~~java
Thread.sleep(5000);
assertEquals("CONFIRMED", repository.get(orderId).status());
~~~

Sleep cố định có thể làm test chậm và vẫn không ổn định: hệ thống có thể hoàn thành sớm hơn hoặc chậm hơn 5 giây.

### 13.2. Chờ điều kiện với timeout có giới hạn

Có thể dùng polling hoặc thư viện chờ điều kiện:

~~~java
await().atMost(Duration.ofSeconds(5))
       .untilAsserted(() ->
           assertEquals(
               "CONFIRMED",
               repository.get(orderId).status()
           )
       );
~~~

Đây là ví dụ với kiểu API của Awaitility. Cần đặt timeout phù hợp, polling interval hợp lý và điều kiện quan sát đáng tin. Khi timeout, báo cáo nên có trạng thái cuối, correlation ID và log liên quan.

### 13.3. Không retry assertion để che lỗi

Chờ có điều kiện là hợp lý khi hệ thống được thiết kế bất đồng bộ. Retry một assertion đồng bộ chỉ để một test flaky thỉnh thoảng pass có thể che race condition hoặc defect. Cần phân biệt thời gian hoàn tất hợp lệ với hành vi không ổn định.

## 14. Cấu hình và xác minh test runner

Test assertion chỉ có giá trị khi test method thực sự được chạy và kết quả được báo cáo đúng.

### 14.1. Xác minh test được discover

- Kiểm tra test class có annotation phù hợp.
- Kiểm tra naming convention và test source set.
- Xác minh task CI đang chạy đúng suite.
- Kiểm tra tag, filter hoặc profile có loại test không.
- Đọc số test found, started, skipped và failed.

### 14.2. Xác minh Java assertions khi code có dùng

Nếu ứng dụng có Java assert:

- Kiểm tra lệnh JVM ở IDE, Maven/Gradle hoặc runtime.
- Xác minh `-ea` được truyền vào đúng process.
- Nếu dùng forked test JVM, kiểm tra cấu hình của process fork.
- Không suy ra từ việc IDE bật assertions rằng CI cũng bật.
- Có thể viết một kiểm tra cấu hình nhỏ ở môi trường phù hợp để xác minh flag, nhưng không dùng nó thay cho framework assertion trong test.

### 14.3. Không cần -ea cho JUnit assertions

JUnit `assertEquals`, `assertTrue`, `assertThrows` và các assertion API khác không cần `-ea`. Nếu test JUnit pass khi bỏ `-ea`, đó là hành vi bình thường.

Nếu một test chỉ pass khi bật `-ea`, hãy tìm Java assert đang được dùng trong test hoặc code ứng dụng. Đánh giá xem nó có nên là JUnit assertion hay là invariant nội bộ cần kiểm tra ở runtime.

## 15. Những lỗi thường gặp khi viết assertion

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Dùng Java `assert` thay cho JUnit assertion | Có thể bị bỏ qua khi JVM tắt assertions | Dùng API assertion của framework trong test |
| Dùng Java assert để validate input | Validation có thể không chạy | Dùng kiểm tra tường minh và xử lý theo contract |
| Đặt side effect trong biểu thức assert | Hành động có thể bị bỏ qua | Tách hành động khỏi assertion |
| Chỉ kiểm tra object khác null | Bỏ sót nội dung hoặc trạng thái sai | Kiểm tra các trường thuộc mục tiêu |
| Expected lấy từ actual | Test xác nhận lại lỗi của sản phẩm | Dùng oracle độc lập |
| Thông điệp lỗi mơ hồ | Khó tìm dữ liệu và nguyên nhân | Thêm test ID, input an toàn và context |
| Assertion quá chặt vào implementation | Refactor làm test fail giả | Kiểm tra behavior/contract |
| Assertion quá rộng hoặc quá yếu | Test pass dù hành vi sai | Kiểm tra expected cụ thể |
| Nuốt `AssertionError` | Che giấu test failure | Để runner nhận failure hoặc dùng `assertThrows` đúng mục tiêu |
| Test không được discover | Không có assertion nào được chạy | Kiểm tra report và cấu hình runner |
| Chờ bất đồng bộ bằng sleep cố định | Test chậm và flaky | Chờ điều kiện với timeout có giới hạn |
| Không kiểm tra side effect | Response đúng nhưng dữ liệu vẫn sai | Quan sát trạng thái và tác động quan trọng |

## 16. Bài tập thực hành

### Bài 1 – Nhận diện hai loại assertion

Phân loại hai dòng sau:

~~~java
assert total >= 0;
assertEquals(125_000, total);
~~~

**Đáp án:** Dòng đầu là Java language assertion. Dòng thứ hai là assertion API của framework như JUnit.

### Bài 2 – Vì sao test vẫn pass?

Một test dùng Java `assert actual == expected;` và pass trên CI dù actual sai. Hãy nêu nguyên nhân có thể xảy ra và cách sửa.

**Đáp án:** JVM có thể không bật Java assertions, nên điều kiện bị bỏ qua. Dùng `assertEquals(expected, actual)` của framework để kiểm tra trong test.

### Bài 3 – Chọn cách validate

Một API nhận amount từ client và yêu cầu amount phải dương. Có nên dùng Java assert để kiểm tra không?

**Đáp án:** Không. Đây là input bên ngoài và điều kiện nghiệp vụ phải luôn được thực thi. Dùng validation tường minh, trả lỗi hoặc ném exception theo contract.

### Bài 4 – Expected và actual

Một test có expected total 750.000đ nhưng actual 747.000đ. Hãy viết assertion JUnit và message giúp chẩn đoán.

**Gợi ý:**

~~~java
assertEquals(
    750_000,
    actualTotal,
    () -> "orderId=" + orderId + ", coupon=" + couponCode
);
~~~

### Bài 5 – Kiểm tra exception

Hàm parse ngày phải ném IllegalArgumentException với input sai. Viết assertion phù hợp.

**Gợi ý:**

~~~java
var error = assertThrows(
    IllegalArgumentException.class,
    () -> parser.parse("not-a-date")
);
assertEquals("invalid date", error.getMessage());
~~~

Thông điệp chính xác cần theo contract của parser.

### Bài 6 – Phát hiện side effect trong assert

Đoạn code sau có vấn đề gì?

~~~java
assert repository.save(order);
~~~

**Đáp án:** Nếu Java assertions bị tắt, repository.save không được gọi. Hãy tách lệnh save ra và dùng framework assertion trong test hoặc xử lý kết quả rõ trong code ứng dụng.

### Bài 7 – Assertion quá yếu

Test thanh toán chỉ kiểm tra response khác null. Hãy đề xuất các assertion bổ sung theo mục tiêu xác minh thanh toán bị từ chối.

**Gợi ý:** status/error code theo contract, order không CONFIRMED, không tạo giao dịch thành công, không phát hành vé và không gửi email xác nhận thành công.

### Bài 8 – Test bất đồng bộ

Worker cập nhật booking sau khi nhận event. Vì sao sleep 5 giây có thể không đáng tin? Hãy đề xuất cách khác.

**Đáp án:** Thời gian xử lý thay đổi theo tải và môi trường. Dùng polling/chờ điều kiện có timeout, đồng thời thu thập trạng thái cuối và log nếu timeout.

### Bài 9 – Kiểm tra test runner

Pipeline báo build thành công nhưng test report ghi 0 tests found. Có thể kết luận test pass không?

**Đáp án:** Không. Test chưa được discover hoặc không được thực thi. Cần sửa cấu hình runner/source set/filter và xác minh số test được chạy.

## 17. Checklist review assertion

- [ ] Mỗi test có assertion gắn với mục tiêu và expected result.
- [ ] Test dùng framework assertion API cho phép kiểm tra trong test method.
- [ ] Không dùng Java `assert` làm phép kiểm tra duy nhất trong test.
- [ ] Expected có căn cứ từ requirement, contract hoặc oracle độc lập.
- [ ] Expected và actual được truyền đúng thứ tự theo framework.
- [ ] Assertion kiểm tra đủ trạng thái và side effect quan trọng.
- [ ] Assertion không quá yếu và không quá chặt vào chi tiết implementation.
- [ ] Message có context hữu ích nhưng không chứa bí mật hoặc dữ liệu nhạy cảm.
- [ ] Exception được kiểm tra bằng API phù hợp như `assertThrows`.
- [ ] Nhiều assertion được nhóm khi chúng cùng phục vụ một mục tiêu.
- [ ] So sánh số thực có tolerance phù hợp; tiền tệ dùng kiểu số thích hợp.
- [ ] Test bất đồng bộ chờ điều kiện với timeout có giới hạn.
- [ ] Không đặt side effect trong biểu thức Java `assert`.
- [ ] Không bắt/nuốt AssertionError để làm test pass giả.
- [ ] Test runner thực sự discover và thực thi test.
- [ ] Nếu code dùng Java assertions, cấu hình JVM được xác minh riêng.
- [ ] Có integration/contract test cho những hành vi mà test double không thể chứng minh.

## 18. Ghi nhớ

**Từ khóa `assert` của Java và assertion API của framework kiểm thử là hai cơ chế khác nhau.** Java `assert condition` có thể bị tắt khi chạy và khi bị tắt, biểu thức kiểm tra không được đánh giá. JUnit assertions như `assertEquals`, `assertTrue` và `assertThrows` là lời gọi API được thực thi khi test method chạy, không cần bật Java assertions.

Hãy dùng Java assertion cho những invariant nội bộ mà lập trình viên kỳ vọng luôn đúng, không dùng nó để validate input bên ngoài hoặc đặt side effect. Trong test, ưu tiên assertion API của framework để so sánh expected/actual, kiểm tra exception, trạng thái và tác động quan trọng với thông tin chẩn đoán rõ ràng.

Cuối cùng, kiểm tra cả việc test có thực sự được discover và chạy hay không. Một test bị skip, không được tìm thấy hoặc chứa Java assert đang bị tắt không cung cấp bằng chứng pass. Assertion tốt phải có expected đáng tin, quan sát đúng hành vi và được thực thi trong cấu hình mà nhóm thực sự sử dụng.
