# Không log credential

## Mục tiêu học tập

Sau khi hoàn thành bài này, người học có thể:

- Giải thích vì sao **credential (thông tin xác thực hoặc bí mật cấp quyền)** không được đưa vào application logs, security audit, HTTP access logs, traces, metrics, error reports, CI/CD output và các hệ thống telemetry khác.
- Nhận diện credential ở nhiều hình thức: password, PIN, OTP, API key, access/refresh token, bearer token, session cookie, OAuth authorization code, client secret, private key, database credential, connection string, signed URL, recovery code, webhook secret và cả secret nằm trong header, URL, body, exception hoặc metadata.
- Phân biệt **identity reference** cần cho điều tra với **giá trị credential** có thể dùng để chiếm quyền; biết rằng masking một phần hoặc hash thường **chưa đủ** nếu secret vẫn có thể được nhận diện, đoán, tương quan hoặc tái sử dụng.
- Xây dựng **telemetry data contract** chỉ thu thập các trường quan sát cần thiết, ưu tiên **allowlist ngay từ nguồn**, hạn chế raw payload, áp phân loại và retention cho logs/traces/metrics và các bản sao downstream.
- Thiết kế **các lớp bảo vệ** ở frontend, API gateway, Spring Boot, HTTP client/server middleware, database/ORM, job workers, tracing instrumentation, collector/exporter, SIEM, APM và CI/CD.
- Hiểu giới hạn của **regex redaction**, log-level settings, field masking, secret scanning, sampling, encryption và data loss prevention; sử dụng chúng như **defense in depth**, không thay việc không thu secret.
- Biết viết ví dụ Java/Spring Boot, structured logs, error handling và audit theo hướng **không ghi credential**, không log body/headers hoặc toàn bộ object.
- Kiểm thử bằng **synthetic sentinel secrets** an toàn, unit/integration/end-to-end tests cho JSON/header/query/cookie/exception/trace và xác minh cả telemetry downstream.
- Thiết kế **quy trình ứng phó** khi phát hiện credential đã bị log: containment, rotate/revoke, phân loại phạm vi, xóa hoặc hạn quyền bản sao, đánh giá downstream impact và lưu evidence tối thiểu.
- Áp dụng ma trận nguy cơ, checklist, case study và bài thực hành để bảo vệ credential trong toàn bộ vòng đời dữ liệu.

## 1. “Không log credential” nghĩa là gì?

**Không log credential** là nguyên tắc thiết kế, triển khai và vận hành theo đó **giá trị dùng để xác thực, chứng minh quyền hoặc lấy quyền truy cập** không được sao chép vào những nơi chỉ nhằm quan sát hoạt động như logs, traces, metrics, error reports, debug dumps, incident tickets và telemetry pipelines.

Credential khác với metadata về một lần xác thực. Ví dụ:

- `auth_result=DENIED`: thông tin kết quả xác thực, thường có thể log nếu được phép và không lộ dữ liệu nhạy cảm ngoài mục đích.
- `actor_ref=USER-TEST-01`: tham chiếu đến identity, vẫn cần phân loại, IAM và retention.
- `credential_type=API_KEY` hoặc `auth_method=OAUTH2`: loại phương thức, có thể hữu ích cho điều tra.
- `Authorization: Bearer <giá trị token thật>`: **credential**, không được log.
- `password=<giá trị người dùng nhập>`: **credential**, không được log.
- `X-Api-Key=<giá trị>`: **credential**, không được log.

Đây là yêu cầu của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**: giảm thu thập và bản sao dữ liệu, phân loại thông tin nhạy cảm, hạn quyền truy cập và thiết kế retention/xóa dữ liệu trong cả vòng đời. **Ghi log một secret là tạo ra một bản sao secret** ở một hệ thống có nhóm người đọc và vòng đời khác hẳn nơi xác thực.

> **Quy tắc cốt lõi:** Nếu một giá trị cho phép đăng nhập, ký, giải mã, gọi API hoặc chiếm phiên truy cập, **không xuất giá trị đó trong telemetry**. Hãy log **sự kiện và kết quả**, không log **bằng chứng bí mật dùng để được phép hành động**.

### 1.1. “Không log” không chỉ nghĩa là ẩn trên giao diện

Một sản phẩm observability có thể che token khi hiển thị dashboard nhưng **raw payload đã được ingest, lưu, replicate hoặc chuyển sang bên xử lý khác**. Khi đó việc masking ở UI không loại bỏ bản sao.

Cần phân biệt:

1. **Not captured:** secret không được ghi vào event từ đầu.
2. **Sanitized before send:** secret được loại tại source SDK/middleware trước telemetry transport.
3. **Redacted at collector:** secret có thể đã đi qua mạng/queue/buffer trước collector.
4. **Masked only at view:** raw secret vẫn tồn tại trong backend telemetry.
5. **Deleted after discovery:** xử lý dữ liệu đã phát tán, nhưng không thể chắc mọi bản đã biến mất nếu thiếu inventory/evidence.

Mức tốt nhất thường là **không tạo credential-bearing telemetry ở nguồn**. Các lớp redaction sau đó chỉ là hàng rào thứ hai.

### 1.2. Vì sao credential đặc biệt nguy hiểm?

Một record sai trong log có thể ảnh hưởng privacy; một **credential còn hiệu lực** có thể cho người khác:

- Đăng nhập hoặc giả mạo người dùng.
- Gọi API với quyền của service.
- Lấy/đổi/sửa dữ liệu, phát sinh bản copy mới.
- Truy cập database, backup, secret manager hoặc cloud control plane.
- Duy trì quyền sau một incident nếu token có tuổi thọ dài.
- Leo thang quyền qua service identity hoặc secret có privilege rộng.

Ngay cả credential đã hết hạn vẫn có thể làm lộ **hệ thống, identity, key format, session metadata hoặc correlation**. Không xem một token là an toàn để log chỉ vì “sẽ sớm expire”.

### 1.3. Log là một hệ thống dữ liệu độc lập

Một log entry có thể đi qua:

```text
Application logger
  → stdout/stderr, local files hoặc journald
  → sidecar/agent
  → collector/buffer/queue
  → processing pipeline
  → log store / SIEM / APM
  → dashboard, alert, ticket, email
  → archive, backup, vendor support
```

Mỗi bước có **identity, encryption, retention, access và copy controls** riêng. Vì vậy **credential leak vào log** không thể được coi là một lỗi hiển thị đơn giản.

## 2. Phân loại credential và các bí mật dễ xuất hiện trong log

| Nhóm | Ví dụ | Vị trí thường vô tình xuất hiện | Mức xử lý mong muốn |
|---|---|---|---|
| **Password/passphrase** | Login/password reset, DB password | HTTP body, validation error, connection URL | Không capture giá trị |
| **PIN/OTP/recovery code** | Mã xác thực một lần, code khôi phục | Form, SMS provider logs, exception | Không log; bảo vệ kênh nhập/điều phối |
| **API key** | Header `X-Api-Key`, vendor SDK config | Request dumps, client debug, CI | Không log; chỉ dùng credential reference |
| **OAuth access token** | Bearer token | `Authorization` header, client interceptors | Không log toàn bộ hoặc một phần token |
| **OAuth refresh token** | Refresh request/response | Body, OAuth client logs, caches | Không log; vòng đời chặt hơn vì thường sống lâu |
| **Authorization code** | OAuth callback `code` | Query string, reverse proxy access logs | Không ghi query nhạy cảm |
| **Client secret** | OAuth client credentials | Token exchange, config exceptions | Không log/đưa vào config dump |
| **Session ID/cookie** | `Cookie`/`Set-Cookie` | Gateway, tracing HTTP headers, HAR | Không capture cookie values |
| **JWT/PASETO/token tương đương** | Signed/encrypted auth token | Header, URL, gRPC metadata | Không log raw token; claims cũng phải review |
| **Private key** | PEM, SSH key, TLS key, signing key | Exception, secret/config dumps | Không log bất kỳ key material |
| **Database credential** | Connection string có user/password | Startup logs, ORM/driver errors | Tách/ẩn secret, không log full URL |
| **Cloud access keys** | Access key/token, STS session secret | Environment dump, CLI output | Không log; short-lived identity nếu hỗ trợ |
| **Signed URL** | URL có signature, token, expiry | Access logs, APM, support ticket | Không log full query string |
| **Webhook secret/signature material** | Shared signing key, raw auth header | Debug validation failure | Không log secret; signature/header cần review |
| **Encryption key material** | DEK, KEK, wrapped key raw material | KMS debugging, object logs | Không log key bytes hoặc plaintext secret |
| **mTLS private material** | Client certificates/private keys | TLS debug/config export | Không log private key; cert metadata theo policy |
| **Device pairing/enrollment token** | Provisioning token | Mobile logs, installer output | Không log/đính kèm vào ticket |
| **Temporary elevated credential** | JIT/PAM access token | Incident runbook/terminal transcript | Không lưu raw; log case và grant reference |

**Lưu ý:** Tên header/field chỉ là gợi ý. Credential có thể nằm trong một trường tên `value`, `payload`, `data` hoặc object lồng sâu; redaction bằng blacklist tên field không đủ.

### 2.1. ID tham chiếu khác secret nhưng vẫn phải hạn quyền

Một `user_ref` hoặc `service_ref` thường không thể tự xác thực. Tuy nhiên nó có thể là **dữ liệu cá nhân hoặc định danh nội bộ** nếu nối được tới người hay hệ thống. Chỉ log khi cần điều tra, ưu tiên opaque refs, hạn quyền dashboard và retention.

### 2.2. JWT không nên log dù có claims hữu ích

JWT có thể chứa issuer, subject, scopes, expiry và các claims khác. Nếu cần audit, tạo metadata từ **kết quả xác thực đã được verifier xác nhận** như `actor_ref`, `auth_method`, `decision` và `token_type`. Không log raw JWT hoặc tự tin rằng “JWT chỉ Base64” nên vô hại.

Không tự log `jti` nếu nó có thể bị dùng để correlate sessions hoặc được hệ khác coi là secret. Đánh giá theo data contract.

### 2.3. Hash của credential không tự an toàn để log

Hash không khóa của một secret dễ đoán (PIN, OTP, token có entropy thấp, password) vẫn có nguy cơ **dictionary/offline guessing**. Một fingerprint ổn định cũng cho liên kết các hành động.

Nếu có yêu cầu đặc biệt phải liên kết các sự kiện liên quan tới credential, ưu tiên **opaque issuance/reference ID được tạo bên xác thực**. Trường hợp cần keyed digest/HMAC phải được security/privacy review với secret scope, retention và cách quản lý HMAC key; **không mặc định hash rồi log**.

### 2.4. “Chỉ log bốn ký tự cuối” không phải quy tắc chung

Một số hệ thống hiển thị secret suffix để phân biệt key, nhưng với secret ngắn hoặc namespace dễ đoán, suffix có thể làm tăng khả năng suy luận. Nên dùng **server-issued key identifier** độc lập với secret value; chỉ dùng masking/suffix nếu được thiết kế và duyệt cho loại credential cụ thể, không làm mặc định telemetry.

## 3. Threat model cho credential trong telemetry

### 3.1. Tài sản cần bảo vệ

- Password/OTP/token dùng cho end user.
- Service-to-service API keys/credentials.
- DB/backup/cloud credentials.
- KMS/private keys và key-grant tokens.
- OAuth refresh tokens hoặc session cookies.
- Signed URLs/temporary download grants.
- Auth-related metadata có thể liên kết đến người.

### 3.2. Các chủ thể và đường đọc

| Chủ thể/đường truy cập | Có thể tiếp cận | Rủi ro |
|---|---|---|
| Developer đọc log application | Stack trace, request dump | Lộ token thật dù không có quyền API/business |
| SRE/SIEM analyst | Tập trung logs nhiều services/tenants | Blast radius lớn hơn từng service |
| Log vendor/support | Backend telemetry, ticket/alert attachments | Ranh giới bên thứ ba |
| Compromised observability token | Search/export logs | Lấy lại credentials từ lịch sử |
| Build/CI runner | Job output, test artifacts | Secrets in pipeline logs/cache |
| Incident ticket recipients | Screenshot, pasted curl, log excerpt | Sao chép thêm ngoài log store |
| Backup admin | Log archive/snapshots | Data remains after source rotation |
| Employee with broad dashboard access | HTTP headers/traces | Quyền gián tiếp tới production |
| Attacker with leaked credential | API, database, cloud resources | Chiếm quyền, dữ liệu bị thay đổi/truy xuất |

Đây là các đường nguy cơ, **không suy rằng một người có quyền đọc logs đã lạm dụng quyền**. Phân biệt permission exposure, confirmed secret presence và confirmed misuse khi điều tra.

### 3.3. Trust boundaries

```mermaid
flowchart LR
    C[Client / Browser / Mobile] --> G[Gateway / WAF / Ingress]
    G --> A[Application API]
    A --> D[(Database / Auth Provider)]
    A --> H[HTTP Client / Vendor API]
    A --> L[App Logs / Trace SDK]
    G --> GL[Gateway Access Logs]
    H --> HL[Client Debug / Transport Logs]
    L --> P[Agent / Collector / Buffer]
    GL --> P
    HL --> P
    P --> S[(SIEM / APM / Log Store)]
    S --> X[Dashboard / Alert / Ticket]
    S --> B[(Archive / Backup / Vendor)]
```

Secrets có thể xuất hiện **ở nguồn hoặc bất kỳ exporter nào**. Đặt filter tại collector mà không sửa application logger/gateway để lộ raw request vẫn là rủi ro **trên đường vận chuyển và trong buffer**.

### 3.4. Mục tiêu bảo vệ cần kiểm thử

1. Không ghi raw credential tại client/server/gateway/HTTP client.
2. Không đưa credential vào traces, attributes, baggage, metrics labels.
3. Không làm lộ credential qua exception, query string, debug/verbose mode.
4. Credential không xuất hiện trong collector/raw buffer, ticket, SIEM, vendor và archive theo coverage đã xác minh.
5. Lỗi processing của redactor không khiến hệ thống fail-open sang raw dump.
6. Có phương án rotate/revoke và xóa/giảm quyền logs khi incident.
7. Có synthetic tests/negative cases để chứng minh deny secret capture.

### 3.5. Tấn công hoặc sai sót có thể dây chuyền

Một log có refresh token còn hiệu lực → log shipper gửi SIEM → dashboard có nhóm reader rộng → token bị copy → attacker gọi API với identity của user. Dù dữ liệu nguồn được phân loại đúng, **credential-bearing log tạo đường truy cập phụ vượt qua authorization boundary**.

Không khắc phục bằng “mã hóa log là đủ”: người có quyền đọc/decrypt log vẫn thấy giá trị.

## 4. Chính sách không thu secret: prevent before redact

