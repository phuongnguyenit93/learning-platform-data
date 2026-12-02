# Console.format, printf, readLine và readPassword với Locale tường minh

`java.io.Console` cung cấp API tương tác với console của JVM: hiển thị nội dung đã định dạng, đọc một dòng và đọc mật khẩu mà không echo ký tự ra terminal. Từ **JDK 23**, bốn method có overload nhận `java.util.Locale` tường minh:

- `format(Locale, String, Object...)`
- `printf(Locale, String, Object...)`
- `readLine(Locale, String, Object...)`
- `readPassword(Locale, String, Object...)`

Các overload này là API ổn định, không phải preview hay incubator. Trên JDK 27, có thể dùng trực tiếp. Mục đích của `Locale` là quyết định cách định dạng số, ngày giờ và nội dung prompt theo quy ước ngôn ngữ/vùng miền đã chọn, độc lập với default format locale của máy đang chạy.

Cần phân biệt ba lớp riêng: **Locale quyết định quy tắc biểu diễn nội dung**, **format string quyết định cấu trúc chuỗi**, còn **charset của console quyết định mã hóa ký tự khi đọc/ghi với terminal**. Chọn đúng Locale không tự sửa lỗi encoding hoặc font terminal.

## 1. Vì sao cần Locale tường minh?

Nếu gọi các overload không nhận Locale, Console sử dụng *default format locale* của JVM. Giá trị này thường đến từ cấu hình môi trường hoặc cấu hình khởi động của tiến trình. Hai máy chạy cùng một chương trình có thể hiển thị số và ngày tháng khác nhau.

Ví dụ, số thập phân `1234567.89` có thể được hiển thị theo quy ước khác nhau:

| Locale | Cách phân nhóm và dấu thập phân minh họa |
|---|---|
| `Locale.US` | `1,234,567.89` |
| `Locale.FRANCE` | `1 234 567,89` |
| `Locale.GERMANY` | `1.234.567,89` |

Dấu phân nhóm của Pháp trong ví dụ là narrow no-break space. Dữ liệu locale và quy tắc định dạng có thể được cập nhật giữa các phiên bản JDK, vì vậy không nên dùng chuỗi hiển thị đã định dạng làm định dạng lưu trữ hoặc giao thức trao đổi.

Dùng Locale tường minh giúp một thao tác có kết quả định dạng dự đoán được theo lựa chọn của ứng dụng:

~~~java
import java.io.Console;
import java.util.Locale;

Console console = System.console();

if (console == null) {
    throw new IllegalStateException("Không có console tương tác");
}

double amount = 1_234_567.89;

console.printf(Locale.US,
        "US: %1$,.2f%n", amount);

console.printf(Locale.FRANCE,
        "France: %1$,.2f%n", amount);

console.printf(Locale.forLanguageTag("vi-VN"),
        "Việt Nam: %1$,.2f%n", amount);
~~~

`Locale.forLanguageTag("vi-VN")` tạo Locale từ BCP 47 language tag. Cũng có thể dùng các hằng có sẵn như `Locale.US`, `Locale.FRANCE`, `Locale.GERMANY` hoặc `Locale.ROOT`.

### Default format locale và Locale truyền vào method

Overload không có Locale dùng default format locale. Có thể đọc giá trị hiện tại bằng:

~~~java
Locale defaultFormatLocale =
        Locale.getDefault(Locale.Category.FORMAT);
~~~

Overload có Locale sử dụng chính Locale được truyền vào cho lần định dạng đó; nó không thay đổi default locale toàn cục của JVM. Nhờ vậy, cùng một chương trình có thể hiển thị báo cáo theo `Locale.US`, nhưng hiển thị prompt cho người dùng theo `Locale.forLanguageTag("vi-VN")`.

Nếu truyền `null` cho tham số Locale của bốn overload mới, API quy định **không áp dụng localization**. Dù được hỗ trợ, trong mã ứng dụng nên truyền một Locale có chủ đích để người đọc thấy rõ quy ước định dạng cần dùng. `Locale.ROOT` là lựa chọn trung tính về ngôn ngữ/vùng miền khi cần quy tắc trung lập; nó không thay thế một định dạng máy có đặc tả riêng.

