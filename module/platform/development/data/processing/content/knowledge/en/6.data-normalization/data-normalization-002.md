# Chuẩn hóa Unicode và quy tắc so sánh ký tự

## 1. Vì sao Unicode ảnh hưởng đến kết quả xử lý dữ liệu?

Trong module **DATA_PROCESSING**, pipeline đọc dữ liệu từ collection, tệp, truy vấn hoặc nguồn sự kiện rồi chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp bằng Java Collections, Stream API hoặc các hệ thống xử lý batch/streaming phân tán. Khi dữ liệu có tiếng Việt hoặc ký tự đa ngôn ngữ, hai chuỗi **nhìn giống nhau** trên màn hình chưa chắc được máy tính coi là bằng nhau.

Giả sử hai nguồn gửi mã khách hàng trông đều là `KH-Ắ`:

- Nguồn A sử dụng ký tự `Ắ` được biểu diễn sẵn bằng một code point Unicode.
- Nguồn B sử dụng ký tự `A` kết hợp dấu breve (`◌̆`) và dấu sắc (`◌́`).

Nếu khóa join hoặc group được so sánh bằng `String.equals()` trên chuỗi thô, các bản ghi có thể đi vào **hai nhóm khác nhau**. Hệ thống vẫn chạy không lỗi nhưng báo cáo thiếu doanh thu hoặc tỷ lệ join giảm.

Ngược lại, nếu tùy tiện loại dấu để “cho các chuỗi bằng nhau”, tên `ma`, `má` và `mà` có thể bị gộp, làm mất thông tin nghiệp vụ. Quy tắc chuẩn hóa luôn phải phụ thuộc **ý nghĩa của trường dữ liệu**.

Sau bài học, người học sẽ có thể:

1. Phân biệt mã hóa ký tự, code point, đơn vị UTF-16, ký tự kết hợp và cụm ký tự hiển thị.
2. Giải thích và sử dụng đúng các dạng chuẩn hóa Unicode **NFC, NFD, NFKC, NFKD**.
3. Phân biệt **chuẩn hóa để so sánh bằng nhau** với **so sánh để sắp xếp theo ngôn ngữ**.
4. Dùng `java.text.Normalizer`, `String`, `Locale` và `java.text.Collator` trong Java.
5. Thiết kế khóa chuẩn hóa cho `filter`, `join`, `groupingBy`, dedup và xử lý phân tán có thể chạy lại.
6. Nhận biết rủi ro về chữ hoa/thường, dấu, khoảng trắng, ký tự giống nhau, phiên bản Unicode và sự khác nhau giữa Java với database.

## 2. Nền tảng: chữ nhìn thấy và chuỗi trong bộ nhớ

### 2.1. Code point, UTF-8 và UTF-16

**Unicode code point** là giá trị định danh cho một ký tự/ký hiệu trừu tượng, thường viết ở dạng `U+XXXX`. **UTF-8** và **UTF-16** là các cách mã hóa code point thành chuỗi đơn vị lưu trữ. Chúng không quyết định hai cách viết có cùng ý nghĩa hay không.

Java `String` lưu nội dung dưới mô hình các **đơn vị mã UTF-16**. Vì vậy:

- `String.length()` đếm **đơn vị mã UTF-16**, không luôn là số code point hoặc số ký tự người dùng nhìn thấy.
- `charAt(index)` truy cập một đơn vị UTF-16; ký tự ngoài Basic Multilingual Plane có thể cần **surrogate pair** gồm hai đơn vị.
- `codePointCount(0, text.length())` đếm code point.
- `codePoints()` duyệt theo code point, phù hợp hơn `chars()` khi cần xét các ký tự ngoài BMP.
- Cụm ký tự mà người dùng cảm nhận là **một ký tự** (grapheme cluster) có thể chứa nhiều code point; ví dụ chữ có dấu kết hợp hoặc emoji có zero-width joiner.

Ví dụ Java 17:

~~~java
public class UnicodeUnits {
    public static void main(String[] args) {
        String emoji = "😀"; // U+1F600
        System.out.println(emoji.length());                         // 2
        System.out.println(emoji.codePointCount(0, emoji.length())); // 1

        String composed = "ắ";                 // U+1EAF
        String decomposed = "a\u0306\u0301";   // a + dấu breve + dấu sắc

        System.out.println(composed.length());   // 1
        System.out.println(decomposed.length()); // 3
        System.out.println(composed.equals(decomposed)); // false
    }
}
~~~

Cùng một hình thức hiển thị có thể có nhiều biểu diễn nội bộ. Khi lưu dữ liệu, cần phân biệt **đọc đúng encoding** với **chuẩn hóa biểu diễn Unicode**. Nếu đọc bytes UTF-8 sai encoding khiến văn bản thành các ký tự lỗi như `HÃ ` hoặc ký tự thay thế `�` (U+FFFD), chỉ gọi `Normalizer` **không thể tự phục hồi dữ liệu gốc**.

### 2.2. Canonical equivalence và compatibility equivalence

Unicode có hai loại quan hệ quan trọng:

- **Canonical equivalence**: các chuỗi có biểu diễn khác nhau nhưng được Unicode xem là tương đương chuẩn tắc, chẳng hạn `ắ` và `a + ◌̆ + ◌́`.
- **Compatibility equivalence**: các ký tự có quan hệ tương đương rộng hơn về cách trình bày/chức năng, chẳng hạn chữ Latin toàn chiều rộng `Ａ` và `A`, hoặc chữ số khoanh tròn `①` và `1`. Những khác biệt này đôi khi **có ý nghĩa nghiệp vụ**, nên không nên tự gộp trong mọi trường hợp.