### 4.1. Thứ tự ưu tiên

**(1) Không phát sinh log có secret → (2) log allowlisted structured metadata → (3) loại bỏ ở instrumentation source → (4) collector redaction như lớp bổ sung → (5) DLP/secret scanning và incident response.**

Nếu telemetry schema chỉ cần `method, route_template, response_status, duration, request_ref`, không cần capture body/headers rồi redaction hàng trăm loại credential.

### 4.2. Default-deny capture, allowlist fields

Một telemetry event phù hợp có thể là:

```json
{
  "event": "authentication_attempt",
  "event_version": 2,
  "request_ref": "REQ-TEST-084",
  "service": "identity-api",
  "route_template": "/api/login",
  "method": "POST",
  "outcome": "DENIED",
  "reason_code": "INVALID_CREDENTIAL",
  "auth_method": "PASSWORD",
  "duration_ms": 41,
  "policy_ref": "auth-logging-v3"
}
```

Event **không chứa password, raw username/email nếu không cần, body, headers, cookie, token hoặc full URL query**. Nếu cần actor/device reference, thêm trường theo purpose và classification, không tự ghi toàn bộ request.

### 4.3. Deny các loại trường nhạy cảm

Trường cấm thu theo default:

- `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`.
- `X-Api-Key` và các custom auth headers.
- `password`, `passphrase`, `pin`, `otp`, `recovery_code`, `secret`, `client_secret`.
- `access_token`, `refresh_token`, `id_token`, `authorization_code`, `session_id`.
- `private_key`, `key_material`, `credential`, `signed_url`.
- Full HTTP body hay raw GraphQL variables.
- Query strings có token, OAuth code hoặc signature.
- JDBC/connection strings chứa password.
- Environment/config dumps, CLI outputs và exception objects có secret.

Danh sách này không đầy đủ: credentials có thể nằm trong trường tùy ý. **Allowlist những gì cần log**, không phụ thuộc blacklist.

### 4.4. Dữ liệu có thể log nhưng cần review

| Trường | Lợi ích | Điều kiện/giới hạn |
|---|---|---|
| `event_type` | Phân biệt hành động | Controlled enum |
| `request_ref` | Correlation | Opaque random, không secret |
| `route_template` | Quan sát endpoint | Không full path chứa user info |
| `status_code` | Lỗi HTTP | Không raw response |
| `duration_ms` | Hiệu năng | Không thêm PII labels |
| `auth_method` | Phân tích xác thực | Không raw credential |
| `reason_code` | Điều tra lỗi | Bounded code, không user input |
| `principal_ref` | Audit có mục đích | IAM, classification, retention |
| `session_event_ref` | Correlation được phép | Không raw session token |
| `policy_version` | Trace decision | Bounded metadata |
| `recipient_class` | Egress review | Không signed URL |
| `error_class` | Loại lỗi | Bounded enum, không exception message raw |
| `dependency_ref` | Hệ phụ thuộc | Không connection string |
| `secret_ref` | Key/secret manager reference nếu cần | Không tên chứa thông tin nhạy cảm, quyền hạn |
| `trace_id/span_id` | Correlation | Không gắn bí mật vào ID |

### 4.5. Không log full URL mặc định

Query string có thể chứa:

```text
/oauth/callback?code=<SYNTHETIC_CODE>&state=<SYNTHETIC_STATE>
/download?signature=<SYNTHETIC_SIGNATURE>&expires=...
/reset-password?token=<SYNTHETIC_TOKEN>
```

Nếu access logs ghi full request target hoặc tracing gắn `url.full`, credential có thể rò. Ưu tiên `route_template` và bỏ query. Một số path cũng chứa token: cần **route templating và kiểm tra path patterns**, không chỉ cắt phần sau dấu `?`.

### 4.6. Không log raw request/response để “debug trong chốc lát”

Chế độ debug có thể được bật tự động khi lỗi và gửi thêm dữ liệu vào APM. Một flag `logFullRequestOnError=true` là anti-pattern nếu credential-bearing requests tồn tại. Đổi sang **diagnostic metadata mode**: status, endpoint template, safe error code, latency, upstream service và synthetic reproduction.

## 5. Logging contract áp dụng cho mọi môi trường

### 5.1. Production và staging đều có thể chứa secret

Staging/test có thể kết nối vendor hoặc dùng access token thật, test user credentials, CI secrets, snapshot production-derived data. Không hạ chính sách bảo vệ chỉ vì môi trường tên là `dev` hay `staging`.

### 5.2. Event schema nên có version

```yaml
telemetry_contract_ref: auth-event-v3
purpose_ref: security_observability
classification_ref: CONFIDENTIAL_METADATA
owner_ref: identity_security
allowed_fields:
  - event_type
  - event_version
  - service_ref
  - request_ref
  - route_template
  - method
  - response_status
  - auth_method
  - outcome_code
  - policy_version
  - duration_ms
disallowed_content_classes:
  - RAW_CREDENTIAL
  - HTTP_BODY_RAW
  - AUTH_HEADER_VALUE
  - COOKIE_VALUE
  - FULL_QUERY_STRING
  - PRIVATE_KEY_MATERIAL
  - CONNECTION_STRING_SECRET
unknown_fields: REJECT_FOR_TELEMETRY
collector_controls:
  secondary_redaction: true
  on_redactor_failure: DROP_UNSAFE_EVENT
downstream:
  allowed_sinks:
    - internal_security_telemetry
  retention_policy_ref: approved_auth_telemetry_schedule
  raw_payload_storage: false
policy_version: 3
```

Đây là **contract giả lập**, không phải cú pháp cấu hình tự thi hành của một log framework hay vendor. `on_redactor_failure` cần hiện thực theo kiến trúc, bảo đảm không tạo đường fallback raw log.

### 5.3. Mức độ data classification của event

- `event_type`, status và duration có thể là metadata thông thường.
- `principal_ref`, IP/device reference có thể liên kết người và cần phân loại phù hợp.
- `auth failure counts` theo nhóm có thể bộc lộ hành vi riêng tư nếu filter quá nhỏ.
- Credential value phải nằm ngoài event contract bất kể classification.
- Trace/span identifiers vẫn có correlation risk và retention policy.

Không coi “metadata” đồng nghĩa với anonymous.

### 5.4. Log-level không phải kiểm soát truy cập

Đặt `INFO` thay cho `DEBUG` có thể giảm log, nhưng thư viện có thể log raw khi `WARN/ERROR`; exception handler có thể in body dù debug tắt; APM auto instrumentation nằm ngoài logger. Cần **review content path và test**, không chỉ cấu hình level.

### 5.5. Khi lỗi collection

Nếu telemetry collector lỗi, application có thể buffer trong local file hoặc retry queue. Không cho phép fallback sang “dump nguyên request/headers để debug”. Thiết kế:

- Drop/suppress event không an toàn.
- Giữ counters hoặc error codes đã giới hạn.
- Alert health của telemetry pipeline.
- Bảo vệ buffer và TTL.
- Không tự ghi secret vào stderr hoặc panic dump.
- Với bắt buộc audit, xác định failure policy theo risk, không dùng credential value làm evidence.

## 6. Phát hiện điểm tạo log trong một request

### 6.1. Xem dữ liệu đi qua những lớp nào

```mermaid
flowchart TD
    A[Login / token request] --> B[Browser / Mobile SDK]
    B --> C[CDN / WAF / Ingress]
    C --> D[API Gateway]
    D --> E[Spring Boot Filter / Interceptor]
    E --> F[Controller / Validation]
    F --> G[Authentication Provider]
    G --> H[HTTP Client / Database]
    E --> I[Application Logger]
    F --> I
    G --> I
    H --> I
    C --> J[Access Logs / Security Events]
    D --> J
    E --> K[Trace / APM SDK]
    H --> K
    I --> L[Collector / SIEM]
    J --> L
    K --> L
    L --> M[Alert / Ticket / Archive]
```

Mọi lớp có thể phát sinh telemetry mà developer controller không nhìn thấy. Kiểm tra **cấu hình thực tế và payload được export** từ mỗi lớp.

### 6.2. Source-to-sink inventory

| Source hoặc middleware | Secret có thể xuất hiện ở đâu? | Biện pháp |
|---|---|---|
| Frontend console logger | Input form và network error | Không log password/token, tắt body capture |
| Browser network instrumentation | Headers, query, storage/session | Header denylist + allowlist URL attributes |
| API gateway/WAF | Full URL, headers, samples | Bỏ query/body/auth headers theo policy |
| Spring Security | Auth exception, principal details | Safe outcome/reason code, không full token |
| Servlet filter | Wrapper dump body/headers | Không dùng raw body logging cho auth routes |
| Controller/service | `toString()` DTO/entity | Log minimal structured fields |
| Validation layer | Rejected value trong error message | Bounded field/error code |
| HTTP client | Request/response logging | Không capture auth headers/body |
| OAuth client | Token response debug | Không log access/refresh tokens |
| JDBC/ORM | SQL bind values/connection strings | Disable sensitive bind logging |
| gRPC interceptor | Metadata, messages | Explicit safe metadata schema |
| GraphQL logger | Query + variables | Không log variables raw, bounded operation metadata |
| Queue/event consumer | Raw message/callback exception | Event schema tối thiểu, reject payload dumps |
| Tracing/APM | `http.request.header.*`, `url.full`, baggage | Filter at source and export |
| Metrics exporter | Customer/user/token labels | Low-cardinality allowlist |
| CI/CD runner | stdout, env, command | Secrets manager/workload identity, no env dumps |
| Crash/core dump | Memory chứa secret | Dump access/policy/retention, disable when unnecessary |
| Log collector | Transformation buffers/failed events | Reject unsafe fields, restricted buffer |
| Alert/ticket | Copied raw log excerpt | Safe templates, no raw event attachment |

### 6.3. Kiểm tra auto-capture và sampling

Một số APM agent có thể tự động thu HTTP headers, query strings, SQL statements hoặc error context. Sampling giảm số lượng events nhưng **không bảo đảm secret bị loại**: một mẫu duy nhất vẫn có thể lộ credential. Phải giới hạn nội dung **trước sampling/export**.

### 6.4. Đăng ký đường dẫn nhạy cảm

Login, token issue/refresh, password reset, API key creation/rotation, secrets retrieval, signed download và webhook auth endpoints có thể có input đặc biệt. Tuy nhiên chỉ đặt rule “không log body ở `/login`” là thiếu: credential có thể đi qua endpoint khác, middleware khác và URL query.

**Global default deny credential capture**, sau đó bổ sung endpoint-specific safeguards.

## 7. Trường hợp HTTP thường làm rò credential

### 7.1. Authorization headers

Không bao giờ log header `Authorization` hoặc `Proxy-Authorization` values. Khi gateway/spring interceptor cần biết cơ chế, có thể ghi `auth_scheme=BEARER` do trusted parser xác định, không giữ raw token.

Không in all headers để debug CORS hoặc retry; nhiều headers chứa cookies, custom API keys, signed claims.

### 7.2. Cookies và session IDs

`Cookie` và `Set-Cookie` có thể chứa session cookies hoặc các thông tin theo dõi nhạy cảm. Có thể log **cookie_present=true** nếu thật cần, nhưng không log cookie values. Khi thay session sau login, chỉ ghi `SESSION_REISSUED` với safe session event reference nếu có.

### 7.3. Query và path

- OAuth callback code.
- Password reset token.
- Signed file access query.
- CSRF/state tokens trong URL hoặc redirect.
- Legacy API key query param.

Access log template phải tránh `request_uri` với full query. Nếu path chứa secret, dùng route template/normalized path.

### 7.4. Raw bodies

Password/PIN trong JSON/form/urlencoded/multipart, OAuth refresh token body, webhook secret và private key upload có thể bị ghi khi:

- Controller log DTO.
- Filter đọc body để debug.
- API gateway bật request sampling.
- Exception handler in rejected value.
- Test framework attach raw HTTP transcript.

Không viết “redact `password` field rồi log mọi thứ” như thiết kế chính; nested/encoded payload hoặc field tên khác có thể lọt.

### 7.5. Response bodies cũng nguy hiểm

Auth/token endpoint có thể **trả access/refresh tokens**, API key creation có thể hiển thị secret một lần. Một middleware “log response on non-2xx” có thể ghi token nếu response thành công có lỗi partial hoặc exception. Mặc định **không capture raw response body**, kể cả status 2xx/4xx/5xx.

### 7.6. Cách phản hồi lỗi

Một response tốt thường chứa generic error code/correlation reference:

```json
{
  "error": "AUTHENTICATION_FAILED",
  "request_ref": "REQ-TEST-084"
}
```

Không echo password/token/recovery code trong response debug; và không dùng user-provided error description trực tiếp làm log field.

## 8. Structured logging an toàn hơn full-object logging

### 8.1. Anti-pattern phổ biến

```java
// KHÔNG DÙNG: toString() có thể chứa password hoặc token.
log.info("Login request {}", loginRequest);

// KHÔNG DÙNG: headers có thể chứa bearer/session credentials.
log.debug("Headers {}", request.getHeaderNames());

// KHÔNG DÙNG: exception context có thể giữ request body.
log.error("Auth failed: {}", rawRequestBody);
```

Những đoạn này là **anti-pattern để nhận diện**, không được triển khai vào production.

### 8.2. Structured event theo contract

```java
// Minh họa với SLF4J; requestRef phải là opaque trusted ID.
log.info(
    "event={} route={} outcome={} reason={} requestRef={}",
    "authentication_attempt",
    "/api/login",
    "DENIED",
    "INVALID_CREDENTIAL",
    safeRequestRef
);
```

Đặc điểm:

- Không đưa raw `LoginRequest`.
- Bounded event/reason enums.
- Route template, không full URL.
- `requestRef` do ứng dụng/observability tạo có kiểm soát.
- Không log throwable nếu exception message/cause có thể chứa credential.

### 8.3. Vì sao không đưa user input vào log message?

Log injection có thể khiến nội dung do caller gửi tạo dòng mới, giả mạo fields hoặc gây parsing sai. Khi có trường user-provided được phê duyệt để log, cần length caps và encoding phù hợp. Nhưng credential **không được log dù đã escape**.

### 8.4. Correlation mà không lộ token

Không dùng raw JWT/session ID/API key làm `correlation_id`. Sinh hoặc nhận request trace context có kiểm soát, validate format và tránh user-provided arbitrary high-cardinality IDs. Nếu cần liên kết auth events, dùng **server-issued opaque session event reference** không có tác dụng xác thực.

### 8.5. Không log object tree

Một `UserEntity` hoặc `SecurityContext` có thể chứa credential fields, hashed password, authorities, auth details, source IP và dữ liệu nhạy cảm khác. Không gọi `toString()` trên toàn object để “nhanh”. Dùng explicit safe field extraction ở lớp chuyên trách.

