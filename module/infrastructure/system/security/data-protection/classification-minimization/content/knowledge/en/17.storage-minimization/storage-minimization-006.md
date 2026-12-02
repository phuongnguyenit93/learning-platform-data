# Giảm log payload

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **giảm log payload** là gì, vì sao đây là biện pháp **tối thiểu hóa dữ liệu khi lưu trữ** chứ không chỉ là cách tiết kiệm dung lượng log.
- Phân biệt **payload nghiệp vụ**, **metadata chẩn đoán**, **security/audit event** và **thông tin nhạy cảm vô tình bị ghi log**.
- Thiết kế **structured logging** với danh sách trường cho phép, mã lỗi chuẩn hóa, correlation ID có phạm vi phù hợp và dữ liệu đo lường đủ để vận hành mà không sao chép request/response nguyên văn.
- Rà soát đường tạo log ở ứng dụng, exception handler, HTTP middleware, API gateway, ORM/database, message broker, tracing/APM, log collector và các SDK bên thứ ba.
- Lựa chọn hợp lý giữa **không ghi**, **giảm độ chi tiết**, **masking/redaction**, **tổng hợp**, **sampling**, **truncation có kiểm soát**, **retention** và phân tách nơi lưu; nêu được giới hạn của từng kỹ thuật.
- Duy trì khả năng điều tra, phát hiện sự cố, tính toàn vẹn audit log và hoạt động khôi phục mà không biến hệ thống log thành bản sao dữ liệu khách hàng.
- Xây dựng schema, chính sách, bài kiểm thử và bằng chứng chứng minh rằng log payload đã được giảm ở **mọi nhánh chạy và toàn bộ vòng đời bản sao**.

## 1. Giảm log payload là gì?

**Log payload** là phần nội dung được đưa vào bản ghi nhật ký khi hệ thống ghi nhận một sự kiện. Payload có thể gồm chuỗi mô tả, request/response body, object được serialize, thuộc tính event, thông số câu truy vấn, exception, HTTP headers hoặc thông tin do SDK tự bổ sung.

**Giảm log payload** là quá trình **chỉ ghi phần thông tin thật sự cần để trả lời mục tiêu vận hành, an ninh hoặc kiểm toán đã xác định**, thay vì sao chép toàn bộ dữ liệu đi qua ứng dụng vào log. Biện pháp này bao gồm quyết định **không tạo trường**, **chọn field tối thiểu**, **giảm độ chi tiết**, **loại dữ liệu nhạy cảm tại nguồn**, **điều chỉnh cách ghi lỗi**, và quản trị bản sao/retention sau khi log được sinh ra.

Ví dụ, dịch vụ xử lý giao hàng nhận tên, điện thoại, địa chỉ và mã đơn. Khi nhà vận chuyển trả lỗi, developer có thể viết:

```text
ERROR Shipping failed. requestBody={
  "orderRef":"ORDER-TEST-001",
  "recipientName":"Nguoi Nhan Gia Lap",
  "recipientPhone":"0900000000",
  "address":"Dia chi gia lap",
  "deliveryNote":"Noi dung gia lap"
}
```

Dòng này chứa nhiều thông tin không cần để chẩn đoán lỗi timeout. Có thể thay bằng:

```text
WARN event=shipping_dispatch_failed
     request_ref=REQ-TEST-001
     carrier_code=CARRIER_A
     error_code=CARRIER_TIMEOUT
     attempt=2
     duration_ms=3150
```

Như vậy vẫn biết **sự kiện nào xảy ra, ở đâu, trong yêu cầu nào, với lỗi gì và thử lại mấy lần**, nhưng không đưa thông tin liên hệ của người nhận vào log. Các giá trị trong ví dụ đều là **dữ liệu giả lập**, không phải log thực.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, giảm log payload gắn trực tiếp với nhiệm vụ **kiểm kê, phân loại, xác định mục đích, hạn chế thu thập và bảo vệ dữ liệu ở mọi bản sao**. Log vẫn là một tài sản dữ liệu: cần owner, nhãn phân loại, quyền truy cập, retention, đường xóa và khả năng xác minh.

> **Nguyên tắc cốt lõi:** Chẩn đoán bằng **dấu hiệu có cấu trúc và tham chiếu cần thiết**, không bằng **bản sao nguyên văn của dữ liệu nghiệp vụ** nếu không có nhu cầu đã được đánh giá và phê duyệt.

### 1.1. “Không log payload” không đồng nghĩa “không log”

Một hệ thống thiếu log cần thiết có thể không phát hiện được đăng nhập trái phép, lỗi xử lý, thay đổi quyền, gian lận hoặc sự cố hệ thống. Vì thế, mục tiêu là **giữ được khả năng quan sát hợp lý với lượng thông tin thấp nhất**, chứ không xóa mọi nhật ký để tránh rủi ro.

Ví dụ, một sự kiện thay đổi quyền quản trị có thể cần ghi `actor_ref`, `action`, `resource_ref`, thời điểm, kết quả và nguồn được kiểm soát để phục vụ audit. Nhưng không nhất thiết phải ghi token, mật khẩu, nội dung hồ sơ cá nhân hoặc toàn bộ request body.

### 1.2. Phân biệt log severity với độ nhạy

`DEBUG`, `INFO`, `WARN` và `ERROR` mô tả **mức độ sự kiện đối với logger**. Chúng không phải nhãn dữ liệu. Một dòng `INFO` có email khách hàng có thể nhạy cảm; một dòng `ERROR` chỉ chứa mã lỗi lại có thể không cần dữ liệu cá nhân.

Ngược lại, log an ninh dù không ghi tên khách hàng vẫn có thể tiết lộ account đặc quyền, topology hoặc biện pháp phòng vệ và phải được phân loại/bảo vệ theo nội dung. **Giảm payload phải dựa trên data category, threat model và mục đích**, không chỉ dựa vào log level.

## 2. Vì sao payload log trở thành rủi ro lưu trữ?

Log thường được **sao chép và lưu lâu hơn người viết code dự kiến**:

1. Ứng dụng ghi ra file hoặc stdout/stderr.
2. Agent/forwarder đọc log, có thể tạo buffer cục bộ khi mạng gián đoạn.
3. Collector nhận và parse nội dung, đôi khi giữ bản gốc trước khi redaction.
4. Search index và replica cho phép nhiều người truy vấn, export hoặc tải CSV.
5. Hệ thống archive, snapshot, backup lưu các bản cũ.
6. APM/error reporting hoặc SIEM của bên thứ ba có thể nhận dữ liệu theo cấu hình.
7. Người hỗ trợ có thể dán log vào ticket, tài liệu hoặc chat.

Nếu log chứa payload nguyên văn, một yêu cầu nghiệp vụ duy nhất có thể tạo **nhiều bản sao dữ liệu cá nhân không cần thiết** với quyền và thời hạn không giống dữ liệu nguồn. Xóa trường ở database không tự loại bỏ những bản sao ấy.

### 2.1. Các loại hậu quả

| Hậu quả | Minh họa | Biện pháp liên quan |
|---|---|---|
| **Mất tính bí mật** | Email, điện thoại, địa chỉ hoặc token xuất hiện trong index nhiều người xem | Không ghi trường thừa, phân quyền, redaction |
| **Sai mục đích** | Dữ liệu thu để giao hàng đi sang hệ observability ngoài mục đích | Field allowlist, review vendor/consumer |
| **Tăng phạm vi sự cố** | Log lưu hàng tháng chứa nhiều payload lỗi của khách | Giảm nội dung tại nguồn và retention theo mục đích |
| **Tăng chi phí xử lý yêu cầu** | Khó tìm, sửa hoặc xóa dữ liệu liên quan giữa log và archive | Data map, schema, lifecycle và metadata |
| **Tăng dung lượng và chi phí** | Raw body/stack trace lặp lại ở nhiều lần retry | Loại trường, kiểm soát event frequency/sampling |
| **Làm sai chất lượng quan sát** | Log chứa văn bản tự do, nhiều noise che mất mã lỗi cần tìm | Event schema và mã lỗi chuẩn hóa |
| **Rủi ro an ninh chủ động** | Access token hoặc signed URL bị ghi rồi bị đọc từ log | Không ghi secret, ứng cứu khi phát hiện lộ |
| **Rủi ro toàn vẹn** | Payload log tùy ý có thể chèn newline hoặc giả dạng event | Structured logging, encoding và bảo vệ pipeline |

