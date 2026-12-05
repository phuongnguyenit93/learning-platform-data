# Hash token khi lưu: bảo vệ opaque access token trong kho trạng thái OAuth 2.0

## 1. Vì sao cần hash token trước khi lưu?

Trong OAuth 2.0, **access token** là credential Client gửi tới **Resource Server (RS)** để yêu cầu quyền truy cập API. Với **bearer token**, bên nào có giá trị token thường có thể thử sử dụng token đó trong phạm vi quyền còn hiệu lực; không cần biết mật khẩu của người dùng. Nếu hệ thống lưu nguyên văn access token trong database và database bị đọc trái phép, kẻ tấn công có thể lấy những token còn hiệu lực rồi gửi chúng tới RS.

Với **opaque access token** kiểu *reference token*, **Authorization Server (AS)** thường quản lý một bản ghi trạng thái cho từng token. Một bản ghi có thể chứa định danh Client, chủ thể, scope, audience, thời hạn, grant và trạng thái thu hồi. Bản thân token gửi cho Client nên là **chuỗi ngẫu nhiên, khó đoán, không nhúng dữ liệu nhạy cảm**.

Thay vì lưu chuỗi token thô:

```text
KHÔNG NÊN:
access_token = "otk_example_sensitive_bearer_value"
client_id    = "orders-dashboard"
scope        = "orders.read"
revoked      = false
```

AS có thể lưu **giá trị băm hoặc HMAC dùng làm khóa tra cứu**:

```text
NÊN CÂN NHẮC:
token_lookup_digest = HMAC-SHA-256(server_secret, raw_token)
client_id           = "orders-dashboard"
scope               = "orders.read"
revoked_at          = null

Giá trị raw_token chỉ được gửi cho Client khi phát hành
và có mặt tạm thời tại điểm AS cần xác minh.
```

Khi RS introspect token, AS **băm lại giá trị RS gửi** để tìm bản ghi. Như vậy, nếu kẻ tấn công chỉ lấy được bảng trạng thái token, họ không dễ có ngay **giá trị bearer token dùng được để gọi API**.

**Giới hạn quan trọng:** Hash token khi lưu **không bảo vệ token đã bị lộ trên đường truyền, trong log, tại Client, trong bộ nhớ tiến trình hoặc qua một AS bị kiểm soát hoàn toàn**. Đây là một lớp **giảm thiểu tác động của sự cố lộ kho lưu trữ**, không phải thay thế TLS, xác minh scope/audience, thu hồi hay bảo vệ ứng dụng.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, nguyên tắc này liên hệ trực tiếp với **opaque token, introspection (RFC 7662), token expiration, revocation, caching và khả năng chịu lỗi**.

## 2. Phân biệt hash token, mã hóa token và ký token

Ba khái niệm mật mã thường bị trộn lẫn:

| Kỹ thuật | Tính chất | Phù hợp với mục tiêu nào? |
| --- | --- | --- |
| **Hash mật mã** (ví dụ SHA-256) | Một chiều; từ token tạo digest cố định | Tra cứu hoặc so khớp token ngẫu nhiên, không cần lấy lại token gốc |
| **HMAC** (ví dụ HMAC-SHA-256) | Hàm băm có khóa bí mật phía AS | Tạo digest tra cứu có ràng buộc với khóa của AS |
| **Mã hóa có thể giải mã** (ví dụ AEAD) | Có khóa thì giải mã lại dữ liệu gốc | Khi hệ thống thực sự **cần phục hồi** dữ liệu bí mật |
| **Chữ ký số/MAC trên nội dung token** | Xác minh tính toàn vẹn/nguồn phát hành theo giao thức | Dùng cho token có cấu trúc và cơ chế xác minh thích hợp |

**Hash không phải mã hóa**: không có phép giải mã SHA-256 hoặc HMAC để lấy lại token. **Base64URL cũng không phải mã hóa**; nó chỉ biến byte thành một dạng văn bản thuận tiện.

Với một **opaque reference token**, AS thường **không cần khôi phục token gốc** từ database. AS chỉ cần kiểm tra token Client/RS vừa cung cấp có khớp bản ghi nào không. Vì vậy lưu digest một chiều có thể rất phù hợp.

Ngược lại, **JWT access token có chữ ký** thường được RS xác minh bằng chữ ký và claim; nó không bắt buộc phải có một bản ghi stateful tương ứng. Hash JWT vào database chỉ trở nên cần thiết nếu hệ thống muốn **denylist/allowlist, giám sát hoặc trạng thái thu hồi** theo token; việc đó là một lựa chọn kiến trúc, không phải yêu cầu phổ quát của OAuth.

## 3. Hash token giúp chống được loại sự cố nào?

Giả sử có hai tình huống:

### Tình huống A — kẻ tấn công chỉ đọc được bản sao database token

Nếu database lưu `raw_access_token`, bản sao đó có thể chứa các bearer credential còn hoạt động. Nếu database chỉ lưu digest của token **được tạo ngẫu nhiên với entropy đủ lớn**, kẻ tấn công không thể thực tế suy ngược token từ digest bằng brute force trong mô hình đe dọa thông thường.

### Tình huống B — kẻ tấn công có quyền thực thi mã trong tiến trình AS

Tiến trình AS phải xử lý token thô khi cấp token và khi nhận introspection. Kẻ tấn công đã kiểm soát tiến trình có thể đọc token ở bộ nhớ, sửa logic, gọi kho bí mật hoặc can thiệp vào phản hồi. **Chỉ hash database không ngăn được kiểu xâm nhập này**.

| Sự cố | Lưu digest thay raw token giúp gì? | Còn cần biện pháp gì? |
| --- | --- | --- |
| Backup database bị đọc trái phép | Giảm khả năng chuyển trực tiếp bản ghi thành bearer token dùng được | Phân quyền, mã hóa backup, retention, audit |
| Người vận hành có quyền query bảng token | Giảm việc nhìn thấy token thô | RBAC, kiểm soát truy cập dữ liệu, giám sát truy vấn |
| Access log chứa bearer token | **Không giải quyết** | Redact log, không gửi token qua URL |
| Token bị lấy từ browser/XSS | **Không giải quyết** | Kiến trúc lưu trữ Client, CSP/XSS controls, hạn chế lifetime |
| Kết nối HTTP không có TLS | **Không giải quyết** | HTTPS/TLS và kiểm tra chứng chỉ |
| AS process hoặc khóa HMAC bị chiếm | Chỉ bảo vệ một phần, tùy quyền kẻ tấn công | Phòng vệ ứng dụng, secret manager, cô lập workload |
| RS cache metadata `active:true` quá lâu | **Không giải quyết** | TTL, invalidation, ngân sách thu hồi |
| AS cấp scope/audience quá rộng | **Không giải quyết** | Least privilege, kiểm tra grant/resource và authorization tại RS |

