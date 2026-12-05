# reverse và các ký tự biểu diễn bằng cặp surrogate

## 1. Vì sao reverse cần hiểu Unicode?

Trong Java, String và StringBuilder lưu văn bản theo UTF-16. Một phần tử char là một code unit 16 bit, không nhất thiết là một ký tự Unicode hoàn chỉnh. Các ký tự trong Basic Multilingual Plane thường dùng một char; ký tự ngoài vùng này được biểu diễn bằng hai char gọi là surrogate pair.

Khi gọi `StringBuilder.reverse()`, mục tiêu thường là đảo thứ tự ký tự. Nếu đảo từng char một cách ngây thơ, một surrogate pair có thể bị đảo thành low-surrogate đứng trước high-surrogate và không còn biểu diễn đúng code point ban đầu.

Java đã xử lý trường hợp này trong hợp đồng của `StringBuilder.reverse()`: surrogate pair hợp lệ được xem như một đơn vị khi đảo. Tuy nhiên, điều đó chưa đồng nghĩa với việc đảo đúng các ký tự mà người dùng nhìn thấy trên màn hình. Unicode còn có combining mark, variation selector, emoji modifier và chuỗi emoji nối bằng ZWJ.

Cần phân biệt ba cấp độ:

- UTF-16 code unit: đơn vị char 16 bit mà StringBuilder lưu trữ.
- Unicode code point: giá trị mã Unicode; có thể chiếm một hoặc hai code unit.
- Grapheme cluster: đơn vị văn bản mà người dùng thường cảm nhận như một ký tự hiển thị.

## 2. StringBuilder lưu chuỗi bằng UTF-16 code unit

Kiểu `char` của Java có độ rộng 16 bit. Phần lớn ký tự thông dụng nằm trong vùng U+0000 đến U+FFFF và có thể biểu diễn bằng một char. Các code point từ U+10000 đến U+10FFFF cần hai code unit:

- High surrogate nằm trong khoảng U+D800 đến U+DBFF.
- Low surrogate nằm trong khoảng U+DC00 đến U+DFFF.
- Một high surrogate đứng ngay trước một low surrogate tạo thành surrogate pair.
- Cặp này biểu diễn một code point bổ sung ngoài Basic Multilingual Plane.

Ví dụ code point U+1F600 được biểu diễn bằng cặp `\uD83D\uDE00`:

~~~java
String text = "\uD83D\uDE00";

System.out.println(text.length()); // 2 UTF-16 code units
System.out.println(text.codePointCount(0, text.length())); // 1 code point
~~~

Vì vậy, `length()` trả số code unit, không phải số code point hay số ký tự hiển thị.

## 3. Surrogate pair được tạo và nhận diện thế nào?

Có thể dùng các API trong Character để nhận diện surrogate:

~~~java
char high = '\uD83D';
char low = '\uDE00';

System.out.println(Character.isHighSurrogate(high)); // true
System.out.println(Character.isLowSurrogate(low));   // true
System.out.println(Character.isSurrogatePair(high, low)); // true

int codePoint = Character.toCodePoint(high, low);
System.out.printf("U+%X%n", codePoint); // U+1F600
~~~

Một cặp chỉ hợp lệ khi high surrogate đứng trước low surrogate. Hai char surrogate đứng riêng lẻ không tự tạo thành một code point bổ sung.

Java String có thể chứa code unit surrogate đơn lẻ vì kiểu chuỗi không tự xác thực mọi dữ liệu UTF-16. Nếu hệ thống yêu cầu văn bản Unicode well-formed, cần kiểm tra hoặc từ chối chuỗi lỗi ở ranh giới nhận dữ liệu; không dùng reverse để sửa dữ liệu sai.

## 4. reverse() đảo thứ tự và trả lại chính StringBuilder

`StringBuilder.reverse()` thay đổi nội dung của chính builder rồi trả về cùng đối tượng. Nó không tạo một StringBuilder mới.

~~~java
StringBuilder builder = new StringBuilder("abcdef");
StringBuilder returned = builder.reverse();

System.out.println(builder);          // fedcba
System.out.println(returned == builder); // true
~~~

Nếu cần giữ nguyên chuỗi ban đầu, tạo builder từ chuỗi đó:

~~~java
String original = "Java";
String reversed = new StringBuilder(original).reverse().toString();

System.out.println(original); // Java
System.out.println(reversed); // avaJ
~~~

Đây là thao tác mutable. Mọi tham chiếu khác đang trỏ tới cùng StringBuilder sẽ quan sát nội dung đã bị đảo sau lời gọi.

## 5. reverse() bảo toàn thứ tự bên trong surrogate pair

Hợp đồng của `StringBuilder.reverse()` quy định rằng surrogate pair được xem như một ký tự đơn trong thao tác đảo. Thứ tự high-surrogate rồi low-surrogate bên trong một cặp hợp lệ không bị đảo ngược.

~~~java
String original = "A\uD83D\uDE00B";
String reversed = new StringBuilder(original).reverse().toString();

System.out.println(reversed); // B😀A
~~~

Chuỗi ban đầu gồm:

~~~text
A | high-surrogate + low-surrogate | B
~~~

Sau khi đảo, thứ tự các phần tử văn bản là:

~~~text
B | high-surrogate + low-surrogate | A
~~~

Kết quả vẫn chứa đúng code point U+1F600. Nếu chỉ đảo từng char, cặp surrogate sẽ bị tách và ký tự bổ sung không còn được biểu diễn đúng.

## 6. Độ dài và số code point sau reverse

Đảo chuỗi không thêm hoặc xóa code unit. Vì các surrogate pair hợp lệ vẫn được giữ nguyên bên trong cặp, với input UTF-16 well-formed, số code point cũng không thay đổi.

~~~java
String text = "A\uD83D\uDE00B";
String reversed = new StringBuilder(text).reverse().toString();

System.out.println(text.length()); // 4
System.out.println(reversed.length()); // 4

System.out.println(text.codePointCount(0, text.length())); // 3
System.out.println(reversed.codePointCount(0, reversed.length())); // 3
~~~

Hai con số đo những đơn vị khác nhau:

- length: số UTF-16 code unit.
- codePointCount: số Unicode code point trong đoạn được chỉ định.

Không dùng length để kết luận có bao nhiêu ký tự Unicode nếu chuỗi có thể chứa code point ngoài BMP.

## 7. Duyệt code point thay vì duyệt char

Nếu thuật toán cần xử lý từng code point, dùng `codePointAt(int)` và `Character.charCount(int)` thay vì giả định mỗi char là một ký tự.

~~~java
String text = "A\uD83D\uDE00B";

for (int offset = 0; offset < text.length();) {
    int codePoint = text.codePointAt(offset);
    System.out.printf("U+%X%n", codePoint);
    offset += Character.charCount(codePoint);
}
~~~

Với ký tự BMP, `Character.charCount(codePoint)` trả 1. Với code point bổ sung, nó trả 2.

Các API code point giúp tránh cắt đôi surrogate pair khi duyệt. Tuy nhiên, chúng vẫn xử lý ở mức code point, chưa nhận biết một grapheme cluster có thể gồm nhiều code point.

## 8. Tự đảo theo code point khi cần thuật toán tường minh

Với chuỗi well-formed UTF-16, `StringBuilder.reverse()` đã bảo toàn surrogate pair và đảo thứ tự code point. Vì vậy, không cần tự viết hàm riêng cho nhu cầu đảo code point thông thường.

Nếu thuật toán cần lưu hoặc biến đổi danh sách code point trước khi dựng chuỗi, có thể làm rõ từng bước:

~~~java
static String reverseCodePoints(String text) {
    int count = text.codePointCount(0, text.length());
    int[] codePoints = new int[count];

    int offset = 0;
    for (int i = 0; i < count; i++) {
        int codePoint = text.codePointAt(offset);
        codePoints[i] = codePoint;
        offset += Character.charCount(codePoint);
    }

    StringBuilder result = new StringBuilder(text.length());
    for (int i = codePoints.length - 1; i >= 0; i--) {
        result.appendCodePoint(codePoints[i]);
    }
    return result.toString();
}
~~~

`appendCodePoint(int)` thêm một code point vào builder, tự tạo một char hoặc surrogate pair tùy giá trị. Ví dụ này đảo code point; nó không giữ các grapheme cluster gồm nhiều code point.

