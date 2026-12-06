# Các cờ định dạng số và chuỗi

Java cung cấp cú pháp định dạng thống nhất qua `Formatter`, `String.format()` và các phương thức `printf()` của `PrintStream`/`PrintWriter`. Các API này có từ Java 5 và vẫn hữu ích để tạo thông báo, báo cáo, log dạng văn bản, số liệu và chuỗi hiển thị cho người dùng.

Một format specifier mô tả cách chuyển một argument thành văn bản: dùng conversion nào, có dấu hay không, căn trái hay phải, độ rộng tối thiểu bao nhiêu và số chữ số hoặc ký tự cần hiển thị. Hiểu đúng cờ, width, precision và locale giúp tránh lỗi kiểu dữ liệu, lệch cột và kết quả số khác nhau giữa môi trường.

## 1. Các API định dạng thường dùng

| API | Kết quả | Khi sử dụng |
| --- | --- | --- |
| `String.format(format, args)` | Tạo và trả về một `String` | Cần chuỗi đã định dạng để lưu hoặc truyền đi |
| `String.format(locale, format, args)` | Tạo chuỗi theo locale chỉ định | Cần định dạng ổn định hoặc theo ngôn ngữ người dùng |
| `System.out.printf(format, args)` | Ghi chuỗi đã định dạng ra standard output | In nhanh thông tin trong console |
| `PrintWriter.printf(format, args)` | Ghi chuỗi đã định dạng ra writer | Ghi báo cáo hoặc output dạng văn bản |
| `Formatter` | Định dạng nhiều lần vào một `Appendable` | Xây dựng output qua nhiều phần hoặc tái sử dụng formatter |

Ví dụ:

```java
String name = "worker-7";
int completed = 18;

String message = String.format(
        "Worker %s completed %d tasks",
        name, completed);

System.out.printf("Result: %s%n", message);
```

`String.format()` trả về chuỗi; `printf()` ghi trực tiếp ra đích output. Cả hai dùng cùng ngôn ngữ format specifier, nên có thể học một cú pháp rồi áp dụng ở nhiều nơi.

## 2. Cấu trúc của format specifier

Một format specifier có dạng tổng quát:

```text
%[argument_index$][flags][width][.precision]conversion
```

| Thành phần | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `%` | Bắt đầu format specifier | `%d` |
| `argument_index$` | Chọn argument theo vị trí, bắt đầu từ 1 | `%2$s` |
| `flags` | Điều khiển dấu, căn lề, padding, grouping... | `%-`, `%+`, `%,` |
| `width` | Độ rộng tối thiểu của phần kết quả | `%10s` |
| `.precision` | Độ chính xác hoặc số ký tự/chữ số được giữ tùy conversion | `%.2f`, `%.8s` |
| `conversion` | Kiểu chuyển đổi argument thành văn bản | `s`, `d`, `f`, `tY` |

Không phải thành phần nào cũng bắt buộc. Ví dụ `%d` chỉ có conversion; `%-12s` có cờ căn trái, width 12 và conversion chuỗi; `%1$08.2f` chọn argument thứ nhất, padding bằng số 0, width 8, precision 2 và conversion số thực.

## 3. Conversion cho chuỗi và giá trị tổng quát

Các conversion tổng quát thường gặp:

| Conversion | Ý nghĩa | Hành vi |
| --- | --- | --- |
| `%s` | Chuỗi | Dùng biểu diễn chuỗi của argument; `null` thành `"null"` |
| `%b` | Boolean | `null` thành `"false"`; Boolean dùng giá trị của nó; object không null khác thành `"true"` |
| `%h` | Hash code dạng hexadecimal | Dùng hash code của object; `null` thành `"null"` |
| `%c` | Ký tự | Nhận Character hoặc giá trị số nguyên biểu diễn ký tự/code point hợp lệ |

Ví dụ:

```java
String user = "Lan";
Object absent = null;
Object marker = new Object();

String result = String.format(
        "user=%s, absent=%b, marker=%b, hash=%h",
        user, absent, marker, user);
// user=Lan, absent=false, marker=true, hash=<hex hash>
```

