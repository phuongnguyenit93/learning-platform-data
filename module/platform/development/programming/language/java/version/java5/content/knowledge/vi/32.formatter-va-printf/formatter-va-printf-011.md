# Các nhóm IllegalFormatException

Các API `String.format`, `PrintStream.printf` và `Formatter` dùng format string để mô tả cách trình bày argument. Nếu format string sai cú pháp, dùng flag không hợp lệ hoặc yêu cầu conversion không tương thích với kiểu dữ liệu, Java ném các exception định dạng tại runtime. Phần lớn lỗi này thuộc nhánh `IllegalFormatException`, một unchecked exception kế thừa `IllegalArgumentException`.

Muốn xử lý đúng, cần nhận diện **format string sai ở đâu**: conversion không tồn tại, flag bị lặp hoặc không tương thích, width/precision không hợp lệ, thiếu argument hay argument sai kiểu. Bắt lớp cha có thể hữu ích tại ranh giới của template bên ngoài, nhưng không nên nuốt lỗi hoặc dựa vào chuỗi message để phân loại.

Bài thuộc chương **Formatter và printf** của module `JAVA_VERSION_JAVA5`. Nội dung tập trung vào các nhóm exception vẫn áp dụng trong Java hiện đại, cách tái hiện lỗi, cách sửa format string và cách kiểm thử template trước khi đưa vào vận hành.

## 1. Vị trí của `IllegalFormatException`

`IllegalFormatException` là lớp cha cho các lỗi do format specifier. Nó kế thừa `IllegalArgumentException`, vì vậy cũng là unchecked exception.

```text
IllegalArgumentException
├── IllegalFormatException
│   ├── DuplicateFormatFlagsException
│   ├── FormatFlagsConversionMismatchException
│   ├── IllegalFormatCodePointException
│   ├── IllegalFormatConversionException
│   ├── IllegalFormatFlagsException
│   ├── IllegalFormatPrecisionException
│   ├── IllegalFormatWidthException
│   ├── MissingFormatArgumentException
│   ├── MissingFormatWidthException
│   ├── UnknownFormatConversionException
│   └── UnknownFormatFlagsException
```

`IllegalFormatCodePointException` thuộc chính nhánh `IllegalFormatException`. Nó xảy ra khi conversion ký tự nhận một Unicode code point không hợp lệ.

Không phải mọi exception xuất hiện khi gọi `Formatter` đều thuộc nhóm này. Ví dụ lỗi I/O của đích ghi được báo qua `Formatter.ioException()`, còn lỗi từ `toString()` của object có thể là exception do chính object ném ra.

## 2. Nhìn lỗi theo vị trí trong format specifier

Một format specifier có dạng tổng quát:

```text
%[argument_index$][flags][width][.precision]conversion
```

| Thành phần | Nhóm lỗi thường gặp |
| --- | --- |
| Conversion | `UnknownFormatConversionException`, `IllegalFormatConversionException` |
| Flags | `UnknownFormatFlagsException`, `DuplicateFormatFlagsException`, `IllegalFormatFlagsException`, `FormatFlagsConversionMismatchException` |
| Width | `MissingFormatWidthException`, `IllegalFormatWidthException` |
| Precision | `IllegalFormatPrecisionException` |
| Argument | `MissingFormatArgumentException` |
| Giá trị ký tự `%c` | `IllegalFormatCodePointException` trong trường hợp code point không hợp lệ |

Phân biệt hai câu hỏi:

- **Format string có hợp lệ không?** Kiểm tra cú pháp conversion, flag, width và precision.
- **Argument có phù hợp không?** Kiểm tra số lượng argument và kiểu dữ liệu mà conversion yêu cầu.

Hai nhóm lỗi có cách sửa khác nhau. Thay kiểu argument không sửa được conversion không tồn tại; thêm argument cũng không sửa được flag không tương thích.

## 3. `UnknownFormatConversionException`: conversion không được hỗ trợ

Exception này xảy ra khi format string chứa conversion không được `Formatter` nhận diện.

Ví dụ:

```java
String result = String.format("status=%q", "ready");
```

`%q` không phải conversion chuẩn của `Formatter`, nên lời gọi ném `UnknownFormatConversionException`.

Cách sửa là chọn conversion được hỗ trợ, ví dụ `%s` cho chuỗi:

```java
String result = String.format("status=%s", "ready");
```

Đừng nhầm conversion không tồn tại với conversion hợp lệ nhưng sai kiểu argument. `%d` là conversion hợp lệ; nếu truyền `String` vào `%d`, lỗi thuộc `IllegalFormatConversionException`.

## 4. `UnknownFormatFlagsException`: flag không tồn tại

Flag là ký hiệu điều khiển cách trình bày, chẳng hạn `-`, `+`, `0`, `,`, `(`, `#` và `<`. `UnknownFormatFlagsException` mô tả trường hợp formatter nhận diện một tập flag có chứa ký hiệu không được hỗ trợ.

Một ký tự không hợp lệ trong format specifier có thể được phân loại thành conversion không biết hoặc flag không biết tùy vị trí parser nhận diện nó. Vì vậy, không nên mặc định mọi ký tự lạ sau `%` đều là flag; hãy xem `getFlags()` khi exception cụ thể là `UnknownFormatFlagsException`.

Ví dụ xử lý để chẩn đoán:

```java
try {
    renderConfiguredTemplate();
} catch (UnknownFormatFlagsException e) {
    logInvalidFlags(e.getFlags());
    throw e;
}
```

Không nên cố sửa bằng cách thêm argument. Lỗi nằm trong format string, trước khi formatter có thể xử lý argument.

## 5. `DuplicateFormatFlagsException`: flag bị lặp

Một flag chỉ được xuất hiện theo quy tắc của conversion; lặp lại cùng flag trong một specifier là lỗi.

Ví dụ:

```java
String result = String.format("%--10s", "Java");
```

Flag `-` bị lặp. Sửa bằng cách chỉ giữ một flag:

```java
String result = String.format("%-10s", "Java");
```

Exception cung cấp thông tin flag bị lặp qua `getFlags()`. Có thể dùng thông tin này cho chẩn đoán, nhưng không nên phân tích message hiển thị để suy ra nội dung format.

## 6. `IllegalFormatFlagsException`: tổ hợp flag không hợp lệ

Exception này khác với flag không tồn tại và flag bị lặp. Các flag riêng lẻ có thể hợp lệ nhưng tổ hợp được dùng với nhau lại không hợp lệ.

Ví dụ:

```java
String result = String.format("%+ d", 7);
```

Specifier có flag dấu cộng và flag khoảng trắng xung đột; formatter không thể áp dụng chúng theo một quy tắc hợp lệ. Hãy xác định mục tiêu trình bày rồi giữ tổ hợp cần thiết, ví dụ dấu cộng hoặc khoảng trắng:

```java
String withSign = String.format("%+d", 7);
String withSpace = String.format("% d", 7);
```

`IllegalFormatFlagsException` cung cấp tập flag liên quan qua `getFlags()`. Khi gặp lỗi, kiểm tra tổ hợp flag của conversion cụ thể thay vì chỉ kiểm tra từng flag riêng.

## 7. `FormatFlagsConversionMismatchException`: flag không hợp với conversion

Flag có thể hợp lệ nói chung nhưng không được hỗ trợ bởi conversion đang dùng.

Ví dụ:

```java
String result = String.format("%#s", "Java");
```

Flag `#` chỉ có ý nghĩa với một số conversion, chẳng hạn dạng alternate của số bát phân/hexadecimal hoặc một số dạng chuỗi đặc biệt. Nó không áp dụng cho `%s` thông thường, nên formatter ném `FormatFlagsConversionMismatchException`.

Sửa bằng cách bỏ flag không phù hợp:

```java
String result = String.format("%s", "Java");
```

Exception có thể cung cấp `getFlags()` và `getConversion()` để xác định cặp flag/conversion gây lỗi.

## 8. `MissingFormatWidthException`: flag cần width nhưng width bị thiếu

