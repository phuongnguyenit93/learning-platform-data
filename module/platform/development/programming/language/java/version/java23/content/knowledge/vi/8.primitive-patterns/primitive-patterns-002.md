# Primitive Patterns: lịch sử preview Java 27 và hướng thay thế ổn định

Primitive patterns từng được thiết kế để mở rộng pattern matching sang các kiểu nguyên thủy như `int`, `long`, `float`, `double` và `boolean`. Trong bản preview, chúng cho phép kiểm tra một phép chuyển kiểu có bảo toàn thông tin hay không, lấy giá trị đã chuyển trong pattern variable, dùng kiểu nguyên thủy trong record pattern và mở rộng kiểu selector của `switch`.

Tính năng được preview lần đầu trong Java 23 (JEP 455), tiếp tục qua Java 24, 25 và 26, rồi preview lần thứ năm trong Java 27 theo JEP 532. **JDK 27/JEP 532 là bản preview cuối cùng đã được phát hành.** Ở Java 27, đây vẫn là tính năng preview, chưa phải cú pháp ổn định.

**Trạng thái mới nhất (29/11/2026):** ngày 09/11/2026, những người phụ trách đặc tả ngôn ngữ Java thông báo dừng phát triển Primitive Types in Patterns, `instanceof`, and `switch`. **Dự thảo JEP 8393282 cho preview lần thứ sáu đã bị rút. Primitive Patterns được lên kế hoạch loại bỏ khỏi JDK 28, kể cả khi bật `--enable-preview`.** Thông báo nêu lý do là thiết kế chuyển đổi số chính xác cần được xem xét cùng hướng phát triển số học và kiểu số do người dùng định nghĩa của Project Valhalla. Vì vậy, các cú pháp preview trong bài chỉ có giá trị tham khảo lịch sử hoặc bảo trì mã đã tồn tại và bị cố định trên JDK 27; không dùng chúng cho mã mới hoặc hệ thống cần chạy trên JDK 28 trở lên. Thông báo cũng đề cập hướng phát triển riêng mang tên Constant Patterns, nhưng đó là thiết kế khác và cần chờ đặc tả/release chính thức trước khi sử dụng. <https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html>

**Khuyến nghị hiện hành:** với mã mới, dùng các cơ chế Java ổn định: kiểm tra miền trước khi thu hẹp kiểu số, `Math.*Exact` cho phép toán nguyên cần phát hiện tràn, `Double.isFinite`/`Float.isFinite` để loại `NaN` và vô cực, `if`/`else` để phân loại khoảng số, và record patterns với `var` khi chỉ cần đọc thành phần theo kiểu gốc. Các ví dụ primitive patterns phía dưới được giữ lại riêng để đọc hoặc bảo trì mã JDK 27.

## 1. Tái hiện mã preview lịch sử trên JDK 27

Chỉ dùng phần này khi cần tái hiện hoặc bảo trì mã cũ đã được biên dịch cho JDK 27. Đây không phải cấu hình khuyến nghị cho dự án mới. Hãy dùng cả `javac` và `java` từ cùng một JDK 27; kiểm tra phiên bản trước khi thực hành:

```bash
java -version
javac -version
```

Với file nguồn `PrimitivePatternsLab.java`, biên dịch như sau:

```bash
javac --enable-preview --release 27 -d out PrimitivePatternsLab.java
```

Chạy chương trình cũng phải bật preview:

```bash
java --enable-preview -cp out PrimitivePatternsLab
```

Hai tùy chọn có ý nghĩa khác nhau:

- `--release 27` yêu cầu trình biên dịch áp dụng mức ngôn ngữ và API của Java 27.
- `--enable-preview` cho phép sử dụng các tính năng preview của chính release đang được chọn.