## 2. Bốn overload nhận Locale

| Method | Giá trị trả về | Tác dụng của Locale |
|---|---|---|
| `format(Locale, format, args...)` | `Console` | Định dạng nội dung ghi ra console |
| `printf(Locale, format, args...)` | `Console` | Tương tự `format`, là method tiện dụng |
| `readLine(Locale, format, args...)` | `String` | Định dạng prompt trước khi đọc một dòng |
| `readPassword(Locale, format, args...)` | `char[]` | Định dạng prompt trước khi đọc mật khẩu, không echo |

Các overload Locale được bổ sung trong JDK 23. Các overload cũ không nhận Locale vẫn tồn tại và tiếp tục dùng default format locale.

### format và printf

`printf(locale, format, args)` tương đương `format(locale, format, args)`. Cả hai ghi chuỗi đã định dạng vào output của Console và trả về chính Console, nên có thể nối lời gọi nếu cần.

~~~java
console.format(Locale.US, "Amount: %1$,.2f%n", amount)
       .printf(Locale.FRANCE, "Montant: %1$,.2f%n", amount);
~~~

### readLine và readPassword

Hai method này dùng Locale chỉ để định dạng phần prompt. Chúng không tự phân tích hoặc chuyển đổi dữ liệu người dùng nhập theo locale.

~~~java
String name = console.readLine(
        Locale.forLanguageTag("vi-VN"),
        "Xin chào %s. Nhập mã khách hàng: ",
        "bạn"
);

char[] password = console.readPassword(
        Locale.forLanguageTag("vi-VN"),
        "Mật khẩu cho %s: ",
        name
);
~~~

Nếu cần parse một chuỗi số do người dùng nhập, hãy dùng parser phù hợp như `NumberFormat` với cùng Locale đã chọn. Không giả định `readLine(Locale, ...)` tự chuyển dấu phẩy thập phân hoặc chữ số địa phương thành kiểu số Java.

## 3. Format string và cách Locale ảnh hưởng kết quả

Các method Console dùng cú pháp format của `java.util.Formatter`. Cấu trúc tổng quát cho conversion có đối số:

~~~text
%[argument_index$][flags][width][.precision]conversion
~~~

- `argument_index$`: chọn đối số theo vị trí; đối số đầu tiên là `1$`.
- `flags`: điều chỉnh cách hiển thị, ví dụ `,` để nhóm chữ số hoặc `+` để hiện dấu.
- `width`: độ rộng tối thiểu.
- `.precision`: độ chính xác, thường là số chữ số sau dấu thập phân với `%f`.
- `conversion`: kiểu chuyển đổi như `s`, `d`, `f`, `t`.

Một số conversion thường dùng:

| Conversion | Ý nghĩa |
|---|---|
| `%s` | Chuỗi |
| `%d` | Số nguyên thập phân |
| `%f` | Số thực dạng thập phân |
| `%,.2f` | Số thực có phân nhóm hàng nghìn và hai chữ số thập phân |
| `%tF` | Ngày theo dạng năm-tháng-ngày |
| `%tB` | Tên tháng theo Locale |
| `%tA` | Tên thứ trong tuần theo Locale |
| `%n` | Ký tự xuống dòng theo nền tảng |
| `%%` | Ký tự phần trăm literal |

Locale tác động rõ tới các conversion số và ngày giờ. Ví dụ:

~~~java
import java.io.Console;
import java.time.LocalDate;
import java.util.Locale;

Console console = System.console();
if (console == null) {
    throw new IllegalStateException("Console không khả dụng");
}

double price = 1234567.89;
LocalDate today = LocalDate.of(2026, 11, 29);

console.printf(Locale.US,
        "Date: %1$tA, %1$tB %1$te %1$tY%n", today);
console.printf(Locale.US,
        "Price: %1$,.2f%n", price);

console.printf(Locale.FRANCE,
        "Date : %1$tA %1$te %1$tB %1$tY%n", today);