**Không được đánh đồng “database chỉ chứa hash” với “hệ thống đã không còn lưu thông tin nhạy cảm”.** Bản ghi liên kết token–người dùng–Client–scope–audience có thể chứa dữ liệu nhạy cảm hoặc cho phép theo dõi hoạt động, dù không chứa giá trị token gốc.

## 4. Điều kiện tiên quyết: token gốc phải khó đoán

Một hash mạnh **không cứu được token gốc dễ đoán**. Ví dụ:

```text
KHÔNG AN TOÀN:
token = SHA256("user-123")
token = base64("user-123:" + timestamp)
token = "access_" + sequential_database_id
```

Trong những ví dụ này, kẻ tấn công có thể thử các user ID, timestamp hoặc số tuần tự để đoán token. Hash thêm lần nữa khi lưu database **không tự bổ sung entropy** cho giá trị Client đang sử dụng.

Một mô hình phù hợp với opaque reference token là sinh **giá trị ngẫu nhiên từ CSPRNG**. Ví dụ Node.js:

```javascript
import { randomBytes } from "node:crypto";

function issueRandomOpaqueToken() {
  // 32 byte ngẫu nhiên, tương đương 256 bit entropy danh nghĩa.
  const randomValue = randomBytes(32).toString("base64url");
  return "otk_" + randomValue;
}
```

**32 byte/256 bit là lựa chọn minh họa, không phải độ dài bắt buộc được RFC 6749 ấn định.** Cần đánh giá nguồn ngẫu nhiên, mức entropy, giới hạn độ dài token và mô hình rủi ro. Tiền tố cố định `otk_` có thể giúp nhận diện vận hành, nhưng **không chứng minh** token thuộc issuer, audience hoặc loại quyền nào.

**Đầu vào có entropy cao** chính là lý do một digest nhanh như SHA-256 hoặc HMAC-SHA-256 có thể phù hợp để tra cứu opaque token. Với **mật khẩu người dùng** có entropy thường thấp, phải dùng cơ chế lưu mật khẩu phù hợp như Argon2id/scrypt/bcrypt theo điều kiện hệ thống, không áp dụng nguyên xi thiết kế hash token ngẫu nhiên.

## 5. SHA-256 hay HMAC-SHA-256 khi lưu token?

Có hai hướng thiết kế phổ biến cho token đủ ngẫu nhiên:

### 5.1. Digest không khóa

```text
lookup_digest = SHA256(raw_token)
```

Ưu điểm: đơn giản, deterministic, tra cứu bằng index dễ dàng và không phải quản lý khóa HMAC bổ sung. Với token có entropy đủ lớn, kẻ tấn công biết digest vẫn không thể thực tế tìm giá trị raw token bằng cách đoán ngẫu nhiên.

Giới hạn: digest cũng có thể trở thành một **định danh ổn định** dùng để liên kết log, bản ghi và môi trường nếu bị công bố. Nếu token tạo yếu hoặc bị đoán từ không gian nhỏ, SHA-256 không ngăn kẻ tấn công tự băm các giá trị ứng viên.

### 5.2. HMAC có khóa bí mật phía AS

```text
lookup_digest = HMAC_SHA256(lookup_key, raw_token)
```

Ưu điểm: bổ sung một bí mật ở phía AS. Kẻ tấn công chỉ có bản sao database nhưng **không có `lookup_key`** khó xác minh các token ứng viên theo cách tính digest giống AS. Thiết kế này còn cho phép tách domain bằng cách đưa **purpose/issuer/token type** vào đầu vào HMAC.

Giới hạn: phải bảo vệ và xoay vòng khóa, triển khai cùng khóa một cách an toàn giữa các AS instance được phép và quản lý các bản ghi cũ khi đổi khóa. Nếu khóa bị lộ, lớp bảo vệ có khóa giảm đi; nếu token gốc cũng bị lộ thì hash ở database không thể ngăn sử dụng.

| Tiêu chí | SHA-256 của token ngẫu nhiên | HMAC-SHA-256 với khóa AS |
| --- | --- | --- |
| Tra cứu equality qua index | Có | Có |
| Không lưu raw token | Có | Có |
| Cần quản lý khóa bổ sung | Không | **Có** |
| Bảo vệ trước brute force token entropy cao | Có, nếu RNG và độ dài đạt yêu cầu | Có, cộng lớp khóa |
| Nếu token sinh từ giá trị dễ đoán | Vẫn có thể bị dictionary attack | HMAC giúp chống kiểm tra offline khi khóa chưa lộ, nhưng **không sửa token yếu** |
| Rotation khóa | Không áp dụng cho hàm SHA-256 đơn thuần | Cần thiết kế key version/migration |

**Không có yêu cầu OAuth 2.0 bắt buộc dùng HMAC-SHA-256 cho mọi opaque token.** Lựa chọn phải dựa vào threat model, tính phức tạp vận hành, nguồn entropy và yêu cầu compliance của hệ thống.

## 6. Vì sao không hash token giống mật khẩu người dùng trong mọi trường hợp?

Mật khẩu người dùng thường do con người chọn, có không gian tìm kiếm nhỏ. Một hàm dẫn xuất khóa chậm, memory-hard và dùng salt riêng giúp giảm tốc độ đoán mật khẩu offline. Trái lại, opaque access token được sinh đúng bằng CSPRNG có thể mang hàng trăm bit ngẫu nhiên, nên **không cần làm chậm phép kiểm tra chỉ để chống dictionary attack không khả thi**.

Trong một hệ thống có hàng nghìn introspection request/giây, dùng Argon2id cho mỗi lần tra token có thể:

- Tăng latency và CPU/memory của AS;
- Khiến endpoint introspection dễ bị lạm dụng để gây quá tải nếu rate limit không đủ;
- Làm khó cách tra cứu qua index nếu mỗi bản ghi có salt khác nhau mà request chỉ cung cấp token thô.

**Điểm phân biệt:**

| Bí mật | Nguồn entropy | Hướng bảo vệ khi lưu |
| --- | --- | --- |
| Mật khẩu do người dùng chọn | Thường thấp/khó dự đoán mức entropy | Password hashing có salt và cost thích hợp |
| Opaque access token ngẫu nhiên 256 bit | Cao nếu CSPRNG đúng | Digest/HMAC tra cứu có thể phù hợp |
| Refresh token ngẫu nhiên entropy cao | Cao nếu CSPRNG đúng | Digest/HMAC tương tự, cộng trạng thái rotation và bảo mật lưu trữ |
| Mã OTP 6 chữ số hoặc code người dùng dễ đoán | Không gian nhỏ | Chống brute force trực tuyến, giới hạn thử và cơ chế lưu có khóa; không coi nó như token entropy cao |

Nếu một hệ thống phát “token” từ dữ liệu thấp entropy, phải **sửa quy trình phát hành** và đánh giá giới hạn online/offline. Đừng dùng một thuật toán chậm để hợp thức hóa thiết kế credential có thể đoán hoặc chấp nhận được quá nhiều lần.

