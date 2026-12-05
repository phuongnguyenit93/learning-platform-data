# Token store trong hệ thống opaque access token

Trong một hệ thống **OAuth 2.0 sử dụng opaque access token**, **token store** là thành phần lưu và quản lý trạng thái của các token đã được Authorization Server (AS) phát hành. Vì một opaque token thường chỉ là chuỗi ngẫu nhiên không mang claim có thể giải mã theo định dạng công khai, hệ thống cần một nguồn dữ liệu đáng tin cậy để trả lời các câu hỏi: token có tồn tại không, đã hết hạn hay bị thu hồi chưa, dành cho API nào và có những quyền nào?

Token store giúp AS thực hiện **phát hành, tra cứu, introspection, thu hồi, dọn dẹp và kiểm toán** token. Resource Server (RS) thường không truy cập trực tiếp cơ sở dữ liệu này; nó hỏi AS qua **token introspection** hoặc qua một lớp xác minh nội bộ được kiểm soát. Thiết kế token store ảnh hưởng trực tiếp đến **độ trễ xác minh**, **thời gian nhận biết thu hồi**, **khả năng mở rộng** và **tính sẵn sàng** của hệ thống.

> Phạm vi: Bài này tập trung vào **token store cho opaque access token** trong OAuth 2.0. Nó có thể phối hợp với refresh-token store, kho phiên đăng nhập và hệ thống phân quyền, nhưng các loại dữ liệu đó có vòng đời và chính sách riêng.

## 1. Token store nằm ở đâu trong kiến trúc?

```mermaid
flowchart LR
    Client["Client"] -->|"1. Xin access token"| AS["Authorization Server"]
    AS -->|"2. Tạo token + ghi trạng thái"| Store[("Token store")]
    AS -->|"3. Trả opaque bearer token"| Client
    Client -->|"4. Authorization: Bearer"| RS["Resource Server"]
    RS -->|"5. Introspection có xác thực"| AS
    AS -->|"6. Tra token và trạng thái"| Store
    Store -->|"7. Metadata / trạng thái"| AS
    AS -->|"8. active, scope, aud..."| RS
    RS -->|"9. Xác minh audience, scope và quyền tài nguyên"| RS
```

Các thành phần có trách nhiệm khác nhau:

| Thành phần | Trách nhiệm |
| --- | --- |
| **Authorization Server** | Cấp token, ràng buộc token với client, scope, audience, chủ thể và thời hạn; phục vụ introspection/revocation theo chính sách. |
| **Token store** | Lưu bản ghi trạng thái và metadata tin cậy, hỗ trợ tra cứu nhanh, cập nhật thu hồi, hết hạn và các thao tác quản trị vòng đời. |
| **Resource Server** | Xác minh token bằng cơ chế đáng tin cậy; kiểm tra scope, audience và quyền truy cập từng tài nguyên. |
| **Client** | Nhận, giữ bí mật và trình bearer token qua HTTPS; không truy cập token store và không tự suy ra claim từ opaque token. |
| **Cache introspection** (nếu có) | Giảm số lần truy vấn AS/store; có giới hạn TTL và độ trễ phát hiện thu hồi. |

**Không đồng nhất token store với introspection endpoint.** Token store là lớp dữ liệu và logic quản lý token; introspection endpoint theo RFC 7662 là giao diện được bảo vệ để thành phần được ủy quyền hỏi trạng thái token. AS có thể kiểm tra thêm issuer, chính sách, quyền công bố metadata và tình trạng phiên trước khi trả lời.

## 2. Token store lưu những gì?

Đối với một opaque access token, bản ghi thường có các thông tin sau:

| Trường dữ liệu | Mục đích | Lưu ý thiết kế |
| --- | --- | --- |
| `token_digest` / lookup key | Khóa để tìm đúng bản ghi khi nhận chuỗi token. | Nên là giá trị dẫn xuất một chiều từ token có entropy cao; tránh lưu token thô. |
| `token_type` | Phân biệt access token với những loại token khác. | Tránh để refresh token được chấp nhận như access token. |
| `issuer` | AS phát hành token. | Cần tách biệt tenant/issuer khi có nhiều vùng tin cậy. |
| `client_id` | Client được cấp token. | Không mặc định client cũng là người dùng. |
| `subject` | Chủ thể có liên quan, nếu có. | Có thể là user hoặc service; phụ thuộc grant. |
| `audience` / `resource` | API nhận token hợp lệ. | Một hoặc nhiều audience theo chính sách; RS phải đối chiếu. |
| `scope` | Tập quyền được cấp, ví dụ `orders.read`. | Cần lưu theo tập giá trị, không kiểm tra bằng chuỗi con. |
| `issued_at`, `not_before`, `expires_at` | Các mốc thời gian hiệu lực. | Dùng thời gian tin cậy ở server; kiểm tra hạn ngay cả khi có TTL dọn dẹp. |
| `status`, `revoked_at` | Trạng thái hiệu lực, thời điểm thu hồi. | Thu hồi là cập nhật trạng thái nghiệp vụ, không chỉ xóa cache. |
| `grant_id` / `session_id` (tùy chọn) | Liên kết nhiều token trong cùng phiên/ủy quyền. | Hữu ích để thu hồi theo nhóm khi chính sách yêu cầu. |
| `created_at`, `updated_at`, phiên bản | Vận hành, đối soát thay đổi và kiểm toán. | Không đưa toàn bộ metadata vào phản hồi introspection. |

Không phải hệ thống nào cũng cần tất cả các trường; điều quan trọng là có **dữ liệu đủ và đáng tin** để đánh giá các điều kiện mà RS phải kiểm tra. Ví dụ, token được cấp theo **Client Credentials** có thể không có danh tính người dùng tương tự luồng Authorization Code.

### Mô hình bảng minh họa

Một hệ thống chỉ cho phép **một audience trên mỗi access token** có thể dùng mô hình PostgreSQL tối giản:

```sql
CREATE TABLE oauth_access_tokens (
    token_digest BYTEA PRIMARY KEY,
    issuer TEXT NOT NULL,
    client_id TEXT NOT NULL,
    subject_id TEXT NULL,
    audience TEXT NOT NULL,
    scopes TEXT[] NOT NULL,
    grant_id TEXT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    not_before TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('active', 'revoked')),
    revoked_at TIMESTAMPTZ NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CHECK (expires_at > issued_at),
    CHECK ((status = 'revoked') = (revoked_at IS NOT NULL))
);

CREATE INDEX oauth_access_tokens_grant_idx
    ON oauth_access_tokens (grant_id)
    WHERE grant_id IS NOT NULL;

CREATE INDEX oauth_access_tokens_expiry_idx
    ON oauth_access_tokens (expires_at);
```

Đây là **lược đồ tham khảo**, chưa phải migration hoàn chỉnh cho production. Nó giả định ứng dụng cung cấp giá trị `token_digest` đã dẫn xuất an toàn, cấp thời gian thống nhất, kiểm soát `issuer` và chỉ dùng bảng này cho **access token**. Nếu token có nhiều audience, nên dùng mô hình tập audience được xác định rõ và kiểm tra tương ứng; không gộp các audience vào chuỗi để tìm kiếm tùy tiện.

**Không cần lưu một cột `expired` cập nhật liên tục.** Token hết hạn theo thời gian: một bản ghi có `status='active'` nhưng `expires_at <= now()` vẫn phải được coi là **không hoạt động**. TTL xóa vật lý phục vụ tiết kiệm dung lượng, **không thay thế kiểm tra thời hạn ở mỗi lần xác minh**.

## 3. Tạo token an toàn và chỉ lưu giá trị dẫn xuất

Opaque access token dùng dưới dạng bearer token phải **khó đoán**. Nên tạo giá trị bằng bộ sinh số ngẫu nhiên mật mã (CSPRNG), với entropy đủ mạnh; một lựa chọn phổ biến là **32 byte ngẫu nhiên (256 bit)**, mã hóa base64url để truyền qua HTTP.

Quy trình phát hành điển hình:

1. AS xác nhận grant và chính sách cấp quyền; tính scope, audience, subject và thời hạn hợp lệ.
2. AS sinh một chuỗi opaque token mới bằng CSPRNG. Không tạo token từ ID tăng dần, timestamp, email hay UUID có cấu hình dễ dự đoán.
3. AS tính **lookup digest** từ toàn bộ token, chẳng hạn **HMAC-SHA-256 với khóa bí mật** chỉ AS được truy cập. Với token thật sự ngẫu nhiên có entropy cao, hash mật mã mạnh cũng có thể dùng làm khóa tra cứu; HMAC bổ sung một lớp phòng thủ nếu kho dữ liệu bị lộ.
4. AS lưu **digest + metadata + trạng thái** trong token store và xác nhận ghi thành công trước khi trả token.
5. AS trả **token thô chỉ một lần qua kênh HTTPS** tới client, kèm `token_type`, `expires_in` và scope nếu thích hợp.