`%b` không phải phép parse chuỗi thành boolean. Một chuỗi `"false"` vẫn là object không null, nên được định dạng thành `"true"`. Nếu cần diễn đạt trạng thái boolean, truyền một giá trị `boolean` hoặc `Boolean`.

### 3.1. Precision của chuỗi

Với `%s`, precision là số ký tự tối đa được đưa vào kết quả:

```java
String.format("|%12s|", "Java");   // |        Java|
String.format("|%-12s|", "Java");  // |Java        |
String.format("|%.3s|", "Java");   // |Jav|
String.format("|%8.3s|", "Java");  // |     Jav|
```

Width là độ rộng tối thiểu nên có thể tạo khoảng trắng để căn cột. Precision của `%s` giới hạn độ dài chuỗi hiển thị. Nếu chuỗi dài hơn width, kết quả không bị cắt chỉ vì width nhỏ.

### 3.2. Conversion ký tự

`%c` có thể nhận `char`/`Character`; các kiểu số nguyên như `int` cũng có thể biểu diễn Unicode code point hợp lệ. Giá trị không hợp lệ hoặc kiểu không tương thích sẽ gây lỗi định dạng:

```java
String.format("Letter: %c", 'A');
String.format("Code point: %c", 0x1F600);
```

Kết quả của code point ngoài BMP có thể gồm một cặp UTF-16 code unit khi biểu diễn trong `String`.

## 4. Conversion cho số nguyên

Các conversion số nguyên phổ biến:

| Conversion | Hệ cơ số | Ví dụ với 31 |
| --- | --- | --- |
| `%d` | Thập phân | `31` |
| `%o` | Bát phân | `37` |
| `%x` | Hexadecimal chữ thường | `1f` |
| `%X` | Hexadecimal chữ hoa | `1F` |

Ví dụ:

```java
int statusCode = 404;
int mask = 31;

System.out.printf(
        "status=%d, mask(oct)=%o, mask(hex)=%#x%n",
        statusCode, mask, mask);
```

Với số nguyên, `%d` thường dùng cho báo cáo và số đếm; `%x` hữu ích khi hiển thị bit mask, mã màu hoặc giá trị kỹ thuật; `%o` ít gặp hơn nhưng vẫn có ý nghĩa khi làm việc với dữ liệu biểu diễn bát phân.

`%d`, `%o` và `%x` nhận các kiểu số nguyên được hỗ trợ như `Byte`, `Short`, `Integer`, `Long` và `BigInteger`. Truyền `Double` cho `%d` là không tương thích; Formatter không tự làm tròn hoặc ép kiểu tùy ý.

## 5. Conversion cho số thực

| Conversion | Cách hiển thị | Ví dụ |
| --- | --- | --- |
| `%f` | Dạng thập phân có phần lẻ | `12.50` |
| `%e` / `%E` | Ký pháp khoa học | `1.250000e+01` |
| `%g` / `%G` | Dạng tổng quát, chọn thập phân hoặc khoa học | `12.5` |
| `%a` / `%A` | Dạng hexadecimal floating-point | `0x1.9p3` |

Ví dụ:

```java
double ratio = 0.875;
double distance = 12345.6789;

System.out.printf("ratio=%.1f%n", ratio);
System.out.printf("scientific=%.3e%n", distance);
System.out.printf("general=%.4g%n", distance);
System.out.printf("hex-float=%a%n", ratio);
```

Với `%f` và `%e`, precision thường chỉ số chữ số sau dấu thập phân. Với `%g`, precision là số chữ số có nghĩa. Nếu không chỉ định precision, conversion số thực dùng độ chính xác mặc định của Formatter; vì vậy nên chỉ rõ precision khi output cần ổn định.

`%e`, `%f` và `%g` hỗ trợ các kiểu số thực như `Float`, `Double` và `BigDecimal`. `%a` dành cho `Float` và `Double`. Không dùng conversion số thực cho một chuỗi số chưa parse.

