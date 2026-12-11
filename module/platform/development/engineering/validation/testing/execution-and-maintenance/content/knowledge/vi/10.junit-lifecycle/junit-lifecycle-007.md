# Assertion, assumption, abort và cách đọc trạng thái kết quả

Khi một bài kiểm thử JUnit kết thúc, trạng thái như successful, failed, aborted hoặc skipped phản ánh cách framework diễn giải quá trình thực thi. Đọc đúng trạng thái giúp nhóm phân biệt lỗi sản phẩm, điều kiện tiên quyết chưa đáp ứng, test bị vô hiệu hóa và lỗi của chính môi trường hoặc mã kiểm thử. Nếu chỉ nhìn màu xanh hoặc đỏ trong CI, nhóm có thể bỏ qua những kiểm tra chưa thực sự chạy hoặc hiểu nhầm một lần abort là một lần pass.

Trong JUnit Jupiter, **assertion** xác nhận kết quả thực tế có đáp ứng kỳ vọng hay không. **Assumption** xác nhận điều kiện để tiếp tục thực thi test có đang đúng hay không. Khi assumption không thỏa mãn, JUnit abort test theo cơ chế được thiết kế; test được ghi nhận là aborted thay vì failed. Một test bị vô hiệu hóa bằng `Disabled` hoặc bị điều kiện thực thi loại khỏi lần chạy thường được báo là skipped. Những trạng thái này có ý nghĩa khác nhau trong báo cáo chất lượng.

Bài học này giải thích cách chọn assertion, gom nhiều kiểm tra, kiểm tra exception và timeout, dùng assumption đúng mục đích, phân biệt abort với skip và failure, đọc kết quả ở JUnit Platform cũng như trên công cụ CI/CD. Mục tiêu là giúp người vận hành test suite đưa ra kết luận dựa trên trạng thái thực thi và bằng chứng thay vì chỉ dựa vào tổng số test pass.

Sau bài học, người học có thể:

- Phân biệt assertion, assumption, abort và skip trong JUnit Jupiter.
- Chọn assertion phù hợp với kiểu dữ liệu và hành vi cần xác minh.
- Dùng `assertAll`, `assertThrows`, `assertDoesNotThrow` và timeout assertion đúng cách.
- Xác định điều kiện tiên quyết hợp lệ cho assumption.
- Giải thích sự khác nhau giữa `assumingThat`, `assumeTrue` và `@Disabled`.
- Đọc `TestExecutionResult` và các trạng thái ở báo cáo test.
- Phân tích nguyên nhân failed, aborted, skipped và blocked trong CI.
- Ghi nhận trạng thái, lý do và bằng chứng đủ để truy vết từng lần chạy.

## 1. Assertion là gì và dùng khi nào?

Assertion là khẳng định có thể kiểm tra được về hành vi hoặc kết quả của hệ thống. Test thực hiện hành động, lấy kết quả thực tế rồi so sánh với expected result. Nếu khẳng định không đúng, assertion thất bại và test được đánh dấu failed.

Một assertion tốt diễn đạt rõ điều kiện cần đúng. Ví dụ, thay vì chỉ xác nhận response không null, test API nên xác nhận status code, schema, giá trị nghiệp vụ và các tác dụng phụ cần thiết.

### 1.1. Các assertion cơ bản

JUnit Jupiter cung cấp lớp `Assertions` với nhiều phương thức phổ biến:

| Assertion | Mục đích | Ví dụ |
|---|---|---|
| `assertTrue` / `assertFalse` | Xác nhận điều kiện boolean | Người dùng có quyền xem báo cáo |
| `assertEquals` | So sánh giá trị mong đợi và thực tế | Tổng đơn hàng bằng 180.000 |
| `assertNotEquals` | Xác nhận hai giá trị khác nhau | ID mới khác ID cũ |
| `assertNull` / `assertNotNull` | Kiểm tra null | Response có body |
| `assertSame` / `assertNotSame` | So sánh cùng hoặc khác object reference | Cache trả đúng instance được chia sẻ |
| `assertArrayEquals` | So sánh nội dung mảng | Byte payload giống expected |
| `assertIterableEquals` | So sánh phần tử iterable theo thứ tự | Danh sách trạng thái đúng |
| `assertLinesMatch` | So sánh danh sách dòng theo quy tắc hỗ trợ | Nội dung log nhiều dòng |
| `fail` | Chủ động đánh dấu test thất bại | Nhánh code không được phép tới |

Ví dụ:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;

class CheckoutTest {
    @Test
    void appliesCouponToOrderTotal() {
        Order order = checkoutService.createOrder(
            "qa-customer",
            "COUPON10"
        );

        assertNotNull(order);
        assertEquals(180_000, order.totalAmount());
        assertTrue(order.discountAmount() > 0);
    }
}
~~~

Ví dụ minh họa giả định `checkoutService` đã được cấu hình trong test. Trong dự án thực tế, cần chuẩn bị fixture và dữ liệu riêng cho test, đồng thời xác định đơn vị tiền tệ và kiểu số phù hợp.

### 1.2. Expected và actual phải rõ ràng

Với `assertEquals`, JUnit nhận expected trước rồi actual sau:

~~~java
assertEquals(expectedTotal, actualTotal);
~~~

Đảo thứ tự có thể làm thông báo lỗi gây hiểu nhầm. Nên dùng tên biến thể hiện ý nghĩa thay vì truyền trực tiếp các biểu thức phức tạp.

Có thể bổ sung message để giúp triage:

~~~java
assertEquals(
    180_000,
    actualTotal,
    () -> "total for order " + orderId + " should include coupon discount"
);
~~~

