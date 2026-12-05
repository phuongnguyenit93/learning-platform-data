# Cấu trúc chuỗi định dạng và chỉ định chuyển đổi

## 1. Formatter và printf dùng để làm gì?

`Formatter` cung cấp cách tạo chuỗi có cấu trúc từ dữ liệu bằng các chỉ định chuyển đổi. Thay vì nối chuỗi thủ công, ta viết một format string mô tả vị trí, kiểu dữ liệu, độ rộng, độ chính xác và cách hiển thị của từng đối số.

Java 5 đưa `java.util.Formatter` vào thư viện chuẩn. Các API quen thuộc như:

- `System.out.printf(...)` và `PrintStream.printf(...)` để định dạng rồi ghi ra output.
- `String.format(...)` để tạo một chuỗi đã định dạng.
- `Formatter.format(...)` để ghi kết quả vào một đích như `StringBuilder`, stream hoặc đối tượng `Appendable`.

Cả ba cùng dựa trên cú pháp định dạng của `Formatter`. Hiểu một format specifier giúp đọc và viết được cả câu lệnh printf lẫn lời gọi String.format.

Ví dụ:

~~~java
String name = "An";
int score = 95;

System.out.printf("Hoc vien: %s, diem: %d%n", name, score);

String message = String.format(
    "Hoc vien: %s, diem: %d",
    name,
    score
);
~~~

Format string làm cho cấu trúc đầu ra dễ đọc và nhất quán. Nó đặc biệt hữu ích khi tạo báo cáo, thông báo CLI, log có cấu trúc đơn giản, hiển thị số liệu và định dạng văn bản cho người dùng.

Bài thuộc chương **Formatter và printf** của module **JAVA_VERSION_JAVA5**. Trọng tâm là cấu trúc conversion specifier, các nhóm conversion, argument indexing, flags, width, precision, locale, lỗi định dạng và cách chọn API phù hợp trong Java hiện đại.

## 2. Cấu trúc tổng quát của một conversion specifier

Một chỉ định định dạng có cấu trúc:

~~~text
%[argument_index$][flags][width][.precision]conversion
~~~

Các phần:

| Thành phần | Ý nghĩa | Ví dụ |
|---|---|---|
| `%` | Bắt đầu một chỉ định định dạng | `%d` |
| `argument_index$` | Chọn đối số theo vị trí, bắt đầu từ 1 | `%2$s` |
| `flags` | Điều khiển cách hiển thị | `%-10s`, `%+d` |
| `width` | Độ rộng tối thiểu của trường kết quả | `%8d` |
| `.precision` | Độ chính xác hoặc số ký tự tối đa tùy conversion | `%.2f`, `%.5s` |
| `conversion` | Kiểu chuyển đổi cần thực hiện | `s`, `d`, `f` |

Không phải conversion nào cũng hỗ trợ mọi flag, width hoặc precision. Nếu dùng tổ hợp không hợp lệ, `Formatter` ném một exception thuộc nhóm `IllegalFormatException`.

Ví dụ:

~~~java
String product = "Keyboard";
double price = 1250.5;

String line = String.format(
    "%-12s | %10.2f",
    product,
    price
);
~~~

Trong ví dụ:

- `%-12s`: hiển thị chuỗi trong trường rộng tối thiểu 12 ký tự, căn trái.
- `%10.2f`: hiển thị số thực trong trường rộng tối thiểu 10 ký tự, có 2 chữ số sau dấu thập phân.
- `|` là ký tự bình thường, không phải conversion specifier.

Width là độ rộng tối thiểu. Nếu nội dung dài hơn width, `Formatter` không tự cắt nội dung. Precision có ý nghĩa khác nhau theo conversion: với `%s` nó giới hạn số ký tự, còn với `%f` nó quy định số chữ số sau dấu thập phân.

## 3. Đối số tuần tự, argument index và dùng lại đối số

Mặc định, các conversion specifier lần lượt tiêu thụ đối số theo thứ tự xuất hiện:

~~~java
String result = String.format(
    "%s scored %d points",
    "An",
    95
);
~~~

Có thể chọn đối số tường minh bằng chỉ số bắt đầu từ 1:

~~~java
String result = String.format(
    "%2$d points - %1$s",
    "An",
    95
);
~~~