Tác động tài chính và nghĩa vụ liên quan cần đánh giá theo **kịch bản thực**, không suy ra một khoản phạt cố định từ việc log chứa dữ liệu cá nhân. Những tổn hại tới cá nhân có thể quan trọng dù khó quy đổi ra tiền.

### 2.2. Đếm bản ghi không phản ánh đầy đủ phạm vi

Một request gửi lại ba lần có thể tạo ba log giống nhau; một log có thể chứa nhiều khách; một request ID có thể liên kết tới một người qua database. Vì vậy, khi phân tích sự cố hoặc retention không nên mặc định **số dòng log = số người bị ảnh hưởng**.

Mặt khác, chỉ xóa tên/email không bảo đảm ẩn danh: `order_ref`, `user_id`, `session_id`, IP hoặc chuỗi thời gian có thể cho phép liên kết gián tiếp. **Tham chiếu an toàn ở góc độ vận hành không đồng nghĩa dữ liệu vô danh**.

## 3. Phân loại những gì thực sự xuất hiện trong log

### 3.1. Payload, context và metadata

Một log thường có ba thành phần:

- **Event identity:** điều gì xảy ra, loại sự kiện, thời điểm, source, kết quả.
- **Diagnostic context:** request/trace reference, mã lỗi, độ trễ, số lần retry, phiên bản ứng dụng.
- **Business/security payload:** dữ liệu người dùng, body, headers, nội dung giao dịch, giá trị trường, token hoặc exception detail.

Không phải metadata nào cũng ít nhạy cảm. Địa chỉ IP, trace ID có thể liên kết người dùng, key ID, hostname hoặc thông tin hệ thống có thể thuộc dữ liệu nội bộ cần hạn quyền.

### 3.2. Bảng đánh giá nhóm trường

| Nhóm dữ liệu | Ví dụ | Hướng xử lý ban đầu |
|---|---|---|
| **Mã sự kiện ổn định** | `shipping_dispatch_failed` | Thường hữu ích, giữ theo schema |
| **Mã lỗi được kiểm soát** | `CARRIER_TIMEOUT` | Ưu tiên thay exception text tự do |
| **Metadata vận hành** | `duration_ms`, `attempt`, `app_version` | Chỉ giữ mức chi tiết cần để chẩn đoán |
| **Correlation reference** | `request_ref`, `trace_id` | Xác minh độ ngẫu nhiên, phạm vi liên kết và retention |
| **Định danh cá nhân** | Email, điện thoại, tên, địa chỉ, customer ID | Không ghi nếu có thể đạt mục đích bằng tham chiếu ít chi tiết hơn |
| **Dữ liệu giao dịch/nhạy cảm** | Thông tin thanh toán, hồ sơ riêng tư, ghi chú tự do | Không sao chép raw; xử lý theo chính sách chuyên biệt |
| **Secret và credential** | Password, API key, bearer token, cookie, signed URL | **Không log**, kiểm tra cả exception và middleware |
| **Full URL/query** | URL có token, email hoặc tham số tìm kiếm | Dùng route template hoặc path đã chuẩn hóa nếu đủ |
| **Request/response body** | JSON customer, XML đối tác, form body | Không serialize toàn bộ; chỉ ghi mã lỗi và field được phép |
| **SQL parameter** | Email trong bind variable, raw query chứa điều kiện | Tắt logging giá trị tham số không cần thiết |
| **Thông tin topology** | Internal host, role, quyền, policy chi tiết | Đánh giá mức nhạy cảm, hạn quyền và payload |
| **Stack trace/exception message** | Chuỗi lỗi nhúng body, SQL value hoặc URL | Không mặc định in nguyên toàn bộ exception |
| **Debug dump** | Object `toString()`, environment variables | Loại khỏi luồng log thông thường, không để raw secret xuất hiện |

### 3.3. Dữ liệu tự do cần lưu ý

`notes`, `message`, `comment`, `search_query`, `payload` và `error_details` có thể chứa thông tin do người dùng/đối tác đưa vào mà không có giới hạn ngữ nghĩa rõ. Một trường ghi chú giao hàng có thể vô tình chứa thông tin sức khỏe hoặc hoàn cảnh cá nhân.

Một bộ lọc chỉ dựa vào tên cột hoặc regex không đảm bảo phát hiện tất cả nội dung nhạy cảm trong văn bản tự do. **Đối với những trường này, ưu tiên không log giá trị**, chỉ log sự kiện xử lý/loại lỗi.

## 4. Bắt đầu từ câu hỏi quan sát, không từ toàn bộ object

Trước khi ghi log, hỏi **người trực vận hành muốn làm gì với dòng log**.

| Câu hỏi cần trả lời | Trường tối thiểu có thể hữu ích | Dữ liệu thường không cần |
|---|---|---|
| Có bao nhiêu request giao hàng lỗi timeout? | `event_name`, `error_code`, `carrier_code`, thời gian | Tên, số điện thoại, địa chỉ |
| Lỗi bắt đầu ở bản release nào? | `app_version`, `build_ref`, `error_code` | Raw request body |
| Request nào retry nhiều lần? | `request_ref`, `attempt`, `outcome` | Toàn bộ event payload của từng retry |
| API nào có độ trễ cao? | Route template, `duration_ms`, status class | Full URL với query string |
| Một thao tác cấp quyền có thành công? | Actor reference, action, resource reference, outcome, thời gian | Credential hoặc nội dung hồ sơ |
| Job export đã xử lý bao nhiêu dòng? | Job ID, số dòng, trạng thái, mã lỗi | Toàn bộ các dòng bị lỗi |
| DLQ tăng do loại lỗi gì? | Queue, consumer, error category, count, message ref | Bản sao nguyên message |
| Có dấu hiệu truy cập trái phép? | Account reference đủ an ninh, phương thức, result, source theo policy | Password, OTP, token nguyên văn |

**Mỗi mục tiêu quan sát là một purpose statement ở mức phù hợp.** “Để debug” là lý do quá rộng nếu nhóm chưa biết log chứa những trường nào và chúng được dùng vào việc gì.

### 4.1. Tách debug thông thường và điều tra đặc biệt

Một yêu cầu khắc phục sự cố khó có thể cần phân tích dữ liệu gốc trong một trường hợp cụ thể. Giải pháp không nhất thiết là bật raw-body logging cho **mọi request**.

Có thể thiết kế **truy xuất có quyền từ hệ thống nguồn** hoặc luồng điều tra chuyên biệt, với lý do, approval, thời hạn, logging metadata truy cập và bảo vệ bản copy. Việc điều tra vẫn phải tuân thủ mục đích và nghĩa vụ áp dụng, không dùng “incident” như quyền mặc định sao chép toàn bộ dữ liệu.

### 4.2. Giữ log đủ để phục hồi và giải trình

Giảm payload không nên làm mất **sự kiện an ninh bắt buộc**, khả năng xác định ai thay quyền, dữ liệu chứng minh một giao dịch quan trọng hoặc dấu vết cần cho điều tra. Nên xác định **những trường cần thiết cho tính toàn vẹn và khả năng giải trình** với Security/SRE/Business Owner trước khi thay đổi.

