# Ảnh hưởng của boxing, unboxing và `null` trong pattern matching

## 1. Bối cảnh: Java 24 mở rộng pattern matching sang kiểu nguyên thủy

Trong Java, các kiểu nguyên thủy như `int`, `long`, `double` và `boolean` lưu giá trị trực tiếp, còn các kiểu bao (*wrapper*) như `Integer`, `Long`, `Double` và `Boolean` là **kiểu tham chiếu** và có thể mang giá trị `null`. Hai phép chuyển đổi quen thuộc là:

- **Boxing:** `int` → `Integer`, `double` → `Double`, v.v.
- **Unboxing:** `Integer` → `int`, `Double` → `double`, v.v.

Trước khi primitive patterns được giới thiệu, nhiều chương trình phải kiểm tra loại wrapper rồi tự unbox hoặc ép kiểu. **JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)** của **Java 24** mở rộng *testing context* để mẫu kiểu nguyên thủy có thể tham gia `instanceof`, `switch` và record patterns. Quá trình so khớp xét **kiểu và tính chính xác của phép chuyển đổi**, chứ không chỉ so tên kiểu.

Trong chương **Pattern với kiểu nguyên thủy** của module `JAVA_VERSION_JAVA24`, việc hiểu boxing, unboxing và `null` đặc biệt hữu ích khi xử lý dữ liệu có giá trị tùy chọn, nhận `Object` hoặc wrapper từ API, và kiểm tra giá trị trước khi chuyển sang kiểu hẹp hơn. Đây là một khả năng khác với các API đã ổn định trong Java 24 như Stream Gatherers và Class-File API.

> **Trạng thái tại tháng 11/2026:** Primitive types in patterns **vẫn là preview**, chưa phải tính năng Java chuẩn: Java 24 dùng **JEP 488 (preview lần 2)**, Java 25 dùng **JEP 507 (lần 3)**, Java 26 dùng **JEP 530 (lần 4)** và Java 27 dùng **JEP 532 (lần 5)**. Java 26 đã tinh chỉnh quy tắc *unconditional exactness* và *dominance*; Java 27 tiếp tục preview với thiết kế từ Java 26. Vì thế, không suy luận rằng bật preview của một phiên bản JDK sẽ cho phép tái sử dụng nguyên trạng bytecode preview phiên bản khác. Với phần mềm cần bảo trì lâu dài, ưu tiên JDK đang được hỗ trợ (ví dụ Java 25 LTS) và giữ phần phụ thuộc preview có thể thay thế.

## 2. Phân biệt boxing, unboxing và testing conversion

| Khái niệm | Ví dụ | Hệ quả |
| --- | --- | --- |
| Boxing | `Integer boxed = 42;` | Từ giá trị `int` tạo hoặc sử dụng wrapper `Integer`; wrapper là đối tượng, có thể được gán vào biến tham chiếu. |
| Unboxing | `int raw = boxed;` | Lấy giá trị `int` từ `Integer`; nếu `boxed == null` thì ném `NullPointerException`. |
| Reference type pattern | `obj instanceof Integer i` | Kiểm tra giá trị tham chiếu có phù hợp `Integer`; `null` **không khớp** trong `instanceof`. |
| Primitive type pattern | `boxed instanceof int i` | Thử unbox và bind biến kiểu `int` **chỉ khi phép thử khớp**; với `null`, phép thử trả về `false`. |
| Testing conversion | `large instanceof byte b` | Có thể thử chuyển kiểu hẹp; chỉ khớp khi chuyển đổi **exact** (không mất thông tin). |

**Khác biệt cốt lõi:** `(byte) 300` là ép kiểu thông thường, có thể cho kết quả bị tràn. `300 instanceof byte b` là phép thử và **không khớp** vì không có kết quả `byte` chính xác tương đương 300.

Java 24 JLS mục **5.7 – Testing Contexts** cho phép nhiều chuyển đổi hơn assignment thông thường: widening/narrowing primitive, boxing, boxing rồi widening reference; từ reference có thể widening/narrowing reference và unboxing, đôi khi thêm widening primitive. Tuy nhiên, **không phải mọi chuỗi chuyển đổi tùy ý đều hợp lệ**.

### Hai lớp kiểm tra

