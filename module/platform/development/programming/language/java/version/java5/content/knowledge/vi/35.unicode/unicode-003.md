# Cặp surrogate cao, surrogate thấp

## 1. Vì sao Unicode cần cặp surrogate?

Java dùng UTF-16 để biểu diễn chuỗi. Kiểu `char` là một đơn vị mã 16 bit (UTF-16 code unit), không phải lúc nào cũng là một ký tự Unicode hoàn chỉnh.

Unicode có các code point từ `U+0000` đến `U+10FFFF`. Những giá trị thuộc Basic Multilingual Plane (BMP), ngoài vùng dành riêng cho surrogate, được biểu diễn bằng một `char`. Các code point bổ sung nằm ngoài BMP cần hai code unit UTF-16 ghép thành một cặp surrogate:

- **High surrogate** (surrogate cao): code unit đầu tiên của cặp.
- **Low surrogate** (surrogate thấp): code unit thứ hai của cặp.
- Cặp hợp lệ biểu diễn một code point từ `U+10000` đến `U+10FFFF`.

Cơ chế này giúp UTF-16 giữ được đơn vị mã 16 bit trong khi vẫn biểu diễn toàn bộ miền Unicode. Nó cũng giải thích vì sao `String.length()` có thể lớn hơn số code point trong chuỗi.

Bài thuộc chương **Unicode** của module **JAVA_VERSION_JAVA5**. Trọng tâm là nhận diện và ghép/tách cặp surrogate, phân biệt code unit với code point, dùng API `Character`/`String`/`StringBuilder` để duyệt văn bản, kiểm tra chuỗi UTF-16 không well-formed và tránh cắt đôi một ký tự supplementary. Các API Unicode này được đưa vào từ Java 5 và vẫn có giá trị trong Java hiện đại.

## 2. Phân biệt code unit, code point và ký tự người dùng nhìn thấy

Ba khái niệm thường bị gọi chung là “ký tự”, nhưng chúng không giống nhau:

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| UTF-16 code unit | Một đơn vị `char` 16 bit trong chuỗi Java | High surrogate hoặc low surrogate |
| Unicode code point | Một giá trị trong miền Unicode | `U+1F600` |
| Grapheme cluster | Đơn vị văn bản mà người dùng thường cảm nhận như một ký tự | Một emoji có variation selector hoặc chuỗi emoji ZWJ |

Ví dụ một khuôn mặt emoji có code point `U+1F600`. UTF-16 cần hai code unit để biểu diễn nó. Nhưng một emoji phức hợp có thể gồm nhiều code point kết hợp với nhau; vì vậy ngay cả `codePointCount()` cũng không phải phép đếm chính xác số ký tự hiển thị.

Trong Java:

- `char` lưu một UTF-16 code unit.
- `int` thường được dùng để lưu một Unicode code point.
- `String` là dãy UTF-16 code unit.
- Một cặp surrogate hợp lệ gồm hai `char` nhưng biểu diễn một code point.

Khi xử lý văn bản, hãy chọn đúng đơn vị cho bài toán. Dùng `char` khi cần thao tác code unit; dùng `int`/code point khi cần xử lý ký tự Unicode bổ sung; dùng grapheme segmentation khi cần cắt hoặc đếm theo ký tự người dùng nhìn thấy.

## 3. Vùng giá trị của high surrogate và low surrogate

UTF-16 dành riêng hai dải giá trị trong BMP:

| Loại | Khoảng code unit | Vai trò |
|---|---|---|
| High surrogate | `U+D800` đến `U+DBFF` | Mở đầu một cặp |
| Low surrogate | `U+DC00` đến `U+DFFF` | Kết thúc một cặp |

Một high surrogate chỉ ghép với low surrogate đứng ngay sau nó. Một low surrogate chỉ hợp lệ trong cặp khi có high surrogate đứng ngay trước nó.

