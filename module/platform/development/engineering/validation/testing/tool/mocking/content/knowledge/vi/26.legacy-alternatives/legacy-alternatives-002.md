# jMock: đối sánh, số lần gọi và chuỗi tương tác

> **Công cụ khác và mã cũ — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Trong dự án Java đã tồn tại lâu năm, unit test có thể dùng **jMock** thay vì Mockito. Hai thư viện đều giúp cô lập phụ thuộc bằng test double, nhưng cách diễn đạt kỳ vọng khác nhau: jMock mô tả **những invocation được chấp nhận hoặc bắt buộc**, số lần được phép, dữ liệu đối số và thứ tự giữa các invocation thông qua `Mockery` cùng `Expectations`. Bài học này tập trung vào ba năng lực cốt lõi: **đối sánh tham số**, **ràng buộc số lần gọi** và **kiểm tra chuỗi tương tác**. Đồng thời, bài chỉ ra khi nào nên dùng mock, stub hoặc fake, và cách chuyển cách nghĩ từ jMock sang Mockito mà không tạo test dễ vỡ khi refactor.

## 1. Tại sao cần hiểu jMock trong một module thực hành Mockito?

Một codebase Java có thể chứa những kiểu test khác nhau:

- Test viết mới bằng JUnit Jupiter và `Mockito.mock(...)`, `when(...)`, `verify(...)`.
- Test legacy dùng **jMock 2**, với `Mockery`, `Expectations` và `assertIsSatisfied()`.
- Một số test khác dùng EasyMock hoặc fake viết tay.
- Lớp sản phẩm vẫn dùng cùng những interface như `InventoryPort`, `PaymentPort`, `AuditPort`.

Để làm việc an toàn trong codebase cũ, người học cần hiểu **test đang chứng minh hợp đồng gì**, không chỉ nhận diện tên hàm. jMock thường diễn đạt khá chặt **giao thức cộng tác** giữa SUT và các dependency: method nào được gọi, gọi bao nhiêu lần, với tham số nào, ở bước nào. Đây là lợi thế khi thứ tự và tính đúng đắn của hiệu ứng bên ngoài thật sự quan trọng; nhưng cũng là nguồn test giòn nếu mọi lời gọi nội bộ đều bị khóa.

### Khái niệm xuyên suốt

| Thuật ngữ | Trong bài này |
| --- | --- |
| **SUT — System Under Test** | Lớp nghiệp vụ **thật** mà test gọi, ví dụ `CheckoutService`. |
| **Mock** | Đối tượng do jMock tạo để ghi nhận và đối chiếu những invocation theo kỳ vọng. |
| **Stubbing** | Chuẩn bị phản hồi, ví dụ `will(returnValue(...))` hoặc `will(throwException(...))`. |
| **Matcher** | Quy tắc chấp nhận đối số, ví dụ so sánh giá trị hoặc chuỗi có prefix. |
| **Cardinality** | Quy định số lần lời gọi được phép/bắt buộc, ví dụ `oneOf`, `exactly(2)`, `allowing`. |
| **Sequence** | Ràng buộc thứ tự giữa các expectation, có thể qua nhiều mock trong cùng `Mockery`. |
| **State machine** | Ràng buộc invocation dựa trên trạng thái bằng `States`, `when(...)` và `then(...)`. |
| **Fake** | Implementation đơn giản có state, hữu ích nếu kết quả cuối quan trọng hơn từng invocation. |

**Mục tiêu chính:** chạy **SUT thật**, kiểm tra giá trị trả về bằng JUnit, và chỉ dùng jMock để mô tả những ràng buộc của dependency thực sự thuộc hợp đồng.

## 2. Mô hình tư duy jMock: expectation trước, hành vi sau

Một test jMock thường có cấu trúc:

```java
Mockery context = new Mockery();
PriceCatalog catalog = context.mock(PriceCatalog.class);

context.checking(new Expectations() {{
    oneOf(catalog).priceOf("BOOK");
    will(returnValue(new BigDecimal("125.00")));
}});

// Act: service thật đã được inject catalog.
BigDecimal result = sut.calculate("BOOK");

assertEquals(new BigDecimal("125.00"), result);
context.assertIsSatisfied();
```

Đây là ví dụ **cấu trúc**, chưa phải file test hoàn chỉnh: kiểu `PriceCatalog` và `sut` được định nghĩa trong ứng dụng giả định. Phần 9 có test Java 17 + JUnit 5 tự chứa.

Các bước:

1. **Tạo `Mockery`**: môi trường quản lý các mock và kỳ vọng liên quan.
2. **Tạo mock từ context**: `context.mock(Interface.class)` trả một test double.
3. **Khai báo kỳ vọng**: `context.checking(new Expectations() {{ ... }})` ghi quy tắc invocation.
4. **Gọi SUT thật**: SUT gọi mock theo đường thực thi bình thường của Java.
5. **Assert kết quả nghiệp vụ**: kiểm tra dữ liệu hoặc ngoại lệ của SUT.
6. **`context.assertIsSatisfied()`**: xác nhận các kỳ vọng bắt buộc đã được đáp ứng.

### Sơ đồ thời gian

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant M as Mockery
    participant S as SUT thật
    participant P as PriceCatalog mock
    T->>M: mock(PriceCatalog.class)
    T->>M: checking(new Expectations {...})
    Note over M,P: Ghi matcher, số lần, Action, Sequence
    T->>S: calculate("BOOK")
    S->>P: priceOf("BOOK")
    P-->>S: 125.00 theo returnValue
    S-->>T: kết quả tính toán
    T->>T: assertEquals / assertAll
    T->>M: assertIsSatisfied()
    M-->>T: PASS hoặc thiếu kỳ vọng
```

### Khác biệt nền tảng với EasyMock

jMock **không có bước `replay(mock)` riêng** như EasyMock. Kỳ vọng được thiết lập khi gọi `context.checking(...)`; sau đó lời gọi tới mock được xử lý theo các expectation hiện có. Đừng copy cú pháp `replay/verify` của EasyMock rồi tưởng nó thuộc jMock.

### Khác biệt nền tảng với Mockito

Mockito thường viết:

```java
when(catalog.priceOf("BOOK"))
        .thenReturn(new BigDecimal("125.00"));

BigDecimal result = sut.calculate("BOOK");

assertEquals(new BigDecimal("125.00"), result);
verify(catalog).priceOf("BOOK");
```

Với jMock, chính `oneOf(catalog).priceOf("BOOK")` đã tuyên bố rằng invocation là **bắt buộc một lần** và `assertIsSatisfied()` kiểm tra điều đó. Với Mockito, stubbing và việc `verify` một invocation là hai ý định tách biệt.

## 3. `Mockery` và `Expectations` là hai thành phần gì?

### `Mockery`

`Mockery` lưu các mock, expectation, sequence và trạng thái được test khai báo:

```java
import org.jmock.Mockery;

Mockery context = new Mockery();
InventoryPort inventory =
        context.mock(InventoryPort.class);
PaymentPort payment =
        context.mock(PaymentPort.class);
```

Trong thiết lập thông thường, jMock 2 tạo mock cho **interface** thuận tiện nhất. Đối với concrete class, final class hoặc behavior có constructor nặng, khả năng tạo mock phụ thuộc cơ chế mock object/imposteriser và phiên bản jMock/JVM. Không nên cố mock class hạ tầng phức tạp chỉ vì class đó đang tồn tại; ưu tiên **interface/adapter nhỏ** do SUT nhận qua constructor.

### `Expectations`

`Expectations` là DSL ghi các ràng buộc:

```java
import org.jmock.Expectations;

context.checking(new Expectations() {{
    oneOf(inventory).reserve("ORD-11", "BOOK", 2);
    will(returnValue(true));

    oneOf(payment).charge(
            "ORD-11", new BigDecimal("250.00"));
    will(returnValue("PAY-11"));
}});
```

**Vì sao có `{{ ... }}`?** Đây là một anonymous subclass của `Expectations` với **instance initializer**, thường gọi là *double-brace initialization*. Nó cho phép dùng trực tiếp các method DSL như `oneOf` và `will` trong block.

Vì là anonymous inner class của Java, biến local được tham chiếu bên trong phải là **final hoặc effectively final**. Trong ví dụ đầy đủ, các collaborator là field của lớp test để cú pháp dễ đọc. Không nên dùng double-brace initializer tùy tiện trong code sản phẩm; ở đây nó là phong cách DSL do jMock xây dựng.

### Một mock, một tên có ý nghĩa

Nếu có hai mock cùng interface:

```java
Gateway primary = context.mock(
        Gateway.class, "primary-gateway");

Gateway backup = context.mock(
        Gateway.class, "backup-gateway");
