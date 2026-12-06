# Chọn revocation: thiết kế chiến lược thu hồi opaque access token theo rủi ro và độ trễ

**Chương:** Thiết kế token security  
**Bài học:** Chọn revocation  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Trong OAuth 2.0, token có thể bị thu hồi trước thời điểm hết hạn vì user logout, administrator khóa tài khoản, refresh token bị đánh cắp, OAuth client bị compromise, scope bị thay đổi hoặc quyền truy cập không còn phù hợp. Với **opaque access token**, Authorization Server (AS) thường giữ trạng thái token ở phía server và Resource Server (RS) kiểm tra bằng introspection. Cách này tạo nền tảng tốt cho revocation tập trung, nhưng quyết định thiết kế vẫn phải trả lời: RS kiểm tra trạng thái ở mỗi request hay dùng cache? Khi AS hoặc event bus lỗi, hệ thống chấp nhận stale positive trong bao lâu? Revoke một token hay toàn bộ grant/family? Làm sao chứng minh mọi RS và region đã nhận trạng thái deny?

**Chọn revocation** không phải chỉ chọn một endpoint. Đây là quyết định về consistency, freshness, availability, latency, AS capacity, blast radius và vận hành. Một hệ thống cần revoke gần như tức thời cho payout/admin có thể dùng online introspection với cache rất ngắn hoặc bypass cache trên route nhạy cảm, kết hợp push invalidation. Một API đọc ít rủi ro có thể dùng positive cache có TTL hữu hạn và chấp nhận revoke lag đã được phê duyệt. Nếu chỉ dựa vào expiry ngắn, hệ thống giảm cửa sổ token bị lộ nhưng không thể đáp ứng yêu cầu thu hồi tức thời.

Bài học thuộc module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**: hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, cách RS xác minh hiệu lực qua introspection, quản lý scope, audience, expiry, revocation, caching và khả năng chịu lỗi. Trọng tâm ở đây là chọn và kết hợp các cơ chế revocation phù hợp từng threat model.

> **Nguyên tắc thiết kế:** Xác định trước độ trễ revoke tối đa có thể chấp nhận (revocation enforcement SLO). Sau đó chọn nguồn trạng thái authoritative, cách phân phối deny, cache freshness và failure policy để chứng minh mọi đường truy cập tuân theo SLO. Không tuyên bố “instant revoke” chỉ vì AS đã ghi trạng thái revoked.

**Bối cảnh minh họa:** AS auth-primary phát opaque token cho orders-api, billing-api và reports-api; các service chạy ở nhiều region. Tên service, audience, thời gian, TTL, event và token trong bài đều là ví dụ tổng hợp. SPECIAL_NOTE rỗng; không có ràng buộc bổ sung.

## Mục tiêu học tập

1. Phân biệt token revocation, expiry, grant/session/client disablement và authorization denial.
2. Hiểu vai trò của RFC 7009 Token Revocation và RFC 7662 Token Introspection.
3. So sánh online introspection, positive cache, push invalidation, denylist và short-lived token strategy.
4. Chọn revoke scope: một access token, refresh token, token family, grant, subject, client hoặc resource.
5. Định lượng revoke lag từ AS commit đến lúc mọi RS deny.
6. Thiết kế cache TTL, tombstone, event version và stale-fill protection.
7. Chọn fail-closed behavior khi AS, Redis, event bus hoặc region unavailable.
8. Bảo đảm audience/scope/sender binding được kiểm độc lập với trạng thái active.
9. Lập kế hoạch rollout, kiểm thử concurrency, multi-region và incident response.
10. Xây architecture decision record (ADR) giải thích tradeoff và tiêu chí chấp nhận.

---

## 1. Revocation giải quyết vấn đề gì?

Một access token thường có expiry. Tuy nhiên, expiry chỉ giới hạn thời gian sống tự nhiên; nó không xử lý đầy đủ các sự kiện cần chấm dứt quyền truy cập sớm.

Các tình huống thường cần revoke:

- User logout khỏi một device/session.
- User đổi mật khẩu hoặc bị khóa vì nghi ngờ compromise.
- Administrator thu hồi consent hoặc quyền truy cập.
- Refresh token bị đánh cắp hoặc phát hiện reuse.
- OAuth client secret/private key bị lộ.
- Token bị cấp sai audience, scope hoặc thời hạn.
- Nhân viên rời tổ chức hoặc workload bị decommission.
- AS phát hiện fraud/risk signal và muốn chặn token đang active.
- Client không còn được phép gọi một resource server.
- Incident response cần chặn bearer credential đã bị exfiltrate.

### 1.1. Expiry không phải revocation

Expiry là điều kiện thời gian được xác định khi phát hành token. Revocation là một chuyển trạng thái trước expiry do policy hoặc incident. Token có thể hết hạn mà không bị revoke; token cũng có thể bị revoke ngay sau khi phát hành.

Nếu access token TTL là 5 phút, attacker có thể dùng token bị lộ trong cửa sổ còn lại nếu không có cơ chế revoke hoặc sender constraint. TTL ngắn giảm exposure window nhưng không tự tạo trạng thái deny tức thời.

### 1.2. Revoke không tự động dừng request đã được chấp nhận

Một request có thể đã:
- hoàn thành authentication trước thời điểm revoke;
- tạo transaction nhưng chưa commit;
- enqueue background job;
- mở WebSocket hoặc stream;
- phát sinh downstream side effect.

Thiết kế phải định nghĩa revocation boundary: chặn request mới, revalidate trước commit, hủy job hay đóng long-lived connection. Không tuyên bố revoke đã dừng mọi hoạt động nếu chỉ chặn request mới.

### 1.3. Revocation là một phần của authorization lifecycle

Trạng thái token active không đồng nghĩa mọi hành động đều được phép. RS vẫn cần kiểm issuer, audience, expiry, scope, client/subject policy, tenant/resource authorization và sender constraint. Revocation chỉ trả lời token còn được chấp nhận hay không theo AS state.

## 2. RFC 7009 và RFC 7662: hai mảnh ghép khác nhau

| Cơ chế | Chuẩn | Vai trò | Kết quả chính |
| --- | --- | --- | --- |
| Token Revocation | RFC 7009 | Client có thẩm quyền yêu cầu AS revoke token | Endpoint xử lý request theo semantics RFC |
| Token Introspection | RFC 7662 | RS hỏi AS về trạng thái token | JSON response có boolean active |
| Cache invalidation | Internal design | Xóa hoặc phủ định positive cache | RS không dùng kết quả active cũ |
| Grant/family disablement | AS-specific lifecycle | Chặn nhóm token liên quan | Phạm vi theo implementation/policy |
| Client/account disablement | AS/IdP policy | Ngăn cấp token mới và revoke quyền liên quan | Cần xử lý các token đã phát hành |

### 2.1. RFC 7009: revoke request

