# Chuẩn hóa khoảng trắng và cách biểu diễn chuỗi

> **Chuẩn hóa dữ liệu · DATA_PROCESSING** — Trước khi lọc, biến đổi, join, gom nhóm và tổng hợp, pipeline phải thống nhất cách hiểu những chuỗi đến từ CSV, JSON, database, API hoặc sự kiện. Hai giá trị nhìn giống nhau có thể chứa **khoảng trắng hoặc mã Unicode khác nhau**; hai giá trị nhìn khác nhau đôi khi lại mang cùng một mã nghiệp vụ. Bài này hướng dẫn xây dựng quy tắc chuẩn hóa **theo từng thuộc tính**, sử dụng Java Collections và Stream API, đồng thời giữ được khả năng kiểm chứng trong xử lý batch, streaming và phân tán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao khoảng trắng đầu/cuối, khoảng trắng liên tiếp, ký tự điều khiển và các biến thể Unicode ảnh hưởng tới `equals`, `HashMap`, `join` và `groupingBy`.
2. Phân biệt `trim()`, `strip()`, `stripLeading()`, `stripTrailing()`, `isBlank()` và việc thay thế khoảng trắng bằng regex trong Java.
3. Phân biệt chuẩn hóa Unicode **NFC/NFD** với **NFKC/NFKD**, đồng thời biết trường hợp không nên tự động đổi cách biểu diễn.
4. Đặt chính sách chuẩn hóa riêng cho **mã định danh, trạng thái, nhãn hiển thị, nội dung tự do, dữ liệu nhạy cảm**, thay vì dùng một hàm cho tất cả.
5. Tạo pipeline Java 17 thực hiện **chuẩn hóa → kiểm tra hợp lệ → khử trùng → lọc → join → tổng hợp**, thống kê mọi chặng.
6. Thiết kế quy tắc nhất quán cho batch, streaming và phân tán, kể cả khi đổi phiên bản chuẩn hóa, chạy lại hay xử lý sự kiện đến trễ.

## 2. Vấn đề: bằng nhau về hiển thị chưa chắc bằng nhau về dữ liệu

Hãy xem các chuỗi biểu diễn mã khách hàng:

```text
"C01"
" C01 "
"c01"
"C01\u00A0"          (có U+00A0 ở cuối: NO-BREAK SPACE)
"C\u200B01"          (có U+200B ở giữa: ZERO WIDTH SPACE)
```

Con người có thể nghĩ chúng cùng một mã. Nhưng chương trình so sánh `String.equals()` theo nội dung chuỗi nên chúng khác nhau. Ví dụ:

```java
Map<String, String> regionByCustomer = Map.of("C01", "Bắc");

regionByCustomer.get("C01");   // "Bắc"
regionByCustomer.get(" C01 "); // null
regionByCustomer.get("c01");   // null
```

Nếu dữ liệu đơn hàng dùng `" c01 "` còn bảng tham chiếu dùng `"C01"`, phép join bằng khóa chuỗi sẽ không khớp. Nếu nhóm theo trường `region` mà có `"Miền Bắc"`, `" Miền Bắc "` và `"Miền  Bắc"`, hệ thống có thể tạo **ba nhóm** thay vì một nhóm như yêu cầu.

Tuy nhiên, không phải mọi chuỗi trông giống nhau đều được phép gộp:

- Mã `"AB-01"` và `"AB01"` có thể đại diện hai mặt hàng khác nhau.
- Hai tên người chỉ khác dấu hoặc cách viết hoa có thể cần được giữ nguyên.
- Dấu cách trong văn bản tự do, địa chỉ, biểu thức hoặc mật khẩu có thể mang ý nghĩa.
- Ký tự vô hình trong mã định danh có thể do lỗi nhập liệu hoặc do hành vi giả mạo; không nên âm thầm xóa nếu chưa có quy tắc nghiệp vụ.

**Chuẩn hóa** là áp dụng một tập quy tắc có công bố để biến các biểu diễn tương đương về **dạng chuẩn (*canonical representation*)**. Quy tắc phải bảo toàn ý nghĩa của trường và ghi nhận các giá trị không thể chuẩn hóa an toàn.

## 3. Những loại khoảng trắng cần nhận biết

Trong Java, chuỗi là dãy đơn vị mã UTF-16. Các ký tự được người dùng nhìn như “khoảng trắng” không phải lúc nào cũng là cùng một mã Unicode.

| Ký tự | Unicode | Ví dụ nguồn | Lưu ý |
|---|---|---|---|
| SPACE thông thường | `U+0020` | `" A "` | Dấu cách thường thấy |
| TAB | `U+0009` | `"A\tB"` | Xuất hiện khi đọc TSV, copy/paste |
| LF / CR | `U+000A` / `U+000D` | Dữ liệu nhiều dòng | Có thể là dấu ngắt dòng có ý nghĩa |
| NO-BREAK SPACE | `U+00A0` | Copy từ web hoặc trình soạn thảo | `strip()` không loại bỏ ký tự này ở rìa trong Java |
| NARROW NO-BREAK SPACE | `U+202F` | Khoảng trắng không ngắt dòng hẹp | Cũng cần chính sách riêng |
| IDEOGRAPHIC SPACE | `U+3000` | Văn bản Đông Á | Có thể được xử lý bằng `strip()` |
| ZERO WIDTH SPACE | `U+200B` | Một số nội dung sao chép từ web | Là ký tự định dạng vô hình, không phải space thông thường |
| ZERO WIDTH NO-BREAK SPACE/BOM | `U+FEFF` | Đôi khi ở đầu văn bản | Cần phân biệt BOM của tệp với ký tự trong dữ liệu |

**Ba câu hỏi cần quyết định riêng:**

