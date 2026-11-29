# Tách bước giải mã dữ liệu khỏi bước tính toán

> **Chương:** Đọc dữ liệu  
> **Module:** DATA_PROCESSING  
> **Trọng tâm:** Xác định ranh giới rõ ràng giữa việc đọc và diễn giải dữ liệu đầu vào với việc thực thi quy tắc xử lý, nhằm tránh lỗi dữ liệu lan sang kết quả và giúp pipeline dễ kiểm thử, thay đổi, khôi phục.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **đọc byte**, **giải mã ký tự (decoding)**, **phân tích cấu trúc (parsing)**, **kiểm tra hợp đồng và chuyển kiểu**, **chuẩn hóa**, **tính toán nghiệp vụ**.
2. Thiết kế đầu vào và đầu ra của từng công đoạn, tách lỗi không thể đọc/giải mã/phân tích khỏi bản ghi hợp lệ được dùng để tính toán.
3. Hiểu vì sao không nên gộp thao tác `split()`, `parseLong()`, `filter()`, `join()` và `reduce()` thành một chuỗi không có ranh giới xử lý lỗi.
4. Viết ví dụ **Java 17 với Collections và Stream API** có bước giải mã nghiêm ngặt, kiểm tra dữ liệu, loại trùng và tổng hợp riêng biệt.
5. Phân tích ảnh hưởng của việc tách công đoạn đến **batch, streaming, xử lý phân tán**, trạng thái, cửa sổ thời gian, backpressure, retry và kiểm chứng kết quả.

## 1. Vấn đề: dữ liệu đầu vào chưa phải dữ liệu nghiệp vụ

Giả sử ứng dụng muốn tính doanh thu theo sản phẩm từ một nguồn bán hàng. Đầu vào có thể là tệp, hàng đợi hoặc phản hồi API, nhưng giá trị được nhận ở ranh giới hệ thống thường là **byte hoặc thông điệp được mã hóa**. Để có thể tính doanh thu, ta phải hiểu:

- Những byte ấy dùng **UTF-8**, UTF-16 hay cách mã hóa khác?
- Một bản ghi bắt đầu và kết thúc ở đâu? Dữ liệu dùng JSON, CSV hay định dạng nào?
- Trường `"quantity"` là chuỗi `"2"`, số 2, chuỗi rỗng hay không tồn tại?
- `unitPriceVnd` có đơn vị **VND nguyên**, có thể âm hoặc null không?
- `eventId` bị gửi lại có được phép tăng doanh thu lần thứ hai không?

Chỉ khi giải quyết rõ các câu hỏi đó mới có thể áp dụng công thức:

\[
\text{doanhThu}=\sum_{\text{sự kiện bán hợp lệ, duy nhất}}
  \text{sốLượng}\times\text{đơnGiá}
\]

Một lỗi như dùng sai bảng mã, nhầm dấu phân cách, bỏ trống số lượng hoặc hiểu sai đơn vị tiền có thể khiến phép nhân cộng **chạy được nhưng trả kết quả sai**.

**Nguyên tắc:** Đừng để công đoạn tính toán phải phỏng đoán xem dữ liệu thô có ý nghĩa gì. Hãy biến dữ liệu thô thành **bản ghi nghiệp vụ đã kiểm tra** trước, rồi cho công đoạn tính toán làm việc với kiểu và bất biến rõ ràng.

## 2. Sáu ranh giới của quá trình đọc và xử lý

~~~mermaid
flowchart LR
    A["Nguồn: byte / message"] --> B["Đọc + phân ranh bản ghi"]
    B --> C["Giải mã ký tự / định dạng"]
    C --> D["Parse trường dữ liệu"]
    D --> E["Kiểm tra hợp đồng + chuyển kiểu"]
    E --> F["Chuẩn hóa bản ghi"]
    F --> G["Lọc, dedup, join, group, aggregate"]
    G --> H["Sink: kết quả có metadata"]
    B -->|Lỗi đọc| X["Kênh lỗi / retry"]
    C -->|Lỗi encoding| X
    D -->|Sai cấu trúc| Q["Quarantine + lý do"]
    E -->|Sai hợp đồng| Q
~~~

Tên từng công đoạn có thể thay đổi theo định dạng và kiến trúc, nhưng **trách nhiệm** phải rõ:

| Công đoạn | Đầu vào | Nhiệm vụ | Đầu ra được cam kết |
| --- | --- | --- | --- |
| **1. Đọc / framing** | Tệp, socket, message bytes | Xác định ranh giới record/message và metadata nguồn | Đơn vị byte có vị trí hoặc offset rõ ràng |
| **2. Decode** | Byte + charset/format đã chọn | Chuyển byte thành văn bản hoặc cấu trúc nhị phân trung gian | Text/đối tượng đã decode, hoặc lỗi giải mã |
| **3. Parse** | Text/đối tượng trung gian | Tách cột, trường, token, đối tượng theo grammar | Bản ghi thô có trường và vị trí nguồn |
| **4. Validate + convert** | Bản ghi thô | Kiểm tra schema, trường bắt buộc, kiểu và phạm vi | Bản ghi kiểu mạnh hợp lệ, hoặc mã lỗi |
| **5. Normalize** | Bản ghi hợp lệ | Chuẩn mã, thống nhất đơn vị/định dạng theo hợp đồng | Bản ghi nghiệp vụ nhất quán |
| **6. Compute** | Bản ghi nghiệp vụ hợp lệ | Filter theo nghiệp vụ, dedup, join, group, aggregate | Kết quả có bất biến đối soát |