## 9. Code point không đồng nghĩa ký tự hiển thị

Một ký tự người dùng nhìn thấy có thể được tạo bởi nhiều code point. Ví dụ chữ e có dấu sắc có thể được biểu diễn bằng:

- U+00E9: một code point dựng sẵn.
- U+0065 theo sau bởi U+0301: chữ e và combining acute accent.

Hai biểu diễn có thể trông giống nhau nhưng cấu trúc code point khác nhau.

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.codePointCount(0, composed.length())); // 1
System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
~~~

Nếu đảo theo code point, chuỗi decomposed trở thành combining mark đứng trước chữ e. Kết quả có thể hiển thị khác hoặc dấu không còn gắn với chữ như mong muốn.

`StringBuilder.reverse()` bảo toàn surrogate pair, nhưng không bảo toàn quan hệ giữa base character và combining mark.

## 10. Grapheme cluster là đơn vị người dùng thường cảm nhận

Grapheme cluster là một chuỗi code point được xem như một đơn vị ký tự trong thao tác văn bản. Một cluster có thể gồm:

- Base character cộng combining mark.
- Emoji cộng variation selector.
- Emoji cộng skin-tone modifier.
- Nhiều emoji nối bằng zero-width joiner (ZWJ).
- Cặp regional indicator dùng để biểu diễn cờ.

Vì vậy, một chuỗi có thể có số code point lớn hơn số grapheme cluster. Đảo theo code point có thể làm thay đổi hoặc phá vỡ một cluster.

Nếu yêu cầu sản phẩm là “đảo các ký tự người dùng nhìn thấy”, cần xác định rõ định nghĩa character boundary và xử lý theo grapheme cluster, thay vì chỉ dùng reverse().

## 11. Combining mark có thể bị tách khỏi ký tự cơ sở

Ví dụ chuỗi decomposed `e + U+0301`:

~~~java
String text = "e\u0301";
String reversed = new StringBuilder(text).reverse().toString();

System.out.println(text.codePointCount(0, text.length())); // 2
System.out.println(reversed.codePointAt(0)); // U+0301
~~~

Sau reverse, combining mark đứng trước base character. Đây không phải lỗi bảo toàn surrogate pair; hai code point đều là BMP và không tạo surrogate pair.

Nếu cần đảo theo grapheme cluster, phải coi cả `e\u0301` là một phần tử rồi đảo vị trí của cluster đó với các cluster khác.

## 12. Emoji modifier và variation selector cũng tạo cluster

Emoji có thể đi kèm modifier hoặc variation selector. Ví dụ biểu tượng thumbs-up có skin-tone modifier được biểu diễn bằng hai code point bổ sung:

~~~java
String thumbsUpWithTone = "\uD83D\uDC4D\uD83C\uDFFD";
String reversed = new StringBuilder(thumbsUpWithTone).reverse().toString();
~~~

StringBuilder giữ từng surrogate pair hợp lệ, nhưng đảo thứ tự hai code point. Modifier có thể bị đặt trước emoji cơ sở, làm kết quả không còn biểu diễn cluster như ban đầu.

Variation selector cũng có vai trò chọn cách hiển thị của ký tự đứng trước. Đảo code point riêng lẻ có thể tách selector khỏi base character.

Không diễn giải “surrogate-safe” thành “emoji-safe”. Đó là hai mức bảo đảm khác nhau.

## 13. Chuỗi emoji ZWJ và cờ

Một emoji gia đình có thể gồm nhiều code point emoji được nối bằng U+200D (zero-width joiner). Khi đảo theo code point, thứ tự các thành phần và ZWJ thay đổi, nên chuỗi có thể không còn được render thành cùng một emoji.

Cờ quốc gia thường được biểu diễn bằng một cặp regional indicator. Đảo thứ tự hai indicator có thể tạo ra cờ khác hoặc chuỗi không được render như mong muốn.

Ví dụ cấu trúc minh họa:

~~~text
Emoji ZWJ:  emoji-A + ZWJ + emoji-B
Cờ:         regional-indicator-A + regional-indicator-B
~~~

