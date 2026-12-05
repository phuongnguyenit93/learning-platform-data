# Phối hợp boxing, unboxing và mở rộng kiểu nguyên thủy

## 1. Vì sao cần hiểu thứ tự chuyển đổi?

Java 5 đưa vào **autoboxing** và **auto-unboxing**, cho phép trình biên dịch tự chuyển giữa kiểu nguyên thủy (`int`, `long`, `double`...) và lớp bao tương ứng (`Integer`, `Long`, `Double`...). Khi kết hợp với **mở rộng kiểu nguyên thủy** (*widening primitive conversion*), các dòng mã trông gần giống nhau có thể biên dịch khác nhau, chọn phương thức overload khác nhau hoặc phát sinh lỗi lúc chạy.

Kiến thức này vẫn thiết thực khi làm việc với generic collections, API nhận `Number`, các biểu thức số, phép so sánh, dữ liệu nullable và tối ưu hiệu năng trong Java hiện đại.

Sau bài học, bạn cần:

- Xác định được kiểu thực sự của một biểu thức sau boxing, unboxing và widening.
- Phân biệt chuỗi chuyển đổi **được phép** với chuỗi **không được phép** ở phép gán và lời gọi phương thức.
- Giải thích được ảnh hưởng đến overload, phép toán số, tràn số và `NullPointerException`.
- Chọn kiểu nguyên thủy hoặc wrapper phù hợp với hợp đồng dữ liệu và hiệu năng.

## 2. Ba phép chuyển đổi nền tảng

### 2.1. Boxing và unboxing

**Boxing** chuyển giá trị nguyên thủy thành tham chiếu đến wrapper tương ứng; **unboxing** lấy giá trị nguyên thủy từ wrapper đó.

| Kiểu nguyên thủy | Wrapper | Ví dụ |
| --- | --- | --- |
| `boolean` | `Boolean` | `Boolean ready = true;` |
| `byte` | `Byte` | `Byte level = (byte) 2;` |
| `short` | `Short` | `Short level = (short) 2;` |
| `char` | `Character` | `Character letter = 'A';` |
| `int` | `Integer` | `Integer count = 12;` |
| `long` | `Long` | `Long id = 12L;` |
| `float` | `Float` | `Float ratio = 1.5f;` |
| `double` | `Double` | `Double amount = 1.5;` |

```java
int primitive = 42;
Integer boxed = primitive;  // boxing: int -> Integer
int restored = boxed;       // unboxing: Integer -> int

// Về mặt giá trị, tương đương với:
Integer explicitBox = Integer.valueOf(primitive);
int explicitUnbox = explicitBox.intValue();
```

Wrapper là đối tượng **bất biến** (*immutable*) và có thể chứa tham chiếu `null`. Trái lại, biến nguyên thủy không thể nhận `null`. Auto-unboxing một wrapper đang là `null` sẽ ném `NullPointerException`.

### 2.2. Mở rộng kiểu nguyên thủy

Widening cho phép chuyển sang kiểu nguyên thủy có miền biểu diễn rộng hơn theo các nhánh hợp lệ:

```text
byte -> short -> int -> long -> float -> double
char --------> int -> long -> float -> double
```

Sơ đồ thể hiện các đường đi chính; một kiểu có thể mở rộng trực tiếp đến nhiều kiểu nằm về phía sau trên nhánh của nó. Chẳng hạn `byte -> long` và `char -> double` đều hợp lệ. `boolean` không tham gia chuyển đổi số; `byte` và `char` không tự động chuyển đổi qua lại.

```java
byte small = 7;
long widened = small; // byte -> long
double decimal = widened; // long -> double
```

**Mở rộng kiểu không đồng nghĩa luôn giữ nguyên độ chính xác.** `int -> float` và `long -> double` có thể làm tròn, dù không gây tràn theo nghĩa chuyển sang giá trị ngoài miền của kiểu đích.

```java
long original = 9007199254740993L; // 2^53 + 1
double rounded = original;         // làm tròn thành 9007199254740992
boolean lostPrecision = (long) rounded != original; // true
```

### 2.3. Không phải chuỗi chuyển đổi nào cũng được Java tự ghép

Điều dễ nhầm nhất là Java **cho phép unboxing rồi widening primitive**, nhưng **không tự thực hiện widening primitive rồi boxing** khi gán hoặc truyền đối số:

```text
Integer -> int -> long           HỢP LỆ: unboxing, sau đó widening primitive
int -> Integer -> Number         HỢP LỆ: boxing, sau đó widening reference
int -> long -> Long              KHÔNG tự động: widening primitive rồi boxing
Integer -> int -> long -> Long   KHÔNG tự động: unboxing, widening, rồi boxing
```