Ví dụ *mã giả TypeScript*, tập trung vào dữ liệu được lưu:

```ts
import { randomBytes, createHmac } from "node:crypto";

// Khóa này được cấp từ hệ quản lý khóa/bí mật an toàn, không hard-code.
declare const lookupHmacKey: Buffer;

function base64url(bytes: Buffer): string {
  return bytes.toString("base64url");
}

function lookupDigest(token: string): Buffer {
  return createHmac("sha256", lookupHmacKey).update(token, "utf8").digest();
}

async function issueAccessToken(grant: ValidatedGrant, store: TokenStore) {
  const accessToken = base64url(randomBytes(32));
  const now = new Date();
  const expiresAt = new Date(now.getTime() + grant.ttlSeconds * 1000);

  await store.insert({
    tokenDigest: lookupDigest(accessToken),
    issuer: grant.issuer,
    clientId: grant.clientId,
    subjectId: grant.subjectId ?? null,
    audience: grant.audience,
    scopes: grant.scopes,
    issuedAt: now,
    notBefore: now,
    expiresAt,
    status: "active",
  });

  return {
    access_token: accessToken,
    token_type: "Bearer",
    expires_in: grant.ttlSeconds,
    scope: grant.scopes.join(" "),
  };
}
```

`ValidatedGrant` và `TokenStore` là kiểu giả định của hệ thống; ví dụ không bao gồm mọi kiểm tra grant, giới hạn TTL, xử lý lỗi lưu trữ và quản lý khóa production. Không log đối tượng trả về chứa `access_token`.

**Lưu ý về HMAC key rotation:** nếu đổi khóa HMAC để tính lookup digest, token đang còn hiệu lực được tạo dưới khóa cũ sẽ không còn tra cứu được nếu chỉ dùng khóa mới. Cần chiến lược **key version / nhiều khóa tra cứu trong giai đoạn chuyển đổi**, hoặc quá trình thay đổi được kiểm soát để các token cũ hết hạn trước khi bỏ khóa. Không đưa giá trị khóa vào cơ sở dữ liệu.

Khác với mật khẩu thường có entropy thấp, một opaque token sinh đủ ngẫu nhiên không cần thuật toán hash mật khẩu chậm để chống dò từ điển; hãy ưu tiên bảo vệ nguồn ngẫu nhiên, token thô, khóa HMAC và quyền truy cập store.

## 4. Vòng đời của một bản ghi access token

```mermaid
stateDiagram-v2
    [*] --> Active: Grant được duyệt, phát hành và lưu token
    Active --> Revoked: Thu hồi trước hạn
    Active --> Expired: Đến expires_at
    Revoked --> Purged: Dọn dẹp sau thời hạn lưu
    Expired --> Purged: Dọn dẹp sau thời hạn lưu
    Purged --> [*]
```

Sơ đồ mô tả **trạng thái logic**. `Expired` có thể được suy ra từ đồng hồ mà không cần cập nhật trường `status`. Một token đã `Revoked` vẫn là token không hoạt động dù `expires_at` chưa tới; dữ liệu của token có thể còn được giữ một thời gian để phục vụ kiểm toán hay phát hiện bất thường.

| Thời điểm | Thao tác | Điều kiện quan trọng |
| --- | --- | --- |
| **Issue** | Sinh token, ghi bản ghi trạng thái `active`, trả token cho client. | Không trả token trước khi dữ liệu cần cho introspection được ghi bền vững. |
| **Use** | Client gọi API; RS xác minh token. | Luôn kiểm tra audience, scope và quyền tài nguyên. |
| **Introspect** | AS tra store và xác định `active`. | Kiểm tra cả thời hạn, `not_before`, thu hồi và chính sách phiên/quyền nếu áp dụng. |
| **Refresh** | Nếu có refresh token hợp lệ, AS cấp access token mới. | Refresh token nằm trong cơ chế/kho quản lý phù hợp; token cũ không mặc nhiên bị thu hồi khi token mới được cấp. |
| **Revoke** | AS chuyển trạng thái token sang bị thu hồi. | Cập nhật atomically, làm rõ phạm vi thu hồi một token hay cả grant/phiên. |
| **Expire/Purge** | Hết hiệu lực logic và xóa dữ liệu vật lý khi đủ điều kiện. | Không xóa quá sớm nếu còn yêu cầu điều tra, kiểm toán hoặc đối soát. |