console.printf(Locale.FRANCE,
        "Prix : %1$,.2f%n", price);
~~~

Tên thứ và tên tháng được định dạng theo Locale. Dấu phân nhóm và dấu thập phân cũng thay đổi theo quy ước vùng miền.

### Định dạng tiền tệ

`%f` chỉ định dạng số, không tự thêm ký hiệu tiền tệ hoặc quyết định loại tiền. Khi cần ký hiệu tiền tệ phù hợp Locale, dùng `NumberFormat.getCurrencyInstance(locale)`:

~~~java
import java.io.Console;
import java.math.BigDecimal;
import java.text.NumberFormat;
import java.util.Locale;

Console console = System.console();
if (console == null) {
    throw new IllegalStateException("Console không khả dụng");
}

BigDecimal total = new BigDecimal("1234567.89");

Locale vietnamese = Locale.forLanguageTag("vi-VN");
Locale french = Locale.FRANCE;

NumberFormat vnCurrency =
        NumberFormat.getCurrencyInstance(vietnamese);
NumberFormat frCurrency =
        NumberFormat.getCurrencyInstance(french);

console.printf(vietnamese, "Tổng tiền: %s%n",
        vnCurrency.format(total));
console.printf(french, "Total : %s%n",
        frCurrency.format(total));
~~~

Locale giúp chọn quy ước tiền tệ mặc định theo vùng miền, nhưng **không phải là nguồn xác định currency của nghiệp vụ**. Nếu giao dịch có currency code cụ thể như VND, EUR hoặc USD, hãy dùng currency code từ domain/đầu vào nghiệp vụ và cấu hình `NumberFormat`/`Currency` tương ứng. Đừng suy ra đồng tiền giao dịch chỉ từ ngôn ngữ của người dùng.

## 4. readLine(Locale, ...) chỉ định dạng prompt, không parse input

`readLine(Locale, format, args)` thực hiện hai bước:

1. Định dạng và hiển thị prompt bằng Locale đã chọn.
2. Đọc một dòng từ console, bỏ ký tự kết thúc dòng và trả về chuỗi.

Ví dụ:

~~~java
String raw = console.readLine(
        Locale.FRANCE,
        "Saisissez un montant (exemple %1$,.2f): ",
        1234.5
);

if (raw == null) {
    // Người dùng đã kết thúc luồng nhập.
    return;
}

if (raw.isBlank()) {
    console.printf(Locale.FRANCE, "Aucune valeur saisie.%n");
}
~~~

Trong ví dụ, Locale France chỉ tác động tới số mẫu trong prompt. Biến `raw` vẫn là nội dung người dùng gõ; Console không tự parse nó thành `double` hay `BigDecimal`.

Nếu muốn đọc số theo Locale, có thể dùng `NumberFormat`:

~~~java
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.Locale;

static Number parseLocalizedNumber(String text, Locale locale) {
    NumberFormat format = NumberFormat.getNumberInstance(locale);
    ParsePosition position = new ParsePosition(0);

    Number value = format.parse(text, position);

    if (value == null || position.getIndex() != text.length()) {
        throw new IllegalArgumentException("Giá trị số không hợp lệ");
    }

    return value;
}
~~~

Đây là bước riêng sau khi đọc. Nếu dữ liệu cần độ chính xác tiền tệ, nên cân nhắc `DecimalFormat`/`BigDecimal` và kiểm soát scale, rounding mode theo yêu cầu nghiệp vụ; không dùng `double` làm biểu diễn tiền tệ chính xác.

### Xử lý EOF và lỗi format

`readLine(...)` trả về `null` khi gặp end-of-stream, ví dụ người dùng nhấn Ctrl+D trên Unix hoặc Ctrl+Z trên Windows. Một dòng rỗng là chuỗi `""`, khác với EOF. Method có thể ném `IOError` nếu xảy ra lỗi I/O.

Nếu format string sai cú pháp, không tương thích kiểu đối số hoặc thiếu đối số, các method định dạng có thể ném `IllegalFormatException`. Ví dụ `%d` với một chuỗi sẽ không hợp lệ. Vì vậy, format string nên là hằng số hoặc được kiểm soát trong mã, tránh nhận format string tùy ý từ input không tin cậy.

