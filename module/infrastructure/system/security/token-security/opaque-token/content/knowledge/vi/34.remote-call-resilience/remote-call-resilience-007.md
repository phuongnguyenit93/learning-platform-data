# Fallback an toàn khi Remote Call Introspection của Opaque Access Token gặp sự cố

## 1. Bối cảnh: Authorization Server tạm thời không thể trả lời

Giả sử **Tasks API** là OAuth 2.0 **Resource Server (RS)**, bảo vệ dữ liệu bằng **opaque access token**. Mỗi request mang Bearer token cần được xác minh trạng thái qua **Authorization Server (AS)** hoặc một **kết quả introspection đã được xác minh và còn hiệu lực**.

```http
GET /api/tasks/42 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_DEMO_ACCESS_TOKEN
```

Thông thường, RS gọi endpoint introspection theo RFC 7662:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <resource-server-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_ACCESS_TOKEN&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "exp": 1893456000
}
```

Nhưng nếu AS bị lỗi kết nối, quá tải, trả HTTP 5xx hoặc hết thời gian chờ, RS không nhận được bằng chứng mới rằng token còn hợp lệ. Vấn đề đặt ra là:

> **Có thể dùng fallback để API vẫn phục vụ request mà không mở một đường vòng qua xác thực không?**

Câu trả lời: **mặc định phải fail closed**. Có thể cân nhắc dùng một **snapshot introspection trước đó đã được xác minh**, nếu và chỉ nếu nó **vẫn còn trong giới hạn thời gian, audience, issuer, token type, sender proof và chính sách thu hồi** được chấp thuận. Không có snapshot hợp lệ thì **không tạo authenticated principal**.

Một fallback an toàn **không phải** là `permitAll()`, không phải "cho mọi token active khi AS lỗi", cũng không phải "tạm bỏ kiểm scope cho user đã từng đăng nhập".

Bài này thuộc chương **Remote call resilience**, đề mục **Fallback an toàn**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Mục tiêu module là hiểu opaque access token trong OAuth 2.0, khác JWT ở cách xác minh, rồi thiết kế introspection, audience, scope, expiration, revocation, caching và khả năng chịu lỗi một cách an toàn.

## 2. Mục tiêu học tập

Sau bài này, người đọc có thể:

1. Định nghĩa chính xác **fallback**, **fail closed**, **fail open**, **positive cache**, **negative cache** và **degraded mode** trong xác thực OAuth.
2. Phân biệt AS trả **`active=false`** với AS **không thể trả lời đáng tin**.
3. Xây dựng cây quyết định cho lần xác minh token mới, cache hit và dependency outage.
4. Biết **khi nào tuyệt đối không được fallback** kể cả đang có áp lực availability.
5. Đặt điều kiện để sử dụng cached verified metadata mà không kéo dài token vượt `exp`.
6. Duy trì issuer/audience/type/scope/tenant/object authorization và sender binding khi fallback.
7. Hiểu quan hệ giữa positive-cache TTL, revoke propagation và security SLO.
8. Chọn route-level fallback policy theo mức nhạy cảm của operation.
9. Thiết kế circuit breaker, timeout, retry budget, bulkhead và backpressure mà **không cấp quyền**.
10. Ngăn race hồi sinh token sau revocation, tránh cache key trộn issuer/tenant.
11. Xác định giới hạn của failover giữa các AS endpoints hoặc regions.
12. Tích hợp Spring Security 6.x với một fallback component có outcome được phân loại rõ.
13. Kiểm thử bằng mock AS, time manipulation, concurrency, revocation events và chaos scenarios.
14. Viết runbook xử lý AS outage mà không để on-call phải tắt authentication.
15. Định lượng acceptance criteria và audit quyết định đánh đổi bảo mật–availability.

**Phiên bản minh họa:** Java 17+, Spring Boot 3.x, Spring Security 6.x, **Servlet/MVC**. Các API/constructor Spring thay đổi theo phiên bản; code minh họa cần compile/test với dependency được khóa. Với WebFlux, dùng reactive introspection/filter chain tương ứng, tránh block event loop bằng synchronous HTTP call.

## 3. Những khái niệm dễ nhầm

| Khái niệm | Ý nghĩa | Có cấp quyền mới không? |
|---|---|---|
| **Introspection trực tiếp** | RS hỏi AS ngay tại request và nhận kết quả hợp lệ. | Chỉ nếu `active=true` và chính sách RS đạt. |
| **Positive cache hit** | RS tái dùng kết quả active **đã xác minh** trong TTL. | Có thể, trong quyền và tuổi thọ đã được phép. |
| **Negative cache hit** | RS nhớ AS đã trả `active=false`. | **Không**, chỉ để từ chối nhanh. |
| **Fallback khi AS outage** | RS chuyển sang nguồn tin cậy dự phòng hoặc cached evidence. | Chỉ nếu nguồn có chứng cứ đáp ứng security policy. |
| **Fail closed** | Không có bằng chứng hợp lệ → từ chối protected operation. | **Không**. |
| **Fail open** | Không xác minh được → cho qua. | **Có, không an toàn**. |
| **Fail fresh** | Operation yêu cầu xác minh online gần nhất, không chấp nhận cached snapshot trong outage. | Không khi AS không sẵn sàng. |
| **Degraded mode** | Giảm chức năng, giới hạn tải, hoặc chỉ dùng public/safe routes. | Không được tự tăng quyền. |
| **Circuit breaker** | Dừng gọi dependency đang lỗi để giảm cascade. | **Không** tự cho phép request. |
| **Retry** | Thử gọi lại AS có giới hạn. | Không thay điều kiện xác minh. |
| **Revocation staleness budget** | Thời gian tối đa chấp nhận thông tin `active=true` cũ sau AS đổi trạng thái. | Là một giới hạn rủi ro, không bảo đảm tức thì. |

**Một positive cache hit thường đã là một cơ chế hạn chế gọi AS.** Trong outage, sử dụng entry đó chỉ an toàn nếu chính sách vốn **cho phép entry tiếp tục hợp lệ đến deadline định trước**, không âm thầm "gia hạn thêm 30 phút" vì AS lỗi.

## 4. Vì sao fallback xác thực khác fallback của service thông thường?

Với product catalog, khi hệ thống recommendation lỗi có thể trả "không có gợi ý" hoặc dùng dữ liệu cũ. Nhưng với **authentication**, lỗi dependency không đơn thuần là trải nghiệm:

- Opaque bearer token bị đánh cắp có thể đã bị AS **revoke**.
- AS có thể đã vô hiệu hóa Client/grant/subject nhưng RS chưa biết.
- Token có thể **expired** hoặc không dành cho API này.
- Cache metadata có thể chứa scope/tenant đã bị thay đổi.
- Một HTTP 401 của AS có thể là **credential RS introspection sai** do rotation, không phải user token invalid.

Do đó, trong fallback không được tự suy "không nghe phản đối" thành "được phép". **Bằng chứng hợp lệ phải có nguồn, phạm vi, tuổi và điều kiện thu hồi kiểm chứng được.**

### 4.1. Availability và security không phải hai nút bật/tắt đơn giản

Một hệ thống có thể vẫn hoạt động khi AS outage bằng cách:

- Duy trì **public health/status routes** đã được công bố.
- Dùng một **verified positive cache còn hạn** cho read operations ít nhạy cảm theo policy.
- Từ chối các **write/admin/financial operations** yêu cầu fresh verification.
- Rate limit, shed load, giữ HTTP server phục vụ đúng phần được phép.
- Trả service-unavailable một cách rõ ràng, không yêu cầu mọi user login lại khi AS hỏng.

Đây là **các chính sách tách biệt**, không phải flag `security.enabled=false`.

## 5. Nguyên tắc bất biến của fallback an toàn

1. **Không nâng quyền:** cached principal không được có thêm scope/role/tenant so với metadata đã được xác minh.
2. **Không xác thực token lạ:** token chưa từng introspect active và chưa có verified snapshot phù hợp thì **không tạo principal**.
3. **Không hồi sinh token invalid:** AS đã trả confirmed `active=false` hoặc event revoke có thẩm quyền thì không lấy snapshot cũ để cho qua.
4. **Không vượt expiry:** `now >= exp` hoặc cache-deadline đã qua thì reject; outage không làm `exp` dài hơn.
5. **Không đổi trust domain:** chỉ dùng cached evidence đúng issuer, recipient/audience, client/tenant policy.
6. **Không bỏ sender binding:** DPoP/mTLS-bound token phải kèm proof được kiểm tra cho **request hiện tại**.
7. **Không bỏ authorization:** scope, route, ownership và object permission vẫn được thực thi.
8. **Không chuyển lỗi thành `active=false` giả:** AS timeout khác confirmed inactive, cần telemetry riêng.
9. **Không trộn AS credentials:** fallback tới endpoint khác phải trong trusted issuer group với caller auth riêng hợp lệ.
10. **Không để phép thử nghiệm thay production policy:** fallback cho local tests không được bật toàn cục trong prod.
11. **Không kéo dài TTL trong outage:** budget phải xác lập **trước** khi dependency bị lỗi.
12. **Không trả thông tin nhạy cảm:** public error, logs, metrics không chứa raw bearer token, secret hay full introspection response.

Nếu không chứng minh được bất kỳ invariant bắt buộc nào, **deny**.

## 6. Cây quyết định fallback cho một request

```mermaid
flowchart TD
    A[Protected API nhận Bearer token T] --> B{Có token hợp lệ về transport?}
    B -->|Không / malformed| X[Authentication deny]
    B -->|Có| C{Có thông tin revoke/deny có thẩm quyền?}
    C -->|Có| X
    C -->|Không| D{Có verified positive snapshot còn hợp lệ?}
    D -->|Có| E{Route chấp nhận snapshot và các ràng buộc đều đạt?}
    E -->|Có| F[Tiếp tục scope và object authorization]
    E -->|Không| G{Trusted AS sẵn sàng?}
    D -->|Không| G
    G -->|Có| H[Gọi introspection qua HTTPS]
    G -->|Circuit open / outage| I{Có verified snapshot được policy cho phép fallback?}
    I -->|Có| F
    I -->|Không| U[Không thể xác minh: fail closed]
    H --> J{Kết quả AS?}
    J -->|active=false| X
    J -->|active=true| K{Metadata đạt policy?}
    K -->|Có| L[Lưu snapshot với TTL bounded]
    L --> F
    K -->|Không| X
    J -->|Transport/protocol failure| I
    F --> M{Route scope, tenant, object policy đạt?}
    M -->|Có| P[Permit request]
    M -->|Không| Y[Authorization deny]
```

Sơ đồ là **logic chính sách**, không phải chính xác thứ tự filters của Spring. Một cache hit có thể được dùng trước khi gọi AS theo cache policy; nếu operation bắt buộc fresh verification thì không dùng cache. Trên đường lỗi, **fallback không bỏ qua kiểm metadata**.

### 6.1. Một chi tiết quan trọng về thứ tự

Nếu chính request vừa nhận được **`active=false`** từ AS (hoặc biết token bị revoked từ nguồn đáng tin), **không** fallback về cached `active=true`. Fallback chỉ dành cho **không thể xác minh do lỗi phụ thuộc có thể phân loại**, không dành để ghi đè kết luận phủ định mới.

### 6.2. Nếu vừa có cache hit vừa có sự kiện revoke?

Một hệ thống có invalidation/tombstone phải ưu tiên trạng thái revoke có thẩm quyền. Cache hit không thể vượt qua tombstone có version mới hơn. Khi không có bảo đảm mạnh, giới hạn TTL và cân nhắc fail-fresh cho operation nhạy cảm.

## 7. Phân loại chính xác kết quả introspection

| Tình huống | AS HTTP result | Có token-state evidence? | Chính sách fallback |
|---|---|---|---|
| Active verified | 200, JSON `active=true`. | Có, còn kiểm metadata. | Có thể lưu bounded snapshot; route policy quyết định. |
| Inactive confirmed | 200, JSON `active=false`. | Có, kết luận không active cho caller. | **Cấm dùng positive snapshot cũ** để override. |
| JSON `active` là string hoặc thiếu. | 200 malformed response. | Không đủ. | Fail closed; tùy policy có thể dùng existing verified snapshot hợp lệ, nhưng protocol error có thể khiến risk policy chặn fallback. |
| RS Client authentication sai. | AS 401/403. | Không có introspection result tin cậy. | Fail closed; mặc định không coi là transient network outage. |
| AS bị rate limit. | AS 429. | Không có trạng thái token. | Degrade/limit; fallback có kiểm soát nếu verified snapshot còn hạn. |
| AS internal error. | AS 500/502/503. | Không có trạng thái token. | Fallback bounded chỉ khi đủ điều kiện; khác thì deny. |
| DNS/connect/read timeout. | Không có usable HTTP result. | Không. | Fallback bounded theo policy hoặc deny. |
| TLS hostname/cert invalid. | Transport trust failure. | Không. | **Chặn**; không trust-all. Chính sách nghiêm ngặt nên không dùng đây làm lý do kích hoạt fallback tự động. |
| Redirect sang host khác. | HTTP 301/302/307/308. | Không. | Không tự follow với token/secret; coi configuration/trust problem. |
| Issuer/audience mismatch. | 200 `active=true` nhưng resource policy sai. | Có metadata nhưng không hợp lệ cho RS. | **Không fallback** bằng kết quả cũ cho sai resource. |
| Scope thiếu. | 200 `active=true` scope insufficient. | Token active, không đủ quyền. | Không tăng scope; authorization deny. |
| Cached snapshot quá hạn. | Không cần AS mới để biết TTL hết. | Không còn bằng chứng được policy chấp nhận. | **Không sử dụng**. |

**Rất quan trọng:** Dù AS credential error, TLS failure, invalid JSON hay AS 5xx đều không được cho phép token mới, **mỗi lỗi có mức độ rủi ro khác nhau**. Với policy production, có thể chặn fallback hoàn toàn khi **trust/integrity failure**, chỉ cho bounded cache trên outage **availability** đã được phân loại.

## 8. Phân biệt fail closed, fail open và bounded cached fallback

### 8.1. Fail closed

```text
if (tokenValidationEvidenceUnavailable):
    rejectProtectedRequest()