Một số hệ thống gộp parse, convert và validate trong cùng thư viện; điều quan trọng là **đầu ra của ranh giới xử lý không còn chứa dữ liệu chưa được xác nhận**. Việc validate và normalize cũng có thể xen kẽ: ví dụ muốn kiểm tra mã SKU hợp lệ thì có thể cần cắt khoảng trắng trước. Khi đó phải ghi rõ **giá trị nào được chuẩn hóa an toàn** và **giá trị nào bị từ chối**, không ngầm sửa dữ liệu tùy tiện.

### 2.1. Phân biệt decoding, parsing và tính toán

Hãy xem dãy ký tự:

~~~text
E-01|WEB| PEN |2|5000|2026-11-01T10:00:00Z
~~~

**Decoding:** byte UTF-8 trở thành văn bản ở trên. Ở bước này chưa thể kết luận cột thứ tư là số lượng.

**Parsing:** theo hợp đồng sáu cột phân cách bằng `|`, tạo các trường văn bản: `eventId="E-01"`, `channel="WEB"`, `sku=" PEN "`, `quantityText="2"`, `unitPriceText="5000"`, `occurredAtText="2026-11-01T10:00:00Z"`.

**Validation/conversion:** kiểm tra số cột, ID không rỗng, `quantityText` là số nguyên dương, đơn giá không âm, timestamp parse được; tạo bản ghi Java có `long quantity`, `long unitPriceVnd`, `Instant occurredAt`.

**Normalization:** cắt khoảng trắng và chuẩn mã `sku` thành `PEN` nếu hợp đồng cho phép.

**Computation:** loại trùng theo `eventId`, tính `2 × 5000 = 10000 VND`, gom theo SKU và tổng hợp doanh thu.

Nếu tất cả thao tác bị trộn trong một hàm khổng lồ, lỗi `"abc"` ở cột đơn giá có thể bị bắt bằng `catch (Exception)` và **vô tình biến thành đơn giá 0**. Khi tách ranh giới, lỗi kiểu dữ liệu được phân loại rõ và bản ghi đó **không được chuyển vào công đoạn cộng tiền**.

## 3. Giải mã ở ranh giới nguồn

### 3.1. Charset phải là một phần của hợp đồng

Byte `0xC3 0xA9` có ý nghĩa khác tùy charset; nếu giải mã sai, chữ tiếng Việt hoặc mã định danh có thể bị biến dạng. Với dữ liệu dạng text, hợp đồng cần nêu rõ:

- Charset, ví dụ **UTF-8**.
- Có/không cho phép **BOM (Byte Order Mark)**; cách xử lý khi BOM xuất hiện.
- Ký tự kết thúc dòng hoặc framing theo message/length.
- Giới hạn số byte mỗi bản ghi để tránh tiêu hao bộ nhớ.
- Chính sách với byte sai mã hóa: **reject/quarantine**, hay thay thế ký tự theo quy tắc được phê duyệt.

Trong Java, `new String(bytes, StandardCharsets.UTF_8)` tiện lợi nhưng có thể **thay thế chuỗi byte không hợp lệ bằng ký tự thay thế**. Nếu yêu cầu không được làm biến dạng mã định danh, sử dụng decoder chế độ **REPORT**:

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.charset.CharacterCodingException;

static String decodeUtf8Strict(byte[] bytes)
        throws CharacterCodingException {
    return StandardCharsets.UTF_8.newDecoder()
        .onMalformedInput(CodingErrorAction.REPORT)
        .onUnmappableCharacter(CodingErrorAction.REPORT)
        .decode(ByteBuffer.wrap(bytes))
        .toString();
}
~~~

Đoạn mã này từ chối đầu vào UTF-8 sai thay vì âm thầm tạo ký tự khác. Nếu hợp đồng cho phép thay thế ký tự, đó phải là **quyết định dữ liệu có ý thức**, được đo bằng chỉ số lỗi và không ảnh hưởng khóa nghiệp vụ.

**Một lưu ý quan trọng về streaming:** ký tự UTF-8 có thể được biểu diễn bằng nhiều byte và **bị cắt giữa hai khối dữ liệu mạng**. Không nên decode riêng từng chunk bằng một decoder mới rồi hy vọng các byte luôn trọn ký tự. Cần dùng **decoder tăng dần có giữ trạng thái** hoặc thư viện framing/decoding của hệ thống, sau đó xác định ranh giới message.

### 3.2. Framing không đồng nghĩa với dấu xuống dòng

| Định dạng hoặc nguồn | Cách xác định bản ghi | Điều cần cẩn trọng |
| --- | --- | --- |
| **Text mỗi dòng một bản ghi** | Theo newline đã quy định | Newline bên trong giá trị có được hỗ trợ không? |
| **CSV chuẩn hỗ trợ quotes** | Theo parser CSV với các trường trích dẫn | Dấu phẩy và newline có thể nằm trong trường được quote |
| **NDJSON** | Mỗi dòng là một JSON value theo hợp đồng | Một tài liệu JSON nhiều dòng không phải NDJSON |
| **Message broker** | Ranh giới message do broker cung cấp | Một message có thể chứa một hoặc nhiều bản ghi logic |
| **Nhị phân có độ dài** | Length-prefix / framing của giao thức | Không thể chia tùy tiện theo newline hoặc kích thước chunk |

Ví dụ đoạn mã sử dụng `split(",")` **không phải parser CSV tổng quát**; nó sẽ sai khi có cột chứa dấu phẩy trong dấu ngoặc kép hoặc newline có trích dẫn. Hãy dùng thư viện/parser phù hợp với grammar đã cam kết thay vì phát minh quy tắc cắt chuỗi không đầy đủ.

### 3.3. Lỗi không thể decode và lỗi bản ghi phải tách riêng

