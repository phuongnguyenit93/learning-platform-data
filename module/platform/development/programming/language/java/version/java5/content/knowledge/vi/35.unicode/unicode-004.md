# Giới hạn của char và String.length()

## 1. Vì sao char không đại diện cho mọi ký tự Unicode?

Trong Java, kiểu nguyên thủy `char` có độ rộng 16 bit và biểu diễn một đơn vị mã UTF-16 (UTF-16 code unit). Nó không đủ để biểu diễn trực tiếp mọi giá trị Unicode. Các code point nằm ngoài Basic Multilingual Plane (BMP) cần hai đơn vị char, gọi là một cặp surrogate.

Tương tự, `String.length()` trả về số đơn vị char UTF-16 trong chuỗi, không phải số Unicode code point và càng không phải số ký tự mà người dùng nhìn thấy. Vì vậy, một chuỗi có thể có length bằng 2 nhưng chỉ chứa một code point; hoặc có nhiều code point nhưng người dùng cảm nhận đó là một ký tự hiển thị.

Bài học tập trung vào giới hạn của char và String.length, cách duyệt Unicode an toàn và lựa chọn API theo loại đơn vị cần đếm. Các API code point như `String.codePointAt()`, `codePointCount()`, `offsetByCodePoints()` và `StringBuilder.appendCodePoint()` đã có từ Java 5, vẫn áp dụng trong Java hiện đại.

Sau bài học, bạn có thể:

- Phân biệt UTF-16 code unit, Unicode code point và grapheme cluster.
- Giải thích vì sao char và String.length không đếm được mọi ký tự hiển thị.
- Nhận diện surrogate pair và surrogate đơn lẻ.
- Duyệt String theo code point mà không tách đôi cặp surrogate.
- Phân biệt chỉ số char với chỉ số code point.
- Dùng BreakIterator khi cần ranh giới ký tự theo locale.
- Hiểu chuẩn hóa Unicode và ảnh hưởng đến so sánh chuỗi.
- Phân biệt số đơn vị UTF-16 với số byte khi mã hóa.
- Chọn cách xử lý phù hợp với Java 5 baseline và JDK hiện đại.

## 2. Ba khái niệm cần tách biệt

| Khái niệm | Định nghĩa | Ví dụ |
| --- | --- | --- |
| UTF-16 code unit | Một đơn vị 16 bit mà Java char biểu diễn | Một char thường hoặc một nửa surrogate pair |
| Unicode code point | Một giá trị mã Unicode từ U+0000 đến U+10FFFF | U+0041 là A; U+1F600 là emoji |
| Grapheme cluster | Một đơn vị văn bản mà người đọc thường cảm nhận như một ký tự | Chữ cái cộng dấu kết hợp; emoji có modifier hoặc chuỗi ZWJ |

Một grapheme cluster có thể gồm một hoặc nhiều code point. Một code point có thể cần một hoặc hai code unit UTF-16. Vì vậy, ba số lượng này không nhất thiết bằng nhau.

Ví dụ:

~~~text
A
- 1 code point
- 1 UTF-16 code unit
- 1 grapheme cluster

U+1F600
- 1 code point
- 2 UTF-16 code units
- 1 grapheme cluster

e + combining acute accent
- 2 code points
- 2 UTF-16 code units
- thường hiển thị như 1 grapheme cluster
~~~

Khi nói "độ dài chuỗi", phải xác định đang cần số đơn vị UTF-16 để thao tác chỉ số Java, số code point để phân tích Unicode, hay số grapheme cluster để đếm ký tự hiển thị. Không có một phép đếm duy nhất phù hợp cho mọi mục đích.

## 3. char là một đơn vị UTF-16

Kiểu `char` trong Java là kiểu số nguyên không dấu 16 bit, có miền giá trị từ 0 đến 65535. Trong văn bản Unicode, nó thường đại diện một UTF-16 code unit.

Với code point thuộc BMP và không nằm trong vùng surrogate, một char có thể đại diện trọn code point. Với code point bổ sung (supplementary code point), cần hai char:

- High surrogate nằm trong miền U+D800 đến U+DBFF.
- Low surrogate nằm trong miền U+DC00 đến U+DFFF.
- Hai giá trị kết hợp theo quy tắc UTF-16 để biểu diễn một code point lớn hơn U+FFFF.

