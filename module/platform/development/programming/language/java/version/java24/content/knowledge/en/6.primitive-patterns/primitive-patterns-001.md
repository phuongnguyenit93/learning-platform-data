# JEP 488: Primitive Types in Patterns, instanceof, and switch (preview lần 2)

> **Phạm vi bài học — Pattern với kiểu nguyên thủy, Java 24.** JEP 488 mở rộng pattern matching để sử dụng các kiểu nguyên thủy trong `instanceof`, `record patterns` và `switch`; đồng thời cho phép các kiểu `long`, `float`, `double`, `boolean` làm selector của `switch`. Đây là **second preview trong JDK 24**, không phải tính năng chuẩn đã ổn định. Theo tài liệu Java 27 hiện có vào **29/11/2026**, khả năng này **vẫn là fifth preview (JEP 532)**. Vì JDK 24 non-LTS đã hết chu kỳ cập nhật phổ biến, các ví dụ JDK 24 dùng để học và tái hiện; khi xây dựng ứng dụng mới, chọn một JDK còn được hỗ trợ và kiểm tra lại trạng thái preview ở đúng phiên bản đích.

## 1. JEP 488 giải quyết vấn đề gì?

Trước khi có preview này, pattern matching trong `instanceof`, `switch` và `record` tập trung vào kiểu tham chiếu; các kiểu nguyên thủy chưa được hỗ trợ đồng đều. Khi muốn chuyển `int` sang `byte`, lập trình viên thường phải tự kiểm tra miền giá trị:

```java
int raw = 120;

if (raw >= Byte.MIN_VALUE && raw <= Byte.MAX_VALUE) {
    byte small = (byte) raw;
    System.out.println(small);
}
```

Việc ép kiểu `(byte) raw` đơn lẻ **không an toàn theo nghĩa giữ nguyên giá trị**: ví dụ `(byte) 130` cho kết quả `-126` thay vì báo lỗi. JEP 488 cho phép viết theo hướng kiểm tra và ràng buộc giá trị trong một bước:

```java
int raw = 120;

if (raw instanceof byte small) {
    System.out.println(small);
}
```

**Ý nghĩa:** khi điều kiện đúng, biến `small` là một giá trị `byte` mà quá trình chuyển đổi **không làm mất thông tin**. Nếu `raw = 130`, nhánh `if` sẽ không chạy.

JEP 488 không tạo thêm kiểu nguyên thủy mới; nó bổ sung các **ngữ cảnh kiểm tra giá trị** và quy tắc pattern matching. Những khả năng tiêu biểu:

| Khả năng | Ví dụ | Lợi ích |
| --- | --- | --- |
| Primitive type pattern | `value instanceof byte b` | Kiểm tra khả năng biểu diễn rồi gán biến có kiểu thích hợp |
| Type comparison với primitive | `value instanceof byte` | Kiểm tra chuyển đổi chính xác, **không tạo biến** |
| Record pattern với primitive | `point instanceof Point(byte x, byte y)` | Giải cấu trúc và kiểm tra từng component |
| `switch` selector mở rộng | `switch (longValue)`, `switch (flag)` | Phân nhánh trên `long`, `float`, `double`, `boolean` |
| Pattern và `when` guard | `case byte b when b >= 0 ->` | Kết hợp tính biểu diễn chính xác với điều kiện nghiệp vụ |

Các kiểu `byte`, `short`, `char`, `int`, `long`, `float`, `double`, `boolean` đều thuộc phạm vi thiết kế. Chuyển đổi liên quan `boolean` tuân theo kiểu `boolean`; không có phép ép `boolean` sang `int` như ở một số ngôn ngữ khác.

## 2. Quy tắc quyết định: *exact testing conversion*

Trong JEP 488, `instanceof` với primitive không hỏi “đối tượng có lớp là `byte` hay không?”. Giá trị primitive **không có runtime class identity** như đối tượng. Nó hỏi: **có thể chuyển giá trị từ kiểu nguồn sang kiểu đích một cách chính xác không?**

Phép kiểm tra có thể dùng những chuyển đổi như mở rộng/thu hẹp primitive, boxing/unboxing và các kết hợp được **testing context** cho phép. Việc tồn tại phép ép kiểu Java không đủ để một pattern khớp: **giá trị sau khi chuyển phải tương ứng chính xác với giá trị ban đầu** theo quy tắc đặc tả.

