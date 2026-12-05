# Thời hạn access token trong OAuth 2.0: expiry, introspection và an toàn hệ thống

Trong chương **Expiration** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, bài học này tập trung vào **thời hạn access token** (*access token lifetime/expiration*): token được dùng tới khi nào, ai quyết định thời hạn, client biết lúc nào cần xin token mới và Resource Server (RS) cần xử lý ra sao khi token sắp hết hạn, đã hết hạn hoặc bị thu hồi.

Ngữ cảnh chính là **opaque access token trong OAuth 2.0**. Chuỗi token opaque không có cấu trúc claims mà client hoặc RS được phép tự suy diễn; **Authorization Server (AS)** giữ trạng thái phát hành và quyết định hiệu lực, còn RS thường dùng **RFC 7662 Token Introspection** để xác minh. Việc quản lý hạn dùng phải phối hợp với **scope, audience, issuer, revocation, caching, clock skew và khả năng chịu lỗi**.

**Sau bài học, bạn có thể:**

1. Phân biệt thời gian sống `TTL`, `expires_in`, `exp`, `iat`, `nbf` và thời điểm thu hồi.
2. Hiểu `expires_in` trong **RFC 6749** khác `exp` trong **RFC 7662** như thế nào.
3. Thiết kế AS bảo đảm opaque token không hoạt động sau thời điểm hết hạn, kể cả khi bản ghi còn trong database.
4. Viết client chủ động gia hạn/xin token mới mà không tạo *refresh stampede* hay dùng token đã hết hạn.
5. Tính TTL cho cache introspection mà không chấp nhận token quá hạn.
6. Phân biệt expired, revoked, thiếu scope và lỗi AS để trả HTTP status phù hợp.
7. Đánh giá trade-off giữa token ngắn hạn, độ trễ introspection, thu hồi, và availability.

## 1. Access token “hết hạn” nghĩa là gì?

**Access token expiration** là thời điểm mà sau đó token **không còn được dùng làm credential hợp lệ** để yêu cầu truy cập tài nguyên. Khi hệ thống đặt thời hạn, Authorization Server không được tiếp tục coi token đã hết hạn là active chỉ vì chuỗi token vẫn tồn tại trong kho.

Ví dụ AS cấp một opaque access token cho Inventory Worker:

```text
Thời điểm phát hành:          10:00:00 UTC
Thời gian sống (TTL):          900 giây = 15 phút
Thời điểm hết hạn:            10:15:00 UTC

Khoảng thời gian dùng hợp lệ:
[10:00:00, 10:15:00)  # giả sử không có nbf/revocation khác

Tại 10:14:59:           chưa hết hạn
Tại 10:15:00 trở đi:    đã hết hạn
```

Dấu `[start, end)` biểu diễn **bao gồm thời điểm bắt đầu, không bao gồm thời điểm kết thúc**. Khi so sánh thời gian ở độ phân giải giây, một điều kiện thường dùng là `now < expires_at`. Nếu `now >= expires_at`, token đã hết hạn.

**Hết hạn không đồng nghĩa bị xóa bản ghi token ngay lập tức.** Nhiều hệ thống giữ metadata token thêm một khoảng thời gian để audit, dọn dẹp hoặc quản lý replication. Quyết định `active` phải dựa trên **thời hạn và trạng thái có thẩm quyền**, không phải chỉ kiểm tra bản ghi có tồn tại.

### Những thuật ngữ cần tách biệt

| Thuật ngữ | Ý nghĩa | Cần nhớ |
| --- | --- | --- |
| **Lifetime / TTL** | Khoảng thời gian token dự kiến có hiệu lực | Ví dụ 900 giây |
| **`expires_in`** | Số giây thời hạn còn hiệu lực được AS thông báo trong OAuth token response | Là **thời lượng**, không phải Unix timestamp |
| **`exp`** | Thời điểm hết hạn biểu diễn dưới dạng NumericDate/Unix time trong metadata phù hợp | Là **mốc thời gian tuyệt đối** |
| **`iat`** | Thời điểm token được phát hành | Không tự bảo đảm token còn hiệu lực |
| **`nbf`** | Not before: token chưa được sử dụng trước thời điểm này | Không phải token nào cũng có |
| **Revocation** | Quyết định làm token không còn được chấp nhận trước khi hết hạn | Không làm thay đổi ý nghĩa `exp` |
| **Refresh token** | Credential dùng tại AS để xin access token mới khi được cấp | Không tự “kéo dài” cùng một access token |

## 2. `expires_in` trong OAuth token response theo RFC 6749

Khi token endpoint trả response thành công, **RFC 6749, mục 5.1** định nghĩa `expires_in` là trường **RECOMMENDED**: thời hạn access token tính bằng **giây** kể từ khi response được sinh ra theo mô tả chuẩn.

Ví dụ:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opaque-random-access-token-value",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "reports:read"
}
```

Ý nghĩa:

- `access_token` là credential client sẽ trình bày tại RS.
- `token_type=Bearer` xác định cơ chế sử dụng credential.
- `expires_in=900` thông báo **khoảng thời gian 900 giây**, không phải 900 mili giây và không phải thời điểm 1970 + 900 giây.
- `scope` cho biết quyền đã cấp, nhưng không thay thế audience hoặc quyền trên dữ liệu.
- Header `Cache-Control: no-store` giúp ngăn response bị HTTP cache lưu theo cơ chế chuẩn; **không tự ngăn logging raw body**.

### `expires_in` có bắt buộc không?

**Không bắt buộc về mặt giao thức trong RFC 6749**, nhưng được khuyến nghị. Nếu không có, AS phải cung cấp thời hạn theo cách khác hoặc client phải được thiết lập một hợp đồng phù hợp; không nên đoán rằng token sống vô hạn.

Ví dụ response sau có thể đúng về cấu trúc OAuth nếu có các điều kiện cần thiết khác:

```json
{
  "access_token": "opaque-token-value",
  "token_type": "Bearer"
}
```

Nhưng một client **không thể suy ra chính xác thời hạn** từ giá trị opaque token. Giải pháp là xác định lifetime trong tài liệu/cấu hình AS, hoặc điều chỉnh AS để trả `expires_in` khi profile tích hợp cần client tự quản lý TTL.

**Không tự cắt chuỗi opaque token hoặc Base64-decode để tìm `exp`.** Dạng opaque không cam kết chứa metadata tự diễn giải.

### Phân biệt thời điểm bắt đầu đếm

`expires_in` diễn đạt thời lượng từ lúc token response được sinh ra; client không biết chính xác AS đã sinh response vào tích tắc nào. Client có thể lấy thời điểm **trước khi gửi request** làm mốc bảo thủ, hoặc ghi nhận thời điểm nhận response và trừ **safety margin** đủ cho độ trễ. Không nên cộng thêm toàn bộ thời gian network vào hạn token.

## 3. `exp` trong introspection response theo RFC 7662

Với opaque token, RS thường hỏi AS bằng **Token Introspection**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-rieng-cua-resource-server>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opaque-token-value&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "client_id": "inventory-worker-prod",
  "scope": "reports:read",
  "aud": ["reports-api"],
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456900
}
```

Đây là **ví dụ minh họa**, với các timestamps tính bằng giây và chênh nhau 900 giây.

Theo **RFC 7662, mục 2.2**:

- `active` là trường **bắt buộc** kiểu boolean.
- `exp` là trường **tùy chọn** biểu diễn thời điểm token hết hạn.
- `iat` và `nbf` cũng **tùy chọn**, khi AS cung cấp.
- `scope`, `aud`, `iss`, `client_id` và metadata khác là các trường tùy theo hợp đồng và quyền của caller.

**`expires_in` và `exp` khác nhau:**