Message nên mô tả ngữ cảnh, mã đối tượng test và quy tắc bị vi phạm. Tránh đưa token, dữ liệu cá nhân hoặc thông tin xác thực vào message.

### 1.3. So sánh object và collection

Khi so sánh object, cần hiểu `equals()` của kiểu dữ liệu đang dùng. `assertEquals` thường dựa trên equality của object; nó không tự động so sánh mọi field nếu lớp không triển khai `equals()` phù hợp.

Với collection, xác định rõ test cần kiểm tra:

- Cùng phần tử và cùng thứ tự.
- Cùng phần tử nhưng không quan tâm thứ tự.
- Số lượng phần tử.
- Không có phần tử trùng.
- Có chứa một phần tử cụ thể.

Ví dụ:

~~~java
import static org.junit.jupiter.api.Assertions.assertIterableEquals;

List<String> expected = List.of("PENDING", "PAID", "SHIPPED");
List<String> actual = orderHistory.statuses();

assertIterableEquals(expected, actual);
~~~

Nếu thứ tự không phải yêu cầu, hãy so sánh theo tập hợp hoặc chuẩn hóa thứ tự một cách rõ ràng. Không sắp xếp actual chỉ để làm test pass nếu thứ tự thực tế là một phần của hợp đồng.

### 1.4. Assertion cho giá trị số thực

Không nên so sánh số thực bằng equality tuyệt đối nếu phép tính có sai số biểu diễn. Dùng delta hoặc tolerance phù hợp với yêu cầu:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

assertEquals(0.3, calculatedRatio, 0.0001);
~~~

Delta phải có căn cứ từ độ chính xác được chấp nhận. Với tiền tệ, thường nên dùng kiểu số thập phân chính xác như `BigDecimal` và quy tắc làm tròn đã định nghĩa, thay vì dùng `double` rồi chọn delta tùy ý.

### 1.5. Assertion có điều kiện và message

Một test nên thất bại với thông báo đủ để biết khẳng định nào không đạt. Có thể dùng message tĩnh hoặc `Supplier<String>` để chỉ tạo message khi assertion fail.

Không nên tạo một assertion quá lớn mà chỉ báo “expected true”. Chia nhỏ theo hành vi có ý nghĩa giúp xác định chính xác điều kiện sai và làm báo cáo dễ đọc hơn.

## 2. Gom nhiều assertion với assertAll

Thông thường, assertion thất bại đầu tiên làm phần còn lại của test method không được thực thi. Điều này phù hợp khi assertion sau phụ thuộc vào kết quả assertion trước. Nhưng khi nhiều thuộc tính độc lập cùng cần xác minh, dừng ngay ở lỗi đầu tiên có thể khiến người kiểm thử phải chạy lại nhiều lần mới biết hết các sai lệch.

`assertAll` cho phép thực thi một nhóm assertion và tổng hợp các lỗi phát sinh thành một kết quả chung.

~~~java
import static org.junit.jupiter.api.Assertions.assertAll;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertTrue;

@Test
void orderSummaryContainsExpectedFields() {
    OrderSummary summary = checkoutService.getSummary("order-qa-12");
    assertNotNull(summary);

    assertAll("order summary",
        () -> assertEquals("PAID", summary.status()),
        () -> assertEquals(180_000, summary.totalAmount()),
        () -> assertTrue(summary.items().size() > 0)
    );
}
~~~

Mỗi executable được truyền vào `assertAll` được thực thi và các lỗi assertion được tổng hợp. JUnit thường biểu diễn nhóm lỗi bằng `MultipleFailuresError`, giúp báo cáo chỉ ra nhiều khẳng định không đạt trong cùng một lần chạy.

### 2.1. Khi nào nên dùng assertAll?

Phù hợp khi các kiểm tra độc lập và đều có ý nghĩa dù một kiểm tra khác thất bại. Ví dụ, xác minh nhiều field của response, nhiều thuộc tính của một object hoặc nhiều quy tắc độc lập của một báo cáo.

Không nên gom mọi assertion vào một nhóm nếu có quan hệ phụ thuộc. Ví dụ, nếu `summary` là null thì việc gọi `summary.status()` có thể phát sinh `NullPointerException`. Trong trường hợp đó, cần kiểm tra null trước hoặc tách nhóm phụ thuộc.

### 2.2. Nhóm assertion lồng nhau

Có thể nhóm theo cấu trúc nghiệp vụ để thông báo lỗi dễ đọc:

~~~java
assertAll("checkout response",
    () -> assertAll("payment",
        () -> assertEquals("APPROVED", response.paymentStatus()),
        () -> assertNotNull(response.transactionId())
    ),
    () -> assertAll("order",
        () -> assertEquals("PAID", response.orderStatus()),
        () -> assertEquals(180_000, response.total())
    )
);
~~~

Cách nhóm này giúp xác định lỗi thuộc payment hay order. Không nên tạo quá nhiều tầng khiến báo cáo khó đọc.

### 2.3. Giới hạn của assertAll

`assertAll` không phải cơ chế để tiếp tục thực thi mọi dòng code bất kể lỗi. Nó gom các executable được khai báo trong nhóm. Nếu có lỗi nghiêm trọng làm JVM không thể tiếp tục an toàn, framework không thể bảo đảm thực thi tất cả.

Chỉ đặt các assertion độc lập vào cùng nhóm. Nếu bước tiếp theo cần dữ liệu từ bước trước, hãy kiểm tra điều kiện trước khi truy cập.

## 3. Kiểm tra exception và hành vi không phát sinh lỗi

