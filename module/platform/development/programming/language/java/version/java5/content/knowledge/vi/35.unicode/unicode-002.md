# Vùng BMP và các code point bổ sung

## 1. Unicode code point và cách Java biểu diễn văn bản

Unicode gán một giá trị số cho mỗi ký tự trong không gian mã của nó. Giá trị này gọi là **code point** (điểm mã), thường viết theo dạng U+XXXX, ví dụ U+0041 cho chữ A và U+1F600 cho emoji mặt cười.

Java biểu diễn chuỗi bằng UTF-16. Vì vậy, kiểu **char** lưu một **code unit** UTF-16 16 bit, chứ không phải lúc nào cũng là một code point hoàn chỉnh. Các code point trong vùng BMP được biểu diễn bằng một code unit; các code point bổ sung nằm ngoài BMP cần hai code unit gọi là một cặp surrogate.

Sự khác biệt này rất quan trọng khi xử lý văn bản quốc tế. Một đoạn mã dùng String.length() hoặc String.charAt() có thể hoạt động đúng với chữ Latin cơ bản nhưng xử lý sai khi gặp ký tự ngoài BMP. Java đã cung cấp các API code point từ Java 5 và tiếp tục hỗ trợ chúng trong các phiên bản hiện đại.

Sau bài học, bạn có thể:

- Phân biệt code point, UTF-16 code unit và byte trong một encoding.
- Xác định phạm vi BMP và vùng supplementary.
- Giải thích vai trò của high surrogate và low surrogate.
- Đọc, duyệt và tạo code point bằng API Character và String.
- Tránh giả định một char luôn đại diện một ký tự Unicode hoàn chỉnh.
- Hiểu vì sao chỉ số của String vẫn tính theo UTF-16 code unit.

## 2. Không gian mã Unicode

Unicode có không gian mã từ U+0000 đến U+10FFFF. Có thể chia thành hai vùng khái niệm:

| Vùng | Phạm vi | Đặc điểm |
| --- | --- | --- |
| BMP (Basic Multilingual Plane) | U+0000 đến U+FFFF | Các code point thuộc mặt phẳng cơ bản; phần lớn được biểu diễn bằng một UTF-16 code unit |
| Supplementary planes | U+10000 đến U+10FFFF | Các code point ngoài BMP; trong UTF-16 được biểu diễn bằng hai code unit |

BMP chứa nhiều hệ chữ đang được sử dụng rộng rãi, ký hiệu, dấu và các ký tự điều khiển. Những ký tự phổ biến như chữ Latin, phần lớn chữ Việt dựng sẵn, chữ CJK cơ bản và nhiều ký hiệu nằm trong BMP.

Các supplementary planes bổ sung thêm ký tự lịch sử, ký hiệu toán học, ký hiệu âm nhạc, emoji và nhiều hệ chữ khác. Một ứng dụng xử lý văn bản hiện đại cần có khả năng gặp code point ở cả hai vùng.

### 2.1. Surrogate không phải ký tự văn bản độc lập

Trong BMP có vùng U+D800 đến U+DFFF được dành riêng cho surrogate. Các giá trị này không đại diện cho ký tự Unicode thông thường (Unicode scalar value); chúng được dùng trong UTF-16 để mã hóa code point supplementary.

Phân chia vùng surrogate:

- U+D800 đến U+DBFF: high surrogate.
- U+DC00 đến U+DFFF: low surrogate.

Một high surrogate đứng trước một low surrogate tạo thành một cặp UTF-16 biểu diễn một code point từ U+10000 đến U+10FFFF. Một surrogate đứng riêng lẻ là chuỗi UTF-16 không ghép cặp; không nên xem nó như một ký tự Unicode hợp lệ để trao đổi dữ liệu.

### 2.2. Sơ đồ không gian mã

```text
Unicode code space
U+0000 ---------------------------------------- U+10FFFF
  |                    |                             |
  |        BMP         |      Supplementary          |
  |      U+0000        |       U+10000               |
  |      ...           |       ...                   |
  |      U+D7FF        |       U+10FFFF              |
  |      surrogate     |                             |
  |      U+D800-DFFF   |                             |
  |      ...           |                             |
  |      U+FFFF        |                             |

UTF-16:
BMP scalar value         -> one 16-bit code unit
Supplementary code point -> high surrogate + low surrogate
```

