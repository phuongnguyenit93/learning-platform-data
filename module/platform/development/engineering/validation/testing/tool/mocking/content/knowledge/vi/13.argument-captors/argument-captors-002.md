# Khởi tạo `ArgumentCaptor` và `@Captor`

## Mục tiêu học tập

Trong unit test Java với Mockito, có những tình huống ta không chỉ muốn biết **một phương thức đã được gọi**, mà còn muốn quan sát **đối tượng nào đã được truyền vào lời gọi đó**. Đặc biệt, nếu đối số được tạo mới bên trong lớp đang kiểm thử (SUT), test không có sẵn tham chiếu để kiểm tra từng trường. `ArgumentCaptor<T>` giúp thu lại đối số mà mock đã nhận trong lúc **verification**.

Trong chương **Thu thập tham số** của module thực hành test double và Mockito, bạn sẽ biết cách:

- Khởi tạo captor bằng `ArgumentCaptor.forClass(...)` hoặc annotation `@Captor`.
- Hiểu vì sao `@Captor` cần Mockito khởi tạo, chẳng hạn thông qua `MockitoExtension` của JUnit 5.
- Dùng `capture()` cùng `verify(...)`, rồi đọc `getValue()` hoặc `getAllValues()`.
- Khai báo captor cho kiểu generic như `List<PaymentEvent>` và hiểu giới hạn của **type erasure**.
- Kết hợp captor với `eq(...)`, `times(...)` và cú pháp BDD `then(mock).should()` đúng cách.
- Chọn captor khi thật sự cần quan sát tham số, thay vì ràng buộc test vào mọi chi tiết triển khai.

## 1. Captor giải quyết vấn đề gì?

Giả sử sau khi ghi nhận thanh toán, service phải gửi một sự kiện tới cổng phát sự kiện. Trong mã thật, service tự tạo `PaymentEvent` rồi truyền nó cho `EventPublisher`:

```java
record PaymentEvent(String orderId, long amount, String status) {}

interface EventPublisher {
    void publish(String topic, PaymentEvent event);
}

final class PaymentEventService {
    private final EventPublisher publisher;

    PaymentEventService(EventPublisher publisher) {
        this.publisher = publisher;
    }

    void recordPaid(String orderId, long amount) {
        if (orderId == null || orderId.isBlank() || amount <= 0) {
            throw new IllegalArgumentException("Invalid payment");
        }

        PaymentEvent event = new PaymentEvent(orderId, amount, "PAID");
        publisher.publish("payments", event);
    }
}
```

Ta muốn kiểm tra:

1. Service gọi đúng topic `"payments"`.
2. Sự kiện chứa đúng `orderId`, `amount` và trạng thái `"PAID"`.
3. Test **không** gửi sự kiện lên message broker thật.

Vì vậy `PaymentEventService` phải là **đối tượng thật**, còn `EventPublisher` là **mock**. Captor được dùng để kiểm tra dữ liệu mà service đã truyền tới mock.

```mermaid
flowchart LR
    T["JUnit test"] --> S["PaymentEventService (SUT thật)"]
    S -->|"publish(topic, event)"| M["EventPublisher (Mockito mock)"]
    T -->|"verify(..., captor.capture())"| M
    M --> C["ArgumentCaptor giữ đối số event"]
    C --> A["Test assert các thuộc tính"]
```

**Phân biệt vai trò:** `@Mock` tạo test double cho phụ thuộc; `ArgumentCaptor` **không thay phụ thuộc và không tạo dữ liệu nghiệp vụ**. Nó chỉ ghi nhận đối số thực tế khi Mockito xác minh lời gọi.

## 2. Cách thứ nhất: `ArgumentCaptor.forClass(...)`

