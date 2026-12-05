# Locale và dấu phân cách số

## 1. Bối cảnh và mục tiêu

Cùng một giá trị số có thể được hiển thị khác nhau theo ngôn ngữ và khu vực. Có locale dùng dấu phẩy làm dấu thập phân và dấu chấm để nhóm hàng nghìn; locale khác dùng dấu chấm thập phân và dấu phẩy nhóm hàng nghìn. Nếu ứng dụng tự ghép chuỗi hoặc mặc định một kiểu dấu phân cách, con số có thể khó đọc hoặc bị hiểu sai.

Java cung cấp `Locale`, `Formatter`, `printf`, `NumberFormat`, `DecimalFormat` và `DecimalFormatSymbols` để định dạng số theo quy ước khu vực. `Formatter` và `printf` được đưa vào Java 5; các API định dạng số theo locale đã tồn tại trước đó và vẫn được dùng trong Java hiện đại.

Trong module Java 5, trọng tâm là những API và nguyên tắc còn áp dụng: truyền `Locale` tường minh, dùng dấu nhóm và dấu thập phân đúng locale, phân biệt định dạng hiển thị với dữ liệu trao đổi, và không chia sẻ formatter mutable giữa nhiều luồng nếu chưa đồng bộ.

Sau bài học, bạn có thể:

- Giải thích vai trò của `Locale` trong định dạng số.
- Dùng `printf` và `String.format` với locale cụ thể.
- Dùng `NumberFormat` và `DecimalFormat` cho số, tiền tệ và phần trăm.
- Đọc số theo locale và kiểm tra toàn bộ chuỗi đầu vào đã được phân tích.
- Tránh lỗi do default locale, làm tròn, phân cách nhóm và dùng chung formatter giữa các thread.

## 2. Locale quyết định quy ước hiển thị

`Locale` biểu diễn ngôn ngữ và khu vực, ví dụ:

~~~java
import java.util.Locale;

Locale us = Locale.US;
Locale germany = Locale.GERMANY;
Locale france = Locale.FRANCE;
Locale vietnam = new Locale("vi", "VN");
~~~

Locale không chỉ là tên ngôn ngữ. Cùng một ngôn ngữ có thể có quy ước số khác nhau theo quốc gia hoặc khu vực. Khi định dạng cho người dùng, hãy lấy locale từ cấu hình người dùng hoặc ngữ cảnh giao diện thay vì tự suy ra chỉ từ ngôn ngữ.

Ví dụ với cùng giá trị 1234567.89:

| Locale | Quy ước thường gặp | Ví dụ minh họa |
| --- | --- | --- |
| `Locale.US` | Dấu phẩy nhóm hàng nghìn, dấu chấm thập phân. | 1,234,567.89 |
| `Locale.GERMANY` | Dấu chấm nhóm hàng nghìn, dấu phẩy thập phân. | 1.234.567,89 |
| `Locale.FRANCE` | Dấu phẩy thập phân, dấu cách đặc biệt để nhóm hàng nghìn. | 1 234 567,89 |
| `vi_VN` | Quy ước phụ thuộc dữ liệu locale của JDK đang chạy. | Kiểm tra bằng API thay vì tự giả định ký tự. |

Các ví dụ chỉ minh họa quy ước. Ký tự nhóm hàng nghìn có thể là non-breaking space hoặc narrow no-break space; dữ liệu locale cũng có thể thay đổi theo phiên bản JDK/CLDR. Không nên so sánh chuỗi đã format bằng một literal có dấu cách thông thường nếu chưa chuẩn hóa đúng quy tắc.

## 3. Định dạng số với printf và Formatter

`System.out.printf` là cách gọi tiện dụng của cơ chế `Formatter`. Có thể truyền locale trực tiếp:

~~~java
import java.util.Locale;

double amount = 1234567.89;

System.out.printf(Locale.US,
        "US: %,.2f%n", amount);
System.out.printf(Locale.GERMANY,
        "Germany: %,.2f%n", amount);
~~~

Với cùng một format string:

- Cờ `,` yêu cầu dùng dấu phân cách nhóm theo locale.
- `.2` yêu cầu hai chữ số sau dấu thập phân.
- `f` định dạng số dấu phẩy động ở dạng thập phân.
- `%n` tạo ký tự xuống dòng phù hợp nền tảng.

