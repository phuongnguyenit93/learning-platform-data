# Định dạng số nguyên, số thực và BigDecimal

## 1. Vì sao cần định dạng số?

Giá trị số trong chương trình thường cần được chuyển thành chuỗi để hiển thị, ghi log, xuất báo cáo hoặc tạo thông điệp. Cùng một giá trị có thể cần cách biểu diễn khác nhau tùy mục đích:

- Số nguyên có thể cần dấu phân nhóm hàng nghìn hoặc độ rộng cố định.
- Số thực có thể cần số chữ số sau dấu thập phân, dạng khoa học hoặc số chữ số có nghĩa.
- `BigDecimal` cần giữ ngữ nghĩa thập phân rõ ràng, đặc biệt với số tiền và dữ liệu nghiệp vụ.
- Chuỗi hiển thị cho người dùng cần tuân theo quy ước locale về dấu thập phân và dấu phân nhóm.

Java cung cấp `Formatter`, `String.format()` và `printf()` để định dạng dữ liệu theo format string. Các API này được đưa vào từ Java 5 và vẫn được sử dụng trong Java hiện đại.

Định dạng chỉ tạo ra biểu diễn văn bản. Nó không thay đổi giá trị số gốc và không thay thế quy tắc tính toán, làm tròn hoặc lưu trữ dữ liệu.

## 2. Formatter, String.format và printf

Ba cách sử dụng thường gặp:

| API | Kết quả | Khi nên dùng |
| --- | --- | --- |
| `String.format(...)` | Trả về String | Tạo chuỗi đã định dạng để lưu, log hoặc truyền tiếp |
| `System.out.printf(...)` | Ghi trực tiếp ra PrintStream | In thông tin ra console |
| `Formatter` | Ghi vào Appendable hoặc đích output khác | Cần nhiều lần format vào cùng một đích |

Ví dụ:

~~~java
String message = String.format("Total: %,.2f", 1234567.5);
System.out.printf("Total: %,.2f%n", 1234567.5);
~~~

Cả hai dùng cùng cú pháp format conversion. `printf` là cách ghi trực tiếp, còn `String.format` tạo chuỗi.

Nếu không truyền Locale tường minh, các overload thông thường dùng locale mặc định của JVM. Với output cần ổn định giữa các máy, hãy chỉ định locale rõ ràng.

Các đoạn mã ngắn trong bài là snippet để tập trung vào conversion và kết quả. Khi ghép thành lớp Java hoàn chỉnh, thêm import cho các kiểu được dùng, thường gồm `java.util.Locale`, `java.math.BigDecimal`, `java.math.BigInteger` và `java.math.RoundingMode`.

## 3. Cấu trúc format specifier

Một format specifier có dạng tổng quát:

~~~text
%[argument_index$][flags][width][.precision]conversion
~~~

Ý nghĩa:

- `%`: bắt đầu một format specifier.
- `argument_index$`: chọn đối số theo vị trí, bắt đầu từ 1.
- `flags`: điều khiển dấu, căn lề, phân nhóm hoặc padding.
- `width`: độ rộng tối thiểu của trường kết quả.
- `.precision`: độ chính xác hoặc số chữ số cần hiển thị tùy conversion.
- `conversion`: loại dữ liệu cần định dạng, ví dụ `d`, `f`, `e`, `g`.

Ví dụ:

~~~java
System.out.printf(Locale.US, "ID=%1$08d, amount=%2$,.2f%n",
        42, 12345.678);
~~~

Kết quả:

~~~text
ID=00000042, amount=12,345.68
~~~

Argument index giúp dùng lại hoặc sắp xếp đối số mà không phụ thuộc thứ tự tuần tự. Width là độ rộng tối thiểu; nếu dữ liệu dài hơn width, Formatter vẫn in toàn bộ dữ liệu chứ không cắt bớt.

## 4. Định dạng số nguyên với %d