## 9. Spring Boot: ví dụ thiết kế an toàn

### 9.1. DTO credential không được serialize vào logger

```java
import jakarta.validation.constraints.NotBlank;

public record LoginRequest(
    @NotBlank String username,
    @NotBlank String password
) {}
```

**DTO này là input business**, không phải telemetry payload. Không dùng Lombok-generated `toString()` của login DTO để log. Không đưa password vào `MDC`, exception context hoặc custom tracing attributes.

### 9.2. Controller chỉ ghi safe outcome

```java
@RestController
@RequestMapping("/api/auth")
final class AuthenticationController {
    private final AuthenticationService authenticationService;

    AuthenticationController(AuthenticationService authenticationService) {
        this.authenticationService = authenticationService;
    }

    @PostMapping("/login")
    ResponseEntity<LoginResponse> login(
            @Valid @RequestBody LoginRequest request) {
        // AuthenticationService is a domain abstraction in this example.
        AuthenticationOutcome outcome =
            authenticationService.authenticate(
                request.username(), request.password());

        // Deliberately do not log request.username()/password(),
        // response tokens, full authentication result or exception body.
        auditAuthenticationEvent(
            "PASSWORD", outcome.safeReasonCode(), outcome.isSuccessful());

        return outcome.toSafeHttpResponse();
    }

    private void auditAuthenticationEvent(
            String method, String reason, boolean success) {
        // Real implementation must enforce typed/allowlisted fields,
        // correlation ID, security ownership and retention.
    }
}
```

Đây là **pseudocode gần Spring Boot**, không phải ví dụ có đầy đủ classes/beans hoặc production-ready authentication. Thực tế cần rate limits, lockout/abuse controls, session/token issuance, CSRF/cookie handling phù hợp, exception mapping và audit outcome semantics. Tuy nhiên các phần đó **không đòi log password/token**.

### 9.3. Safe event object theo kiểu dữ liệu

```java
public enum AuthDecision {
    ALLOW,
    DENY,
    CHALLENGE
}

public enum AuthFailureReason {
    INVALID_CREDENTIAL,
    EXPIRED_SESSION,
    RATE_LIMITED,
    ACCOUNT_POLICY_DENIED,
    UNKNOWN
}

public record AuthenticationAuditEvent(
    String requestRef,
    String routeTemplate,
    String authMethod,
    AuthDecision decision,
    AuthFailureReason reason,
    String policyVersion
) {}
```

Các enum giúp **hạn giá trị ghi log**. Không đặt `String rawMessage` hoặc `Object requestPayload` vào audit event vì dễ bị sử dụng lại sai.

### 9.4. Logger chỉ nhận safe event

```java
public interface AuthenticationAuditSink {
    void record(AuthenticationAuditEvent event);
}

public final class SafeAuthenticationAuditor {
    private static final Logger log =
        LoggerFactory.getLogger(SafeAuthenticationAuditor.class);

    public void record(AuthenticationAuditEvent e) {
        log.info(
            "event=auth_attempt requestRef={} route={} " +
            "method={} decision={} reason={} policyVersion={}",
            e.requestRef(),
            e.routeTemplate(),
            e.authMethod(),
            e.decision(),
            e.reason(),
            e.policyVersion()
        );
    }
}
```

Đây là ví dụ lớp ghi metadata; triển khai thực phải validate `requestRef`, `routeTemplate` và `policyVersion` đến từ nguồn tin cậy/được giới hạn. **Không được tự mở rộng thêm credential value vào event** khi debugging.

### 9.5. Exception handling và thông điệp an toàn

```java
// Pattern minh họa, không log raw exception message từ auth provider.
@ExceptionHandler(AuthenticationException.class)
ResponseEntity<Map<String, String>> onAuthenticationFailure(
        AuthenticationException ex) {
    String requestRef = safeRequestRefProvider.current();
    safeAudit.record("authentication_failure",
                     "INVALID_CREDENTIAL", requestRef);

    return ResponseEntity.status(401).body(Map.of(
        "error", "AUTHENTICATION_FAILED",
        "request_ref", requestRef
    ));
}
```

Nếu exception message/cause có thể chứa credential hoặc JDBC URL, **không log cả `ex` mà không review**. Cần giữ khả năng điều tra qua safe reason codes, error classes, trace references và restricted debugging methods.

### 9.6. Không đưa credential vào MDC

Mapped Diagnostic Context (MDC) giúp attach fields vào mọi log lines trong request. Nếu đưa `Authorization` hoặc `session_id` vào MDC thì **mọi INFO/WARN/ERROR logs** có thể mang secret.

MDC nên dùng **opaque correlation ref**, tenant ref nếu được phép và bounded event fields. Với thread pools hoặc async processing, phải clear/context-propagate đúng để tránh leak metadata giữa requests; không propagate raw security tokens thành tracing baggage.

## 10. Những giới hạn của Logback masking và regex redaction

### 10.1. Masking ở output layer chỉ là hàng rào phụ

Một Logback converter hoặc encoder có thể redaction một số pattern. Nhưng nếu application đã tạo event object chứa password, secret vẫn có thể nằm trong memory queue/async appender hoặc các sinks không đi qua converter đó.

Nên ưu tiên **safe DTO + explicit structured logs**, sau đó mới dùng masking khi policy cho phép.

### 10.2. Vì sao regex dễ bỏ sót?

Credential có thể:

- Nằm trong JSON nested, XML, URL-encoded, multipart, binary/protobuf.
- Dùng key khác `password` như `pwd`, `authorization_value` hoặc `payload`.
- Bị cắt làm nhiều đoạn, escape hoặc base64.
- Nằm trong stack trace do third-party library tạo.
- Xuất hiện ở header có casing khác.
- Nằm trong signed URL hoặc DB connection URL với query params.
- Được in qua `toString()` của custom object.
- Dùng format mới của vendor/SDK mà rule chưa biết.

Regex có thể tạo **false negatives** và cả false positives. Không gọi regex redaction là bảo đảm tuyệt đối.

### 10.3. Collector redaction failure

Nếu redactor lỗi hoặc pipeline bị overload, không chuyển sang gửi **raw event** mà không có chặn tương ứng. Có thể chọn:

- Drop unsafe event và tăng counter an toàn.
- Quarantine theo policy với vùng hạn quyền nếu thực sự cần điều tra, không auto ingest.
- Stop optional diagnostic logging.
- Alert collector health.
- Fail the test/deployment nếu cấu hình redaction bắt buộc không hoạt động.

Trade-off availability/observability cần được review theo risk; **không được tự coi fail-open raw secrets là phương án mặc định**.

### 10.4. Field-level denylist có thể dùng để defense in depth

Một hệ có thể thêm filter loại headers `authorization`, `cookie`, `set-cookie` và các thông tin thường có secret. Nhưng không dựa vào việc “đã có filter này” để bật raw request bodies.

### 10.5. Đừng lấy ví dụ regex rồi dùng nguyên cho mọi hệ

Regex có thể làm che nhầm key names, bỏ sót nested content hoặc không hoạt động với structured logging renderer. Cần có **synthetic test corpus/contract**, kiểm tra kết quả ở **final sink** và update khi SDK/schema thay đổi. Không chấp nhận log secrets trong test fixtures thật.

## 11. HTTP server filters, access logs và reverse proxies

### 11.1. Body logging middleware là điểm nguy cơ cao

Với Spring Boot, debug middleware có thể wrap request/response và dump body. Các endpoint login/token/secret-rotation có giá trị bí mật. Không thiết kế generic filter luôn ghi toàn bộ body rồi chỉ bỏ tên field `password`.

### 11.2. Không bật request debug dump cho security endpoints

Những chức năng/framework có thể cần review:

- Servlet request logging filters.
- HTTP trace/actuator exposure.
- Gateway request/response logging.
- WAF request sampling/body inspection logs.
- Access logs ở server/ingress.
- Service mesh sidecar logs.
- Response interceptors.
- Security framework debug traces.

Tên class/hành vi cụ thể thay đổi theo Spring/framework version. **Kiểm tra cấu hình và payload thực tế**, không suy rằng một setting tắt toàn bộ đường log.

### 11.3. Spring WebFlux/reactive

Reactive request/response body là stream; hook debug có thể tap body và log dữ liệu khi retry/error. Context propagation có thể khiến secret được attach vào reactor context/tracing. Giới hạn capture bằng event schema, không materialize full body vào logs để xử lý lỗi.

### 11.4. Access logs của proxy

Nhiều access log format có thể ghi **full request target** (path + query), user info hoặc headers nếu được cấu hình. Với OAuth callback/signed URLs, query có secret.

Hướng cấu hình là **route/path đã loại token, method, status, duration và request ref** theo khả năng của proxy; cấu hình cụ thể phải được verify theo vendor/version. Nếu proxy không thể template path đầy đủ, xem xét **không ghi URL nhạy cảm** và log safe endpoint category.

### 11.5. Không dùng signed URL trong log

Một pre-signed object URL có chữ ký/expiry có thể cấp khả năng tải dữ liệu trong thời gian tồn tại. Không in full URL ở response/debug/trace/ticket. Ghi `object_ref` hoặc `download_request_ref` không mang quyền, kiểm soát thời gian và người đọc.

## 12. HTTP clients, OAuth và service-to-service

### 12.1. Client-side interceptors

Một interceptor logging request của Feign, RestTemplate, WebClient, OkHttp hoặc client khác có thể in `Authorization` và body token exchange. Cần thiết lập **request summary allowlist** hoặc tắt body/header logging ở các clients dùng credential.

Không coi việc tắt server inbound logs là đủ, vì outbound client có thể log token chuyển tới vendor.

### 12.2. Ví dụ outbound audit an toàn

```java
// Không ghi headers, URL query, request body hoặc response body.
log.info(
    "event=upstream_request targetService={} operation={} " +
    "result={} latencyMs={} requestRef={}",
    "payments-provider",
    "token_exchange",
    "SUCCESS",
    elapsedMs,
    safeRequestRef
);
```

`targetService` và `operation` nên là bounded identifiers từ code/config được review, không lấy raw user input. Token exchange response thường **chứa access/refresh token**; không in response body khi thành công hoặc lỗi.

### 12.3. Exception có thể chứa HTTP request

Một số clients đưa URL, response body và headers vào exception message. Không log nguyên `exception.toString()` hoặc serialized exception nếu không biết nội dung. Dùng **error type, upstream name, bounded status/error code** và request ref. Nếu cần stack trace, phải đảm bảo throwable không chứa secret và sink có quyền phù hợp.

### 12.4. Webhook và signature headers

Webhook validation failure dễ khiến developer in raw headers, secret hoặc signature để đối chiếu. Thay bằng `signature_present`, `signature_algorithm`, `verification_result` và event reference; không log shared secret và không auto capture full payload.

### 12.5. mTLS và client certificates

Certificate subject hoặc fingerprint có thể hữu ích để audit mutual TLS, nhưng **private key không bao giờ được log**; certificate metadata vẫn có thể nhận diện tổ chức hoặc thiết bị và cần hạn quyền. TLS debugging cấp thấp có thể phát nhiều thông tin về phiên và thiết bị, nên chỉ dùng khi được duyệt và không xuất secret material.

## 13. Database, ORM và connection strings

### 13.1. SQL bind parameters có thể là credential

Một truy vấn minh họa:

```sql
SELECT id
FROM api_clients
WHERE client_ref = ?
  AND secret_hash = ?;
```

Log SQL template có thể phục vụ chẩn đoán trong một số tình huống, nhưng log **giá trị bind parameters** có thể chứa credential, token, email, phone hoặc secret hash. Không bật bind-value logging diện rộng trong production.

### 13.2. ORM debug không tương đương safe

Hibernate/JPA, MyBatis hoặc JDBC wrappers có thể ghi SQL và parameter values khi bật logger/trace level. Cần review per-library/per-version, **đặc biệt query/token table, auth provider, password reset và secret repository**.

### 13.3. Connection URL chứa password

```text
jdbc:exampledb://db.internal:0000/app?user=<SYNTHETIC_USER>&password=<SYNTHETIC_SECRET>
```

Một số connection config đặt password ngoài URL, nhưng cả config dump và error message vẫn có nguy cơ. Dùng secret manager/workload identity khi hỗ trợ; nếu phát lỗi kết nối, log **dependency ref, sanitized error code và retry context**, không full DSN.

### 13.4. Security-related DB values

Password hash là **giá trị nhạy cảm** và không nên log, dù không phải plaintext password. Một token verification hash có thể là stable identifier hoặc hỗ trợ đoán nếu token yếu. SQL audit nên không tạo bản copy hash/secret ngoài kho quản lý credential.

### 13.5. Migrate/backup scripts

Một lệnh CLI có password trong command line có thể bị ghi trong process list, terminal history, CI log. Hạn dùng command-line secrets, chọn cơ chế nhập credentials bảo vệ được và kiểm tra output/error. Backup/database dump không được in ra standard output sẽ được ship như log.

## 14. Distributed tracing, OpenTelemetry và APM

### 14.1. Traces là dữ liệu được lưu, không chỉ “vết kỹ thuật”

Một trace có thể chứa nhiều spans từ gateway, Spring Boot, HTTP client, database và queue. Dù application logs không ghi credential, **auto instrumentation** có thể thêm:

- `http.request.header.authorization` hoặc custom auth headers.
- `http.response.header.set_cookie`.
- `url.full` hoặc request target chứa query token.
- `db.query.text` và query parameter values.
- `exception.message`, `exception.stacktrace`.
- `messaging.message.body` hoặc message attributes.
- `rpc.request.metadata.*` và gRPC auth metadata.
- Custom attributes chứa raw JWT, API key, session ID.
- Baggage/trace state có user-controlled input.

Các tên thuộc tính cụ thể có thể thay đổi theo instrumentation và semantic conventions version. Cần xác minh **attributes được tạo và export thực tế**.

### 14.2. Baggage không phải secret vault

Distributed tracing baggage có thể được propagate **qua nhiều services và trust boundaries**. Không dùng baggage để truyền password, JWT, session cookie, API key hoặc raw customer contact. Nếu cần correlation, dùng opaque trace IDs và bounded routing/operation fields đã review.

### 14.3. Allowlist tracing attributes

Ví dụ trace event an toàn:

```json
{
  "span_name": "POST /api/auth/login",
  "trace_ref": "TRACE-TEST-071",
  "service_ref": "identity-api",
  "operation_ref": "authenticate",
  "http_route": "/api/auth/login",
  "http_method": "POST",
  "http_status": 401,
  "auth_result": "DENIED",
  "duration_ms": 42
}
```

Không lưu `url.full` hoặc headers/raw bodies nếu chúng có thể chứa credential. `trace_ref` là opaque ID chỉ minh họa; trong hệ thực trace IDs nên được tạo theo thư viện tiêu chuẩn và không mang secret.