## 7. Luồng cấp phát, lưu hash và introspection

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant A as Authorization Server
    participant S as Kho trạng thái
    participant R as Resource Server
    C->>A: Yêu cầu cấp access token theo grant hợp lệ
    A->>A: Kiểm tra Client, grant, scope, audience
    A->>A: Sinh opaque token bằng CSPRNG
    A->>A: Tính digest/HMAC của raw token
    A->>S: Lưu digest và metadata, không lưu raw token
    S-->>A: Commit thành công
    A-->>C: access_token = raw token
    C->>R: Authorization: Bearer raw token
    R->>A: POST /introspect với raw token, xác thực RS
    A->>A: Tính digest/HMAC cùng quy tắc
    A->>S: Tra bản ghi theo digest
    S-->>A: Metadata + trạng thái hiện hành
    A-->>R: active, scope, aud, exp được phép
    R->>R: Kiểm tra audience, scope, thời hạn và quyền dữ liệu
    R-->>C: Phản hồi API theo quyết định
```

**Chỉ trả token cho Client sau khi đã commit trạng thái cần thiết** theo hợp đồng phát hành, đặc biệt khi hệ thống có nhiều AS replica. Nếu token đã gửi cho Client nhưng vùng introspection khác chưa thể quan sát bản ghi, RS có thể nhận `active:false` dù token vừa cấp. Đó là bài toán **read-after-issue consistency**, không phải lý do để RS bỏ qua validation.

AS **không cần lưu lại raw token để trả introspection**: nó chỉ cần tính cùng digest từ token mà RS vừa gửi và tra metadata.

### Tại sao RS phải gửi giá trị token gốc tới AS?

RFC 7662 định nghĩa request introspection có trường `token` chứa token cần xác minh. Trong kiến trúc thông dụng, **RS gửi raw access token trong POST form body qua TLS**, kèm credential để AS xác thực RS. Không đổi trường `token` thành một hash tự tính nếu AS không có **hợp đồng riêng** cho việc đó: hai phía có thể dùng khác thuật toán, khóa hoặc domain separation; hơn nữa một “hash token” có thể vô tình trở thành credential dùng được nếu endpoint coi nó như token.

Lợi ích hash at rest nằm ở **kho lưu nội bộ**, không phải yêu cầu Client và RS thay đổi cú pháp bearer token theo RFC 6750.

## 8. Mô hình database: chỉ lưu khóa tra cứu và metadata

Ví dụ một bảng stateful **minh họa bằng SQL**, không phải schema bắt buộc của OAuth:

```sql
CREATE TABLE oauth_access_tokens (
    issuer_id          TEXT NOT NULL,
    token_kind         TEXT NOT NULL,
    digest_key_version TEXT NOT NULL,
    token_digest       BYTEA NOT NULL,
    client_id          TEXT NOT NULL,
    subject_ref        TEXT,
    grant_ref          TEXT,
    scope_value        TEXT NOT NULL,
    audience_id        TEXT NOT NULL,
    issued_at          TIMESTAMPTZ NOT NULL,
    expires_at         TIMESTAMPTZ NOT NULL,
    revoked_at         TIMESTAMPTZ,
    PRIMARY KEY (
        issuer_id, token_kind, digest_key_version, token_digest
    )
);

CREATE INDEX oauth_access_tokens_grant_idx
    ON oauth_access_tokens (issuer_id, grant_ref);
```

Những lưu ý:

1. **Không có cột `raw_access_token`.** Token được tạo tại AS và chỉ trả cho Client lúc cấp phát.
2. `token_digest` là dữ liệu nhị phân hoặc encoding cố định, phải đủ độ dài theo thuật toán; không truncate tùy tiện vì lý do tiết kiệm index.
3. `issuer_id` và `token_kind` giúp tổ chức trust domain và tránh trộn access/refresh token. Cách tách namespace phải thống nhất với đầu vào HMAC.
4. `digest_key_version` hỗ trợ quản trị khóa khi dùng HMAC; nếu dùng SHA-256 không khóa, vẫn có thể lưu phiên bản thuật toán/digest theo thiết kế.
5. `scope_value`, `subject_ref`, `grant_ref` và audience vẫn là **metadata có thể nhạy cảm**; phải có phân quyền, mã hóa backup, TTL/retention và audit.
6. Không giả định mọi hệ thống chỉ có một audience hoặc một grant reference; có thể cần bảng liên kết hay kiểu dữ liệu khác.

**Index equality giúp AS tra digest trong thời gian phù hợp**, thay vì quét toàn bộ bảng rồi băm từng token hoặc so sánh raw credential với tất cả bản ghi.

### Vì sao không dùng salt ngẫu nhiên riêng mỗi hàng rồi quét cả bảng?

Với password hashing, một salt riêng thường đi cùng bản ghi vì **tên tài khoản** cho phép tìm đúng hàng trước khi kiểm mật khẩu. Nhưng với opaque token chỉ là chuỗi ngẫu nhiên, AS có thể **không biết hàng nào** trước khi tra cứu; nếu mỗi hàng dùng salt riêng không có lookup ID, nó có thể phải quét hàng triệu bản ghi để thử.

Nếu cần salt per-record, có thể dùng cấu trúc **token gồm ID tra cứu không bí mật + verifier bí mật**, sau đó dùng ID để tìm bản ghi và xác minh verifier đã băm. Đây là một thiết kế khác, cần bảo vệ cả hai thành phần và không coi lookup ID là bằng chứng quyền.

## 9. Ví dụ Node.js: phát hành token và tính HMAC tra cứu

Ví dụ dưới đây sử dụng **CSPRNG và HMAC-SHA-256** cho opaque reference token. Các hàm quản lý database, issuer policy và secret manager là giao diện giả định; đoạn mã nhằm minh họa **luồng mã hóa credential khi lưu**, không phải thư viện OAuth hoàn chỉnh.

```javascript
import { randomBytes, createHmac } from "node:crypto";

// Kết quả secretManager.readKey() chỉ tồn tại tại backend AS
// có phân quyền; KHÔNG hardcode khóa vào source.
function calculateLookupDigest(rawToken, lookupKey, tokenKind) {
  if (typeof rawToken !== "string" || rawToken.length === 0) {
    throw new Error("invalid_token_value");
  }
  if (!["access", "refresh"].includes(tokenKind)) {
    throw new Error("invalid_token_kind");
  }

  // Domain separation: hai loại token không dùng cùng namespace.
  // Trong production có thể bổ sung issuer/tenant đã xác thực.
  const mac = createHmac("sha256", lookupKey);
  mac.update("oauth2-token-storage-v1:");
  mac.update(tokenKind);
  mac.update(":");
  mac.update(rawToken, "utf8");
  return mac.digest(); // Buffer 32 byte; lưu dưới dạng binary.
}