Đây là cách khởi tạo tường minh, phù hợp với một test nhỏ hoặc khi chỉ dùng một captor:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class PaymentEventCaptorWithFactoryTest {
    @Test
    void capturesEventCreatedInsideService() {
        // Arrange: mock phụ thuộc, dùng SUT thật.
        EventPublisher publisher = mock(EventPublisher.class);
        PaymentEventService service = new PaymentEventService(publisher);
        ArgumentCaptor<PaymentEvent> eventCaptor =
            ArgumentCaptor.forClass(PaymentEvent.class);

        // Act.
        service.recordPaid("ORD-42", 150_000L);

        // Assert: capture() là matcher trong lời gọi verify.
        verify(publisher).publish(
            eq("payments"),
            eventCaptor.capture()
        );

        PaymentEvent captured = eventCaptor.getValue();
        assertEquals("ORD-42", captured.orderId());
        assertEquals(150_000L, captured.amount());
        assertEquals("PAID", captured.status());
    }
}
```

Hãy đọc test theo thứ tự:

- `ArgumentCaptor.forClass(PaymentEvent.class)` tạo một captor cho đối số kiểu `PaymentEvent`; không cần annotation hoặc extension riêng để **khởi tạo captor** theo cách này.
- `service.recordPaid(...)` mới là hành động thực thi mã nghiệp vụ cần kiểm tra.
- `verify(publisher).publish(...)` tìm lời gọi đã xảy ra. Khi tìm thấy lời gọi khớp, `eventCaptor.capture()` lấy đối số vị trí thứ hai.
- `eventCaptor.getValue()` đọc lại đối tượng được capture để test kiểm tra các thuộc tính.

**Vì sao cần `eq("payments")`?** `capture()` là một argument matcher của Mockito. Khi một đối số trong cùng lời gọi `verify` dùng matcher, các đối số còn lại cũng phải dùng matcher, chẳng hạn `eq(...)`. Viết `verify(publisher).publish("payments", eventCaptor.capture())` có thể gây `InvalidUseOfMatchersException`.

> `getValue()` không chạy lại lời gọi `publish`, không đọc sự kiện từ broker, và không tự chứng minh việc phát sự kiện đã thành công ngoài hệ thống. Nó chỉ trả đối số mà **mock đã ghi nhận**.

## 3. Cách thứ hai: `@Captor` với `MockitoExtension`

Thay vì tạo captor trong từng phương thức test, ta có thể khai báo một field:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PaymentEventCaptorWithAnnotationTest {
    @Mock EventPublisher publisher;
    @Captor ArgumentCaptor<PaymentEvent> eventCaptor;

    @Test
    void capturesEventUsingAnnotatedField() {
        PaymentEventService service = new PaymentEventService(publisher);

        service.recordPaid("ORD-42", 150_000L);

        verify(publisher).publish(eq("payments"), eventCaptor.capture());
        assertEquals(
            new PaymentEvent("ORD-42", 150_000L, "PAID"),
            eventCaptor.getValue()
        );
    }
}
```

`@Captor` thuộc package `org.mockito.Captor`, còn `ArgumentCaptor` là kiểu generic `org.mockito.ArgumentCaptor`. Annotation đánh dấu field **để Mockito tạo captor và gán vào**, chứ không tự thực hiện khởi tạo khi Java tạo instance test.

Trong ví dụ trên, `@ExtendWith(MockitoExtension.class)` của JUnit 5 kích hoạt Mockito khởi tạo cả `@Mock` lẫn `@Captor`. Dự án cần thư viện **JUnit Jupiter**, **Mockito Core** và **`mockito-junit-jupiter`** tương thích. Nếu dùng một framework test khác, phải chọn cơ chế khởi tạo annotation tương ứng.

**Cạm bẫy thường gặp:**

```java
// Chỉ khai báo field, nhưng không dùng MockitoExtension
// hoặc cơ chế khởi tạo annotation tương đương:
@Captor ArgumentCaptor<PaymentEvent> eventCaptor;

// eventCaptor có thể vẫn là null và việc gọi capture() gây NPE.
```

Với JUnit 5, ưu tiên `MockitoExtension`; không gọi thêm `MockitoAnnotations.openMocks(this)` trong cùng test chỉ để khởi tạo lại những field đã được extension xử lý. Nếu chủ động dùng `openMocks` ở nơi không có extension, cần quản lý `AutoCloseable` được trả về theo vòng đời test.