| Nguồn → đích | Giá trị ví dụ | Khớp? | Giải thích |
| --- | --- | --- | --- |
| `int` → `byte` | `127` | Có | Trong miền `[-128, 127]` |
| `int` → `byte` | `128` | Không | Ép kiểu thông thường sẽ đổi giá trị |
| `long` → `int` | `2_000_000_000L` | Có | Biểu diễn được chính xác |
| `long` → `int` | `3_000_000_000L` | Không | Vượt miền `int` |
| `int` → `double` | Mọi giá trị `int` | Có | Mở rộng `int` → `double` luôn chính xác |
| `int` → `float` | `16_777_216` | Có | Biểu diễn chính xác ở số mũ này |
| `int` → `float` | `16_777_217` | Không | `float` không biểu diễn được số nguyên đó |
| `double` → `int` | `42.0` | Có | Không có phần thập phân, trong miền đích |
| `double` → `int` | `42.5` | Không | Ép kiểu sẽ loại bỏ phần thập phân |
| `double` → `int` | `Double.NaN` | Không | NaN không phải số nguyên có thể chuyển chính xác |

Ví dụ kiểm tra ở runtime:

```java
int counter = 16_777_217;

System.out.println(counter instanceof float);   // false
System.out.println(counter instanceof double);  // true
```

**Đừng nhầm “widening” với “không mất thông tin”.** Trong Java, `int` → `float` thuộc nhóm widening primitive conversion, nhưng có thể mất độ chính xác. Với testing context, giá trị **cụ thể** quyết định kết quả. Ngược lại, một số phép chuyển đổi là **unconditionally exact**: compiler biết chắc mọi giá trị nguồn đều chuyển chính xác, chẳng hạn `int` → `long`, `int` → `double`, `float` → `double`.

### Vì sao khác với cast truyền thống?

```java
int input = 130;

// Biên dịch được; dữ liệu bị biến đổi, không có exception.
byte truncated = (byte) input;  // -126

// Kết quả false, không xảy ra nhánh chuyển đổi.
boolean safe = input instanceof byte;
```

`instanceof byte` chỉ kiểm tra và trả về boolean. `instanceof byte b` vừa kiểm tra vừa cung cấp **pattern variable** `b` trong phạm vi nhánh mà compiler chứng minh pattern đã khớp.

## 3. Ví dụ chạy được: kiểm tra vùng giá trị mà không cắt dữ liệu

Tạo **`PrimitivePatterns24.java`**:

```java
public class PrimitivePatterns24 {
    static void process(int input) {
        if (input instanceof byte small) {
            System.out.println(input + " -> byte hợp lệ: " + small);
        } else {
            System.out.println(input + " -> ngoài miền byte");
        }
    }

    public static void main(String[] args) {
        process(127);
        process(128);
        process(-128);
        process(-129);
    }
}
```

Trên JDK 24 (preview):

```sh
javac --enable-preview --release 24 PrimitivePatterns24.java
java --enable-preview PrimitivePatterns24
```

Kết quả:

```text
127 -> byte hợp lệ: 127
128 -> ngoài miền byte
-128 -> byte hợp lệ: -128
-129 -> ngoài miền byte
```

Nếu bỏ `--enable-preview` ở bước compile trên **JDK 24**, mã dùng primitive pattern sẽ không được chấp nhận. Nếu biên dịch ra class phụ thuộc preview, bước chạy trên JDK 24 cũng cần `java --enable-preview`.

Chỉ nên dựa vào biến `small` **trong nhánh đã khớp**. Ngoài nhánh đó, compiler không đảm bảo biến pattern có giá trị.

## 4. `instanceof` và `record patterns` với các component nguyên thủy

Record pattern đã là tính năng chuẩn từ Java 21 (**JEP 440**). Phần **mới ở JEP 488** là pattern thành phần có **kiểu nguyên thủy khác kiểu component khai báo** và được đối chiếu bằng exact testing conversion.

```java
public class ReadingDemo {
    record Reading(int channel, long timestamp) {}

    static void inspect(Reading r) {
        if (r instanceof Reading(byte channel, long time)) {
            System.out.println("Kênh byte: " + channel + ", lúc " + time);
        } else {
            System.out.println("Mã kênh vượt miền byte");
        }
    }

    public static void main(String[] args) {
        inspect(new Reading(42, 1000L));
        inspect(new Reading(300, 1001L));
    }
}
```

Lệnh biên dịch/chạy tương tự:

```sh
javac --enable-preview --release 24 ReadingDemo.java
java --enable-preview ReadingDemo
```

