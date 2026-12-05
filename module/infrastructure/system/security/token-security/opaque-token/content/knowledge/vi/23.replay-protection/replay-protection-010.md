# Điều tra replay trong hệ thống OAuth 2.0 và opaque access token

## 1. Replay là gì và vì sao điều tra dễ kết luận sai?

**Replay** là hành vi một thông điệp hoặc bằng chứng xác thực đã xuất hiện trước đó được gửi lại nhằm đạt một tác động không được phép, hoặc thử vượt qua cơ chế chống sử dụng lại. Trong hệ thống OAuth 2.0, “replay” có thể chỉ các hiện tượng rất khác nhau:

- Một **refresh token đã được rotation tiêu thụ** lại được trình đến Authorization Server (AS).
- Một **DPoP proof JWT với cùng `jti`** bị gửi lại để giả chứng cứ sở hữu khóa.
- Một **authorization code đã đổi thành công** bị đưa tới token endpoint lần nữa.
- Một **JWT client assertion** bị phát lại trái với policy `jti`/thời hạn của AS.
- Một **bearer access token bị đánh cắp** được kẻ tấn công dùng từ một môi trường khác.

Tuy nhiên, **cùng một bearer access token xuất hiện ở nhiều request API chưa đủ chứng minh replay tấn công**. Access token dạng Bearer thường được dùng **lặp lại hợp lệ** trong suốt lifetime để gọi nhiều endpoint được cấp quyền. Vì vậy không nên cấu hình “một token chỉ được dùng một lần” cho mọi access token chỉ vì thấy nhiều log có cùng token fingerprint.

Ví dụ ứng dụng Tasks gọi:

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_access_example
```

Năm giây sau nó dùng **chính access token đó** để gọi `GET /v1/projects`. Đây có thể là hoạt động bình thường. Ngược lại, cùng một refresh token `RT-A` được dùng hai lần sau khi AS đã commit `RT-A → RT-B` là tín hiệu đáng điều tra vì refresh token rotation có ngữ nghĩa khác.

Trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**, chủ đề *Replay protection → Điều tra replay* kết nối các lớp bảo vệ: opaque access token, kiểm tra **introspection** ở Resource Server (RS), **scope/audience**, thời hạn, thu hồi, caching, refresh rotation và khả năng chịu lỗi.

> **Nguyên tắc điều tra:** Đừng bắt đầu bằng kết luận “token bị đánh cắp”. Hãy xác định **loại credential, nơi phát sinh sự kiện, trạng thái có thẩm quyền, quy tắc one-time/replay của profile, thứ tự thời gian và bằng chứng đủ tin cậy**. Một dấu hiệu trùng lặp là *tín hiệu*, chưa phải *kết luận*.

## 2. Mục tiêu của một cuộc điều tra replay

Khi có cảnh báo, đội vận hành cần trả lời sáu câu hỏi:

1. **Đối tượng nào bị lặp?** Access token Bearer, refresh token, authorization code, DPoP proof hay client assertion?
2. **Sự kiện có trái quy tắc sử dụng của loại credential đó không?** Access token có thể dùng nhiều lần; authorization code và refresh token đã rotation thì không được tiêu thụ nhiều lần.
3. **Nguồn bằng chứng có đáng tin không?** AS authoritative state, RS authorization decision, gateway logs, transaction ID, proof verification, thời điểm commit.
4. **Có nguyên nhân hợp lệ dễ gây nhầm không?** Network retry, proxy re-send, client single-flight lỗi, nhiều tab, replica stale, clock skew hay response thất lạc.
5. **Phạm vi ảnh hưởng thực là gì?** Một token, một family, một Client, nhiều device/tenant, hay quyền truy cập API bị chiếm.
6. **Cần khống chế và khôi phục thế nào?** Chặn token/refresh family/grant, sửa Client concurrency, rotate credential, cải thiện proof replay prevention và kiểm tra hiệu lực tại RS.

Một cuộc điều tra hoàn chỉnh nên tạo ra **timeline kiểm chứng được, phạm vi tác động, mức độ chắc chắn, hành động khống chế, kết quả xác minh và nguyên nhân gốc**. Không nhất thiết luôn quy trách nhiệm cho attacker; bug Client vẫn có thể làm AS phải revoke một refresh-token family theo chính sách bảo mật.

## 3. Bản đồ các loại replay trong OAuth 2.0

| Loại đối tượng | Có được dùng lặp trong hoạt động bình thường? | Tín hiệu đáng nghi | Nơi kiểm chứng |
|---|---|---|---|
| **Bearer access token** | **Có**, nhiều API requests đến hết hạn/revoke. | Cùng token từ sender/tenant/audience bất thường, sau revoke, hoặc lệch ngữ cảnh đăng ký. | RS/Gateway logs, introspection AS, scope/audience và context. |
| **Refresh token current** | Một lần refresh hợp lệ nếu dùng rotation. | Nhiều request cùng tiêu thụ, consumed RT được trình lại, successor bất thường. | AS token endpoint + authoritative family state. |
| **Authorization code** | **Không**; code được đổi một lần. | Code được trình lại sau lần đổi thành công. | AS issuance/authorization-code ledger. |
| **DPoP proof JWT** | Proof phải chống replay theo RFC 9449. | Cùng `jti`/khóa trong replay window; `htm`/`htu`/nonce/`ath` sai. | AS/RS DPoP verifier và replay cache. |
| **JWT client assertion** | Phụ thuộc profile và AS replay policy; assertion thời hạn ngắn. | Cùng `jti`/assertion được dùng trái chính sách, claim/chữ ký bất thường. | AS client authentication logs, JWT claim/verification. |
| **mTLS-bound token** | Access token được dùng lại với proof of possession hợp lệ. | Token từ kết nối không có đúng client cert, sai cert binding. | TLS terminator, RS/AS binding verification. |
| **ID token** | Không phải access token gọi RS. | ID token bị dùng thay access token, sai token type/audience. | RS profile validation, OIDC client checks. |

**Không áp dụng một detector duy nhất cho mọi trường hợp.** Cách phát hiện reused refresh token khác DPoP proof replay, và khác việc một bearer access token được dùng nhiều lần.

### 3.1. Phân biệt *credential replay* với *HTTP retry*

Hai HTTP requests có body giống nhau có thể do retry hợp lệ. Mục tiêu điều tra là xem **credential có bị dùng trái quy tắc không** và request có **thực hiện lại tác động không được phép**.

Với `GET /tasks` dùng access token, retry có thể hợp lệ. Với `POST /oauth2/token` dùng refresh token rotation, retry sau commit có thể gây reused-token alarm. Với `POST /payments`, retry cùng access token còn liên quan **business-operation idempotency**; đây là vấn đề riêng với OAuth replay protection.

### 3.2. Replay không đồng nghĩa token substitution

Một token dành cho Tasks API bị gửi tới Billing API vi phạm **audience policy** và phải bị Billing API từ chối, nhưng đây không tự chứng minh token bị sao chép hai lần. Cần phân biệt:

- **Replay:** bằng chứng/thông điệp được sử dụng lại.
- **Token substitution:** token dành cho resource hoặc ngữ cảnh khác bị dùng sai chỗ.
- **Privilege escalation:** request vượt scope/permission được cấp.
- **Revocation lag:** token đã bị AS thu hồi nhưng RS vẫn còn cache `active=true` trong cửa sổ được cấu hình.

Các hiện tượng có thể cùng xảy ra, nhưng cần những kiểm tra khác nhau.

## 4. Mô hình tin cậy và các nguồn bằng chứng

Một đường đi phổ biến:

```mermaid
flowchart LR
    C[Client] -->|Bearer access token| G[API Gateway]
    G --> RS[Resource Server]
    RS -->|Introspection| AS[Authorization Server]
    AS --> TS[(Authoritative token store)]
    AS --> AC[(AS token cache)]
    RS --> RC[(RS introspection cache)]
    C -->|Refresh token hoặc code| AS
    AS --> AUD[(Protected security audit)]
    G --> LOG[(Gateway / RS logs)]