Một số flag chỉ có ý nghĩa khi có width. Ví dụ flag căn trái `-` cần một trường có độ rộng để căn:

```java
String result = String.format("%-s", "Java");
```

Specifier có `-` nhưng không chỉ định width, vì vậy formatter ném `MissingFormatWidthException`.

Thêm width để thể hiện mục tiêu:

```java
String result = String.format("%-10s", "Java");
```

Tương tự, zero padding cũng cần width:

```java
String padded = String.format("%08d", 42);
```

Width là độ rộng tối thiểu của trường kết quả; nó không giới hạn hoặc cắt dữ liệu đầu vào.

## 9. `IllegalFormatWidthException`: width ngoài phạm vi hỗ trợ

Width phải là số nguyên dương trong phạm vi được hỗ trợ. `IllegalFormatWidthException` được ném khi width có giá trị không hợp lệ hoặc vượt phạm vi.

Ví dụ tạo format string có width vượt giới hạn kiểu `int`:

```java
String result = String.format("%2147483648d", 7);
```

Không tạo width từ dữ liệu bên ngoài mà không kiểm tra giới hạn. Nếu width là tham số cấu hình, validate nó trước khi ghép vào template và đặt một mức tối đa phù hợp với kích thước output mà ứng dụng cho phép.

Đừng nhầm width bằng 0 với trường hợp này. Trong format string, ký tự `0` sau `%` có thể được hiểu là flag zero padding; nếu flag đó không có width, lỗi thường là `MissingFormatWidthException`.

## 10. `IllegalFormatPrecisionException`: precision không hợp lệ

Precision phải không âm và chỉ áp dụng cho conversion hỗ trợ nó. Ví dụ precision không được áp dụng cho conversion số nguyên `%d`:

```java
String result = String.format("%.2d", 7);
```

Lời gọi ném `IllegalFormatPrecisionException` vì conversion số nguyên này không nhận precision. Với `%f`, precision có ý nghĩa và xác định số chữ số sau dấu thập phân:

```java
String result = String.format("%.2f", 7.125);
```

Khi tạo format string động, giới hạn precision trước khi sử dụng. Precision quá lớn có thể làm output rất dài, tốn bộ nhớ và thời gian; không để người dùng tự do chọn giá trị không giới hạn.

## 11. `MissingFormatArgumentException`: thiếu argument

Exception này xảy ra khi format string có specifier cần argument nhưng danh sách argument không có giá trị tương ứng.

Ví dụ:

```java
String result = String.format("user=%s score=%d", "Mai");
```

Format string yêu cầu hai argument nhưng chỉ nhận một. Bổ sung argument còn thiếu:

```java
String result = String.format("user=%s score=%d", "Mai", 90);
```

Lỗi cũng xảy ra khi explicit index tham chiếu tới vị trí không tồn tại:

```java
String result = String.format("user=%2$s", "Mai");
```

`MissingFormatArgumentException` cung cấp format specifier gây lỗi qua `getFormatSpecifier()`. Khi template có nhiều conversion hoặc dùng index, hãy đối chiếu từng specifier với argument tương ứng.

Argument dư không phải lỗi: nếu format string dùng ít argument hơn số được truyền, các argument không được tham chiếu sẽ bị bỏ qua.

## 12. `IllegalFormatConversionException`: kiểu argument không tương thích

Conversion có thể hợp lệ nhưng không chấp nhận kiểu dữ liệu của argument tương ứng.

Ví dụ:

```java
String result = String.format("count=%d", "42");
```

`%d` yêu cầu argument số nguyên phù hợp, nhưng `"42"` là `String`. Formatter không tự parse chuỗi thành số; lời gọi ném `IllegalFormatConversionException`.

Nếu dữ liệu đầu vào là chuỗi số, parse và kiểm tra trước:

```java
String raw = "42";
int count = Integer.parseInt(raw);
String result = String.format("count=%d", count);
```