Chuẩn hóa Unicode định nghĩa cách biến đổi về dạng biểu diễn nhất quán. Đây là một quy tắc kỹ thuật cho **biểu diễn**, không tự xác định rằng hai tài khoản, hai mã sản phẩm hoặc hai tên người là cùng một thực thể.

## 3. Bốn dạng chuẩn hóa Unicode

Java cung cấp `java.text.Normalizer` với bốn dạng chuẩn hóa chính:

| Dạng | Tên đầy đủ | Đặc điểm | Trường hợp sử dụng |
| --- | --- | --- | --- |
| **NFC** | Normalization Form C | Phân rã chuẩn tắc rồi kết hợp các ký tự có thể kết hợp lại | Dạng chuẩn phổ biến cho văn bản, khóa cần bảo toàn phân biệt ngữ nghĩa |
| **NFD** | Normalization Form D | Phân rã chuẩn tắc và sắp xếp dấu kết hợp theo quy tắc Unicode | Phân tích dấu hoặc các thuật toán cần tách ký tự kết hợp |
| **NFKC** | Normalization Form KC | Phân rã tương thích rồi kết hợp lại | Chuẩn hóa có chủ đích các biến thể tương thích trong tìm kiếm/đầu vào giới hạn |
| **NFKD** | Normalization Form KD | Phân rã tương thích, không kết hợp lại | Phân tích ký tự tương thích, xử lý tìm kiếm đặc thù |

Trong đó, chữ **K** chỉ việc xét thêm **compatibility decomposition**. Một phép chuyển NFKC/NFKD có thể làm mất khác biệt mà NFC/NFD giữ lại.

Ví dụ:

| Đầu vào | NFC | NFD | NFKC | Ý nghĩa |
| --- | --- | --- | --- | --- |
| `"ắ"` và `"a\u0306\u0301"` | Cùng biểu diễn NFC | Cùng biểu diễn NFD | Cùng biểu diễn NFKC | Tương đương chuẩn tắc |
| `"Ａ"` (fullwidth Latin A) | Giữ `Ａ` | Giữ `Ａ` | `A` | Tương đương tương thích |
| `"①"` | Giữ `①` | Giữ `①` | `1` | Có thể làm mất ý nghĩa “số khoanh tròn” |
| `"ﬃ"` (ligature) | Giữ ligature | Giữ ligature | `ffi` | Có thể làm thay đổi cách biểu diễn văn bản |

Bảng thể hiện kết quả điển hình, không phải toàn bộ các luật của chuẩn Unicode.

### 3.1. Thực hành với Normalizer trong Java

~~~java
import java.text.Normalizer;
import java.text.Normalizer.Form;

public class NormalizationExample {
    static String nfc(String value) {
        return Normalizer.normalize(value, Form.NFC);
    }

    public static void main(String[] args) {
        String a = "ắ";
        String b = "a\u0306\u0301";

        System.out.println(a.equals(b));           // false
        System.out.println(nfc(a).equals(nfc(b)));  // true
        System.out.println(Normalizer.isNormalized(b, Form.NFC));
        // false

        System.out.println(
            Normalizer.normalize("Ａ", Form.NFKC)); // A
        System.out.println(
            Normalizer.normalize("①", Form.NFKC)); // 1
    }
}
~~~

Tính chất hữu ích của chuẩn hóa theo cùng một dạng là **idempotent**: chuẩn hóa một chuỗi đã ở dạng NFC thêm lần nữa không làm đổi chuỗi. Tuy nhiên, sau những phép biến đổi khác như chuyển hoa/thường, có thể cần chuẩn hóa lại để bảo đảm đầu ra giữ dạng mong muốn.

### 3.2. Có nên dùng NFKC cho tất cả dữ liệu?

Không. Ví dụ một mã sản phẩm sử dụng `①` để phân biệt dòng sản phẩm có ký hiệu khoanh tròn với mã `1`. Nếu chuyển NFKC trên toàn bộ dữ liệu, hai mã khác nhau có thể trùng khóa.

Một số quyết định thường gặp:

- **Tên hiển thị:** chuẩn hóa NFC để giảm biến thể biểu diễn, nhưng giữ dấu và bản gốc để hiển thị/truy vết.
- **Định danh nghiệp vụ:** dùng NFC hoặc quy tắc định danh đã công bố. Không bỏ dấu hoặc đổi chữ hoa/thường nếu hợp đồng định danh phân biệt những giá trị đó.
- **Từ khóa tìm kiếm:** có thể có thêm khóa tìm kiếm NFKC, lower-case, bỏ dấu hoặc collation tùy nhu cầu; không sử dụng khóa tìm kiếm làm định danh chính.
- **Mã máy, token, mã chứng thực:** phải tuân theo chính xác hợp đồng byte/ký tự của nhà phát hành. Không tự chuẩn hóa token, chữ ký, password, URL đã ký hoặc khóa kiểm tra toàn vẹn.
- **Nhãn trong báo cáo:** có thể so sánh tương đương chuẩn tắc bằng NFC, còn sắp xếp theo ngôn ngữ dùng collation.

**Quy tắc quan trọng:** phạm vi chuẩn hóa nên được định nghĩa **theo từng trường** trong schema, không phải một hàm “làm sạch mọi chuỗi” dùng cho cả hệ thống.

## 4. Năm cách so sánh cần phân biệt

Hai chuỗi cần được so sánh cho các mục đích khác nhau: xác định cùng định danh, lọc một từ khóa, sắp xếp tên, tìm kiếm gần đúng hoặc kiểm tra tính duy nhất.