Ví dụ synthetic:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<SYNTHETIC_OPAQUE_TOKEN>&token_type_hint=access_token
```

- token là tham số bắt buộc.
- token_type_hint là tùy chọn; nó chỉ gợi ý AS tìm token, không chứng minh token type.
- Client phải được authenticate/authorize theo AS contract.
- Endpoint phải được gọi qua TLS.
- Không gửi token qua URL query và không log form body/Authorization header.

RFC 7009 định nghĩa token revocation endpoint; không có một API bulk revoke thống nhất cho mọi AS. Thu hồi grant/family/client có thể cần AS administrative API hoặc workflow riêng.

### 2.2. HTTP 200 không chứng minh token tồn tại

RFC 7009 thiết kế response để hạn chế token probing. Một request hợp lệ có thể nhận HTTP 200 ngay cả khi token không tồn tại hoặc đã bị revoke. Vì vậy HTTP 200 không chứng minh:
- token trước đó active;
- đúng grant/family đã bị revoke;
- mọi replica đã thấy state mới;
- cache tại RS đã được xóa;
- mọi region đã ngừng chấp nhận token.

Cần kiểm trạng thái qua audit/admin channel và xác minh tại RS.

### 2.3. RFC 7662: RS kiểm tra trạng thái

RS gọi introspection bằng caller identity được AS cho phép. Response active:

```json
{
  "active": true,
  "scope": "orders:read",
  "client_id": "orders-web",
  "aud": ["orders-api"],
  "iss": "https://auth.example.test",
  "exp": 1893456900
}
```

Response inactive:

```json
{"active": false}
```

active:false có thể biểu thị token không tồn tại, đã hết hạn, đã revoke hoặc không được phép hiển thị với caller theo AS policy. Không coi nó là reason code duy nhất. HTTP 503/timeout là lỗi dependency, không phải verdict inactive.

### 2.4. RFC 7009 và RFC 7662 cần được kiểm thử cùng nhau

Một revoke endpoint có thể trả HTTP 200, nhưng introspection replica vẫn trả active true do propagation lag hoặc sai issuer. Ngược lại, active false có thể xuất hiện vì token đã hết hạn trước khi incident xảy ra. Cần kết hợp:
- revoke request reference;
- AS authoritative state transition;
- introspection bằng đúng RS caller;
- cache/event propagation;
- protected endpoint probes.

## 3. Các chiến lược revocation chính

Không có một chiến lược tối ưu cho mọi API. Các pattern có thể kết hợp theo risk tier.

| Chiến lược | Cách hoạt động | Revoke freshness | Chi phí/đánh đổi |
| --- | --- | --- | --- |
| Online introspection mỗi request | RS hỏi AS trước khi chấp nhận request | Gần với AS state, phụ thuộc consistency | Latency/QPS và AS availability |
| Positive cache ngắn hạn | Cache active true trong TTL | Tối đa gần TTL nếu không có push invalidation | Giảm tải AS, chấp nhận stale window |
| Push invalidation | AS phát event khi revoke để xóa cache | Nhanh khi event được giao | Hệ thống event, ordering, replay, observability |
| Local denylist/tombstone | RS kiểm marker revoke trước khi accept | Nhanh khi marker được phân phối | Storage/replication và key management |
| Short-lived access token | Dựa expiry ngắn, refresh kiểm soát | Bị giới hạn bởi TTL | Không revoke tức thời, re-auth/refresh nhiều |
| Revoke grant/family/client | Chuyển trạng thái nhóm credential | Theo propagation của AS/RS | Blast radius lớn hơn |
| Hybrid risk-tier | Kết hợp cache, event, online check theo route | Theo policy từng tier | Phức tạp hơn, cần governance |

### 3.1. Online introspection mỗi request

RS gọi AS cho mỗi protected request. AS kiểm trạng thái token authoritative hoặc qua storage consistency contract và trả active verdict.

Ưu điểm:
- revoke có thể có hiệu lực nhanh sau khi AS state commit;
- không cần duy trì positive cache lâu;
- dễ cập nhật scope/grant state tập trung.

Nhược điểm:
- tăng network round trips;
- AS trở thành dependency trên request path;
- QPS của introspection gần QPS protected requests;
- AS outage có thể ảnh hưởng availability toàn bộ RS;
- cần connection pooling, deadline, circuit breaker và capacity planning.

Online introspection không đảm bảo instant revoke nếu AS đọc replica stale hoặc request đã được authenticate trước revoke.

### 3.2. Positive cache ngắn hạn

RS cache kết quả active true trong một TTL hữu hạn. Khi cache hit, RS tránh gọi AS.

Ưu điểm:
- giảm latency và AS QPS;
- chịu được một số network fluctuation trong cache freshness window;
- phù hợp route có risk thấp/trung bình.

Nhược điểm:
- token đã revoke có thể còn được chấp nhận đến khi TTL hết;
- cache invalidation/replica lag có thể làm cửa sổ dài hơn dự kiến;
- stale-fill race có thể ghi lại active result cũ.

TTL phải là absolute deadline, không trượt mỗi lần cache hit. Không cache timeout/503 như active hoặc inactive.

### 3.3. Push invalidation

AS phát event khi token/grant bị revoke. RS consumers xóa positive cache hoặc ghi tombstone.

Ưu điểm:
- giảm revoke lag so với chờ TTL;
- không cần introspection mỗi request;
- có thể lan truyền tới nhiều RS/regions.

Nhược điểm:
- event bus là một dependency mới;
- event có thể trễ, duplicate, out-of-order hoặc mất;
- consumer lag/dead-letter cần monitoring;
- stale-fill race cần version/fencing;
- event phải authenticated và replay-safe.

Push invalidation thường cần positive cache TTL làm safety bound nếu event không đến. Event không phải một OAuth standard; schema và delivery semantics là internal contract.

### 3.4. Denylist/tombstone phía RS

RS lưu token/grant reference đã bị revoke và reject trước khi dùng positive cache. Với opaque token, reference có thể là HMAC digest namespaced theo issuer/resource; không dùng raw token trong Redis key/log.

Denylist hữu ích khi:
- cần emergency block nhanh;
- event invalidation được phát từ control plane;
- một token cần bị chặn ngay trên route/region cụ thể.

Rủi ro:
- marker bị mất/evict/expire quá sớm;
- cache restore làm positive state sống lại;
- key namespace không tách audience/caller;
- denylist bị poison nếu event không authenticated;
- consistency across regions chưa được kiểm chứng.

### 3.5. Short-lived token strategy

Token TTL ngắn làm giảm thời gian sử dụng sau khi lộ. Nhưng token vẫn active cho đến expiry trừ khi RS có cách kiểm trạng thái mới. Short TTL là **giảm exposure window**, không phải thay thế hoàn toàn revocation.

Nó hữu ích khi:
- token có scope/audience hẹp;
- refresh token được bảo vệ và rotation;
- route có thể chấp nhận một revoke lag bằng TTL;
- AS không cần online introspection ở mỗi request.

### 3.6. Hybrid risk-tier strategy

Một thiết kế thường hợp lý:
- read-only low-risk: positive cache ngắn + push invalidation;
- sensitive data: TTL ngắn hơn, invalidation bắt buộc, periodic revalidation;
- payout/admin/credential changes: online introspection hoặc authoritative freshness check, step-up và sender constraint;
- emergency incident: bypass cache/disable positive cache theo policy, revoke family/grant và probe mọi RS.

Các tier phải được phê duyệt bởi security/product owner; không tự suy ra chỉ từ HTTP method.

## 4. Tiêu chí chọn chiến lược

Trước khi chọn cache TTL hoặc event bus, hãy định nghĩa các tiêu chí đo được.

### 4.1. Revocation enforcement SLO

SLO nên mô tả thời gian tối đa từ khi AS commit trạng thái revoke đến khi mọi RS trong blast radius từ chối token. Ví dụ minh họa:
- low-risk read: tối đa 30 giây;
- dữ liệu nhạy cảm: tối đa 5 giây;
- admin/payout: cần fresh authoritative decision trên request path hoặc cơ chế equivalent đã được chứng minh.

Đây không phải giá trị do RFC quy định. Security/product owner phải chấp nhận dựa trên impact, threat model và availability budget.

### 4.2. Risk và blast radius

Cân nhắc:
- scope có khả năng đọc dữ liệu hay thay đổi trạng thái?
- audience là một API hay nhiều resource?
- subject/client có quyền admin, payment hoặc tenant-wide?
- token có sender constraint không?
- attacker có refresh token/client credential để mint token mới không?
- có thể revoke một token chính xác hay phải revoke cả grant/family?
- token có thể được dùng trong nhiều region hoặc long-lived connection?

### 4.3. Availability và dependency budget

Online introspection làm AS thành dependency trên request path. Nếu AS unavailable, RS phải chọn giữa reject request và dùng fresh cached evidence theo policy. Cần capacity planning:
- protected QPS và tỷ lệ cache miss;
- AS introspection QPS;
- DB lookup/replica capacity;
- network latency và connection pool;
- retry budget, circuit breaker và timeout;
- regional failover behavior.

### 4.4. Consistency model

Chọn rõ:
- **Strong/authoritative check:** RS nhận verdict từ AS state có consistency guarantee phù hợp.
- **Bounded staleness:** cache có absolute TTL và maximum age.
- **Eventual propagation:** event invalidation có thể trễ/mất, cần TTL safety bound và monitoring.
- **Emergency deny override:** tombstone/denylist có precedence trên positive cache.

Không mô tả hệ thống là “strongly consistent” chỉ vì dùng Redis hoặc event bus. Cần xác định write/read consistency, replica lag và behavior khi partition.

### 4.5. Operations maturity

Push invalidation chỉ tốt nếu có:
- event schema/version owner;
- authenticated publisher/consumer;
- durable delivery hoặc replay;
- idempotency/out-of-order handling;
- DLQ và alert;
- regional inventory;
- runbook và drill định kỳ.

Nếu tổ chức chưa vận hành được các control này, một positive TTL ngắn với online fallback có thể đơn giản và dễ chứng minh hơn.

## 5. Chọn đúng revoke scope

Revoke đúng đối tượng giúp chặn attacker mà không gây outage quá rộng.

| Scope | Phạm vi | Khi cân nhắc | Hệ quả |
| --- | --- | --- | --- |
| Một access token | Một credential | Token cụ thể bị lộ/cấp sai | Ít ảnh hưởng nhất nếu định danh đúng |
| Một refresh token | Một refresh credential | Refresh token bị lộ | Có thể ảnh hưởng access tokens cùng grant theo AS behavior |
| Token family | Nhóm refresh/access token cùng lineage | Refresh reuse hoặc device session compromise | User/device phải re-authenticate |
| Authorization grant/consent | Quyền được user/client cấp | Consent rút lại, grant compromise | Nhiều token liên quan có thể inactive |
| Subject sessions/grants | Một user identity | Account compromise/offboarding | Có thể đăng xuất nhiều device/client |
| OAuth client | Một client/workload | Client secret/private key bị lộ | Có thể chặn issuance cho nhiều users |
| Resource/audience policy | Một API/resource | Resource ngừng tin client/issuer | Token vẫn active ở AS nhưng RS từ chối |
| Issuer/key epoch | Phạm vi rất rộng | AS verifier key compromise hoặc state corruption | Emergency response, blast radius lớn |

### 5.1. Access token và refresh token

RFC 7009 có khuyến nghị khác nhau:
- Khi revoke **refresh token**, AS **SHOULD** revoke access tokens dựa trên cùng authorization grant nếu AS hỗ trợ quan hệ đó.
- Khi revoke **access token**, AS **MAY** revoke refresh token liên quan cùng grant.

Đây là SHOULD/MAY trong RFC, không được diễn giải thành hành vi bắt buộc đồng nhất ở mọi AS. Ghi behavior thực tế của AS trong contract và test suite.

### 5.2. Refresh-token family

Nếu AS dùng rotation, mỗi lần refresh tạo token kế tiếp. Khi phát hiện reuse một refresh token cũ, có thể phải revoke cả family/session vì không thể xác định chắc chắn bản nào đang thuộc client hợp lệ. Family model cần:
- family ID/lineage authoritative;
- rotation atomic;
- reuse detection;
- family revoke state;
- propagation tới access tokens được phát hành từ family;
- re-authentication/recovery flow.

### 5.3. Grant và consent

Grant là nguồn quyền cho một hoặc nhiều token. Revoke grant có thể chặn issuance mới và làm các token phụ thuộc inactive, tùy AS implementation. Đừng giả định revoke access token tự động revoke grant. Nếu user rút consent, kiểm cả refresh tokens, sessions và client/device state.

### 5.4. Subject/client disablement

Disable user hoặc OAuth client có thể ngăn token issuance mới nhưng token đã phát hành có thể vẫn active nếu AS không gắn state check vào introspection. RS/AS contract cần nói rõ:
- introspection có kiểm account status mỗi lần không;
- client disable có làm token cũ inactive không;
- propagation tới replicas/cache;
- các token issued offline hoặc exchanged có được liên kết lineage không.

### 5.5. Revoke một token hay revoke tất cả?

Chọn hẹp khi token identity và blast radius đã rõ. Chọn rộng khi refresh credential/client/account bị compromise, lineage không đáng tin hoặc không thể chứng minh token set đầy đủ. Ghi decision, approval, impact và recovery plan.

## 6. Ma trận quyết định theo use case

| Use case | Risk | Pattern gợi ý | Cache policy | Failure policy |
| --- | --- | --- | --- | --- |
| Public catalog read | Thấp | Introspection + short positive cache | TTL hữu hạn theo SLO | Cache miss + AS down: reject protected request |
| User profile read | Trung bình | Positive cache + push invalidation | TTL ngắn, subject/grant events | Không vượt max age |
| Orders read | Trung bình | Cache + event invalidation | Context-scoped, absolute TTL | Fail closed khi cache hết hạn |
| Billing statement | Cao | Online check hoặc cache rất ngắn + event | Freshness chặt | AS unavailable: fail closed |
| Payment approval | Rất cao | Authoritative check + step-up + sender constraint | Bypass positive cache hoặc freshness guarantee mạnh | Reject nếu không có fresh evidence |
| Admin credential change | Rất cao | Online introspection/fresh policy | No stale positive | Fail closed |
| Batch report export | Cao | Recheck lúc bắt đầu và trước side effect quan trọng | Job authorization deadline | Cancel/re-authorize nếu revoke |
| Background worker | Theo dữ liệu | Workload identity hoặc token exchange | Không giữ user token lâu | Check current grant at execution |

Các nhãn risk chỉ là minh họa. Cần đánh giá cả domain authorization, data classification và hậu quả side effect.

### 6.1. Ví dụ Orders, Billing và Reports

- Orders orders:read: có thể chấp nhận cache ngắn nếu push invalidation và max age được đo.
- Billing billing:read: dữ liệu nhạy cảm, chọn freshness chặt hơn và event delivery có alert.
- Billing payments:approve: online/fresh authorization, step-up, idempotency và sender constraint; không dựa cache positive dài.
- Reports export: authorization được kiểm lúc tạo job và kiểm lại trước khi ghi/xuất dữ liệu nếu job chạy lâu.

### 6.2. Đừng phân loại chỉ bằng HTTP method

GET có thể trả PII hoặc dữ liệu tài chính; POST có thể chỉ tạo tác vụ vô hại. Risk phụ thuộc resource, scope, tenant, subject, volume, side effect và data classification.

## 7. Định lượng revoke lag và cache freshness

Đo thời gian từ **AS commit revoke** đến **thời điểm mọi đường truy cập trong blast radius deny**.

### 7.1. Thành phần độ trễ

Một event-driven path có thể gồm:

\[
T_{\text{event-path}} =
T_{\text{AS-commit-visible}} +
T_{\text{event-delivery}} +
T_{\text{consumer}} +
T_{\text{cache-eviction}} +
T_{\text{verification}}
\]

Nếu event bị mất hoặc consumer không xử lý, TTL fallback chi phối. Một bound thiết kế bảo thủ có thể là:

\[
T_{\text{enforcement}} \leq
\max(T_{\text{event-path}}, T_{\text{remaining-positive-TTL}} + T_{\text{AS-visibility}})
+ T_{\text{in-flight-boundary}}
\]

Đây là mô hình phân rã để thiết kế và đo, không phải bảo đảm tự động. T_in-flight-boundary phụ thuộc việc hệ thống có recheck trước commit/cancel job/close stream hay không.

### 7.2. Online introspection

Với mỗi request introspect AS:
- token revoke chỉ có thể được nhìn thấy sau khi AS authoritative state visible;
- một request đã nhận active true ngay trước revoke có thể tiếp tục;
- replica read lag làm stale window dài hơn;
- request mới sau khi state visible phải nhận inactive theo contract.

Định nghĩa rõ consistency point và in-flight request semantics.

### 7.3. Positive cache

Nếu không có event invalidation, worst-case stale acceptance gần bằng **remaining positive TTL tại thời điểm revoke** cộng với AS visibility/clock/replication margins. Không dùng TTL được cấu hình làm bằng chứng nếu cache hit refresh TTL hoặc L1 hydrate reset deadline.

### 7.4. Push invalidation

Đo:
- AS commit → event publish;
- publish → mỗi consumer receive;
- receive → cache evict/tombstone;
- last positive cache hit;
- first protected endpoint deny;
- max lag theo region/RS.

Event delivery p50 thấp không đủ; cần p95/p99/max và DLQ/partition behavior.

### 7.5. Absolute deadline

Cache entry có thể chứa:
- verified_at;
- cache_until;
- token expiry;
- issuer/caller/audience/policy version;
- state/event version.

Tính deadline:

\[
cacheUntil = \min(tokenExpiry,\ verifiedAt + maxPositiveAge)
\]

Mỗi lần hit không được reset cacheUntil. L1 hydrate từ L2 phải giữ nguyên absolute deadline.

### 7.6. Clock skew và time source

- Dùng clock synchronization có giám sát.
- Áp dụng clock skew allowance theo policy.
- Không chỉ dựa wall-clock timestamp để giải quyết event ordering.
- Ưu tiên monotonic generation/version do AS cấp để fencing.
- Log thời điểm AS commit và RS observe theo clock source rõ.

## 8. Failure policy: khi dependency revocation bị lỗi

| Tình huống | Hành vi an toàn | Điều cần đo |
| --- | --- | --- |
| AS healthy, token active | Cho phép sau audience/scope/proof checks | Introspection latency |
| AS healthy, token inactive | Reject | Inactive count |
| AS timeout, cache miss | Fail closed | AS unavailable |
| AS timeout, cache còn fresh | Chỉ dùng nếu route policy cho phép | Cache age/risk tier |
| AS timeout, cache expired | Fail closed | Stale attempt |
| Event bus down | TTL fallback hoặc disable positive cache theo SLO | Consumer lag/partition |
| Redis down, L1 fresh | Dùng L1 trong max age nếu policy cho phép | L1 age |
| Redis down, L1 miss | Online introspection nếu AS khỏe; nếu không fail closed | Fallback rate |
| Regional replica stale | Route tới authoritative endpoint hoặc fail closed | Replica lag |
| Tombstone store unavailable | Không bỏ qua deny state đã biết; fail closed khi freshness không chứng minh được | Deny lookup failure |
| KMS/HMAC key unavailable | Không bypass verifier | Key service error |
| Malformed introspection response | Reject/protocol error | Parse failures |

### 8.1. Không nhầm dependency error với inactive

- active false: AS đã trả verdict inactive.
- HTTP 401/403 từ introspection: có thể là RS caller authentication/authorization error.
- HTTP 429: rate limit.
- HTTP 5xx/timeout/TLS failure: AS dependency/protocol unavailable.
- JSON thiếu active hoặc sai kiểu: malformed response.

Không cache lỗi dependency như verdict token. Không biến 503 thành active false trong audit vì sẽ che lỗi vận hành.

### 8.2. Fail-closed không có nghĩa mọi endpoint phải sập

Fail-closed áp dụng cho protected operation cần token evidence. Health/readiness endpoints, public static assets hoặc non-sensitive fallback có thể có policy riêng. Tách rõ protected routes và public routes; không mở rộng permit-all để “chữa” AS outage.

### 8.3. Circuit breaker và retry budget

- Timeout phải nhỏ hơn request deadline còn lại.
- Retry bounded, có jitter và retry budget.
- Không retry revoke/introspection liên tục khi AS đang quá tải.
- Circuit breaker bảo vệ AS nhưng không cấp principal.
- Half-open probe không dùng raw token thật hoặc log credential.
- Rate-limit caller theo client/service identity.

## 9. Push invalidation: event contract và propagation

Push invalidation giúp RS nhận biết revoke sớm hơn TTL. Đây là **cơ chế nội bộ**, không phải endpoint hay event schema được RFC 7009/7662 quy định.

### 9.1. Event mẫu

```json
{
  "event_type": "oauth.revocation.committed",
  "event_id": "evt-2030-00042",
  "issuer_alias": "auth-primary",
  "scope_type": "token",
  "resource_group": "orders-api",
  "reference_id": "as-internal-record-9182",
  "state_version": 184,
  "committed_at": "2030-01-01T00:00:00Z"
}
```

Không đưa raw access token, refresh token, client secret hoặc token string vào event. reference_id phải là internal identifier có ACL/retention phù hợp; nếu event cần token-specific cache lookup, dùng keyed reference theo contract và bảo vệ như sensitive metadata.

### 9.2. Event authentication

- Publisher là AS/control-plane workload identity đã xác thực.
- Dùng mTLS, signed event hoặc authenticated broker channel theo platform.
- Consumer kiểm issuer namespace, event type, schema version và resource scope.
- Reject event không hợp lệ; không cho client gửi public invalidation header.
- Audit publisher/consumer identity và event result.
- Không log full event nếu reference có thể liên kết user/token.

### 9.3. Idempotency và ordering

Event có thể duplicate hoặc đến out-of-order. Consumer nên:
- dedupe bằng event ID;
- giữ monotonic state_version/revocation generation;
- apply revoke idempotently;
- không để event cũ ghi đè state mới;
- persist consumer offset/checkpoint;
- replay event sau restart;
- alert dead-letter/consumer lag.

### 9.4. Tombstone precedence

Tombstone là marker deny có precedence cao hơn positive cache. Khi RS nhận revoke event:
1. ghi tombstone/version;
2. invalidate positive entry L1/L2;
3. reject request có reference khớp tombstone;
4. giữ tombstone đủ lâu để vượt max positive TTL, replication lag và replay window;
5. chỉ retire tombstone sau khi state đã converge và policy cho phép.

Nếu tombstone hết hạn sớm, cache snapshot cũ có thể khôi phục active true. Tombstone phải survive restart/restore hoặc được rebuild từ authoritative revocation state.

### 9.5. Stale-fill race

Kịch bản nguy hiểm:
1. Request A cache miss và gọi introspection.
2. AS trả active true trước khi revoke commit.
3. AS commit revoke và event tới RS.
4. RS ghi tombstone/xóa positive cache.
5. Request A hoàn tất muộn và ghi active true trở lại.

Cần version/fencing trên cache write:
- cache fill ghi version quan sát từ AS;
- tombstone có generation mới hơn;
- compare-and-set chỉ cho phép write nếu version chưa bị revoke;
- hoặc reject mọi fill bắt đầu trước invalidation watermark;
- L1/L2 giữ absolute deadline và monotonic state.

Không chỉ dựa thao tác delete cache; delete không ngăn một request in-flight ghi lại entry.

### 9.6. Event delivery failure

Khi event bus partition hoặc consumer lag vượt SLO:
- mark region/service revocation_degraded;
- alert on-call;
- dùng TTL fallback nếu bound vẫn trong SLO;
- với high-risk routes, bypass positive cache/online introspection;
- fail closed nếu không có fresh evidence;
- reconcile consumer từ snapshot/authoritative state;
- probe từng RS/region trước khi chuyển lại normal mode.

## 10. Denylist, tombstone và cache key

Denylist là một cách áp dụng emergency deny ở RS. Nó không thay thế authoritative AS revocation; nó là lớp enforcement bổ sung.

### 10.1. Cache key cần context

Một token có thể được introspect với caller/resource context khác nhau. Key nên namespace theo:
- issuer/AS;
- RS caller identity;
- audience/resource;
- token profile hoặc policy version;
- keyed token reference.

Không dùng raw token làm Redis key. Không dùng một cache entry token-to-principal chung cho mọi resource.

### 10.2. HMAC reference

RS có thể tạo HMAC reference bằng key riêng:
- HMAC(K_rs_cache, token) làm key lookup;
- không tái sử dụng AS verifier key;
- key nằm trong secret manager;
- version hóa và có rotation plan;
- không log digest hoặc đưa vào metrics label.

Nếu HMAC key rotate, cache namespace cũ/new phải được drain có kiểm soát. Không thể tính reference mới từ digest cũ; token đầu vào chỉ có trong request hiện tại hoặc khi client gửi lại.

### 10.3. Bloom filter

Bloom filter có thể giảm lookup cost cho denylist lớn, nhưng có false positive: token hợp lệ có thể bị reject. Nó không có false negative nếu cấu trúc được xây/đọc đúng và không có lỗi đồng bộ, nhưng stale snapshot, lost updates hoặc implementation bug vẫn có thể bỏ sót revoke. Chỉ dùng như optimization; final decision phải có exact state hoặc fail-closed behavior phù hợp.

### 10.4. Tombstone retention

Retention phải lớn hơn:
- maximum positive cache TTL;
- L1/L2 propagation bound;
- replica lag bound;
- event replay/restore window;
- clock skew allowance;
- token lifetime nếu cache có thể bị phục hồi từ snapshot.

Nếu không thể chứng minh mọi positive entry đã hết hạn, giữ deny marker hoặc rebuild từ authoritative state. Không expire tombstone chỉ để tiết kiệm memory mà không có policy.

### 10.5. Negative cache

Cache active false có thể giảm introspection load với token rác, nhưng phải giới hạn:
- TTL ngắn;
- issuer/caller/audience namespace;
- rate limits chống cache pollution;
- không cache AS 503/timeout/401 caller error như inactive;
- không cho attacker tạo cardinality không giới hạn bằng random token spray.

Positive cache và negative cache có risk khác nhau; policy không được gộp chung.

## 11. Opaque token và JWT: revocation tradeoff

| Khía cạnh | Opaque access token | JWT access token local validation |
| --- | --- | --- |
| Token state | AS giữ state/reference | Claims nằm trong token |
| RS validation | Thường introspection | Thường verify signature/claims |
| Revoke tập trung | Có thể thấy qua introspection sau propagation | Khó nếu RS chỉ verify offline |
| Dependency runtime | AS/network nếu online introspection | Có thể validate offline bằng keys |
| Cache | Cache introspection metadata | Cache JWKS/key/decision theo policy |
| Emergency deny | AS state + invalidation/tombstone | Denylist/version/short TTL hoặc online check |
| Privacy | Claims không lộ trực tiếp trong token | Claims có thể đọc nếu JWT chỉ ký, không mã hóa |
| Operational tradeoff | Central state và AS capacity | Revocation state phải bổ sung nếu cần immediate deny |

### 11.1. Opaque không có nghĩa revoke tức thời

Opaque token tạo điều kiện cho AS kiểm soát trạng thái tập trung. Nhưng nếu RS cache active true, dùng replica stale hoặc không nhận event, token vẫn có thể được chấp nhận trong stale window. Revocation freshness là kết quả của AS consistency + RS validation + cache/event design.

### 11.2. JWT có thể revoke, nhưng cần state hoặc expiry

JWT không tự vô hiệu hóa chỉ vì issuer muốn revoke. Nếu RS chỉ kiểm chữ ký và exp, JWT đã phát hành vẫn hợp lệ tới expiry. Có thể thêm:
- denylist theo jti/token reference;
- user/session token version;
- online introspection;
- key/issuer epoch invalidation;
- short TTL + refresh-token control.

Mỗi cách thêm state, dependency hoặc blast radius. Không nên tuyên bố JWT “không thể revoke”; chính xác hơn là **offline signature validation đơn thuần không biết trạng thái revoke mới**.

### 11.3. Opaque hay JWT: chọn theo yêu cầu

Chọn opaque khi cần centralized state, token metadata privacy và revoke visibility qua introspection; chấp nhận AS dependency/caching design. Chọn JWT khi cần local validation, giảm network dependency và claims self-contained; nếu cần revoke nhanh, phải thiết kế deny/version mechanism và chấp nhận state lookup hoặc TTL window.

### 11.4. Không dùng token format để thay thế authorization design

Dù opaque hay JWT, RS vẫn phải kiểm:
- issuer;
- audience/resource;
- expiry/not-before;
- scope/authority;
- client/subject status theo contract;
- tenant/resource-level authorization;
- sender constraint (mTLS/DPoP) nếu có;
- anti-replay và business policy.

## 12. Resource Server và Spring Security integration

Spring Security hỗ trợ opaque token resource server thông qua introspection. Revocation behavior phụ thuộc cách cấu hình introspector, cache wrapper và failure handling.

### 12.1. Cấu hình introspection

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.example.test/oauth2/introspect
          client-id: ${RS_INTROSPECTION_CLIENT_ID}
          client-secret: ${RS_INTROSPECTION_CLIENT_SECRET}
```

