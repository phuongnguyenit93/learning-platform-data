# Phân hoạch miền dữ liệu, giá trị biên và các trường hợp rỗng

## 1. Vì sao kiểm thử hàm thuần vẫn có thể bỏ sót lỗi lớn?

Trong lập trình hàm, một hàm thuần có cùng đầu vào thì tạo cùng kết quả và không sửa trạng thái bên ngoài. Đó là lợi thế quan trọng: chúng ta có thể đưa input vào, nhận output và so sánh với kỳ vọng mà không cần giả lập nhiều dependency.

Tuy nhiên, **dễ kiểm thử không có nghĩa đã kiểm thử đầy đủ**. Một hàm tính giá chỉ có hai test “bán 1 sản phẩm” và “bán 2 sản phẩm” có thể vẫn sai khi số lượng là 0, âm hoặc cực lớn. Một hàm xử lý danh sách có thể đúng với danh sách gồm ba phần tử, nhưng sai với danh sách rỗng. Một phép `allMatch` có thể trả `true` trên Stream rỗng và làm bộ kiểm tra phê duyệt cho qua hồ sơ không có người duyệt nào.

Ví dụ:

```java
static boolean allApproved(
    java.util.List<Boolean> approvals
) {
    return approvals.stream().allMatch(Boolean::booleanValue);
}
```

Với `List.of(true, true)`, kết quả `true`. Nhưng với `List.of()`, kết quả **cũng là `true`**, vì mệnh đề “mọi phần tử đều đúng” đúng một cách rỗng (*vacuous truth*). Nếu yêu cầu nghiệp vụ là “phải có ít nhất một người phê duyệt”, hàm trên chưa hoàn chỉnh.

Bài học này thuộc chương **Kiểm thử** của module **FUNCTIONAL_PROGRAMMING**, phục vụ mục tiêu hiểu và áp dụng pure function, bất biến dữ liệu, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, tác dụng phụ, Functor/Monad và các đánh đổi thiết kế phần mềm. Trọng tâm của bài là kỹ thuật thiết kế ca kiểm thử: **phân hoạch miền dữ liệu**, **kiểm thử giá trị biên** và **các trường hợp rỗng**. Ví dụ sử dụng Java 17 và JUnit Jupiter 5; ý tưởng áp dụng được cho ngôn ngữ khác.

### Sau bài học, bạn sẽ làm được

1. Chuyển một hợp đồng hàm thành các **lớp tương đương** (*equivalence partitions*).
2. Xác định **điểm biên** và chọn giá trị ngay trước, đúng tại, ngay sau mỗi biên.
3. Phân biệt `null`, giá trị rỗng, không có phần tử, không tìm thấy và thất bại.
4. Viết test cho số nguyên, số thực, chuỗi, collection, `Optional`, Stream và các cấu trúc `Result`.
5. Kiểm tra đúng luật đại số trên miền đầu vào hợp lệ.
6. Lựa chọn oracle độc lập, tránh test chỉ lặp lại thuật toán của mã đang được test.
7. Nhận diện sai khác do tràn số, phép chia nguyên, thời gian, trạng thái mutable và xử lý song song.
8. Kết hợp ví dụ biên, test tham số hóa và property-based testing theo cách có kiểm soát.

## 2. Khái niệm nền: miền đầu vào, lớp tương đương và oracle

Một **miền đầu vào** (*input domain*) là tập những giá trị mà một hàm có thể được gọi với chúng. Đừng nhầm nó với miền đầu vào *hợp lệ*.

Ví dụ:

```java
static int calculateFee(int quantity) { /* ... */ }
```

Kiểu `int` cho phép mọi giá trị từ `Integer.MIN_VALUE` đến `Integer.MAX_VALUE`. Nhưng hợp đồng nghiệp vụ có thể chỉ cho phép `1 <= quantity <= 100`. Phần ngoài đoạn này vẫn là miền đầu vào có thể **đến được từ caller**, và hàm cần có chính sách rõ: từ chối, trả lỗi có kiểu hay xử lý khác.

### 2.1. Phân hoạch miền dữ liệu

**Phân hoạch tương đương** chia miền đầu vào thành các lớp mà ta kỳ vọng những giá trị trong cùng lớp sẽ được xử lý theo **cùng quy tắc**.

Với `quantity` chỉ nhận từ 1 đến 100, một phân hoạch ban đầu là:

| Lớp | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| A | `quantity < 1` | Bị từ chối |
| B | `1 <= quantity <= 100` | Được chấp nhận |
| C | `quantity > 100` | Bị từ chối |

Đây là ba **lớp hành vi**, không phải ba giá trị test duy nhất. Ta có thể chọn một đại diện mỗi lớp để phát hiện nhiều lỗi, rồi chọn thêm các biên để tìm lỗi `<`/`<=`, off-by-one và overflow.

### 2.2. Giá trị biên

Biên là nơi luật xử lý có thể đổi trạng thái:

```text
... -1   0 | 1   2 ... 99  100 | 101  102 ...
         ^   ^           ^     ^
        sai đúng         đúng  sai
```

Với đoạn đóng `[1,100]`, tập biên thường chọn:

```text
0, 1, 2, 99, 100, 101
```

Đây là cách *dưới biên – tại biên – trên biên*, điều chỉnh theo miền thực tế. Nếu dùng `int`, còn có biên miền kiểu như `Integer.MIN_VALUE` và `Integer.MAX_VALUE`. Không phải trường hợp nào cũng cần kiểm thử hết mọi cực trị; ưu tiên theo rủi ro và đường tính toán có thể tràn.

### 2.3. Oracle kiểm thử

**Test oracle** là cơ sở xác định đầu ra đúng cho một input: một công thức độc lập, bảng nghiệp vụ, invariant hoặc implementation tham chiếu đáng tin cậy.

Ví dụ test:

```java
assertEquals(
    price * quantity,
    price * quantity
);
```

không có giá trị: nó không gọi hàm đang test. Một test khác tính `expected` bằng **cùng một logic phức tạp được copy từ implementation** có thể lặp lại cùng bug. Tốt hơn là chọn input nhỏ có thể tính tay, dùng bảng đặc tả hoặc một oracle số học có miền lớn hơn.

## 3. Quy trình sáu bước để thiết kế bộ test từ hợp đồng

Trước khi viết `@Test`, hãy làm theo quy trình:

1. **Xác định contract**: kiểu, tiền điều kiện, hậu điều kiện, null policy, exception, thứ tự và side effect.
2. **Liệt kê các chiều dữ liệu**: số lượng, giá, trạng thái, độ dài, có/không, thứ tự, kiểu lỗi.
3. **Phân hoạch các chiều**: hợp lệ/không hợp lệ; rỗng/một/nhiều; âm/zero/dương; có phần tử hợp lệ/không có.
4. **Chọn biên**: sát điểm thay đổi hành vi và cực trị số học có rủi ro.
5. **Xác định oracle**: giá trị, kiểu lỗi, message cần giữ, bất biến đầu vào, trace hiệu ứng nếu có.
6. **Ưu tiên và tự động hóa**: test ví dụ, test tham số hóa, property/metamorphic test rồi bổ sung regression case từ bug thật.

Sơ đồ:

```text
  Mô tả nghiệp vụ
         │
         ▼
   Contract tường minh
         │
         ▼
   Lớp tương đương
         │
         ▼
   Giá trị biên
         │
         ▼
   Expected / Oracle
         │
         ▼
    Bộ test có tên
         │
         ▼
  Phản hồi → sửa contract
```

Một bảng quyết định nhỏ có thể tiết kiệm rất nhiều thời gian so với việc viết ngẫu nhiên hàng chục test rồi mới phát hiện không có case rỗng.

## 4. Ví dụ thứ nhất: parse số lượng thành giá trị hợp lệ

Xét hàm nhận một chuỗi từ form và trả kết quả parse. Ta chọn đặc tả **rõ ràng**:

- `null`, chuỗi rỗng, chuỗi toàn khoảng trắng: lỗi input không đúng định dạng.
- Chỉ chấp nhận các chữ số ASCII `0-9`, bắt đầu bằng `1-9`.
- Không chấp nhận dấu `+`, `-`, số 0 ở đầu, dấu cách ở đầu/cuối.
- `0` không hợp lệ.
- Chỉ nhận số trong khoảng `1..Integer.MAX_VALUE`.
- Giá trị vượt `Integer.MAX_VALUE` là lỗi vượt phạm vi **khác** lỗi cú pháp.
- Không ném exception cho lỗi dữ liệu dự kiến; trả kết quả có kiểu.

Đây là **một chính sách ví dụ**, không phải luật parse số nguyên cho mọi hệ thống.

### 4.1. Mô hình kiểu kết quả bằng sealed interface

```java
sealed interface QuantityParse
    permits QuantityParse.Valid, QuantityParse.Invalid {

    record Valid(int value) implements QuantityParse {
        public Valid {
            if (value <= 0) {
                throw new IllegalArgumentException("positive required");
            }
        }
    }

    record Invalid(String code) implements QuantityParse {
        public Invalid {
            java.util.Objects.requireNonNull(code, "code");
        }
    }
}
```

Hai nhánh là record, nên có `equals` và `hashCode` theo nội dung. Test có thể so sánh `new QuantityParse.Valid(1)` với kết quả trả về mà không cần kiểm tra identity.

### 4.2. Hàm cần kiểm thử

```java
static QuantityParse parseQuantity(String raw) {
    if (raw == null || !raw.matches("[1-9][0-9]*")) {
        return new QuantityParse.Invalid("invalid_format");
    }

    try {
        return new QuantityParse.Valid(
            Integer.parseInt(raw)
        );
    } catch (NumberFormatException exception) {
        return new QuantityParse.Invalid("out_of_range");
    }
}
```

`Integer.parseInt` có thể ném khi số vượt giới hạn. Nhưng ta **chỉ bắt** `NumberFormatException` cho một trường hợp đã định nghĩa. Hàm không ghi trạng thái ngoài; với cùng `raw`, nó trả nội dung kết quả như nhau.

**Điều cần nhớ:** Hàm này cố tình không `trim`. Nếu một test có input `" 5 "` và kỳ vọng Valid(5), test đó đang đề xuất **chính sách mới**, không kiểm tra đúng đặc tả đã nêu.

## 5. Phân hoạch chuỗi đầu vào: đừng chỉ có “đúng/sai”

Với `parseQuantity`, chia thành nhiều lớp thay vì một lớp “không hợp lệ” khổng lồ:

| Nhóm | Ví dụ đại diện | Kết quả kỳ vọng |
| --- | --- | --- |
| Tham chiếu thiếu | `null` | `Invalid("invalid_format")` |
| Chuỗi rỗng | `""` | `Invalid("invalid_format")` |
| Chỉ có khoảng trắng | `" "`, `"\t"` | `Invalid("invalid_format")` |
| Số zero | `"0"` | `Invalid("invalid_format")` |
| Dấu âm | `"-1"` | `Invalid("invalid_format")` |
| Dấu cộng | `"+1"` | `Invalid("invalid_format")` |
| Zero đứng trước | `"01"` | `Invalid("invalid_format")` |
| Ký tự khác chữ số ASCII | `"1a"`, `"1.2"` | `Invalid("invalid_format")` |
| Giá trị hợp lệ nhỏ | `"1"`, `"2"` | `Valid(1)`, `Valid(2)` |
| Giá trị hợp lệ thông thường | `"125"` | `Valid(125)` |
| Giá trị lớn nhất của int | `"2147483647"` | `Valid(Integer.MAX_VALUE)` |
| Vượt một đơn vị | `"2147483648"` | `Invalid("out_of_range")` |
| Chuỗi rất dài toàn chữ số | `"999999999999999999999"` | `Invalid("out_of_range")` |
| Số có khoảng trắng ngoài | `" 5 "` | `Invalid("invalid_format")` |
| Chữ số không phải ASCII | `"１２"` (fullwidth) | `Invalid("invalid_format")` |

Tại sao tách `invalid_format` và `out_of_range`? Vì đó là hai nhánh implementation khác nhau: kiểm tra mẫu chữ số và chuyển đổi sang `int`. Một bộ test chỉ kiểm tra “cả hai trả Invalid” mà không kiểm tra **mã lỗi** có thể bỏ sót bug phân loại lỗi.

### 5.1. Các biên kiểu số

Với chuỗi nguyên dương hợp lệ:

```text
"0"    → invalid_format
"1"    → Valid(1)
"2"    → Valid(2)
...
"2147483646" → Valid(...)
"2147483647" → Valid(Integer.MAX_VALUE)
"2147483648" → out_of_range
```

Chọn đầu ngay dưới và ngay trên giới hạn dễ bắt lỗi so sánh hoặc chuyển kiểu hơn so với chỉ test `"100"`.

### 5.2. Các ký tự số Unicode không tự được chấp nhận

Java có nhiều API nhận diện ký tự dạng số Unicode, nhưng regex `[0-9]` trong đặc tả này cố ý mô tả **chữ số ASCII**. Nếu ứng dụng phục vụ nhiều locale và cần nhận chữ số khác, phải sửa đặc tả, chuẩn hóa input và thêm test riêng.

## 6. JUnit 5: kiểm thử tham số hóa theo bảng phân hoạch

JUnit Jupiter hỗ trợ `@ParameterizedTest` để viết một ý định kiểm thử với nhiều input. Các ví dụ dưới đây dùng `org.junit.jupiter.params`, cần có dependency tương ứng trong dự án.

### 6.1. Test giá trị hợp lệ với `@CsvSource`

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

class QuantityParserTest {
    @ParameterizedTest
    @CsvSource({
        "1, 1",
        "2, 2",
        "125, 125",
        "2147483647, 2147483647"
    })
    void parsesValidQuantities(
        String raw,
        int expected
    ) {
        assertEquals(
            new QuantityParse.Valid(expected),
            parseQuantity(raw)
        );
    }
}
```

Trong ví dụ, `parseQuantity` là hàm static đặt trong lớp production/test được gọi tới. Nếu khai báo ở lớp `QuantityParser`, dùng `QuantityParser.parseQuantity(raw)`. Không cần test bằng mọi giá trị int; điều quan trọng là các lớp và biên đã được nhận diện.

### 6.2. Test cú pháp sai bằng `@ValueSource`

```java
import org.junit.jupiter.params.provider.ValueSource;

@ParameterizedTest
@ValueSource(strings = {
    "", " ", "\t", "0", "-1", "+1",
    "01", "1a", "1.2", " 5 ", "１２"
})
void rejectsMalformedInput(String raw) {
    assertEquals(
        new QuantityParse.Invalid("invalid_format"),
        parseQuantity(raw)
    );
}
```

`@ValueSource(strings=...)` không đưa tham số Java `null` vào. Nếu cần kiểm thử null, sử dụng `@NullSource` hoặc `@NullAndEmptySource` tùy mục tiêu.

### 6.3. Null cần một test riêng hoặc nguồn riêng

```java
import org.junit.jupiter.params.provider.NullSource;

@ParameterizedTest
@NullSource
void rejectsNull(String raw) {
    assertEquals(
        new QuantityParse.Invalid("invalid_format"),
        parseQuantity(raw)
    );
}
```

Nếu cùng một chính sách áp dụng cho null và chuỗi rỗng, có thể dùng `@NullAndEmptySource`. Nhưng **null và empty vẫn là hai giá trị khác nhau**; annotation chỉ giúp đưa cả hai vào cùng một phương thức test.

### 6.4. Test vượt miền số bằng `@MethodSource`

```java
import java.util.stream.Stream;
import org.junit.jupiter.params.provider.MethodSource;

@ParameterizedTest
@MethodSource("tooLargeInputs")
void rejectsOutOfRange(String raw) {
    assertEquals(
        new QuantityParse.Invalid("out_of_range"),
        parseQuantity(raw)
    );
}

static Stream<String> tooLargeInputs() {
    return Stream.of(
        "2147483648",
        "999999999999999999999"
    );
}
```

`@MethodSource` phù hợp với dữ liệu lớn hoặc cấu trúc phức tạp. Nó cũng hỗ trợ tạo từng `Arguments` chứa nhiều field; không nên nhồi một CSV khó đọc nếu expected là record, enum hoặc kết hợp nhiều đầu vào.

## 7. Phân hoạch không chỉ theo kiểu mà còn theo **ý nghĩa nghiệp vụ**

Một nguyên tắc quan trọng: **hai giá trị cùng hợp lệ vẫn có thể thuộc hai lớp cần test khác nhau**.

Ví dụ quy tắc phân loại số lượng:

```java
static String tier(int quantity) {
    if (quantity < 1 || quantity > 100) {
        throw new IllegalArgumentException("invalid quantity");
    }

    if (quantity <= 10) {
        return "SMALL";
    }

    if (quantity <= 50) {
        return "MEDIUM";
    }

    return "LARGE";
}
```

Phân hoạch hợp lệ không còn chỉ là `[1,100]` mà là:

| Lớp | Khoảng | Kỳ vọng |
| --- | --- | --- |
| Không hợp lệ dưới | `(-∞,0]` | Exception |
| SMALL | `[1,10]` | `"SMALL"` |
| MEDIUM | `[11,50]` | `"MEDIUM"` |
| LARGE | `[51,100]` | `"LARGE"` |
| Không hợp lệ trên | `[101,+∞)` | Exception |

Giá trị kiểm thử sát biên: `0,1,2,9,10,11,49,50,51,99,100,101`.

Nếu chỉ test `5` và `70`, có thể bỏ sót việc vô tình dùng `quantity < 10` thay vì `quantity <= 10`.

### 7.1. Biên bao gồm và biên loại trừ

Hai công thức:

```text
1 <= quantity <= 10
1 <= quantity < 10
```

khác nhau ở **quantity = 10**. Bởi vậy các test tại biên thường có sức phát hiện cao đối với lỗi off-by-one.

### 7.2. Miền rời rạc và miền liên tục

Với số nguyên, “ngay bên dưới” 10 là 9. Với số thực, không có một giá trị duy nhất “ngay bên dưới 10” nếu xét toán học liên tục. Trong kiểu `double`, có thể dùng `Math.nextDown(10.0)` và `Math.nextUp(10.0)` để chọn hai số biểu diễn liền kề, nhưng phải xem đó có phải độ chính xác/đơn vị nghiệp vụ mong muốn không.

Nếu giá là đơn vị cent nguyên hoặc `BigDecimal` có scale cố định, biên nên được chọn theo **đơn vị tiền hợp lệ**, không phải chỉ theo bit biểu diễn của double.

## 8. Thiết kế bộ test bằng bảng quyết định nhiều điều kiện

Đầu vào thực tế thường có nhiều chiều. Giả sử chính sách đặt hàng:

- Mã sản phẩm phải hiện diện và không blank.
- Số lượng từ 1 đến 100.
- Khách hàng phải đang hoạt động.
- Đơn hàng được giảm giá nếu là thành viên VIP.

Bảng quyết định:

| SKU hợp lệ | Quantity hợp lệ | Active | VIP | Kỳ vọng |
| --- | --- | --- | --- | --- |
| Không | Bất kỳ | Bất kỳ | Bất kỳ | Lỗi SKU |
| Có | Không | Bất kỳ | Bất kỳ | Lỗi quantity |
| Có | Có | Không | Bất kỳ | Lỗi inactive |
| Có | Có | Có | Không | Tạo đơn không giảm |
| Có | Có | Có | Có | Tạo đơn có giảm |

Cần thêm **quy tắc ưu tiên lỗi** nếu nhiều điều kiện sai đồng thời. Ví dụ SKU không hợp lệ và quantity = 0: trả lỗi nào trước? Nếu specification không nói, test không nên tự bịa thông điệp; cần xác nhận contract.

### 8.1. Không nhất thiết phải kiểm thử toàn bộ tích Descartes

Nếu có 10 cờ boolean độc lập, tất cả tổ hợp là `2^10 = 1024` case, chưa kể biên số. Không phải lúc nào cũng hiệu quả để chạy mọi tổ hợp.

Chiến lược thực tế:

1. Cover từng lớp tương đương.
2. Ưu tiên biên nguy hiểm.
3. Test những **tương tác có thể gây lỗi**, nhất là nhiều điều kiện cùng sai.
4. Dùng pairwise/covering array khi số chiều lớn và giả định các lỗi tương tác bậc thấp.
5. Dùng property-based testing để sinh thêm dữ liệu trong miền có quy tắc.

Pairwise **không chứng minh** mọi tương tác ba chiều, bốn chiều đều đúng. Nếu một invariant quan trọng liên quan đồng thời nhiều chiều, viết case riêng.

## 9. Một lõi tính giá thuần để kiểm thử biên số học

Ta chọn một ví dụ có đủ biên số: tính báo giá gồm số lượng, đơn giá nguyên VND và tỷ lệ giảm giá nguyên phần trăm. Contract:

- `quantity` dương.
- `unitPriceVnd >= 0`.
- `discountPercent` nằm trong `[0,100]`.
- `subtotalVnd = quantity × unitPriceVnd` phải nằm trong `long`.
- `discountVnd = floor(subtotalVnd × discountPercent / 100)`; vì các thành phần không âm, đây là làm tròn xuống.
- `totalVnd = subtotalVnd − discountVnd`.
- Vi phạm miền đầu vào: `IllegalArgumentException`.
- Tích số vượt phạm vi `long`: `ArithmeticException`.
- Không thực hiện I/O, không thay đổi đối số.

### 9.1. Kiểu kết quả

```java
record Quote(
    long subtotalVnd,
    long discountVnd,
    long totalVnd
) {}
```

Record có equality theo nội dung. Test có thể dùng `assertEquals(new Quote(...), actual)`; không nên dùng `==` để so identity object.

### 9.2. Implementation minh họa Java 17

```java
import java.math.BigInteger;

