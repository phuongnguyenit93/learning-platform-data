# `eq`, `same` và sự khác nhau giữa bằng giá trị với cùng đối tượng

> **Đối sánh tham số — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Khi dùng Mockito để cô lập phụ thuộc trong unit test Java, người học thường viết `verify(mock).save(expected)` hoặc `when(mock.find(...)).thenReturn(...)`. Nhưng “đúng đối số” có hai nghĩa khác nhau: **hai đối tượng có giá trị tương đương** và **hai biến trỏ tới chính cùng một đối tượng**. Mockito cung cấp `eq(...)` và `same(...)` để diễn đạt rõ hai ý định đó. Bài này kết nối quy tắc `equals`/`==` trong Java với stubbing, argument matcher, verification và `ArgumentCaptor` để tránh test quá chặt vào chi tiết triển khai.

## 1. Một ví dụ tưởng đơn giản nhưng dễ nhầm

Giả sử một dịch vụ tạo yêu cầu thanh toán:

```java
record PaymentRequest(String orderId, BigDecimal amount) { }

PaymentRequest expected =
        new PaymentRequest("ORD-17", new BigDecimal("250.00"));
PaymentRequest actual =
        new PaymentRequest("ORD-17", new BigDecimal("250.00"));
```

Hai biến trên chứa hai tham chiếu khác nhau vì đã gọi `new` hai lần, nhưng record Java tự sinh `equals` để so sánh các thành phần.

```java
assertEquals(expected, actual); // PASS: giá trị tương đương.
assertNotSame(expected, actual); // PASS: hai đối tượng khác nhau.
```

Khi kiểm tra một lời gọi tới mock, bạn có thể muốn:

- **Kiểm tra dữ liệu:** cổng thanh toán nhận yêu cầu có mã đơn `ORD-17` và số tiền `250.00`, bất kể SUT tạo một object mới hay truyền object có sẵn. Đây là trường hợp của `eq(expected)`.
- **Kiểm tra danh tính tham chiếu:** một adapter phải chuyển tiếp **chính object nhận vào**, không tạo bản sao. Đây là trường hợp của `same(original)`.

Không có lựa chọn nào tốt hơn trong mọi tình huống. Câu hỏi là **hợp đồng nghiệp vụ đang đòi hỏi dữ liệu đúng hay cùng một instance?** Với các giá trị như request, DTO, record, phần lớn test quan tâm đến dữ liệu; với một API cần chuyển nguyên handle hoặc object mutable, danh tính tham chiếu có thể là yêu cầu thực sự.

## 2. Nền tảng Java: `==`, `equals` và JUnit assertions

Trên kiểu tham chiếu Java, `a == b` kiểm tra **hai biến có cùng tham chiếu** hay không. `a.equals(b)` thường được sử dụng để so sánh ý nghĩa giá trị, **nhưng kết quả phụ thuộc implementation `equals` của lớp**.

```java
String first = new String("hello");
String second = new String("hello");

assertEquals(first, second);    // Giá trị chuỗi bằng nhau.
assertNotSame(first, second);   // Hai String khác instance.
```

Một đối tượng không override `equals` sẽ kế thừa `Object.equals`, vốn mặc định tương đương với kiểm tra cùng tham chiếu. Ngược lại, `String`, nhiều lớp thư viện và `record` có quy tắc `equals` dựa trên giá trị.

| Kiểm tra | So sánh gì? | Câu hỏi thực chất |
| --- | --- | --- |
| `a == b` (hai tham chiếu) | Danh tính object | Hai biến đang trỏ cùng instance? |
| `a.equals(b)` | Quy tắc của lớp | Lớp coi hai object có bằng nhau không? |
| `Objects.equals(a, b)` | Equality có xử lý `null` | Hai giá trị bằng nhau, kể cả khi cùng `null`? |
| JUnit `assertEquals(a, b)` | Equality trong assertion | Giá trị thực tế có bằng giá trị kỳ vọng? |
| JUnit `assertSame(a, b)` | Identity trong assertion | Hai tham chiếu có là một không? |
| Mockito `eq(a)` | Matcher theo equality | Đối số SUT gửi có bằng `a`? |
| Mockito `same(a)` | Matcher theo identity | Đối số SUT gửi có là chính `a`? |