async function issueOpaqueAccessToken(grant, asContext) {
  const rawToken = "otk_" + randomBytes(32).toString("base64url");
  const keyVersion = asContext.currentLookupKeyVersion;
  const lookupKey = await asContext.secretManager.readKey(keyVersion);

  const digest = calculateLookupDigest(rawToken, lookupKey, "access");
  await asContext.store.insertAccessToken({
    tokenDigest: digest,
    digestKeyVersion: keyVersion,
    issuerId: grant.issuerId,
    clientId: grant.clientId,
    subjectRef: grant.subjectRef,
    scope: grant.allowedScope,
    audience: grant.allowedAudience,
    expiresAt: grant.expiresAt,
    revokedAt: null
  });

  // Chỉ trả raw token sau khi insert/commit thành công.
  return {
    access_token: rawToken,
    token_type: "Bearer",
    expires_in: grant.accessTokenLifetimeSeconds,
    scope: grant.allowedScope
  };
}
```

Trong code production, AS còn phải:

- Kiểm tra authorization grant, Client, scope/audience và thời hạn **trước khi cấp token**.
- Bảo đảm transaction/commit, uniqueness và xử lý lỗi phát hành đúng.
- Không log `rawToken`, digest hay khóa HMAC trong exception, trace hoặc metrics.
- Giới hạn thời gian token thô tồn tại trong bộ nhớ ở mức hợp lý của runtime.
- Xác định cách truy xuất khóa phiên bản hiện hành, fail closed nếu secret manager không khả dụng.
- Tách secret cho production/staging và trust domain; quản lý IAM để chỉ workload AS được phép tính digest.

**Không được lấy chính `access_token` trả cho Client làm HMAC key.** Khóa HMAC phải là secret riêng của AS, độc lập với token gốc và được quản lý theo vòng đời khóa.

## 10. Ví dụ tra token đã lưu hash khi introspection

Khi RS nhận opaque token từ Client, RS gửi giá trị đó tới AS qua **POST introspection**:

```http
POST /introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_random_reference_value&token_type_hint=access_token
```

AS xác thực RS, phân quyền caller, tính HMAC và tra bản ghi:

```javascript
async function lookupAccessToken(rawToken, asContext) {
  // Không cho caller chỉ định thuật toán hoặc khóa HMAC.
  const versions = asContext.acceptedLookupKeyVersions;

  for (const version of versions) {
    const key = await asContext.secretManager.readKey(version);
    const digest = calculateLookupDigest(rawToken, key, "access");

    const row = await asContext.store.findByDigest({
      issuerId: asContext.issuerId,
      tokenKind: "access",
      digestKeyVersion: version,
      tokenDigest: digest
    });
    if (row) return row;
  }
  return null;
}

async function introspectOpaqueAccessToken(rawToken, caller, ctx) {
  if (!ctx.isAuthorizedIntrospectionCaller(caller)) {
    throw new Error("introspection_caller_not_authorized");
  }

  const token = await lookupAccessToken(rawToken, ctx);
  if (!token) return { active: false };
  if (token.revokedAt || ctx.now() >= token.expiresAt) {
    return { active: false };
  }
  if (!ctx.grantAndClientStillAcceptable(token)) {
    return { active: false };
  }

  // Các điều kiện audience/sender-binding và dữ liệu trả về
  // còn phụ thuộc hợp đồng AS-RS và quyền của caller.
  return ctx.buildAuthorizedIntrospectionResponse(token, caller);
}
```

**Pseudocode không triển khai toàn bộ RFC 7662**; trong thực tế, các bước kiểm tra grant, time, scope, audience, sender-constraining, policy và quyền introspection có thể phức tạp hơn. Không trả metadata nhạy cảm cho một caller không có quyền. Nếu **khóa HMAC hoặc kho trạng thái không sẵn sàng**, AS phải xử lý như lỗi hạ tầng, không mặc định trả `active:true`.

Với HMAC nhiều phiên bản, vòng lặp trên số lượng khóa nên được **giới hạn chặt**. Không cho kẻ gọi tự cung cấp phiên bản khóa hoặc dữ liệu tùy ý khiến AS làm hàng nghìn lần HMAC/database lookup. Phải giới hạn độ dài token, tốc độ introspection, timeout và quyền của caller.

## 11. So sánh token và nguy cơ timing side-channel

Khi so sánh các credential hoặc digest trong ứng dụng, cách so sánh thiếu an toàn có thể làm thời gian phản hồi phụ thuộc số byte đầu trùng nhau. Đối với bí mật, khi cần tự so sánh trong bộ nhớ, nên dùng **hàm so sánh constant-time** thích hợp cho các chuỗi byte có độ dài đã xác minh.

```javascript
import { timingSafeEqual } from "node:crypto";

function equalDigest(a, b) {
  if (!Buffer.isBuffer(a) || !Buffer.isBuffer(b)) return false;
  if (a.length !== b.length) return false;
  return timingSafeEqual(a, b);
}
```

Tuy nhiên, với mô hình **tra cứu digest bằng index database**, AS thường tìm hàng theo một digest được tính từ token đầu vào; không nhất thiết có một phép `===` so sánh hai token thô trong code. Bản thân truy vấn tồn tại/không tồn tại có thể có khác biệt thời gian, nên **constant-time compare không phải biện pháp duy nhất**:

- Giới hạn kích thước token đầu vào và xử lý sai cú pháp;
- Bảo vệ endpoint introspection bằng xác thực/phân quyền caller;
- Rate limit và theo dõi thử đoán token;
- Không thông báo chi tiết “đúng prefix 8 byte” hoặc dữ liệu row;
- Dùng token ngẫu nhiên entropy cao để việc thử đoán không khả thi;
- Không đặt thuật toán HMAC hoặc trạng thái khóa vào lỗi công khai.

**Không khẳng định toàn bộ ứng dụng “constant-time” chỉ vì dùng `timingSafeEqual`.** Database, cache, I/O và các nhánh code khác vẫn có thể tạo side channel; cần đánh giá theo threat model thực tế.

## 12. Hash refresh token: cùng nguyên tắc, vòng đời phức tạp hơn

**Refresh token** là credential Client đưa đến token endpoint AS để xin access token mới. Nó thường có thời hạn/giá trị sử dụng khác access token, vì thế việc **không lưu raw refresh token** càng có ích khi có thể.

Ví dụ lưu trạng thái refresh token dưới dạng:

```text
refresh_digest    = HMAC-SHA-256(refresh_lookup_key, raw_refresh_token)
client_id         = "orders-dashboard"
grant_ref         = "grant-42"
family_ref        = "family-7"
issued_at         = ...
expires_at        = ...
consumed_at       = null
revoked_at        = null
successor_ref     = null
```

### Rotation phải nguyên tử

Trong **refresh token rotation**, AS có thể cấp refresh token mới và vô hiệu hóa token trước. Hash at rest **không tự chống replay**. AS phải đảm bảo một token chỉ được tiêu thụ thành công theo chính sách một lần, kể cả khi có hai request đồng thời.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Authorization Server
    participant S as Kho refresh token đã hash
    participant X as Bên giữ bản sao bị đánh cắp
    C->>A: grant_type=refresh_token, raw_refresh_1
    A->>S: Lookup hash(refresh_1)
    S-->>A: Bản ghi còn current và hợp lệ
    A->>S: Transaction: consume refresh_1, tạo digest(refresh_2)
    S-->>A: Commit thành công
    A-->>C: access token mới và refresh_2
    X->>A: Dùng lại raw_refresh_1
    A->>S: Lookup hash(refresh_1)
    S-->>A: Token đã consumed
    A-->>X: invalid_grant
    Note over A: Xử lý reuse/family theo chính sách
```

