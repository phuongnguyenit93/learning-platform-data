# Kiểm tra các trường nghiệp vụ cần thiết thay vì toàn bộ đối tượng

Khi unit test Java dùng Mockito để thay một dependency bằng mock, một yêu cầu thường gặp là **xác nhận đối tượng nào được gửi ra khỏi lớp đang kiểm thử**. Ví dụ: một service gửi lệnh thanh toán gồm mã đơn hàng, số tiền, loại tiền, thời điểm tạo, mã truy vết và metadata định tuyến. Test không nhất thiết phải so sánh **từng trường** của đối tượng đó: điều cốt yếu là kiểm tra những thông tin thuộc **hợp đồng nghiệp vụ đang được bảo vệ**.

`ArgumentCaptor<T>` của Mockito giúp lấy đối số đã truyền vào mock, rồi sử dụng assertion JUnit để kiểm tra **từng thuộc tính có ý nghĩa**. Thay vì thất bại vì một trường phụ như mã truy vết thay đổi, test chỉ thất bại khi mã đơn hàng, số tiền hoặc loại tiền sai — nếu đó là những trường thực sự quan trọng trong kịch bản.

Bài học thuộc chương **Thu thập tham số** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Ta sẽ thực hành với JUnit 5 và Mockito, phân biệt matcher với captor, xác minh tương tác vừa đủ, hiểu giới hạn khi captor giữ tham chiếu tới đối tượng thay đổi được, và tránh tạo test giòn khi refactor. Đây là một cách áp dụng test double để cô lập cổng ngoài, bên cạnh mock, stub, fake và spy.

## 1. Nêu đúng hợp đồng cần kiểm tra

Xét một lệnh gửi đến cổng thanh toán:

```java
import java.time.Instant;

record PaymentRequested(
    String orderId,
    long amountInCents,
    String currency,
    Instant requestedAt,
    String correlationId,
    String routingHint
) {}
```

Không phải mọi trường đều có cùng vai trò:

| Trường | Vai trò có thể có | Có nên assert trong mọi test? |
| --- | --- | --- |
| `orderId` | Gắn yêu cầu thanh toán với đúng đơn hàng | **Có**, nếu test kiểm tra yêu cầu gửi cho đơn nào |
| `amountInCents` | Số tiền cần thu, ảnh hưởng trực tiếp nghiệp vụ | **Có**, khi test kiểm tra tính đúng của số tiền |
| `currency` | Đơn vị tiền tệ áp dụng | **Có**, khi quy tắc quy định loại tiền |
| `requestedAt` | Thời điểm ghi nhận yêu cầu, phục vụ audit | Chỉ khi thời điểm là yêu cầu đang kiểm tra |
| `correlationId` | Truy vết request qua các hệ thống | Kiểm tra sự hiện diện/định dạng nếu đó là hợp đồng; không mặc định bắt bằng một ID cố định |
| `routingHint` | Chi tiết định tuyến có thể thay đổi theo triển khai | Thường **không**, trừ khi hợp đồng với hệ thống nhận quy định giá trị cụ thể |

**Câu hỏi dẫn đường:** “Nếu trường này đổi nhưng service vẫn đáp ứng đầy đủ yêu cầu nghiệp vụ, test có nên thất bại không?” Nếu câu trả lời là **không**, trường ấy có thể không nên xuất hiện trong assertion của kịch bản này.

Tuy vậy, **không kiểm tra toàn bộ đối tượng** không có nghĩa là **bỏ qua các trường quan trọng**. Một test chỉ xác nhận `event != null` trong khi số tiền bị ghi sai thường quá yếu. Cần chọn một **tập điều kiện đủ mạnh để bắt lỗi nghiệp vụ**, chứ không đơn thuần chọn ít dòng assertion.

## 2. `ArgumentCaptor` hoạt động như thế nào?

Với một mock, Mockito ghi nhận các lời gọi và đối số. `ArgumentCaptor` được dùng chủ yếu trong **bước verification** để thu thập đối số từ những lời gọi khớp:

```java
import org.mockito.ArgumentCaptor;

import static org.mockito.Mockito.verify;

ArgumentCaptor<PaymentRequested> captor =
    ArgumentCaptor.forClass(PaymentRequested.class);

verify(paymentPort).publish(captor.capture());

PaymentRequested actual = captor.getValue();
```

Đoạn trên là mẫu cú pháp: `paymentPort` giả định là mock đã được tạo và phương thức `publish(PaymentRequested)` đã được đối tượng đang test gọi. Quy trình đúng là:

1. Tạo mock và truyền nó cho **system under test** (SUT).
2. Gọi phương thức thật của SUT để tạo hành vi cần kiểm tra.
3. Dùng `verify(mock).method(captor.capture())` để xác nhận lời gọi và thu tham số.
4. Dùng `captor.getValue()` rồi `assertEquals`, `assertTrue`, `assertNotNull`, v.v. để kiểm tra những trường quan trọng.

`captor.capture()` là **argument matcher đặc biệt** dùng trong xác minh; nó không tự gọi dependency và không tự tạo một `PaymentRequested`. Nếu lời gọi mong đợi không tồn tại, `verify(...)` thất bại, nên không thể coi `getValue()` là bằng chứng khi chưa verify.

```mermaid
flowchart TD
    A["SUT tạo đối tượng và gọi mock"] --> B["Mockito ghi nhận invocation + đối số"]
    B --> C["verify(mock).method(captor.capture())"]
    C --> D{"Có lời gọi khớp?"}
    D -- "Không" --> E["Verification thất bại"]
    D -- "Có" --> F["getValue() / getAllValues()"]
    F --> G["Assert các trường thuộc hợp đồng nghiệp vụ"]
```

**Phân biệt:** stubbing như `when(...).thenReturn(...)` trả dữ liệu từ dependency *vào SUT*. Captor dùng khi ta muốn kiểm tra dữ liệu mà SUT *gửi sang dependency*. Hai chức năng có thể dùng trên cùng mock, nhưng không nên nhầm chúng.

## 3. Ví dụ hoàn chỉnh: lấy sự kiện thanh toán và kiểm tra đúng ba trường

Giả sử ứng dụng tạo `PaymentRequested` và gọi một cổng phát sự kiện. Mỗi yêu cầu còn có thời gian, correlation ID và gợi ý định tuyến. Chúng có thể thay đổi vì thay cách ghi log, thay gateway hoặc refactor, trong khi quy tắc cần bảo vệ là **mã đơn, số tiền và loại tiền phải đúng**.

### 3.1. Mã nghiệp vụ

```java
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;
import java.util.function.Supplier;

record PaymentRequested(
    String orderId,
    long amountInCents,
    String currency,
    Instant requestedAt,
    String correlationId,
    String routingHint
) {}

interface PaymentEventPort {
    void publish(PaymentRequested event);
}

final class PaymentApplicationService {
    private final PaymentEventPort events;
    private final Clock clock;
    private final Supplier<String> correlationIds;

    PaymentApplicationService(
        PaymentEventPort events,
        Clock clock,
        Supplier<String> correlationIds
    ) {
        this.events = Objects.requireNonNull(events);
        this.clock = Objects.requireNonNull(clock);
        this.correlationIds = Objects.requireNonNull(correlationIds);
    }

    void requestPayment(String orderId, long amountInCents) {
        if (orderId == null || orderId.isBlank() || amountInCents <= 0) {
            throw new IllegalArgumentException("Yêu cầu thanh toán không hợp lệ");
        }

        PaymentRequested event = new PaymentRequested(
            orderId,
            amountInCents,
            "VND",
            clock.instant(),
            correlationIds.get(),
            "route-v2"
        );
        events.publish(event);
    }
}
```

`PaymentEventPort` là ranh giới cần cô lập. Trong unit test, mock không gửi gì lên message broker thật: phương thức `void publish(...)` trên mock thường không làm gì, nhưng Mockito vẫn ghi nhận lời gọi.

`Clock` và `Supplier<String>` được tiêm vào service để có thể kiểm soát yếu tố ngoài nghiệp vụ trong những test thực sự cần. Với kịch bản chỉ kiểm tra mã đơn, số tiền và loại tiền, ta không phải đưa thời gian hoặc correlation ID vào assertion.

