# NullPointerException khi unboxing giá trị `null`

## 1. Vấn đề: mã biên dịch được nhưng lỗi khi chạy

Từ Java 5, **autoboxing** cho phép Java tự chuyển giá trị kiểu nguyên thủy (`int`, `long`, `boolean`, ...) sang lớp bao tương ứng (`Integer`, `Long`, `Boolean`, ...); **unboxing** làm chiều ngược lại. Cơ chế này vẫn được dùng thường xuyên trong Java hiện đại, nhất là khi làm việc với generic, collection, API trả về lớp bao hoặc cờ trạng thái có thể thiếu dữ liệu.

Nguy cơ xuất hiện khi một biến lớp bao có giá trị **`null`** nhưng biểu thức cần giá trị nguyên thủy. Java cố unbox biến đó và ném `NullPointerException` (NPE) **tại thời điểm chạy**.

```java
Integer quantity = null;
int value = quantity; // Biên dịch được; ném NullPointerException khi chạy
```

Về mặt ý nghĩa, câu lệnh trên tương đương với lời gọi:

```java
int value = quantity.intValue(); // quantity == null nên không thể gọi intValue()
```

Đây là nguyên nhân cốt lõi: **`null` biểu thị không có đối tượng, nên không tồn tại giá trị nguyên thủy để lấy ra**. Trình biên dịch không nhất thiết biết ở thời điểm biên dịch rằng biến sẽ là `null` khi chương trình chạy.

> Ghi nhớ: Kiểu nguyên thủy `int` không thể chứa `null`; lớp bao `Integer` có thể chứa `null`. Khi chuyển `Integer` sang `int`, cần bảo đảm đối tượng khác `null`.

## 2. Unboxing ngầm xảy ra ở đâu?

Không chỉ phép gán `Integer` sang `int` mới gây lỗi. Bất kỳ ngữ cảnh nào yêu cầu giá trị nguyên thủy đều có thể kích hoạt unboxing.

| Ngữ cảnh | Ví dụ có thể ném NPE | Vì sao? |
| --- | --- | --- |
| Gán cho kiểu nguyên thủy | `int n = boxed;` | Cần `boxed.intValue()`. |
| Tính toán số học | `int total = boxed + 1;` | Toán tử `+` cần giá trị số nguyên thủy. |
| So sánh với kiểu nguyên thủy | `if (boxed > 0)` hoặc `if (boxed == 0)` | Java unbox `boxed` để so sánh. |
| Toán tử tăng/giảm | `boxed++;` | Cần lấy giá trị hiện tại để cộng một, rồi boxing lại. |
| Truyền đối số kiểu nguyên thủy | `consume(boxed);` với `consume(int n)` | Cần chuyển `Integer` thành `int`. |
| Điều kiện logic | `if (enabled)` với `Boolean enabled` | Cần `enabled.booleanValue()`. |
| Phép tính dùng phần tử collection | `sum += counts.get(key);` | `Map.get` có thể trả về `null`. |

Ví dụ, các trường hợp sau **độc lập với nhau** và đều có khả năng ném NPE nếu biến tương ứng là `null`:

```java
Integer count = null;
Boolean enabled = null;

// int a = count;                // NPE: unboxing khi gán
// int b = count + 10;           // NPE: unboxing trong phép cộng
// boolean c = count > 0;        // NPE: unboxing để so sánh
// count++;                      // NPE: unboxing để tăng
// if (enabled) { /* ... */ }    // NPE: unboxing Boolean
```

**Phân biệt quan trọng:** `boxed == null` là phép kiểm tra tham chiếu, không unbox, nên an toàn. Khi hai toán hạng đều có kiểu tham chiếu `Integer`, phép `==` có thể so sánh danh tính đối tượng; nhưng `boxed == 0` có một toán hạng `int` nên gây unboxing. Vì vậy, đừng dùng `==` để so sánh *giá trị* giữa hai lớp bao; hãy xét `equals` hoặc `Objects.equals` tùy chính sách `null`.

## 3. Ba tình huống dễ bỏ sót trong chương trình thực tế

