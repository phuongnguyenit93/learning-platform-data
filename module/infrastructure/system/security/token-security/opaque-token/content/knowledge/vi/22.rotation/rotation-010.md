# Kiểm thử rotation trong OAuth 2.0: refresh token, opaque access token và vòng đời credential

**Rotation** là quá trình thay một credential/token/khóa đang được sử dụng bằng một giá trị mới theo một chính sách có kiểm soát. Nhưng **kiểm thử rotation** không chỉ kiểm tra “giá trị mới khác giá trị cũ”. Kiểm thử đúng phải chứng minh: **cái cũ bị vô hiệu theo đúng phạm vi**, cái mới chỉ có quyền đã được cấp, **không có hai nhánh hợp lệ ngoài chính sách khi request đồng thời**, phát hiện replay, không hồi sinh token sau lỗi/rollback, và Resource Server (RS) thực thi trạng thái mới trong khoảng thời gian cam kết.

Bài **“Kiểm thử rotation”** thuộc chương **Rotation** của module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`. Trong OAuth 2.0 dùng **opaque access token**, Authorization Server (AS) phát hành token và quản lý trạng thái; RS thường xác minh qua **introspection RFC 7662**. Bài liên hệ rotation với scope, audience, hạn dùng, thu hồi, caching, nhiều vùng triển khai và khả năng chịu lỗi. Các trường hợp mở rộng gồm **refresh token rotation**, **client secret/private key/certificate rotation**, **khóa HMAC tra cứu opaque token** và **khóa mã hóa dữ liệu lưu**.

> **Cốt lõi:** Đối với **refresh token rotation nghiêm ngặt**, mỗi lần refresh thành công sẽ phát hành refresh token mới và khiến refresh token cũ không còn dùng để refresh. **Phát lại refresh token đã dùng phải được phát hiện theo chính sách bảo mật**, thường dẫn tới thu hồi refresh token đang hoạt động của cùng grant/family. Tuy nhiên, **rotation refresh token không tự bắt buộc thu hồi access token cũ**: đây là hai credential, hai chính sách và hai phép kiểm thử khác nhau.

## 1. Vì sao rotation phải có kiểm thử riêng?

Các unit test thông thường có thể chỉ kiểm tra HTTP 200 khi gọi token endpoint, nhưng vẫn bỏ sót lỗi bảo mật nghiêm trọng:

- Hai request refresh dùng cùng refresh token cũ **cùng thành công**, sinh hai nhánh refresh token cùng hợp lệ.
- AS trả refresh token mới nhưng quên đánh dấu token cũ đã dùng.
- Một request refresh đã commit nhưng response bị mất; client retry làm AS hiểu nhầm replay và hủy cả phiên, hoặc AS cấp lại token cũ mà không có cơ chế an toàn.
- Token family bị thu hồi, nhưng một AS replica khác vẫn cấp refresh token mới.
- Access token gắn scope/audience rộng hơn grant ban đầu sau refresh.
- Khóa client secret mới được chấp nhận, nhưng secret cũ **chưa bao giờ hết được chấp nhận**.
- Khóa HMAC tra cứu opaque token đổi, khiến mọi token cũ **không thể introspect** dù chưa hết hạn.
- RS giữ `active:true` trong cache quá deadline, nên tiếp tục chấp nhận token sau khi bị thu hồi.

**Kiểm thử rotation** là kiểm thử một **giao thức thay đổi trạng thái bảo mật theo thời gian**, không chỉ kiểm thử một request HTTP đơn lẻ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt các loại rotation và **trạng thái phải thay đổi** ở AS, client/BFF và RS.
2. Xây dựng invariant cho refresh-token family, replay, concurrent refresh và thu hồi.
3. Viết test với **fake clock**, backend trạng thái kiểm soát được và fault injection.
4. Kiểm tra **OAuth error semantics** khác với HTTP/network timeout và introspection.
5. Kiểm thử rotation khóa/credential với thời gian overlap và phương án rollback.
6. Định nghĩa tiêu chí phát hành, SLO lan truyền, log/metric và kiểm thử không có side effect.

## 2. Rotation của cái gì? Đừng gom các khái niệm

| Loại rotation | Vật được thay | Bên thực hiện | Điều thường phải kiểm thử |
|---|---|---|---|
| **Refresh token rotation** | Refresh token `RT_n` → `RT_n+1` | AS và OAuth client/BFF | Token cũ không dùng lại, chống replay, duy trì grant/scopes |
| **Access token renewal** | Access token `AT_n` → `AT_n+1` | AS cấp, client sử dụng | Token mới hợp lệ, đúng audience/scope/expiry; token cũ theo policy |
| **Client secret rotation** | `secret-A` → `secret-B` | AS registry + confidential client | Rollout, overlap hữu hạn, hết hiệu lực của secret cũ |
| **`private_key_jwt` key rotation** | Khóa ký assertion của client | Client + AS registry/JWKS | Chữ ký, `kid`, alg allowlist, claim và revoke khóa cũ |
| **mTLS certificate rotation** | Chứng chỉ/khóa TLS của client | PKI/client/AS/RS | Auth handshake, identity mapping, binding token nếu có |
| **HMAC lookup key rotation** | Khóa tạo fingerprint token | AS token store | Lookup token cũ qua key version, retirement đúng lúc |
| **AEAD/KMS key rotation** | DEK/KEK bảo vệ token đang lưu | BFF/AS/KMS | Decrypt record cũ, rewrap/re-encrypt, lỗi khóa |
| **Session ID rotation** | Cookie session identifier | BFF/session service | Chống fixation, không làm rò OAuth token |
| **JWT issuer signing-key rotation** | Khóa AS ký JWT access token (nếu sử dụng) | AS/JWKS + RS | JWKS cache, chữ ký cũ/mới, `kid`, retirement sau TTL |

**Đừng nhầm** refresh token rotation với client secret rotation. Refresh token được cấp trong một **authorization grant**; client secret là bằng chứng xác thực **confidential client** tại AS. Đổi client secret không mặc định làm refresh/access token cũ bị thu hồi.

## 3. Các chuẩn và phạm vi áp dụng

- **RFC 6749** mô tả refresh token grant, cấu trúc token response và giới hạn scope khi refresh. AS có thể phát refresh token mới; nếu có, client phải thay refresh token cũ bằng token mới theo quy tắc áp dụng.
- **RFC 9700 (OAuth 2.0 Security Best Current Practice)** đề cập bảo vệ refresh token chống replay, đặc biệt với **public clients**: AS phải dùng **sender-constrained refresh tokens hoặc refresh token rotation** để phát hiện việc bị lạm dụng. Hai cách không đồng nghĩa phải luôn cùng dùng.
- **RFC 7009** định nghĩa endpoint **thu hồi token**, không phải endpoint chung để đổi client secret/khóa.
- **RFC 7662** định nghĩa **introspection** để RS nhận trạng thái token từ AS. `active` là boolean bắt buộc trong response thành công; metadata khác tùy chọn.
- **RFC 6750** mô tả sử dụng Bearer access token tại RS và lỗi `invalid_token`, `insufficient_scope`.
- **RFC 7523** cung cấp profile JWT client assertion; **RFC 8705** mô tả mTLS/certificate-bound tokens; **RFC 9449** mô tả DPoP.
- **RFC 7591/7592** liên quan đăng ký và quản lý client động khi AS hỗ trợ.

**Lưu ý:** Các mô hình **token family**, `rotation_epoch`, bảng CAS, thời gian grace và event invalidation trong bài là **các lựa chọn thiết kế**, không phải tất cả đều được tiêu chuẩn buộc triển khai bằng cùng một schema.

## 4. Xác định hợp đồng rotation trước khi viết test

Một bài kiểm thử không thể chứng minh đúng/sai nếu không biết chính sách AS đã cam kết. Tối thiểu hãy điền các quyết định:

| Câu hỏi | Ví dụ hợp đồng cho hệ thống giả định |
|---|---|
| Public client bảo vệ refresh token thế nào? | Rotation nghiêm ngặt, có replay detection |
| Confidential BFF có refresh token không? | Có, lưu server-side, áp rotation |
| Mỗi refresh thành công có cấp RT mới không? | Có |
| RT cũ được chấp nhận lại không? | Không trong policy nghiêm ngặt |
| Nếu RT đã dùng bị phát lại? | Thu hồi RT đang hoạt động trong family, báo `invalid_grant` |
| Có grace window/idempotency không? | Không ở policy ví dụ; nếu có phải đặc tả riêng |
| RT expired được xử lý thế nào? | `invalid_grant`; không cấp token mới |
| Refresh có làm mất hiệu lực AT cũ không? | **Không mặc định**; AT cũ hết hạn/thu hồi riêng |
| Scope khi refresh bị bỏ qua là gì? | Giới hạn bởi scope grant gốc theo RFC 6749 `6 |
| Có cho phép thu hẹp scope khi refresh? | Có, trong grant đã được cấp |
| Audience của token mới được chọn ra sao? | Chỉ resource đã được phép, đúng grant/policy |
| Cache introspection tối đa? | Theo policy, không vượt `exp` và SLO thu hồi |
| Lỗi timeout sau commit được retry thế nào? | Không cấp token lần hai tùy tiện; xử lý reauth/single-flight/contract |

**Chính sách ở bảng này là ví dụ kiểm thử**, không phải mặc định của mọi AS. Test phải phân biệt điều kiện được tiêu chuẩn yêu cầu với những hành vi mà sản phẩm tự lựa chọn.

## 5. Định nghĩa refresh-token family

Với rotation, một grant thường tạo thành **chuỗi hậu duệ** của các refresh token:

```text
Authorization grant G
  family_id = F-123
  RT1 (đã cấp) --refresh--> RT2 (đang hoạt động)
  RT2 (đã dùng) --refresh--> RT3 (đang hoạt động)
  RT3 (bị phát lại sau khi dùng) -> replay detection -> khóa family F-123
```

Token family giúp AS liên kết refresh token cũ với thế hệ mới để **phát hiện reuse**. AS không cần lưu raw refresh token; có thể lưu fingerprint HMAC và metadata, miễn là vẫn truy được trạng thái/quan hệ cần thiết.

Một record minh họa:

```yaml
refresh_token_record:
  token_fingerprint: "HMAC-SHA256-output"
  family_id: "family-123"
  grant_id: "grant-456"
  client_id: "orders-bff"
  tenant_id: "tenant-a"
  generation: 3
  status: "ACTIVE"
  parent_generation: 2
  issued_at: 1924988400
  expires_at: 1927590400
  scopes: ["orders:read"]
  allowed_audiences: ["https://api.example.com/orders"]
  sender_binding_ref: null

family:
  family_id: "family-123"
  state: "ACTIVE"
  current_generation: 3
  current_token_fingerprint: "HMAC-of-RT3"
  revocation_epoch: 0
```

