# Formattable và tùy biến biểu diễn đối tượng

## 1. Khi nào cần tùy biến cách một đối tượng được định dạng?

`toString()` thường cung cấp một biểu diễn mặc định hữu ích cho debug, nhưng một kiểu dữ liệu đôi khi cần nhiều cách hiển thị tùy ngữ cảnh:

- Dạng ngắn gọn cho log hoặc bảng console.
- Dạng đầy đủ để kiểm tra khi vận hành.
- Dạng viết hoa cho tiêu đề hoặc mã hiển thị.
- Dạng có độ rộng cố định để căn cột.
- Dạng rút gọn để giới hạn độ dài một dòng.

Java cung cấp `java.util.Formattable` để một lớp tự quyết định cách biểu diễn khi được định dạng bằng `Formatter`, `String.format()` hoặc `printf()`. Interface này được đưa vào từ Java 5 và vẫn là API chuẩn hiện hành.

Điểm quan trọng là `Formattable` tùy biến hành vi của conversion `%s` và `%S`. Nó không thay đổi `toString()` của đối tượng, cũng không biến mọi conversion như `%d` hay `%f` thành conversion tùy chỉnh.

Bài thuộc chương **Formatter và printf** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa những nền tảng Java 5 còn được sử dụng trong Java hiện đại, trong đó có `Formatter`, `printf`, `Formattable` và các API chuẩn liên quan. Nội dung tập trung vào hợp đồng `formatTo`, flags, width, precision, locale và cách xây dựng value object có biểu diễn rõ ràng.

## 2. Formattable kết nối với Formatter như thế nào?

Một lớp muốn tùy biến `%s` cần triển khai `Formattable` và định nghĩa phương thức:

```java
void formatTo(
        Formatter formatter,
        int flags,
        int width,
        int precision
);
```

Khi `Formatter` xử lý `%s` hoặc `%S` với một đối tượng triển khai `Formattable`, nó gọi `formatTo()` và truyền thông tin định dạng để chính đối tượng tạo nội dung.

Bốn tham số có ý nghĩa:

| Tham số | Ý nghĩa |
| --- | --- |
| `formatter` | Formatter đang thực hiện thao tác; dùng để ghi kết quả vào đúng đích và truy cập locale |
| `flags` | Tập cờ định dạng như căn trái, viết hoa và dạng thay thế |
| `width` | Độ rộng tối thiểu; giá trị âm cho biết không chỉ định |
| `precision` | Độ chính xác tối đa; giá trị âm cho biết không chỉ định |

`formatTo()` chịu trách nhiệm áp dụng các tham số này. Đặc biệt, `width` là độ rộng tối thiểu chứ không phải giới hạn cắt chuỗi; `precision` mới là giới hạn độ dài nội dung theo hợp đồng định dạng.

### 2.1. Conversion %s và %S

- `%s` yêu cầu biểu diễn dạng chuỗi.
- `%S` cũng yêu cầu biểu diễn dạng chuỗi nhưng đặt cờ uppercase.
- Nếu đối số triển khai `Formattable`, Formatter gọi `formatTo()`.
- Nếu đối số không triển khai `Formattable`, Formatter sử dụng quy tắc chuyển đổi chuỗi thông thường.

Ví dụ:

```java
System.out.printf("endpoint=%s%n", endpoint);
System.out.printf("endpoint=%S%n", endpoint);
```

Trong lời gọi thứ hai, `FormattableFlags.UPPERCASE` được truyền cho `formatTo()`. Lớp tự quyết định cách áp dụng cờ này cho nội dung của nó.

### 2.2. toString() vẫn có mục đích riêng

Không nên biến `toString()` thành một bản sao phức tạp của mọi kiểu định dạng. `toString()` là biểu diễn mặc định của đối tượng; `Formattable` cung cấp biểu diễn theo format string mà caller chọn.

Ví dụ một endpoint có thể có:

- `toString()` ngắn để debug.
- `%s` hiển thị host, port và trạng thái.
- `%#s` hiển thị dạng đầy đủ có tên kiểu và nhãn trường.
- `%S` hiển thị dạng chữ hoa.
- `%-.24s` hiển thị tối đa 24 ký tự và căn trái trong cột.