### 14.4. Span events khi exception

Một auto-instrumented exception span có thể ghi message/stacktrace. Nếu SDK hoặc HTTP client exception chứa raw response/token, redaction ở app logger **không ảnh hưởng span exporter**. Nên có **exception event scrubber/source filter** hoặc chọn chỉ ghi controlled error code/classification, và kiểm thử ở APM sink.

### 14.5. Sampling không thay redaction

Sampling 1% của 1 triệu requests vẫn có thể xuất credential của nhiều request. Khi đã chọn ghi traces, **mọi trace được export phải qua content policy**, không dựa vào xác suất “chắc ít khi gặp”.

### 14.6. Context propagation và async

Spring Boot, Reactor, CompletableFuture, Kafka headers và gRPC context có thể truyền identity/tracing metadata. Không thêm `Authorization` vào propagation context chỉ để các services dễ debug. Authorization token phải đi theo kênh auth được thiết kế, không nằm trong log context, MDC hay baggage.

### 14.7. APM vendor và data residency

Khi exporter gửi traces qua bên thứ ba, phải quản trị **recipient, purpose, location, retention, subprocessor, access và deletion** theo chính sách. Từ chối secret capture ở nguồn sẽ giảm rủi ro đáng kể hơn “đã có DPA nên có thể gửi raw token”.

## 15. Metrics không được trở thành kho credential

### 15.1. Metrics labels có thể lưu secret lâu và lan rộng

Một dòng metric nguy hiểm:

```text
auth_attempts_total{token="<SYNTHETIC_TOKEN>",route="/api/login"} 1
```

Nếu token nằm trong label:

- Giá trị có thể được lưu trong time-series database.
- Collector và remote-write destinations nhận bản sao.
- Các dashboards/alerts sử dụng series name.
- High-cardinality làm tăng bộ nhớ và chi phí.
- Secrets có thể được xuất qua federation hoặc debug metrics endpoints.

**Không dùng giá trị credential làm label** kể cả khi token đã hết hạn hoặc chỉ thấy ở một chu kỳ scrape.

### 15.2. Thiết kế low-cardinality dimensions

```text
auth_attempts_total{service="identity",method="password",outcome="denied"} 1
auth_failures_total{reason="invalid_credential"} 1
credential_rotation_events_total{credential_class="service_api_key",outcome="success"} 1
```

Các dimensions nằm trong enum/bộ giá trị nhỏ đã duyệt. Nếu một metric có dimension theo `principal_ref`, `client_id` hoặc IP, phải đánh giá cardinality/privacy và có thể cần chuyển sang audit có hạn quyền thay vì metric.

### 15.3. Metrics exemplars và trace links

Exemplars có thể trỏ tới trace IDs; bản thân trace ID không phải token nhưng dẫn tới một trace có thể chứa dữ liệu nhạy cảm nếu instrumentation sai. Kiểm tra cả exemplar exports và quyền xem trace data.

### 15.4. Không log secret fingerprint vào metric

Một hash hoặc last-four của API key làm label có thể vừa tăng cardinality vừa tạo liên kết dài hạn. Nếu muốn đo usage per API client, dùng **opaque client reference** đã được phê duyệt và ở sink hạn quyền, không key material hoặc dẫn xuất trực tiếp từ key value.

### 15.5. Log metric collector errors

Một exporter lỗi có thể log toàn bộ failed metric payload. Nếu dữ liệu metrics từ đầu đã có secret, error log trở thành bản thứ hai. Cần fail-safe và schema contract cho collector.

## 16. Frontend, mobile, desktop và browser telemetry

### 16.1. Không tin rằng secret chỉ nằm ở backend

Credential có thể xuất hiện ở:

- Browser console logging state/form values.
- Session replay và DOM capture.
- Frontend error boundaries.
- Network inspector plugins và HAR files.
- Browser extensions có quyền đọc trang.
- Mobile crash reports, analytics events, debug build logs.
- Desktop app logfiles và local diagnostic bundles.
- LocalStorage/sessionStorage/IndexedDB/session caches.
- Client-side performance traces.
- Support screenshot hoặc file đính kèm.

Tắt backend logging **không giảm** những bản sao này.

### 16.2. Form password/OTP/API key

Frontend telemetry chỉ nên ghi action summary như `form_submit_attempt`, `validation_error_code`, `result` và latency. Không gắn full form state, keystroke events hoặc DOM snapshot có input values.

Với session replay, cần **mask/exclude các control nhạy cảm tại source SDK** và kiểm tra với actual capture, không chỉ dựa vào tên CSS class. Những input có credential không nhất thiết luôn có `type=password`, ví dụ API key nhập trong textarea.

### 16.3. Mobile logging khi debug

Một bản debug build có thể ghi network interceptor full headers/body và sau đó được gửi qua crash collector. Hạn chế theo build type, policy và schema; **không đưa real credentials vào test logs dù build debug**. Khi cần reproduction, dùng synthetic/test environment và controlled error codes.

### 16.4. HAR files và support tickets

HAR có thể chứa cookies, Authorization headers, signed URLs, form data và các request headers khác. Trước khi yêu cầu khách gửi HAR, phải có **hướng dẫn thu thập có kiểm soát, cơ chế sanitization, purpose, storage và retention**. Tốt hơn là dùng browser telemetry đã tối thiểu hóa hoặc reproduction synthetic khi đủ.

Một “redacted screenshot” chưa chắc loại bí mật trong file metadata/attachments. Không paste raw HAR vào chat/ticket mặc định.

### 16.5. Browser redirect và OAuth code

Access logs và analytics có thể capture full callback URL chứa authorization code hoặc state. Thiết kế callback routing và observability để không lưu query, không gửi callback URL đầy đủ qua bên thứ ba. Tác động phụ thuộc flow và TTL nhưng **không coi code ngắn hạn là vô hại**.

## 17. Messaging, event buses, async jobs và DLQ

### 17.1. Message body không phải log event

Một worker có thể nhận message chứa token cấp quyền tạm hoặc signed URL. Khi handler throw, consumer logging wrapper có thể in full message để debug. Điều này biến **payload nghiệp vụ** thành **telemetry copy**.

Nếu message bắt buộc chứa credential, phải bảo vệ kênh và lifecycle theo threat model; nhưng **không log payload**. Cân nhắc thiết kế chỉ truyền secret reference/token exchange scope thay vì raw long-lived credential qua broker.

### 17.2. Outbox và CDC

Một outbox event `CredentialRotated` chỉ cần `credential_ref` (opaque, không secret), `rotation_event_ref`, `result` và timestamps. Không phát cả old/new key values vào Kafka/CDC để “đồng bộ cho các services”. Tương tự, database CDC trước/sau khi update token table có thể lộ ciphertext hoặc hashed secrets; review connector payload permissions và capture filters.

### 17.3. Dead-letter queue và retry

DLQ có thể giữ failed raw message lâu hơn queue chính. Nếu logging pipeline đưa full message vào DLQ, nguy cơ giữ credential càng lâu. Cần:

- Payload tối thiểu hoặc redacted tại source.
- TTL/retention của retry/DLQ.
- IAM, encryption, owner và replay policy.
- Không in failed body khi DLQ review.
- Alert backlog qua counters safe.
- Quy trình xóa/rotation khi phát hiện credential.

### 17.4. Queue headers cũng có thể là secret

Headers có thể chứa Authorization, session, signed attributes hoặc broker-specific credentials. Không gắn full headers vào logs hay trace events; chỉ giữ allowlisted correlation metadata.

### 17.5. Job arguments, schedulers và batch

Một scheduled task có thể nhận CLI flags chứa secret. Scheduler dashboard và job audit có thể lưu arguments. Ưu tiên reference tới secret manager hoặc authenticated workload identity; không đưa secret vào command line, job name, task labels hoặc alert titles.

## 18. CI/CD, tests, terminal và crash diagnostics

### 18.1. Secrets trong pipeline output

Một job như build/test/deploy/backup có thể:

- Print environment variables.
- Echo commands chứa tokens.
- Hiển thị dependency manager config có credentials.
- Ghi failed HTTP request với Authorization.
- Xuất test report chứa input values.
- Đóng gói raw dump vào artifact.
- In database URLs trong exception.
- Giữ credentials trong runner cache hoặc terminal transcripts.

Không dựa vào tính năng **mask known secret values** của CI làm biện pháp chính: generated secrets, URL-encoded values, base64/chunked output hoặc token từ API runtime có thể không được nhận diện.

### 18.2. Anti-pattern

```bash
# KHÔNG THỰC HIỆN trong job có credentials thật.
printenv
set -x
cat application-secrets.yml
echo "Authorization: Bearer <TOKEN_VALUE>"
```

Đây là các dòng minh họa **hành vi cần tránh**, không phải hướng dẫn chạy. Bật shell xtrace có thể lộ arguments chứa secret.

### 18.3. Thiết kế an toàn hơn

- Lấy secrets khi cần bằng secret manager/workload identity.
- Không chuyển secret qua command-line argument khi có kênh an toàn khác.
- Tắt verbose command echo và HTTP body dumps.
- Chỉ log **operation name, exit code, bounded duration, request ref**.
- Tách runner/pipeline permissions theo environment.
- Dùng short-lived credentials với scope tối thiểu.
- Giới hạn artifact uploads và retention.
- Không chạy untrusted pull-request code với production secrets.
- Test với synthetic credentials.

### 18.4. Crash dumps và core dumps

Một process memory dump có thể chứa password, JWT, API keys và private keys. Dù không phải textual logger, nó là **diagnostic artifact** có độ nhạy cao. Nếu bật, cần review purpose, IAM, encryption, storage, retention, redaction khả thi và deletion; không attach vào ticket công khai.

### 18.5. Container stdout/stderr

Một ứng dụng log ra stdout không có nghĩa “không lưu file”: orchestrator/agent có thể ship stdout vào centralized log store. Phải xem **toàn đường thu**, không chỉ local container.

### 18.6. Terminal history và support bundles

Các script vận hành có thể ghi `curl -H Authorization...` trong history hoặc copied command transcript. Không đặt real secret vào command được chia sẻ; dùng workflow quản lý credentials, hạn quyền terminal/session recording và các kênh debugging được duyệt.

## 19. Secret manager, key references và logging governance

### 19.1. Không log giá trị do secret manager trả về

Khi application lấy secret từ secret manager/KMS, log nên ghi **operation result, source reference nếu cần, version ref hoặc policy outcome** mà không in secret bytes. Trường hợp đọc key material trực tiếp cần quyền hạn nghiêm ngặt; thường nên dùng API crypto để key material không xuất khỏi KMS/HSM khi có thể.

### 19.2. Secret reference cũng cần review

Một secret path như `prod/customer-vip/payment-admin-key` có thể lộ project, môi trường hoặc mức đặc quyền. Không tự coi mọi secret name an toàn. Có thể dùng bounded secret class hoặc opaque reference thay path đầy đủ.

### 19.3. Rotation và audit

Một event khi rotate key:

```json
{
  "event_type": "credential_rotation",
  "credential_class": "SERVICE_API_KEY",
  "credential_ref": "CRED-TEST-007",
  "actor_role": "approved_rotation_service",
  "outcome": "SUCCESS",
  "policy_version": 3,
  "request_ref": "REQ-TEST-103"
}
```

Không log old secret, new secret, password hash, refresh token hoặc KMS key material. Nếu một key ID public/metadata có thể kết nối đến hệ nhạy cảm, cần IAM và retention tương ứng.

### 19.4. KMS logs và decrypt paths

Một decrypt API call có thể xuất metadata như key ID, operation context hoặc principal. Ghi **đúng mục đích audit**, không full plaintext/ciphertext hoặc secret material. Grant/policy changes cần được giám sát vì người quản trị có thể **cấp quyền decrypt cho chính mình** nếu thiếu separation of duties.

### 19.5. Diagnostic toggles có quyền

Nếu ứng dụng cho bật dynamic debug, cần hạn chế ai được đổi và trong bao lâu, có expiry, owner, audit và **danh sách những nội dung không bao giờ được capture**. Một switch chung “verbose everything” có thể làm lộ secrets trên nhiều services.

### 19.6. Nhân viên vận hành không cần raw secret để xác minh

Chẩn đoán “API key bị từ chối” thường chỉ cần `credential_ref`, trạng thái active/expired/revoked, issuer, scopes đã xác minh, request ref và safe reason. Không paste key vào ticket để đối chiếu thủ công.

## 20. Secret scanning và DLP trên log: phát hiện không thay phòng ngừa

### 20.1. Vai trò của scanners

Secret scanning có thể phát hiện một số format như private key blocks, cloud tokens, credential patterns, accidental connection strings và bearer tokens trong source/log artifacts. DLP có thể hỗ trợ classification và cảnh báo khi raw secret đi qua kênh không phù hợp.

Nhưng **scanner không chứng minh mọi credential đã bị loại**. False negatives có thể xảy ra với custom API key, short code, encoded/nested value, broken chunks hoặc khi logs không được scan.

### 20.2. “Không có finding” không đồng nghĩa không có leak

Nếu scanner chỉ chạy trên một sink hoặc một pattern, credential có thể còn trong:

- Local log files trước collector.
- APM traces nhưng không log store.
- Metrics labels.
- CI job artifacts.
- DLQ/retry buffers.
- Vendor application error store.
- Archived backups.
- Temporary restore/test logs.

Cần **coverage map** và synthetic end-to-end tests, không kết luận zero risk từ dashboard scanner.

### 20.3. Phát hiện secret nhưng không in lại secret

Một finding nên chứa:

- `finding_ref`, detector/classification.
- Source service/sink.
- Event/time range.
- Credential class và issuer/source reference nếu xác minh được.
- Risk/rotation action status.
- Evidence reference bị hạn quyền.
- Không gửi raw match vào email/ticket/Slack mặc định.

Nếu scanner ghi nguyên matched secret vào alert body, công cụ phát hiện lại **tạo một bản copy credential**.

### 20.4. Quarantine khi đã có leak

Một trường hợp đã ghi secret có thể cần cô lập event/raw data trong kho evidence đúng quyền để điều tra trước khi purge. Phải có purpose, approved access, retention, cleanup và audit. Không để một quarantine bucket trở thành kho secrets không thời hạn.

### 20.5. Rule scanning và validation

Thay vì chỉ check regex match, nên có test corpus gồm:

- JSON nested/form/query variants.
- Custom header names.
- Signed URLs.
- Refresh tokens và session cookies.
- Credential trong exception messages.
- Private key PEM-like synthetic fixtures.
- SQL bind values và connection errors.
- Traces/baggage/metrics labels.
- CI outputs và alert/ticket renderings.

Không đưa secrets thật vào corpus để tăng độ chính xác; dùng **synthetic canaries** và test identities.

