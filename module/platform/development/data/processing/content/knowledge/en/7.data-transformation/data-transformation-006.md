# Chọn, đổi tên và loại bỏ thuộc tính theo hợp đồng

> **Chương:** Biến đổi dữ liệu  
> **Module:** DATA_PROCESSING — Thiết kế pipeline xử lý dữ liệu qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp, kết hợp Java Collections và Stream API. Người học phân biệt batch, streaming và xử lý phân tán, đồng thời giải quyết trạng thái, cửa sổ thời gian, điều tiết tải, lỗi và kiểm chứng kết quả.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **chọn thuộc tính (projection/select)**, **đổi tên (rename/alias)** và **loại bỏ (drop)** trong pipeline xử lý dữ liệu.
2. Xác định tập trường đầu ra từ **hợp đồng dữ liệu**, gồm khóa định danh, kiểu, đơn vị, ngữ nghĩa, nullability, thời gian, phiên bản và yêu cầu của consumer.
3. Phân biệt **đổi tên đơn thuần** với **chuyển đổi ngữ nghĩa/kiểu/đơn vị**; tránh đặt tên mới khiến dữ liệu được hiểu sai.
4. Áp dụng quy tắc xử lý khi trường **bị thiếu, null, không hợp lệ, trùng tên hoặc thay đổi theo schema version**.
5. Dùng Java 17 và Stream API thực hiện projection theo allowlist, rename có kiểm tra, và drop trường không thuộc hợp đồng.
6. Giải thích ảnh hưởng của projection tới **join, group-by, cửa sổ thời gian, deduplication, khả năng phát lại, lineage, quyền riêng tư và hiệu năng** trong batch/streaming.
7. Kiểm thử việc chuyển schema bằng bất biến, trường hợp bất thường và đối soát trước/sau biến đổi.

## 2. Bài toán: một sự kiện nguồn có nhiều trường hơn nhu cầu xử lý

Giả sử hệ thống thu tiền phát sự kiện thanh toán thành công dưới dạng JSON:

~~~json
{
  "event_id": "EVT-101",
  "event_type": "PAYMENT_CAPTURED",
  "account_ref": "A01",
  "occurred_at": "2026-11-29T10:00:05Z",
  "captured_amount_vnd": 150000,
  "currency": "VND",
  "schema_version": 1,
  "retry_attempt": 2,
  "debug_token": "internal-only"
}
~~~

Yêu cầu của pipeline: **tổng hợp số tiền đã thu theo tài khoản và phút phát sinh giao dịch**, đồng thời có thể nhận diện sự kiện được gửi lại. Tầng xử lý kế tiếp cần một cấu trúc ổn định:

~~~json
{
  "eventId": "EVT-101",
  "accountId": "A01",
  "eventTime": "2026-11-29T10:00:05Z",
  "amountVnd": 150000,
  "currency": "VND",
  "schemaVersion": 1
}
~~~

Các trường nguồn không cần ở cấu trúc kết quả:

- `retry_attempt` thuộc metadata vận chuyển, có thể được ingestion thống kê trước khi tạo dữ liệu chuẩn.
- `debug_token` thuộc thông tin nội bộ, phải được kiểm soát quyền truy cập ở nguồn và **không được chuyển tới dữ liệu phân tích**.
- `event_type` đã được kiểm tra bằng bộ lọc chỉ chấp nhận `PAYMENT_CAPTURED`. Loại khỏi cấu trúc đích chỉ hợp lệ khi hợp đồng của đích **bảo đảm mọi bản ghi đều mang cùng loại sự kiện**.

Ngược lại, không được loại `event_id` nếu tầng sau phải chống trùng khi replay; không được loại `occurred_at` nếu cần nhóm theo **event time**. Không thể suy ra trường nào “thừa” chỉ từ việc một truy vấn hiện tại chưa dùng đến nó.

**Chú ý ngữ nghĩa:** `captured_amount_vnd` là “số tiền đã thu”, không đồng nghĩa với giá trị đơn đặt, số tiền đã đối soát, tiền sau hoàn hay doanh thu kế toán. Đổi tên thành `amountVnd` chỉ chấp nhận được vì **hợp đồng đầu ra quy định đó là số tiền đã thu** và tiền tệ luôn là VND. Nếu có đa tiền tệ, phải bổ sung quy tắc chuyển đổi hoặc giữ đơn vị nguồn; không thể chỉ đổi tên là đã chuyển đổi tiền tệ.

## 3. Ba phép biến đổi cơ bản

### 3.1. Chọn trường (projection)

Projection lấy một tập thuộc tính từ bản ghi đầu vào để tạo cấu trúc mong muốn:

~~~text
Nguồn:  {event_id, event_type, account_ref, occurred_at,
         captured_amount_vnd, currency, schema_version,
         retry_attempt, debug_token}

Chọn:   {event_id, account_ref, occurred_at,
         captured_amount_vnd, currency, schema_version}
~~~

Trong đại số quan hệ, có thể ký hiệu projection là \(\pi_{\text{các cột được chọn}}(R)\). Trong Java, phép này thường tương ứng với việc xây **record/DTO mới**, hoặc `Map` mới chỉ chứa các khóa được hợp đồng cho phép.

**Allowlist (danh sách trường cho phép)** thường an toàn hơn “lấy tất cả rồi bỏ một số trường”: nếu producer tự thêm `private_note` vào nguồn, trường mới **không tự xuất hiện** trong output. Ngược lại, việc dựa vào `SELECT *` có thể vô tình thay đổi schema đầu ra hoặc rò rỉ dữ liệu.

Projection là phép biến đổi **theo hàng** khi mỗi bản ghi nguồn tạo một bản ghi đích và không có bộ lọc/nhân hàng đi kèm. Nó không tự làm giảm số bản ghi, không loại trùng và không làm sạch các giá trị sai.