| Cách so sánh | Ví dụ Java | Đặc điểm |
| --- | --- | --- |
| So sánh chính xác | `a.equals(b)` | Đối chiếu chuỗi UTF-16 theo giá trị, phân biệt mọi khác biệt |
| So sánh chuẩn tắc | `nfc(a).equals(nfc(b))` | Gộp các biểu diễn canonical-equivalent |
| So sánh không phân biệt hoa/thường | `equalsIgnoreCase` hoặc quy tắc case-folding | Cần xác định locale, biến đổi nhiều ký tự và hợp đồng ứng dụng |
| So sánh theo locale | `Collator.compare(a, b)` | Dùng cho sắp xếp/tìm kiếm ngôn ngữ tự nhiên; phụ thuộc locale và độ mạnh |
| So sánh gần đúng | Bỏ dấu, fuzzy matching, search index | Có thể tạo collision; không mặc nhiên là quan hệ đồng nhất định danh |

### 4.1. String.equals và String.compareTo

`String.equals` và `String.compareTo` làm việc với các đơn vị UTF-16 trong `String`. Chúng không tự gọi Unicode normalization và **không phải** bộ so sánh từ điển theo quy tắc ngôn ngữ.

~~~java
import java.text.Normalizer;

String left = "Café";                 // é tạo sẵn
String right = "Cafe\u0301";          // e + dấu sắc

System.out.println(left.equals(right)); // false
System.out.println(
    Normalizer.normalize(left, Normalizer.Form.NFC)
        .equals(Normalizer.normalize(right, Normalizer.Form.NFC))
); // true
~~~

`compareTo` vẫn hữu ích khi cần thứ tự ổn định của các giá trị kỹ thuật được định nghĩa theo mã ký tự, nhưng không nên dùng để kết luận thứ tự chữ cái tiếng Việt trong giao diện hoặc danh sách người dùng.

### 4.2. Chữ hoa, chữ thường và locale

Chuyển hoa/thường không đơn giản là thay một đơn vị chữ cái. Một số quy tắc phụ thuộc ngôn ngữ; phép đổi chữ có thể tạo thêm code point.

~~~java
import java.util.Locale;

String label = "İSTANBUL"; // U+0130: LATIN CAPITAL LETTER I WITH DOT ABOVE
System.out.println(label.toLowerCase(Locale.ROOT));
System.out.println(label.toLowerCase(Locale.forLanguageTag("tr-TR")));
~~~

Hai kết quả có thể khác nhau vì tiếng Thổ Nhĩ Kỳ có quy tắc phân biệt `I`, `İ`, `i` và `ı`. Vì vậy:

- Với **định danh không phụ thuộc ngôn ngữ**, có thể chọn `Locale.ROOT` nếu hợp đồng cho phép phép lower-case, rồi chuẩn hóa lại khi cần.
- Với **văn bản ngôn ngữ tự nhiên**, chọn locale thích hợp và kiểm thử quy tắc thực tế.
- `equalsIgnoreCase` **không thay thế đầy đủ** cho Unicode case folding và không thực hiện so sánh theo locale. Chẳng hạn, phép so sánh một ký tự `ß` với chuỗi hai ký tự `SS` đòi hỏi chính sách Unicode case folding rõ ràng, không được giả định `equalsIgnoreCase` sẽ xử lý.
- Java `String.toLowerCase(Locale.ROOT)` là phép chuyển chữ thường, **không đồng nghĩa** với đầy đủ thuật toán Unicode Default Case Folding hay `NFKC_Casefold`. Khi yêu cầu chuẩn đó, nên sử dụng thư viện có hỗ trợ chính thức (ví dụ ICU4J) và cố định phiên bản.

Dùng `toLowerCase()` không truyền locale dựa vào locale mặc định của tiến trình. Trong môi trường phân tán, các node đặt locale khác nhau có thể tạo **khóa join/group khác nhau** từ cùng input.

### 4.3. Chữ có dấu và sự khác nhau về ý nghĩa

Trong tiếng Việt, `ma`, `má`, `mà`, `mả`, `mã`, `mạ` là các chuỗi khác nhau và có thể chỉ các từ khác nhau. Bỏ dấu trong bài toán định danh sẽ phá hủy tính phân biệt.

Một cách “bỏ dấu” thường gặp là đưa chuỗi về NFD rồi loại các ký tự thuộc nhóm Unicode combining mark. Cách này **mất thông tin**, đồng thời chưa giải quyết đầy đủ mọi chữ cái như `đ` vì chúng không nhất thiết phân rã thành `d` và dấu. Nếu tính năng tìm kiếm cho phép bỏ dấu, hãy tạo **search key riêng**, giữ raw text, quy định trường hợp `đ/d`, và kiểm thử các collision. Không dùng kết quả đó làm khóa thanh toán hay khóa danh tính khi chưa có hợp đồng.

## 5. Sắp xếp theo ngôn ngữ với Collator

`java.text.Collator` so sánh văn bản dựa trên quy tắc collation phụ thuộc `Locale`. Điều này phù hợp cho **hiển thị danh sách tên**, nhưng không mặc định phù hợp để tạo khóa định danh chính xác.

### 5.1. Ví dụ sắp xếp chuỗi tiếng Việt

~~~java
import java.text.Collator;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public class VietnameseSorting {
    public static void main(String[] args) {
        List<String> names = new ArrayList<>(
            List.of("Anh", "Ánh", "Ân", "An", "Đạt", "Dũng")
        );

        Collator collator = Collator.getInstance(
            Locale.forLanguageTag("vi-VN")
        );
        collator.setDecomposition(Collator.CANONICAL_DECOMPOSITION);
        collator.setStrength(Collator.TERTIARY);

        names.sort(collator::compare);
        System.out.println(names);
        // Thứ tự do bộ quy tắc collation của JDK/locale quyết định.
    }
}
~~~