Chỉ bật preview ở bước biên dịch là chưa đủ; runtime cũng cần `--enable-preview`. Hai lệnh trên chỉ dành cho JDK 27. Theo thông báo của nhóm ngôn ngữ Java, JDK 28 sẽ loại bỏ tính năng này hoàn toàn, nên thêm `--enable-preview` vào lệnh chạy JDK 28 cũng không khôi phục được cú pháp. Mã sử dụng preview của một release cũ không được đảm bảo sẽ biên dịch hoặc chạy trên release mới hơn. Nếu dùng Maven, Gradle hoặc IDE để tái hiện bài thực hành trên JDK 27, cấu hình tương ứng phải truyền tùy chọn preview cho cả compiler và tiến trình chạy ứng dụng hoặc test.

## 2. Cú pháp lịch sử: kiểm tra phép chuyển kiểu bằng `instanceof`

Trong Java thông thường, ép kiểu số có thể làm mất dữ liệu mà không ném ngoại lệ. Ví dụ, ép một `int` lớn sang `byte` chỉ giữ lại phần giá trị biểu diễn được trong `byte`; kết quả có thể khác xa giá trị ban đầu.

```java
int amount = 2345323;
byte narrowed = (byte) amount;

System.out.println(narrowed); // 107
```

Primitive patterns cho phép kiểm tra trước xem phép chuyển kiểu có an toàn hay không. Pattern chỉ khớp khi chuyển đổi không làm mất thông tin:

```java
static void printAsByte(int value) {
    if (value instanceof byte small) {
        System.out.println("Giá trị byte: " + small);
    } else {
        System.out.println("Không thể chuyển chính xác sang byte: " + value);
    }
}

// printAsByte(42);  -> Giá trị byte: 42
// printAsByte(200); -> Không thể chuyển chính xác sang byte: 200
```

`value instanceof byte small` vừa kiểm tra phép chuyển `int` sang `byte`, vừa tạo biến pattern `small` với giá trị đã chuyển nếu kiểm tra thành công. Khi giá trị nằm ngoài miền của `byte` (`-128` đến `127`), pattern không khớp; chương trình không nhận một giá trị đã bị cắt cụt.

Nếu chỉ cần kết quả đúng/sai mà không cần biến mới, có thể dùng dạng so sánh kiểu:

```java
if (value instanceof byte) {
    System.out.println((byte) value);
}
```

Dạng này chỉ kiểm tra tính an toàn, không tự thực hiện phép chuyển và không tạo biến pattern. Khi cần dùng kết quả chuyển đổi, dạng có pattern variable thường rõ ràng hơn.

Tính an toàn không đồng nghĩa với việc hai kiểu có cùng miền giá trị. Nó phụ thuộc vào phép chuyển cụ thể và giá trị đang được kiểm tra:

```java
static void inspectNumber(float value) {
    if (value instanceof double precise) {
        System.out.println("Chuyển chính xác sang double: " + precise);
    }

    if (value instanceof int whole) {
        System.out.println("Giá trị nguyên chính xác: " + whole);
    } else {
        System.out.println("Chuyển sang int sẽ làm mất thông tin: " + value);
    }
}
```

Chuyển `float` sang `double` luôn bảo toàn chính xác giá trị nhị phân của `float`. Chuyển `float` sang `int` chỉ an toàn khi giá trị có thể biểu diễn chính xác bằng `int`, chẳng hạn không có phần thập phân và nằm trong miền của `int`. `2.5f` không khớp `int`, vì ép kiểu thông thường sẽ bỏ phần thập phân.

## 3. Cú pháp lịch sử: primitive patterns trong record pattern

Record patterns đã là tính năng ổn định từ Java 21. Phần mở rộng cho phép kiểu thành phần nguyên thủy xuất hiện trực tiếp trong record pattern vẫn là preview trong Java 27.

