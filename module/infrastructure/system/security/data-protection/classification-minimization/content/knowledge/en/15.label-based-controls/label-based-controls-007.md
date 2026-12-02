# Logging policy theo label: Ghi nhật ký dựa trên nhãn phân loại dữ liệu

Một ứng dụng Spring Boot xử lý yêu cầu đặt hàng có thể dùng một bản ghi log để chẩn đoán lỗi thanh toán. Nếu lập trình viên in toàn bộ đối tượng request, bản log có thể chứa email, địa chỉ, token phiên, ghi chú tự do hoặc dữ liệu giao dịch mà nhóm vận hành không cần xem. Dù database nguồn đã được phân loại và mã hóa đúng, bản log vẫn tạo thêm một **bản sao dữ liệu** với quyền truy cập, thời hạn giữ và bên nhận khác.

**Logging policy theo label** giải quyết vấn đề bằng cách biến **nhãn phân loại và nhóm dữ liệu** thành quy tắc cụ thể về **có được ghi hay không, ghi trường nào, biến đổi ra sao, ai được xem, lưu ở đâu và khi nào phải xóa**. Chính sách cần được thực thi ở nguồn phát sinh log và các lớp tiếp nhận, thay vì chỉ hiển thị một biểu tượng nhạy cảm trong công cụ quan sát.

Bài học thuộc chương **Kiểm soát theo label** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Phạm vi module gồm kiểm kê, phân loại, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, áp dụng masking, tối thiểu hóa thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử xuyên suốt vòng đời.

Sau bài học, người học có thể:

- Giải thích mối quan hệ giữa nhãn nguồn, dữ liệu phát sinh trong log và các điều kiện cho phép ghi log.
- Thiết kế ma trận **label → hành động logging**, có xử lý an toàn khi thiếu nhãn hoặc gặp nhãn xung đột.
- Phân biệt application log, audit log, security event, metric, trace và dữ liệu chẩn đoán chi tiết.
- Áp dụng **field allowlist, cấu trúc hóa sự kiện, loại bỏ bí mật, masking và hạn chế ngữ cảnh** ngay tại producer.
- Duy trì phân loại, provenance và giới hạn mục đích khi sự kiện đi qua collector, queue, dashboard, export và backup.
- Thiết kế quyền truy cập, retention, xóa, xử lý sự cố và kiểm thử đầu-cuối cho chính sách logging.

## 1. Tại sao logging phải phụ thuộc nhãn dữ liệu?

Thông thường, một dòng log được tạo vì lập trình viên cần biết chuyện gì đã xảy ra. Ví dụ, khi yêu cầu thanh toán lỗi, developer có thể ghi đối tượng request để tiện tái hiện vấn đề. Nhưng yêu cầu chẩn đoán “biết lỗi PAYMENT_TIMEOUT xảy ra” khác với yêu cầu “lưu lại toàn bộ thông tin người mua và token”.

Nếu dữ liệu gốc là **CONFIDENTIAL** hoặc **SECRET**, việc chuyển nguyên dữ liệu đó vào log có thể làm tăng đáng kể rủi ro:

- Kho log thường tập trung dữ liệu từ **nhiều dịch vụ**, khiến số người có thể truy cập lớn hơn database nguồn.
- Dữ liệu có thể được **index, tìm kiếm, export hoặc chuyển tới vendor observability**.
- Log đi qua **buffer, collector, retry queue, dead-letter queue, snapshot và backup**.
- Việc xóa dữ liệu khỏi ứng dụng chính có thể **không xóa bản sao trong log**.
- Nội dung log được sinh **trong cả đường thành công, lỗi và debug**, nơi thiếu kiểm soát dễ xảy ra nhất.

Ví dụ: service checkout có quyền đọc địa chỉ khách hàng để giao hàng. Nhóm SRE cần quan sát lỗi thanh toán, nhưng **không cần biết địa chỉ giao hàng**. Nếu mọi dữ liệu đã đọc đều được ghi lại, chính sách hạn chế quyền ở database bị vô hiệu hóa một phần qua con đường log.

**Nguyên tắc cốt lõi:** dữ liệu xuất hiện trong bộ nhớ của một dịch vụ **không có nghĩa** nó được phép xuất hiện trong log của dịch vụ đó.

### 1.1. Label dùng để quyết định điều gì?

Một nhãn có thể trả lời ba nhóm câu hỏi:

1. **Mức bảo vệ:** tài sản hoặc trường có nhãn PUBLIC, INTERNAL, CONFIDENTIAL, SECRET hay mức tương ứng theo taxonomy?
2. **Loại dữ liệu:** đó là email, địa chỉ, thông tin tài chính, credential, tài liệu chiến lược hay metadata vận hành?
3. **Hạn chế xử lý:** nhóm dữ liệu này có được đưa vào log thô, có được xuất sang vendor, có cần mã hóa, masking, TTL hoặc quyền xem đặc biệt?

Chính sách logging phải xét cả **classification level** và **data category**. Một trường access token có thể cần **không bao giờ ghi giá trị**, dù cơ chế nội bộ gọi cấp nhãn là SECRET. Ngược lại, không phải mọi thuộc tính INTERNAL đều cần bị che; một **mã lỗi ổn định** có thể là dữ liệu phù hợp để ghi.

## 2. Phân biệt nhãn nguồn và nhãn của bản log

Có hai nhãn liên quan nhưng không giống nhau.

**Nhãn nguồn (source label)** mô tả mức nhạy cảm của dữ liệu ban đầu: ví dụ cột customer_email có category PERSONAL_CONTACT và level CONFIDENTIAL.

**Nhãn sự kiện/log (event or log asset label)** mô tả mức bảo vệ của **dữ liệu thật sự được ghi ra** sau khi lọc và biến đổi. Một sự kiện chỉ chứa mã lỗi, thời lượng và mã tương quan được cấp phát an toàn có thể có mức khác với bản request gốc. Nhưng sự kiện vẫn phải được đánh giá theo **khả năng liên kết, dữ liệu còn giữ và nơi nhận**.

| Đầu vào | Đầu ra logging | Nhận định |
|---|---|---|
| Request có email, địa chỉ và mã đơn | Mã lỗi, route template, thời lượng | Có thể giảm độ nhạy cảm nếu mã tương quan không làm lộ dữ liệu khác |
| Request có access token | Token nguyên bản trong log | Không chấp nhận chỉ vì log được mã hóa |
| Hồ sơ người dùng CONFIDENTIAL | Account ID trong audit | Vẫn có thể liên kết tới cá nhân; cần phân loại và quyền phù hợp |
| Tài liệu SECRET | Chuỗi “document_view_denied” và asset reference | Có thể đủ cho giám sát, nhưng reference cũng cần bảo vệ |
| Bảng giao dịch | Chỉ số tổng số lỗi theo phút | Có thể giảm rủi ro qua tổng hợp; cần xét nhóm nhỏ |
| Nội dung ticket | Exception message chứa toàn bộ đoạn văn | Thực chất tạo thêm bản sao dữ liệu gốc, phải ngăn |