Đây là schema nội bộ minh họa. Chú ý **`family_id` không được phép do client tự chọn** để né replay detection; nó là trạng thái AS quản lý và không nên được công bố khi không cần thiết.

## 6. Máy trạng thái để kiểm thử refresh token rotation

Một mô hình thuận tiện:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> CONSUMED: Refresh thành công
    ISSUED --> REVOKED: Logout / grant revoke / compromise
    ISSUED --> EXPIRED: Đạt expiration
    CONSUMED --> REPLAY_DETECTED: RT cũ được dùng lại
    REPLAY_DETECTED --> FAMILY_REVOKED: Cascade theo policy
    CONSUMED --> [*]: Retention/cleanup về sau
    EXPIRED --> [*]: Retention/cleanup về sau
    REVOKED --> [*]: Retention/cleanup về sau
```

**Trạng thái `CONSUMED`** cần phân biệt với `REVOKED` và `EXPIRED`:

- **Consumed:** Token đã được đổi thành công; sử dụng lại là tín hiệu replay trong chính sách nghiêm ngặt.
- **Revoked:** AS chủ động vô hiệu token/grant/family, ví dụ logout hoặc sự cố.
- **Expired:** Token quá thời hạn chấp nhận theo AS.
- **Replay detected:** Bằng chứng token đã từng dùng hợp lệ đang được đưa vào lần nữa, cần áp policy chống lạm dụng.

Không phải mọi request tới token không hoạt động đều là replay. Ví dụ một **chuỗi token ngẫu nhiên chưa bao giờ được AS cấp** không có record family thì không thể suy ra family nào để thu hồi.

### Invariant nên được viết thành test

**I1 — Single current token:**

```text
For strict rotation:
  active_refresh_tokens_per_family <= 1
```

**I2 — Single successful transition:**

```text
Given current RT_n:
  at most one refresh exchange with RT_n may commit successfully
```

**I3 — No privilege escalation:**

```text
granted_scopes(new_AT) subset_of grant_allowed_scopes
new_audience must be authorized for client + grant + resource
```

**I4 — No resurrection:**

```text
Once family is revoked:
  no old/current/future RT in that family may authorize a new token
  unless a separately approved new authorization grant is created
```

**I5 — Opaque token validation remains separate:**

```text
refresh_rotation_success does not imply RS trusts a Bearer token
RS must still verify active, issuer, aud, scope, exp and resource ACL
```

**I6 — Atomicity:**

```text
Old RT must not be irrevocably consumed without
a consistent committed successor state according to the AS contract.
```

Các invariant trên mô tả **strict refresh rotation policy**. Nếu hệ thống hỗ trợ grace/idempotent retry có bảo vệ, invariant cần được mở rộng theo hợp đồng, nhưng vẫn phải ngăn **hai nhánh độc lập cùng tiếp tục sử dụng**.

## 7. Happy path: một lần refresh hợp lệ

Một confidential BFF có thể gọi:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-bff>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_generation_1
```

AS xác thực client, kiểm tra grant/refresh token, và nếu thành công có thể trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "opq_AT2",
  "token_type": "Bearer",
  "expires_in": 600,
  "refresh_token": "rft_generation_2",
  "scope": "orders:read"
}
```

**Các giá trị token chỉ là placeholder.** Trong kiểm thử production-like, dùng chuỗi khó đoán tạo bằng CSPRNG; không dùng các tên `rft_generation_1` làm credential thật.

### Assertion cần có

1. Response có access token mới và refresh token mới theo policy.
2. `RT2 != RT1` và `AT2` là một giá trị access token hợp lệ theo AS.
3. AS lưu RT1 ở trạng thái đã dùng; RT2 ở trạng thái hiện hành.
4. Không có **hai RT current** trong cùng family.
5. Refresh token cũ **không thể refresh một lần nữa** trong policy nghiêm ngặt.
6. Scope của AT2 không vượt grant ban đầu; audience tương ứng API đích.
7. Hạn dùng AT2/RT2 và policy expiry được thực thi đúng.
8. Response chứa `Cache-Control: no-store`/biện pháp không cache theo hợp đồng token endpoint.
9. Không đưa raw RT/AT vào log hoặc trace.
10. Client/BFF **thay giá trị RT đã lưu** bằng RT2 theo một commit an toàn.

### Sơ đồ trình tự

```mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client/BFF
    participant A as Authorization Server
    participant D as Grant/Token Store
    C->>A: Refresh với RT1 + client authentication nếu cần
    A->>D: Lookup RT1, family F, grant và trạng thái
    D-->>A: RT1 current, family active
    A->>D: Atomic consume RT1 + create RT2 + issue AT2
    D-->>A: Committed generation n+1
    A-->>C: AT2, RT2
    C->>C: Atomic replace RT1 bằng RT2
    Note over C,D: RT1 không còn hợp lệ cho refresh lần hai
```

**Lưu ý:** AS có thể phát token mới theo nhiều chi tiết triển khai, nhưng test phải bảo đảm **trạng thái bền vững đồng nhất với response** và không để token mất liên kết.

## 8. Reuse/replay test: kịch bản quan trọng nhất

Sau khi RT1 đã được đổi thành RT2, một bên khác cố gửi lại RT1:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-client-hop-le>
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=rft_generation_1
```

Trong chính sách strict rotation có replay detection, AS nên:

1. Nhận biết fingerprint RT1 đã thuộc family F và **đã được sử dụng**.
2. Không cấp AT/RT mới từ RT1.
3. Phân loại **reuse/replay** trong kiểm toán nội bộ.
4. Theo chính sách bảo mật, **thu hồi RT đang hoạt động của cùng family** vì không thể chắc chắn ai nắm RT1 là bên hợp pháp.
5. Trả **`invalid_grant`** hoặc lỗi phù hợp tại token endpoint mà không tiết lộ token family.
6. Chặn RT2 và các hậu duệ đã thu hồi ở những refresh request tiếp theo.

### Dòng thời gian minh họa

```text
T0:    Client nhận RT1.
T1:    Client refresh RT1 -> nhận RT2, RT1=CONSUMED.
T2:    Attacker gửi RT1 -> AS phát hiện replay.
T3:    AS đánh dấu family=REVOKED theo policy.
T4:    Client thử RT2 -> invalid_grant, phải reauthorize.
```

Đừng khẳng định refresh RT2 sẽ luôn thành công sau replay RT1. Nếu family đã bị revoke, **RT2 cũng phải bị chặn** theo strict replay policy.

### Vì sao không chỉ “từ chối RT1” là đủ?

Nếu attacker và client đều có các bản sao của một RT, AS không biết bên nào là hợp pháp khi thấy hai lần dùng khác nhau. Nếu AS chỉ chặn giá trị đã tiêu thụ mà để RT current tiếp tục chạy, attacker có thể đang sở hữu RT current trong tình huống khác. **Revoke family đang hoạt động** giúp chấm dứt chuỗi cấp token từ grant bị nghi xâm phạm.

### Điều không nên kiểm thử nhầm

- **Token không tồn tại** không được mặc nhiên gắn vào một family và thu hồi một family tùy ý.
- **Token expired nhưng chưa từng dùng** là khác **token consumed rồi replay**.
- **Lỗi HTTP client timeout** không phải bằng chứng một token đã bị AS tiêu thụ.
- **Lỗi token endpoint `invalid_grant`** có thể do nhiều nguyên nhân; không được kết luận chắc chắn replay chỉ từ client-side error body.

## 9. Concurrent refresh: hai request cùng sử dụng RT hiện hành

Một lỗi rất phổ biến trong BFF: hai request API tới đồng thời, cùng thấy access token gần hết hạn nên cùng refresh bằng RT1.

```text
Request A: đọc RT1 -> POST /token
Request B: đọc RT1 -> POST /token

AS A-worker: RT1 ACTIVE
AS B-worker: RT1 ACTIVE

Nếu cả hai tạo RT2a và RT2b -> lỗi double-issue.
```

### Kỳ vọng trong strict rotation

- **Tối đa một request** được commit chuyển `RT1 → RT2`.
- Request còn lại **không được tạo nhánh RT2b dùng được**.
- Nếu request thứ hai là reuse RT1 sau khi RT1 đã consumed, AS có thể kích hoạt **family revocation** theo policy.
- BFF nên dùng **single-flight** hoặc lock có thời hạn để giảm sự cố tự gây ra. Nhưng **server-side atomicity vẫn bắt buộc** vì client lock không phải ranh giới bảo mật.

### Cách kiểm thử

```text
1. Tạo một grant G, family F, RT1.
2. Đồng thời gửi 20 refresh requests với cùng RT1, cùng client.
3. Dùng barrier để các worker tới bước lookup gần nhau.
4. Thu toàn bộ responses và commit events.
5. Kiểm tra:
   - không hơn một atomic transition thành công;
   - không có hai refresh token sibling current;
   - không có access token được cấp từ transition không commit;
   - kết quả replay/family revoke theo chính sách;
   - không có token current sống sót trái policy.
```

**Không kiểm thử bằng cách chỉ nhìn số HTTP 200.** Một AS có thể trả lỗi network sau commit hoặc retry bị proxy nhân đôi. Cần quan sát **trạng thái có thẩm quyền và token thực sự còn dùng được**.

## 10. Atomic compare-and-swap / optimistic concurrency

Một lựa chọn triển khai là dùng **CAS** để thay đổi thế hệ refresh token dưới một điều kiện nguyên tử:

```sql
-- SQL minh họa; chi tiết transaction và dialect tùy DB.
BEGIN;

SELECT generation, state, current_token_fingerprint
FROM refresh_families
WHERE family_id = :family_id
FOR UPDATE;

-- Chỉ tiếp tục nếu family ACTIVE, generation hiện tại đúng,
-- fingerprint RT được gửi khớp token CURRENT.

UPDATE refresh_families
SET generation = generation + 1,
    current_token_fingerprint = :rt2_fingerprint
WHERE family_id = :family_id
  AND generation = :expected_generation
  AND state = 'ACTIVE'
  AND current_token_fingerprint = :rt1_fingerprint;

-- Chỉ khi affected_rows = 1:
-- đánh dấu RT1 consumed, ghi RT2 active, ghi issuance AT2,
-- cùng trong một transaction có ràng buộc cần thiết.

COMMIT;
```

Mục đích không phải dùng đúng câu SQL này mà là kiểm tra **một điểm commit nguyên tử có thể tuyến tính hóa**.

### Những assertion quan trọng