Exception cung cấp conversion và class của argument qua `getConversion()` và `getArgumentClass()`. Dùng thông tin này để chẩn đoán mapping giữa template và dữ liệu, không dùng nó để ép kiểu mù quáng.

Một object tùy chỉnh có thể được định dạng bằng `%s` thông qua `toString()`. Với conversion số, không giả định object có `toString()` chứa chữ số sẽ được chấp nhận như một kiểu số.

## 13. `IllegalFormatCodePointException`: code point ký tự không hợp lệ

Conversion `%c` nhận ký tự hoặc một số nguyên đại diện Unicode code point. Nếu giá trị nguyên không phải code point hợp lệ, formatter ném `IllegalFormatCodePointException`.

Ví dụ:

```java
String result = String.format("%c", 0x110000);
```

Giá trị `0x110000` vượt giới hạn code point Unicode `U+10FFFF`. Hãy kiểm tra bằng `Character.isValidCodePoint(int)` trước khi định dạng dữ liệu số thành ký tự:

```java
int codePoint = 0x1F600;
if (!Character.isValidCodePoint(codePoint)) {
    throw new IllegalArgumentException("Invalid Unicode code point");
}

String symbol = String.format("%c", codePoint);
```

Không nhầm code point với một UTF-16 `char`: một code point ngoài Basic Multilingual Plane cần hai `char` để biểu diễn trong UTF-16. Nếu xử lý văn bản Unicode, ưu tiên các API code point của `String` và `Character` thay vì giả định một ký tự luôn có đúng một `char`.

## 14. Các accessor hữu ích để chẩn đoán

Nhiều exception cung cấp trường dữ liệu có cấu trúc. Có thể ghi nhận chúng để tìm lỗi template:

| Exception | Accessor hữu ích |
| --- | --- |
| `UnknownFormatConversionException` | `getConversion()` |
| `UnknownFormatFlagsException` | `getFlags()` |
| `DuplicateFormatFlagsException` | `getFlags()` |
| `IllegalFormatFlagsException` | `getFlags()` |
| `FormatFlagsConversionMismatchException` | `getFlags()`, `getConversion()` |
| `IllegalFormatConversionException` | `getConversion()`, `getArgumentClass()` |
| `IllegalFormatPrecisionException` | `getPrecision()` |
| `IllegalFormatWidthException` | `getWidth()` |
| `MissingFormatArgumentException` | `getFormatSpecifier()` |
| `MissingFormatWidthException` | `getFormatSpecifier()` |
| `IllegalFormatCodePointException` | `getCodePoint()` |

Message của exception hữu ích khi đọc log cho con người, nhưng không nên dùng làm API để phân loại lỗi. Message có thể thay đổi theo JDK hoặc locale; hãy dựa vào class và accessor được tài liệu hóa.

## 15. Bắt exception ở đâu?

Vì `IllegalFormatException` là unchecked exception, compiler không bắt buộc caller phải catch. Với format string cố định trong code, tốt nhất phát hiện lỗi qua review và test. Với template lấy từ cấu hình hoặc tài nguyên bản địa hóa, có thể bắt ở ranh giới nạp template để báo cấu hình không hợp lệ:

```java
String render(String template, Object... arguments) {
    try {
        return String.format(Locale.ROOT, template, arguments);
    } catch (IllegalFormatException e) {
        throw new IllegalArgumentException(
            "Invalid message format template",
            e
        );
    }
}
```

Ví dụ chuyển exception sang lỗi cấu hình của ứng dụng và giữ nguyên cause để chẩn đoán. Trong hệ thống thật, cần gắn mã template hoặc tên resource vào log, nhưng tránh ghi dữ liệu nhạy cảm từ arguments.

Không nên:

- Catch `Exception` hoặc `RuntimeException` quá rộng rồi trả chuỗi rỗng.
- Bắt `IllegalFormatException` và tiếp tục xử lý output như thể format thành công.
- Phân tích `getMessage()` bằng regex để quyết định loại lỗi.
- Ghi nguyên argument vào log khi argument có thể chứa token, password hoặc dữ liệu cá nhân.