**Không dùng số byte giảm được làm thước đo duy nhất của thành công.** Log càng nhỏ nhưng không còn đủ giúp xử lý sự cố thì có thể làm tăng downtime và tổn thất.

## 5. Thiết kế structured logging bằng allowlist

**Structured logging** ghi các trường có tên và ngữ nghĩa ổn định thay vì nối nhiều object vào một chuỗi tùy ý. Nhưng structured logging **không tự an toàn**: một field `payload` chứa nguyên JSON vẫn là sao chép raw data.

### 5.1. Event schema tối thiểu

Một event chẩn đoán shipping có thể trông như sau:

```json
{
  "timestamp": "2026-11-30T09:02:00Z",
  "event_name": "shipping_dispatch_failed",
  "schema_version": 1,
  "service": "shipping-worker",
  "environment": "production",
  "request_ref": "REQ-TEST-001",
  "carrier_code": "CARRIER_A",
  "error_code": "CARRIER_TIMEOUT",
  "attempt": 2,
  "duration_ms": 3150,
  "outcome": "retry_scheduled"
}
```

Mã tham chiếu và thông số là **giá trị giả định**. `request_ref` có thể liên kết tới đơn hàng trong hệ thống nguồn và vì thế vẫn cần giới hạn quyền và retention. Schema không có `recipient_name`, `recipient_phone`, `address`, `requestBody`, `authorization` hoặc `free_text_note`.

### 5.2. Xác định field contract

| Trường | Câu hỏi / lý do | Quy tắc an toàn |
|---|---|---|
| `event_name` | Hành động/sự cố thuộc loại nào? | Danh sách event được phê duyệt, tránh tên chứa dữ liệu người dùng |
| `schema_version` | Định dạng nào được dùng? | Version khi đổi field/ngữ nghĩa |
| `request_ref` | Liên kết các bước trong một yêu cầu | Định danh có phạm vi, tránh token có thể dùng truy cập |
| `error_code` | Lỗi thuộc loại gì? | Enum/danh mục, không sao chép exception message |
| `attempt` | Lần retry nào? | Số giới hạn theo chức năng, không kèm payload |
| `duration_ms` | Độ trễ bao lâu? | Dữ liệu kỹ thuật phù hợp mục đích |
| `carrier_code` | Đối tác hoặc route nào gây lỗi? | Danh mục an toàn, không gắn thông tin người nhận |
| `result` | Thành công, thất bại, bị từ chối? | Giá trị ổn định để tổng hợp |
| `occurred_at` | Khi nào sự kiện phát sinh? | Độ chính xác đáp ứng điều tra, lưu theo policy |
| `user_ref` nếu cần | Đối tượng nào có liên quan trong log an ninh? | Review tính liên kết, quyền và nguồn ánh xạ |

Một logging contract tốt cần **allowlist rõ và có test**, thay vì “ghi mọi field trừ password”. Nếu chỉ có denylist, những trường nhạy cảm mới xuất hiện trong object có thể lọt vào log mà không ai biết.

### 5.3. Khử trùng và giới hạn số sự kiện

Có thể cần `event_id` hoặc `request_ref` để nối và khử log lặp. Nhưng tránh dùng email/điện thoại dưới dạng hash đơn giản làm key định danh lâu dài chỉ vì “để dễ join”; những giá trị ít entropy có thể dễ đối chiếu. Dùng định danh kỹ thuật có phạm vi phù hợp và kiểm soát bảng ánh xạ.

Trước khi đưa user ID vào mọi log, hỏi liệu việc tổng hợp theo **service, route, error code và thời điểm** đã đủ chưa.

## 6. Ví dụ Spring Boot / Java: từ logging raw object sang log an toàn

Ví dụ dưới đây dùng Java và SLF4J để minh họa **thiết kế trường log**. Đây là mã học tập, không phải cấu hình bảo mật hoàn chỉnh của Spring Boot.

### 6.1. Cách làm nên tránh

```java
// Tránh: toString() có thể chứa tên, điện thoại và địa chỉ.
log.error("Shipping request failed: {}", shippingRequest);

// Tránh: response body có thể chứa thông tin khách hàng/đối tác.
log.warn("Carrier response={}", carrierResponse.getBody());

// Tránh: thông báo exception có thể nhúng URL, body hoặc SQL parameters.
log.error("Unexpected shipping failure", exception);
```

Dòng thứ ba thường in **exception type, message và stack trace**. Trong nhiều trường hợp stack trace hữu ích, nhưng **message/causes/suppressed exceptions có thể chứa dữ liệu do bên ngoài cung cấp**. Không mặc định coi mọi cách log `exception` là sạch.

### 6.2. Giữ metadata an toàn và mã lỗi

```java
public final class ShippingLogEvents {

    private static final org.slf4j.Logger log =
        org.slf4j.LoggerFactory.getLogger(ShippingLogEvents.class);

    private ShippingLogEvents() {}

    public static void dispatchFailure(
            String requestRef,
            String approvedCarrierCode,
            String safeErrorCode,
            int attempt,
            long durationMs) {

        log.warn(
            "event=shipping_dispatch_failed request_ref={} carrier={} " +
            "error_code={} attempt={} duration_ms={}",
            requestRef,
            approvedCarrierCode,
            safeErrorCode,
            attempt,
            durationMs
        );
    }
}
```

Các tham số **không được phép là chuỗi tùy ý từ người dùng**. `safeErrorCode` phải xuất phát từ danh mục được kiểm soát; `approvedCarrierCode` là mã bên nhận đã xác minh; `requestRef` phải được thiết kế không chứa secret và có quyền truy cập phù hợp. Nếu không thể bảo đảm các giả định đó, cần thay bằng **giá trị từ server** hoặc ID đã được xác thực.

### 6.3. Không tạo message log từ raw exception

Một cách tiếp cận là ánh xạ lỗi kỹ thuật thành nhóm được kiểm soát:

```java
public enum DispatchErrorCode {
    CARRIER_TIMEOUT,
    CARRIER_UNAVAILABLE,
    REJECTED_BY_POLICY,
    VALIDATION_FAILURE,
    UNKNOWN_FAILURE
}

// Phân loại dựa trên loại exception nội bộ/điều kiện đã được review.
// Không đưa exception.getMessage() hoặc request body vào log.
DispatchErrorCode safeCode = classifyForLogging(exception);

ShippingLogEvents.dispatchFailure(
    requestRef,
    carrierCode,
    safeCode.name(),
    attempt,
    durationMs
);
```

`classifyForLogging` là **hàm giả định** cần được triển khai theo taxonomy, không phải API có sẵn của framework. Trong điều tra đặc biệt, có thể cần stack trace đã được xử lý và lưu tại nơi hạn quyền; việc đó phải được review về nguồn thông tin có thể lọt trong message, file path hoặc các trường bám theo exception.

### 6.4. Log theo correlation ID, không theo hồ sơ khách

Nếu ứng dụng dùng MDC để thêm context, chỉ đưa vào những giá trị đã review, chẳng hạn request ID hoặc trace ID được tạo bởi hạ tầng tin cậy. Không đặt `email`, `phone`, raw URL, bearer token hay toàn bộ `customer` vào MDC/baggage.

Chú ý **vòng đời context**: trong xử lý bất đồng bộ, thread pool hoặc reactive flows, context bị rò sang request khác có thể dẫn tới log sai nguồn. Phải kiểm tra cơ chế propagation và cleanup phù hợp framework/phiên bản, không tự tin rằng đặt MDC một lần là đủ.

### 6.5. Giới hạn request/response logging ở middleware