Conversion `d` dùng cho số nguyên thập phân. Các kiểu thường dùng gồm `byte`, `short`, `int`, `long` và wrapper tương ứng; `BigInteger` cũng được hỗ trợ.

~~~java
System.out.printf("int=%d, long=%d%n", 125, 9000000000L);
System.out.printf("big=%d%n", new BigInteger("12345678901234567890"));
~~~

Không dùng `%d` trực tiếp cho `BigDecimal`. Nếu nghiệp vụ yêu cầu lấy phần nguyên chính xác và không cho phép mất phần thập phân, có thể chuyển bằng `toBigIntegerExact()`; phương thức sẽ ném ArithmeticException nếu giá trị có phần lẻ khác 0.

~~~java
import java.math.BigDecimal;
import java.math.BigInteger;

BigDecimal quantity = new BigDecimal("125.00");
BigInteger whole = quantity.toBigIntegerExact();

System.out.printf("quantity=%d%n", whole);
~~~

Nếu cần cắt hoặc làm tròn phần thập phân trước khi chuyển, hãy thực hiện rõ ràng theo quy tắc nghiệp vụ thay vì ép kiểu hoặc định dạng để che giấu phần lẻ.

## 5. Định dạng số nguyên với width và flags

Một số flag hữu ích:

| Flag | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `+` | Luôn hiển thị dấu cộng hoặc trừ | `%+d` |
| khoảng trắng | Thêm khoảng trắng trước số dương | `% d` |
| `0` | Đệm số 0 ở bên trái | `%08d` |
| `-` | Căn trái trong width đã cho | `%-8d` |
| `,` | Dùng dấu phân nhóm theo locale | `%,d` |
| `(` | Đặt số âm trong ngoặc | `%(d` |

Ví dụ:

~~~java
System.out.printf(Locale.US, "%+d%n", 42);
System.out.printf(Locale.US, "%08d%n", 42);
System.out.printf(Locale.US, "%-8d|%n", 42);
System.out.printf(Locale.US, "%,d%n", 123456789);
System.out.printf(Locale.US, "%(d%n", -42);
~~~

Một số flag không thể kết hợp tùy ý. Ví dụ `+` và khoảng trắng biểu diễn hai cách chọn dấu khác nhau; `-` và `0` có ý nghĩa padding xung đột. Format không hợp lệ có thể ném exception lúc chạy.

Width không phải giới hạn độ dài. Nếu cần cắt chuỗi hoặc giới hạn dữ liệu, xử lý riêng trước khi format.

## 6. Định dạng số thực với %f

Conversion `f` hiển thị dạng thập phân cố định. Precision chỉ số chữ số sau dấu thập phân; nếu bỏ precision, Formatter mặc định dùng sáu chữ số sau dấu thập phân cho conversion này.

~~~java
double price = 19.5;

System.out.printf(Locale.US, "%f%n", price);
System.out.printf(Locale.US, "%.2f%n", price);
System.out.printf(Locale.US, "%10.2f%n", price);
System.out.printf(Locale.US, "%,.2f%n", 1234567.891);
~~~

Kết quả minh họa:

~~~text
19.500000
19.50
     19.50
1,234,567.89
~~~

`%.2f` yêu cầu hiển thị hai chữ số sau dấu thập phân. Formatter có thể làm tròn phần biểu diễn được in; giá trị double hoặc BigDecimal gốc không bị thay đổi.

Đừng dùng việc in hai chữ số để giả định dữ liệu đã được làm tròn và lưu theo hai chữ số. Nếu nghiệp vụ yêu cầu scale cố định, hãy chuẩn hóa giá trị riêng trước khi định dạng.

## 7. Dạng khoa học với %e

Conversion `e` biểu diễn số theo dạng khoa học với phần mũ:

~~~java
double distance = 125000000.0;

System.out.printf(Locale.US, "%e%n", distance);
System.out.printf(Locale.US, "%.3e%n", distance);
~~~

