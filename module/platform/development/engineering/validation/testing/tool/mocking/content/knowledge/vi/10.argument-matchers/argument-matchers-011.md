# AdditionalMatchers và kết hợp điều kiện đối sánh

Trong chương **Đối sánh tham số** của module `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`, chúng ta dùng **test double** và **Mockito** để cô lập phụ thuộc trong unit test Java, từ stubbing đến xác minh tương tác. Khi một lời gọi từ đối tượng đang kiểm thử (SUT) cần được so khớp theo **khoảng giá trị**, **một trong nhiều lựa chọn**, hoặc **điều kiện phủ định**, các matcher `AdditionalMatchers` giúp biểu đạt ý định rõ hơn.

Ví dụ, thay vì tạo nhiều stubbing riêng cho từng số lượng từ 1 đến 3, ta có thể mô tả: “Với vùng `INNER` **hoặc** `NEAR`, và khối lượng từ 1 đến 3 kg **bao gồm cả hai đầu mút**, hãy trả phí 25.000 VND”. Điểm quan trọng là hiểu **matcher kiểm tra điều kiện của một đối số như thế nào**, sử dụng nó đúng ngữ cảnh Mockito, và biết lúc nào một phép so sánh chính xác hoặc `argThat` dễ đọc hơn.

Sau bài này, bạn có thể:

1. Dùng `and`, `or`, `not` của `org.mockito.AdditionalMatchers` để kết hợp điều kiện cho **cùng một tham số**.
2. Dùng `gt`, `geq`, `lt`, `leq` và phân biệt biên mở với biên đóng.
3. Kết hợp `AdditionalMatchers` với `ArgumentMatchers.eq`, `argThat` trong `when(...).thenReturn(...)` và `verify(...)`.
4. Nhận diện lỗi trộn matcher với literal, so khớp quá rộng, bỏ sót `null`, sai kiểu tham số và tạo test dễ vỡ khi refactor.

## 1. Khi nào cần AdditionalMatchers?

Mockito có hai nhóm API thường xuất hiện cùng nhau:

| API | Vai trò | Ví dụ ý nghĩa |
| --- | --- | --- |
| `org.mockito.ArgumentMatchers` | Các phép so khớp cơ bản như `eq`, `anyInt`, `isNull`, `argThat`. | Đối số phải bằng `"INNER"`; hoặc phải thỏa một predicate do test viết. |
| `org.mockito.AdditionalMatchers` | Matcher kết hợp logic, so sánh và một số kiểu so khớp bổ sung. | Trong khoảng `[1, 3]`; khác `"BLOCKED"`; bằng một trong hai giá trị. |

Ví dụ nhập tĩnh theo đúng lớp:

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.AdditionalMatchers.and;
import static org.mockito.AdditionalMatchers.or;
import static org.mockito.AdditionalMatchers.not;
import static org.mockito.AdditionalMatchers.gt;
import static org.mockito.AdditionalMatchers.geq;
import static org.mockito.AdditionalMatchers.lt;
import static org.mockito.AdditionalMatchers.leq;
```

Không có đối tượng “`AdditionalMatchers`” phải khởi tạo. Các phương thức này là **API tĩnh**. Khi chúng được dùng trong lời gọi `when(...)` hoặc `verify(...)`, Mockito ghi nhận điều kiện để so khớp với đối số SUT truyền tới collaborator.

**Matcher không phải dữ liệu đầu vào nghiệp vụ.** Giá trị mà `eq(...)`, `and(...)` hoặc `anyInt()` trả về chỉ là giá trị đại diện cần thiết cho cú pháp Java; điều kiện thực sự được Mockito lưu bên trong để xử lý lời gọi được mock. Vì vậy không lưu kết quả matcher vào biến rồi truyền cho code production, cũng không gọi matcher độc lập bên ngoài `when`, `verify` hoặc API Mockito tương ứng.

## 2. Ghép điều kiện với `and`, `or` và `not`

Các matcher kết hợp hoạt động trên **cùng một vị trí tham số**:

| Matcher | Điều kiện thỏa | Ví dụ | Kết quả mong đợi |
| --- | --- | --- | --- |
| `and(a, b)` | Cả `a` **và** `b` đúng. | `and(geq(1), leq(3))` | Khớp 1, 2, 3; không khớp 0, 4. |
| `or(a, b)` | Ít nhất một trong `a`, `b` đúng. | `or(eq("INNER"), eq("NEAR"))` | Khớp `INNER` hoặc `NEAR`. |
| `not(a)` | Điều kiện `a` không đúng. | `not(eq("BLOCKED"))` | Khớp chuỗi khác `BLOCKED`; phải cân nhắc riêng trường hợp `null`. |

Một số ví dụ minh họa trong ngữ cảnh **stubbing** của `RateGateway` có phương thức `int feeFor(String zone, int weightKg)`:

```java
// Một trong hai vùng, đồng thời khối lượng trong [1, 3].
when(rates.feeFor(
        or(eq("INNER"), eq("NEAR")),
        and(geq(1), leq(3))))
    .thenReturn(25_000);

