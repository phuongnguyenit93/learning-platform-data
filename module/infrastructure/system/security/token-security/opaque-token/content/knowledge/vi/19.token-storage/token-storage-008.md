# Index token trong kho lưu trữ opaque access token

**Chương:** Token storage  
**Mô-đun:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

Trong OAuth 2.0, **opaque access token** thường là một chuỗi bí mật ngẫu nhiên mà **Resource Server (RS)** không thể đọc được claims hoặc tự suy ra quyền truy cập. Để xác minh token, RS thường gửi chuỗi đó đến **Authorization Server (AS)** qua **introspection endpoint (RFC 7662)**. AS phải tìm ra bản ghi tương ứng, kiểm tra hiệu lực, thời hạn, thu hồi, audience và metadata quyền.

Vì vậy, **index token** là cơ chế **lập chỉ mục để tra cứu chính xác bản ghi token** trong kho trạng thái của AS. Nó trả lời câu hỏi *“Chuỗi opaque token này tương ứng với bản ghi nào?”* nhanh, nhất quán và không làm lộ credential. Một thiết kế phổ biến là sinh token có entropy cao, lưu **dấu tra cứu một chiều** (ví dụ HMAC-SHA-256) trong một cột có unique index và không lưu raw bearer token trong cơ sở dữ liệu.

**Index tìm thấy bản ghi không có nghĩa token được phép truy cập.** Sau khi lookup, AS vẫn phải đánh giá token còn hoạt động không; RS vẫn cần xác minh thông tin nhận được qua introspection, kiểm audience, scope, thời hạn và quyền đối với tài nguyên. Bài học đi từ mô hình dữ liệu, cách tạo index đến phát hành, introspection, thu hồi, hiệu năng, khả năng chịu lỗi, xoay khóa và kiểm thử.

## 1. Index token là gì và khác token ID như thế nào?

Giả sử AS phát hành chuỗi sau cho Client:

```text
opaque access token = opa_EXAMPLE_RANDOM_HIGH_ENTROPY_VALUE
```

Chuỗi minh họa trên **không phải token đủ entropy để sử dụng thật**. Trong production, giá trị bí mật phải được tạo bằng **cryptographically secure random number generator (CSPRNG)** với độ ngẫu nhiên phù hợp, chẳng hạn 32 byte ngẫu nhiên (256 bit) rồi mã hóa Base64URL.

Một bản ghi token ở AS có thể chứa:

| Trường dữ liệu | Mục đích |
|---|---|
| **`token_id`** | ID nội bộ của bản ghi, dùng trong quan hệ dữ liệu, audit hoặc thao tác quản trị. |
| **`lookup_tag`** | Giá trị một chiều được tạo từ **chuỗi opaque token**, dùng để tìm bản ghi bằng chỉ mục. |
| **`lookup_key_id`** | Phiên bản khóa HMAC đã tạo `lookup_tag`, phục vụ key rotation nếu dùng HMAC. |
| **`issuer_id`, `tenant_id`** | Giới hạn miền tin cậy và tránh nhầm token giữa AS/tenant khi kiến trúc có nhiều miền. |
| **`client_id`, `subject_id`** | Client được cấp token và chủ thể nếu có. |
| **`scopes`, `audiences`** | Quyền và tài nguyên được phép sử dụng token. |
| **`issued_at`, `expires_at`, `not_before`** | Các mốc thời gian hiệu lực theo chính sách AS. |
| **`revoked_at` hoặc trạng thái grant** | Thông tin phục vụ thu hồi và đánh giá `active`. |

**`token_id` không phải bản thân access token.** Nó có thể là UUID hoặc khóa chính database. **`lookup_tag` cũng không phải access token**; gửi tag thay raw token tới RS không làm nó trở thành credential Bearer được AS cấp.

### Index khác metadata của JWT

| Khía cạnh | Opaque access token | JWT access token tự chứa |
|---|---|---|
| Chuỗi Client nhận | Một giá trị bí mật không tự mô tả claims. | JWS/JWT có header và payload, thường kiểm chữ ký cục bộ được. |
| Cách AS tra cứu trạng thái | Có thể lập index một chiều từ raw token để tìm bản ghi. | Có thể không cần tra cứu mỗi request; nếu có revocation/introspection, AS có thể lưu trạng thái theo `jti` hoặc khóa khác. |
| RS xác minh trạng thái | Thường introspect tại AS hoặc truy nguồn trạng thái có thẩm quyền. | Có thể kiểm chữ ký và claims; trạng thái thu hồi riêng cần cơ chế bổ sung. |
| Ý nghĩa index | Tăng tốc **tìm bản ghi token**; không tự quyết định quyền. | Index theo `jti` là thiết kế tùy hệ thống, không phải bằng chứng JWT hợp lệ. |

Không nhầm **dấu tra cứu của opaque token** với JWT `jti` (JWT ID). `jti` không mặc nhiên là bí mật hay bằng chứng sở hữu token; nếu một JWT được introspect thì AS còn phải kiểm tính hợp lệ và chính sách của JWT trước khi tin ID.

## 2. Vị trí index trong luồng cấp và xác minh token

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant K as CSPRNG/HMAC service
    participant DB as Token Store + Index
    participant RS as Resource Server
    C->>AS: POST /token với grant hợp lệ
    AS->>AS: Xác thực Client và kiểm grant/scope/audience
    AS->>K: Sinh opaque token ngẫu nhiên
    K-->>AS: Raw token tạm thời
    AS->>K: Tạo lookup tag một chiều
    K-->>AS: key_id + lookup_tag
    AS->>DB: Commit metadata + unique index + grant state
    DB-->>AS: Commit thành công
    AS-->>C: Opaque access token (trả một lần)
    C->>RS: Authorization: Bearer opaque-token
    RS->>AS: POST /introspect (xác thực RS)
    AS->>K: Tính lookup tag từ token nhận được
    K-->>AS: Candidate tag(s)
    AS->>DB: Lookup bằng index trong miền tin cậy
    DB-->>AS: Bản ghi token hoặc not found
    AS->>AS: Kiểm thời hạn, thu hồi và quyền introspect
    AS-->>RS: active + metadata được phép
    RS->>RS: Kiểm audience, scope, quyền nghiệp vụ
    RS-->>C: Kết quả nếu được phép
