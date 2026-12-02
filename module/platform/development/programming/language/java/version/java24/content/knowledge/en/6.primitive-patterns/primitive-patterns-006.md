# Độ chính xác số, chuyển đổi thu hẹp và các giá trị biên

> **Chương:** Pattern với kiểu nguyên thủy · **Module:** `JAVA_VERSION_JAVA24` · **Cập nhật:** 29/11/2026.  
> Bài học nghiên cứu ngữ nghĩa chuyển đổi số của **JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)** trên Java 24, cách nhận diện mất dữ liệu và cách thay bằng Java chuẩn trong phần mềm cần bảo trì. Các ví dụ primitive patterns chỉ để **tái hiện Java 24**; ví dụ thay thế dùng API/cú pháp ổn định.

## 1. Tình trạng hiện tại: primitive patterns không còn phù hợp để phát triển mới

Primitive patterns được thử nghiệm qua JDK 23 (JEP 455), JDK 24 (JEP 488), JDK 25 (JEP 507), JDK 26 (JEP 530) và **JDK 27 (JEP 532, fifth preview)**. Tuy nhiên, ngày **09/11/2026**, nhóm phát triển ngôn ngữ Java thông báo **dừng phát triển và dự kiến loại bỏ toàn bộ preview này khỏi JDK 28**, kể cả khi bật `--enable-preview`. Lý do được nêu là định nghĩa chuyển đổi số chính xác cần được xem xét cùng thiết kế numeric types của Project Valhalla. Đừng xem 5 lần preview là bằng chứng tính năng sắp được chuẩn hóa.

Nguồn cập nhật: [Inside Java, 11/11/2026 — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/), [thông báo nhóm Amber ngày 09/11/2026](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/), và [Oracle Java 27 — Primitive Types in Patterns](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html).

**Quyết định khi sử dụng bài này:**

| Mục tiêu | Hướng làm tại 11/2026 |
| --- | --- |
| Đọc/kiểm thử lại mã Java 24 dùng primitive `instanceof` hoặc primitive `switch` | Dùng **JDK 24** và `--enable-preview` trong môi trường thử nghiệm tách biệt; hiểu đúng quy tắc JEP 488 |
| Viết logic chuyển đổi số an toàn cho ứng dụng mới | Dùng **kiểm tra phạm vi, kiểm tra phần thập phân, `Math.*Exact`, `BigDecimal` hoặc phép so sánh chính xác**, rồi mới ép kiểu |
| Nâng ứng dụng từ JDK 24/27 lên JDK 28 khi phiên bản này ra mắt | Lên kế hoạch **thay cú pháp preview**, kiểm thử và biên dịch lại; theo thông báo hiện tại, preview sẽ không tồn tại ở JDK 28 |
| Muốn dùng pattern matching ổn định | Dùng các pattern và `instanceof`/`switch` đã chuẩn hóa tương ứng với JDK đích; việc rút primitive patterns **không có nghĩa mọi pattern matching của Java bị rút** |

JDK 24 là nhánh **non-LTS**, không phù hợp làm runtime lâu dài vào thời điểm 11/2026. Trọng tâm có giá trị bền vững của bài là **không để mất độ chính xác khi chuyển kiểu**, không phải quảng bá cú pháp preview đã được thông báo rút.

## 2. Ba phép toán thường bị nhầm: widening, narrowing và exact testing conversion

Trong Java, `byte`, `short`, `char`, `int`, `long` là kiểu số nguyên; `float` và `double` là số thực dấu phẩy động nhị phân. Từ **nguồn S** sang **đích T**, cần phân biệt:

- **Widening primitive conversion** (chuyển đổi mở rộng): được ngôn ngữ cho phép mà không cần cast tường minh trong ngữ cảnh phù hợp. Nhưng **widening không đồng nghĩa giữ nguyên mọi giá trị**. `int → float`, `long → float`, `long → double` có thể làm tròn.
- **Narrowing primitive conversion** (chuyển đổi thu hẹp): có thể làm tràn phạm vi, bỏ bit thấp/cao, mất dấu, cắt phần thập phân hoặc bão hòa sang giá trị biên. Cast thường **không phát sinh ngoại lệ**, nên lỗi rất dễ âm thầm đi vào dữ liệu.
- **Exact testing conversion** của JEP 488 (preview): phép kiểm thử trả về *true* khi **giá trị cụ thể** chuyển sang T không làm mất thông tin. `instanceof T` kiểm tra; `instanceof T t` còn gán giá trị đã chuyển đổi vào biến pattern `t` khi kiểm tra thành công.

Ví dụ trong **Java 24 preview**:

```java
int amount = 127;

System.out.println(amount instanceof byte); // true: trong [-128, 127]
if (amount instanceof byte b) {
    System.out.println("Chuyển được, b = " + b);
}

amount = 128;
System.out.println(amount instanceof byte); // false
System.out.println((byte) amount);           // -128: cast vẫn chạy, nhưng sai giá trị
```

Nếu dùng `instanceof byte` **không có biến pattern**, lập trình viên vẫn phải cast sau khi kiểm tra. Nếu dùng `instanceof byte b`, Java tự chuyển giá trị an toàn và ràng buộc biến `b`.

**Không đánh đồng:** `(byte) x` là cast có thể làm mất dữ liệu; `x instanceof byte b` của JEP 488 là kiểm tra chuyển đổi **chính xác theo giá trị**. Một biến được khai báo kiểu `int` không nhất thiết có giá trị phù hợp kiểu `byte`.

## 3. Các giới hạn phạm vi số nguyên

| Kiểu đích | Miền giá trị | Dạng kiểm tra trước khi chuyển từ `int` hoặc `long` |
| --- | --- | --- |
| `byte` | −128 đến 127 | `x >= Byte.MIN_VALUE && x <= Byte.MAX_VALUE` |
| `short` | −32.768 đến 32.767 | `x >= Short.MIN_VALUE && x <= Short.MAX_VALUE` |
| `char` | 0 đến 65.535 (16 bit không dấu) | `x >= Character.MIN_VALUE && x <= Character.MAX_VALUE` |
| `int` | −2³¹ đến 2³¹−1 | `x >= Integer.MIN_VALUE && x <= Integer.MAX_VALUE` |
| `long` | −2⁶³ đến 2⁶³−1 | Nếu đã là `long` thì giữ nguyên; khi nhận số thực phải kiểm tra thêm tính nguyên và biên |

`char` là kiểu code unit UTF-16; dùng nó làm đích chuyển số **không có nghĩa giá trị đã là một Unicode code point hợp lệ cho mọi mục đích xử lý văn bản**.

### Ví dụ theo đúng biên

```java
static void integerBoundaries() {
    int[] samples = {-129, -128, 0, 127, 128, 65_535, 65_536};

    for (int n : samples) {
        System.out.printf(
                "%7d -> byte=%s, short=%s, char=%s%n",
                n,
                n instanceof byte,
                n instanceof short,
                n instanceof char
        );
    }
}
```

Kết quả mong đợi theo ngữ nghĩa JEP 488:

| `n` | `n instanceof byte` | `n instanceof short` | `n instanceof char` |
| ---: | :---: | :---: | :---: |
| −129 | false | true | false |
| **−128** | **true** | true | false |
| 0 | true | true | true |
| **127** | **true** | true | true |
| 128 | false | true | true |
| **65.535** | false | false | **true** |
| **65.536** | false | false | false |

Tất cả các kiểm tra trên là **theo giá trị cụ thể**. Chẳng hạn `short → char` không luôn đúng vì `short` có thể âm; `char → short` không luôn đúng vì `char` có thể lớn hơn 32767.

### Khi cast số nguyên làm sai dữ liệu

```java
int n = 128;
byte truncated = (byte) n;       // -128: chỉ giữ 8 bit thấp

char c = '\uffff';               // 65535
short signed = (short) c;        // -1: diễn giải khác bit dấu

long big = 2_147_483_648L;
int smaller = (int) big;         // -2147483648: vượt biên int
```