Lưu ý JUnit `assertEquals`/`assertSame` là **assertion chạy trên giá trị đã có**. Mockito `eq`/`same` là **argument matcher đăng ký điều kiện cho một lời gọi mock**, không phải hai assertion độc lập.

### Khi `equals` chưa được định nghĩa theo giá trị

```java
final class LegacyRequest {
    final String orderId;

    LegacyRequest(String orderId) {
        this.orderId = orderId;
    }
}

LegacyRequest a = new LegacyRequest("ORD-17");
LegacyRequest b = new LegacyRequest("ORD-17");

assertNotSame(a, b);
assertNotEquals(a, b); // Không override equals: khác reference.
```

Trong trường hợp này, `eq(a)` cũng **không tự so sánh field `orderId`**. Đối với các object thông thường, Mockito dựa trên quy tắc equality, nên hai instance có cùng dữ liệu nhưng không có `equals` thích hợp sẽ không khớp. Nếu cần kiểm tra nội dung, dùng `argThat` hoặc `ArgumentCaptor`, hoặc thiết kế một value object với `equals` đúng nghĩa.

## 3. Mockito `eq(...)` và `same(...)` hoạt động như thế nào?

`eq(expected)` đặt điều kiện **đối số thực tế phải bằng expected theo phép so sánh giá trị** mà Mockito sử dụng. Với những object thông thường, kết quả chủ yếu dựa trên `equals`. `same(reference)` đặt điều kiện **đối số thực tế phải là đúng cùng object reference**.

```java
PaymentRequest expected =
        new PaymentRequest("ORD-17", new BigDecimal("250.00"));

verify(gateway).charge(eq(expected));
```

Nếu SUT đã gọi:

```java
gateway.charge(new PaymentRequest("ORD-17", new BigDecimal("250.00")));
```

thì `eq(expected)` có thể khớp: record có các thành phần bằng nhau. Nhưng `same(expected)` sẽ **không** khớp vì SUT đã tạo instance khác.

| Đối số thực tế SUT gửi | `eq(expected)` | `same(expected)` |
| --- | :---: | :---: |
| Chính đối tượng `expected` | ✓ | ✓ |
| Một `new PaymentRequest(...)` có các field bằng `expected` | ✓ | — |
| Một object khác với số tiền hoặc mã đơn khác | — | — |
| Một object mới có `equals` bị định nghĩa chỉ theo ID | Tùy `equals` | — |
| `null` khi `expected` không phải `null` | — | — |

**Quan trọng:** Matcher không tự tạo ra một giá trị cần so sánh. `eq(...)` và `same(...)` ghi nhận matcher trong Mockito, còn giá trị được trả về từ lời gọi matcher trong quá trình dựng biểu thức thường chỉ là giá trị giả (*dummy value*). Chỉ dùng chúng trong phạm vi lời gọi Mockito như `when(...)`, `verify(...)`, `doReturn(...).when(...)`.

### `eq` không tự nhiên “thông minh hơn” `equals`

Nếu lớp triển khai `equals` chỉ so sánh mã đơn nhưng bỏ qua số tiền, `eq(request)` sẽ chấp nhận hai request có cùng mã đơn dù số tiền khác. Vì vậy, trước khi dùng `eq` để khẳng định dữ liệu quan trọng, cần biết **equality contract** của kiểu đối số. Với DTO có nhiều field và `equals` không phù hợp, dùng captor để assert field cụ thể có thể an toàn hơn.

## 4. Ví dụ JUnit 5 + Mockito hoàn chỉnh

