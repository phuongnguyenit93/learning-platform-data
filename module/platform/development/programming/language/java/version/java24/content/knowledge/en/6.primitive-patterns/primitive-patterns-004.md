# Primitive pattern trong record pattern và phân rã dữ liệu

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Pattern với kiểu nguyên thủy.
> **Mục tiêu:** hiểu cách record pattern phân rã dữ liệu có thành phần `int`, `long`, `double`...; phân biệt cú pháp đã chuẩn hóa với cơ chế chuyển đổi nguyên thủy từng được preview trong JDK 24; viết mã an toàn và dễ nâng cấp.

**Thông tin phiên bản quan trọng (29/11/2026):** `record pattern` đã là tính năng **chuẩn từ Java 21** (JEP 440), kể cả việc trích xuất component nguyên thủy theo **đúng kiểu khai báo** hoặc dùng `var`. JDK 24 (JEP 488, *second preview*) mở rộng khả năng dùng **một kiểu nguyên thủy khác** trong component pattern nếu giá trị chuyển đổi được mà không mất thông tin. Cơ chế mở rộng này tiếp tục là preview tại JDK 25, 26 và 27. Ngày **11/11/2026**, nhóm phát triển Java thông báo dừng phát triển tính năng *Primitive Types in Patterns, instanceof, and switch*, rút dự thảo lần preview thứ sáu và **dự kiến loại bỏ trong JDK 28**.

Vì vậy, bài học ưu tiên **record pattern chuẩn từ Java 21** và các kiểm tra chuyển đổi rõ ràng; phần preview của JDK 24 nhằm giải thích cú pháp, biên dịch bài học lịch sử và hỗ trợ di chuyển mã đang sử dụng. **Không nên chọn cú pháp preview đó cho code mới cần chạy lâu dài trên các JDK tương lai.** Xem [thông báo từ nhóm Java ngày 11/11/2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) và [tổng hợp tính năng Java 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html).

## 1. Bản đồ khái niệm cần nắm

| Khái niệm | Ví dụ | Có thể dựa vào cho mã mới? |
| --- | --- | --- |
| **Record class** | `record Point(int x, int y) {}` | Có, chuẩn từ Java 16 |
| **Record pattern với component đúng kiểu** | `obj instanceof Point(int x, int y)` | Có, chuẩn từ Java 21 |
| **Record pattern dùng suy luận `var`** | `obj instanceof Point(var x, var y)` | Có, chuẩn từ Java 21; `x` và `y` là `int` |
| **Nested record pattern** | `box instanceof Box(Point(var x, var y))` | Có, chuẩn từ Java 21 |
| **Primitive pattern chuyển kiểu** | `obj instanceof Sample(int n)` khi `Sample` khai báo `long` | **Không cho mã mới**: preview từ JDK 23–27, đã thông báo sẽ bị gỡ ở JDK 28 |
| **Kiểm tra phạm vi rồi ép kiểu** | `n >= Integer.MIN_VALUE && n <= Integer.MAX_VALUE` | Có, cơ chế ngôn ngữ ổn định |
| **`instanceof` trực tiếp trên primitive** | `longValue instanceof int i` | **Không cho mã mới**: thuộc cùng nhánh preview được thông báo gỡ |

**Phân biệt trọng tâm:** “primitive xuất hiện bên trong record pattern” **không đồng nghĩa** toàn bộ pattern đó là preview. Nếu type pattern trùng kiểu component (hoặc dùng `var` suy ra đúng kiểu), bản thân record pattern được Java 21 hỗ trợ. Phần bổ sung của JDK 24 là các phép **testing conversion** giữa những kiểu khác nhau, chẳng hạn `long` → `int` hoặc `double` → `int`.

## 2. Record pattern hoạt động như thế nào?

Một `record` là lớp dữ liệu định nghĩa các *record components*. Compiler sinh field cuối (private final), accessor và những method quen thuộc như `equals`, `hashCode`, `toString`; có thể khai báo constructor, kiểm tra bất biến đầu vào và method bổ sung.

```java
record Position(int x, int y) {}

record Reading(String sensorId, long epochMillis, double celsius) {}
```

Với `Position`, các accessor là `x()` và `y()`; đây **không** phải những field public để truy cập bằng `position.x`. Record có tính bất biến ở cấp tham chiếu field (*shallow immutability*), không tự sao chép sâu object mutable được giữ trong component.

Một record pattern kiểm tra đối tượng có kiểu record phù hợp hay không, rồi đối chiếu từng *component pattern* với giá trị tương ứng (lấy từ accessor):

