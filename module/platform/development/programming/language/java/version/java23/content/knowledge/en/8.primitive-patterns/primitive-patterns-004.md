# Type pattern với các kiểu nguyên thủy

## Mục tiêu

Sau bài này, bạn có thể:

- Giải thích type pattern với kiểu nguyên thủy được đề xuất trong Java 23 nhằm giải quyết vấn đề gì.
- Nhận biết cú pháp preview đã xuất hiện từ JDK 23 đến JDK 27 và hiểu nguyên tắc chuyển đổi số chính xác của nó.
- Phân biệt phần pattern matching đã ổn định với tính năng primitive patterns đã bị rút khỏi lộ trình JDK 28.
- Chọn cách viết Java ổn định để kiểm tra kiểu đối tượng, phân loại giá trị và kiểm soát chuyển đổi số.

## Trạng thái hiện tại cần biết trước

**Primitive type patterns chưa từng trở thành tính năng Java ổn định.** Tính năng này xuất hiện lần đầu dưới dạng preview trong JDK 23, tiếp tục được preview qua JDK 24, 25, 26 và 27. Tại thời điểm 29-11-2026, JDK 27 vẫn ghi nhận đây là preview thứ năm (JEP 532).

Ngày 09-11-2026, đại diện phụ trách thiết kế của Project Amber thông báo ngừng phát triển *Primitive Types in Patterns, instanceof, and switch*. Bản JEP dự kiến cho preview thứ sáu sẽ bị rút lại và tính năng sẽ bị loại khỏi JDK 28. Thông báo nói rõ mã dùng tính năng này sẽ không còn được hỗ trợ trong JDK 28, kể cả khi bật `--enable-preview`.

Vì vậy, phần cú pháp preview bên dưới chỉ giúp bạn hiểu đề xuất của Java 23–27 và đọc mã thử nghiệm cũ. Không đưa primitive type patterns vào mã ứng dụng mới, không xem chúng là một phần ổn định của ngôn ngữ và cần loại bỏ chúng trước khi nâng cấp lên JDK 28.

## Type pattern là gì?

Type pattern kết hợp một kiểu dữ liệu với một biến mẫu (pattern variable). Khi giá trị khớp với kiểu được chỉ định, Java tạo biến mẫu chứa giá trị đã được kiểm tra và chuyển đổi phù hợp. Cách viết này gộp thao tác kiểm tra kiểu và lấy giá trị vào cùng một biểu thức.

Với kiểu tham chiếu, tính năng pattern matching cho `instanceof` đã ổn định từ JDK 16. Ví dụ sau có thể dùng trong các bản JDK hiện hành mà không cần bật preview:

```java
static void printText(Object value) {
    if (value instanceof String text) {
        System.out.println(text.toUpperCase());
    }
}
```

Nếu `value` tham chiếu đến một đối tượng `String`, biến `text` được tạo với kiểu `String` và có thể sử dụng trong nhánh `if`. Nếu không khớp, thân nhánh không được thực hiện.

Primitive type pattern mở rộng ý tưởng đó sang các kiểu nguyên thủy như `byte`, `short`, `int`, `long`, `float`, `double`, `char` và `boolean`. Tuy nhiên, đây là phần mở rộng từng ở trạng thái preview và hiện đã có thông báo rút khỏi lộ trình.

## Primitive type pattern từng hoạt động như thế nào?

Trong các bản preview JDK 23–27, có thể viết một kiểu nguyên thủy cùng biến mẫu trong ngữ cảnh pattern. Ví dụ dưới đây minh họa cú pháp từng được tài liệu JDK 23 giới thiệu:

```java
float amount = 1000.01f;

if (amount instanceof float original) {
    System.out.println("float: " + original);
}

if (amount instanceof double widened) {
    System.out.println("double: " + widened);
}

if (amount instanceof int whole) {
    System.out.println("int: " + whole);
}
```

Đây là mã preview để nhận diện khi đọc ví dụ cũ, không phải mã khuyến nghị cho dự án mới. Theo quy tắc của đề xuất:

- `amount instanceof float original` khớp vì giá trị đã có kiểu `float`.
- `amount instanceof double widened` khớp vì chuyển đổi từ `float` sang `double` giữ nguyên giá trị.
- `amount instanceof int whole` không khớp với `1000.01f`, vì chuyển đổi sang `int` sẽ bỏ phần thập phân và làm thay đổi giá trị.