Sơ đồ thể hiện quan hệ giữa không gian mã Unicode và cách UTF-16 biểu diễn. Vùng surrogate nằm trong dải BMP về mặt vị trí số, nhưng được dành riêng cho cơ chế mã hóa surrogate pair.

## 3. BMP: Basic Multilingual Plane

BMP là mặt phẳng đầu tiên của Unicode, gồm các code point có giá trị từ U+0000 đến U+FFFF. Một code point BMP thông thường được biểu diễn bằng đúng một Java char.

Ví dụ:

| Ký tự | Code point | UTF-16 code unit |
| --- | --- | --- |
| A | U+0041 | 0041 |
| é | U+00E9 | 00E9 |
| 中 | U+4E2D | 4E2D |
| € | U+20AC | 20AC |

Trong Java:

```java
String text = "A\u00E9\u4E2D\u20AC";

System.out.println(text.length()); // 4
System.out.printf("U+%04X%n", (int) text.charAt(0));
System.out.printf("U+%04X%n", (int) text.charAt(1));
```

Ví dụ trên có bốn code unit và cả bốn đều là code point BMP không thuộc vùng surrogate. Vì vậy, trong trường hợp này length() tình cờ bằng số code point.

Không nên tổng quát hóa kết quả đó cho mọi chuỗi. Khi có code point supplementary, một code point chiếm hai code unit nên length() lớn hơn số code point.

## 4. Supplementary code point và surrogate pair

Các code point từ U+10000 trở lên không thể được biểu diễn bằng một char đơn. UTF-16 dùng hai code unit:

1. High surrogate nằm trong U+D800 đến U+DBFF.
2. Low surrogate nằm trong U+DC00 đến U+DFFF.

Hai code unit kết hợp theo công thức:

```text
codePoint = 0x10000
          + ((highSurrogate - 0xD800) << 10)
          +  (lowSurrogate  - 0xDC00)
```

Trong ứng dụng Java, không cần tự tính công thức này nếu có thể dùng các API Character:

- Character.isHighSurrogate(char)
- Character.isLowSurrogate(char)
- Character.isSurrogatePair(char, char)
- Character.toCodePoint(char, char)
- Character.toChars(int)

Ví dụ dùng emoji U+1F600:

```java
String emoji = "\uD83D\uDE00";

System.out.println(emoji.length()); // 2 UTF-16 code units
System.out.printf("U+%X%n", emoji.codePointAt(0)); // U+1F600
```

Chuỗi emoji có hai char, nhưng biểu diễn một code point. Hai escape Unicode lần lượt là high surrogate và low surrogate của cặp UTF-16 đó.

## 5. char là code unit, không phải luôn là một ký tự hoàn chỉnh

Java char có độ rộng 16 bit. Nó có thể lưu một code unit BMP hoặc một nửa của surrogate pair. Vì vậy, không nên gọi char là kiểu lưu mọi ký tự Unicode.

Xét hai chuỗi:

```java
String bmp = "A";
String supplementary = "\uD83D\uDE00";

System.out.println(bmp.length());            // 1
System.out.println(supplementary.length());  // 2

System.out.println(bmp.codePointCount(0, bmp.length())); // 1
System.out.println(supplementary.codePointCount(
        0, supplementary.length())); // 1
```

Hai chuỗi đều có một code point, nhưng số UTF-16 code unit khác nhau.

### 5.1. length() và codePointCount()

| API | Đếm gì? | Với chuỗi chứa U+1F600 |
| --- | --- | --- |
| String.length() | Số UTF-16 code unit | 2 |
| String.codePointCount(begin, end) | Số code point trong đoạn chỉ số | 1 |
| Character.charCount(codePoint) | Số UTF-16 code unit cần cho code point | 2 |

codePointCount() nhận chỉ số bắt đầu và kết thúc theo UTF-16 code unit, giống các API chỉ số khác của String. Kết quả trả về là số code point trong đoạn đó.

Một surrogate không ghép cặp được xử lý như một giá trị đơn trong phép duyệt code point của Java. Nếu ứng dụng yêu cầu văn bản phải chứa Unicode scalar value hợp lệ, cần kiểm tra và từ chối surrogate đơn lẻ thay vì giả định API đếm code point tự động xác thực dữ liệu.

## 6. Đọc code point từ String

Các phương thức codePointAt() và codePointBefore() giúp đọc code point thay vì lấy từng char:

```java
String text = "A\uD83D\uDE00B";

int first = text.codePointAt(0);
int middle = text.codePointAt(1);
int last = text.codePointBefore(text.length());

System.out.printf("first=U+%X%n", first);
System.out.printf("middle=U+%X%n", middle);
System.out.printf("last=U+%X%n", last);
```

Kết quả:

```text
first=U+41
middle=U+1F600
last=U+42
```

codePointAt(1) nhận ra high surrogate ở chỉ số 1 và low surrogate ngay sau nó, rồi trả về code point U+1F600. codePointBefore() làm việc theo hướng ngược lại từ vị trí kết thúc.

Nếu chỉ dùng charAt(1), kết quả là high surrogate, không phải code point U+1F600.

## 7. Duyệt String theo code point

Không nên duyệt chuỗi có thể chứa supplementary code point bằng cách tăng chỉ số từng đơn vị:

```java
for (int i = 0; i < text.length(); i++) {
    char unit = text.charAt(i);
    processChar(unit);
}
```

Vòng lặp này duyệt từng UTF-16 code unit. Với surrogate pair, nó gọi xử lý hai lần cho hai nửa của cùng một code point.

Có thể duyệt theo code point bằng codePointAt() và Character.charCount():

```java
String text = "A\uD83D\uDE00B";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);
    processCodePoint(codePoint);
    index += Character.charCount(codePoint);
}
```

Character.charCount(codePoint) trả về 1 với code point nằm trong BMP và 2 với supplementary code point. Chỉ số vẫn là offset theo UTF-16 code unit; bước nhảy giúp bỏ qua toàn bộ surrogate pair trong một lần.

### 7.1. String.codePoints() trong Java 8+

Java 8 bổ sung String.codePoints(), trả về IntStream chứa các code point:

```java
String text = "A\uD83D\uDE00B";

text.codePoints().forEach(codePoint -> {
    System.out.printf("U+%X%n", codePoint);
});
```

API này thuận tiện khi kết hợp với Stream. Đây là phần bổ sung từ Java 8; nếu cần mã nguồn tương thích Java 5, dùng vòng lặp codePointAt() và Character.charCount() ở trên.

## 8. Tạo chuỗi từ code point

Khi dữ liệu đầu vào là một code point kiểu int, dùng Character.toChars() để chuyển nó thành một hoặc hai char UTF-16:

```java
int codePoint = 0x1F600;
char[] units = Character.toChars(codePoint);
String emoji = new String(units);

System.out.println(emoji);
System.out.println(units.length); // 2
```

Character.toChars() trả về một mảng có một phần tử với code point BMP và hai phần tử với supplementary code point. Phương thức kiểm tra giá trị có nằm trong phạm vi code point mà Java hỗ trợ hay không; giá trị ngoài phạm vi sẽ gây IllegalArgumentException. Nếu ứng dụng yêu cầu Unicode scalar value, vẫn phải loại trừ vùng surrogate như hàm kiểm tra ở phần sau, vì kiểm tra phạm vi code point và kiểm tra scalar value là hai điều kiện khác nhau.

Có thể thêm code point vào StringBuilder:

```java
StringBuilder builder = new StringBuilder();
builder.append('A');
builder.appendCodePoint(0x1F600);
builder.append('B');

String result = builder.toString();
System.out.println(result);
```

appendCodePoint() tự tạo cách biểu diễn UTF-16 tương ứng. Không cần tự ghép high và low surrogate bằng phép toán bit.

## 9. Kiểm tra surrogate pair và dữ liệu không hợp lệ

Khi xử lý dữ liệu đến từ nguồn bên ngoài, có thể cần phát hiện surrogate pair hợp lệ và surrogate đơn lẻ:

```java
char high = '\uD83D';
char low = '\uDE00';

System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
System.out.println(Character.isSurrogatePair(high, low)); // true

int codePoint = Character.toCodePoint(high, low);
System.out.printf("U+%X%n", codePoint);
```

Để kiểm tra một giá trị là Unicode scalar value, ngoài giới hạn code point còn phải loại trừ vùng surrogate:

```java
static boolean isUnicodeScalarValue(int value) {
    return value >= Character.MIN_CODE_POINT
            && value <= Character.MAX_CODE_POINT
            && (value < 0xD800 || value > 0xDFFF);
}
```

Sự phân biệt này hữu ích ở ranh giới giao thức, dữ liệu lưu trữ hoặc khi xác thực đầu vào. Khái niệm code point trong không gian mã Unicode bao gồm cả vùng surrogate được dành riêng; Unicode scalar value loại trừ vùng đó.