```text
Object candidate
      |
      v
candidate có là Position?
      |
   +--+--+
   |     |
   no   yes
   |     |
không   gọi accessor x(), y()
match   |
        v
     so khớp các component patterns
        |
        v
   khai báo / gán x và y vào phạm vi hợp lệ
```

Ví dụ **chuẩn từ Java 21**, chạy được trên JDK 21 trở lên mà không cần `--enable-preview`:

```java
public class PositionExample {
    record Position(int x, int y) {}

    static String describe(Object input) {
        if (input instanceof Position(int x, int y)) {
            return "x=" + x + ", y=" + y;
        }
        return "Không phải Position";
    }

    public static void main(String[] args) {
        System.out.println(describe(new Position(3, 7)));
        System.out.println(describe("khác kiểu"));
    }
}
```

Kết quả:

```text
x=3, y=7
Không phải Position
```

Ở đây `int x` khớp với component `int x` của record, nên không yêu cầu thử nghiệm chuyển kiểu. Việc trích xuất này diễn ra trong nhánh `if` khi pattern khớp; `x` và `y` không tồn tại ở phạm vi sau câu `if` nếu compiler không chứng minh được chúng đã được gán.

### 2.1. Dùng `var` để tránh lặp lại kiểu

```java
record Reading(String id, long time, double celsius) {}

static void display(Object input) {
    if (input instanceof Reading(var id, var time, var celsius)) {
        // Compiler suy ra: String id, long time, double celsius.
        System.out.println(id + ": " + celsius + " °C @ " + time);
    }
}
```

`var` **không ép kiểu**: nó lấy kiểu của component tại vị trí tương ứng. Nếu `time` vốn là `long`, nó vẫn là `long`, không tự đổi sang `int`. Chỉ dùng `var` khi tên biến và cách sử dụng đủ rõ; ghi kiểu tường minh khi kiểu mang thông tin nghiệp vụ quan trọng.

### 2.2. Không dùng sai số component hoặc tên component

```java
record Range(int start, int end) {}
```

`Range(int start)` **không hợp lệ** do record có hai component. Pattern `Range(int end, int start)` *có thể biên dịch*, nhưng đặt tên biến trái ngược vị trí dẫn đến lỗi nghiệp vụ. Thứ tự pattern dựa vào thứ tự khai báo record, không dựa vào tên biến mà lập trình viên chọn.

## 3. Phân rã lồng nhau: record chứa record có primitive

Một trong những ứng dụng bền vững nhất là xử lý dữ liệu nhiều cấp mà không phải gọi chuỗi accessor thủ công.

```java
public class NestedRecordExample {
    record Coordinate(double latitude, double longitude) {}
    record SensorReading(String sensorId, Coordinate location,
                         long epochMillis, double temperatureC) {}

    static String summary(Object input) {
        if (input instanceof SensorReading(
                String id,
                Coordinate(double lat, double lon),
                long millis,
                double temp)) {
            return id + " @ (" + lat + ", " + lon + ")"
                    + ", t=" + millis + ", temp=" + temp;
        }
        return "Không phải một bản ghi cảm biến hợp lệ";
    }

    public static void main(String[] args) {
        Object input = new SensorReading(
                "S-01", new Coordinate(10.8, 106.7), 1_700_000_000_000L, 29.5);
        System.out.println(summary(input));
    }
}
```

Cả `String id`, `double lat`, `double lon`, `long millis`, `double temp` đều dùng đúng kiểu component nên đoạn này là **Java 21 chuẩn**, không phụ thuộc preview của Java 24.

Điều cần hiểu:

1. Pattern ngoài kiểm tra `SensorReading` và truy xuất bốn component.
2. Pattern `Coordinate(...)` ở vị trí thứ hai tiếp tục kiểm tra cấu trúc đối tượng `Coordinate`.
3. Các biến `lat`, `lon`, `millis`... chỉ được gán khi **toàn bộ pattern phù hợp**.
4. Một reference `null` ở vị trí yêu cầu match một *record pattern lồng nhau* sẽ khiến pattern đó **không khớp**; việc record có thể chứa component tham chiếu `null` vẫn cần được kiểm soát bằng validation hoặc nhánh xử lý riêng.
5. Nếu accessor gặp lỗi khi thực hiện, pattern matching có thể hoàn tất bằng ngoại lệ theo quy định của ngôn ngữ; record pattern không thay cho cơ chế xử lý lỗi đầu vào.

