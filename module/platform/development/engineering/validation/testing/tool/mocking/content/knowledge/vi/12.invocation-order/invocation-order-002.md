# Tạo `InOrder` cho một hoặc nhiều mock

## 1. Khi nào cần kiểm chứng thứ tự lời gọi?

Trong unit test Java, **Mockito** giúp tạo mock cho các phụ thuộc như repository, cổng thanh toán và hệ thống phát sự kiện. `verify(mock).method(...)` kiểm tra một lời gọi có xảy ra và mặc định yêu cầu nó xảy ra đúng một lần, nhưng **không tự kiểm tra thứ tự** so với những lời gọi khác.

Một số yêu cầu nghiệp vụ thật sự phụ thuộc vào thứ tự. Ví dụ, trong một luồng xử lý đơn giản:

1. Thu tiền qua cổng thanh toán.
2. Đánh dấu đơn hàng là đã thanh toán.
3. Phát sự kiện thông báo thanh toán thành công.

Phát sự kiện **trước** khi cập nhật trạng thái có thể khiến thành phần nhận sự kiện đọc dữ liệu chưa được cập nhật. Khi thứ tự này là một phần hợp đồng của lớp đang kiểm thử, Mockito cung cấp **`InOrder`** để xác minh các tương tác đã xảy ra theo trình tự mong đợi.

Mục tiêu bài học thuộc chương **Thứ tự lời gọi** là:

- Tạo `InOrder` bằng `inOrder(mock)` cho **một mock** hoặc `inOrder(mock1, mock2, ...)` cho **nhiều mock**.
- Dùng `inOrder.verify(...)` để kiểm tra thứ tự các lời gọi đã chọn.
- Phân biệt verification thông thường với verification có thứ tự.
- Hiểu rằng `InOrder` **không mặc định đòi mọi lời gọi phải liền nhau** hoặc cấm các tương tác khác.
- Chỉ khóa thứ tự vào test khi thứ tự có ý nghĩa nghiệp vụ, tránh test dễ vỡ khi refactor.

## 2. Cú pháp tạo `InOrder`

`InOrder` nằm trong package `org.mockito`, còn phương thức factory `inOrder(...)` là API tĩnh của `Mockito`:

~~~java
import org.mockito.InOrder;
import static org.mockito.Mockito.inOrder;

// Giả sử các biến repository, payments, events là mock.
InOrder onlyRepository = inOrder(repository);
InOrder acrossPorts = inOrder(repository, payments, events);
~~~

Sau khi tạo, dùng `verify(...)` **trên đối tượng `InOrder`**, không phải chỉ gọi `Mockito.verify(...)`:

~~~java
InOrder order = inOrder(payments, repository, events);

order.verify(payments).capture("order-17", 125_000L);
order.verify(repository).markPaid("order-17");
order.verify(events).paymentCaptured("order-17", "receipt-9");
~~~

Đoạn trên yêu cầu lời gọi `capture` được tìm thấy **trước** `markPaid`, và `markPaid` được tìm thấy **trước** `paymentCaptured` trong lịch sử tương tác. Các lời gọi phải thực sự xảy ra ở phần **Act** của test; `InOrder` không gọi các cổng này thay cho ứng dụng.

### Một mock hay nhiều mock?

| Cách tạo | Phạm vi kiểm tra | Ví dụ |
| --- | --- | --- |
| `inOrder(repository)` | Thứ tự giữa những phương thức trên cùng một mock. | `findById` trước `markPaid`. |
| `inOrder(payments, events)` | Thứ tự tương tác trải trên hai mock. | `capture` trước `paymentCaptured`. |
| `inOrder(repository, payments, events)` | Thứ tự tương tác liên quan đến ba mock. | Đọc dữ liệu, thu tiền, cập nhật, phát sự kiện. |

Bạn chỉ có thể gọi `inOrder.verify(aMock)` cho **mock đã được đưa vào `inOrder(...)`**. Nếu mock không nằm trong danh sách theo dõi, cần thêm mock đó khi tạo `InOrder` hoặc kiểm tra nó bằng `verify(mock)` thông thường.

