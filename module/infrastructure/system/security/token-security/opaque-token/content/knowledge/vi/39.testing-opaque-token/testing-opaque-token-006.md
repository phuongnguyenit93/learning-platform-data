# Kiểm thử revocation của opaque access token: từ RFC 7009 đến Resource Server và cache phân tán

## 1. Vì sao phải kiểm thử revocation từ đầu đến cuối?

Một hệ thống có **Authorization Server (AS)** cấp **opaque access token** cho OAuth 2.0 Client, **Resource Server (RS)** dùng **token introspection RFC 7662** để xác minh trạng thái token và cho phép truy cập API. Khi Client hoặc quản trị viên **thu hồi token (revocation)**, câu hỏi quan trọng không chỉ là:

> “Endpoint revocation của AS có trả HTTP 200 không?”

Mà là:

> “Sau khi quyết định thu hồi có hiệu lực tại nguồn trạng thái, **mọi Resource Server**, ở tất cả instance và region, còn chấp nhận token đó trong bao lâu, dưới những điều kiện cache, replica, lỗi mạng và request đồng thời nào?”

Giả sử Client có token `T1` đọc đơn hàng:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_test_T1
```

Trước khi revoke, một AS tin cậy trả:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "test-user-17",
  "exp": 1893456000
}
```

Sau khi revocation được commit và có hiệu lực theo chính sách, introspection có thể trả:

```json
{"active": false}
```

RS phải **ngừng cấp Authentication hợp lệ** từ token đã bị thu hồi, khi đạt mốc hiệu lực và giới hạn staleness đã được phê duyệt. Nhưng nếu RS dùng **positive introspection cache**, replica ở region khác hoặc một request xác minh đang chạy, việc chặn có thể không tức thì. **Phải kiểm thử cả đường lan truyền quyết định thu hồi**, không chỉ test AS token store.

Bài **“Kiểm thử revocation”** thuộc chương **“Testing opaque token”** của module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, với phạm vi OAuth 2.0 opaque-vs-JWT, introspection, scope, audience, expiration, revocation, caching và fault tolerance. Bài xây phương pháp, dữ liệu thử, HTTP contract, Spring Security integration tests, distributed fault injection và chỉ số đo an ninh.

**Nguyên tắc:** Kiểm thử revocation thành công khi **quyết định ở AS**, **kết quả introspection**, **cache của RS**, **quyền ở protected resource** và **hành vi Client** nhất quán với hợp đồng — trong giới hạn thời gian và lỗi đã định nghĩa.

## 2. Phân biệt đối tượng và điểm quan sát trong một bài test

| Thành phần | Trách nhiệm | Điều cần assert |
| --- | --- | --- |
| OAuth Client | Giữ/gửi token, có thể gọi revocation endpoint nếu được phép | Gửi đúng token/caller credentials, không nhầm access với refresh |
| Authorization Server | Cấp, quản lý grant/token state, thu hồi theo policy | Transition state và phạm vi revoke chính xác |
| Revocation endpoint (RFC 7009) | Tiếp nhận yêu cầu revoke | HTTP protocol response đúng, không tiết lộ token existence |
| Introspection endpoint (RFC 7662) | Trả thông tin active và metadata cho RS caller được phép | Sau revoke trả inactive hoặc metadata giới hạn theo caller policy |
| Resource Server | Xác minh token và quyết định authentication/authorization | Không cho protected operation khi token không còn được chấp nhận |
| Cache của RS | Giữ snapshot introspection có TTL | Không gia hạn stale `active:true` vượt security budget |
| Event bus/invalidation service | Thông báo thay đổi state | Duplicate/lost/out-of-order/race không phá contract |
| Token-state DB/replicas | Nguồn trạng thái hoặc read copies | Commit/replication visibility và consistency |
| API business service | Kiểm scope, tenant và object-level rights | Không đi vào đường xử lý sau authentication bị chặn |

Một bài test chỉ nhìn HTTP 200 từ `/revoke` không có bằng chứng RS thực sự đã chặn. Một bài test chỉ mock principal `active:false` ở Controller cũng không chứng minh AS có xử lý revoke.

## 3. Revocation, expiration, introspection và invalid-token error

**Các RFC có vai trò riêng:**

- **RFC 7009 — Token Revocation:** Client yêu cầu AS vô hiệu token theo API và AS policy.
- **RFC 7662 — Token Introspection:** RS hỏi AS trạng thái token; `active` là trường bắt buộc trong response thành công.
- **RFC 6750 — Bearer Token Usage:** RS chấp nhận/từ chối access token ở protected endpoint, thông thường dùng `401` và `WWW-Authenticate: Bearer error="invalid_token"` khi token không hợp lệ.
- **RFC 6749 — OAuth 2.0:** Các grants/token endpoint, Client authentication và lỗi như `invalid_grant` tại token endpoint.

```text
REVOCATION:
  Client/Admin ---> AS state transition

INTROSPECTION:
  RS ---> AS ---> active response

PROTECTED API:
  Client ---> RS ---> 200/401/403/5xx theo authentication,
                       authorization và availability
```

**Revoked** không phải **expired**: một token có `exp` còn xa vẫn có thể bị revoke. Một token đã expired cũng không được chấp nhận dù chưa có `revoked_at`. `active:false` theo RFC 7662 **không buộc AS tiết lộ riêng nguyên nhân** revoked/expired/unknown.

**HTTP 200 từ revocation endpoint không đồng nghĩa token từng tồn tại**, và **HTTP 200 từ introspection endpoint không đồng nghĩa `active:true`**. Test phải kiểm body/state và protected-resource decision.

## 4. Luồng end-to-end cần có trong môi trường test

```mermaid
sequenceDiagram
    autonumber
    participant C as Test OAuth Client
    participant R as orders-api Resource Server
    participant A as AS /introspect + /revoke
    participant S as Authoritative token store
    C->>R: Bearer T1, GET /orders/42
    R->>A: Introspect T1 (RS credential)
    A->>S: Lookup token and grant
    S-->>A: active=true
    A-->>R: HTTP 200, active=true
    R-->>C: 200 if scope/object policy allows
    C->>A: POST /revoke, token=T1 (Client credential)
    A->>S: Authenticated, authorized state change
    S-->>A: Revocation committed
    A-->>C: HTTP 200 per RFC 7009
    C->>R: Bearer T1, GET /orders/42 again
    R->>A: Introspection after cache miss/invalidation
    A->>S: Lookup token state
    S-->>A: inactive
    A-->>R: HTTP 200, active=false
    R-->>C: 401, Bearer invalid_token
```

Nếu RS có cache dương và test gọi lại **ngay sau commit**, có thể còn một cửa sổ chấp nhận theo chính sách. Test phải **định nghĩa kỳ vọng theo TTL/invalidation/revocation SLO**, không đưa ra kết luận “revocation lỗi” khi chưa xác định hợp đồng consistency.

**Dữ liệu thử phải là synthetic token chỉ trong môi trường test**; không dùng bearer/refresh tokens của user thật và không flood AS production.

## 5. Tiền đề: bộ fixture tối thiểu cho kiểm thử

Để test không mơ hồ, mỗi token cần có **profile được xác định trước**:

| Token test | Trạng thái ban đầu | Audience/scope | Mục đích |
| --- | --- | --- | --- |
| `T_active` | active, còn hạn | orders / `orders.read` | Positive control |
| `T_revoke` | active, sẽ revoke | orders / `orders.read` | End-to-end revoke |
| `T_expired` | expired | orders / `orders.read` | Phân biệt expiry |
| `T_unknown` | Không có trong store | Không có | Idempotent unknown revoke |
| `T_other_client` | Cấp cho Client khác | orders / `orders.read` | Caller authorization |
| `T_billing` | active | billing / `billing.read` | Audience isolation |
| `T_scope_limited` | active | orders / `orders.read` | Phân biệt 403 scope |
| `T_grant1_accessA` | active | orders / `orders.read` | Grant cascade |
| `T_grant1_accessB` | active | billing / `billing.read` | Grant cascade |
| `R_grant1_refresh` | Refresh token active | Đúng Client và grant | Refresh revoke/rotation |
| `T_dpop` | active, bound `cnf.jkt` | orders | Sender-binding |
| `T_mtls` | active, bound cert | orders | Certificate-binding |

**Không mặc định revoke một access token phải revoke toàn bộ grant.** Chính xác token nào bị hủy phụ thuộc **RFC 7009 và AS policy**. Test hãy tách **“token-only revoke”** và **“grant-wide revoke”**, có tên fixture rõ, tránh hiểu nhầm test kết quả.

Fixture state nên gồm:

```json
{
  "token_ref": "test-T-revoke",
  "issuer": "https://auth.example.test",
  "client_id": "shop-bff-test",
  "subject_ref": "test-user-17",
  "grant_id": "test-grant-1",
  "audiences": ["https://orders.example.test"],
  "scopes": ["orders.read"],
  "issued_at": "2027-01-01T10:00:00Z",
  "expires_at": "2027-01-01T10:10:00Z",
  "revoked_at": null,
  "state_version": 1
}
```

**Đây là test-fixture schema minh họa**, không phải payload RFC 7662. Nên dùng **clock đóng băng hoặc clock có thể điều khiển** thay vì ngày cố định dễ hết hạn khi CI chạy ở thời điểm khác.

## 6. State machine: test chuyển trạng thái chứ không chỉ HTTP

Mô hình test tham khảo:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: now >= not_before, not expired
    ISSUED --> REVOKED: authorized revoke
    ACTIVE --> REVOKED: authorized revoke
    ACTIVE --> EXPIRED: now >= exp
    ISSUED --> EXPIRED: now >= exp
    REVOKED --> REVOKED: repeated revoke (idempotent)
    EXPIRED --> EXPIRED: repeated checks
    REVOKED --> [*]: retention cleanup
    EXPIRED --> [*]: retention cleanup
```

Sơ đồ là **hình dung logic**, không bắt buộc DB lưu đúng enum `ACTIVE/EXPIRED/REVOKED`. AS có thể **tính active** từ timestamps, grant state và các policy:

```text
active(token, now, caller) =
  token exists
  AND token type is supported
  AND token not_before <= now < token expires_at
  AND token not revoked
  AND grant/client/account policy permits use
  AND caller-specific disclosure/access contract satisfied
```

Một số AS có thể trả `active:false` cho caller không được phép thay vì tiết lộ token existence. Test phải ghi rõ **caller identity** khi assert introspection.

**State invariants cần test:**

1. Sau revocation có hiệu lực, token không tự thành active trở lại chỉ vì đồng hồ quay lùi hoặc cache được refresh.
2. Hai yêu cầu revoke đồng thời không gây duplicate side effects hay token active trở lại.
3. Expiry và revocation **đều chặn**, không phải hai điều kiện loại trừ nhau.
4. Caller không được phép không thể revoke token của Client khác nếu AS policy cấm.
5. Một token revoked không thể được cấp lại quyền chỉ qua refresh/retry trừ **grant mới hợp lệ** theo AS policy.

## 7. RFC 7009: request revoke đúng hình thức

Một confidential Client được AS cấp quyền revoke token của nó có thể gửi:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <oauth-client-credential>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=otk_test_T1&token_type_hint=access_token
```

