# Xây dựng bộ phân loại dữ liệu số bằng primitive pattern

> **Chương:** Pattern với kiểu nguyên thủy — **JAVA_VERSION_JAVA24**. Bài thực hành xây dựng bộ phân loại số dựa trên khả năng chuyển đổi chính xác của giá trị sang `byte`, `short`, `int` và `long`, kết hợp `instanceof`, `switch` và điều kiện `when`. Đây là một trường hợp cụ thể để đánh giá tính năng ngôn ngữ khi nâng cấp JDK, bên cạnh các chủ đề khác của Java 24 như Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử.

**Lưu ý trạng thái đến tháng 11/2026:** Primitive types in patterns, `instanceof`, and `switch` vẫn là **tính năng preview**, kể cả ở Java 27. Nó không trở thành tính năng chuẩn ở Java 25 giống một số tính năng khác của Java 24. Bài dùng ví dụ tương thích về ý tưởng với các vòng preview, chỉ ra cờ chạy của từng phiên bản và cung cấp một lựa chọn bằng cú pháp Java ổn định cho hệ thống không bật preview.

## 1. Mục tiêu và tình huống thực tế

Giả sử bạn nhận dữ liệu đo lường, kết quả tính toán hoặc giá trị đã parse từ tệp. Bạn cần trả lời hai câu hỏi khác nhau:

1. **Giá trị nguyên có thể được lưu không mất dữ liệu bằng kiểu nguyên nhỏ nhất nào?** Ví dụ `127` vừa `byte` nhưng `128` cần ít nhất `short`; `2_147_483_648L` cần `long`.
2. **Giá trị dấu phẩy động có phải số nguyên biểu diễn chính xác được bằng một kiểu nguyên nào không?** Ví dụ `8.0d` có thể biểu diễn bằng `byte`, còn `8.5d` không phải số nguyên; `NaN` và vô cực cần xử lý riêng.

Primitive patterns cho phép biểu đạt hai câu hỏi này bằng **kiểm tra chuyển đổi có bảo toàn thông tin**, không cần ép kiểu rồi hy vọng kết quả còn đúng.

**Kết quả học tập:** Sau bài này, bạn sẽ phân biệt được kiểu lưu trữ của biểu thức với phạm vi giá trị có thể biểu diễn, hiểu kiểm tra `instanceof` có biến pattern, viết `switch` có `when` theo thứ tự đúng, xử lý tình huống đặc biệt của `double`, kiểm thử các ranh giới và lựa chọn giữa code preview và code Java ổn định.

## 2. Phân biệt pattern với phép ép kiểu thông thường

Trong Java truyền thống, bạn có thể viết:

~~~java
long value = 128L;
byte narrowed = (byte) value;
System.out.println(narrowed); // -128: mất thông tin
~~~

Giá trị gốc `128` vượt phạm vi `byte` (`-128` đến `127`). Phép cast `(byte)` vẫn thực hiện nhưng làm mất dữ liệu. Để kiểm tra an toàn trước khi cast, có thể viết:

~~~java
long value = 128L;

if (value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE) {
    byte narrowed = (byte) value;
    System.out.println(narrowed);
} else {
    System.out.println("Không vừa byte");
}
~~~

Với primitive pattern, phép kiểm tra và ràng buộc biến đi cùng nhau:

~~~java
long value = 128L;

if (value instanceof byte b) {
    System.out.println("Vừa byte: " + b);
} else {
    System.out.println("Không vừa byte");
}
~~~

Đoạn thứ ba **chỉ biên dịch khi bật preview** trên JDK 24–27. `value instanceof byte b` hỏi liệu giá trị `long` có thể chuyển sang `byte` **chính xác** hay không; nếu có, nó tạo biến pattern `b` đã mang giá trị chuyển đổi. Với `128L`, kết quả là false và nhánh `else` chạy.

