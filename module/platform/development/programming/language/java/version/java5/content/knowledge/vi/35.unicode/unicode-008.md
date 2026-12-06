# String.codePointCount và String.offsetByCodePoints

Java biểu diễn `String` bằng UTF-16. Vì vậy, index mà `length()`, `charAt()`, `substring()` và nhiều API chuỗi sử dụng là **UTF-16 code unit index**, không phải vị trí Unicode code point hay số ký tự người dùng nhìn thấy. Với ký tự ngoài Basic Multilingual Plane (BMP), một code point được mã hóa bằng hai `char` gọi là surrogate pair.

Hai API `String.codePointCount(beginIndex, endIndex)` và `String.offsetByCodePoints(index, codePointOffset)` giúp đếm hoặc di chuyển theo Unicode code point thay vì đếm từng UTF-16 code unit. Chúng rất hữu ích khi xử lý văn bản đa ngôn ngữ, emoji, giới hạn độ dài theo code point hoặc cắt một đoạn theo vị trí code point. Tuy nhiên, code point vẫn chưa đồng nghĩa với một ký tự hiển thị: chữ có dấu kết hợp và emoji sequence có thể gồm nhiều code point.

Bài thuộc chương **Unicode** của module `JAVA_VERSION_JAVA5`. Module hệ thống hóa các nền tảng Java 5 còn được dùng trong Java hiện đại; nội dung tập trung vào hợp đồng API, chỉ số UTF-16, surrogate, cách chuyển đổi index và những giới hạn cần biết khi xử lý văn bản Unicode.

`String.codePointCount()` và `String.offsetByCodePoints()` có từ Java 5. `String.codePoints()` là API stream được bổ sung ở Java 8; đây là tiện ích hiện hành để duyệt code point.

## 1. Ba đơn vị thường bị nhầm lẫn

Khi xử lý văn bản, cần phân biệt ba khái niệm:

| Đơn vị | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| UTF-16 code unit | Một đơn vị 16 bit được lưu trong `char` | Một ký tự BMP thường chiếm 1; emoji ngoài BMP chiếm 2 |
| Unicode code point | Một giá trị trong không gian mã Unicode từ U+0000 đến U+10FFFF | Emoji U+1F600 là 1 code point |
| Grapheme cluster | Đơn vị gần với một ký tự mà người dùng cảm nhận khi đọc | `e` + combining acute accent có thể hiển thị thành `é` |

Java `String.length()` trả về số UTF-16 code unit. Nó không đếm code point hoặc grapheme cluster.

Ví dụ:

```java
String text = "A😀B";

System.out.println(text.length()); // 4 UTF-16 code unit
System.out.println(text.codePointCount(0, text.length())); // 3 code point
```

Chuỗi có bốn code unit: `A`, hai code unit tạo surrogate pair cho emoji, và `B`. Nhưng nó có ba code point.

## 2. Vì sao UTF-16 có surrogate pair?

Unicode có các code point lớn hơn U+FFFF. UTF-16 biểu diễn:

- Code point trong BMP (U+0000 đến U+FFFF, ngoại trừ vùng surrogate) bằng một code unit.
- Code point ngoài BMP bằng hai code unit: high surrogate và low surrogate.

Ví dụ emoji U+1F600 được biểu diễn bằng cặp `\uD83D\uDE00`:

```java
String emoji = "\uD83D\uDE00";

System.out.println(emoji.length()); // 2
System.out.printf("U+%X%n", emoji.codePointAt(0)); // U+1F600
```

Hai `char` ở đây không phải hai code point riêng biệt khi chúng tạo thành một surrogate pair hợp lệ. API code point của Java nhận diện cặp đó và trả về một giá trị `int`.

## 3. `length()` khác `codePointCount()`

`codePointCount(beginIndex, endIndex)` trả về số Unicode code point trong đoạn có biên UTF-16 từ `beginIndex` (bao gồm) đến `endIndex` (không bao gồm).

```java
String text = "A😀B";
int codeUnits = text.length();
int codePoints = text.codePointCount(0, text.length());

System.out.println(codeUnits); // 4
System.out.println(codePoints); // 3
```

Đối số `beginIndex` và `endIndex` vẫn là index theo UTF-16 code unit. Kết quả mới là số code point. Không truyền code-point index trực tiếp vào hai tham số này nếu chưa đổi sang UTF-16 index.

## 4. Cú pháp và hợp đồng của `codePointCount()`