`setDecomposition(Collator.CANONICAL_DECOMPOSITION)` yêu cầu Collator xét các chuỗi tương đương chuẩn tắc theo cách nhất quán. Các mức `strength` thường có ý nghĩa:

| Strength | Tác dụng điển hình | Lưu ý |
| --- | --- | --- |
| `PRIMARY` | Phân biệt chữ cơ bản; thường bỏ qua nhiều khác biệt dấu/case | Chi tiết chính xác phụ thuộc locale |
| `SECONDARY` | Xét thêm những khác biệt thứ cấp như dấu | Quy tắc từng ngôn ngữ khác nhau |
| `TERTIARY` | Xét thêm khác biệt như chữ hoa/thường | Thường phù hợp sắp xếp hiển thị chính xác hơn |
| `IDENTICAL` | Mức phân biệt cuối cùng khi các mức trên coi là ngang nhau | Chậm và chi tiết hơn; xem quy tắc decomposition |

Ví dụ về việc `PRIMARY` hay `SECONDARY` gộp dấu và chữ hoa chỉ là hành vi điển hình; không được giả định cùng kết quả cho mọi locale/JDK. Khi thứ tự chính xác là yêu cầu nghiệp vụ, cần tạo test với dữ liệu tiếng Việt thật trên **chính JDK và thư viện collation được triển khai**.

### 5.2. Comparator “bằng nhau” khác với String.equals

Nếu `collator.compare(a, b) == 0`, hai chuỗi được xem là tương đương **theo quy tắc collation đang chọn**. Điều đó không có nghĩa `a.equals(b)` trả về `true`.

Hệ quả quan trọng:

- `HashMap<String, V>` và `HashSet<String>` dùng `equals/hashCode`, không tự dùng `Collator`.
- `TreeSet<String>` hoặc `TreeMap<String, V>` nhận một comparator có thể coi hai chuỗi khác nhau là **cùng một khóa** nếu comparator trả về 0.
- Nếu dùng collation mức `PRIMARY` cho khóa của `TreeMap`, việc chèn một tên có thể ghi đè giá trị của tên khác, dù chúng không giống nhau theo `String.equals`.
- Kết quả collation có thể thay đổi khi JDK, dữ liệu locale hoặc cấu hình collation thay đổi; không lấy sort key sinh từ bộ collation chưa cố định phiên bản làm ID vĩnh viễn.

**Tách biệt công dụng:** dùng khóa chuẩn hóa theo hợp đồng để **join/group/dedup**, còn dùng `Collator` để **sort/display/search** khi yêu cầu ngôn ngữ tự nhiên.

## 6. Thiết kế chính sách chuẩn hóa theo từng trường

Một pipeline thanh toán có các trường `eventId`, `customerId`, `customerName`, `currency`, `note`. Mỗi trường cần quy tắc độc lập:

| Trường | Chính sách minh họa | Lý do |
| --- | --- | --- |
| `eventId` | Giữ nguyên nếu phát hành theo hợp đồng chính xác; chỉ NFC khi hai phía cùng cam kết | Đảm bảo dedup/idempotency không gộp ID hợp lệ khác nhau |
| `customerId` | NFC; giữ phân biệt hoa/thường theo hợp đồng; kiểm tra ký tự hợp lệ | Dùng chung làm khóa join, partition, group |
| `customerName` | Lưu raw để truy vết; có thể lưu thêm NFC để hiển thị | Tên có dấu có ý nghĩa; không tự suy ra danh tính qua tên |
| `nameSearchKey` | Khóa tìm kiếm riêng có thể case-fold/NFKC hoặc bỏ dấu theo yêu cầu | Tìm kiếm linh hoạt, cho phép trùng key nhưng không dùng để nhận diện khách hàng duy nhất |
| `currency` | Chuẩn mã được công bố (ví dụ ba chữ cái ASCII viết hoa theo hợp đồng) | Tránh lỗi nhóm tổng tiền; kiểm tra miền giá trị |
| `note` | Giữ văn bản gốc; NFC nếu yêu cầu; không loại điều khiển/whitespace bừa bãi | Giữ nội dung văn bản và ngữ cảnh |

Điều kiện **NFC cho customerId** ở đây chỉ là giả định để minh họa. Nếu mã do hệ thống ngoài phát hành và hợp đồng yêu cầu khớp từng byte, phải giữ nguyên mã theo hợp đồng; việc chuẩn hóa có thể tạo collision.

Đặc biệt, cần công bố quy tắc **khoảng trắng**:

- Dấu cách thường `U+0020` có thể khác **no-break space** `U+00A0`.
- `String.strip()` dựa trên `Character.isWhitespace`, không loại bỏ mọi code point nhìn giống khoảng trắng; một số non-breaking space không được coi là whitespace theo phương thức này.
- `String.trim()` có quy tắc cũ dựa trên đơn vị ký tự, không thay thế một chính sách Unicode whitespace.
- Zero-width joiner và các dấu kết hợp có thể là thành phần hợp lệ của văn bản; xóa mọi ký tự “vô hình” sẽ làm sai nội dung trong một số ngôn ngữ hoặc emoji.

Nếu muốn trim/chuẩn hóa whitespace, cần mô tả rõ code point nào được chấp nhận, loại bỏ hoặc thay thế. Hãy tách **kiểm tra input** khỏi **chuyển đổi input** để không che giấu dữ liệu ngoài hợp đồng.

