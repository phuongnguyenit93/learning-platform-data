# Độ rộng, độ chính xác và căn lề

## 1. Ba thuộc tính định hình kết quả định dạng

Khi in dữ liệu dạng bảng hoặc tạo thông báo dễ đọc, chỉ chọn conversion như `%s`, `%d` hay `%f` thường chưa đủ. Ta còn cần kiểm soát độ rộng tối thiểu, độ chính xác và vị trí căn lề của giá trị.

Java cung cấp các khả năng này qua `Formatter`, `String.format()` và `printf()`. Đây là API chuẩn có từ Java 5 và vẫn áp dụng trong Java hiện đại. Cú pháp format giúp tách cách biểu diễn dữ liệu khỏi giá trị được truyền vào, nhờ đó cùng một dữ liệu có thể hiển thị theo nhiều bố cục.

Trong bài này:

- **Độ rộng (width)** quy định số ký tự tối thiểu dành cho một giá trị.
- **Độ chính xác (precision)** quy định mức chi tiết hoặc số ký tự tối đa, tùy conversion.
- **Căn lề (alignment)** xác định giá trị nằm về trái hay phải trong vùng rộng.
- **Padding** là ký tự đệm được thêm vào để đạt độ rộng yêu cầu.

Sau bài học, bạn có thể định dạng cột văn bản, số nguyên, số thực, xử lý số âm và dấu, chọn locale phù hợp, cũng như tránh các lỗi thường gặp khi ghép format specifier với đối số.

## 2. Cấu trúc format specifier

Một format specifier có cấu trúc tổng quát:

```text
%[argument_index$][flags][width][.precision]conversion
```

Các phần trong dấu ngoặc vuông là tùy chọn:

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| argument_index$ | Chọn đối số theo vị trí, bắt đầu từ 1 | `%2$s` |
| flags | Điều khiển căn lề, dấu, padding, nhóm chữ số | `-`, `0`, `+`, `,` |
| width | Độ rộng tối thiểu | `%12s` |
| .precision | Độ chính xác hoặc giới hạn ký tự | `%.2f`, `%.5s` |
| conversion | Kiểu chuyển đổi dữ liệu | `s`, `d`, `f` |

Ví dụ:

```java
String product = "Keyboard";
double price = 1250.5;

System.out.printf("|%12s|%n", product);
System.out.printf("|%10.2f|%n", price);
```

`%12s` dành ít nhất 12 ký tự cho chuỗi. `%10.2f` dành ít nhất 10 ký tự cho số thực và hiển thị 2 chữ số sau dấu thập phân. Nếu phần biểu diễn dài hơn width, Formatter vẫn in đầy đủ; width không cắt bớt dữ liệu.

## 3. Độ rộng: vùng tối thiểu dành cho giá trị

Width là số ký tự tối thiểu mà conversion tạo ra. Nếu kết quả ngắn hơn width, Formatter thêm padding. Nếu kết quả dài hơn width, kết quả không bị cắt.

### 3.1. Chuỗi mặc định căn phải

Với conversion `%s`, width mặc định căn phải:

```java
String[] names = {"An", "Binh", "Chi"};

for (String name : names) {
    System.out.printf("|%8s|%n", name);
}
```

Kết quả:

```text
|      An|
|    Binh|
|     Chi|
```

Các khoảng trắng được thêm ở bên trái để mỗi giá trị chiếm tối thiểu 8 ký tự.

### 3.2. Width không phải độ dài cố định

```java
System.out.printf("|%5s|%n", "Java");
System.out.printf("|%5s|%n", "Concurrency");
```

Kết quả:

```text
| Java|
|Concurrency|
```

`Concurrency` dài hơn 5 ký tự nên được in nguyên vẹn. Nếu cần giới hạn số ký tự hiển thị, phải dùng precision phù hợp với conversion, ví dụ `%.5s`.

## 4. Căn lề trái và phải