Lỗi **I/O hoặc timeout** có thể là sự cố tạm thời và cần retry theo offset/batch. Lỗi **byte không hợp lệ** thường là sự cố dữ liệu và không thể khắc phục chỉ bằng retry cùng byte. Lỗi **sai cấu trúc** hoặc **sai kiểu dữ liệu** phải có mã lỗi riêng:

| Vị trí | Ví dụ lỗi | Chính sách khởi đầu gợi ý |
| --- | --- | --- |
| Read | Socket timeout, file đang khóa | Retry có giới hạn, backoff và ghi lại vị trí |
| Decode | Byte UTF-8 hỏng, charset không đúng | Quarantine đơn vị nguồn hoặc báo source owner |
| Parse | Thiếu cột, quote chưa đóng, JSON sai cú pháp | Quarantine record kèm nguồn/offset |
| Validate | Số lượng `"abc"`, thiếu ID, timestamp sai | Quarantine theo mã lỗi ổn định |
| Compute | Cộng tiền overflow, xung đột `eventId` | Dừng công bố hoặc cách ly theo quy tắc nghiệp vụ |
| Sink | Ghi DB timeout sau khi có thể đã commit | Retry idempotent, kiểm tra kết quả đã ghi |

Không dùng một lỗi `BAD_DATA` chung cho mọi trường hợp: các lỗi có chủ sở hữu, tính phục hồi và cách đối soát khác nhau.

## 4. Hợp đồng giữa decoder và bộ tính toán

Đầu ra của lớp đọc dữ liệu nên biểu diễn bằng **một kiểu trung gian có nguồn gốc rõ ràng** thay vì chuyển trực tiếp `String[]` vào phép tổng hợp.

Ví dụ:

~~~java
record RawSale(
    int lineNo, String eventId, String channel, String sku,
    String quantityText, String unitPriceText, String occurredAtText
) {}

record Sale(
    String eventId, String channel, String sku,
    long quantity, long unitPriceVnd, java.time.Instant occurredAt
) {}

record Problem(int lineNo, String code) {}
~~~

**RawSale** chứa giá trị chưa tin cậy từ dữ liệu bên ngoài và vị trí để truy lỗi. **Sale** chứa giá trị đã được chuyển kiểu và kiểm tra. **Problem** đại diện một trường hợp không thể đưa vào tính toán.

Một công đoạn nên công bố rõ:

| Thuộc tính | Hợp đồng đề xuất |
| --- | --- |
| **Input** | Byte/message, charset, schema version, vị trí nguồn |
| **Output thành công** | `Sale` có các trường đã chuẩn hóa và đúng kiểu |
| **Output lỗi** | `Problem` chứa reason code, line/offset, nguồn và tham chiếu payload |
| **Giới hạn** | Kích thước record, tập charset/định dạng được hỗ trợ |
| **Tính thuần túy** | Cùng một input, schema và cấu hình cho cùng kết quả parse/validate |
| **Không tự đoán** | Thiếu trường/đơn vị/phiên bản thì từ chối hoặc áp dụng mặc định **đã công bố** |
| **Truy vết** | Liên kết được bản ghi nguồn với kết quả tính toán hoặc lý do loại |

**Không nên gửi `null` hay một `Sale` “nửa hợp lệ” xuống công đoạn tính toán.** Nếu muốn hỗ trợ trạng thái *pending* vì cần dữ liệu tham chiếu hoặc metadata khác, đó nên là loại đầu ra riêng với chính sách và hạn mức chờ.

### 4.1. Hợp đồng chuyển kiểu và chuẩn hóa

Giả sử hợp đồng đầu vào yêu cầu:

| Trường | Quy tắc | Vì sao |
| --- | --- | --- |
| `eventId` | Bắt buộc, không rỗng; cắt khoảng trắng; phân biệt hoa/thường | Nhận diện một sự kiện ổn định khi retry |
| `channel` | Chỉ `WEB` hoặc `STORE`, viết hoa | Tránh nhiều tên cùng nghĩa |
| `sku` | Bắt buộc; cắt khoảng trắng, chuyển hoa bằng `Locale.ROOT` | Gom cùng SKU theo quy ước đã duyệt |
| `quantity` | Số nguyên dương trong phạm vi `long` | Không nhận bản ghi bán với lượng 0/âm |
| `unitPriceVnd` | Số nguyên không âm; đơn vị VND | Không cộng nhầm kiểu tiền hoặc đơn vị |
| `occurredAt` | Chuỗi ISO-8601 parse được thành `Instant` | Phục vụ truy vết và xử lý theo event time |
| `eventId` lặp | Chỉ tính một lần nếu nội dung chuẩn hóa tương đương | Giảm tác động do retry |

Ví dụ này **không tự hỗ trợ hoàn tiền hoặc giảm giá**: các loại sự kiện ấy cần hợp đồng và công thức riêng. Đơn giá trong giao dịch là dữ liệu nghiệp vụ, không được tự lấy từ giá sản phẩm hiện tại trừ khi hợp đồng nói rõ.

## 5. Ví dụ Java 17: đọc byte, parse, validate rồi mới tính doanh thu

Ví dụ dùng **định dạng văn bản minh họa sáu cột phân cách bằng ký tự `|`**, một bản ghi trên một dòng, **không cho ký tự `|` hoặc newline bên trong giá trị**. Đây là một **hợp đồng định dạng đơn giản riêng của bài**, không phải CSV RFC 4180 tổng quát.

### 5.1. Bộ dữ liệu

