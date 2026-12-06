# Dùng access token sau khi đã bị thu hồi (revocation)

## 1. Tình huống: người dùng đã revoke nhưng request vẫn thành công

Một người dùng đăng nhập trên hai thiết bị. Thiết bị A bị thất lạc; người dùng chọn logout thiết bị đó hoặc thu hồi grant. Authorization Server (AS) xử lý yêu cầu revoke thành công. Tuy nhiên, một Resource Server (RS) vẫn có cache `active=true` cho access token cũ. Kẻ đang giữ token tiếp tục gửi Bearer request và API vẫn trả dữ liệu.

Ví dụ:

```text
12:00:00  AS commits revocation of opaque token T1
12:00:00  Revocation endpoint returns HTTP 200
12:00:01  RS cache still contains T1 -> active=true
12:00:02  Attacker replays Bearer T1 to GET /api/orders
12:00:02  RS accepts cached principal -> HTTP 200
12:00:30  Positive cache entry finally expires
12:00:31  RS introspects T1 -> active=false -> HTTP 401
```

Lỗi nằm ở khoảng cách giữa **trạng thái authoritative tại AS** và **quyết định xác thực mới tại RS**. Một request revoke thành công không tự xóa cache trên mọi pod, gateway và region. Nếu RS dùng JWT offline, chữ ký hợp lệ cũng không tự thay đổi khi AS revoke token.

Bài **“Dùng token sau revocation”** thuộc chương **“Anti-pattern token”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Module tập trung vào opaque access token trong OAuth 2.0, phân biệt với JWT, introspection, scope, audience, expiration, revocation, caching và khả năng chịu lỗi.

**Mục tiêu:** nhận diện vì sao một token đã revoke vẫn được sử dụng, xác định các điểm giữ trạng thái cũ, đặt giới hạn thời gian chấp nhận token sau revoke và thiết kế cơ chế kiểm tra/thu hồi có thể kiểm chứng.

> **Nguyên tắc:** Revocation chỉ có ý nghĩa khi mọi điểm enforcement liên quan ngừng chấp nhận token theo thời hạn đã cam kết. Không suy ra “đã revoke toàn hệ thống” chỉ từ HTTP 200 của endpoint revoke hoặc từ một cache entry đã bị xóa trên một pod.

## 2. Anti-pattern là gì?

**Dùng token sau revocation** là hành vi một Client, gateway hoặc Resource Server tiếp tục dùng/chấp nhận access token sau khi AS đã đánh dấu token hoặc grant không còn active, vượt quá cửa sổ propagation/cache được hệ thống cho phép.

Có thể xuất hiện dưới nhiều dạng:

- Client tiếp tục gửi Bearer token cũ sau logout/revoke.
- RS trả về cached principal `active=true` mà không kiểm hard expiry hoặc invalidation.
- Một pod đã nhận revoke event nhưng pod khác chưa nhận.
- Replica introspection trả state cũ sau khi primary đã commit revoke.
- In-flight introspection response `active=true` đến muộn và ghi lại cache sau khi revoke.
- API gateway hoặc sidecar tiếp tục tin token dù backend RS đã cập nhật policy.
- JWT offline được chấp nhận đến `exp` dù user/grant đã bị revoke.
- Refresh token cũ tiếp tục cấp access token mới vì refresh-token family không bị revoke.

**Không phải mọi request tới một token cũ đều là lỗi.** Trong một hệ thống có propagation window được công bố, token có thể còn được chấp nhận trong một khoảng ngắn đã phê duyệt. Anti-pattern là **không có giới hạn, không đo được, hoặc vượt quá giới hạn đã cam kết**.

## 3. Phân biệt revoke request, revoke state và enforcement

| Khái niệm | Ý nghĩa | Bằng chứng |
| --- | --- | --- |
| Revoke request | Client yêu cầu AS thu hồi token/grant | Request tới revocation endpoint |
| Revoke accepted | AS xử lý request theo RFC/policy | Response của AS, thường HTTP 200 |
| Authoritative revoked state | Token/grant không còn active tại nguồn trạng thái có thẩm quyền | AS token/grant state |
| Propagation | State revoke đến replica, event consumer, cache và RS | Version/lag/invalidation telemetry |
| Enforcement | RS/gateway từ chối xác thực mới bằng token đó | Protected request bị reject |

Các mốc này không đồng nghĩa. Một endpoint có thể đã nhận request nhưng state chưa commit; state có thể đã commit nhưng replica chưa cập nhật; replica đã cập nhật nhưng RS cache chưa invalidate; RS đã reject request mới nhưng transaction đã được xác thực trước đó vẫn đang chạy.

**Đừng báo “revoke complete” khi chỉ có revoke request thành công.** Định nghĩa rõ trạng thái nào là completion cho từng API/risk tier.

## 4. Vì sao Bearer token sau revoke vẫn nguy hiểm?

Bearer token là credential theo nguyên tắc **ai sở hữu token đều có thể sử dụng token** (trừ khi có sender-constraining như DPoP hoặc mTLS được kiểm tra đúng).

Nếu token bị lộ qua log, browser storage, crash dump, proxy, thiết bị thất lạc hoặc malware, người khác có thể replay token trong thời gian nó còn được chấp nhận.

Hậu quả có thể gồm:

- Đọc dữ liệu cá nhân hoặc dữ liệu tenant.
- Thay đổi resource, thực hiện giao dịch hoặc thao tác admin.
- Tiếp tục gọi API sau khi user logout/disable account.
- Duy trì truy cập dù Client đã xóa token local.
- Dùng refresh token để phát access token mới sau khi access token cũ bị revoke.
- Vượt ranh giới service nếu audience validation sai.

**Xóa token khỏi Client không thu hồi bản sao của attacker.** Client-side logout và server-side revocation là hai hành động khác nhau.

## 5. Vòng đời trạng thái access token

Một mô hình đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Issued
    Issued --> Active: AS makes token usable
    Active --> Revoked: revoke token or grant
    Active --> Expired: exp reached
    Active --> Inactive: AS policy invalidates token
    Revoked --> Inactive
    Expired --> Inactive
    Inactive --> [*]
```

Đây là **mô hình khái niệm**, không phải state machine bắt buộc của mọi AS. `active` là kết quả introspection theo trạng thái và policy của AS. Một token có thể inactive vì revoked, expired, unknown, invalid, grant disabled hoặc lý do khác; RS thường không nhận được chi tiết nhạy cảm.

**Revoked và expired khác nhau:**

- **Expired:** thời điểm hết hạn đã tới theo `exp`/AS policy.
- **Revoked:** AS chủ động làm token hoặc grant mất hiệu lực trước hạn.
- **Inactive:** kết quả tổng quát cho biết token hiện không được coi là active.

Một token có thể vừa revoked vừa tới thời điểm exp sau đó. RS không cần phân biệt lý do nội bộ nếu policy yêu cầu reject tất cả trạng thái inactive.

## 6. RFC 7009: revocation endpoint làm gì?

**RFC 7009 — OAuth 2.0 Token Revocation** định nghĩa endpoint để Client yêu cầu AS thu hồi token. Request thường gửi token và có thể chỉ rõ `token_type_hint`.

Ví dụ minh họa:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=<url-encoded-token>&token_type_hint=access_token
```

Đây là ví dụ minh họa; cơ chế Client authentication phụ thuộc loại Client và AS configuration. Không đưa token thật vào logs, shell history hoặc ticket.

Các điểm cần nhớ:

- Client phải gọi revocation endpoint của đúng AS.
- AS xác thực Client theo policy áp dụng.
- AS thu hồi token được chỉ định nếu token hợp lệ và thuộc phạm vi có thể revoke.
- Nếu token đã invalid/không tồn tại, AS thường vẫn trả thành công để tránh tiết lộ trạng thái token cho bên gọi.
- Nếu `token_type_hint` không đúng, AS có thể thử các loại token khác; hint không phải bằng chứng token type.
- Thu hồi refresh token có thể ảnh hưởng access tokens liên quan cùng grant theo behavior của AS.

**HTTP 200 không có nghĩa mọi RS cache đã được invalidate.** Nó phản ánh response của revocation endpoint theo protocol, không tự chứng minh propagation end-to-end.

## 7. RFC 7662: introspection xác nhận token còn active hay không

RS có thể gọi **RFC 7662 Token Introspection** để hỏi AS về token:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-client-credentials>

token=<url-encoded-token>
```

Response minh họa khi token active:

```json
{
  "active": true,
  "scope": "orders.read",
  "client_id": "web-orders",
  "sub": "user-17",
  "aud": ["https://orders.example.test"],
  "iss": "https://auth.example.test",
  "exp": 1893456000
}
```

Sau khi revoke:

```json
{
  "active": false
}
```

Theo RFC 7662, `active` là boolean cần thiết để biểu diễn trạng thái token; các metadata khác phụ thuộc AS và token. RS cần xác minh response đến từ AS đáng tin cậy, và áp dụng audience/scope/time policy của chính resource.

**`active=true` không tự cấp quyền truy cập mọi API.** RS vẫn cần kiểm tra resource/audience, scope, expiry nếu contract cung cấp, tenant/object authorization và sender-binding nếu áp dụng.

**`active=false` phải dẫn đến reject token**, không được giữ principal cũ như thể AS vừa trả `active=true`.

## 8. Timeline: nơi nào có thể làm revoke bị trễ?

Một request revoke đi qua nhiều thành phần:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client/Admin
    participant A as Authorization Server
    participant D as Authoritative token store
    participant R as Read replica
    participant K as RS cache
    participant S as Resource Server
    C->>A: POST /revoke(T1)
    A->>D: Commit revoked state
    D-->>A: Commit acknowledged
    A-->>C: HTTP 200
    D->>R: Replicate revocation
    Note over R: Replication may lag
    S->>K: Lookup T1
    K-->>S: Cached active=true
    S-->>C: Protected request may still succeed
    R-->>S: Future introspection returns active=false
    S->>K: Invalidate/update entry
```

Các điểm gây stale acceptance:

1. AS trả response trước khi commit state (implementation bug).
2. Read replica hoặc regional replica chưa nhận revoke.
3. Positive cache TTL dài.
4. Cache invalidation event bị mất hoặc chậm.
5. In-flight introspection response cũ đến sau invalidation.
6. Một gateway/sidecar có cache độc lập.
7. Pod cũ chưa nhận config/policy mới.
8. Client retry hoặc job queue tiếp tục gửi token cũ.

**Không có một TTL đơn lẻ nào tự bảo đảm revoke SLO** nếu replication lag, event delivery hoặc late-loader race không có bound.

## 9. Revocation staleness: đo thời gian token vẫn được chấp nhận

Định nghĩa hai mốc:

```text
t_commit      = authoritative AS commit time for revocation
t_last_accept = last NEW authentication accepted by any in-scope RS

revocation_staleness = max(0, t_last_accept - t_commit)
```

Ví dụ một API đọc thông thường có SLO nội bộ 5 giây:

```text
AS commit revoke:                12:00:00.000
Last RS pod accepts new request: 12:00:03.200
Observed staleness:              3.2 seconds
SLO:                             <= 5 seconds
Result:                          PASS
```

Đây là **ví dụ SLO do hệ thống lựa chọn**, không phải thời hạn bắt buộc trong RFC 7009 hoặc RFC 7662. Một API chuyển tiền/admin có thể cần kiểm tra online mạnh hơn; một API đọc ít rủi ro có thể chấp nhận cửa sổ khác sau khi threat model được duyệt.

**Đo trên mọi pod/region có thể nhận traffic**, không chỉ một request qua load balancer. Cần đồng bộ clock hoặc dùng timestamp/sequence từ nguồn có thẩm quyền để tránh sai lệch do đồng hồ.

## 10. Cache positive quá lâu là nguyên nhân phổ biến

Giả sử RS cache kết quả introspection `active=true` trong 60 giây:

```text
12:00:00  Cache stores active=true, TTL=60s
12:00:05  AS commits revoke
12:00:06  RS serves cached active=true
12:00:59  RS may still serve cached active=true
12:01:00  Cache expires; next introspection sees inactive
```

Nếu revocation SLO là 5 giây, TTL 60 giây không đáp ứng ngay cả khi AS replication tức thời.

Một giới hạn thiết kế đơn giản:

```text
positive_cache_ttl <= approved_revocation_staleness_budget
```

Nhưng điều kiện này chỉ có ích nếu AS state/read path cập nhật trong thời hạn có bound, cache không bị late loader ghi lại, và mọi RS/gateway áp cùng budget.

**Không dùng expire-after-access cho positive revocation cache nếu mỗi hit có thể kéo dài tuổi entry.** Một token bị replay liên tục có thể giữ snapshot stale lâu hơn policy dự định. Ưu tiên hard maximum age tính từ lần xác minh authoritative, đồng thời kiểm expiration của token trên từng request.

Nếu AS trả exp, positive cache TTL không được vượt thời gian còn lại của token:

\[
TTL_{positive} \leq \min(TTL_{configured}, \max(0, exp-now))
\]

RFC 7662 không bắt buộc mọi introspection response phải có exp; nếu RS yêu cầu claim này, đó phải là một phần **AS–RS contract**. Thiếu claim bắt buộc thì reject theo policy, không tự tạo expiration dài tùy ý.

## 11. Cache invalidation phải bao phủ mọi nơi giữ principal

Một hệ thống có thể có nhiều cache độc lập:

| Nơi cache | Rủi ro khi revoke |
| --- | --- |
| RS local Caffeine | Mỗi pod giữ trạng thái riêng |
| Shared Redis/L2 | Replica/region hoặc key namespace stale |
| API gateway | Gateway cho qua trước khi request tới RS |
| Sidecar/auth proxy | Principal cache tồn tại ngoài application |
| Browser/BFF session | Client tiếp tục gửi access token cũ |
| Service-to-service token cache | Worker giữ token cũ trong memory |
| Authorization decision cache | Quyết định cũ được reuse sau revoke |

**Xóa một cache không đồng nghĩa xóa tất cả cache.** Inventory cần xác định owner, TTL, key namespace, invalidation path và behavior khi event bus lỗi cho từng lớp.

Cache token introspection và cache business authorization là hai loại khác nhau. Ví dụ token vẫn active nhưng user đã mất quyền sở hữu order; cache quyết định “user-17 owns order-42” có thể sai dù token introspection hoàn toàn mới.

## 12. Cache key phải định danh đúng token và trust context

Không dùng sub, client_id hoặc username làm cache key cho kết quả introspection. Cùng subject có thể có nhiều tokens với scope, audience, expiry và trạng thái revoke khác nhau.

Ví dụ:

```text
T1: sub=user-17, aud=orders, scope=orders.read
T2: sub=user-17, aud=billing, scope=billing.read
T3: sub=user-17, aud=orders, scope=orders.write, revoked
```

Nếu cache key chỉ là user-17, request T3 có thể lấy nhầm principal T1 hoặc T2.

Một thiết kế có thể dùng HMAC trên token và namespace tin cậy:

```text
cache_key = HMAC-SHA-256(
  secret,
  trusted_issuer_alias || trusted_resource_alias || raw_token
)
```

HMAC giúp tránh đưa raw Bearer token vào key/log/metrics; **nó không xác minh token active**. Secret phải được quản lý/rotate, namespace phải lấy từ deployment trust config, không lấy từ header/query do Client tự đặt.