**Khi nào nên dùng?** Khi đầu vào là đối tượng kiểu rõ ràng như DTO nội bộ, cấu hình, thông điệp domain, tọa độ hoặc dữ liệu sự kiện. Pattern không giải quyết tự động việc parse JSON, xác thực schema hay kiểm soát dữ liệu không tin cậy.

## 4. Record pattern trong `switch`: mô hình domain có nhiều loại dữ liệu

Pattern matching for `switch` và record patterns cùng là tính năng chuẩn của **Java 21** (JEP 441 và JEP 440). Kết hợp với `sealed` giúp mô hình hóa một tập loại event đã biết.

```java
public class DomainSwitchExample {
    sealed interface Event permits SampleReceived, DeviceReset {}

    record SampleReceived(String id, long timestamp, double value)
            implements Event {}

    record DeviceReset(String id, int reasonCode)
            implements Event {}

    static String explain(Event event) {
        return switch (event) {
            case SampleReceived(var id, long time, double value) ->
                    "Sample " + id + " @ " + time + " = " + value;
            case DeviceReset(String id, int code) ->
                    "Reset " + id + " code=" + code;
        };
    }

    public static void main(String[] args) {
        System.out.println(explain(new DeviceReset("S-01", 2)));
        System.out.println(explain(new SampleReceived("S-01", 1700L, 35.0)));
    }
}
```

Các component patterns cùng kiểu record đã khai báo, nên **không phải primitive conversion preview**. Compiler có thể kiểm tra tính *exhaustive* của `switch` dựa trên các subtype được phép của `sealed interface`. Với giá trị selector `null`, `switch` dạng này có thể ném `NullPointerException` nếu không có nhánh `case null` phù hợp; cần định nghĩa hành vi với `null` theo hợp đồng API.

## 5. JDK 24 preview từng bổ sung điều gì?

Ở JDK 21, nếu `record Sample(long count) {}` thì pattern `Sample(long n)` hoặc `Sample(var n)` là hợp lệ. JDK 24 với JEP 488 từng cho phép thử:

```java
// CHỈ minh họa JDK 24 preview; không khuyến nghị dùng trong mã mới.
record Sample(long count) {}

static void inspect(Object value) {
    if (value instanceof Sample(int n)) {
        System.out.println("Nằm trong miền int: " + n);
    }
}
```

`count` là `long` nhưng `int n` yêu cầu một **testing conversion `long` → `int`**. Lúc so khớp, chỉ giá trị biểu diễn được chính xác trong `int` mới được nhận; phần còn lại không match.

Cùng với record patterns, JEP 488 mở rộng primitive type patterns trong `instanceof` và `switch`. Những mở rộng này là **preview**, không phải các quy tắc mới đã chuẩn hóa của Java; đến ngày 11/11/2026, hướng phát triển đó đã được thông báo ngừng lại.

### 5.1. Hai nhóm chuyển đổi: luôn đúng và phụ thuộc giá trị

| Từ component sang type pattern | Có giữ nguyên mọi giá trị không? | Kết quả đối với primitive pattern preview |
| --- | --- | --- |
| `byte` → `int` | Có | Khớp vô điều kiện |
| `int` → `long` | Có | Khớp vô điều kiện |
| `float` → `double` | Có, giữ được giá trị float ở dạng double | Khớp vô điều kiện |
| `int` → `byte` | Không | Chỉ khớp nếu trong khoảng -128..127 |
| `long` → `int` | Không | Chỉ khớp nếu trong khoảng `Integer.MIN_VALUE`..`Integer.MAX_VALUE` |
| `double` → `int` | Không | Chỉ khớp khi giá trị hữu hạn, nguyên và biểu diễn được bằng int |
| `int` → `float` | Không, có thể mất bit độ chính xác | Chỉ khớp khi chuyển đổi là *exact* với giá trị cụ thể |
| `long` → `double` | Không, nhiều số nguyên lớn mất chính xác | Chỉ khớp khi chuyển đổi là *exact* với giá trị cụ thể |

Bảng này mô tả **ngữ nghĩa của preview JDK 24** để người học hiểu kiểm tra chuyển đổi an toàn. Các chuyển đổi nguyên thủy chuẩn của Java vẫn tồn tại sau khi nhánh preview bị loại bỏ; việc gỡ bỏ liên quan đến **cú pháp và cơ chế so khớp trong pattern**, không phải xóa khả năng cast primitive vốn có.

### 5.2. Ví dụ JDK 24 preview có thể thử lại trên JDK 24

