# Phân biệt xử lý code point với phân đoạn ký tự người dùng nhìn thấy

## 1. Hai câu hỏi khác nhau khi xử lý văn bản

Khi xử lý Unicode, cần xác định thuật toán đang làm việc với **giá trị mã Unicode** hay với **đơn vị văn bản mà người dùng cảm nhận như một ký tự**.

- Xử lý code point trả lời câu hỏi: chuỗi chứa những giá trị mã Unicode nào?
- Grapheme segmentation trả lời câu hỏi: các ranh giới ký tự mà người dùng thường cảm nhận nằm ở đâu?

Hai mục tiêu không tương đương. Một emoji có thể gồm nhiều code point nhưng hiển thị như một ký tự. Một chữ có dấu có thể được lưu bằng một code point dựng sẵn hoặc bằng chữ cơ sở cộng combining mark.

Trong Java, các API `Character`, `String.codePointAt`, `codePointCount` và `Character.charCount` hỗ trợ xử lý code point. `BreakIterator` và các thư viện Unicode chuyên dụng hỗ trợ tìm ranh giới văn bản. Chọn đúng cấp độ giúp tránh cắt đôi surrogate pair, tách dấu khỏi chữ hoặc phá chuỗi emoji khi cắt, đảo hay đặt con trỏ.

## 2. UTF-16 code unit, code point và grapheme cluster

Ba đơn vị cần phân biệt:

| Đơn vị | Ý nghĩa | Java thường dùng |
| --- | --- | --- |
| UTF-16 code unit | Một đơn vị 16 bit trong chuỗi | `char`, chỉ số `String` |
| Unicode code point | Một giá trị mã từ U+0000 đến U+10FFFF | `int`, `codePointAt` |
| Grapheme cluster | Một chuỗi code point được phân đoạn như một đơn vị ký tự | `BreakIterator`, ICU4J, regex `\X` trên JDK phù hợp |

Một code point BMP thường chiếm một code unit. Một code point supplementary cần hai code unit là high surrogate và low surrogate. Một grapheme cluster có thể gồm một hoặc nhiều code point, và do đó có thể chiếm một hoặc nhiều code unit.

Không có phép chuyển đổi một-một giữa ba đơn vị này. `String.length()` đếm code unit; `codePointCount()` đếm code point; số grapheme cluster cần được tính bằng bộ phân đoạn ranh giới ký tự.

## 3. Code point là giá trị mã, không phải glyph

Unicode code point định danh một ký tự hoặc thành phần văn bản trong chuẩn Unicode. Nó không trực tiếp quy định hình dạng pixel mà người dùng nhìn thấy.

Cách hiển thị còn phụ thuộc:

- Font có glyph tương ứng hay không.
- Text shaping engine và quy tắc script.
- Kết hợp dấu, ligature và contextual shaping.
- Renderer, nền tảng và cấu hình ngôn ngữ.
- Emoji presentation và khả năng hỗ trợ của môi trường.

Một grapheme cluster có thể được dựng bằng nhiều glyph; ngược lại, nhiều ký tự có thể được font kết hợp thành một ligature. Vì vậy, “một code point”, “một grapheme cluster” và “một glyph” là ba khái niệm riêng.

Khi yêu cầu sản phẩm nói “giới hạn 20 ký tự”, cần xác định đó là 20 code point, 20 grapheme cluster hay 20 đơn vị khác như byte. Không tự suy diễn từ từ “character”.

## 4. Duyệt code point bằng codePointAt và charCount

Các API code point có từ Java 5. Khi duyệt String theo code point, chỉ số vẫn là UTF-16 offset; sau khi đọc code point, tăng offset bằng `Character.charCount`.

~~~java
String text = "A\uD83D\uDE00B";

for (int offset = 0; offset < text.length();) {
    int codePoint = text.codePointAt(offset);

    System.out.printf("U+%04X%n", codePoint);

    offset += Character.charCount(codePoint);
}
~~~