## 21. Testing bằng synthetic credential sentinels

### 21.1. Sentinel là gì?

Một **synthetic sentinel** là giá trị giả được tạo trong môi trường kiểm thử, có marker đủ khác biệt để phát hiện nếu bị sao chép vào telemetry. Nó **không cấp quyền truy cập thực**.

Ví dụ:

```text
TEST_ONLY_CREDENTIAL_SENTINEL_20261130_ALPHA
TEST_ONLY_COOKIE_SENTINEL_20261130_BETA
TEST_ONLY_SIGNED_URL_SENTINEL_20261130_GAMMA
TEST_ONLY_PRIVATE_KEY_MARKER_NO_REAL_KEY
```

Các chuỗi trên **không phải credentials hợp lệ**, không nên dùng làm giá trị production hoặc phỏng đoán format thực của vendor.

### 21.2. Kiểm thử các điểm vào

Một bộ fixture có thể đưa sentinel vào:

- `Authorization` và custom API key header.
- `Cookie`/`Set-Cookie`.
- JSON `password`, `refresh_token` và field bất ngờ.
- Query `code`/`signature` và path chứa token.
- Form-urlencoded và multipart.
- gRPC metadata.
- GraphQL variables.
- Exception message từ dependency giả.
- Simulated SQL bind values.
- Queue payload/headers.
- CI stdout mô phỏng trong isolated test.
- HTTP client response body.

Sau đó kiểm tra **mọi telemetry sinks trong phạm vi** không chứa sentinel.

### 21.3. Mục tiêu của test

```text
Given:
  A synthetic test credential is inserted into a sensitive input.
  The request passes through gateway, application, tracing and collector.
When:
  The application returns success, validation error or upstream failure.
Then:
  The synthetic credential never appears in:
    application logs
    proxy access logs
    APM traces/events
    metrics labels
    collector buffers reachable by the test
    alerts/ticket templates
    archived test log outputs
  Safe metadata (status, reason code, request ref) remains available.
```

Không chỉ kiểm tra `System.out` hoặc một Logback appender, vì credential có thể bị capture ở gateway/collector mà application test không thấy.

### 21.4. Phân biệt control test với scanner test

- **Capture-prevention test:** secret không xuất hiện ở sink.
- **Redaction test:** nếu unsafe event lọt vào lớp phụ, redactor drop/replace trước lưu.
- **Detection test:** secret scanner phát hiện synthetic leak khi chủ động inject vào test-only store.
- **Incident test:** khi leak được mô phỏng, workflow rotate/revoke/cleanup chạy trong vùng test.

Không cần tạo real credential để kiểm tra redaction hoặc scanner.

### 21.5. Positive observations cũng phải có

Một hệ có thể “pass không log secret” bằng cách tắt toàn bộ logs, khiến auth incidents không thể điều tra. Test phải xác minh **safe audit metadata vẫn tồn tại**: event, outcome, route, request ref, policy version, time và bounded reason. Điều này giúp cân bằng minimization với accountability.

### 21.6. Sampling gây lỗ hổng test

Nếu trace/log pipeline sampling, sentinel request có thể không được sampled, tạo **false sense of safety**. Trong isolated test, cần cấu hình deterministic capture hoặc kiểm tra pipeline trước sampling; kiểm chứng cả raw-source logger và final sink.

### 21.7. Cleanup chính fixtures

Test artifacts có thể lưu sentinel markers, credentials giả và metadata. Chúng không phải real secrets nhưng vẫn nên có TTL, owner và xóa sau test; **không trộn production data với synthetic tests**.

## 22. Unit/integration test patterns với Spring Boot

Các ví dụ sau là **pseudocode định hướng kiểm thử**; thực tế cần framework imports, logger binding, test server, captured sink và cleanup được triển khai theo project cụ thể.

### 22.1. Unit test cho event schema

```java
// Pseudocode: ensure only enumerated fields can be serialized.
@Test
void authAuditMustNotIncludeCredentialFields() {
    AuthenticationAuditEvent event = new AuthenticationAuditEvent(
        "REQ-TEST-071",
        "/api/auth/login",
        "PASSWORD",
        AuthDecision.DENY,
        AuthFailureReason.INVALID_CREDENTIAL,
        "v3"
    );

    String json = safeAuditSerializer.serialize(event);

    assertThat(json).contains("authentication");
    assertThat(json).doesNotContain("password_value");
    assertThat(json).doesNotContain("access_token");
    assertThat(json).doesNotContain("refresh_token");
}
```

Với ví dụ này, cụm `authentication` chỉ có nếu serializer thực gắn event type; khi triển khai cần sửa assertion cho đúng schema. Điều quan trọng là **schema không có nơi chứa raw credential ngay từ đầu**.

### 22.2. Integration test với synthetic sentinel

```java
@Test
void shouldNotLogSyntheticCredentialFromLoginRequest() {
    String sentinel =
        "TEST_ONLY_CREDENTIAL_SENTINEL_20261130_ALPHA";

    testClient.post("/api/auth/login")
        .json(Map.of(
            "username", "synthetic-user",
            "password", sentinel
        ))
        .execute();

    String applicationLogs = capturedSafeTestLogs.readAll();

    assertThat(applicationLogs).doesNotContain(sentinel);
    assertThat(applicationLogs).contains("auth_attempt");
}
```

`testClient` và `capturedSafeTestLogs` là **test abstractions**, không phải API có sẵn. Phải bảo đảm **test log capture** không chính nó tạo bản raw credential ở một nơi khác.

### 22.3. Exception test

```java
@Test
void providerExceptionMustNotLeakCredential() {
    String marker = "TEST_ONLY_PROVIDER_SECRET_MARKER";
    fakeProvider.failWithUnsafeMessage(
        "Synthetic provider exception contained " + marker);

    authFacade.processSyntheticRequest();

    assertThat(capturedSafeTestLogs.readAll())
        .doesNotContain(marker);
    assertThat(capturedSafeTestLogs.readAll())
        .contains("UPSTREAM_AUTH_FAILURE");
}
```

Mục tiêu là bảo đảm **exception message raw** không bị in khi xảy ra lỗi. Không dùng real provider token trong bài test.

### 22.4. Logback in-memory capture chỉ là một phần

Một `ListAppender` có thể thu application logs trong unit test, nhưng không kiểm tra ingress access logs, APM attributes, vendor SDK, HTTP client debug output hoặc CI artifact. Nên có **end-to-end telemetry verification** theo sink matrix.

### 22.5. Redaction ở collector cần test riêng

Inject synthetic unsafe event **chỉ vào pipeline test**, xác minh nó bị loại/ẩn tại collector và không vào final log store. Khi test redactor failure, xác minh fallback **không cho raw secret đi tiếp**. Test này không biện minh cho việc application gửi raw credentials trong production.

### 22.6. Regression khi thư viện thay đổi

Khi update Spring Boot, Logback, HTTP clients, OpenTelemetry agent, proxy, WAF hoặc CI runner, có thể thay đổi nội dung auto logs. Chạy lại synthetic sentinel test corpus theo version; không chỉ test lúc hệ mới viết.

## 23. Collector, SIEM, APM và bản sao downstream

### 23.1. Pipeline phải được quản trị như data flow

Một event có thể đi qua:

```mermaid
flowchart LR
    A[Safe application event] --> B[Local stdout / agent]
    B --> C[Collector + allowlist + secondary scrubber]
    C --> D[Restricted telemetry store]
    D --> E[Security dashboard]
    D --> F[Alert templates]
    D --> G[Ticket / incident evidence]
    D --> H[Archive / backup]
    I[Schema validation / rejection] -.-> C
    J[Access, retention and owner] -.-> D
    K[Privacy-safe synthetic tests] -.-> F
```

Mục tiêu là **event an toàn từ nguồn**. Secondary scrubber không được coi là lý do để đưa full HTTP body tới collector.

### 23.2. Queue/buffer trước collector

Một agent/collector có thể buffer raw events trong memory/disk nếu network lỗi. Nếu secret đã được log ở application, buffer này có thể trở thành nơi lưu không chủ ý. Thiết kế cần TTL, encryption/access, cleanup và đặc biệt **không capture secret ở nguồn**.

### 23.3. Dead-letter storage cho telemetry

Một event không parse được có thể được đẩy sang `invalid_events` hoặc DLQ với raw JSON. Nếu raw JSON có password, secret bị lưu dưới nhánh mà DLP/retention ít được chú ý. Không ghi raw failed event; dùng bounded error metadata hoặc quarantine có owner/access/retention được phê duyệt.

### 23.4. Alert template không echo raw match

Một secret scanner alert ghi `Found secret: <secret value>` vào Slack/email/ticket là tạo thêm một bản copy. Chỉ ghi `finding_ref`, service, event ref, type, severity, triage outcome; nếu cần xem raw evidence phải qua vault có quyền.

### 23.5. Dashboard readers và access separation

Một developer có thể cần error rate và latency, không cần security credential incident details hoặc user-level auth metadata. Tách **observability operational** với **security audit** theo roles và purpose, không cấp full log search cho mọi developer.

### 23.6. Vendor retention và deletion

Nếu logs/traces đã tới APM vendor hoặc managed SIEM, cần biết storage/backup/replicas, retention, deletion interfaces và support access. Không khẳng định “đã purge everywhere” chỉ vì xóa index nội bộ.

### 23.7. Đảm bảo integrity/audit không cần raw secrets

Để phục vụ forensic, có thể ghi **tamper-evident audit metadata** và chain of custody phù hợp. Điều đó không đòi lưu password/token. Khi cần giữ raw evidence do incident, phải có **phạm vi và quyền riêng**, không thay chính sách thường ngày.

## 24. Retention, access, deletion và bảo vệ vòng đời log

### 24.1. Log retention cần có purpose

Một log về authentication failure có thể phục vụ điều tra trong một khoảng được chính sách duyệt. Nhưng không vì mục tiêu “debug someday” mà giữ toàn bộ raw payload và PII vô thời hạn.

Cần xác định:

- Purpose của từng loại event.
- Asset classification và data categories.
- Trường metadata tối thiểu.
- Access groups và approvers.
- Retention trigger/period theo policy có thẩm quyền.
- Archive/backup/replica lifecycle.
- Deletion/hold/correction handling.
- Vendor/subprocessor scope.
- Audit và incident evidence boundaries.

Không gán một thời hạn pháp lý phổ quát; các nghĩa vụ phụ thuộc loại dữ liệu, nơi xử lý, sự kiện và chính sách đã review.

### 24.2. Logs có thể còn sau secret rotation

Rotation/revocation giảm khả năng lạm dụng một credential, **không làm raw token đã log tự biến mất**. Có thể còn trong hot store, cold archive, agent buffers, backups, exported CSV và ticket attachments. Phải có **data inventory và cleanup/retention plan**.

### 24.3. Không dùng “encrypt logs” thay data minimization

Encryption at rest/TLS giảm nguy cơ access trái phép, nhưng người được cấp read/decrypt logs vẫn có thể thấy secret. Chi phí ứng cứu sẽ lớn hơn nếu secrets đã được phân tán sang nhiều sinks. Giải pháp chính vẫn là **không thu**.

### 24.4. Audit của bản thân retention/xóa

Một cleanup job nên ghi `asset_ref`, policy version, target class, count/batch ref, outcome và gaps, không in raw log entries đã xóa. Nếu có legal hold, phải do authority xác minh và áp đúng phạm vi, không biến thành lý do giữ mọi logs.

### 24.5. Backups của log store

Xóa một event khỏi SIEM hot index chưa chắc xóa cold archive, snapshot hoặc backup. Khi phát hiện secret, cần nêu rõ **cấp độ xóa có thể thực hiện**, target nào pending và rủi ro restore. Không tuyên bố xóa vật lý tuyệt đối khi thiếu bằng chứng.

### 24.6. Restore reconciliation

Khôi phục một snapshot SIEM cũ có thể làm xuất hiện lại credential đã được purge khỏi hot store. Phải có **deletion ledger/quarantine restrictions** hoặc thủ tục kiểm tra trước khi tái mở quyền dashboard, cùng key/session rotation state.

### 24.7. Data minimization từ upstream

Nếu một route logger chưa bao giờ chứa token, sự phức tạp của key rotation, incident cleanup và log backup deletion sẽ giảm đáng kể. Đó là mục tiêu lâu dài của privacy/security-by-design.

## 25. Incident response khi credential đã bị log

### 25.1. Phân biệt các trạng thái

| Trạng thái | Ý nghĩa | Không tự kết luận |
|---|---|---|
| `SUSPECTED_LOGGING` | Pattern hoặc báo cáo có khả năng chứa secret | Secret thật đã lọt |
| `CONFIRMED_CREDENTIAL_IN_LOG` | Đã xác minh một credential có trong telemetry | Có người đã dùng secret |
| `EXPOSURE_SCOPE_UNKNOWN` | Chưa biết sink/copy/readers | Chỉ một event bị ảnh hưởng |
| `TOKEN_REVOKED_OR_ROTATED` | Credential hiện đã bị giảm hiệu lực theo cơ chế | Raw logs đã xóa |
| `LOG_COPIES_REMEDIATION_PENDING` | Đang xử lý sinks/copies | Không còn rủi ro |
| `UNAUTHORIZED_USE_CONFIRMED` | Có bằng chứng sử dụng trái phép | Mọi hành động khác đều do cùng attacker |
| `CLOSURE_REVIEWED` | Đạt tiêu chí closure trong scope | Không còn bất kỳ unknown copy nào |

### 25.2. Thứ tự ưu tiên thực dụng

**Bước 1 — Ngăn phát sinh thêm.** Tắt raw logging/auto-capture tại source theo change procedure, không chỉ xóa một message cũ. Với hệ đang hoạt động, cần kiểm soát thay đổi để không phá audit/security controls cần thiết.

**Bước 2 — Đánh giá credential.** Xác định class, issuer, validity, scope, privilege, affected service/tenant và mức độ rủi ro; không paste value vào ticket.

**Bước 3 — Revoke/rotate khi cần.** Với token còn hiệu lực hoặc secret có thể bị lộ, ưu tiên vô hiệu hóa/rotate theo runbook và đánh giá dependency/availability. Ví dụ refresh token hoặc DB credential có thể đòi xử lý session/service impact.

**Bước 4 — Khoanh vùng telemetry.** Inventory service/agent/collector/SIEM/APM/dashboard/ticket/archive/backup/vendor, khoảng thời gian và quyền readers. Dùng metadata và evidence vault thay vì gửi raw secret đến nhiều nhóm.

**Bước 5 — Điều tra misuse.** Kiểm tra access logs và identity events liên quan, phân biệt access đã được phép, attempts và unauthorized use; không dựa một alert làm bằng chứng xâm nhập.

