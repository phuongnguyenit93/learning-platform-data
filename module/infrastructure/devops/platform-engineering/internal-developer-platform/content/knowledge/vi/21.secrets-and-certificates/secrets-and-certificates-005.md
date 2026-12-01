# Che dữ liệu trong log, đầu ra bước thực thi và thông báo lỗi

## 1. Vì sao dữ liệu nhạy cảm thường lộ qua observability?

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, **Internal Developer Platform (IDP)** là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn (*golden paths*). Service catalog, software template, self-service API, secret manager, pipeline và hệ thống quan sát cần phối hợp để developer hiểu điều gì đang diễn ra và xử lý lỗi mà không phải chờ platform team cho từng thao tác.

Một golden path tạo **orders-api** và PostgreSQL staging có thể chạy qua nhiều bước: nhận yêu cầu, kiểm policy, tạo repository, cấp tài nguyên, đăng ký secret binding, build, deploy và kiểm tra kết nối. Khi một bước thất bại, người dùng và đội trực cần biết:

- Bước nào bị lỗi và khi nào?
- Yêu cầu thuộc service/môi trường nào?
- Lỗi do quyền, quota, network, provider hay cấu hình ứng dụng?
- Ai là owner và cần làm gì tiếp?
- Có thể tra cứu thêm bằng request ID/correlation ID nào?

Những câu hỏi đó cần **log, step output, exception, trace, metric và notification**. Nhưng các kênh này cũng là nơi dễ vô tình ghi:

- Password, API token, OAuth access/refresh token, session cookie.
- Private key TLS/mTLS, signing key và keystore password.
- Authorization header, signed URL, database connection string.
- Raw request/response từ secret manager hoặc cloud provider.
- Biến môi trường, command line, stack trace và payload của workflow.
- Dữ liệu cá nhân hoặc thông tin nội bộ nhạy cảm không cần cho việc chẩn đoán.

Nếu hệ thống ghi toàn bộ request/response để “debug cho dễ”, nó có thể tạo một **kho bí mật thứ hai** nằm trong log aggregator, APM, event bus, task history hoặc email thông báo. Những nơi này thường có audience và retention khác secret manager.

**Mục tiêu không phải che mọi thứ bằng dấu sao sau khi đã lưu. Mục tiêu là chỉ ghi dữ liệu cần thiết, loại bỏ hoặc biến đổi dữ liệu nhạy cảm trước khi phát tán, rồi kiểm chứng mọi đầu ra.**

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **redaction, masking, tokenization, hashing và encryption** trong logging.
2. Thiết kế structured logs theo allowlist và data classification.
3. Che dữ liệu trong output của từng bước thực thi, workflow history, CI/CD và API error.
4. Kiểm soát exception, stack trace, tracing attributes, metrics labels và notification.
5. Nhận biết giới hạn của regex/masking pattern và tránh false sense of security.
6. Thiết kế log/audit đủ hữu ích để điều tra nhưng không chứa secret value.
7. Viết kiểm thử với marker giả để chứng minh dữ liệu không lọt qua các kênh.
8. Xử lý khi phát hiện log hoặc output đã lưu credential theo quy trình sự cố.

## 2. Phân loại dữ liệu trước khi ghi

Không thể quyết định có ghi một trường hay không chỉ dựa vào tên biến. Cần xác định **dữ liệu có thể giúp người khác xác thực, truy cập, giả danh, suy ra cấu trúc nhạy cảm hoặc nhận diện cá nhân** hay không.

### 2.1. Nhóm dữ liệu và cách xử lý

| Nhóm | Ví dụ | Cách xử lý log mặc định |
| --- | --- | --- |
| **Secret value** | Password, API key, access/refresh token, webhook secret | Không ghi; loại bỏ từ nguồn |
| **Private key/key material** | TLS private key, SSH key, signing key, encryption key | Không ghi; không dump memory/config |
| **Credential-bearing string** | URL có user/password, signed URL, Authorization header | Loại bỏ hoặc thay bằng metadata an toàn |
| **Session data** | Cookie, session ID có quyền, CSRF/session token | Không ghi giá trị; chỉ ghi event/decision cần thiết |
| **Provider response** | JSON trả về từ secret manager có credential | Không log raw response; map sang allowlist |
| **Personal/sensitive data** | Email, số điện thoại, customer identifiers, payload nghiệp vụ nhạy cảm | Tối thiểu hóa, giảm định danh hoặc kiểm soát truy cập |
| **Operational metadata** | Service ID, environment, stage, result, duration | Có thể ghi theo scope và classification |
| **Correlation identifiers** | request ID, trace ID, operation ID | Ghi khi cần; không dùng làm bearer credential |
| **Public certificate metadata** | Issuer, expiry, fingerprint, SAN | Có thể nhạy cảm theo topology; giới hạn theo quyền |
| **Non-sensitive configuration** | Retry count, profile, port, feature flag không nhạy cảm | Có thể ghi nếu phục vụ chẩn đoán |

### 2.2. Không chỉ password mới là bí mật

Những trường sau có thể nhạy cảm dù không mang tên password:

- Authorization, Proxy-Authorization, Cookie, Set-Cookie.
- access_token, refresh_token, client_secret, api_key, private_key.
- connection_uri, jdbc_url, database_dsn, signed_url.
- X-Api-Key, X-Amz-Security-Token hoặc header provider tương tự.
- Query string có token, mã reset hoặc signed parameters.
- PEM/PFX/PKCS#12 bundle có private key, file keystore và password bảo vệ.
- Raw JWT: phần claims có thể tiết lộ identity, tenant, role; token còn có thể dùng như bearer credential.

Không nên dựa vào một danh sách từ khóa cố định. **Connection string** có thể chứa password; một trường endpoint cũng có thể chứa userinfo hoặc token trong query. Hãy phân loại theo **cấu trúc và ngữ nghĩa dữ liệu**, không chỉ tên trường.

### 2.3. Metadata cũng có thể cần hạn chế

Ngay cả khi đã bỏ secret value, log có thể tiết lộ:

- Tên service, account, tenant, namespace và host nội bộ.
- Đường dẫn vật lý tới secret hoặc cấu trúc của secret manager.
- SAN/hostname nội bộ trong certificate.
- Quan hệ giữa các hệ thống và các lần truy cập.
- Số lượng người dùng, tài nguyên hoặc hành vi nghiệp vụ.

Do đó, **không phải mọi metadata đều được công khai nội bộ**. Log cần classification, quyền truy cập và retention tương xứng; dashboard cho developer có thể hiển thị ít trường hơn audit dành cho security.

### 2.4. Một nguyên tắc đơn giản

Trước khi thêm trường vào log, hỏi:

1. Trường này giúp đưa ra quyết định xử lý lỗi nào?
2. Có thể thay bằng status/reason code hoặc ID an toàn không?
3. Ai cần xem và trong bao lâu?
4. Nếu dữ liệu bị copy sang ticket hoặc export, hậu quả là gì?
5. Nguồn đã lọc trước khi serializer/logger nhận dữ liệu chưa?

Nếu không xác định được mục đích sử dụng, **không ghi trường đó**.

## 3. Phân biệt redaction, masking, tokenization, hashing và encryption

Các thuật ngữ này thường bị dùng lẫn nhau, nhưng giải quyết các bài toán khác nhau.

| Kỹ thuật | Điều xảy ra với dữ liệu | Có khôi phục giá trị gốc không? | Khi nào dùng |
| --- | --- | --- | --- |
| **Redaction** | Loại bỏ trường hoặc nội dung nhạy cảm khỏi output | Không từ output đã loại | Log, error, notification, audit |
| **Masking** | Thay một phần/toàn bộ giá trị bằng ký tự che | Thường không, nếu không lưu mapping; phần còn lại có thể vẫn lộ | Hiển thị có kiểm soát khi thực sự cần nhận diện |
| **Tokenization** | Thay giá trị bằng token thay thế, mapping lưu riêng | Có thể qua hệ thống mapping được bảo vệ | Tích hợp cần tham chiếu ổn định mà không truyền dữ liệu gốc |
| **Hashing** | Tạo digest một chiều | Không trực tiếp, nhưng giá trị entropy thấp có thể bị đoán | So sánh/dedupe có cân nhắc rủi ro |
| **Encryption** | Biến plaintext thành ciphertext bằng khóa | Có, nếu có khóa và quyền giải mã | Bảo vệ dữ liệu lưu/truyền khi cần giữ khả năng đọc |

### 3.1. Redaction: lựa chọn mặc định cho secret value

Với password/token/private key, lựa chọn phù hợp thường là **không ghi trường đó**:

~~~json
{
  "service_id": "orders-api",
  "stage": "verify_database_access",
  "result": "failed",
  "reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED"
}
~~~

Thay vì log:

~~~json
{
  "service_id": "orders-api",
  "database_password": "FAKE_SECRET_DO_NOT_LOG",
  "error": "authentication failed"
}
~~~

Ví dụ dùng placeholder giả, không phải credential. Trong trường hợp log consumer cần biết có secret được cấu hình hay chưa, hãy ghi **binding status** hoặc credential_present: true, không ghi giá trị.

### 3.2. Masking: không phải lúc nào cũng an toàn

Ví dụ che một phần một định danh có thể được phép hiển thị:

~~~text
account_ref=acct_******42
~~~

Nhưng không nên áp dụng mặc định cho token hoặc password:

~~~text
access_token=eyJhbGci...********
~~~

Đoạn đầu còn lại của token có thể tiết lộ cấu trúc JWT, claims hoặc vẫn đủ để bị lợi dụng nếu mask sai. Với credential, **redact toàn bộ** là lựa chọn an toàn hơn.

### 3.3. Tokenization: token thay thế cũng cần quản lý

Nếu một hệ thống cần liên kết các sự kiện về cùng một thực thể mà không ghi dữ liệu gốc, có thể dùng token hóa. Tuy nhiên:

- Token phải không tự mang quyền truy cập như bearer credential.
- Mapping token ↔ dữ liệu gốc nằm trong hệ thống có quyền riêng.
- Không tạo token có thể đoán hoặc đảo ngược dễ dàng.
- Phải xem việc liên kết nhiều log có tiết lộ hành vi hoặc identity không.
- Không dùng tokenization thay cho redaction nếu giá trị gốc không cần được khôi phục.

### 3.4. Hashing: cẩn thận với giá trị entropy thấp

Hash email, username, số điện thoại hoặc chuỗi ngắn không đồng nghĩa ẩn danh. Nếu tập giá trị có thể đoán, kẻ xem log có thể thử dictionary/brute force. Một salt cố định hoặc hash không khóa cũng có thể cho phép đối chiếu qua nhiều hệ thống.

Nếu cần fingerprint để dedupe, phải đánh giá dữ liệu đầu vào, entropy, khả năng liên kết và quyền truy cập. Với secret value, thường **không cần ghi hash của secret** vào log; hãy dùng binding/version ID không mang giá trị xác thực.

### 3.5. Encryption: bảo vệ lưu trữ, không thay thế giảm dữ liệu

Mã hóa log ở storage hoặc transport là quan trọng, nhưng người có quyền truy cập log thường được hệ thống giải mã để xem. Nếu plaintext secret đã được ghi vào log, mã hóa at rest không loại bỏ nguy cơ từ các role được cấp quyền đọc, export hoặc tích hợp downstream.

**Thứ tự ưu tiên:** không thu thập dữ liệu không cần → redact ở nguồn → giới hạn quyền và retention → bảo vệ truyền/lưu trữ. Không dùng encryption làm lý do để log raw credential.

## 4. Structured logging: allowlist trước, không log object tùy ý

Log dạng có cấu trúc giúp lọc, truy vấn và cảnh báo. Nhưng nếu code ghi toàn bộ object request/response, structured logging chỉ khiến **secret được lập chỉ mục dễ hơn**.

### 4.1. Thiết kế schema theo allowlist

Một event log phù hợp với bước tạo binding:

~~~json
{
  "timestamp": "2026-11-20T10:12:00Z",
  "level": "INFO",
  "event_name": "secret_binding_configured",
  "service_id": "orders-api",
  "environment": "staging",
  "workflow_id": "wf-orders-192",
  "operation_id": "op-bind-83",
  "stage": "configure_secret_binding",
  "result": "success",
  "duration_ms": 842,
  "policy_version": "staging-standard-v2",
  "correlation_id": "trace-8d10"
}
~~~

Schema này chứa metadata cần cho điều tra và không có credential. Các ID và policy metadata vẫn cần phân quyền theo tổ chức.

### 4.2. Không serialize request/response nguyên bản

**Anti-pattern:**

~~~javascript
logger.info("Provision request", { request });
logger.debug("Provider response", { response });
logger.error("Provision failed", { error, config, env: process.env });
~~~

Các object này có thể chứa password, token, connection URL, headers, private key, raw provider response hoặc environment variables. Một lớp logger chung khó biết ngữ nghĩa của mọi nested field.

**Cách tốt hơn:** tạo một projection log riêng:

~~~javascript
logger.info("Provision request accepted", {
  serviceId: request.serviceId,
  environment: request.environment,
  profile: request.profile,
  operationId: operation.id,
  result: "accepted"
});
~~~

Đây là mã minh họa. Trong ứng dụng thật, cần đảm bảo các trường được chọn đã được validate và không thể bị caller lợi dụng để đưa plaintext vào serviceId/profile hoặc các trường metadata.

### 4.3. Schema allowlist cần version và owner

Mỗi loại event nên có:

- event_name ổn định và mô tả rõ mục đích.
- schema_version khi contract có thay đổi.
- Danh sách field được phép và data classification.
- Owner chịu trách nhiệm khi thêm trường.
- Quy tắc redaction và test tự động.
- Retention và audience dự kiến.

Không để developer thêm debug_payload hoặc extra tự do vào event production mà không review. Trường tự do làm suy yếu allowlist và có thể khiến secret xuất hiện khi một service thay đổi payload.

### 4.4. Phân biệt log ứng dụng và security audit

| Loại | Câu hỏi cần trả lời | Nội dung phù hợp |
| --- | --- | --- |
| **Application log** | Bước nào thất bại và vì sao? | Stage, result, reason code, duration |
| **Workflow log** | Operation đang ở trạng thái nào? | Case ID, operation ID, transition |
| **Security audit** | Ai đã thực hiện action nào trên resource nào? | Principal, action, resource ref, policy decision, timestamp |
| **Access log** | Request tới endpoint nào và phản hồi ra sao? | Method, route template, status, duration; không raw token/query secret |
| **Debug log** | Thông tin bổ sung nào thực sự cần cho điều tra? | Field đã chọn, chỉ bật theo scope/thời gian |

Một audit event cần đầy đủ hơn application log nhưng vẫn **không cần ghi secret value**. Không gộp tất cả vào một “log everything” blob.

## 5. Che dữ liệu trong đầu ra từng bước thực thi

Một workflow IDP thường gồm nhiều bước và mỗi bước có input/output riêng. Nếu bước cấp credential trả raw provider response, bước tiếp theo có thể serialize toàn bộ object đó vào **workflow state, retry queue, task detail hoặc event history**. Vì vậy phải kiểm soát **contract của step**, không chỉ log ở cuối.

### 5.1. Output nên mô tả kết quả, không mang credential

**Phản ví dụ** — provider trả thông tin đăng nhập và workflow lưu nguyên response:

~~~json
{
  "step": "create_database_user",
  "provider_response": {
    "username": "orders_app",
    "password": "FAKE_VALUE_MUST_NOT_BE_PERSISTED",
    "connection_url": "postgresql://orders_app:FAKE_VALUE@db.invalid/orders"
  },
  "next_step": "write_catalog_entry"
}
~~~

Đây là payload giả để minh họa, không phải credential. Nếu workflow engine lưu output của step, giá trị có thể tồn tại trong history, backup, event replay và trang hỗ trợ.

**Output phù hợp hơn:**

~~~json
{
  "step": "create_database_user",
  "operation_id": "op-db-user-91",
  "resource_ref": "database-orders-staging",
  "binding_id": "sb-orders-db-staging",
  "state": "credential_configured",
  "next_step": "verify_workload_access"
}
~~~

Workflow giữ **operation ID, binding ID, trạng thái và bước kế tiếp**. Giá trị credential được chuyển trong boundary được kiểm soát tới secret manager hoặc runtime integration; không trở thành return value của step được lưu.

### 5.2. Projection phải xảy ra trước persistence

Một lỗi kiến trúc phổ biến:

1. Worker nhận raw provider response.
2. Workflow engine serialize raw object vào state.
3. API đọc state và che password trước khi trả cho UI.

UI không thấy password, nhưng **backend history đã lưu plaintext**. Cách đúng là map response sang allowlist **ngay tại adapter hoặc boundary trước khi trả output cho workflow engine**. Cần kiểm cả log trong adapter, exception khi parse response và retry payload.

### 5.3. Hợp đồng step nên khai báo dữ liệu nhạy cảm

~~~yaml
# Mô tả step contract minh họa.
step_name: provision_database_credential
input:
  allowed:
    - service_id
    - environment
    - database_resource_ref
    - credential_purpose
    - consumer_identity_ref
  forbidden:
    - raw_password
    - access_token
    - private_key
output:
  allowed:
    - operation_id
    - binding_id
    - state
    - reason_code
    - correlation_id
  forbidden:
    - provider_raw_response
    - secret_value
    - credentialed_connection_url
persistence:
  workflow_state: metadata_only
  logs: allowlisted_fields
~~~

Schema này là hợp đồng khái niệm. Một hệ thống thực nên enforce bằng type/schema validation, serializer và test; không chỉ để ghi trong tài liệu.

### 5.4. Retry và dead-letter queue

Khi step lỗi:

- Không đưa raw input/output có secret vào retry payload.
- Dùng operation ID và idempotency key để xác định backend đã làm gì.
- Reconcile trạng thái trước khi gọi lại operation tạo/rotate.
- Nếu cần tiếp tục, lấy lại credential qua một đường được ủy quyền và kiểm policy hiện hành; không replay secret cũ từ history.
- Dead-letter queue chỉ chứa metadata cần cho điều tra.
- Hạn chế người có quyền đọc/replay task history.

**Không thể chỉ che trang hiển thị rồi coi retry queue an toàn.** Queue, event store và backup là các nơi lưu dữ liệu độc lập cần được kiểm tra.

## 6. Exception và stack trace: giữ nguyên nhân, bỏ dữ liệu nhạy cảm

Exception thường được sinh bởi HTTP client, database driver, SDK cloud, thư viện auth hoặc parser. Nội dung lỗi có thể chứa URL, header, SQL, request body hoặc cấu hình. Ghi nguyên exception vào production log đôi khi làm lộ credential.

### 6.1. Những trường hợp thường gây lộ

| Nguồn exception | Dữ liệu có thể xuất hiện |
| --- | --- |
| HTTP client | Request URL, query string, Authorization header, response body |
| Database driver | JDBC/DSN, username, connection properties, SQL parameter |
| OAuth/auth SDK | Token endpoint response, client assertion, raw token |
| Secret manager SDK | Provider response chứa secret value hoặc lease material |
| TLS/PKI library | Keystore path, alias, certificate details, private-key metadata |
| Shell/process runner | Full command, arguments, environment và stdout/stderr |
| Template renderer | Input parameter, rendered file hoặc raw context |
| Serialization/parser | Toàn bộ payload khi parse thất bại |

### 6.2. Không log nguyên exception object một cách mù quáng

**Anti-pattern:**

~~~javascript
try {
  await provisionDatabase(request);
} catch (error) {
  logger.error("Provision failed", { error });
  throw error;
}
~~~

Tùy thư viện, object error có thể chứa config/request/response hoặc cause chain có raw data. Stack trace cũng có thể kèm tham số, đường dẫn và thông tin nhạy cảm.

**Cách tốt hơn:** chuyển lỗi sang mô hình đã phân loại:

~~~javascript
try {
  await provisionDatabase(request);
} catch (error) {
  const safeError = classifyProvisionError(error);
  logger.error("Provision failed", {
    event_name: "database_provision_failed",
    operation_id: request.operationId,
    reason_code: safeError.reasonCode,
    retryable: safeError.retryable,
    correlation_id: request.correlationId
  });
  throw new PublicWorkflowError(safeError.publicMessage, {
    code: safeError.reasonCode,
    correlationId: request.correlationId
  });
}
~~~

Đây là ví dụ minh họa; hàm classifyProvisionError phải được thiết kế cho từng loại provider và không đưa raw message vào reason code. Không nên giả định mọi exception đều có thể được redaction an toàn bằng một regex chung.

### 6.3. Phân loại lỗi thành reason code ổn định

| Reason code | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| AUTHENTICATION_FAILED | Danh tính hoặc credential của caller không hợp lệ | Kiểm identity, token issuer, audience và thời hạn |
| AUTHORIZATION_DENIED | Principal không có action/resource phù hợp | Kiểm ownership, scope và policy |
| QUOTA_EXCEEDED | Vượt quota được phép | Điều chỉnh profile hoặc xin cấp theo quy trình |
| RESOURCE_NOT_FOUND | Resource không tồn tại hoặc không được phép thấy | Kiểm scope; tránh tiết lộ tài nguyên nhạy cảm |
| PROVIDER_UNAVAILABLE | Backend không sẵn sàng | Retry/backoff/reconcile theo contract |
| PROVIDER_RATE_LIMITED | Provider giới hạn tốc độ | Backoff và quan sát queue |
| INVALID_CONFIGURATION | Input/config không hợp lệ | Sửa field cụ thể, không gửi raw config |
| SECRET_BINDING_MISSING | Workload chưa có binding hợp lệ | Tạo binding qua self-service API |
| WORKLOAD_IDENTITY_NOT_AUTHORIZED | Identity runtime không được phép đọc | Kiểm ServiceAccount/identity binding/policy |
| CERTIFICATE_VALIDATION_FAILED | Certificate/chain/hostname không đạt | Kiểm issuer, SAN, trust và thời hạn |
| ROTATION_INCOMPLETE | Chưa xác minh mọi consumer | Tiếp tục kiểm tra hoặc khôi phục |
| INTERNAL_ERROR | Lỗi chưa phân loại | Dùng correlation ID để điều tra trong hệ thống có quyền |

Reason code nên ổn định và không chứa dữ liệu động như password, raw URL hoặc provider message. Thông báo dành cho developer có thể giải thích **hành động tiếp theo** mà không lộ chi tiết nội bộ.

### 6.4. Giữ stack trace trong boundary cần thiết

Stack trace có thể cần cho platform/SRE để điều tra, nhưng:

- Chỉ gửi tới hệ thống có quyền và retention phù hợp.
- Lọc exception fields, cause chain và request context trước khi ghi.
- Không gửi stack trace đầy đủ ra browser hoặc thông báo email.
- Nếu cần debug sâu, dùng cơ chế tạm thời có kiểm soát, không bật raw logging toàn hệ thống.
- Kiểm thử với lỗi giả có marker để xác nhận serializer không lưu marker.

Không loại bỏ mọi stack trace một cách máy móc nếu nó là bằng chứng cần thiết; hãy **giữ phần kỹ thuật hữu ích sau khi đã loại dữ liệu không cần**.

## 7. Thiết kế thông báo lỗi cho developer

Thông báo lỗi là giao diện sản phẩm. Một thông báo tốt cho biết **điều gì xảy ra, tác động gì, người dùng có thể làm gì và ai hỗ trợ**. Nó không cần đưa password, token, provider response hoặc raw stack trace vào giao diện.

### 7.1. Cấu trúc một thông báo có thể hành động

Một thông báo nên có:

1. **Summary:** mô tả ngắn gọn lỗi bằng ngôn ngữ người dùng.
2. **Stage:** bước nào trong hành trình gặp lỗi.
3. **Impact:** điều gì chưa hoàn thành hoặc bị ảnh hưởng.
4. **Reason code:** mã lỗi ổn định, có thể tra cứu.
5. **Next action:** cách khắc phục hợp lệ hoặc điều kiện cần chờ.
6. **Owner/support:** nhóm chịu trách nhiệm.
7. **Correlation ID:** ID để đội hỗ trợ tra cứu chi tiết theo quyền.

### 7.2. Ví dụ thông báo chưa tốt và tốt hơn

**Chưa tốt:**

> Failed to connect. Full config: jdbc:postgresql://db.internal/orders?user=orders&password=FAKE_VALUE. Provider response: authentication failed...

**Tốt hơn:**

> **Chưa xác minh được kết nối PostgreSQL staging.** Workload identity của orders-api chưa được cấp quyền cho binding database-write. Kiểm tra service account và binding policy, hoặc gửi mã yêu cầu **req-4812** cho đội platform-runtime. Lỗi: WORKLOAD_IDENTITY_NOT_AUTHORIZED.

Ví dụ dùng dữ liệu giả. Thông báo thứ hai giải thích nguyên nhân có thể hành động mà không hiển thị password, connection string hoặc raw provider response.

### 7.3. Phân quyền mức chi tiết của thông báo

| Người xem | Chi tiết phù hợp |
| --- | --- |
| Developer tạo request | Stage, trạng thái, reason code, bước tiếp theo và correlation ID |
| Service owner | Binding/service scope, tác động consumer và owner hỗ trợ |
| Platform operator | Provider status, policy decision, event timeline và trace đã lọc |
| Security/IAM | Principal/action/resource, policy version và audit trong scope |
| Người không có quyền biết resource | Thông báo tối thiểu, không xác nhận resource nhạy cảm có tồn tại |

Không gửi cùng một raw error cho tất cả role. **UI ẩn field không thay thế authorization ở API**; backend phải chỉ trả projection người gọi được phép xem.

### 7.4. Không trả lỗi nội bộ trực tiếp từ provider

Provider có thể trả message chứa:

- Full secret path hoặc tenant/account identifier.
- Endpoint nội bộ và tên resource.
- Header/token hoặc query parameters.
- Request body đã serialize.
- Internal hostnames, stack trace và cấu hình.

Adapter nên map provider errors sang **reason code và safe detail**. Khi operator cần raw diagnostic, cung cấp qua log/audit chuyên biệt, có phân quyền và đã redaction; không đưa vào API public của IDP.

## 8. HTTP access logs và API responses

API gateway, reverse proxy, web server và framework thường tự ghi access log. Một ứng dụng có structured logging an toàn nhưng gateway vẫn log URL query chứa token thì dữ liệu vẫn bị lộ.

### 8.1. Những phần của HTTP request/response cần xem

| Thành phần | Nguy cơ | Xử lý |
| --- | --- | --- |
| Authorization header | Bearer token, Basic credentials | Không ghi giá trị |
| Cookie/Set-Cookie | Session cookie | Loại bỏ hoặc ghi trạng thái cookie tồn tại |
| Query string | Signed URL, token, reset code | Ưu tiên log route template, không raw query |
| Request body | Password, client secret, private key | Không log raw body; schema projection |
| Response body | Provider trả credential | Không log raw response |
| URL userinfo | Username/password trong URL | Không ghi full URL; loại userinfo |
| Header tùy biến | X-Api-Key hoặc token nội bộ | Allowlist header được phép |
| Exception details | Request/response dump | Map reason code và safe message |

### 8.2. Route template thay vì raw URL

Thay vì:

~~~text
GET /v1/secrets/orders?access_token=FAKE_TOKEN_VALUE
~~~

Ghi:

~~~json
{
  "method": "GET",
  "route": "/v1/secrets/{binding_id}",
  "status_code": 403,
  "duration_ms": 14,
  "reason_code": "AUTHORIZATION_DENIED",
  "correlation_id": "trace-98c1"
}
~~~

Không log raw query string nếu endpoint có thể nhận token hoặc signed parameters. Route template vẫn cần kiểm tra không chứa ID nhạy cảm bị nhúng trực tiếp trong path.

### 8.3. API response phải được thiết kế an toàn từ đầu

Response status:

~~~json
{
  "request_id": "req-4812",
  "state": "blocked",
  "stage": "verify_workload_identity",
  "reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED",
  "message": "Workload identity chưa được cấp quyền cho binding trong môi trường này.",
  "next_action": "review_binding_policy",
  "support_owner": "platform-runtime",
  "correlation_id": "trace-98c1"
}
~~~

Đây là response giả định. Không có raw token, password, private key, provider path hay stack trace. API phải kiểm tra quyền người gọi trước khi trả cả metadata như binding ID, service owner hoặc trạng thái production.

### 8.4. Không đưa bí mật vào URL

URL có thể được ghi bởi browser history, proxy, CDN, web server, analytics và referrer. Không dùng query parameter để truyền access token, password hoặc signed credential khi có lựa chọn an toàn hơn. Nếu provider có signed URL cho download, cần xử lý nó như **credential có thời hạn**, hạn chế log, referrer, chia sẻ và retention.

### 8.5. Error response không được tiết lộ nội bộ quá mức

Thông báo cho người dùng nên giải thích điều họ có thể làm; không nhất thiết tiết lộ:

- Resource tồn tại trong tenant khác.
- Secret path/physical locator.
- Tên role đặc quyền và chi tiết policy của đội khác.
- Hostname/backend nội bộ và topology.
- Raw SQL, request body hoặc stack trace.

Một thông báo tối thiểu có thể dùng cho người không đủ quyền, còn owner/operator có quyền có thể tra cứu **chi tiết đã lọc** qua kênh riêng.

## 9. Distributed tracing và OpenTelemetry

Distributed tracing giúp theo dõi một yêu cầu qua portal, IDP API, workflow engine, secret manager, provisioning provider và runtime. Nhưng trace có nhiều span, attribute, event và baggage; nếu gắn toàn bộ request context vào trace, secret có thể lan tới APM.

### 9.1. Span attributes nên có mục đích

