# Ngăn lộ bí mật trong cấu hình, kế hoạch, thông báo lỗi và nhật ký

Hệ thống khai báo thường lưu cấu hình, biểu thức, query plan, workflow và trạng thái mong muốn dưới dạng dữ liệu. Những dữ liệu này có thể được in ra, serialize, gửi qua network, lưu vào cache, đính kèm trong exception hoặc đưa vào log để debug. Nếu secret được nhúng trực tiếp vào các cấu trúc đó, một thao tác quan sát tưởng như vô hại có thể làm lộ credential tới người không có quyền truy cập.

Secret thường gồm password, API token, private key, certificate key, database credential, signing key, session token và credential tạm thời. Dữ liệu nhạy cảm rộng hơn còn gồm thông tin cá nhân, dữ liệu khách hàng, payment data và thông tin nội bộ. Bài học này tập trung vào việc giữ secret ngoài cấu hình và artifact có thể quan sát, chỉ resolve ở runtime trong boundary được kiểm soát, đồng thời làm sạch nội dung trước khi đưa vào plan, exception, log, trace hoặc snapshot.

Nguyên tắc quan trọng là **truyền tham chiếu tới secret qua các giai đoạn khai báo; chỉ lấy giá trị secret tại đúng boundary cần sử dụng**. Công cụ inspect nên hiển thị nguồn tham chiếu, loại credential và trạng thái quyền truy cập, không hiển thị plaintext. Redaction cần được thiết kế theo schema và allowlist, không chỉ dựa vào việc tìm một vài tên field có chữ `password`.

## 1. Secret có thể rò rỉ ở nhiều nơi

Một credential không chỉ có nguy cơ lộ trong file cấu hình. Nó có thể xuất hiện ở:

- File YAML/JSON/TOML, DSL source hoặc template sau khi render.
- Environment variable, command-line argument hoặc process listing.
- AST, query plan, workflow definition và serialized execution artifact.
- SQL text, bind parameter dump hoặc database error.
- Exception message, stack trace, nested cause và suppressed exception.
- Application log, access log, audit event và debug output.
- Distributed trace, span attribute, baggage và metric label.
- Snapshot giá trị trung gian, heap dump, crash dump và thread dump.
- Cache, checkpoint, message header, dead-letter queue và retry payload.
- CI log, build artifact, test report và deployment output.

Secret có thể bị lộ gián tiếp. Ví dụ, một exception không in password nhưng in JDBC URL chứa username và token; một plan không in API key nhưng lưu toàn bộ header; một metric label chứa query parameter có credential. Cần xem toàn bộ đường đi của dữ liệu, không chỉ nơi secret được khai báo.

## 2. Phân biệt secret, sensitive data và public configuration

Không phải mọi cấu hình đều cần xử lý như secret. Phân loại giúp đặt đúng quyền và retention.

| Loại dữ liệu | Ví dụ | Cách xử lý điển hình |
|---|---|---|
| Public configuration | Tên service, feature flag công khai | Có thể hiển thị theo policy |
| Operational metadata | Timeout, replica count, endpoint nội bộ | Giới hạn quyền tùy môi trường |
| Sensitive business data | Email, customer ID, payment metadata | Minimize, mask hoặc pseudonymize |
| Secret | Password, token, private key | Không đưa vào artifact/log; lấy từ secret store khi cần |
| Ephemeral credential | Short-lived access token, lease | Giới hạn TTL, scope và khả năng replay |

Một giá trị không có tên `secret` vẫn có thể là secret. Ví dụ URL có query parameter `access_token`, certificate PEM, cookie header hoặc chuỗi connection string. Phân loại phải dựa trên semantics và nguồn dữ liệu, không chỉ dựa trên tên thuộc tính.

## 3. Đưa secret vào đặc tả bằng reference, không bằng plaintext

Trong DSL hoặc cấu hình desired state, nên mô tả nơi lấy secret:

```yaml
database:
  endpoint: db.internal.example
  username: reporting-service
  password:
    secretRef:
      provider: vault
      path: applications/reporting/database
      key: password
```

Đây là reference minh họa, không phải credential thật. Đặc tả chỉ chứa provider, path và key cần thiết. Secret resolver sẽ lấy giá trị tại runtime khi component được cấp quyền cần sử dụng.

