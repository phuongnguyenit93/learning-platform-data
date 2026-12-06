# Kiểm tra phân loại chữ cái, chữ số theo code point

## 1. Vì sao phải phân loại theo code point?

Văn bản Java được lưu bằng UTF-16. Một giá trị `char` chỉ là một code unit 16 bit; nó không phải lúc nào cũng đại diện cho trọn vẹn một ký tự Unicode. Các ký tự trong Basic Multilingual Plane (BMP) thường dùng một `char`, còn ký tự ngoài BMP được biểu diễn bằng một cặp surrogate gồm hai `char`.

Nếu dùng các overload nhận `char` như `Character.isLetter(char)` hoặc `Character.isDigit(char)` để duyệt từng đơn vị UTF-16, chương trình có thể không nhận diện đúng chữ cái hoặc chữ số nằm ngoài BMP.

Java cung cấp overload nhận `int codePoint`:

- `Character.isLetter(int)` kiểm tra code point có thuộc nhóm chữ cái Unicode hay không.
- `Character.isDigit(int)` kiểm tra code point có thuộc nhóm chữ số thập phân Unicode hay không.
- `Character.isLetterOrDigit(int)` kiểm tra code point có phải chữ cái hoặc chữ số thập phân hay không.

Các overload theo code point được đưa vào từ Java 5 và vẫn là cách phù hợp khi xử lý văn bản Unicode trong Java hiện đại.

## 2. Phân biệt char, code unit và code point

Ba khái niệm thường bị nhầm:

| Khái niệm | Ý nghĩa | Kiểu Java thường gặp |
|---|---|---|
| Code unit UTF-16 | Một đơn vị 16 bit trong biểu diễn String | `char` |
| Code point Unicode | Giá trị mã trong khoảng U+0000 đến U+10FFFF | `int` |
| Grapheme cluster | Đơn vị văn bản mà người dùng thường cảm nhận như một ký tự | Không tương ứng cố định với một `char` hoặc code point |

Một code point thuộc BMP có thể chiếm một code unit UTF-16. Một code point ngoài BMP chiếm hai code unit (surrogate pair).

Ví dụ, chữ cái Deseret U+10400 nằm ngoài BMP:

```java
int codePoint = 0x10400;
String text = new String(Character.toChars(codePoint));

System.out.println(text.length());                    // 2 code unit
System.out.println(text.codePointCount(0, text.length())); // 1 code point
System.out.println(Character.isLetter(codePoint));    // true
```

Vì vậy, `String.length()` đếm code unit UTF-16, không phải số code point và cũng không phải số ký tự người dùng nhìn thấy.

## 3. Character.isLetter(int): nhận diện chữ cái Unicode

`Character.isLetter(int codePoint)` trả về `true` khi code point thuộc một trong các general category Unicode:

- `UPPERCASE_LETTER` (Lu)
- `LOWERCASE_LETTER` (Ll)
- `TITLECASE_LETTER` (Lt)
- `MODIFIER_LETTER` (Lm)
- `OTHER_LETTER` (Lo)

Nhóm này bao gồm chữ cái của nhiều hệ chữ như Latin, Greek, Cyrillic, Arabic, Devanagari, Han và nhiều hệ chữ khác.

```java
int latin = 'A';
int vietnamese = 0x1EBF; // ế
int han = 0x4E2D;         // 中

System.out.println(Character.isLetter(latin));      // true
System.out.println(Character.isLetter(vietnamese)); // true
System.out.println(Character.isLetter(han));        // true
```

Phương thức không kiểm tra một ký tự có thuộc bảng chữ cái của một ngôn ngữ cụ thể hay không. Nó phân loại theo thuộc tính Unicode của code point.

## 4. Character.isDigit(int): chữ số thập phân Unicode

`Character.isDigit(int codePoint)` kiểm tra code point có general category `DECIMAL_DIGIT_NUMBER` (Nd) hay không.

Nó nhận diện chữ số thập phân trong nhiều hệ chữ, không chỉ các ký tự ASCII `0` đến `9`.

```java
int asciiFive = '5';
int arabicIndicFive = 0x0665;
int devanagariFive = 0x096B;
int fullwidthFive = 0xFF15;

System.out.println(Character.isDigit(asciiFive));       // true
System.out.println(Character.isDigit(arabicIndicFive)); // true
System.out.println(Character.isDigit(devanagariFive));  // true
System.out.println(Character.isDigit(fullwidthFive));   // true
```

