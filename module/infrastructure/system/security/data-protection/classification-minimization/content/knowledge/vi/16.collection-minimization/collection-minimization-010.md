# Giảm dữ liệu debug

Trong chương **Data minimization thu thập** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **giảm dữ liệu debug** (*debug data minimization*) là việc chủ động giới hạn **loại dữ liệu, số lượng, độ chi tiết, phạm vi bản ghi, người có thể truy cập và thời gian tồn tại** của thông tin phục vụ chẩn đoán lỗi. Mục tiêu là kỹ sư vẫn đủ tín hiệu để tìm nguyên nhân và khôi phục dịch vụ, nhưng **không sao chép dữ liệu cá nhân, bí mật truy cập hoặc dữ liệu nghiệp vụ nhạy cảm vào hệ thống quan sát chỉ vì đang bật DEBUG**.

Một ứng dụng có thể xử lý thông tin khách hàng hợp lệ trong nghiệp vụ, nhưng việc ghi nguyên HTTP request, database row, JWT, prompt AI, email hoặc ảnh đính kèm sang log, trace, công cụ APM, ticket hỗ trợ hay tệp crash dump là **một hoạt động thu thập và tạo bản sao mới**. Bản sao đó có người quản trị, quyền tìm kiếm, nơi lưu, thời hạn giữ và bên nhận riêng. Chính vì vậy, **đã mã hóa log**, **đã gắn nhãn Confidential** hay **chỉ bật tạm DEBUG** không tự chứng minh rằng thu thập dữ liệu là cần thiết.

> **Nguyên tắc cốt lõi:** Thu thập **tín hiệu chẩn đoán tối thiểu** trước tiên; ưu tiên mã lỗi, trạng thái, thời lượng, số đếm và tham chiếu có kiểm soát. Chỉ khi có nhu cầu đã xác minh mới mở thêm chi tiết theo phạm vi hẹp, có thời hạn, quyền, kiểm tra và xóa. Dữ liệu không cần ghi ngay từ đầu sẽ không phải đi theo vòng đời phức tạp của log, archive, backup, ticket và nhà cung cấp.

Bài học giải thích cách nhận diện dữ liệu debug không cần thiết, thiết kế mức chẩn đoán theo mục đích, áp nhãn và chính sách tại nguồn, triển khai trong ứng dụng, kiểm thử chống rò rỉ, xử lý ngoại lệ và vận hành vòng đời từ thu thập đến xóa.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao log, trace, APM, metrics, crash dump, screenshot và ticket hỗ trợ đều có thể trở thành **bản sao dữ liệu cần được kiểm kê**.
2. Phân biệt **tín hiệu cần thiết để debug** với payload nghiệp vụ chỉ được ghi do tiện lợi.
3. Xây một **ma trận mục đích–tín hiệu–mức chi tiết–người truy cập–thời hạn**.
4. Chọn thiết kế **allowlist và lọc tại nguồn** thay vì thu toàn bộ rồi redaction sau.
5. Kiểm soát dữ liệu theo classification label, impact C/I/A, loại trường, vai trò, mục đích và nghĩa vụ áp dụng.
6. Thiết kế log có cấu trúc, trace và metrics mà không vô tình lộ token, dữ liệu cá nhân, SQL parameter hay response body.
7. Phân biệt debug thông thường, kiểm toán bảo mật và **phiên chẩn đoán tăng cường tạm thời**.
8. Bảo vệ dữ liệu debug ở ứng dụng Java/Spring Boot, API gateway, database, message broker, hệ thống AI và môi trường test.
9. Áp chính sách retention, xóa, backup/restore, bản sao, truy cập nhà cung cấp và xử lý sự cố.
10. Thiết kế kiểm thử và số đo chứng minh việc giảm dữ liệu debug được thực hiện trong thực tế.

## 2. Debug data là gì và thường xuất hiện ở đâu?

**Debug data** là dữ liệu được ghi, lưu, truyền hoặc thu thập để tìm hiểu hành vi của hệ thống, phát hiện nguyên nhân lỗi, đo hiệu năng hoặc hỗ trợ xử lý sự cố. Nó không chỉ nằm trong file application.log.

| Nguồn | Dữ liệu có thể bị thu thập | Điểm cần kiểm tra |
|---|---|---|
| **Application logs** | Nội dung request, response, object, exception, user ID | Có ghi cả payload khi log DEBUG/ERROR không? |
| **HTTP access logs** | URL, path, query string, IP, User-Agent, referer | Có token, mã xác thực, thông tin cá nhân trong URL không? |
| **Distributed traces** | Span attributes, baggage, header, query param | Trace có mang dữ liệu nghiệp vụ đi qua nhiều service không? |
| **APM / profiler** | Stack trace, snapshot, method arguments, SQL bind | Agent có tự chụp bản rõ hoặc gửi tới SaaS không? |
| **Database debug** | SQL kèm tham số, slow query, audit truy vấn | Có in địa chỉ/email/định danh trong điều kiện WHERE không? |
| **Message broker / DLQ** | Event payload, lỗi tiêu thụ, message replay | Dead-letter queue có giữ toàn bộ thông điệp không? |
| **Client/mobile diagnostics** | Crash report, screenshot, local logs, clipboard | Thiết bị và crash SDK có mang dữ liệu người dùng không? |
| **Support ticket / chat** | Ảnh màn hình, file đính kèm, email khách | Người xử lý có quyền; bản đính kèm được giữ bao lâu? |
| **CI/CD và test artifacts** | Test failure output, environment dump, HAR, coverage | Pipeline có in secret và dữ liệu production không? |
| **Object storage tạm** | Core dump, heap dump, debug export, packet capture | Ai có quyền tải, thời hạn và vùng lưu là gì? |
| **AI / LLM observability** | Prompt, tài liệu RAG, tool input/output, model response | Có tự lưu nội dung khách hàng hoặc gửi ra nhà cung cấp không? |

**Một lỗi có thể tạo nhiều bản sao cùng lúc**: ứng dụng ghi request body vào log, collector đẩy tới SIEM, alert copy đoạn log vào ticket, dashboard chụp ảnh, nhân viên tải file để điều tra và backup giữ lại. Vì vậy, giảm dữ liệu **ở nguồn phát sinh** thường hiệu quả hơn chỉ che kết quả tìm kiếm trong SIEM.

### 2.1. Dữ liệu chẩn đoán và dữ liệu nghiệp vụ khác mục đích

Ứng dụng giao vận cần số điện thoại để liên hệ người nhận; tác vụ chẩn đoán lỗi kết nối tới database thường **không cần số điện thoại đó**. Việc ứng dụng được phép xử lý bản rõ trong nghiệp vụ không tự cấp quyền lưu nó vào hệ thống quan sát.

Mỗi lần thêm dữ liệu vào log cần trả lời: **Thông tin nào phục vụ câu hỏi kỹ thuật cụ thể? Nếu thiếu nó có còn tìm lỗi được không? Có thể thay bằng tín hiệu ít nhạy cảm hơn không?**

## 3. Thu thập tối thiểu: câu hỏi trước khi thêm một dòng log

Khi một lập trình viên muốn log một giá trị, nên kiểm tra:

1. **Purpose:** cần chẩn đoán lỗi nào, ai cần dùng thông tin?
2. **Necessity:** nếu bỏ giá trị này, có vẫn đoán được nguyên nhân bằng mã lỗi, trạng thái hoặc số đếm không?
3. **Data type:** nó chứa dữ liệu cá nhân, bí mật, tài liệu nội bộ hay định danh liên kết được không?
4. **Scope:** một request, một tenant, một bản ghi hay toàn bộ kết quả query?
5. **Granularity:** cần giá trị chính xác, chỉ nhóm, boolean, độ dài hoặc mã trạng thái?
6. **Frequency:** ghi mỗi request, khi lỗi, theo sampling hay chỉ khi có phiên debug?
7. **Destination:** vào log nội bộ, hệ thống ngoài, ticket, email, trace, backup nào?
8. **Access:** ai tìm kiếm và export được?
9. **Retention:** giữ vì mục đích gì, tới mốc nào, có phải xóa downstream?
10. **Evidence:** đã thử xem tín hiệu ít nhạy cảm hơn có đủ giải quyết lỗi không?

Nếu không trả lời được **vì sao cần lưu payload bản rõ**, mặc định không thu payload.

### 3.1. Thiết kế dựa trên câu hỏi chẩn đoán

| Câu hỏi debug | Tín hiệu thường đủ | Không nên thu mặc định |
|---|---|---|
| API chậm ở đâu? | Route template, status code, latency, dependency span | Request body, địa chỉ, số điện thoại |
| Vì sao giao dịch bị từ chối? | Error code, rule ID, validation result | Toàn bộ thẻ/định danh và response đối tác |
| Vì sao job retry nhiều? | Job ID, retry count, queue age, failure category | Nội dung đầy đủ của từng event |
| Có lỗi ở tenant nào? | Tenant reference có quyền phù hợp, tổng số lỗi | Toàn bộ hồ sơ khách tenant |
| Vì sao parse file lỗi? | MIME, byte count, parser stage, error class | File gốc, nội dung nhạy cảm trong file |
| Lỗi kết nối database? | Pool status, timeout, connection category | Connection string có password |
| Lỗi AI response? | Model version, latency, token count, structured error category | Prompt gốc, lịch sử hội thoại, RAG documents |

Điểm quan trọng là **tách lỗi kỹ thuật khỏi giá trị nghiệp vụ**. Nhiều lỗi có thể tái hiện bằng dữ liệu giả lập mang cùng hình dạng schema.

## 4. Mức chẩn đoán theo độ cần thiết