Vì cast thu hẹp `int` hoặc `long` sang số nguyên nhỏ hơn có thể chỉ giữ các bit thấp, giá trị sau cast có thể *quay vòng* và đổi dấu. Logic nghiệp vụ không nên dựa vào cast để kiểm tra đầu vào.

## 4. Độ chính xác của float/double: đủ phạm vi nhưng chưa chắc đủ bit

`float` dùng 24 bit độ chính xác có ý nghĩa (gồm bit ẩn); `double` dùng 53 bit. Cả hai có **phạm vi độ lớn** vượt rất nhiều số nguyên, nhưng không biểu diễn chính xác mọi số nguyên lớn.

| Chuyển đổi | Có giữ nguyên **mọi** giá trị nguồn? | Ví dụ |
| --- | :---: | --- |
| `byte/short/char → float/double` | Có | `(float) Short.MAX_VALUE` |
| `int → long` | Có | Mọi `int` |
| `int → double` | Có | Mọi `int` |
| `float → double` | Có theo **giá trị float đã lưu** | Giá trị `0.1f` được giữ đúng, dù bản thân nó không bằng 0,1 toán học |
| `int → float` | **Không** | `16_777_217` thành `16_777_216f` |
| `long → double` | **Không** | `9_007_199_254_740_993L` thành `9_007_199_254_740_992d` |
| `long → float` | **Không** | Có thể làm tròn nhiều bit thấp |
| `double → float` | **Không** | Có thể làm tròn, tràn thành vô cực hoặc hụt xuống 0 |

Những ngưỡng dễ kiểm tra:

- Mọi số nguyên có độ lớn không quá **2²⁴ = 16.777.216** đều biểu diễn chính xác bằng `float`; số **16.777.217** thì không. Một số số nguyên lớn hơn ngưỡng đó vẫn biểu diễn chính xác nếu phù hợp bước lượng tử.
- Mọi số nguyên có độ lớn không quá **2⁵³ = 9.007.199.254.740.992** đều biểu diễn chính xác bằng `double`; số **2⁵³+1** thì không. Một số giá trị lớn hơn vẫn chính xác, nên không dùng ngưỡng như điều kiện cần và đủ.
- `Float.MAX_VALUE` không liên quan trực tiếp đến khả năng biểu diễn **chính xác** mọi `int`: “giá trị nằm trong phạm vi float” khác với “float giữ nguyên giá trị”.

Ví dụ Java 24 preview:

```java
int exactFloat = 16_777_216;      // 2^24
int roundedFloat = 16_777_217;    // 2^24 + 1
System.out.println(exactFloat instanceof float);    // true
System.out.println(roundedFloat instanceof float);  // false

long exactDouble = 9_007_199_254_740_992L;        // 2^53
long roundedDouble = 9_007_199_254_740_993L;      // 2^53 + 1
System.out.println(exactDouble instanceof double);  // true
System.out.println(roundedDouble instanceof double);// false
```

Trong kiểm tra độ chính xác cho `int → float`, có thể so `(double)(float) x` với `(double) x` vì **mọi int đều được biểu diễn chính xác trong double**. Với `long → double`, cách so tương tự qua `double` có thể sai; hãy dùng biểu diễn số chính xác như `BigDecimal`/`BigInteger`.

## 5. Số thực sang số nguyên: phần lẻ, NaN, vô cực và dấu của zero

Cast Java từ floating-point sang integer **không ném ngoại lệ** chỉ vì số không thể biểu diễn. Theo JLS, nó có thể bỏ phần lẻ theo hướng về 0, chuyển `NaN` thành 0 và bão hòa tại `MIN_VALUE`/`MAX_VALUE` khi vượt phạm vi.

```java
System.out.println((int) 3.75d);                    // 3
System.out.println((int) -3.75d);                   // -3
System.out.println((int) Double.NaN);               // 0
System.out.println((int) Double.POSITIVE_INFINITY); // 2147483647
System.out.println((int) Double.NEGATIVE_INFINITY); // -2147483648
```

