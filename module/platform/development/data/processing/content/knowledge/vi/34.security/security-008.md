# Che thông tin nhạy cảm trong log và báo cáo lỗi

## 1. Vì sao log của pipeline dữ liệu có thể trở thành nguồn rò rỉ?

Trong chương **Bảo mật** của module **DATA_PROCESSING**, một pipeline thường đọc dữ liệu từ file, API, cơ sở dữ liệu hoặc message broker; sau đó chuẩn hóa, lọc, biến đổi, gom nhóm, join, tổng hợp rồi công bố kết quả. Java Collections, Stream API và các công đoạn bất đồng bộ giúp xử lý khối lượng lớn, nhưng cũng làm tăng số điểm có thể phát sinh lỗi và ghi log.

Để tìm một bản ghi lỗi, lập trình viên dễ chọn giải pháp nhanh:

```java
// Ví dụ chống mẫu: KHÔNG sử dụng trong môi trường thật.
logger.error("Cannot process input: {}", rawEvent, exception);
```

Nếu `rawEvent` chứa email, số điện thoại, thông tin tài khoản, access token hoặc dữ liệu kinh doanh bí mật, log có thể ghi lại toàn bộ những trường đó. Nếu `exception` chứa câu truy vấn, tham số JDBC, URL có query string, dữ liệu đầu vào bị lỗi hoặc phản hồi HTTP, stack trace và message cũng có thể làm rò rỉ dữ liệu.

Log còn thường được sao chép tới collector, hệ thống tìm kiếm, dashboard, cảnh báo, email, ticket hỗ trợ và kho lưu trữ dài hạn. **Quyền xem log không mặc nhiên bằng quyền xem dữ liệu nguồn.** Bởi vậy, “chỉ log khi có lỗi” không làm hành động đó an toàn.

**Mục tiêu bài học:** biết phân loại dữ liệu nhạy cảm, thiết kế sự kiện chẩn đoán an toàn theo danh sách trường được phép, tránh rò rỉ qua exception và telemetry, tổ chức quarantine/lineage tách khỏi log, và kiểm thử kỹ thuật che giấu thông tin trong batch, streaming hoặc xử lý phân tán.

## 2. Nhận diện dữ liệu nào không được đưa nguyên văn vào log

Tùy nguồn và chính sách của tổ chức, những nhóm sau có thể cần hạn chế nghiêm ngặt:

| Nhóm | Ví dụ trong DATA_PROCESSING | Rủi ro khi ghi nguyên văn |
| --- | --- | --- |
| **Thông tin định danh cá nhân (PII)** | Email, số điện thoại, địa chỉ, giấy tờ định danh, định danh khách hàng liên kết được với cá nhân | Truy tìm danh tính, lộ thông tin riêng tư |
| **Thông tin tài chính hoặc hồ sơ nhạy cảm** | Số tài khoản, số thẻ thanh toán, số dư, nội dung giao dịch | Lộ dữ liệu tài chính hoặc tạo điều kiện gian lận |
| **Bí mật xác thực** | Password, OTP, session cookie, bearer token, API key, private key | Chiếm quyền truy cập nếu giá trị còn hiệu lực |
| **Thông tin kinh doanh mật** | Giá hợp đồng, dữ liệu nội bộ, công thức tính, doanh số chưa công bố | Rò rỉ tài sản thông tin |
| **Dữ liệu nhiều tenant** | Payload thuộc tenant A, khóa nội bộ hoặc kết quả join tenant khác | Vi phạm cô lập và phân quyền |
| **Metadata tưởng như vô hại** | Full URL, query string, đường dẫn chứa tên người dùng, record ID mang PII | Có thể tái định danh hoặc tiết lộ ngữ cảnh nhạy cảm |

Không phải mọi `customerId`, `tenantId` hay `recordId` đều an toàn để log. Một khóa như `email:alice@example.test` vẫn là dữ liệu cá nhân, dù được gọi là “ID”. Ngay cả định danh nội bộ không mang PII trực tiếp cũng có thể cho phép liên kết với dữ liệu nhạy cảm; phải áp dụng quy định về phạm vi truy cập và thời gian lưu.

**Nguyên tắc an toàn:** mặc định **không ghi payload thô, thông tin xác thực và dữ liệu cá nhân**. Chỉ ghi trường có mục đích vận hành rõ ràng, đã được đánh giá và được phép ở kênh log cụ thể.

## 3. Bề mặt rò rỉ trong một pipeline

