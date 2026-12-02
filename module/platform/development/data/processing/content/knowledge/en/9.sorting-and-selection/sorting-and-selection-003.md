# Xử lý null và quy tắc so sánh chuỗi

Trong pipeline **DATA_PROCESSING**, sắp xếp và lựa chọn dữ liệu thường được dùng để chọn những đơn hàng ưu tiên, hiển thị danh sách khách hàng, tìm top-K sản phẩm, lấy bản ghi mới nhất trong mỗi nhóm hoặc xác định thứ tự xuất báo cáo. Một comparator tưởng như đơn giản có thể tạo ra kết quả sai nếu trường cần so sánh chứa `null`, chuỗi rỗng, ký tự có dấu, khác biệt chữ hoa–chữ thường hoặc các chuỗi Unicode có nhiều cách biểu diễn.

Bài thuộc chương **Sắp xếp và lựa chọn** này trình bày cách định nghĩa **quy tắc sắp xếp có thể kiểm chứng**: giá trị thiếu và `null` được xử lý thế nào, chuỗi được so sánh theo quy tắc nào, các khóa bằng nhau được phân xử ra sao, và cùng một quy tắc được duy trì trong Java Collections, Stream API, batch, streaming và xử lý phân tán. Quy tắc này tác động trực tiếp tới việc lọc, join, gom nhóm, tổng hợp và công bố kết quả.

## 1. Sắp xếp là hợp đồng dữ liệu, không chỉ là lời gọi `sort()`

Một yêu cầu như “sắp xếp tên sản phẩm A đến Z” còn thiếu nhiều thông tin:

- Trường `name` không tồn tại, có `null` hoặc có chuỗi `""` thì bản ghi nằm ở đâu?
- Tên `"Ao"`, `"Áo"`, `"áo"`, `"áo"` (chữ `a` và dấu sắc kết hợp) so sánh bằng nhau hay khác nhau?
- Có phân biệt chữ hoa và chữ thường không? Có phân biệt dấu tiếng Việt không?
- Các tên được coi là tương đương thì thứ tự bản ghi được quyết định bằng khóa nào?
- Khi chọn top-K, các giá trị thiếu có được xét hay đi vào nhánh kiểm tra riêng?
- Một bản chạy batch và một worker streaming có được phép cho thứ tự khác nhau không?

Hợp đồng sắp xếp cần nêu rõ ít nhất:

| Thành phần | Câu hỏi bắt buộc | Ví dụ quy định |
|---|---|---|
| **Khóa sắp xếp** | Dùng trường nào, kiểu nào, sau chuẩn hóa nào? | `displayName` kiểu chuỗi hợp lệ |
| **Chiều sắp xếp** | Tăng hay giảm? | Tăng dần |
| **Chính sách null/missing** | Thiếu hoặc null có được tham gia? Ở đầu, cuối hay loại riêng? | Tên null luôn cuối; thiếu tên → quarantine |
| **Quy tắc chuỗi** | So sánh nhị phân, không phân biệt hoa–thường hay theo locale? | `vi-VN`, phân biệt dấu, không phân biệt hoa–thường |
| **Chuẩn Unicode** | Các biểu diễn ký tự tương đương được xử lý ra sao? | Chuẩn hóa NFC trước khi so sánh |
| **Khóa phụ** | Khi khóa chính tương đương, dùng gì để phân định? | So sánh nhị phân tên gốc, rồi `productId` |
| **Phiên bản chính sách** | Comparator thay đổi khi nâng cấp dữ liệu/JDK/engine thì sao? | `sortPolicyVersion` gắn với đầu ra |
| **Phạm vi** | Sắp xếp toàn tập, trong từng nhóm hay theo cửa sổ? | Top 10 theo nhóm hàng trong mỗi ngày nghiệp vụ |

Cùng một tập bản ghi có thể cho thứ tự khác nhau khi dùng `String.compareTo`, `String.CASE_INSENSITIVE_ORDER` hay `Collator`. Không nên suy ra “thứ tự đúng về ngôn ngữ” chỉ vì chương trình chạy mà không báo lỗi.

## 2. Phân biệt missing, null, chuỗi rỗng và chuỗi không hợp lệ

Trong dữ liệu thô, các trường hợp sau **không nhất thiết tương đương**:

| Trạng thái | JSON minh họa | Ý nghĩa cần xác định | Chính sách có thể chọn |
|---|---|---|---|
| Trường thiếu | `{"id":"P1"}` | Schema cũ hoặc nguồn không gửi tên | Quarantine hoặc fallback có khai báo |
| Trường có `null` | `{"id":"P2","name":null}` | Tên chưa xác định | Giữ và xếp cuối, hoặc quarantine |
| Chuỗi rỗng | `{"id":"P3","name":""}` | Trường có mặt nhưng không có ký tự | Reject, hoặc xếp như một chuỗi riêng |
| Chuỗi chỉ chứa khoảng trắng | `{"id":"P4","name":"   "}` | Giá trị có thể cần chuẩn hóa | `strip()` rồi validate theo schema |
| Chuỗi đúng định dạng | `{"id":"P5","name":"Áo"}` | Tên hợp lệ | Sắp xếp theo quy tắc đã chọn |
| Sai kiểu | `{"id":"P6","name":123}` | Không phải chuỗi theo schema | Lỗi validation, không tự ép kiểu |
| Dữ liệu có ký tự điều khiển | Tên có `\n` hoặc ký tự bất thường | Cần cân nhắc hợp đồng hiển thị/khóa | Validate hoặc escape có kiểm soát |

Một quy tắc thông dụng là **tách validation khỏi comparator**:

```text
[Đọc dữ liệu]
     |
     v
[Parse và kiểm tra schema]
   |                 |
   | hợp lệ          +----> [Quarantine: thiếu/sai kiểu/không hợp lệ]
   v
[Chuẩn hóa chuỗi được cho phép]
     |
     v
[Áp dụng chính sách NULLS FIRST/LAST hoặc loại riêng]
     |
     v
[Comparator + khóa phụ] -> [Sắp xếp / Top-K / Chọn bản ghi]
```

Nếu tên null **hợp lệ về mặt nghiệp vụ** (chẳng hạn danh sách chờ bổ sung tên), có thể giữ bản ghi và xếp cuối. Nếu tên là trường **bắt buộc**, đưa nó vào cuối danh sách không tự giải quyết lỗi chất lượng. Phải chọn chính sách phù hợp với contract của dữ liệu.