### 3.1. `Map.get()` trả về `null`

Generic collection như `Map<String, Integer>` lưu các đối tượng `Integer`, không lưu `int` trực tiếp. Khi không tìm thấy khóa, `Map.get()` thường trả về `null`; ngoài ra một số triển khai như `HashMap` còn cho phép một khóa được ánh xạ trực tiếp tới giá trị `null`.

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("BOOK", 12);

int books = stock.get("BOOK"); // 12: an toàn với dữ liệu hiện tại
int pens  = stock.get("PEN");  // NPE: khóa "PEN" không tồn tại
```

Ngay cả `Map.getOrDefault()` (có từ Java 8) cũng **không mặc nhiên thay thế giá trị `null` đã được gán cho khóa**:

```java
Map<String, Integer> stock = new HashMap<>();
stock.put("PEN", null);

int pens = stock.getOrDefault("PEN", 0); // Vẫn NPE
```

`getOrDefault` dùng giá trị mặc định khi **không có ánh xạ cho khóa**, nhưng trả về `null` nếu khóa tồn tại với giá trị `null` trong `HashMap`. Nếu nguồn dữ liệu có thể chứa `null`, cần xử lý trường hợp đó trước khi unboxing.

### 3.2. `Boolean` ba trạng thái bị dùng như `boolean`

Một `Boolean` có thể là `true`, `false` hoặc `null`. Khi đưa trực tiếp vào `if`, Java cần một `boolean` nên cố unbox.

```java
Boolean approved = null;

// if (approved) {                // NPE
//     sendNotification();
// }
```

Nếu yêu cầu nghiệp vụ cho phép xem `null` như `false`, có thể viết:

```java
if (Boolean.TRUE.equals(approved)) {
    sendNotification();
}
```

Nếu `null` phải được xử lý riêng, kiểm tra tường minh:

```java
if (approved == null) {
    throw new IllegalStateException("Chưa xác định trạng thái phê duyệt");
}

if (approved) { // An toàn: đã loại trừ null
    sendNotification();
}
```

Biểu thức `approved != null && approved` cũng an toàn do `&&` **dừng đánh giá** khi vế trái là `false`. Tránh thay `&&` bằng `&`: với toán hạng boolean, `&` luôn đánh giá cả hai vế, có thể gây NPE tại vế `approved`.

### 3.3. Toán tử ba ngôi (`?:`) tự unbox

Với hai nhánh có kiểu `Integer` và `int`, toán tử ba ngôi số học có thể xác định kiểu kết quả là `int`; nhánh `Integer` được chọn sẽ bị unbox.

```java
Integer cached = null;
boolean useCache = true;