| Failure point | Kết quả cần có |
|---|---|
| CAS trả `affected_rows=0` | Không phát token kế nhiệm dùng được từ request thua |
| DB rollback trước commit | RT1 không bị consumed vĩnh viễn khi successor chưa commit |
| Mất kết nối sau commit | State rõ, retry được xử lý theo replay/idempotency contract |
| Retry commit do network library | Không tạo thêm thế hệ token |
| AS process chết giữa token generation và DB commit | Không tồn tại token dùng được không có record |
| AS process chết sau commit nhưng trước response | Có state kế nhiệm; client phải xử lý mất response an toàn |
| Two regions đồng thời ghi | Không có hai current tokens dù replication trễ |

**Cần phân biệt atomicity của một bảng với atomicity của toàn quá trình cấp token.** Nếu AS ghi family trên DB A và access token trên DB B không có transaction xuyên nguồn, phải dùng thiết kế thích hợp và kiểm thử trạng thái trung gian.

## 11. Mất response sau commit: bài test dễ làm sai nhất

Giả sử AS đã thực hiện rotation hợp lệ, nhưng response mất do mạng:

```mermaid
sequenceDiagram
    participant C as Client/BFF
    participant A as AS
    participant D as Token Store
    C->>A: Refresh RT1
    A->>D: Consume RT1; tạo RT2
    D-->>A: Commit thành công
    A--xC: Response AT2 + RT2 bị mất
    Note over C: Client chỉ còn RT1, không biết RT2
    C->>A: Retry RT1
    A->>D: RT1 đã CONSUMED
    D-->>A: Used token / replay signal
    A-->>C: invalid_grant; có thể revoke family
```

Đây là tình huống **không thể giải bằng retry vô hạn**. Nếu thiết kế strict rotation không có idempotency/grace, client có thể buộc phải **reauthorize** sau khi mất response. Điều đó làm giảm availability nhưng không cho phép một token đã tiêu thụ được dùng lại.

### Hai chính sách khác nhau cần kiểm thử riêng

**Chính sách A — Strict, không grace:**

- Retry RT1 sau commit được coi là reuse.
- AS không trả RT2 tùy tiện.
- Có thể revoke RT current trong family.
- Client nhận `invalid_grant`, ngừng retry RT1 và yêu cầu authorization mới.

**Chính sách B — Có cơ chế xử lý retry được bảo vệ:**

- Hợp đồng có thể hỗ trợ **idempotency key**, cửa sổ replay hạn chế, proof sender hoặc transaction binding đủ mạnh.
- Nếu trả lại cùng response, phải bảo đảm không cho một attacker giữ RT cũ **lấy RT kế nhiệm** chỉ nhờ biết token cũ.
- Không được biến “grace 60 giây” thành việc bất cứ ai dùng RT1 đều có thể tiếp tục refresh vô hạn.
- Test phải chứng minh **không có hai chuỗi độc lập** và replay attack vẫn bị xử lý đúng.

**Đừng mặc định có grace window trong OAuth 2.0.** Đây là đánh đổi triển khai cần threat model và đánh giá độ an toàn riêng.

## 12. Test phía BFF: single-flight và cập nhật token atomically

Nếu nhiều request cùng thấy AT gần hạn, BFF nên chỉ có **một refresh đang thực hiện cho mỗi session/grant**:

```text
get_access_token(session):
    if cached_access_token has enough remaining_time:
        return cached_access_token

    acquire_single_flight_lock(session.grant_id)

    try:
        reload latest token state from shared store

        if another request already refreshed:
            return newly stored access token

        response = call_token_endpoint_with_current_RT()

        if response contains a new refresh token:
            atomically_replace_stored_RT_with_successor(response)
        else:
            apply explicit AS contract for missing refresh_token

        store access token and expiry coherently
        return new access token
    finally:
        release_lock()
```

### Điều cần kiểm thử với nhiều instance

- Hai browser requests trên **cùng BFF instance**.
- Hai requests đi tới **hai BFF replicas khác nhau**.
- Một instance mất lock khi đang refresh; lock lease hết hạn.
- Lock bị mất do Redis failover.
- Request cũ ghi RT1 đè lên RT2 sau khi instance khác đã refresh.
- Response RT2 tới chậm sau response RT3 của một request khác.
- BFF restart ngay sau khi AS rotation commit.
- Token mới bị cache một nơi nhưng refresh token cũ vẫn nằm ở DB.

**CAS ở BFF storage** giúp chặn một writer cũ ghi đè thế hệ mới. Nhưng BFF CAS **không thay AS replay detection**, vì attacker có thể trực tiếp gửi RT tới AS nếu sở hữu credential và các điều kiện khác.

## 13. Scope khi refresh: kiểm thử không tăng quyền

Theo RFC 6749 mục 6, nếu client yêu cầu `scope` trong refresh token request, nó không được bao gồm scope chưa được cấp ban đầu; nếu bỏ qua, phạm vi được hiểu bằng phạm vi grant ban đầu.

Giả sử grant gốc có:

```text
granted scopes = {"orders:read", "orders:write"}
allowed audience = Orders API
```

Các trường hợp:

| Refresh request | Kỳ vọng |
|---|---|
| Không gửi `scope` | Không vượt grant ban đầu; theo hợp đồng refresh |
| `scope=orders:read` | Có thể cấp tập con `orders:read` |
| `scope=orders:write` | Có thể cấp tập con `orders:write` khi policy cho phép |
| `scope=orders:admin` | Không cấp scope chưa được grant |
| `scope=orders:read invoices:write` | Không cấp quyền cho Billing API trái grant |
| `scope=` rỗng | Xử lý theo parser/hợp đồng; không tự cấp mọi quyền |

**Không được lấy default scope mới của client để mở rộng grant khi refresh.** Rotation cũng không tự làm tăng quyền; nó là cơ chế thay credential bảo mật.

### Scope qua nhiều thế hệ

```text
RT1 family grant scopes: read, write
Refresh RT1 xin read -> AT2 scope read, RT2 được cấp
Refresh RT2 không có scope -> AS áp grant/RT binding theo hợp đồng
```

Có một điểm cần đặc tả: **AS liên kết scope với toàn grant hay thu hẹp ràng buộc của refresh token kế nhiệm?** Không suy đoán. Test phải xác nhận chính sách thật, đặc biệt để tránh “thu hẹp một lần rồi request sau được hồi phục quyền rộng” ngoài mong đợi.

## 14. Audience/resource và tenant qua rotation

Rotation không cho phép sử dụng token ở một API khác.

Introspection sau refresh có thể trả:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

RS cần kiểm tra:

1. AS/issuer là nguồn đã đăng ký tin cậy.
2. `active` đúng boolean `true`.
3. Audience của token phù hợp endpoint.
4. Scope đáp ứng hành động.
5. Subject/tenant có quyền trên bản ghi cụ thể.
6. Thời hạn token còn hiệu lực.
7. Ràng buộc sender, nếu token được cấp dạng đó, được kiểm tra.

### Các test âm cần có

- Token mới cho Orders API bị gửi sang Billing API.
- Token từ issuer B có trùng `client_id` với issuer A.
- Refresh token của tenant A được gửi trong ngữ cảnh tenant B.
- Token có scope `orders:read` nhưng user cố xem order của người dùng khác.
- Thay `resource` hoặc audience sau refresh để mở rộng ngoài grant.
- Phần metadata thiếu `scope`/`aud` mà RS yêu cầu: không suy mặc định.
- Token có `active:true` nhưng vượt `exp` đáng tin cậy: không cho phép.

**Refresh rotation thành công không chứng minh token hợp lệ với mọi Resource Server.** RS phải xác minh quyền độc lập.

## 15. Access token cũ sau refresh: tránh test sai chính sách

Một test thường viết:

```text
refresh RT1 -> AT2
assert AT1 inactive immediately
```

**Assertion này không đúng cho mọi OAuth AS.** Token response refresh mới **không mặc nhiên thu hồi AT1**. AT1 có thể tiếp tục dùng đến expiration hoặc bị thu hồi theo một chính sách riêng.

Phân biệt hai cấu hình:

| Cấu hình | AT1 sau refresh | Điều cần kiểm thử |
|---|---|---|
| **Independent access-token lifetime** | AT1 có thể active tới `exp` | Không tự coi AT1 invalid; RS vẫn xét scope/aud/exp |
| **Rotate-and-revoke previous AT** | AS đánh dấu AT1 inactive theo policy | Introspection mới trả inactive; đo cache RS |
| **Sender-constrained AT** | AT1 có thể active nhưng cần proof từ sender gốc | RS chặn replay thiếu proof |
| **Grant/family compromise** | AS có thể revoke các AT liên quan theo policy | Kiểm tra cascade chính xác và thời gian lan truyền |

**Access token mới** phải có giá trị không đoán được và trạng thái AS đúng. Không suy token mới là “an toàn” chỉ vì chuỗi khác token cũ.

## 16. Expiration test: không biến rotation thành kéo dài vô hạn

Một refresh token family có thể có **hạn tuyệt đối của grant/family** hoặc idle timeout theo chính sách. Rotation mỗi lần dùng **không mặc nhiên gia hạn vô hạn** refresh token.

Các deadline cần phân biệt:

| Deadline | Thuộc về | Kỳ vọng |
|---|---|---|
| `access_token.exp` | AT cụ thể | RS từ chối ở/sau `exp` |
| `refresh_token.exp` | RT cụ thể hoặc grant policy | AS từ chối RT hết hạn |
| **Absolute family expiry** | Grant/RT family | Không cấp RT kế nhiệm vượt hạn tuyệt đối theo policy |
| **Idle timeout** | Thời gian không sử dụng grant/family | Có thể dừng refresh theo chính sách |
| `client_secret.valid_until` | Credential confidential client | AS không nhận secret hết hạn |
| **KMS key retirement** | Kho khóa lưu token | Record còn sống phải được xử lý theo migration policy |
| **Introspection cache TTL** | RS cache | Không kéo dài lifetime hay trạng thái sau revoke |

### Test với fake clock

```text
Given:
  AT1 expires at time 1000
  RT family absolute expiry is time 2000

When:
  refresh succeeds at time 1900

Then:
  RT successor must not bypass family absolute-expiry policy
  AT successor must satisfy its own expiration policy

When:
  clock advances to 2000

Then:
  refresh must fail if policy uses strict family expiry at 2000
  no new valid family is created from the expired grant
```

**Không dùng `sleep(60)` để đợi token thật hết hạn trong unit test.** Dùng injected clock; integration test có thể dùng TTL ngắn ở môi trường thử nghiệm để kiểm tra hành vi thật.

## 17. Client secret rotation: kiểm thử hai phiên bản credential