| Thuộc tính | `expires_in` | `exp` |
| --- | --- | --- |
| Nơi thường gặp | Token endpoint response RFC 6749 | Introspection response RFC 7662, hoặc JWT claims theo profile |
| Dạng giá trị | Số giây thời lượng | NumericDate, thời điểm tuyệt đối tính theo giây từ Unix epoch |
| Bên sử dụng | OAuth client | RS, AS hoặc hệ thống kiểm chứng token |
| Tính bắt buộc theo RFC liên quan | RECOMMENDED ở token response | OPTIONAL ở introspection response |
| Ví dụ | `900` | `1893456900` |
| Hiểu sai thường gặp | Coi là milliseconds/Unix timestamp | Coi là số giây TTL kể từ lúc introspect |

AS là nơi có thẩm quyền tính thời hạn. RS có thể dùng `exp` để giới hạn thời gian chấp nhận metadata cache, nhưng **không nên thay thế toàn bộ quyết định introspection bằng một phép so `exp`**.

### Khi AS không trả `exp`

Một introspection response:

```json
{
  "active": true,
  "scope": "reports:read",
  "aud": ["reports-api"]
}
```

không sai RFC 7662 chỉ vì thiếu `exp`. Nhưng nếu chính sách RS yêu cầu biết hạn tuyệt đối để kiểm soát cache và thời gian sử dụng, cần:

1. Yêu cầu AS trả `exp` theo hợp đồng; **hoặc**
2. Sử dụng kết quả `active` trong khoảng cache ngắn đã định nghĩa và xác minh lại thường xuyên, với bảo đảm khác từ AS về lifetime; **hoặc**
3. Từ chối nếu không có đủ bằng chứng mà policy bắt buộc.

**Không suy ra “`active=true` và không có `exp` ⇒ token không bao giờ hết hạn”.**

## 4. Ai quyết định thời hạn token?

Trong kiến trúc opaque token, **AS quyết định thời gian sống khi phát hành** dựa trên grant, client, scope, audience và policy. RS chỉ có thể áp dụng thêm giới hạn chặt hơn ở API của mình.

Một policy AS có thể xét:

- **Grant type:** Client Credentials, Authorization Code hoặc grant mở rộng.
- **Client type và mức bảo vệ credential:** confidential backend, public/mobile/browser hoặc workload định danh bằng mTLS.
- **Scope:** thao tác nhạy cảm như `payments:write` có thể cần token ngắn hơn `reports:read`.
- **Audience/resource:** API quản trị hoặc thanh toán có thể áp dụng giới hạn khác.
- **Mức rủi ro phiên:** bối cảnh xác thực, thiết bị, chính sách tổ chức, user/client status.
- **Khả năng thu hồi và mức nhất quán:** cache, replica, độ trễ phản hồi tại RS.
- **Sender constraint:** ràng buộc mTLS/DPoP có thể thay đổi đánh giá rủi ro, nhưng không làm token bất tử.

### Không có TTL chuẩn bắt buộc cho mọi access token

OAuth 2.0 không bắt buộc mọi access token sống 15 phút hoặc 1 giờ. Đây là **quyết định chính sách**.

| Ví dụ workload | TTL minh họa | Lý do lựa chọn |
| --- | ---: | --- |
| API giao dịch nhạy cảm | 5 phút | Giảm cửa sổ nếu token bị lộ |
| API báo cáo nội bộ | 15 phút | Cân bằng bảo mật và hiệu năng |
| Batch job ít nhạy cảm | 30 phút | Giảm tần suất xin token |
| Token được cấp cho tác vụ ngắn | 1–2 phút | Giới hạn thời gian tồn tại của credential |

Các con số trên là **ví dụ đào tạo, không phải khuyến nghị phổ quát**. Hãy chọn TTL từ threat model, SLO, khả năng phát hiện/thu hồi và chi phí refresh/introspection thực tế.

**TTL càng ngắn càng giảm thời gian token có thể được dùng nếu bị lộ**, nhưng cũng có thể tăng tần suất xin token và nguy cơ gián đoạn khi AS không sẵn sàng. Không tối ưu một phía mà bỏ qua phía còn lại.

## 5. Dữ liệu hết hạn của opaque token được lưu ở đâu?

Một opaque token thường là chuỗi CSPRNG khó đoán. AS có thể lưu **định danh tra cứu** và metadata có thẩm quyền trong token store.

Ví dụ schema tối giản:

```sql
CREATE TABLE access_tokens (
    lookup_id      BYTEA PRIMARY KEY,
    issuer_id      TEXT NOT NULL,
    client_id      TEXT NOT NULL,
    subject_id     TEXT,
    scope          TEXT[] NOT NULL,
    audience       TEXT[] NOT NULL,
    issued_at      TIMESTAMPTZ NOT NULL,
    not_before     TIMESTAMPTZ,
    expires_at     TIMESTAMPTZ NOT NULL,
    revoked_at     TIMESTAMPTZ
);
```

`lookup_id` có thể là HMAC của raw token với khóa tra cứu bí mật; đó là **thiết kế triển khai**, không phải yêu cầu RFC 6749.

AS xác định trạng thái từ nhiều dữ kiện:

```text
active(token, now, caller) =
    token_exists(token)
    AND token_was_issued_validly(token)
    AND (not_before absent OR now >= not_before)
    AND now < expires_at
    AND revoked_at IS NULL
    AND grant/client/subject_policy_permits(token)
    AND introspection_caller_authorized(caller, token)
```

Đây là **mô hình minh họa**, không phải định nghĩa bắt buộc của mọi AS. AS có thể tính trạng thái grant, consent, chủ thể hoặc sender binding theo chính sách khác.

**Điểm quan trọng:** `expires_at` là dữ liệu có thẩm quyền, còn `active` là quyết định được tính tại thời điểm xác minh. Một bản ghi `revoked_at = NULL` không thể bảo đảm token active nếu đã qua hạn.

### Không đợi cleanup mới vô hiệu token

```text
10:15:00  token hết hạn
10:25:00  job cleanup mới xóa token record
```

Trong khoảng 10 phút đó, AS vẫn phải trả token **inactive**. Cleanup là công việc quản trị dữ liệu, **không phải bộ phận thực thi deadline bảo mật**.

## 6. Thời hạn, not-before và thu hồi là ba điều kiện khác nhau

Một token có thể không dùng được vì những nguyên nhân độc lập:

| Điều kiện | Mô tả | Ví dụ |
| --- | --- | --- |
| **Not yet valid** | Chưa đến `nbf`/`not_before` | Token được lên lịch dùng từ 10:05, hiện 10:04 |
| **Expired** | Đã đến hoặc qua `exp`/`expires_at` | Hạn 10:15, hiện 10:15 |
| **Revoked** | AS hoặc bên được phép thu hồi trước hạn | Token hạn 10:15 nhưng revoke lúc 10:07 |
| **Grant/policy inactive** | Grant, client hoặc subject không còn cho phép theo chính sách | Client bị khóa, consent bị thu hồi nếu AS áp dụng |
| **Wrong audience/scope** | Token active nhưng không dùng được tại API/route đang gọi | Token Billing được gửi vào Orders |
| **Wrong object/tenant** | Token hợp lệ về scope/audience nhưng thiếu quyền dữ liệu | User A đọc đơn hàng của User B |

**`exp` chỉ nói về hết hạn, không chứng minh token chưa bị thu hồi.** Cũng không được chỉ nhìn thấy token còn thời gian sống để bỏ qua introspection hoặc resource authorization.

## 7. Luồng phát hành, kiểm tra và hết hạn với opaque token

