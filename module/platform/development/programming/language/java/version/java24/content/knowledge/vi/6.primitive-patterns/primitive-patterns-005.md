# Mở rộng `switch` cho `long`, `float`, `double` và `boolean` trong Java 24

## 1. Phạm vi bài học và trạng thái cần biết hiện nay

Trong Java 24, **JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)** thử nghiệm việc cho phép `switch` chọn nhánh trực tiếp trên `long`, `float`, `double`, `boolean` và các kiểu bao tương ứng `Long`, `Float`, `Double`, `Boolean`. Đây là một phần của chủ đề **Pattern với kiểu nguyên thủy**. Bài học giải thích cách hoạt động và các giới hạn của `switch` này trên **đúng JDK 24**, đồng thời chỉ ra cách triển khai bền vững khi nâng cấp ứng dụng.

> **Cập nhật quan trọng đến 29/11/2026:** Java 27 vẫn cung cấp primitive patterns dưới dạng **preview lần 5 (JEP 532)**, nhưng ngày **09/11/2026** nhóm thiết kế Java thông báo **dừng phát triển và sẽ loại bỏ toàn bộ preview này khỏi JDK 28**, ngay cả khi bật `--enable-preview`. [Inside Java đăng thông báo ngày 11/11/2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/); xem [thư gửi danh sách Amber ngày 09/11/2026](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/). **Không đưa cú pháp trong bài vào mã mới cần chạy lâu dài hoặc nhắm JDK 28.** Các ví dụ `switch (long/float/double/boolean)` dưới đây chỉ để tìm hiểu/kiểm chứng trên JDK 24–27 và chuẩn bị thay thế mã cũ. Cách thay thế ổn định nằm ở mục 7.

Khi hoàn thành bài, bạn có thể:

1. Nhận diện **selector**, `case` constant, **primitive type pattern**, `when` guard và tính **bao phủ toàn bộ** của `switch`.
2. Viết và chạy thử `switch` cho đủ bốn kiểu nguyên thủy bằng **JDK 24** với cờ preview đúng cách.
3. Phân tích lỗi sai kiểu hậu tố literal (`L`, `f`, `d`), nhãn trùng, nhánh không thể đạt tới và sự khác biệt của `-0.0`/`+0.0`/`NaN`.
4. Chọn cách thay thế không phụ thuộc preview khi bảo trì hoặc nâng cấp lên JDK mới hơn.

## 2. `switch` trước và trong Java 24 khác nhau thế nào?

`switch` dạng expression và cú pháp nhánh `case ... ->` đã là **tính năng Java chuẩn từ Java 14** (JEP 361). Pattern matching cho `switch` với kiểu tham chiếu đã là **tính năng chuẩn từ Java 21** (JEP 441). JEP 488 chỉ thử nghiệm **mở rộng các kiểu dữ liệu được phép làm selector và việc kết hợp kiểu nguyên thủy với pattern**, chứ không phải lần đầu giới thiệu toàn bộ `switch`.

| Loại selector | Với Java 21/22 theo đặc tả chính thức | JDK 24 + `--enable-preview` |
| --- | --- | --- |
| `byte`, `short`, `char`, `int` và wrapper tương ứng | Đã dùng được | Tiếp tục dùng được |
| `String`, enum, kiểu tham chiếu khác | Đã dùng được theo các quy tắc tương ứng | Tiếp tục dùng được |
| `long` / `Long` | Chưa được hỗ trợ trực tiếp trong `switch` chính thức | **Có**, thuộc JEP 488 preview |
| `float` / `Float` | Chưa được hỗ trợ trực tiếp trong `switch` chính thức | **Có**, thuộc JEP 488 preview |
| `double` / `Double` | Chưa được hỗ trợ trực tiếp trong `switch` chính thức | **Có**, thuộc JEP 488 preview |
| `boolean` / `Boolean` | Chưa được hỗ trợ trực tiếp trong `switch` chính thức | **Có**, thuộc JEP 488 preview |

Ví dụ ngắn nhất trên JDK 24 với preview:

```java
static String describe(long amount) {
    return switch (amount) {
        case 0L -> "khong";
        case 1L -> "mot";
        default -> "nhieu";
    };
}
```

Trong ví dụ trên, `amount` là **selector** thuộc kiểu `long`; `0L` và `1L` là **case constants** cũng thuộc kiểu `long`; `default` xử lý mọi giá trị còn lại. Cú pháp `->` không tự làm cho tính năng trở thành preview, nhưng **selector `long`** trên Java 24 là một phần của JEP 488.