### 3.2. Đổi tên (rename)

Đổi tên thay **tên thuộc tính**, không tự thay đổi kiểu, giá trị hoặc ý nghĩa:

~~~text
event_id             -> eventId
account_ref          -> accountId
occurred_at          -> eventTime
captured_amount_vnd  -> amountVnd
schema_version       -> schemaVersion
currency             -> currency
~~~

Đổi `occurred_at` thành `eventTime` hợp lệ khi hợp đồng nguồn xác nhận trường đó thực sự là **thời điểm nghiệp vụ phát sinh giao dịch**. Nếu nó là giờ consumer nhận thông điệp, đổi tên không làm nó trở thành event time.

Một phép đổi tên phải tránh **va chạm (collision)**: nếu nguồn đã có `accountId` và đồng thời có `account_ref`, cả hai cùng được ánh xạ thành `accountId` thì phải xác định version/ưu tiên/xung đột theo hợp đồng. Không được âm thầm giữ giá trị sau cùng theo thứ tự duyệt map.

### 3.3. Loại bỏ (drop)

Drop bỏ các thuộc tính khỏi bản ghi **ở ranh giới đầu ra đã định**:

~~~text
retry_attempt -> không thuộc schema xử lý nghiệp vụ
debug_token   -> không được phép đi qua ranh giới phân tích
event_type    -> dùng để lọc rồi có thể bỏ khi output chỉ chứa PAYMENT_CAPTURED
~~~

Một trường bị drop khỏi DTO của pipeline **không nhất thiết bị xóa khỏi hệ thống nguồn hay vùng raw**. Dữ liệu thô có thể được lưu theo chính sách truy vết, bảo mật và thời gian lưu riêng. Nếu yêu cầu là xóa dữ liệu nhạy cảm khỏi mọi nơi lưu, chỉ gọi `remove` trên một object ở downstream là **không đáp ứng yêu cầu đó**.

### 3.4. Bảng so sánh

| Phép biến đổi | Thay đổi tên trường | Thay đổi số trường | Thay đổi giá trị | Rủi ro chính |
| --- | --- | --- | --- | --- |
| Projection / select | Có thể giữ nguyên | Thường giảm | Không nhất thiết | Bỏ thiếu khóa hoặc metadata cần cho bước sau |
| Rename / alias | Có | Thường không | Không, nếu chỉ rename | Đặt tên sai nghĩa hoặc đụng tên |
| Drop | Không đổi tên trường còn lại | Giảm | Không đổi các trường còn lại | Mất dữ liệu cần cho dedup, join, window, audit |
| Cast / normalize | Có thể | Không nhất thiết | Có thể | Tràn số, sai múi giờ, mất precision |
| Derive / compute | Tạo hoặc thay trường | Có thể tăng | Có | Sai công thức, lẫn đơn vị, null không rõ |
| Filter | Không nhất thiết | Không nhất thiết | Loại **bản ghi**, không phải cột | Bỏ nhầm sự kiện hợp lệ |
| Flatten / explode | Có thể | Thường tăng cột/hàng | Có thể lặp giá trị cha | Nhân bản hàng và tổng khi join/group-by |

Trong code, các thao tác có thể được ghép trong một hàm chuyển đổi, nhưng khi **thiết kế và kiểm thử** phải phân biệt trách nhiệm của từng phép.

## 4. Xây dựng hợp đồng trường đầu vào và đầu ra

Một bản hợp đồng tốt cho biết **vì sao trường cần có, ai cấp giá trị và cách xử lý nếu nó bất thường**, chứ không chỉ liệt kê tên trường.

### 4.1. Bảng ánh xạ minh họa

| Trường nguồn | Trường đích | Kiểu đích | Bắt buộc | Quy tắc |
| --- | --- | --- | --- | --- |
| `event_id` | `eventId` | String | Có | Không rỗng; ID ổn định qua retry |
| `account_ref` | `accountId` | String | Có | Giữ nguyên danh tính tài khoản theo nguồn |
| `occurred_at` | `eventTime` | Instant | Có | Parse thời điểm có offset thành UTC instant |
| `captured_amount_vnd` | `amountVnd` | Long | Có | VND; không âm, kiểm tra miền số |
| `currency` | `currency` | String | Có | Chỉ chấp nhận `VND` trong ví dụ |
| `schema_version` | `schemaVersion` | Integer | Có | Hiện hỗ trợ version 1 |
| `event_type` | — | String | Có cho bước lọc | Chỉ nhận `PAYMENT_CAPTURED` |
| `retry_attempt` | — | Integer | Không | Đo telemetry nếu cần rồi drop |
| `debug_token` | — | String | Không | Không chuyển qua vùng kết quả; kiểm soát log/raw |

Ví dụ dùng **giá trị khoản thu không âm**: trường `amountVnd=0` có thể hợp lệ nếu chính sách cho phép khoản thu 0; hệ thống thực tế phải quyết định rõ `> 0` hay `>= 0`. Khoản hoàn tiền, chargeback và đảo bút toán cần loại sự kiện/công thức riêng; đừng tự mặc định chúng là khoản thu âm.

### 4.2. Thuộc tính của hợp đồng không thể bỏ qua