Kết quả vẫn dùng tên ở đối số thứ nhất và điểm ở đối số thứ hai, dù thứ tự xuất hiện trong format string đã đảo lại.

Có thể dùng flag `<` để dùng lại đối số được tham chiếu gần nhất:

~~~java
String result = String.format(
    "%1$s: %2$d; again %<d",
    "An",
    95
);
~~~

`%<d` dùng lại đối số số nguyên gần nhất, tức `95`, thay vì tiêu thụ một đối số mới.

Một format string có thể trộn đối số tuần tự và chỉ số tường minh, nhưng việc trộn thường làm khó đọc và dễ gây lỗi khi chỉnh sửa. Với thông báo dài hoặc cần đảo thứ tự theo ngôn ngữ, ưu tiên chỉ số tường minh cho các placeholder.

Quy tắc cần nhớ:

- Chỉ số đối số bắt đầu từ `1`, không phải `0`.
- `<` dùng lại đối số gần nhất đã tham chiếu.
- `<` không kết hợp với `argument_index$` trong cùng một specifier.
- Specifier `%%` và `%n` không tiêu thụ đối số.

## 4. Width: độ rộng tối thiểu của trường

Width quy định số ký tự tối thiểu dành cho kết quả. Nếu kết quả ngắn hơn width, `Formatter` đệm khoảng trắng hoặc ký tự zero theo flag. Nếu kết quả dài hơn width, kết quả vẫn được giữ nguyên.

~~~java
System.out.printf("|%8s|%n", "Java");
System.out.printf("|%-8s|%n", "Java");
System.out.printf("|%5d|%n", 42);
~~~

Kết quả minh họa:

~~~text
|    Java|
|Java    |
|   42|
~~~

- `%8s`: căn phải mặc định.
- `%-8s`: căn trái.
- `%5d`: số nguyên căn phải trong trường rộng tối thiểu 5.

Width hữu ích để tạo cột trong báo cáo văn bản. Nó không phải cơ chế căn chỉnh theo pixel và cũng không bảo đảm bảng sẽ thẳng hàng khi dữ liệu có ký tự Unicode có độ rộng hiển thị khác nhau hoặc khi font terminal có quy tắc hiển thị khác nhau.

## 5. Precision: ý nghĩa phụ thuộc conversion

Precision luôn bắt đầu bằng dấu chấm và theo sau là một số nguyên không âm. Cách diễn giải phụ thuộc loại conversion.

Với chuỗi `%s`, precision giới hạn số ký tự tối đa:

~~~java
System.out.printf("%.5s%n", "Concurrent");
~~~

Kết quả là `Concu`.

Với số thực `%f`, precision quy định số chữ số sau dấu thập phân:

~~~java
System.out.printf("%.2f%n", 12.3456);
~~~

Kết quả thường hiển thị `12.35` theo quy tắc làm tròn của định dạng số.

Với `%e`, precision quy định số chữ số sau dấu thập phân trong dạng khoa học. Với `%g`, precision quy định số chữ số có nghĩa.

Không áp dụng precision một cách máy móc:

- `%d`, `%o` và `%x` không hỗ trợ precision.
- `%c` không hỗ trợ precision.
- `%s` dùng precision như giới hạn ký tự.
- `%f`, `%e`, `%g` dùng precision theo quy tắc số thực.

Khi precision không hợp lệ với conversion, `Formatter` ném `IllegalFormatPrecisionException`.

## 6. Các flag thường dùng

Flag xuất hiện sau argument index và trước width.

| Flag | Ý nghĩa phổ biến | Ví dụ |
|---|---|---|
| `-` | Căn trái trong width | `%-10s` |
| `+` | Luôn hiển thị dấu cho số có dấu | `%+d` |
| khoảng trắng | Thêm dấu cách trước số dương | `% d` |
| `0` | Đệm số 0 ở bên trái | `%08d` |
| `,` | Dùng dấu phân nhóm hàng nghìn theo locale | `%,d` |
| `(` | Đặt số âm trong ngoặc | `%(d` |
| `#` | Dạng thay thế cho một số conversion | `%#x`, `%#o` |
| `<` | Dùng lại đối số trước đó | `%<s` |

Ví dụ:

