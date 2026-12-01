# Telemetry data: Phân loại và tối thiểu hóa dữ liệu quan sát hệ thống

Khi một ứng dụng hoạt động, nó không chỉ tạo dữ liệu nghiệp vụ. Máy chủ, trình duyệt, SDK, API gateway, message broker và công cụ giám sát còn phát sinh **telemetry data**: log, metrics, traces, sự kiện chẩn đoán, dữ liệu lỗi và tín hiệu về cách hệ thống được sử dụng. Chúng giúp phát hiện lỗi, đo hiệu năng, bảo vệ tài khoản và vận hành dịch vụ. Nhưng telemetry cũng có thể chứa địa chỉ IP, mã tài khoản, chuỗi truy vấn, định danh phiên, nội dung request hoặc thậm chí credential nếu hệ thống ghi nhận thiếu kiểm soát.

Do đó, câu “đây chỉ là log kỹ thuật” **không đủ để quyết định được phép thu thập, chia sẻ hay giữ bao lâu**. Telemetry phải được xem là một nhóm tài sản dữ liệu có mục đích, nguồn, phân loại, người chịu trách nhiệm và vòng đời riêng.

Bài học thuộc chương **Nhóm dữ liệu** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module là thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử xuyên suốt vòng đời.

Sau bài học, người học có thể:

- Nhận diện các loại telemetry, phân biệt với dữ liệu nghiệp vụ, audit và dữ liệu phân tích.
- Chỉ ra những trường có thể là thông tin cá nhân, bí mật kỹ thuật hoặc dữ liệu nhạy cảm khi xuất hiện trong telemetry.
- Lập inventory và data map cho telemetry từ nơi phát sinh đến hệ thống quan sát và bản sao.
- Áp dụng **thu thập tối thiểu tại nguồn**, cấu trúc trường cho phép, che dữ liệu, giảm độ chi tiết và phân quyền theo mục đích.
- Thiết kế sampling, aggregation, retention và xóa mà vẫn bảo đảm khả năng xử lý sự cố.
- Kiểm thử các con đường rò rỉ qua log, trace, metric label, crash report, SDK, export, backup và môi trường test.

## 1. Telemetry data là gì?

**Telemetry data** là dữ liệu mô tả trạng thái, hành vi hoặc hiệu quả hoạt động của một hệ thống, dịch vụ, thiết bị hoặc ứng dụng; thường được tạo tự động và chuyển tới thành phần thu thập/quan sát để theo dõi, chẩn đoán, phân tích hoặc phát hiện bất thường.

Ví dụ, một request đăng nhập có thể tạo ra:

- Một log ghi thời điểm, endpoint và kết quả xác thực.
- Một metric tăng bộ đếm số lần đăng nhập thất bại.
- Một trace ghi thời gian xử lý qua API gateway, auth service và database.
- Một sự kiện an ninh báo số lần thử đăng nhập vượt ngưỡng.
- Một crash report nếu ứng dụng gặp lỗi trong luồng xác thực.

Dù cùng bắt nguồn từ một thao tác, **mục đích và dữ liệu tối thiểu cần thiết của từng tín hiệu không giống nhau**.

### 1.1. Những dạng telemetry phổ biến

| Dạng | Mô tả | Ví dụ dữ liệu | Nguy cơ thường gặp |
|---|---|---|---|
| **Log** | Bản ghi sự kiện dạng dòng/văn bản hoặc cấu trúc | Timestamp, service, error code, request ID | In payload, token, email, nội dung ngoại lệ |
| **Metric** | Đại lượng số theo thời gian, thường có nhãn | Latency p95, request count, CPU usage | Đưa user ID, email hoặc session ID vào label |
| **Distributed trace** | Chuỗi span diễn tả hành trình xử lý qua dịch vụ | Trace ID, span ID, thời lượng, tên thao tác | Span attribute/baggage chứa dữ liệu nhạy cảm |
| **Operational event** | Sự kiện trạng thái, thay đổi hoặc bất thường | Job failed, deployment completed | Gửi thông tin cấu hình nội bộ hoặc trường không cần |
| **Security telemetry** | Tín hiệu phục vụ giám sát và điều tra an ninh | Failed login, access denied, unusual export | Thu nhiều định danh hơn cần, truy cập rộng hoặc giữ quá lâu |
| **Client/RUM telemetry** | Tín hiệu từ trình duyệt/mobile về trải nghiệm thật | Thời gian tải trang, lỗi JavaScript | URL có query, device ID, thao tác người dùng |
| **Crash/diagnostic report** | Thông tin về lỗi hệ thống hoặc ứng dụng | Stack trace, phiên bản, runtime context | Chụp bộ nhớ, biến môi trường, request body chứa secret |
| **Session replay / interaction data** | Ghi lại hoạt động giao diện ở mức chi tiết | Click, thao tác điền form, màn hình | Thu nội dung nhạy cảm ngoài dự kiến, ảnh hưởng riêng tư lớn |

**Session replay** và các SDK hành vi chi tiết cần được đánh giá riêng; không nên mặc định chúng có cùng phạm vi với các metrics hiệu năng cơ bản. Những phần tử đầu vào được che theo cấu hình vẫn có thể lọt qua cơ chế ghi khác hoặc qua thuộc tính tùy biến nếu không kiểm thử.

### 1.2. Phân biệt telemetry và dữ liệu nghiệp vụ

Một bản ghi `orders` trong database phục vụ xử lý đơn hàng. Log `order_created` có thể chỉ cần đánh dấu sự kiện vận hành, còn một sự kiện trên message broker có thể thực sự mang **dữ liệu nghiệp vụ** để hệ thống khác xử lý.

| Loại | Mục đích chủ yếu | Cách quản trị |
|---|---|---|
| **Dữ liệu nghiệp vụ** | Thực hiện chức năng sản phẩm, giao dịch | Asset, mục đích nghiệp vụ, quyền, retention |
| **Telemetry vận hành** | Quan sát độ ổn định/hiệu năng | Tập trường chẩn đoán tối thiểu, giới hạn người xem |
| **Audit record** | Ghi chứng cứ hành động/kiểm soát | Tính toàn vẹn, quyền, thời hạn và yêu cầu truy xuất riêng |
| **Product analytics** | Phân tích cách sử dụng tính năng | Mục đích phân tích riêng, giới hạn thuộc tính và đối tượng |
| **Business event stream** | Truyền thông tin để các dịch vụ thực thi nghiệp vụ | Hợp đồng dữ liệu, phân loại theo payload, xử lý downstream |

