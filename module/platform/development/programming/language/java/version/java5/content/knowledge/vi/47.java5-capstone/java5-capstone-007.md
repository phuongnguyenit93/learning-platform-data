# Xử lý chuỗi có code point ngoài BMP

## 1. Bối cảnh bài thực hành tổng hợp

Một dịch vụ nhận tên hiển thị, nhãn sản phẩm hoặc nội dung tin nhắn có thể gặp ký tự như 🚀, 𝄞 hoặc các chữ viết lịch sử. Những ký tự này có code point nằm **ngoài Basic Multilingual Plane (BMP)**, tức lớn hơn U+FFFF. Trong Java, `String` sử dụng UTF-16 nên một code point ngoài BMP được biểu diễn bằng **hai đơn vị mã `char` (surrogate pair)**.

Nếu ứng dụng cắt chuỗi bằng chỉ số `char` bất kỳ, ghép chuỗi từ từng `char`, hoặc kiểm tra độ dài chỉ bằng `String.length()` mà lại hiểu đó là “số ký tự Unicode”, dữ liệu có thể bị cắt thành một nửa cặp surrogate.

Bài thuộc chương **Thực hành tổng hợp** của module **JAVA_VERSION_JAVA5**. Nó kết hợp kiến thức Java 5 còn hữu ích trong Java hiện đại: `Character`, `String`, `StringBuilder`, vòng lặp, API charset và xử lý lỗi. Mục tiêu là xây dựng một tiện ích kiểm tra chuỗi UTF-16, duyệt theo code point, cắt theo số code point và kiểm thử vòng khứ hồi UTF-8. Không dựa vào các API legacy hoặc giả định mọi “ký tự người dùng nhìn thấy” chỉ gồm một code point.

### Kết quả cần đạt

Sau bài thực hành, bạn có thể:

1. Giải thích sự khác nhau giữa UTF-16 code unit, Unicode code point và grapheme cluster.
2. Nhận biết ký tự ngoài BMP và cách tạo cặp surrogate hợp lệ.
3. Duyệt chuỗi mà không làm tách surrogate pair.
4. Chuyển code point index thành UTF-16 index trước khi dùng `substring()`.
5. Phát hiện lone high surrogate hoặc lone low surrogate.
6. Tạo chuỗi từ Unicode scalar values và từ chối surrogate code point không hợp lệ.
7. Kiểm thử byte length UTF-8 riêng với UTF-16 length và code point count.
8. Biết khi nào cắt theo code point vẫn chưa đủ để bảo vệ một cụm ký tự hiển thị.

## 2. Bộ từ vựng quan trọng

| Khái niệm | Đơn vị và phạm vi | Liên hệ với Java |
|---|---|---|
| Unicode code point | Giá trị trong U+0000 đến U+10FFFF | Kiểu `int` khi thao tác qua `codePointAt()` |
| Unicode scalar value | Code point trừ khoảng surrogate U+D800–U+DFFF | Giá trị nên chấp nhận khi tạo văn bản hợp lệ |
| BMP | U+0000 đến U+FFFF | Phần lớn code point BMP dùng một UTF-16 code unit; surrogate không phải scalar hợp lệ |
| Supplementary code point | U+10000 đến U+10FFFF | Cần hai UTF-16 code units |
| UTF-16 code unit | Đơn vị 16 bit | Một phần tử `char`, là đơn vị chỉ số của `String` |
| Surrogate pair | Một high surrogate và một low surrogate | Hai `char` mã hóa một supplementary code point |
| Grapheme cluster | Cụm ký tự hiển thị theo phân đoạn Unicode | Có thể gồm nhiều code point |
| UTF-8 byte | Đơn vị lưu trữ/truyền tải mã hóa UTF-8 | Số byte không nhất thiết bằng số `char` hoặc code point |

Đừng đánh đồng ba kiểu độ dài:

- **UTF-16 length:** `String.length()`.
- **Code point count:** `String.codePointCount(0, text.length())`.
- **Số grapheme clusters:** cần thuật toán phân đoạn ký tự theo Unicode; code point count không đáp ứng yêu cầu này.

Hầu hết API `String` dùng offset theo UTF-16 code unit. Một số API Java 5 được bổ sung để làm việc theo code point, nhưng chỉ số mà chúng nhận/trả có thể vẫn là UTF-16 index. Cần đọc đúng hợp đồng từng method.

## 3. BMP và supplementary planes

Unicode có phạm vi code point hợp lệ từ U+0000 đến U+10FFFF.

- BMP: U+0000–U+FFFF.
- Supplementary planes: U+10000–U+10FFFF.
- Surrogate range: U+D800–U+DFFF, dành để biểu diễn UTF-16; **không phải Unicode scalar value**.

Ví dụ:

| Văn bản | Code point | Số UTF-16 `char` | Số UTF-8 byte |
|---|---|---:|---:|
| `A` | U+0041 | 1 | 1 |
| `é` (dạng precomposed) | U+00E9 | 1 | 2 |
| `中` | U+4E2D | 1 | 3 |
| `🚀` | U+1F680 | 2 | 4 |
| `𝄞` | U+1D11E | 2 | 4 |

Bảng mô tả từng code point đơn lẻ. Một chuỗi nhìn giống một ký tự có thể chứa nhiều code point, chẳng hạn chữ cái kèm combining mark hoặc emoji có modifier.

API Java 5 xử lý mã hóa cặp surrogate vẫn có thể vận hành với code point được Unicode chuẩn hóa ở các phiên bản muộn hơn. Tuy nhiên, các method phân loại như `Character.isLetter(int)` phụ thuộc Unicode database của JDK, không thể mặc định Java 5 nhận biết mọi ký tự mới ngày nay.

