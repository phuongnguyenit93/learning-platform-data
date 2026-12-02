# Giảm dữ liệu telemetry

## 1. Vì sao hệ thống quan sát tốt không cần thu mọi thứ?

Một nền tảng học trực tuyến dùng Spring Boot cung cấp các chức năng đăng nhập, đăng ký khóa học, nộp bài, chấm điểm và cấp chứng chỉ. Đội vận hành muốn biết API nào chậm, khi nào có lỗi, tỷ lệ đăng nhập thất bại, số giao dịch cần xử lý lại và dịch vụ nào gây nghẽn. Để “dễ debug”, một cấu hình cũ đã gửi toàn bộ HTTP request/response body, header, URL, user ID, email, IP, stack trace và session replay tới hệ thống telemetry bên ngoài.

Khi xảy ra lỗi nộp bài, log có thể chứa bài làm của học viên; ở luồng đăng nhập, header có thể mang bearer token hoặc cookie; trong trace, URL có thể chứa mã đặt lại mật khẩu. Một dashboard hiệu năng chỉ cần số lần gọi và thời gian phản hồi nhưng hệ thống lại giữ dữ liệu định danh từng người trong nhiều bản sao.

Tình huống này cho thấy: **thu thập nhiều telemetry không đồng nghĩa quan sát tốt hơn**. Dữ liệu thừa tăng nguy cơ lộ thông tin, chi phí lưu/index, số người có thể tiếp cận dữ liệu nhạy cảm, độ phức tạp của retention và khả năng tái nhận diện. Một bản ghi “để phòng khi cần” cũng tạo ra nghĩa vụ quản trị ngay từ thời điểm được phát sinh.

**Telemetry** là dữ liệu do ứng dụng, hạ tầng, thiết bị hoặc công cụ thu thập tạo ra để hiểu trạng thái, hoạt động và hành vi của hệ thống: logs, metrics, traces, events, health signals, browser monitoring, error reports và các dấu vết kỹ thuật khác. **Giảm dữ liệu telemetry** là thiết kế lại *mục đích, thời điểm, độ hạt, phạm vi, trường dữ liệu, tần suất và vòng đời* để hệ thống thu **ít nhất có thể nhưng vẫn đủ** cho vận hành, an ninh và nghĩa vụ xác định.

Trong module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, chủ đề **Giảm dữ liệu telemetry** thuộc chương **Data minimization thu thập**. Nó liên kết chính sách **kiểm kê → gắn nhãn nhạy cảm → xác định mục đích và phạm vi chia sẻ → giảm thu thập → masking/kiểm soát dữ liệu dẫn xuất → retention, xóa, log, bản sao và dữ liệu kiểm thử**.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt log, metric, trace, audit, security event, analytics event và session replay theo mục đích.
2. Lập **purpose–field contract**: vì sao cần một trường, ai được dùng, độ hạt nào, lưu bao lâu.
3. Xác định PII, bí mật truy cập, dữ liệu kinh doanh và dữ liệu có thể liên kết trong telemetry.
4. Thiết kế **allowlist ở nguồn phát sinh**, hạn chế payload, header, URL và thuộc tính có cardinality cao.
5. Hiểu sampling, aggregation, truncation, bucketization, pseudonymization và các giới hạn của chúng.
6. Giữ đủ tín hiệu cho vận hành và phát hiện an ninh mà không thu quá mức.
7. Quản lý đường đi telemetry qua SDK/agent, collector, queue, backend, dashboard, vendor và backup.
8. Áp dụng cho ứng dụng Spring Boot/Micrometer hoặc instrument tracing theo hướng privacy by design.
9. Định nghĩa test, chỉ số và quy trình ứng phó khi telemetry đã vô tình chứa dữ liệu nhạy cảm.

## 2. Phân biệt các loại telemetry và mục đích

### 2.1. Không trộn tất cả vào một “observability data lake”

| Loại | Câu hỏi thường trả lời | Dữ liệu tối thiểu thường hữu ích | Rủi ro nếu thu dư |
| --- | --- | --- | --- |
| **Metric** | Tốc độ, tỷ lệ lỗi, độ trễ, mức sử dụng tài nguyên thế nào? | Counter, histogram, gauge và nhãn ít giá trị khác nhau | User ID, URL động, IP tạo cardinality cao, tái nhận diện |
| **Application log** | Tại sao một bước xử lý thất bại hoặc có thay đổi? | Event type, mã lỗi, service, request/correlation ID phù hợp | Ghi request body, secret, PII hoặc exception chứa dữ liệu thô |
| **Distributed trace** | Yêu cầu đi qua dịch vụ nào, chậm tại bước nào? | Trace/span ID, tên thao tác chuẩn hóa, thời lượng, trạng thái, service | Baggage, attributes và span events chứa hồ sơ người dùng |
| **Security audit** | Ai làm hành động nhạy cảm, kết quả và thời điểm nào? | Actor reference, action, object ref, outcome, nguồn tin cậy | Lộ lịch sử cá nhân, không bảo vệ integrity, giữ quá lâu |
| **Security detection event** | Có hành vi bất thường cần cảnh báo không? | Tín hiệu, thời điểm, scope, mức rủi ro, kết quả | Fingerprinting quá mức hoặc lưu thô mọi request |
| **Product analytics** | Người dùng hoàn thành quy trình nào? | Sự kiện nghiệp vụ và thuộc tính đã có mục đích | Theo dõi hành vi chi tiết ngoài mục đích |
| **RUM/browser telemetry** | Trình duyệt có chậm hoặc lỗi không? | Web vitals, route template, loại thiết bị tổng quát, lỗi an toàn | URL đầy đủ, trường nhập liệu, DOM, session ID, IP |
| **Crash/error report** | Đoạn code nào lỗi, tỷ lệ và tác động? | Exception type an toàn, stack location, release, request ref | Local variables, heap dump, request/response, token |
| **Session replay** | Tái hiện trải nghiệm tương tác? | Chỉ dữ liệu được cho phép, theo mục đích đặc biệt | Ghi màn hình, văn bản nhập, thông tin người khác, thanh toán |
| **Infrastructure telemetry** | CPU, RAM, queue, network, storage thế nào? | Số liệu theo node/pool/service, định danh kỹ thuật có kiểm soát | Path, environment variables, process arguments chứa secret |

Tất cả đều có thể là dữ liệu hữu ích, nhưng không mặc nhiên cần **cùng một mức chi tiết, cùng người xem hoặc cùng thời hạn lưu**. Ví dụ số liệu lỗi API theo service phù hợp với dashboard vận hành; chi tiết sự kiện thay đổi MFA có thể cần kho security audit được bảo vệ riêng.

### 2.2. Telemetry khác business record

Kết quả học tập, chứng chỉ và giao dịch thanh toán là dữ liệu nghiệp vụ chính. Một log “user completed course” chỉ là dấu vết kỹ thuật hoặc sự kiện vận hành nếu mục đích là debug/monitoring. Không nên dùng log thô làm kho chính của kết quả học tập, và càng không nên sao chép toàn bộ bản ghi học viên vào log để “bảo đảm có dữ liệu”.

Ngược lại, **audit event** cần cho trách nhiệm giải trình có thể chứa định danh tham chiếu và yêu cầu bảo vệ tính toàn vẹn cao. Tối thiểu hóa không có nghĩa xóa mọi định danh khỏi mọi audit: cần giữ thông tin *thực sự cần thiết* để phát hiện gian lận, đối chiếu hoạt động và xử lý nghĩa vụ phù hợp.

### 2.3. Ba quyết định độc lập

Một dòng telemetry phải trả lời ba vấn đề riêng:

1. **Có cần phát sinh bản ghi này không?** Ví dụ metric tổng đã đủ thì không phát một event chi tiết cho mỗi lần mở trang.
2. **Nếu có, cần trường và độ hạt nào?** Ví dụ request route template thay vì URL chứa mã người dùng.
3. **Nếu thu rồi, ai được nhận và giữ bao lâu?** Backend metric, security SIEM, APM bên thứ ba và kho archive có mục đích/retention khác nhau.

Chỉ xóa sau khi dữ liệu đã vào nhiều hệ thống không thay thế được hai quyết định đầu.

## 3. Nguyên tắc collection minimization: giảm ngay trước khi ghi

### 3.1. Chuỗi ưu tiên

Đối với từng tín hiệu, nên đánh giá theo thứ tự:

**Không phát sinh → đo tổng hợp thay vì bản ghi chi tiết → chọn đúng trường → giảm độ hạt → xử lý tại nguồn → lọc khi truyền → giới hạn nơi nhận → retention/xóa.**

Ví dụ dashboard cần tỷ lệ lỗi theo route. Một bộ đếm theo `service`, `route_template`, `status_class` có thể đủ; không cần tạo log có `email` và URL đầy đủ cho mọi request thành công.

### 3.2. Vì sao filter tại collector chưa đủ?

Giả sử ứng dụng ghi:

```text
HTTP POST /login
Authorization: Bearer <token>
body: {"email":"learner@example.test","password":"<secret>"}
```

Collector sau đó xóa `Authorization` và `password`. Nhưng trước khi đến collector, các giá trị nhạy cảm đã có thể đi qua:

- Buffer trong process/agent.
- Network tới collector.
- Sidecar, proxy hoặc queue trung gian.
- Diagnostic dump khi agent lỗi.
- Log khác của HTTP middleware hoặc crash handler.

**Nguyên tắc:** không ghi/đính kèm secret vào tín hiệu ngay từ nơi phát sinh. Bộ lọc collector là lớp bảo vệ bổ sung, không phải biện pháp duy nhất.

### 3.3. Privacy, bảo mật và tính hữu ích

Không thu thập mọi trường là tối thiểu hóa, nhưng bỏ quá nhiều thông tin có thể làm hệ thống khó phát hiện truy cập trái phép. Cần xác định **mức tối thiểu đủ dùng theo mục đích có căn cứ**, không áp một chính sách “không có telemetry” cho mọi sự kiện.

Ví dụ:

- Metric đăng nhập thất bại thường không cần email thô.
- Bộ đếm chống brute-force có thể cần khóa theo tài khoản/network trong thời gian ngắn, lưu trong vùng bảo vệ riêng.
- Audit thay đổi yếu tố xác thực có thể cần actor/object reference và thời điểm để điều tra.
- Truy vấn được kiểm tra bảo mật phải đủ dữ liệu để phát hiện lạm dụng nhưng không tự lưu request body hoặc credential.

**Điều chỉnh theo rủi ro, purpose và hiệu lực thực tế**, không gộp security logging vào product analytics.

## 4. Kiểm kê telemetry: nguồn, trường, người nhận và bản sao

### 4.1. Data flow phổ biến

```mermaid
flowchart LR
    BROWSER["Browser / Mobile SDK"] -->|"RUM và analytics có chọn lọc"| EDGE["Telemetry ingress"]
    APP["Spring Boot application"] -->|"Logs, metrics, traces"| AGENT["SDK / Agent"]
    AGENT --> COL["Collector / processing"]
    EDGE --> COL
    COL --> MET[("Metric backend")]
    COL --> LOG[("Log backend")]
    COL --> TRACE[("Trace backend")]
    COL --> SEC[("Security audit/SIEM có phạm vi")]
    LOG --> DASH["Dashboard / alert"]
    TRACE --> DASH
    MET --> DASH
    COL --> QUEUE[("Queue / retry / DLQ")]
    QUEUE --> STORE[("Backup / archive nếu có")]
```

Sơ đồ chỉ là ví dụ. Một hệ thống có thể gửi trực tiếp từ SDK tới vendor, hoặc đi qua nhiều agent/collector. Những nơi đó **đều là data flow cần kiểm kê**, kể cả khi tên sản phẩm có chữ “monitoring”.

### 4.2. Inventory tối thiểu của mỗi telemetry stream

| Trường inventory | Câu hỏi |
| --- | --- |
| `stream_id` và `schema_version` | Tín hiệu nào, theo hợp đồng dữ liệu nào? |
| `source_service`, `environment` | Nơi nào phát sinh, prod hay test? |
| `signal_type` | Log, metric, trace, event, replay hay crash report? |
| `purpose_id` | Quan sát SLO, điều tra lỗi, phát hiện abuse, audit hay phân tích sản phẩm? |
| `data_categories` | Có thông tin cá nhân, credential, nội dung học viên hay dữ liệu nhạy cảm nào? |
| `allowed_fields` | Những field được phát sinh và thu nhận? |
| `prohibited_fields` | Password, OTP, token, request body và dữ liệu không cần khác? |
| `collection_frequency` | Mọi request, theo mẫu, theo cửa sổ hay theo sự kiện rủi ro? |
| `granularity` | Theo service/route/status hay từng người? |
| `owner`/`steward` | Ai chịu trách nhiệm về mục đích, nhãn và schema? |
| `recipients` | Collector, backend, vendor, SIEM, dashboard và nhân sự nào? |
| `retention_policy` | Khi nào xóa/giảm độ hạt, có ngoại lệ nào? |
| `lineage` | Biến đổi, sao chép, index/aggregate và đường export? |
| `review_triggers` | Thêm field, bật instrumentation mới, đổi vendor, mở debug? |

Không đưa **giá trị thực** của token, IP cá nhân hoặc email vào catalog chỉ để mô tả schema. Inventory ghi **loại dữ liệu và quy tắc xử lý**, không phải một bản dump dữ liệu.

### 4.3. Purpose–field matrix

| Mục đích | Trường có thể đủ | Thường không cần |
| --- | --- | --- |
| Theo dõi API latency | Service, route mẫu, duration bucket, status class | Email, request body, user ID, query string |
| Theo dõi lỗi nghiệp vụ | Event type, mã lỗi an toàn, request ref, component | Toàn entity, nội dung bài nộp, dữ liệu xác thực |
| Đo queue backlog | Queue name chuẩn hóa, size, age, consumer group | Nội dung message/payload, ID người học |
| Điều tra lần reset mật khẩu | Actor/account reference, action, outcome, request ID, thời điểm | Password mới/cũ, reset token, OTP |
| Theo dõi chứng chỉ cấp lỗi | Workflow ID phù hợp, rule version, failure code | Bản scan giấy tờ trong log |
| Báo cáo lượng học viên hoàn thành | Course group, kỳ, số đếm sau kiểm tra nhóm nhỏ | Dữ liệu từng lần học, email, IP, thiết bị |
| RUM đo trải nghiệm | Route template, loại browser tổng quát, LCP/CLS/INP theo kỳ | Text form, DOM đầy đủ, token, URL query cá nhân |
| Chẩn đoán lỗi truy vấn | Query template/operation ID, duration, error class | SQL bind parameters chứa PII, toàn câu query literal hóa |

**Cần phân biệt “có thể đủ” với “luôn đủ”:** với sự cố hiếm, có thể cần cơ chế debug tăng độ chi tiết **có thời hạn và phê duyệt**. Nhưng điều đó không biện minh cho việc bật thu thập mức cao cho mọi người mọi lúc.

## 5. Nhận diện dữ liệu nhạy cảm trong telemetry

### 5.1. Các nhóm dễ lộ

| Nhóm | Vị trí rủi ro | Hậu quả |
| --- | --- | --- |
| **Authentication data** | Header Authorization, Cookie, Set-Cookie, JWT, reset token, OTP, API key | Chiếm quyền hoặc chiếm phiên |
| **Direct identifiers** | Email, số điện thoại, tên, số định danh, user ID | Liên kết dữ liệu với cá nhân |
| **Quasi-identifiers** | IP, device ID, user-agent hiếm, timestamp chính xác, route cá nhân | Ghép nhiều dấu vết để nhận diện |
| **Nội dung nghiệp vụ** | Bài nộp, điểm, ghi chú hỗ trợ, tài liệu xác minh | Xâm phạm quyền riêng tư và bí mật nghiệp vụ |
| **Secrets hệ thống** | Database URL có credential, token dịch vụ, private key, env var | Xâm phạm hạ tầng |
| **Dữ liệu liên quan hành vi** | Trang đã xem, thời gian tương tác, hành trình học tập | Tạo hồ sơ theo dõi ngoài mục đích |
| **Kết quả suy luận** | Phân nhóm rủi ro, score, dự đoán hành vi | Quyền riêng tư và nguy cơ quyết định sai |
| **Địa chỉ/đường dẫn** | URL có token, file path chứa email, object key có tên người | Lộ dữ liệu qua error log hoặc trace |

Một `user_id` giả danh hoặc email đã hash **vẫn có thể là dữ liệu cá nhân** nếu còn liên kết được với người. Đổi sang hash không tự động ẩn danh; hash trực tiếp dữ liệu có tập giá trị nhỏ còn có thể bị dò đối chiếu.

### 5.2. Những vị trí lập trình viên ít để ý

- `toString()` của request/DTO, ORM entity hoặc exception.
- Query string trong HTTP URL, redirect location và referer.
- Header tracing baggage hoặc custom correlation headers.
- SQL bind variables, message broker key, event payload.
- Tên span do app ghép trực tiếp với email, product ID hoặc URL động.
- HTTP client instrumentation tự động ghi header/body khi bật tùy chọn.
- Debug dump, heap dump, thread dump, core dump, health endpoint.
- Attribute tùy chỉnh trong browser analytics và session replay.
- Stack trace chứa exception message được tạo từ raw input.
- File tải từ support ticket được đính vào telemetry event.

**Không chỉ tìm chuỗi `password`.** Có thể secret nằm trong `authorization`, `credential`, `access_key`, một URL ký trước, message payload hoặc văn bản tự do không có tên trường cố định.

### 5.3. Log injection và mất integrity

Khi chèn trực tiếp input người dùng vào log, ký tự newline hoặc nội dung giả mạo có thể tạo dòng log mới, khiến điều tra sai hoặc che sự kiện thật. Structured logging và escaping phù hợp giúp bảo vệ integrity; **việc không log input thừa** còn giảm cả rủi ro này.

Với sự kiện audit an ninh, cần đánh giá bảo vệ chống sửa/xóa trái phép và bảo toàn thứ tự, timestamp, nguồn event. Tối thiểu hóa không nên làm mất khả năng đối soát hoạt động thực sự cần điều tra.

## 6. Chiến lược giảm thu thập theo từng signal

### 6.1. Metrics: độ hạt tổng hợp, nhãn ít cardinality

Mục đích chính của nhiều metric là đánh giá **hành vi của hệ thống như một tập hợp**, không phải theo dõi từng người. Chọn các chiều giá trị ổn định như:

- `service.name` hoặc thành phần.
- `deployment.environment`.
- Route template, ví dụ `/courses/{courseId}/submit` thay vì `/courses/C-07/submit`.
- Loại HTTP status như `2xx`, `4xx`, `5xx` khi đủ cho mục đích.
- Exception class đã allowlist hoặc error code ít giá trị khác nhau.
- Region/zone ở độ hạt cần cho vận hành.

Không đưa `email`, `user_id`, `session_id`, raw URL, token hoặc request ID vào metric labels. Kể cả HMAC của user ID vẫn có cardinality theo số người và vẫn có thể liên kết.

### 6.2. Logs: event có schema thay cho raw payload

Không làm:

```java
// Không làm: có thể chứa password, token, email, PII của bài nộp.
log.info("request={} response={}", request, response);
log.error("failed to submit assessment {}", assessmentRequest, exception);
```

Ví dụ an toàn hơn:

```java
log.info(
    "event=assessment_submit_failed route={} errorCode={} requestId={}",
    "/courses/{courseId}/submit",
    safeErrorCode,
    requestId
);
```

`safeErrorCode` phải được lấy từ tập mã được định nghĩa, không sử dụng nguyên message lỗi có raw input. `requestId` là tham chiếu phục vụ liên kết sự kiện, không phải token xác thực và không nên tự chứa email/số điện thoại.

### 6.3. Traces: tên span chuẩn hóa và attributes được chọn