## 4. So sánh nhanh hai cách khởi tạo

| Tiêu chí | `ArgumentCaptor.forClass(...)` | `@Captor` |
|---|---|---|
| Vị trí tạo | Thường ngay trong một test | Field của test class |
| Cần kích hoạt xử lý annotation? | **Không** đối với captor | **Có** |
| Kiểu đơn giản như `PaymentEvent` | Rõ ràng, trực tiếp | Gọn nếu dùng nhiều test |
| Kiểu generic như `List<PaymentEvent>` | Bị giới hạn bởi `List.class` và type erasure | **Thuận tiện hơn** nhờ khai báo generic trên field |
| Khi nào nên chọn | Test nhỏ, ít captor; muốn thấy setup tại chỗ | Test dùng `@Mock`/`MockitoExtension`, hoặc captor có generic |
| Kết quả `capture/getValue` | Giống nhau | Giống nhau |

**Không có cách nào “kiểm chứng tốt hơn” chỉ nhờ hình thức khởi tạo.** Chất lượng test phụ thuộc vào việc captor có bắt đúng lời gọi và assertions có kiểm tra đúng hợp đồng nghiệp vụ hay không.

## 5. Khởi tạo captor cho kiểu generic

Giả sử service chuyển một danh sách giao dịch thành danh sách sự kiện rồi gửi theo lô:

```java
import java.util.List;

interface BatchEventPublisher {
    void publishAll(String topic, List<PaymentEvent> events);
}

final class BatchPaymentService {
    private final BatchEventPublisher publisher;

    BatchPaymentService(BatchEventPublisher publisher) {
        this.publisher = publisher;
    }

    void recordPaidBatch(List<String> orderIds) {
        List<PaymentEvent> events = orderIds.stream()
            .map(id -> new PaymentEvent(id, 100L, "PAID"))
            .toList();
        publisher.publishAll("payments", events);
    }
}
```

Với `List<PaymentEvent>`, Java **không có** cú pháp `List<PaymentEvent>.class`. Cách dùng annotation thuận tiện hơn vì generic được ghi ngay trên field:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class BatchPaymentServiceCaptorTest {
    @Mock BatchEventPublisher publisher;
    @Captor ArgumentCaptor<List<PaymentEvent>> eventsCaptor;

    @Test
    void capturesListProducedByService() {
        BatchPaymentService service = new BatchPaymentService(publisher);

        service.recordPaidBatch(List.of("ORD-1", "ORD-2"));

        verify(publisher).publishAll(
            eq("payments"),
            eventsCaptor.capture()
        );
        assertEquals(
            List.of(
                new PaymentEvent("ORD-1", 100L, "PAID"),
                new PaymentEvent("ORD-2", 100L, "PAID")
            ),
            eventsCaptor.getValue()
        );
    }
}
```

`@Captor ArgumentCaptor<List<PaymentEvent>>` tránh việc người viết phải ép kiểu từ `ArgumentCaptor<List>` sang captor generic cụ thể. Tuy nhiên, hãy phân biệt:

- **Thông tin generic của field** giúp compiler và người đọc biết test định capture kiểu `List<PaymentEvent>`.
- Do **type erasure**, captor không tự duyệt mọi phần tử để bảo đảm tất cả đều là `PaymentEvent` ở runtime; chính assertion về nội dung danh sách mới kiểm chứng nghiệp vụ.
- Nếu chỉ biết `List.class`, `ArgumentCaptor.forClass(List.class)` có thể tạo captor cho kiểu `List` thô. Đừng dùng cast không an toàn chỉ để làm mất cảnh báo compiler; `@Captor` rõ ràng hơn trong test có generic.

## 6. `capture()`, `getValue()` và `getAllValues()`

Hãy nhớ ba thao tác có nhiệm vụ khác nhau:

| Phương thức | Thời điểm dùng | Ý nghĩa |
|---|---|---|
| `capture()` | **Trong `verify`** hoặc `then(mock).should()` | Đăng ký matcher để thu đối số của lời gọi được kiểm chứng |
| `getValue()` | **Sau khi verification thành công** | Trả đối số được capture gần nhất |
| `getAllValues()` | **Sau khi verification thành công** | Trả các đối số đã capture; hữu ích nếu có nhiều lời gọi khớp |

Ví dụ một service được gọi hai lần trong cùng test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

class MultiplePaymentEventsTest {
    @Test
    void capturesEveryMatchingInvocationInOrder() {
        EventPublisher publisher = mock(EventPublisher.class);
        PaymentEventService service = new PaymentEventService(publisher);
        ArgumentCaptor<PaymentEvent> captor =
            ArgumentCaptor.forClass(PaymentEvent.class);

        service.recordPaid("ORD-1", 100L);
        service.recordPaid("ORD-2", 200L);

        verify(publisher, times(2)).publish(eq("payments"), captor.capture());

        assertEquals(
            List.of(
                new PaymentEvent("ORD-1", 100L, "PAID"),
                new PaymentEvent("ORD-2", 200L, "PAID")
            ),
            captor.getAllValues()
        );
        assertEquals(
            new PaymentEvent("ORD-2", 200L, "PAID"),
            captor.getValue() // Giá trị cuối cùng.
        );
    }
}
```

