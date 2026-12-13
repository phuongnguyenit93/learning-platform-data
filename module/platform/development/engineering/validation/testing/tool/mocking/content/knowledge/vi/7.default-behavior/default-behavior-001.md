# Điều gì xảy ra khi gọi phương thức chưa được khai báo hành vi

## 1. Một mock chưa được stub vẫn có thể trả về giá trị

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta dùng test double và Mockito để cô lập phụ thuộc khi viết unit test Java. Một câu hỏi căn bản trong chương **Hành vi mặc định** là: khi đã tạo một mock nhưng **chưa dùng `when(...).thenReturn(...)`, `doReturn(...)` hoặc cơ chế stubbing khác** cho phương thức, lời gọi đó sẽ ra sao?

Với mock Mockito thông thường, phương thức **không tự chạy logic thật**. Mockito ghi nhận lời gọi và áp dụng một cơ chế phản hồi mặc định gọi là **default answer**. Trong cấu hình thông dụng, đó là `RETURNS_DEFAULTS`: trả về số `0`, `false`, `null` hoặc giá trị rỗng phù hợp với một số kiểu trả về. Với phương thức `void`, lời gọi thường không tạo tác dụng phụ nào. Phần lớn các trường hợp **không tự ném ngoại lệ** chỉ vì quên stub.

Ví dụ ngắn:

~~~java
import static org.mockito.Mockito.mock;

interface PaymentGateway {
    boolean charge(String orderId, long cents);
}

PaymentGateway gateway = mock(PaymentGateway.class);

boolean charged = gateway.charge("ORD-1", 10_000L);
// charged == false: đây là giá trị mặc định của boolean.
// Không có yêu cầu thanh toán thật nào được gửi.
~~~

Nếu chỉ nhìn giá trị `false`, người đọc rất dễ tưởng cổng thanh toán đã xử lý và từ chối giao dịch. Thực ra **chưa có cổng thanh toán thật nào chạy**: phản hồi đến từ mock chưa được stub. Đây là nguồn gốc của nhiều test xanh nhưng thiếu ý nghĩa.

Bài này giúp bạn:

- Dự đoán kết quả khi gọi phương thức chưa được khai báo hành vi trên mock thông thường.
- Phân biệt **giá trị mặc định của Mockito** với kết quả nghiệp vụ thật hoặc phản hồi được stub.
- Hiểu vì sao phương thức `void` có thể "không làm gì" nhưng vẫn được ghi nhận cho `verify`.
- Phát hiện lỗi do quên stub, stub sai đối số, dùng `null` hoặc collection rỗng sai cách.
- Biết khi nào nên cấu hình `when(...).thenReturn(...)`, khi nào dùng fake/đối tượng thật, và khi nào không cần stub.
- Nhận biết các lựa chọn khác như `RETURNS_SMART_NULLS`, `RETURNS_MOCKS`, `RETURNS_DEEP_STUBS` hoặc spy, cùng giới hạn của chúng.

> **Giả định xuyên suốt:** dùng Mockito với default answer thông thường (không có cấu hình tùy biến toàn cục hoặc `defaultAnswer` riêng), JUnit Jupiter và Java 17+. Giá trị mặc định có thể khác khi một dự án chọn answer khác hoặc khi hành vi được stub. Phần giải thích tập trung vào hợp đồng phổ biến của Mockito 5.x.

## 2. Mock, stub và lời gọi chưa được khai báo hành vi

Tạo mock:

~~~java
CustomerDirectory directory = mock(CustomerDirectory.class);
~~~

Tạo mock **không** có nghĩa là bạn đã khai báo hành vi cho mọi phương thức. Khi gọi:

~~~java
Customer customer = directory.findCustomer("C-001");
~~~

Mockito quyết định giá trị trả về theo thứ tự khái quát:

1. Lời gọi có khớp một stubbing đã cấu hình không? Nếu có, dùng câu trả lời đã stub.
2. Nếu không, dùng **default answer** của mock; với `mock(Class)` thông dụng, đây là `RETURNS_DEFAULTS`.
3. Nếu đó là một lời gọi có thể quan sát, Mockito ghi nhận thông tin để về sau có thể `verify(...)`.

`when(...).thenReturn(...)` là **stubbing**, tức tạo một phản hồi cho tình huống nhất định:

~~~java
Customer expected = new Customer("C-001", "Lan");

when(directory.findCustomer("C-001"))
    .thenReturn(expected);
~~~

Sau đó:

~~~java
Customer actual = directory.findCustomer("C-001");
// actual là expected, không còn là null mặc định.
~~~

Chưa stub không đồng nghĩa với "Mockito bỏ qua lời gọi". Và **đã gọi mock** không đồng nghĩa với "đã chạy implementation thật". Hai sự nhầm lẫn này cần tách rõ khi viết unit test.

### Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A["Code đang kiểm thử gọi một phương thức trên mock"] --> B{"Có stubbing khớp lời gọi?"}
    B -->|Có| C["Trả phản hồi đã stub hoặc thực hiện Answer"]
    B -->|Không| D["Dùng default answer của mock"]
    D --> E["Số 0 / false / null / đối tượng rỗng tùy kiểu"]
    D --> F["void: không có tác dụng phụ thật mặc định"]
    C --> G["Lời gọi có thể được kiểm chứng theo ngữ nghĩa Mockito"]
    E --> G
    F --> G