## 6. Các cờ định dạng số và chuỗi

Cờ nằm giữa argument index và width. Cờ có hiệu lực khác nhau tùy conversion; không phải cờ nào cũng hợp lệ với mọi kiểu.

| Cờ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `-` | Căn trái trong width đã cho | `%-10s` |
| `+` | Luôn hiển thị dấu cho số có dấu, kể cả số dương | `%+d` |
| khoảng trắng | Thêm khoảng trắng trước số dương | `% d` |
| `0` | Đệm số 0 ở bên trái phần số | `%08d` |
| `,` | Thêm dấu phân nhóm hàng nghìn theo locale | `%,d` |
| `(` | Đặt số âm trong ngoặc | `%(d` |
| `#` | Dùng alternate form nếu conversion hỗ trợ | `%#x`, `%#.2f` |
| `<` | Dùng lại argument của specifier trước | `%s / %<s` |

### 6.1. Căn trái và căn phải

Mặc định, giá trị thường được căn phải trong width:

```java
System.out.printf("|%10s|%n", "Java");
System.out.printf("|%-10s|%n", "Java");
```

Kết quả có thể hình dung:

```text
|      Java|
|Java      |
```

Cờ `-` cần có width. Dùng `%-s` là format không hợp lệ vì không có độ rộng để căn trái.

### 6.2. Dấu dương và dấu âm

```java
System.out.printf("%+d%n", 25);  // +25
System.out.printf("% d%n", 25);  //  25
System.out.printf("%+d%n", -25); // -25
System.out.printf("%(d%n", -25); // (25)
```

`+` yêu cầu hiển thị dấu cho cả số dương; cờ khoảng trắng chỉ thêm dấu cách trước số dương. `(` biểu diễn số âm bằng dấu ngoặc thay vì dấu trừ. Các cờ có thể không kết hợp được với nhau; ví dụ `+` và khoảng trắng là hai cách chọn dấu thay thế nhau.

### 6.3. Zero padding

```java
System.out.printf("%08d%n", 42);     // 00000042
System.out.printf("%+08d%n", 42);    // +0000042
System.out.printf("%08.2f%n", 12.3); // 00012.30
```

Zero padding lấp các vị trí còn thiếu để đạt width. Với số có dấu, dấu được đặt trước phần số 0. Không dùng `0` cùng `-`; hai cờ này biểu thị cách căn/padding xung đột.

### 6.4. Grouping separator

Cờ `,` dùng dấu phân nhóm theo locale:

```java
System.out.printf(Locale.US, "%,d%n", 123456789);
System.out.printf(Locale.US, "%,.2f%n", 1234567.89);
```

Với `Locale.US`, kết quả thường là:

```text
123,456,789
1,234,567.89
```

Locale khác có thể dùng dấu phân nhóm và dấu thập phân khác nhau. Đừng giả định dấu phẩy luôn là dấu hàng nghìn.

### 6.5. Alternate form

Cờ `#` yêu cầu cách biểu diễn thay thế khi conversion hỗ trợ:

```java
System.out.printf("%#x%n", 255);   // 0xff
System.out.printf("%#o%n", 8);     // 010
System.out.printf("%#.0f%n", 12.0); // 12.
```

Alternate form không áp dụng cho mọi conversion. Dùng nó khi prefix hệ cơ số hoặc dấu thập phân có ý nghĩa với người đọc.

## 7. Width và precision: hai khái niệm khác nhau

Width là số ký tự tối thiểu của kết quả; precision phụ thuộc conversion:

- Với `%s`, precision là số ký tự tối đa.
- Với `%f` và `%e`, precision là số chữ số sau dấu thập phân.
- Với `%g`, precision là số chữ số có nghĩa.
- Với các conversion số nguyên như `%d`, precision không được hỗ trợ.

Ví dụ:

```java
double price = 123.4567;
String label = "subscription";

System.out.printf("|%10.2f|%n", price);
System.out.printf("|%-12.5s|%n", label);
```

