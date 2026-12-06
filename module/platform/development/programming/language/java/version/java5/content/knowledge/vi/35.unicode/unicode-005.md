# Character.isValidCodePoint, isSupplementaryCodePoint và charCount

## 1. Ba phép kiểm tra và tính toán ở mức Unicode code point

Java xử lý văn bản bằng UTF-16. Một giá trị `char` là một code unit 16 bit; nó không luôn tương ứng với một ký tự Unicode hoàn chỉnh. Các code point ngoài Basic Multilingual Plane (BMP) cần hai `char` tạo thành surrogate pair.

Lớp `Character` cung cấp ba phương thức nền tảng:

- `Character.isValidCodePoint(int)`: kiểm tra giá trị số có nằm trong miền code point của Unicode hay không.
- `Character.isSupplementaryCodePoint(int)`: kiểm tra code point có thuộc vùng supplementary hay không.
- `Character.charCount(int)`: trả về số UTF-16 code unit cần để biểu diễn code point theo quy tắc Java.

Các API này có từ Java 5 và vẫn áp dụng trong Java hiện đại. Chúng giúp viết vòng duyệt Unicode đúng cách, tính offset và xây dựng chuỗi mà không giả định một code point luôn chiếm một `char`.

## 2. Code unit, code point và Unicode scalar value

Cần phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa |
| --- | --- |
| UTF-16 code unit | Một giá trị `char` 16 bit trong String |
| Unicode code point | Một giá trị mã trong miền U+0000 đến U+10FFFF |
| Unicode scalar value | Code point không thuộc vùng surrogate U+D800 đến U+DFFF |

Một code point trong BMP thường dùng một code unit. Một code point supplementary dùng hai code unit theo thứ tự high surrogate rồi low surrogate.

Surrogate code point nằm trong miền số code point, nhưng không phải Unicode scalar value. Phân biệt này quan trọng vì `isValidCodePoint` kiểm tra miền số, không kiểm tra một giá trị có phải scalar value phù hợp để trao đổi văn bản Unicode well-formed hay không.

## 3. Miền giá trị code point

Unicode dành miền code point từ U+0000 đến U+10FFFF, bao gồm cả hai đầu:

- Giá trị nhỏ nhất: `0x000000`.
- Giá trị lớn nhất: `0x10FFFF`.
- BMP: U+0000 đến U+FFFF.
- Supplementary planes: U+10000 đến U+10FFFF.
- Surrogate range: U+D800 đến U+DFFF, nằm bên trong BMP.

Ví dụ:

~~~java
int first = 0x0000;
int last = 0x10FFFF;
int negative = -1;
int tooLarge = 0x110000;

System.out.println(Character.isValidCodePoint(first));    // true
System.out.println(Character.isValidCodePoint(last));     // true
System.out.println(Character.isValidCodePoint(negative)); // false
System.out.println(Character.isValidCodePoint(tooLarge)); // false
~~~

Đây là kiểm tra miền số. Nó không khẳng định code point đã được gán cho một ký tự trong phiên bản Unicode cụ thể, có thể in được, được phép trong một giao thức hay phù hợp với quy tắc nghiệp vụ.

## 4. Character.isValidCodePoint(int)

Phương thức:

~~~java
boolean valid = Character.isValidCodePoint(codePoint);
~~~

trả về true khi giá trị nằm trong khoảng từ `Character.MIN_CODE_POINT` đến `Character.MAX_CODE_POINT`, tức U+0000 đến U+10FFFF.

Nó hữu ích khi nhận một số nguyên từ API, file, giao thức hoặc phép tính và cần xác nhận giá trị nằm trong miền code point trước khi chuyển thành UTF-16.

Ví dụ:

~~~java
int codePoint = 0x1F600;

if (Character.isValidCodePoint(codePoint)) {
    String text = new String(Character.toChars(codePoint));
}
~~~

Không dùng kiểm tra này như một bộ xác thực toàn bộ văn bản. Nó chỉ kiểm tra một số nguyên đơn lẻ; không kiểm tra thứ tự surrogate trong một String có sẵn, normalization, ký tự điều khiển hay chính sách ký tự được phép của ứng dụng.

## 5. Lưu ý quan trọng: surrogate code point vẫn qua isValidCodePoint

Vì phương thức kiểm tra miền U+0000..U+10FFFF, các giá trị trong surrogate range cũng trả về true:

~~~java
int highSurrogateValue = 0xD800;
int lowSurrogateValue = 0xDFFF;

System.out.println(Character.isValidCodePoint(highSurrogateValue)); // true
System.out.println(Character.isValidCodePoint(lowSurrogateValue));  // true
~~~