**Không tự động gán mọi log cùng level với nguồn** nếu log chỉ chứa tín hiệu tối thiểu, nhưng cũng **không tự động hạ log xuống PUBLIC** sau khi bỏ tên người. Cần đánh giá nội dung đầu ra và khả năng liên kết thực tế.

### 2.1. Khi nào cần kế thừa nhãn?

- **Raw copy:** nếu log chứa giá trị gốc, nhãn và hạn chế bảo vệ tương ứng phải được giữ hoặc áp dụng kiểm soát tương đương. Tốt hơn là tránh tạo raw copy.
- **Pseudonymization:** nếu còn bảng ánh xạ hoặc có thể nối lại với người dùng, dữ liệu vẫn có thể nhạy cảm.
- **Aggregation:** chỉ có thể cân nhắc mức thấp hơn khi kiểm tra đủ độ lớn nhóm, độ chi tiết và các nguồn khác.
- **Derived events:** sự kiện được tạo từ dữ liệu nhạy cảm phải lưu được **loại biến đổi, purpose và nguồn**, để kiểm toán và xử lý vòng đời.
- **Unknown source:** nếu không biết provenance hoặc nhãn, không nên mặc định cho phép ghi raw payload.

Gắn nhãn bền vững (*persistent label*) là yêu cầu quản trị; riêng log có thể áp dụng **policy ở schema producer** để loại bỏ trường cấm ngay từ đầu, tránh phải truyền nhãn theo từng byte dữ liệu.

## 3. Các loại nhật ký và mục đích khác nhau

Không thể áp dụng một chính sách “log everything” hoặc một TTL chung cho mọi loại tín hiệu.

| Tín hiệu | Mục đích điển hình | Dữ liệu tối thiểu nên xem xét | Rủi ro |
|---|---|---|---|
| **Application log** | Theo dõi lỗi và luồng hoạt động | Event name, service, mã lỗi, route template, request ID | In request/response body |
| **Security event** | Phát hiện hành vi bất thường | Loại hành động, kết quả, actor reference phù hợp, thời điểm | Tập trung thông tin định danh, IP, thiết bị |
| **Audit log** | Truy vết hành động có trách nhiệm | Actor, hành động, asset reference, kết quả, policy version | Lộ metadata cá nhân, bị sửa/xóa dấu vết |
| **Metric** | Đo hiệu năng và lỗi | Counter, histogram, nhóm trạng thái, label hữu hạn | User ID/email trong metric label |
| **Distributed trace** | Chẩn đoán đường đi yêu cầu | Trace/span ID, duration, operation, status | Header, query, baggage hoặc payload nhạy cảm |
| **Crash report** | Điều tra lỗi nghiêm trọng | Error code, phiên bản, stack trace đã giảm dữ liệu | Memory dump, biến môi trường, credential |
| **Debug capture** | Tái hiện lỗi đặc thù | Dữ liệu được xác định riêng theo mục đích | Bật diện rộng, không có thời hạn hoặc quyền kiểm soát |
| **Access log** | Quan sát truy cập mạng/API | Route mẫu, trạng thái, nguồn truy cập được giảm chi tiết khi phù hợp | URL có token hoặc IP/ID ngoài nhu cầu |

Audit log có thể cần **tính toàn vẹn, chống sửa và quyền truy xuất** khác application log, nhưng vẫn phải tối thiểu hóa nội dung. “Cần kiểm toán” không đồng nghĩa được ghi mật khẩu hoặc toàn bộ đối tượng khách hàng.

### 3.1. Tách mục đích thay vì tái sử dụng tự do

Một log được thu để chẩn đoán latency không mặc nhiên được chuyển sang xây dựng hồ sơ quảng cáo. Việc dùng lại cho mục đích mới cần đánh giá tính tương thích, điều kiện áp dụng, bên nhận và dữ liệu tối thiểu. Khi không đủ căn cứ, luồng xử lý mới phải dừng hoặc chuyển phê duyệt.

## 4. Ma trận logging policy theo cấp phân loại

Mỗi tổ chức phải có taxonomy và thẩm quyền rõ ràng. Bảng sau là **một mẫu thiết kế**, không phải quy chuẩn áp dụng cho mọi hệ thống.

| Source level | Ghi giá trị thô | Thay bằng tín hiệu tối thiểu | Xuất tới vendor | Yêu cầu chung |
|---|---|---|---|---|
| **PUBLIC** | Chỉ khi phục vụ mục đích logging và đã duyệt | Ưu tiên | Theo hợp đồng/policy | Tránh dữ liệu thừa, giới hạn retention |
| **INTERNAL** | Theo allowlist và nhu cầu | Mặc định ưu tiên | Cần người nhận được duyệt | Phân quyền, mã hóa và audit phù hợp |
| **CONFIDENTIAL** | Mặc định không ghi raw field nhạy cảm | Cần giảm/che trường theo policy | Review người nhận, mục đích và điều kiện | Need-to-know, kiểm soát export, retention riêng |
| **SECRET** | Không ghi secret gốc; chỉ ghi metadata sự kiện an toàn | Bắt buộc thiết kế event thay thế | Mặc định chặn truyền nội dung SECRET nếu chưa có phê duyệt và bảo vệ chuyên biệt | Bảo vệ nghiêm ngặt, xác minh schema, chống thất thoát |
| **UNKNOWN/UNCLASSIFIED** | Không ghi raw khi chưa xác minh | Chỉ metadata vận hành đã cho phép | Không mở rộng chia sẻ | Cách ly/chuyển rà soát theo quy trình |

Hành động phải xét **category và mục đích** bên cạnh level:

- **ACCESS_TOKEN / PASSWORD / PRIVATE_KEY / OTP:** giá trị thô thuộc danh sách cấm ghi theo policy, kể cả trong log được phân quyền mạnh.
- **PERSONAL_CONTACT / PRECISE_LOCATION / SENSITIVE_FREE_TEXT:** mặc định không ghi bản rõ vào log chẩn đoán; khi thật sự cần dữ liệu phục vụ điều tra phải dùng quy trình riêng.
- **BUSINESS_IDENTIFIER:** có thể sử dụng một ID tham chiếu nếu cần truy vết, nhưng phải kiểm tra khả năng nối tới dữ liệu cá nhân.
- **ERROR_CODE / ROUTE_TEMPLATE / DURATION_MS:** thường thích hợp để ghi nếu không chứa thông tin nhạy cảm và nằm trong schema đã duyệt.
- **PAYLOAD / HTTP_HEADERS / RAW_URL / EXCEPTION_MESSAGE:** không đưa nguyên khối vào log; cần trích ra các thành phần có allowlist.

**Cần phân biệt:** mã nguồn không biết mọi trường là PUBLIC hay INTERNAL qua kiểu dữ liệu. Các nhãn phải đến từ schema, catalog, annotation hoặc metadata được xác minh; giá trị do client tự khai không được phép quyết định nhãn thấp.

### 4.1. Tại sao “mã hóa log” chưa đủ?