```mermaid
flowchart TD
    A["Nguồn: file / API / DB / broker"] --> B["Read / parse"]
    B --> C["Normalize / validate / filter"]
    C --> D["Join / aggregate / window"]
    D --> E["Sink / publish"]
    B -. "Exception / input dump" .-> L["Log / trace / metric / alert"]
    C -. "Record.toString / bad-record detail" .-> L
    D -. "Join key / reference value" .-> L
    E -. "HTTP response / SQL parameters" .-> L
    L --> F["Collector / dashboard / alert / ticket / export"]
    C --> Q["Quarantine: lưu giữ có kiểm soát"]
    Q -. "Chỉ tham chiếu an toàn" .-> L
```

Một số điểm cần xem xét theo từng công đoạn:

- **Đọc và parse:** thông báo parse lỗi có thể đính kèm nguyên dòng CSV hoặc JSON đầu vào; tên file, đường dẫn hay URL có thể chứa thông tin nhạy cảm.
- **Chuẩn hóa và lọc:** `record.toString()` của Java `record` tự hiển thị các component, kể cả `token` hoặc `email`; `Stream.peek(System.out::println)` có thể vô tình in toàn bộ phần tử.
- **Join:** một câu log “join không tìm thấy khách hàng X” có thể tiết lộ mã khách hàng, email hoặc sự tồn tại của dữ liệu thuộc tenant khác.
- **Gom nhóm và tổng hợp:** khóa nhóm chứa PII (email, số tài khoản) không nên được đưa vào metric label; nó còn tạo cardinality rất lớn.
- **I/O và retry:** URL có query parameter, HTTP headers, SQL statement, JDBC bind values và error body có thể bị chép vào log bởi cả thư viện hoặc instrumentation.
- **Batch/streaming:** dump “các bản ghi lỗi đầu tiên” hoặc gửi dead-letter toàn bộ payload tới một kênh log không phải cách thay thế an toàn cho quarantine.
- **Xử lý phân tán:** cùng một thông tin có thể bị log ở producer, consumer, task retry và worker failover; quy tắc che dữ liệu phải nhất quán tại mọi điểm.

## 4. Ba chiến lược chính: không ghi, che, và dùng tham chiếu

### 4.1. Ưu tiên không ghi (*data minimization / allowlist*)

Cách tốt nhất để bảo vệ token là **không đưa token vào thông điệp log ngay từ đầu**.

Thay vì tuần tự hóa `RawEvent`, hãy tạo một kiểu dữ liệu riêng chỉ chứa trường vận hành được phép:

```text
event_type    = data_validation
run_ref       = run-042
record_ref    = rec-0078
stage         = VALIDATE
outcome       = QUARANTINED
reason_code   = INVALID_AMOUNT
ruleset       = rules-v3
elapsed_ms    = 12
```

Các giá trị `run_ref`/`record_ref` trong ví dụ phải là tham chiếu mờ (*opaque*), phát hành và kiểm soát bởi hệ thống, không phải email, tên người hoặc ID tùy ý đến từ client.

Cho phép trường dữ liệu đi qua một **hợp đồng sự kiện chẩn đoán** (diagnostic schema) giúp loại bỏ việc từng lập trình viên tự chọn những gì để in. Danh sách cho phép nên bao gồm trường, kiểu giá trị, giới hạn chiều dài, nhãn phân loại dữ liệu, độ nhạy, mục đích và retention.

### 4.2. Che/masking khi thật sự cần một phần dữ liệu

Masking có thể thay một phần giá trị bằng ký tự khác, ví dụ hiển thị `****1234` thay số tài khoản. Tuy nhiên:

- Chỉ hiển thị bốn chữ số cuối cũng **có thể** là dữ liệu có thể liên kết tới cá nhân, không tự động trở thành dữ liệu vô danh.
- Cần xác nhận người xem có quyền, mục đích có hợp lệ và quy tắc hiển thị đáp ứng chính sách; nhiều hệ thống không cho hiển thị dù chỉ một phần.
- Không dùng `substring` tùy tiện trên dữ liệu bất thường; xác thực định dạng và độ dài trước khi áp dụng masking.
- Không coi masking là giải pháp cho password/token: **không log bất kỳ phần nào** của secret xác thực nếu không có lý do, quy trình và cơ chế bảo vệ rất đặc biệt.

Với field có thể nhận nhiều kiểu nhạy cảm, masking “giữ vài ký tự đầu/cuối” có thể bộc lộ quá nhiều. Hãy ưu tiên `[REDACTED]` hoặc bỏ hẳn trường.

### 4.3. Tokenization và tham chiếu truy vết

Để điều tra bản ghi lỗi, người vận hành có thể cần một khóa tìm kiếm ổn định thay vì payload:

```text
record_ref = opaque-event-8f3...
quarantine_ref = qref-2026-00018
trace_ref = 84f1...
```

