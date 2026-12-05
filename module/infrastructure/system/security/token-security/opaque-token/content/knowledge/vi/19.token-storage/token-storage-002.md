# Database token store cho opaque access token trong OAuth 2.0

## Mục tiêu học tập

Sau bài **“Database token store”** thuộc chương **Token storage**, bạn có thể:

- Giải thích vai trò của database token store tại **Authorization Server (AS)** trong hệ thống cấp **opaque access token**, và cách **Resource Server (RS)** xác minh qua **OAuth 2.0 Token Introspection**.
- Phân biệt **Bearer token thô**, **khóa tra cứu dẫn xuất từ token** và **ID bản ghi nội bộ**; hiểu vì sao database không nhất thiết phải lưu token ở dạng rõ.
- Thiết kế schema lưu Client, subject, scope, audience, issuer, thời điểm cấp/hết hạn, thông tin thu hồi và ràng buộc grant/tenant.
- Mô tả luồng cấp token an toàn: **CSPRNG → digest/HMAC → transaction INSERT/COMMIT → trả token cho Client**.
- Thực hiện tra cứu có index, tính trạng thái `active` và trả metadata introspection theo RFC 7662 mà không tiết lộ bí mật không cần thiết.
- Thiết kế thu hồi, expiry, cleanup, khóa HMAC phiên bản, kiểm toán, backup và phòng chống sự cố khôi phục dữ liệu làm sống lại token đã thu hồi.
- Đánh giá ảnh hưởng của **introspection cache**, độ trễ replica và sự cố database tới tính sẵn sàng, giới hạn thu hồi và nguyên tắc **fail closed**.
- Phân biệt database-backed opaque token với refresh token store và các cơ chế trạng thái bổ sung cho JWT.

## 1. Database token store giải quyết vấn đề gì?

Một **opaque access token** thường là chuỗi khó đoán, không mang những claim mà Client/RS được phép tự giải mã rồi tin. AS có thể lưu trạng thái cấp quyền và metadata trong một cơ sở dữ liệu để biết token còn hợp lệ, còn hạn, có bị thu hồi hay không và được cấp quyền gì.

Ví dụ token giả:

~~~text
access_token = opq_6xrNV1MZp7wRfS4FtzqY2R9Vw8TBk3QPhv7yF1LDpa4
~~~

Chuỗi này chỉ minh họa định dạng; **OAuth không bắt buộc tiền tố `opq_`**. Trong triển khai thực tế, nên dùng **CSPRNG** để sinh token có entropy đủ lớn, ví dụ 32 byte ngẫu nhiên được biểu diễn Base64URL.

Một bản ghi metadata logic có thể là:

~~~text
internal_id       = 6b9e... (UUID riêng)
lookup_digest     = HMAC(serverLookupKey, rawAccessToken)
issuer            = https://auth.example.test
client_id         = shopping-web
subject           = user-42
scope             = orders:read
audience          = orders-api
issued_at         = 2030-01-01T10:00:00Z
expires_at        = 2030-01-01T10:10:00Z
revoked_at        = null
tenant_id         = tenant-A
~~~

Đây là **một phương án triển khai**, không phải schema do RFC 6749 hay RFC 7662 quy định. Một Authorization Server cũng có thể dùng kho key–value hoặc cơ chế trạng thái khác. **Database token store** là tên gọi cho nguồn dữ liệu trạng thái của AS, không có nghĩa Resource Server được quyền đọc database đó trực tiếp.

### Ba điều không được nhầm lẫn

| Khái niệm | Vai trò | Nếu bị lộ thì sao? |
|---|---|---|
| **Raw opaque Bearer token** | Credential Client gửi tới RS qua `Authorization: Bearer`. | Có thể bị người khác trình lại khi còn hiệu lực; phải bảo vệ như secret. |
| **Internal token record ID** | Primary key để AS liên kết record, audit, quản trị. | Không được chấp nhận trực tiếp như access token; cần hạn chế lộ metadata. |
| **Lookup digest/HMAC** | Khóa tra cứu trong DB, được AS dẫn xuất từ raw token. | Không được coi là Bearer credential; vẫn cần bảo vệ database và khóa tính digest. |

**Một ID dễ đoán không nên trở thành Bearer token.** Sử dụng ID tự tăng hoặc `client_id` thay access token tạo khả năng đoán/giả mạo token, bất kể database có xác thực tốt tới đâu.

## 2. Vai trò các thành phần và ranh giới tin cậy

| Thành phần | Trách nhiệm liên quan đến token store | Ranh giới bảo mật |
|---|---|---|
| **Client** | Xin token theo grant được phép, giữ token và gọi API. | Không sửa metadata, không được đọc DB AS. |
| **Authorization Server** | Xác thực grant/Client, phát hành, lưu, thu hồi và introspect token. | Bảo vệ DB credential, HMAC key, token issuance/revocation endpoint. |
| **Token database** | Lưu khóa tra cứu, metadata và trạng thái. | Chỉ các service có quyền được kết nối; tách quyền đọc/ghi. |
| **Resource Server** | Nhận Bearer token, hỏi AS, kiểm tra audience/scope và quyền dữ liệu. | Không tin cấu trúc chuỗi opaque token; không dùng DB credential của AS. |
| **Cache** | Giảm truy vấn introspection hoặc DB, theo TTL giới hạn. | Dữ liệu cache không được tự vượt thời hạn token hoặc che giấu thu hồi vô hạn. |

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant DB as Database Token Store
    participant RS as Resource Server
    C->>AS: Xin token theo OAuth grant hợp lệ
    AS->>AS: Xác thực và xác định scope/audience
    AS->>AS: Sinh token CSPRNG, tính lookup digest
    AS->>DB: INSERT token record + COMMIT
    DB-->>AS: Ghi thành công
    AS-->>C: access_token, token_type, expires_in
    C->>RS: Authorization: Bearer opaque token
    RS->>AS: POST /introspect + credential riêng của RS
    AS->>DB: Lookup digest và trạng thái
    DB-->>AS: Metadata, expiry, revoke flag
    AS-->>RS: active, scope, aud, exp theo quyền RS
    RS->>RS: Kiểm tra token và quyền đối tượng
    RS-->>C: Kết quả API hoặc lỗi
~~~

**Bất biến:** AS chỉ trả token sau khi đã ghi thành công bản ghi mà hệ thống xác minh có thể đọc được. Nếu INSERT/COMMIT thất bại, không được giả định token đã được cấp hợp lệ.

## 3. Cần lưu những trường nào?