```java
record Cup(double volume) { }

static void inspectCup(Cup cup) {
    if (cup instanceof Cup(float volume)) {
        System.out.println("Thể tích biểu diễn chính xác bằng float: " + volume);
    } else {
        System.out.println("Không thể chuyển thể tích sang float mà giữ nguyên giá trị");
    }

    if (cup instanceof Cup(int whole)) {
        System.out.println("Thể tích nguyên: " + whole);
    }
}

// inspectCup(new Cup(34.567f));
// Có thể khớp Cup(float volume), vì giá trị float được lưu chính xác trong double.
//
// inspectCup(new Cup(34.567d));
// Không khớp Cup(float volume) nếu chuyển về float làm thay đổi giá trị.
```

Pattern `Cup(float volume)` kiểm tra thành phần `double` của record có thể chuyển về `float` mà không mất thông tin hay không. Với `Cup(int whole)`, phép chuyển còn đòi hỏi giá trị không có phần thập phân và nằm trong miền `int`. Nếu không đạt điều kiện, toàn bộ record pattern không khớp.

Primitive patterns cũng có thể được lồng trong record pattern nhiều cấp. Mỗi thành phần nguyên thủy được kiểm tra theo quy tắc chuyển đổi an toàn tương tự; record pattern bên ngoài chỉ khớp khi các thành phần con tương ứng đều khớp.

## 4. Cú pháp lịch sử: kiểu nguyên thủy làm selector của `switch`

Trước phần mở rộng này, selector của `switch` hỗ trợ `char`, `byte`, `short`, `int`, enum, `String` và các kiểu wrapper tương ứng theo quy tắc Java. Trong Java 27 preview, selector còn có thể là `long`, `float`, `double`, `boolean` và các kiểu boxed tương ứng (`Long`, `Float`, `Double`, `Boolean`).

Ví dụ phân loại một dung lượng kiểu `long` bằng guarded patterns:

```java
static String classifySize(long bytes) {
    return switch (bytes) {
        case long value when value < 0L -> "Dữ liệu không hợp lệ";
        case long value when value < 1_000_000L -> "Nhỏ";
        case long value when value < 1_000_000_000L -> "Trung bình";
        case long value -> "Lớn";
    };
}
```

Pattern `long value` liên kết giá trị selector với biến `value`. Mệnh đề `when` bổ sung điều kiện cho từng nhánh. Pattern cuối không có guard nên khớp mọi giá trị `long` còn lại và giúp switch expression đầy đủ nhánh.

Có thể dùng `float` hoặc `double` làm selector để phân loại số đo, điểm số hay ngưỡng hiệu năng:

```java
static String classifyScore(float score) {
    return switch (score) {
        case float value when value < 0.0f -> "Điểm âm";
        case float value when value <= 5.0f -> "Trong khoảng hợp lệ";
        case float value -> "Lớn hơn giới hạn hoặc không phải số (NaN)";
    };
}
```

Selector `boolean` cũng được hỗ trợ:

```java
static String accessMessage(boolean authenticated) {
    return switch (authenticated) {
        case true -> "Cho phép truy cập";
        case false -> "Từ chối truy cập";
    };
}
```

Với selector `long`, `float`, `double` hoặc `boolean`, nhãn hằng `case` phải có cùng kiểu với selector hoặc kiểu boxed tương ứng. Ví dụ, khi selector là `float`, dùng `0.0f`; nhãn `0` có kiểu `int` và không tương thích. Hai hằng dấu phẩy động có cùng biểu diễn cũng không thể xuất hiện thành hai nhãn riêng biệt vì chúng tạo nhãn trùng lặp.

## 5. Cú pháp lịch sử: dùng `when` và kiểm soát thứ tự nhánh

`when` là guard: nhánh chỉ khớp nếu giá trị khớp pattern và biểu thức boolean sau `when` trả về `true`. Biến pattern có thể được sử dụng ngay trong guard:

```java
static String describeTemperature(double celsius) {
    return switch (celsius) {
        case double t when t < 0.0d -> "Dưới điểm đóng băng";
        case double t when t < 25.0d -> "Mát";
        case double t when t < 35.0d -> "Ấm";
        case double t -> "Nóng hoặc giá trị đặc biệt";
    };
}
```