| Cú pháp | Ý nghĩa |
|---|---|
| `(byte) value` | Ép kiểu; có thể cắt bớt dữ liệu, không tự báo giá trị nằm ngoài phạm vi. |
| `value instanceof byte` | Kiểm tra có thể chuyển an toàn sang `byte` hay không; không tạo biến `byte`. |
| `value instanceof byte b` | Kiểm tra và khai báo biến pattern `b` nếu khớp. |
| `case byte b -> ...` | Trong `switch`, thử pattern `byte b` để chọn nhánh. |
| `case byte b when b < 0 -> ...` | Chỉ chọn nhánh khi pattern khớp **và** điều kiện guard đúng. |

**Điểm dễ nhầm:** `instanceof byte` trong ví dụ này **không hỏi biến ban đầu được khai báo bằng kiểu `byte`**. Biến vẫn là `long`; câu hỏi là **giá trị cụ thể** của nó có thể biểu diễn chính xác trong `byte` hay không. <u>Khái niệm này gọi là *testing conversion* và *exactness*</u> trong đặc tả Java.

## 3. Chuẩn bị môi trường theo đúng phiên bản

Kiểm tra cả trình biên dịch và runtime:

~~~shell
java --version
javac --version
~~~

| JDK | JEP và trạng thái | Cách biên dịch mã dùng primitive pattern | Cách chạy class đã biên dịch |
|---|---|---|---|
| **24** | JEP 488 — **Second Preview** | `javac --enable-preview --release 24 NumericClassifier.java` | `java --enable-preview NumericClassifier` |
| **25** | JEP 507 — **Third Preview** | `javac --enable-preview --release 25 NumericClassifier.java` | `java --enable-preview NumericClassifier` |
| **26** | JEP 530 — **Fourth Preview** | `javac --enable-preview --release 26 NumericClassifier.java` | `java --enable-preview NumericClassifier` |
| **27** | JEP 532 — **Fifth Preview** | `javac --enable-preview --release 27 NumericClassifier.java` | `java --enable-preview NumericClassifier` |

Đây là các mốc đã được Oracle công bố đến thời điểm viết. Java 26 điều chỉnh một số quy tắc về *unconditionally exact conversions* và kiểm tra *dominance*, còn Java 27 tiếp tục preview mà không có thay đổi ngữ nghĩa mới đáng kể theo bản đặc tả preview. Vì thiết kế preview còn có thể thay đổi, hãy **kiểm thử lại khi đổi JDK** thay vì giả định tất cả mã pattern cũ sẽ mãi tương thích.

Có thể chạy trực tiếp tệp mã nguồn, không sinh `.class` cạnh mã:

~~~shell
# Chạy đúng trên JDK 24
java --enable-preview --source 24 NumericClassifier.java
~~~

~~~shell
# Ví dụ nếu đang chạy JDK 27
java --enable-preview --source 27 NumericClassifier.java
~~~

Tùy chọn `--enable-preview` phải có trong **cả quá trình biên dịch và khởi chạy class sử dụng preview**. Tham số `--release` hoặc `--source` phải phù hợp với **phiên bản JDK hiện dùng** khi bật preview; không thể dùng compiler JDK 27 với `--enable-preview --release 24` để chạy lại chính preview của Java 24. Nếu chỉ có JDK 21 LTS hoặc bản không hỗ trợ primitive patterns, hãy dùng phương án ổn định tại phần 9.

## 4. Thiết kế bộ phân loại theo khả năng biểu diễn

Bộ phân loại có **hai đầu vào riêng biệt**:

- `classify(long value)`: biết dữ liệu là số nguyên 64-bit, cần tìm kiểu nguyên **nhỏ nhất** chứa được giá trị.
- `classify(double value)`: kiểm tra một giá trị dấu phẩy động **đang có** có thể chuyển chính xác sang kiểu nguyên nào; nếu không thì phân loại đặc biệt.

Các mức nguyên có phạm vi:

| Kiểu | Số bit | Phạm vi |
|---|---:|---|
| `byte` | 8 | `-128` đến `127` |
| `short` | 16 | `-32_768` đến `32_767` |
| `int` | 32 | `-2_147_483_648` đến `2_147_483_647` |
| `long` | 64 | `-9_223_372_036_854_775_808` đến `9_223_372_036_854_775_807` |

Chúng ta sẽ thử từ kiểu **hẹp nhất** đến **rộng nhất**. Đây là điều kiện thiết yếu: một giá trị nhỏ như `12` vừa nhiều kiểu; nếu đặt nhánh `case long l` lên trước, nhánh rộng này có thể bắt mọi giá trị `long` và làm các nhánh phía sau **không bao giờ được chọn**, khiến compiler báo lỗi *dominated case label*.

~~~mermaid
flowchart TD
    A["Giá trị long/double"] --> B{"Giá trị đặc biệt?<br/>(chỉ với double)"}
    B -->|"NaN / ±Infinity / -0.0"| X["Phân loại riêng"]
    B -->|"Không"| C{"Chuyển sang byte<br/>chính xác?"}
    C -->|"Có"| D["Nhóm byte"]
    C -->|"Không"| E{"Chuyển sang short<br/>chính xác?"}
    E -->|"Có"| F["Nhóm short"]
    E -->|"Không"| G{"Chuyển sang int<br/>chính xác?"}
    G -->|"Có"| H["Nhóm int"]
    G -->|"Không"| I{"Chuyển sang long<br/>chính xác?"}
    I -->|"Có"| J["Nhóm long"]
    I -->|"Không"| K["Giữ double:<br/>phân số hoặc ngoài long"]
~~~

**Bản chất thuật toán:** Chúng ta đang **phân nhóm theo khả năng chuyển đổi không mất thông tin**, không suy đoán kiểu ban đầu của dữ liệu từ tệp. `8L`, `8.0d` và một biểu thức có kiểu `byte` đều có thể được xếp vào nhóm “vừa `byte`”, dù nguồn gốc và kiểu compile-time của chúng khác nhau.

## 5. Cài đặt hoàn chỉnh: NumericClassifier.java

Tạo tệp **`NumericClassifier.java`** dưới đây. Các phương thức dùng lớp có tên, `public static void main(String[] args)` chuẩn; **chỉ phần primitive pattern trong `instanceof`/`switch` là preview**.

~~~java
public class NumericClassifier {

    // Phân nhóm số nguyên theo kiểu có thể chứa giá trị mà không mất dữ liệu.
    static String classify(long value) {
        return switch (value) {
            case byte b when b < 0 -> "byte âm: " + b;
            case byte b -> "byte không âm: " + b;
            case short s -> "short: " + s;
            case int i -> "int: " + i;
            case long l -> "long: " + l;
        };
    }

    // Phân nhóm số double đang tồn tại theo chuyển đổi chính xác.
    static String classify(double value) {
        return switch (value) {
            case double d when Double.isNaN(d) ->
                    "NaN";
            case double d when Double.isInfinite(d) ->
                    d > 0 ? "+Infinity" : "-Infinity";
            case double d when Double.doubleToRawLongBits(d)
                    == Long.MIN_VALUE ->
                    "âm không (-0.0)";

            case byte b when b < 0 -> "byte âm: " + b;
            case byte b -> "byte không âm: " + b;
            case short s -> "short: " + s;
            case int i -> "int: " + i;
            case long l -> "long: " + l;

            case double d -> "không vừa kiểu nguyên: " + d;
        };
    }