- **Grain:** mỗi output record là **một sự kiện thu tiền hợp lệ**, không phải một khách hàng hay một cửa sổ phút.
- **Định danh:** `eventId` dùng nhận diện lần sự kiện; nếu có cập nhật giao dịch theo revision, cần thêm `paymentId`/`revision` hoặc khóa/version tương ứng trước khi tính tổng.
- **Thời gian:** `eventTime` khác `ingestedAt` và `processedAt`; việc đổi tên phải giữ đúng nguồn thời gian.
- **Đơn vị:** `amountVnd` thuộc số nguyên VND; không ghép với số tiền tính bằng cent của tiền khác.
- **Nullability:** trường required không được null/missing/trống; trường optional cần quy tắc default rõ ràng.
- **Version:** phép map tên, parse kiểu và quy tắc lọc phụ thuộc `schemaVersion`.
- **Phạm vi quyền:** trường nhạy cảm chỉ tới được những consumer đã được cho phép.
- **Truy vết:** có thể cần giữ `sourceSystem`, `sourceOffset`, `contractVersion` trong metadata riêng, dù không nằm trong payload nghiệp vụ.

Nếu downstream thực hiện join theo `orderId`, hợp đồng trung gian phải giữ `orderId` tới sau phép join. Nếu downstream chống trùng theo `eventId`, drop quá sớm sẽ làm việc replay có thể cộng tiền hai lần.

### 4.3. Thứ tự phép biến đổi theo hợp đồng

Một pipeline đơn giản:

~~~mermaid
flowchart LR
    S["Nguồn dữ liệu thô"] --> D["Decode và nhận diện schema"]
    D --> C["Kiểm tra loại sự kiện và version"]
    C --> V["Validate kiểu, null và ngữ nghĩa"]
    V --> P["Chọn + rename + drop theo allowlist"]
    P --> A["Dedup / join / tổng hợp"]
    A --> O["Sink có kiểm soát version"]
    D --> E["Quarantine lỗi parse"]
    V --> E
    C --> X["Bỏ qua loại ngoài phạm vi, có thống kê"]
~~~

Thứ tự cụ thể có thể đổi để tối ưu, nhưng **không được làm mất trường trước khi thao tác cần đến nó**. Ví dụ, đo số lần retry cần đọc `retry_attempt` trước khi drop; kiểm tra event type phải xảy ra trước khi bỏ `event_type`. Khi nguồn chứa thông tin nhạy cảm, giới hạn log và quyền truy cập phải bắt đầu **ngay từ ingestion**, không đợi đến projection.

## 5. Triển khai phép chọn, đổi tên và loại bỏ

### 5.1. SQL: chọn trường rõ ràng thay vì `SELECT *`

Giả sử bảng nguồn đã có cột đúng kiểu:

~~~sql
SELECT
    event_id            AS eventId,
    account_ref         AS accountId,
    occurred_at         AS eventTime,
    captured_amount_vnd AS amountVnd,
    currency            AS currency,
    schema_version      AS schemaVersion
FROM raw_payments
WHERE event_type = 'PAYMENT_CAPTURED'
  AND schema_version = 1
  AND currency = 'VND';
~~~

Đây là ví dụ **projection và alias**, không phải một phép chuẩn hóa hoàn chỉnh. Nếu `occurred_at` đang là string, cần parse/convert thành timestamp theo khả năng DB, và kiểm tra lỗi chuyển kiểu. Tên alias có thể bị DB tự đổi chữ hoa/chữ thường nếu không dùng ký hiệu trích dẫn theo dialect; cần kiểm tra schema đầu ra thực tế.

Cột `retry_attempt` và `debug_token` không xuất hiện vì **không được chọn**. Đừng coi `SELECT *` là schema hợp lệ cho một hợp đồng ổn định: producer thêm cột sẽ làm downstream nhận thêm trường ngoài dự kiến.

### 5.2. Java 17: record đầu ra với allowlist rõ ràng

Ví dụ Java 17 dưới đây dùng `Map<String, Object>` mô phỏng bản ghi nguồn đã được decoder chuyển thành object. Ta chọn đúng các trường cần giữ, đổi tên bằng cách xây record typed, kiểm tra version, loại giao dịch không thuộc phạm vi, và tính tổng để đối soát kết quả.