Kết quả:

```text
Kênh byte: 42, lúc 1000
Mã kênh vượt miền byte
```

Một record pattern chỉ khớp khi **record phù hợp và tất cả component pattern khớp**. Trong ví dụ, `channel` có kiểu khai báo `int`, pattern `byte channel` kiểm tra giá trị 42/300; `long time` lấy giá trị `long` nguyên vẹn.

Nếu chỉ cần lấy ra đúng kiểu đã khai báo, có thể dùng:

```java
if (r instanceof Reading(var channel, var time)) {
    // channel được suy luận là int, time là long.
    System.out.println(channel + ":" + time);
}
```

Phân biệt: **`var` không tự kiểm tra khả năng biểu diễn `int` thành `byte`**. Khi quy tắc nghiệp vụ yêu cầu một miền nhỏ hơn, hãy dùng pattern `byte` và xử lý nhánh không khớp.

## 5. `switch` mở rộng cho `long`, `float`, `double`, `boolean`

JEP 488 mở rộng **kiểu selector** của `switch`. Trước đó, các kiểu nguyên thủy được dùng trực tiếp làm selector là `byte`, `short`, `char`, `int`; với preview này có thể chọn thêm `long`, `float`, `double`, `boolean` (và các kiểu wrapper tương ứng).

### Ví dụ `long` và `boolean`

```java
public class PrimitiveSwitchDemo {
    static String categorize(long amount) {
        return switch (amount) {
            case 0L -> "Không có giao dịch";
            case long n when n > 0L -> "Giá trị dương: " + n;
            case long n -> "Giá trị âm: " + n;
        };
    }

    static String permission(boolean allowed) {
        return switch (allowed) {
            case true -> "Cho phép";
            case false -> "Từ chối";
        };
    }

    public static void main(String[] args) {
        System.out.println(categorize(50L));
        System.out.println(categorize(-1L));
        System.out.println(permission(true));
    }
}
```

Trên JDK 24:

```sh
javac --enable-preview --release 24 PrimitiveSwitchDemo.java
java --enable-preview PrimitiveSwitchDemo
```

Kết quả:

```text
Giá trị dương: 50
Giá trị âm: -1
Cho phép
```

Ở đây `case long n` là pattern **không điều kiện**, bao phủ tất cả giá trị `long` còn lại. Với `boolean`, hai case `true`/`false` đã bao phủ mọi giá trị nên không bắt buộc thêm `default`.

### Ví dụ `double` với guard

```java
static String describeScore(double score) {
    return switch (score) {
        case 0.0d -> "Bằng 0";
        case double d when d > 0.0d && d <= 10.0d -> "Trong miền 0–10";
        case double d -> "Ngoài miền hoặc giá trị đặc biệt";
    };
}
```

`case double d` cuối cùng khớp với các giá trị `double` còn lại, bao gồm những trường hợp không thỏa guard. Viết `switch` với floating-point cần **test kỹ NaN, infinity, dấu của zero và cách biểu diễn số**; không giả định tính tương đương thập phân hay so sánh `==` trong mọi trường hợp.

**Case constant phải tương thích selector:** ví dụ `switch(floatValue)` dùng `case 1.0f`, còn `case 1` có thể bị compiler từ chối vì literal `int` không cùng kiểu với selector `float` theo quy tắc case constant. Đừng dựa vào chuyển kiểu ngầm như ở biểu thức số học thông thường.

## 6. Độ bao phủ (*exhaustiveness*) và thứ tự case (*dominance*)

Các quy tắc pattern trong `switch` giúp phát hiện thiếu nhánh hoặc nhánh không thể chạy ngay ở compile time.

### Case thu hẹp cần fallback

```java
static String classify(int value) {
    return switch (value) {
        case byte b -> "Trong miền byte: " + b;
        case int i -> "Ngoài miền byte: " + i;
    };
}
```

Pattern `byte b` chỉ nhận những giá trị `int` chuyển thành `byte` không mất dữ liệu. Pattern `int i` khớp mọi giá trị `int` còn lại, vì vậy cả biểu thức `switch` là **exhaustive**.

Nếu bỏ `case int i` mà không có `default`, `switch expression` sẽ bị báo lỗi do **không bao phủ mọi giá trị `int`**.

### Thứ tự rộng trước hẹp có thể khiến code không biên dịch

```java
// Ví dụ SAI, dùng để minh họa lỗi dominance.
static String wrong(int value) {
    return switch (value) {
        case int i -> "Tất cả int";
        case byte b -> "Không bao giờ tới"; // dominated
    };
}
```