## 7. Ví dụ Java: chuẩn hóa trước khi groupingBy và join

Bài toán: nguồn batch gửi mã khách hàng ở dạng NFC, nguồn sự kiện gửi cùng mã ở dạng phân rã. Nếu nhóm trực tiếp theo chuỗi thô, dữ liệu bị tách nhóm.

Ví dụ dưới đây sử dụng Java 17, không phụ thuộc thư viện ngoài:

~~~java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.stream.Collectors;

public class UnicodePipelineExample {

    record Payment(String eventId,
                   String rawCustomerId,
                   BigDecimal amount) {}

    static String canonicalCustomerId(String raw) {
        Objects.requireNonNull(raw, "customerId");
        if (raw.isEmpty()) {
            throw new IllegalArgumentException("Empty customerId");
        }
        // Hợp đồng ví dụ: chỉ NFC; không đổi case, bỏ dấu hay cắt khoảng trắng.
        return Normalizer.normalize(raw, Normalizer.Form.NFC);
    }

    static Map<String, BigDecimal> totalsByCustomer(
            List<Payment> input) {
        return input.stream()
            .collect(Collectors.groupingBy(
                p -> canonicalCustomerId(p.rawCustomerId()),
                Collectors.reducing(
                    BigDecimal.ZERO,
                    Payment::amount,
                    BigDecimal::add
                )
            ));
    }

    public static void main(String[] args) {
        String composed = "KH-Ắ";
        String decomposed = "KH-A\u0306\u0301";
        System.out.println(composed.equals(decomposed)); // false

        List<Payment> rows = List.of(
            new Payment("e-1", composed, new BigDecimal("12.50")),
            new Payment("e-2", decomposed, new BigDecimal("7.25"))
        );

        Map<String, BigDecimal> totals = totalsByCustomer(rows);
        System.out.println(totals); // {KH-Ắ=19.75}
        System.out.println(totals.size()); // 1
    }
}
~~~

Chương trình nhóm cùng khách hàng vì hai biểu diễn chuẩn tắc được chuyển về cùng **NFC**. `BigDecimal` dùng để tổng tiền không gặp sai số nhị phân của `double`; quy tắc tiền tệ, số chữ số thập phân và xử lý giá trị bất thường cần thêm validator riêng.

**Giới hạn có chủ đích của ví dụ:** hàm `canonicalCustomerId` không kiểm tra khoảng trắng, ký tự điều khiển, độ dài hay miền định danh. Nó chỉ minh họa Unicode NFC. Hệ thống thực tế phải xác định các ràng buộc này ở hợp đồng schema.

### 7.1. Dùng cùng khóa cho join

Nếu `Map<String, Customer>` được lập từ một bảng tra cứu, cần áp dụng **cùng quy tắc chuẩn hóa** ở phía danh mục khách hàng và phía giao dịch:

~~~java
// Customer là mô hình nghiệp vụ do ứng dụng định nghĩa.
// Trước khi gọi Map.get:
String lookupKey = canonicalCustomerId(payment.rawCustomerId());
Customer customer = customersByCanonicalId.get(lookupKey);
~~~

`customersByCanonicalId` phải được xây dựng bằng chính hàm `canonicalCustomerId`, không chỉ chuẩn hóa một phía.

Trước khi tạo map, kiểm tra **collision**: có hai `rawCustomerId` khác nhau nhưng cho cùng một khóa NFC hay không. Chúng có thể là hai biểu diễn của cùng khách hàng, hoặc là hai danh tính vốn bị hệ nguồn phân biệt. Không tự động dùng `Collectors.toMap(..., (first, second) -> first)` để bỏ qua xung đột mà chưa xác nhận ý nghĩa.

Khi cần kiểm tra collision trên một tập khóa, có thể lập bảng `canonicalKey → các rawKey` rồi điều tra nhóm có nhiều giá trị gốc. Chỉ sau khi hợp đồng định danh xác nhận hai biểu diễn canonical-equivalent chỉ cùng một thực thể mới cho phép merge.

### 7.2. Khi nào chuẩn hóa trong pipeline?

Cách tổ chức thường là:

~~~mermaid
flowchart LR
    A["Collection / File / JDBC / Event"] --> B["Decode đúng UTF-8 / charset"]
    B --> C["Parse + kiểm tra schema"]
    C --> D["Chính sách Unicode theo từng field"]
    D --> E["Canonical record + raw metadata"]
    E --> F["Validate khóa + phát hiện collision"]
    F --> G["Dedup / join / group / aggregate"]
    G --> H["Sink + đối soát"]
    C --> X["Lỗi dữ liệu / quarantine"]
    D --> X
    F --> X
~~~

Chuẩn hóa **trước khi tạo khóa join, group, partition hoặc dedup** để hai biểu diễn tương đương không đi vào hai nhánh khác nhau. Nếu lưu khóa đã chuẩn hóa trong dữ liệu, cần ghi rõ `normalizationPolicyVersion` hoặc phiên bản schema, giúp truy vết khi thay đổi quy tắc sau này.

Ví dụ cụ thể về thứ tự xử lý:

1. Đọc bytes với charset đúng; phát hiện encoding lỗi.
2. Parse trường và xác định schema version.
3. Áp dụng NFC cho trường được hợp đồng cho phép.
4. Validate trường bắt buộc, độ dài, bộ ký tự và tính duy nhất trong miền nghiệp vụ.
5. Phát hiện va chạm giữa các raw key; lưu bản gốc để tra cứu.
6. Thực hiện dedup, filter, join, group và aggregate theo khóa chuẩn.
7. Đối soát kết quả và ghi checkpoint sau khi kết quả đã được xử lý bền vững theo cơ chế đang dùng.