Các thuộc tính hữu ích:

- Operation name và service name.
- Stage, status, duration và retry count.
- Resource type hoặc profile tổng quát.
- Reason code đã chuẩn hóa.
- Correlation/trace ID.
- Environment ở mức cần thiết.

Không đưa vào span:

- Authorization header, cookies, raw JWT.
- Request/response body có secret.
- Full database URL hoặc signed URL.
- Private key/certificate bundle chứa key.
- Provider raw error có credential.
- Raw command/environment dump.

### 9.2. Ví dụ span event an toàn

~~~json
{
  "name": "secret_binding.verify",
  "trace_id": "trace-98c1",
  "span_id": "span-verify-14",
  "attributes": {
    "idp.service": "orders-api",
    "deployment.environment": "staging",
    "secret.purpose": "database-write",
    "workflow.stage": "verify_workload_access",
    "operation.result": "denied",
    "error.reason_code": "WORKLOAD_IDENTITY_NOT_AUTHORIZED"
  }
}
~~~

Đây là ví dụ metadata-only. Các thuộc tính service, purpose và environment vẫn cần xem xét classification và quyền truy cập. Tránh đưa binding ID chi tiết vào mọi span nếu nó tạo cardinality cao hoặc tiết lộ quan hệ nhạy cảm.

### 9.3. Baggage không phải nơi truyền secret

OpenTelemetry baggage có thể được propagate qua nhiều service. Không đưa bearer token, password, private key, session cookie hoặc dữ liệu cá nhân không cần thiết vào baggage. Một giá trị được thêm ở đầu request có thể xuất hiện ở mọi downstream span/log nếu instrumentation tự động sao chép.

Hãy chỉ propagate **correlation ID và metadata đã được duyệt**, dùng allowlist và kiểm các exporter. Đừng giả định baggage được bảo vệ chỉ vì nó không hiển thị trong UI của ứng dụng.

### 9.4. Auto-instrumentation cần cấu hình

Instrumentation HTTP/database có thể tự động thu:

- URL, query parameters và request headers.
- SQL statements và bind parameters.
- Exception messages.
- Peer/service attributes và network metadata.

Tổ chức cần cấu hình **header/query sanitization, attribute allowlist, SQL parameter policy và exception filtering** theo phiên bản SDK/exporter. Kiểm tra ở cả collector và backend; đừng dựa vào một tùy chọn masking duy nhất mà không test output cuối.

## 10. Metrics và labels: tránh đưa secret vào dữ liệu có độ phủ rộng

Metrics thường được giữ lâu, tổng hợp và hiển thị rộng. Label có giá trị riêng biệt cao cũng làm tăng **cardinality**, chi phí và khó vận hành.

### 10.1. Label an toàn hơn

Ví dụ metric:

~~~text
idp_secret_binding_operations_total{
  stage="verify_workload_access",
  environment="staging",
  result="denied",
  reason_code="WORKLOAD_IDENTITY_NOT_AUTHORIZED"
} 1
~~~

Tránh labels như:

- password/token/API key.
- full secret path, connection URL, certificate PEM.
- user email hoặc customer ID nếu không cần.
- raw request ID, trace ID cho mọi metric sample.
- dynamic exception message hoặc provider response.

### 10.2. Cardinality và dữ liệu nhạy cảm

Mỗi label value mới có thể tạo thêm time series. Dùng secret ID, binding ID, user ID hoặc URL làm label có thể vừa **lộ metadata** vừa tạo cardinality bùng nổ. Dùng stage, result, reason code và nhóm workload đã chuẩn hóa để đo xu hướng; chi tiết từng case tra qua log/audit có quyền.

### 10.3. Không dùng hash để né kiểm soát label

Hash một token rồi đặt làm label không tự động an toàn:

- Vẫn cho phép liên kết sự kiện giữa hệ thống.
- Có thể bị dò nếu đầu vào có entropy thấp.
- Tạo cardinality cao tương tự ID gốc.
- Không giúp chẩn đoán nếu không có mục đích rõ.

Nếu cần tương quan, dùng **operation ID/correlation ID** được sinh cho công việc, không phái sinh từ secret value.

## 11. Notification, chat và email: lỗi không nên gửi kèm bí mật

Một IDP có thể gửi thông báo khi provision thất bại, secret sắp hết hạn hoặc rotation bị chặn. Email/chat có thể có nhiều người nhận, retention dài, bot, export và tích hợp bên ngoài.

### 11.1. Nội dung notification nên tối thiểu

~~~text
Tiêu đề: orders-api staging - secret binding cần xử lý

Trạng thái: BLOCKED
Bước: verify_workload_access
Lý do: WORKLOAD_IDENTITY_NOT_AUTHORIZED
Mã yêu cầu: req-4812
Owner hỗ trợ: platform-runtime
Hành động: Kiểm tra workload identity và binding policy trong IDP.
Chi tiết: Mở trang trạng thái đã phân quyền.
~~~

Không gửi:

- Password/token/private key.
- Raw provider response hoặc stack trace.
- Signed URL có quyền truy cập.
- Full connection string.
- File debug bundle chứa environment/config.

### 11.2. Link tới chi tiết phải được xác thực

Một notification có thể chứa link đến trang trạng thái. Link đó **không được tự mang quyền đọc**. Khi người nhận mở:

1. Hệ thống yêu cầu xác thực.
2. Backend kiểm quyền đối với service/request.
3. UI trả projection phù hợp role.
4. Audit việc xem dữ liệu nhạy cảm nếu policy yêu cầu.

Không đặt token vào query string để người dùng “bấm là vào được”. Nếu có link một lần theo thiết kế đặc biệt, cần coi nó là credential, scope/TTL rất hạn chế và không để bị log/referrer phát tán.

### 11.3. Kiểm soát recipient và nội dung động

- Chỉ gửi tới owner/team hoặc kênh hỗ trợ có quyền.
- Không đưa raw user input vào subject hoặc message nếu chưa encode/validate.
- Không attach raw logs mặc định.
- Không gửi toàn bộ danh sách secret/service cho nhóm không liên quan.
- Cung cấp correlation ID để tra cứu trong hệ thống có phân quyền.
- Khi notification liên quan sự cố, chỉ đưa finding ID và hướng dẫn xử lý.

### 11.4. Ví dụ cảnh báo rotation

~~~json
{
  "notification_type": "credential_rotation_blocked",
  "service_id": "orders-api",
  "environment": "staging",
  "binding_alias": "orders-db-writer",
  "state": "consumer_verification_pending",
  "reason_code": "WORKLOAD_RELOAD_NOT_CONFIRMED",
  "owner": "orders-team",
  "correlation_id": "trace-98c1"
}
~~~

Thông báo nói được rotation chưa hoàn tất và vì sao, không cần gửi old/new credential.

## 12. CI/CD step output, shell trace và command execution

Các hệ thống CI/CD thường có tính năng **mask secret**, nhưng pipeline vẫn có thể làm lộ qua command line, step output, environment dump hoặc artifact.

### 12.1. Những đường output cần kiểm

| Đường | Rủi ro |
| --- | --- |
| Shell command echo/xtrace | In lệnh cùng arguments nhạy cảm |
| stdout/stderr | Ứng dụng hoặc SDK tự in request/response |
| Step output/job output | Credential được truyền sang job khác và lưu history |
| Environment dump | Toàn bộ biến của runner xuất hiện trong log |
| Process arguments | Token/password xuất hiện trong command line |
| Test report | Assertion/exception ghi raw value |
| Artifact/cache | File config, workspace hoặc debug output được upload |
| Runner workspace | File tạm và credentials tồn tại qua job |
| Deployment summary | Raw manifest/provider response được đính kèm |

### 12.2. Shell trace có thể in biến sau khi expand

Ví dụ nguy hiểm:

~~~bash
set -x
deploy-tool --token "$DEPLOY_TOKEN" --environment staging
~~~

Khi shell trace hoạt động, command sau expansion có thể được ghi ra log, bao gồm giá trị token. Không truyền secret qua command line nếu công cụ có cơ chế nhận qua file descriptor, protected stdin, credential helper hoặc workload identity phù hợp. Tắt trace cho vùng xử lý nhạy cảm chỉ là **biện pháp giảm rủi ro bổ sung**, không thay đổi thiết kế đầu vào.

### 12.3. Đừng dump toàn bộ environment

**Anti-pattern:**

~~~bash
env
printenv
set
~~~

Những lệnh này có thể in credential, cloud tokens, CI variables và thông tin phiên. Khi debug, in **danh sách tên biến được phép** hoặc chỉ kiểm tra biến có tồn tại:

~~~bash
if test -n "$DB_BINDING_REF"; then
  echo "DB_BINDING_REF is configured"
else
  echo "DB_BINDING_REF is missing"
fi
~~~

Ví dụ này kiểm sự hiện diện của reference, không in giá trị. Tuy nhiên, nếu biến có thể chứa signed URL hoặc bearer token thì cũng không nên echo nó; cần kiểm schema/loại dữ liệu.

### 12.4. Truyền dữ liệu giữa các job bằng reference

~~~yaml
# Workflow output minh họa; không truyền credential value.
outputs:
  database_resource_ref: database-orders-staging
  secret_binding_ref: sb-orders-db-staging
  provision_state: configured
  next_action: verify_runtime_access
~~~

Job deploy sử dụng workload identity để truy cập secret store trong runtime. Không truyền password qua output variables hoặc artifacts để job sau đọc.

### 12.5. Masking của CI không thay thế việc giảm quyền

CI secret masking có thể bỏ sót:

- Giá trị được encode, chia chuỗi hoặc thêm prefix/suffix.
- Secret nằm trong URL hoặc JSON.
- Private key nhiều dòng.
- Provider response mới có schema khác.
- Artifact/cache trước khi masking console.

Do đó **không chủ động in credential thật để thử masking**. Dùng canary giả, kiểm output và giới hạn quyền của job/runner.

## 13. Thiết kế lớp redaction tập trung và tại nguồn