Ví dụ không an toàn:

```yaml
database:
  username: reporting-service
  password: "<PLAINTEXT_SECRET>"
```

Khi plaintext nằm trong file cấu hình, nó có thể bị copy vào source control, artifact build, plan, error dump hoặc log. Không nên coi việc file được mã hóa bằng base64 là bảo vệ secret; base64 chỉ là encoding.

### 3.1. Reference cũng cần được bảo vệ

Secret reference thường ít nhạy cảm hơn giá trị secret nhưng vẫn có thể tiết lộ tên môi trường, service, đường dẫn vault hoặc cấu trúc hệ thống. Chỉ hiển thị phần reference cần thiết và giới hạn quyền truy cập metadata nếu nó tiết lộ topology hoặc workload nhạy cảm.

### 3.2. Không resolve secret trong giai đoạn parse hoặc plan inspection

Parser và logical planner thường không cần plaintext credential. Chúng chỉ cần biết node tham chiếu tới một secret có kiểu hoặc capability phù hợp. Resolve quá sớm khiến giá trị bị giữ trong AST, plan cache, debug representation hoặc compiler diagnostic lâu hơn cần thiết.

## 4. Secret resolution tại runtime và ranh giới tin cậy

Một pipeline an toàn có thể tách các giai đoạn:

```mermaid
flowchart TD
    A[Declarative config with secret reference] --> B[Parse and validate reference]
    B --> C[Plan stores reference and type metadata]
    C --> D[Authorize workload identity]
    D --> E[Resolve secret at runtime]
    E --> F[Use credential in protected client boundary]
    F --> G[Discard or rotate in-memory material]
    B --> H[Inspect/log sanitized metadata]
    C --> H
```

Resolver nên chạy dưới workload identity của service hoặc job đang thực thi. Caller chỉ được lấy secret mà identity đó có quyền đọc. Không nên dùng một credential quản trị dùng chung cho mọi workload.

### 4.1. Resolve muộn và dùng trong thời gian ngắn

Lấy secret gần thời điểm sử dụng giúp giảm thời gian plaintext tồn tại trong memory. Tránh resolve toàn bộ secret của module ngay khi ứng dụng khởi động nếu chỉ một nhánh workflow cần một credential.

### 4.2. Không truyền secret qua mọi tầng

Thay vì thêm password vào context chung, truyền một handle hoặc credential provider tới component thực sự cần nó. Client tạo connection có thể nhận secret trong boundary hẹp rồi giữ connection đã xác thực; operator khác chỉ cần nhận kết quả, không cần biết credential.

### 4.3. Không để secret trở thành field của plan

Physical plan có thể được serialize hoặc cache. Plan nên giữ parameter slot hoặc secret reference, không giữ plaintext. Khi execution bắt đầu, executor lấy credential từ provider và gắn vào client/connection với lifecycle rõ ràng.

## 5. Secret store, workload identity và quyền tối thiểu

Secret store tập trung giúp quản lý quyền, version, rotation và audit. Các lựa chọn có thể gồm cloud secret manager, vault service, orchestrator secret facility hoặc hardware-backed key service.

Một thiết kế tốt cần:

- Workload identity riêng cho service/job.
- Chỉ cấp quyền đọc đúng secret path/key cần thiết.
- Tách credential giữa development, staging và production.
- Tách quyền đọc secret khỏi quyền sửa policy hoặc quản trị secret store.
- Audit ai/identity nào đã đọc secret, vào thời điểm nào.
- Giới hạn TTL và hỗ trợ revoke/rotate.
- Không cấp secret production cho CI job không cần truy cập production.

### 5.1. Least privilege theo workload

Một query worker chỉ cần credential đọc warehouse không nên có quyền đọc signing key của deployment service. Một controller quản lý replica count không nên có quyền lấy database root password. Phân chia quyền theo chức năng làm giảm tác động khi một thành phần bị xâm nhập.

### 5.2. Secret scope và tenant isolation

Trong hệ thống multi-tenant, resolver cần xác thực tenant/workload context trước khi lấy secret. Không lấy secret bằng key chỉ do caller gửi lên mà không kiểm tra quyền. Cache secret phải phân vùng theo identity, tenant và version.

### 5.3. Authorization và name resolution là hai việc khác nhau