Để **phát hiện reuse**, AS thường cần giữ một lượng **trạng thái đã tiêu thụ** đủ lâu theo chính sách. Nếu xóa ngay digest của token cũ, AS có thể chỉ biết token không tồn tại, khó phân biệt một replay token cũ với token ngẫu nhiên không hợp lệ. Giữ tombstone/family link cần cân bằng phát hiện lạm dụng với thời hạn lưu và dữ liệu cá nhân.

Trong OAuth 2.0 Security Best Current Practice (RFC 9700), refresh token cấp cho **public Client** cần cơ chế bảo vệ chống replay phù hợp như **rotation hoặc sender-constraining**. Hash at rest chỉ bảo vệ bản ghi lưu trữ; nó **không thay thế** rotation, sender-constraining, giới hạn lifetime hoặc kiểm tra Client/grant.

## 13. Không trộn namespace giữa access token và refresh token

Nếu một giá trị được dùng làm **refresh token** lại bị nhầm ở endpoint nhận **access token**, hệ thống có thể phát sinh token confusion. Thiết kế lưu hash nên có **domain separation** rõ:

```text
digest_access  = HMAC(k_access,  "oauth:access:"  || raw_token)
digest_refresh = HMAC(k_refresh, "oauth:refresh:" || raw_token)
```

Có thể dùng **khóa tách biệt** hoặc cùng khóa với prefix mục đích khác nhau được thiết kế cẩn thận, cộng với **token kind** trong schema. Điều quan trọng là:

1. Introspection cho access token không vô tình xác nhận một refresh token.
2. Token endpoint refresh không coi access token là refresh token.
3. Không nhầm trạng thái `revoked_at`, `consumed_at`, scope và lifetime giữa hai loại token.
4. Các endpoint và quyền caller được phân tách theo mục đích.
5. Không dựa chỉ vào tiền tố hiển thị `otk_` hay `rt_` để thay thế xác minh bản ghi.

Ngay cả khi chuỗi token ngẫu nhiên có nguy cơ trùng cực thấp, **phân tách domain vẫn tăng rõ ràng về mô hình bảo mật và hạn chế lỗi triển khai**.

## 14. Quản lý và xoay vòng khóa HMAC

HMAC thêm một bí mật phía AS, vì vậy bài toán không còn chỉ là hash token. **Khóa HMAC tra cứu** phải được quản lý nghiêm ngặt:

- Sinh bằng CSPRNG qua cơ chế được phê duyệt, đủ độ dài;
- Lưu trong secret manager/KMS/HSM theo mô hình triển khai;
- Hạn chế workload được quyền dùng khóa; không gửi tới Client hoặc RS;
- Không đưa khóa vào source, image, Git, log, crash dump hoặc backup không được bảo vệ;
- Tách production/staging và các trust domain có yêu cầu cô lập;
- Có chủ sở hữu, audit, lịch rotation, kế hoạch revoke và khôi phục.

### 14.1. Vấn đề đặc biệt: không thể rehash offline khi không có raw token

Giả sử database chỉ lưu:

```text
digest_v1 = HMAC(key_v1, raw_token)
```

Muốn chuyển sang:

```text
digest_v2 = HMAC(key_v2, raw_token)
```

AS **không thể tính `digest_v2` chỉ từ `digest_v1`** nếu không có token gốc. Đây là hệ quả chủ ý của hash một chiều.

Do đó, một kế hoạch rotation khả thi có thể là:

1. **Phát token mới bằng khóa v2** kể từ thời điểm chuyển đổi;
2. **Duy trì v1 ở trạng thái chỉ xác minh** cho những token cũ chưa hết hạn, trong một khoảng có giới hạn;
3. Khi Client/RS trình token cũ để xác minh, AS có thể tính digest theo v1 và, nếu cần, thực hiện **migration có kiểm soát** sang v2 trong transaction phù hợp;
4. Sau khi mọi token gắn v1 hết hạn/được thu hồi hoặc đã migrate, **ngừng chấp nhận và hủy v1** theo chính sách.

Nếu token cũ còn hạn rất dài và không bao giờ được trình để migrate, AS có thể phải giữ khóa v1 lâu hoặc chấp nhận **thu hồi/reissue token cũ** khi cần ngừng sử dụng v1. Không có phép thuật nào cho phép vừa bỏ khóa v1 ngay lập tức vừa xác minh các digest HMAC v1 không thể tính lại.

### 14.2. Nếu khóa v1 bị lộ

Đây là tình huống khác **rotation định kỳ**. Khi một khóa HMAC bị lộ, lớp bảo vệ bổ sung trước offline guessing bị suy giảm. Nếu token đều ngẫu nhiên đủ mạnh, digest vẫn khó bị đảo ngược; nhưng phải điều tra khả năng kẻ tấn công cũng có quyền vào AS, database hoặc token thô.

Cần có kế hoạch xử lý sự cố: giới hạn truy cập, chuyển phát hành sang khóa an toàn, đánh giá token còn hiệu lực, yêu cầu reissue/revoke khi cần và giám sát bất thường. **Không mặc định đổi khóa một cách mù quáng** khiến toàn bộ token chưa hết hạn không còn được tra cứu mà không có chiến lược migration.

## 15. Hash token có ngăn thu hồi hoặc hết hạn không?

Không. Hash chỉ thay **cách lưu và tìm token**. Trạng thái hoạt động vẫn phải được AS đánh giá dựa trên thời hạn, trạng thái thu hồi, grant, Client và các chính sách liên quan.

```text
function effective_active(token_record, now):
    return token_record exists
       AND token_record.revoked_at is null
       AND now < token_record.expires_at
       AND grant_and_client_still_allowed(token_record)
       AND other_AS_policy_conditions_hold(token_record)
```

AS có thể dùng cùng digest để cập nhật bản ghi khi **revoke**:

```sql
UPDATE oauth_access_tokens
SET revoked_at = CURRENT_TIMESTAMP
WHERE issuer_id = :issuer_id
  AND token_kind = 'access'
  AND digest_key_version = :key_version
  AND token_digest = :digest;
```

Trong thực tế, RFC 7009 định nghĩa **token revocation endpoint**; phạm vi ảnh hưởng lên token/grant liên quan tùy AS và chính sách. Khi AS chấp nhận yêu cầu revoke, nó có thể dùng raw token được cung cấp để tính digest và tìm bản ghi, không cần lưu raw token.