Các code unit nằm trong vùng surrogate không biểu diễn độc lập một Unicode scalar value. Chúng là thành phần kỹ thuật để mã hóa code point supplementary trong UTF-16.

Ví dụ code point `U+1F600` được biểu diễn bởi:

~~~text
High surrogate: U+D83D
Low surrogate:  U+DE00
Code point:     U+1F600
~~~

Không thể tùy ý ghép hai surrogate bất kỳ. Cặp phải có thứ tự high rồi low và từng giá trị phải thuộc đúng dải.

## 4. Công thức ghép cặp thành code point

Cho high surrogate `H` và low surrogate `L`, code point được tính theo công thức:

\[
CP = 0x10000 + ((H - 0xD800) \ll 10) + (L - 0xDC00)
\]

Trong đó:

- `H - 0xD800` lấy chỉ số của high surrogate trong dải 10 bit.
- `L - 0xDC00` lấy chỉ số của low surrogate trong dải 10 bit.
- Dịch high part sang trái 10 bit rồi ghép low part.
- Cộng `0x10000` để chuyển từ chỉ số supplementary sang miền code point.

Ví dụ:

~~~java
char high = '\uD83D';
char low = '\uDE00';

int codePoint = Character.toCodePoint(high, low);

System.out.printf("U+%X%n", codePoint); // U+1F600
~~~

`Character.toCodePoint(high, low)` là API chuẩn để ghép cặp. Chỉ gọi nó sau khi đã biết hai code unit tạo thành một cặp hợp lệ, hoặc kiểm tra bằng `Character.isSurrogatePair(high, low)`.

Có thể kiểm tra điều kiện:

~~~java
if (Character.isSurrogatePair(high, low)) {
    int codePoint = Character.toCodePoint(high, low);
    // xử lý codePoint
}
~~~

Không dùng phép cộng thủ công trong code nghiệp vụ nếu API chuẩn đã diễn đạt đúng ý định. Công thức hữu ích để hiểu cách mã hóa và kiểm tra kết quả trong bài học.

## 5. Công thức tách code point thành cặp surrogate

Với code point `CP` nằm trong miền supplementary `U+10000` đến `U+10FFFF`, đặt:

\[
V = CP - 0x10000
\]

Sau đó:

\[
H = 0xD800 + (V \gg 10)
\]

\[
L = 0xDC00 + (V \mathbin{\&} 0x3FF)
\]

Java cung cấp `Character.toChars(int)` để chuyển code point thành một hoặc hai `char`:

~~~java
int codePoint = 0x1F600;

char[] units = Character.toChars(codePoint);

System.out.printf("%04X %04X%n",
    (int) units[0],
    (int) units[1]
);
~~~

Kết quả:

~~~text
D83D DE00
~~~

`Character.toChars()` trả về một `char[]`. Nếu code point thuộc BMP, mảng có một phần tử; nếu là supplementary, mảng có hai phần tử.

Có thể tạo String trực tiếp:

~~~java
String face = new String(Character.toChars(0x1F600));
System.out.println(face);
~~~

Cách này tránh phải tự ghép escape hoặc tự tính surrogate. Trước khi chuyển dữ liệu đến từ bên ngoài, cần xác nhận code point thuộc miền được phép và không phải giá trị surrogate đơn lẻ.

## 6. Code point và Unicode scalar value

Unicode code point là giá trị trong khoảng `U+0000` đến `U+10FFFF`. Trong miền đó, các giá trị `U+D800` đến `U+DFFF` được dành cho surrogate và không phải Unicode scalar value.

Phân biệt này quan trọng khi nhận code point từ API, file cấu hình hoặc dữ liệu mạng:

- `Character.isValidCodePoint(cp)` kiểm tra `0 <= cp <= 0x10FFFF`.
- Kiểm tra trên không loại trừ riêng vùng surrogate.
- Một Unicode scalar value phải là code point hợp lệ và nằm ngoài `U+D800..U+DFFF`.

Ví dụ helper:

~~~java
static boolean isUnicodeScalarValue(int codePoint) {
    return Character.isValidCodePoint(codePoint)
        && (codePoint < 0xD800 || codePoint > 0xDFFF);
}
~~~

Dùng kiểm tra scalar value khi ứng dụng yêu cầu một giá trị Unicode độc lập có thể được mã hóa hợp lệ, chẳng hạn trước khi gọi `Character.toChars()` hoặc khi xác thực dữ liệu giao thức.

Không nhầm một số nguyên nằm trong miền code point với một chuỗi UTF-16 đã được mã hóa đúng. Code point là một giá trị; chuỗi là dãy code unit và có thể chứa surrogate không ghép cặp.

## 7. Nhận diện surrogate bằng API Character

`Character` cung cấp các phương thức để nhận diện surrogate mà không cần tự viết so sánh số:

| API | Ý nghĩa |
|---|---|
| `Character.isHighSurrogate(ch)` | `ch` thuộc dải high surrogate |
| `Character.isLowSurrogate(ch)` | `ch` thuộc dải low surrogate |
| `Character.isSurrogate(ch)` | `ch` thuộc một trong hai dải surrogate |
| `Character.isSurrogatePair(high, low)` | Hai `char` tạo thành cặp đúng thứ tự |
| `Character.toCodePoint(high, low)` | Ghép cặp thành code point |
| `Character.charCount(codePoint)` | Số `char` cần cho code point: 1 hoặc 2 |
| `Character.isValidCodePoint(codePoint)` | Code point nằm trong miền Unicode |

Ví dụ:

~~~java
char first = '\uD83D';
char second = '\uDE00';

System.out.println(Character.isHighSurrogate(first)); // true
System.out.println(Character.isLowSurrogate(second)); // true
System.out.println(Character.isSurrogatePair(first, second)); // true
System.out.println(Character.charCount(0x1F600)); // 2
~~~

Các API này tránh việc lặp lại magic number trong code. Khi cần phân biệt Unicode scalar value với surrogate code point, kết hợp `isValidCodePoint` với phép loại trừ dải surrogate như mục trước.

## 8. String.length() và charAt() làm việc theo UTF-16 code unit

`String.length()` trả số UTF-16 code unit, không trả số code point:

~~~java
String face = new String(Character.toChars(0x1F600));
String text = "A" + face + "B";

System.out.println(text.length()); // 4
~~~

Chuỗi có bốn code unit: `A`, high surrogate, low surrogate, `B`; nhưng chỉ có ba code point.

`charAt(index)` trả về một `char` tại vị trí code unit:

~~~java
char high = text.charAt(1);
char low = text.charAt(2);

System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
~~~

Nếu coi mỗi `charAt()` là một ký tự hoàn chỉnh, chương trình sẽ xử lý một supplementary character thành hai phần rời. Điều đó có thể làm hỏng việc đếm, cắt chuỗi, kiểm tra ký tự hoặc hiển thị.

`charAt()` vẫn phù hợp khi bài toán thực sự cần code unit, ví dụ kiểm tra cặp surrogate hoặc thao tác ở mức UTF-16. Khi cần code point, dùng `codePointAt()`.

## 9. Đọc code point bằng String.codePointAt()

`String.codePointAt(index)` trả code point bắt đầu tại UTF-16 index được chỉ định. Nếu vị trí là high surrogate và code unit tiếp theo là low surrogate, API ghép hai code unit thành một code point. Nếu không có cặp hợp lệ, nó trả giá trị của code unit tại vị trí đó.

~~~java
String face = new String(Character.toChars(0x1F600));

int cp = face.codePointAt(0);

System.out.printf("U+%X%n", cp); // U+1F600
~~~

Index của `codePointAt()` vẫn là index UTF-16, không phải thứ tự code point. Với chuỗi có ký tự supplementary ở đầu, code point đầu tiên bắt đầu tại index `0`, nhưng code point tiếp theo có thể bắt đầu tại index `2`.