Mã hóa log khi lưu và truyền làm giảm nguy cơ bị đọc trái phép. Nó **không sửa lỗi thu thập quá mức**, không ngăn người được quyền xem log đọc payload, không tự kiểm soát vendor và không giải quyết retention kéo dài. Với secret kỹ thuật, việc đã ghi vào log có thể buộc tổ chức phải đánh giá **thu hồi/rotation** dù sau đó mã hóa hoặc xóa bản log.

## 5. Quy trình từ nhãn dữ liệu đến sự kiện được phép ghi

Một luồng nên dựa trên **schema log an toàn được thiết kế trước**, không phải chờ nhận mọi dữ liệu rồi lọc bớt về sau.

~~~mermaid
flowchart TD
    A["Ứng dụng xử lý dữ liệu nguồn"] --> B["Nguồn nhãn đáng tin: schema/catalog/policy"]
    B --> C["Xác định event và mục đích logging"]
    C --> D["Chọn trường theo allowlist"]
    D --> E{"Trường có thuộc loại cấm ghi?"}
    E -- "Có" --> F["Loại bỏ hoặc thay mã sự kiện an toàn"]
    E -- "Không" --> G["Kiểm tra classification, category, context"]
    G --> H{"Cần biến đổi hoặc giảm chi tiết?"}
    H -- "Có" --> I["Mask/aggregate/tokenize theo policy"]
    H -- "Không" --> J["Ghi trường đã được duyệt"]
    F --> K["Structured event tối thiểu"]
    I --> K
    J --> K
    K --> L["Validate schema lần cuối"]
    L --> M{"Schema/policy hợp lệ?"}
    M -- "Không" --> N["Chặn field/event; báo mã lỗi an toàn"]
    M -- "Có" --> O["Collector và kho log có kiểm soát"]
    O --> P["Quyền xem, export, retention và xóa"]
~~~

Sơ đồ cho thấy nhiều lớp bảo vệ. Tuy nhiên **chính sách loại dữ liệu nhạy cảm phải có hiệu lực trước khi dữ liệu được phát ra khỏi ứng dụng**. Collector chỉ là lớp phòng thủ bổ sung. Nếu request body đã được gửi tới vendor observability, việc filter ở dashboard đã quá muộn.

### 5.1. Xác định event trước, không log object trước

Thay vì gọi một hàm ghi nguyên đối tượng request, hãy đặt tên sự kiện và các trường chẩn đoán:

- **checkout_payment_timeout:** route template, error code, service version, correlation ID an toàn, duration.
- **access_denied:** policy ID, loại hành động, resource reference, kết quả, actor reference được kiểm soát.
- **scheduled_deletion_completed:** asset class, job ID, số record xử lý, thời gian, trạng thái, không ghi bản ghi đã xóa.
- **customer_export_rejected:** recipient category, purpose ID, rule ID và lý do từ chối; không ghi nội dung file bị từ chối.

Tên và schema event là một phần của **data contract**. Mỗi lần thêm field vào event nên được kiểm tra tác động, vì một trường như customer_email có thể làm thay đổi phân loại và quyền của cả luồng log.

## 6. Thiết kế field allowlist và cấm ghi theo category

**Field allowlist** là danh sách tên field được phép đưa vào một loại log với điều kiện cụ thể. Nó an toàn hơn quy tắc chỉ “che các từ password, token” rồi ghi mọi thứ còn lại, vì SDK và ứng dụng có thể xuất hiện những trường mới.

Ví dụ:

| Loại event | Trường được phép | Trường không được chuyển vào |
|---|---|---|
| HTTP completion | service, route_template, method, status_class, duration_ms, request_id | raw_url, query, headers, cookies, body |
| Authentication failure | event_name, failure_code, timestamp, actor_ref theo policy | password, otp, access_token, session_cookie |
| Order processing error | order_event_ref, error_code, retry_count, duration | full_order, address, email, payment credentials |
| Data export audit | asset_id, purpose_id, actor_id, recipient_id, policy_version, decision | nội dung export, toàn bộ danh sách khách hàng |
| Delete job status | job_id, asset_id, affected_count, result, timestamp | record payload, token, nội dung vừa xóa |
| DB query failure | operation name, error class, query_template_ref | SQL parameters và giá trị dữ liệu thật |

### 6.1. Trường tự do là vùng rủi ro

Các field như message, description, notes, exception_message, sql_error và stack_context có thể chứa dữ liệu bất kỳ. Nếu một thư viện tạo thông điệp lỗi gồm giá trị đầu vào, việc log exception nguyên vẹn có thể lộ dữ liệu dù application code không gọi log request body.

Một thiết kế an toàn nên:

1. Chuẩn hóa **error code** và nhóm lỗi.
2. Giảm hoặc loại bỏ dữ liệu đầu vào khỏi thông điệp trước khi log.
3. Tách reference để điều tra trong hệ thống nguồn có quyền, thay vì sao chép payload sang log.
4. Thử cả đường lỗi validation, API, ORM, SDK, queue và retry.
5. Dùng chế độ debug đặc biệt chỉ nếu thật sự cần, có thẩm quyền và thời hạn giới hạn.

### 6.2. URL, headers và trace baggage

- **Raw URL** có thể mang token hoặc email trong query string. Ghi route template như /orders/{orderId} thay vì URI đầy đủ.
- **HTTP headers** có thể chứa Authorization, Cookie, Set-Cookie, API key hoặc header nội bộ nhạy cảm. Không ghi toàn bộ header map.
- **Trace baggage và span attributes** có thể lan tới nhiều dịch vụ; không đưa email, token hoặc nội dung giao dịch vào đó.
- **Metric labels** không nên chứa user ID, email, session ID hoặc request ID vì vừa tăng cardinality vừa tạo tập dữ liệu có thể liên kết.
- **Crash dump và memory snapshot** có thể chứa giá trị bí mật trong bộ nhớ; cần quy trình cấp quyền và retention riêng, không coi là log thông thường.

## 7. Metadata nhãn và cấu hình policy mẫu

Một chính sách có thể ánh xạ **data category**, mức nhạy cảm và mục đích logging sang hành động. Ví dụ YAML sau là **mô hình nội bộ minh họa**, không phải cú pháp của một bộ logging hoặc policy engine cụ thể.

~~~yaml
policy_id: LABEL_BASED_LOGGING_V1
owner: security-observability-governance
scope:
  environments: [production, staging]
  event_types: [application, audit, security, trace]

label_source:
  trusted: [approved_schema_registry, data_catalog, verified_annotations]
  reject_client_supplied_downgrades: true
  on_unknown_label: DROP_FIELD_AND_REVIEW

default_handling:
  raw_payload_logging: forbidden
  structured_event_allowlist: required
  raw_header_logging: forbidden
  raw_url_query_logging: forbidden
  no_sensitive_value_in_error_logs: true
  collector_revalidation: required