Điều này hữu ích khi ứng dụng xử lý văn bản người dùng có chữ số theo hệ chữ địa phương. Nếu giao thức yêu cầu chữ số ASCII chính xác, cần kiểm tra phạm vi `'0'` đến `'9'` thay vì dùng `isDigit`.

## 5. Character.isLetterOrDigit(int): kết hợp chữ cái và chữ số

`Character.isLetterOrDigit(int codePoint)` tương đương kiểm tra code point là chữ cái hoặc chữ số thập phân:

```java
boolean accepted = Character.isLetter(codePoint)
        || Character.isDigit(codePoint);
```

Có thể dùng để kiểm tra từng code point trong một chuỗi đơn giản:

```java
String value = "Java2026";

boolean allLettersOrDigits = value.codePoints()
        .allMatch(Character::isLetterOrDigit);

System.out.println(allLettersOrDigits); // true
```

Lưu ý: `allMatch` trả về true với stream rỗng. Nếu chuỗi rỗng không hợp lệ, cần kiểm tra `isEmpty()` như ví dụ validator ở phần sau.

Phương thức này không tự chấp nhận dấu gạch dưới, dấu gạch nối, khoảng trắng, dấu chấm hay dấu câu. Nếu quy tắc nghiệp vụ cho phép các ký tự đó, phải thêm điều kiện rõ ràng.

## 6. Vì sao không nên duyệt String bằng char khi phân loại?

Cách duyệt sau chỉ kiểm tra từng code unit:

```java
String text = new String(Character.toChars(0x10400));

for (int i = 0; i < text.length(); i++) {
    char ch = text.charAt(i);
    System.out.println(Character.isLetter(ch));
}
```

Với ký tự ngoài BMP, vòng lặp nhìn thấy high surrogate và low surrogate riêng rẽ. Hai code unit này không phải chữ cái độc lập nên overload nhận `char` không thể phân loại trọn vẹn code point ban đầu.

Dùng `codePointAt` và tăng offset theo `Character.charCount`:

```java
String text = new String(Character.toChars(0x10400));

for (int offset = 0; offset < text.length();) {
    int codePoint = text.codePointAt(offset);

    System.out.println(Character.isLetter(codePoint));

    offset += Character.charCount(codePoint);
}
```

Mỗi lần lặp xử lý một code point. `charCount` trả về 1 cho code point BMP và 2 cho code point ngoài BMP.

## 7. Duyệt bằng String.codePoints()

Từ Java 8, `String.codePoints()` cung cấp `IntStream` chứa các code point của chuỗi. Đây là cách ngắn gọn để lọc, đếm hoặc kiểm tra phân loại.

```java
String text = "A中5";

long letters = text.codePoints()
        .filter(Character::isLetter)
        .count();

long digits = text.codePoints()
        .filter(Character::isDigit)
        .count();

System.out.println(letters); // 2
System.out.println(digits);  // 1
```

Các method reference trỏ đến overload nhận `int` vì `IntStream` phát ra giá trị kiểu int.

Nếu cần tương thích Java 5 đến Java 7, dùng vòng lặp `codePointAt` và `charCount` ở mục trước. Không dùng `String.codePoints()` trong source cần biên dịch bằng JDK trước Java 8.

## 8. Đếm chữ cái, chữ số và ký tự còn lại

Một lượt duyệt code point có thể phân loại toàn bộ chuỗi:

```java
String text = "Java 5 - Tiếng Việt 2026";

int letters = 0;
int digits = 0;
int others = 0;

for (int offset = 0; offset < text.length();) {
    int cp = text.codePointAt(offset);

    if (Character.isLetter(cp)) {
        letters++;
    } else if (Character.isDigit(cp)) {
        digits++;
    } else {
        others++;
    }

    offset += Character.charCount(cp);
}

System.out.println("letters=" + letters);
System.out.println("digits=" + digits);
System.out.println("others=" + others);
```

Các dấu cách, dấu gạch nối và dấu câu được tính vào `others`. Dấu kết hợp (combining mark) cũng không được tính là chữ cái theo `isLetter`, dù nó có thể hiển thị gắn với chữ cái đứng trước.

Nếu muốn thống kê riêng marks hoặc whitespace, hãy kiểm tra `Character.getType(cp)` hoặc các phương thức phân loại tương ứng.