~~~java
import java.time.Instant;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class ContractProjectionExample {

    // Output schema: chỉ gồm các trường đã được hợp đồng cho phép.
    record CanonicalPayment(
        String eventId,
        String accountId,
        Instant eventTime,
        long amountVnd,
        String currency,
        int schemaVersion
    ) {}

    static String requiredText(Map<String, Object> raw, String field) {
        Object value = raw.get(field);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException("Invalid field: " + field);
        }
        return text;
    }

    static long requiredLong(Map<String, Object> raw, String field) {
        Object value = raw.get(field);
        if (!(value instanceof Long number)) {
            throw new IllegalArgumentException("Expected Long: " + field);
        }
        return number;
    }

    static int requiredInteger(Map<String, Object> raw, String field) {
        Object value = raw.get(field);
        if (!(value instanceof Integer number)) {
            throw new IllegalArgumentException("Expected Integer: " + field);
        }
        return number;
    }

    static CanonicalPayment project(Map<String, Object> raw) {
        int schemaVersion = requiredInteger(raw, "schema_version");
        if (schemaVersion != 1) {
            throw new IllegalArgumentException(
                "Unsupported schema_version: " + schemaVersion
            );
        }

        String eventId = requiredText(raw, "event_id");
        String accountId = requiredText(raw, "account_ref");

        Instant eventTime;
        try {
            eventTime = Instant.parse(
                requiredText(raw, "occurred_at")
            );
        } catch (DateTimeParseException ex) {
            throw new IllegalArgumentException(
                "Invalid occurred_at", ex
            );
        }

        long amountVnd = requiredLong(raw, "captured_amount_vnd");
        if (amountVnd < 0) {
            throw new IllegalArgumentException(
                "Negative captured_amount_vnd"
            );
        }

        String currency = requiredText(raw, "currency");
        if (!"VND".equals(currency)) {
            throw new IllegalArgumentException(
                "Unexpected currency: " + currency
            );
        }

        // Đây là phép projection / rename có validation:
        // không gán retry_attempt hoặc debug_token vào output.
        return new CanonicalPayment(
            eventId, accountId, eventTime,
            amountVnd, currency, schemaVersion
        );
    }

    static boolean isCaptured(Map<String, Object> raw) {
        return "PAYMENT_CAPTURED".equals(
            requiredText(raw, "event_type")
        );
    }

    public static void main(String[] args) {
        List<Map<String, Object>> input = List.of(
            Map.of(
                "event_id", "EVT-101",
                "event_type", "PAYMENT_CAPTURED",
                "account_ref", "A01",
                "occurred_at", "2026-11-29T10:00:05Z",
                "captured_amount_vnd", 150_000L,
                "currency", "VND",
                "schema_version", 1,
                "retry_attempt", 2,
                "debug_token", "internal-only"
            ),
            Map.of(
                "event_id", "EVT-102",
                "event_type", "PAYMENT_CAPTURED",
                "account_ref", "A01",
                "occurred_at", "2026-11-29T10:00:40Z",
                "captured_amount_vnd", 70_000L,
                "currency", "VND",
                "schema_version", 1,
                "retry_attempt", 0,
                "debug_token", "internal-only"
            )
        );

        // Demo trên danh sách nhỏ; ở production có thể đẩy
        // từng record ra sink thay cho collect toàn bộ vào List.
        List<CanonicalPayment> canonical = input.stream()
            .filter(ContractProjectionExample::isCaptured)
            .map(ContractProjectionExample::project)
            .toList();

        canonical.forEach(System.out::println);

        Map<String, Long> totals = canonical.stream()
            .collect(Collectors.toMap(
                CanonicalPayment::accountId,
                CanonicalPayment::amountVnd,
                (a, b) -> Math.addExact(a, b),
                TreeMap::new
            ));

        System.out.println("Total by account: " + totals);
    }
}
~~~

Kết quả minh họa:

~~~text
CanonicalPayment[eventId=EVT-101, accountId=A01, eventTime=2026-11-29T10:00:05Z, amountVnd=150000, currency=VND, schemaVersion=1]
CanonicalPayment[eventId=EVT-102, accountId=A01, eventTime=2026-11-29T10:00:40Z, amountVnd=70000, currency=VND, schemaVersion=1]
Total by account: {A01=220000}
~~~

**Giải thích:**

- `filter` giữ những sự kiện thuộc tập nghiệp vụ cần xử lý. Nếu gặp `event_type` thiếu/sai kiểu thì hàm `requiredText` báo lỗi; việc cho phép bỏ qua loại sự kiện khác được quy định riêng ở mức hợp đồng.
- `project` thực hiện cả validation, chọn và đổi tên. Kết quả là **typed record** có sáu thuộc tính; trường khác của nguồn không thể lọt vào bằng cách tự thêm key.
- `eventId` được giữ để tầng sau có thể loại trùng theo ID sự kiện; phép projection trong ví dụ **chưa thực hiện dedup**.
- `eventTime` là `Instant` sau parse; không biến `processingTime` thành `eventTime`.
- `Math.addExact` phát hiện tràn số `long` khi tổng hợp trong ví dụ nhỏ; hệ thống thực tế có thể dùng kiểu số chính xác hơn hoặc cơ chế xử lý overflow.
- `Collectors.toMap` tạo một map theo tài khoản để minh họa bước sau; nó giữ trạng thái trong heap. Khi có số khóa lớn, cần partition/spill hoặc state store thay vì cho rằng Stream API tự động dùng ít bộ nhớ.
- Các field có dạng `Long` và `Integer` trong `Map` được **adapter nguồn giả định** cung cấp đúng kiểu. Một JSON parser khác có thể trả `BigDecimal` hoặc `Integer` cho số JSON; adapter phải chuyển đổi **chính xác, có kiểm tra miền giá trị**, thay vì gọi `Number.longValue()` làm mất phần thập phân.
- Trong thực tế, lỗi validation thường đi vào vùng cách ly với mã lỗi, nguồn và thời gian; không nên in cả payload có `debug_token` vào log.

### 5.3. Khi dữ liệu lớn hơn bộ nhớ

`input.stream().map(...).toList()` trong ví dụ trên tạo **danh sách lưu toàn bộ output**, phù hợp để dạy và kiểm chứng một tập nhỏ. Nếu dữ liệu hàng triệu/hàng tỷ bản ghi, có thể áp dụng projection từng record và ghi ngay:

~~~java
// Mã giả mô tả ranh giới I/O, không phải một chương trình hoàn chỉnh:
while (source.hasNext()) {
    Map<String, Object> raw = source.next();
    if (ContractProjectionExample.isCaptured(raw)) {
        CanonicalPayment projected =
            ContractProjectionExample.project(raw);
        sink.write(projected);
    }
}
~~~

Một phương thức `sink.write` thực tế cần được thiết kế với **buffer có giới hạn, batch size, backpressure, retry và idempotency**. Việc xử lý mỗi record riêng lẻ tiết kiệm bộ nhớ cho phép projection, nhưng **join, group-by, sort hoặc distinct về sau** có thể giữ nhiều trạng thái. Không được suy ra pipeline hoàn chỉnh có bộ nhớ \(O(1)\) chỉ từ bước projection.

### 5.4. Không nhầm rename với chuyển đổi giá trị

Ví dụ khác về định dạng và đơn vị:

~~~text
Nguồn:  amount_cents = 12345
Sai:    chỉ rename amount_cents -> amountVnd
Đúng:   xác định currency, tỷ giá, thời điểm áp dụng,
        quy tắc làm tròn và nguồn tỷ giá trước khi quy đổi.