~~~java
System.out.printf("%+d%n", 42);
System.out.printf("%08d%n", 42);
System.out.printf("%,d%n", 1234567);
System.out.printf("%(d%n", -42);
System.out.printf("%#x%n", 255);
~~~

Một số flag loại trừ nhau hoặc chỉ hợp lệ với một nhóm conversion:

- `+` và khoảng trắng không dùng đồng thời.
- `-` và `0` không dùng đồng thời.
- `,` chỉ áp dụng cho một số conversion số.
- `#` chỉ hợp lệ với những conversion hỗ trợ dạng thay thế.
- `<` là flag tham chiếu đối số, không phải flag trình bày.

Không cố ghi nhớ một tổ hợp flag duy nhất cho mọi conversion. Hãy kiểm tra conversion cụ thể và để test nhỏ xác nhận format string trước khi đưa vào thông báo quan trọng.

## 7. Conversion cho chuỗi, boolean và hash code

Các conversion tổng quát:

| Conversion | Ý nghĩa |
|---|---|
| `%s` / `%S` | Chuyển đối số thành chuỗi; `%S` viết hoa theo locale |
| `%b` / `%B` | Hiển thị giá trị boolean |
| `%h` / `%H` | Hiển thị hash code dạng thập lục phân |

Ví dụ:

~~~java
String user = "An";
Boolean active = Boolean.TRUE;

System.out.printf("user=%s, active=%b%n", user, active);
System.out.printf("USER=%S%n", user);
System.out.printf("hash=%h%n", user);
~~~

Với `%s`:

- Nếu đối số triển khai `Formattable`, `Formatter` gọi giao thức định dạng của đối tượng đó.
- Nếu không, đối số được chuyển qua `toString()`.
- Nếu đối số là `null`, kết quả là chuỗi `null`.

Với `%b`:

- Đối số `null` cho kết quả `false`.
- Nếu đối số là `Boolean`, kết quả là giá trị boolean đó.
- Với đối số không null thuộc kiểu khác, kết quả là `true`.

Với `%h`, đối số null tạo ra chuỗi `null`; đối số khác null dùng hash code của object và biểu diễn dạng hexadecimal. Hash code không phải mã định danh duy nhất, không dùng nó thay ID nghiệp vụ.

Không đưa object nhạy cảm vào `%s` một cách tùy tiện. `toString()` có thể chứa token, thông tin cá nhân hoặc dữ liệu nội bộ. Hãy định nghĩa biểu diễn an toàn cho log và thông báo.

## 8. Conversion cho ký tự

`%c` chuyển một giá trị ký tự thành ký tự Unicode; `%C` dùng dạng viết hoa theo locale khi phù hợp.

~~~java
System.out.printf("%c%n", 'J');
System.out.printf("%c%n", 65);
~~~

Các kiểu số nguyên được hỗ trợ phải biểu diễn một code point hợp lệ. Nếu giá trị số không phải Unicode code point hợp lệ, `Formatter` có thể ném `IllegalFormatCodePointException`.

Width có thể dùng để căn cột ký tự:

~~~java
System.out.printf("|%4c|%n", 'A');
~~~

Không dùng precision với `%c`. Nếu muốn cắt một chuỗi về số ký tự nhất định, dùng `%s` với precision hoặc xử lý chuỗi rõ ràng trước khi format.

## 9. Conversion cho số nguyên

Ba conversion số nguyên thường dùng:

| Conversion | Cách hiển thị |
|---|---|
| `%d` | Thập phân |
| `%o` | Bát phân |
| `%x` / `%X` | Thập lục phân |

Ví dụ:

~~~java
int value = 255;

System.out.printf("decimal=%d%n", value);
System.out.printf("octal=%o%n", value);
System.out.printf("hex=%x%n", value);
System.out.printf("HEX=%X%n", value);
System.out.printf("prefixed=%#x%n", value);
~~~

`%d` phù hợp cho số đếm và giá trị nguyên thông thường. `%x` hữu ích khi hiển thị bit mask, mã màu hoặc giá trị kỹ thuật; `%o` thường dùng khi cần biểu diễn bát phân.

Các conversion này nhận những kiểu số nguyên được hỗ trợ như `Byte`, `Short`, `Integer`, `Long`, `BigInteger` và các kiểu nguyên thủy tương ứng. Truyền `String` hoặc một kiểu không tương thích sẽ gây `IllegalFormatConversionException`.