Compiler nhận biết `case int i` đã bao phủ mọi giá trị phù hợp `case byte b`. Cách sửa là đặt case **hẹp trước, rộng sau**, hoặc dùng guard nếu cần phân nhánh thêm.

### `when` guard kiểm tra nghiệp vụ

```java
static String classifyPositiveByte(int value) {
    return switch (value) {
        case byte b when b >= 0 -> "Byte không âm: " + b;
        case byte b -> "Byte âm: " + b;
        case int i -> "Không nằm trong miền byte: " + i;
    };
}
```

Thứ tự trên có ý nghĩa: guard đầu chỉ xét giá trị `byte` không âm; pattern thứ hai xử lý `byte` âm; pattern cuối cùng nhận mọi `int` còn lại.

**Điểm khác nhau:** `case byte b` kiểm tra **khả năng chuyển đổi chính xác**; `when b >= 0` kiểm tra **điều kiện nghiệp vụ sau khi pattern khớp**. Guard là một biểu thức `boolean`, không làm phép chuyển đổi primitive trở nên an toàn hơn.

### `switch` trên `float` và exhaustiveness

```java
static String inspectFloat(float value) {
    return switch (value) {
        case int i -> "Biểu diễn chính xác bằng int: " + i;
        case double d -> "Giữ được chính xác bằng double: " + d;
    };
}
```

Không phải mọi `float` đều chuyển chính xác sang `int`; nhưng **mọi `float` chuyển chính xác sang `double`**, nên case thứ hai đủ làm fallback. Nếu chỉ có `case int i`, `switch expression` không exhaustive. Đây là ví dụ cho **unconditionally exact conversion**: compiler biết `float` → `double` luôn an toàn, không phải kiểm tra từng giá trị.

## 7. Phân biệt cú pháp preview với các tính năng đã chuẩn

JEP 488 **không bao gồm** toàn bộ pattern matching của Java. Một số tính năng có liên quan đã được chuẩn hóa trước Java 24, nên **không cần bật preview chỉ để dùng chúng**.

| Kỹ thuật | Trạng thái |
| --- | --- |
| `instanceof String s` và type pattern với **reference type** | Tính năng chuẩn từ Java 16 (**JEP 394**) |
| `switch` pattern với reference type, ví dụ `case String s ->` | Chuẩn từ Java 21 (**JEP 441**) |
| Record pattern với kiểu component không cần quy tắc primitive testing mới | Chuẩn từ Java 21 (**JEP 440**) |
| `instanceof byte b`, primitive patterns, selector `long/float/double/boolean` | **Preview trong Java 24 (JEP 488)**, tiếp tục **preview trong Java 27 (JEP 532)** |
| Stream Gatherers (**JEP 485**) và Class-File API (**JEP 484**) | Đã final trong Java 24, **không phải** một phần của JEP 488 |

Virtual threads, AOT Class Loading & Linking và mật mã hậu lượng tử là những khả năng khác của JDK 24; việc sử dụng chúng **không tự động kích hoạt** primitive patterns. Trạng thái của mỗi API hoặc cơ chế JVM phải được kiểm tra riêng.

## 8. Bật preview đúng phiên bản khi biên dịch, chạy và kiểm thử

### Tái hiện đúng JDK 24

```sh
java --version
javac --version

javac --enable-preview --release 24 PrimitivePatterns24.java
java --enable-preview PrimitivePatterns24
```

Yêu cầu: `java` và `javac` thực sự là **JDK 24**. Để xem cảnh báo chi tiết hơn:

```sh
javac --enable-preview --release 24 -Xlint:preview PrimitivePatterns24.java
```

Để chứng minh đây là preview của Java 24, thử **có chủ đích** bước compile không bật preview:

```sh
javac --release 24 PrimitivePatterns24.java
```

Lệnh này được kỳ vọng **không biên dịch thành công** khi mã dùng JEP 488. Cờ `--release 24` chỉ xác định phiên bản đích, **không bật preview**.

Một số `.class` chứa preview của Java 24 được đánh dấu class-file **major 68, minor 65535**. Những class preview này chỉ được chạy bằng **JDK 24 với preview được bật**; không chuyển thẳng bytecode preview đó sang JDK 25+.

### Biên dịch lại trên JDK 27 nếu cần nghiên cứu phiên bản preview hiện hành

