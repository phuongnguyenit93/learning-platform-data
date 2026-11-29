# Pattern nguyên thủy

## Trạng thái: preview đầu tiên ở Java 23, preview lần 5 ở Java 27

Tính đến ngày 29-11-2026, cần phân biệt phiên bản cuối cùng có tính năng với hướng phát triển tiếp theo:

- Java SE 27 là bản GA mới nhất có Primitive Patterns. Tính năng ở lần preview thứ năm qua [JEP 532](https://openjdk.org/jeps/532), sau lần preview đầu tiên trong Java 23 qua [JEP 455](https://openjdk.org/jeps/455).
- Ngày 09-11-2026, các steward của ngôn ngữ Java thông báo dừng phát triển Primitive Patterns. Bản nháp [JEP 8393282](https://openjdk.org/jeps/8393282), vốn đề xuất preview lần thứ sáu cho JDK 28, sẽ bị rút; tính năng sẽ bị loại khỏi JDK 28 và không còn dùng được ở bản đó, kể cả khi bật `--enable-preview`.

Do đó, Primitive Patterns **chưa từng trở thành tính năng ổn định**. JDK 27 là bản cuối cùng có thể thử tính năng này; không được xem nó là một phần của Java 28 trở đi.

### Primitive Patterns giải quyết vấn đề gì?

Trước thay đổi này, pattern matching của Java chủ yếu kiểm tra kiểu tham chiếu. Các phép chuyển đổi giữa kiểu nguyên thủy thường phải dùng ép kiểu tường minh hoặc tự kiểm tra miền giá trị. Ép một giá trị số sang kiểu hẹp hơn có thể làm mất dữ liệu mà không ném ngoại lệ. Ví dụ, ép `int` sang `byte` có thể làm thay đổi giá trị nếu số nằm ngoài miền biểu diễn của `byte`.

Primitive Patterns mở rộng pattern matching để làm việc trực tiếp với kiểu nguyên thủy. Trong Java 27, phạm vi chính gồm:

- Cho phép dùng kiểu nguyên thủy trong các ngữ cảnh pattern, bao gồm type pattern và thành phần của record pattern.
- Mở rộng `instanceof` để kiểm tra khả năng chuyển đổi an toàn giữa các kiểu, kể cả kiểu nguyên thủy.
- Cho phép `switch` nhận mọi kiểu nguyên thủy (`byte`, `short`, `char`, `int`, `long`, `float`, `double`, `boolean`) cùng các kiểu wrapper tương ứng.
- Cho phép dùng mệnh đề `when` để bổ sung điều kiện cho pattern trong `switch`.

Điểm cốt lõi của bản preview JDK 27 là **phép kiểm tra chỉ thành công khi chuyển đổi có thể thực hiện chính xác**, không làm mất thông tin và không phát sinh ngoại lệ. Điều này giúp chương trình kiểm tra một phép chuyển đổi trước khi sử dụng giá trị đã chuyển đổi. Phần dưới mô tả phạm vi của preview cuối cùng này để giải thích tính năng đã cung cấp; nó không phải cam kết rằng các cú pháp đó sẽ tồn tại trong JDK tiếp theo.

### Kiểm tra phép chuyển đổi nguyên thủy bằng `instanceof`

`instanceof` có thể được dùng theo hai cách. Dạng so sánh kiểu chỉ trả về `boolean`; dạng pattern matching còn khai báo biến nhận giá trị đã chuyển đổi khi phép kiểm tra thành công.

```java
static void inspect(int value) {
    // Chỉ kiểm tra: value có thể chuyển chính xác sang byte không?
    if (value instanceof byte) {
        System.out.println((byte) value);
    }

    // Kiểm tra và đồng thời tạo biến byte nếu chuyển đổi chính xác.
    if (value instanceof byte small) {
        System.out.println("Giá trị byte: " + small);
    } else {
        System.out.println("Giá trị nằm ngoài miền byte");
    }
}
```

Với `value = 42`, pattern `byte small` khớp và biến `small` nhận giá trị `42`. Với `value = 128`, pattern không khớp vì `128` không thể biểu diễn bằng `byte`. Chương trình không âm thầm thu hẹp giá trị thành một số khác như phép ép kiểu `(byte) value` thông thường.

Quy tắc này cũng áp dụng cho chuyển đổi giữa các kiểu số có độ chính xác khác nhau:

```java
static void inspect(float value) {
    if (value instanceof double asDouble) {
        System.out.println("double: " + asDouble);
    }

    if (value instanceof int asInt) {
        System.out.println("int: " + asInt);
    }
}

static void example() {
    inspect(1000.01f);
}
```

Phép chuyển `float` sang `double` giữ nguyên giá trị nhị phân đang có trong `float`, nên pattern `double` khớp. Kết quả in ra có thể là `1000.010009765625`: `double` giữ chính xác giá trị `float` đã được lưu, chứ không khôi phục số thập phân lý tưởng `1000.01`. Pattern `int` không khớp vì chuyển `1000.01f` sang `int` sẽ bỏ phần thập phân.

### Dùng kiểu nguyên thủy trong `switch`

Trong Java 27, biểu thức hoặc câu lệnh `switch` có thể nhận `long`, `float`, `double` và `boolean`, bên cạnh các kiểu nguyên thủy vốn đã được hỗ trợ (`byte`, `short`, `char`, `int`). Các kiểu wrapper tương ứng cũng được hỗ trợ. Với selector là `long`, `float`, `double` hoặc `boolean`, nhãn hằng phải có kiểu tương ứng với selector hoặc kiểu wrapper của nó.

Pattern và `when` giúp gom việc phân loại giá trị vào cùng một `switch`:

```java
static String classify(float value) {
    return switch (value) {
        case 0f -> "zero";
        case float number when number > 0f && number <= 10f -> "small positive";
        case float number -> "other";
    };
}
```

Nhãn `case float number` cuối cùng nhận các giá trị `float` còn lại. Guard `when` chỉ áp dụng cho pattern ngay trước nó. Vì pattern cuối bao phủ toàn bộ kiểu selector, biểu thức `switch` này không cần thêm `default`.

### Primitive Patterns trong record pattern

Pattern nguyên thủy cũng có thể kiểm tra thành phần của record. Ví dụ, một record lưu thành phần dưới dạng `double` nhưng nơi sử dụng có thể kiểm tra xem giá trị đó có thể chuyển chính xác thành `float` hay `int`:

```java
record Measurement(double value) { }

static void inspect(Measurement measurement) {
    if (measurement instanceof Measurement(float value)) {
        System.out.println("Giá trị float: " + value);
    }

    if (measurement instanceof Measurement(int value)) {
        System.out.println("Giá trị int: " + value);
    }
}
```

Mỗi pattern thành phần chỉ khớp khi phép chuyển đổi từ giá trị đang lưu sang kiểu được khai báo là an toàn. Ví dụ, một `double` biểu diễn chính xác giá trị `float` có thể khớp với `float`; một `double` có phần thập phân không thể chuyển chính xác sang `int` thì không khớp với pattern `int`.

### Lịch sử preview và thay đổi qua từng JDK

| JDK | JEP | Trạng thái và điểm cần nhớ |
|---|---|---|
| Java 23 | [JEP 455](https://openjdk.org/jeps/455) | Preview lần đầu. Primitive type pattern được mở rộng vào các ngữ cảnh pattern; `instanceof` và `switch` được mở rộng để làm việc với các kiểu nguyên thủy. |
| Java 24 | [JEP 488](https://openjdk.org/jeps/488) | Preview lần thứ hai; không có thay đổi đáng kể so với lần đầu. |
| Java 25 | [JEP 507](https://openjdk.org/jeps/507) | Preview lần thứ ba; không có thay đổi đáng kể. |
| Java 26 | [JEP 530](https://openjdk.org/jeps/530) | Preview lần thứ tư. Định nghĩa *unconditional exactness* được mở rộng và kiểm tra dominance giữa các pattern trong `switch` chặt chẽ hơn. |
| Java 27 | [JEP 532](https://openjdk.org/jeps/532) | Preview lần thứ năm và là lần cuối cùng; đặc tả không có thay đổi quy phạm đáng kể so với lần preview trước. |
| Java 28 (dự kiến) | [Bản nháp JEP 8393282](https://openjdk.org/jeps/8393282) | Đề xuất preview lần thứ sáu đã bị rút. OpenJDK thông báo tính năng sẽ bị loại khỏi JDK 28, kể cả khi bật `--enable-preview`. |

Lịch sử này cho thấy số lần preview không đồng nghĩa tính năng sẽ được ổn định. Java 27 vẫn liệt kê Primitive Patterns trong nhóm preview, không phải nhóm tính năng ngôn ngữ đã hoàn tất. Các điều chỉnh ở Java 26 về tính chính xác của phép chuyển đổi và dominance cũng cho thấy đặc tả đã tiếp tục thay đổi trong quá trình preview.

### Vì sao tính năng bị rút?

Thông báo ngày 09-11-2026 nêu rằng Project Valhalla đang nghiên cứu hướng mới cho số học trong Java, bao gồm khả năng có các kiểu số do người dùng định nghĩa. Những kiểu số mới này cũng cần hỗ trợ chuyển đổi số chính xác. Vì thiết kế số học của Valhalla vẫn đang tiến hóa, các steward cho rằng còn quá sớm để chốt định nghĩa *exact numeric conversion* hiện tại của Primitive Patterns.

Việc rút một preview là hiếm nhưng đã được quy trình Java dự liệu. Theo [JEP 12](https://openjdk.org/jeps/12#Process-issues), một preview có thể bị loại ở bản JDK kế tiếp thông qua issue theo dõi trong JDK Bug System; không cần phát hành một JEP mới để hoàn tất việc rút bỏ.

### Constant Patterns là hướng thay thế được đề cập

Thông báo rút Primitive Patterns cho biết nhóm dự định giới thiệu một tính năng khác tên là **Constant Patterns**. Thiết kế này kế thừa một phần công việc đã làm, trong đó có hỗ trợ primitive rộng hơn cho `switch`, và cho phép một số hằng xuất hiện như pattern lồng trong record pattern, chẳng hạn `case Point(0, 0)`. Mục tiêu là biểu đạt pattern gọn và có thể kết hợp tốt hơn, đồng thời giảm một số trường hợp cần `when`.

Constant Patterns là một hướng thiết kế riêng, không phải tên mới cho toàn bộ Primitive Patterns. Thông báo ngày 09-11-2026 mới nêu kế hoạch và cho biết bản nháp JEP sẽ được công bố sau; không nên suy ra rằng toàn bộ khả năng `instanceof` với primitive hay kiểm tra exact conversion đã được giữ lại, hoặc đã có thể dùng trong JDK 27/28.

### Chạy thử trên JDK 27

JDK 27 là bản phát hành cuối cùng có Primitive Patterns. Muốn thử tính năng bằng JDK này, phải bật preview ở cả bước biên dịch và bước chạy:

```bash
javac --enable-preview --release 27 PrimitivePatternsDemo.java
java --enable-preview PrimitivePatternsDemo
```

`--release 27` chọn mức ngôn ngữ Java 27; `--enable-preview` cho phép dùng các tính năng preview của đúng bản JDK đó. Cần dùng JDK 27 cho cả `javac` và `java`. Mã dùng preview của một bản Java cũ không được bảo đảm sẽ biên dịch hoặc chạy trên bản mới hơn, vì đặc tả preview có thể tiếp tục thay đổi.

Trong IDE hoặc công cụ build, cần cấu hình toolchain ở JDK 27 và bật preview cho cả compiler lẫn runtime. Chỉ bật cờ cho compiler là chưa đủ để chạy chương trình.

### Nên áp dụng thế nào ở thời điểm hiện tại?

- Nếu dự án cần mã nguồn Java ổn định, không nên đưa Primitive Patterns vào mã sản phẩm: tính năng chỉ có ở preview JDK 27 và đã được thông báo sẽ bị loại khỏi JDK 28.
- Nếu đang duy trì mã thử nghiệm trên JDK 27, hãy giữ toolchain ở JDK 27 và bật preview ở cả compile lẫn run. Trước khi chuyển sang JDK 28, phải loại bỏ các pattern nguyên thủy và phần `switch` chỉ được hỗ trợ nhờ preview này; `--enable-preview` trên JDK 28 cũng không khôi phục được tính năng.
- Với mã cần chạy trên các JDK tiếp theo, hãy dùng kiểm tra miền giá trị, phép chuyển đổi tường minh hoặc nhánh `if`/`else` phù hợp với nghiệp vụ. Đối với `switch` trên `long`, `float`, `double` hay `boolean`, chọn cấu trúc thay thế được JDK mục tiêu hỗ trợ.

Trạng thái chính xác cần ghi nhớ hiện nay là: **Primitive Patterns được preview lần đầu ở Java 23, preview lần thứ năm và cuối cùng ở Java 27, sau đó bị rút khỏi lộ trình và được thông báo sẽ loại khỏi JDK 28**. Không có preview lần sáu và không có bản ổn định của tính năng này theo quyết định đã công bố.

### Tài liệu chính thức

- [Java Language Changes by Release — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-release.html)
- [Java Language Changes Summary — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
- [Type Patterns — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/type-patterns.html)
- [Record Patterns — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/record-patterns.html)
- [Switch Expressions and Statements — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html)
- [Safe Casting with `instanceof` and `switch` — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/safe-casting-instanceof-switch.html)
- [Preview Features — Java SE 27](https://docs.oracle.com/en/java/javase/27/language/preview-language-vm-features.html)
- [Java Language Specification: Primitive Types in Patterns, `instanceof`, and `switch` (Fifth Preview)](https://docs.oracle.com/javase/specs/jls/se27/preview/specs/primitive-types-in-patterns-instanceof-switch-jls.html)
- [Withdrawing the Primitive Patterns Preview Feature — Inside Java, 11-11-2026](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/)
- [Thông báo rút Primitive Patterns trên Amber spec-experts, 09-11-2026](https://www.mail-archive.com/amber-spec-experts@openjdk.org/msg00923.html)
- [JEP 12: quy trình rút một preview feature](https://openjdk.org/jeps/12#Process-issues)