| Trường/nhóm trường | Ví dụ | Mục đích |
|---|---|---|
| `id` | UUID nội bộ | Định danh bản ghi, audit; tách khỏi token bí mật. |
| `lookup_key_version`, `lookup_digest` | Version 3, digest 32 byte | Tra cứu token bằng HMAC khi RS trình raw token. |
| `issuer_id`, `tenant_id` | AS-A, tenant-A | Cách ly miền tin cậy, nhiều issuer/tenant. |
| `client_id` | shopping-web | Ứng dụng được AS cấp token. |
| `subject_id` | user-42 hoặc null | Chủ thể nếu grant có người dùng; có thể null với client credentials. |
| `grant_type`, `grant_id` | authorization_code, grant-42 | Liên kết cấp quyền, phiên, audit và thu hồi hàng loạt. |
| `scope_text` | orders:read | Các scope đã được AS cấp, không phải Client tự tuyên bố. |
| `audience_id` | orders-api | Resource Server được phép chấp nhận token. |
| `issued_at` | 10:00 UTC | Thời điểm phát hành. |
| `not_before` | null hoặc mốc thời gian | Token chưa được phép dùng trước mốc này. |
| `expires_at` | 10:10 UTC | Hạn cuối token có thể được công nhận. |
| `revoked_at` | null hoặc mốc thu hồi | Ngừng công nhận token trước khi hết hạn. |
| `binding_thumbprint` | Thumbprint chứng chỉ/khóa | Chỉ dùng nếu token có ràng buộc bên gửi theo mTLS/DPoP. |
| `created_at` | Timestamp DB | Quan sát và vận hành; không mặc nhiên đồng nghĩa `iat`. |

**Không có một tập cột bắt buộc chung cho mọi Authorization Server.** AS có thể suy hiệu lực token từ trạng thái grant, phiên, client hoặc chính sách quyền thay vì lưu tất cả trong một row. Nên giảm thiểu PII, giữ metadata cần thiết cho phân quyền, audit và thời hạn lưu trữ đã được phê duyệt.

### Scope và audience là hai trục khác nhau

Token `scope="orders:read"` không được mặc định hợp lệ tại payments-api. Token dành cho orders-api cũng không tự có quyền `orders:cancel`. RS phải kiểm tra **active, audience, scope, expiry và quyền nghiệp vụ** trên mỗi request.

Nếu hệ thống chỉ cấp một audience/token, một cột `audience_id` có thể đủ. Khi cần multi-audience phải có cấu trúc quan hệ hoặc dữ liệu mảng được chuẩn hóa, với hợp đồng rõ cho từng RS. Không “thêm audience” cho token đang hoạt động chỉ vì Client bắt đầu gọi một API mới.

## 4. Vì sao nên lưu digest thay vì raw Bearer token?

Database/backup có thể bị đọc trái phép. Nếu bảng chứa **raw Bearer token**, kẻ có dữ liệu có thể mang token đến RS trong thời hạn còn sử dụng. Một lựa chọn giảm rủi ro là lưu **digest tra cứu**:

~~~text
Raw token Client biết:
    opq_<base64url-ngau-nhien>

AS tính:
    lookup_digest = HMAC_SHA256(
        serverSecretKey,
        "oauth2:access-token:v1:" || rawToken
    )

Database lưu:
    lookup_key_version = 3
    lookup_digest      = <32 bytes>
    metadata           = <client, subject, scope, audience, times, state>
~~~

HMAC dùng khóa server-side và có thể có **domain separator** để phân tách mục đích sử dụng. AS **không cần lưu hoặc giải mã ngược** raw token. Khi introspection đến, AS lấy raw token được trình, tính lại digest, rồi truy vấn record.

### 4.1. SHA-256 và HMAC-SHA-256

- **SHA-256(rawToken)** không dùng khóa. Với token ngẫu nhiên có entropy cao, việc đoán lại rawToken từ digest là không khả thi trong threat model thông thường.
- **HMAC-SHA-256(key, rawToken)** thêm một khóa bí mật, giúp người chỉ đọc DB không dễ kiểm thử các token giả định khi không có key. Đây là biện pháp **defense in depth**.
- **HMAC không thể bảo vệ raw token đã bị lộ qua browser, log hoặc proxy.** Ai giữ raw Bearer token vẫn có thể thử trình nó cho RS.
- **HMAC không sửa được entropy thấp.** Nếu raw token là `token-1001`, attacker có thể đoán giá trị gốc và gửi trực tiếp, dù DB lưu digest.

### 4.2. Sinh token đủ ngẫu nhiên

~~~text
CSPRNG(32 bytes) -> 256 bit entropy
Base64URL no padding -> khoảng 43 ký tự
Hex(32 bytes) -> 64 ký tự
~~~

Hai cách encode không làm thay đổi entropy. Đừng nhầm **chuỗi dài** với **bí mật khó đoán**; timestamp, auto-increment ID, email băm hoặc `Math.random()` không phải lựa chọn phù hợp cho Bearer token.

Database cần **unique constraint** trên lookup key/digest. Nếu xảy ra collision hiếm gặp, AS phải sinh token khác và xử lý lỗi ghi thay vì ghi đè record cũ.

### 4.3. Xoay khóa HMAC có ảnh hưởng lớn đến token đang sống

Nếu chỉ lưu digest được tính bằng **key_v3**, khi chuyển sang **key_v4**, AS **không thể tính digest mới từ digest cũ mà không có raw token**.

Các chiến lược:

1. Giữ key cũ để tra cứu trong **cửa sổ sống tối đa của token cũ**, giới hạn và audit việc sử dụng.
2. Lưu `lookup_key_version` và thử các khóa hợp lệ đã được phê duyệt, không thử toàn bộ khóa lịch sử vô hạn.
3. Nếu buộc loại bỏ khóa cũ ngay, áp dụng thu hồi/cấp lại token có kế hoạch và thông báo ảnh hưởng Client.

Quản lý key ở KMS/secret manager, phân quyền tối thiểu, có quy trình ứng phó lộ key. **Không lưu key HMAC cùng bảng token** hoặc in vào log truy vấn.

## 5. Thiết kế schema SQL: ví dụ PostgreSQL

DDL dưới đây nhằm minh họa các khái niệm, **không phải schema production hoàn chỉnh hoặc yêu cầu chuẩn OAuth**:

~~~sql
CREATE TABLE oauth_access_tokens (
    id                  UUID PRIMARY KEY,
    issuer_id           TEXT NOT NULL,
    tenant_id           TEXT NOT NULL,
    client_id           TEXT NOT NULL,
    subject_id          TEXT,
    grant_type          TEXT NOT NULL,
    grant_id            TEXT,

    lookup_key_version  SMALLINT NOT NULL,
    lookup_digest       BYTEA NOT NULL,

    scope_text          TEXT NOT NULL DEFAULT '',
    audience_id         TEXT NOT NULL,
    issued_at           TIMESTAMPTZ NOT NULL,
    not_before          TIMESTAMPTZ,
    expires_at          TIMESTAMPTZ NOT NULL,
    revoked_at          TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT uq_token_lookup
        UNIQUE (lookup_key_version, lookup_digest),
    CONSTRAINT ck_lifetime
        CHECK (expires_at > issued_at),
    CONSTRAINT ck_digest_length
        CHECK (octet_length(lookup_digest) = 32)
);