// Một vùng khác "BLOCKED" và khối lượng lớn hơn 3.
when(rates.feeFor(
        not(eq("BLOCKED")),
        gt(3)))
    .thenReturn(40_000);
```

Hai lời gọi trên là **hai ví dụ lựa chọn**, không nên ghép nguyên xi vào một test nếu chúng không phục vụ cùng kịch bản. Ở lời gọi thứ nhất, phép `or` kiểm tra **tham số vùng** và phép `and` kiểm tra **tham số khối lượng**. Có thể hiểu toàn bộ điều kiện là:

\[
(\text{zone = INNER}\ \lor\ \text{zone = NEAR})
\ \land\ (1 \leq \text{weightKg} \leq 3)
\]

Mockito tự kết hợp điều kiện giữa **các vị trí tham số** bằng yêu cầu: mọi matcher tại từng vị trí đều phải khớp thì lời gọi mới khớp. `AdditionalMatchers.and(...)` chỉ kết hợp hai điều kiện **của một đối số**; nó không so sánh đồng thời hai trường của hai tham số khác nhau.

Đặc biệt, `and(eq("INNER"), eq("NEAR"))` là điều kiện không thể đúng với một giá trị chuỗi thông thường, bởi một vùng không thể đồng thời bằng hai tên khác nhau. Trong trường hợp lựa chọn, phải dùng `or`.

## 3. Phân biệt `gt`, `geq`, `lt` và `leq`

Các tên matcher này tương ứng với các phép so sánh:

| Matcher | Ý nghĩa | Nếu đối số là `3` | Nếu đối số là `4` |
| --- | --- | --- | --- |
| `gt(3)` | Lớn hơn 3: `> 3` | Không khớp | Khớp |
| `geq(3)` | Lớn hơn hoặc bằng 3: `>= 3` | Khớp | Khớp |
| `lt(3)` | Nhỏ hơn 3: `< 3` | Không khớp | Không khớp |
| `leq(3)` | Nhỏ hơn hoặc bằng 3: `<= 3` | Khớp | Không khớp |

Để diễn đạt khoảng:

```java
// Khoảng đóng [1, 3]: nhận cả 1 và 3.
and(geq(1), leq(3))

// Khoảng mở (1, 3): chỉ nhận các số nguyên nằm giữa.
and(gt(1), lt(3))

// Một giá trị ngoài khoảng [1, 3].
or(lt(1), gt(3))
```

Các dòng trên chỉ minh họa **biểu thức matcher**; khi viết code chạy được, đặt chúng trong `when(...)` hoặc `verify(...)` như các ví dụ hoàn chỉnh của bài.

**Chú ý kiểu dữ liệu:** `and(geq(1), leq(3))` phù hợp khi tham số là `int`; khi phương thức nhận `long`, dùng các giá trị `1L`, `3L` tương ứng để chọn đúng overload:

```java
// Giả sử gateway.charge(String orderId, long amountVnd).
verify(gateway).charge(
        eq("ORD-42"),
        and(geq(100_000L), leq(500_000L)));
```

Khi khoản tiền cần chính xác 300.000 VND, `verify(gateway).charge("ORD-42", 300_000L)` là khẳng định mạnh hơn và dễ hiểu hơn. **Khoảng giá trị chỉ nên dùng khi hợp đồng thực sự chấp nhận nhiều giá trị.**

## 4. Ví dụ hoàn chỉnh: phí vận chuyển và điều kiện so khớp

Để hiểu cách các matcher ảnh hưởng đến test, ta cần một **SUT thật**. Giả sử `ShippingQuoteService` kiểm tra đầu vào, hỏi phí từ `RateGateway` và gửi báo giá qua `QuotePublisher`. Đây là mã Java 17, các kiểu có thể tách thành file riêng cùng package:

```java
interface RateGateway {
    int feeFor(String zone, int weightKg);
}