Một sự kiện có tên `user.login` có thể được gửi cho cả hệ thống bảo mật và sản phẩm phân tích; **việc dùng chung producer không cho phép mọi consumer dùng chung mọi field**. Nếu cùng một tín hiệu được dùng cho mục đích mới, cần đánh giá điều kiện xử lý và tính tương thích của mục đích.

## 2. Telemetry có thể chứa dữ liệu nhạy cảm như thế nào?

Dữ liệu chẩn đoán thường được xem là metadata, nhưng **metadata vẫn có thể nhận diện một cá nhân hoặc tiết lộ bí mật** khi đứng riêng hoặc được kết hợp với nguồn khác.

| Trường/nguồn | Vì sao cần thận trọng | Cách giảm rủi ro |
|---|---|---|
| Địa chỉ IP | Có thể liên quan người dùng/thiết bị trong ngữ cảnh cụ thể | Hạn chế nơi dùng, độ chi tiết, quyền và retention |
| User ID, account ID | Có thể liên kết với danh tính qua bảng nội bộ | Dùng ID tác vụ/correlation ID khi đủ; hạn chế quyền join |
| Session ID, cookie, access token | Có thể tạo khả năng truy cập trái phép nếu lộ | Không ghi giá trị; loại bỏ header/field nhạy cảm |
| URL/query string | Có thể chứa email, token xác nhận, thông số tìm kiếm nhạy cảm | Ghi route template, bỏ hoặc lọc query |
| HTTP header | Có thể chứa Authorization, Cookie, API key | Chỉ ghi allowlist header an toàn; không log toàn bộ |
| Request/response body | Có thể chứa thông tin cá nhân, tài chính, ghi chú tự do | Không ghi mặc định; chỉ ghi status/schema/error code |
| Exception message/stack | Có thể kèm câu lệnh SQL, giá trị tham số, đường dẫn | Chuẩn hóa mã lỗi, lọc thông tin nhạy cảm |
| Device/advertising ID | Có thể theo dõi người dùng qua phiên hoặc ứng dụng | Chỉ thu khi cần, xét mục đích và điều kiện áp dụng |
| Geolocation | Vị trí chính xác có thể rất nhạy cảm | Giảm độ chính xác, tổng hợp hoặc không thu |
| Metric label | Nhãn giá trị duy nhất vừa gây lộ vừa tăng cardinality | Dùng label hữu hạn: endpoint template, status class |
| Trace baggage/span attribute | Thường được truyền nhiều hop, khó kiểm soát đích | Không đặt token, PII, nội dung nghiệp vụ nhạy cảm vào baggage |
| Crash dump, memory snapshot | Có thể chứa secret và nội dung bộ nhớ | Hạn chế capture, phân quyền và retention rất chặt |
| Session replay | Có thể ghi màn hình, ô nhập hoặc hành vi chi tiết | Mặc định hạn chế; masking/blocking ở nguồn, test toàn diện |

Ví dụ một log như sau có vẻ hữu ích cho debug nhưng chứa quá nhiều thông tin:

```text
# KHÔNG NÊN: dữ liệu minh họa, tuyệt đối không ghi kiểu này trong production
POST /api/login?email=person@example.invalid
Authorization: Bearer <demo-secret>
body={"password":"<demo-password>","otp":"<demo-otp>"}
error="Invalid OTP for person@example.invalid"
```

Một biểu diễn an toàn hơn cho mục đích giám sát tỷ lệ lỗi có thể là:

```json
{
  "timestamp": "2026-11-30T08:12:00Z",
  "service": "account-service",
  "route": "POST /api/login",
  "event_name": "authentication_failed",
  "error_code": "INVALID_OTP",
  "http_status": 401,
  "request_id": "req-demo-0057",
  "duration_ms": 32
}
```

Đây là dữ liệu giả lập. Ngay cả `request_id` và `timestamp` cũng phải được bảo vệ phù hợp, vì có thể được đối chiếu với hệ thống khác để truy ra một người hoặc hành động.

## 3. Phân loại telemetry: loại dữ liệu khác mức độ nhạy cảm

**Telemetry** là **nhóm dữ liệu theo cách hình thành và mục đích sử dụng**; không phải một mức phân loại bảo mật cố định. Một hệ thống có thể có metric vô hại, log chứa email và trace chứa secret cùng lúc.

Ví dụ phân loại nội bộ minh họa:

| Asset hoặc trường telemetry | Nhãn sơ bộ có thể phù hợp | Yếu tố quyết định |
|---|---|---|
| CPU utilization theo service | `INTERNAL` | Thông tin kiến trúc/vận hành; rủi ro lộ hệ thống |
| Bộ đếm request theo route template | `INTERNAL` hoặc mức khác theo bối cảnh | Có chứa định danh hoặc metadata nội bộ nhạy cảm không? |
| Access log chứa IP và account ID | `CONFIDENTIAL` / `RESTRICTED` theo policy | Khả năng nhận diện, mục đích an ninh, phạm vi chia sẻ |
| Trace kèm payload có dữ liệu cá nhân | Mức tương ứng nội dung nhạy cảm, có thể cao | Độ nhạy cảm của payload và khả năng bị xem/export |
| Error log vô tình chứa API key production | Mức kiểm soát rất cao; đồng thời coi là sự cố tiềm tàng | Khóa bị lộ có thể gây truy cập trái phép |
| Dashboard thống kê tổng hợp | Cần phân loại sau đánh giá | Nhóm nhỏ, phép join và nguy cơ suy luận |

Tên `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` chỉ mang tính minh họa; tổ chức phải dùng thang nhãn và tiêu chí thực tế của mình.

### 3.1. Phân loại tại cấp asset và field

Một chỉ số `http_requests_total` có label `route=/orders/{id}` được thiết kế khác `route=/orders/12345`. Trong trường hợp thứ hai, label có thể chứa định danh đơn hàng; thậm chí một dashboard được gắn nhãn `INTERNAL` có thể làm lộ thông tin cá nhân khi kết hợp với dữ liệu khác.

Nguyên tắc quản trị:

1. Gán **asset ID** cho tập log, metric, trace, event hoặc bộ dữ liệu thống kê.
2. Ghi **schema và mức phân loại theo trường/thuộc tính** nếu khác nhau.
3. Bảo vệ cả luồng ở mức phù hợp với **dữ liệu nhạy cảm nhất chưa tách được**.
4. Khi chuyển đổi hoặc tổng hợp, **đánh giá lại kết quả** thay vì tự động hạ nhãn.
5. Nếu mất metadata nhãn, phải có cách cách ly, từ chối hoặc rà soát; không mặc định `PUBLIC`.

Các bí mật kỹ thuật như private key hay access token không nên có mặt trong telemetry. Nếu phát hiện, việc gắn nhãn `SECRET` cho log chỉ là một bước giảm hậu quả; còn phải **ngăn ghi tiếp, thu hồi/luân chuyển bí mật nếu cần và xử lý bản sao đã sinh**.

## 4. Vòng đời và data map của telemetry

Telemetry có thể đi qua nhiều hệ thống hơn một request nghiệp vụ thông thường. Kiểm kê chỉ các bảng nghiệp vụ sẽ bỏ sót phần lớn vòng đời này.

```mermaid
flowchart LR
    A["Trình duyệt / mobile SDK"] --> C["Telemetry ingest / collector"]
    B["API, worker, gateway, database"] --> C
    C --> D["Bộ lọc / chuẩn hóa / giảm dữ liệu"]
    D --> E["Log store"]
    D --> F["Metrics TSDB"]
    D --> G["Trace backend"]
    D --> H["Security monitoring"]
    E --> I["Dashboard / alert / export"]
    F --> I
    G --> I
    H --> I
    E -. "Snapshot / backup" .-> J["Bản sao có retention"]
    G -. "Chia sẻ được duyệt" .-> K["Nhà cung cấp quan sát"]
    C -. "Buffer/retry" .-> L["Queue hoặc DLQ"]
```

Sơ đồ đặt bộ lọc sau collector để minh họa một lớp bảo vệ, **không có nghĩa nên gửi dữ liệu thô nhạy cảm tới collector rồi mới lọc**. Ưu tiên hạn chế ngay tại **nguồn phát sinh và SDK**; bộ xử lý trung gian chỉ là lớp bảo vệ bổ sung. Nếu một payload chứa secret đã đi vào collector bên ngoài, việc xóa tại backend downstream có thể đã quá muộn để tránh tiết lộ.

Đối với mỗi cạnh trong data map, cần biết:

- Producer, điểm tiếp nhận, phiên bản SDK và schema.
- Các loại signal, trường và mức chi tiết thực sự được truyền.
- Mục đích xử lý và consumer được phép.
- Vùng xử lý, địa điểm lưu và bên thứ ba liên quan.
- Buffer, retry, DLQ, cache, export, log nội bộ của collector và backup.
- Nơi masking, sampling, aggregation và retention được thực thi.
- Ai có quyền thay cấu hình thu thập và ai rà soát khi schema thay đổi.

### 4.1. Cẩn thận với telemetry tự tạo telemetry

Một collector hoặc SDK có thể có log riêng để chẩn đoán lỗi truyền dữ liệu. Nếu collector ghi nguyên event bị từ chối vào log, chính bộ lọc bảo vệ có thể trở thành nguồn lộ dữ liệu mới. Cần kiểm tra cả **logging của pipeline quan sát**, đặc biệt khi xảy ra parse error, exporter retry, dead-letter, queue overflow hoặc cảnh báo.

## 5. Lập hồ sơ data asset cho telemetry

Mỗi nhóm telemetry nên có metadata quản trị độc lập, thay vì ghi chung “observability database”.

| Trường | Ý nghĩa |
|---|---|
| `asset_id`, `signal_type` | Định danh tài sản và loại log/metric/trace/event |
| `sources`, `sdk_versions` | Nơi phát sinh và công cụ thu thập |
| `owner`, `technical_owner` | Người quyết định mục đích và người vận hành |
| `classification`, `sensitive_fields` | Mức bảo vệ và trường cần che/không thu |
| `allowed_purposes` | Chẩn đoán, hiệu năng, phát hiện lạm dụng, v.v. |
| `approved_fields`, `prohibited_fields` | Hợp đồng schema và giới hạn thu thập |
| `consumers`, `recipients` | Nhóm đọc dashboard, cảnh báo và bên nhận ngoài |
| `transformations` | Redaction, aggregation, sampling, giới hạn cardinality |
| `storage`, `replicas`, `exports` | Kho chính và nơi có thể còn dữ liệu |
| `retention_policy_ref` | Quy tắc thời hạn, mốc tính và xóa |
| `verified_at`, `review_trigger` | Bằng chứng hiện trạng và điều kiện rà soát |

Ví dụ bản ghi YAML **chỉ chứa metadata giả định**, không có dữ liệu thật:

```yaml
asset_id: observability/account-auth-events
display_name: Sự kiện xác thực phục vụ giám sát
signal_type: structured_log
environment: production
source_services:
  - account-api
  - auth-worker
ingress:
  - internal-telemetry-collector

owner: identity-data-owner
technical_owner: platform-observability
security_reviewer: security-product-owner

classification:
  level: RESTRICTED
  categories:
    - SECURITY_EVENT
    - LINKABLE_IDENTIFIER

approved_purposes:
  - detect_authentication_abuse
  - diagnose_authentication_failures

allowed_fields:
  - timestamp
  - service_name
  - route_template
  - event_name
  - error_code
  - request_id
  - result_status
prohibited_fields:
  - password
  - otp
  - access_token
  - authorization_header
  - request_body
  - cookie

transforms:
  reject_unknown_fields: true
  redact_before_export: true
  use_bounded_labels: true

consumers:
  - security-operations
  - identity-oncall

storage:
  primary_asset: observability/security-events-store
  downstream_exports: []
  buffer_and_backup_review_required: true
retention:
  policy_ref: AUTH_SECURITY_TELEMETRY_V2
  anchor: event_timestamp
  deletion_verification_required: true

review:
  state: approved
  verified_on: "2026-11-30"
  triggers:
    - schema_change
    - new_recipient
    - purpose_change
    - retention_change
```