Nhiều hợp đồng API hoặc service được xác định bằng loại exception khi đầu vào không hợp lệ. Test cần xác nhận exception đúng loại và, khi cần, nội dung hoặc thuộc tính của nó.

### 3.1. assertThrows

`assertThrows` xác nhận một đoạn code phát sinh exception thuộc kiểu được yêu cầu hoặc kiểu con của nó. Phương thức trả về exception để tiếp tục kiểm tra message hoặc thuộc tính.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.junit.jupiter.api.Assertions.assertThrows;

@Test
void rejectsExpiredCoupon() {
    CouponExpiredException exception = assertThrows(
        CouponExpiredException.class,
        () -> checkoutService.applyCoupon("EXPIRED-10")
    );

    assertEquals("Coupon has expired", exception.getMessage());
}
~~~

Nếu không có exception, hoặc exception có kiểu không tương thích, assertion thất bại. `assertThrows` chấp nhận kiểu con của kiểu exception mong đợi.

### 3.2. assertThrowsExactly

Khi hợp đồng yêu cầu đúng một kiểu exception, không chấp nhận kiểu con, có thể dùng `assertThrowsExactly` trong các phiên bản JUnit Jupiter hỗ trợ API này.

~~~java
CouponExpiredException exception = assertThrowsExactly(
    CouponExpiredException.class,
    () -> checkoutService.applyCoupon("EXPIRED-10")
);
~~~

Chỉ dùng kiểm tra chính xác kiểu khi loại exception cụ thể là một phần của hợp đồng. Nếu không, test có thể quá chặt và thất bại khi implementation chuyển sang một subtype hợp lệ.

### 3.3. assertDoesNotThrow

Dùng `assertDoesNotThrow` khi điều quan trọng là đoạn thao tác không được phát sinh exception:

~~~java
import static org.junit.jupiter.api.Assertions.assertDoesNotThrow;

@Test
void loadsExistingOrderWithoutException() {
    assertDoesNotThrow(
        () -> orderService.load("order-qa-12")
    );
}
~~~

Không nên chỉ dùng `assertDoesNotThrow` nếu test còn cần xác minh kết quả nghiệp vụ. Nếu service trả về trạng thái sai nhưng không ném exception, test vẫn có thể pass. Hãy kiểm tra cả giá trị trả về và tác dụng phụ cần thiết.

## 4. Assertion cho timeout

Một số test cần xác nhận thao tác hoàn thành trong thời gian cho phép. JUnit Jupiter cung cấp `assertTimeout` và `assertTimeoutPreemptively`.

### 4.1. assertTimeout

`assertTimeout` thực thi đoạn code và kiểm tra thời lượng sau khi đoạn code hoàn tất:

~~~java
import static org.junit.jupiter.api.Assertions.assertTimeout;
import java.time.Duration;

@Test
void retrievesOrderWithinExpectedDuration() {
    assertTimeout(
        Duration.ofSeconds(2),
        () -> orderService.load("order-qa-12")
    );
}
~~~

Nếu thao tác chạy quá thời lượng, assertion thất bại sau khi thao tác kết thúc. Do đó, `assertTimeout` không ngắt một đoạn code bị treo; nó chỉ báo quá thời gian khi đoạn code trả quyền điều khiển.

### 4.2. assertTimeoutPreemptively

`assertTimeoutPreemptively` thực thi đoạn code trên một thread khác và có thể ngắt khi vượt quá thời gian:

~~~java
import static org.junit.jupiter.api.Assertions.assertTimeoutPreemptively;
import java.time.Duration;

@Test
void calculationCompletesWithinLimit() {
    assertTimeoutPreemptively(
        Duration.ofMillis(500),
        () -> calculationService.recalculate()
    );
}
~~~

Cách này có thể hữu ích khi cần giới hạn thời gian thực thi, nhưng cần thận trọng:

- Code chạy trong thread khác với thread test.
- Thread-local context có thể không được truyền như mong đợi.
- Transaction gắn với thread có thể không hoạt động đúng.
- Khi bị ngắt, code không nhất thiết dừng ngay nếu nó không phản hồi interruption.
- Tác dụng phụ có thể tiếp tục sau khi assertion timeout.

Không dùng timeout assertion như giải pháp duy nhất để kiểm soát tài nguyên. Với thao tác có side effect, cần cơ chế hủy, timeout ở client/service và cleanup độc lập.

## 5. Assumption và điều kiện để test tiếp tục

Assumption là giả định về điều kiện tiên quyết của một test. Nếu điều kiện không được đáp ứng, test có thể không còn ý nghĩa để tiếp tục và được abort thay vì fail.

Ví dụ, một test cần kết nối tới payment sandbox. Nếu sandbox không được cấu hình trong môi trường local, test đó có thể abort với lý do rõ ràng. Điều này khác với trường hợp sandbox được cấu hình và phản hồi sai: đó là lỗi cần được báo fail.

### 5.1. assumeTrue và assumeFalse

`assumeTrue` yêu cầu điều kiện phải đúng để tiếp tục. Nếu điều kiện sai, JUnit abort test.

~~~java
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

@Test
void verifiesSandboxPaymentFlow() {
    assumeTrue(
        paymentSandbox.isConfigured(),
        "Payment sandbox is not configured in this environment"
    );

    PaymentResult result = paymentClient.charge(testPayment());
    assertEquals("APPROVED", result.status());
}
~~~

`assumeFalse` có ý nghĩa ngược lại: test chỉ tiếp tục nếu điều kiện được đánh giá là false.

~~~java
import static org.junit.jupiter.api.Assumptions.assumeFalse;
import static org.junit.jupiter.api.Assertions.assertFalse;
import org.junit.jupiter.api.Test;