Trong Java, `Map.get("name") == null` chưa phân biệt trường **không tồn tại** với trường **có khóa nhưng giá trị null**. Nếu schema cần tách chúng, đọc `containsKey("name")` trước khi ánh xạ sang DTO. Sau khi chuyển cả hai về `String name = null`, thông tin ban đầu có thể đã mất.

## 3. Hợp đồng của `Comparator` trong Java

`Comparator<T>` so sánh hai giá trị và trả:

- Số âm nếu phần tử thứ nhất đứng **trước** phần tử thứ hai.
- `0` nếu hai phần tử được coi là **tương đương theo comparator**.
- Số dương nếu phần tử thứ nhất đứng **sau** phần tử thứ hai.

Comparator phải đáp ứng các tính chất nền tảng để thuật toán sắp xếp và cấu trúc dữ liệu có thứ tự hoạt động đúng:

1. **Đối xứng dấu:** dấu của `compare(a,b)` đối nghịch dấu của `compare(b,a)`.
2. **Bắc cầu:** nếu `a < b` và `b < c` thì `a < c` theo comparator.
3. **Nhất quán về tương đương:** nếu `compare(a,b)==0` thì dấu so sánh giữa `a` và mọi phần tử `z` phải tương đương với dấu so sánh giữa `b` và `z`.
4. **Ổn định theo dữ liệu:** cùng cặp giá trị không được ngẫu nhiên đổi thứ tự vì trạng thái mutable, thời gian hệ thống hoặc I/O ngoài.

Khi comparator vi phạm các ràng buộc, thuật toán có thể cho kết quả khó lường; một số thao tác sắp xếp có thể ném `IllegalArgumentException` với thông báo vi phạm hợp đồng. Không dùng comparator kiểu “so sánh bằng phép trừ”:

```java
// Sai: có thể overflow nếu hai số nguyên cách xa nhau.
Comparator<Integer> wrong = (a, b) -> a - b;

// Đúng khi không phải xử lý null:
Comparator<Integer> right = Integer::compare;
```

Với chuỗi, giá trị `0` của comparator **không nhất thiết đồng nghĩa với `String.equals()`**. Ví dụ comparator bỏ qua chữ hoa có thể coi `"Java"` và `"java"` tương đương, trong khi `String.equals()` phân biệt chúng. Điều này ảnh hưởng tới `TreeSet`, `TreeMap` và việc loại trùng dựa trên thứ tự.

## 4. Xử lý null bằng `Comparator.nullsFirst` và `nullsLast`

Java cung cấp cách định nghĩa rõ ràng vị trí của `null` trong khi so sánh:

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

List<String> labels = new ArrayList<>(
        java.util.Arrays.asList("áo", null, "Ao", "", "Bút"));

labels.sort(Comparator.nullsLast(Comparator.naturalOrder()));
System.out.println(labels);

// Các giá trị null đứng đầu:
labels.sort(Comparator.nullsFirst(Comparator.naturalOrder()));
```

`Comparator.naturalOrder()` trên chuỗi dùng `String.compareTo`, **không phải** thứ tự từ điển tiếng Việt. Với thứ tự tự nhiên tăng dần và null ở cuối, ví dụ trên cho chuỗi `""` trước `"Ao"`, `"Bút"`, `"áo"`; `null` đứng cuối.

Nếu tự gọi:

```java
rows.sort(Comparator.comparing(Row::name));
```

thì `Comparator.comparing` sử dụng thứ tự tự nhiên của khóa. Nếu `Row::name` trả về `null`, phép so sánh có thể gây `NullPointerException`. Cách rõ ràng hơn:

```java
Comparator<Row> byName = Comparator
        .comparing(Row::name,
                Comparator.nullsLast(Comparator.naturalOrder()));
```

Đoạn mã này giả định `Row` là kiểu đã có phương thức `name()` trả `String`. `nullsLast` chỉ giải quyết **khóa null**; nếu chính đối tượng `Row` là `null`, lời gọi `Row::name` vẫn không hợp lệ. Phải hoặc loại/quarantine phần tử null ở tầng dữ liệu, hoặc bọc một comparator của `Row` bằng `Comparator.nullsLast(...)` ở ngoài.

### Đảo chiều mà vẫn giữ null ở cuối

Một lỗi phổ biến:

```java
// Tăng dần, null cuối:
Comparator<String> ascendingNullLast =
        Comparator.nullsLast(Comparator.naturalOrder());

// Đảo ngược TOÀN comparator -> null chuyển lên đầu:
Comparator<String> reversedAll = ascendingNullLast.reversed();
```

Nếu yêu cầu **giảm dần nhưng null vẫn ở cuối**, hãy đảo chiều comparator cho **giá trị không null** trước khi bọc quy tắc null:

```java
Comparator<String> descendingNullLast =
        Comparator.nullsLast(Comparator.reverseOrder());
```

Bảng đối chiếu:

| Quy tắc | Comparator |
|---|---|
| Chuỗi tăng dần, null cuối | `nullsLast(naturalOrder())` |
| Chuỗi tăng dần, null đầu | `nullsFirst(naturalOrder())` |
| Chuỗi giảm dần, null cuối | `nullsLast(reverseOrder())` |
| Chuỗi giảm dần, null đầu | `nullsFirst(reverseOrder())` |

Với nhiều khóa, đặt quy tắc null **cho từng khóa**; đảo ngược toàn comparator còn đảo luôn thứ tự khóa phụ. Ví dụ “điểm giảm dần, tên tăng dần, null cuối” phải xây dựng riêng từng tầng, không gọi `reversed()` trên toàn bộ comparator đã ghép.

## 5. `String.compareTo` so sánh những gì?

`String.compareTo` so sánh từ trái sang phải theo các **đơn vị mã UTF-16** (*UTF-16 code units*) trong Java. Kết quả không phải thứ tự từ điển do con người kỳ vọng, không tự chuẩn hóa Unicode và không tự bỏ qua hoa–thường hoặc dấu.

Dữ liệu ví dụ:

| Mã | Tên | Ghi chú |
|---|---|---|
| P01 | `Áo` | Chữ Á viết hoa |
| P02 | `ao` | Chữ a thường |
| P03 | `áo` | Chữ á thường |
| P04 | `null` | Chưa có tên |
| P05 | `Bút` | Chữ B viết hoa |
| P06 | `""` | Chuỗi rỗng |

Với `String.compareTo` tăng dần, null cuối, thứ tự:

```text
P06 ""  → P05 "Bút" → P02 "ao" → P01 "Áo" → P03 "áo" → P04 null
```

Giải thích ký tự đầu: `B` (U+0042) đứng trước `a` (U+0061), `Á` (U+00C1) và `á` (U+00E1) trong cách so sánh UTF-16 của ví dụ. Đây là **thứ tự kỹ thuật nhất quán**, nhưng không nhất thiết là thứ tự tiếng Việt người dùng mong muốn.

### Dạng dựng sẵn và dạng ký tự kết hợp

Unicode cho phép một số ký tự có nhiều cách biểu diễn tương đương về hiển thị:

```java
String composed = "\u00E1";   // á: U+00E1
String decomposed = "a\u0301"; // a + dấu sắc kết hợp