Nhờ vậy, một value object có thể hỗ trợ nhiều ngữ cảnh mà không cần tạo hàng loạt phương thức `toShortString()`, `toUpperString()` hoặc `toDebugString()`.

## 3. Ba FormattableFlags quan trọng

`FormattableFlags` định nghĩa ba cờ chuẩn. Đây là các hằng số bitmask, vì vậy cần kiểm tra bằng phép AND bitwise.

| Cờ | Format flag tương ứng | Ý nghĩa |
| --- | --- | --- |
| `LEFT_JUSTIFY` | `-` | Căn trái trong width; nếu không có thì căn phải |
| `UPPERCASE` | `%S` | Yêu cầu biểu diễn chữ hoa theo locale |
| `ALTERNATE` | `#` | Yêu cầu dạng biểu diễn thay thế do lớp định nghĩa |

Kiểm tra đúng cách:

```java
boolean left =
        (flags & FormattableFlags.LEFT_JUSTIFY) != 0;

boolean uppercase =
        (flags & FormattableFlags.UPPERCASE) != 0;

boolean alternate =
        (flags & FormattableFlags.ALTERNATE) != 0;
```

Không so sánh toàn bộ `flags` với một hằng số đơn lẻ. Nhiều cờ có thể xuất hiện cùng lúc, ví dụ `%-#48.32S` kết hợp căn trái, alternate form, width 48, precision 32 và uppercase.

### 3.1. LEFT_JUSTIFY

Với format `%-20s`, nội dung được căn trái trong vùng rộng tối thiểu 20 ký tự. Nếu chuỗi ngắn hơn width, phần còn lại được đệm bằng dấu cách ở bên phải.

Nếu không có `-`, phần đệm nằm bên trái.

### 3.2. UPPERCASE

`%S` yêu cầu biểu diễn chữ hoa. `Formattable` nên dùng locale từ `formatter.locale()` khi chuyển đổi chữ hoa. Nếu locale chưa được chỉ định, có thể dùng locale mặc định để phù hợp với cách định dạng thông thường của Formatter.

Không nên tự gọi `toUpperCase()` không tham số nếu cần hành vi nhất quán, vì overload đó phụ thuộc default locale của JVM. Với output dành cho giao thức hoặc định dạng máy đọc, caller nên chỉ định locale cố định.

### 3.3. ALTERNATE

Cờ `#` yêu cầu lớp cung cấp một dạng biểu diễn thay thế. Ý nghĩa cụ thể phụ thuộc kiểu dữ liệu.

Ví dụ:

- Dạng thường: `api.example.test:8443 (READY)`.
- Dạng alternate: `ServiceEndpoint[host=api.example.test, port=8443, state=READY]`.

Dạng alternate hữu ích khi debug hoặc khi cần thêm nhãn trường. Không nên dùng `#` để thay đổi semantics của dữ liệu hoặc tiết lộ thông tin nhạy cảm.

## 4. Width và precision phải được xử lý riêng

Hai tham số này có vai trò khác nhau:

- **Width:** độ rộng tối thiểu của kết quả sau định dạng.
- **Precision:** độ dài tối đa của phần nội dung theo quy tắc `%s`.

Ví dụ với nội dung `cache-node-01`:

| Format | Ý nghĩa |
| --- | --- |
| `%s` | In đầy đủ |
| `%20s` | Độ rộng tối thiểu 20, căn phải |
| `%-20s` | Độ rộng tối thiểu 20, căn trái |
| `%.8s` | Tối đa 8 ký tự |
| `%20.8s` | Tối đa 8 ký tự, căn phải trong width 20 |
| `%-20.8s` | Tối đa 8 ký tự, căn trái trong width 20 |

Nếu nội dung dài hơn width, Formatter không tự cắt vì width chỉ là mức tối thiểu. Nếu precision được chỉ định, `Formattable` cần giới hạn nội dung theo precision.

### 4.1. Thứ tự xử lý thường dùng

Một implementation dễ hiểu có thể theo trình tự:

1. Chọn dạng thường hay alternate.
2. Áp dụng uppercase nếu được yêu cầu.
3. Cắt nội dung theo precision nếu precision không âm.
4. Tính padding dựa trên width.
5. Đệm bên trái hoặc bên phải theo `LEFT_JUSTIFY`.
6. Ghi chuỗi kết quả vào formatter.