Khu vực **quarantine** lưu bản ghi lỗi theo phân quyền và retention chặt chẽ; log chung chỉ lưu tham chiếu không tiết lộ nội dung. Quyền truy cập quarantine phải được kiểm tra riêng và có audit. Nếu dùng ánh xạ token–dữ liệu nguồn, kho ánh xạ là tài sản nhạy cảm cần bảo vệ.

Một mã giả danh tạo bằng `HMAC-SHA-256(key, canonicalId)` có thể giúp đối chiếu cùng một định danh mà không ghi trực tiếp nó. Tuy nhiên, đầu ra HMAC **vẫn là dữ liệu có khả năng liên kết**, phụ thuộc việc bảo vệ khóa và phạm vi sử dụng. Phải thiết kế version/key rotation, giới hạn quyền truy vấn và tránh dùng cùng một khóa cho mọi tenant/mục đích. **Không dùng `SHA-256(email)` không khóa như một biện pháp ẩn danh chắc chắn**: email thuộc không gian giá trị dễ đoán, có thể bị dò bằng từ điển.

## 5. Thiết kế báo cáo lỗi có cấu trúc và hữu ích

Bảo mật không có nghĩa mọi lỗi đều trở thành “unknown error”. Có thể chẩn đoán bằng **mã lỗi có tập giá trị hữu hạn**, trạng thái và metadata ít nhạy cảm.

| Trường | Cách ghi an toàn | Không nên ghi |
| --- | --- | --- |
| `error_category` | `VALIDATION`, `REFERENCE`, `IO`, `INTERNAL` | Toàn bộ `exception.message` không kiểm soát |
| `reason_code` | `INVALID_AMOUNT`, `MISSING_KEY`, `JOIN_NOT_FOUND` | Giá trị gốc của key hoặc amount có chứa dữ liệu lỗi |
| `stage` | `READ`, `NORMALIZE`, `JOIN`, `PUBLISH` | Cả đối tượng công đoạn có chứa input |
| `run_ref` / `record_ref` | ID mờ do hệ thống phát hành | Email, số tài khoản hoặc query string |
| `ruleset_version` | Mã version hợp lệ, kiểm soát chiều dài | Path cấu hình chứa bí mật |
| `elapsed_ms` | Số thời gian đo được | Dữ liệu cá nhân làm label |
| `retry_count` | Số lần thử | Cookie, token hoặc full HTTP request |
| `quarantine_ref` | Tham chiếu an toàn theo quyền | Payload thô hay bản ghi đầy đủ |

Định nghĩa phân biệt:

- **Lỗi nghiệp vụ/validation:** bản ghi không đạt hợp đồng; dùng reason code có thể dự đoán, ghi trạng thái `DISCARDED` hoặc `QUARANTINED` chỉ sau khi hành động cuối đã được xác nhận.
- **Lỗi kỹ thuật tạm thời:** timeout, kết nối DB, broker hoặc sink; không được gắn nhãn “dữ liệu không hợp lệ” chỉ vì không thể công bố. Dùng `RETRY_PENDING` hoặc trạng thái bất định khi chưa rõ commit.
- **Lỗi nội bộ chưa phân loại:** mã `INTERNAL_ERROR` và tham chiếu sự cố; chỉ người có quyền trong kênh điều tra được phép xem bằng chứng bổ sung đã được xử lý phù hợp.

Ví dụ báo cáo sự cố tổng hợp:

```json
{
  "run_ref": "run-042",
  "pipeline": "sales-normalization",
  "window": "2026-11-29T00:00:00Z/2026-11-29T00:05:00Z",
  "read_count": 10000,
  "discarded_count": 120,
  "quarantined_count": 18,
  "publish_pending_count": 4,
  "published_input_count": 9858,
  "top_reason_codes": {
    "INVALID_AMOUNT": 12,
    "MISSING_KEY": 6
  },
  "incident_ref": "incident-927"
}
```

Đây là **ví dụ định dạng** cho pipeline một–một có số đếm theo đơn vị đầu vào duy nhất: `10.000 = 120 + 18 + 4 + 9.858`. Với pipeline có `groupingBy`, window hoặc join một–nhiều, phải tách `input_accepted_count` khỏi `output_published_count` vì số đầu ra không nhất thiết bằng số đầu vào. Không có email, payload thô hoặc thông tin xác thực trong báo cáo.

## 6. Ví dụ Java 17 tự chứa: log theo allowlist thay vì dump dữ liệu

Chương trình dưới đây mô phỏng việc đọc hai sự kiện, kiểm tra `customerEmail` có mặt và chuẩn hóa `amountText` thành số thập phân hai chữ số. `RawRecord` chứa email, access token và giá trị gốc; **không đối tượng `RawRecord` nào được log**. Kết quả kiểm tra được chuyển thành `Diagnostic` chỉ chứa các trường cho phép.