```

Đây là **mặc định an toàn**. Có thể trả HTTP 503 cho dependency unavailable theo error contract được cấu hình, nhưng không nhất thiết mọi Spring default tự trả 503.

### 8.2. Fail open — phản ví dụ

```java
// KHÔNG DÙNG: cấp quyền khi AS không phản hồi
try {
    return delegate.introspect(token);
} catch (Exception ignored) {
    return authenticatedPrincipalWithAllAuthorities();
}
```

Điều này biến AS outage thành cơ hội gọi API cho token rác, token revoked hoặc bị đánh cắp.

### 8.3. Bounded cached fallback

```text
if AS is unavailable:
    snapshot = verifiedStore.find(rawToken, trustedContext)
    if snapshot exists and
       snapshot.isWithinPreviouslyApprovedDeadline(now) and
       snapshot.matchesIssuerAudienceAndTenant() and
       not snapshot.isKnownRevoked() and
       routePolicy.allowsCachedVerification() and
       senderProofIsValidForCurrentRequest():
        use snapshot's ORIGINAL verified principal/authorities
    else:
        fail closed
```

Chỉ tái dùng **bằng chứng đã tồn tại và còn được policy chấp nhận**, không biến thiếu bằng chứng thành quyền mới.

### 8.4. Fail fresh

Với operation như thu hồi credential, chuyển tiền hoặc thay đổi IAM, hệ thống có thể quyết định yêu cầu **fresh online verification** tại request. Nếu AS outage thì **deny/service unavailable**, kể cả snapshot có cache TTL còn vài giây. Đây là một **security policy theo hành động** chứ không phải default của Spring Security.

## 9. Trường hợp nào tuyệt đối không được fallback cho phép?

Một bảng hard-stop, trước mọi cân nhắc availability:

| Điều kiện | Kết luận |
|---|---|
| Không có Bearer token ở protected route. | Từ chối. |
| Token parse lỗi, request malformed/ambiguous. | Từ chối. |
| AS vừa trả confirmed `active=false`. | Từ chối. |
| Token đã biết revoked qua AS commit/event đáng tin. | Từ chối, không dùng entry cũ. |
| `exp` đã qua hoặc cache-deadline đã hết. | Từ chối. |
| Snapshot không có bằng chứng issuer/audience theo contract. | Từ chối. |
| Snapshot của AS-B nhưng route chỉ trust AS-A. | Từ chối. |
| Snapshot của Billing nhưng operation ở Tasks. | Từ chối. |
| Scope/role hiện tại không đủ. | Từ chối authorization. |
| Sender-bound proof không hợp lệ/thiếu. | Từ chối authentication. |
| Object/tenant ownership không đạt. | Từ chối authorization. |
| Route có policy **fresh-required**. | Không dùng cached fallback. |
| Cache có integrity/version/tombstone conflict. | Từ chối. |
| Credential/protocol/TLS integrity bị nghi compromised. | Không chuyển sang "allow all"; incident policy có thể đóng fallback. |

Một lưu ý: biết token `active=false` từ AS không nhất thiết biết nguyên nhân (unknown/expired/revoked/caller policy). Nhưng **đủ để không cho qua**.

## 10. Verified snapshot cần chứa những gì?

Không cache chỉ một Boolean `active=true` rồi mặc định cấp quyền. Cần thông tin và provenance để kiểm policy.

Ví dụ cấu trúc logic:

```json
{
  "result": "ACTIVE_VERIFIED",
  "trusted_issuer_id": "auth-main",
  "recipient": "tasks-resource-server",
  "audiences": ["https://tasks-api.example.com"],
  "subject_type": "user",
  "subject_id": "user-42",
  "client_id": "tasks-web",
  "scopes": ["tasks:read"],
  "token_type": "access_token",
  "token_expires_at": "2030-01-01T00:00:00Z",
  "verified_at": "2029-12-31T23:59:50Z",
  "cache_not_after": "2029-12-31T23:59:55Z",
  "source": "AS_INTROSPECTION",
  "grant_epoch": 12
}
```

Đây là **schema tùy chỉnh minh họa**, không phải chuẩn RFC 7662 hay cấu trúc built-in của Spring.

Các trường có vai trò:

- **Provenance:** kết quả tới từ AS/recipient/trust domain nào?
- **Audience/issuer:** có áp dụng cho RS đang xử lý request không?
- **Principal/scopes:** đúng quyền đã xác minh, không tự bổ sung.
- **`token_expires_at`:** không dùng sau hạn token.
- **`verified_at`:** độ tuổi thông tin; phục vụ security audit.
- **`cache_not_after`:** thời hạn cuối cùng được policy cho dùng evidence, kể cả outage.
- **Grant/token version:** phục vụ tombstone/invalidation khi AS hỗ trợ.
- **Sender binding:** phải được kiểm **mỗi request**, không chỉ lưu `cnf` rồi bỏ proof.

### 10.1. Không yêu cầu AS trả mọi metadata chuẩn hóa này

RFC 7662 định nghĩa `active` và các metadata tùy chọn. Nếu RS cần `aud`, `exp` hoặc `token_type`, cần **contract với AS hoặc trusted binding tương đương**. Không tự bịa metadata khi AS không trả.

### 10.2. Cache principal có phải luôn an toàn?

Cached `OAuth2AuthenticatedPrincipal` có thể chứa PII và attributes không cần thiết. Nên giữ dữ liệu tối thiểu, bảo vệ cache bằng ACL/TLS/encryption-at-rest theo threat model, đặt retention, và tránh đưa object permission chưa kiểm vào principal.

### 10.3. Không cache principal trực tiếp xuyên ứng dụng

Một Java in-process object không tự tương thích với Redis serializer hoặc các phiên bản Spring khác nhau. Nếu distributed cache, nên dùng schema explicit, versioned, integrity-protected, deserialize strict và validate policy trước khi xây principal.

## 11. TTL: giới hạn thời hạn fallback từ trước outage

Giả sử:

```text
Token exp:              10:05:00
Last successful check:  10:00:00
Max verified-cache TTL: 5 seconds
Current time:           10:00:03

Allowed cache deadline = 10:00:05
At 10:00:03: có thể dùng nếu policy cho phép.
At 10:00:06: không được dùng, dù AS vẫn outage.
```

Một upper bound minh họa:

\[
T_{\mathrm{cache\_not\_after}} \le
\min\!\left(T_{\mathrm{token\_exp}},
T_{\mathrm{verified\_at}} + T_{\mathrm{policy\_TTL}},
T_{\mathrm{revocation\_budget\_deadline}}\right)
\]

**Không phải công thức RFC bắt buộc**; đó là một cách ghi guardrails. Revocation staleness là **thuộc tính end-to-end**; TTL là một trong nhiều thành phần.

### 11.1. Không cho phép kiểu "TTL hết thì gia hạn khi AS outage"

```text
BAD:
  cache_expires_at = now + 5s whenever AS timeout

GOOD:
  cache_expires_at = fixed deadline from previous successful verification
  AS timeout does not move deadline
```

Nếu mỗi request lỗi lại reset TTL, một bearer token revoked có thể được chấp nhận vô hạn trong outage.

### 11.2. Đồng hồ và clock skew

- `exp` theo token profile thường là epoch seconds trong introspection metadata.
- RS nodes phải đồng bộ giờ bằng NTP hoặc giải pháp tương đương.
- Một số cache hỗ trợ monotonic deadlines cho local elapsed-time TTL; khi dùng wall-clock timestamps vẫn cần kiểm expiry đúng.
- Không tự cộng grace không giới hạn để che clock skew.
- Với multi-region, đừng để node bị lệch giờ kéo dài fallback.

### 11.3. Token không có `exp`?

Nếu AS không cung cấp `exp`, một cache TTL ngắn vẫn cần policy maximum validity/contract đáng tin, và không được suy rằng token sống vô hạn. Với operation nhạy cảm, chọn fail-fresh nếu không xác định được upper bound an toàn.

## 12. Revocation SLO chi phối TTL fallback

Giả định hệ thống yêu cầu: **token bị revoke phải bị tất cả RS từ chối không quá 5 giây sau authoritative AS commit**.

```text
10:00:00 RS introspect T => active=true, cache TTL 4s.
10:00:01 AS commit revoke T.
10:00:02 AS event invalidation đang transit.
10:00:03 RS có thể còn dùng cache nếu event chưa đến.
10:00:04 Cache deadline -> RS không dùng snapshot cũ nữa.
```

Nếu cache TTL 30 giây, dù có cơ chế invalidation, một event bị mất có thể làm token vẫn active trong 30 giây và vi phạm yêu cầu 5 giây.

### 12.1. Trễ từ nhiều tầng

Thời gian effective revocation gồm tối thiểu:

```text
AS authoritative revoke commit
  -> AS store/cache/replica visibility
  -> event publication/transport if any
  -> RS cache invalidation or TTL expiry
  -> time of RS final authorization decision
```

**Chỉ đo HTTP 200 của `/revoke` không chứng minh RS đã chặn token**.

### 12.2. Bảo đảm "tức thì" không thể chỉ nhờ positive cache

Nếu yêu cầu **zero staleness** sau revoke commit, một RS còn tin cached positive evidence mà không có một cơ chế nhất quán mạnh sẽ không đáp ứng được. Cần thiết kế online/strong consistency, version kiểm trước quyết định, hoặc chấp nhận hạn chế availability khi AS không sẵn sàng.

### 12.3. Fallback policy và emergency incident

Khi nghi bị lộ credential trên diện rộng, Security team có thể **tạm tắt cached fallback** cho toàn hệ thống hoặc một client/tenant, chuyển sang **fresh required** để giảm rủi ro. Policy này cần governance, rollout, kiểm soát quyền và audit — không phải header do Client điều khiển.

## 13. Risk tier: không phải endpoint nào cũng có cùng fallback policy

| Route/operation (minh họa) | Mức nhạy cảm | Gợi ý policy trong AS outage |
|---|---|---|
| `GET /actuator/health` public đúng thiết kế. | Thấp, không trả dữ liệu user. | Không phụ thuộc bearer; giới hạn health details. |
| `GET /api/catalog/public`. | Thấp nếu thật sự public. | Có thể phục vụ độc lập, không tự mở thêm route. |
| `GET /api/tasks/me`. | Có dữ liệu user. | Có thể cân nhắc verified-cache bounded tùy threat model. |
| `GET /api/tasks/{id}`. | Có thể nhạy cảm theo tenant. | Cần object policy; cache chỉ khi còn hạn và được phê duyệt. |
| `POST /api/tasks`. | Tạo dữ liệu. | Cân nhắc fresh-only hoặc cache bounded rất ngắn theo yêu cầu sản phẩm. |
| `DELETE /api/tasks/{id}`. | Thao tác phá hủy. | Thường ưu tiên **fresh verification required**. |
| `POST /api/users/{id}/change-password`. | Nhạy cảm cao. | **Fail fresh**; xác minh bổ sung theo security policy. |
| `POST /api/admin/rotate-keys`. | Đặc quyền rất cao. | **Không fallback bằng cached bearer**. |
| `POST /api/payments/transfer`. | Rủi ro tài chính. | **Fail fresh**, có thể yêu cầu step-up/transaction authorization. |
| `POST /oauth2/revoke` ở AS. | Điều khiển trạng thái token. | Không được bảo vệ chỉ bằng một cache RS tùy tiện. |

Các quyết định là **ví dụ kiến trúc, không phải quy định toàn ngành**. Độ nhạy cảm cần được đánh giá trên dữ liệu thật, bất biến nghiệp vụ, attacker model và yêu cầu pháp lý/tuân thủ.

### 13.1. Một vấn đề với method/path policy

Nếu chỉ phân loại `GET` là low risk, một GET endpoint như `/api/export-all-customers` vẫn có thể cực kỳ nhạy cảm. Không gán policy dựa vào HTTP verb đơn lẻ.

### 13.2. Authorization phải bảo vệ theo object

Một token active và `SCOPE_tasks:read` có thể vẫn không được xem task của tenant khác. Cached introspection **không cache quyền object tùy ý**; vẫn phải check ownership/tenant tại business layer.

### 13.3. Dùng một route-aware authorization layer

`OpaqueTokenIntrospector` chỉ nhận token, thông thường **không biết route nào đang được gọi**. Đừng cố hack `HttpServletRequest`/ThreadLocal vào introspector để quyết định cached fallback toàn cục một cách khó kiểm soát. Tốt hơn: xây verified evidence policy rõ ràng và áp route-level **freshness requirement** ở Spring authorization manager/method layer hoặc chọn các `SecurityFilterChain`/introspectors tách biệt có controlled routing.

## 14. Độ tin cậy của cache key: token string không đủ ngữ cảnh

Một cơ chế cache cần tránh trộn trust domains:

```text
Token T, AS-A, recipient Tasks  -> verified scope=tasks:read
Token T, AS-B, recipient Billing -> unknown/different metadata