**Exact testing** trong JEP 488 kiểm tra chính xác *trước* khi cho phép giá trị đi qua:

| Nguồn kiểu `double` | `x instanceof int` (Java 24 preview) | Giải thích |
| --- | :---: | --- |
| `3.0d` | true | Nguyên và nằm trong miền `int` |
| `3.75d` | false | Mất phần lẻ |
| `-3.75d` | false | Mất phần lẻ |
| `Integer.MAX_VALUE * 1.0d` | true | Vừa biên dương |
| `2_147_483_648.0d` | false | Vượt biên dương của `int` |
| `Double.NaN` | false | `NaN` không thể chuyển thành số nguyên chính xác |
| `Double.POSITIVE_INFINITY` | false | Vô cực không biểu diễn được dưới dạng số nguyên |
| `+0.0d` | true | Số 0 dương biểu diễn đúng bằng int 0 |
| **`-0.0d`** | **false** | Số nguyên **không lưu được dấu âm của số 0** |

### Vì sao `-0.0` là một trường hợp đặc biệt?

IEEE 754 có `+0.0` và `-0.0`. Phép so bằng thông thường cho kết quả `-0.0d == 0.0d` là `true`, nhưng hai giá trị có bit dấu khác nhau:

```java
double positiveZero = +0.0d;
double negativeZero = -0.0d;

System.out.println(positiveZero == negativeZero); // true
System.out.println(
        Double.doubleToRawLongBits(positiveZero)
        == Double.doubleToRawLongBits(negativeZero)
); // false

System.out.println(positiveZero instanceof int); // true, JEP 488
System.out.println(negativeZero instanceof int); // false, JEP 488
```

Trong quy tắc của JEP 488, **floating-point → floating-point** đối với `NaN`, cả hai dấu zero và vô cực được coi là *exact* theo cách định nghĩa của đặc tả; **floating-point → integer** đối với `NaN`, vô cực hoặc `-0.0` luôn *inexact*. Đừng so `NaN` bằng toán tử `==`: theo IEEE 754, `Double.NaN == Double.NaN` là false.

### Một số giá trị biên khi chuyển double sang float

| `double x` | `x instanceof float` trên Java 24 | Giải thích |
| --- | :---: | --- |
| `0.5d` | true | Có biểu diễn nhị phân chính xác trong float |
| `0.1d` | false | 0,1 đã được làm tròn khi lưu double; chuyển sang float làm tròn thêm |
| `Double.MAX_VALUE` | false | Chuyển sang float ra `+Infinity` |
| `Double.MIN_VALUE` | false | Số dương nhỏ nhất kiểu double xuống `+0.0f` |
| `-0.0d` | true | Float giữ được dấu của zero |
| `Double.POSITIVE_INFINITY` | true | Float cũng có cùng vô cực |
| `Double.NaN` | true | Đặc tả coi NaN giữa các kiểu floating-point là exact |

**Không suy “exact” đồng nghĩa byte-for-byte:** `float` và `double` khác biểu diễn bit; các bit payload NaN không phải hợp đồng bảo toàn dữ liệu của kiểm tra này. Ứng dụng cần giữ raw IEEE-754 payload phải làm việc với `Float.floatToRawIntBits`, `Double.doubleToRawLongBits` và thiết kế lưu trữ riêng.

## 6. Không dùng phép cast khứ hồi làm “kiểm chứng chính xác”

Một cách kiểm tra trông có vẻ hợp lý:

```java
// Cách làm có lỗi: chuyển về kiểu nguồn chưa chắc phát hiện mất thông tin.
static boolean naiveByteToChar(byte x) {
    return (byte) (char) x == x;
}
```

Với `x = -128`, `(char) x` trở thành **65408**. Khi ép ngược về `byte` lại ra `-128`, nên `naiveByteToChar(-128)` trả về **true**, dù conversion gốc đã đổi hẳn giá trị. JEP 488 dùng khái niệm **exactly promoted type**: đưa cả giá trị nguồn và giá trị đích lên kiểu có thể so không mất dữ liệu rồi mới đối chiếu.