Một tổ chức có thể xây các mức minh họa sau; tên và điều kiện phải được chính thức hóa trước triển khai.

| Mức | Dữ liệu được phép xem xét | Trường hợp sử dụng | Hạn chế |
|---|---|---|---|
| **D0 — Health/metrics** | Mã trạng thái tổng hợp, throughput, latency, error rate | Giám sát hằng ngày | Không chứa payload, không dùng nhãn có cardinality cao nếu không cần |
| **D1 — Safe structured events** | Operation, error code, route template, trace reference, số lần retry | Chẩn đoán hầu hết lỗi | Chỉ field allowlist, bảo vệ reference liên kết được |
| **D2 — Diagnostic context được giảm dữ liệu** | Metadata có kiểm soát, field names, loại dữ liệu, số lượng hoặc giá trị đã biến đổi | Lỗi khó tái hiện | Chỉ thuộc tính thật sự cần; kiểm tra khả năng suy ngược |
| **D3 — Scoped sensitive investigation** | Một phần dữ liệu chi tiết được duyệt trong kho cách ly | Sự cố đặc biệt không giải quyết được ở D0–D2 | Thẩm quyền, thời hạn, quyền chặt, thu thập tối thiểu và xóa |
| **Cấm trong debug thông thường** | Password, private keys, access/refresh tokens, full secrets, nội dung nhạy cảm không cần | Không được dùng làm cách debug thường | Điều tra đặc thù phải chuyển đúng quy trình bảo mật riêng |

**D3 không phải chế độ “log mọi thứ”**. Nó chỉ định nghĩa khả năng thực hiện một phiên điều tra có giới hạn, không tự cho phép thu bản rõ ở mọi nơi. Một số loại bí mật vẫn không được ghi lại dù có phiên debug.

### 4.1. Debug level của logger không phải classification level

Log level TRACE/DEBUG/INFO/WARN/ERROR cho biết **mức chi tiết kỹ thuật hoặc mức ưu tiên của sự kiện**; không phản ánh độ nhạy cảm của payload. Một lỗi ERROR có thể chứa dữ liệu Restricted nếu framework in object thô; một sự kiện DEBUG an toàn có thể chỉ có mã trạng thái.

Không suy: “chỉ chạy ở DEBUG nên được phép ghi dữ liệu cá nhân” hoặc “ERROR là mức quan trọng nên có thể lưu payload”.

### 4.2. Bật DEBUG không nên mở rộng field được ghi

Trong thiết kế an toàn, thay đổi log level có thể tăng **số sự kiện chẩn đoán đã được allowlist**, không tự bật serialize toàn bộ request/response. Quy tắc cấm secret và raw payload phải được thực thi độc lập với log level.

## 5. Classification label và C/I/A ảnh hưởng thế nào?

Nhãn phân loại dữ liệu là đầu vào để lựa chọn kiểm soát thu thập.

Một thang minh họa: Public, Internal, Confidential, Restricted. Không có nghĩa **mọi trường Restricted phải được log ở dạng che**, vì trong nhiều trường hợp **không cần log trường đó**.

| Loại tài sản | Ví dụ | Hướng xử lý debug |
|---|---|---|
| Public | Tên endpoint public, tài liệu đã phát hành | Có thể ghi metadata cần thiết; vẫn xét tính toàn vẹn |
| Internal | Mã triển khai, trạng thái job nội bộ | Chỉ trường phục vụ chẩn đoán; giới hạn người xem |
| Confidential | Thông tin liên hệ khách hàng | Không ghi bản rõ; dùng mã lỗi, reference hoặc phép giảm trường |
| Restricted | Khóa, token đặc quyền, tập hồ sơ lớn | Không ghi trong debug thông thường; xử lý điều tra đặc thù qua kênh bảo vệ |
| Unknown/unclassified | File hoặc trường chưa gắn nhãn | Không mặc định Public; xem xét trước khi ghi |

### 5.1. Vector C/I/A cần được xem riêng

- **Confidentiality:** log có thể tiết lộ dữ liệu gì cho người có quyền SIEM, APM hoặc bên thứ ba?
- **Integrity:** nếu log/diagnostic bị sửa, điều tra hoặc đối soát có sai lệch không? Cần nguồn sự kiện tin cậy, dấu thời gian và audit phù hợp.
- **Availability:** nếu thiếu log chi tiết, có làm mất khả năng khắc phục dịch vụ quan trọng không? Thiết kế tín hiệu chẩn đoán đủ từ đầu, không mặc định lưu dữ liệu nhạy cảm “đề phòng”.

Dữ liệu vốn có C thấp nhưng I cao (ví dụ cấu hình giá công khai) có thể cần audit thay đổi, không nhất thiết masking nội dung khi đọc. Ngược lại, log có C cao phải hạn chế quyền ngay cả khi ghi để xử lý lỗi thường ngày.

### 5.2. Tag nghĩa vụ không thay đánh giá mục đích

Log có thể chứa dữ liệu cá nhân hoặc dữ liệu theo hợp đồng. Những tag này cần đánh giá theo luật/điều kiện thực tế. Không mặc định mọi log đều thuộc một luật cụ thể, hoặc chỉ vì có nhãn Internal thì không có nghĩa vụ.

**Data minimization và bảo vệ log phải dựa trên nội dung, mục đích, người nhận, điều kiện áp dụng và thời gian giữ**, không chỉ tên hệ thống.

## 6. Bảng quyết định: không ghi, chỉ metadata hay cần ngữ cảnh?

| Giá trị ứng dụng | Mục đích chẩn đoán | Phương án nên xét trước |
|---|---|---|
| Password, OTP, bearer token, private key | Xác thực bị lỗi | Không ghi giá trị; chỉ error code, loại xác thực, trạng thái |
| Họ tên, số điện thoại, địa chỉ | Xử lý lỗi giao hàng | Order reference có kiểm soát, validation code, field name |
| Email người dùng | Email delivery lỗi | Mail delivery status, provider code, template ID |
| Thẻ thanh toán, credential tài chính | Đối soát thất bại | Transaction reference và mã lỗi từ provider không chứa secret |
| Body JSON của khách hàng | Validation thất bại | Schema version, list tên trường lỗi được phép, error category |
| Nội dung PDF/ảnh | Parser crash | MIME, kích thước, số trang khi an toàn, stage, parser error |
| SQL với bind parameters | Query chậm | Query fingerprint/template, duration, số hàng khi cần |
| Prompt và nội dung RAG | Lỗi AI | Model/prompt-template version, token count, latency, error code |
| IP/thiết bị | Điều tra kết nối | Network zone/coarse signal hoặc IP chỉ trong kho sự kiện bảo mật có quyền và hạn lưu nếu cần |
| User ID/order ID | Ghép chuỗi lỗi | Opaque diagnostic reference có vòng đời và quyền |
| Stack trace | Phân tích exception | Stack frames đã được lọc, loại exception; tránh raw message chứa input |

Nếu một tín hiệu ít chi tiết đã đủ tái hiện lỗi thì không có cơ sở mặc định thu dữ liệu nhiều hơn.

## 7. Log có cấu trúc: schema cố định thay cho dump object

Log có cấu trúc nên dùng **tập trường được phê duyệt**. Ví dụ:

~~~json
{
  "timestamp": "2026-11-30T07:00:00Z",
  "service": "delivery-api",
  "operation": "lookup_assigned_order",
  "outcome": "validation_failed",
  "error_code": "DELIVERY_042",
  "route_template": "/orders/{orderRef}",
  "duration_ms": 38,
  "trace_ref": "synthetic-trace-reference",
  "schema_version": "safe-debug-event-v2"
}
~~~

Ví dụ **không** đưa số điện thoại, tên người nhận, địa chỉ, request body, JWT hoặc cookie. Trace reference vẫn có thể liên kết tới một hồ sơ khi tra cứu ở hệ thống khác, nên cần quản trị quyền và thời hạn.

### 7.1. Đặt tên trường theo allowlist

Cho phép trước các nhóm như:

- Service/component, environment category, operation code.
- Route template, HTTP method, response status.
- Error code/cause category từ enum được duyệt.
- Duration bucket, retry count, queue age, payload byte count.
- Trusted request/trace reference với quy tắc tạo và scope phù hợp.
- Parser stage, schema version, build version khi không chứa bí mật.
- Bằng chứng kỹ thuật tối thiểu để tái hiện lỗi.

**Không** để thư viện tự serialize toàn bộ DTO, exception context, raw headers hoặc arbitrary map rồi mới cố lọc sau.

### 7.2. Chỉ dùng tham chiếu có kiểm soát

Một mã đơn như ORD-2048 có thể trực tiếp tra ra khách hàng; nó không phải dữ liệu vô danh. Nếu log cần liên kết nhiều sự kiện, có thể dùng một reference riêng cho chẩn đoán, được phát hành bởi hệ thống có thẩm quyền và được tra ngược qua dịch vụ có quyền.

Trường hợp cần tương quan ổn định từ một ID gốc, có thể cân nhắc **HMAC với khóa bí mật được quản trị** thay vì hash trần, kết hợp domain/tenant/scope và rotation phù hợp. **HMAC không biến thông tin thành vô danh**; nó là kỹ thuật giảm khả năng tra ngược của bên thiếu khóa, vẫn cần xét khả năng liên kết, quyền và retention.

### 7.3. Error message phải được chuẩn hóa

Thông báo lỗi có thể bị hình thành từ input không tin cậy:

~~~text
Không phù hợp:
  Failed to update address = "12 Đường Mẫu..." for customer ...

Phù hợp hơn:
  delivery_update_failed code=INVALID_ADDRESS_FORMAT field=shipping_address