```

**AS authoritative state** thường là nguồn quan trọng nhất để biết refresh token đã **CURRENT, CONSUMED, REVOKED, EXPIRED** và transaction nào commit. **RS authorization decisions** cho biết access token có thực sự được chấp nhận tại API, nhưng có thể dựa vào introspection cache.

### 4.1. Bằng chứng phía AS

- `issuer_id`, `tenant_id`, `client_id` và grant/token family ID.
- Loại request ở `/token`, `/introspect`, `/revoke`, v.v.
- Request/operation ID, authentication method và kết quả Client authentication.
- Refresh generation, `consumed_at`, `successor_generation`, family version và `revoked_at`.
- Mã lỗi `invalid_grant`, `invalid_client`, `unauthorized_client` hoặc lỗi dịch vụ.
- Kết quả kiểm sender binding, DPoP proof replay/nonce hoặc client assertion.
- Authoritative commit timestamp, replica/region và transaction outcome.
- Sự kiện rotate/revoke/disable Client, cache invalidation và queue lag.

Không phải OAuth server nào cũng lưu tất cả trường này. Thiếu log không chứng minh không có tấn công; hãy ghi mức độ bất định.

### 4.2. Bằng chứng phía RS/Gateway

- API route, HTTP method, request ID, authorization outcome và error code.
- Introspection HTTP outcome, `active`, metadata version/thời điểm cache nếu có.
- Expected audience của route và kết quả kiểm audience/scope.
- Token fingerprint **không thể dùng lại để xác thực** (ví dụ HMAC server-side).
- Client network context sau khi đã xử lý trusted-proxy chain.
- DPoP proof verification, sender binding và key thumbprint được phép ghi.
- Tác động nghiệp vụ thực: đã đọc dữ liệu, thực thi command, hay bị chặn.

### 4.3. Bằng chứng network/proxy/client

- Load balancer retry policy, timeout, connection reset, `502/503/504`.
- Bản build Client và logic retry/multi-tab coordination.
- Proxy có retry `POST /token` hay gửi lại request sau khi upstream đã commit không.
- Clock synchronization và node identity.
- Biến động IP/User-Agent/ASN có phù hợp roaming, VPN hoặc NAT không.

**IP, User-Agent và vị trí địa lý chỉ là tín hiệu phụ.** Chúng có thể thay đổi với người dùng thật, bị giả mạo hoặc bị chia sẻ. Không dựa đơn độc vào các trường này để kết luận token bị chiếm.

## 5. Chuẩn hóa sự kiện trước khi điều tra

Một sự kiện được ghi đủ ngữ cảnh giúp phân biệt lỗi Client với tấn công. Ví dụ **schema log nội bộ**, không phải JSON chuẩn RFC:

```json
{
  "event_type": "oauth.refresh.reuse_detected",
  "event_id": "ev-98231",
  "request_id": "req-7a2d",
  "observed_at": "2026-12-05T03:00:06.450Z",
  "issuer_id": "auth-main",
  "tenant_id": "tenant-A",
  "client_id": "tasks-web-bff",
  "family_id": "family-42",
  "token_generation": 7,
  "token_fingerprint": "hmac-fingerprint-demo",
  "sender_binding_result": "verified",
  "family_version": 19,
  "source_node": "as-node-3",
  "decision": "REJECTED_REUSE",
  "correlation_operation_id": "rotation-op-84"
}
```

Những giá trị ở đây **minh họa**, không dùng lại làm danh tính hay secret trong production.

### 5.1. Phân biệt các mốc thời gian

Ghi rõ:

- `observed_at`: node nhận request.
- `rotation_committed_at`: transaction tiêu thụ token cũ đã commit.
- `response_sent_at`: AS bắt đầu gửi response.
- `client_received_at`: nếu Client có telemetry tin cậy.
- `revoke_committed_at`: trạng thái thu hồi được ghi.
- `cache_fetched_at` và `cache_valid_until`: độ tươi kết quả xác minh.

Đừng chỉ sort theo timestamp ứng dụng rồi khẳng định thứ tự commit. Đồng hồ các node có thể lệch; **transaction sequence/version và commit record** mạnh hơn log thời gian đơn thuần.

### 5.2. Các định danh correlation

Nên phân biệt rõ:

| Định danh | Dùng để liên kết | Rủi ro cần tránh |
|---|---|---|
| Request ID | Một HTTP request trên gateway/AS/RS. | Request có thể được retry với ID mới hoặc proxy giữ ID cũ. |
| Rotation operation ID | Một state transition đã commit. | Không được lấy key Client tự khai làm bằng chứng duy nhất. |
| Family ID | Các refresh token cùng chuỗi/grant. | Có thể là dữ liệu nhạy cảm; phân quyền và retention. |
| Token fingerprint | Nhiều sự kiện liên quan cùng token mà không lưu raw token. | Không làm lộ bearer token hoặc cho phép dò một token yếu. |
| DPoP `jti` fingerprint | Kiểm một proof đã xuất hiện trước đó. | Không log nguyên proof JWT chứa thông tin nhạy cảm. |
| Subject/tenant ID | Phạm vi đối tượng được bảo vệ. | Tránh theo dõi quá mức và lẫn tenant. |

Một hệ thống có thể tạo correlation ID mới ở nhiều tầng; cần cơ chế trace đáng tin và không cho bên gọi sửa các trường `verified_*` để giả danh.

## 6. Không lưu raw token để “dễ điều tra”

Access token Bearer và refresh token là credential: người đọc được chuỗi có thể thử sử dụng nó. Vì thế thu thập chứng cứ **không nên biến hệ thống logging thành nơi rò token**.

### 6.1. Token fingerprint bằng HMAC

Một mô hình:

```text
tokenFingerprint = HMAC_SHA256(
    forensicCorrelationKey,
    token_kind + "|" + trusted_issuer_id + "|" + raw_token
)
```

Lợi ích: có thể nối các sự kiện của cùng token mà không lưu raw token trong log. Khóa HMAC phải lưu ở nơi an toàn, giới hạn quyền, có version/rotation policy. Nếu giá trị token có entropy thấp hoặc bị lộ, correlation scheme còn phải đánh giá nguy cơ brute-force/oracle.

**Hash token không tự bảo vệ mọi dữ liệu**: Client ID, subject, thiết bị, địa chỉ IP và security event cũng cần phân quyền, giảm thiểu và retention. Không dùng raw refresh token, client secret hoặc DPoP private key làm metric label.

### 6.2. Khi bắt buộc giữ bằng chứng nhạy cảm

Một cuộc điều tra nghiêm trọng có thể cần lưu một số mẫu network/request đặc biệt. Nếu được pháp luật và chính sách cho phép, dùng **evidence vault được mã hóa, phân quyền, kiểm toán, giới hạn thời gian**, không dán token lên ticket, chat hoặc dashboard.

Không cần tái phát credential thật trên production để chứng minh replay. Ưu tiên test account, token giả/synthetic và môi trường được cấp phép.

## 7. Triage: 15 phút đầu cần làm gì?

Một quy trình xử lý ban đầu có thể gồm:

1. **Xác nhận loại cảnh báo:** refresh-token reuse, DPoP proof `jti` reuse, authorization-code reuse, client-assertion replay hay access-token anomaly.
2. **Xác định scope:** issuer/tenant/Client/family/subject/audience bị ảnh hưởng và các API quan trọng.
3. **Xác nhận trạng thái hiện tại** từ hệ thống có thẩm quyền: family/token đã revoked chưa, Client còn active không, có refresh successor không.
4. **Bảo toàn chứng cứ tối thiểu:** request IDs, UTC timestamps, region/node, event sequence, token fingerprint, operation ID, decision.
5. **Đánh giá mức nguy hiểm:** có dấu hiệu lấy được access token/refresh token hoặc có access thành công từ sender trái ngữ cảnh không?
6. **Khống chế theo chính sách** nếu rủi ro cao: revoke token/family/grant, disable Client/rotate credential, chặn key hoặc yêu cầu xác thực lại.
7. **Kiểm hiệu lực thực tế:** AS introspection và RS authorization trong giới hạn cache/revocation SLO.
8. **Điều tra nguyên nhân** song song với khống chế; không chờ đủ 100% bằng chứng mới bảo vệ dữ liệu nếu có nghi ngờ compromise đáng kể.

**Không nhất thiết luôn revoke toàn bộ người dùng ngay khi thấy một retry.** Với hệ thống lớn, hàng nghìn lỗi Client có thể bắt nguồn từ một bug release; scope phản ứng cần dựa trên dấu hiệu và mức độ rủi ro, tránh gây outage không cần thiết.

### 7.1. Phân loại sơ bộ

| Mức | Tín hiệu | Hành động gợi ý |
|---|---|---|
| **Informational** | Một Bearer access token được dùng cho nhiều request hợp lệ. | Không coi là replay; theo dõi bình thường. |
| **Needs investigation** | Reused refresh token trong khoảng sát commit, cùng Client/build, vừa có timeout. | Phân tích retry/concurrency; áp reuse policy AS hiện hành. |
| **High** | Consumed RT từ sender khó giải thích, có token access mới hoặc API call bất thường. | Khống chế family/grant theo policy, điều tra credential compromise. |
| **Critical** | Nhiều family/tenant bị replay hoặc key/Client secret nghi bị chiếm, dữ liệu bị truy cập trái phép. | Incident response đa đội, cô lập Client/issuer/risk domain phù hợp. |

Bảng là **phân loại vận hành gợi ý**, không phải severity cố định cho mọi tổ chức.

## 8. Quy trình điều tra replay từ đầu đến cuối

```mermaid
flowchart TD
    A[Cảnh báo replay hoặc anomalous token usage] --> B{Loại credential?}
    B -->|Bearer access token| C[Kiểm token type và ngữ cảnh API]
    B -->|Rotated refresh token| D[Tra authoritative family state]
    B -->|DPoP/client assertion/code| E[Tra proof/code replay policy và ledger]
    C --> F[Đối chiếu RS decisions, audience, scope, sender]
    D --> G[Kiểm commit, generation, retry, sender và reuse]
    E --> H[Kiểm jti, time, binding, signature và endpoint]
    F --> I{Bằng chứng compromise hoặc vi phạm policy?}
    G --> I
    H --> I
    I -->|Có hoặc rủi ro cao| J[Khống chế đúng token/family/Client/grant]
    I -->|Chưa đủ| K[Bảo toàn chứng cứ, điều tra client/proxy/cache]
    J --> L[Kiểm AS state và RS reject trong SLO]
    K --> M[Đối chiếu timeline và tái hiện bằng synthetic tests]
    L --> N[Root cause, remediation, audit]
    M --> N
