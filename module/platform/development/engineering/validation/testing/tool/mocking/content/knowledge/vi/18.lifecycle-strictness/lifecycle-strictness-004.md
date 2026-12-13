# UnnecessaryStubbingException và phần khai báo không được dùng

## 1. Vì sao một test có assertion đúng vẫn có thể thất bại?

Khi kiểm thử service Java bằng Mockito, ta thường viết:

~~~java
when(repository.findById("INV-42"))
    .thenReturn(Optional.of(invoice));
~~~

Câu lệnh trên tạo một **stubbing**: nếu mock `repository` nhận lời gọi `findById("INV-42")` phù hợp, nó trả `Optional.of(invoice)`. Stubbing **không phải** lời gọi nghiệp vụ thực tế đến repository; nó chỉ chuẩn bị phản hồi cho một lời gọi *có thể* diễn ra.

Giả sử test chỉ kiểm tra việc từ chối mã hóa đơn rỗng. Service dừng ngay ở bước validation, chưa gọi `repository.findById(...)`. Nếu test vẫn khai báo stubbing ở trên, Mockito có thể báo:

~~~text
org.mockito.exceptions.misusing.UnnecessaryStubbingException:
Unnecessary stubbings detected.
Clean & maintainable test code requires zero unnecessary code.
...
~~~

Test có thể đã chạy qua `assertThrows(...)` thành công, nhưng **bị đánh dấu thất bại khi Mockito kiểm tra tính nghiêm ngặt ở cuối vòng đời test**.

Đây là hành vi có chủ đích của **strict stubbing**: chỉ ra cấu hình mock không được sử dụng, giúp giảm setup thừa, phát hiện nhánh thực thi không như dự kiến và tránh test khó hiểu.

Trong chương **Vòng đời và độ nghiêm ngặt**, mục tiêu của bài là:

- Hiểu sự khác nhau giữa **tạo stub** và **lời gọi thực tế dùng stub**.
- Nhận diện `UnnecessaryStubbingException` trong JUnit Jupiter với `MockitoExtension`.
- Phát hiện stub dư ở test riêng hoặc `@BeforeEach` dùng chung.
- Sửa nguyên nhân bằng cách xóa, chuyển hoặc tổ chức lại stubbing trước khi cân nhắc `lenient()`.
- Phân biệt *unused stub* với lỗi đối số stub không khớp và lỗi verification.
- Giữ unit test tập trung vào hành vi có ý nghĩa thay vì thiết lập, verify mọi chi tiết bên trong.

## 2. Khi nào một stubbing được xem là “không dùng”?

Một stub thường được tính là **đã sử dụng** khi mã thực thi gọi phương thức trên mock với các đối số **khớp điều kiện stubbing**. Việc xuất hiện ở phần Arrange chưa đủ.

| Tình huống | Stub có được sử dụng không? | Ghi chú |
| --- | --- | --- |
| Đã viết `when(mock.load("A")).thenReturn(value)` rồi service gọi `mock.load("A")` | Có | Lời gọi phù hợp đã nhận phản hồi stub. |
| Đã stub `load("A")` nhưng service không hề gọi `load` | Không | Có thể gây `UnnecessaryStubbingException`. |
| Đã stub `load("A")` nhưng service chỉ gọi `load("B")` | Không khớp stub A | Có thể phát sinh lỗi đối số stubbing không khớp trong chế độ strict; không nên chỉ suy là “stub chưa dùng”. |
| Test chỉ `verify(mock).load("A")` nhưng service chưa từng gọi nó | Không | Verification không tạo ra lời gọi nghiệp vụ. |
| Dùng `doReturn(value).when(mock).load("A")` nhưng không có lời gọi khớp | Không | Đổi cú pháp stubbing không làm stub thành cần thiết. |
| Không tạo stub nào, chỉ dùng mock để `verifyNoInteractions(...)` | Không có stub cần kiểm tra | Đây là test hợp lệ khi hợp đồng yêu cầu không tương tác. |

**Không nên đánh đồng** “mock không được dùng” với “stub không được dùng”. `@Mock Repository repository` tồn tại nhưng không được gọi chưa chắc là lỗi. Điều Mockito muốn cảnh báo là **một câu khai báo hành vi cụ thể** đã được tạo ra mà nhánh test không cần đến.

