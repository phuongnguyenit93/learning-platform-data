# Privacy trong log và telemetry

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện các rủi ro quyền riêng tư do **logs, metrics, traces, events và security audit** tạo ra, kể cả khi dữ liệu chính của ứng dụng đã được bảo vệ.
2. Phân loại dữ liệu telemetry, thiết kế hợp đồng trường dữ liệu và giảm thiểu dữ liệu ngay tại nơi phát sinh theo nguyên tắc **privacy by design** và **secure by default**.
3. Chọn đúng kỹ thuật lọc, ẩn, tổng hợp, bút danh hóa hoặc loại bỏ dữ liệu, hiểu giới hạn của hashing và masking.
4. Thiết kế pipeline telemetry có phân quyền tối thiểu, kiểm soát ranh giới tin cậy, thời hạn lưu, bảo vệ vận chuyển và khả năng kiểm toán truy cập.
5. Kiểm thử hành vi an toàn khi xảy ra lỗi, khi tăng mức debug, khi dữ liệu truyền qua nhiều dịch vụ hoặc nhà cung cấp quan sát bên ngoài.

## 1. Vì sao log và telemetry có thể làm lộ dữ liệu?

Một ứng dụng thương mại điện tử mã hóa cơ sở dữ liệu khách hàng, giới hạn quyền đọc và không đưa thông tin thẻ vào response. Nhưng khi lỗi thanh toán xảy ra, một middleware ghi nguyên đường dẫn HTTP:

```text
GET /v1/users/nguyen@example.com/orders?access_token=SECRET&address=...
```

Nếu bản ghi này đi đến collector, hệ thống tìm kiếm log, dashboard và ứng dụng gửi cảnh báo, dữ liệu nhạy cảm đã đi qua **nhiều bản sao và nhiều nhóm người**. Thông tin có thể tiếp tục nằm trong backup hoặc hệ thống của bên thứ ba dù ứng dụng gốc đã xóa.

**Privacy trong log và telemetry** nghĩa là thiết kế hệ thống thu thập, truyền, lưu, truy vấn và chia sẻ tín hiệu vận hành theo đúng nhu cầu quan sát, đồng thời tránh ghi nhận hoặc tiết lộ thông tin của cá nhân ngoài mục đích đã xác định. Điểm quan trọng là quyền riêng tư phải được bảo vệ **ngay từ cấu trúc tín hiệu và điểm phát sinh**, thay vì chỉ dùng công cụ xóa dữ liệu sau khi đã thu thập.

Trong module `SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`, nội dung này gắn trực tiếp với những nguyên tắc thiết kế an toàn: **đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ hệ thống**, xác định ranh giới tin cậy, giảm bề mặt tấn công và đánh giá quyết định kiến trúc trước triển khai.

### 1.1. Các loại dữ liệu quan sát và mục đích hợp lý

| Nguồn | Giá trị vận hành | Rủi ro điển hình |
| --- | --- | --- |
| **Metrics** | Thống kê tỉ lệ lỗi, tốc độ, tải, độ trễ | Nhãn `user_id`, email, URL thô làm lộ danh tính và gây cardinality cao |
| **Structured logs** | Giải thích sự kiện, trạng thái, quyết định | In request body, exception, header, token, địa chỉ, số tài khoản |
| **Distributed traces** | Liên kết những chặng của một giao dịch | Span attributes, baggage, query string hoặc peer metadata chứa thông tin cá nhân |
| **Application events** | Đo diễn tiến nghiệp vụ, tìm lỗi xử lý | Event payload sao chép đối tượng khách hàng không cần thiết |
| **Security audit** | Truy vết quyết định bảo mật, trách nhiệm và thay đổi quyền | Hồ sơ truy cập nhạy cảm; quyền xem audit quá rộng; retention không phù hợp |
| **Crash dump / profiling** | Phân tích lỗi khó tái hiện và tài nguyên | Bộ nhớ, local variables, stack, dữ liệu trong heap có thể chứa bí mật |
| **Alerts và incident notes** | Thông báo sự cố cho người cần hành động | Nội dung alert, screenshot, ticket và chat phát tán thêm dữ liệu nhạy cảm |

“Không lưu vào database nghiệp vụ” không có nghĩa là dữ liệu không được lưu ở nơi khác. Log store, tracing backend, hệ thống APM, data warehouse, SIEM, kênh chat và ticket đều thuộc **bản đồ luồng dữ liệu** cần được xem xét.

### 1.2. Phân biệt telemetry vận hành và audit bắt buộc

Telemetry phục vụ phân tích hiệu năng hoặc debug thường có thể lấy mẫu, tổng hợp và xóa theo thời hạn ngắn. **Security audit** có thể cần tính toàn vẹn, độ đầy đủ và thời hạn lưu theo chính sách khác. Tuy vậy, yêu cầu audit không cho phép ghi mọi giá trị nhạy cảm một cách vô hạn định.