Sự kiện “người dùng đăng xuất” có thể kích hoạt thu hồi token theo chính sách, nhưng **chỉ xóa token phía client không làm vô hiệu hóa bản sao đã bị đánh cắp**. Nếu cần thu hồi trên AS, phải kích hoạt cơ chế revocation và đảm bảo RS nhận biết trạng thái trong thời gian mục tiêu.

## 5. Resource Server tra cứu token thông qua introspection

OAuth 2.0 Token Introspection (RFC 7662) cho phép RS hoặc thành phần được cấp quyền hỏi AS token đang **active** hay không. Thông thường RS phải **xác thực hoặc được cấp quyền** khi gọi endpoint này; AS phải giới hạn metadata trả về theo quyền của bên gọi.

Ví dụ yêu cầu từ **RS tới AS**, không phải từ trình duyệt:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <thong-tin-xac-thuc-rs>
Content-Type: application/x-www-form-urlencoded

token=opq_sample_access_token&token_type_hint=access_token
```

`token_type_hint` chỉ là **gợi ý**; AS vẫn phải xác minh loại token thực tế. `Basic` ở đây minh họa một cách xác thực RS, không bắt buộc mọi hệ thống dùng nó; token endpoint và introspection endpoint có thể áp dụng cơ chế xác thực khác phù hợp tiêu chuẩn/triển khai.

Khi token còn hợp lệ, AS có thể trả:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "sales-portal",
  "token_type": "Bearer",
  "sub": "user-123",
  "aud": "orders-api",
  "exp": 1795000600
}
```

Ngoài `active`, các field introspection được công bố tùy AS và chính sách; RS không được tự giả định field thiếu là quyền mặc định. Nếu token đã bị thu hồi, hết hạn, chưa được phép sử dụng hoặc không được phép introspect, phản hồi có thể chỉ gồm:

```json
{ "active": false }
```

Quy trình logic tại AS:

```text
RS xác thực với introspection endpoint
            |
            v
AS kiểm tra RS có được phép introspect không
            |
            v
Tính lookup digest từ token được gửi tới
            |
            v
Tra token store theo digest và phạm vi issuer
            |
            +-- Không tìm thấy -> {"active": false}
            |
            v
Kiểm tra token_type, status, not_before, expires_at
và các ràng buộc cấp quyền/phiên nếu AS áp dụng
            |
            +-- Không thỏa -> {"active": false}
            |
            v
Giới hạn metadata theo chính sách công bố cho RS
            |
            v
Trả {"active": true, ...} qua HTTPS
```

Sau đó **RS phải kiểm tra thêm** rằng token dành cho chính API của nó (`aud`), có scope tương ứng với hành động và chủ thể có quyền với tài nguyên được yêu cầu. `active: true` chỉ nói token hoạt động theo đánh giá của AS, **không có nghĩa được phép làm mọi thao tác trên mọi bản ghi**.

Nếu store hoặc AS bị lỗi/timeout, AS **không nên trả `active: false` giả** chỉ để che lỗi hạ tầng: đó là tình huống “chưa xác minh được”, khác với “đã xác minh là token không hoạt động”. RS cần phản hồi có kiểm soát theo chính sách khả dụng và bảo mật.

## 6. Thu hồi token chính xác và nhất quán

Thu hồi là thao tác thay đổi **nguồn dữ liệu về hiệu lực token**. Với token store bền vững, có thể cập nhật trạng thái bằng thao tác điều kiện:

```sql
UPDATE oauth_access_tokens
SET status = 'revoked',
    revoked_at = now(),
    updated_at = now()
WHERE token_digest = :token_digest
  AND status = 'active';
```

Ví dụ trên giả định `:token_digest` đã được tính phía AS. Trong ứng dụng thật nên dùng **parameterized query**, kiểm soát quyền của bên yêu cầu thu hồi và tránh truyền token thô qua log hoặc query string. Cập nhật nhiều lần cho cùng token nên có **ngữ nghĩa idempotent** ở mức API: token đã bị thu hồi không trở lại trạng thái active.

Các phạm vi thu hồi thường gặp:

- **Một access token**: chỉ vô hiệu hóa token được chỉ định.
- **Một grant/phiên**: vô hiệu hóa nhiều token liên quan khi người dùng đăng xuất, đổi quyền hoặc có sự kiện rủi ro.
- **Một client hay chủ thể**: thao tác quản trị được bảo vệ chặt, thường ảnh hưởng nhiều grant và cần kiểm soát tải.