Không được cache key chỉ là T nếu hai context khác nhau.
```

Một lựa chọn:

```text
key = HMAC_SHA256(
    serverSideCacheKey,
    issuerPartition + "|" +
    resourceServerRecipient + "|" +
    tokenKind + "|" +
    rawOpaqueToken
)
```

**Đây là pseudocode**, cần encode field boundaries rõ, key rotation và key-scoping.

### 14.1. Vì sao dùng HMAC thay raw token?

Raw Bearer token là credential; nếu Redis keys hoặc cache diagnostics bị lộ, attacker có thể dùng trực tiếp. HMAC với khóa bảo vệ làm giảm rủi ro khôi phục raw token từ cache key, nhưng **không thay quyền truy cập cache**, và digest vẫn có thể là identifier có khả năng liên kết.

### 14.2. Namespace khi nhiều tenant

Một multi-tenant RS phải có issuer/tenant/recipient policy binding đáng tin trước khi look up cache. Không cho Client tự đặt namespace arbitrary để tìm cached principal của tenant khác.

### 14.3. Cần phân biệt token và session

Không dùng chỉ `sub=user-42` làm cache key. Một user có thể có nhiều access tokens khác scope/audience/expiry/revocation state. Cache `active=true` theo user ID có thể cấp nhầm quyền cho token mới hoặc revoked token.

### 14.4. Đồng bộ TTL giữa L1/L2

Nếu có L1 local + L2 Redis, deadline mỗi tầng không được mở rộng lẫn nhau. Không gán TTL 5s mới mỗi khi chuyển entry từ L2 lên L1 nếu thời hạn gốc chỉ còn 1s.

## 15. Negative cache không phải fallback authentication

Negative cache ghi nhận `active=false` để **deny nhanh**, không phải để cho phép:

```text
AS HTTP 200 active=false   => có thể cache DENY ngắn.
AS HTTP 5xx/timeout        => không cache như confirmed inactive.
AS HTTP 401 caller-auth    => không cache như token invalid.
```

### 15.1. Vì sao cần phân loại?

Nếu AS outage 30 giây mà RS cache mọi timeout thành `active=false` trong 10 phút, sau AS recovery người dùng hợp lệ vẫn bị từ chối, còn dashboard báo nhầm "token revocation spike".

### 15.2. Negative caching phải bounded

Attacker có thể gửi hàng triệu chuỗi token giả khác nhau; tạo negative cache entry cho mỗi chuỗi gây memory/Redis DoS. Cần size bound, admission/rate limit, short TTL và không log raw tokens.

### 15.3. Không ghi đè confirmed deny bằng cached allow

Khi AS trả `active=false` cho T, **đừng fallback cached `active=true`** vì suy rằng AS đang lỗi. Đây là **một kết quả protocol hợp lệ**, không phải dependency outage. Nếu AS có replication inconsistency dẫn đến false negative, cần sửa consistency ở AS, không tự cho phép token ở RS dựa trên kết quả cũ.

## 16. Retry: cải thiện xác minh, không tăng quyền

Một retry có thể giảm ảnh hưởng của lỗi ngắn, nhưng cũng làm nặng thêm outage nếu không giới hạn.

| Kết quả | Retry? | Lý do |
|---|---|---|
| `active=false`. | Không. | Negative token result có thẩm quyền. |
| `active=true` đã xác minh. | Không. | Đã có kết quả; chuyển sang authorization. |
| AS HTTP 401/403 caller-auth. | Không tự retry giống cũ. | Secret/permission/config sai. |
| AS HTTP 429. | Có thể có backoff nếu latency budget cho phép. | Tránh thundering herd. |
| AS HTTP 500/502/503. | Có thể bounded retry sau jitter. | Transient availability failure. |
| Connect timeout/refused. | Có thể bounded retry trusted host. | Không mở đường tới AS không trusted. |
| TLS cert/hostname mismatch. | Không với TLS disabled. | Trust boundary không được hạ thấp. |
| JSON `active` malformed. | Không vô hạn. | Protocol bug/integration failure. |
| Wrong aud/scope. | Không để cấp quyền. | Resource policy không đổi sau retry. |

### 16.1. Tổng thời gian chờ

Nếu mỗi request timeout 2 giây, 3 retries có thể tiêu ít nhất 6 giây chưa kể backoff. Cần **overall authentication deadline**, không chỉ per-attempt read timeout.

### 16.2. Client retries sau lỗi API

Nếu RS trả 503 khi AS outage, OAuth Client không nên liên tục refresh token, vì token endpoint của AS có thể cũng lỗi. Dùng exponential backoff + jitter + request idempotency và giới hạn concurrency.

### 16.3. Single-flight khi nhiều request cùng token

Nếu 500 requests cùng T cache miss, có thể coalesce một introspection in-flight theo **token digest + trusted context**. Nhưng vẫn cần max waiter count và total budget, không cho một hot token chiếm toàn bộ threads.

## 17. Circuit breaker: fallback vẫn phải có bằng chứng

Một circuit breaker có thể có trạng thái:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Failure threshold theo rolling window
    OPEN --> HALF_OPEN: Hết recovery wait / policy
    HALF_OPEN --> CLOSED: Probe thành công
    HALF_OPEN --> OPEN: Probe lỗi
```

Cần hiểu:

- **CLOSED:** gọi AS bình thường.
- **OPEN:** không gọi AS tới khi chính sách cho probe; không suy token active.
- **HALF_OPEN:** cho số lượng probe nhỏ kiểm khả năng hồi phục.
- **AS return `active=false`:** là **protocol result hợp lệ**, không nên tự coi là **availability failure** để mở circuit.
- **AS timeout/5xx:** có thể đếm là dependency failure.
- **AS 401 caller auth:** là config/security failure, nên alert và có thể chặn thay vì cứ retry.
- **TLS trust error:** cần incident/config fix, không lùi về HTTP/anonymous.

### 17.1. Breaker không thay cache policy

```text
Circuit OPEN + verified cached result còn hạn + allowed route:
    có thể dùng snapshot sau đầy đủ checks.

Circuit OPEN + no cached result:
    fail closed.

Circuit OPEN + revoked token:
    reject.

Circuit OPEN + route fresh-required:
    fail closed.
```

### 17.2. Breaker scope

Nên partition theo **trusted AS cluster/issuer**, không dùng một breaker chung khiến AS-A outage làm AS-B bị chặn nếu hai domains độc lập. Nhưng partition phải bounded tránh untrusted tenant labels tạo vô hạn breaker instances.

### 17.3. Timeout khi circuit half-open

Probe cần giới hạn concurrency và deadline; không dùng token thật từ người dùng làm "random health probe" rồi ghi response/metadata vào log. Có thể dùng synthetic AS-health probe theo contract nhưng không giả định health probe thành công chứng minh mọi user token hợp lệ.

## 18. Bulkhead, backpressure và load shedding

Một hệ thống fail closed vẫn có thể tự gây outage nếu mỗi request chờ AS quá lâu.

### 18.1. Bulkhead

Giới hạn số introspection calls đồng thời, ví dụ bằng semaphore hoặc bounded HTTP connection pool. Request vượt capacity có thể bị từ chối nhanh **không cấp principal**, thay vì chiếm thêm threads.

### 18.2. Queue và timeout

Nếu RS có 400 servlet threads và AS chậm, 400 requests chưa authenticated có thể giữ threads lâu. Dùng bounded queue/wait, rate limiting và deadline ở edge/RS/HTTP client.

### 18.3. Load shedding và response

Từ chối request khi hệ thống quá tải có thể trả 429 hoặc 503 tùy contract. Không phải mọi request shed load đều là `invalid_token`; telemetry phải phân biệt capacity failure với token state.

### 18.4. Quota theo caller đã xác minh?

Trước authentication, RS chưa thể tin user identity. Có thể áp IP/network/risk rate limit với giới hạn của IP spoofing/NAT và policy riêng. Sau verification, có thể áp per-client/subject rate limits; không sử dụng raw token làm metrics label.

### 18.5. Bảo vệ chính AS

Các RS có thể có breaker/retry limits; AS cần client-level quotas, introspection throughput capacity, TLS/authentication enforcement và anti-abuse controls. Không để một Client có token giả gây chi phí DB lookup không kiểm soát.

## 19. Trusted failover khác với "thử một AS khác"

Nếu AS có nhiều replicas của cùng issuer:

```text
https://introspect-a.auth.example.com
https://introspect-b.auth.example.com
```

RS có thể chọn một backup endpoint **khi**:

1. Cả hai endpoints nằm trong **trusted issuer/AS group** đã cấu hình sẵn.
2. Caller credentials được AS chấp nhận và quản lý đúng domain.
3. TLS/hostname verification và egress allowlist đúng.
4. Token state/replicas/`active` semantics nhất quán theo SLO.
5. Không tự follow redirect sang host ngoài registry.
6. Không biến `active=false` từ endpoint A thành lý do "hỏi tới B cho tới khi được true".
7. Retry/failover có overall deadline và không gây duplicate storm.

### 19.1. Failover nguy hiểm trong multi-issuer

Một token của issuer A không được gửi sang issuer B chỉ vì A outage. Opaque token string không tự chứng minh issuer; routing phải dựa trên **trusted context**.

### 19.2. Backup AS replication lag

Nếu backup replica lag so với revoke commit, endpoint B có thể trả `active=true` cho token đã bị revoke. Vì vậy "có dự phòng AS" không tự bảo đảm fallback an toàn; phải đo consistency và cache invalidate.

### 19.3. DNS và region routing

Service discovery có thể tự chuyển traffic sang AS replica khác. Cần kiểm truststore, certificate, AS caller authorization, endpoint metadata disclosure, privacy và commit visibility. Không giả định "cùng domain" bảo đảm state đã đồng bộ.

## 20. Invalidations và tombstones ngăn token hồi sinh

Một race thường gặp:

```text
T0: RS bắt đầu introspect T, nhận state version 7 ở replica cũ.
T1: AS commit revoke T, state version 8.
T2: Revoke event đến RS cache, xóa key T.
T3: Introspection từ T0 trả active=true (version 7).
T4: RS ghi active=true vào cache sau khi đã xóa.
```

**Chỉ xóa key khi revoke là chưa đủ**. Phải ngăn snapshot version cũ ghi đè tombstone mới, bằng version/CAS, epoch, fencing token, hoặc kiến trúc có consistency tương đương.

### 20.1. Ví dụ quy tắc cập nhật version

```text
if token_revoked_tombstone.version >= incoming_snapshot.version:
    do not cache incoming_snapshot
    do not authorize with incoming_snapshot

if incoming_snapshot.timestamp exceeds allowed age:
    do not cache/authorize
```

Cần cẩn trọng: mọi AS đều có `version` chuẩn trong RFC 7662? **Không.** Đây là extension/hệ thống nội bộ nếu được thiết kế và AS cung cấp chính xác.

### 20.2. Không cho phép stale positive cache sau known revoke

Nếu RS đã nhận authoritative revoke event cho token T, không dùng positive entry cũ chỉ vì cache còn TTL. Tombstone/revoke state phải ưu tiên.

### 20.3. Không ghi bản thân access token vào revoke event/log

Các revoke events có thể mang protected digest/opaque internal ID có ràng buộc context, không phát raw bearer token qua messaging bus cho mọi consumer. Event integrity/access control và data retention quan trọng.

## 21. Sender-constrained tokens: fallback không bỏ proof mỗi request

Với **Bearer token** thuần túy, ai giữ chuỗi có thể sử dụng trong phạm vi token còn active. Với **DPoP/mTLS-bound access tokens**, RS phải kiểm bằng chứng người trình token:

- **DPoP:** proof signature, `htm`/`htu`, `iat`, `jti`/nonce, `ath` và key binding theo RFC 9449.
- **mTLS:** certificate/key binding theo RFC 8705 và trust boundary proxy.
- **Replay controls:** không chỉ tin metadata `cnf` đã cache mà bỏ phần proof request hiện tại.

Một cached introspection result cho biết token trước đây active; nó **không xác minh** DPoP proof mới hoặc mTLS certificate của request mới. Fallback chỉ được phép khi **cả hai điều kiện** đạt: token state evidence đủ mới theo policy **và** sender proof hợp lệ.

## 22. Scope và object authorization trong chế độ degraded

Ví dụ token T đã được xác minh với:

```json
{
  "active": true,
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "sub": "user-42",
  "exp": 1893456000
}
```

Khi AS outage, nếu T có snapshot valid:

- `GET /api/tasks/42` có thể vượt qua **authentication** nếu route cho cached fallback.
- `DELETE /api/tasks/42` yêu cầu `tasks:delete`, vẫn phải **403**.
- `GET /api/tasks/task-owned-by-user-99` vẫn phải bị business authorization từ chối.
- `GET /api/billing/invoices` phải bị từ chối vì sai audience/resource.
- `POST /api/admin/change-role` có thể yêu cầu fresh verification và không dùng cached fallback.

**Fallback không được đổi `SCOPE_tasks:read` thành `ROLE_ADMIN`, không tự tạo scopes mới, không miễn quyền object/tenant để "giảm tải".**

## 23. Threat model: attacker có thể cố tình gây outage để dùng token cũ

Một hệ thống fail-open cho attacker mục tiêu rõ: **làm AS unavailable**, rồi trình token đã revoked/expired hoặc token không hợp lệ.

Kịch bản tấn công:

1. Attacker đánh cắp bearer token T.
2. Chủ token phát hiện và revoke T tại AS.
3. Attacker kích hoạt hoặc lợi dụng AS/RS network outage.
4. RS bật "temporary accept all", hoặc kéo dài positive TTL vô hạn.
5. Attacker tiếp tục gọi protected APIs.

### 23.1. Rủi ro có chủ ý khi dùng cached fallback

Ngay cả **bounded** verified cache cũng có một cửa sổ staleness: nếu AS revoke tại t1, RS có thể không biết cho tới TTL/event. Không được mô tả fallback là "bảo đảm chống token revoked tuyệt đối"; nó là **đánh đổi có giới hạn**.

### 23.2. Security acceptance phải được phê duyệt

Các policy nên ghi rõ:

- Những routes được phép cache fallback.
- TTL tối đa và expiration upper bound.
- Revocation SLO và security impact khi vượt.
- Nguồn trusted AS/recipient/tenant.
- Người có quyền bật/tắt policy ở production.
- Alert, monitoring, rollback và periodic review.
- Incident override chuyển sang fresh-only khi nguy cơ bị đánh cắp token tăng.

### 23.3. Không có một config flag `fallback.enabled=true` tự bảo mật

Một biến tùy chỉnh trong YAML chỉ là dữ liệu cấu hình. Nó không tự xây verified-cache trust, revoke protections, sender binding và authorization. Nếu code không thực thi invariant và tests, flag đó có thể trở thành **đường bypass**.

## 24. SLO và SLI: đo fallback có thực sự an toàn không?

| Chỉ số | Cách đo | Điều phát hiện |
|---|---|---|
| `introspection_success_rate` | AS verified results / attempts. | Tình trạng dependency. |
| `introspection_dependency_error_rate` | Timeout/5xx/TLS/caller auth error phân loại. | Outage hay cấu hình hỏng. |
| `introspection_latency_p95_p99` | Duration outbound requests theo trusted AS. | Khi nào cần breaker/bulkhead. |
| `verified_fallback_total` | Số lần dùng snapshot valid trong degraded mode. | Mức phụ thuộc vào cache. |
| `fallback_denied_total` | Snapshot absent/expired/trust mismatch/route fresh-only. | Bằng chứng không đủ. |
| `fallback_snapshot_age_seconds` | Age của snapshot được permit. | Staleness thực tế. |
| `fallback_deadline_remaining_seconds` | Thời gian còn đến policy deadline. | Rủi ro sát expiry. |
| `known_revoke_bypass_total` | Phải luôn 0; test/alert khi positive snapshot override tombstone. | Lỗ hổng nghiêm trọng. |
| `revocation_effective_delay_seconds` | AS commit → RS cuối cùng deny. | Đạt revocation SLO? |
| `breaker_open_seconds` | Thời gian từng AS breaker open. | Dependency và overload. |
| `bulkhead_rejected_total` | Requests không thể chờ introspection. | Capacity/DoS. |
| `authz_denied_total{rule_class}` | Scope/object/tenant denial sau authentication. | Không lẫn authn với authz. |

Tránh gắn raw token, `sub`, email, full IP hoặc HMAC fingerprint vào metric labels. Với event security cần correlation, lưu trong protected audit với hạn quyền và retention phù hợp.