## 3. Quy tắc tương thích kiểu của `case` trong Java 24

Với các selector mới, quy tắc của **`case` constant** chặt hơn nhiều so với gán biến bình thường: nó phải có **chính xác kiểu nguyên thủy** của selector; nếu selector là wrapper, nhãn phải có kiểu primitive tương ứng. Đừng kỳ vọng trình biên dịch tự chuyển một literal `int` thành `long`, `float` hay `double` trong `case`.

| Selector | Nhãn constant đúng | Ví dụ không hợp lệ | Lý do |
| --- | --- | --- | --- |
| `long` / `Long` | `case 0L`, `case 42L` | `case 0` | `0` có kiểu `int`, không phải `long` |
| `float` / `Float` | `case 0f`, `case 1.25f` | `case 0`, `case 1.25` | Lần lượt là `int`, `double` |
| `double` / `Double` | `case 0d`, `case 1.25d` | `case 0`, `case 1f` | Lần lượt là `int`, `float` |
| `boolean` / `Boolean` | `case true`, `case false` | `case 0`, `case 1` | Java không quy đổi số thành `boolean` |

Các nhãn có thể dùng **constant expression** cùng kiểu, không nhất thiết phải là literal trực tiếp. Ví dụ `static final long LIMIT = 10L;` có thể dùng trong `case LIMIT`, nếu thực sự là hằng số tại thời điểm biên dịch.

**Phân biệt nhãn constant với nhãn pattern:**

```java
static String classify(float value) {
    return switch (value) {
        case 0f -> "zero";                              // float constant
        case float x when x > 0f && x <= 10f -> "small"; // float type pattern + guard
        case float x -> "other";                         // pattern bao phủ phần còn lại
    };
}
```

`when` là điều kiện lọc bổ sung **sau nhãn pattern**, có thể dùng biến được pattern khai báo (`x`). Một nhãn `case float x` không có `when` có thể bao phủ toàn bộ tập giá trị `float`; do đó phải xếp các nhánh cụ thể và các nhánh có guard **trước** nhánh bao phủ tất cả. `case float x` đặt ở đầu sẽ làm các nhánh sau bị che khuất (*dominated*) và có thể gây lỗi biên dịch.

Nguồn: [JLS bổ sung cho JEP 488 trong Java 24 — §14.11.1](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html) và [Java 24 Language Updates — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html).

## 4. Chương trình mẫu dùng cả bốn kiểu trên JDK 24

Lưu đoạn sau vào file `PrimitiveSwitch24.java`. Đây là **mã preview của JDK 24** để thử nghiệm và phân tích; đừng chép nguyên vào ứng dụng nhắm Java 28.

```java
public class PrimitiveSwitch24 {

    static String sizeOf(long count) {
        return switch (count) {
            case 0L -> "rong";
            case 1L -> "mot";
            case long n when n < 0L -> "khong hop le";
            case long n when n >= 1_000_000_000L -> "rat lon";
            case long n -> "binh thuong";
        };
    }

    static String floatValue(float value) {
        return switch (value) {
            case -0.0f -> "am khong";
            case 0.0f -> "duong khong";
            case float x when Float.isNaN(x) -> "NaN";
            case float x when x < 0f -> "am";
            case float x -> "con lai";
        };
    }

    static String doubleValue(double value) {
        return switch (value) {
            case 0d -> "duong khong";
            case double x when Double.isNaN(x) -> "NaN";
            case double x when x < 0d -> "am";
            case double x -> "con lai";
        };
    }

    static String permission(boolean allowed) {
        return switch (allowed) {
            case true -> "cho phep";
            case false -> "tu choi";
        };
    }

    public static void main(String[] args) {
        System.out.println(sizeOf(5_000_000_000L));
        System.out.println(floatValue(-0.0f));
        System.out.println(floatValue(Float.NaN));
        System.out.println(doubleValue(-2.5d));
        System.out.println(permission(true));
    }
}
```

Trên đúng **JDK 24**, biên dịch và chạy:

```bash
java --version
javac --version
javac --enable-preview --release 24 PrimitiveSwitch24.java
java --enable-preview PrimitiveSwitch24
```

Kết quả kỳ vọng:

```text
rat lon
am khong
NaN
am
cho phep
```

