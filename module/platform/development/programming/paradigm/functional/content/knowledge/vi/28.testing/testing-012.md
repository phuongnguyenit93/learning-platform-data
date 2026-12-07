# Giữ kiểm thử tập trung hành vi thay vì sao chép chi tiết cài đặt

## 1. Một bộ kiểm thử tốt phải sống sót qua những lần refactor đúng

Trong lập trình hàm, một logic có thể được biểu diễn bằng vòng lặp, `map`/`filter`/`reduce`, một hàm hợp thành, một phép gấp hoặc một collector. Khi những cách biểu diễn này có cùng hành vi theo hợp đồng, việc thay đổi cấu trúc mã không nên khiến hàng trăm bài test không liên quan đồng loạt thất bại.

Tuy nhiên, một bộ test rất dễ bị gắn chặt với **cách hàm được viết**, chẳng hạn:

- Đòi một helper nội bộ phải được gọi chính xác ba lần.
- Khẳng định thuật toán dùng `ArrayList` thay vì `Stream.toList()` dù kiểu collection không thuộc hợp đồng.
- Mock mọi phép tính thuần rồi kiểm tra từng lời gọi `map`, `filter` hoặc repository adapter.
- Dựa vào thứ tự duyệt `HashMap` chưa được cam kết.
- Assert một thread cụ thể đã thực thi lambda trong `parallelStream`.
- Copy lại cùng công thức của production vào mã tính `expected`.

Những test như vậy có thể **đỏ khi refactor đúng** và **xanh khi kết quả nghiệp vụ sai**.

Bài thuộc chương **Kiểm thử** của module **FUNCTIONAL_PROGRAMMING**. Phạm vi chung của module là tư duy lập trình hàm ở mức mô hình ngôn ngữ: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, tác dụng phụ, Functor/Monad và các đánh đổi khi thiết kế phần mềm. Bài này tập trung vào nguyên tắc: **kiểm thử cái hệ thống phải làm, không sao chép các bước implementation tình cờ đang thực hiện**.

Ví dụ dùng Java 17, JUnit Jupiter 5 và một số đoạn minh họa giao tiếp với repository. Chúng ta không cần một thư viện mocking cụ thể để nắm tư duy này.

### Mục tiêu học tập

Sau bài, bạn có thể:

1. Phân biệt hành vi quan sát được với chi tiết cài đặt.
2. Nêu hợp đồng đầu vào, đầu ra, lỗi và tác dụng phụ trước khi chọn assertion.
3. Viết kiểm thử độc lập đối với vòng lặp, Stream và cách chia helper.
4. Chọn oracle từ yêu cầu thay vì copy thuật toán production.
5. Phối hợp test ví dụ, test giá trị biên, property-based testing và metamorphic testing.
6. Sử dụng fake, spy hoặc mock khi **sự tương tác** thực sự thuộc hợp đồng.
7. Xử lý khác biệt giữa hành vi bắt buộc về thứ tự và thứ tự nội bộ không được bảo đảm.
8. Kiểm tra chính xác Optional, Result, immutability và các luật hợp thành.
9. Giảm flaky test khi có đồng hồ, bất đồng bộ, lazy evaluation hoặc parallel Stream.
10. Đánh giá một test: nó phát hiện lỗi nghiệp vụ hay chỉ cản trở refactor?

## 2. “Hành vi” không chỉ là giá trị trả về

Một cách hiểu quá hẹp là “test hành vi = `assertEquals(expected, actual)`”. Với **hàm thuần**, kết quả trả về thường là quan sát chính. Nhưng với một **service có tác dụng phụ**, hợp đồng có thể bao gồm thêm:

| Khía cạnh | Hành vi quan sát được có thể cần giữ |
| --- | --- |
| Giá trị trả về | Đúng DTO, số tiền, trạng thái |
| Kết quả thiếu | `Optional.empty()`, danh sách rỗng, trạng thái NotFound |
| Lỗi | Loại exception, mã lỗi, điều kiện ném |
| Đầu vào | Không sửa collection hoặc object của caller |
| Thứ tự đầu ra | Dòng sớm nhất, thứ tự ưu tiên, danh sách đã sort |
| Lưu trữ | Có lưu hay không, lưu giá trị gì |
| Giao tiếp ngoài | Có phát event, gọi API, gửi thông báo hay không |
| Thứ tự tác dụng phụ | Lưu trước khi phát event, nếu hợp đồng yêu cầu |
| Transaction | Commit/rollback/idempotency theo quy định |
| Thời gian | Deadline, timeout và giới hạn độ trễ nếu là SLO |
| Tài nguyên | Đóng file/stream/connection, tránh leak |

Do đó, “không kiểm thử chi tiết implementation” **không** có nghĩa bỏ qua mọi tương tác. Nó có nghĩa chỉ kiểm tra các tương tác **là một phần của hợp đồng**, không khóa test vào cách service gọi từng helper nội bộ.

### 2.1. Một mô hình để phân loại quan sát

```text
                 INPUT
                   │
                   ▼
              System under test
                   │
        ┌──────────┼──────────┐
        ▼          ▼          ▼
      VALUE       ERROR      EFFECTS
        │          │          │
        └──────────┼──────────┘
                   ▼
            Public contract
                   │
                   ▼
              Assertions
```

Nếu hàm trả đúng tiền nhưng ghi hai bản ghi, test chỉ assert giá trị trả chưa đủ. Nếu một phép biến đổi thuần trả đúng List và không hứa dùng implementation cụ thể, test đòi dùng `ArrayList` lại quá chặt.

## 3. Test black-box và white-box: không phải lựa chọn tuyệt đối

**Black-box testing** chọn input và quan sát output/hành vi qua API công khai mà không cần biết hàm dùng thuật toán gì. **White-box testing** tận dụng hiểu biết về nhánh điều kiện, đường chạy hoặc cấu trúc để chọn test.

Trong thực tế, hai cách **bổ trợ nhau**:

- Đọc code để nhận diện nguy cơ tràn số hoặc trường hợp thiếu dữ liệu là hợp lý.
- Dùng coverage để thấy nhánh chưa được chạy là hợp lý.
- Dùng thông tin về các branch để thiết kế ca biên là hợp lý.
- Nhưng assertion cuối nên kiểm tra **quy tắc phải được giữ**, không phải “đã đi qua dòng số 42”.

Một bộ test tốt có thể được **thiết kế nhờ biết implementation** nhưng vẫn **phát biểu bằng ngôn ngữ hợp đồng**.

### 3.1. Dấu hiệu test quá gắn implementation

Hãy tự hỏi: “Nếu thay vòng lặp bằng một phép gấp **đúng về kết quả**, test nào sẽ phải sửa?”. Nếu câu trả lời là “phải sửa mọi test do cách gọi helper thay đổi”, test có thể đang quá gắn chi tiết.

Ngược lại, nếu thay cách tính mà làm mất một trường hợp lỗi, test **nên thất bại**. Đó chính là nhiệm vụ của test.

## 4. Ví dụ xuyên suốt: hợp đồng báo giá đơn hàng

Ta cần tính báo giá cho các dòng hàng:

- Số lượng mỗi dòng phải **dương**.
- Đơn giá theo VND nguyên phải **không âm**.
- Mỗi dòng góp `quantity × unitPriceVnd`.
- Tổng không được vượt phạm vi `long`: nếu phép nhân/cộng tràn, ném `ArithmeticException`.
- Khách VIP được giảm **10% tổng**, làm tròn xuống theo phép chia nguyên.
- Đơn rỗng được chấp nhận và trả mọi giá trị bằng 0.
- Hàm **không sửa** đầu vào.
- Với đầu vào hợp lệ, cùng dữ liệu và cờ VIP cho cùng Quote.

Đây là hợp đồng của **ví dụ học tập**, không phải tuyên bố quy tắc chiết khấu thực tế của doanh nghiệp.

### 4.1. Các kiểu dữ liệu Java 17

```java
import java.util.List;
import java.util.Objects;

record OrderLine(
    String sku,
    int quantity,
    long unitPriceVnd
) {}

record Quote(
    long subtotalVnd,
    long discountVnd,
    long totalVnd
) {}
```

`record` có equality theo component, thuận tiện để so kết quả **theo nội dung**.

### 4.2. Bản triển khai A bằng vòng lặp

```java
final class Pricing {
    private Pricing() {}

    static Quote quote(List<OrderLine> lines, boolean vip) {
        Objects.requireNonNull(lines, "lines");

        long subtotal = 0L;

        for (OrderLine line : lines) {
            Objects.requireNonNull(line, "line");

            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            if (line.unitPriceVnd() < 0) {
                throw new IllegalArgumentException(
                    "unit price must be nonnegative"
                );
            }

            long amount = Math.multiplyExact(
                (long) line.quantity(),
                line.unitPriceVnd()
            );

            subtotal = Math.addExact(subtotal, amount);
        }

        long discount = vip ? subtotal / 10L : 0L;

        return new Quote(
            subtotal,
            discount,
            subtotal - discount
        );
    }
}
```