category_rules:
  ACCESS_SECRET:
    value_action: DROP
    never_log_raw: true
  PERSONAL_CONTACT:
    value_action: DROP
    replacement: use_approved_event_reference
  FINANCIAL_DETAIL:
    value_action: DROP
    replacement: use_result_code
  BUSINESS_IDENTIFIER:
    value_action: CONDITIONAL
    required:
      - approved_purpose
      - least_privilege
      - bounded_retention
  OPERATIONAL_STATUS:
    value_action: ALLOW_IF_SCHEMA_APPROVED

classification_rules:
  PUBLIC:
    output_requires_minimization: true
  INTERNAL:
    event_allowlist_required: true
  CONFIDENTIAL:
    no_raw_value_by_default: true
    export_review_required: true
  SECRET:
    no_raw_value: true
    secret_material_prohibited: true
  UNKNOWN:
    no_raw_value: true
    review_required: true

destinations:
  standard_app_logs:
    accepted_event_schemas:
      - http_request_completed_v2
      - checkout_error_v3
    access_policy_ref: OPS_LOG_READ_V2
    retention_policy_ref: APP_LOG_SHORT_TERM_V2
  security_audit:
    accepted_event_schemas:
      - data_access_decision_v2
      - privileged_action_v1
    access_policy_ref: SECURITY_AUDIT_READ_V2
    integrity_policy_ref: AUDIT_IMMUTABILITY_V1
    retention_policy_ref: SECURITY_AUDIT_V2

governance:
  review_on_schema_change: true
  review_on_new_recipient: true
  review_on_new_purpose: true
  audit_policy_version: true
~~~

**Điểm quan trọng:** một cấu hình ghi PERSONAL_CONTACT thành DROP không có nghĩa không thể ghi bất kỳ event nào có liên quan tới hành động của người dùng. Có thể ghi **mã sự kiện và tham chiếu có kiểm soát**, không ghi bản rõ email. Với audit bắt buộc liên kết tới một actor, cần chọn loại actor reference đáp ứng mục đích, quyền và retention.

### 7.1. Tách policy vào các tầng

Có thể tổ chức:

1. **Classification registry:** xác nhận category, level, source, policy version.
2. **Logging schema registry:** xác định sự kiện nào được tạo, trường nào được phép.
3. **Policy decision:** chọn DROP, MASK, AGGREGATE, REFERENCE_ONLY hoặc ALLOW theo mục đích và destination.
4. **Policy enforcement:** SDK/logger, instrumentation, collector, query gateway, export.
5. **Retention/lineage registry:** theo dõi nơi lưu, bản sao, TTL và yêu cầu xóa.

Nếu một tầng lỗi hoặc thiếu metadata, hệ thống nên **không phát raw dữ liệu nhạy cảm**. Việc không ghi chi tiết không nên làm mất toàn bộ khả năng điều tra: ghi một event lỗi an toàn với mã nguyên nhân và correlation ID có kiểm soát.

## 8. Ví dụ Spring Boot: logging an toàn theo hợp đồng sự kiện

Spring Boot có thể sử dụng SLF4J và các công cụ quan sát khác để ghi log. Ví dụ dưới đây **không phụ thuộc vào việc log thư viện nào tự động nhận nhãn**; nó minh họa cách **chủ động tạo bản ghi chỉ có field cần thiết**, thay vì in toàn bộ request.

~~~java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public final class CheckoutTelemetry {
    private static final Logger log =
            LoggerFactory.getLogger(CheckoutTelemetry.class);

    public void paymentTimeout(
            String trustedCorrelationId,
            long elapsedMillis,
            int retryCount) {
        // Correlation ID do backend tạo và xác minh, không lấy URL thô.
        log.warn(
            "event=checkout_payment_timeout " +
            "route=POST_/checkout " +
            "error_code=PAYMENT_TIMEOUT " +
            "correlation_id={} duration_ms={} retry_count={}",
            trustedCorrelationId,
            elapsedMillis,
            retryCount
        );
    }
}
~~~

Đoạn mã có các hạn chế cố ý: không truyền email, số thẻ, object đơn hàng, request body, token hoặc exception thô. Trong ứng dụng thật, **trustedCorrelationId** phải được cấp hoặc xác minh tại ranh giới tin cậy, có kích thước/định dạng giới hạn và không được dùng như credential.

Cách viết **không an toàn** là gọi một phương thức log với toàn bộ object nghiệp vụ hoặc sử dụng biểu thức nối chuỗi dữ liệu nhạy cảm:

~~~java
// Ví dụ KHÔNG NÊN áp dụng.
log.error("Checkout failed. request={}", checkoutRequest);
log.debug("Authorization: {}", authHeader);
~~~

Ngay cả khi logger ở mức DEBUG bị tắt, mã nguồn kiểu này dễ bị bật lại trong sự cố hoặc được lưu bởi instrumentation khác. Không đưa raw dữ liệu vào call log nhạy cảm là cách giảm rủi ro ngay từ thiết kế.

### 8.1. Gợi ý kiến trúc cho logging library

Một thư viện logging nội bộ có thể cung cấp các hàm theo sự kiện, chẳng hạn **logHttpResult**, **logSecurityDecision**, **logDeletionJobStatus**; các hàm nhận typed fields an toàn thay vì Map tùy ý.

Đầu ra có thể dùng JSON structured logging với event_schema_version. Một lớp kiểm tra runtime so các field với schema đã phê duyệt và chặn field không nằm trong allowlist trước khi serialize.

**Không nên biến mọi field thành String để “dễ log”**. Khi đó thông tin về category/type đã mất, và scanner khó nhận biết secret nằm trong một chuỗi tự do.

## 9. Pseudocode: quyết định theo label tại producer

~~~text
emitLogEvent(eventType, trustedActor, candidateFields, purpose):
    schema = approvedEventSchemas.get(eventType)
    if schema is missing:
        emitMinimalInternalFailure("UNKNOWN_LOG_EVENT_SCHEMA")
        return

    if not approvedLoggingPurposes.contains(eventType, purpose):
        emitMinimalInternalFailure("UNAPPROVED_LOGGING_PURPOSE")
        return

    safeFields = {}
    for field in candidateFields:
        if not schema.allows(field.name):
            continue

        label = trustedLabelRegistry.resolve(
            field.sourceAssetId, field.fieldPath, field.sourceVersion
        )

        if label is missing or label.state != VERIFIED:
            recordMetadataReviewNeeded(field.name)
            continue

        decision = loggingPolicy.decide(
            eventType, purpose, field.name, label, schema.destination
        )

        if decision.action == DROP:
            continue
        if decision.action == REFERENCE_ONLY:
            safeFields[field.name] = verifiedOpaqueReference(field)
        if decision.action == MASK:
            safeFields[field.name] = policyApprovedMask(field, decision)
        if decision.action == ALLOW:
            safeFields[field.name] = validateBoundedSafeValue(field)

    validateSchemaAndLimits(eventType, safeFields)
    emitStructuredEvent(eventType, safeFields, loggingPolicy.version)
~~~

