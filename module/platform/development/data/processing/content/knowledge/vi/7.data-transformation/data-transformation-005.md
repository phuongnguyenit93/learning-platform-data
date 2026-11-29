# Tách hoặc ghép chuỗi theo quy tắc có kiểm chứng

> **Chương:** Biến đổi dữ liệu  
> **Module:** `DATA_PROCESSING` — Thiết kế pipeline xử lý dữ liệu bằng chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API; phân biệt batch, streaming, xử lý phân tán và quản lý trạng thái, cửa sổ thời gian, điều tiết tải, lỗi, kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Xác định rõ **định dạng đầu vào, cấu trúc trường và quy tắc tách/ghép** trước khi dùng `split`, `join` hay biểu thức chính quy.
2. Giải thích sự khác nhau giữa dấu phân cách **ký tự literal** và **biểu thức chính quy**, nhất là trường rỗng ở đầu/cuối và dấu phân cách xuất hiện bên trong dữ liệu.
3. Viết công đoạn Java 17 chuyển bản ghi chuỗi thành bản ghi có kiểu, kiểm tra số cột, giá trị, thứ tự, khoảng trắng và mã lỗi.
4. Ghép các trường mà không mất dữ liệu bằng định dạng có quy tắc escape/quote hoặc mã hóa độ dài; phân biệt phép nối chuỗi với phép **join hai tập dữ liệu theo khóa**.
5. Kiểm chứng các tính chất như `decode(encode(fields)) == fields`, `parse(serialize(record)) == record` và đối soát số bản ghi.
6. Đưa phép tách/ghép vào pipeline sử dụng Java Collections và Stream API mà vẫn kiểm soát bộ nhớ, lỗi, tính nhất quán khi chạy batch, streaming và phân tán.

## 2. Tách và ghép chuỗi là một phần của hợp đồng dữ liệu

Một nguồn phát ra dòng:

```text
evt-01|c-01|PAID|120000
```

Ta có thể suy đoán bốn trường là `eventId`, `customerId`, `status` và `amountVnd`. Nhưng nếu không có hợp đồng, các câu hỏi sau vẫn chưa được trả lời: `|` là dấu phân cách literal hay ký tự của regex? Có cho phép `|` trong mã khách hàng không? Có giữ cột rỗng ở cuối không? Trạng thái `paid` và `PAID` có tương đương không? Khi có năm cột thì bỏ cột thừa hay coi là lỗi?

Đối với `DATA_PROCESSING`, phép tách/ghép cần tạo **bản ghi có thể tin cậy** để các bước lọc, biến đổi, gom nhóm, join và tổng hợp không phải tự suy đoán cấu trúc chuỗi.

```mermaid
flowchart LR
    A[(Nguồn: dòng / message)] --> B["Tách trường theo định dạng"]
    B --> C{"Kiểm tra cấu trúc"}
    C -->|Hợp lệ| D["Chuẩn hóa và đổi kiểu"]
    D --> E["Filter / map / group / join / aggregate"]
    E --> F["Ghép / serialize theo chuẩn đầu ra"]
    F --> G[(Sink kết quả)]
    C -->|Sai| X[(Quarantine + mã lỗi)]
    D -->|Sai| X
```

Ba khái niệm cần phân biệt:

| Thao tác | Input → output | Ví dụ |
|---|---|---|
| **Split / tokenize** | Một chuỗi → nhiều trường | `"a|b|c"` → `["a","b","c"]` |
| **Join / serialize chuỗi** | Nhiều trường → một chuỗi | `["a","b","c"]` → `"a|b|c"` |
| **Data join (theo khóa)** | Hai tập bản ghi → bản ghi kết hợp | `orders` kết hợp `customers` qua `customerId` |

`String.join` không tự làm phép join quan hệ, cũng như `String.split` không phải parser CSV/JSON tổng quát.

## 3. Khai báo hợp đồng tách/ghép trước khi code

Một hợp đồng có thể mô tả ở mức trường và ở mức toàn bản ghi:

| Hạng mục | Quy tắc trong ví dụ đơn hàng |
|---|---|
| Encoding | UTF-8 khi đọc/ghi file |
| Một bản ghi | Một dòng vật lý, không cho xuống dòng trong trường |
| Delimiter | Ký tự `|` literal |
| Số cột và thứ tự | Chính xác 4: `eventId`, `customerId`, `status`, `amountVnd` |
| Delimiter trong trường | Không cho phép trong định dạng đơn giản này |
| Trường rỗng | Không chấp nhận đối với cả 4 cột |
| `eventId` | Mẫu `evt-[0-9]{2}`; giữ nguyên như định danh văn bản |
| `customerId` | Cho phép khoảng trắng ở hai đầu và bỏ bằng `strip()`; sau đó phải khớp `c-[0-9]{2}` |
| `status` | Bỏ khoảng trắng hai đầu, chuyển chữ hoa theo `Locale.ROOT` rồi chỉ chấp nhận `PAID`, `PENDING`, `FAILED` |
| `amountVnd` | Chỉ chữ số ASCII, không có dấu phân nhóm hoặc thập phân; tối đa 18 chữ số, không cho số 0 ở đầu trừ giá trị 0 |
| Lỗi cấu trúc và lỗi giá trị | Ghi mã lỗi cùng vị trí dòng; không bỏ cột thừa hoặc thay giá trị mặc định |
| Đầu ra | Giá trị đã chuẩn hóa, các cột theo đúng thứ tự ban đầu |

