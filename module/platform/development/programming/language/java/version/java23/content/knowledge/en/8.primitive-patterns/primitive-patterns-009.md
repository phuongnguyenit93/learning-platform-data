# Tính đầy đủ và các chuyển đổi luôn chính xác

Hai khái niệm **tính đầy đủ (exhaustiveness)** và **chuyển đổi luôn chính xác (unconditionally exact conversion)** từng là một phần quan trọng trong thiết kế Primitive Types in Patterns, instanceof, and switch. Tính năng này cho phép pattern matching kiểm tra giá trị primitive và chỉ khớp khi chuyển đổi sang kiểu đích không làm mất thông tin.

Tuy nhiên, Primitive Patterns đã bị nhóm OpenJDK Amber rút khỏi lộ trình phát triển vào tháng 11/2026. Vì vậy, bài này giải thích ý nghĩa của hai khái niệm để người đọc hiểu lịch sử Java 23 và tránh nhầm mã preview với ngôn ngữ Java hiện hành. Phần thực hành tập trung vào các cơ chế ổn định: exhaustive switch trên enum và sealed types, pattern matching cho reference types, cùng các API kiểm tra chuyển đổi số an toàn.

## 1. Trạng thái của Primitive Patterns

Primitive Patterns bắt đầu dưới dạng preview ở Java 23. Tính năng được thử nghiệm qua nhiều phiên bản nhưng chưa từng trở thành một phần ổn định của Java SE.

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| Java 23 | JEP 455 | Preview lần đầu |
| Java 24 | JEP 488 | Preview lần hai |
| Java 25 | JEP 507 | Preview lần ba |
| Java 26 | JEP 530 | Preview lần thứ tư |
| Java 27 | JEP 532 | Preview lần thứ năm và cuối cùng |
| Tháng 11/2026 | Draft JEP 8393282 | Dự định là preview lần sáu, sau đó bị rút |
| Java 28 | Quyết định của OpenJDK Amber | Primitive Patterns sẽ bị loại bỏ, kể cả khi bật preview |

Ngày 9/11/2026, nhóm phát triển thông báo dừng công việc với Primitive Types in Patterns, instanceof, and switch. Draft JEP 8393282 bị rút và tính năng sẽ không còn trong JDK 28. Vì vậy, việc JDK 27 từng cung cấp preview không phải lý do để bắt đầu dùng tính năng này trong mã sản phẩm. Cờ --enable-preview cũng không làm tính năng xuất hiện trở lại trong JDK 28.

Inside Java Newscast #117 giải thích một phần nguyên nhân: Project Valhalla đang đưa value classes vào Java và mở ra câu hỏi về các kiểu số do người dùng định nghĩa. Quy tắc chuyển đổi số của những kiểu mới này cần được thiết kế cùng với pattern matching. Nhóm phát triển chọn dừng Primitive Patterns để tránh cố định sớm một mô hình chuyển đổi có thể phải thay đổi.

## 2. Tính đầy đủ và tính chính xác trong thiết kế preview

Trong đề xuất Primitive Patterns, hai khái niệm phối hợp với nhau để xác định một switch có bao phủ miền giá trị hay không và thứ tự các case pattern có hợp lệ hay không.

### Tính đầy đủ (exhaustiveness)

Một switch là đầy đủ khi các nhãn case bao phủ mọi giá trị có thể xuất hiện ở selector. Nếu không có nhánh nào xử lý một giá trị hợp lệ, switch có thể bỏ sót trường hợp hoặc không thể tạo ra kết quả cho switch expression.

Ví dụ về ý tưởng tổng quát:

- Với enum, các nhãn case liệt kê tất cả hằng số.
- Với sealed hierarchy, các nhãn case bao phủ mọi lớp con hoặc interface con được phép.
- Trong thiết kế Primitive Patterns, phạm vi bao phủ được mở rộng sang kiểu primitive, wrapper và các pattern chuyển đổi giữa kiểu số.

Phần mở rộng cuối cùng là nội dung preview. Không nên suy ra rằng Java hiện hành có thể dùng primitive type pattern để làm switch trên long, float, double hoặc boolean.

### Chuyển đổi kiểm tra chính xác (exact testing conversion)

Trong đề xuất preview, một testing conversion được xem là chính xác nếu kết quả không mất thông tin và không phát sinh exception. Nếu chuyển đổi làm thay đổi độ lớn, độ chính xác, miền giá trị hoặc dấu thì chuyển đổi là inexact.

Ví dụ:

- Giá trị int 10 chuyển sang byte vẫn là 10, nên chuyển đổi không mất thông tin.
- Giá trị int 1000 chuyển sang byte thành -24, nên mất cả độ lớn và dấu.
- Giá trị int lớn chuyển sang float có thể mất các bit có nghĩa thấp vì float không biểu diễn được mọi giá trị int.
- Giá trị float có phần thập phân khi chuyển sang int bị làm tròn về phía 0.

JLS preview còn mô tả cách kiểm tra bằng một kiểu trung gian đủ rộng để so sánh giá trị gốc với giá trị sau chuyển đổi. Cách này tránh lỗi của phép kiểm tra round-trip đơn giản: một chuyển đổi đi và quay lại có thể mất thông tin ở cả hai chiều nhưng tình cờ cho ra giá trị ban đầu.

### Chuyển đổi luôn chính xác (unconditionally exact)

Đề xuất preview chia chuyển đổi luôn chính xác thành hai nhóm:

| Nhóm trong đặc tả preview | Ý nghĩa | Ví dụ |
|---|---|---|
| Type-based | Có thể chứng minh từ cặp kiểu rằng mọi giá trị nguồn đều chuyển đổi chính xác | byte sang int |
| Value-based | Chỉ một biểu thức hằng cụ thể được chứng minh là chuyển đổi chính xác | Hằng số int 42 sang byte |

Ví dụ byte sang int luôn giữ nguyên giá trị vì int có miền biểu diễn rộng hơn. Ngược lại, int sang byte không luôn chính xác, nhưng hằng số 42 có thể được chứng minh là nằm trong miền byte.

Đặc tả preview dùng tính chất này để kiểm tra dominance giữa các pattern trong switch. Một pattern đứng trước có thể khiến pattern phía sau không bao giờ được chọn; trình biên dịch cần biết các chuyển đổi nào luôn khớp để phát hiện trường hợp đó.

**Giới hạn cần nhớ:** các thuật ngữ exact testing conversion và unconditionally exact testing conversion ở đây thuộc phần mở rộng Primitive Patterns preview. JLS Java SE 27 chính thức không đưa primitive widening/narrowing conversion vào testing context của pattern matching. Chúng không phải API kiểm tra chuyển đổi mà ứng dụng có thể gọi trong Java ổn định.

## 3. Những cơ chế kiểm tra đầy đủ vẫn ổn định

Java hiện đại đã có các công cụ ổn định để viết switch đầy đủ trên miền giá trị có thể xác định.

Switch expression phải đầy đủ. Enhanced switch statement có dùng pattern label hoặc null label cũng phải đầy đủ; switch statement truyền thống không dùng các nhãn này vẫn giữ quy tắc tương thích cũ và không bắt buộc phải liệt kê mọi trường hợp.

### Switch expression với enum

Switch expression phải có kết quả cho mọi trường hợp. Khi selector là enum và các nhãn liệt kê đủ mọi hằng số, có thể bỏ default. Nếu enum được mở rộng và mã nguồn được biên dịch lại, trình biên dịch có thể phát hiện nhánh mới chưa được xử lý.

    enum OrderStatus {
        NEW,
        PAID,
        CANCELLED
    }

    static String label(OrderStatus status) {
        return switch (status) {
            case NEW -> "New";
            case PAID -> "Paid";
            case CANCELLED -> "Cancelled";
            case null -> "Missing status";
        };
    }

Nhãn null xử lý riêng trường hợp selector là null. Nếu không có nhãn null, switch trên một reference null sẽ ném NullPointerException. Đây là quy tắc của reference switch, không liên quan đến Primitive Patterns.

Khi muốn trình biên dịch giúp phát hiện enum mới, không nên thêm default chỉ để làm mất cảnh báo thiếu case. Nếu miền dữ liệu có thể mở rộng ngoài phạm vi enum đã biết, default có thể phù hợp hơn; cần chọn theo yêu cầu tương thích của ứng dụng.

### Switch expression với sealed hierarchy

Sealed class hoặc sealed interface giới hạn các kiểu trực tiếp được phép kế thừa hoặc triển khai. Khi tất cả nhánh được phép đều được xử lý, switch expression có thể đầy đủ mà không cần default.

    sealed interface Payment permits CardPayment, CashPayment {}

    record CardPayment(String lastFourDigits) implements Payment {}
    record CashPayment() implements Payment {}

    static String describe(Payment payment) {
        return switch (payment) {
            case null -> "No payment";
            case CardPayment card ->
                "Card ending " + card.lastFourDigits();
            case CashPayment cash -> "Cash";
        };
    }

