# Kiểm thử quan hệ giữa nhiều lần chạy khi khó xác định kết quả cụ thể

Một bài kiểm thử quen thuộc có dạng: cho đầu vào `x`, gọi hàm `f(x)` rồi so sánh với **đáp án mong đợi**. Nhưng có những chương trình mà ta **không dễ biết đáp án đúng cho từng đầu vào**: bộ tối ưu lịch giao hàng, công cụ xếp hạng, phép tính trên dữ liệu lớn, bộ chuyển đổi phức tạp hoặc thuật toán xử lý song song. Khi ấy, chỉ viết `assertEquals(expected, actual)` là chưa đủ vì chính `expected` có thể khó tính hoặc đắt hơn việc chạy hệ thống cần kiểm thử.

**Kiểm thử biến hình** (*metamorphic testing*) giải quyết một phần của bài toán ấy bằng cách kiểm tra **quan hệ giữa nhiều lần chạy**, thay vì phải biết chính xác kết quả của từng lần riêng lẻ. Ta bắt đầu từ một đầu vào, tạo thêm đầu vào mới bằng một **phép biến đổi có căn cứ**, gọi chương trình với cả hai và kiểm tra một **quan hệ đầu ra phải đúng** theo hợp đồng.

Bài học thuộc chương **Kiểm thử** trong module **`FUNCTIONAL_PROGRAMMING`**. Phong cách lập trình hàm đặc biệt thích hợp với loại kiểm thử này vì **hàm thuần**, **dữ liệu bất biến**, **hợp thành hàm**, **tính kết hợp** và **các quy luật đại số** thường cung cấp những quan hệ có thể kiểm chứng. Tuy vậy, phải phân biệt một **quy luật thực sự thuộc hợp đồng** với một phỏng đoán tiện tay: quan hệ sai sẽ tạo ra kiểm thử sai, còn quan hệ đúng nhưng quá yếu có thể bỏ lọt lỗi.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **test oracle problem**: khi nào khó biết kết quả mong đợi của một lần chạy.
- Viết một **metamorphic relation (MR)** gồm điều kiện đầu vào, phép biến đổi đầu vào và ràng buộc kết quả.
- Phân biệt metamorphic testing với **unit test có expected cụ thể**, **property-based testing**, **differential testing** và **fuzz testing**.
- Chọn MR phù hợp cho hàm thuần, phép chuẩn hóa, sắp xếp, tổng hợp dữ liệu, Stream pipeline và tính toán số học.
- Hiện thực test bằng Java 17 và JUnit 5, dùng dữ liệu sinh ngẫu nhiên có **seed cố định** để tái hiện lỗi.
- Nhận ra giới hạn của luật biến hình khi có `null`, ngoại lệ, overflow, số thực dấu phẩy động, trạng thái dùng chung hoặc đồng thời.
- Thiết kế kiểm thử có giá trị: kết hợp MR với ví dụ chuẩn, kiểm tra bất biến, tạo phản ví dụ nhỏ và tránh những quan hệ “đúng với cả chương trình sai”.

## 2. Bài toán test oracle: biết đầu ra đúng bằng cách nào?

Một kiểm thử thông thường có ba phần:

```text
Input x  →  System Under Test f  →  Actual f(x)
                                      │
                                      ▼
                            So với Expected(x)
```

Ví dụ một hàm thuần tính tổng:

```java
static int add(int a, int b) {
    return a + b;
}
```

Với `add(2, 3)`, ta biết ngay đáp án là `5`. Oracle của trường hợp này rẻ và rõ ràng:

```java
assertEquals(5, add(2, 3));
```

Nhưng hãy tưởng tượng một bộ lập lịch cho hàng nghìn đơn hàng với hàng trăm ràng buộc về thời gian, phương tiện và địa điểm. Việc tự tính “lịch tối ưu đúng nhất” cho mỗi bộ dữ liệu có thể không thực tế.

Đây là **oracle problem**: ta chưa có cách đơn giản, độc lập và đáng tin cậy để xác định toàn bộ đầu ra đúng cho mọi trường hợp.

Bốn tình huống phổ biến:

| Tình huống | Vì sao khó có expected cụ thể? | Quan hệ có thể kiểm tra |
| --- | --- | --- |
| Sắp xếp hàng triệu phần tử | Khó viết tay toàn bộ danh sách đã sắp | Đổi thứ tự đầu vào không đổi kết quả sắp theo khóa |
| Tính tổng báo cáo lớn | Khó kiểm từng giá trị bằng tay | Chia tập đầu vào thành hai phần rồi cộng hai tổng phải bằng tổng chung |
| Bộ chuẩn hóa văn bản | Nhiều tổ hợp ký tự/định dạng | Chuẩn hóa hai lần phải giống một lần, **nếu đặc tả yêu cầu** |
| Công cụ tối ưu | Không dễ biết nghiệm tối ưu | Đổi tên các định danh không mang ý nghĩa có thể giữ nguyên chất lượng nghiệm |

**Metamorphic testing không tạo ra oracle tuyệt đối từ hư không.** Nó thay một câu hỏi khó “`f(x)` đúng chính xác là gì?” bằng một câu hỏi thường dễ hơn: “`f(x)` và `f(T(x))` phải liên hệ với nhau thế nào?”.

## 3. Cấu trúc của một metamorphic relation

Một MR thường gồm:

1. **Source input (`x`):** đầu vào ban đầu.
2. **Input transformation (`T`):** cách tạo một hoặc nhiều đầu vào tiếp theo từ `x`.
3. **Source output:** kết quả `f(x)`.
4. **Follow-up output:** kết quả `f(T(x))`.
5. **Output relation (`R`):** điều kiện đúng giữa các kết quả.
6. **Precondition (`P`):** miền dữ liệu mà quan hệ được cam kết đúng.

Ký hiệu:

\[
P(x) \Longrightarrow R\bigl(f(x), f(T(x))\bigr)
\]

Trong trường hợp kết quả cần **bằng nhau**:

\[
P(x) \Longrightarrow f(T(x)) = f(x)
\]

Nhưng quan hệ không bắt buộc là bằng nhau. Chẳng hạn với phép tổng hợp tiền:

\[
f(x \mathbin{+\!\!+} x)=2f(x)
\]

trong đó `++` là phép nối danh sách, với điều kiện phép tính không tràn và từng phần tử được tính độc lập.

Ví dụ trực quan:

```mermaid
flowchart TD
    A["Source input x"] --> B["System under test: f(x)"]
    A --> C["Biến đổi T(x)"]
    C --> D["System under test: f(T(x))"]
    B --> E["Kiểm tra quan hệ R"]
    D --> E
    F["Precondition P(x)"] --> E
    E --> G["Pass hoặc counterexample"]
```

Để MR có giá trị, **T và R phải đến từ đặc tả, toán học hoặc tính chất đã được chứng minh của nghiệp vụ**, không phải do quan sát vài lần chạy mà tự đoán ra.

## 4. Phân biệt bốn kỹ thuật kiểm thử gần nhau

| Kỹ thuật | Cần expected chính xác cho mỗi input? | Ý tưởng |
| --- | --- | --- |
| **Example-based unit testing** | Thường có | `f(2, 3) == 5` |
| **Property-based testing** | Không nhất thiết | Sinh nhiều input và kiểm tra một tính chất luôn đúng |
| **Metamorphic testing** | Không cần cho từng lần chạy riêng lẻ | Sinh **các lần chạy có quan hệ** và kiểm tra quan hệ đầu ra |
| **Differential testing** | Không cần đáp án thủ công nếu có nhiều bản thực hiện | So sánh các implementation độc lập trên cùng input |
| **Fuzz testing** | Không nhất thiết | Sinh dữ liệu đa dạng để tìm crash, vi phạm invariant hoặc kết quả bất thường |