Đây là ví dụ tập trung vào logging; nó không triển khai DB, kiểm tra quyền hay lưu quarantine bền vững. Trạng thái `VALIDATED` chỉ nói đã vượt qua validation, **không có nghĩa dữ liệu đã công bố**.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public class SafePipelineLogDemo {
    // Mã tham chiếu phải do hệ thống nội bộ phát hành và
    // không chứa PII; regex chỉ bảo vệ cú pháp log.
    private static final Pattern SAFE_REF =
        Pattern.compile("[A-Za-z0-9_-]{1,64}");

    enum Stage { VALIDATE }
    enum Outcome { VALIDATED, QUARANTINE_REQUIRED }
    enum Reason { NONE, MISSING_CUSTOMER, INVALID_AMOUNT }

    record RawRecord(
        String recordRef,
        String customerEmail,
        String accessToken,
        String amountText
    ) {}

    record Diagnostic(
        String runRef,
        String recordRef,
        Stage stage,
        Outcome outcome,
        Reason reason
    ) {}

    static String safeRef(String ref) {
        // Việc hợp lệ về cú pháp KHÔNG chứng minh không phải PII.
        if (ref == null || !SAFE_REF.matcher(ref).matches()) {
            return "invalid-ref";
        }
        return ref;
    }

    static Diagnostic result(
            String runRef, RawRecord raw,
            Outcome outcome, Reason reason) {
        return new Diagnostic(
            safeRef(runRef),
            safeRef(raw.recordRef()),
            Stage.VALIDATE,
            outcome,
            reason
        );
    }

    static Diagnostic validate(String runRef, RawRecord raw) {
        if (raw.customerEmail() == null
                || raw.customerEmail().isBlank()) {
            return result(
                runRef, raw,
                Outcome.QUARANTINE_REQUIRED,
                Reason.MISSING_CUSTOMER
            );
        }

        if (raw.amountText() == null) {
            return result(
                runRef, raw,
                Outcome.QUARANTINE_REQUIRED,
                Reason.INVALID_AMOUNT
            );
        }

        try {
            BigDecimal amount = new BigDecimal(
                raw.amountText().strip()
            ).setScale(2, RoundingMode.UNNECESSARY);

            if (amount.signum() <= 0) {
                return result(
                    runRef, raw,
                    Outcome.QUARANTINE_REQUIRED,
                    Reason.INVALID_AMOUNT
                );
            }

            return result(
                runRef, raw,
                Outcome.VALIDATED,
                Reason.NONE
            );
        } catch (NumberFormatException | ArithmeticException ex) {
            // Không ghi ex.getMessage(), không log raw.amountText().
            return result(
                runRef, raw,
                Outcome.QUARANTINE_REQUIRED,
                Reason.INVALID_AMOUNT
            );
        }
    }

    static String toSafeLogLine(Diagnostic d) {
        // Chỉ các ID đã kiểm tra cú pháp và giá trị enum.
        return "event=record_validation"
            + " run_ref=" + d.runRef()
            + " record_ref=" + d.recordRef()
            + " stage=" + d.stage()
            + " outcome=" + d.outcome()
            + " reason=" + d.reason();
    }

    public static void main(String[] args) {
        List<RawRecord> input = List.of(
            new RawRecord(
                "rec-001", "alice@example.test",
                "test-secret-token-A", "125.50"
            ),
            new RawRecord(
                "rec-002", "bob@example.test",
                "test-secret-token-B",
                "not-a-number with customer data"
            ),
            new RawRecord(
                "rec-003", "", "test-secret-token-C", "5.00"
            )
        );

        List<String> emitted = new ArrayList<>();
        for (RawRecord raw : input) {
            Diagnostic diagnostic = validate("run-042", raw);
            emitted.add(toSafeLogLine(diagnostic));
        }

        String logs = String.join("\n", emitted);

        // Phép kiểm tra hồi quy: biết trước những giá trị phải cấm.
        for (RawRecord raw : input) {
            if (raw.customerEmail() != null
                    && !raw.customerEmail().isEmpty()
                    && logs.contains(raw.customerEmail())) {
                throw new AssertionError("Email leaked to log");
            }
            if (logs.contains(raw.accessToken())) {
                throw new AssertionError("Secret leaked to log");
            }
            if (logs.contains(raw.amountText())) {
                throw new AssertionError("Raw amount leaked to log");
            }
        }

        emitted.forEach(System.out::println);
        System.out.println("PASS: no fixture secrets emitted");
    }
}
```

Đầu ra điển hình:

```text
event=record_validation run_ref=run-042 record_ref=rec-001 stage=VALIDATE outcome=VALIDATED reason=NONE
event=record_validation run_ref=run-042 record_ref=rec-002 stage=VALIDATE outcome=QUARANTINE_REQUIRED reason=INVALID_AMOUNT
event=record_validation run_ref=run-042 record_ref=rec-003 stage=VALIDATE outcome=QUARANTINE_REQUIRED reason=MISSING_CUSTOMER
PASS: no fixture secrets emitted
```

Những điểm cần hiểu đúng:

1. Dữ liệu nhạy cảm chỉ tồn tại trong `RawRecord` ở phạm vi xử lý. `Diagnostic` là cấu trúc **allowlist** không có `customerEmail`, `accessToken` hoặc `amountText`.
2. `NumberFormatException` được chuyển sang `Reason.INVALID_AMOUNT`; mã lỗi hữu ích cho dashboard mà không mang nguyên đầu vào lỗi. Ví dụ không gọi `printStackTrace()`, `getMessage()` hay `raw.toString()`.
3. `safeRef()` loại bỏ các giá trị phá cú pháp, nhưng **không phải thuật toán ẩn danh hóa**. Tham chiếu phải được phát hành từ một namespace nội bộ được kiểm soát. Nếu nguồn đưa `recordRef="bob"`, chuỗi này qua regex vẫn chưa chắc đã an toàn về chính sách dữ liệu.
4. Không nên ghi `Outcome.QUARANTINE_REQUIRED` thành `QUARANTINED` khi chưa lưu bản ghi vào kho quarantine và nhận xác nhận thành công.
5. Kiểm tra `logs.contains(...)` mới là bài thử hồi quy cho **fixture đã biết**, không chứng minh mọi thông tin nhạy cảm đều được phát hiện. Phải có kiểm thử khác cho thư viện, collector, nhiều kiểu dữ liệu và những đường ghi log không đi qua `toSafeLogLine`.
6. Hãy thay `System.out` bằng API structured logging của ứng dụng sau khi bảo đảm cấu hình formatter, MDC, exception renderer và exporter không tự bổ sung dữ liệu cấm.

Lệnh thực hành (với Java 17+):

```text
javac SafePipelineLogDemo.java
java SafePipelineLogDemo
```

## 7. Logger framework, exception và stack trace: những rủi ro khó thấy

### 7.1. Parameterized logging không tự làm sạch dữ liệu

```java
// Chống mẫu: parameterized logging chỉ trì hoãn định dạng,
// KHÔNG biến object nhạy cảm thành object an toàn.
logger.error("Failed event={}", rawEvent, exception);