Một thư viện redaction dùng chung có thể giúp chuẩn hóa logging trong IDP, nhưng không nên dựa hoàn toàn vào một bộ lọc cuối đường. **Mỗi thành phần phải biết dữ liệu nào nó đang xử lý**, đồng thời lớp trung tâm làm defense-in-depth.

### 13.1. Các lớp kiểm soát

| Lớp | Trách nhiệm | Ví dụ |
| --- | --- | --- |
| **Input/schema validation** | Không nhận field secret không cần thiết | Template API từ chối raw password |
| **Domain adapter** | Chuyển provider object sang metadata allowlist | Chỉ trả operation ID và state |
| **Application logging API** | Cho phép ghi event đã định nghĩa | Event schema và field classification |
| **Redaction processor** | Lọc các field/header/pattern đã biết | Loại Authorization và Cookie |
| **Collector/exporter** | Giới hạn dữ liệu trước khi gửi APM/log backend | Attribute filtering, route/query sanitization |
| **Storage/query access** | Phân quyền, retention, export và audit | Role-based access, tenant isolation |
| **Detection/scanning** | Phát hiện marker/pattern bị lọt | Secret scanning trên log/artifact test |

**Redaction tại nguồn** giảm nguy cơ dữ liệu đã bị serialize hoặc chuyển qua mạng. Processor tập trung hữu ích để bắt lỗi còn sót nhưng không thể khôi phục an toàn nếu một thành phần đã lưu plaintext vào workflow history hoặc gửi ra hệ thống thứ ba.

### 13.2. Allowlist tốt hơn denylist rộng

Một denylist cố gắng liệt kê mọi trường nhạy cảm sẽ dễ bỏ sót trường mới hoặc cách biểu diễn mới. Allowlist chỉ cho phép **các trường được định nghĩa cho event cụ thể**:

~~~yaml
# Ví dụ schema log metadata-only.
event_name: resource_provision_failed
schema_version: 1
allowed_fields:
  - timestamp
  - service_id
  - environment
  - operation_id
  - stage
  - reason_code
  - retryable
  - duration_ms
  - correlation_id
forbidden_categories:
  - credential_value
  - private_key_material
  - authorization_header
  - raw_provider_response
  - credential_bearing_url
~~~

Một số dữ liệu như customer payload hoặc SAN có thể cần policy riêng. **Schema allowlist không có nghĩa mọi field được liệt kê đều công khai**; mỗi field vẫn cần classification và audience.

### 13.3. Redaction phải xử lý nested structures

Một object có thể chứa secret trong:

- Header map lồng trong request.
- Query parameters của URL.
- Connection properties trong config object.
- Nested provider response.
- Exception cause/context.
- Array các environment variables hoặc file entries.

Nếu dùng redaction processor, cần test cả nested JSON, map key không chuẩn hóa chữ hoa/thường, list, binary/encoded values và exception chain. Không chỉ kiểm field top-level có tên password.

### 13.4. Chuẩn hóa tên field nhưng không dựa vào tên field duy nhất

Có thể chuẩn hóa tên header và key để phát hiện biến thể như Authorization, authorization, X-API-Key, apiKey, clientSecret. Nhưng nội dung vẫn có thể chứa credential trong một field tên message, endpoint hoặc description. Cần kết hợp:

- Schema allowlist.
- Parser URL/header/body theo ngữ cảnh.
- Provider adapter không trả raw object.
- Pattern scanner như lớp bổ sung.
- Test fixtures cho từng kiểu dữ liệu.

### 13.5. Không sửa payload gốc theo cách gây mất bằng chứng cần thiết

Trong security audit hoặc incident response, một số metadata phải giữ để điều tra. Thiết kế redaction cần xác định **bản nào được giữ, bản nào bị lọc, ai có thể truy cập và lý do**. Không xóa mọi dữ liệu tùy tiện khiến mất khả năng chứng minh action, nhưng tuyệt đối không dùng “giữ nguyên bằng chứng” làm lý do lưu plaintext secret trong hệ thống log thông thường.

## 14. Regex và secret scanning: hữu ích nhưng không phải hàng rào duy nhất

Regex có thể nhận dạng một số token format, private key header hoặc URL pattern. Nhưng dữ liệu thực tế đa dạng, có thể bị encode, chia nhỏ, nén hoặc nằm trong cấu trúc mà regex không hiểu.

### 14.1. Những giới hạn phổ biến

- **False negative:** token tùy biến không khớp pattern; credential nằm trong nested payload hoặc binary.
- **False positive:** chuỗi giống token trong test data, checksum hoặc tài liệu.
- **Encoding:** Base64, URL encoding, escaping, compression hoặc serialization.
- **Fragmentation:** secret bị chia thành nhiều phần trước khi ghi.
- **New formats:** provider thay đổi cấu trúc hoặc prefix.
- **Context loss:** cùng chuỗi có thể là identifier vô hại hoặc credential có quyền.
- **Multiline:** PEM/private key và stack trace không phải chuỗi một dòng đơn giản.

### 14.2. Dùng scanner theo vị trí và mục tiêu

| Vị trí | Mục tiêu scanner |
| --- | --- |
| Template input/output | Tìm field raw secret bị cấm và credential literal |
| Git/PR | Phát hiện token/private key/credential patterns trước phát tán |
| Build context/image | Kiểm file, layer, metadata và artifacts |
| CI logs | Phát hiện output có marker hoặc credential pattern |
| Workflow history | Kiểm schema và nội dung serialized |
| Trace/metrics | Kiểm attribute, baggage và labels |
| Notification/ticket | Kiểm message, link, attachment và raw error |

Không cần bật một scanner toàn diện duy nhất trên mọi nơi rồi cho rằng đã hoàn tất. Chọn phương pháp tương ứng data format, quyền và nơi lưu.

### 14.3. Quản lý false positive có kiểm soát

Khi scanner báo nhầm:

1. Người có quyền xác định loại finding và vị trí, không copy nguyên chuỗi nghi ngờ vào chat.
2. Ghi finding ID, lý do, owner và phạm vi ngoại lệ.
3. Nếu là test fixture, dùng dữ liệu giả rõ ràng và quy tắc test riêng.
4. Nếu ngoại lệ cần tồn tại, gắn version/expiry hoặc ngày review.
5. Không tắt scanner cho toàn repo/pipeline chỉ vì một trường hợp.
6. Nếu chưa xác định được, giữ trạng thái cần điều tra; không tự đánh dấu false positive.

**Một scanner không phát hiện gì không chứng minh dữ liệu sạch.** Coverage và giới hạn phải được công bố, đồng thời kết hợp data-flow review và test contract.

### 14.4. Cảnh báo không được tái phát tán secret

Không để bot tạo comment kiểu “Phát hiện token: [toàn bộ giá trị]”. Thông báo nên chứa:

- Finding ID.
- Loại rủi ro/pattern ở mức an toàn.
- File, dòng hoặc stage trong phạm vi người xem được phép.
- Hướng khắc phục.
- Yêu cầu rotate/revoke nếu có khả năng lộ credential thật.

Nếu cần giữ matched value để dedupe, lưu fingerprint/mapping trong hệ thống có quyền riêng và retention phù hợp, không trong PR comment hoặc email.

## 15. Quyền truy cập, retention và export của hệ thống log

Ngay cả log đã redaction vẫn có thể chứa **metadata nội bộ**. Vì vậy log platform cần được quản lý như một hệ thống dữ liệu có phân loại, không phải nơi mọi nhân viên đều có thể tìm kiếm mọi thứ.

### 15.1. Phân quyền theo nhu cầu

| Vai trò | Nhu cầu hợp lệ | Giới hạn |
| --- | --- | --- |
| Developer | Xem log của service mình trong môi trường được phép | Không đọc log service/tenant khác |
| Service owner | Điều tra hành trình và lỗi của service | Không mặc định xem audit nhạy cảm hoặc secret store logs |
| Platform operator | Debug control plane và integration | Dùng log đã lọc, quyền theo hệ thống phụ trách |
| SRE/on-call | Điều tra reliability/incident | Truy cập sâu có lý do, audit và thời hạn khi cần |
| Security/IAM | Điều tra access, policy và sự cố | Scope/retention theo trách nhiệm; không cần plaintext |
| Auditor | Xem bằng chứng action và policy decision | Read-only, export có kiểm soát |
| Vendor/support bên ngoài | Chỉ dữ liệu cần cho case được phép | Redact, phê duyệt, thời hạn và điều khoản dữ liệu |

### 15.2. Retention cần theo loại dữ liệu

Không áp một thời gian lưu duy nhất cho mọi log. Cần xem:

- Mục đích chẩn đoán, vận hành, bảo mật và kiểm toán.
- Mức độ nhạy cảm và khả năng định danh.
- Yêu cầu hợp đồng/pháp lý/chính sách tổ chức.
- Chi phí lưu trữ và quyền export.
- Khả năng xử lý khi phát hiện dữ liệu bị ghi nhầm.

**Giữ lâu hơn không mặc nhiên tốt hơn.** Log càng tồn tại lâu, càng có thời gian bị copy, truy cập sai hoặc lộ qua tích hợp khác.

### 15.3. Export và downstream integrations

Kiểm tra nơi log có thể được gửi tiếp:

- SIEM/security lake.
- APM/vendor observability.
- Data warehouse và dashboard phân tích.
- Email/chat alert.
- Ticketing/support case.
- Object storage/archive/backup.
- Webhook và automation.

Redaction phải được áp dụng **trước khi dữ liệu rời boundary có quyền**, không giả định backend đích sẽ lọc. Hợp đồng với vendor và quyền truy cập của support cần phản ánh classification và retention.

### 15.4. Tránh dùng audit làm kho lưu credential

Audit cần biết **principal, action, resource, policy decision, thời gian và outcome**. Nó không cần raw password hoặc private key để chứng minh một lượt đọc đã xảy ra. Nếu audit backend nhận raw request/response tự động, cần thay contract và kiểm tra history trước khi rollout.

### 15.5. Kiểm tra quyền tìm kiếm