Ví dụ sử dụng Java 17+ (để có `record`), JUnit Jupiter và Mockito. `PaymentGateway` là phụ thuộc được mock, còn `PaymentService` là SUT thật. Hai phương thức của SUT minh họa hai hợp đồng khác nhau: tạo request mới dựa trên dữ liệu đầu vào và chuyển tiếp chính request được cung cấp.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.same;
import static org.mockito.Mockito.verify;

import java.math.BigDecimal;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PaymentServiceTest {

    record PaymentRequest(String orderId, BigDecimal amount) { }

    interface PaymentGateway {
        void charge(PaymentRequest request);
    }

    static final class PaymentService {
        private final PaymentGateway gateway;

        PaymentService(PaymentGateway gateway) {
            this.gateway = gateway;
        }

        void submit(String orderId, BigDecimal amount) {
            // SUT chủ động tạo một request mới.
            gateway.charge(new PaymentRequest(orderId, amount));
        }

        void forward(PaymentRequest request) {
            // Hợp đồng: chuyển nguyên tham chiếu đã nhận.
            gateway.charge(request);
        }
    }

    @Mock PaymentGateway gateway;
    private PaymentService sut;

    @BeforeEach
    void setUp() {
        sut = new PaymentService(gateway);
    }

    @Test
    void submit_tao_request_moi_nhung_du_lieu_phai_dung() {
        PaymentRequest expected = new PaymentRequest(
                "ORD-17", new BigDecimal("250.00"));

        sut.submit("ORD-17", new BigDecimal("250.00"));

        // Hợp đồng quan tâm đến dữ liệu, không yêu cầu same instance.
        verify(gateway).charge(eq(expected));
    }

    @Test
    void forward_phai_chuyen_dung_object_duoc_cung_cap() {
        PaymentRequest original = new PaymentRequest(
                "ORD-18", new BigDecimal("100.00"));

        sut.forward(original);

        // Hợp đồng này chủ ý yêu cầu không thay thế object.
        verify(gateway).charge(same(original));
    }

    @Test
    void dung_captor_de_kiem_tra_field_cua_request() {
        sut.submit("ORD-19", new BigDecimal("75.00"));

        ArgumentCaptor<PaymentRequest> captor =
                ArgumentCaptor.forClass(PaymentRequest.class);
        verify(gateway).charge(captor.capture());

        PaymentRequest sent = captor.getValue();
        assertEquals("ORD-19", sent.orderId());
        assertEquals(new BigDecimal("75.00"), sent.amount());
    }

    @Test
    void captor_cung_co_the_kiem_tra_reference_neu_can() {
        PaymentRequest original = new PaymentRequest(
                "ORD-20", new BigDecimal("25.00"));

        sut.forward(original);

        ArgumentCaptor<PaymentRequest> captor =
                ArgumentCaptor.forClass(PaymentRequest.class);
        verify(gateway).charge(captor.capture());

        assertSame(original, captor.getValue());
    }
}
```

**Ý nghĩa từng test:**

1. `submit_tao_request_moi_nhung_du_lieu_phai_dung`: SUT tạo object mới; `eq` kiểm tra request gửi qua gateway có **nội dung mong đợi**.
2. `forward_phai_chuyen_dung_object_duoc_cung_cap`: yêu cầu chuyển tiếp cùng instance; `same` diễn đạt chính xác hợp đồng này.
3. `dung_captor_de_kiem_tra_field_cua_request`: dùng `ArgumentCaptor` khi muốn quan sát riêng những trường nghiệp vụ quan trọng.
4. `captor_cung_co_the_kiem_tra_reference_neu_can`: captor đọc object thực tế đã gửi, sau đó JUnit `assertSame` kiểm tra danh tính tham chiếu. Đây là lựa chọn thay thế cho `same(...)` trong verification khi cần thêm nhiều assertion.

Không có test nào mock `PaymentService`; nếu mock chính SUT, ta chỉ kiểm tra Mockito trả lời theo setup, không thực thi logic thật. Mỗi test có mock độc lập nhờ `MockitoExtension` với vòng đời mặc định của JUnit 5.

### Tại sao không nên dùng `same` trong test đầu tiên?

`submit(...)` chủ động tạo object mới. Nếu test viết:

```java
PaymentRequest expected =
        new PaymentRequest("ORD-17", new BigDecimal("250.00"));