Kết quả minh họa:

~~~text
1.250000e+08
1.250e+08
~~~

Dạng khoa học hữu ích khi số rất lớn hoặc rất nhỏ, hoặc khi muốn nhấn mạnh số chữ số có nghĩa thay vì số vị trí thập phân cố định.

Với dữ liệu cần hiển thị như số thập phân thông thường, `%f` dễ đọc hơn. Với dữ liệu kỹ thuật hoặc đo lường, `%e` có thể làm độ lớn và độ chính xác dễ nhận biết hơn.

## 8. Dạng tổng quát với %g

Conversion `g` chọn cách biểu diễn thập phân hoặc khoa học tùy độ lớn và precision. Precision của `g` biểu diễn số chữ số có nghĩa, không phải số chữ số sau dấu thập phân.

~~~java
double measurement = 12345.6789;

System.out.printf(Locale.US, "%.5g%n", measurement);
System.out.printf(Locale.US, "%.3g%n", measurement);
~~~

Dùng `%g` khi muốn giới hạn số chữ số có nghĩa mà không cố định số vị trí thập phân. Cách chọn giữa dạng thường và dạng khoa học phụ thuộc quy tắc conversion.

Không nhầm `%.3g` với `%.3f`: cái đầu giới hạn chữ số có nghĩa; cái sau hiển thị ba chữ số sau dấu thập phân.

## 9. Locale ảnh hưởng đến dấu thập phân và phân nhóm

Định dạng số phụ thuộc locale. Ví dụ cùng số 12345.67 có thể được biểu diễn với dấu phân nhóm và dấu thập phân khác nhau.

~~~java
double amount = 12345.67;

System.out.printf(Locale.US, "%,.2f%n", amount);
System.out.printf(Locale.GERMANY, "%,.2f%n", amount);
~~~

Kết quả minh họa:

~~~text
12,345.67
12.345,67
~~~

Các khác biệt thường gặp:

- Dấu thập phân có thể là dấu chấm hoặc dấu phẩy.
- Dấu phân nhóm hàng nghìn có thể thay đổi.
- Một số quy ước về dấu và cách hiển thị phụ thuộc locale.

Với giao diện cho người dùng, dùng locale phù hợp với ngôn ngữ/khu vực của người dùng. Với log, file trao đổi hoặc output cần ổn định, truyền locale tường minh như `Locale.US` để không phụ thuộc cấu hình máy chạy.

Không nên tạo dữ liệu máy đọc được bằng cách dùng locale mặc định của máy người dùng. Output có dấu thập phân thay đổi có thể gây lỗi khi hệ thống khác phân tích chuỗi.

## 10. Truyền Locale tường minh

Các overload của `String.format`, `Formatter.format` và `PrintStream.printf` cho phép truyền Locale:

~~~java
String us = String.format(Locale.US, "%,.2f", 12345.67);
String germany = String.format(Locale.GERMANY, "%,.2f", 12345.67);

System.out.println(us);
System.out.println(germany);
~~~

Nếu bỏ Locale, ứng dụng sử dụng locale mặc định. Điều này có thể khiến cùng một mã tạo output khác nhau giữa máy phát triển, máy chủ và môi trường production.

Nên truyền Locale ngay tại điểm format nếu output có yêu cầu cụ thể. Đừng thay đổi default locale toàn JVM chỉ để định dạng một chuỗi vì có thể ảnh hưởng các phần khác của ứng dụng.

## 11. BigDecimal: biểu diễn thập phân chính xác

`BigDecimal` biểu diễn số thập phân bằng unscaled value và scale. Nó phù hợp cho tính toán thập phân cần kiểm soát độ chính xác, ví dụ tiền tệ, tỷ lệ hoặc số liệu nghiệp vụ.

Nên tạo BigDecimal từ chuỗi khi cần biểu diễn chính xác một literal thập phân:

~~~java
BigDecimal price = new BigDecimal("19.99");
BigDecimal taxRate = new BigDecimal("0.08");
~~~

Tránh dùng constructor `new BigDecimal(double)` cho literal tiền hoặc thập phân cần chính xác:

~~~java
BigDecimal unsafe = new BigDecimal(0.1);
BigDecimal preferred = new BigDecimal("0.1");
~~~

Giá trị double được lưu theo dạng nhị phân; nhiều phân số thập phân không có biểu diễn nhị phân hữu hạn. Constructor nhận double chuyển giá trị nhị phân đó sang BigDecimal, có thể tạo ra nhiều chữ số bất ngờ.

`BigDecimal.valueOf(double)` thường dễ dự đoán hơn constructor double vì dùng biểu diễn thập phân chuẩn của double, nhưng khi dữ liệu nghiệp vụ bắt đầu từ chuỗi hoặc nguồn decimal, dùng chuỗi vẫn rõ ràng nhất.

## 12. Scale và precision của BigDecimal

Hai khái niệm cần phân biệt:

- **Scale:** số chữ số nằm bên phải dấu thập phân theo biểu diễn BigDecimal.
- **Precision:** tổng số chữ số của unscaled value.

~~~java
BigDecimal a = new BigDecimal("12.30");
BigDecimal b = new BigDecimal("12.3");

System.out.println(a.scale());     // 2
System.out.println(b.scale());     // 1
System.out.println(a.precision()); // 4
System.out.println(b.precision()); // 3
~~~

Hai giá trị có thể so sánh bằng nhau về mặt số học nhưng khác scale. `BigDecimal.equals()` xét cả giá trị và scale; `compareTo()` so sánh giá trị số học.

Điều này ảnh hưởng đến kiểm thử và logic nghiệp vụ. Nếu chỉ quan tâm giá trị số học, dùng `compareTo()` để so sánh; nếu scale là một phần của hợp đồng dữ liệu, giữ và kiểm tra scale rõ ràng.

## 13. Định dạng BigDecimal bằng %f, %e và %g

Formatter hỗ trợ BigDecimal cho các conversion số thực như `f`, `e` và `g`.

~~~java
BigDecimal amount = new BigDecimal("12345.6789");

System.out.printf(Locale.US, "%,.2f%n", amount);
System.out.printf(Locale.US, "%.4e%n", amount);
System.out.printf(Locale.US, "%.6g%n", amount);
~~~

- `%,.2f`: dạng thập phân cố định, có phân nhóm và hai chữ số sau dấu thập phân.
- `%.4e`: dạng khoa học với bốn chữ số sau dấu thập phân.
- `%.6g`: dạng tổng quát với sáu chữ số có nghĩa.

Định dạng có precision giới hạn có thể làm tròn phần hiển thị. Nó không sửa scale hoặc nội dung của object BigDecimal ban đầu.

`%d` không phải conversion dành cho BigDecimal. Nếu cần biểu diễn số nguyên, hãy xác định rõ có được phép loại bỏ phần lẻ hay không rồi chuyển bằng phương thức thích hợp.

## 14. Làm tròn nghiệp vụ bằng setScale

Khi số chữ số thập phân là quy tắc nghiệp vụ, hãy làm tròn bằng BigDecimal trước khi format. `setScale` trả về một BigDecimal mới vì BigDecimal immutable.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

BigDecimal raw = new BigDecimal("19.995");

BigDecimal halfUp = raw.setScale(2, RoundingMode.HALF_UP);
BigDecimal halfEven = raw.setScale(2, RoundingMode.HALF_EVEN);

System.out.println(halfUp.toPlainString());
System.out.println(halfEven.toPlainString());
~~~

Các chế độ thường gặp:

| RoundingMode | Ý nghĩa khái quát |
| --- | --- |
| `UP` | Làm tròn ra xa 0 khi cần bỏ chữ số |
| `DOWN` | Cắt về phía 0 |
| `CEILING` | Làm tròn về dương vô cùng |
| `FLOOR` | Làm tròn về âm vô cùng |
| `HALF_UP` | Trường hợp đúng giữa thì làm tròn ra xa 0 |
| `HALF_DOWN` | Trường hợp đúng giữa thì làm tròn về 0 |
| `HALF_EVEN` | Trường hợp đúng giữa thì chọn chữ số cuối chẵn |
| `UNNECESSARY` | Không cho phép làm tròn; cần làm tròn sẽ ném ArithmeticException |

Chính sách làm tròn phải do nghiệp vụ quy định. Không mặc định mọi số tiền đều dùng HALF_UP hoặc HALF_EVEN.

Sau khi đã chuẩn hóa scale, dùng Formatter để tạo chuỗi:

~~~java
BigDecimal payable = raw.setScale(2, RoundingMode.HALF_UP);
String text = String.format(Locale.US, "%,.2f", payable);
~~~

Như vậy, bước tính toán và bước trình bày được tách biệt, dễ kiểm thử và dễ thay đổi.

## 15. BigDecimal.toPlainString và Formatter khác nhau

`BigDecimal.toString()` có thể dùng ký pháp số mũ tùy precision và scale. `toPlainString()` luôn trả biểu diễn thập phân không dùng exponent.

~~~java
BigDecimal value = new BigDecimal("1E+6");

System.out.println(value.toString());
System.out.println(value.toPlainString());
~~~

Dùng `toPlainString()` khi cần biểu diễn decimal đầy đủ theo dạng thường và không cần locale hoặc nhóm hàng nghìn.

Dùng Formatter khi cần width, grouping, precision, dấu hoặc locale. Hai công cụ có mục tiêu khác nhau:

- `toPlainString()`: biểu diễn plain của BigDecimal.
- `String.format()`/Formatter: định dạng trình bày theo quy tắc format string.

Không dùng chuỗi đã format làm nguồn tính toán tiếp theo. Giữ BigDecimal làm dữ liệu số và chỉ chuyển thành String ở ranh giới hiển thị hoặc xuất dữ liệu.

## 16. Phân nhóm, padding và dấu cho BigDecimal

Các flag dùng với conversion số thực cũng hữu ích cho BigDecimal:

~~~java
import java.math.BigDecimal;

BigDecimal amount = new BigDecimal("-1234567.8");

System.out.printf(Locale.US, "%,.2f%n", amount);
System.out.printf(Locale.US, "%+,.2f%n", amount);
System.out.printf(Locale.US, "%(,.2f%n", amount);
System.out.printf(Locale.US, "%015,.2f%n", amount);
~~~

Kết quả định dạng phụ thuộc locale và width. Dùng grouping khi người đọc cần phân biệt hàng nghìn; dùng dấu cộng khi cần hiển thị dấu cho cả số dương; dùng ngoặc nếu quy ước báo cáo yêu cầu số âm trong ngoặc.

Không dùng zero-padding như một quy tắc nghiệp vụ. Padding chỉ thay đổi chuỗi hiển thị, không thay đổi giá trị hoặc scale.

## 17. Argument index, reuse và literal

Format string có thể tham chiếu đối số theo vị trí:

~~~java
String line = String.format(
        Locale.US,
        "amount=%1$,.2f, amount-again=%1$.2f, count=%2$d",
        new BigDecimal("1250.50"),
        3
);
~~~

Argument index bắt đầu từ 1. Cách này hữu ích khi một giá trị xuất hiện nhiều lần trong cùng chuỗi.

Hai ký hiệu đặc biệt:

- `%%`: in ra ký tự phần trăm literal.
- `%n`: xuống dòng theo quy ước nền tảng.

~~~java
System.out.printf(Locale.US, "Progress: %d%%%n", 75);
~~~

Kết quả là `Progress: 75%` và một newline. `%%` không nhận đối số; `%n` cũng không nhận đối số.