Các phương thức liên quan:

- `codePointAt(index)` đọc từ index đi tới.
- `codePointBefore(index)` đọc code point kết thúc ngay trước boundary.
- `codePointCount(beginIndex, endIndex)` đếm code point trong range UTF-16.
- `offsetByCodePoints(index, codePointOffset)` tính boundary sau khi dịch theo số code point.

Các phương thức này có mặt trong Java 5 và là nền tảng để xử lý supplementary character mà không tự ghép surrogate.

### Duyệt bằng Stream trong Java 8+

Java 8 bổ sung `String.codePoints()` để tạo `IntStream` gồm các code point:

~~~java
text.codePoints().forEach(codePoint ->
    System.out.printf("U+%X%n", codePoint)
);
~~~

Phân biệt với `String.chars()`: `chars()` tạo stream các giá trị UTF-16 code unit, nên một surrogate pair vẫn xuất hiện thành hai phần tử. `codePoints()` ghép cặp hợp lệ thành một phần tử code point. Nếu cần tương thích Java 5, dùng vòng lặp `codePointAt()` kết hợp `Character.charCount()` ở mục tiếp theo.

## 10. Duyệt chuỗi theo code point từ trái sang phải

Để duyệt toàn bộ chuỗi theo code point, dùng `codePointAt()` và tăng index theo `Character.charCount()`:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.printf("U+%X%n", codePoint);

    index += Character.charCount(codePoint);
}
~~~

Kết quả:

~~~text
U+41
U+1F600
U+42
~~~

Không tăng index cố định bằng `1`, vì code point supplementary chiếm hai code unit. `Character.charCount(codePoint)` trả `1` cho giá trị nằm trong BMP và `2` cho supplementary code point.

Nếu chuỗi chứa surrogate không ghép cặp, các API code point của Java vẫn xử lý code unit đơn lẻ như một giá trị đơn vị; chúng không tự xác thực toàn chuỗi. Nếu ứng dụng yêu cầu UTF-16 well-formed, hãy xác thực trước khi xử lý.

## 11. Duyệt ngược bằng codePointBefore()

Khi duyệt từ cuối chuỗi về đầu, dùng `codePointBefore(index)` và lùi theo số code unit của code point vừa đọc:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = text.length(); index > 0;) {
    int codePoint = text.codePointBefore(index);

    System.out.printf("U+%X%n", codePoint);

    index -= Character.charCount(codePoint);
}
~~~

Kết quả:

~~~text
U+42
U+1F600
U+41
~~~

`codePointBefore(index)` kiểm tra code unit ngay trước boundary. Nếu code unit trước đó là low surrogate và code unit đứng trước nó là high surrogate, hai phần được ghép thành một code point.

Khi duyệt ngược, biến `index` luôn là boundary ở phía sau phần đã đọc. Không dùng `charAt(index - 1)` rồi lùi một đơn vị nếu cần xử lý code point supplementary.

## 12. Đếm và dịch chuyển theo code point

Dùng `codePointCount(beginIndex, endIndex)` để đếm code point trong một range:

~~~java
String face = new String(Character.toChars(0x1F600));
String text = "A" + face + "B";

int codeUnits = text.length();
int codePoints = text.codePointCount(0, text.length());

System.out.println(codeUnits); // 4
System.out.println(codePoints); // 3
~~~

Để lấy boundary sau một số code point:

~~~java
int end = text.offsetByCodePoints(0, 2);
String firstTwoCodePoints = text.substring(0, end);
~~~

`offsetByCodePoints` nhận index UTF-16 ban đầu và số code point cần dịch, trả về index UTF-16 mới. Kết quả có thể tăng hai đơn vị cho một supplementary code point.

Các range truyền vào `codePointCount` vẫn dùng index UTF-16. Hãy kiểm tra boundary nằm trong `[0, length()]`; không truyền số code point như thể nó là index ký tự.