System.out.println(composed.equals(decomposed)); // false
System.out.println(composed.compareTo(decomposed) == 0); // false
```

Hai chuỗi nhìn giống nhau nhưng có dãy mã khác nhau. Nếu dữ liệu được nhập từ nhiều nguồn, việc không chuẩn hóa có thể làm **tách nhóm** hoặc **tạo hai khóa khác nhau** trong `HashMap`/`TreeMap`, dẫn tới tổng hợp và join sai ý nghĩa.

Java hỗ trợ chuẩn hóa Unicode:

```java
import java.text.Normalizer;

String a = Normalizer.normalize(composed, Normalizer.Form.NFC);
String b = Normalizer.normalize(decomposed, Normalizer.Form.NFC);
System.out.println(a.equals(b)); // true
```

`NFC` là lựa chọn phổ biến để đồng nhất các dạng canonically equivalent. `NFD` phân rã các ký tự có thể phân rã; `NFKC/NFKD` còn xử lý các khác biệt **tương thích** và có thể gộp những ký tự mà nghiệp vụ muốn giữ khác nhau. Không tự chọn NFKC hoặc bỏ dấu cho tên riêng, mã sản phẩm hay khóa định danh nếu chưa có hợp đồng.

**Quan trọng:** chuẩn hóa NFC **không** tương đương việc so sánh không phân biệt hoa–thường, **không** tự loại dấu và **không** tự quyết định thứ tự từ điển theo ngôn ngữ.

## 6. Phân biệt chữ hoa, dấu tiếng Việt và quy tắc locale

Các cách so sánh chuỗi giải quyết những mục đích khác nhau:

| Cách làm | Cơ sở so sánh | Phù hợp | Cần lưu ý |
|---|---|---|---|
| `String.compareTo` | Thứ tự theo UTF-16 | Thứ tự kỹ thuật xác định trong JVM | Không phải thứ tự ngôn ngữ |
| `String.CASE_INSENSITIVE_ORDER` | Quy tắc không phân biệt hoa–thường của Java | Một số bộ lọc/so sánh kỹ thuật đơn giản | Không phải collation theo locale |
| `String.compareToIgnoreCase` | So sánh chuỗi bỏ qua khác biệt hoa–thường theo quy tắc Java | Khi quy tắc kỹ thuật này được chấp nhận | Không xử lý đầy đủ mọi quy tắc ngôn ngữ và chuẩn hóa |
| `Collator` với locale | Quy tắc sắp xếp theo ngôn ngữ | Hiển thị danh sách người dùng | Phụ thuộc locale, strength và phiên bản dữ liệu collation |
| Chuẩn hóa rồi so sánh | Chuẩn hóa mã Unicode trước khi so sánh | Ghép các dạng biểu diễn ký tự tương đương | Không tự định nghĩa quy tắc dấu hoặc hoa–thường |

Với dữ liệu tên tiếng Việt, có thể dùng `java.text.Collator` cho locale `vi-VN`. Một cấu hình minh họa:

```java
import java.text.Collator;
import java.text.Normalizer;
import java.util.Comparator;
import java.util.Locale;

Collator viCollator =
        Collator.getInstance(Locale.forLanguageTag("vi-VN"));

// PRIMARY: thường bỏ qua nhiều khác biệt về dấu/case;
// SECONDARY: xét khác biệt dấu nhưng thường bỏ qua case;
// TERTIARY: còn xét thêm khác biệt case theo dữ liệu collation.
viCollator.setStrength(Collator.SECONDARY);
viCollator.setDecomposition(Collator.CANONICAL_DECOMPOSITION);

Comparator<String> vietnameseNames = (left, right) ->
        viCollator.compare(
                Normalizer.normalize(left, Normalizer.Form.NFC),
                Normalizer.normalize(right, Normalizer.Form.NFC));

Comparator<String> nullLastVietnamese =
        Comparator.nullsLast(vietnameseNames);