Confidential client có thể phải thay `secret-A` bằng `secret-B`. Đây là rotation ở **client authentication**, khác với refresh token family.

### Kịch bản không có sự cố compromise

```text
T0: AS chấp nhận secret-A
T1: Đăng ký secret-B, có overlap khi sản phẩm hỗ trợ
T2: BFF/service instances chuyển sang secret-B
T3: Kiểm tra tất cả instances đã dùng B
T4: AS ngừng chấp nhận secret-A
T5: Theo dõi lỗi invalid_client, loại bản sao A
```

Kiểm thử:

- Trong cửa sổ overlap hợp lệ, B dùng được; A có thể còn được dùng **đúng theo hợp đồng**.
- Sau deadline, **secret-A bị từ chối** (thường `invalid_client`).
- `client_id`, grant types, allowed scopes và audiences không tự tăng.
- Các token đã cấp trước rotation không mặc nhiên inactive.
- Không instance nào giữ secret-A sau rollout; sự cố AS failover không làm A sống lại.
- Secret không bị log trong HTTP Basic, form body, config dump hoặc trace.

### Khi secret bị compromise

Không nên giữ overlap rộng chỉ để rollout dễ dàng. Test incident runbook với **cutover khẩn**, disable secret A ngay, cân nhắc thu hồi grant/access token theo mức rủi ro.

**Không dùng cả `client_secret_basic` và `client_secret_post` trong một request để “dự phòng”.** OAuth yêu cầu client không dùng nhiều hơn một phương thức xác thực trong cùng request.

## 18. `private_key_jwt` và mTLS rotation

### `private_key_jwt`

Client ký JWT assertion bằng private key; AS kiểm tra public key/JWKS **đã đăng ký**.

Một assertion minh họa:

```json
{
  "iss": "inventory-worker",
  "sub": "inventory-worker",
  "aud": "https://auth.example.com/oauth2/token",
  "iat": 1924988400,
  "exp": 1924988460,
  "jti": "assertion-unique-id"
}
```

Các test quan trọng:

- `kid=new` trỏ đúng khóa public mới đã đăng ký; chữ ký hợp lệ.
- `kid=old` chỉ được chấp nhận trong cửa sổ đã công bố.
- Sau retire, chữ ký bằng khóa cũ **không còn xác thực client**.
- `alg=none` hoặc thuật toán không thuộc allowlist bị từ chối.
- `aud` không đúng endpoint/AS theo profile bị từ chối.
- `exp` quá hạn, `iss`/`sub` sai, assertion replay theo `jti` policy bị từ chối.
- Không tin `jku`/URL do client assertion tùy ý đưa vào để lấy khóa ngoài registration.
- Khi AS JWKS cache stale, test độ trễ cập nhật khóa và fail closed thích hợp.

### mTLS

Với mTLS client authentication theo RFC 8705:

- Chứng chỉ mới thuộc client đã đăng ký được AS nhận đúng policy.
- Chứng chỉ cũ bị ngừng chấp nhận sau cutover hoặc revocation.
- TLS gateway không tin header certificate do Internet caller tự tạo.
- Xoay chứng chỉ không làm đổi `client_id`, scope hay grant vô cớ.
- Nếu access token **certificate-bound**, RS phải xác minh token binding với certificate thực tế.
- Token bound với certificate cũ có thể không dùng được cùng certificate mới; cần **một quy trình cấp token/binding mới**, không đơn giản thay cert và giả định mọi token sống sót.

**mTLS client authentication** và **mTLS certificate-bound access token** phải được test riêng. AS chấp nhận cert để cấp token mới không có nghĩa RS tự chấp nhận token cũ với cert khác.

## 19. Sender-constrained refresh token: một nhánh kiểm thử khác

RFC 9700 mô tả **sender constraint** như một cơ chế bảo vệ chống replay, có thể là lựa chọn thay cho rotation với public clients theo yêu cầu BCP.

Ví dụ với DPoP hoặc mTLS sender constraint:

- Token ràng buộc với một khóa/chứng chỉ được tin cậy.
- Bên chỉ lấy được chuỗi token nhưng **không có private key** không được phép dùng token như người sở hữu hợp lệ.
- Cần kiểm tra proof, signature, timestamp, `jti`, nonce khi áp dụng, và binding của token theo profile.
- Xoay sender key có thể đòi hỏi quy trình cấp token mới; không tùy tiện cho token cũ sử dụng một khóa khác.

### Ma trận phân biệt

| Mô hình refresh token | Trường hợp cần test |
|---|---|
| **Rotation-only** | RT cũ bị dùng lại, phát hiện replay và revoke family |
| **Sender-constrained-only** | RT bị copy nhưng không có proof → từ chối |
| **Rotation + sender constraint** | Cả one-time state transition lẫn proof binding phải đạt |
| **Không có hai cơ chế** ở public client | Không đáp ứng yêu cầu chống replay của BCP, cần đánh giá sửa thiết kế |

**Không viết test luôn yêu cầu RT mới** cho một AS dùng **sender-constrained refresh token không rotation** nếu profile/chính sách cho phép lựa chọn này. Đề bài kiểm thử phải nhận diện cơ chế đã chọn.

## 20. HMAC lookup-key rotation đối với opaque token

Opaque reference token thường là handle ngẫu nhiên. AS có thể lưu:

```text
token_fingerprint = HMAC_SHA256(lookup_key, raw_token)
```

Khi đổi `lookup_key` từ K1 sang K2, AS **không thể tính fingerprint K2 chỉ từ fingerprint K1** nếu không có raw token.

### Phương án tương thích

- Mỗi record lưu **key version** hoặc AS duy trì một số key version hợp lệ trong cửa sổ chuyển tiếp.
- Đường lookup nhận raw token do caller cung cấp và có thể thử HMAC với các key được tin cậy theo policy.
- AS biết record/issuer/tenant tương ứng và vẫn xác minh expiry, revoked, scope/aud.
- Khi mọi token dùng K1 hết hạn/bị revoke và retention cho phép, loại K1 khỏi lookup.
- Không thêm cột raw bearer token chỉ để “dễ rehash” nếu trước đó AS cố ý không lưu raw token.

### Test bắt buộc

| Trường hợp | Kỳ vọng |
|---|---|
| Token T1 cấp khi K1 đang hoạt động | Introspection tìm thấy T1 trước rotation |
| Bật K2 cho issuance mới | Token T2 được lookup bằng K2 |
| T1 chưa hết hạn trong cửa sổ chuyển tiếp | AS vẫn tra được T1 theo K1 khi policy cho phép |
| Thu hồi T1 | Dù K1 còn trong lookup, T1 trả inactive |
| Loại K1 sau khi token cũ đã hết hạn | Không còn token hợp lệ phụ thuộc K1 |
| AS region A có K2 nhưng region B chưa nhận | Test failover/replication không tạo kết luận sai |
| Khóa K1 bị compromise | Chặn/thu hồi theo incident policy, không dùng overlap dài một cách máy móc |
| Lookup bằng fingerprint từ issuer khác | Không ánh xạ sai record hoặc cấp quyền cross-issuer |

**Key rotation không tự là token rotation.** Một token T1 vẫn là cùng bearer credential trong suốt lifetime, dù AS đổi cách index bằng HMAC.

## 21. KMS/AEAD encryption-key rotation trong token store

BFF có thể lưu refresh token **đã mã hóa** (cần khôi phục giá trị gốc khi refresh). AS có thể mã hóa metadata nhạy cảm hoặc các bí mật cần lưu. Kiểm thử **envelope encryption** phải phân biệt:

- **DEK:** khóa mã hóa dữ liệu.
- **KEK:** khóa bảo vệ/wrap DEK, thường do KMS/HSM quản lý.
- **Nonce/IV:** giá trị phải tuân thủ tính duy nhất theo AEAD; đặc biệt AES-GCM không được tái sử dụng cùng key.
- **AAD:** dữ liệu ngữ cảnh được xác thực, có thể gắn tenant, record ID và purpose.
- **Key version:** giúp biết khóa nào được phép giải mã record cũ.

### Các test cần có

1. Record mã hóa bằng DEK/KEK version cũ vẫn giải mã trong cửa sổ chuyển tiếp được phê duyệt.
2. Record mới dùng version mới.
3. Rewrap KEK không làm thay đổi plaintext token.
4. Re-encrypt bằng DEK mới tạo ciphertext/nonce/tag hợp lệ theo AEAD, không tái sử dụng nonce sai.
5. Tamper ciphertext/tag/AAD/tenant gây decrypt failure, **không trả plaintext rác**.
6. Xóa key cũ quá sớm được test phát hiện trước rollout.
7. KMS timeout/403 không được biến thành “cho phép dùng token không giải mã”.
8. Khóa mã hóa metadata không bị dùng lẫn với HMAC lookup key và JWT signing key.
9. Backup/restore kiểm tra được với key versions cần thiết.
10. Không ghi raw token, DEK plaintext hoặc KMS response chứa bí mật vào logs.

**Rewrap KEK khác re-encrypt dữ liệu bằng DEK.** Test phải phản ánh key hierarchy thật, không dùng một nhãn “rotation passed” cho mọi tầng khóa.

## 22. Introspection trước, trong và sau rotation

Dù refresh token và credential được xoay đúng, **opaque access token** gửi đến RS vẫn cần được xác minh.

Request ví dụ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-cua-resource-server>
Content-Type: application/x-www-form-urlencoded

token=opq_AT2&token_type_hint=access_token
```

Response hợp lệ trong ngữ cảnh:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "orders-bff",
  "sub": "user-123",
  "scope": "orders:read",
  "aud": "https://api.example.com/orders",
  "exp": 1924992000
}
```

### Điều cần xác minh

| Điều kiện | Expected |
|---|---|
| AT2 còn hạn, chưa revoke, đúng policy | AS có thể trả `active:true` |
| AT2 bị revoke | AS trả `active:false` trong ngữ cảnh caller |
| AT1 cũ nhưng vẫn còn hạn, không có AT cascade policy | Có thể tiếp tục active |
| AT1 bị thu hồi do policy rotate-and-revoke | AS trả inactive |
| AS timeout hoặc token DB không đọc được | Không trả active giả; RS fail closed nếu thiếu cache còn hạn |
| `active` kiểu chuỗi thay boolean | RS từ chối response không hợp lệ |
| Scope/audience không được cung cấp nhưng RS cần | RS không tự cấp quyền |
| Issuer khác miền tin cậy của RS | RS từ chối |
| Caller không được phép introspect token | AS trả kết quả theo RFC 7662/policy, không tiết lộ metadata |
| Token sender-constrained nhưng proof không phù hợp | RS từ chối dù `active:true` |

