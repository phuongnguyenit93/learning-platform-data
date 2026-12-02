# `switch` với selector nguyên thủy và nhãn `case` phù hợp

Trong Java, `switch` chọn một nhánh xử lý dựa trên giá trị của biểu thức selector. Các selector ổn định gồm `byte`, `short`, `char`, `int`, các wrapper tương ứng, `String` và `enum`. Pattern matching for `switch` trên kiểu tham chiếu cũng đã ổn định từ JDK 21.

Java 23 giới thiệu preview mở rộng `switch` sang `long`, `float`, `double`, `boolean` và primitive patterns. Tuy nhiên, ngày **2026-11-09**, nhóm phát triển OpenJDK thông báo quyết định ngừng phát triển Primitive Types in Patterns, `instanceof`, and `switch`. Draft JEP **8393282**, dự kiến cho preview lần thứ sáu, đã bị rút. JDK 27/JEP 532 là **bản preview cuối cùng đã được phát hành**; tính năng dự kiến bị loại khỏi JDK 28 và sẽ không còn dùng được trong JDK 28, kể cả khi bật `--enable-preview`.

Vì vậy, cú pháp mở rộng trong bài chỉ nên được xem là kiến thức thử nghiệm để hiểu hoặc bảo trì mã đã viết cho JDK 27. **Không nên dùng nó cho mã mới có vòng đời dài**, cũng không nên thiết kế hệ thống dựa trên giả định rằng preview sẽ tiếp tục tồn tại ở JDK 28. Hãy ưu tiên selector và pattern đã ổn định, hoặc dùng `if/else` cho những kiểu chưa được `switch` ổn định hỗ trợ.

## 1. Ưu tiên selector và cách phân nhánh đã ổn định

| Dữ liệu đầu vào | Cách viết ổn định nên ưu tiên | Ghi chú |
| --- | --- | --- |
| `byte`, `short`, `char`, `int` | `switch` statement hoặc expression | Hỗ trợ ổn định; nhãn hằng phải tương thích với selector |
| `Byte`, `Short`, `Character`, `Integer` | Kiểm tra `null`, sau đó unbox hoặc dùng `switch` phù hợp | Unboxing `null` gây `NullPointerException` |
| `String`, `enum` | `switch` với constant labels hoặc pattern matching for `switch` | Pattern matching for `switch` ổn định từ JDK 21 |
| `long` | `if/else`, hoặc phân loại sang `enum`/`int` sau khi kiểm tra miền giá trị | Không thu hẹp `long` sang `int` nếu chưa xác minh giới hạn |
| `float`, `double` | `if/else` với điều kiện khoảng; dùng so sánh số thực có chủ đích | Tránh giả định các giá trị đo lường có thể được phân loại tốt bằng danh sách literal |
| `boolean` | `if/else` hoặc toán tử `?:` | Hai nhánh thường không cần `switch` |

Ví dụ phân loại mã trạng thái `long` bằng điều kiện ổn định:

```java
static String classifyStatus(long status) {
    if (status == 0L) {
        return "not started";
    }
    if (status == 200L || status == 201L) {
        return "success";
    }
    if (status >= 400L && status < 500L) {
        return "client error";
    }
    if (status >= 500L) {
        return "server error";
    }
    return "other status: " + status;
}
```

Nếu nhiều phần trong chương trình cần cùng phân loại, hãy chuyển giá trị `long` sang một `enum` thể hiện ý nghĩa nghiệp vụ rồi dùng `switch` ổn định trên enum đó. Chỉ ép `long` về `int` sau khi kiểm tra giá trị nằm trong miền `int` và việc thu hẹp kiểu phù hợp với ý nghĩa dữ liệu.

Với số thực, dùng điều kiện theo miền giá trị và xử lý riêng các trường hợp đặc biệt như `NaN` khi nghiệp vụ yêu cầu:

```java
static String classifyMeasurement(double value) {
    if (Double.isNaN(value)) {
        return "not a number";
    }
    if (value == 0.0d) {
        return "zero";
    }
    if (value > 0.0d && value <= 10.0d) {
        return "positive and within range";
    }
    if (value < 0.0d) {
        return "negative";
    }
    return "outside the previous ranges";
}
```

Nếu cần phân biệt `+0.0` với `-0.0` hoặc so khớp một giá trị dấu phẩy động chính xác, hãy chọn phép so sánh như `Double.compare` theo đúng yêu cầu miền dữ liệu. Với dữ liệu đo lường, thường nên xác định khoảng hoặc sai số chấp nhận được thay vì liệt kê các literal gần nhau.