```

**Đây là ví dụ chính sách:** `SECONDARY` thường phù hợp khi muốn phân biệt dấu nhưng không phân biệt chữ hoa trong các hệ collation kiểu này; cần **kiểm chứng bằng bộ dữ liệu tiếng Việt thực tế và phiên bản Java/locale cụ thể**. Các mức `PRIMARY`, `SECONDARY`, `TERTIARY` biểu diễn độ chi tiết phân biệt theo dữ liệu `Collator`; đừng đồng nhất chúng với một bảng quy tắc tiếng Việt được bảo đảm giống nhau ở mọi runtime.

Nếu cần vừa so sánh thân thiện với người đọc, vừa xác định thứ tự ổn định giữa các tên được collator coi là tương đương, bổ sung khóa phụ. Ví dụ `"Áo"` và `"áo"` có thể cho so sánh chính bằng 0 ở một cấu hình bỏ qua case, nhưng có thể cần giữ hai bản ghi riêng và sắp xếp chúng theo quy tắc kỹ thuật sau cùng.

### Không chỉ dùng `toLowerCase()` làm quy tắc sắp xếp ngôn ngữ

Biến mọi chuỗi thành chữ thường rồi so sánh có thể cho kết quả không đúng kỳ vọng về dấu, ký tự có cách chuyển chữ phức tạp hoặc locale. `toLowerCase()` không có locale tường minh phụ thuộc locale mặc định của JVM, khiến kết quả khác nhau giữa máy. Nếu thực sự cần một khóa kỹ thuật không phân biệt chữ hoa, hãy **định nghĩa locale**, ví dụ `toLowerCase(Locale.ROOT)`, đồng thời cân nhắc rằng nó vẫn **không phải bộ quy tắc Unicode case folding hoàn chỉnh cho mọi ngôn ngữ**.

Trường hợp tiếng Thổ Nhĩ Kỳ với `I/İ/ı/i` minh họa lý do locale có thể quan trọng; với tiếng Việt, vị trí chữ `Đ/đ` và dấu thanh cũng khiến việc “bỏ hết dấu để sắp xếp” không tự động đúng.

### Lưu ý khi chạy song song

`Collator` là đối tượng có trạng thái cấu hình; không nên dựa vào việc chia sẻ một instance mutable giữa nhiều thread mà không kiểm soát an toàn luồng. Với xử lý song song, có thể tạo instance theo worker/thread hoặc sử dụng khóa collation được tiền tính theo cùng chính sách. Phải kiểm thử tính nhất quán khi cấu hình JVM, locale hoặc thư viện collation thay đổi.

## 7. Java 17: sắp xếp tên có null và khóa phân xử rõ ràng

Ví dụ dưới đây định nghĩa một record đầu vào, sử dụng hai comparator:

1. **Thứ tự kỹ thuật** theo UTF-16, null cuối; mỗi tên giống nhau được phân định bằng `id`.
2. **Thứ tự hiển thị tiếng Việt** theo `Collator`, sau đó so sánh chuỗi gốc theo UTF-16 để phân xử các tên collator coi tương đương và cuối cùng theo `id`.

```java
import java.text.Collator;
import java.text.Normalizer;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import java.util.Objects;

public final class SortNamesDemo {
    record Product(String id, String name, int quantity) {
        Product {
            Objects.requireNonNull(id, "id");
            if (id.isBlank()) {
                throw new IllegalArgumentException("id must not be blank");
            }
            // name có thể null theo hợp đồng minh họa.
        }
    }

    static Comparator<Product> technicalOrder() {
        return Comparator
                .comparing(Product::name,
                        Comparator.nullsLast(Comparator.naturalOrder()))
                .thenComparing(Product::id);
    }

    static Comparator<Product> vietnameseDisplayOrder() {
        Collator col = Collator.getInstance(
                Locale.forLanguageTag("vi-VN"));
        col.setStrength(Collator.SECONDARY);
        col.setDecomposition(Collator.CANONICAL_DECOMPOSITION);

        Comparator<String> languageOrder = (left, right) ->
                col.compare(
                        Normalizer.normalize(left, Normalizer.Form.NFC),
                        Normalizer.normalize(right, Normalizer.Form.NFC));

        return Comparator
                .comparing(Product::name,
                        Comparator.nullsLast(languageOrder))
                // Phân xử sau khi Collator xem hai tên tương đương:
                .thenComparing(Product::name,
                        Comparator.nullsLast(Comparator.naturalOrder()))
                // Nếu cùng tên, ID quyết định thứ tự:
                .thenComparing(Product::id);
    }

    public static void main(String[] args) {
        List<Product> products = List.of(
                new Product("P01", "Áo", 12),
                new Product("P02", "ao", 10),
                new Product("P03", "áo", 8),
                new Product("P04", null, 3),
                new Product("P05", "Bút", 7),
                new Product("P06", "", 2));

        List<Product> byTechnical = products.stream()
                .sorted(technicalOrder())
                .toList();

        // Nếu yêu cầu trường name không được rỗng, validate trước.
        List<Product> byVietnamese = products.stream()
                .sorted(vietnameseDisplayOrder())
                .toList();

        System.out.println("Technical order:");
        byTechnical.forEach(p ->
                System.out.println(p.id() + " | " + p.name()));

        System.out.println("Vietnamese display order:");
        byVietnamese.forEach(p ->
                System.out.println(p.id() + " | " + p.name()));
    }
}
```

Kết quả chắc chắn của **`technicalOrder()`** với tập mẫu:

```text
P06 | 
P05 | Bút
P02 | ao
P01 | Áo
P03 | áo
P04 | null
```

Với `vietnameseDisplayOrder()`, phải kiểm tra thứ tự thực tế trên runtime và dữ liệu collation được triển khai. **Không** nên đóng băng một thứ tự tiếng Việt tự nghĩ ra rồi coi đó là bảo đảm của mọi JDK. Điều bảo đảm từ thiết kế comparator là: null đứng cuối và các khóa được coi tương đương ở tầng collation sẽ được phân xử tiếp bằng tên thô rồi ID, giúp thứ tự đầy đủ ổn định trên cùng bộ dữ liệu và cấu hình.

Trong ví dụ, `Product` là đối tượng không null, `id` không null và mỗi ID được giả định duy nhất. Nếu ID trùng, comparator vẫn có thể trả `0` cho hai bản ghi khác nhau; muốn thứ tự toàn phần giữa các bản ghi riêng biệt cần một khóa phụ đủ phân biệt, chẳng hạn `sourceId + recordVersion` theo hợp đồng.

**Lưu ý nghiệp vụ:** chuỗi rỗng `""` hiện vẫn được sắp xếp (nó đứng đầu theo quy tắc kỹ thuật). Nếu danh mục không cho phép tên rỗng, phải validate rồi chuyển bản ghi sang nhánh lỗi trước khi sort; `nullsLast` không giải quyết giá trị rỗng hoặc sai schema.

## 8. Khóa phụ và tính xác định khi các giá trị bằng nhau

“Bằng nhau theo khóa chính” có nhiều tình huống:

- Hai sản phẩm có cùng tên.
- Hai tên khác nhau về chữ hoa nhưng comparator bỏ qua case.
- Hai chuỗi Unicode khác cách mã hóa nhưng được NFC/collator xem tương đương.
- Hai bản ghi có điểm bằng nhau ở ranh giới top-K.

Khi không có **khóa phân xử** (*tie-breaker*), thứ tự có thể phụ thuộc vào encounter order của nguồn.

Trong Java:

- `List.sort(...)` là thao tác **stable sort**: các phần tử so sánh bằng nhau giữ tương quan thứ tự ban đầu.
- `Stream.sorted(comparator)` ổn định đối với **ordered stream**; với **unordered stream**, không có bảo đảm về encounter order của các phần tử bằng nhau.
- `HashMap.values().stream()` không nên được dùng như một nguồn có thứ tự ổn định giữa các lần chạy.
- Phân tán, xử lý song song, shuffle hoặc đọc nhiều partition có thể tạo encounter order khác nhau.

Vì vậy, stable sort **không thay thế** khóa phụ có ý nghĩa ổn định xuyên hệ thống. Ví dụ:

```java
Comparator<Product> deterministic = Comparator
        .comparing(Product::name,
                Comparator.nullsLast(Comparator.naturalOrder()))
        .thenComparing(Product::id);