Integer result = useCache ? cached : 0; // NPE dù biến nhận là Integer
```

Ở đây, `Integer result` **không** ngăn việc unboxing trong biểu thức: nhánh `cached` được chọn, Java phải chuyển nó sang `int` trước khi có thể boxing lại kết quả.

Cách viết rõ nghĩa khi `null` được phép coi là `0`:

```java
Integer cached = null;
int result = cached != null ? cached : 0; // 0, không NPE
```

Biểu thức này an toàn vì chỉ chọn nhánh `cached` khi nó khác `null`. Nếu `null` có ý nghĩa riêng, không nên thay bằng `0` một cách âm thầm.

## 4. Chọn chính sách xử lý `null` trước khi unboxing

Không có một cách xử lý phù hợp cho mọi nghiệp vụ. Hãy quyết định ý nghĩa của `null` **tại ranh giới dữ liệu** (nhận từ API, cơ sở dữ liệu, cấu hình, collection) rồi áp dụng nhất quán.

| Ý nghĩa của `null` | Cách xử lý phù hợp | Ví dụ |
| --- | --- | --- |
| Thiếu dữ liệu tương đương giá trị mặc định hợp lệ | Thay bằng giá trị mặc định *sau khi* kiểm tra `null` | Không có số lượng đặt hàng thì bằng `0`, nếu đó là quy tắc được xác nhận. |
| Thiếu dữ liệu là lỗi nghiệp vụ | Kiểm tra và ném ngoại lệ có thông điệp rõ ràng | Thiếu giá tiền bắt buộc thì từ chối tính tổng. |
| Thiếu dữ liệu là trạng thái hợp lệ riêng biệt | Giữ kiểu `Integer`/`Boolean`, hoặc mô hình hóa rõ sự vắng mặt | Điểm đánh giá chưa được chấm khác với điểm `0`. |
| Giá trị được bảo đảm không `null` theo hợp đồng | Xác nhận điều kiện ngay tại đầu vào; sau đó mới unbox | Kiểm tra tham số `count` trước khi tính toán. |

**Cách 1 — Kiểm tra rồi đặt mặc định** khi mặc định là hợp lệ:

```java
static int quantityOrZero(Map<String, Integer> quantities, String sku) {
    Integer value = quantities.get(sku);
    return value != null ? value : 0;
}
```

Cách này xử lý cả khóa không tồn tại lẫn khóa có giá trị `null`. Tuy nhiên, cần bảo đảm rằng `0` thực sự biểu thị tình huống thiếu số lượng.

**Cách 2 — Báo lỗi sớm** khi dữ liệu bắt buộc phải có:

```java
static int requiredQuantity(Map<String, Integer> quantities, String sku) {
    Integer value = quantities.get(sku);
    if (value == null) {
        throw new IllegalArgumentException("Thiếu số lượng cho mã hàng: " + sku);
    }
    return value; // Unboxing chỉ xảy ra sau khi kiểm tra
}
```

Trong Java hiện đại, có thể dùng `Objects.requireNonNull(value, "quantity must not be null")` để thông báo chính xác hợp đồng không cho phép `null`. Phương thức này chủ động ném NPE với thông điệp đã chọn; nó **không** tự cung cấp giá trị thay thế.

**Cách 3 — Giữ nguyên trạng thái vắng mặt** nếu cần phân biệt:

```java
static Integer findRating(Map<String, Integer> ratings, String userId) {
    return ratings.get(userId); // Caller xử lý trạng thái không có kết quả
}
```

Khi thiết kế API mới, `OptionalInt` (Java 8+) có thể biểu diễn một giá trị `int` có thể vắng mặt. Không nhất thiết bọc mọi trường hoặc mọi tham số trong `OptionalInt`; hãy chọn kiểu phản ánh đúng hợp đồng của API.

## 5. Ví dụ hoàn chỉnh: xử lý dữ liệu từ collection

Ví dụ dưới đây chạy trên Java hiện đại và minh họa đồng thời unboxing của `Integer`, `Boolean` cùng chính sách xử lý dữ liệu thiếu:

```java
import java.util.HashMap;
import java.util.Map;

public class NullUnboxingDemo {
    static int quantityOrZero(Map<String, Integer> quantities, String sku) {
        Integer value = quantities.get(sku);
        return value == null ? 0 : value;
    }

    static boolean shouldShip(Boolean approved) {
        return Boolean.TRUE.equals(approved); // null được xem là false
    }

    static int requiredPrice(Map<String, Integer> prices, String sku) {
        Integer value = prices.get(sku);
        if (value == null) {
            throw new IllegalArgumentException("Thiếu đơn giá cho: " + sku);
        }
        return value;
    }