`Number` là lớp cha của các wrapper số như `Integer`, `Long`, `Double`; chuyển `Integer -> Number` là **mở rộng tham chiếu** (*widening reference*), khác với `int -> long`.

## 3. Quy tắc phối hợp trong phép gán

Xét các ví dụ độc lập:

```java
byte raw = 7;
Byte boxedByte = raw;       // byte -> Byte: boxing
long a = boxedByte;        // Byte -> byte -> long: unboxing + widening
Number b = raw;            // byte -> Byte -> Number: boxing + widening reference
Object c = 7;              // int -> Integer -> Object: boxing + widening reference

Integer boxedInt = 7;
long d = boxedInt;         // Integer -> int -> long

Long correct1 = 7L;        // long -> Long
Long correct2 = (long) raw;// byte -> long tường minh, sau đó boxing
```

Các phép gán sau **không biên dịch**, dù giá trị số có vẻ vừa với kiểu đích:

```java
// Long wrong1 = 7;        // int -> long -> Long không được ghép ngầm
// Integer wrong2 = raw;   // byte -> int -> Integer không được ghép ngầm
// Long wrong3 = boxedInt; // Integer -> int -> long -> Long không được ghép ngầm
```

Khi thật sự cần `Long` từ `Integer`, chuyển rõ ràng qua kiểu `long`:

```java
Integer source = 7;
Long target = (long) source; // unboxing -> widening; kết quả long được boxing
```

Phép ép `(long) source` vẫn có thể ném `NullPointerException` nếu `source == null`.

### Trường hợp đặc biệt: hằng số nguyên trong phép gán

Phép gán cho `Byte`, `Short` và `Character` có ngoại lệ: một **biểu thức hằng số tại thời điểm biên dịch** kiểu `byte`, `short`, `char` hoặc `int` có thể được thu hẹp về kiểu nguyên thủy đích nếu giá trị biểu diễn được, rồi được boxing.

```java
Byte smallest = 127;     // int constant -> byte -> Byte: hợp lệ
Short code = 1000;       // int constant -> short -> Short: hợp lệ
Character letter = 65;   // int constant -> char -> Character: 'A'

// Byte outside = 128;  // lỗi: ngoài miền byte (-128..127)

int variable = 1;
// Byte fromVariable = variable; // lỗi: biến int không phải hằng số biên dịch
```

**Ngoại lệ này dành cho phép gán**, không áp dụng để tự thu hẹp literal khi gọi phương thức:

```java
static void receive(Byte value) {
    System.out.println(value);
}

// receive(1);            // lỗi biên dịch: int không tự thu hẹp rồi boxing sang Byte
receive((byte) 1);        // hợp lệ: byte -> Byte
```

## 4. Biểu thức số: unboxing, promotion, phép toán, rồi mới gán

Trong các phép toán số như `+`, `-`, `*`, `/` và so sánh số, wrapper thích hợp được unbox; sau đó Java áp dụng **binary numeric promotion** để xác định kiểu toán hạng và kiểu kết quả. Kết quả phép toán có thể tiếp tục được widening hoặc boxing tùy nơi gán.

```java
Integer left = 10;
Long right = 20L;

long total = left + right;
// left -> int; right -> long; int được nâng lên long; kết quả là long (30)

Integer first = 2;
Integer second = 3;
Integer boxedSum = first + second;
// unbox hai Integer -> cộng int -> boxing kết quả int thành Integer
```

Với `byte`, `short` và `char`, phép toán số thông thường trước hết nâng toán hạng lên ít nhất `int`:

```java
Byte a = 1;
Byte b = 2;
int sum = a + b;          // kết quả là int
// Byte wrong = a + b;    // lỗi: kết quả int không tự thu hẹp về Byte
```

### Bẫy tràn số trước khi mở rộng

```java
Integer max = Integer.MAX_VALUE;
Integer one = 1;

long wrong = max + one;          // -2147483648: phép cộng int đã tràn
long correct = (long) max + one; // 2147483648: mở rộng trước khi cộng
```

Điểm quyết định là **kiểu của phép toán**, không phải kiểu biến nhận kết quả. Ở biểu thức `max + one`, hai `Integer` được unbox thành `int`, phép cộng xảy ra theo kiểu `int`, rồi kết quả đã tràn mới được mở rộng sang `long`. Ép toán hạng đầu sang `long` khiến phép cộng được thực hiện theo kiểu `long`.

