# Lưu token phía server trong hệ thống OAuth 2.0 opaque access token

> **Chương:** Token storage  
> **Bài học:** Lưu token phía server  
> **Phạm vi:** OAuth 2.0 với opaque access token, Authorization Server (AS), OAuth confidential client hoặc Backend for Frontend (BFF), Resource Server (RS) và Token Introspection theo RFC 7662.  
> **Mục tiêu:** Biết máy chủ nào cần lưu loại token nào, phân biệt lưu **secret có thể lấy lại** với **khóa tra cứu một chiều**, thiết kế vòng đời và khả năng thu hồi, kiểm soát truy cập, caching, mã hóa, xoay khóa và xử lý sự cố mà không làm lộ bearer token.

## 1. “Lưu token phía server” có nghĩa gì?

Trong OAuth 2.0, access token là credential do Authorization Server cấp cho client để trình tại Resource Server. Với **opaque access token**, giá trị token thường là một chuỗi bí mật ngẫu nhiên không chứa các claim mà bên nhận có thể tự giải mã, ví dụ:

```text
access_token = "4gsN...jW9q"  // chuỗi minh họa, không phải token thật
```

Hệ thống có thể cần **lưu token ở phía máy chủ** vì ba nhu cầu khác nhau:

1. **Authorization Server cần tra cứu trạng thái của token:** token còn hiệu lực không, thuộc client/grant nào, scope/audience gì, hết hạn hay bị thu hồi chưa?
2. **Client chạy ở backend/BFF cần dùng token để gọi API:** server phải lấy lại được chính bearer token để đặt vào header `Authorization` khi gửi request.
3. **Resource Server cần giảm số lần hỏi Authorization Server:** có thể lưu tạm kết quả introspection (cache) trong thời gian ngắn, kèm chính sách hết hạn và thu hồi.

Ba nơi này **không nên dùng chung một kiểu lưu**. AS có thể chỉ cần HMAC/hash một chiều của token để tra cứu trạng thái; backend client lại cần **khôi phục giá trị bearer token**, nên hash một chiều không đủ; còn RS thường không cần giữ raw token lâu dài mà chỉ cache metadata đã xác minh.

**Nguyên tắc trung tâm:** chọn cơ chế lưu theo việc thành phần đó cần **xác minh**, **sử dụng** hay **cache** credential; không dùng “mã hóa mọi thứ” hoặc “hash mọi token” như một giải pháp chung cho mọi vai trò.

## 2. Các nơi lưu và trách nhiệm của từng thành phần

| Thành phần | Cần lưu gì? | Có cần lấy lại raw token? | Mục tiêu bảo mật |
| --- | --- | --- | --- |
| **Authorization Server** | Khóa tra cứu, trạng thái token/grant, scope, audience, thời gian và dữ liệu thu hồi | Thường **không cần** với random reference access token | Không để lộ bearer token từ database; introspection đúng trạng thái |
| **OAuth backend client** | Access token/refresh token nếu cần gọi API hoặc làm mới | **Có**, khi thực hiện request/refresh | Mã hóa có thể giải mã có kiểm soát; chỉ workload hợp lệ truy cập |
| **Backend for Frontend** | Token và session mapping phía server | **Có** với token cần trình tới RS | Browser không nắm token; cookie phiên được bảo vệ |
| **Resource Server** | Cache kết quả introspection (nếu được phép) | Thường **không** sau khi đã xác minh | Cache TTL giới hạn, cô lập metadata và không tạo quyền từ dữ liệu cũ |
| **Gateway** | Metadata kiểm tra hoặc session/principal theo kiến trúc | Chỉ khi thực sự cần | Không truyền credential sang dịch vụ sai audience |
| **Observability/backup** | Audit ID, trạng thái, metric đã được ẩn bí mật | **Không nên** chứa raw bearer token | Giảm tác hại của log/backup bị truy cập trái phép |

Không trộn **client secret dùng xác thực OAuth client** với **access token dùng gọi RS**. Một client secret có thể giúp client xin token, nhưng không phải bearer access token; một access token được RS chấp nhận cũng không phải credential dùng để xác thực client tại token endpoint.

Trong các luồng `client_credentials`, backend có thể chỉ cần lưu access token trong bộ nhớ ngắn hạn vì có thể xin token mới khi cần. Trong authorization code có người dùng, BFF có thể cần lưu refresh token lâu hơn để duy trì phiên hợp lệ. Chính sách lưu phải bám sát mục đích đó.

## 3. Opaque token thường là reference đến trạng thái tại AS

Một mô hình phổ biến:

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant S as Token State Store
    participant RS as Orders Resource Server

    C->>AS: Xin token với grant hợp lệ
    AS->>AS: Sinh secret ngẫu nhiên đủ entropy
    AS->>S: Lưu HMAC lookup + trạng thái và metadata
    S-->>AS: Commit thành công
    AS-->>C: Opaque access token
    C->>RS: GET /orders/123 + Bearer token
    RS->>AS: POST /introspect (RS có credential riêng)
    AS->>S: Tra lookup và kiểm hiệu lực
    S-->>AS: scope, aud, exp, revoked, grant
    AS-->>RS: active và metadata được phép
    RS->>RS: Kiểm aud, scope, expiry, owner
    RS-->>C: Kết quả theo quyền
```

**Reference token không phải là database row ID được tiết lộ cho client.** Nếu token là chuỗi tăng tuần tự hoặc có cấu trúc dễ đoán, kẻ tấn công có thể thử nhiều giá trị. Thực tế nên dùng **CSPRNG** và đủ entropy, ví dụ 32 byte ngẫu nhiên (256 bit) rồi biểu diễn Base64URL không padding.

```javascript
import { randomBytes } from "node:crypto";