Locale ảnh hưởng dấu nhóm, dấu thập phân và các quy tắc định dạng được hỗ trợ. Không cần tự thay dấu phẩy thành dấu chấm sau khi format.

### 3.1. Các conversion thường dùng

| Format | Mục đích | Ví dụ ý nghĩa |
| --- | --- | --- |
| `%,d` | Số nguyên có nhóm hàng nghìn. | 1234567 thành dạng có grouping. |
| `%,.2f` | Số thập phân, có grouping và hai chữ số lẻ. | 1234567.8 thành dạng có grouping, hai chữ số lẻ. |
| `%.2f` | Hai chữ số lẻ, không yêu cầu grouping. | Dùng cho số nhỏ hoặc chuỗi gọn. |
| `%e` | Ký pháp khoa học. | Hữu ích khi số rất lớn hoặc rất nhỏ. |
| `%n` | Xuống dòng theo nền tảng. | Thay cho việc giả định `\n` trong output đa nền tảng. |

Ví dụ:

~~~java
long population = 12345678L;
double ratio = 0.123456;

System.out.printf(Locale.US,
        "Population: %,d%nRatio: %.2f%n",
        population, ratio);
~~~

Format string phải tương thích kiểu đối số. Ví dụ `%d` dùng cho số nguyên, `%f` cho số dấu phẩy động; nếu truyền sai kiểu, `Formatter` có thể ném `IllegalFormatConversionException`. Cờ grouping chỉ dùng với những conversion số được hỗ trợ, không áp dụng tùy ý cho `%s`.

### 3.2. Truyền locale tường minh

Các overload không nhận `Locale`, như `String.format(format, args)` hoặc `System.out.printf(format, args)`, sử dụng locale mặc định cho định dạng phụ thuộc locale. Kết quả vì vậy có thể thay đổi theo máy chạy, container, cấu hình người dùng hoặc môi trường kiểm thử.

Nên truyền locale rõ ràng khi định dạng có ý nghĩa với người dùng:

~~~java
String usText = String.format(
        Locale.US, "%,.2f", 1234567.89);

String germanText = String.format(
        Locale.GERMANY, "%,.2f", 1234567.89);
~~~

Không đổi default locale toàn JVM chỉ để định dạng một báo cáo. Thay đổi mặc định có thể ảnh hưởng các thành phần khác đang dùng `Locale.getDefault()`.

## 4. Dùng NumberFormat cho số, tiền tệ và phần trăm

`NumberFormat` là API phù hợp khi cần định dạng số theo locale mà không muốn tự quản lý format string:

~~~java
import java.text.NumberFormat;
import java.util.Locale;

double value = 1234567.89;

NumberFormat number = NumberFormat.getNumberInstance(Locale.GERMANY);
NumberFormat currency =
        NumberFormat.getCurrencyInstance(Locale.GERMANY);
NumberFormat percent =
        NumberFormat.getPercentInstance(Locale.GERMANY);

System.out.println(number.format(value));
System.out.println(currency.format(value));
System.out.println(percent.format(0.125));
~~~

Các factory phổ biến:

| Factory | Mục đích |
| --- | --- |
| `getNumberInstance(locale)` | Số thông thường, có thể có grouping và fraction digits. |
| `getIntegerInstance(locale)` | Hiển thị số nguyên theo quy ước locale. |
| `getCurrencyInstance(locale)` | Định dạng tiền tệ theo locale, gồm vị trí và ký hiệu tiền tệ. |
| `getPercentInstance(locale)` | Định dạng tỷ lệ phần trăm; giá trị 0.125 thường được hiển thị thành 12.5% theo cấu hình fraction digits. |

Không tự nối ký hiệu tiền tệ vào chuỗi số nếu có thể dùng `getCurrencyInstance`. Locale có thể quyết định vị trí ký hiệu, khoảng trắng, số chữ số thập phân và loại tiền tệ mặc định.

### 4.1. Điều chỉnh số chữ số thập phân

Có thể đặt số chữ số lẻ tối thiểu và tối đa:

~~~java
NumberFormat format = NumberFormat.getNumberInstance(Locale.US);
format.setMinimumFractionDigits(2);
format.setMaximumFractionDigits(2);

System.out.println(format.format(1250));
System.out.println(format.format(1250.5));
~~~