~~~

Đổi `timestamp_text` thành `eventTime` cũng chưa đủ nếu người tiêu dùng cần `Instant`: phải parse, kiểm tra offset, xử lý dữ liệu sai định dạng và định nghĩa trường hợp không có timezone.

Trong SQL, `AS` đổi tên cột; nó **không tự cast**. Trong Java, gán giá trị vào trường mới chỉ là rename nếu **không đổi kiểu/ngữ nghĩa**; parse `Instant` trong ví dụ là một bước normalize bổ sung có hợp đồng rõ ràng.

## 6. Xử lý trường thiếu, null, kiểu sai và va chạm

### 6.1. Tình huống dữ liệu đầu vào

| Tình huống | Ví dụ | Xử lý đề xuất theo hợp đồng minh họa |
| --- | --- | --- |
| Trường bắt buộc bị thiếu | Không có `event_id` | Quarantine/reject, không tự sinh ID thay thế |
| Trường bắt buộc là null | `"account_ref": null` | Reject hoặc chính sách riêng đã phê duyệt |
| Chuỗi rỗng | `"account_ref": ""` | Reject vì không xác định tài khoản |
| Trường optional bị thiếu | Không có `retry_attempt` | Không ảnh hưởng schema canonical |
| Sai kiểu số | `"captured_amount_vnd": "150000"` | Parser chuyển kiểu có kiểm soát nếu hợp đồng cho phép, hoặc reject |
| Số thập phân | `150000.7` trong trường VND integer | Reject, không tự cắt phần lẻ |
| Sai múi giờ | `"occurred_at": "2026-11-29 10:00:05"` không offset | Reject hoặc áp dụng timezone đã được quy định |
| Schema version chưa hỗ trợ | `schema_version = 3` | Đưa qua nhánh hỗ trợ version mới hoặc quarantine |
| Đổi tên gây trùng | Có cả `account_ref` và `accountId` cùng map vào một tên | Kiểm tra xung đột, không ghi đè im lặng |
| Trường nguồn mới không biết | `private_note` mới xuất hiện | Allowlist không xuất ra, ghi nhận contract drift nếu cần |
| Giá trị trái ngữ nghĩa | `currency=USD` nhưng trường tên `captured_amount_vnd` | Reject hoặc dùng nhánh chuyển đổi đã phê duyệt |
| Trường bắt buộc bị drop | Bỏ `event_id` trước dedup | Hợp đồng downstream không còn đáp ứng, test phải thất bại |

Chú ý **missing khác null**. Với `Map` thông thường, `get(key) == null` có thể là do thiếu key hoặc key ánh xạ sang null; nếu nghiệp vụ cần phân biệt, kiểm tra thêm `containsKey`. Với JSON, ba trạng thái **không có trường**, **có trường bằng null** và **có trường rỗng** cần được phân tích riêng.

### 6.2. Đổi tên tạo hai tên đích giống nhau

Giả sử schema nguồn mới chứa:

~~~json
{
  "account_ref": "A01",
  "account_id": "A99"
}
~~~

Nếu hệ thống có hai alias đều đổi thành `accountId`, việc đặt `put("accountId", ...)` hai lần sẽ giữ một giá trị tùy thứ tự xử lý. Kết quả có thể sai mà không báo lỗi.

Quy tắc chặt chẽ:

1. Xác định **schema version** trước khi chọn đường ánh xạ.
2. Kiểm tra các trường alias cũ/mới có cùng ý nghĩa hay không.
3. Nếu hai trường cùng tồn tại, **so sánh hoặc áp dụng thứ tự ưu tiên đã công bố**; khi giá trị mâu thuẫn thì cách ly.
4. Đảm bảo mỗi tên đích có **một nguồn quyết định hoặc một biểu thức chuyển đổi rõ ràng**.
5. Dùng contract test với cả đầu vào “cũ”, “mới”, “cả hai” và “không có trường nào”.

Nếu producer hỗ trợ giai đoạn chuyển đổi có cả tên cũ và tên mới, có thể chấp nhận khi **hai giá trị bằng nhau**, sau đó dừng hỗ trợ tên cũ theo kế hoạch đã thống nhất.

## 7. Schema evolution: đừng dựa vào tên trường cố định mãi mãi

Giả sử ở version 1 nguồn dùng `account_ref`, nhưng version 2 đổi thành `account_id`. Hợp đồng canonical vẫn muốn `accountId`.

| Version nguồn | Tên nguồn | Tên canonical | Quy tắc |
| --- | --- | --- | --- |
| 1 | `account_ref` | `accountId` | Đọc và validate theo v1 |
| 2 | `account_id` | `accountId` | Đọc và validate theo v2 |
| Không xác định | ? | — | Cách ly, không đoán |

Một cách tổ chức code dễ bảo trì:

~~~java
// Mã giả: các hàm readV1/readV2 phải triển khai mapping riêng.
int version = requireSchemaVersion(raw);
CanonicalPayment payment = switch (version) {
    case 1 -> readV1(raw);
    case 2 -> readV2(raw);
    default -> throw new UnsupportedSchemaVersion(version);
};
~~~

Đoạn này minh họa **cấu trúc rẽ nhánh theo version**; các hàm và exception trong mã giả chưa được định nghĩa.

Trong API thực, nên có **schema registry hoặc contract version** để phân biệt thay đổi tương thích và phá vỡ tương thích. Thêm trường optional thường có thể được consumer cũ bỏ qua; xóa trường required hoặc đổi đơn vị/trạng thái có thể buộc đổi contract và backfill.

### 7.1. Bốn nhóm thay đổi cần đánh giá