~~~text
eventId|channel|sku|quantity|unitPriceVnd|occurredAt
E-01|WEB| pen |2|5000|2026-11-01T10:00:00Z
E-02|STORE|BOOK|1|20000|2026-11-01T10:01:00Z
E-03|WEB|PEN|0|5000|2026-11-01T10:02:00Z
E-04|WEB|PEN|1|abc|2026-11-01T10:03:00Z
E-05|STORE|PEN|3|5000|2026-11-01T10:04:00Z
E-06|STORE|BOOK|1|20000|bad-time
E-02|STORE|BOOK|1|20000|2026-11-01T10:01:00Z
~~~

Giải thích kỳ vọng: có **7 bản ghi dữ liệu** (không tính header); trong đó **3 sự kiện hợp lệ duy nhất**, **1 bản ghi gửi lại** (`E-02`), **3 bản ghi bị từ chối** (số lượng 0, giá sai kiểu, timestamp sai). Doanh thu **PEN = 25.000 VND**, **BOOK = 20.000 VND**, tổng **45.000 VND**.

### 5.2. Chương trình đầy đủ

Lưu mã sau thành **ReadingSeparationDemo.java** (để chạy độc lập, ngoài phạm vi thao tác của bài):

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class ReadingSeparationDemo {
    // Sau parse, cac truong van la chuoi chua duoc tin cay.
    record RawSale(
        int lineNo, String eventId, String channel, String sku,
        String quantityText, String unitPriceText, String occurredAtText
    ) {}

    // Chi duoc tao sau khi kiem tra hop dong va chuyen kieu.
    record Sale(
        String eventId, String channel, String sku,
        long quantity, long unitPriceVnd, Instant occurredAt
    ) {}

    record Problem(int lineNo, String code) {}

    // Buoc 1: bytes -> text. Khong am tham thay byte loi.
    static String decodeUtf8Strict(byte[] bytes)
            throws CharacterCodingException {
        return StandardCharsets.UTF_8.newDecoder()
            .onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT)
            .decode(ByteBuffer.wrap(bytes))
            .toString();
    }

    // Buoc 2: tach cot theo dinh dang | don gian cua vi du.
    static RawSale parseLine(int lineNo, String line) {
        String[] c = line.split("\\|", -1);
        if (c.length != 6) {
            throw new IllegalArgumentException("COLUMN_COUNT");
        }
        return new RawSale(lineNo, c[0], c[1], c[2],
            c[3], c[4], c[5]);
    }

    static String required(String value, String code) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(code);
        }
        return value.trim();
    }

    // Buoc 3: kiem tra hop dong, chuyen kieu va chuan hoa.
    static Sale validateAndConvert(RawSale raw) {
        String eventId = required(raw.eventId(), "MISSING_EVENT_ID");
        String channel = required(raw.channel(), "MISSING_CHANNEL")
            .toUpperCase(Locale.ROOT);
        if (!Set.of("WEB", "STORE").contains(channel)) {
            throw new IllegalArgumentException("UNKNOWN_CHANNEL");
        }
        String sku = required(raw.sku(), "MISSING_SKU")
            .toUpperCase(Locale.ROOT);

        long qty;
        try {
            qty = Long.parseLong(
                required(raw.quantityText(), "MISSING_QUANTITY"));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("INVALID_QUANTITY_FORMAT");
        }
        if (qty <= 0) {
            throw new IllegalArgumentException("INVALID_QUANTITY");
        }

        long price;
        try {
            price = Long.parseLong(
                required(raw.unitPriceText(), "MISSING_PRICE"));
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("INVALID_PRICE_FORMAT");
        }
        if (price < 0) {
            throw new IllegalArgumentException("INVALID_PRICE");
        }

        Instant time;
        try {
            time = Instant.parse(
                required(raw.occurredAtText(), "MISSING_TIME"));
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException("INVALID_TIME");
        }

        try {
            Math.multiplyExact(qty, price);
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException("AMOUNT_OVERFLOW");
        }
        return new Sale(eventId, channel, sku, qty, price, time);
    }

    public static void main(String[] args)
            throws CharacterCodingException {
        // Trong he thong that, bytes den tu file, API hoac broker.
        String payload = String.join("\n",
            "eventId|channel|sku|quantity|unitPriceVnd|occurredAt",
            "E-01|WEB| pen |2|5000|2026-11-01T10:00:00Z",
            "E-02|STORE|BOOK|1|20000|2026-11-01T10:01:00Z",
            "E-03|WEB|PEN|0|5000|2026-11-01T10:02:00Z",
            "E-04|WEB|PEN|1|abc|2026-11-01T10:03:00Z",
            "E-05|STORE|PEN|3|5000|2026-11-01T10:04:00Z",
            "E-06|STORE|BOOK|1|20000|bad-time",
            "E-02|STORE|BOOK|1|20000|2026-11-01T10:01:00Z"
        );
        byte[] inputBytes = payload.getBytes(StandardCharsets.UTF_8);

        // Decode hoan tat truoc khi bat dau tinh toan.
        String text = decodeUtf8Strict(inputBytes);
        List<String> lines = text.lines().toList();
        String header =
            "eventId|channel|sku|quantity|unitPriceVnd|occurredAt";
        if (lines.isEmpty() || !header.equals(lines.get(0))) {
            throw new IllegalStateException("UNSUPPORTED_SCHEMA");
        }

        // Parse: giu duoc lineNo de tra nguoc loi.
        List<RawSale> parsed = new ArrayList<>();
        List<Problem> problems = new ArrayList<>();
        for (int i = 1; i < lines.size(); i++) {
            int lineNo = i + 1;
            try {
                parsed.add(parseLine(lineNo, lines.get(i)));
            } catch (IllegalArgumentException ex) {
                problems.add(new Problem(lineNo, ex.getMessage()));
            }
        }

        // Validate/convert: chua tinh doanh thu o day.
        List<Sale> valid = new ArrayList<>();
        for (RawSale raw : parsed) {
            try {
                valid.add(validateAndConvert(raw));
            } catch (IllegalArgumentException ex) {
                problems.add(new Problem(raw.lineNo(), ex.getMessage()));
            }
        }

        // Computation: chi nhan Sale da duoc validate.
        // Dedup trong pham vi batch, giu ban ghi dau tien.
        Map<String, Sale> unique = new LinkedHashMap<>();
        int duplicates = 0;
        for (Sale sale : valid) {
            Sale previous = unique.putIfAbsent(sale.eventId(), sale);
            if (previous != null) {
                if (previous.equals(sale)) {
                    duplicates++;
                } else {
                    problems.add(new Problem(
                        -1, "CONFLICTING_EVENT_ID"));
                }
            }
        }

        // Group + aggregate, khong can parse chuoi nua.
        Map<String, Long> revenueBySku = unique.values().stream()
            .collect(Collectors.toMap(
                Sale::sku,
                s -> Math.multiplyExact(
                    s.quantity(), s.unitPriceVnd()),
                Math::addExact,
                TreeMap::new
            ));
        long total = revenueBySku.values().stream()
            .reduce(0L, Math::addExact);

        // Doi soat cac duong du lieu khong chong lan.
        int inputRows = lines.size() - 1;
        if (inputRows != unique.size()
                + duplicates + problems.size()
                || unique.size() != 3 || duplicates != 1
                || problems.size() != 3 || total != 45_000L) {
            throw new IllegalStateException("RECONCILIATION_FAILED");
        }

        revenueBySku.forEach((sku, vnd) ->
            System.out.printf("%s=%d VND%n", sku, vnd));
        System.out.printf(
            "inputRows=%d parsed=%d accepted=%d duplicates=%d rejected=%d%n",
            inputRows, parsed.size(), unique.size(),
            duplicates, problems.size());
        System.out.println("total=" + total + " VND");
        problems.forEach(p ->
            System.out.printf("error.line=%d code=%s%n",
                p.lineNo(), p.code()));
    }
}
~~~