```mermaid
sequenceDiagram
    autonumber
    participant C as Inventory Worker
    participant AS as Authorization Server
    participant S as Token State
    participant RS as Reports API
    C->>AS: POST /token (grant, scope, resource)
    AS->>AS: Xác thực client/grant, chọn lifetime
    AS->>S: Ghi token reference, expires_at, metadata
    S-->>AS: Commit thành công
    AS-->>C: access_token + token_type + expires_in=900
    C->>RS: GET /reports + Bearer opaque token
    RS->>AS: Introspect token (RS tự xác thực)
    AS->>S: Đánh giá expiry, revoke, policy
    S-->>AS: Trạng thái token
    AS-->>RS: active=true, exp, aud, scope...
    RS->>RS: Audience/scope/object policy
    RS-->>C: Kết quả API được phép
    Note over AS,S: Đến expires_at: token không còn active
    C->>RS: Gửi lại token đã hết hạn
    RS->>AS: Introspect sau cache miss/expiry
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

Sơ đồ không có bước “token tự thay đổi” khi hết hạn. Giá trị opaque token vẫn là cùng một chuỗi; **AS thay đổi kết luận hiệu lực theo thời gian**, và RS chỉ được chấp nhận trong thời hạn bằng chứng xác minh còn giá trị.

### Điểm nhất quán khi cấp token

AS nên chỉ trả access token thành công **sau khi trạng thái phát hành có thể được xác minh theo consistency contract**. Nếu token vừa được ghi ở primary nhưng introspection chỉ đọc replica chưa đồng bộ, RS có thể nhận `active:false` ngay sau cấp. Đây là lỗi **read-after-write visibility**, không phải lý do để RS bỏ qua kiểm tra.

## 8. Resource Server xác minh thời hạn như thế nào?

RS nhận request:

```http
GET /v1/reports/inventory HTTP/1.1
Host: reports.example.test
Authorization: Bearer <OPAQUE_ACCESS_TOKEN>
```

Với opaque token, RS:

1. Parse Bearer credential chính xác, không sửa chuỗi token.
2. Chọn **AS/introspection endpoint tin cậy đã cấu hình**; không để caller cung cấp URL introspection.
3. Lấy kết quả introspection mới hoặc cache **còn hiệu lực theo policy**.
4. Yêu cầu `active=true`; nếu `active=false`, từ chối.
5. Nếu response có `exp`, từ chối khi deadline đã qua và giới hạn TTL cache theo thời gian còn lại.
6. Kiểm tra issuer context, audience, scope và metadata khác theo hợp đồng.
7. Kiểm tra quyền trên báo cáo/tenant cụ thể.
8. Kiểm tra sender binding khi token yêu cầu mTLS/DPoP.

### Pseudocode middleware

```text
function handleProtectedResource(request):
    token = parseExactlyOneBearerCredential(request)
    if token missing_or_malformed:
        return HTTP_401

    evidence = introspectOrFreshCache(token, trustedAs, currentRS)

    if evidence unavailable_or_malformed:
        return HTTP_503   # Không cấp quyền dựa trên đoán

    if evidence.active is not true:
        return HTTP_401

    if evidence.exp present AND trustedNow >= evidence.exp:
        return HTTP_401

    if evidence.nbf present AND trustedNow < evidence.nbf:
        return HTTP_401

    requireTrustedIssuerAndCorrectAudience(evidence)
    requireEndpointScope(evidence)
    requireSenderProofIfConfigured(evidence, request)
    requireObjectAndTenantAuthorization(evidence, request)

    return handleBusinessOperation()
```

Đây là mô hình logic, không phải middleware production đầy đủ. **`exp` và `nbf` là trường tùy chọn theo RFC 7662**; khi chúng thiếu, RS phải tuân theo hợp đồng xác minh với AS thay vì tự gán hạn bất kỳ.

## 9. Ví dụ TypeScript kiểm tra expiry và điều kiện token

Đoạn code sau đánh giá **metadata đã được lấy qua introspection từ AS đáng tin cậy**. Nó không tự thực hiện HTTP, TLS, xác thực caller của introspection hay kiểm tra quyền đối tượng.

```typescript
type Introspection = {
  active: unknown;
  exp?: unknown;       // Unix seconds nếu có
  nbf?: unknown;       // Unix seconds nếu có
  aud?: unknown;
  scope?: unknown;
};

type Policy = {
  audience: string;
  requiredScope: string;
  requireExp: boolean;
};

type Decision =
  | { ok: true }
  | { ok: false; reason: string };

function evaluateToken(
  data: Introspection,
  nowSeconds: number,
  policy: Policy
): Decision {
  if (data.active !== true) {
    return { ok: false, reason: "inactive" };
  }

  if (!Number.isFinite(nowSeconds)) {
    return { ok: false, reason: "invalid_clock" };
  }

  if (data.exp === undefined) {
    if (policy.requireExp) {
      return { ok: false, reason: "missing_exp" };
    }
    // Không có exp chỉ được chấp nhận khi AS-RS có
    // hợp đồng thời hạn/xác minh khác đủ an toàn.
  } else if (
    typeof data.exp !== "number" ||
    !Number.isFinite(data.exp) ||
    nowSeconds >= data.exp
  ) {
    return { ok: false, reason: "expired_or_malformed_exp" };
  }

  if (data.nbf !== undefined) {
    if (
      typeof data.nbf !== "number" ||
      !Number.isFinite(data.nbf) ||
      nowSeconds < data.nbf
    ) {
      return { ok: false, reason: "not_yet_valid" };
    }
  }

  const audiences =
    typeof data.aud === "string"
      ? [data.aud]
      : Array.isArray(data.aud) ? data.aud : [];

  if (
    !audiences.every(x => typeof x === "string") ||
    !audiences.includes(policy.audience)
  ) {
    return { ok: false, reason: "wrong_audience" };
  }

  if (typeof data.scope !== "string") {
    return { ok: false, reason: "missing_scope" };
  }

  const scopes = new Set(data.scope.trim().split(/\s+/).filter(Boolean));
  if (!scopes.has(policy.requiredScope)) {
    return { ok: false, reason: "insufficient_scope" };
  }

  return { ok: true };
}
```

**Điều cần nhớ về ví dụ:**

- `nowSeconds` là Unix time tính bằng **giây**, không phải kết quả `Date.now()` (mili giây) đưa trực tiếp vào.
- `requireExp` là chính sách **ứng dụng**, không phải yêu cầu bắt buộc trong RFC 7662.
- Không thể coi `{ok:true}` là quyền gọi API hoàn chỉnh: còn kiểm tra issuer/AS, token type, sender proof và object/tenant policy.
- Kiểm tra `exp` không thay thế `active`. AS có thể thu hồi token **trước** expiry.
- Dữ liệu JSON qua mạng cần validate kiểu; TypeScript interface không tự bảo đảm dữ liệu runtime.

## 10. Giây, mili giây và NumericDate: lỗi đơn vị rất phổ biến

Trong JavaScript:

```typescript
const millisecondsSinceEpoch = Date.now();
const secondsSinceEpoch = Math.floor(Date.now() / 1000);
```

Token response `expires_in` và introspection `exp` thường dùng **giây**, còn `Date.now()` cho **mili giây**.

Lỗi thường gặp:

```typescript
// SAI: cộng 900 (giây) trực tiếp vào mili giây.
const deadlineBad = Date.now() + 900;

// ĐÚNG về đơn vị, nếu lấy thời điểm client nhận response làm mốc.
const deadlineMs = Date.now() + 900 * 1000;
```

Dù đơn vị đúng, công thức thứ hai vẫn cần **safety margin** vì token có thể đã được cấp trước khi client nhận response.

### Công thức chuyển đổi

```text
expires_in_seconds  = 900
issued_at_seconds   = 1893456000
exp_seconds         = issued_at_seconds + expires_in_seconds