Các kỹ thuật **có thể kết hợp**. Một property-based test có thể sinh hàng nghìn source input, xây follow-up input cho từng source rồi kiểm tra MR. Một differential test cũng có thể dùng MR để xem hai implementation có cùng phản ứng với phép biến đổi đầu vào hay không.

**Điểm phân biệt của metamorphic testing không phải chỉ là “dùng random”.** Điều quan trọng là **quan hệ giữa các lần thực thi**. Nếu chỉ sinh dữ liệu ngẫu nhiên rồi kiểm tra “không ném ngoại lệ”, đó chưa phải một MR theo nghĩa cốt lõi.

## 5. Ví dụ mở đầu: sắp xếp và hoán vị đầu vào

Giả sử chương trình cần sắp xếp một danh sách số nguyên tăng dần:

```java
import java.util.List;

static List<Integer> sortAscending(List<Integer> input) {
    return input.stream().sorted().toList();
}
```

Với danh sách dài, ta có thể khó viết expected thủ công. Nhưng có một quy luật:

> **Hoán vị lại đầu vào không được thay đổi danh sách đã sắp xếp tăng dần**, khi tất cả phần tử được giữ và tiêu chí sắp xếp không đổi.

Ví dụ:

```java
List<Integer> source = List.of(7, 2, 7, -1);
List<Integer> followUp = List.of(7, -1, 2, 7);

System.out.println(sortAscending(source));
// [-1, 2, 7, 7]

System.out.println(sortAscending(followUp));
// [-1, 2, 7, 7]
```

Ta không cần biết danh sách đúng trước khi test; chỉ cần kiểm tra:

```java
assertEquals(
        sortAscending(source),
        sortAscending(followUp)
);
```

### 5.1. Phát biểu MR đủ chặt

- **P:** đầu vào là danh sách hữu hạn các `Integer` không null; phép so sánh có thứ tự nhất quán.
- **T:** tạo một hoán vị mới của **toàn bộ** phần tử, không thêm/bớt và giữ số lần xuất hiện.
- **R:** hai danh sách đầu ra bằng nhau theo `List.equals`.

Một biến đổi như “xóa tất cả phần tử trùng” **không** thỏa tiền đề. Nếu xóa trùng, đầu ra sắp xếp sẽ khác về số lượng phần tử; khẳng định bằng nhau lúc ấy là MR sai.

### 5.2. Tại sao vẫn cần các kiểm tra khác?

Một hàm sai luôn trả danh sách rỗng:

```java
static List<Integer> brokenSort(List<Integer> input) {
    return List.of();
}
```

vẫn thỏa quan hệ:

```text
brokenSort(x) == brokenSort(permutation(x))
```

vì cả hai đều rỗng. Vì vậy **MR không chứng minh toàn bộ tính đúng**. Cần bổ sung các invariant và vài ví dụ chuẩn:

- Đầu ra phải **có cùng số phần tử** với đầu vào.
- Đầu ra phải **không giảm** theo comparator.
- Số lần xuất hiện từng giá trị trong đầu ra phải bằng đầu vào.
- Một vài trường hợp nhỏ có expected đã biết.

Metamorphic testing tìm lỗi nhờ quan hệ, nhưng không thay thế mọi oracle khác.

## 6. Một ví dụ nữa: chuẩn hóa là phép toán idempotent

Nếu đặc tả yêu cầu một hàm chuẩn hóa chạy nhiều lần không làm thay đổi kết quả sau lần đầu, ta có tính **lũy đẳng** (*idempotence*):

\[
N(N(x))=N(x)
\]

Giả sử chuẩn hóa từ khóa tìm kiếm ở miền chữ ASCII, số và khoảng trắng:

```java
import java.util.Locale;

static String normalize(String raw) {
    return raw.strip().toLowerCase(Locale.ROOT);
}
```

Ví dụ:

```java
String source = "  Functional Programming  ";

String once = normalize(source);
String twice = normalize(once);

System.out.println(once);  // functional programming
System.out.println(twice); // functional programming
```

MR:

- **P:** chuỗi đầu vào không null, thuộc miền ký tự mà đặc tả chuẩn hóa hỗ trợ.
- **T:** `T(x) = normalize(x)`.
- **R:** `normalize(T(x)) == normalize(x)`.

Với một số tác vụ như thêm dấu thời gian, ký số dùng nonce hoặc tăng revision, idempotence **không phải** đặc tính được yêu cầu. Không nên áp dụng công thức này chỉ vì hàm tên là `normalize` hoặc `transform`.

### 6.1. Một biến đổi khác: thêm khoảng trắng biên

Nếu quy tắc chuẩn hóa cố ý xóa khoảng trắng ở hai đầu:

\[
N(\text{"  "} + x + \text{"  "})=N(x)
\]

```java
String source = "HELLO";
String modified = "  " + source + "  ";

assertEquals(normalize(source), normalize(modified));
```

Quan hệ này phát hiện các lỗi khác với idempotence: chẳng hạn hàm quên gọi `strip()` có thể vẫn lũy đẳng nhưng không bất biến dưới phép thêm khoảng trắng.

**Bài học:** Nên xây nhiều MR **độc lập về loại lỗi có thể phát hiện**, thay vì viết nhiều biến thể của cùng một quan hệ yếu.

## 7. Những dạng quan hệ thường hữu ích

| Họ quan hệ | Cách biến đổi đầu vào | Quan hệ mong đợi | Cần điều kiện nào? |
| --- | --- | --- | --- |
| **Bất biến dưới hoán vị** | Đổi thứ tự phần tử | `f(permute(x)) = f(x)` | Bài toán không phụ thuộc thứ tự |
| **Lũy đẳng** | Dùng đầu ra làm đầu vào | `f(f(x)) = f(x)` | `f` thật sự là phép chuẩn hóa/chiếu |
| **Tách rồi gộp** | Chia dữ liệu thành `a`, `b` | `f(a ++ b) = combine(f(a), f(b))` | Có phép gộp đúng và không mất ngữ cảnh |
| **Nhân đôi dữ liệu** | `x → x ++ x` | `sum(x ++ x) = 2 sum(x)` | Tổng tuyến tính, không tràn |
| **Đổi tên không ảnh hưởng ngữ nghĩa** | Thay các ID phụ trợ nhất quán | Kết quả đổi tên tương ứng | ID không dùng để quyết định thứ tự/ưu tiên |
| **Tính đơn điệu** | Tăng một đại lượng đầu vào | Kết quả không giảm | Hàm và chính sách thật sự đơn điệu |
| **Round trip** | Encode rồi decode | `decode(encode(x)) = x` | Miền được hỗ trợ, không mất thông tin |
| **Hợp thành/tương đương biểu thức** | Thay một pipeline bằng biểu thức tương đương | Kết quả bằng nhau | Các bước thuần, luật áp dụng hợp lệ |
| **Tương đương tuần tự/song song** | Đổi `stream()` thành `parallelStream()` | Giá trị kết quả bằng nhau | Hàm không can thiệp nguồn, phép gộp hợp lệ |
| **Bổ sung dữ liệu không liên quan** | Thêm phần tử ngoài phạm vi lọc | Kết quả của truy vấn không đổi | Phần tử mới thực sự không ảnh hưởng mục tiêu |

**Không có quan hệ nào đúng cho mọi bài toán.** Chẳng hạn tăng lượng hàng trong giỏ không nhất thiết làm **tổng phải trả** tăng nếu chính sách có khuyến mãi theo ngưỡng. Thêm bản ghi có thể thay thứ tự xếp hạng nếu có giới hạn `top-K`. Việc chọn MR là công việc **phân tích đặc tả**, không phải sao chép một bộ luật phổ quát.