final class Pricing {
    private Pricing() {}

    static Quote quote(
        int quantity,
        long unitPriceVnd,
        int discountPercent
    ) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        if (unitPriceVnd < 0) {
            throw new IllegalArgumentException(
                "price must be nonnegative"
            );
        }

        if (discountPercent < 0 || discountPercent > 100) {
            throw new IllegalArgumentException(
                "discount outside [0,100]"
            );
        }

        long subtotal = Math.multiplyExact(
            (long) quantity,
            unitPriceVnd
        );

        // Trung gian được mở rộng để tránh tràn khi
        // subtotal * discountPercent vượt long.
        long discount = BigInteger.valueOf(subtotal)
            .multiply(BigInteger.valueOf(discountPercent))
            .divide(BigInteger.valueOf(100))
            .longValueExact();

        long total = subtotal - discount;

        return new Quote(subtotal, discount, total);
    }
}
```

Tại sao cần `BigInteger` ở phép nhân cho discount? Dù `subtotal` phù hợp `long`, phép nhân `subtotal * 100` có thể vượt `long`. Dùng một phép trung gian đủ lớn giúp giữ **quy tắc làm tròn được nêu** thay vì tự ý dùng double.

**Lưu ý:** Đây là quy tắc tiền tệ minh họa trong miền VND nguyên. Hệ thống kế toán thực có thể dùng `BigDecimal` và một chính sách scale/rounding khác. Khi thay policy, phải đổi cả hợp đồng và test.

## 10. Phân hoạch input của `Pricing.quote`

Có ba trục độc lập về giá trị:

### 10.1. Số lượng

| Lớp | Giá trị đại diện | Kỳ vọng |
| --- | --- | --- |
| Âm | `-1`, `Integer.MIN_VALUE` | IllegalArgumentException |
| Zero | `0` | IllegalArgumentException |
| Dương nhỏ | `1`, `2` | Hợp lệ nếu giá phù hợp |
| Dương lớn | `Integer.MAX_VALUE` | Hợp lệ hoặc overflow tùy giá |

### 10.2. Đơn giá

| Lớp | Giá trị đại diện | Kỳ vọng |
| --- | --- | --- |
| Âm | `-1L`, `Long.MIN_VALUE` | IllegalArgumentException |
| Zero | `0L` | Hợp lệ, subtotal = 0 |
| Dương nhỏ | `1L`, `100L` | Hợp lệ nếu tích phù hợp |
| Rất lớn | `Long.MAX_VALUE` | Có thể hợp lệ khi quantity = 1, overflow khi quantity >= 2 |

### 10.3. Tỷ lệ giảm

| Lớp | Giá trị đại diện | Kỳ vọng |
| --- | --- | --- |
| Dưới 0 | `-1` | IllegalArgumentException |
| Tại 0 | `0` | Giảm giá bằng 0 |
| Giữa khoảng | `1`, `50`, `99` | Công thức có chia nguyên |
| Tại 100 | `100` | Total bằng 0 |
| Trên 100 | `101` | IllegalArgumentException |

**Điểm mấu chốt:** `quantity` và `unitPriceVnd` riêng lẻ đều hợp lệ **chưa đủ**; phép nhân của chúng có thể overflow. Vì vậy phải có lớp **tương tác** giữa hai chiều, không chỉ test từng tham số tách rời.

## 11. Kiểm thử ranh giới phép nhân `long`

Với `quantity = 2`, giá cao nhất không tràn là `Long.MAX_VALUE / 2` (chia nguyên).

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PricingTest {
    @Test
    void acceptsLargestSafeUnitPriceForTwoUnits() {
        long unitPrice = Long.MAX_VALUE / 2;

        Quote result = Pricing.quote(2, unitPrice, 0);

        assertEquals(
            new Quote(
                unitPrice * 2,
                0L,
                unitPrice * 2
            ),
            result
        );
    }

    @Test
    void rejectsFirstUnitPriceThatOverflowsForTwoUnits() {
        long unitPrice = Long.MAX_VALUE / 2 + 1;

        assertThrows(
            ArithmeticException.class,
            () -> Pricing.quote(2, unitPrice, 0)
        );
    }
}
```

Đây là cặp test có sức phát hiện cao: **ngay tại biên hợp lệ** và **ngay ngoài biên**. Việc gọi `Math.multiplyExact` trong production được kiểm tra bằng oracle miền `long`: ta không copy trực tiếp implementation để quyết định expected.

### 11.1. Biên không nằm tại Long.MAX_VALUE cho mọi quantity

Nếu quantity = 100, đơn giá cao nhất an toàn khác khi quantity = 2:

```text
maximumSafeUnitPrice =
    floor(Long.MAX_VALUE / quantity)
```

Vì thế chọn chỉ `Long.MAX_VALUE` cho tham số giá không đủ. Miền hợp lệ của một tham số có thể **phụ thuộc vào tham số khác**.

### 11.2. Đầu vào sai đồng thời

```java
assertThrows(
    IllegalArgumentException.class,
    () -> Pricing.quote(0, Long.MAX_VALUE, 101)
);
```

Hàm trả lỗi quantity trước vì kiểm tra quantity đầu tiên. Nếu thứ tự lỗi là hợp đồng công khai, test nên kiểm tra cả **kiểu, message, side effects**; nếu không, test chỉ cần khẳng định tính từ chối với nhóm input này.

## 12. Kiểm thử chính sách giảm giá và chia nguyên

Một số giá trị rất dễ làm lộ off-by-one:

| Subtotal | Percent | Discount theo floor | Total |
| ---: | ---: | ---: | ---: |
| 0 | 10 | 0 | 0 |
| 1 | 10 | 0 | 1 |
| 9 | 10 | 0 | 9 |
| 10 | 10 | 1 | 9 |
| 11 | 10 | 1 | 10 |
| 99 | 10 | 9 | 90 |
| 100 | 10 | 10 | 90 |
| 101 | 10 | 10 | 91 |
| 100 | 0 | 0 | 100 |
| 100 | 100 | 100 | 0 |

Ví dụ JUnit:

```java
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;

@ParameterizedTest
@CsvSource({
    "1, 10, 0, 1",
    "9, 10, 0, 9",
    "10, 10, 1, 9",
    "11, 10, 1, 10",
    "99, 10, 9, 90",
    "100, 10, 10, 90",
    "101, 10, 10, 91",
    "100, 0, 0, 100",
    "100, 100, 100, 0"
})
void respectsIntegerDiscountPolicy(
    long unitPrice,
    int percent,
    long expectedDiscount,
    long expectedTotal
) {
    Quote actual = Pricing.quote(1, unitPrice, percent);

    assertEquals(
        expectedDiscount,
        actual.discountVnd()
    );

    assertEquals(
        expectedTotal,
        actual.totalVnd()
    );
}
```

Nếu chuyển công thức sang `Math.round` hoặc double, một số case sẽ thay kết quả. Test nhắm vào **đúng chính sách làm tròn**, không chỉ một vài giá trị tròn đẹp.

### 12.1. Một oracle độc lập cho dữ liệu lớn

Với bộ test property-based, có thể tính kỳ vọng bằng `BigInteger` rồi so với hàm đang test. Nhưng nếu production cũng dùng `BigInteger`, cần bổ sung **bảng ví dụ tính tay** để tránh một bug ở quy tắc chia/làm tròn bị lặp trong cả implementation và oracle.

## 13. Các trường hợp rỗng: không phải chỉ có `null`

Hãy phân biệt ít nhất sáu trạng thái:

| Trạng thái | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Tham chiếu null | `List<String> items = null` | Không có đối tượng List |
| Danh sách rỗng | `List.of()` | Có List, không có phần tử |
| Danh sách có chuỗi rỗng | `List.of("")` | Có một phần tử là chuỗi rỗng |
| Optional rỗng | `Optional.empty()` | Có cấu trúc Optional nhưng thiếu giá trị |
| Stream rỗng | `Stream.empty()` | Pipeline có 0 phần tử |
| Result lỗi | `Err("invalid")` | Có kết quả thất bại mang thông tin lỗi |

Các trạng thái trên không thể thay thế lẫn nhau.

```java
List<String> a = List.of();
List<String> b = List.of("");

System.out.println(a.size()); // 0
System.out.println(b.size()); // 1
```

Với `a`, không có phần tử nào để test chuỗi rỗng. Với `b`, có một phần tử rỗng cần xử lý. Một hàm giả định “mọi phần tử không rỗng” có thể cho kết quả khác giữa hai trường hợp.

### 13.1. Null policy thuộc về hợp đồng

Hàm nhận `List<T>` có thể:

1. Cấm null và ném `NullPointerException`.
2. Xem null như danh sách rỗng.
3. Trả một lỗi có kiểu.
4. Có quy tắc khác theo nghiệp vụ.

Không có một chính sách đúng cho mọi API. Khi refactor, đổi `null` thành `List.of()` có thể che lỗi dữ liệu nếu caller trước đây được báo sai định dạng.

## 14. Tập rỗng trong đại số: identity của phép gấp

Một trong các lý do FP xử lý collection rỗng tốt là các phép toán tổng hợp có **phần tử đơn vị** (*identity*):

```text
Cộng:    0 + x = x
Nhân:    1 × x = x
Ghép List: [] ++ xs = xs
And:     true && p = p
Or:      false || p = p
```

Với Stream Java:

```java
import java.util.List;

List<Integer> empty = List.of();

int sum = empty.stream()
    .mapToInt(Integer::intValue)
    .sum(); // 0

long count = empty.stream()
    .count(); // 0L

int product = empty.stream()
    .reduce(1, (a, b) -> a * b); // 1
```

Điều này là **hợp đồng của phép gấp có identity**, không phải tuyên bố rằng mọi trung bình, cực trị hay phân vị trên dữ liệu rỗng đều có ý nghĩa.

### 14.1. `reduce` không identity trả Optional

```java
java.util.Optional<Integer> max = empty.stream()
    .max(Integer::compareTo);

// Optional.empty()
```

Đó là một cách thể hiện “không có giá trị cực đại” thay vì tự gán một số sentinel có thể trùng với dữ liệu hợp lệ.

### 14.2. Đừng chọn identity sai chỉ để tránh Optional

```java
int wrongMin = List.of(7, 3, 5).stream()
    .reduce(0, Integer::min);

// wrongMin = 0, trong khi min của dữ liệu là 3.
```