function newOpaqueAccessToken() {
  return randomBytes(32).toString("base64url"); // Thường 43 ký tự.
}
```

Đây là ví dụ phía AS; không nên log kết quả trả về. Base64URL chỉ là biểu diễn byte, không mã hóa dữ liệu; tính khó đoán đến từ nguồn ngẫu nhiên mật mã. Độ dài 32 byte là một lựa chọn triển khai có biên an toàn lớn, **không phải độ dài bắt buộc của tất cả access token theo OAuth**.

## 4. Lưu raw token, hash hay mã hóa: chọn đúng cơ chế

Các kỹ thuật này có mục đích khác nhau:

| Kỹ thuật | Có khôi phục raw token? | Dùng khi nào? | Lưu ý |
| --- | --- | --- | --- |
| **Raw plaintext** | Có | Chỉ trong bộ nhớ khi cần, phạm vi cực hẹp | Database/plaintext backup lộ có thể dẫn đến replay ngay |
| **Hash một chiều** | Không | AS tra cứu opaque handle ngẫu nhiên đủ mạnh | Không giải quyết nhu cầu client phải gửi token về sau |
| **HMAC một chiều** | Không | AS/cache tạo lookup key hoặc fingerprint có khóa bí mật | Phải bảo vệ HMAC key và lên kế hoạch rotation |
| **Mã hóa có thể giải mã** | Có, với khóa phù hợp | Backend/BFF phải lấy token để trình API hoặc refresh | KMS, key version, AEAD, RBAC, tránh log plaintext |
| **Tokenization / handle nội bộ** | Phụ thuộc thiết kế | Client giữ session ID còn server giữ credential | Handle bên ngoài cũng phải đủ ngẫu nhiên và được bảo vệ |

**Hash không có nghĩa là encryption.** Nếu BFF lưu một giá trị `SHA-256(access_token)` thay token gốc, BFF không thể lấy lại bearer token để gọi Orders API. Ngược lại, nếu AS chỉ cần so token nhận từ introspection với bản ghi của mình, việc lưu nguyên bearer token thường không cần thiết.

Một token đã bị lộ từ log hoặc client vẫn có thể bị sử dụng ngay cả khi AS bảo vệ database bằng HMAC. Bảo mật token phải được áp dụng **trên toàn vòng đời**, không chỉ tại tầng lưu trữ.

## 5. Thiết kế Token State Store tại Authorization Server

Một bản ghi logic có thể gồm:

| Trường | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `token_id` | `tok-internal-913` | ID nội bộ, không phải access token |
| `lookup_key` | HMAC-SHA256(raw token) | Khóa tra cứu token khi introspect |
| `client_id` | `storefront-web` | OAuth client đã yêu cầu token |
| `subject_id` | `customer-42` hoặc null | Chủ thể nếu có |
| `grant_id` | `grant-610` | Grant có thể bị thu hồi hoặc hết quyền |
| `audiences` | Orders API | RS được cấp quyền nhận token |
| `scopes` | `orders:read` | Quyền đã phê duyệt |
| `issued_at` | Unix seconds | Thời điểm cấp |
| `not_before` | Unix seconds/null | Mốc bắt đầu nếu có |
| `expires_at` | Unix seconds | Thời điểm hết hạn |
| `revoked_at` | Timestamp/null | Thu hồi trước hạn |
| `version` | 1, 2, … | Hỗ trợ concurrency và invalidation |
| `lookup_key_version` | `v1` | Nhận diện chính sách khóa tra cứu |

Một schema PostgreSQL minh họa:

```sql
CREATE TABLE opaque_access_tokens (
  token_id           UUID PRIMARY KEY,
  lookup_key         BYTEA NOT NULL UNIQUE,
  lookup_key_version SMALLINT NOT NULL,
  client_id          TEXT NOT NULL,
  grant_id           UUID NULL,
  subject_id         TEXT NULL,
  audiences          TEXT[] NOT NULL,
  scopes             TEXT[] NOT NULL,
  issued_at          TIMESTAMPTZ NOT NULL,
  not_before_at      TIMESTAMPTZ NULL,
  expires_at         TIMESTAMPTZ NOT NULL,
  revoked_at         TIMESTAMPTZ NULL,
  version            BIGINT NOT NULL DEFAULT 1,
  CHECK (expires_at > issued_at),
  CHECK (not_before_at IS NULL OR not_before_at < expires_at)
);

CREATE INDEX opaque_tokens_expiry
  ON opaque_access_tokens (expires_at);

CREATE INDEX opaque_tokens_grant
  ON opaque_access_tokens (grant_id);
```

Đây là **mẫu dữ liệu để học** chứ không phải schema chuẩn RFC. Trong production, cần xử lý tenant scoping, bảo vệ PII, ràng buộc khóa ngoại/grant, retention, phân vùng dữ liệu, migration, chỉ mục phù hợp workload và kiểu dữ liệu của policy mở rộng. `TEXT[]` là lựa chọn PostgreSQL minh họa; có hệ thống lưu scope/audience trong bảng chuẩn hóa.

**Không lưu một enum `ACTIVE` rồi bỏ kiểm thời gian.** Token có thể hết hạn ngay khi `now >= expires_at` mà không cần job cập nhật enum. Trạng thái hiệu lực thường là **kết quả tính toán** từ dữ liệu lưu và thời gian/policy.

## 6. Tạo khóa tra cứu bằng HMAC thay vì lưu bearer token thô

Với opaque reference token đủ entropy, AS có thể dùng HMAC để tra cứu:

```text
raw_token = base64url(CSPRNG(32 bytes))
lookup_key = HMAC-SHA256(key_for_token_lookup, domain || raw_token)

store[lookup_key] -> metadata, expiry, revoked, grant
```

Ví dụ Node.js:

```javascript
import { createHmac, randomBytes } from "node:crypto";

const LOOKUP_CONTEXT = "oauth2-access-token:";

function generateTokenAndLookupKey(lookupSecret) {
  const rawToken = randomBytes(32).toString("base64url");
  const lookupKey = createHmac("sha256", lookupSecret)
    .update(LOOKUP_CONTEXT, "utf8")
    .update(rawToken, "utf8")
    .digest(); // 32 byte; lưu BINARY/BYTEA.

  return { rawToken, lookupKey };
}
```

`LOOKUP_CONTEXT` là ví dụ **domain separation** nhằm tránh dùng chung cùng một phép HMAC cho loại credential khác. Khóa HMAC phải được bảo vệ bằng secret manager/KMS phù hợp, không nằm chung với bảng token hoặc repository.

**Hash/HMAC không làm token mạnh hơn nếu token ban đầu dễ đoán.** Nếu AS phát hành token từ thời gian và user ID, cả hash lẫn HMAC không làm cho giá trị trình bởi client khó đoán hơn. Nguồn token phải ngẫu nhiên bằng CSPRNG ngay từ đầu.

Cũng có thể lưu một hash mật mã không khóa của **token được sinh ngẫu nhiên đủ entropy** để lookup; HMAC thêm một lớp bảo vệ khi chỉ bên có khóa mới tính được định danh. Lựa chọn này phải xét threat model, hiệu năng và vòng đời khóa.

### Khóa tra cứu khác khóa mã hóa

- **HMAC lookup key:** không giải mã lại được bearer token; AS chỉ tính lại từ token client trình.
- **Encryption key:** giải mã ciphertext thành bearer token khi một backend cần **gửi lại** token.

Không đặt một khóa dùng chung cho mọi mục đích chỉ vì cả hai đều liên quan token. Cần key separation và chính sách rotation riêng.

## 7. Cấp token phải ghi trạng thái trước khi trả credential

Một chuỗi token được phát hành nhưng AS **chưa lưu trạng thái** sẽ khiến RS không thể xác minh. Vì vậy trình tự an toàn:

1. Xác thực client/grant, kiểm scope và audience được phép.
2. Tính lifetime, `nbf`, sender binding và policy.
3. Sinh raw opaque token bằng CSPRNG.
4. Tạo lookup key, chuẩn bị record, ghi bằng giao dịch/unique constraint.
5. Chỉ **sau commit thành công** mới trả access token cho client.
6. Nếu lỗi lưu, không trả token chưa có trạng thái đáng tin; nếu trùng lookup key, sinh token **mới** và retry có giới hạn.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant AS as Authorization Server
    participant DB as Token Store

    C->>AS: POST /token với grant hợp lệ
    AS->>AS: Xác thực + phê duyệt scope/audience
    AS->>AS: CSPRNG -> token, HMAC -> lookup
    AS->>DB: Atomic INSERT với unique constraint
    alt Commit thành công
      DB-->>AS: Commit OK
      AS-->>C: access_token, token_type, expires_in
    else DB lỗi
      DB-->>AS: Ghi không thành công
      AS-->>C: OAuth error phù hợp, không trả bearer token
    end
```

Ví dụ pseudocode:

```javascript
async function issueOpaqueToken(validatedGrant, store, lookupSecret) {
  // validatedGrant đã được AS xác thực và phê duyệt.
  const issuedAt = Math.floor(Date.now() / 1000);
  const ttlSeconds = 900;

  for (let attempt = 0; attempt < 3; attempt++) {
    const { rawToken, lookupKey } =
      generateTokenAndLookupKey(lookupSecret);

    try {
      // insertUnique là API giả định; bắt buộc có unique index atomic.
      await store.insertUnique({
        lookupKey,
        clientId: validatedGrant.clientId,
        grantId: validatedGrant.id,
        subjectId: validatedGrant.subjectId ?? null,
        scopes: validatedGrant.scopes,
        audiences: validatedGrant.audiences,
        issuedAt,
        notBefore: validatedGrant.notBefore ?? null,
        expiresAt: issuedAt + ttlSeconds,
        revokedAt: null
      });

      // Không console.log(rawToken).
      return {
        access_token: rawToken,
        token_type: "Bearer",
        expires_in: ttlSeconds,
        scope: validatedGrant.scopes.join(" ")
      };
    } catch (err) {
      // Retry chỉ khi gặp UNIQUE conflict thật; các lỗi khác phải fail.
      if (!isUniqueConflict(err)) throw err;
    }
  }

  throw new Error("Unable to allocate unique access token");
}
```