`StringBuilder.reverse()` không hiểu ngữ nghĩa của ZWJ hay quy tắc ghép regional indicator. Nó chỉ giữ surrogate pair hợp lệ và đảo thứ tự các đơn vị code point tương ứng.

## 14. BreakIterator để duyệt ranh giới ký tự

Java cung cấp `BreakIterator` trong `java.text` để tìm ranh giới văn bản. Character instance có thể được dùng để lấy các đoạn theo character boundary:

~~~java
import java.text.BreakIterator;
import java.util.ArrayList;
import java.util.List;

static List<String> splitAtCharacterBoundaries(String text) {
    BreakIterator iterator = BreakIterator.getCharacterInstance();
    iterator.setText(text);

    List<String> parts = new ArrayList<String>();
    int start = iterator.first();

    for (int end = iterator.next();
         end != BreakIterator.DONE;
         start = end, end = iterator.next()) {
        parts.add(text.substring(start, end));
    }

    return parts;
}
~~~

Sau khi có danh sách segment, có thể đảo thứ tự segment rồi nối lại. Cách này hướng tới ranh giới ký tự theo dữ liệu Unicode và locale mà BreakIterator hỗ trợ.

Tuy nhiên, hành vi phân đoạn phụ thuộc phiên bản JDK và dữ liệu Unicode được runtime sử dụng. Nếu yêu cầu sản phẩm bao gồm đầy đủ extended grapheme cluster mới nhất, đặc biệt với emoji ZWJ, cần kiểm thử trên JDK mục tiêu hoặc dùng thư viện có hỗ trợ Unicode grapheme segmentation đầy đủ như ICU4J.

## 15. Đảo theo các segment do BreakIterator cung cấp

Ví dụ nối các segment theo thứ tự ngược:

~~~java
static String reverseCharacterSegments(String text) {
    List<String> parts = splitAtCharacterBoundaries(text);
    StringBuilder result = new StringBuilder(text.length());

    for (int i = parts.size() - 1; i >= 0; i--) {
        result.append(parts.get(i));
    }

    return result.toString();
}
~~~

Đây là ví dụ minh họa cách đảo các đoạn mà BreakIterator xác định. Tên hàm cố ý dùng “character segments” để không hứa rằng mọi JDK đều xử lý hoàn hảo mọi extended grapheme cluster theo Unicode mới nhất.

Với nội dung người dùng, cần kiểm thử combining mark, variation selector, skin-tone modifier, flag, ZWJ family và ngôn ngữ có dấu. Nếu semantics chính xác là extended grapheme cluster, hãy chọn implementation và phiên bản Unicode phù hợp với yêu cầu.

## 16. Normalization không thay thế grapheme segmentation

Unicode normalization có thể biểu diễn một số chuỗi tương đương bằng dạng composed hoặc decomposed. Nó hữu ích khi so sánh hoặc chuẩn hóa dữ liệu văn bản theo quy tắc ứng dụng.

Nhưng normalization không biến mọi grapheme cluster thành một code point và không thay thế việc tìm ranh giới cluster. Emoji ZWJ, modifier và nhiều tổ hợp khác vẫn có thể chứa nhiều code point sau normalization.

Không nên normalize trước rồi giả định `StringBuilder.reverse()` sẽ đảo đúng mọi ký tự hiển thị. Hai việc giải quyết hai vấn đề khác nhau:

- Normalization chuẩn hóa cách biểu diễn một số chuỗi tương đương.
- Grapheme segmentation xác định đơn vị văn bản cần giữ nguyên khi thao tác.

## 17. Xử lý surrogate đơn lẻ và dữ liệu UTF-16 không hợp lệ

Java String có thể chứa high surrogate hoặc low surrogate không ghép cặp. Các chuỗi như vậy có thể xuất hiện khi dữ liệu đầu vào bị cắt giữa cặp, bị giải mã sai hoặc được tạo từ code unit tùy ý.

`StringBuilder.reverse()` không phải validator UTF-16 và không phải công cụ sửa dữ liệu lỗi. Hợp đồng bảo toàn surrogate pair áp dụng cho các cặp hợp lệ; không dựa vào reverse để chuẩn hóa hoặc khôi phục chuỗi malformed.