**`token` là tham số bắt buộc.** `token_type_hint` chỉ là hint giúp AS tra nhanh; không phải bằng chứng token thuộc loại access token. Endpoint phải chạy qua **HTTPS** và AS thực thi **Client authentication nếu Client thuộc loại cần xác thực**, cùng quyền revoke token theo contract.

Không dùng **Client Bearer token** như thể nó là **Client authentication secret**. Có thể là:

```text
Client -> AS revoke endpoint:
  client_id/secret or supported Client auth method
  token form field = token to revoke

RS -> AS introspect endpoint:
  RS caller credentials
  token form field = token to inspect
```

Hai endpoints và hai caller identities có vai trò khác nhau. **Không gắn refresh token vào API orders**; refresh/revoke là quan hệ **Client↔AS**.

## 8. RFC 7009: HTTP 200 và hành vi không tiết lộ token existence

Với yêu cầu revoke được chấp nhận:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Content-Length: 0
```

Một token không hợp lệ hoặc không tồn tại **vẫn có thể dẫn đến cùng HTTP 200** sau khi request/caller đã được xử lý hợp lệ, theo thiết kế RFC 7009 nhằm tránh tiết lộ trạng thái. **Đừng test “T_unknown phải trả 404/400”**: như vậy có thể trái contract và tạo token enumeration.

Ma trận:

| Request | Kỳ vọng theo RFC/profile |
| --- | --- |
| Token active hợp lệ, caller có quyền | `200` và token/grant state được xử lý |
| Revoke lại token đã revoked | `200`, idempotent theo contract |
| Token unknown/nonexistent | `200` không tiết lộ existence theo RFC 7009 |
| Thiếu `token` | `400 invalid_request` theo endpoint error semantics |
| `token_type_hint` không được nhận dạng | AS thường có thể bỏ qua hint, không mặc định fail |
| Loại token thực tế không được AS hỗ trợ revoke | `400 unsupported_token_type` nếu AS trả lỗi tương ứng theo RFC |
| Confidential Client xác thực sai | Client authentication failure theo AS profile |
| Client cố revoke token không thuộc quyền | AS policy quyết định; không được vô tình revoke token bên khác |
| AS state DB outage | Dependency/operational failure, không coi đã revoke chỉ vì response timeout |

**Cẩn trọng:** Chỉ riêng `200` không chứng minh mọi RS đã quan sát trạng thái mới. Cần **AS state assertions, introspection assertions và protected API assertions**, nhất là khi cache/replica bất đồng bộ.

## 9. Test riêng cho `token_type_hint`

Ba kịch bản cần thử:

```text
Request A: token=T_access, token_type_hint=access_token
Request B: token=T_access, token_type_hint=refresh_token
Request C: token=T_access, no token_type_hint
```

Hint là **tối ưu tra cứu**, không phải luật phân loại do Client quyết định. Một AS đúng theo profile phải **kiểm token state thật** và không để hint sai làm revoke nhầm một token khác hoặc vượt quyền caller.

Không bắt buộc mọi implementation phải có **cùng latency** giữa A/B/C; test nên tập trung **đúng token được thu hồi**, không phải “hint đúng luôn nhanh hơn 2 ms”.

Đừng đưa raw token vào test output khi assert form field. Dùng **synthetic test token** và HTTP recorder được redaction, không để credentials thật vào CI artifacts.

## 10. Phạm vi revoke: access token, refresh token và grant

RFC 7009 cho phép có **liên hệ giữa các token theo authorization grant**, nhưng phạm vi thu hồi không được suy từ tên endpoint:

| Yêu cầu | Điều cần test theo AS policy |
| --- | --- |
| Revoke access token T1 | T1 inactive; refresh token có bị ảnh hưởng không theo quyết định AS |
| Revoke refresh token R1 | R1 không thể refresh; các access tokens dựa trên cùng grant có bị hủy theo hỗ trợ/policy |
| Revoke authorization grant G1 qua admin action | Tất cả token/grant records trong phạm vi G1 chuyển inactive theo contract |
| Password change hoặc disable account | Grants/tokens thuộc user có bị hủy hoặc security epoch invalidated không |
| Refresh token rotation reuse event | Token family có bị revoke không theo replay detection policy |

Lưu ý chi tiết RFC 7009: Khi **revoke một access token**, AS **có thể** revoke refresh token liên quan. Khi **revoke refresh token** và AS hỗ trợ revocation access tokens, AS **nên** vô hiệu những access tokens dựa trên cùng grant. **Bài test cần biết AS triển khai lựa chọn nào** và kiểm tác động thực tế, không tự “nâng” một `MAY` thành `MUST`.

Không nhầm **logout ở Client**, **xóa cookie của browser** với revoke token tại AS. Logout local không đảm bảo token vừa phát hành đã bị thu hồi ở các Resource Servers.

## 11. Đừng dùng refresh-token `invalid_grant` để thay test access-token revoke

Một Client đã revoke hoặc mất hiệu lực refresh token R1 có thể gọi:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <oauth-client-credential>

grant_type=refresh_token&refresh_token=rtk_test_R1
```

AS có thể trả:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/json

{"error":"invalid_grant"}
```

Nhưng một test `invalid_grant` **chỉ chứng minh refresh grant bị từ chối ở token endpoint**. Để chứng minh **opaque access token T1 bị revoke**, phải kiểm **introspection T1** và **protected API với T1**. Ngược lại, T1 expired không đồng nghĩa refresh token R1 cũng expired — đây là hai vòng đời có liên hệ nhưng khác nhau.

Đối với **Client credentials grant**, Client thường xin token mới bằng Client authentication thay vì refresh token. Test revocation của loại token này phải xác định **workload/client principal, audience/scope và grant/caller policy**.

## 12. Introspection test: trạng thái trước và sau khi revoke

Một contract test quan trọng thực hiện **cùng token**, **cùng AS** và **cùng RS caller identity** trước/sau revoke:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <rs-orders-credential>
Content-Type: application/x-www-form-urlencoded

token=otk_test_T_revoke&token_type_hint=access_token
```

Trước revoke:

```json
{
  "active": true,
  "iss": "https://auth.example.test",
  "aud": ["https://orders.example.test"],
  "scope": "orders.read",
  "sub": "test-user-17",
  "exp": 1893456000
}
```

Sau AS state transition (và khi read consistency contract bảo đảm visibility):

```json
{"active": false}
```

**Kiểm tra:**

1. `active` có kiểu **boolean**, không phải `"false"` string.
2. Không tạo `active:true` từ cache AS stale vượt contract.
3. Nếu AS trả `active:false`, không đòi `exp`, `sub` hoặc lý do revoke; RFC 7662 không yêu cầu lộ chúng.
4. RS caller có đủ quyền introspection; test một caller unauthorized riêng.
5. Test hai trường hợp **active token hết hạn tự nhiên** và **revoke trước `exp`** để không nhầm nguyên nhân.
6. Test token từ issuer/resource khác, đảm bảo metadata/`active` không gây bypass audience.

**Không chỉ mock `active:false` tại RS** rồi tuyên bố AS revocation contract đã PASS. AS cần có integration/state test thực, còn RS có test client riêng.

## 13. Protected Resource test: chứng minh authentication bị chặn

Protected API:

```http
GET /api/orders/42 HTTP/1.1
Host: orders.example.test
Authorization: Bearer otk_test_T_revoke
```

Trước revoke, với đúng scope và order ownership, request có thể nhận `200 OK`. Sau revoke đã có hiệu lực và cache stale window hết:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

**Cần assert nhiều hơn status:**

- Đúng **`WWW-Authenticate` Bearer challenge** theo RFC 6750 nếu profile dùng Bearer.
- Không tạo `Authentication` hợp lệ từ token inactive.
- Không gọi **Controller/service/repository** có side effects.
- Không tạo order/refund/export event; không rò dữ liệu trong response body.
- Không log raw Bearer token hay RS introspection secret.
- Một request tiếp theo với **access token khác hợp lệ** vẫn được xử lý đúng, tránh vô tình vô hiệu mọi user.

Với API dùng sender-bound DPoP, challenge/scheme cụ thể khác Bearer-only profile; phải test chính xác **token scheme và proof requirements** theo cấu hình triển khai.

## 14. Test không được nhầm authentication với authorization

Để tránh false positive, chuẩn bị các cases có **token active nhưng thiếu quyền**:

| Token/request | Authentication | Authorization | Kỳ vọng |
| --- | --- | --- | --- |
| T1 active, orders audience, `orders.read`, owner đúng | Đạt | Đạt | Có thể 200 |
| T1 revoked | **Không đạt** | Không thực hiện | Thường 401 `invalid_token` |
| T2 active, scope chỉ `orders.read`, POST refund | Đạt | Thiếu scope | 403 `insufficient_scope` theo Bearer profile |
| T3 active, billing audience, GET orders | Không hợp lệ cho orders | Không thực hiện | Token rejection, thường 401 |
| T4 active, orders audience, user khác owner | Đạt | Object denied | 403/404 theo policy |
| T5 active, tenant Acme, request Beta | Đạt về token | Tenant denied | 403/404 theo policy |
| T6 unknown | Không đạt | Không thực hiện | Thường 401 |
| AS timeout | **Chưa thể xác minh** | Không thực hiện | Fail closed, có thể 503 nếu handler đúng |

Nếu test chỉ assert `status != 200`, một lỗi **403 do thiếu scope** có thể che khuất bug **revoke chưa có hiệu lực**. Fixture `T_revoke` phải có đủ **issuer/audience/scope/object rights trước revoke**, để nguyên nhân fail sau revoke không bị lẫn.

**Trước khi revoke, positive control phải PASS**. Nếu token bị từ chối ngay từ đầu, test “sau revoke vẫn bị từ chối” không chứng minh gì.

## 15. Chống false positive khi test: dùng kiểm soát hai chiều

Một bài test chất lượng có mô hình:

```text
Arrange:
  token T valid, exp future, audience/scope/owner correct

Assert before:
  introspection(T).active == true
  API(T) succeeds and actually reaches intended business operation

Act:
  authorized revocation(T)
  verify AS state commit / accepted response

Assert after:
  introspection(T).active == false within contract
  API(T) rejects within agreed revocation SLO
  protected service is not invoked

Control:
  unrelated token U remains active and accepted
```

**Control U rất quan trọng**. Nếu “revoke T” làm AS 500 hoặc toàn bộ RS từ chối mọi token, assertion “T bị chặn” có thể PASS giả, trong khi hệ bị outage. Đồng thời, test không nên cố giữ production always-up bằng cách chấp nhận revoked T.

**Tách lỗi function và lỗi availability:** khi AS unavailable, RS chặn T có thể là **fail-closed đúng**, nhưng chưa chứng minh revocation đã được propagate. Phải kiểm AS state và một negative path với active control token U.

## 16. Đo revocation propagation SLO thay vì chỉ kiểm “ngay lập tức”

Một câu “revoke tức thì” rất khó kiểm chứng khi có **cache, event bus và replication**. Hãy định nghĩa:

```text
t_commit = thời điểm AS commit trạng thái revoke có thẩm quyền.
t_last_accept = thời điểm cuối RS thực sự cho phép request dùng T đã revoke.

observed_revocation_staleness =
    max(0, t_last_accept - t_commit)
```

Ví dụ có **SLO tối đa 5 giây**:

```text
AS commit revoke: 10:00:00.000
orders pod A last accept: 10:00:00.800
orders pod B last accept: 10:00:01.400
inventory pod C last accept: 10:00:03.200

Observed max staleness = 3.2s
SLO 5s -> PASS theo mẫu quan sát này.
```

**Đây chỉ là phép đo quan sát trong test**, không chứng minh tuyệt đối không có request nào qua được giữa các lần sample. Cần đủ **request sampling/concurrent probes**, đo trên mọi RS/region và định nghĩa rõ failure conditions.

**Quan trọng về đồng hồ:**

- Dùng **AS commit event timestamp hoặc authoritative monotonic ordering** nếu có contract.
- Không so timestamps giữa máy có clock lệch lớn rồi tuyên bố PASS.
- Trong test tích hợp một process, dùng **monotonic timer** cho duration; với distributed system, dùng clock sync/tracing và uncertainty bound.
- Không đo từ **HTTP 200 của Client→AS revoke call** nếu AS commit sớm/muộn hơn mà contract không xác định.
- Tách **request được accept trước revoke nhưng response đến sau** khỏi request **bắt đầu authentication sau revoke**.

Viết tiêu chí rõ: “không RS nào bắt đầu **xác thực mới** thành công với T sau `t_commit+SLO`” hoặc một semantics cụ thể khác. Không suy luận từ response arrival đơn thuần.

## 17. Tolerance cho test polling: giới hạn, không sleep đoán

Anti-pattern:

```java
// Không tốt: CI race, vừa chậm vừa có thể PASS giả.
Thread.sleep(5000);
assertEquals(401, callOrdersWithToken(T).status());
```

Vì sao:

- Test không đo được **khi nào** token ngừng được chấp nhận.
- Một lần 401 có thể do **AS outage**, không phải revoked state.
- Hệ có nhiều pods, một request có thể tình cờ chạm pod đã nhận event sớm.
- Sleep vượt thời gian cần thiết nhưng vẫn không bảo đảm AS replication.

Một pattern đo có **deadline cứng**:

```java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;

static void eventuallyUntil(
    Duration maxWait, BooleanSupplier confirmed,
    String failureReason) throws InterruptedException {

  long deadline = System.nanoTime() + maxWait.toNanos();
  do {
    if (confirmed.getAsBoolean()) {
      return;
    }
    TimeUnit.MILLISECONDS.sleep(30);
  } while (System.nanoTime() < deadline);

  throw new AssertionError(failureReason);
}
```

**Giới hạn của mẫu:** `BooleanSupplier` nếu chỉ kiểm HTTP 401 có thể nhầm outage; nên kiểm **AS state + HTTP challenge + control token**, và nếu cần **sustained rejection** sau thời điểm đạt kết quả. Trong code production tests, dùng Awaitility hoặc test-framework equivalent có **timeouts, diagnostics, interrupt handling** thay vì tự triển khai tất cả.

Không dùng polling không hạn định trong CI. Nếu SLO 5s, phải có **điểm bắt đầu rõ, deadline hợp lý và log theo request IDs** nhưng không log Bearer.

## 18. Cache test: positive hit trước revoke là rủi ro cần mô hình hóa

RS có `Caffeine` hoặc Redis cache metadata introspection:

```text
t0: introspection T1 returns active:true
t1: RS caches positive T1 for max 2 seconds
t2: AS revokes T1
t3: Request with T1 hits positive cache before expiry
t4: Cache TTL ends or invalidation arrives
t5: RS introspects again -> active:false
```

Phải kiểm:

1. **Cache key** gắn với token và trust context, không chỉ `sub`/`client_id`.
2. **Positive TTL** được cap bởi `exp` và revocation staleness budget.
3. Cache hit còn hạn có thể gây stale-acceptance **trong budget được ghi rõ**.
4. Sau TTL/invalidation, RS **không reinsert active:true** từ một AS response quá cũ.
5. Nếu AS timeout khi cache expired, RS **fail closed**, không stale-if-error vô hạn.
6. Revoke T1 **không xóa U** trừ khi AS policy thực sự revoke cùng grant/family.
7. Cache không chứa **raw token** làm key/log/metrics.
8. Shared cache có ACL/namespace để tránh token confusion giữa issuers/RS/tenants.

**Không kỳ vọng một token đã revoke phải bị 401 ngay khi AS commit nếu policy cho phép positive TTL 2s**, nhưng phải **chứng minh nó không được chấp nhận vượt 2s + các độ trễ/uncertainty được định nghĩa**, và kiểm các trường hợp bất thường.

## 19. Kiểm thử TTL và expiration tách biệt khỏi revoke

Để test revocation hiệu quả, tạo token có **`exp` tương lai đủ xa**; nếu nó tự expired trong lúc test, sẽ có false positive.

Sau đó chạy test độc lập:

```text
Test A — natural expiry:
  T1 remains not revoked.
  Advance fake clock to now >= exp.
  Expect inactive/rejected by expiry policy.

Test B — explicit revocation:
  T2 exp = now + 10 minutes.
  Revoke at t_commit.
  Expect inactive/rejected within revocation contract.

Test C — both:
  Revoke T3, then advance past exp.
  Expect token stays inactive.
```

Không dùng fixed `exp` gắn năm đã qua trong test run nhiều năm sau. Sinh future timestamps từ **test clock/fixture configuration**.

**Đừng cho RS tự “sửa” `exp` thành `now+cacheTTL`** khi AS trả metadata không có hoặc lỗi. RFC 7662 cho phép `exp` optional, nhưng AS–RS contract có thể yêu cầu nó cho endpoint nhạy cảm.

## 20. Negative caching: đừng lưu lỗi AS như một token bị revoke

Một AS có thể trả `{"active":false}` cho T1 đã revoke. RS có thể **cân nhắc negative caching rất ngắn** nếu policy cho phép. Nhưng ba điều sau **khác nhau**:

| Trạng thái | Ý nghĩa | Cache action |
| --- | --- | --- |
| AS trả `active:false` hợp lệ | Token inactive trong ngữ cảnh caller | Có thể negative-cache ngắn theo contract |
| AS HTTP 5xx/429 | Lỗi dependency hoặc rate limit | **Không biến thành active:false hoặc true** |
| AS read timeout/TLS failure | Không có quyết định token state mới | **Không giả thành revoked/expired** |

Test cần đảm bảo:

- AS outage **không tạo negative cache entry** khiến token U active bị coi revoked trong nhiều phút.
- Negative caching không che giấu **token vừa phát hành nhưng replica chưa đồng bộ** nếu architecture dùng eventual consistency.
- Error classification trong metrics phân biệt **inactive token** với **introspection dependency failure**.
- AS trả HTTP 200 JSON malformed hoặc thiếu boolean `active` được coi **contract error**, không phải active token.

**Fail closed vẫn là nguyên tắc chung khi chưa xác minh được token**, nhưng **“từ chối truy cập” không có nghĩa “AS đã revoke token”**. Assertion về availability và assertion về revocation là hai việc khác nhau.

## 21. Race quan trọng: revoke xảy ra sau khi introspection bắt đầu

Timeline:

```text
t0: RS starts introspection T1
t1: AS reads T1 active:true
t2: AS commits T1 revoked
t3: Revocation event reaches RS; RS cache entry invalidated
t4: AS's old response active:true arrives to RS
t5: RS writes active:true into cache from late response
```

Đây là **revoke-vs-load race**. Nếu yêu cầu chặn gần tức thời, test phải chứng minh **late loader không resurrect cache entry** sau invalidation có hiệu lực.

```mermaid
sequenceDiagram
    autonumber
    participant R as RS cache loader
    participant A as AS
    participant S as Token store
    participant E as Invalidation bus
    R->>A: Introspect T1 (start)
    A->>S: Read T1 active
    S-->>A: active=true, version=7
    Note over S: Revoke now committed, version=8
    S->>E: Event revoke(T1, version=8)
    E-->>R: Invalidate or set tombstone(version=8)
    A-->>R: Late active=true, version=7
    Note over R: Must not insert stale active v7 after tombstone v8
```

Các biện pháp có thể được test:

- **Generation/fencing counter** gắn với cache namespace/token reference.
- **Monotonic state version** từ AS và tombstone có retention phù hợp.
- Loader kiểm generation **trước khi commit cache value**.
- Invalidation và loader được đồng bộ trên cùng cache partition.
- Nếu không có event/version guarantee, **TTL ngắn** là giới hạn staleness bình thường, không tuyên bố zero-lag revoke.

**Sơ đồ version là extension protocol minh họa, không phải RFC 7662 bắt buộc trả state_version**. Khi dùng event bus, cần định nghĩa schema, authorization, ordering, idempotency và replay recovery nội bộ.

## 22. Concurrent revoke: double submit và request đến trong lúc revoke

Kiểm đồng thời:

```text
Thread A: revoke(T1)
Thread B: revoke(T1)
Thread C: introspect(T1)
Thread D: request/orders with T1
```

Các assertion:

1. Revoke A/B không gây token active trở lại hoặc deadlock.
2. AS trả **kết quả theo RFC 7009** mà không tiết lộ token existence; duplicate action idempotent theo contract.
3. Commit state cuối có `revoked_at != null` và **version monotonic** nếu có versioning.
4. Introspection C có thể thấy state trước hoặc sau commit tùy transaction isolation; test phải **định nghĩa linearization/consistency policy**.
5. RS request D bắt đầu xác thực **sau security deadline** không được accept T1.
6. Không có race khiến một **refresh-token rotation** tạo access token mới từ grant đã revoked.
7. Nếu revoke endpoint retry sau client timeout, yêu cầu duplicate không phá state.

**Không bắt mọi request đang chạy trước revoke phải retroactively fail** nếu transaction/application contract chỉ kiểm authentication tại request admission. Với hành động tài chính hoặc long-running jobs, có thể cần **recheck trước commit**; đó là test nghiệp vụ riêng.

## 23. Multi-instance: một pod từ chối không có nghĩa tất cả đều từ chối

Một hệ có ba RS pods:

```text
orders-api-pod-1 (Caffeine local cache)
orders-api-pod-2 (Caffeine local cache)
orders-api-pod-3 (Caffeine local cache)
             |
             v
      AS introspection cluster
```

Khi T1 bị revoke:

- Pod 1 vừa cache T1, TTL còn 1.8s.
- Pod 2 không có entry T1 và AS đã trả inactive.
- Pod 3 đang có in-flight introspection cũ.

Test chỉ gửi một request qua load balancer có thể may mắn vào pod 2 và PASS giả. Phải:

1. **Warm up cache của từng pod** với T1 khi nó còn active.
2. Ghi nhận instance/region trong **test-only response header hoặc tracing có kiểm soát**, không dùng production user identifiers.
3. Commit revoke ở AS, kích hoạt event/bus nếu có.
4. Gửi probes **đến từng pod được phép test trực tiếp** hoặc dùng gateway sticky routing có thể xác minh.
5. Đo **last-accept timestamp của từng pod** đến security deadline.
6. Kiểm cả các pods mới scale lên, pods sau restart và pod bị mất event.
7. Kiểm token U không bị từ chối do một cache invalidation vượt phạm vi.

Nếu không thể route tới từng pod, cần **instrumentation/chaos probe coverage** để biết đã cover tập instances, không báo “mọi pod đều PASS” khi chỉ quan sát một host.

## 24. Multi-region: AS replication lag làm revocation mất hiệu lực tạm thời

Một hệ dùng AS ở hai vùng:

```mermaid
flowchart TB
    C[Client and test probes] --> R1[RS Region A]
    C --> R2[RS Region B]
    R1 --> A1[AS Region A]
    R2 --> A2[AS Region B]
    A1 --> P[(Authoritative token store A)]
    A2 --> Q[(Replica token store B)]
    P -. Replication with lag .-> Q
    S[Revoke request] --> A1
```

Test quan trọng:

```text
t0: T1 active ở cả regions.
t1: AS A commits revoke(T1).
t2: AS B replica lag nên có thể chưa thấy revoke.
t3: RS B gọi AS B, nhận active:true (stale state).
t4: Replication bắt kịp.
t5: RS B phải không tiếp tục accept vượt budget.
```

**Không chỉ assert eventually 401**. Cần biết:

- AS region nào authoritative cho revoke?
- AS replica tối đa trễ bao lâu trước khi phải **từ chối hoặc chuyển qua nguồn đủ mới**?
- RS B có cache `active:true` nhận từ replica stale không, và TTL tính từ lúc nào?
- Khi AS B mất contact primary, có tiếp tục trả positive vô hạn không?
- AS failover/geo-routing có cho đi tới endpoint **trusted, đúng issuer/token-state** hay không?
- Có cơ chế reconcile outbox/event stream sau partition không?

**Nếu chính sách yêu cầu revoke gần tức thời, eventual-consistency replica read không có bảo đảm freshness cần bị thay đổi về kiến trúc**. Một bài test chỉ có thể chứng minh SLO đã chọn trong tập failure modes cụ thể, không làm consistency magically strong hơn.

## 25. Event-driven invalidation: test duplicate, lost, reorder và backlog

Một thiết kế có thể dùng **transactional outbox** ở AS để phát invalidation tới RS caches:

```mermaid
sequenceDiagram
    autonumber
    participant A as AS revoke transaction
    participant DB as Token state + outbox
    participant Q as Durable event bus
    participant R1 as RS cache A
    participant R2 as RS cache B
    A->>DB: Mark revoked and insert outbox atomically
    DB-->>A: Commit
    DB->>Q: Outbox publisher delivers event
    Q-->>R1: Revoke T1 version 9
    Q-->>R2: Delayed / duplicate / reordered
    R1->>R1: Invalidate / apply tombstone
    R2->>R2: Reconcile version and invalidate
```

Ma trận test event:

| Failure injection | Assertion |
| --- | --- |
| Event đến đúng một lần | RS cache T1 được invalidate trong SLO |
| Event đến **2–3 lần** | Idempotent, không rollback trạng thái |
| Event v9 đến trước v8 | Không đưa token từ revoked về active do event cũ |
| Consumer down trong 30 giây | Khi hồi phục, replay/reconcile; không vượt security policy |
| Message vào DLQ | Có alert và cơ chế phục hồi, không lặng im |
| AS commit nhưng publisher lỗi | Outbox giữ event để retry |
| Publisher gửi nhưng ACK mất | Duplicate handled |
| Consumer invalidate trong khi loader cũ chạy | Tombstone/generation chặn stale reinsert nếu contract yêu cầu |
| Event chỉ chứa token record ID | RS tìm key qua trusted index/epoch hoặc TTL; không cần raw token trong bus |
| Client revoke grant G1 có nhiều tokens | Event fan-out/invalidation đúng grant scope |

**Outbox/event schema và monotonic version là thiết kế nội bộ**, không phải phần bắt buộc của RFC 7009 hoặc RFC 7662. Nếu hệ không dùng event stream, test **TTL-based staleness SLO** thay vì giả định phải có Kafka.

## 26. Test phân quyền revoke: Client không được thu hồi token tùy tiện

Một API revoke tưởng đơn giản nhưng có thể tạo **denial-of-service** nếu cho Client A revoke token do Client B phát hành mà không có quyền:

```text
Client A:
    access_token = T_A
Client B:
    access_token = T_B

Client A sends revoke(T_B)

Expected:
    AS checks caller/token ownership or delegated permission.
    T_B must remain active when Client A is unauthorized.
```

**Không kết luận từ status code đơn thuần**: AS có thể trả cùng `HTTP 200` để tránh token enumeration, nhưng **state T_B không được thay đổi**. Test nên:

1. Issuer hai tokens active trong test tenant/client partitions khác nhau.
2. Client A gọi revocation endpoint với `T_B`.
3. AS response có thể không tiết lộ existence.
4. Introspection T_B từ **authorized RS caller** vẫn active.
5. Protected API T_B với đúng audience/scope vẫn được chấp nhận.
6. Audit ghi **unauthorized revocation attempt** mà không log raw token.

Nếu AS policy có **admin revocation privileges**, lập fixture riêng cho admin actor và assert đúng phạm vi, approval/audit, không gộp với Client A thông thường.

## 27. Test scope grant: đổi mật khẩu, user logout, Client disable

Không phải mọi revocation đều bắt đầu bằng `POST /revoke` của Client. Có thể có:

```text
Account password change
User signs out of all devices
Security team disables account
OAuth Client deactivated
Organization membership revoked
Refresh token reuse incident
AS administrator revokes consent/grant
```

Mỗi trigger cần một **state transition test** và **fan-out assertion**:

| Trigger | Hệ thống phải định nghĩa | Test |
| --- | --- | --- |
| Logout thiết bị A | Token/session/grant nào bị revoke? | A bị chặn, thiết bị B chỉ bị chặn nếu policy yêu cầu |
| Logout toàn bộ | Security epoch/grants nào bị hủy? | Mọi affected RS ngừng accept trong SLO |
| Đổi mật khẩu | Có revoke sessions/tokens không? | Theo policy, không mặc định RFC tự làm |
| Disable user | Access tokens/user grants có inactive không? | Introspection/RS end-to-end |
| Disable Client | Tokens cấp trước bị vô hiệu không? | Client/token-state policy |
| Remove tenant membership | Token tenant-bound/multi-membership thay đổi ra sao? | Tenant access chặn, không chỉ token active |
| Refresh family reuse | Gia đình refresh và access tokens có bị vô hiệu? | Family lineage + RS validation |

**Đừng suy “đổi mật khẩu luôn revoke mọi OAuth access token” hoặc “logout chỉ xóa cookie nên đủ”**. Đó là các quyết định AS/application policy cần test và mô tả cụ thể.

## 28. Test grant/family revocation cùng refresh rotation

Một grant G1 có:

```text
G1
 ├─ access token T_orders
 ├─ access token T_billing
 └─ refresh family:
       R1 -> R2 -> R3
```

Giả sử AS chọn policy: khi phát hiện **reuse của refresh token R1 đã rotate**, AS vô hiệu **refresh family và các access tokens dựa trên grant G1**.

Test quy trình:

1. Client hợp lệ dùng R1 xin T_new/R2, AS **atomically** rotate R1→R2.
2. Gọi lại R1 ngoài cửa sổ retry hợp lệ (theo AS policy).
3. AS nhận diện event reuse theo state/lineage, không dựa vào token string formatting.
4. AS xử lý grant/family revoke đúng phạm vi, idempotent.
5. Introspection R2/T_orders/T_billing/T_new (nếu thuộc phạm vi) có state theo policy.
6. Các RS orders/billing ngừng accept affected access tokens theo SLO.
7. Unrelated grant G2 không bị ảnh hưởng.
8. Event/observability không lộ raw refresh token.

**Chú ý:** **Replay detection của refresh rotation không chứng minh ai là attacker**: hai request dùng R1 có thể xuất phát từ race hoặc network retry của Client. Test cần kiểm **AS security response theo contract**, không tự gắn nhãn actor xấu.

**Không áp logic refresh-token family lên repeated use của bearer access token**: một Bearer access token thường được dùng hợp pháp cho nhiều API requests cho tới hết hạn/revoke. Reuse của refresh token đã rotate và reuse của access token là hai mô hình khác nhau.

## 29. Test sender-bound tokens: revoke không thay DPoP/mTLS verification

Với **DPoP-bound opaque access token** (RFC 9449), AS có thể công bố `cnf.jkt` qua introspection. RS cần kiểm **proof theo từng request**:

```text
Token T_dpop:
  active = true
  cnf.jkt = thumbprint(K_client)

Request:
  Authorization: DPoP T_dpop
  DPoP: signed proof JWT
```

Ma trận:

| Token state | DPoP proof | Kỳ vọng |
| --- | --- | --- |
| Active | Chữ ký/binding/`ath`/`htm`/`htu`/freshness/`jti` hợp lệ | Có thể authenticate rồi tiếp tục authorization |
| **Revoked** | Proof hoàn toàn hợp lệ | **Deny** |
| Active | Missing proof | Deny nếu token profile yêu cầu binding |
| Active | Proof sai key | Deny |
| Active | Replay `jti` | Deny theo replay window |
| Revoked | AS timeout sau cache expired | Fail closed, không coi proof là thay thế introspection |

Với **mTLS-bound token (RFC 8705)**, kiểm `cnf["x5t#S256"]` với authenticated Client→RS TLS peer cert; **không nhầm với RS→AS client authentication certificate**. Test revoked token dù certificate đúng, active token sai certificate, và gateway header spoofing.

**Khi một token sender-bound bị revoke, việc chứng minh Client vẫn giữ private key/certificate không làm token active trở lại.** Revocation state và sender binding độc lập.

## 30. Scope, audience, issuer và tenant vẫn phải kiểm sau revocation tests

Một test revoke chỉ có ý nghĩa nếu token ban đầu thực sự đúng cho protected operation:

```text
active = true
issuer = trusted AS
audience contains orders-api
scope contains orders.read
tenant authorization permits target tenant
object owner policy permits order
sender binding valid if required
```

Lỗi test:

```text
T_revoke has aud=billing
Test GET /api/orders/42 with T_revoke -> 401
Revoke T_revoke
Test GET /api/orders/42 with T_revoke -> 401
Conclusion "revocation works"   # SAI!
```

Token ngay từ đầu đã sai audience. Cần **positive control trước revoke**. Thêm các controls:

- Token active đúng issuer nhưng thiếu `orders.read` tạo **403**, không thay test revoke.
- Token active đúng scope nhưng sai tenant/object tạo **403/404**, không thay test revoke.
- Token active đúng auth context nhưng AS caller secret sai có thể tạo **verification unavailable**.
- Token expired tự nhiên bị từ chối mà không cần revoke.
- Token U active và đúng quyền vẫn được chấp nhận sau khi revoke T.