@Test
void checksFeatureForNonAdminUser() {
    assumeFalse(
        testUser.isAdmin(),
        "This scenario requires a non-admin user"
    );

    assertFalse(accessService.canManageUsers(testUser));
}
~~~

Assumption nên kiểm tra điều kiện bên ngoài mà test cần để có ý nghĩa, chẳng hạn hệ điều hành, biến môi trường, credential test hoặc khả năng truy cập một dịch vụ tùy chọn. Nếu điều kiện không thỏa mãn, lý do abort cần được ghi rõ.

### 5.2. assumingThat

`assumingThat` thực thi một khối code chỉ khi assumption đúng. Nếu điều kiện sai, khối đó bị bỏ qua nhưng test vẫn tiếp tục các assertion phía sau.

~~~java
import static org.junit.jupiter.api.Assumptions.assumingThat;
import static org.junit.jupiter.api.Assertions.assertEquals;

@Test
void checksOrderDetails() {
    Order order = orderService.load("order-qa-12");

    assumingThat(
        testEnvironment.supportsTaxBreakdown(),
        () -> assertEquals(18_000, order.taxAmount())
    );

    assertEquals("PAID", order.status());
}
~~~

Nếu `supportsTaxBreakdown()` là false, assertion trong khối không chạy, nhưng test vẫn kiểm tra trạng thái đơn. Vì vậy, `assumingThat` không giống `assumeTrue`: nó không abort toàn bộ test khi điều kiện sai.

### 5.3. Chọn đúng loại assumption

| API | Khi điều kiện không thỏa | Phần còn lại của test |
|---|---|---|
| `assumeTrue(condition)` | Abort test | Không chạy tiếp |
| `assumeFalse(condition)` | Abort test | Không chạy tiếp |
| `assumingThat(condition, executable)` | Bỏ qua executable trong khối | Vẫn chạy tiếp |
| Assertion như `assertTrue(condition)` | Fail test | Dừng tại assertion đó, trừ khi ở trong `assertAll` |

Chọn API theo ý định. Nếu điều kiện là một phần của yêu cầu sản phẩm, hãy dùng assertion. Nếu điều kiện là tiên quyết bên ngoài để test có thể thực hiện, hãy dùng assumption. Nếu chỉ một phần kiểm tra là tùy chọn, dùng `assumingThat`.

## 6. Abort, skip và fail khác nhau thế nào?

Ba trạng thái này thường được hiển thị bằng màu sắc hoặc biểu tượng khác nhau trong IDE và CI. Tuy nhiên, tên gọi và cách tổng hợp có thể khác giữa công cụ.

### 6.1. Failed

Test được thực thi nhưng kết quả không đáp ứng kỳ vọng hoặc phát sinh exception không được xử lý. Ví dụ:

- Assertion expected/actual không khớp.
- API trả status code sai.
- Service ném exception ngoài dự kiến.
- Setup hoặc teardown phát sinh lỗi khiến execution không hoàn tất thành công.

Một assertion failure thường là lỗi kiểm thử cần triage. Một exception bất ngờ có thể do defect sản phẩm, lỗi môi trường hoặc lỗi test code; cần xem stack trace và bằng chứng trước khi phân loại nguyên nhân.

### 6.2. Aborted

Test bắt đầu thực thi nhưng bị hủy theo cơ chế assumption hoặc điều kiện abort của framework. Trong JUnit Jupiter, assumption không thỏa thường phát sinh `TestAbortedException`, và JUnit Platform biểu diễn kết quả test là `ABORTED`.

Ví dụ: test yêu cầu môi trường có biến `PAYMENT_SANDBOX_URL`, nhưng biến đó không được cấp. Nếu đây là điều kiện hợp lệ để test không chạy trong môi trường hiện tại, assumption có thể abort test với lý do.

Aborted không có nghĩa test đã pass. Test cũng chưa xác nhận được hành vi cần kiểm tra. Báo cáo nên giữ lý do abort và số test bị ảnh hưởng.

### 6.3. Skipped

Skipped thường biểu thị test hoặc container không được thực thi do bị vô hiệu hóa hoặc bị điều kiện thực thi loại trước khi bắt đầu. Ví dụ:

~~~java
import org.junit.jupiter.api.Disabled;
import org.junit.jupiter.api.Test;

@Disabled("Waiting for the replacement API")
@Test
void verifiesNewSearchEndpoint() {
    // Test chưa được thực thi.
}
~~~

JUnit Platform có callback `executionSkipped` cho test identifier bị bỏ qua trước khi thực thi. Các điều kiện như `@Disabled` hoặc execution condition có thể dẫn tới trạng thái này.

Skipped cần có lý do và owner. Một test bị skip lâu ngày có thể tạo khoảng trống hồi quy nếu không được theo dõi.

### 6.4. So sánh tổng quát

| Trạng thái | Test đã thực thi? | Ý nghĩa | Hành động |
|---|---|---|---|
| SUCCESSFUL / Passed | Có | Các khẳng định hoàn thành thành công | Lưu kết quả và bằng chứng |
| FAILED | Có | Assertion hoặc exception làm test thất bại | Triage lỗi sản phẩm, test hoặc môi trường |
| ABORTED | Có bắt đầu nhưng bị hủy theo điều kiện | Tiên quyết không đáp ứng hoặc test chủ động abort | Xác định lý do và khả năng chạy ở môi trường phù hợp |
| SKIPPED | Thường không bắt đầu thực thi | Bị disable hoặc loại bởi execution condition | Review lý do, owner và thời hạn |
| BLOCKED | Tùy quy ước của pipeline/quản lý test | Không thể chạy do điều kiện bên ngoài | Xử lý dependency và chạy lại |

