# String.format, PrintStream.printf và Formatter

Java cung cấp ba cách định dạng văn bản có cùng cú pháp format specifier: `String.format` tạo một chuỗi mới, `PrintStream.printf` ghi trực tiếp ra stream, còn `Formatter` cho phép định dạng vào một đích `Appendable` do ứng dụng chọn. Cả ba đều hữu ích trong Java hiện đại khi cần tạo thông báo, báo cáo, đầu ra console hoặc chuỗi có cấu trúc dễ đọc.

Điểm quan trọng khi dùng API này là hiểu cú pháp `%`, thứ tự argument, width/precision, locale và kiểu dữ liệu mà từng conversion chấp nhận. Format string không khớp với argument sẽ gây lỗi lúc chạy; locale mặc định có thể làm dấu thập phân và nhóm chữ số thay đổi theo môi trường. Với đầu ra dành cho máy đọc, hãy chọn locale ổn định và định dạng dữ liệu theo một hợp đồng rõ ràng.

Bài thuộc chương **Formatter và printf** của module `JAVA_VERSION_JAVA5`. Các API `String.format`, `PrintStream.printf` và `java.util.Formatter` được giới thiệu từ Java 5 và vẫn áp dụng. Phần ngày giờ cũng phân biệt formatter kiểu `%t` với `DateTimeFormatter` của API `java.time` hiện đại.

## 1. Ba API, cùng cú pháp, khác đích đầu ra

| API | Đích đầu ra | Giá trị trả về | Trường hợp thường dùng |
| --- | --- | --- | --- |
| `String.format(...)` | Tạo chuỗi trong bộ nhớ | `String` | Thông báo, tên file, nội dung cần truyền tiếp |
| `PrintStream.printf(...)` | Ghi vào stream như `System.out` | Chính `PrintStream` | Console, output stream |
| `Formatter.format(...)` | Ghi vào `Appendable` được cung cấp | Chính `Formatter` | StringBuilder, writer hoặc đích định dạng tùy chọn |

Ví dụ:

```java
String message = String.format("Order %d: %s", 42, "accepted");

System.out.printf("Order %d: %s%n", 42, "accepted");

StringBuilder buffer = new StringBuilder();
Formatter formatter = new Formatter(buffer, Locale.ROOT);
formatter.format("Order %d: %s", 42, "accepted");
String formatted = buffer.toString();
formatter.close();
```

Ba cách trên dùng chung quy tắc conversion. Chọn API theo nơi cần nhận kết quả, thay vì định dạng thành chuỗi trung gian khi có thể ghi thẳng vào đích.

## 2. Cấu trúc format specifier

Một format specifier tổng quát có dạng:

```text
%[argument_index$][flags][width][.precision]conversion
```

| Thành phần | Ý nghĩa |
| --- | --- |
| `%` | Bắt đầu một format specifier |
| `argument_index$` | Chỉ định argument theo vị trí, bắt đầu từ 1 |
| `flags` | Điều khiển căn lề, dấu, padding, grouping hoặc cách biểu diễn |
| `width` | Độ rộng tối thiểu của trường kết quả |
| `.precision` | Độ chính xác hoặc số ký tự tối đa tùy conversion |
| `conversion` | Kiểu dữ liệu cần định dạng |

Ví dụ:

```java
String result = String.format(
    "name=%1$-12s score=%2$08d ratio=%3$.2f",
    "Linh",
    73,
    0.875
);
System.out.println(result);
```

Giải thích:

- `%1$-12s`: dùng argument thứ nhất, định dạng chuỗi, căn trái trong trường rộng ít nhất 12 ký tự.
- `%2$08d`: dùng argument thứ hai, định dạng số nguyên thập phân, độ rộng ít nhất 8, thêm số 0 bên trái.
- `%3$.2f`: dùng argument thứ ba, định dạng số thực với hai chữ số sau dấu thập phân.

Argument index giúp tái sử dụng cùng một giá trị nhiều lần mà không phải truyền lặp argument.

## 3. Argument index và cách tái sử dụng argument

Mặc định, các conversion tiêu thụ argument theo thứ tự xuất hiện. Có thể chỉ định vị trí rõ ràng:

```java
String text = String.format(
    "%2$s đã nhận %1$d điểm; tên người nhận: %2$s",
    95,
    "An"
);
```

Kết quả có cùng argument thứ hai xuất hiện hai lần. Điều này hữu ích khi câu có trật tự từ thay đổi theo ngôn ngữ hoặc khi một giá trị phải được trình bày ở nhiều vị trí.