Trong thực tế, nếu một trường `request_id` có thể nối với email qua bảng khác, cần xét quyền truy cập ở cả hai nơi. Mã tham chiếu và vai trò trong YAML chỉ là ví dụ; không suy diễn rằng một policy có tên như vậy thực sự đang được áp dụng.

### 5.1. Telemetry là dữ liệu có nguồn và mục đích, không phải kho “miễn kiểm kê”

Đối với hệ thống lớn, telemetry có thể chiếm khối lượng lưu trữ lớn, nhiều kiểu dữ liệu và rất nhiều nhóm có quyền dashboard. Nếu không có owner, công cụ monitoring sẽ âm thầm trở thành kho dữ liệu nhạy cảm thứ hai.

Một thay đổi đơn giản trong SDK, chẳng hạn bật “capture all request headers”, có thể làm thay đổi phân loại và nghĩa vụ bảo vệ của toàn bộ luồng. Vì vậy **metadata và policy phải được liên kết với cấu hình instrument/collector thực tế**.

## 6. Xác định mục đích và giới hạn sử dụng telemetry

Không phải telemetry nào cũng phục vụ cùng một mục đích. Cần diễn đạt kết quả cần đạt đủ cụ thể để chọn trường và thời gian giữ phù hợp.

| Mục đích | Tín hiệu thường cần | Không mặc định cần |
|---|---|---|
| Khắc phục lỗi API | Route template, error code, request ID, latency, version | Body, email, token, lịch sử người dùng |
| Đo hiệu năng | Duration, status class, service, vùng hệ thống | Danh tính chính xác từng người |
| Duy trì độ sẵn sàng | Resource metrics, trạng thái job, queue depth | Nội dung giao dịch |
| Phát hiện lạm dụng | Sự kiện đăng nhập, chỉ báo bất thường, thuộc tính cần cho điều tra | Mọi dữ liệu nghiệp vụ hoặc nội dung chat |
| Phân tích trải nghiệm | Sự kiện tính năng, thời gian tương tác được định nghĩa | Session replay đầy đủ hoặc dữ liệu nhập form |
| Kiểm toán truy cập | Chủ thể, hành động, đối tượng, kết quả, thời điểm | Payload toàn bộ tài sản đã truy cập |

Ví dụ, nhóm vận hành chỉ cần tỷ lệ lỗi của `POST /api/orders`, trong khi nhóm chống gian lận có thể có lý do cần một số đặc tính truy cập khác. Đừng gửi cùng bộ log thô cho cả hai rồi tin rằng mọi bên sẽ tự lọc.

**Mục đích chẩn đoán** không phải giấy phép giữ vô thời hạn request body. Việc dùng log chống lạm dụng để huấn luyện mô hình tiếp thị hoặc xác định hành vi cá nhân là **mục đích xử lý tiếp theo**, cần đánh giá phù hợp và các điều kiện áp dụng.

### 6.1. Căn cứ xử lý và ranh giới pháp lý

Telemetry có thể chứa dữ liệu cá nhân, nhưng việc nó thuộc loại nào và cần điều kiện xử lý gì phụ thuộc **bối cảnh, khả năng nhận diện, nơi áp dụng, vai trò tổ chức và mục đích thực tế**. Không mặc định tất cả telemetry đều ẩn danh, cũng không khẳng định tất cả telemetry đều cần một cơ chế đồng ý giống nhau.

Các quyết định về căn cứ, thông báo, quyền chủ thể hoặc chuyển dữ liệu cần do vai trò có thẩm quyền xác định. Security và engineering chịu trách nhiệm bảo đảm **giới hạn đã được duyệt được triển khai và kiểm chứng**.

## 7. Tối thiểu hóa tại nguồn: chiến lược ưu tiên

Nguyên tắc mạnh nhất là **không tạo hoặc gửi telemetry nhạy cảm nếu không cần**. Redaction sau khi sự kiện đã được phát tán thường khó kiểm soát mọi bản sao.

### 7.1. Chỉ phát sự kiện và thuộc tính thuộc allowlist

Thay vì log toàn bộ object `request`, hãy thiết kế schema rõ ràng:

```text
# Pseudocode minh họa: không ghi request.rawBody
recordHttpResult(request, response, durationMs):
    event = {
        "name": "http_request_completed",
        "service": SERVICE_NAME,
        "route_template": matchedRouteTemplate(request),
        "method": request.method,
        "status_class": response.status // 100,
        "duration_ms": durationMs,
        "request_id": trustedCorrelationId(request)
    }

    validateAgainstTelemetryAllowlist(event)
    emitStructuredEvent(event)
```

`matchedRouteTemplate` là dạng `/users/{id}/orders/{orderId}`, **không phải** đường dẫn thực có định danh. Khi không xác định được route template, cần chọn giá trị thay thế an toàn như `unmatched`, không fallback sang URL thô.

Không lưu raw exception message mặc định nếu thư viện có thể in SQL parameters, request body hoặc token. Có thể ghi **mã lỗi chuẩn hóa**, nhóm exception và trace reference; riêng dữ liệu chẩn đoán mở rộng phải qua quy trình giới hạn thời gian/quyền.

### 7.2. Cấu hình SDK và auto-instrumentation

SDK có thể tự thu thập nhiều hơn nhóm phát triển dự kiến:

- Tự chèn URL đầy đủ, header hoặc query vào span attribute.
- Ghi lại exception với thông điệp chứa giá trị từ request.
- Tự thu event tương tác, màn hình hoặc biểu mẫu.
- Đính kèm thông tin thiết bị, IP, vị trí hoặc user ID.
- Gửi dữ liệu tới endpoint của một nhà cung cấp ngay từ trình duyệt.

Cần kiểm tra **cấu hình mặc định, quyền, trường do SDK phát ra và luồng outbound**. Một dòng “tắt PII” trong cấu hình không thay cho test payload thật ở điểm gửi.

Với tracing phân tán, **baggage thường được truyền qua nhiều dịch vụ** và có thể đi qua ranh giới tin cậy. Chỉ đưa thuộc tính cần thiết, không dùng baggage để truyền email, secret hoặc dữ liệu khách hàng tùy ý.

### 7.3. Loại bỏ query, body và header không cần

Thiết lập chính sách rõ ràng: không ghi `Authorization`, `Cookie`, `Set-Cookie`, token, OTP, password, khóa hoặc dữ liệu tài chính. Với header tùy chỉnh, **allowlist nhỏ** an toàn hơn việc chọn một vài trường cấm rồi ghi mọi trường còn lại.