## 8. Quan hệ tách rồi gộp: gốc rễ của tính kết hợp

Với một phép tổng `sum` trên danh sách các số nguyên đủ nhỏ để không tràn:

\[
sum(a \mathbin{+\!\!+} b) = sum(a)+sum(b)
\]

Đây là quan hệ giữa **một lần chạy trên toàn bộ dữ liệu** và **hai lần chạy trên các phần dữ liệu**.

```java
import java.util.List;
import java.util.stream.Stream;

static long sumAll(List<Long> values) {
    return values.stream()
            .reduce(0L, Math::addExact);
}

List<Long> left = List.of(2L, 5L);
List<Long> right = List.of(7L, 11L);

List<Long> together = Stream.concat(
        left.stream(), right.stream()
).toList();

assertEquals(
        sumAll(together),
        Math.addExact(sumAll(left), sumAll(right))
);
```

Vì phép cộng có phần tử đơn vị `0` và có tính kết hợp trong miền số không tràn, ta có thể tính theo từng phần, rồi gộp lại.

### 8.1. Quan hệ này không dành cho mọi phép reduce

Ví dụ phép trừ:

```text
(10 - 3) - 2 = 5
10 - (3 - 2) = 9
```

Không thể coi `reduce` với phép trừ là một phép gộp kết hợp phù hợp để suy luận theo cách chia/gộp tùy ý. Nếu chương trình bị phân mảnh để chạy song song, việc nhóm các phần tử khác nhau còn có thể tạo kết quả khác.

Với các giá trị dấu phẩy động, tính kết hợp số học thực cũng **không tự chuyển thành tính kết hợp bit-for-bit của `double`** do làm tròn. Vì vậy, mỗi MR phải nêu rõ **miền số và kiểu quan hệ so sánh**.

### 8.2. Quan hệ tách/gộp giúp kiểm tra hệ thống xử lý phân mảnh

Một service xử lý theo trang có thể tính:

```text
report(allRows)  ≟  merge(report(page1), report(page2), ...)
```

Nhưng chỉ đúng nếu `report` có thể gộp theo một phép toán phù hợp. Nếu báo cáo cần **trung vị**, không thể lấy trung bình đơn giản của trung vị từng trang rồi coi là trung vị toàn bộ. Nếu báo cáo cần **top-K**, phải có chính sách gộp giữ đủ ứng viên và xử lý tie-break.

Đừng dùng công thức “chia rồi cộng” chỉ vì ứng dụng đang xử lý `Stream` hoặc có API `reduce`.

## 9. Ví dụ nghiệp vụ: tính tổng giá trị giỏ hàng

Ta xây một hàm thuần theo Java 17 để dùng xuyên suốt phần kiểm thử.

Chính sách minh họa:

- Mỗi dòng có `unitPriceVnd` là số tiền không âm, `quantity` là số nguyên dương.
- Tổng = tổng của `unitPriceVnd × quantity` cho các dòng.
- Không có chiết khấu, phí vận chuyển hay làm tròn phụ thuộc toàn giỏ.
- Nếu phép nhân/cộng vượt miền `long`, dùng `Math.multiplyExact`/`Math.addExact` để ném lỗi.

Đoạn dưới đây có thể lưu thành `CartTotals.java`:

```java
import java.util.List;
import java.util.Objects;

public final class CartTotals {

    private CartTotals() {}

    public record Line(long unitPriceVnd, int quantity) {
        public Line {
            if (unitPriceVnd < 0L || quantity <= 0) {
                throw new IllegalArgumentException(
                        "Invalid price or quantity"
                );
            }
        }
    }

    public static long subtotal(List<Line> source) {
        Objects.requireNonNull(source, "source");

        // Snapshot container; Line là record bất biến.
        List<Line> lines = List.copyOf(source);

        return lines.stream()
                .mapToLong(line -> Math.multiplyExact(
                        line.unitPriceVnd(),
                        line.quantity()
                ))
                .reduce(0L, Math::addExact);
    }
}
```

Giả sử nguồn:

```java
List<CartTotals.Line> cart = List.of(
        new CartTotals.Line(100_000, 2),
        new CartTotals.Line(40_000, 1)
);

System.out.println(CartTotals.subtotal(cart)); // 240000
```

Đối với hàm này, ta có thể định nghĩa nhiều MR.

### 9.1. MR1 — Hoán vị dòng hàng không làm đổi tổng

```text
subtotal(cart) = subtotal(reverse(cart))
```

Vì tổng không phụ thuộc thứ tự dòng, phép đảo chiều không làm đổi số tiền khi dữ liệu nằm trong miền hợp lệ.

### 9.2. MR2 — Tách một dòng thành hai dòng vẫn giữ tổng

Dòng `Line(price, quantity)` có `quantity >= 2` có thể tách thành:

```text
Line(price, quantity - 1)
Line(price, 1)
```

Tổng hai dòng vẫn là `price × quantity`. Ta kiểm tra:

\[
subtotal([Line(p,q)]) =
subtotal([Line(p,q-1), Line(p,1)])
\]

trong miền `p ≥ 0`, `q ≥ 2`, phép nhân/cộng không tràn.

Quan hệ này có giá trị hơn việc chỉ chạy hai lần trên cùng input: nó thăm dò lỗi liên quan đến **cách tính từng dòng**, ví dụ một implementation sai vô tình thêm phụ phí vào mỗi dòng.

### 9.3. MR3 — Nhân đôi toàn bộ giỏ làm tổng gấp đôi

```text
subtotal(cart ++ cart) = 2 × subtotal(cart)
```

Điều kiện bổ sung: giá trị nhân đôi vẫn nằm trong giới hạn `long`. Quan hệ này sẽ **sai** nếu `subtotal` thật sự bao gồm phí cố định một lần mỗi giỏ; vì thế nó chỉ đúng với hàm `subtotal` đã được đặc tả như trên, không mặc nhiên đúng với toàn bộ `checkoutTotal`.

### 9.4. MR4 — Thêm dòng có giá 0 không làm đổi tổng

```text
subtotal(cart ++ [Line(0, 1)]) = subtotal(cart)
```

Quan hệ này hữu ích để phát hiện một phép tính cộng nhầm **phí theo số dòng**, nhưng chỉ đúng trong hàm tổng tiền hàng không có phí cố định theo dòng.

## 10. Kiểm thử Java 17/JUnit 5: các quan hệ của tổng giỏ hàng

Ví dụ JUnit Jupiter dưới đây kiểm tra bốn MR trên. Lưu thành `CartTotalsMetamorphicTest.java` trong cùng project với `CartTotals.java` và dependency JUnit 5 phù hợp.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;

import org.junit.jupiter.api.Test;

class CartTotalsMetamorphicTest {

    @Test
    void reorderingLinesDoesNotChangeSubtotal() {
        List<CartTotals.Line> source = List.of(
                new CartTotals.Line(100_000, 2),
                new CartTotals.Line(40_000, 1),
                new CartTotals.Line(15_000, 3)
        );

        List<CartTotals.Line> reversed = new ArrayList<>(source);
        Collections.reverse(reversed);

        long original = CartTotals.subtotal(source);
        long transformed = CartTotals.subtotal(reversed);

        assertEquals(original, transformed);
    }

    @Test
    void splittingOneLinePreservesSubtotal() {
        List<CartTotals.Line> original = List.of(
                new CartTotals.Line(50_000, 3)
        );

        List<CartTotals.Line> split = List.of(
                new CartTotals.Line(50_000, 2),
                new CartTotals.Line(50_000, 1)
        );

        assertEquals(
                CartTotals.subtotal(original),
                CartTotals.subtotal(split)
        );
    }