### 24.1. Không đánh lừa dashboard bằng status 401

AS HTTP 401 do RS Client secret sai khác với Resource Server HTTP 401 `invalid_token` trả Client. Phải tách `as_http_status` và `rs_http_status` theo outcome source.

### 24.2. Revocation propagation test cần chạy lúc outage

Một phương án test thực tế: phát T, verify/cache, revoke tại AS, làm mất đường RS→AS và quan sát lúc các RS từ chối T theo policy. Nếu TTL vượt SLO, architecture chưa đạt dù filter xử lý HTTP status đúng.

### 24.3. Budget không chỉ là average

Một p99 latency tăng, retry storm hoặc lag một region có thể vi phạm SLO dù average bình thường. Cần measurements theo region/trusted issuer/risk tier và workload peak.

## 25. Spring Boot cấu hình opaque Resource Server

Một Resource Server Servlet có thể cấu hình `application.yml`:

```yaml
spring:
  application:
    name: tasks-resource-server
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: ${OAUTH2_INTROSPECTION_URI}
          client-id: ${OAUTH2_INTROSPECTION_CLIENT_ID}
          client-secret: ${OAUTH2_INTROSPECTION_CLIENT_SECRET}
```

Đây là **Spring Boot built-in properties** cho opaque introspection trong các phiên bản Boot 3.x thông thường. Chúng **không tự tạo cache, circuit breaker, TTL fallback hay route-level fresh-only policy**.

### 25.1. Dependencies

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-web")
    implementation("org.springframework.boot:spring-boot-starter-security")
    implementation("org.springframework.boot:spring-boot-starter-oauth2-resource-server")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.security:spring-security-test")
}
```

Để dùng Resilience4j hoặc một cache library, phải thêm dependency tương ứng và cấu hình/wire thật. Không giả định `spring-boot-starter-oauth2-resource-server` tự cung cấp một circuit breaker hoặc distributed cache.

### 25.2. Custom policy configuration

```yaml
app:
  security:
    opaque:
      trusted-issuer: "https://auth.example.com"
      expected-audience: "https://tasks-api.example.com"
      normal-positive-cache-ttl: 3s
      max-degraded-snapshot-age: 3s
      revoke-staleness-budget: 5s
      connect-timeout: 500ms
      response-timeout: 800ms
      introspection-max-concurrency: 64
      allow-cached-fallback-for-low-risk-reads: true
      require-fresh-for-admin: true
```

**Tất cả keys `app.security.opaque.*` là custom**, không phải Spring Security properties tiêu chuẩn. Một Boolean tên "allow cached fallback" sẽ **không tự bảo đảm fallback an toàn** nếu code không áp đúng TTL, trust context, route policy, revoke event và fail-closed rules.

Các giá trị là **ví dụ để thảo luận**; timeout 800ms, TTL 3s hay concurrency 64 không phải recommendations mặc định cho mọi hệ thống.

### 25.3. Đừng để flag bảo mật có default accept-all

Tránh:

```yaml
app:
  security:
    opaque:
      expected-audience: "*"
      allow-on-introspection-error: true  # PHẢN VÍ DỤ
```

Thiết kế tốt nên **fail startup** nếu expected audience/trusted issuer/credential không hợp lệ hoặc policy quan trọng thiếu.

## 26. Vị trí gắn fallback trong Spring Security

```mermaid
flowchart TD
    REQ[HTTP Bearer request] --> CHAIN[SecurityFilterChain]
    CHAIN --> BF[BearerTokenAuthenticationFilter]
    BF --> PROVIDER[OpaqueTokenAuthenticationProvider]
    PROVIDER --> INTRO[Resilient OpaqueTokenIntrospector]
    INTRO --> VERIFIER[Typed remote verification client]
    VERIFIER --> AS[Trusted AS HTTPS introspection]
    INTRO --> CACHE[Verified snapshot store]
    INTRO --> REVOKE[Revoke index / tombstones]
    INTRO --> POLICY[Cache TTL / issuer / audience checks]
    INTRO -->|Verified principal only| AUTHZ[Request/method authorization]
    AUTHZ --> DOMAIN[Object & tenant authorization]
    INTRO -->|No valid evidence| DENY[Authentication failure / safe error]
```

Một điểm thiết kế quan trọng: **`OpaqueTokenIntrospector` nhận token**, không có parameter chuẩn cho HTTP route/method. Nếu muốn **fresh-only cho admin operations**, thường dễ chứng minh an toàn hơn khi:

- Tách SecurityFilterChain với **một fresh introspector** dành cho routes nhạy cảm.
- Tách cached introspector dành cho nhóm routes chỉ cho phép bounded snapshot.
- Hoặc xây một policy layer có authenticated context và request action classification được đảm bảo, không tự sử dụng untrusted HTTP header để chọn mức bảo vệ.

Không dựa vào `ThreadLocal` tùy tiện trong introspector để quyết định quyền theo pathname, vì dễ sai với async execution/multiple filter chains.

## 27. Kiến trúc kết quả có kiểu rõ: Active, Inactive, Unavailable, Integrity failure

Một lỗi nguy hiểm là catch mọi exception rồi thử lấy cache:

```java
// PHẢN VÍ DỤ: mọi lỗi đều xem là lỗi mạng có thể fallback.
try {
    return delegate.introspect(rawToken);
} catch (RuntimeException any) {
    return cache.getOrAllow(rawToken);
}
```

Đoạn này có thể hồi sinh token `active=false`, che lỗi trust hoặc cho qua schema malformed.

Thay vào đó, phân loại **remote outcome trước khi quyết định fallback**.

### 27.1. Mô hình các outcome

```java
// Các kiểu minh họa Java 17, không phải class của Spring.

sealed interface RemoteOutcome
    permits VerifiedActive, VerifiedInactive,
            TemporarilyUnavailable, TrustOrProtocolFailure {}

record VerifiedActive(
    VerifiedSnapshot snapshot
) implements RemoteOutcome {}

record VerifiedInactive() implements RemoteOutcome {}

record TemporarilyUnavailable(
    String safeReasonClass
) implements RemoteOutcome {}

record TrustOrProtocolFailure(
    String safeReasonClass
) implements RemoteOutcome {}
```

Trong một implementation, `VerifiedActive` chỉ được tạo sau khi AS trả `active=true` đúng schema và metadata đạt trust policy. `VerifiedInactive` chỉ từ **AS response `active=false` có thẩm quyền**. `TemporarilyUnavailable` áp dụng cho timeout/5xx/429 được phân loại. `TrustOrProtocolFailure` bao gồm TLS trust failure, redirect tới host lạ, JSON/schema error hoặc AS caller auth misconfiguration theo policy.

### 27.2. Trách nhiệm của HTTP adapter

```text
TrustedRemoteVerifier.verify(token) -> RemoteOutcome

1. Gọi fixed/allowlisted HTTPS AS endpoint.
2. Authenticate RS introspection caller.
3. Giới hạn redirect/size/timeouts.
4. Parse HTTP status và JSON active Boolean chính xác.
5. Phân biệt active=false vs không thể xác minh.
6. Kiểm đúng issuer/audience/type/expiry contract.
7. Không in token, Basic secret hoặc response PII.
8. Không cấp principal trong nhánh unavailable/error.
```

**Đây là interface/contract nội bộ cần hiện thực**, không phải `NimbusOpaqueTokenIntrospector` tự có mọi outcome classes này. Nếu dùng built-in introspector, adapter phải xử lý các exception theo đúng version đã khóa và kiểm bằng integration tests, **không bắt bằng chuỗi message**.

### 27.3. Không downgrade trust error thành availability error

Một HTTP 401 từ AS có thể là RS client secret bị rotate; một TLS hostname mismatch có thể là cấu hình sai hoặc MITM. Không biến mọi trường hợp thành "transient outage, hãy tin cache" nếu chính sách nghiêm ngặt cấm.

## 28. Reference design: cấu trúc Java cho verified cached fallback

Một ví dụ **thiết kế minh họa**, tách trách nhiệm để có thể test:

```java
import java.time.Instant;
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;

// Snapshot chỉ tồn tại sau một lần introspection active đã xác minh.
record VerifiedSnapshot(
    OAuth2AuthenticatedPrincipal principal,
    String trustedIssuer,
    String expectedAudience,
    Instant tokenExpiresAt,
    Instant verifiedAt,
    Instant cacheNotAfter,
    long stateVersion
) {}

interface VerifiedSnapshotStore {
    Optional<VerifiedSnapshot> find(String protectedKey);
    void put(String protectedKey, VerifiedSnapshot value);
    void invalidate(String protectedKey);
}

interface RevocationLedger {
    // Version/tombstone do AS hoặc control-plane tin cậy phát.
    boolean isKnownRevoked(String protectedKey, long snapshotVersion);
}

interface TokenKeyDeriver {
    // Trả protected HMAC digest có issuer/recipient context.
    String derive(String rawToken, String trustedIssuer, String recipient);
}

interface TrustedRemoteVerifier {
    // Transport đã phân loại chính xác result và trust/protocol failures.
    RemoteOutcome verify(String rawToken);
}
```

### 28.1. Vì sao không chỉ lưu `principal`?

Không có `verifiedAt` và `cacheNotAfter`, code không biết entry đã quá staleness budget chưa. Không có issuer/recipient binding, có nguy cơ cache mix-up. Không có revoke version/tombstone, một stale write có thể hồi sinh token.

### 28.2. Một method chính sách nên dễ test độc lập

```java
import java.time.Clock;
import java.time.Instant;

final class SnapshotEligibility {

    private final Clock clock;
    private final RevocationLedger revocations;
    private final String trustedIssuer;
    private final String expectedAudience;

    SnapshotEligibility(
        Clock clock,
        RevocationLedger revocations,
        String trustedIssuer,
        String expectedAudience
    ) {
        this.clock = clock;
        this.revocations = revocations;
        this.trustedIssuer = trustedIssuer;
        this.expectedAudience = expectedAudience;
    }

    boolean canUse(
        String protectedKey,
        VerifiedSnapshot snapshot
    ) {
        Instant now = clock.instant();

        // Không dùng khi đã tới hạn token hay hạn cache.
        if (!now.isBefore(snapshot.tokenExpiresAt())) {
            return false;
        }
        if (!now.isBefore(snapshot.cacheNotAfter())) {
            return false;
        }

        if (!trustedIssuer.equals(snapshot.trustedIssuer())) {
            return false;
        }
        if (!expectedAudience.equals(snapshot.expectedAudience())) {
            return false;
        }

        if (revocations.isKnownRevoked(
            protectedKey,
            snapshot.stateVersion()
        )) {
            return false;
        }

        return true;
    }
}
```

**Giới hạn của ví dụ:**

- `RevocationLedger.isKnownRevoked` với dữ liệu thiếu hoặc ledger outage không tự chứng minh token chưa revoked. Mức độ **freshness/consistency** của ledger phải nằm trong threat model. Với critical operations, fail fresh.
- `expectedAudience` là binding được xác minh lúc lưu; vẫn cần kiểm membership exact từ AS verified metadata.
- `principal`/authorities phải là metadata **đã được verified và least-privilege**.
- Nếu token không có `exp`, cần validity upper bound tin cậy riêng; không tạo `Instant.MAX` vì tiện.
- `Instant` dùng wall-clock; production cần đảm bảo đồng bộ đồng hồ, cache monotonic expiration và skew policy.
- Với sender-bound tokens, **proof mỗi request** được xác minh bên ngoài cache.
- Bảng quyền đối tượng/tenant phải được kiểm mỗi operation, không chỉ lúc introspect.

### 28.3. Chính sách fresh-only không đưa vào eligibility global

`SnapshotEligibility` chỉ trả câu hỏi "snapshot có còn hợp lệ theo giới hạn chưa?". Route policy còn phải trả câu hỏi **"operation này có chấp nhận cached evidence không?"**. Một snapshot eligible cho GET không tự được dùng cho DELETE/admin.

## 29. Reference design: thuật toán fallback xử lý đúng confirmed inactive

Giả mã chuẩn dễ review:

```text
function introspectWithSafeFallback(token, trustedContext, routePolicy):
    protectedKey = HMAC(token, trustedContext)

    if knownAuthoritativeRevoke(protectedKey):
        deny()

    if routePolicy.allowsCache:
        snapshot = verifiedStore.find(protectedKey)
        if snapshot is eligible and proofForCurrentRequestValid:
            return verifiedPrincipalWithOriginalAuthorities(snapshot)

    outcome = trustedRemoteVerifier.verify(token)

    if outcome is VerifiedInactive:
        verifiedStore.invalidate(protectedKey)
        denyInvalidToken()  // KHÔNG fallback

    if outcome is VerifiedActive:
        snapshot = outcome.snapshot
        ensureTrustedContextAndAudienceAndExp(snapshot)
        ensureNotKnownRevoked(snapshot.version)
        storeWithPreviouslyFixedDeadline(snapshot)
        return snapshot.principal

    if outcome is TrustOrProtocolFailure:
        // Policy nghiêm ngặt có thể chặn mọi fallback.
        failClosedWithSafeError()

    if outcome is TemporarilyUnavailable:
        if routePolicy.requiresFresh:
            failClosed()
        snapshot = verifiedStore.find(protectedKey)
        if snapshot is eligible and proofForCurrentRequestValid:
            return snapshot.principal  // Bounded fallback
        failClosed()

    failClosed()
```

### 29.1. Tại sao có cache lookup cả trước và sau remote call?

Khi cache có verified snapshot đủ tốt, có thể tránh gọi AS. Khi cache miss nhưng có một transaction concurrent vừa cập nhật snapshot trước khi remote failure trả về, có thể kiểm lại cache theo consistency policy. **Tuy nhiên không được dùng recheck sau `active=false`**, và phải ngăn stale writes/tombstones.

### 29.2. Không nên để mọi exception rơi vào `TemporarilyUnavailable`

Typed classifier phải tách malformed `active`, AS Client authentication 401/403, unknown redirects và TLS integrity failures. Nếu không tin classifier, tốt hơn là **fail closed không cache fallback**, thay vì cố gắng đoán.

### 29.3. Scope và issuer trong cached evidence

Snapshot phải có metadata đúng, nhưng policy route tiếp tục kiểm `hasAuthority("SCOPE_tasks:read")` và business object authorization. Không để introspector cấp thêm authorities trong fallback.

### 29.4. Kiểm snapshot sau khi lấy

Dù `VerifiedSnapshotStore` chỉ được code trusted ghi, metadata trong Redis có thể corrupt hoặc schema mismatch. Nếu thiếu `cacheNotAfter`, issuer/aud/exp hoặc không đọc được version, **reject snapshot** thay vì default an toàn giả.

## 30. Tích hợp `OpaqueTokenIntrospector` với policy có kiểu

Một Spring Security integration có thể implement `OpaqueTokenIntrospector` như sau (mô hình tham chiếu, cần các interfaces của mục 27–28 và test integration):

```java
import java.util.Optional;