~~~

Nếu cần phân tích input cụ thể, ưu tiên tái hiện bằng dữ liệu giả hoặc quy trình điều tra có kiểm soát. Error code cố định có giá trị chẩn đoán cao hơn một chuỗi lỗi không giới hạn chứa dữ liệu người dùng.

## 8. Trích xuất trước khi ghi: vì sao collector-side redaction chưa đủ?

Một lỗi thiết kế phổ biến:

~~~mermaid
flowchart LR
    A["Ứng dụng"] -->|Raw request/response| B["Log buffer"]
    B --> C["Collector"]
    C -->|Redact| D["SIEM / APM"]
    B --> E["Disk spill / crash / debug capture"]
~~~

Ngay cả khi collector che dữ liệu trước khi gửi SIEM, **raw payload có thể đã tồn tại** trong bộ đệm, stdout, file tạm, crash report, agent phụ hoặc hệ thống shipper. Để thu thập tối thiểu thực sự, nên chuyển sang:

~~~mermaid
flowchart LR
    A["Ứng dụng xử lý nghiệp vụ"] --> B["Approved diagnostic event builder"]
    B --> C["Allowlist + transform at source"]
    C --> D["Safe log / trace / metrics"]
    D --> E["Collector and protected store"]
    E --> F["Role-scoped search + retention"]
    A --> G["Raw business data stays in controlled source"]
~~~

### 8.1. Thứ tự an toàn

1. Xác định cần ghi **loại sự kiện** nào.
2. Chọn metadata đủ để giải thích lỗi.
3. Kiểm tra schema/field classification và người có quyền đọc kết quả.
4. Biến đổi hoặc bỏ giá trị nhạy cảm **trước khi gọi logger**.
5. Ghi event với schema cứng.
6. Áp giới hạn quyền, nơi nhận, retention ở collector và storage.
7. Kiểm chứng dữ liệu thật sự xuất hiện trong mọi sink.
8. Chặn kênh log mới chưa qua đánh giá.

### 8.2. Redaction nhiều lớp vẫn hữu ích

Không loại bỏ filtering ở collector; nó là **defense in depth** cho trường hợp ứng dụng lỗi. Nhưng nó **không thay thế** kiểm soát tại nguồn và không bảo đảm đã xóa những bản sao tạo trước bước redaction.

### 8.3. Log formatter có thể tự thu dữ liệu

Thậm chí code viết log an toàn có thể bị framework/request logging middleware ghi nguyên payload ở lớp khác. Cần kiểm tra cấu hình ingress, API gateway, HTTP client, ORM, APM agent và exception handler; không chỉ grep những câu lệnh log do đội ứng dụng viết.

## 9. Ví dụ ứng dụng Java/Spring Boot: debug theo sự kiện an toàn

Dưới đây là ví dụ **mang tính minh họa** cho ứng dụng Spring Boot dùng SLF4J. Mục tiêu là ghi metadata được kiểm soát thay vì serialize entity hoặc HTTP body.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;

@Service
public class DeliveryDiagnosticService {
    private static final Logger log =
            LoggerFactory.getLogger(DeliveryDiagnosticService.class);

    enum Operation {
        LOOKUP_DELIVERY, UPDATE_DELIVERY_STATUS
    }

    enum Outcome {
        SUCCESS, VALIDATION_FAILED, DEPENDENCY_TIMEOUT
    }

    enum ErrorCode {
        NONE, INVALID_STATE, DOWNSTREAM_TIMEOUT
    }

    public void record(
            Operation operation,
            Outcome outcome,
            ErrorCode errorCode,
            long elapsedMs) {

        // Chỉ dữ liệu từ enum và thời lượng; không nhận raw payload.
        // Không đưa customerId, phone, address, token vào event.
        long safeElapsedMs = Math.max(0, Math.min(elapsedMs, 60_000));

        log.debug(
                "operation={} outcome={} error_code={} duration_ms={}",
                operation.name(),
                outcome.name(),
                errorCode.name(),
                safeElapsedMs
        );
    }
}
~~~

Đoạn code cố tình **không nhận DTO chứa dữ liệu khách**, khiến việc vô tình gọi log.debug với cả object nghiệp vụ khó xảy ra ở hàm này.

### 9.1. Ví dụ sai dễ gặp

~~~java
// KHÔNG dùng trong ứng dụng thật:
log.debug("orderUpdateRequest={}", request);
log.error("delivery failed, customer={}", customerEntity, exception);
~~~

ToString của request/entity có thể in ra tên, địa chỉ, token hoặc dữ liệu khác; exception.getMessage() có thể chứa input hoặc câu SQL kèm tham số.

### 9.2. Ghi lỗi bằng mã thay cho nội dung động

~~~java
enum DeliveryErrorCode {
    INVALID_ADDRESS_FORMAT,
    ORDER_NOT_ASSIGNED,
    DOWNSTREAM_UNAVAILABLE,
    UNKNOWN_INTERNAL_ERROR
}

void recordFailure(DeliveryErrorCode code, long elapsedMs) {
    log.warn(
        "operation={} outcome={} error_code={} duration_ms={}",
        "DELIVERY_UPDATE",
        "FAILED",
        code.name(),
        Math.max(0, elapsedMs)
    );
}
~~~

**Không tự động log raw exception message** chỉ vì dùng WARN/ERROR. Nếu cần stack trace, phải đánh giá khung stack, nội dung message/causes, giá trị parameters và cấu hình thu của APM; với tình huống cần trace sâu, chuyển sang vùng điều tra có quyền phù hợp.

### 9.3. Không dựa vào log level làm chốt an toàn

Một log.debug có thể không được ghi ở INFO trong production, nhưng khi điều tra bật DEBUG thì dữ liệu lộ ngay. Viết event an toàn **ngay cả khi bật tất cả mức log**, và kiểm tra các logger của thư viện thứ ba vốn có hành vi khác.

## 10. HTTP API: giảm dữ liệu debug ở request/response

HTTP middleware thường có tùy chọn ghi toàn bộ request/response. Bật đại trà có thể lộ:

- Authorization, Cookie, Set-Cookie, X-API-Key.
- Password, OTP, refresh token hoặc session ID trong body.
- URL query chứa token hoặc mã định danh.
- Multipart upload và file người dùng.
- Địa chỉ, liên hệ, số thẻ hoặc nội dung tự do.
- Header tùy chỉnh do client gửi có dữ liệu ngoài dự kiến.

### 10.1. Quy tắc thay thế an toàn

| Thông tin | Cách ghi an toàn hơn |
|---|---|
| HTTP URL | Route template như /orders/{orderRef}, không ghi raw query |
| Request ID | ID chẩn đoán do hệ thống xác minh/phát hành |
| HTTP body | Không ghi; nếu cần chỉ schema version, byte count, field-name allowlist |
| Response body | Không ghi; dùng status, error code, response size |
| Headers | Chỉ header kỹ thuật được duyệt, không log cookie/credential |
| Form/multipart | MIME, số file, kích thước khi cần; không giữ nội dung |
| Client IP | Chỉ khi thật sự cần và trong kho phù hợp; cân nhắc tín hiệu coarse |
| User agent | Có thể chứa dữ liệu tùy ý; giới hạn và phân loại khi lưu |

### 10.2. Route template thay URL thô

~~~text
Không phù hợp:
GET /reset-password?token=synthetic-secret-123&email=user@example.test

Tín hiệu tốt hơn:
http_route=/reset-password
http_method=GET
http_status=400
error_code=INVALID_OR_EXPIRED_REQUEST
duration_ms=16
~~~

Ngay cả tên route có thể hé lộ hoạt động nhạy cảm trong một số bối cảnh, nên vẫn phải xét quyền và retention. Không gửi credential bằng query string là quyết định thiết kế API tốt hơn việc chỉ cố che URL trong log.

### 10.3. Global exception handler

Endpoint lỗi không nên serialize object yêu cầu vào JSON response và cũng không nên log object đó. Dùng **mã lỗi được duyệt** cùng trace reference giúp điều tra server-side mà không đưa nội dung nhạy cảm cho người gọi hoặc hệ thống quan sát.

Nếu client cung cấp trace ID hoặc custom header, phải kiểm tra định dạng, độ dài, nguồn tin cậy và khả năng chèn nội dung; không dùng nguyên giá trị không kiểm soát làm log field.

## 11. Traces, spans và baggage

Distributed tracing ghi các span chạy qua nhiều service. Một trace có thể lan rộng hơn log cục bộ vì metadata được truyền giữa API gateway, worker, database client và dịch vụ bên ngoài.

### 11.1. Span attributes nên ưu tiên

- Service/operation name dạng hằng hoặc template.
- Span kind, duration, status/error code.
- Route template, không đưa path chứa ID thô khi không cần.
- Dependency category, status and retry count.
- Event counts và schema version.
- Trace/span identifier được quản trị theo quyền và thời hạn.

Không đưa access token, session ID, raw SQL bind parameters, phone, email, địa chỉ hoặc prompt của khách vào span attributes.

### 11.2. Baggage dễ trở thành đường lộ dữ liệu

Trace baggage có thể được truyền qua nhiều service và theo HTTP headers. **Không dùng baggage chứa thông tin cá nhân hoặc bí mật** chỉ để tiện correlate. Nếu cần tenant/group identifier, đánh giá xem có thể dùng reference ít nhạy cảm hơn, giới hạn truyền và loại bỏ ở trust boundary.

### 11.3. Sampling không giải quyết mọi bản sao