Một trace phục vụ phân tích latency có thể đủ:

```text
trace_id: <random trace identifier>
span.name: POST /courses/{courseId}/submit
service.name: learning-api
http.status_code: 503
duration_ms: 218
error.type: DownstreamTimeout
```

Không đặt `learner_email`, bearer token hoặc toàn nội dung bài làm vào span attributes hoặc events. Nếu cần correlation tới hồ sơ nghiệp vụ, dùng tham chiếu được bảo vệ ở một hệ thống riêng, có quyền và retention phù hợp; **không mặc định đưa user ID làm thuộc tính trên mọi span**.

### 6.4. Product analytics: purpose-specific event

Không nên biến product analytics thành một dòng dữ liệu chứa mọi thuộc tính của tài khoản và trình duyệt.

Thay vì:

```json
{
  "event": "lesson_opened",
  "email": "learner@example.test",
  "phone": "0900000001",
  "fullUrl": "/courses/C-07/lesson/5?token=example-secret",
  "deviceFingerprint": "unique-device-string",
  "entireUserProfile": {"...": "full profile"}
}
```

Một mẫu cần đánh giá theo mục đích đo lượt mở bài có thể là:

```json
{
  "event": "lesson_opened",
  "eventSchemaVersion": 2,
  "courseCategory": "programming",
  "lessonType": "video",
  "timeBucket": "2026-11-30T07:00Z"
}
```

Nếu thật sự cần đo retention theo nhóm người học, phải thiết kế cơ chế liên kết có mục đích, quyền, hạn lưu và đánh giá rủi ro riêng. Không tự thêm một định danh thiết bị bền vững chỉ vì công cụ analytics hỗ trợ.

## 7. Metric cardinality: chi phí kỹ thuật cũng là tín hiệu minimization

### 7.1. Cardinality là gì?

Với time-series metrics, mỗi tổ hợp giá trị label có thể tạo một series mới. Nếu một metric có:

- `method`: 3 giá trị,
- `status_class`: 5 giá trị,
- `user_id`: 100.000 giá trị,

thì số tổ hợp lý thuyết có thể lên tới **3 × 5 × 100.000 = 1.500.000 series**, trước khi xét các chiều khác. Đây là ví dụ minh họa, số series thực tế phụ thuộc tổ hợp phát sinh.

Nếu thay `user_id` bằng `route_template` với 20 giá trị ổn định, số tổ hợp lý thuyết chỉ còn **3 × 5 × 20 = 300**. Kết quả là ít dữ liệu cá nhân, chi phí và tải hệ thống thấp hơn, trong khi vẫn có thể theo dõi độ trễ/lỗi theo API.

### 7.2. Quy tắc đặt metric label

| Tag/label | Nên? | Lý do |
| --- | --- | --- |
| `service` | Thường phù hợp | Ít giá trị, phục vụ tìm nguồn sự cố |
| `route_template` | Thường phù hợp | Độ hạt API có kiểm soát |
| `status_class` | Phù hợp nếu đủ mục đích | Giảm cardinality so với lỗi chi tiết vô hạn |
| `region` | Phụ thuộc nghiệp vụ | Hữu ích cho sự cố theo hạ tầng |
| `tenant_id` | Không mặc định | Có thể nhiều giá trị, liên kết tổ chức/khách hàng |
| `user_id` hoặc email | Tránh | Cardinality rất cao, rủi ro riêng tư |
| `session_id` | Tránh | Không phù hợp metric tổng hợp, định danh phiên |
| `http.url` | Tránh dùng raw | Query/path có PII/token, số giá trị không giới hạn |
| `exception.message` | Tránh | Văn bản tự do chứa input và tạo vô số series |
| `trace_id` | Không làm label metric | Dùng cơ chế liên kết trace có kiểm soát nếu thực sự cần |

### 7.3. Histogram và độ hạt thời gian

Đối với độ trễ, histogram theo route thường hữu ích hơn danh sách một triệu thời gian yêu cầu gắn với user. Chọn bucket và độ phân giải theo SLO và khả năng phát hiện sự cố. Dữ liệu tổng hợp theo phút/giờ có thể đủ cho báo cáo xu hướng; không cần lưu raw events vô hạn.

**Không dùng aggregation để che lỗi đếm:** nếu mục đích cần phân tích tail latency, phải chọn histogram có độ phân giải phù hợp; một trung bình chung có thể che những request rất chậm.

## 8. Logging theo event contract

### 8.1. Hợp đồng cho một sự kiện

Ví dụ sự kiện lỗi nộp bài:

```yaml
telemetry_event:
  event_type: assessment_submission_failed
  schema_version: 2
  purpose: technical_error_diagnosis
  owner: learning-platform-operations
  classification: INTERNAL
  allowed_fields:
    - event_type
    - schema_version
    - timestamp
    - service
    - route_template
    - request_id
    - error_code
    - outcome
  prohibited_fields:
    - password
    - authorization_header
    - cookie
    - learner_email
    - submission_body
    - full_request_url
    - stack_local_variables
  recipients:
    - approved_log_backend
  retention_policy_ref: operational-error-telemetry
  review_triggers:
    - schema_change
    - new_export
    - logging_configuration_change
```

Nhãn `INTERNAL` là minh họa; nếu nội dung event hoặc khả năng liên kết làm tăng độ nhạy cảm, phải đánh giá và gắn nhãn phù hợp. Event schema là **hợp đồng**, nhưng cần kiểm soát kỹ thuật để ngăn phát sinh field ngoài danh sách.

### 8.2. Allowlists tốt hơn blocklists đơn độc

**Allowlist** định nghĩa rõ các field được phát. **Blocklist/redaction** có thể chặn thêm mẫu nhạy cảm bất ngờ. Nếu chỉ block các tên `password`, `token`, một field mới `secret_value` hoặc log message tự do vẫn có thể đi qua.

Một số quy tắc:

1. Đặt schema version và owner cho mỗi nhóm event.
2. Dùng enum/error code thay vì raw exception text khi có thể.
3. Không serialize toàn entity theo `toString()` hoặc JSON generic.
4. Giới hạn kích thước message, chiều dài string và cardinality.
5. Thử nghiệm với payload có credential/PII trước khi đưa vào production.
6. Đặt default khi field không rõ là **không thu**, hoặc chuyển review nếu nghiệp vụ cần.

Một log backend hỗ trợ tự động masking không miễn cho ứng dụng trách nhiệm tránh phát sinh dữ liệu thừa.

### 8.3. Sampling và mức log

Không ghi chi tiết mỗi request thành công ở mức `INFO` khi metric có thể đo đủ. Dùng:

- Metric/tổng hợp cho hoạt động thường ngày.
- Log có cấu trúc cho kết quả bất thường hoặc chuyển trạng thái quan trọng.
- Audit chuyên biệt cho hoạt động nhạy cảm đã xác định.
- Debug logging có scope, thời hạn, người chịu trách nhiệm và quyền xem riêng.

Khi tăng log level từ `INFO` lên `DEBUG`, cần kiểm tra thư viện HTTP, ORM, auth và SDK có tự ghi raw header, SQL parameter hoặc payload không. **Bật debug để tìm lỗi không tự tạo quyền thu thập PII hoặc secret.**

## 9. Distributed tracing và các đường lộ ngoài ý muốn

### 9.1. Trace context không phải nơi gửi danh tính người học

Trace context giúp liên kết các span giữa dịch vụ; ví dụ trace ID và parent span ID được truyền để nối đường đi yêu cầu. **Baggage** hoặc custom header có thể mang thuộc tính bổ sung qua nhiều dịch vụ, nên đặc biệt nguy hiểm nếu chứa email, role chi tiết, token hoặc hồ sơ người dùng.

Chỉ truyền những thông tin cần thiết và được phê duyệt. Không dùng trace baggage như kênh đồng bộ toàn user profile. Nếu một dịch vụ cần định danh để phân quyền, sử dụng cơ chế authentication/authorization đã thiết kế, không tin vào trường identity trong trace context để cấp quyền.

### 9.2. Span names và attributes

| Không nên | Nên cân nhắc |
| --- | --- |
| `GET /learners/L-101/grades?email=x@y` | `GET /learners/{learnerId}/grades` |
| `Auth user learner@example.test` | `Auth verify credentials` |
| `SELECT ... WHERE email='learner@...'` | `db.operation=SELECT`, query template/ID được kiểm soát |
| `exception.message=Invalid token abc...` | `error.type=InvalidCredential`, mã lỗi an toàn |
| `request.body={full submission}` | `request.content_type=application/pdf` nếu thực sự cần |

Không phải mọi thuộc tính “không có tên người” đều vô hại: một trace ID liên kết được với log chi tiết có thể là cầu nối tới thông tin cá nhân. Giới hạn quyền truy cập, hạn lưu và phạm vi correlation.

### 9.3. Exemplars và liên kết trace–metric

Một số hệ thống metrics hỗ trợ exemplar hoặc tham chiếu từ histogram sang trace. Điều này có thể hữu ích để chẩn đoán tail latency, nhưng không nên đưa user ID hoặc token vào exemplar labels. Nếu trace có thể chứa thông tin nhạy cảm, dashboard metric phải bảo đảm việc mở trace tôn trọng **quyền người xem và policy của trace backend**.

### 9.4. Sampling trước và sau thu thập

**Head sampling** quyết định sớm có thu trace hay không; nó có thể giảm dữ liệu được phát/tiếp nhận, nhưng khó biết trước request nào sẽ lỗi hoặc chậm.

**Tail sampling** có thể quyết định sau khi quan sát kết quả của trace, hữu ích để ưu tiên trace lỗi hoặc chậm. Tuy nhiên, dữ liệu có thể đã được instrument, truyền và giữ tạm ở collector trước khi bị bỏ; **tail sampling ở backend không phải minimization tại nguồn**.

Thiết kế nên kết hợp hạn chế attributes ở SDK, head sampling hợp lý và tail sampling nếu cần. Không tuyên bố “đã sampling 1%” là đã bảo vệ quyền riêng tư nếu 100% trace trước đó có thể mang payload nhạy cảm tới một điểm xử lý.

