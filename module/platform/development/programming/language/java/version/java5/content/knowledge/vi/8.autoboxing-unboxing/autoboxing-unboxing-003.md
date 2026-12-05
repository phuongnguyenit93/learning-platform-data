# Unboxing trong phép tính, so sánh và điều kiện

## 1. Unboxing là gì và vì sao cần hiểu trong biểu thức?

Từ **Java 5**, ngôn ngữ hỗ trợ **autoboxing** (tự chuyển kiểu nguyên thủy thành đối tượng wrapper tương ứng) và **unboxing** (tự lấy giá trị nguyên thủy từ wrapper). Hai chuyển đổi này làm cho mã sử dụng các kiểu như `Integer`, `Long` và `Boolean` ngắn gọn hơn, đặc biệt khi kết hợp **generics** và **Collections**. Tuy nhiên, khi wrapper tham gia phép tính, so sánh hoặc điều kiện, trình biên dịch có thể chèn thao tác unboxing dù mã nguồn không gọi `intValue()`, `booleanValue()`...

Ví dụ:

```java
Integer price = Integer.valueOf(20);
int total = price + 5; // Integer -> int, rồi phép cộng int.

Boolean enabled = Boolean.TRUE;
if (enabled) {         // Boolean -> boolean trước khi kiểm tra.
    System.out.println(total); // 25
}
```

Vấn đề quan trọng: **wrapper có thể là `null`, còn giá trị nguyên thủy thì không**. Vì vậy, một biểu thức tưởng như phép toán bình thường có thể ném `NullPointerException` ngay ở bước unboxing. Ngữ nghĩa của toán tử cũng khác nhau tùy hai toán hạng đều là wrapper hay một bên là nguyên thủy.

Kết thúc bài học, bạn có thể:

1. Xác định khi nào toán tử số học buộc wrapper phải unbox và kiểu kết quả được suy ra ra sao.
2. Phân biệt so sánh **giá trị số**, **danh tính đối tượng** và **nội dung đối tượng**.
3. Dùng `Boolean` an toàn trong `if`, `while`, các phép `&&`, `||`, `!` và toán tử ba ngôi.
4. Xử lý `null` có chủ đích, hiểu thứ tự đánh giá và tránh những lỗi chỉ phát sinh tại runtime.
5. Áp dụng đúng kiến thức Java 5 vào mã Java hiện đại mà không phụ thuộc vào API cũ hoặc giả định tối ưu hóa không được bảo đảm.

## 2. Bảng kiểu primitive và wrapper tương ứng

| Kiểu nguyên thủy | Wrapper | Phương thức unbox tường minh | Ví dụ unboxing tự động |
| --- | --- | --- | --- |
| `boolean` | `Boolean` | `booleanValue()` | `if (flag)` với `flag` là `Boolean` |
| `byte` | `Byte` | `byteValue()` | `byte value = boxedByte;` |
| `short` | `Short` | `shortValue()` | `short value = boxedShort;` |
| `char` | `Character` | `charValue()` | `char value = boxedChar;` |
| `int` | `Integer` | `intValue()` | `int value = boxedInt;` |
| `long` | `Long` | `longValue()` | `long value = boxedLong;` |
| `float` | `Float` | `floatValue()` | `float value = boxedFloat;` |
| `double` | `Double` | `doubleValue()` | `double value = boxedDouble;` |

`String`, `BigDecimal` và `BigInteger` **không** phải các wrapper primitive mà Java có cơ chế unboxing tự động. Chúng có thể cung cấp phương thức chuyển đổi hoặc phép toán riêng, nhưng không thể mặc nhiên dùng như `int` hoặc `double`:

```java
java.math.BigDecimal amount = new java.math.BigDecimal("12.50");
// double x = amount; // Không biên dịch: không có auto-unboxing.
double x = amount.doubleValue(); // Chuyển đổi tường minh; có thể mất độ chính xác.
```

### Các bước trong biểu thức

```text
Integer wrapper
      |
      | unboxing (ngầm định nếu ngữ cảnh cho phép)
      v
int primitive
      |
      | có thể tiếp tục mở rộng kiểu / numeric promotion
      v
long, float, double hoặc int
      |
      | phép toán trên các giá trị primitive
      v
kết quả primitive
      |
      | boxing trở lại nếu kiểu đích là wrapper
      v
Integer / Long / Double ... theo kiểu kết quả
```

Đây là một **mô hình giải thích ngữ nghĩa**, không phải cam kết rằng JVM luôn cấp phát đối tượng mới hay thực thi đúng từng bước máy như sơ đồ. JIT có thể tối ưu hóa; chương trình vẫn phải đúng theo các quy tắc chuyển đổi của Java.

## 3. Unboxing trong phép toán số học

### 3.1. Các toán tử thường kích hoạt unboxing