```

Đặt tên giúp đọc thông báo khi expectation bị vi phạm. Tên mock chỉ dùng cho chẩn đoán; không thay đổi dependency injection, định tuyến request hoặc thứ tự ưu tiên của gateway.

### Scope của `Mockery`

Nên dùng **một context mới cho mỗi test**, không chia sẻ mutable expectations qua test:

```java
@BeforeEach
void setUp() {
    context = new Mockery();
    inventory = context.mock(InventoryPort.class);
    payment = context.mock(PaymentPort.class);
}
```

Đừng tạo context `static` dùng chung trong cả suite. Điều đó khiến các kỳ vọng và trạng thái từ test trước có thể ảnh hưởng test sau, nhất là khi chạy song song.

## 4. Cardinality: số lần gọi là một phần hợp đồng

Mỗi expectation mô tả **method/đối số** và **mức số lần được phép hoặc bắt buộc**. jMock cung cấp các lựa chọn phổ biến:

| jMock DSL | Ý nghĩa | Ví dụ nên dùng |
| --- | --- | --- |
| `oneOf(mock).method(...)` | Chính xác một invocation khớp. | Một lần charge với payment ID/order đúng. |
| `exactly(2).of(mock).method(...)` | Chính xác hai invocation. | Chính sách thử hai lần có định nghĩa rõ. |
| `atLeast(1).of(mock).method(...)` | Ít nhất một lần. | Một event bắt buộc có thể lặp hợp lệ. |
| `atMost(2).of(mock).method(...)` | Tối đa hai lần, có thể không gọi. | Giới hạn retry, nhưng không bắt buộc gọi. |
| `between(1, 3).of(mock).method(...)` | Từ một đến ba lần. | Có gọi nhưng giới hạn số attempt. |
| `allowing(mock).method(...)` | Cho phép invocation khớp từ 0 đến nhiều lần. | Stub dữ liệu đọc, không khóa số lần truy vấn. |
| `never(mock).method(...)` | Không cho phép invocation khớp. | Cấm gửi biên nhận thành công ở nhánh lỗi. |
| `ignoring(mock)` | Chấp nhận mọi lời gọi đến một mock, thường với default action. | Phụ thuộc phụ trợ thật sự không cần quan sát. |

Những DSL trên có thể thay đổi mức chặt của test đáng kể. Hãy chọn dựa trên **hợp đồng thực tế**, không theo cảm giác “nhiều assertion là tốt”.

### `oneOf` và `exactly(1)`

```java
context.checking(new Expectations() {{
    oneOf(payment).refund("PAY-11");
}});
```

Tương đương về số lần bắt buộc với:

```java
context.checking(new Expectations() {{
    exactly(1).of(payment).refund("PAY-11");
}});
```

Nếu method được gọi **không lần nào**, `context.assertIsSatisfied()` báo kỳ vọng chưa được thỏa mãn. Nếu được gọi **quá số lần cho phép**, jMock thường báo invocation không mong đợi khi nó xảy ra.

### `atMost(2)` không bắt buộc gọi

Một bẫy đọc DSL:

```java
atMost(2).of(retryPort).retry("REQ-1");
```

Nếu không có lời gọi `retry(...)`, expectation vẫn có thể được đáp ứng vì **0 ≤ 2**. Nếu nghiệp vụ yêu cầu phải thử ít nhất một lần, sử dụng `between(1, 2)` hoặc `atLeast(1)` theo chính sách.

### `atLeast(1)` không giới hạn số lần tối đa

Nếu dependency có side effect đắt tiền như charge/refund, `atLeast(1)` có thể vô tình cho phép gọi hai hoặc ba lần. Với **thu tiền**, mặc định nên xác định chính sách retry/idempotency thật; trong unit test đơn giản, `oneOf` hoặc một ràng buộc chính xác phù hợp thường an toàn hơn.

### `allowing` không chứng minh method được gọi

```java
allowing(catalog).unitPrice("BOOK");
will(returnValue(new BigDecimal("125.00")));
```

Kỳ vọng này cho phép SUT gọi catalog 0, 1 hoặc nhiều lần. Nếu SUT hoàn toàn bỏ qua catalog mà vẫn trả kết quả bằng một hằng số, `assertIsSatisfied()` **không bắt lỗi thiếu invocation catalog**. Vì vậy test phải **assert đầu ra nghiệp vụ** dựa trên dữ liệu được stub, và dùng `oneOf` nếu yêu cầu thật sự là “bắt buộc gọi catalog”.

### `never` khác “không khai báo”

Với mock thông thường của jMock, một invocation không khớp bất kỳ expectation cho phép nào có thể thất bại ngay. Vì vậy trong nhánh lỗi, **không khai báo** expectation cho payment có thể đủ để cấm charge.

```java
context.checking(new Expectations() {{
    oneOf(inventory).reserve("ORD-11", "BOOK", 2);
    will(returnValue(false));
    // Không có expectation cho payment.
}});
```

`never(payment).charge(...)` làm ý định cấm method rõ hơn khi mock có những expectation permissive khác. Tuy nhiên, đừng thêm `never` chồng lên một `allowing` quá rộng trên cùng invocation khi chưa hiểu cách jMock chọn expectation; hãy giảm overlap để hợp đồng dễ phân tích.

## 5. Cardinality và mức độ giòn khi refactor

Giả sử một `PricingService` lấy giá hai lần để tính hai sản phẩm. Ban đầu test ghi:

```java
exactly(2).of(catalog).unitPrice("BOOK");
will(returnValue(new BigDecimal("125.00")));
```

Sau refactor, SUT gom hai lần tra thành một query rồi reuse kết quả, tổng tiền vẫn đúng. Test trên thất bại vì **số lần đọc** thay đổi.

Cần đặt câu hỏi:

1. **Số lần đọc giá có thuộc hợp đồng không?** Nếu không, dùng `allowing` hoặc một fake catalog và assert tổng tiền.
2. **Có rủi ro rate limit hoặc tính phí cho mỗi request không?** Nếu có, một giới hạn số lần gọi có thể thật sự cần.
3. **Lời gọi gây hiệu ứng tài chính không?** Charge không nên tự động được phép lặp chỉ để test qua.
4. **Có đang dùng `exactly(2)` để ghi lại implementation hiện tại thay vì yêu cầu nghiệp vụ không?** Nếu có, test dễ gãy vô ích.

### Ma trận gợi ý

| Kiểu collaborator | Mức chặt thường phù hợp | Lý do |
| --- | --- | --- |
| Catalog đọc dữ liệu bất biến trong một request | `allowing` + assertion đầu ra, hoặc fake. | Số lần đọc không nhất thiết quan trọng. |
| Gateway thu tiền | `oneOf` hoặc số lần đúng theo giao thức retry. | Hiệu ứng ngoài quan trọng. |
| Cổng phát event thành công | `oneOf` nếu exactly-once trong phạm vi orchestration là yêu cầu. | Không bỏ sót hoặc phát trùng trong một lượt gọi. |
| Logger/debug telemetry | Có thể bỏ qua hoặc dùng fake/log capture nếu thật sự cần. | Không nên khóa chi tiết log. |
| API có giới hạn retry | `between(1, max)` hoặc số lần cụ thể. | Chính sách giới hạn được nêu rõ. |
| Cổng gửi thông báo không được dùng trong nhánh lỗi | Không có expectation hoặc `never`. | Tránh tác dụng phụ sai. |

**Lưu ý:** `oneOf(payment).charge(...)` trong một lần chạy SUT không chứng minh exactly-once trong một hệ thống phân tán. Nếu giao dịch có thể retry sau timeout, cần idempotency key, trạng thái bền vững và test integration phù hợp.

## 6. Đối sánh đối số: literal, `equal` và Hamcrest matcher

jMock dùng **Hamcrest matcher** để mô tả điều kiện chấp nhận đối số.

Giả sử:

```java
interface CatalogPort {
    BigDecimal priceOf(String sku);
}

interface AuditPort {
    void event(String type, String orderId);
}
```

Có thể ghi kỳ vọng với literal:

```java
context.checking(new Expectations() {{
    oneOf(catalog).priceOf("BOOK");
    will(returnValue(new BigDecimal("125.00")));
}});
```

Hoặc tường minh với matcher:

```java
context.checking(new Expectations() {{
    oneOf(catalog).priceOf(with(equal("BOOK")));
    will(returnValue(new BigDecimal("125.00")));
}});
```

Trong `Expectations`, DSL `with(...)` nhận một matcher và trả placeholder đúng kiểu để jMock ghi ràng buộc. `equal(...)` biểu diễn so sánh theo giá trị.

### Các matcher thường hữu ích

| Matcher | Cách hiểu | Khi dùng |
| --- | --- | --- |
| Literal `"BOOK"` | Khớp chính xác giá trị kỳ vọng. | SKU hoặc mã lệnh phải đúng. |
| `with(equal("BOOK"))` | So sánh theo equality. | Muốn thống nhất cú pháp với matcher khác. |
| `with(any(String.class))` | Chấp nhận một đối số thuộc kiểu chỉ định. | Chỉ loại dữ liệu quan trọng; nội dung do hệ khác quyết định. |
| `with(org.hamcrest.Matchers.startsWith("ORD-"))` | Chuỗi bắt đầu bằng prefix. | ID sinh ra có dạng prefix nhưng không biết phần sau. |
| `with(org.hamcrest.Matchers.notNullValue())` | Không được `null`. | Hợp đồng cần object hiện diện. |
| `with(org.hamcrest.Matchers.equalTo(expected))` | Equality qua Hamcrest. | DTO `record`/value object có `equals` phù hợp. |
| Matcher tùy chỉnh Hamcrest | Kiểm tra bất biến nhiều field. | Không có một expected object đơn giản. |

**Không dùng matcher quá rộng chỉ vì gặp lỗi mismatch.** Nếu payment phải charge đúng `orderId`, `with(any(String.class))` có thể che bug SUT gửi nhầm đơn.

### Ví dụ matcher kết hợp

```java
import static org.hamcrest.Matchers.startsWith;