Hoặc thử không sinh `.class` bằng **source-file mode**:

```bash
java --enable-preview --source 24 PrimitiveSwitch24.java
```

Lệnh `javac` có thể in thông báo về preview; dùng `-Xlint:preview` nếu cần tìm vị trí sử dụng. Cờ preview phải được bật **cả khi compile và khi chạy** class dùng preview; riêng source-file mode xử lý cả hai trong một lệnh. `--release 24` trên JDK mới hơn không cho phép tái kích hoạt **preview của Java 24**: phải dùng JDK 24 để tái hiện hành vi đúng phiên bản.

### 4.1. `long`: không bị giới hạn bởi phạm vi `int`

`long` giữ giá trị nguyên 64 bit. Trong ứng dụng thật, dữ liệu như timestamp dạng epoch milliseconds, số byte, bộ đếm lớn và ID số có thể vượt `Integer.MAX_VALUE`. JEP 488 cho phép `switch (longValue)` ngay trong preview, giúp tránh ép `(int)` gây mất dữ liệu.

Trong hàm `sizeOf`, `case 0L`/`1L` khớp giá trị chính xác; `case long n when ...` dùng guard để kiểm tra **khoảng**; `case long n` cuối cùng bảo đảm còn một nhánh cho mọi giá trị. Khi viết code cần tương thích JDK 28, thay phần này bằng `if/else if`, vẫn giữ toàn bộ 64 bit.

### 4.2. `float`: không thể xem `case` như phép so sánh `==` thông thường

`float` biểu diễn số theo IEEE 754. Trong preview Java 24, các `case` constant kiểu floating point so khớp bằng **representation equivalence**, nên `+0.0f` và `-0.0f` được xem là **hai giá trị phân biệt trong `case`**, dù biểu thức Java `0.0f == -0.0f` trả về `true`.

Ví dụ `floatValue(-0.0f)` trả về `"am khong"`. Với **NaN**, các phép so sánh thông thường không cho kết quả như số hữu hạn; `Float.NaN == Float.NaN` là `false`. Khi cần kiểm tra rõ ràng và chuyển đổi sang mã ổn định, nên sử dụng `Float.isNaN(value)`. Một nhánh `case float x` không có guard ở cuối vẫn bảo đảm các giá trị chưa xử lý có đường đi.

Hai literal khác nhau trong source code có thể biểu diễn **cùng một giá trị `float`** sau làm tròn. Ví dụ dưới đây **không hợp lệ** trên JDK 24 vì hai nhãn `case` trùng theo representation equivalence:

```java
// Ví dụ cố tình sai, không đưa vào PrimitiveSwitch24.java
static String duplicate(float value) {
    return switch (value) {
        case 1.0f -> "one";
        case 0.999999999f -> "almost one"; // lỗi: trùng giá trị float sau làm tròn
        default -> "other";
    };
}
```

Trong xử lý tiền tệ, phép so sánh nhánh `float`/`double` chính xác thường không phù hợp; dùng `BigDecimal` với quy tắc làm tròn và kiểm tra rõ ràng, hoặc biểu diễn đơn vị nhỏ nhất dưới dạng số nguyên khi bài toán cho phép. Dù vậy, loại dữ liệu `BigDecimal` cũng không phải selector primitive của preview này.

### 4.3. `double`: tương tự `float`, nhưng độ chính xác khác

`double` sử dụng 64 bit và cũng có `NaN`, vô cực, `+0.0d` và `-0.0d`. Trong ví dụ `doubleValue`, `case 0d` có kiểu `double`; viết `case 0` sẽ gây lỗi kiểu nhãn. Nhánh `case double x when Double.isNaN(x)` xử lý NaN; nhánh `case double x when x < 0d` xử lý giá trị âm; nhánh cuối bao phủ những giá trị còn lại.

Với dữ liệu gần các ngưỡng số học, nên quyết định rõ quy tắc **epsilon, tolerance, precision, rounding** ở tầng nghiệp vụ. Pattern matching không làm biến mất sai số dấu phẩy động. Khi chuyển sang `if/else`, dùng `Double.isNaN`, `Double.isFinite`, `Double.compare` hoặc so sánh phù hợp với hợp đồng dữ liệu cụ thể.

### 4.4. `boolean`: hai nhãn là đủ