`isUniqueConflict` là API minh họa. Việc xử lý OAuth grant, authorization code dùng một lần, refresh rotation và transaction consistency còn cần thiết kế riêng. Không thể khẳng định chỉ một transaction insert token là đủ giải quyết mọi race condition của token endpoint.

### Mất response sau commit

AS có thể commit token nhưng client không nhận được response vì ngắt mạng. Khi client retry, phải tuân thủ ngữ nghĩa grant: **không tái sử dụng authorization code đã tiêu thụ** chỉ để tạo lại cùng access token. Dữ liệu orphan sẽ hết hạn/dọn theo retention. Nếu cần idempotency, thiết kế nó ở tầng giao thức phù hợp, không nới lỏng quy tắc sử dụng code.

## 8. Introspection chỉ đọc metadata cần thiết

Resource Server gửi token cho AS qua một endpoint được tin cậy:

```http
POST /oauth/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=<opaque-access-token>&token_type_hint=access_token
```

AS xác thực **credential của RS**, kiểm quyền truy vấn token, tính lookup key và đọc trạng thái. Một response khi token active có thể là:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893495600
}
```

Khi token bất hoạt, AS thường trả:

```json
{"active": false}
```

Theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662.html), trường `active` là bắt buộc trong response, còn `scope`, `aud`, `exp`, `client_id` và các metadata khác là tùy chọn theo chuẩn; nếu RS cần chúng, hai bên phải thống nhất **hợp đồng chặt hơn**.

**HTTP 200 của introspection không có nghĩa token hợp lệ.** Phải đọc `active`. Nếu AS không thể đọc token store do timeout/lỗi database, đó là **lỗi xác minh**, không phải lý do cho phép token hoặc tự tạo `active: true`.

### Pseudocode tra cứu phía AS

```javascript
async function introspectAtAS(rawToken, rsIdentity, deps) {
  // rsIdentity đã được xác thực; caller chỉ được xem token phù hợp.
  const lookup = deps.hmacLookup(rawToken);
  const token = await deps.tokenStore.findByLookupKey(lookup);

  if (!token) return { active: false };

  const now = Math.floor(Date.now() / 1000);
  if (
    token.revokedAt != null ||
    now >= token.expiresAt ||
    (token.notBefore != null && now < token.notBefore)
  ) return { active: false };

  const grant = await deps.grantStore.findById(token.grantId);
  if (!grant || grant.revokedAt != null) return { active: false };

  if (!deps.mayInspect(rsIdentity, token)) return { active: false };

  return {
    active: true,
    client_id: token.clientId,
    sub: token.subjectId ?? undefined,
    scope: token.scopes.join(" "),
    aud: token.audiences,
    iss: deps.issuer,
    exp: token.expiresAt,
    nbf: token.notBefore ?? undefined
  };
}
```

Đây chỉ là pseudocode. `hmacLookup` cần tương thích với cơ chế version/key rotation, còn introspection thật phải kiểm loại token, client/grant, các chính sách AS, TLS, input và metadata có thể tiết lộ cho từng RS. Không coi `grantStore` hoặc `tokenStore` bị lỗi kết nối giống như “không tìm thấy”: **không bắt lỗi backend rồi trả active=true**.

## 9. Thu hồi token phía server

Thu hồi có thể thay đổi trạng thái mà **không đổi chuỗi token**. Ví dụ AS ghi `revoked_at`:

```sql
UPDATE opaque_access_tokens
SET revoked_at = NOW(),
    version = version + 1
WHERE token_id = :authorized_token_id
  AND revoked_at IS NULL;
```

Đây là câu lệnh minh họa **sau khi caller đã được xác thực/phân quyền**. Nếu update 0 dòng, không phản hồi công khai theo cách làm lộ token có tồn tại hay không. Theo [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html), revocation endpoint có ngữ nghĩa giúp hạn chế dò token và phạm vi thu hồi phải tuân theo loại token/chính sách AS.

**Revocation cần idempotent:** thu hồi một token hai lần không làm token trở lại active. Nếu token bị thu hồi trước `nbf`, việc đến thời điểm kích hoạt sau đó cũng không được khôi phục nó.

### Token state và grant state

Một token có thể `revoked_at = null` nhưng vẫn bất hoạt vì **grant bị thu hồi**, **client bị khóa**, **session/subject policy thay đổi**, hoặc đã hết hạn. AS phải kiểm các phụ thuộc mà chính sách yêu cầu, không chỉ đọc một cột revoked.

```text
Token active theo policy AS:
  exists
  AND token.revoked_at IS NULL
  AND grant/client đủ điều kiện
  AND (nbf vắng mặt OR now >= nbf)
  AND now < exp
  AND điều kiện AS bổ sung đạt
```

RS vẫn phải kiểm audience, scope, thời gian và quyền nghiệp vụ (owner/tenant/ACL). `active: true` không đồng nghĩa “được phép mọi request”.

## 10. Dọn token hết hạn: retention và tombstone

Một access token quá `exp` không được sử dụng nữa; AS không nhất thiết phải thực hiện một job cập nhật `status=EXPIRED` đúng mốc. Hiệu lực có thể được tính bằng timestamp.

Có hai quyết định khác nhau:

- **Khi nào token ngừng hợp lệ:** ngay khi `now >= exp` hoặc sớm hơn vì thu hồi/policy.
- **Khi nào xóa dữ liệu khỏi storage:** theo retention, audit và yêu cầu pháp lý/vận hành.

Nếu xóa bản ghi ngay tại `exp`, một request introspection đến sau đó sẽ chỉ thấy “không tìm thấy” và vẫn trả `active: false`. Có thể giữ **tombstone** hoặc audit record một thời gian để hỗ trợ điều tra, nhưng không cần giữ bearer secret thô. Tombstone nên dùng internal ID và dữ liệu tối thiểu.

Một chính sách dọn dữ liệu cần:

1. Không bao giờ phục hồi token cũ khi tái tạo index/cache.
2. Không cho một lookup key cũ được tái sử dụng để gắn metadata token mới.
3. Phân biệt retention dữ liệu token với retention audit/log.
4. Bảo vệ backup và bản sao dữ liệu đã hết hạn.
5. Bảo đảm dọn dữ liệu không làm thất lạc các sự kiện thu hồi quan trọng trước khi hết cửa sổ kiểm toán.

**TTL ở database không phải cơ chế authorization thay thế việc kiểm `exp`**. Một job cleanup trễ không có nghĩa token còn được chấp nhận.

## 11. Backend client phải lưu token có thể lấy lại

AS cần xác minh token, nhưng một backend OAuth client cần **trình chính giá trị token** cho RS:

```http
GET /orders/123 HTTP/1.1
Host: api.example.com
Authorization: Bearer <opaque-access-token>
```

Nếu backend chỉ lưu `HMAC(access_token)`, nó không thể dựng lại access token từ HMAC để gửi request. Vì thế có hai hình thức lưu phổ biến:

**A. Chỉ giữ trong bộ nhớ** khi token ngắn hạn, có thể xin lại với client credentials:

```text
Process memory:
  access_token = <secret>
  expires_at = ...
  audience = Orders API

Database:
  có thể không cần lưu bearer token