1. **Compile time:** Có *testing conversion* hợp lệ giữa kiểu tĩnh của biểu thức nguồn và kiểu đích không? Nếu không có, compiler báo lỗi; pattern không được chạy.
2. **Runtime:** Với giá trị cụ thể, phép chuyển đổi có **exact** hay không? Nếu không khớp, kết quả của pattern là `false` và biến pattern không được bind. Trong testing context, phép unboxing thất bại do `null` không được trả ra thành một giá trị nguyên thủy.

Tính *exact* được xác định theo quy tắc của đặc tả, kể cả các trường hợp dấu của số không, `NaN` hoặc mất độ chính xác dấu phẩy động. Không nên tự dùng so sánh đơn giản bằng một vòng ép kiểu đi và về để mô phỏng đầy đủ thuật toán của JLS.

## 3. Boxing trong `instanceof`: từ primitive sang wrapper

Với **JDK 24 đã bật preview**, có thể viết:

```java
int count = 42;

if (count instanceof Integer boxed) {
    System.out.println(boxed.getClass().getSimpleName()); // Integer
    System.out.println(boxed.intValue());                  // 42
}

short small = 7;
if (small instanceof Number number) {
    System.out.println(number); // 7
}
```

- `count` có kiểu `int`. Pattern `Integer boxed` dùng **boxing `int` → `Integer`**, sau đó bind một biến kiểu tham chiếu. Chuyển đổi này exact về mặt giá trị.
- `small` có kiểu `short`. Pattern `Number number` cho phép **boxing `short` → `Short`**, rồi widening reference `Short` → `Number`. Không có phép đổi thành `Integer` trên đường đi.
- Khi chỉ muốn kiểm tra hoặc thao tác số nguyên thủy, hãy ưu tiên giữ kiểu primitive; boxing chỉ cần khi API hoặc pattern yêu cầu kiểu tham chiếu. Tránh kết luận rằng mỗi lần boxing chắc chắn cấp phát một đối tượng mới, vì runtime có thể tái sử dụng hoặc tối ưu hóa wrapper.

**Không có “boxing chéo wrapper” tự động**:

```java
int n = 42;

// LỖI BIÊN DỊCH: int không boxing thành Long.
// boolean wrong = n instanceof Long;

// Đúng nếu muốn kiểm tra giá trị int có thể chuyển chính xác sang long:
boolean exact = n instanceof long;
System.out.println(exact); // true
```

`Integer` cũng không tự biến thành `Long` chỉ vì cả hai cùng kế thừa `Number`. Nếu nghiệp vụ yêu cầu đổi kiểu số, phải phân biệt rõ phép thử trên primitive với phép thử class của wrapper.

## 4. Unboxing trong `instanceof`: từ wrapper sang primitive

`Integer` không chứa “một primitive có thể null”; nó là **tham chiếu tới wrapper**, còn kiểu `int` luôn có giá trị.

```java
Integer present = Integer.valueOf(42);
Integer absent = null;

if (present instanceof int value) {
    System.out.println(value + 1); // 43; value có kiểu int
}

System.out.println(absent instanceof int value); // false
System.out.println(absent instanceof Integer value); // false
```

Đối với giá trị không null, `present instanceof int value` thực hiện testing conversion `Integer` → `int` (unboxing), nên bind `value` khi chuyển đổi exact. Với `absent`:

- `absent instanceof int value` trả về **`false`**; không gọi unboxing như một phép gán thông thường cần hoàn thành.
- `absent instanceof Integer value` cũng trả về **`false`**, bởi **top-level type pattern** trong `instanceof` không khớp với `null`.
- Không có “`int` bằng `null`” sau khi match thất bại, và biến `value` không thể được dùng ngoài phạm vi mà compiler chứng minh phép so khớp thành công.

Đối chiếu với **unboxing trực tiếp**:

```java
Integer absent = null;

// Ném NullPointerException:
// int value = absent;

// An toàn hơn: kiểm tra null theo chủ đích.
int value = absent != null ? absent.intValue() : 0;
System.out.println(value); // 0
```

Trong đoạn cuối, giá trị 0 là **giá trị mặc định theo chính sách ứng dụng**, không phải kết quả mà primitive pattern tự cung cấp. Nếu `null` có ý nghĩa “chưa nhập dữ liệu”, đừng âm thầm thay bằng 0 khi hai trạng thái cần được phân biệt.

### Chuyển từ wrapper sang primitive rộng hơn

```java
Integer original = 1_000;

if (original instanceof long widened) {
    System.out.println(widened); // 1000
}
```