Flag `-` yêu cầu căn trái trong vùng width. Nếu không có flag này, các conversion thông thường được căn phải:

```java
String[] names = {"An", "Binh", "Concurrency"};

for (String name : names) {
    System.out.printf("|%12s|  |%-12s|%n", name, name);
}
```

Kết quả minh họa:

```text
|          An|  |An          |
|        Binh|  |Binh        |
| Concurrency|  |Concurrency |
```

Với giá trị dài đúng bằng width, không có khoảng trắng đệm. Với giá trị dài hơn width, Formatter vẫn in đầy đủ.

### 4.1. Căn lề khi in bảng

Một bảng đơn giản có thể căn trái cột tên và căn phải cột số:

```java
System.out.printf("%-16s %10s %12s%n",
        "Product", "Quantity", "Unit price");
System.out.printf("%-16s %10d %12.2f%n",
        "Keyboard", 3, 49.90);
System.out.printf("%-16s %10d %12.2f%n",
        "Mouse", 12, 18.50);
```

Khi định dạng bảng, cần chọn width dựa trên dữ liệu thực tế và chấp nhận rằng chuỗi quá dài có thể làm cột kế tiếp dịch sang phải. Với dữ liệu có độ dài không giới hạn, nên cân nhắc cắt chuỗi có chủ đích hoặc dùng thư viện/bố cục xuất dữ liệu phù hợp.

## 5. Precision của chuỗi: giới hạn số ký tự tối đa

Với conversion `%s`, precision giới hạn số ký tự tối đa được ghi ra. Nếu chuỗi ngắn hơn giới hạn, chuỗi được giữ nguyên; nếu dài hơn, phần dư bị bỏ:

```java
String description = "Java concurrency utilities";

System.out.printf("|%.10s|%n", description);
System.out.printf("|%15.10s|%n", description);
System.out.printf("|%-15.10s|%n", description);
```

Kết quả:

```text
|Java concu|
|     Java concu|
|Java concu     |
```

Width và precision phối hợp với nhau:

- Precision giới hạn phần nội dung được chuyển đổi.
- Width xác định vùng tối thiểu sau khi conversion tạo ra nội dung.
- Flag `-` chọn vị trí padding ở bên phải thay vì bên trái.

Ví dụ `%15.10s` có tối đa 10 ký tự nội dung trong vùng rộng tối thiểu 15 ký tự, căn phải. `%-15.10s` căn trái.

Lưu ý: precision của `%s` là giới hạn theo ký tự mà Formatter xử lý, không phải giới hạn số byte UTF-8. Khi làm việc với emoji, dấu kết hợp hoặc ký tự có độ rộng hiển thị đặc biệt, số cột nhìn thấy trên terminal có thể khác width mà formatter tính. Không nên dùng width như thuật toán căn cột Unicode chính xác cho mọi terminal.

## 6. Precision của số thực

Với conversion `%f`, precision quy định số chữ số sau dấu thập phân. Nếu bỏ qua precision, mặc định là 6 chữ số:

```java
double ratio = 12.3456789;

System.out.printf("%f%n", ratio);
System.out.printf("%.2f%n", ratio);
System.out.printf("%.4f%n", ratio);
```

Kết quả:

```text
12.345679
12.35
12.3457
```

Formatter làm tròn để tạo số chữ số theo precision; nó không đơn giản cắt bỏ phần thập phân dư. Kết quả định dạng số thực chịu ảnh hưởng bởi biểu diễn nhị phân của `double`, vì vậy các giá trị thập phân tưởng như đơn giản đôi khi có thể cho kết quả làm tròn bất ngờ ở ranh giới.

### 6.1. Width kết hợp precision

```java
double amount = 123.456;

System.out.printf("|%10.2f|%n", amount);
System.out.printf("|%-10.2f|%n", amount);
```

Kết quả:

```text
|    123.46|
|123.46    |
```