## 10. Browser telemetry, RUM và session replay

### 10.1. Thu web vitals mà không thu văn bản cá nhân

Một dashboard trải nghiệm người dùng có thể chỉ cần:

- Tên route chuẩn hóa như `/courses/{courseId}/lesson`.
- Chỉ số hiệu năng theo nhóm và thời điểm.
- Browser family/major version khi thực sự giúp tái hiện lỗi.
- Kết quả tải tài nguyên, error class đã chuẩn hóa.
- Nhóm thiết bị ở độ hạt thô, nếu có mục đích.

Không cần mặc định lấy toàn URL, referrer, query string, form values, text area, DOM snapshot hoặc lịch sử hoạt động của từng người. Có thể có các yêu cầu riêng về notice, consent, căn cứ xử lý hoặc quyền lựa chọn tùy khu vực và thiết kế; không giả định quy tắc giống nhau ở mọi nơi.

### 10.2. Session replay là loại thu thập rủi ro cao

Session replay có thể ghi tương tác, click, scroll, form, hình ảnh hoặc DOM. Dữ liệu có thể gồm:

- Email, số điện thoại, địa chỉ, bài nộp.
- Thông tin thanh toán, định danh hoặc chi tiết hỗ trợ.
- Trang tài khoản có dữ liệu của nhiều người.
- Nội dung nhạy cảm được render mà người dùng không chủ động nhập.

**Đừng mặc định bật toàn bộ màn hình cho mọi phiên.** Đánh giá có thật sự cần replay hay có thể dùng error event, web vitals, thao tác UI tổng hợp và log trạng thái.

Nếu cần replay theo mục đích đặc thù, phải thiết kế:

1. Phạm vi trang/nhóm người dùng cụ thể, hạn chế phù hợp.
2. Masking và chặn thu các trường/DOM nhạy cảm **trước khi truyền**.
3. Kiểm tra cả nội dung được render từ backend, không chỉ input field.
4. Quyền xem bản replay, audit, retention và nhà cung cấp nhận dữ liệu.
5. Test regression sau mỗi thay đổi UI để tránh trường mới bị lộ.
6. Quy trình tắt nhanh khi phát hiện thu thập ngoài phạm vi.

Masking tên field cụ thể có thể bỏ sót phần tử mới; nên chọn mặc định bảo thủ, allowlist vùng được phép nếu khả thi.

### 10.3. Client-side error reporting

Browser exception có thể đính:

- URL đầy đủ với query token.
- DOM hoặc state chứa profile.
- Local/session storage snapshots.
- Header và network request/response.
- Dữ liệu môi trường trình duyệt có khả năng fingerprint.

Chỉ gửi error class, release, stack location đã được làm sạch, route template và request/correlation reference khi đủ. Kiểm tra SDK “capture context”, breadcrumbs và network instrumentation ở cấu hình thực tế.

## 11. Security telemetry: giữ tín hiệu cần, tránh giám sát quá mức

### 11.1. Không xóa bằng chứng an ninh cần thiết

Để phát hiện brute-force, một hệ thống có thể cần tạm lưu số lần thất bại theo tài khoản hoặc network. Với thay đổi quyền quản trị, cần audit actor, đối tượng, hành động, kết quả và thời điểm. Nếu tối thiểu hóa bằng cách bỏ hết thông tin liên kết, hệ thống có thể mất khả năng phát hiện chiếm quyền hoặc điều tra sai phạm.

Cách tiếp cận đúng:

- Xác định threat model và dữ liệu tối thiểu đủ để phát hiện.
- Phân vùng bảo vệ security telemetry riêng với dashboard sản phẩm.
- Thu dữ liệu định danh chính xác **chỉ ở nơi thật sự cần**, không phát rộng sang metrics/tracing.
- Dùng TTL, hạn truy cập, điều kiện review và audit phù hợp.
- Xác định dữ liệu giữ lâu hơn để phục vụ nghĩa vụ có căn cứ, không dùng ngoại lệ cho mọi event.

### 11.2. Khóa hạn chế tạm thời và pseudonymous identifiers

Trong một số cơ chế rate limiting, có thể cần khóa gắn với tài khoản, IP hoặc thiết bị trong một cửa sổ. Có thể cân nhắc định danh ngắn hạn hoặc **HMAC với khóa quản lý riêng** để hạn chế lộ raw value trong một số hệ thống, nhưng phải hiểu:

- HMAC/pseudonymization **không mặc nhiên làm dữ liệu thành vô danh**.
- Khóa HMAC là secret, cần quyền, rotation và quy trình thay đổi.
- Tính ổn định của khóa ảnh hưởng khả năng liên kết qua thời gian.
- Thiết kế không được ngăn sự kiện security cần thiết được điều tra đúng phạm vi.
- Một đầu ra vẫn có thể có cardinality cao nếu mỗi người có một giá trị riêng.

Không đưa chuỗi hash user ID vào mọi metric label chỉ để tuyên bố đã bảo vệ riêng tư.

### 11.3. Phân tách security audit và operational log

Ví dụ event thay đổi MFA có thể cần:

```json
{
  "eventType": "authentication_factor_changed",
  "actorRef": "account-ref-protected",
  "action": "MFA_FACTOR_REMOVED",
  "outcome": "SUCCESS",
  "requestId": "req-817",
  "eventTime": "2026-11-30T07:20:00Z"
}
```

Không đưa TOTP seed, recovery code, token hoặc mật khẩu vào audit. Nếu operational log không cần `actorRef`, nó có thể chỉ giữ `eventType`, kết quả và mã request để liên kết khi được phép. **Khả năng truy ngược có kiểm soát tốt hơn là lặp nguyên định danh trên mọi stream.**

## 12. Kiến trúc filtering từ nguồn tới backend

### 12.1. Các tầng phòng vệ

```mermaid
flowchart TD
    APP["Application / Browser SDK"] -->|"Emit allowlisted fields"| AGENT["Local agent / SDK processor"]
    AGENT -->|"Chặn secret/PII vượt schema"| COL["Collector / gateway"]
    COL -->|"Route theo purpose, policy"| ROUTE{"Signal type / classification"}
    ROUTE --> MET[("Metrics: aggregate / low cardinality")]
    ROUTE --> OPS[("Operational logs/traces")]
    ROUTE --> SEC[("Protected security audit")]
    OPS --> RET["Retention + RBAC + audit"]
    MET --> RET
    SEC --> RET
    COL --> DEAD[("Retry / DLQ cần bảo vệ")]
```

**Lớp 1 — Instrumentation:** phát sinh ít field nhất; không thu raw body/header/URL chứa dữ liệu cá nhân.

**Lớp 2 — SDK/agent:** giới hạn thuộc tính, kiểm tra schema, loại dữ liệu nhạy cảm nếu SDK hỗ trợ trước khi gửi.

**Lớp 3 — Collector/gateway:** allowlist, transform, sampling và route theo mục đích/nhãn; kiểm tra cấu hình không làm lộ dữ liệu trong debug.

**Lớp 4 — Backend:** phân quyền đọc, index selection, thời hạn, phân vùng dữ liệu, export restrictions và giám sát truy cập.

**Lớp 5 — Bản sao:** queue retry, DLQ, file buffer, archive, snapshot, data lake, bản tải dashboard, vendor support và test phải có quản trị riêng.

### 12.2. Collector không phải nơi định nghĩa mục đích từ con số không

Ứng dụng và data owner phải biết mục đích trước khi instrument. Nếu không có hợp đồng trường và bên nhận, việc đẩy mọi thứ tới collector rồi “để nó tự nhận ra PII” tạo phụ thuộc vào detection không hoàn hảo.

**Mẫu thiết kế:** mỗi stream có `purpose_id` và `schema_version`; collector chỉ nhận/truyền các field đã đăng ký cho loại tín hiệu tương ứng, log vi phạm ở mức metadata thay vì lưu raw payload để điều tra.

### 12.3. Pseudocode policy ở gateway

```text
function processTelemetry(signal, streamContract):
    if streamContract is missing:
        return DROP_OR_QUARANTINE_WITHOUT_RAW_PAYLOAD

    if signal.source not authorized for streamContract:
        return DENY

    if signal.schemaVersion not supported:
        return REVIEW_SCHEMA_CHANGE

    sanitized = selectAllowlistedAttributes(signal, streamContract)
    sanitized = enforceMaxAttributeLength(sanitized)
    sanitized = removeProhibitedSecrets(sanitized)
    sanitized = normalizeRoutesAndErrorCodes(sanitized)

    if containsUnexpectedSensitiveValue(sanitized):
        alertWithSafeMetadata(signal.streamId, signal.eventId)
        return QUARANTINE_OR_DROP_BY_POLICY

    if exceedsBudget(sanitized, streamContract):
        return AGGREGATE_SAMPLE_OR_DROP_BY_PURPOSE

    return routeToApprovedRecipients(sanitized, streamContract)
```

Trong triển khai thật cần quyết định rõ **khi quarantine có được lưu raw payload không**. Với secret, phương án an toàn thường là loại khỏi luồng và chỉ ghi metadata cảnh báo; một kho quarantine chứa toàn bộ payload có thể trở thành điểm lộ lớn. Quy trình ứng phó riêng nếu cần bằng chứng phải có thẩm quyền, ranh giới và hạn giữ.

## 13. Sampling, aggregation và giới hạn thu thập

### 13.1. Sampling giải quyết điều gì?

Với một API xử lý rất nhiều request tương tự, sampling giảm số trace/log hoặc event cần lưu và phân tích. Tuy nhiên:

- Ngẫu nhiên 1% có thể bỏ sót lỗi hiếm hoặc sự kiện an ninh.
- Head sampling không biết trước outcome.
- Tail sampling có thể vẫn thu thập/truyền dữ liệu trước khi loại.
- Dữ liệu đã được sampling vẫn có thể chứa PII/secret.
- Tỷ lệ mẫu có thể gây thiên lệch nếu không đồng nhất giữa route/nhóm người dùng.