// Chỉ ghi trường cho phép theo schema, không ghi rawEvent.
logger.warn(
    "event=record_validation run_ref={} record_ref={} reason={}",
    diagnostic.runRef(),
    diagnostic.recordRef(),
    diagnostic.reason()
);
```

Đây là **đoạn minh họa với logger kiểu SLF4J**, không thuộc ví dụ Java độc lập ở mục 6. `String.format`, phép nối chuỗi, `logger.debug(...)`, `logger.info(...)` và `Stream.peek(...)` đều có thể tiết lộ dữ liệu nếu tham số chứa trường nhạy cảm.

Nếu object Java `record` có token/email, phương thức `toString()` mặc định có thể hiển thị các trường đó. Có thể thiết kế `toString()` an toàn như biện pháp bổ sung, nhưng không nên dựa vào việc ghi đè `toString()` làm lớp bảo vệ duy nhất: JSON serializer, reflection hoặc log agent có thể đọc từng trường theo cách khác.

### 7.2. Không log exception message một cách vô điều kiện

```java
// Chống mẫu: ex có thể chứa SQL, giá trị input,
// request URL hoặc body trong getMessage()/stack trace.
logger.error("Write failed: " + ex.getMessage(), ex);

// Mẫu tư duy tốt hơn: phân loại lỗi tại boundary.
logger.error(
    "event=publish_failure run_ref={} stage={} reason_code={}",
    runRef,
    "PUBLISH",
    "SINK_UNAVAILABLE"
);
```

Với một số sự cố hạ tầng, đội vận hành vẫn cần stack trace. Khi đó phải có **kênh chẩn đoán đặc quyền**, chính sách lưu giữ ngắn, giới hạn quyền truy cập, và đánh giá loại exception/stack trace có thể chứa secret hay không. Không thể bảo đảm an toàn chỉ bằng thay mọi chuỗi trùng `password=` vì dữ liệu nhạy cảm có vô số cấu trúc và dạng mã hóa.

Một số framework hỗ trợ filter/sanitizer ở appender hoặc telemetry collector. Hãy coi đó là **phòng tuyến thứ hai**, không phải lý do cho phép đưa raw payload vào logging API.

### 7.3. Log injection và thông tin điều khiển

Giá trị không tin cậy có thể chứa xuống dòng, tab hoặc ký tự điều khiển để tạo thông điệp log giả, gây lỗi parser hoặc làm nhiễu dashboard. Ví dụ tên file do client đưa vào có thể chứa phần trông giống như `level=ERROR` hoặc một dòng `timestamp=...` mới.

Để tránh:
- Ưu tiên trường enum, số, ID nội bộ được phát hành an toàn.
- Khi buộc phải ghi một chuỗi do người dùng kiểm soát, áp dụng **phân loại dữ liệu trước**, rồi mã hóa/escape theo **định dạng log cụ thể** (ví dụ JSON encoder có khả năng escape), giới hạn độ dài và lọc ký tự điều khiển.
- Không tự xây một chuỗi JSON bằng cách nối dữ liệu chưa escape; dùng serializer JSON đáng tin cậy trên DTO allowlist.
- Không lấy “đã escape ký tự xuống dòng” làm bằng chứng chuỗi không chứa PII.

## 8. Cách bảo vệ logging trong Java Stream và các tác vụ bất đồng bộ

### 8.1. Tránh debug `peek` và `parallelStream().forEach` với record thô

```java
// Chống mẫu: có thể in mọi field của record thô.
events.stream()
    .peek(System.out::println)
    .filter(this::valid)
    .toList();