Width không tự cắt số hoặc chuỗi. Nếu giá trị dài hơn width, Formatter vẫn xuất đầy đủ. Muốn giới hạn chuỗi, dùng precision; muốn giới hạn số chữ số, chọn precision đúng conversion.

## 8. Chọn argument theo vị trí và dùng lại argument

Thông thường argument được lấy theo thứ tự xuất hiện:

```java
String.format("%s has %d items", "cache", 12);
```

Có thể chọn argument tường minh bằng chỉ số bắt đầu từ 1:

```java
String.format("%2$s has %1$d items", 12, "cache");
```

Cờ `<` dùng lại argument của format specifier ngay trước:

```java
String.format("%1$s -> %<s", "READY");
// READY -> READY
```

Argument index hữu ích khi một giá trị xuất hiện nhiều lần hoặc khi format cần hỗ trợ dịch thuật, nơi thứ tự từ trong câu có thể thay đổi. Cờ `<` gọn cho việc lặp lại ngay argument trước đó; không dùng nó nếu specifier trước chưa chọn argument hợp lệ.

## 9. Locale và định dạng có tính địa phương

Locale ảnh hưởng cách định dạng số và ngày giờ. Dùng overload nhận `Locale` khi output cần ổn định giữa máy phát triển, server và máy người dùng:

```java
double amount = 12345.67;

String machineStyle = String.format(
        Locale.US, "%,.2f", amount);

String userStyle = String.format(
        Locale.getDefault(), "%,.2f", amount);
```

`Locale.US` phù hợp cho ví dụ output có dấu chấm thập phân và dấu phẩy phân nhóm như định dạng kỹ thuật đã thống nhất. `Locale.getDefault()` phù hợp khi output hướng đến locale mặc định của môi trường chạy; nếu ứng dụng có locale theo từng người dùng, truyền locale của người dùng thay vì phụ thuộc cấu hình máy chủ.

Không dùng chuỗi số đã format theo locale người dùng làm định dạng lưu trữ hoặc giao tiếp máy-máy. Với dữ liệu trao đổi, chọn một format chuẩn được quy định rõ, độc lập locale.

## 10. Định dạng ngày và thời gian

Formatter hỗ trợ nhóm conversion bắt đầu bằng `%t` hoặc `%T`. Sau `t` là hậu tố chỉ thành phần ngày/giờ:

| Hậu tố | Ý nghĩa |
| --- | --- |
| `Y` | Năm có bốn chữ số |
| `y` | Năm hai chữ số |
| `m` | Tháng |
| `d` | Ngày trong tháng |
| `H` | Giờ theo hệ 24 giờ |
| `I` | Giờ theo hệ 12 giờ |
| `M` | Phút |
| `S` | Giây |
| `F` | Ngày theo dạng `yyyy-MM-dd` |
| `T` | Thời gian theo dạng `HH:mm:ss` |

Ví dụ với `Date`:

```java
Date now = new Date();
String timestamp = String.format(
        Locale.US, "%1$tF %1$tT", now);
System.out.println(timestamp);
```

Từ Java 8, Formatter cũng hỗ trợ các kiểu `java.time` triển khai `TemporalAccessor`, chẳng hạn `LocalDate`, `LocalTime` và `LocalDateTime`:

```java
LocalDateTime createdAt = LocalDateTime.of(2026, 12, 5, 9, 30);
String timestamp = String.format(
        Locale.US, "%1$tF %1$tT", createdAt);
```

Nhóm date/time cần argument có kiểu được hỗ trợ. Truyền một chuỗi tùy ý cho `%tF` không làm Formatter tự parse chuỗi thành ngày.

## 11. Ký tự phần trăm và xuống dòng

Hai conversion đặc biệt không lấy argument:

- `%%` xuất ra ký tự `%`.
- `%n` xuất line separator phù hợp với nền tảng hiện tại.

Ví dụ:

```java
System.out.printf("Progress: %d%%%n", 75);
```