Từ `Integer`, phép thử gồm unboxing ra `int` rồi widening primitive ra `long`: với giá trị không null, nó giữ nguyên giá trị. Ngược lại, không được giả định mọi wrapper đều có thể được unbox rồi ép hẹp tùy ý chỉ bằng cách thay tên primitive trong pattern; **khả năng chuyển đổi còn phụ thuộc kiểu tĩnh nguồn** và các chuỗi chuyển đổi hợp lệ ở JLS mục 5.7.

## 5. So khớp với `Object` hoặc `Number` chứa wrapper

Các API tổng quát thường trả về `Object` hoặc `Number`. Primitive pattern có thể kiểm tra kiểu wrapper thực tế qua testing conversion thay vì ép kiểu mù quáng:

```java
Object rawValue = Integer.valueOf(123);

if (rawValue instanceof int n) {
    System.out.println("Giá trị nguyên: " + n); // 123
}

Object missing = null;
System.out.println(missing instanceof int n); // false
```

Khi `rawValue` có kiểu tĩnh `Object`, pattern `int` có thể sử dụng một **checked narrowing reference conversion** tới wrapper tương ứng rồi unboxing. Với đối tượng `Integer` phù hợp, phép thử khớp; nếu kiểu runtime không phù hợp, phép thử không khớp và không nên thay bằng ép kiểu trực tiếp `(Integer) rawValue` rồi unbox.

Ví dụ ứng dụng:

```java
static String parseStatus(Object input) {
    if (input == null) {
        return "không có dữ liệu";
    }
    if (input instanceof int status) {
        return status == 200 ? "OK" : "HTTP " + status;
    }
    return "không phải mã trạng thái Integer";
}
```

Nếu cần chấp nhận cả `Short`, `Long`, `BigInteger` và các biểu diễn số khác, phải nêu rõ chính sách chuyển đổi. Đừng coi mọi giá trị `Number` là một `Integer` hoặc dùng `intValue()` mà không đánh giá nguy cơ mất độ chính xác.

## 6. `null` trong `switch`: khác với `instanceof`

Trong **Java 24** với primitive patterns preview, `switch` có thể dùng selector primitive hoặc reference; có thể dùng `case` với primitive pattern và guard. Khi selector là kiểu tham chiếu có thể null, **xử lý `case null` riêng**.

```java
static String describe(Object input) {
    return switch (input) {
        case null     -> "không có giá trị";
        case int n    -> "Integer được unbox: " + n;
        case String s -> "chuỗi: " + s;
        default       -> "kiểu khác";
    };
}
```

Kết quả dự kiến:

| Đầu vào | Nhánh được chọn |
| --- | --- |
| `describe(null)` | `case null` |
| `describe(Integer.valueOf(42))` | `case int n`, biến `n` chứa 42 |
| `describe("hello")` | `case String s` |
| `describe(Boolean.TRUE)` | `default` |

Ở đây `Object` có thể mang giá trị runtime là `Integer` hoặc các loại khác; `case int n` thử chuyển đổi tương ứng, còn `case null` xử lý trường hợp không có đối tượng. **`default` không được dùng như cách ngầm bắt mọi `null`.** Khi selector của `switch` là reference, thiếu `case null` thường gây `NullPointerException` nếu đầu vào null. Đặc tả preview Java 24 còn mô tả trường hợp **`MatchException`** khi một `switch` được coi là exhaustive theo primitive pattern nhưng gặp giá trị null nằm ngoài miền primitive; cách chắc chắn nhất vẫn là xử lý null tường minh. Xem JLS mục **14.11.1.1** và Oracle *Null case Labels*.

### Dùng `Integer` với guard và một nhánh riêng cho `null`

```java
static String classify(Integer amount) {
    return switch (amount) {
        case null               -> "chưa có số liệu";
        case int n when n < 0   -> "âm: " + n;
        default                 -> "không âm";
    };
}
```

- `case null` xử lý wrapper vắng mặt **trước khi cần một giá trị primitive**.
- `case int n when n < 0` chỉ bind `n` nếu phép thử `Integer` → `int` khớp; guard hoạt động với `n` kiểu `int`.
- `default` xử lý các giá trị không âm còn lại, **không thay thế** `case null`.

Với **selector primitive**, ví dụ `switch (intValue)`, Java không có giá trị null để so sánh và không thể thêm `case null` cho selector đó.