    @Test
    void duplicatingCartDoublesSubtotalWithinSafeRange() {
        List<CartTotals.Line> source = List.of(
                new CartTotals.Line(100_000, 2),
                new CartTotals.Line(40_000, 1)
        );

        List<CartTotals.Line> duplicated = new ArrayList<>(source);
        duplicated.addAll(source);

        assertEquals(
                Math.multiplyExact(2L, CartTotals.subtotal(source)),
                CartTotals.subtotal(duplicated)
        );
    }

    @Test
    void addingZeroPricedLineDoesNotChangeSubtotal() {
        List<CartTotals.Line> source = List.of(
                new CartTotals.Line(25_000, 2)
        );

        List<CartTotals.Line> withZero = new ArrayList<>(source);
        withZero.add(new CartTotals.Line(0, 1));

        assertEquals(
                CartTotals.subtotal(source),
                CartTotals.subtotal(withZero)
        );
    }
}
```

**Vì sao những test này là metamorphic?** Mỗi test tạo **follow-up input** từ source theo một quy tắc, gọi **cùng system under test** cho cả hai đầu vào và kiểm tra quan hệ giữa hai kết quả. Ta không bắt buộc tính bằng tay toàn bộ giá trị đầu ra.

Dẫu vậy, nên có thêm ví dụ chuẩn:

```java
@Test
void knownSmallCartHasCorrectSubtotal() {
    assertEquals(
            240_000L,
            CartTotals.subtotal(List.of(
                    new CartTotals.Line(100_000L, 2),
                    new CartTotals.Line(40_000L, 1)
            ))
    );
}
```

Một hàm luôn trả `0` có thể vượt qua cả bốn MR đầu; ví dụ chuẩn giúp bắt loại lỗi đó.

## 11. Metamorphic testing và property-based testing kết hợp như thế nào?

Thay vì chỉ viết một giỏ cố định, có thể **sinh nhiều giỏ nhỏ hợp lệ** rồi áp dụng cùng MR. Mỗi giỏ tạo ra một **cặp** source/follow-up.

Với Java 17 không cần thêm thư viện property-based để minh họa:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Random;

import org.junit.jupiter.api.Test;

class GeneratedCartMetamorphicTest {

    @Test
    void generatedCartsKeepSubtotalWhenReordered() {
        long seed = 20_261_207L;
        Random random = new Random(seed);

        for (int caseIndex = 0; caseIndex < 300; caseIndex++) {
            int size = 1 + random.nextInt(15);

            List<CartTotals.Line> source = new ArrayList<>();

            for (int i = 0; i < size; i++) {
                long price = random.nextInt(100_000);
                int quantity = 1 + random.nextInt(10);

                source.add(new CartTotals.Line(price, quantity));
            }

            List<CartTotals.Line> reversed =
                    new ArrayList<>(source);
            Collections.reverse(reversed);

            assertEquals(
                    CartTotals.subtotal(source),
                    CartTotals.subtotal(reversed),
                    "seed=" + seed + ", case=" + caseIndex
            );
        }
    }
}
```

Thiết kế này có các đặc điểm tốt:

- **Seed cố định:** khi thất bại, có thể chạy lại cùng chuỗi dữ liệu sinh.
- **Miền dữ liệu được giới hạn:** `price < 100_000`, `quantity ≤ 10` và tối đa 15 dòng, nên tổng không thể tràn `long`.
- **Biến đổi độc lập:** phép đảo danh sách không dùng kết quả của hệ thống để tự “tạo expected”.
- **Thông báo lỗi có context:** biết case và seed để tìm lại nguồn.

Nhưng một seed cố định chỉ khám phá **một tập dữ liệu hữu hạn**. Trong pipeline CI, có thể chạy nhiều seed đã ghi nhận, rồi lưu seed của những ca mới gây lỗi. Khi dùng một framework property-based như jqwik, có thể tận dụng generator, shrinking và báo cáo phản ví dụ; **không bắt buộc** dùng framework ấy để thực hiện metamorphic testing.

### 11.1. Phản ví dụ nhỏ quan trọng hơn ngẫu nhiên thật nhiều

Một ca thất bại với 300 dòng dữ liệu khó chẩn đoán hơn ca thất bại với 2 dòng. Khi tìm được counterexample, nên thử **thu nhỏ**:

1. Bỏ bớt dòng hàng mà vẫn giữ lỗi.
2. Giảm số lượng và giá trị về những số đơn giản.
3. Thu gọn phép biến đổi đầu vào.
4. Giữ lại một **source input nhỏ + follow-up input + kết quả quan sát** có thể tái hiện.

Ví dụ nếu lỗi chỉ xuất hiện khi có hai dòng cùng giá, trường hợp `[(10,1), (10,1)]` có giá trị chẩn đoán hơn danh sách hàng trăm phần tử.

Cần đảm bảo bước shrinking vẫn duy trì **precondition của MR**. Thu nhỏ không kiểm soát có thể tạo dữ liệu ngoài miền, khiến “lỗi” xuất phát từ test thay vì hệ thống.

## 12. MR cho sắp xếp: nhiều quan hệ độc lập trong một test

Để minh họa khả năng phối hợp, ta dùng hàm sắp xếp các số nguyên `null` không được phép:

```java
import java.util.List;

static List<Integer> sortValues(List<Integer> input) {
    return input.stream().sorted().toList();
}
```

Có thể kiểm tra ba thuộc tính:

**(1) Invariance under permutation**

```java
assertEquals(
        sortValues(source),
        sortValues(reversedSource)
);
```

**(2) Idempotence**

```java
assertEquals(
        sortValues(source),
        sortValues(sortValues(source))
);
```

**(3) Output invariant**

```java
List<Integer> output = sortValues(source);

for (int i = 1; i < output.size(); i++) {
    if (output.get(i - 1) > output.get(i)) {
        throw new AssertionError("Result is not sorted");
    }
}
```

Thêm một invariant về **bảo toàn số lần xuất hiện**:

```java
import java.util.HashMap;
import java.util.Map;

static Map<Integer, Long> frequencies(List<Integer> values) {
    Map<Integer, Long> counts = new HashMap<>();

    for (Integer value : values) {
        counts.merge(value, 1L, Long::sum);
    }

    return counts;
}

assertEquals(frequencies(source), frequencies(output));
```

Các đoạn minh họa giả định được đặt trong một lớp test với biến `source` và `reversedSource` đã chuẩn bị. Hàm `frequencies` là một **oracle thành phần**, không cần tự thực hiện thuật toán sắp xếp; nó giúp phát hiện lỗi mất hoặc nhân bản phần tử.

### 12.1. Khi comparator chỉ so sánh một phần thông tin

Giả sử sắp xếp `Order(id, amount)` **chỉ theo amount**. Hai đơn cùng amount có thể giữ thứ tự tương đối từ đầu vào do tính ổn định của sắp xếp; khi hoán vị đầu vào, danh sách `Order` đầy đủ có thể **khác nhau** dù kết quả đều hợp lệ.

Vì vậy MR “hoán vị đầu vào → danh sách kết quả bằng tuyệt đối” **không đúng** nếu hợp đồng cho phép nhiều thứ tự giữa các phần tử cùng khóa.

Có thể sửa bằng một trong hai cách:

- **Bổ sung tie-breaker:** comparator theo `amount` rồi `id` nếu nghiệp vụ yêu cầu thứ tự đầy đủ.
- **Giảm độ mạnh của quan hệ:** chỉ so sánh dãy `amount` và số lần xuất hiện, hoặc so sánh tập/multiset theo luật cần thiết.

Không sửa test bằng cách bắt implementation phải làm điều mà đặc tả chưa yêu cầu.

## 13. MR với Stream API và tính hợp thành hàm