### 3.2. Test chỉ kiểm tra thuộc tính nghiệp vụ cần thiết

```java
import java.time.Clock;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class PaymentApplicationServiceTest {
    @Test
    void publishesCorrectOrderAmountAndCurrency() {
        PaymentEventPort events = mock(PaymentEventPort.class);
        PaymentApplicationService service = new PaymentApplicationService(
            events,
            Clock.systemUTC(),
            () -> UUID.randomUUID().toString()
        );

        service.requestPayment("O-42", 200_000L);

        ArgumentCaptor<PaymentRequested> captor =
            ArgumentCaptor.forClass(PaymentRequested.class);
        verify(events).publish(captor.capture());

        PaymentRequested sent = captor.getValue();
        assertEquals("O-42", sent.orderId());
        assertEquals(200_000L, sent.amountInCents());
        assertEquals("VND", sent.currency());
    }
}
```

Đây là một test có trọng tâm:

- `verify(events).publish(...)` chứng minh service đã gọi đúng ranh giới gửi sự kiện một lần (với `verify` mặc định là `times(1)` cho lời gọi khớp).
- Captor đưa `PaymentRequested` thực tế vào các assertion rõ ràng.
- Test phát hiện mã đơn sai, số tiền sai, loại tiền sai.
- Test không bị ảnh hưởng khi `routingHint` đổi từ `"route-v2"` sang `"route-v3"` hoặc correlation ID ngẫu nhiên thay đổi, **nếu** hai trường đó không thuộc hợp đồng của kịch bản này.

Người đọc test có thể biết **chính xác ba điều kiện đang được bảo vệ** mà không phải suy luận ý nghĩa từ một phép so sánh toàn bộ DTO.

## 4. Vì sao `assertEquals(expectedObject, actualObject)` có thể quá chặt?

Với Java `record`, `equals` so sánh các thành phần của record. Nếu test dựng một `PaymentRequested` kỳ vọng chứa **mọi trường**, nó sẽ kiểm tra luôn thời gian, correlation ID và routing hint:

```java
PaymentRequested expected = new PaymentRequested(
    "O-42",
    200_000L,
    "VND",
    java.time.Instant.parse("2026-01-01T00:00:00Z"),
    "fixed-correlation-id",
    "route-v2"
);

// Không phù hợp cho test ở mục 3:
// assertEquals(expected, captor.getValue());
```

Assertion toàn bộ ở đây dễ thất bại vì service dùng `Clock.systemUTC()` và tạo correlation ID ngẫu nhiên, dù thông tin thanh toán thật sự cần thiết đều đúng.

Một cách khác là cố định thời gian và ID chỉ để phép `assertEquals(expected, actual)` thành công. Điều đó **không sai về kỹ thuật**, nhưng có thể làm test phức tạp mà không giúp chứng minh kịch bản đang xét. Đừng thêm fixture không cần thiết chỉ để cố định những trường ngoài phạm vi yêu cầu.

### Khi nào kiểm tra toàn bộ đối tượng là hợp lý?

Nếu đối tượng truyền đi **chính là kết quả nghiệp vụ**, không có metadata biến thiên và `equals` phản ánh đúng hợp đồng, so sánh toàn bộ có thể là lựa chọn ngắn gọn nhất:

```java
record TransferInstruction(String fromAccount, String toAccount, long amount) {}

TransferInstruction expected =
    new TransferInstruction("A-1", "A-2", 50_000L);
```

Khi hợp đồng quy định cả ba trường đều phải đúng, `assertEquals(expected, actual)` hoặc `verify(port).send(expected)` có thể rõ hơn captor. **Không cần dùng `ArgumentCaptor` chỉ để thay một phép so sánh giá trị đơn giản.**

Ngược lại, với DTO lớn chứa metadata hoặc thông tin kỹ thuật, kiểm tra tập trường cần thiết thường bền vững hơn khi refactor.

## 5. Nếu timestamp hoặc correlation ID là hợp đồng, vẫn phải kiểm tra

