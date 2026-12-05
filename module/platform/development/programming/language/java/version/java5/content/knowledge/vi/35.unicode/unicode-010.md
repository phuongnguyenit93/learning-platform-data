# Các phương thức Character nhận đối số int

## 1. Vì sao Character có phương thức nhận int?

Trong Java, kiểu char lưu một UTF-16 code unit 16 bit. Một code point Unicode thuộc BMP thường chiếm một code unit, nhưng code point supplementary cần một cặp surrogate gồm hai code unit. Vì vậy, nếu một API chỉ nhận char, nó không thể nhận trọn vẹn một code point supplementary trong một lần gọi.

Từ Java 5, lớp Character cung cấp nhiều overload nhận int codePoint. Các phương thức này cho phép phân loại, kiểm tra hoặc chuyển đổi một code point mà không phải tách surrogate pair thủ công. Đây là các API chuẩn vẫn được dùng trong Java hiện đại.

Ví dụ, với chuỗi chứa chữ A, một emoji và chữ B:

```java
String text = "A\uD83D\uDE00B";

char firstUnit = text.charAt(1);
int emojiCodePoint = text.codePointAt(1);

System.out.println(firstUnit); // Chỉ là high surrogate
System.out.printf("U+%X%n", emojiCodePoint); // U+1F600
System.out.println(Character.isLetter(emojiCodePoint));
```

charAt(1) trả về một nửa của surrogate pair. codePointAt(1) trả về giá trị code point hoàn chỉnh dưới dạng int; có thể truyền trực tiếp giá trị đó vào Character.isLetter(int) hoặc các overload tương tự.

Sau bài học, bạn có thể:

- Nhận diện nhóm phương thức Character nhận code point kiểu int.
- Phân loại chữ, chữ số, khoảng trắng và các thuộc tính Unicode.
- Chuyển đổi chữ thường, chữ hoa và title case ở mức một code point.
- Phân biệt numeric value với chữ số theo một radix.
- Duyệt chuỗi theo code point và gọi đúng overload.
- Biết giới hạn của simple case mapping và khác biệt giữa code point với ký tự hiển thị.

## 2. int codePoint khác char code unit

Không nên nhầm kiểu tham số int của các phương thức Character với một số nguyên nghiệp vụ tùy ý. Trong các overload như isLetter(int), isDigit(int), toUpperCase(int) hoặc getType(int), đối số int được hiểu là một giá trị code point Unicode.

| Kiểu/giá trị | Ý nghĩa |
| --- | --- |
| char | Một UTF-16 code unit 16 bit |
| int codePoint | Giá trị code point trong không gian mã Unicode |
| byte[] | Dãy byte sau khi encode theo charset như UTF-8 |

Các giá trị code point nằm trong khoảng U+0000 đến U+10FFFF. Tuy nhiên, dải U+D800 đến U+DFFF được dành riêng cho surrogate và không phải Unicode scalar value. Character.isValidCodePoint(int) kiểm tra miền số code point theo quy ước Java; nếu ứng dụng yêu cầu scalar value, vẫn phải loại trừ vùng surrogate.

Các overload nhận int cho phép xử lý supplementary code point. Các overload nhận char vẫn hữu ích khi đang xử lý một code unit riêng, nhưng không thể đại diện toàn bộ một supplementary code point.

## 3. Các nhóm phương thức Character nhận code point

Các phương thức thường dùng có thể nhóm theo mục đích:

| Nhóm | Phương thức nhận int codePoint | Mục đích |
| --- | --- | --- |
| Kiểm tra miền và định nghĩa | isValidCodePoint, isDefined | Kiểm tra giá trị có thuộc miền code point và có được định nghĩa trong dữ liệu Unicode của JDK |
| Phân loại chữ | isLetter, isLetterOrDigit, isLowerCase, isUpperCase, isTitleCase | Nhận biết thuộc tính chữ |
| Phân loại số | isDigit, getNumericValue, digit | Nhận biết chữ số và lấy giá trị số |
| Khoảng trắng/điều khiển | isWhitespace, isSpaceChar, isISOControl | Nhận biết các loại khoảng trắng và ký tự điều khiển |
| Định danh | isJavaIdentifierStart, isJavaIdentifierPart, isUnicodeIdentifierStart, isUnicodeIdentifierPart, isIdentifierIgnorable | Kiểm tra khả năng dùng trong định danh |
| Chuyển đổi chữ | toLowerCase, toUpperCase, toTitleCase | Ánh xạ một code point sang code point khác |
| Thuộc tính Unicode | getType, getDirectionality, isMirrored | Lấy category, hướng chữ và thuộc tính đối xứng |