### Trường hợp `Boolean` và `boolean`

`Boolean` có ba trạng thái ứng dụng thường gặp: `true`, `false` và `null`; kiểu primitive `boolean` chỉ có hai giá trị. Java 24 preview cho phép dùng cả `boolean` hoặc `Boolean` làm selector của `switch`:

```java
static String approval(Boolean approved) {
    return switch (approved) {
        case null  -> "chưa xác nhận";
        case true  -> "đã duyệt";
        case false -> "từ chối";
    };
}
```

Không unbox `approved` thành `boolean` trước khi kiểm tra null; nếu làm vậy, nhánh `case null` sẽ không còn cơ hội xử lý giá trị vắng mặt.

## 7. `null` trong record patterns: điểm dễ nhầm với `instanceof`

Record pattern có thể tách các thành phần của record. Với thành phần kiểu wrapper, **primitive pattern không khớp nếu giá trị thành phần là null**, còn một **reference type pattern lồng trực tiếp và unconditional** có thể **null-matching** theo quy tắc của JLS.

```java
record Reading(Integer count) {}

static String inspect(Object candidate) {
    if (candidate instanceof Reading(int n)) {
        return "có số: " + n;
    }
    if (candidate instanceof Reading(Integer boxed)) {
        return boxed == null ? "count = null" : "count = " + boxed;
    }
    return "không phải Reading";
}
```

Thử các trường hợp:

| Giá trị truyền vào | `Reading(int n)` | `Reading(Integer boxed)` | Kết quả |
| --- | --- | --- | --- |
| `new Reading(7)` | Khớp, `n = 7` | Không cần xét | `có số: 7` |
| `new Reading(null)` | Không khớp | Khớp, `boxed = null` | `count = null` |
| `null` | Không khớp | Không khớp vì record bên ngoài là null | `không phải Reading` |
| `"text"` | Không khớp | Không khớp | `không phải Reading` |

**Giải thích:** `Reading(int n)` cần lấy giá trị nguyên thủy từ `Integer`; `null` không thể cung cấp một `int`. Trái lại, `Reading(Integer boxed)` có pattern thành phần kiểu tham chiếu tương ứng **chính xác** với kiểu thành phần `Integer`, nên trong vị trí *nested type pattern* này có thể bind `null`.

Điểm khác biệt này **không mâu thuẫn** với `absent instanceof Integer x` trả về false: đó là **top-level type pattern**; điều kiện null-matching của JLS chỉ áp dụng cho **kiểu tham chiếu đủ điều kiện nằm trực tiếp trong record pattern**. Ngay cả khi thành phần có thể null, **toàn bộ record pattern không khớp với một record reference null**.

## 8. Guard `when` có thể unbox `Boolean` và ném ngoại lệ

Pattern testing có cơ chế thất bại an toàn khi một wrapper null không thể trở thành primitive. **Đừng suy ra rằng mọi thao tác trong `when` đều tự động an toàn với `null`.**

JLS cho phép guard của `case` trả về `boolean` hoặc **`Boolean`**; nếu guard cho `Boolean`, Java **unbox** nó để quyết định nhánh. Một guard trả về null gây **`NullPointerException`**.

```java
static String unsafeGuard(Object source, Boolean enabled) {
    return switch (source) {
        case null               -> "không có dữ liệu";
        case int n when enabled -> "cho phép: " + n; // enabled = null sẽ NPE
        default                 -> "từ chối";
    };
}
```

Sửa an toàn nếu chỉ giá trị **`Boolean.TRUE`** mới có nghĩa được phép:

```java
static String safeGuard(Object source, Boolean enabled) {
    return switch (source) {
        case null -> "không có dữ liệu";
        case int n when Boolean.TRUE.equals(enabled)
            -> "cho phép: " + n;
        default -> "từ chối";
    };
}
```

`Boolean.TRUE.equals(null)` trả về `false`, không unbox tham số `enabled`. Trong code thật, nếu `null` mang ý nghĩa “trạng thái chưa xác định”, có thể xử lý trường hợp đó bằng một nhánh hoặc điều kiện riêng thay vì coi là `false`.

Ngoài `when`, các biểu thức như `if (enabled)`, `enabled && condition` hoặc `boolean b = enabled` cũng cần lưu ý unboxing khi `enabled == null`.

## 9. Bảng dự đoán hành vi: khớp, không khớp hay lỗi