Nguyên tắc không phải “bỏ qua mọi trường biến thiên”, mà là **kiểm tra có chủ đích**. Ví dụ, nếu service bắt buộc ghi đúng thời điểm do `Clock` cung cấp, hãy tạo thời gian xác định trong test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class PaymentTimestampTest {
    @Test
    void usesConfiguredClockForRequestTimestamp() {
        PaymentEventPort events = mock(PaymentEventPort.class);
        Instant fixedTime = Instant.parse("2026-06-01T10:00:00Z");
        Clock clock = Clock.fixed(fixedTime, ZoneOffset.UTC);
        PaymentApplicationService service =
            new PaymentApplicationService(events, clock, () -> "trace-test");

        service.requestPayment("O-99", 1_000L);

        ArgumentCaptor<PaymentRequested> captor =
            ArgumentCaptor.forClass(PaymentRequested.class);
        verify(events).publish(captor.capture());

        assertEquals(fixedTime, captor.getValue().requestedAt());
    }
}
```

Ví dụ này chỉ kiểm tra đúng một yêu cầu: **thời điểm của event phải lấy từ nguồn clock được tiêm**. Không dùng `Thread.sleep(...)` hoặc kiểm tra thời gian “gần với hiện tại” nếu đã có thể cố định `Clock`.

Tương tự, nếu correlation ID bắt buộc không được rỗng, có thể assert điều đó:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertNotNull;

String correlationId = captor.getValue().correlationId();
assertNotNull(correlationId);
assertFalse(correlationId.isBlank());
```

Đoạn trên là **phần mở rộng cho một test đã có captor**; không có lý do bắt correlation ID phải đúng chuỗi cụ thể nếu hợp đồng chỉ yêu cầu ID hiện diện và không rỗng.

## 6. Kết hợp `@Captor` và `@Mock` với JUnit Jupiter

Không bắt buộc tạo captor bằng `ArgumentCaptor.forClass(...)`. Khi sử dụng `mockito-junit-jupiter`, Mockito có thể khởi tạo annotation `@Captor` trong lớp test được gắn `@ExtendWith(MockitoExtension.class)`:

```java
import java.time.Clock;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

@ExtendWith(MockitoExtension.class)
class AnnotatedPaymentTest {
    @Mock
    PaymentEventPort events;

    @Captor
    ArgumentCaptor<PaymentRequested> eventCaptor;

    @Test
    void capturesWithAnnotation() {
        PaymentApplicationService service = new PaymentApplicationService(
            events, Clock.systemUTC(), () -> "trace-1"
        );

        service.requestPayment("O-42", 200_000L);

        verify(events).publish(eventCaptor.capture());
        assertEquals("O-42", eventCaptor.getValue().orderId());
        assertEquals(200_000L, eventCaptor.getValue().amountInCents());
    }
}
```

**Quan trọng:**

- `@Captor` **không tự quan sát mọi lời gọi**; vẫn cần `verify(...capture())` để thu đối số.
- `@Mock` cung cấp mock; `@Captor` cung cấp captor. Chúng có vai trò khác nhau.
- Không gọi thêm `MockitoAnnotations.openMocks(this)` nếu test đã dùng `MockitoExtension` để khởi tạo annotation: việc khởi tạo kép làm vòng đời mock/captor khó hiểu.
- Nếu **không** dùng extension, có thể tạo bằng `mock(...)` và `ArgumentCaptor.forClass(...)` như test đầu bài; cách này không cần lifecycle annotation.
- `@Captor` đặc biệt hữu ích khi làm việc với kiểu generic, ví dụ `ArgumentCaptor<List<String>>`, vì có thể khai báo kiểu trực tiếp ở field mà không phải thao tác ép kiểu thủ công.

Để sử dụng ví dụ `@ExtendWith`, môi trường test cần JUnit Jupiter và dependency tích hợp `mockito-junit-jupiter` tương thích. Không có extension thì các ví dụ dùng `Mockito.mock(...)` trực tiếp vẫn đầy đủ.

## 7. Bắt nhiều lời gọi: `getAllValues()` và phạm vi kiểm tra