Trong `permission(boolean allowed)`, `case true` và `case false` đã bao phủ toàn bộ miền của `boolean`. Theo **JLS preview Java 24**, nếu một `switch` của `boolean`/`Boolean` đã có cả `case true`, `case false` thì **thêm `default` cũng là lỗi biên dịch**. Việc không có `default` ở đây là có chủ ý.

Với **`Boolean` (wrapper)**, còn một khả năng là **`null`**. Trên JDK 24 có thể xử lý tường minh:

```java
// Ví dụ bổ sung: Java 24 preview
static String permissionBoxed(Boolean value) {
    return switch (value) {
        case null -> "chua xac dinh";
        case true -> "cho phep";
        case false -> "tu choi";
    };
}
```

Không sao chép ví dụ wrapper vào mã mới nhắm JDK 28. Với ứng dụng bình thường, một nhánh kiểm tra `null` và `if (Boolean.TRUE.equals(value))` là cách tiếp cận ổn định hơn.

## 5. Bao phủ toàn bộ, thứ tự nhánh và nhãn `when`

**Switch expression** phải trả về kết quả trong mọi trường hợp hợp lệ. Với selector `long`/`float`/`double`, không thể chỉ viết một vài `case` constant rồi bỏ qua những giá trị còn lại. Sử dụng `default` hoặc một **type pattern bao phủ toàn bộ** thích hợp.

```java
static String classifyLong(long value) {
    return switch (value) {
        case 0L -> "zero";
        case long n when n > 0L -> "positive";
        case long n -> "negative";
    };
}
```

Nhãn có guard chỉ nhận những giá trị thỏa điều kiện. `case long n` không có guard ở cuối còn lại tất cả giá trị âm, vì số 0 và số dương đã được xử lý. Đổi thứ tự đặt `case long n` lên đầu sẽ che khuất các nhãn sau; trình biên dịch có thể báo nhánh *dominated*.

**Không** gắn `when` tùy ý vào một constant:

```java
// Sai cấu trúc: when dành cho pattern, không dùng trên nhãn constant
// case 0L when value >= 0L -> "zero";
```

Đối với một `switch statement` có **pattern label**, quy tắc bắt buộc bao phủ toàn bộ cũng được áp dụng, khác với một số `switch statement` kiểu cũ chỉ có `case` constant. Để mã dễ kiểm thử và đọc, ưu tiên cú pháp `case ... ->` thay vì `case ...:` với fall-through và `break` khi không cần thiết.

## 6. Các lỗi dễ gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `switch (longValue)` báo selector không hợp lệ | Đang dùng JDK không có tính năng hoặc chưa bật preview | Với mục đích tái hiện Java 24: dùng `javac --enable-preview --release 24`; với code mới: đổi sang `if/else` |
| `case 0` bị từ chối khi selector là `float` | `0` có kiểu `int` | Trong ví dụ preview Java 24 dùng `0f`; nếu chuyển sang `if`, dùng giá trị `float` phù hợp |
| `case 1f` bị từ chối khi selector là `double` | Literal `float` khác kiểu selector `double` | Dùng `1d` hoặc constant `double` |
| Các `case` số thực bị coi trùng nhau | Hai literal biểu diễn cùng giá trị sau làm tròn | Bỏ nhãn trùng; tránh điều hướng nghiệp vụ theo nhiều điểm nổi quá sát nhau |
| `case float x` đứng trước nhánh khác khiến nhánh sau lỗi | Nhánh không guard đã bao phủ toàn bộ kiểu | Đưa constant/guard lên trước, nhánh tổng quát xuống cuối |
| `switch (boolean)` có `case true`, `case false`, `default` báo lỗi | Trong preview, hai nhãn boolean đã toàn diện; `default` bị cấm trong trường hợp này | Bỏ `default`, hoặc thay bằng `if/else` ổn định |
| `Boolean` null gây lỗi hoặc hành vi không mong muốn | Kiểu wrapper cho phép `null`, còn primitive `boolean` thì không | Xử lý null minh bạch, ưu tiên validate đầu vào |
| Code chạy trên JDK 24 nhưng không build ở JDK 28 | Primitive patterns được thông báo sẽ bị loại bỏ trong JDK 28 | Chuyển hết switch primitive preview thành `if/else`, test trên bản JDK đích |

## 7. Cách thay thế ổn định nên dùng trong mã mới