```

Nếu `id` là duy nhất, hai sản phẩm có cùng `name` vẫn có vị trí rõ ràng. Đối với chọn bản ghi mới nhất, quy tắc tương tự là “`occurredAt` giảm dần, rồi `eventId` tăng dần” để phá hòa khi timestamp giống nhau.

### Tính nhất quán với `equals` và Sorted Collections

`TreeSet` và `TreeMap` coi hai khóa là tương đương nếu comparator trả `0`, dù `equals` của chúng có thể trả `false`.

```java
import java.util.Comparator;
import java.util.Set;
import java.util.TreeSet;

Set<String> names = new TreeSet<>(
        String.CASE_INSENSITIVE_ORDER);

names.add("Java");
names.add("java");

System.out.println(names.size()); // 1
```

Nếu nghiệp vụ muốn giữ **cả hai** cách viết, comparator bỏ qua hoa–thường không phù hợp để định nghĩa tính duy nhất trong `TreeSet`. Hãy dùng cấu trúc giữ bản ghi riêng hoặc bổ sung một khóa phụ kỹ thuật; nếu nghiệp vụ muốn gộp chúng, phải xác định rõ “trùng” có nghĩa là gì.

Tương tự, `TreeMap<String,Long>` với comparator không phân biệt case có thể gộp các nhãn khác nhau; `HashMap` dùng `equals/hashCode` của `String` nên không tự gộp. Điều này liên quan trực tiếp tới **gom nhóm**, **join** và **đếm distinct**. Không dùng quy tắc sắp xếp hiển thị làm khóa nhóm nghiệp vụ một cách tự động.

## 9. Sắp xếp toàn bộ và chọn Top-K là hai công việc khác nhau

Giả sử cần 10 sản phẩm đầu tiên theo tên trong hàng triệu bản ghi. Cách đơn giản:

```java
List<Product> firstTen = products.stream()
        .sorted(deterministicComparator)
        .limit(10)
        .toList();
```

Với `sorted()` trên stream không có sẵn thứ tự, engine thường cần giữ toàn bộ tập trước khi cho ra kết quả đã sắp xếp, vì vậy cách này có thể tốn tài nguyên cho đầu vào rất lớn. Một heap kích thước `K` có thể chọn **K phần tử nhỏ nhất** với bộ nhớ tỷ lệ theo K.

### Java 17: chọn K nhỏ nhất với heap có giới hạn

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.PriorityQueue;

public final class SmallestK {
    public static <T> List<T> select(
            Iterable<T> input,
            int k,
            Comparator<? super T> ascending) {

        if (k < 0) {
            throw new IllegalArgumentException("k must be >= 0");
        }
        if (k == 0) {
            return List.of();
        }

        // Đỉnh là phần tử LỚN NHẤT trong K phần tử đã chọn.
        PriorityQueue<T> heap =
                new PriorityQueue<>(k, ascending.reversed());

        for (T item : input) {
            if (item == null) {
                throw new IllegalArgumentException(
                        "null elements are not supported here");
            }
            if (heap.size() < k) {
                heap.add(item);
            } else if (ascending.compare(item, heap.peek()) < 0) {
                heap.poll();
                heap.add(item);
            }
        }

        List<T> result = new ArrayList<>(heap);
        result.sort(ascending);
        return List.copyOf(result);
    }
}
```

Đoạn trên xử lý **phần tử T không null**. Trường khóa `Product.name` có thể null nếu comparator đã quy định `nullsLast`. Nếu `K` lớn hơn số sản phẩm có tên, top-K có thể chứa sản phẩm `name=null` vì `nullsLast` chỉ đặt nó ở cuối; muốn **loại hoàn toàn**, cần filter/quarantine rõ ràng trước khi đưa vào heap.

Độ phức tạp điển hình của cách dùng heap là khoảng **O(N log K)** thời gian và **O(K)** bộ nhớ cho N phần tử đầu vào, bỏ qua chi phí đọc và tính khóa. Sắp xếp toàn bộ thường tốn **O(N log N)** thời gian và cần giữ kết quả theo kích thước N nếu toàn bộ dữ liệu được materialize.

Với heap, thứ tự nội bộ của `PriorityQueue` **không phải danh sách đã sắp xếp**; phải sort kết quả cuối trước khi hiển thị. `peek()` trả `null` khi heap rỗng, nên cần bảo đảm heap có phần tử trước khi gọi comparator, như trong mẫu.

### Nếu muốn “top nhiều nhất” và null vẫn cuối

Quy tắc chọn không được đổi ngầm thành “đảo toàn comparator” rồi đẩy null lên đầu. Hãy thiết kế **comparator ưu tiên cho top-K** đúng thứ tự mong muốn, ví dụ:

```java
Comparator<Product> highestNameFirstWithNullLast =
        Comparator.comparing(
                Product::name,
                Comparator.nullsLast(Comparator.reverseOrder()))
            .thenComparing(Product::id);
```

Với chọn **top theo điểm số**, nên định nghĩa `score` theo chiều giảm, tie-breaker tăng và chính sách null điểm theo nghiệp vụ (loại, quarantine hay null cuối), sau đó dùng chính comparator đó cho thuật toán lựa chọn.

### Ranh giới hòa điểm

Nếu sản phẩm thứ 10 và 11 có cùng điểm:

- **Top-K chính xác K bản ghi:** dùng tie-breaker ổn định để chọn đúng 10.
- **Top-K kèm tất cả bản ghi đồng hạng:** có thể trả **hơn K** bản ghi; cần định nghĩa “đồng hạng” dựa trên khóa điểm, không phải comparator có thêm ID.

Hai yêu cầu này khác nhau. Nếu comparator dùng ID để phá hòa, `compare(a,b)==0` không còn phản ánh “hai bản ghi đồng điểm” ngoại trừ khi cùng ID. Cần tách **business rank** và **total order**.