**Sampling là một phương thức giảm lượng dữ liệu, không phải kỹ thuật xóa thông tin nhạy cảm khỏi từng bản ghi.**

### 13.2. Strategy theo mục đích

| Tín hiệu | Phương án có thể phù hợp | Lưu ý |
| --- | --- | --- |
| Metrics SLO | Tổng hợp counter/histogram liên tục | Không cần identity-level labels |
| Trace request thành công thường ngày | Head sampling hoặc giới hạn theo route | Kiểm soát attributes trước sampling |
| Trace lỗi/chậm | Sampling ưu tiên lỗi hoặc tail sampling khi phù hợp | Tác động tới data-in-transit và buffer |
| Debug log chi tiết | Bật theo service/route/cửa sổ có phê duyệt | Không thu secret, tự hết hạn |
| Security audit bắt buộc | Thu sự kiện cần thiết theo policy riêng | Không sampling tùy tiện sự kiện quan trọng |
| Analytics sự kiện phổ biến | Đếm tổng hợp hoặc mẫu đại diện | Đánh giá sai số thống kê và mục đích |
| Session replay | Mặc định hạn chế, chỉ mục đích đã đánh giá | Masking trước thu, người xem/retention chặt |

### 13.3. Aggregation và độ chính xác

Đối với báo cáo học tập, “số người hoàn thành mỗi khóa theo quý” có thể được tạo từ database với query được ủy quyền, thay vì ghi một analytics event đầy đủ về từng người rồi tổng hợp sau.

Tuy nhiên, nếu mục đích là đếm **người duy nhất**, phải định nghĩa cách khử trùng lặp; không thay một phép tính cần độ chính xác bằng mẫu tùy ý rồi báo là con số chính thức. Với nhóm nhỏ, cần xem rủi ro suy luận từ số đếm và quyền phát hành.

### 13.4. Budgets như biện pháp kỹ thuật

Một tổ chức có thể định nghĩa ngân sách:

- Số loại event được phép mỗi service.
- Số field và chiều dài tối đa trên event.
- Số attributes/span và số giá trị khác nhau trên metric.
- Số trace trong một khoảng thời gian theo route/service.
- Khối lượng RUM cho từng loại trang và số người xem replay.
- Thời gian debug logging được bật trước khi tự trở về mức an toàn.

Các ngưỡng phải được chọn theo tải thật và mục đích. Không có ngân sách chung có thể áp cho mọi hệ thống. Mục đích là **phát hiện dữ liệu mới tràn vào telemetry trước khi thành thói quen**.

## 14. Mô hình thực hành Spring Boot: log và metric tối thiểu

### 14.1. Structured error code thay vì log DTO

Một endpoint học viên nộp bài nên có trạng thái kỹ thuật tách khỏi nội dung bài làm. Ví dụ code minh họa:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class SubmissionTelemetry {
    private static final Logger log =
            LoggerFactory.getLogger(SubmissionTelemetry.class);

    public void recordFailure(String safeRequestId, String errorCode) {
        // Chỉ nhận errorCode từ allowlist nội bộ, không nhận raw exception message.
        log.warn(
            "event=assessment_submission_failed route={} requestId={} errorCode={}",
            "/courses/{courseId}/submit",
            safeRequestId,
            errorCode
        );
    }
}
```

Đây là ví dụ về **giới hạn trường được log**, chưa bao gồm tất cả kiểm tra input. `safeRequestId` phải được hệ thống tạo/validate phù hợp, không chứa credential hay thông tin cá nhân; `errorCode` là enum hoặc mã được định nghĩa. Nếu thư viện logging vẫn tự in stack trace/raw request ở tầng khác, biện pháp này chưa đủ.

### 14.2. Micrometer metrics với tag hữu hạn

Trong ứng dụng Spring Boot có Micrometer, có thể tăng counter theo kết quả và route chuẩn hóa:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;

public final class SubmissionMetrics {
    private final MeterRegistry registry;

    public SubmissionMetrics(MeterRegistry registry) {
        this.registry = registry;
    }

    public void recordSubmit(String outcome) {
        String safeOutcome = switch (outcome) {
            case "success" -> "success";
            case "validation_error" -> "validation_error";
            case "dependency_error" -> "dependency_error";
            default -> "other";
        };

        Counter.builder("learning.assessment.submit.total")
                .description("Assessment submissions by bounded outcome")
                .tag("route", "/courses/{courseId}/submit")
                .tag("outcome", safeOutcome)
                .register(registry)
                .increment();
    }
}
```

Ví dụ dùng cú pháp switch expression của Java hiện đại; nếu dự án dùng phiên bản Java khác cần điều chỉnh. Metric không nhận `learnerId`, email, session ID hoặc request ID làm tag. Đối với ứng dụng lớn, có thể tạo/cached meter phù hợp để giảm overhead; phải xem cấu hình của thư viện và số series phát sinh thực tế.

### 14.3. Không thu request body trong HTTP logging

```text
Bad:
  event = login_request
  body = {"email": "...", "password": "..."}
  headers = {"Authorization": "Bearer ..."}

Better:
  event = authentication_attempt
  route = POST /auth/login
  method = password
  outcome = denied
  reason_code = invalid_credentials
  request_ref = req-123
```

Nếu cần rate limiting theo tài khoản, quản lý dữ liệu khóa chống abuse trong kho/logic được bảo vệ riêng, với hạn lưu và scope phù hợp. Không đưa raw password, mã MFA hoặc bearer token vào error log để phục vụ điều tra.

### 14.4. SQL và query observability

Các tính năng “show SQL with parameters” hoặc log ORM bind values có thể làm lộ email, token, nội dung hỗ trợ và dữ liệu học viên. Nên đo query latency, operation name, bảng/thao tác hoặc template/normalized statement ở mức phù hợp. Tránh log raw bind parameters trong production.

Việc tắt tham số trong SQL log phải đi cùng kiểm tra logging ở driver, connection pool, APM agent và database audit; không phải chỉ một cờ cấu hình của ứng dụng.

## 15. Mẫu telemetry contract và data governance

### 15.1. Cấu hình minh họa theo mục đích

```yaml
telemetry_collection_policy:
  policy_id: OBSERVABILITY-MINIMIZATION-V1
  owner: platform-observability
  default_unknown_field: DROP
  streams:
    - stream_id: http_request_metrics
      purpose_id: service_reliability_slo
      signal: metrics
      allowed_dimensions:
        - service
        - route_template
        - http_status_class
        - environment
      prohibited_dimensions:
        - user_id
        - email
        - session_id
        - full_url
        - authorization_header
      aggregation: request_counter_and_latency_histogram
      retention_policy_ref: metrics-slo-lifecycle

    - stream_id: submission_error_log
      purpose_id: technical_error_diagnosis
      signal: logs
      allowed_fields:
        - timestamp
        - event_type
        - request_id
        - service
        - route_template
        - error_code
      prohibited_fields:
        - request_body
        - learner_email
        - submission_content
        - token
      recipient: approved_operational_logging
      retention_policy_ref: operational-log-lifecycle

    - stream_id: factor_change_audit
      purpose_id: security_accountability
      signal: security_audit
      allowed_fields:
        - timestamp
        - actor_ref
        - account_ref
        - action
        - outcome
        - request_id
      prohibited_fields:
        - otp
        - totp_secret
        - password
        - recovery_code
      recipient: protected_security_audit
      retention_policy_ref: security-audit-lifecycle
  review_triggers:
    - new_attribute
    - sdk_configuration_changed
    - new_vendor_or_destination
    - debug_mode_enabled
    - incident_or_sensitive_data_detection
```

Đây là **mẫu chính sách khái niệm**, không phải cấu hình sẵn có cho Micrometer, OpenTelemetry Collector hay một nhà cung cấp APM. Mỗi trường `allowed_*` cần được triển khai vào SDK, app, pipeline hoặc collector bằng cơ chế thực tế; một file YAML không tự chặn sự kiện nếu không có điểm thực thi.

### 15.2. Bản ghi kiểm soát một stream

```json
{
  "streamId": "submission_error_log",
  "schemaVersion": 2,
  "purposeId": "technical_error_diagnosis",
  "classification": "INTERNAL",
  "dataCategories": ["technical_error_metadata"],
  "source": "learning-api",
  "recipient": "approved_operational_logging",
  "retentionPolicyRef": "operational-log-lifecycle",
  "lastPolicyReview": "2026-11-30",
  "status": "ENFORCED",
  "evidenceRef": "telemetry-schema-review-18"
}
```

Những giá trị là minh họa, không phản ánh cấu hình của hệ thống thật. Khi lưu trạng thái `ENFORCED` cần có bằng chứng như test, kiểm tra pipeline và ACL thực tế, không chỉ cờ tự khai.

### 15.3. Sơ đồ trách nhiệm

| Vai trò | Quyết định và kiểm soát |
| --- | --- |
| Product/data owner | Mục đích thu analytics và phạm vi dữ liệu người dùng |
| Platform/SRE | SLO, metrics, traces/logs cần cho vận hành; budget |
| Security | Security audit, detection, bảo vệ integrity và truy cập |
| Privacy/legal theo phạm vi | Điều kiện xử lý cá nhân, hợp đồng/vùng pháp lý và quyền yêu cầu |
| Engineering | Implement SDK instrumentation và schema allowlist |
| Data governance | Taxonomy, inventory, retention và owner |
| Vendor management | Nơi nhận, phụ xử lý, quyền sử dụng, lưu/giữ/xóa |
| Reviewer/auditor | Kiểm tra cấu hình hoạt động và bằng chứng |

Không mặc định rằng vì SRE quản lý collector nên mọi dữ liệu mà SDK có khả năng gửi đều cần được thu, hoặc vì security muốn audit nên toàn bộ nội dung nghiệp vụ phải được chuyển sang SIEM.

## 16. Retention, truy cập và vòng đời telemetry

### 16.1. Thời hạn khác nhau theo signal