```

**B. Lưu bền ciphertext** khi cần duy trì phiên hoặc token phải sống qua restart, ví dụ refresh token trong BFF:

```text
Database:
  session_id_hash
  encrypted_access_token
  encrypted_refresh_token
  encryption_key_version
  access_expires_at
  token_version
  user_or_grant_binding
```

Mục tiêu là **mã hóa có xác thực** (*authenticated encryption*, ví dụ AES-GCM) với khóa được quản lý ngoài database và ràng buộc ciphertext với đúng tenant/session. Không chỉ Base64-encode token rồi gọi là mã hóa.

### Vì sao lưu refresh token còn nhạy cảm hơn?

Refresh token thường có thời gian tồn tại dài hơn access token và có thể được dùng để xin access token mới. Nếu bị đánh cắp, hậu quả có thể kéo dài hơn một access token sắp hết hạn. Vì vậy:

- Chỉ cấp refresh token nếu luồng và chính sách thực sự cần.
- Mã hóa khi client phải khôi phục giá trị gốc.
- Giới hạn quyền đọc theo session/user/client; không chia sẻ chéo tenant.
- Có vòng đời rotation và phát hiện sử dụng lại theo chính sách.
- Thu hồi khi logout, thiết bị bị mất hoặc có sự cố cần vô hiệu grant.

**Không lưu refresh token raw vào database chỉ vì “đây là backend”.** Backend cũng có thể bị xâm nhập, backup cũng có thể bị sao chép.

## 12. BFF giữ token trên server và cấp cookie phiên cho browser

Một **Backend for Frontend (BFF)** có thể giữ access/refresh token ở máy chủ, còn browser chỉ giữ cookie phiên (hoặc một session credential theo kiến trúc).

```mermaid
sequenceDiagram
    autonumber
    participant B as Browser
    participant F as BFF Backend
    participant Store as Session / Token Store
    participant AS as Authorization Server
    participant RS as Orders API

    B->>F: Đăng nhập qua luồng OAuth đã bảo vệ
    F->>AS: Authorization code exchange + client auth
    AS-->>F: Access/refresh token
    F->>Store: Lưu token theo session, bảo vệ mã hóa
    F-->>B: Set-Cookie: session (HttpOnly, Secure, SameSite)
    B->>F: GET /my/orders + session cookie
    F->>Store: Lấy token session hợp lệ
    F->>RS: GET /orders + Bearer opaque access token
    RS-->>F: Dữ liệu theo quyền
    F-->>B: Response đã được kiểm soát
```

BFF giúp giảm việc access token xuất hiện trong JavaScript của browser. Nhưng cookie phiên vẫn là credential có thể bị lạm dụng nếu hệ thống bảo vệ yếu.

Kiểm soát quan trọng:

- `HttpOnly` giúp JavaScript không đọc trực tiếp cookie, không loại bỏ mọi tác động của XSS.
- `Secure` chỉ gửi cookie qua HTTPS.
- `SameSite` hỗ trợ giảm rủi ro một số CSRF; thao tác nhạy cảm vẫn cần chính sách CSRF phù hợp.
- Session ID phải đủ entropy, được rotate khi đăng nhập/thay quyền theo chính sách và không nằm trong URL.
- Session mapping phải liên kết đúng subject/tenant/client và thời hạn.
- Logout xóa session phía BFF; nếu yêu cầu vô hiệu token/grant tại AS, phải **thực hiện revocation riêng**.
- Không trả raw token từ BFF cho browser trong JSON/API debugging.

### Session ID và token không nên là một

Cookie `sid` của BFF nên là **một secret ngẫu nhiên riêng** chỉ dùng tại BFF, không tái sử dụng chính access token làm cookie. Việc này giúp phân tách phạm vi tin cậy, hỗ trợ rotate session và ngăn web request thông thường đưa bearer token tới các thành phần không cần thiết.

## 13. Mã hóa token có thể lấy lại: yêu cầu tối thiểu

Nếu cần lưu token ở backend, hệ thống có thể dùng **envelope encryption**:

1. Sinh hoặc lấy **Data Encryption Key (DEK)** cho một phạm vi dữ liệu phù hợp.
2. Dùng thuật toán AEAD được hỗ trợ (ví dụ AES-256-GCM) để mã hóa token.
3. Bảo vệ DEK bằng Key Encryption Key (KEK) trong KMS/HSM hoặc cơ chế tương đương.
4. Lưu ciphertext, nonce/IV, authentication tag, key version và wrapped DEK nếu thiết kế dùng envelope.
5. Giải mã chỉ trong workload đã xác thực và được phân quyền, ngay trước lúc cần trình token.

```text
Database record:
  session_ref
  ciphertext
  nonce
  auth_tag
  wrapped_data_key
  key_version
  expires_at

Key management:
  KMS / HSM / key service
  KHÔNG lưu plaintext KEK cùng database
```

**Dùng AEAD và xác thực ciphertext.** Không dùng một phép XOR tự chế, AES-ECB, hay encryption không xác thực khiến attacker có thể chỉnh ciphertext mà hệ thống không phát hiện.

**Nonce của AES-GCM phải là duy nhất đối với cùng một khóa** theo yêu cầu của thuật toán. Không dùng timestamp hay session ID làm nonce tùy tiện. Dùng thư viện bảo mật và API đã được kiểm thử, có quy tắc rõ về sinh nonce.

### Associated Data (AAD)

Để chống tráo ciphertext giữa các record/tenant, có thể gắn metadata như:

```text
AAD = "oauth-token:v1" + tenant_id + session_internal_id + token_type
```

AAD được xác thực nhưng không nhất thiết được mã hóa. Khi giải mã phải dùng **đúng AAD**; nếu ciphertext từ tenant A bị sao chép sang tenant B, xác thực AEAD sẽ thất bại. Định dạng nối AAD cần được mã hóa không mơ hồ (ví dụ fields có độ dài hoặc cấu trúc chuẩn), không chỉ cộng chuỗi tùy ý.

Mã hóa at rest **không** bảo vệ hoàn toàn khi process được phép giải mã đã bị chiếm quyền. Kẻ tấn công có thể gọi cùng KMS hoặc lấy token sau khi process giải mã. Vì vậy phải có least privilege, phân tách workload, egress policy và giám sát truy cập khóa.

## 14. Ví dụ Node.js lưu token đã mã hóa tại backend

Đây là ví dụ kỹ thuật về **phép mã hóa/giải mã**, không phải một hệ thống quản lý khóa đầy đủ. Trong production, `key` phải được cung cấp an toàn bởi KMS/secret manager, gắn với key version; không hardcode hoặc ghi key vào log.

```javascript
import { randomBytes, createCipheriv, createDecipheriv } from "node:crypto";

// key: 32 byte từ key management tin cậy, KHÔNG lưu cùng ciphertext.
// aad: Buffer encoding canonical của tenant/session/token type.
function encryptToken(rawToken, key, aad) {
  const nonce = randomBytes(12); // Nonce 96 bit, unique dưới mỗi key.
  const cipher = createCipheriv("aes-256-gcm", key, nonce);
  cipher.setAAD(aad);

  const ciphertext = Buffer.concat([
    cipher.update(rawToken, "utf8"),
    cipher.final()
  ]);

  return {
    ciphertext: ciphertext.toString("base64"),
    nonce: nonce.toString("base64"),
    tag: cipher.getAuthTag().toString("base64")
  };
}