Nếu một service gửi nhiều sự kiện lên cùng cổng, captor có thể lấy **tất cả đối số được xác minh** thông qua `getAllValues()`.

```java
import java.time.Clock;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.verify;

class MultiplePaymentEventsTest {
    @Test
    void capturesBusinessFieldsFromTwoRequests() {
        PaymentEventPort events = mock(PaymentEventPort.class);
        PaymentApplicationService service =
            new PaymentApplicationService(events, Clock.systemUTC(),
                () -> "test-trace");

        service.requestPayment("O-1", 1_000L);
        service.requestPayment("O-2", 2_000L);

        ArgumentCaptor<PaymentRequested> captor =
            ArgumentCaptor.forClass(PaymentRequested.class);
        verify(events, times(2)).publish(captor.capture());

        List<PaymentRequested> sent = captor.getAllValues();
        assertEquals(2, sent.size());
        assertEquals("O-1", sent.get(0).orderId());
        assertEquals(1_000L, sent.get(0).amountInCents());
        assertEquals("O-2", sent.get(1).orderId());
        assertEquals(2_000L, sent.get(1).amountInCents());
    }
}
```

Các lưu ý quan trọng:

- `captor.getValue()` trả về **giá trị được capture cuối cùng**; muốn kiểm tra nhiều lời gọi hãy dùng `getAllValues()`.
- `verify(events, times(2)).publish(captor.capture())` xác minh **hai lời gọi khớp**. Nếu không đủ lời gọi, `verify` thất bại.
- Với lời gọi tuần tự như ví dụ, thứ tự trong `getAllValues()` phản ánh thứ tự các đối số được ghi nhận. **Chỉ assert thứ tự** nếu đây là yêu cầu nghiệp vụ. Nếu không, so sánh tập mã đơn hoặc tra cứu theo ID có thể ít ràng buộc hơn.
- `ArgumentCaptor` **không chứng minh hệ thống nhận đã xử lý sự kiện**; nó chỉ thu đối số của lời gọi tới mock.

Ví dụ, nếu thứ tự phát hai yêu cầu **không** quan trọng, ta có thể kiểm tra theo ánh xạ:

```java
import java.util.Map;
import java.util.stream.Collectors;

Map<String, Long> amountsByOrder = sent.stream().collect(
    Collectors.toMap(PaymentRequested::orderId,
        PaymentRequested::amountInCents)
);

assertEquals(Map.of("O-1", 1_000L, "O-2", 2_000L), amountsByOrder);
```

Đoạn trên là phần mở rộng của test có `sent`. Nó kiểm tra đúng mã đơn và số tiền nhưng không buộc sự kiện phải xuất hiện theo vị trí 0/1, **nếu thứ tự không thuộc hợp đồng**. `Collectors.toMap(...)` giả định các `orderId` là duy nhất; nếu hợp đồng cho phép nhiều yêu cầu cùng ID, cần chọn cấu trúc kiểm tra khác.

## 8. Captor với nhiều tham số và quy tắc matcher

Một số cổng có cả tên topic và sự kiện:

```java
interface TopicEventPort {
    void publish(String topic, PaymentRequested event);
}
```

Nếu chỉ muốn thu `PaymentRequested` nhưng vẫn kiểm tra đúng topic:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.verify;

ArgumentCaptor<PaymentRequested> captor =
    ArgumentCaptor.forClass(PaymentRequested.class);