## 13. Tránh cắt đôi một cặp surrogate

Các thao tác dựa trên index UTF-16 có thể tạo chuỗi không well-formed nếu cắt giữa high và low surrogate.

Ví dụ:

~~~java
String face = new String(Character.toChars(0x1F600));

String broken = face.substring(0, 1);

System.out.println(broken.length()); // 1
System.out.println(Character.isHighSurrogate(broken.charAt(0))); // true
~~~

`substring(0, 1)` lấy high surrogate nhưng bỏ low surrogate. Kết quả vẫn là một Java `String`, nhưng dãy UTF-16 không còn cặp hoàn chỉnh.

Nếu muốn cắt theo code point, hãy tính boundary bằng `offsetByCodePoints`:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

int end = text.offsetByCodePoints(0, 2);
String firstTwo = text.substring(0, end);
~~~

Đoạn kết quả gồm `A` và supplementary code point đầy đủ.

Cắt theo code point vẫn có thể chia một grapheme cluster thành nhiều phần. Nếu mục tiêu là không cắt một ký tự mà người dùng cảm nhận như một đơn vị, cần phân đoạn theo grapheme cluster chứ không chỉ code point.

## 14. Xây dựng chuỗi từ code point với StringBuilder

`StringBuilder` hỗ trợ `appendCodePoint(int)` để thêm một code point mà không cần tự tạo cặp surrogate:

~~~java
StringBuilder result = new StringBuilder();

result.append('A');
result.appendCodePoint(0x1F600);
result.append('B');

String text = result.toString();

System.out.println(text.codePointCount(0, text.length())); // 3
~~~

`appendCodePoint()` tự ghi một code unit cho giá trị BMP hoặc hai code unit cho supplementary code point. Nó phù hợp khi đang xử lý các giá trị `int` biểu diễn code point.

Trước khi thêm dữ liệu đến từ nguồn không tin cậy, kiểm tra giá trị nằm trong miền Unicode và không phải surrogate code point nếu hợp đồng yêu cầu Unicode scalar value. Đừng ghép một `char` high hoặc low tùy ý rồi giả định builder tự xác thực cặp.

`StringBuilder` vẫn đánh index theo UTF-16. `length()`, `charAt()`, `insert()`, `delete()` và `replace()` không tự đổi sang hệ chỉ số code point.

## 15. Kiểm tra chuỗi có cặp surrogate well-formed

Java `String` có thể chứa code unit surrogate không ghép cặp. Nếu dữ liệu phải là UTF-16 well-formed, có thể kiểm tra toàn chuỗi:

~~~java
static boolean isWellFormedUtf16(String value) {
    if (value == null) {
        return false;
    }

    for (int i = 0; i < value.length();) {
        char current = value.charAt(i);

        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= value.length()
                    || !Character.isLowSurrogate(value.charAt(i + 1))) {
                return false;
            }

            i += 2;
        } else if (Character.isLowSurrogate(current)) {
            return false;
        } else {
            i++;
        }
    }

    return true;
}
~~~

Quy tắc của vòng lặp:

- Gặp high surrogate: phải có low surrogate ngay sau nó; nếu đúng, tiến hai code unit.
- Gặp low surrogate mà không được tiêu thụ như phần thứ hai của cặp: đó là low surrogate đơn lẻ.
- Gặp code unit không thuộc dải surrogate: tiến một code unit.

Ví dụ kiểm tra:

~~~java
String valid = new String(Character.toChars(0x1F600));
String isolatedHigh = String.valueOf('\uD83D');
String isolatedLow = String.valueOf('\uDE00');

System.out.println(isWellFormedUtf16(valid));        // true
System.out.println(isWellFormedUtf16(isolatedHigh)); // false
System.out.println(isWellFormedUtf16(isolatedLow));  // false
~~~