Đây là pseudocode, không phải giải pháp sẵn dùng. Trong production cần thiết kế **đường lỗi của chính logger**, giới hạn dung lượng/kích thước event, an toàn đồng thời, version consistency, quyền đọc label, hiệu năng và cách không làm ngưng xử lý nghiệp vụ khi telemetry có vấn đề.

Một nguyên tắc quan trọng: **không gửi candidateFields chứa giá trị nhạy cảm sang collector ngoài tổ chức chỉ để chờ quyết định**. Quyết định DROP phải xảy ra **trước ranh giới truyền dữ liệu không được phép**.

### 9.1. Hiểu đúng “fail closed” với logging

Trong bối cảnh này, fail closed trước hết là **không phát dữ liệu thô khi thiếu nhãn, thiếu policy hoặc serializer lỗi**. Tùy mức quan trọng của nghiệp vụ, hệ thống có thể:

- Bỏ field nhạy cảm và ghi một event tối thiểu.
- Cách ly event chưa xác minh trong vùng tin cậy, có quyền và TTL riêng nếu thật sự cần.
- Chặn thao tác có rủi ro cao khi audit bắt buộc không thể được tạo một cách an toàn, theo thiết kế và yêu cầu đã duyệt.
- Cảnh báo cho on-call bằng mã lỗi không chứa payload.

Không suy diễn “fail closed” luôn có nghĩa **dừng toàn bộ dịch vụ** khi kho log gián đoạn; cần đánh giá yêu cầu sẵn sàng, khả năng chịu lỗi, tính bắt buộc của audit và rủi ro bảo mật ở từng luồng.

## 10. Structured log, correlation ID và nguy cơ liên kết dữ liệu

Một sự kiện có cấu trúc giúp kiểm soát trường tốt hơn log chuỗi tự do. Ví dụ JSON:

~~~json
{
  "event_schema": "checkout_error_v3",
  "timestamp": "2026-11-30T09:35:00Z",
  "service": "checkout-api",
  "route_template": "POST /checkout",
  "error_code": "PAYMENT_TIMEOUT",
  "http_status": 504,
  "duration_ms": 315,
  "correlation_id": "req-demo-a81c",
  "policy_version": "LABEL_BASED_LOGGING_V1"
}
~~~

Tất cả giá trị là **dữ liệu minh họa**.

Correlation ID có thể giúp liên hệ sự kiện từ nhiều dịch vụ mà không cần ghi email. Nhưng khi kết hợp với truy vấn ở hệ thống nguồn, correlation ID **vẫn có thể truy vết tới cá nhân**. Vì vậy cần:

- Tạo ID không đoán được hoặc không chứa danh tính trực tiếp.
- Tránh dùng session token, access token, số điện thoại hoặc email làm correlation ID.
- Hạn chế quyền join log với dữ liệu nguồn.
- Đặt retention phù hợp và kiểm soát xuất danh sách correlation ID.
- Đảm bảo không có dữ liệu bí mật trong baggage hoặc header propagation.

**Pseudonymization không đồng nghĩa dữ liệu vô danh.** Dữ liệu có thể liên kết được vẫn cần quản trị và bảo vệ.

## 11. Label-based logging qua collector, traces và metrics

Hệ thống quan sát phân tán có nhiều lớp. Nếu nguồn phát ra dữ liệu nhạy cảm, việc lọc ở dashboard không loại bỏ dữ liệu khỏi những điểm trung gian.

~~~mermaid
flowchart LR
    A["Application với field labels"] --> B["Safe event builder + allowlist"]
    B --> C["Telemetry collector tin cậy"]
    C --> D["Schema validation + redaction dự phòng"]
    D --> E["Log backend"]
    D --> F["Trace backend"]
    D --> G["Security audit storage"]
    E --> H["Query / dashboard theo quyền"]
    F --> H
    G --> I["Audit reviewer được ủy quyền"]
    E -. "Backup / cold tier" .-> J["Bản sao có retention"]
    C -. "Buffer / DLQ" .-> K["Queue có bảo vệ"]
    H --> L{"Export sang bên nhận?"}
    L -- "Không được phép" --> M["Chặn"]
    L -- "Được phê duyệt" --> N["Chia sẻ tối thiểu + audit"]
~~~

Điểm kiểm soát:

- **Producer:** chỉ tạo event đủ dữ liệu tối thiểu, loại trường cấm tại nguồn.
- **Collector:** xác minh schema, field mới, metadata policy, xử lý lỗi mà không in raw event.
- **Storage:** tách log có mức nhạy cảm khác nhau khi cần, phân quyền và mã hóa.
- **Query:** giới hạn truy cập theo nhiệm vụ, thời gian và trường; audit truy vấn/export nhạy cảm.
- **Export:** đánh giá mục đích, recipient, hợp đồng/điều kiện liên quan và khả năng xóa ở nơi nhận.
- **Queue/DLQ:** không để retry hoặc failed parsing khiến dữ liệu chưa lọc được giữ dưới dạng nguyên bản.
- **Backup/restore:** giữ quyền và xử lý các lệnh xóa/retention khi khôi phục.

### 11.1. Metrics không miễn áp dụng policy

Dù metric là số đo, các **label** như customer_id, email, session_id hoặc URL có ID làm metric trở thành dữ liệu liên kết được và tăng cardinality. Nên dùng route template, HTTP status class, region được giảm độ chi tiết và nhóm chức năng.

Ví dụ **không nên**:

~~~text
api_requests_total{customer_email="person@example.invalid",path="/orders/314159"}
~~~

Ví dụ hợp lý hơn:

~~~text
api_requests_total{route="/orders/{orderId}",method="GET",status_class="2xx"}
~~~

### 11.2. Sampling không hợp thức hóa dữ liệu cấm ghi

Lấy mẫu 1% trace không giải quyết việc một trace chứa private key hoặc token. Cần loại trường nhạy cảm **trước sampling hoặc trước khi chúng bị lưu/truyền tại vị trí không được phép**. Tail sampling có thể cần buffer trong quá trình quyết định, nên phải xem cả vị trí tạm giữ và thời hạn của buffer.

## 12. Audit log: vừa bảo toàn chứng cứ vừa giảm dữ liệu

Audit log khác log gỡ lỗi vì có thể cần truy vết **ai đã truy cập, sửa, xuất hoặc xóa dữ liệu**. Nhưng ngay cả audit cũng nên ghi **metadata quyết định**, không lưu bản sao nội dung của asset bị truy cập.

Ví dụ một event:

~~~json
{
  "event_name": "classified_data_export_denied",
  "timestamp": "2026-11-30T09:40:00Z",
  "actor_ref": "staff-demo-27",
  "asset_id": "commerce/orders",
  "classification": "CONFIDENTIAL",
  "purpose_id": "monthly_order_statistics",
  "recipient_ref": "external-destination-demo",
  "policy_id": "DATA_EXPORT_POLICY_V3",
  "decision": "DENY",
  "reason_code": "FIELD_OUTSIDE_APPROVED_PURPOSE"
}
~~~

Event trên không chứa email khách hàng, dữ liệu đơn hàng hay bản export bị từ chối.