Khi wrapper tham gia các phép số học `+`, `-`, `*`, `/`, `%`, dấu `+`/`-` một ngôi, tăng giảm `++`/`--`, hoặc một số phép toán bit và dịch bit, Java có thể cần giá trị primitive. Với kiểu số, **binary numeric promotion** quy định kiểu dùng cho phép toán.

```java
Integer a = Integer.valueOf(8);
Integer b = Integer.valueOf(3);

int sum = a + b;         // 11: unbox cả a và b thành int.
int difference = a - b;  // 5
int product = a * b;     // 24
int quotient = a / b;    // 2: chia số nguyên.
int remainder = a % b;   // 2

long widened = a + 2L;   // a -> int -> long; kết quả là long.
double fraction = a / 2.0; // a -> int -> double; kết quả 4.0.
```

Trong `a / b`, việc `a` và `b` là `Integer` **không** khiến phép chia tự trở thành chia số thực: hai bên unbox thành `int` nên `8 / 3 == 2`. Muốn có phần thập phân, ít nhất một toán hạng phải được chuyển sang kiểu số thực thích hợp:

```java
Integer count = Integer.valueOf(3);
Integer total = Integer.valueOf(8);

double averageWrong = total / count;   // 2.0 sau chia int.
double averageRight = total.doubleValue() / count; // ~2.6667.
```

Đừng nhầm với phép cộng chuỗi: `"Tổng: " + boxed` dùng **string concatenation**, có thể chuyển `null` thành chuỗi `"null"` mà không unbox. Ngược lại, `boxed + 1` là phép cộng số, sẽ unbox và có thể ném lỗi.

### 3.2. Integer promotion cho các wrapper nhỏ

Khi tham gia hầu hết phép số học, `Byte`, `Short`, `Character` được unbox rồi **nâng thành `int`**:

```java
Byte left = Byte.valueOf((byte) 3);
Short right = Short.valueOf((short) 4);
Character letter = Character.valueOf('A');

int total = left + right; // byte + short -> int: 7.
int nextCodeUnit = letter + 1; // char -> int: 66.

// Không hợp lệ: biểu thức left + right có kiểu int.
// Short wrong = left + right;
```

Không có chuỗi chuyển đổi ngầm định tùy ý “mở rộng nguyên thủy rồi boxing”. Chẳng hạn, `Integer` unbox thành `int` rồi có thể widen thành `long`, nhưng điều đó không đồng nghĩa phép gán trực tiếp vào `Long` được phép:

```java
Integer count = Integer.valueOf(7);
long primitive = count;   // Hợp lệ: Integer -> int -> long.

// Long boxedLong = count; // Không biên dịch.
Long boxedLong = Long.valueOf(count.longValue()); // Chủ động chuyển đổi.
```

### 3.3. `+=` và `++` trên wrapper

`Integer` là một lớp **immutable**: phép cộng không thay đổi đối tượng `Integer` cũ. Khi viết `count++` hoặc `count += 1`, Java tính toán trên giá trị số, sau đó gán kết quả cho biến kiểu `Integer` bằng boxing:

```java
Integer count = Integer.valueOf(4);
Integer before = count;

count++;   // Unbox, cộng 1, boxing và gán lại biến count.
count += 2; // Unbox, cộng 2, boxing và gán lại.

System.out.println(count);  // 7
System.out.println(before); // 4
```

Đặc biệt, `count++` với `count == null` sẽ ném `NullPointerException` tại bước đọc/unbox. Với `int` hoặc `Integer`, phép cộng số nguyên có thể **tràn số** theo quy tắc của Java; boxing không tự phát hiện overflow:

```java
Integer max = Integer.valueOf(Integer.MAX_VALUE);
max++;
System.out.println(max); // -2147483648: int overflow rồi boxing.
```

Khi nghiệp vụ cần phát hiện tràn số, dùng phép toán có kiểm tra như `Math.addExact` (bổ sung từ Java 8) và chọn kiểu phù hợp với phạm vi dữ liệu. Không xem autoboxing là giải pháp chống tràn số.

### 3.4. Trường hợp `null` trong phép tính

```java
Integer quantity = null;

// Các biểu thức sau hợp lệ về cú pháp nhưng ném NPE tại runtime:
// int total = quantity + 1;
// long size = quantity * 2L;
// quantity++;
// int value = -quantity;
```

Nếu `null` mang ý nghĩa “chưa có số liệu”, hãy xử lý nó trước khi thực hiện phép toán:

```java
Integer quantity = null;
int effectiveQuantity = (quantity == null) ? 0 : quantity.intValue();
int total = effectiveQuantity + 1;
System.out.println(total); // 1
```

Không mặc định biến mọi `null` thành `0`; chỉ làm vậy khi hợp đồng nghiệp vụ nói hai trạng thái tương đương.

## 4. So sánh: `<`, `>` khác `==` và `equals`

### 4.1. So sánh thứ tự bắt buộc xử lý giá trị số

Các toán tử quan hệ `<`, `<=`, `>`, `>=` với wrapper số yêu cầu chuyển đổi số thích hợp, thường gồm unboxing:

```java
Integer left = Integer.valueOf(10);
Long right = Long.valueOf(12L);

boolean smaller = left < right;     // 10 < 12: true.
boolean atLeastTen = right >= 10;  // true.
boolean unequalSize = left > 20;   // false.
```

Nếu toán hạng wrapper cần unbox mà là `null`, biểu thức sẽ ném `NullPointerException`:

```java
Integer age = null;
// if (age >= 18) { ... } // NPE khi unbox age.

if (age != null && age >= 18) {
    System.out.println("Đủ tuổi");
}
```

Vế trái `age != null` là phép so sánh tham chiếu với `null`, **không yêu cầu unbox**. Toán tử `&&` chỉ đánh giá vế phải nếu vế trái là `true`, nên đây là cách bảo vệ thích hợp.

### 4.2. `==` giữa hai wrapper: so sánh tham chiếu

Đây là một trong những nhầm lẫn phổ biến nhất. Khi **cả hai toán hạng đều có kiểu tham chiếu** như `Integer` hoặc `Boolean` tương thích, `==` kiểm tra chúng có trỏ tới **cùng một đối tượng** hay không, không tự chuyển thành phép so sánh số:

```java
Integer a = Integer.valueOf(200);
Integer b = Integer.valueOf(200);

boolean sameReference = (a == b); // So sánh tham chiếu.
boolean sameValue = a.equals(b);  // So sánh giá trị: true.
```

Không dùng kết quả cụ thể của `a == b` để kiểm tra giá trị, vì `Integer.valueOf` có thể tái sử dụng đối tượng thông qua cơ chế cache và việc tái sử dụng ở một số khoảng giá trị không nên trở thành hợp đồng của ứng dụng.

So sánh **wrapper với primitive** có ngữ nghĩa khác:

```java
Integer boxed = Integer.valueOf(200);

boolean a = (boxed == 200); // boxed -> int; true.
boolean b = (boxed != 199); // boxed -> int; true.
```

Trong `boxed == 200`, một bên có kiểu `int` nên Java thực hiện unboxing và phép so sánh giá trị số. Nếu `boxed == null`, câu lệnh `boxed == 200` sẽ gây `NullPointerException`; còn `boxed == null` tự nó là phép kiểm tra tham chiếu an toàn.

| Biểu thức | Kiểu toán hạng | Ngữ nghĩa chính |
| --- | --- | --- |
| `Integer a; Integer b; a == b` | Hai tham chiếu | So sánh **danh tính đối tượng**; không được dùng để so sánh giá trị. |
| `Integer a; a == 10` | Wrapper và `int` | Unboxing `a` rồi so sánh số; `a == null` gây NPE. |
| `Integer a; Long b; a < b` | Hai wrapper số khác kiểu | Unboxing + numeric promotion; có thể NPE. |
| `Integer a; Integer b; a.equals(b)` | Lời gọi phương thức trên tham chiếu | So sánh nội dung; `a` phải khác `null`. |
| `Integer a; Integer b; java.util.Objects.equals(a, b)` | API thêm ở Java 7 | So sánh null-safe, không cần unboxing. |

**`equals` cũng cần dùng đúng:** `Integer.valueOf(1).equals(Long.valueOf(1L))` trả về `false` do khác loại wrapper, dù hai giá trị có cùng ý nghĩa toán học. Nếu muốn so sánh số giữa các kiểu số khác nhau, hãy định nghĩa rõ miền giá trị và phép chuyển đổi cần dùng; đừng tự ý ép mọi loại sang `double` khi cần độ chính xác lớn.

### 4.3. So sánh `null` đúng cách

```java
Integer score = null;

boolean missing = score == null; // true, không unbox.
boolean present = score != null; // false, không unbox.

// boolean zero = score == 0; // NPE: unbox.

boolean zeroOrMissing = (score == null || score.intValue() == 0);
System.out.println(zeroOrMissing); // true
```

Biểu thức kiểm tra `null` nên đứng **trước** phép tính hoặc so sánh đòi unboxing. Toán tử `||` chỉ chạy vế phải khi vế trái là `false`, vì thế `score == null || score == 0` là an toàn.

## 5. `Boolean` trong điều kiện `if`, `while` và toán tử logic

`Boolean` chứa đối tượng có giá trị `Boolean.TRUE`, `Boolean.FALSE` hoặc tham chiếu `null`; còn kiểu `boolean` chỉ có hai giá trị `true` và `false`.

### 5.1. Điều kiện yêu cầu `boolean`

```java
Boolean allowed = Boolean.TRUE;

if (allowed) { // Boolean -> boolean.
    System.out.println("Được phép");
}

Boolean ready = null;
// if (ready) { } // NPE trước khi vào thân if.
```

Tương tự, `while (ready)`, điều kiện của vòng `for`, toán tử phủ định `!ready` và các biểu thức logic yêu cầu giá trị `boolean` có thể kích hoạt unboxing. Nếu wrapper bị `null`, lỗi có thể xảy ra ngay khi đánh giá điều kiện.

