# Định dạng boolean, ký tự và chuỗi

## 1. Formatter và các API liên quan

Java có `java.util.Formatter` cùng các API:
- `Formatter.format()` ghi vào Appendable.
- `PrintStream.printf()` ghi ra stream.
- `String.format()` trả về String.
- `Formattable` cho phép kiểu dữ liệu tự định nghĩa cách trình bày bằng `%s`.

Các API Formatter và printf có từ Java 5 và vẫn được dùng trong Java hiện đại. Bài này tập trung vào boolean (`%b`), character (`%c`), string (`%s`), width, precision, flags, locale và lỗi định dạng.

## 2. Cấu trúc format specifier

~~~text
%[argument_index$][flags][width][.precision]conversion
~~~

Argument index bắt đầu từ 1. Width là độ rộng tối thiểu; precision của `%s` giới hạn số ký tự đầu ra. Flag `-` căn trái và cần width.

~~~java
String name = "An";
boolean active = true;
char grade = (char) 65;
System.out.printf("name=%-10s active=%5b grade=%2c%n",
        name, active, grade);
~~~

## 3. %b và %B: định dạng boolean

`%b` trả `false` nếu đối số null; nếu là Boolean thì dùng giá trị của nó; mọi đối tượng khác null cho kết quả `true`. `%B` in chữ hoa.

~~~java
System.out.printf("%b%n", Boolean.TRUE);  // true
System.out.printf("%b%n", Boolean.FALSE); // false
System.out.printf("%b%n", null);          // false
System.out.printf("%b%n", "false");       // true
System.out.printf("%B%n", Boolean.TRUE);  // TRUE
~~~

Chuỗi "false" không phải Boolean false. Formatter không parse nội dung chuỗi khi dùng %b.

## 4. Width với boolean

Mặc định trường được căn phải. Flag `-` căn trái và phải đi kèm width.

~~~java
System.out.printf("|%8b|%n", true);
System.out.printf("|%-8b|%n", true);
System.out.printf("|%8B|%n", false);
~~~

Precision không áp dụng cho %b và sẽ gây IllegalFormatPrecisionException.

## 5. %c và %C: định dạng ký tự

`%c` nhận Character hoặc Byte, Short, Integer biểu diễn Unicode code point hợp lệ. `%C` chuyển ký tự sang dạng chữ hoa theo locale.

~~~java
System.out.printf("%c%n", Character.valueOf((char) 90));
System.out.printf("%c%n", Integer.valueOf(0x0041));
System.out.printf("%c%n", 0x1F600);
~~~

Integer được hiểu là code point, không phải số cần in. Code point không hợp lệ gây IllegalFormatCodePointException.

## 6. char và Unicode code point

Trong Java, `char` là một đơn vị mã UTF-16 có độ rộng 16 bit. Một số ký tự Unicode nằm ngoài Basic Multilingual Plane cần một cặp surrogate, tức hai giá trị char, để biểu diễn trong String.

Formatter cho phép truyền Integer chứa code point để `%c` biểu diễn ký tự đó:

~~~java
int smile = 0x1F600;
System.out.printf("symbol=%c%n", smile);
~~~

`%c` nhận một code point; nó không ghép nhiều code point thành grapheme cluster. Nếu cần đếm hoặc cắt ký tự hiển thị, xử lý Unicode trước khi truyền vào Formatter.

## 7. Width với character

Width quy định độ rộng tối thiểu; mặc định căn phải, flag `-` căn trái.

~~~java
System.out.printf("|%4c|%n", 81);
System.out.printf("|%-4C|%n", 113);
~~~

Width không phải độ rộng cột hiển thị của terminal. Ký tự CJK, combining mark và emoji có thể chiếm số cột khác nhau tùy font và terminal. Precision không áp dụng cho `%c`.

## 8. %s và %S: định dạng chuỗi và object

`%s` có quy tắc:

- Đối số null được biểu diễn thành chuỗi "null".
- Nếu đối số triển khai `Formattable`, Formatter gọi `formatTo()`.
- Với object khác, Formatter dùng biểu diễn chuỗi, thông thường qua `String.valueOf(argument)` và `toString()`.

`%S` chuyển kết quả chuỗi sang chữ hoa theo locale.

~~~java
System.out.printf("%s%n", "Minh");
System.out.printf("%s%n", Integer.valueOf(25));
System.out.printf("%s%n", null);
System.out.printf("%S%n", "java");
~~~

`%s` không phải serializer cho JSON, XML hoặc object graph. Với object tùy chỉnh, kết quả phụ thuộc toString hoặc Formattable; đừng giả định nó chứa đầy đủ field hoặc có cấu trúc ổn định để máy đọc.