Một controller có thể chỉ log `request_ref`, nhưng HTTP logging interceptor, servlet filter, reverse proxy hoặc SDK lại ghi **raw body**. Kiểm tra các cấu hình:

- HTTP wire/debug logging của client và server.
- Cơ chế capture body của framework/filter.
- Access log format có full URL/query/headers hay không.
- SQL query/bind-parameter logging và ORM debug.
- Exception handler trả hoặc log chi tiết do bên ngoài cung cấp.
- APM/tracing tự thu attributes, HTTP headers hoặc error responses.

Ví dụ Spring có các cơ chế wrapper để đọc lại request body trong filter. **Không tạo wrapper/cache body chỉ để log** nếu không có mục đích được phê duyệt; việc này có thể tự tạo bản sao nhạy cảm trong memory hoặc pipeline.

## 7. Exception, stack trace và thông tin chẩn đoán

### 7.1. Vì sao exception message khó kiểm soát?

Một exception có thể do thư viện HTTP, SQL, message broker hoặc đối tác sinh ra. `getMessage()` có thể nhúng:

- URL bao gồm query string chứa thông tin riêng tư hoặc token.
- Bind parameter của câu truy vấn và giá trị form.
- Chuỗi JSON/XML lỗi hoặc body do đối tác trả về.
- Đường dẫn file có tên người dùng.
- Thông tin kết nối, hostname, account hoặc cấu hình nội bộ.

Cần xác định **loại lỗi, nơi phát sinh và thông tin chẩn đoán thật sự cần**. Không coi `exception.toString()` là phương án an toàn vì nó “chỉ là metadata kỹ thuật”.

### 7.2. Cách giữ khả năng điều tra khi không ghi raw message

- Dùng `error_code` ổn định, `event_name`, `service` và `operation`.
- Giữ `trace_id`/`request_ref` để điều phối các bước, có quyền truy xuất hệ thống nguồn khi hợp lệ.
- Ghi `duration_ms`, attempt, status, loại dependency và version.
- Tổng hợp số lần lỗi theo loại hoặc theo phiên bản.
- Nếu cần thông tin stack trace, review cách **loại phần message chứa dữ liệu không kiểm soát**, hạn quyền và retention của kho điều tra.
- Ghi rõ những chẩn đoán không thể thực hiện từ log tối thiểu, xây công cụ truy vấn có quyền thay vì bật payload đại trà.

### 7.3. Truncation không bảo đảm đã bảo vệ dữ liệu

Một phương án tưởng thuận tiện là cắt log còn 1 KB đầu. Tuy nhiên **token, email, điện thoại hoặc địa chỉ có thể nằm ngay phần đầu**, nên truncation đơn thuần không phải biện pháp ngăn rò thông tin nhạy cảm.

Nếu phải dùng truncation để giới hạn kích thước sự kiện, phải **giảm/loại nội dung nhạy cảm trước**, giới hạn ở những trường được phép và kiểm tra encoding, multiline và dữ liệu ở nhiều định dạng. Không biến phần bị cắt thành “đủ an toàn” chỉ vì ngắn.

## 8. Chọn giữa giảm field, masking, sampling, aggregation và retention

Những biện pháp này giải quyết các vấn đề khác nhau; nên ưu tiên theo thứ tự **giảm dữ liệu tại nguồn** trước khi quản lý phần còn lại.

| Biện pháp | Cơ chế | Thích hợp khi | Giới hạn |
|---|---|---|---|
| **Không tạo log trường** | Bỏ trường không cần trước khi ghi | Không có purpose chẩn đoán rõ | Có thể cần thiết kế công cụ điều tra thay thế |
| **Allowlist field** | Chỉ log danh sách đã duyệt | Event có schema ổn định | Vẫn cần xem ngữ nghĩa/giá trị field |
| **Mã lỗi chuẩn hóa** | Thay exception text bằng code | Nhiều lỗi lặp theo loại | Có thể giảm chi tiết; cần taxonomy và correlation |
| **Masking/redaction** | Che hoặc loại giá trị ở nơi phát | Một trường cần thể hiện một phần | Có thể bỏ sót biến thể; bản gốc còn ở nơi khác |
| **Tổng hợp/metrics** | Chuyển nhiều event thành số đếm/phân phối | Theo dõi tỷ lệ, độ trễ, xu hướng | Không luôn đủ để truy ngược một request cụ thể |
| **Sampling** | Chỉ lưu một phần sự kiện theo quy tắc | Event lặp số lượng lớn, đã đánh giá | Sự kiện hiếm có thể bị bỏ qua; mẫu vẫn chứa dữ liệu nếu chưa giảm field |
| **Truncation** | Giới hạn kích thước event | Ngăn event bất thường quá lớn | Không tự loại dữ liệu nhạy cảm và có thể cắt mất thông tin cần |
| **Retention ngắn hơn** | Hết hạn log sớm theo mục đích | Không cần tra cứu dài hạn | Dữ liệu vẫn phơi lộ trong thời gian còn giữ |
| **Phân tách kho log** | Stream hạn quyền hoặc audit riêng | Có mục đích, độ nhạy và retention khác | Routing sai có thể đưa dữ liệu vào kho rộng quyền |

### 8.1. Trình tự quyết định gợi ý

1. **Không log** nếu chưa có mục đích cần thiết.
2. Nếu cần, dùng **event có cấu trúc và field allowlist**.
3. Loại dữ liệu nhạy cảm hoặc thay bằng mã/trạng thái có ý nghĩa đã review.
4. Nếu còn trường phải thể hiện một phần, xem xét **masking** với bằng chứng.
5. Với số lượng lớn, cân nhắc **metrics/aggregation/sampling** dựa trên yêu cầu phát hiện sự cố.
6. Áp **quyền, mã hóa, retention, phân tách và quản lý bản sao** cho dữ liệu được giữ.

Mã hóa log at rest hữu ích nhưng **không hợp thức hóa việc ghi thêm dữ liệu thừa**, và sampling không giảm rủi ro của một event được chọn nếu nó vẫn chứa raw token.

### 8.2. Không loại bỏ audit/security event quan trọng một cách mù quáng

Những sự kiện thay đổi quyền, đăng nhập bất thường, export nhạy cảm hoặc thao tác quản trị có thể cần khả năng truy vết. Nếu giảm payload, phải bảo đảm thông tin còn đủ về **actor, action, resource, time, outcome và bối cảnh cần thiết** theo chính sách an ninh.

Không thể chỉ vì “log chứa user reference” mà xóa toàn bộ security log khi vẫn có mục đích bảo vệ và nghĩa vụ áp dụng. Cần **giới hạn và bảo vệ tham chiếu**, xác định retention phù hợp và đảm bảo tính toàn vẹn của nhật ký.

## 9. Observability: metrics, logs và traces bổ sung cho nhau

Có thể đặt mục tiêu quan sát ở nơi có mức chi tiết phù hợp thay vì cho mọi log chứa đầy đủ dữ liệu.

| Câu hỏi | Dạng thông tin phù hợp | Điều cần tránh |
|---|---|---|
| Tỷ lệ lỗi theo service/release | Metrics đếm và phân phối | Gắn email/user ID vào metric label |
| Độ trễ từng route | Histogram, route template | Full URL/query có dữ liệu riêng tư |
| Một request đi qua những service nào | Trace ID, span metadata tối thiểu | Baggage chứa raw profile hoặc token |
| Lỗi này do dependency nào? | Error code, dependency ID đã review | Raw response body của đối tác |
| Có thay đổi quyền đặc quyền không? | Audit/security event có tính toàn vẹn | Password/OTP hoặc toàn bộ hồ sơ trong event |
| Người dùng nào bị ảnh hưởng theo yêu cầu hợp lệ? | Công cụ truy xuất nghiệp vụ có quyền, correlation reference | Mở toàn bộ log cho mọi nhân viên hỗ trợ |