**Token hết hạn không cần một tiến trình chạy định kỳ cập nhật cột status để ngừng active.** Kiểm tra thời gian cần thực hiện ở điểm introspection và RS theo hợp đồng. Dọn bản ghi hết hạn là công việc retention; không phải điều kiện duy nhất để bảo đảm token không còn hiệu lực.

## 16. Tác động tới cache introspection ở Resource Server

Khi opaque token được kiểm tra thường xuyên, RS có thể cache kết quả introspection để giảm latency. Nhưng **cache không được biến digest token thành bằng chứng cấp quyền độc lập**.

Một cache key nội bộ có thể được tính từ token qua HMAC hoặc digest có bảo vệ, kèm trust context:

```text
cache_key = HMAC(cache_key_secret,
                 issuer || resource_server_identity ||
                 tenant_context || raw_access_token)
```

Thiết kế này giúp tránh đưa raw token vào cache key dễ bị in ra log, nhưng:

- Khóa cache cũng có thể là **định danh liên kết hoạt động**; không ghi lên dashboard công khai.
- Kết quả introspection có thể phụ thuộc issuer, RS caller, audience, tenant và policy, nên cache key phải chứa **đúng các chiều làm thay đổi kết quả**.
- Cache phải lưu metadata được phép, bảo vệ quyền đọc và tránh chia sẻ giữa các RS không cùng trust domain.
- Digest dùng trong cache có thể dùng **khóa khác với khóa HMAC của database**, để giảm blast radius.
- Cache hit không loại bỏ việc kiểm tra scope, audience, quyền trên bản ghi theo request.

### TTL và thu hồi

```text
if metadata.active is exactly boolean true:
    remaining = metadata.exp - now  # nếu exp có
    ttl = min(
        configured_positive_cache_ttl,
        remaining,
        revocation_staleness_budget,
        other_security_limits
    )
    cache_only_if_ttl_positive(ttl)
else:
    do_not_authorize()
```

Nếu `exp` là trường bắt buộc theo hợp đồng RS–AS nhưng response không có, RS phải từ chối. Nếu không bắt buộc, cần chính sách TTL bảo thủ hoặc không cache. **Không kéo dài cache hết TTL khi AS timeout**.

Một token đã bị revoke tại AS vẫn có thể được RS chấp nhận **trong thời gian cache dương còn hạn**. Hash token ở database **không rút ngắn độ trễ thu hồi** nếu cache và đồng bộ trạng thái chưa được thiết kế. Cần đo thời gian từ commit revoke đến khi mọi RS ngừng chấp nhận token.

## 17. Khả năng chịu lỗi: database, khóa HMAC hoặc AS không sẵn sàng

Thiết kế hash at rest tạo thêm một phụ thuộc nếu dùng HMAC: **AS cần truy cập khóa HMAC** để xác minh token. Ngoài database, có thể có secret manager/KMS và replication.

| Sự cố | Hệ quả | Hành vi phù hợp |
| --- | --- | --- |
| Database token state không truy cập được | AS không tra được token | Không tự trả `active:true`; phản hồi lỗi hạ tầng phù hợp |
| Khóa HMAC chưa được nạp/đã bị thu hồi | Không tính được digest đúng | Fail closed, cảnh báo vận hành, phục hồi khóa theo quy trình |
| AS replica chưa thấy token mới | Introspection có thể báo token không tồn tại | Sửa read-after-issue consistency; RS không tự bỏ validation |
| AS replica chưa thấy revoke | Có thể trả `active:true` từ trạng thái cũ | Hạn chế replica lag, chọn đọc phù hợp với SLO thu hồi |
| Cache RS còn active sau revoke | RS có thể cho phép trong TTL | TTL/invalidation và giám sát end-to-end |
| AS introspection timeout | RS không biết trạng thái hiện hành | Chỉ dùng cache còn hạn nếu policy cho phép; nếu không thì không cấp quyền |
| Rotation khóa triển khai dở | AS instance khác nhau tính digest theo version khác nhau | Rollout có phiên bản, giữ accepted key set nhất quán, test multi-instance |

**Lỗi hạ tầng phải được phân biệt với token thực sự không hoạt động.** AS có thể trả `active:false` cho token không tồn tại hoặc bị thu hồi theo RFC 7662; nhưng khi chính AS không đọc được database hoặc không nạp được khóa cần thiết, việc giả vờ đã kiểm tra thành công là không an toàn.

RS khi không xác minh được token và không có cache còn hiệu lực nên **fail closed**, có thể trả HTTP `503` theo hợp đồng API. Không dùng cơ chế “tạm chấp nhận mọi token” để bảo toàn uptime.

## 18. Lưu token trong Client và lưu hash tại AS là hai bài toán khác nhau

Một hiểu lầm là: “AS chỉ lưu hash thì Client cũng nên chỉ lưu hash”. Nhưng Client **phải có credential thật** để trình cho RS. Nếu chỉ lưu digest, Client không còn raw token để dùng theo giao thức, trừ khi hệ thống biến digest thành một credential mới — điều đó **không còn đạt mục tiêu giảm tác động rò rỉ** nếu digest được RS chấp nhận như token.

| Vị trí | Thứ được lưu hoặc sử dụng | Mục tiêu bảo vệ |
| --- | --- | --- |
| **Client backend** | Raw access/refresh token khi cần sử dụng | Secret manager/kho mã hóa, quyền truy cập hẹp, rotation và retention |
| **Browser/public Client** | Trạng thái token theo kiến trúc an ninh phù hợp | Giảm XSS, tránh URL/log, cân nhắc BFF/session |
| **AS token database** | Digest/HMAC + metadata | Giảm nguy cơ lấy raw token từ bản sao DB |
| **RS request handling** | Raw access token trong header/biến tạm thời | Không log, chỉ giữ khi cần xác minh |
| **AS introspection endpoint** | Raw token từ request, tính digest nội bộ | TLS, xác thực RS, không log body |
| **RS introspection cache** | Metadata đã xác minh, khóa cache được bảo vệ | TTL, audience/issuer isolation, revocation budget |

Nếu Client cần lưu refresh token lâu dài, có thể dùng kho bí mật/mã hóa nơi lưu theo mô hình threat của Client. **Hash at rest tại AS không đồng nghĩa mọi nơi khác đều có thể loại bỏ raw credential**.

### Chuyển token qua đường truyền

Client nên gửi bearer access token bằng `Authorization: Bearer <token>` qua HTTPS theo RFC 6750. Đưa token vào URL làm tăng nguy cơ lộ qua history, log, Referer, link và APM. RS dùng introspection có thể gửi raw token **trong POST form body** tới AS theo RFC 7662, bảo vệ kênh và tránh log. Đừng nhầm truyền token với cách lưu digest ở database.

## 19. Vấn đề định danh và tính riêng tư của digest

Digest token thường khó đảo ngược nếu raw token ngẫu nhiên mạnh. Nhưng một digest hoặc HMAC ổn định vẫn có thể **liên kết các sự kiện cùng token** trong khoảng thời gian nó được dùng.