Audit cần thêm các yêu cầu như:

1. Xác thực nguồn tạo event; tránh người dùng tự khai actor hoặc policy decision.
2. Bảo vệ tính toàn vẹn và hạn chế việc sửa/xóa dấu vết theo chính sách.
3. Đồng bộ thời gian và phân biệt thời điểm sự kiện với thời điểm ingest.
4. Giới hạn quyền query, download hoặc export audit.
5. Đặt retention theo mục đích, yêu cầu có hiệu lực và khả năng điều tra; không tự giữ vô thời hạn.
6. Có cơ chế phát hiện audit thiếu, sự kiện bị rơi hoặc pipeline ngưng hoạt động.

Một chính sách audit có thể cần thời hạn khác application log. Không áp đặt một số ngày chung cho mọi luật hoặc tổ chức.

## 13. Retention theo loại log, level và mục đích

**Classification level** cho biết mức bảo vệ, còn **retention** được quyết định theo mục đích, nghĩa vụ và vòng đời. Không có nguyên tắc “SECRET luôn giữ lâu nhất” hoặc “PUBLIC luôn giữ ngắn nhất”.

Bảng dưới chỉ là **ví dụ thiết kế vận hành**, không phải thời hạn pháp lý:

| Asset | Mục đích | Thời hạn minh họa để đánh giá | Lưu ý |
|---|---|---|---|
| Application log tối thiểu | Chẩn đoán lỗi gần thời gian thực | 7 ngày | Giới hạn field, quyền người xem |
| Trace đã lọc | Phân tích request phân tán | 72 giờ | Sampling và kiểm soát baggage |
| Metric tổng hợp | Đo xu hướng hệ thống | 90 ngày | Tránh label định danh, kiểm tra nhóm nhỏ |
| Security event | Điều tra hành vi bất thường | Theo yêu cầu/đánh giá riêng | Phân quyền hẹp và review định kỳ |
| Audit log | Truy vết hành động có trách nhiệm | Theo chính sách/nghĩa vụ được xác nhận | Toàn vẹn, bảo toàn có căn cứ |
| Debug capture đặc biệt | Tái hiện một lỗi cụ thể | Rất ngắn, theo phê duyệt sự kiện | Tắt tự động và xóa sau khi hoàn tất |

Trước khi áp dụng, cần xác định **mốc tính** (event time hay ingest time), vị trí lưu, bản sao, cold storage, export, ngoại lệ và chứng cứ purge.

### 13.1. Quy tắc xóa không chỉ áp dụng ở kho chính

Log có thể xuất hiện ở:

- Structured log store và trace store.
- Buffer, local file, container log và node rotation.
- Queue, retry, dead-letter queue.
- Export CSV, dashboard snapshot, incident attachment.
- Vendor observability và các bản sao phụ thuộc.
- Backup, cold archive và dữ liệu test.

Nếu một yêu cầu xóa hợp lệ hoặc retention hết hạn, phải xác định những bản sao nào nằm trong phạm vi và cách xử lý chúng. Không khẳng định “đã xóa khỏi mọi hệ thống” chỉ vì dashboard không còn tìm ra bản ghi.

### 13.2. Backup, restore và legal hold

Bản backup có thể không hỗ trợ xóa từng event lập tức. Cần mô tả chu kỳ hết hạn, quyền truy cập, cách hạn chế sử dụng và cách **áp dụng lại quyết định xóa khi khôi phục**. Nếu có nghĩa vụ giữ chứng cứ hoặc legal hold, phải có căn cứ, owner, phạm vi và thời hạn rà soát. Không giữ toàn bộ log vô thời hạn với lý do có thể cần điều tra.

## 14. Khi cần logging mở rộng để debug hoặc điều tra

Trong sự cố khó, kỹ sư có thể đề xuất bật DEBUG hoặc raw payload capture. Cần phân biệt **mức log** (INFO/DEBUG/ERROR) với **cấp phân loại dữ liệu** (INTERNAL/CONFIDENTIAL/SECRET): hai thứ không đồng nghĩa.

Tăng log level có thể làm phát sinh field nhạy cảm nếu code hoặc SDK thiếu an toàn. Do đó:

1. Xác định lỗi cụ thể và dữ liệu tối thiểu cần để chẩn đoán.
2. Thử **event schema mở rộng nhưng vẫn không chứa dữ liệu cấm ghi**.
3. Chỉ cân nhắc dữ liệu nhạy cảm thật nếu có mục đích, điều kiện xử lý và quy trình phê duyệt phù hợp; ưu tiên cách kiểm chứng không cần sao chép.
4. Giới hạn dịch vụ, người dùng, khoảng thời gian, nhóm tài khoản và destination.
5. Bảo vệ kho nhận riêng nếu có mức nhạy cảm cao; không đẩy vào log tập trung thông thường.
6. Thiết lập **thời hạn tự tắt**, owner và review trước/đúng hạn.
7. Kiểm tra và xóa bản debug, export, buffer và snapshot sau khi hết mục đích theo chính sách.
8. Ghi audit cấu hình bật/tắt mà không đưa payload vào ticket.

**Không được coi DEBUG là ngoại lệ mặc định để log credential, OTP, private key hoặc mật khẩu**. Những nhóm này nên được loại bỏ hoặc xử lý bằng cơ chế chẩn đoán không tiết lộ giá trị.

## 15. Quy trình khi phát hiện dữ liệu nhạy cảm đã lọt vào log

Giả sử một lỗi middleware khiến access token được ghi vào trace trước khi chuyển tới vendor observability.

Một quy trình xử lý có trách nhiệm:

1. **Xác minh tín hiệu:** loại dữ liệu, tuyến phát sinh, phiên bản ứng dụng, khoảng thời gian và nơi nhận; tránh sao chép giá trị thật vào kênh điều tra.
2. **Ngăn phát sinh tiếp:** sửa instrumentation hoặc cấu hình, chặn field tại producer; collector thêm quy tắc phòng thủ.
3. **Giới hạn truy cập:** tạm thu hẹp quyền tới asset log liên quan và chặn export tiếp theo khi cần.
4. **Xác định phạm vi:** log store, trace backend, buffer, DLQ, backup, dashboard, file đã tải và nhà cung cấp.
5. **Xử lý secret:** đánh giá hiệu lực token, khả năng bị sử dụng và nhu cầu thu hồi/rotation theo runbook.
6. **Đánh giá nghĩa vụ:** security, data owner và privacy/legal phối hợp xác minh điều kiện và trách nhiệm áp dụng; không tự kết luận pháp lý.
7. **Xử lý bản sao:** yêu cầu purge/retention theo khả năng và nghĩa vụ, xác nhận phản hồi của bên nhận.
8. **Hậu kiểm:** bổ sung regression tests, schema allowlist, cảnh báo phát hiện và audit việc thay đổi policy.