Test không nên chỉ assert HTTP status; hãy assert **lý do ở tầng kiểm, side effects bị chặn và token state ở AS**.

## 31. Tổ chức test pyramid: fake, stub AS, AS thật và chaos

Không có một loại test nào tự đủ cho revocation. Phân tầng:

| Tầng | Công cụ thường dùng | Chứng minh được | Không chứng minh được |
| --- | --- | --- | --- |
| **Unit test token state** | JUnit, fake Clock, state repository | Transition/revoke rules trong AS | HTTP contract, network |
| **Unit test RS policy** | Fake `OpaqueTokenIntrospector` | RS từ chối inactive, không chạy business logic | AS có thật sự revoke hay không |
| **RS HTTP filter integration** | MockMvc/Spring context + fake/stub | Spring Bearer filter, 401 challenge, route permissions | Full AS token lifecycle nếu chỉ fake |
| **AS API contract test** | Real test AS hoặc HTTP stub contract | RFC 7009/7662 request/response, caller auth | RS/DB cache distributed behavior |
| **End-to-end integration** | AS+RS+test data, TLS/client identities | Revoke→introspect→protected request | Nhiều vùng/partition nếu không inject faults |
| **Distributed/fault test** | Containers, network proxy, controlled event delays | TTL, replica lag, outages, propagation SLO | Không chứng minh mọi failure mode chưa được mô phỏng |
| **Production canary/monitoring** | Synthetic safe identities/probes | Triệu chứng thực tế và SLO | Không thay pre-production security tests |

**Spring Security Test `opaqueToken()` post-processor** tạo authentication giả để dễ thử controller/authorization. Nó **có thể bỏ qua introspector và HTTP AS**, nên **không được dùng một test chỉ có `opaqueToken()` để kết luận revocation end-to-end hoạt động**.

**Đừng chạy destructive revoke tests với token của user thật.** Test fixtures thuộc môi trường riêng, có teardown/retention và test credentials được bảo vệ.

## 32. Ví dụ Java: một fake introspector có trạng thái revoke

Để kiểm **đường authentication của RS khi state đổi**, có thể dùng một fake `OpaqueTokenIntrospector`. Mẫu Java 17 dưới đây **không thay thế AS**; nó mô phỏng phản hồi active→inactive:

```java
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.oauth2.core.DefaultOAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

public final class RevocableFakeIntrospector
    implements OpaqueTokenIntrospector {

  public static final String TEST_TOKEN = "otk-test-revocable-1";

  private final AtomicBoolean revoked = new AtomicBoolean(false);
  private final AtomicInteger calls = new AtomicInteger();
  private final Instant expiresAt;

  public RevocableFakeIntrospector(Clock clock) {
    this.expiresAt = Instant.now(clock).plusSeconds(600);
  }

  public void revoke() {
    revoked.set(true);
  }

  public void reset() {
    revoked.set(false);
    calls.set(0);
  }

  public int callCount() {
    return calls.get();
  }

  @Override
  public OAuth2AuthenticatedPrincipal introspect(String rawToken) {
    calls.incrementAndGet();
    if (!TEST_TOKEN.equals(rawToken) || revoked.get()) {
      throw new BadOpaqueTokenException("Inactive test access token");
    }

    return new DefaultOAuth2AuthenticatedPrincipal(
        "test-user-17",
        Map.of(
            "sub", "test-user-17",
            "iss", "https://auth.example.test",
            "aud", List.of("https://orders.example.test"),
            "scope", "orders.read",
            "exp", expiresAt),
        List.of(new SimpleGrantedAuthority("SCOPE_orders.read")));
  }
}
```

Đây là **test double**:

- `AtomicBoolean` mô phỏng authoritative state chuyển từ active sang revoked.
- `TEST_TOKEN` chỉ là credential **synthetic**.
- Không có HTTP, database, grant state hoặc caller authentication.
- `reset()` dùng khi test fixture cần trạng thái độc lập; **không tồn tại API “unrevoke” này ở AS production**.
- Cần **cấu hình SpringFilterChain để dùng bean này**; chỉ tạo object trong test mà không nối vào filter là vô dụng.
- Nếu có positive cache ở RS, fake revoke **không tự invalidate cache**, vì đó chính là tình huống cần test riêng.

**Không dùng code fake này trong production profile**; giới hạn bean vào test scope/`@TestConfiguration` và bảo đảm startup production không thể chọn nó qua một header hoặc Client input.

## 33. Spring MockMvc: kiểm đường Bearer thật với fake introspector

Ví dụ **test skeleton dùng Spring Boot 3.x/Security 6.x**, giả định application có bean `OpaqueTokenIntrospector` được inject vào API `SecurityFilterChain`. Trong test scope, **đăng ký đúng một fake bean** có kiểu con triển khai `OpaqueTokenIntrospector`:

```java
@TestConfiguration
class SingleIntrospectorTestConfig {
  @Bean
  @Primary
  RevocableFakeIntrospector revocableFakeIntrospector() {
    return new RevocableFakeIntrospector(Clock.systemUTC());
  }
}
```

Spring security configuration của RS cần nhận đúng bean đó qua dependency injection, ví dụ (thêm imports Spring phù hợp trong ứng dụng):

```java
@Bean
SecurityFilterChain apiChain(
    HttpSecurity http,
    OpaqueTokenIntrospector introspector) throws Exception {
  return http
      .securityMatcher("/api/**")
      .authorizeHttpRequests(auth -> auth
          .requestMatchers("/api/orders/**")
              .hasAuthority("SCOPE_orders.read")
          .anyRequest().denyAll())
      .oauth2ResourceServer(oauth2 -> oauth2
          .opaqueToken(opaque -> opaque.introspector(introspector)))
      .build();
}
```

Trong một test HTTP qua MockMvc:

```java
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.hamcrest.Matchers.containsString;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest
@AutoConfigureMockMvc
@Import(SingleIntrospectorTestConfig.class)
class RevocationFilterIntegrationTest {
  @Autowired MockMvc mvc;
  @Autowired RevocableFakeIntrospector fake;

  @BeforeEach
  void beforeEach() {
    fake.reset();
  }

  @Test
  void previouslyValidTokenIsRejectedAfterRevocation() throws Exception {
    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + RevocableFakeIntrospector.TEST_TOKEN))
        .andExpect(status().isOk());

    fake.revoke();

    mvc.perform(get("/api/orders/42")
            .header(HttpHeaders.AUTHORIZATION,
                "Bearer " + RevocableFakeIntrospector.TEST_TOKEN))
        .andExpect(status().isUnauthorized())
        .andExpect(header().string(
            HttpHeaders.WWW_AUTHENTICATE,
            containsString("invalid_token")));
  }
}
```

**Điều kiện để test trên chạy:** Có **`/api/orders/42` Controller fixture trả 200**, Spring MVC/Security test dependencies, route/service ownership policy tương thích, security chain đúng, và không có production introspector bean khác được **explicitly wired** vượt qua test bean. Test này kiểm **RS authentication filter và fake state transition**, **không kiểm RFC 7009 endpoint hoặc AS token store thực**.

**Sửa dễ mắc:** Trong dự án đã có nhiều `OpaqueTokenIntrospector` candidates hoặc custom security chain explicit-wired delegate, `@Primary`/`@Qualifier` phải được thiết kế nhất quán và test phải chứng minh chính fake bean được gọi. **Không đăng ký đồng thời nhiều bean `@Primary` cùng assignable cho `OpaqueTokenIntrospector`**. Với test có cache, reset/flush giữa tests hoặc tách context để tránh state leak.

## 34. RFC 7009/7662 HTTP contract test với test AS thật

Để kiểm AS thực sự xử lý revoke, dùng **AS instance trong môi trường test** với grant/token state có thể reset qua **test administration API** được bảo vệ. Một kịch bản test có thể:

```text
1. POST /oauth2/token hoặc controlled test issuance
   -> receive synthetic access token T1
2. POST /oauth2/introspect T1 as rs-orders
   -> HTTP 200, active=true
3. GET /api/orders/42 T1
   -> success after scope/object checks
4. POST /oauth2/revoke token=T1 as authorized Client
   -> HTTP 200
5. Query AS state/admin trace for authoritative revoke commit
   -> committed state version
6. POST /oauth2/introspect T1 as rs-orders
   -> HTTP 200, active=false once visibility contract holds
7. GET /api/orders/42 T1
   -> 401 Bearer invalid_token within RS propagation budget
8. POST /oauth2/revoke T1 again
   -> idempotent 200, still inactive
9. Introspect and call unrelated token U
   -> remains active and accepted
```

### HTTP/CLI minh họa với credentials giả

```bash
# Chỉ dùng trên test AS với synthetic credentials.
# Trong thực tế phải tránh command-line secret/history và debug output
# có raw token trong logs/artifacts; dùng secret injection an toàn.

curl --silent --show-error --fail-with-body \
  --user "rs-orders:<TEST_SECRET>" \
  --data-urlencode "token=otk_test_T1" \
  --data-urlencode "token_type_hint=access_token" \
  "https://auth.test.example/oauth2/introspect"

curl --silent --show-error --fail-with-body \
  --user "test-client:<TEST_SECRET>" \
  --data-urlencode "token=otk_test_T1" \
  --data-urlencode "token_type_hint=access_token" \
  "https://auth.test.example/oauth2/revoke"
```

**Đây là hướng dẫn minh họa thao tác API, không phải một CI script production-ready.** Tùy curl version `--fail-with-body` có thể không sẵn, và cần xem xét token endpoint authorization flow/Client authentication của AS đang dùng. **Không truyền actual secret qua command line trong môi trường chia sẻ**, tránh shell history/process inspection/CI log.

Nếu test AS chỉ là **WireMock/mock HTTP**, bạn có thể kiểm RS response cho từng trạng thái, nhưng **không chứng minh AS database thay đổi khi revoke** trừ khi stub có state-machine thiết kế riêng. Tốt nhất tách **AS contract integration** với **RS filter integration**, và có ít nhất một E2E test dùng AS state thực.

## 35. Fault injection: AS outage không được xem là token đã revoke

Một bài test `revoke(T1)` rồi RS trả 401 có thể **PASS giả** nếu AS đang down và RS đã gộp mọi lỗi introspection thành `invalid_token`. Để tránh, kiểm các sự cố riêng:

| Sự cố bơm vào | Dấu hiệu mong đợi | Assertion bảo mật |
| --- | --- | --- |
| AS trả `active:false` | Token không active | Reject, Bearer `invalid_token` theo profile |
| AS read timeout trước byte đầu | Không có token state response | Fail closed, không ghi “revoked” |
| AS gửi response nhỏ giọt vượt total deadline | Deadline/cancellation | Không tự accept stale cache |
| TCP connect timeout | Không kết nối được | Fail closed, bounded retries |
| TLS verification failure | Không xác thực được AS endpoint | Không bỏ TLS để fallback |
| AS HTTP 401 do RS caller secret sai | Caller auth failure | Không coi user token revoked |
| AS HTTP 429 | Rate limit | Retry theo budget/jitter, không stampede |
| AS HTTP 500/503 | Dependency failure | Không cache active/inactive giả |
| AS trả 200 JSON thiếu `active` | Contract violation | Không mặc định active:true |
| AS trả `active` là string | Invalid type | Reject, không tự ép kiểu tùy tiện |
| Redis/cache L2 outage | Cache dependency failure | Gọi AS nếu được; nếu không fail closed |
| Token-store replica lag | Stale state risk | Đo propagation, không vượt revoke SLO |
| Event bus partition | Delayed invalidation | TTL/tombstone/recovery theo policy |
| AS revoke request timed out | Client không biết đã commit hay chưa | Retry idempotent theo protocol, verify state sau recovery |
| T1 revoked, U vẫn active | Scope đúng | T1 reject và U success |