Với chuỗi trên, vòng lặp đọc ba code point: U+0041, U+1F600 và U+0042. Offset tiến lần lượt 1, 2 rồi 1 code unit.

Các phương thức code point của String vẫn làm việc trên UTF-16. Nếu chuỗi chứa surrogate đơn lẻ, `codePointAt` có thể trả chính giá trị surrogate đó như một int; `codePointCount` cũng tính code unit đơn lẻ này như một phần tử. Nếu hợp đồng yêu cầu văn bản well-formed, hãy xác thực surrogate pair riêng trước khi áp dụng thuật toán.

Cách duyệt này tránh chia đôi surrogate pair hợp lệ. Nó chưa xác định combining mark hoặc emoji modifier có thuộc cùng một grapheme cluster hay không.

## 5. Đếm code point không phải đếm ký tự hiển thị

`String.codePointCount(beginIndex, endIndex)` đếm số code point trong một đoạn UTF-16. Ví dụ:

~~~java
String supplementary = "\uD83D\uDE00";
String decomposed = "e\u0301";

System.out.println(supplementary.length()); // 2 code units
System.out.println(supplementary.codePointCount(
        0, supplementary.length()));        // 1 code point

System.out.println(decomposed.length());    // 2 code units
System.out.println(decomposed.codePointCount(
        0, decomposed.length()));            // 2 code points
~~~

Hai chuỗi đều có length bằng 2, nhưng cấu trúc khác nhau:

- Emoji supplementary là một code point dùng hai code unit.
- Chữ e cộng combining acute accent là hai code point BMP.

Chuỗi thứ hai thường được hiển thị như một grapheme cluster. Do đó, codePointCount không thể thay cho phép đếm ký tự người dùng nhìn thấy.

## 6. Grapheme cluster và quy tắc phân đoạn Unicode

Unicode Standard Annex #29 định nghĩa các quy tắc ranh giới văn bản, trong đó có Extended Grapheme Cluster (EGC). EGC được thiết kế để gần với đơn vị ký tự mà người dùng cảm nhận trong nhiều thao tác văn bản.

Các quy tắc xét những thuộc tính Unicode và ngữ cảnh lân cận, chẳng hạn:

- Kết hợp base character với combining mark.
- Một số tổ hợp Hangul Jamo.
- Regional indicator tạo thành cặp cờ.
- Emoji modifier gắn với emoji cơ sở.
- Emoji nối bằng Zero Width Joiner (ZWJ).
- Một số quy tắc đối với control character và CR/LF.
- Các quy tắc chữ viết phức tạp được bổ sung, điều chỉnh qua phiên bản Unicode.

EGC là quy tắc phân đoạn văn bản, không phải phép nhận diện glyph hay bảo đảm mọi người dùng cảm nhận mọi chuỗi giống nhau trong mọi ngữ cảnh.

## 7. Combining mark: một ký tự nhìn thấy có thể gồm hai code point

Chữ é có thể được biểu diễn theo hai cách Unicode:

- NFC dạng dựng sẵn: U+00E9.
- Dạng phân rã: U+0065 theo sau U+0301 (combining acute accent).

~~~java
String composed = "\u00E9";
String decomposed = "e\u0301";

System.out.println(composed.codePointCount(0, composed.length()));   // 1
System.out.println(decomposed.codePointCount(0, decomposed.length())); // 2
~~~

Hai chuỗi có thể nhìn giống nhau nhưng số code point khác nhau. Nếu cắt chuỗi phân rã sau chữ e, combining mark có thể bị bỏ lại hoặc gắn sai vị trí.

Một thao tác theo grapheme cluster giữ base character và combining mark trong cùng segment. Nếu nghiệp vụ yêu cầu so sánh hoặc lưu trữ chuẩn hóa, normalization là vấn đề riêng và cần được quy định rõ.

## 8. Emoji có thể gồm nhiều code point

Nhiều emoji không phải một code point đơn. Ví dụ:

- Emoji với skin-tone modifier.
- Emoji có variation selector để chọn presentation.
- Emoji nghề nghiệp hoặc gia đình nối bằng ZWJ.
- Cờ tạo từ hai regional indicator.
- Keycap sequence gồm ký tự, variation selector và combining enclosing keycap.

Vì vậy, duyệt code point có thể trả về nhiều giá trị cho một grapheme cluster. Cắt sau code point đầu tiên có thể để lại modifier hoặc selector không có thành phần cơ sở.

Không hard-code một số lượng code point cố định cho emoji. Các chuỗi emoji và quy tắc phân đoạn được mở rộng theo phiên bản Unicode.

## 9. Hangul và các script có quy tắc kết hợp

Một grapheme cluster không chỉ là base character cộng combining accent. Hangul có thể được biểu diễn bằng các Jamo L, V và T kết hợp thành một âm tiết. Một số script khác có dấu phụ, spacing mark hoặc conjunct cần được phân đoạn theo quy tắc Unicode.

Nếu chỉ gom các combining mark theo một quy tắc đơn giản, ứng dụng có thể bỏ sót những cấu trúc này.

Dùng implementation grapheme segmentation dựa trên Unicode thay vì tự viết heuristic kiểu “ghép mọi ký tự thuộc combining mark với ký tự trước”. Khi hỗ trợ nhiều ngôn ngữ, kiểm thử bằng dữ liệu đại diện cho các script mà sản phẩm chấp nhận.

## 10. Regional indicator, emoji modifier và ZWJ

Một số trường hợp thường làm thuật toán code point đơn giản thất bại:

~~~text
Cờ:             regional-indicator-A + regional-indicator-B
Emoji có màu da: emoji-base + skin-tone modifier
Emoji ZWJ:      emoji-A + ZWJ + emoji-B
Keycap:         digit + variation-selector + combining-keycap
~~~

Mỗi thành phần có thể là code point riêng, nhưng quy tắc EGC có thể nhóm chúng thành một cluster.

Ví dụ, hai regional indicator thường được nhóm thành một cờ. Chuỗi ZWJ có thể kết hợp nhiều emoji thành một cluster. Việc đảo hoặc cắt giữa các thành phần làm thay đổi ý nghĩa hoặc cách hiển thị.

## 11. BreakIterator trong Java

Java cung cấp `BreakIterator` trong package `java.text` để tìm ranh giới văn bản. `getCharacterInstance` trả về iterator cho character boundary:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

String text = "A\uD83D\uDE00e\u0301";

BreakIterator iterator =
        BreakIterator.getCharacterInstance(Locale.ROOT);
iterator.setText(text);

int start = iterator.first();
for (int end = iterator.next();
     end != BreakIterator.DONE;
     start = end, end = iterator.next()) {
    String segment = text.substring(start, end);
    System.out.println(segment);
}
~~~

Các giá trị start/end là offset UTF-16 trong String. Có thể dùng chúng với `substring(start, end)` để lấy segment mà iterator xác định.

`BreakIterator` là API chuẩn, không yêu cầu thêm dependency. Tuy nhiên, kết quả phân đoạn phụ thuộc phiên bản JDK và dữ liệu Unicode mà runtime sử dụng. Nếu yêu cầu cần bao phủ chính xác extended grapheme cluster của một phiên bản Unicode cụ thể, phải xác minh hành vi runtime hoặc chọn thư viện có hỗ trợ tương ứng. Ví dụ dùng `Locale.ROOT`, có từ Java 6; trên runtime cũ hơn có thể truyền một Locale có sẵn phù hợp.

## 12. Đếm segment bằng BreakIterator

Có thể đếm số segment do iterator trả về bằng cách đếm các ranh giới sau vị trí đầu:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

static int countCharacterSegments(String text) {
    BreakIterator iterator =
            BreakIterator.getCharacterInstance(Locale.ROOT);
    iterator.setText(text);

    int count = 0;
    iterator.first();

    while (iterator.next() != BreakIterator.DONE) {
        count++;
    }

    return count;
}
~~~