```

Sơ đồ minh họa **index nằm trong AS hoặc dịch vụ lưu trạng thái được AS tin cậy**, không phải là bảng quyền Client tự được đọc. Với thiết kế thông thường, RS **không cần biết thuật toán index, khóa HMAC hoặc cấu trúc database**; RS chỉ dựa vào hợp đồng introspection.

Trong kiến trúc API Gateway, gateway có thể đóng vai bên introspect được ủy quyền, nhưng vẫn cần kiểm audience đúng route, scope và thời hạn. **Tra cứu thành công không được thay thế bước kiểm quyền.**

## 3. Vì sao không nên index trực tiếp raw bearer token?

Một cách đơn giản nhưng rủi ro là đặt unique index ngay trên cột `access_token` chứa chuỗi gốc:

```sql
-- KHÔNG KHUYẾN NGHỊ: cột index chứa raw bearer credential.
CREATE TABLE unsafe_tokens (
    access_token TEXT PRIMARY KEY,
    expires_at TIMESTAMPTZ NOT NULL
);
```

Nếu database, bản sao lưu, query log, dashboard hoặc công cụ vận hành bị lộ, kẻ tấn công có thể lấy các Bearer token **còn hạn** và thử gọi API. Việc mã hóa đĩa chỉ bảo vệ một số kịch bản; người có quyền truy vấn cơ sở dữ liệu thường vẫn thấy giá trị plaintext nếu ứng dụng lưu trực tiếp.

### Ba lựa chọn tra cứu

| Cách lưu khóa tra cứu | Ưu điểm | Hạn chế/rủi ro |
|---|---|---|
| **Raw token** | Tra cứu đơn giản. | Lộ database có thể trực tiếp làm lộ credential Bearer; không nên chọn khi không có yêu cầu rất đặc biệt và biện pháp bảo vệ tương ứng. |
| **SHA-256(token)** | Không lưu nguyên chuỗi; tính toán rẻ, index hiệu quả. | Với token yếu hoặc có thể đoán, kẻ tấn công có thể thử đoán offline; digest cũng có thể cho phép liên kết bản ghi giữa các nguồn. |
| **HMAC-SHA-256(k, token/context)** | Dấu tra cứu có khóa, tách khả năng kiểm đoán offline khi kẻ tấn công chỉ có database; hỗ trợ domain separation. | AS cần quản lý khóa HMAC an toàn và có kế hoạch key rotation; không tự giải quyết token entropy thấp. |

**Cả SHA-256 lẫn HMAC đều không thay thế CSPRNG.** Nếu token được tạo với đủ entropy (ví dụ 256 bit không thể đoán thực tế), việc tấn công brute-force vào SHA-256 digest là rất khó. HMAC là một lớp bảo vệ bổ sung hữu ích, đặc biệt với ranh giới vận hành và khả năng liên kết dữ liệu; nó **không phải điều kiện bắt buộc của RFC 6749 hoặc RFC 7662**.

### HMAC index không phải mã hóa token

`lookup_tag = HMAC(k, token)` là **giá trị tra cứu một chiều**. Khi AS chỉ giữ tag, nó **không thể khôi phục raw token từ tag** để gửi lại cho Client. Đó là đặc tính mong muốn của thiết kế token lưu theo hash/HMAC, nhưng cần được tính đến ở bước xử lý thất lạc phản hồi và key rotation.

Nếu có yêu cầu nghiệp vụ rất đặc biệt cần tái tạo nguyên token, phải thiết kế riêng cơ chế lưu được bảo vệ/mã hóa và quyền truy cập chặt chẽ; **không mặc định cần khả năng khôi phục Bearer token**.

## 4. Sinh lookup tag: entropy, byte chính xác và domain separation

Một mô hình khái niệm:

```text
secret_key = lookup_HMAC_key_v3
token_bytes = exact_bytes_of_received_opaque_token
context = length_prefixed_encode(
    "oauth-opaque-access-token-index-v1",
    trusted_issuer_id,
    trusted_tenant_id,
    "access_token"
)

lookup_tag = HMAC_SHA256(secret_key, context || token_bytes)
lookup_key_id = 3
```

Đây là **mã giả mô tả nguyên tắc**, không phải chuẩn wire format. Cần đảm bảo:

1. **Không dùng token có thể đoán được:** CSPRNG, đủ entropy, không lấy timestamp, user ID, số tăng dần hoặc `client_id` làm toàn bộ token.
2. **Giữ đúng byte của token:** không chuyển chữ hoa thành chữ thường, không tự trim phần nội dung token, không URL-decode thêm lần thứ hai và không xem mọi chuỗi Base64URL có cùng bytes là giống nhau nếu hệ thống không có quy tắc canonical.
3. **Ranh giới giải mã rõ ràng:** HTTP Bearer parser tách authentication scheme ra khỏi credential; nội dung credential còn lại được xử lý đúng theo định dạng token do AS phát hành.
4. **Domain separation:** tách access token khỏi refresh token, tenant và issuer để tránh dùng nhầm tag giữa các miền, nếu kiến trúc hỗ trợ.
5. **Serialization không mơ hồ:** thay vì ghép chuỗi bằng một ký tự `|` có thể xuất hiện trong dữ liệu, dùng encoding có độ dài/kiểu đã xác định để tránh collision ngữ cảnh.
6. **Khóa HMAC được bảo vệ:** lưu ở KMS/HSM hoặc cơ chế quản lý secret an toàn; quyền tính HMAC được cấp tối thiểu cho dịch vụ AS cần tra cứu.
7. **Đầu ra tag đủ độ dài:** ví dụ lưu toàn bộ 32 byte của HMAC-SHA-256; không dùng vài ký tự đầu làm định danh duy nhất vì tăng nguy cơ collision.

### Phân biệt tag dùng tìm kiếm và mã truy vết

Không dùng `lookup_tag` đầy đủ làm correlation ID công khai. Dù tag không phải raw bearer token, nó vẫn là **định danh ổn định có thể liên kết các sự kiện dùng cùng credential**, chứa thông tin vận hành nhạy cảm và có thể bị dùng để dò dữ liệu nếu lộ.

Hãy tạo **request ID độc lập** cho log/trace, hoặc một định danh audit nội bộ có kiểm soát; không ghi raw token, secret HMAC hoặc giá trị có thể dùng tra cứu trực tiếp khi không cần.

## 5. Schema và chỉ mục trong cơ sở dữ liệu quan hệ

Một ví dụ với PostgreSQL, dùng bảng **chỉ lưu opaque access token**. Refresh token nên có kho/schema và policy truy cập riêng vì quyền, thời hạn và nguy cơ của nó khác access token.

```sql
-- Cấu trúc minh họa, không phải schema do OAuth quy định.
CREATE TABLE oauth_access_tokens (
    token_id       UUID PRIMARY KEY,
    issuer_id      TEXT NOT NULL,
    tenant_id      TEXT NOT NULL,
    lookup_key_id  SMALLINT NOT NULL,
    lookup_tag     BYTEA NOT NULL
                   CHECK (octet_length(lookup_tag) = 32),
    client_id      TEXT NOT NULL,
    subject_id     TEXT,
    grant_id       UUID,
    scopes         TEXT[] NOT NULL,
    audiences      TEXT[] NOT NULL,
    issued_at      TIMESTAMPTZ NOT NULL,
    not_before     TIMESTAMPTZ,
    expires_at     TIMESTAMPTZ NOT NULL,
    revoked_at     TIMESTAMPTZ,
    CONSTRAINT token_valid_window
        CHECK (expires_at > issued_at),
    CONSTRAINT token_lookup_unique
        UNIQUE (issuer_id, tenant_id, lookup_key_id, lookup_tag)
);