```java
// Preview24Example.java — chỉ thử nghiệm với JDK 24.
public class Preview24Example {
    record Measure(long sequence, double value) {}

    static void inspect(Object source) {
        if (source instanceof Measure(int seq, int whole)) {
            System.out.println("Có thể biểu diễn bằng int: "
                    + seq + ", " + whole);
        } else {
            System.out.println("Không thể tách thành hai int chính xác");
        }
    }

    public static void main(String[] args) {
        inspect(new Measure(42L, 12.0));           // khớp
        inspect(new Measure(42L, 12.75));          // không khớp
        inspect(new Measure(2_147_483_648L, 12.0)); // không khớp
    }
}
```

Để biên dịch/chạy **đúng JDK 24**:

```bash
java --version
javac --enable-preview --release 24 Preview24Example.java
java --enable-preview Preview24Example
```

Đây là cú pháp nghiên cứu **lịch sử** của JEP 488. Không thể giả định file này biên dịch ở JDK 21 mà không đổi; cũng **không nên** coi `--enable-preview` là giải pháp giữ nguyên source khi JDK 28 gỡ tính năng. Nếu dùng JDK 27 để khảo sát trạng thái preview cuối, compiler/runtime phải cùng sử dụng cấu hình preview đúng **phiên bản 27**, không lấy `--release 24` để bật preview của JDK cũ trên compiler mới.

### 5.3. Vì sao cần quan tâm tính *exact*?

Trong Java, explicit cast nguyên thủy có thể thay đổi giá trị mà **không ném ngoại lệ**:

```java
int value = 1_000;
byte narrowed = (byte) value;
System.out.println(narrowed); // -24, đã mất thông tin
```

Các primitive type patterns preview cố gắng tránh việc tự động nhận một chuyển đổi mất thông tin. Nhưng với yêu cầu thực tế, **kiểm tra miền giá trị và quy tắc nghiệp vụ** vẫn quan trọng hơn một cú pháp ngắn. Ví dụ một số tiền `double` trông có vẻ nguyên cũng chưa đủ để coi là đơn vị tiền nguyên; cần định nghĩa đơn vị, phép làm tròn và độ chính xác ngay từ mô hình dữ liệu.

## 6. Cách thay thế ổn định khi cần chuyển đổi kiểu

Dùng **record pattern chuẩn** để phân rã và **kiểm tra rõ điều kiện** trước khi cast. Cách này hoạt động trên Java 21+ và không phụ thuộc primitive patterns preview.

```java
import java.util.Optional;

public class PortableMeasureExample {
    record Measure(long sequence, double value) {}
    record IntMeasure(int sequence, int value) {}

    static Optional<IntMeasure> toIntMeasure(Object source) {
        if (!(source instanceof Measure(var sequence, var value))) {
            return Optional.empty();
        }

        if (sequence < Integer.MIN_VALUE || sequence > Integer.MAX_VALUE) {
            return Optional.empty();
        }

        if (!Double.isFinite(value)
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || value != Math.rint(value)) {
            return Optional.empty();
        }

        return Optional.of(new IntMeasure((int) sequence, (int) value));
    }

    public static void main(String[] args) {
        System.out.println(toIntMeasure(new Measure(42L, 12.0)));
        System.out.println(toIntMeasure(new Measure(42L, 12.75)));
        System.out.println(toIntMeasure(new Measure(3_000_000_000L, 12.0)));
    }
}
```

Điểm đáng chú ý:

- `var sequence` có kiểu `long`; `var value` có kiểu `double` đúng theo record. Đây là hành vi **chuẩn**, không có chuyển đổi preview.
- Điều kiện phạm vi ngăn việc cắt cụt giá trị `long` khi đưa về `int`.
- `Double.isFinite` loại `NaN` và các giá trị vô cực; `Math.rint(value)` dùng để nhận biết giá trị nguyên trong ví dụ.
- Điều kiện ở đây phục vụ **yêu cầu nghiệp vụ “số hữu hạn, không có phần thập phân và nằm trong miền int”**. Nó **không tuyên bố** tương đương mọi quy tắc chi tiết của *exact testing conversion* preview, chẳng hạn khi ứng dụng cần phân biệt `+0.0` và `-0.0` theo bit.
- Nếu yêu cầu dữ liệu tài chính, ưu tiên biểu diễn đơn vị nhỏ nhất bằng kiểu nguyên thích hợp hoặc `BigDecimal` với quy tắc scale/rounding; không dựa vào phép so sánh `double` theo cảm tính.

