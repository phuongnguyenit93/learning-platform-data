# Xử lý null và đối số không phù hợp

## 1. Phân biệt null và sai kiểu đối số

`Formatter` nhận các đối số dưới dạng `Object...`, sau đó kiểm tra từng đối số theo conversion specifier trong format string. Compiler thường không thể xác nhận rằng `%d` nhận đúng một số nguyên hay `%f` nhận đúng một số thực. Nhiều lỗi chỉ xuất hiện lúc chạy.

Hai trường hợp cần phân biệt:

- **Đối số null:** không có object để chuyển đổi. Formatter có quy tắc xử lý null riêng cho từng nhóm conversion.
- **Đối số khác null nhưng sai kiểu:** object tồn tại nhưng không tương thích với conversion, ví dụ truyền chuỗi `"42"` vào `%d`. Trường hợp này thường gây `IllegalFormatConversionException`.

Null không đồng nghĩa với sai kiểu. Với phần lớn conversion, Formatter có thể in chuỗi `null` khi đối số null. Riêng `%b` có quy tắc đặc biệt: đối số null cho kết quả `false`.

Bài thuộc chương **Formatter và printf** của module **JAVA_VERSION_JAVA5**. Nội dung tập trung vào cách xử lý null theo conversion, boxed primitive có thể null, mảng varargs null, thiếu/thừa đối số, sai kiểu, custom `Formattable`, kiểm tra dữ liệu trước khi định dạng và cách kiểm thử format string. Đây là kiến thức của `java.util.Formatter` từ Java 5 và vẫn áp dụng trong Java hiện đại.

## 2. Quy tắc null theo từng nhóm conversion

Với conversion hợp lệ, Formatter có quy tắc null được xác định trước:

| Conversion | Khi đối số là null |
|---|---|
| `%s` và `%S` | In `null`; dạng viết hoa có thể thành `NULL` |
| `%h` và `%H` | In `null` |
| `%b` và `%B` | In `false` hoặc `FALSE` |
| `%c` và `%C` | In `null` |
| `%d`, `%o`, `%x` | In `null` |
| `%e`, `%f`, `%g`, `%a` | In `null` |
| Nhóm `%t` và `%T` | In `null` |

Ví dụ:

~~~java
System.out.printf(
    "name=%s, enabled=%b, count=%d, ratio=%.2f%n",
    null,
    null,
    null,
    null
);
~~~

Đầu ra minh họa:

~~~text
name=null, enabled=false, count=null, ratio=null
~~~

Điều này không có nghĩa mọi giá trị null đều phù hợp với nghiệp vụ. Một báo cáo tài chính có số tiền null thường cần hiển thị placeholder hoặc báo lỗi dữ liệu rõ ràng thay vì để người đọc hiểu nhầm null là một giá trị hợp lệ.

Hãy phân biệt hai quyết định: Formatter có thể biểu diễn null như thế nào và ứng dụng có cho phép dữ liệu null ở vị trí đó hay không.

## 3. Quy tắc đặc biệt của %b và %B

`%b` không chuyển chuỗi thành boolean. Nó kiểm tra kiểu và trạng thái null của đối số:

- Đối số null cho kết quả `false`.
- Đối số kiểu `Boolean` cho kết quả theo giá trị của Boolean.
- Đối số khác null thuộc kiểu khác cho kết quả `true`.

Ví dụ:

~~~java
System.out.printf("%b%n", Boolean.TRUE);
System.out.printf("%b%n", Boolean.FALSE);
System.out.printf("%b%n", "false");
System.out.printf("%b%n", null);
~~~

Kết quả:

~~~text
true
false
true
false
~~~

Dòng thứ ba thường gây bất ngờ: chuỗi `"false"` là một object không null, không phải Boolean, nên `%b` in `true`. Formatter không gọi `Boolean.parseBoolean()`.

Nếu dữ liệu đầu vào là chuỗi và cần diễn giải thành boolean, hãy parse hoặc validate trước:

~~~java
String raw = "false";
boolean enabled = Boolean.parseBoolean(raw);

String message = String.format("enabled=%b", enabled);
~~~

`%B` áp dụng dạng viết hoa cho kết quả, ví dụ `TRUE` hoặc `FALSE`. Không dùng `%b` để kiểm tra một chuỗi có nội dung là `"true"` hay không.