    public static void main(String[] args) {
        long[] integers = {
            -129L, -128L, -1L, 0L, 127L, 128L,
            32_767L, 32_768L, 2_147_483_647L, 2_147_483_648L
        };

        System.out.println("=== Giá trị long ===");
        for (long value : integers) {
            System.out.println(value + " => " + classify(value));
        }

        double[] decimals = {
            8.0d, 8.5d, -0.0d, Double.NaN,
            Double.POSITIVE_INFINITY, 1.0e20d
        };

        System.out.println("=== Giá trị double ===");
        for (double value : decimals) {
            System.out.println(value + " => " + classify(value));
        }
    }
}
~~~

### Vì sao chương trình có hai hàm `classify`?

Trong Java, **overload** phân biệt chữ ký theo kiểu tham số:

- `classify(128L)` chọn `classify(long)`, làm việc với mọi giá trị nguyên 64-bit, không chuyển sang `double`.
- `classify(8.5d)` chọn `classify(double)`; kiểu `double` có thể biểu diễn phần phân số và những giá trị đặc biệt `NaN`, `Infinity`.

Nếu ép mọi `long` sang `double` trước khi phân loại, các số nguyên lớn (ví dụ lớn hơn `2^53`) có thể bị làm tròn ngay từ bước đầu vào. Thiết kế này cố ý **giữ nguyên kiểu đầu vào** của từng nhóm để tránh việc làm mất dữ liệu trước khi primitive patterns có cơ hội kiểm tra.

### Đầu ra cần quan sát

| Giá trị nhập | Nhánh được chọn | Lý do |
|---|---|---|
| `-129L` | `short` | Không vừa `byte`; vừa `short`. |
| `-128L` | `byte b when b < 0` | Vừa `byte` và âm. |
| `0L` | `byte b` | Vừa `byte`, không âm. |
| `127L` | `byte b` | Cận trên của `byte`. |
| `128L` | `short s` | Vượt cận trên `byte`. |
| `32_768L` | `int i` | Vượt `short`. |
| `2_147_483_648L` | `long l` | Vượt `int`. |
| `8.0d` | `byte b` | `8.0` biểu diễn chính xác thành số nguyên `8`. |
| `8.5d` | `double d` cuối cùng | Phần phân số không thể chuyển chính xác sang các kiểu nguyên. |
| `-0.0d` | `double d` với guard kiểm tra bit | Cần bảo toàn dấu của số không âm kiểu floating-point. |
| `Double.NaN` | `double d when Double.isNaN(d)` | `NaN` không phải giá trị số hữu hạn. |
| `Double.POSITIVE_INFINITY` | `double d when Double.isInfinite(d)` | Vô cực không chuyển chính xác sang kiểu nguyên. |
| `1.0e20d` | `double d` cuối cùng | Vượt phạm vi `long`. |

**Ý nghĩa của kết quả:** Chương trình phân loại *giá trị đầu vào hiện có*; nó không lưu bytecode riêng cho từng nhóm và không tự “thu hẹp” biến gốc trong bộ nhớ. Biến `value` vẫn có kiểu khai báo `long` hoặc `double`. Chỉ biến pattern `b`, `s`, `i` hoặc `l` có kiểu được biểu thị trong nhánh đã chọn.

## 6. Phân tích primitive patterns và thứ tự case

Xét đoạn:

~~~java
return switch (value) {
    case byte b when b < 0 -> "byte âm";
    case byte b -> "byte không âm";
    case short s -> "short";
    case int i -> "int";
    case long l -> "long";
};
~~~

Với `long value = 125L`:

1. `case byte b when b < 0`: chuyển sang `byte` chính xác nhưng guard **sai**, tiếp tục thử nhánh sau.
2. `case byte b`: chuyển chính xác, nhánh này khớp và kết thúc `switch`.
3. `short`/`int`/`long` không còn được xét.

Với `long value = 128L`, hai nhánh `byte` không khớp; `case short s` nhận giá trị. Với `Long.MAX_VALUE`, chỉ nhánh `case long l` khớp.

**Quy tắc dominance:** Một nhánh unguarded rộng hơn đặt trước có thể bao phủ một nhánh hẹp hơn về sau:

~~~java
// SAI: ví dụ cố ý không biên dịch
static String wrong(long value) {
    return switch (value) {
        case long l -> "long";
        case byte b -> "byte"; // nhánh bị case long chi phối
    };
}
~~~

Compiler phát hiện lỗi thay vì để lại nhánh chết. Một guard như `when b < 0` làm tập giá trị khớp **hẹp hơn**; do đó có thể đặt nhánh `case byte b` ngay sau nó.

### Tại sao không đặt `case double d` lên đầu?

Đối với selector `double`, pattern `case double d` có thể nhận mọi giá trị `double`, nên sẽ che toàn bộ các nhánh còn lại nếu đặt **không có guard** ở đầu. Ta chỉ dùng nó ở đầu với `when` để nhận diện `NaN`, vô cực và `-0.0`; nhánh `case double d` **không có guard** được đặt ở cuối để bảo đảm `switch` bao phủ mọi giá trị.

Cách sắp xếp từ **trường hợp đặc biệt** → **kiểu nguyên hẹp** → **kiểu nguyên rộng** → **fallback kiểu double** giúp mã dễ kiểm chứng và hạn chế lỗi dominance trong các vòng preview tiếp theo.

## 7. Exactness: chuyển đổi an toàn với double

Việc Java cho phép viết `doubleValue instanceof int i` **không** có nghĩa là mọi `double` chuyển thành `int` an toàn.

~~~java
double a = 42.0d;
double b = 42.5d;
double c = 1.0e20d;

System.out.println(a instanceof int); // true
System.out.println(b instanceof int); // false
System.out.println(c instanceof int); // false

if (a instanceof int i) {
    System.out.println("Giá trị nguyên: " + i);
}
~~~

Trong ngữ cảnh kiểm tra, Java xem một phép chuyển đổi là **exact** với giá trị cụ thể khi không làm mất thông tin. Khi pattern khớp, biến `i` được tạo với kiểu `int` và giá trị đã chuyển đổi an toàn.

Trái lại, cast thủ công vẫn có thể mất dữ liệu:

~~~java
System.out.println((int) 42.5d);  // 42: mất phần phân số
System.out.println((int) 1.0e20d); // 2147483647: bão hòa tại int max
~~~

Không dùng kết quả cast để suy luận rằng dữ liệu ban đầu chắc chắn phù hợp với kiểu đích.

### Phân biệt exact theo giá trị với exact vô điều kiện

- **Exact theo giá trị:** `long -> byte` chỉ an toàn khi giá trị nằm trong phạm vi `byte`; `double -> int` chỉ phù hợp với các giá trị có thể chuyển chính xác.
- **Unconditionally exact:** chuyển đổi có thể bảo toàn mọi giá trị của kiểu nguồn, ví dụ `byte -> short`, `int -> long` và `float -> double`. Một pattern tương ứng có thể dùng làm nhánh bao phủ toàn bộ giá trị nguồn.
- Các quy tắc *unconditionally exact* và *dominance* đã được tinh chỉnh trong vòng preview Java 26. Khi so sánh nhiều JDK, phải dùng compiler của từng JDK và không chỉ dựa vào trực giác về thứ tự kiểu.

### `NaN`, vô cực và số không có dấu

Các giá trị `Double.NaN`, `Double.POSITIVE_INFINITY` và `Double.NEGATIVE_INFINITY` không phải số nguyên hữu hạn. Java có cả `+0.0d` và `-0.0d`; phép so sánh `-0.0d == 0.0d` trả `true`, nên không thể chỉ so sánh với `0` nếu ứng dụng cần phân biệt dấu.

Trong chương trình, `Double.doubleToRawLongBits(d) == Long.MIN_VALUE` nhận diện chính xác bit pattern IEEE 754 của `-0.0d`. Đây là chi tiết có giá trị với tính toán số, không phải yêu cầu phổ biến của mọi bộ phân loại. Nếu dữ liệu đầu vào không cần phân biệt hai loại zero, bạn có thể giản lược quy tắc này nhưng cần **nêu rõ** chính sách chuyển đổi.