## 3. Ví dụ JUnit 5 và Mockito tự chứa

Ví dụ sử dụng **Java 17**, **JUnit Jupiter** và **Mockito 5**. Trong dự án Maven, khai báo các dependency kiểm thử tương ứng (cần test runner hỗ trợ JUnit Platform):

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

Đây là bộ phiên bản **minh họa được ghim**, không phải khẳng định về phiên bản mới nhất. Nếu dự án đã quản lý dependency qua Maven/Gradle, hãy dùng bộ phiên bản được dự án chọn.

Tạo file `src/test/java/demo/InvocationOrderTest.java`:

~~~java
package demo;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@ExtendWith(MockitoExtension.class)
class InvocationOrderTest {

    record Order(String id, long amountCents) {}
    record Receipt(String id) {}

    interface OrderRepository {
        Optional<Order> findById(String orderId);
        void markPaid(String orderId);
    }

    interface PaymentPort {
        Receipt capture(String orderId, long amountCents);
    }

    interface EventPublisher {
        void paymentCaptured(String orderId, String receiptId);
    }

    // Đối tượng thật chứa quy tắc và thứ tự nghiệp vụ.
    static final class PaymentService {
        private final OrderRepository orders;
        private final PaymentPort payments;
        private final EventPublisher events;

        PaymentService(OrderRepository orders,
                       PaymentPort payments,
                       EventPublisher events) {
            this.orders = orders;
            this.payments = payments;
            this.events = events;
        }

        void confirm(String orderId) {
            Order order = orders.findById(orderId)
                .orElseThrow(() ->
                    new IllegalArgumentException("Không thấy đơn hàng"));

            Receipt receipt = payments.capture(
                order.id(), order.amountCents());

            orders.markPaid(order.id());
            events.paymentCaptured(order.id(), receipt.id());
        }
    }

    @Mock OrderRepository orders;
    @Mock PaymentPort payments;
    @Mock EventPublisher events;

    @Test
    void verifiesOrderAcrossThreeMocks() {
        when(orders.findById("order-17"))
            .thenReturn(Optional.of(new Order("order-17", 125_000L)));
        when(payments.capture("order-17", 125_000L))
            .thenReturn(new Receipt("receipt-9"));

        PaymentService service = new PaymentService(
            orders, payments, events);

        // Act: gọi service thật, Mockito chỉ ghi nhận tương tác.
        service.confirm("order-17");

        // Assert: chỉ kiểm tra chuỗi tác động cần đúng thứ tự.
        InOrder order = inOrder(payments, orders, events);
        order.verify(payments).capture("order-17", 125_000L);
        order.verify(orders).markPaid("order-17");
        order.verify(events)
            .paymentCaptured("order-17", "receipt-9");
    }

    @Test
    void verifiesTwoMethodsOnTheSameMock() {
        when(orders.findById("order-18"))
            .thenReturn(Optional.of(new Order("order-18", 45_000L)));
        when(payments.capture("order-18", 45_000L))
            .thenReturn(new Receipt("receipt-10"));

        PaymentService service = new PaymentService(
            orders, payments, events);
        service.confirm("order-18");

        InOrder repositoryOrder = inOrder(orders);
        repositoryOrder.verify(orders).findById("order-18");
        repositoryOrder.verify(orders).markPaid("order-18");
    }

    @Test
    void failedCaptureDoesNotUpdateStateOrPublish() {
        when(orders.findById("order-19"))
            .thenReturn(Optional.of(new Order("order-19", 70_000L)));
        when(payments.capture("order-19", 70_000L))
            .thenThrow(new IllegalStateException("Payment unavailable"));

        PaymentService service = new PaymentService(
            orders, payments, events);

        assertThrows(IllegalStateException.class,
            () -> service.confirm("order-19"));

        // Ở nhánh lỗi, không cần kiểm tra thứ tự.
        verify(orders, never()).markPaid("order-19");
        verifyNoInteractions(events);
    }
}
~~~

