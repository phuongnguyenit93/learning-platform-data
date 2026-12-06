# Phân biệt ký tự hiển thị, code point và đơn vị mã UTF-16

## 1. Vì sao cần phân biệt ba khái niệm?

Khi xử lý chuỗi Java, một ký tự mà người dùng nhìn thấy có thể được tạo bởi một hoặc nhiều Unicode code point; mỗi code point lại được biểu diễn bằng một hoặc hai đơn vị mã UTF-16 (char). Vì vậy, ba phép đếm sau không nhất thiết cho cùng kết quả:

- **Grapheme cluster (cụm tự vị):** đơn vị gần nhất với một ký tự mà người dùng cảm nhận khi đọc hoặc di chuyển con trỏ.
- **Unicode code point:** một giá trị trong không gian mã Unicode, từ U+0000 đến U+10FFFF.
- **UTF-16 code unit:** một đơn vị 16 bit được Java biểu diễn bằng kiểu char.

Sự khác nhau này ảnh hưởng trực tiếp đến String.length(), charAt(), cắt chuỗi, kiểm tra độ dài input, giới hạn tên hiển thị, xử lý emoji và chuyển đổi sang byte để lưu trữ hoặc truyền qua mạng.

Java 5 đã hỗ trợ code point ngoài BMP thông qua surrogate pair và cung cấp API như codePointAt, codePointCount, offsetByCodePoints, Character.toChars và StringBuilder.appendCodePoint. Các API này vẫn là nền tảng cần dùng trong Java hiện đại.

Sau bài học, bạn có thể:

- Phân biệt ký tự hiển thị, code point và UTF-16 code unit.
- Giải thích vì sao String.length() có thể lớn hơn số code point.
- Duyệt chuỗi theo code point thay vì đọc từng char.
- Cắt chuỗi theo code point mà không tách đôi surrogate pair.
- Nhận diện trường hợp cắt theo code point vẫn làm tách một grapheme cluster.
- Phân biệt số code unit với số byte khi encode UTF-8.
- Xử lý chuỗi Unicode không hợp lệ và chuẩn hóa văn bản khi cần.

## 2. Grapheme cluster, code point và UTF-16 code unit

### 2.1. Grapheme cluster: đơn vị người dùng nhìn thấy

Grapheme cluster là một chuỗi code point được xem như một đơn vị ký tự trong thao tác văn bản. Một grapheme cluster có thể gồm:

- Một code point đơn, ví dụ chữ A.
- Một chữ cái cộng dấu kết hợp, ví dụ e và dấu sắc kết hợp.
- Một emoji được ghép từ nhiều code point, chẳng hạn emoji gia đình nối bằng ZERO WIDTH JOINER.
- Một cờ được tạo từ hai regional indicator code point.

| Nội dung | Code point | Grapheme cluster thường gặp |
| --- | ---: | ---: |
| A | 1 | 1 |
| e + combining acute accent | 2 | 1 |
| Emoji ngoài BMP đơn lẻ | 1 | 1 |
| Emoji gia đình có ZWJ | Nhiều code point | 1 |

Số grapheme cluster phụ thuộc quy tắc phân đoạn Unicode và phiên bản dữ liệu Unicode mà thư viện sử dụng. Không thể suy ra số ký tự người dùng nhìn thấy chỉ bằng String.length() hoặc codePointCount().

### 2.2. Unicode code point

Unicode gán cho mỗi vị trí trong không gian mã một giá trị gọi là code point, viết theo dạng U+XXXX. Không gian mã chạy từ U+0000 đến U+10FFFF.

Code point từ U+0000 đến U+FFFF thuộc Basic Multilingual Plane (BMP). Các code point từ U+10000 trở lên thuộc supplementary planes.

Một khái niệm liên quan là **Unicode scalar value**: code point không nằm trong vùng surrogate U+D800 đến U+DFFF. Các giá trị surrogate được dành riêng cho cách mã hóa UTF-16, không phải giá trị ký tự Unicode độc lập để trao đổi.

### 2.3. UTF-16 code unit và kiểu char

Trong Java, char là một đơn vị mã UTF-16 16 bit. Một code point BMP thường được biểu diễn bằng một char; một code point supplementary cần hai char tạo thành surrogate pair:

- High surrogate nằm trong U+D800 đến U+DBFF.
- Low surrogate nằm trong U+DC00 đến U+DFFF.
- Hai đơn vị theo đúng thứ tự tạo thành một code point supplementary.

Do đó, char không phải lúc nào cũng tương đương một ký tự Unicode hoàn chỉnh. String lưu chuỗi theo UTF-16 code unit, còn các API code point giúp xử lý các cặp surrogate như một giá trị code point.

## 3. Ví dụ: một emoji, hai code unit

Có thể tạo một code point supplementary mà không phụ thuộc encoding của file mã nguồn:

~~~java
int smile = 0x1F600;
String text = new String(Character.toChars(smile));

System.out.println(text.length()); // 2 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 1 code point
System.out.println(Integer.toHexString(text.codePointAt(0))); // 1f600
~~~

Giá trị U+1F600 được biểu diễn bằng một surrogate pair. Vì vậy:

- length() trả 2 vì chuỗi có hai char.
- codePointCount(0, length()) trả 1.
- codePointAt(0) trả giá trị code point 0x1F600.

Nếu đọc từng char, ta chỉ nhận high surrogate ở vị trí 0 và low surrogate ở vị trí 1. Hai giá trị này không nên được xử lý như hai ký tự độc lập.

## 4. Các API Java 5 để làm việc theo code point

Java 5 bổ sung các API cần thiết để xử lý supplementary characters.

| API | Tác dụng |
| --- | --- |
| String.codePointAt(index) | Lấy code point bắt đầu tại UTF-16 index. |
| String.codePointBefore(index) | Lấy code point ngay trước UTF-16 index. |
| String.codePointCount(begin, end) | Đếm số code point trong khoảng UTF-16 index. |
| String.offsetByCodePoints(index, offset) | Tìm UTF-16 index sau khi dịch một số code point. |
| Character.charCount(codePoint) | Trả 1 hoặc 2 code unit cần để biểu diễn code point. |
| Character.toChars(codePoint) | Chuyển code point thành một hoặc hai char. |
| Character.isHighSurrogate(ch) | Kiểm tra một char có phải high surrogate. |
| Character.isLowSurrogate(ch) | Kiểm tra một char có phải low surrogate. |
| Character.isSurrogatePair(high, low) | Kiểm tra hai char có tạo thành surrogate pair hợp lệ. |
| StringBuilder.appendCodePoint(codePoint) | Thêm một code point vào builder. |

Các index của API String vẫn là UTF-16 index. Ví dụ codePointAt(2) nhận vị trí code unit số 2, không phải code point thứ ba.

### 4.1. Duyệt chuỗi theo code point

Không nên dùng vòng lặp charAt(i) nếu mục tiêu là xử lý từng code point:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int i = 0; i < text.length();) {
    int codePoint = text.codePointAt(i);
    System.out.println("U+" + Integer.toHexString(codePoint));
    i += Character.charCount(codePoint);
}
~~~

Vòng lặp tăng index theo số code unit mà code point hiện tại sử dụng. Kết quả có ba code point: chữ A, emoji và chữ B; số UTF-16 code unit là bốn.

### 4.2. Duyệt ngược

Khi đi ngược, dùng codePointBefore và lùi theo charCount:

~~~java
for (int i = text.length(); i > 0;) {
    int codePoint = text.codePointBefore(i);
    System.out.println(Integer.toHexString(codePoint));
    i -= Character.charCount(codePoint);
}
~~~

codePointBefore(i) đọc code point kết thúc ngay trước UTF-16 index i. Cách này tránh xử lý high và low surrogate thành hai giá trị riêng khi cặp hợp lệ.

## 5. Cắt chuỗi: theo code unit, code point và grapheme

### 5.1. substring dùng UTF-16 index

Các phương thức substring, subSequence, charAt và setCharAt làm việc theo UTF-16 index. Nếu cắt chuỗi supplementary ở giữa surrogate pair, kết quả có thể chứa surrogate đơn lẻ:

~~~java
String emoji = new String(Character.toChars(0x1F600));

String broken = emoji.substring(0, 1);
System.out.println(broken.length()); // 1
System.out.println(Character.isHighSurrogate(broken.charAt(0))); // true
~~~