Không dùng token raw làm metric label, trace attribute hoặc log field. Hash/HMAC digest vẫn có thể là dữ liệu liên kết; chỉ lưu khi có mục đích và retention được duyệt.

## 13. In-flight introspection response có thể làm token sống lại trong cache

Một race nguy hiểm:

```mermaid
sequenceDiagram
    autonumber
    participant R as RS cache loader
    participant A as AS
    participant E as Revoke event consumer
    R->>A: Introspect T1
    Note over A: Reads active=true before revoke
    A-->>R: Delayed active=true response
    E->>R: Revoke T1; invalidate cache
    R->>R: Cache entry removed
    R->>R: Delayed response completes
    R->>R: Loader inserts active=true again
    Note over R: Stale principal resurrected
```

Chỉ gọi invalidate(key) chưa chắc đủ nếu một loader đang chạy có thể hoàn tất sau đó và ghi lại kết quả.

Các giải pháp kiến trúc có thể gồm:

- Cache generation/version hoặc fencing token: loader chỉ được ghi nếu generation vẫn còn hiện hành.
- Tombstone/deny marker cho token đã revoke, có precedence cao hơn positive cache.
- Invalidation event có version/sequence, idempotency và ordering policy.
- Recheck state sau khi loader hoàn tất nếu có dấu hiệu invalidation cạnh tranh.
- Bounded in-flight calls và timeout để giảm thời gian race.

**Tombstone phải có lifetime và cleanup policy** ít nhất đủ bao phủ token còn khả năng được gửi, nhưng không được làm tăng memory không giới hạn. Nếu không có event/version protocol đáng tin, hãy thiết kế TTL/freshness bound bảo thủ và đo thực tế.

## 14. Event-driven revocation: nhanh hơn polling nhưng cần reliability

AS có thể phát event khi token/grant bị revoke:

```json
{
  "event_type": "token_revoked",
  "issuer": "https://auth.example.test",
  "token_reference": "hmac-reference",
  "grant_version": 42,
  "occurred_at": "2026-12-05T05:00:00Z"
}
```

Đây là **event schema minh họa**, không phải RFC 7009/7662 format. Không phát raw access token vào message broker. Dùng token reference có key management, hoặc grant/user version nếu semantics phù hợp.

Consumer cần:

- Authenticated producer và TLS/mTLS phù hợp.
- Durable delivery/outbox để không mất event sau DB commit.
- Idempotent processing cho duplicate events.
- Ordering/version checks để event cũ không ghi đè state mới.
- Retry và dead-letter handling có alert.
- Replay/reconciliation sau consumer outage.
- Multi-region fan-out và quan sát consumer lag.
- Tombstone/fencing để chống late-loader resurrection.

**Event invalidation là tối ưu propagation, không thay thế introspection/validation contract.** Nếu consumer mất event, hệ thống phải có reconciliation hoặc bounded fallback.

## 15. Khi AS hoặc revocation channel bị lỗi: fail closed ở đâu?

Phân biệt:

| Tình huống | Cache state | Hành vi an toàn |
| --- | --- | --- |
| AS trả active:false | Miss | Reject token |
| AS timeout | Miss | Không tạo principal; fail closed |
| AS 5xx/429 | Miss | Không giả thành inactive/active; bounded retry/circuit |
| AS timeout | Positive entry còn trong TTL được duyệt | Có thể dùng snapshot theo policy và revocation budget |
| AS timeout | Positive entry quá hard TTL/expired | Reject hoặc trả dependency-unavailable theo contract |
| Revoke event consumer lag | Positive entry có thể stale | Alert; không tuyên bố revoke SLO đạt |
| JWKS outage với JWT | Key đã trust còn cache | Có thể verify theo key policy |
| JWKS outage, JWT unknown kid | Không có trusted key | Reject, không bỏ signature check |

**Fail closed** không có nghĩa mọi lỗi đều phải trả cùng HTTP status. Invalid token thường là 401; dependency không thể xác minh có thể cần error mapping 503 theo API contract. Không nói với Client rằng token expired khi thực tế AS timeout.

Nếu policy cho phép dùng positive cache khi AS outage, phải ghi rõ:

- Hard maximum age của snapshot.
- exp guard trên mỗi request.
- Revocation SLO tối đa trong failure mode.
- Event/replica lag assumption.
- Endpoint/risk tier được phép dùng snapshot.
- Khi nào snapshot hết hạn thì từ chối request.

**Không triển khai stale-if-error vô hạn** cho token authentication.

## 16. JWT offline validation cũng có anti-pattern dùng token sau revoke

JWT có chữ ký hợp lệ không tự mất hiệu lực khi AS revoke token. RS offline có thể tiếp tục chấp nhận đến exp nếu không có cơ chế state bổ sung.

| Cơ chế | Revocation behavior | Tradeoff |
| --- | --- | --- |
| Short-lived JWT | Chờ token tự hết hạn | Revoke window có thể bằng lifetime còn lại |
| jti denylist | RS tra token ID đã revoke | Cần state, propagation và cache |
| Introspection JWT | Hỏi AS về trạng thái | Vẫn có remote dependency |
| Grant/account version | So version hiện tại | Cần lookup/version propagation |
| Push invalidation | Event tới RS | Cần reliable delivery/reconciliation |
| Signing-key revoke | Không trust key đã compromise | Blast radius lớn, ảnh hưởng mọi token ký bằng key |

**Không khẳng định JWT logout tức thì** nếu chỉ kiểm chữ ký và exp. Nếu yêu cầu revoke trong 5 giây, phải có cơ chế đáp ứng 5 giây trong failure model, không chỉ chọn lifetime 10 phút.

Không nên đưa claim revoked=false vào JWT rồi mong claim tự thay đổi sau revoke; JWT đã ký là snapshot bất biến. Muốn state mới, RS phải tra một nguồn cập nhật hoặc chờ token hết hạn.

## 17. Refresh token: revoke access token nhưng để refresh token sống là chưa đủ

Một Client có thể dùng refresh token để xin access token mới:

```text
Refresh token R1
  -> AS /token
  -> access token T2
  -> access token T3
```

Nếu chỉ revoke T1 nhưng R1 vẫn active, Client hoặc attacker có R1 có thể xin token khác. Với refresh-token rotation:

- Mỗi lần refresh có thể phát refresh token mới.
- Token family/grant có thể cần revoke khi phát hiện replay.
- Logout device/session phải xử lý đúng grant/session family.
- AS cần ngăn refresh token cũ được replay sau rotation/revoke.
- Client phải cập nhật refresh token atomically theo contract.

**Revoke access token không tự động chứng minh refresh token đã revoke.** Xác định revoke scope: token-specific, grant, session, device, Client hoặc toàn bộ credential family.

Không nhầm refresh token với access token: refresh token chỉ gửi tới token endpoint được chỉ định, không gửi tới Resource Server.

## 18. Client-side logout không thu hồi token ở AS

Một thao tác logout có thể chỉ:

- Xóa access token khỏi memory/storage của Client.
- Xóa local session/cookie.
- Điều hướng về trang đăng nhập.

Nếu không gọi revocation endpoint hoặc server-side session/grant revocation, bản sao token ở thiết bị khác vẫn có thể dùng cho tới khi hết hạn hoặc bị một cơ chế khác chặn.

Một logout flow cần định nghĩa:

1. Hủy local session và ngăn Client tạo request mới bằng token cũ.
2. Gọi revoke endpoint cho token/grant theo policy.
3. Xử lý response và lỗi mạng một cách rõ ràng.
4. Xóa token local dù request revoke gặp lỗi, nhưng ghi nhận server-side revoke chưa được xác nhận.
5. Nếu có back-channel logout/session event, xử lý propagation và replay.
6. Không log token trong analytics hoặc logout telemetry.