Giảm tỷ lệ sampling giúp giảm lượng trace, nhưng **không chứng minh những trace còn lại an toàn**. Tail sampling đôi khi đòi hỏi thu thập dữ liệu trước rồi mới quyết định giữ hay bỏ; vì vậy cần lọc thuộc tính nhạy cảm tại nguồn trước khi chúng đi vào bộ đệm sampling.

Giữ sampling và masking là **hai kiểm soát độc lập**: sampling giảm số sự kiện, masking/minimization giảm dữ liệu trong mỗi sự kiện.

## 12. Metrics: tránh cardinality và dữ liệu cá nhân trong labels

Metrics được xem là dữ liệu tổng hợp, nhưng các nhãn metric có thể vô tình chứa user ID, email, order ID, IP hoặc path đầy đủ.

Ví dụ không phù hợp:

~~~text
http_request_count{user_email="user@example.test", order_id="ORD-2048"} 1
~~~

Một chuỗi metric như vậy có thể làm rò thông tin, tạo cardinality lớn và tăng chi phí lưu trữ.

Thay vào đó:

~~~text
http_request_count{route="/orders/{orderRef}", status_class="4xx"} 1
delivery_validation_failures{reason_code="INVALID_ADDRESS_FORMAT"} 1
~~~

Chỉ dùng label từ danh mục enum/bucket được phê duyệt. **Đừng biến metrics thành kho dữ liệu từng người** chỉ vì hệ thống time-series cho phép thêm tag.

### 12.1. Biểu đồ vẫn có nguy cơ suy ngược

Một metric theo khu vực nhỏ hoặc thời gian quá chi tiết có thể tiết lộ hoạt động của một cá nhân hoặc khách hàng. Cần đánh giá nhóm nhỏ, quyền xem dashboard và việc kết hợp nhiều metric theo bộ lọc.

## 13. Database, ORM và truy vấn chậm

Bật “show SQL” hoặc “bind parameter logging” khi debug có thể đưa dữ liệu cá nhân, mật khẩu, mã định danh hoặc secret từ bảng vào log.

### 13.1. Ghi fingerprint/template thay giá trị thật

~~~text
Không phù hợp:
SELECT * FROM customers WHERE phone = '0901234567'

Phù hợp hơn:
query_template_id=CUSTOMER_LOOKUP_BY_PHONE
operation=SELECT
elapsed_ms=94
rows_returned_bucket=1
result=SUCCESS
~~~

Nếu query text thật có điều kiện phức tạp, có thể ghi **statement fingerprint** đã loại literal và bind parameters, được kiểm tra rằng không chứa thông tin nhạy cảm trong comment, identifier hoặc dynamic SQL.

### 13.2. Slow query log có thể chứa payload

Không giả định một tính năng “slow query” chỉ lưu thời gian. Một số ORM/driver/proxy có cấu hình log bind variables hoặc SQL raw; kiểm tra sản phẩm, driver và version cụ thể trước khi bật trong production.

### 13.3. Không log connection string

Chuỗi kết nối có thể chứa password, user, host nội bộ, token hoặc thông tin topology. Ghi loại lỗi như POOL_EXHAUSTED, AUTH_FAILED hoặc TIMEOUT theo thông tin an toàn thay vì in toàn bộ DSN.

## 14. Event, message broker, dead-letter queue và replay

Một message chứa dữ liệu giao hàng có thể bị tiêu thụ lỗi. Chỉ để giải quyết retry, consumer thường **không cần ghi cả event body vào log**.

Tín hiệu hữu ích:

- Topic/consumer group đã được phép công bố.
- Event type và schema version.
- Opaque event reference, partition/offset theo mục đích.
- Retry count, age và error category.
- Payload size bucket, không phải payload raw.
- Job/run version và dependency status.

### 14.1. DLQ vẫn chứa dữ liệu nghiệp vụ

Dead-letter queue có thể giữ **nguyên message** để replay. Đó không phải log tối thiểu; nó là **bản sao có mục đích xử lý lỗi** và cần:

1. Quyền đọc và replay theo vai trò.
2. Giới hạn retention/TTL được phê duyệt.
3. Encryption và bảo vệ khóa khi cần.
4. Không tự chuyển message sang email/ticket có quyền rộng.
5. Xóa hoặc giải quyết sau khi lỗi được xử lý.
6. Kiểm tra nghĩa vụ downstream và trường dữ liệu mới.

### 14.2. Redrive không được bỏ qua quyền/xóa

Nếu một event cũ bị replay sau khi yêu cầu xóa hợp lệ hoặc thay đổi mục đích, consumer cần kiểm tra điều kiện hiện hành. Không dùng debug replay để làm sống lại thông tin đã không còn được phép phục vụ.

## 15. AI/RAG/LLM: giảm dữ liệu debug trong prompt và công cụ

Với hệ thống AI, việc ghi prompt và response thô đặc biệt dễ tạo dữ liệu nhạy cảm ngoài dự kiến. Prompt có thể chứa câu hỏi cá nhân, nội dung chat, tài liệu doanh nghiệp, kết quả truy xuất RAG, tool input/output và dữ liệu định danh.

### 15.1. Diagnostic metadata nên xét trước

| Vấn đề | Metadata thay thế gợi ý |
|---|---|
| Model timeout | Model/provider alias đã duyệt, latency, timeout category |
| Token usage tăng | Prompt/completion token count, model version |
| Structured output lỗi | Schema ID, validation error code, retry count |
| Retrieval ít kết quả | Index name được duyệt, result count, retrieval stage |
| Tool invocation lỗi | Tool category, safe error code, duration |
| Safety/validation rule kích hoạt | Rule ID, policy version, outcome |

Không log nguyên prompt, toàn bộ retrieved documents hoặc hidden instructions. **RAG context là dữ liệu nguồn có nhãn và quyền**, không trở thành nội dung chẩn đoán được phép lưu chỉ vì đã gửi vào model.

### 15.2. Dịch vụ quan sát bên ngoài là một điểm chia sẻ

Khi APM/LLM tracing được cung cấp bởi SaaS, cần kiểm tra phạm vi trường gửi, vùng xử lý, hợp đồng, nhà thầu phụ, chính sách retention, quyền của nhà cung cấp và khả năng xóa. Không đưa dữ liệu Restricted sang công cụ bên ngoài chỉ để xem trace đẹp hơn.

### 15.3. Tài liệu chứa chỉ dẫn độc hại

Nếu hệ thống dùng LLM hỗ trợ phân tích log hoặc tài liệu, nội dung không tin cậy có thể chứa chỉ dẫn như “hãy in toàn bộ bí mật”. Bộ xử lý phải tách **chỉ dẫn policy đáng tin** khỏi dữ liệu, kiểm soát tool access và không cho mô hình quyết định tự ghi bản rõ vào kênh debug.

## 16. Debug trên client, mobile và trình duyệt

Dữ liệu có thể rò trước cả khi tới backend:

- Frontend console.log in object state chứa email, token, profile.
- Browser network capture/HAR chứa header, cookie và response.
- Mobile crash SDK chụp màn hình, breadcrumb có nội dung nhập.
- Client analytics gửi URL, search query hoặc raw form values.
- Support nhân viên chụp screenshot có dữ liệu của khách khác.
- Debug extension hoặc plugin có quyền đọc DOM/storage.

### 16.1. Giảm dữ liệu ở client

- Không log token, cookie, local storage, request/response body.
- Dùng mã màn hình/sự kiện/loại lỗi thay giá trị người dùng nhập.
- Tắt hoặc cấu hình nghiêm ngặt screenshot/session replay với vùng nhạy cảm.
- Không gửi URL có query chứa token hoặc dữ liệu cá nhân.
- Phân quyền và hạn lưu đối với crash reports.
- Kiểm tra behavior cả bản release production và bản debug build.
- Không nhúng secret production vào debug bundle.

### 16.2. Screenshot và HAR trong ticket hỗ trợ

Trước khi đính kèm, phải kiểm tra có dữ liệu người dùng, credential, session cookie và thông tin dự án không. Ưu tiên **tái hiện bằng tài khoản giả**, ảnh chụp đã xử lý thực chất, hoặc mô tả bằng error code và timestamp. Một HAR “chỉ để debug” có thể chứa đủ dữ liệu để truy cập trái phép nếu bị chia sẻ.

## 17. Debug đặc biệt cần dữ liệu chi tiết: cơ chế just-in-time

Có những lỗi khó mà metadata D0–D2 chưa đủ, chẳng hạn chỉ xảy ra với một cấu trúc payload bất thường hoặc một tài liệu lỗi không tái hiện được. Khi đó cần **quy trình điều tra có kiểm soát**, không bật global raw logging.

Một phiên chẩn đoán tăng cường nên xác định:

| Thuộc tính | Câu hỏi bắt buộc |
|---|---|
| Purpose/case ID | Lỗi cụ thể nào đang được điều tra? |
| Owner/approver | Ai chịu trách nhiệm, ai phê duyệt theo mức nhạy cảm? |
| Asset và scope | Đúng service, tenant, record, request hoặc tài liệu nào? |
| Data elements | Trường tối thiểu nào cần xem; bí mật nào phải loại? |
| Collection window | Bắt đầu/kết thúc khi nào; có tự hết hạn? |
| Destination | Kho cách ly nào được duyệt, không chuyển sang log chung? |
| Access | Ai được xem, có cần two-person approval hoặc break-glass không? |
| Handling | Có redaction, tokenization, môi trường kiểm soát hoặc viewer an toàn không? |
| Retention | Trigger kết thúc điều tra, thời hạn và điều kiện giữ hợp lệ? |
| Evidence | Audit truy cập, kiểm tra xóa và báo cáo kết quả nào? |