Các mẫu và giới hạn trên là **quy ước của bài học**, không phải quy tắc mặc định cho mọi dữ liệu. Nếu đơn hàng thật có nhiều chữ số hơn, tiền âm cho hoàn trả hoặc trường cho phép ký tự `|`, cần một hợp đồng khác.

**Điểm cần nhớ:** tách chuỗi là thao tác cú pháp. Kiểm tra cấu trúc và ý nghĩa là công việc tiếp theo. `"evt-01|c-01|PAID|abc"` vẫn có bốn cột, nhưng số tiền không hợp lệ.

## 4. Dùng `String.split` đúng: regex, limit và trường rỗng

Trong Java, `String.split(String regex)` nhận **biểu thức chính quy**. Vì vậy `"|"` không được hiểu như dấu `|` literal trong regex: nó là toán tử lựa chọn. Dấu chấm `.` cũng là ký tự đặc biệt, có nghĩa khớp nhiều ký tự bất kỳ.

Hai cách tách theo ký tự `|` literal:

```java
String line = "evt-01|c-01|PAID|120000";

// Escape dấu | trong regex, rồi escape dấu \ trong chuỗi Java.
String[] a = line.split("\\|", -1);

// Có thể dùng Pattern.quote khi delimiter được lưu trong biến.
String delimiter = "|";
String[] b = line.split(Pattern.quote(delimiter), -1);
```

Đoạn mã cần `import java.util.regex.Pattern;` khi dùng `Pattern.quote`. Không nên nối thẳng delimiter lấy từ cấu hình vào biểu thức regex nếu hợp đồng yêu cầu **ký tự literal**.

### Vai trò của `limit`

```java
String raw = "a|b|";

System.out.println(Arrays.toString(raw.split("\\|")));
// [a, b]             (limit mặc định 0: bỏ cột rỗng ở cuối)

System.out.println(Arrays.toString(raw.split("\\|", -1)));
// [a, b, ]           (giữ cột rỗng ở cuối)

System.out.println(Arrays.toString("a|b|c|d".split("\\|", 3)));
// [a, b, c|d]        (tối đa 3 phần; phần cuối giữ nguyên chuỗi còn lại)
```

Đoạn mã này cần `import java.util.Arrays;`. Khi muốn kiểm tra **số cột chính xác**, `split(regex, -1)` thường là lựa chọn phù hợp vì không làm mất cột rỗng cuối.

| Input | `split("\\|", -1)` | Hệ quả nếu yêu cầu đúng 4 cột |
|---|---|---|
| `evt-01|c-01|PAID|120000` | 4 phần | Đúng về cấu trúc |
| `evt-01|c-01|PAID|` | 4 phần, phần cuối rỗng | Số cột đúng nhưng `amountVnd` sai |
| `evt-01|c-01|PAID` | 3 phần | Thiếu cột |
| `evt-01|c-01|PAID|120000|extra` | 5 phần | Thừa cột |
| `|c-01|PAID|120000` | 4 phần, phần đầu rỗng | `eventId` sai |

Số cột đúng **không có nghĩa** toàn bộ giá trị hợp lệ. Ngược lại, tách với `limit = 4` không phù hợp để phát hiện cột thứ năm vì phần dư sẽ bị dồn vào cột cuối. Chỉ dùng kiểu giới hạn đó khi hợp đồng thật sự cho phép “phần còn lại” là một trường tự do.

### Dấu phân cách nhiều ký tự và khoảng trắng

Với dấu phân cách literal `"||"`, dùng `Pattern.quote("||")`. Nếu dữ liệu phân cách bằng khoảng trắng theo quy tắc “một hoặc nhiều whitespace”, có thể dùng regex `"\\s+"`, nhưng nó là một **hợp đồng khác**: không giữ chính xác số khoảng trắng hay trường rỗng. Đối với dữ liệu đầu vào không chắc chắn, đừng tự thay `split("\\|",-1)` bằng `split("\\s+")` chỉ để tránh lỗi parse.

## 5. `String.join`: nối đúng thứ tự nhưng chưa đủ để bảo đảm có thể tách lại

Để xuất một bản ghi chuẩn hóa khi mọi trường đều bị cấm chứa dấu phân cách:

```java
String encoded = String.join("|", "evt-01", "c-01", "PAID", "120000");
// evt-01|c-01|PAID|120000
```