**Không dùng client ID do request header tự khai để suy token thuộc client nào.** Phải dựa vào metadata đã được AS xác minh hoặc cơ chế tin cậy tương đương.

## 23. Cache introspection và thời gian lan truyền thu hồi

Một token bị AS thu hồi có thể vẫn còn **positive cache** ở RS. Đây là phép kiểm thử riêng với rotation:

```text
10:00:00  AS phát AT1, RS introspect -> active:true, cache 30s
10:00:08  AS revoke AT1 (theo policy)
10:00:15  RS còn cache AT1 -> có thể còn cho phép
10:00:30  Cache hết TTL
10:00:31  RS introspect AT1 -> active:false
```

**Không giả định mọi RS từ chối ngay chỉ vì revocation endpoint HTTP 200.** Cần SLO đo `t_rs_deny - t_revoke_commit` và cơ chế invalidation nếu nghiệp vụ yêu cầu thời gian ngắn hơn cache TTL.

### Tính TTL có `exp` đáng tin cậy

```text
remaining_seconds = token_exp - trusted_now
effective_ttl = max(0, min(policy_max_ttl,
                           remaining_seconds - safety_margin))
```

Cache dương **không được vượt `exp`**; RS vẫn phải kiểm tra deadline khi authorize, không chỉ tin Redis eviction.

### Test các trường hợp

- Token vừa revoke khi RS cache dương còn hạn.
- Invalidation event tới RS trước và sau lần introspection mới.
- Event bị gửi trùng, đến sai thứ tự hoặc thất lạc.
- Cache key thiếu issuer/tenant/RS identity.
- RS restart mất cache, load lại state.
- AS 503 khi cache miss, RS từ chối mà không làm business side effect.
- Positive cache đã hết TTL nhưng được dùng do `stale-if-error` không kiểm soát.
- Negative cache `active:false` giữ quá lâu khi mô hình có race issuance.
- Metadata cached từ RS-A bị dùng ở RS-B dù quyền introspection khác.
- Token thiếu `exp` nhưng hợp đồng cần deadline, RS không suy lifetime mặc định.

## 24. Fault injection: kiểm thử lỗi tại từng điểm rotation

Một bài kiểm thử độ tin cậy cần **chủ động làm hỏng hệ thống** ở những điểm thay đổi trạng thái quan trọng.

| Điểm phát sinh lỗi | Rủi ro | Kỳ vọng |
|---|---|---|
| Trước lookup RT | AS không có bằng chứng token | Không cấp token mới |
| Sau lookup, trước CAS | State có thể đổi bởi request khác | CAS/transaction chặn lost update |
| Trong DB transaction | Half-commit | Rollback đúng; không xuất token usable mồ côi |
| Sau commit, trước serialize response | Client không có RT mới | Hành vi retry theo contract, không tạo nhánh thứ hai |
| Token response đang truyền bị ngắt | Client nhận dữ liệu không đầy đủ | Không lưu token nửa chừng, không retry vô hạn |
| BFF ghi RT mới xuống DB thất bại | BFF chỉ giữ RT cũ | Không tiếp tục refresh tùy tiện; recovery/reauth theo policy |
| BFF process crash sau nhận response | Có thể mất RT mới | Không hồi sinh RT cũ; audit và kế hoạch phục hồi |
| AS instance restart | Cache local mất | State từ store có thẩm quyền |
| Region partition | Hai instance có thể nghĩ RT current | Không tạo hai successor theo consistency requirement |
| Event invalidation bị mất | RS tiếp tục cache active | TTL là giới hạn cuối; đo lag |
| KMS mất khả dụng | Không decrypt RT gốc | Không cấp quyền, lỗi phụ thuộc |
| Client secret rotation chưa rollout hết | Một số instance `invalid_client` | Cảnh báo, rollback đúng cửa sổ |
| Clock AS lệch/đảo | `exp`/`nbf` sai | Thời gian bảo mật được kiểm soát, fake-clock tests |
| Logging bật debug | Raw token/secret lọt trace | Redaction, không leak |

**Điểm cần kiểm:** “không bị lộ credential” và “không có quyền truy cập tài nguyên khi xác minh thất bại” quan trọng không kém HTTP response.

## 25. Kiểm thử phân tán: multi-region và split-brain

Khi AS chạy ở nhiều vùng, token rotation có thể bị phá bởi **eventual consistency** ở family record.

```mermaid
flowchart TD
    C["Client refresh RT1"] --> A["AS region A"]
    C2["Replay/concurrent refresh RT1"] --> B["AS region B"]
    A --> S1[("Replicated store A")]
    B --> S2[("Replicated store B")]
    S1 <-->|"Replication lag"| S2
    A --> X["RT2-A?"]
    B --> Y["RT2-B?"]
    X --> Z{"Có hai successor current?"}
    Y --> Z
    Z -- Có --> F["FAIL: Vi phạm invariant"]
    Z -- Không --> P["PASS nếu state và replay policy đúng"]
```

### Test kỹ thuật

1. Dựng môi trường hai AS instances với cùng client/family.
2. Cố ý tăng replication lag giữa hai vùng hoặc mô phỏng partition.
3. Gửi **cùng RT1** vào hai vùng song song.
4. Quan sát commit version/generation tại nguồn có thẩm quyền.
5. Kiểm tra không có hai successor độc lập còn dùng được.
6. Phục hồi kết nối và xác minh trạng thái hội tụ **không hồi sinh RT cũ**.
7. Thử refresh lại bằng mọi token thu được từ các response.
8. Kiểm tra kết quả introspection/access-token state sau reconciliation.

Nếu DB không hỗ trợ atomic consistency xuyên vùng, phải chọn một chiến lược: **route family về một writer**, consensus/linearizable store, fencing, hoặc giới hạn hành vi failover. **Không được chỉ dựa vào “eventual consistency rồi sẽ tự đúng”** khi nó cho phép hai refresh token cùng còn hiệu lực.

### Failover và khóa đang rotate

Cùng lúc có thể xảy ra HMAC lookup-key rotation hoặc client secret rotation. Test AS region B không biết key version mới:

- Không được cấp quyền bằng fallback vào khóa không còn được tin.
- Không được báo token không tồn tại nếu thực chất là **thiếu key material/replication state** mà chính sách cần.
- Có health/readiness gate trước khi chuyển traffic sang region mới.
- Có metric replication lag và key version skew.

## 26. Các tình huống lỗi OAuth cần phân loại đúng

| Tình huống | Nơi xảy ra | Kết quả thích hợp |
|---|---|---|
| Refresh token expired/revoked/consumed | AS token endpoint | Thường `invalid_grant` |
| Client secret/private key/cert sai | AS token endpoint | `invalid_client` |
| Client hợp lệ nhưng không được dùng grant | AS token endpoint | `unauthorized_client` |
| Refresh request xin scope vượt grant | AS token endpoint | Không cấp quyền mở rộng; `invalid_scope` hoặc lỗi phù hợp |
| AS timeout/DB lỗi trước/sau commit | Client ↔ AS | Network/5xx/unknown, **không mặc định xác định RT chưa dùng** |
| Access token đã inactive ở AS | RS | 401 `invalid_token` theo RFC 6750 |
| Access token active nhưng thiếu scope | RS | 403 `insufficient_scope` |
| Access token active nhưng khác tenant/ACL | RS | 403/404 theo policy |
| Introspection AS timeout, RS cache miss | RS | Fail closed; có thể 503 |
| Client nhận HTTP 200 nhưng lưu RT mới thất bại | Client/BFF | Lỗi lưu trạng thái nội bộ; **không khôi phục RT cũ** |
| mTLS certificate rotation và bound token thiếu proof | RS | Từ chối token theo sender-constraint profile |

### Response token endpoint minh họa

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store

{"error":"invalid_grant"}
```

**Không đưa nguyên nhân nội bộ như `family_id`, `current_generation` hoặc raw token vào lỗi trả client** khi không cần thiết. AS có thể log nội bộ lý do (đã che bí mật) để phục vụ điều tra.

### Khi client nhận `invalid_grant`

Không nên retry bằng **cùng RT** liên tục. BFF cần ngừng refresh, đánh dấu session/grant cần reauthorization theo hợp đồng, bảo vệ token còn đang lưu và tránh tạo vòng lặp đăng nhập.

## 27. Thiết kế test harness: chạy nhanh, tái lập được, không phụ thuộc thời gian thật

Một **test harness** nên cho phép:

- Dựng AS với token store giả lập hoặc cơ sở dữ liệu test độc lập.
- Tạo client/tenant/grant/RT family theo **fixture**.
- Inject **clock** vào AS và BFF để thay thời gian có kiểm soát.
- Đặt barrier cho request concurrent.
- Thay transport để gây timeout **trước commit, sau commit, trong response**.
- Quan sát state transition tại store có thẩm quyền, không chỉ HTTP.
- Mô phỏng RS introspection/cache và quyền nghiệp vụ.
- Ghi metric test **không chứa raw RT/AT/secret**.
- Xóa dữ liệu test sau run; không dùng client production.

### Cấu trúc fixture mẫu

```yaml
test_fixture:
  issuer: "https://auth.test.example"
  client:
    id: "orders-bff-test"
    type: "confidential"
    allowed_grants: ["authorization_code", "refresh_token"]
    allowed_scopes: ["orders:read", "orders:write"]
  grant:
    id: "grant-test-1"
    subject: "test-user-1"
    tenant: "tenant-a"
    scopes: ["orders:read"]
    audiences: ["https://api.test.example/orders"]
  refresh_family:
    id: "family-test-1"
    generation: 1
    state: "ACTIVE"
  fake_clock:
    now_epoch_seconds: 1924988400
  policy:
    strict_rotation: true
    replay_revokes_family: true
    grace_seconds: 0
    introspection_cache_max_seconds: 30