## 5. Overload ưu tiên cách gọi không cần boxing

Java xét các phương thức overload theo nhiều giai đoạn. Trước hết, trình biên dịch tìm lời gọi áp dụng được bằng chuyển đổi kiểu không cần boxing/unboxing, bao gồm widening primitive. Chỉ khi giai đoạn này không tìm được phương thức phù hợp, Java mới xét thêm boxing/unboxing. Bởi vậy, widening primitive có thể được chọn trước boxing.

```java
public class OverloadExample {
    static String select(long value) {
        return "long";
    }

    static String select(Integer value) {
        return "Integer";
    }

    public static void main(String[] args) {
        System.out.println(select(5));                 // long
        System.out.println(select(Integer.valueOf(5))); // Integer
    }
}
```

- `select(5)`: đối số là `int`. `int -> long` áp dụng ngay ở giai đoạn đầu nên chọn `select(long)`, dù `int -> Integer` cũng có thể boxing ở giai đoạn sau.
- `select(Integer.valueOf(5))`: đối số đã là `Integer`, nên phương thức nhận `Integer` khớp trực tiếp.

Tương tự, một phương thức chỉ nhận `long` vẫn có thể nhận đối số `Integer` thông qua `Integer -> int -> long`; một phương thức chỉ nhận `Number` vẫn có thể nhận literal `5` thông qua `int -> Integer -> Number`. Đây là các chuyển đổi hợp lệ trong ngữ cảnh lời gọi phương thức.

Đừng dự đoán overload chỉ dựa trên việc phương thức nào có tên wrapper trông “gần” với đối số. Hãy xác định **kiểu biểu thức ban đầu** và **giai đoạn chuyển đổi được phép**. Khi thiết kế API mới, nên tránh overload chỉ khác nhau giữa primitive và wrapper nếu không thật sự cần.

## 6. Những rủi ro thời gian chạy và lỗi ngữ nghĩa

### 6.1. Unboxing `null`

```java
Integer possibleCount = null;
// int count = possibleCount; // biên dịch được, chạy sẽ ném NullPointerException
// long total = possibleCount; // cũng NPE: unbox trước rồi mới widening

int safeCount = possibleCount != null ? possibleCount : 0;
```

Biểu thức điều kiện `?:` cũng có thể tạo ngữ cảnh chuyển đổi số và unboxing:

```java
Integer cached = null;
boolean useDefault = false;

// long selected = useDefault ? 0L : cached;
// Với useDefault == false, nhánh cached được chọn rồi unbox -> NPE.
```

Mỗi nhánh chỉ được đánh giá khi được chọn, nhưng kiểu của cả biểu thức điều kiện vẫn tuân theo quy tắc kiểu của Java. Không nên xem `?:` là cách tự động chống `null`.

Khi đọc từ collection, cần kiểm tra khả năng thiếu khóa hoặc giá trị `null` trước khi unbox:

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Integer> counts = new HashMap<>();
Integer stored = counts.get("success"); // null nếu chưa có khóa
int safe = stored != null ? stored : 0;
counts.put("success", safe + 1);
```

`getOrDefault(key, 0)` tiện khi **khóa không tồn tại**, nhưng nếu map cho phép khóa ánh xạ đến `null` và khóa đó đang tồn tại, kết quả vẫn có thể là `null`; unboxing vẫn có thể ném NPE.

### 6.2. `==` giữa wrapper khác `==` với primitive

```java
Integer x = 1000;
Integer y = 1000;