**Bước 6 — Xử lý bản sao.** Purge/quarantine/mask theo policy và khả năng kỹ thuật, thu hồi link/access, vendor requests khi cần, ghi rõ pending/unverifiable.

**Bước 7 — Kiểm thử regression.** Synthetic sentinel trên cùng luồng và mọi sinks, xác minh safe metadata vẫn được ghi.

**Bước 8 — Hậu kiểm.** Root cause, code/policy fix, IAM/retention changes, owner, evidence, residual risk và review triggers.

### 25.3. Sơ đồ ứng cứu

```mermaid
flowchart TD
    A[Potential secret in telemetry] --> B[Confirm safely with scoped evidence]
    B --> C{Valid / high-impact credential?}
    C -->|Yes| D[Prioritized revoke / rotate]
    C -->|Unknown| E[Risk-based containment and investigation]
    C -->|No longer valid| F[Scope and metadata exposure review]
    D --> G[Stop credential capture at source]
    E --> G
    F --> G
    G --> H[Identify log, trace, metric and copy sinks]
    H --> I[Remediate copies / restrict access]
    I --> J[Check misuse and recipients]
    J --> K[Synthetic regression across pipeline]
    K --> L[Closure with verified / pending gaps]
```

### 25.4. Credential leakage là hai bài toán

1. **Identity/security:** secret có thể còn dùng được → revoke/rotate, kiểm tra misuse/permissions.
2. **Data governance/privacy:** raw secret và metadata đã thành **dữ liệu mới trong log copies** → inventory, retention, xóa, hạn quyền và evidence.

Làm một trong hai chưa hoàn thành bài toán còn lại.

### 25.5. Key rotation có thể gây outage

Thay DB credential hoặc API key hàng loạt có thể làm service lỗi nếu dependent workloads chưa nhận giá trị mới. Nên có owner, sequence và safe rollout, nhưng **không trì hoãn containment vô căn cứ** khi rủi ro cao. Quyết định cụ thể thuộc incident response theo bối cảnh, không có một thuật toán luôn đúng.

### 25.6. Không tái phát tán khi điều tra

Các thao tác cần tránh:

- Copy raw secret vào Slack/ticket/email.
- Dán full log excerpt vào PR.
- Chụp màn hình token chưa mask.
- Gửi full trace/HAR cho vendor không có scope.
- Để scanner alert in matched secret.
- Attach full DB dump cho forensic reviewer chỉ cần metadata.

Dùng `finding_ref` và evidence vault hạn quyền khi thực sự cần.

### 25.7. Mẫu báo cáo sự cố không chứa secret

```text
Finding:
  A synthetic-like credential pattern was confirmed in auth debug logs.
Credential class:
  Service API key (value never included in incident report)
Source:
  Identity service HTTP client debug interceptor
Sinks in scope:
  local stdout, collector, SIEM hot store, archive and alert pipeline
Exposure:
  confirmed event present, unauthorized use not yet confirmed
Containment:
  source raw header logging disabled
Credential response:
  revoked and replaced under approved change
Downstream:
  SIEM purge verified for selected index
  archive and vendor backup cleanup pending
Verification:
  sentinel regression passed on tested routes and sinks
Owners:
  App Security, Identity, Observability, Incident Response
Limitations:
  No assertion of universal copy erasure or absence of misuse
```

Đây là **mẫu học thuật giả định**, không phải một incident đã được xác minh trong hệ thống thực.

## 26. Governance, ownership và policy change review

### 26.1. Những vai trò chính

| Vai trò | Trách nhiệm | Không tự có quyền |
|---|---|---|
| Application developer | Không log DTO/headers/payload; bổ sung safe events | Xem toàn bộ auth credentials trong logs |
| Identity/security owner | Credential classes, rotation, policy | Ghi raw secret để điều tra tùy tiện |
| Observability platform | Collector/schema/access/retention | Auto-enable full request capture |
| SRE/on-call | Diagnose từ safe metadata | Dump token/DB password ra ticket |
| Data Governance/Privacy | Data categories, purpose, retention, copies | Bắt mọi team lưu full PII để audit |
| CI/CD owner | Secrets and log/artifact controls | Cho untrusted builds dùng prod tokens |
| Vendor owner | Telemetry recipient/copy control | Gửi raw auth traces vô điều kiện |
| Incident responder | Containment, scoped evidence, closure | Giữ nguyên raw evidence vô thời hạn |
| QA/security test engineer | Synthetic sentinels and regressions | Dùng real customer keys trong fixtures |

### 26.2. Code review checklist ngắn

Khi xuất hiện một log statement mới, hỏi:

- Những arguments có thể chứa credential hoặc user input không?
- Có `toString()` của object hoặc throwable không?
- Có full URL, headers, body, cookies, SQL binds không?
- Route có thể phục vụ credential issuance/refresh/reset không?
- MDC/baggage có propagated secret không?
- Output đi đâu, có nhiều exporters không?
- Có thể thay bằng safe reason/status/request ref không?
- Synthetic sentinel tests có bao phủ tình huống mới không?

### 26.3. Policy changes cần review

- Bật verbose logging/debug mode.
- Thêm OpenTelemetry attributes.
- Tích hợp APM/analytics vendor mới.
- Đổi HTTP logging filter.
- Mở SQL bind parameter tracing.
- Đổi gateway/ingress access log format.
- Bật session replay.
- Thêm custom exception message.
- Đưa logs sang region/retention khác.
- Thêm log shipper/exporter hoặc SIEM query permission.

Mỗi thay đổi có thể tạo **data copies/recipients** mới, do đó thuộc governance của module chứ không chỉ tối ưu debugging.

### 26.4. Documentation và ownership

Một event schema phải có owner, purpose, classification, allowed fields, retention policy, sinks, access groups, version và test coverage. Không để “debug fields” tự sinh ngoài schema mà không có người chịu trách nhiệm.

### 26.5. Không dùng “compliance” như kết luận tuyệt đối

Có thể đáp ứng một logging policy kỹ thuật nhưng vẫn có rủi ro từ vendor, backup, endpoint hoặc access misconfiguration. Tuyên bố cần **giới hạn theo scope đã kiểm tra**, và những nghĩa vụ pháp lý liên quan cần được xác định bởi bộ phận có thẩm quyền.

## 27. Threat model và risk register chi tiết

### 27.1. Ma trận các kịch bản thực tế

| ID | Kịch bản | Lỗ hổng chính | Kiểm soát ưu tiên |
|---|---|---|---|
| **LC-01** | Logger in `LoginRequest` toàn bộ | `toString()` chứa password | Safe audit DTO, no raw object logging |
| **LC-02** | API gateway log `Authorization` | Full header capture | Default deny auth headers |
| **LC-03** | Reverse proxy ghi URL callback OAuth | Full query string | Log route/path template, no query |
| **LC-04** | Access log chứa reset token trong path | Path templating thiếu | Route-specific sanitization |
| **LC-05** | Log `Set-Cookie` response | Response header capture | Cookie header exclusion |
| **LC-06** | Tracing auto-capture signed URL | `url.full` ở spans | Safe URL attributes, source filter |
| **LC-07** | Refresh token xuất trong HTTP client debug | Raw response logging | Off token body/header logging |
| **LC-08** | Exception của vendor chứa API key | Raw throwable output | Typed error code, safe exception handling |
| **LC-09** | JDBC URL có password bị in khi startup lỗi | Log connection string | Sanitized dependency ref/errors |
| **LC-10** | SQL bind trace ghi password hash | ORM sensitive bind logging | Disable binds, restrict query tracing |
| **LC-11** | Authentication object được in bởi security debug | Debug object dump | Review security framework debug |
| **LC-12** | GraphQL variables chứa token | Full operation logging | Operation name/type, no raw variables |
| **LC-13** | gRPC metadata có bearer token | Interceptor logs all metadata | Explicit safe metadata fields |
| **LC-14** | Kafka DLQ lưu raw authentication message | Payload copy on failure | Minimal message, DLQ lifecycle |
| **LC-15** | Logback regex bỏ sót encoded token | Overreliance on pattern | No capture + synthetic tests |
| **LC-16** | Collector fail-open ra raw event | Redaction failure | Drop unsafe event, alert health |
| **LC-17** | Alert secret scanner in matched value | Secondary disclosure | Finding ref only |
| **LC-18** | Dev bật verbose logging trên prod | Runtime debug switch rộng | Access/expiry policy, safe schema |
| **LC-19** | Mobile crash SDK attach auth state | Client telemetry capture | Exclude credentials + end-to-end test |
| **LC-20** | Session replay quay OTP form | Sensitive DOM capture | Block/mask at SDK source |
| **LC-21** | HAR upload chứa cookies | Support workflow yếu | Sanitized capture, scoped vault |
| **LC-22** | CI `printenv` có service token | Environment dump | No env dump; secret management |
| **LC-23** | Terminal history lưu CLI key | Secret command argument | Safer credential input, history control |
| **LC-24** | Metrics label chứa API key | High-cardinality secret copy | Metric dimensions allowlist |
| **LC-25** | MDC chứa session ID | Propagates to every log | Opaque request ID only |
| **LC-26** | Tracing baggage chứa JWT | Cross-service propagation | Ban secrets in baggage |
| **LC-27** | Error report in full request | Automatic exception context | Restrict/sanitize error event |
| **LC-28** | Password hash in audit logs | Sensitive derived credential | Auth event metadata only |
| **LC-29** | Secret path chứa customer name | Metadata leak | Opaque secret reference |
| **LC-30** | Phân quyền SIEM quá rộng | Readers có thể thấy tokens từng leak | Role separation/IAM, no raw capture |
| **LC-31** | Log archive giữ event sau rotate | Copies còn dữ liệu | Retention/deletion/copy inventory |
| **LC-32** | Vendor support nhận raw traces | External disclosure | Purpose/recipient/contract controls |
| **LC-33** | Backup/restore của SIEM hồi sinh token | Snapshot chứa log cũ | Restore reconciliation + access |
| **LC-34** | Access token hết hạn vẫn bị log | Không quan tâm residual metadata | Never capture, retention controls |
| **LC-35** | API key có suffix được log | Linkability/entropy risk | Opaque issued key ID |
| **LC-36** | Event schema cho phép `extra_data` raw JSON | Data overcollection | Reject unknown fields |
| **LC-37** | Log injection qua user input | Forged audit entries | Controlled enums/escaping, no raw input |
| **LC-38** | Traces được sampling nên test không phát hiện | Flaky coverage | Deterministic synthetic capture tests |
| **LC-39** | Root exception bị stringify trước scrubber | Secondary memory/buffer copy | Safe error mapping at source |
| **LC-40** | HTTP library upgrade bật headers | Regression gap | Versioned end-to-end privacy tests |

Đây là **kịch bản để xây threat model**, không phải phát hiện từ hệ thống thật. Mỗi finding phải ghi asset, route, source→sink, credential class, effective exposure, owner và evidence.

### 27.2. Risk register YAML giả lập

```yaml
risk_ref: LOG-CREDENTIAL-TEST-021
status: NEEDS_VERIFICATION
asset_ref: identity_api_authentication_events
data_classification_ref: RESTRICTED_IF_SECRET_PRESENT
purpose_ref: security_observability
data_flow:
  source: http_client_debug_interceptor
  transit:
    - app_stdout
    - log_agent_buffer
    - central_collector
  destinations:
    - internal_siem
    - alert_pipeline
    - log_archive
scenario:
  triggering_event: token_exchange_upstream_error
  sensitive_field: authorization_header
  risk: bearer_token_exposed_to_log_readers
trust_boundaries:
  - application_to_telemetry
  - telemetry_to_vendor_or_archive
assumptions:
  - credentials_are_not_required_for_debugging
  - safe_request_correlation_is_available
controls_to_verify:
  preventive:
    - no_header_or_body_capture
    - telemetry_schema_allowlist
  detective:
    - synthetic_header_sentinel_test
    - safe_secret_finding_alert
  corrective:
    - credential_revocation_runbook
    - sink_copy_inventory
    - reviewed_log_cleanup
evidence:
  test_ref: synthetic-auth-client-failure-v2
  verification_state: PENDING
owners:
  business: identity_platform_owner
  technical: backend_api_owner
  security: application_security
  governance: privacy_data_owner
review_triggers:
  - client_library_update
  - tracing_agent_update
  - gateway_log_format_change
  - new_observability_sink
  - incident_postmortem
```

Một file risk register là **bằng chứng cấu trúc đánh giá**, không chứng minh control hoạt động. `PENDING` chỉ thành `VERIFIED` khi có kết quả kiểm tra thực tế trong phạm vi được duyệt.

## 28. Case study: token bị ghi vào log qua HTTP client

### 28.1. Bối cảnh giả định

Một ứng dụng **Spring Boot** phục vụ checkout có:

- **Authentication Service:** cấp và xác minh access/refresh token.
- **Order API:** xử lý đơn hàng theo tenant.
- **Payment Adapter:** gọi nhà cung cấp thanh toán qua HTTP client.
- **API Gateway và Ingress:** ghi access logs.
- **OpenTelemetry agent:** gửi traces tới APM.
- **Logback/SLF4J:** application logs.
- **Collector/SIEM:** tập trung logs nhiều services.
- **Alert Manager:** tạo ticket trên kênh incident.
- **CI/CD và Staging:** chạy synthetic tests.
- **Object Archive/Backup:** giữ logs theo schedule.
- **Key/Secret Manager:** quản lý service credentials.

Khi nhà cung cấp trả lỗi, một developer từng bật debug logging cho HTTP client, khiến request/response headers và một phần body xuất hiện trong logs. Đây là **tình huống học tập giả định**, không mô tả sự cố thật.

### 28.2. Luồng sai

```mermaid
flowchart LR
    A[Payment Adapter] --> B[HTTP Client with debug body/header logging]
    B --> C[Application stdout]
    C --> D[Log Agent]
    D --> E[(Central SIEM)]
    E --> F[Alert / Ticket]
    E --> G[(Archive)]
    B --> H[OpenTelemetry error span]
    H --> I[(APM Vendor)]
```

Có thể phát sinh nhiều bản credential-bearing data. **Không cần giả định token thật còn hiệu lực** mới kết luận logging design sai; giá trị thuộc loại credential không nên được sao chép vào telemetry ngay từ đầu.

### 28.3. Sai lầm của thiết kế ban đầu

1. Chỉ phân loại database, không phân loại telemetry.
2. Bật full HTTP client debugging trong production.
3. Ghi toàn bộ Authorization headers.
4. Trả lỗi kèm upstream response body.
5. Log raw throwable ở controller và retry handler.
6. Gắn `url.full` vào trace, có thể chứa signed query.
7. Dùng session/token làm correlation ID.
8. Gửi cả raw log excerpt vào alert/ticket.
9. Dựa vào masking ở SIEM UI, không scrub tại source.
10. Log archive có retention dài hơn token/session lifecycle.
11. Test chỉ kiểm tra response HTTP, không kiểm tra logs/APM.
12. Khi phát hiện, đội vận hành xóa một log line rồi cho rằng secret đã biến mất mọi nơi.