Với URL, lưu **route template** hoặc đường dẫn đã xử lý, không in query string. Một callback URL có thể chứa token hoặc trạng thái xác thực; vì vậy kể cả trace từ reverse proxy và load balancer cũng cần kiểm soát.

### 7.4. Sử dụng redaction như lớp bảo vệ bổ sung

Redaction có thể loại bỏ hoặc thay thế những thuộc tính nhạy cảm:

- Loại bỏ hoàn toàn field không cần.
- Masking theo phần nếu người vận hành thật sự cần một phần giá trị.
- Chuẩn hóa mã lỗi thay vì chép exception message.
- Tổng hợp/suppress số liệu theo nhóm phù hợp.
- Tokenization hoặc pseudonymization khi cần liên kết, có phân quyền và quản lý ánh xạ.

**Hashing không đồng nghĩa anonymization.** Giá trị đầu vào có miền nhỏ, salt dùng chung hoặc khả năng nối với nguồn khác vẫn có thể cho phép đoán hay tái nhận diện. Redaction theo regex cũng không bắt được mọi trường tự do; ưu tiên kiểm soát schema tại nguồn.

## 8. Metrics, cardinality, sampling và aggregation

Tối thiểu hóa telemetry không chỉ vì riêng tư mà còn cải thiện chi phí và khả năng vận hành.

### 8.1. Metric labels nên có miền giá trị hữu hạn

Ví dụ không nên:

```text
http_requests_total{user_email="person@example.invalid", path="/orders/12345"}
```

Thay bằng dạng tổng hợp:

```text
http_requests_total{route="/orders/{orderId}", method="GET", status_class="2xx"}
```

Trong metrics, **cardinality** là số tổ hợp label khác nhau. Gắn `user_id`, email, UUID request hoặc URL đầy đủ làm cardinality tăng nhanh, tiêu tốn lưu trữ và có thể tiết lộ định danh trong hệ thống query/dashboard.

Nếu có nhu cầu điều tra một request cụ thể, cân nhắc **trace reference được kiểm soát** thay vì biến mỗi người dùng thành một metric label. Ngay cả exemplar hoặc liên kết trace cũng phải tuân thủ policy cho danh tính và người xem.

### 8.2. Sampling giảm khối lượng, không tự xử lý dữ liệu nhạy cảm

Sampling có thể giảm số bản ghi trace hoặc event được giữ:

- **Head sampling:** quyết định lấy mẫu sớm; ít dữ liệu đi vào pipeline hơn nhưng có thể bỏ sót lỗi hiếm.
- **Tail sampling:** quyết định sau khi quan sát thêm nhiều span; giữ tín hiệu hữu ích hơn nhưng có thể phải tạm lưu dữ liệu trước quyết định.
- **Rule-based filtering:** giữ một số nhóm lỗi hoặc event an ninh đã xác định, giảm các request bình thường.

Các thuật ngữ là chiến lược thường gặp, không áp đặt triển khai công cụ cụ thể.

Một trace được lấy mẫu **vẫn có thể chứa token**; sampling 1% không biến việc ghi secret thành chấp nhận được. Cần loại bỏ thông tin nhạy cảm **trước sampling hoặc ít nhất trước điểm mà dữ liệu không cần thiết được ghi, sao chép, truyền hoặc lưu**.

### 8.3. Aggregation và nhóm nhỏ

Tổng hợp thành số lượng, histogram hoặc phân vị thường phù hợp cho đo hiệu năng. Tuy nhiên một nhóm rất nhỏ, thời gian quá chi tiết hoặc kết hợp nhiều chiều có thể giúp suy ra một cá nhân. Cần đánh giá **độ lớn nhóm, độ chi tiết thời gian, khả năng kết hợp và bên nhận** trước khi giảm mức phân loại.

## 9. Pipeline bảo vệ nhiều lớp

Một thiết kế thực tế nên áp dụng **defense in depth**, không đặt toàn bộ trách nhiệm vào collector hoặc kho lưu trữ.

```mermaid
flowchart TD
    A["Instrumentation tại ứng dụng"] --> B["Giới hạn event + field allowlist"]
    B --> C["Loại body, secret, URL/query không cần"]
    C --> D["Collector tin cậy"]
    D --> E["Kiểm tra schema, giảm dữ liệu lần nữa"]
    E --> F{"Mục đích và điểm nhận hợp lệ?"}
    F -- "Không" --> G["Từ chối, báo metadata về lỗi"]
    F -- "Có" --> H["Sampling / aggregation theo policy"]
    H --> I["Lưu có phân quyền, mã hóa, retention"]
    I --> J["Dashboard / alert theo role và purpose"]
    I --> K["Purge / backup lifecycle / kiểm chứng"]
```

Các điểm cần kiểm tra:

1. **Tại nguồn:** library logging, middleware HTTP và SDK không xuất field ngoài schema.
2. **Trên đường truyền:** endpoint collector được xác thực, đường truyền được bảo vệ, quyền phát dữ liệu giới hạn.
3. **Trong collector:** processor không ghi event bị từ chối vào log nội bộ; cấu hình được quản lý phiên bản.
4. **Tại storage:** phân quyền và tách tập dữ liệu theo loại/độ nhạy cảm; dữ liệu nghỉ được bảo vệ.
5. **Ở query/dashboard:** người dùng chỉ thấy signal, trường và khoảng thời gian phục vụ mục đích.
6. **Khi export:** bên nhận, trường, phạm vi, retention và các điều kiện xử lý được kiểm tra.
7. **Cuối vòng đời:** TTL/job và chính sách backup/restore có bằng chứng kiểm chứng.

Khi schema hoặc nguồn không xác định, hệ thống cần có xử lý an toàn: **từ chối hoặc cách ly với kiểm soát thích hợp**, thay vì tự động chấp nhận mọi field mới.

### 9.1. Ví dụ policy triển khai theo cấu hình

YAML minh họa ý định chính sách, **không phải cú pháp cấu hình của một collector cụ thể**:

```yaml
telemetry_policy_id: WEB_API_OBSERVABILITY_V1
source_scope:
  - gateway
  - checkout-api

purposes:
  - service_reliability
  - performance_diagnostics

allowed_signals:
  - structured_log
  - metric
  - trace

allowed_attributes:
  - service_name
  - environment
  - route_template
  - method
  - status_class
  - duration_ms
  - request_id

never_capture:
  - authorization_header
  - cookies
  - access_token
  - password
  - otp
  - raw_url_query
  - raw_request_body
  - raw_response_body

controls:
  reject_unknown_fields: true
  sanitize_before_collector: true
  filter_in_collector: true
  no_raw_event_on_processor_error: true
  use_bounded_metric_labels: true
  restrict_debug_capture: true

consumers:
  - service-oncall
  - platform-performance
retention_policy_ref: WEB_API_TELEMETRY_V1
external_recipient_review_required: true
schema_change_review_required: true
```

Một chính sách dạng YAML không tự làm hệ thống tuân thủ. Cần ánh xạ sang cấu hình thực, kiểm tra hiệu lực ở các SDK và collector, rồi chạy kiểm thử tích hợp để xác nhận **dữ liệu đến nơi lưu chỉ có field được phép**.

## 10. Phân quyền và chia sẻ telemetry

Mức độ truy cập vào telemetry nên theo **vai trò và mục đích cụ thể**. Một kỹ sư vận hành có thể cần xem latency và error code nhưng không nhất thiết cần mọi sự kiện an ninh gắn danh tính. Nhóm phân tích sản phẩm có thể cần số lượng người dùng tính năng mà không cần nhật ký truy cập thô.

Các điểm phải quản lý:

- Tách log vận hành, log bảo mật, traces chi tiết và dữ liệu phân tích nếu yêu cầu bảo vệ khác nhau.
- Chặn khả năng xem hoặc xuất trường nhạy cảm tại API query, dashboard và notebook.
- Hạn chế quyền quản trị collector, thay đổi schema và bật chế độ debug.
- Ghi audit metadata cho việc đọc lượng lớn, export hoặc thay đổi chính sách.
- Kiểm tra địa điểm xử lý, nhà cung cấp quan sát, hợp đồng, khả năng truy cập của nhân sự bên nhận và điều kiện dữ liệu chuyển qua ranh giới.
- Không mặc định nhà cung cấp observability được phép dùng telemetry để phân tích mục đích khác với dịch vụ đã thỏa thuận.

Khi một nhà cung cấp lưu bản sao telemetry, cần làm rõ **ai kiểm soát bản sao, thời gian giữ, quyền truy cập, quy trình yêu cầu xóa và dữ liệu được đưa vào subprocessor nào** nếu có.

## 11. Retention và xóa theo loại signal, mục đích

Các signal không nhất thiết cần cùng một thời hạn giữ. Một trace thô hữu ích trong việc debug gần thời gian thực, còn metric tổng hợp có thể hữu ích để so sánh dài hạn. Nhật ký an ninh hoặc audit có thể có nghĩa vụ riêng; không nên gộp chúng vào một TTL chung.

Một **retention schedule minh họa**, tuyệt đối không phải thời hạn pháp lý bắt buộc:

| Asset telemetry | Mục đích | Ví dụ thời hạn vận hành để xem xét | Kiểm soát bổ sung |
|---|---|---|---|
| Trace chi tiết đã lọc | Phân tích lỗi gần thời gian thực | 72 giờ | Sampling, quyền debug, xóa span theo chính sách |
| Log ứng dụng dạng cấu trúc | Giám sát và xử lý lỗi | 7 ngày | Tránh payload, giới hạn truy cập và export |
| Metric tổng hợp | So sánh độ ổn định | 90 ngày | Bounded labels, đánh giá nhóm nhỏ |
| Sự kiện an ninh | Phát hiện và điều tra lạm dụng | Được xác định riêng theo nhu cầu/nghĩa vụ | Phân quyền chặt, bảo vệ chứng cứ và exception |
| Audit record | Chứng minh hành động và kiểm soát | Theo chính sách và nghĩa vụ tương ứng | Toàn vẹn, chống sửa, quyền và legal hold nếu có |
| Crash dump nhạy cảm | Điều tra sự cố cụ thể | Hạn rất ngắn, phê duyệt theo sự kiện | Lưu tách biệt, kiểm soát truy cập nghiêm ngặt |

Số ngày trong bảng chỉ giúp người học hình dung cách thiết kế **nhiều policy**, không được áp dụng máy móc. Với từng loại, cần xác định:

1. **Mốc bắt đầu:** sự kiện xảy ra, ingest, kết thúc điều tra hoặc mốc nghiệp vụ phù hợp.
2. **Thời gian và căn cứ:** mục đích cần thiết, nghĩa vụ giữ hoặc điều kiện đặc thù.
3. **Vị trí:** kho log, index, cold storage, export, queue/DLQ, snapshot, nhà cung cấp và bản sao test.
4. **Hành động:** xóa, tổng hợp, giảm định danh hoặc lưu chứng cứ có căn cứ trong phạm vi hẹp.
5. **Ngoại lệ:** legal hold, điều tra, yêu cầu retention bắt buộc; có người phê duyệt và thời hạn rà soát.
6. **Kiểm chứng:** trạng thái job, retry, backlog, bằng chứng hoàn thành và cơ chế restore an toàn.

### 11.1. Khi có yêu cầu xóa dữ liệu của một cá nhân

Telemetry có thể chứa account ID hoặc IP nhưng không có chỉ mục theo người dùng. Nếu cần xử lý một yêu cầu xóa hợp lệ, phải biết:

- Tập telemetry nào chứa dữ liệu có thể liên kết với người đó?
- Có cơ chế định vị bản ghi mà không mở rộng truy cập cho nhiều người?
- Có ngoại lệ giữ lại nào được xác nhận?
- Nếu dữ liệu ở dạng tổng hợp thực sự không còn khả năng liên kết, việc xử lý có khác dữ liệu thô như thế nào?
- Những export, bản sao nhà cung cấp, backup hoặc dữ liệu phục hồi có quy trình xử lý nào?

Không nên tuyên bố “không chứa dữ liệu cá nhân” chỉ vì telemetry không có trường `name`. Nếu một bản ghi còn có thể liên kết qua ID và timestamp, cần đánh giá theo thực tế.

### 11.2. Backup và khôi phục