1. Có **bỏ khoảng trắng đầu/cuối** không? Thường có với mã định danh và trường chọn sẵn.
2. Có **gộp khoảng trắng liên tiếp trong chuỗi** thành một dấu cách không? Có thể phù hợp với nhãn hiển thị, nhưng không nhất thiết với mã, tên hoặc văn bản tự do.
3. Có **xóa ký tự vô hình, khoảng trắng không ngắt hoặc dấu điều khiển** không? Chỉ khi đã có quy tắc và kiểm tra việc đó không làm gộp nhầm hai giá trị khác nhau.

### `trim()` khác `strip()`

Trong Java:

```java
String text = "\u00A0  C01  \u00A0";

System.out.println("[" + text.trim() + "]");
System.out.println("[" + text.strip() + "]");
```

Ở ví dụ này, cả hai phương thức đều **giữ `U+00A0` ở hai đầu**. Nguyên nhân khác nhau:

- `trim()` loại các đơn vị mã ở đầu/cuối có giá trị không lớn hơn `U+0020`; đây là quy tắc lịch sử và không phải xử lý toàn bộ khoảng trắng Unicode.
- `strip()` (Java 11+) dùng `Character.isWhitespace` theo Unicode, xử lý nhiều loại dấu cách hơn `trim()` nhưng **không bao gồm** một số khoảng trắng không ngắt như `U+00A0` và `U+202F`.
- `stripLeading()` và `stripTrailing()` chỉ xử lý một phía, hữu ích khi định dạng quy định chỉ được bỏ bên trái hoặc bên phải.
- `isBlank()` kiểm tra chuỗi rỗng hoặc toàn ký tự được `Character.isWhitespace` công nhận; một chuỗi chỉ chứa `U+00A0` không nhất thiết được coi là blank.

Để xử lý `U+00A0` tại ranh giới, có thể **chuyển có chủ đích** sang dấu cách thường rồi gọi `strip()`, nhưng cần quy định cách xử lý cả khi nó nằm **giữa** hai ký tự.

### Regex và khoảng trắng Unicode

`String.replaceAll("\\s+", " ")` thường được dùng để gộp khoảng trắng. Trong Java regex, `\\s` mặc định có phạm vi chủ yếu là khoảng trắng ASCII; để dùng lớp ký tự Unicode có thể bật cờ `UNICODE_CHARACTER_CLASS`:

```java
String input = "  Miền\u00A0   Bắc\t";
String cleaned = input.replaceAll("(?U)\\s+", " ").strip();
System.out.println(cleaned); // Miền Bắc
```

`(?U)` kích hoạt chế độ lớp ký tự Unicode cho biểu thức chính quy. Quy tắc này **có thể thay cả dấu xuống dòng**, nên chỉ sử dụng khi hợp đồng cho phép làm phẳng nội dung thành một dòng. Đặc biệt, việc gộp khoảng trắng phải thực hiện trước/sau xử lý Unicode và validation theo thứ tự đã công bố; không tùy tiện “làm sạch tất cả”.

## 4. Chuẩn hóa Unicode: chữ trông giống nhau có thể có mã khác nhau

Một ký tự có dấu có thể được mã hóa bằng **một code point có sẵn** hoặc **chữ cơ sở + dấu kết hợp**. Ví dụ:

```text
"Café"       : chữ é có thể là U+00E9
"Cafe\u0301" : chữ e (U+0065) + dấu sắc kết hợp (U+0301)
```

Hai chuỗi thường hiển thị giống nhau, nhưng không nhất thiết bằng nhau theo `String.equals()` trước khi chuẩn hóa Unicode.

Java hỗ trợ `java.text.Normalizer`:

```java
import java.text.Normalizer;

String a = "Café";
String b = "Cafe\u0301";

System.out.println(a.equals(b)); // false
System.out.println(
    Normalizer.normalize(a, Normalizer.Form.NFC)
        .equals(Normalizer.normalize(b, Normalizer.Form.NFC))
); // true
```

| Dạng | Ý nghĩa | Khi nào cân nhắc |
|---|---|---|
| **NFC** | Dạng tổng hợp chuẩn tắc nếu có thể | Phù hợp để thống nhất biểu diễn Unicode của văn bản hợp lệ |
| **NFD** | Dạng phân rã chuẩn tắc | Khi cần xử lý theo ký tự cơ sở và dấu kết hợp |
| **NFKC** | Chuẩn hóa tương thích và tổng hợp | Có thể gộp các ký tự tương thích về biểu diễn khác; chỉ dùng nếu nghiệp vụ cho phép |
| **NFKD** | Phân rã tương thích | Phù hợp với một số tác vụ tìm kiếm/biến đổi đặc thù, không mặc định cho dữ liệu gốc |

**NFC** là lựa chọn khởi đầu hợp lý cho nhiều chuỗi Unicode cần bảo toàn chữ có dấu. **NFKC/NFKD** có thể thay đổi những khác biệt về kiểu chữ, ký hiệu, độ rộng hoặc biểu diễn tương thích và vì thế có thể tạo **va chạm khóa**. Không được áp dụng NFKC cho mã định danh, tên riêng hoặc dữ liệu pháp lý khi chưa có quyết định của chủ sở hữu dữ liệu.

**Không tự bỏ dấu tiếng Việt** để tạo dạng chuẩn cho tên người hoặc địa danh. Ví dụ `"Hòa"` và `"Hoa"` không nhất thiết chỉ là hai cách viết của một giá trị. Việc tìm kiếm không phân biệt dấu có thể là một **chỉ mục tìm kiếm riêng**, trong khi giá trị gốc vẫn được lưu.

### Viết hoa, viết thường và locale

