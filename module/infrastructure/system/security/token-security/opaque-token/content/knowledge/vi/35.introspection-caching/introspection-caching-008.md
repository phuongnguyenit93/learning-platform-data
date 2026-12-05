# Rủi ro stale authorization khi cache OAuth 2.0 Token Introspection

> **Chương:** Introspection caching  
> **Bài học:** Rủi ro stale authorization  
> **Bối cảnh:** Spring Security Resource Server (RS) xác minh OAuth 2.0 opaque access token với Authorization Server (AS) bằng RFC 7662 Token Introspection.  
> **Mục tiêu học tập:** Phân biệt kết quả introspection còn trong cache với quyền **còn đúng ở hiện tại**; phân tích token revocation, scope, issuer, audience, tenant, session, ACL và policy drift; lựa chọn TTL theo giới hạn bảo mật; thiết kế cache key, invalidation, quan sát, kiểm thử và xử lý AS outage theo nguyên tắc fail closed.

## 1. Stale authorization là gì?

**Stale authorization** là tình huống Resource Server đưa ra một quyết định cho phép dựa trên thông tin quyền **đã từng đúng**, nhưng tại thời điểm request được xử lý thì quyền ấy **đã không còn đúng**.

Ví dụ:

```text
10:00:00  RS introspect opaque token T -> active=true, scope=orders:write.
10:00:01  RS cache kết quả active=true trong 60 giây.
10:00:10  AS thu hồi token T vì phát hiện bị đánh cắp.
10:00:20  Attacker tiếp tục gửi T đến Orders API.
10:00:20  RS dùng cache cũ -> Authentication thành công.
10:00:21  Nếu các kiểm tra khác cũng cho phép, attacker có thể ghi dữ liệu.
10:01:01  TTL hết, RS hỏi AS lại -> active=false -> từ chối.
```

Tại 10:00:20, cache có thể **chưa hết hạn kỹ thuật**, nhưng kết quả xác thực đã **không còn phản ánh trạng thái thực tế**. Đó là stale authorization.

**Hết TTL** và **thay đổi quyền** không đồng nghĩa xảy ra cùng lúc. TTL chỉ đặt ranh giới thời gian cho việc tái sử dụng kết quả cũ; nó không làm AS hoặc RS nhận biết revoke tức thì.

## 2. Stale authentication và stale authorization khác nhau thế nào?

Có hai lớp dữ liệu dễ nhầm:

| Loại dữ liệu cũ | Ví dụ | Rủi ro |
| --- | --- | --- |
| **Stale authentication/token state** | Cache vẫn tin T active sau khi AS revoke | Người dùng/attacker dùng token đáng lẽ bị từ chối |
| **Stale authorization metadata** | Cache còn `orders:write` nhưng AS đã giảm grant, nếu AS hỗ trợ cập nhật grant động | Token được cấp quyền vượt mức hiện tại |
| **Stale domain authorization** | Chủ tài khoản bị chuyển tenant, đơn hàng đổi owner, ACL thu hồi | Principal hợp lệ truy cập dữ liệu không còn thuộc quyền |
| **Stale policy** | Luật admin/role mapping đổi nhưng cache vẫn chứa quyết định ALLOW từ policy cũ | Hành động bị policy mới cấm vẫn thực hiện |
| **Stale session/device state** | Session/device bị khóa nhưng AS contract chỉ phản ánh sau đồng bộ | Token cũ còn usable trong một thời gian |

**Introspection caching** trực tiếp làm cũ **trạng thái token và metadata mà AS trả**. Nó không phải nguyên nhân duy nhất làm stale authorization: cache quyết định ACL, DB replicas, AS replicas, policy snapshots và queues cũng có thể gây stale.

Điểm thiết kế: phải liệt kê **mọi nguồn dữ liệu có quyền quyết định**, không chỉ TTL của `OpaqueTokenIntrospector`.

## 3. Cơ sở chuẩn: RFC 7662 nói gì về caching?

[RFC 7662 `2.2](https://www.rfc-editor.org/rfc/rfc7662.html#section-2.2) cho phép Resource Server cache introspection response để giảm network traffic và load AS. Tuy nhiên giá phải trả là tính **kịp thời** của dữ liệu dùng trong authorization.

[RFC 7662 `4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) nhấn mạnh:

- TTL ngắn làm RS thường xuyên kiểm lại, giảm stale nhưng tăng QPS tới AS.
- TTL dài giảm tải AS nhưng kéo dài cửa sổ token đã revoke vẫn được dùng tại RS.
- Hệ thống nhạy cảm có thể **tắt cache introspection** để loại bỏ riêng rủi ro stale **do cache RS**; vẫn phải xét độ trễ đồng bộ trạng thái ở AS.
- **Nếu response chứa `exp`, response không được cache quá thời điểm `exp`.** Đây là yêu cầu `MUST NOT`, không phải gợi ý.
- AS có thể trả metadata **khác nhau cho từng protected resource**, nên một kết quả không nhất thiết dùng được cho RS khác.

Không có con số TTL cố định do RFC đặt ra. Ví dụ `5s`, `30s` hay `60s` trong bài chỉ là **giả định để tính toán** và phải được phê duyệt theo mức độ nhạy cảm, tải và SLO thực tế.

## 4. Introspection response và quyết định truy cập không phải một thứ

Ví dụ AS trả:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "active": true,
  "sub": "orders-user-42",
  "scope": "orders:read orders:write",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://auth.example.com",
  "exp": 1893492900
}
```

Dữ liệu AS xác nhận là **các facts về token tại thời điểm introspection**. Một request vẫn cần:

```text
AS active/token claims được chấp nhận
  AND issuer được tin cậy
  AND audience đúng Orders API
  AND scope đủ cho HTTP operation
  AND tenant đúng
  AND owner/ACL của order cho phép
  AND business policy hiện tại cho phép
  AND DPoP/mTLS proof đúng nếu token sender-constrained
  => mới ALLOW request
```

Cache introspection không được biến thành **cache `allow=true` cho tất cả hành động**. Một token có `orders:read` không vì cached principal active mà được `orders:write`. Một token của Alice không được đọc order của Bob dù entry vẫn còn TTL.

**Dữ liệu đã xác thực** là input cho authorization; **không phải lệnh cho phép**.

## 5. Sơ đồ các nơi có thể tạo stale

```mermaid
flowchart TD
    C[Client gửi Bearer T] --> RS[Resource Server]
    RS --> L1[L1 cache trong instance]
    L1 -->|miss| L2[L2 shared cache]
    L2 -->|miss| ASI[AS introspection endpoint]
    ASI --> ASR[AS token store / replicas]
    ASR -->|Token state| ASI
    ASI -->|active scope aud sub| L2
    L2 --> L1
    L1 --> V[Spring Security principal + authorities]
    V --> P[Current policy checks]
    P --> ACL[Owner tenant ACL]
    ACL --> DB[Domain DB / replica]
    DB --> OUT[Authorized operation]
    REVOKE[Revoke / role change / transfer] -.-> ASR
    REVOKE -.-> P
    REVOKE -.-> DB
```

Một số điểm quan trọng:

- **L1 cache:** nhanh, nhưng mỗi pod có entry và TTL khác nhau.
- **L2 cache:** giảm gọi AS nhưng có thể thêm TTL/phần stale khác.
- **AS replicas:** có thể chưa thấy revoke; RS nhận `active:true` dù không cache.
- **Policy/ACL cache:** có thể vẫn cho phép user đã mất quyền.
- **DB replica:** thay đổi owner/tenant có thể chưa replicate.
- **Event invalidation:** có thể đến chậm, trùng hoặc mất.

Sự đúng đắn của **một cache** không chứng minh toàn bộ authorization path đã đúng thời gian.

## 6. Timeline thu hồi token: stale window phát sinh ra sao?

```mermaid
sequenceDiagram
    autonumber
    participant Attacker
    participant RS as Orders Resource Server
    participant Cache as Positive cache
    participant AS as Authorization Server

    Attacker->>RS: Bearer T (trước revoke)
    RS->>AS: Introspect T
    AS-->>RS: active=true, scope=orders:write
    RS->>Cache: Save entry, TTL 30s
    AS->>AS: Revoke T tại t=12s
    Attacker->>RS: Bearer T tại t=20s
    RS->>Cache: Lookup T
    Cache-->>RS: Còn hạn: active=true
    RS-->>Attacker: Có thể ALLOW nếu các lớp quyền khác cho phép
    Note over RS,AS: T đã bị revoke nhưng RS vẫn dùng snapshot cũ
    Attacker->>RS: Bearer T sau t=30s
    RS->>AS: Introspect lại
    AS-->>RS: active=false
    RS-->>Attacker: DENY