-- Phục vụ thu hồi nhiều token cùng một grant nếu hệ thống cần.
CREATE INDEX token_grant_idx
    ON oauth_access_tokens (grant_id)
    WHERE grant_id IS NOT NULL;

-- Phục vụ job dọn dữ liệu theo thời hạn; không thay kiểm exp.
CREATE INDEX token_expiry_idx
    ON oauth_access_tokens (expires_at);
```

Trong ví dụ:

- `token_id` là định danh bản ghi, không phải bí mật access token.
- `lookup_tag` có thể là **HMAC-SHA-256 32 byte**; `lookup_key_id` cho biết phiên bản khóa dùng để tính tag.
- `UNIQUE (issuer_id, tenant_id, lookup_key_id, lookup_tag)` tạo chỉ mục duy nhất cho việc tìm token **trong miền được chọn**, không cho phép hai bản ghi cùng định danh tra cứu và phiên bản khóa.
- `scopes` và `audiences` có thể dùng array **trong database**, nhưng `scope` trả qua introspection RFC 7662 là **chuỗi phân tách bằng dấu cách**; chuyển định dạng khi tạo phản hồi.
- `revoked_at` và `expires_at` là dữ liệu hiệu lực, không phải lý do để RS bỏ kiểm `active` sau khi lookup.

### Tra cứu bằng chỉ mục

```sql
SELECT token_id, client_id, subject_id, scopes, audiences,
       issued_at, not_before, expires_at, revoked_at, grant_id
FROM oauth_access_tokens
WHERE issuer_id = :trusted_issuer
  AND tenant_id = :trusted_tenant
  AND lookup_key_id = :candidate_key_id
  AND lookup_tag = :candidate_tag;
```

Giá trị `:trusted_issuer` và `:trusted_tenant` phải đến từ **ngữ cảnh AS/tenant được tin cậy**, không phải header tùy ý của Client. Sử dụng truy vấn tham số hóa, không ghép SQL từ token hoặc metadata.

Index một chiều không yêu cầu scan từng bản ghi hay giải mã một cột token; database có thể tìm chính xác bằng B-tree hoặc cấu trúc tương đương. **Indexing cải thiện lookup, không tự cung cấp authorization.**

### Không dùng prefix index làm quyết định cuối

Lưu 6–8 ký tự đầu của token hoặc digest để tìm nhanh có thể hữu ích làm **bucket/hint** trong một số hệ thống, nhưng **không đủ** làm khóa duy nhất hoặc bằng chứng xác thực. Nếu dùng prefix để chọn bucket, vẫn phải so **toàn bộ tag hoặc token theo cơ chế an toàn được định nghĩa** trước khi công nhận bản ghi.

## 6. Phát hành token: phải commit index trước khi trả Bearer token

Nếu AS đã trả opaque token nhưng chưa lưu tag/metadata, Client có thể gọi API ngay và RS introspect nhận `active: false`. Vì vậy, tính nhất quán giữa **cấp token** và **lập chỉ mục** là yêu cầu nền tảng.

### Trình tự cấp token an toàn

1. **Xác thực Client, grant và chính sách:** AS kiểm code/PKCE, Client Credentials hoặc refresh grant tương ứng; quyết định scope, audience, TTL và ràng buộc.
2. **Sinh raw token bằng CSPRNG**, ví dụ 32 byte ngẫu nhiên rồi Base64URL encode. Có thể có prefix như `opa_` để phân loại, nhưng prefix **không tạo thêm bảo mật**.
3. **Tính HMAC lookup tag** với khóa và ngữ cảnh đáng tin; không dùng raw token làm khóa index lưu trữ.
4. **Chuẩn bị metadata:** thời điểm phát hành, hạn, scope, audience, Client/subject, trạng thái thu hồi ban đầu và grant liên quan.
5. **Ghi bản ghi có unique index và cập nhật grant state nhất quán.** Với authorization code một lần/refresh rotation, bảo vệ race condition bằng transaction hoặc cơ chế điều phối tương đương.
6. **Chỉ sau khi commit thành công** mới trả raw access token cho Client qua HTTPS với token response đúng chuẩn, ví dụ `Cache-Control: no-store`.
7. **Không log raw token** khi trả phản hồi; giới hạn thời gian tồn tại của credential trong bộ nhớ và hệ thống quan sát ở mức khả thi.

### Mã giả phát hành

```text
function issue_opaque_access_token(validated_grant, trusted_context):
    authorize_grant_client_scope_audience(validated_grant)

    for bounded_attempt in 1..MAX_COLLISION_RETRIES:
        secret = secure_random_bytes(32)
        token = "opa_" + base64url_no_padding(secret)
        key_id, key = current_lookup_key()
        tag = HMAC_SHA256(key, encode_domain_context(
            trusted_context.issuer,
            trusted_context.tenant,
            "access_token",
            token
        ))

        begin_transaction()
        try:
            atomically_consume_or_update_grant_if_required()
            insert_access_token_metadata_with_unique_index(
                key_id, tag, scope, audience, exp, client, subject
            )
            commit_transaction()
            return token_response_to_client(token)
        catch unique_lookup_tag_collision:
            rollback_transaction()
            continue_or_report_rare_collision_according_to_policy()
        catch other_error:
            rollback_transaction()
            return ISSUANCE_FAILURE_WITHOUT_TOKEN

    return ISSUANCE_FAILURE_WITHOUT_TOKEN