sut.submit("ORD-17", new BigDecimal("250.00"));

// Sai ý định cho hợp đồng chỉ yêu cầu dữ liệu bằng nhau:
// verify(gateway).charge(same(expected));
```

Verification sẽ không khớp dù số tiền và mã đơn hoàn toàn chính xác. Test đã tự áp thêm quy định **phải dùng cùng instance** mà nghiệp vụ không yêu cầu. Khi refactor từ tái sử dụng request sang tạo request mới bất biến, một test `same` không có lý do nghiệp vụ sẽ trở nên dễ vỡ.

## 5. `eq` và `same` trong stubbing: trả về dữ liệu cho đúng điều kiện

Matcher không chỉ dùng với `verify`. Chúng còn giúp stub một phụ thuộc theo đối số SUT gửi đến.

Giả sử có interface:

```java
interface QuoteProvider {
    BigDecimal quote(PaymentRequest request);
}
```

Test stub theo **giá trị**:

```java
QuoteProvider provider = mock(QuoteProvider.class);
PaymentRequest template =
        new PaymentRequest("ORD-21", new BigDecimal("20.00"));

when(provider.quote(eq(template)))
        .thenReturn(new BigDecimal("19.00"));

// Một request MỚI nhưng bằng giá trị vẫn khớp:
BigDecimal price = provider.quote(
        new PaymentRequest("ORD-21", new BigDecimal("20.00")));
assertEquals(new BigDecimal("19.00"), price);
```

Test stub theo **danh tính**:

```java
QuoteProvider provider = mock(QuoteProvider.class);
PaymentRequest original =
        new PaymentRequest("ORD-22", new BigDecimal("20.00"));

when(provider.quote(same(original)))
        .thenReturn(new BigDecimal("18.00"));