Khác với ép kiểu số thông thường, primitive type pattern kiểm tra khả năng chuyển đổi chính xác trước khi tạo biến mẫu. Nếu chuyển đổi làm mất thông tin, pattern không khớp. Vì vậy, pattern này từng được đề xuất như một cách kiểm tra chuyển đổi số an toàn.

### Chuyển đổi số chính xác

Để hiểu ví dụ, cần phân biệt hai nhóm chuyển đổi:

- **Chuyển đổi không mất thông tin:** giá trị đích biểu diễn chính xác giá trị nguồn. Ví dụ, mọi giá trị `float` đều có thể biểu diễn chính xác bằng `double`.
- **Chuyển đổi có thể mất thông tin:** giá trị đích không biểu diễn được chính xác giá trị nguồn. Ví dụ, chuyển `1000.01f` sang `int` sẽ bỏ phần lẻ; chuyển một `int` lớn sang `byte` có thể vượt miền biểu diễn của `byte`.

Đề xuất primitive patterns dùng tính chính xác của chuyển đổi để quyết định pattern có khớp hay không. Nó không đơn giản thực hiện một phép cast rồi chấp nhận kết quả đã bị cắt cụt hoặc tràn số. Khái niệm *exact numeric conversion* là một điểm thiết kế quan trọng của tính năng, đồng thời cũng là vấn đề khiến nhóm ngôn ngữ quyết định dừng phát triển để chờ hướng thiết kế số của Java rõ ràng hơn.

## Những ngữ cảnh từng được mở rộng

Phạm vi của đề xuất rộng hơn một biểu thức `instanceof` đơn lẻ. Qua các lần preview, tính năng hướng tới việc cho phép primitive patterns trong các ngữ cảnh pattern matching và mở rộng `instanceof`, `switch` sang các kiểu nguyên thủy.

### `instanceof` với kiểu nguyên thủy

Đề xuất cho phép kiểm tra một giá trị nguyên thủy có thể chuyển chính xác sang kiểu nguyên thủy đích hay không, sau đó gán giá trị đã chuyển đổi cho biến mẫu. Ví dụ `float` ở phần trước minh họa trường hợp này.

Trong Java ổn định, `instanceof` kiểm tra quan hệ giữa các kiểu tham chiếu. Không thể viết `someInt instanceof int i` trong mã Java ổn định. Khi cần kiểm tra một đối tượng wrapper như `Integer`, vẫn có thể dùng pattern matching tham chiếu đã ổn định:

```java
Object value = Integer.valueOf(42);

if (value instanceof Integer number) {
    System.out.println(number + 1);
}
```

Lưu ý: ví dụ này kiểm tra lớp của đối tượng `Integer`. Nó không kiểm tra một giá trị `int` có thể chuyển chính xác sang `byte`, `short` hoặc kiểu nguyên thủy khác hay không.

### `switch` với giá trị nguyên thủy

Đề xuất cũng mở rộng `switch` để xử lý các kiểu nguyên thủy, bao gồm `long`, `float` và `double`, đồng thời cho phép dùng primitive type pattern và guard `when`. Một ví dụ preview từng được tài liệu Java minh họa:

```java
static String rating(double score) {
    return switch (score) {
        case 0d -> "0 điểm";
        case double value when value > 0d && value < 2.5d -> "Thấp";
        case double value when value >= 2.5d && value < 5d -> "Khá";
        case 5d -> "Tối đa";
        default -> "Không hợp lệ";
    };
}
```

Đoạn mã này thuộc primitive patterns preview. Không dùng nó làm ví dụ cho `switch` ổn định. Trong Java ổn định, `switch` vẫn hỗ trợ các kiểu selector truyền thống như `byte`, `short`, `char`, `int`, các wrapper `Byte`, `Short`, `Character`, `Integer`, `String` và `enum`; pattern matching trong `switch` đã ổn định cho kiểu tham chiếu từ JDK 21.

### Primitive patterns bên trong record patterns

Một hướng mở rộng khác là kiểm tra kiểu nguyên thủy ngay khi phân rã component của record. Ví dụ ý tưởng dưới đây minh họa một record có component `double` được kiểm tra bằng pattern `int`:

```java
record Measurement(double value) {}

// Cú pháp minh họa thuộc primitive patterns preview:
Object measurement = new Measurement(12.0);
if (measurement instanceof Measurement(int whole)) {
    System.out.println(whole);
}
```

Theo thiết kế preview, pattern chỉ khớp nếu giá trị component có thể chuyển chính xác sang `int`. Record patterns nói chung đã ổn định từ JDK 21, nhưng việc đặt primitive type pattern như `int whole` vào component pattern thuộc phần preview đã bị rút. Có thể dùng `var` pattern ổn định để lấy component theo đúng kiểu khai báo, sau đó tự kiểm tra chuyển đổi nếu cần.