function decryptToken(record, key, aad) {
  const nonce = Buffer.from(record.nonce, "base64");
  const decipher = createDecipheriv("aes-256-gcm", key, nonce);
  decipher.setAAD(aad);
  decipher.setAuthTag(Buffer.from(record.tag, "base64"));

  const plaintext = Buffer.concat([
    decipher.update(Buffer.from(record.ciphertext, "base64")),
    decipher.final()
  ]);

  return plaintext.toString("utf8");
}
```

**Lưu ý bảo mật của ví dụ:**

- Đây là **mô tả primitive**, không gồm validation độ dài key, format record, canonical AAD, xử lý phiên bản khóa, quotas, backup, per-record DEK hay giới hạn số lần mã hóa một khóa.
- Đoạn mã trả token dạng string; runtime có thể tạo bản sao trong memory mà không đảm bảo xóa được hoàn toàn. Nếu cần mức bảo vệ cao hơn, cân nhắc thiết kế hạn chế plaintext lifetime và key operation trong phần cứng.
- Không dùng một khóa mã hóa toàn hệ thống vô hạn; cần key hierarchy và rotation phù hợp.
- Nếu `decipher.final()` thất bại, **không** trả token fallback chưa xác thực hoặc bỏ qua authentication tag.
- Chỉ giải mã sau khi đã xác minh session/tenant/điều kiện đọc credential.

## 15. Refresh token rotation và cạnh tranh giữa các backend replica

Nếu BFF dùng refresh token rotation, mỗi lần refresh thường nhận **refresh token mới** và token cũ không còn được dùng theo chính sách. Nếu hai replica cùng đọc refresh token cũ rồi cùng gửi:

```text
Replica A đọc refresh_token R1.
Replica B đọc refresh_token R1.

A gọi /token với R1 -> thành công, nhận R2.
B gọi /token với R1 -> có thể bị từ chối hoặc kích hoạt reuse detection.
```

Điều này có thể khiến phiên bị thu hồi hoặc người dùng phải đăng nhập lại. Cần cơ chế đồng bộ đúng mức:

- Lock theo session/grant hoặc compare-and-swap với phiên bản token record.
- Khi một replica refresh thành công, cập nhật ciphertext và version **atomic**.
- Replica đến sau đọc record mới thay vì thử dùng refresh token cũ.
- Định nghĩa cách xử lý AS timeout sau khi đã tiêu thụ refresh token nhưng response bị mất.
- Không bỏ qua reuse detection hoặc cố phát lại token cũ chỉ để “chữa” race.

Một mẫu CAS ở storage:

```sql
UPDATE client_token_sessions
SET encrypted_access_token = :new_access_cipher,
    encrypted_refresh_token = :new_refresh_cipher,
    access_expires_at = :new_expiry,
    version = version + 1
WHERE session_id = :session_id
  AND version = :previous_version;
```

**CAS chỉ là một phần của giải pháp.** Nếu hai replica đã đồng thời gửi refresh token cũ **trước** khi CAS được thực hiện, update version ở DB chưa ngăn được request thứ hai tới AS. Phải **điều phối trước khi gửi** request refresh (lock, lease hoặc single-flight phân tán), rồi cập nhật state có kiểm soát.

Nếu hệ thống chỉ dùng `client_credentials` và không cấp refresh token, logic refresh token rotation này **không áp dụng**; backend có thể xin access token mới bằng credential hợp lệ.

## 16. Chọn database, key-value store hay cache?

Không có công nghệ lưu trữ bắt buộc cho opaque token; lựa chọn phụ thuộc lưu lượng, SLA, chính sách thu hồi, mô hình dữ liệu và chi phí.

| Công nghệ/vai trò | Phù hợp | Rủi ro cần quản lý |
| --- | --- | --- |
| **Relational DB** | Quan hệ token–grant–client, transaction, audit, thu hồi atomic | Bottleneck truy vấn, index, sharding/replica lag |
| **Key-value store** | Lookup theo HMAC key, TTL, throughput cao | Consistency, atomic multi-key update, persistence, eviction |
| **In-memory distributed cache** | Giảm latency introspection | Cửa sổ trạng thái cũ; cache miss/stale; không nên làm nguồn sự thật duy nhất nếu không có thiết kế phù hợp |
| **Encrypted client token DB** | BFF/server cần khôi phục access/refresh token | Quản lý encryption key, AAD, phiên, rotation |
| **Memory cache trong process** | Access token ngắn hạn tại backend | Dữ liệu mất khi restart, đồng bộ refresh giữa replica |
| **External secret manager** | Client secret và encryption keys | Availability, RBAC, bootstrap/lease, rotation |

### Khi dùng Redis hoặc KV có TTL

TTL có thể xóa bản ghi token gần `exp`, nhưng không thay thế logic tính `active`. Nếu bản ghi bị mất do eviction trước expiry, token thường trở thành **không tìm thấy/inactive** tại AS; hệ thống cần quyết định đây là chấp nhận được hay là sự cố availability.

Không cài đặt cache như nguồn sự thật rồi để dữ liệu tự “hồi sinh” khi cluster failover hoặc restore snapshot cũ. Nếu cần revocation mạnh, đọc trạng thái phải đủ mới và có tính nhất quán đã được cam kết.

### Với dữ liệu nhiều tenant

Nếu lưu session/token của nhiều tenant chung hạ tầng, phải kiểm **tenant isolation** trước khi đọc/giải mã. HMAC lookup hoặc một ID ngẫu nhiên không thay thế phân quyền tenant. Cần tránh để tenant A có thể đoán session ID hoặc dùng ciphertext của tenant B qua lỗi truy vấn thiếu điều kiện.

## 17. RS cache introspection không phải lưu quyền vô hạn

Một RS có thể gọi AS trên mỗi request, hoặc cache kết quả introspection trong thời gian ngắn. Response chuẩn theo RFC 7662 có thể cung cấp:

```json
{
  "active": true,
  "client_id": "storefront-web",
  "sub": "customer-42",
  "scope": "orders:read",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "nbf": 1893492000,
  "exp": 1893492900
}
```

Một chiến lược cache:

```text
cache_key = HMAC(cache_key_secret, issuer || RS || raw_token)
cache_value = verified_introspection_metadata
ttl = max(0, min(configured_ttl, exp - now - safety_margin))
```

Đây là biểu thức thiết kế; việc nối issuer/RS/token phải không mơ hồ và cache key secret cần được bảo vệ. Khi `exp` không có dù policy cần, RS không được tự đoán thời hạn; có thể từ chối hoặc áp dụng hợp đồng khác đã xác định.

**Tại mỗi request, dù cache hit vẫn cần kiểm**:

- `active` và trạng thái cache còn hợp lệ;
- issuer và audience **của chính RS**;
- `exp`, `nbf` và ràng buộc sender nếu có;
- scope cho endpoint;
- quyền owner, tenant, ACL và trạng thái tài nguyên.

Không cache một cờ `authorized=true` chung cho tất cả endpoint/resource. Một token có `orders:read` đúng audience chưa chắc được đọc đơn của khách hàng khác.

### Cửa sổ thu hồi trễ

```text
10:00:00  RS introspect T -> active=true, cache 20 giây.
10:00:05  AS commit revoked_at cho T.
10:00:10  RS còn dùng cache active=true.
10:00:20  RS cache hết TTL, introspect -> active=false.
```

Nếu sản phẩm yêu cầu thu hồi trong 5 giây, cache 20 giây **không có invalidation đáng tin cậy** không đáp ứng. TTL, replication lag và thời điểm commit thu hồi phải được đo thực tế.

Nếu AS trả `active: false` cho token pending trước `nbf`, **negative cache quá dài** cũng có thể làm RS tiếp tục từ chối sau khi token đã được kích hoạt. Phải có policy riêng cho caching inactive.

## 18. Multi-region: trạng thái lưu và trạng thái quan sát khác nhau

Khi AS nhiều replica, database nhân bản đa vùng và RS có cache riêng, có thể xuất hiện:

```mermaid
flowchart TB
    ASW[AS Writer / Primary] --> DB[(Token State Primary)]
    DB -->|Replication| RDB[(Read Replica)]
    DB -->|Invalidation event| E[Event Bus]
    RDB --> ASR[AS Introspection Replica]
    ASR --> C1[RS Cache Region A]
    ASR --> C2[RS Cache Region B]
    E -.->|Có thể đến trễ| C1
    E -.->|Có thể đến trễ| C2