Trong phong cách hàm, nhiều phép biến đổi có quy luật hữu ích.

### 13.1. `map` phân phối qua phép nối danh sách

Với hàm thuần `f` và nguồn có thứ tự:

\[
map(f,\ a \mathbin{+\!\!+} b)
=
map(f,a) \mathbin{+\!\!+} map(f,b)
\]

Ví dụ:

```java
import java.util.List;
import java.util.stream.Stream;

List<Integer> left = List.of(1, 2);
List<Integer> right = List.of(3, 4);

List<Integer> together = Stream.concat(
        left.stream(), right.stream()
).map(n -> n * n).toList();

List<Integer> separately = Stream.concat(
        left.stream().map(n -> n * n),
        right.stream().map(n -> n * n)
).toList();

assertEquals(together, separately); // [1, 4, 9, 16]
```

Hai cách biểu diễn có thể cho cùng kết quả khi mapper chỉ phụ thuộc phần tử. Nhưng nếu mapper dùng một bộ đếm chia sẻ hoặc đọc trạng thái bị thay đổi theo thứ tự callback, quan hệ có thể không còn được bảo đảm.

### 13.2. `filter` phân phối qua phép nối

Với predicate thuần `p`:

\[
filter(p,\ a \mathbin{+\!\!+} b)
=
filter(p,a) \mathbin{+\!\!+} filter(p,b)
\]

```java
List<Integer> combined = Stream.concat(
        left.stream(), right.stream()
).filter(n -> n % 2 == 0).toList();

List<Integer> separated = Stream.concat(
        left.stream().filter(n -> n % 2 == 0),
        right.stream().filter(n -> n % 2 == 0)
).toList();

assertEquals(combined, separated); // [2, 4]
```

Nếu predicate phụ thuộc **vị trí tuyệt đối** của phần tử hoặc chứa trạng thái đếm, việc chia dữ liệu thành các nhóm có thể làm thay đổi điều kiện. Không được áp dụng MR này cho một phép lọc có side effect.

### 13.3. `map`/`filter` tuần tự và song song

Với nguồn `List` có encounter order và các hàm stateless, non-interfering:

```java
List<Integer> source = List.of(1, 2, 3, 4, 5, 6);

List<Integer> sequential = source.stream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * 10)
        .toList();

List<Integer> parallel = source.parallelStream()
        .filter(n -> n % 2 == 0)
        .map(n -> n * 10)
        .toList();

assertEquals(sequential, parallel);
```

Đây là MR hữu ích khi kiểm tra quá trình chuyển một pipeline **thuần** sang xử lý song song. `toList()` giữ encounter order của nguồn có thứ tự. Nhưng **thứ tự thực thi callback** có thể khác và không nên đưa vào expected.

Nếu đổi terminal thành `forEach` có side effect ghi vào một `ArrayList` dùng chung, ví dụ này không còn an toàn. `parallelStream` không tự sửa race condition.

## 14. Các quy luật Functor, Monad và giới hạn trong Java

Với một cấu trúc hỗ trợ `map` và `flatMap`, có thể đề xuất các quan hệ theo luật đại số như identity, composition, left identity, right identity và associativity.

Ví dụ với `Optional<T>`:

```java
import java.util.Optional;
import java.util.function.Function;

Optional<String> value = Optional.of("FP");

assertEquals(
        value,
        value.map(Function.identity())
);

assertEquals(
        value,
        value.flatMap(Optional::of)
);
```

Khi các hàm `A → Optional<B>` hợp lệ và thuần, quy luật associativity cho `flatMap` có dạng:

```text
m.flatMap(f).flatMap(g)
    =
m.flatMap(x -> f(x).flatMap(g))
```

Tuy nhiên, **không áp dụng máy móc luật cho mọi hàm Java có thể trả null**.

### 14.1. Phản ví dụ của `Optional.map` với null

`Optional.map` chuyển **kết quả mapper null** thành `Optional.empty()`. Trong khi đó, `Function.andThen` có thể đưa giá trị null từ `f` trực tiếp vào `g`:

```java
Function<String, String> f = text -> null;
Function<String, String> g = text ->
        text == null ? "RECOVERED" : text;

Optional<String> source = Optional.of("A");

Optional<String> left = source.map(f).map(g);
Optional<String> right = source.map(f.andThen(g));

System.out.println(left);  // Optional.empty
System.out.println(right); // Optional[RECOVERED]
```

Vì thế quan hệ:

```text
m.map(f).map(g) == m.map(f.andThen(g))
```

**không đúng cho mọi `Function` Java**. Khi viết metamorphic test từ quy luật Functor, phải hạn chế miền hàm để đáp ứng hợp đồng, chẳng hạn **không trả null**, không có side effect và không ném ngoại lệ ngoài các trường hợp đã mô hình hóa.

**Một MR sai có thể khiến test thất bại trên chương trình đúng.** Đây là lý do việc chứng minh hoặc giải thích tiền đề quan trọng hơn việc chỉ sao chép một đẳng thức từ sách.

### 14.2. Luật bất biến không đồng nghĩa đồng nhất tham chiếu

Hai `Optional` hoặc hai danh sách có thể có nội dung bằng nhau dù là **hai đối tượng khác nhau**. Trong kiểm thử giá trị, ưu tiên `equals`/`assertEquals`, không dùng `==` nếu hợp đồng không yêu cầu identity.

Nếu đầu ra chứa đối tượng mutable, kết quả `equals` cũng có thể thay đổi theo thời gian; nên tạo snapshot bất biến trước khi so sánh hoặc thiết kế một kiểu giá trị có invariant rõ ràng.

## 15. Tính đơn điệu: quan hệ rất mạnh nhưng dễ bị dùng sai

Một quan hệ phổ biến là:

> Khi tăng một đầu vào theo một hướng, đầu ra không giảm.

Ký hiệu:

\[
x' \ge x \Longrightarrow f(x') \ge f(x)
\]

Ví dụ nếu `calculateBasePrice(quantity)` chỉ tính `unitPrice × quantity` với giá đơn vị không âm và không có chiết khấu:

```java
static long basePrice(long unitPrice, int quantity) {
    if (unitPrice < 0 || quantity < 0) {
        throw new IllegalArgumentException();
    }

    return Math.multiplyExact(unitPrice, quantity);
}
```

Với `unitPrice ≥ 0`, và cả hai phép tính không tràn:

```java
long before = basePrice(100L, 3);
long after = basePrice(100L, 4);

assertTrue(after >= before);
```

Nhưng trong hệ thống báo giá thật:

- Giảm giá theo ngưỡng có thể làm **tổng tiền phải trả** giảm khi tăng số lượng.
- Phí vận chuyển cố định có thể bị miễn khi giỏ vượt ngưỡng.
- Làm tròn từng dòng và làm tròn trên tổng có thể tạo quan hệ khác nhau.
- Thuế, hoàn tiền, mã khuyến mãi hoặc sản phẩm tặng có thể phá tính đơn điệu đơn giản.

Vì thế nên nêu rõ **đầu ra nào** đang được kiểm tra. `subtotal` chưa áp dụng khuyến mãi có thể đơn điệu, còn `finalPayable` không nhất thiết có cùng quy luật.

## 16. Số thực dấu phẩy động và quan hệ xấp xỉ

Với số thực toán học, phép cộng kết hợp:

\[
(a+b)+c=a+(b+c)
\]

Nhưng `double` dùng số thực dấu phẩy động hữu hạn. Việc làm tròn có thể khiến hai cách nhóm khác nhau.

```java
double a = 1.0e16;
double b = -1.0e16;
double c = 1.0;

double left = (a + b) + c;
double right = a + (b + c);

System.out.println(left);  // 1.0
System.out.println(right); // 0.0
```