Điều này không có nghĩa U+D800 hoặc U+DFFF là Unicode scalar value. Chúng là code point dành riêng cho cơ chế mã hóa UTF-16 và không được mã hóa như ký tự độc lập trong văn bản Unicode well-formed.

Nếu ứng dụng cần scalar value, phải kiểm tra thêm để loại trừ vùng U+D800..U+DFFF. Không được diễn giải tên `isValidCodePoint` thành “giá trị này chắc chắn là ký tự văn bản hợp lệ để hiển thị”.

## 6. Tự kiểm tra Unicode scalar value

Java không cung cấp một phương thức `Character.isValidScalarValue` tương ứng. Có thể xây dựng phép kiểm tra dựa trên miền code point và surrogate range:

~~~java
static boolean isUnicodeScalarValue(int codePoint) {
    return Character.isValidCodePoint(codePoint)
            && (codePoint < Character.MIN_SURROGATE
                || codePoint > Character.MAX_SURROGATE);
}
~~~

Ví dụ:

~~~java
System.out.println(isUnicodeScalarValue(0x0041));   // true: A
System.out.println(isUnicodeScalarValue(0x1F600));  // true: supplementary
System.out.println(isUnicodeScalarValue(0xD800));   // false: surrogate
System.out.println(isUnicodeScalarValue(0x110000)); // false: ngoài miền
~~~

Dùng phép kiểm tra này khi API của ứng dụng nhận một integer được kỳ vọng là Unicode scalar value, chẳng hạn một trường code point trong dữ liệu đầu vào hoặc một bộ mã hóa riêng.

## 7. Character.isSupplementaryCodePoint(int)

Supplementary code point là code point từ U+10000 đến U+10FFFF. Phương thức:

~~~java
boolean supplementary =
        Character.isSupplementaryCodePoint(codePoint);
~~~

trả true nếu giá trị thuộc miền đó.

Ví dụ:

~~~java
System.out.println(Character.isSupplementaryCodePoint(0x0041));   // false
System.out.println(Character.isSupplementaryCodePoint(0xFFFF));   // false
System.out.println(Character.isSupplementaryCodePoint(0x10000));  // true
System.out.println(Character.isSupplementaryCodePoint(0x1F600));  // true
System.out.println(Character.isSupplementaryCodePoint(0x10FFFF)); // true
System.out.println(Character.isSupplementaryCodePoint(0x110000)); // false
~~~

Phương thức này phân loại theo miền số. Nó không kiểm tra code point có được gán, có được phép trong ứng dụng hay có tạo thành grapheme cluster riêng hay không.

## 8. BMP và supplementary plane

BMP là mặt phẳng cơ bản, có các code point U+0000 đến U+FFFF. Các plane còn lại nằm trong vùng supplementary.

| Ví dụ | Code point | Số UTF-16 code unit |
| --- | --- | ---: |
| Chữ A | U+0041 | 1 |
| Ký tự U+20AC | U+20AC | 1 |
| Code point U+10000 | U+10000 | 2 |
| Emoji U+1F600 | U+1F600 | 2 |
| Giới hạn trên U+10FFFF | U+10FFFF | 2 |

Một code point BMP được biểu diễn bằng một `char`, kể cả các giá trị surrogate nếu xét thuần miền code unit. Nhưng surrogate đơn lẻ không phải scalar value và không phải cách biểu diễn một ký tự Unicode hợp lệ.

## 9. Character.charCount(int)

`Character.charCount(codePoint)` trả về số giá trị `char` cần để biểu diễn code point theo UTF-16:

- Trả 1 nếu giá trị không thuộc supplementary range.
- Trả 2 nếu giá trị thuộc supplementary range.

~~~java
int bmp = 0x0041;
int supplementary = 0x1F600;

System.out.println(Character.charCount(bmp));           // 1
System.out.println(Character.charCount(supplementary)); // 2
~~~

Phương thức này rất hữu ích khi di chuyển offset qua một String. Sau khi đọc một code point bằng `codePointAt(offset)`, cộng `charCount(codePoint)` để chuyển đến code point kế tiếp.

## 10. charCount không xác thực đầu vào

`charCount` là phép tính độ dài UTF-16, không phải validator. Chỉ dùng kết quả của nó sau khi đã xác thực code point. Với giá trị hợp lệ, BMP cần 1 code unit và supplementary cần 2 code unit. API không xác nhận miền đầu vào, nên không dựa vào kết quả của nó để kết luận một số nguyên ngoài miền có thể biểu diễn thành ký tự.