`BLOCKED` thường là trạng thái quản lý ở cấp test plan hoặc pipeline, không phải một trong ba giá trị `TestExecutionResult.Status` của JUnit Platform. Không nên mặc định rằng mọi công cụ đều ánh xạ các trạng thái giống nhau.

## 7. Cách JUnit Platform biểu diễn kết quả

JUnit Jupiter chạy trên JUnit Platform. Ở tầng Platform, kết quả của một test hoặc container được biểu diễn bởi `TestExecutionResult`.

### 7.1. Ba trạng thái TestExecutionResult

`TestExecutionResult.Status` có ba giá trị:

- `SUCCESSFUL`: execution hoàn tất thành công.
- `ABORTED`: execution bị abort theo cơ chế framework.
- `FAILED`: execution thất bại do exception.

Ví dụ một listener có thể đọc kết quả khi test kết thúc:

~~~java
import org.junit.platform.engine.TestExecutionResult;
import org.junit.platform.launcher.TestExecutionListener;
import org.junit.platform.launcher.TestIdentifier;

public class ResultListener implements TestExecutionListener {
    @Override
    public void executionFinished(
        TestIdentifier identifier,
        TestExecutionResult result
    ) {
        if (identifier.isTest()) {
            System.out.printf(
                "%s -> %s%n",
                identifier.getDisplayName(),
                result.getStatus()
            );
        }
    }
}
~~~

Đây là ví dụ rút gọn. Trong hệ thống thực tế, listener cần lưu run ID, unique ID, thời gian, exception và metadata cần thiết; tránh chỉ ghi display name vì tên hiển thị có thể thay đổi.

### 7.2. executionSkipped và executionFinished

JUnit Platform listener có các callback khác nhau:

- `executionSkipped`: identifier bị bỏ qua trước khi thực thi, kèm lý do.
- `executionStarted`: identifier bắt đầu thực thi.
- `executionFinished`: identifier kết thúc, kèm `TestExecutionResult`.

Vì vậy, khi tổng hợp báo cáo, cần phân biệt test bị skip trước khi bắt đầu với test đã bắt đầu rồi bị abort. Không nên suy ra trạng thái chỉ từ việc không có assertion failure.

### 7.3. Test và container

JUnit Platform báo kết quả cho cả test và container. Container có thể là test class hoặc nhóm chứa các test con. Một container có thể kết thúc FAILED vì một test con thất bại, dù bản thân container không phải một test case độc lập.

Khi tính số test pass/fail/aborted, cần lọc đúng test identifier và tránh cộng cả container lẫn test con, nếu không số liệu có thể bị đếm hai lần.

### 7.4. Parameterized test

Mỗi invocation của parameterized test được báo cáo như một lần thực thi riêng. Nếu một invocation bị abort do assumption, các invocation khác vẫn có thể chạy và có trạng thái riêng.

Ví dụ:

~~~java
import static org.junit.jupiter.api.Assumptions.assumeTrue;
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest(name = "case {0}")
@ValueSource(ints = {1, 2, 3})
void validatesSupportedRegion(int regionCode) {
    assumeTrue(
        regionService.isAvailable(regionCode),
        "Region is not enabled in this environment"
    );

    assertTrue(regionService.isSupported(regionCode));
}
~~~

Nếu region 2 không được bật trong môi trường, invocation đó có thể aborted trong khi region 1 và 3 vẫn successful. Báo cáo cần giữ trạng thái từng invocation thay vì chỉ nhìn kết quả tổng của method.

## 8. Đọc báo cáo trong IDE và CI/CD

JUnit Platform cung cấp trạng thái thực thi, nhưng công cụ IDE, Maven Surefire, Gradle và CI có thể trình bày hoặc ánh xạ trạng thái theo cách khác nhau. Cần biết báo cáo đang xem lấy dữ liệu từ tầng nào.

### 8.1. Các số liệu thường gặp

Một test summary có thể bao gồm:

- Tests found: số test được phát hiện.
- Tests started: số test đã bắt đầu thực thi.
- Tests succeeded: số test hoàn thành thành công.
- Tests failed: số test thất bại.
- Tests aborted: số test đã bắt đầu nhưng bị abort.
- Tests skipped: số test không được thực thi.
- Containers found/started/succeeded/failed: số nhóm hoặc container.

Các con số có thể khác nhau tùy launcher, engine, filter và reporter. Luôn xem định nghĩa của công cụ trước khi so sánh giữa các pipeline.

### 8.2. Ví dụ đọc summary

Giả sử một run báo cáo:

| Chỉ số | Số lượng |
|---|---:|
| Tests found | 120 |
| Tests started | 112 |
| Successful | 104 |
| Failed | 3 |
| Aborted | 5 |
| Skipped | 8 |

Cách đọc:

- 120 test được phát hiện.
- 112 test bắt đầu thực thi.
- Trong số test đã bắt đầu, 104 successful, 3 failed và 5 aborted.
- 8 test bị skipped trước khi thực thi.
- Không được tính 5 aborted và 8 skipped là pass.
- 3 failed cần triage; 5 aborted cần kiểm tra điều kiện assumption; 8 skipped cần xem lý do disable/filter.

Tổng số test được phát hiện không đồng nghĩa toàn bộ đã được kiểm tra. Nếu mục tiêu là xác nhận phạm vi hồi quy, cần xem thêm danh sách test không chạy và lý do.

### 8.3. Không suy luận chất lượng chỉ từ tỷ lệ pass