```

**Quy tắc điều tra:** phân biệt **đã được phát hiện**, **đã bị từ chối**, **đã có tác động API**, **đã được thu hồi** và **đã có hiệu lực trên mọi RS được bảo vệ**. Đây là năm sự kiện khác nhau.

## 9. Điều tra refresh-token reuse sau rotation

Refresh token rotation bảo vệ khả năng làm mới access token. Sau lần dùng hợp lệ:

```text
RT-A: CONSUMED
RT-B: CURRENT
family_generation: 2
```

Nếu một request khác mang RT-A đến token endpoint, AS cần tra **nguồn trạng thái có thẩm quyền** thay vì một cache có thể cũ. Điều tra phải xác định:

- RT-A đã được consumed **lúc nào và ở transaction nào**?
- Có bao nhiêu successor hợp lệ được commit từ RT-A?
- Request lặp **đến trước hay sau commit**?
- Client/issuer/tenant/grant và sender binding có khớp không?
- Có HTTP retry sau lỗi mạng hay hai request đồng thời?
- Có trạng thái family bị revoke/expired/disabled trước request không?
- AS xử lý reuse theo policy nào và family hiện hành có bị revoke không?

### 9.1. Timeline minh họa: retry do mất phản hồi

```text
10:00:00.000  Client BFF gửi refresh(RT-A), request_id=req-1.
10:00:00.030  AS commit RT-A consumed, RT-B current, operation=rot-9.
10:00:00.031  AS bắt đầu gửi response chứa RT-B.
10:00:00.040  Connection reset, Client không lưu được RT-B.
10:00:00.180  HTTP retry gửi lại RT-A, request_id=req-2.
10:00:00.190  AS nhìn RT-A CONSUMED, ghi reuse event.
```

Đây là tình huống **có thể** do lỗi mạng, nhưng AS chưa thể suy chắc req-2 là Client hợp lệ chỉ vì đến nhanh và cùng IP. Nếu policy strict rotation, request thứ hai có thể bị từ chối và kích hoạt family revocation.

### 9.2. Timeline minh họa: attacker tranh refresh

```text
10:00:00.000  Client thật gửi RT-A.
10:00:00.030  AS commit RT-A -> RT-B.
10:00:00.050  Attacker có bản sao RT-A gửi tới AS.
10:00:00.060  AS phát hiện RT-A đã consumed.
```

Quan sát **token giống, thời gian sát** gần như không phân biệt được hai timeline. Cần xem bằng chứng từ sender cryptographic binding (nếu có), route, audit, Client SDK, request/response IDs, key proof và dấu hiệu token bị lộ.

### 9.3. Những kết luận không được rút vội

- “Hai lần dùng RT-A cách nhau 100 ms, chắc chắn là retry.”
- “Hai IP khác nhau, chắc chắn là attacker.”
- “Cùng Client secret, chắc chắn cùng process.”
- “AS trả `invalid_grant`, chắc chắn đã phát hiện replay.”
- “Token đã revoke, chắc chắn không có API nào nhận trước đó.”

Mỗi câu đều bỏ qua một hoặc nhiều điều kiện, cần được chứng minh bằng dữ liệu thực.

## 10. Xác minh số lần tiêu thụ bằng state version và transaction

**Dấu hiệu mạnh hơn timestamp:** Với rotation, authoritative token family nên chỉ có **một transition hợp lệ** từ một generation.

Ví dụ dữ liệu điều tra:

| Trường | Giá trị minh họa |
|---|---|
| Family | `family-42` |
| Generation token cũ | `7` |
| Consumed operation | `rotation-op-84` |
| Generation kế nhiệm | `8` |
| State version trước/sau | `18 → 19` |
| Committed at | `2026-12-05T03:00:00Z` |
| Request lặp | `req-7a2d` |
| Kết quả request lặp | `REJECTED_REUSE` |
| Family revoked? | `true/false` theo policy |

### 10.1. Hai successor hợp lệ là lỗi nghiêm trọng

Nếu cùng `RT-A` dẫn tới hai successor `RT-B1` và `RT-B2` được commit, đây không chỉ là “replay bị phát hiện”. Đó có thể là **lỗi atomicity/consistency** của AS:

```text
Node 1: reads RT-A CURRENT
Node 2: reads RT-A CURRENT
Node 1: commits successor RT-B1
Node 2: commits successor RT-B2
```

**Hướng xử lý:** kiểm transaction/CAS, read replica, fencing khi failover, lock semantics và bản ghi family. Không sửa bằng cách kéo dài grace period hoặc cho cả hai successor tiếp tục hoạt động.

### 10.2. Pseudocode kiểm forensic state

```text
function classifyRefreshAttempt(event, familyState):
    if familyState unavailable:
        return INDETERMINATE

    if event.clientOrSenderBindingFailed:
        return AUTHENTICATION_OR_BINDING_FAILURE

    if event.tokenGeneration == familyState.currentGeneration
       and authoritativeCASWon(event.operationId):
        return FIRST_VALID_ROTATION

    if event.tokenGeneration < familyState.currentGeneration
       or event.tokenWasConsumed:
        return REUSED_CONSUMED_TOKEN_NEEDS_TRIAGE

    if familyState.revoked or familyState.expired:
        return REVOKED_OR_EXPIRED_GRANT

    return STATE_ANOMALY_NEEDS_INVESTIGATION
```

Pseudocode chỉ là **phân loại sự kiện**. Một token cũ chưa chắc attacker dùng; nhưng không được silently nhận lại nó làm current.

## 11. Phân biệt concurrency bug, HTTP retry và compromise

Một bảng điều tra cụ thể:

| Dấu hiệu | Có thể là bug/retry | Có thể là compromise | Hành động kiểm chứng |
|---|---|---|---|
| Hai requests trong 50 ms | Hai BFF pods refresh cùng phiên. | Attacker tự động hóa gần thời điểm legit refresh. | Shared lock/CAS logs, operation IDs, sender proofs. |
| Cùng IP | Cùng NAT/load balancer. | Attacker cùng mạng hoặc dùng proxy. | Trusted proxy chain, chứng cứ cryptographic. |
| Khác IP nhanh | Mobile roaming/VPN. | Token sao chép sang máy khác. | Client device/auth context, geo reliability, DPoP/mTLS. |
| Cùng User-Agent | SDK chung, nhiều pods. | User-Agent giả mạo. | Client build, process trace, sender key. |
| Timeout trước reuse | Retry do mất response. | Attacker cố tình gửi sau một lần thành công. | AS commit timestamp + Client logs. |
| Reuse chỉ tăng sau deploy | Bug single-flight hoặc SDK retry mới. | Vulnerability trong release làm lộ token. | Diff behavior theo version, security review. |
| Reuse từ nhiều family/tenant | Bug hệ thống shared auth. | Credential stuffing/token theft hàng loạt. | Scope theo issuer/Client, audit, affected resources. |
| API access ngoài audience/tenant | Client routing sai. | Token substitution hoặc leak. | RS auth decision, audience, policy, backend traces. |

**Không kết luận chỉ dựa vào một hàng.** Kết hợp dữ liệu có độ tin cậy khác nhau để xây dựng giả thuyết, thử bác bỏ giả thuyết và ghi rõ mức độ chắc chắn.

### 11.1. Hỏi đội Client những gì?

- SDK có retry `POST /token` tự động không?
- Có cơ chế **single-flight** cho refresh hay không?
- Có nhiều tab, web worker, mobile background task hoặc BFF replicas dùng chung session không?
- Token pair có được lưu **atomically** và có generation/CAS không?
- Có request nào dùng token cũ sau khi đã nhận successor không?
- Có telemetry “response received, persisted” hay chỉ log “HTTP sent”?
- Client có bị lỗi đồng hồ, retry queue hoặc offline sync không?

Một lỗi mất response sau commit có thể **không khôi phục an toàn được**, đặc biệt với Bearer refresh token không có strong same-operation proof. Reauthorization có thể là lựa chọn đúng.

## 12. Điều tra DPoP proof replay

**DPoP** (RFC 9449) cho Client chứng minh sở hữu khóa qua một JWT proof gắn với HTTP request. DPoP proof khác access token và refresh token; RS/AS cần kiểm chứng từng proof theo profile.

Ví dụ **payload DPoP proof minh họa, chưa có chữ ký hợp lệ**:

```json
{
  "jti": "proof-unique-7b",
  "htm": "GET",
  "htu": "https://tasks-api.example.com/v1/tasks",
  "iat": 1796449200,
  "ath": "example-hash-of-access-token"
}
```

AS/RS còn phải xác minh header `typ=dpop+jwt`, chữ ký và JWK hợp lệ, thời gian chấp nhận, `htu`/`htm`, nonce khi yêu cầu, `ath` tại RS cho access token, và ràng buộc khóa với token (`cnf.jkt` hoặc cơ chế profile). Payload không được tin chỉ vì có trường `jti`.

### 12.1. Replay cache nên dựa trên những gì?

Một hệ thống cần chống lại việc **cùng một DPoP proof** được dùng lại trong cửa sổ proof còn được chấp nhận. Replay identifier có thể gắn với:

- Thumbprint của khóa xác minh (`jkt`) hoặc định danh key tin cậy tương đương.
- `jti` của proof, với namespace phù hợp.
- Miền AS/RS hoặc endpoint theo policy, tránh tái sử dụng across contexts.
- Hạn chấp nhận proof từ `iat`/nonce và policy.
- Kết quả kiểm signature, method/URI/token binding.

**Chỉ lưu `jti` đơn lẻ toàn cục mà không có context có thể gây false positive** nếu nhiều Client tình cờ dùng cùng định danh. Ngược lại, namespace quá hẹp (ví dụ mỗi replica giữ L1 riêng) có thể bỏ lọt replay qua các node.

### 12.2. Cùng access token với DPoP proof mới có phải replay không?

Không mặc định. Client có thể gọi nhiều API requests với **cùng DPoP-bound access token**, nhưng mỗi HTTP request phải có **proof đúng, mới theo chính sách**, gắn với method/URI và `ath`.

```text
GET /tasks với AT-X + DPoP proof jti=P1 -> có thể hợp lệ
GET /projects với AT-X + DPoP proof jti=P2 -> có thể hợp lệ
GET /tasks với AT-X + DPoP proof jti=P1 lặp lại -> proof replay đáng nghi
```

**Không đặt luật “access token AT-X chỉ được dùng một lần”** trong hệ thống DPoP. Đối tượng cần chống replay ở đây là proof (và sender binding), không phải mọi lần sử dụng access token.

### 12.3. Điều tra nonce và clock

Nếu AS/RS yêu cầu DPoP nonce, Client phải phản hồi thách thức theo profile. Một request bị từ chối `use_dpop_nonce` chưa chắc là replay; có thể là proof thiếu nonce hoặc nonce đã thay đổi.

Khi điều tra:

- Proof có đúng `htm`, `htu` với endpoint được server kiểm tra không?
- `iat` có trong cửa sổ cho phép không?
- `jti` có bị dùng lại trong cùng miền replay policy không?
- `ath` có khớp access token gửi tới RS không?
- Nonce đến từ server và đúng miền xác minh không?
- Key thumbprint của proof có khớp token binding không?
- AS/RS có đồng bộ replay state giữa các node/region không?

Không tiết lộ nguyên proof JWT, private key hoặc raw token trong dashboard.

## 13. DPoP proof replay và HTTP retry

HTTP client tự gửi lại **nguyên request với DPoP proof cũ** sau timeout có thể bị từ chối vì proof `jti` đã được RS/AS xử lý. Đây có thể là lỗi **SDK retry implementation**, không nhất thiết compromise.

Để retry một request được phép, Client thường phải tạo **proof mới với `jti` mới** và các claims method/URI/token/nonce hợp lệ theo profile, song vẫn cần kiểm **business idempotency** để tránh lặp tác động của `POST`.

Ví dụ:

```text
Request 1:
  POST /payments, AT-X, DPoP proof jti=P1
  RS xác minh và bắt đầu payment

Request 2 (network retry):
  POST /payments, AT-X, DPoP proof jti=P1 -> proof replay
  hoặc proof jti=P2 -> DPoP có thể hợp lệ,
                         nhưng payment business operation
                         vẫn phải có idempotency riêng