Ở đây `.2` tạo nội dung `123.46`; width `10` thêm bốn khoảng trắng; flag `-` chuyển phần padding sang bên phải.

### 6.2. Precision của các conversion số thực khác

Precision có ý nghĩa khác nhau tùy conversion:

| Conversion | Ý nghĩa precision |
| --- | --- |
| `%f` | Số chữ số sau dấu thập phân |
| `%e` | Số chữ số sau dấu thập phân trong dạng khoa học |
| `%g` | Số chữ số có nghĩa |
| `%a` | Số chữ số thập lục phân sau dấu thập phân trong biểu diễn hex của floating point |

Ví dụ:

```java
double value = 12345.6789;

System.out.printf("%.2f%n", value);
System.out.printf("%.2e%n", value);
System.out.printf("%.4g%n", value);
```

Không áp dụng cùng một cách hiểu precision cho mọi conversion. Hãy chọn conversion theo ý nghĩa dữ liệu cần trình bày.

## 7. Độ rộng và padding cho số nguyên

Với `%d`, width đặt vùng tối thiểu cho số nguyên. Mặc định số được căn phải:

```java
int[] values = {7, 42, 1250};

for (int value : values) {
    System.out.printf("|%6d|%n", value);
}
```

Có thể dùng flag `0` để đệm số 0 ở bên trái:

```java
System.out.printf("|%6d|%n", 42);
System.out.printf("|%06d|%n", 42);
```

Kết quả:

```text
|    42|
|000042|
```

Flag `0` phù hợp với conversion số có hỗ trợ zero padding. Không dùng nó để căn chuỗi; với `%s`, hãy dùng khoảng trắng và flag `-` khi cần.

### 7.1. Số âm và vị trí zero padding

Khi có dấu âm, dấu phải đứng trước các số 0 đệm:

```java
System.out.printf("|%08d|%n", -42);
System.out.printf("|%+08d|%n", 42);
```

Kết quả:

```text
|-0000042|
|+0000042|
```

Width tính cả dấu. Flag `+` yêu cầu hiển thị dấu cộng cho số dương; với số âm, dấu trừ vẫn được giữ. Nếu chỉ muốn thêm dấu cách trước số dương, có thể dùng flag khoảng trắng thay cho `+`.

### 7.2. Căn trái và zero padding

Flag `-` và `0` xung đột vì một flag yêu cầu đệm bên phải, flag kia yêu cầu đệm số 0 ở bên trái. Không kết hợp hai flag này trong cùng một specifier. Nếu cần căn trái số nguyên, dùng `%-8d`.

## 8. Dấu, phân nhóm chữ số và locale

Một số flag hữu ích khi định dạng số:

| Flag | Ý nghĩa |
| --- | --- |
| `-` | Căn trái trong width |
| `0` | Đệm số 0 ở bên trái cho conversion số phù hợp |
| `+` | Luôn hiển thị dấu cho số dương và số âm |
| khoảng trắng | Thêm dấu cách trước số dương |
| `,` | Phân nhóm chữ số theo locale |
| `(` | Đặt số âm trong ngoặc thay dấu trừ |

Ví dụ:

```java
double revenue = -1234567.5;

System.out.printf("%,.2f%n", revenue);
System.out.printf("%(.2f%n", revenue);
System.out.printf("%+,.2f%n", revenue);
```

Kết quả cụ thể phụ thuộc locale đang dùng. Dấu phân cách hàng nghìn và dấu thập phân có thể khác nhau giữa các vùng.

### 8.1. Chọn Locale tường minh

`printf()` và `String.format()` có overload nhận `Locale`. Khi tạo báo cáo cho người dùng, chọn locale phù hợp với ngôn ngữ và vùng của họ:

```java
import java.util.Locale;

double amount = 12345.678;

System.out.println(String.format(Locale.US, "%,.2f", amount));
System.out.println(String.format(Locale.GERMANY, "%,.2f", amount));
```

Kết quả điển hình:

```text
12,345.68
12.345,68
```