Một log đã xóa khỏi kho chính có thể còn trong backup hoặc snapshot. Cần mô tả chu kỳ, quyền, bảo vệ và cách áp dụng lại các quyết định xóa khi restore. Không khẳng định xóa hoàn toàn nếu vẫn còn bản sao có thể phục hồi mà chưa xử lý theo chính sách.

## 12. Tình huống: lộ access token trong trace

**Bối cảnh:** Một ứng dụng Spring Boot bật auto-instrumentation cho HTTP client. Sau khi nâng cấp, trace attribute chứa header `Authorization` từ một request outbound. Collector chuyển traces tới dịch vụ quan sát do bên ngoài vận hành.

Điều đầu tiên không phải chỉ là đổi nhãn trace sang `SECRET`, vì **giá trị nhạy cảm có thể đã được truyền**. Nhóm vận hành cần:

1. Xác minh nguồn phát, phiên bản, trường và khoảng thời gian xảy ra; xác định những traces và đích nhận liên quan.
2. **Ngăn phát sinh tiếp** bằng cách bỏ header khỏi instrumentation, sửa cấu hình ở nguồn và kiểm thử.
3. Khoanh vùng ai có thể xem/đã truy cập traces, kể cả nhà cung cấp, tài khoản dashboard, bản export và hệ thống retry/buffer.
4. Đánh giá nguy cơ token còn hiệu lực; thu hồi hoặc xoay credential theo runbook thích hợp.
5. Xử lý các bản trace đã sinh theo chính sách và phối hợp bên nhận khi cần; ghi nhận những gì có thể/không thể xóa ngay.
6. Security owner và các vai trò liên quan xác định phạm vi, ảnh hưởng, điều kiện xử lý và nghĩa vụ có thể phát sinh; không kết luận vượt bằng chứng.
7. Bổ sung regression test cho header, log khi lỗi, trace span attribute và pipeline export.
8. Ghi timeline, evidence, owner và tình trạng khắc phục mà **không sao chép token thật** vào ticket điều tra.

Chỉ xóa một trace khỏi dashboard có thể không xóa bản sao trong cold storage, log collector hoặc cache của bên nhận. Chỉ rotate token cũng không xử lý sự cố đã xảy ra và không thay thế điều tra phạm vi.

### 12.1. Thiết kế ngăn tái diễn

Một chính sách chống rò rỉ nên kiểm tra **producer lẫn collector**. Nếu thêm SDK mới, header hoặc lỗi ngoại lệ, pipeline phải bảo đảm không sinh thêm thuộc tính không được duyệt. Những phần cần thiết cho điều tra nên được mô tả bằng **mã sự kiện và trace reference**, thay vì giữ credential.

## 13. Kiểm thử telemetry security và minimization

Kiểm thử là bước xác minh chính sách chứ không chỉ kiểm tra file cấu hình. Nên kết hợp unit test, integration test với collector và end-to-end test ở backend lưu telemetry, ưu tiên dữ liệu giả lập.

| Tình huống | Thao tác | Kết quả mong đợi |
|---|---|---|
| **Secret trong header** | Gửi request thử có `Authorization: Bearer DEMO_ONLY` | Giá trị không xuất hiện trong log, trace, collector error hoặc export |
| **Body có mật khẩu/OTP** | Gây lỗi validation của endpoint login | Không ghi body hoặc giá trị field nhạy cảm |
| **URL chứa query** | Gửi callback URL có tham số thử nghiệm | Chỉ lưu route template hoặc dạng an toàn |
| **Metric high cardinality** | Gửi nhiều request với `user_id` khác nhau | Không tạo label theo ID cá nhân, cardinality được kiểm soát |
| **Trace baggage** | Thử truyền thuộc tính cá nhân qua nhiều hop | Không forward dữ liệu nhạy cảm ngoài hợp đồng |
| **Exception nội bộ** | Cho thư viện ném lỗi kèm thông tin giả lập | Log có mã lỗi mà không chứa raw sensitive value |
| **Session replay** | Điền form chứa dữ liệu thử nhạy cảm | Không ghi giá trị theo cấu hình và test thực tế |
| **Auto-instrumentation mới** | Bật instrumentation cho HTTP/DB client | Trường phát sinh vẫn nằm trong allowlist |
| **Collector failure** | Làm lỗi parse hoặc exporter timeout | Log/buffer/DLQ không lộ payload bị từ chối |
| **Query và export** | Người không có quyền yêu cầu trace/log nhạy cảm | Từ chối và ghi audit metadata |
| **Mục đích mới** | Product analytics đòi đọc auth telemetry raw | Bị chặn hoặc cần review phù hợp trước khi cấp quyền |
| **Retention** | Giả lập signal hết thời hạn | Kho chính và bản sao thuộc phạm vi được xử lý, có retry và chứng cứ |
| **Backup restore** | Phục hồi snapshot chứa telemetry đã xóa | Quy tắc xóa/giới hạn truy cập được áp dụng lại |
| **Dữ liệu test** | Dựng môi trường staging | Không có token production hay bản dump telemetry nhạy cảm trái policy |
| **Schema drift** | Bổ sung thuộc tính mới từ SDK | Phát hiện, rà soát phân loại và chính sách trước khi chấp nhận |

Các bài test nên xác minh **đầu ra thực tế ở điểm nhận**, không chỉ kiểm tra rằng hàm `redact()` đã được gọi. Trường hợp lỗi, retry và nhiều service là nơi dễ mất kiểm soát nhất.

### 13.1. Đo chất lượng quản trị telemetry

Những chỉ số có ích:

- Tỷ lệ telemetry asset có `owner`, `purpose`, `classification`, `retention` và data flow đã xác minh.
- Số trường không nằm trong schema hoặc thuộc nhóm `prohibited_fields` được phát hiện.
- Tỷ lệ SDK/collector có regression test về PII/secret.
- Số signal tạo label có cardinality bất thường.
- Số lần export và truy cập bị chặn vì sai mục đích hoặc người nhận.
- Phần trăm dữ liệu quá hạn được xóa, tính cả export và các bản sao được quản lý.
- Số log/trace bị phát hiện chứa credential và thời gian khắc phục/thu hồi.
- Số sự kiện dữ liệu phát sinh từ môi trường test hoặc bản dump không được quản lý.
- Độ trễ từ khi thay đổi instrumentation đến khi cập nhật inventory, phân loại và policy.