```

**Fixture này là cấu hình minh họa**, không phải YAML chuẩn của OAuth AS.

### Test phải xóa dữ liệu theo ownership

Mỗi test tạo issuer/client/grant/tenant riêng hoặc namespace bảo đảm cách ly. Nếu 100 tests dùng cùng family, một test replay có thể revoke family làm những test khác fail ngẫu nhiên.

## 28. Pseudocode test strict refresh rotation

Mục tiêu: chứng minh **RT cũ bị consume** và **replay khiến family theo policy không còn cấp refresh**.

```typescript
// Pseudocode TypeScript; những hàm testHarness.* là giả định.
test("rotates and detects reuse", async () => {
  const fx = await testHarness.createGrant({
    scopes: ["orders:read"],
    audience: "orders-api",
    strictRotation: true,
    replayRevokesFamily: true,
  });

  const first = await fx.client.refresh(fx.rt1);
  expect(first.status).toBe(200);
  expect(first.body.refresh_token).toBeDefined();
  expect(first.body.refresh_token).not.toBe(fx.rt1);

  const rt2 = first.body.refresh_token;
  const snapshot1 = await fx.inspectFamily();
  expect(snapshot1.currentGeneration).toBe(2);
  expect(snapshot1.activeRefreshTokenCount).toBe(1);
  expect(snapshot1.statusOfRt1).toBe("CONSUMED");

  const replay = await fx.client.refresh(fx.rt1);
  expect(replay.body.error).toBe("invalid_grant");

  const snapshot2 = await fx.inspectFamily();
  expect(snapshot2.familyStatus).toBe("REVOKED");

  const afterReplay = await fx.client.refresh(rt2);
  expect(afterReplay.body.error).toBe("invalid_grant");

  await fx.assertNoUnauthorizedTokenIssued();
  await fx.assertNoRawSecretsInLogs();
});
```

**Không log `first.body.refresh_token` hoặc `rt2` trong assertion failure output.** Test framework đôi khi in toàn bộ expected/actual khi fail; cần redaction hoặc test-only secret wrappers.

## 29. Pseudocode concurrency test với barrier

Một test đồng thời nên đảm bảo các request va nhau ở **cùng cửa sổ read/commit**:

```typescript
test("only one refresh transition commits", async () => {
  const fx = await testHarness.createStrictRotationGrant();
  const requests = 20;

  // Cản các worker ngay trước thao tác commit/CAS.
  fx.asFaultHooks.pauseAt("before_family_cas");

  const calls = Array.from({ length: requests }, () =>
    fx.client.refresh(fx.rt1)
  );

  await fx.asFaultHooks.waitUntilAtLeastTwoPaused();
  fx.asFaultHooks.releaseAll();

  const results = await Promise.allSettled(calls);
  const history = await fx.getCommittedTransitionHistory();

  expect(
    history.filter((x) => x.fromGeneration === 1).length
  ).toBe(1);

  expect(await fx.countCurrentRefreshTokens()).toBeLessThanOrEqual(1);
  expect(await fx.countIndependentSuccessorBranches()).toBe(0);
  await fx.assertNoTokenFromUncommittedTransitionIsUsable();

  // Không assert rằng family nhất thiết còn ACTIVE:
  // request thua có thể kích hoạt replay-family revocation theo policy.
});
```

**Điểm tinh tế:** Nếu 20 requests đồng thời, một request thắng và những request khác trở thành reuse. Trong policy strict, family có thể bị revoke. Vì vậy test **không nên đồng thời bắt buộc “một thành công” và “family còn active”**. Điều cốt lõi là không có nhiều lần commit và không có nhánh dùng được ngoài chính sách.

### Kiểm thử linearizability

Lưu một lịch sử sự kiện:

```text
call RT1 request A at t1
call RT1 request B at t2
commit rotate RT1 -> RT2 at t3
reject RT1 request B at t4
return RT2 to A at t5
```

Kiểm tra có thể sắp xếp các **successful committed operations** theo một thứ tự hợp lệ với hợp đồng **mỗi RT chỉ dùng một lần**. Hệ thống cần ghi rõ `commit` khác `HTTP response delivered`.

## 30. Pseudocode fake clock và test deadline

```typescript
test("rotation never bypasses absolute family expiry", async () => {
  const clock = testHarness.fakeClock(1000);
  const fx = await testHarness.createGrant({
    clock,
    familyExpiresAt: 2000,
    refreshTokenExpiresAt: 2000,
  });

  clock.set(1999);
  const beforeExpiry = await fx.client.refresh(fx.currentRefreshToken);
  expect(beforeExpiry.status).toBe(200);

  clock.set(2000);
  const afterExpiry = await fx.client.refresh(
    beforeExpiry.body.refresh_token
  );

  expect(afterExpiry.body.error).toBe("invalid_grant");
  await fx.assertNoTokenIssuedAfterFamilyExpiry();
});
```

Cần kiểm thử ranh giới `t = exp - 1`, `t = exp`, `t = exp + 1`, cả **thời điểm token được sử dụng** và **thời điểm transaction commit** theo policy.

### Đừng dùng clock fake để “sửa” sai thời gian hệ thống

Các test độc lập nên xác minh:

- AS dùng **UTC/epoch seconds** đúng.
- `expires_in` là thời lượng giây trong token response, không phải Unix timestamp.
- RS không so `Date.now()` mili-giây trực tiếp với `exp` giây.
- Clock skew giữa AS và RS có chính sách hữu hạn.
- Token cũ đã bị revoke không thể “sống lại” khi đồng hồ bị chỉnh lùi.

## 31. Kiểm thử BFF/session cookie trong lúc refresh rotation

Trong web app dùng BFF, browser thường chỉ giữ **session ID** `HttpOnly`; BFF giữ access/refresh token phía server. Điều đó tạo thêm một lớp state cần kiểm thử.

| Tình huống | Kỳ vọng |
|---|---|
| Hai tabs cùng request khi AT sắp hết hạn | BFF single-flight/lock tránh hai refresh không cần thiết |
| Session đã logout nhưng BFF có RT trong store | Không refresh từ session đã revoke |
| Cookie phiên hết hạn nhưng RT còn hạn | Không dùng RT để âm thầm hồi sinh session trái policy |
| RT mới đã lưu, response API tới browser lỗi | BFF không rollback RT vì lỗi business response |
| RT rotation thành công, session record commit thất bại | Phân loại lỗi và recovery/re-auth, không dùng RT cũ vô hạn |
| CSRF request tới endpoint BFF nhạy cảm | BFF chặn theo CSRF/Origin policy |
| Server-side session revoke song song refresh | Không cấp quyền/tiếp tục session trái quyết định revoke |
| Hai BFF replicas lưu token cùng session | Không ghi generation cũ đè lên generation mới |
| Access token mới cho sai audience | Không chuyển token tới RS sai resource |
| BFF bị lỗi KMS decrypt | Không trả raw RT/ciphertext và không gọi token endpoint bằng dữ liệu lỗi |

**Refresh token không được gửi tới RS.** Nó thuộc đường client/BFF → AS token endpoint, không thuộc đường browser → API nghiệp vụ.

## 32. Bảng test tổng hợp: correctness và bảo mật refresh rotation

Các test dưới đây áp dụng cho **strict rotation policy** đã xác định ở mục 4, trừ khi ghi rõ trường hợp policy khác.

| # | Tình huống | Kỳ vọng |
|---:|---|---|
| 1 | RT1 current, client và grant hợp lệ | AS có thể cấp AT2 + RT2 |
| 2 | RT2 bằng RT1 | Test fail; token chưa được xoay đúng policy |
| 3 | RT1 dùng lại sau khi đã consume | Không cấp token từ RT1 |
| 4 | RT1 reuse sau rotation | AS phát hiện replay/family theo policy |
| 5 | RT2 sau family bị revoke vì replay RT1 | Không thể refresh |
| 6 | RT ngẫu nhiên chưa từng phát hành | `invalid_grant`; không tùy tiện revoke family khác |
| 7 | RT hết hạn trước khi dùng | Không cấp token |
| 8 | RT revoked bằng RFC 7009 | Không refresh lại |
| 9 | Grant revoked | Mọi RT liên quan không cấp mới |
| 10 | Client registration disabled | Refresh bị chặn theo client policy |
| 11 | Confidential client secret sai | `invalid_client` |
| 12 | RT thuộc client A được client B dùng | Không cấp token; không leak metadata |
| 13 | Public client dùng rotation theo BCP | RT cũ không còn dùng lại |
| 14 | Sender-constrained RT bị dùng thiếu proof | Không cấp token theo binding |
| 15 | Refresh response không có RT mới ở mode strict | Vi phạm hợp đồng, client không mặc định giữ RT1 |
| 16 | AT2 scope vượt grant gốc | Test fail |
| 17 | AT2 audience không được grant | Test fail |
| 18 | Refresh bỏ `scope` sau khi default scope tăng | Không được tự tăng quyền |
| 19 | Refresh yêu cầu scope là tập con | Chỉ cấp trong grant/policy |
| 20 | Refresh xin scope mới ngoài grant | Không cấp thêm quyền |
| 21 | RT2 được phát hành, state chỉ chứa RT1 | Vi phạm atomicity |
| 22 | RT1 consumed nhưng không có successor committed do rollback | Vi phạm commit consistency nếu không có outcome hợp lệ khác |
| 23 | 20 concurrent refresh cùng RT1 | Không quá một commit transition |
| 24 | Requests vào hai AS regions | Không có hai successor current |
| 25 | Response AT2/RT2 bị mất sau commit | Retry theo contract, không nhân đôi token/family |
| 26 | Client retry RT1 vô hạn | Client dừng, xử lý reauth thay vì tạo bão |
| 27 | BFF có nhiều requests đồng thời | Single-flight/CAS hoạt động |
| 28 | BFF cũ ghi RT1 đè RT2 | Store chặn lost update |
| 29 | RT1 replay sau khi RT2 đã refresh thành RT3 | Không có RT current hợp lệ nếu family revoke theo policy |
| 30 | AS process crash trước commit | Không cấp token usable mồ côi |
| 31 | AS process crash sau commit | Không double-commit khi phục hồi |
| 32 | DB transaction rollback | Không để stale current state bất hợp lệ |
| 33 | AS 503/timeout | Không giả định chắc token chưa được consume |
| 34 | RT family absolute expiry đạt mốc | Không refresh ngoài thời hạn |
| 35 | Idle timeout đạt mốc | Không refresh nếu policy có idle timeout |
| 36 | Clock AS chạy lùi | Không làm RT consumed/expired sống lại |
| 37 | AS không hỗ trợ grace nhưng client kỳ vọng grace | Test phát hiện contract mismatch |
| 38 | AS hỗ trợ grace có sender binding | Không tạo hai nhánh và vẫn phát hiện abuse theo thiết kế |
| 39 | Opaque AT2 introspection active với metadata hợp lệ | RS kiểm tra aud/scope/ACL |
| 40 | AT1 còn hạn, không có access-token revoke policy | Không mặc định assert inactive |
| 41 | AT1 đã bị revoke theo policy | AS introspection inactive, RS từ chối |
| 42 | AT2 bị sử dụng ở audience sai | RS từ chối |
| 43 | AT2 đúng audience, thiếu scope | RS từ chối |
| 44 | AT2 đúng scope, khác tenant | RS từ chối ACL |
| 45 | Introspection thiếu `exp` theo hợp đồng RS bắt buộc | RS không cấp quyền |
| 46 | Introspection `active:"true"` kiểu chuỗi | RS từ chối protocol/schema |
| 47 | Introspection timeout + cache miss | RS fail closed |
| 48 | AS trả `active:false` | RS từ chối `invalid_token` |
| 49 | Cache dương vượt `exp` | Test fail |
| 50 | RS chưa thấy revocation do cache | Đo độ trễ và áp SLO |
| 51 | Invalidation event trùng/lệch thứ tự | Idempotent/version-aware |
| 52 | RS cache key thiếu issuer/tenant/caller | Không tái sử dụng metadata sai |
| 53 | Token đã bị revoke nhưng AS replica stale | Test phát hiện consistency lag |
| 54 | Raw RT/AT in vào failed-test logs | Redaction hoạt động |
| 55 | Client public nhúng `client_secret` trong JS | Không coi đó là auth bảo mật |
| 56 | BFF logout, session cookie còn lưu ở browser | Server từ chối session |
| 57 | BFF refresh token đã bị family revoke | Không cố tiếp tục refresh |
| 58 | RT được lưu plaintext trong debug snapshot | Kiểm thử security policy phát hiện |
| 59 | Token response có cache header sai | Test nhận biết nguy cơ cache token |
| 60 | AS cấp RT2 cho sai client_id | Không cấp/cross-client isolation |
| 61 | Token bị revoke và AS/KMS lỗi | Không fail-open |
| 62 | Token đã rotate và client reenable sau disable | Token revoked không tự hồi sinh |
| 63 | Token trong một tenant được refresh qua tenant khác | AS từ chối |
| 64 | Stress 1000 families song song | Không rò trạng thái/lock giữa families |
| 65 | Cùng một family bị refresh/revoke đồng thời | Kết quả serializable theo contract |

**Bảng này là danh sách kiểm thử, không phải một quy trình tấn công trực tiếp vào hệ thống thật.** Chỉ chạy trong môi trường test/staging và trên client/grant test đã được cấp quyền.

## 33. Ma trận bổ sung: credential và key rotation

| # | Loại | Tình huống | Kỳ vọng |
|---:|---|---|---|
| 66 | Client secret | Secret B mới được đăng ký | Request dùng B thành công nếu grant/policy đạt |
| 67 | Client secret | Secret A trong overlap hợp lệ | Chấp nhận đúng thời gian/phạm vi |
| 68 | Client secret | Secret A sau retirement | `invalid_client` |
| 69 | Client secret | AS region B chưa nhận retirement | Không cho A sống lại ngoài SLO |
| 70 | Client secret | Secret A bị compromise | Emergency cutover/cascade theo playbook |
| 71 | `private_key_jwt` | Assertion ký bằng key mới đúng `kid` | AS xác thực thành công |
| 72 | `private_key_jwt` | Key cũ sau retirement | AS từ chối |
| 73 | `private_key_jwt` | `aud`/`exp`/`jti` sai/replay | AS từ chối theo policy |
| 74 | `private_key_jwt` | `alg=none`/key ngoài registration | AS từ chối |
| 75 | mTLS | Cert mới khớp client registration | AS xác thực thành công |
| 76 | mTLS | Cert cũ hoặc không khớp | Từ chối theo cutover policy |
| 77 | mTLS bound AT | Token cũ + cert mới không khớp binding | RS từ chối |
| 78 | HMAC lookup | T1 được phát bằng key K1 | Tra cứu trước rotation thành công |
| 79 | HMAC lookup | Bật K2, T2 được phát | Token mới tra cứu qua K2 |
| 80 | HMAC lookup | T1 còn hạn khi K2 bật | Lookup K1 theo policy vẫn đúng |
| 81 | HMAC lookup | Retire K1 quá sớm | Test bắt lỗ hổng availability |
| 82 | HMAC lookup | K1 compromise | Emergency handling không chấp nhận overlap kéo dài |
| 83 | KMS/AEAD | Rewrap DEK với KEK mới | Plaintext token không đổi |
| 84 | KMS/AEAD | Re-encrypt DEK, nonce mới đúng | Decrypt và tag verify thành công |
| 85 | KMS/AEAD | Ciphertext/tag/AAD bị sửa | Decrypt thất bại, không cấp quyền |
| 86 | KMS/AEAD | Key cũ bị xóa trước migration | Test phát hiện decrypt outage |
| 87 | KMS/AEAD | Backup restore record cũ | Có thể decrypt bằng key version được phép |
| 88 | JWT AS signing | JWKS mới được phân phối | RS xác minh JWT mới đúng `kid` |
| 89 | JWT AS signing | Key cũ bị retire khi JWT cũ còn hạn | Chỉ làm theo policy và SLO; tránh outage trái dự kiến |
| 90 | Session ID | Rotate sau login/nâng quyền | Session cũ không dùng lại theo policy |
| 91 | All types | Raw secret/key/token trong log | Test fail, redaction bắt buộc |

### Phân nhóm mức ưu tiên

**P0 — chặn phát hành/chiếm quyền:** reuse RT, concurrent RT, client/grant binding, scope escalation, family revocation, fail-open, token từ region khác.

**P1 — an toàn khi vận hành:** retry sau commit, BFF single-flight, key retirement, JWKS/cache propagation, KMS outage, logout/revoke SLO.

**P2 — chất lượng tích hợp:** header, metrics, backup restore, kiểm thử thời hạn/rollout ở nhiều browser/instance.

Trong CI, có thể chạy **unit + state-machine + concurrency deterministic** thường xuyên, còn chaos/multi-region/load tests theo pipeline có kiểm soát. Không loại P0 khỏi release chỉ vì test đa vùng tốn tài nguyên.

## 34. Property-based và state-machine testing

Một bài test viết từng trường hợp rất hữu ích nhưng có thể bỏ lỡ chuỗi thao tác bất ngờ. **Property-based testing** sinh nhiều chuỗi hợp lệ của các hành động:

```text
Actions:
  ISSUE_GRANT
  REFRESH(current_RT)
  REFRESH(old_RT)
  REVOKE_ONE_RT
  REVOKE_FAMILY
  DISABLE_CLIENT
  ENABLE_CLIENT
  ADVANCE_CLOCK
  PARTITION_REGION
  RESTORE_REGION
  ROTATE_LOOKUP_KEY
  INTROSPECT_AT