## 9. Character.getType(int): xem general category

`Character.getType(int codePoint)` trả về hằng số đại diện cho general category Unicode của code point.

Một số category quan trọng:

| Hằng số | Mã Unicode | Ý nghĩa |
|---|---|---|
| `UPPERCASE_LETTER` | Lu | Chữ hoa |
| `LOWERCASE_LETTER` | Ll | Chữ thường |
| `TITLECASE_LETTER` | Lt | Chữ titlecase |
| `MODIFIER_LETTER` | Lm | Chữ modifier |
| `OTHER_LETTER` | Lo | Chữ cái khác |
| `DECIMAL_DIGIT_NUMBER` | Nd | Chữ số thập phân |
| `LETTER_NUMBER` | Nl | Số dạng chữ cái, ví dụ numeral |
| `OTHER_NUMBER` | No | Số dạng khác, ví dụ superscript |
| `NON_SPACING_MARK` | Mn | Dấu kết hợp không chiếm spacing riêng |
| `COMBINING_SPACING_MARK` | Mc | Dấu kết hợp có spacing |
| `ENCLOSING_MARK` | Me | Dấu kết hợp bao quanh |

Ví dụ:

```java
int cp = 0x0665;

int type = Character.getType(cp);

System.out.println(type == Character.DECIMAL_DIGIT_NUMBER); // true
System.out.println(Character.isDigit(cp));                  // true
```

Dùng `getType` khi cần quy tắc chi tiết hơn `isLetter` hoặc `isDigit`, chẳng hạn chấp nhận thêm combining marks trong một trường văn bản.

## 10. isDigit không có nghĩa là mọi ký tự mang giá trị số

Unicode có nhiều nhóm ký tự liên quan đến số. `Character.isDigit` chỉ nhận nhóm chữ số thập phân Nd.

Ví dụ:

- Chữ số ASCII `7` thuộc Nd và được `isDigit` nhận diện.
- Chữ số Arabic-Indic thuộc Nd và được nhận diện.
- Roman numeral như Ⅷ có category Letter Number (Nl), không phải Nd.
- Superscript như ² có category Other Number (No), không phải Nd.

```java
int decimalSeven = '7';
int romanEight = 0x2167;
int superscriptTwo = 0x00B2;

System.out.println(Character.isDigit(decimalSeven));   // true
System.out.println(Character.isDigit(romanEight));     // false
System.out.println(Character.isDigit(superscriptTwo)); // false

System.out.println(Character.getType(romanEight)
        == Character.LETTER_NUMBER); // true
System.out.println(Character.getType(superscriptTwo)
        == Character.OTHER_NUMBER);  // true
```

Nếu yêu cầu nghiệp vụ là chữ số thập phân để nhập số, `isDigit` phù hợp hơn việc chấp nhận mọi ký tự có ý nghĩa số học. Nếu cần các dạng numeral khác, hãy định nghĩa quy tắc riêng.

## 11. Chuyển chữ số Unicode thành giá trị số

`Character.isDigit` chỉ trả lời đúng/sai. Khi cần lấy giá trị số, dùng `Character.digit(int codePoint, int radix)`.

Với radix 10, các chữ số thập phân Unicode được ánh xạ về giá trị từ 0 đến 9:

```java
int arabicIndicFive = 0x0665;

int value = Character.digit(arabicIndicFive, 10);

System.out.println(value); // 5
```

Nếu code point không phải chữ số hợp lệ trong radix, method trả về -1.

`Character.digit` cũng hỗ trợ chữ cái Latin cho các radix lớn hơn 10, ví dụ A đến Z cho hệ 16 đến 36. Vì vậy, nếu quy tắc chỉ chấp nhận chữ số thập phân Unicode, dùng radix 10 và kiểm tra kết quả.

## 12. Chấp nhận chữ số Unicode hay chỉ ASCII?

Đây là quyết định nghiệp vụ và giao thức, không phải lựa chọn đúng/sai tuyệt đối.

| Bối cảnh | Cách kiểm tra phù hợp |
|---|---|
| Văn bản người dùng đa ngôn ngữ | `Character.isDigit(int)` |
| Chữ số thập phân Unicode cần đổi sang số | `Character.digit(cp, 10)` |
| Protocol, mã định danh hoặc format chỉ cho phép ASCII | `cp >= '0' && cp <= '9'` |
| Hexadecimal | `Character.digit(cp, 16)` nếu muốn hỗ trợ chữ số và chữ cái hợp lệ |
| Mã máy/format cố định cần canonical form | Kiểm tra đúng tập code point được quy định |

