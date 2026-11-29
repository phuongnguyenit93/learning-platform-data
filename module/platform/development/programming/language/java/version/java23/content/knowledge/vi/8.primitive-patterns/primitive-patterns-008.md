# Điều kiện `when`, thứ tự nhánh và tính chi phối

`when` là guard (điều kiện bảo vệ) gắn với một pattern trong `case`. Một nhánh có guard chỉ được chọn khi giá trị khớp pattern và biểu thức `when` trả về `true`. Trong một `switch`, các nhãn được xét theo thứ tự từ trên xuống; vì vậy thứ tự nhánh ảnh hưởng trực tiếp đến kết quả. Java còn kiểm tra *dominance* (tính chi phối) ở thời điểm biên dịch để từ chối những nhánh chắc chắn không thể được chọn.

Chủ đề này cần phân biệt hai phần có trạng thái khác nhau: pattern matching với `switch` và guard `when` cho kiểu tham chiếu đã ổn định từ Java 21; còn primitive type patterns được giới thiệu ở Java 23 vẫn là preview và đã bị quyết định dừng phát triển vào tháng 11 năm 2026. Vì vậy, ví dụ dùng `Integer` bên dưới là cú pháp ổn định có thể áp dụng; ví dụ dùng `case double d` hoặc `case int i` chỉ giúp hiểu lịch sử preview.

## Trạng thái tính năng: điều gì còn nên dùng?

Primitive Types in Patterns, `instanceof`, and `switch` được thử nghiệm qua nhiều phiên bản:

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| Java 23 | JEP 455 | Preview lần đầu |
| Java 24 | JEP 488 | Preview lần thứ hai |
| Java 25 | JEP 507 | Preview lần thứ ba |
| Java 26 | JEP 530 | Preview lần thứ tư |
| Java 27 | JEP 532 | Preview lần thứ năm |

Ngày 11-11-2026, nhóm Java công bố dừng phát triển tính năng Primitive Types in Patterns, `instanceof`, and `switch`. Draft JEP cho preview lần thứ sáu (JEP 8393282) sẽ được rút và tính năng sẽ bị loại khỏi JDK 28. Do đó, dù JDK 27 từng cung cấp preview lần thứ năm, không nên xây dựng mã mới dựa trên primitive patterns hoặc xem chúng là cú pháp Java ổn định.

`when` không bị rút cùng primitive patterns. Guard `when` trong pattern matching với kiểu tham chiếu và pattern `switch` đã là tính năng chính thức từ Java 21 (JEP 441). Những phần này vẫn dùng được trên JDK hiện đại mà không cần `--enable-preview`.

| Cú pháp / khả năng | Trạng thái nên hiểu |
|---|---|
| `case String s when s.isBlank()` | Ổn định từ Java 21 |
| `case Integer n when n > 0` | Ổn định từ Java 21; pattern ở đây là kiểu tham chiếu `Integer` |
| `case double d when d > 0` | Primitive pattern preview; không dùng làm nền tảng cho mã mới |
| `value instanceof int n` | Primitive pattern preview; không dùng làm nền tảng cho mã mới |
| `switch (doubleValue)` hoặc `switch (longValue)` | Phần mở rộng primitive selector thuộc preview primitive patterns; không phải khả năng `switch` ổn định |

## Guard `when` hoạt động như thế nào?

Guard là biểu thức Boolean đặt ngay sau pattern trong nhãn `case`:

```java
case Pattern variable when booleanExpression -> action;
```

Một nhãn có guard chỉ khớp khi cả hai bước đều thành công:

1. Giá trị selector khớp pattern và biến pattern được gán giá trị.
2. Biểu thức `when` được đánh giá và trả về `true`.

Nếu pattern không khớp, guard không được đánh giá. Nếu pattern khớp nhưng guard trả về `false`, Java tiếp tục xét nhãn `case` tiếp theo. Biến pattern có thể được sử dụng ngay trong guard và trong phần thân của nhánh tương ứng.

Ví dụ dưới đây dùng pattern kiểu tham chiếu nên là mã ổn định:

```java
static String classify(Object value) {
    return switch (value) {
        case null -> "missing";
        case Integer n when n < 0 -> "negative integer";
        case Integer n when n == 0 -> "zero";
        case Integer n -> "positive integer";
        case String s when s.isBlank() -> "blank text";
        case String s -> "text";
        default -> "other";
    };
}
```

Với một `Integer`, Java xét hai guard theo thứ tự. Nếu `n < 0` sai, Java thử guard `n == 0`; nếu cả hai đều sai, pattern `Integer n` không có guard sẽ nhận các số nguyên còn lại. Với `String`, chuỗi trắng được xử lý trước nhánh tổng quát dành cho mọi chuỗi.