```

### Các thuộc tính cần giữ ở mọi bước

```text
P1: active_RT_count_per_family <= 1 (strict policy)
P2: used_RT cannot independently produce another active successor
P3: revoked_family cannot issue another token through its old grant
P4: client_disabled cannot issue tokens according to disable contract
P5: access_token authorized at RS implies trusted active, aud, scope and ACL
P6: token exp reached => no new RS authorization
P7: metadata from issuer/tenant X cannot authorize issuer/tenant Y
P8: no plaintext credential appears in logs/errors/test fixtures output
```

Test runner nên lưu **seed** và một trace đã che token để tái hiện lỗi; khi property fail thì **shrink** chuỗi hành động về ca tối thiểu.

### Cẩn trọng với mô hình tham chiếu

Mô hình test phải biết policy: strict rotation hay sender-constrained, RT family có grace không, access token cũ có bị revoke không. Nếu mô hình giả định sai, property-based test có thể “phát hiện lỗi” trong một hành vi hợp lệ của sản phẩm hoặc bỏ sót lỗi thật.

## 35. Load và performance test có quan sát trạng thái bảo mật

Chạy throughput cao có thể phát hiện race hiếm nhưng cũng dễ tạo sai số liệu nếu chỉ đo số request thành công.

### Chỉ số nên thu thập

| Chỉ số | Ý nghĩa |
|---|---|
| `refresh_rotation_success_total` | Số rotation transition thành công |
| `refresh_reuse_detected_total` | Số lần phát hiện RT consumed bị gửi lại |
| `refresh_family_revoked_total` | Số family bị revoke, theo reason nội bộ |
| `refresh_cas_conflict_total` | Số transition thua CAS, cần phân loại concurrency |
| `refresh_latency_p95/p99` | Độ trễ token endpoint |
| `refresh_state_commit_latency` | Độ trễ state transition |
| `bff_single_flight_contention_total` | Số lần refresh được chặn duplicate tại BFF |
| `introspection_cache_hit_ratio` | Mức cache tích cực ở RS |
| `revocation_detection_delay` | Độ trễ RS từ chối token đã bị AS thu hồi |
| `jwks_or_key_version_skew` | Chênh lệch khóa giữa các vùng/service |
| `token_post_exp_acceptance_total` | Request được phép sau token deadline đáng tin cậy |
| `rotation_unauthorized_issuance_total` | Số token bị cấp trái invariant; **phải bằng 0** |
| `replayed_RT_accepted_total` | Số lần RT cũ được chấp nhận ngoài contract; **phải bằng 0** |

Không dùng `refresh_token` hoặc `access_token` làm label ở Prometheus/metrics. Dùng test operation ID/issuer/client ID đã kiểm soát và **token fingerprint HMAC** nếu cần tương quan có giới hạn.

### SLO gợi ý cần được lượng hóa bởi hệ thống

Ví dụ một tổ chức có thể đặt:

```text
No unauthorized successor branch:             100%
No privilege escalation during refresh:        100%
No token accepted after verified expiration:   100%
Client credential old-version rejection:       within approved cutover SLO
RS revocation enforcement:                     within documented SLO
Refresh error classification quality:          measured in staging
```

Không invent một con số như “mọi revoke phải tới mọi RS trong 1 giây” nếu kiến trúc còn cache 30 giây và AS replication delay. **Đặt SLO dựa trên threat model và đo thực tế.**

## 36. Security logging và forensic assertions

Rotation liên quan các credential nhạy cảm; test có thể vô tình làm lộ token qua failure output.

### Những trường không được log nguyên văn

- Raw `access_token`, `refresh_token` và `client_secret`.
- Header `Authorization` chứa Bearer/Basic.
- `client_assertion` và private key dùng `private_key_jwt`.
- Cookie session, KMS plaintext DEK, mTLS private key.
- Introspection request body chứa token và response metadata có PII không cần thiết.
- Raw token trong URL, test snapshot, exception trace, CI artifact.

### Audit event minh họa

```json
{
  "event": "oauth.refresh_rotation",
  "issuer": "https://auth.example.com",
  "client_id": "orders-bff",
  "family_ref": "non_secret_family_reference",
  "old_generation": 2,
  "new_generation": 3,
  "result": "committed",
  "request_id": "req-8a1"
}
```

**Không cần ghi token gốc** để audit state transition. Trong production, một token family ID có thể vẫn là metadata nhạy cảm; phải hạn chế quyền truy cập và retention.

### Các assertion audit

- Mỗi commit thành công có đúng một event correlation.
- Replay được ghi nhận như một event an ninh, không làm lộ token.
- Timeout AS không bị ghi nhầm “refresh token expired”.
- Credential cũ hết hạn ở AS có metric riêng.
- RS từ chối do `active:false` không tự suy lý do chính xác nếu AS không công bố.
- Những event nhạy cảm có `request_id` và issuer/client/tenant đã xác thực.

## 37. Ví dụ kiểm thử tích hợp BFF → AS → RS

Giả định:

- BFF `orders-web` là confidential client.
- Browser chỉ giữ `__Host-session`, BFF giữ refresh token an toàn phía server.
- AS cấp opaque access token cho Orders API.
- RS introspect qua RFC 7662 và kiểm tra `orders:read`.
- RT rotation strict, replay revokes family.
- RS dùng positive cache tối đa 20 giây, cắt theo `exp`.

### Tình huống kiểm thử

```text
Given:
  Session S is valid.
  RT1 is current for family F.
  AT1 is near expiry.
  User U can read Order 42.