Ví dụ chỉ chấp nhận ASCII:

```java
static boolean isAsciiDigit(int cp) {
    return cp >= '0' && cp <= '9';
}
```

Không thay thế kiểm tra ASCII bằng `Character.isDigit` nếu đặc tả giao thức yêu cầu đúng các byte/ký tự ASCII. Ngược lại, không nên từ chối chữ số Unicode trong giao diện người dùng đa ngôn ngữ nếu nghiệp vụ cho phép chúng.

## 13. isLetter khác isAlphabetic

`Character.isLetter(int)` phân loại theo các general category chữ cái (Lu, Ll, Lt, Lm, Lo).

`Character.isAlphabetic(int)` kiểm tra thuộc tính Unicode `Alphabetic`. Thuộc tính này rộng hơn nhóm general category Letter và có thể bao gồm một số code point mang tính alphabetic nhưng không có category L.

Vì vậy, hai phương thức không hoàn toàn tương đương:

```java
int codePoint = 'A';

boolean letterCategory = Character.isLetter(codePoint);
boolean alphabeticProperty = Character.isAlphabetic(codePoint);
```

Chọn theo ý nghĩa của quy tắc:

- Dùng `isLetter` khi cần đúng nhóm Unicode Letter.
- Dùng `isAlphabetic` khi nghiệp vụ muốn theo thuộc tính Alphabetic rộng hơn.
- Không thay một phương thức bằng phương thức kia mà không kiểm tra tác động tới combining mark và các ký tự đặc biệt.

`isAlphabetic` có từ Java 7. Nếu code phải chạy trên Java 5 hoặc 6, dùng API có sẵn trong phiên bản mục tiêu hoặc nâng baseline JDK.

## 14. Duyệt code point bằng codePointAt và charCount

Đây là mẫu tương thích với Java 5, phù hợp khi cần phân loại code point mà không dùng Stream:

```java
static void inspect(String text) {
    for (int offset = 0; offset < text.length();) {
        int cp = text.codePointAt(offset);

        if (Character.isLetter(cp)) {
            System.out.println("LETTER: U+" + Integer.toHexString(cp));
        } else if (Character.isDigit(cp)) {
            System.out.println("DIGIT: U+" + Integer.toHexString(cp));
        } else {
            System.out.println("OTHER: U+" + Integer.toHexString(cp));
        }

        offset += Character.charCount(cp);
    }
}
```

`offset` là chỉ số code unit UTF-16, không phải chỉ số code point. `codePointAt(offset)` đọc một code point từ vị trí đó; `charCount(cp)` cho biết cần tiến 1 hay 2 code unit.

Không tăng offset cố định 1 khi duyệt theo code point. Làm vậy sẽ khiến supplementary character bị tách thành hai surrogate riêng.

## 15. codePointAt dùng chỉ số UTF-16

`String.codePointAt(int index)` nhận index theo đơn vị char (UTF-16 code unit), không phải thứ tự code point.

Ví dụ:

```java
String text = "A" + new String(Character.toChars(0x10400)) + "B";

int first = text.codePointAt(0);
int supplementary = text.codePointAt(1);
int last = text.codePointAt(3);

System.out.println(first);          // U+0041
System.out.println(supplementary);  // U+10400
System.out.println(last);           // U+0042
```

Code point U+10400 chiếm hai code unit, nên chữ B nằm ở offset 3, không phải offset 2.

Nếu cần chuyển từ chỉ số code point sang offset UTF-16, dùng `String.offsetByCodePoints`. Đừng tự giả định index trong String luôn bằng số ký tự Unicode đứng trước.

## 16. codePoints() và IntStream trong Java hiện đại

Từ Java 8, `String.codePoints()` giúp viết logic phân loại ngắn gọn:

```java
String input = "A中" + new String(Character.toChars(0x10400)) + "42";

input.codePoints()
        .filter(Character::isLetter)
        .forEach(cp -> System.out.printf("U+%04X%n", cp));
```

Kết quả gồm các code point thuộc nhóm Letter, bao gồm supplementary letter nếu có.

Có thể tạo thống kê:

```java
long letterCount = input.codePoints()
        .filter(Character::isLetter)
        .count();

long digitCount = input.codePoints()
        .filter(Character::isDigit)
        .count();
```

Stream không tự chuẩn hóa Unicode và không ghép nhiều code point thành grapheme cluster. Nó chỉ xử lý các code point theo thứ tự trong chuỗi.

## 17. Combining marks không phải lúc nào cũng là chữ cái

Một chữ hiển thị có thể gồm chữ cái nền và một hoặc nhiều dấu kết hợp. Ví dụ tiếng Việt có thể được biểu diễn dưới dạng:

- Dạng dựng sẵn (precomposed): một code point cho chữ có dấu.
- Dạng phân rã (decomposed): chữ cái nền cộng các combining marks.

```java
String precomposed = new String(
        Character.toChars(0x1EBF)); // ế

String decomposed = new String(
        new int[] { 0x0065, 0x0302, 0x0301 }, 0, 3); // e + dấu

System.out.println(precomposed.codePointCount(
        0, precomposed.length())); // 1

System.out.println(decomposed.codePointCount(
        0, decomposed.length()));  // 3
```

Trong dạng phân rã, code point chữ e được `isLetter` nhận diện; các dấu kết hợp thường có category Mark nên `isLetterOrDigit` trả false cho chúng.

Nếu validator chỉ chấp nhận `isLetterOrDigit` cho từng code point, một tên có dấu ở dạng decomposed có thể bị từ chối dù hiển thị tương đương dạng precomposed.

## 18. Nhận diện combining mark bằng getType

Khi quy tắc cho phép dấu kết hợp sau chữ cái nền, kiểm tra thêm ba category Mark:

- `NON_SPACING_MARK` (Mn)
- `COMBINING_SPACING_MARK` (Mc)
- `ENCLOSING_MARK` (Me)

Ví dụ helper:

```java
static boolean isMark(int cp) {
    int type = Character.getType(cp);

    return type == Character.NON_SPACING_MARK
            || type == Character.COMBINING_SPACING_MARK
            || type == Character.ENCLOSING_MARK;
}
```

Đây chỉ là bước phân loại. Quy tắc validator còn phải xác định mark có được phép đứng ở vị trí đó hay không, có cần chữ cái nền trước nó hay không và có cho phép nhiều mark liên tiếp hay không.

Không nên cho phép mọi mark ở mọi vị trí chỉ vì chúng xuất hiện trong văn bản Unicode. Hãy định nghĩa grammar của trường dữ liệu.

## 19. Chuẩn hóa Unicode trước khi so sánh hoặc xác thực

`java.text.Normalizer` cung cấp các dạng chuẩn hóa Unicode. NFC thường được dùng để đưa các chuỗi tương đương canonical về dạng dựng sẵn khi có thể.

`Normalizer` là API chuẩn từ Java 6 và vẫn được dùng trong Java hiện đại.

```java
import java.text.Normalizer;

String precomposed = new String(Character.toChars(0x1EBF));
String decomposed = new String(
        new int[] { 0x0065, 0x0302, 0x0301 }, 0, 3);

String normalized = Normalizer.normalize(
        decomposed,
        Normalizer.Form.NFC);

System.out.println(normalized.equals(precomposed)); // true
```

Chuẩn hóa giúp xử lý các biểu diễn canonical tương đương, nhưng không thay thế việc duyệt code point:

- Sau chuẩn hóa, chuỗi vẫn có thể chứa nhiều code point.
- Không phải mọi chuỗi nhìn giống nhau đều canonical-equivalent.
- Normalization không biến mọi ký hiệu thành chữ cái hoặc chữ số.
- Chính sách lưu trữ, so sánh và hiển thị cần nhất quán giữa các thành phần.

Nếu dữ liệu cần giữ nguyên biểu diễn gốc, không ghi đè chuỗi đầu vào chỉ để kiểm tra. Có thể tạo bản chuẩn hóa riêng cho mục đích so sánh hoặc validation.

## 20. isLetterOrDigit không phải quy tắc kiểm tra identifier Java

Một identifier Java có quy tắc rộng hơn chữ cái và chữ số:

- Ký tự đầu dùng quy tắc `Character.isJavaIdentifierStart`.
- Các ký tự tiếp theo dùng `Character.isJavaIdentifierPart`.
- Một số ký tự như dấu gạch dưới hoặc ký hiệu tiền tệ có thể được chấp nhận theo quy tắc identifier.
- Tên trùng keyword hoặc một số restricted/contextual identifier vẫn có quy tắc riêng.