Chữ ký:

```java
int codePointCount(int beginIndex, int endIndex)
```

Quy tắc:

- `beginIndex` và `endIndex` là index UTF-16.
- Phạm vi phải thỏa `0 <= beginIndex <= endIndex <= length()`.
- Khoảng đếm là nửa mở `[beginIndex, endIndex)`.
- Một surrogate pair hợp lệ nằm trọn trong đoạn được đếm là một code point.
- Kết quả không phải số grapheme cluster hoặc số ký tự hiển thị.

Nếu một đầu mút nằm giữa surrogate pair, đoạn được yêu cầu không chứa trọn cặp đó. Code unit surrogate đơn lẻ trong phạm vi được tính như một giá trị code point riêng; phương thức không xác thực toàn bộ chuỗi là UTF-16 well-formed.

Index ngoài phạm vi ném `IndexOutOfBoundsException`.

## 5. Đếm code point trong một đoạn

Có thể đếm một phần chuỗi mà không tạo substring:

```java
String text = "A😀BC";

int begin = 1;
int end = 3;
int count = text.codePointCount(begin, end);

System.out.println(count); // 1: surrogate pair của emoji
```

`begin` và `end` ở ví dụ là UTF-16 index. Đoạn `[1, 3)` bao trọn hai code unit của emoji, nên kết quả là một code point.

Nếu muốn đếm code point trong phần đuôi:

```java
int countFrom = text.codePointCount(2, text.length());
```

Ở đây index 2 nằm giữa surrogate pair trong ví dụ. Đoạn bắt đầu từ low surrogate nên low surrogate được tính riêng. Nếu mục tiêu nghiệp vụ là đếm các code point hoàn chỉnh, hãy chọn biên không tách surrogate pair.

## 6. `offsetByCodePoints()` di chuyển theo code point

`offsetByCodePoints(index, codePointOffset)` trả về một UTF-16 index sau khi di chuyển từ `index` theo số code point chỉ định.

```java
String text = "A😀B";

int afterEmoji = text.offsetByCodePoints(0, 2);
System.out.println(afterEmoji); // 3: UTF-16 index trước B
```

Từ index 0:

1. Di chuyển qua `A`: một code point, một code unit.
2. Di chuyển qua emoji: một code point, hai code unit.

Vì vậy, sau hai code point, UTF-16 index là 3. Giá trị trả về là index dùng được với `substring()`, `charAt()` hoặc API nhận index UTF-16.

## 7. Cú pháp và giới hạn của `offsetByCodePoints()`

Chữ ký:

```java
int offsetByCodePoints(int index, int codePointOffset)
```

Trong đó:

- `index` là UTF-16 index ban đầu, nằm trong `[0, length()]`.
- `codePointOffset` là số code point cần di chuyển; số dương đi về phía cuối, số âm đi về phía đầu.
- Kết quả là UTF-16 index tại vị trí sau khi di chuyển.
- Nếu không thể di chuyển đủ số code point mà vẫn nằm trong chuỗi, phương thức ném `IndexOutOfBoundsException`.

Index ban đầu có thể là vị trí giữa surrogate pair. Khi cần thao tác theo code point như một ký tự hoàn chỉnh, nên bắt đầu ở ranh giới code point để tránh diễn giải một surrogate đơn lẻ như một giá trị độc lập.

## 8. Di chuyển tiến và lùi

Offset dương đi về phía cuối chuỗi:

```java
String text = "A😀B";
int index = text.offsetByCodePoints(0, 2);
System.out.println(index); // 3
```

Offset âm đi về phía đầu:

```java
String text = "A😀B";
int index = text.offsetByCodePoints(text.length(), -2);
System.out.println(index); // 1: bắt đầu surrogate pair của emoji
```

Ví dụ thứ hai bắt đầu ở cuối chuỗi, đi lùi qua `B` rồi qua emoji. Kết quả là UTF-16 index 1, vị trí high surrogate của emoji.

Nếu offset vượt quá đầu hoặc cuối chuỗi, phương thức ném `IndexOutOfBoundsException`; không tự clamp về 0 hoặc length.
## 9. Đổi code-point index sang UTF-16 index

Nếu một giao diện hoặc thuật toán lưu vị trí theo code point, cần đổi vị trí đó trước khi gọi API nhận UTF-16 index:

```java
String text = "A😀B";
int codePointIndex = 2; // Vị trí của B nếu đếm từ 0 theo code point.

int charIndex = text.offsetByCodePoints(0, codePointIndex);
char value = text.charAt(charIndex);

System.out.println(charIndex); // 3
System.out.println(value);     // B
```

`offsetByCodePoints(0, codePointIndex)` đi từ đầu chuỗi qua số code point cần thiết và trả về UTF-16 index. Với chuỗi có surrogate pair, hai hệ chỉ số không tăng cùng một lượng.

Nếu code-point index được lấy từ input, kiểm tra nó nằm trong khoảng `[0, text.codePointCount(0, text.length())]` trước khi chuyển đổi. Nếu nó vượt phạm vi, thao tác sẽ ném `IndexOutOfBoundsException`.

## 10. Đổi UTF-16 index sang số code point tính từ đầu

Khi đã có một UTF-16 index hợp lệ và muốn biết có bao nhiêu code point đứng trước nó:

```java
String text = "A😀B";
int charIndex = 3;

int codePointIndex = text.codePointCount(0, charIndex);
System.out.println(codePointIndex); // 2
```

Index phải là ranh giới phù hợp nếu mục tiêu là vị trí giữa các code point hoàn chỉnh. Nếu index nằm giữa surrogate pair, đoạn đếm chỉ chứa một nửa cặp; code unit surrogate đó được tính riêng.

Hai phép đổi có thể dùng cùng nhau:

```java
int charIndex = text.offsetByCodePoints(0, codePointIndex);
int verifiedCodePointIndex = text.codePointCount(0, charIndex);
```

Với index nằm trong phạm vi và ở ranh giới code point, giá trị round-trip giữ nguyên.

## 11. Cắt chuỗi theo vị trí code point

`substring(beginIndex, endIndex)` nhận UTF-16 index. Để cắt theo code-point index, chuyển cả hai biên:

```java
String text = "A😀BC";
int startCodePoint = 1;
int endCodePoint = 3;

int startChar = text.offsetByCodePoints(0, startCodePoint);
int endChar = text.offsetByCodePoints(0, endCodePoint);

String part = text.substring(startChar, endChar);
System.out.println(part); // 😀B
```

Khoảng code point cũng dùng quy ước nửa mở `[startCodePoint, endCodePoint)`. Cách đổi hai biên giúp tránh cắt đôi một surrogate pair hợp lệ.

Nếu chỉ muốn lấy một số lượng code point từ vị trí bắt đầu:

```java
int startChar = text.offsetByCodePoints(0, startCodePoint);
int endChar = text.offsetByCodePoints(startChar, count);
String part = text.substring(startChar, endChar);
```

Kiểm tra start và count theo quy tắc nghiệp vụ trước khi gọi. Nếu không thể di chuyển đủ số code point, `offsetByCodePoints()` sẽ báo index ngoài phạm vi.

## 12. Kết hợp với `codePointAt()` và `codePointBefore()`

`codePointAt(index)` đọc code point bắt đầu tại UTF-16 index. `codePointBefore(index)` đọc code point đứng ngay trước index:

```java
String text = "A😀B";

int emoji = text.codePointAt(1);
int emojiBeforeB = text.codePointBefore(3);

System.out.printf("U+%X%n", emoji);        // U+1F600
System.out.printf("U+%X%n", emojiBeforeB); // U+1F600
```

Hai method này nhận index theo UTF-16. `codePointAt(1)` nhận high surrogate của emoji và nhận diện low surrogate kế tiếp; `codePointBefore(3)` nhận diện cặp nằm ngay trước index 3.

Khi duyệt ngược:

```java
String text = "A😀B";

for (int i = text.length(); i > 0;) {
    int codePoint = text.codePointBefore(i);
    System.out.println(Character.toChars(codePoint));
    i -= Character.charCount(codePoint);
}
```

`Character.charCount(codePoint)` trả 1 hoặc 2, cho biết cần lùi bao nhiêu UTF-16 code unit.

## 13. `String.codePoints()` khác `String.chars()`

Java cung cấp hai stream dễ nhầm:

| API | Phần tử của IntStream |
| --- | --- |
| `String.chars()` | UTF-16 code unit được zero-extend thành int |
| `String.codePoints()` | Unicode code point; surrogate pair hợp lệ được kết hợp thành một int |

Ví dụ:

```java
String text = "A😀B";

System.out.println(text.chars().count());      // 4
System.out.println(text.codePoints().count()); // 3
```

Nếu cần xử lý theo code point, dùng `codePoints()`:

```java
String text = "A😀B";
text.codePoints().forEach(cp ->
    System.out.printf("U+%X%n", cp)
);
```

Không dùng `chars()` rồi giả định mỗi phần tử là một Unicode code point. Với supplementary character, stream chars phát ra hai giá trị surrogate riêng.

## 14. Lone surrogate và chuỗi UTF-16 không hoàn chỉnh

Java `String` có thể chứa một UTF-16 code unit là surrogate không ghép cặp, ví dụ high surrogate đứng riêng. Một chuỗi như vậy không phải UTF-16 well-formed, nhưng Java vẫn có thể lưu nó.

Các API code point không tự xác thực toàn bộ chuỗi:

- Surrogate pair hợp lệ được nhận diện là một code point.
- Surrogate đơn lẻ được xử lý như một giá trị riêng khi đếm hoặc duyệt.
- `codePointCount()` không tự sửa, loại bỏ hay chuẩn hóa surrogate lỗi.
- `offsetByCodePoints()` di chuyển theo cách đếm tương ứng; nó không bảo đảm mọi ranh giới trả về đều là grapheme hoặc ký tự hiển thị.

Nếu dữ liệu đến từ nguồn không tin cậy hoặc giao thức yêu cầu Unicode scalar value hợp lệ, hãy xác thực UTF-16 trước khi lưu, xử lý hoặc mã hóa. Không đồng nhất việc một `String` được Java chấp nhận với việc chuỗi đó đã hợp lệ theo mọi chuẩn trao đổi văn bản.

## 15. Code point không phải grapheme cluster

Một code point có thể biểu diễn một ký hiệu, nhưng một ký tự hiển thị có thể gồm nhiều code point. Ví dụ chữ `é` có thể được biểu diễn theo hai cách tương đương về mặt chuẩn tắc:

```java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.codePointCount(0, composed.length()));    // 1
System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
```

Hai chuỗi có thể hiển thị giống nhau nhưng số code point khác nhau. Emoji có skin tone, variation selector hoặc ZWJ sequence cũng có thể gồm nhiều code point nhưng được hiển thị như một grapheme cluster.

Vì vậy:

- Dùng `codePointCount()` khi yêu cầu thật sự là số Unicode code point.
- Không dùng nó để đếm số ký tự mà người dùng nhìn thấy.
- Nếu cần giới hạn/cắt theo grapheme cluster, dùng thuật toán phân đoạn grapheme phù hợp, chẳng hạn `BreakIterator.getCharacterInstance(locale)` hoặc regex `\X` trên JDK hỗ trợ extended grapheme cluster.

Chọn cách phân đoạn theo yêu cầu ngôn ngữ và phiên bản Unicode mà sản phẩm cần hỗ trợ.

## 16. Chuẩn hóa Unicode là một vấn đề riêng

Hai chuỗi có thể tương đương về mặt văn bản nhưng có biểu diễn code point khác nhau. Ví dụ `é` có thể là một code point dựng sẵn U+00E9 hoặc hai code point `e` + U+0301. `codePointCount()` đếm biểu diễn đang có, không tự chuẩn hóa.

Java cung cấp `Normalizer` để chuẩn hóa theo các dạng Unicode như NFC và NFD:

```java
import java.text.Normalizer;

String decomposed = "e\u0301";
String normalized = Normalizer.normalize(
    decomposed,
    Normalizer.Form.NFC
);

System.out.println(normalized.codePointCount(0, normalized.length())); // 1
```

Chỉ chuẩn hóa khi hợp đồng dữ liệu yêu cầu so sánh hoặc lưu văn bản theo dạng chuẩn tắc. Không tự ý chuẩn hóa mọi chuỗi, đặc biệt khi dữ liệu là password, token, dữ liệu ký số hoặc định danh có quy tắc riêng.

## 17. Kiểm tra code point và Unicode scalar value

`Character.isValidCodePoint(int)` kiểm tra một số nguyên có nằm trong phạm vi code point Unicode hay không:

```java
int codePoint = 0x1F600;
if (Character.isValidCodePoint(codePoint)) {
    String value = new String(Character.toChars(codePoint));
}
```

Nếu giao thức yêu cầu Unicode scalar value, cần thêm điều kiện loại vùng surrogate U+D800 đến U+DFFF. Vùng surrogate được dành cho mã hóa UTF-16 pair, không phải scalar value độc lập:

```java
static boolean isUnicodeScalarValue(int codePoint) {
    return Character.isValidCodePoint(codePoint)
        && (codePoint < Character.MIN_SURROGATE
            || codePoint > Character.MAX_SURROGATE);
}
```

`codePointCount()` và `offsetByCodePoints()` là API đếm/di chuyển trong chuỗi; chúng không thay thế validation của giao thức. Khi nhận số nguyên code point từ bên ngoài, xác thực theo đúng định nghĩa dữ liệu mà ứng dụng yêu cầu.

## 18. Ví dụ tiện ích: lấy một code point theo chỉ số

Một helper có thể nhận code-point index rồi trả về giá trị code point:

```java
static int codePointAtIndex(String text, int codePointIndex) {
    int total = text.codePointCount(0, text.length());
    if (codePointIndex < 0 || codePointIndex >= total) {
        throw new IndexOutOfBoundsException("codePointIndex out of range");
    }

    int charIndex = text.offsetByCodePoints(0, codePointIndex);
    return text.codePointAt(charIndex);
}
```

Helper xác thực index theo số code point, đổi sang UTF-16 index rồi mới gọi `codePointAt()`. Kết quả là `int` vì supplementary code point không thể biểu diễn bằng một `char`.

Nếu cần một String gồm đúng code point đó:

```java
int codePoint = codePointAtIndex("A😀B", 1);
String oneCodePoint = new String(Character.toChars(codePoint));
```

Một code point có thể vẫn không tương ứng với một grapheme cluster hoàn chỉnh; ví dụ lấy riêng combining mark có thể tạo chuỗi hiển thị không mong muốn.

## 19. Ví dụ tiện ích: lấy đoạn theo code-point range

Có thể đóng gói phép đổi index thành helper:

```java
static String substringByCodePoints(
        String text, int startCodePoint, int endCodePoint) {
    int total = text.codePointCount(0, text.length());
    if (startCodePoint < 0
            || endCodePoint < startCodePoint
            || endCodePoint > total) {
        throw new IndexOutOfBoundsException("code point range out of bounds");
    }

    int startChar = text.offsetByCodePoints(0, startCodePoint);
    int endChar = text.offsetByCodePoints(0, endCodePoint);
    return text.substring(startChar, endChar);
}
```

Ví dụ:

```java
String text = "A😀BC";
String part = substringByCodePoints(text, 1, 3);
System.out.println(part); // 😀B
```

Helper làm rõ hợp đồng đầu vào là code-point index. API `String.substring()` bên dưới vẫn nhận UTF-16 index, vì vậy việc chuyển đổi là bắt buộc.

## 20. Hiệu năng và cách dùng phù hợp

`codePointCount(begin, end)` và `offsetByCodePoints(index, offset)` có thể phải duyệt các code unit trong đoạn để nhận diện surrogate pair. Không nên giả định hai thao tác này luôn là O(1).

Khuyến nghị:

- Nếu lặp nhiều lần trên cùng một chuỗi, tránh tính lại tổng code point ở mỗi vòng lặp nếu có thể giữ kết quả hợp lệ.
- Nếu duyệt tuần tự, dùng `codePoints()` hoặc duyệt bằng `codePointAt()` và `Character.charCount()` thay vì liên tục đổi index từ đầu chuỗi.
- Nếu chỉ cần kiểm tra độ dài UTF-16 cho một API Java nhận index char, dùng `length()`.
- Nếu cần giới hạn theo code point, dùng `codePointCount()`; nếu cần giới hạn theo ký tự hiển thị, dùng grapheme segmentation.
- Đo hiệu năng trên dữ liệu và JDK thực tế trước khi thêm cache hoặc cấu trúc chỉ mục riêng.

Ví dụ duyệt tuần tự không tính lại offset từ đầu:

```java
for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);
    process(codePoint);
    index += Character.charCount(codePoint);
}
```