- **Bổ sung trường:** allowlist giữ output ổn định; nhưng vẫn phải xem trường mới có thay đổi ngữ nghĩa của trường cũ hay không.
- **Đổi tên trường:** cần migration alias, mapping version và kiểm tra collision.
- **Đổi kiểu:** `int` sang `long` có thể an toàn trong miền phù hợp; `long` sang `double` có nguy cơ mất độ chính xác đối với tiền.
- **Đổi nghĩa dù giữ nguyên tên:** `amountVnd` trước là số tiền đã thu, sau là số tiền sau hoàn; đây là **thay đổi hợp đồng nghiệp vụ**, không thể chỉ xử lý bằng schema validation.

### 7.2. Loại trường khỏi hợp đồng phải có kế hoạch

Trước khi drop một trường từ canonical output đang được nhiều consumer sử dụng, phải kiểm tra **dependency graph**: join, dedup, security, audit, dashboard, backfill, học máy và các bản lưu downstream. Nếu cần ngừng cung cấp một trường, thông thường nên:

1. Công bố trường sẽ ngừng và version/mốc chuyển đổi.
2. Cập nhật các consumer để dùng trường thay thế hoặc thiết kế lại.
3. Kiểm thử chuyển đổi đồng thời/compatibility theo chính sách.
4. Chỉ sau khi không còn phụ thuộc mới bỏ khỏi schema đầu ra.

Đây là lý do **drop ở một bước trung gian** và **xóa khỏi hợp đồng công khai** là hai quyết định khác nhau.

## 8. Dữ liệu lồng nhau và danh sách: projection phải tôn trọng grain

### 8.1. Chọn trường trong object lồng nhau

Ví dụ:

~~~json
{
  "orderId": "O100",
  "customer": {
    "id": "C1",
    "name": "An",
    "phone": "0000000000"
  },
  "items": [
    {"lineNo": 1, "sku": "P1", "qty": 2},
    {"lineNo": 2, "sku": "P2", "qty": 1}
  ]
}
~~~

Nếu hợp đồng output chỉ cần `orderId` và `customer.id`, có thể tạo:

~~~json
{
  "orderId": "O100",
  "customerId": "C1"
}
~~~

Đây là **projection trên đường dẫn trường lồng nhau** và rename `customer.id → customerId`; `name` và `phone` không được mang sang output. Cần quyết định khi `customer`, `customer.id` bị null/thiếu, hoặc khi có cả `customerId` top-level và `customer.id` khác nhau.

### 8.2. Chọn trường trong mảng có thể làm tăng số bản ghi

Nếu cần phân tích `sku` của từng item:

~~~text
Input:  1 đơn, items=[P1, P2]
Output: 2 dòng item
    {orderId: O100, lineNo: 1, sku: P1}
    {orderId: O100, lineNo: 2, sku: P2}
~~~

Đây là **explode/flatMap**, không chỉ projection. Phải giữ khóa cha `orderId` và khóa dòng `lineNo` để biết grain đầu ra. Nếu đếm hàng sau explode như đếm đơn, hoặc join với mảng khác khiến dữ liệu nhân theo tích Descartes, báo cáo có thể sai.

**Bài học về loại bỏ trường:** có thể bỏ `customer.phone` khỏi payload phân tích để giảm dữ liệu nhạy cảm, nhưng nếu bỏ `lineNo` khi SKU có thể lặp lại trong cùng đơn, sẽ mất danh tính dòng để xử lý cập nhật/xóa chính xác.

## 9. Tác động tới batch, streaming và pipeline phân tán

Bản thân projection/rename/drop là các phép biến đổi **không cần trạng thái lâu dài** khi xử lý từng bản ghi độc lập. Tuy nhiên, kết quả của chúng quyết định tính đúng đắn của các phép xử lý **có trạng thái** ở downstream.

### 9.1. Batch

Batch có thể đọc snapshot/tệp theo phạm vi xác định, áp dụng mapping theo contract version, sau đó join, group-by và ghi kết quả. Bản ghi có thể được đọc lại trong backfill, nên phép projection phải:

- **Xác định và có thể tái hiện:** cùng input và contract version cho cùng canonical record.
- **Không mất khóa phục vụ đối soát:** giữ ID nguồn, phiên bản hoặc manifest/run ID phù hợp.
- **Xử lý lỗi nhất quán:** lỗi schema không làm record biến thành giá trị mặc định khác giữa các lần chạy.
- **Áp dụng version phù hợp theo thời điểm dữ liệu:** backfill lịch sử có thể cần mapping v1 dù hiện tại producer đã ở v2.

### 9.2. Micro-batch và streaming

Streaming nhận dữ liệu liên tục, có thể gửi lặp, đến muộn hoặc không theo thứ tự. Projection phải giữ đủ thông tin để các tầng sau làm việc:

| Thuộc tính giữ lại | Vì sao có ích trong streaming |
| --- | --- |
| `eventId` | Phát hiện delivery lặp, hỗ trợ idempotency |
| `accountId` | Partition/group theo tài khoản |
| `eventTime` | Gán sự kiện vào cửa sổ event time |
| `amountVnd` và `currency` | Tổng hợp đúng đơn vị |
| `schemaVersion` hoặc contract metadata | Chọn mapping và điều tra khi producer đổi schema |
| Business revision (nếu có) | Phân biệt gửi lại với bản cập nhật hợp pháp |

Nếu drop `eventTime` và chỉ giữ giờ xử lý, cửa sổ doanh thu theo **thời điểm giao dịch** có thể bị lệch khi sự kiện đến muộn. Watermark và late-event policy không sửa được lỗi mất trường thời gian gốc.