verify(topicPort).publish(eq("payments.requested"), captor.capture());
assertEquals("O-42", captor.getValue().orderId());
```

Đây là snippet trong một test đã tạo `topicPort` và chạy SUT. `eq(...)` là matcher cho đối số đầu tiên, `captor.capture()` là matcher cho đối số thứ hai. Khi đã dùng một matcher, Mockito yêu cầu **toàn bộ các đối số của cùng lời gọi** được cung cấp bằng matcher — do đó không nên viết `publish("payments.requested", captor.capture())`.

Nếu dữ liệu quan trọng nằm ở **hai đối số**, có thể dùng **hai captor khác kiểu**, nhưng đừng tạo thêm captor nếu `eq(...)` đã đủ làm rõ giá trị cố định.

## 9. `ArgumentCaptor` so với `argThat`, `eq` và `verify` trực tiếp

| Nhu cầu kiểm thử | Cách làm thường rõ nhất |
| --- | --- |
| Gửi đúng một giá trị có `equals` phản ánh hợp đồng | `verify(port).send(expected)` |
| Một trường cụ thể phải có giá trị cố định | `verify(port).send(argThat(e -> e != null && ...))` |
| Cần kiểm tra nhiều trường và muốn lỗi assertion chỉ ra trường sai | `ArgumentCaptor` + `assertEquals` từng trường |
| Cần kiểm tra đối số của nhiều lời gọi | `getAllValues()` sau `verify(..., times(n))` |
| Chỉ cần chắc chắn gọi một phương thức bất kể nội dung | `verify(port).send(any(Type.class))` nếu tham số không null |
| Cần dependency trả kết quả dựa vào đối số | `when(...argThat(...)).thenReturn(...)`, không ưu tiên captor trong stubbing |

Ví dụ dùng `argThat` ngay trong verification:

```java
import static org.mockito.ArgumentMatchers.argThat;

verify(events).publish(argThat((PaymentRequested event) ->
    event != null
        && "O-42".equals(event.orderId())
        && event.amountInCents() == 200_000L
        && "VND".equals(event.currency())
));
```

Đây là **lựa chọn thay thế** cho test dùng captor, không phải dòng verify bổ sung bắt buộc. `argThat` phù hợp khi predicate ngắn và rõ. Với nhiều trường, captor cộng các assertion riêng thường tạo **thông báo lỗi dễ chẩn đoán**: biết sai `amountInCents` hay `currency`.

Nếu record/DTO nhỏ và mọi trường đều là hợp đồng, `eq(expected)` có thể gọn hơn cả hai. Không có API nào “cao cấp hơn” bắt buộc dùng trong mọi test.

### Tránh dùng captor để cấu hình stubbing

Không nên thiết lập kết quả như thế này khi mục đích chỉ là khớp đầu vào:

```java
// Không ưu tiên:
// when(paymentGateway.authorize(captor.capture())).thenReturn("AUTH-OK");
```

Nếu phương thức không được gọi đúng như mong đợi, captor trong stubbing dễ dẫn đến test khó hiểu: test tưởng đã có đối số để assert nhưng thực tế không có lời gọi phù hợp. Với stubbing, hãy dùng `any(...)`, `eq(...)` hoặc `argThat(...)` để mô tả điều kiện trả về. Dùng captor **sau khi chạy SUT** để xem đối số thực tế trong verification.

## 10. Captor giữ **tham chiếu**, không tự chụp ảnh trạng thái đối tượng

Một bẫy quan trọng khi dùng object thay đổi được (*mutable*): captor thu thập **tham chiếu đối số** của lời gọi. Nó không bảo đảm tạo bản sao bất biến của dữ liệu tại thời điểm mock được gọi.

Xét ví dụ minh họa:

```java
final class MutableMessage {
    private String status;

    MutableMessage(String status) {
        this.status = status;
    }

    String status() {
        return status;
    }

    void setStatus(String newStatus) {
        status = newStatus;
    }
}

interface MutableMessagePort {
    void send(MutableMessage message);
}
```

```java
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;

class MutableArgumentTest {
    @Test
    void captorSeesLaterChangesToTheSameObject() {
        MutableMessagePort port = mock(MutableMessagePort.class);
        MutableMessage message = new MutableMessage("READY");

        port.send(message);
        message.setStatus("DONE");

        ArgumentCaptor<MutableMessage> captor =
            ArgumentCaptor.forClass(MutableMessage.class);
        verify(port).send(captor.capture());

        assertEquals("DONE", captor.getValue().status());
    }
}
```

Dù khi `send(...)` được gọi trạng thái là `"READY"`, đến lúc test đọc captor, **chính object đó đã bị đổi** thành `"DONE"`. Vì vậy, không nên dùng captor để suy luận chính xác trạng thái lịch sử của một object mutable nếu code có thể thay đổi nó sau lời gọi.

Giải pháp:

1. **Ưu tiên DTO bất biến** như `record` nếu phù hợp hợp đồng truyền thông điệp.
2. Khi cần kiểm tra **ảnh chụp tại thời điểm gọi**, dùng `doAnswer` để sao chép các trường cần thiết ngay lúc mock nhận lời gọi:

```java
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;