Việc một secret reference resolve được tới một key tồn tại không có nghĩa caller được phép đọc key đó. Resolver phải kiểm tra authorization tại boundary đáng tin cậy, kể cả khi plan đã được validate trước đó.

## 6. Không để secret xuất hiện trong AST, plan và plan cache

Một AST có thể chứa literal, parameter và reference. Nếu người dùng viết:

```text
connect(database, password = "<PLAINTEXT_SECRET>")
```

thì secret có thể tồn tại trong parser token, AST literal, error location, serialized plan hoặc debug printer. Thiết kế DSL nên có kiểu `SecretRef` riêng và từ chối literal secret trong những vị trí yêu cầu credential.

Ví dụ an toàn hơn:

```text
connect(
  database = resource("reporting-db"),
  credential = secretRef("vault://apps/reporting/db#password")
)
```

### 6.1. Parameter metadata thay cho parameter value

Khi explain plan, có thể hiển thị:

```text
BindParameter:
  name: customerToken
  type: String
  sensitive: true
  value: <redacted>
```

Plan vẫn hữu ích cho việc debug kiểu và vị trí parameter mà không hiển thị giá trị. Cần đánh dấu sensitivity trong schema/AST để mọi renderer và serializer áp dụng cùng policy.

### 6.2. Plan cache không được giữ credential plaintext

Plan cache có thể tồn tại lâu hơn request và được chia sẻ giữa executions. Chỉ cache plan đã sanitize; credential được bind ở execution context. Khi credential version thay đổi, connection/client pool có thể cần refresh theo policy mà không phải serialize secret vào plan.

### 6.3. Plan fingerprint không được chứa secret

Nếu fingerprint được tạo bằng cách hash toàn bộ query text đã nội suy literal, giá trị secret vẫn có thể bị suy ra bằng dictionary attack nếu entropy thấp. Tốt hơn là fingerprint AST chuẩn hóa với sensitive literal được thay bằng placeholder/type marker; không đưa plaintext vào hash input có thể xuất hiện trong log hoặc metric.

## 7. Parameter binding và tránh secret trong SQL text

Không nối credential hoặc dữ liệu nhạy cảm vào câu SQL bằng string concatenation.

Không an toàn:

```java
String sql = "SELECT * FROM accounts WHERE api_token = '"
    + token + "'";
```

An toàn hơn:

```java
String sql = "SELECT * FROM accounts WHERE api_token = ?";
try (PreparedStatement statement = connection.prepareStatement(sql)) {
    statement.setString(1, token);
    try (ResultSet rows = statement.executeQuery()) {
        // Process rows inside the authorized boundary.
    }
}
```

Parameter binding ngăn giá trị được chèn trực tiếp vào SQL text và giảm nguy cơ SQL injection. Tuy nhiên, driver, proxy hoặc diagnostic mode vẫn có thể ghi bind value nếu được cấu hình như vậy. Cần tắt hoặc redaction parameter logging ở mọi tầng.

### 7.1. Identifier không thể thay bằng bind parameter

Table name, column name và sort direction thường không bind được như literal parameter. Nếu DSL cho phép dynamic identifier, resolve từ allowlist/schema registry và quote theo dialect; không ghép identifier tùy ý từ input người dùng.

### 7.2. Connection string và URL

Tránh ghi connection URI chứa `user:password@host` hoặc token trong query string. Nếu API yêu cầu URL, hãy dùng credential provider riêng hoặc cấu trúc config tách endpoint và secret reference. Khi log URI, parser phải loại userinfo và sensitive query parameter.

## 8. Redaction trong cấu hình và config dump

Một lệnh `printConfig()` hoặc endpoint `/debug/config` có thể làm lộ secret nếu serialize object trực tiếp.

Thiết kế nên dùng renderer riêng cho mục đích quan sát:

```text
database:
  endpoint: db.internal.example
  username: reporting-service
  password: <redacted>
  credentialSource: vault
```

Renderer nên dựa trên schema metadata như `sensitive: true`, `secretRef`, `classification: SECRET`, thay vì chỉ dò key có tên `password` hoặc `token`.

### 8.1. Ưu tiên allowlist field được hiển thị

