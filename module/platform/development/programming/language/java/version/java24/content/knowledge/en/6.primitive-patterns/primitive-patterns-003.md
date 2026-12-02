# Kiểm tra chuyển đổi chính xác bằng `instanceof` trên giá trị nguyên thủy

## 1. Mục tiêu và bối cảnh Java 24

Trong Java, phép ép kiểu như `(byte) number` hoặc `(int) amount` có thể chuyển một giá trị nguyên thủy (*primitive*) sang kiểu khác mà **không báo lỗi ngay cả khi dữ liệu bị mất**. Chẳng hạn, `(byte) 1000` cho `-24`; `(int) 12.75` cho `12`. Những chuyển đổi này có thể khiến dữ liệu nhận từ API, file, hệ thống đo lường hoặc giao thức nhị phân bị sai âm thầm.

**Primitive Types in Patterns, `instanceof`, and `switch`** mở rộng `instanceof` để hỏi liệu **giá trị cụ thể** có thể được chuyển sang kiểu đích **một cách chính xác** hay không. Có hai cú pháp quan trọng:

```java
int quantity = 120;

boolean fits = quantity instanceof byte; // true: chỉ kiểm tra
if (quantity instanceof byte b) {         // true: kiểm tra và tạo biến byte b
    System.out.println(b);
}
```

Trong module `JAVA_VERSION_JAVA24`, tính năng này thuộc JEP 488, **Second Preview** của Java 24. Để kiến thức còn áp dụng tại thời điểm **29/11/2026**, phải phân biệt trạng thái theo bản JDK:

| Phiên bản Java | JEP | Trạng thái |
| --- | --- | --- |
| Java 23 | [JEP 455](https://openjdk.org/jeps/455) | Preview lần đầu. |
| **Java 24** | **[JEP 488](https://openjdk.org/jeps/488)** | **Second Preview**; đây là bối cảnh bài học. |
| Java 25 LTS | [JEP 507](https://openjdk.org/jeps/507) | Third Preview. **JDK 25 LTS không đồng nghĩa mọi tính năng trong đó đã final.** |
| Java 26 | [JEP 530](https://openjdk.org/jeps/530) | Fourth Preview; có cập nhật quy tắc *unconditional exactness* và ưu tiên pattern trong `switch`. |
| **Java 27** | **[JEP 532](https://openjdk.org/jeps/532)** | **Fifth Preview**; **chưa phải tính năng Java SE vĩnh viễn**. |

Các ví dụ dùng `instanceof` trên giá trị nguyên thủy trong bài cần bật `--enable-preview` trên **JDK 24 hoặc 27 đúng phiên bản**. Không sử dụng mặc định trong dự án đòi hỏi Java 21/25 LTS mà chính sách không chấp nhận preview. **Stream Gatherers** và **Class-File API** đã final từ JDK 24, nhưng điều đó **không** làm primitive `instanceof` trở thành final.

Sau bài học, người học có thể giải thích ý nghĩa *exact testing conversion*, dự đoán kết quả với số nguyên, số thực và giá trị đặc biệt, sử dụng type pattern an toàn, đồng thời viết phương án ổn định khi sản phẩm không cho phép preview.

## 2. Exact testing conversion khác phép ép kiểu thông thường thế nào?

### 2.1. Ép kiểu có thể làm mất thông tin

Các phép chuyển đổi primitive của Java chia thành:

- **Widening primitive conversion**, ví dụ `byte -> int`, `int -> long`, `int -> float`, `long -> double`. Phần lớn nới khoảng biểu diễn, nhưng **không phải mọi widening đều giữ chính xác từng giá trị**.
- **Narrowing primitive conversion**, ví dụ `int -> byte`, `double -> int`, `double -> float`. Những phép này có thể bỏ bit cao, làm tròn, thay đổi dấu, cắt phần thập phân, tràn hoặc giảm độ chính xác.

```java
int first = 1000;
byte truncated = (byte) first;  // -24, mất cả độ lớn lẫn dấu

double price = 42.75;
int truncatedPrice = (int) price; // 42, mất phần lẻ

int big = 16_777_217;
float approximate = (float) big; // 16_777_216.0f, mất 1 đơn vị
```

**Chuyển đổi có thể thực hiện** (*cast allowed*) và **chuyển đổi chính xác** (*exact conversion*) là hai yêu cầu khác nhau. `instanceof` mở rộng kiểm tra yêu cầu thứ hai: **đúng khi việc chuyển sang kiểu đích không làm mất thông tin về giá trị và không ném ngoại lệ trong kiểm tra chuyển đổi**.

### 2.2. `instanceof T` là một phép kiểm tra, không phải ép kiểu

```java
int current = 127;

if (current instanceof byte) {
    byte safe = (byte) current; // chỉ ép kiểu khi kiểm tra thành công
    System.out.println(safe);
}
```

Vế phải `byte` là **một kiểu**. Kết quả toàn biểu thức là `boolean`. Biến `current` vẫn có kiểu `int`; `instanceof` **không tự chuyển kiểu biến nguồn**.

Khi dùng **type pattern**, JDK đồng thời kiểm tra và tạo một biến có kiểu đích, giúp tránh lặp phép cast:

```java
int current = 127;

if (current instanceof byte safe) {
    System.out.println(safe); // safe có kiểu byte
}
```

Biến `safe` chỉ có thể được dùng trong phạm vi mà compiler biết pattern đã khớp. Khi kiểm tra thất bại, không có biến được gán. Cả hai cú pháp trên là **preview đối với primitive** trên Java 24/27; cú pháp truyền thống `object instanceof SomeClass` và reference type pattern đã là tính năng chuẩn từ trước.

### 2.3. Quy tắc đánh giá cốt lõi

```mermaid
flowchart TD
    A[Giá trị nguồn v kiểu S] --> B{S có testing conversion đến T?}
    B -->|Không| C[Lỗi khi biên dịch]
    B -->|Có| D{Chuyển đổi giá trị v có chính xác?}
    D -->|Có| E[instanceof T là true]
    D -->|Không| F[instanceof T là false]
    E --> G{Dùng instanceof T variable?}
    G -->|Có| H[Gán biến pattern kiểu T]
    G -->|Không| I[Chỉ nhận boolean]
```

Kiểm tra này có **phần tĩnh** (compiler xác định cặp kiểu có hỗ trợ testing conversion không) và **phần động** (khi cần, JVM xét *giá trị đang giữ*). Đừng suy từ phạm vi kiểu đơn thuần nếu có float/double hoặc chuyển đổi `char`.

## 3. Kiểm tra số nguyên: `int` sang `byte`, `short`, `char`

Các giới hạn quan trọng:

| Kiểu | Miền giá trị nguyên |
| --- | --- |
| `byte` | `-128` đến `127` |
| `short` | `-32_768` đến `32_767` |
| `char` | `0` đến `65_535` (đơn vị mã UTF-16, **không phải** toàn bộ code point Unicode) |
| `int` | `-2_147_483_648` đến `2_147_483_647` |
| `long` | `-9_223_372_036_854_775_808` đến `9_223_372_036_854_775_807` |

Ví dụ với `int`:

```java
int good = 127;
int tooLarge = 128;
int negative = -1;
int unicodeUnit = 65_535;

System.out.println(good instanceof byte);          // true
System.out.println(tooLarge instanceof byte);      // false
System.out.println(negative instanceof char);      // false
System.out.println(unicodeUnit instanceof char);   // true
System.out.println(65_536 instanceof char);        // false
```

Điểm cần nhớ: `short` và `char` đều 16 bit, nhưng **short có dấu, char không dấu**. `(char) (-1)` tạo giá trị `65535`, song `-1 instanceof char` là `false` vì phép chuyển đổi làm mất dấu/ý nghĩa số nguyên ban đầu.

Trong nghiệp vụ, đây là bước bảo vệ hữu ích trước khi thu hẹp dữ liệu của `int` vào trường 8 hoặc 16 bit của định dạng nhị phân. Kiểm tra bằng `instanceof byte b` giúp tránh phải viết tay cặp điều kiện miền giá trị, miễn là môi trường cho phép preview.

## 4. Widening vẫn có thể mất độ chính xác: `int -> float`, `long -> double`

Một nguyên tắc rất dễ nhầm là “widening luôn an toàn”. Thực tế, `float` dùng **24 bit significand** còn `double` dùng **53 bit significand**, vì thế không phải mọi `int` và `long` có thể biểu diễn chính xác trong kiểu số thực đích.

```java
int powerOfTwo = 16_777_216;       // 2^24
int next = 16_777_217;             // 2^24 + 1

System.out.println(powerOfTwo instanceof float); // true
System.out.println(next instanceof float);       // false

long precise = 9_007_199_254_740_992L; // 2^53
long imprecise = 9_007_199_254_740_993L;

System.out.println(precise instanceof double);   // true
System.out.println(imprecise instanceof double); // false
```

Số ở ngoài các ngưỡng trên **vẫn có thể** được biểu diễn chính xác nếu cấu trúc bit phù hợp. Chẳng hạn `16_777_218` có thể biểu diễn bằng `float` dù `16_777_217` không thể. Vì vậy, không diễn giải `instanceof float` như phép kiểm tra `int` có nằm trong **một khoảng số cố định** hay không.

Một bảng minh họa:

| Giá trị nguồn | Kiểu đích | `instanceof` | Lý do |
| --- | --- | --- | --- |
| `100` (`int`) | `long` | `true` | Mọi `int` đều biểu diễn chính xác bằng `long`. |
| `16_777_216` (`int`) | `float` | `true` | Chính xác tại mốc `2^24`. |
| `16_777_217` (`int`) | `float` | `false` | `float` phải làm tròn xuống `16_777_216`. |
| `9_007_199_254_740_992L` | `double` | `true` | `2^53` biểu diễn chính xác. |
| `9_007_199_254_740_993L` | `double` | `false` | Không giữ được đơn vị cuối. |
| `3.5f` | `double` | `true` | `float -> double` là widening chính xác. |

Không có sự bảo đảm rằng “biểu diễn được *xấp xỉ* là đủ”: `instanceof` trả `false` khi bị làm tròn, kể cả sai lệch chỉ một đơn vị.

## 5. Số thực sang số nguyên: phần thập phân, giới hạn và giá trị đặc biệt

Một giá trị `double` hoặc `float` chỉ chuyển chính xác sang `int` nếu nó biểu thị **một số nguyên nằm trong miền `int`**, đồng thời không rơi vào các trường hợp mất thông tin đặc biệt:

```java
double a = 42.0;
double b = 42.5;
double over = 2_147_483_648.0;

System.out.println(a instanceof int);    // true
System.out.println(b instanceof int);    // false (mất phần lẻ)
System.out.println(over instanceof int); // false (ngoài miền int)
```

**Ba trường hợp cần thử riêng** khi chuyển từ số thực sang số nguyên:

```java
double negativeZero = -0.0;
double nan = Double.NaN;
double infinity = Double.POSITIVE_INFINITY;

System.out.println(negativeZero instanceof int); // false
System.out.println(nan instanceof int);          // false
System.out.println(infinity instanceof int);     // false
System.out.println(0.0 instanceof int);          // true
```

- `-0.0` và `+0.0` có thể so sánh bằng nhau theo `==`, nhưng khi đổi `-0.0` sang kiểu nguyên sẽ **mất dấu của zero**; kiểm tra exactness vì vậy trả `false`.
- `NaN` không biểu diễn một giá trị nguyên; ép kiểu thường thành `0`, nhưng `instanceof int` **không** chấp nhận.
- `+Infinity`/`-Infinity` không nằm trong miền `int` hay `long`; ép kiểu số nguyên thông thường có thể bão hòa đến cực trị, còn `instanceof` trả `false`.

**Đối với chuyển đổi giữa hai kiểu số thực**, đặc tả cho phép chuyển các giá trị `+0.0`, `-0.0`, `NaN` và vô cực một cách chính xác theo khái niệm exact testing conversion:

```java
System.out.println(Double.NaN instanceof float);              // true
System.out.println(Double.POSITIVE_INFINITY instanceof float);// true
System.out.println(-0.0d instanceof float);                   // true
System.out.println(0.1d instanceof float);                    // false
System.out.println(0.5d instanceof float);                    // true
```

Không nên đồng nhất **exactness theo đặc tả chuyển đổi** với so sánh bit-for-bit của mọi NaN payload; Java định nghĩa rõ các trường hợp đặc biệt nói trên.

## 6. Ví dụ chạy được: `PrimitiveExactnessDemo.java`

Ví dụ sau tập hợp cả cách kiểm tra kiểu đích và cách dùng biến pattern, đồng thời in ra kết quả có thể đối chiếu:

```java
public class PrimitiveExactnessDemo {
    static void printByteIfExact(int value) {
        if (value instanceof byte narrowed) {
            System.out.println(value + " -> byte: " + narrowed);
        } else {
            System.out.println(value + " -> byte: không chính xác");
        }
    }

    static void printIntIfExact(double value) {
        if (value instanceof int whole) {
            System.out.println(value + " -> int: " + whole);
        } else {
            System.out.println(value + " -> int: không chính xác");
        }
    }

    public static void main(String[] args) {
        printByteIfExact(127);
        printByteIfExact(128);
        printByteIfExact(-129);

        printIntIfExact(42.0);
        printIntIfExact(42.5);
        printIntIfExact(-0.0);
        printIntIfExact(Double.NaN);

        int nearLimit = 16_777_217;
        long nearLongLimit = 9_007_199_254_740_993L;
        System.out.println("int -> float exact: "
                + (nearLimit instanceof float));
        System.out.println("long -> double exact: "
                + (nearLongLimit instanceof double));
    }
}
```

Kết quả dự kiến:

```text
127 -> byte: 127
128 -> byte: không chính xác
-129 -> byte: không chính xác
42.0 -> int: 42
42.5 -> int: không chính xác
-0.0 -> int: không chính xác
NaN -> int: không chính xác
int -> float exact: false
long -> double exact: false
```

Không có `ClassCastException` chỉ vì giá trị `int` không khớp `byte`: nhánh `else` được thực hiện. Với `instanceof byte narrowed`, compiler chỉ cho phép truy cập `narrowed` trong nhánh mà pattern khớp; điều này giảm nguy cơ dùng kết quả chuyển đổi không hợp lệ.

## 7. Biên dịch và chạy đúng cơ chế preview

**Trên JDK 24**, đặt đúng JDK 24 trong `PATH`/toolchain:

```bash
javac --enable-preview --release 24 PrimitiveExactnessDemo.java
java --enable-preview PrimitiveExactnessDemo
```

**Trên JDK 27**, phần cú pháp vẫn là preview và cần biên dịch lại **bằng JDK 27**:

```bash
javac --enable-preview --release 27 PrimitiveExactnessDemo.java
java --enable-preview PrimitiveExactnessDemo
```

Kiểm tra phiên bản thực tế:

```bash
java -version
javac -version
```

Những quy tắc thực hành quan trọng:

1. `--enable-preview` phải có ở **cả lần biên dịch và chạy** mã/class đã sử dụng primitive `instanceof`.
2. Khi biên dịch preview bằng `javac`, `--release` (hoặc `--source`) phải chỉ đúng **phiên bản hiện tại của trình biên dịch**. Ví dụ **không** dùng `javac` JDK 27 cùng `--enable-preview --release 24`.
3. Bytecode có sử dụng preview gắn với **phiên bản class-file đặc biệt**; không nên chuyển trực tiếp bản class của JDK 24 sang JDK 25/27. Khi nâng cấp, **biên dịch lại trên JDK đích** và kiểm tra lỗi nguồn.
4. Maven, Gradle, IDE và test runner phải bật preview đồng bộ cho **compile**, **unit/integration tests** và **runtime**. Bật cờ ở `javac` mà quên JVM chạy tests có thể dẫn tới `UnsupportedClassVersionError` hoặc lỗi preview khi chạy.
5. `--enable-preview` kích hoạt **các preview feature có trong JDK đích**, không biến mọi bản JDK thành Java 27 và không giúp Java 21 hiểu cú pháp này.

Một lỗi thường gặp khi chạy thiếu cờ là thông báo dạng `UnsupportedClassVersionError: Preview features are not enabled`. Hãy kiểm tra **đúng Java launcher đang chạy**, vì terminal, IDE, container và máy CI có thể dùng các JDK khác nhau.

## 8. Vì sao một phép “cast rồi cast ngược” không đủ?

Một cách kiểm tra tự viết nghe có vẻ hợp lý là:

```java
int x = Integer.MAX_VALUE;
boolean roundTrip = ((int) ((float) x)) == x;
System.out.println(roundTrip);      // true — kết luận sai!
System.out.println(x instanceof float); // false — kết luận đúng
```

Lý do: `int -> float` làm tròn `2_147_483_647` thành `2_147_483_648.0f`; chuyển `float -> int` lại bị **bão hòa** thành `Integer.MAX_VALUE`. Hai lần sai số có thể triệt tiêu biểu hiện khi so sánh với giá trị ban đầu, khiến `roundTrip` là `true` dù bước đầu **không chính xác**.

Đặc tả [JLS 5.7.1](https://docs.oracle.com/en/java/javase/27/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) sử dụng khái niệm **exactly promoted type**: đưa giá trị nguồn và kết quả chuyển đổi sang một miền có thể so sánh **mà không phát sinh mất thông tin mới**. Chẳng hạn khi kiểm tra `int -> float`, dùng so sánh ở kiểu `double`; khi kiểm tra `long -> float/double`, cần miền biểu diễn thích hợp như `BigDecimal` trong đặc tả.

Điều này giải thích vì sao `instanceof` giúp giảm lỗi ở điểm ranh giới dữ liệu. Không nên thay nó bằng một phép round-trip cast tổng quát rồi cho rằng kết quả luôn đúng.

## 9. Tình huống ứng dụng và cách tránh phụ thuộc preview trong sản phẩm

Trong một hệ thống xử lý telemetry, thông điệp đo đạc có thể đi qua các kiểu rộng (`int`, `long`, `double`) rồi cần lưu vào giao thức có trường 8/16/32 bit. Kiểm tra chính xác sẽ hữu ích khi chuyển **chỉ số cảm biến** sang `byte`, **mã đơn vị UTF-16** sang `char`, **giá trị lớn** sang `double`, hoặc **lượng đo số thực** sang một số nguyên đơn vị nhỏ hơn.

Ví dụ khi sản phẩm đã cho phép preview trên **JDK 27**:

```java
static byte narrowToByte(int value) {
    if (value instanceof byte exact) {
        return exact;
    }
    throw new IllegalArgumentException("value is outside byte range: " + value);
}
```

Nhưng hiện nay tính năng vẫn preview. Nếu cần API bảo đảm ổn định trên **JDK 21/25 LTS**, dùng các phép kiểm tra đã chuẩn hóa từ lâu. Với `int -> byte`, điều kiện miền giá trị là đủ:

```java
static byte narrowToByteStable(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        throw new IllegalArgumentException("value is outside byte range: " + value);
    }
    return (byte) value;
}
```

Đối với `double -> int`, một phương án không cần preview cần xét **hữu hạn**, **phần lẻ**, **giới hạn** và **-0.0**:

```java
import java.util.OptionalInt;

public final class StableConversion {
    public static OptionalInt toIntExactly(double value) {
        if (!Double.isFinite(value)
                || Double.doubleToRawLongBits(value)
                   == Double.doubleToRawLongBits(-0.0d)
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || Math.rint(value) != value) {
            return OptionalInt.empty();
        }
        return OptionalInt.of((int) value);
    }
}
```

`OptionalInt.empty()` biểu thị giá trị không thể chuyển chính xác; code gọi quyết định có báo lỗi, ghi log hay giữ kiểu rộng. **Không dùng riêng `(int) value == value`** để kết luận an toàn: cần xem giá trị `NaN`, vô cực, `-0.0` và các đặc điểm của việc ép kiểu Java.

Với `int -> float`, một phép thử ổn định theo đúng miền biểu diễn có thể viết:

```java
static boolean fitsFloatExactly(int value) {
    return (double) value == (double) ((float) value);
}
```

Ở đây `int -> double` và `float -> double` là những chuyển đổi chính xác cho mọi giá trị tương ứng, vì vậy phép so sánh `double` phát hiện giá trị bị làm tròn trong bước `int -> float`. Đây là **giải pháp riêng cho cặp kiểu đó**, không phải mẫu có thể áp dụng bừa cho mọi cặp kiểu số.

### Quy tắc chọn giải pháp

| Nhu cầu | Hướng phù hợp |
| --- | --- |
| Học JEP 488 trong môi trường JDK 24, demo JEP 532 trên JDK 27 | Dùng `instanceof byte`, `instanceof int n` với `--enable-preview`, kiểm thử đúng JDK. |
| Thư viện phổ thông dùng Java 21/25 và không chấp nhận preview | Dùng kiểm tra phạm vi, `Double.isFinite`, `Math.rint` hoặc helper chuyển đổi riêng cho cặp kiểu. |
| Cần chuyển numeric dữ liệu nghiệp vụ có yêu cầu độ chính xác cao | Xác định rõ đơn vị, chính sách làm tròn, miền số, tràn số; với tiền tệ cân nhắc `BigDecimal` và không tự động ép `double`. |
| Chuyển JDK 24 sang JDK 27 | Kiểm tra các thay đổi JEP, build lại, bật preview đúng phiên bản, kiểm thử biên và các đường chạy trên CI. |
| Không muốn phụ thuộc cú pháp chưa final trong API công khai | Đặt các logic chuyển đổi trong lớp helper riêng và công khai hợp đồng kiểu chuẩn, rõ hành vi từ chối dữ liệu. |

## 10. Những lỗi hiểu nhầm và trường hợp biên cần kiểm tra

| Nhận định/sai sót | Điều đúng |
| --- | --- |
| “Đã có Java 24 thì primitive `instanceof` là chuẩn.” | Java 24 là **preview lần hai**; JDK 27 vẫn preview lần năm. |
| “Widening chắc chắn luôn exact.” | `int -> float` hoặc `long -> double` có thể làm tròn giá trị. |
| “`instanceof byte` làm biến `int` thành `byte`.” | Nó chỉ trả boolean; chỉ `instanceof byte b` tạo biến pattern kiểu `byte`. |
| “Dùng `(T) value` không báo lỗi là chuyển đổi an toàn.” | Cast primitive có thể mất thông tin âm thầm. |
| “Ép kiểu sang T, ép ngược về S rồi so sánh là đủ.” | Có thể bị sai do bão hòa, làm tròn hoặc wrap-around; ví dụ `Integer.MAX_VALUE`. |
| “`-0.0` là số nguyên 0 theo exactness.” | `-0.0 instanceof int` trả `false` do mất dấu zero. |
| “`NaN` không thể chuyển chính xác sang bất cứ kiểu nào.” | `NaN` sang kiểu số thực khác được coi exact theo quy tắc đặc biệt; sang kiểu nguyên là inexact. |
| “Cứ thêm `--enable-preview` trên mọi JDK là chạy được.” | Cần JDK có tính năng và class-file phiên bản đúng; Java 21 không hỗ trợ cú pháp này. |
| “Java 25 là LTS nên primitive `instanceof` đã final.” | LTS của **runtime** không quyết định trạng thái của **từng JEP**; JDK 25 vẫn third preview. |

Khi kiểm tra một chức năng chuyển đổi có độ chính xác quan trọng, tối thiểu cần xét:

1. **Giới hạn**: `Byte.MIN_VALUE`, `Byte.MAX_VALUE`, `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, ngay dưới/vượt ngưỡng.
2. **Độ chính xác số thực**: `2^24`, `2^24+1`, `2^53`, `2^53+1`, `0.1`, `0.5`.
3. **Số không có dấu**: `char` với đầu vào âm, `65535`, `65536`.
4. **Giá trị đặc biệt**: `+0.0`, `-0.0`, `NaN`, `+Infinity`, `-Infinity`.
5. **Môi trường**: JDK của compiler và runtime, cờ preview của test runner, các vòng preview được hỗ trợ trong JDK đích.

### Bài tập thực hành

1. Viết hàm trả về `Optional<Byte>` hoặc `OptionalInt` từ `int` bằng `instanceof byte b`, và viết phiên bản ổn định dùng `Byte.MIN_VALUE/MAX_VALUE`. So sánh với `-129`, `-128`, `127`, `128`.
2. Dự đoán trước kết quả `16_777_216 instanceof float`, `16_777_217 instanceof float`, `16_777_218 instanceof float`; chạy và giải thích bằng số bit significand.
3. Viết test cho `double -> int` với `12.0`, `12.5`, `-0.0`, `Double.NaN` và `Double.POSITIVE_INFINITY`.
4. Đối chiếu cách kiểm tra round-trip với `instanceof float` trên `Integer.MAX_VALUE`. Giải thích tại sao một phép so sánh trả `true`, còn cách kiểm tra exactness trả `false`.
5. Biên dịch ví dụ trên JDK 24 và JDK 27 với đúng cờ preview; ghi lại sự khác nhau về phiên bản JEP, và không đưa bytecode preview của bản cũ chạy trực tiếp trên JDK mới.

## 11. Tài liệu chính thức

- [OpenJDK JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488): trạng thái và mục đích của tính năng trong Java 24.
- [Oracle JDK 24 — JLS Preview: Primitive types in patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): định nghĩa chính thức về **testing contexts**, **exact testing conversions**, `-0.0` và giá trị đặc biệt, quy tắc pattern.
- [Oracle JDK 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): JEP 507, trạng thái third preview.
- [Oracle JDK 26 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): JEP 530, cập nhật unconditional exactness và switch dominance.
- [Oracle JDK 27 — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): xác nhận tính năng **vẫn preview**, JEP 532.
- [Oracle JDK 27 — Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html): ví dụ kiểm tra trước khi thu hẹp kiểu.
- [Oracle JDK 27 — JLS Preview (Fifth Preview)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): chi tiết phiên bản đích mới nhất, kiểm tra exactness.
- [Oracle JDK 27 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-and-vm-features.html): cách biên dịch và chạy với `--enable-preview`.

**Ghi nhớ:** `instanceof` với kiểu nguyên thủy là **kiểm tra chuyển đổi chính xác theo giá trị thực tế**, không chỉ kiểm tra có phép ép kiểu hợp lệ hay không. Nó phát hiện mất miền giá trị, mất độ chính xác, mất dấu zero và các trường hợp đặc biệt của số thực. Nhưng **đến Java 27 nó vẫn là preview**; chọn cờ và bản JDK đúng khi học, còn ứng dụng ổn định nên dùng các helper chuyển đổi có hợp đồng rõ ràng cho đến khi tính năng được chuẩn hóa.