context.checking(new Expectations() {{
    oneOf(audit).event(
            with(equal("PAYMENT_CAPTURED")),
            with(startsWith("ORD-")));
}});
```

Đoạn này cho phép các `orderId` bắt đầu bằng `ORD-`, nhưng vẫn yêu cầu event type chính xác. Phải kết hợp với assertion kết quả nếu chính orderId của SUT cần được giữ nhất quán đến các cổng khác.

### Matcher Hamcrest khác Mockito matcher

Trong Mockito:

```java
verify(audit).event(
        eq("PAYMENT_CAPTURED"),
        startsWith("ORD-"));
```

Trong jMock:

```java
context.checking(new Expectations() {{
    oneOf(audit).event(
            with(equal("PAYMENT_CAPTURED")),
            with(org.hamcrest.Matchers.startsWith("ORD-")));
}});
```

Tên `startsWith` có thể trùng giữa `org.mockito.ArgumentMatchers` và `org.hamcrest.Matchers`. **Không dùng static import lẫn lộn** trong cùng class khi đang minh họa cả hai thư viện. jMock cần matcher Hamcrest được đưa qua `with(...)`; Mockito matcher có API và cơ chế ghi nhận riêng.

## 7. Đối sánh số tiền: `BigDecimal.equals` và `compareTo`

Đây là bẫy phổ biến khi kiểm tra request thanh toán:

```java
new BigDecimal("250.0")
        .equals(new BigDecimal("250.00")); // false
```

Hai object có giá trị số học giống nhau nhưng scale khác nhau. Nếu SUT trả `250.0` mà expectation đòi `250.00` theo equality, test có thể thất bại.

### Khi scale thuộc hợp đồng

Nếu cổng thanh toán bắt buộc amount có scale đúng hai chữ số thập phân, dùng expected value cụ thể:

```java
oneOf(payments).charge(new ChargeRequest(
        "ORD-11", new BigDecimal("250.00"), "VND"));
will(returnValue("PAY-11"));
```

Một `record ChargeRequest` dùng `BigDecimal.equals`, nên sẽ kiểm tra cả scale.

### Khi chỉ cần bằng nhau về số học

Có thể dùng Hamcrest matcher tùy chỉnh so `compareTo(...) == 0`, hoặc chuẩn hóa dữ liệu trước khi xây expected object:

```java
BigDecimal expectedAmount =
        new BigDecimal("250.00");

boolean sameNumericValue =
        actualAmount.compareTo(expectedAmount) == 0;
```

Đây là lựa chọn **theo hợp đồng**, không phải mẹo để test xanh. Nếu scale quan trọng với API tài chính, đừng nới matcher đến mức bỏ qua lỗi định dạng thực.

## 8. Matcher tùy chỉnh cho DTO phức tạp

Khi SUT tự tạo một command có nhiều field, có thể dùng `Hamcrest TypeSafeDiagnosingMatcher` để kiểm tra mà không phải bind vào identity của object.

Ví dụ kiểu dữ liệu:

```java
record ChargeRequest(
        String orderId,
        BigDecimal amount,
        String currency) { }
```

Matcher kiểm tra tổng tiền theo giá trị và currency cố định:

```java
import org.hamcrest.Description;
import org.hamcrest.TypeSafeDiagnosingMatcher;

final class ValidChargeMatcher
        extends TypeSafeDiagnosingMatcher<ChargeRequest> {

    @Override
    public void describeTo(Description description) {
        description.appendText(
                "charge request for ORD-11, amount 250, currency VND");
    }

    @Override
    protected boolean matchesSafely(
            ChargeRequest request,
            Description mismatchDescription) {

        boolean accepted = "ORD-11".equals(request.orderId())
                && request.amount() != null
                && request.amount().compareTo(
                        new BigDecimal("250.00")) == 0
                && "VND".equals(request.currency());

        if (!accepted) {
            mismatchDescription.appendText(
                    "was ").appendValue(request);
        }
        return accepted;
    }
}
```

Sử dụng trong jMock:

```java
context.checking(new Expectations() {{
    oneOf(payments).charge(
            with(new ValidChargeMatcher()));
    will(returnValue("PAY-11"));
}});
```

Các đoạn trên là **ví dụ bổ sung**; phần 9 dùng exact `ChargeRequest` trong test chính để code ngắn và dễ chạy. Matcher tùy chỉnh hữu ích khi cần so số học, kiểm tra format hoặc tập hợp bất biến. Nó không nên tự ghi vào list hay thay đổi state làm việc trong `matchesSafely`, bởi matcher có thể được framework gọi nhiều lần để kiểm tra hoặc mô tả mismatch.

### Đừng xem matcher là `ArgumentCaptor`

Mockito `ArgumentCaptor` được dùng thường xuyên sau `verify` để **lấy đối số thực** rồi assert nhiều field. jMock chủ yếu phát biểu **ràng buộc đối số trong expectation**.

Nếu chỉ cần xác nhận request có nội dung chính xác, `with(equal(expected))` hoặc matcher có chẩn đoán rõ thường đủ. Nếu thật sự cần giữ lại một đối số được sinh động để đối chiếu với nhiều output, có thể thiết kế một fake/spy port riêng hoặc một action ghi nhận dữ liệu có kiểm soát. Đừng tạo matcher có side effect khó đoán chỉ để giả lập capture.

## 9. Ví dụ hoàn chỉnh: Java 17 + JUnit Jupiter + jMock 2

Ví dụ này dùng một lớp test Java 17+ độc lập; cần có **JUnit Jupiter**, **jMock 2** và Hamcrest tương thích trên test classpath. Không bắt buộc JUnit 4 runner hoặc MockitoExtension.

### Yêu cầu nghiệp vụ

Một `CheckoutService` thực hiện:

1. Validation request trước mọi hiệu ứng.
2. Tra giá từ catalog.
3. Nếu giá không hợp lệ, báo lỗi và **không charge**.
4. Tính tổng tiền từ số lượng và đơn giá.
5. Gửi `ChargeRequest` tới payment gateway.
6. Nếu gateway từ chối, báo lỗi và **không gửi email thành công**.
7. Nếu charge thành công, gửi biên nhận và trả `Receipt`.

Test sử dụng jMock để khai báo kỳ vọng trên **các cổng**; `CheckoutService` là object thật. `Sequence` có mặt **chỉ ở test có hợp đồng thứ tự**.

```java
import static org.junit.jupiter.api.Assertions.*;

import java.math.BigDecimal;
import java.math.RoundingMode;