## 9. Precision của %s

Với string conversion, precision đặt số ký tự tối đa được đưa vào trường.

~~~java
String title = "Concurrency";
System.out.printf("|%s|%n", title);
System.out.printf("|%.5s|%n", title);
System.out.printf("|%10.5s|%n", title);
System.out.printf("|%-10.5s|%n", title);
~~~

`%.5s` hiển thị tối đa 5 ký tự đầu. Kết hợp width và precision để vừa giới hạn nội dung vừa căn lề. Nếu chuỗi ngắn hơn precision, Formatter không tự đệm để đủ precision.

Độ dài String được đo theo đơn vị UTF-16. Precision không phải giới hạn grapheme cluster; cắt giữa cặp surrogate hoặc giữa một ký tự và combining mark có thể tạo kết quả hiển thị không mong muốn. Với văn bản đa ngôn ngữ, cắt theo code point hoặc grapheme cluster trước nếu cần bảo toàn ký tự hiển thị.

## 10. Kết hợp nhiều conversion trong báo cáo

~~~java
String user = "Lan";
boolean enabled = true;
char role = (char) 65;

System.out.printf(
        "user=%-8s enabled=%-5b role=%2c%n",
        user, enabled, role);
~~~

Giữ width ổn định cho các cột giúp bảng dễ đọc. Format string là hợp đồng giữa specifier và đối số: số lượng, thứ tự và kiểu đối số phải tương thích. Khi thay đổi format string, kiểm tra lại mọi đối số, đặc biệt khi nhiều trường cùng kiểu String hoặc Boolean.

## 11. Argument index: chọn đối số theo vị trí