broken chỉ chứa high surrogate, không còn cặp UTF-16 hoàn chỉnh. Đây thường không phải kết quả mong muốn khi cắt văn bản hiển thị.

### 5.2. Cắt theo số code point

Dùng offsetByCodePoints để tìm UTF-16 index tương ứng với số code point cần giữ:

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";
int codePointsToKeep = 2;

int end = text.offsetByCodePoints(0, codePointsToKeep);
String prefix = text.substring(0, end);

System.out.println(prefix.codePointCount(0, prefix.length())); // 2
~~~

Đoạn kết quả chứa A và emoji, không cắt đôi surrogate pair. Trước khi gọi, cần bảo đảm số code point yêu cầu nằm trong phạm vi. Nếu offset vượt quá đầu hoặc cuối chuỗi, offsetByCodePoints ném IndexOutOfBoundsException.

### 5.3. Cắt theo code point vẫn có thể tách ký tự hiển thị

Ví dụ chữ é có thể được biểu diễn theo hai cách:

- Dạng dựng sẵn: U+00E9.
- Dạng phân rã: U+0065 (e) theo sau bởi U+0301 (combining acute accent).

Dạng phân rã có hai code point nhưng thường hiển thị thành một grapheme cluster. Nếu cắt sau code point đầu tiên, kết quả chỉ còn e và dấu kết hợp bị tách khỏi chữ nền.

Emoji cũng có thể gồm nhiều code point kết hợp bằng variation selector, skin-tone modifier, regional indicator hoặc ZERO WIDTH JOINER. Vì vậy, cắt theo code point chỉ bảo đảm không tách surrogate pair; nó không bảo đảm giữ nguyên grapheme cluster.

## 6. Đếm và duyệt grapheme cluster

BreakIterator cung cấp phân tích ranh giới văn bản. Với getCharacterInstance, có thể duyệt các đoạn theo ranh giới ký tự mà JDK hỗ trợ:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

String text = "A e\u0301 B";
BreakIterator iterator =
        BreakIterator.getCharacterInstance(Locale.US);
iterator.setText(text);

int start = iterator.first();
for (int end = iterator.next();
        end != BreakIterator.DONE;
        start = end, end = iterator.next()) {
    String cluster = text.substring(start, end);
    System.out.println(cluster);
}
~~~

Các vị trí start và end vẫn là UTF-16 index; BreakIterator xác định ranh giới để lấy từng đoạn. API này hữu ích cho thao tác văn bản theo ranh giới ký tự và vẫn thuộc Java SE.

Tuy nhiên, hành vi phân đoạn phụ thuộc phiên bản JDK và dữ liệu Unicode. Nếu sản phẩm cần hỗ trợ chính xác các extended grapheme cluster mới nhất, đặc biệt chuỗi emoji ZWJ phức tạp, hãy kiểm tra hành vi trên runtime mục tiêu. Có thể cần thư viện triển khai phiên bản mới của Unicode Grapheme Cluster Boundary rules (UAX #29) nếu yêu cầu giao diện vượt quá khả năng của BreakIterator trên runtime đó.

Không dùng codePointCount() làm số ký tự hiển thị trong giới hạn tên người dùng, tin nhắn hoặc giao diện nếu yêu cầu nghiệp vụ thực sự là số grapheme cluster.

## 7. Unicode normalization: cùng cách hiển thị, khác chuỗi

Hai chuỗi có thể hiển thị giống nhau nhưng có chuỗi code point khác nhau. Ví dụ chữ é dựng sẵn và chữ e cộng dấu sắc kết hợp:

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false
~~~

Nếu nghiệp vụ cần so sánh dạng tương đương canonical, chuẩn hóa về cùng một normalization form trước khi so sánh:

~~~java
import java.text.Normalizer;

String left = Normalizer.normalize(
        composed, Normalizer.Form.NFC);
String right = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);

System.out.println(left.equals(right)); // true
~~~

java.text.Normalizer được bổ sung từ Java 6, không phải API Java 5. Đây vẫn là API Java SE hiện hành và cần ghi rõ phiên bản nếu dùng trong code. NFC thường đưa các chuỗi tương đương canonical về dạng dựng sẵn khi có thể; NFD tạo dạng phân rã. NFKC/NFKD còn áp dụng compatibility mapping và có thể thay đổi những khác biệt có ý nghĩa trong một số miền dữ liệu.