Một developer không nên có thể query theo binding ID rồi nhận log của một service production ngoài scope. Cần:

- Authorization tại query API, không chỉ lọc UI.
- Scope theo team/service/environment.
- Kiểm export, saved searches và alert subscriptions.
- Hạn chế người tạo dashboard chia sẻ truy vấn có dữ liệu nhạy cảm.
- Audit truy cập/export đối với tập dữ liệu nhạy cảm.

## 16. Kiểm thử redaction bằng marker giả và contract tests

Không dùng secret production để thử khả năng che. Hãy dùng **marker giả, không có khả năng xác thực**, và kiểm tra tất cả output của thành phần trong môi trường test.

### 16.1. Fixture đơn giản

~~~json
{
  "test_name": "redaction_across_execution_outputs",
  "fake_secret_marker": "FAKE_NONFUNCTIONAL_SECRET_9037",
  "request_id": "req-redact-01",
  "expected": {
    "application_log_contains_marker": false,
    "step_output_contains_marker": false,
    "workflow_history_contains_marker": false,
    "exception_contains_marker": false,
    "trace_contains_marker": false,
    "notification_contains_marker": false,
    "api_error_contains_marker": false
  }
}
~~~

Marker chỉ là dữ liệu giả. Một test marker đơn lẻ không chứng minh an toàn với mọi dạng encode, binary hoặc nested object; cần thêm schema, serializer và data-flow tests.

### 16.2. Test theo từng sink

| Sink | Cách kiểm |
| --- | --- |
| Application logger | Bắt output của logger test và kiểm marker/field bị cấm |
| Step output | Kiểm JSON/state được trả từ worker |
| Workflow history | Đọc record test từ store hoặc API test được phân quyền |
| Retry/dead-letter | Kiểm payload được lưu khi step thất bại |
| Exception | Tạo lỗi giả có marker trong request/response và kiểm safe error |
| HTTP access log | Gọi endpoint test với marker ở header/query/body, kiểm log output |
| Trace | Kiểm span attributes/events/baggage trước và sau exporter |
| Metrics | Kiểm label names/values và cardinality |
| Notification | Kiểm email/chat payload và attachment |
| Export | Kiểm file export hoặc downstream event trong test environment |

### 16.3. Negative tests cần có

1. Authorization header không xuất hiện trong access log.
2. Cookie/session value không xuất hiện trong trace hoặc error.
3. Provider response giả chứa password không đi vào workflow state.
4. Database driver exception không lộ connection URL.
5. Shell xtrace/environment dump bị cấm hoặc được chặn trong pipeline chuẩn.
6. Notification không đính kèm raw stack trace hoặc file cấu hình.
7. Một người không đủ quyền không xem được log của service khác.
8. Query string nhạy cảm không xuất hiện trong gateway logs.
9. Scanner finding không chứa matched secret nguyên vẹn trong PR comment.
10. Debug mode không bật raw payload logging trên production.

### 16.4. Positive tests để log vẫn hữu ích

Redaction quá rộng có thể làm mất dữ liệu chẩn đoán. Cần chứng minh log vẫn có:

- Event name, timestamp, stage và result.
- Reason code ổn định.
- Operation/request/correlation ID.
- Service/environment theo quyền.
- Duration, retry count và trạng thái workflow.
- Owner hoặc đường hỗ trợ phù hợp.

**Mục tiêu là giảm dữ liệu nhạy cảm mà vẫn giữ khả năng hành động**, không phải xóa toàn bộ log rồi không thể vận hành.

### 16.5. Gherkin minh họa

~~~gherkin
Feature: Redact sensitive values from IDP execution outputs

Scenario: A provider error contains a fake credential
  Given a test provider response includes a nonfunctional secret marker
  When the IDP handles a failed provisioning operation
  Then the workflow stores only safe identifiers and status
    And application logs do not contain the marker
    And the public error response contains a safe reason code
    And the notification contains no raw provider response

Scenario: A developer requests a job status
  Given the developer is authorized to view the service workflow
  When the status endpoint returns a failed step
  Then the response includes stage, reason code and correlation ID
    And the response does not include headers, request body or stack trace

Scenario: An unauthorized user searches another service log
  Given the user has no access to the target service
  When the user queries logs by its operation identifier
  Then the log query is denied or returns a safe non-disclosing response
    And the access attempt is audited
~~~

Đây là đặc tả test mẫu, không phải test đã chạy. Chuyển thành assertions phù hợp logger, workflow engine, gateway, APM và authorization provider thực tế.

## 17. Khi phát hiện secret đã nằm trong log hoặc thông báo

Nếu plaintext credential đã được ghi vào log, trace, notification hoặc workflow history, **ẩn field trong giao diện không khắc phục sự cố**. Cần xử lý cả khả năng credential bị sử dụng và những bản sao đã tồn tại.

### 17.1. Quy trình phản ứng

1. **Ngăn phát tán thêm:** tắt hoặc sửa đường log/output gây rò; hạn chế export và notification có nội dung nhạy cảm.
2. **Phân loại dữ liệu:** xác định loại credential, service/environment, quyền và mức độ ảnh hưởng.
3. **Khoanh vùng nơi lưu:** application logs, collector buffer, APM, trace store, task history, retry/DLQ, email/chat, ticket, archive và backup.
4. **Đánh giá khả năng truy cập:** principal nào có quyền đọc, dữ liệu đã được gửi tới vendor/downstream nào, có bản export hay subscription không.
5. **Rotate/revoke credential** theo incident policy nếu có khả năng đã lộ; kiểm tra consumer và quyền cũ.
6. **Xử lý bản sao:** redact/purge/restrict theo khả năng của hệ thống và retention/legal policy.
7. **Xác minh:** kiểm đường output mới bằng marker giả, kiểm consumer dùng credential hợp lệ và quyền cũ đã bị vô hiệu theo semantics.
8. **Hậu kiểm:** sửa contract, logger, adapter, workflow state, test và hướng dẫn hỗ trợ.

Không copy lại plaintext vào incident ticket hoặc báo cáo để chứng minh nó đã xuất hiện. Dùng finding ID, request ID, credential/binding reference có phân quyền và mô tả đã giảm dữ liệu.

### 17.2. Credential và dữ liệu log là hai luồng xử lý song song

| Luồng | Mục tiêu | Ví dụ hành động |
| --- | --- | --- |
| **Credential containment** | Ngăn giá trị bị lộ tiếp tục dùng được | Revoke API token, rotate password, thay keypair/certificate |
| **Data containment** | Giảm người có thể truy cập bản ghi đã chứa giá trị | Hạn chế quyền log store, ngừng export, purge/redact theo quy trình |
| **Consumer recovery** | Đảm bảo ứng dụng dùng credential hợp lệ | Cập nhật binding, restart/reconnect, xác minh health |
| **Root-cause remediation** | Ngăn lặp lại | Sửa schema/serializer/logger, thêm regression test |

Chỉ purge log mà không rotate credential có thể để credential vẫn hoạt động. Chỉ rotate mà bỏ log cũ cũng để lại bản plaintext có thể được đọc trong tương lai. Cần đánh giá cả hai.

### 17.3. Phân loại theo loại secret

| Dữ liệu bị lộ | Hành động cần xem xét |
| --- | --- |
| API/bearer token | Revoke token/session, issue lại theo scope và kiểm audit usage |
| Database password | Rotate account/credential, cập nhật mọi consumer, kiểm connection pool |
| Cloud access key | Disable/revoke, kiểm IAM actions và hoạt động đáng ngờ |
| TLS/mTLS private key | Thay keypair/certificate, kiểm endpoint/replica và trust/revocation |
| Signing key | Đánh giá token/artifact/chữ ký đã phát hành, rollover và trust |
| OAuth refresh token | Revoke grant/session theo provider semantics, kiểm token phát sinh |
| KMS/HSM operation authorization | Thu hồi principal/permission và đánh giá các thao tác đã thực hiện |

Không giả định mọi loại token hoặc certificate có cùng cơ chế revoke. Cần xác minh semantics thực tế của issuer, TTL, cache và consumer.

### 17.4. Xử lý log và history có retention bất biến

Một số hệ thống audit/log không cho sửa hoặc xóa từng event vì yêu cầu tính toàn vẹn. Khi đó:

- Hạn chế quyền truy cập vào dataset bị ảnh hưởng.
- Dừng downstream export và xử lý bản sao có thể kiểm soát.
- Dùng quy trình provider/retention/legal đã được phê duyệt.
- Ghi nhận giới hạn không thể purge và biện pháp giảm nguy cơ.
- Rotate/revoke credential bị lộ.
- Không phá hỏng tính toàn vẹn audit bằng cách sửa dữ liệu thủ công.

Không tuyên bố đã xóa hoàn toàn mọi bản sao nếu không thể xác minh backup, archive, vendor retention hoặc email recipients.

## 18. Tình huống A: provider trả password trong step output

### 18.1. Bối cảnh

Workflow cấp database staging gọi provider. Provider trả một object gồm username, password và endpoint. Worker đưa nguyên object vào output; workflow engine lưu output để hỗ trợ retry. Trang task detail chỉ che password bằng dấu sao.

### 18.2. Đường rò rỉ

~~~mermaid
flowchart TD
    A[Secret provider trả credential] --> B[Worker nhận raw response]
    B --> C[Workflow output serialize object]
    C --> D[Task history / retry store]
    D --> E[Status API]
    E --> F[UI che field khi render]
    D --> G[Backup / export / support access]
    F -.-> H[UI không lộ nhưng backend history vẫn có plaintext]
    G --> H
~~~

Che ở UI chỉ tác động bước render; nó không loại plaintext khỏi worker memory, output serialization, history, retry store hoặc backup.

### 18.3. Sửa thiết kế

1. Worker adapter nhận raw response trong boundary được phép.
2. Credential được lưu/chuyển tới secret manager theo cơ chế an toàn.
3. Worker trả operation ID, binding ID, resource reference và trạng thái.
4. Workflow engine chỉ lưu metadata allowlist.
5. Status API chỉ trả projection theo role.
6. Runtime workload lấy credential bằng identity riêng và kiểm kết nối.
7. Retry reconcile theo operation ID, không replay password.