**Kết quả HTTP status của RS khi AS không sẵn sàng tùy ứng dụng/Spring version.** Có thể thiết kế `503 verification_unavailable` khi custom handler phân biệt dependency error, nhưng **không khẳng định mọi Spring Resource Server mặc định trả 503**. Test phải assert **mã thực tế theo hợp đồng của hệ thống** và tuyệt đối không cho protected Controller chạy khi verification chưa được xác nhận.

### Không giả định read timeout là total deadline

`Read timeout` của HTTP client blocking thường giới hạn **thời gian chờ đọc một khoảng I/O**, không luôn là toàn bộ request deadline. Test nên bơm cả:

```text
Case A — slow first byte:
  AS accepts connection, waits longer than read timeout,
  then sends JSON.

Case B — slow-drip:
  AS sends one byte/chunk before each read timeout boundary,
  but total response lasts longer than API deadline.

Case C — pool saturation:
  Requests wait for HTTP connection pool slot before reading.
```

Kết quả cần chứng minh **connect/read/pool/total budgets** thực sự được áp dụng bởi HTTP client mà introspector sử dụng. Đừng tự tăng positive cache TTL khi AS chậm nếu nó vượt **revocation SLO**.

## 36. Ma trận kiểm thử revocation đầy đủ

Các nhóm dưới đây dùng **token synthetic**, AS/RS configs kiểm soát được và **assert theo contract**. Một số case chỉ áp dụng khi hệ có grant families, distributed cache, multi-region hoặc sender-constrained token.

| ID | Scenario | Kỳ vọng chính |
| --- | --- | --- |
| RV01 | T1 active đúng audience/scope trước revoke | AS active=true, RS 200 với object policy đạt |
| RV02 | Client được phép gọi revoke(T1) | RFC 7009 200, AS commit state |
| RV03 | Introspect T1 sau revoke/visibility | HTTP 200 + `active:false` |
| RV04 | Protected API với T1 sau security deadline | Reject, thường 401 `invalid_token` |
| RV05 | Revoke T1 lần thứ hai | Idempotent; token không active trở lại |
| RV06 | Revoke token unknown | RFC 7009 success response tránh token enumeration |
| RV07 | Missing `token` parameter | `invalid_request` theo revocation endpoint contract |
| RV08 | Invalid `token_type_hint` | AS không tin hint làm token type |
| RV09 | Wrong hint nhưng token thật T1 | Tìm đúng token nếu AS hỗ trợ type đó |
| RV10 | Unsupported token type | `unsupported_token_type` khi AS dùng RFC error |
| RV11 | RS caller introspects token revoked | Không có positive authentication |
| RV12 | Client A revoke token B không được quyền | B vẫn active theo AS authorization policy |
| RV13 | Admin được phép revoke B | B inactive; audit actor/purpose |
| RV14 | Confidential Client authentication fail | Không mutate token state |
| RV15 | HTTP 200 revoke nhưng AS persistence failed | Test transaction integrity/không báo success sai |
| RV16 | Hai revoke calls đồng thời | Terminal revoked, không hồi active |
| RV17 | Revoke response lost sau DB commit | Client retry không tạo state sai |
| RV18 | Revoke access token, refresh token liên quan | Theo AS token/grant cascade policy |
| RV19 | Revoke refresh token R1 | R1 không thể refresh, access tokens theo contract |
| RV20 | Revoke grant G1 chứa T1/T2 | Affected tokens inactive trong SLO |
| RV21 | Revoke G1 không ảnh hưởng unrelated G2 | U vẫn valid |
| RV22 | Refresh family R1→R2 reuse | Revoke family theo policy, không suy actor |
| RV23 | T1 hết `exp` tự nhiên không có revoke | Expired, phân biệt khỏi explicit revoke |
| RV24 | Revoke T1 khi `exp` còn 10 phút | Revocation chặn trước natural expiry |
| RV25 | T1 revoked rồi clock quay lùi | Không active lại |
| RV26 | Positive cache hit trước revoke | Baseline cache warm |
| RV27 | Cache positive còn TTL sau revoke | Staleness trong security budget |
| RV28 | Cache hết TTL, AS trả inactive | Reject |
| RV29 | Cache hết TTL, AS timeout | Fail closed, không stale positive |
| RV30 | `expireAfterAccess` reset TTL token revoked | Hard cap/TTL test phát hiện lỗi |
| RV31 | Cache key chỉ là `sub` | Test phát hiện trộn state token T1/U |
| RV32 | Cache HMAC key rotation | Cold misses không làm allow revoked |
| RV33 | RS cache loader response active cũ đến sau revoke event | Fencing/tombstone hoặc TTL policy chặn resurrect |
| RV34 | Invalidation event duplicated | Idempotent |
| RV35 | Invalidation event out of order | State version không đi lùi |
| RV36 | Event lost/consumer down | Replay/reconcile/TTL giữ SLO |
| RV37 | AS outbox publisher fail | Transaction outbox còn event để retry |
| RV38 | RS pod A/B/C mỗi pod warm cache | Mọi pod reject trong SLO |
| RV39 | RS pod mới scale lên sau revoke | Không nhận active stale từ shared cache |
| RV40 | AS Region B replica lag | Không vượt regional staleness policy |
| RV41 | AS Region B partition khỏi primary | Fail-closed hoặc read-consistency policy đúng |
| RV42 | AS trusted failover | Issuer/state consistency không bị đánh tráo |
| RV43 | AS HTTP 200 missing `active` | Contract violation, không accept |
| RV44 | AS HTTP 401 do RS secret sai | Dependency error, không coi T1 revoked |
| RV45 | AS 5xx/read/connect timeout | Fail closed và phân loại vận hành |
| RV46 | AS returns active true nhưng wrong issuer/aud | Reject dù token chưa revoked |
| RV47 | Token active thiếu required scope | 403, không nhầm revoke |
| RV48 | Token active sai tenant/object owner | 403/404 policy, không nhầm revoke |
| RV49 | DPoP-bound T1 active và proof đúng | Được xác thực đúng profile |
| RV50 | DPoP-bound T1 revoked nhưng proof đúng | Reject token revoked |
| RV51 | mTLS-bound T1 revoked nhưng certificate đúng | Reject |
| RV52 | Sender proof sai khi T1 còn active | Reject binding, không chứng minh revoke |
| RV53 | `Client→RS` không có Bearer credential | 401 challenge, không gọi là revoked |
| RV54 | Revoke T1 dùng Client credentials không được phép | Không thay state T1 |
| RV55 | AS revocation endpoint bị 429/503 | Client retry có hạn, không giả đã revoke |
| RV56 | Real request đang xử lý khi revoke commit | Theo operation admission/commit policy |
| RV57 | WebSocket/stream dài sau revoke | Re-auth/termination theo hợp đồng |
| RV58 | Background job giữ token cũ | Không tự tiếp tục vượt delegation policy |
| RV59 | Raw bearer/refresh token xuất hiện trong logs/test artifacts | Security test phải FAIL |
| RV60 | API side effect vẫn xảy ra sau revoked token rejection | Test FAIL, rollback security path |
| RV61 | Two RSocket/gRPC/HTTP API transports | Mỗi transport enforce revocation contract |
| RV62 | AS clock skew, RS local clock sai | Token policy không bypass state/expiry |
| RV63 | Custom Spring filter chain không dùng target introspector | Integration test phát hiện |
| RV64 | MockMvc `opaqueToken()` trả principal giả | Không được coi là E2E revocation evidence |

**Tối thiểu cho bản phát hành đầu tiên**: RV01–RV06, RV11–RV12, RV16–RV17, RV23–RV30, RV38, RV43–RV48, RV59–RV60, RV63–RV64. Sau đó mở rộng theo những tính năng đang triển khai (grant families, event bus, sender binding, multi-region).

**Quy tắc chứng cứ:** Nêu rõ với mỗi case có bao nhiêu tầng thực chạy. Một unit test fake introspector không được gắn nhãn “AS RFC7009 conformance”. Một bài AS contract test không được gắn nhãn “toàn bộ RS pods đã chặn token”.

## 37. Case study: token đã revoke vẫn đọc được đơn hàng qua cache pod B

### 37.1. Hệ thống và yêu cầu

Một nền tảng SaaS giả định có:

- **AS:** `https://auth.example.test`, nguồn token-state có thẩm quyền.
- **RS:** `orders-api` trên 6 pods ở 2 regions.
- **Opaque access token:** sống tối đa 10 phút; `aud=orders`, `scope=orders.read`.
- **Introspection:** RS gọi AS theo RFC 7662 bằng RS caller credentials riêng.
- **Local cache:** Caffeine positive introspection TTL tối đa 3 giây.
- **Event bus:** AS outbox phát invalidation khi revoke token/grant.
- **Business authorization:** bắt buộc tenant và owner của order.
- **Revocation SLO:** không RS nào chấp nhận request xác thực mới với token T sau **5 giây tính từ AS commit revoke** trong điều kiện SLO đã công bố.

**Sự cố:** Security team revoke token T1 khi user mất thiết bị. T1 vẫn đọc được một order tại region B **7 giây sau commit**, dù introspection AS region A đã trả `active:false`.

### 37.2. Dấu vết điều tra

```text
10:00:00.000 AS primary commit revoke(T1), version=9
10:00:00.120 outbox publishes revoke event
10:00:00.310 orders-api pod-A invalidates T1
10:00:00.450 orders-api pod-B receives revoke event
10:00:00.460 pod-B removes cached entry
10:00:00.510 delayed introspection response started before commit:
             active=true, snapshot_version=8
10:00:00.520 pod-B cache loader writes active=true
10:00:07.050 pod-B still accepts T1
```

Đây là **test scenario giả định**, không phải trace chuẩn OAuth. Trường `snapshot_version` là metadata nội bộ tùy hệ, không phải field bắt buộc của RFC 7662.

**Root causes có thể kết hợp:**

1. Revoke event đã xóa entry nhưng **không bảo vệ khỏi in-flight loader ghi lại state cũ**.
2. Cache dùng `expireAfterAccess(3s)` nên mỗi access liên tục **reset TTL**, kéo dài positive snapshot.
3. Test cũ chỉ gửi một request sau revoke qua load balancer, tình cờ vào pod-A đã từ chối.
4. Metrics gộp `active:false` và AS timeout thành `invalid_token`, làm thiếu dữ liệu điều tra.