exp_ms              = exp_seconds * 1000
now_seconds         = floor(now_ms / 1000)
```

Đây là **ví dụ minh họa**; trong thực tế không luôn có `issued_at` và `expires_in` ở cùng một nơi hoặc với cùng một độ chính xác.

### Múi giờ không làm thay đổi Unix timestamp

Unix timestamps được xác định theo mốc UTC. UI có thể hiển thị giờ địa phương, nhưng hệ thống nên lưu và so sánh mốc thời gian bằng biểu diễn không phụ thuộc timezone. Đừng đổi `exp` sang giờ địa phương rồi so sánh như chuỗi văn bản.

## 11. Clock skew: khi AS, RS và client không cùng giờ

Trong hệ thống phân tán, đồng hồ các máy có thể chênh nhau. Một RS chạy nhanh vài giây có thể từ chối token **sớm hơn dự kiến**; RS chạy chậm có thể vô tình chấp nhận token **sau deadline thực tế** nếu tự kiểm tra thời gian bằng đồng hồ sai.

### Ba nguồn sai lệch thời gian

1. **Clock skew:** đồng hồ AS/RS/client khác nhau.
2. **Network latency:** request và response di chuyển qua mạng.
3. **Scheduling delay:** token được cấp, cache hoặc xử lý muộn do queue, CPU, retry.

### Nguyên tắc xử lý

- Đồng bộ đồng hồ bằng NTP hoặc hạ tầng thời gian đáng tin cậy.
- Dùng một nguồn thời gian phù hợp trong AS để xác định `expires_at`.
- Phân biệt **wall clock** (Unix time) với **monotonic clock** (đo khoảng thời gian/cache TTL); không dùng wall clock đo elapsed time nếu hệ thống có thể điều chỉnh đồng hồ.
- Client nên xin token mới **sớm trước deadline** để tránh lỗi ở ranh giới.
- RS cần hạn chế việc chấp nhận token sau `exp` theo chính sách an toàn.

### Có nên cho phép leeway sau `exp`?

Một số thư viện JWT cho phép **clock leeway** để chịu lệch đồng hồ khi so claims. Nhưng leeway sau `exp` đồng nghĩa **có thể chấp nhận token quá hạn** trong khoảng đó. Với opaque token, RS thường dựa vào `active` của AS, nên không nên tự tiện nới thời hạn vượt quyết định có thẩm quyền.

Nếu hệ thống cho phép tolerance, phải xác định rõ **giới hạn, trách nhiệm và ảnh hưởng bảo mật**. Với yêu cầu giới hạn expiry chặt, ưu tiên **đồng bộ đồng hồ, safety margin phía client và TTL cache chặt** thay vì tự kéo dài hiệu lực token ở RS.

## 12. Cache introspection: đừng dùng kết quả active quá hạn

RS có thể cache introspection nhằm giảm độ trễ mạng và tải AS. Nhưng khi `exp` đã đến, bản cache `active:true` trước đó **không còn căn cứ để cho phép truy cập**.

Ví dụ:

```text
10:14:52  RS introspect token:
          active=true, exp=10:15:00

TTL cấu hình RS: 30 giây
Thời gian token còn: 8 giây

TTL cache hợp lệ <= 8 giây
Nếu safety margin 1 giây: <= 7 giây
```

### Công thức TTL minh họa

```text
time_left = exp - trusted_now - safety_margin
ttl = max(0, min(configured_introspection_ttl, time_left))
```

Nếu RS còn biết một hạn khác (policy expiration, issuer disable, session limit) thì TTL cần bị chặn thêm bởi hạn đó.

**Không đặt TTL cố định 5 phút cho mọi token** khi có token chỉ còn sống 20 giây. Và cũng không lấy `expires_in` của một token client khác làm giới hạn cho toàn bộ cache.

### Ví dụ TypeScript tính TTL

```typescript
type CacheTtlInput = {
  nowSeconds: number;
  expSeconds?: number;           // Có thể thiếu theo RFC 7662
  configuredMaxSeconds: number;
  safetyMarginSeconds: number;
  maxSecondsWhenExpMissing: number;
};

function calculateIntrospectionCacheTtl(
  x: CacheTtlInput
): number {
  const configured = Math.max(0, x.configuredMaxSeconds);

  if (x.expSeconds === undefined) {
    // Chỉ dùng fallback nếu hợp đồng AS-RS cho phép cache ngắn
    // khi introspection không trả exp.
    return Math.min(
      configured,
      Math.max(0, x.maxSecondsWhenExpMissing)
    );
  }

  if (!Number.isFinite(x.expSeconds) ||
      !Number.isFinite(x.nowSeconds)) {
    return 0;
  }

  const remaining =
    x.expSeconds - x.nowSeconds - Math.max(0, x.safetyMarginSeconds);

  return Math.max(0, Math.min(configured, remaining));
}
```

**Giới hạn của hàm:** đầu vào cấu hình phải được validate riêng (không âm, finite, hợp lệ về đơn vị); dùng số thực/giây thích hợp với cache store. Hàm không tự cache, không xử lý `active:false`, không đo monotonic time và không quyết định quyền truy cập. Phải gọi chỉ khi **introspection response đã được xác minh là hợp lệ**.

### Không dùng raw bearer token làm cache key

Một khóa cache có thể dùng:

```text
cache_key =
    trusted_issuer_id + ":" +
    resource_server_id + ":" +
    policy_version + ":" +
    hex(HMAC_SHA256(cache_secret, raw_access_token))
```

Kết quả cache phải gắn với ngữ cảnh issuer/RS/policy; không dùng metadata của Orders API để quyết định cho Billing API. HMAC key được bảo vệ và quản lý rotation. Đây là lựa chọn triển khai, không phải công thức bắt buộc của OAuth.

**Expiry là hạn tối đa của cache active, nhưng TTL còn phải phản ánh revocation lag và độ nhạy của endpoint.**

## 13. Thu hồi trước hạn và cửa sổ stale cache

Giả sử token có `expires_at=10:15:00`, nhưng bị thu hồi lúc 10:07:00.

- AS cập nhật trạng thái thu hồi tại token/grant store có thẩm quyền.
- Introspection mới từ nguồn đọc nhất quán phải kết luận inactive.
- RS có thể đang giữ `active:true` trong cache từ 10:06:58 với TTL 20 giây.
- Nếu không có invalidation, RS có thể tiếp tục sử dụng cache tới gần 10:07:18, mặc dù AS đã revoke.

**Expiry và revocation là hai cách khác nhau làm token không còn hoạt động:**

| Khía cạnh | Expiry | Revocation |
| --- | --- | --- |
| Khi nào biết trước? | Thường biết ngay lúc phát hành | Có thể xảy ra bất kỳ lúc nào trước hạn |
| Metadata liên quan | `expires_at`, `exp`, `expires_in` | `revoked_at`, grant status, policy |
| RS dự đoán qua introspection? | Có thể giới hạn cache bằng `exp` nếu nhận được | Không thể dự đoán từ `exp` |
| Cache xử lý | Không dùng sau deadline | Giới hạn TTL, invalidation/event khi có |
| Tác động của mất kết nối AS | RS còn có thể chặn theo `exp` | Không biết revoke mới nếu chỉ giữ cache cũ |

### Thu hồi có thể lan truyền chậm từ chính AS

Ngay cả khi RS không cache, AS có thể đọc từ replica chưa nhận bản ghi revoke. Khi ấy AS có thể vô tình trả `active:true` sau thời điểm ghi thu hồi.

Cửa sổ trạng thái cũ thực tế phụ thuộc:

```text
authoritative revoke commit
  -> AS replica/AS cache propagation
  -> RS introspection cache expiry/invalidation
  -> enforcement tại API
```

**Không kết luận “thu hồi có hiệu lực trong tối đa 20 giây” chỉ vì RS đặt TTL=20 giây** nếu AS replica còn độ trễ. Phải đo end-to-end và mô tả consistency contract của AS.

## 14. Client nên xin token mới trước khi hết hạn

OAuth client không nên chờ tới đúng `expires_in=0` mới xin token, vì request đang chạy có thể đến RS sau deadline.

### Timeline client đơn giản

```text
10:00:00  Nhận access token, expires_in=900
10:14:00  Chủ động chuẩn bị token mới (trừ 60s safety margin)
10:14:05  Nhận token mới theo grant/refresh flow hợp lệ
10:14:06  Request tiếp theo dùng token mới
10:15:00  Token cũ hết hạn dù client còn giữ chuỗi
```

**60 giây chỉ là ví dụ**, không phải quy tắc OAuth bắt buộc. Margin cần xét mạng, latency AS, clock skew, tính nhạy cảm và tổng TTL. Nếu token chỉ sống 30 giây thì margin 60 giây là vô lý.

### Tính deadline phía client

Một chiến lược bảo thủ:

1. Lấy thời điểm **trước khi gửi token request**.
2. Nhận `expires_in` từ AS.
3. Đặt deadline cục bộ = request-start + `expires_in`, rồi trừ safety margin.
4. Dùng **monotonic elapsed time** cho vòng đời trong process nếu có, tránh bất thường do điều chỉnh wall clock.
5. Nếu AS trả token mới, cập nhật atomically token+deadline; các request sau dùng snapshot hợp lệ.
6. Không giữ token vô thời hạn chỉ vì token refresh thất bại.

Ví dụ minh họa TypeScript trên Node.js:

```typescript
import { performance } from "node:perf_hooks";