### 5.2. Chọn ngữ nghĩa cho `null` trước khi kiểm tra

**Nếu `null` được coi là “không bật”** theo hợp đồng, cách rõ ràng và an toàn:

```java
Boolean enabled = null;

if (Boolean.TRUE.equals(enabled)) {
    System.out.println("Bật");
} else {
    System.out.println("Chưa bật hoặc không xác định");
}
```

`Boolean.TRUE.equals(enabled)` gọi phương thức trên một đối tượng chắc chắn không `null` và trả về `false` khi đối số là `null`. Nó không cố unbox đối số. Nhưng nếu `null` mang nghĩa “chưa biết” khác `false`, hãy giữ một nhánh xử lý riêng:

```java
Boolean enabled = null;

if (enabled == null) {
    System.out.println("Chưa có trạng thái");
} else if (enabled.booleanValue()) {
    System.out.println("Bật");
} else {
    System.out.println("Tắt");
}
```

Ví dụ trên phù hợp với Java 5. Không nên thay `null` thành `false` một cách tự động nếu nghiệp vụ cần phân biệt **ba trạng thái**.

### 5.3. Short-circuit và thứ tự đánh giá

`&&` và `||` có **short-circuit evaluation**: có thể không đánh giá vế phải.

```java
Boolean active = null;

boolean safeAnd = active != null && active; // false, không unbox null.
boolean safeOr = active == null || active;  // true, không unbox null.

// Không an toàn: unbox ở vế trái TRƯỚC khi kiểm tra null.
// boolean wrong = active && active != null;
```

Thứ tự toán hạng quyết định độ an toàn. Vế trái của `&&`/`||` được đánh giá trước; để bảo vệ phép unboxing ở vế phải, **kiểm tra `null` phải xuất hiện trước**.

Các toán tử `&` và `|` khi áp dụng cho `boolean`/`Boolean` **đánh giá cả hai vế**. Vì vậy, cách kiểm tra tưởng tương đương sau không an toàn:

```java
Boolean active = null;

// NPE vì & buộc đánh giá vế phải:
// boolean wrongAnd = active != null & active;

// NPE vì | buộc đánh giá vế phải:
// boolean wrongOr = active == null | active;
```

Toán tử `^` trên giá trị boolean cũng cần cả hai toán hạng. Khi chỉ muốn xây điều kiện kiểm tra `null`, thường dùng `&&` hoặc `||` thay cho `&`/`|`.

### 5.4. `Boolean == Boolean` so với `Boolean == boolean`

```java
Boolean status = null;

boolean absent = (status == null);      // true: kiểm tra tham chiếu.
boolean truth = Boolean.TRUE.equals(status); // false: null-safe.

// boolean wrong = (status == true);    // NPE: unboxing.

Boolean a = Boolean.TRUE;
Boolean b = Boolean.TRUE;
boolean sameReference = (a == b); // So sánh tham chiếu.
boolean sameValue = a.equals(b);  // true.
```

`Boolean.TRUE`/`Boolean.FALSE` là các hằng được tái sử dụng nên `==` đôi khi có vẻ “đúng” trong ví dụ đơn giản. Dù vậy, **ý nghĩa ngôn ngữ của `==` giữa hai tham chiếu là danh tính**, và cách diễn đạt đáng tin cậy cho nghiệp vụ là `equals` hoặc kiểm tra giá trị đã xử lý `null`.

## 6. Toán tử ba ngôi `?:` và unboxing khó nhận biết

Toán tử điều kiện có dạng:

```java
condition ? valueWhenTrue : valueWhenFalse
```

Chỉ **một trong hai nhánh kết quả** được đánh giá sau điều kiện, nhưng **kiểu của toàn bộ biểu thức** được xác định từ cả hai nhánh. Một nhánh là primitive, nhánh còn lại là wrapper tương ứng có thể khiến giá trị wrapper được **unbox**.

```java
Integer nullable = null;
boolean chooseFirst = false;

// Nhánh thứ nhất kiểu int, nhánh thứ hai Integer.
// Biểu thức có kiểu int; nhánh nullable phải unbox khi được chọn.
// int result = chooseFirst ? 5 : nullable; // NPE khi chooseFirst == false.

int safe = chooseFirst ? nullable : 5; // 5, không đánh giá nhánh null.
```

Ở ví dụ `safe`, biểu thức vẫn có kiểu `int`, nhưng **nhánh được chọn là `5`**, nên không xảy ra unboxing `nullable`. Điều này minh họa sự khác nhau giữa **xác định kiểu ở compile time** và **đánh giá nhánh ở runtime**.

Một lỗi dễ bị bỏ sót xuất hiện khi kiểu đích là wrapper:

```java
Integer maybe = null;
boolean selected = true;

// Vẫn NPE: nhánh đầu int, nhánh sau Integer -> kiểu kết quả int;
// sau khi tính int, kết quả mới được boxing để gán vào Integer.
// Integer result = selected ? maybe : 0;

// Nếu hai nhánh đều có kiểu tham chiếu Integer (hoặc null phù hợp),
// biểu thức có thể trả về null mà không cần unbox.
Integer nullableResult = selected ? maybe : Integer.valueOf(0);
System.out.println(nullableResult); // null.
```

**Chú ý:** Những quy tắc suy luận kiểu của `?:` khá chi tiết, còn tùy cặp kiểu của hai nhánh (numeric, boolean, reference). Không suy ra rằng mọi biểu thức ba ngôi có wrapper đều unbox, hoặc rằng kiểu biến nhận kết quả luôn quyết định được kiểu trung gian. Cách an toàn là:

1. Kiểm tra kiểu của **điều kiện**: `Boolean` có thể unbox và ném NPE trước khi xét hai nhánh.
2. Kiểm tra kiểu của **cả hai nhánh**: primitive và wrapper có thể làm thay đổi kiểu kết quả.
3. Xác định nhánh nào **thực sự được đánh giá**; unboxing của nhánh đó có thể ném NPE.
4. Khi biểu thức khó đọc, tách thành `if/else` với biến trung gian có kiểu rõ ràng để thể hiện cách xử lý `null`.

Ví dụ không nhập nhằng khi `null` là “không có điểm”:

```java
Integer score = null;
int effectiveScore;

if (score == null) {
    effectiveScore = 0; // Quy tắc nghiệp vụ: thiếu điểm => 0.
} else {
    effectiveScore = score.intValue();
}
```

Trong mã Java hiện đại, nên ưu tiên sự rõ ràng này hơn một biểu thức ba ngôi dài và khó đoán ngữ nghĩa unboxing.

## 7. Một số ngữ cảnh khác thường kéo theo unboxing

### 7.1. Tham số phương thức kiểu primitive

```java
public static int doubleValue(int input) {
    return input * 2;
}

Integer boxed = Integer.valueOf(7);
int result = doubleValue(boxed); // Unbox boxed thành int trước khi gọi.
```

Lời gọi với `boxed == null` gây NPE trước khi vào thân `doubleValue`. Java không tự biết một wrapper `null` tương đương số nào.

### 7.2. Unboxing trong vòng lặp enhanced for

```java
import java.util.Arrays;
import java.util.List;

List<Integer> quantities = Arrays.asList(1, 2, 3);

int sum = 0;
for (int quantity : quantities) { // Unboxing mỗi Integer.
    sum += quantity;
}
System.out.println(sum); // 6.
```

Nếu một phần tử `Integer` trong list là `null`, vòng lặp `for (int quantity : quantities)` ném NPE ngay lúc gán phần tử vào biến primitive. Cách xử lý giá trị thiếu phải dùng biến `Integer` và kiểm tra trước khi truy cập như số.

### 7.3. Giá trị lấy từ `Map<K, Integer>`

`Map.get(key)` trả về `Integer`, có thể là `null` khi không có ánh xạ hoặc khi ánh xạ lưu giá trị `null`. Phép tính trên kết quả có thể ném NPE:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> stock = new HashMap<String, Integer>();
stock.put("book", Integer.valueOf(4));

// int pens = stock.get("pen") + 1; // NPE khi get trả null.

Integer current = stock.get("pen");
int amount = current != null ? current.intValue() : 0;
stock.put("pen", Integer.valueOf(amount + 1));
```

Phần kiểm tra `null` thể hiện một **quyết định nghiệp vụ**: ở đây xem chưa có `"pen"` là số lượng `0`. Nếu phải phân biệt “không có key” với “key có giá trị null”, cần thêm `containsKey` hoặc thiết kế dữ liệu không cho phép trường hợp mơ hồ.

Trên **Java 8+**, `Map.getOrDefault` và `Map.merge` giúp diễn đạt một số thao tác ngắn gọn hơn; chúng không thay đổi bản chất wrapper và unboxing. Đặc biệt, `getOrDefault(key, 0)` không thay `null` đã được lưu tường minh dưới key bằng `0`, nên vẫn phải xét hợp đồng dữ liệu.

### 7.4. Phép `switch` và so sánh điều kiện liên quan wrapper

`switch` dạng statement có thể dùng một số wrapper số tương ứng với các kiểu integral được hỗ trợ, chẳng hạn `Integer`, nhờ unboxing:

```java
Integer code = Integer.valueOf(2);