Chạy với Java 17:

~~~bash
javac ReadingSeparationDemo.java
java ReadingSeparationDemo
~~~

Kết quả dự kiến cho bộ dữ liệu:

~~~text
BOOK=20000 VND
PEN=25000 VND
inputRows=7 parsed=7 accepted=3 duplicates=1 rejected=3
total=45000 VND
error.line=4 code=INVALID_QUANTITY
error.line=5 code=INVALID_PRICE_FORMAT
error.line=7 code=INVALID_TIME
~~~

### 5.3. Vì sao đoạn mã có ranh giới rõ ràng?

| Hàm/khối | Trách nhiệm | Không được làm |
| --- | --- | --- |
| `decodeUtf8Strict` | Chuyển bytes thành text hoặc báo lỗi encoding | Đoán số tiền, sửa mã SKU |
| `parseLine` | Xác định sáu cột và giữ `lineNo` | Cộng doanh thu hoặc quyết định trùng sự kiện |
| `validateAndConvert` | Chuyển chuỗi thành kiểu mạnh, kiểm tra hợp đồng, chuẩn hóa | Ghi kết quả vào sink hoặc tính tổng batch |
| `unique` | Loại tác động trùng theo `eventId` | Tự hiểu lại định dạng dữ liệu |
| `revenueBySku` | Gom nhóm và cộng số liệu đã hợp lệ | Parse số liệu nguồn, bỏ qua lỗi âm thầm |
| `problems` và đối soát | Ghi nhận đường lỗi, bảo đảm đủ số bản ghi | Tự đánh dấu bản ghi cách ly là đã xử lý thành công |

Trình tự này dễ thử độc lập: byte lỗi → decoder báo lỗi; sai số cột → parser báo lỗi; `"abc"` → bộ kiểm tra kiểu báo lỗi; sự kiện được gửi hai lần → bộ tính chỉ cộng một lần.

**Giới hạn của ví dụ:** Dữ liệu bytes được tạo trong bộ nhớ để chương trình độc lập và có thể lặp lại; bản thực tế cần đọc file, broker hoặc API, lưu offset và ghi lỗi vào nơi bền vững. Các dòng không có quote/escape theo hợp đồng đơn giản. Ví dụ dùng `long` cho VND nguyên và kiểm tra overflow; với nghiệp vụ tiền có phần lẻ hoặc nhiều đơn vị, phải dùng mô hình số tiền thích hợp, chẳng hạn `BigDecimal` kèm currency. `problems` chỉ lưu dòng và mã lỗi; hệ thống thực cần lưu tham chiếu nguồn, vị trí, payload/trace có kiểm soát quyền. Một ID phát lại sau restart cần trạng thái loại trùng hoặc sink idempotent, không chỉ `LinkedHashMap` trong RAM.

Nếu cùng một `eventId` xuất hiện nhưng nội dung khác, bộ tính trong ví dụ ghi `CONFLICTING_EVENT_ID`, **không thay thế dữ liệu đã chấp nhận**. Với production, nên mang `source line/offset` tới cả kiểu `Sale` hoặc wrapper provenance để biết chính xác bản ghi xung đột nằm ở đâu, thay vì dùng `-1` như mã minh họa.

## 6. Kiểm chứng ranh giới: từ đơn vị đến đầu cuối

Tách decode và compute giúp tạo bộ kiểm thử ở nhiều cấp, không trộn lỗi dữ liệu với sai công thức.