`toUpperCase()`/`toLowerCase()` nếu không truyền `Locale` có thể phụ thuộc locale mặc định của môi trường. Với **mã kỹ thuật ASCII** mà hợp đồng quy định không phân biệt hoa thường:

```java
String normalizedId = "c01".toUpperCase(Locale.ROOT); // C01
```

`Locale.ROOT` giúp quy tắc ổn định giữa các máy. Tuy nhiên, chuyển hoa/thường **không phải phép biến đổi một-một với mọi ký tự Unicode**; có ký tự khi đổi chữ hoa có thể mở rộng thành nhiều ký tự. Vì thế, nếu mã được phép chứa **chỉ ASCII chữ/số/gạch nối**, nên kiểm tra tập ký tự cho phép trước khi đổi hoa/thường, tránh tự tạo một mã mới từ chuỗi ngoài miền hợp lệ.

Dùng `equalsIgnoreCase()` không tự giải quyết đồng nhất Unicode, chuẩn hóa tổ hợp hay mọi quy tắc chữ hoa/thường theo ngôn ngữ. Cần chọn rõ **so sánh mã định danh** hay **so sánh ngôn ngữ tự nhiên**.

## 5. Một hàm chuẩn hóa không phù hợp cho mọi trường

Hợp đồng nên chỉ rõ **cột nào được đổi**, **đổi thế nào**, **điều kiện từ chối** và **nên giữ bản gốc hay không**.

| Loại trường | Quy tắc đề xuất trong ví dụ | Những điều không nên tự làm |
|---|---|---|
| `orderId`, `customerId` | Chuyển khoảng trắng không ngắt đã liệt kê thành dấu cách, bỏ biên, yêu cầu ASCII `[A-Za-z0-9-]+`, rồi viết hoa `Locale.ROOT` | Xóa toàn bộ khoảng trắng bên trong, tự chuyển ký tự ngoài ASCII thành mã hợp lệ |
| `status` | Bỏ khoảng trắng biên, viết hoa `Locale.ROOT`, kiểm tra thuộc tập cho phép | Thay trạng thái lạ bằng `PAID` hoặc bỏ qua lỗi |
| Nhãn khu vực | Bỏ khoảng trắng biên, gộp khoảng trắng Unicode liên tiếp, áp dụng NFC | Tự bỏ dấu, dịch ngôn ngữ hoặc biến nhãn thành khóa định danh |
| Tên người/tên công ty | Có thể áp dụng NFC và kiểm tra Unicode, nhưng chính sách khoảng trắng cần được chủ dữ liệu duyệt | Tự bỏ dấu, gộp các từ hoặc đổi cách viết mà không lưu giá trị gốc |
| Địa chỉ nhiều dòng | Quy tắc riêng cho dấu xuống dòng và dấu cách | Gộp mọi newline thành một khoảng trắng nếu cần giữ cấu trúc |
| Văn bản tự do | Ưu tiên giữ nguyên, có thể tạo bản hiển thị/tìm kiếm phụ | Xóa dấu câu, thay mọi khoảng trắng hoặc “sửa chính tả” một cách ngầm định |
| Mật khẩu, chữ ký, token, mã xác thực | Giữ nguyên byte/chuỗi theo giao thức bảo mật tương ứng | Áp dụng `strip()` hoặc case folding tùy tiện |
| Số tiền/ngày dạng chuỗi | Bỏ biên theo định dạng nguồn rồi parse sang kiểu được quy định | Gộp hoặc xóa mọi dấu cách làm số/giờ đổi nghĩa |

Một thiết kế thường lưu đồng thời:

- **`rawValue`**: giá trị nhận được ban đầu, phục vụ đối soát và sửa dữ liệu.
- **`canonicalValue`**: giá trị đã chuẩn hóa theo một quy tắc cụ thể, dùng cho join/khóa nhóm.
- **`normalizationVersion`**: phiên bản của quy tắc đã áp dụng.
- **`validationResult`**: chấp nhận, từ chối hoặc cần xem xét với mã lỗi cụ thể.

Không phải hệ thống nào cũng phải lưu mọi bản gốc vĩnh viễn. Thời hạn lưu và quyền truy cập phải phù hợp với loại dữ liệu; mục tiêu là **có đường truy nguyên**, không làm lộ dữ liệu không cần thiết.

## 6. Thứ tự các bước trong pipeline

Một trình tự tham khảo cho **mã đơn và mã khách**:

```mermaid
flowchart LR
    A["Nguồn: CSV / JSON / API / event"] --> B["Kiểm tra kiểu và giá trị null"]
    B --> C["Chuẩn hóa khoảng trắng theo trường"]
    C --> D["Chuẩn hóa biểu diễn Unicode nếu cho phép"]
    D --> E["Kiểm tra tập ký tự/miền giá trị"]
    E --> F["Tạo khóa chuẩn"]
    F --> G["Phát hiện trùng hoặc xung đột"]
    G --> H["Lọc, join, gom nhóm, tổng hợp"]
    E -->|không hợp lệ| Q["Bản ghi lỗi + mã nguyên nhân"]
    G -->|xung đột| Q
```

Một vài lựa chọn thứ tự quan trọng:

1. **Kiểm tra `null` trước:** gọi `strip()` trực tiếp trên `null` gây `NullPointerException`.
2. **Đổi khoảng trắng có chủ đích rồi mới `strip()`:** với `U+00A0` ở đầu/cuối, `strip()` đơn thuần chưa đủ.
3. **Kiểm tra ID trong miền cho phép trước khi đổi chữ hoa:** tránh sự thay đổi ngoài ý muốn của ký tự Unicode không thuộc định nghĩa mã.
4. **Chống trùng trên khóa đã chuẩn hóa:** `" o-01 "` và `"O-01"` cần được phát hiện là trùng nếu hợp đồng coi chúng cùng ID.
5. **Chuẩn hóa hai phía của join cùng quy tắc:** chỉ sửa khóa phía đơn hàng mà không sửa khóa bảng khách có thể vẫn không khớp.
6. **Giữ bằng chứng trước khi tổng hợp:** sau khi `groupingBy`, thông tin từng giá trị thô có thể không còn; khó truy nguyên bản ghi bị mất hoặc bị nhân.