Ví dụ: sự kiện `access.denied` cần thông tin về thời điểm, hệ thống, policy ID, quyết định và một tham chiếu đối tượng đủ để điều tra. Nó thường **không cần** mật khẩu vừa nhập, toàn bộ tài liệu bị từ chối hoặc access token. Audit nên có hợp đồng dữ liệu, kho lưu và quyền truy cập riêng với log debug.

## 2. Bắt đầu từ mục đích, phân loại và giới hạn dữ liệu

Trước khi thêm một field vào telemetry, hãy hỏi:

1. **Cần trả lời câu hỏi vận hành hay an ninh nào?**
2. **Có cách ít tiết lộ hơn để trả lời không?** Ví dụ, dùng nhóm mã trạng thái thay vì nguyên response; dùng route template thay vì URL thô.
3. **Ai cần nhìn thấy trường này, trong bao lâu và ở độ chi tiết nào?**
4. **Nếu trường bị sao chép sang log, trace, alert và dịch vụ bên thứ ba, hậu quả là gì?**
5. **Khi không thể ghi trường đó, ứng dụng có thể hoạt động an toàn không?**

### 2.1. Ma trận phân loại trường dữ liệu

| Nhóm | Ví dụ | Quyết định thiết kế mặc định |
| --- | --- | --- |
| Dữ liệu kỹ thuật ít nhạy cảm | `service`, `environment`, mã kết quả đã chuẩn hóa, `duration_ms` | Có thể thu thập theo schema giới hạn; vẫn kiểm soát nơi lưu và quyền truy cập |
| Định danh liên kết | `trace_id`, `span_id`, operation ID, session reference nội bộ | Cho phép khi cần correlation; tránh dùng như danh tính tin cậy và hạn chế thời hạn truy vấn |
| Dữ liệu có thể nhận diện cá nhân | Email, số điện thoại, địa chỉ IP, tên người dùng, device ID, location chi tiết | Tránh lưu; nếu thực sự cần, đánh giá mục đích, bút danh hóa và phân quyền |
| Nội dung người dùng | Request body, chat text, tệp tải lên, tiêu đề tài liệu, nội dung tìm kiếm | Không thu mặc định; chỉ dùng hình thức đã loại dữ liệu nhạy cảm cho mục đích được phê duyệt |
| Bí mật và dữ liệu xác thực | Mật khẩu, API key, refresh/access token, cookie, private key, OTP | **Không ghi** vào log/trace/metric/alert; loại bỏ ngay tại nguồn |
| Dữ liệu nhạy cảm đặc thù | Thông tin sức khỏe, giao dịch tài chính, định danh nhà nước, dữ liệu trẻ em | Hạn chế tối đa; quy trình đánh giá và kiểm soát chặt theo ngữ cảnh, quy định áp dụng |

Phân loại theo **ngữ nghĩa và hoàn cảnh**, không chỉ theo tên field. Chuỗi `status=positive` có thể vô hại trong một bài kiểm thử nhưng mang nội dung cực kỳ nhạy cảm khi là kết quả xét nghiệm. Giá trị hash hay ID ngẫu nhiên cũng có thể trở thành dữ liệu cá nhân khi cho phép liên kết lâu dài đến một người.

### 2.2. Data minimization và purpose limitation

**Giảm thiểu dữ liệu**: chỉ lấy những trường cần cho câu hỏi quan sát. **Giới hạn mục đích**: không tự mở rộng telemetry được thu cho chẩn đoán lỗi thành nguồn dữ liệu quảng cáo, chấm điểm người dùng hoặc huấn luyện mô hình.

Ví dụ với trang mua hàng, mục tiêu “phát hiện checkout chậm” cần `route=/checkout`, độ trễ, loại lỗi, vùng và thời điểm. Không cần email khách hàng, giỏ hàng đầy đủ hoặc token thanh toán.

Khi cần phân tích trải nghiệm theo nhóm, ưu tiên **số liệu tổng hợp** trước dữ liệu từng cá nhân. Đồng thời thiết kế ngưỡng nhóm nhỏ để giảm khả năng suy ra hành vi của một người từ các lát cắt quá hẹp.

## 3. Thiết kế hợp đồng log riêng tư ngay tại nguồn

### 3.1. Thay ghi tự do bằng sự kiện có schema

Một lời gọi như `logger.error("checkout failed", request)` rất dễ khiến toàn bộ request, headers hoặc body bị đưa vào log. Thay vào đó, mỗi loại sự kiện cần định nghĩa trường được phép, kiểu dữ liệu, giới hạn độ dài và vòng đời.

**Ví dụ không phù hợp:**

```json
{
  "level": "ERROR",
  "url": "/checkout?customer_email=mai@example.com&token=SECRET",
  "request_body": {"name": "Mai", "card_number": "4111..."},
  "authorization": "Bearer SECRET",
  "exception": "Payment rejected for mai@example.com"
}
```