```

**Đây là mã giả mô tả bất biến**, không phải một transaction implementation hoàn chỉnh. Trong production, nếu đã tiêu thụ grant trước khi insert rồi xảy ra collision, retry phải bảo toàn tính nguyên tử; với hệ thống nhiều kho dữ liệu, cần cơ chế commit/khôi phục rõ ràng. Không được “đánh dấu code đã dùng” riêng rồi lặng lẽ trả token chưa commit.

### Khi mạng hỏng sau commit

AS có thể **đã commit index và metadata** nhưng Client bị timeout trước khi nhận response. AS không thể đơn giản “đọc token từ `lookup_tag`” để gửi lại, vì HMAC là một chiều.

Với authorization code hoặc refresh token rotation, Client **không được mặc định retry nguyên grant**: code hoặc refresh token có thể đã bị tiêu thụ. Cơ chế phục hồi/idempotency nếu có phải được AS thiết kế riêng và bảo vệ chống replay; OAuth 2.0 không mặc định biến `POST /token` thành idempotent.

## 7. Introspection: tìm index rồi mới đánh giá `active`

RS gửi opaque token cho AS bằng POST form, sau khi RS/gateway có credential và quyền introspect:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <xac-thuc-resource-server-minh-hoa>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opa_DEMO_TOKEN_VALUE&token_type_hint=access_token
```

`token_type_hint` là **gợi ý tùy chọn**, không phải bằng chứng token thực sự là access token. **Không cho phép một refresh token được sử dụng làm bearer access token** chỉ vì có thể tìm thấy tag trong cùng kho. Phải phân tách loại token và policy.

### Quy trình introspection của AS

1. Xác thực và phân quyền **bên introspect**; kiểm endpoint, TLS, rate limit, kích thước body và token input.
2. Xác định **miền token** từ cấu hình/nguồn tin cậy, không từ claim tự khai trong opaque token hoặc một header không được bảo vệ.
3. Tính một hoặc vài **candidate lookup tag** từ token nhận được, dựa trên các phiên bản khóa HMAC còn hiệu lực.
4. Truy vấn index đúng issuer/tenant và loại token; nếu không có bản ghi, trả trạng thái không hoạt động theo hợp đồng.
5. Nếu tìm thấy, kiểm `expires_at`, `not_before`, `revoked_at`, trạng thái grant/account nếu chính sách yêu cầu, loại token và quyền của bên introspect.
6. Chỉ khi token đáp ứng điều kiện hoạt động và metadata được phép tiết lộ mới trả `active: true` cùng trường phù hợp như `client_id`, `scope`, `aud`, `exp`.

### Mã giả lookup và đánh giá

```text
function introspect_access_token(request, authenticated_RS):
    authorize_introspecting_party(authenticated_RS)
    token = strictly_read_form_token(request)
    if token invalid_or_oversized:
        return protocol_error_per_AS_contract

    context = resolve_trusted_token_namespace(authenticated_RS)
    record = NOT_FOUND

    for (key_id, secret_key) in bounded_accepted_lookup_keys:
        tag = HMAC_SHA256(secret_key, encode_domain_context(
            context.issuer, context.tenant, "access_token", token
        ))
        candidate = indexed_lookup(
            context.issuer, context.tenant, key_id, tag
        )
        if candidate exists:
            record = candidate
            break

    if record is NOT_FOUND:
        return JSON({ "active": false })

    now = trusted_AS_utc_time()
    active = (
        record.expires_at > now
        and (record.not_before absent or now >= record.not_before)
        and record.revoked_at is null
        and grant_or_account_policy_still_allows(record)
        and RS_is_allowed_to_introspect_this_token(authenticated_RS, record)
    )

    if not active:
        return JSON({ "active": false })

    return JSON({
        "active": true,
        "client_id": record.client_id,
        "scope": join_with_ASCII_spaces(record.scopes),
        "aud": record.audiences,
        "exp": to_unix_epoch_seconds(record.expires_at)
    })
```

**Cần chú ý:** đoạn mã giả dùng một namespace được suy ra từ credential RS. Nếu một RS thật sự được phép introspect token thuộc **nhiều tenant/issuer**, AS phải có cơ chế routing/hợp đồng đáng tin để xác định namespace hoặc tra cứu theo một chỉ mục toàn cục đã được bảo vệ rồi **kiểm ngữ cảnh sau lookup**. Không để token của tenant A được tra hoặc tiết lộ qua namespace của tenant B do Client tự đưa tham số.

### Hai kiểu phản hồi không được đánh đồng

Khi không tìm thấy token hoặc token đã hết hạn/thu hồi, AS thường trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": false
}
```

**HTTP 200 + `active: false`** là một kết quả introspection hợp lệ; không phải lỗi database. Nếu AS/Token Store **timeout, bị lỗi kết nối hoặc không thể xác thực RS**, đó là lỗi dịch vụ/giao thức, **không được AS hoặc RS tự xem như `active: true`** và cũng không nên âm thầm cache thành token không tồn tại.

## 8. Thu hồi token dùng cùng index như thế nào?

**Thu hồi** thay đổi trạng thái token trước khi nó tự hết hạn. Nếu yêu cầu thu hồi cung cấp raw token cho AS, AS có thể dùng cùng thuật toán **HMAC lookup tag** để tìm đúng bản ghi và cập nhật `revoked_at` hoặc trạng thái tương đương.

```text
revoke(token):
    authenticate_authorize_revocation_caller()
    context = trusted_token_namespace()
    record = indexed_lookup_via_candidate_tags(context, token)
    if record exists and caller_may_revoke(record):
        atomically_mark_revoked(record, current_AS_time())
    return protocol_appropriate_response_without_leaking_token