// Phản hồi được stub chỉ áp dụng cho chính original:
assertEquals(new BigDecimal("18.00"), provider.quote(original));
```

Ở đoạn thứ hai, nếu gọi `provider.quote(new PaymentRequest("ORD-22", ...))`, matcher `same(original)` không khớp. Với kiểu trả về `BigDecimal`, nếu không có stub nào khớp thì mock thông thường dùng câu trả lời mặc định, thường là `null`.

Hai ví dụ trên chỉ minh họa **cơ chế matcher**; trong unit test có giá trị, hãy tạo SUT thật gọi `provider.quote(...)` rồi assert kết quả của SUT. Không cần viết test chỉ để khẳng định rằng Mockito trả lại chính giá trị vừa được khai báo.

### Không kết hợp cả hai nếu không có nhu cầu

Nếu trên **cùng mock và cùng phương thức** bạn khai báo cả `eq(original)` lẫn `same(original)`, lời gọi bằng chính `original` có thể khớp cả hai. Mockito ưu tiên stubbing khớp được khai báo sau cùng. Điều đó làm setup khó đoán, nhất là trong strict stubbing khi một stub bị che và không được sử dụng. Tốt hơn là quyết định trước **equality hay identity** là ranh giới kiểm thử, rồi chỉ khai báo điều kiện cần thiết.

## 6. Với nhiều tham số: không trộn matcher và literal

Mockito yêu cầu khi **một tham số của cùng lời gọi** sử dụng argument matcher, các tham số còn lại cũng phải sử dụng matcher. Quy tắc này áp dụng cho cả `when`, `verify` và họ `doReturn`/`doThrow`.

Giả sử interface:

```java
interface EventPublisher {
    void publish(String topic, PaymentRequest request);
}
```

Cách viết không hợp lệ:

```java
// SAI: tham số thứ nhất là literal, thứ hai là matcher.
// verify(publisher).publish("payments", same(request));
```

Cách viết hợp lệ:

```java
verify(publisher).publish(eq("payments"), same(request));
```

Hoặc nếu cả hai đều là giá trị cụ thể và class có `equals` phù hợp:

```java
verify(publisher).publish("payments", expectedRequest);
```

Mockito thường dùng equality để so sánh đối số thường được truyền trực tiếp tới `verify`/`when`. Vì vậy, `eq(expected)` không bắt buộc khi **tất cả** tham số đều là giá trị literal hoặc object, nhưng rất hữu ích để tuân thủ quy tắc khi một tham số khác đã dùng matcher.

Một số matcher hay đi cùng:

| Matcher | Mục đích | Ví dụ |
| --- | --- | --- |
| `eq(value)` | So sánh theo giá trị/equality. | `eq("payments")` |
| `same(reference)` | So sánh cùng tham chiếu. | `same(request)` |
| `any(PaymentRequest.class)` | Chấp nhận object thuộc kiểu được chỉ định (không `null` trong Mockito hiện đại). | `any(PaymentRequest.class)` |
| `isNull()` | Chỉ khớp `null`. | `isNull()` |
| `nullable(PaymentRequest.class)` | Chấp nhận object đúng kiểu hoặc `null`. | `nullable(PaymentRequest.class)` |
| `argThat(predicate)` | Điều kiện theo field, quy tắc miền nghiệp vụ. | `argThat(r -> r != null && ...)` |

`eq` và `same` là matcher của `org.mockito.ArgumentMatchers`. Các import tĩnh tương ứng là `import static org.mockito.ArgumentMatchers.eq;` và `import static org.mockito.ArgumentMatchers.same;`.

## 7. Các góc cạnh dễ bỏ sót: `null`, kiểu dữ liệu, equality contract

### `null`

Nếu muốn kiểm tra một phụ thuộc nhận tham số `null`, dùng `isNull()` để thể hiện ý định rõ ràng:

```java
verify(repository).find(isNull());
```

`eq(null)` cũng biểu diễn equality với `null`, nhưng `isNull()` dễ đọc hơn; `same(null)` cũng diễn đạt cùng tham chiếu `null` song hiếm khi là lựa chọn mô tả nghiệp vụ tốt. Đừng giả định `any(SomeType.class)` sẽ khớp `null` trong Mockito hiện đại; dùng `nullable(...)` khi thật sự muốn chấp nhận cả hai trường hợp.

### `String` và string pool

```java
String a = new String("ORD-17");
String b = new String("ORD-17");

assertEquals(a, b);
assertNotSame(a, b);
```

Không dùng `same("ORD-17")` để kiểm tra “mã đơn đúng”: Java có string pool, literal có thể chia sẻ tham chiếu một cách tình cờ, trong khi các chuỗi được tạo động có thể khác instance. `eq("ORD-17")` phản ánh ý định tốt hơn.

### `BigDecimal` và scale

```java
BigDecimal x = new BigDecimal("10.0");
BigDecimal y = new BigDecimal("10.00");