Ví dụ:

~~~java
when(repository.findById("INV-42"))
    .thenReturn(Optional.empty()); // Stubbing.

// Nếu test không chạy service làm phát sinh findById("INV-42"),
// stub trên vẫn chưa được dùng.
~~~

Việc dùng `thenReturn(...)`, `doReturn(...)`, `thenThrow(...)` hoặc `doThrow(...)` không làm thay đổi nguyên tắc: **stubbing không được dùng vẫn là stubbing thừa**, nếu nó thuộc phạm vi kiểm tra strictness.

## 3. Vì sao Mockito kiểm tra ở cuối vòng đời test?

Khi dùng `@ExtendWith(MockitoExtension.class)` trong JUnit Jupiter, extension quản lý việc khởi tạo mock và kiểm tra chất lượng cấu hình khi kết thúc mỗi test theo chế độ strict stubbing mặc định.

Một vòng đời điển hình:

~~~text
JUnit Jupiter bắt đầu test
          |
          v
MockitoExtension tạo và quản lý @Mock
          |
          v
@BeforeEach (nếu có) và phần Arrange
    when(...).thenReturn(...)
          |
          v
Act: gọi service thật
          |
          v
Assert: kiểm tra kết quả / tương tác
          |
          v
MockitoExtension kết thúc phiên quản lý mock
          |
          +--> Stub nào không được dùng?
          |
          +--> Có thể báo UnnecessaryStubbingException
          |
          v
JUnit tổng hợp kết quả test
~~~

Vì thế, thông báo exception có thể xuất hiện **sau các assertion đã thành công**. Đây không phải bằng chứng `assertEquals` hay `assertThrows` hoạt động sai. Nó báo **đầu vào kiểm thử được khai báo dư** hoặc **service không đi vào nhánh mà test nghĩ sẽ đi vào**.

Strictness còn phụ thuộc công cụ quản lý lifecycle. MockitoExtension có cấu hình strict mặc định, trong khi một mock tạo bằng `Mockito.mock(...)` mà không có một phiên kiểm tra strictness tương đương không nhất thiết tự phát sinh cùng loại cảnh báo lúc cuối test. **Đừng tắt extension chỉ để làm mất lỗi:** như vậy có thể làm mất một cơ chế phát hiện test kém chất lượng.

## 4. Ví dụ hoàn chỉnh JUnit 5/Mockito: stubbing đúng nhu cầu từng test

Xét một chức năng gửi nhắc nhở thanh toán. `ReminderService` chỉ gửi email cho hóa đơn quá hạn:

1. Từ chối ID rỗng trước khi truy vấn dữ liệu.
2. Tìm hóa đơn bằng `InvoiceRepository`.
3. Nếu không thấy hóa đơn, ném exception.
4. Nếu hóa đơn chưa quá hạn, không gửi thông báo.
5. Nếu quá hạn, gửi một thông báo qua `NotificationGateway`.

Trong unit test, **`ReminderService` là đối tượng thật**, còn repository và gateway là mock. Mỗi test chỉ stub đúng nhánh dữ liệu nó sử dụng.

### Dependency kiểm thử

Ví dụ sử dụng **Java 17**, JUnit Jupiter và Mockito. Nếu dự án Maven đã cấu hình test runner hỗ trợ JUnit Platform, các dependency thử nghiệm có thể là:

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

Đây là bộ phiên bản được ghim để minh họa, không hàm ý là phiên bản mới nhất. Dự án thực tế nên dùng tập dependency và test runner tương thích theo build của mình.

### Code tự chứa và độc lập giữa các test

Tạo file `src/test/java/demo/UnnecessaryStubbingTest.java`:

~~~java
package demo;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class UnnecessaryStubbingTest {

    record Invoice(String id, String email, boolean overdue) {}

    interface InvoiceRepository {
        Optional<Invoice> findById(String invoiceId);
    }

    interface NotificationGateway {
        void sendReminder(String email, String invoiceId);
    }

    static final class ReminderService {
        private final InvoiceRepository invoices;
        private final NotificationGateway notifications;

        ReminderService(InvoiceRepository invoices,
                        NotificationGateway notifications) {
            this.invoices = invoices;
            this.notifications = notifications;
        }

        boolean remind(String invoiceId) {
            if (invoiceId == null || invoiceId.isBlank()) {
                throw new IllegalArgumentException(
                    "Mã hóa đơn không hợp lệ");
            }

            Invoice invoice = invoices.findById(invoiceId)
                .orElseThrow(() ->
                    new IllegalArgumentException(
                        "Không tìm thấy hóa đơn"));

            if (!invoice.overdue()) {
                return false;
            }

            notifications.sendReminder(
                invoice.email(), invoice.id());
            return true;
        }
    }

    @Mock InvoiceRepository repository;
    @Mock NotificationGateway notifications;

    @Test
    void overdueInvoiceSendsOneReminder() {
        // Arrange: stub NÀY được sử dụng trong nhánh test.
        when(repository.findById("INV-101"))
            .thenReturn(Optional.of(
                new Invoice("INV-101", "lan@example.com", true)));

        ReminderService service =
            new ReminderService(repository, notifications);

        assertTrue(service.remind("INV-101"));
        verify(notifications)
            .sendReminder("lan@example.com", "INV-101");
    }

    @Test
    void notOverdueInvoiceDoesNotSendReminder() {
        when(repository.findById("INV-102"))
            .thenReturn(Optional.of(
                new Invoice("INV-102", "minh@example.com", false)));

        ReminderService service =
            new ReminderService(repository, notifications);

        assertFalse(service.remind("INV-102"));
        verifyNoInteractions(notifications);
    }

    @Test
    void missingInvoiceFailsWithoutNotification() {
        // Stub trả Optional.empty() được service gọi thật.
        when(repository.findById("INV-404"))
            .thenReturn(Optional.empty());

        ReminderService service =
            new ReminderService(repository, notifications);

        assertThrows(IllegalArgumentException.class,
            () -> service.remind("INV-404"));
        verifyNoInteractions(notifications);
    }

    @Test
    void blankIdIsRejectedBeforeAccessingAnyPort() {
        // KHÔNG stub repository: service dừng trước bước truy vấn.
        ReminderService service =
            new ReminderService(repository, notifications);

        assertThrows(IllegalArgumentException.class,
            () -> service.remind(" "));
        verifyNoInteractions(repository, notifications);
    }
}
~~~

Trong cả bốn test, không có stub nào bị khai báo để “phòng hờ”:

- Test hóa đơn quá hạn cần một stub trả hóa đơn quá hạn.
- Test chưa quá hạn cần một stub **khác**, trả hóa đơn chưa quá hạn.
- Test không tìm thấy cần `Optional.empty()`, và thực tế service gọi đúng stub đó.
- Test ID rỗng **không cần stub nào**, bởi hợp đồng yêu cầu validation trước khi truy vấn.

Không có `@BeforeEach` bắt buộc phải tạo stub dùng chung. Việc bỏ setup thừa giúp đọc từng test biết chính xác dữ liệu giả định.

Chạy trong dự án Maven có plugin Surefire phù hợp:

~~~powershell
mvn -Dtest=UnnecessaryStubbingTest test
~~~

Kết quả kỳ vọng là **4 tests, 0 failures, 0 errors** trong cấu hình MockitoExtension strict mặc định. Đây là kết quả dự kiến theo mã ví dụ; bài học không yêu cầu thực thi Maven hoặc Gradle trong quá trình viết nội dung.

## 5. Cố ý tạo `UnnecessaryStubbingException` để hiểu nguyên nhân

Đoạn sau là **ví dụ cố ý sai**. Không chèn nguyên trạng vào lớp bốn test đang pass nếu chưa muốn quan sát thất bại:

~~~java
@Test
void unnecessaryStubMakesTheTestFailUnderStrictStubs() {
    when(repository.findById("INV-101"))
        .thenReturn(Optional.of(
            new Invoice("INV-101", "lan@example.com", true)));

    ReminderService service =
        new ReminderService(repository, notifications);

    // Dữ liệu đầu vào bị từ chối trước khi findById được gọi.
    assertThrows(IllegalArgumentException.class,
        () -> service.remind(" "));
}
~~~