## 8. Chuẩn hóa Unicode trong batch, streaming và xử lý phân tán

### 8.1. Batch và backfill

Trong batch, một job có thể đọc hàng triệu chuỗi từ nhiều nguồn đã ghi vào các thời điểm khác nhau. Nếu từng nguồn dùng cách nhập hoặc encoding khác nhau, một báo cáo hôm nay có thể tạo ra nhóm khác với báo cáo tháng trước.

Cần quan tâm:

- **Quy tắc ổn định:** khóa canonical phải dùng chung chính sách cho toàn bộ dữ liệu trong một lần chạy và mọi batch cần đối soát với nhau.
- **Version hóa:** thay đổi từ NFC sang NFKC hoặc đổi chính sách case folding có thể làm gộp các key trước đây riêng biệt; phải đánh giá collision và backfill.
- **Sắp xếp:** nếu kết quả cần thứ tự tiếng Việt, sắp xếp theo `Collator` ở bước hiển thị hoặc báo cáo, với cấu hình đã được kiểm thử.
- **Tài nguyên:** gọi `Normalizer.normalize` trong mỗi lần comparator so sánh sẽ lặp công việc rất nhiều. Nên chuẩn hóa một lần ở ranh giới ingest hoặc khi tạo projection cần dùng.
- **Đối soát:** so sánh số khóa trước/sau, số collision và tổng doanh thu từng khóa để phát hiện gộp không mong muốn.

Ví dụ: `records_read = 100000` nhưng số `distinct(rawCustomerId)` giảm từ 5000 xuống `distinct(canonicalCustomerId) = 4980` không tự chứng minh chuẩn hóa đúng. Cần kiểm tra 20 nhóm bị gộp để đảm bảo hợp đồng định danh cho phép.

### 8.2. Streaming, partition và state

Trong streaming, cùng một khách hàng có thể đến ở nhiều dạng Unicode khác nhau. Nếu partition theo **rawCustomerId**, hai biến thể có thể vào **hai partition** rồi hình thành hai trạng thái tổng hợp. Khi đó, chỉ chuẩn hóa bên trong một operator đã chạy sau partition có thể là quá muộn.

Phải xác định:

- **Partition key:** chuẩn hóa trước khi tính hash/route nếu muốn mọi sự kiện của một danh tính tới cùng nhóm xử lý; việc này có thể cần thay đổi producer hoặc bước repartition.
- **Keyed state:** đổi phép chuẩn hóa ở phiên bản ứng dụng mới có thể tạo **state key mới**, khiến state cũ không được tìm thấy; cần kế hoạch di trú state/checkpoint hoặc khởi tạo lại có đối soát.
- **Dedup:** `eventId` và `customerId` có thể có quy tắc riêng; không được dùng chung một chính sách một cách máy móc.
- **Replay:** chạy lại dữ liệu lịch sử phải dùng chính sách có thể tái hiện kết quả, hoặc phải ghi nhận rằng quy tắc đã thay đổi và backfill một cách có kiểm soát.
- **Window:** chuẩn hóa Unicode không thay thế chuẩn hóa timestamp; record bị lỗi hoặc đến muộn cần chính sách watermark và tính kết quả riêng.
- **Backpressure:** chuẩn hóa và kiểm tra chuỗi dài tốn CPU/bộ nhớ; giới hạn độ dài input, số công việc đang xử lý và theo dõi queue lag, throughput, thời gian xử lý.

Trong xử lý phân tán, mọi node cần cùng **chính sách chuẩn hóa, phiên bản runtime/thư viện phù hợp và cấu hình locale**. Nếu một node lower-case theo `Locale.getDefault()` còn node khác dùng `Locale.ROOT`, hệ thống có thể phát sinh khóa không nhất quán.

### 8.3. Khi Java và database có quy tắc so sánh khác nhau

Database có collation, kiểu dữ liệu và quy tắc so sánh riêng. Ví dụ:

- Câu truy vấn `WHERE customer_name = ?` có thể dùng collation không phân biệt case/accent, trong khi `String.equals` của Java phân biệt.
- `GROUP BY customer_name` trong SQL có thể gộp nhóm khác với `Collectors.groupingBy(Payment::customerName)`.
- Chỉ mục unique theo collation của database có thể từ chối hai raw string mà `HashSet` trong Java xem là khác nhau.
- Hàm SQL `LOWER` và Java `toLowerCase(Locale.ROOT)` không mặc nhiên có cùng quy tắc xử lý ký tự mọi ngôn ngữ.

Để tránh lệch, hãy xác định một **quy tắc khóa chuẩn** được dùng ở cả hai phía, ví dụ cột `customer_key_nfc` lưu theo hợp đồng và unique constraint trên khóa đã chuẩn hóa với collation phù hợp. Nếu làm điều này, bắt buộc có chính sách xử lý collision trước khi ghi dữ liệu.

## 9. An toàn, tính nhất quán và giới hạn của normalization

### 9.1. Ký tự trông giống nhau nhưng khác code point

Chữ `a` Latin (U+0061) và `а` Cyrillic (U+0430) có hình thức tương tự trong nhiều font nhưng **không** tương đương chuẩn tắc. NFC/NFKC không biến mọi ký tự giống hình thành một ký tự.