### 6.1. Kiểm tra decoder

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Byte UTF-8 hợp lệ, có dấu tiếng Việt | Nội dung được giữ nguyên |
| Chuỗi byte UTF-8 sai | `CharacterCodingException` hoặc lỗi decode đã định |
| BOM xuất hiện ngoài quy tắc | Từ chối hoặc xử lý chính xác theo hợp đồng |
| Text bị cắt giữa các chunk mạng | Decoder tăng dần ghép đủ ký tự, không tạo ký tự thay thế |
| Một record vượt giới hạn kích thước | Báo lỗi nguồn/record, không cấp phát vô hạn |
| Charset khác UTF-8 nhưng khai báo UTF-8 | Không âm thầm suy đoán bảng mã |

### 6.2. Kiểm tra parser và validator

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Đủ sáu cột | Tạo `RawSale` có `lineNo` đúng |
| Thiếu hoặc thừa cột | `COLUMN_COUNT`, không đi vào compute |
| Chuỗi rỗng ở `sku` | `MISSING_SKU` |
| `quantity=0` | `INVALID_QUANTITY` |
| `quantity="abc"` | `INVALID_QUANTITY_FORMAT` |
| `unitPriceVnd="-1"` | `INVALID_PRICE` |
| Giá × số lượng vượt `long` | `AMOUNT_OVERFLOW` |
| `occurredAt` sai cú pháp | `INVALID_TIME` |
| Hai bản ghi cùng eventId/nội dung | Một accepted, một duplicate |
| Hai bản ghi cùng eventId nhưng khác payload | Một accepted, một conflict theo hợp đồng |

### 6.3. Kiểm tra công đoạn tính toán

Với ba sự kiện hợp lệ của bộ dữ liệu, bất biến:

\[
7=3_{\text{accepted}}+1_{\text{duplicate}}+3_{\text{rejected}}
\]

và:

\[
45000=10000+20000+15000
=25000_{\text{PEN}}+20000_{\text{BOOK}}
\]

Không được loại bỏ dữ liệu không hợp lệ rồi báo rằng **mọi giao dịch của nguồn đã được phản ánh**. Kết quả của pipeline chỉ đúng trong **phạm vi các sự kiện đã chấp nhận** và cần công bố số liệu chờ xử lý/ngoại lệ.

Trong kiểm thử lớn hơn, cần thử cả **dataset rỗng**, bản ghi rất lớn, timestamp ở biên ngày, khóa trùng qua nhiều batch, nguồn tham chiếu thay đổi, lỗi sink sau commit và khởi động lại giữa chừng.

### 6.4. Kiểm thử thuộc tính và khả năng tái lập

- **Cùng input bytes + cùng schema/version + cùng cấu hình** ⇒ cùng kết quả parse/validate.
- **Đổi thứ tự những sự kiện độc lập** ⇒ tổng cuối không đổi nếu phép tính giao hoán và đã loại trùng đúng.
- **Chèn bản ghi replay nguyên vẹn** ⇒ doanh thu không đổi, chỉ số duplicate tăng.
- **Chèn bản ghi ngoài hợp đồng** ⇒ accepted và tổng không đổi, số lỗi tăng.
- **Tái chạy cùng batch** ⇒ ghi sink có version/idempotency phù hợp, không cộng doanh thu lần hai.

Đây là những **bất biến cần kiểm thử**, không phải đảm bảo sẵn có của Java Stream API.

## 7. Thiết kế ranh giới cho batch, streaming và xử lý phân tán

### 7.1. Batch

Với batch hữu hạn, có thể tách các bước đọc, decode, parse, validate thành công đoạn riêng, kết quả trung gian là `List<RawSale>`/`List<Sale>` hoặc tệp trung gian có version:

- Xác định **batchId**, snapshot nguồn, schema và charset.
- Ghi nhận số byte/bản ghi đọc, số decode/parse/validate thành công, số lỗi theo lý do.
- Xác định chính sách **fail whole batch** hoặc **quarantine từng bản ghi**.
- Nếu có file trung gian, gắn checksum/phiên bản để bảo đảm compute dùng đúng nguồn đã kiểm tra.
- Khi rerun, kết quả tổng hợp và sink phải tái lập, không nhân đôi tác động.

**Đánh đổi:** Tạo nhiều `List` giúp dễ quan sát nhưng tốn RAM. Với dữ liệu lớn, có thể dùng iterator/lazy stream, chunk/batch có giới hạn hoặc định dạng trung gian trên đĩa; dù tối ưu, **ranh giới trách nhiệm và lỗi** vẫn cần tồn tại.

### 7.2. Streaming

Với sự kiện đến liên tục:

~~~mermaid
flowchart LR
    A["Broker / network bytes"] --> B["Framing + decoder"]
    B --> C["Parser + schema validation"]
    C --> D["Bản ghi typed hợp lệ"]
    D --> E["Dedup / event-time window"]
    E --> F["Join + aggregate + sink"]
    C -->|Sai hợp đồng| Q["Dead-letter / quarantine"]
    B -->|Lỗi message| Q
    F -->|Retry| R["State / checkpoint"]
~~~

Ở đây cần thêm:

1. **Framing đúng giữa các chunk/message.** Không đánh đồng một lần đọc socket với một sự kiện hoàn chỉnh.
2. **Quản lý tốc độ:** nếu decode/parse nhanh hơn compute, hàng đợi giữa các stage có thể tăng; nếu compute chậm thì cần **backpressure** về nguồn hoặc buffer bền vững có giới hạn.
3. **Độ mới và thời gian:** `eventTime` chỉ đáng tin sau validate; mới có thể dùng nó trong cửa sổ, watermark, allowed lateness. Không dùng chuỗi thời gian chưa parse để quyết định đúng cửa sổ.
4. **Lỗi được phân loại:** lỗi cấu trúc của một message không nhất thiết làm cả consumer dừng vĩnh viễn; cần chính sách và kênh riêng.
5. **Khôi phục:** checkpoint/offset, trạng thái dedup và sink phải phù hợp để retry không làm tăng số liệu.