```

**DPoP proof chống replay không thay thế idempotency cho nghiệp vụ tài chính.** Một proof mới đúng giao thức không có nghĩa hai payments cùng payload phải được thực hiện hai lần.

## 14. Điều tra authorization-code reuse

Authorization Code Grant theo RFC 6749 sử dụng **authorization code ngắn hạn, chỉ được đổi một lần**. Nếu code bị sử dụng nhiều hơn một lần, AS phải từ chối; theo cơ chế chuẩn, khi phát hiện code được dùng nhiều lần AS phải từ chối request và **nên thu hồi các token đã được phát dựa trên code đó khi có thể**.

Ví dụ:

```text
T0  Browser hoàn thành /authorize, nhận code=C1.
T1  Client gửi code=C1 + code_verifier tới /token.
T2  AS xác minh, commit code consumed, phát token.
T3  Client/proxy retry code=C1.
T4  AS nhận thấy C1 đã consumed -> invalid_grant.
```

### 14.1. Các nguyên nhân thường gặp

- Callback page được xử lý hai lần do frontend lifecycle/routing.
- Retry HTTP POST sau mất response.
- Hai browser tabs xử lý cùng redirect URL.
- Một attacker đánh cắp authorization code rồi chạy đua đổi code.
- Sai binding với `redirect_uri`, Client hoặc PKCE `code_verifier` gây lỗi trông giống reuse.

### 14.2. Bằng chứng cần xem

- Code fingerprint, Client ID, redirect URI identity, authorization transaction ID.
- PKCE `S256` binding được AS xác minh (không log nguyên verifier).
- Code generation, consumed transaction/version và số successor tokens.
- Request ID của lần redeem đầu và lần sau.
- Thời gian, session, proof/binding, issuer/tenant.
- Có token thật sự được cấp sau một redeem hợp lệ không?

**Đừng nhầm `invalid_grant` nói chung với xác nhận code replay**: nó còn có thể do code hết hạn, sai Client/redirect URI, refresh token không hợp lệ hoặc chính sách khác.

## 15. Điều tra JWT client assertion replay

Một confidential Client có thể dùng **JWT client assertion** để xác thực tại token endpoint (ví dụ theo RFC 7523). Assertion thường chứa `iss`, `sub`, `aud`, `exp` và có thể `iat`/`jti` theo profile.

Một payload minh họa:

```json
{
  "iss": "report-worker",
  "sub": "report-worker",
  "aud": "https://auth.example.com/oauth2/token",
  "exp": 1796449260,
  "iat": 1796449200,
  "jti": "assertion-event-123"
}
```

**Không tin assertion chưa xác minh signature/issuer/Client key/claims.** Khi AS áp dụng `jti` replay policy, cùng assertion/JTI được trình lại có thể bị từ chối trong cửa sổ cần thiết.

### 15.1. Cần phân biệt các lỗi

| Dấu hiệu | Khả năng |
|---|---|
| JWT signature invalid | Không phải replay đã chứng minh; có thể khóa sai hoặc tấn công forgery. |
| `aud` hướng staging, request production | Sai assertion audience. |
| `exp` quá hạn hoặc `iat` bất hợp lý | Lỗi thời gian/clock skew hoặc reused assertion cũ. |
| `jti` trùng trong replay ledger | Dấu hiệu assertion reuse theo policy. |
| Client liên tục gửi cùng assertion ngắn hạn | SDK cache assertion thay vì ký mới hoặc attacker replay. |
| AS có nhiều nodes, ledger chỉ in-memory từng node | Có thể bỏ lọt same-assertion replay khi request đổi node. |

Không phải mọi provider bắt buộc sử dụng một chính sách `jti` giống nhau. Cần đối chiếu profile, Client registration, accepted algorithms và replay window thực tế trước khi kết luận.

## 16. Điều tra bearer access token bị đánh cắp

Với **Bearer access token**, ai sở hữu token có thể thử dùng nó trong phạm vi token còn được RS chấp nhận. Opaque token là chuỗi không tự tiết lộ claims, nhưng nếu bị lộ vẫn có thể bị sử dụng như credential.

**Tuy nhiên, việc nhiều request dùng cùng bearer token không tự chứng minh theft/replay.** Cần xem:

1. Token được AS cấp cho Client/subject nào, `aud` và `scope` là gì?
2. RS có thật sự **cho phép** request hay chỉ ghi nhận request bị từ chối?
3. Request có từ hai ngữ cảnh không thể giải thích bằng NAT/VPN/multi-region không?
4. Có dấu hiệu thâm nhập vào session/device/Client credential/storage không?
5. Token đã hết hạn/revoked chưa? RS cache có còn hợp lệ không?
6. Các API hành động nào thực sự chạy, dữ liệu/đối tượng nào đã bị truy cập?
7. Có thay đổi quyền, token substitution hoặc phạm vi tenant ngoài grant không?

### 16.1. Introspection làm rõ điều gì?

RS có thể gửi token tới AS:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_access_example&token_type_hint=access_token
```

AS có thể phản hồi:

```json
{
  "active": true,
  "client_id": "tasks-web",
  "sub": "user-42",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000
}
```

Response này cho biết **AS đang chấp nhận token** và metadata theo quyền RS, **không chứng minh người gọi RS là Client hợp lệ** trong Bearer-only model. Attacker có token cũng có thể trình token đó. Cần sender constraint hoặc ngữ cảnh khác để đánh giá identity of presenter.

### 16.2. Sai audience và scope

Nếu token `aud=tasks-api` được gửi tới Billing API, Billing phải từ chối do sai audience, bất kể token còn `active=true` tại AS. Nếu scope chỉ `tasks:read` nhưng request xóa task, RS từ chối vì thiếu scope/quyền dữ liệu.

Các lỗi này là thông tin quan trọng trong điều tra, nhưng **một request sai audience có thể do Client routing bug**; đừng mặc định compromise.

## 17. Đối chiếu RS introspection cache khi điều tra

RS có thể cache kết quả introspection để giảm tải AS. Điều này tạo khoảng thời gian mà một token đã revoke vẫn có thể được RS chấp nhận nếu cache dương còn hiệu lực theo chính sách.

### 17.1. Timeline minh họa

```text
10:00:00 RS introspect token T, nhận active=true.
10:00:00 RS cache metadata trong 10 giây.
10:00:04 Security admin revoke T ở AS.
10:00:05 RS nhận request chứa T, sử dụng cache còn hạn.
10:00:10 Cache hết hạn, RS introspect lại -> active=false.
```

Một log “RS cho phép token sau thời điểm revoke” có thể do **revocation lag trong cache**, không nhất thiết vì AS đã quên revoke. Nhưng nếu policy cam kết ngăn trong tối đa 2 giây, hành vi tại 10:00:05 có thể là **vi phạm SLO bảo mật**, dù cache vẫn theo TTL cấu hình cũ.

### 17.2. Cần đối chiếu ba thời điểm

- **AS authoritative revoke committed at**.
- **RS cache valid until**.
- **RS authorization decision at**.

Đồng thời kiểm token expiration, AS token-store cache, invalidate events và route tới RS nào. Đừng nhìn timestamp revoke ở UI rồi suy mọi node đã nhận được revocation tức thì.

### 17.3. Lỗi introspection không phải proof of replay

- HTTP 200, `{"active":false}`: AS không chấp nhận token; có thể vì revoke, exp, unknown hoặc policy.
- HTTP 401/403 của AS cho RS introspection client: RS credential/authorization không hợp lệ, **không phải token inactive đã được chứng minh**.
- Timeout/5xx/TLS error: **INDETERMINATE**, không nên được ghi nhận thành `active=false` đã xác minh.
- HTTP 200 `active=true`: RS vẫn phải kiểm audience, scope, expiration và quyền đối tượng.

Khi không có bằng chứng còn hiệu lực và không có cache hợp lệ, RS **fail closed**, không cho request qua vì “đang điều tra replay”.

## 18. Phân tích mối quan hệ giữa replay và revocation

Một token bị nghi replay chưa chắc đã được revoke; một token bị revoke chưa chắc đã từng replay.

| Sự kiện | Diễn giải |
|---|---|
| `refresh_reuse_detected` | AS đã nhìn thấy consumed refresh token được trình lại. |
| `family_revocation_committed` | AS đã ghi trạng thái family không còn được refresh theo policy. |
| `access_token_revoked` | Trạng thái cụ thể của access token thay đổi. |
| `introspection_active_false` | RS nhận kết luận token không hoạt động. |
| `rs_request_rejected` | API từ chối request thực tế. |
| `rs_request_allowed_after_revoke` | Cần đối chiếu cache deadline, SLO và thời điểm commit. |
| `new_access_token_issued_after_family_revoke` | Có thể là race/consistency bug nghiêm trọng nếu dựa trên family đã revoke. |

### 18.1. Khống chế theo phạm vi phù hợp

- **Một access token bị lộ:** revoke token, đánh giá refresh token/grant và chặn sao chép mới.
- **Rotated refresh token bị reuse:** áp **family revocation** theo policy; kiểm access tokens còn sống.
- **Client secret/private key bị compromise:** disable/rotate Client credential, kiểm tokens/grants của Client.
- **DPoP key bị compromise:** xử lý key binding và các token liên quan, không chỉ xóa một proof `jti`.
- **Thiết bị/user session bị chiếm:** revoke session/family, yêu cầu reauthentication, kiểm API impact.
- **Lỗi infrastructure race:** ngăn phát successor ngoài ý muốn, sửa atomic state, kiểm mọi family có thể bị ảnh hưởng.

**Không tự động thu hồi tất cả tenant** vì một family có duplicate request nếu chưa có bằng chứng/threat policy cần hành động rộng. Ngược lại, đừng chỉ revoke access token nếu refresh grant bị lộ và attacker có thể xin token mới.

### 18.2. Admin-initiated revocation và audit

Management API cho admin phải kiểm role/tenant/target/approval. RFC 7009 định nghĩa **OAuth token revocation endpoint cho Client**, không phải một API quản trị toàn quyền chuẩn. Điều tra nên dùng `operation_id` và audit của thao tác revoke, phân biệt **COMMITTED** với **EFFECTIVE_AT_RS**.

## 19. Grace period có thể che tín hiệu replay như thế nào?

Một số AS dùng **grace period** để xử lý duplicate refresh requests sát thời điểm rotation. Grace là **lựa chọn sản phẩm**, không có “W giây chuẩn OAuth” áp dụng cho mọi AS.

Giả sử:

```text
10:00:00 RT-A consumed -> RT-B current.
10:00:01 request mang RT-A xuất hiện.
10:00:02 request mang RT-A xuất hiện lần nữa.
```

Nếu hệ thống coi mọi consumed RT trong 5 giây là “retry bình thường”, nó có thể **bỏ qua dấu hiệu attacker có RT-A**. Nếu trả RT-B cho bất kỳ request có RT-A, hệ thống có thể **tiết lộ successor** cho người nắm token cũ.

### 19.1. Khi điều tra một sự kiện trong grace

- Chính sách là strict, idempotent-retry có chứng cứ hay overlap reuse?
- Grace được tính từ **authoritative commit** hay clock request?
- Có chứng cứ same operation/sender cryptographic thật hay chỉ IP/Idempotency-Key?
- AS có tạo **nhiều successor** từ RT-A không?
- Hệ thống có trả lại refresh token mới cho request không đủ authorization không?
- Revocation/absolute/idle expiry có **thắng grace** không?
- Security events trong grace có được log/phân loại không?
- Chính sách có còn đáp ứng replay-detection requirement của profile áp dụng (đặc biệt RFC 9700 với public Client) không?