interface QuotePublisher {
    void publish(Quote quote);
}

record Quote(String zone, int weightKg, int feeVnd) {}

final class ShippingQuoteService {
    private final RateGateway rates;
    private final QuotePublisher publisher;

    ShippingQuoteService(RateGateway rates, QuotePublisher publisher) {
        this.rates = rates;
        this.publisher = publisher;
    }

    Quote quote(String zone, int weightKg) {
        if (zone == null || zone.isBlank() || weightKg <= 0) {
            throw new IllegalArgumentException("Invalid shipment");
        }

        int fee = rates.feeFor(zone, weightKg);
        if (fee < 0) {
            throw new IllegalStateException("Negative delivery fee");
        }

        Quote quote = new Quote(zone, weightKg, fee);
        publisher.publish(quote);
        return quote;
    }
}
```

Trong ví dụ này, `ShippingQuoteService` chính là **SUT**, còn `RateGateway` và `QuotePublisher` là collaborator. Một object tạo bằng `@Mock RateGateway` chủ yếu đóng **vai trò stub** khi cung cấp giá trị phí; `@Mock QuotePublisher` đóng **vai trò mock/test spy** khi chúng ta xác minh báo giá được phát.

### Ba bài test sử dụng matcher

Ví dụ test đầy đủ bằng JUnit 5 và Mockito:

```java
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.argThat;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.AdditionalMatchers.and;
import static org.mockito.AdditionalMatchers.geq;
import static org.mockito.AdditionalMatchers.gt;
import static org.mockito.AdditionalMatchers.leq;
import static org.mockito.AdditionalMatchers.not;
import static org.mockito.AdditionalMatchers.or;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ShippingQuoteServiceTest {
    @Mock RateGateway rates;
    @Mock QuotePublisher publisher;

    private ShippingQuoteService sut;

    @BeforeEach
    void setUp() {
        sut = new ShippingQuoteService(rates, publisher);
    }

    @Test
    void supportsNearbyZonesWithinConfiguredWeightBand() {
        // Arrange: cùng một stub áp dụng cho hai vùng và khoảng [1, 3].
        when(rates.feeFor(
                or(eq("INNER"), eq("NEAR")),
                and(geq(1), leq(3))))
            .thenReturn(25_000);

        // Act: SUT thật hỏi phí cho hàng 2 kg tại vùng INNER.
        Quote actual = sut.quote("INNER", 2);

        // Assert: nội dung báo giá và hiệu ứng nghiệp vụ quan trọng.
        Quote expected = new Quote("INNER", 2, 25_000);
        assertEquals(expected, actual);
        verify(publisher).publish(expected);
    }

    @Test
    void rejectsInvalidFeeReturnedForHeavyNonBlockedZone() {
        // Arrange: phủ định một giá trị và kiểm tra ngưỡng mở.
        when(rates.feeFor(not(eq("BLOCKED")), gt(3)))
            .thenReturn(-1);

        // Act + Assert: giá trị phí âm bị SUT từ chối.
        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.quote("REMOTE", 4));
        assertEquals("Negative delivery fee", error.getMessage());

        // Không được phát báo giá có phí không hợp lệ.
        verifyNoInteractions(publisher);
    }

    @Test
    void canInspectCombinedConditionsOnPublishedObject() {
        // Arrange: điều kiện chính xác đủ rõ, không cần AdditionalMatchers.
        when(rates.feeFor("INNER", 2)).thenReturn(25_000);

        // Act
        Quote actual = sut.quote("INNER", 2);
        assertEquals(new Quote("INNER", 2, 25_000), actual);

        // Assert: khi mục tiêu là quy tắc trên nhiều trường một object.
        verify(publisher).publish(argThat(q ->
                q != null
                && "INNER".equals(q.zone())
                && q.weightKg() >= 1
                && q.weightKg() <= 3
                && q.feeVnd() == 25_000));
    }
}
```

**Giải thích ba ca kiểm thử:**

1. **Ca 1:** `or(eq("INNER"), eq("NEAR"))` khớp vùng `INNER`; `and(geq(1), leq(3))` khớp 2. Mockito trả phí `25_000` và SUT thực hiện đúng logic thật. Kết quả được so sánh bằng `record Quote`, vốn có `equals` theo các trường.
2. **Ca 2:** `not(eq("BLOCKED"))` khớp `REMOTE` và `gt(3)` khớp khối lượng 4. Test kiểm tra SUT ném lỗi khi nhận phí âm và không gọi publisher. Đây là yêu cầu nghiệp vụ: không xuất bản báo giá sai.
3. **Ca 3:** `argThat` phù hợp khi một **đối tượng duy nhất** có nhiều trường cần kiểm tra đồng thời. Lambda trả boolean và kiểm tra `q != null` trước khi đọc các trường. Khi biết chính xác toàn bộ `Quote` và có `equals` hợp lý, `verify(publisher).publish(new Quote(...))` đơn giản và mạnh hơn.

Các matcher ở đây là công cụ **thiết lập phản hồi của collaborator** hoặc **xác minh hành vi quan trọng**. Chúng không phải mục tiêu tự thân của test; mục tiêu vẫn là chứng minh `ShippingQuoteService` trả báo giá đúng và chặn tác dụng phụ sai.

## 5. Kết hợp nhiều matcher đúng luật của Mockito

### Quy tắc: đã dùng matcher cho một đối số, mọi đối số trong cùng lời gọi cũng phải dùng matcher

Khi dùng matcher trong một lời gọi stubbing hoặc verification, **các vị trí tham số còn lại của chính lời gọi đó** cũng phải được cung cấp qua matcher:

```java
// ĐÚNG: cả hai tham số của feeFor đều có matcher.
when(rates.feeFor(eq("INNER"), and(geq(1), leq(3))))
    .thenReturn(25_000);