~~~java
char latin = 'A';
char high = (char) 0xD83D;
char low = (char) 0xDE00;

System.out.println((int) latin); // 65
System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
~~~

Không thể gán trực tiếp code point U+1F600 vào một biến char vì giá trị đó vượt miền 16 bit. Hãy dùng int để lưu code point, hoặc dùng String/char[] chứa cặp surrogate khi biểu diễn văn bản UTF-16.

## 4. String.length() đếm code unit, không đếm code point

`String.length()` trả số đơn vị char UTF-16 trong String. Với nội dung chỉ gồm ký tự BMP thông thường, con số này thường trùng với số code point. Với ký tự bổ sung, một code point chiếm hai đơn vị char nên length tăng 2.

~~~java
String text = new String(Character.toChars(0x1F600));

System.out.println(text.length()); // 2
System.out.println(text.codePointCount(0, text.length())); // 1
~~~

`Character.toChars(int)` và `String.codePointCount(int, int)` có từ Java 5. Ví dụ tạo một String từ code point bổ sung rồi so sánh hai cách đếm.

Đây không phải lỗi của String.length. Method này được thiết kế để trả số đơn vị char, phù hợp với chỉ số mà các API String truyền thống sử dụng. Sai lầm nằm ở việc diễn giải kết quả thành số ký tự Unicode hoặc số ký tự người dùng nhìn thấy.

## 5. Tại sao Java dùng chỉ số char?

Các API String như `charAt(index)`, `substring(begin, end)`, `indexOf()` và `length()` sử dụng chỉ số tính theo đơn vị UTF-16. Cách này giữ mô hình chỉ số nhất quán cho dữ liệu chuỗi Java và cho phép truy cập từng đơn vị char.

Hệ quả:

- `charAt(i)` trả một char, có thể là một nửa surrogate pair.
- `substring(a, b)` cắt theo chỉ số char, không tự bảo đảm điểm cắt nằm giữa hai code point.
- `indexOf(char)` tìm đơn vị char; overload nhận String tìm chuỗi con theo dãy code unit.
- `length()` cho biết vị trí kết thúc theo hệ chỉ số char.

~~~java
String text = new String(Character.toChars(0x1F600));

char first = text.charAt(0);
char second = text.charAt(1);

System.out.println(Character.isHighSurrogate(first)); // true
System.out.println(Character.isLowSurrogate(second));  // true
~~~

Nếu lấy `text.substring(0, 1)`, kết quả chỉ chứa high surrogate mà không có low surrogate. Đó là một chuỗi UTF-16 không ghép cặp hoàn chỉnh. Tránh cắt chuỗi tùy tiện theo length khi dữ liệu có thể chứa code point bổ sung.

## 6. Surrogate pair và công thức ghép code point

Với high surrogate H và low surrogate L, code point được tính theo quy tắc UTF-16:

\[
\text{codePoint} =
0x10000 + ((H - 0xD800) \ll 10) + (L - 0xDC00)
\]

Trong code thông thường, nên dùng API của Character thay vì tự triển khai công thức:

- `Character.isHighSurrogate(char)` kiểm tra high surrogate.
- `Character.isLowSurrogate(char)` kiểm tra low surrogate.
- `Character.isSurrogatePair(char, char)` kiểm tra cặp hợp lệ.
- `Character.toCodePoint(high, low)` ghép cặp thành code point.
- `Character.charCount(codePoint)` trả số char cần để biểu diễn code point hợp lệ.

~~~java
char high = (char) 0xD83D;
char low = (char) 0xDE00;

if (Character.isSurrogatePair(high, low)) {
    int codePoint = Character.toCodePoint(high, low);
    System.out.println(Integer.toHexString(codePoint)); // 1f600
}
~~~

Các API này giúp tránh nhầm một surrogate với một ký tự hoàn chỉnh. Tuy nhiên, chỉ ghép cặp surrogate vẫn chưa đủ để đếm grapheme cluster vì một cluster có thể chứa nhiều code point.

## 7. Duyệt String theo code point