```

Nếu revoke ở `t=12s`, entry hết TTL ở `t=30s`, thì cửa sổ stale có thể dài **18 giây** trong mô hình này.

**Chú ý:** `18s` không phải thời gian revoke “chắc chắn luôn mất”. Nếu AS replica còn stale, có thể trả active lại sau TTL và RS cache một snapshot cũ mới. Nếu event invalidation đáng tin làm xóa entry sớm, cửa sổ có thể ngắn hơn.

## 7. Mô hình toán học cho cửa sổ stale

Giả sử:

- `t_fetch`: lúc RS lưu kết quả AS active.
- `t_revoke`: lúc token bị thu hồi về mặt nghiệp vụ.
- `TTL`: thời gian sống tối đa tính từ fetch.
- `t_expire = t_fetch + TTL`.
- AS đã nhìn thấy revoke ngay khi RS hỏi lại.

Khi `t_fetch < t_revoke < t_expire`:

\[
\text{stale window} \approx t_{\text{expire}}-t_{\text{revoke}}
\]

Trong mô hình lý tưởng đó, stale window ≤ TTL. Nếu cache vừa được làm mới trước revoke, nó có thể gần bằng TTL.

Nếu AS đồng bộ revoke trễ tối đa `Δ_AS`, một cách ước lượng **có điều kiện**:

\[
\text{worst-case visibility lag} \lesssim \Delta_{\mathrm{AS}} + TTL_{\mathrm{effective}}
\]

Điều kiện để dùng ước lượng này: độ trễ AS **được chặn trên**, cache không gia hạn TTL khi đọc, không có negative/positive indefinite fallback, và mọi lần fetch sau khi AS đã đồng bộ đều trả inactive. Nếu không có những điều kiện đó, **không thể hứa một giới hạn cố định chỉ từ TTL**.

Nếu có nhiều lớp cache, phải tính đường dữ liệu thực tế; không mặc định lag chỉ bằng TTL của L1.

## 8. SLO: đặt câu hỏi “mất quyền trong bao lâu?”

Một hệ thống có thể đặt **revocation visibility SLO** như sau (ví dụ giả định):

| Hành động | Mức rủi ro | Mục tiêu cập nhật quyền |
| --- | --- | --- |
| Xem dữ liệu công khai đã được phép | Thấp | Có thể chấp nhận TTL ngắn |
| Xem hồ sơ có PII | Cao hơn | TTL rất ngắn hoặc fresh introspection |
| Đổi quyền người dùng | Cao | Xác nhận policy/ACL tại thời điểm ghi |
| Chuyển tiền, xóa dữ liệu, cấp API key | Rất cao | Không dựa riêng vào cached positive state |
| Logout một thiết bị | Vừa đến cao tùy threat model | Có giới hạn revoke-to-deny rõ |
| Thu hồi credential nghi ngờ bị đánh cắp | Cao | Cần đường invalidation/kill switch nhanh |

Không có một SLO toàn cầu. Một định nghĩa đủ đo được:

> “Từ khi AS xác nhận revoke một access token, trong điều kiện mạng/cluster đã xác định, 99,9% request dùng token đó bị từ chối trong ≤ X giây và tất cả request sau ngưỡng cứng Y giây phải bị từ chối.”

Đây là **mẫu đặc tả**, không phải số liệu cam kết. Cần phân biệt phần **phần trăm đo được** với **giới hạn tối đa** và xác định hành vi với request đã chạy trước revoke.

## 9. TTL không thể chọn chỉ dựa trên hiệu năng

Một công thức thiết kế minh họa:

\[
TTL_{\mathrm{effective}} = \max\left(0,\ \min\left(
TTL_{\mathrm{config}},
TTL_{\mathrm{remaining\ token}},
B_{\mathrm{revocation}},
B_{\mathrm{policy}}
\right)\right)
\]

Trong đó:

- `TTL_config`: thời gian cache tối đa do RS đặt.
- `TTL_remaining token`: `exp - now - safetyMargin` khi AS có trả `exp`.
- `B_revocation`: ngân sách stale dành cho cache RS, **không nhất thiết bằng toàn bộ SLO** nếu AS có replication lag.
- `B_policy`: thời gian metadata/policy snapshot được phép cũ.
- `safetyMargin`: biên để xử lý clock skew và propagation.

**Các ràng buộc phải được kiểm tra khi insert và khi đọc.** Đặt TTL 60s nhưng token `exp` sau 8s thì **không thể cache 60s**.

Nếu thiếu `exp`, không tự coi token “vĩnh viễn”: dùng positive TTL ngắn/được duyệt hoặc từ chối cache với token profile yêu cầu expiry.

## 10. Ví dụ chọn TTL theo nhiều ngân sách

Tại `12:00:00`, RS nhận `active:true`:

```text
Config TTL:               40s
Token exp còn lại:        18s
Safety margin:             2s
Revocation cache budget:  10s
Policy freshness budget:   5s

Effective TTL = min(40, 18-2, 10, 5) = 5s
```

Nếu policy cho phép 5s cache, entry hết hạn tại `12:00:05`. Nếu token chỉ còn 3s nữa hết hạn:

```text
Config TTL: 40s
Remaining exp: 3s
Safety margin: 2s
Revocation budget: 10s
Policy budget: 5s