Nếu một yêu cầu thu hồi phạm vi lớn phải cập nhật nhiều bản ghi, cần thiết kế giao dịch, job có thể chạy lại hoặc **revocation epoch/version** để RS/AS đánh giá phiên bản còn được chấp nhận. Chỉ phát sự kiện bất đồng bộ nhưng vẫn để token store báo `active: true` lâu có thể tạo khoảng trống bảo mật.

### Race condition cần suy xét

Giả sử introspection đọc `active: true` ngay trước khi thao tác thu hồi được commit. RS có thể sử dụng kết quả đó thêm một khoảng rất ngắn, hoặc lâu hơn nếu cache. **Không thể cam kết thu hồi tức thì trên mọi RS chỉ bằng một lệnh `UPDATE`**. Cần đặt mục tiêu thời gian thu hồi, TTL cache, khả năng đọc dữ liệu nhất quán và cơ chế invalidation tương ứng với độ nhạy cảm.

Đừng “thu hồi” chỉ bằng cách xóa cache trong khi bản ghi nguồn vẫn active: lần cache miss tiếp theo sẽ lại nhận `active: true`.

## 7. Cache token store và cache introspection

Cần phân biệt hai lớp cache:

| Lớp | Đặt tại đâu | Lợi ích | Rủi ro |
| --- | --- | --- | --- |
| **AS-side token lookup cache** | AS hoặc lớp lưu trữ phía AS | Giảm số lượt đọc kho dữ liệu chính. | Có thể trả trạng thái token cũ sau thu hồi. |
| **RS-side introspection cache** | RS, API gateway hoặc thư viện xác minh | Giảm lượt gọi introspection qua mạng và tải AS. | RS tiếp tục tin kết quả `active: true` đã cache. |

Nếu có **cả hai lớp**, thời gian nhận biết thu hồi có thể chịu ảnh hưởng của cả hai cơ chế; không được chỉ kiểm tra TTL của RS rồi tuyên bố đáp ứng mục tiêu thu hồi. Nên dùng invalidation nhất quán và đo thời gian thực từ lúc thu hồi được commit đến lúc mọi RS từ chối token.

Một công thức định hướng TTL cho cache kết quả đang active:

```text
remaining = expires_at - current_time - allowed_clock_skew
ttl = max(0, min(policy_max_ttl, remaining))
```

Đây là **giới hạn trên**, không phải cam kết thu hồi: nếu chính sách yêu cầu thu hồi gần tức thời, có thể không cache kết quả active hoặc cần cơ chế đẩy tín hiệu vô hiệu hóa. Không kéo dài cache quá `exp` chỉ vì AS đang lỗi.

**Khóa cache** phải ràng buộc token với ngữ cảnh tin cậy (issuer, loại token, audience/RS nếu cần); không ghép thông tin từ nhiều hệ thống xác thực vào một không gian cache thiếu phân tách. Tránh dùng token thô làm khóa dễ bị xuất hiện trong log hoặc metric; có thể dùng digest có kiểm soát. Với token không hợp lệ, cache `active: false` trong TTL ngắn có thể giảm tải dò quét, nhưng vẫn phải xét hệ quả khi có sự cố hoặc thay đổi trạng thái.

## 8. Lựa chọn công nghệ lưu trữ

Token store **không bắt buộc** là một loại cơ sở dữ liệu cụ thể. Cần lựa chọn dựa trên yêu cầu nhất quán, tần suất tra cứu, thời hạn token, phạm vi thu hồi và mô hình vận hành:

| Phương án | Điểm mạnh | Điều kiện/rủi ro cần kiểm soát |
| --- | --- | --- |
| **Cơ sở dữ liệu quan hệ** (ví dụ PostgreSQL) | Giao dịch, chỉ mục, truy vấn theo grant/client, audit và cập nhật trạng thái có điều kiện. | Tải đọc introspection cao; cần connection pool, replica/caching phù hợp và kiểm soát độ trễ replica. |
| **Key-value store có độ bền phù hợp** | Tra cứu token theo khóa nhanh, dễ chia phân vùng, có cơ chế TTL. | Cần làm rõ tính bền vững, nhất quán đọc/ghi, atomic revoke, xử lý lỗi vùng và dọn dẹp. |
| **Redis hoặc bộ nhớ phân tán** | Tốc độ lookup cao, TTL tự nhiên; phù hợp cho cache hay store khi thiết kế chấp nhận đặc tính của nó. | Với vai trò nguồn dữ liệu chính cần đánh giá persistence, replication, failover và nguy cơ mất trạng thái thu hồi. |
| **Kho chính + cache** | Kết hợp nguồn trạng thái bền vững với đường đọc nhanh. | Invalidation, race condition, độ trễ cập nhật, phân tách quyền và quan sát cache là bài toán bắt buộc. |