Một allowlist gồm endpoint, timeout, pool size và credential source thường an toàn hơn denylist tìm các field tên nhạy cảm. Denylist dễ bỏ sót field mới như `clientAssertion`, `privateKeyPem`, `signedCookie` hoặc `connectionUri`.

### 8.2. Nested object và collection

Redaction phải đệ quy qua map, list, array, record và object lồng nhau. Cần xử lý cả alias/reference để tránh một object được serialize qua đường khác rồi lộ field chưa che.

### 8.3. Redaction trước serialization

Không serialize toàn bộ object rồi mới dùng regex thay chuỗi secret. Plaintext đã có thể xuất hiện trong buffer, temporary file hoặc exception. Hãy chuyển object thành safe projection trước, rồi serialize projection đó.

## 9. Thông báo lỗi không được phản chiếu secret

Exception từ driver hoặc remote API đôi khi chứa:

- URL/connection string đầy đủ.
- Header `Authorization` hoặc `Cookie`.
- SQL có literal đã nội suy.
- Request/response body.
- File path hoặc environment variable.
- Token trong query parameter.

Không trả nguyên văn lỗi dependency cho client. Chuyển thành error code và thông báo tổng quát, giữ chi tiết đã sanitize trong kênh nội bộ có quyền hạn phù hợp.

Ví dụ:

```text
Client response:
  code: DEPENDENCY_AUTH_FAILED
  message: The data source rejected the configured credential.
  requestId: 8f2...

Internal diagnostic:
  dependency: reporting-db
  operation: open-connection
  credentialSource: vault
  credentialVersion: v12
  causeClass: AuthenticationException
  secret: <redacted>
```

### 9.1. Không nối secret vào exception message

Tránh:

```java
throw new IllegalStateException("Authentication failed for token " + token);
```

Thay vào đó:

```java
throw new AuthenticationException(
    "Authentication failed for configured credential"
);
```

Nếu cần chẩn đoán, ghi credential reference/version hoặc request ID đã sanitize, không ghi credential value.

### 9.2. Nested cause và suppressed exception

Sanitize message ở exception ngoài cùng chưa đủ nếu logger in cả cause chain hoặc suppressed exception. Cần áp dụng policy trên toàn exception graph, gồm lỗi từ close/cleanup và lỗi remote client.

### 9.3. Stack trace cũng có thể chứa dữ liệu

Stack trace thường hữu ích, nhưng exception message và custom frame metadata có thể chứa input nhạy cảm. Dùng error serializer có policy rõ; không giả định mọi stack trace đều an toàn để gửi ra client hoặc log công khai.

## 10. Logging: ghi metadata cần thiết, không ghi credential

Log nên giúp xác định sự kiện và điều tra lỗi mà không sao chép secret.

Thông tin thường hữu ích:

- Request/execution ID.
- Service, operation và dependency name.
- Secret reference hoặc logical alias đã được phép hiển thị.
- Secret version hoặc rotation generation.
- Error code và exception class.
- Duration, retry count và result category.
- Identity/workload ID ở mức không nhạy cảm.

Tránh ghi:

- Password, access token, private key hoặc certificate private material.
- Authorization/Cookie header.
- Raw request/response body chưa redaction.
- Full connection string.
- Bind parameter nhạy cảm.
- Environment dump hoặc toàn bộ process arguments.

### 10.1. Structured logging

Structured log giúp gắn classification vào field. Ví dụ:

```json
{
  "event": "credential_resolution_failed",
  "executionId": "run-42",
  "dependency": "reporting-db",
  "credentialSource": "vault",
  "credentialVersion": "v12",
  "errorCode": "ACCESS_DENIED"
}
```

Không có secret value trong event. Schema log nên đánh dấu field nhạy cảm để collector, exporter và SIEM tiếp tục áp dụng policy.

### 10.2. Log level không phải security boundary

Đặt secret ở `DEBUG` vẫn là lộ secret nếu debug log được bật trong production, được gửi tới vendor hoặc lưu lâu dài. Không log plaintext ở bất kỳ level nào nếu policy không cho phép.

### 10.3. Sampling không phải redaction

Chỉ log 1% request vẫn có thể làm lộ credential của request được chọn. Redact trước sampling và export; sampling chỉ giảm số lượng event, không thay thế bảo vệ nội dung.