## 4. Vì sao một code point ngoài BMP chiếm hai char?

UTF-16 biểu diễn code point `U` lớn hơn U+FFFF bằng cách:

1. Trừ 0x10000 để được giá trị 20 bit.
2. Lấy 10 bit cao cộng 0xD800 thành high surrogate.
3. Lấy 10 bit thấp cộng 0xDC00 thành low surrogate.

Với 🚀 (U+1F680):

~~~text
U        = 0x1F680
U'       = 0xF680
high     = 0xD800 + (U' >> 10)   = 0xD83D
low      = 0xDC00 + (U' & 0x3FF) = 0xDE80

UTF-16 = D83D DE80
~~~

Khi lập trình, **không cần tự tính surrogate**. Java đã cung cấp `Character.toChars(int)` và `StringBuilder.appendCodePoint(int)`.

~~~java
int rocket = 0x1F680;
char[] pair = Character.toChars(rocket);
String symbol = new String(pair);

System.out.println(symbol.length());  // 2
System.out.println(pair.length);      // 2
~~~

Hai `char` tạo thành **một** code point. Không xem từng nửa surrogate là ký tự văn bản độc lập.

## 5. Quan sát String.length và codePointCount

Xét văn bản gồm `A`, 🚀 và `B`:

~~~java
String text = "A" + new String(Character.toChars(0x1F680)) + "B";

System.out.println(text.length());                    // 4
System.out.println(text.codePointCount(0, text.length())); // 3
System.out.println(text.charAt(0) == 'A');            // true
System.out.println((int) text.charAt(1));              // 55357 = 0xD83D
System.out.println((int) text.charAt(2));              // 56960 = 0xDE80
System.out.println(text.codePointAt(1));               // 128640 = 0x1F680
~~~

Bản đồ chỉ số:

~~~text
UTF-16 index:      0      1        2      3
                  'A'   high     low     'B'
                       \________/
                           🚀

Code point index:  0       1                2
                  'A'      🚀               'B'
~~~

Trong chuỗi này:

- `length() == 4` vì Java đếm UTF-16 code units.
- `codePointCount(0, length()) == 3` vì cặp surrogate được tính là một code point.
- `charAt(1)` và `charAt(2)` là từng nửa của cặp.
- `codePointAt(1)` ghép hai nửa thành U+1F680.

Lưu ý: `codePointAt(2)` bắt đầu từ low surrogate nên không “đi ngược lại” để ghép với high surrogate ở index 1; nó trả giá trị của đơn vị mã low surrogate. Muốn lấy code point tại **vị trí thứ hai theo code point**, trước tiên phải tính đúng UTF-16 index.

## 6. Những API Java 5 quan trọng

| API | Vai trò |
|---|---|
| `String.codePointAt(int)` | Lấy code point bắt đầu ở UTF-16 index |
| `String.codePointBefore(int)` | Lấy code point đứng trước UTF-16 index |
| `String.codePointCount(int, int)` | Đếm code points trong đoạn giới hạn bởi UTF-16 indices |
| `String.offsetByCodePoints(int, int)` | Dịch UTF-16 index đi số code point được chỉ định |
| `Character.charCount(int)` | Số UTF-16 code units cần cho một code point: 1 hoặc 2 |
| `Character.toChars(int)` | Mã hóa code point thành `char[]` |
| `Character.isHighSurrogate(char)` | Kiểm tra high surrogate |
| `Character.isLowSurrogate(char)` | Kiểm tra low surrogate |
| `Character.isSupplementaryCodePoint(int)` | Kiểm tra code point ngoài BMP |
| `Character.isValidCodePoint(int)` | Kiểm tra số có nằm trong phạm vi code point Unicode |
| `StringBuilder.appendCodePoint(int)` | Thêm code point vào buffer, tạo surrogate pair khi cần |

Đối số của `codePointAt` là **chỉ số char**, không phải chỉ số code point. Đối số thứ hai của `offsetByCodePoints` là số code point dịch chuyển; kết quả trả về lại là UTF-16 index.

`Character.isValidCodePoint` vẫn trả true cho code point thuộc khoảng surrogate. Để nhận **Unicode scalar value**, phải kiểm tra thêm giá trị không thuộc U+D800–U+DFFF.

## 7. Lỗi thường gặp khi duyệt từng char

Ví dụ vòng lặp dưới đây không đúng nếu mục tiêu là “mỗi bước ứng với một Unicode code point”:

~~~java
for (int i = 0; i < text.length(); i++) {
    char c = text.charAt(i);
    System.out.println(Integer.toHexString(c));
}
~~~

Với `A🚀B`, nó in bốn giá trị gồm hai nửa surrogate, không phải ba code point.

Một lỗi khác là tạo chuỗi chỉ gồm `text.charAt(i)` ở vị trí nằm giữa surrogate pair. Kết quả có thể là một chuỗi chứa lone surrogate, không phải văn bản Unicode well-formed. Khi mã hóa UTF-8, tùy encoder/error policy, có thể gặp exception hoặc thay thế bằng ký tự khác.

Không dùng vòng lặp theo `char` để áp dụng logic cấp code point như counting, slicing hoặc kiểm tra code point ngoài BMP.

## 8. Vòng lặp code point chính xác

Mẫu vòng lặp tương thích Java 5:

~~~java
for (int index = 0; index < text.length();) {
    int codePoint = text.codePointAt(index);

    System.out.println("U+" + Integer.toHexString(codePoint));

    index += Character.charCount(codePoint);
}
~~~

Với chuỗi UTF-16 hợp lệ, mỗi bước duyệt đúng một code point. `Character.charCount` trả 2 nếu là supplementary code point và trả 1 nếu thuộc BMP.

Cũng có thể dùng `String.codePointBefore(index)` khi duyệt ngược, nhưng phải cập nhật chỉ số trước/sau một cách nhất quán. Ví dụ:

~~~java
for (int index = text.length(); index > 0;) {
    int codePoint = text.codePointBefore(index);
    index -= Character.charCount(codePoint);
    System.out.println("U+" + Integer.toHexString(codePoint));
}
~~~

Các vòng lặp trên giả định input đã được xác minh well-formed. Khi chuỗi chứa surrogate đơn lẻ, API không tự báo lỗi; một unpaired surrogate có thể được trả về như một giá trị số nguyên. Vì vậy, bài thực hành sẽ kiểm tra input trước.

## 9. Vì sao substring có thể làm hỏng ký tự?

`String.substring(beginIndex, endIndex)` dùng **UTF-16 indices**.

Với `A🚀B`:

~~~java
String text = "A" + new String(Character.toChars(0x1F680)) + "B";

String broken = text.substring(0, 2);
String correct = text.substring(0, 3);
~~~

- `broken` chứa `A` và high surrogate của 🚀 nhưng thiếu low surrogate.
- `correct` chứa `A` và toàn bộ 🚀.

Các chỉ số 2 và 3 trong ví dụ là vị trí UTF-16, không phải số code point. Nếu người dùng yêu cầu “lấy hai code point đầu”, phải chuyển offset theo code point thành UTF-16 offset trước khi gọi substring.

## 10. Chuyển code point index thành UTF-16 index

Cách đúng:

~~~java
String text = "A" + new String(Character.toChars(0x1F680)) + "B";

int startCharIndex = text.offsetByCodePoints(0, 0);
int endCharIndex = text.offsetByCodePoints(0, 2);

String firstTwoCodePoints =
    text.substring(startCharIndex, endCharIndex);

System.out.println(endCharIndex); // 3
System.out.println(firstTwoCodePoints.codePointCount(
    0, firstTwoCodePoints.length())); // 2
~~~

`offsetByCodePoints(0, 2)` trả 3 vì phải đi qua một `char` của `A` và hai `char` của 🚀.

Nếu xử lý range bắt đầu không phải từ 0:

~~~java
int start = text.offsetByCodePoints(0, startCodePointIndex);
int end = text.offsetByCodePoints(start, codePointCount);
String result = text.substring(start, end);
~~~

Cần validate `startCodePointIndex`, `codePointCount` và tổng code point trước khi gọi. Không cộng trực tiếp số code point vào UTF-16 index nếu đoạn có supplementary code point.

## 11. Ranh giới độ dài cần xác định từ yêu cầu sản phẩm

Một yêu cầu “tên tối đa 20 ký tự” là chưa đủ rõ. Nó có thể nghĩa là:

- Tối đa 20 UTF-16 code units (giới hạn của một số API hoặc storage).
- Tối đa 20 Unicode code points.
- Tối đa 20 grapheme clusters (ký tự người dùng nhận thức được).
- Tối đa một số byte UTF-8 để phù hợp giao thức hay storage.

Bốn cách đo có thể cho kết quả khác nhau. Không thay thế kiểm tra byte length bằng code point count nếu giới hạn thực tế của transport là byte. Không thay thế grapheme segmentation bằng code point iteration nếu mục đích là cắt một tên hiển thị không làm đứt cụm emoji.

Bài này thực hiện **slicing theo Unicode code point**, không hứa cắt đúng grapheme cluster.

## 12. Input sai: unpaired surrogate

Java String vẫn có thể chứa một high surrogate hoặc low surrogate đứng riêng lẻ, chẳng hạn do cắt sai `substring` hoặc tạo `char[]` không hợp lệ. `String` không tự bắt buộc toàn bộ nội dung well-formed UTF-16.

Ví dụ tạo dữ liệu lỗi mà không cần viết surrogate trực tiếp trong source:

~~~java
String loneHigh = String.valueOf((char) 0xD83D);
String loneLow = String.valueOf((char) 0xDE80);
String pair = new String(Character.toChars(0x1F680));

System.out.println(loneHigh.length()); // 1
System.out.println(loneLow.length());  // 1
System.out.println(pair.length());     // 2
~~~

`codePointAt(0)` trên lone surrogate có thể trả giá trị của surrogate code unit chứ không ném exception. Do đó, `codePointCount` không phải validator well-formed UTF-16.

Khi cần xử lý Unicode scalar values cho dữ liệu text, hãy từ chối hoặc xử lý lỗi theo hợp đồng đầu vào; không âm thầm xem lone surrogate là ký tự hợp lệ.

## 13. Thuật toán kiểm tra well-formed UTF-16

Một chuỗi hợp lệ về mặt cặp surrogate phải tuân thủ:

1. Mọi high surrogate phải được theo ngay bởi một low surrogate.
2. Không có low surrogate đứng riêng lẻ.
3. Các `char` khác surrogate được chấp nhận là một UTF-16 code unit độc lập.

~~~java
public static boolean isWellFormedUtf16(String text) {
    if (text == null) {
        throw new IllegalArgumentException("text is null");
    }

    for (int i = 0; i < text.length(); i++) {
        char current = text.charAt(i);

        if (Character.isHighSurrogate(current)) {
            if (i + 1 >= text.length()
                    || !Character.isLowSurrogate(text.charAt(i + 1))) {
                return false;
            }
            i++; // Bỏ qua low surrogate đã ghép cặp.
        } else if (Character.isLowSurrogate(current)) {
            return false;
        }
    }

    return true;
}
~~~

Độ phức tạp thời gian: O(n) theo số UTF-16 code units; bộ nhớ phụ O(1).

Validator này chỉ kiểm tra cấu trúc surrogate, không làm đầy đủ mọi loại validation của một giao thức. Ví dụ, một hệ thống có thể cấm NUL, control characters hoặc yêu cầu normalization theo quy tắc nghiệp vụ riêng.

## 14. Kiểm tra Unicode scalar value khi tạo chuỗi

`Character.isValidCodePoint(int)` kiểm tra phạm vi U+0000–U+10FFFF. Nhưng surrogate values nằm trong phạm vi này; chúng không phải scalar values.

Dùng cả hai điều kiện:

~~~java
public static boolean isUnicodeScalarValue(int value) {
    return Character.isValidCodePoint(value)
            && !(value >= 0xD800 && value <= 0xDFFF);
}
~~~

Khi tạo chuỗi:

~~~java
public static String fromCodePoints(int[] values) {
    if (values == null) {
        throw new IllegalArgumentException("values is null");
    }

    StringBuilder result = new StringBuilder();

    for (int i = 0; i < values.length; i++) {
        int codePoint = values[i];

        if (!isUnicodeScalarValue(codePoint)) {
            throw new IllegalArgumentException(
                "Invalid scalar at index " + i
            );
        }

        result.appendCodePoint(codePoint);
    }

    return result.toString();
}
~~~

`StringBuilder.appendCodePoint` và `Character.toChars` giúp tạo đúng hai `char` cho supplementary code point. Việc tự chèn một `char` surrogate vào builder không tạo thành scalar hợp lệ.

## 15. Bài toán capstone: API cần xây dựng

Giả sử một dịch vụ nhận tên hiển thị và cần thao tác an toàn với văn bản UTF-16. Hãy xây dựng lớp tiện ích `UnicodeCapstone` có các hàm:

| Hàm | Hợp đồng |
|---|---|
| `isWellFormedUtf16(String)` | Trả true nếu không có unpaired surrogate |
| `isUnicodeScalarValue(int)` | Chấp nhận Unicode scalar value |
| `codePointLength(String)` | Trả số code point, từ chối chuỗi lỗi |
| `codePoints(String)` | Trả mảng `int[]` các code point theo thứ tự |
| `sliceByCodePoints(String, int, int)` | Cắt từ vị trí code point và số lượng code point |
| `fromCodePoints(int[])` | Ghép chuỗi từ Unicode scalar values |
| `utf8ByteCount(String)` | Đếm số byte UTF-8, báo lỗi khi input lỗi |
| `toCodePointList(String)` | Hiển thị các giá trị U+XXXX để debug |

Quy tắc thiết kế:

- Tham số String hoặc int[] null là input lỗi, ném `IllegalArgumentException`.
- Chuỗi có lone surrogate bị từ chối.
- Index âm, length âm hoặc range vượt tổng code point bị từ chối.
- Slice empty hợp lệ khi start bằng tổng code point và count bằng 0.
- Không sử dụng API chỉ có từ Java 8 như `String.codePoints()` trong phiên bản Java 5.
- Không dùng `String.length()` để thay thế số code point.

## 16. Lời giải đầy đủ — UnicodeCapstone.java

Lưu đoạn sau thành `UnicodeCapstone.java` trong một dự án Java thực hành. Không cần thư viện bên ngoài; code dùng những API tiêu chuẩn hiện hữu từ Java 5.

~~~java
import java.nio.ByteBuffer;
import java.nio.CharBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.Charset;
import java.nio.charset.CharsetEncoder;
import java.nio.charset.CodingErrorAction;
import java.util.Locale;

public final class UnicodeCapstone {

    private UnicodeCapstone() {
    }

    public static boolean isWellFormedUtf16(String text) {
        if (text == null) {
            throw new IllegalArgumentException("text is null");
        }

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

    public static boolean isUnicodeScalarValue(int value) {
        return Character.isValidCodePoint(value)
                && !(value >= 0xD800 && value <= 0xDFFF);
    }

    private static void requireWellFormed(String text) {
        if (!isWellFormedUtf16(text)) {
            throw new IllegalArgumentException(
                "Malformed UTF-16: unpaired surrogate"
            );
        }
    }

    public static int codePointLength(String text) {
        requireWellFormed(text);
        return text.codePointCount(0, text.length());
    }

    public static int[] codePoints(String text) {
        requireWellFormed(text);

        int[] result =
            new int[text.codePointCount(0, text.length())];

        int output = 0;

        for (int index = 0; index < text.length();) {
            int cp = text.codePointAt(index);
            result[output++] = cp;
            index += Character.charCount(cp);
        }

        return result;
    }

    public static String sliceByCodePoints(
            String text, int startCodePoint, int count) {

        requireWellFormed(text);

        int total = text.codePointCount(0, text.length());

        if (startCodePoint < 0 || count < 0
                || startCodePoint > total
                || count > total - startCodePoint) {
            throw new IndexOutOfBoundsException(
                "Invalid code point range"
            );
        }

        int startUtf16 =
            text.offsetByCodePoints(0, startCodePoint);

        int endUtf16 =
            text.offsetByCodePoints(startUtf16, count);

        return text.substring(startUtf16, endUtf16);
    }

    public static String fromCodePoints(int[] values) {
        if (values == null) {
            throw new IllegalArgumentException("values is null");
        }

        StringBuilder result = new StringBuilder();

        for (int i = 0; i < values.length; i++) {
            if (!isUnicodeScalarValue(values[i])) {
                throw new IllegalArgumentException(
                    "Invalid scalar at index " + i
                );
            }
            result.appendCodePoint(values[i]);
        }

        return result.toString();
    }

    public static int utf8ByteCount(String text)
            throws CharacterCodingException {

        requireWellFormed(text);

        CharsetEncoder encoder =
            Charset.forName("UTF-8")
                .newEncoder()
                .onMalformedInput(CodingErrorAction.REPORT)
                .onUnmappableCharacter(CodingErrorAction.REPORT);

        ByteBuffer encoded = encoder.encode(CharBuffer.wrap(text));
        return encoded.remaining();
    }

    public static String toCodePointList(String text) {
        int[] values = codePoints(text);
        StringBuilder out = new StringBuilder();

        for (int i = 0; i < values.length; i++) {
            if (i > 0) {
                out.append(" ");
            }

            String hex =
                Integer.toHexString(values[i]).toUpperCase(Locale.US);

            out.append("U+");
            for (int width = hex.length(); width < 4; width++) {
                out.append('0');
            }
            out.append(hex);
        }

        return out.toString();
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    public static void main(String[] args) throws Exception {
        String rocket = new String(Character.toChars(0x1F680));
        String sample = "A" + rocket + "B";

        check(sample.length() == 4, "UTF-16 length");
        check(codePointLength(sample) == 3, "code point length");

        check(sample.codePointAt(1) == 0x1F680, "rocket point");
        check(sample.offsetByCodePoints(0, 2) == 3, "offset");

        String prefix = sliceByCodePoints(sample, 0, 2);
        check(prefix.equals("A" + rocket), "safe slice");

        check(isWellFormedUtf16(prefix), "slice is well formed");
        check(sliceByCodePoints(sample, 3, 0).equals(""),
              "empty slice at end");

        int[] values = codePoints(sample);
        check(values.length == 3, "three scalar values");
        check(values[0] == 0x41, "A");
        check(values[1] == 0x1F680, "rocket");
        check(values[2] == 0x42, "B");

        check(fromCodePoints(values).equals(sample), "round trip");
        check(utf8ByteCount(sample) == 6, "UTF-8 byte count");

        String loneHigh = String.valueOf((char) 0xD83D);
        String loneLow = String.valueOf((char) 0xDE80);

        check(!isWellFormedUtf16(loneHigh), "lone high");
        check(!isWellFormedUtf16(loneLow), "lone low");
        check(!isUnicodeScalarValue(0xD800), "surrogate scalar");
        check(!isUnicodeScalarValue(0x110000), "out of range");

        boolean badUtf16Rejected = false;
        try {
            sliceByCodePoints(loneHigh, 0, 1);
        } catch (IllegalArgumentException expected) {
            badUtf16Rejected = true;
        }
        check(badUtf16Rejected, "reject malformed UTF-16");

        boolean badScalarRejected = false;
        try {
            fromCodePoints(new int[] { 0xD800 });
        } catch (IllegalArgumentException expected) {
            badScalarRejected = true;
        }
        check(badScalarRejected, "reject surrogate scalar");

        boolean badRangeRejected = false;
        try {
            sliceByCodePoints(sample, 2, 2);
        } catch (IndexOutOfBoundsException expected) {
            badRangeRejected = true;
        }
        check(badRangeRejected, "reject invalid range");

        System.out.println("text=" + sample);
        System.out.println("UTF-16 units=" + sample.length());
        System.out.println("code points=" + codePointLength(sample));
        System.out.println("UTF-8 bytes=" + utf8ByteCount(sample));
        System.out.println("points=" + toCodePointList(sample));
        System.out.println("prefix=" + prefix);
        System.out.println("ALL CHECKS PASSED");
    }
}
~~~

### Giải thích các quyết định quan trọng

- `requireWellFormed` tách chính sách input khỏi các hàm tiện ích.
- `codePoints` duyệt từng code point, tăng index bằng `Character.charCount`.
- `sliceByCodePoints` dùng `offsetByCodePoints` hai lần để giữ nguyên surrogate pair.
- `count > total - startCodePoint` tránh overflow của phép cộng `start + count`.
- `fromCodePoints` loại cả giá trị ngoài Unicode range và surrogate code points.
- `utf8ByteCount` dùng encoder với `CodingErrorAction.REPORT` thay vì âm thầm thay thế input lỗi.
- `check` là assertion chủ động; không phụ thuộc cờ `-ea` của Java.

`toCodePointList` chỉ phục vụ debug. Nó không thay thế các quy tắc Unicode normalization, grapheme segmentation hoặc kiểm tra bảo mật input theo ngữ cảnh.

## 17. Chạy và xác minh kết quả

Với JDK có trình biên dịch Java:

~~~text
javac UnicodeCapstone.java
java UnicodeCapstone
~~~

Đầu ra tương ứng:

~~~text
text=A🚀B
UTF-16 units=4
code points=3
UTF-8 bytes=6
points=U+0041 U+1F680 U+0042
prefix=A🚀
ALL CHECKS PASSED
~~~

Nếu console không hỗ trợ font hoặc mã hóa đầu ra phù hợp, hai dòng chứa 🚀 có thể hiển thị khác dự kiến. Hãy kiểm tra thêm dãy `U+0041 U+1F680 U+0042` và các assertion; lỗi hiển thị font không nhất thiết là lỗi trong bộ nhớ String.

Không cần chạy trên Java 5 thật để hiểu cơ chế, nhưng code ở trên chỉ dùng cú pháp và API tiêu chuẩn hiện hữu từ Java 5. Khi dự án target một release cụ thể, nên compile/test đúng target đó để phát hiện khác biệt của runtime và cấu hình console.

## 18. Vì sao UTF-8 byte length khác UTF-16 length?

UTF-8 dùng 1–4 byte cho một Unicode scalar value; UTF-16 dùng một hoặc hai code units 16 bit.

Với `A🚀B`:

~~~text
A          -> 41
🚀         -> F0 9F 9A 80
B          -> 42

UTF-8 bytes: 41 F0 9F 9A 80 42
Tổng: 6 byte
UTF-16 code units: 4
Unicode code points: 3
~~~

Đừng gọi `String.length()` là “số byte” của chuỗi. Java String không được mô tả bằng số byte UTF-8 cho đến khi có bước encode.

`Charset.forName("UTF-8")` dùng được trong Java 5. `StandardCharsets.UTF_8` chỉ được bổ sung từ Java 7; có thể dùng trong ứng dụng hiện đại nhưng không dùng ở ví dụ tương thích Java 5.

Nếu ứng dụng lưu vào cột giới hạn byte hoặc gửi payload qua giao thức có giới hạn byte, kiểm tra kích thước **sau khi encode** bằng charset thực tế.

## 19. Strict encoding và lỗi dữ liệu

Khi mã hóa chuỗi lỗi chứa lone surrogate, encoder có thể áp dụng một trong các policy:

- `REPORT`: báo lỗi.
- `REPLACE`: thay sequence lỗi bằng replacement bytes.
- `IGNORE`: bỏ phần lỗi.

Bài thực hành chọn `REPORT` để không mất dữ liệu một cách âm thầm. Mặc dù `requireWellFormed` đã từ chối lone surrogate, cấu hình encoder rõ ràng vẫn giúp thể hiện policy khi lớp xử lý input thay đổi.

Để round-trip nghiêm ngặt, decoder cũng nên dùng `CodingErrorAction.REPORT` khi nhận byte UTF-8 không hợp lệ:

~~~java
Charset utf8 = Charset.forName("UTF-8");

String decoded = utf8.newDecoder()
    .onMalformedInput(CodingErrorAction.REPORT)
    .onUnmappableCharacter(CodingErrorAction.REPORT)
    .decode(encodedBytes)
    .toString();
~~~

Ví dụ giả định `encodedBytes` là một `ByteBuffer` được đặt đúng vị trí đọc. Nếu mã hóa xong bằng `CharsetEncoder.encode`, ByteBuffer kết quả thường sẵn sàng để đọc; nếu dùng ByteBuffer tự ghi, cần `flip()` trước khi decode.

Phân biệt lỗi input UTF-16 (surrogate) với lỗi input UTF-8 (byte sequence) và lỗi hiển thị font. Ba vấn đề này có tầng xử lý khác nhau.

## 20. Code point không phải ký tự người dùng nhìn thấy

Một grapheme cluster có thể gồm **nhiều code point**:

- Chữ `e` và combining acute accent U+0301 có thể hiển thị giống chữ é precomposed U+00E9.
- Một emoji với skin tone modifier gồm nhiều code point.
- Một emoji gia đình hoặc nghề nghiệp có thể dùng Zero Width Joiner (U+200D).
- Emoji quốc kỳ thường được biểu diễn bằng cặp regional indicator code points.

Hàm `sliceByCodePoints` giữ surrogate pair nhưng **vẫn có thể cắt giữa một grapheme cluster**. Ví dụ, nó có thể tách chữ e khỏi dấu kết hợp hoặc chia một chuỗi emoji ZWJ.

Nếu yêu cầu là “giới hạn 20 ký tự mà người dùng nhìn thấy”, hãy chọn một thư viện hoặc API phân đoạn grapheme theo Unicode version cần hỗ trợ. Java cung cấp `BreakIterator` từ lâu, nhưng độ chính xác của phân đoạn emoji/ZWJ còn phụ thuộc phiên bản JDK và bộ quy tắc được hỗ trợ; không mặc định implementation cũ đáp ứng các chuẩn emoji mới.

Bài này chỉ cam kết **độ an toàn theo UTF-16 surrogate pair và Unicode code point**, không cam kết giữ nguyên mọi grapheme cluster.

## 21. Unicode normalization khác với code point iteration

Hai chuỗi có thể hiển thị tương tự nhưng chứa code point khác nhau:

~~~text
Dạng precomposed:  U+00E9
Dạng decomposed:   U+0065 U+0301
~~~

Chúng có thể tương đương theo Unicode canonical equivalence nhưng không nhất thiết bằng nhau qua `String.equals` vì dãy UTF-16 code units khác nhau.

Khi hệ thống cần so sánh văn bản theo normalization policy:

- Xác định có cần Unicode NFC/NFD và ngữ cảnh nghiệp vụ hay không.
- Normalize ở một ranh giới nhất quán, không để từng service tự quyết định.
- Không xem normalization là biện pháp chống mọi kiểu spoofing.
- Với identifier, cần thêm quy tắc ký tự hợp lệ và chính sách so sánh.

`java.text.Normalizer` được bổ sung từ Java 6, không phải API có trong Java 5. Nếu target Java hiện đại, có thể dùng `Normalizer.normalize(text, Normalizer.Form.NFC)` theo yêu cầu. Đây là bước khác với việc duyệt code point; không nên thêm normalization âm thầm vào hàm slice khi hợp đồng chỉ nói cắt chuỗi.

## 22. Độ phức tạp và tối ưu

Duyệt từng code point bằng cách tăng UTF-16 index với `Character.charCount` có thời gian O(n) và không cần tạo mảng code point nếu chỉ đếm hoặc xử lý streaming nội bộ.

Chi phí thường gặp:

| Thao tác | Nhận xét |
|---|---|
| `length()` | Lấy số UTF-16 code units; không có traversal theo code point |
| `codePointCount(0, n)` | Phải quét đoạn để đếm surrogate pairs |
| `offsetByCodePoints` | Phải duyệt từ index xuất phát theo số code point |
| `toCharArray()` | Tạo bản sao dữ liệu `char` |
| `codePoints(String)` trong bài | Tạo mảng `int[]` và cần thêm bộ nhớ |
| `substring` | Trả chuỗi con theo UTF-16 indices; chi phí copy/chia sẻ nội bộ tùy JDK |

Không viết vòng lặp gọi `offsetByCodePoints(0, i)` cho mọi giá trị i từ 0 đến n nếu mục tiêu chỉ là duyệt tuần tự; việc quét từ đầu lặp đi lặp lại có thể dẫn đến O(n²). Hãy giữ một UTF-16 index và tăng bằng `Character.charCount`.

Không lưu toàn bộ mảng code point cho mọi request nếu workload chỉ cần validation hoặc đếm. Với chuỗi rất lớn, giới hạn kích thước đầu vào và phân bổ tài nguyên hợp lý.

## 23. Kiểm thử các ranh giới đặc biệt

Các nhóm test tối thiểu:

| Input | Dữ liệu | Kết quả mong đợi |
|---|---|---|
| Chuỗi rỗng | `""` | 0 UTF-16 units và 0 code points |
| ASCII | `"ABC"` | 3 units, 3 code points |
| BMP không surrogate | `"中"` | 1 unit, 1 code point |
| Supplementary | `"🚀"` | 2 units, 1 code point |
| Hỗn hợp | `"A🚀B"` | 4 units, 3 code points |
| Hai supplementary liên tiếp | `"🚀𝄞"` | 4 units, 2 code points |
| Lone high surrogate | `(char) 0xD83D` | isWellFormedUtf16 trả false |
| Lone low surrogate | `(char) 0xDE80` | isWellFormedUtf16 trả false |
| Hai high liên tiếp | `0xD83D, 0xD83D` | isWellFormedUtf16 trả false |
| High + BMP | `0xD83D, 'A'` | isWellFormedUtf16 trả false |
| Slice qua supplementary | Hai code point đầu của `A🚀B` | `"A🚀"`, không có lone surrogate |
| Empty slice cuối chuỗi | start == total, count == 0 | Chuỗi rỗng |
| Index âm | start == -1 | Ném IndexOutOfBoundsException |
| Range vượt giới hạn | start + count > total | Ném IndexOutOfBoundsException |
| Surrogate scalar | 0xD800 | fromCodePoints từ chối |
| Vượt Unicode max | 0x110000 | fromCodePoints từ chối |
| UTF-8 length | `A🚀B` | 6 byte |

Đừng dùng một bộ test chỉ chứa ASCII vì mọi nhầm lẫn giữa char và code point đều dễ bị che giấu. Cần kiểm thử cả supplementary code point ở đầu, giữa và cuối chuỗi.

## 24. Một ví dụ lỗi nghiệp vụ và cách sửa

Giả sử service cắt tên hiển thị tối đa 2 code points:

~~~java
// Sai: maxlength được hiểu là UTF-16 char count.
String unsafe = displayName.substring(
    0, Math.min(2, displayName.length())
);
~~~

Với `A🚀B`, đoạn code trả `A` và một high surrogate đơn lẻ, khiến dữ liệu xuất ra không well-formed.

Cách sửa:

~~~java
int total = UnicodeCapstone.codePointLength(displayName);
int count = Math.min(2, total);

String safe = UnicodeCapstone.sliceByCodePoints(
    displayName, 0, count
);
~~~

Đoạn sửa bảo vệ cặp surrogate và không truy cập ngoài range. Nếu giới hạn UX là hai grapheme clusters, cần thay `sliceByCodePoints` bằng cơ chế grapheme segmentation phù hợp, không chỉ đổi tên method.

## 25. Những sai lầm phổ biến

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| `length()` = số code point | Đếm sai khi có supplementary | Dùng `codePointCount` |
| `charAt(i)` luôn trả ký tự hoàn chỉnh | Nhận một nửa surrogate pair | Dùng `codePointAt` với chỉ số UTF-16 đúng |
| Increment `i++` cho mọi code point | Bước vào low surrogate | Tăng bằng `Character.charCount` |
| Dùng code point index trực tiếp trong substring | Cắt sai ranh giới | Dùng `offsetByCodePoints` |
| `isValidCodePoint` là scalar validator | Cho phép surrogate value | Loại bỏ U+D800–U+DFFF |
| `codePointCount` tự phát hiện malformed UTF-16 | Lone surrogate không bị báo lỗi | Kiểm tra cặp surrogate riêng |
| Nghĩ code point count là grapheme count | Cắt giữa combining mark/ZWJ | Dùng grapheme segmentation |
| Dùng UTF-16 length để giới hạn byte | Vượt byte limit của transport | Encode và đếm byte |
| Encoder mặc định tự báo mọi lỗi | Có thể âm thầm thay thế dữ liệu lỗi | Cấu hình `CodingErrorAction.REPORT` |
| Dùng method chỉ có từ Java 8 trong ví dụ Java 5 | Không biên dịch được khi target Java 5 | Dùng Java 5 code point APIs |
| Normalize không có policy | Thay đổi dữ liệu/số code point ngoài dự kiến | Normalize có hợp đồng riêng |
| Chỉ test ASCII | Không phát hiện cắt surrogate | Test supplementary và malformed input |

## 26. Bài tập mở rộng

**Bài A — Giới hạn chính xác:** Viết hàm nhận chuỗi hợp lệ và số code point tối đa. Nếu chuỗi dài hơn, trả prefix với số code point tối đa; nếu ngắn hơn, giữ nguyên. Không làm đứt surrogate pair.

**Bài B — Tìm code point:** Viết hàm trả UTF-16 index của lần xuất hiện đầu của một code point cho trước. Không dùng `String.indexOf(char)` để tìm supplementary code point; validate scalar và duyệt theo code point.

**Bài C — Round-trip:** Cho đầu vào `"🚀𝄞"`, chuyển sang `int[]` rồi tạo String lại. Kiểm tra `equals` và code point count.

**Bài D — Input lỗi:** Viết test tạo hai high surrogate liên tiếp. Xác minh validator trả false và hàm slice ném `IllegalArgumentException`.

**Bài E — UX:** Xây dựng ví dụ có combining accent hoặc emoji ZWJ và chứng minh việc cắt theo code point có thể cắt hỏng một grapheme cluster. Nêu thêm thư viện/chiến lược segmentation cần thiết cho yêu cầu sản phẩm thật.

### Gợi ý đáp án

- A: tính tổng bằng `codePointLength`, dùng `Math.min` rồi gọi `sliceByCodePoints(text, 0, count)`.
- B: dùng UTF-16 index tăng bằng `charCount`, so sánh `text.codePointAt(index)` với code point đích.
- C: dùng `codePoints` và `fromCodePoints`; hai supplementary code point chiếm bốn UTF-16 units.
- D: dùng `String.valueOf((char) 0xD83D) + String.valueOf((char) 0xD83D)`.
- E: lựa chọn segmentation phải theo Unicode grapheme cluster specification và version hỗ trợ; không thể giải quyết chỉ với `codePointCount`.

## 27. Checklist hoàn thành capstone

- [ ] Giải thích vì sao `A🚀B` có `length() == 4` nhưng có 3 code points.
- [ ] Nêu đúng UTF-16 surrogate pair của U+1F680.
- [ ] Dùng vòng lặp `codePointAt` + `charCount`.
- [ ] Viết slicing bằng `offsetByCodePoints`.
- [ ] Xử lý đúng empty range, negative index và out-of-bounds.
- [ ] Phát hiện lone high/low surrogate.
- [ ] Phân biệt `isValidCodePoint` với Unicode scalar validation.
- [ ] Tạo chuỗi bằng `appendCodePoint`.
- [ ] Xác minh UTF-8 byte count và strict error policy.
- [ ] Giải thích khác nhau giữa code point và grapheme cluster.
- [ ] Có test cho supplementary ở đầu, giữa và cuối chuỗi.
- [ ] Không dùng API có từ Java 8+ trong code bắt buộc tương thích Java 5.

## 28. Tổng kết và ứng dụng thực tế

**Đơn vị `char` trong Java là UTF-16 code unit, không phải luôn là một Unicode code point.** Ký tự ngoài BMP cần hai `char`. Khi xây dựng chức năng xử lý Unicode từ Java 5 đến Java hiện đại, cần sử dụng `codePointAt`, `Character.charCount`, `codePointCount` và `offsetByCodePoints` đúng ngữ cảnh.

Một hệ thống nhận input thực tế nên tách bốn chính sách: UTF-16 well-formedness, code point/range logic, Unicode normalization nếu có, và grapheme segmentation nếu liên quan UI. Đừng thay thế bất kỳ chính sách nào bằng `String.length()` hoặc `charAt()` một cách máy móc.

Lời giải capstone trình bày một tiện ích chỉ dùng API còn hữu ích: không cắt surrogate pair, không đưa surrogate scalar vào đầu ra và phân biệt byte length với code point count. Với sản phẩm quốc tế hóa, tiếp tục kiểm tra Unicode version, security policy và hỗ trợ grapheme clusters của runtime/thư viện được chọn.

## 29. Tài liệu tham khảo

- [String — Java SE 8 API](https://docs.oracle.com/javase/8/docs/api/java/lang/String.html): `codePointAt`, `codePointCount`, `offsetByCodePoints`.
- [Character — Java SE 8 API](https://docs.oracle.com/javase/8/docs/api/java/lang/Character.html): surrogate utilities, `toChars` và `charCount`.
- [StringBuilder — Java SE 8 API](https://docs.oracle.com/javase/8/docs/api/java/lang/StringBuilder.html): `appendCodePoint`.
- [CharsetEncoder — Java SE 8 API](https://docs.oracle.com/javase/8/docs/api/java/nio/charset/CharsetEncoder.html): xử lý malformed input.
- [Unicode Standard — Character Encoding](https://www.unicode.org/versions/latest/): code point, surrogate và normalization theo phiên bản Unicode.
- [Unicode UAX #29 — Text Segmentation](https://www.unicode.org/reports/tr29/): grapheme cluster boundaries.