**Idempotency-Key không phải credential.** Một attacker biết RT-A và một request ID/key có thể thử giả retry. Không dùng key hoặc IP như điều kiện duy nhất để trả successor RT-B.

## 20. Dựng timeline chuẩn khi log đến từ nhiều node

Một sự cố có thể kéo dài qua AS node A/B, database primary/replica, Redis cache, gateway và RS nhiều region. Timestamp trong log không thể tự chứng minh thứ tự.

### 20.1. Ví dụ tổng hợp

| UTC (minh họa) | Nguồn | Event | Phiên bản |
|---|---|---|---|
| 03:00:00.000 | Client | Gửi refresh RT-A | Client storage v=10 |
| 03:00:00.020 | AS node A | Nhận request 1 | Family v=6 |
| 03:00:00.040 | DB primary | Commit RT-A → RT-B | Family v=7 |
| 03:00:00.060 | Gateway | Upstream connection reset | Request 1 |
| 03:00:00.080 | Client | Retry RT-A | Storage vẫn v=10 |
| 03:00:00.100 | AS node B | Nhận request 2 | Replica vẫn v=6 |
| 03:00:00.120 | DB primary | CAS conflict | Family v=7 |
| 03:00:00.125 | AS node B | `invalid_grant`, reuse candidate | Không có successor 2 |

Một transaction CAS conflict có thể là hành vi bảo vệ **đúng** trong cạnh tranh. Nếu node B phát RT-C dù primary đã có v=7, đó là nghi vấn **double consumption** phải điều tra khẩn.

### 20.2. Cách hợp nhất sự kiện

1. Chuẩn hóa timestamp về UTC và giữ clock-offset estimate theo node nếu có.
2. Dùng request ID/trace ID để nối hop; không tin Client tự khai mọi ID.
3. Dùng **family ID + generation + operation ID** để nối refresh transitions.
4. Dùng **DB commit order/state version** để quyết định transition nào thắng.
5. Thêm AS/RS cache fetched-at và valid-until để giải thích stale decisions.
6. Ghi các khoảng không quan sát được; không giả định “không có log” nghĩa “không có request”.
7. Chia rõ các cột **observed, inferred, unverified** trong kết luận.

### 20.3. Clock skew và time precision

- Epoch giây so với mili-giây có thể tạo thứ tự sai hàng nghìn lần.
- `iat` của DPoP/client assertion phải được kiểm theo **policy leeway** của verifier, không theo đồng hồ Client tự tin.
- Clock NTP đồng bộ không đảm bảo không có lệch ở mọi sự kiện.
- Event queue có thể ghi log nhận muộn hơn thời điểm xảy ra sự kiện.
- Replica commit-visible time có thể khác authoritative commit.

## 21. Truy vấn điều tra: ví dụ SQL cho family reuse

Các truy vấn sau là **giả lập schema audit nội bộ**, không phải lệnh chạy trên production hay một chuẩn OAuth.

Giả định bảng:

```text
security_events(
  observed_at, event_type, issuer_id, tenant_id,
  client_id, family_id, token_generation,
  request_id, operation_id, sender_key_id,
  outcome, source_node
)
```

### 21.1. Tìm family có nhiều reused refresh attempts

```sql
SELECT
    issuer_id,
    tenant_id,
    client_id,
    family_id,
    COUNT(*) AS reuse_events,
    MIN(observed_at) AS first_seen,
    MAX(observed_at) AS last_seen
FROM security_events
WHERE event_type = 'oauth.refresh.reuse_detected'
  AND observed_at >= :window_start
  AND observed_at < :window_end
GROUP BY issuer_id, tenant_id, client_id, family_id
HAVING COUNT(*) >= :threshold;
```

`threshold` là ngưỡng được tuning theo dữ liệu hệ thống. **Một event** cũng có thể rất quan trọng nếu xảy ra trên Client nhạy cảm; không nên đặt threshold cao rồi bỏ qua reuse đơn lẻ.

### 21.2. Tìm request gần thời điểm rotation

```sql
SELECT
    e.observed_at,
    e.event_type,
    e.request_id,
    e.operation_id,
    e.token_generation,
    e.sender_key_id,
    e.outcome,
    e.source_node
FROM security_events e
WHERE e.issuer_id = :trusted_issuer
  AND e.tenant_id = :authorized_tenant
  AND e.family_id = :target_family
  AND e.observed_at BETWEEN :start_time AND :end_time
ORDER BY e.observed_at, e.operation_id;
```

Một kết quả sort theo `observed_at` **chưa đủ** xác nhận thứ tự commit. Phải đối chiếu DB transaction/version. Phân quyền tra audit để tránh người vận hành xem family của tenant khác.

### 21.3. Tìm nhiều successor trên cùng generation

```sql
SELECT
    family_id,
    consumed_generation,
    COUNT(DISTINCT successor_generation_id) AS successors
FROM rotation_commits
WHERE committed_at >= :window_start
  AND committed_at < :window_end
GROUP BY family_id, consumed_generation
HAVING COUNT(DISTINCT successor_generation_id) > 1;
```

Đây là chỉ báo cần ưu tiên cao: **một token generation đã sinh hơn một successor** trái one-time semantics. Điều tra tính đúng của audit và mối liên hệ transaction trước khi kết luận bug.

## 22. Phát hiện replay: luật nào phù hợp với loại token nào?

| Loại | Detection rule có ý nghĩa | False positive cần xem |
|---|---|---|
| Rotated refresh token | Consumed token được trình lại; nhiều successor/one generation. | Client concurrent requests, lost response, network retry. |
| Authorization code | Code đã consumed được redeem lần nữa. | Callback double-submit, retry token endpoint. |
| DPoP proof | Cùng proof identifier theo key/context trong acceptance window. | SDK retry nguyên proof, cache partition sai, jti collision cực hiếm nhưng cần profile rõ. |
| JWT client assertion | Reused assertion/JTI theo policy AS. | Library cache assertion, clock skew, nhiều instances cùng key/jti logic lỗi. |
| Bearer access token | Thay đổi sender context đáng nghi, sai audience, access after revoke, bất thường hành vi. | NAT/VPN, microservices dùng chung token được ủy quyền, RS cache hợp lệ. |
| mTLS-bound access token | Trình token mà không có cert binding đúng. | Reverse proxy cấu hình sai, certificate rotation chưa đồng bộ. |

### 22.1. Rule không nên dùng

```text
ALERT if count(requests with same access_token) > 1
```

Quy tắc này sai cho hầu hết bearer access token được dùng nhiều lần hợp lệ.

### 22.2. Rule tốt hơn cho refresh token rotation

```text
IF refresh_attempt.token_digest belongs to CONSUMED record
   AND authoritative family state confirms successor commit
THEN emit reuse_suspected event
     apply AS replay policy
     correlate client/proxy/network signals for investigation
```

**Chính sách AS có thể revoke family ngay** trước khi con người điều tra xong. Việc ghi `suspected` trong log là cách tránh tuyên bố đã chứng minh attacker, không phải yêu cầu AS chậm bảo vệ token.

### 22.3. Rule tốt hơn cho DPoP

```text
IF DPoP proof signature and binding verify
   AND replay_key(key_thumbprint, proof_jti, verifier_context)
       already observed within proof acceptance interval
THEN reject proof and emit dpop_replay_detected
```

Replay store cần **atomic insert-if-absent** theo miền tin cậy và TTL đủ bao phủ acceptance window, bao gồm độ lệch thời gian theo policy. Nếu chỉ cache riêng mỗi AS/RS node, attacker có thể phát lại proof tới node khác.

## 23. Nơi nào cần anti-replay state và consistency?

Một số kiểm tra có thể thực hiện cục bộ (ví dụ kiểm chữ ký), nhưng **phát hiện một bằng chứng đã dùng trước** cần trạng thái hoặc phương án ràng buộc bảo mật đặc thù.

### 23.1. Refresh token

AS cần authoritative **current/consumed generation** và transaction/CAS. Redis cache metadata `active=true` đã cũ không được là nguồn cho phép rotate lần nữa.

### 23.2. DPoP proof

AS/RS cần replay identifier lưu theo policy. Với nhiều instances, phải bảo đảm **cùng proof không được chấp nhận ở hai nodes** vì race check-then-set:

```text
SAI:
    if not cache.contains(key):
        cache.set(key)
        accept

ĐÚNG VỀ NGUYÊN TẮC:
    inserted = atomicSetIfAbsent(key, expiresAt)
    if inserted and all cryptographic/claim checks passed:
        accept
    else:
        reject replay or invalid proof
```

**Cẩn trọng:** đoạn thứ hai là khái niệm; việc chọn thứ tự verify trước/ghi replay key, xử lý pending verification và trường hợp backend lỗi cần thiết kế để tránh DoS/cache poisoning và false accept. Không ghi bừa hàng triệu replay keys cho proof không có chữ ký hợp lệ.

### 23.3. Client assertion và authorization code

Nếu AS enforce `jti` replay prevention, replay ledger phải đồng bộ đủ giữa các token endpoint nodes. Authorization code phải được **consume atomically**; code có TTL ngắn không thay ràng buộc một lần.

### 23.4. Lỗi hạ tầng phải fail closed

Nếu anti-replay store bắt buộc không khả dụng, verifier không nên chấp nhận proof cũ theo kiểu “tạm bỏ replay check để giữ uptime”. Có thể fail closed với lỗi dịch vụ và rate limiting/HA. Không nhầm lỗi store với bằng chứng người gọi là attacker.

## 24. Giới hạn ảnh hưởng và containment theo evidence

Một cuộc điều tra có thể ghi trạng thái:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| **SUSPECTED** | Có tín hiệu trái policy nhưng chưa phân biệt bug/attacker. | Giữ evidence, áp protective policy cần thiết. |
| **CONFIRMED_PROTOCOL_REUSE** | Đã chứng minh consumed token/proof/code được trình lại. | Thực hiện replay response của AS, điều tra nguồn. |
| **LIKELY_COMPROMISE** | Có bằng chứng sender/credential/behavior đáng tin cho thấy token bị chiếm. | Revoke đúng family/grant/Client, rotate keys, kiểm dữ liệu. |
| **CLIENT_OR_INFRA_BUG** | Phân tích cho thấy concurrency/retry/stale race là nguyên nhân chủ đạo. | Sửa bug, giữ AS one-time semantics; hỗ trợ người dùng bị logout. |
| **INSUFFICIENT_EVIDENCE** | Thiếu audit/clock/state để kết luận. | Ghi gap và cải thiện telemetry, không khẳng định vô tội/đã bị hack. |
| **CONTAINED** | Quyền truy cập liên quan đã bị chặn theo tiêu chí đo. | Xác minh SLO, recovery và postmortem. |