**UI hiển thị “Đã đăng xuất” không phải bằng chứng mọi bản sao token đã mất hiệu lực.** Với logout bảo mật, cần xác nhận trạng thái server-side hoặc hiển thị trạng thái pending/retry theo UX policy.

## 19. DPoP và mTLS: giảm replay, không thay revocation

Sender-constrained token giúp token bị đánh cắp khó sử dụng bởi bên không sở hữu key/certificate:

- **DPoP (RFC 9449):** access token gắn với public-key thumbprint; mỗi request cần DPoP proof phù hợp.
- **mTLS-bound token (RFC 8705):** token gắn với certificate của Client; RS/gateway xác minh certificate binding.

Nhưng sender-constraining **không tự thu hồi token**:

- Chủ sở hữu key bị compromise vẫn có thể dùng token.
- Một request hợp lệ đã được ký vẫn phải bị từ chối sau revoke theo policy.
- DPoP replay cache, nonce và proof validation phải tiếp tục chạy trên mọi request.
- mTLS peer certificate phải được kiểm trên connection hiện tại.
- Cache positive introspection không được cache “proof đã hợp lệ” cho các request sau.

**Proof hợp lệ không biến token revoked thành active.** Token state và sender proof là hai điều kiện độc lập.

## 20. Scope và audience vẫn phải được kiểm sau revoke-aware authentication

Ngay cả khi RS biết token active, request vẫn cần đúng resource và quyền:

```text
Token T1:
  active = true
  aud = https://orders.example.test
  scope = orders.read

GET /api/orders/42:
  audience matches
  scope orders.read
  tenant and owner checks pass
  -> allow

POST /api/orders/42/refund:
  scope orders.write missing
  -> 403
```

Nếu token bị revoke, reject trước khi cấp principal. Nếu token active nhưng sai audience hoặc thiếu scope, cũng phải từ chối theo policy.

**Revocation không thay thế authorization.** Token còn active không có nghĩa user còn sở hữu resource, còn thuộc tenant hoặc có quyền admin.

## 21. Spring Security 6: opaque authentication phải đi qua introspector tin cậy

Với Spring Security Resource Server, opaque Bearer token được xử lý qua `BearerTokenAuthenticationFilter`, authentication provider và `OpaqueTokenIntrospector`.