Các ví dụ sau giả định compiler **JDK 24**, bật preview. Những dòng ghi lỗi biên dịch là ví dụ phản chứng, không ghép trực tiếp vào chương trình chạy.

| Biểu thức / tình huống | Kết quả | Lý do |
| --- | --- | --- |
| `int n = 10; n instanceof Integer` | `true` | Boxing `int` → `Integer`. |
| `short s = 10; s instanceof Number` | `true` | Boxing `short` → `Short`, widening reference → `Number`. |
| `int n = 10; n instanceof Long` | **Lỗi biên dịch** | Không có testing conversion `int` → `Long` qua boxing chéo wrapper. |
| `Integer x = 10; x instanceof int` | `true` | Unboxing hợp lệ, exact. |
| `Integer x = null; x instanceof int` | `false` | Không thể bind primitive từ null; pattern test thất bại. |
| `Integer x = null; x instanceof Integer` | `false` | Top-level reference type pattern không khớp null. |
| `Integer x = null; int n = x;` | **`NullPointerException`** | Unboxing của phép gán trực tiếp. |
| `Object o = Integer.valueOf(10); o instanceof int` | `true` | Kiểm tra wrapper qua narrowing reference, sau đó unbox. |
| `int n = 127; n instanceof byte` | `true` | Chuyển `int` → `byte` exact đối với giá trị 127. |
| `int n = 128; n instanceof byte` | `false` | 128 ngoài miền `byte`. |
| `int n = 16_777_217; n instanceof float` | `false` | `float` không biểu diễn chính xác số nguyên này. |
| `Integer x = null; switch (x)` có `case null` | Vào nhánh null | Xử lý null tường minh trước pattern primitive. |
| `when someNullableBoolean` với `Boolean` null | **`NullPointerException`** | Guard unboxing `Boolean`. |

**Cần nhớ:** `instanceof` primitive là phép thử **có kiểm tra tính exact**, không tương đương `(T) value` và không phải cách ép kiểu “mềm” cho mọi biểu diễn `Number`.

## 10. Bài thực hành chạy được trên JDK 24

Tạo file **`BoxingNullPatterns.java`**:

```java
public class BoxingNullPatterns {
    record Reading(Integer count) {}

    static String describe(Object value) {
        return switch (value) {
            case null      -> "NULL";
            case int n     -> "INT:" + n;
            case String s  -> "STRING:" + s;
            default        -> "OTHER";
        };
    }

    static String inspectRecord(Object value) {
        if (value instanceof Reading(int n)) {
            return "COUNT:" + n;
        }
        if (value instanceof Reading(Integer n)) {
            return n == null ? "COUNT:NULL" : "COUNT:" + n;
        }
        return "NOT_READING";
    }

    public static void main(String[] args) {
        int raw = 42;
        if (raw instanceof Integer boxed) {
            System.out.println("BOXED:" + boxed);
        }

        Integer present = 42;
        if (present instanceof int unboxed) {
            System.out.println("UNBOXED:" + unboxed);
        }

        Integer absent = null;
        System.out.println("NULL_PATTERN:" + (absent instanceof int n));
        System.out.println(describe(Integer.valueOf(9)));
        System.out.println(describe(null));
        System.out.println(inspectRecord(new Reading(null)));
        System.out.println(inspectRecord(new Reading(5)));
    }
}
```

Biên dịch và chạy **bằng chính JDK 24**:

```bash
java -version
javac -version
javac --enable-preview --release 24 BoxingNullPatterns.java
java --enable-preview BoxingNullPatterns
```

Đầu ra mong đợi:

```text
BOXED:42
UNBOXED:42
NULL_PATTERN:false
INT:9
NULL
COUNT:NULL
COUNT:5
```

**Lưu ý về môi trường:** `--enable-preview` cần thiết lúc **compile và run** đối với JEP 488. Nếu chạy source-file mode trên JDK 24, có thể dùng `java --enable-preview --source 24 BoxingNullPatterns.java`. Không dùng `javac --enable-preview --release 24` trên compiler JDK 25/26/27 để bật lại preview của JDK 24: JDK chỉ cho phép preview của **phiên bản compiler hiện hành**.

Nếu cần kiểm thử trên **JDK 27**, dùng compiler và runtime JDK 27 với `--enable-preview --release 27`, và kiểm tra lại hành vi theo **JEP 532**; một số quy tắc dominance/exhaustiveness đã được tinh chỉnh ở JDK 26. Không phát hành mã preview Java 24 như thể đó là API/ngôn ngữ đã ổn định trên tất cả JDK mới hơn.