```

`peek` có thể được thực thi trên nhiều luồng khi pipeline song song, hoặc không chạy trong những trường hợp tối ưu hóa/terminal operation nhất định. Đây không phải cơ chế audit có bảo đảm. Đặt logging dữ liệu nhạy cảm vào `peek` vừa nguy hiểm vừa khiến việc giải thích số bản ghi đã xử lý thiếu tin cậy.

Thay vào đó, tạo **số đếm theo lý do**, audit record có cấu trúc hoặc diagnostic event ở boundary phù hợp. Nếu dùng `parallelStream()`, tránh chia sẻ `StringBuilder` hoặc `HashMap` mutable không đồng bộ để thu log; hệ thống logging nên được dùng qua API thread-safe và mọi record diagnostic phải mang tham chiếu đúng công việc.

### 8.2. MDC, context propagation và trace attributes

Một request HTTP có thể tạo nhiều `CompletableFuture` hoặc tác vụ executor. MDC là context gắn với luồng trong nhiều framework logging, không tự động được truyền sang mọi worker. Nếu copy toàn bộ MDC, có thể vô tình chuyển email, `Authorization` hoặc dữ liệu tenant không phù hợp sang công việc khác.

- Chỉ đưa vào MDC những khóa **được duyệt**, ví dụ `trace_ref` mờ và `stage` đã chuẩn hóa.
- Kiểm tra propagation khi chuyển luồng; thiết lập và **khôi phục/clear trong `finally`** khi framework yêu cầu để tránh rò rỉ giữa các request trên thread pool.
- Không đưa query string, JWT, payload hoặc raw exception vào trace baggage, span attributes hoặc event attributes.
- Nếu dùng OpenTelemetry, cấu hình loại bỏ/masking các thuộc tính không phù hợp từ instrumentation tự động ở HTTP, DB, messaging trước khi export. Sampling không biến dữ liệu nhạy cảm trong trace còn lại thành an toàn.

### 8.3. Khóa nhóm và nhãn metric

Với `groupingBy(email)`, việc ghi mỗi email thành metric label như `invalid_records{email="..."}` tạo rủi ro PII và **cardinality cao**. Metric nên có nhãn kiểm soát số lượng giá trị: `pipeline`, `stage`, `reason_code`, `outcome`, có thể thêm tenant chỉ khi được cho phép và số lượng hữu hạn theo chính sách.

Truy vết từng bản ghi nên dùng kho audit/quarantine có quyền kiểm soát thay vì metric label. `traceId`/record reference cũng không nên trở thành metric label theo từng yêu cầu vì sẽ nổ số chuỗi thời gian.

## 9. Xử lý quarantine và data lineage mà không lộ dữ liệu

Một bản ghi đầu vào lỗi thường cần được lưu phục vụ tái xử lý. Không thể giải quyết bằng cách log nguyên dòng rồi “dùng log để sửa”.

Một thiết kế hợp lý tách hai luồng:

```mermaid
flowchart LR
    A["Input record"] --> B{"Validate"}
    B -->|"Hợp lệ"| C["Process / publish"]
    B -->|"Lỗi dữ liệu"| Q["Protected quarantine"]
    Q --> R["Access-controlled replay / investigation"]
    B -.-> D["Safe diagnostic: code, stage, opaque ref"]
    C -.-> D
    Q -. "chỉ opaque quarantine_ref" .-> D
    D --> L["Log / metric / dashboard"]