**Chú ý:** Nếu decode lỗi ở cấp cả frame/message, có thể chưa có `eventId` để ghi nhận; cần dùng **topic/partition/offset, file path, byte range hoặc message ID của hệ thống nhận** để truy vết.

### 7.3. Phân tán

Trong hệ thống phân tán, mỗi worker có thể giải mã/parse một phần dữ liệu. Khi đó:

| Vấn đề | Yêu cầu thiết kế |
| --- | --- |
| **Schema/version** | Mọi worker dùng cùng contract/version tương thích |
| **Charset và time zone** | Không phụ thuộc cấu hình mặc định của máy |
| **Khóa phân vùng** | Chuẩn hóa khóa trước khi partition theo khóa nghiệp vụ |
| **Dedup** | Phạm vi idempotency phải đúng giữa các worker và qua restart |
| **Join** | Dữ liệu tham chiếu cần phiên bản/điều kiện thời gian nhất quán |
| **Tổng hợp** | Công thức gộp và chính sách overflow giống nhau |
| **Đối soát** | Gom chỉ số accepted/rejected/duplicate từ mọi partition, tránh đếm trùng |
| **Bộ đệm và tải** | Quản lý áp lực giữa các stage, tránh hết RAM ở node nóng |

Một công đoạn parse chạy song song không tự bảo đảm kết quả tổng hợp đúng. Chẳng hạn hai worker có cùng `eventId` bị phát lại vẫn có thể **mỗi worker tính một lần** nếu không có chiến lược dedup nhất quán.

## 8. Hiệu năng: tách trách nhiệm không có nghĩa nhất thiết phải ghi nhiều lần

Tách **logic** và **trách nhiệm** không buộc mọi stage phải tạo file hay sao chép toàn bộ dữ liệu. Một kiến trúc có thể:

- Dùng một `Iterator` hoặc pipeline streaming có **ranh giới parse/validate rõ trong code**, đưa `Sale` hợp lệ xuống compute.
- Dùng batch nhỏ để giảm overhead I/O và tránh giữ cả nguồn trong RAM.
- Dùng tập kiểm tra lỗi và chỉ số riêng mà không vật lý hóa tất cả bản ghi trung gian.
- Kết hợp có chủ đích một số phép `map`/`filter` sau khi hợp đồng đã rõ, nhưng không làm mất khả năng phân loại lỗi.

Một phép tối ưu không được đổi ngữ nghĩa:

| Thay đổi | Lợi ích có thể có | Rủi ro nếu thiếu kiểm soát |
| --- | --- | --- |
| Decode/parse theo chunk | Giới hạn bộ nhớ | Cắt đôi ký tự hoặc bản ghi, sai ranh giới |
| Song song hóa parser | Tăng throughput khi CPU-bound | Đảo thứ tự, khó đối soát vị trí, tăng contention |
| Gộp parse và validate trong một operator | Ít đối tượng trung gian | Khó phân biệt lỗi encoding, cấu trúc và nghiệp vụ |
| Cache kết quả join | Giảm I/O | Dùng dữ liệu tham chiếu cũ |
| Lọc sớm | Giảm dữ liệu vào compute | Mất chứng cứ về bản ghi bị loại nếu không ghi lại |
| Retry từ offset | Khôi phục dữ liệu sau lỗi | Tính trùng khi state/sink không idempotent |

**Cách đánh giá:** đo đồng thời độ chính xác/đối soát, thông lượng, p95/p99 độ trễ, CPU, heap, GC, network/disk I/O và số lỗi theo stage. Không dùng kết quả throughput cao hơn làm lý do bỏ kiểm tra hợp đồng.

## 9. Các lỗi thiết kế thường gặp

| Cách làm dễ sai | Hệ quả | Cách sửa |
| --- | --- | --- |
| Dùng charset mặc định của hệ điều hành | Dữ liệu sai trên máy khác | Chọn charset rõ ràng từ hợp đồng |
| `new String(bytes)` rồi bỏ qua ký tự thay thế | Mất dữ liệu hoặc đổi khóa | Decoder strict hoặc chính sách replace đã duyệt |
| `split(",")` cho mọi CSV | Vỡ cột khi có quotes hoặc dấu phẩy trong giá trị | Parser theo đúng grammar CSV |
| `Long.parseLong` ngay trong phép `mapToLong` mà không tách lỗi | Một bản ghi sai làm hỏng toàn batch hoặc bị bỏ qua tùy catch | Validate/convert có reason code |
| Tự đặt giá trị rỗng thành 0 | Sai số liệu nghiệp vụ | Phân biệt null/missing/zero theo hợp đồng |
| Dùng `String` nguyên bản làm khóa group | Mã ` pen ` và `PEN` bị tách nhóm | Chuẩn hóa khóa theo quy tắc đã xác nhận |
| Loại trùng sau khi cộng tiền | Doanh thu bị tính hai lần | Dedup trước aggregation, quản lý idempotency |
| Bỏ bản ghi parse lỗi mà không đếm | Không thể đối soát | Quarantine và lưu source/offset/reason |
| Đổi schema không tăng version hoặc báo downstream | Parser có thể đọc nhầm trường | Schema version + kiểm thử tương thích |
| Parse timestamp theo múi giờ mặc định | Sai cửa sổ thời gian | `Instant`/offset rõ ràng, không đoán timezone |
| Đưa `RawSale` trực tiếp xuống compute | Mỗi stage lại tự hiểu kiểu/định dạng | Chỉ chuyển bản ghi typed đã kiểm tra |
| Dùng `Stream` Java như hệ thống streaming sự kiện | Không có checkpoint/backpressure/state tự động | Thiết kế streaming runtime riêng nếu cần |

