# appendCodePoint và dữ liệu Unicode ngoài BMP

## 1. Vì sao StringBuilder cần appendCodePoint?

Trong mô hình API Java, String và StringBuilder được đánh chỉ số theo đơn vị mã UTF-16 (char). Nhiều code point thông dụng nằm trong Basic Multilingual Plane (BMP) và được biểu diễn bằng một char; các code point ngoài BMP cần hai char tạo thành một cặp surrogate.

Vì vậy, một ký tự như emoji 😀 có thể được người dùng nhìn như một biểu tượng, nhưng trong StringBuilder nó chiếm hai đơn vị char.

appendCodePoint(int) nhận một Unicode code point rồi thêm biểu diễn UTF-16 tương ứng vào builder. Phương thức này hữu ích khi dữ liệu đầu vào đã được biểu diễn bằng số code point, ví dụ đọc từ bảng mã, parser, protocol hoặc thuật toán xử lý Unicode.

Điểm cần phân biệt:

- append(char) thêm một đơn vị mã UTF-16.
- append(int) thêm biểu diễn số nguyên dạng thập phân.
- appendCodePoint(int) thêm ký tự tương ứng với Unicode code point.

Không thay appendCodePoint bằng append(int) khi biến int đang chứa code point.

## 2. Code unit, code point và ký tự hiển thị

Ba khái niệm này không đồng nhất:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| UTF-16 code unit | Một đơn vị char 16 bit trong Java | Một BMP code point thường chiếm 1; code point ngoài BMP chiếm 2 |
| Unicode code point | Một giá trị trong không gian mã Unicode từ U+0000 đến U+10FFFF | U+0041, U+1F600 |
| Grapheme cluster | Đơn vị văn bản mà người đọc thường cảm nhận như một ký tự | Chữ có dấu kết hợp, emoji có modifier hoặc chuỗi emoji ZWJ |

Ví dụ:

```java
String text = "A😀e\u0301";

System.out.println(text.length()); // 5 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 4 code points
```

Chuỗi gồm:

- A: một code unit và một code point.
- 😀: một code point ngoài BMP, dùng hai code unit.
- e kết hợp với combining acute accent U+0301: hai code point, thường hiển thị như một grapheme cluster é.

Do đó, length() không đếm code point và codePointCount() cũng không đếm grapheme cluster. Nếu giao diện cần đếm ký tự người dùng nhìn thấy, cần thuật toán phân đoạn grapheme phù hợp Unicode, không chỉ dùng length() hoặc codePointCount().

## 3. Cách appendCodePoint hoạt động

StringBuilder.appendCodePoint(int codePoint) thêm biểu diễn UTF-16 của code point:

- Code point trong BMP được thêm bằng một char.
- Code point ngoài BMP được chuyển thành high surrogate và low surrogate rồi thêm cả hai.
- Giá trị nằm ngoài miền code point hợp lệ làm phương thức ném IllegalArgumentException.

Ví dụ:

```java
StringBuilder builder = new StringBuilder();
builder.appendCodePoint('A');
builder.appendCodePoint(0x1F600); // 😀
builder.appendCodePoint(0x1F680); // 🚀

System.out.println(builder);
```

Không cần tự tính surrogate pair trong code ứng dụng thông thường. appendCodePoint giúp biểu đạt ý định rõ ràng và tránh đảo high/low surrogate.

## 4. appendCodePoint khác append(char) và append(int)

Đây là khác biệt quan trọng nhất khi làm việc với code point:

```java
int codePoint = 0x1F600;

StringBuilder correct = new StringBuilder();
correct.appendCodePoint(codePoint);

StringBuilder asNumber = new StringBuilder();
asNumber.append(codePoint);

System.out.println(correct);  // 😀
System.out.println(asNumber); // 128512
```

Overload append(int) được chọn vì kiểu đối số là int; nó thêm các chữ số 1, 2, 8, 5, 1, 2. Muốn thêm ký tự Unicode tương ứng, gọi rõ appendCodePoint.

Nếu tự tạo surrogate:

```java
int codePoint = 0x1F600;
char high = Character.highSurrogate(codePoint);
char low = Character.lowSurrogate(codePoint);

StringBuilder builder = new StringBuilder();
builder.append(high).append(low);
```

Cách thủ công này hợp lệ nếu tính đúng thứ tự, nhưng thường không cần thiết. Ưu tiên appendCodePoint để code thể hiện trực tiếp dữ liệu là code point.

## 5. Duyệt chuỗi theo code point

Vòng lặp tăng chỉ số từng đơn vị char có thể cắt đôi surrogate pair:

```java
String text = "A😀B";

for (int i = 0; i < text.length(); i++) {
    char unit = text.charAt(i);
    System.out.printf("U+%04X%n", (int) unit);
}
```

Với chuỗi trên, vòng lặp nhìn thấy hai surrogate riêng cho emoji. Nếu thuật toán cần xử lý từng code point, dùng codePointAt và tăng chỉ số theo Character.charCount:

```java
String text = "A😀B";

for (int i = 0; i < text.length();) {
    int codePoint = text.codePointAt(i);
    processCodePoint(codePoint);
    i += Character.charCount(codePoint);
}
```

Character.charCount(codePoint) trả về 1 cho code point nằm trong BMP và 2 cho code point ngoài BMP. Nếu chuỗi có surrogate đơn lẻ không ghép cặp, codePointAt trả giá trị surrogate tại vị trí đó và charCount là 1; việc duyệt không tự sửa dữ liệu sai cấu trúc.

### 5.1. Sao chép chuỗi theo code point

Có thể dùng vòng lặp trên để xây dựng một builder mới:

```java
static String copyByCodePoint(String source) {
    StringBuilder result = new StringBuilder(source.length());

    for (int i = 0; i < source.length();) {
        int codePoint = source.codePointAt(i);
        result.appendCodePoint(codePoint);
        i += Character.charCount(codePoint);
    }

    return result.toString();
}
```

Capacity ban đầu dùng source.length() vì đó là số code unit tối đa cần thiết để chứa lại cùng chuỗi. Nếu chỉ append các code point đã đọc từ nguồn, builder không cần nhiều hơn số code unit ban đầu.

## 6. Xây dựng chuỗi từ mảng code point

Khi dữ liệu được lưu dưới dạng các số nguyên, appendCodePoint là cách trực tiếp:

```java
int[] codePoints = {
        0x004A, // J
        0x0061, // a
        0x0076, // v
        0x0061, // a
        0x1F680 // 🚀
};

StringBuilder builder = new StringBuilder(codePoints.length);
for (int codePoint : codePoints) {
    builder.appendCodePoint(codePoint);
}

String result = builder.toString();
System.out.println(result); // Java🚀
```

Ví dụ dùng capacity bằng số phần tử code point chỉ là một ước lượng. Mỗi code point ngoài BMP cần hai code unit, nên capacity dự kiến chính xác hơn có thể tính tổng Character.charCount(codePoint) sau khi kiểm tra dữ liệu.

```java
static int requiredUtf16Units(int[] codePoints) {
    int units = 0;
    for (int codePoint : codePoints) {
        if (!isUnicodeScalarValue(codePoint)) {
            throw new IllegalArgumentException(
                    "Invalid Unicode scalar value: " + codePoint);
        }
        units = Math.addExact(units, Character.charCount(codePoint));
    }
    return units;
}
```

Math.addExact phát hiện tràn số nguyên thay vì để capacity bị tính sai âm hoặc nhỏ hơn dự kiến. Nếu không cần tính trước, để builder tự mở rộng thường đơn giản hơn.

## 7. Code point hợp lệ và Unicode scalar value

Không phải mọi số nguyên đều là code point hợp lệ. Không gian mã Unicode có giới hạn từ U+0000 đến U+10FFFF. Ngoài ra, dải U+D800 đến U+DFFF được dành cho surrogate trong UTF-16.

Cần phân biệt:

- Character.isValidCodePoint(value) kiểm tra giá trị nằm trong miền code point Unicode.
- Unicode scalar value là code point không nằm trong dải surrogate U+D800..U+DFFF.

Surrogate code point không phải scalar value. Trong một luồng văn bản Unicode chuẩn, dữ liệu ký tự cần được biểu diễn bằng scalar values; một surrogate đơn lẻ thường là dấu hiệu dữ liệu UTF-16 lỗi hoặc chưa hoàn chỉnh.

Lưu ý: Character.isValidCodePoint(0xD800) vẫn trả về true vì giá trị này nằm trong miền code point. appendCodePoint(0xD800) có thể thêm một surrogate đơn lẻ vào builder; nếu hợp đồng dữ liệu yêu cầu Unicode scalar value, ứng dụng phải loại trừ dải surrogate trước khi gọi.

Hàm kiểm tra scalar value:

```java
static boolean isUnicodeScalarValue(int value) {
    return Character.isValidCodePoint(value)
            && (value < Character.MIN_SURROGATE
                || value > Character.MAX_SURROGATE);
}
```