Biến `subtotal` có thể thay đổi trong phạm vi phương thức, nhưng không có tham chiếu nào đến nó thoát ra ngoài. Với input ổn định, không có I/O và không sửa dữ liệu caller, đây là một **phép tính xác định, không có hiệu ứng bên ngoài** trên miền đã nêu.

### 4.3. Định nghĩa “đúng” của bài

Ví dụ với hai dòng:

```text
BOOK: quantity 2 × price 101 = 202
PEN:  quantity 1 × price 10  = 10

subtotal = 212
VIP discount = floor(212 / 10) = 21
total = 191
```

Ta có một oracle bằng **phép tính tay**. Nó không phụ thuộc vào việc production dùng loop hay Stream.

## 5. Viết test từ hợp đồng, không từ các bước tính nội bộ

Với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class PricingTest {
    @Test
    void vipQuoteUsesSubtotalAndFloorDiscount() {
        Quote result = Pricing.quote(
            List.of(
                new OrderLine("BOOK", 2, 101L),
                new OrderLine("PEN", 1, 10L)
            ),
            true
        );

        assertEquals(
            new Quote(212L, 21L, 191L),
            result
        );
    }

    @Test
    void regularCustomerReceivesNoDiscount() {
        Quote result = Pricing.quote(
            List.of(new OrderLine("BOOK", 2, 101L)),
            false
        );

        assertEquals(
            new Quote(202L, 0L, 202L),
            result
        );
    }

    @Test
    void emptyOrderHasZeroQuote() {
        assertEquals(
            new Quote(0L, 0L, 0L),
            Pricing.quote(List.of(), true)
        );
    }
}
```

Các test trên không quan tâm implementation dùng:

- `for` hay `reduce`.
- Một accumulator mutable cục bộ hay một record trung gian.
- Helper `lineAmount` hay biểu thức trực tiếp.
- Stream tuần tự hay một cách tính khác bảo toàn semantics.

Chúng quan tâm đến **Quote phải đúng**.

### 5.1. Nên test cả trường hợp thất bại

```java
@Test
void rejectsZeroQuantity() {
    var lines = List.of(
        new OrderLine("BOOK", 0, 100L)
    );

    var error = assertThrows(
        IllegalArgumentException.class,
        () -> Pricing.quote(lines, false)
    );

    assertEquals(
        "quantity must be positive",
        error.getMessage()
    );
}
```

Ở đây thông điệp exception được kiểm tra vì **hợp đồng ví dụ đã chọn rõ message**. Nếu message không phải một phần API, assert cứng từng ký tự có thể biến test thành rào cản không cần thiết; nên ưu tiên **mã lỗi có cấu trúc** hoặc loại lỗi và thông tin quan trọng.

## 6. Ví dụ về test quá gắn chi tiết: mock từng lần gọi helper

Giả sử ta đưa phép tính dòng hàng qua một interface:

```java
@FunctionalInterface
interface LineAmount {
    long calculate(OrderLine line);
}
```

Một test rất dễ trở thành:

```java
// Pseudo-code kiểu mocking; không phụ thuộc một thư viện cụ thể.
//
// verify(lineAmount).calculate(lines.get(0));
// verify(lineAmount).calculate(lines.get(1));
// verify(lineAmount, times(2)).calculate(any());
// verifyNoMoreInteractions(lineAmount);
```

Test này trả lời câu hỏi **“service đã gọi helper bao nhiêu lần?”**, chứ chưa trả lời “báo giá có đúng không?”. Nếu refactor một phép tính thuần để tính trực tiếp `quantity × unitPrice`, test có thể đỏ dù Quote vẫn đúng.

### 6.1. Khi nào số lần gọi lại thuộc hành vi?

Nếu interface là **cổng thanh toán bên ngoài** tính phí theo từng request, số lần gọi có thể ảnh hưởng hóa đơn và giao dịch; khi đó count có ý nghĩa nghiệp vụ.

Ngược lại, nếu interface chỉ là helper nhân hai số, việc gọi một hay hai lần là chi tiết nội bộ **trừ khi hiệu năng hoặc số lần tính toán là yêu cầu cụ thể**.

**Quy tắc:** Không cấm mocking, mà yêu cầu **giải thích vì sao interaction được assert thuộc hợp đồng**.

## 7. Refactor vòng lặp sang Stream: test đúng phải không đổi

Một phiên bản khác có thể tách validation và mapping:

```java
static long amountOf(OrderLine line) {
    Objects.requireNonNull(line, "line");

    if (line.quantity() <= 0) {
        throw new IllegalArgumentException(
            "quantity must be positive"
        );
    }

    if (line.unitPriceVnd() < 0) {
        throw new IllegalArgumentException(
            "unit price must be nonnegative"
        );
    }

    return Math.multiplyExact(
        (long) line.quantity(),
        line.unitPriceVnd()
    );
}

static Quote quoteWithStream(
    List<OrderLine> lines,
    boolean vip
) {
    Objects.requireNonNull(lines, "lines");

    long subtotal = lines.stream()
        .mapToLong(Pricing::amountOf)
        .reduce(0L, Math::addExact);

    long discount = vip ? subtotal / 10L : 0L;

    return new Quote(
        subtotal,
        discount,
        subtotal - discount
    );
}
```

Đây là ví dụ dùng `Pricing::amountOf` nếu hai phương thức nằm trong cùng lớp `Pricing`. Nếu đặt ở lớp khác, dùng tên lớp tương ứng.

Trong pipeline **tuần tự**, thứ tự duyệt List và các phép tính số học đã chọn có thể phản ánh cùng hợp đồng như vòng lặp. Nhưng cần đặc biệt thận trọng khi:

- Đổi sang `parallelStream`: vị trí lỗi đầu tiên và thứ tự gộp có thể khác.
- Có exception trên nhiều phần tử và yêu cầu **lỗi nào xuất hiện trước**.
- Dữ liệu có mutable alias hoặc nguồn bị thay đổi đồng thời.
- Hàm mapper/validator chứa I/O hoặc đọc clock.
- Thay `reduce(0L, Math::addExact)` bằng `sum()`: mất chính sách phát hiện tràn.

Bộ test nên **bắt sự khác biệt có ý nghĩa**, chứ không yêu cầu mọi phiên bản có cùng đồ thị lời gọi helper.

## 8. Tương đương giá trị chưa đủ: test input không bị sửa

Một phép tính gọi là “thuần” trong ứng dụng thường có ít nhất hai yêu cầu:

1. Kết quả chỉ phụ thuộc dữ liệu đầu vào ổn định.
2. Không thay đổi trạng thái quan sát được của caller.

```java
import java.util.ArrayList;
import java.util.List;

@Test
void quoteDoesNotMutateCallerList() {
    List<OrderLine> lines = new ArrayList<>(
        List.of(
            new OrderLine("A", 2, 10L),
            new OrderLine("B", 1, 5L)
        )
    );

    List<OrderLine> before = List.copyOf(lines);

    Pricing.quote(lines, false);

    assertEquals(before, lines);
}
```

Test này **bảo vệ một phần hành vi**: thứ tự, số phần tử và nội dung List không đổi.

Nhưng đừng suy từ test này rằng mọi object lồng bên trong đều immutable. Nếu phần tử là entity mutable, List.copyOf chỉ sao chép cấu trúc, không deep copy. Khi tính bất biến sâu là hợp đồng, phải thử cả việc sửa field của phần tử hoặc dùng value snapshot.

### 8.1. Identity và equality là hai câu hỏi khác

`assertEquals` so sánh theo `equals`; `assertSame` đòi đúng **cùng instance**.

Với hàm thuần trả record giá trị, equality thường đủ. Với một API OOP cũ cam kết cập nhật **chính object được truyền vào**, identity/mutation có thể là hành vi thật, không phải chi tiết cần bỏ qua.

## 9. Không sao chép công thức production để tính expected

Một anti-pattern:

```java
long subtotal = lines.stream()
    .mapToLong(line ->
        line.quantity() * line.unitPriceVnd())
    .sum();

long expectedDiscount =
    vip ? subtotal / 10 : 0;

assertEquals(
    expectedDiscount,
    Pricing.quote(lines, vip).discountVnd()
);
```

Nếu production sai ở phép nhân hoặc chính sách overflow và test copy cùng logic, hai phía có thể **sai giống nhau**. Khi một tính toán phức tạp thực sự cần oracle thuật toán, hãy tách nó thành **implementation tham chiếu độc lập**, dùng kiểu số chính xác hơn hoặc dữ liệu được tính tay.

### 9.1. Bảng expected tính tay

```text
Input: one line, qty=1, price=9, VIP
Expected: subtotal=9, discount=0, total=9

Input: one line, qty=1, price=10, VIP
Expected: subtotal=10, discount=1, total=9