Tuy nhiên `String.join` không tự kiểm tra số cột, enum, số tiền hoặc dấu phân cách nằm trong trường. Đặc biệt, nó **không tạo cơ chế escape**.

```java
String left  = String.join("|", "A|B", "C");
String right = String.join("|", "A", "B|C");

System.out.println(left.equals(right)); // true: cả hai là "A|B|C"
```

Hai bộ trường khác nhau tạo cùng chuỗi đầu ra. Nếu dùng chuỗi đó làm khóa tổng hợp, định danh bản ghi hay khóa join, có thể xuất hiện **va chạm khóa** và kết quả sai. Cần:

- Cấm delimiter trong trường và kiểm tra điều kiện này trước khi ghép; **hoặc**
- Dùng định dạng có quy tắc quote/escape, độ dài trường hay cấu trúc như JSON/Avro/Protobuf theo hợp đồng hệ thống.

Mỗi giải pháp có tính tương thích khác nhau. Không tự phát minh quy tắc “thay `|` bằng khoảng trắng” vì như vậy làm mất dữ liệu gốc. Với mã định danh, những biến đổi mất thông tin thường gây lỗi truy vết rất khó phát hiện.

## 6. Ví dụ hoàn chỉnh Java 17: tách, kiểm tra, chuẩn hóa rồi ghép lại

Dữ liệu mẫu:

```text
evt-01| c-01 |PAID|120000
evt-02|c-02|PENDING|50000
evt-03|c-01|PAID|30000
evt-04|c-04|PAID|
evt-05|c-05|PAID|100|EXTRA
```

Theo hợp đồng ở mục 3, ba dòng đầu hợp lệ; dòng thứ tư có `amountVnd` rỗng, dòng thứ năm thừa cột. Dòng hợp lệ đầu tiên có `customerId` được chuẩn hóa từ `" c-01 "` thành `"c-01"`.