CREATE INDEX idx_token_expiry
    ON oauth_access_tokens(expires_at);

CREATE INDEX idx_token_client
    ON oauth_access_tokens(issuer_id, client_id, expires_at);

CREATE INDEX idx_token_grant
    ON oauth_access_tokens(issuer_id, grant_id)
    WHERE grant_id IS NOT NULL;
~~~

Giải thích:

- `lookup_digest` là **HMAC SHA-256 32 byte**, không phải token rõ.
- `id` là UUID nội bộ; **không dùng làm Bearer credential**.
- `tenant_id` là ví dụ cách tách dữ liệu; cách thực thi isolation tùy thiết kế AS.
- `scope_text` chứa scope do AS cấp. Có thể chuẩn hóa thành bảng liên kết khi cần.
- `audience_id` giả định **một resource/token**. Nếu hỗ trợ nhiều audience, mở rộng schema và bỏ mâu thuẫn giữa các nguồn dữ liệu.
- `revoked_at` cho biết thu hồi trước hạn; token hết hạn vẫn phải bị chặn **dù row chưa được cleanup**.
- Index phục vụ các đường truy vấn khác nhau; không tạo quá nhiều index nếu làm giảm hiệu năng ghi.

### 5.1. Index theo workload

| Loại thao tác | Truy vấn hay gặp | Index thích hợp |
|---|---|---|
| Introspection | Lookup theo digest token | Unique `(lookup_key_version, lookup_digest)`. |
| Dọn token hết hạn | Quét `expires_at` cũ | Index `expires_at` hoặc partition theo thời gian. |
| Thu hồi theo grant | Lọc `issuer_id, grant_id` | Index theo grant/issuer. |
| Audit theo Client | Lọc Client trong khoảng thời gian | Index Client + thời gian, chỉ khi thực sự cần. |
| Tách tenant/shard | Tra cứu trong miền tenant/issuer | Partition hoặc composite key theo threat model. |

Khi dữ liệu nhiều audience, một bảng phụ có thể là:

~~~sql
CREATE TABLE oauth_token_audiences (
    token_id     UUID NOT NULL REFERENCES oauth_access_tokens(id),
    audience_id  TEXT NOT NULL,
    PRIMARY KEY (token_id, audience_id)
);
~~~

Nếu dùng bảng này, phải điều chỉnh mô hình `audience_id` cũ; không tạo hai nguồn sự thật. Ghi token và audiences trong **cùng transaction** để tránh record active thiếu ràng buộc API.

## 6. Cấp token phải nhất quán với database

### 6.1. Luồng cấp token

~~~mermaid
flowchart TD
    A["Client hoàn tất grant OAuth hợp lệ"] --> B["AS xác thực và duyệt scope/audience"]
    B --> C["CSPRNG sinh raw opaque token"]
    C --> D["Tính HMAC lookup key"]
    D --> E["BEGIN transaction, INSERT token record"]
    E --> F{"COMMIT thành công?"}
    F -->|"Không"| G["Không trả access token<br/>Xử lý lỗi cấp token"]
    F -->|"Có"| H["Trả access_token, token_type, expires_in"]
    H --> I["RS có thể introspect token đã được ghi"]
~~~

Việc ghi record phải thành công trước khi AS trả token. Nếu token được trả trước COMMIT, RS có thể hỏi AS và bị báo inactive hoặc lỗi dù Client vừa nhận token hợp lệ.

### 6.2. Mã giả cấp token

~~~text
issueOpaqueToken(grant):
    verifyGrantAndClient(grant)
    scopes = authorizeScopes(grant)
    audiences = authorizeResources(grant)

    issuedAt = trustedClock.now()
    expiresAt = calculateExpiration(grant, issuedAt)

    for attempt in boundedAttempts:
        rawToken = "opq_" + Base64URL(CSPRNG.randomBytes(32))
        digest = HMAC_SHA256(
            activeLookupKey,
            "oauth2:access-token:v1:" || rawToken
        )

        try:
            BEGIN TRANSACTION
            INSERT token_record(
                lookup_key_version = activeKeyVersion,
                lookup_digest = digest,
                client_id = grant.clientId,
                subject_id = grant.subjectIfAny,
                scope = scopes,
                audience = audiences,
                issued_at = issuedAt,
                expires_at = expiresAt,
                revoked_at = NULL
            )
            COMMIT
            return {
                access_token: rawToken,
                token_type: "Bearer",
                expires_in: secondsUntil(expiresAt)
            }

        catch unique_lookup_collision:
            ROLLBACK
            continue

        catch database_error:
            ROLLBACK if possible
            failWithoutReturningToken()

    failIssuance()
~~~

Đây là **mã giả**, không phải code chạy trực tiếp. Một transaction timeout có thể có kết quả **không rõ COMMIT đã hoàn tất hay chưa**: cần thiết kế idempotency, audit và xử lý chính xác, không tự trả token chưa biết đã persist được.

**Response bị mất sau COMMIT:** có thể có một token active trong DB mà Client không nhận. Điều đó không tự tạo lỗ hổng nếu token khó đoán và thời hạn ngắn, nhưng cần retention/cleanup. Không giả định retry làm token cũ tự bị thu hồi.

### 6.3. Token endpoint response

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_6xrNV1MZp7wRfS4FtzqY2R9Vw8TBk3QPhv7yF1LDpa4",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "orders:read"
}
~~~

`expires_in` là thời lượng tính bằng giây. Trong hệ thống thật, AS phải bảo đảm giá trị còn lại phản ánh thời gian trôi kể từ lúc cấp/ghi cho đến lúc trả response.

## 7. Introspection tra database như thế nào?

Resource Server thường gửi theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662):

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credentials-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_6xrNV1MZp7wRfS4FtzqY2R9Vw8TBk3QPhv7yF1LDpa4&token_type_hint=access_token
~~~

`token` là tham số bắt buộc, phải được form-encode đúng. `token_type_hint` tùy chọn, **không chứng minh token loại access token**. RS phải được AS xác thực/ủy quyền, dùng TLS và URL AS cấu hình tin cậy. **Không trao credential introspection của RS cho Client**.

Một query theo unique index:

~~~sql
SELECT id, issuer_id, tenant_id, client_id, subject_id,
       scope_text, audience_id, issued_at, not_before,
       expires_at, revoked_at, grant_id
FROM oauth_access_tokens
WHERE lookup_key_version = $1
  AND lookup_digest = $2