**Ví dụ đã giới hạn dữ liệu:**

```json
{
  "timestamp": "2026-12-03T08:15:30Z",
  "level": "ERROR",
  "service": "checkout-api",
  "environment": "prod",
  "operation": "checkout.submit",
  "route": "/checkout",
  "event": "payment.attempt_failed",
  "error_code": "PROVIDER_TIMEOUT",
  "status_class": "5xx",
  "duration_ms": 2047,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "attempt": 2
}
```

Các giá trị là dữ liệu minh họa. Log thứ hai vẫn cần phân quyền và retention: `trace_id` có thể dẫn đến nhiều dữ liệu liên quan nếu người đọc được quyền truy vấn xuyên dịch vụ.

### 3.2. Hợp đồng field với quy tắc xử lý

| Field cần quan sát | Cách lưu an toàn | Trường nên tránh |
| --- | --- | --- |
| Endpoint lỗi | Route template `/users/{id}/orders` | URL nguyên văn, query string |
| Kết quả xác thực | Reason code `BAD_CREDENTIALS` hoặc `POLICY_DENIED` | Mật khẩu, giá trị credential, token |
| Lỗi ứng dụng | Mã lỗi ổn định và exception type đã phân loại | `exception.message` chứa dữ liệu người dùng, stack có biến bí mật |
| Kết quả gọi đối tác | Dependency alias, status class, duration | API key, URL có token, toàn bộ response body |
| Đơn hàng thất bại | Operation reference ngẫu nhiên có giới hạn truy cập | Tên khách hàng, địa chỉ, số điện thoại, danh sách món hàng |
| Quyết định authorization | Policy ID/version, `allow`/`deny`, resource class | Nguyên tài liệu, attribute nhạy cảm dùng trong chính sách |

**Không tin rằng framework sẽ tự làm sạch dữ liệu.** Proxy có thể ghi request line, middleware có thể serialize cả exception, ORM có thể log bind parameters và APM auto-instrumentation có thể thu URL hoặc database statements. Mỗi điểm phát sinh cần được kiểm tra.

### 3.3. Pseudocode: logger theo allowlist

```text
function emit_checkout_failure(context, error):
    safe_event = {
        "service": "checkout-api",
        "operation": "checkout.submit",
        "route": "/checkout",
        "event": "payment.attempt_failed",
        "error_code": map_to_approved_error_code(error),
        "duration_ms": bounded_duration(context.duration),
        "trace_id": validate_trace_id(context.trace_id),
        "attempt": bounded_integer(context.attempt)
    }

    # Chỉ chấp nhận các field đã khai báo, không merge request hoặc error thô.
    validate_schema_and_lengths(safe_event)
    telemetry.emit(safe_event)
```

Với cách này, event không thể vô tình kế thừa `request.body`, cookie hoặc query string qua một phép spread/merge đối tượng. `map_to_approved_error_code` phải trả giá trị trong danh sách định nghĩa trước; không truyền thẳng exception message tự do vào field này.

Ở HTTP middleware, phải **chuẩn hóa route trước khi ghi**; chuỗi `/users/{id}` an toàn hơn `/users/123456`. Với truy vấn database, ghi operation loại `SELECT`/`UPDATE` hoặc statement fingerprint đã kiểm soát, không ghi nguyên câu SQL chứa tham số nhạy cảm.

## 4. Metrics và traces: nơi thông tin cá nhân dễ bị bỏ quên

### 4.1. Metrics: label có thể tiết lộ danh tính

Hệ thống metrics thường tạo chuỗi theo tổ hợp tất cả nhãn. Nếu một counter có nhãn `email` hoặc `user_id`, có thể xảy ra cả **rò rỉ danh tính** lẫn **bùng nổ cardinality**, làm tăng chi phí và nguy cơ suy giảm khả năng giám sát.

**Tránh:**

```text
http_requests_total{email="mai@example.com", path="/users/maix/orders/721", status="500"} 1
```

**Nên dùng:**

```text
http_requests_total{service="orders", route="/users/{id}/orders", status_class="5xx", region="ap-southeast-1"} 1
```

Không dùng `trace_id`, `session_id` hoặc mã yêu cầu làm label metric. Khi cần xem sự cố theo một giao dịch, dùng log/trace với quyền truy cập phù hợp. Ngay cả nhãn có số lượng giá trị nhỏ cũng cần được cân nhắc nếu kết hợp các nhãn có thể suy ra một cá nhân duy nhất.

### 4.2. Traces: không để context trở thành kênh truyền dữ liệu riêng tư

Distributed tracing giúp nối các chặng HTTP, queue và worker, nhưng các span có thể chứa thông tin nhạy cảm từ:

- `http.url` hoặc query parameters; endpoint có ID người dùng trong path.
- `db.statement` chứa điều kiện WHERE, tham số hay dữ liệu trong câu SQL.
- `exception.message`, stacktrace hoặc response body do instrumentation tự thu.
- Message headers, baggage hoặc custom span attributes được truyền sang dịch vụ khác.
- Tên operation được ghép từ email, tenant, tên tệp hoặc giá trị nhập tự do.