Nếu cần định dạng giá trị tỷ lệ như 0.75 thành 75%, hãy nhân theo quy tắc nghiệp vụ rồi format số và thêm dấu phần trăm, hoặc dùng NumberFormat percent khi cần quy ước locale đầy đủ. Đừng nhầm ký hiệu literal `%%` với phép chuyển đổi tự động tỷ lệ.

## 18. Formatter ghi vào Appendable

Có thể tạo Formatter để ghi nhiều giá trị vào cùng StringBuilder:

~~~java
import java.math.BigDecimal;
import java.util.Formatter;
import java.util.Locale;

StringBuilder output = new StringBuilder();
Formatter formatter = new Formatter(output, Locale.US);

formatter.format("count=%d%n", 12);
formatter.format("amount=%,.2f%n", new BigDecimal("1234.50"));

String result = output.toString();
formatter.close();
~~~

Formatter hỗ trợ ghi vào các đích Appendable như StringBuilder. Khi bọc file hoặc stream, cần quản lý vòng đời và đóng Formatter đúng lúc; đóng Formatter có thể đóng đích output nếu đích đó là resource có thể đóng.

Không chia sẻ cùng một Formatter mutable giữa nhiều thread nếu không có đồng bộ bên ngoài. Mỗi luồng hoặc mỗi thao tác nên có formatter riêng, hoặc bảo vệ việc dùng chung bằng khóa.

Với nhu cầu đơn giản, `String.format` thường ngắn gọn hơn và tránh phải quản lý một Formatter dùng chung.

## 19. Lỗi định dạng thường gặp

Format string được kiểm tra khi chạy, vì vậy sai conversion hoặc sai kiểu đối số có thể ném exception.

| Lỗi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Sai kiểu với conversion | `"%d", new BigDecimal("10")` | Dùng conversion phù hợp như `%f` hoặc chuyển kiểu có chủ đích |
| Thiếu đối số | `"%d %f", 10` | Truyền đủ đối số |
| Conversion không hợp lệ | `"%q"` | Dùng conversion được Formatter hỗ trợ |
| Precision không hợp lệ | Dùng precision với conversion không cho phép | Kiểm tra quy tắc conversion |
| Flag không tương thích | Kết hợp flag không được hỗ trợ | Chỉ dùng tổ hợp flag hợp lệ |
| Locale ngoài dự kiến | Dùng default locale trong output máy đọc | Truyền Locale tường minh |
| Làm tròn chỉ ở bước format | Giá trị tính toán vẫn giữ precision khác | Chuẩn hóa BigDecimal bằng setScale trước |
| Dùng double cho số tiền | Có thể mang sai số nhị phân | Dùng BigDecimal từ chuỗi hoặc nguồn decimal |

Các exception có thể gặp gồm `IllegalFormatConversionException`, `MissingFormatArgumentException`, `UnknownFormatConversionException`, `IllegalFormatPrecisionException` và `FormatFlagsConversionMismatchException`.

Không nên bắt chung mọi RuntimeException rồi bỏ qua lỗi format. Format string thường là một phần của code; hãy kiểm tra và kiểm thử chuỗi format cùng kiểu dữ liệu tương ứng.

## 20. Chọn công cụ theo mục đích

| Nhu cầu | Công cụ phù hợp |
| --- | --- |
| In số nguyên hoặc số thực với width/precision | Formatter, printf |
| Tạo chuỗi định dạng | String.format |
| Định dạng số với locale cụ thể | String.format(Locale, ...), printf(Locale, ...) |
| Giữ giá trị decimal chính xác | BigDecimal |
| Chuẩn hóa số chữ số thập phân theo nghiệp vụ | BigDecimal.setScale và RoundingMode |
| Lấy chuỗi BigDecimal không có exponent | BigDecimal.toPlainString |
| Định dạng tiền tệ hoặc phần trăm theo locale | NumberFormat |
| Phân tích chuỗi số theo locale | NumberFormat/DecimalFormat với ParsePosition hoặc parse |