**Cardinality là một rủi ro riêng.** Đưa `user_id`, `order_id` hoặc giá trị tùy ý làm metric tag có thể tạo số lượng chuỗi đo lường khổng lồ, tăng chi phí và khả năng liên kết hành vi. Dùng chiều đo được kiểm soát như route template, loại lỗi, phiên bản hoặc nhóm đã review.

### 9.1. Trace baggage và span attributes

Một request trace có thể đi qua nhiều service và vendor. Nếu baggage chứa email, số điện thoại hoặc credential, thông tin đó có thể được truyền tới nhiều hop không cần dữ liệu.

Dùng trace ID hoặc correlation reference phù hợp; chỉ thêm attributes khi có purpose và đánh giá dữ liệu. Không để một library tự động capture toàn bộ request/response mà không kiểm tra phiên bản/cấu hình.

### 9.2. Sample cả thành công và thất bại?

Một hệ thống có thể giảm log thành công lặp lại bằng metrics/sampling, nhưng giữ event lỗi hoặc security event theo quy tắc riêng. Phải xác định **mục đích, mức rủi ro, khả năng phát hiện sự cố hiếm và yêu cầu audit** trước khi thay đổi.

Sampling và rate limiting không được làm mất nhật ký quan trọng cho điều tra hoặc nghĩa vụ đã được xác định. Có thể tách **audit stream** với **operational debug stream** để tránh đánh đổi không cần thiết.

## 10. Rà soát gateway, SQL, queue, DLQ và SDK bên thứ ba

### 10.1. Access log ở API gateway và reverse proxy

Các trường `method`, `route_template`, status, duration, request reference thường hữu ích. Nhưng **full URL**, query string, IP, user agent, headers và thông tin xác thực có thể mang dữ liệu cá nhân hoặc secret.

Nếu hệ thống chỉ cần biết route nào lỗi, ưu tiên `/orders/{id}/shipping` thay vì path chứa mã đơn thật và query riêng tư. Route template vẫn có thể tiết lộ thông tin hạ tầng, cần cân nhắc quyền truy cập theo ngữ cảnh.

### 10.2. ORM và SQL/bind parameter logging

Bật debug SQL có thể ghi truy vấn, giá trị bind và dữ liệu nhạy cảm vào log. Hãy phân biệt **thống kê hiệu năng truy vấn** với **nội dung giá trị người dùng**:

- Dùng query fingerprint/operation nếu phù hợp.
- Không ghi giá trị parameter nếu mục đích chỉ là đo thời gian.
- Kiểm tra slow-query log và error log của database.
- Hạn chế quyền truy cập bản phân tích hiệu năng.
- Cẩn trọng khi dùng query text để điều tra vì query có thể chứa literal.

### 10.3. Queue, retry và dead-letter queue

Một message có thể đã nằm ở broker với chính sách riêng. Việc consumer log toàn bộ payload khi lỗi sẽ tạo thêm một bản sao, thậm chí lặp nhiều lần qua retry.

Ví dụ nên ghi `message_ref`, `topic`, `consumer`, `attempt`, `error_code` và `outcome` thay vì body. Nếu cần xem message theo yêu cầu xử lý hợp lệ, dùng công cụ truy xuất có quyền và kiểm toán truy cập; không mở raw DLQ cho toàn bộ nhóm.

### 10.4. SDK observability và error-reporting

Review khả năng tự thu:

- User attributes và device identifiers.
- URL, query, headers, request/response body.
- Stack trace và exception message.
- Breadcrumb, screen/activity events, session recording.
- Attachments, screenshots hoặc file đính kèm.

Không mặc định dữ liệu là “kỹ thuật” chỉ vì do SDK tự gửi. Kiểm tra **đích, điều kiện xử lý, hợp đồng/bên nhận, vị trí lưu, retention và quyền export**, nhất là sau khi nâng cấp SDK.

### 10.5. Log nội bộ của chính collector

Một pipeline có thể redaction ở collector, nhưng **agent buffer hoặc collector error log** đã giữ raw event trước khi lọc. Cần kiểm tra thứ tự xử lý và đường lỗi của pipeline, không chỉ xem kết quả đã được index.

Nếu collector lưu một bản raw trước redaction phục vụ điều tra, bản ấy cần được xem là **tài sản riêng**, có mục đích, quyền, thời hạn, owner và kiểm chứng. Không âm thầm coi raw storage là một phần của “log đã redacted”.

## 11. Phân loại và giới hạn quyền với log đã được giảm

Giảm payload thường làm giảm mức phơi lộ, nhưng **không tự biến log thành PUBLIC**. Correlation ID, IP, account reference và thông tin an ninh có thể vẫn nhạy cảm.

### 11.1. Ma trận minh họa

| Dataset log | Nội dung | Điều cần đánh giá |
|---|---|---|
| `checkout.operational` | Error code, route template, duration, request ref | Tính liên kết của request ref, quyền người xem |
| `shipping.dispatch` | Carrier code, attempt, outcome, request ref | Khả năng nối về đơn và mối quan hệ đối tác |
| `security.audit` | Actor, action, resource ref, kết quả | Tính toàn vẹn, quyền, retention/điều tra |
| `gateway.access` | Route, IP nếu cần, trạng thái | Khả năng định danh và yêu cầu an ninh |
| `analytics.metrics` | Số đếm theo service/version | Kiểm tra nhóm nhỏ và metadata trước chia sẻ |
| `collector.error` | Lỗi xử lý log, có thể kèm payload không kiểm soát | Thứ tự redaction, quyền và lưu tạm |

Nhãn minh họa `INTERNAL`/`CONFIDENTIAL`/`RESTRICTED` phải được xác định theo chính sách thực tế, không suy từ tên stream hay log level. Nếu stream trộn dữ liệu rất nhạy cảm với metadata ít nhạy cảm, phải bảo vệ tương ứng hoặc phân tách có kiểm chứng.

### 11.2. Quyền đọc và quyền xuất là hai quyền khác nhau

Người vận hành có thể được phép **truy vấn một khoảng log giới hạn** nhưng không được tải toàn bộ index về máy cá nhân. Đối tác có thể nhận **chỉ số tổng hợp** mà không nhận raw event.

Khi xuất log cho ticket, cần dùng **trích đoạn đã xử lý và ít dữ liệu**, tránh dán payload thô vào công cụ hợp tác hoặc lưu lại thêm một bản trong tài liệu sự cố.

## 12. Log đã ghi đi qua những nơi nào?

```mermaid
flowchart LR
    A[Ứng dụng / Gateway] -->|Event theo allowlist| F[Forwarder / Agent]
    F --> C[Collector]
    C --> R[Parser / Redaction bổ sung]
    R --> I[(Search Index)]
    R --> O[(Object Archive)]
    I --> D[Dashboard theo quyền]
    I --> X[Export / Incident Ticket]
    O --> B[(Backup / Snapshot)]
    C --> V[Observability Vendor nếu được duyệt]
    F --> T[(Buffer / Retry)]
```

Đây là sơ đồ tổng quát. Hệ thống thực tế có thể thêm SIEM, message broker, replica, file rotation hoặc vùng lưu tạm. Với mỗi điểm phải biết:

- **Asset/flow ID** và người chịu trách nhiệm.
- Loại event/field có thể tồn tại; nhãn phân loại thực tế.
- Mục đích, người nhận, vùng lưu, quyền tìm kiếm/xuất.
- Có raw payload trước filter hay không.
- Retention, backup, restore và cách xử lý dữ liệu không còn cần.
- Quy trình xử lý ngoại lệ và bằng chứng kiểm chứng.

### 12.1. Đừng nhầm “log đã giảm tại ứng dụng” với “mọi bản sao an toàn”