Không xem “không có cảnh báo” là bằng chứng không có dữ liệu nhạy cảm: có thể bộ phát hiện chưa bao phủ đầy đủ, hoặc hệ thống chỉ quan sát nơi lưu chính mà bỏ qua collector, DLQ và SDK.

## 14. Sai lầm thường gặp

1. **Cho rằng mọi telemetry đều là metadata vô hại.** IP, URL, ID, trace baggage và crash dump có thể chứa thông tin nhạy cảm.
2. **Chỉ lọc ở dashboard.** Giá trị gốc đã nằm trong collector, backend, export hoặc backup.
3. **Dùng blacklist đơn giản thay vì allowlist.** SDK mới có thể tạo tên trường chưa nằm trong danh sách cấm.
4. **Ghi toàn bộ request để dễ debug.** Thường thu nhiều hơn mục đích yêu cầu và dễ lộ credential.
5. **Đưa `user_id` hoặc email vào metric label.** Vừa tạo dữ liệu nhận diện vừa gây cardinality cao.
6. **Cho rằng sampling giải quyết được dữ liệu nhạy cảm.** Bản ghi được chọn vẫn có thể chứa secret.
7. **Nhầm hashing với anonymization.** Identifier đã hash vẫn có thể nối dữ liệu hoặc bị đoán.
8. **Dùng một TTL cho mọi signal.** Audit/an ninh, traces chi tiết và metrics tổng hợp có nhu cầu khác nhau.
9. **Bỏ qua auto-instrumentation và RUM.** Thu thập phát sinh không xuất hiện trong code logging thủ công.
10. **Quên log của collector và DLQ.** Những sự kiện bị từ chối có thể bị lưu nguyên bản trên đường lỗi.
11. **Cho mọi kỹ sư truy cập toàn bộ telemetry.** Phá vỡ giới hạn cần biết và mục đích xử lý.
12. **Đưa dữ liệu production vào staging để test dashboard.** Tạo bản sao không cần, khó kiểm soát quyền và xóa.
13. **Không lập hồ sơ bên nhận bên ngoài.** Telemetry có thể được chuyển tới vendor theo cấu hình mặc định.
14. **Đánh đồng xóa khỏi UI với xóa khỏi backend.** Dữ liệu có thể còn ở snapshot, cold storage và nhà cung cấp.
15. **Không cập nhật schema/nhãn khi hệ thống thay đổi.** Việc thêm field tưởng là vô hại có thể làm cả asset nhạy cảm hơn.

## 15. Bài tập áp dụng

**Bối cảnh:** Một ứng dụng đặt lịch có web, mobile, Spring Boot API, PostgreSQL, message broker và hệ thống quan sát. Nhóm phát triển đã bật structured logging, distributed tracing, RUM SDK và thu metrics. Một số tín hiệu hiện có:

- Log HTTP ghi URL đầy đủ, status, IP và error message.
- Trace có `user_id`, `session_id` và một số request headers.
- Metric `appointment_requests_total` gắn label `customer_id`.
- Crash report kèm exception message và thông tin runtime.
- SDK RUM thu page URL, click event và một số thuộc tính biểu mẫu.
- Collector gửi dữ liệu tới vendor và lưu buffer, snapshot và các bản export để debug.

Hãy thực hiện:

1. Phân loại từng signal theo **loại telemetry**, nguồn và mục đích. Chỉ ra trường nào có thể là dữ liệu cá nhân hoặc secret kỹ thuật.
2. Chọn ít nhất ba **data asset** cho telemetry; đặt `asset_id`, owner, classification sơ bộ, nơi lưu, bên nhận và `retention_policy_ref`.
3. Vẽ data map từ web/mobile/API qua SDK, collector, log store, metrics store, trace backend, vendor, buffer, backup và dashboard.
4. Đề xuất allowlist trường cho log HTTP và trace; giải thích vì sao nên bỏ raw URL query, request body, Authorization và session ID không cần thiết.
5. Sửa thiết kế metric: thay label `customer_id` bằng các label hữu hạn mà vẫn đo được số lượng request theo API, kết quả và môi trường.
6. Đề xuất cách kiểm soát RUM và crash report để không ghi thông tin nhập form hoặc credential, kể cả khi SDK đổi phiên bản.
7. Thiết kế retention riêng cho trace chi tiết, log vận hành, metric tổng hợp và sự kiện an ninh; xác định mốc, ngoại lệ, bản sao và cách kiểm chứng xóa.
8. Đề xuất tám bài kiểm thử bao phủ lỗi validation, propagation của trace, metric cardinality, collector error, người nhận không có quyền, schema drift, backup restore và môi trường test.
9. Nếu phát hiện credential thật đã vào trace vendor, trình bày thứ tự cô lập, sửa nguồn, đánh giá thu hồi/rotation, truy vết bản sao, báo cáo và hậu kiểm **mà không sao chép credential** vào hồ sơ.

**Gợi ý hướng giải:** Log chẩn đoán thường chỉ cần route template, status class, error code, duration và request ID; metrics nên gắn label hữu hạn. Traces có thể cần trace ID và thông tin các span nhưng không cần token, cookie hay dữ liệu nhập form. RUM và crash report phải có cấu hình loại bỏ dữ liệu nhạy cảm và bài test ở điểm phát dữ liệu. Data map cần gồm collector, vendor, retry/DLQ, backup và export. Mọi retention phải theo mục đích và nghĩa vụ áp dụng, không sao chép ví dụ thời hạn thành chính sách pháp lý. Nếu có secret bị gửi ra ngoài, phải xử lý như sự kiện tiềm tàng và đánh giá hiệu lực credential, không chỉ xóa dòng log hiển thị.

**Ghi nhớ:** *Telemetry data* là dữ liệu được tạo để quan sát trạng thái và hành vi hệ thống, gồm log, metrics, traces, sự kiện, dữ liệu chẩn đoán và tín hiệu từ client. Dù phát sinh tự động, telemetry vẫn cần **kiểm kê, phân loại, mục đích, giới hạn trường, quyền truy cập, bảo vệ khi chia sẻ, retention và xóa**. Thu thập ít ngay tại nguồn, không ghi secret, chuẩn hóa schema, kiểm soát các bản sao và kiểm thử end-to-end giúp bảo vệ cả vận hành lẫn dữ liệu người dùng.