### Ba tính chất nên kiểm tra của hàm chuẩn hóa

- **Tính xác định:** cùng giá trị và cùng version của chính sách tạo cùng giá trị chuẩn, không phụ thuộc locale mặc định hay đồng hồ hệ thống.
- **Tính lặp ổn định (*idempotence*):** lý tưởng là `N(N(x)) = N(x)` đối với mọi giá trị đã chuẩn hợp lệ. Điều này giúp chạy lại không tự làm biến dạng dữ liệu.
- **Không gộp nhầm:** nếu hai giá trị thô khác nhau sau chuẩn hóa trở thành cùng khóa, phải có chính sách xác định đó là **hai biểu diễn tương đương**, **bản ghi trùng** hay **xung đột cần xử lý**.

Không thể chỉ nhìn vào ba tính chất để kết luận quy tắc đúng nghiệp vụ. Ví dụ hàm xóa mọi dấu cách có thể xác định và idempotent nhưng lại biến `"AB 01"` thành `"AB01"`, gây trùng ngoài ý muốn.

## 7. Java 17: chuẩn hóa chuỗi trước khi lọc, join và tổng hợp

Ví dụ dưới đây mô phỏng một lô đơn hàng và bảng khách hàng trong bộ nhớ. Các hàm chuẩn hóa không đọc database, không ghi log và không sửa trực tiếp bản ghi gốc; kết quả lỗi được ghi riêng tại bước điều phối.

**Hợp đồng mẫu:** `orderId`/`customerId` là mã ASCII chữ/số/gạch nối không phân biệt hoa thường; chấp nhận `U+00A0` và `U+202F` như dấu cách ở biên; không tự xóa `U+200B` bên trong mã. Nhãn khu vực là văn bản Unicode, được chuẩn hóa khoảng trắng và NFC nhưng **giữ nguyên dấu và cách viết hoa**. Tiền là VND nguyên dương; ngày theo `yyyy-MM-dd`; trạng thái chỉ có `PAID`/`CANCELLED`. Bản trùng `orderId` trong lô được giữ một bản nếu nội dung chuẩn hóa giống hệt; bản xung đột cần xử lý riêng.