## 10. Đối chiếu với SQL: null ordering và collation

Trong SQL, `ORDER BY` thường có quy tắc mặc định riêng của database đối với `NULL`, phân biệt chữ hoa và collation. Không nên giả định toàn bộ hệ quản trị luôn có cùng mặc định.

Ví dụ cú pháp được một số hệ quản trị hỗ trợ:

```sql
SELECT product_id, display_name
FROM products
ORDER BY display_name ASC NULLS LAST, product_id ASC;
```

Nếu hệ quản trị không hỗ trợ `NULLS LAST` trực tiếp, có thể biểu diễn ý tưởng bằng khóa phụ:

```sql
SELECT product_id, display_name
FROM products
ORDER BY
    CASE WHEN display_name IS NULL THEN 1 ELSE 0 END ASC,
    display_name ASC,
    product_id ASC;
```

Cách này đưa null về cuối nhưng **thứ tự chuỗi còn phụ thuộc collation của database**. Quy tắc so sánh của Java `Collator(vi-VN)` không tự động giống `COLLATE` hay thứ tự chuỗi của server SQL. Nếu báo cáo Java và SQL phải khớp tuyệt đối, cần một chiến lược được thống nhất: khóa chuẩn hóa, collation có phiên bản rõ ràng hoặc khóa sort được tạo ở một thành phần trung tâm.

### `ORDER BY` và gom nhóm là hai việc khác

`ORDER BY display_name` quyết định thứ tự hiển thị. `GROUP BY display_name` quyết định tính tương đương của khóa nhóm theo ngữ nghĩa SQL/collation đang dùng. Với hai tên `"Áo"` và `"áo"`, database có thể coi chúng bằng nhau hoặc khác nhau tùy collation. Không lấy giả định từ `String.equals` của Java rồi áp lên mọi database.

Khi dùng `LIMIT 10` mà không có khóa phụ ổn định, hai truy vấn có thể chọn các bản ghi khác nhau tại ranh giới đồng hạng. Với phân trang theo offset, thứ tự thiếu ổn định có thể làm lặp hoặc bỏ sót bản ghi khi dữ liệu thay đổi. Để phân trang tin cậy, nên có total order và cân nhắc keyset pagination theo các khóa sắp xếp, kèm một snapshot hoặc quy tắc cập nhật dữ liệu thích hợp.

## 11. Trong batch: chọn quy tắc một lần cho cả lần chạy

Với batch hữu hạn, trình tự đề xuất:

1. **Đọc dữ liệu** từ một snapshot/phiên bản nguồn có phạm vi rõ ràng.
2. **Chuẩn hóa và validation**: loại/quarantine sai kiểu, xác định missing/null/rỗng.
3. **Tạo khóa sort** theo policy version và locale được khai báo; nếu dùng `Collator`, xác định độ mạnh so sánh và chuẩn Unicode.
4. **Sắp xếp hoặc chọn Top-K** theo comparator có khóa phụ.
5. **Gom nhóm/join/tổng hợp** theo khóa nghiệp vụ riêng, không tự dùng tính tương đương của comparator hiển thị.
6. **Ghi kết quả** kèm policy version, thời điểm dữ liệu và thông tin đối soát.

Nếu file đầu vào có 1 triệu dòng nhưng chỉ 10 dòng có tên null, không được chỉ xuất ra top-K đẹp mắt rồi coi toàn bộ dữ liệu hợp lệ. Hãy ghi `records_seen`, `records_valid`, `records_null_key`, `records_missing_key`, `records_rejected` và số bản ghi kết quả.

Nếu batch chạy lại cùng snapshot và cùng sort policy, thứ tự cần lặp lại được. Dùng khóa phụ ổn định, không dựa vào thứ tự đọc ngẫu nhiên từ cơ sở dữ liệu hoặc `HashMap`.

## 12. Trong streaming: thứ tự toàn bộ không tồn tại nếu nguồn vô hạn

Một stream liên tục **không có điểm kết thúc** để “sắp xếp mọi bản ghi rồi in ra tất cả”. Vì vậy thường cần **phạm vi hữu hạn**:

- Top-K theo **cửa sổ tumbling 1 phút**.
- Top-K theo **cửa sổ trượt 10 phút**.
- Top-K theo **mỗi nhóm sản phẩm** trong một khoảng thời gian.
- Một cấu trúc trạng thái giữ **K ứng viên tốt nhất đang biết** và cập nhật mỗi khi có sự kiện mới.

Ví dụ stream đơn hàng được tổng hợp doanh thu theo SKU trong mỗi cửa sổ event time. Sau đó chọn 5 SKU có doanh thu lớn nhất trong cửa sổ. Quy tắc cần hai phần:

1. Xếp theo `revenue DESC`, rồi `sku ASC` để phá hòa; null SKU phải được validation hoặc có chính sách riêng.
2. Chốt/cập nhật kết quả theo **watermark**, allowed lateness và cơ chế phát kết quả của engine.

Nếu sự kiện đến muộn làm thay đổi doanh thu SKU, top-5 của cửa sổ có thể thay đổi. Khi đó đầu ra cần hỗ trợ **upsert/retraction** hoặc công bố phiên bản mới. Không chỉ thêm một bản ghi top-5 mới vào sink append-only nếu người đọc sẽ hiểu đó là một kết quả độc lập.

### Null key trong state

Nếu `sku=null` và hệ thống dùng khóa phân vùng theo `sku`, hành vi sẽ phụ thuộc framework/serialization/partitioner và có thể không có nghĩa nghiệp vụ hợp lệ. Hãy quyết định trước khi `keyBy/groupBy`: quarantine, gán khóa thay thế được công bố hoặc xử lý một nhánh riêng. Không coi `nullsLast` của bước sắp xếp là đã giải quyết vấn đề định tuyến state.

### Backpressure và chi phí sắp xếp

Cửa sổ có số lượng khóa lớn có thể giữ nhiều state trong memory/disk. Chọn Top-K có heap với dữ liệu cập nhật liên tục cần chiến lược khi **giá trị ứng viên thay đổi**: một `PriorityQueue` đơn giản không tự cập nhật vị trí khi ta sửa giá trị của phần tử đang nằm trong heap. Tùy bài toán có thể cần remove/reinsert, indexed heap, cấu trúc có thứ tự khác hoặc tái tính Top-K từ trạng thái tổng hợp đúng tại mỗi trigger.