Với `boolean`, biểu thức điều kiện thường rõ ràng hơn:

```java
static String accessMessage(boolean authenticated) {
    return authenticated ? "Access granted" : "Please sign in";
}
```

## 2. Lịch sử preview và quyết định hiện tại

Primitive types in patterns, `instanceof`, and `switch` được phát triển qua nhiều vòng preview:

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| JDK 23 | JEP 455 | Preview lần đầu |
| JDK 24 | JEP 488 | Preview lần hai |
| JDK 25 | JEP 507 | Preview lần ba |
| JDK 26 | JEP 530 | Preview lần thứ tư |
| **JDK 27** | **JEP 532** | **Preview lần thứ năm và là preview cuối cùng đã phát hành** |
| JDK 28 | Không có preview thứ sáu | Primitive Patterns dự kiến bị loại bỏ; `--enable-preview` cũng không khôi phục được tính năng |

Thông báo ngày 2026-11-09 của Angelos Bimpoudis và Gavin Bierman trên danh sách Amber Spec Experts xác nhận việc ngừng phát triển và rút draft JEP 8393282 cho preview thứ sáu. Primitive Types in Patterns sẽ bị loại khỏi JDK 28 theo quy trình rút preview feature. Thông báo giải thích rằng thiết kế exact numeric conversion chưa nên được chốt khi mô hình số của Project Valhalla vẫn đang tiến hóa.

OpenJDK có đề cập một hướng riêng mang tên **Constant Patterns**, trong đó có thể tiếp tục xem xét một số cải tiến về hằng trong switch và record patterns. Đây là thiết kế khác; không được hiểu là Primitive Patterns sẽ tiếp tục hoạt động hoặc được chuyển nguyên trạng sang JDK 28.

Hai nhóm kiến thức cần được phân biệt:

- **Đã ổn định và nên dùng:** selector `byte`, `short`, `char`, `int`, các wrapper tương ứng, `String`, `enum`, cùng pattern matching for `switch` trên kiểu tham chiếu từ JDK 21.
- **Thử nghiệm, chỉ còn trong JDK 27 preview:** selector `long`, `float`, `double`, `boolean` và wrapper tương ứng; primitive type patterns; primitive patterns lồng trong record patterns; các quy tắc exact numeric conversion mới. Không dùng các khả năng này cho mã mới có vòng đời dài.

## 3. Selector và nhãn `case` phải tương thích kiểu

Selector là biểu thức nằm trong cặp ngoặc sau từ khóa `switch`. Kiểu của selector quyết định loại nhãn `case` nào có thể được sử dụng.

| Kiểu selector | Trạng thái | Ví dụ nhãn hằng phù hợp |
| --- | --- | --- |
| `byte`, `short`, `char`, `int` | Ổn định | `case 0`, `case 65`, `case 100` |
| `Byte`, `Short`, `Character`, `Integer` | Ổn định | Hằng tương thích với kiểu selector; nếu có thể `null`, cần nhãn `case null` hoặc kiểm tra trước |
| `long` | Chỉ có trong preview JDK 27; dự kiến bị loại khỏi JDK 28 | `case 0L`, `case 100L` |
| `float` | Chỉ có trong preview JDK 27; dự kiến bị loại khỏi JDK 28 | `case 0.0f`, `case 1.5f` |
| `double` | Chỉ có trong preview JDK 27; dự kiến bị loại khỏi JDK 28 | `case 0.0d`, `case 2.5d` |
| `boolean` | Chỉ có trong preview JDK 27; dự kiến bị loại khỏi JDK 28 | `case true`, `case false` |
| `Long`, `Float`, `Double`, `Boolean` | Chỉ có trong preview JDK 27; dự kiến bị loại khỏi JDK 28 | Hằng có kiểu primitive tương ứng; nếu có thể `null`, cần nhãn `case null` hoặc kiểm tra trước |

Với selector primitive `long`, `float`, `double` hoặc `boolean`, nhãn hằng phải có đúng kiểu primitive đó. Nếu selector là wrapper tương ứng, nhãn hằng vẫn dùng kiểu primitive, chẳng hạn `case 10L` cho `Long`. Quy tắc của pattern label khác với nhãn hằng: pattern được kiểm tra theo testing conversion, nên một số phép chuyển đổi primitive an toàn như `float` sang `double` có thể hợp lệ.

Ví dụ, nếu selector là `float`, `case 0.0f` hợp lệ còn `case 0` không tương thích:

```java
static String describe(float value) {
    return switch (value) {
        case 0.0f -> "zero";
        case 1.5f -> "one point five";
        default -> "another value";
    };
}
```