Trong test đầu tiên, `findById(...)` xảy ra trước `capture(...)` nhưng **không được kiểm chứng bằng `InOrder`**. Test vẫn hợp lệ, vì ý định là kiểm tra **ba tác động quan trọng**: thu tiền, cập nhật trạng thái, phát sự kiện.

Trong test thứ hai, cùng một đối tượng `orders` nhận hai phương thức; `inOrder(orders)` đủ để kiểm tra `findById` đứng trước `markPaid`. Không cần đưa `payments` hoặc `events` vào nếu thứ tự của chúng không thuộc mục tiêu kịch bản này.

Trong test thứ ba, service ném exception khi cổng thu tiền thất bại. Điều quan trọng là **không ghi nhận thanh toán và không phát sự kiện**. `never()` và `verifyNoInteractions(...)` diễn đạt yêu cầu này trực tiếp hơn việc cố xây dựng một chuỗi `InOrder` cho các lời gọi không xảy ra.

Chạy ví dụ trong dự án Maven đã có Surefire hỗ trợ JUnit Jupiter:

~~~powershell
mvn -Dtest=InvocationOrderTest test
~~~

Kết quả kỳ vọng là **3 test, 0 failures, 0 errors**. Nội dung chỉ là ví dụ unit test; không mở kết nối database, payment provider hoặc message broker thật.

## 4. `InOrder.verify` khác `Mockito.verify` ra sao?

Giả sử service thực hiện các lời gọi theo **thứ tự sai**:

~~~java
events.paymentCaptured("order-17", "receipt-9");
payments.capture("order-17", 125_000L);
orders.markPaid("order-17");
~~~

Những phép kiểm tra không xét thứ tự sau **đều có thể pass**:

~~~java
verify(payments).capture("order-17", 125_000L);
verify(orders).markPaid("order-17");
verify(events).paymentCaptured("order-17", "receipt-9");
~~~

Chúng chỉ hỏi từng lời gọi có xảy ra đúng số lần và đúng đối số không. Để kiểm tra quan hệ **capture → markPaid → publish**, dùng:

~~~java
InOrder order = inOrder(payments, orders, events);
order.verify(payments).capture("order-17", 125_000L);
order.verify(orders).markPaid("order-17");
order.verify(events).paymentCaptured("order-17", "receipt-9");
~~~

Chuỗi `InOrder` trên sẽ không thỏa thứ tự mong đợi nếu `paymentCaptured` thực tế đã xảy ra trước các tác động được yêu cầu đứng trước nó.

**Không nên suy ra** rằng có `InOrder` là test tốt hơn. Nếu thứ tự hai hoạt động có thể đổi mà không ảnh hưởng hợp đồng, verification thông thường hoặc assertion trạng thái có thể bền vững hơn.

## 5. `InOrder` không yêu cầu các lời gọi phải nằm sát nhau

Giả sử lịch sử tương tác giữa hai mock có dạng:

~~~text
1. orders.findById("order-17")
2. payments.capture("order-17", 125000)
3. orders.markPaid("order-17")
4. events.paymentCaptured("order-17", "receipt-9")
~~~

Việc verification lần lượt cho bước **2 → 3 → 4** có thể pass dù bước 1 nằm giữa lúc bắt đầu quy trình và lần gọi `capture`. `InOrder` xác minh rằng **các lời gọi được chọn xuất hiện theo trình tự**, không bắt buộc chỉ có chúng tồn tại.

Một ví dụ đơn giản trên cùng mock:

~~~java
interface AuditPort {
    void record(String event);
}

AuditPort audit = mock(AuditPort.class);
audit.record("BEGIN");
audit.record("DETAIL");
audit.record("DONE");

InOrder order = inOrder(audit);
order.verify(audit).record("BEGIN");
order.verify(audit).record("DONE");
~~~

Đoạn trên minh họa verification **không đòi liền kề**: `DETAIL` có thể nằm giữa hai sự kiện được kiểm chứng. Tuy nhiên, ví dụ này **không kiểm tra** giá trị `DETAIL` hay yêu cầu phải có/không có lời gọi đó.