### 37.3. Regression test tối thiểu phải chặn lỗi

```mermaid
sequenceDiagram
    autonumber
    participant T as Test orchestrator
    participant A as AS primary
    participant L as Pod B cache loader
    participant E as Event bus
    participant C as Pod B cache
    T->>L: Start introspection T1, hold AS result
    L->>A: Read state active before revoke
    T->>A: Revoke T1, await authoritative commit
    A->>E: Publish revoke version 9
    E-->>C: Invalidate / tombstone T1 version 9
    T->>L: Release delayed active=true version 8
    L->>C: Attempt cache write
    Note over C: Drop stale write; no active resurrect
    T->>C: Request T1 after security deadline
    C-->>T: No valid positive entry
```

**Test recipe:**

1. Cấp T1 đủ quyền và còn hạn ít nhất 5–10 phút.
2. Warm up each pod; test baseline 200.
3. Inject **barrier/latch** sau AS state read trước khi response về RS, thay vì phụ thuộc network sleep ngẫu nhiên.
4. Commit revoke và đợi event invalidate/tombstone theo contract.
5. Release delayed loader; verify không ghi lại `active:true` nếu version cũ.
6. Probe **pod-B, các pods khác và regions** đến security deadline.
7. Verify AS introspection T1 trả inactive từ authoritative source.
8. Verify unrelated token U vẫn active và route thành công.
9. Verify no business write/read side effect với T1 sau deadline.
10. Verify cache TTL thật sự là **expire-after-write/per-entry hard cap**, không auto-extend vì access.

Nếu architecture **không có version/tombstone**, test vẫn phải chứng minh eventual fail trong TTL bound và **không tuyên bố chặn tức thì**. Thay vì sửa assert thành “7 giây cũng được”, cần đối chiếu với SLO đã được duyệt.

### 37.4. Bài học từ case study

Một test `POST /revoke → 200` và một test `AS /introspect → active:false` có thể **cùng PASS**, trong khi RS cache **vẫn cho phép token revoked**. Revocation là thuộc tính **end-to-end của hệ thống phân tán**, không chỉ của AS. Mọi test cần chỉ rõ **tầng AS state, cache, RS authentication và business authorization** đã được xác minh đến đâu.

## 38. Observability và quyền riêng tư khi test revocation

Revocation tests có thể vô tình làm lộ **access token, refresh token, RS caller credential và user metadata** nếu ghi raw HTTP request/response vào CI artifacts.

### 38.1. Log một sự kiện test an toàn

```json
{
  "test_run_id": "revocation-ci-2027-001",
  "scenario": "revoke-cache-pod-b",
  "issuer_ref": "as-primary-test",
  "resource_server": "orders-api",
  "region": "region-b",
  "instance_ref": "pod-b",
  "token_test_ref": "fixture-T1",
  "as_state_version": 9,
  "decision": "DENY",
  "reason_class": "REVOKED_CONFIRMED",
  "request_id": "req-82b2",
  "latency_ms": 140
}
```

Đây là **test audit schema minh họa**, không phải RFC. `token_test_ref` là **ID fixture không dùng như access token**, không phải raw token và không mặc định là HMAC fingerprint toàn cục có thể theo dõi user.

**Không ghi**:

- HTTP `Authorization: Bearer ...` hoặc `Authorization: Basic ...` thật.
- `refresh_token` form value, DPoP proof, Client private keys.
- HMAC key hoặc cache key có thể dùng để correlate production users rộng rãi.
- Email, subject/name, tenant metadata không cần thiết trong CI reports.
- Full heap dump/Redis dump/token-store row có secrets.

### 38.2. Metrics giúp phân biệt revocation và outage

| Metric tên ví dụ | Mục đích |
| --- | --- |
| `as_revocation_request_total` | Count revocation API attempts by caller class/outcome |
| `as_revocation_commit_total` | Count authoritative state commits |
| `as_introspection_inactive_total` | Token inactive theo AS response, không tự suy reason |
| `rs_invalid_token_total` | Bearer token rejected ở protected API |
| `rs_introspection_unavailable_total` | Timeout/5xx/Caller auth failure |
| `rs_positive_cache_hit_total` | Theo dõi cache usage |
| `rs_cache_invalidation_total` | Received and processed revoke events |
| `rs_cache_stale_write_dropped_total` | Revoke-vs-load fencing works |
| `revoke_commit_to_last_accept_ms` | End-to-end propagation observations |
| `as_replica_lag_ms` | Region consistency risk |
| `refresh_reuse_detected_total` | Refresh rotation/family-specific events |
| `rs_protected_side_effect_after_revoke_total` | High-severity regression signal, nếu đo được |

Các metric names **không phải Spring/Micrometer built-ins**. Tránh label theo raw token, `sub`, email, grant ID hoặc tenant ID tùy ý vì **high cardinality/privacy**; dùng issuer alias, region, RS, outcome class và low-cardinality config version.

### 38.3. Báo cáo test cần mô tả bằng chứng

Một report có ích:

```text
Scenario ID: RV38 multi-pod revocation
AS source-of-truth commit: verified
AS introspection active:false: verified
RS pod-A: rejected by 0.9s
RS pod-B: rejected by 1.8s
RS pod-C: rejected by 2.7s
SLO 5.0s: PASS for tested instances/conditions
Unrelated token U: accepted
AS outage: not triggered in this scenario
Raw tokens in logs/artifacts: none detected
Coverage limitation: this run did not simulate region-wide partition
```

**Không ghi “guaranteed revocation under all failures” từ một lần test.** Liệt kê những gì đã đo, chưa đo và phiên bản cache/policy/infrastructure.

## 39. Checklist production và runbook khi phát hiện revoke chưa có hiệu lực

### 39.1. Checklist trước release

| Kiểm tra | Tiêu chí PASS |
| --- | --- |
| Test tokens có entropy/lifetime đúng profile? | Issued từ AS test với exp trong tương lai |
| AS revoke endpoint đúng RFC 7009? | 200 success/idempotence, xử lý caller và unknown token |
| AS token-state commit atomic? | DB transaction/revoke state test |
| Access vs refresh vs grant scope xác định? | Contract fixture và cascade tests |
| AS introspection active sau/before revoke đúng? | RFC 7662 authorized-caller tests |
| `active:false` không bị ép thành expired reason? | Response/error classification tests |
| RS protected route chặn revoked token? | Real Bearer header filter integration |
| Có assert positive control trước revoke? | Baseline 200 + service invoked |
| Có unrelated token U control? | U vẫn active và allowed |
| AS timeout không bị coi revoked? | Fault injection with typed errors |
| Cache TTL cap bởi exp/revoke policy? | Fake Clock/Ticker tests |
| Cache expired không stale-if-error? | AS unavailable after TTL test |
| Cache `expireAfterAccess` không prolong state? | Repeated-hit expiry tests |
| Invalidation events có authenticated origin? | Producer/consumer ACL tests |
| Event duplicate/reorder/loss xử lý? | Chaos tests + recovery |
| Revoke vs in-flight loader race xử lý? | Deterministic barrier test |
| Multi-pod/region coverage có thực? | Direct probe/trace instance matrix |
| Replica lag không phá revoke budget? | Region failure tests |
| HMAC cache key không lộ raw token? | Cache dump synthetic inspection |
| Cache write access được bảo vệ? | Redis ACL/integrity review |
| Sender-binding vẫn enforce per request? | DPoP/mTLS negative tests |
| Tenant/audience/scope/object rights vẫn enforce? | Cross-boundary negative tests |
| Client không refresh/retry vô hạn? | Refresh rotation, timeout, idempotence tests |
| Spring bean/`SecurityFilterChain` đúng? | Verify actual introspector in HTTP integration |
| CI report không chứa token/secrets? | Redaction and artifact scan |
| SLO được đo từ commit đến last-accept? | Definition + instrumentation reviewed |
| Có runbook thu hồi khẩn và rollback? | Operational owner/sign-off |

### 39.2. Khi AS báo revoke thành công nhưng RS vẫn chấp nhận T1

**Bước 1 — Khoanh vùng:**

1. Xác minh Client/admin caller có quyền revoke và **AS đã commit** state T1/grant phù hợp; **HTTP 200 riêng không đủ**.
2. Gọi introspection qua **authorized test RS caller** vào AS authoritative endpoint để biết `active` sau commit.
3. Phân biệt T1 revoked với token khác T2 cùng subject nhưng grant/token riêng.
4. Xác định **RS pods, regions, cache namespaces, policy versions** còn chấp nhận.

**Bước 2 — Xác định stale path:**

5. Kiểm **positive cache remaining TTL** và có dùng `expireAfterAccess` reset hay không.
6. Kiểm **in-flight introspection** hoàn tất sau revoke, event invalidation đã đến chưa và có tombstone/fencing không.
7. Kiểm **AS replica lag, cache L2 replication, regional failover** có đọc state quá cũ không.
8. Kiểm **JWT/opaque mixed-mode routing**: có route không đi qua introspection hay không.
9. Kiểm **Spring SecurityFilterChain** đúng introspector/bean đang dùng; đừng test nhầm mock bean.

**Bước 3 — Contain mà không fail-open:**

10. Nếu staleness vượt budget, có thể **flush affected cache namespace, giảm TTL hoặc buộc online validation** trên routes liên quan theo phương án đã review.
11. Khi AS không thể xác minh, **fail closed**; không cho qua chỉ vì token từng active.
12. Không cho user/Client gửi raw Bearer token vào incident ticket, Slack hoặc logs.
13. Nếu khả năng lộ token/caller secret, xử lý **secrets/token/grant revocation theo phạm vi bằng chứng**, không chỉ rotate HMAC cache key.

**Bước 4 — Regression và phục hồi:**

14. Tạo deterministic test cho đúng race/region/secret/version đã gây sự cố.
15. Chạy **positive control T1 trước revoke và unrelated token U sau revoke** để loại false positives.
16. Kiểm mọi RS route/transport áp dụng auth (HTTP, worker, WebSocket theo design).
17. Đo từ **AS commit đến last-accept**, với clock uncertainty và SLO được định nghĩa.
18. Cập nhật AS–RS contract, event recovery, cache TTL, metrics và test suite.

### 39.3. Anti-pattern phải loại bỏ