Nếu thay `case 0.0f` bằng `case 0`, compiler báo nhãn hằng kiểu `int` không tương thích với selector kiểu `float`. Tương tự, selector `long` nên dùng `case 10L`, selector `double` dùng `case 10.0d`, còn selector `boolean` dùng `case true` và `case false`.

## 4. Cú pháp preview JDK 27: các kiểu nguyên thủy mở rộng làm selector

**Các ví dụ trong phần này chỉ nhằm giúp đọc và bảo trì mã đã thử nghiệm trên JDK 27.** Chúng không phải hướng dẫn cho mã mới: OpenJDK đã ngừng phát triển tính năng, không có preview thứ sáu và dự kiến loại bỏ khỏi JDK 28 kể cả khi bật `--enable-preview`.

### `long`

Với `long`, có thể so khớp các giá trị hằng có hậu tố `L`, gom nhiều giá trị vào cùng một nhánh hoặc dùng primitive type pattern để kiểm tra điều kiện trên giá trị:

```java
static String classifyStatus(long status) {
    return switch (status) {
        case 0L -> "not started";
        case 200L, 201L -> "success";
        case long code when code >= 400L && code < 500L -> "client error";
        case long code when code >= 500L -> "server error";
        case long code -> "other status: " + code;
    };
}
```

Các nhánh `case long code when ...` là primitive type patterns kết hợp guard. Pattern cuối cùng nhận mọi giá trị `long` còn lại, vì vậy switch expression có thể bao phủ toàn bộ miền đầu vào. Đây là cú pháp preview trong JDK 27.

### `float` và `double`

Với số thực, nhãn hằng là phép so khớp một giá trị cụ thể. Muốn xử lý khoảng giá trị, hãy dùng type pattern cùng `when`:

```java
static String classifyMeasurement(float value) {
    return switch (value) {
        case 0.0f -> "zero";
        case float number when number > 0.0f && number <= 10.0f ->
            "positive and within range";
        case float number when number < 0.0f -> "negative";
        case float number -> "outside the previous ranges or NaN";
    };
}
```

Ở đây:

- `case 0.0f` nhận giá trị bằng không.
- `case float number when ...` khai báo pattern variable `number` để guard kiểm tra khoảng giá trị.
- `case float number` cuối cùng là pattern bao phủ những giá trị `float` còn lại, bao gồm `NaN`.

Không nên dùng nhiều nhãn số thực gần nhau với suy nghĩ chúng biểu diễn các giá trị thập phân khác nhau. Hai literal `float` khác nhau về mặt văn bản có thể được làm tròn về cùng một biểu diễn nhị phân. Ví dụ `1.0f` và `0.999999999f` có thể tương đương về biểu diễn và bị compiler coi là nhãn trùng lặp. Với dữ liệu đo lường, khoảng giá trị thường phù hợp hơn so với liệt kê nhiều hằng số dấu phẩy động.

### `boolean`

Selector `boolean` có đúng hai giá trị. Vì vậy, switch expression có thể bao phủ đầy đủ bằng hai nhãn `true` và `false`:

```java
static String accessMessage(boolean authenticated) {
    return switch (authenticated) {
        case true -> "Access granted";
        case false -> "Please sign in";
    };
}
```

Trong ví dụ đơn giản chỉ chọn một trong hai giá trị, toán tử ba ngôi `?:` vẫn thường ngắn gọn hơn. `switch` hữu ích khi mỗi nhánh cần nhiều câu lệnh, cần dùng guard hoặc cần trả về kết quả từ một biểu thức lớn hơn.

## 5. Primitive type pattern và nhãn hằng có vai trò khác nhau trong preview JDK 27

Một nhãn `case` có thể dùng hằng để so khớp một giá trị cụ thể hoặc dùng pattern để kiểm tra kiểu/chuyển đổi và khai báo biến nhận giá trị.

| Dạng nhãn | Ví dụ | Mục đích |
| --- | --- | --- |
| Hằng | `case 0L` | Khớp một giá trị cụ thể |
| Nhiều hằng | `case 200L, 201L` | Gom nhiều giá trị cụ thể vào một nhánh |
| Primitive type pattern | `case long n` | Nhận giá trị bằng biến pattern `n` |
| Pattern có guard | `case float n when n > 0.0f` | Chỉ nhận giá trị thỏa điều kiện bổ sung |

Ví dụ, một selector `float` có thể được chuyển an toàn sang `double` trong primitive type pattern:

```java
static double toDouble(float value) {
    return switch (value) {
        case double converted -> converted;
    };
}
```