Nên chọn tên span và thuộc tính có giới hạn giá trị: `HTTP POST /checkout`, `db.operation=SELECT`, `messaging.operation=process`. Với W3C Trace Context, `traceparent` dùng để liên kết trace; **không dùng trace ID hay baggage để xác thực hoặc phân quyền**. Header từ client hay đối tác là đầu vào không tin cậy. Có thể chấp nhận, từ chối hoặc tái tạo trace context theo chính sách, đồng thời giới hạn độ dài và số attribute.

**Baggage** đặc biệt cần được kiểm soát: nó có thể đi xuyên nhiều chặng và tới dịch vụ đối tác. Không đặt email, user ID, API token, thông tin y tế hoặc dữ liệu giao dịch vào baggage. Một giá trị ngắn được truyền “để debug” có thể trở thành đường rò rỉ xuyên ranh giới tin cậy.

### 4.3. Sampling không phải cơ chế bảo vệ quyền riêng tư

Nếu hệ thống sample 10% trace, điều đó chỉ giảm xác suất lưu một trace bất kỳ; **không khiến dữ liệu nhạy cảm trong 10% trace được bảo vệ**. Tail sampling giữ lại trace lỗi hoặc chậm còn có thể làm tập dữ liệu ghi nhận thiên lệch về các sự kiện chứa thông tin nhạy cảm.

Luôn lọc dữ liệu trước sampling, định nghĩa trường được phép và bảo vệ backend. Không dùng xác suất sample để thay thế quyết định về trường nào có thể được lưu.

## 5. Bút danh hóa, che giấu và loại bỏ: chọn đúng kỹ thuật

| Kỹ thuật | Ý nghĩa | Ví dụ và giới hạn |
| --- | --- | --- |
| **Loại bỏ (drop)** | Không thu trường không cần thiết | Không ghi `authorization`, `cookie`, request body; thường là lựa chọn tốt nhất cho secrets |
| **Chuẩn hóa / tổng hợp** | Thay giá trị chi tiết bằng nhóm | `status_class=4xx`, route template; có thể mất chi tiết nhưng đủ cho nhiều SLI |
| **Masking/redaction** | Thay một phần hoặc toàn bộ giá trị trước khi xuất | `email=[REDACTED]`; regex đơn giản có thể bỏ sót định dạng bất thường |
| **Pseudonymization** | Thay identifier bằng mã khác vẫn có thể liên kết | Tham chiếu nội bộ có mapping được bảo vệ; vẫn có rủi ro tái nhận diện |
| **HMAC có khóa** | Tạo tham chiếu nhất quán từ giá trị nguồn với khóa bí mật | Giúp đối chiếu trong phạm vi kiểm soát nhưng vẫn là dữ liệu có thể liên kết; phải quản lý khóa, scope và rotation |
| **Aggregation** | Công bố mức nhóm thay vì từng sự kiện | Số lỗi theo dịch vụ/vùng; nhóm quá nhỏ vẫn có thể tiết lộ thông tin |
| **Encryption** | Giảm nguy cơ lộ dữ liệu khi truyền hoặc lưu | Không làm dữ liệu trở nên không cá nhân; người có quyền giải mã vẫn nhìn thấy nội dung |

**Hash thường không đồng nghĩa ẩn danh.** SHA-256 của email hoặc số điện thoại có thể bị thử lại từ tập giá trị dự đoán được; cùng một hash còn cho phép theo dõi một người xuyên thời gian. Với nhu cầu liên kết có kiểm soát, cân nhắc ID ngẫu nhiên có bảng ánh xạ bảo vệ hoặc HMAC với khóa tách biệt theo mục đích và thời gian. Cả hai vẫn phải được coi là dữ liệu cần bảo vệ.

Một hệ thống redaction dựa trên regex chỉ là lớp phòng vệ bổ sung. Dùng **schema allowlist tại nguồn** để tránh tạo field nhạy cảm từ đầu; áp dụng filter tại collector như lớp thứ hai, rồi kiểm tra dữ liệu trước khi gửi sang nhà cung cấp bên ngoài.

### 5.1. Những tình huống khó xử lý chỉ bằng regex

- JWT, khóa API hoặc cookie mang tên biến tùy ý; secret không nhất thiết chứa từ `password`.
- Dữ liệu nằm trong nested JSON, log serialize object, field có kiểu base64 hoặc URL-encoded.
- Email hoặc mã định danh xuất hiện trong exception message hay tên file.
- URL chứa ID ở path, không nằm trong query string.
- Thông tin nhạy cảm xuất hiện trong stack, span event, request body hoặc crash dump.
- Dữ liệu được ghép từ hai trường vốn có vẻ vô hại thành thông tin nhận diện.