Ví dụ nếu mọi bảng log, metric và APM cùng ghi nguyên `token_digest`, một bên có quyền đọc log có thể ghép lại tất cả request của một người dùng/Client, dù không thấy raw token.

Vì vậy:

- Không đặt digest/HMAC token thành **metric label** có cardinality cao.
- Không dùng `token_digest` làm request/trace ID công khai.
- Nếu điều tra sự cố cần token fingerprint, chỉ dùng trong hệ thống audit được bảo vệ, có mục đích và retention rõ.
- Tránh chia sẻ cùng một digest ổn định giữa nhiều tổ chức hoặc môi trường khi không cần thiết.
- Phân quyền, mã hóa dữ liệu, hạn chế backup và audit metadata vẫn phải thực hiện.

**Bảo vệ quyền riêng tư không chỉ là tránh đảo ngược digest**, mà còn là kiểm soát khả năng liên kết hành vi, truy cập metadata và thời gian dữ liệu được giữ.

## 20. Giám sát và audit cơ chế hash token

Một hệ thống lưu token bằng digest cần đo cả hiệu năng lẫn độ an toàn mà không ghi credential:

| Metric/audit gợi ý | Mục đích | Không nên làm |
| --- | --- | --- |
| `token_issue_total` | Số token phát hành theo issuer/Client/loại grant đã kiểm soát | Log raw access/refresh token |
| `token_lookup_latency_ms` | p50/p95/p99 thời gian băm và tra cứu | Log input token hoặc toàn bộ digest |
| `token_lookup_miss_rate` | Phát hiện sai key version, token không tồn tại hoặc abuse | Dùng token làm metric label |
| `lookup_key_version_usage` | Theo dõi token nào còn dựa vào khóa cũ ở mức tổng hợp | Công khai giá trị khóa HMAC |
| `lookup_key_load_failures` | Phát hiện secret manager/KMS lỗi | In khóa hoặc credential backend |
| `introspection_active_false_rate` | Xu hướng token inactive | Trộn với timeout thành “token invalid” |
| `refresh_reuse_detected_total` | Phát hiện rotation replay/race | Lưu raw refresh token trong event |
| `revocation_enforcement_delay_ms` | Từ AS revoke commit tới RS ngừng cho phép | Chỉ đo DB update rồi khẳng định token đã bị chặn |
| `as_replication_lag_ms` | Đánh giá độ mới của kho token/grant | Bỏ qua ảnh hưởng lên introspection cache |

Audit có thể ghi request ID, Client ID, issuer, grant reference và **phiên bản khóa** nếu thực sự cần, không ghi raw bearer token, refresh token hoặc khóa HMAC. Các chuỗi liên kết danh tính cần có phân quyền và giới hạn thời gian lưu.

### Báo động đặc biệt khi đổi khóa

Nếu ngay sau khi chuyển sang `key_v2`, `token_lookup_miss_rate` tăng mạnh ở một vùng AS, có thể các instance chưa cùng nạp accepted key set hoặc truy vấn dùng sai version. Cách sửa là **khôi phục cấu hình khóa/đường đọc tin cậy**; không được bỏ bước hash hoặc cho qua introspection để tạm giảm lỗi.

## 21. Kiểm thử cơ chế hash at rest và token validation

| Test | Cách kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Sinh token bằng CSPRNG | Kiểm tra luồng phát hành và nguồn RNG | Không dựa vào timestamp/user ID/`Math.random()` |
| Không lưu raw token | Kiểm tra schema, mẫu bản ghi và backup trong môi trường test | Không có raw bearer token ở bảng trạng thái |
| Digest deterministic | Cùng token, cùng khóa và token kind | Tạo cùng digest |
| Domain separation | Cùng raw value nhưng token kind khác | Digest access và refresh khác nhau |
| Thay đổi một byte token | Token bị sửa ký tự | Không tra ra bản ghi cũ |
| Lookup bằng index | Kiểm tra query plan và khóa index | Không quét toàn bộ bảng token |
| Token không tồn tại | Raw token ngẫu nhiên lạ | AS trả `active:false` khi xác minh thành công |
| Token hết hạn | `expires_at` đã qua | AS coi token inactive |
| Token bị revoke | `revoked_at` đã đặt | AS không trả token active |
| Grant/Client bị khóa | Bản ghi token còn nhưng grant không hợp lệ | Token không được chấp nhận theo chính sách |
| Sai issuer/audience | Token thuộc trust domain/resource khác | RS từ chối, không lấy scope làm bằng chứng |
| Missing/corrupt HMAC key | AS không thể tính digest | Báo lỗi hạ tầng, không `active:true` |
| Rotation khóa v1 → v2 | Có token cũ, token mới và các AS instance | Cả hai được tra đúng trong cửa sổ chuyển đổi được phép |
| Loại bỏ v1 | Token v1 đã hết hạn/reissue hoặc revoke | Không còn phụ thuộc khóa v1 theo kế hoạch |
| Replica chưa thấy token mới | Introspect ngay sau phát hành | Tuân thủ read-after-issue contract, không cấp quyền từ RS theo suy đoán |
| Replica chưa thấy revoke | Cho AS-2 đọc trạng thái trễ | Không vượt SLO revoke đã cam kết |
| Hai refresh đồng thời | Cùng raw refresh token được gửi hai lần | Một lần consume hợp lệ theo chính sách, kiểm tra nguyên tử |
| Refresh token replay | Dùng lại token đã tiêu thụ | AS từ chối và thực thi reuse policy |
| Dữ liệu log/tracing | Gọi issue/introspection/revoke thành công và thất bại | Không lộ raw token, HMAC key hoặc digest khi không cần thiết |
| RS cache hết TTL | AS timeout/`5xx` sau cache miss | RS fail closed, không hồi sinh metadata |
| Introspection caller sai | RS credential không hợp lệ | AS không tiết lộ metadata, không cấp quyền |
| Token trong URL | Client gửi `?access_token=...` | RS tuân thủ policy từ chối URL bearer token |

Nên có **unit test** cho thuật toán digest, **integration test** với AS/kho token thật và **end-to-end test** từ Client → RS → introspection → AS, kể cả cache, revoke và nhiều AS instance. Chỉ chứng minh digest không chứa token rõ nghĩa **chưa đủ** để nói hệ thống token an toàn.

## 22. Tình huống thực tế: lộ bản sao database của nền tảng bán hàng

Một nền tảng có:

- `orders-dashboard` dùng opaque access token có thời hạn 15 phút;
- `orders-api` xác minh token qua introspection;
- AS có hai instance và database lưu token state;
- RS cache kết quả introspection dương tối đa 20 giây.

### Phương án A: database lưu raw token

```text
token_value = "otk_secret_raw_ABC"
scope       = "orders.read"
audience    = "https://orders-api.example.test"
expires_at  = 15:15
```

Nếu một bản backup lúc 15:05 bị lộ, người có quyền truy cập backup có thể lấy token thô `otk_secret_raw_ABC` và thử dùng tới khi nó hết hạn hoặc bị chặn. Mức thiệt hại phụ thuộc scope, audience, quyền trên dữ liệu, thời gian còn sống và các ràng buộc sender.