## 4. Null với %s, %S và Formattable

`%s` là conversion tổng quát nên thường được dùng để hiển thị object. Quy tắc:

- Null được biểu diễn thành chuỗi `null`.
- Nếu object triển khai `Formattable`, Formatter gọi phương thức `formatTo` của object.
- Nếu object không triển khai `Formattable`, Formatter sử dụng `toString()`.
- `%S` viết hoa kết quả theo locale được dùng.

Ví dụ:

~~~java
String displayName = null;

System.out.printf("name=%s%n", displayName);
System.out.printf("name=%S%n", displayName);
~~~

Kết quả:

~~~text
name=null
name=NULL
~~~

Null không có phương thức `toString()` để gọi. Formatter xử lý null trực tiếp nên không phát sinh NullPointerException chỉ vì dùng `%s` với một đối số null.

### Formattable không thay đổi quy tắc cho null

Một lớp có thể triển khai `Formattable` để tự quyết định cách biểu diễn. Khi đối số là một instance của lớp đó, `%s` có thể gọi `formatTo(Formatter, flags, width, precision)`. Lớp tùy chỉnh có trách nhiệm xử lý flags, width và precision theo hợp đồng của nó.

Nếu chính đối số truyền vào là null, Formatter in `null`; không có instance nào để gọi `formatTo`. Điều này khác với việc một instance tồn tại nhưng một field bên trong instance là null: khi đó `formatTo` hoặc `toString()` của lớp quyết định cách biểu diễn field đó.

Không giả định mọi object đều tự định dạng giống nhau chỉ vì cùng dùng `%s`. Với dữ liệu nhạy cảm, hãy kiểm tra cách lớp định nghĩa `toString()` hoặc `Formattable` trước khi đưa object vào log.

## 5. Null với conversion số và ký tự

Các conversion số và ký tự cũng biểu diễn null thành chuỗi `null`:

~~~java
Integer quantity = null;
Double rate = null;
Character marker = null;

String line = String.format(
    "quantity=%d, rate=%f, marker=%c",
    quantity,
    rate,
    marker
);

System.out.println(line);
~~~

Đầu ra:

~~~text
quantity=null, rate=null, marker=null
~~~

Đây là điểm khác với một số thao tác Java thông thường: truyền một wrapper null làm đối số cho phương thức varargs không bắt buộc phải unbox nó. Formatter nhận tham chiếu null và áp dụng quy tắc null của conversion.

Nếu code unbox trước khi gọi Formatter, NullPointerException vẫn có thể xảy ra:

~~~java
Integer quantity = null;

int primitive = quantity; // NullPointerException trước khi format
System.out.printf("%d%n", primitive);
~~~

Tương tự, phép tính như `quantity + 1` yêu cầu unboxing và sẽ lỗi nếu quantity null. Formatter không thể xử lý một exception đã xảy ra trước khi lời gọi format bắt đầu.

Với nghiệp vụ bắt buộc phải có số, hãy kiểm tra null trước khi định dạng. Với dữ liệu tùy chọn, hãy quyết định placeholder, chuỗi rỗng hoặc nhãn chưa có dữ liệu.

## 6. Null với date/time conversion

Nhóm conversion ngày giờ `%t`/`%T` cũng biểu diễn đối số null thành `null`:

~~~java
java.util.Date createdAt = null;

String message = String.format(
    "createdAt=%tF %tT",
    createdAt,
    createdAt
);

System.out.println(message);
~~~

Kết quả:

~~~text
createdAt=null null
~~~

Khi đối số không null, nó vẫn phải thuộc kiểu ngày giờ được Formatter hỗ trợ. Ví dụ một chuỗi `"2026-12-05"` không tự động được parse thành ngày chỉ vì được truyền cho `%tF`.

Trong code hiện đại, nếu ứng dụng dùng `java.time`, hãy truyền đối tượng thời gian được Formatter hỗ trợ hoặc định dạng qua `DateTimeFormatter` theo quy tắc của domain. Không dùng format specifier như một parser.

## 7. Null format string khác null argument

Null ở vị trí format string là lỗi khác hoàn toàn null ở vị trí đối số.