Vì vậy, không nên viết MR khẳng định **bit-for-bit equality** cho mọi phép tổng `double` được chia nhóm khác nhau.

Một quan hệ xấp xỉ có thể dùng:

\[
|actual-expected| \le \epsilon_{\mathrm{abs}}
       + \epsilon_{\mathrm{rel}}\cdot \max(|actual|,|expected|)
\]

Nhưng **chọn epsilon phải dựa trên đặc tả số học và miền dữ liệu**; một tolerance quá rộng có thể che lỗi nghiêm trọng.

Cần đặc biệt xử lý:

- `NaN`: phép so sánh và độ lệch có ngữ nghĩa riêng.
- `Infinity` và overflow.
- Giá trị rất gần `0`, nơi sai số tương đối không phù hợp.
- Tổng nhiều phần tử lớn, phép tính nhạy với thứ tự và hiện tượng triệt tiêu.

Nếu bài toán yêu cầu **tiền tệ chính xác**, một mô hình số nguyên theo đơn vị tiền nhỏ nhất hoặc `BigDecimal` với quy tắc scale/rounding rõ ràng thường phù hợp hơn việc đưa sai số vào test của `double`.

## 17. Ngẫu nhiên, thời gian và đồng thời: kiểm tra quan hệ gì?

Một chương trình đọc đồng hồ, sinh số ngẫu nhiên hoặc truy cập dữ liệu đang thay đổi **không còn là hàm thuần chỉ theo tham số hiển thị**.

Chẳng hạn:

```java
static String makeReference(String prefix) {
    return prefix + "-" + System.currentTimeMillis();
}
```

Không thể giả định hai lần gọi cùng `prefix` luôn cho chuỗi bằng nhau. MR `f(x) = f(x)` giữa hai lần chạy chỉ hợp lệ khi đã kiểm soát **mọi trạng thái ảnh hưởng kết quả**.

### 17.1. Đưa nguồn không xác định thành dependency

Một chiến lược theo phong cách hàm là tách trạng thái ngoại vi thành tham số:

```java
import java.time.Instant;

static String referenceAt(
        String prefix,
        Instant timestamp
) {
    return prefix + "-" + timestamp.toEpochMilli();
}
```

Giờ có thể kiểm tra:

```java
Instant fixed = Instant.parse("2026-12-07T00:00:00Z");

assertEquals(
        referenceAt("INV", fixed),
        referenceAt("INV", fixed)
);
```

Với thành phần tạo ID từ random generator, có thể inject `Random`/`RandomGenerator` có seed vào ranh giới test, nhưng cần nhớ **một generator mutable** có trạng thái tiến triển giữa các lần gọi. Nếu muốn kiểm tra một quan hệ thuần, có thể truyền seed và tạo một generator mới cho mỗi lần thực thi hoặc dùng một hàm sinh giá trị xác định theo seed.

### 17.2. Kết quả dữ liệu song song có thể bằng nhau dù lịch thực thi khác

Nếu `source.parallelStream().map(pureFn).toList()` dùng nguồn có encounter order, kết quả phải theo thứ tự logic. Vì vậy ta có thể so sánh với pipeline tuần tự.

**Không nên** kiểm tra số lượng thread thực tế, thứ tự log, hoặc thời điểm từng callback chạy, vì chúng không thuộc hợp đồng giá trị của pipeline.

Với một quy trình bất đồng bộ có timeout, việc chạy lặp lại không nhất thiết tạo cùng kết quả: tác vụ có thể hoàn tất trước hoặc sau deadline theo tải hệ thống. Nếu kiểm thử hành vi này, hãy **điều khiển điểm hoàn tất** bằng `CompletableFuture`, `CountDownLatch` hoặc test clock phù hợp thay vì giả định scheduler luôn nhất quán.

### 17.3. Những quan hệ không nên suy ra

- **“Chạy parallel luôn nhanh hơn sequential.”** Không phải quy luật về tính đúng; phụ thuộc kích thước dữ liệu và chi phí điều phối.
- **“Đổi thứ tự input không đổi mọi kết quả Stream.”** Sai nếu pipeline dùng `findFirst`, `limit`, phép nối có thứ tự hoặc semantics theo encounter order.
- **“Gọi hai lần cùng input phải cùng output.”** Sai nếu API hợp lệ phụ thuộc đồng hồ, random, trạng thái kho hoặc yêu cầu ngoài; phải kiểm soát dependency.
- **“Timeout thì side effect chắc chắn không xảy ra.”** Sai; timeout ở bên gọi không tự hủy công việc nền.

## 18. Hướng dẫn thiết kế một metamorphic test đáng tin cậy

Một quy trình thực dụng có bảy bước.

### Bước 1 — Xác định chức năng và kiểu kết quả

Đặt tên system under test. Nó là:

- Hàm thuần `List<Order> → Summary`?
- Bộ sắp xếp `List<Product> → List<Product>`?
- API tra cứu từ database có thể thiếu dữ liệu?
- Tác vụ tối ưu có thể trả nhiều đáp án hợp lệ?

Đầu ra có kiểu số, danh sách, map, một tập hợp ứng viên hay một trạng thái lỗi? Điều này quyết định quan hệ nên là **bằng nhau**, **đại lượng không giảm**, **bảo toàn tập**, hay **tương ứng sau phép đổi tên**.

### Bước 2 — Tìm sự biến đổi đầu vào không đổi ý nghĩa

Ví dụ:

- Đảo thứ tự dòng nếu nghiệp vụ không quan tâm thứ tự.
- Chia một dòng hàng thành hai dòng có cùng tổng số lượng.
- Thêm khoảng trắng biên nếu quy tắc normalize cho phép.
- Thay tên định danh không mang ý nghĩa, với ánh xạ một-một.
- Thêm dữ liệu không thỏa điều kiện lọc.
- Chia dữ liệu thành các chunk mà phép tổng hợp có thể gộp.

Không dùng phép biến đổi khiến precondition vi phạm. Với dữ liệu nghiệp vụ, một SKU trùng hoặc quantity âm có thể làm đầu vào mới không hợp lệ.

### Bước 3 — Phát biểu quan hệ đầu ra bằng lời trước

Ví dụ:

> Khi đảo thứ tự các dòng giỏ hợp lệ, **subtotal VND không đổi**.

Hoặc:

> Khi tăng `quantity` từ `q` lên `q + 1` trong miền không tràn, **subtotal tăng đúng `unitPriceVnd`**.

Việc phát biểu bằng lời giúp người đọc kiểm tra MR có đúng nghiệp vụ không. Nếu nhóm phát triển chưa thống nhất quan hệ này, **đừng mã hóa nó thành test**.

### Bước 4 — Ghi rõ precondition

Một MR phải nêu rõ:

- Có cho phép `null` không?
- Dữ liệu có thể trùng không?
- Kết quả phụ thuộc thứ tự nguồn không?
- Có khả năng overflow, làm tròn hoặc time-dependent logic không?
- Có side effect trong SUT không?
- Nếu dùng đa luồng, có snapshot đầu vào ổn định không?

Precondition không phải lời bào chữa sau khi test thất bại; nó là một phần của **hợp đồng trước khi chạy**.

### Bước 5 — Tạo follow-up input mà không sửa source

Ưu tiên các bản sao hoặc kiểu giá trị bất biến:

```java
List<Integer> source = List.of(3, 1, 2);

List<Integer> followUp = new ArrayList<>(source);
Collections.reverse(followUp);
```

Nếu sửa chính source trước khi gọi lần thứ hai, ta có nguy cơ so sánh sai vì **aliasing**, hoặc vì kết quả lần chạy đầu vẫn tham chiếu mutable data đã bị đổi.