Trình biên dịch biết CardPayment và CashPayment là toàn bộ các kiểu được phép triển khai Payment trong ví dụ này. Nếu hierarchy thay đổi, hãy biên dịch lại những switch phụ thuộc vào nó. Một lớp đã biên dịch theo hierarchy cũ có thể ném MatchException nếu lúc chạy gặp một nhánh mới mà bytecode cũ chưa xử lý.

Nếu một permitted subtype là non-sealed, nhánh đó vẫn có thể đại diện cho toàn bộ các lớp con của nó bằng một type pattern. Khi hierarchy không đóng hoặc selector có kiểu mở như Object, hãy dùng default để xử lý phần còn lại.

### Pattern matching cho reference types

Pattern matching cho instanceof đã ổn định từ Java 16. Pattern matching for switch và record patterns đã ổn định từ Java 21. Các cơ chế này vẫn dùng được để phân loại đối tượng theo kiểu tham chiếu.

    static String describeObject(Object value) {
        return switch (value) {
            case null -> "null";
            case String text -> "text: " + text;
            case Integer number -> "integer: " + number;
            default -> "other reference type";
        };
    }

Pattern Integer number kiểm tra đối tượng có phải Integer hay không rồi gắn đối tượng đó vào biến number. Nó không kiểm tra một giá trị primitive int có thể chuyển chính xác sang một kiểu primitive khác hay không.

### Switch trên kiểu số primitive hiện hành

Switch với các selector primitive char, byte, short và int cùng các nhãn hằng số đã tồn tại từ lâu. Có thể dùng nó để phân loại mã trạng thái hoặc các giá trị rời rạc:

    static String describeCode(int code) {
        return switch (code) {
            case 0 -> "Success";
            case 1 -> "Retry";
            case 2 -> "Rejected";
            default -> "Unknown code: " + code;
        };
    }

Đối với các khoảng số hoặc điều kiện phụ thuộc giá trị, dùng if/else hoặc một phương thức kiểm tra miền giá trị. Không thay chúng bằng primitive type pattern preview.

## 4. Chuyển đổi số chính xác bằng API Java ổn định

Quy tắc chuyển đổi primitive thông thường vẫn áp dụng trong Java. Widening conversion không đồng nghĩa với việc luôn giữ nguyên mọi bit. Chẳng hạn, int sang float và long sang float/double có thể mất độ chính xác. Narrowing conversion có thể mất miền giá trị, cắt phần thập phân hoặc thay đổi dấu.

| Chuyển đổi | Hành vi cần lưu ý |
|---|---|
| int sang long | Luôn giữ nguyên giá trị |
| int sang double | Luôn giữ nguyên giá trị |
| int sang float | Có thể mất bit chính xác ở các giá trị lớn |
| long sang float hoặc double | Có thể mất độ chính xác |
| int sang byte | Loại bỏ các bit cao; giá trị có thể đổi dấu |
| double sang int | Cắt phần thập phân về phía 0; NaN thành 0; giá trị quá lớn hoặc quá nhỏ bị giới hạn ở miền int |

Vì cast primitive thông thường không báo lỗi khi mất thông tin, hãy dùng API có kiểm tra khi yêu cầu nghiệp vụ đòi hỏi kết quả chính xác.

### Chuyển long sang int với Math.toIntExact

Math.toIntExact(long) trả về int nếu giá trị nằm trong miền int và ném ArithmeticException nếu vượt giới hạn.

    long databaseId = 2_000_000_000L;
    int id = Math.toIntExact(databaseId);

    // Ném ArithmeticException vì giá trị lớn hơn Integer.MAX_VALUE.
    int invalidId = Math.toIntExact(3_000_000_000L);

Các phương thức Math.addExact, subtractExact, multiplyExact, incrementExact và decrementExact cũng giúp phát hiện tràn số nguyên. Phép cộng hoặc nhân int/long thông thường có thể tràn mà không ném exception.

    int quantity = 50_000;
    int unitPrice = 50_000;
    int total = Math.multiplyExact(quantity, unitPrice);

Nếu kết quả không nằm trong miền int, phép nhân trên ném ArithmeticException thay vì âm thầm quay vòng bit.

### Chuyển BigDecimal sang số nguyên