Effective TTL = min(40, 1, 10, 5) = 1s
```

Nếu `exp` đã qua hoặc thời gian còn lại nhỏ hơn safety margin, hiệu lực cache phải là **0** hoặc token bị từ chối tùy contract.

Biên safety không thể tự sửa một AS đồng bộ revoke quá chậm; nó chỉ xử lý sai lệch thời gian và budget kỹ thuật.

## 11. `exp` là giới hạn cứng theo RFC 7662

Một phản ví dụ:

```json
{
  "active": true,
  "scope": "orders:read",
  "exp": 1893492900
}
```

Nếu token hết hạn ở `exp`, cache không được tiếp tục trả kết quả active sau timestamp đó, **kể cả khi custom TTL chưa hết**.

[RFC 7662 `4](https://www.rfc-editor.org/rfc/rfc7662.html#section-4) có yêu cầu `MUST NOT` về việc cache quá `exp` được trả trong introspection response.

Kiểm thử cần có:

- `exp = now + 1s`, config TTL 30s → không trả cache sau 1s.
- `exp = now` hoặc quá khứ → không cấp Authentication từ entry cached.
- `exp` sai kiểu/số quá lớn → kiểm theo schema và fail closed khi policy cần.
- `exp` không có → policy về missing expiration phải được quyết định explicit.
- Nếu AS trả `exp` dạng numeric timestamp, code chuyển đổi phải dùng **giây Unix**, không nhầm milliseconds.
- Nếu thư viện đã chuyển attribute thành `Instant`, code đọc theo kiểu của thư viện/version thay vì ép `Long` tùy tiện.

**Không reset `expiresAt` chỉ vì cache hit**. Đó là một trong những lỗi có thể khiến revoked token tiếp tục usable nhiều giờ.

## 12. “Cache còn hạn” không có nghĩa “token còn hiệu lực”

Một entry có thể chứa:

```text
cacheEntry:
  fetchedAt: 12:00:00
  localExpiresAt: 12:00:30
  activeAtFetch: true
  scope: orders:write
  subject: alice
```

Tại `12:00:20`, local TTL chưa hết. Nhưng AS có thể đã revoke token lúc `12:00:05`. Cache không biết sự kiện đó trừ khi:

- RS hỏi AS lại.
- AS đẩy một invalidation event đáng tin.
- RS kiểm một revocation/version fence được cập nhật.
- Một nguồn policy khác từ chối hành động dù token cache còn active.

Do đó `cacheHit` chỉ nói “entry còn trong budget reuse”, **không chứng minh authorization đang fresh**.

Các metrics cần phân biệt `cache_hit` với `authorization_freshness`; không báo hit rate cao như một bằng chứng bảo mật.

## 13. Các lớp stale khác nhau: scope, role, session và revoke

| Thay đổi | AS có thể làm gì? | Cache có thể còn giữ gì? |
| --- | --- | --- |
| Revoke access token | Trả `active:false` sau khi có hiệu lực | `active:true` |
| Logout/grant revoke | Có thể làm access token inactive theo contract | Principal từ grant cũ |
| Giảm scope | Có thể revoke/reissue, hoặc trả scope projection mới nếu AS hỗ trợ | `SCOPE_orders:write` cũ |
| Khóa tài khoản | Có thể thu hồi grants/tokens; không tự động theo mọi AS | `sub` và quyền cũ |
| Thu hồi role | Có thể phản ánh qua AS claim mapping hoặc app policy | `ROLE_ADMIN` cũ |
| Chuyển tenant | AS/identity store cập nhật context | `tenant_id` cũ |
| Đổi owner order | Domain DB/ACL cập nhật | Quyết định “Alice là owner” ở cache riêng |
| Đổi policy server | Chính sách yêu cầu thêm điều kiện | Quyết định ALLOW từ policy cũ |

**Quan trọng:** Trong nhiều mô hình OAuth, scopes là quyền **được cố định khi cấp token**. Thay đổi vai trò người dùng **không nhất thiết thay scope của token đã phát**. Nếu yêu cầu thu hồi hiệu lực ngay, cần **revoke/rotate token hoặc AS contract phản ánh entitlement động** — không thể mong cache hết hạn sẽ tự làm thay scope của một token vẫn hợp lệ ở AS.

## 14. Stale scope sau khi quyền ghi bị thu hồi

Kịch bản phụ thuộc vào AS có **dynamic scope projection** hoặc revoke grants:

```text
T0: AS introspection(T) -> active=true, scope=orders:read orders:write.
T1: Admin rút quyền ghi của Alice.
T2: AS policy trả scope=orders:read (hoặc active=false).
T3: RS vẫn dùng cached SCOPE_orders:write từ T0.
T4: Alice POST /api/orders -> có thể vượt quyền nếu không có guard khác.
```

Cần trả lời bằng test:

1. AS có thực sự thay response khi quyền đổi không?
2. Nếu AS vẫn giữ scope cũ, quyền chỉ có thể thu hồi bằng revoke/reissue hay local policy?
3. RS cache object `OAuth2AuthenticatedPrincipal` hay precomputed `Authentication` có authorities cũ?
4. Có permission service khác kiểm quyền viết hiện tại không?
5. TTL và invalidation budget cho `orders:write` là bao nhiêu?
6. Có side effect nào diễn ra trước khi authorization refresh không?

**Không kết luận “cache stale” nếu hệ thống ngay cả khi không cache vẫn chấp nhận scope cũ**; đó có thể là token lifecycle/AS policy issue.

## 15. Khóa user hoặc logout không tự chứng minh access token đã bị thu hồi

Một hệ thống có thể thực hiện:

```text
User clicks Logout.
BFF invalidates browser session.
OAuth client revokes refresh token.
Access token T vẫn có exp cách đó 10 phút.
```

Không phải mọi AS tự thu hồi tất cả access tokens khi refresh token bị revoke. [RFC 7009](https://www.rfc-editor.org/rfc/rfc7009.html) nêu các lưu ý về quan hệ revocation và token types.

Cần phân biệt:

- **BFF session expired:** browser session không còn dùng được, nhưng bearer token T có thể vẫn active.
- **Refresh token revoked:** không cho client lấy token mới; access token cũ có thể vẫn usable theo AS policy.
- **Access token T revoked:** AS có thể trả `active:false`.
- **RS cache T active:** dù AS đã revoke T, RS có thể chưa nhìn thấy trong TTL.

Muốn mục tiêu “logout thiết bị có tác dụng trong 5s”, test phải xác định **đúng token/phiên nào bị thu hồi ở AS**, rồi đo request của RS đến khi bị từ chối. Không chỉ kiểm UI đã về trang đăng nhập.

## 16. Tenant chuyển nhóm: principal cũ có thể thành sai ngữ cảnh

Giả sử Alice được chuyển từ `tenant-A` sang `tenant-B`. Introspection cache của Orders:

```json
{
  "sub": "alice-orders",
  "tenant_id": "tenant-A",
  "scope": "orders:read"
}
```

Nếu app dùng `tenant_id` trong cached principal làm nguồn tenant duy nhất, Alice có thể tiếp tục xem dữ liệu tenant A trong stale window.

Các cách phòng vệ phụ thuộc kiến trúc:

- AS thu hồi token và cấp token theo tenant mới.
- Cache invalidation theo subject/tenant/grant hoặc version.
- Authorization service/DB kiểm **membership hiện tại** trên thao tác nhạy cảm.
- Policy tách token tenant-scoped, không cho một token global đi qua mọi tenant.
- Không chấp nhận client tự gửi `X-Tenant-Id` rồi ghi đè tenant trong principal.

Test cần có **cross-tenant deny** ngay cả khi token `active:true`. Nếu membership cache khác introspection cache, phải đo cả hai.

## 17. Domain ACL/owner có thể đổi giữa hai request

Trong Orders:

```text
T0: Alice owns order A-101.
T1: Alice introspects token T; scope=orders:read.
T2: Order A-101 transferred to Bob.
T3: Alice GET /api/orders/A-101 using T.
```

Cached token scope vẫn có thể đúng; **điều thay đổi là quyền sở hữu order**, không phải token state.

Nếu service chỉ kiểm `hasAuthority("SCOPE_orders:read")` rồi đọc order theo ID, đó là **BOLA/IDOR** ngay cả khi introspect mỗi request. Biện pháp:

```sql
SELECT id, tenant_id, owner_subject, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :trusted_tenant
  AND owner_subject = :trusted_subject;
```

Nếu hệ thống cache kết quả owner/ACL, cache đó cũng cần invalidation/freshness policy. Không coi “opaque token luôn introspect online” là giải pháp đầy đủ cho stale owner.

## 18. Chính sách thay đổi nhưng cache quyết định ALLOW vẫn giữ

Một cache khác nguy hiểm hơn là cache **quyết định authorization**:

```text
authorizationDecisionCache[
    subject=alice,
    action=delete,
    resource=order-A-101
] = ALLOW
```

Nếu policy mới yêu cầu approval hoặc quyền `orders:delete` bị thu hồi, quyết định cũ phải không được tái sử dụng thiếu context.

Cache quyết định cần ràng buộc tối thiểu:

- Identity/subject đúng issuer và tenant.
- Resource ID, action, attributes liên quan và owner version.
- Policy version hoặc authorization epoch.
- Thời hạn ngắn và invalidation khi policy/ACL đổi.
- Không dùng kết quả ALLOW cho một action/resource khác.
- Không cache “ALLOW any order” từ một lần kiểm order cụ thể.

**Cách an toàn hơn** cho hành động nhạy cảm thường là cache **metadata token tối thiểu**, rồi tính quyền đối tượng từ trạng thái hiện tại.

## 19. Audience/issuer drift cũng có thể gây token substitution

[RFC 9700](https://www.rfc-editor.org/rfc/rfc9700.html) khuyến nghị audience restriction và yêu cầu RS từ chối token không dành cho nó.

Một AS có thể trả metadata khác nhau cho Orders và Billing. Nếu cache chỉ có key là raw token, Billing RS có thể lấy kết quả vốn được AS trả **cho Orders RS caller**, dù projection/scope/audience khác.

Ví dụ:

```text
Orders caller introspects T:
  active=true, aud=Orders, scope=orders:read.

Billing caller introspects T:
  active=false or different projection.

Wrong shared cache:
  key=T -> Orders principal.
Billing RS hits cache -> may bypass AS caller-specific policy.
```

Đây là **cross-resource trust violation**. Không đủ chỉ nói “token T duy nhất”. Cache phải phân biệt issuer, RS caller, audience policy, tenant và những trust contexts ảnh hưởng response.

Một AS bị lỗi cũng không phải lý do cho RS thử token với các issuers không liên quan; điều đó có thể làm lộ bearer token.

## 20. Cache key: đừng dùng raw token hoặc token fingerprint đơn lẻ

Một cache key an toàn hơn về cấu trúc:

```text
namespace:
  issuer_id
  resource_server_client_id
  expected_audience
  trusted_tenant_context
  policy_version
  token_confirmation_context_if_relevant

token_index:
  HMAC-SHA256(K_cache, raw_access_token)
```

Tính key có thể biểu diễn:

```text
cacheKey =
  namespace + "|" + HMAC(K_cache, raw_token)
```

**HMAC key phải được giữ bí mật và rotate có kiểm soát.** Đừng dùng raw access token làm key trong Redis/logs, hoặc đưa hash cố định vào metrics vì nguy cơ liên kết các request và lộ credential material.

Hai nguyên tắc:

1. Các trường namespace đến từ **configuration/trust context**, không phải `?tenant=...` hoặc `X-Issuer` do client tự khai.
2. Cache hit không được tự động coi sender binding đã được kiểm. Với DPoP/mTLS, proof/cert **phải kiểm cho request hiện tại** kể cả metadata token cached.

Nếu AS response hoàn toàn không phụ thuộc tenant, có thể không cần tenant trong key; nhưng quyết định đó phải được chứng minh bằng AS contract và isolation tests.

## 21. Cache nội dung gì để không mang dữ liệu cũ không cần thiết?

Các lựa chọn:

| Cache value | Lợi ích | Rủi ro/điều kiện |
| --- | --- | --- |
| Toàn bộ JSON response | Dễ triển khai | Có thể lưu PII/claims không cần, parser/version drift |
| `OAuth2AuthenticatedPrincipal` | Gắn trực tiếp với Spring | Authorities/tenant có thể stale, serialization không phải contract public |
| Metadata đã chuẩn hóa và tối thiểu | Giảm lộ dữ liệu, dễ kiểm policy | Cần mapping đúng, migration khi schema đổi |
| Boolean `active` | Nhỏ | Không đủ scope/audience/subject cho authorization |
| Quyết định `ALLOW` | Nhanh nhất | Dễ thành BOLA khi action/resource/policy đổi |
| `active:false` negative entry | Giảm lũ token rác | Có thể từ chối token trở nên active sau đó |

**Không cache toàn bộ `Authentication` với credentials raw token** nếu không có nhu cầu thật, threat model, encryption/retention và kiểm soát truy cập phù hợp.

Khi scope/role được tính từ response, version hóa mapping: code mapper mới không nên dùng authority set cũ được tạo theo policy trước nếu điều đó tăng quyền.

## 22. Expire-after-write vs expire-after-access

Phân biệt hai kiểu TTL trong Caffeine/Redis-style cache design:

- **Expire-after-write:** entry hết hạn theo thời gian từ khi được tạo/làm mới thực.
- **Expire-after-access:** mỗi lần đọc có thể gia hạn hạn sống.

Với introspection positive cache:

```text
T0: AS active=true; write cache with 30s.
T0+25s: client uses token; cache hit.
T0+50s: client uses token; cache hit.
T0+500s: client continues activity.
```

Nếu TTL bị **gia hạn sau mỗi read**, token có thể không được introspect lại miễn là attacker gửi requests đều đặn. Đây là lỗi nghiêm trọng nếu policy cần revoke-to-deny bounded.

Nên dùng **absolute expiry từ lúc xác minh thành công**, không gia hạn bằng cache hit. Nếu muốn refresh, phải thực hiện **introspection mới thành công**; chỉ khi đó mới có thể đặt fetchedAt mới theo contract.

**Test bắt buộc:** nhiều cache hits liên tiếp không kéo dài token beyond configured TTL hoặc `exp`.

## 23. Clock skew, time source và kiểm tra hạn khi đọc

Trong một JVM, tính thời gian elapsed nên dùng đồng hồ đơn điệu hoặc library scheduler phù hợp. Nhưng metadata `exp` là **epoch seconds**, dựa wall clock.

Cần tách:

- **TTL theo duration**: dùng monotonic elapsed time để chống clock wall-time nhảy.
- **`exp` theo absolute timestamp**: cần wall clock đủ đồng bộ và safety margin.
- **Distributed cache**: entry có absolute expiration và TTL server-side; tránh mỗi node giải thích khác.
- **Restored cache**: không reset TTL từ đầu chỉ vì process restart.
- **Clock drift**: chọn safety margin/hard validation theo threat model.

Một cache entry cần chứa `validatedAt` và `notAfter` (theo contract) hoặc lưu absolute deadline phù hợp. Khi đọc, kiểm entry còn hạn và token `exp`, không chỉ dựa background eviction.

Nếu clock nhảy ngược hoặc Redis restore làm một entry trông còn rất dài, phải có giới hạn cứng/validation tránh hồi sinh quyền cũ.

## 24. Stale-while-revalidate: nhanh nhưng có thể mở cửa sổ lạm quyền

Mẫu `stale-while-revalidate` dùng phổ biến trong cache dữ liệu:

```text
Entry hết TTL.
Trả bản cũ ngay cho request.
Đồng thời hỏi AS ở background.
Lần sau dùng bản mới.
```

Đối với **authorization**, đó là lựa chọn rủi ro: request hiện tại có thể được cấp quyền dựa trên token đã revoke.

Không tự dùng SWR cho `active:true` chỉ vì HTTP response caching/Redis library hỗ trợ. Nếu tổ chức phê duyệt cơ chế grace:

- Định nghĩa **giới hạn stale tuyệt đối**, không gia hạn liên tục.
- Xác định endpoint/action được phép; rất nhạy cảm thường không nên dùng.
- Buộc cached entry vốn đã được AS xác minh đúng issuer/RS/tenant.
- Không dùng AS timeout để kéo dài grace nhiều lần.
- Đo/alert stale-serving count và revoke-to-deny lag.
- Khi thiếu bằng chứng mới, mặc định **fail closed**.

Một phương án đơn giản, dễ chứng minh hơn: **cache trong TTL ngắn, hết hạn thì hỏi AS đồng bộ hoặc từ chối**.

## 25. Stale-if-error và “last known good” là quyết định bảo mật

Khi AS lỗi 503/timeout:

```text
Cache:
  lastSuccessAt = 12:00
  expiresAt = 12:00:10

AS outage:
  now = 12:00:12
```

Nếu RS trả principal từ entry đã hết hạn vì “last known good”, nó đang **chấp nhận stale authorization ngoài budget**.

Bảng quyết định:

| Tình huống | Có thể reuse principal? |
| --- | --- |
| AS timeout nhưng cache **còn TTL** và policy cho phép | Có thể, vẫn kiểm authorization |
| AS timeout, cache expired | **Không** trong policy fail closed mặc định |
| AS HTTP 401 do RS secret sai | Không tự dùng cache expired làm sửa lỗi cấu hình |
| AS trả `active:false` mới | Không dùng positive cache cũ để override |
| TLS trust lỗi | Không bỏ xác minh TLS và không tự kéo dài cache |
| Circuit breaker OPEN | Không tạo Authentication mới nếu thiếu cache hợp lệ |
| Protected action rất nhạy cảm | Có thể yêu cầu fresh introspection, không dùng cached positive |

**Điểm chính:** một phản hồi lỗi của AS không phải xác nhận token còn active. Availability được quản lý bằng timeout, redundancy, rate limiting và policy rõ, không bằng “accept any token”.

## 26. Negative caching: stale deny cũng có tác hại

Không chỉ `active:true` cũ gây stale. Một cache `active:false` cũng có thể làm một token hợp lệ bị chặn:

```text
T0: Token T vừa phát hành nhưng replica AS chưa thấy -> active=false.
T0: RS negative-cache T trong 60s.
T0+2s: Replica AS cập nhật; T active=true.
T0+10s: RS vẫn trả cached inactive.
```

Một trường hợp khác là token có `nbf` trong tương lai: nó chưa được dùng tại thời điểm T0 nhưng có thể hợp lệ ở T0+Δ.

Cần policy:

- Negative cache TTL ngắn hoặc không cache khi token có thể chuyển inactive→active.
- Partition theo issuer, RS caller, tenant.
- Không coi `active:false` là “token vĩnh viễn bị revoke”.
- Không lưu reason/phần metadata riêng tư của inactive token nếu AS không cung cấp.
- Không retry mọi negative result đến mức AS overload.
- Đo `false_negative_duration`/user impact riêng với stale-positive security risk.

**Negative cache không cấp quyền**, nên profile rủi ro khác positive cache, nhưng vẫn cần thiết kế đúng availability và user experience.

## 27. AS replication lag: hết cache vẫn có thể stale

Giả sử AS nhiều replicas:

```text
AS-primary: token T revoked at 10:00:00.
AS-replica-B: chưa nhận revoke tới 10:00:08.
RS cache expires at 10:00:03.
RS re-introspects T via replica B at 10:00:04.
Replica B returns active=true.
RS caches a new positive entry for another 30s.
```

Kết quả có thể tiếp tục stale cho tới `10:00:34` dù RS làm đúng TTL 30s.

Để giới hạn:

- AS cho các lần revoke/verification có consistency contract rõ.
- Endpoint introspection ưu tiên nguồn authoritative khi cần.
- Replication lag có metrics/alert.
- Có monotonic revocation fence/token version nếu kiến trúc hỗ trợ.
- TTL RS tính cả ngân sách lag AS.
- High-risk APIs có thể gọi authoritative AS hoặc đường kiểm mới hơn.

**Không khẳng định “TTL=5s thì revoke thấy sau ≤5s”** nếu AS replica có thể cũ hơn 5 giây.

## 28. L1/L2 cache và nhiều RS replicas

Một thiết kế:

```text
Client
  -> RS-Pod-1 -> local L1 cache
  -> Redis L2 cache
  -> AS

Client
  -> RS-Pod-2 -> local L1 cache
  -> Redis L2 cache
  -> AS
```

Các vấn đề:

- L1 và L2 có thể tạo hai mức stale nếu logic TTL bị **reset theo thời điểm đi qua mỗi lớp**.
- Pod 1 nhận invalidation, Pod 2 mất event.
- Redis key đổi theo policy nhưng Pod vẫn giữ old L1.
- Redis failover/restore mang lại entries đã purge.
- Không đồng bộ AS tenant/issuer namespace giữa các app versions.
- Một request có thể hit L1 dù Redis L2 đã delete.

**Quy tắc chống kéo dài TTL qua các lớp:** lưu **absolute notAfter của xác minh ban đầu** trong cache entry; khi L2 đưa lên L1, L1 chỉ cache tới hạn còn lại, không tự cấp thêm 30s.

Test nhiều pods với **cùng token, thời điểm fetch khác nhau**; việc test một JVM không đủ chứng minh revoked token được xóa khỏi mọi replicas.

## 29. Revocation events có thể giảm stale nhưng không phải phép màu

Một kiến trúc có thể phát sự kiện:

```json
{
  "event_type": "access_token_revoked",
  "issuer_id": "auth-prod",
  "token_ref": "<privacy-safe-revocation-reference>",
  "grant_ref": "grant-7c2",
  "sequence": 7842,
  "occurred_at": "2030-01-01T12:00:00Z"
}
```

Đây là **schema ứng dụng minh họa**, không phải wire format bắt buộc RFC 7009/7662.

Đường sự kiện:

```mermaid
sequenceDiagram
    autonumber
    participant AS as Authorization Server
    participant Bus as Durable Event Bus
    participant RS1 as RS pod 1
    participant RS2 as RS pod 2

    AS->>AS: Commit revocation T
    AS->>Bus: Publish revoke(T, seq)
    Bus-->>RS1: Deliver event
    RS1->>RS1: Evict + write revoke fence
    Bus-->>RS2: Deliver event delayed
    Note over RS2: L1 entry có thể vẫn active
    Bus-->>RS2: Deliver event
    RS2->>RS2: Evict + fence
```

Cần kiểm:

- AS commit revocation trước khi coi event là authoritative.
- Event bus có at-least-once/ordering/replay policy rõ.
- Mỗi RS replica nhận được hoặc có checkpoint/refresh.
- L1 và L2 đều invalidated.
- Event duplicates xử lý idempotent.
- Event cũ không ghi đè version mới.
- Event mất/delay được đo, không lặng lẽ hứa “immediate”.

**Một invalidation message không đáng tin** có thể bị attacker dùng để DoS; xác thực publisher, bảo vệ bus và hạn chế payload nhạy cảm.

## 30. Race condition: delete cache rồi response cũ ghi lại

Đây là lỗi tinh vi, thường bị bỏ sót trong test đơn luồng:

```text
T0  RS starts introspect T with AS replica; response active=true pending.
T1  AS revokes T; emits invalidate(T).
T2  RS receives event, deletes cache[T].
T3  Old in-flight response from T0 arrives active=true.
T4  RS writes cache[T] = active=true, expires in 30s.
```

Dù hệ thống có revocation event, T vẫn bị **hồi sinh trong cache**.

Biện pháp thiết kế:

- Lưu **revocation tombstone/fence** có version/epoch đủ dài.
- Kiểm fence **ngay trước khi insert** positive response.
- Dùng sequence/version monotonic để response cũ không vượt event mới.
- Nếu AS không cung cấp version tương ứng, có thể dùng local inflight start time/event arrival fence và chính sách revalidation; phải chứng minh tính đúng với clocks/ordering.
- Không xóa tombstone trước khi mọi response in-flight cũ không thể tái nhập.
- Với distributed cache, check-and-set/fence nên atomic (ví dụ transaction/script phù hợp), tránh race giữa kiểm và put.

**Chỉ gọi `cache.invalidate(T)` không đủ bảo đảm revoked token không được cache lại.**

## 31. Tombstone, authorization epoch và version fence

Một thiết kế khái niệm:

```text
Token T:
  cacheEntry.version = 27
  active = true

Revocation event:
  revokedTokenVersion = 28
  tombstone(T) = 28

Any delayed response:
  response.version <= tombstone(T)
  => reject cache write and authenticated use
```

Nếu AS/RS dùng **authorization epoch** theo subject/grant:

```text
user.authorizationEpoch = 84
cachedPrincipal.authorizationEpoch = 83
=> cache entry stale, do not authorize
```

Những fields này **không phải chuẩn bắt buộc RFC 7662**; là protocol mở rộng/trust metadata và hệ thống versioning do kiến trúc triển khai.

Để dùng được:

1. Xác định nguồn authoritative, version monotonic và scope áp dụng (token, grant, subject, tenant).
2. Kết hợp CAS/check-and-set khi cập nhật caches.
3. Hỗ trợ event trùng, lộn thứ tự, retry và network partition.
4. Tránh AS trả version cũ do replica lag mà RS lại nhận.
5. Không cho client tự điền epoch.
6. Test concurrent revoke và introspection inflight.

Nếu không thể bảo đảm các điều kiện này, chọn TTL ngắn/fresh introspection thay vì tự nhận “near-zero stale”.

## 32. Thu hồi hàng loạt theo grant, device, user và client

Không phải tất cả sự kiện đều có danh sách raw token IDs:

```text
Logout one device.
Terminate a session.
Disable a user.
Revoke all grants for a client.
Remove user from tenant-A.
Compromise of introspection RS credential.
```

Một cache chỉ indexed theo token fingerprint rất khó xóa **mọi token thuộc user/grant** nếu không có reverse index. Có thể thiết kế:

- Reverse index `grant_id → token refs` có TTL/retention có kiểm soát.
- Subject/client/tenant authorization epoch để làm entries cũ không hợp lệ.
- Token family invalidation cho rotation/replay incidents.
- “Emergency denylist” do security team kiểm soát, có expiry và audit.
- Không lưu raw token vào reverse index hoặc event bus.

Nhưng cần phân biệt **thu hồi refresh token** không chắc làm access token hiện tại inactive theo mọi AS profile. Một event `refresh_token_rotated` cũng không tự đồng nghĩa mọi access token cùng family đều invalid.

Test phải bám vào **semantics thật của AS**, tránh tự assume lifecycle.

## 33. Snapshot/backup/restore có thể làm hồi sinh cached quyền cũ

Một sự cố:

```text
12:00  Cache entry T active.
12:01  AS revokes T; cache invalidates.
12:03  Redis restored from 11:59 snapshot.
12:04  Restored cache contains T active and TTL reset unexpectedly.
```

Nếu restore không giữ absolute expiry/tombstones, token bị revoke có thể lại được dùng.

Các biện pháp:

- Cache keys/entries chứa absolute notAfter, không chỉ relative TTL mới từ restore.
- Epoch/tombstone state không được rollback xuống version cũ.
- Không khôi phục positive cache snapshot quá cũ vào production nếu không có reconcile.
- Sau disaster recovery, **flush các cache authentication** khi không chứng minh được freshness.
- Test rolling deploy, Redis failover, backup restore, service restart và network partition.
- Khi AS data store restore, đảm bảo revocation records được phục hồi đúng, không “resurrect” tokens.

**Khả năng phục hồi dữ liệu (durability) không luôn là mục tiêu của authentication cache**; bỏ cache và introspect lại có thể an toàn hơn khôi phục quyền cũ.

## 34. Sender-constrained token: cache metadata không được cache bằng chứng sở hữu

Một token được ràng buộc người trình bằng DPoP hoặc mTLS có thể trả metadata `cnf` qua introspection.

```json
{
  "active": true,
  "sub": "orders-user-42",
  "aud": ["https://api.example.com/orders"],
  "cnf": {"jkt": "<public-key-thumbprint>"}
}
```

Cache `active:true` cùng `cnf.jkt` **không cho phép bỏ kiểm DPoP proof trên request mới**:

- Proof phải đúng signature và public key.
- `htm`, `htu`, `ath` phải khớp method/URL/access token hiện tại.
- `jti`, freshness/nonce và replay protection theo RFC 9449.
- Với mTLS-bound token, cert hiện tại phải khớp `cnf.x5t#S256` theo RFC 8705.

Nếu attacker có token T nhưng không có private key, cache hit không được làm RS bỏ sender proof. **Không cache quyết định “proof hợp lệ cho mọi request tương lai”.**

## 35. Chính sách khác nhau cho endpoint nhạy cảm

Một lựa chọn:

| Endpoint | Introspection/cache policy |
| --- | --- |
| `GET /api/catalog` | Có thể cache positive theo budget thấp-risk |
| `GET /api/orders/{id}` | TTL ngắn, luôn kiểm owner/tenant |
| `GET /api/payments` | TTL rất ngắn/fresh tùy dữ liệu |
| `POST /api/payments/transfer` | Fresh authorization, transaction policy mạnh |
| `DELETE /api/users/{id}` | Fresh entitlement/approval/ACL, không dựa duy nhất token cache |
| `POST /api/admin/grants` | Bảo vệ nâng cao, verify current role/policy epoch |
| `POST /api/logout` | Thu hồi token/grant thực ở AS; đo visibility lag |

Mục tiêu là **không áp một positive TTL dài cho mọi resource**. Với hành động “xóa hết”, stale 30s có thể quá dài ngay cả khi read-only catalog chấp nhận được.

Lưu ý kỹ thuật: một `OpaqueTokenIntrospector` singleton được dùng trong authentication **trước khi** controller authorization; nó không tự biết tất cả business risks. Muốn policy khác nhau theo route phải có thiết kế rõ ở `AuthenticationManagerResolver`/introspector selection hoặc một authorization freshness guard đáng tin, không chỉ đặt YAML giả định per-route TTL mà không có code sử dụng.

## 36. Fail closed khi AS outage: tránh kéo dài stale do khủng hoảng

Kịch bản:

```text
12:00:00 Cache T active, TTL 10s.
12:00:05 AS goes offline.
12:00:08 Request T: cache still fresh -> policy may allow after ACL.
12:00:10 Cache expires.
12:00:11 Request T: AS unavailable -> cannot authenticate.
```

Không được:

```java
catch (Exception asDown) {
    return lastKnownSuccessfulPrincipalEvenIfExpired();
}
```

Đây là **fail open** khi không còn bằng chứng trong budget.

Một failure taxonomy:

| AS result | Ý nghĩa | Cách xử lý |
| --- | --- | --- |
| `200 active:false` | Token inactive | Reject token; invalidate positive entry |
| `401` RS caller secret wrong | Lỗi tích hợp RS–AS | Alert, fail closed; không gắn nhãn user revoked |
| `429` | Rate limit | Retry có budget, fail closed nếu không có kết quả |
| `500/503` | Dependency failure | Breaker/backoff, không tạo principal |
| Timeout | Không thể xác minh | Không dùng expired cache; giữ latency bounded |
| Certificate error | Trust failure | Không tắt TLS verification |
| Circuit breaker OPEN | Dependency tạm không gọi | Không “accept any” |

Một hệ thống resilient có thể dùng cache **đang còn hạn** theo policy, nhưng không nên có một “grace until AS returns” không giới hạn cho authorization.

## 37. Spring Security: cache introspection cần thiết kế và nối rõ ràng

Spring Security Servlet opaque token support dùng `OpaqueTokenAuthenticationProvider` và `OpaqueTokenIntrospector`; implementation tiêu chuẩn gọi AS, kiểm `active` và map `scope` thành authorities `SCOPE_`.

Ví dụ Spring Boot properties chuẩn:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.com/oauth/introspect
          client-id: orders-rs
          client-secret: ${OAUTH_INTROSPECTION_CLIENT_SECRET}
```

**Đừng giả định Spring Boot tự tạo cache introspection với TTL cấu hình được chỉ vì đã đặt các properties trên.** Nếu dùng cache, thường cần một **custom `OpaqueTokenIntrospector` decorator**, HTTP cache có chủ đích hoặc một gateway/AS layer đã được mô tả rõ.

Các trường `app.security.introspection-cache.*` là **application-specific**, không tự có hiệu lực nếu code không bind/use.

**Phải kiểm effective behavior**: nếu một custom bean hoặc DSL chỉ định introspector khác, các Boot properties có thể không điều khiển HTTP client thực tế.

## 38. Java: tính TTL an toàn với exp và freshness budget

Ví dụ helper thuần Java 17+ có thể unit test:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

final class PositiveCacheTtl {

    static Duration calculate(
            Instant now,
            Instant expiresAt, // Required by this example's contract.
            Duration configuredMax,
            Duration revocationBudget,
            Duration policyFreshnessBudget,
            Duration clockSkewMargin) {

        Objects.requireNonNull(now);
        Objects.requireNonNull(expiresAt);

        Duration untilExpiry = Duration.between(now, expiresAt)
            .minus(clockSkewMargin);

        List<Duration> caps = List.of(
            configuredMax,
            revocationBudget,
            policyFreshnessBudget,
            untilExpiry
        );

        if (caps.stream().anyMatch(d ->
                d.isNegative() || d.isZero())) {
            return Duration.ZERO;
        }

        return caps.stream()
            .min(Duration::compareTo)
            .orElse(Duration.ZERO);
    }
}
```

**Giới hạn rõ ràng của ví dụ:**

- Đoạn này giả định AS contract **có `exp`**; nếu không, caller phải áp policy `no-exp` riêng, không truyền `Instant.MAX` để cache vô hạn.
- Caller phải parse `exp` từ metadata đã được AS xác minh, không từ token string chưa xác minh.
- Thời điểm `now` và `expiresAt` phải cùng hệ quy chiếu; không nhầm seconds/milliseconds.
- `clockSkewMargin` phải không âm và được validate; các Duration input phải hợp lệ.
- Helper **chỉ tính TTL**, chưa xác thực token, không quyết định quyền và không làm cache tự hoạt động.

Một wrapper production còn cần giới hạn capacity, eviction, HMAC key, thread safety, invalidation, metrics và kiểm TTL lúc đọc.

## 39. Phác thảo cache decorator và check-on-read

Pseudocode:

```java
class FreshnessAwareIntrospector implements OpaqueTokenIntrospector {

    private final OpaqueTokenIntrospector delegate;
    private final SecureCache<CacheKey, Entry> cache;
    private final TrustedContext context;
    private final Clock clock;

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
        CacheKey key = CacheKey.of(
            context.issuerId(),
            context.resourceServerId(),
            context.policyVersion(),
            context.trustedTenantId(),
            hmacFingerprinter.fingerprint(rawToken)
        );

        Entry hit = cache.getIfPresent(key);
        if (hit != null && hit.isStillValidAt(clock.instant())
                && !revocationFence.blocks(key, hit.version())) {
            return hit.principal();
        }

        // Expired cache is not an authorization fallback.
        cache.invalidate(key);

        OAuth2AuthenticatedPrincipal principal =
            delegate.introspect(rawToken);

        // Fail closed unless issuer, audience and required metadata validated.
        verifyContract(principal, context);

        Duration ttl = ttlPolicy.forPrincipal(principal, clock.instant());
        if (ttl.isPositive()) { // PSEUDOCODE, Duration has no isPositive().
            // Atomic check against revoke fence before insertion.
            cache.putIfNotRevoked(key, Entry.of(principal, ttl));
        }

        return principal;
    }
}
```

**Đây là pseudocode kiến trúc**, không phải Java có thể compile ngay: `SecureCache`, `TrustedContext`, `CacheKey`, `revocationFence`, `ttlPolicy` và `Duration.isPositive()` không phải những APIs chuẩn như viết ở đây.

Điểm phải giữ:

1. **Không trả entry hết hạn**, kể cả AS down.
2. **Check fence trước khi trả và trước khi insert**, tránh response cũ làm sống lại revoked token.
3. **Kiểm issuer/audience/policy trước khi cache**; không lưu principal chưa qua validation.
4. Không dùng raw token làm key/metric.
5. Không tự mở rộng scope/role.
6. Với sender constraint, **proof của request phải được kiểm ở lớp riêng**, không tái sử dụng phép kiểm proof.
7. Khi AS trả `active:false`, delegate ném lỗi; không fallback sang positive entry cũ.

Cache wrapper còn phải xác định ai xử lý exceptions, concurrency, cache stampede và AS retry, với fail-closed semantics.

## 40. Kiểm thử unit: stale authorization cần Clock giả

Một bộ unit test không nên phụ thuộc `Thread.sleep`:

```java
Clock fixed = Clock.fixed(
    Instant.parse("2030-01-01T10:00:00Z"),
    ZoneOffset.UTC
);
```

Với một clock mutable cho cache wrapper:

| Tình huống | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Insert active | TTL=5s, exp=+60s | Cache tới t=5s |
| Hit t=4s | Entry còn hạn | Có thể reuse theo policy |
| Hit đúng t=5s | Entry hết hạn | Không reuse |
| Repeated hits | Mỗi giây | Không kéo dài notAfter |
| `exp` sau 2s | TTL config=30s | Dừng trước/sát exp theo margin |
| Revoke event lúc t=2s | Cached active | Entry bị invalidated/fenced |
| AS response active từ trước revoke đến muộn | Tombstone version mới | Không repopulate |
| Missing aud khi Orders required | AS active=true | Không cache/không authenticate |
| Cache key tenant/RS thay | Cùng token | Không reuse entry sai |
| AS unavailable và cache expired | Không fresh result | Fail closed |

Nếu chỉ test “TTL hết thì delegate gọi thêm lần nữa” nhưng không test **lúc revoke xảy ra giữa TTL**, bộ test chưa chứng minh stale authorization risk được quản lý.

## 41. Integration test: AS stub và Bearer filter thật

Test với WireMock/MockWebServer và `SpringOpaqueTokenIntrospector` thật:

```http
POST /oauth/introspect HTTP/1.1
Authorization: Basic <test-only-rs-credential>
Content-Type: application/x-www-form-urlencoded

token=test-token-orders-read
```

AS stub trả trước revoke:

```json
{
  "active": true,
  "scope": "orders:read",
  "sub": "alice-orders",
  "aud": ["https://api.example.com/orders"],
  "exp": 1893492900
}
```

Sau đó thay stub thành:

```json
{"active":false}
```

Test cần đo:

- Request đầu tiên qua `BearerTokenAuthenticationFilter` → AS được gọi, principal đúng.
- Request thứ hai trong TTL → cache hit nếu policy cho phép, vẫn kiểm owner/tenant.
- Khi AS đổi `active:false`, nếu cache TTL chưa hết thì đo stale window **theo SLO**, không giả định lập tức reject.
- Sau TTL/invalidation → AS được gọi và request bị từ chối.
- Nếu AS timeout khi cache expired → không trả protected data.
- Không có token/RS secret trong logs, URL hoặc metrics.
- Với các test chỉ dùng `MockMvc.with(opaqueToken())`, **introspection không được gọi**, nên không dùng chúng để kết luận caching/revocation behavior.

Cần chú ý test `@MockitoBean OpaqueTokenIntrospector` có thể **thay cả cache decorator**; nếu muốn test cache, mock **delegate** hoặc dùng HTTP stub, giữ wrapper đang chạy.

## 42. Chaos, nhiều replicas và phép đo thực tế

Bộ kiểm thử integration/multi-replica nên tiêm các sự cố:

1. Revoke T rồi mất event invalidation tới một pod.
2. AS replica A đã revoke; replica B còn trả active trong Δ giây.
3. Cache L2 xóa entry nhưng L1 vẫn giữ.
4. Redis restart/restore snapshot làm TTL sai.
5. Inflight introspection active response về sau revoke.
6. Cache bị partition, RS dùng stale fallback ngoài policy.
7. Policy deploy mới nhưng pod cũ dùng mapping quyền cũ.
8. Caller RS credential rotate; một pod vẫn dùng secret cũ.
9. Tenant membership thay đổi trong khi API requests đồng thời.
10. Một attacker gửi T liên tục để thử kéo dài TTL expire-after-access.
11. DPoP/mTLS token cached nhưng proof/cert không khớp request.
12. AS outage đồng thời có token revoked và owner transfer.

Đo:

```text
revoke_commit_time
first_reject_time_per_RS_instance
last_unauthorized_accept_time
max_observed_visibility_lag
cache_entry_age_at_authorization
stale_positive_count
invalidations_received/applied
AS_state_replication_lag
cache_hit_ratio
introspection_qps
error_rate
```

**Không tự đo raw token từ log**. Dùng synthetic token, correlation ID, event IDs và HMAC key được kiểm soát. Mọi chaos test phải có blast-radius/rollback trong môi trường được phê duyệt.

## 43. Observability: đừng chỉ đo hit rate

Một dashboard hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| `introspection_cache_hit_ratio` | Hiệu quả giảm calls, **không phải mức an toàn** |
| `introspection_cache_entry_age_seconds` | Độ tuổi snapshot ở lúc dùng |
| `introspection_cache_positive_evictions_total` | Số entry positive bị loại |
| `introspection_revocation_event_lag_seconds` | Trễ event tới RS |
| `revocation_visibility_lag_seconds` | Từ revoke commit đến RS reject |
| `stale_authorization_detected_total` | Phát hiện request ALLOW dựa vào dữ liệu đã đổi (cần cách đo đáng tin) |
| `introspection_as_replication_lag_seconds` | AS replica consistency |
| `introspection_cache_fence_reject_total` | Response/insertion bị fence chặn |
| `introspection_fallback_expired_denied_total` | Số lần từ chối thay vì dùng expired cache |
| `authorization_policy_version_mismatch_total` | Quyết định/version cũ xuất hiện |

Đây là **tên metrics đề xuất**, không mặc định có trong Spring Security hoặc RFC.

Cảnh báo tốt:

- Revocation visibility lag vượt SLO.
- Cache entry age vượt policy.
- Invalidation event mất/delay.
- AS trả active sau khi revoke đã được commit theo authoritative state.
- Cache hit trên token đã có tombstone.
- Cache unexpectedly grows/revives sau restore.
- Positive cache hit trong HTTP route yêu cầu fresh introspection.

**Metrics không được chứa raw access token, `sub`/email hoặc introspection client secret làm labels**.

## 44. Ma trận quyết định freshness khi xử lý request

| Token/metadata state | Cache state | AS state quan sát được | Quyết định |
| --- | --- | --- | --- |
| Chưa xác minh | Miss | AS active=true + policy đúng | Xác thực rồi authorization |
| Chưa xác minh | Miss | AS active=false | DENY |
| Chưa xác minh | Miss | AS timeout | Fail closed |
| Đã xác minh | Positive hit còn TTL, đúng context | AS chưa hỏi lại | Có thể reuse theo budget |
| Đã xác minh | Positive hit nhưng exp đã qua | Bất kỳ | DENY, không reuse |
| Đã xác minh | Positive expired | AS active=true mới | Có thể xác thực lại |
| Đã xác minh | Positive expired | AS 503 | Fail closed |
| Đã xác minh | Positive cached | Revoke event đã tới | DENY, invalidate/fence |
| Đã xác minh | Positive cached | AS active=false mới | DENY, không dùng entry cũ |
| Đã xác minh | Positive cached | Wrong audience | DENY |
| Đã xác minh | Positive cached | Policy version mismatch | Revalidate hoặc DENY |
| Đã xác minh | Positive cached | Domain owner đã đổi | Domain ACL DENY |
| Đã xác minh | Cache Orders | Caller Billing | Không cross-RS reuse |
| Đã xác minh | Cache tenant A | Trusted context tenant B | Không cross-tenant reuse |
| Chưa xác minh | Negative cache `active:false` còn TTL | AS chưa hỏi lại | DENY theo negative policy |
| Chưa xác minh | Negative expired | AS active=true | Xác thực nếu contract đạt |
| DPoP token active | Cached metadata có `cnf` | Request proof sai/thiếu | DENY |
| mTLS token active | Cached metadata có cert thumbprint | Peer cert sai | DENY |
| Cache L1 hit | L2 invalidated do revoke | Chưa nhận fence | Không thể hứa near-zero stale |
| Cache restored | Entry có notAfter đã qua | Không cần AS | DENY, purge |
| Client session logout | Access token chưa revoke ở AS | AS vẫn active=true | Theo token lifecycle contract; không hứa logout thu hồi T |
| High-risk write | Positive cached nhưng policy yêu cầu fresh | Chưa kiểm mới | Revalidate hoặc DENY |

**Mỗi dòng nên có ít nhất một test** ở đúng tầng: unit, HTTP contract, application authorization, multi-replica hoặc chaos. Không phải lúc nào cũng cần làm mọi test trong CI nhanh, nhưng phải có đường kiểm hồi quy định kỳ.

## 45. Checklist thiết kế chống stale authorization

### Trust và giao thức

- [ ] AS introspection theo RFC 7662; chỉ `active:true` hợp lệ mới có principal.
- [ ] Cache entry chỉ được tạo từ kết quả đã xác minh đúng issuer/RS/audience.
- [ ] `exp` là giới hạn cứng cho mọi entry nếu response có trường này.
- [ ] Missing `exp` có policy rõ, không cache vô hạn.
- [ ] Access token và RS client secret không ở URL/cache key/logs plaintext.
- [ ] Không dùng cache của RS/tenant khác vì metadata projection có thể khác.
- [ ] Không bỏ kiểm DPoP/mTLS proof khi introspection cache hit.

### Freshness và policy

- [ ] TTL effective có ràng buộc expiry, revoke budget và policy freshness.
- [ ] Không gia hạn TTL positive entry trên mỗi lần đọc.
- [ ] Không dùng stale-while-revalidate hoặc stale-if-error không giới hạn.
- [ ] AS outage + expired cache = fail closed.
- [ ] Có phân biệt `active:false`, AS 401 caller credential và timeout.
- [ ] Role/scope/tenant thay đổi có lifecycle contract thực tế.
- [ ] Owner/ACL được kiểm ở domain layer, không coi token active là đủ.
- [ ] Các endpoint nhạy cảm có freshness requirement riêng.

### Distributed consistency

- [ ] L1/L2 giữ chung notAfter, không reset TTL khi chuyển lớp.
- [ ] Có event invalidation và fence nếu cần revoke gần tức thì.
- [ ] Event duplicate/out-of-order/lost không làm hồi sinh permission.
- [ ] Inflight positive response không ghi lại sau revoke tombstone.
- [ ] Backup/restore không phục hồi cache quyền cũ ngoài policy.
- [ ] AS replica lag được đo và nằm trong visibility SLO.
- [ ] Multi-replica tests chứng minh mọi pod dừng dùng T theo mục tiêu.

### Tests và vận hành

- [ ] Unit tests dùng fake Clock, không `Thread.sleep` cho TTL boundary.
- [ ] Test active→revoke→inactive trong HTTP AS stub.
- [ ] Test scope reduction, tenant move, owner transfer và policy version.
- [ ] Test negative cache inactive→active theo AS contract.
- [ ] Test concurrent read/invalidation/inflight insert race.
- [ ] Test cache miss/expired và AS outage không phát sinh principal.
- [ ] Test Spring `OpaqueTokenIntrospector` decorator thực sự được dùng.
- [ ] Metrics phân biệt hit ratio, entry age và revoke-to-deny lag.
- [ ] Có phương án emergency purge/kill switch cho compromise.
- [ ] Logs/traces/metrics không rò token, credentials hoặc PII.

## 46. Câu hỏi tự kiểm tra

**1. Stale authorization là gì?**  
Dùng thông tin quyền đã từng đúng nhưng hiện không còn đúng để cho phép một request.

**2. Cache entry còn TTL có chứng minh token vẫn active tại AS không?**  
Không. Nó chỉ cho biết snapshot cũ còn trong ngân sách tái sử dụng.

**3. RFC 7662 quy định gì về `exp` khi cache introspection response?**  
Nếu response có `exp`, **không được cache quá thời điểm `exp`**.

**4. Token bị revoke tại t=12s, cache positive từ t=0 với TTL 30s, mô hình lý tưởng stale tối đa còn bao lâu?**  
Khoảng 18s từ revoke đến khi entry hết hạn.

**5. TTL 5s có bảo đảm revoke được thấy sau ≤5s không?**  
Không nếu AS replicas/other caches còn stale hoặc TTL bị reset.

**6. Giảm quyền ghi của user có luôn làm scope của access token đã phát đổi ngay không?**  
Không. Phụ thuộc AS contract; có thể phải revoke/reissue token hoặc kiểm entitlement hiện tại.

**7. Vì sao thay owner order không thể chỉ giải quyết bằng introspection?**  
Owner/ACL là dữ liệu nghiệp vụ; token active không chứng minh user còn sở hữu order.

**8. Expire-after-access nguy hiểm thế nào?**  
Mỗi lần cache hit có thể kéo dài entry, cho phép token đã revoke tiếp tục được dùng nếu requests liên tục.

**9. Stale-while-revalidate có nên mặc định dùng cho positive token status không?**  
Không. Nó có thể trả quyền cũ trước khi xác minh mới.

**10. AS outage + cache expired xử lý ra sao?**  
Fail closed; không tạo principal từ snapshot quá hạn.

**11. Cache key chỉ dựa raw token có an toàn không?**  
Không. Có nguy cơ lộ token và trộn issuer/RS/tenant/policy projections.

**12. Vì sao HMAC fingerprint tốt hơn lưu raw token trong key?**  
Giảm việc lộ Bearer credential khi nhìn cache/telemetry; vẫn cần bảo vệ HMAC key và retention.

**13. Negative cache có thể gây rủi ro gì?**  
Chặn một token sau đó trở thành active do `nbf` hoặc AS replication, nếu giữ false quá lâu.

**14. Vì sao invalidation event không đủ nếu có request introspect đang chạy?**  
Response active cũ có thể ghi lại cache sau khi event đã xóa; cần tombstone/version fence.

**15. Tombstone/authorization epoch có phải field chuẩn bắt buộc RFC 7662 không?**  
Không. Là cơ chế mở rộng cần contract và test.

**16. Một pod đã invalidated có chứng minh mọi pod đều từ chối token không?**  
Không. L1 caches/events ở các pods có thể không đồng bộ.

**17. DPoP-bound token cache hit có cho phép bỏ kiểm DPoP proof mới không?**  
Không. Proof của request hiện tại vẫn phải được kiểm.

**18. Vì sao restoration từ backup có thể gây “hồi sinh” token?**  
Snapshot có thể chứa positive entry cũ hoặc làm reset TTL/tombstone, khiến cache chấp nhận quyền đã revoke.

**19. Vì sao hit ratio cao chưa đủ đo chất lượng cache?**  
Hit ratio chỉ đo hiệu năng; còn phải đo entry age, revoke lag, stale-positive và isolation.

**20. Nguyên tắc quan trọng nhất khi caching introspection để tránh stale authorization là gì?**  
**Chỉ tái sử dụng kết quả đã xác minh trong một freshness budget có giới hạn, đúng trust context; khi không còn bằng chứng hợp lệ thì không cấp quyền.**

## 47. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662.html): `active`, response caching, privacy và `exp`.
- [RFC 7662 — Section 4: Implementation Considerations](https://www.rfc-editor.org/rfc/rfc7662.html#section-4): stale information và yêu cầu `MUST NOT` cache quá `exp`.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009.html): revoke token, quan hệ access/refresh token và trạng thái AS.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html): audience restriction, stolen token replay và token confidentiality.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): resource/audience binding.
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html): sender-constrained token và request proof.
- [RFC 8705 — OAuth mTLS](https://www.rfc-editor.org/rfc/rfc8705.html): certificate-bound access tokens.
- [Spring Security — Servlet Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection, `SCOPE_` authorities, custom `OpaqueTokenIntrospector`.
- [Spring Security — OpaqueTokenIntrospector Javadoc](https://docs.spring.io/spring-security/reference/api/java/org/springframework/security/oauth2/server/resource/introspection/OpaqueTokenIntrospector.html): contract của `introspect(String)`.
- [Spring Security — Testing OAuth 2.0 with MockMvc](https://docs.spring.io/spring-security/reference/servlet/test/mockmvc/oauth2.html): `opaqueToken()` test utility và giới hạn.
- [Caffeine — Eviction](https://github.com/ben-manes/caffeine/wiki/Eviction): time-based expiration, fixed vs access-based TTL.
- [Redis — EXPIRE](https://redis.io/docs/latest/commands/expire/): TTL, expiration semantics và tính đúng đắn khi dùng distributed cache.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): least privilege, deny by default, resource-level authorization.
- [OWASP API Security — Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/): owner/tenant kiểm tại resource boundary.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): tránh lộ tokens và identity metadata trong logs.

> **Ghi nhớ:** **Stale authorization** không chỉ là một cache hit “hơi cũ”; nó là nguy cơ **một token, scope, tenant, role hoặc quyết định ACL đã bị thu hồi vẫn được chấp nhận**. RFC 7662 cho phép cache introspection nhưng yêu cầu **không cache quá `exp`**; TTL phải phù hợp revoke/policy freshness budget và không được gia hạn trên read. AS replica lag, L1/L2 cache, events trễ và inflight responses có thể kéo dài stale window; cần isolation, invalidation, version fence và kiểm thử nhiều replicas. Không dùng stale-while-revalidate/fallback expired cache để qua authentication khi AS down. Luôn kiểm issuer, audience, scope, sender proof nếu cần, và owner/tenant ở domain layer. **Khi không còn bằng chứng token hợp lệ đúng thời điểm và trust context, Resource Server phải fail closed thay vì tái sử dụng quyền cũ.**