Nếu dùng identity `0` cho phép min trên miền số dương, kết quả có thể luôn là 0. Đây là một bug logic, không phải vấn đề cú pháp. Dùng `min` trả `OptionalInt`/`Optional<T>`, hoặc một identity thực sự hợp lệ với miền được chứng minh.

## 15. Stream rỗng: `anyMatch`, `allMatch` và `noneMatch`

Ba phép match trả kết quả khác nhau trên Stream rỗng:

```java
import java.util.stream.Stream;

boolean any = Stream.<Integer>empty()
    .anyMatch(n -> n > 0); // false

boolean all = Stream.<Integer>empty()
    .allMatch(n -> n > 0); // true

boolean none = Stream.<Integer>empty()
    .noneMatch(n -> n > 0); // true
```

Vì:

```text
anyMatch(p)  ≡ tồn tại x thỏa p(x)
allMatch(p)  ≡ với mọi x, p(x)
noneMatch(p) ≡ không tồn tại x thỏa p(x)
```

Ở tập rỗng không có phần tử làm bằng chứng tồn tại, nên `anyMatch` false. Cũng không có phần tử làm phản ví dụ cho mệnh đề mọi phần tử, nên `allMatch` true. `noneMatch` true vì không có phần tử thỏa predicate.

### 15.1. Biến luật logic thành test nghiệp vụ

Nếu một nhóm phê duyệt cần **ít nhất một thành viên và tất cả đã duyệt**, hàm đúng là:

```java
static boolean approved(
    List<Boolean> approvals
) {
    java.util.Objects.requireNonNull(
        approvals,
        "approvals"
    );

    return !approvals.isEmpty()
        && approvals.stream()
            .allMatch(Boolean::booleanValue);
}
```

Bảng test:

| Input | Kết quả |
| --- | --- |
| `[]` | `false` |
| `[true]` | `true` |
| `[false]` | `false` |
| `[true,true]` | `true` |
| `[true,false]` | `false` |

Các test phủ **rỗng, một phần tử, nhiều phần tử**, cùng vị trí false trong danh sách. Với `List.of(true, null)` không thể xây List do `List.of` cấm null; nếu nguồn thật có thể chứa null, tạo bằng API khác và xác định chính sách null.

### 15.2. Đừng dựa vào số lần callback để đo tính đúng

`allMatch` có thể short-circuit. Test nên kiểm tra **boolean và các điều kiện nghiệp vụ**, không cố assert predicate được gọi đúng một số lần trên parallel stream.

## 16. Giá trị rỗng trong `Optional`: absent khác present nhưng chứa rỗng

`Optional.ofNullable` cho empty khi tham số null, nhưng **chuỗi rỗng vẫn là giá trị có mặt**:

```java
import java.util.Optional;

Optional<String> absent =
    Optional.ofNullable(null);

Optional<String> presentEmpty =
    Optional.of("");

System.out.println(absent.isEmpty()); // true
System.out.println(presentEmpty.isPresent()); // true
```

`Optional<String>` phân biệt được:

```text
None
Some("")
Some("A")
```

Một bộ test chỉ có `Optional.empty()` và `Optional.of("A")` sẽ bỏ sót chính sách với `Some("")`.

### 16.1. Mapper trả null trong Optional

```java
Optional<String> result = Optional.of("A")
    .map(value -> (String) null);

// result.isEmpty() == true
```

Theo hợp đồng `Optional.map`, kết quả mapper null được chuyển thành empty. Trong khi đó `flatMap` yêu cầu callback trả **một Optional khác null**:

```java
// Ném NullPointerException khi Optional đầu có giá trị:
// Optional.of("A")
//     .flatMap(value -> (Optional<String>) null);
```

Đây là hai lớp cần phân hoạch: **đầu vào Optional rỗng/hiện diện** và **hành vi callback** khi được gọi. Nếu callback không bao giờ được phép trả null, một test phát hiện null có thể là kiểm thử bảo vệ contract, không phải cho phép mất dữ liệu âm thầm.

## 17. Optional từ phép tìm kiếm: test đầu, giữa, cuối và không tìm thấy

Một hàm:

```java
static Optional<Integer> findFirstEven(
    List<Integer> values
) {
    return values.stream()
        .filter(n -> n % 2 == 0)
        .findFirst();
}
```

có ít nhất năm nhóm:

| Input | Kỳ vọng |
| --- | --- |
| `[]` | `Optional.empty()` |
| `[1,3,5]` | `Optional.empty()` |
| `[2,3,4]` | `Optional.of(2)` |
| `[1,2,4]` | `Optional.of(2)` |
| `[1,3,4]` | `Optional.of(4)` |

Thêm `[4,2]` để kiểm tra “đầu tiên” theo encounter order: kết quả phải là `4`, không phải `2` nhỏ nhất.

### 17.1. `findFirst` khác `findAny`

`findFirst` trên List stream có thứ tự bảo toàn phần tử đầu theo thứ tự gặp. `findAny` cho phép trả bất kỳ phần tử nào và không nên được test bằng cách assert một phần tử cố định khi có nhiều lựa chọn.

Với `findAny`, oracle nên kiểm tra:

```text
Nếu có phần tử phù hợp:
    kết quả hiện diện
    giá trị thuộc nguồn
    giá trị thỏa điều kiện

Nếu không có phần tử phù hợp:
    kết quả rỗng
```

Đây là ví dụ quan trọng: **oracle phải phù hợp với hợp đồng**, không phù hợp với sự tình cờ của một lần chạy.

### 17.2. Nguồn có phần tử null

`List.of(null)` ném NPE ngay khi tạo; để test danh sách có null, dùng `Arrays.asList((Integer) null)` hoặc một List cho phép null.

Nếu predicate tự unbox `Integer` như `n % 2`, null có thể gây NPE. Đừng âm thầm thêm `filter(Objects::nonNull)` khi hợp đồng cũ yêu cầu từ chối dữ liệu không hợp lệ.

## 18. Phân hoạch kích thước collection: 0, 1, 2, N và rất lớn

Khi một hàm xử lý `List<T>`, kích thước thường là một chiều phân hoạch độc lập:

| Kích thước | Rủi ro thường gặp |
| --- | --- |
| 0 | Identity sai, `get(0)`, chia cho 0 |
| 1 | Giả định có phần tử kế tiếp/trước |
| 2 | Phép gộp đầu tiên, sắp xếp/tie |
| N nhỏ | Thứ tự, trùng lặp, null giữa danh sách |
| N lớn | Tràn count/sum, bộ nhớ, hiệu năng, stack |
| Vô hạn/lazy | Không kết thúc, giới hạn, short-circuit |

Ví dụ tính trung bình bằng cách lấy tổng rồi chia:

```java
static OptionalDouble meanOf(
    List<Integer> values
) {
    if (values.isEmpty()) {
        return OptionalDouble.empty();
    }

    long sum = values.stream()
        .mapToLong(Integer::longValue)
        .sum();

    return OptionalDouble.of(
        (double) sum / values.size()
    );
}
```

Test cần phân biệt **rỗng** với **trung bình thật sự bằng 0.0**:

```java
assertTrue(meanOf(List.of()).isEmpty());

assertEquals(
    0.0,
    meanOf(List.of(-1, 1)).orElseThrow()
);
```

**Giới hạn:** tổng long vẫn có thể tràn nếu danh sách đủ lớn; average double có thể mất độ chính xác khi giá trị rất lớn. Với miền input yêu cầu độ chính xác tuyệt đối, cần chính sách BigInteger/BigDecimal hoặc phép tổng có kiểm tra.

## 19. Các collector trên nguồn rỗng: giá trị mặc định có thể gây hiểu nhầm

Java Collectors có nhiều hành vi rỗng cần test:

| Phép toán | Stream rỗng |
| --- | --- |
| `Collectors.counting()` | `0L` |
| `Collectors.summingInt(...)` | `0` |
| `Collectors.summingLong(...)` | `0L` |
| `Collectors.averagingInt(...)` | `0.0` |
| `Collectors.averagingLong(...)` | `0.0` |
| `Collectors.summarizingInt(...)` | Count 0, Sum 0, Average 0.0 |
| `Stream.min(...)` | `Optional.empty()` |
| `Stream.max(...)` | `Optional.empty()` |
| `groupingBy(...)` từ nguồn rỗng | Map rỗng |

### 19.1. Average bằng 0 không có nghĩa đã có dữ liệu

```java
double average = List.<Integer>of().stream()
    .collect(
        java.util.stream.Collectors.averagingInt(
            Integer::intValue
        )
    );

// average == 0.0
```

Nếu UI cần phân biệt “không có số liệu” và “trung bình là 0”, cần giữ count hoặc trả `OptionalDouble` theo hợp đồng.

### 19.2. `IntSummaryStatistics` rỗng có min/max sentinel

```java
var stats = java.util.stream.IntStream.empty()
    .summaryStatistics();

System.out.println(stats.getCount());   // 0
System.out.println(stats.getSum());     // 0
System.out.println(stats.getAverage()); // 0.0
System.out.println(stats.getMin());     // Integer.MAX_VALUE
System.out.println(stats.getMax());     // Integer.MIN_VALUE
```

Đây là giá trị khởi tạo cho phép tích lũy, **không phải min/max nghiệp vụ của tập rỗng**. Test báo cáo nên bảo đảm code **không hiển thị sentinel như số đo hợp lệ**.

### 19.3. Grouping và partitioning khác nhau khi không có phần tử

`groupingBy` trên nguồn rỗng trả Map rỗng. `partitioningBy` trả Map với hai khóa `true`/`false` theo hợp đồng, sử dụng kết quả downstream cho mỗi nhánh dù một nhánh không có phần tử.

```java
var counts = List.<Integer>of().stream()
    .collect(java.util.stream.Collectors.partitioningBy(
        n -> n > 0,
        java.util.stream.Collectors.counting()
    ));

// counts.get(true) == 0L
// counts.get(false) == 0L
```

Điều này cần test nếu UI quyết định hiển thị hai hạng mục, kể cả khi một hạng mục không có bản ghi.

## 20. `sequence` và `traverse`: tập rỗng là một trường hợp thành công

Trong FP, `sequence` biến một danh sách các kết quả tùy chọn thành một kết quả tùy chọn chứa danh sách:

```text
List<Optional<T>>
       │
       ▼
Optional<List<T>>
```

Hợp đồng thường là:

- Nếu mọi Optional có giá trị: Some(List các giá trị).
- Nếu bất kỳ Optional rỗng: None.
- Nếu **danh sách đầu vào rỗng**: `Optional.of(List.of())`.

Đây là luật identity/empty product: không có phần tử nào thất bại, nên điều kiện “tất cả phải có” được thỏa một cách rỗng.

### 20.1. Implementation Java 17

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