Một thay đổi Java code bỏ `shippingRequest` khỏi câu log chỉ tác động **các dòng log phát sinh từ version đã sửa**. Những nơi khác vẫn có thể giữ payload qua middleware, collector, SDK, error reporter, log cũ hoặc bản export.

Phải kiểm tra **đầu ra thực tế ở từng hop** và review dữ liệu lịch sử riêng. Tránh hứa “đã xóa sạch log” khi chưa có bằng chứng từ archive, backup và bên nhận.

## 13. Tính dung lượng: một lợi ích phụ có thể đo được

Một lợi ích vận hành của giảm log payload là giảm dung lượng và chi phí lưu/chuyển dữ liệu. Tuy nhiên, **tối thiểu hóa không chỉ là tối ưu chi phí**; dữ liệu vẫn phải được bảo vệ theo loại, mục đích và nguy cơ.

Ví dụ hoàn toàn **giả định**:

- Hệ thống ghi **2 triệu event/ngày**.
- Mỗi event chứa raw payload khoảng **8 KB** trước khi thiết kế lại.
- Sau khi chuyển sang metadata tối thiểu, mỗi event còn khoảng **0,4 KB**.

Theo phép tính thô dùng đơn vị thập phân:

```text
Trước: 2.000.000 × 8 KB   ≈ 16 GB/ngày
Sau:   2.000.000 × 0,4 KB ≈ 0,8 GB/ngày
Chênh lệch:                ≈ 15,2 GB/ngày
Mức giảm kích thước thô:   ≈ 95%
```

Đây không phải dự báo tiết kiệm chi phí hay số liệu thực của hệ thống. Dung lượng index, replication, compression, ingestion overhead, số lần retry và retention sẽ làm kết quả thực tế khác.

**Không đánh giá thành công chỉ qua GB/ngày.** Cần chứng minh rằng khả năng xử lý sự cố còn đủ, dữ liệu nhạy cảm không bị đưa vào log và số bản sao/retention thật sự được kiểm soát.

### 13.1. Chỉ số giám sát sau thay đổi

| Chỉ số | Ý nghĩa | Lưu ý |
|---|---|---|
| Bytes/event theo loại | Phát hiện event payload phình to | Không tự suy có/không có dữ liệu cá nhân |
| Tỷ lệ event đúng schema | Độ bao phủ allowlist và event contract | Schema có thể chứa field sai mục đích |
| Số finding raw body/secret | Phát hiện lỗi nguy hiểm | Không lưu lại secret trong báo cáo kiểm tra |
| Số source chưa review | Bề mặt phát log không rõ | Ưu tiên middleware, SDK và vendor |
| Retention compliance | Log/index/archive có hết hạn đúng | Kiểm tra ngoại lệ và bản sao |
| Tỷ lệ sự cố chẩn đoán được | Log còn đủ giúp xử lý lỗi | Không hy sinh audit/diagnostic vì giảm dung lượng |
| Quyền export/log access | Phạm vi truy cập có kiểm soát | Đo theo người/role có thẩm quyền |
| Số log event có ID liên kết cá nhân | Mức lan truyền của định danh | Không dùng chính metric này để nhân bản ID |

## 14. Retention và xóa: xử lý phần log vẫn cần giữ

Giảm payload không thay thế **retention policy**. Dòng log chứa mã tham chiếu liên kết đến khách hàng có thể vẫn là dữ liệu cần phân loại và quản trị. Log security/audit có thể cần thời hạn khác operational debug log.

### 14.1. Metadata vòng đời

Một chính sách nên ghi:

| Thuộc tính | Câu hỏi |
|---|---|
| `log_asset_id`, `source_service` | Đây là stream/index nào, do ai phát? |
| `purpose_id` | Để debug, an ninh, audit hay đo lường? |
| `classification` | Có thể chứa loại dữ liệu nào và mức bảo vệ nào? |
| `allowed_fields` | Schema/đường log được phê duyệt gồm những field gì? |
| `retention_trigger` | Hạn được tính từ thời điểm event hay ingestion? |
| `retention_period` | Giữ bao lâu theo mục đích và nghĩa vụ được phê duyệt? |
| `downstream_assets` | Buffer, index, archive, backup, vendor, export ở đâu? |
| `deletion_path` | Job hết hạn/xóa, điều kiện ngoại lệ, status và owner? |
| `restore_rules` | Nếu phục hồi snapshot cũ, xử lý dữ liệu đã hết hạn thế nào? |
| `verification` | Bằng chứng thực thi và finding còn mở? |

Không có số ngày cố định áp dụng cho **mọi loại log**. Phải căn cứ mục đích, an ninh, vận hành, hợp đồng và nghĩa vụ áp dụng. Đối với log có dữ liệu cá nhân, cần xem cả quyền và yêu cầu hợp lệ của chủ thể dữ liệu theo quy trình tương ứng.

### 14.2. Kiểm soát archive, backup và restore

Backup có thể cần thiết để phục hồi nhưng cũng là bản sao có thể chứa raw payload lịch sử. Nếu dữ liệu đã hết hạn hoặc có yêu cầu xóa hợp lệ được xử lý ở index, **khôi phục backup cũ** có thể làm nó xuất hiện trở lại.

Cần xác định rõ khả năng xóa, ngoại lệ giữ, quyền restore, thời hạn và cách tái áp dụng trạng thái xóa/hết hạn sau phục hồi. Với bản sao bất biến hoặc backup không hỗ trợ xóa từng record ngay, không tuyên bố đã xóa mọi nơi khi chưa kiểm tra điều kiện, giới hạn kỹ thuật và nghĩa vụ.

### 14.3. Audit log cần tính toàn vẹn

Việc giảm payload của audit log vẫn phải bảo toàn sự kiện quan trọng. Có thể cần kiểm soát sửa đổi, đồng bộ thời gian, nguồn phát tin cậy, phân quyền và bằng chứng retention. Giảm dữ liệu không đồng nghĩa cho phép người quản trị tự ý xóa lịch sử thay đổi quyền.

Không sao chép **toàn bộ hồ sơ trước/sau cập nhật** chỉ để chứng minh một thao tác đã diễn ra nếu actor, action, object reference, kết quả và những trường thay đổi tối thiểu đáp ứng mục đích.

## 15. Khi phát hiện log đã chứa payload nhạy cảm

### 15.1. Quy trình xử lý

```mermaid
flowchart TD
    D[Phát hiện raw payload trong log] --> S[Ngăn phát sinh thêm tại source]
    S --> I[Kiểm kê agent, collector, index, archive, vendor, export]
    I --> A[Đánh giá nội dung, quyền, thời gian, phạm vi]
    A --> R{Có credential hoặc khả năng lạm dụng?}
    R -->|Có| C[Ứng cứu và xử lý secret theo chính sách]
    R -->|Chưa rõ/Không| V[Đánh giá tác động và nghĩa vụ liên quan]
    C --> V
    V --> L[Giảm/loại log lịch sử theo policy và ngoại lệ]
    L --> T[Test source, middleware, retry và downstream]
    T --> F[Đóng finding có owner và bằng chứng]
```

Các bước cần được điều chỉnh theo quy trình incident response của tổ chức. Việc phát hiện một log chứa personal data **không tự chứng minh đã có xâm nhập hoặc tiết lộ ra ngoài**, nhưng là tín hiệu cần rà soát, nhất là khi quyền đọc rộng hoặc đã có export.

### 15.2. Trường hợp token hoặc secret đã bị log

Nếu một access token còn hiệu lực bị ghi log, ưu tiên ngăn tiếp tục ghi và **đánh giá phạm vi truy cập/khả năng cần thu hồi hoặc rotation** theo quy trình an ninh. Không dán lại token trong ticket, email hoặc bảng kiểm. Mã hóa log at rest không loại bỏ nguy cơ khi có người hoặc service hợp lệ có quyền đọc log.