**Trường hợp đơn giản hơn:** với `record Count(int value) {}`, thay preview `Count(byte b)` bằng:

```java
record Count(int value) {}

static void check(Object input) {
    if (input instanceof Count(var n)
            && n >= Byte.MIN_VALUE
            && n <= Byte.MAX_VALUE) {
        byte narrowed = (byte) n;
        System.out.println(narrowed);
    }
}
```

Đoạn này là **Java 21 chuẩn**. Nó biểu thị rõ điều kiện, giữ an toàn khi JDK nâng cấp hoặc loại bỏ các tính năng preview.

## 7. Phân biệt primitive component và wrapper component

```java
record A(int count) {}
record B(Integer count) {}
```

Với `A(var count)`, compiler suy ra `int`; một component primitive không thể là `null`. Với `B(var count)`, compiler suy ra `Integer`, vẫn có khả năng mang giá trị `null`. Record pattern không tự xác thực `Integer` có khác `null` hay không.

```java
record B(Integer count) {}

static int safeRead(Object input) {
    if (input instanceof B(var count) && count != null) {
        return count.intValue();
    }
    return 0; // hoặc chính sách lỗi theo hợp đồng của hệ thống
}
```

**Không dùng `B(int n)` như một cách thay thế bền vững cho việc kiểm tra `null` và unboxing.** Kiểu primitive pattern chuyển đổi từ wrapper thuộc cùng nhánh preview có thông báo gỡ bỏ. Việc xử lý `null` minh bạch giúp tránh `NullPointerException` khi unboxing không kiểm soát.

## 8. Một số lỗi cần tránh khi dùng record pattern

| Lỗi thường gặp | Vì sao xảy ra | Hướng giải quyết |
| --- | --- | --- |
| Cho rằng `Point(int x, int y)` là preview trên Java 24 | Nhầm component cùng kiểu với primitive conversion patterns | Cú pháp cùng kiểu đã ổn định từ Java 21 |
| Viết `record R(long value)` rồi dùng `R(int v)` trong code mới | Dựa vào JEP 488 preview và nhánh đã thông báo sẽ gỡ | Dùng `R(var v)` rồi kiểm tra phạm vi/cast tường minh |
| Đặt sai số lượng thành phần | Record pattern yêu cầu số component khớp định nghĩa record | Đọc lại khai báo record, tránh giả định cấu trúc |
| Nhầm `var` là kiểu `Object` hoặc tự chuyển `double` sang `int` | `var` suy ra **kiểu đã khai báo** của component | Xác nhận kiểu từng component trước khi dùng |
| Quên xử lý `null` ở record lồng nhau | Record pattern lồng nhau không match một reference `null` | Validate đầu vào hoặc thêm nhánh xử lý |
| Ép kiểu `long`/`double` rồi mới kiểm tra | Thông tin có thể đã bị cắt hoặc làm tròn | Kiểm tra nguyên bản trước khi cast |
| Dùng `--enable-preview` cho mọi bài record | Cờ này chỉ cần cho tính năng thực sự preview trên JDK tương ứng | Chỉ bật khi nghiên cứu đúng preview, bỏ ở mã chuẩn |
| Coi preview tại JDK 27 như API tương lai đã chốt | Nhánh primitive patterns đã có quyết định dừng phát triển | Đọc thông báo 11/11/2026 và chuẩn bị loại bỏ cú pháp |

**Lưu ý về `switch`**: các pattern có chuyển đổi có điều kiện không bao phủ toàn bộ miền giá trị nên khi dùng với `switch expression` cần các case khác hoặc `default` để exhaustiveness phù hợp. Điều này không thay thế được các kiểm tra nghiệp vụ sau khi trích xuất component.

## 9. Thực hành đọc dữ liệu và định hướng nâng cấp

### Bài tập A — nhận diện cú pháp còn bền vững

Với:

```java
record SensorPoint(int x, int y) {}
record Sampling(long index, double value) {}
```

Xác định đoạn nào được Java 21 hỗ trợ:

```java
// A
if (obj instanceof SensorPoint(int x, int y)) { /* ... */ }

// B
if (obj instanceof Sampling(var n, var v)) { /* ... */ }

// C — JDK 24 preview; đã thông báo gỡ trong JDK 28
if (obj instanceof Sampling(int n, int v)) { /* ... */ }
```

**Gợi ý:** A/B dùng đúng kiểu component hoặc suy luận từ component. C yêu cầu thử nghiệm chuyển kiểu `long` → `int` và `double` → `int`.