Ví dụ:

```java
public final class IdentifierShape {
    public static boolean isValid(String value) {
        if (value == null || value.isEmpty()) {
            return false;
        }

        int offset = 0;
        int cp = value.codePointAt(offset);
        if (!Character.isJavaIdentifierStart(cp)) {
            return false;
        }
        offset += Character.charCount(cp);

        while (offset < value.length()) {
            cp = value.codePointAt(offset);
            if (!Character.isJavaIdentifierPart(cp)) {
                return false;
            }
            offset += Character.charCount(cp);
        }

        return true;
    }

    public static void main(String[] args) {
        System.out.println(isValid("user_name")); // true
    }
}
```

Đoạn kiểm tra trên minh họa hình dạng identifier theo code point; nó chưa kiểm tra keyword, restricted identifier hoặc toàn bộ quy tắc ngôn ngữ Java.

Nếu mục tiêu là kiểm tra tên biến Java, dùng các phương thức identifier tương ứng và kiểm tra thêm keyword theo phiên bản ngôn ngữ. Không dùng `isLetterOrDigit` thay thế.

## 21. Xây dựng validator chỉ cho phép chữ cái và chữ số

Một validator cơ bản có thể kiểm tra mọi code point bằng `isLetterOrDigit`:

```java
static boolean isLettersAndDigitsOnly(String text) {
    if (text == null || text.isEmpty()) {
        return false;
    }

    for (int offset = 0; offset < text.length();) {
        int cp = text.codePointAt(offset);

        if (!Character.isLetterOrDigit(cp)) {
            return false;
        }

        offset += Character.charCount(cp);
    }

    return true;
}
```

Validator này:

- Chấp nhận chữ cái Unicode.
- Chấp nhận chữ số thập phân Unicode.
- Từ chối whitespace, dấu câu, symbol và combining mark riêng lẻ.
- Từ chối chuỗi rỗng theo chính sách được chọn trong ví dụ.

Nếu trường dữ liệu cần hỗ trợ tên có dấu ở dạng decomposed, hãy chuẩn hóa NFC trước hoặc mở rộng quy tắc để cho phép marks hợp lệ sau chữ cái nền. Nếu cần dấu gạch nối hoặc khoảng trắng, thêm chúng như điều kiện riêng.

## 22. Validator cho chữ cái nền, chữ số và combining marks

Ví dụ sau minh họa một chính sách cụ thể: code point đầu phải là chữ cái; sau đó cho phép chữ cái, chữ số và combining mark đứng sau chữ cái/chuỗi mark gắn với chữ cái đó.

```java
static boolean isNameLike(String text) {
    if (text == null || text.isEmpty()) {
        return false;
    }

    int offset = 0;
    int first = text.codePointAt(offset);

    if (!Character.isLetter(first)) {
        return false;
    }

    boolean previousBaseIsLetter = true;
    offset += Character.charCount(first);

    while (offset < text.length()) {
        int cp = text.codePointAt(offset);

        if (Character.isLetter(cp)) {
            previousBaseIsLetter = true;
        } else if (Character.isDigit(cp)) {
            previousBaseIsLetter = false;
        } else if (isMark(cp) && previousBaseIsLetter) {
            // Mark gắn với chữ cái nền gần nhất.
        } else {
            return false;
        }

        offset += Character.charCount(cp);
    }

    return true;
}
```

Đây là ví dụ minh họa một grammar đơn giản, không phải bộ quy tắc tên người dùng phổ quát. Tùy sản phẩm, có thể cần cho phép dấu cách, apostrophe, dấu nối, chữ số ở đầu hoặc quy tắc riêng theo ngôn ngữ.

Không nên dùng validator đơn giản này để quyết định danh tính, chống giả mạo tên hoặc bảo vệ tài khoản. Những bài toán đó cần chính sách Unicode/security chuyên biệt.

## 23. Phân loại code point không đồng nghĩa với đếm ký tự hiển thị

Một grapheme cluster có thể gồm nhiều code point. Ví dụ:

- Chữ cái cộng combining mark.
- Emoji có modifier màu da.
- Cờ được tạo từ hai regional indicator.
- Emoji gia đình được tạo từ nhiều emoji nối bằng zero-width joiner.