### 24.1. Phạm vi revoke

- **Một refresh family:** thường phù hợp khi phát hiện reused RT thuộc family đó.
- **Một user session/thiết bị:** phù hợp mất thiết bị có binding rõ.
- **Toàn bộ grant/subject:** khi tài khoản bị chiếm hoặc không xác định được phạm vi token.
- **Một OAuth Client:** khi client secret/private key hoặc token storage của integration bị compromise.
- **Một issuer/tenant:** chỉ khi bằng chứng/sự cố yêu cầu phạm vi lớn, với approval và impact assessment.

Không giới hạn incident response vào **token vừa xuất hiện trong log** nếu attacker còn refresh token hoặc Client credential cho phép xin token mới.

### 24.2. Kiểm hiệu lực sau containment

Sau revoke/disable, xác minh:

1. AS authoritative state đã commit đúng family/grant/token/Client.
2. Token endpoint không còn cấp successor trên revoked/consumed refresh token.
3. Introspection mới trả `active=false` cho access token được cascade theo policy.
4. RS/API thật từ chối token đó trong revocation SLO, kể cả qua cache/gateway.
5. Token khác ngoài phạm vi không bị ảnh hưởng ngoài ý muốn.
6. Không có access token mới được cấp sau revoke boundary do race hoặc replica stale.

## 25. Case study A: “Replay storm” do bản cập nhật BFF

### 25.1. Bối cảnh

Hệ thống có:

- AS: `https://auth.example.com`.
- Tasks API: `https://tasks-api.example.com`.
- Web BFF Client: `tasks-web-bff` (confidential Client).
- Access token: opaque, TTL 5 phút.
- Refresh token: rotation one-time, family lifetime 30 ngày.
- BFF chạy nhiều replicas dùng shared session store.

Sau khi triển khai bản BFF mới, AS đột ngột ghi nhiều `refresh_reuse_detected`.

### 25.2. Dấu vết ban đầu

```text
10:00:00.000  BFF-1 đọc RT-A từ session cache.
10:00:00.001  BFF-2 cũng đọc RT-A.
10:00:00.020  BFF-1 refresh RT-A.
10:00:00.040  AS commit RT-A -> RT-B.
10:00:00.045  BFF-2 gửi RT-A.
10:00:00.050  AS từ chối consumed RT-A, audit reuse.
```

### 25.3. Phân tích

- Hai request cùng user session và Client ID.
- Version BFF mới vừa thay logic retry/coordination.
- Trên database, **chỉ một successor** được commit.
- Không tìm thấy bằng chứng độc lập về credential leak.
- Các family ở nhiều user cùng bị ảnh hưởng sát sau deploy.

**Kết luận có điều kiện:** khả năng cao do **Client concurrency bug**, nhưng sự kiện reuse vẫn thật ở cấp giao thức. Không nên sửa bằng cách cho phép RT-A tiếp tục đổi nhiều lần.

### 25.4. Khắc phục

- Khôi phục/fix **distributed single-flight** theo session/family.
- Shared token storage dùng CAS/generation để không overwrite RT-B bằng RT-A.
- Cấu hình HTTP retry không tự gửi lại `POST /token` vô hạn.
- Giữ AS atomic rotation và reuse policy; có phương án reauthorization cho family bị revoke.
- Test đồng thời hai BFF replicas và kiểm audit reuse rate trở về mức bình thường.

## 26. Case study B: lộ refresh token trên thiết bị mobile

### 26.1. Bối cảnh

Một mobile app có family `F-mobile-77` và RT-A. Người dùng bình thường refresh RT-A → RT-B. Vài giây sau AS ghi request dùng RT-A từ ngữ cảnh bất thường.

### 26.2. Bằng chứng

- AS authoritative state xác nhận RT-A đã consumed.
- Request thứ hai có fingerprint RT-A, **không** phải một token khác.
- Sender context không có proof binding khi sản phẩm đang dùng bearer RT.
- Mobile SDK không ghi nhận request retry và không có network failure tương ứng.
- Có dấu hiệu thiết bị bị lộ dữ liệu token trong incident khác; tuy nhiên cần kiểm độ tin cậy của nguồn này.
- Một số API requests dùng access token liên quan từ context bất thường, đã được RS cho phép.

### 26.3. Phân loại và phản ứng

Khả năng compromise cao hơn so với case A. AS nên thực thi reuse policy; đội bảo mật có thể:

- Revoke family mobile và các access tokens liên quan theo policy.
- Yêu cầu user xác thực lại, kiểm các session khác.
- Kiểm dữ liệu/API actions bị ảnh hưởng.
- Sửa storage để bảo vệ refresh token trong Keychain/Keystore hoặc kiến trúc phù hợp.
- Cân nhắc sender-constrained refresh token/DPoP theo hỗ trợ AS và Client.
- Đánh giá bản sao token có thể nằm ở logs/backup/crash reports.

**Không khẳng định IP lạ là bằng chứng duy nhất.** Quyết định dựa trên tập chứng cứ: state, Client telemetry, proof binding, hoạt động API và sự kiện lộ token.

## 27. Case study C: DPoP replay qua hai RS nodes

### 27.1. Bối cảnh

Tasks API yêu cầu DPoP-bound access token. Gateway định tuyến round-robin sang hai RS instances.

```text
Request A:
  token = AT-X
  DPoP proof = P1, jti=J1, key thumbprint=K1
  node = RS-1

Request B:
  token = AT-X
  DPoP proof = P1, jti=J1, key thumbprint=K1
  node = RS-2
```

Nếu RS-1 và RS-2 lưu replay cache **chỉ in-memory riêng**, cả hai có thể nhìn `J1` là mới và chấp nhận proof.

### 27.2. Điều tra

- Chữ ký proof có hợp lệ không?
- `ath` có khớp AT-X và token `cnf.jkt` có khớp K1 không?
- `htm`/`htu`/`iat`/nonce có hợp lệ không?
- Cùng proof JWT byte-for-byte hay chỉ trùng `jti`?
- Replay state có được **chia sẻ/atomic** giữa RS nodes không?
- Log `decision=ACCEPTED` ở cả hai nodes có đúng thời điểm trong acceptance window không?

### 27.3. Khắc phục

- Dùng replay key namespace đúng với key thumbprint/verifier context.
- Atomic insert-if-absent trên replay store phù hợp, với TTL đủ theo window.
- Định nghĩa fail closed khi store không khả dụng.
- Kiểm Client SDK tạo proof mới khi retry.
- Test request tới hai nodes cùng lúc.

**Không cấm AT-X được sử dụng nhiều lần hợp lệ**. Chỉ cùng proof replay trái policy mới là điểm cần chặn.

## 28. Case study D: “Token vẫn được dùng sau revoke” do cache

### 28.1. Bối cảnh

Security admin revoke access token T ở AS. RS Tasks có introspection cache dương TTL 10 giây.

```text
10:00:00  RS introspect T -> active=true, cache valid_until 10:00:10.
10:00:04  AS commit revoke T.
10:00:06  RS nhận request với T, cache vẫn active=true.
10:00:10  RS introspect lại -> active=false.
```

### 28.2. Kết luận

Điều tra xác minh **request sau revoke đã được chấp nhận trong cache window**. Đây không tự chứng minh token bị attacker replay, nhưng là một vấn đề về **revocation effectiveness** cần so với SLO.

- Nếu sản phẩm cam kết chặn trong 2 giây, đây là sự cố security SLO.
- Nếu policy cho phép cache tới 10 giây và không hứa chặn tức thì, hệ thống đang hoạt động theo giới hạn đã chấp nhận — vẫn cần đánh giá rủi ro sau incident.
- Nếu request xuất phát từ sender bị compromise, hai vấn đề **token theft + revocation lag** có thể xảy ra cùng lúc.

### 28.3. Biện pháp

Giới hạn RS/AS positive cache TTL, event invalidation, version/epoch hoặc online check cho API nhạy cảm. Không thay expiry của token bằng “thêm một grace period” để giải quyết sự cố này.

## 29. Khác biệt giữa attacker replay và hành vi request hợp lệ

Một bảng gợi ý kết luận:

| Quan sát | Có tự chứng minh replay tấn công không? | Kiểm tra bổ sung |
|---|---|---|
| Cùng bearer access token gọi 100 API requests | **Không**. | Hành động, sender context, scope/audience và policy. |
| Refresh token đã consumed xuất hiện lại | Chứng minh **protocol reuse**, chưa chắc attacker. | Lịch sử Client retry, response loss, sender binding, family state. |
| Cùng DPoP proof `jti` bị dùng lại | Mạnh hơn: proof reuse theo policy. | Chữ ký, key, context, replay-store consistency, Client retry. |
| `invalid_grant` từ AS | **Không**. | Grant/code/RT hết hạn, revoked, Client binding, race. |
| `401 invalid_token` tại RS | **Không**. | Expired, wrong audience, revoked, malformed và kết quả introspection. |
| Access token dùng sau AS revoke | **Không tự động**. | RS cache, propagation, request start/finish và SLO. |
| Token từ IP quốc gia khác | **Không**. | VPN, roaming, proxy, cryptographic binding, Client telemetry. |
| Hai successors cho một consumed RT | Lỗi state nghiêm trọng; có thể attacker khai thác. | Authoritative commits/CAS/replica/failover. |
| DPoP token được trình không có đúng key proof | Dấu hiệu binding failure. | Credential/proof extraction, proxy handling, exploit attempt. |
| Một authorization code được redeem lần 2 | Vi phạm one-time usage; chưa chắc attacker. | Callback duplication, timeout/retry, PKCE và token issuance. |

Tránh suy luận “không phát hiện replay = không có lộ token”. Với bearer access token không sender bound, attacker dùng token một lần có thể khó phân biệt với legitimate request.

## 30. Những sai lầm điều tra phổ biến