Atomicity của một giá trị số không liên quan đến cách Formatter chuyển đổi nó. Nếu số được đọc từ một biến dùng chung, việc đồng bộ và lấy snapshot phải được giải quyết trước khi format.

## 10. Conversion cho số thực

Các conversion phổ biến:

| Conversion | Cách hiển thị |
|---|---|
| `%f` | Dạng thập phân |
| `%e` / `%E` | Dạng khoa học |
| `%g` / `%G` | Dạng ngắn gọn theo số chữ số có nghĩa |
| `%a` / `%A` | Dạng hexadecimal floating-point |

Ví dụ:

~~~java
double ratio = 0.125;

System.out.printf("%f%n", ratio);
System.out.printf("%.3f%n", ratio);
System.out.printf("%e%n", ratio);
System.out.printf("%.4g%n", ratio);
System.out.printf("%a%n", ratio);
~~~

`%f` mặc định hiển thị 6 chữ số sau dấu thập phân nếu không chỉ định precision. `%e` cũng có precision mặc định theo quy tắc của Formatter. `%g` chọn dạng thập phân hoặc khoa học dựa trên giá trị và precision.

Với dữ liệu tài chính, không nên dùng `double` chỉ vì `%f` dễ định dạng. Hãy dùng `BigDecimal` khi cần quy tắc số thập phân chính xác, rồi định dạng bằng conversion phù hợp:

~~~java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("1234.50");
System.out.printf("%.2f%n", amount);
~~~

Không dùng chuỗi đã format để thực hiện phép tính tiếp theo. Formatter tạo biểu diễn văn bản, không thay thế kiểu số và quy tắc làm tròn của nghiệp vụ.

## 11. Ký tự phần trăm và xuống dòng

Hai specifier không tiêu thụ đối số:

- `%%` in ra một ký tự `%`.
- `%n` in ra ký tự xuống dòng phù hợp với nền tảng.

~~~java
System.out.printf("Hoan tat: %.1f%%%n", 99.5);
~~~

Kết quả:

~~~text
Hoan tat: 99.5%
~~~

Dùng `%n` khi tạo output văn bản cần theo quy ước xuống dòng của nền tảng. Nếu định dạng một giao thức yêu cầu chính xác `\n` hoặc `\r\n`, hãy tạo đúng chuỗi theo đặc tả giao thức thay vì phụ thuộc `%n`.

Không viết `%` đơn lẻ trong format string nếu muốn in ký tự phần trăm; nó mở đầu một specifier và có thể gây `UnknownFormatConversionException` hoặc lỗi định dạng khác.

## 12. Date/time conversion với tiền tố t hoặc T

Formatter có nhóm conversion ngày giờ dùng tiền tố `%t` hoặc `%T`, theo sau là một hậu tố chỉ thành phần cần hiển thị.

Một số hậu tố phổ biến:

| Specifier | Ý nghĩa |
|---|---|
| `%tH` | Giờ 24 giờ, có số 0 ở đầu |
| `%tM` | Phút |
| `%tS` | Giây |
| `%tL` | Mili giây |
| `%tY` | Năm bốn chữ số |
| `%ty` | Năm hai chữ số |
| `%tm` | Tháng dạng số |
| `%td` | Ngày trong tháng, có số 0 ở đầu |
| `%te` | Ngày trong tháng, không bắt buộc số 0 ở đầu |
| `%tB` | Tên tháng đầy đủ |
| `%tb` | Tên tháng viết tắt |
| `%tA` | Tên thứ đầy đủ |
| `%ta` | Tên thứ viết tắt |
| `%tF` | Dạng ngày năm-tháng-ngày |
| `%tT` | Dạng giờ-phút-giây |

Nhóm `%t`/`%T` sử dụng dữ liệu ngày giờ mà Formatter hỗ trợ. Với code cũ, có thể gặp `Date`, `Calendar` hoặc timestamp dạng `long`. Khi xây dựng ứng dụng mới trên Java 8+, ưu tiên `java.time` và `DateTimeFormatter` cho mô hình ngày giờ hiện đại; đừng chọn `Date`/`Calendar` chỉ để tận dụng cú pháp `%t`.