`verify(..., times(2))` kiểm tra chính xác **hai lời gọi khớp với biểu thức xác minh**, đồng thời captor nhận hai đối số theo thứ tự tương ứng. Một đối số được capture có thể là một object mutable; captor giữ **tham chiếu**, không tự chụp bản sao bất biến của object đó. Nếu SUT sửa object sau khi truyền vào mock, test có thể nhìn thấy trạng thái đã bị sửa. Nên ưu tiên immutable value object/record cho event và DTO nếu phù hợp thiết kế.

**Nếu không có lời gọi khớp thì sao?** `verify(...)` sẽ thất bại; không nên gọi `getValue()` như một cách thay thế việc xác nhận có lời gọi. Khi captor chưa lưu được giá trị, `getValue()` không có đối số hợp lệ để trả và Mockito sẽ báo lỗi.

## 7. `@Captor` kết hợp BDD `then(mock).should()`

Người học đã quen với phong cách **Given – When – Then** có thể giữ nguyên captor và chỉ thay cách diễn đạt verification:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.then;

// Given: đã có @Mock publisher và @Captor eventCaptor được khởi tạo.
PaymentEventService service = new PaymentEventService(publisher);

// When:
service.recordPaid("ORD-42", 150_000L);

// Then:
then(publisher).should().publish(
    eq("payments"),
    eventCaptor.capture()
);
assertEquals("PAID", eventCaptor.getValue().status());
```

`then(publisher).should().publish(...)` tương đương về mục đích với `verify(publisher).publish(...)`. Captor hoạt động như nhau ở cả hai cách viết. Đoạn này minh họa phần thân của test và cần các import, fixture từ ví dụ trước.

## 8. Khi nào **không** cần `ArgumentCaptor`?

Captor không phải điều kiện để viết unit test tốt. Với `PaymentEvent` là một `record`, các thành phần đã có so sánh bằng giá trị. Đoạn sau gọn và vẫn bảo vệ đủ hợp đồng:

```java
verify(publisher).publish(
    "payments",
    new PaymentEvent("ORD-42", 150_000L, "PAID")
);
```

Không có matcher nào ở đây, vì vậy không cần `eq(...)`. `equals` của record sẽ so sánh các thành phần. Captor hữu ích hơn khi:

- SUT tạo object lớn, chỉ một vài trường là hợp đồng cần kiểm tra.
- Test phải kiểm tra nhiều thuộc tính theo những assertion riêng để báo lỗi dễ hiểu.
- SUT phát nhiều event và cần kiểm tra danh sách giá trị cùng thứ tự.
- Đối số được tạo động bên trong SUT và không thể biểu diễn đơn giản bằng một giá trị expected cố định.

Khi yêu cầu có thể diễn đạt ngắn bằng `verify(mock).send(expected)` hoặc `verify(mock).send(argThat(...))`, không cần thêm captor chỉ để tăng số dòng test.

### So sánh `ArgumentCaptor` và `argThat`

```java
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