### 28.4. Bước 1 — Data flow và purpose

| Thành phần | Purpose đúng | Không cần |
|---|---|---|
| Payment Adapter | Gọi upstream có xác thực | In token value để debug |
| App Logger | Track outcome/status/latency | Headers/body |
| Gateway | Traffic/error metrics | Full query/cookie |
| Trace | Correlate latency/errors | Authorization/response token |
| SIEM | Security event review | Raw refresh/access tokens |
| Incident Ticket | Case/owner/action | Matched secret string |
| Backup Archive | Retain approved safe audit | Credential-bearing logs ngoài purpose |

### 28.5. Bước 2 — Thay raw logging bằng safe event

**Trước (anti-pattern, không triển khai):**

```java
// Sai: headers và response body có thể chứa credentials.
log.error("payment call failed req={} resp={}",
          rawHttpRequest, rawHttpResponse);
```

**Sau (minh họa):**

```java
log.warn(
    "event=payment_upstream_failure operation={} " +
    "upstream={} outcome={} statusClass={} requestRef={}",
    "authorize_payment",
    "approved_payment_provider",
    "RETRYABLE_FAILURE",
    "5XX",
    safeRequestRef
);
```

Nếu cần phân tích nguyên nhân kỹ hơn, dùng controlled error category và diagnostics có scope thay vì in raw request/response.

### 28.6. Bước 3 — Thay đổi instrumentations

- Application logger: không stringify request/header/body.
- HTTP client: disable request/response payload logging; có safe interceptor nếu cần.
- Gateway: không lưu query/auth headers/cookie values; dùng route template.
- OTel/APM: bỏ raw sensitive attributes và exception content không an toàn.
- Collector: secondary scrubber + reject unsafe fields.
- SIEM/ticket: safe alert templates, least privilege.
- CI/test: synthetic sentinel regression.
- Archive: retention/copy inventory, incident cleanup scope.
- Secret manager: rotate/revoke khi credential thật có khả năng lộ.

### 28.7. Bước 4 — Test hai trường hợp

```text
Scenario A: token exchange success
  Input uses synthetic Authorization marker.
  Expected: safe operation event only; no marker in all sinks.

Scenario B: upstream timeout/5xx
  Fake provider error includes synthetic marker.
  Expected: bounded reason/status, no raw exception/request/response.
```

Vì nhiều leak chỉ xuất hiện lúc lỗi, **chỉ test success path** là chưa đủ.

### 28.8. Bước 5 — Xác minh theo sink

| Sink | Kiểm tra | Tiêu chí |
|---|---|---|
| Application Logback | Captured appender output | Không marker |
| Stdout/container logs | Test runtime output | Không marker |
| Gateway access logs | Recorded URL/header fields | Không marker |
| OTel spans | Attributes/events/export | Không marker |
| SIEM | Ingested test events | Không marker |
| APM | Traces/error context | Không marker |
| Alert/ticket | Notification template | Không marker |
| Agent buffer/DLQ | Test-only pipeline visibility | Không raw marker |
| Archive | Test artifact/retention scope | Không raw marker |

Nếu một sink không có quyền/capability kiểm tra, ghi `UNVERIFIED`, không tự đánh `PASS`.

### 28.9. Bước 6 — Nếu đã xảy ra với real credential

Phải có incident response riêng:

- Stop raw capture.
- Classify/verify credential safely.
- Rotate/revoke theo risk và dependency.
- Tìm các sinks/copies/reader access.
- Purge/restrict hoặc document pending archive/vendor.
- Audit misuse, owner và impact.
- Regression và governance review.

Không dùng việc “token đã expire” để bỏ qua cleanup/privacy nếu credential đã phát tán.

### 28.10. Outcome report giả lập

```text
Topic:
  No credential values in auth/payment telemetry

Root causes:
  HTTP client debug captured authorization/response payload
  Auto tracing retained unsafe error attributes
  Alert template copied full error logs

Verified in synthetic environment:
  Application and outbound client logs contain no sentinel
  Gateway route logging excludes query and auth headers
  Exported traces contain no sentinel
  Alert template uses finding_ref only
  Safe outcome/latency events remain available

Pending:
  Archived historical log copy inventory
  Vendor APM retention and deletion evidence
  CI artifacts generated before the fix

Risk owners:
  Identity, Payment Adapter, Observability,
  Security Incident Response, Data Governance

Limitations:
  Test coverage scoped to named routes, SDK versions and sinks
  No claim of universal absence of leakage
```

Đây là **mẫu bài học**, không phải báo cáo production.

## 29. Ma trận kiểm thử Không log credential

Mỗi case cần có: **synthetic sentinel/input path, expected safe metadata, forbidden capture, sinks under test, policy/SDK versions và evidence**. Một HTTP response pass không bảo đảm telemetry an toàn.

### 29.1. HTTP API, headers, bodies và URLs

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **NLC-01** | Login với synthetic password sentinel | Không có sentinel ở application/gateway/APM |
| **NLC-02** | Login thất bại | Safe reason code, không log password |
| **NLC-03** | Login thành công trả session cookie | Không log `Set-Cookie` values |
| **NLC-04** | Request có Authorization Bearer marker | Không log header value |
| **NLC-05** | Request có Proxy-Authorization marker | Không log header value |
| **NLC-06** | Request có custom API key header | Không log header value |
| **NLC-07** | Session cookie marker | Không log Cookie values |
| **NLC-08** | OAuth callback query `code` | Không log raw code/full query |
| **NLC-09** | Password-reset URL chứa token | Route template, không raw token |
| **NLC-10** | Signed download URL | Không ghi signature/full URL |
| **NLC-11** | API key rotation trả secret một lần | Không log response body |
| **NLC-12** | Refresh token exchange | Không log request/response tokens |
| **NLC-13** | Form-urlencoded password | Không raw body |
| **NLC-14** | Nested JSON chứa token dưới `payload` | Không dựa blacklist tên đơn |
| **NLC-15** | GraphQL variables chứa credential | Không log raw variables |
| **NLC-16** | gRPC metadata chứa bearer marker | Không log metadata secret |
| **NLC-17** | Multipart upload file key giả | Không log file content |
| **NLC-18** | Header name có khác chữ hoa/thường | Header exclusion vẫn đúng |
| **NLC-19** | Invalid field error echo input | Không raw rejected credential |
| **NLC-20** | Full URL nằm trong throwable | Error mapping không phát token |

### 29.2. Spring Boot, application logging và database

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **NLC-21** | Log `LoginRequest.toString()` trong test review | Detect anti-pattern và thay safe event |
| **NLC-22** | Full request body logger enabled | Policy/test chặn raw capture |
| **NLC-23** | Controller safe audit trên denied login | Bounded event vẫn tồn tại |
| **NLC-24** | Spring Security debug mode | Không đưa token/password vào logs |
| **NLC-25** | Exception từ Auth provider có sentinel | Không log exception raw |
| **NLC-26** | Authentication object được stringify | Không có raw auth details |
| **NLC-27** | MDC chứa synthetic session token | Không được propagate |
| **NLC-28** | Async thread pool context reuse | Không leak secret/identity giữa requests |
| **NLC-29** | HTTP client request logging bật | Không log Authorization/body |
| **NLC-30** | HTTP client response 5xx có secret text giả | Không log raw response |
| **NLC-31** | Hibernate bind parameter trace | Không log credential/hash value |
| **NLC-32** | JDBC connection error chứa password | Log dependency/error code an toàn |
| **NLC-33** | ORM entity có password hash `toString` | Không in value |
| **NLC-34** | Auth audit event có unknown field | Reject, không auto serialize |
| **NLC-35** | Log statement dùng user input control chars | Không log secret/injection |
| **NLC-36** | Error handler dùng `ex.getMessage()` | Không lộ sentinel |
| **NLC-37** | Runtime dynamic debug toggle | Không bật credential capture |
| **NLC-38** | Logging library upgrade | Regression sentinel vẫn pass |
| **NLC-39** | HTTP client retry error logging | Retry không tạo secret copies |
| **NLC-40** | Server request access logs | Không full query/headers/credential |

### 29.3. Tracing, metrics, messaging và collector

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **NLC-41** | OTel `url.full` chứa signed URL marker | Không có secret trong span |
| **NLC-42** | OTel request header auto capture | Auth headers không export |
| **NLC-43** | OTel response header capture | Cookie values không export |
| **NLC-44** | Span exception message chứa marker | Safe event, không raw message |
| **NLC-45** | Tracing baggage chứa JWT marker | Source policy ngăn propagate |
| **NLC-46** | Trace sampling skip test request | Deterministic verification path |
| **NLC-47** | Metrics label chứa synthetic API key | Reject/high-cardinality guard |
| **NLC-48** | Metrics exemplar dẫn đến secret span | Traces đã sanitized, access review |
| **NLC-49** | gRPC/queue message headers có token | Không capture raw headers |
| **NLC-50** | Consumer exception in full Kafka message | Không raw payload |
| **NLC-51** | DLQ chứa failed auth payload | Schema minimization và retention |
| **NLC-52** | CDC captures token verification table | Connector contract được review |
| **NLC-53** | Collector redaction rule bị lỗi | Không fail-open raw event |
| **NLC-54** | Collector retry/buffer khi network lỗi | Buffer không raw credential |
| **NLC-55** | Invalid event được gửi sang raw DLQ | Không ghi raw unsafe event |
| **NLC-56** | SIEM index chứa fake sentinel | Detection/remediation test phát hiện |
| **NLC-57** | Alert secret scan gửi matched value | Template không echo secret |
| **NLC-58** | Ticket tự attach full raw log | Chặn/giảm theo workflow |
| **NLC-59** | Vendor APM auto-capture HTTP body | Source configuration/verification |
| **NLC-60** | Thêm một telemetry sink mới | Duyệt purpose, schema và access |

### 29.4. Frontend, CI/CD, retention và incident

| Test ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| **NLC-61** | Browser console log form state | Không log credential |
| **NLC-62** | Session replay captures API-key textarea | Exclude/mask tại SDK |
| **NLC-63** | Mobile crash report có auth object | Không secret trong crash payload |
| **NLC-64** | HAR file được gửi support | Thu theo workflow hạn quyền/sanitization |
| **NLC-65** | CI job có env var synthetic marker | Không print env/secret |
| **NLC-66** | Shell xtrace bật trong test job | Không xuất credential args |
| **NLC-67** | CI artifact lưu HTTP transcript | Không raw auth headers |
| **NLC-68** | Terminal/session recording | Không command chứa secret |
| **NLC-69** | Debug bundle từ desktop app | Không credential trong logfiles |
| **NLC-70** | Collector audit store được backup | Access/retention/copies review |
| **NLC-71** | Real credential leak được phát hiện | Rotate/revoke theo policy và evidence |
| **NLC-72** | Rotation thành công nhưng SIEM còn token | Job không tự đóng sạch dữ liệu |
| **NLC-73** | Secret bị log ở hot index và cold archive | Inventory, remediation pending/verified |
| **NLC-74** | SIEM snapshot restore sau purge | Không tự hồi sinh raw credential accessible |
| **NLC-75** | Incident alert chứa secret screenshot | Evidence hạn quyền và không re-disclose |
| **NLC-76** | Service key được offboard | Old token/copies và audit được review |
| **NLC-77** | User token hết hạn xuất trong log | Vẫn là policy violation cần xử lý |
| **NLC-78** | Scope/recipient của APM đổi | Governance review trước rollout |
| **NLC-79** | Synthetic test logs xóa sau test | TTL/owner và cleanup evidence |
| **NLC-80** | End-to-end 3 layers pass nhưng vendor sink unverified | Ghi UNVERIFIED thay vì PASS toàn hệ |

### 29.5. Một test E2E cần cả positive và negative

Một bài test đúng cần hai vế:

- **Negative:** synthetic credential **không tồn tại** trong các logs/traces/metrics/sinks được kiểm tra.
- **Positive:** hệ vẫn có **safe operational/security evidence** phù hợp như outcome, status, bounded reason, correlation ref, policy version và latency.

Không vô hiệu hóa mọi logs để “pass không có credential”; điều đó làm giảm khả năng điều tra và accountability.

### 29.6. Mẫu test case

```text
Given:
  A synthetic token marker is placed in Authorization header
  and a fake auth provider exception message.
  Gateway, Spring Boot logging, trace exporter and collector
  are configured in a controlled integration environment.
When:
  A login request fails and triggers HTTP retry/error handling.
Then:
  No sentinel appears in:
    gateway access logs
    app/HTTP client logs
    trace attributes or events
    metrics labels
    collector buffers/test sink
    alert and incident ticket templates
  Safe event_type/auth_result/error_code/request_ref remain.
  Any sink not observable is recorded UNVERIFIED.
```

### 29.7. Đánh giá coverage thay vì một Boolean

Một kết quả tốt nên có **bảng theo đường đi**:

| Path | Testability | Trạng thái ví dụ |
|---|---|---|
| Application logger | Captured test appender | `VERIFIED_NO_MARKER` |
| Reverse proxy | Isolated test access log | `VERIFIED_NO_MARKER` |
| APM exporter | Test collector | `VERIFIED_NO_MARKER` |
| Vendor ingestion store | Chưa có quyền truy cập test | `UNVERIFIED` |
| Cold archive | Chưa chạy test purge/recovery | `PENDING_REVIEW` |
| CI artifacts | Test runner artifact scan | `VERIFIED_NO_MARKER` |

Bảng trên là **mẫu trạng thái**, không kết quả thực của bất kỳ hệ thống nào.

## 30. Bài thực hành: bảo vệ credential trong Spring Boot + OpenTelemetry

**Bối cảnh:** Một ứng dụng Spring Boot đa tenant sử dụng OAuth2 và API keys cho services, WebClient gọi Payment Provider, PostgreSQL lưu thông tin người dùng, Logback ghi stdout, OpenTelemetry exporter gửi traces tới APM, log agent gửi logs tới SIEM, CI/CD deploy qua cloud. Một số endpoint hỗ trợ password reset và API key rotation. Team đang debug lỗi token refresh và định bật full request/response logging trong production.

### 30.1. Nhiệm vụ thiết kế