Hai thiết lập có ý nghĩa khác nhau:

- `setMinimumFractionDigits(2)` bảo đảm hiển thị ít nhất hai chữ số lẻ.
- `setMaximumFractionDigits(2)` giới hạn tối đa hai chữ số lẻ và có thể làm tròn phần dư theo chính sách của formatter.

Nếu cần quy tắc làm tròn nghiệp vụ chính xác, đặc biệt với tiền, hãy xác định rõ quy tắc bằng `BigDecimal.setScale(scale, RoundingMode)` trước khi format. Không dùng định dạng chuỗi làm phép tính tài chính.

## 5. DecimalFormat và DecimalFormatSymbols

`DecimalFormat` cho phép kiểm soát pattern chi tiết hơn `NumberFormat`. Để lấy ký tự theo locale, có thể tạo `DecimalFormatSymbols` từ locale rồi truyền vào constructor:

~~~java
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.util.Locale;

DecimalFormatSymbols symbols =
        new DecimalFormatSymbols(Locale.GERMANY);
DecimalFormat format =
        new DecimalFormat("#,##0.00", symbols);

System.out.println(format.format(1234567.8));
~~~

Trong pattern:

| Ký hiệu | Ý nghĩa |
| --- | --- |
| `0` | Chữ số bắt buộc; nếu thiếu sẽ hiển thị số 0. |
| `#` | Chữ số tùy chọn; không thêm số 0 không cần thiết ở vị trí đó. |
| `,` | Vị trí nhóm hàng nghìn trong pattern. |
| `.` | Vị trí thập phân trong pattern. |
| `¤` | Ký hiệu tiền tệ khi dùng với pattern tiền tệ và symbols phù hợp. |
| `;` | Phân tách pattern dương và âm. |

Lưu ý: `,` và `.` trong pattern là ký hiệu cú pháp của `DecimalFormat`, không phải cam kết rằng output sẽ chứa đúng dấu phẩy và dấu chấm. `DecimalFormatSymbols` chuyển chúng thành dấu phân cách tương ứng locale.

### 5.1. Tùy chỉnh grouping

`DecimalFormat` có thể bật/tắt grouping và đặt kích thước nhóm:

~~~java
DecimalFormat format =
        (DecimalFormat) NumberFormat.getNumberInstance(Locale.US);

format.setGroupingUsed(true);
format.setGroupingSize(3);
format.setMinimumFractionDigits(0);
format.setMaximumFractionDigits(2);
~~~

Nếu cần quy tắc nhóm đặc biệt theo khu vực, ưu tiên dữ liệu từ locale và kiểm thử với JDK mục tiêu. Đừng mặc định mọi locale đều nhóm đúng ba chữ số hoặc tự thay dấu phân cách bằng phép replace chuỗi.

### 5.2. Không hard-code ký tự phân cách

Có thể đọc symbols:

~~~java
DecimalFormatSymbols symbols =
        new DecimalFormatSymbols(Locale.FRANCE);

char decimalSeparator = symbols.getDecimalSeparator();
char groupingSeparator = symbols.getGroupingSeparator();
~~~

Không nên tự tách chuỗi số bằng `split(",")` hoặc `replace(",", ".")`. Một ký tự có thể mang ý nghĩa khác theo locale; ngoài ra dấu nhóm trong một số locale là ký tự khoảng trắng đặc biệt chứ không phải dấu phẩy.

## 6. Phân tích chuỗi số theo locale

Khi nhận số người dùng nhập, hãy dùng cùng locale mà giao diện đã dùng để hiển thị hoặc một locale được quy định rõ:

~~~java
import java.text.NumberFormat;
import java.text.ParseException;
import java.util.Locale;

NumberFormat format =
        NumberFormat.getNumberInstance(Locale.GERMANY);

try {
    Number value = format.parse("1.234,50");
    System.out.println(value);
} catch (ParseException e) {
    // Báo dữ liệu đầu vào không hợp lệ.
}
~~~

`NumberFormat.parse(String)` có thể phân tích một tiền tố hợp lệ và không nhất thiết tiêu thụ toàn bộ chuỗi. Nếu chuỗi còn ký tự thừa ở cuối, chỉ gọi overload này có thể không đáp ứng yêu cầu kiểm tra nghiêm ngặt.

### 6.1. Kiểm tra toàn bộ chuỗi bằng ParsePosition