type TokenResponse = {
  access_token: string;
  token_type: string;
  expires_in: number;
};

// Hàm do ứng dụng cung cấp: xin token qua grant hợp lệ.
// Nó phải giữ bí mật credential và không log token response.
declare function fetchNewToken(): Promise<TokenResponse>;

type CachedToken = {
  value: string;
  safeUntilMonotonicMs: number;
};

let cache: CachedToken | undefined;
let inFlight: Promise<CachedToken> | undefined;

async function getUsableAccessToken(): Promise<string> {
  const now = performance.now();
  if (cache && now < cache.safeUntilMonotonicMs) {
    return cache.value;
  }

  // Single-flight: nhiều request cùng chờ một lần xin token.
  if (!inFlight) {
    inFlight = (async () => {
      const requestStartedAt = performance.now();
      const response = await fetchNewToken();

      if (typeof response.token_type !== "string" ||
          response.token_type.toLowerCase() !== "bearer" ||
          typeof response.expires_in !== "number" ||
          !Number.isFinite(response.expires_in) ||
          response.expires_in <= 0 ||
          typeof response.access_token !== "string" ||
          response.access_token.length === 0) {
        throw new Error("Invalid OAuth token response");
      }

      // Margin minh họa: nhỏ hơn TTL; tối đa 60 giây.
      const marginSeconds = Math.min(
        60,
        Math.max(1, response.expires_in * 0.1)
      );
      const safeLifetimeSeconds =
        Math.max(0, response.expires_in - marginSeconds);

      const next: CachedToken = {
        value: response.access_token,
        safeUntilMonotonicMs:
          requestStartedAt + safeLifetimeSeconds * 1000
      };
      cache = next;
      return next;
    })().finally(() => {
      inFlight = undefined;
    });
  }

  const next = await inFlight;
  if (performance.now() >= next.safeUntilMonotonicMs) {
    throw new Error("Token already too close to expiry");
  }
  return next.value;
}
```

**Giới hạn ví dụ:**

- Mô hình chỉ dùng **trong một process**, không đồng bộ token giữa nhiều pod/instance.
- `fetchNewToken` có thể dùng Client Credentials hoặc Refresh Token Grant tùy client, không được tự khẳng định grant nào luôn hợp lệ.
- Nếu token mới đã gần hết hạn vì request AS quá chậm, code **không** dùng token đó cho request tiếp theo.
- Chưa triển khai timeout/retry/backoff, retry-then-401 policy, validation schema đầy đủ, giới hạn số lần gọi AS hoặc startup recovery.
- Không lưu raw access token vào disk/log/metric; `cache` ở memory cũng cần quản lý an toàn.
- `performance.now()` phù hợp để đo thời gian trôi qua trong một process; khi process restart, phải xin/khôi phục credential theo quy trình an toàn.

**Tối ưu chính là không dùng token quá hạn**, không phải “cố giữ token cũ khi fetch mới thất bại”.

## 15. Access token hết hạn thì làm gì: refresh token và xin lại grant

Một access token đã hết hạn **không được làm sống lại bằng cách gửi chính chuỗi cũ kèm `refresh=true` tới RS**.

Tùy grant/client, client có thể:

- **Dùng refresh token** tại token endpoint nếu AS đã cấp và client được phép.
- **Thực hiện lại Client Credentials Grant** bằng credential của client để xin access token mới.
- **Khởi tạo lại authorization flow** nếu grant/refresh token không còn hợp lệ hoặc cần người dùng xác thực/consent lại.
- **Dừng thao tác và báo lỗi phù hợp** nếu không thể nhận token mới.

### Refresh token có thời hạn riêng

`refresh_token` không đồng nhất với access token:

| Thuộc tính | Access token | Refresh token |
| --- | --- | --- |
| Đích dùng | Resource Server | Authorization Server token endpoint |
| Mục đích | Xin truy cập API | Xin access token mới theo grant/policy |
| Lifetime | Thường ngắn hơn | Có thể dài hơn, tùy chính sách |
| Thu hồi | Có thể thu hồi trực tiếp | Có thể thu hồi/rotation độc lập |
| Introspection | Có thể introspect nếu AS hỗ trợ | Có thể introspect theo profile/quyền caller, không nên dùng tại RS |
| Lộ credential | Có thể bị dùng ở API đang cho phép | Có thể xin token mới nếu chưa bị bảo vệ đủ |

RFC 6749 nói **refresh token thường không nên được cấp với Client Credentials Grant**. Trong luồng đó, client thường xin token mới bằng client credential khi cần.

**Refresh token rotation** và reuse detection là các biện pháp hữu ích theo threat model và chuẩn bảo mật hiện hành. Khi AS đổi refresh token sau một lần sử dụng, client phải lưu token mới an toàn và không giả định refresh token cũ vẫn hợp lệ.

### Xử lý lỗi `invalid_grant`

Nếu refresh token hết hạn, bị thu hồi hoặc không còn hợp lệ, AS có thể trả lỗi `invalid_grant` theo OAuth. Client không nên retry vô hạn với cùng refresh token; cần chuyển sang flow đăng nhập/ủy quyền lại hoặc xử lý lỗi service theo chính sách.

## 16. Khi nhiều request cùng gặp deadline

Ở hệ thống có hàng trăm request đồng thời, một mốc expiry có thể gây **thundering herd**:

```text
Nhiều request -> cache thấy token sắp hết hạn
              -> cùng gọi /token
              -> tăng tải AS
              -> timeout/retry dây chuyền