Lời gọi có một đối số null:

~~~java
String value = String.format("%s", (Object) null);
~~~

Lời gọi trên tạo chuỗi `null`.

Trong khi đó:

~~~java
String value = String.format(null);
~~~

Format string null không mô tả được cách định dạng, vì vậy lời gọi ném `NullPointerException`. Formatter không thể suy ra format string từ các đối số.

Nếu format string đến từ cấu hình, hãy kiểm tra nó ngay khi nạp cấu hình. Nếu format string là bắt buộc:

~~~java
if (format == null) {
    throw new IllegalArgumentException("format không được null");
}

String result = String.format(format, arguments);
~~~

Dùng loại exception phù hợp với hợp đồng API của ứng dụng. Nếu null là lỗi lập trình nội bộ, có thể chọn một cách fail-fast nhất quán; nếu đó là dữ liệu cấu hình, thông báo nên chỉ rõ khóa cấu hình bị thiếu.

## 8. Một null argument và một null varargs array

Phương thức định dạng nhận đối số theo dạng varargs `Object...`. Cần phân biệt:

1. Một phần tử trong danh sách đối số có giá trị null.
2. Chính mảng `Object[]` chứa danh sách đối số là null.

Truyền một null argument rõ ràng:

~~~java
String value = String.format(
    "value=%s",
    (Object) null
);
~~~

Kết quả là `value=null`.

Nếu truyền trực tiếp một biến mảng varargs null:

~~~java
Object[] arguments = null;
String value = String.format("value=%s", arguments);
~~~

Formatter nhận mảng đối số null thay vì một mảng có một phần tử null. Việc xử lý có thể phát sinh NullPointerException khi thư viện duyệt danh sách đối số.

Để truyền một phần tử null, ép kiểu thành `Object` như ví dụ đầu. Để biểu diễn không có đối số, truyền một mảng rỗng hoặc gọi format string không cần placeholder:

~~~java
String noArguments = String.format("Ready");
String emptyArguments = String.format("Ready", new Object[0]);
~~~

Tránh lời gọi mơ hồ với literal `null` trong vị trí varargs. Viết rõ kiểu đối số giúp người đọc và compiler hiểu đúng ý định.

## 9. Thiếu đối số và thừa đối số

Mỗi conversion specifier tiêu thụ một đối số, trừ các specifier không cần argument như `%%` và `%n`.

Nếu format string cần nhiều đối số hơn số được truyền, Formatter ném `MissingFormatArgumentException`:

~~~java
String result = String.format(
    "name=%s, age=%d",
    "An"
);
~~~

Ở đây `%d` không có đối số tương ứng.

Nếu có nhiều đối số hơn số specifier tiêu thụ, các đối số dư bị bỏ qua:

~~~java
String result = String.format(
    "name=%s",
    "An",
    25,
    true
);
~~~

Kết quả là `name=An`. Các đối số `25` và `true` không tự được thêm vào cuối chuỗi.

Việc đối số dư bị bỏ qua có thể khiến lỗi gọi hàm khó nhận ra. Nếu một API nghiệp vụ yêu cầu chính xác số trường, hãy kiểm tra số lượng trước khi gọi Formatter hoặc dùng một lớp tạo thông báo có kiểu rõ ràng.

### Argument index không hợp lệ

Chỉ số argument tường minh bắt đầu từ 1:

~~~java
String result = String.format("%0$s", "An");
~~~

Chỉ số 0 không hợp lệ và gây `IllegalFormatArgumentIndexException`.

Nếu chỉ số lớn hơn số đối số có sẵn, Formatter không tìm được argument tương ứng và ném `MissingFormatArgumentException`.

## 10. Đối số sai kiểu: IllegalFormatConversionException

Null được xử lý theo quy tắc riêng. Một object không null nhưng không tương thích với conversion sẽ gây `IllegalFormatConversionException`.

Ví dụ:

~~~java
String result = String.format(
    "age=%d",
    "twenty"
);
~~~

`%d` yêu cầu kiểu số nguyên được hỗ trợ; chuỗi `"twenty"` không được parse tự động.

Một số trường hợp sai kiểu:

| Conversion | Đối số không phù hợp | Vì sao |
|---|---|---|
| `%d` | `"42"` | Chuỗi không phải kiểu số nguyên được hỗ trợ |
| `%f` | `"3.14"` | Chuỗi không phải kiểu số thực được hỗ trợ |
| `%c` | Một object tùy ý | Không phải ký tự hoặc kiểu số được hỗ trợ |
| `%tF` | `"2026-12-05"` | Chuỗi không tự được parse thành ngày |
| `%x` | Một object không phải kiểu số nguyên được hỗ trợ | Conversion hexadecimal yêu cầu giá trị số nguyên phù hợp |

Không dựa vào việc một lớp có kế thừa `Number` để kết luận mọi conversion số đều chấp nhận nó. Formatter có danh sách kiểu được hỗ trợ cho từng conversion. Khi cần, hãy chuyển đổi rõ ràng sang kiểu chuẩn phù hợp trước khi định dạng.

## 11. Parse dữ liệu trước khi định dạng

Formatter là công cụ chuyển giá trị thành văn bản, không phải parser. Nếu đầu vào là chuỗi, hãy parse và xử lý lỗi trước:

~~~java
String rawAge = "42";

int age = Integer.parseInt(rawAge);

String message = String.format(
    "age=%d",
    age
);
~~~

Nếu dữ liệu có thể sai:

~~~java
String rawAge = "unknown";
String message;

try {
    int age = Integer.parseInt(rawAge);
    message = String.format("age=%d", age);
} catch (NumberFormatException e) {
    message = String.format("age=%s", "not available");
}
~~~

Không truyền trực tiếp chuỗi số vào `%d` hoặc `%f` với kỳ vọng Formatter tự chuyển kiểu. Chuyển đổi kiểu cần diễn ra ở bước parse, nơi ứng dụng có thể xác định dữ liệu hợp lệ hay không.

Với số thập phân chính xác, cân nhắc `BigDecimal` và quy tắc rounding nghiệp vụ. Với ngày giờ, parse bằng API ngày giờ phù hợp rồi mới định dạng.

## 12. Xử lý null theo hợp đồng nghiệp vụ

Có ba cách xử lý phổ biến, tùy ý nghĩa của null:

**Null được phép và cần hiển thị rõ:** dùng conversion trực tiếp nếu chuỗi `null` phù hợp với người đọc.

~~~java
String display = String.format("nickname=%s", nickname);
~~~

**Null được phép nhưng cần placeholder thân thiện:** chuẩn hóa giá trị trước khi format.

~~~java
String safeNickname = nickname == null
    ? "(chua cap nhat)"
    : nickname;

String display = String.format(
    "nickname=%s",
    safeNickname
);
~~~

**Null không hợp lệ:** kiểm tra và báo lỗi trước khi format.

~~~java
if (accountId == null) {
    throw new IllegalArgumentException(
        "accountId là bắt buộc"
    );
}

String display = String.format(
    "account=%s",
    accountId
);
~~~

Không chọn một chính sách chung cho tất cả field. Một mô tả tùy chọn có thể chấp nhận placeholder, trong khi mã giao dịch hoặc số tiền có thể là bắt buộc.

Hãy giữ quy tắc null ở tầng domain hoặc ranh giới dữ liệu. Nếu mỗi lời gọi Formatter tự quyết định khác nhau, các thông báo có thể không nhất quán và lỗi dữ liệu bị che khuất.

## 13. Các exception thường gặp khi format

Các lỗi định dạng thường là unchecked exception thuộc nhóm `IllegalFormatException`. Bảng sau tập trung vào các lỗi liên quan trực tiếp đến đối số:

| Exception | Nguyên nhân | Cách xử lý |
|---|---|---|
| `MissingFormatArgumentException` | Thiếu đối số cho specifier hoặc index tham chiếu không tồn tại | Đối chiếu format string với danh sách arguments |
| `IllegalFormatConversionException` | Kiểu đối số không phù hợp conversion | Parse hoặc chuyển sang kiểu được hỗ trợ |
| `IllegalFormatArgumentIndexException` | Argument index không hợp lệ, ví dụ 0 | Dùng index bắt đầu từ 1 |
| `UnknownFormatConversionException` | Conversion không được hỗ trợ hoặc format string bị hỏng | Sửa format string, không dùng input tùy ý làm format |
| `IllegalFormatPrecisionException` | Precision không hợp lệ với conversion | Chọn precision theo loại conversion |
| `FormatFlagsConversionMismatchException` | Flag không tương thích conversion | Bỏ flag hoặc đổi conversion |
| `NullPointerException` | Format string hoặc varargs array null trong lời gọi không hợp lệ | Kiểm tra format và cách truyền varargs |