### Bước 6 — Gọi SUT ít nhất hai lần và kiểm tra relation

```java
long first = CartTotals.subtotal(source);
long second = CartTotals.subtotal(followUp);

assertEquals(first, second);
```

Đây là phác họa: trong ví dụ thực tế `source`/`followUp` phải là `List<CartTotals.Line>`. Nếu relation không phải bằng nhau, mã kiểm tra phải biểu diễn đúng công thức quan hệ.

### Bước 7 — Lưu phản ví dụ và phân tích

Khi thất bại, ghi:

- Seed hoặc mã test case.
- Source input và follow-up input.
- Kết quả từng lần.
- Relation dự kiến và chỗ vi phạm.
- Phiên bản hệ thống/định dạng dữ liệu nếu có ý nghĩa.

Sau đó thu nhỏ phản ví dụ, xác minh precondition và kiểm tra xem lỗi thuộc **implementation**, **đặc tả**, hay **metamorphic relation**.

## 19. Chọn quan hệ đủ mạnh: tránh kiểm thử đúng vô nghĩa

Một MR yếu rất dễ pass dù code sai. Ví dụ:

```java
static int alwaysZero(List<Integer> input) {
    return 0;
}
```

Các quan hệ:

```text
f(reverse(x)) = f(x)
f(x ++ x) = 2*f(x)
f(x ++ [0]) = f(x)
```

đều đúng với `alwaysZero`. Để phát hiện lỗi này, cần thêm:

- **Golden cases:** vài giá trị đã biết như `sum([2,3]) = 5`.
- **Output invariant:** nếu có số dương và không âm, tổng phải có quan hệ với các phần tử.
- **Quan hệ không đồng nhất:** `sum(x ++ [k]) = sum(x) + k` với `k > 0` và không tràn.
- **Independent implementation:** so sánh một cách tính đơn giản, chậm nhưng độc lập trên dữ liệu nhỏ.
- **Mutation testing:** cố ý đưa lỗi như thay `+` bằng `-` để xem bộ MR có phát hiện không.

### 19.1. Một MR dựa vào output khác thế nào?

Ta có thể xây quan hệ:

```text
f(append(x, k)) = f(x) + k
```

với `k` được biết, nên kiểm thử **giá trị chênh lệch** mà không cần biết tổng `f(x)`. Quan hệ này có thể bắt `alwaysZero` khi `k != 0`.

Nhưng vẫn phải chứng minh rằng **thêm phần tử `k` đóng góp đúng `k`**. Nếu phần tử thêm có phí vận chuyển, giảm giá theo bậc hoặc giới hạn dung lượng, quan hệ sẽ sai.

### 19.2. Mutation testing đánh giá độ mạnh của MR

Giả sử implementation bị đột biến:

- Thay `Math.addExact` bằng phép trừ.
- Bỏ qua phần tử cuối.
- Nhân số lượng hai lần.
- Thêm phí cố định vào mỗi dòng.

Các quan hệ khác nhau phát hiện các lỗi khác nhau. Nếu một mutation sai mà toàn bộ test vẫn pass, ta cần xem lại **sự đa dạng của quan hệ**, chứ không nhất thiết chỉ tăng số lượng input.

## 20. Bảng chọn MR theo loại bài toán lập trình hàm

| Loại hàm/bài toán | MR đáng cân nhắc | Cạm bẫy |
| --- | --- | --- |
| Chuẩn hóa `String → String` | Idempotence; thêm biến thể biểu diễn tương đương | Unicode, locale, null, dữ liệu mất thông tin |
| Sắp xếp `List<T> → List<T>` | Hoán vị đầu vào; idempotence; bảo toàn tần suất | Comparator ties, stability, null |
| Lọc dữ liệu | Thêm phần tử chắc chắn không đạt predicate | Predicate có state, `limit`/`findFirst`, order |
| Tổng/đếm | Chia-gộp; nhân đôi; thêm phần tử 0 | Overflow, float, phí theo nhóm |
| Hợp thành `map` | Phân phối qua nối dữ liệu | Hàm trả null, exceptions, side effects |
| `Optional.flatMap` | Identity/associativity trên miền hợp lệ | Mapper trả null Optional hoặc phụ thuộc state |
| Báo cáo `groupingBy` | Hoán vị nguồn không đổi counts/sums | Thứ tự khóa/list nhóm không được bảo đảm |
| Pipeline song song thuần | Giá trị tương đương với tuần tự | Encounter order, stateful callbacks, floating-point reduce |
| Đồ thị/đường đi | Đổi tên đỉnh một-một → kết quả đổi tên tương ứng | Tie-breaking theo ID, hướng cạnh, trọng số |
| Bộ tối ưu | Thêm ràng buộc → miền nghiệm không rộng hơn | Không đồng nghĩa mọi chỉ số kết quả biến đổi đơn điệu |
| API có I/O | Kiểm tra hợp đồng trạng thái, idempotency, retry | Trạng thái ngoài thay đổi; timeout không phải kết quả |
| Hệ thống async | Giữ nguyên outcome khi thay lịch thực thi hợp lệ | Race, cancellation, tài nguyên, nondeterminism |

Đối với đồ thị, tối ưu và API bất đồng bộ, những hàng trong bảng là **gợi ý phân tích** chứ chưa phải test có thể sao chép nguyên văn. Chỉ thực hiện MR sau khi đặc tả về kết quả và tiền đề đã rõ.

## 21. Những hiểu lầm thường gặp

**“Metamorphic testing là chạy cùng một hàm hai lần với cùng input.”** Không. Cần một **phép biến đổi hoặc quan hệ có ý nghĩa** giữa các lần chạy, không chỉ lặp lại cho đủ số lần.

**“Không cần expected nên test luôn đúng.”** Không. MR chính là một dạng oracle quan hệ; nó có thể bị phát biểu sai hoặc quá yếu.

**“Một MR pass nghĩa là implementation hoàn toàn đúng.”** Không. Hàm luôn trả hằng số có thể thỏa nhiều MR đơn giản.

**“Chỉ cần sinh thật nhiều input ngẫu nhiên.”** Không. Phải chọn quan hệ đủ mạnh, đúng miền dữ liệu và dễ tái hiện khi thất bại.

**“Hoán vị input không bao giờ đổi output.”** Sai nếu nghiệp vụ quan tâm thứ tự như `findFirst`, `limit`, sắp xếp ổn định theo tie, hoặc đánh dấu thứ tự nhập.

**“Tách list rồi gộp kết quả luôn bằng xử lý list đầy đủ.”** Sai với median, top-K không giữ đủ ứng viên, phép toán không kết hợp hoặc phép tính phụ thuộc toàn cục.

**“Mọi phép tính trên Stream là pure.”** Không. Mapper/predicate có thể sửa biến chung, truy vấn I/O hoặc đọc đồng hồ.

**“Dùng `parallelStream` phải cho log cùng thứ tự.”** Không. Nếu kết quả cần giữ encounter order, so sánh **giá trị kết quả**, không so thứ tự callback.

**“Số thực dấu phẩy động luôn thỏa tính kết hợp như số thực toán học.”** Không. Phải xét phép làm tròn và tolerance có cơ sở.

**“Không ném lỗi là bằng chứng kết quả đúng.”** Không. Đó chỉ là một thuộc tính rất yếu; chương trình có thể trả số liệu sai mà không crash.

**“Property-based testing và metamorphic testing là một.”** Không hoàn toàn. Property-based testing là cách biểu diễn/sinh/kiểm các thuộc tính; metamorphic testing là kiểu quan hệ giữa các thực thi, hai kỹ thuật bổ trợ nhau.