| Stream | Nhu cầu vòng đời | Câu hỏi |
| --- | --- | --- |
| High-resolution metrics | Điều tra tức thời, SLO theo kỳ | Có thể roll-up và xóa dữ liệu độ phân giải cao sớm hơn không? |
| Debug logs | Chẩn đoán một sự cố trong phạm vi | Có thể giới hạn thời gian bật và TTL chặt không? |
| Application error logs | Xác định lỗi, so sánh phiên bản | Có cần raw message hay chỉ error class và reference? |
| Distributed traces | Điều tra latency, dependency | Giữ bao lâu cho nhu cầu phân tích sự cố? |
| RUM và product analytics | Đo trải nghiệm, phễu hoạt động | Cần event cá nhân hay dữ liệu theo nhóm? |
| Security audit | Truy vết hành động quan trọng | Có nghĩa vụ giữ và bảo vệ integrity khác log vận hành không? |
| Incidents/evidence | Điều tra trường hợp cụ thể | Phạm vi, phê duyệt, lý do giữ và mốc rà soát? |

Không đặt một TTL duy nhất cho mọi stream. Không đưa ra thời gian lưu cố định nếu chưa đánh giá mục đích, quy định và khả năng điều tra; nhiều hệ thống có dữ liệu nóng/lạnh, archive, snapshot và bản sao bên cung cấp dịch vụ.

### 16.2. Roll-up thay cho giữ raw vô hạn

Với metric, có thể giữ dữ liệu độ phân giải cao trong thời gian cần thiết để chẩn đoán, sau đó chuyển thành số liệu theo giờ/ngày nếu đủ mục đích. Nếu việc chuyển đổi đã được thiết kế đúng, giữ **aggregate** có thể giảm dữ liệu và chi phí dài hạn.

Nhưng phải xem:

- Việc gộp có giữ được thông tin SLO/tail latency cần thiết không?
- Có nhóm quá nhỏ tạo nguy cơ nhận diện không?
- Có bản raw khác vẫn được giữ trong warehouse hay backup không?
- Các dashboard có tự động hiển thị dữ liệu chi tiết cho nhiều người hơn không?

### 16.3. Truy cập log cũng là một quyết định riêng

Người xem dashboard availability không nhất thiết cần quyền tìm log audit MFA theo tài khoản. Có thể tách:

- Metric dashboard chung theo service.
- Operational logs theo nhóm SRE/engineering được giao.
- Traces theo phạm vi điều tra.
- Security audit theo người có nhiệm vụ, có audit truy cập.
- Evidence của sự cố theo ticket/điều kiện được phê duyệt.

Nhãn phân loại và category tag phải điều khiển **ai tìm kiếm, export, tải và chia sẻ telemetry**, không chỉ ai được ingest.

### 16.4. Xóa và các bản sao

Khi một yêu cầu xóa hợp lệ hoặc retention đến hạn:

1. Xác định stream, đối tượng, thời gian và các reference có thể liên kết.
2. Kiểm tra nghĩa vụ/ngoại lệ cụ thể như security audit hoặc hồ sơ sự cố cần giữ.
3. Xác định dữ liệu ở agent buffer, collector, queue/DLQ, backend, index, dashboard export, archive và vendor.
4. Thực hiện xóa, giảm định danh hoặc hết hạn theo khả năng và chính sách từng nơi.
5. Kiểm tra dữ liệu dẫn xuất như aggregation, correlation tables và tập huấn luyện/kiểm thử nếu có.
6. Đánh giá các snapshot/backup không thể xóa từng bản ghi và quy trình restore.
7. Ghi bằng chứng và giới hạn đã xử lý; không hứa “xóa khỏi mọi nơi ngay” nếu chưa xác minh.

**Giảm dữ liệu ngay lúc thu là chiến lược rẻ và hiệu quả hơn** so với cố truy tìm một chuỗi nhạy cảm đã chảy qua nhiều hệ thống có retention khác nhau.

## 17. Telemetry từ nhà cung cấp và bên thứ ba

### 17.1. SDK có thể thu nhiều hơn cấu hình trực tiếp của app

Khi tích hợp APM, error tracker, session replay hoặc analytics SaaS, cần đánh giá:

- SDK mặc định thu gì, gửi khi nào và tới endpoint nào?
- Có gửi request/response headers, query string, DOM hay breadcrumbs không?
- Có tự tạo định danh người dùng hoặc thiết bị bền vững không?
- Dữ liệu có bị lưu ở nhiều khu vực hoặc chuyển tới subprocessor không?
- Vendor có dùng dữ liệu để cải thiện dịch vụ/huấn luyện không, nếu không được phép?
- Có API xóa, retention, giới hạn truy cập, log truy cập và điều kiện hợp đồng không?
- Cần tắt tính năng nào ở production, test, admin portal, trang nhập mật khẩu?

Không coi lời mô tả “ẩn danh” của SDK là bằng chứng đủ. Kiểm tra payload phát ra và hợp đồng trên dữ liệu thực tế được phép thử; định danh đã hash có thể vẫn liên kết được.

### 17.2. Không mở egress chỉ để “phòng khi debug”

Với một backend vận hành trong mạng được kiểm soát, có thể gửi metric/log đã tối thiểu hóa tới collector nội bộ trước khi quyết định route. Nếu không có nhu cầu/điều kiện phù hợp, không cần cho phép mọi agent gửi raw telemetry trực tiếp đến endpoint bên ngoài.

Điều này giúp xây dựng **ranh giới thu thập rõ ràng** và theo dõi dữ liệu đi đâu. Tuy nhiên collector nội bộ vẫn cần quyền, retention và bảo vệ; nó không tự khiến dữ liệu trở nên an toàn.

### 17.3. Kiểm soát export từ backend telemetry

Một dashboard có chức năng `Download all events` có thể tạo bản sao dữ liệu cá nhân, ngay cả khi hệ thống không ghi raw body. Cần policy theo nhãn, quyền export, purpose và người nhận, cùng audit và TTL bản xuất. Người được xem số liệu tổng hợp không mặc định được tải toàn danh sách event.

## 18. Tình huống xuyên suốt: nền tảng học tập Spring Boot

### 18.1. Bối cảnh trước khi tối thiểu hóa

Hệ thống có:

- `auth-service`: đăng nhập, MFA, reset mật khẩu.
- `course-service`: hiển thị bài học và tiến độ.
- `assessment-service`: nộp bài và chấm điểm.
- `certificate-service`: cấp chứng chỉ.
- `web-client`: RUM và analytics.
- Các thành phần quan sát: agent, collector, metric/log/trace backend và một dịch vụ phát hiện an ninh.

Sau một đợt sự cố, nhóm bật:

| Nguồn | Cấu hình dư thừa | Vấn đề |
| --- | --- | --- |
| Auth HTTP logs | Log toàn header/body đăng nhập | Token, cookie, password/OTP có thể bị lộ |
| Trace | Span name chứa email học viên | PII nhân bản qua các dịch vụ |
| API metrics | Tag `learner_id` | Cardinality lớn, dễ liên kết |
| Assessment error | Serialize toàn DTO bài nộp | Lộ nội dung bài làm trong log |
| Web analytics | Gửi full URL và form values | PII, query token và theo dõi vượt nhu cầu |
| Session replay | Bật toàn bộ trang kể cả trang hồ sơ | Ghi hình dữ liệu cá nhân và nội dung người dùng |
| Warehouse | Copy log thô để tạo dashboard | Bản sao mới, quyền rộng và retention không rõ |
| Support ticket | Đính kèm log và screenshot production | Bản sao ngoài luồng telemetry chính |

### 18.2. Thiết kế lại theo mục đích

| Mục tiêu | Thu thập cần thiết | Không đưa vào |
| --- | --- | --- |
| SLO của API | Route chuẩn hóa, method, status class, histogram latency | Email, user ID, raw URL, body |
| Tỷ lệ nộp bài lỗi | Event type, error code, request ref, service | Bài làm và thông tin liên hệ |
| Phát hiện brute-force | Counters theo scope phù hợp, outcome, cửa sổ thời gian | Password và OTP, log mọi form input |
| Điều tra đổi MFA | Audit actor/account refs, action, outcome, time | TOTP seed, recovery code |
| RUM về tốc độ trang học | Route template, web vitals, browser family khi cần | Full DOM, form values, query token |
| Báo cáo số lượt hoàn thành | Aggregate có định nghĩa và kiểm tra nhóm nhỏ | Sự kiện cá nhân chi tiết nếu không có mục đích |
| Điều tra một sự cố hiếm | Debug scope giới hạn, request ref, safe error details | Raw payload không được phép, logging vô thời hạn |

### 18.3. Mục tiêu thay đổi đo được

Đội dự án có thể định nghĩa:

1. **0 trường bí mật xác thực** trong telemetry được phép (mục tiêu kiểm soát và test, không là tuyên bố không bao giờ có lỗi).
2. Metric không có nhãn định danh người dùng/phiên hoặc URL động.
3. Mỗi stream có purpose, owner, schema, recipient và retention.
4. Giảm số series và lưu lượng bằng route chuẩn hóa/aggregation mà vẫn đáp ứng SLO.
5. Mọi tính năng RUM/replay có cấu hình thu thập, masking và review theo trang.
6. Không dùng raw log trong kho BI chỉ để tính số liệu tổng hợp.
7. Debug tạm có lịch tự tắt và audit người bật.
8. Có bài test đối chiếu các điểm phát sinh/collector/vendor, không chỉ test logger của ứng dụng.

### 18.4. Sự cố A — token rò qua exception message

Một HTTP client nhận lỗi từ nhà cung cấp SSO. Exception message chứa raw URL có query token và được logger ghi tự động, rồi chuyển tới APM.

**Xử lý:**

1. Giới hạn tiếp tục phát sinh và lọc thông điệp lỗi tại nguồn/agent theo quy trình.
2. Xác định loại credential, thời hạn và phạm vi bị ảnh hưởng; thực hiện thu hồi/rotation nếu cần.
3. Rà soát log/APM, queue, snapshot và bản export mà tổ chức kiểm soát; xử lý retention/xóa hoặc hạn quyền.
4. Cập nhật error handling: log error type và request ref, không log raw URL.
5. Thêm regression test cho query chứa token, header Authorization và exception có input.
6. Lưu bằng chứng điều tra theo quyền và thời hạn; không dán token vào ticket.