`isLetter` và `isDigit` phân loại từng code point, không phân loại toàn bộ grapheme cluster.

Nếu giao diện cần giới hạn số ký tự người dùng nhìn thấy, không dùng `String.length()` hoặc số code point như phép đếm hiển thị. Có thể dùng `BreakIterator.getCharacterInstance` để duyệt ranh giới ký tự theo quy tắc của JDK, đồng thời kiểm thử với dữ liệu emoji và ngôn ngữ mục tiêu.

Phân loại code point và phân đoạn grapheme là hai bài toán khác nhau; chọn API theo mục tiêu thực tế.

## 24. Character classification phụ thuộc phiên bản Unicode của JDK

Các phương thức `Character` dựa trên dữ liệu thuộc tính Unicode được tích hợp trong phiên bản Java đang chạy. Khi JDK nâng cấp và hỗ trợ phiên bản Unicode mới hơn, một số code point mới có thể được phân loại khác so với JDK cũ.

Hệ quả:

- Cùng một chuỗi có thể được nhận diện khác nhau trên các runtime có Unicode database khác nhau.
- Không nên giả định mọi máy chạy ứng dụng có cùng kết quả nếu dùng JDK khác phiên bản.
- Với validation ảnh hưởng tới dữ liệu lưu trữ hoặc giao thức, cần quy định baseline runtime và kiểm thử khi nâng JDK.
- Nếu cần phân loại theo một phiên bản Unicode cố định, cần thư viện hoặc dữ liệu Unicode được version hóa riêng; API Character dùng dữ liệu của runtime.

Các phương thức không tự áp dụng locale. Chúng phân loại code point theo dữ liệu Unicode; các phép chuyển đổi chữ hoa/chữ thường có thể có quy tắc locale riêng.

## 25. Những trường hợp cần lưu ý khi duyệt dữ liệu không hợp lệ

String Java có thể chứa surrogate đơn lẻ nếu được tạo từ dữ liệu UTF-16 không hợp lệ. Một cặp surrogate hợp lệ được kết hợp thành supplementary code point khi dùng `codePointAt`; surrogate không ghép cặp được trả về như giá trị code unit riêng.

Các giá trị surrogate không được phân loại là chữ cái hoặc chữ số. Nếu ứng dụng nhận dữ liệu từ nguồn không tin cậy và yêu cầu Unicode scalar value hợp lệ, cần kiểm tra riêng surrogate không ghép cặp thay vì chỉ dựa vào `isLetter` hoặc `isDigit`.

Cũng cần phân biệt:

- `Character.isValidCodePoint` kiểm tra giá trị nằm trong phạm vi code point Unicode.
- Kiểm tra Unicode scalar value còn phải loại trừ khoảng surrogate U+D800 đến U+DFFF.
- Kiểm tra chuỗi UTF-16 well-formed cần xác minh high surrogate luôn có low surrogate theo sau và low surrogate không xuất hiện đơn lẻ.

Ví dụ kiểm tra một giá trị có phải Unicode scalar value:

```java
static boolean isUnicodeScalarValue(int cp) {
    return Character.isValidCodePoint(cp)
            && (cp < 0xD800 || cp > 0xDFFF);
}
```

`Character.isValidCodePoint` một mình vẫn trả true cho các giá trị trong khoảng surrogate; điều kiện thứ hai loại trừ chúng.

Ví dụ kiểm tra một String có cặp surrogate cân bằng:

```java
static boolean isWellFormedUtf16(String text) {
    for (int i = 0; i < text.length();) {
        char ch = text.charAt(i);

        if (Character.isHighSurrogate(ch)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return false;
            }
            i += 2;
        } else if (Character.isLowSurrogate(ch)) {
            return false;
        } else {
            i++;
        }
    }

    return true;
}
```

Hàm này kiểm tra cấu trúc surrogate của UTF-16. Nó không xác thực mọi quy tắc ứng dụng hoặc nội dung chữ cái/chữ số.

Phân loại chữ cái/chữ số không thay thế kiểm tra tính hợp lệ của encoding đầu vào.

## 26. Bài thực hành

**Bối cảnh:** Xây validator cho trường mã người dùng và báo cáo thống kê chữ cái/chữ số trong dữ liệu đa ngôn ngữ. Dữ liệu có thể chứa chữ Latin, tiếng Việt, chữ Hán, chữ số Unicode và supplementary characters.