verify(publisher).publish(
    eq("payments"),
    argThat(event ->
        event != null && event.amount() > 0
            && "PAID".equals(event.status()))
);
```

`argThat(...)` phù hợp với điều kiện ngắn nằm ngay trong verification. Captor tốt hơn khi muốn lấy đối số ra và assert nhiều thuộc tính riêng biệt. **Cả hai đều kiểm tra lời gọi của mock**, không thay thế assertion trên kết quả trả về nếu đó mới là yêu cầu chính.

## 9. Captor không phải công cụ stubbing mặc định

Về mặt API, `capture()` là matcher và có thể xuất hiện trong một số biểu thức stubbing. Nhưng đối với unit test thông thường, **nên dùng captor ở pha Assert/Verify**, sau khi SUT đã chạy:

```java
// Nên: arrange dữ liệu theo hợp đồng.
when(repository.findById("ORD-42")).thenReturn(expectedOrder);

// Act: gọi SUT thật.
service.process("ORD-42");

// Assert: capture dữ liệu mà SUT tạo và gửi.
verify(audit).record(auditCaptor.capture());
assertEquals("ORD-42", auditCaptor.getValue().orderId());
```

Đoạn trên là **mẫu minh họa**, không phải một class Java độc lập: `repository`, `expectedOrder`, `service` và `audit` đại diện cho fixture của ứng dụng. Khi muốn stub có điều kiện theo đầu vào, dùng `eq(...)`, `argThat(...)` hoặc một fake phù hợp. Captor ở bước stubbing dễ khiến test phụ thuộc vào cách Mockito khớp lời gọi, trong khi mục tiêu chính của captor là **kiểm tra đầu ra qua tương tác**.

Một số sai lầm phổ biến:

| Sai lầm | Vì sao có vấn đề? | Cách khắc phục |
|---|---|---|
| Gọi `getValue()` trước khi `verify` | Chưa có giá trị được capture | Chạy SUT, verify, rồi mới đọc captor |
| Khai báo `@Captor` nhưng không kích hoạt Mockito | Field có thể là `null` | Dùng `MockitoExtension` hoặc cơ chế tương đương |
| Trộn `"payments"` với `captor.capture()` | Một lời gọi trộn matcher và literal | Dùng `eq("payments")` cho đối số còn lại |
| Chỉ dùng `getValue()` cho nhiều lượt gọi | Chỉ thấy giá trị cuối | Dùng `getAllValues()` cùng `times(n)` |
| Captor kiểu `List<T>` được xem như tự xác minh mọi phần tử | Generic bị erasure ở runtime | Assert rõ nội dung và phần tử quan trọng |
| Captor trên mọi helper nội bộ | Test dễ vỡ khi refactor dù đầu ra không đổi | Chỉ capture ranh giới có hợp đồng dữ liệu |
| Dùng captor để “chứng minh message broker đã lưu event” | Captor chỉ thấy lời gọi tới mock | Kiểm thử tích hợp adapter/broker riêng |

## 10. Kiểm chứng tương tác vừa đủ

Những bài học về Mockito còn yêu cầu tránh test **dễ vỡ khi refactor**. Với `PaymentEventService`, việc tạo đúng event và gửi tới `EventPublisher` là tác dụng phụ nghiệp vụ cần bảo vệ, nên capture event là hợp lý. Nhưng nếu một service chỉ tính tổng tiền thuần túy và trả về `long`, việc thêm mock và captor cho các phép tính nội bộ thường không làm test tốt hơn.

Hãy đặt ba câu hỏi trước khi tạo captor:

1. **Đối số này có phải dữ liệu nằm trên ranh giới quan sát được không?** Ví dụ sự kiện gửi tới gateway, DTO lưu vào repository hoặc lệnh gửi email.
2. **Có thể kiểm chứng ngắn hơn bằng giá trị mong đợi không?** Nếu object có `equals` đúng ngữ nghĩa, `verify(..., expected)` thường đơn giản hơn.
3. **Nếu refactor nội bộ mà giữ nguyên kết quả/ngữ nghĩa, test có còn PASS không?** Nếu không, captor có thể đang khóa chặt chi tiết không thuộc hợp đồng.

Với tình huống không được xuất bản event khi dữ liệu sai, không cần captor:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

import org.junit.jupiter.api.Test;

class PaymentEventValidationTest {
    @Test
    void doesNotPublishInvalidPayment() {
        EventPublisher publisher = mock(EventPublisher.class);
        PaymentEventService service = new PaymentEventService(publisher);

        assertThrows(
            IllegalArgumentException.class,
            () -> service.recordPaid("ORD-42", 0L)
        );
        verifyNoInteractions(publisher);
    }
}
```