import org.jmock.Expectations;
import org.jmock.Mockery;
import org.jmock.Sequence;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CheckoutServiceJMockTest {

    interface CatalogPort {
        BigDecimal unitPrice(String sku);
    }

    interface PaymentPort {
        String charge(ChargeRequest request);
    }

    interface NotificationPort {
        void sendReceipt(
                String email, String orderId, String paymentId);
    }

    record CheckoutRequest(
            String orderId,
            String sku,
            int quantity,
            String email) { }

    record ChargeRequest(
            String orderId,
            BigDecimal amount,
            String currency) { }

    record Receipt(
            String orderId,
            BigDecimal total,
            String paymentId) { }

    static final class PaymentDeclinedException
            extends RuntimeException {
        PaymentDeclinedException(String message) {
            super(message);
        }
    }

    static final class CheckoutService {
        private final CatalogPort catalog;
        private final PaymentPort payments;
        private final NotificationPort notifications;

        CheckoutService(
                CatalogPort catalog,
                PaymentPort payments,
                NotificationPort notifications) {
            this.catalog = catalog;
            this.payments = payments;
            this.notifications = notifications;
        }

        Receipt checkout(CheckoutRequest request) {
            if (request == null
                    || request.orderId() == null
                    || request.orderId().isBlank()
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0
                    || request.email() == null
                    || request.email().isBlank()) {
                throw new IllegalArgumentException(
                        "invalid checkout");
            }

            BigDecimal unitPrice =
                    catalog.unitPrice(request.sku());

            if (unitPrice == null || unitPrice.signum() < 0) {
                throw new IllegalStateException(
                        "invalid catalog price");
            }

            BigDecimal total = unitPrice.multiply(
                    BigDecimal.valueOf(request.quantity()))
                    .setScale(2, RoundingMode.HALF_UP);

            ChargeRequest charge = new ChargeRequest(
                    request.orderId(), total, "VND");

            String paymentId = payments.charge(charge);
            if (paymentId == null || paymentId.isBlank()) {
                throw new IllegalStateException(
                        "missing payment reference");
            }

            notifications.sendReceipt(
                    request.email(),
                    request.orderId(),
                    paymentId);

            return new Receipt(
                    request.orderId(), total, paymentId);
        }
    }

    private Mockery context;
    private CatalogPort catalog;
    private PaymentPort payments;
    private NotificationPort notifications;
    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        context = new Mockery();

        catalog = context.mock(CatalogPort.class, "catalog");
        payments = context.mock(PaymentPort.class, "payments");
        notifications = context.mock(
                NotificationPort.class, "notifications");

        sut = new CheckoutService(
                catalog, payments, notifications);
    }

    static CheckoutRequest validRequest() {
        return new CheckoutRequest(
                "ORD-11", "BOOK", 2,
                "buyer@example.test");
    }

    static ChargeRequest expectedCharge() {
        return new ChargeRequest(
                "ORD-11",
                new BigDecimal("250.00"),
                "VND");
    }

    @Test
    void thanh_cong_bat_buoc_charge_va_gửi_bien_nhan_dung_thu_tu() {
        // Tất cả expectation trong sequence này được kiểm tra
        // theo thứ tự đã ghi, qua nhiều mock của cùng context.
        Sequence flow = context.sequence("checkout-flow");

        context.checking(new Expectations() {{
            oneOf(catalog).unitPrice("BOOK");
            will(returnValue(new BigDecimal("125.00")));
            inSequence(flow);

            oneOf(payments).charge(expectedCharge());
            will(returnValue("PAY-11"));
            inSequence(flow);

            oneOf(notifications).sendReceipt(
                    "buyer@example.test", "ORD-11", "PAY-11");
            inSequence(flow);
        }});

        // ACT: chạy code nghiệp vụ thật.
        Receipt actual = sut.checkout(validRequest());

        // ASSERT: kiểm tra đầu ra độc lập với interaction.
        assertAll("receipt",
                () -> assertEquals(
                        "ORD-11", actual.orderId()),
                () -> assertEquals(
                        new BigDecimal("250.00"), actual.total()),
                () -> assertEquals(
                        "PAY-11", actual.paymentId())
        );

        // jMock kiểm tra các expectation bắt buộc đã xảy ra.
        context.assertIsSatisfied();
    }

    @Test
    void dau_vao_sai_khong_duoc_goi_cong_ngoai() {
        // Không khai báo expectation nào; mọi invocation
        // tới các mock này đều không được mong đợi.
        CheckoutRequest invalid = new CheckoutRequest(
                "ORD-11", "BOOK", 0,
                "buyer@example.test");

        IllegalArgumentException error =
                assertThrowsExactly(
                        IllegalArgumentException.class,
                        () -> sut.checkout(invalid));

        assertEquals("invalid checkout", error.getMessage());
        context.assertIsSatisfied();
    }

    @Test
    void gia_khong_hop_le_dung_truoc_thanh_toan() {
        context.checking(new Expectations() {{
            oneOf(catalog).unitPrice("BOOK");
            will(returnValue(null));
        }});

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validRequest()));

        assertEquals(
                "invalid catalog price", error.getMessage());

        // Không expectation nào cho payments/notifications:
        // SUT không được gọi chúng trong nhánh này.
        context.assertIsSatisfied();
    }

    @Test
    void payment_tu_choi_thi_khong_duoc_gui_receipt() {
        PaymentDeclinedException declined =
                new PaymentDeclinedException("card declined");

        context.checking(new Expectations() {{
            oneOf(catalog).unitPrice("BOOK");
            will(returnValue(new BigDecimal("125.00")));

            oneOf(payments).charge(expectedCharge());
            will(throwException(declined));

            // Không cho phép gửi receipt ở nhánh lỗi.
            never(notifications).sendReceipt(
                    "buyer@example.test", "ORD-11", "PAY-11");
        }});

        PaymentDeclinedException actual = assertThrows(
                PaymentDeclinedException.class,
                () -> sut.checkout(validRequest()));

        assertSame(declined, actual);
        context.assertIsSatisfied();
    }

    @Test
    void price_lay_nhieu_lan_duoc_phep_nhung_charge_chi_mot() {
        // Cho phép 0..n lượt tra giá: dùng khi số lần tra
        // không phải một phần hợp đồng.
        context.checking(new Expectations() {{
            allowing(catalog).unitPrice("BOOK");
            will(returnValue(new BigDecimal("125.00")));

            oneOf(payments).charge(expectedCharge());
            will(returnValue("PAY-11"));

            oneOf(notifications).sendReceipt(
                    "buyer@example.test", "ORD-11", "PAY-11");
        }});

        Receipt result = sut.checkout(validRequest());

        assertEquals(
                new BigDecimal("250.00"), result.total());

        // OneOf vẫn buộc các hiệu ứng quan trọng xảy ra.
        context.assertIsSatisfied();
    }

    @Test
    void payment_khong_tra_id_phai_dung_truoc_email() {
        context.checking(new Expectations() {{
            oneOf(catalog).unitPrice("BOOK");
            will(returnValue(new BigDecimal("125.00")));

            oneOf(payments).charge(expectedCharge());
            will(returnValue(""));
        }});

        IllegalStateException failure = assertThrows(
                IllegalStateException.class,
                () -> sut.checkout(validRequest()));

        assertEquals(
                "missing payment reference",
                failure.getMessage());

        context.assertIsSatisfied();
    }
}
```

### Đọc từng test theo hợp đồng

| Kịch bản | Kỳ vọng bắt buộc | Điều không được phép | Assertion công khai |
| --- | --- | --- | --- |
| Thành công | Tra giá, charge, gửi email; tất cả theo `Sequence`. | Không có lời gọi ngoài kỳ vọng. | Receipt đúng ID, tiền, payment ID. |
| Validation sai | Không có kỳ vọng. | Mọi tương tác dependency. | Đúng `IllegalArgumentException`. |
| Giá null | Một lần tra giá. | Payment và notification. | `IllegalStateException` với message có ý nghĩa. |
| Gateway từ chối | Tra giá rồi thử charge. | Gửi receipt. | Exception đúng loại và chính instance đã stub. |
| Số lần đọc giá không quan trọng | `allowing` đọc catalog; charge/email bắt buộc. | Charge/email sai đối số hoặc thừa. | Tổng tiền đúng. |
| Payment ID rỗng | Tra giá và charge đúng request. | Gửi email. | Lỗi thiếu payment reference. |

**Đây là unit test về logic nghiệp vụ**, không phải test thử xem `returnValue` có trả đúng dữ liệu. SUT thực sự nhân số lượng với giá, tạo `ChargeRequest`, xử lý giá và payment ID không hợp lệ, phát email ở nhánh thành công.

### Tại sao không mock chính `CheckoutService`?

Nếu `CheckoutService` là mock rồi được lập expectation cho `checkout(...)`, các quy tắc validation, tính tổng tiền và dừng trước email sẽ **không chạy**. Hãy mock **cổng phụ thuộc**, inject vào SUT thật rồi assert output.

### Vì sao `context.assertIsSatisfied()` không thay JUnit assertion?

Nó đảm bảo các kỳ vọng tương tác đã được đáp ứng. Nhưng nếu SUT trả `Receipt` với tổng tiền sai trong khi vẫn gọi payment với request đúng, jMock có thể không tự phát hiện sai sót ở object trả về. Test cần `assertAll(...)` hoặc assertion cụ thể.

## 10. `Sequence`: diễn đạt thứ tự giao thức qua nhiều mock

Một đặc điểm mạnh của jMock là có thể xây **sequence** và đặt các expectation từ **nhiều collaborator** vào cùng sequence:

```java
Sequence sequence = context.sequence("payment-before-notice");