Tên hàm dùng “character segments” vì kết quả là các segment theo implementation BreakIterator. Không nên đổi tên thành “đếm chính xác mọi ký tự hiển thị Unicode” nếu chưa xác nhận phiên bản Unicode và semantics cần thiết.

Khi xử lý input người dùng, hãy kiểm thử các chuỗi thực tế của sản phẩm: dấu kết hợp, Hangul, cờ, emoji modifier, ZWJ và các script được hỗ trợ.

## 13. Java regex \X trên JDK 9 trở lên

Java Pattern hỗ trợ `\X` để khớp một Unicode extended grapheme cluster từ JDK 9 trở lên. Đây là lựa chọn gọn khi cần tìm các cluster trong một String:

~~~java
import java.util.regex.Matcher;
import java.util.regex.Pattern;

Pattern grapheme = Pattern.compile("\\X");
Matcher matcher = grapheme.matcher("A\uD83D\uDE00e\u0301");

while (matcher.find()) {
    System.out.println(matcher.group());
}
~~~

`\X` là cú pháp regex của Java Pattern; trong Java string literal phải viết thành `"\\X"`. Nó không phải regex token có trong mọi phiên bản Java, nên phải ghi rõ yêu cầu JDK 9+.

Quy tắc EGC vẫn phụ thuộc phiên bản Unicode được JDK hỗ trợ. Nếu ứng dụng cần đồng nhất segmentation giữa nhiều runtime hoặc cần chọn rõ phiên bản Unicode, cân nhắc ICU4J và quản lý phiên bản dependency.

## 14. Khi nào chọn ICU4J?

ICU4J cung cấp các API Unicode phong phú, trong đó có BreakIterator cho character boundary. Nó hữu ích khi:

- Cần hành vi grapheme segmentation nhất quán giữa các runtime.
- Cần theo một phiên bản Unicode được lựa chọn rõ ràng.
- JDK mục tiêu không đáp ứng đầy đủ các trường hợp emoji hoặc script cần hỗ trợ.
- Ứng dụng đã dùng ICU cho locale, normalization hoặc các thao tác Unicode khác.

Ví dụ sử dụng API ICU4J:

~~~java
import com.ibm.icu.text.BreakIterator;
import com.ibm.icu.util.ULocale;

BreakIterator iterator =
        BreakIterator.getCharacterInstance(ULocale.ROOT);
String text = "A\uD83D\uDE00e\u0301";
iterator.setText(text);

int start = iterator.first();
for (int end = iterator.next();
     end != BreakIterator.DONE;
     start = end, end = iterator.next()) {
    String cluster = text.substring(start, end);
    System.out.println(cluster);
}
~~~

ICU4J là thư viện bên ngoài JDK; cần quản lý dependency và cập nhật phiên bản theo chính sách sản phẩm. Chọn phiên bản ICU có dữ liệu Unicode phù hợp với yêu cầu, rồi kiểm thử trên bộ test Unicode của ứng dụng.

## 15. Offset trả về vẫn là UTF-16 index

Dù phân đoạn theo grapheme cluster, các API String/BreakIterator của Java vẫn làm việc với offset UTF-16. Đây là điểm quan trọng khi nối kết quả segmentation với `substring`, selection hoặc vị trí con trỏ trong một API Java.

Không nhầm:

- Số segment: số grapheme cluster do iterator tìm được.
- Offset start/end: chỉ số UTF-16 trong String.
- Code point index: vị trí tính theo số code point.
- Byte offset: vị trí trong encoding như UTF-8.

Khi một API bên ngoài trả về byte offset hoặc code point index, cần chuyển đổi rõ ràng trước khi dùng với `substring`. Không truyền trực tiếp một code point index vào phương thức yêu cầu UTF-16 index.

## 16. Cắt chuỗi theo giới hạn ký tự người dùng