Tên phương thức trong bảng là dạng static nhận int. Một số phương thức có cả overload nhận char; khi làm việc với chuỗi Unicode tổng quát, hãy lấy code point trước rồi gọi overload int.

## 4. Phân loại chữ và chữ số

### 4.1. isLetter(int) và isLetterOrDigit(int)

Character.isLetter(int) trả về true khi code point thuộc một trong các nhóm chữ cái Unicode. isLetterOrDigit(int) mở rộng kiểm tra để bao gồm chữ cái hoặc chữ số.

```java
int latinA = 0x0041;
int vietnameseLetter = 0x1EA1; // ạ
int supplementaryLetter = 0x10400; // Deseret capital letter
int digit = 0x0037;
int punctuation = 0x0021;

System.out.println(Character.isLetter(latinA)); // true
System.out.println(Character.isLetter(vietnameseLetter)); // true
System.out.println(Character.isLetter(supplementaryLetter)); // true
System.out.println(Character.isLetterOrDigit(digit)); // true
System.out.println(Character.isLetterOrDigit(punctuation)); // false
```

supplementaryLetter nằm ngoài BMP. Character.isLetter(char) không thể nhận cả cặp surrogate trong một đối số; Character.isLetter(int) có thể phân loại code point đó trực tiếp.

### 4.2. isDigit(int) không chỉ dành cho '0' đến '9'

Character.isDigit(int) kiểm tra code point thuộc nhóm chữ số thập phân Unicode (general category Nd). Vì thế, ngoài các chữ số ASCII, nhiều hệ chữ có chữ số thập phân riêng cũng có thể được nhận diện.

```java
int asciiSeven = 0x0037;
int arabicIndicSeven = 0x0667;
int devanagariSeven = 0x096D;

System.out.println(Character.isDigit(asciiSeven)); // true
System.out.println(Character.isDigit(arabicIndicSeven)); // true
System.out.println(Character.isDigit(devanagariSeven)); // true
```

Không nên thay Character.isDigit(int) bằng điều kiện codePoint >= '0' && codePoint <= '9' nếu ứng dụng cần chấp nhận chữ số Unicode. Ngược lại, nếu một giao thức chỉ cho phép chữ số ASCII, cần kiểm tra chính xác phạm vi ASCII theo đặc tả giao thức.

### 4.3. isLowerCase(int), isUpperCase(int) và isTitleCase(int)

Các phương thức này kiểm tra thuộc tính kiểu chữ của code point theo dữ liệu Unicode mà JDK sử dụng:

```java
int lowerA = 0x0061;
int upperA = 0x0041;

System.out.println(Character.isLowerCase(lowerA)); // true
System.out.println(Character.isUpperCase(upperA)); // true
System.out.println(Character.isTitleCase(0x01C5)); // true
```

Không nên tự suy luận chữ hoa/thường chỉ bằng so sánh với các khoảng ASCII. Unicode có nhiều hệ chữ và một số ký tự có phân loại title case riêng.

## 5. Chuyển đổi chữ ở mức code point

### 5.1. toLowerCase(int), toUpperCase(int), toTitleCase(int)

Các phương thức này nhận code point và trả về một code point kiểu int sau phép ánh xạ đơn:

```java
int lower = Character.toLowerCase(0x0041); // A -> a
int upper = Character.toUpperCase(0x0062); // b -> B
int title = Character.toTitleCase(0x01C6);

System.out.printf("lower=U+%04X%n", lower);
System.out.printf("upper=U+%04X%n", upper);
System.out.printf("title=U+%04X%n", title);
```

Các phép ánh xạ Character này không nhận Locale. Chúng thực hiện simple case mapping cho một code point, vì vậy một code point đầu vào chỉ trả về một code point đầu ra.

### 5.2. Khi cần ánh xạ theo locale hoặc nhiều ký tự