Input: two lines, (2×101) and (1×10), VIP
Expected: subtotal=212, discount=21, total=191
```

Các ca **9/10/11** gần ranh giới chia nguyên có sức phát hiện tốt hơn chỉ test số tròn `1000`.

### 9.2. Oracle bằng BigInteger có điều kiện

Nếu production dùng `long` và cấm overflow, test có thể dùng `BigInteger` để xác định **miền nào phải trả bình thường** và miền nào phải ném `ArithmeticException`. Nhưng cần tránh lặp lại nguyên xi chính sách làm tròn sai của production; sử dụng thêm những giá trị có đáp án tính tay rõ.

## 10. Phân hoạch miền dữ liệu dẫn tới test có hành vi rõ

Thay vì suy ra test từ từng dòng `if`, hãy bắt đầu từ contract:

| Chiều | Lớp dữ liệu | Hành vi |
| --- | --- | --- |
| Số lượng | `<=0` | Từ chối |
| Số lượng | `>=1` | Tiếp tục tính nếu giá hợp lệ |
| Đơn giá | `<0` | Từ chối |
| Đơn giá | `=0` | Thành tiền 0 |
| Đơn giá | `>0` | Thành tiền dương nếu không tràn |
| VIP | `true` | Giảm 10% floor |
| VIP | `false` | Không giảm |
| Dòng hàng | Rỗng | Quote bằng 0 |
| Dòng hàng | Một dòng | Đúng lượng×giá |
| Dòng hàng | Nhiều dòng | Đúng tổng |
| Phép nhân/tổng | Có overflow | `ArithmeticException` |

Test **giá trị biên** cho điều kiện `quantity > 0` là `0` và `1`, không phải một loạt `5,6,7` cùng lớp tương đương.

### 10.1. Kiểm thử tại biên overflow

```java
@Test
void acceptsLastSafePriceForTwoUnits() {
    long price = Long.MAX_VALUE / 2;

    Quote quote = Pricing.quote(
        List.of(new OrderLine("A", 2, price)),
        false
    );

    assertEquals(price * 2, quote.totalVnd());
}

@Test
void rejectsPriceImmediatelyAboveSafeBoundary() {
    long price = Long.MAX_VALUE / 2 + 1;

    assertThrows(
        ArithmeticException.class,
        () -> Pricing.quote(
            List.of(new OrderLine("A", 2, price)),
            false
        )
    );
}
```

Test này bảo vệ **hợp đồng cấm tràn số**, không buộc implementation phải gọi `Math.multiplyExact` cụ thể. Một implementation dùng `BigInteger` và kiểm tra miền trước khi chuyển về `long` cũng có thể pass.

## 11. Test tham số hóa mô tả bảng quyết định, không mô tả branch ID

JUnit Jupiter hỗ trợ `@ParameterizedTest`:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

@ParameterizedTest
@CsvSource({
    "9,  0, 9",
    "10, 1, 9",
    "11, 1, 10",
    "99, 9, 90",
    "100,10,90",
    "101,10,91"
})
void vipDiscountUsesFloorDivision(
    long unitPrice,
    long expectedDiscount,
    long expectedTotal
) {
    Quote quote = Pricing.quote(
        List.of(new OrderLine("A", 1, unitPrice)),
        true
    );

    assertEquals(expectedDiscount, quote.discountVnd());
    assertEquals(expectedTotal, quote.totalVnd());
}
```

Test diễn đạt quan hệ **giữa đầu vào, kết quả**. Nó không cần biết implementation có câu lệnh `vip ? subtotal / 10L : 0L` hay một helper `vipDiscount`.

### 11.1. Một test không nên gộp quá nhiều mục tiêu

Nếu một phương thức test vừa kiểm tra chính sách VIP, vừa kiểm tra exception null, vừa kiểm tra rằng repository không được gọi, khi thất bại sẽ khó xác định hợp đồng nào bị phá.

Hãy chia theo **hành vi có tên**: `returnsZeroForEmptyOrder`, `rejectsNegativePrice`, `doesNotPersistInvalidOrder`.

## 12. Property-based testing: luật kết quả thay vì chi tiết thực thi

Một tập vài test ví dụ không bao phủ mọi cách kết hợp dữ liệu. Ta có thể định nghĩa property:

Với mọi List hợp lệ mà các phép nhân/tổng không overflow:

```text
subtotal >= 0
0 <= discount <= subtotal
total = subtotal - discount

Nếu vip=false:
    discount = 0
    total = subtotal

Nếu vip=true:
    discount = floor(subtotal / 10)
```

Property không cần biết có mấy helper, mấy accumulator, cách pipeline chia phần tử hay sự tồn tại của một class cụ thể.

### 12.1. Không quên tiền điều kiện

Nếu sinh input có `quantity = 0` hoặc giá âm, hàm không trả Quote mà ném exception. Generator/property phải:

- Giới hạn vào **miền hợp lệ** để kiểm tra invariant kết quả; hoặc
- Có property khác khẳng định input ngoài miền bị từ chối đúng.

Nếu không, test báo lỗi do test generator sai miền chứ không phải implementation sai.

### 12.2. Không dùng property quá yếu

`subtotal >= 0` có thể đúng cho nhiều implementation sai. Một bug luôn trả subtotal = 0 cũng thỏa điều kiện. Vì vậy property cần được kết hợp với:

- Các example test có expected chính xác.
- Các giá trị biên.
- Các quan hệ độc lập như cộng thêm một dòng có doanh thu xác định.
- Một oracle số học khác cho trường hợp tổng hợp.

## 13. Metamorphic testing: kiểm tra quan hệ giữa nhiều lời gọi

Một *metamorphic relation* là điều phải đúng khi biến đổi input theo cách đã biết.

Nếu đơn giá không âm, dữ liệu hợp lệ và không tràn, việc nối hai danh sách có thể cho:

```text
subtotal(xs ++ ys)
    =
subtotal(xs) + subtotal(ys)
```

Ví dụ:

```java
List<OrderLine> left = List.of(
    new OrderLine("A", 2, 10L)
);

List<OrderLine> right = List.of(
    new OrderLine("B", 3, 5L)
);

long combined = Pricing.quote(
    List.of(
        new OrderLine("A", 2, 10L),
        new OrderLine("B", 3, 5L)
    ),
    false
).subtotalVnd();

long separate =
    Pricing.quote(left, false).subtotalVnd()
    + Pricing.quote(right, false).subtotalVnd();

assertEquals(separate, combined);
```

### 13.1. Không suy luật cộng cho mọi thành phần

`discount(xs ++ ys)` **không nhất thiết** bằng `discount(xs) + discount(ys)` do làm tròn xuống theo **tổng**. Ví dụ hai dòng mỗi dòng 9 VND:

```text
discount(9 + 9) = floor(18 / 10) = 1
discount(9) + discount(9) = 0 + 0 = 0
```

Đây là tình huống một luật “nghe có vẻ hợp lý” lại sai về hợp đồng. Test theo luật sai có thể ép production đi ngược nghiệp vụ.

### 13.2. Hoán vị thứ tự có luôn bảo toàn hành vi?

Với **mọi dòng đều hợp lệ**, tiền không tràn và chỉ xét Quote, hoán vị dòng không làm đổi tổng. Nhưng nếu có nhiều dòng lỗi, **lỗi nào được ném trước** có thể phụ thuộc thứ tự. Nếu service còn audit từng dòng, thứ tự hiệu ứng cũng có thể thay đổi.

Phát biểu property cần ghi rõ **tập quan sát và tiền điều kiện**.

## 14. Kiểm thử luật Functor/Monad từ kết quả, không từ cách gọi callback

Functional Programming dùng các quy luật để suy luận về phép biến đổi. Với `Optional<T>` và callback thuần, tổng, tuân chính sách non-null:

**Identity của `map`**:

```text
m.map(identity) = m
```

**Composition của `map`**:

```text
m.map(f).map(g)
    =
m.map(x -> g(f(x)))
```

**Associativity của `flatMap`**:

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

Test có thể so `Optional` bằng `equals`, không đòi callback đã chạy qua một helper nội bộ cụ thể.

### 14.1. Kiểm tra Some và None

```java
import java.util.Optional;
import java.util.function.Function;

Optional<Integer> some = Optional.of(4);
Optional<Integer> none = Optional.empty();

assertEquals(
    some,
    some.map(Function.identity())
);

assertEquals(
    none,
    none.map(Function.identity())
);
```

Với `flatMap`, nên có trường hợp callback trả Some **và** None; nếu chỉ test tất cả bước thành công, bộ test có thể bỏ sót lỗi giữ lại ngữ cảnh thất bại.

### 14.2. Điều kiện của luật không được bị bỏ qua

`Optional.map` chuyển kết quả mapper `null` thành empty, còn `flatMap` từ chối callback trả `null`. Các phép toán trên callback có side effect hoặc nullable có thể không thỏa luật theo mọi kiểu quan sát. Vì vậy property test nên sinh **hàm thuần, xác định, tuân hợp đồng null**; không suy rộng luật trừu tượng sang callback Java tùy ý.

## 15. Thế nào là mock hợp lý trong Functional Core / Imperative Shell?

Một hệ thống có thể tách:

```text
Request
   │
   ▼
Imperative shell
   │ load records
   ▼
Functional core
   │ calculate / validate
   ▼
Result / Quote
   │
   ▼
Imperative shell
   │ persist / emit
   ▼
External effects
```