```java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class StringNormalizationDemo {
    record RawOrder(String orderId, String customerId,
                    String statusText, String amountText, String dayText) {}

    record Order(String orderId, String customerId,
                 String status, BigDecimal amount, LocalDate day) {}

    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Order order) implements ParseResult {}
    record Rejected(String code) implements ParseResult {}

    // Chỉ thay 2 ký tự không ngắt đã công bố; sau đó strip khoảng trắng biên.
    static String stripKnownBoundarySpaces(String input) {
        if (input == null) return null;
        return input.replace('\u00A0', ' ')
                    .replace('\u202F', ' ')
                    .strip();
    }

    // Khóa định danh: kiểm tra ASCII trước khi đổi sang chữ hoa.
    static String normalizeId(String raw) {
        String value = stripKnownBoundarySpaces(raw);
        if (value == null || !value.matches("[A-Za-z0-9-]+"))
            return null;
        return value.toUpperCase(Locale.ROOT);
    }

    // Nhãn hiển thị: gộp khoảng trắng Unicode, dùng dạng NFC, giữ nguyên dấu.
    static String normalizeRegion(String raw) {
        String value = stripKnownBoundarySpaces(raw);
        if (value == null) return null;
        String collapsed = value.replaceAll("(?U)\\s+", " ");
        String normalized = Normalizer.normalize(
            collapsed, Normalizer.Form.NFC);
        return normalized.isBlank() ? null : normalized;
    }

    static ParseResult parse(RawOrder raw) {
        if (raw == null) return new Rejected("NULL_RECORD");

        String orderId = normalizeId(raw.orderId());
        String customerId = normalizeId(raw.customerId());
        String status = stripKnownBoundarySpaces(raw.statusText());

        if (orderId == null)
            return new Rejected("INVALID_ORDER_ID");
        if (customerId == null)
            return new Rejected("INVALID_CUSTOMER_ID");
        if (status == null)
            return new Rejected("MISSING_STATUS");

        status = status.toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED"))
            return new Rejected("INVALID_STATUS");

        String money = stripKnownBoundarySpaces(raw.amountText());
        if (money == null || !money.matches("[0-9]+"))
            return new Rejected("INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(money);
        if (amount.signum() <= 0)
            return new Rejected("INVALID_AMOUNT");

        String dayText = stripKnownBoundarySpaces(raw.dayText());
        if (dayText == null) return new Rejected("MISSING_DAY");

        try {
            return new Accepted(new Order(orderId, customerId,
                status, amount, LocalDate.parse(dayText)));
        } catch (DateTimeParseException ex) {
            return new Rejected("INVALID_DAY");
        }
    }

    public static void main(String[] args) {
        // Cùng một quy tắc được áp dụng cho khóa của bảng tham chiếu.
        Map<String, String> rawRegions = Map.of(
            " c01\u00A0", " Miền\u00A0   Bắc ",
            "C02", "Nam"
        );
        Map<String, String> regions = new HashMap<>();
        for (var entry : rawRegions.entrySet()) {
            String key = normalizeId(entry.getKey());
            String region = normalizeRegion(entry.getValue());

            if (key == null || region == null
                    || regions.putIfAbsent(key, region) != null)
                throw new IllegalArgumentException(
                    "Invalid or duplicate customer reference");
        }

        List<RawOrder> input = List.of(
            new RawOrder(" O-01 ", " c01 ", " paid ",
                "100000", "2026-11-01"),
            new RawOrder("o-02", "C02", "PAID",
                "60000", "2026-11-01"),
            new RawOrder("O-03", "C01", "CANCELLED",
                "90000", "2026-11-01"),
            new RawOrder("O-04", "C99", "PAID",
                "20000", "2026-11-01"),
            new RawOrder("O-05", "C01\u200B", "PAID",
                "40000", "2026-11-01"),
            new RawOrder("O-06", "C01", "PAID",
                "abc", "2026-11-01"),
            new RawOrder("O-07", "c01", "paid",
                "20000", "2026-11-01"),
            new RawOrder(" O-01\u00A0", "C01", "PAID",
                "100000", "2026-11-01")
        );

        Map<String, Order> unique = new LinkedHashMap<>();
        List<String> invalid = new ArrayList<>();
        int parsedOk = 0, duplicate = 0, conflicting = 0;

        for (int i = 0; i < input.size(); i++) {
            ParseResult parsed = parse(input.get(i));
            if (parsed instanceof Rejected error) {
                invalid.add("row=" + (i + 1) + " " + error.code());
                continue;
            }

            parsedOk++;
            Order order = ((Accepted) parsed).order();
            Order previous = unique.putIfAbsent(order.orderId(), order);
            if (previous != null) {
                if (previous.equals(order)) {
                    duplicate++;
                } else {
                    conflicting++;
                    invalid.add("row=" + (i + 1)
                        + " CONFLICTING_DUPLICATE");
                }
            }
        }

        List<Order> paid = unique.values().stream()
            .filter(order -> order.status().equals("PAID"))
            .toList();

        List<Order> joined = paid.stream()
            .filter(order -> regions.containsKey(order.customerId()))
            .toList();

        Map<GroupKey, Totals> report = joined.stream().collect(
            Collectors.groupingBy(
                o -> new GroupKey(o.day(),
                    regions.get(o.customerId())),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    o -> new Totals(1L, o.amount()),
                    (a, b) -> new Totals(
                        a.count() + b.count(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        System.out.printf(
            "raw=%d valid=%d invalid=%d duplicate=%d conflict=%d unique=%d%n",
            input.size(), parsedOk, invalid.size() - conflicting,
            duplicate, conflicting, unique.size());
        System.out.printf(
            "paid=%d unmatched=%d included=%d groups=%d%n",
            paid.size(), paid.size() - joined.size(),
            joined.size(), report.size());

        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) ->
                    e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf(
                "%s | %s | %d | %s%n",
                e.getKey().day(), e.getKey().region(),
                e.getValue().count(),
                e.getValue().revenue().toPlainString()));

        invalid.forEach(System.out::println);
    }
}
```

**Kết quả dự kiến:**

```text
raw=8 valid=6 invalid=2 duplicate=1 conflict=0 unique=5
paid=4 unmatched=1 included=3 groups=2
2026-11-01 | Miền Bắc | 2 | 120000
2026-11-01 | Nam | 1 | 60000
row=5 INVALID_CUSTOMER_ID
row=6 INVALID_AMOUNT
```

Giải thích theo từng bước:

1. **`raw=8`:** có tám bản ghi đầu vào, gồm cả dữ liệu thừa khoảng trắng, khác chữ hoa/thường và một bản trùng.
2. **`valid=6`, `invalid=2`:** `O-05` chứa `U+200B` bên trong `customerId` nên bị từ chối; `O-06` chứa tiền `"abc"` nên bị từ chối.
3. **`duplicate=1`:** bản ghi cuối có ID `" O-01\u00A0"` được chuẩn hóa thành `O-01` và trùng hoàn toàn về nội dung với bản ghi đầu, do đó không được cộng hai lần.
4. **`unique=5`:** còn năm đơn hợp lệ duy nhất; trong đó một đơn `CANCELLED`, còn bốn đơn `PAID`.
5. **`unmatched=1`:** `O-04` mang khách hàng `C99` không tồn tại trong bảng tham chiếu, nên bị loại khỏi kết quả inner join.
6. **`included=3`:** ba đơn còn lại được tính thành hai nhóm, tổng doanh thu `120000 + 60000 = 180000` VND.

**Đẳng thức đối soát theo nhánh:**

```text
raw = invalid + duplicate + conflict + businessFiltered
      + unmatched + included
    = 2 + 1 + 0 + 1 + 1 + 3
    = 8

SUM(group.count) = included = 3
SUM(group.revenue) = 120000 + 60000 = 180000
```

Số tiền của các đơn `PAID` hợp lệ sau khử trùng nhưng **trước join** là `200000` VND; chênh lệch `20000` là đơn `O-04` thiếu khách hàng tham chiếu. Đây là điều cần ghi rõ khi công bố báo cáo, vì phép chuẩn hóa đúng vẫn không tự đảm bảo bảng tham chiếu đầy đủ.

**Giới hạn của ví dụ:** chính sách “giữ bản đầu tiên theo `orderId`, loại bản trùng y hệt, cách ly bản trùng xung đột” phù hợp với một snapshot đơn giản. Nếu có phiên bản đơn hàng hoặc sự kiện sửa/hủy, phải dùng `version`, thời gian hiệu lực và quy tắc điều chỉnh tiền. Bảng tham chiếu ở đây kiểm tra xung đột khóa sau chuẩn hóa; hệ thống thật nên đưa bản tham chiếu lỗi vào luồng xử lý riêng thay vì chỉ ném exception.