class MutableSnapshotTest {
    @Test
    void snapshotsTheStatusWhenSendIsCalled() {
        MutableMessagePort port = mock(MutableMessagePort.class);
        MutableMessage message = new MutableMessage("READY");
        List<String> statusesAtSendTime = new ArrayList<>();

        doAnswer(invocation -> {
            MutableMessage received = invocation.getArgument(0);
            statusesAtSendTime.add(received.status());
            return null;
        }).when(port).send(any(MutableMessage.class));

        port.send(message);
        message.setStatus("DONE");

        assertEquals(List.of("READY"), statusesAtSendTime);
    }
}
```

Đoạn thứ hai là **test độc lập**, sử dụng lại `MutableMessage` và `MutableMessagePort` đã khai báo phía trên. `doAnswer` mô phỏng tác dụng phụ/ghi snapshot tại **thời điểm gọi**, còn captor đọc tham chiếu sau khi verification xảy ra. Không nhầm hai mục đích này.

## 11. Đừng biến captor thành phép kiểm tra mọi chi tiết nội bộ

Những bài test dễ vỡ thường có nhiều đặc điểm:

- So sánh mọi trường của DTO, kể cả `traceId`, `requestedAt` hoặc khóa định tuyến không thuộc yêu cầu đang kiểm tra.
- `verifyNoMoreInteractions(...)` ở cuối mỗi test dù các lời gọi bổ sung không ảnh hưởng nghiệp vụ.
- Kiểm tra chính xác thứ tự hoặc số lần gọi chỉ vì mã hiện tại viết theo cách đó, thay vì hợp đồng yêu cầu.
- Dùng captor cho mọi dependency, kể cả nơi chỉ cần `assertEquals` trên kết quả trả về của SUT.
- Tạo dữ liệu ngẫu nhiên rồi cố định/assert giá trị ngẫu nhiên bằng nhiều thiết lập phụ không cần thiết.

Ngược lại, **bỏ qua trường nghiệp vụ thực sự cần** cũng là sai. Nếu payment service lỡ gửi số tiền bằng 100 thay vì 100_000, một test chỉ kiểm tra `orderId` sẽ vẫn pass. Không nên hy sinh khả năng phát hiện lỗi để test “đẹp”.

### Một cách đánh giá hiệu quả test

Với mỗi assertion, hãy hỏi:

1. Nếu assertion này bị bỏ đi, một **bug nghiệp vụ cụ thể nào** có thể lọt qua?
2. Nếu giá trị này thay đổi khi refactor nhưng hành vi bên ngoài vẫn đúng, test có nên thất bại?
3. Có assertion nào khác đã kiểm tra cùng điều kiện một cách đủ rõ chưa?

Ví dụ, trong kịch bản `requestPayment("O-42", 200_000L)`, kiểm tra `orderId`, `amountInCents` và `currency` có ý nghĩa. Kiểm tra `routingHint == "route-v2"` có thể không cần nếu đường định tuyến nằm ngoài yêu cầu. Nhưng nếu hệ thống thanh toán bắt buộc gửi sang topic hoặc route cụ thể theo hợp đồng tích hợp, chính nó lại là trường cần kiểm tra trong một test khác.

## 12. Quy trình thực hành khi thu thập tham số

```mermaid
flowchart TD
    A["Xác định hợp đồng nghiệp vụ"] --> B["Chọn các trường bắt buộc"]
    B --> C{"Cần kiểm tra toàn bộ giá trị?"}
    C -- "Có, equals phù hợp" --> D["verify với expected / eq"]
    C -- "Không" --> E{"Chỉ một điều kiện ngắn?"}
    E -- "Có" --> F["argThat"]
    E -- "Không, cần nhiều assertion" --> G["ArgumentCaptor"]
    G --> H["Gọi SUT, verify và capture"]
    H --> I["Assert từng trường cần thiết"]
    I --> J["Xem xét mutable / nhiều lời gọi / thứ tự"]