// ĐÚNG: không có matcher, dùng toàn bộ giá trị cụ thể.
when(rates.feeFor("INNER", 2)).thenReturn(25_000);

// SAI: trộn literal "INNER" với matcher cho đối số thứ hai.
// when(rates.feeFor("INNER", and(geq(1), leq(3))))
//     .thenReturn(25_000);
```

Ví dụ sai có thể gây `InvalidUseOfMatchersException`. Sửa bằng cách bọc giá trị cố định vào `eq("INNER")`. Quy tắc này cũng áp dụng với `verify`:

```java
// Giả sử SUT đã gọi rates.feeFor("INNER", 2).
verify(rates).feeFor(eq("INNER"), and(geq(1), leq(3)));
```

Tuy nhiên, nếu đối số chính xác đã biết và quan trọng, `verify(rates).feeFor("INNER", 2)` thường rõ hơn việc chấp nhận cả 1, 2 và 3.

### Một matcher được kết hợp chỉ tính cho một vị trí tham số

Biểu thức `and(geq(1), leq(3))` kết hợp hai matcher con thành điều kiện của **một đối số** trong `feeFor`. Không phải vì nó chứa hai lời gọi `geq` và `leq` mà Java cần thêm một tham số cho `feeFor`.

Đừng tự tính toán boolean bằng toán tử Java như `geq(1) && leq(3)`: các API matcher trả giá trị đại diện chứ không trả đối tượng `Predicate` hay kết quả so sánh thật. Việc ghép matcher phải dùng `AdditionalMatchers.and/or/not` hoặc `ArgumentMatchers.argThat` với một predicate có kiểu phù hợp.

## 6. Khi điều kiện quá phức tạp: chọn `argThat` hoặc chia bài test

`and`, `or` và `not` thường rất dễ đọc nếu điều kiện là “khoảng số”, “một trong vài lựa chọn” hoặc “không bằng X”. Nhưng khi cần nhiều trường liên quan nhau trong **một object**, `argThat` có thể dễ hiểu hơn:

```java
verify(publisher).publish(argThat(q ->
        q != null
        && q.zone().startsWith("IN")
        && q.weightKg() >= 1
        && q.feeVnd() >= 0));
```

Nếu muốn kiểm tra quan hệ **giữa hai đối số khác vị trí** (ví dụ giá tiền phải lớn hơn một ngưỡng phụ thuộc vào số lượng), không thể viết một `and(...)` đơn giản để tham chiếu cả hai đối số. Một lựa chọn là `ArgumentCaptor` bắt các đối số sau lời gọi và assert mối quan hệ:

```java
// Giả sử PricingGateway gửi report(int quantity, long totalVnd).
// Đoạn minh họa, cần các mock và lời gọi SUT tương ứng.
ArgumentCaptor<Integer> quantityCaptor =
        ArgumentCaptor.forClass(Integer.class);