Hàm trên kiểm tra tính well-formed của chuỗi UTF-16, không kiểm tra nội dung có được phép trong domain hay không. Ví dụ, một chuỗi có cặp surrogate hợp lệ vẫn có thể chứa ký tự điều khiển mà ứng dụng không chấp nhận.

## 16. Vì sao Java String vẫn có thể chứa surrogate không ghép cặp?

`String` là dãy code unit. API cho phép biểu diễn dữ liệu UTF-16 chưa well-formed, chẳng hạn một chuỗi được tạo từ `char[]` chứa high surrogate đơn lẻ.

Điều này có thể xuất hiện khi:

- Cắt chuỗi tại boundary nằm giữa cặp surrogate.
- Đọc hoặc ghép dữ liệu code unit từ nguồn không được xác thực.
- Xây dựng chuỗi bằng `char` mà không kiểm tra thứ tự cặp.
- Nhận dữ liệu từ một hệ thống có quy tắc xử lý malformed input khác.

Không giả định mọi `String` đều là dãy Unicode scalar value hợp lệ. Nếu dữ liệu đi qua ranh giới hệ thống hoặc được dùng làm định danh, hãy xác định rõ yêu cầu well-formedness và kiểm tra tại điểm nhập.

Khi một `CharsetEncoder` hoặc `CharsetDecoder` xử lý dữ liệu malformed, kết quả phụ thuộc chính sách `CodingErrorAction` được cấu hình. Nếu cần từ chối dữ liệu lỗi thay vì thay thế âm thầm, cấu hình hành vi `REPORT` và xử lý `CharacterCodingException`.

## 17. UTF-16 code point không đồng nghĩa grapheme cluster

Một code point có thể là một ký tự độc lập, nhưng cũng có thể chỉ là một thành phần của một ký tự hiển thị:

- Chữ cái có combining mark có thể gồm nhiều code point.
- Emoji có variation selector có thể gồm nhiều code point.
- Emoji gia đình hoặc nghề nghiệp có thể gồm nhiều emoji nối bằng zero-width joiner.
- Cờ có thể gồm hai regional indicator code point.

Do đó:

| Mục tiêu | Đơn vị phù hợp |
|---|---|
| Đọc/ghi UTF-16 | Code unit |
| Xử lý ký tự Unicode bổ sung | Code point |
| Đếm hoặc cắt theo ký tự người dùng nhìn thấy | Grapheme cluster |
| Giới hạn byte khi truyền mạng | Byte theo charset đã chọn |

`String.codePointCount()` không đếm grapheme cluster. Nếu giao diện cần giới hạn “20 ký tự” theo cảm nhận người dùng, hãy dùng thuật toán phân đoạn grapheme phù hợp với phiên bản Unicode mà sản phẩm hỗ trợ.

Không dùng `length()` hoặc `codePointCount()` như một phép đo trực tiếp số ký tự hiển thị trong mọi ngôn ngữ.

## 18. Mã hóa byte và xử lý malformed input

Surrogate pair là cơ chế biểu diễn của UTF-16 trong Java `String`; nó không phải cặp byte UTF-8. Khi chuyển chuỗi sang byte, charset quyết định cách mã hóa.

Với dữ liệu trao đổi hiện đại, UTF-8 thường là lựa chọn phổ biến. Có thể dùng `StandardCharsets.UTF_8` (Java 7+) thay vì dựa vào charset mặc định của máy:

~~~java
import java.nio.charset.StandardCharsets;

byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
String decoded = new String(bytes, StandardCharsets.UTF_8);
~~~

Nếu cần kiểm tra nghiêm ngặt malformed UTF-16 hoặc malformed byte sequence, dùng `CharsetEncoder`/`CharsetDecoder` và cấu hình `CodingErrorAction.REPORT`. Chính sách `REPLACE` có thể thay dữ liệu lỗi bằng ký tự thay thế; điều đó hữu ích cho một số giao diện nhưng không phù hợp nếu dữ liệu phải được bảo toàn chính xác.