static <T> Optional<List<T>> sequence(
    List<Optional<T>> input
) {
    Objects.requireNonNull(input, "input");

    List<T> output = new ArrayList<>(input.size());

    for (Optional<T> item : input) {
        Objects.requireNonNull(item, "item");

        if (item.isEmpty()) {
            return Optional.empty();
        }

        output.add(item.orElseThrow());
    }

    return Optional.of(List.copyOf(output));
}
```

### 20.2. Bảng test quan trọng

```java
assertEquals(
    Optional.of(List.of()),
    sequence(List.<Optional<Integer>>of())
);

assertEquals(
    Optional.of(List.of(1)),
    sequence(List.of(Optional.of(1)))
);

assertEquals(
    Optional.of(List.of(1, 2)),
    sequence(List.of(
        Optional.of(1),
        Optional.of(2)
    ))
);

assertTrue(
    sequence(List.of(
        Optional.of(1),
        Optional.<Integer>empty()
    )).isEmpty()
);
```

Nếu nghiệp vụ đòi **ít nhất một dòng**, phải kiểm tra điều kiện riêng. Không nên sửa định nghĩa `sequence` tổng quát để trả None cho danh sách rỗng rồi phá luật gộp của abstraction.

### 20.3. Tránh mất dữ liệu khi “bỏ các Optional rỗng”

```java
List<Integer> present = List.of(
    Optional.of(1),
    Optional.<Integer>empty(),
    Optional.of(3)
).stream().flatMap(Optional::stream).toList();

// [1, 3]
```

Phép này có ý nghĩa **chấp nhận một phần**, không tương đương `sequence` kiểu “tất cả phải có”. Với CSV/batch, nó còn làm mất vị trí lỗi; test cần phản ánh chính sách đang thực sự muốn.

## 21. Test `Result` và tính đúng đắn của short-circuit

Giả sử có một kiểu `Result<T,E>` gồm `Ok(value)` và `Err(error)`, với quy tắc:

- `map` chỉ biến đổi Ok.
- `flatMap` tiếp tục khi Ok, giữ Err khi thất bại.
- `mapError` chỉ biến đổi lỗi.
- Kết quả lỗi không tự ném exception từ ngữ cảnh chỉ vì có Err.

Các lớp tương đương tối thiểu cho `flatMap`:

| Đầu vào | Callback | Kỳ vọng |
| --- | --- | --- |
| Ok | Trả Ok | Ok đã biến đổi |
| Ok | Trả Err | Err mới |
| Err | Không được gọi | Giữ Err ban đầu |

Test callback **không chạy trên Err** là hữu ích vì liên quan tới contract short-circuit:

```java
java.util.concurrent.atomic.AtomicInteger calls =
    new java.util.concurrent.atomic.AtomicInteger();

// Giả sử Result.err(...) và flatMap(...) theo hợp đồng trên.
Result<Integer, String> original = Result.err("bad");

Result<Integer, String> after = original.flatMap(value -> {
    calls.incrementAndGet();
    return Result.ok(value + 1);
});

// calls.get() == 0.
// after.equals(Result.err("bad")) == true.
```

Ở đây `AtomicInteger` chỉ là công cụ quan sát trong test; nó **không phải mẫu viết callback thuần trong production**. Với API generic, test thêm trường hợp callback trả `null` nếu contract cấm null.

## 22. Luật Functor/Monad cũng có miền dữ liệu cần phân hoạch

Các luật đại số là một nguồn oracle mạnh, nhưng phải nêu đúng tiền điều kiện.

### 22.1. Identity cho `map`

```text
fa.map(identity) = fa
```

Với Optional:

```java
import java.util.function.Function;

Optional<Integer> present = Optional.of(5);
Optional<Integer> absent = Optional.empty();

assertEquals(
    present,
    present.map(Function.identity())
);

assertEquals(
    absent,
    absent.map(Function.identity())
);
```

Chỉ test Some mà quên None sẽ bỏ sót một nhánh quan trọng của abstraction.

### 22.2. Composition của `map`

```text
fa.map(f).map(g)
    =
fa.map(x -> g(f(x)))
```

Nên chọn thêm những hàm f/g có kết quả tại ranh giới, như:

- Số nguyên 0.
- Chuỗi rỗng.
- Danh sách rỗng.
- Một giá trị dài đúng giới hạn.

**Nhưng** `Optional.map` của JDK chuyển mapper trả null thành Empty, khiến các luật Functor tổng quát có thể không giữ dưới mọi callback nullable. Hãy phát biểu luật trên **những hàm thuần, tổng và tuân hợp đồng non-null** trong phạm vi đã chọn.

### 22.3. Monad `flatMap`

Ba luật thường dùng:

```text
Left identity:
    of(a).flatMap(f) = f(a)

Right identity:
    m.flatMap(Optional::of) = m

Associativity:
    m.flatMap(f).flatMap(g)
       = m.flatMap(a -> f(a).flatMap(g))
```

Tạo test với **Some và None**, hàm trả Some và hàm trả None. Nếu chỉ thử `f(n) = Optional.of(n+1)`, test không bao phủ nhánh thất bại.

### 22.4. Không ép luật vào callback có hiệu ứng

Nếu `f` đọc đồng hồ, cập nhật bộ đếm, sử dụng random hoặc truy vấn DB, refactor hợp thành có thể đổi số lần/timing của hiệu ứng. Luật thuần không phải bằng chứng tương đương cho mọi callback tùy ý trong Java.

## 23. Kiểm thử null và collection mutable: quan sát alias

Một lỗi dễ bỏ sót khi “chuyển sang lập trình hàm” là giả định rằng record hoặc Optional **tự làm bất biến sâu**.

```java
record Basket(List<String> items) {}

List<String> source = new java.util.ArrayList<>();
source.add("A");

Basket basket = new Basket(source);
source.add("B");

System.out.println(basket.items()); // [A, B]
```

Một test chỉ so sánh `basket.items()` ngay khi tạo sẽ không phát hiện alias.

### 23.1. Nếu contract yêu cầu snapshot

```java
record SafeBasket(List<String> items) {
    SafeBasket {
        items = List.copyOf(items);
    }
}
```

Test:

```java
List<String> source =
    new java.util.ArrayList<>(List.of("A"));

SafeBasket basket = new SafeBasket(source);

source.add("B");

assertEquals(
    List.of("A"),
    basket.items()
);

assertThrows(
    UnsupportedOperationException.class,
    () -> basket.items().add("C")
);
```

Với `List<String>`, String là immutable nên ví dụ có snapshot nội dung như mong muốn. Với `List<MutablePerson>`, `List.copyOf` chỉ bảo vệ cấu trúc danh sách, **không sao chép sâu từng Person**. Test phải bao gồm việc sửa trạng thái phần tử bên trong nếu hợp đồng đòi bất biến sâu.

### 23.2. Khác biệt `Stream.toList()` và `Collectors.toCollection`

`Stream.toList()` trả một List unmodifiable. Nếu API cũ trả `ArrayList` mutable, đổi sang `toList()` có thể phá caller. Bên cạnh test nội dung, phải test **khả năng sửa** nếu đó là một phần hợp đồng.

## 24. Biên với số thực: xấp xỉ, NaN, infinity và signed zero

`double` có những lớp dữ liệu mà số nguyên không có:

| Lớp | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Giá trị hữu hạn âm | `-1.5` | Chính sách chấp nhận |
| Âm zero | `-0.0` | Quy tắc equality/so sánh |
| Dương zero | `0.0` | Ranh giới zero |
| Giá trị hữu hạn dương | `1.5` | Kết quả gần đúng |
| Rất nhỏ/subnormal | `Double.MIN_VALUE` | Underflow/precision |
| Rất lớn hữu hạn | `Double.MAX_VALUE` | Overflow khi tính |
| NaN | `Double.NaN` | Validation/chính sách |
| Dương/âm vô cực | `Double.POSITIVE_INFINITY` | Validation/chính sách |

Nếu nghiệp vụ yêu cầu một số đo **hữu hạn**, test:

```java
static boolean validReading(double value) {
    return Double.isFinite(value);
}

assertFalse(validReading(Double.NaN));
assertFalse(validReading(Double.POSITIVE_INFINITY));
assertFalse(validReading(Double.NEGATIVE_INFINITY));
assertTrue(validReading(0.0));
assertTrue(validReading(-0.0));
```

### 24.1. Tránh `==` cho kết quả tính toán số thực tổng quát

```java
double actual = 0.1 + 0.2;
double expected = 0.3;

assertEquals(expected, actual, 1e-12);
```

Dung sai `1e-12` chỉ phù hợp nếu có ý nghĩa với miền giá trị và phép toán. Với số liệu lớn, có thể cần tolerance tương đối hoặc theo đơn vị đo; với tiền, thường nên chọn decimal/nguyên đơn vị thay vì dựa vào double.

### 24.2. NaN cần một oracle riêng

`Double.NaN == Double.NaN` theo toán tử `==` trong Java là false. Nếu code có chính sách trả NaN, test phải dùng cách kiểm tra tương ứng như `Double.isNaN(actual)`, không dùng logic so sánh số thực thông thường.

### 24.3. Dấu zero có thể có ý nghĩa ở tầng bit

`-0.0` và `0.0` bằng nhau theo toán tử số học `==`, nhưng một số phép tính như `1.0 / x` cho `-Infinity` và `+Infinity` tương ứng. Chỉ kiểm tra phân biệt signed zero nếu hợp đồng thực sự quan tâm; đừng mở rộng test vô mục đích.

## 25. Phép cộng gấp và tràn số: test miền hợp lệ của quy luật

Xét:

```java
static long sumAmounts(List<Long> amounts) {
    return amounts.stream()
        .mapToLong(Long::longValue)
        .sum();
}
```

Phép tổng primitive `long` có thể **tràn** mà không ném lỗi. Nếu nghiệp vụ là tổng tiền chính xác, một test chỉ với `[1,2,3]` chưa đủ.

```java
List<Long> large = List.of(
    Long.MAX_VALUE,
    1L
);

// sumAmounts(large) không trả tổng toán học chính xác.
```

Có hai hướng thiết kế cần test khác nhau:

- **Hợp đồng cũ cho phép wraparound** theo số học Java: test bảo toàn hành vi cũ nếu refactor thuần.
- **Hợp đồng mới cấm overflow**: dùng `Math.addExact` hoặc kiểu lớn hơn và test rằng đầu vào vượt miền được báo lỗi.

Không được tự ý đổi từ hướng thứ nhất sang thứ hai trong một commit được quảng bá là “chỉ refactor”. Chúng là **hai specification khác nhau**.

### 25.1. Tính kết hợp có miền

Về số nguyên toán học:

```text
(a+b)+c = a+(b+c)
```

Nhưng khi dùng `Math.addExact`, một cách nhóm có thể ném overflow ở trung gian trong khi cách khác chưa ném, nếu có các giá trị dương/âm lớn bù trừ. Vì vậy property test cho phép gộp song song phải xác định **miền số an toàn** hoặc dùng `BigInteger` làm oracle độc lập.

### 25.2. So sánh tổng với kết quả trung gian

Nếu chỉ quan tâm tổng cuối và mọi số không âm, có thể chọn những bộ dữ liệu có `sum <= Long.MAX_VALUE` để tránh overflow ở mọi tổng con. Với giá trị âm/dương, phải thận trọng hơn.

## 26. Tính rỗng trong các bước lọc, nhóm và chuyển đổi

Một danh sách **không rỗng** có thể biến thành Stream rỗng **sau khi filter**:

```java
List<Integer> values = List.of(1, 3, 5);