**Chỉ tăng nhãn log thành SECRET hoặc che token trong giao diện không giải quyết được việc dữ liệu đã bị truyền đi.** Đồng thời, chỉ xóa một dòng log chưa chắc làm credential hết hiệu lực. Đây là lý do kiểm soát **không phát sinh dữ liệu thừa từ đầu** thường có giá trị cao nhất.

## 16. Quản trị chính sách: owner, review và thay đổi

| Vai trò | Trách nhiệm |
|---|---|
| **Data owner** | Xác định loại thông tin, purpose, phạm vi dữ liệu cần cho nghiệp vụ và retention phù hợp |
| **Security owner** | Xác nhận rủi ro, hành động logging theo nhãn, quyền truy cập, xuất và ngoại lệ an ninh |
| **Privacy/legal** | Xác định các điều kiện, nghĩa vụ và giới hạn liên quan dữ liệu cá nhân hoặc hợp đồng |
| **Observability/platform owner** | Triển khai schema, collector, phân quyền, storage, monitoring và purge |
| **Service engineering owner** | Chỉ phát event tối thiểu tại producer, kiểm thử instrumentation và đường lỗi |
| **Data steward/catalog owner** | Duy trì taxonomy, provenance, version và mapping label |
| **Incident/risk owner được ủy quyền** | Quyết định biện pháp ứng phó hoặc rủi ro còn lại trong phạm vi quyền hạn |

### 16.1. Thay đổi nào phải kích hoạt review?

- Thêm field mới vào structured log hoặc trace.
- Thêm SDK, auto-instrumentation, crash reporter hoặc RUM.
- Bật request/response capture, raw exception logging hoặc DEBUG trên production.
- Đổi taxonomy, nguồn label hoặc cấu trúc data asset.
- Chuyển log đến vendor mới, vùng lưu mới hoặc cho nhóm mới truy cập.
- Dùng audit/security telemetry cho mục đích phân tích khác.
- Đổi thời gian lưu, backup, cold archive hoặc cơ chế xóa.
- Thêm khả năng export, query hàng loạt hoặc join với dữ liệu nhận diện.
- Phát hiện credential, thông tin cá nhân hoặc dữ liệu không được duyệt trong log.

Với thay đổi có nguy cơ hạ bảo vệ, cần security review và kiểm chứng kỹ thuật trước khi triển khai. Chính sách phiên bản mới không được làm những log cũ tự nhiên thành ít nhạy cảm hơn.

## 17. Kiểm thử label-based logging

Kiểm thử phải bao gồm **producer, collector, backend, dashboard, export và deletion**, không chỉ kiểm tra một hàm redact.

| Tình huống | Dữ liệu/cách thử | Kết quả mong đợi |
|---|---|---|
| SECRET ở field nguồn | Dùng credential giả lập trong request test | Giá trị không vào application log, trace, metric hoặc error |
| Nhãn UNKNOWN | Field mới không có metadata đáng tin | Không ghi raw, cảnh báo review |
| Client tự khai nhãn thấp | Gửi classification=PUBLIC trong request | Không được dùng để hạ nhãn nguồn |
| Allowlist | Thêm extra_field vào event | Field không được serialize hoặc event bị từ chối |
| HTTP URL | Request có query chứa chuỗi thử | Chỉ route template, không query |
| HTTP headers | Gửi Authorization/Cookie giả lập | Không ghi giá trị trong mọi tầng |
| Request body | Gây lỗi validation chứa dữ liệu thử | Không in body hay field nhạy cảm |
| Exception message | Exception chứa giá trị thử nhạy cảm | Log dùng mã lỗi/loại lỗi an toàn |
| Metric cardinality | Gửi nhiều user ID giả | Metric label không chứa ID cá nhân |
| Trace baggage | Truyền field nhạy cảm qua nhiều hop | Không forward/ghi trường cấm |
| Collector parse error | Gửi event sai schema | Log lỗi của collector không dump payload |
| DLQ / retry | Mô phỏng backend không sẵn sàng | Buffer/DLQ không thành kho raw dữ liệu nhạy cảm |
| Audit | Thực hiện export bị từ chối | Ghi actor ref, asset, purpose, decision, không ghi dataset |
| User không có quyền | Truy vấn log CONFIDENTIAL từ tài khoản thường | Bị từ chối và ghi audit phù hợp |
| Export ra vendor mới | Đổi destination không có trong policy | Chặn hoặc chuyển review |
| DEBUG bật tạm | Bật log level cao trong fixture | Trường cấm ghi vẫn không xuất hiện |
| Policy version đổi | Thêm event schema V2 | Phát hiện tác động, version được ghi vào audit |
| Nhóm dữ liệu tổng hợp | Một metric có nhóm rất nhỏ | Đánh giá nguy cơ suy luận, không tự công khai |
| Retention hết hạn | Dữ liệu test tới hạn | Kho chính và bản sao thuộc phạm vi được xử lý |
| Backup restore | Khôi phục snapshot có log đã xóa | Áp dụng lại retention/xóa và phân quyền |
| Sự cố secret lộ | Mô phỏng token giả xuất hiện ở trace | Có phát hiện, chặn nguồn, quy trình khắc phục và hậu kiểm |
| Dữ liệu test | Dựng staging và demo dashboard | Không sao chép production log nhạy cảm trái policy |

### 17.1. Cách viết regression test có giá trị

Nên tạo một tập **canary strings giả lập** mang tính nhận diện rõ ràng như DEMO_TOKEN_NEVER_REAL và DEMO_PERSON_CONTACT; sau đó kiểm tra ở nơi log **thực sự được nhận** (log store/trace backend/test collector), không chỉ tại memory của ứng dụng.

Kiểm tra cả:

- Mức INFO, WARN, ERROR, DEBUG.
- Đường thành công và lỗi.
- HTTP client, database driver, message handler, gateway, scheduler.
- SDK tự động gắn tag và exception.
- Collector retry, queue overflow, exporter failure.
- Nhiều môi trường và bản release khác nhau.

Không đưa token thật hoặc dữ liệu người dùng thật vào fixture. Test đỏ phải tạo lỗi có thể theo dõi nhưng không làm lộ giá trị thử trong kết quả CI công khai.

## 18. Chỉ số đánh giá hiệu quả chính sách

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ event schema có owner và purpose được phê duyệt | Mức quản trị dữ liệu logging |
| Tỷ lệ field có category/level và nguồn nhãn đáng tin | Khả năng ra quyết định theo nhãn |
| Số field ngoài allowlist bị phát hiện hoặc chặn | Schema drift và hiệu lực kiểm soát |
| Số lần canary giả lọt vào collector/backend | Chất lượng kiểm thử end-to-end |
| Số sự cố credential/PII trong log và thời gian khắc phục | Rủi ro thực tế |
| Tỷ lệ luồng log qua vendor được rà soát | Kiểm soát bên nhận và mục đích |
| Tỷ lệ người xem log có quyền đúng nhiệm vụ | Least privilege |
| Tỷ lệ tài sản log có retention và bản sao được kiểm kê | Khả năng quản lý vòng đời |
| Backlog purge, lỗi retry và số bản sao quá hạn | Hiệu lực xóa |
| Số lần bật debug kéo dài ngoài thời hạn | Nguy cơ mở rộng thu thập |
| Tỷ lệ release có test cho lỗi/SDK mới | Bao phủ thay đổi |
| Tỷ lệ truy vấn/export nhạy cảm được audit | Truy vết và trách nhiệm |