Khi dữ liệu đến từ tiền tệ, JSON, CSV hoặc cơ sở dữ liệu dạng decimal, BigDecimal cung cấp các phương thức kiểm tra phần thập phân và giới hạn kiểu đích:

    BigDecimal whole = new BigDecimal("42.00");
    int count = whole.intValueExact();       // 42

    BigDecimal fraction = new BigDecimal("42.50");
    int invalidCount = fraction.intValueExact();
    // Ném ArithmeticException vì còn phần thập phân.

Các phương thức byteValueExact, shortValueExact, intValueExact và longValueExact đều ném ArithmeticException nếu giá trị không thể biểu diễn chính xác ở kiểu đích. Với số nguyên lớn hơn long, dùng BigInteger và các phương thức intValueExact/longValueExact khi cần thu hẹp kiểu.

Khi dữ liệu đầu vào là chuỗi decimal, tạo BigDecimal trực tiếp từ chuỗi để giữ chính xác giá trị thập phân. Tránh tạo BigDecimal từ một literal double nếu mục tiêu là giữ nguyên số thập phân mà người dùng đã nhập.

### Chuyển double sang int với kiểm tra tường minh

Java không có một phương thức chuẩn tương đương Math.toIntExact cho mọi chuyển đổi double sang int. Nếu cần chấp nhận đúng số nguyên hữu hạn trong miền int, có thể kiểm tra trước khi cast:

    static int toIntExact(double value) {
        boolean negativeZero =
                Double.doubleToRawLongBits(value)
                == Double.doubleToRawLongBits(-0.0d);

        if (!Double.isFinite(value)
                || negativeZero
                || value < Integer.MIN_VALUE
                || value > Integer.MAX_VALUE
                || value != Math.rint(value)) {
            throw new ArithmeticException(
                    "Value is not an exact int: " + value);
        }

        return (int) value;
    }

    int accepted = toIntExact(42.0);   // 42
    int rejected = toIntExact(42.5);   // ArithmeticException

Hàm kiểm tra:

1. Giá trị phải hữu hạn; NaN và hai vô cực bị từ chối.
2. Giá trị phải nằm trong miền Integer.MIN_VALUE đến Integer.MAX_VALUE.
3. Giá trị phải là số nguyên; Math.rint giúp phát hiện phần thập phân.
4. Ví dụ còn từ chối -0.0 để không làm mất dấu âm của zero. Nếu nghiệp vụ xem -0.0 và 0.0 là cùng một giá trị, có thể bỏ riêng điều kiện này.

Sau khi tất cả điều kiện đạt, cast sang int không làm mất phần thông tin mà hàm yêu cầu bảo toàn. Nếu cần chuyển double sang long, phải chấp nhận cận dưới -2^63 nhưng loại trừ cận trên 2^63 vì Long.MAX_VALUE không thể biểu diễn chính xác dưới dạng double. Không dùng phép so sánh với (double) Long.MAX_VALUE như thể nó vẫn là số nguyên lớn nhất chính xác.

## 5. Chọn cách xử lý theo tình huống

| Tình huống | Cơ chế hiện hành nên dùng |
|---|---|
| Phân loại enum và muốn phát hiện hằng số mới khi biên dịch lại | Switch expression liệt kê mọi enum constant, không thêm default nếu không cần |
| Phân loại một hierarchy đóng | Sealed types kết hợp reference type pattern switch đầy đủ |
| Phân loại String, Integer hoặc các đối tượng khác | Pattern matching cho instanceof hoặc switch đã ổn định |
| Chọn hành động theo một mã int cố định | Switch trên int với case constant |
| Chọn hành động theo khoảng số | if/else hoặc hàm phân loại miền giá trị |
| Thu hẹp long sang int | Math.toIntExact |
| Chuyển decimal sang kiểu nguyên | BigDecimal.*ValueExact |
| Phát hiện tràn khi cộng/nhân int hoặc long | Math.addExact, subtractExact, multiplyExact |
| Chuyển floating-point sang số nguyên mà không mất phần thập phân | Kiểm tra hữu hạn, miền giá trị và phần thập phân trước khi cast |

## 6. Di chuyển mã đã thử nghiệm với Primitive Patterns

Nếu dự án từng thử JEP 455, 488, 507, 530 hoặc 532, hãy rà soát các đoạn dùng primitive type pattern, primitive instanceof pattern và switch selector long/float/double/boolean.