| Sai lầm | Vì sao nguy hiểm | Cách làm đúng |
|---|---|---|
| Coi mọi lần xuất hiện lại access token là replay. | Tạo false positives quy mô lớn. | Phân loại token/proof/grant semantics trước. |
| Ghi raw token vào log để nối request. | Biến logs thành kho bearer credential có thể bị lộ. | HMAC fingerprint và audit được phân quyền. |
| Tin hoàn toàn vào IP/User-Agent. | NAT, VPN, proxy, spoofing. | Dùng bằng chứng cryptographic và state. |
| Không kiểm AS authoritative commit. | Nhầm retry trước commit với dùng lại token sau commit. | Tra version/transaction ID. |
| Xem `invalid_grant` = refresh-token replay. | Còn nhiều nguyên nhân khác. | Đối chiếu error reason/audit ở AS. |
| Chỉ đọc RS log. | Không biết refresh rotation hay token issuance. | Kết hợp AS/RS/Client/proxy sources. |
| Không tính AS/RS cache TTL. | Kết luận revoke thất bại hoặc attacker ngay tức thì. | Đối chiếu cache_valid_until và SLO. |
| Giữ anti-replay store per-node. | Proof được nhận ở node khác. | Shared/consistent replay ledger và atomic insert. |
| Xóa consumed state khi refresh xong. | Mất bằng chứng reuse; có thể tạo quyền dùng lại. | Giữ relation/tombstone theo lifetime/policy. |
| Cấp lại RT successor khi ai đó biết RT cũ. | Trao credential mới cho attacker. | Strict rotation hoặc recovery có chứng cứ mạnh. |
| Tự động mở grace khi có nhiều lỗi. | Che replay và tăng risk window. | Sửa Client coordination, review threat model. |
| Revoke mọi tenant vì một bug Client. | Tạo outage không cần thiết. | Triage, chọn blast radius dựa trên evidence. |
| Chỉ revoke access token dù refresh token bị lộ. | Attacker xin access token mới. | Revoke family/grant và credential liên quan. |
| Dựa vào timestamp Client tự khai. | Có thể sửa/clock sai. | Server commit order và UTC time có nguồn tin cậy. |
| Cache miss => token inactive hoặc active. | Sai kết luận trong outage. | Read authoritative; fail closed khi không xác minh được. |
| Báo “đã chặn mọi API” sau admin HTTP 200. | RS cache có thể còn active. | Đo AS commit → RS reject theo SLO. |
| Không phân biệt replay và business duplicate. | Có thể thanh toán hai lần dù proof mới hợp lệ. | Idempotency nghiệp vụ độc lập. |

## 31. Ma trận kiểm thử hệ thống điều tra replay

Các test cần kiểm **phát hiện đúng loại sự kiện, lưu đủ bằng chứng và xử lý đúng quyền**, không chỉ trả HTTP status.

| # | Kịch bản | Kỳ vọng |
|---|---|---|
| 1 | Cùng bearer access token dùng cho hai GET hợp lệ. | Không phát cảnh báo replay chỉ vì token trùng. |
| 2 | Bearer access token truy cập sai audience. | RS từ chối, ghi audience violation; không suy theft. |
| 3 | Bearer access token thiếu scope. | `403 insufficient_scope`, không nhầm refresh reuse. |
| 4 | Opaque access token expired. | RS từ chối `invalid_token`, không coi là proof replay. |
| 5 | RT-A refresh một lần. | Một authoritative commit RT-A → RT-B. |
| 6 | RT-A trình lại sau commit. | Phát reuse event, xử lý theo policy. |
| 7 | Hai refresh đồng thời trong một AS node. | Một transition thắng; không có hai successors. |
| 8 | Hai refresh đồng thời ở hai AS nodes. | CAS/transaction chặn double-consumption. |
| 9 | RT-A retry sau response loss. | Ghi rõ ambiguous commit; không mặc định attacker hoặc tự trả RT-B. |
| 10 | RT-A từ sender khác bị presentation sau commit. | Gắn evidence sender, xử lý reuse policy. |
| 11 | Client version mới tạo retry storm. | Dashboard chỉ ra correlation với deploy; AS vẫn giữ policy. |
| 12 | Refresher sử dụng RT-B sau khi token cũ consumed. | Thành công nếu còn grant/time/Client hợp lệ. |
| 13 | RT-A trong grace nhưng family revoked. | Từ chối, không trả successor. |
| 14 | RT-A sau absolute/idle expiry. | Từ chối, không gia hạn bằng grace. |
| 15 | RT-A cùng Idempotency-Key bị replay. | Key không thay auth; không lộ RT-B cho attacker. |
| 16 | Authorization code được redeem một lần hợp lệ. | Phát token đúng và mark consumed. |
| 17 | Authorization code redeem lần hai. | Từ chối; audit và revocation policy phù hợp RFC 6749. |
| 18 | Authorization code sai PKCE verifier. | Từ chối; không kết luận replay chỉ từ `invalid_grant`. |
| 19 | DPoP proof hợp lệ lần đầu. | Được chấp nhận nếu access token/policy cũng đạt. |
| 20 | Cùng DPoP proof lặp ở cùng RS node. | Reject proof replay. |
| 21 | Cùng DPoP proof lặp ở hai RS nodes. | Shared/atomic replay ledger chặn. |
| 22 | Cùng DPoP token nhưng proof `jti` mới đúng. | Có thể gọi API lần nữa; không cấm token reuse. |
| 23 | DPoP proof sai `ath`. | Từ chối binding, ghi failure riêng. |
| 24 | DPoP proof sai `htm`/`htu`. | Từ chối, không coi proof đúng chỉ vì signature. |
| 25 | DPoP proof thiếu nonce khi AS yêu cầu. | Áp error/nonce policy, không tự đánh đồng malicious replay. |
| 26 | DPoP replay store outage. | Fail closed theo thiết kế; không bypass replay check. |
| 27 | JWT client assertion sai chữ ký. | Từ chối authentication, log reason; không tự xem là jti replay. |
| 28 | JWT assertion `jti` trùng theo policy. | Phát hiện replay; không cấp token. |
| 29 | JWT assertion hết hạn. | Từ chối bằng time policy. |
| 30 | mTLS-bound token sai cert. | Từ chối sender binding. |
| 31 | AS introspection trả `active=false`. | RS reject và không suy nguyên nhân chi tiết. |
| 32 | AS introspection HTTP 401 do RS credential sai. | RS fail closed, ghi dependency auth failure; không kết luận bearer replay. |
| 33 | AS introspection timeout, cache miss. | Fail closed, lỗi dịch vụ thích hợp. |
| 34 | RS cache active sau AS revoke. | Đo revocation lag và SLO, không tự gọi replay tấn công. |
| 35 | Stale DB replica phục hồi RT-A current. | CAS/fencing/recovery ngăn cấp successor sai. |
| 36 | Backup restore trước RT consumed. | Không hồi sinh token do thiếu ledger/epoch. |
| 37 | Token fingerprint từ hai issuer. | Phân vùng chính xác, không lẫn miền tin cậy. |
| 38 | Admin tenant A tra audit tenant B. | Object-level authorization từ chối. |
| 39 | Log/metric export. | Không có raw token/secret/private key; retention đúng. |
| 40 | Incident revoke family. | AS không refresh nữa; RS chặn access tokens cascade trong SLO. |
| 41 | Retry payment với DPoP proof mới. | Kiểm idempotency nghiệp vụ riêng; không double charge. |
| 42 | Clock drift giữa AS nodes. | Điều tra dựa commit order/version, không kết luận chỉ bằng timestamps. |
| 43 | Event queue trễ, audit đến sai thứ tự. | Correlation/sequence khôi phục causal ordering. |
| 44 | Bất thường nhiều family sau deploy. | Detector hỗ trợ phân tích blast radius và Client version. |

### 31.1. Test concurrent refresh với barrier

```text
Arrange:
    family F, RT-A CURRENT, generation=7

Task 1:
    attempt refresh(RT-A) at AS node A
    pause before authoritative commit

Task 2:
    attempt refresh(RT-A) at AS node B

Release simultaneously:
    assert exactly one commit for generation 7
    assert no second valid successor from RT-A
    assert losing request records correct security event
    assert audit references commit/operation/version
```

### 31.2. Test cross-node DPoP replay

```text
Arrange:
    valid access token bound to JWK key K1
    DPoP proof P1 with jti J1, correct htm/htu/ath

Send P1 to RS-1
Replay exact P1 to RS-2 within acceptance window

Assert:
    at most one acceptance of proof P1
    replay event identifies verifier context and key fingerprint
    no raw proof or access token written to ordinary logs
```

### 31.3. Test revocation lag

```text
1. AS issues synthetic opaque token T.
2. RS introspects T, caches positive result.
3. AS commits revoke T, records commit timestamp.
4. Replay API requests with T to all relevant RS regions.
5. Measure first point each RS rejects T.
6. Compare against agreed end-to-end revocation SLO.
```

Không dùng token thật đang cấp quyền production để thực hiện destructive security tests nếu không có phạm vi kiểm thử/ủy quyền rõ ràng.

## 32. Observability và dashboard hỗ trợ điều tra

| Metric/Signal | Ý nghĩa | Lưu ý |
|---|---|---|
| `refresh_reuse_detected_total` | Số lần consumed refresh token được trình lại. | Phân nhóm issuer/Client, không label theo raw token. |
| `refresh_rotation_cas_conflict_total` | Tranh chấp state transition. | Tăng sau deploy có thể là concurrency bug. |
| `refresh_successor_duplicate_total` | Nhiều successor trên một generation. | Cảnh báo ưu tiên cao. |
| `authorization_code_reuse_total` | Code đã consumed bị trình lại. | Điều tra double callback/retry/theft. |
| `dpop_replay_rejected_total` | Proof replay bị từ chối. | Theo verifier context/key category. |
| `dpop_invalid_binding_total` | `ath`/`cnf.jkt`/method/URI mismatch. | Không gộp tất cả thành replay. |
| `client_assertion_jti_reuse_total` | Client assertion bị phát lại theo policy. | Tách khỏi signature/expiry failures. |
| `opaque_introspection_active_false_total` | Tokens không được AS chấp nhận. | Không tự suy vì replay/revoke. |
| `introspection_dependency_error_total` | RS không xác minh được do AS lỗi. | Phải fail closed khi không có cache. |
| `rs_access_after_revoke_total` | Các request được chấp nhận sau revoke commit. | Đo cache lag, correlation và SLO. |
| `security_incident_time_to_contain` | Thời gian từ phát hiện đến containment. | Định nghĩa điểm bắt đầu/kết thúc rõ. |
| `audit_completeness_ratio` | Tỷ lệ sự kiện có correlation IDs/state version. | Bảo đảm forensic readiness. |

### 32.1. Cảnh báo cần ưu tiên