Vì đã có thông báo rút tính năng, phương án an toàn là dùng **`if/else` với các kiểu nguyên thủy**, phép kiểm tra IEEE 754 chuyên dụng và toán tử ba ngôi cho trường hợp boolean đơn giản. Mã sau hoạt động bằng các cấu trúc Java chuẩn và **không phụ thuộc JEP 488**, phù hợp khi duy trì hệ thống dùng Java 24/25/26/27 hoặc khi chuẩn bị JDK 28.

Lưu vào `StablePrimitiveDispatch.java`:

```java
public class StablePrimitiveDispatch {

    static String sizeOf(long count) {
        if (count == 0L) return "rong";
        if (count == 1L) return "mot";
        if (count < 0L) return "khong hop le";
        if (count >= 1_000_000_000L) return "rat lon";
        return "binh thuong";
    }

    static String floatValue(float value) {
        if (Float.isNaN(value)) return "NaN";
        if (Float.floatToRawIntBits(value) == Float.floatToRawIntBits(-0.0f)) {
            return "am khong";
        }
        if (value == 0.0f) return "duong khong";
        if (value < 0.0f) return "am";
        return "con lai";
    }

    static String doubleValue(double value) {
        if (Double.isNaN(value)) return "NaN";
        if (Double.doubleToRawLongBits(value) == Double.doubleToRawLongBits(-0.0d)) {
            return "am khong";
        }
        if (value == 0.0d) return "duong khong";
        if (value < 0.0d) return "am";
        return "con lai";
    }

    static String permission(boolean allowed) {
        return allowed ? "cho phep" : "tu choi";
    }

    static String permissionBoxed(Boolean allowed) {
        if (allowed == null) return "chua xac dinh";
        return allowed ? "cho phep" : "tu choi";
    }

    public static void main(String[] args) {
        System.out.println(sizeOf(5_000_000_000L));
        System.out.println(floatValue(-0.0f));
        System.out.println(floatValue(Float.NaN));
        System.out.println(doubleValue(-2.5d));
        System.out.println(permission(true));
        System.out.println(permissionBoxed(null));
    }
}
```

Biên dịch/chạy **không bật preview** trên một JDK hỗ trợ các cú pháp Java ổn định được dùng ở đây:

```bash
javac StablePrimitiveDispatch.java
java StablePrimitiveDispatch
```

Kết quả:

```text
rat lon
am khong
NaN
am
cho phep
chua xac dinh
```

Phương án này giữ được trường hợp `-0.0` khác `+0.0` như ví dụ preview. `Float.floatToRawIntBits` và `Double.doubleToRawLongBits` cần thiết trong minh họa vì phép `== 0.0` **không phân biệt dấu zero**. Trong code sản phẩm, chỉ phân biệt dấu zero nếu dữ liệu nghiệp vụ thật sự yêu cầu; nếu không, cách kiểm tra `value == 0.0` thường dễ hiểu hơn. Không dùng `int` cast để giả lập `switch (long)` nếu giá trị có thể vượt 32 bit.

Nếu một chương trình cần **giữ `switch` chính thức** cho các trường hợp tổ hợp nhiều nhánh, có thể cân nhắc phân loại đầu vào thành enum hoặc `int` trạng thái trước rồi `switch` trên enum/int. Cách này tạo ra một tầng ý nghĩa rõ ràng hơn, nhưng phải giữ logic phân loại ở một chỗ và kiểm thử các biên để tránh vô tình đổi hành vi.

## 8. Tương thích phiên bản và quyết định nâng cấp

| Bản JDK | Trạng thái Primitive Types in Patterns, `instanceof`, and `switch` | Hành động hợp lý |
| --- | --- | --- |
| **23** | Preview lần 1 — JEP 455 | Chỉ đọc để hiểu lịch sử phát triển |
| **24** | **Preview lần 2 — JEP 488**, không có thay đổi đáng kể so với 23 | Dùng đúng JDK 24 và `--enable-preview` nếu cần tái hiện, kiểm thử, hoặc di trú mã cũ |
| **25** | Preview lần 3 — JEP 507 | Vẫn là thử nghiệm; không coi là API/cú pháp chuẩn |
| **26** | Preview lần 4 — JEP 530 | Có sửa định nghĩa *unconditionally exact* và kiểm tra dominance; phải biên dịch lại/test khi lên 26 |
| **27** | Preview lần 5 — JEP 532; không thay đổi đáng kể so với 26 | Có thể dùng để thử nghiệm, nhưng đã có quyết định ngừng phát triển tính năng |
| **28 (dự kiến)** | **Sẽ bị loại bỏ**, theo thông báo chính thức ngày 09–11/11/2026; chưa phải trạng thái một GA đã phát hành vào ngày viết bài | Thay toàn bộ primitive switch/pattern preview trước khi nâng cấp; `--enable-preview` sẽ không bật lại cú pháp đã bị gỡ |