Các nhánh được xét theo thứ tự xuất hiện. Compiler báo lỗi nếu một nhánh không thể được chọn vì nhánh trước đã bao phủ mọi giá trị của nó; đây là lỗi dominance. Một pattern không có guard thường bao phủ toàn bộ giá trị có thể chuyển an toàn theo kiểu của nó, do đó nên đặt pattern tổng quát sau các nhánh cụ thể.

Ví dụ, nếu selector là `float`, `case double d` là pattern bao phủ mọi giá trị `float` vì chuyển từ `float` sang `double` luôn chính xác. Nếu đặt pattern này trước một nhánh khác, nhánh sau có thể bị compiler báo là unreachable do bị pattern trước chi phối.

Đối với switch trên số thực, hãy đặc biệt chú ý:

- Dùng hậu tố đúng kiểu cho hằng: `1L`, `1.0f`, `1.0d`.
- Không khai báo hai nhãn float/double có cùng biểu diễn nhị phân.
- Bổ sung nhánh bao phủ các giá trị còn lại, gồm cả `NaN` nếu logic nghiệp vụ cần phân loại riêng.
- Đặt các nhánh hẹp hoặc có điều kiện trước pattern tổng quát.

## 6. Chương trình mẫu để bảo trì mã JDK 27

Tạo file `PrimitivePatternsLab.java` với nội dung sau. Ví dụ kết hợp kiểm tra phép chuyển số, record pattern, primitive switch selector và guard `when`:

```java
public class PrimitivePatternsLab {
    record Cup(double volume) { }

    static void printAsByte(int value) {
        if (value instanceof byte small) {
            System.out.println(value + " -> byte " + small);
        } else {
            System.out.println(value + " không chuyển chính xác sang byte");
        }
    }

    static String classifyScore(float score) {
        return switch (score) {
            case float value when value < 0.0f -> "Điểm âm";
            case float value when value <= 5.0f -> "Trong khoảng hợp lệ";
            case float value -> "Ngoài khoảng hoặc NaN";
        };
    }

    static void inspectCup(Cup cup) {
        if (cup instanceof Cup(float volume)) {
            System.out.println("float: " + volume);
        } else {
            System.out.println("Không thể chuyển chính xác sang float");
        }
    }

    public static void main(String[] args) {
        printAsByte(42);
        printAsByte(200);

        System.out.println(classifyScore(4.5f));
        System.out.println(classifyScore(Float.NaN));

        inspectCup(new Cup(34.567f));
        inspectCup(new Cup(34.567d));
    }
}
```

Biên dịch và chạy bằng JDK 27:

```bash
javac --enable-preview --release 27 -d out PrimitivePatternsLab.java
java --enable-preview -cp out PrimitivePatternsLab
```

Kết quả minh họa:

```text
42 -> byte 42
200 không chuyển chính xác sang byte
Trong khoảng hợp lệ
Ngoài khoảng hoặc NaN
float: 34.567
Không thể chuyển chính xác sang float
```

Kết quả của ví dụ `Cup` thể hiện khác biệt giữa hai giá trị đầu vào. `34.567f` được mở rộng thành `double` khi truyền vào constructor; giá trị `double` lưu lại chính xác giá trị nhị phân ban đầu của `float`, nên có thể chuyển ngược về `float`. Literal `34.567d` là một giá trị `double` khác và thường không thể chuyển về `float` mà giữ nguyên giá trị.

## 7. Cách viết ổn định được khuyến nghị cho mã mới

Do primitive patterns được lên kế hoạch loại khỏi JDK 28, mã ứng dụng nên diễn đạt rõ điều kiện chuyển đổi bằng các API và cấu trúc ngôn ngữ đã ổn định. Đây là phần nên áp dụng cho mã mới và không cần `--enable-preview`.

### Kiểm tra miền trước khi thu hẹp kiểu số nguyên

Với `int` sang `byte`, kiểm tra miền giá trị rồi mới ép kiểu:

```java
import java.util.Optional;

static Optional<Byte> toByteExact(int value) {
    if (value < Byte.MIN_VALUE || value > Byte.MAX_VALUE) {
        return Optional.empty();
    }
    return Optional.of((byte) value);
}
```

Với `long` sang `int`, có thể dùng `Math.toIntExact`, API ổn định sẽ ném `ArithmeticException` nếu giá trị vượt miền `int`:

```java
static int toIntExact(long value) {
    return Math.toIntExact(value);
}
```

### Kiểm tra chuyển đổi từ số thực

Nếu nghiệp vụ yêu cầu một `double` phải chuyển thành `int` mà không mất phần thập phân hoặc vượt miền, hãy kiểm tra hữu hạn, miền giá trị và tính nguyên trước khi ép kiểu:

```java
import java.util.OptionalInt;

static OptionalInt toIntExact(double value) {
    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        return OptionalInt.empty();
    }
    return OptionalInt.of((int) value);
}
```

`Math.rint` trả về giá trị nguyên gần nhất dưới dạng `double`; phép so sánh với giá trị gốc đảm bảo không bỏ phần thập phân. Nếu làm việc với tiền tệ hoặc số thập phân có yêu cầu chính xác theo nghiệp vụ, hãy cân nhắc `BigDecimal` và các phương thức như `intValueExact()` thay vì dùng `float` hoặc `double`.

### Dùng `if` để phân loại `long`, `float`, `double` hoặc `boolean`

JDK 28 sẽ không còn hỗ trợ phần mở rộng selector nguyên thủy của preview. Với điều kiện theo khoảng, `if`/`else` là cách ổn định và dễ đọc:

```java
static String classifyScore(double score) {
    if (Double.isNaN(score)) {
        return "Không phải số";
    }
    if (score < 0.0d) {
        return "Điểm âm";
    }
    if (score <= 5.0d) {
        return "Trong khoảng hợp lệ";
    }
    return "Vượt giới hạn";
}
```

Với một tập giá trị hữu hạn, có thể ánh xạ dữ liệu sang `enum` bằng điều kiện rõ ràng rồi dùng `switch` ổn định trên enum. Với `boolean`, dùng `if` hoặc toán tử điều kiện `?:` nếu chỉ cần chọn một trong hai giá trị.

### Giữ pattern matching ổn định ở ranh giới kiểu tham chiếu

Pattern matching cho kiểu tham chiếu và record patterns đã ổn định. Nếu cần đọc thành phần record có kiểu nguyên thủy mà không chuyển sang kiểu khác, dùng `var` để lấy đúng kiểu đã khai báo:

```java
record Cup(double volume) { }

static void printCup(Cup cup) {
    if (cup instanceof Cup(var volume)) {
        // volume có kiểu double, đúng kiểu thành phần record.
        System.out.println("Thể tích: " + volume);
    }
}
```

Nếu kiểm tra một đối tượng wrapper, dùng reference type pattern ổn định:

```java
static void printInteger(Object value) {
    if (value instanceof Integer number) {
        System.out.println(number);
    }
}
```

`Cup(var volume)` không kiểm tra khả năng chuyển `double` sang `float`; nó chỉ lấy thành phần với kiểu gốc `double`. Nếu cần chuyển đổi, hãy gọi hàm kiểm tra miền/độ chính xác riêng.

### Theo dõi Constant Patterns

Thông báo rút Primitive Patterns cho biết nhóm ngôn ngữ dự định đưa ra một tính năng khác tên Constant Patterns. Thiết kế được mô tả là mang một phần công việc sang switch, gồm hỗ trợ thêm kiểu nguyên thủy trong switch và cho phép hằng số xuất hiện lồng trong record patterns. Đây không phải Primitive Patterns được đổi tên: nó không đồng nghĩa với pattern variable kiểm tra phép chuyển số chính xác. Tại thời điểm cập nhật bài này, chỉ xem Constant Patterns là hướng thiết kế được thông báo; chờ JEP và tài liệu release chính thức trước khi đưa vào mã.