## 11. Lỗi thường gặp, lựa chọn thay thế và checklist

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| `primitive patterns are a preview feature and are disabled by default` hoặc tương đương | Chưa bật preview cho Java 24 | Sử dụng `--enable-preview --release 24` khi biên dịch và `--enable-preview` khi chạy trên JDK 24; đồng bộ IDE/build/CI. |
| `NullPointerException` khi `Integer` null | Có unboxing trực tiếp trong phép gán, toán tử số hoặc phương thức | Kiểm tra null trước khi unbox; phân biệt giá trị thiếu với số 0. |
| `NullPointerException` trong `when` | Guard `Boolean` trả về null, Java unbox thành `boolean` | Dùng `Boolean.TRUE.equals(flag)` hoặc chính sách null tường minh. |
| `switch` với wrapper null không đi vào `default` | `default` không phải nhãn null | Thêm `case null` khi selector là kiểu tham chiếu có thể null. |
| `instanceof int` trả về `false` dù có số | Kiểu wrapper runtime không phù hợp hoặc testing conversion không exact | Kiểm tra kiểu tĩnh, kiểu runtime và miền giá trị; không giả định mọi `Number` đều là `Integer`. |
| Biên dịch lỗi với `int instanceof Long` | Boxing từ `int` chỉ có wrapper tương ứng `Integer`, không tự đổi wrapper | Kiểm tra mục tiêu; nếu muốn thử chuyển số primitive, dùng pattern kiểu primitive thích hợp. |
| Switch preview bị lỗi dominance hoặc không exhaustive sau khi đổi JDK | Quy tắc này đã được điều chỉnh trong các preview JEP 530/532 | Biên dịch/test riêng với JDK đích; xem release note và JLS preview tương ứng. |

**Khi không muốn phụ thuộc preview**, vẫn có thể dùng pattern matching với reference types đã chuẩn hóa:

```java
static String portable(Object value) {
    if (value instanceof Integer boxed) {
        return "Giá trị int: " + boxed.intValue();
    }
    return value == null ? "thiếu dữ liệu" : "kiểu khác";
}
```

Giải pháp này sử dụng reference type pattern (đã chuẩn hóa từ Java 16), chạy được trên nhiều bản JDK còn được hỗ trợ mà không cần bật preview. Sử dụng primitive pattern khi nó làm logic an toàn và rõ ràng hơn, đồng thời chấp nhận chính sách version-specific.

**Checklist ôn tập:**

- [ ] Phân biệt primitive không thể null với wrapper có thể null.
- [ ] Nêu được vì sao `int` → `Integer` là boxing, nhưng `int` → `Long` không phải boxing hợp lệ.
- [ ] Giải thích `Integer null instanceof int` trả về `false`, còn `int n = nullableInteger` có thể ném `NullPointerException`.
- [ ] Biết dùng `case null` trong `switch` với selector tham chiếu và tránh `Boolean` null trong `when`.
- [ ] Phân biệt top-level type pattern với nested reference type pattern trong record khi xét null-matching.
- [ ] Dùng `--enable-preview` đúng compiler/runtime JDK 24; khi đổi JDK, kiểm tra lại JEP và kiểm thử.

## Tài liệu tham khảo chính thức

1. [JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488) và [Oracle Java 24 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html): trạng thái của tính năng trong JDK 24.
2. [Oracle Java 24 JLS preview — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): **mục 5.7** (testing/exact conversion), **14.30** (pattern và null-matching), **14.11** (`switch`) và **15.20.2** (`instanceof`).
3. [Oracle Java 24 — Type Patterns](https://docs.oracle.com/en/java/javase/24/language/type-patterns.html), [Pattern Matching with switch](https://docs.oracle.com/en/java/javase/24/language/pattern-matching-switch.html) và [Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html): ví dụ cụ thể, null case, guard, dominance.
4. [Oracle Java 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) và [Oracle Java 27 — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html): **JEP 507/530/532**, tính năng vẫn ở preview trong Java 27.
5. [JEP 530 — Fourth Preview](https://openjdk.org/jeps/530) và [JEP 532 — Fifth Preview](https://openjdk.org/jeps/532): diễn tiến quy tắc exactness, dominance giữa các JDK.