## 11. Distributed tracing, baggage và metrics

Trace attribute và baggage có thể được truyền qua nhiều service, đôi khi ra khỏi trust boundary nội bộ. Không đưa secret vào span name, attribute, baggage hoặc event.

Ví dụ metadata an toàn hơn:

```text
credential.provider = "vault"
credential.version = "v12"
credential.kind = "database-password"
credential.resolution = "success"
```

Không gắn `credential.value`, `Authorization` header hoặc token vào span.

### 11.1. Metric label không được chứa secret hoặc identifier nhạy cảm

Metric label có cardinality cao làm tăng chi phí, nhưng vấn đề bảo mật còn nghiêm trọng hơn: token, email hoặc customer ID có thể bị phát tán sang hệ thống metrics với quyền truy cập rộng. Chỉ dùng label thuộc allowlist có cardinality được kiểm soát.

### 11.2. Trace exporter là một data sink

Collector, sampling service và observability vendor đều là nơi dữ liệu được lưu/đọc. Áp dụng cùng classification, encryption, access control và retention policy như log store.

## 12. Debug snapshot, heap dump và crash artifact

Snapshot của AST, plan hoặc intermediate value có thể chứa credential nếu secret đã bị resolve quá sớm hoặc object giữ reference tới credential.

Biện pháp:

- Snapshot AST/plan trước khi resolve secret.
- Nếu phải quan sát sau resolution, chỉ ghi metadata và redacted projection.
- Không dump raw request context hoặc toàn bộ environment.
- Giới hạn quyền tải heap dump, thread dump và crash artifact.
- Mã hóa artifact khi lưu và truyền.
- Đặt TTL và xóa theo policy.
- Kiểm tra artifact trước khi đính kèm ticket hoặc chia sẻ với vendor.

Heap dump có thể chứa plaintext trong memory dù ứng dụng không log secret. Hạn chế ai có quyền tạo/tải dump và xử lý nó như dữ liệu có mức nhạy cảm cao.

## 13. Secret trong environment variable, command line và process diagnostics

Environment variable tiện cho cấu hình runtime nhưng có thể bị lộ qua process inspection, crash report, diagnostic endpoint hoặc child process tùy OS/container setup. Command-line argument thường dễ xuất hiện trong process listing và shell history.

Ưu tiên:

- Workload identity và secret manager integration.
- File descriptor hoặc mounted secret volume với quyền truy cập hạn chế khi phù hợp.
- In-memory provider/API trả credential trong boundary hẹp.
- Short-lived token thay credential dài hạn.

Nếu buộc dùng environment variable, hạn chế quyền process/container, không in environment, không truyền sang subprocess không cần và không đưa giá trị vào shell command hoặc build log.

### 13.1. Không đặt secret trong command-line argument

Tránh lệnh dạng `tool --password <secret>`. Shell history, process listing và CI output có thể lưu giá trị. Dùng stdin, protected file descriptor, credential helper hoặc secret store integration theo khả năng công cụ.

### 13.2. Không commit file `.env` có secret

File local tiện cho development nhưng dễ bị commit hoặc upload vào artifact. Dùng file mẫu chỉ chứa placeholder, ignore file chứa secret, và scan repository/commit history theo policy.

## 14. Template, interpolation và cấu hình được ghép từ nhiều nguồn

Declarative config thường được render từ template, environment, overlay và secret reference. Template interpolation có thể làm secret bị thay thế thành plaintext trong output; secret cũng có thể bị lộ khi renderer in toàn bộ context hoặc lưu manifest đã nội suy.

Ví dụ không an toàn:

```text
rendered = template("database.password=${DB_PASSWORD}")
logger.debug(rendered)
```

Một cách an toàn hơn là giữ secret node/reference riêng và chỉ bind vào client ở runtime; renderer debug thay giá trị bằng `<redacted>`.

### 14.1. Merge và override phải giữ classification

Khi một config overlay thay field từ public thành secret, metadata `sensitive` phải theo giá trị cuối. Không để merge bỏ mất classification hoặc đổi `SecretRef` thành plaintext string.

### 14.2. Template function có thể vô tình stringify secret

Không cung cấp `toString(secret)` hoặc interpolation tự động cho secret type. Secret object nên có API sử dụng rõ ràng trong boundary được cấp quyền, còn renderer thông thường chỉ trả marker redacted.