## 21. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng `length()` như số code point | Supplementary character bị đếm thành hai | Dùng `codePointCount(0, length())` |
| Truyền code-point index vào `substring()` | Cắt sai vị trí vì substring nhận UTF-16 index | Đổi biên bằng `offsetByCodePoints()` |
| Nghĩ `codePointCount()` nhận code-point index | Đoạn đếm sai hoặc tách surrogate pair | Nhớ hai tham số là UTF-16 index |
| Nghĩ `offsetByCodePoints()` trả code-point index | Dùng sai kết quả với charAt/substring | Kết quả là UTF-16 index |
| Cho rằng code point là ký tự hiển thị | Đếm sai chữ kết hợp dấu và emoji sequence | Phân biệt grapheme cluster |
| Dùng `chars()` khi cần code point | Surrogate pair bị tách thành hai phần tử | Dùng `codePoints()` |
| Cho rằng API tự sửa lone surrogate | Dữ liệu UTF-16 không hợp lệ vẫn tồn tại | Xác thực chuỗi theo yêu cầu giao thức |
| Chuẩn hóa mọi chuỗi mà không có hợp đồng | Có thể thay đổi dữ liệu có ý nghĩa byte/chính xác | Chỉ normalize khi nghiệp vụ yêu cầu |
| Dùng index nằm giữa surrogate pair | Một nửa pair bị xử lý như surrogate riêng | Duy trì index ở ranh giới code point |
| Gọi offset vượt phạm vi rồi mong tự clamp | Ném `IndexOutOfBoundsException` | Kiểm tra index và offset trước |

## 22. Bài thực hành

### Bài 1: Đếm code unit và code point

```java
String text = "A😀B";
```

**Câu hỏi:** `length()` và `codePointCount(0, text.length())` trả về bao nhiêu?

**Đáp án:** length là 4 UTF-16 code unit; codePointCount là 3 code point.

### Bài 2: Tìm UTF-16 index của code point thứ ba

```java
String text = "A😀B";
int index = text.offsetByCodePoints(0, 2);
```

**Đáp án:** index bằng 3, là vị trí UTF-16 trước `B`.

### Bài 3: Di chuyển lùi qua emoji

```java
String text = "A😀B";
int index = text.offsetByCodePoints(text.length(), -2);
```

**Đáp án:** index bằng 1, vị trí high surrogate của emoji.

### Bài 4: Cắt hai code point giữa

Với chuỗi `"A😀BC"`, hãy lấy code point ở vị trí 1 và 2 (index bắt đầu từ 0).

**Gợi ý:** Đổi biên 1 và 3 bằng `offsetByCodePoints(0, index)` rồi gọi `substring(start, end)`. Kết quả là `"😀B"`.

### Bài 5: Vì sao code point count khác số ký tự nhìn thấy?

Chuỗi `"e\u0301"` có hai code point nhưng thường hiển thị như một ký tự.

**Đáp án:** `e` và combining acute accent là hai code point trong một grapheme cluster. `codePointCount()` đếm code point, không phân đoạn grapheme.

## 23. Quy tắc áp dụng trong Java hiện đại

1. Nhớ Java String dùng UTF-16 và mọi index của String API là UTF-16 code unit index.
2. Dùng `codePointCount(begin, end)` để đếm code point trong một khoảng UTF-16 index.
3. Dùng `offsetByCodePoints(index, offset)` để di chuyển theo code point và nhận lại UTF-16 index.
4. Chuyển code-point index sang UTF-16 index trước khi gọi `charAt()`, `substring()` hoặc API nhận index char.
5. Giữ biên ở ranh giới code point nếu cần thao tác với ký tự Unicode hoàn chỉnh.
6. Dùng `codePointAt()`, `codePointBefore()`, `Character.charCount()` hoặc `String.codePoints()` để duyệt supplementary character đúng cách.
7. Phân biệt code point với grapheme cluster; không dùng codePointCount làm bộ đếm ký tự hiển thị.
8. Xác thực lone surrogate hoặc Unicode scalar value khi giao thức dữ liệu yêu cầu UTF-16/Unicode hợp lệ.
9. Chỉ chuẩn hóa Unicode khi hợp đồng nghiệp vụ quy định dạng chuẩn tắc.
10. Kiểm tra phạm vi trước khi di chuyển; API ném `IndexOutOfBoundsException` thay vì tự giới hạn offset.

`String.codePointCount()` và `String.offsetByCodePoints()` giải quyết khoảng cách giữa chỉ số UTF-16 mà Java sử dụng và cách ứng dụng cần đếm/di chuyển theo Unicode code point. Khi luôn ghi nhớ đầu vào và kết quả của chúng vẫn là UTF-16 index, đồng thời phân biệt code point với grapheme cluster, ta có thể xử lý chuỗi đa ngôn ngữ chính xác hơn mà không cắt đôi surrogate pair.

## Tài liệu API tham khảo

- [String — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html)
- [Character — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html)
- [Normalizer — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)
- [BreakIterator — Java SE 25 API](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/BreakIterator.html)