assertNotEquals(x, y);
assertEquals(0, x.compareTo(y));
```

`BigDecimal.equals` quan tâm cả giá trị và **scale**, vì vậy record chứa hai số này cũng có thể không bằng nhau theo `equals`. Với request thanh toán, hãy xác định rõ scale có phải một phần của hợp đồng không. Nếu nghiệp vụ chỉ cần bằng nhau về số học, có thể dùng `ArgumentCaptor` rồi `compareTo(...)` hoặc matcher tùy chỉnh:

```java
verify(gateway).charge(argThat(request ->
        request != null
        && "ORD-17".equals(request.orderId())
        && request.amount().compareTo(new BigDecimal("250.00")) == 0
));
```

Predicate kiểm tra từng field mà nghiệp vụ thực sự quan tâm, thay vì trông chờ `equals` mặc định. Tuy nhiên, đừng viết predicate dài đến mức sao chép cả logic nghiệp vụ của SUT.

### Đối tượng mutable và `equals`

Với một DTO mutable, `equals` có thể dựa trên những field được phép thay đổi. Nếu SUT thay đổi chính object sau khi gửi, kiểm chứng lại cùng reference có thể đọc trạng thái đã bị sửa thay vì dữ liệu tại thời điểm gửi. Khi cần quan sát *snapshot* của dữ liệu trong lời gọi, hãy cân nhắc:

- Dùng value object bất biến để chứa request.
- Dùng fake lưu bản sao bất biến tại thời điểm nhận.
- Kiểm tra qua một interface nhận dữ liệu bất biến thay vì truyền object mutable dùng chung.

`ArgumentCaptor` giữ tham chiếu tới đối số được ghi nhận, **không tự sao chép sâu object**. Vì vậy captor cũng không phải giải pháp snapshot tự động nếu đối tượng sau đó bị mutate.

### `equals` trên mảng và collection

`List.equals` so sánh nội dung theo thứ tự. Mảng Java dùng `Object.equals` nếu gọi trực tiếp `array.equals(other)`, trong khi Mockito có logic so sánh nội dung mảng khi dùng một số matcher như `eq`; `same(array)` vẫn chỉ kiểm tra cùng mảng. Với mảng, có thể dùng `aryEq(...)` để biểu đạt rõ ý định so sánh phần tử. Đừng suy luận rằng mọi kiểu dữ liệu dùng cùng một cơ chế equality; kiểm tra hợp đồng của kiểu và matcher đang chọn.

## 8. `ArgumentCaptor`, `argThat` hay `eq`/`same`?

Bốn cách phục vụ những mức chi tiết khác nhau:

| Cách | Nên dùng khi | Tránh khi |
| --- | --- | --- |
| `eq(expected)` | Có value object với `equals` đáng tin cậy và muốn kiểm tra toàn bộ nội dung theo hợp đồng. | Chỉ một vài field liên quan, hoặc `equals` bỏ qua field quan trọng. |
| `same(reference)` | Hợp đồng bắt buộc chuyển nguyên object, ví dụ identity token, handle hoặc instance mutable cụ thể. | Chỉ muốn dữ liệu có giá trị đúng. |
| `argThat(predicate)` | Có điều kiện ngắn theo một hoặc vài field, hoặc so sánh số học khác `equals`. | Predicate quá dài, khó hiểu, dễ ném lỗi với `null`. |
| `ArgumentCaptor` | Muốn lấy request thực tế để assert nhiều field bằng JUnit hoặc báo lỗi rõ ràng. | Chỉ cần kiểm tra một giá trị đơn giản và `eq` đủ rõ. |

`ArgumentCaptor` hữu ích cho verification sau khi SUT chạy:

```java
ArgumentCaptor<PaymentRequest> captor =
        ArgumentCaptor.forClass(PaymentRequest.class);

verify(gateway).charge(captor.capture());