### 14.3. Render output không nhất thiết là artifact an toàn

Một file manifest sau render có thể chứa plaintext dù source template chỉ có reference. Kiểm tra pipeline build/deploy để tránh lưu rendered manifest có secret vào workspace, artifact hoặc log. Nếu cần truyền secret, dùng channel riêng được bảo vệ.

## 15. Encryption at rest và in transit

Encryption bảo vệ secret khi lưu hoặc truyền, nhưng không thay thế access control và redaction. Ứng dụng thường phải giải mã secret để sử dụng, nên plaintext có thể tồn tại trong memory.

Một thiết kế thường gồm:

- TLS cho kết nối tới secret manager và dependency.
- Encryption at rest cho secret store, snapshot và backup.
- KMS/HSM hoặc key management service để bảo vệ encryption key.
- Tách quyền sử dụng key khỏi quyền quản trị dữ liệu.
- Rotation của encryption key và data encryption key theo policy.
- Audit decrypt/access operation.

### 15.1. Envelope encryption

Data encryption key mã hóa dữ liệu; key-encryption key trong KMS bảo vệ data key. Cách này giúp rotate key bảo vệ mà không phải thiết kế lại toàn bộ data format. Cần quản lý version và quyền decrypt chính xác.

### 15.2. Plaintext trong memory

Java String không thể được ghi đè nội dung một cách đáng tin cậy vì immutable và có thể được copy/retain. Với secret cần kiểm soát vòng đời chặt, cân nhắc API nhận `char[]`/byte buffer có thể clear sau khi dùng, nhưng vẫn phải hiểu library/driver có thể tạo bản sao nội bộ.

### 15.3. Không tự chế thuật toán mã hóa

Dùng thư viện và dịch vụ quản lý khóa đã được kiểm chứng. Không tự thiết kế cipher, mode hoặc key derivation. Chọn thuật toán, key size và protocol theo tiêu chuẩn hiện hành của nền tảng.

## 16. Rotation, expiration và revocation

Secret cần có vòng đời. Rotation thay credential bằng version mới; expiration giới hạn thời gian sử dụng; revocation vô hiệu hóa credential bị lộ hoặc không còn cần.

Một quy trình rotation không gián đoạn có thể:

1. Tạo version credential mới.
2. Cấp quyền cho workload dùng version mới.
3. Refresh client/connection pool theo policy.
4. Xác minh kết nối mới hoạt động.
5. Ngừng dùng version cũ.
6. Revoke version cũ sau grace period.
7. Ghi nhận audit và xác minh không còn consumer phụ thuộc version cũ.

### 16.1. Cache secret phải biết version/TTL

Cache giúp giảm số lần gọi secret manager, nhưng cache quá lâu có thể tiếp tục dùng credential đã rotate hoặc revoke. Cache cần TTL, invalidation hoặc refresh event. Khi auth failure, không nên retry vô hạn với cùng credential cũ.

### 16.2. Short-lived credential

Credential ngắn hạn giảm tác động khi bị lộ. Workload identity có thể đổi lấy token có scope và TTL giới hạn. Cần xử lý refresh, clock skew và request đang dùng token cũ.

### 16.3. Rotation không được ghi secret vào log

Log version, provider, result và duration; không log old/new value. Khi rotation thất bại, diagnostic cần chỉ ra phase và reference, không in response body của secret manager.

## 17. Redaction phải nhất quán qua mọi representation

Một secret có thể xuất hiện trong nhiều dạng:

- Plaintext.
- URL-encoded hoặc Base64.
- JSON-escaped.
- Header/value pair.
- PEM block hoặc multiline key.
- Hash hoặc prefix của token.
- Connection URI.

Regex có thể bỏ sót encoding hoặc tên field mới. Tốt hơn là giữ sensitivity metadata từ nguồn và truyền qua AST, plan, serializer, logger và trace exporter.

### 17.1. Redaction theo type/classification

Ví dụ kiểu dữ liệu:

```text
Secret<String>
Sensitive<Email>
Public<String>
```

Serializer có thể định nghĩa rule cho `Secret<T>` là không bao giờ hiển thị value; `Sensitive<T>` được mask/pseudonymize theo policy; `Public<T>` được hiển thị nếu caller có quyền.