## 5. readPassword(Locale, ...) và xử lý dữ liệu nhạy cảm

`readPassword(Locale, format, args)` hiển thị prompt đã định dạng bằng Locale được chọn, sau đó đọc mật khẩu hoặc passphrase với echo bị tắt. Giá trị trả về là `char[]`, không phải `String`.

Ví dụ:

~~~java
import java.io.Console;
import java.util.Arrays;
import java.util.Locale;

static boolean authenticate(String user, char[] password) {
    // Chuyển tiếp tới thành phần xác thực nhận char[].
    return credentialService.verify(user, password);
}

static void login() {
    Console console = System.console();

    if (console == null) {
        throw new IllegalStateException(
                "Cần terminal tương tác để nhập mật khẩu");
    }

    String username = console.readLine(
            Locale.forLanguageTag("vi-VN"),
            "Tên đăng nhập: "
    );

    if (username == null) {
        return;
    }

    char[] password = console.readPassword(
            Locale.forLanguageTag("vi-VN"),
            "Mật khẩu cho %s: ",
            username
    );

    if (password == null) {
        return;
    }

    try {
        if (authenticate(username, password)) {
            console.printf(Locale.forLanguageTag("vi-VN"),
                    "Đăng nhập thành công.%n");
        } else {
            console.printf(Locale.forLanguageTag("vi-VN"),
                    "Thông tin xác thực không hợp lệ.%n");
        }
    } finally {
        Arrays.fill(password, '\0');
    }
}
~~~

Các nguyên tắc quan trọng:

- Dùng `readPassword`, không dùng `readLine` hoặc `Scanner` để đọc bí mật cần ẩn khỏi màn hình terminal.
- Xử lý kết quả `null` nếu EOF xảy ra.
- Giữ dữ liệu dưới dạng `char[]` càng lâu càng ít; tránh tạo `String` từ mật khẩu vì String bất biến và không thể xóa nội dung một cách chủ động.
- Sau khi xác thực xong, xóa mảng ký tự trong `finally` bằng `Arrays.fill`.
- Locale chỉ định dạng prompt; nó không chuyển đổi, chuẩn hóa hay thay đổi mật khẩu mà người dùng gõ.
- Nếu `System.console()` là `null`, không thể gọi `readPassword` qua Console. Không thay bằng cách đọc password có echo; hãy dùng một cơ chế nhận secret phù hợp với môi trường triển khai.

Xóa `char[]` giúp giảm thời gian dữ liệu nhạy cảm tồn tại trong vùng nhớ do ứng dụng quản lý. Nó không đảm bảo mọi bản sao tạm trong runtime, thư viện hoặc thành phần xác thực đều đã được xóa.

## 6. Locale và terminal encoding là hai vấn đề riêng

Một chương trình có thể định dạng đúng theo `Locale.forLanguageTag("vi-VN")` nhưng vẫn hiển thị tiếng Việt sai nếu terminal dùng charset hoặc font không phù hợp.

JDK 27 quy định Console sử dụng charset được chỉ định bởi:

- `stdin.encoding` cho thao tác đọc.
- `stdout.encoding` cho thao tác ghi.

Method `Console.charset()` trả về charset dùng cho **ghi output** của Console. Charset này có thể khác `Charset.defaultCharset()`. Vì vậy, khi điều tra lỗi ký tự tiếng Việt, không nên chỉ nhìn `Charset.defaultCharset()`.

~~~java
import java.io.Console;
import java.nio.charset.Charset;
import java.util.Locale;

Console console = System.console();

if (console != null) {
    Charset consoleOutputCharset = console.charset();

    System.out.println("Console output charset: "
            + consoleOutputCharset.name());

    console.printf(Locale.forLanguageTag("vi-VN"),
            "Kiểm tra tiếng Việt: xin chào!%n");
}
~~~

Có ba câu hỏi cần kiểm tra riêng:

| Lớp | Điều khiển điều gì? | Ví dụ lỗi |
|---|---|---|
| Locale | Dấu phân nhóm, dấu thập phân, tên tháng/thứ, ký hiệu tiền tệ | Số hiển thị dấu thập phân không đúng vùng |
| Charset | Chuyển ký tự thành byte khi ghi và byte thành ký tự khi đọc | Tiếng Việt thành ký tự mojibake |
| Terminal/font | Hiển thị glyph và cách terminal xử lý ký tự | Ký tự Unicode thành ô vuông hoặc bị thay thế |

`Locale` không thay đổi `stdin.encoding` hay `stdout.encoding`. Ngược lại, đổi charset không làm số `1,234.56` trở thành cách viết theo Locale France. Muốn hiển thị đúng tiếng Việt, cần cả nội dung, encoding và terminal/font tương thích.

### Console có thể không tồn tại

`System.console()` có thể trả về `null` nếu standard input hoặc standard output bị redirect, hoặc JVM được chạy từ background job scheduler. Một số cách chạy trong IDE, build tool, service hoặc pipeline cũng không cung cấp console tương tác.

Luôn kiểm tra trước khi gọi:

~~~java
Console console = System.console();

if (console == null) {
    // Không có Console API để tương tác trực tiếp.
    throw new IllegalStateException(
            "Ứng dụng cần được chạy trong terminal tương tác");
}
~~~

Nếu ứng dụng cần hỗ trợ cả terminal và chế độ batch, hãy thiết kế hai luồng nhập/xuất riêng. Chế độ batch nên nhận dữ liệu qua file, stdin hoặc cấu hình đã được bảo vệ phù hợp; không giả định `Console` luôn tồn tại.

## 7. Đồng bộ và blocking khi dùng Console

Các thao tác đọc/ghi Console được đồng bộ để hoàn tất nguyên tử theo từng thao tác. Vì vậy, `readLine`, `readPassword`, `format`, `printf` và các thao tác trên `reader()`/`writer()` có thể block khi nhiều thread cùng sử dụng.

Với CLI tương tác, nên để một thread điều phối prompt và output. Không gọi `readLine` hoặc `readPassword` từ nhiều worker thread đồng thời, vì thứ tự prompt và dữ liệu nhập có thể khó hiểu đối với người dùng.

`readLine` và `readPassword` là thao tác chờ input; không đưa chúng vào đường xử lý request server hoặc luồng cần phản hồi không blocking. Console dành cho tương tác trực tiếp với người vận hành.

## 8. So sánh overload có Locale và không có Locale

| Method | Không có Locale | Có Locale |
|---|---|---|
| `format` | Dùng default format locale | Dùng Locale truyền vào |
| `printf` | Dùng default format locale | Dùng Locale truyền vào |
| `readLine` có prompt | Định dạng prompt bằng default format locale | Định dạng prompt bằng Locale truyền vào |
| `readPassword` có prompt | Định dạng prompt bằng default format locale | Định dạng prompt bằng Locale truyền vào |

Các method không có prompt như `readLine()` và `readPassword()` không nhận Locale vì chúng chỉ đọc dữ liệu, không thực hiện định dạng chuỗi. Locale không có vai trò trong việc giải mã ký tự nhập vào; charset của console đảm nhiệm phần đó.

## 9. Chọn Locale theo mục tiêu

| Mục tiêu | Locale gợi ý | Lưu ý |
|---|---|---|
| CLI hiển thị cho người dùng Việt Nam | `Locale.forLanguageTag("vi-VN")` | Kiểm tra terminal hỗ trợ Unicode |
| Báo cáo theo quy ước Mỹ | `Locale.US` | Dấu thập phân và nhóm số theo quy ước Mỹ |
| Báo cáo theo quy ước Pháp | `Locale.FRANCE` | Dấu thập phân và nhóm số theo quy ước Pháp |
| Chuỗi trung lập ngôn ngữ | `Locale.ROOT` | Hữu ích cho nội dung trung lập; không thay thế wire format |
| Format theo cấu hình môi trường người dùng | Overload không có Locale hoặc `Locale.getDefault(Locale.Category.FORMAT)` | Kết quả phụ thuộc cấu hình tiến trình |