~~~java
System.out.println(Character.charCount(0x0041)); // 1
System.out.println(Character.charCount(0x1F600)); // 2
System.out.println(Character.charCount(0xD800)); // 1: BMP code point, nhưng không phải scalar
~~~

Không dùng kết quả 1 để suy ra giá trị đầu vào hợp lệ. Hãy kiểm tra `isValidCodePoint` trước; nếu hợp đồng yêu cầu scalar value, loại trừ surrogate range thêm một lần nữa.

~~~java
if (!isUnicodeScalarValue(codePoint)) {
    throw new IllegalArgumentException("Not a Unicode scalar value");
}

int utf16Units = Character.charCount(codePoint);
~~~

Đây là quy tắc quan trọng để tránh dùng một phép tính độ dài như thể nó là bước xác thực dữ liệu.

## 11. Mối quan hệ giữa ba phương thức

Ba phương thức có vai trò khác nhau:

| Phương thức | Câu hỏi được trả lời | Không trả lời |
| --- | --- | --- |
| `isValidCodePoint(cp)` | cp có nằm trong U+0000..U+10FFFF? | Có phải scalar, ký tự được gán hoặc được phép? |
| `isSupplementaryCodePoint(cp)` | cp có nằm trong U+10000..U+10FFFF? | Có phải code point hợp lệ hay không nếu không kiểm tra thêm? |
| `charCount(cp)` | Cần bao nhiêu char theo quy tắc BMP/supplementary? | cp có hợp lệ hay có phải scalar? |

Thông thường, thứ tự xử lý dữ liệu bên ngoài là:

1. Kiểm tra miền bằng `isValidCodePoint`.
2. Nếu yêu cầu scalar value, loại trừ surrogate range.
3. Phân loại BMP/supplementary bằng `isSupplementaryCodePoint` nếu cần.
4. Dùng `charCount` để tính bước dịch offset.
5. Dùng `Character.toChars` hoặc `StringBuilder.appendCodePoint` để tạo UTF-16.

Không phải mọi đoạn mã đều cần gọi cả ba. Chọn phương thức theo câu hỏi thực tế của thuật toán.

## 12. Chuyển code point thành UTF-16 bằng Character.toChars

`Character.toChars(int)` chuyển một code point thành mảng char:

~~~java
int codePoint = 0x1F600;
char[] chars = Character.toChars(codePoint);

System.out.println(chars.length); // 2
String text = new String(chars);
System.out.println(text.codePointAt(0)); // 0x1F600
~~~

Với code point BMP, mảng có một char; với supplementary code point, mảng có hai char là surrogate pair.

`toChars` kiểm tra miền code point và ném `IllegalArgumentException` nếu giá trị ngoài miền. Nếu ứng dụng yêu cầu Unicode scalar value, vẫn phải loại trừ surrogate code point trước khi gọi; kiểm tra miền số của API không thay thế chính sách scalar của ứng dụng.

## 13. Thêm code point vào StringBuilder

`StringBuilder.appendCodePoint(int)` thêm code point theo biểu diễn UTF-16 tương ứng:

~~~java
StringBuilder builder = new StringBuilder();

builder.appendCodePoint(0x0041);
builder.appendCodePoint(0x1F600);

String text = builder.toString();
System.out.println(text.codePointCount(0, text.length())); // 2
~~~

Phương thức này thuận tiện hơn việc tự tạo surrogate pair bằng phép dịch bit. Nó kiểm tra miền code point theo hợp đồng Java; nếu cần loại trừ surrogate code point vì yêu cầu well-formed Unicode, hãy thực hiện kiểm tra scalar trước khi append.

Dùng `appendCodePoint` khi thuật toán đang xử lý các giá trị int đại diện code point. Dùng `append(char)` khi dữ liệu thực sự là một UTF-16 code unit, chẳng hạn đang dựng cặp surrogate từ một giao thức đã được kiểm tra.

## 14. Duyệt String theo code point

Không tăng offset từng đơn vị bằng `offset++` nếu mục tiêu là duyệt code point. Dùng `codePointAt` và `charCount`:

~~~java
String text = "A\uD83D\uDE00B";

for (int offset = 0; offset < text.length();) {
    int codePoint = text.codePointAt(offset);

    System.out.printf("U+%04X, chars=%d%n",
            codePoint,
            Character.charCount(codePoint));

    offset += Character.charCount(codePoint);
}
~~~

Với chuỗi well-formed trong ví dụ, vòng lặp đọc A, U+1F600 và B. Offset tiến 1, 2 hoặc 1 code unit tùy code point.