Không nên duyệt từng char nếu mục tiêu là xử lý mỗi Unicode code point. Có thể dùng `codePointAt(index)` và tăng chỉ số theo `Character.charCount(codePoint)`.

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.println(Integer.toHexString(codePoint));

    index += Character.charCount(codePoint);
}
~~~

Vòng lặp đọc một code point tại vị trí char index, sau đó nhảy 1 hoặc 2 đơn vị char tùy code point. Không tăng index đơn giản bằng 1 sau mỗi lần đọc nếu muốn giữ nguyên cặp surrogate.

Một String có thể chứa surrogate đơn lẻ không ghép cặp. Khi đó codePointAt trả giá trị của đơn vị char đó như một giá trị mã riêng lẻ; nó không tự sửa dữ liệu lỗi. Nếu đầu vào đến từ nguồn không tin cậy, cần quyết định có chấp nhận, thay thế hay từ chối chuỗi UTF-16 không hợp lệ theo yêu cầu hệ thống.

## 8. codePointAt, codePointBefore và codePointCount

Các method code point dùng chỉ số char làm vị trí đầu/cuối:

| Method | Ý nghĩa |
| --- | --- |
| `codePointAt(index)` | Trả code point bắt đầu tại char index |
| `codePointBefore(index)` | Trả code point ngay trước char index |
| `codePointCount(begin, end)` | Đếm code point trong đoạn char [begin, end) |
| `offsetByCodePoints(index, offset)` | Dịch vị trí theo số code point, trả về char index |

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

int count = text.codePointCount(0, text.length()); // 3
int first = text.codePointAt(0);                   // U+0041
int last = text.codePointBefore(text.length());     // U+0042

int charIndexOfThirdCodePoint =
        text.offsetByCodePoints(0, 2);              // 3
~~~

Ở ví dụ này, ba code point chiếm tổng cộng bốn char index: A dùng một, emoji dùng hai, B dùng một. Vị trí của code point thứ ba là char index 3.

Tên method có chữ "codePoint" không có nghĩa mọi tham số index đều tính theo code point. Các begin/end/index vẫn là chỉ số UTF-16; riêng offset là số code point cần dịch.
## 9. offsetByCodePoints giúp di chuyển mà không tách cặp surrogate

Khi cần tìm vị trí sau một số code point, dùng `offsetByCodePoints(index, offset)` thay vì cộng trực tiếp vào char index.

~~~java
String text = "A" + new String(Character.toChars(0x1F600)) + "B";

int startOfSecond = text.offsetByCodePoints(0, 1);
int afterSecond = text.offsetByCodePoints(startOfSecond, 1);

System.out.println(startOfSecond); // 1
System.out.println(afterSecond);   // 3
System.out.println(text.codePointAt(startOfSecond)); // 0x1F600
~~~

Method này vẫn nhận index theo đơn vị UTF-16 và trả về index theo đơn vị UTF-16. Tham số offset mới là số code point cần di chuyển. Nếu index hoặc vị trí đích nằm ngoài phạm vi chuỗi, method ném IndexOutOfBoundsException.

Khi cắt chuỗi theo số code point, có thể dùng offsetByCodePoints để tính điểm cuối rồi truyền vào substring. Cách này giữ nguyên surrogate pair nhưng vẫn có thể cắt giữa một grapheme cluster gồm nhiều code point.

## 10. Dùng codePointAt và appendCodePoint với StringBuilder

`StringBuilder` có các API làm việc với code point:

- `appendCodePoint(int)` thêm một code point hợp lệ vào cuối builder.
- `codePointAt(index)` đọc code point tại char index.
- `codePointBefore(index)` đọc code point trước char index.
- `codePointCount(begin, end)` đếm code point trong đoạn.
- `offsetByCodePoints(index, offset)` dịch vị trí theo code point.

~~~java
StringBuilder builder = new StringBuilder();
builder.append("Status: ");
builder.appendCodePoint(0x1F600);

String result = builder.toString();

System.out.println(result.length()); // 10 đơn vị UTF-16
System.out.println(result.codePointCount(0, result.length())); // 9 code point
~~~

Trong ví dụ, tiền tố "Status: " có 8 code unit và một code point emoji chiếm 2 code unit, nên length là 10; tổng số code point là 9. Ví dụ cũng cho thấy không nên đồng nhất số code point với length.