Không đưa một chuỗi token thực vào test nhằm “chứng minh filter bắt được”. Dùng **giá trị giả/canary an toàn** trong môi trường có quyền phù hợp.

### 15.3. Trường hợp log lịch sử có dữ liệu cá nhân

Nhóm có thẩm quyền cần xác định: dữ liệu nào, bao nhiêu bản sao, trong khoảng nào, ai có quyền, có bị truy cập/xuất không, có yêu cầu pháp lý/hợp đồng hoặc xử lý theo yêu cầu người dùng không.

Sau đó triển khai xử lý hợp lý cho index, archive, export, vendor và backup theo policy. Sửa code chỉ có tác dụng **từ lúc thay đổi được triển khai**, không giải quyết bản ghi đã có.

## 16. Thiết kế metadata cho chính sách giảm log payload

Một record liên kết inventory và logging contract giúp quản trị thay đổi và kiểm chứng:

```yaml
log_asset_id: logs.shipping.dispatch
asset_type: operational_log_stream
service: shipping-worker
environment: production
purpose_id: P-SHIPPING-TROUBLESHOOTING

schema:
  version: 2
  event_names:
    - shipping_dispatch_failed
    - shipping_dispatch_succeeded
  allowlisted_fields:
    - timestamp
    - event_name
    - schema_version
    - service
    - request_ref
    - carrier_code
    - error_code
    - attempt
    - duration_ms
    - outcome
  prohibited_raw_fields:
    - recipient_name
    - recipient_phone
    - delivery_address
    - delivery_note
    - request_body
    - response_body
    - authorization_header
    - session_cookie
    - exception_message_unreviewed

data_categories:
  - operational_metadata
  - potentially_linkable_reference
classification_reference: organization-data-policy
access_policy: shipping-operations-log-access
retention_reference: shipping-operations-log-lifecycle

producers:
  - shipping-worker-app
  - shipping-client-interceptor
downstream_assets:
  - collector.shipping
  - search.shipping
  - archive.shipping
  - vendor.observability.shipping

business_owner: logistics-operations
technical_owner: platform-observability
security_reviewer: data-security
verification_state: pending_end_to_end_test

review_triggers:
  - new_field
  - new_error_formatter
  - http_logging_change
  - sdk_upgrade
  - new_consumer
  - retention_change
```

YAML này là **metadata minh họa**, không phải cấu hình đã kích hoạt filter hoặc quyền. `prohibited_raw_fields` hỗ trợ kiểm tra nhưng **không đủ nếu event có field tự do như `message`**; cần cả field allowlist, đánh giá giá trị và test pipeline thật.

### 16.1. Bằng chứng nào nên lưu?

- Logging contract/schema, owner và purpose.
- Diff code/logger/interceptor hoặc cấu hình SDK.
- Kết quả test luồng bình thường, lỗi, retry, timeout và DLQ.
- Kết quả kiểm tra collector/index/archive có field đúng và không giữ raw trước filter.
- Kiểm tra ACL trên search, download/export và vendor.
- Report lifecycle/retention, ngoại lệ và kiểm tra restore.
- Những nơi vẫn chưa kiểm chứng và kế hoạch xử lý.

Không tạo một “bản bằng chứng” gồm hàng trăm log khách hàng thật. Nên dùng **event giả lập và kết quả test**, cùng mã tham chiếu bảo mật khi cần kiểm tra production.

## 17. Bài thực hành: giảm log payload của hệ thống checkout

**Tình huống:** Nền tảng bán hàng có `checkout-api`, `payment-adapter`, `shipping-worker`, API gateway, queue, collector và vendor APM. Khi checkout thất bại, một số service ghi nguyên `CheckoutRequest`; gateway lưu full URL/query; payment adapter in response body; worker đưa toàn bộ payload vào DLQ log. Hệ thống còn giữ log ở search index, archive và backup.

### 17.1. Yêu cầu

1. Viết **purpose statement** cho operational logging của checkout; phân biệt với security audit, analytics và lưu trữ hồ sơ giao dịch.
2. Liệt kê **ít nhất mười nguồn hoặc nơi giữ log/bản sao**, gồm interceptor, stdout, forwarder buffer, collector, index, archive, backup, vendor và export.
3. Từ danh sách dữ liệu `email`, `recipient_phone`, `address`, `order_ref`, `error_code`, `trace_id`, `payment_token`, `duration_ms`, `full_url`, `retry_count`, quyết định **giữ/đánh giá thêm/không log** và giải thích.
4. Thiết kế **hai event JSON giả lập**: một cho checkout timeout, một cho shipping retry; chỉ dùng field allowlist.
5. Sửa ví dụ `log.error("Request failed {}", request)` thành logging theo mã lỗi; nêu điểm phải kiểm tra trong exception handler và HTTP interceptor.
6. Lập data map từ service tới collector, index, archive, vendor, log export và backup; đánh dấu nơi có thể giữ raw event trước redaction.
7. Đề xuất phân tách operational log và security audit, để không mất bằng chứng quan trọng khi giảm số event.
8. Trình bày plan xử lý **log cũ đã chứa raw payload** mà không chép dữ liệu thật vào ticket.
9. Đề xuất retention riêng theo mục đích, kiểm soát quyền và cách xử lý bản sao/restore.
10. Nêu **ít nhất tám test case** cho normal/error/retry/timeout, header/query, SDK/trace, DLQ, export, retention và staging.

### 17.2. Gợi ý lời giải

**Purpose statement mẫu:** “Ghi các sự kiện kỹ thuật tối thiểu để phát hiện lỗi checkout, xác định thành phần chịu lỗi, liên kết request phục vụ điều tra và theo dõi độ trễ; không sử dụng log này làm hồ sơ đầy đủ về khách hàng hoặc đơn hàng.”

**Ma trận trường:**

| Trường | Đề xuất ban đầu | Lý do |
|---|---|---|
| `email`, `recipient_phone`, `address` | Không log | Không cần cho tỷ lệ lỗi hoặc timeout |
| `payment_token` | Không log | Bí mật/thông tin truy cập có rủi ro nghiêm trọng |
| `full_url` | Không log nguyên văn | Dùng route template đã kiểm tra nếu cần |
| `order_ref` | Cần đánh giá | Có thể liên kết cá nhân; dùng request ref nếu đáp ứng mục đích |
| `trace_id` | Có thể giữ có kiểm soát | Phục vụ correlation; giới hạn quyền và retention |
| `error_code` | Giữ | Danh mục lỗi ổn định, không mang message tự do |
| `duration_ms` | Giữ khi phục vụ SLO/điều tra | Metadata vận hành |
| `retry_count` | Giữ khi cần | Phân biệt lỗi lặp và tiến trình xử lý |

**Event mẫu:**

```json
{
  "event_name": "checkout_failed",
  "schema_version": 1,
  "trace_id": "TRACE-TEST-01",
  "route": "/checkout",
  "error_code": "DEPENDENCY_TIMEOUT",
  "duration_ms": 3100,
  "outcome": "failed"
}
```

```json
{
  "event_name": "shipping_retry_scheduled",
  "schema_version": 1,
  "request_ref": "REQ-TEST-045",
  "carrier_code": "CARRIER_A",
  "error_code": "CARRIER_TIMEOUT",
  "attempt": 3,
  "outcome": "retry_scheduled"
}
```

Hai event dùng **ID và mã giả định**. Nếu trace/request ID liên kết được với hồ sơ cá nhân, chúng vẫn cần quản lý như metadata có thể nhạy cảm. Không coi việc bỏ tên/email là đủ để tuyên bố toàn bộ log đã ẩn danh.