Theo Oracle Java 27, primitive patterns vẫn là **JEP 532 (Fifth Preview)**. Sau khi đặt compiler và runtime thực sự ở **JDK 27**, cấu hình sẽ là:

```sh
javac --enable-preview --release 27 PrimitivePatterns24.java
java --enable-preview PrimitivePatterns24
```

Đây là **biên dịch lại mã nguồn**, không phải chạy lại class đã biên dịch dưới JDK 24. Khi chuyển phiên bản, đối chiếu đặc tả và kết quả kiểm thử thay vì mặc định mọi thay đổi preview giữ nguyên hành vi.

Các lệnh `javac --enable-preview --release 24` **không thể dùng để yêu cầu compiler JDK 27 biên dịch preview cũ của Java 24**: preview chỉ được cho phép trên release **hiện tại của chính compiler**. Ngược lại, JDK 24 cũng không hỗ trợ `--release 27`.

### Cấu hình ở nhiều nơi

| Nơi thực thi | Điều cần xác minh |
| --- | --- |
| IDE | Project SDK/JDK đúng phiên bản; language level preview; VM arguments `--enable-preview` |
| Maven/Gradle | Tùy chọn compiler **và** JVM chạy test được bật; toolchain tương ứng |
| CI | Ghim JDK/vendor/build, in `java --version` và `javac --version`, chạy positive/negative tests |
| Chạy JAR | `java --enable-preview -jar app.jar` với **JDK cùng release** |
| Container | Base image/JDK đúng phiên bản; `--enable-preview` có trong entrypoint JVM |
| Nâng cấp | Clean build từ mã nguồn trên JDK đích, kiểm thử class/API/semantics, xác nhận trạng thái JEP mới |

Ví dụ: trong Maven, cấu hình `maven.compiler.release=24` và `maven.compiler.enablePreview=true` giải quyết phía compiler khi plugin hỗ trợ; JVM chạy Surefire/Failsafe cũng cần `--enable-preview` nếu nạp class preview. Với Gradle, thông thường phải thêm `--enable-preview` vào `JavaCompile` và `Test`/`JavaExec`. Đừng chỉ sửa tùy chọn editor mà bỏ sót quá trình kiểm thử hoặc runtime.

## 9. Tránh lỗi chuyển đổi số khi xử lý dữ liệu thật

Primitive patterns hữu ích khi biến đổi dữ liệu ràng buộc miền giá trị: ID thiết bị nhỏ, trường giao thức nhị phân, bộ giải mã, dữ liệu thống kê, các record mang dữ liệu số. Nhưng **pattern không thay thế kiểm tra miền nghiệp vụ**.

Ví dụ, giá trị 120 chuyển chính xác thành `byte`, nhưng vẫn có thể không hợp lệ nếu thiết bị chỉ cho phép mã kênh `0..63`:

```java
static boolean validChannel(int raw) {
    return raw instanceof byte b && b >= 0 && b <= 63;
}
```

Mã này kiểm tra cả **tính toàn vẹn khi chuyển kiểu** lẫn **ràng buộc nghiệp vụ**. Với float/double, cần kiểm thử thêm `NaN`, các giá trị vô cực, số rất lớn/nhỏ và các sai khác biểu diễn nhị phân.

Khi phải hỗ trợ một JDK **không có primitive patterns** hoặc không muốn phụ thuộc preview, các cơ chế **chuẩn và còn được dùng** là lựa chọn phù hợp:

```java
static boolean fitsByte(int raw) {
    return raw >= Byte.MIN_VALUE && raw <= Byte.MAX_VALUE;
}

static int checkedLongToInt(long raw) {
    return Math.toIntExact(raw); // ArithmeticException nếu vượt miền int
}
```

Không thay kiểm tra chính xác bằng cast trần; cast nguyên thủy có thể làm mất dữ liệu **mà không báo lỗi**. `Math.toIntExact` kiểm tra được chuyển đổi `long` → `int`, nhưng không phải giải pháp thay thế tổng quát cho mọi cặp kiểu (đặc biệt với `float/double`).

## 10. Ma trận kiểm thử khuyến nghị

Tối thiểu cần các ca sau khi sử dụng JEP 488 trong môi trường preview:

| Nhóm | Dữ liệu test | Điều cần xác minh |
| --- | --- | --- |
| Biên của `byte` | `-129, -128, 127, 128` | Chỉ `[-128,127]` khớp `byte` |
| Biên của `int` từ `long` | `Integer.MIN_VALUE`, `Integer.MAX_VALUE`, hai giá trị ngoài miền | Không bị wrap khi dùng pattern |
| Độ chính xác float | `16_777_216`, `16_777_217` từ `int` | Chỉ giá trị đầu khớp `float` |
| Số thực sang số nguyên | `42.0, 42.5, NaN` | Chỉ giá trị nguyên trong miền khớp `int` |
| Floating đặc biệt | `NaN`, `+Infinity`, `-Infinity`, `+0.0`, `-0.0` | Quy tắc matching và định dạng kết quả đúng đặc tả JDK |
| `switch` | Case hẹp/rộng, guard đúng/sai, `boolean` hai giá trị | Exhaustiveness/dominance, thứ tự nhánh |
| Preview flags | Bỏ cờ ở compile hoặc run | Thất bại có kiểm soát trên JDK target |
| Migration | Compile lại với JDK 27 khi dùng primitive preview | So sánh hành vi, lint, warning và API |

Đối với dự án thực, cần kiểm tra thêm những dữ liệu không tin cậy, tính toàn vẹn của phép chuyển kiểu và môi trường JDK production, thay vì chỉ quan sát ví dụ trên terminal.

## 11. Lộ trình JEP và lựa chọn triển khai đến cuối năm 2026

| Phiên bản | JEP | Tình trạng |
| --- | --- | --- |
| **Java 23** | **JEP 455** | Preview lần 1 |
| **Java 24** | **JEP 488** | **Preview lần 2**, không có thay đổi đáng kể so với lần 1 |
| **Java 25 LTS** | **JEP 507** | Preview lần 3 |
| **Java 26** | **JEP 530** | Preview lần 4 |
| **Java 27** | **JEP 532** | **Preview lần 5**, chưa final |

Bảng là **lịch sử trạng thái của một tính năng**; không phải lý do chọn nhánh JDK không còn được bảo trì. Khi cần phát triển ổn định:

1. **Xác minh nhu cầu:** Có thực sự cần cú pháp primitive pattern không, hay có thể dùng validation chuẩn?
2. **Chọn release còn nhận bản vá:** ví dụ JDK 25 LTS cùng bản phân phối có chính sách cập nhật phù hợp.
3. **Chấp nhận rủi ro preview có chủ đích:** ghi rõ JEP, phiên bản, cờ JVM/compiler và phương án bỏ phụ thuộc preview nếu đặc tả đổi.
4. **Biên dịch lại khi nâng cấp:** giữ bài test về exact conversions, coverage, dominance và số thực đặc biệt.
5. **Không cam kết API/cú pháp preview là bất biến:** một release sau có thể đổi yêu cầu hoặc hoàn thiện khác với bản trước.

**Kết luận kỹ thuật:** JEP 488 làm việc với primitive an toàn và diễn đạt ý định rõ hơn, nhất là khi biến đổi dữ liệu số. Tuy nhiên, tính hữu ích của ý tưởng **không đồng nghĩa với tính ổn định của cú pháp**. Quy trình triển khai phải phân biệt chuẩn Java SE với preview phụ thuộc JDK, đồng thời tránh cố định hệ thống mới vào JDK 24 đã hết vòng bảo trì thông thường.

## Tài liệu tham khảo chính thức

- [JEP 488 — Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://openjdk.org/jeps/488) — mục tiêu và phạm vi Java 24.
- [Java SE 24 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html) — xác nhận trạng thái **second preview**, không đổi đáng kể từ Java 23.
- [Java SE 24 — Primitive Types in Patterns, instanceof, and switch: Preview JLS](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — exact testing conversions, dominance, exhaustiveness và `instanceof`.
- [Java SE 24 — Type Patterns](https://docs.oracle.com/en/java/javase/24/language/type-patterns.html) — type pattern primitive, ví dụ `float`/`double`/`int`.
- [Java SE 24 — Record Patterns](https://docs.oracle.com/en/java/javase/24/language/record-patterns.html) — primitive component patterns.
- [Java SE 24 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html) — so sánh cast không an toàn và exact test.
- [Java SE 24 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html) — selector `long`/`float`/`double`/`boolean`, case labels.
- [Java SE 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html) — các cờ bật preview của compiler/launcher.
- [Java SE 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) — JEP 507/530/532 và trạng thái mới hơn.
- [Java SE 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) — xác nhận tính năng vẫn preview.
- [JEP 532 — Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532) — cập nhật cho Java 27.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — vòng đời LTS/non-LTS để chọn bản JDK được cập nhật.