Nếu dữ liệu đến từ một nguồn không đáng tin cậy hoặc giao thức yêu cầu Unicode well-formed, hãy kiểm tra scalar value trước khi append. appendCodePoint kiểm tra miền code point nhưng không thay thế chính sách xác thực Unicode scalar của ứng dụng.

Ví dụ:

```java
static void appendValidated(StringBuilder target, int value) {
    if (!isUnicodeScalarValue(value)) {
        throw new IllegalArgumentException(
                "Not a Unicode scalar value: U+"
                        + Integer.toHexString(value));
    }
    target.appendCodePoint(value);
}
```

## 8. Surrogate pair và dữ liệu UTF-16 không hoàn chỉnh

Một code point ngoài BMP được mã hóa bằng hai code unit:

- High surrogate nằm trong U+D800..U+DBFF.
- Low surrogate nằm trong U+DC00..U+DFFF.

Thứ tự luôn là high surrogate trước, low surrogate sau. Java cung cấp API kiểm tra và chuyển đổi:

| API | Tác dụng |
| --- | --- |
| Character.isHighSurrogate(char) | Kiểm tra một code unit có phải high surrogate |
| Character.isLowSurrogate(char) | Kiểm tra một code unit có phải low surrogate |
| Character.isSurrogatePair(char, char) | Kiểm tra hai code unit có tạo thành cặp đúng thứ tự |
| Character.toCodePoint(char, char) | Ghép cặp surrogate thành code point |
| Character.highSurrogate(int) / lowSurrogate(int) | Tạo hai code unit từ code point ngoài BMP |
| Character.toChars(int) | Chuyển code point thành một hoặc hai char |

Ví dụ kiểm tra một cặp:

```java
int codePoint = 0x1F600;
char[] pair = Character.toChars(codePoint);

if (pair.length == 2
        && Character.isSurrogatePair(pair[0], pair[1])) {
    int restored = Character.toCodePoint(pair[0], pair[1]);
    System.out.printf("U+%X%n", restored);
}
```

Không tách một surrogate pair bằng cách cắt chuỗi theo chỉ số char tùy ý. Nếu cần cắt theo code point, dùng offsetByCodePoints để tìm ranh giới chỉ số UTF-16:

```java
String text = "A😀BC";
int endOfFirstTwoCodePoints = text.offsetByCodePoints(0, 2);
String firstTwo = text.substring(0, endOfFirstTwoCodePoints);

System.out.println(firstTwo); // A😀
```

offsetByCodePoints bảo đảm không cắt giữa một cặp surrogate hợp lệ. Nó không phân đoạn grapheme cluster; một emoji có modifier hoặc chuỗi ghép bằng zero-width joiner vẫn có thể gồm nhiều code point.

## 9. Xử lý chuỗi có surrogate đơn lẻ

Java String và StringBuilder có thể chứa các chuỗi UTF-16 không well-formed, ví dụ high surrogate không có low surrogate theo sau. Điều này có thể xuất hiện khi dữ liệu bị cắt ở giữa cặp, khi ghép chuỗi sai ranh giới hoặc khi nhận dữ liệu không hợp lệ.

Ví dụ tạo dữ liệu không hoàn chỉnh:

```java
String malformed = new String(new char[] { '\uD83D' });
System.out.println(malformed.length()); // 1
System.out.println(malformed.codePointCount(0, malformed.length())); // 1
```

codePointCount đếm surrogate đơn lẻ như một code point trong chuỗi Java, nhưng điều đó không biến nó thành Unicode scalar value hợp lệ. Vì vậy:

- Đừng dùng codePointCount như một bộ xác thực UTF-16.
- Đừng giả định mọi String đều chứa các cặp surrogate hoàn chỉnh.
- Nếu cần dữ liệu well-formed, kiểm tra cặp high/low surrogate hoặc dùng encoder ở chế độ báo lỗi.
- Khi cắt/ghép chuỗi, giữ ranh giới code point và kiểm tra đầu vào theo yêu cầu giao thức.

Một bộ kiểm tra UTF-16 well-formed có thể duyệt từng code unit:

```java
static boolean isWellFormedUtf16(CharSequence text) {
    for (int i = 0; i < text.length(); i++) {
        char current = text.charAt(i);
        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return false;
            }
            i++;
        } else if (Character.isLowSurrogate(current)) {
            return false;
        }
    }
    return true;
}
```

Hàm này chỉ kiểm tra cấu trúc surrogate pair. Nó không kiểm tra quy tắc nghiệp vụ, ký tự điều khiển, ký tự không được phép trong một protocol hoặc chuẩn hóa Unicode.

## 10. Code point không đồng nghĩa grapheme cluster

appendCodePoint thêm đúng một code point. Nhưng người dùng có thể xem nhiều code point là một ký tự hiển thị:

- Chữ cái cộng combining mark, ví dụ e + U+0301.
- Emoji cộng skin-tone modifier.
- Cờ được tạo từ hai regional indicator.
- Chuỗi emoji gia đình được nối bằng zero-width joiner.

Do đó, không dùng appendCodePoint để suy ra thao tác thêm một ký tự người dùng nhìn thấy. Nó thêm một code point cụ thể. Nếu cần giới hạn độ dài nhập liệu theo grapheme cluster, cần bộ phân đoạn văn bản theo Unicode, chẳng hạn BreakIterator hoặc thư viện xử lý grapheme phù hợp phiên bản Unicode mà ứng dụng hỗ trợ.

BreakIterator.getCharacterInstance(Locale) có thể được dùng để phân đoạn đơn vị ký tự theo quy tắc của JDK:

```java
import java.text.BreakIterator;
import java.util.Locale;

String text = "e\u0301";
BreakIterator iterator =
        BreakIterator.getCharacterInstance(Locale.ROOT);
iterator.setText(text);

int count = 0;
for (int start = iterator.first(),
         end = iterator.next();
     end != BreakIterator.DONE;
     start = end, end = iterator.next()) {
    count++;
}
```

Quy tắc phân đoạn phụ thuộc dữ liệu Unicode của JDK và mục tiêu sản phẩm. Nếu yêu cầu phải tuân thủ một phiên bản Unicode cụ thể hoặc xử lý emoji phức tạp, kiểm tra khả năng của thư viện phân đoạn được chọn.

## 11. Chuyển sang UTF-8 khi ghi ra ngoài

appendCodePoint tạo nội dung UTF-16 trong builder; nó không mã hóa UTF-8. Khi chuyển chuỗi thành byte, chọn charset ở bước ghi:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

StringBuilder builder = new StringBuilder();
builder.append("Hello ");
builder.appendCodePoint(0x1F600);

byte[] utf8 = builder.toString().getBytes(StandardCharsets.UTF_8);
Files.write(Path.of("message.txt"), utf8);
```

Trong code thực tế, có thể dùng Files.writeString(path, text, StandardCharsets.UTF_8) trên Java hiện đại. Điểm quan trọng là chọn charset rõ ràng; không phụ thuộc charset mặc định của máy.

Nếu dữ liệu có thể chứa surrogate đơn lẻ và ứng dụng cần từ chối thay vì thay thế bằng ký tự thay thế, dùng CharsetEncoder với CodingErrorAction.REPORT:

```java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;

static ByteBuffer encodeStrictUtf8(String text)
        throws CharacterCodingException {
    CharsetEncoder encoder = StandardCharsets.UTF_8.newEncoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT);
    return encoder.encode(CharBuffer.wrap(text));
}
```

Encoder ở chế độ REPORT ném CharacterCodingException khi gặp input malformed hoặc không ánh xạ được. Đây là lựa chọn phù hợp khi dữ liệu phải tuân thủ encoding nghiêm ngặt; nếu chính sách cho phép thay thế, dùng hành vi replacement mặc định hoặc cấu hình rõ ràng.

## 12. Dùng codePoints() khi xử lý chuỗi bằng stream

Từ Java 8, String.codePoints() cung cấp IntStream gồm các code point của chuỗi:

```java
String text = "A😀B";

text.codePoints()
        .forEach(codePoint -> System.out.printf("U+%04X%n", codePoint));