ArgumentCaptor<Long> amountCaptor =
        ArgumentCaptor.forClass(Long.class);

verify(pricingGateway).report(
        quantityCaptor.capture(),
        amountCaptor.capture());

int quantity = quantityCaptor.getValue();
long amountVnd = amountCaptor.getValue();
assertEquals(quantity * 10_000L, amountVnd);
```

`ArgumentCaptor` kiểm tra giá trị thực SUT đã gửi sau khi chạy, nên phù hợp với assertion quan hệ giữa nhiều tham số; ở ví dụ này `PricingGateway`, `report` và hai biến `capture` cần được khai báo trong test của ứng dụng thực tế. Khi giá trị có thể tính chính xác ngay, một `verify` với đối số cụ thể còn đơn giản hơn.

**Không nên biến một ca test thành bài toán logic quá lớn.** Nếu biểu thức `and(or(...), not(...))` lồng nhiều tầng khó hiểu, hãy cân nhắc tách kịch bản nghiệp vụ, đặt tên rõ cho test, hoặc dùng `argThat` với một điều kiện dễ đọc.

## 7. Những góc cạnh dễ gây hiểu lầm

### 7.1. `not(eq("BLOCKED"))` có thể bao gồm cả `null`

Phủ định một giá trị chỉ nói rằng đối số **không bằng** giá trị ấy. Nó không tự cam kết đối số khác `null`. Trong ví dụ, SUT chủ động từ chối `zone == null` trước khi gọi `rates`. Nếu kiểm thử trực tiếp collaborator và muốn kết hợp “khác null” với “khác `BLOCKED`”, `argThat` có thể thể hiện rõ cả hai:

```java
// Giả sử gateway.validateZone(String zone) được SUT gọi.
verify(gateway).validateZone(argThat(zone ->
        zone != null && !zone.equals("BLOCKED")));
```

`ArgumentMatchers.anyString()` cũng không khớp `null` trong các phiên bản Mockito hiện đại. Khi `null` là một trường hợp hợp lệ của hợp đồng, cần matcher thích hợp như `isNull()` hoặc `nullable(String.class)`.

### 7.2. Khoảng biên mở và biên đóng dễ lệch một đơn vị

`and(gt(1), lt(3))` chỉ khớp giá trị số nguyên **2**, không khớp 1 hoặc 3. `and(geq(1), leq(3))` khớp cả ba số 1, 2, 3. Nếu nghiệp vụ có ngưỡng áp dụng phí, hãy viết test với các giá trị **tại biên** và **ngay bên ngoài biên** (0, 1, 3, 4), thay vì chỉ chạy một giá trị giữa khoảng rồi coi như đã bảo đảm mọi biên.

### 7.3. Matcher quá rộng có thể che lỗi

`verify(payment).charge(anyString(), and(gt(0L), lt(1_000_000L)))` có thể pass dù SUT thu sai khách hàng hoặc sai số tiền. Với thanh toán, đúng người và đúng khoản tiền thường là hợp đồng; nên kiểm tra cụ thể `verify(payment).charge("C-01", 300_000L)`. Matcher khoảng có ích khi **nhiều giá trị đều được chấp nhận** và sự linh hoạt đó là ý định của test.

### 7.4. Stubbing chồng lấn gây khó hiểu

Giả sử cùng một mock có hai cấu hình khớp lời gọi `feeFor("INNER", 2)`, một cấu hình cho khoảng `[1, 3]` và một cấu hình khác dùng matcher rất rộng. Kết quả phụ thuộc quy tắc ưu tiên stubbing và thứ tự cấu hình, khiến bài test khó đọc. Hãy chọn một phản hồi có chủ đích cho một ca test, hoặc chia kịch bản ra những test độc lập. Tránh cấu hình nhiều stub chỉ để “bao phủ mọi trường hợp”.

### 7.5. `cmpEq` và `aryEq` mang ngữ nghĩa riêng

`AdditionalMatchers` còn có các matcher chuyên biệt:

```java
// Minh họa: BigDecimal có thể cùng giá trị số nhưng khác scale.
// Khi hợp đồng so sánh theo compareTo, cmpEq là lựa chọn phù hợp.
verify(billingGateway).charge(
        org.mockito.AdditionalMatchers.cmpEq(
                new java.math.BigDecimal("10.0")));