Có thể dùng relative indexing flag `<` để dùng lại argument được tham chiếu gần nhất:

```java
String text = String.format("%s (%<s)", "active");
```

Trong code nghiệp vụ phức tạp, explicit index thường dễ đọc và ít nhầm hơn relative indexing. Tránh trộn nhiều kiểu tham chiếu nếu format string khó theo dõi.

## 4. Các conversion thường dùng

| Conversion | Kiểu biểu diễn | Ví dụ |
| --- | --- | --- |
| `%s` | Chuỗi hoặc dạng chuỗi của object | `String.format("%s", "Java")` |
| `%b` | Boolean | `String.format("%b", true)` |
| `%h` | Hash code dạng hexadecimal | `String.format("%h", "Java")` |
| `%c` | Ký tự | `String.format("%c", 'J')` |
| `%d` | Số nguyên thập phân | `String.format("%d", 125)` |
| `%o` | Số nguyên bát phân | `String.format("%o", 8)` |
| `%x` | Số nguyên hexadecimal | `String.format("%x", 255)` |
| `%e` | Số thực dạng scientific notation | `String.format("%e", 12.5)` |
| `%f` | Số thực dạng decimal | `String.format("%.2f", 12.5)` |
| `%g` | Dạng decimal hoặc scientific gọn hơn | `String.format("%g", 12.5)` |
| `%a` | Số thực dạng hexadecimal floating point | `String.format("%a", 12.5)` |
| `%t` | Ngày giờ với hậu tố chuyển đổi | `String.format("%tF", date)` |
| `%%` | Ký tự phần trăm literal | `String.format("80%%")` |
| `%n` | Dấu xuống dòng theo nền tảng | `String.format("line 1%nline 2")` |

Một số lưu ý:

- `%s` chuyển object sang dạng chuỗi; với object thông thường, kết quả dựa trên `toString()`. Giá trị `null` được biểu diễn là `"null"`.
- `%b` cho kết quả `false` khi argument là `null` hoặc `Boolean.FALSE`; các giá trị khác được biểu diễn là `true`.
- `%h` dùng hash code, không phải mã định danh duy nhất. Hai object khác nhau có thể có cùng hash code.
- `%d`, `%o`, `%x` dùng cho kiểu số nguyên phù hợp như integral wrapper và `BigInteger`.
- `%f`, `%e`, `%g` hỗ trợ các kiểu số thực phù hợp và `BigDecimal`; `%a` dành cho `float`/`double`.
- `%%` và `%n` không tiêu thụ argument.

Conversion chữ hoa như `%S`, `%B`, `%H`, `%C`, `%X` tạo dạng chữ hoa theo quy tắc locale tương ứng.

## 5. Flags: căn lề, dấu, padding và grouping

Các flags thường gặp:

| Flag | Tác dụng | Ví dụ |
| --- | --- | --- |
| `-` | Căn trái trong width đã chỉ định | `%-10s` |
| `+` | Luôn hiển thị dấu cho số có dấu | `%+d` |
| khoảng trắng | Thêm khoảng trắng trước số dương | `% d` |
| `0` | Đệm số 0 bên trái | `%08d` |
| `,` | Dùng grouping separator theo locale | `%,d` |
| `(` | Đặt số âm trong ngoặc | `%(d` |
| `#` | Alternate form với conversion hỗ trợ | `%#x` |
| `<` | Dùng lại argument trước đó | `%s %<s` |

Ví dụ:

```java
System.out.printf("|%-12s|%+08d|%,d|%n", "worker", 42, 1234567);
System.out.printf("%(d%n", -250);
System.out.printf("%#x%n", 48879);
```

Một số tổ hợp flags không hợp lệ với conversion cụ thể. Ví dụ `-` cần width; `+` chỉ có ý nghĩa với conversion số phù hợp. Nếu kết hợp flag sai, formatter ném exception thay vì tự đoán ý định.

## 6. Width và precision

**Width** là độ rộng tối thiểu. Nếu nội dung dài hơn width, formatter không cắt nội dung chỉ để vừa trường.

**Precision** có ý nghĩa tùy conversion:

- Với `%f` và `%e`, precision xác định số chữ số sau dấu thập phân.
- Với `%g`, precision xác định số chữ số có nghĩa.
- Với `%s`, precision giới hạn số ký tự tối đa được xuất.

Ví dụ:

```java
System.out.printf("|%8s|%n", "Java");
System.out.printf("|%-8s|%n", "Java");
System.out.printf("|%.3s|%n", "Formatter");
System.out.printf("|%8.2f|%n", 3.14159);
```

Width không phải giới hạn chiều dài dữ liệu. Nếu cần giới hạn đầu vào hoặc cắt chuỗi theo quy tắc nghiệp vụ, hãy xử lý dữ liệu riêng trước khi định dạng.

## 7. Định dạng số và làm tròn

Ví dụ định dạng số:

```java
double ratio = 0.87549;
long population = 123456789L;

System.out.printf("ratio=%.2f%n", ratio);
System.out.printf("population=%,d%n", population);
System.out.printf("scientific=%.3e%n", ratio);
```

`Formatter` làm tròn số để phù hợp precision. Nếu quy tắc làm tròn là một phần của nghiệp vụ tài chính, hãy thực hiện phép tính bằng `BigDecimal` với scale và `RoundingMode` được chỉ định rõ, rồi dùng formatter để trình bày kết quả. Không dựa vào định dạng hiển thị để thay thế quy tắc tính toán tiền.

Ví dụ với `BigDecimal`:

```java
BigDecimal amount = new BigDecimal("1234.567");
BigDecimal rounded = amount.setScale(2, RoundingMode.HALF_UP);
String display = String.format(Locale.ROOT, "%.2f", rounded);
```

Chuỗi được truyền vào `BigDecimal` nên xuất phát từ biểu diễn decimal chính xác, chẳng hạn chuỗi literal hoặc dữ liệu decimal, thay vì tạo từ `double` nếu cần tránh sai số nhị phân.

## 8. Locale ảnh hưởng đến kết quả

Locale có thể thay đổi dấu thập phân, grouping separator và cách hiển thị tên tháng/ngày. Ví dụ:

```java
double amount = 12345.67;

String us = String.format(Locale.US, "%,.2f", amount);
String germany = String.format(Locale.GERMANY, "%,.2f", amount);

System.out.println(us);      // 12,345.67
System.out.println(germany); // 12.345,67
```

Nếu không truyền locale, các API định dạng thường dùng locale mặc định cho mục đích format của JVM. Kết quả có thể khác giữa máy developer, máy chủ và container.

Chọn locale theo mục tiêu:

| Mục tiêu | Lựa chọn |
| --- | --- |
| Văn bản hiển thị cho người dùng | Locale của người dùng hoặc locale đã chọn trong ứng dụng |
| Test cần kết quả ổn định | Locale tường minh như `Locale.US` hoặc `Locale.ROOT` |
| Chuỗi kỹ thuật, log hoặc định dạng trao đổi | Locale ổn định, thường là `Locale.ROOT`, và một schema rõ ràng |
| Nội dung cần bản địa hóa | Locale cụ thể theo ngôn ngữ/vùng |

Không dùng kết quả `printf` đã bản địa hóa làm dữ liệu đầu vào cho parser cố định nếu locale không được kiểm soát.

## 9. Chọn locale tường minh cho từng API

`String.format` có overload nhận `Locale`:

```java
String stable = String.format(Locale.ROOT, "value=%.2f", 12.5);
```

`PrintStream.printf` cũng có overload nhận `Locale`:

```java
System.out.printf(Locale.ROOT, "value=%.2f%n", 12.5);
```

`Formatter` có thể nhận locale khi tạo hoặc truyền locale vào từng lần format:

```java
StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.ROOT);
formatter.format("value=%.2f", 12.5);
```

Đặt locale tường minh làm cho kết quả dễ kiểm thử và không phụ thuộc cấu hình hệ điều hành hay biến môi trường của tiến trình.

## 10. Định dạng ngày giờ với conversion `%t`

Conversion ngày giờ có tiền tố `t` hoặc `T`, sau đó là hậu tố xác định thành phần cần hiển thị. Với `Formatter`, các argument thường dùng cho nhóm conversion này là `long`/`Long` (milliseconds từ Epoch), `Date` hoặc `Calendar`.

Ví dụ:

```java
Date now = new Date();
String timestamp = String.format(
    Locale.US,
    "%1$tF %1$tT %1$tZ",
    now
);
System.out.println(timestamp);
```

Một số hậu tố thường gặp:

| Hậu tố | Ý nghĩa |
| --- | --- |
| `tF` | Ngày dạng ISO: năm-tháng-ngày |
| `tD` | Ngày dạng tháng/ngày/năm |
| `tT` | Giờ 24 giờ: giờ:phút:giây |
| `tR` | Giờ 24 giờ: giờ:phút |
| `tH` | Giờ 24 giờ, hai chữ số |
| `tI` | Giờ 12 giờ, hai chữ số |
| `tM` | Phút |
| `tS` | Giây |
| `tL` | Millisecond |
| `tp` | Chỉ báo AM/PM |
| `tz` | Độ lệch múi giờ |
| `tZ` | Tên múi giờ |

Có thể tái sử dụng một argument ngày giờ:

```java
Date now = new Date();
System.out.printf(
    Locale.US,
    "date=%1$tF time=%1$tT zone=%1$tZ%n",
    now
);
```

## 11. Dùng `DateTimeFormatter` cho `java.time`

`Formatter` với conversion `%t` được thiết kế cho `Date`, `Calendar` và giá trị thời gian dạng epoch milliseconds. Các kiểu hiện đại như `LocalDate`, `LocalDateTime`, `Instant` và `ZonedDateTime` thuộc API `java.time`; hãy dùng `DateTimeFormatter` để định dạng trực tiếp chúng.

```java
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.Locale;

LocalDateTime now = LocalDateTime.now();
DateTimeFormatter formatter = DateTimeFormatter.ofPattern(
    "uuuu-MM-dd HH:mm:ss",
    Locale.ROOT
);

String text = now.format(formatter);
```

`DateTimeFormatter` là immutable và thread-safe, nên có thể tái sử dụng làm formatter dùng chung. Với thời điểm tuyệt đối cần múi giờ, chọn kiểu như `ZonedDateTime` hoặc `OffsetDateTime` và pattern có offset phù hợp. `LocalDateTime` không chứa múi giờ hay offset; không diễn giải nó như một thời điểm tuyệt đối nếu chưa có quy tắc vùng thời gian.

## 12. `Formatter` ghi vào `Appendable`

`Formatter` phù hợp khi muốn định dạng nhiều phần vào cùng một đích. Constructor có thể nhận `Appendable` và locale:

```java
StringBuilder output = new StringBuilder();

try (Formatter formatter = new Formatter(output, Locale.ROOT)) {
    formatter.format("id=%08d%n", 42);
    formatter.format("name=%s%n", "worker");
    formatter.format("ratio=%.2f%n", 0.875);
}

String report = output.toString();
```

`StringBuilder` không phải resource cần đóng; đóng `Formatter` ở đây chỉ kết thúc formatter. Nếu `Appendable` bên dưới cũng implement `Closeable`, `Formatter.close()` sẽ đóng đích đó. Vì vậy, đừng bọc `System.out` bằng một `Formatter` rồi đóng formatter khi ứng dụng còn cần tiếp tục ghi console.

`Formatter.format(...)` trả về chính formatter, nên có thể nối lời gọi:

```java
formatter.format("id=%d ", 42)
         .format("state=%s%n", "ready");
```

## 13. `flush()`, `close()` và lỗi I/O

Các method vòng đời:

- `flush()` yêu cầu đích hỗ trợ flush đẩy dữ liệu đang đệm ra ngoài.
- `close()` kết thúc formatter và đóng đích nếu đích là `Closeable`.
- `ioException()` trả về lỗi I/O gần nhất mà formatter ghi nhận khi ghi vào đích.

`Formatter` lưu lỗi I/O của `Appendable` vào `ioException()` thay vì luôn ném exception I/O từ mỗi lần `format()`. Nếu đích là stream hoặc writer và việc ghi thành công quan trọng, hãy kiểm tra lỗi:

```java
StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.ROOT);
formatter.format("result=%s", "ok");

IOException ioFailure = formatter.ioException();
formatter.close();
```

Với `StringBuilder` thông thường, không có lỗi I/O để kiểm tra. Với `PrintStream.printf`, `PrintStream` không ném `IOException` từ các thao tác ghi; có thể gọi `checkError()` để kiểm tra trạng thái lỗi của stream.

Không đóng `System.out` hoặc `System.err` chỉ để kết thúc một lần định dạng. Hai stream này thuộc vòng đời của tiến trình. Dùng `printf` trực tiếp hoặc một formatter có đích bộ nhớ nếu cần chuỗi trung gian.

## 14. Các exception khi format sai

Các format specifier được kiểm tra lúc chạy. Lỗi định dạng thường là subclass của `IllegalFormatException`:

| Exception | Nguyên nhân thường gặp |
| --- | --- |
| `UnknownFormatConversionException` | Conversion không được hỗ trợ |
| `MissingFormatArgumentException` | Format yêu cầu argument nhưng không có |
| `IllegalFormatConversionException` | Kiểu argument không tương thích conversion |
| `MissingFormatWidthException` | Flag yêu cầu width nhưng width bị thiếu |
| `DuplicateFormatFlagsException` | Flag bị lặp không hợp lệ |
| `FormatFlagsConversionMismatchException` | Flag không tương thích conversion |
| `IllegalFormatPrecisionException` | Precision không hợp lệ |
| `IllegalFormatWidthException` | Width không hợp lệ |

Ví dụ lỗi kiểu:

```java
String value = String.format("%d", "forty-two");
```

`%d` cần argument số nguyên phù hợp, nhưng ví dụ truyền vào một `String`; lời gọi ném `IllegalFormatConversionException`.

Không nên bắt `RuntimeException` chung quanh toàn bộ code chỉ để che lỗi format. Hãy kiểm thử format string, kiểm tra kiểu argument và xử lý `IllegalFormatException` ở ranh giới nơi format string có thể thay đổi.

## 15. Format string và dữ liệu không đáng tin cậy

Format string là một chương trình định dạng nhỏ: các ký hiệu `%` quyết định cách đọc argument. Nếu dữ liệu bên ngoài có thể chứa `%`, hãy truyền nó như argument của một format string cố định:

```java
String userInput = "100% ready";
System.out.printf("message=%s%n", userInput);
```

Không dùng dữ liệu bên ngoài làm format string:

```java
System.out.printf(userInput); // Có thể ném lỗi vì % trong dữ liệu.
```

Đưa input vào vị trí argument giúp nó được xử lý như dữ liệu. Tuy vậy, `%s` trên object vẫn gọi `toString()`; không format trực tiếp object có `toString()` tiết lộ token, password, thông tin cá nhân hoặc nội dung nhạy cảm. Hãy tạo chuỗi đã được kiểm soát hoặc che dữ liệu trước khi ghi.

Không dùng `String.format` để ghép câu SQL. Dùng parameterized query/prepared statement để tách câu lệnh khỏi dữ liệu. Định dạng chuỗi không phải cơ chế escape SQL, HTML hay shell.

## 16. Khi nào chọn từng API?

| Nhu cầu | Lựa chọn |
| --- | --- |
| Cần một chuỗi để trả về, lưu hoặc truyền tiếp | `String.format` |
| Cần in ngay ra console hoặc `PrintStream` | `printf` |
| Cần ghi nhiều phần vào `Appendable` tùy chọn | `Formatter` |
| Cần định dạng ngày giờ từ `java.time` | `DateTimeFormatter` |
| Cần format số theo pattern chuyên biệt, có parse/format số theo locale | `NumberFormat` hoặc `DecimalFormat` |
| Cần log có level, context và placeholder trì hoãn | Logging API của ứng dụng |

`String.format` tạo chuỗi mới, vì vậy không nên dùng lặp lại trong vòng lặp hiệu năng cao nếu có thể ghi trực tiếp vào buffer hoặc dùng API phù hợp. Tuy nhiên, ưu tiên độ rõ ràng trước; chỉ tối ưu sau khi profiling cho thấy định dạng chuỗi là điểm nóng.

## 17. Lỗi thường gặp và cách tránh

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `%d` cho chuỗi số | Ném `IllegalFormatConversionException` | Chuyển dữ liệu sang kiểu số có kiểm tra hoặc dùng `%s` |
| Thiếu argument | Ném `MissingFormatArgumentException` | Kiểm thử format string với bộ argument thực |
| Không chỉ định locale | Kết quả có thể khác giữa môi trường | Truyền locale tường minh |
| Dùng format output làm dữ liệu máy đọc | Dấu thập phân/grouping có thể thay đổi | Chọn locale ổn định và schema serialization |
| Nghĩ width là giới hạn chiều dài | Nội dung dài vẫn tràn khỏi width | Validate/cắt dữ liệu riêng theo yêu cầu |
| Dùng `%t` cho `LocalDateTime` | Không tương thích kiểu argument | Dùng `DateTimeFormatter` |
| Dùng `%n` cho định dạng giao thức cố định | Line separator thay đổi theo nền tảng | Dùng ký tự xuống dòng mà giao thức quy định |
| Đóng formatter bọc `System.out` | Có thể đóng luôn console stream | Không đóng stream dùng chung |
| Bỏ qua lỗi ghi | Output có thể không được ghi đầy đủ | Kiểm tra `ioException()` hoặc `PrintStream.checkError()` |
| Đưa user input làm format string | `%` trong input có thể gây lỗi hoặc diễn giải ngoài ý muốn | Dùng format string cố định và truyền input làm argument |
| Dùng `%s` trên object nhạy cảm | `toString()` có thể lộ dữ liệu | Tạo biểu diễn an toàn trước khi format |
| Dùng format để tạo SQL | Dễ lỗi quoting và injection | Dùng prepared statement |