Các API code point trên StringBuilder có từ Java 5. Nếu đang xử lý nội dung Unicode, ưu tiên các method này thay vì tự ghép surrogate bằng phép toán thủ công.

## 11. Grapheme cluster: một ký tự hiển thị có thể gồm nhiều code point

Code point là đơn vị mã Unicode, nhưng người dùng thường cảm nhận ký tự theo grapheme cluster. Một grapheme cluster có thể chứa:

- Một code point đơn giản.
- Một ký tự cơ sở cộng một hoặc nhiều combining mark.
- Một chữ cái có dấu được biểu diễn bằng nhiều code point.
- Emoji cộng skin-tone modifier.
- Chuỗi emoji liên kết bằng Zero Width Joiner (ZWJ).
- Cặp regional indicator biểu diễn cờ.

Ví dụ chữ "é" có thể được biểu diễn theo hai cách:

- Dạng dựng sẵn U+00E9: một code point.
- Dạng phân rã U+0065 U+0301: chữ e và combining acute accent, hai code point.

Cả hai thường hiển thị giống nhau, nhưng số code point và dãy UTF-16 code unit khác nhau. Tương tự, emoji gia đình có thể là một grapheme cluster gồm nhiều code point liên kết.

Do đó:

- `length()` không đếm grapheme cluster.
- `codePointCount()` cũng không đếm grapheme cluster.
- Muốn cắt hoặc đếm theo ký tự hiển thị, cần thuật toán phân đoạn grapheme phù hợp.

## 12. BreakIterator cho ranh giới ký tự

`java.text.BreakIterator` cung cấp cơ chế tìm ranh giới văn bản theo ký tự, từ, câu hoặc dòng. Với ranh giới ký tự, dùng `BreakIterator.getCharacterInstance()`.

~~~java
import java.text.BreakIterator;

String text = "e\u0301";
BreakIterator iterator = BreakIterator.getCharacterInstance();
iterator.setText(text);

int start = iterator.first();
int end;

while ((end = iterator.next()) != BreakIterator.DONE) {
    String cluster = text.substring(start, end);
    System.out.println(cluster);
    start = end;
}
~~~

BreakIterator giúp tránh cắt giữa một số tổ hợp ký tự mà người dùng cảm nhận như một đơn vị. Tuy nhiên, kết quả phụ thuộc phiên bản JDK, dữ liệu Unicode và quy tắc phân đoạn được implementation hỗ trợ. Không giả định mọi phiên bản đều xử lý đầy đủ emoji ZWJ hoặc mọi quy tắc grapheme mới nhất.

Nếu sản phẩm cần đếm ký tự hiển thị chính xác theo chuẩn Unicode hiện hành, xác định rõ phiên bản Unicode/thuật toán segmentation, kiểm thử với bộ dữ liệu phù hợp và cân nhắc thư viện chuyên dụng. Không thay BreakIterator bằng String.length hoặc codePointCount rồi gọi kết quả đó là số grapheme.

## 13. Chuẩn hóa Unicode: cùng cách hiển thị, khác dãy code point

Unicode cho phép một số ký tự được biểu diễn bằng code point dựng sẵn hoặc bằng ký tự cơ sở cộng combining mark. Vì vậy, hai String nhìn giống nhau có thể không bằng nhau khi dùng `String.equals()`.

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.length());            // 1
System.out.println(decomposed.length());          // 2
~~~

`java.text.Normalizer` cung cấp chuẩn hóa Unicode. API này được bổ sung trong Java 6, nên cần ghi rõ khi module lấy Java 5 làm mốc lịch sử.

~~~java
import java.text.Normalizer;

String normalized = Normalizer.normalize(
        decomposed, Normalizer.Form.NFC);

System.out.println(normalized.equals(composed)); // true
~~~

NFC thường kết hợp các chuỗi có thể dựng thành dạng chuẩn hóa dựng sẵn; NFD phân rã thành dạng tương đương chuẩn. NFKC và NFKD còn áp dụng tương đương compatibility, có thể thay đổi cách biểu diễn rộng hơn. Chọn form theo quy tắc dữ liệu của ứng dụng, không chuẩn hóa tùy tiện mọi chuỗi.