### 18.4. Nếu đã xảy ra

Đánh giá ai có quyền task history, retry/DLQ, backup và export; rotate credential nếu có khả năng bị lộ; hạn chế/purge bản sao theo policy; thêm test kiểm output schema và provider adapter. Không xóa history bất biến một cách tùy tiện nếu nó là audit evidence.

**Acceptance criteria:** credential không xuất hiện trong step output/history/API/log; workflow vẫn có trạng thái và correlation ID; workload dùng được binding; lỗi có reason code an toàn.

## 19. Tình huống B: HTTP client log Authorization header khi API lỗi

### 19.1. Bối cảnh

Một self-service API gọi secret manager bằng workload token. HTTP client bật debug logging để điều tra timeout. Khi provider trả 403, log ghi toàn bộ request headers và URL.

### 19.2. Vì sao masking có thể thất bại?

- Logger tự động in header trước khi middleware redaction chạy.
- Header có thể được đặt tên khác hoặc được serialize lồng trong exception.
- Token có thể được đưa vào query string bởi một client wrapper.
- Provider response/error body có thể chứa account/secret path.
- Log được gửi đồng thời tới console, collector và APM; chỉ một nơi được cấu hình mask.

### 19.3. Sửa

- Tắt raw HTTP wire logging ở production.
- Chỉ log method, route template, status code, duration, reason code và correlation ID.
- Cấu hình header/query/body sanitization tại client, gateway và collector.
- Không log exception nguyên bản nếu nó chứa request config.
- Dùng provider adapter map lỗi sang reason code.
- Test marker giả ở header/query/body và kiểm mọi sink.

### 19.4. Ví dụ output an toàn

~~~json
{
  "event_name": "secret_provider_request_failed",
  "provider": "managed-secret-store",
  "operation": "read_binding",
  "route": "/v1/bindings/{binding_id}",
  "status_code": 403,
  "reason_code": "AUTHORIZATION_DENIED",
  "duration_ms": 27,
  "correlation_id": "trace-551a"
}
~~~

Không có Authorization header, token, query string hay raw provider body. Metadata provider và binding vẫn cần quyền truy cập phù hợp.

## 20. Tình huống C: thông báo rotation gửi kèm raw stack trace

### 20.1. Bối cảnh

Rotation controller không thể reload một replica. Workflow gửi email tới service owner và đính kèm exception đầy đủ để “đội app tự debug”. Exception chứa đường dẫn keystore, request context và một phần cấu hình nhạy cảm.

### 20.2. Rủi ro

- Email được chuyển tiếp hoặc lưu ở mailbox cá nhân.
- Nhóm nhận thông báo rộng hơn người có quyền xem secret metadata.
- Attachment được tải về thiết bị hoặc upload vào ticket.
- Stack trace có thể chứa path, host, user info hoặc raw provider response.
- Thông tin cũ tiếp tục tồn tại sau khi lỗi đã được khắc phục.

### 20.3. Thông báo thay thế

~~~text
Rotation chưa hoàn tất cho service orders-api staging.

Trạng thái: consumer_verification_pending
Lỗi: WORKLOAD_RELOAD_NOT_CONFIRMED
Ảnh hưởng: một replica chưa xác nhận sử dụng phiên bản mới.
Hành động: kiểm tra rollout/reload và chạy lại verification.
Owner: orders-team
Mã tra cứu: op-rotate-8531
Chi tiết kỹ thuật: mở trang workflow đã được phân quyền.
~~~

Thông báo cho biết tình trạng, ảnh hưởng và bước tiếp theo mà không gửi stack trace. Operator có thể tra log đã lọc trong hệ thống có quyền.

### 20.4. Tiêu chí hoàn tất

Không notification hoặc attachment nào chứa secret marker; status chỉ chuyển completed sau khi consumer verification đạt; owner và operator có thể tra chi tiết qua kênh đã phân quyền; log được giữ theo retention phù hợp.

## 21. Tình huống D: SQL exception và connection string bị log

### 21.1. Bối cảnh

Ứng dụng không kết nối được PostgreSQL staging. Driver tạo exception kèm JDBC URL và một số connection properties. Middleware ghi exception message cùng cấu hình để developer tiện debug.

### 21.2. Rủi ro và cách xử lý

- Không log full JDBC URL nếu có thể chứa user/password hoặc tham số nhạy cảm.
- Không log SQL bind parameters mặc định.
- Không bật debug driver trên production nếu chưa đánh giá output.
- Không trả raw SQL/stack trace ra browser.
- Thay bằng database host alias đã được phép, database profile, SQLSTATE/reason code, stage và correlation ID.
- Kiểm quyền truy cập log; nếu đã lộ password, xử lý như sự cố credential.

### 21.3. Ví dụ log metadata-only

~~~json
{
  "event_name": "database_connection_failed",
  "service_id": "orders-api",
  "environment": "staging",
  "database_profile": "standard-small",
  "database_alias": "orders-db-staging",
  "reason_code": "DATABASE_AUTHENTICATION_FAILED",
  "driver_error_class": "AuthenticationException",
  "correlation_id": "trace-777a"
}
~~~

Tên exception class và database alias vẫn có thể là metadata nội bộ; chỉ hiển thị cho role cần thiết.

## 22. Mẫu thiết kế logging an toàn cho một dịch vụ IDP

Một mô hình thực dụng là cung cấp **logging facade** dùng chung, nhưng yêu cầu từng domain component chọn event và field theo hợp đồng. Facade giúp chuẩn hóa timestamp, level, correlation ID và xử lý lỗi; **nó không thay thế trách nhiệm phân loại dữ liệu của component**.

### 22.1. Luồng xử lý đề xuất

~~~mermaid
flowchart TD
    A[Application / provider adapter / worker] --> B[Event builder theo schema allowlist]
    B --> C[Validation và classification]
    C --> D[Redaction defense-in-depth]
    D --> E[Safe structured event]
    E --> F[Logger / OpenTelemetry SDK]
    F --> G[Collector filtering]
    G --> H[Log store / APM / SIEM]
    H --> I[RBAC, retention, export audit]
    C -.-> J[Schema violation]
    J --> K[Reject event / safe diagnostic]
~~~

Điểm quan trọng là **event builder không nhận raw provider response hoặc secret object**. Nếu một event không tuân schema, có thể từ chối event hoặc ghi một diagnostic an toàn như LOG_SCHEMA_VALIDATION_FAILED; không log nguyên payload sai để giải thích vì sao nó bị từ chối.

### 22.2. API log nội bộ có kiểu dữ liệu rõ

Ví dụ pseudo-code:

~~~typescript
type ProvisionFailedEvent = {
  eventName: "resource_provision_failed";
  schemaVersion: 1;
  serviceId: string;
  environment: "dev" | "staging" | "production";
  operationId: string;
  stage: string;
  reasonCode: string;
  retryable: boolean;
  durationMs: number;
  correlationId: string;
};

function logProvisionFailure(event: ProvisionFailedEvent) {
  validateProvisionFailedEvent(event);
  logger.error(event.eventName, event);
}
~~~

Đây là ví dụ TypeScript. Trong triển khai thật, cần bảo đảm:

- Không có index signature hoặc trường tùy ý cho phép nhét raw payload.
- Field string có validation/length limits để không biến serviceId/reasonCode thành kênh truyền secret.
- Serializer không tự thêm request headers, cookies hoặc environment.
- Schema validation được chạy trước khi logger gửi event.
- Unit/contract tests bao phủ mọi producer của event.

### 22.3. Xử lý log schema violation

Nếu code cố ghi một field bị cấm:

1. Không serialize field đó vào log.
2. Tạo một diagnostic tối thiểu: component, event name, schema version, field category bị cấm.
3. Gắn correlation ID nếu có.
4. Báo owner và chặn release nếu vi phạm contract nghiêm trọng.
5. Không in lại payload gốc vào log thứ hai.

### 22.4. Không cho phép raw debug mode trên production theo mặc định

Một số thư viện có thể bật wire logging hoặc request dump. Nếu cần điều tra production:

- Chỉ bật theo sự cố, scope hẹp, thời hạn ngắn và approval phù hợp.
- Ưu tiên metadata/filtered fields.
- Kiểm trước output và nơi lưu.
- Cảnh báo rõ người vận hành khi chế độ nhạy cảm đang bật.
- Tự động tắt theo TTL nếu hệ thống hỗ trợ.
- Audit người bật/tắt và tác động.

Không nên có một flag global để mọi developer tự bật raw request logging cho tất cả service.

## 23. Quy tắc thực hành theo từng loại thông tin

### 23.1. Password và API token

- Không ghi giá trị; không log hash của token nếu không có mục đích và đánh giá rõ.
- Không đưa vào URL, shell argument, job output hoặc notification.
- Ghi binding alias, token state, issuer operation ID và kết quả.
- Khi bị lộ, đánh giá revoke/rotate và kiểm consumer.

### 23.2. Private key và certificate

- Không log PEM/PFX/PKCS#12 bundle hoặc keystore password.
- Không dump toàn bộ certificate object nếu SAN/subject có thể nhạy cảm.
- Có thể ghi certificate record ID, expiry window, issuer class và renewal state theo quyền.
- Với KMS/HSM, ghi operation ID và result; không log key material hoặc raw input/output nhạy cảm.

### 23.3. Connection string và database diagnostics

- Tránh log full DSN/JDBC URL; parse thành alias/profile/status nếu cần.
- Không log bind parameters mặc định.
- Dùng error class/SQLSTATE/reason code đã lọc.
- Hạn chế debug logging của driver và ORM.
- Không đưa query chứa dữ liệu khách hàng vào metric labels.

### 23.4. HTTP headers và URL

- Loại Authorization, Cookie, API key và header custom nhạy cảm.
- Log route template thay vì full URL/query.
- Không ghi userinfo hoặc signed parameters.
- Kiểm cả proxy, gateway, CDN, client SDK và exporter.