Null argument riêng lẻ không nhất thiết gây exception. Ví dụ `%s`, `%d` hoặc `%f` có thể in `null`; `%b` in `false`. Đừng bắt `NullPointerException` để xử lý một null argument vốn đã được Formatter hỗ trợ.

Không nên bắt `IllegalFormatException` rồi trả về một chuỗi rỗng mà không ghi nhận lỗi. Format string sai thường là lỗi cấu hình hoặc lỗi lập trình cần được phát hiện sớm.

## 14. Kiểm tra format string trước khi dùng

Format string cố định trong source code có thể được kiểm tra bằng test. Một bộ test nên bao gồm:

- Dữ liệu bình thường đúng kiểu.
- Null cho từng conversion mà ứng dụng thực sự sử dụng.
- Giá trị biên như số âm, số rất lớn, chuỗi rỗng và chuỗi dài.
- Locale được hỗ trợ.
- Đối số thiếu, dư hoặc sai kiểu ở các helper nhận format động.
- Format string có argument index và reuse flag.

Ví dụ test đơn giản không cần framework cụ thể:

~~~java
String actual = String.format(
    "name=%s, active=%b, count=%d",
    "An",
    Boolean.TRUE,
    Integer.valueOf(3)
);

if (!"name=An, active=true, count=3".equals(actual)) {
    throw new AssertionError(actual);
}
~~~

Với null:

~~~java
String actual = String.format(
    "name=%s, active=%b",
    (Object) null,
    (Object) null
);

if (!"name=null, active=false".equals(actual)) {
    throw new AssertionError(actual);
}
~~~

Trong dự án thật, dùng framework test của dự án và đặt test cạnh helper định dạng. Test nên kiểm tra cả nội dung kết quả lẫn trường hợp lỗi mong đợi.

## 15. Không dùng dữ liệu người dùng làm format string

Format string quyết định cách diễn giải dấu `%`. Nếu dùng trực tiếp nội dung không tin cậy làm format:

~~~java
String userInput = "Hello %s %s";
String result = String.format(userInput, "An");
~~~

Lời gọi trên thiếu đối số cho specifier thứ hai và gây `MissingFormatArgumentException`.

Nếu user input chứa conversion khác, nó có thể khiến Formatter diễn giải một đối số theo cách không mong muốn hoặc phát sinh lỗi. Giữ format string do chương trình kiểm soát và truyền input như một argument:

~~~java
String userInput = "Hello %s %n";
String result = String.format(
    "Message: %s",
    userInput
);
~~~

Ở đây `%s` trong dữ liệu đầu vào chỉ là ký tự bình thường. Formatter không phân tích đệ quy nội dung của argument như một format string mới.

Nếu kết quả được đưa vào HTML, SQL, shell hoặc URL, vẫn cần escaping hoặc parameterization theo đúng đích. Formatter không phải cơ chế chống injection cho các ngữ cảnh đó.

## 16. Format object và toString có thể gây bất ngờ

`%s` gọi `Formattable.formatTo` hoặc `toString()` tùy object. Vì vậy, nội dung xuất ra phụ thuộc cách lớp định nghĩa biểu diễn:

- Một object có thể chỉ in tên ngắn.
- Một object khác có thể in toàn bộ field.
- Một object có thể vô tình đưa token hoặc thông tin nội bộ vào log.
- Một object có thể trả chuỗi rất dài hoặc biểu diễn không ổn định.

Không dùng `%s` trên object nhạy cảm nếu chưa xem xét `toString()`. Hãy tạo DTO hoặc phương thức hiển thị riêng chỉ chứa các field được phép:

~~~java
String safeUser = user.getDisplayName();

String logLine = String.format(
    "user=%s",
    safeUser
);
~~~