Tỷ lệ pass cao có thể gây hiểu nhầm nếu nhiều test bị skip hoặc abort. Ví dụ, 100 test pass nhưng 40 test quan trọng bị skipped không thể được xem như một run có độ bao phủ đầy đủ.

Nên báo cáo cùng lúc:

- Số test pass/fail/aborted/skipped.
- Tỷ lệ test thực sự được thực thi.
- Lý do và owner của test aborted/skipped.
- Test quan trọng bị bỏ qua.
- Build, môi trường, cấu hình và dữ liệu.
- Các lỗi môi trường hoặc dependency ảnh hưởng kết quả.

### 8.4. Trạng thái job và trạng thái test

Một job CI có thể thất bại vì lệnh build, setup, report upload hoặc policy gate, ngay cả khi các test đã chạy đều successful. Ngược lại, một số pipeline có thể không fail job khi test bị abort hoặc skip.

Cần phân biệt:

- **Test status:** kết quả từng test theo JUnit.
- **Suite status:** kết quả tổng hợp của tập test.
- **Job status:** trạng thái bước chạy trong CI.
- **Release gate status:** quyết định có cho phép bước tiếp theo hay không.

Chính sách gate cần nêu rõ số lượng hoặc tỷ lệ failed, aborted, skipped được chấp nhận, cùng cách xử lý khi report không đầy đủ.

## 9. Phân tích trạng thái và triage

Trạng thái là tín hiệu đầu tiên, không phải kết luận nguyên nhân. Người vận hành cần xem exception, message, stack trace, điều kiện môi trường và lịch sử thay đổi.

### 9.1. Triage test FAILED

Các bước:

1. Xác nhận test ID, invocation hoặc unique ID.
2. Đọc assertion message và expected/actual.
3. Xem stack trace để xác định lỗi phát sinh ở test, fixture hay sản phẩm.
4. Kiểm tra build, môi trường, dữ liệu và cấu hình.
5. Thử tái hiện với điều kiện tương đương.
6. Phân loại thành defect sản phẩm, lỗi test, dữ liệu, môi trường hoặc dependency.
7. Ghi defect hoặc investigation item và liên kết run.

Một assertion failure có thể do expected data sai. Một exception bất ngờ có thể do test setup hoặc dịch vụ không sẵn sàng. Không nên tự động gán mọi FAILED là defect sản phẩm.

### 9.2. Triage test ABORTED

Khi test aborted, xem:

- Assumption nào không thỏa?
- Giá trị hoặc điều kiện nào được kiểm tra?
- Lý do abort có được ghi rõ không?
- Điều kiện đó có thực sự là prerequisite bên ngoài không?
- Test có bị abort do cấu hình sai hoặc dependency outage không?
- Có môi trường khác phù hợp để chạy test không?

Nếu assumption kiểm tra một điều kiện mà sản phẩm phải đáp ứng, test có thể đang dùng sai API. Ví dụ, nếu yêu cầu nói API phải luôn hỗ trợ thanh toán sandbox trong staging, việc sandbox không sẵn sàng có thể là lỗi môi trường cần fail gate thay vì abort và làm giảm số failed.

### 9.3. Triage test SKIPPED

Với skipped, xác định:

- Test bị `@Disabled` hay execution condition nào loại?
- Lý do có còn đúng không?
- Ai sở hữu test bị disable?
- Có thời hạn hoặc ticket theo dõi không?
- Test có thuộc phạm vi bắt buộc của release không?

Một test bị disable vì defect chưa sửa cần liên kết với defect và hiển thị như khoảng trống kiểm thử. Không nên để `@Disabled` tồn tại vô thời hạn mà không có owner.

### 9.4. Tách lỗi sản phẩm và điều kiện môi trường

Ví dụ:

- Sandbox không được cấp trong local developer environment: có thể là assumption hợp lệ cho test tích hợp tùy chọn.
- Sandbox là dependency bắt buộc của staging nhưng endpoint không truy cập được: nên được thể hiện là lỗi môi trường hoặc blocked gate theo chính sách.
- API được gọi thành công nhưng trả kết quả sai: assertion failure, cần điều tra sản phẩm hoặc test data.
- Feature flag không bật cho tenant mà test yêu cầu: kiểm tra cấu hình/fixture; nếu đây là điều kiện bắt buộc, không nên che bằng assumption chung chung.

## 10. Thiết kế test để trạng thái có ý nghĩa

### 10.1. Chỉ dùng assumption cho prerequisite bên ngoài

Một assumption hợp lệ thường kiểm tra điều kiện mà test không kiểm soát trực tiếp và không phải hành vi đang được xác minh, ví dụ môi trường có cung cấp một service tùy chọn hay không.

Không dùng assumption để tránh báo lỗi sản phẩm:

~~~java
// Không nên: nếu service trả kết quả sai thì test bị abort, che defect.
assumeTrue(orderService.total(orderId) == expectedTotal);
~~~

Nên dùng assertion:

~~~java
assertEquals(expectedTotal, orderService.total(orderId));
~~~

Nếu kết quả tổng tiền sai, đây chính là điều test cần phát hiện.

### 10.2. Viết lý do abort rõ ràng

Không dùng assumption không có message nếu lý do có thể không rõ với người vận hành. Message nên cho biết điều kiện nào không đáp ứng và bối cảnh nào cần thiết.

~~~java
assumeTrue(
    testConfig.isExternalSearchEnabled(),
    "External search integration is not enabled for this test environment"
);
~~~

Nếu có thể, ghi thêm environment ID hoặc cấu hình liên quan trong report metadata thay vì nhồi mọi thông tin vào message.