`verifyNoInteractions(publisher)` nêu chính sách rõ ràng: đầu vào không hợp lệ phải bị từ chối **trước khi phát event**. Captor không giúp gì thêm khi không có lời gọi cần kiểm tra.

## 11. Bài tập tự kiểm tra

**Câu 1.** Bạn chỉ cần capture một đối tượng `PaymentEvent` trong một test dùng `mock(...)` trực tiếp, không dùng `MockitoExtension`. Nên khởi tạo thế nào?

**Đáp án:** `ArgumentCaptor<PaymentEvent> captor = ArgumentCaptor.forClass(PaymentEvent.class);`. Cách này không cần Mockito khởi tạo annotation captor.

**Câu 2.** Bạn viết `@Captor ArgumentCaptor<PaymentEvent> captor;` trong test JUnit 5 nhưng `captor` bằng `null`. Nguyên nhân thường gặp?

**Đáp án:** Chưa bật `@ExtendWith(MockitoExtension.class)` hoặc cơ chế xử lý annotation tương đương. Annotation không tự cấp phát field.

**Câu 3.** `verify(publisher).publish("payments", captor.capture())` có vấn đề gì?

**Đáp án:** `capture()` là matcher, còn `"payments"` là literal thường. Dùng `verify(publisher).publish(eq("payments"), captor.capture())`.

**Câu 4.** Hai lời gọi tạo hai `PaymentEvent` khác nhau. `getValue()` trả event nào và làm sao đọc cả hai?

**Đáp án:** `getValue()` trả event được capture cuối cùng. `getAllValues()` trả danh sách những event đã capture; thường đi cùng `verify(mock, times(2))...`.

**Câu 5.** `@Captor ArgumentCaptor<List<PaymentEvent>>` có tự xác minh mọi phần tử thực tế trong danh sách đều đúng trường `status` không?

**Đáp án:** Không. `@Captor` giúp khởi tạo captor với khai báo generic; test vẫn phải assert các phần tử và thuộc tính cần bảo vệ.

**Câu 6.** Nếu chỉ muốn kiểm tra `publisher.publish("payments", expectedEvent)`, mà `expectedEvent` đã có `equals` phù hợp, có bắt buộc phải dùng captor?

**Đáp án:** Không. `verify(publisher).publish("payments", expectedEvent)` đơn giản và đủ ý nghĩa; captor chỉ hữu ích khi việc thu rồi kiểm tra đối số bổ sung giá trị rõ ràng.

### Ghi nhớ

- `ArgumentCaptor.forClass(Type.class)` khởi tạo captor **tường minh**; `@Captor ArgumentCaptor<Type>` khai báo field để **Mockito khởi tạo**.
- Với JUnit 5, `@ExtendWith(MockitoExtension.class)` thường là cách gọn nhất để khởi tạo `@Mock` và `@Captor`.
- Dùng `capture()` trong `verify` hoặc `then(mock).should()`; chỉ sau đó mới đọc `getValue()` hoặc `getAllValues()`.
- Khi cùng lời gọi có matcher `capture()`, hãy dùng `eq(...)` hoặc matcher thích hợp cho các đối số còn lại.
- `@Captor` đặc biệt tiện cho kiểu generic; nó **không tự bảo đảm nội dung danh sách đúng** ở runtime.
- Chỉ capture các tham số là **một phần hợp đồng nghiệp vụ**, tránh biến test thành bản sao của các chi tiết triển khai.