### Quy tắc của biểu thức guard

- Guard phải có kiểu `boolean` hoặc `Boolean`.
- Biến pattern khai báo trong nhãn `case` có phạm vi sử dụng bên trong guard đó.
- Biến cục bộ, tham số hoặc exception parameter được dùng trong guard phải là `final` hoặc *effectively final* nếu không được khai báo ngay trong guard.
- Guard không được là constant expression có giá trị `false`.
- Guard `when true` được xem là nhãn không có guard cho mục đích kiểm tra dominance.

Nên viết guard ngắn, dễ đọc và không có side effect. Guard có thể được bỏ qua khi pattern không khớp, hoặc được chạy trước một nhánh sau nếu nhánh hiện tại đứng trước; vì vậy không nên đặt thao tác ghi dữ liệu, tăng bộ đếm hoặc thay đổi trạng thái vào guard.

## Thứ tự xét các nhánh

Java xét nhãn `case` theo thứ tự xuất hiện trong `switch`. Nhãn đầu tiên khớp cả pattern lẫn guard sẽ được chọn. Với cú pháp `->`, chỉ nhánh đó chạy; không tự động rơi xuống nhánh tiếp theo.

Một thứ tự dễ đọc và ít gây lỗi là:

1. `case null` nếu selector có thể là `null`.
2. Các hằng số hoặc trường hợp cụ thể.
3. Các pattern có guard, từ điều kiện hẹp đến rộng.
4. Pattern tổng quát không có guard.
5. `default` ở cuối nếu vẫn cần nhánh dự phòng.

Ví dụ với `Integer`:

```java
static String describe(Integer value) {
    return switch (value) {
        case null -> "missing";
        case 0 -> "zero";
        case Integer n when n > 0 -> "positive";
        case Integer n -> "negative";
    };
}
```

Các nhánh bao phủ lần lượt `null`, số 0, số dương và các số nguyên còn lại. Nhánh cuối là pattern không guard, nhận những giá trị `Integer` chưa được các nhánh trước xử lý.

### Vì sao hằng số nên đứng trước guard?

Guard thường không thể được compiler chứng minh luôn đúng hoặc luôn sai. Do đó, một pattern có guard thường không bị xem là chi phối một nhãn hằng số đứng sau. Nhưng điều đó không có nghĩa nhánh hằng số sẽ được chạy trước.

```java
static String example(Integer value) {
    return switch (value) {
        case Integer n when n > 0 -> "positive";
        case 1 -> "exactly one";
        case Integer n -> "zero or negative";
        case null -> "missing";
    };
}
```

Đoạn trên có thể qua kiểm tra dominance đối với `case 1`, nhưng khi `value` bằng `1`, guard `n > 0` đúng và nhánh đầu được chọn. Nhánh `case 1` vì vậy không bao giờ chạy với giá trị `1`. Viết lại theo thứ tự cụ thể trước, tổng quát sau:

```java
static String betterExample(Integer value) {
    return switch (value) {
        case null -> "missing";
        case 1 -> "exactly one";
        case Integer n when n > 0 -> "positive";
        case Integer n -> "zero or negative";
    };
}
```

Thứ tự nhánh vì vậy là một phần của logic chương trình, không chỉ là cách sắp xếp cho đẹp.

## Dominance là gì?

Một nhãn `case` bị *dominated* khi mọi giá trị có thể khớp nhãn đó đều đã khớp một nhãn đứng trước. Java báo lỗi biên dịch vì nhánh sau không thể được chọn trong bất kỳ lần chạy nào.

Dominance là quy tắc tĩnh của compiler. Nó khác với tình huống guard trả về `false`: compiler không thể luôn suy luận giá trị của một biểu thức Boolean tùy ý, nên một số nhãn guarded vẫn hợp lệ về mặt cấu trúc dù thứ tự khiến nhánh cụ thể khó hoặc không bao giờ chạy.

### Pattern tổng quát đứng trước pattern cụ thể

```java
static void printValue(Object value) {
    switch (value) {
        case CharSequence text -> System.out.println("sequence: " + text);
        case String text -> System.out.println("string: " + text); // Compile-time error
        default -> System.out.println("other");
    }
}
```

`String` là kiểu con của `CharSequence`. Mọi đối tượng `String` đều khớp nhánh `CharSequence` trước đó, nên nhánh `String` bị chi phối. Đổi thứ tự để xử lý kiểu cụ thể trước:

```java
static void printValue(Object value) {
    switch (value) {
        case String text -> System.out.println("string: " + text);
        case CharSequence text -> System.out.println("sequence: " + text);
        default -> System.out.println("other");
    }
}
```

### Pattern không guard đứng trước pattern cùng loại có guard

```java
switch (text) {
    case String s -> System.out.println("any string");
    case String s when s.isBlank() -> System.out.println("blank string"); // Error
}
```

Pattern `String s` không guard nhận mọi chuỗi. Nhánh sau không còn chuỗi nào để xử lý nên bị compiler báo dominated. Hãy đặt trường hợp hẹp trước:

```java
switch (text) {
    case String s when s.isBlank() -> System.out.println("blank string");
    case String s -> System.out.println("non-blank string");
    case null -> System.out.println("missing");
}
```

Guarded pattern không được xem là chi phối một unguarded pattern cùng loại, vì compiler không thể chứng minh guard sẽ đúng với mọi giá trị. Chiều ngược lại không đúng: unguarded pattern đứng trước sẽ chi phối guarded pattern cùng loại.

### Pattern có thể chi phối nhãn hằng số

```java
switch (value) {
    case Integer n -> System.out.println("integer: " + n);
    case 1 -> System.out.println("one"); // Compile-time error
}
```

Nếu selector có kiểu `Integer`, pattern không guard `Integer n` nhận mọi giá trị `Integer` khác `null`, trong đó có số `1`. Vì vậy, `case 1` ở sau bị chi phối. Hãy đặt nhánh hằng số trước pattern tổng quát.

## `default`, `null` và nhánh tổng quát

- `default` nhận những giá trị không khớp các nhãn khác, nhưng không tự xử lý selector `null` trong switch có selector kiểu tham chiếu.
- Nếu selector có thể là `null`, thêm `case null` hoặc chủ động kiểm tra null trước `switch`.
- Trong switch có pattern labels, không đặt `default` trước nhãn pattern hoặc nhãn `null`; để `default` ở cuối giúp thứ tự rõ ràng và tránh lỗi biên dịch.
- Một pattern không guard có thể là unconditional đối với kiểu selector và nhận mọi giá trị không `null` thuộc kiểu đó. Khi đó, các nhãn sau nó có thể bị chi phối, kể cả `default`.

Ví dụ:

```java
static String safeName(Object value) {
    return switch (value) {
        case null -> "(no value)";
        case String s when !s.isBlank() -> s;
        case String s -> "(blank)";
        default -> "(not text)";
    };
}
```

Nếu bỏ `case null`, switch nhận selector `null` sẽ ném `NullPointerException`; `default` không thay thế cho `case null`.

## Primitive patterns: vì sao ví dụ Java 23 không còn là hướng áp dụng?

Java 23 preview lần đầu cho phép viết primitive type patterns trong các pattern context, mở rộng `instanceof` và `switch` cho `boolean`, `long`, `float`, `double` cùng các kiểu nguyên thủy khác. Các preview sau tiếp tục điều chỉnh quy tắc chuyển đổi và dominance. Ví dụ dưới đây minh họa cú pháp đã xuất hiện trong tài liệu preview, không phải mã khuyến nghị:

```java
// Ví dụ lịch sử: primitive pattern preview, không dùng cho mã mới.
static String oldPreviewRating(double rating) {
    return switch (rating) {
        case 0d -> "0 stars";
        case double d when d > 0d && d < 2.5d -> "not good";
        case double d when d >= 2.5d && d < 5d -> "better";
        case 5d -> "5 stars";
        default -> "invalid";
    };
}
```

Trong preview, `case double d` là top-level primitive pattern và guard giới hạn miền giá trị của biến `d`. Cách viết này không trở thành cú pháp Java ổn định. Tài liệu JDK 27 ghi nhận đây là preview lần thứ năm; quyết định dừng phát triển sau đó có nghĩa mã phụ thuộc vào tính năng này cần được thay thế trước khi chuyển sang JDK 28.

### Vì sao dominance của primitive patterns phức tạp?

Với kiểu tham chiếu, dominance thường dựa trên quan hệ kiểu cha–con. Với primitive patterns, compiler còn phải xét việc chuyển đổi giữa các kiểu nguyên thủy có giữ nguyên giá trị hay không. Ví dụ trong đặc tả preview JDK 26/27: nếu `switch` nhận `float`, một nhánh `case int i` không nhận mọi giá trị `float`; tuy nhiên mọi giá trị khớp `byte` đều có thể chuyển chính xác sang `int`. Vì thế, `case int i` đứng trước có thể chi phối `case byte b` đứng sau.