Chuẩn hóa có thể làm thay đổi length và codePointCount. Nếu lưu vị trí chỉ số, offset hoặc annotation gắn với văn bản, cần xác định chúng thuộc phiên bản chuỗi trước hay sau chuẩn hóa.

## 14. So sánh String và quy tắc nghiệp vụ

`String.equals()` so sánh nội dung theo dãy UTF-16 code unit. Nó không tự áp dụng canonical equivalence, normalization, locale collation hay quy tắc không phân biệt hoa thường.

Trước khi so sánh văn bản người dùng nhập, xác định yêu cầu:

- So sánh chính xác theo chuỗi mã: dùng equals.
- So sánh canonical-equivalent: chuẩn hóa cả hai về cùng form rồi so sánh.
- So sánh không phân biệt hoa thường: dùng quy tắc case folding phù hợp; không mặc định toUpperCase theo locale hệ thống là đủ cho mọi ngôn ngữ.
- Sắp xếp theo ngôn ngữ: dùng Collator với locale phù hợp thay vì so sánh thứ tự code unit.

Không dùng normalization hoặc bỏ dấu nếu điều đó làm thay đổi ý nghĩa định danh. Với username, khóa nghiệp vụ hoặc dữ liệu xác thực, chính sách canonicalization phải được định nghĩa nhất quán tại cả lúc tạo và tra cứu.

## 15. String.length không phải số byte

String lưu văn bản theo mô hình UTF-16 của Java; số byte phụ thuộc charset dùng khi mã hóa. Cùng một chuỗi có thể tạo ra số byte khác nhau khi mã hóa UTF-8, UTF-16 hoặc charset khác.

~~~java
String text = "A" + new String(Character.toChars(0x1F600));

int utf16Units = text.length();
int codePoints = text.codePointCount(0, text.length());
int utf8Bytes = text.getBytes("UTF-8").length;

System.out.println(utf16Units); // 3
System.out.println(codePoints); // 2
System.out.println(utf8Bytes); // 5
~~~

Trong ví dụ, chữ A dùng một byte UTF-8 và emoji U+1F600 dùng bốn byte UTF-8, tổng cộng 5 byte. length là 3 đơn vị UTF-16 và codePointCount là 2.

Nếu cần giới hạn payload theo byte, phải encode bằng charset đích rồi đo số byte hoặc dùng CharsetEncoder. Không dùng length làm giới hạn kích thước HTTP payload, file hoặc thông điệp mạng.

Trong Java 5, có thể dùng `getBytes("UTF-8")`; method này khai báo UnsupportedEncodingException. UTF-8 là charset chuẩn được các Java runtime hỗ trợ, nhưng code vẫn phải xử lý checked exception theo chữ ký API. Các JDK mới có StandardCharsets.UTF_8 để tránh tên charset dạng String; StandardCharsets được bổ sung từ Java 7.

## 16. Xử lý dữ liệu đầu vào có surrogate không ghép cặp

String Java có thể chứa một char surrogate không có cặp tương ứng. Điều này có thể xảy ra khi chuỗi được tạo thủ công từ char[], bị cắt giữa cặp surrogate hoặc đến từ dữ liệu không hợp lệ.

~~~java
String malformed = new String(new char[] {
        (char) 0xD83D,
        'A'
});

System.out.println(malformed.length()); // 2
System.out.println(malformed.codePointCount(
        0, malformed.length())); // 2
System.out.println(Character.isHighSurrogate(
        malformed.charAt(0))); // true
~~~

Một surrogate đơn lẻ không tạo thành cặp UTF-16 hợp lệ. Các method code point không tự sửa nó; khi không có cặp phù hợp, đơn vị char được tính riêng trong kết quả code point.

Ở ranh giới nhập dữ liệu hoặc mã hóa, quyết định chính sách rõ ràng: từ chối chuỗi lỗi, thay thế bằng ký tự thay thế, hoặc giữ nguyên để xử lý ở tầng thấp hơn. Không tự loại bỏ surrogate một cách âm thầm vì có thể làm thay đổi dữ liệu và khiến vị trí văn bản sai lệch.
## 17. Cắt chuỗi theo code point

Nếu yêu cầu là giới hạn số code point, không dùng `substring(0, max)` vì max ở đây sẽ được hiểu là char index. Hãy tính điểm cuối bằng `offsetByCodePoints()`.