context.checking(new Expectations() {{
    oneOf(payments).charge(expectedCharge());
    will(returnValue("PAY-11"));
    inSequence(sequence);

    oneOf(notifications).sendReceipt(
            "buyer@example.test", "ORD-11", "PAY-11");
    inSequence(sequence);
}});
```

Nếu SUT gọi notification **trước** payment, expectation của notification chưa đến lượt và jMock có thể báo invocation không phù hợp. Điều này bảo vệ quy tắc “không xác nhận thanh toán trước khi gateway phản hồi thành công”.

### Có cần đưa mọi invocation vào `Sequence`?

Không. Nếu đọc catalog và ghi metric có thể đổi thứ tự mà không ảnh hưởng nghiệp vụ, đừng bắt chúng vào cùng sequence. Tập trung vào những mốc thật sự có ràng buộc:

```text
1. Xác minh điều kiện cần
2. Tạo yêu cầu thanh toán
3. Chỉ sau charge thành công mới gửi thông báo thành công
```

Tránh khóa thứ tự helper như `formatCurrency`, `buildCorrelationId` hay logging nếu không phải hợp đồng công khai.

### Nhiều sequence độc lập

Nếu service có hai luồng sự kiện độc lập, có thể khai báo hai sequence:

```java
Sequence paymentFlow = context.sequence("payment-flow");
Sequence auditFlow = context.sequence("audit-flow");
```

Mỗi expectation chỉ được đặt vào sequence phù hợp. Nếu cần một thứ tự chung thật sự, nên đặt các mốc vào cùng sequence thay vì suy đoán hai sequence độc lập tự phối hợp thứ tự với nhau.

### `Sequence` khác `InOrder` của Mockito

| Ý | jMock `Sequence` | Mockito `InOrder` |
| --- | --- | --- |
| Khi thiết lập | Trong `context.checking(new Expectations() {{ ... }})` trước Act. | Thường verify các invocation **sau Act**. |
| Ý nghĩa | Chỉ định thứ tự các expectation trong giao thức được phép. | Kiểm tra lịch sử invocation đã xảy ra theo thứ tự được chọn. |
| Phạm vi | Có thể nhiều mock cùng một `Mockery`. | Có thể nhiều Mockito mock trong một `InOrder`. |
| Mức độ chặt | Invocation đến quá sớm có thể bị từ chối ngay. | Thứ tự sai được phát hiện trong verification. |
| Nguy cơ giòn | Bắt cả helper không thuộc hợp đồng vào sequence. | Verify mọi chi tiết implementation và mọi invocation dư. |

Cả hai đều nên được dùng **vừa đủ**: chỉ nơi thứ tự quan trọng với nghiệp vụ hoặc an toàn.

## 11. `States`: ràng buộc trước/sau bằng trạng thái

Một `Sequence` mô tả thứ tự tuyến tính. Nhưng có những giao thức chỉ yêu cầu **điều kiện trạng thái**, không nhất thiết quy định mọi method phải theo một trật tự toàn phần.

Ví dụ: sau khi `reserve` thành công, mới được `charge`; sau khi `charge` thành công, mới được `notify`. jMock có thể diễn đạt bằng `States`:

```java
import org.jmock.States;

States lifecycle = context.states("checkout")
        .startsAs("new");

context.checking(new Expectations() {{
    oneOf(workflow).reserve("ORD-11");
    when(lifecycle.is("new"));
    then(lifecycle.is("reserved"));

    oneOf(workflow).charge("ORD-11");
    when(lifecycle.is("reserved"));
    then(lifecycle.is("charged"));

    oneOf(workflow).notifyCustomer("ORD-11");
    when(lifecycle.is("charged"));
    then(lifecycle.is("notified"));
}});
```

`workflow` là một interface giả định có ba method `void`: `reserve`, `charge`, `notifyCustomer`. Các trạng thái trên thuộc **mock expectation engine**, không tự đồng bộ với database hoặc trạng thái domain của SUT.

### Khác nhau giữa `Sequence` và `States`

- **Sequence**: ràng buộc thứ tự các expectation, phù hợp với một chuỗi mốc rõ ràng.
- **States**: ràng buộc sự hợp lệ dựa trên *state predicate*, phù hợp giao thức có nhiều nhánh hoặc nhiều invocation được phép giữa các mốc.

Nếu business logic có ba bước tuyến tính và chỉ cần thứ tự, `Sequence` thường ngắn và dễ hiểu hơn. Dùng `States` khi có một **máy trạng thái cụ thể** cần mô tả, không thêm chỉ vì framework hỗ trợ.

### Đừng dùng state mock để khẳng định trạng thái hệ thống thật

Khi `then(lifecycle.is("charged"))` chạy, đó là **trạng thái của kỳ vọng jMock**, không phải xác nhận transaction đã commit trong gateway. Nếu cần chứng minh dữ liệu đã bền vững, dùng integration/contract test hoặc fake store được assert theo behavior đã ghi.

## 12. Khi cùng một method có nhiều expectation

Ví dụ gateway kiểm tra trạng thái nhiều lần:

```java
context.checking(new Expectations() {{
    oneOf(status).read("REQ-1");
    will(returnValue("PENDING"));

    oneOf(status).read("REQ-1");
    will(returnValue("DONE"));
}});
```

Nếu các kỳ vọng giống nhau về method và tham số, cần **cẩn thận về cách jMock chọn expectation**. Đừng suy rằng chỉ cần ghi hai dòng giống nhau là chắc chắn các phản hồi sẽ được phát đúng trình tự trong mọi trường hợp; cách tổ chức expectations, số lần và quy tắc matching có thể ảnh hưởng hành vi.

### Cách diễn đạt rõ khi thứ tự phản hồi quan trọng

Dùng sequence với hai expectation có cùng signature để làm ý định tường minh:

```java
Sequence polling = context.sequence("polling");

context.checking(new Expectations() {{
    oneOf(status).read("REQ-1");
    will(returnValue("PENDING"));
    inSequence(polling);

    oneOf(status).read("REQ-1");
    will(returnValue("DONE"));
    inSequence(polling);
}});
```

Đây là kịch bản có chủ đích **phải poll hai lần theo chuỗi**. Nếu mục tiêu chỉ là “một khi hoàn tất thì trả `DONE`”, một stub `allowing(status).read("REQ-1")` với giá trị ổn định hoặc một fake state machine có thể dễ hiểu hơn.

### Rủi ro của các matcher chồng lấn

```java
allowing(status).read(with(any(String.class)));
will(returnValue("UNKNOWN"));

oneOf(status).read("REQ-1");
will(returnValue("DONE"));
```

Nếu cùng một invocation có thể khớp nhiều expectation, thứ tự/chiến lược lựa chọn expectation trở nên quan trọng và test khó đọc. Tránh thiết kế overlap không cần thiết:

- Tách stub fallback khỏi expectation bắt buộc bằng một abstraction nhỏ.
- Chọn matcher cụ thể hơn nếu có thể.
- Đừng thêm `allowing(any(...))` chỉ để né unexpected call.

Điều quan trọng là **mỗi invocation thuộc hợp đồng nên có một expectation rõ ràng**.

## 13. `never(...)` và cấm hiệu ứng ở nhánh lỗi

Với SUT có thể tạo side effect như charge, release hay gửi email, test không chỉ kiểm tra thứ **phải xảy ra**, mà còn điều **không được xảy ra**.

Ví dụ validation thất bại:

```java
CheckoutRequest invalid = new CheckoutRequest(
        "ORD-11", "BOOK", 0, "buyer@example.test");

assertThrowsExactly(
        IllegalArgumentException.class,
        () -> sut.checkout(invalid));