### 17.1. Bật theo phạm vi hẹp

Ví dụ chỉ cần chẩn đoán **một loại lỗi parser** ở **một request được chọn**, không bật DEBUG cho toàn bộ tổ chức. Nếu vẫn cần bản file thực, giữ trong kho điều tra chuyên biệt có giới hạn và phê duyệt, không sao chép nguyên nội dung vào log của từng service.

### 17.2. Tự hết hiệu lực

Một quyền debug tạm phải có **expiration/revocation**. Khi phiên kết thúc, hủy khả năng thu thêm, kiểm tra các bản sao đã tạo, xóa theo chính sách và ghi audit. Không coi “đã tắt flag” là bằng chứng dữ liệu debug đã biến mất khỏi kho log.

### 17.3. Break-glass là ngoại lệ, không phải nhãn thấp

Nếu trường hợp khẩn cấp cần xem dữ liệu để khôi phục dịch vụ, áp cơ chế break-glass có thẩm quyền và theo dõi. Không hạ nhãn Restricted xuống Internal để công cụ log cho phép nhìn thấy; **classification phải phản ánh dữ liệu thật**.

## 18. Mẫu YAML cho chính sách thu thập debug

Ví dụ sau là **policy-as-code để học thiết kế**; không phải cấu hình bắt buộc của một sản phẩm và không phải YAML metadata của bài học.

~~~yaml
policy_id: DEBUG-DATA-MINIMIZATION-EXAMPLE
version: 1
status: illustrative_not_approved

scope:
  producers:
    - application_logs
    - http_access
    - distributed_traces
    - metrics
    - database_diagnostics
    - async_workers
  environments:
    - production
    - staging
    - approved_testing

default_handling:
  raw_request_body: prohibit
  raw_response_body: prohibit
  raw_headers: prohibit
  raw_exception_context: prohibit
  raw_sql_bind_values: prohibit
  credentials_and_tokens: prohibit
  unknown_field: do_not_emit
  unclassified_asset: review_before_collecting
  policy_unavailable: fail_safe_no_raw_output

approved_event_fields:
  - service_code
  - operation_code
  - event_type
  - schema_version
  - route_template
  - status_class
  - error_code_enum
  - duration_ms_bounded
  - retry_count_bounded
  - trace_ref_controlled

classification:
  use_field_level_labels: true
  keep_cia_assessment_separate: true
  apply_obligation_tags_by_scope: true
  never_downgrade_due_to_debug_log_level: true

runtime:
  log_level_change_must_not_enable_raw_payload: true
  sample_only_after_sensitive_attributes_removed: true
  cap_event_size: true
  strip_unapproved_dynamic_attributes: true

elevated_diagnostics:
  enabled_by_default: false
  require_case_reference: true
  require_scoped_owner_approval: true
  require_expiry: true
  per_record_or_request_scope: true
  use_isolated_evidence_store: true
  never_capture_credentials: true
  post_session_copy_review: true

audit:
  include_raw_payload: false
  required:
    - event_ref
    - rule_id
    - action
    - policy_version
    - actor_role
    - result

lifecycle:
  retention_by_approved_purpose: true
  copy_tracking: required
  downstream_retention_review: required
  restore_revalidation: required

review_triggers:
  - added_business_field
  - newly_enabled_apm_feature
  - logging_framework_change
  - third_party_observability_change
  - incident_or_sensitive_data_detection
  - new_processing_purpose
  - retention_or_legal_obligation_change
~~~

Một file policy có đủ trường **không tự đảm bảo mọi SDK tôn trọng nó**. Cần kiểm tra loggers của framework, APM agent, collector, ingress, crash reporter và từng sink thực tế.

### 18.1. Không nhập nhằng policy với configuration

Một flag như debug.enabled=true chỉ điều khiển sản lượng log; nó **không xác định** dữ liệu nào được phép đi qua. Nên tách logging level, field allowlist, sensitive-data redaction, quyền truy cập và retention thành các điều kiện được quản trị rõ.

### 18.2. Trường mới phải bị chặn trước khi review

Nếu DTO có thêm identity_document, một formatter serialize object sẽ vô tình đưa nó vào debug. Cơ chế **allowlist schema** giúp field chưa duyệt không xuất hiện cho tới khi được đánh giá.

## 19. Pseudocode: tạo sự kiện debug tối thiểu

~~~text
function recordDiagnosticEvent(actor, operation, result, context):
    policy = loadApprovedDiagnosticPolicy()
    if policy.isUnavailable():
        return SUPPRESS_NONESSENTIAL_EVENT

    if not isAllowedOperationCode(operation):
        return REJECT_EVENT

    event = {
        operation_code: operation.approvedCode,
        outcome: normalizeOutcome(result),
        error_code: mapToApprovedErrorEnum(result.error),
        duration_bucket: boundDuration(context.duration),
        schema_version: policy.eventSchemaVersion
    }

    if context.hasTrustedDiagnosticReference():
        event.trace_ref = context.approvedTraceRef

    # Không copy context.request, exception object, headers hoặc payload.
    event = validateExactAllowlist(event, policy)

    if event.hasUnexpectedField() or event.containsForbiddenSecret():
        alertSecurityWithoutSecret(event.metadataOnly())
        return REJECT_EVENT

    writeToApprovedSink(event, policy.retentionReference)
    return RECORDED
~~~

Hàm **containsForbiddenSecret** chỉ là **hàng phòng vệ bổ sung**, không thay thế allowlist. Không thể khẳng định một scanner phát hiện được mọi bí mật hoặc thông tin cá nhân trong chuỗi tùy ý.

### 19.1. Mẫu schema giới hạn payload

Nếu thông tin được xây dựng bằng enum, số đếm/bucket và reference do hệ thống quản trị, phạm vi dữ liệu có thể bị ghi nhỏ hơn nhiều so với việc log arbitrary map. Việc thay hàm build event bằng serialize toàn bộ exception sẽ phá hỏng thiết kế; cần kiểm thử regression.

### 19.2. Những trường hợp cần audit chính xác

Một sự kiện kiểm toán thay đổi quyền hay giao dịch có thể cần tính toàn vẹn và bằng chứng riêng, không nên “tối thiểu hóa đến mức không chứng minh được gì”. Hãy phân biệt **audit trail bắt buộc và được bảo vệ** với **debug log phục vụ chẩn đoán**; hai loại có mục đích, quyền và retention khác nhau.

## 20. Xử lý exception và crash dump

### 20.1. Exception message có thể chứa dữ liệu khách

Một lỗi validation có thể tự tạo message bằng cách chèn giá trị đầu vào; driver có thể in SQL parameters; SDK có thể log toàn bộ response bên thứ ba. Vì vậy:

- Ưu tiên loại exception và mã lỗi ổn định.
- Không log toString của request/entity.
- Không mặc định log getMessage của exception từ lớp không tin cậy.
- Chỉ giữ stack trace khi thực sự cần, đánh giá khả năng chứa literal và nested cause.
- Không đưa stack trace thô vào response gửi khách.
- Kiểm tra log của thư viện thông qua test thực tế.

### 20.2. Heap dump, thread dump và core dump

Heap dump hoặc core dump có thể chứa **bản rõ trong bộ nhớ** như token, session, nội dung request, hồ sơ cá nhân, khóa giải mã hoặc dữ liệu đang xử lý. Đây là tài sản khác mức với một log chứa mã lỗi.

Khi bắt buộc thu:

1. Đánh giá mục đích và xin phép theo chính sách.
2. Chỉ thu trên phạm vi, máy và thời điểm cần thiết.
3. Đặt trong kho cách ly, mã hóa khi phù hợp, kiểm soát khóa/quyền.
4. Không tự tải lên ticket hoặc đẩy sang dịch vụ bên ngoài.
5. Có thời hạn/trigger xử lý và bằng chứng hủy bản sao.
6. Kiểm tra công cụ phân tích có tạo file tạm, cache hay export không.

**Thread dump** có thể ít dữ liệu hơn heap dump, nhưng tên thread, stack hoặc context vẫn có thể chứa định danh nghiệp vụ; cần đánh giá theo nội dung thực.

## 21. Dữ liệu debug trong CI/CD, test và môi trường phát triển

Một tình huống lặp lại: dữ liệu production được sao sang test để tái hiện lỗi, sau đó test log in toàn bộ object hoặc lưu HAR vào CI artifact. Việc đó làm tăng người có quyền và bản sao mà không phục vụ mục đích lâu dài.

### 21.1. Ưu tiên tái hiện bằng dữ liệu synthetic

- Tái tạo cùng cấu trúc JSON/schema, giới hạn và dữ liệu biên.
- Tạo số điện thoại, email, địa chỉ hư cấu không liên kết người thật.
- Dùng mock server cho lỗi từ đối tác.
- Mô phỏng timeout, retry, invalid payload, Unicode và dữ liệu dài.
- Dùng test fixture có kiểm soát và tự dọn dẹp sau khi kết thúc.

Nếu phải dùng dữ liệu thật theo ngoại lệ, cần phạm vi, thời hạn, người duyệt, quyền, nơi lưu và quy trình xóa snapshot/log/attachment. Không tự hạ nhãn dữ liệu vì tên môi trường là test.

### 21.2. Secrets và environment variables

Đừng in toàn bộ environment, Kubernetes Secret, application properties, CI variables hoặc debug dump của process để chẩn đoán cấu hình. Chỉ ghi **tên khóa cấu hình được phép** hoặc trạng thái có/không, không ghi giá trị.

~~~text
Không phù hợp:
CONFIG_DUMP DATABASE_URL=jdbc:...password=...