```

**RFC 7009** quy định cơ chế token revocation; endpoint cần xác thực Client và xử lý kết quả theo quy tắc giao thức, tránh tiết lộ token nào có tồn tại. **Không cho người có một `token_id` nội bộ hoặc lookup tag bất kỳ thu hồi token của Client khác**: thao tác quản trị phải xác thực và phân quyền riêng.

### Thu hồi hàng loạt theo grant hoặc Client

Index `grant_id` trong ví dụ schema hỗ trợ tìm các token liên quan một authorization grant, ví dụ khi refresh token family bị phát hiện reuse. Có thể cần index `client_id` hoặc `subject_id` cho quy trình quản trị, nhưng:

- Mỗi index bổ sung làm tăng chi phí ghi, dung lượng và phạm vi truy cập dữ liệu nhạy cảm.
- Thu hồi theo `subject_id` thường phải ràng buộc **tenant và issuer**, không quét/thu hồi nhầm người dùng giữa các miền.
- Mọi thao tác phải có audit và kiểm quyền; không để API thông thường truy vấn danh sách token của người khác.

**Không nên xóa bản ghi ngay chỉ để thể hiện thu hồi**, nếu hệ thống cần bằng chứng audit/replay detection; có thể giữ trạng thái `revoked_at` theo retention policy. Tuy nhiên, việc giữ bản ghi không có nghĩa được cho phép sử dụng token.

## 9. Hết hạn, TTL index và dọn dữ liệu

Có **hai loại “hạn” dễ bị lẫn**:

1. **Thời hạn sử dụng token (`expires_at` hoặc `exp`)**: quyết định bearer token còn có thể được AS công nhận hay không.
2. **Thời hạn lưu giữ bản ghi/index:** quyết định khi nào dữ liệu có thể bị dọn khỏi kho, theo nhu cầu audit và chính sách lưu trữ.

**Expiration cleanup không phải logic xác minh thời hạn.** Một token hết hạn lúc 09:10 phải bị introspection đánh giá là inactive từ 09:10 theo chính sách thời gian, dù job dọn chạy lúc 10:00.

### Ví dụ job dọn dữ liệu

```sql
-- Ví dụ: chỉ xóa bản ghi quá hạn và quá thời gian giữ lại.
-- Retention thực tế phải theo chính sách dữ liệu/audit.
DELETE FROM oauth_access_tokens
WHERE expires_at < now() - INTERVAL '7 days';
```

Đối với hệ thống lưu audit lâu hơn, có thể tách bảng trạng thái token đang hoạt động với kho audit có phân quyền và vòng đời riêng. Không dùng việc thiếu bản ghi do TTL cleanup như một **lý do cấp quyền**; thiếu bản ghi luôn không cung cấp bằng chứng token đang active.

### Vì sao index `expires_at` hữu ích?

- Hỗ trợ job tìm bản ghi đã quá hạn để dọn hiệu quả mà không quét toàn bộ kho.
- Hỗ trợ báo cáo/metrics tổng hợp về số token sắp hết hạn (nếu có quyền).
- Không thay thế unique lookup index để xác minh một token cụ thể.

TTL index kiểu Redis hoặc datastore khác có thể xóa key khi đến hạn hoặc muộn hơn, tùy hệ thống. **Không dựa chỉ vào tính đúng giây của cơ chế dọn key** để bảo vệ API; luôn kiểm thời gian hiệu lực trong logic xác minh đáng tin.

## 10. Hiệu năng lookup, index và caching

Introspection có thể nằm trên đường xử lý của rất nhiều API request. Vì vậy, một index tốt cần vừa bảo vệ credential vừa kiểm soát latency.

### Chi phí điển hình

| Thành phần | Chi phí/rủi ro | Hướng tối ưu |
|---|---|---|
| **Tính HMAC** | Chi phí CPU và quyền truy cập khóa. | Dùng thư viện mật mã chuẩn; quản lý khóa an toàn; tránh gọi remote KMS cho từng request nếu hệ thống không chịu được latency. |
| **Index lookup** | I/O, kết nối DB, cache miss. | Unique index đúng khóa, connection pooling và quan sát p95/p99. |
| **Đánh giá active** | Tra grant/account/tenant policy, có thể phát sinh nhiều truy vấn. | Mô hình dữ liệu và cache trạng thái được thiết kế rõ; không bỏ kiểm vì hiệu năng. |
| **Introspection HTTP** | RTT RS ↔ AS, timeout và rate limit. | Cơ chế cache có TTL ngắn nếu AS cho phép, batching chỉ khi có hợp đồng, giữ AS sẵn sàng cao. |
| **Ghi token** | Transaction và index maintenance. | Giữ transaction nhỏ, index vừa đủ; scale write theo nhu cầu. |

Một lookup bằng unique index trên tag 32 byte thường hiệu quả hơn scan toàn bảng, nhưng **không thể khẳng định một độ phức tạp/latency cố định** cho mọi database. Cần đo trong tải thật và xét ảnh hưởng phân mảnh, replication và hot partitions.

### Cache ở Authorization Server

AS có thể cache bản ghi token sau lookup, nhưng phải đảm bảo:

- Cache key chứa **đúng ngữ cảnh issuer, tenant, token type và phiên bản khóa**.
- Metadata active không được tiếp tục dùng sau `expires_at` và phải tuân thủ chính sách thu hồi.
- Sự kiện thu hồi phải vô hiệu hóa cache hoặc chấp nhận **độ trễ thu hồi hữu hạn** đã định nghĩa rõ.
- Không cache lỗi DB/timeout thành một kết quả active giả.

### Cache kết quả introspection ở Resource Server

RS/gateway có thể cache phản hồi introspection **nếu AS cho phép**. Nhưng phải:

- Tôn trọng `Cache-Control: no-store` và hợp đồng AS;
- Không giữ `active: true` vượt thời hạn token `exp` nếu được biết;
- Ràng buộc cache với issuer/tenant, RS và ngữ cảnh tin cậy thích hợp;
- Vẫn kiểm audience/scope đúng **route đang gọi**, kể cả khi cache hit;
- Nhận thức rằng thu hồi có thể chưa được thấy cho tới khi cache hết TTL hoặc nhận invalidation.

**Đừng trộn cache introspection với index lookup trong Token Store.** Chúng là hai lớp khác nhau, có chính sách hiệu lực và phạm vi truy cập khác nhau.

### Chống thác lũ cache miss

Khi RS cùng lúc introspect một token phổ biến hoặc AS cache hết TTL đồng loạt, có thể xuất hiện **cache stampede**. Có thể dùng single-flight/coalescing, TTL jitter, concurrency limits và circuit breaker. **Không** dùng kết quả active quá hạn chỉ để giảm tải AS.

## 11. Key rotation cho HMAC lookup index

Đây là điểm thường bị bỏ sót: khi Token Store **chỉ lưu HMAC tag mà không lưu raw token**, thay khóa HMAC không đơn giản như “hash lại toàn bộ bảng bằng khóa mới”.

### Vì sao không thể re-index cũ ngay?

Nếu:

```text
old_tag = HMAC(K1, raw_token)
```

thì **không thể tính**:

```text
new_tag = HMAC(K2, raw_token)
```

chỉ từ `old_tag` mà không có `raw_token`. Đây là đặc tính của HMAC một chiều, không phải lỗi triển khai.

### Quy trình xoay khóa tương thích

1. **Gắn phiên bản khóa** vào bản ghi (`lookup_key_id`).
2. **Phát hành token mới bằng khóa K2**, giữ K1 ở trạng thái **verify/lookup-only** cho token cũ còn hạn.
3. **Khi introspect hoặc thu hồi**, tính candidate tag bằng **tập khóa được chấp nhận có giới hạn**; truy vấn chỉ mục theo từng `lookup_key_id`.
4. **Không dùng K1 để phát hành token mới** sau khi chuyển sang K2.
5. **Chỉ gỡ K1** sau khi không còn token hợp lệ cần tra cứu bằng K1, đã xét cache, độ lệch đồng hồ và retention/phục hồi vận hành.
6. Ghi nhận `lookup_key_id` trong metrics/audit an toàn để theo dõi tiến độ, không log khóa thật.

### Mã giả lookup trong giai đoạn chồng lấn

```text
candidate_tags = []
for key in trusted_lookup_keys_in_active_or_lookup_only_state:
    candidate_tags.append((
        key.id,
        HMAC_SHA256(key.secret, context_bytes || token_bytes)
    ))