Đặt precision trước padding để width mô tả vùng hiển thị sau khi nội dung đã được rút gọn.

### 4.2. Chú ý Unicode khi cắt chuỗi

`String.length()` đếm đơn vị UTF-16 (`char`), không phải số Unicode code point mà người đọc nhìn thấy. Nếu cắt đúng giữa một cặp surrogate, kết quả có thể chứa một nửa ký tự supplementary.

Với value object có thể chứa ký tự ngoài BMP, nên tránh cắt giữa high surrogate và low surrogate. Ví dụ dưới đây xử lý trường hợp đó trong khi vẫn giữ tương thích với Java 5.

## 5. Ví dụ hoàn chỉnh: ServiceEndpoint triển khai Formattable

Ta tạo value object bất biến đại diện endpoint dịch vụ. Dạng thường hiển thị gọn; dạng alternate hiển thị nhãn trường đầy đủ.

Tạo tệp `ServiceEndpoint.java`:

```java
import java.util.Formattable;
import java.util.FormattableFlags;
import java.util.Formatter;
import java.util.Locale;

public final class ServiceEndpoint implements Formattable {

    private final String host;
    private final int port;
    private final String state;

    public ServiceEndpoint(String host, int port, String state) {
        if (host == null) {
            throw new NullPointerException("host");
        }
        if (state == null) {
            throw new NullPointerException("state");
        }
        if (port < 1 || port > 65535) {
            throw new IllegalArgumentException("invalid port");
        }

        this.host = host;
        this.port = port;
        this.state = state;
    }

    public void formatTo(
            Formatter formatter,
            int flags,
            int width,
            int precision) {

        boolean leftJustify =
                (flags & FormattableFlags.LEFT_JUSTIFY) != 0;
        boolean uppercase =
                (flags & FormattableFlags.UPPERCASE) != 0;
        boolean alternate =
                (flags & FormattableFlags.ALTERNATE) != 0;

        String text;
        if (alternate) {
            text = "ServiceEndpoint[host=" + host
                    + ", port=" + port
                    + ", state=" + state + "]";
        } else {
            text = host + ":" + port + " (" + state + ")";
        }

        if (uppercase) {
            Locale locale = formatter.locale();
            if (locale == null) {
                locale = Locale.getDefault();
            }
            text = text.toUpperCase(locale);
        }

        if (precision >= 0 && text.length() > precision) {
            text = truncateWithoutSplittingSurrogate(text, precision);
        }

        int padding = width > text.length()
                ? width - text.length()
                : 0;

        StringBuilder output = new StringBuilder();

        if (!leftJustify) {
            appendSpaces(output, padding);
        }

        output.append(text);

        if (leftJustify) {
            appendSpaces(output, padding);
        }

        // Đối số là String, nên lời gọi này không gọi lại Formattable.
        formatter.format("%s", output.toString());
    }

    private static void appendSpaces(StringBuilder target, int count) {
        for (int i = 0; i < count; i++) {
            target.append(' ');
        }
    }

    private static String truncateWithoutSplittingSurrogate(
            String value,
            int precision) {

        int end = precision;

        if (end > 0
                && end < value.length()
                && Character.isHighSurrogate(value.charAt(end - 1))
                && Character.isLowSurrogate(value.charAt(end))) {
            end--;
        }

        return value.substring(0, end);
    }

    @Override
    public String toString() {
        return host + ":" + port;
    }
}
```

Các điểm đáng chú ý:

- Lớp giữ trạng thái bất biến để việc định dạng không làm thay đổi đối tượng.
- Các cờ được kiểm tra độc lập bằng bitmask.
- `ALTERNATE` chọn một cấu trúc biểu diễn khác.
- `UPPERCASE` dùng locale của formatter.
- Precision được áp dụng trước width.
- Hàm cắt chuỗi tránh tách một cặp surrogate.
- `formatter.format("%s", output.toString())` ghi một `String`, không gọi lại `formatTo()` của endpoint.

### 5.1. Sử dụng với printf và String.format

Tạo tệp `FormattableDemo.java`:

```java
import java.util.Locale;

public class FormattableDemo {

    public static void main(String[] args) {
        ServiceEndpoint endpoint =
                new ServiceEndpoint(
                        "api.example.test",
                        8443,
                        "ready"
                );

        System.out.printf("default : %s%n", endpoint);
        System.out.printf("upper   : %S%n", endpoint);
        System.out.printf("alternate: %#s%n", endpoint);
        System.out.printf("column  : %-48.32s|%n", endpoint);
        System.out.printf("full    : %-#64.48S|%n", endpoint);

        String message = String.format(
                Locale.US,
                "endpoint=%s",
                endpoint
        );

        System.out.println(message);
    }
}
```

Ví dụ trên minh họa cùng một đối tượng được định dạng theo nhiều yêu cầu. `printf` ghi trực tiếp ra output; `String.format` tạo một chuỗi để truyền tiếp cho logger, response hoặc giao diện.

Biểu diễn chính xác phụ thuộc dữ liệu đầu vào và width/precision được yêu cầu. Width chỉ thêm khoảng trắng khi nội dung ngắn hơn; precision mới giới hạn độ dài nội dung.

## 6. Ghi kết quả vào Formatter đúng cách

`formatTo()` nhận chính `Formatter` đang thực hiện thao tác. Cách đơn giản là xây dựng chuỗi cuối cùng rồi ghi bằng:

```java
formatter.format("%s", renderedText);
```

Vì `renderedText` là `String`, conversion `%s` dùng quy tắc chuỗi thông thường và không gọi lại `Formattable` của đối tượng ban đầu.

Có thể truy cập `formatter.out()` để lấy `Appendable` đích. Tuy nhiên, `Appendable.append()` khai báo `IOException`, trong khi `formatTo()` không khai báo checked exception. Khi dùng trực tiếp `out()`, implementation phải quyết định cách xử lý IOException và lưu ý cơ chế ghi nhận lỗi của Formatter.

Không gọi `formatter.close()` bên trong `formatTo()`. Formatter thuộc caller; đóng nó có thể đóng luôn đích output mà caller vẫn cần sử dụng.

### 6.1. Không ghi thêm một newline tùy tiện

`formatTo()` chỉ nên tạo phần biểu diễn của đối tượng. Caller quyết định newline bằng `%n`:

```java
System.out.printf("endpoint=%s%n", endpoint);
```

Nếu implementation tự thêm newline, mọi nơi dùng `%s` đều có thể bị xuống dòng ngoài ý muốn, kể cả khi đang định dạng trong một bảng hoặc chuỗi dài.

## 7. Locale trong Formattable và printf

Locale ảnh hưởng các phép định dạng phụ thuộc ngôn ngữ, vùng và quy ước hiển thị. `Formatter` có thể được tạo với locale cụ thể hoặc nhận locale tại lời gọi `format`.

Ví dụ:

```java
System.out.printf(
        Locale.US,
        "endpoint=%S%n",
        endpoint
);

String text = String.format(
        Locale.US,
        "endpoint=%s",
        endpoint
);
```

Trong `formatTo()`, có thể đọc locale bằng `formatter.locale()`. Nếu giá trị là `null`, dùng `Locale.getDefault()` khi muốn phù hợp với default locale của JVM.

### 7.1. Locale cho hiển thị và locale cho dữ liệu máy đọc

Phân biệt hai mục tiêu:

- **Hiển thị cho người dùng:** dùng locale phù hợp với ngôn ngữ và vùng của người dùng.
- **Dữ liệu ổn định cho máy đọc:** dùng locale cố định và format được đặc tả rõ; không phụ thuộc locale mặc định của máy chạy.

Ví dụ số thập phân có thể dùng dấu phẩy hoặc dấu chấm tùy locale. Nếu chuỗi được gửi qua giao thức hoặc dùng làm dữ liệu trao đổi, không để locale máy chủ quyết định cấu trúc dữ liệu.

Với định dạng cần trung lập ngôn ngữ trên JDK hiện đại, có thể dùng `Locale.ROOT`. Khi code cần giữ tương thích Java 5, chọn một locale cố định đã thống nhất, chẳng hạn `Locale.US`, nếu quy ước của giao thức yêu cầu dấu thập phân kiểu US.