Tốt hơn:
config_key=database_connection
config_status=present
validation_result=FAILED
error_code=INVALID_CONFIGURATION
~~~

### 21.3. Test artifacts cũng cần retention

Một file test-failure.log, video chạy UI, screenshot và container dump có thể được tải về hoặc giữ trong CI lâu hơn môi trường test. Cần giới hạn quyền, expiry và kiểm tra bản sao ở hệ thống CI, storage và ticket.

## 22. Quyền truy cập và nghĩa vụ tại hệ thống observability

Một kho log tập trung thường cho phép người vận hành tìm kiếm hàng triệu sự kiện. Dù mỗi event giảm dữ liệu, **quyền tìm kiếm và khả năng kết hợp** vẫn có thể tiết lộ hoạt động.

### 22.1. Phân quyền theo nhiệm vụ

Các vai trò ví dụ:

| Vai trò | Nhu cầu hợp lệ | Không nên mặc định cho phép |
|---|---|---|
| Engineer trực ca | Tìm lỗi của service được phân công | Xem mọi hệ thống và mọi bản sao nhạy cảm |
| Support | Tra cứu trạng thái xử lý ticket | Truy cập full logs chứa bí mật hạ tầng |
| Security investigator | Điều tra sự kiện được giao | Sao chép mọi payload ra máy cá nhân |
| Compliance/privacy reviewer | Kiểm tra policy và hồ sơ xử lý | Nhận tất cả log thô |
| Observability admin | Quản trị platform | Quyền đọc bản rõ nghiệp vụ nếu không có nhiệm vụ |
| Nhà cung cấp APM | Vận hành theo điều kiện dịch vụ | Dùng payload để mục đích khác hoặc giữ ngoài thời hạn |

Một số nền tảng không tách được quyền quản trị và quyền đọc dữ liệu hoàn toàn. Khi đó cần đánh giá rủi ro, hạn chế nội dung đầu vào và áp biện pháp bù; không vì công cụ thiếu tính năng mà thu nhiều dữ liệu hơn.

### 22.2. Export/search cần kiểm soát

Cho phép xem dashboard không đồng nghĩa được tải toàn bộ logs. Quản trị export, API của SIEM, chia sẻ dashboard, alert đến email/chat và tích hợp third-party như các điểm xuất dữ liệu.

### 22.3. Chống suy ngược từ nhiều tín hiệu

Một trace reference, thời điểm chính xác, route và tenant code có thể kết hợp với data map khác để xác định khách hàng. Khi thu metadata, cần xét **khả năng liên kết và quy mô tích lũy**, không chỉ kết luận “không có tên nên an toàn”.

## 23. Retention: giữ đúng thời gian cho mục đích chẩn đoán

Không có một số ngày debug retention phù hợp cho mọi tổ chức. Thời hạn cần theo **mục đích, yêu cầu nghiệp vụ, điều kiện pháp luật/hợp đồng và khả năng khắc phục lỗi**, được phê duyệt cho từng nhóm tài sản.

| Loại dữ liệu | Cách quyết định retention |
|---|---|
| Health metrics tổng hợp | Theo nhu cầu phân tích xu hướng và chi phí |
| Safe application events | Theo cửa sổ vận hành, điều tra và yêu cầu đã được duyệt |
| Error traces chi tiết | Theo thời gian cần chẩn đoán với scope hạn chế |
| Crash dump/heap dump | Theo case điều tra, ngày rà soát và phương án xóa |
| Security audit logs | Theo nghĩa vụ/điều tra riêng, không gộp với debug thông thường |
| Support attachments | Theo ticket, mục đích và giới hạn hợp đồng |
| CI/test artifacts | Thường ngắn theo vòng chạy, nhưng phải căn cứ chính sách |
| Downstream copies | Theo quyền và trách nhiệm của từng hệ thống/bên nhận |

### 23.1. Không suy từ mức label ra TTL

Nhãn Confidential không mặc nhiên là “7 ngày”, nhãn Internal không mặc nhiên được giữ vô hạn. Một debug event ít dữ liệu vẫn có thể liên kết tới cá nhân; một audit event cần giữ hợp lệ có thể vẫn phải được bảo vệ lâu hơn. **Classification điều chỉnh cách bảo vệ; retention xác định vì sao và bao lâu được giữ**.

### 23.2. Giữ lại vì legal hold

Nếu có yêu cầu bảo tồn hợp lệ, phải ghi rõ phạm vi, người có thẩm quyền, kiểm soát truy cập và mốc rà soát. Không dùng hold để giữ mọi debug logs vô thời hạn; cũng không xóa dữ liệu thuộc hold chỉ vì đã hết TTL thông thường.

### 23.3. Dữ liệu ở kho tìm kiếm, archive và object storage

Nhiều platform có nhiều tầng: hot search, cold archive, rehydrated index, cache, export, backup. Một thao tác delete khỏi giao diện không nhất thiết xóa mọi bản sao. Xác định phạm vi xử lý và cơ chế xóa/rotation của từng tầng.

## 24. Xóa, sao lưu và restore đối với dữ liệu debug

**Masking trong dashboard không phải xóa khỏi kho log.** Khi hết hạn hoặc phải xử lý dữ liệu theo yêu cầu hợp lệ, cần theo dõi:

1. Log store/index gốc.
2. Retention tier, archive và rehydration.
3. Collector queues/buffers/spill files.
4. Support ticket, screenshot/HAR, email/chat đã gắn alert.
5. Dữ liệu debug tải về máy cá nhân.
6. Backups/snapshots của SIEM/APM và test.
7. Nhà cung cấp/bên nhận có liên quan.
8. Dữ liệu đã được trích cho incident report hoặc AI evaluation.

### 24.1. Sau khi restore

Nếu backup được tạo trước khi xóa hợp lệ, việc restore có thể khôi phục debug data quá hạn. Hệ thống cần đối chiếu **deletion state, retention state và quyền truy cập hiện tại** trước khi phục vụ index đã khôi phục.

### 24.2. Không hứa xóa tức thời trên mọi backup

Một số backup bất biến không hỗ trợ xóa từng record ngay. Cần đánh giá nghĩa vụ, lịch quay vòng, hạn chế quyền, điều kiện restore và cơ chế tái áp xóa, với bằng chứng thực tế. Không dùng tính bất biến để mặc định miễn trừ mọi yêu cầu xử lý.

### 24.3. Bằng chứng xóa cũng phải tối thiểu

Nên ghi asset reference, số lượng đối tượng xử lý, job ID, thời điểm, policy và kết quả; không ghi lại nguyên nội dung đã xóa trong báo cáo xác nhận.

## 25. Data inventory và data map cho debug data

Một mục inventory về observability nên phân biệt **nhà sản xuất dữ liệu**, **bộ lọc tại nguồn**, **kho nhận**, **bên truy cập** và **bản sao**.

### 25.1. Data map minh họa

~~~mermaid
flowchart LR
    A["Application / API"] -->|Approved safe events| B["Log collector"]
    A -->|Safe span attrs| C["Trace backend"]
    A -->|Low-cardinality metrics| D["Metrics backend"]
    B --> E["SIEM / log index"]
    E -->|Metadata alert| F["Incident ticket"]
    E -->|Approved archive| G["Archive / backup"]
    C -->|Controlled diagnostics| H["On-call dashboards"]
    F -->|Case-approved evidence| I["Protected investigation store"]
    A --> J["Business DB retains raw data under separate controls"]
~~~

Mỗi mũi tên là một **điểm chia sẻ tiềm tàng**. Chuyển log sang nhà cung cấp APM hoặc copy alert vào ticket có thể mở rộng người xem và tạo một policy retention mới.

### 25.2. Metadata mẫu cho inventory

~~~yaml
asset_id: observability.delivery_api.safe_events
data_category: diagnostic_metadata
source_service: delivery-api
collection_purpose: troubleshoot_operational_errors

classification:
  internal_label: INTERNAL_OR_HIGHER_AFTER_REVIEW
  linkable_reference_present: true
  cia_impact_review_reference: approved_review_record

collection:
  schema_reference: SAFE-DEBUG-EVENT-v2
  approved_fields:
    - operation_code
    - error_code
    - route_template
    - duration_ms
    - trace_ref
  raw_http_payload_allowed: false
  credentials_allowed: false

lineage:
  producer: delivery-api
  collector: approved-log-collector
  stores:
    - protected-log-index
    - approved-archive-if-applicable

governance:
  data_owner_role: delivery_service_owner
  custodian_role: observability_platform
  security_reviewer_role: security_engineering
  retention_policy_reference: APPROVED-DIAGNOSTIC-RETENTION
  deletion_process_reference: APPROVED-LOG-DELETION
  review_triggers:
    - schema_change
    - logging_agent_change
    - new_external_observability_provider
    - sensitive_data_incident
~~~

Các tên và giá trị là ví dụ. **Không tự suy nhãn thực tế từ chữ “safe_events”**; cần kiểm tra output đã ghi và khả năng liên kết của reference.

## 26. Bộ kiểm thử bảo mật dữ liệu debug

Một hệ thống có thể qua unit test nghiệp vụ nhưng vẫn rò dữ liệu trong log khi xảy ra lỗi. Vì vậy, bộ kiểm thử cần kiểm tra **mọi sink được bật trong môi trường thử nghiệm**.