Vì vậy cần kiểm thử **toàn bộ đường dữ liệu** và không xem “đã bật redaction” là bằng chứng đủ cho quyền riêng tư.

## 6. Thiết kế pipeline telemetry theo ranh giới tin cậy

```mermaid
flowchart LR
    A["Ứng dụng / SDK"] -->|"allowlist + giới hạn"| C["Agent / Collector"]
    C -->|"lọc lần hai + phân luồng"| R["Router telemetry"]
    R --> M["Metrics backend"]
    R --> T["Log / trace backend"]
    R --> S["Kho security audit riêng"]
    T --> D["Dashboard / tìm kiếm"]
    S --> Q["Security investigation"]
    D --> N["Alert / ticket / chat"]
    A -. "không xuất raw secrets" .-> C
```

Các cạnh trong sơ đồ đều là nơi cần ra quyết định: tín hiệu đi qua mạng nào, dùng danh tính dịch vụ nào, khóa nào được tin cậy, ai có thể truy vấn kho đích và có thể dữ liệu bị chuyển tiếp thêm hay không.

### 6.1. Kiểm soát ở từng lớp

| Lớp | Kiểm soát thiết kế | Lỗi cần tránh |
| --- | --- | --- |
| Application / SDK | Event schema, allowlist, route template, cấm body và credentials | Debug tự serialize request, exception và cấu trúc domain |
| Agent / Collector | TLS, xác thực producer, lọc dự phòng, giới hạn kích thước, báo dropped telemetry | Collector mở endpoint công khai, ai cũng có thể gửi hoặc đọc |
| Transport | Mã hóa trên đường truyền, phân vùng tenant/môi trường, retry có giới hạn | Hàng đợi tạm lưu raw log nhạy cảm mà không quản lý retention |
| Backend | Phân quyền theo vai trò/dữ liệu, mã hóa khi lưu, TTL/retention, truy vấn có audit | Cho mọi kỹ sư tìm kiếm production log toàn tổ chức |
| Dashboard / Alert | Tổng hợp thông tin, link phân quyền, hạn chế export, kiểm tra template | Đưa nguyên exception hoặc record chứa PII vào chat |
| Nhà cung cấp bên ngoài | Đánh giá dữ liệu gửi, hợp đồng xử lý, region, quyền truy cập, xóa dữ liệu | Coi thay đổi nhà cung cấp là thay đổi cấu hình không cần review |

### 6.2. Least privilege ở cả chiều ghi và chiều đọc

- Dịch vụ chỉ được **ghi** telemetry thuộc phạm vi của nó; không được truy vấn tùy ý log của hệ thống khác.
- Người trực có quyền xem dashboard tổng hợp; việc mở dữ liệu log/trace chi tiết nên có quyền theo nhiệm vụ và môi trường.
- Quyền **xuất hàng loạt, tạo token, chỉnh retention, tắt redaction hoặc thay receiver** nhạy cảm hơn quyền xem thông thường.
- Tách quyền đọc security audit, giao dịch tài chính, dữ liệu nhân sự hoặc dữ liệu của tenant khác theo ranh giới cần thiết.
- Audit hoạt động tìm kiếm và xuất dữ liệu, cảnh báo truy vấn bất thường, đồng thời tránh để bản thân audit log chứa nhiều bí mật.

Một kỹ sư cần chẩn đoán lỗi ở production không đồng nghĩa với việc cần xem email, địa chỉ hay nội dung giao dịch của tất cả khách hàng.

### 6.3. Môi trường và vùng lưu trữ

Không mặc định được phép gửi telemetry production tới cùng nơi với dữ liệu development. Tách credential, workspace, quyền truy vấn và thời hạn lưu theo môi trường. Khi có yêu cầu về vị trí lưu, bên nhận hoặc luân chuyển dữ liệu giữa vùng/quốc gia, thiết kế luồng xuất log, trace và bản sao lưu theo yêu cầu đã được tổ chức đánh giá.

Tài khoản của nhà cung cấp observability, công cụ hỗ trợ khách hàng, dashboard được chia sẻ công khai và tích hợp cảnh báo đều là bề mặt tấn công cần được kiểm soát.

## 7. Retention, xóa dữ liệu và khả năng điều tra

### 7.1. Giữ dữ liệu bao lâu?

Không có một thời hạn lưu phù hợp cho mọi nguồn. Quyết định phụ thuộc giá trị điều tra, độ nhạy, chu kỳ phát hiện sự cố, yêu cầu pháp lý/hợp đồng và chi phí vận hành.