LIMIT 1;
~~~

AS tính `$2` từ raw token, bind tham số vào query; **không nối chuỗi SQL từ input Client**. Nếu nhiều issuer/tenant, việc chọn namespace/key/shard phải đến từ cấu hình tin cậy, không từ chuỗi tự khai trong request.

### 7.1. Phân biệt row tồn tại và token đang hoạt động

| Điều kiện sau tra cứu | Kết quả logic |
|---|---|
| Không có record | Inactive theo chính sách AS nếu tra cứu thành công. |
| `revoked_at` khác null | Inactive. |
| `now >= expires_at` | Inactive, dù record chưa bị xóa. |
| `not_before` có và `now < not_before` | Chưa có hiệu lực theo chính sách. |
| Grant/session/client bị AS vô hiệu theo policy liên quan | Có thể inactive dù row token chưa đổi. |
| RS caller không được xem token này | AS có thể trả inactive để tránh lộ metadata. |
| Token còn hạn, chưa thu hồi, chính sách khác đạt | Có thể active và trả metadata được phép. |
| DB timeout/không kết nối được | **Không xác minh được**, không phải một kết luận inactive. |

### 7.2. Mã giả xử lý introspection

~~~text
introspect(token, authenticatedRS):
    requireAuthorizedIntrospectionCaller(authenticatedRS)
    validateTokenInputLengthAndEncoding(token)

    for version in configuredBoundedLookupKeyVersions:
        digest = HMAC(keyForVersion, domain || token)
        record = findByLookupKey(version, digest)
        if record exists: break

    if record missing: return {active: false}
    if not mayDiscloseToCaller(record, authenticatedRS):
        return {active: false}

    now = trustedClock.now()
    if record.revokedAt exists: return {active: false}
    if now >= record.expiresAt: return {active: false}
    if record.notBefore exists and now < record.notBefore:
        return {active: false}
    if grantOrSessionInvalidated(record):
        return {active: false}

    return {
        active: true,
        client_id: record.clientId,
        sub: record.subjectIfPermitted,
        scope: record.scopeIfPermitted,
        aud: record.audienceIfPermitted,
        iat: toUnixSeconds(record.issuedAt),
        exp: toUnixSeconds(record.expiresAt)
    }
~~~

Đoạn mã giả định truy vấn DB hoạt động. **Nếu DB lỗi, không được bắt lỗi rồi trả `active:false` như một kết luận có thẩm quyền**, và càng không tự trả `active:true`.

### 7.3. Response mẫu

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600,
  "token_type": "Bearer"
}
~~~

Các trường ngoài `active` là metadata tùy chọn trong RFC 7662. Khi token inactive, hết hạn, bị thu hồi hoặc AS không được phép tiết lộ, response thường là:

~~~json
{"active": false}
~~~

**HTTP 200 kèm `active:false` là kết luận token không hoạt động; HTTP 5xx/timeout là lỗi xác minh**, không được đánh đồng.

## 8. Resource Server không được ủy thác mọi quyết định cho database

Sau khi nhận `active:true`, RS vẫn cần tự kiểm tra:

| Bước | Câu hỏi | Nếu không đạt |
|---|---|---|
| **Audience** | Token có dành cho RS hiện tại không? | Thường 401 invalid_token. |
| **Scope** | Token có scope endpoint cần không? | Thường 403 insufficient_scope. |
| **Thời hạn** | Metadata còn hiệu lực, `exp` chưa qua? | Từ chối token. |
| **Bên gửi** | Token mTLS/DPoP-bound có proof phù hợp không? | Từ chối khi không thỏa. |
| **Quyền dữ liệu** | Chủ thể được phép thao tác object/tenant này không? | 403/404 theo policy nghiệp vụ. |

Không được coi `active:true` là “được quyền đọc mọi dữ liệu”. Nếu trường `scope` hoặc `aud` không được trả nhưng endpoint bắt buộc kiểm tra, RS phải có ràng buộc tin cậy riêng đã được thiết kế hoặc từ chối.

**Không tự thêm quyền từ `client_id` hoặc `scope` do Client gửi trong header tùy ý.** Cả database và introspection chỉ có ý nghĩa nếu các ranh giới tin cậy AS–RS được bảo vệ.

## 9. Thu hồi token bằng database và tránh race condition

### 9.1. Thu hồi một token