Nếu hợp đồng dữ liệu yêu cầu well-formed UTF-16, có thể duyệt code unit và xác minh mỗi high surrogate được theo sau bởi low surrogate, đồng thời không có low surrogate đứng riêng:

~~~java
static boolean isWellFormedUtf16(String text) {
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
~~~

Chỉ thêm validation này khi hệ thống có yêu cầu rõ ràng về well-formed UTF-16. Một số tầng xử lý có thể cần giữ nguyên code unit đầu vào để phục vụ chẩn đoán thay vì tự ý thay thế.

## 18. Không dùng charAt để đảo từng đơn vị Unicode

Cách đảo thủ công sau đây không an toàn với code point ngoài BMP:

~~~java
static String reverseCharsIncorrectly(String text) {
    StringBuilder result = new StringBuilder(text.length());
    for (int i = text.length() - 1; i >= 0; i--) {
        result.append(text.charAt(i));
    }
    return result.toString();
}
~~~

Vòng lặp đảo từng UTF-16 code unit. Nếu gặp surrogate pair, low surrogate sẽ đứng trước high surrogate. Kết quả có thể chứa cặp sai thứ tự.

Nếu mục tiêu là đảo code point, dùng `new StringBuilder(text).reverse()` cho chuỗi well-formed UTF-16 hoặc triển khai thuật toán code point rõ ràng. Nếu mục tiêu là đảo grapheme cluster, dùng segmentation theo ranh giới ký tự phù hợp.

## 19. reverse() thay đổi builder, không thread-safe

StringBuilder là mutable và không đồng bộ hóa nội bộ cho truy cập đồng thời. Nếu nhiều thread cùng đọc hoặc sửa một builder, ứng dụng phải tự bảo vệ bằng ownership riêng hoặc synchronization.

~~~java
StringBuilder shared = new StringBuilder("A\uD83D\uDE00B");

// Không để một thread reverse trong khi thread khác đọc/sửa cùng builder.
synchronized (shared) {
    shared.reverse();
}
~~~

Trong thiết kế thông thường, tốt hơn là không chia sẻ builder mutable giữa các thread. Tạo builder cục bộ cho mỗi thao tác, rồi chuyển kết quả thành String immutable khi cần chia sẻ.

Nếu cần giữ bản gốc, tạo builder mới từ String. Không giữ alias tới cùng builder rồi giả định reverse chỉ ảnh hưởng biến tham chiếu đang gọi.

## 20. Kiểm thử reverse ở đúng cấp độ Unicode

Một bộ kiểm thử tốt nên bao gồm nhiều loại dữ liệu:

| Dữ liệu | Điều cần xác minh |
| --- | --- |
| ASCII | Thứ tự ký tự đơn giản |
| BMP có dấu | Code point đơn lẻ |
| Supplementary code point | Surrogate pair vẫn đúng thứ tự high-low |
| Combining sequence | Base và combining mark có thể bị tách nếu đảo code point |
| Emoji modifier | Modifier có thể tách khỏi emoji cơ sở |
| Variation selector | Selector có thể rời khỏi ký tự đứng trước |
| ZWJ sequence | Chuỗi nhiều emoji không được bảo toàn như một cluster |
| Regional indicator pair | Thứ tự code point có thể đổi nghĩa cờ |
| Unpaired surrogate | Validation phải phát hiện nếu dữ liệu yêu cầu well-formed UTF-16 |

Có thể kiểm tra số code point và tính hợp lệ surrogate trước/sau reverse. Với yêu cầu hiển thị, cần thêm kiểm thử bằng font, renderer và JDK thực tế vì cách hiển thị cũng phụ thuộc môi trường.

## 21. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Nghĩ char là một ký tự Unicode hoàn chỉnh | Cắt đôi code point ngoài BMP | Dùng codePointAt và Character.charCount |
| Đảo từng char bằng charAt | Đảo ngược surrogate pair | Dùng StringBuilder.reverse hoặc thuật toán code point |
| Nghĩ reverse bảo toàn mọi ký tự nhìn thấy | Combining mark/emoji cluster có thể bị tách | Phân biệt code point với grapheme cluster |
| Nghĩ surrogate-safe đồng nghĩa emoji-safe | ZWJ/modifier/flag có thể đổi nghĩa | Dùng grapheme segmentation phù hợp |
| Dùng length làm số ký tự | Đếm code unit thay vì code point/cluster | Dùng codePointCount hoặc grapheme iterator |
| Dùng codePointCount để đếm ký tự hiển thị | Một cluster có thể gồm nhiều code point | Dùng character boundary segmentation |
| Nghĩ normalization giải quyết reverse | Normalization không thay thế segmentation | Tách normalization và grapheme handling |
| Dùng reverse để sửa malformed UTF-16 | Dữ liệu lỗi không được xác thực | Validate well-formed UTF-16 ở ranh giới input |
| Chia sẻ StringBuilder cho nhiều thread | Race khi reverse và đọc/ghi đồng thời | Builder cục bộ hoặc đồng bộ ngoài |
| Giả định BreakIterator xử lý mọi emoji mới | Kết quả phụ thuộc JDK/Unicode data | Kiểm thử runtime hoặc dùng ICU4J phù hợp |

## 22. Bài tập thực hành

**Bài tập 1 — Đếm code unit và code point.** Tạo chuỗi gồm ASCII, một ký tự BMP có dấu và một emoji ngoài BMP. In length và codePointCount, giải thích sự khác nhau.

**Bài tập 2 — Quan sát surrogate pair.** Dùng chuỗi `A\uD83D\uDE00B`, gọi reverse và in các code unit dưới dạng hex. Xác minh high surrogate vẫn đứng trước low surrogate trong cặp.

**Bài tập 3 — So sánh cách đảo sai.** Viết hàm đảo từng char bằng charAt rồi so sánh với StringBuilder.reverse. Giải thích vì sao hàm đầu phá surrogate pair.

**Bài tập 4 — Đảo code point.** Cài đặt reverseCodePoints bằng codePointAt, charCount và appendCodePoint. So sánh với StringBuilder.reverse trên dữ liệu well-formed UTF-16.

**Bài tập 5 — Combining mark.** Tạo chuỗi `e\u0301`, đảo bằng StringBuilder và quan sát code point đầu tiên của kết quả. Giải thích vì sao surrogate pair không liên quan trong trường hợp này.

**Bài tập 6 — Emoji sequence.** Thử emoji có skin-tone modifier, variation selector, ZWJ family và flag. Ghi nhận reverse theo code point làm thay đổi cluster như thế nào.

**Bài tập 7 — BreakIterator.** Tách chuỗi theo character boundaries, đảo danh sách segment rồi nối lại. Kiểm thử trên JDK mục tiêu với combining marks và emoji ZWJ; ghi rõ giới hạn nếu segmentation không đáp ứng extended grapheme cluster.

**Bài tập 8 — Validate UTF-16.** Viết kiểm tra well-formed UTF-16 cho high/low surrogate. Thử chuỗi có high surrogate đơn lẻ và low surrogate đơn lẻ; quyết định chính sách reject hoặc giữ nguyên theo hợp đồng input.

## 23. Ghi nhớ

- StringBuilder lưu chuỗi theo UTF-16 code unit; char không luôn tương đương một Unicode code point.
- Supplementary code point được biểu diễn bằng high surrogate đứng trước low surrogate.
- StringBuilder.reverse() đảo thứ tự nội dung nhưng giữ thứ tự bên trong surrogate pair hợp lệ.
- length() đếm code unit; codePointCount() đếm code point; hai số có thể khác nhau.
- codePointAt(), Character.charCount() và appendCodePoint() hỗ trợ xử lý ở mức code point.
- Code point vẫn không đồng nghĩa grapheme cluster; combining mark, variation selector, emoji modifier, ZWJ và regional indicator có thể tạo một ký tự hiển thị gồm nhiều code point.
- reverse() không bảo toàn mọi grapheme cluster và không phải thao tác đảo văn bản theo cảm nhận người dùng.
- BreakIterator có thể hỗ trợ tìm character boundaries; cần kiểm thử theo JDK/Unicode data, hoặc dùng ICU4J khi cần extended grapheme cluster đầy đủ.
- Normalization không thay thế grapheme segmentation; reverse cũng không xác thực hay sửa malformed UTF-16.
- StringBuilder mutable và không thread-safe; dùng builder riêng hoặc đồng bộ nếu chia sẻ.