Với **functional core**, dùng input/output test trực tiếp thường nhanh và rõ. Với **imperative shell**, một fake repository hoặc fake publisher có thể giúp kiểm tra **tác dụng phụ cần thiết** mà không gọi hệ thống bên ngoài.

### 15.1. Đừng mock những gì đã là giá trị

Nếu core chỉ nhận `List<OrderLine>`, không cần mock `List` hoặc fake từng getter `OrderLine::quantity`. Dùng record/value object thật giúp test khớp mô hình dữ liệu.

### 15.2. Mocks có thể làm test chặt quá mức

Ví dụ:

```text
verify(repository).find(...)
verify(mapper).toDomain(...)
verify(calculator).calculate(...)
verify(mapper).toDto(...)
verify(publisher).send(...)
```

Nếu chỉ `repository` và `publisher` là cổng có hiệu ứng, việc verify từng mapper/calculator nội bộ khiến test khóa chặt sơ đồ gọi hiện tại. Refactor hợp lệ như gộp hai mapper hoặc bỏ một helper sẽ làm test thất bại vô ích.

**Hướng tốt hơn:** Test core bằng kết quả và test shell bằng **trạng thái quan sát được ở các cổng hiệu ứng**.

## 16. Ví dụ service có effect: đúng cái gì thì kiểm tra cái đó

Giả sử hệ thống cần lưu báo giá và phát một sự kiện sau khi lưu:

```java
interface QuoteStore {
    void save(String orderId, Quote quote);
}

interface QuoteEvents {
    void quoted(String orderId, Quote quote);
}

final class CheckoutService {
    private final QuoteStore store;
    private final QuoteEvents events;

    CheckoutService(
        QuoteStore store,
        QuoteEvents events
    ) {
        this.store = java.util.Objects.requireNonNull(store);
        this.events = java.util.Objects.requireNonNull(events);
    }

    Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        java.util.Objects.requireNonNull(orderId, "orderId");

        Quote quote = Pricing.quote(lines, vip);
        store.save(orderId, quote);
        events.quoted(orderId, quote);

        return quote;
    }
}
```

Hợp đồng cần giữ:

- Khi input hợp lệ, lưu **một Quote đúng**.
- Gửi một sự kiện chứa Quote đó **sau** khi lưu.
- Nếu tính Quote thất bại, **không gọi** cả hai cổng.
- Nếu store thất bại trước khi return, **không gọi** events.
- Nếu phát event thất bại, service có thể đã gọi store; contract cần nói rõ cách transaction/outbox xử lý ở hệ thống thực.

### 16.1. Fake ghi lại trace

```java
import java.util.ArrayList;
import java.util.List;

@Test
void savesBeforePublishingOneCorrectQuote() {
    List<String> trace = new ArrayList<>();

    QuoteStore store = (id, quote) ->
        trace.add("saved:" + id + ":" + quote.totalVnd());

    QuoteEvents events = (id, quote) ->
        trace.add("event:" + id + ":" + quote.totalVnd());

    CheckoutService service =
        new CheckoutService(store, events);

    Quote actual = service.checkout(
        "O-1",
        List.of(new OrderLine("A", 1, 100L)),
        true
    );

    assertEquals(
        new Quote(100L, 10L, 90L),
        actual
    );

    assertEquals(
        List.of(
            "saved:O-1:90",
            "event:O-1:90"
        ),
        trace
    );
}
```

Test không yêu cầu core dùng `reduce` hay `for`. Nó chỉ yêu cầu **trace của hai hiệu ứng** theo thứ tự đã cam kết.

### 16.2. Vì sao thứ tự ở đây không phải chi tiết nội bộ?

Nếu sự kiện được phát trước khi dữ liệu lưu, consumer có thể đọc một báo giá chưa tồn tại. Khi yêu cầu nghiệp vụ nói “lưu thành công rồi mới thông báo”, thứ tự này thuộc contract, nên test **nên thất bại** nếu bị đảo.

Không phải mọi thứ tự đều quan trọng. Nếu hai metric độc lập không có ràng buộc thứ tự, test quá chặt vào thứ tự ghi metric có thể gây brittleness.

## 17. Kiểm thử lỗi hiệu ứng: đừng chỉ test happy path

Một fake store có thể ném lỗi:

```java
@Test
void storeFailurePreventsPublishing() {
    List<String> trace = new ArrayList<>();

    QuoteStore store = (id, quote) -> {
        trace.add("save");
        throw new IllegalStateException("database unavailable");
    };

    QuoteEvents events = (id, quote) ->
        trace.add("event");

    CheckoutService service =
        new CheckoutService(store, events);

    assertThrows(
        IllegalStateException.class,
        () -> service.checkout(
            "O-2",
            List.of(new OrderLine("A", 1, 10L)),
            false
        )
    );

    assertEquals(List.of("save"), trace);
}
```

Một test khác nên kiểm tra trường hợp tính Quote thất bại:

```java
@Test
void invalidInputNeverReachesEffects() {
    List<String> trace = new ArrayList<>();

    QuoteStore store = (id, quote) ->
        trace.add("save");

    QuoteEvents events = (id, quote) ->
        trace.add("event");

    CheckoutService service =
        new CheckoutService(store, events);

    assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(
            "O-3",
            List.of(new OrderLine("A", 0, 10L)),
            false
        )
    );

    assertEquals(List.of(), trace);
}
```

### 17.1. Giới hạn của fake

Fake ghi trace chứng minh **thứ tự gọi theo code**, không chứng minh transaction DB thật đã commit, rollback hay event broker đã giao tin. Nếu các điều đó thuộc contract, bổ sung **integration test** với database/broker/test environment thích hợp.

Đừng xem “mock verification pass” là bằng chứng đủ cho toàn bộ hệ thống phân tán.

## 18. State-based test và interaction-based test: chọn theo hợp đồng

Có hai cách quan sát phổ biến:

**State-based**: chạy hành động, sau đó kiểm tra trạng thái cuối.

```java
// Ví dụ với in-memory repository.
service.checkout(...);
assertEquals(expected, fakeStore.find("O-1"));
```

**Interaction-based**: kiểm tra cổng đã nhận lời gọi nào, bao nhiêu lần và theo thứ tự nào.

```java
// Trace của các cổng hiệu ứng.
assertEquals(List.of("save", "publish"), trace);
```

Cả hai đều có chỗ dùng:

| Bối cảnh | Điều nên ưu tiên |
| --- | --- |
| Hàm biến đổi thuần | Kết quả theo nội dung |
| Repository có hợp đồng lưu dữ liệu | Trạng thái lưu |
| API yêu cầu chỉ gửi một lệnh thanh toán | Số lần hiệu ứng |
| Quy trình phải lưu trước khi phát event | Thứ tự tương tác |
| Helper thuần `calculateTax` | Không cần verify invocation |
| Mapping DTO → domain | Kết quả mapping, không cần mock mọi getter |

Một test có thể kết hợp cả hai nếu đó là **hai yêu cầu độc lập** của nghiệp vụ. Vấn đề không phải số assertion, mà là mỗi assertion phải có lý do liên quan đến contract.

## 19. Thay đổi tổ chức class không được tự làm test đỏ

Một test gắn vào private method qua reflection:

```java
// Pseudo-code minh họa kiểu test dễ vỡ:
// Method m = Pricing.class.getDeclaredMethod("sumLines", List.class);
// m.setAccessible(true);
// long total = (long) m.invoke(null, lines);
```

Nếu `sumLines` bị xóa khi chuyển sang `mapToLong`, test sẽ thất bại dù `Pricing.quote` vẫn đúng. Trừ khi private method có thuật toán rất phức tạp cần **tách thành thành phần có contract riêng**, nên test qua điểm công khai.

### 19.1. Nếu một helper xứng đáng được test riêng?

Khi helper có **hợp đồng ổn định, tên miền rõ, nhiều caller** và có ý nghĩa độc lập, hãy biến nó thành một thành phần đủ rõ như `DiscountPolicy` hoặc `MoneyMath`. Lúc đó test helper theo behavior là hợp lý, không phải test chi tiết.

Không cần tạo public API mới chỉ để test một dòng nhân số.

## 20. Kiểm thử lazy evaluation: quan tâm công việc bị tránh khi đó là yêu cầu

`Optional.orElse` và `orElseGet` khác nhau:

```java
Optional<String> userName = Optional.of("Lan");

String eager = userName.orElse(expensiveDefault());
// expensiveDefault() được tính trước khi gọi orElse.

String lazy = userName.orElseGet(() -> expensiveDefault());
// Không gọi supplier khi Optional đã có giá trị.
```

Nếu fallback là I/O tốn phí hoặc tạo side effect, việc “không gọi khi không cần” có thể là **hành vi cần giữ**.

### 20.1. Test tính lười qua một dependency có ý nghĩa

```java
import java.util.Optional;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Supplier;

static String preferredName(
    Optional<String> primary,
    Supplier<String> fallback
) {
    return primary.orElseGet(fallback);
}

@Test
void doesNotRequestFallbackWhenPrimaryExists() {
    AtomicInteger calls = new AtomicInteger();

    String result = preferredName(
        Optional.of("Lan"),
        () -> {
            calls.incrementAndGet();
            return "Anonymous";
        }
    );

    assertEquals("Lan", result);
    assertEquals(0, calls.get());
}
```