Đối với log máy, file CSV trao đổi, JSON, protocol hoặc dữ liệu lưu trữ, hãy dùng định dạng được đặc tả rõ ràng và không phụ thuộc Locale của terminal. Locale tường minh ở Console phù hợp với phần trình bày tương tác; nó không nên trở thành định dạng dữ liệu nội bộ.

## 10. Lỗi thường gặp

- **Cho rằng Locale tự đổi encoding:** Locale chỉ điều khiển quy tắc định dạng; Console dùng `stdin.encoding`/`stdout.encoding`.
- **Cho rằng `readLine(Locale, ...)` parse số theo Locale:** method chỉ định dạng prompt rồi trả về String.
- **Dùng default locale cho output cần tái lập:** cùng chương trình có thể cho kết quả khác giữa máy; truyền Locale rõ ràng.
- **Dùng `%f` để in tiền tệ:** `%f` không tự thêm currency symbol; dùng `NumberFormat.getCurrencyInstance(locale)` khi cần biểu diễn tiền tệ.
- **Suy ra currency nghiệp vụ từ Locale:** Locale là lựa chọn trình bày, không phải currency code của giao dịch.
- **Nhầm dòng rỗng với EOF:** `""` là người dùng nhập dòng rỗng; `null` biểu thị end-of-stream.
- **Đọc mật khẩu bằng `readLine`:** ký tự có thể bị echo; dùng `readPassword`.
- **Chuyển password sang String:** String không thể xóa nội dung chủ động; giữ `char[]` và xóa sau khi dùng.
- **Không kiểm tra `System.console()`:** chương trình có thể chạy trong môi trường không có Console và nhận `null`.
- **Dùng nhiều thread cùng hiển thị prompt:** thao tác Console được đồng bộ và có thể block; tổ chức tương tác qua một thread.
- **Nhầm Locale với format string:** Locale chọn quy ước vùng miền; format specifier quyết định kiểu conversion và vị trí đối số.
- **Dùng chuỗi đã định dạng làm dữ liệu máy:** dấu phân nhóm, dấu thập phân và tên tháng có thể thay đổi theo Locale/JDK.

## 11. Checklist triển khai

- [ ] Dùng JDK 23 trở lên nếu cần bốn overload Locale mới.
- [ ] Chọn Locale tường minh cho output và prompt cần kết quả ổn định.
- [ ] Phân biệt `Locale.US`, `Locale.FRANCE`, `Locale.ROOT` và default format locale.
- [ ] Dùng `printf(Locale, ...)` hoặc `format(Locale, ...)` cho output.
- [ ] Dùng `readLine(Locale, ...)` để định dạng prompt, rồi parse input bằng API phù hợp.
- [ ] Dùng `readPassword(Locale, ...)` cho bí mật; giữ `char[]` và xóa sau xử lý.
- [ ] Xử lý `System.console() == null`, EOF và `IOError`.
- [ ] Kiểm tra `stdin.encoding`, `stdout.encoding` và `Console.charset()` khi có lỗi Unicode.
- [ ] Không nhầm encoding với quy tắc định dạng số/ngày/tiền tệ.
- [ ] Không dùng kết quả Console đã định dạng làm wire format hoặc dữ liệu lưu trữ.
- [ ] Tổ chức thao tác Console qua một thread điều phối để tránh prompt cạnh tranh.

## Tài liệu tham khảo

- [Console — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/io/Console.html)
- [Formatter — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Formatter.html)
- [Locale — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/util/Locale.html)
- [NumberFormat — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/text/NumberFormat.html)
- [System — Java SE 27 API (stdin.encoding, stdout.encoding)](https://docs.oracle.com/en/java/javase/27/docs/api/java.base/java/lang/System.html)
- [JDK 23 Release Notes — Console Methods With Explicit Locale](https://www.oracle.com/java/technologies/javase/23all-relnotes.html)
- [JEP 400 — UTF-8 by Default](https://openjdk.org/jeps/400)