import org.springframework.security.oauth2.core.OAuth2AuthenticatedPrincipal;
import org.springframework.security.oauth2.server.resource.introspection.BadOpaqueTokenException;
import org.springframework.security.oauth2.server.resource.introspection.OAuth2IntrospectionException;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;

final class BoundedFallbackOpaqueTokenIntrospector
    implements OpaqueTokenIntrospector {

    private final TrustedRemoteVerifier remote;
    private final VerifiedSnapshotStore store;
    private final TokenKeyDeriver keys;
    private final SnapshotEligibility eligibility;
    private final String issuer;
    private final String recipient;

    BoundedFallbackOpaqueTokenIntrospector(
        TrustedRemoteVerifier remote,
        VerifiedSnapshotStore store,
        TokenKeyDeriver keys,
        SnapshotEligibility eligibility,
        String issuer,
        String recipient
    ) {
        this.remote = remote;
        this.store = store;
        this.keys = keys;
        this.eligibility = eligibility;
        this.issuer = issuer;
        this.recipient = recipient;
    }

    @Override
    public OAuth2AuthenticatedPrincipal introspect(String token) {
        String key = keys.derive(token, issuer, recipient);

        Optional<VerifiedSnapshot> cached = store.find(key);
        if (cached.isPresent() &&
            eligibility.canUse(key, cached.get())) {
            return cached.get().principal();
        }

        RemoteOutcome outcome = remote.verify(token);

        if (outcome instanceof VerifiedActive active) {
            VerifiedSnapshot s = active.snapshot();

            // Eligibility cũng phải kiểm snapshot vừa xác minh.
            if (!eligibility.canUse(key, s)) {
                throw new BadOpaqueTokenException(
                    "Token is not accepted by this resource"
                );
            }

            store.put(key, s);
            return s.principal();
        }

        if (outcome instanceof VerifiedInactive) {
            store.invalidate(key);
            throw new BadOpaqueTokenException(
                "Token is not active"
            );
        }

        if (outcome instanceof TemporarilyUnavailable) {
            // Có thể có snapshot mới do một request khác đã lưu.
            Optional<VerifiedSnapshot> second = store.find(key);
            if (second.isPresent() &&
                eligibility.canUse(key, second.get())) {
                return second.get().principal();
            }

            // Không tạo principal giả khi AS outage.
            throw new OAuth2IntrospectionException(
                "Token verification temporarily unavailable"
            );
        }

        // Trust/protocol failures không tự kích hoạt fallback.
        throw new OAuth2IntrospectionException(
            "Trusted token verification failed"
        );
    }
}
```

### 30.1. Đọc chính xác giới hạn của code

Code phía trên **minh họa một bounded-cached introspector cho nhóm routes đã chấp thuận cache**. Nó **không** được dùng làm default bean toàn ứng dụng nếu có admin/payment/write operations yêu cầu fresh verification.

Ngoài các interfaces minh họa chưa có implementation, bản production cần:

- **Đặt và enforce deadline** trong `TrustedRemoteVerifier` khi tạo snapshot.
- Verify exact issuer/audience/type/expiry, không nhận bất kỳ remote `active=true` nào.
- Bảo đảm `VerifiedSnapshotStore.put` là **version-fenced atomic write** khi AS có revoke events.
- Dừng sử dụng snapshot có known revoke tombstone hoặc state bị conflict.
- Chính sách sender binding được áp **trong request hiện tại**.
- Cấu hình failure mapping và HTTP response safe (Spring default không đảm bảo luôn 503).
- Kiểm HMAC key lifecycle, anti-DoS, cache resource limits và concurrency.
- Hệ thống monitor/cancel fallback nếu xuất hiện integrity incident.

**Không nên copy code này vào production mà không hoàn thiện các invariants và tests.** Nó là tài liệu giải thích cấu trúc, không phải thư viện bảo mật được phát hành.

### 30.2. Một lỗi tiềm ẩn cần giải quyết khi tích hợp

Nếu snapshot vừa được lưu sau khi revoked event xuất hiện giữa `eligibility.canUse` và `store.put`, vẫn có race. Production phải dùng **atomic fencing/CAS/version** chứ không tin một lần check rồi write, đặc biệt với distributed cache.

### 30.3. Vì sao exception không thể tự bảo đảm 503?

`OAuth2IntrospectionException` đi qua Spring Security/Servlet error handling theo version/config. Kết quả HTTP cuối cùng phụ thuộc filter, authentication entry point và exception mapping; nếu yêu cầu 503, xây một tầng mapping rõ và test. Việc dùng exception với text “temporarily unavailable” **không tự đổi status**.

### 30.4. No-cache operation cần introspector khác

Với admin/fresh-only, sử dụng một introspector gọi AS và chỉ trả verified principal từ lần remote call tại request; **không đọc cache positive để cho phép** khi AS outage. Nếu AS trả inactive hoặc lỗi, fail closed.

## 31. SecurityFilterChain tách policy fresh-only và cached-fallback

Ví dụ ý tưởng wiring Spring Security 6.x Servlet:

```java
package example.tasks.security;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ResilienceSecurityChains {

    @Bean
    @Order(1)
    SecurityFilterChain criticalApi(
        HttpSecurity http,
        @Qualifier("freshIntrospector")
            OpaqueTokenIntrospector fresh
    ) throws Exception {
        http
            .securityMatcher("/api/admin/**", "/api/payments/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/api/admin/**")
                    .hasAuthority("SCOPE_admin:write")
                .requestMatchers("/api/payments/**")
                    .hasAuthority("SCOPE_payments:execute")
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(fresh))
            );
        return http.build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain tasksReadApi(
        HttpSecurity http,
        @Qualifier("boundedFallbackIntrospector")
            OpaqueTokenIntrospector bounded
    ) throws Exception {
        http
            .securityMatcher("/api/tasks/**")
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS
            ))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/tasks/**")
                    .hasAuthority("SCOPE_tasks:read")
                .anyRequest().denyAll() // writes không fallback
            )
            .oauth2ResourceServer(oauth2 -> oauth2
                .opaqueToken(opaque -> opaque.introspector(bounded))
            );
        return http.build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain fallbackDeny(HttpSecurity http)
        throws Exception {
        http.authorizeHttpRequests(auth -> auth
            .anyRequest().denyAll()
        );
        return http.build();
    }
}
```

### 31.1. Đây là routing minh họa, không phải production config hoàn chỉnh

- Các `OpaqueTokenIntrospector` beans phải được khai đúng ở nơi khác, với named qualifiers và dependency injection rõ, không circular.
- `csrf.disable()` chỉ thích hợp API Bearer-only không dựa browser cookie/session auth; ứng dụng BFF có CSRF cần policy khác.
- Public health/CORS preflight chưa được xử lý trong ví dụ, phải cấu hình/tách chain theo nhu cầu.
- `/api/tasks/**` trên example này chỉ cho **GET**; write bị deny, không phải vì "Tasks write không bao giờ được thực hiện" mà vì cần **fresh chain** riêng.
- Nếu dùng object-level policy, cần check ở service/method layer.
- Multiple chains cần kiểm `@Order` và `securityMatcher` bằng negative tests để không lộ route mới.
- API method availability khác theo Spring Security release, cần compile-test.

### 31.2. Cần kiểm cả request không token

Một route không match chain nào có thể không được Spring Security bảo vệ nếu không có fallback. Test direct requests tới mỗi API version/new path không token, wrong audience, wrong scope.

### 31.3. Cần kiểm fallback thật sự không áp vào admin

Cho AS timeout, có verified snapshot cho token T. `GET /api/tasks/me` có thể được phép trong TTL nếu domain policy đạt, nhưng `POST /api/admin/change-role` phải **deny/unavailable**, dù token có scope admin và snapshot còn hạn, vì chain fresh-only.

## 32. Custom HTTP client: timeouts và transport trust

Một Spring Security 6.x implementation có thể dùng framework-provided introspector với custom `RestOperations`:

```java
package example.tasks.security;

import java.time.Duration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.server.resource.introspection.NimbusOpaqueTokenIntrospector;
import org.springframework.security.oauth2.server.resource.introspection.OpaqueTokenIntrospector;
import org.springframework.web.client.RestOperations;

@Configuration
class IntrospectionHttpConfig {

    @Bean("freshIntrospector")
    OpaqueTokenIntrospector freshIntrospector(
        RestTemplateBuilder builder,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.introspection-uri}")
            String uri,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-id}")
            String clientId,
        @Value("${spring.security.oauth2.resourceserver.opaquetoken.client-secret}")
            String secret
    ) {
        RestOperations rest = builder
            .basicAuthentication(clientId, secret)
            .setConnectTimeout(Duration.ofMillis(500))
            .setReadTimeout(Duration.ofMillis(800))
            .build();

        return new NimbusOpaqueTokenIntrospector(uri, rest);
    }
}
```

**Giới hạn:** Tên constructor/method có thể thay đổi hoặc deprecated ở các Spring versions khác. `basicAuthentication` chưa giải quyết mọi Client authentication profile như mTLS/private_key_jwt; phải kiểm interoperability/encoding đặc biệt. Không có circuit breaker, pool sizing, response size, cache, exact audience check hoặc fallback được tự tạo bởi snippet này.

### 32.1. Không cho TLS failover sang HTTP

Nếu AS certificate validation hỏng, tuyệt đối không retry `http://.../introspect` hoặc tắt hostname verification; raw bearer token và RS secret có thể bị lộ.

### 32.2. Không auto-follow redirect tới host lạ

HTTP client phải ngăn tự POST token sang endpoint không trong trusted registry. "AS trả 307" không chứng minh host mới được phê duyệt.

### 32.3. AS HTTP 401 khi RS credential sai

Đừng tiếp tục retry cùng credential hoặc coi user token invalid. Fail closed, alert caller auth/config rotation; nếu có cached fallback policy rất nghiêm, integrity/credential failure thường là lý do chặn automatic fallback cho tới khi xác minh nguyên nhân.

## 33. Typed verifier: parser chặt trước khi tạo `VerifiedActive`

```text
HTTP request to AS:
    POST trusted URL
    form token, optional token_type_hint
    authenticate RS caller over HTTPS

HTTP response:
    if 200:
        require JSON object
        require active is Boolean
        if active == false:
            return VerifiedInactive
        require resource-policy metadata / trusted binding
        validate issuer, aud, type, expiry
        construct least-privilege principal
        compute fixed cache deadline
        return VerifiedActive(snapshot)

    if 401/403:
        return TrustOrProtocolFailure(CALLER_AUTH_CONFIG)

    if 429/5xx/timeout:
        return TemporarilyUnavailable(typed reason)

    if TLS integrity/schema mismatch/untrusted redirect:
        return TrustOrProtocolFailure(typed reason)

    else:
        return TrustOrProtocolFailure(HTTP_PROTOCOL_ERROR)
```

### 33.1. `token_type_hint` chỉ là gợi ý

Gửi `token_type_hint=access_token` không chứng minh token thật là access token. Nếu AS chấp nhận refresh/ID token và RS không kiểm loại, có thể xảy ra token confusion.

### 33.2. Không chấp nhận `active="true"` string

`active` trong RFC 7662 là Boolean. Trả HTTP 200 kèm chuỗi `"true"`/`"false"`, số `1`, `null` hoặc missing phải bị xử lý là **protocol failure**, không được silent-coerce thành verified active.

### 33.3. `exp` và introspection response tùy chọn

Không phải mọi AS đều trả `exp`. Nếu policy cache đòi upper bound mà AS không trả, cần hợp đồng/nguồn đáng tin khác hoặc **không cache để fallback**. Không tự suy "không có exp = không hết hạn".

### 33.4. Response authentication context

TLS xác minh đúng server kết hợp authenticated RS caller/AS permission tạo trust relationship; nhưng nếu proxy/debug interceptor sửa response, vẫn cần response schema/integrity controls theo triển khai. Không tin một JSON `active=true` đến từ untrusted host.

## 34. Test policy bằng thời gian giả lập

Một kiểm thử về fallback không thể chỉ assert "khi AS timeout API vẫn 200". Cần kiểm **deadline** và **trust**.

### 34.1. Test với `Clock.fixed`

Giả sử:

```text
snapshot:
  verified_at     = 2029-12-31T23:59:50Z
  cache_not_after = 2029-12-31T23:59:55Z
  token_exp       = 2030-01-01T00:00:00Z

At 23:59:54Z => eligible for low-risk route
At 23:59:55Z => not eligible
At 00:00:00Z => token expired
```

Thay vì `Thread.sleep(6000)`, inject `Clock` trong `SnapshotEligibility` và dùng fake clock.

### 34.2. Một test Kotlin/Java-style pseudocode

```text
given snapshot verified at T0, cache_deadline=T0+5s
and revocationLedger reports no known revoke
and trust context matches

when clock=T0+4s:
    eligibility.canUse == true

when clock=T0+5s:
    eligibility.canUse == false

when issuer mismatches:
    eligibility.canUse == false

when audience mismatches:
    eligibility.canUse == false

when revoke tombstone version >= snapshot version:
    eligibility.canUse == false
```

### 34.3. Không chỉ kiểm `cache.get`

Một snapshot tồn tại trong Redis không chứng minh nó còn hợp lệ hoặc được phép dùng. Test cần đi qua **policy validation** và kiểm real HTTP request không có principal được tạo khi policy fail.

## 35. Integration test với mock Authorization Server

MockMvc `opaqueToken()` hoặc `@WithMockUser` có thể bypass token authentication; chúng **không kiểm remote HTTP client**. Để kiểm fallback thật:

1. Khởi động Spring Boot app với một fake AS introspection endpoint được inject bằng test config.
2. Gửi **raw synthetic Bearer token** qua HTTP.
3. Fake AS kiểm `POST`, body form token và RS caller credentials.
4. Fake AS trả active true/false/5xx/timeout theo từng test.
5. Kiểm cache state, breaker state và HTTP response của RS.
6. Kiểm **controller không chạy** khi cần deny.
7. Chạy test clock/revocation event và route-level policy.

### 35.1. Scenario A — Token mới trong AS outage

```text
Given:
  AS timeout / breaker OPEN
  T-new không có verified positive snapshot

When:
  GET /api/tasks/me Bearer T-new

Then:
  Authentication DENIED / unavailable
  Controller NOT invoked
  No principal created
  No negative-cache entry "inactive" fabricated
```

### 35.2. Scenario B — Cached token còn đúng policy

```text
Given:
  T-known được AS verify active vào T0
  Snapshot issuer/aud/scope/expiry đúng
  cacheNotAfter = T0+3s
  no known revoke
  Route GET /api/tasks/me allows bounded snapshot

When:
  AS outage tại T0+1s

Then:
  Request có thể được cho phép nếu object policy đạt
  Metrics ghi VERIFIED_FALLBACK
  Snapshot deadline vẫn T0+3s, không bị gia hạn
```

### 35.3. Scenario C — Hết deadline trong outage

```text
Given:
  T-known snapshot cacheNotAfter = T0+3s
  AS vẫn outage tại T0+4s

Then:
  Request denied/unavailable
  Controller NOT called
  No update cacheNotAfter = T0+7s
```

### 35.4. Scenario D — Confirmed inactive override cache

```text
Given:
  T-known cached active=true
  Trusted AS later returns HTTP 200 {"active":false}

Then:
  Invalidate cached positive snapshot
  Reject T-known
  Do NOT use old active=true as fallback
```

### 35.5. Scenario E — Admin fresh-only

```text
Given:
  T-admin has cached verified active scope admin:write
  AS outage

When:
  POST /api/admin/change-role

Then:
  Fresh-only route rejects/unavailable
  Cached snapshot does not authorize admin action
```

## 36. Test failure taxonomy theo HTTP status của AS

| AS/transport response | Expected RS internal outcome | Có được fallback? |
|---|---|---|
| HTTP 200 `active=true`. | `VerifiedActive`. | Không cần fallback, dùng verified result. |
| HTTP 200 `active=false`. | `VerifiedInactive`. | **Không**. |
| HTTP 200 `active="true"`. | `TrustOrProtocolFailure`. | Mặc định không. |
| HTTP 401 RS Client credential. | `TrustOrProtocolFailure`/caller auth error. | Mặc định không. |
| HTTP 403 RS introspection permission. | `TrustOrProtocolFailure`. | Mặc định không. |
| HTTP 429 throttled. | `TemporarilyUnavailable` theo policy. | Chỉ verified cache còn hạn. |
| HTTP 500/502/503. | `TemporarilyUnavailable`. | Chỉ verified cache còn hạn. |
| TCP connect timeout. | `TemporarilyUnavailable`. | Chỉ verified cache còn hạn. |
| DNS failure. | `TemporarilyUnavailable` nếu trusted endpoint, policy cho phép. | Chỉ verified cache còn hạn. |
| TLS hostname mismatch. | `TrustOrProtocolFailure`. | Mặc định không; không trust-all. |
| HTTP 307 to untrusted host. | `TrustOrProtocolFailure`. | Mặc định không; không follow. |
| Response quá lớn. | `TrustOrProtocolFailure`. | Mặc định không. |
| Cache hit expired. | Không hợp lệ. | **Không**. |
| Known revoke tombstone. | `VerifiedInactive`/deny state. | **Không**. |

Các outcome classes **tùy chỉnh** này không phải Spring Security API chuẩn. Cách Spring exception mapping thực tế có thể khác; test integration trên đúng versions.

## 37. Concurrent requests và cache invalidation race tests

### 37.1. Stale-write sau revoke

```text
Test thread A:
    starts remote introspection at stateVersion=7
    waits before writing cache

Test thread B:
    AS commits revoke version=8
    delivers revoke tombstone, invalidates cache

Release thread A:
    attempts cache put active=true/version=7

Expected:
    Atomic version check refuses put
    No RS request can authenticate with stale snapshot
```

### 37.2. Thử nhiều RS nodes

Nếu mỗi RS có L1 local cache, chỉ xóa Redis L2 không đủ để loại bỏ entries ở L1. Test invalidation events, TTL upper bounds, shard/node restarts và network partitions.

### 37.3. Lost invalidation event

Giả lập queue drop một revoke event. Tại thời điểm token bị revoke, TTL phải vẫn ràng buộc staleness theo accepted SLO nếu event không được đảm bảo delivery.

### 37.4. Revoke tombstone retention

Nếu tombstone bị purge quá sớm và một stale active snapshot được rehydrated từ replica/backup, token có thể hồi sinh. Retention/version epoch phải phù hợp token lifetime và recovery threat model.

### 37.5. Replay nhiều requests với cùng token

Đừng đánh đồng Bearer token được dùng nhiều lần với malicious replay; bearer token hợp lệ thường được sử dụng nhiều lần trong lifetime. Điều quan trọng là expiry/revoke/sender constraints và bất thường trong context.

## 38. Game day: mô phỏng AS outage không tắt authentication

Một bài diễn tập có thể thực hiện ở staging:

1. Phát synthetic opaque token T và verify active.
2. Gửi một request mới T-unknown chưa cache.
3. Ngắt route mạng RS→AS hoặc cho mock AS trả 503.
4. Đảm bảo T-unknown bị **deny**, không tạo principal.
5. Đảm bảo T-known được phép cho low-risk route **chỉ khi cacheNotAfter chưa qua**.
6. Đảm bảo admin/fresh-only route không fallback.
7. Chuyển fake clock vượt `cacheNotAfter`, T-known phải bị deny.
8. Khôi phục AS; verify requests bình thường theo token state mới.
9. AS revoke T, xác nhận cache invalidation hoặc TTL khiến RS deny trong SLO.
10. Kiểm dashboard ghi dependency outage, fallback allow, deny reason, latency.
11. Kiểm logs không có raw Bearer token hoặc RS Basic secret.
12. Kiểm automated rollback/feature management không bật `permitAll`.

**Không làm game day với live tokens và production AS nếu chưa có thay đổi/duyệt vận hành phù hợp.** Nếu thực hiện ở production, cần kiểm soát blast radius, change window, synthetic probes và incident readiness.

## 39. Case study A — Team bật `permitAll` khi AS outage

### 39.1. Bối cảnh

Tasks RS phụ thuộc AS. AS gặp lỗi mạng 10 phút, traffic protected API trả errors. Team tạm sửa `SecurityFilterChain.anyRequest().permitAll()`.

### 39.2. Hậu quả

Tất cả protected routes có thể bị truy cập không cần Bearer token đúng; đây là **fail-open vulnerability**, không phải fallback an toàn.

### 39.3. Cách sửa

- Khôi phục request authorization và fail closed.
- Rate limit/circuit breaker để chống thread exhaustion.
- Nếu đã có verified cache trước outage và policy phê duyệt, dùng bounded positive fallback cho low-risk routes.
- Tách fresh-only admin/write operations.
- Kiểm access logs/audit để đánh giá có request không authenticated nào đã được thực hiện trong outage.

### 39.4. Bài học

Availability không được khôi phục bằng cách **bỏ điều kiện xác thực**.

## 40. Case study B — Cứ AS timeout là cộng thêm 5 phút TTL

### 40.1. Bối cảnh

Developer triển khai fallback:

```text
if AS.timeout:
    cache.setExpiry(T, now + 5 minutes)
    return cachedPrincipal
```

AS outage kéo dài 2 giờ, mỗi request lại gia hạn cache; token bị revoke đầu giờ vẫn có thể được chấp nhận.

### 40.2. Root cause

**Sliding TTL trong outage** biến snapshot cũ thành bằng chứng không hết hạn.

### 40.3. Sửa

Thiết lập **immutable cacheNotAfter** tại thời điểm successful introspection. Mỗi lần dùng snapshot không được reset deadline; clamp token exp và revocation budget. Nếu quá hạn, fail closed.

### 40.4. Bài học

Fallback bounded phải có deadline **cố định từ bằng chứng đã xác minh**, không dựa vào lúc dependency fail.

## 41. Case study C — AS HTTP 401 bị coi là token inactive

### 41.1. Bối cảnh

AS rotate `client-secret` của Tasks RS. Pod RS vẫn dùng secret cũ. Mọi outbound `POST /introspect` nhận AS HTTP 401.

### 41.2. Sai lầm

Hệ thống phân loại tất cả `401` thành `invalid_token`, negative-cache user access tokens 15 phút và buộc Client đăng nhập lại.

### 41.3. Kết quả

AS không hề xác minh `active=false`; lỗi là **RS introspection caller authentication**. Sau khi secret được sửa, một số tokens hợp lệ vẫn bị reject do negative cache sai.

### 41.4. Cách sửa

- Phân biệt **AS HTTP 401** với **RS HTTP 401**.
- Không negative-cache AS caller-auth errors như token inactive.
- Fail closed khi AS chưa xác minh token, không dùng `permitAll`.
- Rotate/rollout secret manager đúng quy trình, test synthetic introspection.
- Alert phân loại `CALLER_AUTH_ERROR` và đo recovery.

### 41.5. Bài học

**Lỗi xác thực của Resource Server khi gọi AS không phải bằng chứng Access Token của người dùng đã bị revoke.** Fallback policy cần typed outcome, không dựa vào HTTP status trùng nhau.

## 42. Case study D — Admin request lọt qua cache trong AS outage

### 42.1. Bối cảnh

Ứng dụng có một `OpaqueTokenIntrospector` dùng cached fallback cho tất cả routes, gồm:

```http
POST /api/admin/grant-role HTTP/1.1
Authorization: Bearer opq_ADMIN_TOKEN
```

Admin token được introspect `active=true` ba giây trước. AS outage sau khi quyền admin bị thu hồi; RS tiếp tục dùng snapshot.

### 42.2. Vấn đề

Với thao tác cấp quyền IAM, business policy có thể yêu cầu **fresh verification** và quyền cập nhật từ authoritative source. Một snapshot hợp lệ về TTL chưa đủ để đáp ứng chính sách này.

### 42.3. Sửa

Tách **fresh-only SecurityFilterChain/introspector** cho admin, không dùng cached fallback khi AS unavailable. Bổ sung method authorization và kiểm trạng thái quyền thực tế từ authoritative IAM/policy store nếu hành động đòi consistency.

### 42.4. Bài học

**Có snapshot còn hạn** không đồng nghĩa **mọi operation được phép fallback**. Bảo mật phải được định nghĩa theo action/data sensitivity.

## 43. Case study E — Stale replica trả active sau revoke

### 43.1. Bối cảnh

AS có primary DB và replica introspection. Sau revoke:

```text
Primary: T.revoked=true, version 22
Replica: T.active=true, version 21 (replication lag)
```

RS đang failover sang backup AS replica. Backup trả `active=true` và RS lưu snapshot mới.

### 43.2. Tác động

Token vừa bị thu hồi vẫn có thể được cho phép; nếu snapshot được cache lâu, ảnh hưởng còn kéo dài quá replication lag.

### 43.3. Sửa

- AS introspection contract phải có authoritative revocation visibility phù hợp SLO.
- Fencing token/grant versions hoặc revoke tombstones khi có nguồn version tin cậy.
- Failover giữa AS replicas chỉ khi consistency đã được xác nhận.
- TTL đủ ngắn và đo commit→deny trên từng region.
- Với critical operations, cân nhắc chỉ dùng authoritative/fresh endpoint.

### 43.4. Bài học

**Đổi endpoint để tăng availability không được làm giảm độ tin cậy của trạng thái revoke.**

## 44. Case study F — Cache key không có issuer/recipient

### 44.1. Bối cảnh

Một gateway dùng chung Redis cho Tasks và Billing với cache key:

```text
SHA256(rawToken)
```

Billing đã introspect T và lưu `active=true`. Tasks dùng cùng key và lấy kết quả cũ, trong khi T không được cấp cho Tasks.

### 44.2. Nguy cơ

Cross-resource **token substitution** và metadata leak. Một opaque token active cho Billing không tự có authority đối với Tasks.

### 44.3. Sửa

- HMAC digest với trusted issuer/recipient/tenant context và protected key.
- Cache policy kiểm exact audience và quyền trên Resource Server.
- Không sử dụng shared principal object xuyên service/tenant.
- Test Billing token không thể truy cập Tasks, ngay cả khi cả hai cache hit.

### 44.4. Bài học

**Fallback phải giữ nguyên ranh giới trust**; việc cache "dùng chung cho hiệu suất" có thể tạo bypass.

## 45. Case study G — Lỗi TLS bị xử lý như một outage thông thường

### 45.1. Bối cảnh

AS certificate vừa đổi nhưng truststore của RS chưa cập nhật. Developer bật "ignore certificate errors" hoặc tự chuyển sang HTTP để introspection tiếp tục.

### 45.2. Tác động

RS có thể gửi **raw bearer token và Client authentication credential** cho endpoint chưa xác minh identity, mở nguy cơ MITM/exfiltration.

### 45.3. Sửa

- Fail closed với TLS integrity failure.
- Sửa chain/certificate/truststore và hostname configuration.
- Không auto-follow redirect sang host ngoài trust registry.
- Dùng out-of-band verified config rollout, mTLS/client-auth review.
- Nếu phát hiện secret/token bị lộ, thực hiện incident response và rotate/revoke theo policy.

### 45.4. Bài học

**Failover và fallback không được phá security channel** để duy trì API uptime.

## 46. Ma trận kiểm thử fallback: 76 tình huống

Các test cần kiểm không chỉ HTTP status mà còn **authentication principal, controller side effects, AS call count, snapshot deadline, policy tier, revoke event và logging**.

| # | Nhóm | Tình huống | Kỳ vọng |
|---|---|---|---|
| 1 | Token | Protected route không có Bearer token. | 401/challenge; không tạo principal. |
| 2 | Token | Bearer header malformed. | Reject; không thử cached fallback. |
| 3 | Token | Token lạ T-new, AS timeout. | Deny/unavailable, không cached principal. |
| 4 | Token | Token T-new, circuit breaker OPEN. | Deny, không giả active. |
| 5 | Token | AS trả HTTP 200 `active=false` cho T. | Reject, không fallback positive cũ. |
| 6 | Token | AS trả `active=true` với metadata hợp lệ. | Qua validation, tiếp tục authz. |
| 7 | Token | `active` trả String `"true"`. | Protocol failure, không coerce. |
| 8 | Token | `active` thiếu/null/number. | Protocol failure, fail closed. |
| 9 | Token | Token có `exp` đã qua. | Reject dù cache còn entry. |
| 10 | Token | Token chưa đến `nbf` theo contract. | Reject. |
| 11 | Cache | T đã verify active và cacheNotAfter tương lai. | Có thể dùng ở route low risk. |
| 12 | Cache | T có cacheNotAfter đúng bằng `now`. | Reject; deadline là exclusive. |
| 13 | Cache | T có cacheNotAfter trong quá khứ. | Không permit khi AS outage. |
| 14 | Cache | Snapshot có tokenExpiresAt nhỏ hơn now. | Reject. |
| 15 | Cache | Snapshot thiếu `exp` theo policy cần expiry. | Không cho phép indefinite fallback. |
| 16 | Cache | AS timeout, code định gia hạn TTL. | Test phát hiện và chặn sliding extension. |
| 17 | Cache | AS 5xx, cache còn hạn và policy cho phép. | Có thể dùng; không tăng scope. |
| 18 | Cache | AS outage, cache expired 1 ms. | Deny, không grace tự ý. |
| 19 | Cache | AS unavailable, snapshot chưa từng verify AS. | Deny. |
| 20 | Cache | Snapshot được tạo từ mock auth principal trên prod. | Không chấp nhận trust provenance. |
| 21 | Cache | Snapshot bị corrupt/deserialize sai schema. | Reject, không default allow. |
| 22 | Cache | T active kết quả thuộc AS-A, request trust AS-B. | Reject cross-issuer. |
| 23 | Cache | T active Billing, request tại Tasks. | Reject wrong audience. |
| 24 | Cache | Cache key chỉ dựa `sub` thay token digest. | Test phát hiện token mixing. |
| 25 | Cache | Cache key lưu raw bearer string. | Security review/test fail. |
| 26 | Cache | HMAC key rotation khi cache còn entries. | Không leak, controlled invalidation. |
| 27 | Cache | L1 local TTL reset từ L2 TTL. | Không gia hạn original deadline. |
| 28 | Cache | Positive cache entry có revoke tombstone. | Tombstone thắng, reject. |
| 29 | Cache | Negative-cache confirmed `active=false`. | Deny với bounded TTL/capacity. |
| 30 | Cache | AS timeout bị lưu như confirmed inactive. | Test fail; sửa taxonomy. |
| 31 | Cache | Random token flood làm negative cache tăng mãi. | Bounded admission/size/rate limit. |
| 32 | Cache | Snapshot verified cho token kind refresh. | RS reject token-type confusion. |
| 33 | Revocation | AS commit revoke, RS positive cache còn. | Đo last-deny trong SLO. |
| 34 | Revocation | Stale active write sau revoke tombstone. | Version/CAS/fencing reject. |
| 35 | Revocation | Queue mất revoke event. | TTL vẫn hạn chế staleness. |
| 36 | Revocation | Multi-region revoke propagation chậm. | Alert nếu SLO vượt. |
| 37 | Revocation | Replica AS cũ trả active sau revoke. | Consistency controls phát hiện. |
| 38 | Revocation | Restart RS phục hồi cache snapshot cũ. | Reject nếu deadline/version stale. |
| 39 | Revocation | AS rollback backup trước revoke. | Không hồi sinh token theo recovery policy. |
| 40 | Revocation | Security incident bật fresh-only. | Cache fallback không còn được dùng. |
| 41 | Operation | Low-risk GET có eligible snapshot. | Có thể permit sau object/tenant check. |
| 42 | Operation | GET thuộc task của tenant khác. | Deny object policy dù cache hit. |
| 43 | Operation | DELETE cần `tasks:delete` nhưng T chỉ `tasks:read`. | 403; không nới scope. |
| 44 | Operation | POST admin khi AS timeout, token cached. | Fresh-only denies. |
| 45 | Operation | Transfer tài chính khi AS outage. | Fresh-required/unavailable. |
| 46 | Operation | Health public thật sự. | Có thể phục vụ không token mà không mở API khác. |
| 47 | Operation | Route versioned mới không match API chain. | Fallback default-deny. |
| 48 | Operation | Browser BFF dùng cookie nhưng copy `csrf.disable()`. | Security review/test chặn thiếu CSRF. |
| 49 | Trust | Token active nhưng aud có suffix `.attacker.test`. | Exact match reject. |
| 50 | Trust | Token issuer không trusted. | Reject. |
| 51 | Trust | Multi-issuer chọn URI từ unverified header. | Không gửi token tới attacker host. |
| 52 | Trust | AS 307 redirect ngoài trust domain. | Không follow với token/secret. |
| 53 | Trust | AS certificate hostname mismatch. | Fail closed; không downgrade HTTP. |
| 54 | Trust | DPoP-bound token không có proof mới. | Reject, cache không miễn proof. |
| 55 | Trust | mTLS-bound token thiếu cert binding. | Reject. |
| 56 | Dependency | AS HTTP 401 RS Client credentials sai. | Caller-auth error; không confirmed inactive. |
| 57 | Dependency | AS HTTP 403 RS chưa được authorize. | Fail closed; alert permission. |
| 58 | Dependency | AS HTTP 429 có `Retry-After`. | Bounded backoff; no fail open. |
| 59 | Dependency | AS HTTP 5xx. | Circuit counts failure, fallback bounded hoặc deny. |
| 60 | Dependency | AS HTTP 200 active false. | Không đếm là availability failure. |
| 61 | Dependency | DNS failure. | Policy xử lý, không thử untrusted AS. |
| 62 | Dependency | Connect/read timeout. | Bounded latency, verified-only fallback. |
| 63 | Dependency | AS trả malformed JSON. | Protocol error, không default allow. |
| 64 | Dependency | AS trả oversized response. | Response limit, fail closed. |
| 65 | Resilience | Circuit OPEN không có cache. | Deny, không bypass. |
| 66 | Resilience | Circuit HALF_OPEN chỉ nhận bounded probes. | Không tạo retry flood. |
| 67 | Resilience | Retry active false. | Không retry confirmed inactive. |
| 68 | Resilience | Retry 5xx vượt overall deadline. | Deadline enforcement, request fail closed. |
| 69 | Resilience | 500 concurrent requests cùng T. | Single-flight/bounded waiters. |
| 70 | Resilience | 500 requests token khác nhau. | Bulkhead/rate limiting, không memory exhaustion. |
| 71 | Resilience | Connection pool exhausted. | Shed load/fail closed, no fallback privilege. |
| 72 | Observability | Fallback permit ghi token raw. | Log redaction test fail. |
| 73 | Observability | Metric label là `sub` hoặc token digest. | Reject high-cardinality/privacy leakage. |
| 74 | Observability | AS HTTP 401 bị gộp RS invalid_token. | Metrics phân loại sai -> test fail. |
| 75 | Integration | MockMvc `opaqueToken()` pass nhưng AS HTTP client lỗi. | Raw Bearer + mock AS test phát hiện. |
| 76 | E2E | Issue → cache → outage → expire/revoke → deny. | Không kéo dài token, đạt revocation SLO. |

### 46.1. Những assertions bắt buộc

**Khi deny:**

- Không có authenticated principal được tạo từ lỗi/expired cache.
- Controller/business mutation không được chạy.
- Không có side effect như ghi DB, gửi payment hoặc thay role.
- Không in token/RS secret trong HTTP body, logs, traces.
- `cacheNotAfter` không bị reset.

**Khi bounded fallback permit:**

- Có proof snapshot verified bởi đúng AS/issuer/recipient.
- Token `exp` và cache deadline chưa tới.
- Sender proof nếu profile yêu cầu được xác minh cho request hiện tại.
- Đúng audience, scope, tenant, object policy.
- Metric `VERIFIED_FALLBACK` và snapshot age được đo không chứa identifier nhạy cảm.
- Thao tác nằm trong allowlisted risk tier.

### 46.2. Đừng dùng MockMvc helper để chứng minh fallback hoạt động

`spring-security-test` `opaqueToken()` có thể tiêm authentication giả lập, **bỏ qua remote introspection và cache**. Test fallback cần gửi **raw synthetic Bearer header** với AS stub/HTTP client thật trong test environment.

## 47. Runbook: AS introspection bị outage ở production

### Bước 1 — Xác định nguồn failure

Thu request ID, route template, region, AS alias, HTTP status class, latency, circuit state. Không thu raw Bearer token/Client secret trong ticket.

### Bước 2 — Phân loại kết quả token và dependency

```text
AS HTTP 200 {"active":false} => confirmed inactive; không fallback.
AS HTTP 200 {"active":true}  => resource validation + authorization.
AS HTTP 401/403              => RS caller credentials/permissions.
AS 429/5xx/timeout           => availability failure theo classifier.
TLS trust / malformed JSON   => integrity/protocol issue, policy chặn.
```

### Bước 3 — Kiểm trusted AS endpoint và credential

Kiểm ConfigData/profile/env overrides, AS URI, TLS certificate, RS secret rotation và authorization policy. Không dùng AS URL do Client đề xuất hoặc tắt TLS checks.

### Bước 4 — Kiểm cache evidence thực

Báo cáo số eligible snapshots theo issuer/recipient, tuổi tối đa, cache deadline, `exp` và revoke tombstones. Không yêu cầu in raw token/PII để đếm.

### Bước 5 — Xác nhận active fallback policy

Kiểm low-risk routes nào được phép bounded snapshot, fresh-only routes nào không. Không tạm nới quyền bằng `permitAll` hoặc mở thêm route trong lúc incident.

### Bước 6 — Bảo vệ năng lực RS và AS

Hạ bounded concurrent introspection, rate limit abuse, điều chỉnh circuit breaker/connection pool dựa trên policy đã review. Không tăng retries tới vô hạn.

### Bước 7 — Kiểm revoke incident đặc biệt

Nếu AS outage liên quan credential compromise/revoke incident, **tắt cached fallback** theo emergency policy nếu không còn tin độ mới của token state. Mọi thao tác nhạy cảm phải fail fresh.

### Bước 8 — Quan sát SLO

Theo dõi số requests dùng verified fallback, snapshot age, cache deadline, total dependency errors, error budget và revocation effective delay. Khi snapshot hết hạn, **deny ngay**, không gia hạn.

### Bước 9 — Khôi phục AS

Kiểm HTTPS/token introspection với synthetic tokens, caller authentication, active/inactive responses và latency. Thực hiện half-open probes có giới hạn; không biến AS health thành "mọi token active".

### Bước 10 — Chuyển về normal mode

Đảm bảo cache/trust state hợp lệ, reconcile revoke events và version/tombstones. Nếu nghi lost invalidation events, invalidate affected cache partitions thay vì sử dụng bừa entries cũ.

### Bước 11 — Kiểm dữ liệu nhạy cảm đã lộ

Nếu HTTP log/APM có raw bearer/Basic credentials hoặc redirect sai host, thực hiện incident process: hạn quyền truy cập, revoke/rotate credentials theo phạm vi, đánh giá retention và thông báo người phụ trách. Không hứa đã xóa hoàn toàn backups khi chưa xác minh.

### Bước 12 — Postmortem

Ghi nguyên nhân gốc (AS outage, network, config, caller auth, cache race, trust error), decisions, blast radius, revocation SLO, tests thiếu, ownership và controls mới. Không ghi "token revoked" nếu thực tế chỉ có AS timeout.

## 48. Checklist kiến trúc fallback an toàn

1. Có mô tả rõ mức độ bảo đảm của introspection và trusted AS không?
2. `active=false` có luôn dẫn đến deny, không fallback từ snapshot cũ không?
3. AS network/429/5xx/timeout có được phân loại khác token invalid không?
4. AS HTTP 401/403 caller credential được tách khỏi Bearer invalid token không?
5. TLS/redirect/schema integrity errors có bị chặn theo policy không?
6. Default behavior khi không đủ bằng chứng có **fail closed** không?
7. Có policy nào tự tạo principal/allow-all khi AS outage không?
8. Snapshot được tạo chỉ từ **verified active** với correct metadata không?
9. Snapshot có `verifiedAt`, `cacheNotAfter` và `tokenExpiresAt` đáng tin không?
10. Outage có thể làm reset/extend deadline không? Nếu có, phải sửa.
11. TTL có tuân accepted revocation SLO không?
12. Có kiểm AS replica/cache consistency khi failover không?
13. Có version/tombstone/fencing ngăn stale write sau revoke không?
14. Cache key có protected digest và issuer/recipient context không?
15. Có hạn chế raw token xuất hiện trong Redis keys/logs/metrics không?
16. Negative cache chỉ lưu confirmed inactive, bounded TTL/cardinality không?
17. Multi-tenant/issuer routing có dựa trên trusted context không?
18. Có kiểm exact audience/issuer/type và scope từ verified metadata không?
19. Sender-constrained token proof được kiểm mỗi request không?
20. Domain object ownership/tenant authorization vẫn chạy trong outage không?
21. Route-level critical operations có yêu cầu fresh verification không?
22. Không có broad `permitAll` hoặc fallback chain bypass đúng không?
23. Timeouts, pool acquisition, response size và overall deadline bounded không?
24. Retry không áp `active=false`/wrong scope/credential error không?
25. Circuit breaker OPEN không có nghĩa "skip authentication" đúng không?
26. Bulkhead tránh AS outage làm cạn servlet threads không?
27. Có admission/rate limit cho random token flood không?
28. Public health/status routes có tách khỏi protected API và không lộ secret không?
29. Logs/metrics không chứa raw Bearer, Basic credentials, subject/PII không cần không?
30. Có tests thời gian bằng fake clock, không phụ thuộc sleep dài không?
31. Có raw Bearer + mock AS integration tests cho 200/401/429/5xx/timeout không?
32. Có test stale writes, lost invalidation, region failover và restore backup không?
33. Có test token active đúng scope nhưng sai audience/tenant/object không?
34. Có test admin fresh-only khi AS outage và snapshot vẫn còn hạn không?
35. Có SLO và on-call runbook được security review không?
36. Có emergency "disable fallback" được phân quyền/audit không?
37. Có kiểm source precedence của YAML/env/profiles và secret rotation không?
38. Có người chịu trách nhiệm phê duyệt risk tier theo operation không?

## 49. Những hiểu lầm thường gặp

| Hiểu lầm | Giải thích đúng |
|---|---|
| “AS timeout nghĩa token `active=false`.” | Không; chưa có token-state result. |
| “Có circuit breaker thì API sẽ an toàn và vẫn chạy.” | Breaker chỉ bảo vệ dependency; không cấp quyền. |
| “Fail closed là phải tắt toàn bộ service.” | Có thể phục vụ public routes, nhưng protected operations không được bypass. |
| “Fail open là một fallback bình thường khi OAuth lỗi.” | Nó có thể cho token rác/revoked truy cập dữ liệu. |
| “Token được cache từng active thì outage 1 giờ vẫn dùng được.” | Chỉ trong deadline, `exp` và revocation staleness budget đã chấp thuận. |
| “Gia hạn TTL mỗi lần AS timeout sẽ cải thiện resilience.” | Có thể hồi sinh token đã revoked/expired vô hạn. |
| “Cache chỉ có `active=true` là đủ.” | Cần verified provenance, issuer/aud, scope, expiry, tenant và policy context. |
| “AS HTTP 401 là user token bị revoke.” | Có thể RS Client credentials sai. |
| “RS được dùng cached allow sau AS `active=false`.” | Không, confirmed inactive phải thắng. |
| “Negative cache là fallback để giữ 200.” | Negative cache chỉ giúp reject nhanh. |
| “Circuit half-open probes thành công nghĩa mọi token hợp lệ.” | Chỉ chứng minh một phần dependency availability. |
| “Tăng retries vô hạn làm AS ổn định hơn.” | Tạo retry storm/cascade và vượt deadline. |
| “Backup AS có cùng logo là đáng tin.” | Phải trust registry, đúng issuer/caller auth và consistency. |
| “Cùng raw token string có thể chia cache xuyên AS.” | Cần issuer/recipient/tenant isolation. |
| “Xóa Redis key khi revoke là đủ.” | In-flight stale write có thể repopulate; cần fencing/version. |
| “`GET` luôn ít nhạy cảm, cho cached fallback được.” | GET xuất toàn bộ khách hàng có thể rất nhạy cảm. |
| “Cached principal đủ để gọi API của tenant khác.” | Vẫn cần exact audience và object/tenant authorization. |
| “`scope=tasks:read` có thể tự thành `tasks:write` khi degraded.” | Fallback không nâng quyền. |
| “DPoP proof được kiểm một lần khi cache token.” | Phải verify proof cho mỗi request theo profile. |
| “HTTP 503 của RS là token invalid.” | Có thể AS dependency unavailable theo custom error mapping. |
| “Spring Boot built-in tự bật cache/circuit breaker.” | Cần config/code/dependency và tests cụ thể. |
| “Flag `fallback.enabled=true` tự an toàn.” | Nếu không enforce invariants, có thể trở thành bypass. |
| “MockMvc `opaqueToken()` chứng minh AS outage fallback.” | Helper tạo principal giả; cần raw Bearer integration tests. |
| “Có version field là khỏi cần TTL/SLO.” | Version/tombstone có thể lag/mất; TTL vẫn là guardrail. |
| “Trong sự cố, có thể tắt TLS verification để introspection chạy lại.” | Không; làm mất trust channel và rò token/secret. |

## 50. Câu hỏi tự kiểm tra

**1.** Khi AS introspection bị timeout và RS chưa từng xác minh token T, có được tạo principal từ T không?  
**Trả lời:** Không. Không có verified evidence; fail closed.

**2.** AS trả HTTP 200 `{"active":false}`, RS đang có positive snapshot T. Có được fallback không?  
**Trả lời:** Không. Confirmed inactive phải được ưu tiên và cache cũ phải bị vô hiệu.

**3.** Positive snapshot có `cacheNotAfter=10:00:05`, AS outage lúc 10:00:04. Có thể sử dụng không?  
**Trả lời:** Có thể với route được policy cho phép và nếu token exp, issuer/aud, revoke và mọi authorization checks đạt.

**4.** Nếu request sau xảy ra lúc 10:00:06 mà AS vẫn outage thì sao?  
**Trả lời:** Không dùng snapshot đã quá deadline; fail closed, không gia hạn TTL.

**5.** Tại sao một fallback có TTL bounded vẫn có rủi ro?  
**Trả lời:** AS có thể revoke token sau khi RS cache active; RS chỉ biết khi cache expire/invalidation đến. Phải có accepted revocation staleness budget.

**6.** Circuit breaker OPEN có nghĩa RS cho qua protected API?  
**Trả lời:** Không. Chỉ có thể dùng verified snapshot hợp lệ theo policy hoặc từ chối.

**7.** Vì sao `GET /api/export-customers` không mặc định low risk?  
**Trả lời:** HTTP method GET không cho biết độ nhạy cảm dữ liệu/operation; route phải phân loại theo risk thật.

**8.** Admin change-role trong AS outage có thể dùng cached admin token không?  
**Trả lời:** Nếu policy yêu cầu fresh verification thì không, dù snapshot còn hạn.

**9.** Token active dành cho Billing có thể được Tasks cache fallback không?  
**Trả lời:** Không. Exact audience/resource binding phải đạt; không cross-resource.

**10.** AS HTTP 401 khi gọi introspection có chứng minh T expired không?  
**Trả lời:** Không; có thể RS caller secret/permission sai, chưa có result về token.

**11.** Có thể negative-cache AS HTTP 500 như `active=false` không?  
**Trả lời:** Không, đó là dependency error.

**12.** Tại sao cache key phải chứa issuer/recipient context?  
**Trả lời:** Để tránh trộn verified metadata và quyền giữa AS/RS/tenant khác nhau.

**13.** `sub=user-42` có phải cache key đủ tốt cho mọi access token của user?  
**Trả lời:** Không; cùng user có nhiều tokens khác aud/scope/expiry/revocation state.

**14.** DPoP-bound token có verified positive cache thì proof ở request mới có cần kiểm không?  
**Trả lời:** Có, proof/key/URI/method/replay policy vẫn phải kiểm mỗi request.

**15.** Vì sao negative cache cần bounded cardinality?  
**Trả lời:** Attacker có thể flood hàng triệu random tokens và làm cạn memory.

**16.** AS có hai replicas, backup còn stale active sau revoke. Failover có an toàn tự động không?  
**Trả lời:** Không. Cần trusted issuer binding và authoritative revocation consistency đạt SLO.

**17.** Version/tombstone có tác dụng gì trong cache?  
**Trả lời:** Ngăn snapshot state cũ được ghi lại/được chấp nhận sau revoke version mới.

**18.** Fallback trong Spring nên được bật bằng `anyRequest().permitAll()` không?  
**Trả lời:** Tuyệt đối không; chỉ dùng verified evidence và route authorization.

**19.** Spring Security `OpaqueTokenIntrospector` có trực tiếp biết HTTP route/method không?  
**Trả lời:** Contract chính nhận token; nên tách chains/freshness policy rõ ràng thay vì hack request context trong introspector.

**20.** Một test MockMvc `opaqueToken()` chứng minh cached fallback chạy đúng không?  
**Trả lời:** Không; phải dùng raw synthetic Bearer token và mock AS/HTTP client integration.

**21.** Tại sao cần overall deadline cho retries?  
**Trả lời:** Per-attempt timeout cộng nhiều retries/backoff có thể giữ servlet threads vượt SLO.

**22.** Khi AS TLS certificate không tin cậy, có nên fallback như một 5xx bình thường không?  
**Trả lời:** Chính sách nghiêm nên chặn automatic fallback vì integrity/trust failure; tuyệt đối không disable TLS verification.

**23.** Nếu AS trả `active=true` nhưng thiếu `exp`, RS có thể cache vô hạn không?  
**Trả lời:** Không; cần trusted maximum validity contract hoặc không cache fallback.

**24.** Revocation SLO đo từ đâu tới đâu?  
**Trả lời:** Từ AS authoritative commit đến thời điểm mọi RS theo phạm vi yêu cầu ngừng chấp nhận token đã revoke.

**25.** Điều kiện nền tảng nhất của một fallback an toàn là gì?  
**Trả lời:** **Không tạo hay mở rộng quyền từ trạng thái không chắc chắn**: chỉ dùng verified evidence còn hiệu lực, đúng trust/resource/route và giới hạn thu hồi; không đủ bằng chứng thì fail closed.

## 51. Bài thực hành

### 51.1. Bài A — Fail closed khi cache miss

Dựng Spring Boot opaque RS, mock AS trả timeout. Gửi synthetic T-new chưa được introspect. Xác minh Controller không chạy, không principal, outbound call bounded và metrics ghi dependency error.

### 51.2. Bài B — Bounded snapshot khi AS outage

Fake AS trả active true, aud Tasks, scope `tasks:read`; ghi snapshot có deadline T0+3s. Khi AS outage ở T0+1s, GET được phép nếu object policy đạt. Ở T0+4s, cùng token phải bị deny.

### 51.3. Bài C — Không dùng snapshot khi AS confirmed inactive

Cho cached T active, sau đó mock AS trả `active=false`. Assert invalidate and deny; không dùng positive snapshot trong bất kỳ fallback branch nào.

### 51.4. Bài D — Fresh-only routes

Tạo hai SecurityFilterChain có introspector riêng. Với AS outage và T-admin cached, GET read có thể đi qua policy bounded; POST admin vẫn denied/unavailable.

### 51.5. Bài E — Revocation race

Dùng latches/barriers để mô phỏng stale in-flight active result sau revoke tombstone. Test atomic CAS/version fence ngăn cache repopulate.

### 51.6. Bài F — Multi-region AS replica lag

Cho backup AS replica trả `active=true` sau primary revoke commit. Đo detection, không chấp nhận sai revoke SLO; chuyển failover policy/fresh-only theo risk.

### 51.7. Bài G — Circuit breaker và retry storm

Mock AS latency 2s, 300 concurrent requests. Giới hạn pool/in-flight và retries, đo p95/p99/threads; không có path tạo principal không verified.

### 51.8. Bài H — Thử lỗi integrity

Mock AS trả TLS hostname mismatch, 307 untrusted redirect, malformed JSON. RS không gửi raw token sang host khác, không downgrade trust và không trả authenticated principal.

### 51.9. Bài I — Client handling

Client mô phỏng 401 invalid_token, 403 insufficient_scope và 503 dependency outage. Chỉ refresh khi phù hợp, dùng single-flight và retry budget; không refresh storm khi AS không sẵn sàng.

### 51.10. Bài J — Privacy-safe observability

Bật HTTP logging/tracing trong test có synthetic token. Assert logs/APM/metrics không chứa Bearer, Basic RS secret, full `sub`/PII; dashboard vẫn phân biệt AS inactive với AS outage và fallback allowed/denied.

## 52. Mẫu chính sách cần được review trước khi bật fallback

| Thuộc tính | Ví dụ mô tả chính sách (không phải mặc định Spring) |
|---|---|
| Trust domain | Chỉ issuer `auth-main`, introspection endpoints trong allowlist. |
| Token kind | Chỉ OAuth2 access token; không nhận refresh/ID token. |
| Allowed recipients | `https://tasks-api.example.com`, exact audience match. |
| Allowed operations | Chỉ các GET Tasks reads được phê duyệt; không admin/payments. |
| Verification source | AS HTTP introspection active true đã xác thực TLS/caller. |
| Evidence TTL | Tối đa 3 giây từ successful verification, không sliding. |
| Expiration bound | Không sau token `exp` hoặc trusted maximum validity. |
| Revoke guard | Known revoke/tombstone thắng; propagation đo theo SLO. |
| Dependency errors eligible | AS timeout/5xx/429 đã phân loại; trust/protocol error chặn. |
| Sender proof | Vẫn verify DPoP/mTLS cho mỗi request khi profile yêu cầu. |
| Authorization | Scope + tenant/object permission vẫn đầy đủ. |
| Kill switch | Emergency chuyển fresh-only, có phân quyền và audit. |
| Logs | No raw token/Client secret, low-cardinality outcomes. |
| Testing | Unit fake clock, mock AS, multi-node/revoke and chaos tests. |
| Review cadence | Security/SRE review khi đổi TTL, AS topology hoặc policy. |

Mục đích của bảng là tạo **hợp đồng an toàn có thể kiểm chứng**, thay vì tài liệu chung "fallback bật khi AS lỗi". Với hệ thống risk cực cao, quyết định phù hợp có thể là **không cho bất kỳ cached fallback nào**, chỉ fail closed/fail fresh.

## 53. Tài liệu tham khảo

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, HTTP introspection request, metadata và quyền của caller.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token, `invalid_token`, `insufficient_scope` và transport risks.
- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): AS/RS/Client, grants, scopes và token lifecycles.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation và token/grant invalidation.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): access token risks, refresh token rotation, sender constraints và modern mitigations.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): resource audience scoping.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): sự khác biệt local JWT validation với opaque remote introspection.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication và sender binding.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender proof/replay validation.
- [Spring Security Reference — Servlet OAuth 2.0 Resource Server, Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): `OpaqueTokenIntrospector`, Resource Server and customizations.
- [Spring Security Reference — Servlet Architecture](https://docs.spring.io/spring-security/reference/servlet/architecture.html): `FilterChainProxy`, `SecurityFilterChain`, filter selection.
- [Spring Security Reference — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html): request matchers/authorities.
- [Spring Security Reference — Bearer Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/bearer-tokens.html): Bearer credential processing and challenges.
- [Spring Boot Reference — Spring Security](https://docs.spring.io/spring-boot/reference/web/spring-security.html): auto-configuration và connection giữa Boot/Security.
- [Spring Boot Reference — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html): ConfigData, profiles, environment/secret injection.
- [Resilience4j Documentation](https://resilience4j.readme.io/docs): circuit breaker, rate limiter, bulkhead, retry, time limiter; cần wiring/test đúng semantics, không tự cấp quyền.
- [OWASP Cheat Sheet Series — Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html): authentication failure handling, controls và logging considerations.

## 54. Tóm tắt nguyên tắc để nhớ

Khi **Remote Call Introspection** của opaque access token gặp sự cố, có ba kết luận cần tách hoàn toàn:

1. **AS xác nhận `active=false`:** token không được chấp nhận. **Deny**, không fallback cached allow.
2. **AS xác nhận `active=true`:** có bằng chứng token active, nhưng RS còn phải kiểm issuer/trust, audience, expiry, token type, scope, sender proof và quyền đối tượng.
3. **Không xác minh được do AS timeout/429/5xx/network:** **fail closed** nếu không có verified snapshot hợp lệ. Bounded cached fallback có thể được cân nhắc **chỉ khi chính sách đã được phê duyệt, snapshot còn hạn cố định, không known revoke, đúng trust context và route cho phép**.

Circuit breaker, retries, bulkhead, connection pooling và failover là các công cụ bảo vệ **độ sẵn sàng** — không tự thay đổi nghĩa của **authentication**. Một cached snapshot không được kéo dài vượt `exp`, TTL hay revocation SLO; fresh-only operations phải từ chối khi AS không thể xác minh. **Fallback an toàn** là duy trì chức năng trong phạm vi bằng chứng bảo mật còn hợp lệ, **không phải cấp quyền khi bằng chứng biến mất**.