var even = values.stream()
    .filter(n -> n % 2 == 0)
    .toList();

// even.isEmpty() == true.
```

Bởi vậy test không chỉ xét kích thước **nguồn**, mà phải xét kích thước sau các phép biến đổi.

### 26.1. Rỗng do lọc khác lỗi dữ liệu

Nếu dữ liệu đầu vào có bản ghi null và hàm dùng `filter(Objects::nonNull)`, kết quả rỗng có thể có nghĩa “mọi bản ghi đã bị loại”. Nếu hợp đồng yêu cầu **từ chối dữ liệu lỗi**, việc lọc làm mất thông tin và test phải bắt được.

### 26.2. Group sau lọc có thể không chứa khóa

```java
record Sale(String category, boolean paid, long amount) {}

List<Sale> sales = List.of(
    new Sale("book", false, 100L),
    new Sale("pen", true, 50L)
);

var paid = sales.stream()
    .filter(Sale::paid)
    .collect(java.util.stream.Collectors.groupingBy(
        Sale::category,
        java.util.stream.Collectors.counting()
    ));

// "book" không xuất hiện trong Map.
```

Nếu muốn giữ nhóm `book` với số lượng 0, `Collectors.filtering` ở downstream của `groupingBy` có thể là lựa chọn đúng:

```java
var paidPerCategory = sales.stream()
    .collect(java.util.stream.Collectors.groupingBy(
        Sale::category,
        java.util.stream.Collectors.filtering(
            Sale::paid,
            java.util.stream.Collectors.counting()
        )
    ));