```

Dữ liệu quarantine nên có `inputRecordId`, `runId`, `reasonCode`, phiên bản schema/rule và tham chiếu payload được quản lý. Tuy nhiên payload có thể chứa PII/secret nên:
- Mã hóa và phân quyền theo vai trò, tenant và nhu cầu thực sự;
- Đặt thời gian lưu/xóa phù hợp;
- Audit người truy cập và thao tác replay;
- Hạn chế việc tải bản ghi hàng loạt hoặc sao chép payload vào ticket;
- Nếu payload chứa credential, cân nhắc loại bỏ/khử nhạy cảm và thực hiện quy trình xử lý credential bị lộ; không giữ vô thời hạn chỉ vì mục đích debugging.

**Lineage** có thể liên kết `inputRef → stage → outputRef` mà không phải nhân bản toàn bộ nội dung đầu vào. Cần xác định các định danh và metadata nào được phép hiển thị; một truy vấn drill-down trả kết quả theo record ref phải kiểm tra quyền truy cập, không chỉ vì biết ref là có thể xem toàn bộ bản ghi.

Báo cáo lỗi có thể trình bày `reasonCode`, số bản ghi, mẫu đã **kiểm duyệt** theo chính sách; nếu cần bằng chứng nhạy cảm để điều tra, cung cấp đường truy cập riêng thay vì đính kèm trực tiếp trong email hoặc dashboard công khai.

## 10. Bảo vệ thêm ở tầng thu thập, lưu trữ và xuất báo cáo

Bảo mật log là biện pháp nhiều lớp:

1. **Nguồn phát:** log DTO allowlist; cấu hình framework tắt body/headers, SQL bind parameter và debug dump nhạy cảm.
2. **Thu thập và truyền:** TLS, xác thực agent/collector, giới hạn quyền xuất telemetry; quy tắc scrub được kiểm tra với dữ liệu thực tế và ở điểm **trước khi** sao chép ra ngoài ranh giới tin cậy.
3. **Lưu trữ:** quyền đọc/ghi theo vai trò, mã hóa, thời hạn lưu, phân tách môi trường và tenant, giới hạn xuất dữ liệu hàng loạt.
4. **Truy vấn, cảnh báo và ticket:** không đặt payload trong alert title/body, webhook, screenshot dashboard hoặc tệp đính kèm.
5. **Xóa và điều tra sự cố:** có quy trình tìm, cô lập và xử lý log đã rò rỉ, kể cả bản sao trong index, archive hoặc hệ thống đối tác; xoay vòng/revoke secret nếu cần.

Một bộ lọc DLP/regex ở collector có thể chặn một số mẫu token, email hoặc số thẻ; nhưng dữ liệu có thể bị mã hóa URL, escape JSON, base64, chia thành nhiều trường hoặc xuất hiện dưới dạng không có mẫu nhận dạng cố định. **Allowlist tại nơi tạo log là lớp bảo vệ chính**, regex chỉ là bảo vệ bổ sung.

Với HTTP tracing, đừng giả định header `Authorization` sẽ luôn được thư viện tự động che. Với JDBC, driver/debug logging có thể ghi cả giá trị bind. Phải kiểm tra cấu hình thực tế của các thư viện, agent và pipeline quan sát được sử dụng.

## 11. Kiểm thử và điều tra rò rỉ thông tin

Kiểm thử phải đi từ unit test tới tích hợp hệ thống telemetry. Một bài test chỉ xét chuỗi do `toSafeLogLine` tạo không đủ để bảo đảm các đường log khác, stack trace, exporter hoặc alert đều sạch.

| Tình huống kiểm thử | Điều cần chứng minh |
| --- | --- |
| Payload chứa email, số điện thoại, token, mật khẩu giả | Không xuất hiện nguyên văn trong log/trace/report thông thường |
| Parse lỗi với input có chứa secret | Chỉ có `reason_code` được phép; không in raw parse input hoặc `exception.message` |
| Dữ liệu có ký tự xuống dòng hoặc điều khiển | Không tạo thêm log entry giả, không phá cấu trúc JSON |
| `record.toString()` và serializer mặc định | Không bị gọi từ những đường ghi log dữ liệu thô |
| Retry, timeout và fault injection của sink | Không dump request body/DB parameters/response text |
| Hai tenant chạy xen kẽ trên cùng thread pool | Không lộ context hoặc record của tenant trước qua MDC |
| `parallelStream()`, `CompletableFuture`, executor | Diagnostic gắn đúng run/record ref và không có shared-state leak |
| Quarantine hoặc DLQ có payload | Chỉ người có quyền xem được; log/alert chỉ chứa ref an toàn |
| Collector, exporter, tracing agent | Không tự thêm headers, body hoặc attributes nhạy cảm |
| Dashboard, file CSV/export, email/ticket | Không phát lại trường bị cấm dưới dạng đã được copy |
| Metric label sinh từ input | Không chứa PII hoặc ID cardinality không giới hạn |
| Báo cáo thống kê sau `groupBy`/join | Đúng đơn vị đếm, không dùng khóa nhóm nhạy cảm làm nhãn |

### 11.1. Kiểm thử dữ liệu đối kháng

Tạo bộ fixture có **giá trị giả** nhưng giống dữ liệu nguy hiểm để tìm chỗ lọt: email, token dạng Bearer, chuỗi có dấu xuống dòng, JSON lồng nhau, Unicode, giá trị dài bất thường, key viết hoa/thường khác nhau và cả exception tự tạo có message chứa secret giả. Với mỗi trường hợp, chạy **toàn bộ đường ghi telemetry** có thể tiếp cận trong môi trường kiểm thử, rồi quét kết quả theo danh sách sentinel.

Sentinel phải là giá trị giả, không dùng credential đang hoạt động. Một số chuỗi có thể xuất hiện dưới dạng escape, encode hoặc format khác; cần kiểm tra các dạng biểu diễn có thể phát sinh, không chỉ so nguyên văn. Kết hợp rà soát cấu hình/nguồn log để phát hiện những loại trường mà bộ fixture chưa bao quát.

### 11.2. Các bất biến bảo mật và vận hành

Một hệ thống có thể kiểm tra:

```text
normal_log.fields ⊆ approved_diagnostic_schema
normal_log ∩ {password, token, raw_payload, secret_header} = ∅