### 17.2. Fail closed khi metadata bị thiếu

Nếu serializer không biết một field có nhạy cảm hay không, với artifact có khả năng phát ra ngoài nên mặc định ẩn hoặc từ chối serialize. Không nên mặc định mọi field chưa được đánh dấu đều public trong một hệ thống xử lý secret.

### 17.3. Tránh partial masking có thể khôi phục secret

Hiển thị vài ký tự cuối đôi khi hữu ích để nhận diện key, nhưng có thể tạo rủi ro nếu secret có entropy thấp hoặc giá trị được dùng làm định danh. Chỉ hiển thị fingerprint/alias đã được thiết kế riêng, không tự cắt chuỗi secret tùy tiện.

## 18. Error và log pipeline: sanitize ở nhiều lớp

Redaction chỉ ở application logger là chưa đủ nếu dependency log request trước đó hoặc collector lưu raw payload. Defense in depth có thể gồm:

1. Không đưa secret vào message/exception ngay từ đầu.
2. Dùng typed secret và safe formatter.
3. Sanitize exception chain và structured event.
4. Redact ở logging/tracing exporter.
5. Cấu hình reverse proxy, driver và client library không log header/bind value.
6. Giới hạn quyền và retention của log store.
7. Scan log/artifact bằng test sentinel.

Các lớp này bổ sung nhau. Nếu một lớp bị cấu hình sai, lớp khác vẫn có thể giảm khả năng lộ.

## 19. Audit access mà không ghi lại secret

Audit cần trả lời ai đã truy cập secret nào, vào lúc nào, từ workload nào và kết quả ra sao. Audit event nên ghi:

- Principal/workload identity.
- Secret reference hoặc resource ID đã được phép ghi.
- Version được truy cập.
- Operation: read, rotate, revoke, deny.
- Timestamp, request ID và source context.
- Outcome/error code.

Không ghi plaintext secret, response body hoặc key material vào audit event. Audit log cần chống sửa/xóa theo yêu cầu của môi trường và có retention phù hợp.

## 20. Kiểm thử để phát hiện secret leakage

Một bộ test nên tạo sentinel secret giả, ví dụ `TEST_SECRET_SENTINEL_7f31`, rồi đưa nó qua các path cần kiểm tra. Sentinel không phải credential thật; nó giúp tìm mọi nơi giá trị có thể xuất hiện.

Các kiểm thử quan trọng:

| Khu vực | Kiểm tra |
|---|---|
| Config renderer | Dump config không chứa sentinel |
| AST/plan printer | Secret node chỉ hiển thị reference hoặc `<redacted>` |
| Plan cache/serialization | Không lưu plaintext secret |
| SQL logging | Bind parameter nhạy cảm không xuất hiện |
| Exception | Message, cause và suppressed exception đã sanitize |
| Application log | Không có sentinel ở mọi log level |
| Trace/span/baggage | Không có secret attribute hoặc header |
| Metrics | Label không chứa secret hoặc payload |
| Debug snapshot | Snapshot chỉ có safe projection |
| CI/build/deploy | Secret không xuất hiện trong output/artifact |
| Crash/debug dump | Quyền và retention được kiểm soát |
| Rotation | Old/new value không bị ghi log |

### 20.1. Kiểm tra toàn bộ exception graph

Tạo exception giả có sentinel trong message của cause và suppressed exception. Chạy qua formatter/logger/HTTP error mapper rồi scan output. Test chỉ kiểm tra outer exception message sẽ bỏ sót dữ liệu ở cause chain.

### 20.2. Test negative path và malformed reference

Secret reference sai, thiếu quyền hoặc provider timeout không được làm lộ raw provider response. Error cần có code ổn định và request ID để điều tra.

### 20.3. Test log khi debug bật

Chạy test với DEBUG/TRACE bật vì nhiều leak chỉ xuất hiện ở log chi tiết. Kiểm tra cả logging supplier, `toString()`, config dump và SQL driver logging.

### 20.4. Secret scanning trong CI

Dùng secret scanner để kiểm tra source, commit, artifact và cấu hình. Scanner hỗ trợ phát hiện credential phổ biến nhưng không chứng minh không có secret; cần kết hợp schema policy, test sentinel và review.