Nếu cần kiểm tra cả ba sự kiện theo thứ tự, thêm:

~~~java
InOrder fullOrder = inOrder(audit);
fullOrder.verify(audit).record("BEGIN");
fullOrder.verify(audit).record("DETAIL");
fullOrder.verify(audit).record("DONE");
~~~

Một instance `InOrder` mới bắt đầu việc kiểm tra riêng từ lịch sử của mock. Không cần tạo một instance mới cho **mỗi** lời gọi verify; trong một chuỗi kiểm tra thứ tự, hãy tái sử dụng **cùng đối tượng `InOrder`**.

## 6. Có thể dùng `times(n)`, matcher và captor trong `InOrder` không?

`InOrder.verify(...)` cũng hỗ trợ các chế độ verification như `times(n)`:

~~~java
AuditPort audit = mock(AuditPort.class);
audit.record("TRY");
audit.record("TRY");
audit.record("DONE");

InOrder order = inOrder(audit);
order.verify(audit, times(2)).record("TRY");
order.verify(audit).record("DONE");
~~~

Ví dụ này hợp lý **nếu số lần thử và thứ tự kết thúc là yêu cầu cần chứng minh**. Không nên đếm mọi lần gọi nếu refactor hợp lệ có thể thay đổi số lần mà không ảnh hưởng hành vi quan sát được.

Với các tham số, quy tắc argument matcher thông thường vẫn áp dụng:

~~~java
InOrder order = inOrder(payments, orders);
order.verify(payments)
    .capture(eq("order-17"), eq(125_000L));
order.verify(orders)
    .markPaid(eq("order-17"));
~~~

Trong một lời gọi mock có nhiều đối số, nếu dùng matcher cho một đối số, **tất cả đối số còn lại của lời gọi ấy cũng phải dùng matcher**, chẳng hạn `eq(...)`. Với ví dụ này, không bắt buộc dùng `eq(...)` vì kiểm tra toàn bộ literal cũng hợp lệ.

`ArgumentCaptor` cũng dùng được trong verification theo thứ tự:

~~~java
ArgumentCaptor<String> idCaptor =
    ArgumentCaptor.forClass(String.class);

InOrder order = inOrder(payments, orders);
order.verify(payments).capture("order-17", 125_000L);
order.verify(orders).markPaid(idCaptor.capture());

assertEquals("order-17", idCaptor.getValue());
~~~

Trong ví dụ trên, hai mock được giả định đã nhận tương tác do một service thật thực hiện; cần import `org.mockito.ArgumentCaptor` và assertion JUnit. Nếu chỉ cần xác minh mã đơn cụ thể, `markPaid("order-17")` thường ngắn gọn hơn captor. Dùng captor khi payload phức tạp hoặc cần kiểm tra nhiều trường nghiệp vụ.

## 7. `InOrder.verifyNoMoreInteractions()` và bẫy kiểm tra quá mức

Sau khi kiểm tra thứ tự mong đợi, có thể yêu cầu không còn tương tác chưa được xác minh **sau tương tác cuối cùng đã verify** trên các mock được theo dõi:

~~~java
InOrder order = inOrder(orders, payments, events);
order.verify(orders).findById("order-17");
order.verify(payments).capture("order-17", 125_000L);
order.verify(orders).markPaid("order-17");
order.verify(events)
    .paymentCaptured("order-17", "receipt-9");
order.verifyNoMoreInteractions();
~~~

Tuy nhiên, `InOrder.verifyNoMoreInteractions()` **không giống** `Mockito.verifyNoMoreInteractions(mock1, ...)`. Phiên bản của `InOrder` chú trọng các lời gọi **sau vị trí đã verify cuối cùng**, nên các tương tác chưa verify **trước đó** không nhất thiết làm câu kiểm tra này thất bại. Ví dụ:

~~~java
AuditPort audit = mock(AuditPort.class);
audit.record("START");
audit.record("DONE");