### 17.3. Các test quan trọng

| Test | Đầu vào/đường xử lý | Kết quả mong đợi |
|---|---|---|
| Checkout thành công | Request thử với dữ liệu giả lập | Không có raw customer object trong log |
| Payment timeout | Exception có message chứa marker giả | Chỉ có mã lỗi và metadata cần; không lộ message |
| Shipping retry | Cùng event bị thử lại nhiều lần | Không ghi lại body mỗi lần; attempt/correlation rõ |
| Gateway full URL | Query có marker nhạy cảm giả | Dùng route template hoặc lọc query theo policy |
| Auth header | Header chứa token thử không có hiệu lực | Không thấy token ở app/gateway/collector |
| SQL/ORM debug | Bind parameter mang marker giả | Không ghi giá trị parameter nhạy cảm |
| DLQ/collector | Message lỗi vào retry/collector | Không có raw copy ngoài stream được phê duyệt |
| APM/trace | Exception và attributes | SDK không capture field ngoài contract |
| Log export | Người dùng chỉ có quyền đọc dashboard | Không tự có quyền tải raw log hàng loạt |
| Retention/restore | Hết hạn và phục hồi archive | Policy/lifecycle được áp lại theo thiết kế |
| Staging | Fixture QA | Không cần production dump; marker test không trùng dữ liệu thật |

Khi dùng marker thử, phải sử dụng **chuỗi giả và môi trường được phép**; không phát tán dữ liệu thật để kiểm tra detector. Cần xác minh cả upstream/raw buffer và downstream/vendor nếu có, không chỉ trang dashboard.

### 17.4. Tiêu chí tự chấm

Bài làm đạt nếu:

- Mục đích logging rõ và trường giữ lại đủ để điều tra phù hợp.
- Không nhầm việc in ít ký tự hơn với việc đã loại dữ liệu nhạy cảm.
- Có field allowlist, mã lỗi chuẩn hóa, owner, nhãn và quy tắc fallback.
- Không bỏ qua gateway, interceptor, SQL, SDK, retry, DLQ, collector và bản sao cũ.
- Xác định cách giữ audit/security event quan trọng mà không ghi nguyên payload.
- Có plan kiểm thử, retention/deletion và bằng chứng kiểm tra ở nhiều hop.

## 18. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm? | Hướng cải thiện |
|---|---|---|
| “Chỉ cần đổi `DEBUG` thành `INFO`.” | INFO vẫn có thể chứa dữ liệu khách hoặc token | Review nội dung từng event, không chỉ level |
| “Log payload có mã hóa ổ đĩa nên cứ ghi mọi thứ.” | Người có quyền đọc vẫn xem được; bản sao còn ở nơi khác | Giảm tại nguồn, sau đó mã hóa và hạn quyền |
| “Cắt 500 ký tự đầu là an toàn.” | Dữ liệu nhạy cảm có thể nằm ngay đầu | Loại/redact trước khi giới hạn kích thước |
| “Regex sẽ loại mọi dữ liệu cá nhân.” | Sai biến thể, free text và encoded value | Allowlist, tránh raw message, test ngữ cảnh |
| “Bỏ email nhưng log hash(email) là vô danh.” | Có thể bị đối chiếu/track dài hạn | Dùng reference cần thiết, quản lý khả năng liên kết |
| “Structured JSON luôn an toàn.” | Field `payload`/`message` vẫn có raw content | Contract và kiểm tra giá trị thực |
| “Log stack trace luôn chỉ là kỹ thuật.” | Message, cause và parameter có thể chứa dữ liệu | Error taxonomy, log policy theo nguồn |
| “Chỉ sửa code ứng dụng là đủ.” | Gateway, SDK, SQL, collector có thể còn raw payload | Kiểm kê tất cả producer và hop |
| “Sampling thay thế redaction.” | Event còn được lưu vẫn có thể lộ dữ liệu | Loại field trước, sampling để giảm số lượng |
| “Giảm tối đa là tắt audit log.” | Mất khả năng điều tra và tính toàn vẹn | Tách audit event tối thiểu, bảo vệ đúng mức |
| “Trace ID không liên kết được người dùng.” | Có thể join với bảng session/order | Đánh giá gián tiếp và giữ có giới hạn |
| “Sửa logger đã xóa dữ liệu cũ.” | Index, archive, backup, vendor/export vẫn có | Quy trình xử lý historical copies |
| “Log ở staging không cần review.” | Dữ liệu production có thể được sao chép sang | Synthetic data và policy theo môi trường |
| “Retention càng ngắn càng luôn đúng.” | Có thể không đủ cho an ninh/khôi phục/nghĩa vụ | Retention theo purpose/risk/quy định |
| “Metric càng nhiều tag càng tốt.” | Cardinality cao, có thể tạo theo dõi cá nhân | Chỉ dùng chiều đo được duyệt |
| “Có badge phân loại là log được bảo vệ.” | Không chặn API truy vấn/export sai quyền | Thực thi IAM, audit, retention và test |

## 19. Checklist triển khai giảm log payload

- [ ] Có purpose rõ cho operational, security, audit và analytics logs.
- [ ] Đã kiểm kê application, gateway, ORM, interceptor, queue/DLQ, tracing/APM, collector, vendor và export.
- [ ] Đã phân biệt metadata cần chẩn đoán với raw request/response và dữ liệu nghiệp vụ.
- [ ] Event schema dùng field allowlist và error code ổn định, tránh serialize object tự do.
- [ ] Không log password, token, session cookie, signed URL, khóa hoặc header xác thực.
- [ ] Đã rà soát email, điện thoại, địa chỉ, IP, ID gián tiếp và văn bản tự do.
- [ ] Correlation/trace ID được thiết kế không chứa secret và quản trị khả năng liên kết.
- [ ] Middleware, exception handler, SDK, SQL và log collector có cùng quy tắc giảm dữ liệu.
- [ ] Có biện pháp tránh raw body xuất hiện trong retry, DLQ và error reporting.
- [ ] Đã phân biệt giảm field với masking, aggregation, sampling và truncation.
- [ ] Security/audit event quan trọng vẫn đủ actor/action/resource/time/outcome theo policy.
- [ ] Có kiểm thử happy path, error path, timeout, retry, version upgrade và cấu hình production.
- [ ] Log được phân loại theo nội dung, người dùng có quyền truy vấn/export được giới hạn.
- [ ] Data map bao phủ buffer, replica, index, archive, backup, export, vendor và test.
- [ ] Retention, deletion path, ngoại lệ và restore được xác định theo từng asset.
- [ ] Việc sửa nguồn phát log đi kèm rà soát payload lịch sử đã được sao chép.
- [ ] Sử dụng dữ liệu kiểm thử tổng hợp/marker giả, không dùng secret hoặc hồ sơ thật làm bằng chứng.
- [ ] Có owner, policy version, schema version, quyết định review và kết quả kiểm chứng.
- [ ] Đã đo cả dung lượng log **và** khả năng chẩn đoán sự cố sau thay đổi.

**Ghi nhớ:** **Giảm log payload là không biến hệ thống quan sát thành một kho sao chép dữ liệu nghiệp vụ.** Bắt đầu từ mục đích chẩn đoán, chỉ ghi **event và metadata đủ cần thiết**, không đưa raw payload hoặc secret vào log, rồi kiểm soát các bản còn giữ bằng **phân loại, quyền, mã hóa phù hợp, retention và quy trình xóa**. Cần kiểm tra toàn bộ đường từ **ứng dụng, middleware, SDK, collector, index, archive, backup đến vendor và môi trường kiểm thử**, đồng thời giữ khả năng điều tra và tính toàn vẹn của những log thật sự cần thiết.