`%T` viết hoa conversion theo quy tắc của locale cho những hậu tố hỗ trợ dạng viết hoa. Locale ảnh hưởng đến tên tháng, tên thứ và một số thành phần hiển thị.

## 13. Locale ảnh hưởng đến kết quả định dạng

Cùng một số có thể được hiển thị khác nhau theo locale:

- Dấu thập phân có thể là dấu chấm hoặc dấu phẩy.
- Dấu phân nhóm hàng nghìn có thể khác nhau.
- Tên tháng, thứ và AM/PM có thể được bản địa hóa.
- Một số conversion viết hoa phụ thuộc locale.

Ví dụ:

~~~java
import java.util.Locale;

double amount = 12345.67;

String us = String.format(
    Locale.US,
    "%,.2f",
    amount
);

String germany = String.format(
    Locale.GERMANY,
    "%,.2f",
    amount
);

System.out.println(us);
System.out.println(germany);
~~~

Kết quả minh họa:

~~~text
12,345.67
12.345,67
~~~

Nếu format string không truyền locale rõ ràng, Formatter sử dụng locale mặc định của môi trường. Điều này phù hợp cho giao diện hướng người dùng nếu ứng dụng quản lý locale đúng, nhưng có thể làm output thay đổi giữa máy phát triển, máy chủ và môi trường triển khai.

Với log, file trao đổi hoặc dữ liệu máy cần một quy ước cố định, hãy chỉ định locale tường minh. Với số thập phân cần dấu chấm, `Locale.US` là lựa chọn dễ hiểu; với giao thức máy, tốt hơn nữa là tuân theo format chuyên biệt của giao thức thay vì dùng chuỗi hiển thị cho người dùng.

## 14. Chọn giữa printf, String.format và Formatter

| API | Khi nên dùng | Kết quả |
|---|---|---|
| `System.out.printf` | In trực tiếp ra console | Ghi ra standard output |
| `PrintStream.printf` | Ghi định dạng vào một PrintStream | Trả về PrintStream |
| `PrintWriter.printf` | Ghi định dạng vào PrintWriter | Trả về PrintWriter |
| `String.format` | Tạo một chuỗi định dạng trong một lời gọi | Trả về String |
| `Formatter` | Ghi nhiều lần vào một đích hoặc cần quản lý locale/Appendable | Đối tượng Formatter |

Ví dụ `String.format`:

~~~java
String label = String.format(
    "Order %05d",
    42
);
~~~

Ví dụ dùng Formatter với StringBuilder:

~~~java
import java.util.Formatter;
import java.util.Locale;

StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.US);

try {
    formatter.format("%-12s %8.2f%n", "Coffee", 2.5);
    formatter.format("%-12s %8.2f%n", "Tea", 1.75);

    String report = output.toString();
    System.out.print(report);
} finally {
    formatter.close();
}
~~~

`Formatter` ghi vào đối tượng đích đã cung cấp. Khi đóng Formatter, nó cũng có thể đóng đích nếu đích đó là một `Closeable`; vì vậy cần hiểu quyền sở hữu tài nguyên trước khi gọi `close()`. Với `StringBuilder`, không có tài nguyên I/O cần giải phóng. Với stream hoặc writer do caller sở hữu, hãy tránh đóng nhầm tài nguyên mà caller còn cần dùng.

`Formatter` là đối tượng có trạng thái và không nên chia sẻ cho nhiều luồng cùng ghi nếu không có đồng bộ bên ngoài. Thông thường, dùng formatter cục bộ cho một thao tác hoặc đồng bộ rõ ràng khi thật sự cần chia sẻ.

## 15. Những lỗi format thường gặp

`Formatter` báo lỗi bằng các exception thuộc nhóm `IllegalFormatException`. Một số lỗi phổ biến:

| Exception | Nguyên nhân thường gặp |
|---|---|
| `UnknownFormatConversionException` | Conversion không được nhận diện |
| `MissingFormatArgumentException` | Format string cần thêm đối số |
| `IllegalFormatConversionException` | Kiểu đối số không tương thích conversion |
| `DuplicateFormatFlagsException` | Một flag xuất hiện lặp |
| `IllegalFormatFlagsException` | Tổ hợp flag không hợp lệ |
| `MissingFormatWidthException` | Flag yêu cầu width nhưng không có |
| `IllegalFormatPrecisionException` | Precision không hợp lệ |
| `FormatFlagsConversionMismatchException` | Flag không dùng được với conversion |
| `IllegalFormatCodePointException` | Giá trị không phải Unicode code point hợp lệ |