Có thể chỉ định đối số bằng `n$, trong đó n bắt đầu từ 1. Điều này hữu ích khi cần thay đổi thứ tự hiển thị mà không đổi thứ tự tham số truyền vào.

~~~java
String first = "An";
String second = "Binh";
System.out.printf("%2$s / %1$s%n", first, second);
~~~

Specifier đầu dùng đối số thứ hai, specifier tiếp theo dùng đối số thứ nhất. Argument index hữu ích trong thông báo đa ngôn ngữ, nơi thứ tự từ có thể thay đổi theo locale. Không nhầm argument index với chỉ số mảng hoặc vị trí bắt đầu từ 0.

## 12. Reuse flag: dùng lại đối số trước đó

Flag `<` yêu cầu specifier hiện tại sử dụng lại đối số được tham chiếu bởi specifier đứng trước, thay vì lấy đối số kế tiếp.

~~~java
String user = "Hoa";
System.out.printf("%1$s | %<S | %<10s%n", user);
~~~

Specifier đầu lấy đối số thứ nhất. Hai specifier sau dùng lại chính đối số đó; `%<S` in chữ hoa và `%<10s` định dạng lại chuỗi trong width 10.

Không dùng `<` khi chưa có specifier trước đó tham chiếu một đối số; trường hợp đó gây `MissingFormatArgumentException`. Khi format string phức tạp, argument index tường minh thường dễ đọc hơn.

## 13. Phần trăm và xuống dòng

Hai specifier thường xuất hiện trong báo cáo:

- `%%` in ra ký tự phần trăm.
- `%n` in ký tự xuống dòng phù hợp với nền tảng hiện tại.

~~~java
int completed = 75;
System.out.printf("progress=%d%%%n", completed);
System.out.printf("user=%s%nstatus=%b%n", "Mai", true);
~~~

`%%` và `%n` không tiêu thụ đối số. Nếu cần định dạng dữ liệu có giao thức newline cố định, hãy dùng đúng ký tự theo giao thức thay vì dựa vào newline hệ điều hành.

## 14. Locale ảnh hưởng đến chuyển đổi chữ hoa

Các dạng `%B`, `%C` và `%S` là conversion chữ hoa. Với chuỗi và ký tự, quy tắc chuyển chữ hoa có thể phụ thuộc locale. Cùng một chữ thường có thể có dạng chữ hoa khác nhau theo ngôn ngữ.

~~~java
import java.util.Locale;

String value = "indigo";
System.out.printf(Locale.ENGLISH, "%S%n", value);
String stable = String.format(Locale.ENGLISH, "%S", value);
~~~

Nếu không truyền Locale, API định dạng thường dùng locale mặc định của môi trường. Điều đó có thể khiến log, file snapshot hoặc output kiểm thử thay đổi theo cấu hình máy.

Với format phục vụ người dùng, chọn locale theo ngôn ngữ người dùng. Với output kỹ thuật cần ổn định, truyền một locale cố định. `Locale.ROOT` là lựa chọn trung lập trong Java 6 trở lên; trên baseline Java 5 có thể dùng `Locale.ENGLISH` hoặc locale cố định phù hợp.

## 15. Chọn giữa String.format, printf và Formatter

| API | Đích đầu ra | Khi dùng |
| --- | --- | --- |
| `String.format(...)` | Tạo String và trả về | Cần tạo thông báo hoặc nội dung lưu |
| `System.out.printf(...)` | Ghi ra standard output | Demo, CLI, công cụ dòng lệnh |
| `PrintStream.printf(...)` | Ghi vào PrintStream | Ghi ra stream đã chọn |
| `Formatter` | Appendable do caller cung cấp | Tạo báo cáo qua nhiều lần append hoặc điều khiển locale |
| `Formattable` | Tùy chỉnh cách object được `%s` định dạng | Kiểu dữ liệu cần biểu diễn có width/precision/flags riêng |

Ví dụ tạo String:

~~~java
String message = String.format(
        Locale.ENGLISH, "user=%s active=%b", "Khanh", true);
~~~

Ví dụ dùng Formatter với StringBuilder:

~~~java
import java.util.Formatter;
import java.util.Locale;

StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.ENGLISH);
try {
    formatter.format("%-10s %b%n", "worker", true);
    formatter.format("%-10s %b%n", "scheduler", false);
} finally {
    formatter.close();
}
System.out.print(output.toString());
~~~

Khi dùng Formatter với file hoặc stream, quản lý close trong finally. Đóng Formatter có thể đóng underlying destination nếu destination triển khai Closeable. Không chia sẻ một Formatter mutable giữa nhiều thread nếu không có đồng bộ hóa phù hợp.

## 16. Formattable: tùy chỉnh cách object được định dạng

Một kiểu dữ liệu có thể triển khai `java.util.Formattable` để kiểm soát cách Formatter hiển thị nó. Method `formatTo()` nhận Formatter cùng flags, width và precision. Điều này hữu ích khi kiểu dữ liệu có quy tắc trình bày riêng, ví dụ trạng thái công việc, mã định danh hoặc nhãn có thể rút gọn.

Ba flag đáng chú ý:

- `FormattableFlags.LEFT_JUSTIFY`: căn trái.
- `FormattableFlags.UPPERCASE`: yêu cầu dạng chữ hoa.
- `FormattableFlags.ALTERNATE`: yêu cầu dạng biểu diễn thay thế.

Nếu không cần tùy chỉnh, hãy cung cấp `toString()` rõ ràng và dùng `%s`. Chỉ triển khai Formattable khi kiểu dữ liệu thực sự cần phản ứng với width, precision hoặc flags.

## 17. Lỗi định dạng thường gặp

Các format string được kiểm tra lúc chạy. Nếu specifier không khớp với đối số hoặc flags, Formatter ném một subtype của `IllegalFormatException`.

| Lỗi | Ví dụ nguyên nhân | Exception thường gặp |
| --- | --- | --- |
| Thiếu đối số | Có `%s` nhưng không truyền giá trị | `MissingFormatArgumentException` |
| Sai kiểu | Truyền String cho `%c` | `IllegalFormatConversionException` |
| Code point không hợp lệ | Truyền Integer ngoài miền Unicode cho `%c` | `IllegalFormatCodePointException` |
| Precision không hỗ trợ | Dùng `%.2b` hoặc `%.2c` | `IllegalFormatPrecisionException` |
| Flag không hợp lệ | Dùng flag không được conversion hỗ trợ | `FormatFlagsConversionMismatchException` hoặc exception định dạng liên quan |
| `-` không có width | Dùng `%-s` | `MissingFormatWidthException` |
| Reuse không có đối số trước | Dùng `%<s` ở vị trí đầu | `MissingFormatArgumentException` |

Ví dụ xử lý lỗi định dạng:

~~~java
try {
    System.out.printf("active=%b name=%s%n", true, "Nhi");
} catch (IllegalFormatException e) {
    reportInvalidFormat(e);
}
~~~

Trong code thông thường, format string nên là hằng số hoặc được kiểm soát trong mã nguồn. Không bắt `IllegalFormatException` để che lỗi lập trình rồi tiếp tục tạo output sai. Nếu format template do người dùng cấu hình, cần validate template sớm và báo lỗi cấu hình có ngữ cảnh.

## 18. Formatter không escape dữ liệu cho HTML, JSON hoặc SQL

`%s` chỉ chuyển một giá trị thành biểu diễn chuỗi. Nó không tự escape dấu nháy, dấu ngoặc, ký tự điều khiển, thẻ HTML hoặc nội dung đặc biệt theo giao thức đích.

~~~java
String userInput = "<script>alert('x')</script>";
String logLine = String.format("user=%s", userInput);
~~~

`logLine` vẫn chứa nguyên văn nội dung đầu vào. Formatter không làm cho chuỗi đó an toàn để chèn vào HTML, JavaScript, JSON, SQL hoặc shell command.

Hãy dùng encoder/serializer hoặc prepared statement đúng với ngữ cảnh:

- HTML: encode theo vị trí HTML text/attribute.
- JSON: dùng JSON serializer.
- SQL: dùng PreparedStatement với parameter binding.
- Log: loại bỏ hoặc encode ký tự điều khiển theo chính sách log để tránh log forging.

Giữ format string do chương trình kiểm soát và truyền dữ liệu như argument. Không dùng nội dung không tin cậy làm format string vì nó có thể tạo specifier không hợp lệ, thay đổi cách hiển thị hoặc gây chi phí xử lý không mong muốn.

## 19. Bài tập thực hành

Một chương trình CLI hiển thị danh sách worker với các trường: tên, trạng thái hoạt động, ký tự nhóm và mô tả. Dữ liệu mẫu:

~~~java
String name = "indexer";
boolean active = true;
char group = (char) 66;
String description = "Builds the search index";
~~~

**Câu hỏi:**

1. Viết format string để tên căn trái trong width 12.
2. In active trong width 7 và căn phải.
3. In group bằng `%c`.
4. Chỉ hiển thị 10 ký tự đầu của description.
5. Định dạng lại tên bằng chữ hoa.
6. Dùng argument index để in description trước name dù đối số truyền theo thứ tự name rồi description.
7. Vì sao `%b` với chuỗi `"false"` trả `true`?
8. Nếu truyền Integer code point ngoài miền Unicode vào `%c`, lỗi nào có thể xảy ra?
9. Vì sao precision của `%s` không phù hợp để cắt grapheme cluster?
10. Vì sao output tạo bởi Formatter không thể đưa trực tiếp vào SQL hoặc HTML?

### Đáp án định hướng

1. Dùng `%-12s`.
2. Dùng `%7b`.
3. Dùng `%c`.
4. Dùng `%.10s`.
5. Dùng `%S`; nếu output cần ổn định, truyền Locale rõ ràng.
6. Dùng `%2$s %1$s`.
7. Vì đối số là String không null, không phải Boolean false.
8. `IllegalFormatCodePointException`.
9. Precision làm việc trên độ dài chuỗi Java, không nhận biết grapheme cluster và có thể cắt giữa các đơn vị Unicode kết hợp.
10. Formatter không escape theo ngữ cảnh; dùng encoder, serializer hoặc parameter binding phù hợp.

## 20. Checklist chọn conversion và kiểm tra output

Trước khi đưa format string vào production, kiểm tra:

1. **Conversion:** giá trị là boolean, code point hay chuỗi/object?
2. **Null semantics:** `%b` với null thành false; `%s` biểu diễn null thành `"null"`.
3. **Type:** đối số có tương thích `%c` không?
4. **Unicode:** dữ liệu ký tự là một char hay code point?
5. **Width:** width có đủ cho nội dung dự kiến không?
6. **Precision:** có cần rút gọn `%s` và có bảo toàn Unicode không?
7. **Flags:** `-` có width và conversion có hỗ trợ flag không?
8. **Argument mapping:** thứ tự, index và reuse flag có rõ không?
9. **Locale:** output cho người dùng hay output kỹ thuật cố định?
10. **Destination:** cần String, PrintStream hay Appendable?
11. **Lifecycle:** Formatter có được đóng nếu đích ghi là tài nguyên cần close không?
12. **Concurrency:** có chia sẻ Formatter mutable giữa nhiều thread không?
13. **Errors:** format string có được kiểm tra trong test không?
14. **Security:** dữ liệu có cần HTML/JSON/SQL/log escaping riêng không?
15. **Tests:** kiểm thử null, chuỗi rỗng, chuỗi dài, ký tự Unicode, locale và format sai?

`%b` biểu diễn quy tắc boolean của Formatter, `%c` biểu diễn một ký tự theo code point, còn `%s` chuyển object thành chuỗi và có thể dùng width/precision để điều khiển bố cục. Chọn đúng conversion, truyền locale rõ ràng và kiểm tra format string giúp output ổn định, dễ đọc. Formatter chỉ định dạng văn bản; việc escape theo HTML, JSON, SQL hoặc log vẫn phải do cơ chế chuyên biệt của đích đầu ra đảm nhiệm. Các API này vẫn thiết thực trong Java hiện đại.