## 8. Bài tập tùy chọn để hiểu mã JDK 27 cũ

1. Viết phương thức nhận một `int` và dùng `instanceof` pattern để kiểm tra xem giá trị có thể chuyển chính xác sang `short` hay không. In ra biến pattern nếu thành công.
2. Tạo record `SensorReading(double value)` và kiểm tra thành phần có thể chuyển chính xác sang `float` hoặc `int` bằng record pattern.
3. Viết switch expression nhận `long durationMillis`, phân loại thời lượng âm, dưới một giây, dưới một phút và từ một phút trở lên. Dùng `when` cho các khoảng giá trị.
4. Viết switch expression nhận `boolean` để trả về hai thông báo khác nhau. Sau đó giải thích khi nào cách viết này dễ đọc hơn toán tử điều kiện `?:`.
5. Thử thay `case float value` cuối cùng bằng một pattern tổng quát đặt ở đầu switch, quan sát lỗi dominance và giải thích vì sao các nhánh sau không thể được chọn.

## 9. Trạng thái và giới hạn áp dụng

- Java 27 (JEP 532) là lần preview thứ năm và là bản preview cuối cùng đã phát hành có Primitive Patterns. Chỉ bật tính năng này khi cần tái hiện hoặc bảo trì mã dành riêng cho JDK 27.
- Dự thảo JEP 8393282 cho preview thứ sáu đã bị rút. Theo thông báo ngày 09/11/2026, JDK 28 được lên kế hoạch loại bỏ Primitive Patterns hoàn toàn, kể cả khi có `--enable-preview`. Trước khi nâng cấp từ JDK 27, phải thay `instanceof` với kiểu nguyên thủy, primitive patterns trong record và switch selector `long`/`float`/`double`/`boolean` bằng giải pháp ổn định tương ứng.
- Mã dùng preview của một release không có cam kết tương thích với release kế tiếp. Không phát hành thư viện hoặc API công khai phụ thuộc vào cú pháp preview này.
- Primitive patterns từng giúp kiểm tra phép chuyển số có bảo toàn thông tin, nhưng chúng không thay thế quy tắc nghiệp vụ như giới hạn quota, đơn vị đo hoặc quy tắc làm tròn.
- Không dùng `float` hoặc `double` cho tiền tệ hay số thập phân cần chính xác theo nghiệp vụ. Chọn kiểu dữ liệu phù hợp, chẳng hạn `BigDecimal`, và xác định quy tắc làm tròn rõ ràng.

## Tài liệu tham khảo

- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532): mục tiêu và phạm vi preview của Java 27.
- [JEP 8393282: Primitive Types in Patterns, instanceof, and switch (Sixth Preview, withdrawn)](https://openjdk.org/jeps/8393282): dự thảo JEP cho preview thứ sáu đã bị rút.
- [Java SE 27 Language Guide — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): tổng quan các ngữ cảnh pattern nguyên thủy.
- [Java SE 27 Language Guide — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html): phép chuyển an toàn, exactness và cách dùng `instanceof`.
- [Java SE 27 Language Guide — Record Patterns](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html): record pattern và pattern cho thành phần nguyên thủy.
- [Java SE 27 Language Guide — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html): primitive selector, nhãn `case` và điều kiện exhaustiveness.
- [Java SE 27 Language Guide — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html): cách bật preview cho compiler và runtime.
- [Java Language Specification, Java SE 27 — Primitive Types in Patterns (Fifth Preview)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html): đặc tả ngôn ngữ preview cho Java 27.
- [Withdrawing the Primitive Patterns preview feature — Amber spec-experts, 09/11/2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html): thông báo dừng phát triển, rút preview thứ sáu và loại bỏ khỏi JDK 28.
- [Withdrawing the Primitive Patterns Preview Feature — Inside Java, 11/11/2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/): thông báo công khai về quyết định rút tính năng.