`IllegalFormatCodePointException` cũng nằm trong nhánh `IllegalFormatException`, vì vậy catch lớp cha bao phủ lỗi code point này.

## 16. Kiểm thử format template trước khi phát hành

Java không cung cấp một bước compile format string thành template có kiểm tra kiểu argument tại compile time. Phần lớn lỗi chỉ xuất hiện khi gọi `format` với dữ liệu thực tế. Vì vậy, template cố định và template tải từ resource đều nên được kiểm thử.

Checklist kiểm thử:

1. Gọi format với đúng số lượng và kiểu argument dự kiến.
2. Kiểm tra explicit argument index và relative index.
3. Kiểm tra mọi bản dịch/resource có cùng hợp đồng argument.
4. Kiểm tra các trường hợp `null`, chuỗi rỗng và giá trị biên.
5. Kiểm tra locale tường minh để output ổn định.
6. Kiểm tra conversion date/time với kiểu dữ liệu thật.
7. Kiểm tra format string không nhận trực tiếp từ user.

Ví dụ một kiểm tra đơn giản khi nạp template:

```java
static String validateAndRender(String template) {
    try {
        return String.format(
            Locale.ROOT,
            template,
            "sample-user",
            123
        );
    } catch (IllegalFormatException e) {
        throw new IllegalArgumentException(
            "Invalid template for user and count arguments",
            e
        );
    }
}
```

Đây chỉ là kiểm tra cho template có hợp đồng gồm một chuỗi và một số nguyên. Với template có nhiều loại argument hoặc conversion khác nhau, cần bộ dữ liệu kiểm thử tương ứng. Không có một danh sách argument giả định nào có thể xác thực mọi template tổng quát.

## 17. Template bản địa hóa và argument index

Khi cùng một thông điệp có nhiều ngôn ngữ, thứ tự từ trong câu có thể thay đổi. Explicit argument index giúp bản dịch thay đổi thứ tự mà không thay đổi dữ liệu truyền vào:

```java
String english = "User %1$s has %2$d messages";
String localized = "Có %2$d tin nhắn dành cho người dùng %1$s";

String a = String.format(Locale.ROOT, english, "Lan", 5);
String b = String.format(Locale.ROOT, localized, "Lan", 5);
```

Mọi bản dịch phải giữ cùng hợp đồng argument: `%1$s` vẫn là tên người dùng và `%2$d` vẫn là số lượng. Nếu một resource vô tình đổi `%2$d` thành `%2$s`, hoặc bỏ argument được yêu cầu, lỗi có thể chỉ xuất hiện khi ngôn ngữ đó được chọn.

Đừng kiểm tra bản dịch chỉ bằng cách đếm số dấu `%`. Các dạng `%%`, `%n`, explicit index và relative index có quy tắc riêng. Hãy format bằng bộ argument mẫu đúng kiểu và kiểm tra kết quả.

## 18. Chẩn đoán lỗi theo thứ tự

Khi gặp `IllegalFormatException`, có thể lần lượt kiểm tra:

| Bước | Câu hỏi | Ví dụ hướng xử lý |
| --- | --- | --- |
| 1 | Conversion có được hỗ trợ không? | Thay conversion lạ bằng `%s`, `%d`, `%f` phù hợp |
| 2 | Flags có tồn tại và không bị lặp không? | Bỏ flag lạ hoặc flag trùng |
| 3 | Tổ hợp flag có hợp lệ với nhau không? | Không dùng đồng thời `+` và khoảng trắng; không ghép `-` với `0` |
| 4 | Flag có tương thích conversion không? | Bỏ `#` khỏi `%s` thường |
| 5 | Flag yêu cầu width không? | Thêm width cho `-` hoặc `0` |
| 6 | Width và precision nằm trong phạm vi, conversion có hỗ trợ precision không? | Giới hạn giá trị; bỏ precision khỏi conversion số nguyên |
| 7 | Có đủ argument không? | Đối chiếu từng specifier và argument index |
| 8 | Kiểu argument có tương thích không? | Parse và validate dữ liệu trước khi format |
| 9 | Với `%c`, code point có hợp lệ không? | Dùng `Character.isValidCodePoint` |