Với dữ liệu tài chính/đơn giá thập phân, sử dụng `BigDecimal` và các phép so sánh/kiểm tra phù hợp với độ chính xác nghiệp vụ. `double` là định dạng dấu phẩy động nhị phân nên có thể làm tròn giá trị ngay khi parse, **trước** khi chạy bộ phân loại.

## 8. Kết hợp record pattern với primitive pattern

Khi dữ liệu số gắn với tên cảm biến, có thể mô hình hóa bằng `record`:

~~~java
record Sample(String source, double value) {}

public class SampleClassifier {
    static String category(Object item) {
        return switch (item) {
            case Sample(String name, double v) when Double.isNaN(v) ->
                    name + ": không có giá trị số";
            case Sample(String name, double v) when v < 0 ->
                    name + ": âm";
            case Sample(String name, double v) when v >= 0 ->
                    name + ": không âm";
            default -> "Dữ liệu không hỗ trợ";
        };
    }

    public static void main(String[] args) {
        System.out.println(category(new Sample("A", 9.5d)));
        System.out.println(category(new Sample("B", Double.NaN)));
    }
}
~~~

Đầu ra:

~~~text
A: không âm
B: không có giá trị số
~~~

`Sample(String name, double v)` là **record pattern**; `double v` là primitive type pattern được dùng trong một pattern lồng. Các guard chỉ phân loại sau khi pattern record đã khớp. Tại vòng preview Java 24, tính năng cho phép dùng primitive pattern trong **record patterns**, ngoài `instanceof` và `switch`. Khi chạy tệp này, cũng phải bật preview theo đúng JDK như ở phần 3.

**Đặc biệt:** Nếu code thường xuyên xử lý nhiều loại dữ liệu và nhiều record, hãy tách rõ **kiểu nguồn** (ví dụ `Sample`, `Integer`, `Double`) khỏi **nhóm giá trị** (âm, không âm, trong phạm vi `byte`...) để tránh trộn hai cách phân loại.

## 9. Phương án ổn định: phân loại long không cần preview

Đối với hệ thống đang triển khai trên JDK ổn định mà không muốn bật preview, cách kiểm tra phạm vi truyền thống vẫn rất rõ ràng:

~~~java
public class StableNumericClassifier {
    static String classify(long value) {
        if (value >= Byte.MIN_VALUE && value <= Byte.MAX_VALUE) {
            return "byte: " + value;
        }
        if (value >= Short.MIN_VALUE && value <= Short.MAX_VALUE) {
            return "short: " + value;
        }
        if (value >= Integer.MIN_VALUE && value <= Integer.MAX_VALUE) {
            return "int: " + value;
        }
        return "long: " + value;
    }

    public static void main(String[] args) {
        System.out.println(classify(127L));
        System.out.println(classify(128L));
        System.out.println(classify(2_147_483_648L));
    }
}
~~~

Biên dịch và chạy không dùng `--enable-preview`:

~~~shell
javac StableNumericClassifier.java
java StableNumericClassifier
~~~

Đầu ra:

~~~text
byte: 127
short: 128
long: 2147483648
~~~

Cách này phù hợp để xử lý phân loại nguyên trong production, dễ tương thích với JDK cũ và không thay đổi khi primitive pattern còn ở trạng thái preview. Khi cần phân loại `double` một cách chính xác, cần thêm kiểm tra `Double.isFinite`, phần phân số, phạm vi đích và các tình huống ở biên; tránh cách kiểm tra đơn giản kiểu `(int) d == d` mà không xét `NaN`, vô cực, ranh giới và ý nghĩa `-0.0`.