Dùng `ParsePosition` để biết parser đã tiêu thụ bao nhiêu ký tự:

~~~java
import java.text.NumberFormat;
import java.text.ParsePosition;
import java.util.Locale;

public static Number parseWholeNumber(
        String input, Locale locale) {
    NumberFormat format = NumberFormat.getNumberInstance(locale);
    ParsePosition position = new ParsePosition(0);

    Number value = format.parse(input, position);
    if (value == null || position.getIndex() != input.length()) {
        throw new IllegalArgumentException("Invalid localized number");
    }
    return value;
}
~~~

Kiểm tra `position.getIndex()` bảo đảm parser đã tiêu thụ toàn bộ chuỗi. Với dữ liệu có thể chứa khoảng trắng đầu/cuối, hãy quy định rõ có trim hay từ chối; không tự trim nếu khoảng trắng có thể mang ý nghĩa trong định dạng đầu vào.

Kiểm tra tiêu thụ toàn chuỗi không đồng nghĩa mọi parser đều xác thực nghiêm ngặt vị trí từng dấu nhóm. Nếu nghiệp vụ yêu cầu cú pháp đầu vào chặt chẽ, hãy bổ sung validation theo locale hoặc dùng grammar đầu vào được quy định rõ.

### 6.2. Giữ độ chính xác thập phân khi parse

Nếu cần giữ giá trị thập phân chính xác hơn kiểu `double`, có thể dùng `DecimalFormat` và bật parse thành `BigDecimal`:

~~~java
import java.math.BigDecimal;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.text.ParsePosition;
import java.util.Locale;

DecimalFormat format = new DecimalFormat(
        "#,##0.00",
        new DecimalFormatSymbols(Locale.GERMANY));
format.setParseBigDecimal(true);

ParsePosition position = new ParsePosition(0);
Number parsed = format.parse("1.234,50", position);

if (!(parsed instanceof BigDecimal)
        || position.getIndex() != "1.234,50".length()) {
    throw new IllegalArgumentException("Invalid decimal amount");
}

BigDecimal amount = (BigDecimal) parsed;
~~~

`setParseBigDecimal(true)` yêu cầu `DecimalFormat` trả `BigDecimal` khi parse thành công. Vẫn cần kiểm tra parse result và vị trí tiêu thụ chuỗi.

## 7. Hiển thị và dữ liệu máy đọc là hai việc khác nhau

Chuỗi hiển thị theo locale dành cho con người. Không nên dùng nó trực tiếp làm định dạng lưu trữ, giao tiếp giữa service hoặc dữ liệu dùng trong chữ ký số.

Ví dụ cùng giá trị có thể được hiển thị:

- Locale US: 1,234.50
- Locale Germany: 1.234,50

Nếu gửi chuỗi thứ hai tới hệ thống đang chờ dấu chấm thập phân và không có grouping, giá trị có thể bị parse sai hoặc bị từ chối.

Nguyên tắc:

- Dùng locale của người dùng cho giao diện, báo cáo và thông báo.
- Dùng định dạng số do giao thức quy định cho JSON, CSV, database hoặc API; tuân thủ đúng grammar của giao thức.
- Không dùng `String.format` hoặc `DecimalFormat` theo locale người dùng để serialize dữ liệu máy đọc.
- Không chuyển `BigDecimal` thành `double` chỉ để format nếu nghiệp vụ cần giữ độ chính xác thập phân.

`Locale.US` có thể tạo chuỗi hiển thị ổn định theo quy ước dấu chấm/phẩy quen thuộc, nhưng không thay thế một định dạng serialization được đặc tả rõ.

## 8. Locale mặc định và kiểm thử

`Locale.getDefault()` có thể khác nhau giữa máy lập trình, máy CI, container và máy người dùng. Vì vậy, code không truyền locale có thể cho kết quả khác nhau dù input và format string không đổi.

Nên:

1. Truyền locale rõ ràng vào `String.format`, `printf` hoặc `NumberFormat`.
2. Viết test với ít nhất một locale dùng dấu chấm thập phân và một locale dùng dấu phẩy thập phân.
3. Không giả định dấu nhóm luôn là dấu phẩy hoặc dấu cách ASCII.
4. Kiểm thử cả parse và format, đặc biệt với dữ liệu có grouping.
5. Tránh thay đổi default locale toàn JVM trong thư viện hoặc request handler.