```

Các loại độ trễ:

1. **DB replication lag:** lệnh thu hồi đã commit ở primary nhưng replica còn dữ liệu cũ.
2. **AS cache lag:** AS lưu sẵn trạng thái active và chưa invalidated.
3. **RS cache lag:** RS giữ response introspection active trước thu hồi.
4. **In-flight request:** request đã qua authorization trước khi AS commit thu hồi.

Vì vậy cần xác định:

- Nguồn sự thật của trạng thái token/grant là gì?
- Đường introspection có yêu cầu strong read sau revocation không?
- Mục tiêu thời gian thu hồi là tối đa bao nhiêu?
- Cơ chế invalidation có retry/ack/reconciliation không?
- Nếu event bus mất sự kiện, TTL hữu hạn có đảm bảo dừng trạng thái cũ không?
- Nếu replica mất kết nối, RS có fail closed hay có cache còn hạn được phép dùng?

Không thể hứa “opaque token thu hồi tức thì trên mọi server” chỉ vì AS lưu trạng thái tập trung. **Thiết kế nhất quán và caching quyết định thời gian quan sát thực tế.**

## 19. Fail closed khi storage hoặc AS gặp sự cố

Một số lỗi thường gặp:

| Sự cố | Điều thành phần thực sự biết | Hành động đúng hướng |
| --- | --- | --- |
| AS không ghi được token record khi cấp | Token chưa có trạng thái đáng tin | Không trả secret chưa commit |
| AS không đọc được token store | Không xác minh được token active | Không trả `active: true` dựa trên phỏng đoán |
| AS không đọc được grant state bắt buộc | Thiếu dữ kiện hiệu lực | Fail closed hoặc báo lỗi hạ tầng phù hợp |
| RS introspection nhận `{"active":false}` hợp lệ | AS xác minh token inactive | RS từ chối, thường `401 invalid_token` |
| RS introspection HTTP `401` do credential RS sai | Credential RS–AS sai | Lỗi tích hợp, không quy kết token client sai |
| RS introspection timeout, không có cache hợp lệ | Chưa biết token active | RS fail closed, thường `503` hoặc mã hạ tầng thích hợp |
| BFF không giải mã được access token | Chưa có credential có thể dùng | Không gửi ciphertext hoặc token lỗi cho RS |
| BFF không lấy được refresh token hợp lệ | Không thể làm mới session | Xử lý phiên/đăng nhập theo policy, không tự tạo token |
| Cache vượt `exp` | Dữ kiện hết hạn | Không sử dụng |
| Kho secret/KMS không sẵn sàng | Không giải mã được token cần dùng | Giới hạn retry, dùng bản hợp lệ chỉ nếu policy cho phép; không bỏ encryption |

**Fail closed** không có nghĩa mọi lỗi đều phải biến thành HTTP `401`. Phải phân biệt token **đã được xác minh là inactive** với tình trạng **không có bằng chứng mới do lỗi hạ tầng**. Mã `503` có thể phù hợp để báo lỗi tạm thời cho client, tránh bắt người dùng refresh/đăng nhập lại khi lỗi thực tế nằm ở AS hoặc DB.

Đừng chuyển sang “chấp nhận token có định dạng đúng” khi AS lỗi. Một chuỗi 43 ký tự Base64URL hoặc prefix `at_` không chứng minh token tồn tại hay có quyền.

## 20. Bảo vệ hệ thống lưu và dữ liệu vận hành

Lưu token phía server không tự động an toàn nếu quản trị thiếu kiểm soát. Cần bảo vệ ở nhiều lớp:

| Lớp | Rủi ro | Biện pháp |
| --- | --- | --- |
| **Database** | Lộ table/token metadata hoặc ciphertext | RBAC, encryption, network isolation, patching |
| **Key management** | KMS/DEK/HMAC key bị truy cập trái phép | Workload identity, role tối thiểu, audit, rotation |
| **Service process** | Memory dump, remote code execution | Cô lập workload, giảm quyền, hạn chế dump/log |
| **App logs/traces** | Bearer token trong header hoặc POST body | Redaction trước khi ghi, retention hạn chế |
| **Backup/replica** | Bản sao plaintext hoặc snapshot cũ | Encrypt, phân quyền, kiểm retention/restore |
| **Admin console** | Operator đọc token của tất cả user | Không hiển thị raw token, audit quyền |
| **CI/CD** | Secret hoặc token trong build cache/log | Secret injection runtime, scan, chặn commit |
| **Cross-tenant API** | Truy vấn session thiếu tenant predicate | Tenant isolation + authz tại API/DB |
| **Cache** | Dữ liệu token/subject bị đọc từ tenant khác | Phân quyền, key namespace, mã hóa khi phù hợp |

Đừng log nguyên header `Authorization` hoặc body `token=<opaque-token>` khi xử lý introspection, và đừng đặt raw token làm label trong metric vì vừa rò bí mật vừa gây cardinality rất lớn.

Ví dụ audit an toàn:

```json
{
  "event": "opaque_token_revoked",
  "request_id": "req-48af",
  "token_ref": "internal-token-913",
  "grant_ref": "internal-grant-610",
  "reason_code": "user_logout",
  "state_version": 3,
  "occurred_at": "2030-01-01T10:12:05Z"
}
```

`token_ref` ở đây là **ID nội bộ không thể dùng làm bearer token**. Tránh log lookup key nếu không có nhu cầu; dù không phải raw token, nó vẫn là định danh nhạy cảm và có thể dùng để liên kết hoạt động.

## 21. Rotation khóa HMAC lookup: bẫy quan trọng

Nếu AS **chỉ lưu HMAC(raw_token)**, nó **không còn raw token để tính lại HMAC bằng khóa mới**. Do đó **không thể đơn giản đổi khóa lookup và rehash toàn bộ bản ghi cũ** từ dữ liệu sẵn có.

Giả sử:

```text
Token đã cấp: T
DB lưu: HMAC(K1, T)
AS thay khóa sang K2

Không có raw T:
  không thể tính HMAC(K2, T) từ HMAC(K1, T)