Ở đây số lần gọi supplier là một phần **hợp đồng tránh gọi nguồn dự phòng**, không phải số lần gọi helper nội bộ ngẫu nhiên. Test cũng nên có nhánh primary rỗng, fallback được gọi một lần.

### 20.2. Không đồng nhất mọi callback với effect

Nếu callback là một phép cộng thuần, không cần assert bộ đếm chỉ để biết nó chạy một lần. Nếu callback gọi network, ghi audit hoặc thu phí, số lần gọi có thể là hành vi nghiệp vụ; tách rõ hai loại.

## 21. Stream short-circuit: kiểm tra kết quả, không đóng băng lịch thực thi

Các phép:

```text
findFirst()
findAny()
anyMatch(p)
allMatch(p)
noneMatch(p)
```

có khả năng kết thúc sớm theo hợp đồng. Nhưng điều đó **không bảo đảm** mọi callback được gọi đúng số lần tối thiểu trong parallel Stream.

### 21.1. Test dễ vỡ với `findAny`

```java
List<Integer> values = List.of(2, 4, 6, 8);

// Sai mục tiêu với phép chọn bất kỳ:
// assertEquals(2, values.parallelStream()
//     .findAny().orElseThrow());
```

Một test đúng với `findAny` phải kiểm tra phần tử được chọn **thuộc nguồn** và thỏa predicate. Nếu nghiệp vụ thật sự cần phần tử đầu theo encounter order, implementation phải dùng `findFirst` và test đúng phần tử đầu.

### 21.2. Test dựa vào predicate call count

```java
// Không nên biến điều này thành contract chung:
// assertEquals(3, predicateCallCounter.get());
```

Trong parallel Stream, nhiều worker có thể bắt đầu xử lý trước khi có yêu cầu dừng. Một JVM khác hoặc cách chia nguồn khác có thể gọi predicate nhiều lần hơn mà vẫn đúng.

Nếu yêu cầu thực sự là “không được thực hiện quá N giao dịch ngoài”, đừng dựa vào Stream short-circuit để quản lý giao dịch; thiết kế cơ chế hiệu ứng có giới hạn, hủy và idempotency phù hợp.

## 22. Stream và thứ tự: chỉ assert thứ tự khi có bảo đảm

`List.stream()` có encounter order. `HashSet.stream()` không cam kết thứ tự theo thứ tự chèn. `groupingBy` mặc định không cam kết thứ tự lặp của Map kết quả.

Ví dụ:

```java
List<Integer> values = List.of(8, 3, 5);

assertEquals(
    Optional.of(8),
    values.stream().findFirst()
);
```

Với List, `findFirst` phải là 8. Nhưng:

```java
java.util.Set<Integer> set =
    new java.util.HashSet<>(values);

var first = set.stream().findFirst();
```

Không được assert `first` luôn là 8 hoặc 3 nếu không có hợp đồng order.

### 22.1. Khi nghiệp vụ cần thứ tự, làm nó tường minh

Nếu yêu cầu “chọn giao dịch sớm nhất”, dùng comparator theo timestamp hoặc một repository trả danh sách đã sort theo hợp đồng.

```java
record Event(String id, long createdAt) {}

Optional<Event> earliest = events.stream()
    .min(
        java.util.Comparator
            .comparingLong(Event::createdAt)
            .thenComparing(Event::id)
    );
```

Sau đó test so **sự lựa chọn theo tiêu chí**, không dựa vào thứ tự lặp tình cờ của một collection chưa có thứ tự.

## 23. Optional: test hai trạng thái, nhưng đừng trộn “thiếu” với “lỗi”

`Optional<T>` mô tả **Some/None**. Một function:

```java
static Optional<String> findEmail(
    String customerId,
    java.util.Map<String, String> emails
) {
    return Optional.ofNullable(emails.get(customerId));
}
```

có thể có test:

```java
@Test
void findsEmailWhenPresent() {
    assertEquals(
        Optional.of("lan@example.test"),
        findEmail(
            "C-1",
            java.util.Map.of("C-1", "lan@example.test")
        )
    );
}

@Test
void returnsEmptyWhenMissing() {
    assertEquals(
        Optional.empty(),
        findEmail("unknown", java.util.Map.of())
    );
}
```

Nhưng nếu truy vấn database thất bại, không được tùy tiện chuyển exception sang `Optional.empty()` vì “test cho kết quả rỗng dễ hơn”. Đó là thay đổi nghiệp vụ: **không tìm thấy** khác **không thể kiểm tra**.

### 23.1. Empty không giống Some chứa chuỗi rỗng

```java
Optional<String> none = Optional.empty();
Optional<String> emptyString = Optional.of("");

assertNotEquals(none, emptyString);
```

Nếu API cho phép `""` như một giá trị hiện diện, test phải giữ sự khác biệt. Nếu blank bị cấm, kiểm tra chính sách ở nơi chuẩn hóa input.

## 24. Kiểm thử `Result`: bảo toàn nhánh lỗi, không hỏi implementation dùng bao nhiêu `flatMap`

Một mô hình `Result<T,E>` thường có hai nhánh:

```text
Ok(value)
Err(error)
```

Với một phép `flatMap` trên Result:

| Đầu vào | Callback | Kết quả |
| --- | --- | --- |
| Ok | Trả Ok | Ok mới |
| Ok | Trả Err | Err mới |
| Err | Không cần gọi callback | Giữ Err |

Nếu chỉ test Ok → Ok, một implementation sai có thể luôn chuyển Err thành Ok mặc định mà vẫn pass.

### 24.1. Trọng tâm của assertion

- Kiểu nhánh và payload đúng.
- Không chạy bước phụ thuộc khi đã Err, nếu đó là contract.
- Mã lỗi không bị nuốt.
- Các luật hợp thành khi callback thuần.
- Không mất thứ tự lỗi nếu xử lý lỗi tích lũy theo contract.

Đừng assert service phải gọi chính xác ba `flatMap`; có thể phiên bản mới dùng `fold` hoặc một phép kết hợp Applicative mà vẫn giữ cùng ý nghĩa.

## 25. Hợp đồng về collection: mutability có thể là hành vi thật

Một refactor thường gặp:

```java
List<String> oldResult = new java.util.ArrayList<>();
oldResult.add("A");

List<String> newResult = java.util.stream.Stream
    .of("A")
    .toList();
```

Nội dung ban đầu giống nhau, nhưng `newResult` trả từ `Stream.toList()` (Java 16+) là **unmodifiable**. Nếu caller có quyền sửa List cũ theo hợp đồng, refactor đã phá behavior.

**Chìa khóa:** “Test tập trung hành vi” không đồng nghĩa “chỉ test nội dung List”. Nếu khả năng sửa là contract, kiểm thử nó.

```java
@Test
void returnedListAllowsCallerToAppend() {
    List<String> result = legacyApiResult();

    result.add("B");

    assertEquals(List.of("A", "B"), result);
}
```

`legacyApiResult()` đại diện một API có hợp đồng trả danh sách mutable. Nếu API không hứa mutability, test này có thể quá chặt.

### 25.1. Đừng đòi implementation cụ thể khi không cần

Một List mutable không nhất thiết là `ArrayList`. `assertInstanceOf(ArrayList.class, result)` chỉ nên dùng khi runtime type thật sự là một phần hợp đồng tương thích. Nếu chỉ cần `add` hoạt động, test hành vi `add` là đủ.

## 26. Tác dụng phụ và nhật ký: quan sát gì, bỏ qua gì?

Nhật ký nội bộ thường phục vụ debug. Khi thêm hoặc bỏ một câu log nhưng nghiệp vụ không thay đổi, một test assert **chuỗi log đầy đủ** có thể trở thành ràng buộc quá chặt.

Tuy vậy, một số log/audit là **bằng chứng nghiệp vụ hoặc kiểm toán bắt buộc**. Khi đó:

- Kiểm tra event audit có mã, subject, action, thời điểm và kết quả theo hợp đồng.
- Xác minh event có hoặc không được tạo trong các nhánh quan trọng.
- Kiểm tra thứ tự khi quy định bắt buộc.
- Không bắt buộc log phải được tạo từ một method nội bộ cụ thể nếu API audit không quan tâm.

### 26.1. Tách operational log và business audit

`logger.debug("calling helper")` thường là chi tiết cài đặt. `AuditEvent("PAYMENT_APPROVED", ...)` có thể là dữ liệu có yêu cầu lưu trữ và bảo mật. Một bộ test tốt phải biết **mình đang kiểm tra loại nào**.

## 27. Đồng hồ và ngày giờ: tránh test phụ thuộc thời điểm chạy

Giả sử một hàm kiểm tra hạn:

```java
import java.time.Instant;

static boolean expiredAt(
    Instant deadline,
    Instant now
) {
    return !now.isBefore(deadline);
}
```

Với hợp đồng “đúng giờ deadline là đã hết hạn”, ba ca quan trọng:

```java
Instant deadline =
    Instant.parse("2026-01-01T00:00:00Z");

assertFalse(
    expiredAt(deadline, deadline.minusNanos(1))
);

assertTrue(
    expiredAt(deadline, deadline)
);

assertTrue(
    expiredAt(deadline, deadline.plusNanos(1))
);
```

Không test bằng `Thread.sleep(100)` rồi gọi `Instant.now()` để “chờ đúng lúc”, vì scheduling và tốc độ CI khiến test flaky.

### 27.1. Inject `Clock` tại ranh giới

```java
import java.time.Clock;

static boolean expired(
    Instant deadline,
    Clock clock
) {
    return expiredAt(
        deadline,
        Instant.now(clock)
    );
}
```

Test dùng `Clock.fixed(...)` và một `Instant` đã biết. Mục tiêu là kiểm tra **quy tắc hết hạn**, không phải khả năng máy CI ngủ đúng số millisecond.

Nếu nghiệp vụ phụ thuộc múi giờ, hãy đưa `ZoneId`/calendar rule vào contract và kiểm tra các biên đổi ngày hoặc DST tương ứng.

## 28. Bất đồng bộ: không lấy “vừa chạy xong” làm oracle

Với `CompletableFuture`, một test dễ vỡ thường:

```java
// Cách dễ flaky:
// service.startAsync();
// Thread.sleep(50);
// assertEquals(expected, sharedState);
```

`Thread.sleep` không bảo đảm task đã xong. Máy CI chậm hoặc scheduler khác có thể khiến test thất bại ngẫu nhiên.

Cách tốt hơn là làm test **đợi đúng tín hiệu hoàn thành**:

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

CompletableFuture<Integer> future =
    CompletableFuture.completedFuture(42);

int value = future.get(1, TimeUnit.SECONDS);

assertEquals(42, value);
```

Đoạn trên minh họa timeout có giới hạn; với async thật, cần test cả đường hoàn thành **exceptionally**, cancellation/timeout nếu là một phần contract.

### 28.1. Không assert tên thread nếu không thuộc contract

`thenApply` và `thenApplyAsync` có khác biệt thực thi; nhưng nếu API chỉ cam kết giá trị sau hoàn tất, test không nên đòi tên thread cụ thể do executor đặt. Nếu API có ràng buộc “callback phải ở UI thread”, đó lại là một **hành vi công khai** và cần test tương ứng.

### 28.2. Dependency completion nên kiểm soát được

Dùng `CompletableFuture` có thể hoàn tất thủ công để mô phỏng:

- Chưa hoàn tất.
- Hoàn tất thành công.
- Hoàn tất với exception.
- Hai tác vụ hoàn tất theo các thứ tự khác nhau.

Kiểm soát **nguyên nhân**, không dựa vào tốc độ máy.

## 29. Tính bất định của parallel Stream: kiểm thử bất biến và membership

`parallelStream` được phép chia việc, gộp kết quả và lịch thực thi khác nhau. Một test không nên mặc định:

- Predicate được gọi đúng ba lần.
- `findAny` luôn lấy phần tử đầu.
- `forEach` chạy theo encounter order.
- Một HashMap dùng chung trong callback là an toàn.
- Tổng `double` giống bitwise trong mọi cách phân nhóm.

Test phù hợp hơn:

```java
List<Integer> values = List.of(2, 4, 6, 8);

Optional<Integer> selected = values.parallelStream()
    .filter(n -> n > 4)
    .findAny();

assertTrue(selected.isPresent());
assertTrue(values.contains(selected.orElseThrow()));
assertTrue(selected.orElseThrow() > 4);
```

Nếu business yêu cầu “phần tử đầu tiên sau lọc”, dùng `findFirst` và assert giá trị theo encounter order.

### 29.1. Phân biệt tính đúng và hiệu năng

Một refactor sang parallel có thể chậm hơn trên dữ liệu nhỏ. Nếu latency là một SLO, hãy đo riêng bằng benchmark/load test có phương pháp; **không** dùng `assertTrue(duration < 1_000_000)` trong mọi unit test trên CI không kiểm soát tài nguyên.

## 30. Bộ test refactor: cùng input, cùng quan sát, khác implementation

Khi có hai cách tính báo giá, ta có thể chạy **differential test**:

```java
Quote oldResult = legacyQuote(input, vip);
Quote newResult = modernQuote(input, vip);

assertEquals(oldResult, newResult);
```

Nhưng chỉ so Quote chưa đủ nếu một bản:

- Sửa input.
- Ném exception muộn hơn sau một effect.
- Đổi thứ tự event.
- Trả List unmodifiable thay vì mutable theo contract.
- Nuốt lỗi hạ tầng thành Empty.

### 30.1. Ma trận so sánh hành vi

| Quan sát | Kiểm tra |
| --- | --- |
| Input hợp lệ | Kết quả theo nội dung |
| Input biên | Giá trị/exception đúng |
| Input rỗng | Chính sách zero/empty/exception |
| Input lỗi | Loại/mã lỗi và thời điểm hiệu ứng |
| Mutable input | Trạng thái trước/sau |
| Cổng I/O | Trace trạng thái/tương tác quan trọng |
| Ordering | Thứ tự khi API cam kết |
| Concurrency | Bất biến, không data race tại ranh giới |

### 30.2. Differential test không tự cho biết bản nào đúng

Nếu cả hai cùng có bug, phép so sánh vẫn pass. Nếu phiên bản mới có chủ đích sửa bug, nó có thể khác phiên bản cũ nhưng **đúng theo specification mới**. Hãy có test từ yêu cầu độc lập, không chỉ từ legacy implementation.

## 31. Golden master/snapshot test: chỉ snapshot những gì có ý nghĩa

Snapshot có thể hữu ích khi hệ thống tạo một JSON hoặc báo cáo lớn. Nhưng nếu snapshot chứa:

- ID ngẫu nhiên không liên quan.
- Timestamp runtime.
- Thứ tự Map không có bảo đảm.
- Whitespace của serializer không thuộc contract.
- Debug field nội bộ.
- Dữ liệu bí mật.

thì test sẽ thất bại do những điều **không được khách hàng quan sát như yêu cầu**.

### 31.1. Chuẩn hóa có chủ đích

Đối với JSON, có thể parse thành cấu trúc có kiểu và so các field quan trọng thay vì so toàn bộ chuỗi. Với danh sách **có thứ tự công khai**, vẫn phải kiểm tra thứ tự. Với tập hợp **không có thứ tự**, so theo membership/multiset phù hợp với quy tắc duplicate.

**Không chuẩn hóa đi mất bug:** Nếu transaction ID là dữ liệu quan trọng để đối soát, không được xóa nó khỏi snapshot chỉ vì ID thay đổi giữa các lần chạy.

### 31.2. Snapshot là test hành vi hay test implementation?

Nó phụ thuộc **nội dung được snapshot**. Snapshot API response có hợp đồng ổn định có thể là test hành vi hữu ích. Snapshot tên class, thứ tự lời gọi helper và nội dung debug có thể trở thành test khóa cấu trúc.

## 32. Code coverage: chỉ là dấu hiệu, không phải oracle

Một test suite đạt 100% line coverage vẫn có thể không kiểm tra:

- Kết quả đúng của phép chia nguyên.
- Biên overflow.
- Sự khác biệt Some/None.
- Thứ tự event.
- Mutability của kết quả.
- Data race.
- Idempotency khi retry.

Ví dụ test gọi `Pricing.quote` nhưng không assert Quote có thể “cover” toàn bộ nhánh mà không phát hiện sai.

### 32.1. Tận dụng coverage đúng cách

Coverage có giá trị để hỏi:

> “Nhánh xử lý lỗi quantity âm chưa từng được test. Có cần thêm một case không?”

Nó kém giá trị khi dùng như bằng chứng duy nhất rằng:

> “Vì 100% line đã chạy nên hành vi đã được chứng minh đúng.”

Thước đo chất lượng test nên bao gồm **khả năng phát hiện lỗi có ý nghĩa**, không chỉ số dòng đã thực thi.

## 33. Mutation testing: xem test có bắt được một bug giả định không

*Mutation testing* cố ý tạo những thay đổi nhỏ vào implementation để xem test có phát hiện không:

```text
quantity <= 0  → quantity < 0
discount / 10  → discount / 9
return total    → return subtotal
findFirst       → findAny
Math.addExact   → +
```

Một mutation “`quantity <= 0` thành `quantity < 0`” phải bị test quantity = 0 phát hiện. Nếu không, test đang thiếu một trường hợp biên.

### 33.1. Mutation score không phải mục tiêu tuyệt đối

Một số mutation tương đương về hành vi với miền đã định, hoặc nằm ở code không thể đạt. Không nên viết test phản tự nhiên chỉ để “kill mutant”. Hãy đánh giá liệu mutation biểu diễn **sai lệch hợp đồng có thể xảy ra** và liệu test đang đo đúng hành vi.

### 33.2. Mutation hữu ích nhất khi map vào risk

Đối với báo giá, mutation ở điều kiện quantity, overflow và làm tròn có ý nghĩa hơn việc thay tên biến cục bộ hoặc hoán đổi hai helper thuần tương đương.

## 34. Test brittle do framework hay do hợp đồng? Cần phân biệt

Một số chi tiết tưởng như implementation nhưng thực ra nằm trong hợp đồng ở ranh giới:

- JSON field name/format của API công khai.
- HTTP status, headers, content type.
- SQL transaction commit/rollback theo yêu cầu.
- Thứ tự bản ghi trong báo cáo có sort.
- Kiểu collection mutable nếu API cũ hứa cho phép sửa.
- Dữ liệu event schema/version.
- Idempotency key và việc không gửi lại lệnh thanh toán.

Ngược lại, nhiều chi tiết chỉ thuộc tổ chức mã:

- Tên private helper.
- Có sử dụng `Stream` hay không.
- Số object trung gian.
- Cấu trúc vòng lặp.
- Số lần gọi một pure mapper.
- Lịch thread nội bộ khi không có cam kết.

### 34.1. Câu hỏi phân định

Hãy hỏi: **“Một caller hợp lệ có quyền dựa vào điều này không?”**

- Nếu **có**, viết test hoặc contract test.
- Nếu **không**, đừng biến nó thành assertion cứng nếu có cách kiểm tra kết quả rõ hơn.
- Nếu **chưa rõ**, xác minh với đặc tả, người sở hữu API và usage thực tế trước khi đóng băng thành test.

## 35. Test cấu trúc nên ở đúng tầng

Có những mục tiêu **không phải kiểm thử hành vi runtime** nhưng vẫn cần được bảo vệ:

- Cấm dependency từ domain sang framework.
- Cấm gọi network trực tiếp trong functional core.
- Bắt buộc class trong package nhất định không có field mutable.
- Cấm một API/dependency có vấn đề bảo mật.

Những mục tiêu này thuộc **architecture test**, static analysis hoặc kiểm tra ràng buộc thiết kế; chúng không thay thế unit test hành vi.

### 35.1. Đặt tên rành mạch để tránh nhầm kỳ vọng

Một test “domain layer must not depend on Spring” nên được giới thiệu là **test kiến trúc**, không là test nghiệp vụ “tính tiền đúng”. Sự phân loại này giúp người review hiểu tại sao một thay đổi cấu trúc có thể làm test đỏ một cách **có chủ đích**.

## 36. Test pyramid: đặt bài test ở tầng cho phản hồi tốt nhất

Trong một ứng dụng Java có functional core:

| Tầng | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit thuần | Phép biến đổi, invariant, biên | `Pricing.quote`, `parseQuantity` |
| Component/contract | Tương tác các thành phần và API | CheckoutService với fake ports |
| Integration | DB, transaction, serialization, broker | Lưu Quote và phát event qua outbox |
| End-to-end | Luồng người dùng quan trọng | Tạo đơn và thấy báo giá cuối |

Không có tỷ lệ cố định “x% unit, y% integration” đúng cho mọi hệ thống. Mục tiêu là **mỗi rủi ro được kiểm tra ở tầng thấp nhất có thể cung cấp bằng chứng đáng tin**, và các tầng cao bảo vệ sự tương thích thực tế.

### 36.1. Unit test không thể chứng minh commit DB

Fake store ghi trace không thể chứng minh transaction rollback khi database thật gặp lỗi. Kịch bản đó cần integration test. Ngược lại, không cần dựng full Spring context chỉ để kiểm tra `10%` của `212` là `21`.

## 37. Sắp xếp test theo ý định, không theo method nội bộ

Một cách tổ chức nên dùng:

```text
Pricing behavior
  - empty order returns zero
  - positive quantity is accepted
  - zero/negative quantity is rejected
  - negative price is rejected
  - last safe amount succeeds
  - overflowing amount fails
  - VIP discount rounds down