Một số phép chuyển đổi chữ phụ thuộc ngôn ngữ hoặc có thể tạo ra nhiều code point. Khi cần chuyển đổi cả chuỗi theo quy tắc locale, dùng String.toUpperCase(Locale) hoặc String.toLowerCase(Locale):

```java
import java.util.Locale;

String text = "istanbul";
String turkishUpper = text.toUpperCase(new Locale("tr"));
String defaultUpper = text.toUpperCase(Locale.US);

System.out.println(turkishUpper);
System.out.println(defaultUpper);
```

Trong ví dụ, chữ i có quy tắc viết hoa khác trong tiếng Thổ Nhĩ Kỳ. Character.toUpperCase(int) không có tham số locale nên không thể thể hiện quy tắc này.

Với các phép ánh xạ một-nhiều, chẳng hạn một ký tự có thể được viết thành nhiều code point khi chuyển sang dạng chữ hoa, dùng API xử lý chuỗi thay vì kỳ vọng Character.toUpperCase(int) trả về một chuỗi. Quy tắc casing còn có thể phụ thuộc ngữ cảnh trong chuỗi, do đó xử lý ở mức String phù hợp hơn.

## 6. Chữ số và giá trị số

Ba phương thức thường bị nhầm lẫn là isDigit(int), digit(int, radix) và getNumericValue(int).

| Phương thức | Câu hỏi được trả lời |
| --- | --- |
| isDigit(codePoint) | Code point có thuộc nhóm decimal digit Unicode không? |
| digit(codePoint, radix) | Code point biểu diễn chữ số nào trong hệ cơ số đã cho? |
| getNumericValue(codePoint) | Code point có giá trị số Unicode nào? |

### 6.1. digit(int, int)

Character.digit(int codePoint, int radix) chuyển code point thành giá trị chữ số trong hệ cơ số được yêu cầu. Nếu code point không phải chữ số hợp lệ trong radix đó, phương thức trả -1.

```java
int asciiA = 0x0041;
int arabicIndicFive = 0x0665;

System.out.println(Character.digit(asciiA, 16)); // 10
System.out.println(Character.digit(arabicIndicFive, 10)); // 5
System.out.println(Character.digit(0x0039, 8)); // -1
```

Radix phải nằm trong miền mà Character.MIN_RADIX và Character.MAX_RADIX cho phép (2 đến 36). Phương thức có thể nhận chữ cái Latin làm chữ số cho radix lớn hơn 10, ví dụ A/a tương ứng 10.

### 6.2. getNumericValue(int)

Character.getNumericValue(int) lấy giá trị số được gán cho code point trong dữ liệu Unicode. Nó có thể nhận biết nhiều ký hiệu số hơn nhóm decimal digit, chẳng hạn một số chữ số dạng chữ cái hoặc ký hiệu số đặc biệt.

Giá trị trả về có quy ước:

- -1 nếu code point không có giá trị số.
- -2 nếu code point có giá trị số nhưng không thể biểu diễn bằng một số nguyên không âm.
- Giá trị không âm nếu có thể trả về dưới dạng số nguyên.

```java
System.out.println(Character.getNumericValue('7')); // 7
System.out.println(Character.getNumericValue('A')); // 10
System.out.println(Character.getNumericValue(0x216B)); // 12 (Roman numeral XII)
System.out.println(Character.getNumericValue('!')); // -1
```

Không dùng getNumericValue() thay cho kiểm tra cú pháp số của một giao thức. Một ký hiệu có numeric value theo Unicode chưa chắc được phép xuất hiện trong trường số của giao thức hoặc định dạng nghiệp vụ.

### 6.3. forDigit(int, int) không nhận code point

Character.forDigit(int digit, int radix) có hai tham số kiểu int, nhưng tham số đầu là giá trị chữ số, không phải code point đầu vào. Phương thức trả về một char biểu diễn chữ số trong radix:

```java
System.out.println(Character.forDigit(10, 16)); // a
System.out.println(Character.forDigit(15, 16)); // f
System.out.println(Character.forDigit(2, 2));   // ký tự null
```

Với radix ngoài 2..36 hoặc digit không nằm trong miền hợp lệ của radix, kết quả là '\u0000'. Phân biệt phương thức này với digit(int codePoint, int radix): một phương thức biến code point thành giá trị số, phương thức kia biến giá trị số thành một ký tự biểu diễn.

## 7. Khoảng trắng và ký tự điều khiển