// "book" -> 0; "pen" -> 1.
```

Đó là một **sự khác biệt hợp đồng**. Test cần thể hiện chuyện “không có khóa” và “có khóa với giá trị 0” là hai trạng thái khác nhau.

## 27. Thời gian cũng có biên: trước, đúng lúc và sau deadline

Đối với ứng dụng có thời hạn, điều kiện thường là:

```java
static boolean expiredAt(
    java.time.Instant deadline,
    java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

Định nghĩa này xem **đúng bằng deadline là đã hết hạn**.

Chọn các giá trị:

```java
import java.time.Instant;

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

Nếu dùng `deadline.isBefore(now)`, trường hợp **bằng deadline** sẽ khác. Đó là một lỗi biên điển hình.

### 27.1. Không để test phụ thuộc `Instant.now()` thật

Đọc đồng hồ trong test khiến kết quả có thể thay đổi theo thời điểm thực thi. Dùng một `Instant` tường minh hoặc inject `Clock.fixed` vào adapter.

### 27.2. Múi giờ và daylight saving time

Nếu nghiệp vụ dựa vào ngày giờ địa phương, ranh giới đổi ngày, DST gap/overlap hoặc múi giờ người dùng có thể tạo lớp tương đương mới. `Instant` biểu diễn một thời điểm UTC, còn `LocalDateTime` không chứa timezone. Đừng dùng phép so sánh timestamp UTC để tự suy một quy tắc “hết hạn lúc 17:00 địa phương” mà chưa xác định `ZoneId`.

## 28. Thứ tự, duplicate và equality là những chiều phân hoạch

Với collection, số phần tử không phải thông tin duy nhất. Cùng những giá trị có thể xuất hiện theo thứ tự khác nhau hoặc lặp lại:

```text
[]               rỗng
[A]              một phần tử
[A, A]           hai phần tử trùng
[A, B]           hai phần tử phân biệt
[B, A]           cùng tập giá trị, thứ tự khác
[A, null]        có phần tử null
```

Ví dụ muốn chọn phần tử đầu tiên thỏa điều kiện: thứ tự là phần của hợp đồng. Muốn đếm số phần tử duy nhất: duplicate là phần của hợp đồng. Muốn tổng: duplicate được cộng **nhiều lần** trừ khi đặc tả nói phải loại.

### 28.1. Map không mặc định có thứ tự

`HashMap` và kết quả mặc định của `groupingBy` không cam kết thứ tự lặp có ý nghĩa nghiệp vụ. Test không nên assert thứ tự các entry nếu API không yêu cầu. Nếu cần báo cáo sorted, dùng `TreeMap`/sort ở ranh giới và test đúng quy tắc đó.

### 28.2. Equality theo nội dung khác identity

Record trong Java thường có `equals` theo component. Test nên dùng `assertEquals` khi so giá trị thay vì `assertSame`, trừ khi **giữ nguyên instance** thực sự là một yêu cầu của ứng dụng OOP cũ.

## 29. Test hàm thuần: đầu ra đúng và đầu vào không bị sửa

Với một phép biến đổi danh sách:

```java
static List<Integer> doubled(
    List<Integer> input
) {
    return input.stream()
        .map(n -> n * 2)
        .toList();
}
```

Một test đầy đủ hơn:

```java
import java.util.ArrayList;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;

@Test
void doublesWithoutModifyingInput() {
    List<Integer> input = new ArrayList<>(
        List.of(1, 2, 3)
    );

    List<Integer> before = List.copyOf(input);

    List<Integer> output = doubled(input);

    assertEquals(List.of(2, 4, 6), output);
    assertEquals(before, input);
}
```

Hàm này dùng phép nhân `int` có thể overflow; nếu contract yêu cầu toán học nguyên chính xác, test thêm `Integer.MAX_VALUE` và chính sách overflow. Nếu contract chỉ dùng số nhỏ, ghi rõ miền để không suy rộng tùy ý.

### 29.1. Đừng khẳng định “pure” chỉ nhờ không có setter trong hàm

Hàm có thể đọc biến global, gọi clock, ghi log, sửa phần tử mutable trong danh sách hoặc gọi một callback có hiệu ứng. Test không sửa input giúp bắt **một lớp sai sót**, nhưng cần review dependency và khả năng alias để khẳng định ranh giới hiệu ứng.

## 30. Property-based testing: sinh dữ liệu theo miền và co nhỏ phản ví dụ

Ví dụ thủ công rất tốt để khóa các biên quan trọng, nhưng không thể tự bao phủ vô số tổ hợp. **Property-based testing** chọn nhiều input từ miền xác định rồi kiểm tra **tính chất bất biến**.

Với `Pricing.quote`, ta có thể kiểm tra:

```text
Với mọi quantity > 0,
unitPriceVnd >= 0,
discountPercent ∈ [0,100],
và subtotal phù hợp long:

    subtotalVnd >= 0
    discountVnd >= 0
    discountVnd <= subtotalVnd
    totalVnd = subtotalVnd - discountVnd
    0 <= totalVnd <= subtotalVnd
```

Chú ý quan hệ cần giới hạn input để hàm **không overflow**. Nếu dùng generator ngẫu nhiên tạo cả input không hợp lệ, phải tách thành property “bị từ chối đúng” thay vì kỳ vọng luôn có Quote.

### 30.1. Generator tốt không chỉ lấy giá trị đồng đều ngẫu nhiên

Nếu lượng dữ liệu rất lớn, các số tại biên như 0, 1, 100, 101, `Long.MAX_VALUE` có xác suất được chọn rất thấp khi lấy random đều trên toàn miền.

Generator nên ưu tiên:

- Các giá trị biên và lân cận.
- Dữ liệu rỗng, một phần tử, nhiều phần tử.
- Null theo chính sách nguồn.
- Lặp, thứ tự đảo, dữ liệu đã sorted/chưa sorted.
- Các tổ hợp làm tràn phép nhân/tổng.
- Các chuỗi rất dài, Unicode, whitespace.
- Trường hợp bình thường có phân phối đại diện.

### 30.2. Shrinking

Một framework property-based tốt thường cố **thu nhỏ phản ví dụ**: nếu một List 1.000 phần tử làm sai, nó tìm List ngắn hơn hoặc số nhỏ hơn vẫn làm sai. Mục tiêu không phải tạo nhiều test vô danh, mà là **tìm case đơn giản đủ chứng minh bug**.

Trong tài liệu này không phụ thuộc một thư viện property-based cụ thể. Các thư viện như jqwik hoặc QuickTheories có API riêng và version thay đổi; khi áp dụng cần kiểm tra dependency thực tế của dự án.

### 30.3. Giữ seed để tái lập

Với dữ liệu được sinh ngẫu nhiên, báo cáo lỗi nên lưu **seed và phản ví dụ đã thu nhỏ** để có thể tái lập. Nếu một bug chỉ xảy ra trong một lịch chạy song song, seed dữ liệu **không tự tái lập được lịch thread**; cần cơ chế kiểm thử đồng thời tương ứng.

## 31. Metamorphic testing: test quan hệ giữa nhiều lần gọi

Khi không dễ biết kết quả chính xác cho mọi input, ta có thể kiểm tra **quan hệ hợp lệ** giữa các lần biến đổi input.

Ví dụ với hàm nhân đôi trong miền không overflow:

```text
doubled(xs ++ ys)
    =
doubled(xs) ++ doubled(ys)
```

Với `xs = [1,2]` và `ys = [3]`:

```java
List<Integer> left = doubled(
    List.of(1, 2, 3)
);

List<Integer> right = new ArrayList<>(
    doubled(List.of(1, 2))
);
right.addAll(doubled(List.of(3)));

assertEquals(left, right);
```

Luật này kiểm tra việc `doubled` bảo toàn thứ tự và phân phối qua phép nối List. Nó không đúng cho mọi hàm xử lý danh sách: một hàm `sorted`, `distinct` hoặc “thêm phần tử tổng kết” có thể có luật khác.

### 31.1. Property phải có tiền điều kiện

Với một hàm dùng `Math.addExact`, phép ghép có thể ném lỗi trong một thứ tự cộng nhất định. Với số thực, đổi thứ tự nhóm có thể thay sai số. Đừng gọi một tính chất “luật FP” mà không ghi rõ miền và loại tương đương mong muốn.

## 32. Pairwise testing và các tương tác có rủi ro cao

Giả sử một API có các chiều:

| Chiều | Lớp |
| --- | --- |
| Danh sách | Rỗng / một / nhiều |
| Khách hàng | VIP / thường |
| Giá | Zero / dương / near-overflow |
| Dữ liệu SKU | Hợp lệ / thiếu |
| Chế độ | Tuần tự / song song |

Đếm toàn bộ tổ hợp: `3 × 2 × 3 × 2 × 2 = 72`. Trong khi đó, pairwise có thể chọn một tập case nhỏ hơn để bảo đảm **mỗi cặp giá trị của hai chiều** xuất hiện ít nhất một lần.

Nhưng nếu bug chỉ xảy ra khi **danh sách rỗng + VIP + giá zero**, một bộ pairwise nào đó có thể không chứa đúng ba điều kiện cùng lúc. Vì vậy:

- Dùng pairwise làm **bổ sung** để giảm chi phí tổ hợp.
- Viết explicit regression case cho những tương tác đã biết là nguy hiểm.
- Không xóa các test biên/empty quan trọng chỉ vì có tool tạo pairwise.

## 33. Kiểm thử các nhánh của một phép nối phụ thuộc

Xét pipeline:

```text
findCustomer(id) : Optional<Customer>
       │ flatMap
       ▼
findAddress(customer) : Optional<Address>
       │ map
       ▼
city : Optional<String>
```

Các trường hợp cần test:

| Tìm khách hàng | Tìm địa chỉ | Kết quả | Callback tiếp theo? |
| --- | --- | --- | --- |
| Không có | Không thể gọi | None | Không |
| Có | Không có | None | Có gọi findAddress |
| Có | Có | Some(city) | Có |
| Có | Có nhưng city rỗng | Some("") hoặc lỗi, tùy contract | Có |
| Lỗi repository | Có lỗi | Exception/Result Err, không tự None | Theo adapter |

Nếu test chỉ có “khách hàng và địa chỉ đều có”, không kiểm tra được **short-circuit** và sự phân biệt giữa hai nguyên nhân thiếu. Khi cần giữ nguyên nhân, `Result` có kiểu lỗi sẽ phù hợp hơn Optional đơn thuần.

### 33.1. Không test giá trị không thể đạt

Nếu `Customer` có constructor cấm null ID và repository bảo đảm chỉ trả Customer hợp lệ, ta không nhất thiết phải sinh `Customer(null, ...)` trong mọi test lõi. Nhưng ranh giới nhận dữ liệu thô **vẫn** cần test null và malformed input. Hãy test đúng nơi invariant được thiết lập.

## 34. Kiểm thử tác dụng phụ: các phần rỗng có thể không gọi dependency

Một service theo phong cách Functional Core/Imperative Shell thường:

1. Nhận request.
2. Xác thực/tính toán thuần.
3. Nếu hợp lệ thì ghi repository.
4. Phát event.

Test trường hợp dữ liệu thiếu/rỗng phải xác minh **có gọi hay không gọi** dependency, nếu đó là phần contract.

```java
interface Store {
    void save(String id);
}

static void saveWhenPresent(
    Optional<String> id,
    Store store
) {
    id.ifPresent(store::save);
}
```

Test bằng fake:

```java
List<String> calls = new ArrayList<>();
Store store = calls::add;

saveWhenPresent(Optional.empty(), store);
assertEquals(List.of(), calls);

saveWhenPresent(Optional.of("O-1"), store);
assertEquals(List.of("O-1"), calls);
```

Đây là một ví dụ I/O được thay bằng fake để kiểm tra **điều kiện gọi**, không biến `saveWhenPresent` thành hàm thuần.

### 34.1. Không dựa vào short-circuit làm transaction

Với `Stream.anyMatch`, `Optional.flatMap` hoặc `traverse` fail-fast, nếu callback trước đó đã ghi DB, việc dừng sau này không tự rollback. Test phải đặt tại tầng điều phối/transaction và kiểm tra trạng thái thực tế, không chỉ giá trị trả về.

## 35. Kiểm thử song song: bất biến thay cho lịch thực thi

Khi chuyển một pipeline từ `stream()` sang `parallelStream()`, cách chia công việc có thể thay đổi. Những test không nên viết:

```java
// Không tốt nếu API không cam kết phần tử cụ thể:
// assertEquals(7, values.parallelStream().findAny().get());
```

Những test nên viết:

- `findFirst` trên ordered Stream vẫn trả phần tử đầu theo encounter order.
- `findAny` nếu có kết quả thì giá trị **thuộc tập hợp các phần tử phù hợp**.
- `Collectors.groupingBy` với phép tổng hợp hợp lệ trả số liệu đúng theo hợp đồng; không tự đòi Map có thứ tự khi không có bảo đảm.
- Custom Collector gộp accumulator đúng, không rò state dùng chung.
- Nếu nghiệp vụ yêu cầu thứ tự tác dụng phụ, **không dùng unordered parallel pipeline** để thay vòng lặp tuần tự.

### 35.1. False confidence từ một lần chạy

Test chạy 100 lần mà không phát hiện race **không chứng minh thread safety**. Khi rủi ro đồng thời quan trọng, cần kiểm thử stress, instrumentation hoặc phân tích đồng bộ/ownership phù hợp. Các test dữ liệu thuần vẫn có giá trị nhưng không đủ để chứng minh tính đúng đắn của hệ thống đồng thời.

## 36. Kiểm thử đệ quy và cấu trúc dữ liệu lồng nhau

Một hàm đệ quy trên cây hoặc danh sách lồng có thể thất bại ở **độ sâu**, không chỉ số phần tử.

Phân hoạch hữu ích:

1. Cây rỗng/không có root theo chính sách.
2. Cây một node.
3. Cây hai node (một con trái hoặc phải).
4. Cây cân bằng nhỏ.
5. Cây lệch sâu.
6. Cấu trúc có chu kỳ nếu API cho phép tham chiếu vòng.
7. Node chứa payload lỗi/null.

### 36.1. Ví dụ mô hình cây bất biến

```java
sealed interface IntTree
    permits IntTree.Empty, IntTree.Node {

    record Empty() implements IntTree {}

    record Node(
        int value,
        IntTree left,
        IntTree right
    ) implements IntTree {
        public Node {
            java.util.Objects.requireNonNull(left);
            java.util.Objects.requireNonNull(right);
        }
    }
}
```

Một thuật toán duyệt cây có thể dùng `Empty` làm base case; test phải có ít nhất một case **chỉ Empty**, một Node lá và một cấu trúc lệch để phát hiện lỗi base case và stack depth.

### 36.2. Không dùng độ sâu quá lớn trong mọi unit test

Java không bảo đảm tail-call optimization. Một recursion sâu có thể ném `StackOverflowError` dù logic toán học đúng. Test độ sâu lớn nên có mục tiêu cụ thể (giới hạn cho phép hoặc chứng minh cần dùng vòng lặp/trampoline), không khiến mọi unit test trở nên nặng và flaky.

## 37. Lazy evaluation: “rỗng sau filter” không đồng nghĩa mọi callback đã chạy

Stream là lazy cho intermediate operations:

```java
var filtered = List.of(1, 2, 3).stream()
    .filter(n -> n > 10);

// Chưa có terminal operation.
// Khi findFirst():
var first = filtered.findFirst();

// Optional.empty().
```

Điều này khác việc tạo List kết quả trước rồi gọi `findFirst`. Với một số thao tác như `sorted`, pipeline cần xử lý nhiều dữ liệu hơn; với short-circuit có thể dừng sớm. Vì vậy:

- Test **kết quả dữ liệu** là trọng tâm.
- Test số lần callback chỉ khi implementation/hợp đồng cụ thể có bảo đảm và điều đó thực sự là mục tiêu.
- Không đặt nghiệp vụ I/O trong `peek` rồi cho rằng mọi phần tử đều được xử lý.
- Nguồn vô hạn và các thao tác như `sorted` có thể không kết thúc dù terminal là `findFirst`.

### 37.1. Input rỗng cũng cần thử với hàm đắt

Nếu pipeline chứa một phép gọi ngoài rất tốn kém và contract yêu cầu **không gọi khi thiếu dữ liệu**, fake/counter có thể dùng để xác minh nhánh empty **không kích hoạt callback**. Đây là một phần hợp đồng hiệu ứng, khác với việc test lịch chạy nội bộ của parallel Stream.

## 38. Thiết kế bộ test có cấu trúc để dễ bảo trì

Một bộ test hữu ích nên giúp người đọc biết:

- **Điều kiện nào** đang được kiểm tra?
- **Tại sao** case thuộc phân hoạch này?
- **Kỳ vọng** đến từ quy tắc nào?
- **Biên** nằm ở đâu?
- **Trường hợp rỗng** có ngữ nghĩa gì?
- Khi test thất bại, nó chỉ ra **lỗi logic**, **thay đổi hợp đồng** hay **lỗi hạ tầng**?

Tên test nên thể hiện ngữ nghĩa:

```text
parseQuantity_rejectsNull
parseQuantity_rejectsLeadingZero
parseQuantity_acceptsMaxInt
parseQuantity_rejectsAboveMaxInt

quote_acceptsOneUnitAtZeroPrice
quote_rejectsQuantityZero
quote_acceptsLargestSafeProduct
quote_rejectsOverflowProduct
quote_appliesFloorDiscountAtBoundary

sequence_emptyInputIsPresentEmptyList
allApproved_emptyGroupIsNotApproved
findFirstEven_returnsEmptyWhenNoMatch
```

Không cần một test cho mỗi ký tự đầu vào nếu các case không bổ sung phân hoạch/biên mới. Nhưng cũng đừng gộp mọi thứ vào một test khổng lồ mà khi fail rất khó biết lớp nào vi phạm.

## 39. Bảng checklist tối thiểu trước khi hoàn tất một hàm mới

| Nhóm | Câu hỏi review |
| --- | --- |
| Contract | Có mô tả miền hợp lệ/không hợp lệ và expected lỗi chưa? |
| Phân hoạch | Có nhóm bình thường, sai cú pháp, sai miền chưa? |
| Biên | Có ngay dưới/tại/ngay trên mỗi mốc quan trọng? |
| Rỗng | Có `null`, chuỗi rỗng, List rỗng, Optional empty khi liên quan? |
| Collection | Có 1 phần tử, nhiều, trùng, thứ tự đảo, phần tử null khi được phép? |
| Số học | Có zero, âm, max/min, overflow/underflow, làm tròn? |
| FP | Có Some/None, Ok/Err, base case, identity, short-circuit? |
| Tính thuần | Có test input không bị sửa và dependency không bị gọi ngoài contract? |
| Lỗi | Có kiểu/mã lỗi và thời điểm lỗi nếu quan trọng? |
| Song song | Có kiểm tra order, combiner, shared mutable state nếu dùng? |
| Oracle | Có độc lập với implementation và đúng miền không? |
| Regression | Bug thực tế có test tái hiện nhỏ, ổn định và rõ không? |

Checklist không phải chỉ tiêu “phải có hàng trăm test”. Nó giúp nhóm **không quên các lớp dữ liệu có rủi ro cao** khi viết một hàm tưởng như rất đơn giản.

## 40. Bài tập thực hành

### Bài 1 — Phân hoạch miền số lượng

Đặc tả: nhận quantity từ 1 đến 100; trả mức SMALL cho 1..10, MEDIUM cho 11..50, LARGE cho 51..100. Lập bảng phân hoạch, liệt kê biên và viết tối thiểu mười test case có expected.

### Bài 2 — Chuỗi số nguyên dương

Từ `parseQuantity` trong bài, tạo test cho `null`, `""`, `" "`, `"0"`, `"01"`, `"+1"`, `"1"`, `"2147483647"` và `"2147483648"`. Phân biệt lỗi cú pháp và vượt miền.

### Bài 3 — Null khác empty

Cho `Optional<String>`, viết test chứng minh `Optional.empty()` khác `Optional.of("")` và cả hai khác `Optional.of(" ")`. Sau đó thiết kế quy tắc “có tên người dùng không blank”.

### Bài 4 — Ba phép match

Viết test cho `anyMatch`, `allMatch`, `noneMatch` trên `List.of()`, `List.of(1)`, `List.of(-1)` và `List.of(1,-1)`. Giải thích vacuous truth.

### Bài 5 — Biên tổng tiền

Với `Pricing.quote(2, price, 0)`, tìm giá lớn nhất không overflow và giá nhỏ nhất gây overflow; viết hai test và nêu cách oracle được xác định.

### Bài 6 — Làm tròn giảm giá

Với subtotal `9,10,11,99,100,101` và giảm 10%, tính bảng expected theo floor. Viết `@ParameterizedTest` phát hiện việc vô tình đổi công thức sang round-to-nearest.

### Bài 7 — Giữ thứ tự khi tìm

Viết test cho `filter(...).findFirst()` trên danh sách có phần tử phù hợp ở đầu, giữa, cuối và không có. Thêm danh sách `[4,2]` để chứng minh chọn “đầu tiên” không phải “nhỏ nhất”.

### Bài 8 — Sequence

Tạo `sequence(List<Optional<T>>)` và test bốn case: danh sách rỗng, một Some, nhiều Some, có một None. Vì sao đầu vào rỗng là Some(List rỗng)?

### Bài 9 — Mean rỗng

Đánh giá `Collectors.averagingInt` với danh sách rỗng và danh sách `[-1,1]`. Cả hai cho `0.0` nhưng khác ngữ nghĩa thế nào? Thiết kế kiểu report với count và `OptionalDouble` để phân biệt.

### Bài 10 — Record và alias

Tạo một record có trường `List<String>`. Viết test chứng minh việc sửa List nguồn có thể ảnh hưởng record. Sau đó sửa record bằng `List.copyOf` và test lại. Nêu giới hạn của shallow copy.

### Bài 11 — Validation và lỗi độc lập

Có ba trường: SKU, quantity, postal code. Phân hoạch từng trường và viết bảng các trường hợp nhiều lỗi. So sánh fail-fast với accumulate-all; chọn chính sách phù hợp cho UI form.

### Bài 12 — Tìm nhóm rỗng

So sánh `stream.filter(...).collect(groupingBy(...))` với `groupingBy(..., filtering(...))` khi một nhóm có toàn phần tử không đạt predicate. Test khác biệt “thiếu khóa” và “khóa tồn tại với count=0”.

### Bài 13 — Double và NaN

Viết test cho một hàm chỉ chấp nhận `Double.isFinite`. Bao phủ `-0.0`, `+0.0`, số hữu hạn âm/dương, `NaN`, hai vô cực. Khi nào cần phép so sánh có tolerance?

### Bài 14 — Deadline

Định nghĩa “hết hạn khi now >= deadline”. Viết ba test với `deadline.minusNanos(1)`, `deadline`, `deadline.plusNanos(1)`. Vì sao dùng `Instant.now()` thật trong test làm giảm độ ổn định?

### Bài 15 — Property-based

Đề xuất generator cho `Pricing.quote` gồm input bình thường và biên. Viết ít nhất năm property kèm tiền điều kiện. Một case overflow phải kiểm tra exception, không phải property về Quote hợp lệ.

### Bài 16 — Đệ quy

Viết kiểu cây rỗng/Node và hàm đếm số Node. Chọn test cho Empty, một Node, cây lệch và cây cân bằng. Nêu rủi ro stack depth của Java và vì sao không tự suy tail-call optimization.

### Bài 17 — Pure core và fake side effect

Một service chỉ được lưu khi nhận `Optional<Order>` hiện diện. Dùng fake Store thu lời gọi, test cả None/Some và số lần gọi. Tại sao test này không biến service thành pure function?

### Bài 18 — Bảo toàn hành vi trong refactor

Một vòng lặp cũ trả `ArrayList` mutable; bản mới dùng `Stream.toList()`. Đặt test so nội dung và test mutability. Giải thích vì sao test nội dung pass nhưng refactor vẫn có thể phá hợp đồng.

### Bài 19 — Bảng phân hoạch nhiều chiều

Thiết kế bộ test cho request có SKU hợp lệ/không, quantity trong/ngoài khoảng, VIP true/false và danh sách rỗng/không rỗng. Xác định các tương tác cần kiểm tra riêng ngoài pairwise.

### Bài 20 — Báo cáo test plan

Lập một tài liệu ngắn có bốn cột: **Phân hoạch**, **Giá trị đại diện**, **Oracle**, **Rủi ro được bao phủ** cho một hàm đang phát triển. Đánh dấu case nào là happy path, boundary, negative, empty và regression.

## 41. Câu hỏi tự đánh giá

1. Phân hoạch tương đương là gì, khác việc chọn giá trị ngẫu nhiên như thế nào?
2. Một lớp input hợp lệ có thể cần chia nhỏ tiếp theo nghiệp vụ không?
3. Vì sao test tại biên thường bắt được lỗi `<`/`<=`?
4. Với khoảng `[1,100]`, sáu giá trị tiêu biểu ở hai biên là gì?
5. Miền tham số Java `int` có giống miền nghiệp vụ cho phép không?
6. Null có luôn tương đương với một danh sách rỗng không?
7. `List.of()` và `List.of("")` khác nhau ở đâu?
8. `Optional.empty()` và `Optional.of("")` có giống nhau không?
9. Hàm `parseQuantity` của bài có tự trim không, và vì sao?
10. Tại sao `"2147483648"` cần test riêng với `"abc"`?
11. `@ValueSource` truyền null được không?
12. `@NullSource` và `@NullAndEmptySource` có vai trò gì?
13. Test oracle có thể vô tình copy bug từ production như thế nào?
14. Vì sao `quantity` và `unitPrice` từng tham số hợp lệ vẫn có thể gây overflow?
15. Khi nào nên chọn `Math.multiplyExact` và khi nào đó là thay đổi contract?
16. Phép chia nguyên giảm giá làm tròn theo hướng nào với dữ liệu không âm?
17. `BigInteger` giúp tránh rủi ro gì khi tính intermediate discount?
18. `reduce` với identity sai có thể tạo bug gì?
19. Kết quả `anyMatch`, `allMatch`, `noneMatch` trên Stream rỗng là gì?
20. Vì sao `allMatch` có thể cần `!list.isEmpty()` để đáp ứng nghiệp vụ?
21. `Collectors.averagingInt` trên nguồn rỗng trả gì?
22. Vì sao `IntSummaryStatistics.getMin()` trên nguồn rỗng không nên hiển thị?
23. `groupingBy` và `partitioningBy` khác nhau trên nguồn rỗng ra sao?
24. `sequence(List.of())` theo luật tổng quát nên trả gì?
25. Việc `flatMap(Optional::stream)` bỏ None có thể làm mất thông tin nào?
26. Một List có 1 phần tử, 2 phần tử, duplicate và thứ tự đảo giúp phát hiện lỗi gì?
27. `findFirst` khác `findAny` về cam kết thứ tự nào?
28. Vì sao record không tự bảo đảm bất biến sâu?
29. Vì sao property-based generator nên ưu tiên dữ liệu biên?
30. Shrinking giúp ích gì khi tìm được phản ví dụ dài?
31. Pairwise có kiểm tra được mọi tương tác ba chiều không?
32. Khi test luật Monad, tại sao phải có cả Some/None hoặc Ok/Err?
33. Null callback của `Optional.map` và `Optional.flatMap` khác nhau thế nào?
34. Vì sao không nên test số lần callback trên parallel stream như một contract chung?
35. `Double.NaN` có thể so sánh bằng `==` như số bình thường không?
36. Khi nào dung sai số thực phải theo đơn vị đo thay vì hằng số tùy tiện?
37. Tại sao ranh giới thời gian nên được test bằng `Clock.fixed` hoặc `Instant` tường minh?
38. Java có bảo đảm tail-call optimization cho đệ quy không?
39. Một bộ test pass có chứng minh không có race condition không?
40. Khi refactor, những hành vi nào ngoài giá trị trả về có thể cần bảo toàn?

## 42. Kết luận: thiết kế test từ miền dữ liệu, không phải từ cấu trúc code

**Phân hoạch miền dữ liệu** giúp chọn những lớp hành vi thực sự khác nhau thay vì nhiều input na ná nhau. **Giá trị biên** giúp tìm lỗi điều kiện, off-by-one, overflow và làm tròn đúng nơi hợp đồng đổi trạng thái. **Trường hợp rỗng** giúp bảo vệ những quy tắc dễ bị bỏ sót khi chuyển sang phép gấp, Stream, `Optional`, `Result`, `map` và `flatMap`.

Một chiến lược kiểm thử bền vững nên kết hợp:

```text
Contract rõ ràng
      │
      ▼
Equivalence partitions
      │
      ▼
Boundary cases
      │
      ▼
Empty / null / missing / error
      │
      ▼
Example tests + Parameterized tests
      │
      ▼
Property / Metamorphic tests
      │
      ▼
Regression cases + Review
```

Trong Functional Programming, khả năng suy luận đại số là một lợi thế lớn, nhưng **mọi luật đều có miền áp dụng**. Kiểm thử một phép gấp không chỉ là test một danh sách ba phần tử; cần xem danh sách rỗng, identity, thứ tự, tràn số và khả năng có tác dụng phụ. Kiểm thử Optional không chỉ là Some; phải có None, Some chứa giá trị rỗng và chính sách null. Kiểm thử Result không chỉ là Ok; phải kiểm tra Err và điều kiện dừng sớm.

**Nguyên tắc quan trọng nhất:** Đừng hỏi “đã viết đủ nhiều test chưa?”, hãy hỏi **“đã chọn đúng các lớp dữ liệu, các điểm chuyển trạng thái và các trường hợp không có dữ liệu để chứng minh hợp đồng hay chưa?”**. Khi làm tốt điều đó, mã hàm thuần trở nên đáng tin cậy hơn và việc tích hợp nó vào ứng dụng hướng đối tượng cũng an toàn hơn.