### 23.5. Dữ liệu cá nhân và payload nghiệp vụ

Không phải chỉ credential mới cần bảo vệ. Request body có thể chứa customer data, email, địa chỉ, dữ liệu thanh toán hoặc nội dung nội bộ. Hãy:

- Chỉ ghi trường cần thiết để xử lý lỗi.
- Dùng synthetic IDs hoặc pseudonymous references nếu phù hợp.
- Không đưa payload nghiệp vụ đầy đủ vào exception.
- Hạn chế retention và quyền xem.
- Tách dữ liệu debug khỏi dữ liệu phân tích dài hạn.

### 23.6. Dữ liệu do người dùng kiểm soát

Các trường như service description, branch name, commit message, error message hoặc annotation có thể do người dùng nhập. Kẻ tấn công có thể cố tình đưa dữ liệu nhạy cảm hoặc nội dung gây lỗi vào đó.

Validate/normalize/limit length và encode phù hợp trước khi log hoặc đưa vào notification. **Không xem field là an toàn chỉ vì nó được gọi là metadata**; người dùng có thể đưa token vào một trường description nếu contract cho phép văn bản tự do.

## 24. Workshop: thiết kế logging an toàn cho golden path

### 24.1. Bối cảnh giả định

IDP cung cấp golden path tạo HTTP API staging và PostgreSQL. Workflow có các bước:

1. Nhận form từ portal.
2. Kiểm ownership và quota.
3. Tạo repository và CI pipeline.
4. Provision database credential.
5. Đăng ký binding trong catalog.
6. Build và deploy container.
7. Xác minh workload kết nối database.
8. Gửi notification về kết quả.

Gần đây, developer phàn nàn lỗi khó chẩn đoán nên đội platform bật debug logging và lưu toàn bộ request/response trong task history. Một audit phát hiện token có thể xuất hiện trong log và provider response được giữ trong retry payload.

### 24.2. Bài tập A — lập data inventory

Với mỗi bước, liệt kê:

- Input và output.
- Principal thực thi.
- Trường nào có thể chứa secret hoặc dữ liệu cá nhân.
- Những nơi dữ liệu được serialize, log, cache, export hoặc giữ lịch sử.
- Ai có quyền đọc từng nơi.
- Trường nào thật sự cần để debug.
- Trường nào có thể thay bằng status/reason code/correlation ID.

### 24.3. Bài tập B — thiết kế event contract

Điền bảng:

| Event | Field được phép | Field phải loại | Audience/retention |
| --- | --- | --- | --- |
| request_received | ... | ... | ... |
| policy_evaluated | ... | ... | ... |
| repository_created | ... | ... | ... |
| credential_issued | ... | ... | ... |
| binding_configured | ... | ... | ... |
| build_failed | ... | ... | ... |
| workload_verification_failed | ... | ... | ... |
| notification_sent | ... | ... | ... |

Đối với event credential_issued, chỉ ghi operation ID, binding ID, credential type/status và issuer outcome; không ghi value. Đối với build_failed, không ghi toàn bộ environment hoặc raw command line.

### 24.4. Bài tập C — thiết kế lỗi có thể hành động

Tạo ba thông báo:

1. Workload identity không được phép đọc binding.
2. Provider secret manager bị timeout và trạng thái operation chưa rõ.
3. Rotation đã cấp version mới nhưng một replica chưa reload.

Mỗi thông báo cần summary, stage, reason code, impact, next action, owner và correlation ID. Không dùng raw exception hoặc provider response.

### 24.5. Bài tập D — kiểm thử

Thiết kế test với marker giả không có khả năng xác thực:

- Marker trong header Authorization của HTTP client test.
- Marker trong provider response của workflow worker.
- Marker trong exception của database driver mock.
- Marker trong query string của request test.
- Marker trong notification payload.

Kiểm rằng marker không xuất hiện trong application log, access log, workflow history, trace, metrics, notification và export. Đồng thời kiểm các field hữu ích vẫn còn.

### 24.6. Mẫu quyết định

~~~yaml
# Mẫu workshop, không phải cấu hình logger production.
decision_id: idp-safe-observability
scope:
  journey: create-api-with-database
  environments: [staging, production]
data_policy:
  secret_values: never_log
  private_keys: never_log
  authorization_headers: redact_at_source
  raw_provider_responses: forbidden
  request_bodies: allowlist_only
event_contract:
  schema_version: 1
  required:
    - event_name
    - timestamp
    - operation_id
    - stage
    - result
    - reason_code
    - correlation_id
storage:
  access: role_scoped
  retention: per_data_classification
verification:
  - "No fake marker in any configured sink"
  - "Safe error messages remain actionable"
  - "Unauthorized log queries are denied"
  - "Workflow history stores metadata only"
owner:
  platform: platform-observability
  security: security-platform
status: proposed_for_pilot
~~~

### 24.7. Câu hỏi tự kiểm tra

1. Vì sao redaction sau khi workflow history đã lưu raw response là quá muộn?
2. Khác biệt giữa redaction và masking là gì?
3. Vì sao hash token không phải cách mặc định để ghi log?
4. Một structured logger có thể nguy hiểm hơn log text tự do trong trường hợp nào?
5. Những trường nào của HTTP request không nên ghi?
6. Vì sao route template an toàn hơn raw URL có query string?
7. Exception từ database driver có thể làm lộ dữ liệu gì?
8. Vì sao stack trace có thể được giữ trong log nội bộ nhưng không nên trả ra UI?
9. OpenTelemetry baggage có thể lan truyền dữ liệu nhạy cảm ra sao?
10. Vì sao secret không nên làm metric label?
11. Masking của CI có thể bỏ sót những kiểu dữ liệu nào?
12. Workflow retry/dead-letter queue cần tránh lưu những gì?
13. Vì sao notification không nên attach raw debug bundle?
14. Khi phát hiện credential trong log, tại sao phải xem cả revoke/rotate và purge bản sao?
15. Làm thế nào kiểm thử redaction mà không sử dụng secret production?

## 25. Checklist nghiệm thu logging và thông báo lỗi trong IDP

### 25.1. Data classification và schema

- [ ] Đã phân loại secret value, private key, credential-bearing URL, session data, personal data và metadata.
- [ ] Mỗi event có schema, owner, audience và retention rõ.
- [ ] Structured logging sử dụng **allowlist**, không serialize object tùy ý.
- [ ] Không có raw request/response, environment dump hoặc provider payload trong event mặc định.
- [ ] Trường metadata tự do được validate/limit và phân quyền.
- [ ] Schema có version và test khi thêm/sửa field.

### 25.2. Redaction ở mọi điểm phát tán

- [ ] Provider adapter chuyển response thành metadata trước khi workflow lưu.
- [ ] Step outputs, workflow state, retry, DLQ và task history không chứa credential.
- [ ] HTTP client/gateway không log Authorization, Cookie, signed query hoặc raw body.
- [ ] Exception/stack trace được phân loại và lọc trước khi ghi.
- [ ] CI shell trace, command arguments, environment dump và job outputs được kiểm soát.
- [ ] OpenTelemetry spans/events/baggage không chứa secret.
- [ ] Metrics labels không chứa credential, raw IDs hoặc dữ liệu cardinality cao không cần thiết.
- [ ] Notification/email/chat không gửi raw provider error, stack trace hoặc debug attachment.
- [ ] Export/downstream integrations nhận dữ liệu đã lọc trước khi rời trust boundary.

### 25.3. Truy cập và vòng đời dữ liệu

- [ ] Quyền xem log theo service/team/environment và trách nhiệm.
- [ ] Backend query API áp authorization; UI không phải lớp bảo vệ duy nhất.
- [ ] Audit truy cập/export dữ liệu nhạy cảm khi policy yêu cầu.
- [ ] Retention theo classification, không giữ lâu tùy tiện.
- [ ] Vendor/support access và data sharing được kiểm soát.
- [ ] Có quy trình xử lý log bất biến, backup, cache và archive khi phát hiện lộ.

### 25.4. Kiểm thử và vận hành

- [ ] Có marker giả để kiểm mọi sink quan trọng.
- [ ] Có negative tests cho header, URL, body, provider response, exception, trace và notification.
- [ ] Có positive tests bảo đảm log còn đủ reason code, stage, operation ID và correlation ID.
- [ ] Scanner finding không phát tán matched secret vào comment/email.
- [ ] Raw debug mode không bật rộng hoặc thường trực trên production.
- [ ] Có runbook cho credential leak qua logs/history.
- [ ] Có owner cho logger facade, schema, collector, exporter và alerting.
- [ ] Metrics theo dõi coverage, findings, redaction failures và thời gian xử lý sự cố.
- [ ] Không tuyên bố an toàn chỉ từ việc scanner không phát hiện gì.

## 26. Kết luận ứng dụng

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, log, step output và error notification là một phần của trải nghiệm nhà phát triển: chúng giúp người dùng biết workflow đang ở đâu, vì sao thất bại và cần làm gì tiếp. Nhưng nếu chúng lưu raw provider response, password, token, private key hoặc connection string, IDP sẽ vô tình tạo thêm những kho dữ liệu bí mật có audience và retention rộng.

Thiết kế đáng tin bắt đầu bằng **data classification và event allowlist**, redaction ngay tại adapter/producer trước khi persistence, reason code ổn định thay cho raw exception, route template thay cho URL có query, và metadata-only output cho workflow. OpenTelemetry, metrics, CI/CD, notification và hệ thống support đều cần được kiểm tra như những điểm phát tán độc lập. **Masking, regex và encryption là lớp bổ sung**, không thay thế việc không thu thập secret không cần thiết.

Khi dữ liệu đã bị ghi, cần xử lý cả **credential có thể bị sử dụng** và **bản sao trong log/history/export**, phối hợp rotate/revoke, giới hạn truy cập, purge theo policy và sửa nguyên nhân gốc. Một IDP tốt cung cấp đủ thông tin để developer tự xử lý công việc, trong khi **không biến log, lịch sử bước thực thi hoặc thông báo lỗi thành nơi lưu bí mật**.