## 8. Chuẩn hóa chuỗi và tính đúng của phép join, group

### 8.1. Hai phía của join phải dùng cùng hợp đồng

Giả sử phía đơn hàng áp dụng `strip().toUpperCase(Locale.ROOT)`, còn phía khách hàng chỉ giữ nguyên chuỗi đầu vào. Khóa `" c01 "` có thể trở thành `"C01"` ở một phía nhưng vẫn là `" c01 "` ở phía kia; phép join vẫn thất bại.

Quy tắc phải xác định **đúng phạm vi khóa**: cùng thuật toán cho cùng loại mã và cùng phiên bản. Nếu các nguồn có ý nghĩa ID khác nhau, nên có adapter chuyển đổi mã nguồn sang **khóa chung** được kiểm soát, không gộp tùy tiện.

### 8.2. Chuẩn hóa có thể làm giảm số khóa phân biệt

Ví dụ:

| Giá trị thô | Mã chuẩn theo hợp đồng | Hệ quả |
|---|---|---|
| `" O-01 "` | `O-01` | Trùng với bản đã có `O-01` |
| `"o-01"` | `O-01` | Cần kiểm tra duplicate/phiên bản |
| `"O 01"` | Bị từ chối | Hợp đồng không cho khoảng trắng trong ID |
| `"O\u200B-01"` | Bị từ chối | Không âm thầm xóa ký tự vô hình |
| `"O-01\u00A0"` | `O-01` | Dấu không ngắt được xử lý rõ ràng ở biên |

Nếu chuẩn hóa cho hai giá trị thành cùng `canonicalId`, đó là một **collision cần có chính sách**. Có thể là bản gửi lặp hợp lệ, hai nguồn dùng chung ID hoặc bản ghi xung đột. Đơn thuần gọi `distinct()` hoặc `Collectors.toMap(..., (a,b)->a)` sẽ ẩn mất điều gì đã xảy ra nếu không có bộ đếm và log lỗi thích hợp.

### 8.3. Phân biệt khóa chuẩn và nhãn hiển thị

Một khu vực có thể có `regionCode="NORTH"` và `regionName="Miền Bắc"`. Nếu nghiệp vụ cho phép, nên dùng **mã ổn định** làm khóa join/group, còn tên hiển thị là thuộc tính có thể thay đổi. Nếu dùng tên khu vực làm khóa nhóm, cần xử lý việc thay tên, dấu, khoảng trắng và quy tắc Unicode thật chặt.

Một báo cáo được tính bằng `regionCode` có thể trình bày bằng nhãn theo version tham chiếu, tránh phải tính lại chỉ vì một tên khu vực được sửa định dạng.

## 9. Khi nào cần giữ khoảng trắng nguyên trạng?

Không phải cứ thấy hai dấu cách liên tiếp là lỗi. Hãy xét:

- **Dữ liệu định dạng cố định:** một số giao thức dùng vị trí ký tự để phân tách các trường.
- **Văn bản nhiều dòng:** dấu xuống dòng phân chia đoạn hoặc ý nghĩa, việc thay thành một space làm mất thông tin.
- **Địa chỉ hoặc mô tả pháp lý:** cách viết và dấu câu có thể là một phần của hồ sơ đã được phê duyệt.
- **Mã và thông tin bảo mật:** chữ ký số, token hay mật khẩu phải giữ chính xác theo hợp đồng xác thực.
- **Ngôn ngữ tự nhiên:** khoảng trắng đặc biệt, dấu kết hợp và hình thức chữ có thể mang ý nghĩa trong một số ngữ cảnh.

Với các trường này, có thể thiết kế **hai biểu diễn**: bản gốc để lưu/hiển thị chính thức và bản chuẩn cho tìm kiếm hoặc đối sánh. Cần kiểm tra người dùng có được phép tìm kiếm bỏ dấu, không phân biệt hoa thường hay thu gọn khoảng trắng hay không; các tính năng đó thường thuộc **chính sách tìm kiếm**, không phải quy tắc thay đổi dữ liệu gốc.

## 10. Batch, streaming và phân tán: thay đổi cách xử lý nhưng giữ nguyên hợp đồng

| Khía cạnh | Batch | Streaming | Xử lý phân tán |
|---|---|---|---|
| **Nguồn** | File, snapshot hoặc truy vấn hữu hạn | Sự kiện tiếp tục đến, có thể phát lại | Nhiều partition/worker/nút |
| **Chuẩn hóa chuỗi** | Áp dụng trước khử trùng và join trong một lô | Áp dụng trước chọn khóa, phân vùng và cập nhật state | Mọi worker phải dùng cùng version/quy tắc |
| **Khử trùng** | Có thể kiểm tra toàn snapshot | State theo `eventId` hoặc khóa nghiệp vụ; retention/TTL | Cùng khóa cần được định tuyến nhất quán |
| **Khóa nhóm** | Một tập nhóm hữu hạn theo lô | Key + window theo event time | Phân phối/shuffle theo khóa chuẩn |
| **Lỗi** | Tệp/bảng lỗi gắn `runId` | Dead-letter/side output, retry có giới hạn | Tổng hợp lỗi từ tất cả worker |
| **Kiểm chứng** | Snapshot + tổng đối soát | Replay, late events, watermark, checkpoint | Kiểm tra kết quả sau partition và merge |

### 10.1. Streaming: chuẩn hóa trước khi phân vùng theo khóa

Nếu sự kiện của cùng khách hàng có `customerId=" C01 "` và `"c01"`, phân vùng trên chuỗi thô có thể đưa chúng tới **hai partition khác nhau**. Hệ thống có thể giữ hai state riêng, làm sai tổng khi cần một khóa khách hàng duy nhất.