InOrder order = inOrder(audit);
order.verify(audit).record("DONE");
order.verifyNoMoreInteractions(); // Có thể pass: START xảy ra trước DONE.
~~~

Ngược lại, `Mockito.verifyNoMoreInteractions(audit)` có thể phát hiện `START` là tương tác chưa được verify.

Để tránh hiểu sai, hãy nhớ:

- `InOrder.verifyNoMoreInteractions()` là kiểm tra liên quan đến **vị trí cuối trong chuỗi thứ tự**.
- `Mockito.verifyNoMoreInteractions(mock)` xem xét **các tương tác chưa được verify** trên mock đó, bất kể nằm trước hay sau.
- Cả hai đều có thể làm test dễ vỡ khi thêm tương tác hợp lệ. Chỉ dùng nếu việc **không được phát sinh thêm lời gọi** thật sự thuộc hợp đồng.

## 8. Lỗi thường gặp khi tạo hoặc dùng `InOrder`

| Tình huống | Vì sao xảy ra? | Cách xử lý |
| --- | --- | --- |
| Dùng `verify(mock)` cho từng lời gọi rồi tưởng đã kiểm tra thứ tự | `Mockito.verify` không có ràng buộc thứ tự giữa các lời gọi độc lập. | Tạo một `InOrder` và gọi `order.verify(...)` lần lượt theo hợp đồng. |
| `order.verify(otherMock)` với mock chưa được đăng ký | `otherMock` không nằm trong danh sách của `inOrder(...)`. | Thêm mock khi tạo `InOrder` hoặc dùng verification riêng. |
| Kiểm tra ngược thứ tự tác động | Dòng test kỳ vọng quy trình khác với thực tế. | Đối chiếu **hợp đồng nghiệp vụ**, sửa service nếu thứ tự thật sự sai. |
| Thêm `verifyNoMoreInteractions()` ở mọi test | Một lời gọi bổ sung hợp lệ có thể làm test thất bại. | Chỉ kiểm tra “không còn lời gọi nào” khi đó là điều kiện bắt buộc. |
| Dùng `InOrder` để chứng minh transaction/atomicity | Mock chỉ ghi lại thứ tự method call trong unit test. | Cần integration test với database, outbox hoặc message broker thật. |
| Tạo `InOrder` rồi chỉ verify cùng một lời gọi duy nhất | Không có quan hệ thứ tự giữa hai hành động cần được chứng minh. | Dùng `verify(mock).method(...)` thông thường là đủ. |
| Test xử lý song song bằng cách cố ép thứ tự toàn cục | Thứ tự thực tế có thể không xác định và không thuộc hợp đồng. | Kiểm tra các bất biến, đồng bộ hóa hoặc giới hạn thứ tự thật sự được cam kết. |
| Tạo mock mới sau lúc chạy service rồi verify mock đó | Mock mới không chứa lịch sử các lời gọi của service. | Truyền đúng cùng instance mock vào service và `inOrder(...)`. |

### Cách chẩn đoán test thất bại

Khi `InOrder` không tìm được lời gọi mong đợi sau các lời gọi đã verify, Mockito thường đưa ra thông tin về lời gọi muốn thấy, lời gọi thực tế và thứ tự không phù hợp. Hãy kiểm tra:

1. Service thật có được gọi ở bước **Act** không?
2. Có dùng đúng các mock instance đã truyền vào service không?
3. `InOrder` có đăng ký đầy đủ các mock cần theo dõi không?
4. Đối số của `verify` có khớp không? Có dùng matcher quá rộng hoặc sai quy tắc matcher không?
5. Thứ tự được kiểm tra có thật sự thuộc hợp đồng hay chỉ là chi tiết cài đặt?

Nếu service không gọi phương thức nào đó, đó là lỗi **thiếu tương tác**, chưa chắc là lỗi **đảo thứ tự**. Nếu service có gọi nhưng đối số khác, đó có thể là lỗi dữ liệu; hãy phân biệt trước khi sửa mã.

## 9. Dùng `InOrder` vừa đủ để test bền vững