Việc tăng kích thước cửa sổ, allowed lateness hoặc số khóa phân biệt sẽ tăng state. Phải đo latency, memory, GC, checkpoint, shuffle và sink throughput trong điều kiện tải cao.

## 13. Trong phân tán: sắp xếp cục bộ khác sắp xếp toàn cục

Một tập dữ liệu có thể được chia thành nhiều partition. Mỗi worker sắp xếp phần của mình **không tạo ra thứ tự toàn cục** khi chỉ nối các kết quả:

```text
Partition A: [Ao, Bút, null]
Partition B: [Áo, áo]

Nối A + B:
[Ao, Bút, null, Áo, áo]   // Không phải thứ tự toàn cục
```

Để có kết quả toàn cục, cần chiến lược như **merge các dãy đã sắp xếp**, range partitioning với ranh giới có quy tắc hoặc global shuffle/sort theo framework. Cùng một comparator và cùng một policy null/locale phải được dùng ở mọi worker.

### Có thể gộp Top-K cục bộ thành Top-K toàn cục khi nào?

Nếu mỗi partition chọn **K phần tử nhỏ nhất** theo **cùng một total order** (bao gồm tie-breaker), thì top-K toàn cục nằm trong hợp của các top-K cục bộ. Ta có thể thu các ứng viên cục bộ rồi chọn K lần nữa bằng cùng comparator.

Điều kiện cần chú ý:

- Cùng chiều so sánh, cùng null policy, normalization, collation và tie-breaker.
- Nguồn có tập partition và snapshot/cửa sổ được định nghĩa rõ.
- Tất cả bản ghi được xét đúng phạm vi; không bỏ bản ghi có thể thuộc Top-K vì filter hoặc lỗi dữ liệu chưa rõ.
- Với kết quả **all ties**, mỗi partition chỉ chọn đúng K có thể không đủ để trả mọi bản ghi đồng hạng; phải thay đổi chiến lược.
- Với aggregation thay đổi theo thời gian, phải dùng doanh thu đã tổng hợp nhất quán tại thời điểm so sánh.

Nếu máy A dùng một phiên bản dữ liệu collation và máy B dùng phiên bản khác, cùng tên có thể được sắp theo thứ tự khác nhau. Kết quả merge thiếu nhất quán hoặc không tái lập được. Cần cố định runtime/chính sách, kiểm thử bộ chuỗi đa ngôn ngữ và cân nhắc tạo khóa sort thống nhất.

## 14. Kiểm thử comparator và kết quả lựa chọn

Không chỉ kiểm tra chương trình không ném lỗi. Các ca thử cần bao quát **tính đúng về thứ tự**, **phân loại dữ liệu không hợp lệ** và **độ ổn định khi chạy lại**.

| Ca thử | Đầu vào | Kỳ vọng |
|---|---|---|
| Null đầu/cuối | `["b", null, "a"]` | Theo đúng `nullsFirst/nullsLast` |
| Đảo chiều | `["a", null, "z"]` | Giảm dần vẫn giữ null cuối nếu hợp đồng yêu cầu |
| Chuỗi rỗng | `["a", ""]` | Xếp theo policy hoặc quarantine |
| Thiếu khóa so với null | Một JSON không có `name`, một JSON `name:null` | Phân loại riêng nếu schema yêu cầu |
| Sai kiểu | `name:123` | Không tự ép thành chuỗi để đưa vào sort |
| Hoa/thường | `"Java"` và `"java"` | Đúng mức phân biệt case đã khai báo |
| Có dấu | `"Ao"`, `"Áo"`, `"áo"` | Theo collation được kiểm chứng cho locale |
| Chuỗi NFC/NFD | `"\u00E1"` và `"a\u0301"` | Tương đương sau canonical normalization nếu chính sách chọn NFC |
| Tie | Hai bản ghi cùng tên, khác ID | Khóa phụ cho thứ tự xác định |
| Comparator contract | Nhiều bộ ba ngẫu nhiên A, B, C | Không vi phạm đối xứng dấu/bắc cầu/tương đương |
| TreeSet | `"Java"`, `"java"` | Biết được việc gộp khóa khi comparator trả 0 |
| Top-K ranh giới | Nhiều bản ghi đồng điểm tại K | Xử lý đúng exact K hoặc all ties |
| K = 0 | Tập bất kỳ | Danh sách kết quả rỗng hợp lệ |
| K > N | Có ít hơn K bản ghi | Trả đúng N bản ghi, theo chính sách |
| Top-K có null | Có nhiều tên null | Null không bị “loại” nếu policy chỉ là nullsLast |
| Đầu vào đổi thứ tự | Cùng tập với encounter order khác nhau | Total order với tie-breaker cho kết quả như nhau |
| Phân tán | Chia partition theo hai cách khác nhau | Merge cho cùng Top-K khi điều kiện thuật toán thỏa |
| Late event | Doanh thu cửa sổ đổi sau công bố | Top-K cập nhật/đối soát theo chính sách |
| Locale/JDK thay đổi | Cùng bộ chuỗi tiếng Việt trên hai runtime | Phát hiện thay đổi collation trước khi công bố |

### Kiểm thử thuộc tính comparator

Với tập dữ liệu hữu hạn dùng cho kiểm thử, có thể kiểm tra một số bất biến:

```java
import java.util.Comparator;
import java.util.List;

static <T> void verifyComparator(
        List<T> values, Comparator<T> cmp) {
    for (T a : values) {
        for (T b : values) {
            int ab = Integer.signum(cmp.compare(a, b));
            int ba = Integer.signum(cmp.compare(b, a));
            if (ab != -ba) {
                throw new AssertionError("Sign symmetry violated");
            }

            for (T c : values) {
                int bc = cmp.compare(b, c);
                int ac = cmp.compare(a, c);

                if (ab > 0 && bc > 0 && ac <= 0) {
                    throw new AssertionError("Transitivity violated");
                }
                if (ab < 0 && bc < 0 && ac >= 0) {
                    throw new AssertionError("Transitivity violated");
                }
                if (ab == 0 && Integer.signum(ac)
                        != Integer.signum(cmp.compare(b, c))) {
                    throw new AssertionError(
                            "Comparator equivalence inconsistent");
                }
            }
        }
    }
}
```