Mockito ghi nhận stubbing tại dòng `when(repository.findById("INV-101"))`, nhưng service **không gọi** `findById("INV-101")`. Assertion về exception có thể pass; đến lúc extension kiểm tra stub chưa dùng, test vẫn bị đánh dấu thất bại.

Một cách làm sai khác:

~~~java
@Test
void unrelatedAssertionDoesNotMakeAStubNecessary() {
    when(repository.findById("INV-101"))
        .thenReturn(Optional.empty());

    assertEquals(4, 2 + 2);
}
~~~

Test không kiểm tra `ReminderService` và không dùng repository. Stub trên hoàn toàn không liên quan; **xóa nó** là cách sửa đúng, không cần làm lenient.

### Thử nghiệm với `verify` không giải quyết vấn đề

Không thể “đánh dấu đã dùng” bằng cách thêm:

~~~java
// SAI nếu service chưa gọi repository:
// verify(repository).findById("INV-101");
~~~

Verification sẽ thất bại vì không có lời gọi thực tế. Nếu mục tiêu của test là không được truy vấn repository, hãy dùng `verifyNoInteractions(repository)` và **không khai báo stub**. Chỉ thêm verification cho những tương tác thật sự thuộc hợp đồng.

## 6. Bẫy `@BeforeEach`: setup tiện nhưng dễ thành thừa

Một nhóm test hay dùng chung dữ liệu như sau:

~~~java
@BeforeEach
void setUp() {
    when(repository.findById("INV-101"))
        .thenReturn(Optional.of(
            new Invoice("INV-101", "lan@example.com", true)));
}
~~~

Giả sử nhóm test này vừa có `overdueInvoiceSendsOneReminder()` vừa có `blankIdIsRejectedBeforeAccessingAnyPort()`. Test thứ nhất dùng stub, nhưng test thứ hai **không cần tìm hóa đơn**. Với vòng đời quản lý strictness theo từng test, cấu hình `@BeforeEach` có thể tạo **stub không dùng ở test thứ hai**.

**Lưu ý cách diễn giải:** hành vi báo cáo chính xác còn phụ thuộc runner, extension và phạm vi phiên Mockito. Điều nên nhớ về mặt thiết kế là **không tạo stub dùng chung nếu một số nhánh hoàn toàn không cần nó**.

### Sửa bằng cách đưa stubbing tới đúng test

Thay vì:

~~~java
@BeforeEach
void setUp() {
    when(repository.findById("INV-101"))
        .thenReturn(Optional.of(invoice));
}
~~~

hãy dùng:

~~~java
@Test
void sendsReminder() {
    Invoice invoice =
        new Invoice("INV-101", "lan@example.com", true);
    when(repository.findById("INV-101"))
        .thenReturn(Optional.of(invoice));

    ReminderService service =
        new ReminderService(repository, notifications);

    assertTrue(service.remind("INV-101"));
    verify(notifications)
        .sendReminder("lan@example.com", "INV-101");
}
~~~

Trong ví dụ rút gọn, các kiểu và trường mock có sẵn trong lớp `UnnecessaryStubbingTest`. Đặt stubbing **ngay trong test cần nó** giúp người đọc không phải tìm setup ở nơi khác, giảm nguy cơ giữ lại dữ liệu không dùng sau refactor.

Nếu nhiều test cần cùng cách tạo dữ liệu, hãy tái sử dụng **factory tạo object** thay vì một hàm tự động stub mock:

~~~java
private static Invoice overdueInvoice(String id, String email) {
    return new Invoice(id, email, true);
}

// Test nào cần thì tự dùng:
when(repository.findById("INV-101"))
    .thenReturn(Optional.of(
        overdueInvoice("INV-101", "lan@example.com")));
~~~

Factory này chỉ tạo giá trị test khi được gọi; nó **không đăng ký một stubbing ngoài ý muốn**. Nhờ vậy, test giữ rõ mối quan hệ giữa dữ liệu đầu vào và nhánh cần kiểm tra.

## 7. Ba cách sửa lỗi và khi nào dùng `lenient()`

Khi gặp `UnnecessaryStubbingException`, sửa theo thứ tự ưu tiên:

| Cách làm | Khi phù hợp | Đánh giá |
| --- | --- | --- |
| **Xóa stub thừa** | Service không cần phương thức đó trong kịch bản. | Tốt nhất nếu stub thực sự không liên quan. |
| **Chuyển stub vào test phù hợp** | Setup dùng chung chỉ được sử dụng ở một số test. | Giúp dữ liệu rõ và các test độc lập. |
| **Sửa hành vi hoặc giả định của test** | Test đáng lẽ phải gọi stub nhưng thực tế rẽ nhánh khác. | Điều tra logic thật trước khi quyết định thay mã. |
| **Đánh dấu lenient có chọn lọc** | Stub thật sự tùy chọn trong một kịch bản phức tạp và chưa thể đơn giản hóa. | Dùng hạn chế vì làm mất kiểm tra strictness cho stub đó. |
| **Tắt strictness toàn lớp/phiên** | Chỉ khi có ràng buộc kỹ thuật đặc biệt và lý do được ghi rõ. | Không phải cách sửa mặc định. |

### `Mockito.lenient()` áp dụng cho một stubbing

~~~java
lenient().when(repository.findById("INV-101"))
    .thenReturn(Optional.of(
        new Invoice("INV-101", "lan@example.com", true)));
~~~

Đây là cú pháp hợp lệ để khai báo stub theo chế độ **lenient**. Nó có thể bỏ qua kiểm tra “stub không được dùng” và một số kiểm tra đối số stubbing không khớp đối với **stub được đánh dấu**.

Tuy nhiên, với test `blankIdIsRejectedBeforeAccessingAnyPort()`, **không cần dùng lenient**: xóa hoàn toàn stub mới là giải pháp đúng. Nếu nhìn thấy rất nhiều `lenient()` trong một nhóm test, có khả năng bộ setup quá rộng hoặc các test đang phụ thuộc gián tiếp vào trạng thái khó hiểu.

**Ngoại lệ hợp lý:** một fixture phức tạp thực sự dùng chung cho các nhánh có điều kiện khác nhau, việc tách chưa khả thi, và nhóm đã hiểu rõ vì sao stubbing là tùy chọn. Khi đó, đánh dấu **chính stub** ấy lenient có phạm vi hẹp hơn tắt strictness cho toàn bộ lớp.

### Cấu hình strictness cho lớp JUnit Jupiter

Mockito cho phép chọn chế độ ở cấp lớp kiểm thử khi dùng extension:

~~~java
import org.mockito.junit.jupiter.MockitoSettings;
import org.mockito.quality.Strictness;

@MockitoSettings(strictness = Strictness.LENIENT)
class LegacyTest {
    // Chỉ minh họa cấu hình; không khuyến nghị dùng mặc định.
}
~~~

Ví dụ này là đoạn minh họa cú pháp, không phải lớp test đầy đủ. `LENIENT` không phải phương án ưu tiên cho một stub thừa đơn lẻ vì nó giảm mức phát hiện cấu hình sai trên toàn bộ test thuộc phạm vi đó.

## 8. `STRICT_STUBS`, `WARN` và `LENIENT` khác nhau ra sao?

| Chế độ strictness | Mục tiêu | Điểm đánh đổi |
| --- | --- | --- |
| `Strictness.STRICT_STUBS` | Phát hiện stub không dùng và nhiều trường hợp stub sai đối số; hỗ trợ test sạch, bớt cấu hình thừa. | Test có setup dư sẽ thất bại và cần dọn lại. |
| `Strictness.WARN` | Cung cấp cảnh báo/gợi ý về stubbing đáng nghi qua cơ chế báo cáo tương ứng. | Cảnh báo dễ bị bỏ qua nếu không theo dõi đầu ra test. |
| `Strictness.LENIENT` | Không thực hiện các kiểm tra nghiêm ngặt này đối với phạm vi áp dụng. | Test có thể giữ stub cũ, che lỗi rẽ nhánh hoặc điều kiện đối sánh. |

Với **`MockitoExtension`**, cấu hình mặc định thông dụng là strict stubbing (`STRICT_STUBS`). Nếu một dự án dùng một loại runner, session hoặc tích hợp Mockito khác, hãy kiểm tra strictness thực tế của bộ test thay vì suy luận chỉ từ annotation `@Mock`.