### 7.1. isWhitespace(int) và isSpaceChar(int)

Hai phương thức có ý nghĩa khác nhau:

- Character.isWhitespace(int) kiểm tra code point có được xem là whitespace theo quy tắc Java hay không.
- Character.isSpaceChar(int) kiểm tra code point có thuộc nhóm Unicode separator như space separator, line separator hoặc paragraph separator hay không.

Không phải mọi ký tự có hình thức khoảng trắng đều được cả hai phương thức nhận diện giống nhau. Ví dụ, non-breaking space U+00A0 thuộc nhóm space separator nhưng không được isWhitespace(int) xem là whitespace:

```java
int ordinarySpace = 0x0020;
int noBreakSpace = 0x00A0;

System.out.println(Character.isWhitespace(ordinarySpace)); // true
System.out.println(Character.isSpaceChar(ordinarySpace));  // true

System.out.println(Character.isWhitespace(noBreakSpace)); // false
System.out.println(Character.isSpaceChar(noBreakSpace));  // true
```

Khi xử lý văn bản, cần chọn predicate đúng theo mục tiêu. Nếu muốn nhận diện separator theo Unicode, isSpaceChar() có thể phù hợp hơn; nếu muốn dùng quy tắc whitespace của Java, dùng isWhitespace().

### 7.2. isISOControl(int)

Character.isISOControl(int) nhận biết các ký tự điều khiển ISO/ASCII trong hai vùng U+0000..U+001F và U+007F..U+009F:

```java
System.out.println(Character.isISOControl(0x000A)); // line feed
System.out.println(Character.isISOControl(0x0009)); // tab
System.out.println(Character.isISOControl(0x0041)); // false
```

Phương thức này hữu ích khi lọc hoặc kiểm tra văn bản có chứa control character. Tuy nhiên, không nên xóa toàn bộ ký tự điều khiển mà không xét định dạng: newline và tab có thể là thành phần hợp lệ của văn bản.

## 8. Kiểm tra định danh Java và định danh Unicode

Các phương thức định danh nhận code point cho phép kiểm tra một code point có thể xuất hiện ở vị trí bắt đầu hoặc bên trong identifier:

- isJavaIdentifierStart(int).
- isJavaIdentifierPart(int).
- isUnicodeIdentifierStart(int).
- isUnicodeIdentifierPart(int).
- isIdentifierIgnorable(int).

Java identifier có quy tắc riêng của ngôn ngữ Java. Unicode identifier dựa trên thuộc tính định danh Unicode. Hai nhóm có liên quan nhưng không đồng nhất.

Ví dụ kiểm tra code point:

```java
int latinLetter = 0x0041;
int combiningMark = 0x0301;
int dollar = 0x0024;

System.out.println(Character.isJavaIdentifierStart(latinLetter)); // true
System.out.println(Character.isJavaIdentifierPart(combiningMark));
System.out.println(Character.isJavaIdentifierStart(dollar)); // true
```

Không nên tự viết bộ kiểm tra identifier bằng ASCII như [A-Za-z_] nếu đang xây dựng công cụ xử lý mã nguồn hoặc tên định danh Unicode. Đồng thời, nếu muốn xác thực identifier đúng theo một phiên bản Java cụ thể, hãy dùng quy tắc của Java Language Specification tương ứng; dữ liệu Unicode trong JDK có thể thay đổi giữa các phiên bản.

## 9. Lấy category và thuộc tính Unicode

### 9.1. getType(int)

Character.getType(int) trả về general category của code point dưới dạng một hằng số int, ví dụ UPPERCASE_LETTER, LOWERCASE_LETTER, DECIMAL_DIGIT_NUMBER, SPACE_SEPARATOR hoặc OTHER_PUNCTUATION.

```java
int codePoint = 0x1EA1; // ạ
int type = Character.getType(codePoint);

if (type == Character.LOWERCASE_LETTER) {
    System.out.println("Lowercase letter");
}
```

General category hữu ích khi cần phân loại văn bản ở mức chi tiết hơn các predicate như isLetter() hoặc isDigit(). Các hằng số category là giá trị phân loại, không phải code point.

### 9.2. getDirectionality(int) và isMirrored(int)