Checkout effects
  - valid quote is saved once
  - event follows successful save
  - invalid quote triggers no effects
  - failed save prevents event

Optional composition
  - Some continues dependent step
  - None skips dependent step
  - fallback is lazy
  - missing data is distinct from infrastructure failure
```

Nếu đổi `calculateSubtotal` thành `sumValidatedLines`, các tên test trên **không cần thay**. Đây là một dấu hiệu tốt rằng tên test gắn với hợp đồng.

### 37.1. Một test nên có một lý do chính để thất bại

Không nhất thiết phải một `assert` mỗi test. Một behavior như “saves before publishing correct quote” có thể cần assert Quote và trace. Nhưng tránh gộp hàng chục policy không liên quan trong một test lớn khó đọc.

## 38. Khi nào test implementation detail là hợp lý?

Có những tình huống đặc biệt:

1. **Thuật toán là yêu cầu**: ví dụ không được dùng thuật toán có độ phức tạp quá mức đối với một giới hạn dữ liệu lớn.
2. **Bảo mật**: một đường gọi không được gửi thông tin nhạy cảm ra ngoài.
3. **Tài nguyên**: một file stream phải đóng ngay cả khi lỗi.
4. **Đồng thời**: một thao tác cần atomic hoặc thread confinement theo contract.
5. **Tính lười**: không được gọi API tính phí phụ khi đã có dữ liệu chính.
6. **Khả năng tương thích**: implementation phải giữ một binary/serialization contract.

Ở đây, test một tương tác, resource lifetime hoặc cấu trúc architecture có thể có ý nghĩa. Nhưng phải chỉ rõ **requirement** làm cơ sở, không “test vì dễ verify”.

### 38.1. Hiệu năng nên được kiểm chứng có phương pháp

Nếu thuật toán phải xử lý một triệu phần tử trong một SLO, dùng benchmark/load testing có dữ liệu, warm-up, cấu hình và môi trường xác định; tránh biến mọi CI unit test thành phép đo thời gian ngắn dễ nhiễu.

## 39. Checklist review một test trước khi merge

| Câu hỏi | Dấu hiệu tốt |
| --- | --- |
| Test đang bảo vệ yêu cầu nào? | Có thể nói bằng ngôn ngữ nghiệp vụ |
| Input có đại diện lớp/biên không? | Có happy, boundary, empty, error phù hợp |
| Expected đến từ đâu? | Bảng yêu cầu, tính tay, oracle độc lập |
| Có sao chép thuật toán không? | Tránh copy implementation nguyên xi |
| Test có phụ thuộc private helper không? | Không, trừ khi có contract riêng |
| Số lần gọi nào được assert? | Chỉ các interaction có nghĩa |
| Thứ tự nào được assert? | Chỉ thứ tự được cam kết |
| Có phụ thuộc clock/thread/random không? | Có thể kiểm soát hoặc thay bằng nguồn xác định |
| Có kiểm tra mutation/alias nếu cần không? | Có khi hợp đồng đòi không sửa input |
| Có bao phủ None/Err/empty không? | Có khi phép toán mang ngữ cảnh thiếu/thất bại |
| Test đỏ khi refactor đúng? | Không, trừ ràng buộc kiến trúc đã ghi |
| Test đỏ khi behavior sai? | Có bằng chứng qua case và oracle |

Đừng cố biến checklist thành một luật máy móc. Một test có thể cần verify interaction đúng cách, một test khác chỉ cần `assertEquals` một giá trị. Quan trọng là **mỗi assertion giải thích được lý do tồn tại**.

## 40. Bài tập thực hành: chuyển test từ cấu trúc sang hành vi

### Bài 1 — Nhận diện assertion dễ vỡ

Một test kiểm tra `LineAmount` được gọi đúng ba lần nhưng không kiểm tra tổng. Hãy viết lại để assert báo giá đúng từ ba dòng, rồi giải thích khi nào vẫn cần kiểm tra số lần gọi.

### Bài 2 — Refactor mà không sửa test

Viết `Pricing.quote` bằng vòng lặp và một phiên bản dùng `mapToLong`/`reduce`. Dùng cùng bộ test đầu ra, empty, invalid và overflow cho cả hai. Ghi nhận khác biệt nếu dùng `sum()` thay `Math.addExact`.

### Bài 3 — Chọn oracle độc lập

Cho hai dòng số lượng `2×101` và `1×10` với VIP. Tính expected bằng tay. Giải thích tại sao một expected dùng cùng `stream().mapToLong(...).sum()` từ production có thể che cùng bug.

### Bài 4 — Biên chiết khấu

Tạo `@ParameterizedTest` cho tổng `9,10,11,99,100,101` với VIP. Test phát hiện sự khác nhau giữa floor và round-to-nearest.

### Bài 5 — Input không bị sửa

Tạo `ArrayList<OrderLine>`, snapshot trước lời gọi `Pricing.quote`, rồi kiểm tra List không đổi. Thảo luận giới hạn nếu `OrderLine` chứa một List mutable lồng bên trong.

### Bài 6 — Quan sát effect thực sự

Viết fake `QuoteStore` và `QuoteEvents` ghi trace. Assert lưu đúng Quote rồi mới phát event. Không verify các lời gọi helper tính tiền.

### Bài 7 — Lỗi trước hiệu ứng

Dùng quantity = 0, xác minh service ném lỗi và không gọi store/event. Thêm case store ném exception, xác minh event không được gọi.

### Bài 8 — `findAny` song song

Viết test cho `parallelStream().filter(...).findAny()` theo membership và predicate. Giải thích tại sao không assert phần tử cố định.

### Bài 9 — `findFirst` có thứ tự

Với List `[8,3,5]`, assert `findFirst` là 8. Thay List bằng HashSet, giải thích vì sao test không còn được đòi 8 nếu không có order contract.

### Bài 10 — Optional và fallback lười

Viết `preferredName` nhận Optional và Supplier. Test primary có giá trị không gọi fallback; khi empty, fallback được gọi và kết quả đúng.

### Bài 11 — Some rỗng khác None

Test `Optional.of("")` khác `Optional.empty()`. Tự định nghĩa chính sách blank (chấp nhận hay từ chối) và viết test theo chính sách đó.

### Bài 12 — Result fail-fast

Thiết kế Result gồm Ok/Err và `flatMap`. Test Err không gọi bước phụ thuộc, Ok→Ok, Ok→Err và không làm mất error payload.

### Bài 13 — Luật Functor

Viết property test cho `Optional.map(identity)` với Some/None. Sau đó test composition của hai hàm không-null thuần. Nêu vì sao callback trả null cần xem xét riêng.

### Bài 14 — Metamorphic subtotal

Chứng minh subtotal của hai danh sách hợp lệ ghép lại bằng tổng hai subtotal khi không overflow. Tìm phản ví dụ cho luật **discount cộng theo từng danh sách** do rounding.

### Bài 15 — Mutation testing

Giả định các mutation: `quantity <= 0` thành `quantity < 0`; `/10` thành `/9`; `addExact` thành `+`. Đề xuất ca test nhỏ nhất bắt từng mutation.

### Bài 16 — Clock và deadline

Viết `expiredAt` và test trước, đúng tại, sau deadline. Không dùng `sleep`. Thêm adapter nhận `Clock` để mô phỏng thời gian.

### Bài 17 — CompletableFuture

Tạo future hoàn thành bình thường và exceptionally; test bằng `get(timeout)` thay vì `sleep`. Nêu khi nào tên thread là contract.

### Bài 18 — Snapshot test

Một JSON response có ID request động, danh sách có thứ tự công khai và một Map metadata không có thứ tự. Thiết kế cách so sánh bảo toàn các field quan trọng mà không làm test phụ thuộc serialization ngẫu nhiên.

### Bài 19 — Test mutability theo hợp đồng

Một API cũ trả List mutable. Thay bằng `Stream.toList()`; viết test phát hiện thay đổi mutability. Sau đó giả sử hợp đồng mới yêu cầu unmodifiable, hãy sửa test theo specification **mới**, không gọi đây là refactor thuần.

### Bài 20 — Rà soát test suite

Chọn một module thực tế và lập bảng ba cột: **Test hiện có**, **Hành vi bảo vệ**, **Chi tiết cài đặt bị ràng buộc**. Đề xuất refactor test chỉ khi không làm mất một contract quan trọng.

## 41. Câu hỏi tự đánh giá

1. Vì sao test có thể đỏ khi refactor đúng?
2. Hành vi quan sát được bao gồm những gì ngoài giá trị trả về?
3. Khi nào tương tác với repository là một phần hợp đồng?
4. Có nên mock một hàm thuần chỉ để verify số lần gọi không?
5. Một test black-box có thể được thiết kế nhờ đọc code không?
6. Vì sao expected sao chép thuật toán production là rủi ro?
7. Phân hoạch miền giúp chọn case tốt hơn test ngẫu nhiên thế nào?
8. Test nào phát hiện `quantity <= 0` bị đổi thành `quantity < 0`?
9. Vì sao `Math.addExact` và `+` có contract khác nhau?
10. Test empty order nên kỳ vọng gì trong ví dụ báo giá?
11. Làm sao test input List không bị sửa?
12. Vì sao `assertEquals` thường phù hợp hơn `assertSame` cho record?
13. `List.copyOf` có tạo deep immutable không?
14. Property `subtotal>=0` có đủ để chứng minh tính đúng không?
15. Vì sao cộng các discount của từng dòng có thể khác discount trên tổng?
16. Metamorphic relation cần tiền điều kiện gì?
17. Luật `map(identity)` nên được test trên Some hay None?
18. Vì sao callback trả null làm luật Optional phức tạp hơn?
19. Vì sao không cần test số lần gọi một pure mapper?
20. Khi nào “không gọi fallback” là hành vi quan trọng?
21. `orElse` và `orElseGet` khác nhau về đánh giá đối số?
22. Vì sao test `findAny` không nên assert phần tử cố định?
23. `findFirst` trên ordered List có cam kết gì?
24. `groupingBy` có cam kết Map theo thứ tự chèn không?
25. `Optional.empty()` có đồng nghĩa lỗi DB không?
26. `Result.Err` cần giữ thông tin gì?
27. State-based và interaction-based test khác nhau thế nào?
28. Vì sao fake trace không chứng minh transaction đã commit?
29. Khi nào thứ tự save/publish cần được test?
30. Vì sao `Thread.sleep` thường làm async test flaky?
31. Có thể kiểm thử deadline mà không gọi `Instant.now()` thật thế nào?
32. Khi nào thread name thực sự thuộc contract?
33. Vì sao 100% line coverage chưa chứng minh test tốt?
34. Mutation testing giúp phát hiện lỗ hổng nào?
35. Golden master có thể đóng băng bug cũ không?
36. Snapshot nên chuẩn hóa những trường nào và không nên xóa những trường nào?
37. Một architecture test khác behavior test ở đâu?
38. Khi nào mutability của List là một phần API cần giữ?
39. Tại sao không cần assert `ArrayList.class` nếu caller chỉ cần `add`?
40. Điều gì khiến một test có giá trị lâu dài trong hệ thống tích hợp OOP/FP?

## 42. Bảng so sánh: test gắn implementation và test gắn hành vi

| Mục tiêu | Assertion dễ vỡ | Assertion theo hợp đồng |
| --- | --- | --- |
| Tính doanh thu | Helper được gọi 3 lần | Quote đúng 212/21/191 |
| Tìm phần tử | `findAny` trả phần tử 1 | Giá trị thuộc tập thỏa predicate |
| Thu kết quả | Kết quả là ArrayList | Nội dung và mutability theo API |
| Stream ngắn mạch | Predicate chạy đúng N lần | Boolean/Optional đúng, không tác dụng phụ ngoài hợp đồng |
| Lookup | Repository gọi một helper cụ thể | Đúng trạng thái tìm thấy/không thấy/lỗi |
| Gửi event | Mapper được gọi trước publisher | Lưu thành công trước khi publish |
| Thời gian | Sleep 50ms rồi kiểm tra | Clock cố định hoặc await completion |
| Hợp thành | Có chính xác 2 `flatMap` | Some/None/Err và luật composition đúng |
| Refactor | So tên private method | So kết quả, lỗi, trạng thái và hiệu ứng |
| Hiệu năng | Assert nanosecond trong unit test | Benchmark/SLO test có môi trường phù hợp |

Bảng này không khuyến khích bỏ mọi kiểm tra nội bộ. Nó khuyến khích **chọn assertion theo đặc tính mà người dùng/caller được quyền kỳ vọng**.

## 43. Kết luận: kiểm thử tốt giải phóng thiết kế mà không buông lỏng hợp đồng

Lợi thế của Functional Programming là có thể suy luận từ phép biến đổi đầu vào sang đầu ra, dùng dữ liệu bất biến, hợp thành hàm và kiểm tra những quy luật có miền rõ. Một bộ test bền vững tận dụng lợi thế đó: **chọn input có ý nghĩa, xác định oracle độc lập và kiểm tra kết quả quan sát được**.

Khi tích hợp vào ứng dụng hướng đối tượng, hợp đồng còn bao gồm lỗi, tính mutable, thứ tự, transaction và các tác dụng phụ. Vì vậy, tập trung hành vi **không phải chỉ giữ vài assertion về return value**; nó là chủ động xác định cái gì phải giữ khi cấu trúc thay đổi.

Một vòng phản hồi có thể dùng thường xuyên:

```text
Requirement / Contract
          │
          ▼
Observable behavior
          │
          ▼
Representative + boundary inputs
          │
          ▼
Independent oracle
          │
          ▼
Tests against public boundaries
          │
          ▼
Refactor freely inside boundary
          │
          ▼
Tests fail only for meaningful change
```

Nếu sửa một private helper, đổi vòng lặp thành Stream hoặc trích một hàm thuần mà tất cả yêu cầu vẫn được giữ, bộ test **nên tiếp tục xanh**. Nếu đổi chính sách làm tròn, làm rơi một lỗi, phát event sai thứ tự hoặc vô tình sửa input, bộ test **phải có cơ hội phát hiện**.

**Nguyên tắc cuối:** Một test đáng tin không kể lại *mã đang chạy như thế nào*; nó chứng minh *mã phải mang lại điều gì cho người sử dụng* — trong cả trường hợp bình thường, biên, rỗng, lỗi và có hiệu ứng.