Không cần đổi sang `LENIENT` chỉ vì một test mới xuất hiện `UnnecessaryStubbingException`. Exception thường mang thông tin hữu ích về một đoạn setup có thể loại bỏ ngay.

## 9. Phân biệt với `PotentialStubbingProblem` và lỗi verification

`UnnecessaryStubbingException` tập trung vào **stubbing chưa được dùng**. Nhưng với strict stubbing, lỗi do **lời gọi thực tế dùng đối số khác** cũng rất đáng chú ý.

Giả sử:

~~~java
when(repository.findById("INV-101"))
    .thenReturn(Optional.of(
        new Invoice("INV-101", "lan@example.com", true)));

// Service thực tế đi tìm "INV-102" thay vì "INV-101".
service.remind("INV-102");
~~~

Tùy cấu hình và ngữ cảnh, Mockito có thể phát hiện *stubbing argument mismatch* và báo `PotentialStubbingProblem`. Một số trường hợp lời gọi không khớp còn dẫn đến giá trị mặc định từ mock, exception khác trong logic service, hoặc một stub bị báo chưa sử dụng ở cuối test.

Điểm quan trọng là **không chữa bằng cách thay toàn bộ đối số thành `anyString()`** cho test xanh:

~~~java
// Có thể quá rộng nếu mã hóa đơn phải khớp chính xác.
when(repository.findById(anyString()))
    .thenReturn(Optional.of(invoice));
~~~

Matcher quá rộng có thể che lỗi service truyền nhầm ID. Hãy tìm nguyên nhân: request sai, stub dùng nhầm ID hay service thật có bug? Giữ `eq("INV-101")` hoặc literal khi giá trị cụ thể là một phần hợp đồng.

So sánh:

| Lỗi | Câu hỏi cần đặt ra | Hướng xử lý |
| --- | --- | --- |
| `UnnecessaryStubbingException` | Vì sao khai báo một stub mà nhánh test không dùng? | Xóa, di chuyển, hoặc sửa giả định về nhánh cần test. |
| `PotentialStubbingProblem` | Vì sao mock nhận đối số khác với stub strict đã khai báo? | Đối chiếu đầu vào, dữ liệu, matcher và logic nghiệp vụ. |
| `Wanted but not invoked` từ `verify` | Tại sao tương tác mong đợi không xảy ra? | Kiểm tra bước Act, nhánh nghiệp vụ, instance mock. |
| `TooManyActualInvocations` | Vì sao một tương tác xảy ra nhiều lần hơn hợp đồng? | Kiểm tra gọi lặp, retry và số lần cần verify. |
| `InvalidUseOfMatchersException` | Có trộn literal và matcher trong một lời gọi không? | Dùng matcher cho toàn bộ danh sách đối số nếu đã dùng một matcher. |

**Phân biệt strictness và verification:** strict stubbing kiểm tra **chất lượng cấu hình mock**, còn `verify(mock).method(...)` là assertion về **tương tác đã xảy ra**. Hai cơ chế bổ sung nhau; không phải cứ có strictness là phải verify mọi lời gọi.

## 10. Tránh “sửa cho hết lỗi” bằng cách làm test dễ vỡ

Khi một stub thừa bị phát hiện, đừng phản xạ thêm lời gọi hoặc verification không cần thiết chỉ để Mockito coi stubbing là được dùng.

Ví dụ: test đang xác nhận nhập ID rỗng phải bị từ chối. Hành vi đúng là service **không truy vấn repository**. Việc sửa service để gọi repository trước validation chỉ để tận dụng stub sẽ **làm hỏng yêu cầu nghiệp vụ**.

Các nguyên tắc nên áp dụng:

1. **Stub đúng dữ liệu cho đúng kịch bản.** Một test về validation không cần stub repository; test quá hạn mới cần hóa đơn quá hạn.
2. **Đặt stubbing gần bước Act.** Tránh khai báo hành vi từ xa ở setup toàn cục nếu không cần.
3. **Dùng dữ liệu có ý nghĩa.** ID và email phù hợp hợp đồng, matcher không quá rộng để che sai sót.
4. **Xác minh tác động tại ranh giới.** Ví dụ nhánh quá hạn gửi đúng một thông báo; nhánh không hợp lệ không gọi gateway.
5. **Không verify mọi chi tiết.** Strictness không yêu cầu xác nhận mọi helper, getter hoặc thứ tự gọi nội bộ.
6. **Giữ từng test độc lập.** Không dựa vào mock, stub hoặc lượt gọi còn lại từ test khác.
7. **Không dùng strictness để thay integration test.** Mock trả kết quả dựng sẵn; repository và notification adapter thật vẫn cần test cấp phù hợp.