1. **“POST /revoke trả 200 nghĩa mọi RS đã chặn.”** Không: còn propagation/cache.
2. **“Token unknown nên revoke trả 404.”** Thường trái RFC 7009 privacy semantics.
3. **“Revoke access token luôn revoke tất cả refresh tokens.”** Tùy AS policy và RFC semantics.
4. **“Revoke refresh token không cần kiểm access tokens cùng grant.”** Cần test contract cascade nếu được hỗ trợ.
5. **“T1 bị 401 trước revoke nhưng test sau revoke vẫn PASS.”** False positive.
6. **“Không có control U cũng đủ.”** Không: có thể mọi token bị outage.
7. **“`active:false` chỉ có nghĩa token revoked.”** Không: unknown/expired/caller policy.
8. **“AS HTTP 401 do RS credential sai chứng minh T1 revoked.”** Không.
9. **“AS timeout nghĩa token inactive.”** Không có bằng chứng state, dù RS phải fail closed.
10. **“RS HTTP 403 sau revoke chứng minh token authentication thất bại.”** Không: có thể thiếu scope.
11. **“Token tự expired trong test không quan trọng.”** Có thể che bug revoke.
12. **“Một request tới load balancer chứng minh mọi pods đều reject.”** Không.
13. **“Hai regions cùng chung tên database nghĩa cùng trạng thái tức thời.”** Không: replication lag.
14. **“Cache hit có `active:true` đáng tin vô hạn khi AS down.”** Fail-open.
15. **“`expireAfterAccess` là tối ưu vô hại.”** Có thể prolong stale positive.
16. **“Delete cache đủ ngăn in-flight loader ghi lại.”** Không nếu thiếu fencing/tombstone.
17. **“Event bus bảo đảm invalidate tức thời.”** Không: lag, loss, reorder, duplicate.
18. **“Refresh reuse luôn chứng minh có attacker.”** Không: có thể race/lost response.
19. **“Repeated bearer access token use tự bị coi là refresh-token reuse.”** Không.
20. **“DPoP proof hợp lệ làm token revoked active trở lại.”** Không.
21. **“mTLS certificate đúng cho phép bỏ introspection state.”** Không.
22. **“Dùng mock `opaqueToken()` là E2E test RFC 7009.”** Không.
23. **“Dùng fixed sleep 5 giây là đã đo SLO 5 giây.”** Không có last-accept trace.
24. **“Mọi request đang xử lý phải bị rollback ngay lúc revoke.”** Cần operation policy.
25. **“Có thể log token thật để so sánh nhanh.”** Không: token là credential.
26. **“Test chỉ cần status != 200.”** Không: cần layer, challenge và no side effects.
27. **“Nếu AS outage, trả 401 expired để Client refresh liên tục.”** Sai semantics, có thể gây storm.
28. **“RS cache key theo `sub` là đủ.”** Không: access tokens có state khác nhau.
29. **“Chỉ test primary region là đủ.”** Không khi RS/AS multi-region.
30. **“Green test suite nghĩa đã QA mọi security policy.”** Không: coverage và assumptions cần nêu rõ.

## 40. Câu hỏi tự kiểm tra, bài tập thiết kế và ghi nhớ

### 40.1. Câu hỏi tự kiểm tra

1. Kiểm thử revocation của một opaque access token khác gì so với chỉ kiểm một HTTP response của AS?
2. RFC 7009, RFC 7662 và RFC 6750 đóng vai trò khác nhau như thế nào?
3. Vì sao `POST /revoke` trả HTTP 200 không chứng minh token từng tồn tại hoặc đã bị mọi RS từ chối?
4. Theo RFC 7009, vì sao token unknown thường vẫn nhận cùng HTTP 200?
5. `token_type_hint` có được coi là chứng minh token type không?
6. Khi AS không hỗ trợ revocation một token type, error nào có thể được dùng theo RFC 7009?
7. Khi Client A muốn revoke token của Client B, nên kiểm gì ngoài HTTP status?
8. Revoke access token và revoke refresh token có tác động cascade nào theo AS policy/RFC guidance?
9. Vì sao test refresh token `invalid_grant` chưa chứng minh access token đã bị revoke?
10. Trước khi test revoke T1, vì sao phải chứng minh T1 **đang được orders-api chấp nhận hợp lệ**?
11. Vì sao cần token U không liên quan để làm positive control sau revoke?
12. `active:false` từ introspection có chứng minh riêng nguyên nhân revocation không?
13. `active` field có phải bắt buộc trong introspection successful response không?
14. Một HTTP 401 của **AS introspection caller** khác gì HTTP 401 của **RS Bearer token**?
15. Token `aud=billing` gọi orders sau revoke có phải revocation test tốt không? Vì sao?
16. Token có scope `orders.read` nhưng bị từ chối route refund bằng 403 có nói gì về revoke không?
17. Khi token T1 expired tự nhiên trong lúc test, false positive nào có thể xảy ra?
18. Revocation SLO cần xác định bắt đầu từ mốc nào và kết thúc ở quan sát nào?
19. Vì sao một lần kiểm 401 sau `Thread.sleep(5000)` không đủ chứng minh SLO 5s?
20. Vì sao cần phân biệt **request bắt đầu xác thực sau revoke** với response của request bắt đầu trước revoke?
21. AS commit revoke ở region A nhưng AS region B đọc replica chậm có thể gây gì?
22. Khi mỗi RS có Caffeine cache riêng, probe một pod qua load balancer có chứng minh mọi pods chặn token không?
23. Tại sao `expireAfterAccess` có thể khiến token revoked được chấp nhận quá lâu?
24. Positive introspection cache TTL phải bị giới hạn bởi những đại lượng nào?
25. AS timeout khi cache entry đã expired: RS phải xử lý ra sao, và đây có phải bằng chứng revoked không?
26. Vì sao không negative-cache AS HTTP 5xx như `active:false`?
27. **Revoke-vs-load race** diễn ra khi nào và tombstone/generation có thể chặn ra sao?
28. Vì sao event invalidate bị duplicate/reorder không được đưa state về phiên bản cũ?
29. Transactional outbox giúp giảm failure mode nào?
30. Nếu event chỉ chứa token record ID nhưng RS cache key là HMAC(token), cần chiến lược invalidation gì?
31. Một Client mất response revoke sau khi AS commit thì retry cần tính idempotency thế nào?
32. Replay detection ở refresh-token rotation khác repeated-use Bearer access token như thế nào?
33. DPoP proof ký hợp lệ có khiến token đã revoke được chấp nhận không?
34. Client mTLS certificate đúng nhưng AS introspection trả inactive: RS làm gì?
35. Khi Spring Test dùng `opaqueToken()` post-processor, những tầng nào có thể chưa được kiểm?
36. Một test fake `OpaqueTokenIntrospector` có chứng minh RFC 7009 endpoint thật làm việc không?
37. Để kiểm HTTP Bearer challenge sau revoke trong MockMvc, cần assert gì ngoài status?
38. Những log/CI artifacts nào dễ làm lộ raw bearer hoặc refresh token trong lúc debug test?
39. Nếu AS outage nhưng RS vẫn reject T1, có thể nói revocation propagation đã PASS không? Vì sao?
40. Trong case study pod B, vì sao AS trả inactive nhưng RS vẫn cho phép T1 sau security deadline?

### 40.2. Bài tập: xây một test suite revocation end-to-end

**Đề bài:** Thiết kế kiểm thử cho một hệ thống giả định:

```text
AS: https://auth.test.example
RS-A: https://orders.test.example
RS-B: https://billing.test.example
Tokens: OAuth 2.0 opaque access tokens
AS endpoints:
  POST /oauth2/token
  POST /oauth2/introspect
  POST /oauth2/revoke
Grant types:
  authorization_code + optional refresh_token
  client_credentials
Positive introspection cache:
  orders max TTL = 2 seconds
  billing max TTL = 0 seconds
Deployment:
  2 regions; orders has 3 pods/region
Revocation SLO:
  max 5s from authoritative AS commit to final acceptance
Transport:
  HTTPS, per-RS introspection caller credentials
```

**Hãy nộp 12 đầu ra cụ thể:**

1. **State machine** gồm issued, active, expired, revoked và liên hệ grant/refresh family.
2. **Fixture table** cho T_active, T_revoke, T_unknown, T_other_client, T_billing, T_scope_limited, T_dpop/mTLS và token U không liên quan.
3. **RFC 7009 contract tests**: đúng Client authentication, access/refresh token type, duplicate/unknown revoke, cross-client unauthorized revoke và `token_type_hint`.
4. **RFC 7662 contract tests**: active trước, inactive sau revoke, caller disclosure và lỗi HTTP caller.
5. **Spring MockMvc test** sử dụng real Bearer header/filter + fake `OpaqueTokenIntrospector`; phân biệt phạm vi test này với AS E2E.
6. **End-to-end test** dùng test AS có state thật, thực hiện issue→API success→revoke→AS inactive→RS reject.
7. **Cache tests** cho TTL, `exp`, token U, wrong issuer/audience, cache miss/AS timeout, negative cache.
8. **Distributed tests** warm all pods, bơm AS replica lag, event delay/duplicate/reorder/lost và kiểm security deadline.
9. **Deterministic race test** tạm dừng in-flight introspection trước revoke và thả response cũ sau invalidation.
10. **Sender-bound tests** kiểm revoked token không được dùng với proof DPoP/mTLS hợp lệ, cũng không bỏ sender check với active token.
11. **Observability spec** ghi commit timestamp, last-accept per pod, invalidation state version, timeout classes và redacted logs.
12. **Release gate/runbook** xác định pass/fail, last-accept SLO, recovery path và giới hạn phạm vi chứng cứ từng tầng.

### 40.3. Tiêu chí đánh giá

Một bài làm đạt yêu cầu khi:

- Có **positive control** chứng minh token T1 hợp lệ cho đúng route trước revoke.
- Có bằng chứng AS **thật sự chuyển trạng thái** đúng Client/grant policy, không chỉ HTTP 200.
- Introspection của caller có quyền phản ánh **inactive** trong hợp đồng state consistency.
- Protected RS chặn token **trong revocation SLO**, với **Bearer challenge đúng** và **không có side effects trái phép**.
- Positive cache không giữ token quá `exp` hoặc revocation budget, không stale-if-error khi AS outage.
- **Token U không liên quan** vẫn active để loại trừ false positive “mọi token đều bị từ chối”.
- Race, nhiều pods/regions và event failure được kiểm bằng **fault injection có kiểm soát**.
- Test tách **authentication, authorization và dependency availability**, không dùng 403/outage làm bằng chứng revoke.
- CI/test artifacts không lộ **raw access/refresh token, RS caller secrets hoặc private keys**.
- Báo cáo mô tả **điều đã kiểm/điều chưa kiểm**, không tuyên bố bảo đảm tuyệt đối ngoài test coverage.

**Ghi nhớ:** **Kiểm thử revocation của opaque access token** là kiểm một **chuỗi quyết định có thể quan sát**: AS nhận yêu cầu hợp lệ theo **RFC 7009**, commit token/grant state theo policy, **RFC 7662 introspection** trả trạng thái inactive cho RS caller được phép, và **Resource Server ngừng cho protected API chấp nhận token đã revoke** trong **ngân sách truyền trạng thái được phê duyệt**. **HTTP 200 của revoke endpoint**, **`active:false` từ một fake introspector**, **HTTP 401 do sai scope/audience hoặc AS outage**, hay **một request đi vào đúng một pod** đều **không đủ** chứng minh end-to-end. Cần **positive control trước revoke, unrelated token control, cache TTL/expiry bound, multi-instance/region probes, kiểm revocation-vs-load race, AS fault classification và side-effect assertions**. **Không fail-open khi AS không xác minh được**, không coi DPoP/mTLS proof là quyền vượt revoke, và không làm lộ raw tokens qua test logs. Một test suite tốt chứng minh **chặn đúng token, đúng resource, đúng thời gian, kể cả khi cache và hạ tầng phân tán gặp lỗi được mô phỏng**.