Credentials của RS caller phải nằm trong secret manager/config injection, không hardcode vào repo. Đảm bảo actuator/env, startup logs và config dumps không expose chúng.

### 12.2. Filter chain minh họa

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health/**").permitAll()
            .requestMatchers("/admin/**").hasAuthority("SCOPE_admin")
            .requestMatchers("/billing/**").hasAuthority("SCOPE_billing:read")
            .anyRequest().authenticated()
        )
        .oauth2ResourceServer(oauth -> oauth
            .opaqueToken(Customizer.withDefaults())
        )
        .build();
}
```

Đây là minh họa DSL; authorities/scope mapping và public endpoints cần khớp phiên bản Spring Security và policy ứng dụng. permitAll chỉ dành cho endpoint public đã xác định; không dùng để né AS outage.

### 12.3. Cache wrapper

Nếu bọc OpaqueTokenIntrospector bằng cache:
- chỉ cache response hợp lệ, schema đúng, active true;
- cacheUntil là min(exp, verifiedAt + maxPositiveAge);
- key namespace theo issuer/caller/audience/policy;
- revoke event ghi tombstone trước khi xóa positive;
- cache miss gọi delegate;
- timeout/503/401 caller error không biến thành token inactive;
- cache hit vẫn áp audience/scope/sender-proof checks;
- high-risk routes có thể bypass cache.

Pseudocode:

```text
introspect(token, requestContext):
    key = hmacCacheKey(token, requestContext)
    if tombstoneStore.contains(key):
        reject("revoked")

    entry = positiveCache.get(key)
    if entry != null and now < entry.cacheUntil:
        return validateResourcePolicy(entry.metadata, requestContext)

    result = trustedAsIntrospector.introspect(token)
    requireValidSchema(result)
    if result.active is false:
        reject("inactive")
    if result.active is not true:
        reject("protocol_error")

    metadata = validateIssuerAudienceExpiryScope(result, requestContext)
    cacheUntil = min(metadata.exp, now + maxPositiveAge)
    positiveCache.putIfNoNewerTombstone(key, metadata, cacheUntil)
    return metadata
```

Đây là pseudocode, không phải class có thể compile. putIfNoNewerTombstone cần version/fencing để chống stale-fill race.

### 12.4. SecurityContext và principal

Không thêm raw token vào principal, attributes, MDC, session hoặc toString(). Không log Authorization header hoặc introspection request body. Khi introspector lỗi, không tạo default authenticated principal; trả dependency/protocol error theo policy.

### 12.5. Audience và scope

active true chưa đủ. RS phải kiểm audience dành cho resource của nó và scope/authority cần cho route. Không tin scope chỉ vì token string có prefix hoặc cache key match. Với scope change/revoke, AS state và metadata cache cần có freshness/invalidation phù hợp.

### 12.6. DPoP/mTLS-bound token

Nếu introspection trả cnf, RS cần kiểm proof/certificate binding trên **mỗi request** theo protocol. Không cache kết quả proof của request trước rồi áp dụng cho request khác. Revoke token status và sender proof là hai quyết định độc lập.

## 13. Token lifecycle và tính nhất quán của revocation

Thiết kế revocation phải mô hình hóa token, refresh-token family và authorization grant như các stateful objects có quan hệ.

### 13.1. Access token state

Một state model đơn giản:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: issue
    ACTIVE --> REVOKED: revoke / grant disabled
    ACTIVE --> EXPIRED: exp reached
    REVOKED --> [*]
    EXPIRED --> [*]
```

Không có transition từ REVOKED về ACTIVE. Nếu cần cấp lại quyền, AS phát token mới sau authorization/re-authentication. Không “unrevoke” raw token cũ bằng cách đổi cache state.

### 13.2. Refresh-token rotation và family

```mermaid
flowchart LR
    R1["Refresh token R1"] -->|"rotate"| R2["Refresh token R2"]
    R2 -->|"rotate"| R3["Refresh token R3"]
    R1 -. "reuse detected" .-> F["Revoke family"]
    R2 --> F
    R3 --> F
    F --> A["Invalidate access tokens linked to family per AS policy"]
```

Refresh family revoke cần atomicity/consistency để tránh concurrent refresh mint token mới sau khi family đã bị revoke. AS cần kiểm family status trong refresh transaction và chống race giữa disable/revoke và token issuance.

### 13.3. Transactional outbox

Một lỗi phổ biến là AS commit token revoked trong database nhưng publish event thất bại; hoặc publish event trước DB commit rồi transaction rollback. Transactional outbox giúp gắn state change và event record trong cùng database transaction:
1. Update token/grant state.
2. Insert outbox event cùng transaction.
3. Commit.
4. Publisher đọc outbox và gửi event retryably.
5. Consumer idempotent apply tombstone/invalidation.
6. Monitor outbox age, publish lag và consumer lag.

Outbox không tự bảo đảm exactly-once end-to-end. Dùng at-least-once + idempotent consumer/versioning.

### 13.4. Revoke và token issuance race

Nếu client/grant bị disable đồng thời với issuance:
- serialize/lock theo grant/client state hoặc dùng version check;
- token issuance transaction phải kiểm trạng thái mới nhất;
- token record gắn grant/client version;
- event revoke có generation cao hơn cache fill;
- không trả token mới nếu transaction không commit hoặc authorization state đã revoke.

### 13.5. State retention

AS có thể cần giữ revoked record/tombstone đủ lâu để:
- introspection trả inactive;
- prevent token ID reuse/collision;
- audit;
- propagation/replay;
- refresh family lineage;
- backup/restore reconciliation.

Không xóa revoked record ngay sau cache invalidation nếu việc xóa làm AS không phân biệt token unknown và revoked trong audit hoặc làm lineage lookup mất.

## 14. Multi-Resource Server và multi-region

Một token có thể được dùng ở nhiều RS hoặc region. Revocation phải được định nghĩa theo resource audience và topology.

### 14.1. Inventory bắt buộc

| Resource Server | Audience | Caller identity | Region |
| --- | --- | --- | --- |
| Orders | orders-api | orders-rs | ap-southeast-1, eu-west-1 |
| Billing | billing-api | billing-rs | ap-southeast-1, eu-west-1 |
| Reports | reports-api | reports-rs | ap-southeast-1, us-east-1 |

Probe bằng Orders caller không chứng minh Billing caller đã nhận trạng thái. Một region deny không chứng minh các region khác deny.

### 14.2. Cache namespace theo resource

Cùng token string có thể có metadata visibility khác nhau theo RS caller. Cache key cần issuer + caller + audience + token reference + policy version. Không dùng cache chung giữa Billing và Orders nếu không có authorization context rõ.

### 14.3. Regional replication

Đo:
- AS primary commit timestamp/version;
- replica visibility lag;
- introspection result mỗi region;
- event publish/consumer offsets;
- local L1/L2 deadline;
- tombstone version;
- failover target freshness.

Trong emergency, không route sang replica stale chỉ để giảm latency. Nếu không có authoritative state mới, high-risk route phải fail closed.

### 14.4. Region partition

Nếu region mất event bus:
- đánh dấu region degraded;
- giữ tombstone state đã biết;
- TTL fallback chỉ trong giới hạn SLO;
- online introspection qua trusted route nếu có;
- fail closed khi evidence quá cũ;
- replay event/snapshot khi kết nối phục hồi;
- probe mọi pod trước khi clear degraded flag.

### 14.5. Disaster recovery và restore

Backup/restore có thể đưa cache positive cũ trở lại. Sau restore:
- rebuild deny state/tombstones từ authoritative AS state hoặc event snapshot;
- không mở protected traffic trước khi reconciliation;
- đảm bảo event offsets không lùi;
- test restore scenario định kỳ;
- không coi Redis snapshot là nguồn sự thật cho token active.

## 15. Performance và capacity planning

Revocation strategy ảnh hưởng trực tiếp đến AS QPS, latency và cost.

### 15.1. Introspection QPS

Nếu:
- `Q` là protected request QPS;
- `h` là positive cache hit ratio;
- `r` là revalidation/refresh overhead theo giây;

thì gần đúng:

\[
Q_{\text{introspection}} = Q(1-h) + r
\]

Online introspection mỗi request có `h = 0`, nên AS QPS xấp xỉ protected request QPS. Cache hit ratio không được tối ưu bằng cách cho stale evidence sống lâu hơn SLO.

### 15.2. Concurrent introspection

Theo Little's Law:

\[
N_{\text{in-flight}} \approx Q_{\text{introspection}} \times L
\]

Trong đó L là latency trung bình tính bằng giây. Nếu AS latency tăng, số request in-flight tăng và connection pool/thread pressure có thể khuếch đại. Dùng bounded connection pool, request timeout và bulkhead.

### 15.3. Cache hit không miễn phí

Cache cần memory, serialization, network round trip (nếu L2), key computation, invalidation và tombstone storage. Đo:
- hit/miss theo risk tier;
- cache age;
- entry count/eviction;
- invalidation lag;
- stale positive rejected;
- AS QPS/latency;
- Redis p95/p99;
- memory và replication lag.

### 15.4. Retry amplification

Nếu AS quá tải, mọi RS retry cùng lúc có thể tạo retry storm. Dùng exponential backoff + jitter, retry budget, circuit breaker, concurrency limits và staggered revalidation. Không retry vô hạn hoặc chuyển dependency error thành active.

### 15.5. Token spray và negative cache

Attacker có thể gửi token ngẫu nhiên để tạo cache misses và làm AS quá tải. Dùng:
- per-client/per-IP/workload rate limits;
- max token input size;
- bounded negative cache TTL/cardinality;
- concurrency cap;
- abuse metrics low-cardinality;
- no raw token logging.

### 15.6. Đừng tối ưu QPS bằng stale authorization

Nếu AS QPS vượt capacity, scale AS/DB, batch internal event processing, improve pooling, partition cache hoặc điều chỉnh SLO có approval. Không âm thầm tăng TTL cho high-risk routes để làm dashboard xanh.

## 16. Rollout chiến lược revocation

Triển khai theo bước để đo được behavior trước khi bật enforcement toàn bộ.

### 16.1. Giai đoạn 1 — Inventory và baseline

- Inventory AS, RS, audiences, regions, clients và token families.
- Đo current introspection QPS/latency/error/cache hit.
- Xác định token lifetime, refresh rotation và current revoke behavior.
- Chọn risk tiers và SLO.
- Viết ADR, owner, rollback và incident runbook.

### 16.2. Giai đoạn 2 — AS contract

- Xác định RFC 7009 endpoint/client auth.
- Xác định RFC 7662 caller permissions và response projection.
- Xác định access/refresh/grant/family/client revoke semantics.
- Xác định state consistency và replica behavior.
- Bổ sung audit/outbox/revocation version.
- Kiểm thử token issuance/revoke race.

### 16.3. Giai đoạn 3 — RS validation

- Cấu hình trusted introspection.
- Kiểm issuer/audience/expiry/scope.
- Thêm bounded timeout/circuit breaker.
- Cache positive metadata nếu policy cho phép.
- Thêm HMAC namespaced key và tombstone.
- Tách AS unavailable khỏi inactive.
- Giữ fail-closed cho protected route khi thiếu fresh evidence.

### 16.4. Giai đoạn 4 — Event distribution

- Publish authenticated revocation event.
- Consumer idempotent và version-aware.
- Bật tombstone-before-evict.
- Theo dõi event lag/DLQ/region coverage.
- Test stale-fill race và restart/replay.
- TTL vẫn là safety bound nếu event mất.

### 16.5. Giai đoạn 5 — Canary và progressive rollout

1. Chạy synthetic token trên staging.
2. Canary một RS/region với logging an toàn.
3. Revoke test token và đo commit-to-deny.
4. So sánh active state giữa primary/replica.
5. Kiểm cache hit/miss và AS capacity.
6. Mở rộng dần theo audience/region.
7. Dừng rollout nếu stale positive vượt SLO hoặc AS error budget.
8. Chỉ bật high-risk enforcement sau khi test evidence đạt.

### 16.6. Rollback

Rollback phải giữ revocation safety:
- không revert sang accept-all/default principal;
- không restore positive cache snapshot cũ;
- không tắt tombstone mà không reconcile;
- có thể bypass cache và introspect online nếu AS capacity cho phép;
- nếu AS unavailable, fail closed cho protected routes;
- giữ event consumers hoạt động nếu chúng là nguồn deny;
- document degraded mode và owner.

## 17. Observability và audit cho revocation

Metrics phải đo outcome và lag mà không đưa token vào telemetry.

| Metric | Labels an toàn | Mục đích |
| --- | --- | --- |
| oauth_revocation_requests_total | AS alias, result, scope type | Revoke attempts |
| oauth_revocation_confirmed_total | AS alias, scope type | Confirmed AS transitions |
| oauth_introspection_requests_total | RS alias, result | AS request volume |
| oauth_introspection_latency_seconds | RS alias, region | Latency distribution |
| oauth_introspection_unavailable_total | RS alias, reason enum | Dependency failures |
| oauth_positive_cache_hit_total | RS alias, risk tier | Cache efficiency |
| oauth_positive_cache_age_seconds | RS alias, region | Freshness |
| oauth_revocation_event_lag_seconds | region, consumer | Event propagation |
| oauth_revocation_tombstones | RS alias, cache tier | Active deny markers |
| oauth_stale_positive_rejected_total | RS alias, region | Fencing behavior |
| oauth_revoke_enforcement_lag_seconds | RS alias, region, risk tier | Commit-to-deny SLO |
| oauth_revocation_probe_failures_total | RS alias, region, reason | Verification |

Không dùng raw token, token hash/HMAC, subject, email, jti hoặc client-supplied labels. Dùng issuer/RS aliases và bounded enums.

### 17.1. Alert cần có

- Revocation event consumer lag vượt SLO.
- Region không ack event.
- Token có active true sau khi revoke đã confirmed.
- Tombstone bị mất hoặc cache positive resurrect.
- AS 401/403 caller errors tăng.
- AS 429/5xx/timeout tăng.
- Circuit breaker mở trên high-risk route.
- Revoke enforcement p99/max vượt SLO.
- Refresh-token reuse detected.
- Probe một RS/region thất bại.

### 17.2. Audit event

Audit nên ghi:
- actor/role/approval;
- incident/request reference;
- issuer alias;
- revoke scope (token/family/grant/client/subject);
- AS state transition reference/version;
- thời điểm commit;
- propagation/verification status;
- exception/compensating control.

Không ghi raw token, refresh token, client secret, DPoP proof hoặc full introspection body. Internal record ID cũng phải được bảo vệ và retention theo policy.

## 18. Anti-patterns khi thiết kế revocation

| Anti-pattern | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Nghĩ expiry đồng nghĩa revoke | Token vẫn dùng được trước exp | AS state/introspection hoặc TTL SLO |
| Gọi RFC 7009 rồi đóng incident | RS cache vẫn accept | Verify AS và mọi RS/region |
| Hiểu HTTP 200 là mọi RS đã deny | Sai containment | Kiểm audit/state transition |
| Cache positive không TTL | Token stale sống vô hạn | Absolute max age |
| Sliding TTL mỗi hit | Stale window kéo dài | cacheUntil bất biến |
| Cache 503 như inactive | Che AS outage | Error taxonomy |
| AS outage fallback principal | Fail-open | Fail closed |
| Introspection không timeout | Thread pool bị treo | Deadline/bulkhead |
| Retry vô hạn | Retry storm | Budget + jitter |
| Event không authenticated | Poison deny state | mTLS/signature/ACL |
| Event duplicate không idempotent | State sai | Event ID/idempotency |
| Event out-of-order không version | Active ghi đè revoked | Fencing/version |
| Delete cache không tombstone | Stale-fill resurrect | Tombstone precedence |
| Tombstone expire sớm | Cache restore resurrect | Retention theo stale bound |
| Không kiểm replica | Region stale | Regional probes |
| Cache key chỉ theo token | Cross-RS leak | issuer/caller/audience namespace |
| Dùng chung cache Billing/Orders | Resource confusion | Context-scoped cache |
| Quên refresh family | Attacker mint token mới | Revoke lineage/grant |
| Rotate client secret nghĩ token cũ inactive | Token cũ vẫn active | Revoke riêng |
| Disable client chỉ chặn issuance | Token đã cấp vẫn active | AS introspection check |
| Revoke grant nhưng quên jobs | Side effect tiếp tục | Recheck/cancel |
| Quên WebSocket/SSE | Session sống sau revoke | Disconnect/revalidate |
| Bloom filter là authority duy nhất | False positive/replication risk | Exact state/fail-safe |
| Log token/HMAC digest | Credential/correlation exposure | Safe request ID |
| Bypass audience vì active true | Token dùng nhầm resource | Audience validation |
| Cache DPoP proof | Replay | Proof mỗi request |
| Mở permitAll khi AS down | Protected route public | Public allowlist |
| Restore Redis snapshot cũ | Positive cache sống lại | Reconcile tombstones |
| Xóa revoked record sớm | Audit/lineage mất | Retention policy |
| Tăng TTL để giảm QPS | Revoke lag vượt SLO | Scale/optimize/ADR |

### 18.1. Câu hỏi review trước khi approve

- SLO revoke cụ thể là bao nhiêu và đo từ đâu?
- State authoritative nằm ở đâu? Replica visibility thế nào?
- Cache positive tối đa bao lâu? TTL có absolute không?
- Event mất/duplicate/out-of-order được xử lý thế nào?
- Revoke scope là token, refresh, family, grant, subject hay client?
- AS outage sẽ reject request nào?
- Mọi RS caller/audience/region có inventory và probe không?
- In-flight jobs/streams có revalidate/cancel không?
- Metrics có tránh raw token/fingerprint không?
- Có test restore, partition và stale-fill race không?

## 19. Test strategy cho revocation design

Test phải chứng minh semantics ở AS, behavior ở RS, propagation qua cache/event và business side effects.

### 19.1. Unit tests

- Token state ACTIVE → REVOKED/EXPIRED; không cho REVOKED trở lại ACTIVE.
- Revoke scope mapping token/family/grant/client.
- Cache absolute deadline và expiry bound.
- Tombstone precedence.
- Event version/dedupe/idempotency.
- HMAC cache key namespace.
- Error mapping: inactive khác unavailable.
- Audience/scope policy.
- Proof validation mỗi request.

### 19.2. AS contract integration

- RFC 7009 access/refresh token revoke.
- HTTP 200 semantics cho unknown/already revoked token.
- RFC 7662 active true trước, active false sau revoke visibility.
- Caller authentication/authorization.
- Grant/family/client/account disablement behavior.
- Refresh reuse và concurrent refresh.
- Outbox event publish sau transaction commit.

### 19.3. RS integration

- Spring Security opaque token filter chain.
- active false → no authenticated principal.
- active true nhưng wrong audience → reject.
- active true nhưng scope thiếu → authorization deny.
- AS timeout → dependency error/fail closed.
- Cache hit vẫn kiểm resource/sender policy.
- Revoke event invalidates L1/L2.
- Stale-fill response không ghi đè tombstone.
- SecurityContext không chứa raw token.

### 19.4. Distributed/chaos tests

- Event bus partition; consumer restart/duplicate/out-of-order.
- Redis outage/restart/restore snapshot.
- AS primary/replica lag và multi-region failover.
- KMS unavailable.
- High QPS introspection và retry storm.
- Concurrent revoke/refresh/issuance.
- Long-running job/WebSocket.
- Clock skew và deadline boundary.

### 19.5. Operational drill

1. Cấp synthetic token.
2. Xác nhận token active tại Orders/Billing.
3. Warm cache ở mọi pod.
4. Revoke token/grant.
5. Publish invalidation.
6. Đo commit-to-deny từng RS/region.
7. Inject event delay/AS outage.
8. Xác minh fail-closed.
9. Kiểm không có business side effect.
10. Lưu evidence không chứa token.

### 19.6. Test evidence

Mỗi test record có test ID, build/version, AS/RS caller, region, fixture class, expected/actual, timestamps và result. Không lưu raw token trong JUnit failure, test report, MockWebServer journal hoặc CI artifact.

## 20. Ma trận 80 tình huống kiểm thử chọn revocation

Đây là **test requirements**, không phải tuyên bố 80 automated tests đã chạy. Mỗi hàng cần owner, test layer, synthetic fixture và execution evidence.

| # | Tình huống | Assertion bắt buộc |
| --- | --- | --- |
| 1 | Access token active trước revoke | Introspection active true |
| 2 | RFC 7009 revoke access token | AS xử lý theo contract |
| 3 | Revoke token unknown | Không leak token existence |
| 4 | Revoke token đã inactive | Idempotent observable behavior |
| 5 | Missing token parameter | Request bị reject |
| 6 | Missing token_type_hint | AS lookup theo contract |
| 7 | Wrong token_type_hint | Hint không bypass validation |
| 8 | Revoke caller unauthenticated | Request không được thực thi |
| 9 | Revoke caller unauthorized | Permission denied |
| 10 | HTTP 200 revoke response | Không kết luận all-RS deny |
| 11 | Introspection sau revoke | active false sau visibility bound |
| 12 | active false vì expired | Không nhầm audit revoke transition |
| 13 | AS 503 sau revoke | Ghi unavailable, không inactive |
| 14 | AS 401 caller error | Caller credential issue được phân loại |
| 15 | active field missing | Protocol error/fail closed |
| 16 | active field sai type | Reject malformed response |
| 17 | Revoke refresh token | Refresh token không thể refresh |
| 18 | Refresh revoke liên quan access token | RFC SHOULD behavior được kiểm |
| 19 | Access revoke liên quan refresh token | RFC MAY behavior theo AS policy |
| 20 | Revoke refresh family | Không member nào refresh được |
| 21 | Refresh token reuse | Family revoke theo policy |
| 22 | Concurrent refresh/revoke | Không mint token sau family revoke |
| 23 | Grant revoke | Token liên quan inactive theo contract |
| 24 | User session disable | Grants/sessions được xử lý |
| 25 | OAuth client disable | Token issuance mới bị chặn |
| 26 | Old access token sau client disable | Introspection theo AS contract |
| 27 | Client secret rotation | Token đã cấp được đánh giá riêng |
| 28 | Subject offboarding | Token/grant scope đúng |
| 29 | One-token revoke | Không revoke nhầm token khác |
| 30 | Broad family revoke | Blast radius và recovery được xác nhận |
| 31 | Online introspection per request | AS QPS gần protected QPS |
| 32 | Positive cache hit | Không gọi AS khi còn fresh |
| 33 | Positive TTL expires | Cache miss/re-introspect |
| 34 | Sliding TTL attempt | Absolute deadline không reset |
| 35 | Token expiry sớm hơn cache TTL | Cache deadline bị chặn bởi exp |
| 36 | Cache miss + AS timeout | Fail closed |
| 37 | Cache fresh + AS timeout low-risk | Chỉ dùng nếu policy cho phép |
| 38 | Cache expired + AS timeout | Reject |
| 39 | AS 429 | Bounded retry/backoff |
| 40 | Circuit breaker open | Không cấp principal mặc định |
| 41 | Push event publish | Event authenticated |
| 42 | Invalid event signature/identity | Consumer reject |
| 43 | Duplicate event | Idempotent apply |
| 44 | Out-of-order event | Version không rollback state |
| 45 | Event consumer restart | Replay/checkpoint phục hồi |
| 46 | Event DLQ | Alert và reconcile |
| 47 | Event bus partition | TTL fallback/emergency mode |
| 48 | Tombstone before cache eviction | Deny precedence |
| 49 | Tombstone expire sớm | Test stale resurrection |
| 50 | Stale-fill race | Positive response cũ không ghi đè tombstone |
| 51 | L1 cache invalidation | Mọi pod xử lý |
| 52 | L2 Redis invalidation | Namespace đúng |
| 53 | Cache key token-only | Test phải fail |
| 54 | Orders/Billing same token context | Cache isolation đúng |
| 55 | Bloom filter false positive | Legitimate denial behavior được định nghĩa |
| 56 | Bloom filter stale snapshot | Exact authority/fallback không bỏ sót revoke |
| 57 | AS replica lag | Lag được đo/giới hạn |
| 58 | Multi-region event delay | Region degraded/deny theo SLO |
| 59 | Regional failover | Không dùng stale replica |
| 60 | Redis snapshot restore | Tombstone reconcile trước traffic |
| 61 | Audience mismatch với active true | RS reject |
| 62 | Scope thiếu với active true | Authorization deny |
| 63 | Wrong issuer | RS reject |
| 64 | Expired token cache entry | Reject |
| 65 | DPoP proof sai | Reject dù token active |
| 66 | mTLS certificate mismatch | Reject dù token active |
| 67 | Proof replay across requests | Không reuse cached proof |
| 68 | Spring Security active false | No principal/401 theo contract |
| 69 | Spring Security AS unavailable | Fail closed/dependency error |
| 70 | SecurityContext serialization | Không lưu raw token |
| 71 | Background job sau revoke | Cancel/re-authorize |
| 72 | Queue message replay | Current authorization được kiểm |
| 73 | WebSocket/SSE revoke | Session disconnect/revalidate |
| 74 | In-flight transaction | Commit boundary được kiểm |
| 75 | Payment/admin route | Fresh decision/step-up policy |
| 76 | Revoke enforcement SLO | Commit-to-deny nằm trong bound |
| 77 | High QPS cache miss | AS capacity/error budget đạt |
| 78 | Retry storm | Retry budget/concurrency cap giữ |
| 79 | Metrics/logs | Không có raw token/fingerprint |
| 80 | Full incident drill | All RS/regions deny, no side effects |

### 20.1. Priority

**P0:** RFC revoke/introspection semantics, refresh-family containment, cache deadline, stale-fill race, fail-closed, audience/scope, all-RS/region deny, no side effects.

**P1:** event replay/out-of-order, DR restore, jobs/streams, DPoP/mTLS, AS replica failover, high-QPS/retry tests.

**P2:** scale extremes, extended outage, token spray, multi-hour incident drill. Với payment/admin, risk owner có thể nâng các test P1/P2 thành P0.
## 21. Gherkin: lựa chọn và thực thi revocation

```gherkin
Feature: Revocation policy for opaque access tokens

  Scenario: Revoke token qua AS và introspection
    Given AS đã cấp synthetic opaque token T cho orders-api
    And Orders introspection trả active true
    When client được phép gửi RFC 7009 revoke cho T
    And AS commit trạng thái revoked
    Then introspection caller của Orders trả active false
    And protected Orders request bị từ chối
    And không có business side effect

  Scenario: Positive cache có TTL hữu hạn
    Given RS cache active true cho token T
    And cacheUntil đã được thiết lập
    When token T không có invalidation event
    And cacheUntil đến hạn
    Then RS không dùng positive result cũ
    And RS introspect lại hoặc fail closed nếu AS unavailable

  Scenario: Push invalidation đến trước cache expiry
    Given RS có positive cache entry cho token T
    When AS phát authenticated revoke event với version mới
    Then consumer ghi tombstone trước khi evict positive cache
    And mọi request tiếp theo bị reject

  Scenario: Event duplicate và out-of-order
    Given consumer đã áp dụng revoke version 12
    When event duplicate version 12 và event cũ version 11 tới
    Then consumer xử lý idempotently
    And state không quay lại active

  Scenario: Stale-fill race
    Given request A bắt đầu introspection trước revoke
    And AS trả active true cũ
    When revoke event version mới được áp dụng
    And request A cố ghi cache sau đó
    Then fencing/tombstone chặn positive write
    And request B bị reject

  Scenario: AS unavailable khi cache miss
    Given RS không có fresh positive evidence
    And AS introspection timeout
    When client gọi protected endpoint
    Then RS fail closed
    And audit ghi dependency unavailable thay vì inactive

  Scenario: Revoke refresh-token family
    Given refresh-token family F có các access tokens liên quan
    When AS phát hiện refresh-token reuse và revoke F
    Then không thể refresh từ member nào của F
    And access tokens liên quan bị xử lý theo AS policy
    And mọi RS cache nhận deny state

  Scenario: Audience mismatch dù token active
    Given AS introspection trả active true cho billing-api
    When client dùng token tại orders-api
    Then Orders reject vì audience không phù hợp

  Scenario: Sender constraint không được cache
    Given token T active và có cnf binding
    And request A có proof hợp lệ
    When request B dùng proof sai hoặc thiếu
    Then request B bị reject
    And kết quả proof của request A không được tái sử dụng

  Scenario: Multi-region propagation lag
    Given AS đã commit revoke version V
    And region eu-west chưa nhận invalidation
    When propagation lag vượt SLO
    Then region được đánh dấu degraded
    And high-risk route fail closed hoặc introspect authoritative state
    And incident chưa được đánh dấu contained

  Scenario: Revoke và refresh race
    Given grant G đang được revoke
    And client đồng thời gửi refresh request
    When AS xử lý cả hai transaction
    Then không token mới nào được phát sau revoke commit
    And lineage/family state nhất quán

  Scenario: Rollback cache snapshot
    Given token T đã revoked và tombstone tồn tại
    When Redis snapshot cũ có positive entry được restore
    Then tombstone/version được reconcile trước protected traffic
    And token T không được active trở lại

  Scenario: High-risk payout
    Given token T active và có scope payments:approve
    When caller yêu cầu payout approval
    Then route áp dụng fresh decision/step-up/sender binding policy
    And AS outage không được fallback authenticated principal

  Scenario: Closeout incident
    Given AS trả HTTP 200 cho revoke request
    When incident commander xem trạng thái
    Then incident chưa CONTAINED
    Until mọi RS caller/audience/region và side effects đã được verify deny
```

Gherkin là **đặc tả hành vi**; cần step definitions, AS test instance, RS/cache/event harness, synthetic fixtures và probes để thành executable tests.

## 22. Architecture Decision Record (ADR) mẫu

Dùng ADR để giải thích vì sao chọn một revocation pattern, giới hạn của nó và bằng chứng chấp nhận.

### 22.1. Template

```text
ADR ID:
Title: Revocation strategy for opaque access tokens
Status: Proposed | Accepted | Superseded
Owners: IAM / Security / Platform / Resource owners
Date:

Context:
- Token format and issuer:
- Resource servers and audiences:
- Risk tiers and data classification:
- Current token/refresh lifetimes:
- Current introspection QPS/latency:
- Required revoke enforcement SLO:
- Multi-region/replica topology:

Decision:
- Revoke scope model:
- RFC 7009 endpoint/client permissions:
- RFC 7662 caller/response contract:
- Online introspection or cache:
- Positive max age / absolute cache deadline:
- Push invalidation/event version:
- Tombstone/denylist retention:
- Failure policy when AS/event bus/cache is unavailable:
- High-risk route policy:
- In-flight job/session boundary:

Alternatives considered:
- Online introspection every request:
- Positive cache only:
- Push invalidation + TTL:
- Short-lived token only:
- JWT local validation + deny/version state:

Consequences:
- Latency and AS capacity:
- Maximum stale acceptance:
- Availability impact:
- Operational ownership:
- Blast radius and recovery:

Validation:
- RFC contract tests:
- Cache/event race tests:
- Multi-region probes:
- AS load/chaos tests:
- Revocation drill:
- Rollback plan:

Approval:
- Security owner:
- Product/data owner:
- SRE/platform owner:
```

### 22.2. Ví dụ quyết định minh họa

**Orders read:** positive cache tối đa 10 giây + push invalidation. Event bus có durable delivery, tombstone version và regional lag alert. Nếu event bị lỗi, TTL fallback vẫn nằm trong SLO.

**Billing statement:** cache ngắn hơn và event invalidation bắt buộc. Khi AS unavailable và không có fresh evidence, reject protected request.

**Payment approval:** online/fresh introspection hoặc authorization decision có consistency guarantee tương đương, step-up và sender constraint. Không cho phép stale positive khi AS outage. Cần kiểm revalidation trước side effect commit.

Các giá trị TTL ở đây chỉ là ví dụ; ADR thực tế phải có latency/capacity data và approval.

## 23. Checklist trước khi chọn và phát hành revocation design

### Token lifecycle và scope

- [ ] Phân biệt expiry, token revoke, refresh revoke, family, grant, subject và client disablement.
- [ ] Ghi rõ RFC 7009 SHOULD/MAY behavior trong AS contract.
- [ ] Xác định client nào có quyền revoke và token nào.
- [ ] Refresh rotation/reuse detection được thiết kế.
- [ ] Revoke và token issuance/refresh race được xử lý.
- [ ] Revoked state không thể chuyển lại ACTIVE.

### RS validation và cache

- [ ] RFC 7662 caller identity được xác thực và phân quyền.
- [ ] RS kiểm issuer, audience, expiry, scope và sender constraint.
- [ ] Positive cache có absolute deadline và max age.
- [ ] Cache key namespace theo issuer/caller/audience/policy.
- [ ] Cache miss + AS unavailable fail closed.
- [ ] Dependency errors không bị cache như active/inactive.
- [ ] High-risk routes có freshness policy rõ.

### Event/deny propagation

- [ ] Event publisher/consumer authenticated.
- [ ] Event ID/version/idempotency được định nghĩa.
- [ ] Tombstone có precedence trên positive cache.
- [ ] Stale-fill race được fencing.
- [ ] Consumer lag/DLQ/replay có alert/runbook.
- [ ] TTL fallback bao phủ event loss.
- [ ] Tombstone retention đủ dài.
- [ ] Multi-region/pod inventory và probes đầy đủ.
- [ ] Restore/replay không resurrect positive cache.

### Availability/performance

- [ ] AS QPS/capacity dựa protected QPS và cache hit ratio.
- [ ] Connection pool, timeout, bulkhead, circuit breaker và retry budget có giới hạn.
- [ ] AS outage behavior theo risk tier.
- [ ] Redis/event bus/KMS/replica failure được test.
- [ ] Revoke enforcement p95/p99/max nằm trong SLO.
- [ ] Không tăng TTL âm thầm để giảm load.

### Operations/security

- [ ] Audit không có raw token/secret/fingerprint.
- [ ] Metrics labels low-cardinality.
- [ ] Background jobs/queues/WebSocket/stream có revoke boundary.
- [ ] Incident runbook có revoke scope và all-RS verification.
- [ ] Canary, progressive rollout và rollback được diễn tập.
- [ ] ADR có owners, approval và evidence.
- [ ] Automated tests phân biệt test requirement với test đã chạy.

## 24. Câu hỏi tự kiểm tra

1. Revocation khác expiry ở điểm nào?
2. Vì sao opaque token vẫn cần revoke mechanism?
3. RFC 7009 và RFC 7662 có vai trò gì?
4. Vì sao HTTP 200 từ revoke endpoint không chứng minh token đã tồn tại?
5. Vì sao active false không phải reason code duy nhất?
6. HTTP 503 khác active false thế nào?
7. Khi nào online introspection phù hợp?
8. Online introspection ảnh hưởng AS QPS ra sao?
9. Positive cache tạo stale window như thế nào?
10. Vì sao cache TTL phải là absolute deadline?
11. Push invalidation giúp giảm revoke lag thế nào?
12. Vì sao push invalidation là internal contract chứ không phải RFC event?
13. Event duplicate/out-of-order cần xử lý ra sao?
14. Tombstone có precedence như thế nào?
15. Stale-fill race xảy ra khi nào?
16. Version/fencing ngăn stale-fill ra sao?
17. Denylist khác positive cache thế nào?
18. Bloom filter có false positive nghĩa là gì?
19. Vì sao Bloom filter không nên là authority duy nhất?
20. Short-lived token có thay thế revoke tức thời không?
21. Khi nào revoke một access token là đủ?
22. Khi nào cần revoke refresh-token family?
23. RFC 7009 SHOULD/MAY về access/refresh token liên quan là gì?
24. Revoke grant khác revoke token thế nào?
25. Disable client có làm token đã cấp inactive không?
26. Vì sao cần xử lý refresh/revoke race?
27. Transactional outbox giải quyết lỗi gì?
28. Outbox có bảo đảm exactly-once end-to-end không?
29. Vì sao phải inventory mọi RS caller/audience/region?
30. Cache key cần namespace theo context nào?
31. Opaque token revocation khác JWT offline validation thế nào?
32. JWT có thể revoke bằng cách nào?
33. Vì sao active true chưa đủ để authorize request?
34. Khi nào phải bypass positive cache?
35. AS unavailable với cache miss nên xử lý thế nào?
36. Circuit breaker open có được cấp default principal không?
37. In-flight transaction có tự dừng khi token bị revoke không?
38. Background jobs/streams cần revoke boundary nào?
39. Revoke enforcement SLO đo từ thời điểm nào đến thời điểm nào?
40. Vì sao p50 không đủ để xác nhận propagation?
41. Introspection QPS được ước tính bằng công thức nào?
42. Little's Law giúp ước tính concurrency ra sao?
43. Retry amplification gây nguy cơ gì?
44. Vì sao không dùng raw token/HMAC digest làm metric label?
45. Mục đích của event DLQ/consumer lag alert?
46. Vì sao cache restore có thể làm token stale active trở lại?
47. Canary revocation drill cần đo những gì?
48. Khi nào được đánh dấu incident contained?
49. ADR cần ghi những quyết định và tradeoff nào?
50. Những điều kiện nào phải đạt trước khi release revocation strategy?

## 25. Ghi nhớ

**Chọn revocation là chọn freshness và consistency mà hệ thống có thể chứng minh.** Opaque token cho phép AS giữ trạng thái tập trung và RS hỏi bằng introspection, nhưng cache, replica, event bus, in-flight request và multi-region có thể tạo stale window. Chiến lược tốt phải ghép đúng revoke scope với risk tier, absolute TTL, invalidation/tombstone, fail-closed và verification.

Các nguyên tắc cần giữ:

- RFC 7009 yêu cầu revoke request theo contract; HTTP 200 không chứng minh mọi RS đã deny.
- RFC 7662 active là verdict tại thời điểm/caller context; dependency failure không phải inactive.
- Revoke access, refresh, family, grant, subject và client có blast radius khác nhau.
- Positive cache phải có absolute deadline; event invalidation cần idempotency, version và tombstone.
- Online introspection giảm stale cache nhưng tăng AS dependency/QPS; nó không tự xử lý request đã được chấp nhận.
- Short TTL giảm exposure window, không phải revoke tức thời.
- AS outage/cache miss phải fail closed cho protected operations.
- Audience, scope, expiry và DPoP/mTLS proof vẫn được kiểm độc lập.
- Mọi RS caller/audience/region và long-running workload phải nằm trong verification scope.
- Chỉ tuyên bố containment khi commit-to-deny và business side effects đã được xác minh theo SLO.

```text
Choose risk tier
  -> Define revoke scope + enforcement SLO
  -> AS authoritative state + RFC 7009
  -> RS introspection via RFC 7662
  -> Online check OR bounded positive cache
  -> Authenticated push invalidation + tombstone
  -> Absolute TTL + stale-fill fencing
  -> Fail closed when fresh evidence is unavailable
  -> Probe every RS / audience / region
  -> Measure commit-to-deny + audit + review
```

**Không có “instant revoke” nếu không đo và kiểm chứng được thời điểm mọi đường truy cập ngừng chấp nhận token.**

### Tài liệu chuẩn và tham khảo

**OAuth và token revocation:**

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint và access/refresh token behavior.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): active status, metadata và caller authorization.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): token, grant, client và authorization lifecycle.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer credential handling.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): sender-constrained tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession and replay resistance.
- [RFC 6819 — OAuth 2.0 Threat Model and Security Considerations](https://www.rfc-editor.org/rfc/rfc6819): threat model, đọc cùng RFC 9700.

**Framework và operations:**

- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection integration.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): principal và SecurityContext.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth implementation security.
- [OWASP API Security Top 10](https://owasp.org/www-project-api-security/): API authorization risks.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret rotation và storage.
- [Google SRE Book — Managing Incidents](https://sre.google/sre-book/managing-incidents/): incident command và response.
- [OpenTelemetry Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): telemetry attributes và cardinality.

*Các endpoint, issuer, clients, audiences, TTL, event, token và metrics trong bài là ví dụ synthetic. Xác minh semantics revoke/family/consent theo AS implementation và contract nội bộ. Bài STEP 4 là học liệu thiết kế; không khẳng định đã triển khai, chạy tests hoặc hoàn tất Content QA chuyên môn ở STEP 6.*