### 10.3. Tránh assumption quá rộng

Một assumption đặt ở đầu test có thể abort toàn bộ các kiểm tra phía sau, kể cả các assertion không phụ thuộc vào điều kiện đó. Nếu chỉ một phần kiểm tra cần prerequisite, hãy dùng `assumingThat` hoặc tách thành test riêng.

Ví dụ, kiểm tra trạng thái đơn hàng không cần payment sandbox có thể chạy bình thường; chỉ phần xác minh giao dịch ngoài mới phụ thuộc sandbox.

### 10.4. Không dùng abort để che lỗi setup bắt buộc

Nếu fixture bắt buộc không tạo được dữ liệu do lỗi API, database hoặc cấu hình, test thường nên fail hoặc bị blocked theo chính sách của suite. Abort chỉ phù hợp khi điều kiện được định nghĩa là optional hoặc ngoài phạm vi của môi trường hiện tại.

Phân loại rõ giúp báo cáo phản ánh đúng mức độ sẵn sàng thay vì làm giảm số lượng failed một cách giả tạo.

## 11. Ví dụ thực tế: kiểm thử thanh toán với assumption

Giả sử nhóm có hai loại môi trường:

- Local: không bắt buộc có payment sandbox.
- Staging: payment sandbox là dependency bắt buộc cho smoke test thanh toán.

### 11.1. Test có điều kiện tùy chọn

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import org.junit.jupiter.api.Test;

class PaymentIntegrationTest {
    @Test
    void approvesSandboxPaymentWhenAvailable() {
        assumeTrue(
            paymentConfig.sandboxAvailable(),
            "Payment sandbox is not configured in this environment"
        );

        PaymentResult result = paymentClient.charge(testPayment());

        assertEquals("APPROVED", result.status());
    }
}
~~~

Trong local, test có thể aborted nếu sandbox không được cấu hình. Trong môi trường có sandbox, test chạy và xác nhận kết quả. Tuy nhiên, nếu staging yêu cầu test này phải chạy, pipeline cần có gate kiểm tra sandbox trước đó và xem aborted là không đạt điều kiện release.

### 11.2. Kiểm tra phần tùy chọn bằng assumingThat

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assumptions.assumingThat;

@Test
void checksOrderAndOptionalReceipt() {
    Order order = orderService.load("order-qa-12");

    assertEquals("PAID", order.status());

    assumingThat(
        receiptConfig.isEnabled(),
        () -> assertEquals("READY", receiptService.status(order.id()))
    );
}
~~~

Nếu receipt feature không được bật, test vẫn kiểm tra trạng thái đơn hàng. Phần assertion receipt được bỏ qua. Báo cáo cần hiểu rằng receipt chưa được xác minh trong run này.

### 11.3. Báo cáo minh họa

| Test | Local | Staging | Diễn giải |
|---|---|---|---|
| Order status | PASS | PASS | Đã thực thi và đạt |
| Payment sandbox flow | ABORTED | PASS | Local không có sandbox; staging đã xác minh |
| Optional receipt | Phần receipt không chạy | PASS | Chỉ có ý nghĩa khi receipt flag bật |
| Invalid coupon | PASS | FAIL | Staging trả kết quả không đúng expected |

Không nên gộp các trạng thái thành một con số pass duy nhất. Mỗi trạng thái thể hiện mức độ bằng chứng khác nhau.

## 12. Báo cáo và truy vết kết quả

Một bản ghi test nên có đủ ngữ cảnh để giải thích trạng thái và tái hiện khi cần.

| Nhóm thông tin | Trường cần lưu |
|---|---|
| Nhận diện | Test ID, display name, unique ID hoặc invocation ID |
| Lần chạy | Run ID, attempt, thời gian bắt đầu/kết thúc |
| Phần mềm | Build, commit, phiên bản dịch vụ |
| Môi trường | Environment, thiết bị, trình duyệt, region nếu liên quan |
| Điều kiện | Config set, feature flag, dữ liệu và prerequisite |
| Kết quả | SUCCESSFUL, FAILED, ABORTED hoặc SKIPPED |
| Lý do | Assertion message, exception hoặc assumption reason |
| Bằng chứng | Stack trace, log, screenshot, trace và report link |
| Truy vết | Requirement, defect, charter hoặc test plan liên quan |

### 12.1. Ví dụ bản ghi từng test

~~~yaml
run_id: RUN-STG-2026-12-11-041
test_id: TC-PAYMENT-APPROVAL
invocation_id: payment-sandbox-flow
build: build-1842
environment: staging
config_set: payment-staging-v3
status: ABORTED
reason: Payment sandbox is not configured
assumption:
  condition: paymentConfig.sandboxAvailable()
  evaluated: false
evidence:
  report: junit-report.xml
  log_reference: ci-job-1842
follow_up:
  owner: qa-platform
  action: verify sandbox configuration
~~~

Đây là cấu trúc minh họa. Hệ thống thực tế có thể dùng XML, JSON hoặc database. Không đưa secret hoặc dữ liệu thanh toán thật vào report.

### 12.2. Giữ trạng thái gốc khi retry

Nếu test fail rồi retry pass, cần giữ cả hai attempt. Không ghi đè lần đầu thành successful mà không lưu lịch sử. Tương tự, nếu test aborted vì assumption, việc chạy lại trong môi trường khác phải có run ID mới và điều kiện môi trường rõ ràng.

Một kết quả cuối có thể tổng hợp thành flaky, retried-success hoặc pass-after-retry theo quy ước của tổ chức, nhưng trạng thái từng attempt phải còn truy cập được.