Chuyển từ `float` sang `double` là widening conversion chính xác: mọi giá trị `float` đều được biểu diễn chính xác trong `double`. Vì vậy, pattern `double converted` có thể nhận mọi giá trị của selector `float`.

Ngược lại, pattern `case int number` không bao phủ mọi giá trị `float`: chuyển `100.75f` thành `int` sẽ làm mất phần thập phân, còn giá trị quá lớn có thể vượt miền `int`. Đây không phải phép chuyển đổi chính xác cho mọi giá trị `float`, nên switch chỉ có nhãn này sẽ không exhaustive và bị compiler từ chối. Khi có nhánh fallback, pattern có thể được dùng để kiểm tra những giá trị chuyển đổi chính xác; giá trị không thỏa điều kiện chuyển đổi sẽ đi tiếp đến nhãn phù hợp sau đó.

Nguyên tắc cần nhớ: primitive pattern chỉ được sử dụng khi testing conversion phù hợp và an toàn theo quy tắc của ngôn ngữ. Một phép ép kiểu tường minh có thể tồn tại trong Java không đồng nghĩa phép chuyển đổi đó được chấp nhận trong pattern matching.

## 6. Nhãn `case` phải bao phủ đầy đủ giá trị có thể có trong preview JDK 27

`switch` expression luôn phải exhaustive, tức là phải xử lý mọi giá trị có thể của selector. `switch` statement cũng phải exhaustive khi là enhanced switch, ví dụ selector có kiểu `long`, `float`, `double`, `boolean` hoặc switch có pattern label.

Với selector `boolean`, hai nhãn `true` và `false` bao phủ toàn bộ miền giá trị. Với `long`, có thể dùng `default` để nhận các giá trị chưa liệt kê. Với `float` hoặc `double`, có thể dùng primitive type pattern không guard ở cuối để nhận các giá trị còn lại.

Ví dụ switch statement với selector `long`:

```java
static void logPriority(long priority) {
    switch (priority) {
        case 1L -> System.out.println("low");
        case 5L -> System.out.println("normal");
        case 10L -> System.out.println("high");
        default -> System.out.println("custom: " + priority);
    }
}
```

Nếu bỏ `default`, switch statement này không bao phủ mọi giá trị `long`, nên không exhaustive. Với switch expression, thiếu nhánh bao phủ cũng gây lỗi biên dịch.

Compiler còn kiểm tra **dominance**: một nhãn phía sau không được trở nên vô nghĩa vì một nhãn trước đó đã bao phủ toàn bộ giá trị của nó. Chẳng hạn, pattern không guard `case float n` bao phủ mọi giá trị `float`; đặt một pattern tương tự sau nó sẽ bị coi là unreachable/dominated. Hãy đặt các nhánh cụ thể trước, các pattern có guard sau, và pattern bao phủ toàn bộ ở cuối.

## 7. Selector kiểu wrapper và giá trị `null` trong preview JDK 27

JDK 27 preview cho phép dùng các wrapper `Long`, `Float`, `Double`, `Boolean` làm selector. Vì đây là kiểu tham chiếu, chúng còn có thể chứa `null`.

```java
static String describe(Boolean enabled) {
    return switch (enabled) {
        case null -> "not provided";
        case true -> "enabled";
        case false -> "disabled";
    };
}
```

`case null` xử lý riêng trường hợp không có giá trị. Nếu selector wrapper có thể là `null` nhưng switch không có nhãn `null`, việc đánh giá selector có thể kết thúc bằng `NullPointerException`. Khi dữ liệu đầu vào là primitive `boolean`, `long`, `float` hoặc `double`, bản thân selector không thể là `null`.

Với wrapper, nhãn hằng vẫn dùng kiểu primitive tương ứng, ví dụ `case 1L` cho selector `Long`, `case 1.0f` cho selector `Float`. Nếu không có lý do cần biểu diễn trạng thái thiếu, hãy cân nhắc kiểm tra null trước hoặc chuyển dữ liệu sang primitive sau khi xác thực.

## 8. Dùng arrow label để tránh fall-through

Các ví dụ ở trên dùng arrow label (`case ... ->`). Đây là dạng phù hợp cho phần lớn switch mới vì mỗi nhánh thực thi độc lập và không tự động chạy tiếp nhánh sau.

```java
static String category(int code) {
    return switch (code) {
        case 100, 101 -> "informational";
        case 200, 201, 204 -> "success";
        case 400, 401, 403, 404 -> "client error";
        case 500, 502, 503 -> "server error";
        default -> "other";
    };
}
```