```java
byte x = -128;
boolean wrong = (byte) (char) x == x; // true: kết luận sai
boolean safe = (int) (char) x == (int) x; // false: nhận diện mất dữ liệu
```

Tương tự, phép kiểm:

```java
long n = Long.MAX_VALUE;
double d = (double) n; // làm tròn thành 2^63

boolean wrong = (long) d == n; // true do cast double->long bão hòa ở MAX
```

Nếu dùng Java chuẩn, có thể so bằng giá trị thập phân **chính xác**:

```java
import java.math.BigDecimal;

long n = Long.MAX_VALUE;
double d = (double) n;

boolean exact = BigDecimal.valueOf(n).compareTo(new BigDecimal(d)) == 0;
System.out.println(exact); // false
```

Chú ý `new BigDecimal(double)` biểu diễn **đúng giá trị nhị phân của double đang có**; `BigDecimal.valueOf(double)` ưu tiên cách chuyển qua chuỗi thập phân dạng ngắn nhất, nên không phải lựa chọn tương đương khi mục tiêu là kiểm tra chính xác bit số thực đã lưu.

Tài liệu kỹ thuật: [Java 24 JEP 488 — JLS `5.7.1 Exact Testing Conversions](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html), [JLS 24 `5.1.2 và `5.1.3](https://docs.oracle.com/javase/specs/jls/se24/html/jls-5.html).

## 7. Thực hành preview Java 24 với bảng các giá trị biên

Đây là ví dụ cho **JDK 24** để khám phá JEP 488, không phải mẫu khuyến nghị triển khai sản phẩm mới.

Tạo file `PrimitiveBoundary24.java`:

```java
public class PrimitiveBoundary24 {
    private static void inspectInt(int value) {
        System.out.printf(
                "int=%d : byte=%s, char=%s, float=%s%n",
                value,
                value instanceof byte,
                value instanceof char,
                value instanceof float
        );
    }

    private static void inspectDouble(String name, double value) {
        System.out.printf(
                "%s : int=%s, float=%s%n",
                name,
                value instanceof int,
                value instanceof float
        );
    }

    public static void main(String[] args) {
        inspectInt(-128);
        inspectInt(127);
        inspectInt(128);
        inspectInt(16_777_216);
        inspectInt(16_777_217);

        inspectDouble("3.0", 3.0d);
        inspectDouble("3.75", 3.75d);
        inspectDouble("+0.0", +0.0d);
        inspectDouble("-0.0", -0.0d);
        inspectDouble("NaN", Double.NaN);
        inspectDouble("Infinity", Double.POSITIVE_INFINITY);
        inspectDouble("0.1", 0.1d);
    }
}
```

Biên dịch và chạy với **đúng JDK 24**:

```text
javac -version
javac --enable-preview --release 24 -Xlint:preview PrimitiveBoundary24.java
java --enable-preview PrimitiveBoundary24
```

Dùng `--enable-preview` **cả khi biên dịch và khi chạy** mã phụ thuộc preview. `javac -version` phải là Java 24; nếu nhận lỗi `UnsupportedClassVersionError` về minor version `65535`, xác nhận runtime trùng release compiler. Class-file Java 24 preview được đánh dấu **major 68 / minor 65535** nên không thể dựa vào cờ preview của release khác để nạp.

Ví dụ `switch` primitive dưới đây minh họa cách ghép các kiểm tra chuyển đổi exact, nhưng **không nên phụ thuộc trong code cần chạy trên JDK 28**:

```java
static String sizeOf(long v) {
    return switch (v) {  // JEP 488: switch trên long, pattern kiểu nguyên thủy
        case byte b  -> "byte: " + b;
        case short s -> "short: " + s;
        case int i   -> "int: " + i;
        default      -> "long: " + v;
    };
}
```

Các nhánh nhỏ phải xuất hiện trước nhánh lớn; compiler còn áp dụng quy tắc **dominance** và **exhaustiveness**, nên không được xem `case` như chuỗi cast ép buộc. JDK 26 đã sửa định nghĩa *unconditional exactness* để xét thêm constant expression và siết dominance; do đó không bê nguyên quy tắc phân tích `switch` từ Java 24 sang Java 26/27 mà không xem đặc tả release đích.

Nguồn: [Oracle Java 24 — Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html), [Oracle Java 26 — Java Language Changes](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html).

## 8. Cách triển khai an toàn bằng Java chuẩn, không dùng primitive patterns

Đối với hệ thống cần nâng cấp lâu dài, thay kiểm tra preview bằng hàm có hợp đồng rõ ràng: **nếu chuyển kiểu sẽ mất thông tin thì từ chối**, nếu hợp lệ mới cast.

```java
import java.math.BigDecimal;

public final class ExactNumbers {
    private ExactNumbers() {}

    public static byte toByteExact(int value) {
        if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
            throw new ArithmeticException("Ngoài phạm vi byte: " + value);
        }
        return (byte) value;
    }

    public static char toCharExact(int value) {
        if (value < Character.MIN_VALUE || value > Character.MAX_VALUE) {
            throw new ArithmeticException("Ngoài phạm vi char: " + value);
        }
        return (char) value;
    }

    public static int toIntExact(double value) {
        // Chặn NaN, +/-Infinity, -0.0, phần lẻ và ngoài phạm vi int.
        if (!Double.isFinite(value)
                || Double.doubleToRawLongBits(value)
                        == Double.doubleToRawLongBits(-0.0d)
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || value != Math.rint(value)) {
            throw new ArithmeticException("Không thể đổi double thành int chính xác");
        }
        return (int) value;
    }

    public static float toFloatExact(int value) {
        float target = (float) value;
        if ((double) target != (double) value) {
            throw new ArithmeticException("int -> float làm mất độ chính xác");
        }
        return target;
    }

    public static double toDoubleExact(long value) {
        double target = (double) value;
        if (BigDecimal.valueOf(value)
                .compareTo(new BigDecimal(target)) != 0) {
            throw new ArithmeticException("long -> double làm mất độ chính xác");
        }
        return target;
    }

    public static void main(String[] args) {
        System.out.println(toByteExact(127));        // 127
        System.out.println(toFloatExact(16_777_216)); // 1.6777216E7
        System.out.println(toIntExact(3.0d));         // 3
        System.out.println(toDoubleExact(1L << 53));  // 9.007199254740992E15

        // Mỗi trường hợp sau cần bị từ chối:
        // toByteExact(128);
        // toFloatExact(16_777_217);
        // toIntExact(-0.0d);
        // toIntExact(Double.NaN);
        // toDoubleExact(Long.MAX_VALUE);
    }
}
```

Đây là code Java ổn định, có thể chạy với JDK hiện đại không cần `--enable-preview`. Các hàm áp dụng đúng **hợp đồng chuyển đổi chính xác** cho từng cặp kiểu; nếu ứng dụng muốn *làm tròn theo chính sách nghiệp vụ* thì phải ghi rõ chính sách đó (ví dụ `RoundingMode.HALF_EVEN`, `HALF_UP`, hoặc cắt về 0) thay vì gọi đó là chuyển đổi “exact”.

### API sẵn có nên ưu tiên khi phù hợp

- `Math.toIntExact(long)` từ Java chuẩn: ném `ArithmeticException` nếu `long` nằm ngoài miền `int`.
- `Math.addExact`, `Math.subtractExact`, `Math.multiplyExact`: phát hiện **tràn số học** với `int`/`long`; khác bài toán chính xác khi cast sang `float`.
- `Double.isFinite`/`Float.isFinite`: lọc `NaN` và vô cực trước khi chuyển sang số nguyên.
- `BigDecimal`/`BigInteger`: hữu ích khi tính toán tài chính, số nguyên lớn, cần độ chính xác và chính sách làm tròn công khai; nhớ phân biệt `new BigDecimal(double)` với `BigDecimal.valueOf(double)` theo mục đích.
- Kiểm tra miền `Byte/Short/Character/Integer.MIN_VALUE/MAX_VALUE` và biểu diễn bit khi cần bảo toàn `-0.0`.

Ví dụ chọn lựa nghiệp vụ: nếu API thanh toán nhận số tiền từ JSON dưới dạng `double`, **không cast thẳng sang `int`**. Tốt hơn là nhận tiền bằng chuỗi decimal/`BigDecimal` kèm đơn vị và scale đã quy định; với dữ liệu đã là `double`, dùng kiểm tra tính hữu hạn, phần lẻ, miền giá trị và dấu zero tùy hợp đồng trước khi chuyển.

## 9. Ma trận kiểm thử bắt buộc với đầu vào số

Khi kiểm thử việc chuyển kiểu, nhóm kiểm thử không nên chỉ dùng vài số “tròn”. Chọn các lớp biên sau:

| Nhóm | Giá trị cần thử | Lỗi phát hiện |
| --- | --- | --- |
| Biên `byte` | `-129, -128, 127, 128` | Quay vòng dấu sau narrowing |
| Biên `short` | `-32769, -32768, 32767, 32768` | Vượt 16 bit |
| Biên `char` | `-1, 0, 65535, 65536` | Nhầm miền không dấu |
| Biên `int` | `(long) Integer.MIN_VALUE-1`, `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, `(long) Integer.MAX_VALUE+1` | Tràn khi `long → int` |
| Precision `float` | `2²⁴-1`, `2²⁴`, `2²⁴+1` | Widening `int → float` bị làm tròn |
| Precision `double` | `2⁵³-1`, `2⁵³`, `2⁵³+1`, `Long.MAX_VALUE` | Widening `long → double` bị làm tròn, cast ngược bão hòa |
| Số thực sang số nguyên | `3.0, 3.5, -3.5, -0.0, +0.0` | Mất phần lẻ hoặc dấu zero |
| Giá trị đặc biệt | `NaN`, `+Infinity`, `-Infinity` | Bị ép thành 0 hoặc biên khi cast |
| Biên dấu phẩy động | `Float.MAX_VALUE`, `Double.MAX_VALUE`, `Double.MIN_VALUE` | Overflow/underflow khi thu hẹp |