Không xem “không phát hiện PII trong log” là bảo đảm an toàn tuyệt đối: bộ dò có thể chưa hỗ trợ định dạng, nguồn log hoặc hệ thống phụ. Cần kết hợp schema, kiểm thử, kiểm tra thực tế và điều tra những thay đổi bất thường.

## 19. Sai lầm phổ biến

1. **Gắn label rồi log nguyên payload.** Nhãn không tự ngăn sao chép dữ liệu.
2. **Chỉ redaction tại dashboard.** Dữ liệu đã vào collector, backend và vendor.
3. **Mã hóa log rồi cho phép ghi mọi thứ.** Mã hóa không giải quyết thu thập thừa và quyền người xem.
4. **Đánh đồng log level DEBUG với classification level.** Bật DEBUG không được miễn chính sách về secret.
5. **Chỉ blacklist vài tên field.** Dữ liệu nhạy cảm có thể xuất hiện ở tên khác, raw exception và object dump.
6. **Không kiểm tra URL, headers, trace baggage.** Đây là đường đi phổ biến của token hoặc dữ liệu liên hệ.
7. **Dùng user ID/email làm metric label.** Vừa tạo dữ liệu nhận diện vừa tăng cardinality.
8. **Tưởng sampling giảm độ nhạy cảm.** Một bản ghi được lấy mẫu vẫn có thể chứa token.
9. **Coi mọi audit đều cần payload gốc.** Audit chủ yếu cần sự kiện, chủ thể, hành động, asset và quyết định.
10. **Dùng client-supplied label để cho phép ghi raw.** Người gửi có thể khai mức thấp không đáng tin.
11. **Không bảo vệ đường lỗi của collector.** Parse error, DLQ hoặc retry có thể lưu cả event bị từ chối.
12. **Không quản lý schema version.** SDK thêm field mới mà không có review.
13. **Gộp retention của audit và application log.** Hai loại có mục đích và nghĩa vụ khác nhau.
14. **Chỉ xóa tại kho log chính.** Bản sao, backup, export hoặc vendor có thể vẫn giữ.
15. **Không liên kết việc log với mục đích.** Dùng log an ninh cho phân tích tiếp thị mà chưa đánh giá.
16. **Đưa dữ liệu thật vào ticket khi điều tra log rò rỉ.** Tạo thêm một bản sao nhạy cảm.
17. **Không đo quyền query/export log.** Người xem log có thể đông hơn nhóm được đọc dữ liệu gốc.
18. **Không có fallback an toàn khi policy không sẵn sàng.** Hệ thống tự ghi raw để “không mất log”.

## 20. Bài tập thực hành: xây logging policy theo nhãn

**Bối cảnh:** Nền tảng đặt lịch sử dụng Spring Boot API, PostgreSQL, gateway, message broker và công cụ observability do nhà cung cấp vận hành. Hệ thống có các asset nguồn:

- **appointments:** appointment_id, email, phone, appointment_time, notes, status.
- **payment_events:** transaction_ref, result_code, payment_token_ref, amount.
- **auth_events:** actor_ref, login_result, session token chỉ dùng khi xác thực.
- **support_attachments:** PDF/ảnh/ghi chú tự do có thể chứa dữ liệu bất ngờ.
- **technical_metrics:** latency, error counts và route template.

Hiện tại API log toàn bộ request khi xảy ra lỗi, gateway ghi URL với query, traces có headers, còn một metric có label customer_id. Nhóm SRE muốn xem lỗi và độ trễ, nhóm an ninh cần truy vết truy cập dữ liệu, đối tác observability lưu telemetry trong môi trường khác.

Hãy thực hiện:

1. Lập danh mục các nguồn và **category/level sơ bộ** cho từng field liên quan; nêu điểm còn thiếu dữ liệu để xác nhận.
2. Định nghĩa ít nhất ba mục đích logging cụ thể: chẩn đoán lỗi, đo hiệu năng và kiểm toán truy cập.
3. Thiết kế **ma trận level + category → hành động logging** cho PUBLIC/INTERNAL/CONFIDENTIAL/SECRET/UNKNOWN; giải thích vì sao password và token phải bị loại dù ở kho log hạn chế.
4. Viết schema cho **appointment_update_failed** và **classified_data_export_denied**, chỉ có những field tối thiểu để khắc phục hoặc kiểm toán.
5. Viết policy YAML rút gọn cho allowlist, category cấm ghi, điểm đến, quyền đọc, policy version và retention policy reference.
6. Đề xuất cách thay việc log request body bằng event code, route template, correlation ID và thông tin thời lượng; nêu nguy cơ liên kết của correlation ID.
7. Vẽ pipeline từ producer đến collector, retry/DLQ, backend, dashboard, vendor, export và backup; chỉ rõ nơi enforcement và kiểm chứng.
8. Đề xuất policy riêng cho application log, security event, audit, metric và trace. Không áp dụng một TTL chung mà không xét mục đích.
9. Thiết kế một quy trình debug có giới hạn khi nhóm phát triển yêu cầu ghi log thêm thông tin; xác định người phê duyệt, thời hạn và điều kiện tự tắt.
10. Viết tối thiểu mười test cho URL query, headers, body, exception, label UNKNOWN, schema mới, metric label, audit, quyền truy cập và restore.
11. Giả lập trường hợp token thử bị gửi sang trace của vendor; trình bày các bước ngăn phát sinh, kiểm tra bản sao, đánh giá thu hồi và hậu kiểm mà không dùng credential thật.
12. Nêu cách đánh giá hiệu quả dựa trên tỷ lệ event theo schema, sự cố PII/secret, quyền export, backlog purge và độ bao phủ regression test.

**Gợi ý:** Với log chẩn đoán, chỉ cần event name, route template, error code, duration, status và correlation ID an toàn. Audit có thể cần actor reference, asset, hành động và quyết định, nhưng không cần nội dung tài sản. Quy tắc label phải đến từ nguồn đáng tin; trường chưa xác định không được tự đưa vào log thô. Khi SDK/collector thay đổi, test phải kiểm tra dữ liệu đã đến backend, không chỉ kết quả của hàm lọc tại ứng dụng.

**Ghi nhớ:** *Logging policy theo label* biến nhãn phân loại và loại dữ liệu thành **quy tắc ghi nhật ký có thể thực thi**. Kiểm soát cần bắt đầu từ producer, ưu tiên **không ghi dữ liệu không cần**, dùng schema allowlist, loại bí mật kỹ thuật, giới hạn quyền và mục đích, bảo vệ collector/bản sao, quản lý retention và xóa. Một nhãn đúng trong catalog chỉ có tác dụng khi các luồng log, trace, metric, audit và export **tuân thủ và được kiểm thử trong thực tế**.