Một thiết kế phổ biến là **nguồn dữ liệu chính có khả năng cập nhật atomically**, với cache trạng thái token TTL ngắn. Nhưng nếu cơ chế replication/đồng bộ dẫn tới **đọc dữ liệu cũ** sau thu hồi, hiệu quả bảo mật có thể kém hơn mong đợi.

### Nhiều vùng và nhất quán

Khi AS ở nhiều region, phải xác định vùng nào là **nguồn ghi có thẩm quyền** và có thể có bao nhiêu độ trễ giữa ghi và đọc. Với thu hồi ở region A nhưng introspection ở region B đọc từ replica cập nhật chậm, token có thể vẫn được báo active. Các endpoint độ rủi ro cao có thể cần đường đọc **strongly consistent**, routing theo home region hoặc cơ chế invalidation tức thời có kiểm chứng.

Không có phương án đa vùng nào vừa **luôn sẵn sàng lúc phân vùng mạng**, vừa **luôn nhìn thấy mọi cập nhật thu hồi ngay** mà không có đánh đổi. Cần nêu rõ ưu tiên bảo mật và SLO, thay vì mặc nhiên chọn cấu hình đọc nhanh nhất.

## 9. Cân bằng độ trễ, TTL và chi phí introspection

Giả sử một cụm API có **3.000 request/giây**, mỗi request cần xác minh opaque token:

- Nếu không có cache và mỗi request cần một introspection, lượng gọi AS có thể lên đến **3.000 lượt/giây**.
- Nếu RS đạt **90% cache hit** với tập token được dùng lại, lượng request introspection trung bình có thể giảm còn khoảng **300 lượt/giây** trong mô hình giả định này.
- Nếu một phần lưu lượng là token duy nhất cho mỗi request, cache hit sẽ thấp; tăng TTL bừa bãi chỉ để cải thiện số liệu có thể làm trễ phát hiện token bị thu hồi.

Các con số là **minh họa tính toán**, không phải benchmark. Cần đo thực tế:

- p50/p95/p99 latency của introspection và lookup tại token store;
- tỷ lệ cache hit/miss, timeout, `active: false`, số lượt thu hồi và độ trễ nhận biết thu hồi;
- tải kết nối DB, số truy vấn theo grant, tốc độ tạo/dọn token, thời gian replication lag;
- lỗi cache, failover, tải tăng đột biến và giới hạn dung lượng.

Để giảm tải, có thể dùng **single-flight request coalescing** cho nhiều introspection đồng thời của cùng token, cache TTL phù hợp và connection pool. Nên rate limit introspection theo RS để tránh bị lạm dụng; tránh log token ở các công cụ quan sát.

## 10. Khi token store gặp sự cố thì xử lý thế nào?

Một token không tìm thấy trong kho **khi tra cứu thành công** khác với trường hợp **không đọc được kho**. Hệ thống phải giữ ranh giới đó:

| Tình huống | AS/RS nên xử lý |
| --- | --- |
| Tra cứu thành công, không có token tương ứng | AS trả `active: false` theo introspection; RS từ chối. |
| Bản ghi có `status=revoked` hoặc `expires_at` đã qua | AS trả `active: false`; RS từ chối. |
| Store timeout, mất kết nối hoặc lỗi nội bộ | Trả lỗi dịch vụ/xác minh không sẵn sàng; không giả mạo `active: true` hay `active: false`. |
| Store chỉ đọc được replica có dữ liệu cũ | Đánh giá chính sách consistency; không coi kết quả cũ là bằng chứng mới nhất khi yêu cầu thu hồi nghiêm ngặt. |
| RS có introspection cache còn hiệu lực theo chính sách | Có thể dùng trong khoảng TTL đã chấp thuận; tiếp tục kiểm tra quyền động nếu cần. |
| Cache hết hạn và không thể introspect | **Từ chối cấp quyền khi chưa xác minh**; cân nhắc trả `503` hoặc lỗi hạ tầng phù hợp, thay vì cho phép truy cập. |
| Store lỗi giữa lúc phát hành token | AS không trả token cho client khi chưa ghi chắc chắn thông tin cần để introspect token. |