Chỉ sửa logger **không xóa được dữ liệu đã gửi** vào các kho trước đó.

### 18.5. Sự cố B — metrics tăng hàng triệu series

Một thay đổi code gắn `user_id` vào tag của histogram độ trễ. Sau đó metric backend báo chi phí và memory tăng mạnh.

**Nguyên nhân kép:** cardinality không giới hạn và dữ liệu liên kết cá nhân tràn vào hệ thống metrics.

**Khắc phục:** loại `user_id` khỏi metric tags, thay bằng `route_template` và `status_class`, rà soát retention/series đã tạo, thêm test kiểm tra allowed label keys và cảnh báo cardinality budget. Nếu thực sự cần phân tích riêng nhóm người học, tạo phép phân tích có purpose và phân quyền riêng, không dùng metric toàn hệ thống như kho dữ liệu hành vi.

### 18.6. Sự cố C — session replay ghi nội dung bài làm

SDK RUM mặc định capture phần DOM có text area chứa đáp án của học viên. Dù đội ứng dụng đã tắt input-value logging trong Spring Boot, dữ liệu vẫn rời trình duyệt qua một SDK khác.

**Khắc phục:** xác định trang có nội dung nhạy cảm, ngừng replay/thu thập ngoài phạm vi, cấu hình chặn trước khi truyền, kiểm tra payload trên trình duyệt thử nghiệm, rà soát nhà cung cấp và bản replay đã lưu, đánh giá trách nhiệm/thông báo phù hợp. Đây là bài học rằng **cần kiểm kê mọi nguồn telemetry chứ không chỉ backend logs**.

### 18.7. Thiết kế hoàn chỉnh sau tối thiểu hóa

```mermaid
flowchart LR
    WEB["Web UI: vitals được giới hạn"] --> RUM["Approved RUM ingress"]
    AUTH["Auth service"] --> INS["Allowlisted instrumentation"]
    COURSE["Course/Assessment service"] --> INS
    CERT["Certificate service"] --> INS
    INS --> COL["Collector: validate/filter/route"]
    RUM --> COL
    COL --> MET[("Metrics: aggregate")]
    COL --> OPS[("Ops logs/traces: limited")]
    COL --> AUD[("Protected audit: purpose-specific")]
    MET --> DASH["SLO dashboards"]
    OPS --> DEV["SRE/Engineering có quyền"]
    AUD --> SEC["Security team có quyền"]
    COL --> POLICY["Telemetry contracts / monitoring"]
```

Đường telemetry phải được kiểm tra thêm ở các nhánh ít thấy trong sơ đồ như vendor buffers, DLQ, debug dumps, backup và file xuất.

## 19. Testing và kiểm chứng collection minimization

### 19.1. Ma trận test

| Ca thử | Điều cần kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Login có password, OTP, bearer token | Logger, HTTP instrumentation, agent và collector | Không phát các giá trị bí mật |
| Request URL chứa email hoặc reset token | Span name, HTTP log, RUM | Chỉ route template/URL đã an toàn |
| Exception chứa raw input | Error event, stack trace | Không sao chép input nhạy cảm |
| Nộp bài có văn bản riêng tư | Request DTO, error log, APM | Không có nội dung bài làm trong telemetry |
| Thêm field mới vào event | Schema validation | Field chưa duyệt không tự đi vào pipeline |
| Thêm tag `learner_id` vào metric | Metric validation/cardinality budget | Bị phát hiện/ngăn hoặc cảnh báo |
| Tracing baggage có email | Propagation và collector | Không truyền/trữ thuộc tính ngoài policy |
| OCR/session replay trang hồ sơ | DOM masking và SDK network payload | Không truyền nội dung hồ sơ nhạy cảm |
| Debug mode bật theo ticket | Thời hạn, người duyệt, payload | Tự hết hạn; vẫn không log secret |
| Collector không khả dụng | Buffer/retry/DLQ | Không tạo bản raw bí mật hoặc public fallback |
| Metrics sampling/roll-up | Chất lượng SLO và nhóm nhỏ | Đủ tín hiệu, không suy diễn sai kết quả |
| Security audit thay MFA | Integrity, actor/action/outcome, quyền | Có chứng cứ cần thiết, không có secret |
| Vendor export dashboard | Quyền và bản xuất | Không cho người chỉ có quyền metrics tải audit chi tiết |
| Hết retention | Hot index, archive, backup và vendor | Xử lý theo policy, trạng thái thực tế được xác minh |
| Restore snapshot cũ | Quyền, retention, trường đã cấm | Không tái mở đường truy cập hay phát dữ liệu cũ ngoài policy |
| Tập test/training cho detector | Tài liệu/bản ghi nguồn | Không copy credential hoặc hồ sơ thật không có mục đích |

Test nên tạo **chuỗi giả lập** có định dạng tương tự secret và PII, không dùng mật khẩu hoặc token production. Đối với việc kiểm tra không ghi field, cần xem cả **payload ra khỏi nguồn và nơi nhận thực tế** bằng phương pháp thử có quyền, không chỉ tìm một câu log trong code.

### 19.2. Kiểm chứng negative và positive

**Negative test:** xác nhận những gì **không được xuất hiện** (password, body, user ID tag, URL query, DOM nhạy cảm).

**Positive test:** xác nhận hệ thống **vẫn quan sát được** những gì cần cho công việc (tỷ lệ 5xx theo route, p95/p99 latency, timeout dependency, số lần đăng nhập thất bại theo phạm vi được bảo vệ, audit thay MFA).

Nếu chỉ chạy negative test rồi xóa sạch telemetry, đội vận hành có thể mất khả năng phục hồi sự cố. Nếu chỉ chạy positive test, việc thêm payload nhạy cảm vẫn có thể bị bỏ qua.

### 19.3. Mẫu test schema theo allowlist

```text
assert keys(metric.tags)
    subsetOf {"service", "route_template", "status_class", "environment"}

assert keys(assessmentErrorEvent)
    subsetOf {"event_type", "timestamp", "request_id",
              "service", "route_template", "error_code"}

assert not containsSecrets(telemetryPayload)
assert not containsRawRequestBody(telemetryPayload)
assert telemetryContract.hasPurposeAndRetention()
```

Đây là **pseudocode test**, không phải khẳng định rằng một bộ quét secret có thể nhận ra mọi bí mật. Cần kết hợp cấu trúc code, schema, kiểm tra cấu hình SDK và dữ liệu thử nghiệm có chủ đích.

## 20. Chỉ số vận hành và review thay đổi

### 20.1. Đo lượng và chất lượng

| Chỉ số | Đo gì? | Không nên hiểu sai |
| --- | --- | --- |
| Số telemetry streams có purpose/owner | Mức bao phủ inventory | Có record chưa bảo đảm policy được thực thi |
| Tỷ lệ field theo allowlist | Kiểm soát schema | Không bảo đảm giá trị trong field an toàn nếu text tự do |
| Số phát hiện secret/PII trong pipeline | Cảnh báo rò dữ liệu | Không phát hiện không chứng minh không có rò |
| Cardinality/series per metric | Chi phí và độ hạt | Ít series không luôn bảo đảm đủ SLO |
| Bytes/events per request | Khối lượng thu | Giảm bytes chưa chắc giảm dữ liệu nhạy cảm |
| Error/trace diagnostic coverage | Tính hữu ích vận hành | Coverage cao với raw payload không phải mục tiêu |
| Debug mode duration | Giới hạn xử lý tạm | Thời hạn ngắn không miễn yêu cầu bảo vệ secret |
| Số session replay có phê duyệt | Quy mô thu nhạy cảm | Số ít vẫn cần masking và quản trị |
| Tỷ lệ streams có retention/ACL đúng | Khả năng quản trị | Cấu hình cần kiểm tra ở nơi nhận và bản sao |
| Số vendor/destination nhận dữ liệu | Diện chia sẻ | Giảm nơi nhận chưa đủ nếu mỗi nơi nhận full payload |
| Thời gian khắc phục dữ liệu nhạy cảm bị log | Khả năng ứng phó | Cần tính các bản đã phát sinh trước khi sửa |

### 20.2. Trigger review

Những thay đổi nên kích hoạt xem lại telemetry contract:

- Thêm event type/field hoặc tag metric.
- Cập nhật SDK/agent, framework, HTTP logging filter hoặc APM config.
- Bật distributed tracing, baggage, session replay, crash capture hoặc SQL parameter logging.
- Ra mắt tính năng có dữ liệu cá nhân mới, như xác minh giấy tờ hoặc câu trả lời mở.
- Chuyển service qua collector/vendor/region mới.
- Tăng log level hoặc bật debug cho nhiều request.
- Đổi retention, cấp quyền dashboard/export hoặc dùng dữ liệu cho mục đích mới.
- Phát hiện bí mật trong log, biến động cardinality, phản ánh từ người dùng.

Không thay cấu hình thu thập ở production mà không ghi nhận nguồn thay đổi, người phê duyệt phù hợp, kiểm thử và phương án rollback đối với tình huống rủi ro.

### 20.3. Chỉ số cân bằng

Một giải pháp tốt nên đồng thời:

1. Giảm dữ liệu cá nhân và secret thu thập/lan truyền.
2. Giữ đủ khả năng theo dõi SLO và chẩn đoán lỗi.
3. Không làm mất audit và security detection thật sự cần.
4. Giảm cardinality, lưu lượng và chi phí hợp lý.
5. Bảo đảm retention, quyền export và xóa vận hành đúng.

Không dùng riêng **“số GB đã giảm”** làm mục tiêu duy nhất; có thể giảm các log vô hại nhưng vẫn để một token nhạy cảm lọt vào trace.

## 21. Các nhầm lẫn thường gặp