StringBuilder copy = new StringBuilder(text.length());
text.codePoints().forEach(copy::appendCodePoint);
```

Stream này thuận tiện cho pipeline xử lý code point. Nó không phân đoạn grapheme cluster và vẫn biểu diễn surrogate đơn lẻ theo quy tắc duyệt code point của Java.

Với logic cần chỉ số UTF-16, vòng lặp codePointAt kết hợp Character.charCount thường dễ kiểm soát hơn stream.

## 13. Các lỗi thường gặp

| Lỗi | Vì sao sai | Cách xử lý |
| --- | --- | --- |
| Gọi append(codePoint) | Overload append(int) ghi số thập phân | Dùng appendCodePoint(codePoint) |
| Gọi append((char) codePoint) cho code point ngoài BMP | Ép kiểu làm mất phần thông tin cần cho surrogate pair | Dùng appendCodePoint hoặc Character.toChars |
| Coi length() là số code point | length() đếm UTF-16 code unit | Dùng codePointCount khi cần đếm code point |
| Tăng chỉ số từng char khi xử lý code point | Có thể xử lý high/low surrogate như hai giá trị độc lập | Dùng codePointAt và Character.charCount |
| Coi một code point là một ký tự hiển thị | Grapheme cluster có thể gồm nhiều code point | Dùng phân đoạn grapheme khi yêu cầu là độ dài hiển thị |
| Chỉ gọi isValidCodePoint để xác thực scalar | Dải surrogate nằm trong miền code point nhưng không phải scalar value | Loại trừ U+D800..U+DFFF khi cần scalar |
| Giả định mọi String đều well-formed UTF-16 | Java cho phép chuỗi chứa surrogate đơn lẻ | Validate khi nhận dữ liệu không tin cậy hoặc trước khi encode strict |
| Cắt chuỗi giữa surrogate pair | Tạo UTF-16 không hoàn chỉnh | Tìm offset bằng offsetByCodePoints |
| Nghĩ appendCodePoint mã hóa UTF-8 | Builder biểu diễn ký tự theo UTF-16 | Chọn charset ở bước encode/write |
| Không đặt charset khi ghi file | Kết quả phụ thuộc cấu hình mặc định | Chỉ định StandardCharsets.UTF_8 |

## 14. Bài tập tự kiểm tra

### Bài 1: append(int) hay appendCodePoint?

Biến int cp = 0x1F600. Gọi builder.append(cp) tạo ra gì?

**Đáp án:** Ghi chuỗi chữ số thập phân 128512. Muốn thêm emoji 😀, gọi builder.appendCodePoint(cp).

### Bài 2: Độ dài emoji

Sau new StringBuilder().appendCodePoint(0x1F600), length() bằng bao nhiêu?

**Đáp án:** Bằng 2 vì code point ngoài BMP được biểu diễn bằng cặp UTF-16 surrogate.

### Bài 3: Đếm code point

Chuỗi A😀B có bao nhiêu code unit và bao nhiêu code point?

**Đáp án:** 4 code unit UTF-16 và 3 code point.

### Bài 4: Duyệt code point

Vì sao vòng lặp i++ với charAt(i) không phù hợp nếu thuật toán cần xử lý code point?

**Đáp án:** Nó có thể xử lý hai surrogate của cùng một code point ngoài BMP như hai đơn vị riêng. Dùng codePointAt(i) và tăng i bằng Character.charCount(codePoint).

### Bài 5: Scalar value

Character.isValidCodePoint(0xD800) có đồng nghĩa U+D800 là Unicode scalar value không?

**Đáp án:** Không. U+D800 thuộc dải surrogate; scalar value phải loại trừ U+D800..U+DFFF.

### Bài 6: Grapheme cluster

Vì sao codePointCount() không đủ để đếm số ký tự người dùng nhìn thấy trong chuỗi e + combining acute accent?

**Đáp án:** Chuỗi có hai code point nhưng thường hiển thị như một grapheme cluster. Cần phân đoạn grapheme.

### Bài 7: Mã hóa UTF-8

appendCodePoint(0x1F600) có tự chuyển builder sang UTF-8 không?

**Đáp án:** Không. Builder biểu diễn nội dung theo UTF-16. Chọn StandardCharsets.UTF_8 khi chuyển thành byte hoặc ghi file.

### Bài 8: Surrogate đơn lẻ

codePointCount() trả 1 cho một high surrogate đứng riêng. Điều đó có chứng minh chuỗi well-formed không?

**Đáp án:** Không. Java đếm surrogate đơn lẻ như một giá trị tại vị trí đó; cần kiểm tra cặp surrogate nếu yêu cầu UTF-16 well-formed.

## 15. Tài liệu đối chiếu

- [Java SE 25 API — StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html): appendCodePoint, codePointAt và các thao tác builder.
- [Java SE 25 API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html): code point, surrogate, kiểm tra scalar value và chuyển đổi UTF-16.
- [Java SE 25 API — String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html): codePointCount, codePoints, offsetByCodePoints và mô hình UTF-16.
- [Java SE 25 API — CharsetEncoder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/CharsetEncoder.html): mã hóa ký tự thành byte và chính sách lỗi malformed input.
- [Java SE 25 API — BreakIterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/BreakIterator.html): phân đoạn văn bản theo ranh giới ký tự, từ và câu.

**Ghi nhớ:** appendCodePoint(int) thêm biểu diễn UTF-16 của một code point; append(int) chỉ thêm chữ số của số nguyên. Code point ngoài BMP chiếm hai code unit, còn grapheme cluster có thể gồm nhiều code point. Khi xử lý Unicode, duyệt bằng codePointAt/charCount, xác thực scalar value nếu cần dữ liệu well-formed và chọn UTF-8 rõ ràng ở bước ghi byte.