Character.getDirectionality(int) trả về thuộc tính hướng chữ (bidirectional directionality) của code point, ví dụ trái-sang-phải, phải-sang-trái hoặc Arabic number. Character.isMirrored(int) cho biết ký tự có thuộc nhóm mirrored trong văn bản hai chiều hay không.

```java
int latinA = 0x0041;
int leftParenthesis = 0x0028;

System.out.println(Character.getDirectionality(latinA));
System.out.println(Character.isMirrored(leftParenthesis));
```

Các API này cung cấp thuộc tính Unicode để công cụ xử lý văn bản hoặc hiển thị có thể đưa ra quyết định phù hợp. Chúng không tự triển khai thuật toán bố trí văn bản hai chiều (Bidirectional Algorithm), shaping hay rendering. Giao diện người dùng nên dùng engine văn bản có hỗ trợ Unicode bidi.

## 10. Gọi overload int đúng cách khi duyệt String

Để phân loại toàn bộ chuỗi, trước tiên lấy code point bằng String.codePointAt(index), sau đó gọi phương thức Character nhận int. Cuối cùng tăng chỉ số bằng Character.charCount(codePoint):

```java
String text = "A\uD83D\uDE00\u0665";

for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    if (Character.isLetter(codePoint)) {
        System.out.println("letter");
    } else if (Character.isDigit(codePoint)) {
        System.out.println("digit");
    } else {
        System.out.printf("other U+%X%n", codePoint);
    }

    index += Character.charCount(codePoint);
}
```

Vòng lặp này xử lý emoji supplementary trong một lần duyệt thay vì gọi predicate hai lần trên hai surrogate. Nếu chuỗi chứa surrogate không ghép cặp, codePointAt() trả giá trị surrogate đơn lẻ và charCount() trả 1; ứng dụng cần xác thực chuỗi riêng nếu yêu cầu Unicode scalar value hợp lệ.

Từ Java 8, có thể dùng String.codePoints() và IntStream để xử lý theo code point. Phần cốt lõi codePointAt() cùng Character.charCount() có từ Java 5 và phù hợp với mã nguồn tương thích Java 5.

## 11. Phạm vi Unicode phụ thuộc phiên bản JDK

Các predicate và thuộc tính của Character dựa trên dữ liệu Unicode được tích hợp trong phiên bản JDK đang chạy. Khi Unicode bổ sung ký tự hoặc thay đổi thuộc tính của ký tự, một JDK mới có thể phân loại một số code point khác với JDK cũ.

Điều này có ý nghĩa với:

- Kiểm tra identifier Unicode.
- Xác thực chữ và chữ số trong dữ liệu quốc tế.
- Chuẩn hóa và phân loại văn bản.
- Kiểm thử kết quả giữa các môi trường chạy JDK khác phiên bản.

Nếu yêu cầu nghiệp vụ phụ thuộc một phiên bản Unicode cụ thể, cần quy định rõ phiên bản dữ liệu Unicode và kiểm thử trên runtime mục tiêu. Không giả định mọi JDK đều có cùng bộ thuộc tính Unicode.

## 12. Giới hạn của Character API

- Character phân loại một code point; nó không nhận biết toàn bộ grapheme cluster.
- toUpperCase(int) và toLowerCase(int) là simple mapping cho một code point, không thay thế phép casing trên cả chuỗi.
- Predicate như isLetter(int) không xác thực rằng toàn bộ chuỗi là một tên hợp lệ theo nghiệp vụ.
- isWhitespace(int) và isSpaceChar(int) có định nghĩa khác nhau.
- getNumericValue(int) nhận biết giá trị số Unicode rộng hơn chữ số thập phân, không phải parser số.
- getDirectionality(int) và isMirrored(int) không thay thế engine hiển thị văn bản hai chiều.
- Chỉ số String vẫn tính bằng UTF-16 code unit; lấy code point cần dùng API code point.

## 13. Những lỗi thường gặp