record = NOT_FOUND
for (kid, tag) in candidate_tags:
    record = indexed_lookup(issuer, tenant, kid, tag)
    if record found:
        break
```

Tập khóa **phải có giới hạn** để tránh một request không hợp lệ khiến AS thực hiện hàng trăm lần HMAC/DB lookup. Nếu token format có prefix phiên bản khóa, có thể dùng nó **chỉ như gợi ý chọn khóa**, không xem prefix do Client gửi là bằng chứng token hợp lệ.

### Xử lý khi khóa K1 bị lộ

Nếu HMAC lookup key bị nghi lộ, không nên tiếp tục chu kỳ overlap bình thường mà không đánh giá rủi ro. Có thể cần:

- Thu hồi và phát hành lại token liên quan theo chính sách sự cố;
- Cô lập database, cache, backup và quyền truy cập đã bị ảnh hưởng;
- Xoay khóa và xem xét khả năng truy vấn/đối chiếu tag bị lợi dụng;
- Giám sát request bất thường và kiểm chứng CSPRNG/entropy của token.

**Lộ HMAC key không tự làm lộ raw token 256 bit ngẫu nhiên** chỉ vì biết tag, nhưng rủi ro vẫn tùy môi trường và khả năng attacker có thêm token mẫu, dữ liệu nội bộ hoặc token entropy kém.

## 12. Đa tenant, nhiều issuer và token type

Một AS phục vụ nhiều tenant hoặc nhiều issuer cần tránh “trùng tag/đúng tag nhưng sai miền”.

### Thiết kế namespace rõ ràng

```text
trusted_lookup_namespace = (
    issuer_id,
    tenant_id,
    token_kind,
    lookup_key_id
)