Ví dụ encoder từ chối chuỗi có surrogate không ghép cặp (API `StandardCharsets` có từ Java 7):

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT);

try {
    ByteBuffer bytes = encoder.encode(CharBuffer.wrap(text));
    // sử dụng bytes
} catch (CharacterCodingException e) {
    // từ chối dữ liệu UTF-16 malformed
}
~~~

Nếu giải mã byte không tin cậy, cấu hình `StandardCharsets.UTF_8.newDecoder()` với cùng hai chính sách `REPORT` trước khi gọi `decode()`.

Không suy ra rằng một cặp surrogate trong Java luôn được ghi thành hai byte. Một supplementary code point được mã hóa thành nhiều byte UTF-8 theo quy tắc UTF-8; độ dài byte phụ thuộc code point và charset.

## 19. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Coi `char` là một Unicode character hoàn chỉnh | Xử lý sai supplementary code point | Dùng `int` code point và API `codePointAt` |
| Dùng `length()` để đếm code point | Kết quả lớn hơn số code point khi có surrogate pair | Dùng `codePointCount()` |
| Duyệt bằng `charAt(i++)` | Xử lý high và low surrogate như hai giá trị độc lập | Tăng index bằng `Character.charCount(cp)` |
| Ghép surrogate sai thứ tự | Tạo UTF-16 không well-formed | Kiểm tra high trước low bằng `isSurrogatePair` |
| Gọi `toCodePoint` với hai char tùy ý | Tính ra giá trị không phản ánh một cặp hợp lệ | Kiểm tra cặp trước khi ghép |
| Dùng `isValidCodePoint` để chấp nhận scalar value | Có thể chấp nhận giá trị thuộc dải surrogate | Loại trừ `U+D800..U+DFFF` |
| Cắt `substring` giữa cặp surrogate | Tạo chuỗi có surrogate đơn lẻ | Tính boundary bằng `offsetByCodePoints` |
| Dùng code point count để đếm emoji hiển thị | Tách một grapheme thành nhiều phần | Dùng grapheme segmentation |
| Giả định mọi String đều well-formed | Bỏ qua malformed UTF-16 từ nguồn ngoài | Validate khi hợp đồng yêu cầu |
| Nhầm surrogate pair với UTF-8 bytes | Mã hóa/giải mã sai | Chọn charset rõ ràng và dùng encoder/decoder |
| Chèn `char` trực tiếp cho emoji | Chỉ ghi được một nửa cặp | Dùng `appendCodePoint` hoặc `Character.toChars` |

## 20. Ví dụ thực hành: duyệt và rút gọn chuỗi theo code point

Ví dụ sau rút gọn chuỗi còn tối đa `maxCodePoints` code point. Nó không cắt đôi surrogate pair, nhưng không bảo đảm giữ nguyên grapheme cluster:

~~~java
public final class CodePointTruncator {

    public static String truncate(
            String value,
            int maxCodePoints) {

        if (value == null) {
            throw new IllegalArgumentException(
                "value không được null"
            );
        }

        if (maxCodePoints < 0) {
            throw new IllegalArgumentException(
                "maxCodePoints phải không âm"
            );
        }

        int count = value.codePointCount(0, value.length());

        if (count <= maxCodePoints) {
            return value;
        }

        int end = value.offsetByCodePoints(0, maxCodePoints);
        return value.substring(0, end);
    }

    public static void main(String[] args) {
        String input = "A"
            + new String(Character.toChars(0x1F600))
            + "BC";

        String result = truncate(input, 2);

        System.out.println(result);
        System.out.println(
            result.codePointCount(0, result.length())
        );
    }
}
~~~

Kết quả có hai code point: `A` và `U+1F600`. Cặp surrogate của emoji được giữ nguyên vì boundary được tính bằng `offsetByCodePoints`.