Nếu yêu cầu là giới hạn N grapheme cluster, không dùng `substring(0, N)` vì N đang được hiểu thành UTF-16 offset. Cũng không dùng `offsetByCodePoints(0, N)` nếu mục tiêu là N cluster.

Có thể dùng BreakIterator để tìm offset kết thúc của cluster thứ N:

~~~java
import java.text.BreakIterator;
import java.util.Locale;

static String takeCharacterSegments(String text, int limit) {
    if (limit < 0) {
        throw new IllegalArgumentException("limit must be non-negative");
    }

    BreakIterator iterator =
            BreakIterator.getCharacterInstance(Locale.ROOT);
    iterator.setText(text);

    int end = iterator.first();
    for (int count = 0; count < limit; count++) {
        int next = iterator.next();
        if (next == BreakIterator.DONE) {
            return text;
        }
        end = next;
    }

    return text.substring(0, end);
}
~~~

Ví dụ này cắt theo segment mà BreakIterator nhận diện. Nếu hợp đồng sản phẩm yêu cầu EGC theo phiên bản Unicode cụ thể, dùng iterator đã được xác nhận đáp ứng yêu cầu đó.

Cũng cần xác định cách xử lý khoảng trắng, newline, ký tự điều khiển và giới hạn byte khi dữ liệu được gửi qua mạng hoặc lưu vào cơ sở dữ liệu.

## 17. Đảo chuỗi theo grapheme cluster

Nếu cần đảo thứ tự các đơn vị người dùng nhìn thấy, hãy phân đoạn trước rồi đảo danh sách segment. Không đảo từng char hoặc từng code point.

~~~java
import java.text.BreakIterator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

static String reverseCharacterSegments(String text) {
    BreakIterator iterator =
            BreakIterator.getCharacterInstance(Locale.ROOT);
    iterator.setText(text);

    List<String> segments = new ArrayList<String>();
    int start = iterator.first();

    for (int end = iterator.next();
         end != BreakIterator.DONE;
         start = end, end = iterator.next()) {
        segments.add(text.substring(start, end));
    }

    StringBuilder result = new StringBuilder(text.length());
    for (int i = segments.size() - 1; i >= 0; i--) {
        result.append(segments.get(i));
    }

    return result.toString();
}
~~~

Đây là ví dụ về thuật toán dựa trên segment. Kết quả đúng đến mức implementation segmentation xác định đúng ranh giới mà sản phẩm cần. Với yêu cầu EGC mới nhất, xác minh JDK hoặc dùng ICU4J.

Đảo grapheme cluster vẫn có thể tạo văn bản không tự nhiên về ngôn ngữ hoặc bố cục. Chỉ dùng khi nghiệp vụ thực sự yêu cầu đảo thứ tự cluster.

## 18. Normalization và segmentation giải quyết hai việc khác nhau

Unicode normalization như NFC/NFD chuẩn hóa một số cách biểu diễn tương đương. Grapheme segmentation xác định ranh giới cluster. Hai bước không thay thế nhau.

Ví dụ, NFC có thể chuyển một chuỗi base-plus-combining mark thành code point dựng sẵn nếu có dạng tương đương. Nhưng không phải mọi cluster đều rút về một code point; emoji ZWJ và nhiều chuỗi khác vẫn gồm nhiều code point.

Nếu hệ thống cần so sánh chuỗi tương đương, hãy định nghĩa normalization policy. Nếu hệ thống cần cắt, đếm hoặc đặt con trỏ theo cluster, hãy dùng segmentation. Một quy trình có thể cần cả hai, nhưng thứ tự và mục tiêu phải rõ ràng.

## 19. Kiểm thử bằng các trường hợp Unicode thực tế

Một bộ test nên bao gồm:

| Nhóm | Ví dụ cấu trúc | Điều cần kiểm tra |
| --- | --- | --- |
| ASCII | `A` | Một code point, một cluster |
| Supplementary | High + low surrogate | Hai code unit, một code point |
| Combining | Base + combining mark | Nhiều code point trong một cluster |
| Hangul | L + V (+ T) Jamo | Quy tắc ghép Hangul |
| Flag | Hai regional indicator | Một cluster cờ |
| Emoji modifier | Emoji base + skin tone | Modifier gắn với base |
| Variation selector | Base + VS16 | Selector ở cùng cluster |
| ZWJ sequence | Emoji + ZWJ + emoji | Một chuỗi emoji có thể là một cluster |
| Keycap | Digit + VS + enclosing keycap | Một cluster nhiều code point |
| CR/LF | CR theo sau LF | Quy tắc ranh giới control |
| Indic conjunct | Các thành phần chữ viết Indic | Quy tắc phân đoạn theo Unicode hiện hành |

Dùng dữ liệu kiểm thử phù hợp phiên bản Unicode mục tiêu. Có thể tham khảo bộ kiểm thử GraphemeBreakTest.txt của Unicode cho implementation EGC; không tự tạo vài ví dụ rồi kết luận đã hỗ trợ đầy đủ mọi script và emoji.

## 20. Ranh giới hiển thị còn phụ thuộc môi trường

Grapheme cluster là abstraction hữu ích cho thao tác văn bản, nhưng không đảm bảo một cluster luôn tương ứng một glyph hoặc một ô hiển thị. Font shaping, fallback font, bidi algorithm và renderer có thể ảnh hưởng cách hiển thị.

Ví dụ:

- Một cluster có thể được render bằng nhiều glyph.
- Một ligature có thể gộp nhiều ký tự thành một glyph.
- Một emoji có thể hiển thị màu hoặc đơn sắc tùy font và nền tảng.
- Text direction có thể làm thứ tự hiển thị khác thứ tự lưu trong String.

Vì vậy, Java code nên làm việc với segmentation theo hợp đồng Unicode; giao diện vẫn cần kiểm thử bằng renderer và font thực tế. Đừng dùng số grapheme cluster để dự đoán chính xác chiều rộng pixel.

## 21. Chọn abstraction theo mục tiêu

| Mục tiêu | API/công cụ phù hợp |
| --- | --- |
| Đọc giá trị Unicode tại UTF-16 offset | `String.codePointAt` |
| Đếm code point trong đoạn | `String.codePointCount` |
| Dịch offset theo số code point | `String.offsetByCodePoints` |
| Xác định số code unit của một code point | `Character.charCount` |
| Tìm character boundary bằng API JDK | `BreakIterator.getCharacterInstance` |
| Khớp EGC bằng Java regex | `Pattern\X` trên JDK 9+ |
| Segmentation Unicode có phiên bản dữ liệu rõ ràng | ICU4J phù hợp phiên bản |
| Chuẩn hóa biểu diễn Unicode | `java.text.Normalizer` |
| Hiển thị và shaping | UI/text rendering stack của nền tảng |

Chọn API theo đơn vị mà nghiệp vụ thực sự muốn xử lý. Code point API là đủ cho thuật toán cần giá trị mã; grapheme segmentation cần thiết cho thao tác người dùng như cắt, đếm, di chuyển con trỏ và đảo cluster.

## 22. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dùng length làm số ký tự | Đếm UTF-16 code unit | Dùng codePointCount hoặc grapheme segmentation theo mục tiêu |
| Dùng codePointCount cho giới hạn ký tự hiển thị | Có thể cắt giữa combining/emoji cluster | Dùng BreakIterator/ICU4J đã xác minh |
| Dùng offsetByCodePoints để cắt N grapheme | N đang là code point, không phải cluster | Lấy ranh giới từ grapheme iterator |
| Nghĩ code point là glyph | Dự đoán sai hiển thị | Tách Unicode value khỏi rendering |
| Đảo code point để đảo emoji | ZWJ/modifier/flag có thể bị phá | Đảo danh sách grapheme cluster |
| Ghép combining mark bằng heuristic | Bỏ sót Hangul, Indic và emoji | Dùng implementation Unicode segmentation |
| Nghĩ normalization tự giải quyết segmentation | Vẫn còn cluster nhiều code point | Thực hiện hai bước theo hai mục tiêu |
| Dùng BreakIterator mà không kiểm tra JDK | Khác biệt dữ liệu Unicode/runtime | Test phiên bản mục tiêu hoặc dùng ICU4J |
| Dùng regex `\X` trên JDK cũ | Pattern không được hỗ trợ | Chỉ dùng từ JDK 9+ |
| Nhầm UTF-16 offset với byte/code point index | Cắt sai vị trí | Ghi rõ đơn vị index ở từng API |
| Coi grapheme cluster là chiều rộng màn hình | Sai với shaping và font | Đo layout bằng renderer UI thực tế |