**Tiêu chí xác nhận:** Với hàm có hậu tố `Exact`, mỗi giá trị chính xác phải chuyển thành công và giữ nguyên giá trị theo hợp đồng; mỗi giá trị mất thông tin phải bị từ chối **trước khi cast**. Với dữ liệu thực tế, bổ sung kiểm thử định dạng, parser JSON/CSV, giá trị thiếu/null và phạm vi nghiệp vụ.

Không coi `Double.compare`, `==`, hay cast khứ hồi là phép kiểm “exact” dùng chung mọi cặp kiểu. Đặc biệt:

- Với `-0.0`, `==` không phân biệt dấu và có thể kết luận sai.
- Với `NaN`, `==` cho false kể cả khi cùng là NaN.
- Với `long` lớn, cast số thực về `long` có thể bão hòa ở biên, tạo **false positive**.
- Với `byte ↔ char`, cast hai chiều có thể trả về cùng bits nhưng đã mất thông tin dấu.

## 10. Những quyết định cần ghi trong quá trình nâng cấp

1. **Khoanh vùng mã nguồn dùng primitive patterns:** tìm `instanceof byte`/`short`/`int`/`float`, pattern primitive trong `switch` và các record patterns có phần tử primitive. Không nhầm với `instanceof` trên reference types đã chuẩn hóa.
2. **Đổi thành các kiểm tra chuẩn:** phạm vi, tính nguyên, tính hữu hạn, `-0.0` và độ chính xác floating-point, sau đó cast; đặt tên hàm gắn với hợp đồng (`toByteExact`, `toIntExact`).
3. **Tách chính sách làm tròn khỏi chuyển đổi:** nếu chấp nhận mất thông tin, ghi chính xác người gọi yêu cầu `truncate`, `floor`, `ceil` hay `round` và cách xử lý overflow.
4. **Biên dịch lại theo JDK được hỗ trợ:** các class Java 24 dùng preview có `major=68, minor=65535`; không chạy được bằng JVM Java 25/26/27 dù bật `--enable-preview`, và kế hoạch JDK 28 còn loại bỏ chính cú pháp tính năng.
5. **Kiểm thử thực tế:** chạy ma trận biên cho tất cả kiểu số đã dùng; với hệ thống tài chính, số liệu lớn hoặc dữ liệu từ thiết bị, so sánh với nguồn có độ chính xác độc lập để phát hiện rounding/saturation.
6. **Theo dõi tính năng thay thế:** nhóm ngôn ngữ Java đã đề cập hướng nghiên cứu *Constant Patterns*, nhưng ở thời điểm 29/11/2026 không nên coi ý tưởng đó là API hay cú pháp đã hoàn thiện và được hỗ trợ trong JDK 24.