**Chọn cách triển khai:** Dùng primitive patterns khi đang khám phá tính năng, viết mã cần biểu diễn rõ *testing conversion* hoặc khi dự án **chấp nhận preview trên một JDK cụ thể** và có kiểm thử theo phiên bản. Với thư viện công khai, hệ thống đa JDK hoặc runtime cần bảo trì lâu dài, nên dùng cú pháp đã chuẩn hóa và hạn chế phụ thuộc vào bytecode preview.

## 10. Kiểm thử bộ phân loại: giá trị biên phải có mặt

Bài toán này dễ mắc lỗi tại **ranh giới kiểu** hơn là với giá trị ngẫu nhiên. Tối thiểu cần kiểm tra:

| Nhóm cần kiểm thử | Bộ giá trị gợi ý | Kỳ vọng |
|---|---|---|
| Cận byte | `-129`, `-128`, `127`, `128` | `short`, `byte`, `byte`, `short` |
| Cận short | `-32_769`, `-32_768`, `32_767`, `32_768` | `int`, `short`, `short`, `int` |
| Cận int | `-2_147_483_649L`, `-2_147_483_648L`, `2_147_483_647L`, `2_147_483_648L` | `long`, `int`, `int`, `long` |
| Số có phần lẻ | `8.0d`, `8.5d`, `-8.5d` | Số nguyên vừa `byte`, còn lại giữ `double` |
| Dấu zero | `0.0d`, `-0.0d` | Phân biệt nếu nghiệp vụ cần |
| Giá trị đặc biệt | `Double.NaN`, `Double.POSITIVE_INFINITY`, `Double.NEGATIVE_INFINITY` | Nhánh riêng |
| Số lớn | `1.0e20d`, `Long.MAX_VALUE` (giữ kiểu `long`) | Không ép sai `double -> long`; giá trị `long` đầy đủ |

Một số cách kiểm chứng bổ sung:

- So sánh phân loại `long` dùng primitive pattern với bản ổn định dựa vào `MIN_VALUE`/`MAX_VALUE` trên nhiều đầu vào.
- Biên dịch cùng tệp trên **đúng JDK 24, 25, 26 và 27** với cờ preview tương ứng khi cần đối chiếu thay đổi đặc tả.
- Thêm phép kiểm tra `Double.doubleToRawLongBits` nếu đầu ra hoặc nghiệp vụ cần phân biệt `+0.0` và `-0.0`.
- Nếu số đầu vào là chuỗi do người dùng nhập, kiểm tra `NumberFormatException`, dấu cách, ký tự không hợp lệ, phạm vi kiểu và chính sách làm tròn trước khi phân loại.

### Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Compiler báo preview feature is disabled | Chưa có `--enable-preview`, hoặc thiếu mức `--release`/`--source` phù hợp | Bật preview đúng với phiên bản JDK đang biên dịch. |
| `invalid source release` hoặc báo preview chỉ hoạt động với bản hiện tại | Bật preview nhưng `--release` không trùng phiên bản compiler | Dùng `--release` tương ứng với compiler; không biên dịch preview Java 24 bằng mức `--release 24` trên JDK 27. |
| `case label is dominated` | Một pattern rộng, không có guard, đứng trước pattern hẹp | Đổi thứ tự từ hẹp tới rộng; đưa nhánh bao phủ toàn bộ xuống cuối. |
| `switch expression does not cover all possible input values` | Chỉ khai báo các nhánh chuyển hẹp có điều kiện | Thêm nhánh tổng quát `case long l` hoặc `case double d`, tùy selector. |
| Kết quả cast là số khác ban đầu | Cast kiểu hẹp làm mất thông tin | Dùng `instanceof` primitive pattern để kiểm tra exactness trước. |
| `8.5d` bị phân loại thành `8` | Đã cast trước khi phân loại | Giữ `double` đến lúc kiểm tra pattern, đừng ép kiểu trước. |
| Số nguyên rất lớn cho kết quả không mong muốn | Đã biến `long` thành `double` hoặc parse bằng floating-point làm tròn | Giữ `long` nếu dữ liệu là số nguyên 64-bit; dùng `BigInteger`/`BigDecimal` nếu yêu cầu miền rộng hơn/chính xác thập phân. |
| Lỗi khi chạy class preview trên JVM khác phiên bản | Preview bytecode phụ thuộc phiên bản tương ứng | Chạy bằng đúng JDK đã biên dịch với cờ preview hoặc biên dịch lại trên JDK đích. |