| Loại | Hướng thiết kế | Điều phải quyết định rõ |
| --- | --- | --- |
| Debug log nhiều chi tiết | Thời hạn ngắn, truy cập hạn chế, tắt sau phiên điều tra | Cơ chế tự hết hạn, người bật/tắt, lọc tại nguồn |
| Log ứng dụng đã chuẩn hóa | Retention theo nhu cầu xử lý sự cố và vận hành | Bộ phận sở hữu, vòng đời index và backup |
| Metrics tổng hợp | Có thể giữ lâu hơn khi không còn thông tin nhận diện | Có nguy cơ tái nhận diện do nhãn hoặc nhóm nhỏ không? |
| Trace được sample | Thời hạn tương ứng nhu cầu điều tra, giới hạn attribute | Chính sách sample, truy vấn, export và xóa |
| Security audit | Lưu theo nghĩa vụ và chính sách bảo mật được phê duyệt | Tính toàn vẹn, phân quyền, phương án lưu bền và xóa đúng hạn |

Chính sách retention cần áp dụng cho **index, storage thô, archive, queue đệm, backup, snapshot, dữ liệu export và hệ thống bên thứ ba** trong phạm vi có thể quản trị. Xóa dữ liệu khỏi chỉ mục tìm kiếm chưa chắc đã xóa mọi bản sao.

### 7.2. Xử lý yêu cầu của chủ thể dữ liệu

Với những yêu cầu truy cập, chỉnh sửa hoặc xóa dữ liệu theo quy định áp dụng, đội kỹ thuật cần biết dữ liệu nằm ở đâu và có thể liên kết với chủ thể bằng cách nào. Tuy nhiên, không vì thuận tiện cho việc tìm kiếm mà đưa email hay số định danh thật vào tất cả log.

Một phương án là duy trì **bảng ánh xạ truy xuất được bảo vệ** theo thời gian có giới hạn, chỉ cho phép nhóm có thẩm quyền sử dụng trong quy trình đã xác định. Việc xóa phải cân nhắc cả tính cần thiết của security audit, nghĩa vụ lưu giữ và tính khả thi của xóa bản sao. Không hứa rằng “đã xóa hoàn toàn” chỉ vì chạy một truy vấn xóa ở backend chính.

## 8. Xử lý lỗi theo hướng bảo vệ quyền riêng tư

Một số lỗi vận hành làm tăng nguy cơ lộ dữ liệu:

1. **Collector không khả dụng:** ứng dụng chuyển sang in toàn bộ request ra stdout để debug.
2. **Lỗi parse:** handler xuất nguyên payload, header hoặc stack vào log.
3. **Không tìm thấy field an toàn:** pipeline fallback sang `toString()` của toàn object.
4. **Rule redaction lỗi:** hệ thống im lặng bỏ filter rồi tiếp tục gửi dữ liệu ra ngoài.
5. **Lỗi thông báo:** alert gửi nội dung thô sang nhóm chat không có cùng quyền bảo mật.
6. **Tăng log level:** bật debug vô thời hạn, không có rà soát hoặc tự hết hạn.

Thiết kế **fail-safe** phải xác định rõ: khi không thể lọc một trường, hãy **bỏ trường hoặc chặn đường xuất không an toàn**; không tự động xuất giá trị thô. Với telemetry vận hành, có thể chấp nhận mất một phần thông tin debug khi bảo vệ dữ liệu nhạy cảm. Với audit bắt buộc, cần cơ chế ghi an toàn và bền vững hoặc ứng xử đã thiết kế trước khi kho audit không khả dụng, không giả định đã ghi thành công.

### 8.1. Mô hình giới hạn khi tăng mức debug

Tăng debug có thể cần trong một incident khó tìm nguyên nhân, nhưng phải có:

- Chủ sở hữu và người phê duyệt phù hợp; lý do, phạm vi hệ thống và thời gian kết thúc.
- **Allowlist mới được review**, không tự bật thu raw payload hoặc credential.
- Giới hạn lượng dữ liệu, storage/quyền đọc và liên kết với incident cụ thể.
- Cơ chế tự hết hạn, ghi nhận thay đổi và xác minh đã tắt sau điều tra.
- Kiểm tra nội dung trong kênh gửi cảnh báo, ticket, screenshot và bản export liên quan.

Không nên xem “khẩn cấp” là căn cứ để tự động chuyển tất cả dữ liệu nhạy cảm sang môi trường có kiểm soát yếu hơn.

## 9. Kiểm thử privacy cho telemetry trước khi phát hành

### 9.1. Ma trận kịch bản