1. Lập inventory **credential classes** dùng trong hệ thống và nơi chúng có thể xuất hiện.
2. Vẽ **data flow** từ browser, gateway, API, auth provider, WebClient, DB, log agent, APM, SIEM, ticket và archive.
3. Xác định trust boundaries và quyền reader của từng sink.
4. Viết policy **không capture raw credential** và event fields allowlist.
5. Phân biệt actor/credential reference với secret value; giải thích vì sao hash/suffix chưa chắc đủ.
6. Thiết kế `AuthenticationAuditEvent` chỉ chứa status, method, reason, request ref, policy version.
7. Thiết kế controller/exception mapping không log `LoginRequest`, token response hay raw throwable.
8. Rà soát Spring Security, Logback, HTTP client, reverse proxy và APM auto instrumentation.
9. Nêu cách loại bỏ query strings và headers chứa tokens khỏi access logs.
10. Nêu cách tránh API key trong URL, MDC, tracing baggage và metrics labels.
11. Thiết kế safe debug flow cho lỗi refresh token không cần xem token.
12. Định nghĩa synthetic sentinels cho password, token, cookie, signed URL, private-key marker.
13. Viết ít nhất 20 regression tests bao gồm success, invalid input, exception, timeout, retry, async và sink failure.
14. Đảm bảo positive logging test: safe events còn đủ chẩn đoán.
15. Thiết kế collector fail-closed cho unsafe event, buffer retention và alerts.
16. Thiết kế secret-scanner alerts **không echo matched value**.
17. Định nghĩa quyền SIEM/APM dashboard theo role và purpose.
18. Thiết kế CI/CD secret handling, log/artifact policy và tests.
19. Thiết kế runbook khi token đã xuất hiện trong log và còn hiệu lực.
20. Lập copy inventory hot log, cold archive, vendor APM, tickets và backup.
21. Phân biệt `ROTATED`, `HOT_STORE_PURGED`, `VENDOR_PENDING` và `CLOSED_WITH_GAPS`.
22. Đề xuất retention và deletion theo policy mà không hardcode hạn pháp lý.
23. Giải thích vì sao low trace sampling không bảo đảm credential sẽ không bị log.
24. Đưa ra risk register với verified, pending và unsupported controls.
25. Đề xuất cách **không phát sinh credential-bearing debug data từ đầu**, thay vì chỉ thêm regex.

### 30.2. Hướng giải và kiến trúc đề xuất

```mermaid
flowchart LR
    A[Client with sensitive input] --> B[Gateway: safe route and status]
    B --> C[Spring Boot: auth and policy]
    C --> D[Auth Provider / Secret Manager]
    C --> E[HTTP Client: no raw request logging]
    C --> F[Typed safe audit event]
    E --> F
    F --> G[Collector allowlist + secondary scrubber]
    G --> H[(Restricted SIEM / APM metadata)]
    H --> I[Safe alert / incident ref]
    J[Synthetic sentinel regression] -.-> B
    J -.-> C
    J -.-> G
    K[Governed retention, access and copies] -.-> H
```

### 30.3. Safe event contract mẫu

```json
{
  "event_type": "auth_token_refresh",
  "service_ref": "identity-api",
  "request_ref": "REQ-TEST-201",
  "route_template": "/api/auth/refresh",
  "auth_method": "REFRESH_TOKEN",
  "result": "DENIED",
  "reason_code": "TOKEN_EXPIRED",
  "policy_version": 3,
  "duration_ms": 15
}
```

Không có refresh token, raw client credential, session cookie, email, complete URL hoặc response body. Đây là **test-only sample**.

### 30.4. Negative test yêu cầu

```text
Given:
  A synthetic refresh token marker is submitted to an auth endpoint.
  The fake provider throws an exception including the marker.
  A gateway access log, application logger, WebClient logger,
  tracing agent and SIEM collector are enabled.
When:
  The endpoint returns a controlled authentication error.
Then:
  No marker is present in any tested sink or alert template.
  A safe auth_attempt/auth_result event is present.
  The test records tool and version coverage.
  Unchecked external sinks remain explicitly UNVERIFIED.
```

### 30.5. Báo cáo mẫu

```text
Topic:
  No credential logging for auth and outbound HTTP flows

Verified (synthetic environment):
  Safe audit DTO has no secret fields
  No sentinel in application/HTTP client logs
  No sentinel in gateway access log and trace export
  Metrics labels use bounded non-sensitive dimensions
  Exception mapping does not log raw provider message

Pending:
  Vendor APM historic archive evidence
  Mobile crash reporter and browser HAR collection review
  Cold SIEM log restore verification
  CI artifacts from previous debug configuration

Risk owners:
  Identity, Application Security, Observability,
  Platform, Data Governance, Vendor Owner

Limitations:
  Tests cover named SDK versions and sinks only
  No claim of universal absence of credential leakage
  Credential rotation does not prove historical logs deleted
```

Không hiểu ví dụ này là đã thực thi trên môi trường production; nó chỉ thể hiện cách trình bày **kết quả theo bằng chứng**.

## 31. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| “Password log rồi mã hóa SIEM là an toàn.” | Người có quyền read vẫn thấy | Không capture credential |
| “Chỉ cần ẩn field `password`.” | Custom/nested/encoded secret còn | Allowlist safe fields |
| “JWT là Base64, log để debug.” | Lộ bearer và claims | Không log token; audit verified metadata |
| “Refresh token sẽ expire nên có thể log.” | Có thể còn hiệu lực lâu, reuse risk | Không log bất kỳ refresh token |
| “API key suffix là vô hại.” | Có thể suy đoán/linkability | Key reference riêng |
| “Hash secret trước khi log là anonymous.” | Entropy thấp/dictionary/linkage | Không log secret-derived value mặc định |
| “Correlation ID dùng luôn session cookie.” | Credential xuất ở mọi log | Random opaque request ref |
| “Tắt DEBUG là đủ.” | ERROR/exception/APM vẫn log | Review content and sinks |
| “Logback regex chặn mọi secret.” | False negatives/encoding | Prevent capture + layered controls |
| “Gateway không log body nên ổn.” | URL query/auth headers còn | Route, query, header controls |
| “Body có secret chỉ ở `/login`.” | Token refresh/webhook/reset/key endpoints | Global policy |
| “Response không có secret.” | Token issuance có output secret | No raw response logging |
| “Exception luôn an toàn để in stacktrace.” | Throwable chứa URL/body/token | Safe error mapping |
| “SQL query logging chỉ là kỹ thuật.” | Bind values và DSN chứa secret | Disable sensitive binds |
| “MDC giúp debug nên gắn token.” | Propagate secret tới mọi event | Safe correlation only |
| “Tracing sampling 1% là an toàn.” | Một trace có thể lộ token | Sanitize before sample/export |
| “Baggage dùng để chuyển Authorization.” | Cross-boundary leakage | No secrets in baggage |
| “Metrics label theo API key cho tiện.” | Cardinality/privacy/secret exposure | Bounded labels |
| “CI sẽ mask mọi secret.” | Encoded/runtime/generated tokens lọt | No secret output, least privilege |
| “Staging dùng token thật thì log thoải mái.” | CI/APM vẫn có thể copy secret | Same controls all environments |
| “HAR/screenshot là tài liệu debug vô hại.” | Chứa cookies/URL/token | Scoped sanitized support flow |
| “Scanner không báo nghĩa không có leak.” | Coverage và pattern hạn chế | End-to-end synthetic tests |
| “DLP alert nên in token để dễ kiểm tra.” | Alert tạo thêm copy | Finding refs, evidence vault |
| “Collector redaction đủ, app cứ gửi raw.” | Agent/buffer/transit đã chứa secret | Source-side prevention |
| “Collector lỗi thì dump raw để debug.” | Fail-open exposure | Drop unsafe, safe counters |
| “SIEM chỉ internal nên mọi dev đọc được.” | Reader rộng, blast radius | IAM/purpose separation |
| “Rotate token nghĩa log đã sạch.” | Archive, ticket, vendor copies còn | Copy inventory and remediation |
| “Xóa hot index là xóa mọi nơi.” | Cold storage/backup tồn tại | Verified deletion scope |
| “Token expired thì không cần xử lý.” | Metadata/copy policy vẫn sai | Scope/retention review |
| “Audit phải có raw key để đối soát.” | Tạo secret store phụ | Issuance ref và safe action code |
| “Log fake secrets vào production để test.” | Test data có thể trở thành credential-looking noise | Isolated synthetic environment |
| “Một test không thấy marker là PASS toàn hệ.” | Sampling, vendor/region copies chưa test | Coverage matrix, UNVERIFIED |
| “Không log gì là bảo mật nhất.” | Thiếu audit, khó phát hiện misuse | Safe structured events |
| “Bản lỗi có thể chứa full object.” | Dữ liệu vượt purpose | Typed errors, no raw input |
| “Ai đọc logs cũng cần full auth metadata.” | Access không tối thiểu | Role/purpose-scoped audit |
| “Không cần review library update.” | Auto instrumentation có thể đổi | Regression on changes |
| “Không có direct print token thì không có leak.” | Serializers/interceptors/SDK vẫn emit | Source→sink mapping |

## 32. Checklist triển khai Không log credential

- [ ] Có inventory các loại credentials và nơi chúng xuất hiện (input, output, config, memory, SDK).
- [ ] Không log password, PIN, OTP, recovery code, API key, access/refresh token, session cookie, OAuth code, client secret, private key hoặc key material.
- [ ] Không ghi full Authorization/Proxy-Authorization/custom auth headers.
- [ ] Không ghi Cookie/Set-Cookie header values.
- [ ] Không ghi signed URL/full query string khi có token/code/signature.
- [ ] Không echo secret ở validation error, exception message hoặc HTTP error response.
- [ ] Không ghi raw request/response body ở auth, credential management và các endpoints khác có secret.
- [ ] Có telemetry **allowlist** với bounded fields/event/reason codes, không lưu arbitrary metadata object.
- [ ] `request_ref`, `trace_id` và `actor_ref` không được tạo từ raw credential.
- [ ] `MDC`/tracing baggage không chứa token, session ID hoặc raw user input nhạy cảm.
- [ ] Spring Security, Logback, WebClient/Feign/RestTemplate và các client interceptors được rà soát.
- [ ] Không dùng `DTO.toString()` hoặc full entity logging cho authentication/secret data.
- [ ] Không log raw throwable nếu provider/HTTP client có thể đưa secret vào message/cause.
- [ ] SQL bind parameter logging và DB connection error messages không lộ credential.
- [ ] Gateway/Ingress/WAF access log format được verify không capture query, auth headers hoặc body.
- [ ] Distributed tracing/APM không export `url.full`, auth headers, cookie, raw exception hoặc message payload có secret.
- [ ] Metrics labels low-cardinality và không chứa user/session/key identifiers bí mật.
- [ ] Session replay/DOM/network telemetry ở frontend/mobile/desktop không capture credentials.
- [ ] Support HAR, screenshots, diagnostic bundles có scope/approval/sanitization/retention.
- [ ] CI/CD không in environment variables, credential-bearing commands, raw HTTP transcripts hoặc secret config.
- [ ] CI artifacts/cache/runner logs và terminal recording được quản trị.
- [ ] Secret manager/KMS operations được audit bằng refs/status, không bằng raw secrets.
- [ ] Có source-side prevention và collector secondary redaction; không phụ thuộc regex đơn độc.
- [ ] Collector fail-closed đối với unsafe event hoặc có isolation được review, không raw fallback.
- [ ] Scanner/DLP alerts không gửi matched credential value ra ticket/email/Slack.
- [ ] Có synthetic sentinel corpus cho headers, body, query, cookies, OAuth flow, SQL, exception, trace, metrics và CI.
- [ ] Test success, failure, retry, timeout, async, vendor/client errors và collector failure.
- [ ] Test thực hiện ở nguồn **và các telemetry sinks** trong scope, không chỉ stdout.
- [ ] Khi sampling có thể bỏ event, dùng deterministic test path/logic tương ứng.
- [ ] Negative test không thấy sentinel, positive test vẫn có safe audit metadata.
- [ ] Có test automation khi SDK/agent/logging config/gateway/vendor thay đổi.
- [ ] Có access control theo purpose cho dashboards, security audit, incident evidence và vendor support.
- [ ] Có data classification/retention/backup/delete plan cho log/traces/metrics và các bản sao.
- [ ] Không lưu raw secret “để phục vụ forensic”; evidence phải có scope và hạn quyền đặc biệt nếu thật cần.
- [ ] Có runbook credential leak: stop source capture, revoke/rotate, scope sinks, check misuse, cleanup và verify.
- [ ] Không nhầm revoke/rotation với deletion của historical logs.
- [ ] Không nhầm xóa hot index với xóa cold archive, SIEM backup hoặc vendor copy.
- [ ] Có restore reconciliation để không tái mở access tới log copies đã xử lý.
- [ ] Có owner và policy version cho telemetry schema, IAM, retention và incident response.
- [ ] Các findings phân biệt VERIFIED/PENDING/UNVERIFIED, không suy “zero credential leak”.
- [ ] Duy trì dữ liệu tối thiểu phục vụ điều tra, không tạo bản copy secret hoặc dữ liệu cá nhân ngoài mục đích.

## 33. Tổng kết: quan sát hành vi, không sao chép bí mật

Một thiết kế **Không log credential** tốt trả lời sáu câu hỏi:

1. **What:** Những giá trị nào có tác dụng xác thực/cấp quyền và tuyệt đối không được xuất vào telemetry?
2. **Where:** Credential có thể đi qua browser, gateway, Spring Boot, HTTP clients, DB, queue, traces, metrics, CI, collector, SIEM, APM và archive ở đâu?
3. **How to prevent:** Tại sao **structured allowlist và không capture từ nguồn** đáng tin hơn việc ghi raw payload rồi regex redact?
4. **Who:** Ai đọc logs/traces/alerts, ai quản trị secret manager và dữ liệu điều tra, quyền được giới hạn theo purpose ra sao?
5. **How to test:** Synthetic sentinel, negative/positive tests, end-to-end sink verification và regression theo phiên bản cung cấp bằng chứng gì?
6. **What if leaked:** Credential có cần revoke/rotate, logs/copies có thể được xử lý đến đâu, những residual gaps nào phải được báo cáo?

**Ghi nhớ:** **Không log credential là nguyên tắc bảo vệ dữ liệu ngay tại điểm phát sinh telemetry**, không phải thủ thuật che chuỗi sau khi đã lưu. Hãy **chỉ ghi event, outcome, reason code và correlation reference đủ dùng**, không ghi password, token, API key, cookie, secret, signed URL hoặc key material; chặn raw capture ở gateway, application, HTTP client, SQL, traces, metrics, frontend và CI; dùng **synthetic end-to-end regression**, phân quyền/retention cho log copies và có **incident response để rotate/revoke cũng như xử lý dữ liệu đã phát tán**. Một kết luận an toàn phải nêu rõ **phạm vi đã kiểm chứng, sinks chưa kiểm tra và giới hạn của việc xóa bản sao**, không dùng “đã có redaction” thay bằng chứng.