Việc rút primitive patterns không đồng nghĩa toàn bộ thành quả của Project Amber bị hủy. Thông báo của nhóm thiết kế có đề cập hướng mới **Constant Patterns**, dự kiến giữ lại một phần khả năng match hằng số, bao gồm các ý tưởng mở rộng `switch` cho primitive. Tuy nhiên, tại thời điểm bài viết, đây là **định hướng đang được thảo luận**, không phải một tính năng Java chuẩn để dùng ngay, nên **không viết code sản phẩm dựa trên cú pháp giả định** của nó.

Khi nâng cấp từ Java 24:

1. **Tìm mã phụ thuộc JEP 488:** `switch` có selector `long`/`float`/`double`/`boolean`; `case long x`, `case float x`, `case double x`, `case boolean b`; và kiểm tra primitive dùng trong `instanceof` hoặc record patterns.
2. **Ghi lại hành vi phải giữ:** trùng literal floating point, NaN, vô cực, `-0.0`, các giá trị biên `Long.MIN_VALUE`/`MAX_VALUE`, `Boolean null`, thứ tự ưu tiên của guard.
3. **Chuyển sang cú pháp ổn định:** dùng `if/else` và các API chuẩn `Float`/`Double`, hoặc enum/trạng thái trung gian nếu thích hợp.
4. **Biên dịch lại bằng JDK đích**, chạy các kiểm thử hành vi cho mọi nhánh. Không dựa vào tính tương thích nhị phân của class file được tạo bằng preview JDK cũ.
5. **Loại `--enable-preview` khi không còn tính năng preview nào khác.** Không xóa cờ chỉ dựa vào một file; rà soát toàn bộ dự án và plugin build/CI.

### Các trường hợp thử tối thiểu để phát hiện thay đổi hành vi

| Kiểu | Đầu vào cần kiểm tra | Lý do |
| --- | --- | --- |
| `long` | `0L`, `1L`, `-1L`, `Integer.MAX_VALUE + 1L`, `Long.MIN_VALUE`, `Long.MAX_VALUE` | Không làm mất dữ liệu 64 bit, đúng ranh giới nhánh |
| `float` | `-0.0f`, `0.0f`, `Float.NaN`, vô cực ±, giá trị dương/âm hữu hạn | IEEE 754 có giá trị đặc biệt và representation equivalence |
| `double` | `-0.0d`, `0.0d`, `Double.NaN`, ± vô cực, các giá trị gần ngưỡng | Phân biệt xử lý NaN, dấu zero và sai số số thực |
| `boolean` | `true`, `false`; thêm `null` nếu dùng `Boolean` | Bảo đảm mọi nhánh, giữ xử lý dữ liệu chưa xác định |

## 9. Nguồn đặc tả và thông báo cần lưu cùng bài học

1. [JEP 488 — Primitive Types in Patterns, `instanceof`, and `switch` (Second Preview)](https://openjdk.org/jeps/488), đúng mục tiêu Java 24 của bài.
2. [Oracle JDK 24 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/24/language/switch-expressions-and-statements.html), phần *Primitive Values in switch Expressions and Statements*: selector, nhãn kiểu chính xác, ví dụ duplicate labels.
3. [JLS Preview Java 24 — Primitive Types in Patterns, `instanceof`, and `switch`](https://docs.oracle.com/en/java/javase/24/docs/specs/primitive-types-in-patterns-instanceof-switch-jls.html): §14.11 về switch compatibility, dominance, exhaustiveness và representation equivalence.
4. [Oracle JDK 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): cách bật preview với `javac`/`java`.
5. [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) và [bảng tổng hợp Java 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html): trạng thái JEP 507/530/532, các thay đổi của JDK 26.
6. **[Inside Java, 11/11/2026 — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)** và [thư Amber Spec Experts, 09/11/2026](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/): xác nhận quyết định dừng phát triển và loại bỏ khỏi JDK 28; đây là nguồn quan trọng nhất khi đánh giá việc sử dụng tính năng trong hệ thống mới.