Ví dụ cấu hình:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersSecurityConfiguration {
  @Bean
  SecurityFilterChain ordersApi(
      HttpSecurity http,
      OpaqueTokenIntrospector introspector) throws Exception {
    return http
        .securityMatcher("/api/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2
            .opaqueToken(opaque -> opaque.introspector(introspector)))
        .build();
  }
}
```

Đây là **mẫu minh họa Spring Security 6 Servlet API**. Tắt CSRF chỉ phù hợp với stateless Bearer API không dùng cookie session. `securityMatcher` chỉ bao phủ `/api/**`; ứng dụng phải có fallback chain bảo vệ URL còn lại.

`OpaqueTokenIntrospector` cần delegate tới AS đã cấu hình tin cậy. Khi AS trả inactive, introspector phải từ chối xác thực; không tự tạo principal từ token string hoặc cached claims cũ.

**Spring Security không tự đảm bảo mọi cache custom đều revocation-aware.** Nếu thêm cache decorator, chính ứng dụng chịu trách nhiệm hard TTL, invalidation, race handling và kiểm thử.

## 22. Positive cache: giới hạn tuổi snapshot và kiểm exp mỗi lần dùng

Một cache dương có thể giảm introspection QPS, nhưng cache entry chỉ là **snapshot trạng thái đã xác minh tại một thời điểm**.

Ví dụ pseudocode:

```text
introspect(rawToken):
    key = HMAC(trustedIssuer + trustedResource, rawToken)

    entry = positiveCache.get(key)
    if entry exists:
        if now < entry.hardDeadline
           AND now < entry.tokenExpiry
           AND NOT revokedTombstone.exists(key):
            return entry.principal
        positiveCache.invalidate(key)

    principal = trustedAS.introspect(rawToken)
    if delegate rejects inactive/error:
        do not create positive entry

    validate issuer, audience, required expiry contract
    deadline = min(now + configuredMaxTTL, tokenExpiry)
    store positive snapshot with generation/fencing
    return principal
```

Các điều kiện:

- Chỉ cache sau khi delegate introspection thành công và policy check đạt.
- Không cache AS timeout, 5xx, caller authentication failure hoặc malformed response như token active/inactive.
- Không cache active:false thành principal.
- Kiểm hard deadline và token expiry **trên mỗi request hit**.
- TTL phải nằm trong revocation staleness budget đã duyệt.
- Invalidation/tombstone phải thắng positive entry.
- Key phải tách token, issuer và resource context.

Nếu AS contract không cung cấp expiry nhưng RS cần hard expiry, hãy yêu cầu AS contract có metadata đáng tin hoặc không cache positive; không tự bịa expiration.

## 23. Caffeine: ví dụ cache dương có hard deadline

Mẫu code dưới đây giả định AS–RS contract bắt buộc exp và đã có HMAC key factory. Nó minh họa **hard deadline**; để chống race revoke-vs-load cần bổ sung generation/fencing hoặc tombstone như mục 13.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.function.Function;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class PositiveCacheIntrospector implements OpaqueTokenIntrospector {
  private record Entry(
      OAuth2AuthenticatedPrincipal principal,
      Instant expiry,
      Instant hardDeadline) {}

  private final OpaqueTokenIntrospector delegate;
  private final Function<String, String> hmacKey;
  private final Clock clock;
  private final Duration maxTtl;
  private final Cache<String, Entry> cache;

  PositiveCacheIntrospector(
      OpaqueTokenIntrospector delegate,
      Function<String, String> hmacKey,
      Clock clock,
      Duration maxTtl) {
    this.delegate = delegate;
    this.hmacKey = hmacKey;
    this.clock = clock;
    this.maxTtl = maxTtl;
    this.cache = Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterWrite(maxTtl)
        .build();
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    String key = hmacKey.apply(rawToken);
    Entry entry = cache.getIfPresent(key);
    Instant now = clock.instant();

    if (entry != null
        && entry.hardDeadline().isAfter(now)
        && entry.expiry().isAfter(now)) {
      return entry.principal();
    }
    if (entry != null) cache.invalidate(key);

    OAuth2AuthenticatedPrincipal principal = delegate.introspect(rawToken);
    Instant expiry = parseRequiredExpiry(principal.getAttribute("exp"));
    now = clock.instant();
    if (!expiry.isAfter(now)) {
      throw new BadOpaqueTokenException("Access token is expired");
    }

    Instant deadline = min(now.plus(maxTtl), expiry);
    cache.put(key, new Entry(principal, expiry, deadline));
    return principal;
  }

  void invalidate(String hmacTokenKey) {
    cache.invalidate(hmacTokenKey);
  }

  private static Instant min(Instant a, Instant b) {
    return a.isBefore(b) ? a : b;
  }

  private static Instant parseRequiredExpiry(Object value) {
    if (value instanceof Instant instant) return instant;
    if (value instanceof Number number) {
      return Instant.ofEpochSecond(number.longValue());
    }
    throw new BadOpaqueTokenException("Required exp claim is missing");
  }
}
```

**Giới hạn của snippet:** đây là mẫu học thuật, cần điều chỉnh API/import theo version Spring/Caffeine; parser Number minh họa NumericDate integer seconds. Đoạn code **chưa triển khai issuer/audience validator**, vì vậy ứng dụng phải thêm policy check trước khi cache và chỉ tin metadata từ AS/issuer được cấu hình. Cache này **chưa có fencing cho in-flight loader**, không phải distributed cache và chưa tích hợp tombstone. Không dùng nguyên mẫu như bằng chứng revoke SLO đã đạt. `invalidate` nhận HMAC key, không nhận raw token; key factory và secret lifecycle phải được triển khai riêng.

## 24. Invalidation API phải có precedence cao hơn positive cache

Khi revoke event đến:

```text
onRevoked(tokenReference, generation):
    write tombstone(tokenReference, generation)
    invalidate positive cache entry
    reject any loader result with older generation
    publish invalidation outcome metric
```

Tombstone hoặc deny marker nên được kiểm tra trước khi trả principal cached. Nếu xóa entry nhưng không ngăn late loader ghi lại kết quả, stale active state có thể xuất hiện lại.

Nếu event duplicate, xử lý idempotent. Nếu event đến sai thứ tự, version/sequence phải ngăn trạng thái cũ ghi đè trạng thái mới. Nếu event consumer mất kết nối, cần replay/reconciliation hoặc giới hạn cache TTL đủ bảo thủ.

**Đừng chỉ dựa vào callback trong memory của một pod.** Revoke event phải đến tất cả instance có thể nhận request hoặc shared state phải được kiểm tra với consistency phù hợp.

## 25. Spring integration test: revoke event làm request tiếp theo bị từ chối

Một test hữu ích:

```java
@SpringBootTest
@AutoConfigureMockMvc
class RevocationEnforcementTest {
  @Autowired MockMvc mockMvc;
  @Autowired RevocationAwareIntrospector introspector;
  @Autowired RevocationTestEvents testEvents;

  @Test
  void requestAfterRevocationIsRejected() throws Exception {
    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer synthetic-T1"))
        .andExpect(status().isOk());

    testEvents.revoke("synthetic-T1");
    introspector.awaitInvalidationForTest("synthetic-T1");

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer synthetic-T1"))
        .andExpect(status().isUnauthorized());
  }
}
```

Đây là **test skeleton**: `RevocationAwareIntrospector`, `RevocationTestEvents` và `awaitInvalidationForTest` là application-specific fixtures. Trong production, không đưa raw token vào event; test có thể map synthetic token sang HMAC reference nội bộ.

Bổ sung kiểm tra:

- Controller/service không chạy khi request sau revoke bị reject.
- AS introspection hoặc tombstone path thực sự được gọi.
- Không có stale loader ghi lại positive entry.
- Mọi RS pod/region đều reject trong SLO.
- Token U không liên quan vẫn hoạt động.
- Không dùng `@WithMockUser` hoặc JWT/opaque test post-processor để thay thế Bearer filter path khi mục tiêu là kiểm revocation.

## 26. Kiểm soát in-flight request và transaction đã xác thực

Revocation thường ngăn **các lần xác thực mới** sau khi state được áp dụng. Nó không tự động hủy mọi request đã authenticate trước đó hoặc transaction đang chạy.

Ví dụ:

```text
12:00:00.000 Request A authenticates T1
12:00:00.010 Request A begins refund transaction
12:00:00.020 AS commits revoke T1
12:00:00.030 Request B with T1 arrives -> must be rejected per SLO
12:00:01.000 Request A attempts transaction commit
```

Hệ thống cần quyết định liệu Request A có được hoàn tất không. Với thao tác rủi ro cao, có thể kiểm lại grant/account/authorization version tại điểm commit hoặc dùng transaction guard. Với API thông thường, có thể cho request đã xác thực trước revoke hoàn tất theo policy.

**Không hứa “revoke tức thì hủy mọi request đang chạy” nếu architecture không có cancellation/commit guard.** Ghi rõ SLO áp dụng cho authentication mới, transaction commit hay cả hai.

## 27. Error semantics: token inactive khác dependency unavailable

| Tình huống | Kết quả xác thực | HTTP behavior thường dùng |
| --- | --- | --- |
| AS introspection trả active:false | Token không active | 401 invalid_token |
| Token expired | Token hết hạn | 401 invalid_token |
| Token active nhưng thiếu scope | Authentication đạt, authorization thiếu quyền | 403 insufficient_scope |
| Token active nhưng sai audience | Không dành cho RS này | 401 invalid_token hoặc contract tương đương |
| AS timeout khi cần lookup | Không thể xác minh | Fail closed; map dependency error theo API contract |
| Revoke event consumer lag vượt SLO | Revocation propagation degraded | Alert/incident; không giả báo success |

**Không biến timeout thành active:false** vì nó che lỗi AS và có thể khiến Client refresh liên tục. Cũng không biến timeout thành active:true hoặc stale-if-error vô hạn.

Error response công khai nên trung tính, không tiết lộ token có tồn tại, ai revoke, grant nào bị thu hồi hoặc trạng thái nội bộ của AS.

## 28. Observability: đo revoke end-to-end, không chỉ đếm HTTP 200

Metric taxonomy gợi ý (tên do ứng dụng định nghĩa):

```text
oauth_as_revocation_requests_total{client_profile, result}
oauth_as_revocation_commits_total{issuer_profile, scope}
oauth_rs_introspection_requests_total{resource_server, outcome}
oauth_rs_token_rejections_total{resource_server, reason_class}
oauth_rs_revocation_events_total{resource_server, outcome}
oauth_rs_revocation_consumer_lag_seconds{resource_server, region}
oauth_rs_policy_version{resource_server, region, version}
oauth_rs_new_accepts_after_revoke_total{resource_server, region}
```

Không đưa raw token, subject, email, refresh token hoặc raw HMAC key vào labels. Dùng profile labels hữu hạn và request/correlation IDs có kiểm soát.

Dashboard cần đặt cạnh nhau:

- Revoke requests và authoritative commits.
- AS replication lag.
- Event outbox/consumer lag, retries và dead-letter count.
- Positive cache TTL/age và invalidation counts.
- Last accepted request sau revoke từ synthetic probes.
- RS 401 invalid-token, 403 insufficient-scope và dependency-unavailable rates.
- JWT denylist/JWKS freshness nếu có JWT path.

**Metric “revocation endpoint HTTP 200” không phải SLO enforcement.** SLI quan trọng là thời gian từ authoritative revoke commit đến lần cuối một RS chấp nhận xác thực mới bằng token đó.

## 29. PromQL minh họa cho revoke lag và stale acceptance

Nếu ứng dụng phát histogram `oauth_rs_revocation_staleness_seconds` từ synthetic end-to-end probes:

```promql
histogram_quantile(
  0.99,
  sum by (le, resource_server, region) (
    rate(oauth_rs_revocation_staleness_seconds_bucket[15m])
  )
)
```

Đếm request mới vẫn được chấp nhận sau khi token reference đã có revoke tombstone:

```promql
sum by (resource_server, region) (
  increase(oauth_rs_new_accepts_after_revoke_total[5m])
)
```

Đây là metric **application-defined**, không có sẵn trong Spring. Phải instrument tại nơi RS biết token reference/tombstone version và kết quả authentication; không ghi raw token để tạo label.

Alert cho consumer lag:

```promql
max by (resource_server, region) (
  oauth_rs_revocation_consumer_lag_seconds
) > 2
```

Ngưỡng 2 giây chỉ là ví dụ; đặt theo revoke SLO, topology và failure model. Nếu series không tồn tại, cần alert telemetry missing/NoData riêng. Không diễn giải missing metric là lag bằng zero.

## 30. Đặt revocation SLO theo risk tier

Không phải API nào cũng có cùng mức rủi ro:

| Risk tier | Ví dụ | Cơ chế có thể chọn |
| --- | --- | --- |
| Thấp | Đọc nội dung ít nhạy cảm | Opaque cache TTL ngắn, bounded staleness |
| Trung bình | Đọc hồ sơ/đơn hàng | Introspection + invalidation event + object authorization |
| Cao | Thay đổi credential, admin | Online state/version check, short cache hoặc không cache positive |
| Rất cao | Chuyển tiền/hoàn tiền | Authoritative authorization/revocation guard tại commit |

Đây là gợi ý thiết kế, không phải phân loại chuẩn bắt buộc. Security owner cần chấp thuận:

- SLO revoke cho authentication mới.
- SLO cho transaction commit đang chạy.
- Failure mode khi AS/event bus/replica down.
- Maximum cache age và token lifetime.
- Hành vi khi không thể xác minh trạng thái.
- Owner, alert route và escalation.

**Không chọn TTL chỉ vì latency đẹp.** TTL phải được suy ra từ security budget trước, rồi mới tối ưu performance trong giới hạn đó.

## 31. Test matrix: token bị revoke phải ngừng được sử dụng

| ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| V01 | Revoke access token, introspection primary đọc state mới | `active:false`, RS reject |
| V02 | Token đã unknown | Không tạo principal |
| V03 | Token đã expired | Reject dù chưa có revoke event |
| V04 | Revoke grant/session | Tất cả access tokens thuộc phạm vi bị vô hiệu theo AS policy |
| V05 | Chỉ revoke T1, token U độc lập | U vẫn hoạt động |
| V06 | HTTP 200 từ RFC 7009 | Không suy ra tất cả RS đã invalidate |
| V07 | RS positive cache còn TTL | Staleness không vượt SLO |
| V08 | Cache entry chạm hard deadline | Không trả cached principal |
| V09 | Token gần exp hơn cache TTL | TTL bị giới hạn bởi thời gian còn lại |
| V10 | `active:false` sau cache miss | Không cache positive |
| V11 | AS timeout | Không cấp principal mới |
| V12 | AS 5xx/429 | Không đổi thành `active:false` giả hoặc `active:true` |
| V13 | AS caller credential sai | Phân loại dependency/caller error, không gọi token expired |
| V14 | Replica lag sau revoke | Đo lag và không tuyên bố SLO đạt |
| V15 | Revoke event đến trước khi loader hoàn tất | Loader cũ không resurrect positive entry |
| V16 | Duplicate revoke event | Xử lý idempotent |
| V17 | Event out of order | Version không cho state cũ ghi đè state mới |
| V18 | Consumer outage rồi replay | Reconciliation khôi phục tombstone |
| V19 | Một pod không nhận event | Synthetic probe phát hiện pod stale |
| V20 | Gateway có cache riêng | Gateway reject theo cùng SLO |
| V21 | Sidecar cache còn principal | Không bypass RS policy |
| V22 | In-flight request đã authenticate trước revoke | Behavior theo transaction policy |
| V23 | Transaction refund commit sau revoke | Guard/online check nếu risk policy yêu cầu |
| V24 | Refresh token vẫn active sau access-token revoke | Test grant/family policy |
| V25 | Refresh token family bị revoke | Không phát access token mới |
| V26 | Client logout chỉ xóa local storage | Server-side token vẫn bị coi active nếu chưa revoke |
| V27 | JWT offline, revoke trước exp | Denylist/online state hoặc documented residual window |
| V28 | JWT `jti` có denylist entry | RS reject |
| V29 | JWT signature đúng nhưng `aud` sai | RS reject |
| V30 | DPoP proof hợp lệ nhưng token revoked | RS reject |
| V31 | mTLS certificate đúng nhưng token revoked | RS reject |
| V32 | Raw token xuất hiện trong logs | Privacy/security test fail |
| V33 | Cache key theo `sub` | Token-confusion test fail |
| V34 | Cache key theo HMAC và trusted issuer/resource | Không trộn token/context |
| V35 | Revocation SLO 5s, observed lag 3s | PASS nếu mọi failure assumptions đạt |
| V36 | Revocation SLO 5s, observed lag 7s | FAIL, alert/incident |
| V37 | Không có metric series do scrape down | Không kết luận zero lag |
| V38 | Cold pod start sau revoke | Không chấp nhận stale token |
| V39 | AS failover sang replica cũ | Failure-mode SLO được đo |
| V40 | Token revoked vẫn trả 200 sau cutoff SLO | Critical security failure |

Ma trận này là điểm khởi đầu. Thêm test theo grant type, audience, region, token binding và business risk thực tế; ghi rõ case nào NOT APPLICABLE thay vì bỏ qua không giải thích.

## 32. Unit test: expiry guard và cache invalidation

Test wrapper bằng fake clock, tránh dùng `Thread.sleep`:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.concurrent.atomic.AtomicReference;

final class TestClock extends Clock {
  private final AtomicReference<Instant> now;
  TestClock(Instant start) { this.now = new AtomicReference<>(start); }
  void advance(Duration duration) {
    now.updateAndGet(value -> value.plus(duration));
  }
  @Override public Instant instant() { return now.get(); }
  @Override public ZoneId getZone() { return ZoneOffset.UTC; }
  @Override public Clock withZone(ZoneId zone) { return this; }
}
```

Các unit test cần chứng minh:

1. Lần đầu token active gọi delegate đúng một lần.
2. Lần hai trong hard TTL trả positive entry đã xác minh.
3. Revoke invalidation xóa/đánh dấu entry và request kế tiếp không trả principal cũ.
4. Khi thời gian chạm `exp`, token bị reject dù Caffeine chưa evict.
5. Khi hard TTL hết, token phải introspect lại.
6. AS timeout không tạo positive entry.
7. `active:false` không tạo positive entry.
8. Wrong issuer/audience/required expiry không được cache.
9. Token T1 và T2 cùng subject nhưng khác token có cache key khác.
10. In-flight loader cũ không được ghi đè tombstone/generation mới.

Nếu dùng Caffeine, fake application clock không tự điều khiển Caffeine ticker. Inject fake ticker riêng để test eviction timer; vẫn giữ hard `exp` guard độc lập.

**Một unit test gọi trực tiếp introspector không chứng minh Spring filter chain đang dùng wrapper.** Cần integration test với Authorization header thật.

## 33. Integration test: kiểm mọi RS instance sau revoke

Một test end-to-end có thể:

1. Tạo synthetic opaque token T1 có audience và scope hợp lệ.
2. Gửi request qua từng RS pod để warm positive cache.
3. Revoke T1 tại AS authoritative endpoint và ghi commit timestamp.
4. Chờ revoke event/invalidation path theo protocol.
5. Gửi request mới tới từng pod/region, tránh chỉ đi qua một load balancer endpoint.
6. Ghi thời điểm cuối cùng bất kỳ pod nào trả success cho T1.
7. Tính revocation staleness và so với SLO.
8. Xác minh token U không bị ảnh hưởng.
9. Xác minh controller/business side effect không xảy ra sau khi token bị reject.
10. Lặp lại khi event bus/replica/JWKS/AS có failure được đưa vào threat model.

Không ghi raw token trong test report; dùng fixture ID và correlation ID. Nếu load balancer không cho pin pod, dùng test route/instance identity được bảo vệ hoặc cluster probe nội bộ.

## 34. Load và chaos test: đo khi hệ thống chịu áp lực

Test revoke trong điều kiện bình thường chưa đủ. Cần thử:

- Burst requests đồng thời trong lúc revoke.
- Một token bị replay liên tục trên nhiều pod.
- Nhiều token bị revoke cùng lúc (mass logout/incident).
- AS replication lag tăng.
- Event consumer restart, retry, duplicate và dead-letter.
- Redis/Caffeine eviction hoặc cache flush.
- Rolling deploy tạo pod mới cache lạnh.
- In-flight introspection response bị delay để tái tạo late-loader race.
- AS timeout/429/5xx và network partition.
- Region failover trong lúc revoke.

Đo đồng thời **AS QPS, introspection latency, event lag, RS p95/p99, rejected/accepted-after-revoke count, heap/GC và business side effects**. Không tắt validators hoặc giảm test load để làm kết quả đẹp.

## 35. Case study: cache hit cao nhưng revocation SLO thất bại

Một hệ thống giả định:

```text
AS primary:             region A
AS read replica:        region B
RS:                     12 pods across 2 regions
Positive cache TTL:     30 seconds
Approved revoke SLO:    5 seconds
Observed replica lag:   up to 8 seconds
Global positive hit:    98.8%
```

Token T1 bị revoke tại AS primary. Region B vẫn đọc replica cũ trong 8 giây; RS cache thêm snapshot positive trong tối đa 30 giây. Một số request mới ở region B tiếp tục được chấp nhận vượt xa SLO 5 giây.

Một đề xuất sai là tăng TTL để nâng hit ratio lên 99.5%. Điều này làm AS QPS giảm nhưng mở rộng thời gian stale positive. **Hit ratio cao không bù được revoke SLO thất bại.**

Hướng xử lý:

1. Xác nhận authoritative commit timestamp và last RS acceptance.
2. Kiểm AS replica consistency/lag và đọc state từ primary cho revocation-sensitive path.
3. Giảm hard positive TTL theo budget đã duyệt.
4. Bổ sung durable invalidation event, tombstone/version và chống late-loader resurrection.
5. Kiểm mọi region/pod, gateway và sidecar.
6. Chạy lại synthetic revoke probe trong điều kiện replica lag và event outage.
7. Kiểm token U vẫn hoạt động, không gây false-positive revoke.

Kết quả mong muốn:

```text
Before:
  positive hit ratio:       98.8%
  revoke staleness:         38 seconds
  SLO:                      5 seconds -> FAIL

After (illustrative):
  positive hit ratio:       94.2%
  revoke staleness:         2.1 seconds
  SLO:                      5 seconds -> PASS
```

Các số sau là ví dụ. **Giảm hit ratio có thể là quyết định đúng** nếu đổi lại enforcement đáp ứng yêu cầu an ninh và latency/AS capacity vẫn nằm trong giới hạn.

## 36. Incident runbook: token đã revoke nhưng API vẫn trả success

Khi synthetic probe hoặc người dùng báo token đã revoke vẫn gọi API được:

1. Xác định token/grant/cohort bằng synthetic reference hoặc protected correlation ID; không yêu cầu người dùng gửi raw token qua ticket.
2. Xác nhận AS authoritative revoke commit time và scope của revoke.
3. Kiểm token có bị refresh lại thành token mới không.
4. Probe từng RS pod/region, gateway và sidecar; ghi last successful new authentication.
5. Kiểm positive cache age, hard TTL, token exp guard và cache namespace.
6. Kiểm AS replica lag, event outbox/consumer lag, dead-letter và invalidation version.
7. Kiểm in-flight loader có thể ghi lại active snapshot sau revoke event không.
8. Với JWT, kiểm denylist/online state/key status; nếu chỉ offline signature thì xác định residual window.
9. Contain theo policy: invalidate/tombstone, revoke grant/family hoặc disable đúng caller/cohort nếu cần.
10. Chạy lại probes trên tất cả instances và xác nhận token U không bị ảnh hưởng.
11. Ghi observed staleness, SLO result, failure mode và business side effects.
12. Thêm regression test tái tạo chính xác nguyên nhân.

**Nếu token vẫn được chấp nhận vượt security SLO, xử lý như security incident.** Không chờ cache tự hết hạn khi có thể containment an toàn theo incident policy.

## 37. Incident runbook: AS hoặc event channel không khả dụng

Khi AS introspection timeout hoặc revoke event consumer lag:

1. Phân loại lỗi: AS network, caller credential, AS 429/5xx, database/replica, broker hay consumer.
2. Xác định cache positive còn trong hard TTL/revocation budget hay không.
3. Reject token mới chưa thể xác minh; không tự gán inactive hoặc active cho timeout.
4. Nếu policy cho phép snapshot positive trong outage, chỉ dùng entry chưa quá hard TTL/exp và đúng risk tier.
5. Khi hết budget, fail closed hoặc trả dependency-unavailable theo API contract.
6. Bật circuit breaker/bulkhead và bounded retries; tránh retry storm.
7. Kiểm event replay/reconciliation sau khi broker/consumer hồi phục.
8. So sánh authoritative revoke state với RS tombstone/cache generation.
9. Probe token revoked và token active độc lập trên mọi region.
10. Chỉ đóng incident khi consumer lag về ngưỡng và revoke SLO được chứng minh bằng synthetic test.

**Không mở fail-open toàn hệ thống để giảm 5xx.** Nếu cần emergency exception, giới hạn resource/operation, thời gian, owner và approval; ghi lại risk acceptance.

## 38. Checklist production trước khi bật revocation-aware caching

| Hạng mục | Bằng chứng cần có |
| --- | --- |
| AS revoke semantics rõ? | RFC 7009 contract và token/grant scope |
| Introspection response rõ? | RFC 7662 contract, active semantics, issuer/audience |
| Cache TTL có security budget? | Revocation SLO và hard maximum age |
| Expiry được kiểm trên mỗi hit? | Fake-clock boundary tests |
| Cache key định danh đúng token? | Token-confusion tests, HMAC key management |
| Positive cache chỉ ghi sau validation? | Unit/contract tests |
| Inactive/error không tạo principal? | AS 200 active:false và timeout/5xx tests |
| Invalidation có precedence? | Tombstone/version/fencing tests |
| Late-loader race đã kiểm? | Barrier-controlled concurrency test |
| Replica/event lag có telemetry? | Per-region lag and convergence dashboard |
| Multi-pod propagation đã test? | Probe every instance/region |
| Gateway/sidecar cache đã inventory? | Dependency map and tests |
| Refresh-token family policy rõ? | Rotation/replay/revoke tests |
| JWT path có revoke strategy? | Denylist/online/TTL test |
| DPoP/mTLS proof vẫn kiểm từng request? | Sender-binding negative tests |
| In-flight transaction policy rõ? | Commit guard or documented behavior |
| AS timeout fail closed? | Fault injection and error mapping |
| Metrics không lộ credentials? | Log/trace/metric redaction scan |
| SLO có owner và alert route? | Security/SRE signoff |
| Runbook và rollback có diễn tập? | Incident exercise evidence |

## 39. Những anti-pattern cần tránh

1. **HTTP 200 từ revoke endpoint nghĩa mọi RS đã chặn token.** Sai; response không chứng minh propagation.
2. **Xóa token local là đủ logout.** Bản sao token khác vẫn có thể hoạt động.
3. **Cache active=true đến hết token lifetime.** Revocation có thể xảy ra trước exp.
4. **Dùng expire-after-access cho positive state.** Hit có thể kéo dài snapshot stale.
5. **Chỉ invalidate một pod.** Pod/region khác vẫn có cache.
6. **Chỉ xóa cache, không có tombstone/fencing.** Late loader có thể ghi lại active state.
7. **AS timeout đồng nghĩa token inactive.** Trộn invalid token với dependency failure.
8. **AS timeout đồng nghĩa dùng cached principal vô hạn.** Fail open.
9. **Negative cache mọi exception.** Che outage và tạo hành vi sai.
10. **Cache key theo subject/client ID.** Trộn nhiều token có quyền và trạng thái khác nhau.
11. **Log raw Bearer token để debug revoke.** Rò credential.
12. **Revoke access token nhưng giữ refresh token family bị lộ.** Attacker có thể xin token mới.
13. **Chỉ revoke token, không kiểm grant/session scope.** Các token sibling có thể vẫn active.
14. **Coi JWT signature là trạng thái active hiện tại.** JWT offline không tự biết revoke.
15. **Nói JWT logout tức thì khi chỉ kiểm exp.** Revocation window vẫn tồn tại.
16. **Revoke signing key cho một token đơn lẻ.** Có thể làm hỏng mọi token cùng key.
17. **Proof DPoP/mTLS đúng nghĩa token không thể revoked.** Binding và token state là hai điều kiện riêng.
18. **Cache proof DPoP cho request sau.** Proof phải được kiểm theo từng request.
19. **Không kiểm audience vì token active.** Token có thể dành cho resource khác.
20. **Không kiểm scope vì token active.** Authentication không tự cấp mọi quyền.
21. **Không kiểm object/tenant ownership sau authentication.** Business authorization vẫn có thể stale.
22. **Chỉ đo revoke endpoint latency.** Cần đo commit đến last RS acceptance.
23. **Chỉ probe qua load balancer một lần.** Có thể bỏ sót pod stale.
24. **Bỏ qua batch/queue/in-flight requests.** Request cũ có thể commit sau revoke.
25. **Event consumer không có replay/reconciliation.** Một lần outage có thể để cache stale vô thời hạn.
26. **Event duplicate hoặc out-of-order không có version.** State cũ có thể ghi đè state mới.
27. **Tăng TTL để nâng hit ratio khi revoke SLO fail.** Tối ưu performance sai ưu tiên.
28. **Cho mọi API cùng revoke SLO.** Risk tier và transaction semantics khác nhau.
29. **Dùng @WithMockUser để chứng minh revocation filter hoạt động.** Test có thể bỏ qua Bearer/introspection path.
30. **Đánh dấu revoke complete chỉ dựa trên một unit test.** Cần integration và distributed probes.

## 40. Câu hỏi tự kiểm tra, bài tập và ghi nhớ

### 40.1. Câu hỏi tự kiểm tra

1. Anti-pattern “dùng token sau revocation” được định nghĩa như thế nào?
2. Vì sao revoke request, authoritative revoke state, propagation và enforcement là bốn mốc khác nhau?
3. HTTP 200 từ RFC 7009 chứng minh điều gì và không chứng minh điều gì?
4. RFC 7662 dùng trường active để biểu diễn điều gì?
5. Vì sao active=true không tự cấp quyền trên mọi Resource Server?
6. Token revoked khác token expired ra sao?
7. Những lớp nào có thể giữ positive principal sau revoke?
8. Vì sao cache TTL dài làm tăng revoke staleness?
9. Vì sao expire-after-access nguy hiểm với positive revocation cache?
10. TTL positive nên bị giới hạn bởi những mốc nào?
11. RFC 7662 có bắt buộc exp trong mọi response không?
12. Vì sao cache key không được chỉ dùng sub hoặc client_id?
13. HMAC cache key giúp gì và không giúp gì?
14. In-flight introspection response có thể làm token sống lại như thế nào?
15. Tombstone, generation và fencing giải quyết race nào?
16. Event-driven invalidation cần idempotency, ordering và replay vì sao?
17. AS timeout nên được phân biệt với active=false như thế nào?
18. Khi nào positive snapshot được phép dùng trong AS outage?
19. JWT offline validation có biết AS vừa revoke token không?
20. Những lựa chọn revocation nào có thể dùng cho JWT?
21. Vì sao revoke access token nhưng giữ refresh token vẫn nguy hiểm?
22. Client-side logout khác server-side revocation ở đâu?
23. DPoP/mTLS giảm replay nhưng không thay revocation như thế nào?
24. Vì sao scope/audience/object authorization vẫn phải kiểm sau introspection?
25. Revocation staleness nên được tính từ mốc nào đến mốc nào?
26. Vì sao cần probe từng pod/region thay vì một request qua load balancer?
27. Request đã authenticate trước revoke có tự bị hủy không?
28. Khi nào cần authorization guard tại transaction commit?
29. Vì sao cache hit ratio cao không chứng minh revocation SLO đạt?
30. Những bằng chứng nào đủ để báo revoke enforcement hoàn tất?

### 40.2. Bài tập: thiết kế revoke enforcement cho orders-api

Giả định:

```text
Authorization Server:
  opaque access token, RFC 7009 revoke, RFC 7662 introspection
  2 regions, primary + read replicas

Resource Server:
  orders-api, Spring Security 6, 8 pods
  audience=https://orders.example.test
  scopes=orders.read, orders.write
  Caffeine L1 positive cache candidate

Security requirements:
  normal read API revoke staleness <= 5 seconds
  refund/admin operations require online grant check at commit
  expired token never accepted
  fail closed when no trusted verification is available

Failure model:
  replica lag up to 3 seconds
  event consumer may restart
  network timeout and rolling deploy possible
```

**Nộp 10 đầu ra:**

1. **State diagram** từ issuance tới active/revoked/expired/inactive.
2. **Threat model** cho bearer replay, lost device, stale cache, refresh-token replay và gateway cache.
3. **Revocation contract** định nghĩa token/grant/session scope, RFC 7009 behavior và AS commit semantics.
4. **Introspection contract** gồm active, issuer, audience, scope, expiry và caller authentication.
5. **Cache design** gồm hard TTL, exp guard, HMAC key, tombstone, fencing và race handling.
6. **Spring Security implementation** dùng trusted OpaqueTokenIntrospector, fail-closed errors và route authorization.
7. **Unit/integration tests** cho inactive, expired, timeout, invalidation, stale loader và request sau revoke.
8. **Distributed probe plan** đo commit→last RS acceptance trên mọi pod/region.
9. **Dashboard/runbook** theo dõi revoke lag, event lag, cache age, AS errors và accepted-after-revoke.
10. **Risk acceptance** cho JWT offline hoặc operation không thể revoke tức thời, có owner và thời hạn.

### 40.3. Tiêu chí PASS

- Revoke request được phân biệt với authoritative state và enforcement.
- Mọi positive cache có hard maximum age, không kéo dài theo access.
- Expiry guard được thực thi trên mỗi request.
- Cache key không gây token confusion và không lộ raw token.
- Invalidation có precedence và chống stale loader resurrection.
- AS timeout/5xx không được biến thành token active/inactive giả.
- Refresh token/grant family được xử lý đúng policy.
- JWT revocation limitations được công bố và có cơ chế bổ sung khi cần.
- Scope, audience, tenant/object và sender-binding vẫn được kiểm.
- Revocation SLO đo end-to-end trên tất cả instance/region.
- Runbook fail closed, có owner và test evidence.

### Ghi nhớ

**Dùng access token sau revocation** là anti-pattern xảy ra khi Client, gateway hoặc Resource Server tiếp tục gửi/chấp nhận token sau khi AS đã thu hồi token hoặc grant vượt quá propagation/cache budget. **RFC 7009 HTTP 200 không chứng minh mọi RS đã ngừng accept**; RS cần introspection theo RFC 7662 hoặc cơ chế trạng thái tương đương. Positive cache phải có **hard TTL không vượt revocation SLO và token exp**, kiểm trên mỗi request; invalidation event cần durable delivery, idempotency, version/fencing và chống late-loader resurrection. **AS timeout khác active=false** và không được dùng để cấp quyền hoặc kéo dài stale principal vô hạn. Revoke access token phải xét refresh-token family; JWT offline vẫn có thể được chấp nhận đến exp nếu không có denylist/online check/event. DPoP/mTLS giảm replay nhưng không thay token-state check. **Đo từ authoritative revoke commit đến lần cuối RS chấp nhận xác thực mới**, trên mọi pod/region và failure mode. Không tối ưu hit ratio bằng cách kéo dài cửa sổ stale; security enforcement là điều kiện trước performance.