```java
// Chỉ minh họa quy tắc trong primitive-pattern preview.
float value = 100.01f;
switch (value) {
    case int i -> System.out.println("as int: " + i);
    case byte b -> System.out.println("as byte: " + b); // Dominated trong preview
    default -> System.out.println("as float: " + value);
}
```

Một ví dụ khác trong preview là pattern `float` có thể chi phối một nhãn hằng số `100` khi chuyển giá trị hằng số từ `int` sang `float` là chính xác. Các quy tắc này giải thích vì sao kiểm tra dominance của primitive patterns phức tạp hơn kiểm tra subtype. Vì tính năng đã bị rút, không nên ghi nhớ các trường hợp preview này như hợp đồng ngôn ngữ của các JDK tương lai.

## Cách viết thay thế ổn định cho giá trị primitive

Nếu cần phân loại một `double`, dùng `if`/`else` với điều kiện tường minh. Cách này hoạt động trên các JDK hiện đại mà không phụ thuộc primitive-pattern preview:

```java
static String rating(double value) {
    if (Double.isNaN(value) || value < 0d || value > 5d) {
        return "invalid";
    }
    if (value == 0d) {
        return "0 stars";
    }
    if (value < 2.5d) {
        return "not good";
    }
    if (value < 5d) {
        return "better";
    }
    return "5 stars";
}
```

Với dữ liệu đã được boxing thành `Integer`, có thể dùng pattern switch ổn định cùng `when`, như các ví dụ trước. Với `int`, `byte`, `short` hoặc `char`, switch truyền thống với nhãn hằng số vẫn là lựa chọn ổn định. Chọn cấu trúc dựa trên kiểu dữ liệu thật sự và độ rõ ràng của điều kiện.

## Checklist khi thiết kế `switch` có guard

1. Xác định selector là kiểu tham chiếu hay primitive; đừng nhầm wrapper pattern ổn định với primitive pattern preview.
2. Xử lý `null` rõ ràng nếu selector là kiểu tham chiếu.
3. Đặt hằng số và trường hợp cụ thể trước nhánh tổng quát.
4. Đặt guarded pattern trước unguarded pattern cùng loại.
5. Không đặt pattern cha trước pattern con nếu nhánh con cần được chạy.
6. Đọc guard như một điều kiện Boolean thuần; nếu guard sai, Java tiếp tục xét nhánh tiếp theo.
7. Đặt `default` cuối cùng và kiểm tra compiler diagnostics về dominance.
8. Không đưa primitive patterns vào mã sản phẩm: tính năng này vẫn chỉ là preview trong JDK 27 và đã được công bố dừng phát triển, loại khỏi JDK 28.

## Biên dịch và chạy

Các ví dụ dùng pattern switch với kiểu tham chiếu và guard `when` có thể biên dịch từ Java 21 trở lên mà không bật preview:

```bash
javac --release 21 PatternSwitchDemo.java
java PatternSwitchDemo
```

Không dùng `--enable-preview` để đưa primitive patterns vào dự án mới. Cờ preview chỉ dành cho thử nghiệm tương thích với một bản JDK cụ thể; nó không biến tính năng preview thành API ổn định và không bảo đảm mã tiếp tục biên dịch ở JDK kế tiếp.

## Tài liệu tham khảo

- [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441) — tính năng pattern switch được hoàn tất trong Java 21.
- [Java SE 27 Language Guide: Pattern Matching with switch](https://docs.oracle.com/en/java/javase/27/language/pattern-matching-switch.html) — guard `when`, thứ tự xét nhánh, dominance, `null` và `default`.
- [Java SE 21 Language Changes: JEP 441](https://docs.oracle.com/en/java/javase/21/language/java-language-changes-release.html) — xác nhận pattern switch là tính năng permanent từ Java 21.
- [JEP 455](https://openjdk.org/jeps/455), [JEP 488](https://openjdk.org/jeps/488), [JEP 507](https://openjdk.org/jeps/507), [JEP 530](https://openjdk.org/jeps/530), [JEP 532](https://openjdk.org/jeps/532) — lịch sử preview primitive patterns từ Java 23 đến Java 27.
- [JLS Java SE 27 — Primitive Types in Patterns, Fifth Preview](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html) — quy tắc preview về guard, dominance và chuyển đổi chính xác; chỉ tham khảo để hiểu mã cũ.
- [Inside Java: Withdrawing the Primitive Patterns Preview Feature (2026-11-11)](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — thông báo dừng phát triển và kế hoạch loại bỏ khỏi JDK 28.