## Lịch sử phiên bản và quyết định rút tính năng

| JDK | JEP | Trạng thái |
|---|---|---|
| 23 | JEP 455 | Preview lần đầu. |
| 24 | JEP 488 | Preview lần thứ hai. |
| 25 | JEP 507 | Preview lần thứ ba. |
| 26 | JEP 530 | Preview lần thứ tư; làm rõ thêm quy tắc chuyển đổi chính xác và dominance. |
| 27 | JEP 532 | Preview lần thứ năm; tài liệu JDK 27 vẫn đánh dấu là preview. |
| 28 | — | Nhóm thiết kế thông báo rút bản preview thứ sáu và loại bỏ tính năng khỏi JDK 28, kể cả khi bật preview. |

Quyết định rút tính năng được công bố trong thông báo ngày 09-11-2026 của các thành viên phụ trách thiết kế ngôn ngữ. Lý do được nêu là Project Valhalla đang nghiên cứu mô hình số mới cho Java, có thể bao gồm kiểu số do người dùng định nghĩa. Những kiểu số mới cũng cần có quy tắc chuyển đổi chính xác. Nếu chốt cách hiểu `exact numeric conversion` hiện tại quá sớm, thiết kế có thể không phù hợp với hướng phát triển đó.

Thông báo cũng đề cập kế hoạch phát triển một tính năng khác có tên *Constant Patterns*. Hướng này có thể tiếp tục một phần công việc về hỗ trợ giá trị nguyên thủy trong `switch`, nhưng là một thiết kế riêng. Tại thời điểm viết bài, không xem kế hoạch này là tính năng đã ổn định hoặc là sự thay thế hoàn chỉnh cho primitive type patterns.

## Cách viết Java ổn định hiện nay

Vì primitive patterns đã bị rút khỏi lộ trình JDK 28, nên hãy dùng các cấu trúc đã ổn định để thể hiện rõ ý định của chương trình.

### Kiểm tra kiểu wrapper bằng pattern matching

Khi đầu vào thực sự là một đối tượng có thể thuộc nhiều lớp wrapper, dùng type pattern tham chiếu trong `switch`:

```java
static String describe(Object value) {
    return switch (value) {
        case Integer number -> "Integer: " + number;
        case Long number -> "Long: " + number;
        case Double number -> "Double: " + number;
        case null -> "null";
        default -> "Kiểu khác";
    };
}
```

Đây là pattern matching cho kiểu tham chiếu, dùng được trong Java ổn định từ JDK 21. Khi một giá trị nguyên thủy được truyền vào vị trí `Object`, Java thực hiện boxing thành wrapper tương ứng. Việc khớp `Integer` chỉ nhận đối tượng `Integer`; nó không tự chuyển một `Long` có giá trị nhỏ thành `Integer`.

### Phân rã record có component nguyên thủy

Record patterns ổn định từ JDK 21. Nếu chỉ cần đọc component theo kiểu khai báo của record, dùng `var` pattern:

```java
record Measurement(double value) {}

static String describe(Object input) {
    return switch (input) {
        case Measurement(var value) -> "Giá trị: " + value;
        case null -> "null";
        default -> "Không phải Measurement";
    };
}
```

Biến `value` có kiểu được suy ra từ component `double` của record. Nếu nghiệp vụ yêu cầu chuyển giá trị đó sang `int`, hãy kiểm tra miền và phần thập phân một cách tường minh.

### Kiểm tra chuyển đổi số bằng điều kiện rõ ràng

Ví dụ sau chuyển `double` sang `int` khi giá trị hữu hạn, nằm trong miền `int` và không có phần thập phân:

```java
import java.util.OptionalInt;

static OptionalInt toIntIfWhole(double value) {
    if (!Double.isFinite(value)
            || value < Integer.MIN_VALUE
            || value > Integer.MAX_VALUE
            || value != Math.rint(value)) {
        return OptionalInt.empty();
    }

    return OptionalInt.of((int) value);
}
```

`Math.rint` trả về giá trị nguyên gần nhất dưới dạng `double`; so sánh với giá trị ban đầu giúp phát hiện phần lẻ. Kiểm tra `Double.isFinite` loại bỏ `NaN` và vô cực, còn hai phép so sánh bảo đảm giá trị nằm trong miền `int` trước khi cast. Đây là logic kiểm tra cụ thể cho một giá trị `double` nguyên nằm trong miền `int`; với cặp kiểu khác, hãy xây dựng điều kiện phù hợp với miền và độ chính xác của chúng.