Chương trình dưới đây có thể lưu thành `StringTransformExample.java` và chạy trên Java 17. Để minh họa, dữ liệu nằm trong `List` nhỏ; pipeline lớn nên đọc theo dòng/lô từ nguồn thực tế và ghi bản ghi hợp lệ/lỗi vào sink phù hợp.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public class StringTransformExample {
    enum Status { PAID, PENDING, FAILED }

    record Event(
        String eventId,
        String customerId,
        Status status,
        BigDecimal amountVnd
    ) {}

    record RowError(int rowNumber, String reasonCode) {}

    static final class BadRow extends IllegalArgumentException {
        BadRow(String reasonCode) {
            super(reasonCode);
        }
    }

    private static final String DELIMITER_REGEX = Pattern.quote("|");

    static Event parse(String line) {
        if (line == null) {
            throw new BadRow("NULL_ROW");
        }
        String[] columns = line.split(DELIMITER_REGEX, -1);
        if (columns.length != 4) {
            throw new BadRow("COLUMN_COUNT");
        }

        String eventId = columns[0];
        if (!eventId.matches("evt-[0-9]{2}")) {
            throw new BadRow("EVENT_ID_FORMAT");
        }

        // Hợp đồng chỉ cho phép strip() cho customerId.
        String customerId = columns[1].strip();
        if (!customerId.matches("c-[0-9]{2}")) {
            throw new BadRow("CUSTOMER_ID_FORMAT");
        }

        String normalizedStatus = columns[2]
            .strip().toUpperCase(Locale.ROOT);
        Status status;
        try {
            status = Status.valueOf(normalizedStatus);
        } catch (IllegalArgumentException ex) {
            throw new BadRow("STATUS_VALUE");
        }

        String amountText = columns[3];
        // 0 hoặc số dương <= 18 chữ số, không được có số 0 ở đầu.
        if (!amountText.matches("(?:0|[1-9][0-9]{0,17})")) {
            throw new BadRow("AMOUNT_FORMAT");
        }
        BigDecimal amount = new BigDecimal(amountText);
        return new Event(eventId, customerId, status, amount);
    }

    static String serialize(Event event) {
        Objects.requireNonNull(event, "event");
        String encoded = String.join("|",
            Objects.requireNonNull(event.eventId()),
            Objects.requireNonNull(event.customerId()),
            Objects.requireNonNull(event.status()).name(),
            Objects.requireNonNull(event.amountVnd()).toPlainString()
        );

        // Không chấp nhận Event tự tạo nằm ngoài hợp đồng.
        if (!parse(encoded).equals(event)) {
            throw new IllegalArgumentException("NOT_CANONICAL_EVENT");
        }
        return encoded;
    }

    public static void main(String[] args) {
        List<String> source = List.of(
            "evt-01| c-01 |PAID|120000",
            "evt-02|c-02|PENDING|50000",
            "evt-03|c-01|PAID|30000",
            "evt-04|c-04|PAID|",
            "evt-05|c-05|PAID|100|EXTRA"
        );

        List<Event> accepted = new ArrayList<>();
        List<RowError> rejected = new ArrayList<>();
        for (int i = 0; i < source.size(); i++) {
            try {
                accepted.add(parse(source.get(i)));
            } catch (BadRow ex) {
                rejected.add(new RowError(i + 1, ex.getMessage()));
            }
        }

        BigDecimal paidTotal = accepted.stream()
            .filter(e -> e.status() == Status.PAID)
            .map(Event::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // Chỉ serialize bản ghi đã được chuẩn hóa đúng hợp đồng.
        List<String> canonicalLines = accepted.stream()
            .map(StringTransformExample::serialize)
            .toList();
        for (int i = 0; i < accepted.size(); i++) {
            if (!parse(canonicalLines.get(i)).equals(accepted.get(i))) {
                throw new AssertionError("ROUND_TRIP_FAILURE");
            }
        }

        System.out.println("Accepted=" + accepted.size());
        System.out.println("Rejected=" + rejected.size());
        System.out.println("Paid total VND=" + paidTotal.toPlainString());
        System.out.println("First canonical=" + canonicalLines.get(0));
        rejected.forEach(e -> System.out.println(
            "row=" + e.rowNumber() + " reason=" + e.reasonCode()
        ));
    }
}
```

Đầu ra dự kiến:

```text
Accepted=3
Rejected=2
Paid total VND=150000
First canonical=evt-01|c-01|PAID|120000
row=4 reason=AMOUNT_FORMAT
row=5 reason=COLUMN_COUNT
```

Ví dụ chủ ý phân biệt **kiểm tra cấu trúc** (`COLUMN_COUNT`), **kiểm tra từng trường** (`AMOUNT_FORMAT`, `STATUS_VALUE`) và **lọc nghiệp vụ** (`status == PAID`). Dòng `PENDING` hợp lệ, chỉ không góp vào tổng doanh thu.

Trong ví dụ, `parse(serialize(event))` phải trả lại đúng `event`; riêng `serialize(parse(raw))` có thể khác `raw` vì quy tắc chuẩn hóa cho phép bỏ khoảng trắng trong `customerId`. Hai chiều của phép biến đổi cần được xét riêng.

## 7. Nếu trường có thể chứa delimiter: thiết kế giao thức không nhập nhằng

Giả sử tên khách hàng có dấu `|`: `"An|Bình"`. Khi đó một dòng được nối đơn giản không đủ thông tin để biết ký tự `|` nào phân cột, ký tự nào thuộc nội dung. Có ba hướng thông dụng:

1. **Quote/escape** với một chuẩn có quy tắc đầy đủ. Ví dụ định dạng kiểu CSV có cách quote dấu phẩy, dấu ngoặc kép và xuống dòng; cả bên ghi và đọc phải thực thi cùng một quy ước.
2. **Length prefix:** ghi độ dài của mỗi trường trước nội dung, để bên đọc biết phải lấy chính xác bao nhiêu ký tự.
3. **Định dạng cấu trúc:** truyền trường bằng JSON, Avro, Protobuf hoặc định dạng được quản trị schema phù hợp.

### Ví dụ mã hóa có độ dài trường

Để minh họa cách tránh nhập nhằng mà không phải xây parser CSV, quy ước sau mã hóa **một danh sách có số trường đã biết**:

```text
<length>:<field><length>:<field>...
```

`length` ở đây là số **đơn vị UTF-16 của Java String**, tức `String.length()`, không phải byte UTF-8 hay số ký tự hiển thị. Giao thức này phù hợp cho ví dụ Java ↔ Java cùng cách tính. Nếu dùng để trao đổi với hệ thống khác hoặc qua byte stream, phải thống nhất cách đếm byte và encoding, rồi xây decoder theo byte một cách tường minh.

Ví dụ ba trường `["a|b", "", "x:y"]` sẽ mã hóa thành `"3:a|b0:3:x:y"`. Dấu `|` và dấu `:` nằm bên trong nội dung vẫn được khôi phục đúng.

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public class LengthPrefixCodec {
    static String encode(List<String> fields) {
        StringBuilder out = new StringBuilder();
        for (String field : fields) {
            Objects.requireNonNull(field, "field");
            out.append(field.length()).append(':').append(field);
        }
        return out.toString();
    }

    static List<String> decode(String encoded, int expectedFields) {
        if (encoded == null || expectedFields < 0 || expectedFields > 100) {
            throw new IllegalArgumentException("INVALID_INPUT");
        }

        List<String> result = new ArrayList<>();
        int offset = 0;
        for (int i = 0; i < expectedFields; i++) {
            int colon = encoded.indexOf(':', offset);
            if (colon < 0) {
                throw new IllegalArgumentException("MISSING_LENGTH");
            }
            String lengthText = encoded.substring(offset, colon);
            if (!lengthText.matches("(?:0|[1-9][0-9]*)")) {
                throw new IllegalArgumentException("INVALID_LENGTH");
            }

            final int length;
            try {
                length = Integer.parseInt(lengthText);
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException("LENGTH_OVERFLOW", ex);
            }

            int begin = colon + 1;
            if (length > encoded.length() - begin) {
                throw new IllegalArgumentException("TRUNCATED_FIELD");
            }
            result.add(encoded.substring(begin, begin + length));
            offset = begin + length;
        }

        if (offset != encoded.length()) {
            throw new IllegalArgumentException("TRAILING_DATA");
        }
        return List.copyOf(result);
    }

    public static void main(String[] args) {
        List<String> original = List.of("a|b", "", "x:y");
        String wire = encode(original);
        System.out.println(wire); // 3:a|b0:3:x:y
        System.out.println(decode(wire, 3).equals(original)); // true
    }
}
```

Decoder từ chối độ dài sai, vượt miền `int`, trường bị cắt và dữ liệu thừa. Nó yêu cầu `expectedFields` từ schema, không tự đoán số trường; giới hạn ở 100 trường để minh họa kiểm soát input. Trong hệ thống thực cần bổ sung giới hạn **tổng kích thước message**, giới hạn độ dài từng trường, version giao thức và cách xử lý Unicode xuyên các nền tảng.

Định dạng độ dài này chỉ là **bài tập thiết kế codec**. Nếu hệ thống đã dùng CSV, JSON hoặc một giao thức tiêu chuẩn, nên dùng thư viện parser/serializer phù hợp và kiểm thử tương thích với phía phát dữ liệu.

## 8. Vì sao `split(",")` không phải parser CSV?

Xét dòng CSV:

```text
orderId,customerName,note
o-01,"An, Bình","Giao trước 9:00"
```

Nếu gọi `split(",", -1)`, chuỗi `"An, Bình"` bị tách thành hai cột vì dấu phẩy bên trong dấu ngoặc kép là nội dung trường. Với CSV có quote, một trường còn có thể chứa dấu xuống dòng; vì vậy “một dòng vật lý = một bản ghi” cũng không luôn đúng.

Một parser CSV tuân thủ quy ước nguồn phải biết:

- Dấu phân cột và ký tự quote.
- Cách escape quote bên trong trường, ví dụ hai dấu ngoặc kép liên tiếp trong định dạng CSV thông dụng.
- Cách xử lý newline bên trong trường được quote.
- Encoding, BOM, header, số cột và chính sách dòng lỗi.
- Quy tắc giữ nguyên hay chuẩn hóa khoảng trắng.

Đối với dữ liệu CSV đầy đủ, dùng parser CSV có cấu hình cụ thể và schema validation; `String.split` chỉ phù hợp khi hợp đồng bảo đảm định dạng phẳng không có escape/quote. Với JSON, không tách bằng dấu phẩy hay dấu hai chấm vì giá trị có thể lồng nhau và chứa ký tự escape; dùng JSON parser theo cấu trúc.

## 9. Khoảng trắng, Unicode và thay đổi không thể đảo ngược

Chuẩn hóa chuỗi ảnh hưởng trực tiếp tới khả năng khôi phục dữ liệu:

| Phép biến đổi | Tính chất | Lưu ý |
|---|---|---|
| `strip()` | Loại bỏ khoảng trắng đầu/cuối theo quy tắc Java | Không thể khôi phục số khoảng trắng gốc nếu không lưu |
| `trim()` | Loại bỏ các ký tự ở đầu/cuối theo ngưỡng mã cũ của Java | Khác `strip()` ở một số ký tự Unicode |
| `toUpperCase(Locale.ROOT)` | Chuẩn hóa chữ hoa không phụ thuộc locale máy | Không phải một phép đổi một-một trong mọi ngôn ngữ |
| `Normalizer.normalize(text, Form.NFC)` | Chuẩn hóa dạng Unicode | Cần được quy định nếu so khóa từ nguồn khác nhau |
| `replaceAll(regex, replacement)` | Thay theo biểu thức chính quy | Có thể thay nhiều vị trí ngoài ý muốn |
| `replace(old, new)` | Thay chuỗi literal | Không tự bảo đảm có thể khôi phục dữ liệu gốc |

Nếu mã khách hàng là định danh, hãy xác định rõ có cho phép bỏ khoảng trắng, đổi chữ hoa/thường hoặc chuẩn hóa Unicode không. Chẳng hạn `"abc"` và `"ABC"` có thể là hai mã khác nhau trong một hệ thống và là một mã trong hệ thống khác. Thay đổi khóa vô tình sẽ ảnh hưởng join và đối soát.

Java `String.length()` đo số đơn vị UTF-16, không phải số ký tự người dùng nhìn thấy. Một emoji có thể chiếm hai đơn vị UTF-16; chuỗi có dấu Unicode ở dạng tổ hợp có thể có nhiều code point cho một chữ hiển thị. Do đó không nên `substring` dựa vào “số ký tự nhìn thấy” nếu giao thức không định nghĩa chính xác cách đếm.

## 10. Quy tắc kiểm chứng: từ ví dụ đến bất biến

Chỉ kiểm tra vài dòng mẫu là chưa đủ. Có thể viết những **bất biến** (properties) cần luôn đúng trong tập dữ liệu hợp lệ.

| Bất biến | Ý nghĩa | Cách thử |
|---|---|---|
| `decode(encode(fields)) = fields` | Ghép rồi tách không mất dữ liệu | Trường rỗng, chứa delimiter, Unicode, quote |
| `parse(serialize(event)) = event` | Bản ghi chuẩn hóa chuyển đi rồi đọc về không thay nghĩa | Mọi trạng thái, số tiền 0 và cực đại |
| `recordsRead = accepted + rejected` | Không có bản ghi bị bỏ im lặng ở bước parse | Trường thiếu, thừa, null, dữ liệu sai |
| Cùng đầu vào + cùng rule version → cùng đầu ra | Chuyển đổi xác định | Chạy lại nhiều lần, đổi thứ tự bản ghi |
| Không chấp nhận dữ liệu thừa | Không bỏ qua cột hoặc byte cuối | Thêm cột thứ năm, thêm hậu tố |
| Canonical output có một cách viết | Bản ghi đã chuẩn hóa có biểu diễn ổn định | Khoảng trắng, chữ hoa/thường, số 0 đầu |

**Một chiều không suy ra chiều ngược.** `parse(serialize(record)) = record` có thể đúng trong khi `serialize(parse(raw)) != raw` vì `strip()` hoặc chuyển chữ hoa đã loại bỏ biểu diễn ban đầu. Với codec độ dài có một biểu diễn chuẩn, có thể yêu cầu thêm `encode(decode(canonical)) = canonical`. Nếu cần giữ nguyên byte nguồn để kiểm toán, lưu bản gốc hoặc tham chiếu bất biến riêng.

### Một ma trận kiểm thử tối thiểu

| Trường hợp | Dữ liệu | Kỳ vọng |
|---|---|---|
| Đúng bốn cột | `evt-01|c-01|PAID|120000` | Parse thành công |
| Cột cuối rỗng | `evt-01|c-01|PAID|` | `AMOUNT_FORMAT` |
| Thiếu một cột | `evt-01|PAID|120000` | `COLUMN_COUNT` |
| Thừa một cột | `evt-01|c-01|PAID|120000|x` | `COLUMN_COUNT` |
| Trạng thái lạ | `evt-01|c-01|UNKNOWN|120000` | `STATUS_VALUE` |
| Tiền có dấu phân nhóm | `evt-01|c-01|PAID|1.000` | `AMOUNT_FORMAT` theo hợp đồng |
| Mã khách rỗng | `evt-01||PAID|120000` | `CUSTOMER_ID_FORMAT` |
| Chuỗi có delimiter trong field | `["A|B","C"]` | Codec độ dài khôi phục đúng; join thường không dùng |
| Chuỗi Unicode | `["cà phê","😀",""]` | Codec độ dài round-trip nếu cùng ngữ nghĩa UTF-16 |
| Đổi thứ tự hai trường | Hoán đổi `status` và `amountVnd` | Từ chối hoặc phát hiện theo validate |
| Một field rất lớn | Chuỗi vượt giới hạn cho phép | Từ chối sớm; không gây tăng bộ nhớ không kiểm soát |

Để viết kiểm thử có hệ thống, sinh các bộ trường hợp lệ có độ dài khác nhau và ký tự đặc biệt rồi kiểm tra round-trip. Sau đó làm **mutation testing dữ liệu**: xóa dấu phân cách, thêm dấu phân cách, thay độ dài, cắt chuỗi và thay enum; bộ kiểm tra phải phát hiện vi phạm theo hợp đồng.

## 11. Đặt phép tách/ghép trong pipeline Java Collections và Stream API

Trong pipeline dữ liệu, `split` là một phần của `map` từ bản ghi thô sang bản ghi có kiểu. Sau khi có đối tượng hợp lệ, xử lý nghiệp vụ có thể dùng `filter`, `map`, `groupingBy` hoặc `reduce`:

```java
// accepted là List<Event> đã qua parse/validate của ví dụ trên.
Map<String, BigDecimal> paidByCustomer = accepted.stream()
    .filter(event -> event.status() == Status.PAID)
    .collect(Collectors.groupingBy(
        Event::customerId,
        Collectors.reducing(
            BigDecimal.ZERO,
            Event::amountVnd,
            BigDecimal::add
        )
    ));
```

Đoạn mã cần `import java.util.Map;` và `import java.util.stream.Collectors;`, đồng thời đặt trong phạm vi có `Event` và `Status` của ví dụ.

**Chỉ ghép chuỗi ở ranh giới cần serialize hoặc hiển thị.** Ví dụ để tính doanh thu theo `customerId`, dùng khóa chuỗi `customerId` đã được chuẩn hóa thay vì tạo mã tổng hợp `customerId + "|" + day` khi chưa có hợp đồng escape. Nếu khóa gồm nhiều phần, một `record` mang các trường riêng sẽ rõ hơn:

```java
record RevenueKey(String customerId, LocalDate businessDate) {}
// Map<RevenueKey, BigDecimal> giữ hai thành phần khóa có kiểu.
```

Việc nối khóa thủ công thành một `String` vừa có nguy cơ va chạm delimiter, vừa làm mất kiểu ngày; chỉ dùng ở định dạng xuất khi sink yêu cầu và đã có codec nhất quán.

**Chuẩn hóa trước khi join hai bảng:** nếu `orders.customerId` là `" C-01 "` và `customers.id` là `"c-01"`, cần hợp đồng thống nhất giá trị khóa trước khi join. Đừng sửa khóa chỉ ở một phía hoặc áp dụng `toLowerCase` tùy tiện vì có thể làm gộp hai định danh khác nhau.

## 12. Batch, streaming và xử lý phân tán: cùng quy tắc, khác cách chạy

| Môi trường | Cách áp dụng tách/ghép | Điều cần quản lý |
|---|---|---|
| **Batch** | Đọc file hữu hạn theo dòng/lô, parse từng record, ghi output | Schema version, số lỗi theo job, replay file/partition, xử lý lỗi cuối lô |
| **Streaming** | Parse từng event hoặc micro-batch, ghi sink liên tục | Dữ liệu sai không chặn partition vô hạn; checkpoint, backpressure, độ trễ |
| **Phân tán** | Mỗi worker parse trên partition riêng, serialize qua các bước | Cùng charset, cùng hợp đồng, cùng rule version; khóa phân vùng không va chạm |

Với dữ liệu lớn, không giữ tất cả dòng nguồn chỉ để gọi `split`. Có thể đọc theo dòng bằng `BufferedReader` hoặc `Files.lines` trong `try-with-resources`, chuyển một dòng thành một kết quả hợp lệ/lỗi, rồi chuyển tiếp đến sink. Tuy nhiên `collect(toList())` hoặc `groupingBy` vẫn có thể làm tăng bộ nhớ theo số bản ghi/khóa. Chiến lược đọc không quyết định hoàn toàn dung lượng state.

Trường hợp stream vô hạn, nên giới hạn dung lượng queue, batch ghi và số bản ghi lỗi đang chờ. Khi sink chậm, áp dụng **backpressure** hoặc giới hạn tốc độ đọc. Nếu mọi bản ghi lỗi đều giữ trong `List`, bộ nhớ vẫn tăng dù parser chỉ xử lý một dòng mỗi lần.

**Trạng thái và cửa sổ thời gian:** thao tác split/join chuỗi bản thân thường không cần trạng thái; nhưng dữ liệu nó tạo ra có thể là khóa cho cửa sổ tổng hợp. Parse ngày giờ và timezone trước khi tạo khóa cửa sổ. Trường `eventTime` sai định dạng cần chính sách lỗi riêng, tránh tự gán `now()` vì làm sai vị trí sự kiện trong cửa sổ.

**Khôi phục:** nếu job chết sau khi ghi sink nhưng trước checkpoint, cùng dòng có thể được parse và serialize lại. Đầu ra cần ổn định, khóa ghi/idempotency cần nhất quán; không thể suy ra đảm bảo exactly-once chỉ từ việc `split` và `join` là các hàm xác định.

## 13. Quan sát, xử lý lỗi và an toàn dữ liệu

Nên đo ít nhất các chỉ số theo source, schema version và thời gian chạy:

| Chỉ số | Ý nghĩa |
|---|---|
| `records_read` | Số bản ghi đi vào stage tách |
| `records_accepted` / `records_rejected` | Số bản ghi theo hợp đồng hợp lệ hoặc bị từ chối |
| `column_count_errors` | Số bản ghi thiếu/thừa cột |
| `invalid_field_errors` | Số bản ghi sai giá trị hoặc miền dữ liệu |
| `serialization_failures` | Bản ghi kiểu mạnh không thể ghép về chuẩn đầu ra |
| `record_size_bytes` và độ dài trường | Phát hiện payload quá lớn |
| `stage_latency`, `queue_depth`, `retry_count` | Theo dõi hiệu suất và nghẽn tải |

Một bản ghi lỗi nên có `sourceId`, vị trí file/dòng hoặc partition/offset, `schemaVersion`, `errorCode` và tham chiếu an toàn đến nội dung nguồn. Không ghi thẳng toàn bộ dữ liệu cá nhân vào log; nếu cần lưu bản gốc phục vụ replay, áp dụng quyền truy cập và chính sách lưu giữ thích hợp.

**Giới hạn dữ liệu không tin cậy:** trước khi tách/parse, nên giới hạn kích thước message, số cột, độ dài trường và các mẫu regex được dùng. Không ghép regex động từ input chưa kiểm soát. Với định dạng cần parser, dùng parser có thể báo lỗi chính xác và cho phép ngắt khi vượt giới hạn.

Khi xử lý nhiều nguồn, không âm thầm áp dụng cùng quy tắc cho tất cả. Một nguồn dùng CSV có quote và nguồn khác dùng `|` không escape sẽ cần hai adapter riêng, nhưng nên cùng tạo ra một kiểu `Event` chuẩn hóa cho các bước nghiệp vụ tiếp theo.

## 14. Quy trình thiết kế một phép tách hoặc ghép chuỗi mới

1. **Xác định mục đích:** tách record đầu vào, trích thuộc tính, tạo khóa hay serialize cho sink.
2. **Ghi hợp đồng định dạng:** encoding, số cột, thứ tự, delimiter literal hay regex, quote/escape, trường rỗng, giới hạn độ dài.
3. **Quyết định mức chuẩn hóa:** có `strip`, Unicode normalization, đổi chữ hoa/thường hay không; bảo vệ khóa và giá trị có ý nghĩa.
4. **Chọn parser/serializer:** `split` cho hợp đồng đơn giản; parser theo chuẩn khi có quote, escape, trường lồng nhau hoặc newline nội bộ.
5. **Tách kiểm tra cấu trúc khỏi nghiệp vụ:** số cột, kiểu, miền giá trị, enum; bản ghi lỗi có mã rõ ràng.
6. **Kiểm chứng hai chiều:** ghép → tách giữ nguyên các trường trong miền hợp lệ; parse → serialize tạo biểu diễn chuẩn; kiểm thử ký tự đặc biệt, rỗng, độ dài lớn và dữ liệu thừa.
7. **Gắn vào pipeline:** xác định sink hợp lệ/lỗi, kiểm soát memory/backpressure, điểm checkpoint và tính idempotent khi chạy lại.

Đầu ra thiết kế tối thiểu gồm một bảng schema, ví dụ bản ghi đúng/sai, mã lỗi, bộ quy tắc chuẩn hóa và các kiểm thử round-trip. Đối với dữ liệu dùng làm khóa hoặc doanh thu, cần có thêm kiểm tra đối soát sau các phép join và tổng hợp.

## 15. Bài tập vận dụng

**Bài 1 — Phân tích `split`.** Dự đoán số phần tử và giá trị cuối cùng khi áp dụng `"a|b|"` với `split("\\|")`, `split("\\|", -1)` và `split("\\|", 2)`. Giải thích lựa chọn nào phù hợp để kiểm tra bản ghi có đúng ba cột.

**Bài 2 — Chống va chạm khóa.** Chứng minh hai bộ trường `["A|B", "C"]` và `["A", "B|C"]` tạo cùng chuỗi khi nối bằng `String.join("|", ...)`. Viết một `record` có hai thành phần khóa hoặc dùng `LengthPrefixCodec` để lưu và khôi phục chúng không nhập nhằng.

**Bài 3 — Thiết kế hợp đồng CSV.** Một trường `customerName` có thể chứa dấu phẩy, dấu ngoặc kép và xuống dòng. Hãy liệt kê các quy tắc quote/escape, kiểm tra cột bắt buộc, encoding và cách xử lý bản ghi lỗi mà một parser CSV cần hỗ trợ. Giải thích vì sao không thể dùng `String.split(",")`.

**Bài 4 — Mở rộng pipeline Java.** Từ `StringTransformExample`, thêm trường `eventTime` theo định dạng ISO 8601 có offset, parse thành `Instant`, nhóm doanh thu theo ngày `Asia/Ho_Chi_Minh` và xử lý sự kiện đến muộn theo một chính sách đã khai báo. Kiểm chứng rằng mọi worker dùng cùng timezone và phiên bản parser.

**Bài 5 — Kiểm tra tính toàn vẹn.** Tạo tập trường chứa chuỗi rỗng, dấu `|`, dấu `:`, emoji, dấu tiếng Việt và chuỗi dài. Đảm bảo `decode(encode(fields))` bằng `fields`. Sau đó thay một chữ số độ dài trong chuỗi mã hóa và xác nhận decoder phát hiện lỗi thay vì trả dữ liệu cắt cụt.

### Ghi nhớ

Tách/ghép chuỗi an toàn bắt đầu từ **hợp đồng định dạng**, tiếp theo là **kiểm tra cấu trúc và giá trị**, rồi **kiểm chứng khả năng tái tạo dữ liệu**. `String.split` và `String.join` hữu ích cho định dạng đơn giản có giới hạn rõ; khi trường có thể chứa delimiter, cần codec hoặc định dạng tiêu chuẩn. Những quy tắc này giúp bản ghi giữ nguyên ý nghĩa qua các công đoạn Java Collections/Stream API, batch, streaming và xử lý phân tán.