PaymentRequest actual = captor.getValue();
assertEquals("ORD-17", actual.orderId());
assertEquals(new BigDecimal("250.00"), actual.amount());
```

Nếu cùng object reference là hợp đồng, có thể dùng `assertSame(original, captor.getValue())`. Nếu chỉ cần duy nhất điều kiện same, `verify(gateway).charge(same(original))` sẽ gọn hơn.

**Tránh capture trong stubbing khi không cần thiết.** Nếu SUT không gọi stub, test có thể khó chẩn đoán giá trị capture; thường dễ hiểu hơn nếu stub phản hồi bằng `when(...)`, gọi SUT rồi capture và assert ở giai đoạn verification.

## 9. Thứ tự viết test: dữ liệu và hiệu ứng quan trọng trước chi tiết triển khai

Một unit test tốt cần trả lời **“Hành vi có đúng?”**, không chỉ **“Mockito có ghi nhận một lời gọi?”**.

Với dịch vụ lập hóa đơn, hãy:

1. Dùng stub để cấp dữ liệu cho phụ thuộc như danh mục giá; nếu cần match request theo dữ liệu thì dùng `eq(...)` hoặc `argThat(...)`.
2. Gọi **SUT thật**.
3. Assert số tiền, kết quả hoặc trạng thái bằng JUnit.
4. Nếu SUT phải thực hiện thanh toán hoặc gửi thông báo, verify đúng **hiệu ứng nghiệp vụ** và đối số có ý nghĩa.
5. Chỉ kiểm tra cùng reference bằng `same(...)` khi **không sao chép object** là yêu cầu thật, không phải thói quen.

Ví dụ, nếu SUT chuyển từ tạo request thủ công sang dùng một factory trả record mới nhưng có cùng dữ liệu, test `eq` của cổng thanh toán vẫn pass. Test `same` buộc giữ một instance cụ thể sẽ fail dù không có hành vi nghiệp vụ sai — đó là dấu hiệu test đang quá phụ thuộc vào cách triển khai.

Ngược lại, nếu nghiệp vụ liên quan đến identity như chuyển tiếp một đối tượng session/transaction được quản lý bên ngoài, việc thay bằng một bản sao có field giống nhau vẫn có thể sai: khi ấy `same` mang giá trị thực sự.

## 10. Các lỗi phổ biến và cách nhận diện

**Lỗi 1 — Dùng `same` vì nghĩ nó “so sánh chính xác hơn”.**

```java
PaymentRequest expected = new PaymentRequest(
        "ORD-17", new BigDecimal("250.00"));

// Sai nếu SUT có quyền tạo PaymentRequest mới:
// verify(gateway).charge(same(expected));

// Nếu hợp đồng là dữ liệu thanh toán đúng:
verify(gateway).charge(eq(expected));
```

**Lỗi 2 — Dùng `eq` nhưng lớp không có value-based `equals`.**

Hai instance `new LegacyRequest("ORD-17")` khác nhau không khớp chỉ vì cùng field. Dùng captor/`argThat`, hoặc định nghĩa equality hợp lệ khi kiểu thực sự là value object.

**Lỗi 3 — Trộn literal và matcher.**

```java
// Sai:
// verify(publisher).publish("payments", same(original));

// Đúng:
verify(publisher).publish(eq("payments"), same(original));
```

**Lỗi 4 — Gọi matcher như một hàm so sánh thông thường.**

```java
// Sai ý nghĩa, không phải phép kiểm tra giá trị:
// boolean matches = eq(expected).equals(actual);