~~~

Ở đây, **lời gọi khớp stubbing** bao gồm cả tên phương thức và bộ đối số theo literal/matcher đã khai báo. Chỉ có stubbing cho một bộ đối số không mặc nhiên áp dụng cho tất cả lời gọi tới cùng phương thức.

## 3. Bảng giá trị mặc định thường gặp

Với `RETURNS_DEFAULTS` của mock Mockito thông thường, các kết quả tiêu biểu là:

| Kiểu trả về được khai báo | Kết quả khi chưa stub | Cách hiểu đúng |
| --- | --- | --- |
| `boolean` | `false` | Giá trị mặc định, chưa chứng minh điều kiện nghiệp vụ sai |
| `byte`, `short`, `int`, `long` | `0` theo kiểu tương ứng | Không chứng minh số lượng, giá hay số dư thật bằng 0 |
| `float`, `double` | `0.0` theo kiểu tương ứng | Chỉ là phản hồi mặc định |
| `char` | Ký tự `'\u0000'` | Không phải ký tự có ý nghĩa nghiệp vụ |
| Một số wrapper như `Boolean`, `Integer`, `Long` | Giá trị mặc định tương ứng, như `false` hoặc `0` | Wrapper không nhất thiết trả `null` |
| `String` | Thông thường là `null` | Không được giả định là chuỗi rỗng |
| Đối tượng nghiệp vụ như `Customer` | Thông thường là `null` | Có thể dẫn đến `NullPointerException` nếu code dùng ngay |
| `List`, `Set`, `Map` phổ biến | Collection rỗng phù hợp | Không phải dữ liệu thật; không suy đoán là collection có thể sửa được |
| `Optional<T>` và các biến thể hỗ trợ | `Optional.empty()` | Không chứng minh nguồn dữ liệu đã thực sự trả "không tìm thấy" |
| `Stream<T>` và các biến thể hỗ trợ | Stream rỗng | Kết quả rỗng chỉ đến từ mock |
| `void` | Không có giá trị trả về; thông thường không làm gì | Lời gọi vẫn có thể được `verify` |

Các giá trị đặc biệt cho một số loại khác (chẳng hạn thời gian hoặc các phương thức kế thừa từ `Object`) phụ thuộc vào quy tắc answer của Mockito. Bảng này nhấn mạnh các kiểu thường gặp trong code nghiệp vụ; không phải cam kết rằng **mọi** kiểu collection, wrapper hay loại đối tượng đều được xử lý giống hệt nhau qua mọi phiên bản.

Với `RETURNS_DEFAULTS`, các phương thức như `toString()`, `equals(...)` và `hashCode()` có cách xử lý đặc biệt để mock có thể hoạt động như một đối tượng Java. Không dùng chúng làm bằng chứng cho hành vi nghiệp vụ và cũng không diễn giải chúng theo quy tắc `null` chung.

**Điểm cần ghi nhớ:** `String` không nên mặc nhiên được xem là `""`; đối tượng domain không được tạo tự động trong chế độ thông thường; còn `Optional.empty()` hoặc collection rỗng có thể khiến code tiếp tục chạy theo nhánh "không có dữ liệu" mà không phát ra lỗi.