Một luồng xử lý theo khóa nên được thiết kế như:

```text
Event thô
  -> parse + canonicalize customerId (contractVersion cố định)
  -> validate / quarantine
  -> deduplicate theo eventId hoặc khóa nghiệp vụ
  -> keyBy(canonicalCustomerId)
  -> join / window / aggregate với state theo khóa chuẩn
  -> sink idempotent + đối soát
```

State chống trùng và số liệu tích lũy phải được quản lý theo chính sách thời gian. Nếu nguồn gửi lại sự kiện sau checkpoint, chỉ chuẩn hóa khóa vẫn chưa đủ chống cộng trùng. Cần điều phối tiến độ đọc, state và sink; tuyên bố `exactly-once` phải xét phạm vi engine và kết nối thực tế.

### 10.2. Thay version chuẩn hóa có thể thay đổi vị trí state

Giả sử phiên bản V1 coi `" C01 "` và `"C01"` là hai khóa khác nhau, còn V2 gộp chúng. Khi nâng cấp một streaming job đang giữ state:

- Một số khóa cũ có thể cần **di chuyển và hợp nhất state**.
- `groupBy` hoặc join trước/sau nâng cấp có thể cho số nhóm khác nhau.
- Dữ liệu trong message log đã lưu vẫn mang biểu diễn cũ; replay với luật mới có thể tạo báo cáo khác.
- Nếu có thay đổi phân vùng theo hash, các sự kiện của cùng khách có thể chuyển sang worker khác.

Vì vậy phải **version hóa chính sách**, quyết định migration hoặc xây dựng lại state từ nguồn/snapshot xác định, kiểm tra tổng trước/sau và có kế hoạch hiệu chỉnh báo cáo đã công bố. Đây là vấn đề về **hợp đồng dữ liệu và trạng thái**, không chỉ thay một lời gọi `strip()`.

### 10.3. Backpressure và chi phí của phép chuẩn hóa

Chuẩn hóa chuỗi thường có chi phí CPU, cấp phát đối tượng và có thể tốn bộ nhớ, nhất là khi xử lý Unicode trên dữ liệu lớn. Khi tốc độ nguồn vượt tốc độ xử lý, streaming engine cần **backpressure**, giới hạn đồng thời và theo dõi lag; trong batch cần đo throughput, heap/GC và số bản ghi lỗi.

Có thể tránh thao tác lặp bằng cách chuẩn hóa **một lần tại ranh giới hợp lý** rồi truyền bản ghi chuẩn đến các phép join/group, thay vì gọi `strip()`/regex nhiều lần trong mọi toán tử. Với nguồn lớn hơn RAM, đọc tuần tự hoặc theo chunk và chỉ giữ state cần thiết; việc dùng `Stream API` không tự giảm bộ nhớ của những `List` đã được nạp toàn bộ.

## 11. Thiết kế kiểm chứng cho chuẩn hóa chuỗi

Chỉ kiểm tra rằng một chuỗi đầu vào “trông đẹp hơn” là chưa đủ. Bộ kiểm tra nên bao gồm:

1. **Khoảng trắng biên:** thử SPACE, TAB, `U+00A0`, `U+202F` và một số ký tự Unicode khác theo hợp đồng.
2. **Khoảng trắng giữa từ:** thử nhiều SPACE, TAB và newline; xác minh những trường được phép gộp, những trường phải giữ nguyên.
3. **Biểu diễn Unicode:** thử `"Café"` và `"Cafe\u0301"`; cả hai về NFC như nhau, không làm mất dấu.
4. **Không gộp nhầm:** `"AB 01"`, `"AB01"`, `"AB\u200B01"` phải được xử lý đúng như chính sách, không âm thầm thành một ID.
5. **Kiểm tra `null` và rỗng:** `null`, `""`, `"   "` và NBSP toàn chuỗi cần có kết quả rõ ràng.
6. **Collision:** hai bản ghi khác nhau có cùng ID sau chuẩn hóa phải được thống kê; xung đột dữ liệu phải được xử lý theo quy tắc.
7. **Tính lặp ổn định:** chạy lại chuẩn hóa trên chính giá trị chuẩn không làm thay đổi nó.
8. **Join hai phía:** chuẩn hóa cùng hợp đồng ở đơn hàng và bảng khách; kiểm tra số bản ghi không khớp và phát hiện khóa tham chiếu trùng sau chuẩn hóa.
9. **Nhóm và tổng:** `SUM(group.count)` bằng số dòng được nhận, `SUM(revenue)` bằng tổng tiền của đúng tập đó.
10. **Version và replay:** cùng snapshot cùng version cho cùng kết quả; đổi version có báo cáo ảnh hưởng trước khi công bố.

### Đo lường chất lượng dữ liệu

Nên theo dõi các chỉ số có thể giải thích:

| Chỉ số | Ý nghĩa |
|---|---|
| `input_count` | Số bản ghi nhận được |
| `normalized_key_changed_count` | Bao nhiêu khóa thay đổi sau chuẩn hóa |
| `invalid_unicode_or_id_count` | Bao nhiêu bản ghi vi phạm tập ký tự hoặc quy tắc định danh |
| `normalization_collision_count` | Số lần hai biểu diễn hoặc dòng khác nhau cùng rơi vào một khóa |
| `duplicate_identical_count` | Bản lặp hoàn toàn giống sau chuẩn hóa |
| `conflicting_duplicate_count` | Bản có cùng khóa nhưng khác nội dung |
| `unmatched_join_count` | Khóa đã chuẩn hóa nhưng vẫn không có bản tham chiếu |
| `output_group_count` / `output_revenue` | Quy mô và tổng kết quả sau xử lý |