Nếu AS hỗ trợ [RFC 7009 — Token Revocation](https://www.rfc-editor.org/rfc/rfc7009), Client hoặc thành phần được phép có thể yêu cầu thu hồi. Một cách thực hiện là ghi `revoked_at` trong token store:

~~~sql
UPDATE oauth_access_tokens
SET revoked_at = CURRENT_TIMESTAMP
WHERE lookup_key_version = $1
  AND lookup_digest = $2
  AND revoked_at IS NULL;
~~~

Thao tác này có tính **idempotent về trạng thái**: nếu token đã bị thu hồi, việc yêu cầu lần nữa không làm nó hoạt động lại. AS vẫn phải xác thực và ủy quyền **caller của revocation endpoint** trước khi thực hiện update.

**Kết quả revocation endpoint HTTP 200 không chứng minh tất cả Resource Server đã biết thu hồi tức thì**. Một RS có thể đang cache introspection `active:true`; AS replica cũng có thể chậm nhận bản cập nhật.

### 9.2. Thu hồi theo grant hoặc phiên

Khi người dùng đăng xuất hoặc phát hiện Client credential bị xâm nhập, có thể phải vô hiệu hóa hàng loạt token liên quan:

~~~sql
UPDATE oauth_access_tokens
SET revoked_at = CURRENT_TIMESTAMP
WHERE issuer_id = $1
  AND grant_id = $2
  AND revoked_at IS NULL;
~~~

Mẫu này chỉ phù hợp khi AS có `grant_id` và cần cập nhật từng record. Với hàng triệu token, UPDATE quá lớn có thể ảnh hưởng hiệu năng. Một phương án khác là quản lý **trạng thái grant/session cấp cao** và để introspection kiểm tra trạng thái đó.

Ví dụ mô hình generation:

~~~text
Grant:
    id = grant-42
    currentGeneration = 8
    revoked = false

Token:
    grantId = grant-42
    issuedGeneration = 7

Token active only if:
    issuedGeneration == currentGeneration
    AND grant.revoked == false
    AND token.revokedAt == null
    AND token.expiresAt > now
~~~

Nếu AS tăng generation trong một transaction nhất quán, token thuộc generation cũ sẽ bị từ chối **khi lần xác minh mới đọc được trạng thái cập nhật**. Cache/replica vẫn có thể gây trễ, nên đây không phải cam kết thu hồi tức thì.

### 9.3. Race condition cấp mới trong khi thu hồi

Một lỗi cần kiểm thử:

~~~text
T1: Revocation kiểm tra tất cả token grant-42 hiện tại.
T2: Issuance kiểm tra grant-42 chưa bị thu hồi.
T1: Thu hồi các token đã tìm thấy.
T2: INSERT một token mới sau khi T1 hoàn tất.
=> Có một token active phát sinh ngoài ý định thu hồi.
~~~

Các biện pháp tùy database/kiến trúc:

- Transaction và mức isolation phù hợp;
- Lock/version trên record grant;
- Cập nhật trạng thái grant trước, bắt buộc issuance kiểm tra generation khi commit;
- Event/sự kiện thu hồi idempotent;
- Kiểm thử race dưới tải thực và khi transaction bị retry.

Chỉ kiểm tra trạng thái grant **một lần trước khi sinh token** có thể không đủ nếu trạng thái thay đổi trong khi cấp.

### 9.4. Transactional outbox cho cache invalidation

Khi AS muốn phát thông báo thu hồi tới các RS/gateway, có thể ghi sự kiện vào **outbox cùng transaction**:

~~~text
BEGIN TRANSACTION
    UPDATE token SET revoked_at = NOW()
    INSERT outbox_event(type='TOKEN_REVOKED', token_internal_id=...)
COMMIT

Event publisher đọc outbox, gửi sự kiện.
Consumer xác minh event, invalidates cache, checkpoint.
~~~

Outbox giảm nguy cơ **database đã thu hồi nhưng hệ thống quên ghi ý định gửi sự kiện**. Tuy vậy, publisher có thể chậm, event có thể trùng hoặc bị mất trong đường truyền trước khi retry. Cần consumer idempotent, retry, giới hạn delay và TTL fallback.

**Không gửi raw Bearer token vào event, queue hoặc dashboard vận hành.** Dùng ID nội bộ hoặc định danh cache invalidation được bảo vệ mà không thể trình như access token.

## 10. Expiration, cleanup và retention

### 10.1. Token hết hạn vẫn có thể nằm trong database

Một token có thể đã hết hạn nhưng record vẫn còn phục vụ audit hoặc cleanup định kỳ:

~~~text
issued_at  = 10:00:00
expires_at = 10:10:00
revoked_at = null
now        = 10:15:00

=> Inactive vì hết hạn, dù revoked_at vẫn null và row còn tồn tại.
~~~

**Không đợi job dọn row mới từ chối token expired.** Điều kiện thời hạn phải được đánh giá tại introspection và ở RS khi có `exp`.

### 10.2. Dọn dữ liệu theo batch

Một ví dụ PostgreSQL có giới hạn số record xóa:

~~~sql
DELETE FROM oauth_access_tokens
WHERE id IN (
    SELECT id
    FROM oauth_access_tokens
    WHERE expires_at < CURRENT_TIMESTAMP - INTERVAL '7 days'
    ORDER BY expires_at
    LIMIT 1000
);
~~~

**7 ngày** và **1000 record** chỉ là tham số minh họa. Retention phải tính đến policy audit, điều tra sự cố, yêu cầu bảo vệ dữ liệu và cấu trúc liên kết (bảng audiences, outbox, grant, audit log).

Với bảng rất lớn, partition theo thời gian có thể giảm chi phí cleanup, nhưng cần đánh giá việc token còn hạn nằm qua boundary, index unique theo digest và cách đọc/ghi của từng partition.

### 10.3. Backup cũng nằm trong vòng đời dữ liệu

Xóa record ở primary không đồng nghĩa thông tin đó đã hết trong snapshot/backup. Backup phải được mã hóa, phân quyền, có retention và xóa theo chính sách. Metadata như subject, client, scope, tenant và lịch sử truy cập cũng có thể nhạy cảm dù raw token không được lưu.

## 11. Database token store khác introspection cache

**Token database** là nguồn trạng thái bền vững tại AS trong mô hình này. **Introspection cache** là bản sao tạm thời để giảm độ trễ và tải truy vấn, có thể tồn tại tại AS, RS hoặc API gateway.

| Tiêu chí | Database token store | Introspection cache |
|---|---|---|
| Dữ liệu | Lookup digest, metadata, revoked, expiry, grant. | `active`, scope/aud/exp đã xác minh theo ngữ cảnh. |
| Nhiệm vụ | Phục vụ cấp token, tra cứu, thu hồi, audit. | Giảm số lượt hỏi AS/DB. |
| Độ bền | Có persistence, backup/replication theo thiết kế. | Thường có TTL ngắn, có thể mất và nạp lại. |
| Sau thu hồi | Bản ghi phản ánh thay đổi khi commit/đồng bộ. | Có thể còn `active:true` trước TTL/invalidation. |
| Sau sự cố | Cần phục hồi nguồn có thẩm quyền. | Chỉ được dùng kết quả còn hạn trong chính sách. |

### 11.1. TTL cache tạo cửa sổ chấp nhận token đã thu hồi

Giả sử:

| Thời điểm | Token store | RS cache |
|---|---|---|
| 10:00:00 | Token active. | Introspect, cache `active:true` trong 30 giây. |
| 10:00:05 | AS commit `revoked_at`. | Chưa nhận biết. |
| 10:00:10 | Tra cứu mới ở primary sẽ thấy inactive. | Có thể vẫn chấp nhận token theo cache còn hạn. |
| 10:00:30 | Token inactive. | Cache hết hạn; RS hỏi lại, nhận `active:false`. |

Cửa sổ chấp nhận có thể gần **25 giây sau thu hồi**, chưa tính replica hoặc gateway cache khác.

### 11.2. Giới hạn TTL bằng expiration

Nếu introspection trả `exp`:

~~~text
remainingLifetime = max(0, exp - currentTimeSeconds)
positiveCacheTTL = min(configuredMaximumTTL, remainingLifetime)
~~~

Ngoài `exp`, cache phải có:

- TTL hữu hạn ngay cả khi AS không cung cấp `exp`.
- Phân tách theo AS/issuer, caller RS, tenant và ngữ cảnh quyền tra cứu khi metadata có thể khác nhau.
- Không tái sử dụng quyết định `allow=true` từ policy cũ khi scope endpoint hoặc quyền nghiệp vụ thay đổi.
- Negative-cache `active:false` chỉ nếu đã nhận phản hồi có thẩm quyền, với TTL phù hợp; **không biến timeout/HTTP 5xx thành inactive**.
- Không cho phép cache quá hạn vô thời hạn khi AS hoặc database lỗi.
- Tránh raw Bearer token trong cache key bị log/metrics hoặc lộ cho các hệ thống không được phép.

**Caching tại AS** cũng cần kiểm soát: nếu AS cache record active, revocation vừa commit ở DB chưa chắc được mọi instance AS phản ánh ngay. SLO thu hồi phải xét cả cache AS và RS.

## 12. Nhất quán khi có replica, sharding và nhiều vùng

### 12.1. Replica chưa đồng bộ có thể trả trạng thái cũ

~~~mermaid
flowchart LR
    Rev["AS nhận lệnh thu hồi"] -->|"UPDATE revoked_at"| Primary["Database Primary"]
    Primary -->|"Replication lag"| Replica["Read Replica"]
    Inspect["AS introspection"] -->|"SELECT token"| Replica
    Replica -->|"Có thể thấy record cũ"| Inspect
    Inspect -->|"Metadata phản ánh dữ liệu cũ"| RS["Resource Server"]
~~~

Các tình huống rủi ro:

- **Vừa phát token:** INSERT đã COMMIT ở primary, nhưng introspection trên replica chưa thấy row → có thể trả `active:false` nhầm cho token mới.
- **Vừa thu hồi:** UPDATE đã COMMIT, replica vẫn thấy `revoked_at=NULL` → có thể trả `active:true` cũ.
- **Thay quyền/grant:** chính sách cấp quyền đã đổi nhưng metadata đọc từ replica chưa đổi → RS chấp nhận quyền cũ.

Nếu hệ thống yêu cầu read-after-write hoặc revocation mạnh, cần thiết kế đường đọc nhất quán: primary read, consistency token/version, routing phù hợp hoặc cơ chế đồng bộ/invalidating có đo kiểm. **Tăng số replica không tự tạo consistency.**

### 12.2. Fail closed khi DB không khả dụng

Khi AS không tra cứu được record do timeout, hết connection, lỗi khóa HMAC, phân quyền DB hoặc replica không khả dụng:

- Không trả `active:true` dựa trên suy đoán.
- Không trả `active:false` như một **kết luận introspection hoàn tất** nếu thực tế AS chưa truy vấn được (trừ một chính sách cụ thể có bằng chứng khác).
- Trả lỗi phụ thuộc phù hợp cho RS; RS không cấp quyền nếu không có cache đã xác minh còn hạn.
- Ghi mã lỗi vận hành, latency và request ID **không log token thô**.

~~~mermaid
flowchart TD
    A["RS cần xác minh opaque token"] --> B{"Cache đã xác minh còn hạn?"}
    B -->|"Có"| C["Metadata được phép dùng trong TTL"]
    B -->|"Không"| D["Gọi AS introspection"]
    D --> E{"Có kết quả tin cậy?"}
    E -->|"Không: AS hoặc DB lỗi"| F["Không cấp quyền<br/>Lỗi phụ thuộc, ví dụ 503"]
    E -->|"Có"| G{"active === true?"}
    G -->|"Không"| H["401 invalid_token"]
    G -->|"Có"| C
    C --> I{"aud, scope, expiry, quyền dữ liệu đạt?"}
    I -->|"Không"| J["401/403/404 theo nguyên nhân"]
    I -->|"Có"| K["Xử lý request"]
~~~

**Fail closed** nghĩa không cấp quyền khi thiếu bằng chứng tin cậy; không phải mọi lỗi đều biến thành 401. Một HTTP **503** thường chính xác hơn cho lỗi AS/DB không xác minh được so với `invalid_token`.

### 12.3. Sharding và phân vùng

| Chiến lược | Lợi ích | Nguy cơ |
|---|---|---|
| Theo issuer/tenant | Tách miền dữ liệu và quyền. | Query sai tenant hoặc định tuyến từ input không tin cậy. |
| Theo digest/shard key | Phân tán tải lookup đồng đều. | Rebalancing, đồng bộ khóa và consistency. |
| Theo thời gian | Thuận tiện retention/cleanup. | Token còn hạn qua boundary, khó bảo vệ unique digest toàn bảng. |
| Theo region | Giảm latency địa lý. | Lag thu hồi, phục hồi đa vùng và quyền qua biên dữ liệu. |

Không để Client quyết định shard/issuer từ một URL introspection tùy ý. Routing phải dựa trên cấu hình tin cậy ở AS, đồng thời đảm bảo token vừa cấp có thể tra cứu ngay theo SLA.

## 13. Tối ưu throughput và chống quá tải

Giả sử hệ thống có **20.000 API request/giây**. Nếu mỗi request đều gửi introspection, AS có thể chịu số truy vấn tương đương và database trở thành điểm nghẽn dù có index duy nhất trên digest.

Cần thiết kế dựa vào:

1. **Kích thước TTL** từ yêu cầu thu hồi, không chỉ hiệu năng.
2. **Cache hit ratio** và số token/Client hoạt động đồng thời.
3. **Single-flight** khi nhiều request đồng thời dùng một token/cùng RS context; giảm truy vấn trùng.
4. **Connection pool**, timeout hữu hạn, giới hạn request concurrency.
5. **Retry/backoff/jitter** có giới hạn khi AS/DB quá tải, không gây bão retry.
6. **Circuit breaker** để bảo vệ RS/AS; breaker mở không có nghĩa token hợp lệ.
7. **Rate limit** introspection và bảo vệ khỏi brute-force token lookup.
8. **Batch cleanup** và tránh VACUUM/index pressure lớn trên đường nóng.
9. **Read/write SLO** bao gồm latency p95/p99 và độ trễ replication.
10. **Không biến việc giới hạn tải thành bỏ qua kiểm tra token**.

Khi một RS cache `active:true` và scope/audience cho cùng một token, AS giảm tải, nhưng **cửa sổ nhìn thấy revocation kéo dài**. Phải xác định rõ giới hạn này trước khi triển khai.

## 14. Bảo mật database và quản lý khóa

### 14.1. Quyền tối thiểu cho từng service

| Thành phần | Quyền DB phù hợp | Không nên có |
|---|---|---|
| Token issuer | INSERT và thao tác cần thiết theo giao dịch cấp token. | Đọc dữ liệu mọi tenant không phục vụ cấp token. |
| Introspection worker | SELECT theo lookup digest, đọc metadata được phép. | Sửa scope/issuer/revocation tùy ý. |
| Revocation worker | UPDATE trạng thái, outbox/audit theo chính sách. | Cấp token mới hoặc thay metadata cấp quyền ngoài luồng. |
| Cleanup job | Xóa/anonymize token hết hạn theo retention. | Truy cập khóa HMAC hoặc phát hành token. |
| Analytics | Thống kê đã giảm nhạy cảm. | Truy cập raw Bearer token hoặc log request nhạy cảm. |

Hệ thống có thể gộp process nhưng nên tách role, secret, permission và audit ở nơi có khả năng. Kiểm soát cả tài khoản người quản trị, backup/restore operator và quyền sử dụng khóa HMAC.

### 14.2. Các lớp phòng vệ cần có

- **CSPRNG** cho token handle; không dùng ID tuần tự/timestamp làm Bearer token.
- **HMAC digest hoặc digest mật mã** thay plaintext access token trong bảng.
- **TLS** cho AS ↔ DB và AS ↔ RS introspection, xác minh chứng chỉ.
- **Encryption at rest** cho DB, backup, snapshots, ổ đĩa.
- **KMS/secret manager** cho khóa HMAC, kiểm soát phiên bản và audit.
- **Parameterized SQL**, giới hạn độ dài token đầu vào và kích thước response.
- **Redaction** cho `Authorization`, request body ở token/introspection/revocation endpoint và SQL parameters.
- **Tách issuer/tenant**, quyền DB và application-level authorization.
- **Monitoring** query chậm, số token issued, revoke, fail introspection, lỗi replica, thay khóa và truy cập đặc quyền.
- **Retention** cho metadata, audit và backup, tránh giữ PII vô thời hạn.

### 14.3. Phục hồi từ backup có thể làm sống lại token revoked

Một tình huống đặc biệt nguy hiểm:

~~~text
10:00  Snapshot database chứa token active.
10:05  AS commit revocation của token.
10:10  DB hỏng; hệ thống restore từ snapshot 10:00.
10:11  Nếu không replay revocation, bản ghi restored lại trông active.
~~~

Khi khôi phục, cần xét **WAL/PITR**, lịch sử thu hồi và các thay đổi session/grant phát sinh sau snapshot; nếu không thể khôi phục chính xác, phải có chính sách **invalidation an toàn** cho những token có thể bị ảnh hưởng. Không chỉ kiểm thử “database chạy được sau restore” mà phải kiểm thử **token đã revoked không trở lại active**.

Đây là lý do backup, DR và key management thuộc phạm vi **token security**, không chỉ availability.

## 15. Refresh token store và JWT khác thế nào?

### 15.1. Refresh token cần thêm trạng thái

Refresh token có thể tạo access token mới. Vì vậy token store cho refresh thường cần:

- `token_family_id` và quan hệ rotation khi dùng refresh token rotation.
- `used_at`, `replaced_by`, `revoked_at` hoặc trạng thái tương đương.
- Cơ chế phát hiện **reuse/replay**, có thể vô hiệu hóa token family theo chính sách.
- Absolute lifetime và inactivity timeout.
- Binding với Client/chủ thể/grant, scope được phép cấp tiếp.
- Sender constraint nếu AS hỗ trợ và chính sách yêu cầu.

**Không coi refresh token và access token có cùng vòng đời**. Theo RFC 6749, client credentials grant **SHOULD NOT** trả refresh token; confidential client thường xin access token mới bằng Client authentication.

### 15.2. JWT có thể xác minh cục bộ nhưng vẫn cần state

Một JWT access token đã ký có thể được RS kiểm tra chữ ký/issuer/audience/expiration và claim theo profile mà không truy DB mỗi request. Tuy nhiên, nếu cần thu hồi trước `exp`, hệ thống có thể duy trì:

- Denylist theo `iss` + `jti`;
- Version/generation của session/grant;
- Token introspection cho JWT khi AS hỗ trợ;
- Sự kiện thu hồi và cache trạng thái.

**JWT không có nghĩa không cần database trong mọi trường hợp**, và opaque token không bắt buộc phải dùng một database quan hệ. Điều khác biệt là **mô hình token validation**.

| Vấn đề | Opaque token + DB-backed introspection | JWT access token xác minh cục bộ |
|---|---|---|
| Bằng chứng hiệu lực | AS tra cứu trạng thái và trả `active`. | RS kiểm tra chữ ký, claim và các ràng buộc tin cậy. |
| Thu hồi sớm | AS cập nhật state, RS thấy sau lần xác minh/cache. | Cần trạng thái bổ sung nếu chưa hết hạn. |
| Tải request | Phụ thuộc AS/DB trừ khi dùng cache. | Có thể tránh truy vấn trạng thái online khi policy cho phép. |
| Quyền nghiệp vụ | RS vẫn phải kiểm tra scope/audience/đối tượng. | RS vẫn phải kiểm tra scope/audience/đối tượng. |

## 16. Case study: token store cho orders-api

**Bối cảnh:** shopping-web được AS `auth.example.test` cấp opaque token 10 phút để đọc orders-api. AS lưu PostgreSQL primary + read replica, RS dùng introspection cache TTL tối đa 5 giây. Đây là thiết kế **minh họa**, không phải cấu hình chuẩn.

### Cấp và dùng token

1. AS xác thực grant và tính `scope=orders:read`, `audience=orders-api`.
2. CSPRNG sinh 32 byte ngẫu nhiên; AS tính HMAC lookup digest có key version.
3. AS INSERT metadata với `expires_at`, `revoked_at=NULL` trong transaction.
4. COMMIT thành công, AS mới trả opaque token và `expires_in`.
5. shopping-web gửi Bearer token tới orders-api.
6. orders-api introspect với AS; AS tra lookup digest, hạn và revocation.
7. RS kiểm tra active, scope, audience, phân quyền đơn hàng cụ thể.
8. Khi thu hồi, AS update database và gửi invalidation (nếu hệ thống triển khai).
9. Khi AS/DB lỗi, RS không cấp quyền nếu không có cache tin cậy còn hạn.

### Dòng thời gian

| Thời điểm | AS/DB | RS |
|---|---|---|
| 10:00:00 | Token được persist, hạn tới 10:10:00. | Chưa cache. |
| 10:00:01 | Token active. | Introspect, cache active trong 5 giây. |
| 10:00:03 | AS thu hồi token. | RS có thể còn dữ liệu cache active. |
| 10:00:04 | Một RS nhận event invalidation. | Xóa cache, introspect lại và chặn. |
| 10:00:06 | AS trả inactive. | RS không nhận event nhưng cache hết hạn nên chặn khi truy vấn lại. |
| 10:10:00 | Token expired ngay cả khi chưa revoked. | Không chấp nhận theo thời hạn. |

Nếu yêu cầu “mọi RS chặn trong tối đa 10 giây” thì ngoài TTL cần đo **replica lag, AS cache, event delivery, gateway cache, RS cache và các request đã được cho phép trước khi thu hồi**. Không cam kết chỉ dựa vào một cấu hình TTL.

## 17. Ma trận kiểm thử bắt buộc

| Tình huống | Kết quả mong đợi |
|---|---|
| INSERT/COMMIT thành công | Client nhận token; AS tra cứu thấy record, trả introspection phù hợp. |
| DB lỗi trước COMMIT | AS không trả token như cấp thành công. |
| COMMIT thành công nhưng HTTP response mất | Token không bị lộ qua log; cleanup theo TTL; retry issuance không mở quyền ngoài ý định. |
| Unique digest collision | Không ghi đè record; sinh lại token với số lần thử hữu hạn. |
| Token không tồn tại hoặc sai một ký tự | Khi tra cứu thành công, trả inactive. |
| DB timeout khi introspect | Không tự coi token inactive; báo lỗi xác minh/phụ thuộc. |
| Record còn tồn tại nhưng expired | Trả inactive; không chờ cleanup. |
| Record revoked trước hạn | Trả inactive khi đọc được trạng thái mới. |
| Thu hồi grant đồng thời cấp token | Không để token mới active ngoài ý định; kiểm soát transaction/version. |
| RS sai audience | Từ chối dù token active và có scope có vẻ phù hợp. |
| RS thiếu scope | 403 insufficient_scope theo chính sách. |
| Scope/audience đúng nhưng sai tenant/object | 403/404 theo quyền nghiệp vụ. |
| AS trả `active:true`, RS không có credential introspection hợp lệ | AS từ chối caller; RS không cấp quyền bằng metadata không đáng tin. |
| RS cache active còn TTL sau revoke | Rủi ro được giới hạn theo SLO; xóa cache/invalidation khi có. |
| Cache hết hạn và AS lỗi | Fail closed, lỗi phụ thuộc như 503. |
| Token mới issue nhưng read replica chưa thấy | Đường introspection đáp ứng yêu cầu read-after-write. |
| Replica cũ sau revocation | Không vượt SLO thu hồi; cần primary/consistency routing thích hợp. |
| Xoay khóa HMAC khi token cũ còn hạn | Có kế hoạch lookup key version hoặc reissue/revoke. |
| Restore backup trước thời điểm thu hồi | Không làm sống lại token đã thu hồi. |
| Dọn token hết hạn cùng lúc introspection | Không cho expired token active, không xóa token còn hạn. |
| SQL/log/trace/backup bị truy cập | Không có raw token ở những nơi không được phép; metadata được phân quyền. |
| Client trình internal record ID thay opaque token | Không được chấp nhận như credential. |
| Gửi `X-Scope` hoặc `X-Client-Id` tự khai | RS không coi là bằng chứng cấp quyền. |

## 18. Những hiểu nhầm thường gặp

| Hiểu nhầm | Cách hiểu đúng |
|---|---|
| “Opaque token là ID tự tăng của DB.” | Handle Bearer phải **khó đoán**, có entropy phù hợp. |
| “Chỉ cần row tồn tại là token active.” | Còn phải kiểm tra expiry, revocation, grant và policy. |
| “Lưu token rõ cũng an toàn vì DB có mật khẩu.” | DB/backup/log có thể lộ; nên giảm rủi ro bằng digest và phân quyền. |
| “HMAC giúp token không thể bị replay.” | HMAC chỉ bảo vệ cách tra cứu/lưu; raw Bearer token bị lộ vẫn có thể dùng. |
| “Đổi HMAC key có thể rehash các digest cũ.” | Không thể lấy digest mới chỉ từ digest cũ mà không có raw token. |
| “COMMIT ở primary nghĩa là mọi replica đều thấy.” | Cần consistency và kiểm thử read-after-write. |
| “Thu hồi ở DB tức thì được mọi RS biết.” | Cache/replica/event có thể chậm nhận biết. |
| “AS timeout thì trả `active:false` cho tiện.” | Timeout là **không xác minh được**, không phải kết luận có thẩm quyền. |
| “Dọn row expired là cơ chế expiration.” | Phải kiểm tra `expires_at` ở lúc xác minh. |
| “Lưu digest thì metadata không còn nhạy cảm.” | Subject, scope, tenant và audit vẫn cần bảo vệ. |
| “JWT chắc chắn không cần state.” | Thu hồi trước hạn có thể cần denylist/session/introspection. |
| “Refresh token giống access token.” | Vòng đời, rotation và nguy cơ replay khác nhau. |

## 19. Câu hỏi tự kiểm tra

1. Vì sao AS thường cần một nguồn trạng thái khi cấp opaque token? RS có được đọc trực tiếp DB đó không?
2. Phân biệt **raw Bearer token**, **HMAC lookup digest** và **internal ID**; giá trị nào phải được bảo vệ như credential?
3. Vì sao token sinh từ auto-increment rồi băm không tương đương token 256 bit entropy từ CSPRNG?
4. Lợi ích và giới hạn của lưu HMAC digest thay raw token là gì?
5. Nếu xoay khóa HMAC trong khi token cũ còn hạn, cần kế hoạch nào?
6. Những trường nào trong schema giúp AS kiểm tra token active, scope, audience và grant?
7. Tại sao COMMIT phải thành công trước khi AS trả token cho Client?
8. Token expired nhưng record vẫn còn: introspection nên trả gì?
9. Trường hợp nào là **inactive** và trường hợp nào là **UNVERIFIABLE** khi truy DB?
10. Thu hồi theo grant cần xử lý race condition khi đồng thời cấp token mới ra sao?
11. Vì sao transactional outbox không tự đảm bảo mọi RS nhận sự kiện lập tức?
12. Replica chậm có thể ảnh hưởng token vừa issue và vừa revoked như thế nào?
13. Với introspection cache 30 giây, AS revokes sau 5 giây: cửa sổ chấp nhận cũ còn lại bao lâu trong tình huống ví dụ?
14. Làm sao tránh phục hồi từ backup cũ khiến token đã revoked trở thành active?
15. Khi token active, vì sao vẫn phải kiểm tra scope, audience, tenant/object và sender binding nếu có?
16. Vì sao một hệ thống có lượng API request lớn phải tính cả TTL cache, connection pool và retry storm thay vì chỉ tăng số node DB?
17. So sánh trạng thái cần lưu của access token, refresh token rotation và JWT denylist.
18. Đề xuất một bộ kiểm thử end-to-end cho issue → introspect → revoke → introspect lại, gồm cả DB timeout và replica lag.

**Ghi nhớ:** **Database token store** là nguồn trạng thái do Authorization Server quản lý để nhận diện, xác minh và thu hồi **opaque access token**. Bearer token phải **khó đoán và được giữ bí mật**; một thiết kế có thể lưu **HMAC lookup digest** và metadata thay token rõ. AS phải persist thành công trước khi trả token, xác minh **expiration/revocation** khi introspect, phân quyền caller, và bảo vệ tính nhất quán giữa DB, cache và replica. Resource Server vẫn phải thực thi **active, audience, scope và quyền dữ liệu**. Một hệ thống an toàn không chỉ truy vấn nhanh mà còn phải **thu hồi đo được, fail closed khi không xác minh được và phục hồi dữ liệu mà không làm sống lại quyền đã thu hồi**.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)