Ví dụ test đơn giản:

~~~java
import java.text.NumberFormat;
import java.util.Locale;

double amount = 1234.5;

NumberFormat us = NumberFormat.getNumberInstance(Locale.US);
NumberFormat germany =
        NumberFormat.getNumberInstance(Locale.GERMANY);

us.setMinimumFractionDigits(2);
us.setMaximumFractionDigits(2);
germany.setMinimumFractionDigits(2);
germany.setMaximumFractionDigits(2);

System.out.println(us.format(amount));
System.out.println(germany.format(amount));
~~~

Trong unit test, tốt nhất so sánh kết quả với kỳ vọng của JDK/runtime mục tiêu hoặc kiểm tra các thuộc tính ngữ nghĩa; với locale có dấu cách đặc biệt, cần nhận diện đúng Unicode code point thay vì thay mọi khoảng trắng bằng một ký tự.

## 9. Thread safety của Formatter và NumberFormat

`NumberFormat` và `DecimalFormat` là các đối tượng mutable, không được thiết kế để nhiều thread cùng sử dụng mà không đồng bộ. `Formatter` cũng không bảo đảm an toàn khi nhiều thread cùng thao tác trên một instance.

Không nên đặt một formatter mutable dùng chung ở field static rồi gọi `format` từ nhiều request đồng thời:

~~~java
// Không an toàn nếu nhiều thread gọi đồng thời:
private static final NumberFormat FORMAT =
        NumberFormat.getNumberInstance(Locale.US);
~~~

Các cách an toàn:

- Tạo instance cục bộ cho mỗi lần định dạng.
- Tạo một instance riêng cho mỗi thread nếu mô hình ứng dụng phù hợp.
- Đồng bộ hóa truy cập nếu thực sự cần chia sẻ một instance.

Ví dụ đơn giản:

~~~java
public static String formatAmount(double amount, Locale locale) {
    NumberFormat format = NumberFormat.getNumberInstance(locale);
    format.setMinimumFractionDigits(2);
    format.setMaximumFractionDigits(2);
    return format.format(amount);
}
~~~

Đối với `String.format(locale, ...)`, lời gọi tiện ích tạo formatter cho lần gọi đó nên thường thuận tiện hơn việc chia sẻ instance `Formatter`. Với `DecimalFormat` cấu hình pattern phức tạp, hãy tạo instance theo phạm vi thread hoặc quản lý đồng bộ một cách rõ ràng.

## 10. Tiền tệ, làm tròn và độ chính xác

Định dạng tiền tệ có ba lớp quyết định riêng:

1. **Giá trị số:** dùng `BigDecimal` khi cần biểu diễn thập phân chính xác.
2. **Quy tắc nghiệp vụ:** xác định scale và `RoundingMode` trước khi hiển thị hoặc ghi sổ.
3. **Quy ước locale:** quyết định ký hiệu, vị trí ký hiệu, dấu thập phân và grouping.

Ví dụ:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.NumberFormat;
import java.util.Locale;

BigDecimal total = new BigDecimal("1234.567");
BigDecimal rounded = total.setScale(2, RoundingMode.HALF_UP);

NumberFormat currency =
        NumberFormat.getCurrencyInstance(Locale.US);
System.out.println(currency.format(rounded));
~~~

Dùng constructor `BigDecimal(String)` để tạo số thập phân từ chuỗi chính xác. `new BigDecimal(0.1)` lấy giá trị nhị phân gần đúng của `double`, không tương đương chính xác với decimal 0.1.

`NumberFormat.getCurrencyInstance(locale)` chọn currency mặc định theo locale. Nếu nghiệp vụ yêu cầu một loại tiền cụ thể, hãy đặt `Currency` rõ ràng và kiểm tra số chữ số fraction phù hợp; locale của người dùng không quyết định đồng tiền của giao dịch.