## 18. Bài thực hành

### Bài 1: Đọc format specifier

```java
String result = String.format(
    Locale.ROOT,
    "%1$-10s | %2$06d | %3$.2f",
    "API",
    27,
    3.14159
);
```

**Câu hỏi:** Ba argument được định dạng như thế nào?

**Đáp án:** Argument thứ nhất là chuỗi căn trái với width tối thiểu 10; argument thứ hai là số nguyên có width 6 và zero padding; argument thứ ba là số thực với hai chữ số thập phân.

### Bài 2: Locale khác nhau

**Câu hỏi:** Vì sao cùng `String.format("%,.2f", 12345.67)` có thể tạo kết quả khác trên hai máy?

**Đáp án:** Nếu không truyền locale, formatter dùng locale mặc định. Dấu grouping và dấu thập phân có thể khác. Dùng locale tường minh khi cần kết quả ổn định.

### Bài 3: Ngày giờ hiện đại

**Câu hỏi:** Nên dùng conversion `%tF` cho `LocalDate` hay `DateTimeFormatter`?

**Đáp án:** Dùng `DateTimeFormatter` cho `LocalDate`. Conversion `%t` của `Formatter` dùng các kiểu ngày giờ được hỗ trợ như `Date`, `Calendar` và epoch milliseconds.

### Bài 4: Chọn cách ghi

Một method cần trả về nội dung báo cáo gồm nhiều dòng để caller lưu vào database.

**Gợi ý:** Dùng `String.format` cho một format đơn giản hoặc `Formatter` ghi vào `StringBuilder` khi báo cáo gồm nhiều phần. Chọn locale rõ ràng nếu chuỗi phải có kết quả ổn định.

### Bài 5: User input có dấu phần trăm

Input là `"100% ready"`. Vì sao `printf(input)` nguy hiểm hơn `printf("%s", input)`?

**Đáp án:** Ở cách đầu, ký hiệu `%` được hiểu là format specifier và có thể gây lỗi hoặc tiêu thụ argument ngoài ý muốn. Ở cách sau, input là dữ liệu cho `%s`.

## 19. Quy tắc áp dụng trong Java hiện đại

1. Dùng `String.format` khi cần chuỗi, `PrintStream.printf` khi cần ghi stream và `Formatter` khi cần một đích `Appendable` tùy chọn.
2. Hiểu cấu trúc `%[argument_index$][flags][width][.precision]conversion` và kiểm tra conversion có tương thích kiểu argument.
3. Dùng argument index khi cần tái sử dụng giá trị hoặc thay đổi thứ tự hiển thị.
4. Chọn width, precision và flags theo mục đích trình bày; width là tối thiểu, không phải giới hạn đầu vào.
5. Truyền locale tường minh cho output cần ổn định hoặc bản địa hóa có chủ đích.
6. Dùng `DateTimeFormatter` cho kiểu `java.time`; dùng `%t` cho các kiểu ngày giờ mà `Formatter` hỗ trợ.
7. Quản lý `Formatter.close()` cẩn thận vì formatter có thể đóng đích `Closeable` bên dưới.
8. Kiểm tra `Formatter.ioException()` hoặc `PrintStream.checkError()` khi việc ghi thành công quan trọng.
9. Giữ format string cố định; truyền input bên ngoài như argument và không dùng formatter để tạo SQL/HTML/shell.
10. Không để `toString()` làm lộ dữ liệu nhạy cảm khi định dạng object.
11. Dùng API chuyên biệt như `NumberFormat`, `DecimalFormat`, `DateTimeFormatter` hoặc logging API khi hợp đồng của chúng phù hợp hơn.

`String.format`, `printf` và `Formatter` giúp tạo đầu ra dễ đọc với cú pháp thống nhất. Chất lượng của kết quả phụ thuộc vào việc chọn đúng conversion, quản lý locale, kiểm soát format string và hiểu vòng đời của đích ghi. Khi định dạng trở thành một phần của giao thức dữ liệu, hãy dùng schema và API serialization chuyên biệt thay vì xem chuỗi trình bày là định dạng trao đổi ổn định.