Với mảng, `%s` thường gọi `toString()` của chính object mảng và không tự liệt kê các phần tử. Nếu muốn hiển thị nội dung mảng, dùng `Arrays.toString` hoặc `Arrays.deepToString` cho mảng lồng nhau, rồi truyền kết quả vào `%s`.

## 17. Bảng quyết định xử lý null và mismatch

| Tình huống | Hành vi Formatter | Cách ứng dụng nên quyết định |
|---|---|---|
| Null với `%s` | In `null` | Giữ nguyên hoặc thay placeholder |
| Null với `%b` | In `false` | Xác định null có thực sự tương đương false trong domain không |
| Null với `%d`/`%f` | In `null` | Kiểm tra nếu số là bắt buộc |
| Null với `%t` | In `null` | Hiển thị nhãn chưa có thời gian nếu phù hợp |
| Chuỗi `"42"` với `%d` | Sai kiểu | Parse thành số trước |
| Chuỗi `"false"` với `%b` | In `true` vì chuỗi không null | Parse thành Boolean trước |
| Thiếu đối số | `MissingFormatArgumentException` | Kiểm tra số lượng và index |
| Dư đối số | Đối số dư bị bỏ qua | Rà soát lời gọi nếu dư là ngoài ý muốn |
| Format string null | `NullPointerException` | Validate format trước khi gọi |
| Varargs array null | Có thể `NullPointerException` | Truyền mảng rỗng hoặc một null element có ép kiểu rõ ràng |

Bảng này là hướng dẫn chọn chính sách, không thay thế hợp đồng của từng conversion. Khi dùng flag, width hoặc precision đặc biệt, hãy kiểm tra thêm tính hợp lệ của tổ hợp format.

## 18. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Nghĩ mọi null đều gây `NullPointerException` | Bỏ lỡ quy tắc null mà Formatter hỗ trợ | Phân biệt null argument với null format string |
| Nghĩ `%b` parse chuỗi `"false"` | Chuỗi `"false"` lại hiển thị `true` | Parse boolean trước khi format |
| Nghĩ `%d` tự parse chuỗi số | `IllegalFormatConversionException` | Dùng `Integer.parseInt` hoặc kiểu số phù hợp |
| Nghĩ null wrapper luôn bị unbox khi truyền varargs | Dự đoán sai hành vi | Formatter nhận wrapper null như một object null |
| Unbox wrapper trước khi format mà không kiểm tra | NullPointerException xảy ra trước Formatter | Validate hoặc dùng placeholder |
| Truyền literal `null` mơ hồ cho varargs | Có thể truyền null array ngoài ý muốn | Ép kiểu `(Object) null` nếu muốn một null argument |
| Thiếu argument nhưng không có test | Lỗi chỉ xuất hiện lúc chạy | Test format string với bộ dữ liệu đại diện |
| Dư arguments mà nghĩ sẽ tự nối vào output | Dữ liệu bị bỏ qua | Kiểm tra hợp đồng số lượng đối số |
| Dùng user input làm format string | Lỗi specifier hoặc diễn giải ngoài dự kiến | Dùng format cố định và truyền input làm argument |
| Tin `%s` luôn tạo biểu diễn an toàn | Có thể rò rỉ qua `toString()` | Dùng biểu diễn đã lọc field |
| Bắt mọi runtime exception rồi trả chuỗi rỗng | Che lỗi cấu hình và lỗi lập trình | Báo lỗi rõ ràng và sửa format/argument |

## 19. Ví dụ thực hành: định dạng hồ sơ có field tùy chọn

Ví dụ sau tách dữ liệu bắt buộc và tùy chọn trước khi định dạng:

~~~java
public final class ProfileMessage {

    public static String format(
            String accountId,
            String displayName,
            Integer age,
            Boolean active) {

        if (accountId == null || accountId.length() == 0) {
            throw new IllegalArgumentException(
                "accountId là bắt buộc"
            );
        }

        String safeName = displayName == null
            ? "(chua cap nhat)"
            : displayName;

        String ageText = age == null
            ? "unknown"
            : String.format("%d", age);

        String activeText = active == null
            ? "not set"
            : String.format("%b", active);

        return String.format(
            "account=%s, name=%s, age=%s, active=%s",
            accountId,
            safeName,
            ageText,
            activeText
        );
    }