### Phương án B: database chỉ lưu HMAC digest

```text
token_digest = HMAC_SHA256(lookup_key, raw_token)
scope        = "orders.read"
audience     = "https://orders-api.example.test"
expires_at   = 15:15
```

Khi **chỉ backup database** bị lộ và **lookup_key không bị lộ**, bản sao không trực tiếp cung cấp một bearer token mà kẻ tấn công có thể gửi tới RS. Nếu raw token được sinh bằng CSPRNG đủ mạnh, việc đoán raw token từ digest là không khả thi theo threat model thông thường.

Tuy nhiên, metadata scope/audience/subject vẫn có thể cần được xử lý như dữ liệu nhạy cảm. Nếu kẻ tấn công còn truy cập được log chứa header `Authorization`, lợi ích hash at rest bị hạn chế vì raw token có thể đã lộ qua đường khác.

### Những câu hỏi đội thiết kế phải trả lời

1. Trong trường hợp **chỉ mất database backup**, hash at rest đã giảm rủi ro cụ thể nào?
2. Nếu **AS và lookup_key cùng bị lộ**, cần đánh giá lại phạm vi sự cố ra sao?
3. Tại sao nhóm vận hành vẫn cần thu hồi token/grant trong những tình huống nhất định thay vì chỉ đổi khóa HMAC?
4. Nếu AS rotate khóa trong lúc token 15 phút còn sống, làm sao tránh việc introspection đột nhiên trả `active:false` do mất khả năng lookup?
5. Nếu RS cache dương 20 giây sau khi revoke, tại sao việc dùng HMAC không giúp RS phát hiện ngay?
6. Scope `orders.read` và audience `orders-api` giúp giới hạn tác động nếu raw token thực sự bị đánh cắp thế nào?

## 23. Những hiểu lầm cần tránh

1. **“Hash token tại database nghĩa là token không còn là bí mật.”** Sai. Giá trị raw bearer token vẫn phải được bảo vệ.
2. **“Dùng Base64URL để lưu token là đã hash.”** Sai. Base64URL là encoding có thể đảo ngược.
3. **“Bất kỳ chuỗi nào cũng an toàn nếu băm bằng SHA-256.”** Sai. Đầu vào dễ đoán vẫn có thể bị dictionary attack.
4. **“Opaque token luôn phải lưu bằng HMAC, tiêu chuẩn OAuth bắt buộc.”** Không. HMAC là lựa chọn kiến trúc, không phải điều kiện bắt buộc của RFC 6749.
5. **“Hash access token là đủ để chống replay của refresh token.”** Sai. Refresh rotation/sender-constraining xử lý replay theo mô hình riêng.
6. **“RS nên gửi hash thay vì raw token tới introspection để an toàn hơn.”** Không theo RFC 7662 mặc định; phải có hợp đồng riêng nếu thay đổi.
7. **“Dùng Argon2id cho mọi opaque token sẽ luôn an toàn hơn.”** Không mặc nhiên, vì token entropy cao và lưu lượng introspection có yêu cầu hiệu năng.
8. **“Mất database hash không còn hậu quả nào.”** Sai. Metadata, định danh và quyền vẫn có thể bị lộ.
9. **“Đã hash rồi thì log header Authorization cũng được.”** Sai. Log raw token là đường rò credential riêng.
10. **“Có thể rehash HMAC-v1 sang HMAC-v2 chỉ từ digest-v1.”** Không thể vì hash một chiều.
11. **“Thay lookup key làm mọi token cũ tự được bảo vệ và vẫn tra được.”** Sai. Cần chính sách migration hoặc reissue/revoke.
12. **“Hash at rest giúp thu hồi có hiệu lực tức thì.”** Sai. Cache introspection và replica lag vẫn ảnh hưởng.
13. **“`active:true` là đủ để cấp quyền.”** Sai. RS vẫn kiểm tra issuer, audience, scope và quyền trên bản ghi.
14. **“Digest không đảo được thì có thể đăng lên metrics công khai.”** Không. Digest có thể cho phép liên kết hoạt động và rò thông tin vận hành.
15. **“Có hash token thì Client không cần giữ token gốc.”** Sai. Client vẫn cần credential để gọi RS theo giao thức.

## 24. Câu hỏi tự kiểm tra

1. Vì sao lưu raw bearer access token trong database làm tăng thiệt hại khi bản sao database bị lộ?
2. Hash mật mã khác mã hóa hai chiều và Base64URL như thế nào?
3. Vì sao một opaque token cần CSPRNG và entropy đủ lớn ngay cả khi AS lưu digest?
4. Khi nào SHA-256 digest có thể phù hợp? HMAC-SHA-256 thêm lợi ích và trách nhiệm gì?
5. Vì sao không nhất thiết dùng password hashing chậm cho một access token ngẫu nhiên 256 bit?
6. Nếu AS chỉ lưu digest, nó tra token từ request introspection ra sao?
7. Tại sao cách lưu salt riêng từng bản ghi có thể gây khó lookup khi token không có ID tách biệt?
8. Domain separation giữa access token và refresh token giúp tránh lỗi gì?
9. Hash refresh token có tự ngăn replay không? Cần trạng thái rotation nào?
10. Vì sao HMAC key rotation cần kế hoạch giữ khóa v1, migration, revoke hoặc reissue?
11. Mất lookup key khác mất database digest ở điểm nào?
12. Token đã revoke tại AS vẫn có thể được RS chấp nhận trong khoảng thời gian nào?
13. Nếu RS không gọi được AS vì AS không có khóa HMAC, nên xử lý access token như thế nào?
14. Vì sao cache key theo `sub` là không phù hợp để thay thế lookup theo token?
15. Vì sao vẫn phải bảo vệ metadata và audit dù chỉ lưu digest token?
16. Những kiểm thử nào chứng minh token issuance, introspection và revoke đều hoạt động sau rotation khóa?

**Ghi nhớ:** **Hash token khi lưu** là cơ chế giảm tác động khi **database opaque token bị đọc trái phép**: AS lưu **digest/HMAC và metadata**, còn Client giữ và gửi **raw bearer token** theo giao thức. Bảo mật thực sự bắt đầu từ **token CSPRNG khó đoán**, lựa chọn SHA-256/HMAC phù hợp với entropy và threat model, **khóa tra cứu được bảo vệ, index và rotation được thiết kế**, không lưu raw token trong log/backup và trạng thái refresh rotation được cập nhật nguyên tử. Resource Server vẫn phải xác minh opaque token qua **introspection tin cậy**, kiểm tra **`active`, issuer, audience, scope, thời hạn, thu hồi và quyền trên tài nguyên**, đồng thời kiểm soát cache và fail closed khi không thể xác minh. **Hash at rest là một lớp bảo vệ, không phải sự thay thế cho toàn bộ bảo mật OAuth 2.0.**