// Đúng với JUnit:
assertEquals(expected, actual);
```

Matcher phải nằm trong phương thức mock ở lúc stubbing/verification. Dùng matcher sai ngữ cảnh còn có thể để lại trạng thái matcher chưa được tiêu thụ và gây lỗi Mockito ở lời gọi sau.

**Lỗi 5 — Verify object nhưng không kiểm tra field quan trọng.**

Nếu `equals` của `PaymentRequest` chỉ dựa trên `orderId` và bỏ qua `amount`, `eq(expected)` có thể pass khi số tiền sai. Dùng captor để assert `amount`, hoặc sửa equality contract của value object.

**Lỗi 6 — Dùng `same` hoặc `verifyNoMoreInteractions` cho mọi lời gọi nội bộ.**

Test trở nên gắn với phương pháp xây dựng object hoặc trình tự helper. Chỉ kiểm chứng tương tác qua ranh giới mà nghiệp vụ yêu cầu; ưu tiên assertion trên kết quả.

## 11. Bảng quyết định nhanh

| Yêu cầu kiểm thử | Chọn |
| --- | --- |
| Phụ thuộc nhận một record mới có các field đúng như mong đợi | `eq(expectedRecord)` |
| Phụ thuộc phải nhận đúng object do caller truyền vào, không phải bản sao | `same(original)` |
| Muốn chứng minh dữ liệu trả về hoặc trạng thái đúng | `assertEquals` / assertion JUnit phù hợp |
| Muốn chứng minh hai biến chính là một object | `assertSame` trong JUnit |
| Chỉ quan tâm mã đơn, không quan tâm những field còn lại | `argThat(req -> ...)` hoặc captor |
| Cần assert nhiều field của request thực tế | `ArgumentCaptor` + assertion |
| Có matcher ở một tham số của phương thức nhiều tham số | Dùng matcher ở tất cả tham số, ví dụ `eq(...)` và `same(...)` |
| So sánh tiền theo giá trị số học, bỏ qua scale | `argThat` với `compareTo` hoặc capture rồi assert |
| SUT không nên gọi phụ thuộc | `verifyNoInteractions(...)` hoặc `verify(..., never())` nếu hợp đồng yêu cầu |
| SUT gọi phụ thuộc đúng một lần với dữ liệu đúng | `verify(mock).method(eq(expected))` (mặc định một lần) |

## 12. Tự kiểm tra kiến thức

**1. Hai `new PaymentRequest("A", 10.00)` có cùng dữ liệu. `eq` và `same` có giống nhau không?**  
Không. Nếu request triển khai `equals` theo giá trị (ví dụ `record`) thì `eq` khớp; `same` chỉ khớp khi là cùng instance.

**2. `eq` có tự so sánh mọi field của một class không override `equals` không?**  
Không. Với class thông thường kế thừa `Object.equals`, equality mặc định chỉ nhận cùng reference. Dùng value object hoặc matcher/captor theo field.

**3. Vì sao `same("ABC")` không phù hợp để kiểm tra mã SKU?**  
Vì string pool và cách tạo String có thể ảnh hưởng identity; yêu cầu là bằng dữ liệu, nên dùng `eq("ABC")` hoặc đối số String trực tiếp.

**4. `verify(publisher).publish("orders", same(request))` có hợp lệ không?**  
Không. Trong một lời gọi Mockito, nếu một tham số dùng matcher thì các tham số còn lại cũng phải dùng matcher. Viết `publish(eq("orders"), same(request))`.

**5. Khi nào `assertSame(original, captor.getValue())` tốt hơn `verify(mock).send(same(original))`?**  
Khi ngoài identity còn muốn assert thêm nhiều thuộc tính của đối số hoặc cần thông báo assertion cụ thể. Nếu chỉ kiểm tra identity thì `same` đủ.

**6. `BigDecimal("10.0")` và `BigDecimal("10.00")` bằng nhau theo số học. Chúng có khớp matcher `eq` theo equality hay không?**  
Không khớp theo `BigDecimal.equals` vì scale khác nhau. Khi nghiệp vụ chỉ quan tâm giá trị số học, dùng `compareTo(...) == 0` qua `argThat`/captor.

**7. Khi refactor SUT tạo một DTO mới nhưng dữ liệu không đổi, test verify nào ít bị vỡ hơn?**  
`eq(expectedDto)`, nếu DTO có equality đúng hợp đồng. `same(expectedDto)` chỉ hợp lý khi bắt buộc giữ identity.

**Ghi nhớ:** `eq` hỏi **“đối số có bằng giá trị theo equality contract không?”**, còn `same` hỏi **“đó có phải chính object này không?”**. Dùng `eq` cho dữ liệu và value object, `same` cho hợp đồng yêu cầu identity, `argThat`/`ArgumentCaptor` khi cần kiểm tra field cụ thể. Hãy chọn matcher theo yêu cầu nghiệp vụ thay vì chi tiết triển khai, để stubbing và verification vừa rõ nghĩa vừa bền vững khi refactor.