### 9.1. Surrogate đơn lẻ

Một chuỗi Java có thể chứa một high surrogate không có low surrogate theo sau hoặc một low surrogate không có high surrogate đứng trước. Điều này có thể xuất hiện khi dữ liệu UTF-16 bị cắt giữa cặp, được tạo từ dữ liệu lỗi hoặc đến từ nguồn không kiểm tra tính hợp lệ.

Ví dụ:

```java
String broken = "\uD83D";

System.out.println(broken.length()); // 1
System.out.println(broken.codePointCount(0, broken.length())); // 1
System.out.printf("U+%X%n", broken.codePointAt(0)); // D83D
```

API code point của Java không tự sửa hoặc loại bỏ surrogate đơn lẻ. Nếu ứng dụng cần dữ liệu Unicode scalar hợp lệ, phải xác thực chuỗi theo chính sách riêng trước khi lưu hoặc gửi đi.

## 10. Chỉ số String vẫn là UTF-16 offset

Các API như charAt(), substring(), indexOf() và length() dùng chỉ số theo UTF-16 code unit. Những API code point như codePointAt() và codePointCount() không thay đổi quy ước chỉ số của String.

Ví dụ:

```java
String text = "A\uD83D\uDE00B";

System.out.println(text.length()); // 4 code units
System.out.println(text.codePointCount(0, text.length())); // 3 code points
System.out.println(text.charAt(1)); // high surrogate

int nextIndex = text.offsetByCodePoints(0, 2);
System.out.println(nextIndex); // 3: UTF-16 offset của B
```

offsetByCodePoints(index, count) di chuyển theo số code point nhưng trả về chỉ số UTF-16. Vì vậy, không được lấy kết quả codePointCount() rồi dùng nó như chỉ số ký tự trực tiếp cho substring().

Nếu cần cắt chuỗi theo code point, hãy tính offset bằng offsetByCodePoints() trước khi gọi substring():

```java
String text = "A\uD83D\uDE00B";
int start = text.offsetByCodePoints(0, 1);
int end = text.offsetByCodePoints(start, 1);
String oneCodePoint = text.substring(start, end);
```

Đoạn trên lấy code point thứ hai, dù nó chiếm hai UTF-16 code unit.

## 11. Code point, grapheme cluster và ký tự nhìn thấy

Code point không phải lúc nào cũng tương ứng một ký tự người dùng nhìn thấy. Một ký tự hiển thị có thể gồm:

- Một code point đơn.
- Một ký tự cơ sở và một hoặc nhiều combining mark.
- Nhiều code point kết hợp thành emoji sequence, chẳng hạn variation selector, skin tone modifier hoặc zero-width joiner.

Ví dụ, chữ é có thể được biểu diễn bằng một code point U+00E9 hoặc bằng e U+0065 kết hợp với combining acute accent U+0301. Hai biểu diễn này có thể nhìn giống nhau nhưng có số code point khác nhau.

Vì vậy:

- length() đếm UTF-16 code unit.
- codePointCount() đếm code point.
- Cả hai không nhất thiết đếm số ký tự người dùng cảm nhận hoặc số ô hiển thị trên giao diện.

Khi cần đếm ký tự hiển thị, đặt con trỏ hoặc cắt văn bản theo đơn vị người dùng nhìn thấy, cần xử lý grapheme cluster theo Unicode Text Segmentation. Đếm code point là bước đúng hơn so với đếm char, nhưng chưa đủ cho mọi thao tác giao diện.

## 12. Encoding và code point là hai khái niệm khác nhau

Code point là giá trị trong không gian mã Unicode. UTF-16 là cách biểu diễn code point thành các code unit 16 bit. UTF-8 là một encoding khác, biểu diễn code point thành một đến bốn byte.

Ví dụ U+1F600:

| Lớp biểu diễn | Dạng |
| --- | --- |
| Unicode code point | U+1F600 |
| UTF-16 | High surrogate D83D, low surrogate DE00 |
| UTF-8 | Bốn byte F0 9F 98 80 |

String.length() không trả số byte UTF-8. getBytes(UTF_8) trả byte encoding, còn codePointCount() đếm code point trong đoạn String.

Không nên dùng số UTF-16 code unit để tính dung lượng truyền mạng hoặc số byte lưu tệp. Hãy encode bằng charset được giao thức quy định rồi tính độ dài byte của kết quả.