Điều này ảnh hưởng tên đăng nhập, mã sản phẩm, đường dẫn, domain và định danh nhập từ bên ngoài. Nếu cần chống nhầm lẫn hoặc giả mạo dạng **homoglyph/confusable**, phải dùng chính sách ký tự cho phép, kiểm tra script và/hoặc dữ liệu Unicode confusables chuyên dụng. Không coi normalizer là bộ phát hiện giả mạo.

### 9.2. Không sửa im lặng mọi chuỗi không hợp lệ

Một chuỗi trông khác thường không nhất thiết sai. Zero-width joiner, dấu kết hợp, emoji variation selector và whitespace đặc biệt có thể hợp lệ tùy ngôn ngữ. Ngược lại, trường định danh chỉ cho phép ASCII lại nên từ chối những giá trị ngoài bảng ký tự đã định.

Một cách tiếp cận an toàn là:

1. Định nghĩa bộ ký tự hợp lệ cho từng field.
2. Giữ raw value để đối soát và chẩn đoán, theo chính sách bảo mật dữ liệu.
3. Chạy normalization đã công bố và validate sau normalization.
4. Phát hiện collision với dữ liệu hiện có.
5. Với bản ghi không thể xử lý, đưa vào quarantine/DLQ có mã lỗi rõ ràng, thay vì âm thầm thay thế ký tự.
6. Không áp dụng normalization không được phép lên dữ liệu dùng cho chữ ký số, mật khẩu hay token.

Lỗi UTF-8 khi giải mã, ký tự điều khiển không cho phép, chuỗi chỉ có dấu kết hợp, khóa quá dài hoặc mã khách hàng chứa script không được phép đều cần kiểm tra theo **hợp đồng nghiệp vụ**, không chỉ dựa vào `Normalizer.isNormalized`.

### 9.3. Chính sách thay đổi sẽ ảnh hưởng dữ liệu đã lưu

Giả sử hệ thống v1 chỉ NFC, còn hệ thống v2 đổi sang NFKC cho `customerId`. Hai mã `"Ａ-001"` và `"A-001"` trước đây là hai khóa; sau nâng cấp chúng có thể trùng. Thay đổi đó ảnh hưởng:

- Khóa duy nhất của cơ sở dữ liệu và chỉ mục tra cứu.
- Dữ liệu cũ trong batch, join và materialized view.
- Hash partitioning, keyed state và checkpoint.
- Kết quả tổng hợp đã lưu và khả năng rollback.
- Dữ liệu trong queue, replay hoặc CDC được phát từ phiên bản cũ.

Do đó, đổi normalization policy phải được quản lý như một **thay đổi hợp đồng dữ liệu**: lập bảng tác động, kiểm tra collision, migration/backfill, theo dõi và rollback.

## 10. Kiểm thử các quy tắc Unicode

Kiểm thử ở đây cần có cả giá trị mong đợi và **quy tắc được tuyên bố**, vì không phải mọi bài toán đều muốn gộp cùng các ký tự.

| Dữ liệu hoặc tình huống | Kỳ vọng cần kiểm chứng |
| --- | --- |
| `"ắ"` so với `"a\u0306\u0301"` | `String.equals` false; sau NFC hai chuỗi bằng nhau |
| `"Café"` so với `"Cafe\u0301"` | Cùng khóa nếu trường sử dụng NFC |
| `"Ａ"` so với `"A"` | NFC giữ khác; NFKC có thể gộp |
| `"①"` so với `"1"` | NFC giữ khác; NFKC gộp, cần xác nhận ý nghĩa |
| `"ma"`, `"má"`, `"mà"` | Không bị gộp trong khóa định danh yêu cầu phân biệt dấu |
| `"đ"` và `"d"` | Không được giả định NFD sẽ biến `đ` thành `d` |
| `"I"`, `"İ"`, `"i"`, `"ı"` | Case mapping dưới `Locale.ROOT` và locale tiếng Thổ có thể khác |
| `"ß"` so với `"SS"` | Không dựa vào `equalsIgnoreCase` như Unicode full case folding |
| `"a"` Latin với `"а"` Cyrillic | Không bị NFC/NFKC gộp; phát hiện confusable theo chính sách riêng |
| Dấu cách thường và `U+00A0` | Thử quy tắc whitespace cụ thể, không giả định `strip` xóa mọi loại |
| Chuỗi chỉ chứa emoji và dấu kết hợp | Đo length/code point/grapheme bằng công cụ đúng với yêu cầu |
| Customer ID có hai biểu diễn NFC-equivalent | Tạo một nhóm khi đã xác nhận chung định danh; ghi nhận collision |
| `TreeSet` dùng Collator mức PRIMARY | Có thể gộp phần tử khác nhau theo `String.equals`; kiểm tra trước khi dùng |
| Java và SQL có collation khác nhau | Số nhóm và số khóa unique không được lệch ngoài chính sách đã định |
| Dữ liệu v1 + v2 đi qua nhiều node | Mọi node tạo cùng canonical key cho cùng raw input |
| Đổi policy ở giữa batch hoặc streaming job | Không trộn quy tắc âm thầm; cần version và migration |
| Replay sau restart | Kết quả join/group/dedup và tổng hợp không tạo khác biệt ngoài kỳ vọng |

### 10.1. Kiểm thử tính đúng đắn của tổng hợp

Với hai sự kiện trong ví dụ Java:

- `e-1`: mã `KH-Ắ` dạng tạo sẵn, số tiền `12.50`.
- `e-2`: mã `KH-A\u0306\u0301` dạng phân rã, số tiền `7.25`.

Nếu hợp đồng xác nhận chúng là cùng khách hàng thì **kết quả đúng phải là một nhóm, tổng 19.75**. Nếu chưa có normalization, có thể xuất hiện hai nhóm với tổng `12.50` và `7.25`.