~~~java
public static String truncateByCodePoints(String text, int maxCodePoints) {
    if (text == null) {
        return null;
    }
    if (maxCodePoints < 0) {
        throw new IllegalArgumentException("maxCodePoints must be >= 0");
    }

    int count = text.codePointCount(0, text.length());
    if (count <= maxCodePoints) {
        return text;
    }

    int end = text.offsetByCodePoints(0, maxCodePoints);
    return text.substring(0, end);
}
~~~

Method này không cắt giữa surrogate pair. Tuy nhiên, nó vẫn có thể cắt giữa ký tự cơ sở và combining mark, hoặc giữa các thành phần của emoji ZWJ. Nếu yêu cầu là giới hạn số grapheme cluster hiển thị, hãy dùng ranh giới grapheme phù hợp thay vì codePointCount.

Cũng cần xác định chính sách với chuỗi chứa surrogate đơn lẻ. codePointCount vẫn đếm đơn vị không ghép cặp như một giá trị riêng lẻ; nếu hệ thống yêu cầu văn bản Unicode hợp lệ, hãy xác thực trước khi cắt.

## 18. Cắt theo grapheme cluster với BreakIterator

Khi giao diện cần giới hạn số ký tự người dùng cảm nhận, BreakIterator có thể cung cấp các boundary theo character instance.

~~~java
import java.text.BreakIterator;

public static String truncateByCharacterBoundary(
        String text, int maxSegments) {

    if (text == null) {
        return null;
    }
    if (maxSegments < 0) {
        throw new IllegalArgumentException("maxSegments must be >= 0");
    }

    BreakIterator iterator = BreakIterator.getCharacterInstance();
    iterator.setText(text);

    int boundary = iterator.first();
    int segments = 0;

    while (segments < maxSegments) {
        int next = iterator.next();
        if (next == BreakIterator.DONE) {
            return text;
        }
        boundary = next;
        segments++;
    }

    if (iterator.next() == BreakIterator.DONE) {
        return text;
    }

    return text.substring(0, boundary);
}
~~~

Đây là ví dụ minh họa cách cắt theo boundary do BreakIterator cung cấp. Trong ứng dụng thực tế, kiểm thử với ngôn ngữ và emoji mà sản phẩm hỗ trợ; không coi mọi implementation BreakIterator là bản triển khai đầy đủ của mọi phiên bản quy tắc extended grapheme cluster mới nhất.

Nếu cần thêm dấu ba chấm, phải tính nó vào giới hạn hiển thị theo quy ước của giao diện. Dấu ba chấm có thể là một code point hoặc ba dấu chấm riêng; lựa chọn này ảnh hưởng số lượng ký tự hiển thị.

## 19. Đếm và xử lý theo đúng mục tiêu

Trước khi chọn API, hãy diễn đạt chính xác yêu cầu:

| Yêu cầu | Đơn vị cần dùng | API hoặc cách làm |
| --- | --- | --- |
| Vị trí để gọi charAt/substring | UTF-16 code unit | length, charAt, substring |
| Đếm code point | Unicode code point | codePointCount |
| Duyệt code point | Unicode code point | codePointAt + charCount |
| Dịch vị trí theo code point | Unicode code point | offsetByCodePoints |
| Thêm một code point vào builder | Unicode code point | appendCodePoint |
| Cắt theo boundary ký tự | Character boundary/grapheme theo implementation | BreakIterator |
| So sánh canonical-equivalent | Chuỗi đã chuẩn hóa | Normalizer rồi equals |
| Đếm payload truyền qua mạng | Byte sau encoding | Charset/CharsetEncoder |

Đừng dùng một API chỉ vì tên có chữ "character". Ví dụ charAt trả một char, codePointAt trả một code point, còn BreakIterator tìm boundary văn bản. Chúng phục vụ các lớp vấn đề khác nhau.

## 20. Những giới hạn khi hiển thị và căn cột

Ngay cả grapheme cluster cũng không đồng nghĩa với một cột hiển thị trong terminal. Ký tự CJK thường chiếm hai cột; combining mark có thể chiếm không cột riêng; emoji có thể hiển thị một hoặc hai cột tùy font và môi trường.

Vì vậy:

- String.length không đo độ rộng hiển thị.
- codePointCount không đo độ rộng hiển thị.
- BreakIterator không cung cấp số cột terminal.
- Formatter width cũng không phải phép đo East Asian display width.

Nếu cần căn bảng trong terminal, cần một chính sách đo display width phù hợp với terminal/font và dữ liệu Unicode. Nếu hiển thị trên giao diện đồ họa, để layout engine và font shaping quyết định kích thước thực tế thay vì tự căn bằng length.

## 21. API Java 5 và các bổ sung ở phiên bản sau

Module lấy Java 5 làm mốc các tính năng ban đầu, nhưng chỉ giữ kiến thức còn có giá trị hiện nay. Cần phân biệt thời điểm API xuất hiện để không vô tình dùng API mới trong code phải chạy trên Java 5.

| API | Phiên bản | Ghi chú |
| --- | --- | --- |
| `Character.toChars()` | Java 5 | Chuyển code point thành một hoặc hai char |
| `Character.charCount()` | Java 5 | Số đơn vị char cần cho code point |
| `Character.codePointAt()/toCodePoint()` | Java 5 | Đọc và ghép code point |
| `String.codePointAt()/codePointCount()` | Java 5 | Đọc và đếm code point |
| `String.offsetByCodePoints()` | Java 5 | Dịch vị trí theo code point |
| `StringBuilder.appendCodePoint()` | Java 5 | Thêm code point |
| `BreakIterator` | Java 1.1 trở lên | Duyệt boundary văn bản |
| `java.text.Normalizer` | Java 6 | Chuẩn hóa Unicode |
| `StandardCharsets.UTF_8` | Java 7 | Hằng charset chuẩn, thay cho tên charset dạng String |
| `String.codePoints()` | Java 8 | IntStream các code point; không có trong Java 5 |

Các API bổ sung sau Java 5 vẫn có thể dùng trong ứng dụng chạy JDK hiện đại, nhưng cần kiểm tra baseline runtime. Ví dụ Java 5 trong bài dùng các API đã có ở Java 5; phần Normalizer và StandardCharsets được ghi rõ mốc phiên bản.

Unicode properties và quy tắc segmentation được cập nhật theo từng JDK. Cùng một code point mới có thể được phân loại hoặc xử lý khác nhau trên runtime cũ và mới. Khi yêu cầu tương thích Unicode là một phần của hợp đồng sản phẩm, hãy cố định baseline JDK và kiểm thử trên đúng runtime triển khai.

## 22. Những lỗi thường gặp

| Nhận định hoặc cách làm sai | Hệ quả | Cách làm phù hợp |
| --- | --- | --- |
| Coi một char là một ký tự Unicode bất kỳ | Không biểu diễn được trực tiếp code point bổ sung | Dùng int code point hoặc String chứa surrogate pair |
| Coi String.length là số ký tự người dùng nhìn thấy | Đếm sai emoji và combining sequence | Xác định cần code point hay grapheme cluster |
| Duyệt char rồi xử lý mỗi char độc lập | Tách đôi surrogate pair | Duyệt codePointAt và tăng char index bằng charCount |
| Dùng substring theo số code point | Có thể cắt giữa surrogate pair | Tính char index bằng offsetByCodePoints |
| Nghĩ codePointCount đếm grapheme | Đếm riêng combining marks và emoji components | Dùng BreakIterator hoặc segmentation phù hợp |
| Nghĩ BreakIterator mọi JDK đều xử lý emoji giống nhau | Kết quả có thể khác theo Unicode data/runtime | Test trên baseline JDK và dữ liệu thực |
| So sánh equals với hai chuỗi nhìn giống nhau | Khác dãy code unit nên trả false | Chuẩn hóa theo chính sách rồi so sánh |
| Dùng length làm giới hạn byte | Payload có thể vượt giới hạn | Encode theo charset đích rồi đo byte |
| Bỏ qua surrogate đơn lẻ | Dữ liệu không hợp lệ có thể lan sang tầng khác | Validate và áp dụng chính sách rõ |
| Dùng display width dựa trên code point count | Căn cột sai với CJK/emoji | Dùng quy tắc display width theo môi trường |

## 23. Bài tập thực hành