## 13. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Nghĩ một char luôn là một ký tự Unicode hoàn chỉnh | char chỉ chứa một UTF-16 code unit | Dùng API code point khi cần xử lý supplementary |
| Dùng length() để đếm code point | length() đếm UTF-16 code unit | Dùng codePointCount() |
| Duyệt từng char rồi xử lý độc lập | Có thể tách đôi surrogate pair | Dùng codePointAt() và Character.charCount() |
| Cắt chuỗi ở giữa surrogate pair | Chỉ số substring là UTF-16 offset | Tính vị trí bằng offsetByCodePoints() |
| Tự ghép surrogate bằng công thức không kiểm tra | Có thể tạo cặp sai thứ tự hoặc ngoài miền | Dùng Character.toChars() và toCodePoint() |
| Coi surrogate đơn lẻ là Unicode scalar value | Surrogate được dành riêng cho UTF-16 | Xác thực và loại trừ U+D800..U+DFFF khi cần scalar |
| Nghĩ code point bằng ký tự người dùng nhìn thấy | Một grapheme có thể gồm nhiều code point | Dùng Unicode text segmentation khi cần thao tác theo grapheme |
| Nhầm code point với byte UTF-8 | Encoding tạo số byte khác với số code unit/code point | Encode theo charset rồi tính độ dài byte |
| Dùng chỉ số code point trực tiếp cho substring | String API vẫn dùng UTF-16 offset | Chuyển bằng offsetByCodePoints() |

## 14. Bài tập tự kiểm tra

1. Nêu phạm vi code point của BMP và supplementary planes.
2. Vì sao U+D800..U+DFFF nằm trong dải BMP nhưng không phải Unicode scalar value?
3. Một supplementary code point được biểu diễn bằng những loại surrogate nào?
4. Với chuỗi A + surrogate pair U+1F600 + B, so sánh length() và codePointCount().
5. Dùng codePointAt() để đọc U+1F600 từ chuỗi chứa surrogate pair.
6. Viết vòng lặp duyệt một String theo code point bằng Character.charCount().
7. Dùng Character.toChars() tạo chuỗi từ code point U+1F600.
8. Vì sao charAt(1) có thể trả về high surrogate thay vì emoji hoàn chỉnh?
9. Dùng offsetByCodePoints() để lấy code point thứ hai bằng substring.
10. Phân biệt code point, grapheme cluster và byte UTF-8.
11. Giải thích cách xử lý một high surrogate không có low surrogate đi kèm.
12. API String.codePoints() có từ phiên bản Java nào và lựa chọn nào dùng được với Java 5?

## 15. Nguyên tắc áp dụng trong Java hiện đại

- Xem char là UTF-16 code unit, không giả định nó luôn đại diện một code point.
- Dùng codePointAt(), codePointBefore(), codePointCount() và offsetByCodePoints() khi thao tác theo code point.
- Dùng Character.charCount(), isHighSurrogate(), isLowSurrogate(), isSurrogatePair(), toCodePoint() và toChars() thay cho tự ghép surrogate.
- Nhớ chỉ số String vẫn là UTF-16 offset, kể cả khi thao tác bằng code point.
- Xác thực surrogate đơn lẻ nếu dữ liệu phải tuân thủ Unicode scalar value.
- Dùng String.codePoints() từ Java 8 khi muốn xử lý bằng IntStream; dùng vòng lặp Character/String API cho mã Java 5.
- Phân biệt code point với grapheme cluster khi đếm hoặc cắt ký tự hiển thị.
- Phân biệt code point với byte của UTF-8/UTF-16 khi xử lý I/O và dung lượng.

## Tài liệu tham khảo

- [Java SE 25 API – Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html) — code point, surrogate, toChars(), toCodePoint() và charCount().
- [Java SE 25 API – String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html) — UTF-16 indexing, codePointAt(), codePointCount(), offsetByCodePoints() và codePoints().
- [Java SE 25 API – StringBuilder](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/StringBuilder.html) — appendCodePoint() để xây dựng chuỗi từ code point.
- [Unicode Standard – The Unicode Standard](https://www.unicode.org/versions/latest/) — không gian mã, BMP, supplementary planes và thuật ngữ Unicode.
- [Unicode Standard – UTF-16](https://www.unicode.org/versions/latest/core-spec/chapter-3/#G54330) — cách mã hóa supplementary code point bằng surrogate pair.