Trong ứng dụng hiển thị văn bản cho người dùng, nếu giới hạn là số ký tự nhìn thấy, hãy thay chiến lược code point bằng grapheme segmentation. Ví dụ này chỉ giải quyết đúng vấn đề UTF-16 surrogate pair.

## 21. Bài tập tự kiểm tra

### Bài 1 — High và low surrogate

High surrogate nằm trong khoảng nào? Low surrogate nằm trong khoảng nào?

**Đáp án:** High surrogate từ `U+D800` đến `U+DBFF`; low surrogate từ `U+DC00` đến `U+DFFF`.

### Bài 2 — Độ dài chuỗi

Một chuỗi chứa ký tự `A`, code point `U+1F600` và ký tự `B`. `length()` và `codePointCount()` lần lượt trả về bao nhiêu?

**Đáp án:** `length()` là 4 UTF-16 code unit; `codePointCount()` là 3 code point.

### Bài 3 — Ghép cặp

API nào kiểm tra hai `char` là high/low surrogate hợp lệ và API nào ghép chúng thành code point?

**Đáp án:** `Character.isSurrogatePair(high, low)` kiểm tra; `Character.toCodePoint(high, low)` ghép.

### Bài 4 — Tách code point

API nào chuyển một code point thành một hoặc hai `char`?

**Đáp án:** `Character.toChars(codePoint)`.

### Bài 5 — Duyệt chuỗi

Vì sao vòng lặp code point phải tăng index bằng `Character.charCount(codePoint)`?

**Đáp án:** Code point BMP chiếm một code unit, supplementary code point chiếm hai. Tăng cố định một sẽ dừng giữa cặp surrogate.

### Bài 6 — Cắt chuỗi

Vì sao `substring(0, 1)` có thể làm hỏng chuỗi bắt đầu bằng supplementary character?

**Đáp án:** Index 1 có thể nằm giữa high và low surrogate; substring chỉ lấy một code unit. Dùng `offsetByCodePoints` để tính boundary theo code point.

### Bài 7 — Scalar value

`Character.isValidCodePoint(0xD800)` có đủ để kết luận đây là Unicode scalar value không?

**Đáp án:** Không. Dải `U+D800..U+DFFF` là surrogate range và bị loại khỏi Unicode scalar values. Cần kiểm tra thêm điều kiện loại trừ.

### Bài 8 — Grapheme cluster

`codePointCount()` có đếm chính xác số emoji hiển thị trong mọi chuỗi không?

**Đáp án:** Không. Một grapheme cluster có thể gồm nhiều code point, ví dụ emoji có variation selector hoặc chuỗi ZWJ. Cần grapheme segmentation.

## 22. Ghi nhớ khi áp dụng trong Java hiện đại

**High surrogate và low surrogate là hai UTF-16 code unit ghép thành một supplementary code point.** High nằm trong `U+D800..U+DBFF`, low nằm trong `U+DC00..U+DFFF`. Một cặp hợp lệ phải theo đúng thứ tự high rồi low. Dùng `Character.isSurrogatePair`, `Character.toCodePoint` và `Character.toChars` thay cho phép ghép/tách thủ công trong code ứng dụng.

`String.length()`, `charAt()` và các index của `String`/`StringBuilder` làm việc theo UTF-16 code unit. Khi cần xử lý code point, dùng `codePointAt`, `codePointBefore`, `codePointCount`, `offsetByCodePoints` và tăng index bằng `Character.charCount`. Java String có thể chứa surrogate không ghép cặp; xác thực well-formed UTF-16 tại ranh giới dữ liệu nếu hợp đồng yêu cầu.

Code point vẫn không đồng nghĩa grapheme cluster. Khi cần đếm hoặc cắt theo ký tự người dùng nhìn thấy, dùng grapheme segmentation. Khi chuyển sang byte, chọn charset rõ ràng và cấu hình encoder/decoder phù hợp với chính sách malformed input. Các nguyên tắc này giúp xử lý Unicode supplementary an toàn trong Java hiện đại.