    public static void main(String[] args) {
        Map<String, Integer> quantities = new HashMap<>();
        quantities.put("A", 3);
        quantities.put("B", null);

        System.out.println(quantityOrZero(quantities, "A")); // 3
        System.out.println(quantityOrZero(quantities, "B")); // 0
        System.out.println(quantityOrZero(quantities, "C")); // 0

        Boolean approved = null;
        System.out.println(shouldShip(approved)); // false

        Map<String, Integer> prices = new HashMap<>();
        prices.put("A", 150);
        System.out.println(requiredPrice(prices, "A")); // 150

        // requiredPrice(prices, "B");
        // Ném IllegalArgumentException có thông điệp chủ động.
    }
}
```

Các phương thức ví dụ dùng chính sách khác nhau vì **dữ liệu có ý nghĩa khác nhau**: thiếu số lượng được quy về `0`, trạng thái phê duyệt chưa có được xem là chưa duyệt, còn thiếu đơn giá là lỗi. Trong hệ thống thực tế, cần thống nhất các quy tắc này với yêu cầu nghiệp vụ.

## 6. Cách điều tra NPE liên quan đến unboxing

Khi gặp `NullPointerException` tại dòng trông như chỉ có phép tính hoặc điều kiện:

1. **Tìm biến lớp bao:** `Integer`, `Long`, `Double`, `Boolean`, `Character`... hoặc kết quả `Map.get()`, hàm trả về lớp bao.
2. **Xác định chỗ cần kiểu nguyên thủy:** phép gán, phép toán, phép so sánh, `if`, phương thức nhận tham số nguyên thủy hoặc biểu thức `?:`.
3. **Lần ngược nguồn `null`:** khóa không tồn tại, ánh xạ có giá trị `null`, giá trị mặc định chưa được gán, trường từ API chưa có, hoặc kết quả tra cứu có thể vắng mặt.
4. **Quy định ý nghĩa `null`:** giá trị mặc định, lỗi bắt buộc, hay trạng thái cần giữ lại; sửa đúng ở ranh giới dữ liệu.
5. **Thêm kiểm thử cho từng trạng thái:** giá trị hợp lệ, `null`, khóa vắng mặt và (nếu có) giá trị `0`/`false` thực sự. Chúng có thể mang ý nghĩa khác nhau.

Một lỗi phổ biến là tìm cách bọc toàn bộ phép tính bằng `try/catch (NullPointerException)` rồi mặc định `0`. Cách này dễ che khuất dữ liệu sai và che cả NPE từ những nguyên nhân khác. Kiểm tra `null` trực tiếp tại nơi dữ liệu đi vào chương trình giúp mã dễ đọc và dễ kiểm chứng hơn.

## 7. Tự kiểm tra hiểu biết

Xét các đoạn mã độc lập dưới đây:

```java
Integer a = null;
Integer b = null;
boolean x = (a == null);      // A
boolean y = (a == b);         // B
// boolean z = (a == 0);      // C

Boolean flag = null;
boolean p = Boolean.TRUE.equals(flag); // D
boolean q = flag != null && flag;      // E

Integer count = null;
int n = count != null ? count : 0;     // F
```

| Biểu thức | Kết quả | Giải thích |
| --- | --- | --- |
| A | `true` | So sánh tham chiếu với `null`, không unbox. |
| B | `true` | Hai tham chiếu đều là `null`, nên bằng nhau theo `==`; không unbox. |
| C (nếu bỏ chú thích) | Ném NPE | So sánh `Integer` với `int` gây unboxing. |
| D | `false` | `Boolean.TRUE.equals(null)` an toàn. |
| E | `false` | `&&` không đánh giá vế phải khi `flag == null`. |
| F | `0` | Chỉ unbox nhánh `count` sau kiểm tra khác `null`. |

**Bài tập áp dụng:** Viết phương thức tính tổng số lượng từ `Map<String, Integer>` trong đó khóa thiếu được coi là `0`, nhưng khóa có giá trị `null` phải báo lỗi. Gợi ý: dùng `containsKey` để phân biệt **khóa không tồn tại** với **khóa tồn tại và có giá trị `null`**, rồi mới chuyển giá trị sang `int`.

## 8. Điều cần nhớ

- Java tự unbox lớp bao khi ngữ cảnh đòi hỏi kiểu nguyên thủy; unboxing `null` ném `NullPointerException` lúc chạy.
- `if (nullableBoolean)`, phép tính với `Integer`, `Map.get()` và `?:` trộn kiểu `Integer`/`int` là các vị trí dễ bỏ sót.
- Kiểm tra `null` **trước** chỗ unbox. Với cờ nullable, `Boolean.TRUE.equals(flag)` an toàn khi `null` được hiểu là `false`.
- Không mặc định xem dữ liệu thiếu bằng `0` hoặc `false` nếu nghiệp vụ cần phân biệt; hãy xác định chính sách rõ ràng ngay tại đầu vào.