Kết quả hiển thị `Progress: 75%` rồi xuống dòng. Dùng `%n` khi tạo output văn bản đa nền tảng; `\n` là ký tự line feed cố định và không phải lúc nào cũng là line separator của hệ điều hành.

## 12. Dùng Formatter nhiều lần

`Formatter` có thể ghi vào một `Appendable`, chẳng hạn `StringBuilder`, qua nhiều lần gọi `format()`:

```java
StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.US);

formatter.format("%-12s %8s%n", "Metric", "Value");
formatter.format("%-12s %8d%n", "requests", 1250);
formatter.format("%-12s %8.2f%n", "latency-ms", 18.75);

String report = output.toString();
formatter.close();
```

Nếu chỉ cần một chuỗi, `String.format()` đơn giản hơn. Nếu xây báo cáo theo nhiều dòng hoặc nhiều phần, một Formatter trên `StringBuilder` giúp gom output. `Formatter` không được thiết kế để nhiều thread gọi đồng thời; tạo formatter riêng cho từng thread hoặc bảo vệ việc sử dụng bằng cơ chế đồng bộ.

Khi Formatter bọc một đích output có thể đóng, hãy quản lý vòng đời của Formatter và đích đó rõ ràng. Đóng Formatter có thể đóng đích underlying nếu đích hỗ trợ `Closeable`.

## 13. Lỗi định dạng thường gặp

Formatter kiểm tra format string và kiểu argument khi chạy. Một số lỗi thường thấy:

| Exception | Nguyên nhân thường gặp | Ví dụ |
| --- | --- | --- |
| `MissingFormatArgumentException` | Thiếu argument cho specifier | `String.format("%s %d", "x")` |
| `IllegalFormatConversionException` | Conversion không tương thích kiểu | `String.format("%d", 2.5)` |
| `UnknownFormatConversionException` | Conversion không được hỗ trợ hoặc format viết sai | `%q` |
| `MissingFormatWidthException` | Cờ cần width nhưng không có width | `%-s` |
| `DuplicateFormatFlagsException` | Lặp một cờ không được phép | `String.format("%--10s", "x")` |
| `IllegalFormatPrecisionException` | Precision không được conversion hỗ trợ | `String.format("%.2d", 7)` |

Hãy kiểm tra format string trong code và thêm test cho những mẫu format quan trọng. Với format được tạo động, cần kiểm soát conversion và số lượng argument trước khi gọi Formatter.

### 13.1. Một số lỗi logic dù format vẫn chạy

- Dùng `%b` để parse chuỗi `"true"`/`"false"`; `%b` chỉ kiểm tra giá trị boolean hoặc null.
- Dùng `%d` cho `double`; cần chọn `%f`, `%e` hoặc `%g` và quyết định precision.
- Nghĩ width sẽ cắt chuỗi; width chỉ là độ rộng tối thiểu.
- Quên `%%` khi muốn in dấu phần trăm.
- Dùng locale mặc định cho file dữ liệu cần format ổn định.
- Dùng lại một `Formatter` từ nhiều thread mà không đồng bộ.

## 14. An toàn và hiệu năng

Format string là dữ liệu điều khiển cách các argument được đưa vào output. Không nhận format string tùy ý từ người dùng rồi truyền cùng các argument nhạy cảm vào `String.format()`; format có thể chọn lại argument theo index hoặc in nội dung mà ứng dụng không định hiển thị.

Không đưa password, token, secret hoặc dữ liệu cá nhân vào format chỉ vì output đang là log nội bộ. Dùng logger có cấu trúc và chính sách che dữ liệu nhạy cảm nếu hệ thống cần log.

`String.format()` tạo formatter và chuỗi kết quả mới. Với tác vụ format ít, tính dễ đọc thường quan trọng hơn tối ưu vi mô. Trong vòng lặp rất nóng, đo trước khi thay bằng nối chuỗi hoặc formatter tái sử dụng; không chia sẻ một Formatter mutable giữa các thread.

## 15. Ví dụ tổng hợp: báo cáo request