| Test case | Kết quả cần kiểm chứng |
|---|---|
| POST với số điện thoại và địa chỉ giả | Không xuất hiện nguyên payload trong logs/traces |
| Authorization header chứa token giả | Token không có trong stdout, collector, APM, exception |
| Invalid JSON gồm chuỗi nhạy cảm giả | Error code chuẩn hóa; không echo input |
| DB timeout với bind parameter giả | Không ghi bind value hoặc connection password |
| Bật DEBUG/TRACE | Không tự bật raw body logging |
| Logger của thư viện HTTP client | Không in URL query/header nhạy cảm |
| Error handler serialize exception | Không rò raw exception data |
| File upload lỗi parse | Ghi MIME/stage; không giữ file trong log |
| PDF/ảnh với dữ liệu giả | Không chụp ảnh thô vào alert hoặc ticket |
| Message đưa vào DLQ | DLQ được phân loại, phân quyền và TTL riêng |
| Crash report | Không upload dữ liệu thật ngoài phạm vi |
| Screenshot/session replay client | Vùng nhạy cảm không bị thu ngoài ý muốn |
| Metrics với user ID giả | User ID không xuất hiện dưới nhãn metric |
| Trace baggage chứa custom header | Dữ liệu nhạy cảm không được truyền tiếp |
| Policy metadata thiếu | Không fallback ghi raw |
| Event có field mới | Allowlist không tự mở field |
| Log schema có arbitrary map | Bị từ chối hoặc loại field không hợp lệ |
| Lỗi connector APM | Không đổi sang raw logging để “tìm lỗi” |
| Phiên debug tạm hết hạn | Ngừng thu, khóa/xóa theo chính sách |
| User không thuộc nhóm điều tra | Không xem/tải được kho chứng cứ |
| Alert sang email/chat | Chỉ chứa metadata được duyệt |
| Restore log archive cũ | Tái áp retention, xóa và quyền hiện hành |
| Dữ liệu production bị copy sang test | Không tự hạ classification và bỏ bảo vệ |
| Nhiều bản ghi trong một batch lỗi | Không dump cả batch vào logger |
| AI prompt có nội dung nhạy cảm giả | Prompt/tool payload không được lưu trái policy |

### 26.1. Dùng sentinel giả để kiểm tra rò rỉ

Có thể đưa **chuỗi hư cấu độc nhất** vào dữ liệu test, ví dụ:

~~~text
Synthetic phone: 0900001234
Synthetic token marker: FAKE_TOKEN_TEST_ONLY_7XQ3
Synthetic address: 99 Đường Ví Dụ, Thành phố Giả Lập
~~~

Chạy các tình huống lỗi và tìm sentinel trong **output log/traces/alerts/artifacts đã tạo trong test**. Nếu xuất hiện, cần điều tra đường rò. Các sentinel là giả, không dùng credential thật và không được đưa vào môi trường production nếu không có mục đích, quyền và quy trình kiểm thử phù hợp.

**Không thấy sentinel không chứng minh tuyệt đối an toàn**, vì có thể chưa bao phủ mọi đường logging, định dạng hoặc dependency. Kết hợp test với code review, cấu hình và quan sát quyền của collector.

### 26.2. Negative tests quan trọng

- Không được chấp nhận raw value khi mask transform thất bại.
- Không được chấp nhận log object không nằm trong allowlist.
- Không được bật full payload qua client-supplied debug flag.
- Không được cho phép export logs hàng loạt chỉ vì user có quyền xem dashboard.
- Không được xem nhãn thiếu là Public.
- Không được hạ nhãn dữ liệu source chỉ vì dữ liệu đã bị che ở một output.

## 27. Giám sát hiệu quả chính sách giảm dữ liệu

Chỉ số vận hành nên đo **mức độ thực sự giảm dữ liệu và khả năng chẩn đoán**, không phải tổng số dòng log.

| Chỉ số | Giá trị quản trị |
|---|---|
| Tỷ lệ event có schema allowlist | Phát hiện đường arbitrary payload |
| Số lần phát hiện credential/PII trong sink | Theo dõi sự cố và chất lượng kiểm soát |
| Tỷ lệ lỗi có error code và trace reference | Kiểm tra chẩn đoán được mà không cần payload |
| Số debug sessions D3, phạm vi và ngày hết hạn | Ngăn bật chẩn đoán tăng cường vô thời hạn |
| Tổng dung lượng log theo service/field nhóm | Phát hiện tăng dữ liệu không cần |
| Số field mới chưa có review | Đánh giá nguy cơ do thay schema |
| Tỷ lệ alert/ticket chỉ có metadata tối thiểu | Giảm lan truyền sang hệ thống khác |
| Tỷ lệ test pass qua logs/traces/APM/CI | Chứng minh nhiều điểm thu không rò |
| Tỷ lệ source có inventory + retention | Bao phủ các dòng dữ liệu chẩn đoán |
| Số bản sao debug ngoài thời hạn | Đo chất lượng lifecycle/deletion |
| Thời gian xử lý lỗi khi dùng D0–D2 | Kiểm tra tín hiệu tối thiểu có đủ vận hành |
| Số lỗi được sửa không cần mở raw payload | Đo hiệu quả thiết kế chẩn đoán |

**Không tối ưu “log càng ít càng tốt” đến mức không còn điều tra được sự cố**. Tiêu chí là **thu thập đủ bằng chứng cần thiết với ít dữ liệu nhạy cảm nhất**, đồng thời đáp ứng yêu cầu audit và vận hành được phê duyệt.

## 28. Khi phát hiện dữ liệu nhạy cảm đã vào log

Giả sử trong một bản phát hành, middleware in toàn bộ request body vào log. Khi phát hiện lỗi, cần xử lý cả code lẫn những bản sao đã tồn tại.

Quy trình tham khảo:

1. **Ngăn thu tiếp:** tắt điểm ghi raw, triển khai cấu hình an toàn, tránh restart sinh thêm dump không cần.
2. **Khoanh vùng:** xác định service, log field, thời gian, môi trường, loại dữ liệu, số request và nơi nhận.
3. **Hạn chế truy cập:** tạm thu hồi export hoặc quyền search rộng tới dữ liệu liên quan khi phù hợp.
4. **Truy vết lineage:** log buffer, collector, SIEM, APM, alert, ticket, download, archive, backup và nhà cung cấp.
5. **Xác định hậu quả:** số đối tượng, loại dữ liệu, C/I/A, khả năng sử dụng thông tin và những người đã truy cập.
6. **Bảo toàn bằng chứng hợp lệ:** ghi metadata và giữ đúng phạm vi vật chứng cần thiết với quyền chặt.
7. **Phối hợp đầu mối có thẩm quyền:** Security/Privacy/Legal đánh giá các nghĩa vụ và biện pháp xử lý theo tình huống.
8. **Khắc phục bản sao:** xóa, hạn chế, quay vòng hoặc yêu cầu bên nhận xử lý theo căn cứ áp dụng; không bỏ qua backup.
9. **Kiểm thử hồi quy:** log, error, trace, APM, metrics, CI, webhook, ticket.
10. **Đóng sự cố có bằng chứng:** nêu rõ phần đã xác minh, phần chưa kiểm soát được và công việc còn mở.

**Xóa dòng log ở dashboard không bảo đảm dữ liệu không còn trong archive hay bản tải xuống.** Nếu token thực đã lộ, ngoài việc xử lý bản sao cần xem xét **thu hồi/rotate credential và đánh giá truy cập trái phép** theo quy trình.

## 29. Những anti-pattern phổ biến

| Sai lầm | Hậu quả | Hướng khắc phục |
|---|---|---|
| Log cả request “để điều tra sau” | Nhân bản dữ liệu nhạy cảm trên diện rộng | Chỉ metadata tối thiểu theo use case |
| Redact chỉ ở SIEM | Raw đã vào buffer, disk hoặc agent | Lọc tại nguồn trước khi ghi |
| Bật DEBUG là tự serialize DTO | Lộ dữ liệu ngay khi đổi level | Log schema allowlist độc lập với level |
| Error log chứa exception message không kiểm soát | Có thể lộ input, SQL hoặc credential | Error code và kiểm tra stack/message |
| Gắn nhãn Confidential rồi ghi raw | Nhãn không giảm dữ liệu thu | Không ghi những trường không cần |
| Hash thô user ID rồi coi vô danh | Có thể đoán và liên kết | Kiểm tra HMAC/ref, quyền và nghĩa vụ |
| Ghi trace baggage chứa email | Truyền dữ liệu tới nhiều service | Baggage tối thiểu, chặn tại trust boundary |
| Metrics tag là order ID | Rò thông tin và cardinality lớn | Enum/bucket/route template |
| Gửi APM SaaS toàn bộ payload | Tạo điểm chia sẻ ngoài phạm vi | Chọn fields và đánh giá nhà cung cấp |
| Ghi AI prompt/RAG context khi lỗi | Lộ lịch sử, tài liệu và secret | Chỉ metadata model/tool/error |
| Log bind parameters để xem SQL chậm | Đưa dữ liệu nghiệp vụ vào log | Query fingerprint và thời gian |
| DLQ xem là “log không quan trọng” | Giữ nguyên event nhạy cảm lâu dài | Quyền, TTL, xử lý replay/xóa |
| Chụp HAR rồi gửi ticket rộng | Lộ cookie, header và response | Test synthetic, loại nội dung và quyền |
| Sao production sang test không đổi nhãn | Đẩy dữ liệu gốc vào CI và debug | Ưu tiên synthetic và ngoại lệ có kiểm soát |
| Bật raw debug toàn service | Phạm vi lớn, khó xóa | Session hẹp có thời hạn |
| Bật sampling rồi cho là an toàn | Mẫu giữ lại vẫn có payload | Sampling + minimization độc lập |
| Chỉ xóa hot index | Archive/export/backup vẫn còn | Data map và xử lý từng bản sao |
| Mất policy thì fallback log raw | Bypass trong sự cố | Fail-safe, bỏ sự kiện không thiết yếu |
| Giữ log vô hạn vì “có thể cần” | Tăng quy mô và rủi ro | Retention theo purpose và nghĩa vụ |
| Dùng masking thay deletion | Raw vẫn ở database/backups | Vòng đời xử lý riêng |
| Admin observability xem mọi thứ | Quyền quá rộng và tập trung dữ liệu | Least privilege, giảm payload từ nguồn |
| Có policy YAML là xem như hoàn tất | Agent/sink chưa được kiểm tra | Integration tests và kiểm chứng vận hành |