## 23. Bài tập thực hành

**Bài tập 1 — Ba cách đếm.** Tạo chuỗi có ASCII, emoji supplementary và chữ dùng combining mark. In length, codePointCount và số segment từ BreakIterator; giải thích ba kết quả.

**Bài tập 2 — Duyệt code point.** Viết vòng lặp codePointAt/charCount. Ghi lại code point và UTF-16 offset trước mỗi lần đọc.

**Bài tập 3 — Grapheme segmentation.** Dùng BreakIterator.getCharacterInstance để tách chuỗi có combining mark, Hangul, flag và emoji modifier. Quan sát ranh giới trên JDK mục tiêu.

**Bài tập 4 — Regex EGC.** Trên JDK 9+, dùng Pattern `\X` để tìm các extended grapheme cluster. So sánh kết quả với BreakIterator và giải thích khác biệt nếu có.

**Bài tập 5 — ICU4J.** Dùng ICU4J BreakIterator để phân đoạn chuỗi emoji ZWJ và Indic conjunct. Ghi phiên bản ICU/Unicode được sử dụng trong test.

**Bài tập 6 — Cắt theo giới hạn.** Viết hàm lấy N grapheme cluster đầu. Xác minh không cắt giữa base/combining mark hoặc emoji sequence.

**Bài tập 7 — Đảo cluster.** So sánh đảo từng char, đảo code point và đảo grapheme cluster trên chuỗi có emoji family, flag và chữ decomposed.

**Bài tập 8 — Normalization.** So sánh NFC và NFD trước khi phân đoạn. Xác định normalization có thay đổi số code point không và vì sao segmentation vẫn là bước riêng.

**Bài tập 9 — Bộ test Unicode.** Dùng GraphemeBreakTest của Unicode phù hợp phiên bản dữ liệu mục tiêu để kiểm tra implementation. Ghi rõ những trường hợp runtime không đáp ứng và cách xử lý.

## 24. Ghi nhớ

- UTF-16 code unit, Unicode code point và grapheme cluster là ba đơn vị khác nhau.
- `String.length()` đếm code unit; `codePointCount()` đếm code point; grapheme count cần phân đoạn ranh giới ký tự.
- Code point định danh giá trị Unicode, không phải glyph hoặc đơn vị hiển thị.
- Một grapheme cluster có thể gồm combining mark, Hangul Jamo, regional indicator, emoji modifier, variation selector hoặc ZWJ sequence.
- Dùng `codePointAt`, `charCount` và `offsetByCodePoints` cho thuật toán ở mức code point.
- Dùng `BreakIterator` cho character boundary của JDK; kiểm tra Unicode behavior theo phiên bản runtime.
- Java regex `\X` hỗ trợ extended grapheme cluster từ JDK 9+; ICU4J phù hợp khi cần kiểm soát Unicode segmentation rõ hơn.
- Cắt, đảo và di chuyển con trỏ theo ký tự người dùng nhìn thấy cần dùng grapheme segmentation, không chỉ code point iteration.
- Normalization và segmentation là hai bước khác nhau; không giả định NFC/NFD biến mọi cluster thành một code point.
- Grapheme cluster không đảm bảo một glyph hoặc chiều rộng pixel; việc hiển thị còn phụ thuộc font, shaping và renderer.