Gắn metric với `sourceVersion`, `normalizationVersion`, `runId` hoặc khoảng thời gian. Nếu cần lưu ví dụ giá trị lỗi, tránh đưa thông tin nhạy cảm vào log công khai; dùng định danh nguồn/offset hoặc kho cách ly có quyền truy cập phù hợp.

### Ví dụ phép kiểm tra trong Java

```java
String once = normalizeRegion("  Miền\u00A0  Bắc ");
String twice = normalizeRegion(once);
if (!Objects.equals(once, twice)) {
    throw new AssertionError("Normalization is not idempotent");
}

if (!"C01".equals(normalizeId(" c01\u00A0"))) {
    throw new AssertionError("Boundary whitespace normalization failed");
}

if (normalizeId("C\u200B01") != null) {
    throw new AssertionError("An invisible character was silently accepted");
}
```

Đoạn này dùng các phương thức đã định nghĩa trong lớp `StringNormalizationDemo` ở phần trước (khi đặt vào cùng lớp hoặc truy cập đúng tên lớp). Chúng chỉ kiểm tra **một số trường hợp đã chọn**, không thay thế bộ kiểm thử cho toàn bộ miền Unicode hoặc hợp đồng của hệ thống thực tế.

## 12. Lỗi thiết kế thường gặp

- Dùng `trim()` và nghĩ rằng mọi khoảng trắng Unicode đã biến mất.
- Gọi `strip()` trên `null` và để một bản ghi lỗi làm dừng cả lô.
- Xóa toàn bộ khoảng trắng trong ID, khiến hai mã nghiệp vụ khác nhau trở thành một.
- Dùng regex `\\s+` mà không xác định có xử lý Unicode, TAB, NBSP hoặc newline hay không.
- Bỏ toàn bộ dấu tiếng Việt để “chuẩn hóa”, làm thay đổi tên riêng hoặc nhãn nghiệp vụ.
- Dùng NFKC trên mọi trường mà không kiểm tra nguy cơ gộp những ký tự tương thích.
- Chuyển hoa/thường phụ thuộc locale mặc định, khiến hai máy chuẩn hóa khác nhau.
- Chuẩn hóa chỉ một phía của join, hoặc chỉ chuẩn hóa dữ liệu mới mà quên dữ liệu lịch sử.
- Dùng `distinct()` để xóa trùng mà không phân biệt bản giống hệt và bản cùng khóa nhưng xung đột.
- Đổi quy tắc chuẩn hóa trong streaming nhưng không migrate state hoặc đánh giá tác động lên khóa phân vùng.
- Bỏ bản ghi lỗi im lặng; báo cáo vẫn chạy nhưng doanh thu thiếu mà không rõ nguyên nhân.
- Chuẩn hóa văn bản tự do, mật khẩu hoặc chữ ký số theo quy tắc dành cho mã định danh.

## 13. Bài tập tự luyện

1. Phân biệt `trim()` và `strip()` khi đầu vào có `U+00A0`, `U+3000` hoặc TAB. Tại sao vẫn cần quy tắc theo thuộc tính?
2. Chuỗi `"Miền\u00A0   Bắc"` nên được chuẩn hóa ra sao nếu là **nhãn khu vực**? Còn nếu là **văn bản người dùng cần lưu nguyên vẹn**?
3. Tại sao `"Café"` và `"Cafe\u0301"` có thể không bằng nhau trước khi NFC nhưng bằng nhau sau NFC? Có nên bỏ dấu để làm cho `"Cafe"` cũng bằng chúng không?
4. Với hai `orderId` `" AB-01 "` và `"AB-01"`, cần phân biệt bản lặp hoàn toàn giống với bản cùng khóa nhưng khác `amount` như thế nào?
5. Vì sao chuẩn hóa khóa chỉ tại phía đơn hàng chưa đủ khi bảng khách hàng cũng nhận dữ liệu thô từ nguồn khác?
6. Nếu chuẩn hóa theo V2 gộp thêm các dạng khoảng trắng mà V1 không gộp, điều gì có thể xảy ra với các state/window đã tồn tại trong streaming?
7. Hãy mở rộng `StringNormalizationDemo` để lưu `normalizationVersion` và thống kê `normalized_key_changed_count` mà vẫn giữ khả năng chạy lại có thể đối soát.
8. Một nguồn gửi 1 triệu bản ghi nhưng chỉ có 20 khu vực. Bạn sẽ tổ chức chuẩn hóa rồi gom nhóm thế nào để tránh giữ toàn bộ `List` trong bộ nhớ? Những thông tin lỗi nào vẫn phải được lưu?
9. Nếu pipeline phân tán dùng hai phiên bản ICU/Unicode hoặc quy tắc chuẩn hóa khác nhau giữa các worker, làm sao phát hiện chênh lệch và bảo vệ tính đúng của join, group và tổng hợp?

**Ghi nhớ:** Chuẩn hóa khoảng trắng và cách biểu diễn chuỗi là một phần của **hợp đồng dữ liệu**, ảnh hưởng trực tiếp đến khóa, join, chống trùng, số nhóm và kết quả tổng hợp. Trong Java, hãy dùng `strip`, regex Unicode, `Normalizer` và `Locale.ROOT` theo **quy tắc riêng cho từng trường**; kiểm tra và ghi nhận giá trị không hợp lệ thay vì xóa ký tự một cách mù quáng. Khi mở rộng sang batch, streaming và phân tán, phải giữ cùng phiên bản chuẩn hóa và kiểm chứng cả trạng thái, cửa sổ thời gian, điều tiết tải, xử lý lỗi và khả năng chạy lại.