switch (code) { // Code là Integer; chuyển thành int để chọn nhánh.
    case 1:
        System.out.println("Mới");
        break;
    case 2:
        System.out.println("Đang xử lý");
        break;
    default:
        System.out.println("Khác");
}
```

Nếu `code == null`, việc chọn nhánh không thể diễn ra vì cần unboxing (có thể ném NPE). **`Boolean` không phải kiểu selector hợp lệ của `switch` truyền thống**, nên `if` với kiểm tra `null` hoặc `Boolean.TRUE.equals(...)` thường phù hợp hơn. Các switch expressions và pattern matching được đưa vào ở những phiên bản sau Java 5; không cần chúng để hiểu nguyên tắc ở đây.

## 8. So sánh ba kỹ thuật kiểm tra wrapper an toàn

| Mục tiêu | Cách viết | Hành vi khi wrapper là `null` |
| --- | --- | --- |
| Chỉ kiểm tra wrapper có tồn tại | `value != null` | Trả `false`, không unbox |
| Số khác `null` và lớn hơn 0 | `value != null && value > 0` | Trả `false`, không unbox |
| Số bị thiếu được xem là 0 | `value == null ? 0 : value.intValue()` | Kết quả `0` |
| Boolean bị thiếu được xem là false | `Boolean.TRUE.equals(flag)` | Trả `false` |
| Boolean có ba trạng thái | `if (flag == null) ... else if (flag) ...` | Xử lý nhánh chưa biết |
| So sánh hai wrapper số cùng loại, có thể null | `java.util.Objects.equals(a, b)` | So sánh null-safe, từ Java 7 |
| So sánh hai giá trị wrapper chắc chắn không null | `a.equals(b)` | So sánh giá trị theo hợp đồng wrapper |
| Chuyển sang primitive có kiểm soát | `value.intValue()` sau kiểm tra `null` | NPE nếu quên kiểm tra |

Nếu dùng Java 5 mà không có `Objects.equals` (API này bổ sung ở Java 7), có thể viết:

```java
public static boolean same(Integer a, Integer b) {
    return a == null ? b == null : a.equals(b);
}
```

Ở đây `a == null` và `b == null` đều là kiểm tra tham chiếu; phương thức `equals` chỉ được gọi khi `a` không `null`. Mã không cần so sánh bằng `==` giữa hai wrapper có giá trị.

## 9. Hiệu năng và thiết kế dữ liệu

Boxing/unboxing giúp code ngắn và tăng khả năng làm việc với Collections, nhưng có các hệ quả đáng quan tâm:

- **Chi phí đối tượng:** `List<Integer>` lưu tham chiếu đến wrapper, trong khi `int[]` lưu giá trị nguyên thủy; boxing có thể phát sinh thêm đối tượng hoặc bộ nhớ tùy tối ưu hóa và cơ chế cache.
- **Chi phí chuyển đổi:** Vòng lặp tính toán với nhiều `Integer` có thể thực hiện unboxing thường xuyên. Trình biên dịch/JIT có thể tối ưu một số trường hợp, nhưng không nên coi mọi chuyển đổi đều “miễn phí”.
- **Rủi ro `null`:** `Integer`/`Boolean` có thể là `null`, nên unboxing ngầm tạo thêm đường dẫn gây NPE.
- **Sự rõ ràng của API:** Nếu một giá trị **không bao giờ vắng mặt** theo nghiệp vụ, một trường/biến primitive như `int` hoặc `boolean` thường truyền đạt hợp đồng tốt hơn wrapper. Nếu có trạng thái thiếu, cần mô hình hóa nó tường minh.
- **Tính nguyên tử trong concurrency:** `Integer count` với `count++` không trở thành phép tăng nguyên tử. Dùng `AtomicInteger`, lock hoặc cơ chế đồng bộ phù hợp khi có truy cập đồng thời.

Ví dụ đơn giản cho việc tránh wrapper trong đường tính toán số lượng lớn:

```java
int[] data = {3, 4, 5};
long total = 0L;