Nếu định dạng chuỗi cho log máy đọc, giao thức, file dữ liệu hoặc test snapshot, không nên phụ thuộc default locale của máy chạy. Dùng locale tường minh như `Locale.ROOT` hoặc locale được quy định bởi định dạng đầu ra. Đối với dữ liệu tiền tệ cần quy tắc nghiệp vụ và làm tròn chính xác, dùng `BigDecimal` cùng scale/rounding mode phù hợp thay vì dựa vào `double`.

## 9. Dùng cùng format string qua printf, String.format và Formatter

Các API này chia sẻ cú pháp format:

- `System.out.printf(...)` định dạng và ghi ra output stream.
- `String.format(...)` tạo một `String` đã định dạng.
- `Formatter` cho phép ghi định dạng vào một `Appendable` hoặc đích đầu ra cụ thể.

Ví dụ:

```java
import java.util.Formatter;
import java.util.Locale;

public class FormatterDestinationDemo {
    public static void main(String[] args) {
        String name = "Cache";
        int entries = 125;
        double hitRate = 0.98765;

        String line = String.format(
                Locale.ROOT, "%-12s %8d %8.2f%%",
                name, entries, hitRate * 100);
        System.out.println(line);

        StringBuilder output = new StringBuilder();
        Formatter formatter = new Formatter(output, Locale.ROOT);
        formatter.format("%-12s %8d %8.2f%%%n",
                name, entries, hitRate * 100);
        formatter.close();
        System.out.print(output);
    }
}
```

Khi dùng `Formatter` trực tiếp, cần quản lý vòng đời của formatter và đích ghi. Nếu đích là stream hoặc writer có tài nguyên bên ngoài, việc đóng formatter cũng có thể đóng đích tương ứng. Với `StringBuilder`, không có tài nguyên hệ thống cần giải phóng, nhưng vẫn nên quản lý formatter rõ ràng.

## 10. Chọn format string dễ bảo trì

Một format string nên được đọc như một bố cục:

```java
String header = String.format(
        "%-18s %10s %12s",
        "Service", "Requests", "Latency(ms)");

String row = String.format(
        "%-18s %10d %12.2f",
        "catalog-api", 1250, 18.75);
```

Khi format string dài, nên xuống dòng và đặt mỗi nhóm cột trên một dòng mã để người đọc đối chiếu conversion với đối số dễ hơn. Có thể dùng argument index như `%2$s` khi cần tái sử dụng một đối số nhiều lần, nhưng không lạm dụng vì làm giảm khả năng đọc.

Ví dụ argument index:

```java
String message = String.format(
        "user=%1$s, display=%1$-12.12s, attempts=%2$03d",
        "administrator", 7);
System.out.println(message);
```

Ở đây đối số thứ nhất được dùng hai lần; phần display giới hạn tối đa 12 ký tự và căn trái trong width 12. Đối số thứ hai được đệm số 0 để đạt width 3.

## 11. Các lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Nghĩ width giới hạn độ dài tối đa | Width chỉ là độ rộng tối thiểu | Dùng precision nếu conversion hỗ trợ giới hạn nội dung |
| Nhầm precision của `%s` với `%f` | `%s` giới hạn ký tự, `%f` quy định chữ số sau dấu thập phân | Kiểm tra ý nghĩa precision theo conversion |
| Dùng `0` để đệm chuỗi | Zero padding không áp dụng như căn lề chuỗi | Dùng width với khoảng trắng hoặc flag `-` |
| Kết hợp `-` và `0` | Hai flag yêu cầu cách đệm xung đột | Chọn căn trái hoặc zero padding |
| Quên dấu âm chiếm một vị trí width | Dấu là một phần của kết quả định dạng | Tính cả dấu khi chọn width |
| Cho rằng precision luôn cắt, không làm tròn | Với số thực, precision định số chữ số và kết quả được làm tròn | Kiểm tra quy tắc làm tròn và kiểu số |
| Dựa vào default locale | Kết quả có thể khác giữa máy chạy | Truyền `Locale` tường minh |
| Dùng `double` cho quy tắc tiền tệ chính xác | Biểu diễn nhị phân có thể gây sai khác làm tròn | Dùng `BigDecimal` và rounding policy rõ ràng |
| Sai kiểu đối số với conversion | Formatter không thể chuyển đổi giá trị theo specifier | Kiểm tra kiểu và thứ tự đối số |

