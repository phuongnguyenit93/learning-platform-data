# `verify` và ý nghĩa của một lần gọi mặc định

## 1. Vì sao cần kiểm chứng tương tác?

Trong **unit test Java**, Mockito giúp thay thế các phụ thuộc như repository, cổng gửi email hoặc HTTP client bằng **mock**. Ta thường dùng `when(...).thenReturn(...)` để quy định **phụ thuộc trả về gì** (*stubbing*) và `verify(...)` để xác nhận **đơn vị đang kiểm thử đã gọi phụ thuộc như thế nào** (*interaction verification*).

Ví dụ, khi gửi một hóa đơn đã được phê duyệt, yêu cầu nghiệp vụ có thể là **gửi đúng một email**. Nếu service gửi hai lần, khách hàng có thể nhận thông báo trùng lặp. Trong trường hợp ấy, số lần gọi cổng email là hành vi đáng kiểm tra.

Mockito cung cấp cú pháp cơ bản:

~~~java
verify(mailGateway).sendInvoice("lan@example.com", "INV-42");
~~~

**Ý nghĩa chính xác:** trong các tương tác đã được ghi nhận trên `mailGateway`, Mockito mong đợi lời gọi `sendInvoice("lan@example.com", "INV-42")` xảy ra **đúng một lần**.

Cú pháp trên tương đương:

~~~java
verify(mailGateway, times(1))
    .sendInvoice("lan@example.com", "INV-42");
~~~

Đây là **quy tắc mặc định của `verify(mock)`**, không phải quy tắc mặc định của tất cả thao tác trong Mockito. Một lời gọi không được stub có thể trả giá trị mặc định; còn `verify` không cấu hình giá trị trả về, mà kiểm tra lịch sử lời gọi đến mock.

## 2. `verify(mock)` kiểm tra điều gì?

Xét interface đơn giản:

~~~java
interface MailGateway {
    void sendInvoice(String email, String invoiceId);
}
~~~

Nếu `mailGateway` là mock, các tình huống sau có kết quả khác nhau:

| Tương tác đã xảy ra trước verification | `verify(mailGateway).sendInvoice("lan@example.com", "INV-42")` | Giải thích |
| --- | --- | --- |
| Không có lời gọi nào | Thất bại | Thiếu lời gọi mong đợi. |
| Gọi đúng đối số một lần | Thành công | Đúng một tương tác khớp. |
| Gọi đúng đối số hai lần | Thất bại | Nhiều hơn một tương tác khớp. |
| Gọi một lần với email khác | Thất bại | Không có lời gọi khớp cả hai đối số. |
| Gọi đúng đối số một lần và một lời gọi khác với đối số khác | Thành công đối với verification này | `verify` đang đếm lời gọi **khớp điều kiện**, không mặc định cấm mọi lời gọi khác. |

**Hai điều cần phân biệt:**

1. **Đúng một lần cho lời gọi được mô tả**, gồm tên phương thức và điều kiện đối sánh tham số, **không phải** “mock chỉ được có duy nhất một tương tác”.
2. `verify(...)` cần chạy **sau hành động của service**. Bản thân biểu thức verification không thực hiện nghiệp vụ và không thay thế lời gọi thật đã xảy ra.

Mockito dùng `equals(...)` để đối sánh đối số cụ thể theo cách thông thường. Nếu một tham số là đối tượng phức tạp, ta có thể dùng `eq(...)`, `argThat(...)` hoặc `ArgumentCaptor`; nhưng không cần thêm matcher khi truyền toàn bộ giá trị cụ thể đã đủ rõ.

## 3. Ví dụ tự chứa: service gửi hóa đơn đúng một lần

Ta xây dựng `InvoiceDispatchService` có ba cộng tác viên:

- `InvoiceRepository` tìm hóa đơn từ mã hóa đơn.
- `MailGateway` thực hiện thao tác gửi hóa đơn.
- `AuditTrail` ghi dấu sự kiện đã yêu cầu gửi.

Trong **unit test**, cả ba là mock. `InvoiceDispatchService` vẫn là đối tượng thật chứa quy tắc nghiệp vụ: chỉ gửi hóa đơn đã được phê duyệt; nếu thiếu hóa đơn hoặc chưa được phê duyệt thì không gửi email.

Ví dụ sử dụng Java 17, JUnit Jupiter và Mockito. Trong `pom.xml` của một dự án Maven đã có cấu hình chạy JUnit 5, các dependency kiểm thử có thể khai báo:

~~~xml
<dependencies>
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
</dependencies>
~~~

Đây là các phiên bản minh họa được ghim, không phải tuyên bố về bản phát hành mới nhất. Hãy dùng dependency và test runner tương thích theo cấu hình dự án thực tế.

Tạo file `src/test/java/demo/InvoiceDispatchServiceTest.java`:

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
class InvoiceDispatchServiceTest {

    record Invoice(String id, String recipient, boolean approved) {}

    interface InvoiceRepository {
        Optional<Invoice> findById(String invoiceId);
    }

    interface MailGateway {
        void sendInvoice(String recipient, String invoiceId);
    }

    interface AuditTrail {
        void recordSent(String invoiceId);
    }

    static final class InvoiceDispatchService {
        private final InvoiceRepository repository;
        private final MailGateway mail;
        private final AuditTrail audit;

        InvoiceDispatchService(InvoiceRepository repository,
                               MailGateway mail,
                               AuditTrail audit) {
            this.repository = repository;
            this.mail = mail;
            this.audit = audit;
        }

        void dispatch(String invoiceId) {
            Invoice invoice = repository.findById(invoiceId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Không có hóa đơn"));

            if (!invoice.approved()) {
                throw new IllegalStateException(
                    "Hóa đơn chưa được phê duyệt");
            }

            mail.sendInvoice(invoice.recipient(), invoice.id());
            audit.recordSent(invoice.id());
        }
    }

    @Mock InvoiceRepository repository;
    @Mock MailGateway mail;
    @Mock AuditTrail audit;

    @Test
    void approvedInvoiceTriggersExactlyOneMailSend() {
        Invoice invoice =
            new Invoice("INV-42", "lan@example.com", true);
        when(repository.findById("INV-42"))
            .thenReturn(Optional.of(invoice));

        InvoiceDispatchService service =
            new InvoiceDispatchService(repository, mail, audit);

        // Act: chạy service thật.
        service.dispatch("INV-42");

        // Mặc định verify(...) chính là times(1).
        verify(mail).sendInvoice("lan@example.com", "INV-42");
        // Viết rõ times(1) nếu số lần là trọng tâm đọc hiểu.
        verify(audit, times(1)).recordSent("INV-42");
    }

    @Test
    void unapprovedInvoiceDoesNotContactOutgoingPorts() {
        Invoice invoice =
            new Invoice("INV-43", "minh@example.com", false);
        when(repository.findById("INV-43"))
            .thenReturn(Optional.of(invoice));

        InvoiceDispatchService service =
            new InvoiceDispatchService(repository, mail, audit);

        assertThrows(IllegalStateException.class,
            () -> service.dispatch("INV-43"));

        verifyNoInteractions(mail, audit);
    }