Normalization không giải quyết mọi vấn đề so sánh Unicode:

- Không loại bỏ ký tự nhìn giống nhau nhưng khác code point (homoglyph/confusable).
- Không thay thế quy tắc so sánh không phân biệt hoa thường.
- Không tự giải quyết khác biệt ngôn ngữ hoặc collation.
- Không nên áp dụng compatibility normalization cho mọi dữ liệu mà không xét yêu cầu nghiệp vụ.

Với định danh, tài khoản hoặc khóa tìm kiếm, cần xác định normalization form và quy tắc so sánh thống nhất ở mọi tầng; không để mỗi service tự chọn một cách khác nhau.

## 8. UTF-16 code unit không phải byte

Java String làm việc theo UTF-16 code unit, nhưng file và giao thức thường lưu byte theo charset như UTF-8. Số byte sau encode không bằng String.length() và cũng không nhất thiết bằng số code point.

~~~java
String text = "A" + new String(Character.toChars(0x1F600));

System.out.println(text.length()); // 3 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 2 code points

byte[] bytes = text.getBytes("UTF-8");
System.out.println(bytes.length); // 5 bytes
~~~

Trong ví dụ này:

- A dùng một UTF-16 code unit và một byte UTF-8.
- Emoji dùng một code point, hai UTF-16 code unit và bốn byte UTF-8.
- Tổng cộng có ba code unit, hai code point và năm byte.

Overload getBytes("UTF-8") và constructor new String(bytes, "UTF-8") tương thích Java 5 nhưng khai báo UnsupportedEncodingException; UTF-8 là charset bắt buộc có trên Java platform. Từ Java 7, StandardCharsets.UTF_8 là hằng charset thuận tiện hơn và tránh tên charset dạng chuỗi.

Không dùng length() để kiểm tra giới hạn byte của cột database, kích thước payload HTTP hoặc độ dài file. Hãy encode bằng đúng charset giao thức rồi kiểm tra số byte.

### 8.1. Xử lý dữ liệu UTF-16 không hợp lệ khi encode

Một Java String có thể chứa surrogate đơn lẻ nếu được tạo bằng thao tác cắt hoặc dữ liệu lỗi. Với giao thức yêu cầu từ chối dữ liệu sai thay vì âm thầm thay thế, cấu hình CharsetEncoder để báo lỗi:

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.Charset;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;

CharsetEncoder encoder = Charset.forName("UTF-8").newEncoder();
encoder.onMalformedInput(CodingErrorAction.REPORT);
encoder.onUnmappableCharacter(CodingErrorAction.REPORT);

ByteBuffer encoded = encoder.encode(CharBuffer.wrap(text));
byte[] bytes = new byte[encoded.remaining()];
encoded.get(bytes);
~~~

Các API NIO charset này có từ Java 5. REPORT làm encoder ném CharacterCodingException khi gặp chuỗi UTF-16 malformed hoặc ký tự không thể encode, thay vì dùng replacement sequence.

## 9. Những quy tắc thực hành quan trọng

1. Dùng length() khi cần số UTF-16 code unit, chẳng hạn index của charAt hoặc substring.
2. Dùng codePointCount() khi yêu cầu nghiệp vụ đếm code point.
3. Dùng codePointAt() và Character.charCount() khi duyệt code point.
4. Dùng offsetByCodePoints() để tìm ranh giới cắt theo code point.
5. Dùng BreakIterator hoặc thư viện grapheme phù hợp khi giao diện cần thao tác theo ký tự người dùng nhìn thấy.
6. Dùng normalization có chủ đích khi so sánh chuỗi canonical-equivalent.
7. Encode bằng charset được giao thức quy định; kiểm tra byte length sau encode.
8. Kiểm tra surrogate pair nếu dữ liệu có thể đến từ nguồn không tin cậy hoặc đã qua thao tác cắt.
9. Không tự viết phép tính surrogate nếu API Character đã cung cấp thao tác tương ứng.

## 10. Những lỗi thường gặp