Thứ tự này giúp tách lỗi cấu trúc template khỏi lỗi dữ liệu đầu vào. Khi template được sinh động, ghi nhận template identifier và vị trí specifier nếu có thể, nhưng không log toàn bộ argument nhạy cảm.

## 19. Bài thực hành

### Bài 1: Conversion không tồn tại

```java
String value = String.format("state=%q", "ready");
```

**Câu hỏi:** Nhóm exception nào phù hợp?

**Đáp án:** `UnknownFormatConversionException`, vì `%q` không phải conversion được hỗ trợ.

### Bài 2: Flag xung đột

```java
String value = String.format("%+ d", 12);
```

**Câu hỏi:** Vì sao format này không hợp lệ?

**Đáp án:** Flag `+` và flag khoảng trắng cùng yêu cầu cách biểu diễn dấu cho số không âm; formatter ném `IllegalFormatFlagsException`. Chọn một trong hai flag.

### Bài 3: Thiếu width

```java
String value = String.format("%-s", "Java");
```

**Đáp án:** `MissingFormatWidthException`, vì flag căn trái cần width. Dùng `%-10s` nếu muốn trường rộng tối thiểu 10 ký tự.

### Bài 4: Sai kiểu argument

```java
String value = String.format("total=%d", "120");
```

**Đáp án:** `IllegalFormatConversionException`. Parse chuỗi thành số trước rồi mới dùng `%d`.

### Bài 5: Precision không hỗ trợ

```java
String value = String.format("%.2d", 120);
```

**Đáp án:** `IllegalFormatPrecisionException`, vì conversion số nguyên `%d` không hỗ trợ precision.

### Bài 6: Code point ngoài Unicode

```java
String value = String.format("%c", 0x110000);
```

**Đáp án:** `IllegalFormatCodePointException`. Kiểm tra code point trước khi chuyển thành ký tự.

## 20. Quy tắc áp dụng trong Java hiện đại

1. Xem `IllegalFormatException` là lỗi format string hoặc hợp đồng argument, không phải lỗi I/O của đích ghi.
2. Phân biệt conversion không biết, flag không biết, flag trùng, tổ hợp flag xung đột và flag không tương thích conversion.
3. Dùng `MissingFormatWidthException` cho trường hợp flag cần width nhưng width vắng mặt; dùng `IllegalFormatWidthException` cho width ngoài phạm vi.
4. Dùng `IllegalFormatPrecisionException` khi precision không hợp lệ hoặc conversion không hỗ trợ precision.
5. Kiểm tra đủ argument và đúng kiểu; formatter không tự parse chuỗi số cho `%d`.
6. Kiểm tra Unicode code point trước khi dùng `%c` với dữ liệu số.
7. Dùng class và accessor như `getConversion()`, `getFlags()`, `getFormatSpecifier()` để chẩn đoán; không parse message.
8. Kiểm thử format string cố định và mọi template bản địa hóa bằng argument mẫu đúng kiểu.
9. Bắt `IllegalFormatException` tại ranh giới nạp template hoặc chuyển lỗi sang lỗi cấu hình có cause; không nuốt lỗi rồi tạo output giả.
10. Giới hạn width/precision khi format string được sinh từ cấu hình và không để dữ liệu user trở thành format string.

## Tài liệu API tham khảo

- [Formatter — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Formatter.html)
- [IllegalFormatException — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatException.html)
- [UnknownFormatFlagsException — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/UnknownFormatFlagsException.html)
- [IllegalFormatCodePointException — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/IllegalFormatCodePointException.html)

Các exception định dạng cho biết template sai cú pháp, dùng flag/conversion không tương thích hoặc không khớp với argument. Phân loại theo vị trí specifier, kiểm thử bằng dữ liệu đúng kiểu và giữ nguyên cause khi báo lỗi cấu hình sẽ giúp phát hiện lỗi sớm, thay vì để thông báo hỏng xuất hiện trong luồng chạy thật.