    public static void main(String[] args) {
        String message = format(
            "ACC-100",
            null,
            null,
            Boolean.FALSE
        );

        System.out.println(message);
    }
}
~~~

Đầu ra:

~~~text
account=ACC-100, name=(chua cap nhat), age=unknown, active=false
~~~

Ví dụ không để Formatter tự quyết định toàn bộ ý nghĩa của null. Mỗi field được xử lý theo hợp đồng:

- `accountId` bắt buộc nên bị từ chối nếu null hoặc rỗng.
- `displayName` là tùy chọn nên dùng placeholder.
- `age` null được hiển thị bằng nhãn `unknown`.
- `active` null được phân biệt với `false` bằng nhãn `not set`.

Cách này tránh nhập nhằng giữa “không có dữ liệu” và một giá trị boolean false hợp lệ.

## 20. Bài tập tự kiểm tra

### Bài 1 — Null với %s

`String.format("name=%s", (Object) null)` cho kết quả gì?

**Đáp án:** `name=null`. Formatter biểu diễn null thành chuỗi `null` cho `%s`.

### Bài 2 — Null với %b

`String.format("%b", (Object) null)` cho kết quả gì?

**Đáp án:** `false`. `%b` có quy tắc riêng cho null.

### Bài 3 — Chuỗi false

`String.format("%b", "false")` trả `false` hay `true`?

**Đáp án:** `true`, vì đối số là một object không null và không phải Boolean. Formatter không parse chuỗi.

### Bài 4 — Wrapper null

`Integer count = null; String.format("%d", (Object) count)` có bắt buộc ném NullPointerException không?

**Đáp án:** Không. Wrapper null được truyền như một null argument; `%d` biểu diễn `null`. NPE xuất hiện nếu code unbox count trước khi gọi Formatter.

### Bài 5 — Sai kiểu

`String.format("%d", "42")` có tự chuyển chuỗi thành số 42 không?

**Đáp án:** Không. Nó ném `IllegalFormatConversionException`. Hãy parse chuỗi thành số trước.

### Bài 6 — Thiếu argument

Format string có hai specifier tiêu thụ đối số nhưng chỉ truyền một argument. Exception nào thường xuất hiện?

**Đáp án:** `MissingFormatArgumentException`.

### Bài 7 — Null varargs

Muốn truyền đúng một argument null cho `String.format`, nên viết cách nào rõ ràng?

**Đáp án:** `String.format("%s", (Object) null)`. Ép kiểu giúp compiler hiểu đây là một phần tử null, không phải toàn bộ mảng varargs null.

### Bài 8 — Format string không tin cậy

Vì sao không nên dùng trực tiếp input người dùng làm format string?

**Đáp án:** Dấu `%` trong input có thể được diễn giải thành conversion specifier, gây lỗi hoặc làm thay đổi cách tiêu thụ arguments. Giữ format string cố định và truyền input ở vị trí argument.

## 21. Ghi nhớ khi áp dụng trong Java hiện đại

**Null argument và đối số sai kiểu là hai tình huống khác nhau.** Formatter thường in `null` cho null ở các conversion như `%s`, `%h`, `%c`, `%d`, `%f` và `%t`; riêng `%b` trả `false`. Một wrapper như `Integer` có thể null khi truyền vào varargs mà không cần unbox, nhưng phép toán hoặc phép gán sang primitive trước khi format có thể ném `NullPointerException`.

Đối số không null nhưng sai kiểu gây `IllegalFormatConversionException`; thiếu đối số gây `MissingFormatArgumentException`. Format string null và varargs array null là lỗi ở cấp lời gọi, khác với một null element. Nếu muốn truyền một null argument, dùng ép kiểu `(Object) null` để thể hiện rõ ý định.

Hãy parse dữ liệu trước khi format, xác định null được phép hay bắt buộc ở từng field, giữ format string do chương trình kiểm soát và kiểm thử các trường hợp null, sai kiểu, thiếu/thừa argument, locale cùng giá trị biên. Formatter chỉ tạo biểu diễn văn bản; nó không thay thế validation nghiệp vụ hoặc cơ chế escaping của HTML, SQL, shell và giao thức.