// Minh họa: so khớp nội dung mảng thay vì đồng nhất tham chiếu.
verify(reportGateway).submit(
        org.mockito.AdditionalMatchers.aryEq(new int[]{1, 2, 3}));
```

Hai đoạn trên giả định SUT đã gọi các mock với chữ ký `charge(BigDecimal)` và `submit(int[])` tương ứng; chúng minh họa API, không phải một test độc lập. `cmpEq` sử dụng so sánh qua `Comparable.compareTo`: `BigDecimal("10.0")` và `BigDecimal("10.00")` có thể được xem là tương đương số học dù `equals` khác nhau vì `scale`. `aryEq` phù hợp khi cần so sánh nội dung mảng.

Đây là các matcher của **thư viện Mockito**, không phải thuật toán kiểm thử nghiệp vụ. Hãy chọn phép so sánh theo đúng hợp đồng của SUT.

## 8. Tự luyện tập

**Bài 1.** Một stub cần khớp vùng `"INNER"` hoặc `"NEAR"`, khối lượng từ **2 đến 5 kg bao gồm hai biên**. Viết biểu thức matcher.

**Gợi ý đáp án:**

```java
when(rates.feeFor(
        or(eq("INNER"), eq("NEAR")),
        and(geq(2), leq(5))))
    .thenReturn(30_000);
```

**Bài 2.** `and(gt(2), lt(5))` khớp số nguyên nào trong các giá trị 2, 3, 4, 5?

**Đáp án:** Chỉ khớp 3 và 4. `gt` và `lt` đều là biên mở.

**Bài 3.** Vì sao câu lệnh `verify(rates).feeFor("INNER", and(geq(1), leq(3)))` sai?

**Đáp án:** Trong cùng một invocation, lời gọi có matcher ở tham số thứ hai nhưng tham số đầu lại dùng literal. Sửa thành `verify(rates).feeFor(eq("INNER"), and(geq(1), leq(3)))` hoặc dùng hai giá trị cụ thể nếu đã biết chính xác.

**Bài 4.** SUT gọi cổng thu tiền với mã khách hàng và số tiền. Khi nào nên dùng `verify(payment).charge("C-01", 300_000L)` thay vì `verify(payment).charge(anyString(), and(gt(0L), lt(1_000_000L)))`?

**Đáp án:** Khi hợp đồng cần thu đúng `C-01` với đúng 300.000 VND. Điều kiện quá rộng sẽ không phát hiện nhiều sai sót có hậu quả nghiêm trọng.

**Bài 5.** Muốn xác minh một sự kiện có `zone() != null`, `weightKg()` trong `[1, 3]` và `feeVnd() >= 0`, nên chọn gì?

**Đáp án:** `argThat(event -> event != null && ...)` phù hợp cho một đối tượng có nhiều trường. Nếu biết trước đúng toàn bộ sự kiện và có `equals` đáng tin cậy, so sánh bằng giá trị cụ thể còn dễ hiểu hơn.

**Bài 6.** `not(eq("BLOCKED"))` có đủ để yêu cầu đầu vào khác null và khác `BLOCKED` không?

**Đáp án:** Không. Phủ định `eq("BLOCKED")` không biểu diễn điều kiện khác null. Dùng `argThat(zone -> zone != null && !zone.equals("BLOCKED"))` hoặc xác thực null ở SUT.

## Ghi nhớ

**`AdditionalMatchers` giúp biểu diễn điều kiện của từng đối số bằng `and`, `or`, `not` và các phép so sánh `gt/geq/lt/leq`.** Kết hợp chúng với `ArgumentMatchers.eq` khi một lời gọi có nhiều tham số; dùng `argThat` cho quy tắc trên một đối tượng phức tạp và `ArgumentCaptor` khi cần quan sát các giá trị được gửi đi. Quan trọng hơn hết, **matcher phải diễn tả đúng hợp đồng nghiệp vụ**: so sánh chính xác khi cần chính xác, dùng khoảng hoặc điều kiện kết hợp khi thực sự có nhiều giá trị được phép, tránh viết test yếu hoặc mong manh khi refactor.