```

Giải pháp:

- **Single-flight trong process**: một request xin token, các request khác dùng cùng kết quả.
- **Phân phối lịch làm mới có jitter** ở quy mô nhiều instance, nhưng vẫn nằm trước deadline bảo mật.
- **Bounded retry/backoff** khi AS gặp lỗi tạm thời.
- **Phân loại 401:** nếu RS từ chối token inactive thì không retry vô hạn bằng cùng token.
- **Không tạm dùng token đã hết hạn** để chống outage.
- **Giới hạn số lần đổi grant** trong mỗi request để tránh vòng lặp khi credential hoặc grant không hợp lệ.

### Không tự động retry thao tác không idempotent

Nếu API request là `POST /payments`, token có thể hết hạn đúng lúc request đang được xử lý. Client cần kiểm soát **idempotency** và trạng thái kết quả trước khi tự gửi lại nghiệp vụ sau khi xin token mới. Việc gửi lại cùng một thanh toán có thể tạo tác động kép nếu API không có idempotency key hoặc hợp đồng retry phù hợp.

Đổi token mới **không chứng minh request cũ chưa được xử lý**.

## 17. Khi introspection hoặc AS bị lỗi gần thời điểm hết hạn

Đây là lúc **availability** và **security** dễ xung đột nhất.

Ví dụ:

```text
10:14:58   RS có cache active, token exp=10:15:00
10:15:00   Cache phải hết hiệu lực chậm nhất tại deadline
10:15:01   AS introspection timeout
```

RS **không được dùng cache active đã quá deadline** chỉ vì AS không thể trả lời. Nếu không có bằng chứng xác minh còn hiệu lực, RS phải **fail closed**, trả lỗi tạm thời hoặc yêu cầu token khác theo hợp đồng.

| Tình huống | Kết luận | Hành vi RS phù hợp |
| --- | --- | --- |
| Introspection HTTP 200 + `active=true`, chưa hết `exp`, đủ quyền | Có bằng chứng active | Tiếp tục đánh giá API/tenant |
| HTTP 200 + `active=false` | Token inactive | Từ chối, thường 401 |
| HTTP 200 + `active=true` nhưng `exp <= now` | Không đủ bằng chứng thời gian phù hợp | Từ chối, thường 401 hoặc lỗi tích hợp theo contract |
| AS timeout/5xx, cache active còn hạn theo policy | Có bản chụp chấp nhận được trong cửa sổ đã thỏa thuận | Có thể dùng cache và tiếp tục kiểm tra quyền |
| AS timeout/5xx, cache hết hạn | Không có bằng chứng xác minh hợp lệ | Không cấp quyền; lỗi tạm thời |
| Introspection response sai kiểu `active`/`exp` | Protocol/schema error | Không cấp quyền |
| Token issuer/audience sai dù chưa hết hạn | Token sai ngữ cảnh | Từ chối |
| Scope không đủ, token chưa hết hạn | Thiếu quyền | Từ chối, thường 403 |

**Không chuyển timeout thành `active=false` một cách mù quáng khi phân tích vận hành**, vì token inactive và không thể xác minh có nguyên nhân khác nhau. Nhưng cả hai đều không phải điều kiện cho phép request.

### Tăng khả năng chịu lỗi mà không mở quyền

- Nhiều AS introspection instances phía sau load balancer tin cậy.
- Timeout ngắn và hữu hạn, bounded retry/backoff, circuit breaker.
- Cache tích cực trong thời gian hợp lệ, TTL chặn bởi `exp` và policy.
- Quản lý replica/consistency để AS không trả trạng thái cũ quá lâu.
- Cảnh báo sớm về token endpoint failure và refresh failure phía client.
- Thiết kế SLO cho latency và xác minh trạng thái.

**Không gửi opaque token đến một introspection URL bất kỳ do client gợi ý** để “thử AS khác” khi AS chính bị lỗi; điều đó có thể làm lộ credential.

## 18. Những mã HTTP liên quan đến access token expiry

Khi RS nhận token đã hết hạn, **RFC 6750** mô tả `invalid_token` cho token hết hạn hoặc không hợp lệ.

Ví dụ:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports-api", error="invalid_token"
Cache-Control: no-store
```

Client có thể xử lý `401` này bằng cách xin access token mới theo flow hợp lệ và chỉ retry khi an toàn.

Nếu token **chưa hết hạn** nhưng thiếu scope:

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="reports-api", error="insufficient_scope", scope="reports:write"
Cache-Control: no-store
```

Nếu RS không thể xác minh vì AS outage và không có cache còn hợp lệ, API có thể dùng `503 Service Unavailable` theo contract và nguyên tắc fail closed.

### Tránh tiết lộ quá nhiều chi tiết

Không cần trả cho caller thời điểm thu hồi chính xác, token lookup ID, thông tin user hay raw token để giải thích `invalid_token`. Các chi tiết đó có thể hỗ trợ enumeration hoặc làm lộ dữ liệu.

Trong log nội bộ cũng chỉ ghi **reason enum, request ID, route, latency** và metadata tối thiểu được phép; không ghi toàn bộ Bearer header.

## 19. Expiry trong kiến trúc nhiều vùng và replica

Đa vùng có thể có:

```mermaid
flowchart TD
    C["OAuth Client"] --> GW["API Gateway"]
    GW --> RSA["RS vùng A"]
    GW --> RSB["RS vùng B"]
    RSA --> IA["AS Introspection A"]
    RSB --> IB["AS Introspection B"]
    IA --> DB[("Token State primary/quorum")]
    IB --> REP[("Token State replica")]
    DB -.-> REP