## 13. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
|---|---|---|
| Dùng assumption để kiểm tra expected result | Che lỗi sản phẩm bằng trạng thái aborted | Dùng assertion cho yêu cầu sản phẩm |
| Coi aborted là passed | Đánh giá quá cao phạm vi đã xác minh | Báo riêng aborted và lý do |
| Coi skipped là aborted | Mất thông tin test chưa bắt đầu | Phân biệt `executionSkipped` với `ABORTED` |
| Dùng `assumingThat` khi cần dừng cả test | Các assertion sau vẫn chạy dù prerequisite không đạt | Dùng `assumeTrue` hoặc tách test |
| Không ghi assumption message | Khó biết vì sao test không chạy | Ghi lý do và điều kiện cụ thể |
| Dùng `assertAll` cho các bước phụ thuộc | Lỗi thứ cấp như NullPointerException làm nhiễu report | Chia nhóm và kiểm tra prerequisite trước |
| Chỉ kiểm tra không ném exception | Hành vi có thể sai nhưng test vẫn pass | Assert kết quả nghiệp vụ và side effect |
| Dùng timeout preemptive cho code có thread-local | Transaction hoặc context có thể sai | Hiểu tác động thread và dùng timeout phù hợp |
| Đếm cả container và test con | Tổng số test bị sai | Tổng hợp đúng test identifiers |
| Chỉ nhìn tỷ lệ pass | Bỏ qua test aborted/skipped và khoảng trống coverage | Đọc đầy đủ các trạng thái và lý do |

## 14. Checklist review trạng thái JUnit

Trước khi chấp nhận kết quả một đợt chạy, hãy xác nhận:

- [ ] Assertion thể hiện đúng yêu cầu hoặc expected result.
- [ ] Expected và actual được truyền đúng thứ tự.
- [ ] Message có ngữ cảnh và không chứa dữ liệu nhạy cảm.
- [ ] `assertAll` chỉ gom các kiểm tra độc lập.
- [ ] Exception được kiểm tra đúng loại và đúng hợp đồng.
- [ ] Timeout phù hợp với tác động và khả năng hủy thao tác.
- [ ] Assumption chỉ kiểm tra prerequisite bên ngoài.
- [ ] `assumingThat` được dùng khi chỉ một phần kiểm tra là tùy chọn.
- [ ] Mỗi assumption có lý do rõ ràng.
- [ ] Aborted không bị tính là passed.
- [ ] Skipped có owner và lý do còn hiệu lực.
- [ ] Failed được triage theo assertion, exception, fixture và môi trường.
- [ ] Báo cáo phân biệt test với container.
- [ ] Parameterized invocation có trạng thái riêng.
- [ ] Mọi attempt và retry đều được giữ để truy vết.
- [ ] Pipeline có policy rõ cho aborted, skipped và report không đầy đủ.

## 15. Chỉ số giúp vận hành test suite

| Chỉ số | Ý nghĩa | Cách sử dụng |
|---|---|---|
| Success rate | Tỷ lệ test successful trong phạm vi xác định | Đọc cùng coverage và số test chưa chạy |
| Failure rate | Tỷ lệ test failed | Phân tích theo nguyên nhân và mức độ |
| Abort rate | Tỷ lệ test aborted | Tìm prerequisite không được đáp ứng hoặc assumption quá rộng |
| Skip rate | Tỷ lệ test bị bỏ qua trước khi thực thi | Theo dõi test disabled và execution condition |
| Blocked count | Số test không thể chạy do dependency hoặc môi trường | Xử lý owner và thời gian gián đoạn |
| Retry rate | Tỷ lệ test cần chạy lại | Phát hiện flaky test và môi trường thiếu ổn định |
| Evidence completeness | Mức đầy đủ của message, stack trace và metadata | Cải thiện khả năng triage |
| Disabled test age | Thời gian test ở trạng thái disabled | Review và khôi phục coverage |

Khi so sánh giữa các build, cần dùng cùng cách tính và cùng phạm vi. Ví dụ, tỷ lệ aborted có thể tăng vì pipeline mới chạy thêm test tích hợp tùy chọn ở local; điều đó không nhất thiết là chất lượng sản phẩm giảm. Phải xem lý do và bối cảnh.

## 16. Nguyên tắc vận hành cần ghi nhớ

- Dùng assertion để xác nhận hành vi và kết quả sản phẩm.
- Dùng assumption cho prerequisite mà test cần để có ý nghĩa.
- Hiểu rõ `assumingThat` chỉ bỏ qua một khối, không abort toàn bộ test.
- Phân biệt FAILED, ABORTED và SKIPPED.
- Không tính test aborted hoặc skipped là pass.
- Giữ lý do assumption và bằng chứng của từng lần chạy.
- Dùng `assertAll` cho các khẳng định độc lập; tránh gom các bước phụ thuộc.
- Kiểm tra exception và timeout theo hợp đồng thực tế.
- Đọc trạng thái ở đúng tầng JUnit Platform, runner, CI job và release gate.
- Giữ lịch sử attempt, retry và invocation để truy vết.
- Theo dõi test disabled hoặc aborted kéo dài như khoảng trống kiểm thử.

Assertion, assumption và trạng thái kết quả là các tín hiệu khác nhau trong vận hành JUnit. Khi nhóm dùng đúng từng cơ chế và đọc đầy đủ trạng thái, báo cáo sẽ phản ánh chính xác điều gì đã được xác minh, điều gì thất bại và điều gì chưa thể chạy. Nhờ đó, việc phân tích defect, đánh giá độ bao phủ và quyết định tiếp tục pipeline có cơ sở rõ ràng hơn.