Ví dụ kết hợp argument index, flags, width, precision, grouping và locale:

```java
import java.util.Locale;

public class RequestReport {
    public static void main(String[] args) {
        String service = "payment";
        int requests = 1234567;
        int failures = 42;
        double averageLatency = 18.756;
        double successRate = 99.9966;

        String report = String.format(
                Locale.US,
                "Service: %1$-12s%n"
              + "Requests: %2$,12d%n"
              + "Failures: %3$+08d%n"
              + "Avg latency: %4$8.2f ms%n"
              + "Success: %5$7.3f%%%n",
                service,
                requests,
                failures,
                averageLatency,
                successRate);

        System.out.print(report);
    }
}
```

Trong format:

- `%1$-12s` căn trái tên service trong 12 ký tự.
- `%2$,12d` căn phải bộ đếm và thêm dấu phân nhóm theo locale.
- `%3$+08d` hiển thị dấu và zero padding trong width 8.
- `%4$8.2f` hiển thị latency với hai chữ số thập phân.
- `%5$7.3f%%` hiển thị tỷ lệ với ba chữ số thập phân rồi in ký tự `%`.

## 16. Bài tập thực hành

### Bài 1 — Căn cột chuỗi

Viết format để hiển thị chuỗi trong width 10, căn trái.

**Đáp án:** `%-10s`.

### Bài 2 — Hai chữ số thập phân

Một giá trị `double` là `12.345`. Muốn hiển thị hai chữ số sau dấu thập phân, dùng conversion nào?

**Đáp án:** `%.2f`; kết quả được làm tròn theo quy tắc định dạng thành `12.35`.

### Bài 3 — Số nguyên có dấu và zero padding

Muốn hiển thị số dương 42 với dấu `+`, tổng width 8 và đệm số 0, dùng format nào?

**Đáp án:** `%+08d`, kết quả `+0000042`.

### Bài 4 — Dùng lại argument

Muốn in cùng một chuỗi hai lần mà không truyền argument hai lần, dùng cờ nào?

**Đáp án:** cờ `<`, ví dụ `%1$s / %<s`.

### Bài 5 — Locale

Một báo cáo cần luôn dùng dấu chấm thập phân và dấu phẩy phân nhóm, không phụ thuộc máy chạy. Cần làm gì?

**Đáp án:** truyền locale tường minh, ví dụ `String.format(Locale.US, "%,.2f", value)`.

### Bài 6 — Percent và newline

Muốn in `75%` rồi xuống dòng trên mọi nền tảng, format nào phù hợp?

**Đáp án:** `%d%%%n` với argument `75`; `%%` in dấu phần trăm và `%n` in line separator của nền tảng.

## Ghi nhớ

- Format specifier có dạng `%[argument_index$][flags][width][.precision]conversion`.
- `%s`, `%b`, `%h`, `%c` dành cho chuỗi/giá trị tổng quát; `%d`, `%o`, `%x` cho số nguyên; `%f`, `%e`, `%g`, `%a` cho số thực.
- `-`, `+`, khoảng trắng, `0`, `,`, `(`, `#` và `<` điều khiển căn lề, dấu, padding, grouping, alternate form và dùng lại argument.
- Width là độ rộng tối thiểu; precision có ý nghĩa khác nhau theo conversion và có thể giới hạn chuỗi hoặc số chữ số.
- Dùng argument index từ 1 khi cần chọn vị trí rõ ràng; dùng `<` để tái sử dụng argument ngay trước.
- Truyền `Locale` tường minh khi output phải ổn định hoặc theo locale người dùng.
- `%t`/`%T` định dạng ngày giờ; Java 8+ hỗ trợ các kiểu `java.time` triển khai `TemporalAccessor`.
- `%%` in dấu phần trăm và `%n` in line separator của nền tảng.
- Formatter không thread-safe; không chia sẻ một instance mutable giữa nhiều thread nếu không đồng bộ.
- Kiểm tra kiểu argument, format string và dữ liệu nhạy cảm; lỗi format thường xuất hiện lúc chạy.