### Bài A — Phân loại cơ bản

1. Kiểm tra chữ hoa, chữ thường và chữ cái thuộc hệ chữ khác bằng `Character.isLetter(int)`.
2. Kiểm tra chữ số ASCII, Arabic-Indic và fullwidth bằng `Character.isDigit(int)`.
3. So sánh với `Character.isLetterOrDigit(int)`.
4. Dùng `Character.getType(int)` để xem general category.
5. Giải thích vì sao Roman numeral không phải decimal digit.

### Bài B — Supplementary code point

1. Tạo String từ `Character.toChars(0x10400)`.
2. So sánh `length()` và `codePointCount()`.
3. Gọi overload nhận char và overload nhận int.
4. Duyệt bằng `codePointAt` và `charCount`.
5. Duyệt lại bằng `String.codePoints()` nếu dùng Java 8 trở lên.

### Bài C — Chữ số và giao thức

1. Viết hàm nhận mọi chữ số thập phân Unicode.
2. Chuyển chữ số sang giá trị bằng `Character.digit(cp, 10)`.
3. Viết hàm chỉ chấp nhận ASCII 0–9.
4. Thử Arabic-Indic và fullwidth digits.
5. Nêu rõ quy tắc nào phù hợp với giao diện và quy tắc nào phù hợp với protocol ASCII.

### Bài D — Combining marks và normalization

1. Tạo chuỗi tiếng Việt dạng precomposed và decomposed.
2. So sánh số code point.
3. Phân loại từng code point bằng isLetter và getType.
4. Chuẩn hóa NFC bằng `Normalizer`.
5. Thiết kế validator cho phép combining marks sau chữ cái nền.

### Bài E — Ranh giới grapheme và identifier

1. So sánh isLetterOrDigit với isJavaIdentifierStart/Part.
2. Kiểm tra tên có dấu gạch dưới.
3. Thử một chuỗi emoji nhiều code point.
4. Dùng BreakIterator để khảo sát ranh giới ký tự hiển thị.
5. Giải thích vì sao code point count không phải số ký tự người dùng nhìn thấy.

**Tiêu chí hoàn thành:** phân loại được code point bằng Character API, duyệt supplementary characters đúng cách, phân biệt Unicode decimal digit với ASCII digit, hiểu combining marks/normalization và không nhầm code point với grapheme cluster.

## 27. Ghi nhớ trọng tâm

- Dùng overload nhận int để phân loại theo code point: `Character.isLetter(int)`, `isDigit(int)` và `isLetterOrDigit(int)`.
- `isLetter` nhận diện các general category Letter: Lu, Ll, Lt, Lm và Lo.
- `isDigit` chỉ nhận diện decimal digit category Nd, không phải mọi ký tự có ý nghĩa số.
- Chữ số Unicode có thể nằm ngoài ASCII; dùng `Character.digit(cp, 10)` khi cần chuyển thành giá trị số.
- Nếu protocol chỉ chấp nhận ASCII, kiểm tra trực tiếp code point trong khoảng `'0'` đến `'9'`.
- `String.length()` đếm UTF-16 code unit; `codePointCount()` đếm code point.
- Duyệt code point bằng `codePointAt(offset)` và tăng offset bằng `Character.charCount(cp)`.
- `String.codePoints()` cung cấp IntStream từ Java 8; dùng vòng lặp code point cho baseline Java 5–7.
- Combining marks không thuộc nhóm Letter/Digit dù chúng có thể hiển thị gắn với chữ cái.
- Normalization NFC xử lý canonical representation; nó không thay thế phân loại code point.
- `isLetterOrDigit` không phải quy tắc identifier Java; dùng isJavaIdentifierStart/Part khi cần kiểm tra identifier.
- Code point không đồng nghĩa grapheme cluster hoặc ký tự hiển thị.
- Kết quả phân loại phụ thuộc Unicode database của JDK; kiểm thử lại khi nâng runtime.

### Tài liệu tham khảo chuẩn

- [Java SE API — Character](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Character.html)
- [Java SE API — String.codePointAt](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#codePointAt(int))
- [Java SE API — String.codePoints](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#codePoints())
- [Java SE API — String.codePointCount](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#codePointCount(int,int))
- [Java SE API — Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html)
- [Java SE API — BreakIterator](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/BreakIterator.html)