| Giả định sai | Thực tế |
| --- | --- |
| Một char luôn là một ký tự Unicode hoàn chỉnh. | char là UTF-16 code unit; supplementary code point dùng hai char. |
| String.length() trả số ký tự người dùng nhìn thấy. | Nó trả số UTF-16 code unit. |
| codePointCount() trả số grapheme cluster. | Nó đếm code point; một grapheme có thể gồm nhiều code point. |
| charAt(i) luôn trả một code point. | Nó chỉ trả một char 16 bit. |
| substring(0, n) luôn cắt an toàn Unicode. | n là UTF-16 index và có thể nằm giữa surrogate pair. |
| Cắt theo code point luôn giữ nguyên emoji hoặc chữ có dấu. | Một grapheme cluster có thể chứa nhiều code point. |
| Hai chuỗi nhìn giống nhau luôn equals() bằng nhau. | Dạng composed và decomposed có thể khác chuỗi code point; cân nhắc normalization. |
| String.length() là số byte UTF-8. | Byte length chỉ xác định sau khi encode bằng charset cụ thể. |
| codePointAt() xác thực toàn bộ chuỗi UTF-16. | Nó đọc code point tại vị trí; surrogate đơn lẻ vẫn có thể xuất hiện trong String. |
| Normalization loại bỏ mọi Unicode spoofing. | Homoglyph/confusable và quy tắc identifier cần xử lý riêng. |

## 11. Bài tập tự kiểm tra

**Câu 1.** Vì sao một emoji supplementary có thể làm String.length() tăng 2?

**Đáp án:** Vì UTF-16 biểu diễn code point đó bằng high surrogate và low surrogate, tức hai code unit.

**Câu 2.** Khác biệt giữa length() và codePointCount(0, length()) là gì?

**Đáp án:** length() đếm UTF-16 code unit; codePointCount đếm code point trong khoảng.

**Câu 3.** Nên tăng index thế nào khi duyệt code point?

**Đáp án:** Đọc bằng codePointAt(index) rồi tăng index bằng Character.charCount(codePoint).

**Câu 4.** Vì sao substring(0, 1) có thể tạo chuỗi Unicode không hợp lệ?

**Đáp án:** Nếu vị trí 1 nằm giữa high và low surrogate, chuỗi kết quả chỉ chứa một nửa surrogate pair.

**Câu 5.** Cắt theo code point đã đủ cho giới hạn ký tự hiển thị chưa?

**Đáp án:** Chưa. Combining sequence hoặc emoji ZWJ có thể gồm nhiều code point nhưng là một grapheme cluster.

**Câu 6.** Vì sao hai chuỗi hiển thị cùng chữ é có thể không bằng nhau theo String.equals()?

**Đáp án:** Một chuỗi có thể dùng U+00E9, chuỗi kia dùng U+0065 và U+0301. Chuẩn hóa NFC có thể đưa chúng về cùng dạng canonical.

**Câu 7.** Một chuỗi có 3 UTF-16 code unit thì có chắc dài 3 byte UTF-8 không?

**Đáp án:** Không. Số byte phụ thuộc code point và charset; phải encode rồi đo byte array.

## Ghi nhớ

Grapheme cluster gần với ký tự người dùng nhìn thấy; code point là giá trị trong không gian mã Unicode; UTF-16 code unit là đơn vị 16 bit mà Java char biểu diễn. String.length() đếm code unit, codePointCount() đếm code point và không phương thức nào trong hai phương thức đó trực tiếp đếm grapheme cluster. Duyệt theo code point bằng codePointAt và Character.charCount; cắt theo code point bằng offsetByCodePoints, nhưng dùng phân đoạn grapheme khi cần giữ nguyên ký tự hiển thị. Độ dài UTF-8 phải đo sau encode, không suy ra từ length(). Chuẩn hóa và kiểm tra surrogate cần được áp dụng theo yêu cầu dữ liệu.

### Tài liệu tham khảo

- [Java SE API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): UTF-16 index, code point iteration, count và offset.
- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): code point, surrogate pair và supplementary character.
- [Java SE API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): appendCodePoint và thao tác chuỗi mutable.
- [Java SE API — BreakIterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/BreakIterator.html): phân tích ranh giới ký tự và văn bản.
- [Java SE API — Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html): Unicode normalization forms (Java 6+).
- [Java SE API — CharsetEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): encode ký tự và chính sách xử lý dữ liệu malformed.
- [Unicode Standard Annex #29](https://www.unicode.org/reports/tr29/): quy tắc Unicode text segmentation và grapheme cluster.