**“Có thể dùng luật Functor cho mọi callback Java.”** Không. Các hàm trả null, ném ngoại lệ hoặc có side effect có thể làm hỏng điều kiện áp dụng luật.

**“Đã phát hiện thất bại thì chắc chắn SUT sai.”** Không. Cần kiểm tra lại **precondition và định nghĩa MR** trước khi kết luận.

## 22. Bài tập vận dụng

### Bài 1 — Xác định source, transformation và relation

Một hàm `sortAscending(List<Integer>)` nhận danh sách số nguyên. Hãy viết đầy đủ ba thành phần:

1. Source input.
2. Phép biến đổi tạo follow-up input.
3. Quan hệ phải đúng giữa hai đầu ra.

Sau đó nêu một implementation sai vẫn có thể vượt qua quan hệ ấy. Đề xuất thêm một invariant khác để phát hiện implementation sai đó.

**Gợi ý:** Dùng phép đảo input và quan hệ hai kết quả sắp bằng nhau. Hàm luôn trả list rỗng vẫn vượt qua, nên cần kiểm tra bảo toàn số lượng/tần suất phần tử.

### Bài 2 — Quan hệ tính tổng giỏ hàng

Hãy viết MR cho `CartTotals.subtotal` khi:

- Đảo thứ tự các dòng.
- Tách một dòng số lượng `q ≥ 2` thành hai dòng có tổng số lượng `q`.
- Thêm dòng có giá `0`.
- Nhân đôi toàn bộ giỏ.

Nêu **miền dữ liệu chống overflow** và giải thích vì sao quan hệ nhân đôi không nhất thiết đúng cho một hàm `totalAfterShipping` có phí cố định theo giỏ.

### Bài 3 — Kiểm thử chuẩn hóa

Với `normalize(text)` được đặc tả bằng `strip` rồi chuyển chữ ASCII thành lowercase, hãy viết hai MR:

1. `normalize(normalize(text)) == normalize(text)`.
2. `normalize(" " + text + " ") == normalize(text)`.

Một implementation chỉ chuyển lowercase nhưng không strip sẽ thỏa quan hệ nào? Quan hệ nào phát hiện lỗi thiếu strip?

### Bài 4 — Bảo toàn đa tập khi sắp xếp

Từ hai danh sách đầu vào và đầu ra, hãy viết hàm `frequencies` trả `Map<Integer, Long>`. Vì sao so sánh tần suất tốt hơn so sánh `Set` khi đầu vào có phần tử trùng? Nêu một lỗi mà kiểm tra `Set` không phát hiện.

### Bài 5 — Phản ví dụ với Optional

Hãy tính:

```java
Function<String, String> f = x -> null;
Function<String, String> g =
        x -> x == null ? "RECOVERED" : x;

Optional<String> m = Optional.of("A");
```

So sánh `m.map(f).map(g)` với `m.map(f.andThen(g))`. Giải thích vì sao không thể dùng công thức Functor composition như một MR vô điều kiện cho mọi `Function` Java.

### Bài 6 — Tổng double không kết hợp bit-for-bit

Dùng `double a = 1e16`, `b = -1e16`, `c = 1` để tính hai cách nhóm phép cộng. Vì sao `assertEquals(left, right)` theo bit/value tuyệt đối có thể không phù hợp với phép tính tài chính hoặc khoa học? Đề xuất tiêu chí chấp nhận sai số **dựa trên yêu cầu bài toán**, không chọn tolerance ngẫu nhiên.

### Bài 7 — Hoán vị nguồn và groupingBy

Một pipeline tạo `Map<String, Long>` bằng `groupingBy(Category::code, counting())`. Nếu đảo thứ tự danh sách nguồn, những gì nên giữ nguyên? Có nên so sánh `Map.toString()` nguyên văn khi không dùng `TreeMap` không? Phân biệt giá trị map bằng nhau với thứ tự duyệt khóa.

### Bài 8 — Đối chiếu parallel/sequential

Cho `List<Integer>` và một `Predicate` thuần, hãy viết hai pipeline giống nhau, một dùng `stream()`, một dùng `parallelStream()`, kết thúc bằng `toList()`. Tại sao hai kết quả có thể được so sánh bằng `assertEquals`? Nếu đổi terminal sang `forEach` ghi vào một `ArrayList` ngoài, giả định nào bị phá?

### Bài 9 — Thiết kế một MR sai rồi sửa lại

Một nhóm đề xuất: “Nếu tăng số lượng sản phẩm trong giỏ lên một đơn vị thì **tổng thanh toán sau khuyến mãi** luôn tăng đúng bằng giá đơn vị”. Hãy đưa ra một chính sách miễn ship hoặc giảm giá làm phản ví dụ. Sau đó viết lại MR áp dụng cho **subtotal trước giảm giá** trên miền không tràn.

### Bài 10 — Dự án mini: công cụ báo cáo nhiều trang

Một service nhận danh sách giao dịch, lọc trạng thái `PAID` và tính tổng theo danh mục. Hãy thiết kế:

1. MR đổi thứ tự giao dịch không đổi tổng theo danh mục.
2. MR thêm giao dịch `PENDING` không đổi báo cáo `PAID`.
3. MR chia nguồn thành hai trang rồi gộp tổng theo khóa phải bằng báo cáo một lần.
4. Test nguồn rỗng, một phần tử, trùng mã giao dịch và dữ liệu sai.
5. Cách lưu seed và thu nhỏ phản ví dụ.

Với trùng mã giao dịch, hãy nói rõ **quy tắc nghiệp vụ**: tính từng record, hay khử trùng theo ID? Hai chính sách sẽ dẫn đến MR khác nhau.

### Câu hỏi tự kiểm tra

**Nếu không biết kết quả đúng của từng lần chạy, metamorphic testing có thể chứng minh hàm đúng với mọi đầu vào không?**

**Không.** Nó tạo những oracle quan hệ hữu ích để phát hiện lỗi và kiểm tra tính nhất quán theo hợp đồng. Để có độ tin cậy cao, cần kết hợp MR có tiền đề đúng với kiểm thử ví dụ chuẩn, invariant đầu ra, kiểm thử dữ liệu biên, kiểm thử lỗi và — khi thích hợp — một implementation độc lập để đối chiếu.

## 23. Tổng kết

**Metamorphic testing kiểm tra quan hệ giữa các thực thi khi kết quả cụ thể khó xác định.** Một kiểm thử tốt phải nói rõ **đầu vào nguồn**, **phép biến đổi đầu vào**, **quan hệ đầu ra** và **miền giá trị áp dụng**. Không cần biết chính xác `f(x)`, nhưng nhất thiết phải biết quan hệ nào được đặc tả yêu cầu.

Trong lập trình hàm, các tính chất như **idempotence**, **bất biến dưới hoán vị**, **tính kết hợp**, **phân phối qua phép nối**, **identity** và **hợp thành các hàm thuần** tạo nguồn MR phong phú. Chúng cũng chỉ ra vì sao **trạng thái mutable, side effect, null, overflow, floating point và lịch chạy song song** cần được xem xét cẩn thận: nếu tiền đề bị phá, một luật đúng trong mô hình toán học có thể không đúng với toàn bộ hành vi Java.

Hãy kết hợp **quan hệ mạnh**, **ví dụ chuẩn nhỏ**, **dữ liệu sinh có seed**, **counterexample được thu nhỏ** và **kiểm thử ranh giới lỗi**. Như vậy, việc kiểm thử không chỉ hỏi “kết quả lần chạy này có đúng con số đã ghi sẵn không?” mà còn hỏi một câu thường có sức phát hiện lỗi mạnh hơn: **“Nếu thay đổi đầu vào theo cách mà nghiệp vụ cho phép, hệ thống có giữ đúng những quan hệ bắt buộc không?”**