### 7.2. Uppercase cũng có thể phụ thuộc locale

Chuyển chữ hoa không phải lúc nào cũng là thay từng ký tự ASCII. Một số ngôn ngữ có quy tắc viết hoa riêng. Do đó, implementation dùng `String.toUpperCase(Locale)` thay vì `toUpperCase()` không tham số để caller kiểm soát được ngữ cảnh.

Nếu một identifier phải giữ nguyên quy tắc ASCII hoặc một bảng chữ cái cụ thể, nên định nghĩa rõ quy tắc chuyển đổi thay vì dựa vào locale hiển thị.

## 8. FormattableFlags không phải format string

Các cờ trong `formatTo()` là bitmask được Formatter diễn giải từ format string. Chúng không phải chuỗi `%s` hoàn chỉnh và cũng không phải tập option tùy ý do ứng dụng tự truyền.

Ví dụ:

| Format string | Thông tin nhận được |
| --- | --- |
| `%s` | Không cờ; width và precision không chỉ định |
| `%S` | `UPPERCASE` |
| `%-20s` | `LEFT_JUSTIFY`, width 20 |
| `%#s` | `ALTERNATE` |
| `%-#32.16S` | `LEFT_JUSTIFY`, `ALTERNATE`, `UPPERCASE`, width 32, precision 16 |

Không giả định flags chỉ có một giá trị. Luôn dùng phép AND để kiểm tra từng bit.

### 8.1. Không tự áp dụng width hai lần

Khi `formatTo()` đã tự đệm theo width, không gọi tiếp một format string khác có cùng width lên chuỗi kết quả. Làm vậy có thể tạo padding dư.

Trong ví dụ, `formatTo()` tính padding rồi gọi `formatter.format("%s", output.toString())` mà không truyền width hay precision lần nữa.

## 9. Lỗi định dạng thường gặp

Formatter có các exception thuộc nhóm `IllegalFormatException`, phần lớn là unchecked exception. Một số lỗi thường gặp:

| Exception | Nguyên nhân điển hình |
| --- | --- |
| `UnknownFormatConversionException` | Conversion không được hỗ trợ |
| `FormatFlagsConversionMismatchException` | Dùng flag không hợp lệ với conversion hoặc đối tượng |
| `MissingFormatArgumentException` | Format string cần đối số nhưng không được truyền |
| `IllegalFormatConversionException` | Kiểu đối số không phù hợp conversion |
| `IllegalFormatWidthException` | Width không hợp lệ |
| `IllegalFormatPrecisionException` | Precision không hợp lệ |
| `DuplicateFormatFlagsException` | Một flag bị lặp không hợp lệ |
| `MissingFormatWidthException` | Flag yêu cầu width nhưng width bị thiếu |

Ví dụ `#` dành cho dạng alternate của `Formattable`. Nếu truyền một `String` thông thường vào `%#s`, Formatter có thể ném `FormatFlagsConversionMismatchException`, vì `String` không triển khai `Formattable`.

### 9.1. Kiểm tra format string sớm

Nếu format string được cấu hình từ file hoặc template, nên kiểm tra nó trong quá trình khởi động hoặc test. Một lỗi định dạng có thể chỉ xuất hiện khi một nhánh log hoặc một loại dữ liệu hiếm được thực thi.

Với format string cố định trong code, compiler không kiểm tra đầy đủ mọi conversion và kiểu argument; test vẫn hữu ích để phát hiện mismatch.

### 9.2. Phân biệt lỗi định dạng và lỗi ghi output

`Formatter` cũng có thể ghi vào một `Appendable`, writer hoặc stream. Nếu đích output gặp `IOException`, `Formatter` có cơ chế lưu lỗi gần nhất qua `ioException()`.

Đây là nhóm lỗi I/O, khác với `IllegalFormatException`. Khi định dạng vào file hoặc writer, hãy kiểm tra lỗi ghi theo hợp đồng của destination và vòng đời tài nguyên.

## 10. Thread-safety và hiệu năng

`Formatter` không được thiết kế để nhiều thread gọi đồng thời trên cùng instance mà không có đồng bộ. Một instance giữ trạng thái như destination, locale và lỗi I/O gần nhất.