## Câu hỏi kiểm tra hiểu biết

**1. Vì sao `int → float` là widening nhưng `16_777_217 instanceof float` (trên Java 24) trả về false?** Widening phân loại khả năng chuyển kiểu; *exact testing* kiểm tra có giữ nguyên giá trị cụ thể hay không. `float` không biểu diễn chính xác 2²⁴+1.

**2. `-0.0d` có bằng `0.0d` không? Vậy chuyển sang `int` có exact không?** `==` cho true nhưng khác bit dấu. Chuyển `-0.0d` sang `int` mất dấu, vì vậy không exact theo JEP 488.

**3. Có thể dùng `(long)(double)n == n` để biết `long → double` chính xác không?** Không. `Long.MAX_VALUE` là phản ví dụ vì cast `double → long` có thể bão hòa.

**4. Vì sao `short` âm không chuyển chính xác sang `char`?** Vì `char` chỉ biểu diễn 0..65535; bit pattern có thể chuyển được nhưng ý nghĩa số bị đổi.

**5. Có nên bắt đầu dùng cú pháp `x instanceof byte b` trong dự án Java mới vào tháng 11/2026?** Không: tính năng vẫn preview trong JDK 27 và đã được thông báo dự kiến loại bỏ ở JDK 28. Dùng hàm kiểm tra miền và độ chính xác bằng Java chuẩn.