context.assertIsSatisfied();
```

Không có kỳ vọng nào được khai báo. Với mock jMock thông thường, một invocation ngoài kỳ vọng sẽ gây lỗi; assertion trên exception đúng loại giúp không chấp nhận nhầm lỗi mock thay vì lỗi validation.

Ở kịch bản thanh toán bị từ chối:

```java
context.checking(new Expectations() {{
    oneOf(catalog).unitPrice("BOOK");
    will(returnValue(new BigDecimal("125.00")));

    oneOf(payments).charge(expectedCharge());
    will(throwException(new PaymentDeclinedException("declined")));

    never(notifications).sendReceipt(
            "buyer@example.test", "ORD-11", "PAY-11");
}});
```

Kỳ vọng `never` nói rõ **không được gửi biên nhận thành công** trong nhánh này.

**Cẩn thận với phạm vi:** `never(notifications).sendReceipt(...)` chỉ khớp các đối số đã ghi; một invocation `sendReceipt(...)` với đối số khác cũng phải bị cấm nếu requirement là “không gửi bất kỳ biên nhận nào”. Trong jMock mock mặc định không có expectation cho invocation khác, lời gọi đó cũng có thể bị coi là unexpected; nhưng nếu đã dùng `ignoring(notifications)` hoặc `allowing` rộng, cần xem lại chính sách để không vô tình bỏ lọt.

## 14. `allowing` và `ignoring`: tiện nhưng có thể làm mất tín hiệu

### `allowing` có kiểm soát

```java
context.checking(new Expectations() {{
    allowing(catalog).unitPrice("BOOK");
    will(returnValue(new BigDecimal("125.00")));
}});
```

Hợp lý khi catalog là **nguồn dữ liệu test** và số lần truy vấn không thuộc hợp đồng. Tuy nhiên nếu không có assertion kết quả nghiệp vụ, test có thể chẳng chứng minh SUT dùng giá đúng.

### `ignoring` nới toàn bộ mock

```java
context.checking(new Expectations() {{
    ignoring(telemetry);
}});
```

Phù hợp hơn với cổng debug/telemetry có behavior không quan trọng đối với test đang viết. Nhưng với `PaymentPort`, `InventoryPort` hoặc `NotificationPort`, bỏ qua tất cả lời gọi là nguy hiểm: SUT có thể phát giao dịch ngoài dự kiến mà test vẫn không báo lỗi.

### Cách giảm độ giòn mà không “nới mọi thứ”

Nếu `CatalogPort` chỉ trả giá nhưng mock expectation khiến test gãy vì caching refactor:

1. Xác định số lần lookup thật sự không phải hợp đồng.
2. Chuyển lookup sang `allowing` theo SKU cụ thể.
3. Giữ `oneOf` cho charge hoặc event có side effect.
4. Assert kết quả tiền và request thanh toán.
5. Không dùng `ignoring(payment)` để “đơn giản hóa” giao thức thanh toán.

## 15. Khác nhau giữa mismatch matcher và thiếu lời gọi

jMock có thể thất bại ở hai thời điểm:

1. **SUT gọi method/đối số không được chấp nhận**: lỗi xuất hiện ngay khi invocation đó đến mock.
2. **SUT không gọi method bắt buộc**: đến `context.assertIsSatisfied()` mới thấy expectation còn thiếu.

Ví dụ:

```java
oneOf(catalog).unitPrice("BOOK");
will(returnValue(new BigDecimal("125.00")));
```

Nếu SUT gọi `unitPrice("PEN")`, đó là **unexpected invocation**. Nếu SUT không hề gọi catalog mà test vẫn đi qua một nhánh khác, kỳ vọng `oneOf` chưa được thỏa mãn và `assertIsSatisfied()` báo lỗi.

### Quy trình đọc thông báo lỗi

- Xác định **mock nào** bị vi phạm.
- Đọc method và argument thực tế.
- Đọc expectation mong đợi: literal/matcher/cardinality.
- Kiểm tra SUT gửi sai tham số hay **Arrange record sai**.
- Kiểm tra thứ tự `Sequence` nếu method đúng nhưng đến quá sớm.
- Kiểm tra `States.when(...)` nếu invocation không hợp lệ tại trạng thái hiện tại.
- Không nới `any(String.class)` hay `ignoring(mock)` trước khi hiểu mismatch.

Nếu chương trình cần chuẩn hóa SKU thành chữ hoa, test phải quyết định hợp đồng là `"vip"` hay `"VIP"`. Không phải cứ sửa matcher để chấp nhận cả hai là tốt: có thể đang che bug chuẩn hóa input của SUT.

## 16. So sánh jMock, EasyMock và Mockito

| Yêu cầu | jMock 2 | EasyMock | Mockito |
| --- | --- | --- | --- |
| Tạo mock | `context.mock(Port.class)` | `createMock(Port.class)` | `mock(Port.class)` / `@Mock`. |
| Định nghĩa phản hồi | `oneOf(port).read(...); will(returnValue(x));` | `expect(port.read(...)).andReturn(x)` | `when(port.read(...)).thenReturn(x)`. |
| Từ chối từ dependency | `will(throwException(ex))` | `andThrow(ex)` | `thenThrow(ex)`. |
| Method `void` bắt buộc một lần | `oneOf(port).send(...)` | Gọi `send(...)` lúc record rồi `expectLastCall()` | `verify(port).send(...)` sau Act. |
| Có pha `replay`? | Không có `replay` riêng. | **Có**, bắt buộc chuyển chế độ. | Không. |
| Verify kỳ vọng | `context.assertIsSatisfied()` | `verify(mock)` | `verify(mock).method(...)`. |
| Cardinality | `oneOf`, `exactly`, `between`, `allowing`, `never`. | `once`, `times`, `atLeastOnce`, `anyTimes`. | `times`, `atLeast`, `atMost`, `never`. |
| Matcher | Hamcrest với `with(...)` trong `Expectations`. | EasyMock argument matcher trong record mode. | `ArgumentMatchers` tại stubbing/verify. |
| Thứ tự | `Sequence`, đôi khi `States`. | Strict mock/control. | `InOrder`. |
| Mức “lời gọi chưa khai báo” | Thường bị coi là unexpected trừ khi có permissive expectation. | Standard mock thường từ chối; nice mock có thể bỏ qua. | Mock mặc định có thể trả default; verify khi cần. |
| Đích kiểm thử | Hợp đồng tương tác được mô tả trước. | Record → replay → verify. | Stubbing trước, assertion/verification sau. |

Cả ba đều có chỗ đứng. **Đừng trộn object của framework này với API verification của framework kia**: một jMock mock không phải tự động là Mockito mock để `Mockito.verify(mock)` hoạt động.

### Ví dụ cùng một hợp đồng, ba cách biểu đạt

jMock:

```java
context.checking(new Expectations() {{
    oneOf(payment).charge("ORD-11", amount);
    will(returnValue("PAY-11"));
}});
```

EasyMock:

```java
expect(payment.charge("ORD-11", amount))
        .andReturn("PAY-11");
replay(payment);
```

Mockito:

```java
when(payment.charge("ORD-11", amount))
        .thenReturn("PAY-11");
// Sau khi gọi SUT thật:
verify(payment).charge("ORD-11", amount);
```

Các đoạn trên chỉ là **minh họa tương đương về ý định** cho API hai đối số. Trong ví dụ chạy được ở phần 9, `PaymentPort.charge` nhận `ChargeRequest`; không ghép trực tiếp chữ ký giữa các snippet.

## 17. jMock trong kiểm thử code legacy: nên giữ hay chuyển sang Mockito?

Quyết định phụ thuộc mục tiêu, chi phí và rủi ro:

| Tình huống | Cách tiếp cận hợp lý |
| --- | --- |
| Test jMock hiện tại rõ nghĩa, ổn định và bảo vệ hợp đồng quan trọng. | Không bắt buộc viết lại chỉ để đồng nhất cú pháp. |
| Đang sửa một lỗi nghiệp vụ nhỏ trong SUT. | Viết thêm test theo convention module đang dùng; không tự refactor toàn test suite. |
| Nhiều test đang khóa method/helper nội bộ bằng sequence rất dài. | Xem lại hợp đồng; có thể giảm expectation, dùng fake hoặc chuyển test theo outcome. |
| Đội chuyển dần sang Mockito cho code mới. | Chuyển test khi chạm vào vùng code có lý do rõ, tránh trộn API trong cùng một test. |
| Một class legacy khó inject dependency. | Ưu tiên tách interface/constructor injection; partial mock là phương án tạm thời có rủi ro. |
| Test phụ thuộc threading/transaction thật. | JMock/Mockito đều không tự chứng minh concurrency hoặc transaction hạ tầng. |

### Khi migrate test, bảo toàn điều được chứng minh

Đừng dịch máy móc:

```java
allowing(catalog).unitPrice("BOOK");
will(returnValue(price));
```

thành:

```java
when(catalog.unitPrice("BOOK")).thenReturn(price);
verify(catalog).unitPrice("BOOK");
```

Nếu jMock `allowing` cho phép **0 hoặc nhiều** lời gọi, việc thêm Mockito `verify` mặc định **đòi đúng một** lần sẽ **làm thay đổi hợp đồng test**. Bản tương đương gần hơn là stubbing nhưng không ép verify số lần, rồi assert đầu ra SUT.

Tương tự, `oneOf(payment).charge(...)` thường tương đương việc stub nếu cần trả giá trị **và** verify một lần sau Act trong Mockito. `Sequence` nên được chuyển thành `InOrder` **chỉ cho những mốc thật sự thuộc hợp đồng**.

## 18. Unit test kết quả so với kiểm tra tương tác

Một test chỉ khẳng định:

```java
context.checking(new Expectations() {{
    oneOf(catalog).unitPrice("BOOK");
    will(returnValue(new BigDecimal("125.00")));
}});
```

rồi gọi thẳng `catalog.unitPrice("BOOK")` sẽ chủ yếu kiểm tra thư viện mock. Test nghiệp vụ cần:

```java
Receipt result = sut.checkout(validRequest());

assertAll("receipt",
        () -> assertEquals("ORD-11", result.orderId()),
        () -> assertEquals(
                new BigDecimal("250.00"), result.total()),
        () -> assertEquals("PAY-11", result.paymentId())
);