for (int x : data) {
    total += x; // Không cần boxing.
}
System.out.println(total); // 12.
```

Điều này không có nghĩa mọi `List<Integer>` đều là thiết kế kém: collections generic còn cung cấp nhiều API tiện dụng, và lựa chọn cấu trúc dữ liệu phụ thuộc bài toán. Chỉ tối ưu khi có nhu cầu và dữ liệu đo lường phù hợp.

## 10. Những lỗi dễ gặp và cách sửa

| Cách viết / tình huống | Vấn đề | Cách xử lý |
| --- | --- | --- |
| `Integer x = null; int y = x + 1;` | NPE lúc unboxing | Kiểm tra `x` trước phép tính. |
| `Integer a, b; a == b` để so sánh số | So sánh tham chiếu | Dùng `equals` null-safe hoặc unbox khi đã bảo đảm khác null. |
| `Integer x = null; x == 0` | So với primitive gây unboxing và NPE | `x != null && x == 0`. |
| `Boolean flag = null; if (flag)` | Điều kiện unbox `null` | Xử lý `null` hoặc `Boolean.TRUE.equals(flag)`. |
| `flag != null & flag` | `&` luôn đánh giá vế phải | Dùng `&&` với kiểm tra null phía trước. |
| `Integer x = null; x++` | Unbox giá trị cũ để tăng | Xử lý giá trị thiếu trước khi tăng. |
| `int avg = IntegerA / IntegerB` | Chia `int` sau unboxing, mất phần thập phân | Chuyển đổi kiểu số phù hợp trước khi chia. |
| `Long x = integerWrapper` | Không có chuyển đổi tự động qua int → long → Long | Chuyển sang `long` rồi boxing tường minh. |
| `condition ? IntegerNullable : 0` | Có thể unbox nhánh wrapper vì nhánh còn lại là `int` | Xác định kiểu kết quả, bảo vệ `null` hoặc tách `if/else`. |
| `stock.get(key) + 1` | `Map.get` có thể trả `null` | Quy định mặc định hoặc xử lý key vắng mặt. |
| `Integer count; count++` giữa nhiều thread | Không atomic; còn có thể NPE | Dùng primitive với đồng bộ hoặc `AtomicInteger` theo yêu cầu. |

## 11. Bài tập và lời giải

### Bài 1 — Phân biệt `==` và `<`

Cho:

```java
Integer a = Integer.valueOf(200);
Integer b = Integer.valueOf(200);
```

Hãy xác định:

| Biểu thức | Kết luận |
| --- | --- |
| `a == b` | So sánh **tham chiếu**; không thể coi là phép so sánh giá trị chắc chắn. |
| `a.equals(b)` | `true`, vì cùng kiểu wrapper và cùng giá trị. |
| `a == 200` | `true`, vì `a` được unbox sang `int`. |
| `a < 201` | `true`, vì so sánh giá trị số sau unboxing. |
| `a == null` | `false`, là kiểm tra tham chiếu an toàn. |

### Bài 2 — Đọc thứ tự đánh giá điều kiện

```java
Boolean ok = null;

boolean a = ok != null && ok;
boolean b = ok == null || ok;
// boolean c = ok != null & ok;
```

**Đáp án:** `a == false`; `b == true`; cả hai không unbox `null` nhờ short-circuit. Nếu bỏ comment ở `c`, chương trình ném NPE do `&` đánh giá vế phải.

### Bài 3 — Nhận diện chia nguyên

```java
Integer a = Integer.valueOf(5);
Integer b = Integer.valueOf(2);

double x = a / b;
double y = a.doubleValue() / b;
```

**Đáp án:** `x == 2.0` vì `a / b` tính trên hai `int`; `y == 2.5` vì `a.doubleValue()` làm phép chia dùng `double`. Với dữ liệu có thể `null`, cần kiểm tra cả `a`, `b`; đồng thời xử lý trường hợp chia cho `0` theo yêu cầu ứng dụng.

### Bài 4 — Xử lý điều kiện ba ngôi

```java
Integer score = null;
boolean useScore = true;

// A: có thể NPE khi useScore == true.
// Integer answerA = useScore ? score : 0;

// B: có thể nhận null mà không unbox.
Integer answerB = useScore ? score : Integer.valueOf(0);
```

**Đáp án:** A có hai nhánh kiểu `Integer` và `int`, nên kết quả của numeric conditional được xác định theo kiểu `int`; khi nhánh `score` được chọn, Java unbox `null` và ném NPE trước khi gán. B có hai nhánh cùng kiểu `Integer`, nên khi nhánh `score` được chọn, kết quả là tham chiếu `null` mà không unbox.

### Bài 5 — Tính tổng từ `List<Integer>` có thể chứa `null`

Yêu cầu: tính tổng, bỏ qua phần tử `null` mà không phát sinh NPE.

```java
import java.util.Arrays;
import java.util.List;

public final class NullableSum {
    public static int sumIgnoringNulls(List<Integer> items) {
        int sum = 0;
        for (Integer item : items) {
            if (item != null) {
                sum += item.intValue();
            }
        }
        return sum;
    }