Một ứng dụng nhận tên hiển thị của người dùng và cần giới hạn tên trong 12 ký tự hiển thị. Dữ liệu có thể chứa chữ có dấu, combining mark, emoji và ký tự ngoài BMP.

**Câu hỏi:**

1. Vì sao dùng `name.length() <= 12` chưa đáp ứng yêu cầu?
2. Nếu muốn giới hạn 12 code point, API nào phù hợp?
3. Vì sao substring(0, 12) có thể cắt giữa surrogate pair?
4. Làm thế nào duyệt từng code point mà không tách surrogate?
5. Một chữ e cộng combining acute có bao nhiêu code point và thường có bao nhiêu grapheme cluster?
6. Vì sao codePointCount vẫn chưa phải số ký tự hiển thị?
7. API nào có thể dùng để tìm boundary ký tự?
8. Vì sao cần kiểm thử BreakIterator trên đúng JDK triển khai?
9. Hai chuỗi NFC và NFD nhìn giống nhau có chắc equals trả true không?
10. Nếu API bên ngoài giới hạn request theo byte UTF-8, cần đo đại lượng nào?
11. Nếu dữ liệu chứa high surrogate không có low surrogate, hệ thống nên quyết định điều gì?
12. API String.codePoints có dùng được trên Java 5 không?

### Đáp án định hướng

1. length đếm UTF-16 code unit, không đếm grapheme cluster.
2. codePointCount kết hợp offsetByCodePoints để tìm điểm cắt.
3. Chỉ số substring là char index; vị trí 12 có thể nằm giữa high và low surrogate.
4. Dùng codePointAt(index), sau đó tăng index bằng Character.charCount(codePoint).
5. Hai code point, thường một grapheme cluster.
6. Một grapheme có thể gồm nhiều code point, ví dụ combining sequence hoặc emoji ZWJ.
7. BreakIterator.getCharacterInstance().
8. Boundary phụ thuộc Unicode data và implementation JDK.
9. Không. equals so sánh dãy code unit; cần chuẩn hóa cùng form nếu nghiệp vụ muốn canonical equivalence.
10. Số byte sau khi encode bằng UTF-8.
11. Từ chối, thay thế hoặc giữ lại theo chính sách xác thực văn bản đã định nghĩa.
12. Không. String.codePoints được bổ sung từ Java 8.

## 24. Checklist xử lý Unicode trong String

Trước khi thao tác văn bản, kiểm tra:

1. **Đơn vị:** yêu cầu cần UTF-16 unit, code point, grapheme cluster hay byte?
2. **Index:** API đang nhận char index hay code point offset?
3. **Surrogate:** dữ liệu có thể chứa cặp bổ sung hoặc surrogate đơn lẻ không?
4. **Iteration:** có duyệt bằng codePointAt và charCount khi cần code point không?
5. **Slicing:** điểm cắt có thể chia đôi surrogate hoặc grapheme không?
6. **Display:** có cần đếm ký tự người dùng nhìn thấy hay căn cột không?
7. **Boundary:** BreakIterator có đáp ứng ngôn ngữ và emoji của sản phẩm không?
8. **Normalization:** có cần NFC/NFD và quy tắc này có nhất quán lúc ghi/đọc không?
9. **Equality:** so sánh chính xác code unit hay canonical-equivalent?
10. **Encoding:** giới hạn kích thước theo byte có đo sau encode không?
11. **Runtime:** API có thuộc baseline Java cần hỗ trợ không?
12. **Unicode version:** JDK triển khai có dữ liệu Unicode phù hợp không?
13. **Tests:** có test supplementary code point, combining mark, ZWJ emoji, regional indicator và malformed surrogate không?

`char` là một UTF-16 code unit; `String.length()` đếm các đơn vị đó để phục vụ hệ chỉ số truyền thống của Java. Khi cần làm việc ở mức Unicode code point, dùng các API code point có từ Java 5; khi cần ranh giới ký tự hiển thị, dùng segmentation phù hợp như BreakIterator và kiểm thử trên runtime mục tiêu. Hãy xác định rõ đơn vị cần đếm trước khi cắt, so sánh, giới hạn payload hoặc căn chỉnh văn bản. Những phân biệt này vẫn thiết yếu khi xử lý String trong Java hiện đại.