context.assertIsSatisfied();
```

**Hai góc nhìn bổ sung nhau:**

- **Assertion kết quả công khai** chứng minh SUT tạo giá trị hoặc lỗi đúng.
- **Expectation tương tác** chứng minh các hiệu ứng qua cổng phụ thuộc đã xảy ra với dữ liệu/số lần/thứ tự cần thiết.

Nếu chỉ quan tâm kết quả tính tiền, fake catalog có thể ổn định hơn jMock cardinality. Nếu phải đảm bảo “chỉ được charge sau khi giá hợp lệ”, mock cùng sequence có giá trị.

## 19. Những lỗi thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Cách xử lý |
| --- | --- | --- |
| SUT gọi dependency không được khai báo và test fail ngay. | Unexpected invocation. | So method/arguments với expectation; nếu effect hợp lệ, cập nhật hợp đồng có chủ đích. |
| `assertIsSatisfied()` báo còn expectation. | `oneOf` hoặc `exactly` bắt buộc nhưng chưa đủ lần. | Xóa expectation thừa hoặc sửa nhánh nghiệp vụ theo yêu cầu. |
| Test pass dù SUT không gọi catalog. | Sử dụng `allowing` hoặc `atMost` vốn có min = 0. | Assert đầu ra; chọn `oneOf` nếu cần bắt buộc gọi. |
| Test gãy khi thay đổi số lần query. | `exactly(n)` khóa chi tiết không thuộc hợp đồng. | Dùng `allowing` hoặc fake cho read-only collaborator. |
| Gửi email sai nhánh nhưng không bị phát hiện. | `ignoring(notifications)` hoặc matcher quá rộng. | Bỏ permissive expectation cho side effect quan trọng. |
| Method đúng nhưng đến quá sớm. | `inSequence(...)` hoặc `States.when(...)` chưa cho phép. | Kiểm tra hợp đồng thứ tự; đừng xóa constraint nếu thật sự quan trọng. |
| BigDecimal tương đương số học nhưng không khớp. | `equals` xét scale. | Chọn so sánh theo hợp đồng và kiểu DTO. |
| Test dùng Mockito matcher trong jMock. | Hai matcher DSL không tương thích. | Sử dụng Hamcrest qua `with(...)` trong jMock. |
| Test không dùng mock do nó tạo. | SUT tự `new` dependency hoặc inject nhầm instance. | Constructor injection, dùng đúng object được `context.mock(...)` trả về. |
| Dùng `Sequence` cho tất cả helper. | Test over-specification. | Giữ sequence cho những mốc nghiệp vụ. |
| Một mock được chia sẻ giữa nhiều test. | Invocation history và expectation có thể rò. | Tạo `Mockery` và mock mới ở `@BeforeEach`. |
| Test bất đồng bộ assert satisfaction quá sớm. | Task chưa thực thi xong. | Chờ future/latch hoặc inject executor test; test concurrency riêng. |

### Đừng sửa mismatch bằng `allowing(any(...))` ngay

Nếu SUT thực sự gửi nhầm ID payment, đổi:

```java
oneOf(payment).charge(
        with(equal(expectedCharge)));
```

thành:

```java
allowing(payment).charge(
        with(any(ChargeRequest.class)));
```

có thể làm test xanh nhưng bỏ mất hợp đồng quan trọng. Thay vì vậy, hãy xem log mismatch để biết **test setup sai** hay **SUT có bug**.

## 20. Một ví dụ thiết kế lại: thay mock quá chặt bằng fake

Giả sử code nghiệp vụ chỉ cần tra giá theo SKU, không cần biết số lần gọi. Fake nhỏ:

```java
interface CatalogPort {
    BigDecimal unitPrice(String sku);
}

final class InMemoryCatalog implements CatalogPort {
    private final Map<String, BigDecimal> prices;

    InMemoryCatalog(Map<String, BigDecimal> prices) {
        this.prices = Map.copyOf(prices);
    }

    @Override
    public BigDecimal unitPrice(String sku) {
        return prices.get(sku);
    }
}
```

Cần import `java.util.Map` và `java.math.BigDecimal`. Trong test:

```java
CatalogPort catalog = new InMemoryCatalog(
        Map.of("BOOK", new BigDecimal("125.00")));