```

Các tình huống cần lưu ý:

1. **Token vừa cấp:** token store đã commit nhưng replica vùng B chưa thấy; introspection ở B có thể trả inactive tạm thời.
2. **Token gần hết hạn:** RS vùng B có đồng hồ lệch khiến TTL cache tính sai.
3. **Token bị thu hồi:** AS vùng B đọc replica cũ, trả active dù AS vùng A đã ghi revoke.
4. **Failover:** cache hoặc state cũ được khôi phục; hệ thống không được làm token expired/revoked sống lại.
5. **Connection partition:** không thể vừa bảo đảm availability vô hạn bằng trạng thái cũ vừa bảo đảm quyết định revoke/expiry mới được áp dụng tức thời.

### Những quyết định kiến trúc cần ghi thành hợp đồng

- Thời điểm nào một token được xem là **đã phát hành thành công**?
- Introspection đọc primary, quorum hay replica; có bảo đảm read-after-write nào?
- Làm sao hạn chế propagation lag của revocation và policy changes?
- Đồng hồ ở AS/RS có được đồng bộ và giám sát skew?
- Giới hạn stale-cache tối đa cho từng loại API là bao nhiêu?
- Khi AS mất khả năng xác minh thì các route nhạy cảm có chính sách fail closed như thế nào?

**TTL access token và TTL introspection cache là hai đại lượng khác nhau.** TTL token có thể 900 giây, còn cache kiểm tra hiệu lực có thể chỉ vài giây hoặc chục giây tùy rủi ro.

## 20. So sánh expiry của opaque token và JWT access token

| Khía cạnh | Opaque access token + introspection | JWT access token tự chứa |
| --- | --- | --- |
| Nơi lưu metadata expiry | Thường ở AS/token state | Claim `exp` trong JWT đã ký, có thể kèm trạng thái ở AS |
| RS biết token hết hạn bằng cách nào | AS trả `active=false` hoặc `exp` qua introspection; RS giới hạn cache | RS kiểm chứng chữ ký và kiểm tra `exp`/các claims theo profile |
| Thu hồi trước hạn | AS có thể đổi trạng thái; RS chịu độ trễ cache/replica | Claims không đổi; cần state check/denylist hoặc TTL ngắn nếu muốn revoke nhanh |
| Phụ thuộc AS khi cache miss | Thường có | Có thể xác minh cục bộ nếu khóa/chính sách còn hợp lệ |
| Hệ quả clock skew | AS/RS/client cần hợp đồng thời gian | RS cần xử lý `exp`/`nbf` và đồng bộ giờ |
| Scope/audience | Metadata do AS cung cấp; RS kiểm tra | Claims được kiểm chứng; RS kiểm tra |
| Sau expiry | Không được chấp nhận | Không được chấp nhận |

**JWT không mặc định không thể thu hồi; opaque không mặc định thu hồi ngay lập tức.** Khác biệt nằm ở cách cung cấp bằng chứng và phụ thuộc trạng thái, còn hậu quả của cache/revocation được quyết định bởi kiến trúc cụ thể.

Không nên tự suy rằng token nào có ba đoạn ngăn bằng dấu chấm mới có thời hạn. **Opaque access token có expiry hoàn chỉnh dù chuỗi token không chứa một `exp` đọc được.**

## 21. Trường hợp thực tế: Inventory Worker và Reports API

**Bối cảnh:**

- Inventory Worker dùng **Client Credentials Grant** để xin opaque access token.
- AS phát hành token cho `reports-api`, scope `reports:read`.
- Access token TTL: 900 giây.
- Reports API introspect với AS tin cậy, cache kết quả active tối đa 30 giây.
- Chính sách cache trừ 1 giây safety margin nếu `exp` có mặt.
- Không có refresh token; worker xin lại token bằng client credentials khi cần.

### Timeline

| Giờ UTC | Sự kiện | Ý nghĩa |
| --- | --- | --- |
| 10:00:00 | AS cấp T1, `expires_in=900`, hết hạn 10:15:00 | Client lưu token và deadline |
| 10:00:02 | Worker dùng T1 gọi Reports API | RS introspect, kiểm tra audience/scope |
| 10:14:00 | Worker chủ động xin T2 trước hạn | Tránh request mới dùng token sắp hết hạn |
| 10:14:52 | Một request đang dùng T1 tới RS | AS trả `active=true`, `exp=10:15:00` nếu chưa revoke |
| 10:14:52 | RS tính TTL cache | 30s cấu hình nhưng chỉ còn 8s; trừ margin 1s còn tối đa 7s |
| 10:14:55 | Quản trị viên revoke T1 (giả sử) | AS source of truth ghi inactive |
| 10:14:56 | RS có thể còn cache active của T1 | Cửa sổ stale-revocation trong TTL đã thiết kế |
| 10:14:59 | Cache T1 tối đa đã hết theo margin | RS cần introspect lại trước khi cho phép |
| 10:15:00 | T1 đến expiry tuyệt đối | T1 không được chấp nhận, dù bản ghi còn ở store |
| 10:15:01 | AS timeout nếu RS thử introspect T1 | RS không cho qua vì không còn bằng chứng hợp lệ |

**Phân tích:**

- Việc Worker xin T2 **không tự thu hồi T1**. T1 chỉ bị vô hiệu bởi expiry, revoke hoặc quy tắc AS khác.
- Nếu T1 bị revoke lúc 10:14:55, cache đã lấy `active:true` tại 10:14:52 có thể cho phép một số request tới gần 10:14:59 **nếu không có invalidation**, nhưng không vượt expiry.
- Một RS yêu cầu **thu hồi gần như tức thời** phải tăng cường read consistency/invalidation hoặc giới hạn TTL mạnh hơn; chỉ dùng expires_in=900 không đủ.
- Worker cần phân biệt lỗi token đã hết hạn với `403` thiếu quyền. Xin token mới với **cùng scope không thể tự sửa một lỗi phân quyền object/tenant**.

## 22. Các sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Coi `expires_in=900` là timestamp | Token bị coi hết hạn sai | Xử lý như số giây thời lượng |
| Dùng `Date.now()` so thẳng với `exp` | Sai đơn vị 1000 lần | Đổi về cùng đơn vị |
| Đợi đúng deadline mới xin token mới | Request đến RS sau expiry | Refresh sớm với margin hợp lý |
| Coi thiếu `expires_in` là token vô hạn | Client dùng credential mãi | Có hợp đồng lifetime/renewal rõ |
| Coi thiếu `exp` ở introspection luôn sai RFC | Từ chối tích hợp không cần thiết | `exp` OPTIONAL; policy có thể yêu cầu riêng |
| Coi thiếu `exp` là không có hạn | RS giữ cache vô thời hạn | TTL ngắn và hợp đồng AS |
| Chỉ kiểm tra `expires_at`, bỏ qua revoke | Token bị thu hồi vẫn dùng | Introspect/đánh giá state đầy đủ |
| Cache `active:true` lâu hơn `exp` | Chấp nhận token quá hạn | Chặn cache TTL bởi expiry |
| Tính TTL cache tại lần phát hành, không tại lần introspect | Dùng bản chụp quá lâu | Tính theo thời gian còn lại |
| Đọc token store từ replica quá trễ mà không có contract | Token mới false inactive, revoked false active | Thiết kế consistency/read path |
| Cho phép stale cache vô hạn khi AS outage | Fail open | Không dùng cache hết hạn |
| Retry hàng loạt token request khi gần hết hạn | Quá tải AS | Single-flight, jitter, bounded backoff |
| Tự retry POST không idempotent sau 401 | Có thể tạo tác vụ trùng | Có idempotency/kiểm tra kết quả |
| Coi `client_id` hoặc scope là bằng chứng token active | Vượt lớp xác minh | Kiểm tra `active` và các policy |
| Dùng token Billing còn hạn tại Orders | Cross-resource replay | Audience validation |
| Log raw token để debug `invalid_token` | Credential leak | Audit ID/reason enum không chứa token |
| Coi access token hết hạn thì refresh token cũng hết hạn | Dẫn tới đăng nhập lại không cần thiết | Phân biệt vòng đời hai credential |
| Coi refresh token hợp lệ sẽ làm T1 sống lại | Dùng token cũ quá hạn | Nhận và dùng token mới |
| Dùng wall-clock điều chỉnh để đo cache TTL mà không kiểm soát | TTL trôi/sai | Đồng bộ đồng hồ, monotonic elapsed |

## 23. Kiểm thử expiration và chuỗi xác minh

Ma trận kiểm thử nên bao phủ các lớp **AS, client, RS, replica, cache và clock**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Token vừa cấp, `expires_in=900` | Client hiểu đúng thời lượng 900 giây |
| Token có `exp` tương lai và AS `active=true` | RS có thể tiếp tục kiểm tra audience/scope/policy |
| `now == exp` | Token bị xem là expired |
| `now > exp` | Không chấp nhận token |
| `now < nbf` | Chưa chấp nhận |
| `exp` là chuỗi thay vì number theo contract | Từ chối metadata không hợp lệ |
| Introspection thiếu `exp` nhưng policy bắt buộc | Không chấp nhận theo contract |
| Introspection thiếu `exp` nhưng có contract cho phép | Có thể tiếp tục với TTL chặt |
| AS trả HTTP 200 + `active=false` | RS trả 401, không coi HTTP 200 là active |
| Record còn ở DB sau expiry | AS trả inactive |
| Token bị revoke trước `exp` | AS xác nhận inactive khi trạng thái đã nhất quán |
| RS cache `active:true` với TTL 30s, token còn 4s | TTL cache không vượt hạn còn lại trừ margin |
| RS cache active hết TTL, AS timeout | Fail closed, không dùng stale cache |
| Client nhận token response sau network latency lớn | Deadline client có margin bảo thủ |
| Client dùng `Date.now()` sai đơn vị | Test phát hiện và sửa |
| Đồng hồ RS lệch nhanh/chậm | Hành vi trong giới hạn clock policy được công bố |
| Hàng trăm request cùng thấy token gần hết hạn | Client single-flight, không tạo hàng trăm token requests |
| Token mới cấp nhưng AS replica chưa nhìn thấy | Phát hiện read-after-write lag; không bỏ qua validation |
| AS replica chưa đồng bộ revoke | Đo được end-to-end revoke enforcement lag |
| Token đã expired nhưng client refresh thất bại | Client không dùng token cũ |
| Access token expired, refresh token còn hợp lệ | Client xin token mới đúng grant/policy |
| Refresh token expired/revoked | Client xử lý `invalid_grant`, không retry vô hạn |
| Client Credentials Grant | Có thể xin access token mới bằng client credentials; không mặc định có refresh token |
| Token chưa hết hạn nhưng audience Billing sai | Orders API từ chối |
| Token chưa hết hạn nhưng thiếu scope | RS từ chối, thường 403 |
| Token chưa hết hạn, đủ scope nhưng sai tenant | RS từ chối theo object-level policy |
| Token mTLS/DPoP-bound nhưng thiếu proof phù hợp | RS từ chối dù `exp` còn tương lai |
| API POST đã thực thi nhưng client nhận 401/timeout | Retry chỉ theo idempotency contract |

### Một kịch bản Given–When–Then

```gherkin
Feature: Hết hạn opaque access token tại Resource Server

  Scenario: Token vừa tới hạn hết hạn
    Given AS đã cấp opaque token T với exp là 10:15:00 UTC
    And Reports API dùng introspection/cached evidence hợp lệ
    When request tới tại 10:15:00 UTC
    Then token T không được chấp nhận
    And Reports API không trả dữ liệu được bảo vệ

  Scenario: Cache introspection không được vượt thời hạn token
    Given token còn hiệu lực 6 giây
    And cache TTL cấu hình là 30 giây
    When RS cache introspection active=true
    Then TTL thực tế không được vượt 6 giây
    And nếu có safety margin thì TTL phải ngắn hơn

  Scenario: AS timeout khi cache đã hết hạn
    Given token introspection cache không còn hiệu lực
    And Authorization Server không thể trả response
    When client gọi protected resource
    Then RS không coi token active
    And RS trả lỗi tạm thời theo API contract