Nếu drop `eventId` trước dedup, một sự kiện được phát lại sau lỗi sink/checkpoint có thể bị cộng hai lần. Tuy vậy **giữ `eventId` chưa tự bảo đảm exactly-once**: vẫn cần cơ chế loại trùng, checkpoint/state và ghi đích phù hợp.

Projection thường đặt sớm để giảm payload truyền qua mạng; nhưng nếu filter cần `event_type` hoặc join cần `orderId`, phải thực hiện các bước đó trước khi bỏ trường hoặc giữ trường qua ranh giới cần thiết.

### 9.3. Phân tán và tối ưu I/O

Trong kho dữ liệu cột (columnar storage), **projection pushdown** cho phép reader chỉ đọc các cột cần thiết. Với predicate/filter pushdown, engine còn có thể bỏ qua phần dữ liệu không thỏa điều kiện mà không đọc tất cả record.

Điều đó có thể giảm I/O và bộ nhớ **khi định dạng tệp, connector và execution engine thực sự hỗ trợ**. Chẳng hạn, nếu nguồn chỉ là file JSON theo dòng, parser vẫn có thể phải đọc toàn bộ dòng để xác định cấu trúc và trường; không được khẳng định mọi kiểu projection đều tiết kiệm băng thông giống nhau.

Trong hệ thống phân tán, **đổi tên/drop sớm** có thể giảm kích thước bản ghi khi shuffle, nhưng vẫn cần đánh giá:

- Có giữ **khóa partition, join và event time** không?
- Có làm đổi ngữ nghĩa của phép hash/partition hay gây skew không?
- Các worker đang dùng cùng contract version và schema mapping không?
- Dữ liệu đã bị rút bớt có đủ cho retry, replay, audit và correction không?
- Một sink có hỗ trợ upsert/transaction/version hay chỉ append?

Nếu downstream phải tổng hợp theo tài khoản và phút, trạng thái vẫn tăng theo **số khóa/cửa sổ còn mở**; projection giảm số byte mỗi bản ghi nhưng không thay bản chất độ phức tạp của `groupingBy` hoặc window state.

### 9.4. Quan sát và xử lý lỗi

Một pipeline có thể có các chỉ số sau:

| Metric | Ý nghĩa |
| --- | --- |
| `inputRecords` | Số record nhận từ nguồn |
| `filteredEventType` | Số record ngoài loại sự kiện được yêu cầu |
| `invalidSchema` | Số record sai version hoặc schema |
| `missingRequiredField` | Số record không có field bắt buộc |
| `invalidTypeOrUnit` | Số record không cast/validate được |
| `projectionSucceeded` | Số canonical record tạo thành công |
| `contractDrift` | Số lần phát hiện trường/kiểu bất ngờ |
| `duplicateEventId` | Số lần downstream phát hiện event được gửi lại |
| `publishedRecords` | Số record đã được sink xác nhận ghi |
| `outputLag` | Độ trễ dữ liệu tới đầu ra |

Không in payload chứa thông tin nhạy cảm vào log để giải thích lỗi. Có thể lưu **mã lỗi, field name, source offset, schema version, trace ID** và một bản lỗi cách ly có bảo vệ quyền truy cập theo chính sách.

## 10. Kiểm thử hợp đồng và bất biến

### 10.1. Ma trận kiểm thử

| Ca kiểm thử | Input | Kỳ vọng |
| --- | --- | --- |
| Happy path | Sự kiện `PAYMENT_CAPTURED` đúng v1 | Canonical record đủ sáu trường, đúng kiểu và giá trị |
| Field không nằm trong allowlist | Có thêm `debug_token` | Trường không xuất hiện ở output |
| Field producer tự bổ sung | Có thêm `private_note` | Output schema không tự đổi |
| Thiếu ID | Không có `event_id` | Báo lỗi theo contract; không tự tạo ID |
| Thiếu thời gian | Không có `occurred_at` | Báo lỗi; không dùng processing time thay thế |
| Thời gian sai | `occurred_at="29/11/2026"` | Báo lỗi hoặc parser version chuyên biệt |
| Sai kiểu tiền | `captured_amount_vnd="150000"` | Chuyển có kiểm tra nếu được phép, hoặc reject |
| Sai đơn vị | `currency="USD"` | Không gán mù thành `amountVnd` |
| Trường mới và cũ cùng tồn tại | `account_ref=A01` và `account_id=A99` | Conflict theo quy tắc version |
| Version chưa hỗ trợ | `schema_version=3` | Không đoán field mapping |
| Bản gửi lặp | Hai record có cùng `event_id` | Projection cho cùng record; dedup downstream xử lý |
| Input đến muộn | `eventTime=10:00`, nhận 10:02 | Vẫn giữ `eventTime=10:00` |
| Bản ghi khác loại sự kiện | `event_type=PAYMENT_FAILED` | Lọc theo hợp đồng và thống kê |
| Producer bỏ trường debug | Không có `retry_attempt` | Không ảnh hưởng canonical schema |
| Đầu vào rất lớn | Hàng triệu record | Dùng sink/streaming; không bắt buộc `toList()` toàn bộ |

### 10.2. Các bất biến phải giữ

**Bất biến 1 — Schema đầu ra ổn định.** Với contract v1, mỗi bản ghi đầu ra có **đúng sáu thuộc tính** nêu trong bảng ánh xạ; không phát tán thêm trường khi upstream thêm cột.

**Bất biến 2 — Bảo toàn định danh và giá trị.** Với record hợp lệ, phép rename/projection không làm thay đổi `eventId`, `accountId` và `amountVnd` về mặt nghiệp vụ. Parse `Instant` bảo toàn thời điểm tuyệt đối tương ứng với chuỗi gốc có offset.