| Lỗi | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Gọi isLetter(charAt(i)) trên mọi chuỗi | Một supplementary code point bị tách thành hai surrogate | Dùng codePointAt() rồi gọi isLetter(int) |
| Nghĩ mọi overload int đều nhận code point | forDigit(int, int) nhận giá trị digit và radix | Đọc ý nghĩa từng tham số và kiểu trả về |
| Chỉ nhận chữ số ASCII bằng isDigit(int) | isDigit hỗ trợ decimal digit Unicode | Dùng kiểm tra ASCII tường minh nếu giao thức yêu cầu ASCII |
| Dùng getNumericValue() để xác thực cú pháp số | Numeric value Unicode rộng hơn grammar số nghiệp vụ | Viết parser theo định dạng được quy định |
| Dùng toUpperCase(int) cho casing theo ngôn ngữ | Character không nhận Locale và chỉ ánh xạ một code point | Dùng String.toUpperCase(Locale) |
| Coi isWhitespace() và isSpaceChar() giống nhau | Hai predicate có tập ký tự khác nhau | Chọn predicate theo ý nghĩa cần kiểm tra |
| Tự kiểm tra identifier bằng ASCII | Identifier Java/Unicode có phạm vi rộng hơn | Dùng predicate identifier thích hợp |
| Giả định category Unicode không đổi giữa các JDK | Bộ dữ liệu Unicode phụ thuộc runtime | Cố định JDK hoặc quy định phiên bản Unicode khi cần |
| Nghĩ getDirectionality() tự bố trí văn bản | Phương thức chỉ trả thuộc tính bidi | Dùng engine hiển thị hỗ trợ Unicode bidi |

## 14. Bài tập tự kiểm tra

1. Vì sao Character.isLetter(int) có thể phân loại supplementary code point trong khi isLetter(char) không thể nhận cả cặp surrogate?
2. Duyệt chuỗi A + surrogate pair U+1F600 + B và in từng code point dưới dạng U+XXXX.
3. So sánh isDigit(int) với kiểm tra phạm vi ký tự ASCII '0' đến '9'.
4. Dùng Character.digit() chuyển chữ A trong radix 16 và một chữ số Arabic-Indic trong radix 10.
5. Giải thích ý nghĩa các kết quả -1 và -2 của getNumericValue(int).
6. Vì sao forDigit(10, 16) trả về char a chứ không nhận code point đầu vào?
7. So sánh isWhitespace(0x00A0) với isSpaceChar(0x00A0).
8. Dùng isJavaIdentifierStart() và isJavaIdentifierPart() để kiểm tra các code point của một tên biến mẫu.
9. Dùng getType(int) để phân biệt chữ thường với chữ số thập phân.
10. Khi nào nên dùng String.toUpperCase(Locale) thay cho Character.toUpperCase(int)?
11. Vì sao kết quả phân loại Unicode có thể khác giữa hai phiên bản JDK?
12. Nêu giới hạn của Character khi xử lý grapheme cluster và hiển thị văn bản bidi.

## 15. Nguyên tắc áp dụng trong Java hiện đại

- Với chuỗi tổng quát, lấy code point bằng String.codePointAt() rồi gọi overload Character nhận int.
- Tăng offset bằng Character.charCount() để không tách surrogate pair.
- Dùng predicate đúng mục đích: isLetter, isDigit, isWhitespace, isSpaceChar hoặc predicate identifier.
- Phân biệt digit(codePoint, radix) với getNumericValue(codePoint) và forDigit(digit, radix).
- Dùng Character.toUpperCase(int)/toLowerCase(int) cho simple mapping một code point; dùng String cùng Locale cho casing toàn chuỗi.
- Dùng getType() và các thuộc tính bidi khi cần phân loại chi tiết, nhưng không thay thế parser hoặc engine rendering.
- Xem dữ liệu Unicode của JDK là một phần của môi trường chạy; kiểm thử nếu kết quả phân loại phải ổn định giữa phiên bản.
- Xác thực surrogate đơn lẻ và Unicode scalar value nếu dữ liệu cần tuân thủ yêu cầu trao đổi nghiêm ngặt.
- Dùng API Character hiện hành; không dựa vào các giả định ASCII khi yêu cầu là xử lý Unicode.

## Tài liệu tham khảo

- [Java SE 25 API – Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html) — overload nhận code point int, predicate Unicode, numeric value, case mapping và general category.
- [Java SE 25 API – String](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html) — codePointAt(), codePointCount(), offsetByCodePoints() và codePoints().
- [Java SE 25 API – Locale](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html) — lựa chọn locale cho chuyển đổi chữ trên toàn chuỗi.
- [Unicode Standard – Unicode Character Database](https://www.unicode.org/reports/tr44/) — thuộc tính và general category được dùng để phân loại code point.