Các biện pháp vận hành cần có gồm timeout có giới hạn, retry có backoff/jitter, circuit breaker, giới hạn đồng thời, đa instance AS, bảo vệ cơ sở dữ liệu và cảnh báo theo tỷ lệ lỗi. Nếu nghiệp vụ yêu cầu dùng kết quả xác minh cũ **vượt TTL** khi AS gặp sự cố, đó phải là quyết định rủi ro rõ ràng và được giới hạn theo loại API; không xem là hành vi mặc định.

**Với JWT**, RS thường có thể xác minh chữ ký cục bộ khi đã có khóa tin cậy, nên không phải lookup token store trên mỗi request. Đổi lại, JWT tự xác minh không tự biết token bị thu hồi trước `exp`; nếu thiết kế JWT + denylist/online revocation check, hệ thống lại cần kho trạng thái và chính sách khả dụng tương ứng.

## 11. Phân quyền truy cập và bảo vệ token store

Token store là **hệ thống bảo mật trọng yếu**; một bản ghi bị sửa sai có thể khiến token đã thu hồi hoạt động lại, mở rộng scope hoặc đổi audience:

1. **Tách quyền đọc và ghi:** dịch vụ cấp/thu hồi token được cấp quyền cập nhật phù hợp; RS không có quyền SQL trực tiếp vào store chỉ để introspect.
2. **Xác thực dịch vụ:** introspection/revocation endpoint phải xác thực hoặc cấp quyền cho thành phần gọi theo chính sách; giới hạn khả năng xem metadata và phạm vi token được thao tác.
3. **Bảo vệ dữ liệu:** dùng TLS khi kết nối; mã hóa dữ liệu lưu trữ theo rủi ro; giữ khóa HMAC/KMS riêng với DB; giới hạn quyền backup và truy cập quản trị.
4. **Giảm rò rỉ token:** không lưu token plaintext, không đưa bearer token vào log, metric, URL, trace, crash report hoặc câu lệnh SQL ghi log.
5. **Kiểm toán hoạt động nhạy cảm:** ghi actor/service, thời gian, loại hành động, lý do thu hồi và định danh an toàn; không ghi token thô.
6. **Kiểm soát quyền nghiệp vụ tại RS:** ngay cả token `active: true` với scope đúng vẫn cần kiểm tra quyền đối tượng/tenant.
7. **Chống lạm dụng:** giới hạn tốc độ cấp token, introspection và revocation; theo dõi bất thường nhưng tránh tiết lộ token hợp lệ qua thông báo lỗi.

Lưu digest trong DB giúp giảm thiệt hại nếu bản sao dữ liệu bị lộ, nhưng **không** giải quyết mọi rủi ro: người có quyền sửa DB vẫn có thể thao túng metadata; người có quyền truy cập HMAC key và giá trị token có thể tính lại lookup digest; người lấy được bearer token còn hiệu lực vẫn có thể phát lại token.

## 12. Tình huống thực tế: thu hồi token trong hệ thống nhiều API

Giả sử `sales-portal` được cấp opaque access token cho `orders-api`, scope `orders.read`, thời hạn **15 phút**. AS lưu **HMAC digest**, audience, scope và `expires_at` trong token store; RS cache introspection **tối đa 20 giây**.

```mermaid
sequenceDiagram
    autonumber
    participant C as sales-portal
    participant RS as orders-api
    participant AS as Authorization Server
    participant DB as Token store
    C->>RS: GET /orders/42, Bearer opaque_token
    RS->>AS: Introspection (cache miss)
    AS->>DB: Lookup HMAC digest
    DB-->>AS: active, aud=orders-api, scope=orders.read
    AS-->>RS: active=true + metadata
    RS-->>C: 200 nếu còn quyền đọc đơn hàng
    Note over AS,DB: Sự kiện thu hồi token
    AS->>DB: UPDATE status=revoked (commit)
    DB-->>AS: Thành công
    C->>RS: GET /orders/42 lần tiếp theo
    Note over RS: Cache cũ có thể còn hiệu lực tối đa TTL
    RS->>AS: Introspection khi cache hết hạn
    AS->>DB: Lookup digest, kiểm tra revoked
    DB-->>AS: revoked
    AS-->>RS: active=false
    RS-->>C: 401 invalid_token
```