When:
  Two browser requests arrive simultaneously.
  BFF single-flight executes one refresh RT1.
  AS atomically consumes RT1 and commits RT2 + AT2.
  BFF atomically stores RT2.
  BFF sends AT2 to Orders API.

Then:
  At most one AS refresh transition commits.
  No sibling refresh token is active.
  RS introspection validates AT2 active + correct issuer/aud/scope.
  RS checks U's access to Order 42.
  Both browser requests receive results according to BFF policy.
  No RT1 or RT2 is exposed to browser or logs.
```

### Thử lại với replay thật

```text
When:
  A separate authorized test actor replays RT1.

Then:
  AS returns invalid_grant.
  AS triggers family revocation according to strict policy.
  Subsequent RT2 refresh fails.
  The client is driven to a safe reauthorization path.
  Existing AT behavior is verified separately according to cascade policy.
  RS does not accept revoked AT once invalidation/TTL policy takes effect.
```

**Đừng gộp hai test này vào cùng một assertion “mọi browser request đều thành công” sau replay**: nếu replay khiến family bị revoke, client cần kết thúc/reauthorize thay vì tiếp tục như bình thường.

## 38. Checklist trước khi phát hành rotation feature

### Chính sách và mô hình

- [ ] Đã phân biệt RT rotation, AT renewal, client secret/key/cert rotation và AS lookup/KMS key rotation.
- [ ] Có tài liệu strict rotation/sender constraint/grace policy và lý do lựa chọn.
- [ ] Có token family/grant model đủ để phát hiện RT đã dùng.
- [ ] Có invariant số current RT và một transition/RT.
- [ ] Xác định access token cũ có bị revoke khi refresh hay không.
- [ ] Xác định grant scopes, audiences, tenant và lifetime giới hạn khi refresh.
- [ ] Không dùng default scope mới để tự mở rộng grant.

### Đường refresh

- [ ] AS dùng atomic transition hoặc cơ chế có tính chất tương đương.
- [ ] Concurrent requests không tạo hai successor usable.
- [ ] RT reuse bị chặn; family revocation theo chính sách đã được thử.
- [ ] Unknown token không làm revoke nhầm family.
- [ ] Retry sau commit/mất response có hành vi được mô tả và thử nghiệm.
- [ ] BFF dùng single-flight, CAS storage và không overwrite RT mới bằng cũ.
- [ ] RT hết hạn/bị revoke không được cấp token mới.
- [ ] Client không gửi refresh token tới RS hoặc browser khi dùng BFF.

### Client credential và key rotation

- [ ] Secret/key/cert mới được chấp nhận sau đăng ký và kiểm tra identity.
- [ ] Credential cũ bị từ chối sau cutover, kể cả failover/multi-region.
- [ ] Hỗ trợ incident-response cutover nhanh khi credential bị lộ.
- [ ] `private_key_jwt` kiểm tra signature, alg, `kid`, `aud`, `exp`, `iss`/`sub` và replay policy.
- [ ] mTLS client authentication và certificate-bound access token được test riêng.
- [ ] HMAC lookup key rotation giữ được token cũ chưa hết hạn theo policy.
- [ ] KMS DEK/KEK rotation có rewrap/re-encrypt/restore tests.

### RS, cache và bảo mật

- [ ] Opaque token được introspect qua AS tin cậy.
- [ ] RS kiểm tra `active`, issuer, audience, scope, `exp` và ACL.
- [ ] Cache dương không vượt token lifetime và có SLO revocation.
- [ ] 5xx/timeout AS không bị nhầm `active:false` hay biến thành `active:true`.
- [ ] RS fail closed khi không có kết quả còn hạn.
- [ ] Sender-constrained token nếu có được kiểm tra proof tại RS.
- [ ] Không có side effect ở endpoint nghiệp vụ khi token bị từ chối.
- [ ] CI/test logs, APM, metrics không lộ raw credential.
- [ ] Test concurrency, crash, retry, partial commit, multi-region và clock boundary đã chạy.
- [ ] Có rollback/recovery plan **không làm hồi sinh** RT/credential đã thu hồi.
- [ ] Có audit, test evidence, owner và tiêu chí release/SLO cụ thể.

## 39. Câu hỏi tự kiểm tra

**1. Vì sao kiểm tra `RT2 != RT1` chưa đủ chứng minh refresh token rotation an toàn?**

Vì RT1 có thể vẫn còn dùng được, hai request concurrent có thể tạo hai RT2 khác nhau, hoặc AS không lưu đúng token family. Cần kiểm tra **single current, atomicity, replay detection, revocation policy và granted scope/audience**.

**2. Nếu RT1 đã được dùng để nhận RT2, attacker dùng lại RT1 thì AS nên làm gì trong strict replay policy?**

Từ chối phát hành từ RT1 và đánh dấu reuse. Theo chính sách nghiêm ngặt, AS thu hồi refresh token đang hoạt động trong family vì không thể phân biệt bên nào nắm RT là hợp pháp.

**3. Hai refresh requests đồng thời có bắt buộc cả hai đều trả HTTP 200 không?**

Không. Hệ thống phải tránh double-commit và hai successor usable. Request thua có thể bị từ chối/replay detection theo policy. Client nên dùng single-flight để tránh tự gây ra race.

**4. AS đã commit RT2 nhưng client không nhận được response. Client có thể retry RT1 vô hạn không?**

Không. RT1 đã consumed. Trong strict rotation, retry có thể bị coi là replay và revoke family. Một cơ chế idempotent retry/grace chỉ an toàn nếu được thiết kế và chứng minh không tạo điều kiện cho attacker dùng token cũ lấy RT mới.

**5. Refresh thành công có tự làm AT1 inactive không?**

Không phải lúc nào. Access token cũ có thể tiếp tục active đến `exp` trừ khi AS có rotate-and-revoke policy hoặc revoke grant/token riêng. Kiểm thử phải dựa vào hợp đồng.

**6. Public client có luôn bắt buộc rotation nếu dùng refresh token không?**

Không nếu AS dùng **sender-constrained refresh token** theo cơ chế chống replay đáp ứng BCP. Với public client, cần một cơ chế bảo vệ replay được yêu cầu, nhưng có lựa chọn theo profile và chính sách.

**7. Xoay HMAC lookup key từ K1 sang K2, có thể tính fingerprint K2 từ fingerprint K1 không?**

Không. HMAC fingerprint là một chiều. Cần giải pháp tra cứu theo key version hoặc migration phù hợp cho các token chưa hết hạn.

**8. Xoay client secret có làm mọi access token đã cấp bị thu hồi không?**

Không tự động. Client secret xác thực client tại AS; access token có lifecycle độc lập tại RS. Nếu incident policy yêu cầu chặn token cũ, phải thực hiện và kiểm thử cascade.

**9. Vì sao một kết quả introspection `active:true` trong cache vẫn nguy hiểm sau revoke?**

Vì cache có thể chưa nhìn thấy trạng thái mới. RS chỉ có thể dùng cache trong TTL/hợp đồng; cần cắt theo `exp` và dùng invalidation hoặc TTL ngắn để đạt SLO thu hồi.

**10. Vì sao khi AS timeout không nên tự trả `invalid_grant` ở client hoặc `invalid_token` ở RS?**

Timeout là kết quả **unknown**, không chứng minh token không hợp lệ. Phải fail closed, phân biệt lỗi phụ thuộc, không cấp quyền, và xử lý retry/reauth đúng thay vì kết luận sai.

**11. Nếu family đã bị revoke vì replay RT1, bật lại client registration có làm RT2 sống lại không?**

Không theo chính sách thu hồi vĩnh viễn. Cần grant mới hoặc reauthorization hợp lệ; không khôi phục family revoked chỉ bằng enable client.

**12. Token RT2 được cấp cho Orders API nhưng một request sau đó sử dụng Bearer AT2 tại Billing API. Rotation có làm hợp lệ không?**

Không. RS kiểm tra **audience**; rotation không chuyển quyền giữa các API. Cần AS cấp token với resource/audience đúng grant và chính sách.

## Ghi nhớ

**Kiểm thử rotation phải chứng minh tính chất bảo mật theo thời gian, không chỉ kiểm tra token hoặc khóa đã đổi giá trị.** Với **refresh token rotation**, cần kiểm tra state machine, one-time use, replay detection, family revocation, concurrency, atomicity, retry khi response bị mất, token/grant binding, scope/audience và expiration. Nếu public client dùng **sender-constrained refresh token** thay rotation theo RFC 9700, test phải kiểm chứng **proof-of-possession và replay protection** theo cơ chế đó.

**Đừng đánh đồng rotation của refresh token với thu hồi access token.** Opaque access token vẫn phải được Resource Server xác minh qua introspection/cơ chế tin cậy, kiểm tra `active`, issuer, audience, scope, thời hạn và quyền nghiệp vụ. Cache có thể làm chậm phát hiện thu hồi. **Client secret/private key/mTLS certificate rotation** và **HMAC lookup/KMS key rotation** có rủi ro, deadline và test riêng; rollback không được hồi sinh credential đã revoke. Khi AS/DB/KMS lỗi, cần **fail closed**, bảo vệ secret trong logs và đo rõ SLO thực thi.

**Tài liệu tham khảo:** [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749); [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700); [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009); [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662); [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750); [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication](https://www.rfc-editor.org/rfc/rfc7523); [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705); [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449); [RFC 7591 — OAuth 2.0 Dynamic Client Registration](https://www.rfc-editor.org/rfc/rfc7591); [RFC 7592 — Dynamic Client Registration Management](https://www.rfc-editor.org/rfc/rfc7592).