index_key = (
    trusted_lookup_namespace,
    HMAC_lookup_tag
)
```

Những điểm cần cân nhắc:

- **Issuer** là nguồn AS được tin cậy, không đơn thuần là chuỗi `iss` Client có thể gửi kèm opaque token.
- **Tenant** phải được xác định bằng đăng ký Client/RS, endpoint hoặc routing tin cậy; nếu token không chứa tenant có thể xác minh, thiết kế index và routing phải được giải quyết ở AS.
- **Token kind** tách `access_token` với `refresh_token`, authorization code hoặc credential nội bộ. Đừng để RS introspect một refresh token và coi như bearer access token.
- **Key version** cho phép lookup token cũ trong giai đoạn HMAC rotation mà không làm mất record.

Nếu kiến trúc buộc phải có **index toàn cục** trước khi biết tenant, cần có cách lookup an toàn ở namespace toàn cục và **kiểm tenant/issuer quyền truy cập sau lookup**, tránh biến introspection thành một endpoint dò token xuyên miền. Không tùy tiện nhận tenant từ query parameter để giảm số lượng truy vấn.

### Tách quyền đọc và ghi kho token

| Thành phần | Quyền tối thiểu gợi ý |
|---|---|
| Token issuance service của AS | Sinh token, tính tag, ghi metadata và trạng thái grant theo transaction. |
| Introspection service của AS | Tính tag, đọc trạng thái/metadata được phép; không cần raw token sau request. |
| Revocation/administration service | Cập nhật trạng thái của token/grant sau khi kiểm caller được phép. |
| Resource Server | **Không cần** quyền truy cập Token Store hoặc HMAC key; chỉ gọi introspection endpoint. |
| Observability/reporting | Metrics/audit đã hạn chế; **không** cần raw token, HMAC key hoặc quyền cập nhật trạng thái. |

Đây là nguyên tắc **least privilege** cho hệ thống; cách phân tách process/service có thể khác nhau. Một AS nhỏ có thể gom các chức năng trong một triển khai, nhưng quyền thực thi và log vẫn cần được giới hạn.

## 13. Tính nhất quán khi replication, thu hồi và sự cố kho dữ liệu

Token Store có thể có primary và replica đọc. Khi **phát hành** vừa commit vào primary nhưng introspection đọc replica chưa đồng bộ, RS có thể thấy `active: false` ngay sau khi Client nhận token. Khi **thu hồi** vừa commit nhưng introspection đọc replica cũ, RS có thể tiếp tục thấy `active: true`.

### Các loại bất nhất đáng quan tâm

| Tình huống | Nguy cơ | Cách thiết kế |
|---|---|---|
| **Phát hành xong, replica chưa thấy index** | Token mới bị từ chối sai. | Bảo đảm read-after-write cho luồng xác minh hoặc định tuyến tới nguồn đủ mới theo cam kết. |
| **Thu hồi xong, replica còn trạng thái active** | Token đã thu hồi vẫn được chấp nhận. | Định tuyến introspection đến nguồn có độ nhất quán đáp ứng SLA thu hồi; invalidation/cache control. |
| **AS commit một nửa metadata** | Có tag nhưng thiếu scope/audience hoặc grant chưa dùng đúng. | Transaction/atomic state transition; từ chối nếu metadata bắt buộc không nhất quán. |
| **Database unavailable khi introspection** | Không biết token có active không. | Fail closed; RS không tự suy ra token active. |
| **HMAC key không tải được** | Không thể tính lookup tag hợp lệ. | Từ chối xác minh/ghi theo lỗi phụ thuộc, không bỏ qua HMAC. |
| **Unique index conflict** | Có thể collision hoặc bug tạo token. | Rollback; retry sinh token trong giới hạn và cảnh báo tần suất bất thường. |

### Không nhầm “không tìm thấy” với “kho bị lỗi”

Khi query thành công và không có bản ghi phù hợp, AS có thể trả `active: false`. Nhưng khi **query không thực hiện được vì timeout**, không có đủ bằng chứng để khẳng định token không tồn tại.

RS khi nhận lỗi introspection phải **không cấp quyền**, thường trả lỗi dịch vụ như HTTP 503 nếu không có cache còn hạn được AS cho phép. Hành vi này **fail closed**, khác với việc khẳng định credential Client sai và luôn trả 401.

## 14. Những lỗi thiết kế index thường gặp

| Sai lầm | Hậu quả | Biện pháp |
|---|---|---|
| Lưu raw token trong cột index và log SQL. | Lộ DB/log có thể trực tiếp làm lộ bearer credential. | Lưu dấu tra cứu một chiều, hạn chế/log redact. |
| Token được tạo từ timestamp + user ID hoặc số tăng dần. | Token dễ đoán; hash không sửa được lỗi entropy. | Sinh bằng CSPRNG, đủ entropy. |
| Lưu vài ký tự đầu của digest làm khóa duy nhất. | Collision và nhầm token; có thể dẫn đến lỗi phân quyền. | So khớp tag đầy đủ và unique constraint. |
| Dùng cùng namespace cho access token và refresh token. | Nhận nhầm loại credential hoặc lộ metadata. | Phân tách token kind, kho và quyền truy cập theo chính sách. |
| Bỏ ràng buộc issuer/tenant trong hệ thống đa miền. | Tra cứu nhầm/tiết lộ token xuyên tenant. | Namespace đáng tin và kiểm quyền introspection. |
| Trả token trước khi index/metadata commit. | Token vừa cấp bị RS xem inactive. | Commit trạng thái có thẩm quyền trước response. |
| Chỉ nhìn record tồn tại, không kiểm `expires_at`/`revoked_at`. | Chấp nhận token quá hạn hoặc đã thu hồi. | Tính `active` từ trạng thái hiện tại và policy. |
| Dùng read replica cũ cho revocation-sensitive introspection. | Trì hoãn hiệu lực thu hồi ngoài cam kết. | Consistency/read routing/invalidation theo SLA. |
| Xoay HMAC key rồi xóa K1 ngay. | Token cũ còn hạn không thể lookup; AS không thể rehash từ tag. | Overlap lookup-only tới hết token cũ hoặc tái phát hành có kiểm soát. |
| Tin `token_type_hint` là chứng minh token kind. | Refresh token bị dùng như access token. | Kiểm loại token và policy từ record tin cậy. |
| Cache `active: true` quá `exp` hoặc bỏ qua `no-store`. | Cho phép credential hết hạn/vi phạm policy. | TTL hữu hạn và tuân thủ AS. |
| Ghi lookup tag đầy đủ làm log ID công khai. | Liên kết credential và lộ metadata nội bộ. | Dùng request ID/audit reference riêng. |
| AS timeout thì trả `active: true` để “cứu” API. | Fail open, mất xác minh quyền. | Fail closed và khả năng chịu lỗi có giới hạn. |

## 15. Kiểm thử index token end-to-end

### Kiểm thử phát hành và lookup

| Kịch bản | Kết quả mong đợi |
|---|---|
| Sinh 2 token với CSPRNG cho cùng Client và scope. | Hai token khác nhau; mỗi token có lookup tag/bản ghi riêng. |
| Gửi token mới ngay sau khi AS trả HTTP 200. | Introspection tìm thấy và trả `active: true` nếu chính sách cho phép, không lỗi replica lag vượt cam kết. |
| Sửa một ký tự của opaque token. | Lookup không khớp; trả `active: false`. |
| Token có cùng prefix nhưng khác phần còn lại. | Không bị nhận nhầm vì dùng full tag. |
| Request có `token_type_hint=refresh_token` nhưng chuỗi là access token. | AS không dựa riêng vào hint; kiểm loại token từ dữ liệu có thẩm quyền. |
| Cùng một token gửi qua nhiều lần introspection hợp lệ. | Cùng record được lookup; không tiết lộ raw token trong log. |
| Thử một token ngẫu nhiên không tồn tại. | Không có record, phản hồi trạng thái không hoạt động và rate limit phù hợp. |

### Kiểm thử trạng thái và bảo mật

| Kịch bản | Kết quả mong đợi |
|---|---|
| Token còn hạn nhưng `revoked_at` đã có giá trị. | `active: false`. |
| Token hết hạn nhưng record vẫn còn chờ cleanup. | `active: false`. |
| Token active, scope đúng nhưng audience sai. | RS từ chối API đích dù lookup thành công. |
| Introspection bằng credential RS không được phép xem tenant này. | Không tiết lộ metadata hay cho phép truy cập. |
| Token của tenant A được gửi đến endpoint/RS tenant B. | Không bị công nhận hoặc tiết lộ trái policy. |
| Database timeout đúng lúc lookup. | Lỗi phụ thuộc; không trả kết luận active giả. |
| Thu hồi xong nhưng replica đọc còn dữ liệu cũ. | Phát hiện và xử lý theo chính sách consistency/độ trễ thu hồi. |
| Cache introspection đã hết TTL, AS mất kết nối. | RS fail closed, không dùng kết quả quá hạn. |

### Kiểm thử HMAC rotation và khôi phục

| Kịch bản | Kết quả mong đợi |
|---|---|
| Token cũ có `lookup_key_id=1`, token mới dùng `lookup_key_id=2`. | Cả hai có thể lookup trong thời gian K1 còn được chấp nhận và token chưa hết hạn. |
| K1 được đặt `lookup-only`. | Không phát hành token mới với K1, nhưng xác minh token cũ còn hạn được. |
| Xóa K1 khi vẫn còn token hợp lệ được đánh dấu bằng K1. | Kiểm thử phát hiện lỗi mất lookup; quy trình rollout ngăn sự cố. |
| AS chỉ lưu old tag, cố chuyển tất cả sang K2 mà không có raw token. | Không thể tính tag mới; phải có kế hoạch khác, không giả định rehash được. |
| Hai request phát hành đồng thời và unique tag collision (giả lập). | Transaction đảm bảo không ghi hai record mâu thuẫn; retry có giới hạn. |
| HMAC secret bị lộ hoặc nghi bị lộ. | Có quy trình ứng cứu: cô lập khóa, đánh giá phạm vi và thu hồi/tái phát hành khi cần. |

### Câu hỏi tự kiểm tra

**1. Token Store tìm được `lookup_tag` có thể trả ngay `active: true` không?**  
Không. AS phải kiểm hạn dùng, thu hồi, grant/policy và quyền introspection; RS còn phải kiểm audience, scope và quyền dữ liệu.

**2. Vì sao lưu HMAC tag tốt hơn lưu raw token trong nhiều kiến trúc?**  
Vì bản sao dữ liệu hoặc SQL index không trực tiếp chứa Bearer credential có thể sử dụng; khóa HMAC còn tạo lớp bảo vệ trước việc thử đoán offline khi kẻ tấn công chỉ lấy được database. Vẫn cần token entropy cao và quản lý khóa.

**3. Nếu mất khóa HMAC K1, có thể tạo tag K2 từ tag K1 không?**  
Không, nếu chỉ lưu HMAC tag một chiều và không có raw token. Phải có overlap key/TTL hoặc tái phát hành theo kế hoạch.

**4. Vì sao job xóa token hết hạn không đủ để kiểm expired?**  
Vì cleanup có thể trễ. Mỗi lần introspection cần so thời gian có thẩm quyền với `expires_at`, độc lập với thời điểm record bị xóa.

**5. Index tag có làm token có quyền ở mọi API không?**  
Không. Index chỉ tìm record. Audience, scope và quyền nghiệp vụ quyết định API nào và thao tác nào có thể dùng token.

## 16. Checklist triển khai và ghi nhớ

Trước khi triển khai **index opaque access token** lên production, hãy rà soát:

1. **Token được sinh bằng CSPRNG**, đủ entropy; không sử dụng ID hoặc timestamp có thể đoán làm credential.
2. **Raw token không được lưu ở cột tra cứu hay log**; có dấu tra cứu một chiều (SHA-256 hoặc HMAC có khóa) theo mô hình rủi ro.
3. **Index có unique constraint và full tag**, có namespace issuer/tenant/token kind/key version rõ ràng theo kiến trúc.
4. **Token và metadata được commit nhất quán trước khi trả**; grant một lần/refresh rotation phải chống race và partial commit.
5. **Introspection xác thực và phân quyền RS**, chỉ trả metadata được phép; tag lookup thành công vẫn phải kiểm thời hạn, thu hồi và grant.
6. **RS vẫn kiểm audience, scope và quyền trên tài nguyên**; `active: true` không thay thế các điều kiện đó.
7. **Thu hồi và hết hạn là hai điều kiện hiệu lực riêng**; dọn index không phải quyết định bảo mật.
8. **Có kế hoạch key rotation** nhận thức rằng không thể re-HMAC dữ liệu một chiều nếu thiếu raw token.
9. **Cache có TTL và chính sách thu hồi** ở AS/RS; không dùng kết quả quá hạn hay bỏ qua `no-store`.
10. **Có giám sát consistency và lỗi phụ thuộc**: replica lag, timeout DB, key unavailable, collision, lỗi transaction; luôn fail closed khi thiếu bằng chứng tin cậy.
11. **Test cross-tenant, cross-issuer và token kind**, ngăn token của miền này bị tra/nhận nhầm ở miền khác.
12. **Giới hạn quyền truy cập kho token/HMAC key**, log và backup; audit tối thiểu cần thiết, không để token thô trong hệ thống quan sát.

**Ghi nhớ cốt lõi:** **Index token chỉ là cơ chế tìm bản ghi trạng thái của opaque access token**. Một index tốt kết hợp **tra cứu chính xác**, **không lộ raw Bearer credential**, **giao dịch phát hành nhất quán** và **phân vùng tin cậy**. Tuy nhiên, chỉ mục không xác minh quyền: AS phải đánh giá trạng thái `active`, còn RS phải kiểm audience, scope, thời hạn/thu hồi theo hợp đồng introspection và quyền nghiệp vụ. Bảo mật đến từ **toàn bộ luồng**, không phải chỉ từ thuật toán hash.

### Tài liệu tiêu chuẩn

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