Ví dụ sai kiểu:

~~~java
String result = String.format("age=%d", "twenty");
~~~

`%d` cần đối số số nguyên; truyền chuỗi sẽ gây `IllegalFormatConversionException`.

Ví dụ thiếu đối số:

~~~java
String result = String.format("name=%s, age=%d", "An");
~~~

Format string có hai specifier tiêu thụ đối số nhưng chỉ truyền một đối số, nên phát sinh `MissingFormatArgumentException`.

Lỗi format thường xuất hiện khi chạy, không phải lúc biên dịch. Với format string cố định, hãy có test cho các đường định dạng quan trọng. Khi format string đến từ cấu hình hoặc người dùng, cần kiểm tra và xử lý lỗi đầu vào.

## 16. Quy tắc an toàn khi định dạng log và dữ liệu

Formatter chỉ chuyển dữ liệu thành văn bản; nó không tự bảo đảm nội dung phù hợp để ghi log, hiển thị HTML hoặc đưa vào giao thức.

Một số nguyên tắc:

- Không đưa password, access token, secret hoặc dữ liệu cá nhân vào `%s`.
- Không giả định `toString()` của object là an toàn cho log.
- Không dùng chuỗi đã format làm dữ liệu máy nếu locale hoặc rounding có thể thay đổi.
- Không ghép nội dung không tin cậy vào format string.
- Khi format string là hằng số, truyền dữ liệu không tin cậy ở vị trí argument.
- Nếu output được đưa vào HTML, SQL, shell hoặc URL, vẫn phải dùng cơ chế escaping/parameterization chuyên biệt cho đích đó.

Ví dụ an toàn hơn khi dữ liệu có thể chứa ký tự `%`:

~~~java
String userInput = "100% ready";

String message = String.format(
    "User status: %s",
    userInput
);
~~~

Chuỗi `%` trong đối số được xem là dữ liệu bình thường. Ngược lại, nếu lấy trực tiếp user input làm format string, các dấu `%` có thể bị diễn giải như specifier và gây lỗi hoặc làm thay đổi đầu ra.

## 17. Ví dụ thực hành: bảng báo cáo đơn hàng

Ví dụ kết hợp width, precision, grouping và locale:

~~~java
import java.util.Locale;

public class OrderReport {

    public static void main(String[] args) {
        String[] products = {
            "Coffee",
            "Tea",
            "Notebook"
        };

        double[] prices = {
            2.5,
            1.75,
            12.0
        };

        System.out.printf(
            Locale.US,
            "%-12s | %10s%n",
            "Product",
            "Price"
        );

        for (int i = 0; i < products.length; i++) {
            System.out.printf(
                Locale.US,
                "%-12s | %,10.2f%n",
                products[i],
                prices[i]
            );
        }
    }
}
~~~

Ví dụ chính cho thấy:

- `%-12s` căn trái tên sản phẩm trong cột rộng tối thiểu 12.
- `%,10.2f` dùng grouping theo locale, width 10 và hai chữ số thập phân.
- Locale được truyền tường minh để đầu ra không phụ thuộc cấu hình máy.
- `%n` tạo newline phù hợp nền tảng.

Format string nên được đặt gần lời gọi hoặc khai báo thành hằng số có tên rõ ràng. Tránh tạo một format string phức tạp rồi ghép nối nhiều đoạn khó kiểm tra.