reason_code ∈ documented_error_codes
record_ref là opaque ID do hệ thống phát hành

outcome == QUARANTINED  => quarantine write đã được xác nhận
outcome == PUBLISHED    => sink ack/commit đã được xác nhận

thay đổi batchSize/parallelism
    => không thay đổi chính sách che dữ liệu và phân quyền
```

Ở đây ký hiệu tập hợp biểu diễn **hợp đồng thiết kế**, không phải phép kiểm tra tự động chỉ bằng tên field. Một giá trị có thể nhạy cảm dù được đặt trong field tên `message` hoặc `details`; cần kiểm tra cả provenance và nội dung được phép.

## 12. Checklist áp dụng cho DATA_PROCESSING

Trước khi triển khai logging cho công đoạn chuẩn hóa, lọc, join hoặc tổng hợp:

1. Xác định loại dữ liệu nhạy cảm và quy tắc giữ/xóa theo nguồn, tenant và khu vực pháp lý.
2. Mô tả mục đích của từng sự kiện log; chỉ cho phép field cần thiết, ưu tiên enum và số liệu tổng hợp.
3. Không truyền `RawRecord`, toàn bộ exception, payload, SQL parameter hoặc request/response thô sang logging API.
4. Dùng `reasonCode` ổn định và tham chiếu mờ cho bản ghi lỗi; lưu nội dung cần replay trong quarantine được bảo vệ.
5. Kiểm tra thư viện, appender, MDC, tracing, metrics, collector, alert và hệ thống xuất báo cáo; không giả định lớp này sẽ tự che dữ liệu.
6. Giới hạn độ dài/escape giá trị không tin cậy theo định dạng đầu ra, chống log injection; nhớ rằng escape **không thay thế** loại bỏ PII.
7. Giữ phân loại lỗi nghiệp vụ với lỗi kỹ thuật; không đánh dấu `PUBLISHED` hoặc `QUARANTINED` trước khi sink xác nhận.
8. Kiểm thử với sentinel và tình huống lỗi, đa tenant, async, batch, streaming, retry và worker failover.
9. Cấp quyền tối thiểu, mã hóa, đặt retention, audit xuất dữ liệu và có phương án xử lý nếu một secret từng rơi vào log.
10. Rà soát lại allowlist sau khi thêm field đầu vào, thay schema, đổi framework logging, cấu hình agent hoặc bổ sung dashboard.

**Kết luận:** Log và báo cáo lỗi nên giải thích được **công đoạn nào gặp vấn đề, lý do thuộc loại nào, tác vụ nào bị ảnh hưởng và cần điều tra ở đâu**, chứ không phải chép lại dữ liệu đầu vào. Với DATA_PROCESSING, mô hình **diagnostic allowlist + reason code + opaque reference + quarantine được bảo vệ** vừa hỗ trợ kiểm chứng pipeline vừa giảm khả năng rò rỉ thông tin nhạy cảm khi chạy batch, streaming và phân tán.