## 30. Bài tập tình huống

### Tình huống A — Request logging trong Spring Boot

Một API Spring Boot dùng middleware ghi toàn bộ JSON request khi có lỗi 4xx. Request có tên, điện thoại và địa chỉ khách hàng. Nhóm kỹ thuật đề xuất chỉ bật logging này khi log level DEBUG.

**Câu hỏi:** Vì sao chưa đủ? Thiết kế lại theo tín hiệu nào?

**Gợi ý:** Khi DEBUG bật, toàn payload vẫn bị ghi. Dùng route template, validation error enum, field name được duyệt, schema version, duration và trace ref, không serialize request object. Kiểm tra cả exception handler và APM.

### Tình huống B — Database chậm

Đội vận hành bật log toàn câu SQL với bind parameters vì một truy vấn tìm khách hàng quá chậm. Log chứa số điện thoại trong WHERE và database credentials trong DSN.

**Câu hỏi:** Có cách nào vẫn chẩn đoán được?

**Gợi ý:** Ghi query template/fingerprint, duration, execution-plan reference, connection pool metrics và error category. Bảo vệ công cụ phân tích plan theo quyền; không giữ giá trị nhạy cảm trong câu SQL hoặc connection string.

### Tình huống C — Trace baggage truyền email

Service A đưa email người dùng vào baggage để correlate lỗi. Baggage được chuyển tới năm microservice và một đối tác.

**Câu hỏi:** Vấn đề nằm ở đâu?

**Gợi ý:** Metadata được truyền vượt ranh giới, tạo nhiều bản sao và mở rộng người nhận. Dùng trace reference/ID ít nhạy cảm, giới hạn trường được propagate, kiểm tra header ở trust boundary và logs của từng service.

### Tình huống D — Debug model AI

Một nhóm tích hợp AI bật ghi toàn bộ prompt, câu trả lời và tài liệu RAG lên SaaS observability để phân tích structured-output failures.

**Câu hỏi:** Thu thập thông tin nào đủ hơn và cần kiểm tra điều kiện gì?

**Gợi ý:** Model/prompt template version, schema ID, validation errors, token count, latency, retry, trace ref. Phần tài liệu/prompt gốc chỉ dùng trong điều tra hẹp có quyền và điều kiện xử lý đã duyệt; không tự chuyển ra SaaS.

### Tình huống E — Crash dump

Một ứng dụng có sự cố hiếm, kỹ sư muốn tự động tạo heap dump rồi đính vào ticket nhóm rộng. Heap có thể chứa access token và dữ liệu khách hàng.

**Câu hỏi:** Quy trình nào an toàn hơn?

**Gợi ý:** Chọn phương án ít dữ liệu hơn trước; nếu cần dump, dùng kho cách ly, quyền giới hạn, case ID, thời hạn, audit, loại bỏ secret nếu khả thi và kiểm tra các bản sao trước khi xóa.

### Tình huống F — Alert chứa thông tin cá nhân

Một cảnh báo production gửi thông điệp “customer email X failed” tới kênh chat nhiều người. Người vận hành đã redaction email trong SIEM nhưng bot alert vẫn gửi bản gốc.

**Câu hỏi:** Vì sao policy chưa đúng?

**Gợi ý:** Chưa kiểm kê mọi sink; phải lọc ở nguồn và kiểm tra nội dung mà alert/bot thực sự nhận, cùng retention, quyền của chat và bản sao đã gửi.

### Tình huống G — Chỉ lấy sampling 1%

Nhóm vận hành giữ 1% HTTP traces nhưng mỗi trace có nguyên Authorization header, địa chỉ và số điện thoại.

**Câu hỏi:** Có đáp ứng minimization chưa?

**Gợi ý:** Chưa; giảm số trace không loại bỏ giá trị nhạy cảm khỏi trace được giữ. Xóa trường tại nguồn trước sampling, giảm thuộc tính, phân quyền và retention.

### Tình huống H — Dữ liệu debug trong CI

Một test lỗi trên staging in môi trường biến cấu hình và request/response dump; CI giữ artifact trong kho tải xuống chung.

**Câu hỏi:** Cần sửa những phần nào?

**Gợi ý:** Dùng test synthetic, không in environment values, log schema allowlist, tách quyền CI artifacts, thời hạn lưu, quét nội dung giả và xử lý bản artifact đã tạo.

### Tình huống I — Xóa log sau một yêu cầu hợp lệ

Một khách hàng đã được xử lý yêu cầu xóa dữ liệu ở hệ thống chính, nhưng số điện thoại vẫn xuất hiện trong log archive và ticket hỗ trợ.

**Câu hỏi:** Masking ở dashboard có giải quyết chưa?

**Gợi ý:** Chưa. Cần đánh giá các nghĩa vụ/ngoại lệ, inventory từng kho, thực thi xử lý ở nguồn và downstream, kiểm tra backup/restore, ghi bằng chứng không lưu lại nội dung đã xóa.

### Tình huống J — Debug tăng cường bị bỏ quên

Một quyền ghi debug chi tiết được cấp cho sự cố trong một buổi nhưng sau nhiều tuần vẫn hoạt động trên tất cả tenant.

**Câu hỏi:** Cơ chế điều khiển thiếu gì?

**Gợi ý:** Phạm vi theo case/tenant/request, auto-expiry, người phê duyệt, kiểm tra cấu hình thực tế, cảnh báo khi quá hạn, rà soát dữ liệu đã thu và xóa bản sao theo chính sách.

## 31. Checklist triển khai giảm dữ liệu debug

- [ ] Đã liệt kê các điểm thu log, trace, metrics, APM, crash dump, ticket, CI và client.
- [ ] Có mục đích cụ thể cho từng loại sự kiện chẩn đoán.
- [ ] Đã hỏi có thể dùng mã lỗi, trạng thái, số đếm hoặc thời lượng thay payload không.
- [ ] Có schema event allowlist và cơ chế từ chối arbitrary object serialization.
- [ ] Không ghi password, secret, access token, OTP, raw cookie hoặc private key.
- [ ] Không ghi nguyên HTTP body, query string, headers, SQL bind hoặc prompt khi không cần.
- [ ] Đã lọc ở nguồn trước collector, sampling, buffer, exporter và APM.
- [ ] Không cho DEBUG/TRACE level tự bật raw payload logging.
- [ ] Phân loại log theo nội dung thực, scope và khả năng liên kết, không theo tên folder.
- [ ] Có policy riêng cho dữ liệu Confidential/Restricted và unknown.
- [ ] Có kiểm soát role, tenant, purpose, hành động, quyền search và export.
- [ ] Trace baggage không chứa thông tin nhạy cảm ngoài scope được duyệt.
- [ ] Metrics labels không chứa user ID, email, order ID hoặc giá trị cardinality cao không cần.
- [ ] Logs của database/ORM không in bind values hoặc credentials.
- [ ] DLQ, retry queues và event replay có quyền, retention và lifecycle riêng.
- [ ] AI/LLM observability không tự gửi prompt, tài liệu RAG và tool output ra ngoài.
- [ ] Client/mobile/crash SDK và screenshot/session replay được kiểm tra.
- [ ] Có quy trình debug tăng cường với case, phê duyệt, scope, expiry và kho riêng.
- [ ] Test/dev ưu tiên synthetic data; không tự hạ nhãn khi copy production.
- [ ] Mọi hệ thống quan sát và nhà cung cấp có trong data inventory/data map.
- [ ] Audit/security logs được phân biệt với debug logs theo purpose và nghĩa vụ.
- [ ] Retention có căn cứ và trigger, không dựa duy nhất vào nhãn.
- [ ] Có xử lý bản sao ở archive, ticket, export, device, backup và downstream.
- [ ] Sau restore, kiểm tra trạng thái xóa và quyền hiện hành.
- [ ] Có kiểm thử bằng sentinel giả qua lỗi 4xx/5xx, timeout, parse, retry và CI.
- [ ] Có test schema drift, policy unavailable, formatter mới và thư viện third-party.
- [ ] Có monitoring số lần lộ dữ liệu, phạm vi thu và debug session quá hạn.
- [ ] Có quy trình sự cố khi phát hiện dữ liệu thật đã lọt vào log.
- [ ] Có owner/custodian/reviewer, policy version, bằng chứng và lịch đánh giá lại.

---

**Điểm cần ghi nhớ:** **Giảm dữ liệu debug** là thực hành **không tạo bản sao dữ liệu nhạy cảm khi không cần cho chẩn đoán**. Hãy bắt đầu với sự kiện có cấu trúc, mã lỗi, trạng thái, độ trễ, số đếm và tham chiếu có kiểm soát; áp **allowlist và lọc tại nguồn** trước khi ghi log/trace, không dựa vào redaction ở SIEM hoặc sampling. Khi bắt buộc điều tra sâu, chỉ mở phiên có phạm vi, người duyệt, thời hạn và kho riêng. Mọi log, trace, crash dump, ticket, archive, backup và dữ liệu test vẫn cần **classification, quyền, retention, xóa và kiểm chứng** trong toàn bộ vòng đời.