Một hệ thống thực tế cần thêm ca kiểm thử mà **hai raw ID khác nhau sau normalization bị collision nhưng không cùng thực thể**, để bảo đảm hệ thống cảnh báo và từ chối gộp không hợp lệ.

Nên theo dõi tối thiểu các chỉ số:

- `input_records`, `invalid_unicode_records`, `normalization_failures`.
- `distinct_raw_keys`, `distinct_canonical_keys`, `canonical_collisions`.
- `join_match_rate` trước/sau cập nhật quy tắc.
- `dedup_count`, `records_quarantined`, tổng kết quả theo khóa nghiệp vụ.
- Thời gian chuẩn hóa, độ trễ pipeline, mức dùng RAM/CPU, lag và retry theo partition khi streaming.

**Chênh lệch số nhóm không đủ kết luận lỗi hoặc thành công.** Cần truy vết từng nhóm bị gộp, giải thích theo hợp đồng và đối soát các phép tổng hợp liên quan.

## 11. Bài tập tình huống: hợp nhất dữ liệu khách hàng Việt Nam

Một hệ thống thương mại điện tử có ba nguồn:

- Tệp CSV lịch sử chứa `customerId` với Unicode dạng NFC.
- API nhập liệu có thể trả tên tiếng Việt ở dạng ký tự tổ hợp và có chữ hoa/thường khác nhau.
- Kafka topic phát giao dịch mới, có thể replay và có nguy cơ trùng `eventId`.

Hệ thống muốn join giao dịch với danh mục khách hàng, tổng hợp doanh thu và hiển thị danh sách khách hàng theo thứ tự tiếng Việt. Một số dữ liệu nguồn có `U+00A0` xen kẽ với dấu cách thường.

**Yêu cầu thiết kế:**

1. Chỉ rõ trường nào dùng `String.equals`, trường nào nên chuẩn hóa NFC, trường nào được phép tạo search key riêng.
2. Chọn chính sách cho `customerId`: có phân biệt chữ hoa/thường và khoảng trắng không; nếu bỏ dấu hoặc dùng NFKC sẽ có hậu quả gì?
3. Viết adapter Java chuyển schema nguồn về bản ghi chuẩn, giữ thông tin nguồn gốc và phiên bản chính sách.
4. Thực hiện join theo canonical key ở cả hai phía; xác định cách phát hiện collision và cách đối soát tỷ lệ join.
5. Sắp xếp danh sách `customerName` bằng `Collator` với locale `vi-VN` và bộ test phù hợp.
6. Mô tả việc repartition/state migration khi thay đổi quy tắc canonical key trong pipeline Kafka phân tán.
7. Thiết kế test cho hai cách viết `ắ`, hai script Latin/Cyrillic có ký tự giống hình, khoảng trắng đặc biệt và replay giao dịch.

**Gợi ý lời giải:**

- Mã khách hàng phải theo hợp đồng định danh; chỉ dùng NFC nếu hai nguồn đã thống nhất coi canonical-equivalent là cùng ID.
- `customerName` được lưu bản gốc, có thể thêm bản NFC để xử lý hiển thị. Không join khách hàng theo tên vì trùng tên và khác cách gõ.
- `Collator` chỉ giải quyết yêu cầu sort theo tiếng Việt, không thay thế khóa group/dedup.
- Kafka cần tạo partition key chuẩn trước route hoặc dùng bước repartition, đồng thời lập kế hoạch xử lý state cũ sau đổi policy.
- Quá trình backfill phải có kiểm tra số khóa bị gộp, giao dịch trùng, tỷ lệ join và doanh thu trước/sau.

## 12. Checklist áp dụng trong pipeline DATA_PROCESSING

- Đọc đúng encoding và phân biệt lỗi giải mã với sự khác biệt Unicode canonical.
- Có quy tắc normalization **theo từng trường** và lý do nghiệp vụ cho việc dùng NFC/NFKC.
- Không đồng nhất `String.length` với số ký tự hiển thị; biết khi nào cần code point hoặc grapheme cluster.
- Tách so sánh định danh, tìm kiếm không phân biệt hoa/thường và sắp xếp theo locale.
- Không âm thầm bỏ dấu, đổi case hoặc xóa whitespace nếu hợp đồng không cho phép.
- Dùng cùng canonical key khi tạo khóa join, groupingBy, dedup và partition; giữ raw value để truy vết.
- Có cơ chế phát hiện collision và xử lý chuỗi ngoài hợp đồng.
- Đã kiểm thử Java/JDBC/database collation, nhiều locale, nhiều nguồn và mọi phiên bản schema cần hỗ trợ.
- Đã đánh giá backfill, checkpoint, keyed state, event replay và khả năng rollback khi đổi chính sách.
- Có metric, ca kiểm thử dữ liệu tiếng Việt, đối soát số nhóm, tỷ lệ join và kết quả tổng hợp.

**Kết luận:** Chuẩn hóa Unicode giúp các biểu diễn tương đương được xử lý nhất quán, nhưng không tự quyết định hai chuỗi có cùng danh tính hay ý nghĩa nghiệp vụ. Trong Java, `Normalizer` phù hợp để tạo biểu diễn chuẩn theo hợp đồng; `Collator` phục vụ so sánh và sắp xếp theo ngôn ngữ. Khi đưa các quy tắc này vào pipeline batch, streaming và phân tán, cần chọn chính sách theo trường, xử lý collision và kiểm chứng kết quả join/group/aggregate qua các phiên bản dữ liệu.