    @Test
    void missingInvoiceDoesNotSendAnything() {
        when(repository.findById("INV-404"))
            .thenReturn(Optional.empty());

        InvoiceDispatchService service =
            new InvoiceDispatchService(repository, mail, audit);

        assertThrows(IllegalArgumentException.class,
            () -> service.dispatch("INV-404"));

        verifyNoInteractions(mail, audit);
    }
}
~~~

Điểm đáng chú ý trong ví dụ:

- `@ExtendWith(MockitoExtension.class)` tạo các trường `@Mock` cho mỗi test JUnit Jupiter.
- `when(repository.findById(...))` **stub dữ liệu đầu vào** cho service. Điều này không xác minh repository thật có tìm được hóa đơn trong database hay không.
- `service.dispatch(...)` **thực thi logic thật**; mock chỉ đứng ở ranh giới phụ thuộc.
- `verify(mail).sendInvoice(...)` xác nhận **đúng một lần** gửi email cho đúng hóa đơn và người nhận.
- `verify(audit, times(1))` cho thấy dạng tường minh của số lần gọi.
- `verifyNoInteractions(mail, audit)` trong các nhánh lỗi xác nhận **không hề đụng tới** hai cổng có tác động bên ngoài.

Khi có Maven Surefire hỗ trợ JUnit Jupiter, chạy:

~~~powershell
mvn -Dtest=InvoiceDispatchServiceTest test
~~~

Kết quả kỳ vọng là **3 test được phát hiện, 0 failures, 0 errors**. Các ví dụ ở đây không gửi email hay ghi audit thật; chúng chỉ kiểm tra lời gọi đến mock.

## 4. Khi không chỉ có một lần gọi: `times(n)` và `never()`

`verify(mock)` bằng `verify(mock, times(1))`, còn Mockito có các chế độ khác:

| Cú pháp | Ý nghĩa | Khi phù hợp |
| --- | --- | --- |
| `verify(mock).method(args)` | Có đúng **1** lời gọi khớp. | Yêu cầu thực hiện một tác động đúng một lần. |
| `verify(mock, times(1)).method(args)` | Tương đương dạng mặc định, nhấn mạnh số lần. | Muốn làm rõ điều kiện đếm. |
| `verify(mock, times(2)).method(args)` | Có đúng **2** lời gọi khớp. | Logic chủ động gửi hai lần hoặc có giới hạn lần gọi rõ ràng. |
| `verify(mock, never()).method(args)` | Có đúng **0** lời gọi khớp. | Một hành vi cụ thể không được xảy ra. |
| `verify(mock, times(0)).method(args)` | Tương đương `never()`. | Dùng khi biểu diễn số lượng cần là 0. |
| `verify(mock, atLeastOnce()).method(args)` | Có ít nhất một lời gọi khớp. | Chỉ sự tồn tại của lời gọi là yêu cầu, không phải số lượng chính xác. |
| `verify(mock, atMost(2)).method(args)` | Có tối đa hai lời gọi khớp. | Khi hợp đồng xác định giới hạn, không yêu cầu chính xác 1 hoặc 2. |

Với một mock không có stubbing, `void` method mặc định không gây tác động thật nhưng vẫn được ghi nhận:

~~~java
MailGateway mail = mock(MailGateway.class);

mail.sendInvoice("lan@example.com", "INV-42");
mail.sendInvoice("lan@example.com", "INV-42");

verify(mail, times(2))
    .sendInvoice("lan@example.com", "INV-42");
~~~

Ở đây `verify(mail).sendInvoice(...)` sẽ **thất bại**, vì có hai lời gọi khớp, không phải một. `times(2)` mới phù hợp với lịch sử đã thực sự xảy ra.

Tuy vậy, **đừng đổi `times(1)` thành `times(2)` chỉ để test xanh**. Nếu yêu cầu nghiệp vụ là không gửi thông báo trùng, phải sửa service để tránh gọi hai lần. Verification cần phản ánh hợp đồng, không chạy theo implementation sai.

## 5. Đối số là một phần của điều kiện đếm

Giả sử mock đã ghi lại:

~~~java
mail.sendInvoice("lan@example.com", "INV-42");
mail.sendInvoice("minh@example.com", "INV-43");
~~~

Lúc đó:

~~~java
verify(mail).sendInvoice("lan@example.com", "INV-42");
verify(mail).sendInvoice("minh@example.com", "INV-43");
~~~

Cả hai câu đều pass, bởi **mỗi tổ hợp đối số xuất hiện đúng một lần**. Tại thời điểm này mock đã nhận hai tương tác, nhưng không tương tác nào khớp hai lần với điều kiện của từng `verify`.

Nếu muốn kiểm tra một nhóm lời gọi, có thể dùng argument matcher:

~~~java
verify(mail, times(2))
    .sendInvoice(anyString(), anyString());
~~~

Đoạn trên đếm lời gọi `sendInvoice` có hai đối số chuỗi **khác `null`**, không kiểm tra đúng email hay mã hóa đơn. `anyString()` là matcher có kiểu và thường không khớp `null`. Nếu cần kiểm tra cả giá trị `null`, phải chọn matcher phù hợp với hợp đồng.

Khi dùng matcher cho một đối số, **tất cả đối số cùng lời gọi phải là matcher**:

~~~java
verify(mail).sendInvoice(
    eq("lan@example.com"), anyString());

// SAI: trộn literal và matcher trong cùng lời gọi.
// verify(mail).sendInvoice("lan@example.com", anyString());
~~~

Nếu thông tin người nhận hoặc mã hóa đơn có ý nghĩa nghiệp vụ, ưu tiên đối số cụ thể hoặc `eq(...)` để tránh một stub hoặc verification quá rộng che lỗi truyền sai dữ liệu.

## 6. Phân biệt `never()`, `verifyNoInteractions()` và `verifyNoMoreInteractions()`

Ba cách kiểm tra dễ bị nhầm:

### `never()`: cấm một kiểu lời gọi khớp điều kiện

~~~java
verify(mail, never())
    .sendInvoice("minh@example.com", "INV-43");
~~~

Câu này xác nhận **không có lời gọi** với chính cặp đối số ấy. Nó **không cấm** `mail.sendInvoice("lan@example.com", "INV-42")` hoặc một phương thức khác trên cùng mock.

### `verifyNoInteractions(mock)`: cấm mọi tương tác

~~~java
verifyNoInteractions(mail);
~~~

Nếu mock đã nhận bất kỳ tương tác thực tế nào, phép kiểm tra này sẽ không pass. Đây là lựa chọn phù hợp cho nhánh lỗi mà service **không được gọi cổng gửi email**, bất kể tham số.

### `verifyNoMoreInteractions(mock)`: cấm tương tác còn chưa được xác minh

~~~java
verify(mail).sendInvoice("lan@example.com", "INV-42");
verifyNoMoreInteractions(mail);
~~~

Sau khi xác minh lần gửi trên, câu thứ hai yêu cầu **không còn tương tác chưa được xác minh** với `mail`. Nếu service còn gọi một phương thức khác trên cùng mock, nó có thể làm test thất bại.

**Cảnh báo thiết kế:** `verifyNoMoreInteractions(...)` thường dễ khiến test giòn. Thêm logging, telemetry hoặc một thao tác hợp lệ khác vào cổng có thể làm test fail dù kết quả nghiệp vụ không đổi. Chỉ dùng khi **việc không có tương tác ngoài danh sách thực sự là một cam kết**.

## 7. Một lần gọi mặc định không có nghĩa “phải verify mọi lời gọi”

Không phải mọi tương tác với mock đều đáng được kiểm tra:

- **Nên verify:** service gửi email một lần, thực hiện một lần debit, không ghi dữ liệu khi validation thất bại, hoặc truyền đúng payload qua một cổng tích hợp.
- **Thường không cần verify:** repository getter được gọi chính xác một lần nếu test đã kiểm tra kết quả nghiệp vụ, lời gọi helper không tác động, hoặc thứ tự của hai hoạt động độc lập.
- **Nên ưu tiên assertion:** khi đối tượng đang kiểm thử trả kết quả hoặc thay đổi trạng thái quan sát được, kiểm tra giá trị/ngoại lệ trước; chỉ bổ sung verification khi tương tác bản thân nó là một phần yêu cầu.

Ví dụ, `verify(repository).findById("INV-42")` có thể đúng cú pháp, nhưng nếu điều người dùng quan tâm là hóa đơn được gửi đúng một lần thì verification với `mail` có giá trị cao hơn. Việc xác minh mọi lời gọi sẽ làm test phụ thuộc vào cách service được cài đặt, dễ gãy sau refactor.

Không nên lạm dụng `InOrder`: thứ tự `repository.findById`, `mail.sendInvoice` và `audit.recordSent` chỉ cần xác minh nếu nghiệp vụ hoặc hợp đồng kỹ thuật yêu cầu một thứ tự cụ thể.

## 8. Khi cần kiểm tra dữ liệu gửi đi: `ArgumentCaptor`

Giả sử một cổng nhận object có nhiều trường:

~~~java
record MailRequest(String recipient,
                   String invoiceId,
                   String template) {}

interface MailRequestGateway {
    void send(MailRequest request);
}
~~~

Nếu test đã chạy service thật, truyền vào mock `mailRequestGateway` một request, có thể dùng `ArgumentCaptor` để kiểm tra payload:

~~~java
ArgumentCaptor<MailRequest> captor =
    ArgumentCaptor.forClass(MailRequest.class);

verify(mailRequestGateway).send(captor.capture());

MailRequest sent = captor.getValue();
assertEquals("lan@example.com", sent.recipient());
assertEquals("INV-42", sent.invoiceId());
assertEquals("invoice-v1", sent.template());
~~~

Trong đoạn này, `mailRequestGateway` và các dữ liệu đã gửi được giả định nằm trong một test riêng; cần import `ArgumentCaptor` và assertion JUnit. `capture()` hoạt động như matcher khi verification xảy ra, còn `getValue()` đọc đối số thực tế.

Nếu chỉ cần một điều kiện đơn giản, `verify(mailRequestGateway).send(expectedRecord)` có thể đủ vì Java `record` hỗ trợ `equals(...)` theo giá trị; không nên thêm captor một cách máy móc. Nếu đối tượng có dữ liệu nhiều trường cần báo lỗi chi tiết, captor và assertion có thông báo rõ ràng thường dễ bảo trì.

## 9. Các lỗi phổ biến khi dùng `verify`

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách khắc phục |
| --- | --- | --- |
| `Wanted but not invoked` | Chưa gọi service, nhánh thực thi không chạm mock hoặc service đang dùng một mock instance khác. | Tạo service thật với đúng mock, chạy bước Act, kiểm tra điều kiện nhánh. |
| Lỗi báo lời gọi quá nhiều, chẳng hạn `TooManyActualInvocations` | Lời gọi khớp đã xảy ra hơn một lần, trong khi `verify(mock)` yêu cầu đúng một. | So sánh với hợp đồng; sửa gọi trùng nếu nghiệp vụ yêu cầu đúng một lần. |
| Đối số không khớp | Email/ID sai hoặc matcher không đúng điều kiện. | Xem actual invocation; dùng giá trị cụ thể, `eq(...)` hoặc captor khi cần. |
| `InvalidUseOfMatchersException` | Trộn matcher với literal trong cùng một phương thức. | Nếu đã dùng matcher, bọc các đối số còn lại bằng matcher như `eq(...)`. |
| `verifyNoInteractions(...)` thất bại | Mock đã nhận một lời gọi dù test cho rằng nhánh lỗi không đụng tới phụ thuộc. | Kiểm tra luồng thực thi; dùng `never()` chỉ nếu cần cấm một lời gọi cụ thể. |
| `verifyNoMoreInteractions(...)` thất bại sau refactor | Có tương tác khác chưa verify, có thể không phải lỗi nghiệp vụ. | Chỉ giữ kiểm tra này khi cần cam kết không có tương tác nào khác. |
| Test verify pass nhưng tích hợp thật lỗi | Mock không gửi email hay ghi database; test chỉ kiểm tra lịch sử gọi giả. | Bổ sung integration/contract test với adapter thật. |

`verify` là bước kiểm chứng trên mock, **không phải** hành động tạo ra kết quả. Đừng thực thi `verify` trước khi gọi đơn vị đang kiểm thử rồi nghĩ nó sẽ kích hoạt phương thức cần kiểm tra.

## 10. Bài thực hành tự kiểm tra

Thử lần lượt với `InvoiceDispatchServiceTest`:

1. Trong test thành công, đổi `verify(mail).sendInvoice(...)` thành `verify(mail, times(1)).sendInvoice(...)` và xác nhận cùng ý nghĩa.
2. Tạm thêm một lần gọi `mail.sendInvoice("lan@example.com", "INV-42")` **sau** `service.dispatch("INV-42")` nhưng trước verification. Verification mặc định phải thất bại do có hai lần gọi khớp. Khôi phục lại test sạch.
3. Trong nhánh hóa đơn chưa phê duyệt, thay `verifyNoInteractions(mail, audit)` bằng `verify(mail, never()).sendInvoice(anyString(), anyString())` để thấy sự khác biệt giữa **không gửi kiểu lời gọi đó** và **không có bất kỳ tương tác nào**.
4. Với mock `mail` đã nhận một lời gọi đúng email và một lời gọi khác email, kiểm tra từng cặp đối số bằng `verify(mail).sendInvoice(...)`; giải thích vì sao cả hai có thể pass.
5. Viết một test dùng `ArgumentCaptor<MailRequest>` cho một cổng nhận request object; xác minh chỉ **một** lần gọi và đối tượng có đúng các thuộc tính thuộc hợp đồng.

**Tiêu chí hoàn thành:** người học giải thích được rằng `verify(mock).method(args)` **mặc định bằng `times(1)` cho lời gọi khớp điều kiện**, biết khi nào chọn `never()`, `verifyNoInteractions(...)` hoặc `verifyNoMoreInteractions(...)`, và không biến mọi lời gọi nội bộ thành một assertion.

**Ghi nhớ:** `verify` có giá trị nhất khi một tương tác là **kết quả nghiệp vụ có thể quan sát ở ranh giới phụ thuộc**—chẳng hạn gửi đúng một thông báo hoặc không ghi khi thất bại. Hãy stub đủ để chạy service thật, verify đúng hành vi cần thiết và để integration test kiểm tra xem adapter thật có thực hiện được tác động đó hay không.