### Bài tập B — phân rã cấu trúc nhiều cấp

Tạo:

```java
record Coords(double lat, double lon) {}
record Sample(String id, Coords coords, int quality) {}
```

Viết `if (input instanceof Sample(String id, Coords(double lat, double lon), int q))` để xuất dữ liệu trong nhánh khớp; thử `coords == null` và đối tượng đầu vào khác kiểu. Viết phiên bản sử dụng `var` rồi xác nhận compiler suy ra `double` và `int`.

### Bài tập C — thay primitive preview bằng code chuẩn

Giả sử đang duy trì ứng dụng JDK 24 có `Sample(long count)` và `if (obj instanceof Sample(int n))`. Viết phiên bản:

1. Phân rã với `Sample(var count)`.
2. Kiểm tra miền `Integer.MIN_VALUE` đến `Integer.MAX_VALUE`.
3. Chỉ sau đó cast sang `int`.
4. Chạy test biên `-2_147_483_649L`, `-2_147_483_648L`, `2_147_483_647L`, `2_147_483_648L`.

### Bài tập D — dữ liệu thực và giá trị số đặc biệt

Kiểm thử một record `Reading(double value)` với `12.0`, `12.75`, `Double.NaN`, `Double.POSITIVE_INFINITY`, `Double.NEGATIVE_INFINITY`, `-0.0` và giá trị ngoài miền `int`. Viết chính sách nghiệp vụ rõ ràng: giá trị nào được chuyển, trường hợp nào báo lỗi, có giữ phân biệt dấu của zero hay không. Không ép mọi vấn đề sang cast đơn giản.

### Checklist nâng cấp khi gặp mã dùng preview của JDK 24

- Kiểm tra chính xác version JDK đang biên dịch và JVM đang chạy; xác định đoạn nào dùng JEP 488 thay vì record pattern chuẩn.
- Thay primitive conversion pattern bằng **record pattern đúng kiểu/`var` + kiểm tra tường minh**; xác nhận hành vi với các giá trị biên.
- Kiểm tra `--enable-preview` trong compiler, runtime, IDE, CI và test runner. **Chỉ gỡ cờ** khi không còn tính năng preview nào khác cần nó.
- Đối chiếu kế hoạch chuyển sang JDK 28 hoặc mới hơn với release notes lúc phiên bản đó phát hành; thông báo ngày 11/11/2026 cho biết nhánh primitive patterns **dự kiến bị loại bỏ**, không phải đã bị loại khỏi JDK 27.
- Kiểm thử lại serialization, module/classpath, dependency và các API cụ thể của JDK mới theo quy trình nâng cấp bình thường.

## 10. Tài liệu chính thức

1. [OpenJDK JEP 440 — Record Patterns](https://openjdk.org/jeps/440) — chuẩn từ Java 21, dùng cho ví dụ nền tảng.
2. [Oracle Java 24 — Record Patterns](https://docs.oracle.com/en/java/javase/24/language/record-patterns.html) — `record pattern`, `var`, nested patterns; phân biệt phần primitive preview.
3. [OpenJDK JEP 488 — Primitive Types in Patterns, instanceof, and switch (Second Preview)](https://openjdk.org/jeps/488) — mục tiêu và phạm vi thử nghiệm ở JDK 24.
4. [Oracle Java 24 — JLS preview specification](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — testing conversion và exactness ở Java 24.
5. [Oracle Java 24 — Safe Casting with instanceof and switch](https://docs.oracle.com/en/java/javase/24/language/safe-casting-instanceof-and-switch.html) — ví dụ cast nguyên thủy có thể mất thông tin.
6. [Oracle Java 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) và [JEP 532](https://openjdk.org/jeps/532) — xác nhận primitive patterns vẫn ở **fifth preview** của JDK 27.
7. [Inside Java, 11/11/2026 — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — thông báo chính thức dừng phát triển và dự kiến gỡ khỏi JDK 28.

**Điều cần ghi nhớ:** Trong Java 24, dùng primitive trong record pattern có **hai ý nghĩa khác nhau**: trích xuất component bằng **đúng kiểu** là tính năng ổn định từ Java 21, còn **kiểm tra/chuyển sang một kiểu nguyên thủy khác ngay trong pattern** thuộc JEP 488 preview. Với thông tin cập nhật tháng 11/2026, chỉ nên xây mã cần duy trì lâu dài dựa trên phần ổn định và phép kiểm tra chuyển đổi rõ ràng.