Đây là ví dụ kiểm thử tính chất trên tập nhỏ (độ phức tạp khoảng **O(N³)**), không phải thuật toán production cho dữ liệu lớn. Cần có test case **null** nếu comparator được thiết kế để nhận null; không đưa đối tượng null vào comparator chỉ xử lý null ở trường khóa.

## 15. Metric và thông tin kiểm toán

Một pipeline có sắp xếp/chọn Top-K nên theo dõi:

| Metric | Giải thích |
|---|---|
| `records_seen_total` | Số bản ghi đầu vào |
| `sort_key_missing_total` | Khóa vắng mặt theo schema |
| `sort_key_null_total` | Khóa xuất hiện nhưng null |
| `sort_key_invalid_total` | Khóa sai kiểu, rỗng hoặc sai chuẩn |
| `records_quarantined_total` | Số bản ghi được đưa sang nhánh xử lý lỗi |
| `sort_duration_seconds` | Thời gian sort/chọn ứng viên |
| `topk_candidates_total` | Số bản ghi được xét chọn |
| `topk_output_count` | Số bản ghi thực sự trả ra |
| `topk_tie_at_boundary_total` | Số lần có hòa tại ranh giới K |
| `sort_state_bytes` / `sort_spill_bytes` | Bộ nhớ và đĩa tạm cho sort |
| `window_topk_revision_total` | Số lần top-K của cửa sổ phải sửa |
| `sort_policy_version` | Phiên bản cấu hình áp dụng cho kết quả (metadata/label cardinality thấp) |

Không nên gắn từng tên, ID sản phẩm hoặc bản ghi thô thành **metric label** vì cardinality cao; dùng log/trace có kiểm soát khi cần điều tra. Với dữ liệu nhạy cảm, chỉ đưa vào log thông tin cần thiết, tránh lộ PII.

Nếu top-K chỉ lấy bản ghi hợp lệ, phải ghi rõ **tổng số bị loại/quarantine**; một danh sách kết quả “đẹp” không chứng minh rằng input không có lỗi.

## 16. Sai lầm phổ biến và cách phòng tránh

1. **Gọi `Comparator.comparing(Row::name)` trên dữ liệu nullable.** Dễ NPE; định nghĩa null policy hoặc validate trước.
2. **Dùng `nullsLast(...).reversed()` mà tưởng null vẫn cuối.** Đảo toàn comparator sẽ chuyển null lên trước.
3. **Coi missing và explicit null là một.** Có thể che lỗi schema hoặc hiểu nhầm thao tác cập nhật.
4. **Đánh đồng chuỗi rỗng với null.** Chuỗi `""` là giá trị hiện diện; hợp đồng phải quyết định có hợp lệ không.
5. **Dùng `String.compareTo` nhưng gọi là “A–Z tiếng Việt”.** Đó là thứ tự UTF-16, không phải locale-aware collation.
6. **Không chuẩn hóa Unicode khi khóa nghiệp vụ cần tương đương canonical.** Có thể tách một tên thành nhiều nhóm do dạng dựng sẵn/kết hợp.
7. **Dùng `toLowerCase()` với locale mặc định.** Dễ không tái lập giữa máy hoặc sai quy tắc ngôn ngữ.
8. **Bỏ khóa phụ khi lấy top-K hoặc phân trang.** Kết quả có thể khác nhau khi input order thay đổi.
9. **Dùng comparator không phân biệt hoa–thường trong `TreeSet` mà không muốn dedup.** Các giá trị khác `equals` có thể bị gộp.
10. **Dùng cùng một định nghĩa comparator cho hiển thị, join và grouping mà không xét ý nghĩa.** Sắp xếp đẹp không chứng minh khóa nghiệp vụ tương đương.
11. **Materialize toàn bộ stream để lấy ít bản ghi.** `sorted().limit(K)` có thể dùng nhiều bộ nhớ hơn heap giới hạn.
12. **Cho rằng sort cục bộ đã là sort toàn cục.** Cần merge/global ordering theo cùng policy.
13. **Cho rằng top-K của streaming không đổi sau khi công bố.** Dữ liệu muộn và cập nhật aggregate có thể làm thay kết quả.
14. **Không version hóa collation khi thay JDK/engine.** Kết quả sắp xếp có thể khác theo runtime.

## 17. Checklist chốt hợp đồng so sánh chuỗi

- [ ] Đã phân biệt missing, null, rỗng, sai kiểu và giá trị hợp lệ; có tuyến xử lý riêng cho trường bắt buộc không hợp lệ.
- [ ] Đã chọn rõ tăng/giảm và vị trí null cho **từng khóa**, kể cả khi đảo chiều.
- [ ] Đã định nghĩa so sánh nhị phân, bỏ hoa–thường hoặc theo locale; chọn strength và quy tắc Unicode cần thiết.
- [ ] Có bộ dữ liệu tiếng Việt thực tế để kiểm chứng `Collator` và thay đổi runtime.
- [ ] Có khóa phụ ổn định khi so sánh chính tương đương; biết sự khác nhau giữa tie theo business rank và tie theo comparator toàn phần.
- [ ] Đã xác định comparator có nhất quán với `equals` hay không trước khi dùng `TreeSet`/`TreeMap`.
- [ ] Khi top-K, đã chọn exact-K hoặc all-ties, và đã xử lý K=0, K>N, dữ liệu null.
- [ ] Với batch, có snapshot, policy version và đối soát bản ghi.
- [ ] Với streaming, có cửa sổ, watermark, late event, TTL và cơ chế cập nhật top-K.
- [ ] Với phân tán, các worker dùng cùng comparator, collation, null policy, khóa phụ và cơ chế merge/global sort.
- [ ] Có kiểm thử tính chất comparator, tính xác định khi input đảo thứ tự, và các metric về chất lượng khóa sắp xếp.

**Ghi nhớ:** `nullsFirst/nullsLast` quyết định **vị trí của null**, còn `String.compareTo`, `Collator` hoặc comparator tùy biến quyết định **thứ tự của chuỗi có giá trị**. Cần thêm validation cho dữ liệu thiếu, chuẩn hóa Unicode được khai báo và khóa phân xử ổn định để việc sắp xếp, chọn top-K, phân trang và xử lý phân tán trong DATA_PROCESSING cho kết quả đúng, có thể kiểm chứng và tái lập.