Nguồn tham chiếu: [Mockito `RETURNS_DEFAULTS`](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/Mockito.html) và [mô tả `ReturnsEmptyValues`](https://javadoc.io/static/org.mockito/mockito-core/5.14.2/org/mockito/internal/stubbing/defaultanswers/ReturnsEmptyValues.html).

## 4. Tự quan sát giá trị mặc định bằng JUnit

Dưới đây là ví dụ độc lập dùng các kiểu dữ liệu phổ biến. Đặt interface và record trong cùng package `example.mocking`, class test dưới `src/test/java/example/mocking`.

~~~java
package example.mocking;

import java.util.List;
import java.util.Optional;
import java.util.stream.Stream;

record Customer(String id, String name) {}

interface ExamplePort {
    int itemCount();
    Integer boxedCount();
    boolean enabled();
    Boolean boxedEnabled();
    String label();
    Customer customer();
    List<String> tags();
    Optional<String> optionalCode();
    Stream<String> names();
    void send(String message);
}
~~~

Test quan sát:

~~~java
package example.mocking;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;

class DefaultAnswerTest {

    @Test
    void returnsDefaultsWithoutStubbing() {
        ExamplePort port = mock(ExamplePort.class);

        assertEquals(0, port.itemCount());
        assertEquals(0, port.boxedCount());
        assertFalse(port.enabled());
        assertEquals(Boolean.FALSE, port.boxedEnabled());

        assertNull(port.label());
        assertNull(port.customer());

        assertTrue(port.tags().isEmpty());
        assertTrue(port.optionalCode().isEmpty());
        assertEquals(0L, port.names().count());
    }

    @Test
    void unstubbedVoidDoesNothingButIsRecorded() {
        ExamplePort port = mock(ExamplePort.class);

        assertDoesNotThrow(() -> port.send("hello"));

        verify(port).send("hello");
    }
}
~~~

Ở test đầu:

- Không một phương thức nào được stub; mỗi câu lệnh đọc giá trị do Mockito cung cấp mặc định.
- `port.tags()` là collection rỗng, nên test có thể kiểm tra `isEmpty()`. Đừng dựa vào việc sửa collection đó để thay đổi trạng thái mock.
- `port.optionalCode()` là một `Optional.empty()`, không phải một phép tìm kiếm thực sự.
- `port.names().count()` bằng 0 do stream rỗng, không phải vì hệ thống đã truy vấn danh sách tên.
- Nếu thay `port.label()` bằng `port.label().trim()`, đoạn code thường gặp `NullPointerException` vì chuỗi đang là `null`.

Ở test thứ hai, `send("hello")` không gửi thông điệp thật nhưng **được ghi nhận**, do đó `verify(port).send("hello")` thành công. Không có sự mâu thuẫn: "không có tác dụng phụ thật" và "đã có lời gọi trên mock" là hai điều khác nhau.

### Không nhầm với giá trị khởi tạo của đối tượng thật

Nếu tạo một đối tượng Java thật, trường `int` chưa khởi tạo có thể mặc định là 0, nhưng phương thức của nó vẫn chạy implementation thật và có thể truy cập dữ liệu, thực hiện I/O hoặc ném ngoại lệ. Trên Mockito mock thông thường, phương thức **không thực hiện implementation thật** và giá trị trả về đến từ cơ chế answer. Hai tình huống có thể cho cùng con số 0 nhưng ý nghĩa kiểm thử hoàn toàn khác nhau.

## 5. Một tình huống nghiệp vụ dễ bị phản hồi mặc định che lỗi

Giả sử dịch vụ checkout tính số tiền sau giảm giá, ghi nhận yêu cầu thanh toán và gọi cổng thu tiền:

~~~java
package example.checkout;

record CheckoutResult(boolean paid, long chargedCents) {}

interface DiscountPolicy {
    long discountCents(String customerId);
}

interface PaymentGateway {
    boolean charge(String orderId, long amountCents);
}

interface AuditSink {
    void recordChargeAttempt(String orderId, long amountCents);
}

final class CheckoutService {
    private final DiscountPolicy discounts;
    private final PaymentGateway gateway;
    private final AuditSink audit;

    CheckoutService(
        DiscountPolicy discounts,
        PaymentGateway gateway,
        AuditSink audit
    ) {
        this.discounts = discounts;
        this.gateway = gateway;
        this.audit = audit;
    }

    CheckoutResult checkout(
        String orderId, String customerId, long subtotalCents
    ) {
        long discount = discounts.discountCents(customerId);
        long amount = subtotalCents - discount;

        if (amount < 0) {
            throw new IllegalArgumentException("Invalid discount");
        }

        audit.recordChargeAttempt(orderId, amount);
        boolean paid = gateway.charge(orderId, amount);
        return new CheckoutResult(paid, amount);
    }
}
~~~

Đây là ví dụ tối giản để quan sát Mockito. Dịch vụ thật còn cần xử lý giá trị giảm âm, overflow, timeout, giao dịch không xác định và idempotency theo hợp đồng riêng.

### Test không stub gì: vẫn có thể chạy hết

~~~java
package example.checkout;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;

class CheckoutDefaultBehaviorTest {

    @Test
    void demonstratesUnstubbedResponses() {
        DiscountPolicy discounts = mock(DiscountPolicy.class);
        PaymentGateway gateway = mock(PaymentGateway.class);
        AuditSink audit = mock(AuditSink.class);

        CheckoutService service =
            new CheckoutService(discounts, gateway, audit);

        CheckoutResult result = service.checkout(
            "ORD-10", "C-10", 10_000L
        );

        // discountCents() chưa stub -> 0
        // charge() chưa stub -> false
        assertEquals(
            new CheckoutResult(false, 10_000L),
            result
        );

        // void trên mock audit không lưu log thật,
        // nhưng Mockito đã ghi nhận lời gọi.
        verify(audit).recordChargeAttempt("ORD-10", 10_000L);
        verify(gateway).charge("ORD-10", 10_000L);
    }
}
~~~

Test này có thể **xanh** dù không có chính sách giảm giá thật hoặc cổng thanh toán thật. Nó chỉ xác nhận rằng `CheckoutService` xử lý **các phản hồi mặc định của mock** theo cách đã thấy.

Ta có thể học được cách Mockito hoạt động từ test đó; tuy nhiên, **không thể coi đó là test thanh toán bị từ chối có ý nghĩa nghiệp vụ**. Nếu mục tiêu là kiểm tra nhánh từ chối của cổng thanh toán, hãy stub `false` rõ ràng để người đọc biết đây là bối cảnh được chủ động thiết lập.

### Test có chủ đích: stub phản hồi quan trọng

Ví dụ trường hợp khách được giảm 1.000 cent và thanh toán thành công:

~~~java
@Test
void calculatesDiscountAndConfirmsPayment() {
    DiscountPolicy discounts = mock(DiscountPolicy.class);
    PaymentGateway gateway = mock(PaymentGateway.class);
    AuditSink audit = mock(AuditSink.class);

    when(discounts.discountCents("C-20"))
        .thenReturn(1_000L);
    when(gateway.charge("ORD-20", 9_000L))
        .thenReturn(true);

    CheckoutService service =
        new CheckoutService(discounts, gateway, audit);

    CheckoutResult result = service.checkout(
        "ORD-20", "C-20", 10_000L
    );

    assertEquals(
        new CheckoutResult(true, 9_000L),
        result
    );
    verify(gateway).charge("ORD-20", 9_000L);
    verify(audit).recordChargeAttempt("ORD-20", 9_000L);
}
~~~

Đoạn `when(...).thenReturn(...)` **tạo dữ liệu đầu vào gián tiếp** cho test. Các assertion và verification phía sau mới là điều kiểm thử:

- `CheckoutResult` thể hiện đúng tổng tiền và kết quả thanh toán.
- `PaymentGateway` được gọi với số tiền cần thu.
- `AuditSink` nhận đúng yêu cầu ghi nhận nỗ lực thu tiền.

**Vì sao không cần stub `AuditSink.recordChargeAttempt(...)`?** Vì đây là phương thức `void` và test chỉ cần xác nhận lời gọi đã xảy ra, không cần mô phỏng một tác dụng phụ thật. Ta có thể dùng `verify` trực tiếp.

### Test từ chối cũng nên stub rõ

~~~java
when(discounts.discountCents("C-21"))
    .thenReturn(1_000L);
when(gateway.charge("ORD-21", 9_000L))
    .thenReturn(false);
~~~

Dù mock chưa stub cũng thường trả `false`, khai báo `thenReturn(false)` có ích khi **việc bị từ chối là tiền đề cốt lõi** của test. Người đọc hiểu ngay lý do test đi vào nhánh từ chối và có thể đổi sang nhánh thành công mà không phải suy đoán.

## 6. Stubbing theo đối số: có stub nhưng lời gọi vẫn dùng mặc định

Một phương thức chỉ được stub theo **đúng lời gọi khớp**. Giả sử:

~~~java
PaymentGateway gateway = mock(PaymentGateway.class);

when(gateway.charge("ORD-30", 9_000L))
    .thenReturn(true);
~~~

Với mock thông thường chưa bật kiểm tra nghiêm ngặt về stubbing, lời gọi sau **không khớp**:

~~~java
boolean accepted = gateway.charge("ORD-30", 10_000L);
// accepted == false theo default answer thông thường,
// vì số tiền khác 9_000L đã được stub.
~~~

Không phải Mockito "đổi ý" về thanh toán; đơn giản là test chưa khai báo phản hồi cho lời gọi với 10.000 cent. Đây là lý do khi test bất ngờ rơi vào nhánh sai, hãy kiểm tra đối số thật thay vì đoán cổng thanh toán từ chối.

Với JUnit Jupiter tích hợp `MockitoExtension` và strict stubbing, một số trường hợp gọi khác đối số có thể phát ra lỗi về stubbing không khớp hoặc stubbing không được dùng, tùy cấu hình và ngữ cảnh. **Strict stubbing không thay đổi ý nghĩa của hợp đồng:** lời gọi cần khớp cấu hình hoặc bạn phải xử lý rõ câu trả lời mặc định.

### Argument matcher: chỉ nới phần không quan trọng

Khi mã đơn động nhưng số tiền phải đúng, dùng matcher có chủ đích:

~~~java
import static org.mockito.ArgumentMatchers.*;

when(gateway.charge(anyString(), eq(9_000L)))
    .thenReturn(true);
~~~

Mockito yêu cầu **mọi đối số của cùng lời gọi** phải biểu diễn bằng matcher nếu một đối số đã dùng matcher. Ví dụ sau là sai:

~~~java
// Sai: trộn matcher với giá trị trực tiếp.
when(gateway.charge(anyString(), 9_000L))
    .thenReturn(true);
~~~

Ví dụ đúng:

~~~java
when(gateway.charge(anyString(), eq(9_000L)))
    .thenReturn(true);
~~~

Đừng thay mọi đối số bằng `any()` hoặc `anyLong()` nếu giá trị chính xác là điều cần chứng minh. Test xác nhận số tiền thanh toán có thể trở nên vô nghĩa nếu stub luôn trả thành công cho mọi số tiền kể cả số tiền bị tính sai.

### Hai lưu ý khác về matcher

- `anyString()` của Mockito **không khớp `null`**. Nếu code truyền `null`, stubbing có thể không được áp dụng.
- Matcher còn phải khớp **kiểu đối số**. Kiểm tra chữ ký phương thức và overload khi test có kết quả khó hiểu.

## 7. Phương thức void chưa được stub: không làm gì nhưng vẫn verify được

Một nhầm lẫn phổ biến là nghĩ cần stub mọi phương thức `void` trước khi test chạy:

~~~java
interface EventPublisher {
    void publish(String eventId);
}
~~~

Với mock thông thường:

~~~java
EventPublisher publisher = mock(EventPublisher.class);

// Không cần when/doNothing để phương thức void hoạt động trên mock.
publisher.publish("E-1");

// Lời gọi được ghi nhận dù không có event thật.
verify(publisher).publish("E-1");
~~~

`doNothing().when(publisher).publish("E-1")` thường dư thừa với mock mặc định. Chỉ dùng khi có lý do rõ: chẳng hạn thiết lập hành vi của **spy** hoặc cấu hình một chuỗi phản hồi phức tạp.

Nếu muốn mô phỏng lỗi khi publish, có thể chủ động stub một ngoại lệ:

~~~java
import static org.mockito.Mockito.*;

EventPublisher publisher = mock(EventPublisher.class);

doThrow(new IllegalStateException("Broker unavailable"))
    .when(publisher).publish("E-2");

// Gọi publisher.publish("E-2") bây giờ sẽ ném ngoại lệ.
~~~

Cách này khác với hành vi mặc định: test đã cấu hình **một hành vi có chủ đích** cho lời gọi.

Một mock không gửi event thật, không ghi database thật và không in log thật chỉ vì code gọi phương thức `void`. Verify chứng minh lời gọi đã được **gửi đến cộng tác viên mock**, không chứng minh tác dụng bên ngoài được hoàn thành.

## 8. Vì sao giá trị mặc định đôi khi gây lỗi NullPointerException?

Giả sử có một repository:

~~~java
record Customer(String id, String name) {}

interface CustomerRepository {
    Customer getById(String id);
}
~~~

Code đang kiểm thử:

~~~java
String customerName(CustomerRepository repository, String id) {
    return repository.getById(id).name();
}
~~~

Nếu `repository` là mock chưa stub, `getById(...)` thường trả `null`. Lời gọi `.name()` trên `null` gây `NullPointerException`.

Điều đó không có nghĩa Mockito có lỗi; test đã dùng một đối tượng chưa được cung cấp phản hồi cần thiết. Nên thiết lập giá trị có nghĩa:

~~~java
CustomerRepository repository = mock(CustomerRepository.class);

when(repository.getById("C-1"))
    .thenReturn(new Customer("C-1", "Lan"));

assertEquals("Lan", customerName(repository, "C-1"));
~~~

Nếu hợp đồng cho phép khách không tồn tại, cân nhắc thiết kế interface trả `Optional<Customer>` và kiểm thử rõ nhánh `Optional.empty()`. Tuy nhiên, **Optional rỗng mặc định do mock trả về cũng không tự chứng minh** dữ liệu thật không có khách. Phải phân biệt điều kiện test chủ động thiết lập với cơ chế fallback.

### Vì sao không nên "chữa" mọi NPE bằng deep stubs?

Mockito có `RETURNS_DEEP_STUBS` để tự tạo mock ở chuỗi lời gọi như `a.getB().getC()`. Điều này có thể làm test chạy được mà không phải stub từng cấp, nhưng thường che cấu trúc dữ liệu quá sâu và khiến test phụ thuộc vào chuỗi lời gọi nội bộ.

Với domain object đơn giản, tốt hơn là dùng **đối tượng thật**:

~~~java
Customer customer = new Customer("C-1", "Lan");
when(repository.getById("C-1")).thenReturn(customer);
~~~

Nếu cấu trúc phức tạp, có thể dùng builder hoặc factory tạo dữ liệu test, thay vì mock mọi getter. Hãy ưu tiên dữ liệu thật khi logic không có I/O và chỉ mock ranh giới phụ thuộc cần cô lập.

## 9. Default answer có thể được thay đổi

`RETURNS_DEFAULTS` là chế độ thông thường, nhưng Mockito cho phép chỉ định một **default answer khác** khi tạo mock. Khi đó, kết quả của lời gọi chưa stub có thể không giống bảng ở mục 3.

| Lựa chọn | Ý tưởng chính | Cân nhắc |
| --- | --- | --- |
| `RETURNS_DEFAULTS` | Trả giá trị mặc định phù hợp với kiểu | Đơn giản, rõ và đủ cho đa số unit test |
| `RETURNS_SMART_NULLS` | Cố gắng trả lời hữu ích; với kiểu có thể mock, có thể trả SmartNull giúp chẩn đoán lời gọi chưa stub | Dùng khi cần tìm nguồn NPE; không thay thế stubbing nghiệp vụ |
| `RETURNS_MOCKS` | Nếu không có giá trị rỗng phù hợp, thử tạo mock cho kiểu trả về | Dễ làm code tiếp tục chạy và che việc thiếu cấu hình |
| `RETURNS_DEEP_STUBS` | Cho phép stub/verify qua chuỗi mock lồng nhau | Dễ ràng buộc test vào cấu trúc gọi sâu |
| `CALLS_REAL_METHODS` | Gọi implementation thật ở phương thức chưa stub | Có thể gây tác dụng phụ và phụ thuộc trạng thái thật; không còn là mock chỉ trả giá trị mặc định |

Ví dụ tạo mock dùng SmartNull:

~~~java
import static org.mockito.Mockito.*;

CustomerRepository repository =
    mock(CustomerRepository.class, RETURNS_SMART_NULLS);

// Với kiểu trả về có thể mock, Mockito có thể trả về SmartNull;
// lỗi khi sử dụng sẽ chỉ về lời gọi chưa stub.
// Không nên suy diễn mọi kiểu luôn trả về SmartNull.
~~~

Không phải mọi kiểu tham chiếu đều được trả về SmartNull: Mockito có thể trả về giá trị rỗng thông thường hoặc `null`, tùy khả năng mock kiểu đó và quy tắc answer đang áp dụng. Không nên thiết kế yêu cầu nghiệp vụ dựa trên một ngoại lệ chẩn đoán của test double.

Ví dụ deep stubs, **chỉ để nhận diện cơ chế**:

~~~java
interface OrderApi {
    CustomerApi customer();
}

interface CustomerApi {
    String name();
}

OrderApi api = mock(OrderApi.class, RETURNS_DEEP_STUBS);
when(api.customer().name()).thenReturn("Lan");
~~~

Chuỗi trên tiện để thao tác API khó thay đổi, nhưng test thường bền hơn nếu có một đối tượng thật cho phần dữ liệu và chỉ stub một điểm ranh giới.

### Spy không giống mock mặc định

~~~java
class PriceCalculator {
    long total(long unitPrice, int quantity) {
        return Math.multiplyExact(unitPrice, quantity);
    }
}

PriceCalculator calculator = spy(new PriceCalculator());

long amount = calculator.total(2_000L, 3);
// amount == 6_000L: spy thường chạy phương thức thật
// khi chưa có stubbing.
~~~

Với spy, một lời gọi chưa stub **thường chạy logic thật**. Khi cần stub spy mà tránh gọi phương thức thật trong giai đoạn thiết lập, dùng dạng `doReturn(...).when(spy).method(...)`:

~~~java
doReturn(5_000L).when(calculator)
    .total(2_000L, 3);
~~~

Tránh lạm dụng spy chỉ để verify các phương thức nội bộ; dùng đối tượng thật cho phép tính thuần túy và mock/fake cho phụ thuộc ở ranh giới nghiệp vụ thường dễ hiểu hơn.

## 10. Strict stubbing không có nghĩa mọi lời gọi chưa stub đều bị cấm

Khi test dùng:

~~~java
@ExtendWith(MockitoExtension.class)
class SomeTest {
    @Mock
    PaymentGateway gateway;
}
~~~

Mockito Jupiter extension thường áp dụng cơ chế **strict stubbing** nhằm phát hiện cấu hình stub không cần thiết hoặc không nhất quán, chẳng hạn stub nhưng không hề sử dụng hoặc lời gọi có dấu hiệu lệch đối số.

Điều này khác với chính sách **mọi phương thức chưa stub phải ném lỗi**:

- Nhiều lời gọi không được stub vẫn dùng default answer; strict stubbing **không tự biến tất cả thành ngoại lệ**.
- Một lời gọi khác đối số so với stubbing có sẵn có thể gây chẩn đoán sớm, tùy tình huống, vì Mockito nghi ngờ test sai setup.
- Một stubbing không dùng có thể bị báo ở cuối test dưới dạng lỗi về unnecessary stubbing.

Ví dụ:

~~~java
when(gateway.charge("ORD-1", 9_000L))
    .thenReturn(true);

// Nếu code thực tế gọi gateway.charge("ORD-1", 10_000L),
// stubbing trên không khớp. Trong môi trường strict stubbing,
// test có thể nhận lỗi cấu hình stubbing, thay vì chỉ
// tiếp tục nhận false của default answer.
~~~

**Đừng tắt strict stubbing chỉ vì test bị báo lỗi.** Hãy kiểm tra yêu cầu nghiệp vụ, tham số và việc cấu hình stub. Chỉ dùng `lenient()` hoặc strictness khác khi bạn đã xác định rõ trường hợp đặc biệt, ví dụ fixture dùng chung có stub không được sử dụng ở một nhánh hợp lệ.

Có thể viết test rõ ràng hơn bằng cách:

1. Stub **chính xác** các phản hồi quyết định nhánh cần kiểm thử.
2. Không stub thêm khi không có ai dùng.
3. Tự kiểm tra qua assertion và verification các hành vi cần cam kết.
4. Đọc đầy đủ lỗi Mockito để biết là **logic sai**, **đối số lệch** hay **setup thừa**.

## 11. "Không stub" khác với "không verify"

Một cuộc gọi chưa stub vẫn được Mockito ghi nhận:

~~~java
EventPublisher publisher = mock(EventPublisher.class);

publisher.publish("E-100");

// Thành công vì lời gọi đã xảy ra.
verify(publisher).publish("E-100");
~~~

Nhưng nếu chưa gọi:

~~~java
EventPublisher publisher = mock(EventPublisher.class);

verify(publisher).publish("E-100");
// Thất bại vì không có lời gọi tương ứng.
~~~

Ngược lại, khi **đã gọi mock** bằng phương thức chưa stub:

~~~java
EventPublisher publisher = mock(EventPublisher.class);
publisher.publish("E-100");

verifyNoInteractions(publisher);
// Thất bại: đã có một tương tác trên publisher.
~~~

Điều này chứng minh **trả giá trị mặc định / không làm tác dụng phụ** và **lưu lịch sử tương tác** là hai cơ chế độc lập.

### Khi nào nên verify?

Chỉ verify khi lời gọi là một phần của yêu cầu:

- "Khi đơn thanh toán thành công, gửi đúng một thông báo xác nhận."
- "Khi đầu vào không hợp lệ, không thu tiền và không publish event."
- "Cổng thanh toán nhận đúng tổng tiền sau giảm giá."

Không cần verify mọi getter, mọi truy vấn nội bộ hoặc thứ tự của các helper khi mục tiêu chỉ là kết quả trả về. Nếu phần kiểm thử là tính toán thuần túy, assertion trên giá trị cuối cùng thường bền vững hơn khi refactor.

## 12. Những lỗi thường gặp khi quên stub

| Triệu chứng | Nguyên nhân có thể gặp | Hướng xử lý |
| --- | --- | --- |
| Test nhánh thất bại luôn đi qua, nhưng không cố ý từ chối thanh toán | `boolean` trên mock chưa stub trả `false` | Stub `false` rõ khi test nhánh từ chối; stub `true` cho nhánh thành công |
| Tổng tiền không giảm dù test chuẩn bị khách VIP | `long discountCents(...)` chưa stub nên trả 0 | Kiểm tra ID và số tiền trong `when(...).thenReturn(...)` |
| `NullPointerException` khi gọi getter của DTO | Phương thức mock trả về đối tượng domain `null` | Dùng đối tượng dữ liệu thật hoặc stub phản hồi |
| Không có khách nào trong danh sách | Repository mock trả collection rỗng mặc định | Stub collection chứa dữ liệu cho nhánh cần kiểm tra |
| Test chỉ chạy thành công khi không tạo stubbing | Phần setup cũ có stub thừa hoặc lệch đối số | Sửa setup cho đúng hợp đồng; tận dụng strict stubbing |
| Mockito báo không tìm thấy lời gọi cần verify | Code chưa gọi mock, gọi instance khác, hoặc sai tham số | Kiểm tra Arrange/Act, injected mock, nhánh và matcher |
| `verifyNoInteractions(...)` thất bại dù "mock chẳng làm gì" | Lời gọi `void` đã được ghi nhận dù không có I/O thật | Phân biệt lịch sử lời gọi và tác dụng phụ |
| Spy bất ngờ làm thay đổi trạng thái thật | Spy có thể chạy implementation thật khi chưa stub | Dùng mock/fake đúng ranh giới; cân nhắc `doReturn` cho spy |
| Code dùng chuỗi rỗng nhưng mock trả `null` | Nhầm default của `String` | Stub dữ liệu thật sự cần hoặc xử lý `null` đúng hợp đồng |

Một lỗi nguy hiểm là **test xanh đúng theo mặc định của Mockito nhưng sai theo yêu cầu**. Ví dụ test viết "không thanh toán thành công khi bị từ chối" mà không cấu hình cổng thanh toán trả từ chối; kết quả `false` chỉ cho thấy mock chưa được stub. Hãy chủ động diễn đạt điều kiện quan trọng trong phần Arrange, ngay cả khi giá trị được chọn bằng giá trị mặc định.

## 13. Quy tắc chọn giữa default, stub, fake và đối tượng thật

Cần tách hai quyết định:

1. **Điều gì sẽ xảy ra khi mock chưa được stub?** Đây là hành vi do default answer quyết định.
2. **Test nên dùng loại cộng tác viên nào?** Đây là quyết định dựa trên mục tiêu kiểm thử.

| Mục tiêu test | Cách làm đề xuất | Ví dụ |
| --- | --- | --- |
| Không quan tâm phản hồi của một phương thức `void`; chỉ cần verify gọi đúng | Dùng mock mặc định và `verify` | `verify(publisher).publish(eventId)` |
| Cần ép nhánh thành công/thất bại có ý nghĩa | Stub phản hồi tường minh | `when(gateway.charge(...)).thenReturn(true/false)` |
| Cần giá trị dữ liệu domain để code gọi getter | Trả đối tượng dữ liệu thật từ stub | `thenReturn(new Customer(...))` |
| Cần quan sát thay đổi trạng thái qua nhiều thao tác | Dùng fake có trạng thái | Repository trong bộ nhớ |
| Cần kiểm tra logic thuần túy, nhẹ, xác định | Dùng đối tượng thật | Bộ tính tổng, value object |
| Cần quan sát lệnh gửi tới phụ thuộc | Mock + verify tương tác có ý nghĩa | Cổng thông báo, thanh toán |
| Cần chạy một phần phương thức thật của legacy collaborator | Cân nhắc spy sau khi xem các lựa chọn trên | Spy class legacy có lý do cụ thể |

Đừng coi `RETURNS_DEFAULTS` là "fake hợp lệ" của nghiệp vụ. Một fake có hành vi được cài đặt theo hợp đồng (ví dụ repository lưu bản ghi vào map); mock mặc định chỉ cung cấp câu trả lời tổng quát từ kiểu trả về.

## 14. Bài tập tự luyện

**Bài tập A — dự đoán kết quả.** Tạo một mock có các phương thức trả `boolean`, `long`, `String`, `Optional<String>` và `List<String>`. Chưa stub gì. Dự đoán giá trị, sau đó viết assertion JUnit kiểm tra từng loại.

**Bài tập B — phân biệt void và verify.** Với `EventPublisher.publish("E-1")`, gọi phương thức trên mock chưa stub rồi dùng `verify`. Giải thích tại sao test verify có thể thành công mà hệ thống message broker chưa nhận được event nào.

**Bài tập C — nhánh bị che.** Viết test checkout với cổng thanh toán chưa stub, dịch vụ trả `paid=false`. Hãy sửa test để chủ động kiểm tra nhánh thanh toán bị từ chối bằng `thenReturn(false)`, sau đó thử nhánh thành công bằng `thenReturn(true)`.

**Bài tập D — sai đối số.** Stub `charge("ORD-1", 9_000L)` trả `true` nhưng gọi `charge("ORD-1", 8_000L)`. Quan sát điều gì xảy ra trong mock đơn giản; giải thích khi strict stubbing có thể cảnh báo setup sai.

**Bài tập E — NPE vì thiếu dữ liệu.** Một service gọi `repository.getById("C-1").name()`, trong khi repository là mock chưa stub. Xác định nguyên nhân và sửa test bằng một `Customer` thật.

**Bài tập F — lựa chọn double.** Một test muốn xác minh sau hai lần `save(...)`, repository có đúng hai đơn hàng. Nên dùng mock mặc định, stub phản hồi, fake lưu trong bộ nhớ hay database thật? Giải thích phạm vi mà cách chọn của bạn chứng minh.

**Bài tập G — đọc code.** Xem hai đoạn sau:

~~~java
EventPublisher publisher = mock(EventPublisher.class);
publisher.publish("E-1");
verify(publisher).publish("E-1");
~~~

~~~java
EventPublisher publisher = mock(EventPublisher.class);
verifyNoInteractions(publisher);
~~~

Cả hai có thể xanh không? Mỗi test chứng minh điều gì? Nếu thêm lời gọi `publish("E-1")` vào đoạn thứ hai, chuyện gì xảy ra?

### Gợi ý đáp án

| Bài | Điểm cần nắm |
| --- | --- |
| A | `false`, `0`, `null`, `Optional.empty()` và collection rỗng theo quy tắc thường gặp |
| B | Mock `void` không làm I/O thật, nhưng Mockito ghi nhận lời gọi để verify |
| C | Stub tường minh điều kiện nghiệp vụ; không suy diễn `false` mặc định là phản hồi thực |
| D | Lời gọi lệch đối số không dùng stubbing đã khai báo; strict stubbing có thể giúp phát hiện |
| E | Mock trả DTO `null`; dùng `thenReturn(new Customer(...))` để cấp dữ liệu cần thiết |
| F | Fake có trạng thái phù hợp cho unit test; database thật dành cho integration test về persistence |
| G | Đoạn đầu xác minh có đúng lời gọi; đoạn sau xác minh không có tương tác; thêm publish làm đoạn sau thất bại |

## 15. Checklist trước khi chốt test

- [ ] Tôi biết mỗi phụ thuộc đang là mock, stub, fake, spy hay đối tượng thật.
- [ ] Tôi không nhầm `false` hoặc `0` mặc định với một phản hồi nghiệp vụ đã được chủ động tạo.
- [ ] Các giá trị quyết định nhánh test đã được stub rõ khi cần.
- [ ] Stubbing khớp chính xác phương thức và đối số mà code đang kiểm thử sẽ gọi.
- [ ] Với `void` trên mock mặc định, tôi hiểu lời gọi không tạo tác dụng phụ thật nhưng có thể verify.
- [ ] Tôi không nhầm `String` mặc định với chuỗi rỗng hoặc domain object mặc định với object được tạo sẵn.
- [ ] Tôi dùng dữ liệu domain thật khi cần gọi getter hoặc thao tác trên dữ liệu.
- [ ] Tôi không tạo deep stubs nếu có thể dùng một object thật hoặc fake đơn giản.
- [ ] Tôi đọc cảnh báo strict stubbing và sửa nguyên nhân trước khi cân nhắc tắt strictness.
- [ ] Tôi chỉ verify tương tác thuộc hợp đồng, tránh test quá bám vào chi tiết triển khai.
- [ ] Tôi biết unit test với mock không chứng minh kết nối mạng, broker hay database thực sự hoạt động.

### Tài liệu tham khảo

- [Mockito API: `RETURNS_DEFAULTS`, `RETURNS_SMART_NULLS`, `RETURNS_MOCKS`, `RETURNS_DEEP_STUBS`](https://javadoc.io/static/org.mockito/mockito-core/5.21.0/org.mockito/org/mockito/Mockito.html)
- [Mockito API: cơ chế trả về rỗng của `ReturnsEmptyValues`](https://javadoc.io/static/org.mockito/mockito-core/5.14.2/org/mockito/internal/stubbing/defaultanswers/ReturnsEmptyValues.html)
- [Mockito documentation và ví dụ stubbing/verification](https://site.mockito.org/)
- [JUnit User Guide: Assertions và Jupiter tests](https://docs.junit.org/current/user-guide/)

---

**Ghi nhớ:** Khi chưa khai báo hành vi, **mock Mockito thông thường không gọi logic thật** mà dùng default answer theo kiểu trả về; với `void`, lời gọi thường không tạo tác dụng phụ nhưng vẫn được ghi nhận. Các giá trị `false`, `0`, `null` hoặc rỗng rất tiện cho việc dựng test, nhưng có thể che một nhánh sai nếu bạn quên stub. Hãy khai báo rõ các phản hồi quan trọng, kiểm tra kết quả hoặc trạng thái cần chứng minh, và chỉ dùng `verify` cho tương tác thật sự thuộc hợp đồng nghiệp vụ.