## 21. Khi phát hiện secret đã bị lộ

Không chỉ xóa dòng log hoặc commit mới. Nếu secret đã đi vào log, artifact, cache hoặc repository history, cần coi credential có khả năng đã bị truy cập.

Một quy trình ứng phó:

1. Xác định loại secret, owner, scope và hệ thống đã nhận dữ liệu.
2. Revoke hoặc rotate credential theo mức độ rủi ro.
3. Kiểm tra access audit để xác định việc sử dụng bất thường.
4. Hạn chế truy cập log/artifact bị ảnh hưởng.
5. Xóa hoặc rút ngắn retention theo policy và khả năng pháp lý/audit.
6. Làm sạch cache, snapshot, build artifact và backup theo quy trình.
7. Tìm các bản sao trong repository history, CI output, trace và ticket.
8. Cập nhật redaction/test để ngăn tái diễn.
9. Ghi nhận incident và thông báo theo quy trình tổ chức.

Xóa plaintext khỏi một file không làm credential cũ an toàn trở lại. Rotation/revocation mới vô hiệu hóa khả năng sử dụng credential đã lộ.

## 22. Những anti-pattern thường gặp

- Ghi plaintext secret vào YAML/JSON hoặc DSL literal.
- Resolve secret trong parser, compiler hoặc plan builder.
- Serialize secret value vào AST, plan cache hoặc checkpoint.
- Dùng base64 như thể đó là encryption.
- Đặt credential trong URL hoặc command-line argument.
- Log toàn bộ environment, request headers hoặc bind parameters.
- Trả nguyên văn exception từ driver/secret manager cho client.
- Chỉ redaction field tên `password` mà bỏ sót alias/connection string.
- Serialize object rồi mới regex thay secret.
- Dùng một secret quản trị cho nhiều workload.
- Cache credential không TTL hoặc không có rotation invalidation.
- Đưa token/customer ID vào metric label hoặc trace baggage.
- Bật DEBUG rồi giả định log nội bộ không cần bảo vệ.
- Chia sẻ heap dump/snapshot chưa kiểm tra với vendor hoặc ticket.
- Chỉ scan source code mà không scan artifact/log.

## 23. Checklist ngăn lộ bí mật

1. Secret được phân loại rõ và có schema metadata `sensitive`/`secretRef` chưa?
2. Đặc tả chỉ giữ reference, không chứa plaintext literal chưa?
3. Secret có được resolve muộn tại runtime trong boundary hẹp không?
4. Workload identity có quyền tối thiểu theo secret path/key không?
5. Tenant, environment và version có được kiểm tra khi resolve/cache không?
6. AST, logical/physical plan và plan cache có loại plaintext không?
7. SQL dùng parameter binding và tắt bind-value logging nhạy cảm chưa?
8. Config dump và serializer dùng allowlist/safe projection chưa?
9. Redaction có đệ quy qua nested object, array, exception cause và suppressed exception không?
10. Error trả client có error code/request ID thay vì raw dependency message không?
11. Log, trace, baggage, metric và audit event có tránh secret value không?
12. Environment, process arguments, heap dump và crash artifact có được kiểm soát không?
13. Template/interpolation/overlay có giữ classification sau render/merge không?
14. Secret store có encryption, audit, TTL, rotation và revocation không?
15. Cache có version/TTL/invalidation và tách theo identity/tenant không?
16. Snapshot/debug artifact có redaction, access control, encryption và retention không?
17. CI có secret scanning và sentinel tests cho mọi output path không?
18. Có quy trình incident response để rotate/revoke và tìm các bản sao không?

Ngăn lộ bí mật trong hệ thống khai báo đòi hỏi kiểm soát toàn bộ vòng đời dữ liệu, từ cấu hình và DSL source tới AST, plan, execution context, exception, log, trace và artifact. Đặc tả nên giữ secret reference; runtime resolver kiểm tra workload identity và lấy credential trong boundary tối thiểu; renderer và telemetry chỉ xuất safe projection. Redaction cần theo type/classification và fail closed khi metadata thiếu. Kết hợp least privilege, short-lived credential, rotation, audit, sentinel testing và quy trình ứng phó sẽ giảm nguy cơ secret bị sao chép vào những nơi khó thu hồi.