| Kịch bản kiểm thử | Kỳ vọng |
| --- | --- |
| HTTP request chứa token/cookie giả lập trong header | Không xuất hiện trong log, trace, metric, alert, collector và backend |
| URL có email hoặc ID ở path/query | Log dùng route template; không còn URL thô |
| Exception chứa dữ liệu do người dùng nhập | Chỉ ghi code/type chuẩn hóa, bỏ message không được phê duyệt |
| SQL có tham số nhạy cảm | Không thu bind values hoặc statement thô |
| HTTP → queue → worker | Trace vẫn liên kết được bằng context tối thiểu; baggage không chứa dữ liệu cá nhân |
| Bật debug theo chính sách | Không tăng trường nhạy cảm; cấu hình tự hết hạn |
| Collector redaction bị lỗi | Dừng xuất trường không an toàn hoặc chặn pipeline theo thiết kế; có tín hiệu sự cố |
| Export sang nhà cung cấp observability | Chỉ xuất tập field đã đánh giá, quyền và retention được kiểm soát |
| Alert ở production | Không đưa raw event, trace payload, email hoặc secret vào tin nhắn |
| Yêu cầu xóa dữ liệu có căn cứ phù hợp | Xác định được những kho, bản sao và giới hạn xóa; có nhật ký xử lý |
| Người xem dashboard không có quyền log | Không thể mở link/truy vấn dữ liệu thô bằng cách đổi URL |
| Một tenant cố gửi attribute rất dài hoặc tự do | Giới hạn kích thước/số lượng, không làm collector hoặc backend quá tải |

### 9.2. Quy trình kiểm tra có bằng chứng

Dùng **dữ liệu tổng hợp giả lập**, chẳng hạn chuỗi canary `FAKE_SECRET_PRIVACY_TEST_2026` và email giả `user@example.invalid`, để đưa vào các vị trí thường bị log: path, query string, header, JSON body, exception và message metadata.

Sau đó tìm trong các đích quan sát đã cấu hình: stdout/container log, collector queue, log store, trace backend, APM, alert payload, ticket mẫu. Kiểm tra cả biểu diễn URL-encoded, JSON-escaped hoặc cắt ngắn, vì kiểm tra một chuỗi nguyên bản có thể bỏ sót biến thể. **Không dùng token thật hoặc thông tin cá nhân thật làm canary.**

Ghi nhận kết quả thành kiểm thử hồi quy khi thay middleware, SDK, collector processor, gateway, APM hoặc schema log. Các bộ phát hiện tự động có thể tạo false positive/false negative; kết quả cần được rà soát cùng hợp đồng field và luồng dữ liệu.

### 9.3. Chỉ số để theo dõi

- Tỷ lệ sự kiện tuân thủ schema; số field bị loại theo chính sách.
- Tỷ lệ telemetry lỗi xuất, queue backlog, ingest lag và mất dữ liệu quan sát.
- Số lần phát hiện mẫu secret/PII trong môi trường kiểm thử và kết quả điều tra.
- Số lần bật debug, thời gian bật, quyền được cấp và số trường hợp quá hạn.
- Số lượt export dữ liệu nhạy cảm, truy vấn bất thường và truy cập bị từ chối.
- Tỷ lệ dịch vụ có route template và schema log/trace đã kiểm thử.

Đừng tối ưu “càng nhiều log càng tốt” hoặc “không phát hiện PII tức là an toàn tuyệt đối”. Chỉ số tốt cho thấy mức độ kiểm soát và khả năng điều tra, đồng thời phải thừa nhận giới hạn của kiểm thử.

## 10. Tình huống thực hành: lỗi xác thực làm lộ thông tin khách hàng

**Bối cảnh:** một dịch vụ tài chính dùng API gateway, ứng dụng, message broker và nhà cung cấp giám sát bên ngoài. Khi gọi `POST /transfer` thất bại, middleware ghi mọi HTTP header và request body; trace chứa `customer_email`; alert gửi nguyên log lỗi qua kênh chat chung. Nhóm vận hành muốn sửa lỗi nhanh nhưng không được mất khả năng xác định nguyên nhân.

**Nhiệm vụ:**

1. Xác định ít nhất bốn vị trí có thể làm lộ dữ liệu và nhóm người có thể tiếp cận.
2. Đề xuất hợp đồng telemetry vừa đủ để điều tra timeout của dịch vụ chuyển tiền.
3. Thiết kế các lớp kiểm soát khi tín hiệu đi từ ứng dụng qua collector tới backend và alert.
4. Mô tả cách kiểm thử và cách ứng phó nếu phát hiện dữ liệu nhạy cảm đã nằm trong log store.

### 10.1. Phân tích tham khảo

**Điểm rò rỉ:** HTTP middleware đã thu dữ liệu quá mức; trace attributes mang email; collector lưu bản sao; backend bên ngoài có quyền truy vấn; alert/chat phát tán thêm dữ liệu; ticket hoặc screenshot từ điều tra có thể nhân bản dữ liệu lần nữa.

**Hợp đồng mới:** giữ `event=transfer.request_failed`, `service`, `operation`, `route=/transfer`, `error_code`, `status_class`, `duration_ms`, `trace_id`, `dependency` và `attempt_count`. Với nghiệp vụ cần điều tra một giao dịch cụ thể, dùng reference nội bộ được giới hạn truy cập. Không ghi tên, email, số tài khoản, số tiền nguyên văn, token hoặc nội dung chuyển tiền vào telemetry thông thường.