Các API String như `codePointAt`, `codePointCount` và `offsetByCodePoints` được bổ sung cùng hỗ trợ Unicode code point từ Java 5. Chúng giúp tránh cắt đôi surrogate pair khi xử lý chuỗi well-formed.

## 15. Tính offset theo số code point

Khi cần di chuyển một số code point từ vị trí hiện tại, dùng `String.offsetByCodePoints` thay vì tự cộng một char:

~~~java
String text = "A\uD83D\uDE00B";

int start = 0;
int afterTwoCodePoints = text.offsetByCodePoints(start, 2);

System.out.println(text.substring(start, afterTwoCodePoints)); // A😀
~~~

Phương thức trả về offset tính theo UTF-16 code unit. Tham số số bước là số code point, còn kết quả vẫn là chỉ số char trong String.

Nếu offset nằm giữa surrogate pair, hành vi duyệt theo code point cần được xem xét theo hợp đồng API; hãy giữ offset ở ranh giới code point khi thuật toán xử lý văn bản well-formed.

## 16. Code point không phải grapheme cluster

Ba phương thức trong bài làm việc ở mức code point và số code unit. Chúng không xác định “ký tự hiển thị” mà người dùng cảm nhận.

Ví dụ chữ e và combining acute accent có thể là hai code point nhưng một grapheme cluster. Emoji gia đình có thể gồm nhiều code point nối bằng ZWJ. `charCount` không biết các quan hệ này.

Nếu yêu cầu là đếm hoặc cắt ký tự hiển thị, cần grapheme segmentation bằng công cụ phù hợp như `BreakIterator` hoặc ICU4J, đồng thời kiểm thử theo phiên bản Unicode mục tiêu.

Không dùng `codePointCount` làm số ký tự hiển thị nếu văn bản có combining sequence hoặc emoji cluster.

## 17. Xử lý surrogate đơn lẻ trong String

Java String có thể chứa high surrogate hoặc low surrogate đứng riêng. Khi `codePointAt` gặp surrogate không ghép cặp, giá trị code unit đó được trả về như một giá trị int; phép duyệt không tự sửa chuỗi malformed.

~~~java
String malformed = "\uD800";

int value = malformed.codePointAt(0);

System.out.printf("U+%04X%n", value); // U+D800
System.out.println(Character.isValidCodePoint(value)); // true
System.out.println(isUnicodeScalarValue(value));       // false
~~~

Ví dụ này cho thấy ba khái niệm không thể thay thế nhau: code unit surrogate, kiểm tra miền code point và kiểm tra scalar value.

Nếu đầu vào phải là Unicode well-formed, hãy xác thực cặp surrogate ở ranh giới nhận dữ liệu. Không giả định `isValidCodePoint` có thể xác thực cả một String.

## 18. Xây dựng helper xác thực và append

Một helper có thể gom chính sách scalar value và thao tác append:

~~~java
static void appendScalar(StringBuilder target, int codePoint) {
    if (!isUnicodeScalarValue(codePoint)) {
        throw new IllegalArgumentException(
                "Invalid Unicode scalar value: " + codePoint);
    }

    target.appendCodePoint(codePoint);
}
~~~

Cách làm này tách hai trách nhiệm:

- `isUnicodeScalarValue` xác thực miền và loại trừ surrogate.
- `appendCodePoint` thực hiện chuyển code point thành UTF-16.

Không nên lặp lại các phép kiểm tra khác nhau rải rác trong ứng dụng. Nếu nhiều module nhận code point từ bên ngoài, dùng một helper chung có tên diễn đạt rõ hợp đồng, đồng thời kiểm thử biên.

## 19. Các trường hợp biên cần kiểm thử

| Input | isValidCodePoint | isSupplementaryCodePoint | charCount | Ghi chú |
| --- | --- | --- | ---: | --- |
| `-1` | false | false | Không dùng | Ngoài miền |
| `0x0000` | true | false | 1 | Đầu miền |
| `0xD800` | true | false | 1 | Surrogate, không phải scalar |
| `0xDFFF` | true | false | 1 | Surrogate, không phải scalar |
| `0xFFFF` | true | false | 1 | BMP |
| `0x10000` | true | true | 2 | Đầu supplementary |
| `0x1F600` | true | true | 2 | Ví dụ emoji |
| `0x10FFFF` | true | true | 2 | Cuối miền |
| `0x110000` | false | false | Không dùng | Vượt miền |

Bảng cũng cho thấy cần tách validation khỏi phép tính độ dài: không gọi `charCount` để xử lý giá trị ngoài miền. Hãy xác thực trước rồi mới tính số code unit.