Các nguyên tắc thực tế:

- Tạo Formatter cục bộ cho mỗi thao tác hoặc bảo vệ instance dùng chung bằng đồng bộ phù hợp.
- Không chia sẻ một Formatter mutable giữa nhiều request đồng thời.
- Không dùng `ThreadLocal<Formatter>` một cách tùy tiện; cần quản lý destination, buffer và vòng đời thread pool.
- `Formattable` nên tránh side effect và không thay đổi state của đối tượng khi được định dạng.
- Không tạo chuỗi định dạng phức tạp trên hot path nếu ứng dụng không cần kết quả đó.

`String.format()` tiện lợi nhưng tạo chuỗi mới và có chi phí phân tích format string. Với log tần suất cao, ưu tiên logging có tham số hoặc cấu trúc phù hợp để tránh format khi log level bị tắt. Khi cần serialize dữ liệu, dùng serializer theo định dạng đích như JSON thay vì cố tạo JSON bằng `printf`.

## 11. An toàn khi dùng format string

Format string là chương trình định dạng nhỏ. Không dùng dữ liệu người dùng làm format string.

Sai:

```java
System.out.printf(userInput);
```

Nếu `userInput` chứa `%s`, `%d` hoặc các conversion khác, Formatter có thể yêu cầu argument không tồn tại hoặc tạo output ngoài dự kiến.

Đúng:

```java
System.out.printf("%s", userInput);
```

Với `Formattable`, không đưa bí mật như token, mật khẩu, connection string hoặc thông tin cá nhân vào alternate form chỉ vì nó được gọi là debug representation. Log và console cũng là nơi dữ liệu có thể được lưu giữ hoặc truy cập rộng.

Nên định nghĩa rõ trường nào được phép xuất hiện trong `%#s`. Alternate form nên bổ sung cấu trúc hữu ích, không trở thành đường vòng bỏ qua chính sách che dữ liệu.

## 12. Kiểm thử Formattable

Một implementation nên được kiểm tra riêng từng cờ và các tổ hợp thường dùng.

| Trường hợp | Điều cần xác nhận |
| --- | --- |
| `%s` | Dạng mặc định đúng |
| `%S` | Chữ hoa theo locale được truyền |
| `%#s` | Alternate form có nhãn trường |
| `%20s` | Căn phải và width tối thiểu |
| `%-20s` | Căn trái và width tối thiểu |
| `%.12s` | Precision giới hạn nội dung |
| `%-#32.16S` | Tổ hợp flags, width, precision |
| Nội dung chứa surrogate pair | Precision không cắt giữa cặp surrogate |
| Locale khác nhau | Hành vi chữ hoa và phần hiển thị theo locale |
| Nội dung dài hơn width | Không cắt chỉ vì width |
| `toString()` | Vẫn giữ biểu diễn mặc định độc lập |

Ví dụ test đơn giản:

```java
ServiceEndpoint endpoint =
        new ServiceEndpoint("api.example.test", 8443, "ready");

String shortForm = String.format("%s", endpoint);
String upperForm = String.format("%S", endpoint);
String alternate = String.format("%#s", endpoint);
String padded = String.format("%-32.16s", endpoint);

if (!shortForm.contains("api.example.test")) {
    throw new AssertionError("short form is incorrect");
}
if (!upperForm.equals(upperForm.toUpperCase(Locale.getDefault()))) {
    throw new AssertionError("uppercase form is incorrect");
}
if (!alternate.startsWith("ServiceEndpoint[")) {
    throw new AssertionError("alternate form is incorrect");
}
if (padded.length() != 32) {
    throw new AssertionError("width is incorrect");
}
```

Trong test uppercase, nếu dữ liệu có ký tự phụ thuộc locale, hãy truyền locale rõ ràng cho cả format và phép so sánh. Test nên xác nhận output đúng theo hợp đồng thay vì chỉ so sánh với một kết quả được tạo bằng cùng logic có thể đang sai.

## 13. Khi nào nên dùng Formattable?

`Formattable` hữu ích khi một kiểu dữ liệu thực sự có các cách hiển thị khác nhau và caller cần điều khiển chúng bằng format string.

Nên cân nhắc khi:

- Kiểu dữ liệu được in trong nhiều bảng hoặc báo cáo console.
- Có dạng ngắn và dạng chi tiết rõ ràng.
- Width, precision và uppercase có ý nghĩa với người dùng.
- Muốn các call site sử dụng chung một hợp đồng định dạng.
- Đối tượng là value object có state ổn định.

Không cần triển khai chỉ để thay `toString()` nếu không có nhu cầu định dạng theo flags. Một `toString()` rõ ràng thường đủ cho debug cơ bản.

Không dùng `Formattable` làm serializer giao thức. Format string phù hợp cho hiển thị; serialization cần schema, escaping, compatibility và quy tắc encoding rõ ràng.

## 14. Bài tập tự kiểm tra

1. `Formattable` được gọi trong trường hợp conversion nào?
2. `formatTo()` nhận bốn tham số nào?
3. `FormattableFlags.LEFT_JUSTIFY` tương ứng flag nào?
4. `%S` truyền thông tin gì cho `formatTo()`?
5. Cờ `#` cho phép một lớp tự định nghĩa điều gì?
6. Width khác precision như thế nào?
7. Vì sao width không tự cắt chuỗi dài?
8. Vì sao cần kiểm tra từng bit trong `flags`?
9. Vì sao `formatter.locale()` có thể trả `null`?
10. Vì sao không nên dùng `toUpperCase()` không tham số trong implementation?
11. Vì sao không gọi `formatter.close()` bên trong `formatTo()`?
12. Tại sao `formatter.format("%s", renderedText)` không gọi lại `Formattable` ban đầu?
13. Vì sao không nên chia sẻ một Formatter giữa nhiều thread?
14. `FormatFlagsConversionMismatchException` có thể xuất hiện trong trường hợp nào?
15. Vì sao không dùng input người dùng làm format string?
16. Khi nào nên dùng serializer thay cho Formatter?

**Gợi ý đáp án:**

1. Khi đối số triển khai `Formattable` và được định dạng bằng `%s` hoặc `%S`.
2. `Formatter`, `flags`, `width`, `precision`.
3. Flag `-`, căn trái.
4. Cờ `UPPERCASE`.
5. Dạng biểu diễn thay thế của chính kiểu dữ liệu.
6. Width là độ rộng tối thiểu; precision là độ dài tối đa của nội dung.
7. Vì width chỉ yêu cầu vùng hiển thị tối thiểu; precision mới giới hạn nội dung.
8. Vì nhiều flag có thể kết hợp trong một bitmask.
9. Vì caller có thể không chỉ định locale riêng cho Formatter.
10. Vì kết quả phụ thuộc default locale của JVM.
11. Vì Formatter và destination thuộc caller; close có thể đóng luôn output.
12. Vì đối số được truyền tiếp là String, không phải đối tượng Formattable ban đầu.
13. Vì Formatter là mutable và không thread-safe.
14. Khi dùng flag không được hỗ trợ cho conversion hoặc đối tượng, ví dụ `%#s` với String thường.
15. Vì ký tự `%` trong input có thể bị diễn giải thành conversion.
16. Khi cần dữ liệu có schema, escaping và compatibility cho máy đọc như JSON.

## 15. Tài liệu tham khảo

- [Java SE API — Formattable](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formattable.html): hợp đồng `formatTo`.
- [Java SE API — FormattableFlags](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/FormattableFlags.html): các cờ căn trái, viết hoa và alternate.
- [Java SE API — Formatter](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html): format string, conversion, width, precision, locale và exception.
- [Java SE API — PrintStream](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/io/PrintStream.html): `printf` và `format`.
- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): `format` và chuyển đổi chữ hoa theo locale.

**Ghi nhớ:** `Formattable` cho phép value object kiểm soát cách `%s` và `%S` hiển thị thông qua `formatTo()`. Hãy xử lý độc lập các cờ `LEFT_JUSTIFY`, `UPPERCASE`, `ALTERNATE`, áp dụng precision trước width, tôn trọng locale và giữ `Formatter` thuộc quyền quản lý của caller. Dùng API này cho biểu diễn phục vụ con người; với dữ liệu máy đọc, hãy dùng định dạng có schema và serializer phù hợp.