## 11. Bài tập tự luyện và tiêu chí hoàn thành

1. **Phân loại byte/short/int/long:** Tự viết lại `classify(long)` và thử `-128`, `127`, `128`, `32_768`, `Integer.MAX_VALUE + 1L`. Giải thích vì sao thứ tự nhánh quyết định kết quả.
2. **Dùng `instanceof`:** Viết hàm `boolean fitsByte(long value)` chỉ bằng `value instanceof byte`. Sau đó viết bản với `byte b` và in giá trị `b` nếu khớp.
3. **Phần số thực:** Bổ sung một nhánh phân loại `double` nằm giữa `0` và `1`, dùng `case double d when d > 0 && d < 1`. Đặt đúng thứ tự để không bị nhánh tổng quát chi phối.
4. **Trường hợp đặc biệt:** Bổ sung `Double.NEGATIVE_INFINITY` và `Double.MIN_VALUE` vào mảng dữ liệu; đối chiếu nhánh tương ứng.
5. **Không mất chính xác:** Thử hai số nguyên `9_007_199_254_740_992L` và `9_007_199_254_740_993L` bằng overload `classify(long)`, rồi thử sau khi cast thành `double`. Giải thích vì sao chỉ một đơn vị khác nhau đã có thể biến mất do giới hạn độ chính xác của floating-point.
6. **Đổi phiên bản JDK:** Xem bảng ở phần 3 và viết lệnh đúng để chạy `NumericClassifier.java` trên JDK hiện tại. Giải thích vì sao không được kết luận primitive patterns là tính năng chuẩn của Java 27.
7. **Không preview:** Viết kiểm thử đối chiếu `StableNumericClassifier.classify(long)` và `NumericClassifier.classify(long)` tại các biên; đảm bảo cả hai cho cùng nhóm kiểu, dù câu chữ đầu ra khác nhau.

Bạn hoàn thành khi có thể **tự chạy bộ phân loại, giải thích mỗi nhánh bằng một phép chuyển đổi chính xác, nêu các giá trị đặc biệt của `double` và lựa chọn phương án dùng/không dùng preview phù hợp mục tiêu nâng cấp**.

## 12. Tài liệu tham khảo chính thức

1. Oracle, [Java 24 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html): ngữ nghĩa chuyển đổi chính xác, `instanceof byte b`, `switch` và dominance.
2. Oracle, [Java 24 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html): selector `long`, `float`, `double`, `boolean` và cách dùng `case`, `when`.
3. Oracle, [Java 24 Preview JLS — Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://docs.oracle.com/javase/specs/jls/se24/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): quy tắc chính thức của JEP 488.
4. Oracle, [Java 26 — Language Changes by Release](https://docs.oracle.com/en/java/javase/26/language/java-language-changes-release.html): JEP 530 và các thay đổi về exactness, dominance so với vòng trước.
5. Oracle, [Java 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): xác nhận JEP 532 vẫn là Fifth Preview, cùng lịch sử JEP 507 và JEP 530.
6. Oracle, [Java 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): hướng dẫn với vòng preview mới nhất.
7. OpenJDK, [JEP 488](https://openjdk.org/jeps/488), [JEP 507](https://openjdk.org/jeps/507), [JEP 530](https://openjdk.org/jeps/530), [JEP 532](https://openjdk.org/jeps/532): mục tiêu, thiết kế và tiến trình các vòng preview.