- Phát hiện nhiều successor được commit từ một consumed refresh token.
- DPoP proof được chấp nhận ở hai nodes trong cùng replay context.
- Family bị revoked vẫn cấp access/refresh token mới.
- Token bị revoke vẫn được RS chấp nhận quá SLO.
- Tăng reuse sau rollout Client/AS, kết hợp báo lỗi hoặc logout hàng loạt.
- Nhiều issuer/tenant có security events tương quan bất thường.
- Key/cert binding failure tăng đột ngột.
- Audit bị mất, event ordering không khôi phục được hoặc log có dấu hiệu lộ token.

**Đừng dùng raw token, refresh token hoặc proof `jti` từng request làm metric label có cardinality cao**. Các định danh forensic chi tiết phù hợp audit/search có phân quyền, không phải Prometheus label công khai.

## 33. Runbook sự cố replay dành cho đội vận hành

### Bước 1 — Nhận và phân loại cảnh báo

Xác minh loại token/proof, endpoint, issuer/tenant, thời điểm và severity. Kiểm cảnh báo có đến từ AS replay detector hay hệ thống anomaly analytics.

### Bước 2 — Bảo toàn chứng cứ an toàn

Ghi incident ID, request/operation IDs, family/subject được phép, token fingerprint, security decision, timestamps và source nodes. Tránh sao chép raw tokens vào ticket.

### Bước 3 — Xác định trạng thái nguồn

Tra authoritative token/grant/family state: current, consumed, revoked, expired, version/commit ordering. Với DPoP, kiểm replay ledger; với auth code, kiểm consumed ledger.

### Bước 4 — Phân tích giả thuyết

Đối chiếu Client version, timeout/retry/proxy behavior, multi-tab/BFF concurrency, sender binding, network context, AS/RS cache và multi-region replication. Ghi rõ chứng cứ hỗ trợ hoặc bác bỏ từng giả thuyết.

### Bước 5 — Khống chế theo policy

Áp rotation reuse/revocation policy; nếu nghi compromise, revoke family/grant hoặc disable Client và rotate secret/key theo phạm vi. Với token chỉ được dùng tại API, kiểm RS scope/audience và tác động dữ liệu.

### Bước 6 — Xác minh hiệu lực

Đo AS commit, token endpoint denial, introspection `active=false` theo cascade, RS/API rejection theo SLO. Không coi management API HTTP 200 là bằng chứng chặn trên mọi RS.

### Bước 7 — Khôi phục người dùng/dịch vụ

Nếu lỗi Client tạo replay false alarm, sửa single-flight/CAS, giảm automatic POST retry và đưa người dùng qua reauthorization khi cần. Không hồi sinh RT đã consumed chỉ để giữ session.

### Bước 8 — Post-incident review

Bổ sung test concurrency/failover, replay ledger consistency, log correlation, SIEM rules, documentation và training. Ghi rõ **root cause, timeline, impact, hành động và residual risk**.

## 34. Mẫu báo cáo điều tra

Một báo cáo ngắn nhưng đủ chứng cứ có thể theo cấu trúc:

```markdown
# Incident: Suspected OAuth refresh-token replay

## Phạm vi
- Issuer/tenant/Client: [giá trị được phép ghi]
- Family/operation IDs: [ID nội bộ]
- Khoảng thời gian UTC: [start, end]

## Kết quả xác minh
- RT generation trước/sau: [g1 -> g2]
- Authoritative commit: [timestamp/version]
- Reuse event: [request ID/decision]
- Sender binding: [verified/failed/unknown]
- AS/RS authorization impact: [được phép/đã chặn/chưa rõ]

## Giả thuyết
- Client retry/concurrency: [bằng chứng]
- Credential compromise: [bằng chứng]
- Cache/replica/clock issue: [bằng chứng]

## Kết luận và mức độ chắc chắn
- Classification: [protocol reuse / likely compromise / client bug / unresolved]
- Confidence: [low/medium/high] cùng lý do
- Dữ liệu bị ảnh hưởng: [kết luận có chứng cứ]

## Khống chế và phục hồi
- Revoke/disable/rotate: [operation ID]
- AS commit at: [timestamp]
- RS rejection observed at: [timestamp]
- SLO: [met/not met/unknown]

## Việc cần làm
- Client, AS, RS và observability fixes
- Test hồi quy và owner
```

Ký hiệu `[giá trị]` là placeholder cho ví dụ template, không phải yêu cầu lưu tất cả thông tin cá nhân vào báo cáo. Phải áp dụng chính sách phân loại, phân quyền và thời hạn giữ evidence.

## 35. Câu hỏi tự kiểm tra

**1.** Một bearer opaque access token được dùng 20 lần trong 5 phút để gọi Tasks API. Có chắc đó là replay tấn công không?  
**Trả lời:** Không. Bearer access token thường được sử dụng nhiều lần hợp lệ; cần xem audience/scope, sender context, thời hạn và API behavior.

**2.** AS đã commit `RT-A → RT-B`, sau đó nhận lại RT-A. Có thể kết luận đã có attacker không?  
**Trả lời:** Có thể kết luận **consumed-token reuse** nếu authoritative state chứng minh, nhưng chưa chắc attacker; Client retry/concurrency/lost response có thể gây hiện tượng tương tự.

**3.** Hai refresh requests cùng RT-A dẫn tới hai successor RT-B1 và RT-B2. Điểm đáng nghi nhất là gì?  
**Trả lời:** Lỗi atomicity/consistency của AS; cần kiểm CAS/transaction/failover, vì one-time transition đã không được bảo toàn.

**4.** RS nhận cùng access token DPoP-bound hai lần, nhưng mỗi request có proof `jti` khác và hợp lệ. Có vi phạm chống replay không?  
**Trả lời:** Không mặc định. DPoP access token có thể dùng nhiều lần; proof mới phải được xác minh từng lần và scope/audience vẫn phải đạt.

**5.** Cùng DPoP proof với `jti` J1 được hai RS nodes chấp nhận. Nguyên nhân có thể là gì?  
**Trả lời:** Anti-replay state bị tách per-node hoặc race check-then-set; cần shared/consistent atomic replay ledger theo đúng context và window.

**6.** OAuth token endpoint trả `invalid_grant`. Có thể ghi “refresh replay confirmed” ngay không?  
**Trả lời:** Không. `invalid_grant` có thể do code/refresh token hết hạn, bị revoke, sai binding hoặc nhiều nguyên nhân khác. Cần AS audit/authoritative state.

**7.** IP của hai request khác nhau, có nghĩa người dùng bị chiếm không?  
**Trả lời:** Chưa đủ. Mobile roaming, VPN, NAT và proxy có thể gây khác IP; cần cryptographic binding, Client telemetry và security evidence khác.

**8.** Admin revoke token lúc 10:00:04, RS cho phép request lúc 10:00:06 dựa vào cache hợp lệ tới 10:00:10. Đây chắc là lỗi AS không revoke?  
**Trả lời:** Không. Cần phân biệt AS commit với RS cache/propagation và so với SLO. Nếu SLO cho phép ngắn hơn, có thể là vi phạm hiệu lực thu hồi.

**9.** Có nên log raw refresh token để nối các request replay?  
**Trả lời:** Không trong logging thông thường. Dùng HMAC fingerprint và correlation IDs được bảo vệ; raw token là credential.

**10.** Một Client bị mất response sau refresh commit. Có nên cho bất kỳ request nào mang RT-A nhận lại RT-B trong 5 giây không?  
**Trả lời:** Không. Attacker có RT-A cũng có thể lấy successor. Chỉ cân nhắc recovery có bằng chứng và policy được review; nếu không thể chứng minh, yêu cầu reauthorization.

**11.** RS introspection bị timeout. Có thể kết luận token `active=false` vì nghi replay không?  
**Trả lời:** Không. Đó là trạng thái **không xác minh được**; nếu không có cache còn hiệu lực, RS phải fail closed và xử lý lỗi dịch vụ.

**12.** Authorization code đã được đổi một lần rồi bị gửi lại. Điều tra cần xem gì?  
**Trả lời:** Authoritative consumed state, Client/redirect/PKCE binding, request IDs, retries/callback duplication và tokens đã phát; AS phải từ chối code reuse theo profile.

**13.** Vì sao token fingerprint cần có issuer partition?  
**Trả lời:** Để liên kết trong miền tin cậy đúng và tránh trộn sự kiện giữa issuer/tenant; token fingerprint không thay issuer validation.

**14.** Một DPoP proof hợp lệ chữ ký nhưng `ath` không khớp token ở RS. Có được chấp nhận không?  
**Trả lời:** Không. Cần xác minh chữ ký **và** method/URI, thời gian, nonce nếu cần, `ath` và key binding.

**15.** Khi sự kiện replay xảy ra sau một bản phát hành SDK, bước tiếp theo tốt là gì?  
**Trả lời:** Đối chiếu Client build, retry logic và concurrency với AS authoritative transitions, song song áp reuse policy; không tự kết luận bug nên bỏ qua mọi cảnh báo.

## 36. Tài liệu tiêu chuẩn tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Authorization Code Grant, yêu cầu code one-time use, refresh token grant, Client/grant binding và `invalid_grant`.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): tính chất bearer access token và các lỗi `invalid_token`/`insufficient_scope` ở RS.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata scope/audience/expiration và ranh giới xác minh opaque token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi token và tác động tới grant/token liên quan.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): ràng buộc authorization code với `code_verifier`; khác refresh token reuse.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): client assertion, chữ ký/claims và replay policy theo AS.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication và proof-of-possession qua chứng chỉ.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): `jti`, `iat`, `htm`, `htu`, `ath`, nonce và phòng chống proof replay.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bảo vệ refresh token bằng rotation/sender constraint, phát hiện reuse và giới hạn token theft.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc access token với resource/audience, tránh token substitution.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): xác minh JWT access token tại RS; JWT vẫn có audience/scope/expiration.

**Tổng kết:** Điều tra replay trong OAuth 2.0 là quá trình **phân biệt hành vi dùng token hợp lệ với việc tái sử dụng credential trái quy tắc**, dựa trên AS authoritative state, RS decisions, cryptographic sender binding, transaction sequence và evidence từ Client/proxy. **Bearer access token thường được dùng lặp lại hợp lệ**; **refresh token đã consumed, authorization code và DPoP proof** có cơ chế one-time/replay riêng cần kiểm. Dù cảnh báo là bug Client hay tấn công, hệ thống vẫn phải giữ **atomic rotation, scope/audience validation, revocation, expiry, cache consistency và fail-closed**, đồng thời lưu audit đủ điều tra mà **không làm lộ credential**.