1. Tìm các pattern có kiểu primitive và những switch dùng selector không được hỗ trợ trong switch ổn định.
2. Với switch theo mã int rời rạc, chuyển về case constant. Với điều kiện theo khoảng, chuyển sang if/else hoặc hàm kiểm tra.
3. Với mục tiêu phân loại đối tượng, dùng reference type patterns đã ổn định.
4. Với switch cần bao phủ toàn bộ domain, dùng enum hoặc sealed hierarchy nếu miền dữ liệu thực sự đóng; nếu không, thêm default có chủ đích.
5. Với yêu cầu không mất thông tin, dùng Math exact methods, BigDecimal exact methods hoặc kiểm tra miền giá trị trước khi cast.
6. Xóa cờ preview khỏi cấu hình build khi dự án không còn dùng bất kỳ preview feature nào khác. Nếu vẫn có preview feature khác, đánh giá và cấu hình riêng theo JDK mục tiêu.
7. Biên dịch và kiểm thử lại bằng JDK đích. Không dùng việc một bản JDK 27 chạy được preview làm bằng chứng rằng mã sẽ chạy trên JDK 28.

## 7. Điều cần ghi nhớ

- Primitive Patterns là một tính năng preview đã bị rút khỏi lộ trình; không dùng nó làm nền tảng cho mã Java mới.
- Tính đầy đủ vẫn là nguyên tắc quan trọng và có hỗ trợ ổn định qua switch expressions, enum, sealed types và reference patterns.
- Khái niệm exact testing conversion và unconditionally exact thuộc đề xuất Primitive Patterns. JLS Java SE 27 chính thức không đưa chuyển đổi primitive vào testing context ổn định.
- Widening conversion có thể mất độ chính xác; narrowing conversion có thể mất độ lớn, dấu hoặc phần thập phân.
- Khi cần bảo toàn số, hãy chọn API kiểm tra rõ ràng như Math.toIntExact, Math.addExact và BigDecimal.intValueExact.
- Luôn kiểm tra đúng phiên bản JDK và trạng thái preview trước khi đưa một đề xuất ngôn ngữ vào sản phẩm.

## Tài liệu tham khảo

1. [OpenJDK / Inside Java — Withdrawing the Primitive Patterns Preview Feature](https://inside.java/2026/11/11/withdraw-primitive-patterns-preview/) — quyết định dừng phát triển và loại khỏi JDK 28.
2. [OpenJDK Amber — thông báo rút Primitive Patterns](https://mail.openjdk.org/archives/list/amber-spec-experts%40openjdk.org/message/UYEK3PGOHN6R56AHJTSLPGAY363K666S/) — lịch sử preview và draft JEP 8393282.
3. [Inside Java Newscast #117 — Numeric Conversion and Primitive Patterns](https://inside.java/newscast/117/) — bối cảnh tương tác với Value Classes của Project Valhalla.
4. [JEP 455](https://openjdk.org/jeps/455), [JEP 488](https://openjdk.org/jeps/488), [JEP 507](https://openjdk.org/jeps/507), [JEP 530](https://openjdk.org/jeps/530), [JEP 532](https://openjdk.org/jeps/532) — các vòng preview của Primitive Patterns.
5. [JEP 441: Pattern Matching for switch](https://openjdk.org/jeps/441) — tính năng switch pattern đã ổn định trong Java 21.
6. [JEP 440: Record Patterns](https://openjdk.org/jeps/440) — record patterns ổn định từ Java 21.
7. [JEP 409: Sealed Classes](https://openjdk.org/jeps/409) — sealed classes ổn định từ Java 17.
8. [JEP 361: Switch Expressions](https://openjdk.org/jeps/361) — switch expressions ổn định từ Java 14.
9. [JEP 394: Pattern Matching for instanceof](https://openjdk.org/jeps/394) — pattern matching cho reference types ổn định từ Java 16.
10. [Java Language Specification 27 — Chapter 5: Conversions and Contexts](https://docs.oracle.com/javase/specs/jls/se27/html/jls-5.html) — quy tắc chuyển đổi primitive, widening và narrowing trong Java ổn định.
11. [Java Language Specification 27 — Chapter 14: Blocks, Statements, and Patterns](https://docs.oracle.com/javase/specs/jls/se27/html/jls-14.html) — switch blocks và tính đầy đủ của enhanced switch.
12. [Oracle Java SE 27 — Switch Expressions and Statements](https://docs.oracle.com/en/java/javase/27/language/switch-expressions-statements.html) — exhaustive switch, enum và sealed hierarchy.
13. [Oracle Java SE 27 — Math API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/Math.html) — các phương thức exact cho phép toán số nguyên.
14. [Oracle Java SE 27 — BigDecimal API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/math/BigDecimal.html) — các phương thức chuyển đổi số nguyên có kiểm tra mất thông tin.