## Tài liệu tham khảo

1. [JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488) và [đặc tả bổ sung JLS Java 24 `5.7 — Testing Contexts](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): định nghĩa exact conversion, special values, exactly promoted type, dominance.
2. [JLS Java 24 — Conversions and Contexts](https://docs.oracle.com/javase/specs/jls/se24/html/jls-5.html): widening, narrowing, overflow, floating-point to integer.
3. [Oracle Java 24 — Safe Casting with `instanceof` and `switch`](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html): biểu thức primitive `instanceof`, mẫu `switch` và các bẫy chuyển kiểu.
4. [Oracle Java 27 — Primitive Types in Patterns (Fifth Preview)](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) và [Oracle Java 26 — Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): trạng thái preview và thay đổi theo phiên bản.
5. [Inside Java — Withdrawing the Primitive Patterns Preview Feature (11/11/2026)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) và [thông báo chính thức qua mailing list Amber (09/11/2026)](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/): quyết định dừng phát triển, dự kiến gỡ khỏi JDK 28.
6. [Java SE API — `Math.toIntExact(long)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html), [`BigDecimal`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html) và [`Double`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Double.html): các công cụ ổn định thay thế khi kiểm soát độ chính xác và giá trị biên.

> **Ghi nhớ:** Quy tắc về miền giá trị, signed zero, rounding và overflow vẫn rất hữu ích trong Java hiện đại. Ngược lại, **cú pháp primitive patterns là preview đang được rút**, nên chỉ dùng để đọc/kiểm thử Java 24; với mã cần phát triển hoặc nâng cấp, hãy biểu diễn hợp đồng chuyển đổi chính xác bằng Java chuẩn và kiểm thử đầy đủ các giá trị biên.