boolean sameReference = x == y; // so sánh tham chiếu, không dùng để so giá trị
boolean sameValue = x.equals(y); // true: hai Integer có cùng giá trị
boolean numericCompare = x == 1000; // true: x được unbox thành int
```

Wrapper có thể được tái sử dụng qua cơ chế cache, vì vậy kết quả `x == y` không nên được dùng để kết luận giá trị số có bằng nhau. Với wrapper có khả năng `null`, `x == 1000` cũng có nguy cơ NPE. Khi so sánh giá trị, dùng `equals` sau khi kiểm tra `null` hoặc chuẩn hóa về primitive nếu đã bảo đảm không null.

`equals` của wrapper phân biệt **loại wrapper**:

```java
Integer intValue = 10;
Long longValue = 10L;
boolean equal = intValue.equals(longValue); // false: Integer khác Long
```

Hệ quả thực tế là `Map<Long, String>` lưu khóa `1L` sẽ không tìm thấy khóa đó bằng `map.get(1)`: số `1` được boxing thành `Integer`, khác `Long` theo `equals`.

## 7. Cách áp dụng trong Java hiện đại

| Tình huống | Lựa chọn phù hợp | Lý do |
| --- | --- | --- |
| Đếm, tính tổng, vòng lặp nhiều phép toán số | `int`, `long`, `double`... | Tránh nullable ngoài ý muốn và giảm chi phí wrapper trên đường xử lý nóng. |
| Trường dữ liệu có thể chưa được cung cấp | `Integer`, `Long`... nếu hợp đồng thực sự cần `null` | Phân biệt “chưa có” với giá trị `0`; kiểm tra trước khi unbox. |
| Generic collections như `List<Integer>`, `Map<String, Long>` | Wrapper tương ứng | Generics không nhận trực tiếp `int`, `long` làm type argument. |
| Xử lý luồng số lớn không cần `null` | Mảng primitive, `IntStream`, `LongStream`, `DoubleStream` | Các stream chuyên biệt (từ Java 8) giúp tránh nhiều thao tác boxing trong pipeline. |
| Giao tiếp giữa nhiều độ rộng số | Chuyển kiểu rõ ràng tại ranh giới | Dễ nhận ra mất độ chính xác, tràn số hoặc thay đổi kiểu wrapper. |

Ví dụ, khi tính tổng một tập số nguyên:

```java
import java.util.stream.IntStream;

int total = IntStream.of(2, 4, 6, 8).sum(); // xử lý primitive int
```

Khi API yêu cầu `List<Integer>`, boxing vẫn là một cơ chế đúng và hữu ích. Wrapper có chi phí quản lý tham chiếu và *có thể* tạo thêm đối tượng; JVM/JIT có khả năng tối ưu một số trường hợp, nên không mặc định rằng mỗi lần boxing đều cấp phát đối tượng mới. Chỉ tối ưu khi có nhu cầu thực tế và số liệu đo hiệu năng.

**Quy trình kiểm tra một biểu thức có nhiều chuyển đổi:**

1. Xác định kiểu khai báo của từng biến/literal (`5` là `int`, `5L` là `long`).
2. Xác định ngữ cảnh: phép gán, gọi phương thức hay phép toán số.
3. Với phép toán, kiểm tra unboxing và numeric promotion **trước** khi xét kiểu biến nhận kết quả.
4. Kiểm tra chuỗi chuyển đổi có được ngữ cảnh đó cho phép; không giả định `widening primitive -> boxing` là tự động.
5. Xét `null`, tràn số, mất độ chính xác và kiểu wrapper cuối cùng.

## 8. Tự kiểm tra

Dự đoán **biên dịch hay không** cho từng dòng độc lập, nếu biên dịch thì nêu kiểu chuyển đổi và kết quả. Đoạn mã sau có chủ ý chứa dòng sai để luyện nhận diện lỗi:

```java
Integer a = 4;
long p = a;                  // (1)
Long q = 4;                  // (2)
Long r = (long) a;           // (3)
Number s = 4;               // (4)
Byte t = 100;               // (5)

Integer high = Integer.MAX_VALUE;
long u = high + 1;          // (6)
long v = (long) high + 1;   // (7)
```

### Đáp án và giải thích

- **(1)** Hợp lệ: `Integer -> int -> long`; `p = 4`.
- **(2)** Không biên dịch: literal `4` là `int`; không tự ghép `int -> long -> Long`.
- **(3)** Hợp lệ: ép `a` thành `long` (unboxing + widening), rồi boxing thành `Long`; `r = 4L`.
- **(4)** Hợp lệ: `int -> Integer -> Number`; đối tượng thực tế là `Integer`.
- **(5)** Hợp lệ: hằng `int` có giá trị trong miền `byte`; thu hẹp rồi boxing thành `Byte`.
- **(6)** Hợp lệ nhưng tràn theo `int`; `u = -2147483648L`.
- **(7)** Hợp lệ và cộng theo `long`; `v = 2147483648L`.

## 9. Tài liệu đối chiếu

- [Java Language Specification — §5.1.2 Widening Primitive Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.2).
- [Java Language Specification — §5.1.7 Boxing Conversion và §5.1.8 Unboxing Conversion](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.1.7).
- [Java Language Specification — §5.2 Assignment Contexts và §5.3 Invocation Contexts](https://docs.oracle.com/javase/specs/jls/se25/html/jls-5.html#jls-5.2).
- [Java Language Specification — §15.12.2 Compile-Time Step 2: Determine Method Signature](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.12.2).