## 10. Bài tập tự kiểm tra

### Câu hỏi

1. Trong pipeline doanh thu, `"5000"` được chuyển thành `long 5000` ở bước nào? Việc nhân `quantity × unitPriceVnd` thuộc bước nào?
2. Vì sao `new String(bytes, UTF_8)` có thể không phù hợp khi cần kiểm tra chính xác `eventId` từ bytes?
3. CSV có dòng `"E-01,\"Bút, màu xanh\",2"`. Vì sao `split(",")` không đủ? Cần dùng công cụ gì?
4. Hai dòng `" pen "` và `"PEN"` có được gộp cùng SKU không? Ai quyết định quy tắc đó?
5. Một bản ghi có `quantity="abc"` và timestamp hợp lệ. Hành vi mong đợi của pipeline đã tách ranh giới là gì?
6. Một sự kiện được parse/validate hợp lệ nhưng broker gửi lại sau restart. Vì sao decoder tốt không đủ để bảo đảm doanh thu đúng?
7. Trong batch ví dụ, 7 bản ghi nguồn có 3 accepted, 1 duplicate và 3 rejected. Nếu hệ thống báo accepted=3, duplicate=1, rejected=2 thì cần làm gì?
8. Khi streaming qua socket, một ký tự UTF-8 bị cắt giữa hai chunk. Nếu decode từng chunk độc lập, điều gì có thể xảy ra?
9. Nếu nguồn đổi từ VND nguyên sang đơn vị khác nhưng vẫn giữ tên trường `unitPriceVnd`, bước nào phải phát hiện hoặc ngăn việc tính sai?
10. Tại sao tách bước giải mã khỏi bước tính toán không đồng nghĩa bắt buộc phải giữ hai bản sao của toàn bộ dataset trong RAM?

### Gợi ý trả lời

1. Chuyển `"5000"` thành `long` thuộc **validate/convert**; phép nhân tiền thuộc **compute** sau khi đã kiểm tra hợp đồng.
2. Cách chuyển byte sang `String` mặc định có thể thay các chuỗi byte lỗi bằng ký tự thay thế; **decoder strict** giúp phát hiện lỗi thay vì đổi mã ID âm thầm.
3. Dấu phẩy bên trong trường được quote là **dữ liệu**, không phải dấu phân cột. Cần **CSV parser hỗ trợ quotes và grammar đã cam kết**.
4. Chỉ gộp khi **hợp đồng nghiệp vụ** cho phép chuẩn hóa cắt khoảng trắng và không phân biệt hoa/thường; không tự quyết định bằng thói quen lập trình.
5. Báo **INVALID_QUANTITY_FORMAT**, lưu lỗi/nguồn và **không** cho dòng đó vào tính doanh thu.
6. Decoder chỉ xác định nội dung; **dedup/idempotency** cần ngăn cùng sự kiện đóng góp hai lần, kể cả qua retry và restart.
7. **Đối soát không đạt** vì 3+1+2=6; còn một bản ghi chưa được phân loại. Phải truy vết trước khi tuyên bố kết quả đầy đủ.
8. Có thể bị từ chối hoặc xuất hiện ký tự thay thế sai nếu decoder không giữ trạng thái giữa các chunk. Cần decoder tăng dần/framing đúng.
9. Hợp đồng schema/version và **validation ngữ nghĩa đơn vị tiền** phải chặn hoặc điều hướng dữ liệu mới; phép tổng không được phỏng đoán.
10. Có thể dùng iterator, stream có kiểm soát, batch nhỏ hoặc pipeline lazy. Cần **ranh giới logic và lỗi rõ ràng**, không nhất thiết vật lý hóa từng dataset.

## Ghi nhớ

- **Decode** chuyển dữ liệu được mã hóa thành biểu diễn có thể đọc; **parse** tách cấu trúc; **validate/convert** tạo bản ghi có kiểu và quy tắc rõ ràng; **compute** xử lý nghiệp vụ trên dữ liệu đã được chấp nhận.
- Tách ranh giới để **báo lỗi đúng tầng**, giữ nguồn gốc bản ghi và tránh tự gán mặc định làm sai dữ liệu.
- Bản ghi không hợp lệ phải có **đường xử lý riêng và số liệu đối soát**, không âm thầm biến mất khỏi tập dữ liệu.
- Sự kiện hợp lệ vẫn có thể bị **trùng, đến muộn hoặc sai thứ tự**; cần quy tắc dedup, state, thời gian và kết quả đầu ra bên cạnh decoding.
- **Java Collections và Stream API** hỗ trợ lọc, biến đổi, gom nhóm, join và tổng hợp các bản ghi typed; không tự biến thành streaming runtime có checkpoint, backpressure hay xử lý phân tán.
- Trong **batch, streaming và xử lý phân tán**, ranh giới trách nhiệm vẫn giữ nguyên, còn cơ chế đọc theo chunk, trạng thái bền vững, retry, watermark, điều tiết tải và kiểm chứng đầu cuối phải được bổ sung phù hợp.

Đối với **DATA_PROCESSING**, tách bước giải mã dữ liệu khỏi bước tính toán là cách thiết kế pipeline **dễ hiểu, có thể kiểm tra và có thể sửa chữa**: đầu vào thô được diễn giải một lần theo hợp đồng; các công đoạn **chuẩn hóa, lọc, biến đổi, join, gom nhóm và tổng hợp** chỉ sử dụng những bản ghi đã đủ điều kiện, đồng thời mọi trường hợp chưa đủ điều kiện đều được ghi nhận để xử lý theo chính sách.