### Stubbing dùng chung cho nhiều nhánh: cân nhắc factory hoặc fake

Nếu một bộ test cần các hóa đơn có nhiều trạng thái, thay vì hàng loạt `lenient()`, có thể tạo factory dữ liệu:

~~~java
private static Invoice invoice(
        String id, String email, boolean overdue) {
    return new Invoice(id, email, overdue);
}
~~~

Test tự quyết định khi nào gọi `when(...)` với dữ liệu từ factory. Nếu cần repository có trạng thái phong phú, nhiều phương thức và nhiều lần cập nhật, một **fake in-memory** có thể rõ ràng hơn hàng chục stub Mockito, nhưng phải bảo đảm fake phản ánh hợp đồng của adapter thật.

## 11. Bài thực hành

Thực hiện lần lượt với `UnnecessaryStubbingTest`, mỗi lần trong một test thí nghiệm riêng:

1. **Tạo stub thừa:** thêm `when(repository.findById("INV-101")).thenReturn(...)` vào `blankIdIsRejectedBeforeAccessingAnyPort`. Chạy test, giải thích vì sao assertion validation vẫn đúng nhưng strictness có thể báo `UnnecessaryStubbingException`. Xóa dòng đó.
2. **Dọn setup:** đưa stub của `INV-101` vào `@BeforeEach` và để cả test ID rỗng dùng chung setup. Xác định test nào thật sự cần stub rồi chuyển nó trở lại đúng test.
3. **Quan sát stub sai đối số:** stub `findById("INV-101")` nhưng gọi `service.remind("INV-102")`. Phân biệt nguy cơ mismatch với trường hợp không gọi repository.
4. **Thử `lenient()` có chủ đích:** đánh dấu stub không dùng ở test thí nghiệm là lenient để quan sát thay đổi. Sau đó khôi phục strictness và **xóa stub không cần thiết**.
5. **Kiểm tra không có tương tác:** giữ test ID rỗng không có stub; dùng `verifyNoInteractions(repository, notifications)` để xác nhận validation diễn ra trước tác động ngoài.
6. **Mở rộng nhánh nghiệp vụ:** thêm hóa đơn không quá hạn và kiểm tra `assertFalse(...)` cùng `verifyNoInteractions(notifications)`. Chỉ stub repository trả đúng hóa đơn trong test ấy.

### Checklist khi gặp `UnnecessaryStubbingException`

- Dòng stubbing được chỉ ra có thuộc test hiện tại hay nằm trong `@BeforeEach`?
- Sau bước Act, service có thực sự đi vào nhánh cần gọi mock đó không?
- Tên phương thức, ID và matcher của stub có khớp lời gọi thực tế không?
- Stub có tồn tại chỉ vì copy-paste hoặc setup cho test khác?
- Có thể **xóa hoặc di chuyển** stub thay vì đánh dấu lenient không?
- Nếu giữ lenient, có lý do cụ thể về stubbing tùy chọn và test vẫn kiểm tra hợp đồng đúng không?

**Tiêu chí hoàn thành:** người học giải thích được rằng một stubbing không được dùng có thể khiến test thất bại dưới `STRICT_STUBS` dù assertion đã pass; biết xử lý stubbing dư trong `@BeforeEach`; và hiểu khi nào `lenient()` là ngoại lệ có giới hạn chứ không phải cách làm mặc định.

**Ghi nhớ:** `UnnecessaryStubbingException` thường là **tín hiệu dọn dẹp test**, không phải lý do tắt MockitoExtension hoặc thêm verification cho có. Hãy tạo stub ngay nơi cần, chỉ định đối số phản ánh yêu cầu nghiệp vụ, để strict stubbing giúp phát hiện setup thừa và giữ unit test dễ đọc, độc lập, ít vỡ khi refactor.