Bài học từ tình huống:

- Thu hồi phải cập nhật **nguồn trạng thái chính**, không chỉ xóa token khỏi trình duyệt.
- Cache tại RS giúp giảm tải nhưng tạo **độ trễ nhận biết thu hồi**. Nếu yêu cầu bảo mật là ngừng truy cập trong vài giây, TTL 20 giây có thể không đáp ứng.
- `orders-api` phải kiểm tra `aud=orders-api`, scope `orders.read` và quyền thực sự đối với đơn hàng `42`, không chỉ dựa vào `active=true`.
- Nếu DB mất kết nối lúc cache hết hạn, không được mặc định coi token vẫn hoạt động.
- Nếu AS sử dụng replica đọc chậm hoặc cache nội bộ, phải tính cả độ trễ ấy vào mục tiêu thu hồi.

## 13. Checklist thiết kế token store

- [ ] Token được sinh bằng CSPRNG, có entropy đủ mạnh và được trình qua HTTPS dưới dạng bearer; không dùng dữ liệu có thể dự đoán.
- [ ] Store lưu **digest/HMAC lookup key** và metadata cần thiết, không lưu token thô khi không có lý do bắt buộc.
- [ ] Có cách vận hành và xoay khóa lookup an toàn cho token đang sống.
- [ ] Mô hình dữ liệu phân biệt rõ issuer, client, subject, audience, scope, thời hạn, trạng thái và nhóm grant/phiên nếu cần.
- [ ] Introspection endpoint xác thực/cấp quyền RS, không công bố metadata vượt mức cần thiết.
- [ ] `active` được tính từ trạng thái store **và** `not_before`, `expires_at`, thu hồi, chính sách liên quan.
- [ ] RS luôn kiểm tra audience, scope và quyền tài nguyên/tenant sau khi xác minh token.
- [ ] Thu hồi là thao tác idempotent có kiểm soát; phạm vi một token, một grant hay cả phiên được định nghĩa rõ.
- [ ] TTL cache và độ trễ replica đáp ứng mục tiêu nhận biết thu hồi; có invalidation/kiểm tra trực tuyến khi nghiệp vụ cần.
- [ ] Có timeout, retry giới hạn, circuit breaker và xử lý lỗi store/AS theo hướng **không cấp quyền khi chưa đủ căn cứ xác minh**.
- [ ] Có theo dõi p95/p99, tỉ lệ cache hit, lỗi introspection, độ trễ replication, thời gian thu hồi thực tế và dung lượng store.
- [ ] Có cơ chế dọn dữ liệu hết hạn, giữ lại audit theo chính sách và kiểm soát quyền truy cập backup/khóa bí mật.

## 14. Câu hỏi tự kiểm tra

1. Token store khác introspection endpoint ở nhiệm vụ nào?
2. Vì sao `status=active` trong DB chưa đủ để kết luận token còn hợp lệ?
3. Nếu chỉ xóa bản ghi khỏi cache RS mà chưa thu hồi trong store, hệ thống có thể xảy ra điều gì?
4. Vì sao lưu HMAC digest thay vì token thô làm giảm rủi ro? Việc xoay khóa HMAC có hệ quả gì?
5. Với introspection cache TTL 30 giây và replica có độ trễ, có thể cam kết thu hồi tức thời không?
6. Nếu token store timeout, AS nên trả `active: false` hay phản ánh lỗi xác minh? Vì sao?
7. Khi chuyển từ opaque sang JWT để giảm phụ thuộc introspection, những bài toán thu hồi và khóa ký nào xuất hiện?

**Ghi nhớ:** Token store là nguồn trạng thái của **opaque access token**; nó hỗ trợ introspection và thu hồi nhưng chỉ an toàn khi kết hợp **sinh token khó đoán, lưu trữ bảo mật, kiểm tra audience/scope, quản lý thời hạn, caching có giới hạn và xử lý sự cố theo hướng không cấp quyền khi chưa xác minh**. RS luôn là nơi thực thi quyết định truy cập với tài nguyên cụ thể.

**Tài liệu chuẩn tham khảo:** RFC 6749 (OAuth 2.0 Authorization Framework), RFC 6750 (OAuth 2.0 Bearer Token Usage), RFC 7662 (OAuth 2.0 Token Introspection), RFC 7009 (OAuth 2.0 Token Revocation), RFC 9700 (Best Current Practice for OAuth 2.0 Security).