Các lỗi format thường xuất hiện khi chương trình chạy, ví dụ `IllegalFormatConversionException`, `MissingFormatArgumentException`, `IllegalFormatWidthException` hoặc `IllegalFormatPrecisionException`. Với format string lấy từ cấu hình hoặc người dùng, nên kiểm tra và xử lý lỗi ở ranh giới đầu vào.

## 12. Bài tập tự kiểm tra

1. In ba tên có độ dài khác nhau trong cột width 12, một lần căn phải và một lần căn trái.
2. Định dạng chuỗi `Java concurrency utilities` bằng `%.10s`, `%15.10s` và `%-15.10s`. Giải thích vị trí padding.
3. Định dạng số `12.345678` bằng `%f`, `%.2f` và `%10.2f`. Phân biệt precision với width.
4. In số nguyên `42` bằng `%6d` và `%06d`. Kết quả khác nhau như thế nào?
5. In số `-42` với `%08d`. Vì sao dấu trừ xuất hiện trước các số 0?
6. Tạo một bảng có tên sản phẩm căn trái, số lượng căn phải và giá có hai chữ số thập phân.
7. Dùng `Locale.US` và `Locale.GERMANY` để định dạng cùng một số có phân nhóm chữ số. Quan sát dấu phân cách.
8. Vì sao format cho file máy đọc nên chỉ định locale tường minh?
9. Viết một format string dùng argument index để in cùng tên người dùng ở hai cột với width/precision khác nhau.
10. Thử truyền `String` cho `%d` hoặc thiếu một đối số. Xác định exception và nguyên nhân.

## 13. Nguyên tắc áp dụng trong Java hiện đại

- Dùng width để tạo cột có độ rộng tối thiểu; đừng coi width là giới hạn tối đa.
- Dùng flag `-` để căn trái; mặc định các giá trị thường được căn phải.
- Dùng precision theo đúng conversion: giới hạn ký tự cho `%s`, số chữ số cho conversion floating point.
- Dùng `0` cho zero padding số khi cần và tính cả dấu trong width.
- Không kết hợp flag `-` với `0`.
- Chọn `Locale` tường minh cho đầu ra cần ổn định hoặc theo vùng người dùng.
- Dùng `BigDecimal` với quy tắc làm tròn rõ ràng cho giá trị thập phân nghiệp vụ như tiền.
- Giữ format string và danh sách đối số dễ đối chiếu; chỉ dùng argument index khi tăng khả năng tái sử dụng.
- Xử lý lỗi định dạng tại ranh giới khi format string đến từ cấu hình hoặc nguồn bên ngoài.
- Dùng `printf`, `String.format` hoặc `Formatter` theo đích đầu ra; cả ba cùng dùng cú pháp định dạng chuẩn.

## Tài liệu tham khảo

- [Java SE 25 API – Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html) — cú pháp conversion, flags, width, precision và locale.
- [Java SE 25 API – String.format](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#format(java.lang.String,java.lang.Object...)) — tạo chuỗi định dạng và overload nhận Locale.
- [Java SE 25 API – PrintStream.printf](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html#printf(java.lang.String,java.lang.Object...)) — ghi dữ liệu đã định dạng ra output stream.
- [Java SE 25 API – Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html) — xác định quy tắc vùng cho định dạng số.
- [Java SE 25 API – BigDecimal](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/math/BigDecimal.html) — biểu diễn số thập phân và quy tắc làm tròn chính xác.