Với switch expression, nếu một nhánh cần nhiều câu lệnh, dùng block và `yield` để trả về giá trị. Ví dụ dùng selector `boolean` bên dưới thuộc preview JDK 27; trên các bản Java ổn định, hãy dùng `if/else` hoặc toán tử `?:` như phần selector ổn định ở đầu bài:

```java
static String describe(boolean valid) {
    return switch (valid) {
        case true -> "valid";
        case false -> {
            System.out.println("Validation failed");
            yield "invalid";
        }
    };
}
```

Colon label (`case ...:`) vẫn hợp lệ trong nhiều dạng switch, nhưng có quy tắc fall-through. Nếu không chủ ý gom các nhãn vào cùng một nhóm lệnh, arrow label thường dễ đọc và ít lỗi hơn.

## 9. Đọc và chạy mã preview cũ trên JDK 27

Nếu cần tái hiện hoặc bảo trì một chương trình cũ đã dùng Primitive Patterns preview, chỉ JDK 27 mới là bản phát hành chứa preview lần thứ năm:

```bash
javac --enable-preview --release 27 PrimitiveSwitchDemo.java
java --enable-preview PrimitiveSwitchDemo
```

`--enable-preview` phải được bật ở cả bước biên dịch lẫn runtime và phải dùng đúng JDK 27. Đây chỉ là hướng dẫn tương thích cho mã cũ. Theo quyết định ngày 2026-11-09, Primitive Patterns sẽ bị loại khỏi JDK 28; `--enable-preview` trên JDK 28 **không** khôi phục selector hoặc pattern này. Hãy chuyển các đoạn mã đó sang selector ổn định và cách phân nhánh ở phần đầu bài trước khi nâng runtime lên JDK 28.

## 10. Quy trình chọn selector và nhãn phù hợp cho mã mới

1. Ưu tiên `byte`, `short`, `char`, `int`, `String` hoặc `enum` làm selector cho `switch` ổn định.
2. Với `long`, dùng `if/else` hoặc phân loại sang enum; chỉ thu hẹp sang `int` sau khi kiểm tra miền giá trị.
3. Với `float` và `double`, dùng điều kiện theo khoảng, xử lý `NaN` và chọn chính sách so sánh số thực phù hợp nghiệp vụ.
4. Với `boolean`, dùng `if/else` hoặc toán tử `?:`.
5. Với wrapper, kiểm tra `null` trước khi unbox; pattern matching for `switch` ổn định chỉ áp dụng cho kiểu tham chiếu theo các quy tắc đã được chuẩn hóa.
6. Dùng pattern matching for `switch` đã ổn định từ JDK 21 khi phân nhánh trên kiểu tham chiếu; không nhầm nó với primitive type patterns đã bị rút.
7. Chỉ dùng cú pháp Primitive Patterns trên JDK 27 khi cần bảo trì mã cũ; lập kế hoạch loại bỏ trước khi chuyển sang JDK 28.

`switch` vẫn là lựa chọn tốt cho selector ổn định như `int`, `String` và `enum`; `if/else` là cách trực tiếp và ổn định cho `long`, `float`, `double` và `boolean`. Primitive Patterns dừng ở preview thứ năm trong JDK 27, draft preview thứ sáu đã bị rút và tính năng dự kiến bị loại khỏi JDK 28 kể cả khi bật `--enable-preview`. Hãy coi cú pháp mở rộng là thử nghiệm mang tính lịch sử, không dùng cho mã mới có vòng đời dài.

## Tài liệu tham khảo

- [JEP 532: Primitive Types in Patterns, instanceof, and switch (Fifth Preview)](https://openjdk.org/jeps/532) — trạng thái preview trong JDK 27.
- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — lịch sử JEP 455, 488, 507, 530 và 532.
- [Primitive Types in Patterns, instanceof, and switch — Java SE 27 Language Guide](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) — phạm vi primitive patterns và trạng thái preview.
- [Primitive Values in switch Expressions and Statements — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html) — selector, kiểu nhãn hằng, floating-point labels và switch exhaustiveness.
- [Type Patterns — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/type-patterns.html) — primitive type patterns.
- [Safe Casting with instanceof and switch — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html) — chuyển đổi chính xác, an toàn và giới hạn khi pattern matching.
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — cách biên dịch và chạy preview feature.
- [Withdrawing the Primitive Patterns preview feature — Amber Spec Experts, 2026-11-09](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html) — quyết định ngừng phát triển, rút draft JEP 8393282 và loại bỏ tính năng khỏi JDK 28 kể cả khi bật `--enable-preview`.