**Phòng vệ chiều sâu:** loại field không cần ngay tại middleware, chuẩn hóa attributes ở tracing SDK, lọc dự phòng ở collector, xác thực kết nối và phân quyền kho lưu, giới hạn thời hạn lưu, tách quyền xem security audit, đưa tóm tắt và link dashboard an toàn vào alert.

**Kiểm thử:** tạo giao dịch mô phỏng với canary giả trong request/headers, gây timeout có kiểm soát, đối chiếu metric/traces/logs vẫn đủ chứng minh điểm lỗi nhưng không chứa canary; kiểm tra cả các kênh alert và export.

**Nếu dữ liệu đã bị ghi:** giới hạn quyền truy cập và đường xuất, xác định phạm vi ảnh hưởng và các bản sao liên quan; thực hiện quy trình xử lý sự cố dữ liệu của tổ chức (bao gồm đánh giá thông báo khi cần), thu hồi hoặc luân chuyển credential nếu secret bị lộ, xóa/giảm lưu theo nghĩa vụ và khả năng kỹ thuật, sửa điểm phát sinh rồi kiểm thử lại. Chỉ xóa một dòng trong dashboard không bảo đảm dữ liệu đã hết tồn tại trong backup hay tích hợp bên ngoài.

### 10.2. Câu hỏi tự luyện

Một nhóm muốn lưu email đã SHA-256 trong metrics để đếm số lần lỗi của mỗi người dùng. Hãy đánh giá:

- Vì sao hash email vẫn có thể cho phép tái nhận diện?
- Điều gì xảy ra với cardinality của metrics khi hàng triệu người dùng tạo nhãn riêng?
- Bạn có thể dùng metric tổng hợp nào để phát hiện tăng lỗi theo dịch vụ hoặc luồng?
- Nếu thực sự cần điều tra một người dùng, hệ thống nào có thể cấp quyền tra cứu tham chiếu trong thời hạn giới hạn?

**Gợi ý:** dùng metrics cho tổng hợp theo service/route/status; dùng truy vấn có phân quyền trên sự kiện nghiệp vụ hoặc log đã bút danh hóa cho trường hợp điều tra cụ thể. Đừng biến identifier cá nhân thành nhãn metric chỉ bằng cách thêm một phép hash.

## 11. Checklist trước khi đưa telemetry vào production

- [ ] Đã xác định mục đích của từng nguồn logs, metrics, traces, events và security audit.
- [ ] Có data flow map từ điểm phát sinh qua collector, backend, dashboard, alert đến bên thứ ba và backup.
- [ ] Log/event dùng schema allowlist, chuẩn hóa route và mã lỗi; không tự serialize request, response hoặc exception.
- [ ] Không ghi credentials, token, cookie, mật khẩu, request body, thông tin thanh toán hoặc dữ liệu nhạy cảm theo mặc định.
- [ ] Metrics chỉ có label đã chuẩn hóa, giới hạn cardinality và không chứa identifier từng người dùng.
- [ ] Tracing/baggage không mang PII; inbound trace context được kiểm soát tại trust boundary và không được dùng làm danh tính xác thực.
- [ ] Redaction ở nguồn, lọc dự phòng ở collector, kiểm thử những cách biểu diễn dữ liệu bất thường.
- [ ] Sampling, masking, hashing và encryption được hiểu đúng giới hạn; không bị coi là tự động ẩn danh.
- [ ] Quyền ghi và đọc telemetry tách biệt, có phân vùng theo môi trường/tenant phù hợp và audit truy cập nhạy cảm.
- [ ] Retention và xóa được mô tả cho index, archive, queue, export, bản sao lưu và bên thứ ba trong phạm vi áp dụng.
- [ ] Debug trong incident có chủ sở hữu, giới hạn phạm vi, thời hạn và cơ chế tự tắt.
- [ ] Telemetry pipeline có giám sát lỗi xuất, drop và ingest lag; không âm thầm fallback sang ghi dữ liệu thô khi lỗi.
- [ ] Có kiểm thử canary giả, kiểm thử API/collector/alert và review sau thay đổi SDK hoặc kiến trúc.
- [ ] Security audit bảo đảm đủ bằng chứng cần thiết theo chính sách nhưng chỉ thu các trường tối thiểu và có bảo vệ riêng.

## Kết luận

**Privacy trong log và telemetry** bắt đầu từ quyết định *điều gì thực sự cần quan sát*. Một hệ thống có thể đo được lỗi và truy vết giao dịch mà không lưu mọi giá trị người dùng nhập. Khi kết hợp hợp đồng dữ liệu tối thiểu, chuẩn hóa logs/metrics/traces, bảo vệ ở nhiều ranh giới, phân quyền truy cập và kiểm thử đường đi dữ liệu, đội kỹ thuật vừa giữ được khả năng điều tra sự cố vừa giảm nguy cơ lộ thông tin cá nhân. Đây là cách triển khai cụ thể các nguyên tắc đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu và xử lý lỗi an toàn trong kiến trúc hệ thống phân tán.