```

Các lựa chọn thiết kế:

1. **Keyring có version:** AS giữ K1 để tra token còn hạn, dùng K2 cho token mới; sau khi mọi token dùng K1 hết hạn và không còn cần tra cứu, loại bỏ K1 theo chính sách.
2. **Tính nhiều lookup key khi client trình token:** AS có thể thử một số khóa phiên bản còn được phép theo cách có giới hạn; chọn đúng record rồi áp policy. Tránh chi phí tuyến tính vô hạn theo số phiên bản.
3. **Buộc thu hồi và cấp lại:** khi có sự cố nghiêm trọng với K1, không giữ khóa cũ để tiếp tục phục vụ token; cần thu hồi các token liên quan và yêu cầu cấp mới.

Có thể dùng một **prefix phiên bản công khai** trong token do AS thiết kế để chọn khóa nhanh hơn, nhưng prefix không đóng góp entropy và không thay thế xác minh token. Mọi thay đổi định dạng phải có kế hoạch tương thích.

Đối với **mã hóa có thể giải mã** tại BFF, vòng đời KEK/DEK khác: ciphertext có thể được **rewrap** khi giữ được DEK và quyền KMS, hoặc giải mã/mã hóa lại có kiểm soát. Không đánh đồng rotation của encryption key với rotation của HMAC lookup key.

## 22. Các lỗi thiết kế phổ biến

### 22.1. AS lưu raw bearer token và cấp quyền đọc database quá rộng

Nếu DB bị sao chép, attacker có thể có ngay bearer token còn hạn. Nên dùng lookup hash/HMAC với token đủ entropy, hạn chế quyền và bảo vệ backup. Không thể chỉ dựa vào database encryption nếu một tài khoản có quyền đọc plaintext table.

### 22.2. BFF chỉ lưu hash access token

Hash không thể đảo ngược. BFF cần trình bearer token chính xác để gọi RS. Hãy lưu ciphertext có thể giải mã hoặc token trong memory được bảo vệ, tùy nhu cầu tồn tại qua restart.

### 22.3. Dùng Base64 để “mã hóa” refresh token

Base64 không phải encryption; ai có chuỗi có thể decode. Token cần lưu bền ở backend phải được mã hóa có xác thực và quản lý khóa độc lập.

### 22.4. Sử dụng client secret làm khóa mã hóa token

Client secret và encryption key là credential có vòng đời/ủy quyền khác nhau. Chia sẻ khóa làm tăng blast radius và gây khó rotation. Dùng key management và key separation.

### 22.5. Coi TTL của Redis là expiry duy nhất

Cleanup có thể trễ hoặc bản ghi vẫn còn trong cache. RS/AS phải kiểm `exp` khi xác minh, không dựa vào việc key đã biến mất chưa.

### 22.6. Cache introspection vô hạn vì AS có lúc mất mạng

Điều này khiến revoked token tiếp tục được chấp nhận. TTL phải hữu hạn và theo mục tiêu thời gian thu hồi.

### 22.7. Refresh token rotation chỉ dùng CAS sau khi gọi AS

Hai replica vẫn có thể đồng thời sử dụng refresh token cũ, gây reuse detection. Phải phối hợp **trước khi gửi** refresh request.

### 22.8. Đặt access token trong cookie trực tiếp cho browser

BFF nên dùng session cookie riêng thay vì gửi raw bearer token cho trình duyệt, trừ khi có một mô hình bảo mật được thiết kế và đánh giá cụ thể. Token phải đến đúng audience; cookie/session phải chống CSRF và các lỗi quản lý phiên.

### 22.9. Không kiểm tenant khi giải mã token record

Cùng một database có thể chứa ciphertext hợp lệ của tenant khác. Phải kiểm authorization trên session/tenant **trước khi** gọi KMS để lấy plaintext.

### 22.10. Coi `active: true` từ AS là đủ cho mọi request

Introspection chỉ cung cấp trạng thái/metadata token; RS vẫn phải kiểm issuer, audience, scope, thời gian, binding và quyền của đối tượng.

## 23. Ví dụ kiến trúc đầy đủ: Orders API và checkout BFF

Giả sử nền tảng thương mại điện tử có:

```text
Issuer:                https://auth.example.com
BFF:                   https://shop.example.com
Orders Resource Server: https://api.example.com/orders
Audience:              https://api.example.com/orders
Scope:                 orders:read
Access token TTL:      15 phút
Refresh token:         Có, theo grant và policy
```

### Giai đoạn A – Đăng nhập và lưu phiên

1. Browser thực hiện luồng OAuth được bảo vệ; BFF đổi authorization code theo grant hợp lệ.
2. AS phát access token opaque ngẫu nhiên; token store của AS chỉ lưu lookup key và metadata.
3. BFF giữ raw access/refresh token **mã hóa hoặc trong bộ nhớ theo nhu cầu**, gắn với session riêng.
4. Browser chỉ nhận session cookie an toàn; không nhận raw access token.

### Giai đoạn B – Gọi Orders

1. Browser gửi cookie phiên cho BFF.
2. BFF xác minh session, tenant và expiry; lấy token có thể khôi phục.
3. BFF trình Bearer token đến Orders API qua HTTPS.
4. Orders RS introspect token qua credential **của chính RS**, nhận trạng thái.
5. Orders RS kiểm audience/scope/expiry, rồi kiểm owner của đơn hàng.
6. Nếu tất cả đạt, RS trả dữ liệu; BFF trả response phù hợp cho browser.

### Giai đoạn C – Token hết hạn

BFF dùng refresh token hợp lệ để xin access token mới, cập nhật encrypted record **atomic**, điều phối refresh giữa replica và không dùng lại token refresh đã bị tiêu thụ. Nếu không có refresh token, client cần grant mới theo chính sách.

### Giai đoạn D – Logout hoặc thu hồi

BFF xóa/invalidates session nội bộ; đồng thời gọi revocation endpoint theo chính sách để AS vô hiệu những token/grant liên quan. RS sẽ ngừng chấp nhận token khi có trạng thái mới, có thể bị trễ theo cache.

### Giai đoạn E – AS hoặc token store lỗi

Nếu AS không xác minh được token mới và Orders RS không có cache hợp lệ theo policy, request phải **fail closed**. Nếu BFF không giải mã được token phiên, nó không được gửi dữ liệu khác hoặc bypass authentication.

| Nơi | Ví dụ dữ liệu lưu | Điều tuyệt đối tránh |
| --- | --- | --- |
| **AS token store** | `HMAC(T) → aud, scope, exp, revoked, grant` | DB plaintext chứa T nếu không có nhu cầu |
| **BFF token store** | `session_ref → ciphertext(T), ciphertext(refresh), version` | Lưu token trong JavaScript bundle/browser log |
| **Browser** | `session cookie` | Client secret/refresh token BFF thô |
| **RS cache** | `HMAC(T) → verified introspection + TTL` | Cache quyền vô hạn hoặc bỏ audience |
| **Audit** | `token_ref`, `request_id`, `event_code` | Raw token, client secret, session cookie |

## 24. Ma trận kiểm thử server-side token storage

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| AS cấp token, DB commit thành công | Token mới introspect được sau commit |
| AS insert DB thất bại | Không trả raw token chưa có trạng thái |
| HMAC lookup key trùng unique index | Không ghi đè record; sinh token khác hoặc fail an toàn |
| AS DB bị đọc trái phép | Không có bearer token thô trực tiếp trong bảng |
| Introspection token tồn tại/active | AS trả metadata được phép |
| Token không tồn tại/expired/revoked | AS trả `active: false` cho request hợp lệ |
| AS không đọc được grant store | Không trả `active: true` do giả định |
| BFF lưu access token bằng hash một chiều | Test cho thấy không thể trình token; thiết kế phải dùng cơ chế khôi phục |
| BFF encrypt/decrypt đúng session và AAD | Khôi phục token chính xác khi được phép |
| Ciphertext bị sửa hoặc tráo tenant | Giải mã AEAD thất bại |
| KMS key sai hoặc đã bị vô hiệu | Không trả plaintext/token fallback |
| Browser kiểm response BFF | Không xuất raw access/refresh token |
| Cookie thiếu Secure/HttpOnly/SameSite | Security test/chính sách phát hiện |
| Hai BFF replica refresh đồng thời | Chỉ một refresh dùng token cũ; replica kia nhận state mới |
| Refresh rotation response bị mất | Xử lý phiên an toàn, không retry mù gây reuse |
| AS thu hồi token trong khi RS có cache | Đo độ trễ thu hồi, kiểm TTL/invalidation |
| Cache RS hết TTL hoặc token qua exp | Không được tiếp tục cấp quyền |
| RS thấy audience của API khác | Từ chối |
| Token có scope nhưng user sai tenant | Từ chối ở tầng phân quyền nghiệp vụ |
| HMAC key rotation với token cũ còn hạn | Lookup qua keyring/version hoặc thu hồi có chủ đích |
| Encrypted token key rotation | Giải mã/rewrap đúng version, audit access |
| Hệ thống restore backup cũ | Không hồi sinh revoked token theo mô hình recovery |
| AS/Redis timeout | Fail closed, có cảnh báo và retry có giới hạn |
| Log/tracing/metric chạy qua request thật | Không chứa raw bearer token hoặc credential |
| Xóa token hết hạn | Introspection tiếp tục inactive; audit retention đúng |

Đặc biệt nên kiểm **đọc lại từ storage thật**, **restart process**, **khả năng thay phiên bản khóa** và **race condition**. Unit test chỉ chạy hàm hash/encrypt không chứng minh được toàn bộ luồng lưu trữ–phát hành–introspection–thu hồi.

## 25. Checklist triển khai production

### Phân tách trách nhiệm

- [ ] Biết rõ AS lưu **reference/state** còn client backend lưu **bearer token có thể sử dụng** khi cần.
- [ ] Không dùng một cơ chế hash cho mọi loại token bất kể nhu cầu khôi phục.
- [ ] Không dùng client secret như access token hoặc encryption key.
- [ ] Browser trong mô hình BFF chỉ nhận session credential thích hợp, không nhận raw token backend.

### Authorization Server

- [ ] Sinh opaque token bằng CSPRNG đủ entropy.
- [ ] Lưu lookup hash/HMAC thay vì raw token khi không cần raw.
- [ ] Bảo vệ HMAC key, quản lý phiên bản và rotation.
- [ ] Ghi token state atomic trước khi trả token.
- [ ] Kiểm `nbf`, `exp`, revocation, grant/client policy mỗi lần cần xác minh.
- [ ] Introspection xác thực caller, trả metadata tối thiểu, không rò thông tin inactive.
- [ ] Có transaction/concurrency policy cho cấp token và revocation.

### OAuth backend/BFF

- [ ] Chỉ lưu token khi có mục đích sử dụng rõ; dùng memory khi phù hợp.
- [ ] Token lưu bền được mã hóa bằng AEAD, bảo vệ key bằng KMS/secret manager.
- [ ] Ràng buộc dữ liệu theo session/tenant/loại token, không cho đọc chéo.
- [ ] Cookie phiên có HttpOnly, Secure, SameSite và CSRF policy phù hợp.
- [ ] Refresh rotation được điều phối trước request đến AS, update state atomic.
- [ ] Logout, token revocation và xóa session được định nghĩa riêng, không nhầm lẫn.

### Resource Server, cache và vận hành

- [ ] Cache introspection có TTL không vượt `exp` và SLA thu hồi.
- [ ] Phân biệt `active: false` với lỗi HTTP/timeout.
- [ ] RS kiểm audience, scope, expiry, sender binding và quyền nghiệp vụ.
- [ ] Có định nghĩa consistency/replication và invalidation cho nhiều vùng.
- [ ] Không log token, refresh token, cookie phiên, client secret hoặc key.
- [ ] Audit bằng ID nội bộ, theo dõi lỗi DB/KMS và độ trễ thu hồi.
- [ ] Backup/restore không làm revoked token bị tái chấp nhận do trạng thái cũ.
- [ ] Có incident response cho leak token, key compromise và lỗi phân quyền DB.

## 26. Câu hỏi tự kiểm tra

**1. Vì sao Authorization Server thường không cần lưu raw opaque access token?**

Vì AS chỉ cần **tra cứu bản ghi và xác minh trạng thái** từ token được client/RS trình. Với random handle đủ mạnh, AS có thể tính lookup hash/HMAC và lưu metadata liên kết.

**2. Vì sao BFF không thể chỉ lưu SHA-256 của access token?**

BFF cần gửi **đúng raw access token** cho RS. Hash một chiều không thể phục hồi chuỗi bearer; phải lưu token trong memory hoặc ciphertext có thể giải mã.

**3. HMAC lookup và encryption key có giống nhau không?**

Không. HMAC tạo định danh một chiều để lookup, còn encryption key cho phép giải mã ciphertext; nên tách khóa và vòng đời.

**4. Token AS đã commit nhưng client không nhận được response do mạng lỗi. Có nên gửi lại cùng authorization code để cấp thêm token không?**

Không tự nới quy tắc grant. Authorization code là loại credential dùng một lần; cần xử lý retry theo giao thức/hợp đồng phù hợp, có thể để token orphan tự hết hạn.

**5. Tại sao TTL Redis không thay thế kiểm `exp`?**

Vì TTL là cơ chế dọn dữ liệu, có thể trễ hoặc cache còn record; tính hiệu lực phải kiểm thời gian và trạng thái token.

**6. Vì sao BFF thường lưu session cookie riêng thay vì access token trong cookie?**

Để browser không trực tiếp giữ bearer token dành cho RS, giảm nguy cơ lộ và tách ranh giới phiên web với quyền API; session cookie vẫn phải bảo vệ an toàn.

**7. Có thể lưu refresh token bằng Base64 thay vì mã hóa không?**

Không. Base64 chỉ đổi cách biểu diễn, không giữ bí mật. Nếu cần lưu bền raw refresh token để dùng lại, phải bảo vệ bằng mã hóa và phân quyền.

**8. Vì sao CAS sau khi nhận refresh response chưa đủ để ngăn race?**

Vì hai replica có thể đã đồng thời gửi **cùng refresh token cũ** tới AS trước CAS. Cần điều phối trước request refresh.

**9. Một RS cache `active: true` rồi AS thu hồi token. RS từ chối khi nào?**

Khi cache bị invalidated/hết TTL hoặc khi RS bắt buộc xác minh lại; đó là cửa sổ thu hồi trễ phải đo và giới hạn.

**10. Nếu chỉ còn HMAC(K1, T) trong DB mà không có raw T, có thể đổi sang HMAC(K2, T) cho mọi record offline không?**

Không. Không thể suy raw T từ HMAC cũ. Cần keyring/dual lookup có giới hạn hoặc thu hồi và cấp token mới.

**11. Access token active, đúng audience và scope nhưng đối tượng thuộc tenant khác. RS có được cho phép không?**

Không. RS phải kiểm quyền nghiệp vụ và tenant isolation, không chỉ token metadata.

**12. Secret manager hoặc KMS outage có phải lý do chuyển sang lưu token plaintext hoặc bỏ kiểm authorization không?**

Không. Hệ thống cần fail closed hoặc chỉ dùng dữ liệu/credential **còn hợp lệ theo policy**; không hạ chuẩn bảo mật để che lỗi hạ tầng.

## 27. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749.html): các thành phần AS/RS/client, grant, token endpoint và access token.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): bearer credential, bảo vệ trong HTTP và các mã lỗi.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): xác minh trạng thái, metadata, giới hạn công bố và caching.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): thu hồi token, bảo vệ endpoint và ngữ nghĩa revocation.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): ràng buộc token với resource/audience cụ thể.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): thực hành bảo mật hiện đại, hạn quyền và refresh token rotation.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html) và [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449.html): giảm khả năng replay token bị đánh cắp.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): phân quyền, vòng đời secret, rotation và audit.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): bảo vệ phiên, cookie và session lifecycle.
- [NIST SP 800-57 Part 1 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): nguyên tắc quản lý khóa mật mã.

> **Ghi nhớ:** **Lưu token phía server không phải một thao tác duy nhất**. Authorization Server thường lưu **HMAC/hash lookup và trạng thái opaque token**, backend/BFF giữ **token có thể khôi phục** khi cần gửi request, còn Resource Server chỉ nên **cache metadata introspection** với TTL và chính sách thu hồi rõ ràng. Phân biệt hash với encryption, bảo vệ khóa ngoài dữ liệu, cấp token sau commit, thu hồi một chiều, chống race condition và kiểm issuer/audience/scope/expiry/ACL ở RS là các yếu tố giúp hệ thống an toàn mà vẫn vận hành được khi có nhiều dịch vụ, replica và sự cố.