Nếu chỉ cần chuyển `long` sang `int` và muốn phát hiện tràn số, Java cung cấp `Math.toIntExact(long)`. Phương thức này ném `ArithmeticException` khi giá trị nằm ngoài miền `int`:

```java
long count = 2_000_000_000L;
int narrowed = Math.toIntExact(count);
```

### Dùng `switch` ổn định cho các kiểu được hỗ trợ

Nếu giá trị là `int` và cần phân loại theo các hằng số, dùng `switch` truyền thống hoặc switch expression:

```java
static String status(int code) {
    return switch (code) {
        case 0 -> "Thành công";
        case 1, 2 -> "Cảnh báo";
        default -> "Không xác định";
    };
}
```

Với `double` cần phân loại theo khoảng, dùng `if`/`else` và kiểm tra `Double.isFinite` khi miền nghiệp vụ không chấp nhận `NaN` hoặc vô cực. Nếu có nhiều nhánh nghiệp vụ, có thể chuyển giá trị sang một `enum` phân loại trước rồi dùng `switch` trên enum. Cách này giữ cho logic miền giá trị và logic xử lý nhánh rõ ràng.

## Khi bảo trì mã preview cũ

Nếu một module từng thử primitive patterns trên JDK 23–27, hãy rà soát các biểu thức như `value instanceof int i`, các nhãn `case double d` hoặc primitive patterns lồng trong record patterns.

1. Xác định kiểu nguồn, kiểu đích và quy tắc chuyển đổi mà nhánh cũ mong muốn.
2. Nếu chỉ kiểm tra lớp của đối tượng, thay bằng pattern matching với wrapper hoặc kiểu tham chiếu phù hợp.
3. Nếu cần chuyển đổi số chính xác, viết kiểm tra miền, tính hữu hạn và phần lẻ trước khi cast; cân nhắc `Math.toIntExact` cho trường hợp `long` sang `int`.
4. Nếu dùng `switch` với `float` hoặc `double`, chuyển điều kiện thành các nhánh `if`/`else` hoặc phân loại sang enum rồi `switch`.
5. Kiểm thử các giá trị biên, giá trị ngoài miền, `NaN`, vô cực và giá trị có phần thập phân nếu các trường hợp đó thuộc miền đầu vào.

Đừng giả định mã preview sẽ tiếp tục biên dịch chỉ vì nó đã chạy trên JDK 27 với `--enable-preview`. Thông báo rút tính năng nói rõ JDK 28 sẽ không còn tính năng này ngay cả khi bật cờ preview.

## Kết luận

Primitive type patterns từng hướng tới việc đưa các kiểu nguyên thủy vào cùng mô hình pattern matching với kiểu tham chiếu, đồng thời dùng chuyển đổi số chính xác để tránh mất dữ liệu khi khớp pattern. Tuy nhiên, sau năm lần preview từ JDK 23 đến JDK 27, nhóm thiết kế đã quyết định ngừng phát triển và loại bỏ tính năng khỏi JDK 28 để chờ hướng thiết kế số của Java tiến thêm. Kiến thức cần áp dụng hiện nay là pattern matching ổn định cho kiểu tham chiếu và record patterns, kết hợp kiểm tra miền và chuyển đổi số tường minh cho dữ liệu nguyên thủy.

## Tài liệu tham khảo

- [Oracle Java 27 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html) — xác nhận JEP 532 là preview thứ năm trong JDK 27.
- [Oracle Java 27 — Primitive Types in Patterns, instanceof, and switch](https://docs.oracle.com/en/java/javase/27/language/primitive-types-patterns-instanceof-switch.html) — mô tả phạm vi và trạng thái preview của cú pháp primitive patterns ở JDK 27.
- [Oracle Java 27 — Preview Features](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html) — giải thích vòng đời, cách bật và rủi ro tương thích của preview features.
- [Inside Java — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — thông báo ngừng phát triển và loại bỏ tính năng khỏi JDK 28.
- [OpenJDK Amber mailing list — Withdrawing the Primitive Patterns preview feature](https://mail.openjdk.org/archives/list/amber-spec-experts@openjdk.org/thread/UYEK3PGOHN6R56AHJTSLPGAY363K666S/) — giải thích lý do liên quan đến hướng phát triển kiểu số của Project Valhalla và kế hoạch Constant Patterns.
- [Oracle Java 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) — phân biệt pattern matching cho `instanceof`, `switch` và record patterns đã ổn định với primitive patterns đang preview.