```

SUT vẫn chạy thật, nhưng không còn expectation cardinality cho lookup. Test có thể tập trung vào `Receipt` và `PaymentPort` — nơi tương tác tài chính quan trọng hơn.

**Không vì fake tiện mà dùng nó cho mọi thứ.** Fake thanh toán quá đơn giản có thể không tái hiện timeout, idempotency hoặc trạng thái settlement. Chọn test double theo hợp đồng và tầng kiểm thử.

## 21. Async, nhiều thread và lifecycle của `Mockery`

jMock không tự biến mọi interaction thành deterministic khi SUT chạy background. Nếu service submit tác vụ rồi test lập tức gọi:

```java
context.assertIsSatisfied();
```

kỳ vọng có thể chưa được đáp ứng vì task chưa chạy, dù SUT đang đúng.

### Hướng xử lý

1. **Nếu chỉ test điều phối**, inject `Executor` và dùng manual executor để chạy callback đúng thời điểm.
2. **Nếu dùng `CompletableFuture`**, chờ completion qua `join` hoặc `get(timeout, unit)` trước khi assert satisfaction.
3. **Nếu thật sự thử concurrency**, dùng `CountDownLatch`, `Future`, timeout và chính sách threading phù hợp.
4. Đọc API threading policy của jMock như `org.jmock.lib.concurrent.Synchroniser` nếu dự án dùng jMock trên nhiều thread. Việc đồng bộ expectation engine **không tự chứng minh business state thread-safe**.
5. Không chỉnh expectation/mock khi worker đang gọi cùng mock nếu setup chưa hỗ trợ concurrent mutation.
6. Đừng dùng `Thread.sleep(100)` để đoán task đã chạy; test vẫn flaky.

Cần tách **kiểm thử logic** và **kiểm thử giao thức đa luồng thật**. Một mock nhận đủ invocation không chứng minh dữ liệu không có race hoặc transaction context được truyền giữa các thread.

## 22. Gợi ý về JUnit 5 và việc xác nhận cuối test

Có thể dùng `@AfterEach`:

```java
@AfterEach
void assertMockerySatisfied() {
    context.assertIsSatisfied();
}
```

Đây là lựa chọn hợp lý khi muốn không quên verification. Tuy nhiên:

- Nếu một JUnit assertion thất bại ở giữa test, việc verify thêm lúc cleanup có thể tạo **lỗi thứ hai**, khiến báo cáo phức tạp hơn.
- Với test có expected exception, hãy bắt đúng loại lỗi và đọc exception trước khi kết thúc.
- Nếu có tác vụ bất đồng bộ, phải đảm bảo **task đã hoàn tất** trước khi `@AfterEach` chạy.
- Nếu một test chủ ý dùng `Mockery` khác, cần kiểm tra đúng context.

Trong bài, test gọi `context.assertIsSatisfied()` tường minh sau assertion để người học thấy đúng chu trình, không dựa vào một extension đặc thù.

### Không lẫn runner JUnit 4 với JUnit 5

Một số tài liệu jMock legacy sử dụng runner/rule dành cho JUnit 4. Ví dụ bài này dùng **JUnit Jupiter `org.junit.jupiter.api.Test` và `@BeforeEach`**, nên không cần copy `@RunWith(...)` từ JUnit 4. Khi nâng cấp test cũ, hãy kiểm tra phiên bản thư viện và tích hợp thực tế; đừng giả định mọi tên runner/extension giống nhau giữa JUnit 4 và JUnit 5.

## 23. Checklist chọn matcher, cardinality và sequence

1. **Đọc hợp đồng nghiệp vụ** trước khi viết expectation.
2. **Dùng SUT thật**, mock các cổng phụ thuộc được inject.
3. **Tạo `Mockery` mới mỗi test** và dùng đúng reference do `context.mock(...)` trả về.
4. **Định nghĩa phản hồi chỉ cho nhánh đang kiểm tra**, không setup mọi failure mode cùng lúc.
5. **Dùng literal/`equal` nếu tham số phải chính xác**, không thay bằng `any` để tránh mismatch.
6. **Với DTO, ưu tiên `record`/value object có equality phù hợp** hoặc matcher Hamcrest có chẩn đoán rõ.
7. **Chọn `oneOf` cho hiệu ứng bắt buộc đúng một lần**, nhất là charge/event.
8. **Phân biệt `atMost` với `atLeast`**: một cái có thể bằng 0, cái kia có thể không giới hạn tối đa.
9. **`allowing` dành cho invocation không cần bắt buộc**, thường là dữ liệu đọc; assert kết quả để đảm bảo dữ liệu có tác động.
10. **Đừng `ignoring` cổng có tác dụng phụ quan trọng**.
11. **Dùng `Sequence` chỉ khi thứ tự là yêu cầu**, không khóa toàn bộ helper.
12. **Dùng `States` khi thật sự có giao thức trạng thái**, không thay thế state của SUT.
13. **Tránh matcher/expectation chồng lấn** khiến invocation có nhiều cách khớp.
14. **Assert kết quả công khai và exception bằng JUnit**, không chỉ dựa vào `assertIsSatisfied()`.
15. **Gọi `context.assertIsSatisfied()` sau Act** khi các invocation bắt buộc đã có cơ hội chạy.
16. **Với async, chờ task hoàn tất trước verification**.
17. **Khi refactor**, giữ những yêu cầu hợp đồng chứ không giữ nguyên mọi số lần truy vấn nội bộ.
18. **Không trộn API jMock với Mockito hoặc EasyMock** trên cùng một mock.
19. **Khi thay đổi framework**, đối chiếu lại ý nghĩa cardinality/order, không dịch từng method một cách máy móc.
20. **Để test tầng tích hợp kiểm tra DB/gateway thật**, vì interaction mock không xác nhận hiệu ứng bên ngoài đã commit.

## 24. Bài tập thực hành

### Bài tập 1 — Một hay nhiều lần tra giá?

Tạo test cho đơn hai sản phẩm `BOOK`. Phiên bản đầu dùng `oneOf(catalog).unitPrice("BOOK")`. Sau đó giả sử SUT tối ưu bằng cache hoặc dùng catalog hai lần nhưng vẫn tính đúng.

Hãy quyết định: số lần lookup có là hợp đồng không? Nếu không, chuyển sang `allowing(catalog).unitPrice("BOOK")` và giữ assertion tổng tiền. Nếu có giới hạn request, giữ cardinality phù hợp và giải thích vì sao.

### Bài tập 2 — Phân biệt `atMost` và `between`

Một chính sách retry cho phép tối đa ba lần thử **và bắt buộc có ít nhất một lần**. Hãy viết expectation đúng:

```java
between(1, 3).of(retryPort).attempt("REQ-1");
```

Giải thích vì sao `atMost(3)` chưa đủ nếu test cần bắt buộc có attempt.

### Bài tập 3 — Không gửi email sau thất bại

Trong test payment decline, hãy làm SUT cố ý gọi `notifications.sendReceipt(...)`. Quan sát lỗi unexpected invocation hoặc expectation `never` vi phạm. Sau đó sửa SUT để chỉ gửi ở nhánh thành công.

### Bài tập 4 — Bảo vệ thứ tự thanh toán trước thông báo

Đặt expectation charge và sendReceipt vào cùng `Sequence`. Tưởng tượng SUT gửi email trước charge rồi mới charge. Test phải phát hiện sai thứ tự vì đây là ràng buộc nghiệp vụ.

### Bài tập 5 — Matcher cho amount

Tạo `ChargeRequest` với `BigDecimal("250.0")`. Viết một matcher kiểm tra giá trị số học qua `compareTo`, rồi giải thích tại sao dùng equality theo scale cũng có thể đúng nếu API yêu cầu hai chữ số thập phân.

### Bài tập 6 — Migrate jMock `allowing` sang Mockito

Chuyển một test jMock `allowing(catalog)...will(returnValue(price))` thành Mockito `when(...).thenReturn(...)`. Không thêm `verify(catalog)` bắt buộc một lần khi jMock trước đó cho phép 0 hoặc nhiều lần. Giữ assertion kết quả SUT để đảm bảo kết quả vẫn đúng.

## 25. Câu hỏi tự kiểm tra

**1. `Mockery` dùng để làm gì trong jMock?**  
Nó quản lý các mock, expectation, sequence/state liên quan và cho phép kiểm tra các kỳ vọng bắt buộc bằng `assertIsSatisfied()`.

**2. jMock có cần gọi `replay(...)` như EasyMock không?**  
Không. jMock dùng `context.checking(...)` để khai báo kỳ vọng và xử lý invocation sau đó; không có pha `replay` riêng như EasyMock.

**3. `oneOf(mock).method(...)` khác `allowing(mock).method(...)` thế nào?**  
`oneOf` bắt buộc đúng một invocation khớp. `allowing` cho phép 0 hoặc nhiều invocation, không tự chứng minh method đã được gọi.

**4. `atMost(2)` có bắt buộc method phải gọi ít nhất một lần không?**  
Không. Nó cho phép cả 0 lần. Nếu cần ít nhất một lần và tối đa hai lần, dùng `between(1, 2)`.

**5. `atLeast(1)` có giới hạn số lần charge tối đa không?**  
Không. Đó là lý do không nên dùng mặc định cho cổng có side effect như thanh toán.

**6. Vì sao matcher `with(any(String.class))` có thể nguy hiểm cho order ID?**  
Vì nó chấp nhận nhiều giá trị, có thể che SUT truyền sai mã đơn. Hãy dùng literal hoặc equality khi ID phải chính xác.

**7. `BigDecimal("250.0").equals(BigDecimal("250.00"))` là true hay false?**  
False do scale khác nhau. Chọn so sánh theo `equals` hoặc `compareTo` dựa trên hợp đồng.

**8. Khi nào nên dùng `Sequence`?**  
Khi các mốc như charge thành công trước sendReceipt phải đúng thứ tự. Không dùng để khóa helper nội bộ không quan trọng.

**9. `Sequence` có thể bao gồm nhiều mock không?**  
Có, nếu các expectation của những mock đó thuộc cùng `Mockery` và được đưa vào cùng sequence.

**10. `States` có thay thế transaction hoặc trạng thái database không?**  
Không. `States` kiểm soát việc expectation được phép ở trạng thái nào, không chứng minh dữ liệu ngoài đã commit.

**11. Nếu SUT không gọi một expectation `oneOf`, test phát hiện lúc nào?**  
Thường tại `context.assertIsSatisfied()` khi kỳ vọng bắt buộc còn thiếu.

**12. Nếu SUT gọi một method không được cho phép, chuyện gì xảy ra?**  
jMock thông thường báo unexpected invocation ngay khi lời gọi xảy ra.

**13. `ignoring(payment)` có an toàn cho test không được charge ở nhánh validation không?**  
Không. Nó có thể bỏ qua chính lời gọi payment bị cấm. Nên dùng mock không có expectation permissive cho cổng quan trọng.

**14. Vì sao `allowing` không thay thế assertion kết quả?**  
Vì SUT có thể không sử dụng stub mà expectation vẫn thỏa mãn. Cần assert output nghiệp vụ phụ thuộc dữ liệu đó.

**15. Có thể dùng Mockito `verify(...)` trên một jMock mock không?**  
Không theo mặc định. Mỗi framework quản lý mock và verification riêng.

**16. Vì sao nhiều expectation có matcher chồng lấn gây khó đọc?**  
Một invocation có thể khớp nhiều expectation. Test khó dự đoán chính expectation nào được chọn; nên giảm overlap.

**17. Unit test jMock có chứng minh tiền đã được gateway thật thu hoặc hoàn không?**  
Không. Nó chứng minh lời gọi tại ranh giới. Adapter/gateway thật cần integration hoặc contract test.

**18. Tại sao `@BeforeEach` nên tạo `Mockery` mới?**  
Để mỗi test độc lập, không chia sẻ history/expectations/state mutable giữa các test.

**19. Với `CompletableFuture`, có nên gọi `assertIsSatisfied()` ngay sau khi submit task không?**  
Không nếu task chưa hoàn tất. Cần điều khiển executor hoặc chờ future trước khi xác minh.

**20. Khi migrate từ jMock sang Mockito, có thể thêm `verify` cho mọi `allowing` không?**  
Không nên. Điều đó vô tình thay “0 hoặc nhiều lần” thành “đúng một lần”, làm thay đổi hợp đồng test.

**21. Nếu một test chỉ gọi trực tiếp mock để nhận giá trị `returnValue`, nó đã kiểm tra SUT chưa?**  
Chưa. Phải gọi SUT thật, assert kết quả nghiệp vụ và dùng mock để cô lập collaborator.

**22. Điểm cốt lõi của jMock matcher, cardinality và sequence là gì?**  
Đó là ba trục riêng: **đối số nào được chấp nhận, invocation xảy ra bao nhiêu lần, và nó được phép xảy ra khi nào so với invocation khác**. Chỉ ràng buộc những trục có ý nghĩa trong hợp đồng.

**Kết luận:** jMock 2 cho phép mô tả tương tác ở mức cao bằng `Mockery` và `Expectations`. **Matcher** giúp chọn đúng đối số; **cardinality** như `oneOf`, `exactly`, `between` và `allowing` quy định số lần; **`Sequence`/`States`** kiểm soát thứ tự hoặc điều kiện trạng thái. Hãy áp dụng chúng để bảo vệ giao thức nghiệp vụ quan trọng, kết hợp assertion JUnit trên **SUT thật**, và tránh khóa mọi lời gọi nội bộ. Khi làm việc với Mockito trong cùng codebase, giữ rõ ranh giới hai framework và bảo toàn ý nghĩa hợp đồng lúc migrate, thay vì dịch cú pháp cơ học.