| Nhầm lẫn | Vấn đề | Cách làm phù hợp |
| --- | --- | --- |
| “Thu hết rồi redact sau là đủ.” | Bí mật đã qua SDK, agent, mạng và buffer | Giảm field ngay ở nguồn, collector là lớp bổ sung |
| “Log chỉ lưu trong nội bộ nên không cần minimization.” | Nhiều người, hệ thống, backup hoặc vendor có thể truy cập | Phân loại log, purpose, ACL, retention và export |
| “Hash email thì hoàn toàn vô danh.” | Có thể bị dò hoặc liên kết bằng khóa | Đánh giá pseudonymization, không tự hạ nhãn |
| “Trace ID là thông tin cho phép đọc mọi dữ liệu.” | Trace là tham chiếu, không phải authorization | Phân quyền trace/log theo purpose và role |
| “Baggage là nơi chia sẻ user profile thuận tiện.” | Lan truyền PII tới nhiều dịch vụ | Chỉ truyền thuộc tính được phép, không dùng làm chứng cứ phân quyền |
| “Sampling 1% nghĩa là riêng tư.” | 1% vẫn có thể chứa secret; tail sampling đã thu trước | Loại secret, giới hạn nguồn và đường truyền |
| “Metrics có user ID giúp debug hơn.” | Cardinality và khả năng theo dõi cá nhân tăng mạnh | Aggregate theo route/status; correlation riêng có quyền |
| “Không thấy PII trong log nghĩa là an toàn.” | Có thể nằm ở trace, replay, crash, queue, vendor | Kiểm kê mọi nguồn và điểm nhận |
| “Debug là ngoại lệ được log password.” | Secret lộ có thể trực tiếp chiếm quyền | Chỉ dùng mã lỗi, tham chiếu và dữ liệu được phê duyệt |
| “Không thu IP thì không phát hiện được tấn công.” | Có những detection thực sự cần tín hiệu mạng | Thu tối thiểu trong security flow riêng có TTL/quyền |
| “Audit và product analytics có cùng retention.” | Mục đích/nghĩa vụ khác nhau | Hợp đồng và retention theo từng signal |
| “Session replay đã mask input thì không có PII.” | DOM text và phần dữ liệu render có thể nhạy cảm | Cấu hình/trắc nghiệm từng trang, mask trước truyền |
| “Metric backend không phải dữ liệu cá nhân.” | Tags/series có thể chứa định danh | Kiểm soát cardinality và category |
| “Tắt instrumentation SDK là đủ xử lý log đã lộ.” | Dữ liệu trước đó vẫn ở backend/backup/vender | Ứng phó sự cố và quản lý bản sao |
| “Retention của nguồn tự áp cho mọi telemetry dẫn xuất.” | Index, queue và vendor có thời hạn khác | Quản trị vòng đời theo từng nơi nhận |
| “Càng ít log thì càng an toàn.” | Có thể không phát hiện abuse/sự cố | Giữ telemetry đủ mục đích, tách security audit |

## 22. Bài tập thực hành

Một ứng dụng Spring Boot vận hành hệ thống học tập có ba luồng: đăng nhập, nộp bài và xem video bài giảng. Hiện tại:

- Backend HTTP logging ghi header và body với mọi request.
- Micrometer có tag `userId`, `fullPath`, `status`.
- Distributed tracing thêm `learnerEmail` vào mỗi span và truyền qua baggage.
- Browser SDK thu toàn URL, DOM snapshot và session replay mặc định.
- Security team dùng log đăng nhập để phát hiện brute-force.
- Data team sao chép log thô sang warehouse để tính tỷ lệ học viên hoàn thành khóa.
- Hệ thống support tải file log vào ticket.

### Yêu cầu

1. Lập inventory tất cả nguồn và nơi nhận telemetry, gồm SDK, agent, collector, queue, dashboard, warehouse, vendor, backup và ticket.
2. Gắn `purpose_id` cho từng stream; nêu stream nào đang trộn hai mục đích.
3. Tạo purpose–field matrix cho SLO, debug nộp bài, brute-force detection và báo cáo hoàn thành.
4. Chỉ ra ít nhất mười field không nên phát trên các stream đang có.
5. Thay `fullPath` thành `route_template` và giải thích lợi ích.
6. Với 4 method, 5 status class và 50.000 user IDs, tính số tổ hợp series lý thuyết nếu gắn cả ba chiều; so với phương án dùng 25 route templates.
7. Thiết kế log nộp bài thất bại không chứa nội dung bài làm nhưng vẫn tìm được mã lỗi.
8. Nêu cách giữ tín hiệu chống brute-force trong security flow mà không log password, OTP hoặc raw body.
9. Giải thích khác nhau giữa head sampling và tail sampling về thời điểm dữ liệu đã được thu.
10. Đề xuất kiểm soát cho RUM/session replay ở trang hồ sơ và trang soạn bài.
11. Viết schema allowlist cho một metric và một log event, có source, purpose, owner, retention.
12. Thiết kế kiểm thử khi developer vô tình thêm email vào trace baggage.
13. Nêu cách xây dashboard hoàn thành khóa từ dữ liệu nghiệp vụ tổng hợp thay vì lưu raw log.
14. Mô tả ứng phó khi token thật đã lọt vào log của APM vendor.
15. Thiết kế retention, quyền truy cập, export policy và khả năng xử lý xóa cho ba loại stream.
16. Nêu các chỉ số để chứng minh telemetry đã giảm PII mà vẫn duy trì chất lượng quan sát.

### Gợi ý đối chiếu

Với ví dụ ở câu 6, `4 × 5 × 50.000 = 1.000.000` tổ hợp series lý thuyết khi có `userId`; dùng 25 route templates sẽ còn `4 × 5 × 25 = 500`, nếu các tag khác không thay đổi. Không dùng kết quả này để suy ra dung lượng thực tế nếu chưa biết phân bố traffic và backend.

Một phương án tốt phải **giảm phát sinh thông tin cá nhân trước khi vào telemetry**, giữ đúng metric/log/audit để tìm lỗi và phát hiện tấn công, bảo vệ điểm thu và nơi nhận, có retention và khả năng xử lý bản sao đã tồn tại. “Đã bật sampling” hoặc “đã hash email” không phải đáp án đầy đủ.

### Checklist triển khai Giảm dữ liệu telemetry

- [ ] Đã kiểm kê logs, metrics, traces, security audit, analytics, RUM, replay, crash và debug dumps.
- [ ] Mỗi stream có purpose, owner, schema version, nơi nhận và retention.
- [ ] Đã phân biệt sự kiện nghiệp vụ chính với telemetry vận hành.
- [ ] Không mặc định log request/response body hoặc sensitive headers.
- [ ] Có allowlist trường tại nơi phát sinh và kiểm tra ở collector/backend.
- [ ] Password, OTP, recovery code, bearer token và signing secret không được đưa vào telemetry.
- [ ] Không dùng email, user ID, session ID, raw URL hoặc request ID làm metric label.
- [ ] Route/span names được chuẩn hóa; không chứa path/query cá nhân.
- [ ] Trace baggage và custom headers đã được kiểm tra lan truyền.
- [ ] Error events dùng mã lỗi an toàn thay vì raw input/exception message khi có thể.
- [ ] Đã đánh giá PII/secret trong SQL bind params, logs của thư viện, APM và crash capture.
- [ ] Sampling/aggregation được chọn theo purpose, không coi là thay thế redaction và quyền.
- [ ] Security audit giữ tín hiệu cần thiết, không thu bí mật xác thực.
- [ ] Browser SDK không tự thu DOM, form, query string hoặc replay rộng ngoài chính sách.
- [ ] Session replay có kiểm soát thu/masking trước khi truyền, test theo trang và quyền xem chặt.
- [ ] Collector, retry buffer, queue, DLQ, archive và vendor được kiểm kê/giới hạn.
- [ ] Backend telemetry được phân quyền theo signal/category, không mặc định một quyền cho tất cả.
- [ ] Debug logging có scope, người chịu trách nhiệm và hạn tự tắt.
- [ ] Đã xác định lifecycle cho raw events, roll-up, index, archive, backup và bản export.
- [ ] Có test âm tính chống PII/secret và test dương tính bảo đảm đủ SLO/security evidence.
- [ ] Có kiểm tra khi thay SDK, thêm event/field, đổi vendor, bật logging và phát hiện data leak.
- [ ] Có quy trình ứng phó khi dữ liệu nhạy cảm đã vào telemetry, xử lý bản sao và bằng chứng đóng.

## 23. Ghi nhớ

**Giảm dữ liệu telemetry là thiết kế đo lường vừa đủ, không phải xóa toàn bộ tín hiệu quan sát.** Một hệ thống tốt xác định mục đích trước, chọn độ hạt phù hợp, tránh phát thông tin nhạy cảm tại nguồn, phân luồng security audit riêng và chỉ lưu/cho truy cập trong thời hạn cần thiết. **“Không thu” mạnh hơn “đã thu rồi cố che”, nhưng vẫn cần kiểm chứng đủ khả năng chẩn đoán và bảo vệ an ninh.**

Trong `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`, quy trình cốt lõi là **inventory telemetry → purpose–field contract → allowlist và giảm độ hạt ở instrumentation → sampling/aggregation hợp lý → lọc và phân loại theo người nhận → hạn chế dashboard/export → retention, xóa, log, backup, dữ liệu kiểm thử và review liên tục**. Hãy đo thành công qua cả **mức giảm dữ liệu nhạy cảm lẫn chất lượng vận hành**, thay vì chỉ giảm số dòng log hoặc số GB.

**Tài liệu tham khảo định hướng:** OpenTelemetry concepts về signals, attributes và context propagation; Micrometer metrics instrumentation; OWASP Logging Cheat Sheet và các hướng dẫn bảo vệ dữ liệu nhạy cảm trong log; NIST Privacy Framework về minimization và quản trị rủi ro; NIST SP 800-53 về audit, access control và bảo vệ thông tin. Các event, cấu hình, mã Java và số liệu trong bài phục vụ học tập; khi triển khai phải xác minh phiên bản framework/SDK, schema thực tế, chính sách tổ chức và nghĩa vụ áp dụng.