```

Trình tự áp dụng:

1. **Đọc hợp đồng:** dữ liệu nào phải được gửi đúng tại ranh giới của SUT?
2. **Chọn test double:** dùng mock cho cổng ngoài và không khởi động database/message broker thật; stub chỉ những lời gọi trả dữ liệu mà kịch bản cần.
3. **Gọi hành vi thật của SUT:** tránh gọi trực tiếp mock rồi assert captor như thể đã kiểm thử service.
4. **Verify một tương tác quan trọng:** ví dụ `verify(events).publish(captor.capture())`.
5. **Assert trường cần thiết:** dùng các assertion riêng để lỗi dễ chẩn đoán.
6. **Kiểm tra các trường biến thiên:** chỉ cố định `Clock`, ID hoặc metadata khi hợp đồng kịch bản yêu cầu.
7. **Kiểm tra số lần và thứ tự khi có ý nghĩa:** `times(n)` và `getAllValues()` nếu nhiều lời gọi; không áp đặt thứ tự nếu không cần.
8. **Giữ dữ liệu bất biến nếu có thể:** captor không tự tạo snapshot cho object mutable.

## 13. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao so sánh cả `PaymentRequested` bằng `assertEquals(expected, actual)` có thể khiến test thất bại dù mã đơn, số tiền và loại tiền đều đúng?

**Trả lời:** vì `equals` của record còn so sánh các trường như thời gian, correlation ID và routing hint. Những trường này có thể biến thiên hoặc là chi tiết triển khai không thuộc kịch bản kiểm thử.

**Câu 2.** Khi nào nên dùng `ArgumentCaptor` thay vì `argThat`?

**Trả lời:** khi muốn xem đối tượng thực tế và assert nhiều trường bằng các assertion JUnit riêng, giúp phân biệt chính xác trường sai. `argThat` phù hợp hơn với điều kiện khớp ngắn, rõ.

**Câu 3.** `captor.getValue()` và `captor.getAllValues()` khác nhau như thế nào?

**Trả lời:** `getValue()` trả đối số capture cuối; `getAllValues()` trả danh sách các đối số đã capture, hữu ích khi xác minh nhiều lời gọi.

**Câu 4.** Sau khi `send(message)` được gọi, service đổi `message.status`. Captor có tự giữ trạng thái cũ lúc gửi không?

**Trả lời:** không. Captor thường giữ tham chiếu tới chính đối tượng mutable. Dùng dữ liệu bất biến hoặc `doAnswer` để chụp các trường cần thiết ngay lúc gọi nếu phải kiểm tra trạng thái lịch sử.

**Câu 5.** `@Captor ArgumentCaptor<PaymentRequested>` đã đủ để tự động lưu mọi event chưa?

**Trả lời:** chưa. Cần khởi tạo annotation bằng cơ chế thích hợp (ví dụ `MockitoExtension`) và dùng `verify(mock).publish(captor.capture())` sau khi SUT chạy.

**Câu 6.** Tại sao chỉ assert `captured.orderId() == "O-42"` có thể là quá yếu trong test tạo yêu cầu thanh toán?

**Trả lời:** vì service có thể gửi sai số tiền hoặc loại tiền mà test không phát hiện. Phải kiểm tra **đủ tập trường thuộc hợp đồng nghiệp vụ**, không chỉ kiểm tra càng ít càng tốt.

**Ghi nhớ:** `ArgumentCaptor` giúp kiểm tra **đối số thực sự được SUT truyền qua ranh giới mock**. Hãy xác minh đúng lời gọi, thu tham số, rồi assert **những trường nghiệp vụ đủ để phát hiện lỗi**, thay vì mặc định so sánh toàn bộ đối tượng cùng metadata biến thiên. Khi đối tượng bất biến, khi test kiểm soát thời gian hợp lý và khi không verify thừa chi tiết triển khai, unit test Mockito sẽ dễ hiểu, đáng tin cậy và ít hỏng khi refactor.