    public static void main(String[] args) {
        System.out.println(sumIgnoringNulls(
                Arrays.asList(1, null, 3))); // 4
    }
}
```

Trong vòng lặp, biến `item` giữ kiểu `Integer` để có thể kiểm tra `null`. Sau kiểm tra, `intValue()` làm bước chuyển đổi rõ ràng. Bài toán mẫu có thể vẫn bị `int` overflow nếu tổng quá lớn; khi điều đó quan trọng, cần chọn kiểu hoặc phép tính phù hợp.

### Bài 6 — Thiết kế điều kiện ba trạng thái

Giả sử `Boolean verified` có ba ý nghĩa: `TRUE` là đã duyệt, `FALSE` là từ chối, `null` là chưa có kết quả. Hãy in đúng thông báo:

```java
public static String statusText(Boolean verified) {
    if (verified == null) {
        return "Chưa có kết quả";
    }
    if (verified.booleanValue()) {
        return "Đã duyệt";
    }
    return "Từ chối";
}
```

Đây là cách an toàn trong Java 5 và vẫn dễ hiểu ở Java hiện đại. `Boolean.TRUE.equals(verified)` cũng tránh NPE nhưng **gộp hai trạng thái `false` và `null`** thành cùng một kết quả `false`; chọn cách nào tùy nghĩa nghiệp vụ.

### Câu hỏi tự kiểm tra

1. **`Integer` có thể dùng trực tiếp trong phép cộng không?** Có; toán tử thường kích hoạt unboxing trước khi cộng.
2. **`Integer a == Integer b` có luôn so sánh giá trị không?** Không; nếu cả hai là kiểu tham chiếu, `==` xét danh tính đối tượng.
3. **`Integer a == 5` khác gì?** Một vế là `int`, nên `a` được unbox và so sánh số.
4. **`Boolean flag = null; if (flag)` có hoạt động như `false` không?** Không; ném `NullPointerException`.
5. **`flag != null && flag` bảo vệ được việc unbox không?** Có, nhờ short-circuit.
6. **`flag != null & flag` có tương đương không?** Không; `&` đánh giá cả hai vế.
7. **`Integer a / Integer b` có trả về `double` không?** Không; sau unboxing hai `int`, phép chia là chia nguyên.
8. **`Integer x = null; Integer y = true ? x : 0;` có thể NPE không?** Có, vì một nhánh `Integer` và một nhánh `int` làm kết quả có kiểu nguyên thủy và nhánh `x` được chọn.
9. **`List<Integer>` có bảo đảm mọi phần tử đều khác `null` không?** Không.
10. **Có thể thay mọi wrapper bằng primitive không?** Không, generic collections yêu cầu kiểu tham chiếu và một số nghiệp vụ cần thể hiện trạng thái thiếu.

## 12. Cách áp dụng trên Java hiện đại

Nên coi **unboxing là thao tác có khả năng thất bại** nếu nguồn wrapper chưa được bảo đảm khác `null`. Khi code review, tìm những vị trí wrapper tham gia phép tính hoặc điều kiện — kể cả `++`, `+=`, so sánh với literal, `if (flag)`, và các nhánh `?:` trộn primitive với wrapper. Kiểm tra hợp đồng dữ liệu trước; sau đó mới chọn cách xử lý `null` như báo lỗi rõ ràng, trả về trạng thái riêng hoặc sử dụng mặc định hợp lệ.

**Những kiến thức Java 5 vẫn áp dụng nguyên vẹn:** boxing/unboxing, numeric promotion, phân biệt wrapper reference với giá trị primitive, short-circuit của `&&`/`||`, và quy tắc đánh giá biểu thức có `null`. Các API hiện đại như `Objects.equals` (Java 7), `Map.getOrDefault` (Java 8), `Optional` (Java 8) hay `Math.addExact` (Java 8) có thể hỗ trợ những bài toán tương ứng, nhưng **không tự thay đổi ngữ nghĩa của toán tử Java**.

Một mẫu kiểm tra đơn giản:

```java
Integer limit = config.get("maxItems"); // Có thể null.
if (limit == null) {
    throw new IllegalArgumentException("Thiếu cấu hình maxItems");
}
if (limit.intValue() < 0) {
    throw new IllegalArgumentException("maxItems phải >= 0");
}
int maxItems = limit.intValue();
```

Giả định `config` là một `Map<String, Integer>` đã được khởi tạo và `config.get` trả về dữ liệu cấu hình. Mẫu này tách **kiểm tra tính hiện diện**, **kiểm tra miền hợp lệ** và **chuyển sang primitive** thành các bước rõ nghĩa; thích hợp với code cần độ tin cậy hơn việc dựa vào unboxing ngầm trong một biểu thức dài.

## Tài liệu tham khảo

1. [Oracle Java Tutorials — Autoboxing and Unboxing](https://docs.oracle.com/javase/tutorial/java/data/autoboxing.html): các ngữ cảnh boxing/unboxing và ví dụ `NullPointerException`.
2. [Java Language Specification — Mục 5.1.7: Boxing Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.7) và [Mục 5.1.8: Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.1.8): cơ chế chuyển đổi và trường hợp unbox `null`.
3. [Java Language Specification — Mục 5.2: Assignment Contexts](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.2): các chuỗi chuyển đổi được phép khi gán.
4. [Java Language Specification — Mục 5.6: Numeric Contexts](https://docs.oracle.com/javase/specs/jls/se21/html/jls-5.html#jls-5.6): unboxing và binary numeric promotion.
5. [Java Language Specification — Mục 15.21: Equality Operators](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.21): phân biệt so sánh số và so sánh tham chiếu bằng `==`.
6. [Java Language Specification — Mục 15.23: Conditional-And Operator](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.23), [Mục 15.24: Conditional-Or Operator](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.24) và [Mục 15.25: Conditional Operator](https://docs.oracle.com/javase/specs/jls/se21/html/jls-15.html#jls-15.25): short-circuit và toán tử ba ngôi.
7. [Javadoc — Boolean](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Boolean.html), [Integer](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Integer.html) và [Map](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/Map.html): API wrapper, `get` và các phương thức bổ sung về sau.