**Bất biến 3 — Không đổi số bản ghi do projection.** Nếu có \(N\) bản ghi hợp lệ sau bước lọc và không có bước explode/dedup trong projection, số record canonical là \(N\). Nếu khác, phải giải thích bằng bước nghiệp vụ khác hoặc lỗi xử lý.

**Bất biến 4 — Không thất lạc thuộc tính mà downstream yêu cầu.** Những bước join/dedup/window cần khóa, version và thời gian phải nhận đủ trường tới khi hoàn thành trách nhiệm của mình.

**Bất biến 5 — Không rò rỉ trường bị cấm.** Dữ liệu đầu ra, log và sink không chứa `debug_token` hoặc trường ngoài danh sách quyền được duyệt. Việc kiểm tra này phải bao gồm **payload lỗi/trace**, không chỉ happy path.

**Bất biến 6 — Replay có cùng kết quả.** Cùng bản ghi, cùng contract version và cùng quy tắc chuyển đổi cho cùng canonical record. Việc downstream ghi đúng một lần còn cần thêm cơ chế idempotency/checkpoint.

### 10.3. Đối soát bằng tập dữ liệu mẫu

Đối với hai record hợp lệ `EVT-101` và `EVT-102`:

~~~text
Sau chọn/đổi tên/drop:
  Số event đầu vào hợp lệ: 2
  Số canonical event:       2
  Danh sách eventId:        [EVT-101, EVT-102]
  Tổng theo A01:           150000 + 70000 = 220000 VND
  Cả hai eventTime thuộc:  [10:00:00, 10:01:00) UTC
  debug_token có ở output? Không
~~~

Các điều kiện cuối cùng trước khi nghiệm thu nên bao gồm: đối chiếu trường theo hợp đồng, số record trước/sau lọc, khóa/currency/thời gian, thống kê record lỗi và kiểm tra không có trường cấm. Với dữ liệu tài chính, kết quả tổng hợp còn phải được đối soát với nguồn có thẩm quyền trên cùng phạm vi/snapshot.

## 11. Bài tập vận dụng

**Bài 1 — Projection hay filter?** Một bản ghi có 12 field. Yêu cầu chỉ giữ 6 field. Một yêu cầu khác chỉ lấy những sự kiện `PAYMENT_CAPTURED`. Hai yêu cầu tương ứng với phép gì?

**Đáp án:** Chọn 6 thuộc tính là **projection/select**; chỉ lấy một loại sự kiện là **filter bản ghi**. Có thể áp dụng cả hai, nhưng chúng tác động lên hai chiều khác nhau của dữ liệu.

**Bài 2 — Rename có đủ không?** Nguồn có `amount_cents=12345` và `currency=USD`. Hợp đồng cần `amountVnd`. Có thể dùng alias `amount_cents AS amountVnd` không?

**Đáp án:** Không. Cần quy đổi đơn vị theo tỷ giá, thời điểm quy đổi và quy tắc làm tròn đã được phê duyệt; chỉ đổi tên sẽ làm sai ngữ nghĩa.

**Bài 3 — Drop làm mất khả năng chống trùng.** Consumer dùng `eventId` để dedup nhưng tầng biến đổi bỏ trường này vì dashboard không hiển thị ID. Điều gì có thể xảy ra?

**Đáp án:** Consumer không còn khóa nhận diện sự kiện được gửi lại. Khi replay, giao dịch có thể bị cộng lặp. Nên giữ ID ở schema trung gian hoặc truyền ID bằng metadata tới khi dedup xong.

**Bài 4 — Đổi version.** Producer chuyển `account_ref` sang `account_id` ở v2. Nếu một sự kiện có cả hai trường nhưng giá trị khác nhau, nên chọn trường nào?

**Đáp án:** Phải dựa trên version và chính sách xung đột đã được định nghĩa; có thể cần quarantine. Không nên chọn theo thứ tự duyệt map hoặc tên nào đọc được đầu tiên.

**Bài 5 — Nested data.** Một order chứa ba item. Ta chọn `orderId` và `items[].sku` rồi explode. Số dòng đầu ra là bao nhiêu? Có phải đây chỉ là projection?

**Đáp án:** Thường là ba dòng item. Ngoài chọn trường, còn có phép **explode** làm đổi grain và tăng số record. Cần giữ khóa item nếu muốn xử lý cập nhật/loại trùng.

**Bài 6 — Bộ nhớ.** Bước đọc dùng `Files.lines`, nhưng projection kết thúc bằng `toList()` trên 100 triệu record. Có chắc dùng ít heap không?

**Đáp án:** Không. `toList()` tích lũy mọi record. Có thể xử lý từng record và ghi xuống sink có buffer giới hạn; các phép group/join/sort khác vẫn cần trạng thái phù hợp.

**Bài 7 — Chính sách dữ liệu.** Producer thêm một trường nhạy cảm mới `private_note` nhưng consumer dùng `SELECT *`. Vấn đề gì có thể xảy ra và cách khắc phục?

**Đáp án:** Trường mới có thể bị truyền tới hệ thống không có quyền nhận và làm thay đổi schema đầu ra. Dùng **allowlist**, quản lý contract version, kiểm tra schema drift và bảo vệ cả log/error payload.

---

**Ghi nhớ:** Chọn, đổi tên và loại bỏ thuộc tính là thao tác nền tảng của DATA_PROCESSING, nhưng tính đúng đắn đến từ **hợp đồng dữ liệu**. Mỗi field cần có **nghĩa, kiểu, đơn vị, nguồn có thẩm quyền, vòng đời và người tiêu dùng** rõ ràng. Projection an toàn giúp đầu ra ổn định và giảm dữ liệu không cần thiết; rename phải giữ đúng nghĩa; drop chỉ được thực hiện khi không làm mất khả năng **join, dedup, xử lý thời gian, khôi phục và đối soát**.