```

`gherkin` trên là kịch bản minh họa, không phải bộ test executable hoàn chỉnh.

## 24. Monitoring và audit hạn dùng token

Các chỉ số nên theo dõi:

- **Token issuance rate** và phân bố `expires_in` theo grant/client/scope profile.
- **Token endpoint latency**, thất bại khi cấp token và tỉ lệ client retry.
- **Introspection active/inactive ratio**, HTTP 5xx/timeout và latency p95/p99.
- **Cache hit/miss**, TTL thực tế và tỉ lệ entry bị hết hạn trước `exp`.
- **Expired-token rejections**, revoked-token rejections và scope/audience rejections; không gộp mọi loại thành một nguyên nhân.
- **Clock drift** giữa các AS/RS instances.
- **Read-after-write visibility lag** của token mới cấp.
- **Revocation propagation/enforcement lag** qua AS replica và RS cache.
- **Refresh failures**, `invalid_grant` và số lần nhiều request đồng thời xin token.
- **API retry/idempotency failures** gần thời điểm token hết hạn.

### Audit mà không lộ credential

Ví dụ:

```json
{
  "event": "oauth.resource_access.denied",
  "request_id": "req-922",
  "service": "reports-api",
  "route": "GET /v1/reports/{id}",
  "reason": "invalid_token",
  "introspection_source": "fresh",
  "status_code": 401
}
```

Không log:

- `Authorization` header hoặc raw opaque access token.
- Refresh token, client secret, client assertion.
- Toàn bộ token response hay raw introspection request body.
- Raw token làm cache key hoặc metric label.
- `sub`/`username`/tenant ID không cần thiết cho mục đích giám sát.

Nếu cần tương quan một token qua nhiều request, dùng audit ID nội bộ đã kiểm soát hoặc HMAC fingerprint với khóa riêng và chính sách riêng tư; không biến token thành một label có cardinality lớn.

## 25. Checklist thiết kế vòng đời hết hạn

### Authorization Server

- [ ] Có chính sách lifetime riêng theo grant/client/resource/scope/risk.
- [ ] Trả `expires_in` khi client cần quản lý TTL; không buộc client đoán.
- [ ] Lưu `expires_at` có thẩm quyền và so sánh bằng nguồn thời gian tin cậy.
- [ ] Token đã hết hạn inactive dù record còn trong store.
- [ ] Introspection trả `active` đúng kiểu, chỉ trả metadata cho RS có quyền.
- [ ] `exp`, `iat`, `nbf` nếu trả đều dùng đúng đơn vị NumericDate.
- [ ] Có thiết kế read-after-write và consistency cho issuance/revocation.
- [ ] Thu hồi token/grant có quy tắc rõ, không lẫn với expiry.
- [ ] Các instance/replica đồng bộ đồng hồ và đo độ trễ trạng thái.

### OAuth client

- [ ] Không giải mã opaque token để tự suy expiry.
- [ ] Phân biệt `expires_in` (giây) và Unix `exp` (giây) nếu hợp đồng cấp thêm.
- [ ] Dùng safety margin phù hợp và cơ chế chủ động renew.
- [ ] Single-flight/jitter/backoff tránh dồn tải token endpoint.
- [ ] Không dùng token đã hết hạn khi AS hoặc refresh bị lỗi.
- [ ] Refresh token, nếu được cấp, có vòng đời và bảo vệ riêng.
- [ ] Retry nghiệp vụ không idempotent theo hợp đồng an toàn.
- [ ] Không log access/refresh token trong request, response hay exception.

### Resource Server

- [ ] Introspection chỉ gửi tới AS được cấu hình tin cậy, qua TLS.
- [ ] `active=false` luôn bị từ chối, dù HTTP introspection trả 200.
- [ ] Có quy tắc rõ khi `exp` thiếu hoặc sai kiểu; không suy token sống vô hạn.
- [ ] Kiểm tra `now >= exp` khi có `exp` theo contract.
- [ ] Cache TTL bị chặn bởi `exp`, policy và yêu cầu revocation lag.
- [ ] Cache key tách issuer/RS/policy, không lộ raw bearer token.
- [ ] Nếu hết cache và AS không xác minh được, không mở quyền.
- [ ] Scope, audience, principal và object/tenant authorization được kiểm tra độc lập.
- [ ] Sender constraint mTLS/DPoP được kiểm tra khi profile yêu cầu.
- [ ] Có test expiry boundary, skew, replica lag, revoke và failover.

## 26. Câu hỏi tự kiểm tra

1. `expires_in=900` nghĩa là 900 giây thời lượng hay mốc Unix timestamp?
2. Vì sao token vẫn có thể inactive khi `exp` chưa tới?
3. Tại sao AS không được chờ cleanup mới xem token hết hạn?
4. `exp` trong introspection response có bắt buộc theo RFC 7662 không?
5. Nếu response thiếu `exp` nhưng trả `active:true`, RS nên quyết định thế nào?
6. Vì sao client thường nên xin token mới **trước** thời điểm hết hạn?
7. Dùng `Date.now()` so trực tiếp với NumericDate `exp` có vấn đề gì?
8. Cache introspection TTL 60 giây có hợp lệ khi token chỉ còn hạn 7 giây không?
9. Tại sao thu hồi trước hạn có thể chưa có hiệu lực ngay tại RS?
10. Khi RS cache hết TTL và AS outage, RS có được dùng metadata cũ không?
11. Refresh token và access token có cùng lifetime không? Vì sao?
12. Trong Client Credentials Grant, client thường làm gì khi access token hết hạn?
13. Vì sao nhiều request đồng thời xin token mới có thể gây thundering herd?
14. Vì sao xin token mới sau lỗi `401` không giải quyết được `403` thiếu scope hoặc sai tenant?
15. Với request `POST`, vì sao retry sau lỗi token cần quan tâm idempotency?
16. Token còn hạn nhưng audience sai API phải xử lý ra sao?
17. Những chỉ số nào chứng minh giới hạn trễ thu hồi trong hệ thống đa vùng?
18. Điểm khác nhau cơ bản giữa kiểm tra expiry của opaque token và JWT là gì?

## 27. Ghi nhớ

**Thời hạn access token** là ranh giới thời gian mà hệ thống xác thực phải thực thi. **`expires_in` trong OAuth token response** là số giây thời lượng client dùng để lên lịch xin token mới; **`exp` trong introspection response** là mốc thời gian tuyệt đối nếu AS cung cấp. Với opaque token, **AS là nguồn sự thật về hiệu lực**, còn RS dựa vào introspection và chỉ cache bằng chứng trong **cửa sổ không vượt expiry**.

**Hết hạn, thu hồi, thiếu scope và sai audience là các nguyên nhân độc lập để từ chối request.** Token chưa hết hạn không tự bảo đảm có quyền truy cập tài nguyên, còn token đã hết hạn không trở lại active chỉ vì refresh token còn dùng được hoặc AS đang lỗi.

Thiết kế an toàn cần có **safety margin ở client, time units đúng, đồng bộ đồng hồ, giới hạn TTL introspection cache, xử lý revoked state và fail closed khi không thể xác minh**. Mức độ dài/ngắn của TTL phải dựa trên rủi ro, hiệu năng, availability và yêu cầu thu hồi thực tế — không phải một con số cố định được dùng cho mọi hệ thống.

### Tài liệu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): mục 5.1 về `expires_in`, access token response và refresh token.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active` bắt buộc; `exp`, `iat`, `nbf` và các metadata tùy chọn.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): xử lý bearer token hết hạn, `invalid_token` và HTTP challenge.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access và refresh token.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): NumericDate và ý nghĩa `exp`, `nbf`, `iat` trong JWT.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn token theo resource/audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained access token dựa trên chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender constraint bằng proof-of-possession.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token và kiểm tra thời gian.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị hiện đại về access token, grant và an toàn client.