## 18. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nhầm width với precision | Cắt chuỗi hoặc căn cột sai | Width là tối thiểu; precision tùy conversion |
| Dùng `%d` cho chuỗi số | `IllegalFormatConversionException` | Parse dữ liệu thành kiểu số hoặc dùng `%s` |
| Quên `%%` khi in phần trăm | Format string lỗi | Dùng `%%` |
| Dùng newline cố định trong output đa nền tảng | Khác quy ước xuống dòng | Dùng `%n` cho văn bản thông thường |
| Không chỉ định locale cho output máy | Kết quả khác giữa môi trường | Chọn locale tường minh hoặc serializer chuyên biệt |
| Dùng `%h` như ID duy nhất | Va chạm hash | Dùng ID nghiệp vụ hoặc UUID |
| Format object nhạy cảm bằng `%s` | Rò rỉ qua `toString()` | Chỉ format trường đã được phép hiển thị |
| Dùng `Formatter` chung cho nhiều thread | Output xen kẽ hoặc trạng thái dùng chung không an toàn | Dùng instance riêng hoặc đồng bộ |
| Dùng format string do người dùng kiểm soát | Specifier ngoài dự kiến hoặc lỗi runtime | Giữ format string cố định, truyền input làm argument |
| Dùng `%f` thay quy tắc tiền tệ | Làm tròn/biểu diễn không đúng nghiệp vụ | Chọn `BigDecimal` và quy tắc rounding rõ ràng |

## 19. Bài tập tự kiểm tra

### Bài 1 — Cấu trúc specifier

Trong `%2$-10.3s`, ý nghĩa của từng thành phần là gì?

**Đáp án:** `2$` chọn đối số thứ hai; `-` căn trái; `10` là width tối thiểu; `.3` giới hạn tối đa ba ký tự cho conversion `s`.

### Bài 2 — Width và precision

`%8.2f` khác `%8s` như thế nào?

**Đáp án:** `%8.2f` dành width tối thiểu 8 và hiển thị hai chữ số sau dấu thập phân; `%8s` dành width tối thiểu 8 cho chuỗi, không có precision nên không giới hạn số ký tự.

### Bài 3 — Argument indexing

`String.format("%2$d - %1$s", "An", 95)` tạo kết quả gì?

**Đáp án:** `95 - An`. Chỉ số đối số bắt đầu từ 1.

### Bài 4 — In dấu phần trăm

Specifier nào in ký tự `%` mà không tiêu thụ đối số?

**Đáp án:** `%%`.

### Bài 5 — Newline

Khi tạo báo cáo văn bản đa nền tảng, nên dùng specifier nào cho newline?

**Đáp án:** `%n`. Nếu giao thức yêu cầu byte newline cụ thể, hãy tạo đúng newline theo đặc tả giao thức.

### Bài 6 — Boolean conversion

`String.format("%b", "false")` cho kết quả boolean nào?

**Đáp án:** `true`, vì đối số là một object không null nhưng không phải `Boolean`. `%b` không parse chuỗi `"false"` thành boolean.

### Bài 7 — Locale

Vì sao cần truyền locale tường minh khi định dạng số cho file trao đổi?

**Đáp án:** Locale mặc định có thể thay đổi dấu thập phân và dấu phân nhóm. File trao đổi cần một quy ước cố định, hoặc nên dùng serializer theo định dạng giao thức.

### Bài 8 — Lỗi kiểu

Điều gì xảy ra khi truyền chuỗi vào `%d`?

**Đáp án:** `IllegalFormatConversionException` vì kiểu đối số không tương thích conversion số nguyên.

## 20. Ghi nhớ khi áp dụng trong Java hiện đại

**Một conversion specifier có dạng `%[argument_index$][flags][width][.precision]conversion`.** Argument index chọn đối số từ 1; flags điều khiển căn chỉnh và dấu; width là độ rộng tối thiểu; precision được diễn giải theo từng conversion. `%s`, `%b`, `%h`, `%c`, `%d`, `%o`, `%x`, `%f`, `%e`, `%g`, `%a`, nhóm `%t`, `%%` và `%n` phục vụ các kiểu hiển thị khác nhau.

Dùng `printf` để ghi trực tiếp, `String.format` để tạo chuỗi và `Formatter` khi cần ghi vào một đích hoặc định tuyến locale. Chỉ định locale rõ ràng cho output cần ổn định; giữ format string cố định và truyền dữ liệu không tin cậy qua argument. Kiểm tra kiểu đối số, precision và flag để tránh `IllegalFormatException`.

Formatter là công cụ trình bày. Với ngày giờ trong ứng dụng mới, ưu tiên `java.time` và `DateTimeFormatter`; với dữ liệu máy, dùng serializer theo giao thức; với log, chỉ ghi các trường đã được phép và an toàn. Cách dùng đó giữ cú pháp Formatter hữu ích trong Java hiện đại mà không biến chuỗi hiển thị thành định dạng dữ liệu nghiệp vụ.