Formatter là công cụ trình bày linh hoạt, nhưng không thay thế BigDecimal cho tính toán thập phân, cũng không thay thế NumberFormat cho các quy tắc tiền tệ/percent theo locale phức tạp.

Tách ba trách nhiệm: kiểu số dùng để tính, quy tắc rounding dùng để xác định giá trị nghiệp vụ, formatter dùng để trình bày.

## 21. Bài tập thực hành

**Bài tập 1 — Format số nguyên.** In một int, long và BigInteger với `%d`, width, zero-padding và grouping. Giải thích vì sao width là độ rộng tối thiểu.

**Bài tập 2 — So sánh f/e/g.** Dùng cùng một double với `%.2f`, `%.3e` và `%.5g`. Mô tả khác biệt giữa số chữ số sau dấu thập phân và số chữ số có nghĩa.

**Bài tập 3 — Locale.** Định dạng 1234567.89 bằng Locale.US và Locale.GERMANY. Xác minh dấu thập phân và grouping khác nhau.

**Bài tập 4 — BigDecimal source.** So sánh `new BigDecimal(0.1)`, `BigDecimal.valueOf(0.1)` và `new BigDecimal("0.1")`. Giải thích cách chọn nguồn tạo giá trị decimal.

**Bài tập 5 — Scale và precision.** So sánh BigDecimal "12.30" với "12.3" bằng equals và compareTo. Ghi lại scale/precision của mỗi giá trị.

**Bài tập 6 — Rounding nghiệp vụ.** Dùng setScale với HALF_UP, HALF_EVEN, DOWN và UNNECESSARY trên các giá trị nằm đúng giữa hai mức scale. Xác định kết quả và trường hợp ném exception.

**Bài tập 7 — Format BigDecimal.** Định dạng một số tiền bằng `%,.2f`, sau đó chuẩn hóa bằng setScale trước khi format. Giải thích vì sao hai bước có trách nhiệm khác nhau.

**Bài tập 8 — Kiểm thử format string.** Tạo các trường hợp sai kiểu, thiếu argument, sai conversion và flag không hợp lệ. Xác định exception tương ứng và sửa format.

**Bài tập 9 — Chọn API.** Với log máy đọc, giao diện người dùng, số tiền và chuỗi decimal không exponent, chọn Locale tường minh, Formatter, NumberFormat hoặc BigDecimal.toPlainString phù hợp.

## 22. Ghi nhớ

- `Formatter`, `String.format()` và `printf()` là các API Java 5 vẫn còn áp dụng để tạo biểu diễn văn bản cho số.
- Format specifier có cấu trúc argument index, flags, width, precision và conversion.
- `%d` dành cho số nguyên; `%f`, `%e`, `%g` dùng cho số thực và BigDecimal theo hợp đồng conversion.
- Width là độ rộng tối thiểu; precision mang ý nghĩa khác nhau giữa conversion, chẳng hạn chữ số sau dấu thập phân với `f` và chữ số có nghĩa với `g`.
- Locale ảnh hưởng dấu thập phân và phân nhóm; truyền Locale tường minh cho output cần ổn định.
- BigDecimal nên được tạo từ chuỗi khi cần biểu diễn decimal chính xác; tránh constructor double cho literal nghiệp vụ.
- Scale và precision là hai khái niệm khác nhau; equals xét cả scale, compareTo so sánh giá trị số học.
- Formatter chỉ định dạng phần biểu diễn; dùng setScale và RoundingMode để thực hiện quy tắc làm tròn nghiệp vụ.
- BigDecimal immutable; setScale trả object mới. toPlainString không dùng exponent, còn Formatter hỗ trợ locale, width, precision và grouping.
- Chọn NumberFormat cho tiền tệ/phần trăm theo locale và Formatter cho format string tổng quát.