## 11. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Dấu thập phân luôn là dấu chấm. | Dấu thập phân và dấu nhóm phụ thuộc locale. |
| `%,.2f` luôn dùng dấu phẩy để nhóm. | Cờ grouping dùng ký tự locale tương ứng. |
| `String.format(format, args)` luôn có output giống nhau trên mọi máy. | Overload không truyền locale dùng default locale. |
| Có thể replace dấu phẩy thành dấu chấm để chuẩn hóa. | Dấu phẩy có thể là dấu thập phân hoặc dấu nhóm; grouping còn có thể là khoảng trắng đặc biệt. |
| `NumberFormat.parse(String)` luôn tiêu thụ toàn chuỗi. | Parser có thể chỉ phân tích tiền tố; dùng `ParsePosition` để kiểm tra index. |
| Locale quyết định loại tiền giao dịch. | Locale chỉ cung cấp currency mặc định cho hiển thị; nghiệp vụ phải xác định currency thực. |
| Format tiền tệ là phép tính tài chính. | Formatter chỉ chuyển giá trị thành chuỗi; dùng `BigDecimal` và quy tắc rounding cho nghiệp vụ. |
| Một `DecimalFormat` static có thể dùng an toàn từ mọi thread. | `NumberFormat`/`DecimalFormat` mutable và không an toàn khi chia sẻ đồng thời nếu không đồng bộ. |
| Chuỗi hiển thị theo locale dùng được làm payload API. | Dữ liệu máy đọc phải theo grammar của giao thức, không theo locale giao diện. |

## 12. Bài tập tự kiểm tra

**Câu 1.** Vì sao nên truyền `Locale` rõ ràng khi gọi `String.format`?

**Đáp án:** Để kết quả không phụ thuộc default locale của máy hoặc môi trường chạy.

**Câu 2.** Trong `%,.2f`, dấu phẩy và `.2` có ý nghĩa gì?

**Đáp án:** Dấu phẩy bật grouping theo locale; `.2` yêu cầu hai chữ số sau dấu thập phân.

**Câu 3.** Vì sao không nên tự thay dấu phẩy bằng dấu chấm trong chuỗi số?

**Đáp án:** Ý nghĩa dấu phân cách thay đổi theo locale; thao tác replace có thể làm sai giá trị hoặc phá grouping.

**Câu 4.** Khi nào dùng `NumberFormat.getCurrencyInstance(locale)`?

**Đáp án:** Khi cần hiển thị tiền tệ theo quy ước khu vực, gồm ký hiệu và vị trí ký hiệu.

**Câu 5.** Làm sao kiểm tra parser đã tiêu thụ toàn bộ chuỗi?

**Đáp án:** Dùng `ParsePosition`, kiểm tra kết quả khác null và `getIndex()` bằng độ dài input.

**Câu 6.** Vì sao không nên dùng một `DecimalFormat` static từ nhiều thread?

**Đáp án:** Đây là formatter mutable và không bảo đảm thread-safe; tạo instance riêng hoặc đồng bộ truy cập.

**Câu 7.** Vì sao tiền cần `BigDecimal` thay vì chỉ format `double` thành hai chữ số?

**Đáp án:** Định dạng chỉ làm tròn chuỗi hiển thị; nó không sửa sai số biểu diễn nhị phân hoặc xác định quy tắc tính toán tài chính.

## Ghi nhớ

Locale quyết định dấu thập phân, dấu nhóm và cách hiển thị tiền tệ/phần trăm. Truyền locale tường minh cho `printf`, `String.format` hoặc `NumberFormat` để kết quả không phụ thuộc môi trường. Dùng `ParsePosition` nếu cần xác nhận toàn bộ input đã được phân tích; dùng `BigDecimal` và quy tắc rounding riêng cho nghiệp vụ tiền. Không hard-code dấu phân cách, không dùng chuỗi hiển thị làm payload máy đọc và không chia sẻ `NumberFormat`/`DecimalFormat` mutable giữa nhiều thread nếu không đồng bộ.

### Tài liệu tham khảo

- [Java SE API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): format string, locale và grouping flag.
- [Java SE API — String.format](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): overload định dạng chuỗi với locale.
- [Java SE API — NumberFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/NumberFormat.html): định dạng và phân tích số, tiền tệ, phần trăm.
- [Java SE API — DecimalFormat](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/DecimalFormat.html): pattern số và parse BigDecimal.
- [Java SE API — DecimalFormatSymbols](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/DecimalFormatSymbols.html): ký tự phân cách theo locale.
- [Java SE API — ParsePosition](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/ParsePosition.html): theo dõi vị trí parser đã tiêu thụ.
- [Java SE API — Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html): ngôn ngữ và khu vực định dạng.