Ví dụ `PaymentService` đặt `capture` trước `markPaid` và `paymentCaptured`. Nếu đây là cam kết của ứng dụng, kiểm tra thứ tự là hữu ích. Tuy nhiên, hệ thống thực tế có thể dùng transactional outbox, cơ chế retry hoặc các quy tắc khác. Khi đó, test phải bám **hợp đồng thực tế** chứ không bắt mọi hệ thống thực hiện ba bước y hệt ví dụ.

Nên dùng `InOrder` khi:

- Thứ tự ảnh hưởng trực tiếp đến đúng/sai của quy trình nghiệp vụ.
- Một thao tác chỉ được xảy ra sau khi điều kiện hay tác động trước đã hoàn thành.
- Lời gọi sau không được phép đi trước lời gọi trước trên cùng một giao thức.

Thường **không cần** `InOrder` khi:

- Hai lời gọi độc lập có thể đổi chỗ mà kết quả không đổi.
- Test chỉ cần xác nhận một thông báo được gửi đúng dữ liệu hoặc không gửi khi thất bại.
- Mục tiêu là kiểm tra giá trị đầu ra, ngoại lệ hoặc trạng thái mà không cam kết thứ tự method call.

Không cố dùng `InOrder` để thay thế các bài kiểm thử **tích hợp**. Ví dụ, việc test thấy `markPaid` được gọi trước `paymentCaptured` không chứng minh transaction đã commit trước khi broker thật nhận sự kiện, cũng không chứng minh tính idempotent hay khả năng phục hồi khi có lỗi mạng.

## 10. Bài luyện tập

Với `InvocationOrderTest` ở phần 3, hãy thực hiện riêng từng thử nghiệm:

1. Trong test `verifiesOrderAcrossThreeMocks`, hoán đổi thứ tự hai dòng `order.verify(orders).markPaid(...)` và `order.verify(events).paymentCaptured(...)`. Quan sát verification thất bại vì thứ tự kỳ vọng không còn giống lịch sử; sau đó khôi phục.
2. Thêm `order.verify(orders).findById("order-17")` **trước** `order.verify(payments).capture(...)` và dùng một `InOrder` được tạo với đủ ba mock. Chuỗi đầy đủ sẽ kiểm tra cả bước đọc dữ liệu ban đầu.
3. Thử tạo `InOrder onlyPayments = inOrder(payments)`, rồi gọi `onlyPayments.verify(orders).markPaid(...)`. Quan sát lỗi do `orders` không thuộc tập mock của `onlyPayments`.
4. Dùng `InOrder` mới với riêng `orders` để xác minh `findById` trước `markPaid`, sau đó thử kiểm tra tác động phát sự kiện bằng `verify(events)` thông thường. Giải thích vì sao chỉ một phần của test có ràng buộc thứ tự.
5. Thử thêm một lời gọi `orders.findById("order-17")` ở đầu hoặc cuối của lịch sử (trong một test thí nghiệm riêng) và so sánh `InOrder.verifyNoMoreInteractions()` với `Mockito.verifyNoMoreInteractions(orders)`. Chỉ giữ assertion “không còn tương tác” nếu nghiệp vụ yêu cầu.

**Tiêu chí hoàn thành:** người học tạo được `InOrder` cho một hoặc nhiều mock, biết dùng `order.verify(mock).method(...)` theo trình tự, hiểu `verify(mock)` không kiểm tra thứ tự, và giải thích được vì sao **chỉ nên kiểm tra những ràng buộc thứ tự thật sự quan trọng**.

**Ghi nhớ:** `InOrder` là công cụ **kiểm chứng trình tự tương tác**, không phải công cụ thực thi các lời gọi theo trình tự và không bảo đảm tác động của hệ thống thật. Hãy dùng một `InOrder` cho các mock có liên quan, chỉ xác minh các mốc thuộc hợp đồng và kết hợp assertion/verification thông thường khi thứ tự không quan trọng. Cách đó giúp unit test rõ nghĩa và ít vỡ khi refactor.