## 20. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ isValidCodePoint loại trừ surrogate | Chấp nhận giá trị U+D800..U+DFFF như scalar | Kiểm tra thêm surrogate range |
| Nghĩ isValidCodePoint kiểm tra ký tự đã được gán | Chấp nhận code point chưa được gán hoặc không được phép theo policy | Kiểm tra theo yêu cầu dữ liệu riêng |
| Dùng charCount như validator | Giá trị ngoài miền vẫn có thể trả 1 | Gọi isValidCodePoint trước |
| Nghĩ mọi code point chiếm một char | Cắt đôi supplementary pair | Dùng charCount để tăng offset |
| Dùng isSupplementaryCodePoint thay cho isValidCodePoint | Không xác nhận miền đầy đủ | Kiểm tra valid trước khi xử lý |
| Tự ghép surrogate bằng phép toán bit không cần thiết | Dễ sai high/low hoặc tràn | Dùng Character.toChars/appendCodePoint |
| Dùng codePointCount để đếm ký tự hiển thị | Bỏ qua grapheme cluster | Dùng grapheme segmentation |
| Giả định String luôn well-formed UTF-16 | Bỏ sót surrogate đơn lẻ | Validate ở ranh giới input khi hợp đồng yêu cầu |
| Nhầm offset code point với chỉ số char | substring sai vị trí | Dùng offsetByCodePoints và giữ offset UTF-16 rõ ràng |

## 21. Bài tập thực hành

**Bài tập 1 — Miền code point.** Kiểm tra -1, 0, 0xD800, 0xFFFF, 0x10000, 0x10FFFF và 0x110000 bằng isValidCodePoint. Giải thích vì sao surrogate vẫn trả true.

**Bài tập 2 — Scalar value.** Viết isUnicodeScalarValue bằng isValidCodePoint và MIN_SURROGATE/MAX_SURROGATE. Kiểm tra các giá trị ở hai phía ranh giới surrogate.

**Bài tập 3 — Supplementary.** Dùng isSupplementaryCodePoint cho 0xFFFF, 0x10000, 0x1F600 và 0x10FFFF. Giải thích mốc chuyển từ một sang hai UTF-16 code unit.

**Bài tập 4 — charCount không validate.** Gọi charCount với code point hợp lệ, surrogate và giá trị ngoài miền. Chứng minh vì sao phải kiểm tra trước khi dùng kết quả.

**Bài tập 5 — Duyệt String.** Duyệt chuỗi có BMP và supplementary bằng codePointAt kết hợp charCount. So sánh với vòng lặp charAt tăng một đơn vị.

**Bài tập 6 — Xây dựng chuỗi.** Dùng Character.toChars và StringBuilder.appendCodePoint để tạo chuỗi từ danh sách int code point. Xác thực scalar value trước khi append.

**Bài tập 7 — Offset.** Dùng offsetByCodePoints để lấy substring chứa hai code point đầu. Ghi lại offset UTF-16 thu được và giải thích vì sao không luôn bằng 2.

**Bài tập 8 — Malformed UTF-16.** Tạo String có high surrogate đơn lẻ. So sánh codePointAt, isValidCodePoint và isUnicodeScalarValue; xác định chính sách reject hoặc giữ nguyên dữ liệu.

## 22. Ghi nhớ

- `Character.isValidCodePoint` kiểm tra miền số U+0000..U+10FFFF; nó không kiểm tra ký tự được gán, khả năng hiển thị hoặc chính sách cho phép.
- Surrogate code point U+D800..U+DFFF nằm trong miền mà isValidCodePoint chấp nhận, nhưng không phải Unicode scalar value.
- Nếu cần scalar value, kiểm tra isValidCodePoint và loại trừ `Character.MIN_SURROGATE` đến `Character.MAX_SURROGATE`.
- `Character.isSupplementaryCodePoint` nhận diện miền U+10000..U+10FFFF.
- `Character.charCount` dùng để tính số UTF-16 code unit cho code point hợp lệ: 1 cho BMP và 2 cho supplementary; nó không phải validator.
- Dùng codePointAt kết hợp charCount để duyệt String theo code point; dùng offsetByCodePoints khi cần dịch chuyển theo số code point.
- Dùng Character.toChars hoặc StringBuilder.appendCodePoint để chuyển một code point thành UTF-16.
- Code point không phải grapheme cluster; combining marks và emoji sequence có thể chứa nhiều code point.
- String có thể chứa surrogate đơn lẻ; chỉ xác thực well-formed UTF-16 khi hợp đồng dữ liệu yêu cầu.
- Tách validation, tính độ dài UTF-16 và xử lý grapheme thành các bước riêng để tránh nhầm semantics.

