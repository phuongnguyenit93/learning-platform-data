# Xử lý revoke khẩn cấp: runbook thu hồi opaque token và chặn quyền truy cập trên toàn hệ thống

**Chương:** Operations  
**Bài học:** Xử lý revoke khẩn cấp  
**Module:** SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN  
**Ngôn ngữ:** Tiếng Việt

Khi opaque access token bị lộ, refresh token bị đánh cắp, tài khoản bị chiếm quyền hoặc một OAuth client bị compromise, đội vận hành phải **chặn quyền truy cập sớm và xác minh rằng mọi Resource Server (RS) thực sự đã ngừng chấp nhận credential bị ảnh hưởng**. Gọi endpoint revoke thành công mới chỉ là một phần của công việc: AS cần cập nhật trạng thái token/grant, introspection phải phản ánh trạng thái mới, các cache L1/L2/API gateway phải hết hiệu lực, và những request đang chạy hoặc các vùng triển khai khác phải được xử lý theo chính sách.

Opaque token thường được kiểm tra bằng **OAuth 2.0 Token Introspection (RFC 7662)**. RS hỏi Authorization Server (AS) xem token còn active hay không. Khi AS thu hồi token, introspection dự kiến trả `active:false` sau khi trạng thái thu hồi được áp dụng và lan truyền. Nhưng một RS đang dùng kết quả `active:true` đã cache có thể tiếp tục cho phép request cho đến khi cache hết hạn hoặc nhận được invalidation event. Vì vậy, **revoke khẩn cấp là một quy trình end-to-end**, bao gồm AS, token family/grant, client credentials, RS caches, edge gateways, background jobs và bằng chứng deny sau khi xử lý.

Bài học thuộc module `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`, tập trung vận hành an toàn opaque access token: quản lý scope, audience, expiry, revocation, caching và khả năng chịu lỗi. Runbook dùng ví dụ Orders, Billing, Reports; các token, client, issuer, endpoint, thời gian và số liệu đều giả lập. Không đưa access token thật, refresh token, client secret hoặc DPoP proof vào bài, ticket, chat hay log.

> **Nguyên tắc vận hành:** Thu hồi tại nguồn có thẩm quyền, truyền trạng thái deny tới mọi nơi đang ra quyết định, và kiểm chứng bằng các request synthetic qua từng RS/region. Không đánh đồng HTTP 200 của RFC 7009 với việc mọi cache đã được xóa; không đánh đồng AS trả `active:false` với việc tất cả request đang chạy đã dừng.

**Phạm vi:** OAuth 2.0 RFC 7009 (Token Revocation), RFC 7662 (Token Introspection), RFC 6749, RFC 6750, Spring Security Resource Server opaque token, cache L1/L2, gateway và multi-region operations. Các bước cụ thể phải khớp với AS–RS contract và quyền được phê duyệt trong tổ chức.

## Mục tiêu học tập

1. Nhận diện mức độ khẩn cấp khi access token, refresh token, grant, user account, OAuth client hoặc AS caller credentials bị compromise.
2. Phân biệt revoke **một token**, **refresh-token family**, **authorization grant**, **client**, **user sessions** và **RS introspection credentials**.
3. Hiểu đúng semantics của RFC 7009: `token` required, `token_type_hint` optional và HTTP 200 không tiết lộ token có tồn tại hay không.
4. Dùng RFC 7662 để xác minh `active:false` và phân biệt inactive với AS outage/caller authentication failure.
5. Vô hiệu hóa positive cache tại RS, Redis, gateway và mọi region; ngăn stale-fill race và stale resurrection.
6. Chọn chiến lược invalidation, TTL, tombstone và consistency phù hợp risk/SLO.
7. Giữ fail-closed khi không còn fresh evidence; không cấp default principal trong outage.
8. Xử lý khẩn cấp secret rotation, client disablement, refresh-token reuse và AS/RS compromise.
9. Đo thời gian từ quyết định revoke tới lúc mọi RS deny, đồng thời giữ audit evidence không chứa raw token.
10. Thực hành runbook, communication, rollback và post-incident review bằng test synthetic.

---

## 1. Revoke khẩn cấp là gì?

**Revocation** là hành động khiến một token hoặc quyền cấp token không còn được chấp nhận trước expiry tự nhiên. Với opaque token, AS thường có thể cập nhật trạng thái tham chiếu trong token store và trả verdict qua introspection.

**Emergency revoke** là một quy trình incident response có deadline ngắn, thường được kích hoạt khi có dấu hiệu credential compromise hoặc quyền truy cập cần bị dừng ngay. Nó không chỉ là một API call; nó phải xác định **phạm vi bị ảnh hưởng**, **nguồn sự thật**, **các bản sao trạng thái**, **các client đang dùng token** và **bằng chứng sau containment**.

### 1.1. Các đối tượng có thể cần revoke

| Đối tượng | Ví dụ | Hành động chính |
| --- | --- | --- |
| Một access token | Một bearer token bị paste vào ticket | Revoke token tại AS |
| Refresh token | Refresh credential bị đánh cắp | Revoke refresh token và xử lý family/grant theo AS policy |
| Token family | Refresh-token rotation phát hiện reuse | Revoke family/session/grant liên quan |
| Authorization grant | User rút consent hoặc tài khoản compromise | Revoke grant/consent và các token liên quan |
| OAuth client | Client app bị compromise | Disable/quarantine client, rotate credentials, revoke grants/tokens theo blast radius |
| User account | Nhân viên rời công ty hoặc tài khoản bị chiếm | Disable account/identity sessions và revoke grants |
| RS introspection credential | Secret của Orders RS bị lộ | Rotate RS caller credential, thu hẹp AS permissions |
| AS trust/authorization configuration | Caller policy hoặc issuer trust bị sai | Contain configuration và kiểm tra token issuance/validation |

**Không phải mọi incident đều yêu cầu revoke toàn bộ hệ thống.** Phạm vi quá rộng có thể gây outage, nhưng phạm vi quá hẹp để lại quyền truy cập bị compromise. Incident commander và security owner phải xác định blast radius theo bằng chứng, policy và risk.

### 1.2. Revoke token không đồng nghĩa xóa user

Một user có thể vẫn active trong identity provider nhưng một token cụ thể bị revoke. Ngược lại, disable account có thể phải revoke nhiều grant/session/token. Các khái niệm này nằm ở các lớp khác nhau; đừng dùng “logout” như từ đồng nghĩa cho mọi loại revoke.

### 1.3. Opaque token giúp revoke tập trung, nhưng cache vẫn tạo độ trễ

AS có thể đánh dấu token inactive và RS nhìn thấy điều đó qua introspection. Tuy nhiên, nếu RS cache positive result 30 giây, token có thể vẫn được chấp nhận trong khoảng stale window đó trừ khi có invalidation mạnh hơn. Emergency process phải xử lý **mọi lớp đang giữ positive evidence**.

## 2. Phân biệt RFC 7009 revoke và RFC 7662 introspection

Hai endpoint phục vụ hai nhiệm vụ khác nhau:

| Cơ chế | RFC | Hành động | Kết quả |
| --- | --- | --- | --- |
| Token Revocation | RFC 7009 | Client có thẩm quyền yêu cầu AS revoke token | HTTP 200 khi request hợp lệ theo semantics của endpoint |
| Token Introspection | RFC 7662 | RS có thẩm quyền hỏi AS trạng thái token | JSON metadata, trong đó `active` là boolean bắt buộc |
| Local cache invalidation | Internal contract | Xóa/đánh dấu stale positive cache | RS không dùng positive evidence cũ |
| Client/grant disablement | AS/IdP-specific | Ngăn cấp mới hoặc thu hồi cả grant/family | Phạm vi tùy implementation/policy |

### 2.1. RFC 7009: request revoke

Ví dụ minh họa dùng **synthetic token**:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_CONFIDENTIAL_CLIENT_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<SYNTHETIC_OPAQUE_ACCESS_TOKEN>&token_type_hint=access_token
```

- `token` là tham số bắt buộc.
- `token_type_hint` là tùy chọn; chỉ là gợi ý để AS tìm token, không phải bằng chứng token type.
- Client phải được authenticate/authorize theo AS contract.
- Gửi qua HTTPS.
- Không gửi token qua URL query.
- Không log request body hoặc Authorization header.
- Dùng client identity được phép revoke đúng loại token; không giả định mọi client đều có quyền revoke mọi grant.

### 2.2. HTTP 200 không chứng minh token tồn tại hoặc đã bị thay đổi trạng thái

RFC 7009 cố ý hạn chế token probing: một request revoke hợp lệ có thể nhận HTTP 200 ngay cả khi token không tồn tại hoặc đã bị revoke trước đó. Vì vậy, **200 chỉ cho biết endpoint xử lý request theo semantics của RFC**, không phải bằng chứng độc lập rằng mọi RS đã deny.

Sau lệnh revoke, cần:
1. Kiểm AS state qua đường kiểm soát/audit được cấp quyền.
2. Introspect bằng caller identity hợp lệ ở mỗi RS context cần kiểm.
3. Kiểm invalidation propagation tới L1/L2/gateway/regions.
4. Gửi request synthetic tới protected endpoints.
5. Xác nhận side effect không xảy ra.

### 2.3. RFC 7662: introspection sau revoke

Response kỳ vọng cho token không còn active:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"active":false}
```

`active:false` có thể do token đã revoke, hết hạn, không tồn tại, không hợp lệ hoặc không được caller phép introspect theo AS policy. Nó **không phải một reason code duy nhất**. Không suy luận chi tiết nguyên nhân nếu AS không cung cấp một audit channel có thẩm quyền.

### 2.4. Phân biệt revoke với lỗi dependency

| Kết quả | Nghĩa | Hành động RS |
| --- | --- | --- |
| HTTP 200 + `active:false` | AS đã trả verdict inactive | Reject token |
| HTTP 200 + `active:true` | AS xác minh active tại thời điểm đó | Tiếp tục kiểm issuer/aud/exp/scope/profile |
| AS HTTP 401/403 | RS caller authentication/authorization có vấn đề hoặc contract-specific error | Không coi là token revoked |
| AS HTTP 429 | Rate limited | Bounded retry nếu deadline cho phép; không grant |
| AS HTTP 503/timeout | AS unavailable | Dùng fresh evidence theo policy hoặc fail closed |
| TLS/hostname error | Không xác minh được trusted AS | Fail closed; không bypass TLS |
| Malformed JSON/missing `active` | Protocol error | Reject; không tạo principal |

## 3. Chọn đúng phạm vi revoke

Trước khi gọi endpoint, phân loại credential bị ảnh hưởng. Revoke sai phạm vi có thể không chặn attacker hoặc gây gián đoạn diện rộng.

### 3.1. Một access token bị lộ

Ví dụ: một token bị vô tình lộ trong một kênh không an toàn.

- Xác định issuer/AS và loại token qua nguồn tin cậy.
- Revoke đúng access token qua AS.
- Kiểm token inactive ở từng RS audience/caller context.
- Xóa positive cache/invalidate entry ở mọi tier.
- Kiểm các request đang chạy và các background jobs dùng credential đó.
- Nếu không biết token có bị copy thêm hay không, đánh giá scope/subject/client/grant để mở rộng phạm vi.

### 3.2. Refresh token bị compromise

Refresh token có thể dùng để lấy access tokens mới. Chỉ revoke một access token hiện tại có thể không đủ.

- Revoke refresh token.
- Nếu AS dùng refresh-token rotation/family, revoke family/session theo policy khi có reuse hoặc compromise.
- Theo RFC 7009, khi revoke refresh token, AS **SHOULD** revoke access tokens dựa trên cùng authorization grant nếu AS hỗ trợ quan hệ đó.
- Kiểm access tokens đã được phát hành từ family/grant.
- Disable refresh session và yêu cầu re-authentication khi cần.
- Kiểm AS có thể refresh token đồng thời trong lúc incident hay không.

### 3.3. Access token bị revoke: refresh token liên quan

Theo RFC 7009, khi revoke access token, AS **MAY** revoke refresh token liên quan cùng authorization grant. Đây là quyết định của AS implementation/policy. Runbook phải biết behavior thực tế: nếu access token bị compromise nhưng refresh token vẫn còn, attacker có thể mint token mới; cân nhắc revoke grant/family.

### 3.4. Authorization grant hoặc consent bị compromise

Khi grant/consent cần chấm dứt:
- Revoke grant/consent tại AS.
- Revoke access/refresh tokens gắn với grant theo AS capability.
- Invalidate positive caches.
- Kiểm các client/device sessions còn hoạt động.
- Xác minh không thể cấp token mới bằng grant cũ.
- Giữ audit evidence về actor, reason, approval và thời gian.

### 3.5. OAuth client bị compromise

Client compromise có thể ảnh hưởng nhiều user/grants. Các bước có thể gồm:
- Disable hoặc quarantine client để ngăn issuance mới.
- Rotate client secret/private-key credentials/certificates.
- Thu hồi refresh-token families/grants được client sử dụng theo blast radius.
- Xem xét revoke access tokens được phát hành cho client.
- Thu hẹp AS permissions và resource audiences.
- Kiểm token issuance và introspection audit trong incident window.

Không mặc định mọi token của một client đều phải revoke nếu không có risk evidence; nhưng cũng không giả định rotate secret tự động revoke tokens đã phát hành.

### 3.6. RS introspection credential bị lộ

Đây là credential RS→AS, khác với token của end user:
- Rotate RS client secret/certificate/private key theo AS client auth method.
- Thu hẹp quyền introspection của RS caller theo audience/resource.
- Kiểm AS audit xem caller credential có được dùng ngoài pattern không.
- Kiểm logs/secret stores/CI đã lộ ở đâu.
- Không tự động kết luận mọi user access token bị lộ; đánh giá xem attacker có lấy được token/metadata hay không.
- Không để RS dùng credential cũ sau cutover window.

### 3.7. AS compromise

Nếu AS token store, client credentials hoặc revoke/introspection policy bị compromise, đây là incident cấp nền tảng:
- Kích hoạt incident commander/security owner.
- Contain token issuance và caller access theo emergency policy.
- Bảo toàn evidence AS store/replicas/config/keys theo quy trình forensic.
- Đánh giá toàn bộ token families/grants/client credentials bị ảnh hưởng.
- Phát hành revoke/rotation plan có thứ tự và theo dõi propagation.
- Xác minh độc lập ở tất cả RS/regions trước khi mở lại issuance.

## 4. Mức độ sự cố và quyết định phạm vi

Một ma trận đơn giản giúp các đội chọn hành động thống nhất. Tổ chức cần map các mức này vào severity taxonomy thực tế.

| Mức | Ví dụ | Phạm vi phản ứng |
| --- | --- | --- |
| SEV-1 / Critical | AS compromise, hàng loạt bearer tokens bị exfiltrate, privileged client secret bị lộ | Incident command; containment toàn vùng bị ảnh hưởng; có thể disable issuance/client |
| SEV-2 / High | Refresh-token family compromise, privileged user token bị lộ, mTLS/DPoP binding bypass | Revoke family/grant/subject scope; verify mọi RS |
| SEV-3 / Moderate | Một token scope thấp bị lộ trong phạm vi hạn chế | Revoke token, invalidate cache, verify audience endpoints |
| SEV-4 / Low | Token synthetic test bị lộ trong test-only isolated environment | Dọn fixture/artifact, sửa pipeline, xác nhận không production credential |

**Severity không chỉ dựa trên token type.** Cân nhắc scope, audience, subject/client privilege, khả năng mint token mới, thời gian còn hiệu lực, số RS, vùng dữ liệu và evidence attacker đã sử dụng token.

## 5. Chuẩn bị trước sự cố: những gì phải sẵn sàng

Emergency revoke sẽ thất bại nếu đội trực không biết AS endpoint, caller credentials hoặc cache ownership. Chuẩn bị khi chưa có incident.

### 5.1. Inventory bắt buộc

| Thông tin | Owner | Mục đích |
| --- | --- | --- |
| Trusted AS issuer và revoke endpoint | IAM/AS team | Gửi request đúng nơi |
| Introspection endpoint | IAM/AS team | Kiểm trạng thái sau revoke |
| Client authentication method | IAM/AS team | Xác thực caller |
| Client permissions/revoke scope | IAM/AS team | Đảm bảo đúng quyền |
| Token/grant/family lookup workflow | IAM/AS team | Chọn đúng phạm vi |
| RS list theo audience | Platform/service owners | Xác minh mọi resource |
| L1 cache implementation/TTL | RS owners | Xóa positive entries |
| L2 Redis namespace/ACL | Platform/cache owner | Invalidate đúng key |
| Gateway/sidecar decision cache | Edge/platform owner | Xóa stale decision |
| Event bus/invalidation topic | Platform owner | Truyền revoke |
| Region/replica topology | SRE/AS owner | Kiểm mọi vùng |
| Emergency contacts/on-call | Incident management | Escalation |
| SLO revoke enforcement | Security/product owner | Xác nhận deny deadline |

### 5.2. Access và credentials

- Emergency operator phải có quyền phù hợp và được audit.
- Caller credentials lưu trong secret manager; không paste vào ticket/chat.
- Có quy trình break-glass với dual control nếu policy yêu cầu.
- Test quyền revoke trong staging trước incident.
- Có backup operator nhưng không chia sẻ tài khoản.
- Credentials rotation có kế hoạch cutover/rollback an toàn.

### 5.3. Token lookup mà không lộ raw token

Không log raw token để tìm cache keys. AS nên cung cấp cách xác định token/grant/family qua protected admin workflow, internal record ID hoặc keyed reference theo policy. Các ID này cũng có thể nhạy cảm và phải giới hạn access/retention. Không yêu cầu người báo incident gửi bearer token vào kênh chat thường.

### 5.4. Runbook phải có sẵn câu lệnh synthetic

Duy trì test fixtures và health probes không chứa production credentials:
- synthetic client trong test AS;
- synthetic access/refresh token;
- test RS endpoint yêu cầu authentication;
- probe kiểm introspection active/inactive;
- probe đo propagation tới từng region;
- script tạo báo cáo status mà không in token.

## 6. Quy trình emergency revoke end-to-end

Thứ tự sau là mẫu tổng quát; AS/client/RS contract và incident severity có thể yêu cầu containment song song.

```mermaid
flowchart TD
    A["Incident detected"] --> B["Classify credential + blast radius"]
    B --> C["Incident commander / security approval"]
    C --> D["Contain issuance or client if needed"]
    D --> E["Revoke token / family / grant at AS"]
    E --> F["Verify AS state and introspection"]
    F --> G["Publish authenticated invalidation"]
    G --> H["Evict L1 / L2 / gateway / regional caches"]
    H --> I["Probe each RS and region"]
    I --> J{"All protected paths deny?"}
    J -->|No| K["Escalate: stale cache, replica, in-flight, bypass"]
    K --> G
    J -->|Yes| L["Record evidence + monitor + close containment"]
```

### 6.1. Bước 1 — Kích hoạt incident và phân loại

Ghi:
- incident ID;
- thời điểm phát hiện;
- token/credential category;
- issuer/AS alias;
- affected client/subject/grant/family nếu đã được xác minh;
- audiences/resource servers;
- privilege/scope class;
- exposure channel;
- evidence confidence.

Không đưa raw token/secret vào incident summary. Nếu cần token-specific handling, dùng secure AS admin workflow.

### 6.2. Bước 2 — Contain issuance và ngăn attacker mint token mới

Tùy loại compromise:
- disable compromised OAuth client;
- rotate client credentials;
- revoke refresh family/grant;
- disable account/session;
- tạm dừng grant flow hoặc privileged integration;
- tăng monitoring AS issuance/reuse.

Đừng chỉ revoke access token nếu attacker vẫn giữ refresh token hoặc client credential để phát hành token mới.

### 6.3. Bước 3 — Gọi RFC 7009 revoke

Dùng AS endpoint từ trusted configuration. Client authentication theo contract. Revoke access token, refresh token hoặc grant/family bằng API quản trị AS khi cần; RFC 7009 không nhất thiết định nghĩa endpoint bulk revoke theo mọi implementation.

### 6.4. Bước 4 — Xác minh AS state

- Kiểm audit/admin state của AS qua kênh được phân quyền.
- Dùng introspection caller của từng RS context.
- Xác nhận token không còn active sau khi propagation trong AS hoàn tất.
- Nếu response vẫn `active:true`, dừng việc đóng incident; điều tra replica/authorization grant/nhầm issuer/token reference.
- Nếu AS unavailable, không tuyên bố revoke đã được xác minh chỉ dựa vào HTTP 200 trước đó.

### 6.5. Bước 5 — Invalidate cache và gateway

- Publish event/tombstone qua authenticated channel.
- Xóa positive cache L1/L2 và decision caches.
- Đảm bảo mọi pod/region nhận event hoặc hết TTL.
- Ngăn request đang inflight refill entry cũ.
- Kiểm cache namespace theo issuer, caller, audience và policy version.
- Nếu cache cannot invalidate reliably, giảm/disable cache theo emergency policy và capacity plan.

### 6.6. Bước 6 — Probe protected endpoints

Dùng harness được phê duyệt, inject credential test/secure test reference và kiểm:
- authentication result;
- authorization result;
- expected HTTP status;
- `SecurityContext`/principal absent khi inactive;
- handler không được gọi;
- DB/payment/export side effect count không đổi.

Không paste real token vào curl history, CI output hoặc probe logs. Nếu cần kiểm token-specific AS record, sử dụng protected admin console.

### 6.7. Bước 7 — Monitor sau containment

Theo dõi:
- repeated attempts bằng credential bị revoke;
- AS issuance/refresh reuse;
- introspection active/inactive/errors;
- cache invalidation delivery lag;
- region/pod stale positive hits;
- protected operation denials;
- caller credential failures;
- unexpected new clients/sessions.

Nếu attacker tiếp tục thử credential, giữ alert/containment đến khi hết incident window theo policy.

## 7. RFC 7009 request và vận hành an toàn

### 7.1. Request mẫu dùng synthetic token

```bash
# Chỉ chạy trong test/staging với synthetic credentials.
# Production: dùng approved operator tool/secret manager,
# không đặt real token/client secret vào shell history hoặc process args.
curl --fail-with-body --silent --show-error \
  --user "$SYNTHETIC_CLIENT_ID:$SYNTHETIC_CLIENT_SECRET" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=$SYNTHETIC_ACCESS_TOKEN" \
  --data-urlencode "token_type_hint=access_token" \
  "https://auth.example.test/oauth2/revoke"
```

Câu lệnh chỉ minh họa cú pháp; credentials/token là biến synthetic. Trong production, CLI argument/process list, shell tracing, debug output, command history, crash reports hoặc CI logs có thể làm lộ giá trị. Dùng approved AS admin console/secret injection/secure operator tool đã được review, tắt shell xtrace và không echo biến.

### 7.2. Refresh-token revoke

```bash
# SYNTHETIC ONLY — cùng endpoint, hint là optional.
curl --fail-with-body --silent --show-error \
  --user "$SYNTHETIC_CLIENT_ID:$SYNTHETIC_CLIENT_SECRET" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=$SYNTHETIC_REFRESH_TOKEN" \
  --data-urlencode "token_type_hint=refresh_token" \
  "https://auth.example.test/oauth2/revoke"
```

Không giả định refresh-token revoke tự động vô hiệu hóa mọi access token ở mọi AS. Theo RFC 7009, AS **SHOULD** revoke access tokens gắn cùng grant nếu có thể; xác minh implementation thực tế và introspection/cache propagation.

### 7.3. Không retry mù

- Nếu revoke endpoint timeout, request có thể đã được xử lý nhưng response bị mất. **Re-submit** chỉ khi semantics/AS idempotency và operator policy cho phép; RFC 7009 xử lý revoke lặp theo cách phù hợp, nhưng phải kiểm endpoint contract.
- HTTP 401/403 có thể là client authentication/authorization failure; rotate/fix caller access.
- HTTP 429/503 cần backoff/jitter và escalation.
- HTTP 200 không thay cho verify qua AS state/introspection và RS probes.

### 7.4. Revoke không phải introspection

Không gửi một access token vào endpoint introspection với kỳ vọng nó tự revoke. Introspection là read/status query; revocation là state-changing operation. Dùng đúng endpoint và caller permission.

## 8. Xác minh sau revoke qua introspection

### 8.1. Introspection probe

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <SYNTHETIC_RS_CALLER_CREDENTIAL>
Content-Type: application/x-www-form-urlencoded

token=<SYNTHETIC_OPAQUE_ACCESS_TOKEN>
```

Expected response:

```json
{"active": false}
```

Không log body/token/caller credentials trong probe. Kết quả phải gắn với issuer và authenticated caller context chính xác.

### 8.2. Probe phải theo từng RS caller/audience

Nếu AS giới hạn metadata theo RS caller, cùng token có thể có kết quả/metadata khác theo caller policy. Probe bằng Orders caller không thay thế Billing caller. Tạo danh sách các caller contexts/regions bị ảnh hưởng và xác minh từng context.

### 8.3. `active:false` không cho biết nguyên nhân chi tiết

Không kết luận “revoke thành công” chỉ từ `active:false` nếu token có thể đã expired hoặc không tồn tại trước incident. Kết hợp AS admin/audit record và thời điểm revoke để chứng minh state transition. `active:false` là bằng chứng token không active **tại lần kiểm tra**, không phải audit trail đầy đủ.

### 8.4. Introspection `active:true` sau revoke

Dừng closeout. Kiểm:
- revoke request có đúng issuer/AS/tenant/client không;
- token_type_hint sai có được AS handle theo lookup policy;
- refresh-token family/grant chưa bị revoke;
- AS replica/read cache stale;
- revocation event chưa commit/propagate;
- RS caller context khác;
- nhầm token/credential trong incident evidence;
- AS custom revocation policy hoặc client visibility.

Không xóa cache để “làm cho probe xanh” khi AS vẫn authoritative active; xử lý nguyên nhân ở AS.

## 9. Cache invalidation: điểm khó nhất của emergency revoke

Một hệ thống có thể cache kết quả `active:true` ở nhiều nơi:

```text
AS token store
  -> RS in-process L1 (Caffeine)
  -> Redis L2
  -> API gateway/sidecar auth cache
  -> regional service cache
  -> downstream authorization decision cache
```

Revoke phải xử lý toàn bộ nơi có thể đưa ra quyết định accept.

### 9.1. Positive cache là trạng thái quyền tạm thời

Cache entry nên có:
- issuer/AS namespace;
- RS caller/audience/token profile;
- verified result;
- `verifiedAt`;
- absolute `cacheUntil`;
- expiry;
- policy/schema version;
- metadata tối thiểu đã được kiểm.

Không dùng một global `token -> principal` cache chung cho Orders/Billing/Reports.

### 9.2. TTL không được trượt

Nếu L2 Redis entry hết hạn lúc 10:00:05 và L1 nạp lúc 10:00:04, L1 chỉ còn một giây. Cache hit không được reset deadline thành TTL mới. Trong emergency, có thể ép cache bypass/disable theo policy, nhưng cần đánh giá AS capacity.

### 9.3. Invalidation event

Một event nội bộ có thể mang thông tin tham chiếu an toàn:

```json
{
  "event": "oauth.token_revoked",
  "issuer_alias": "auth-primary",
  "resource_scope": "orders-api",
  "reference_version": 18,
  "revoked_at": "2030-01-01T00:00:00Z",
  "event_id": "rev-evt-81"
}
```

Schema minh họa không phải chuẩn RFC. Không đưa raw token, refresh token, client secret hoặc token fingerprint vào event phổ thông. Nếu cần xác định cache entry, dùng keyed reference/internal AS ID theo contract, có ACL, key rotation và retention.

### 9.4. Authenticated, ordered và replay-safe events

- Event publisher là AS/control plane identity được xác thực.
- Consumer kiểm signature/transport identity, schema/version và issuer namespace.
- Event ID/version giúp dedupe và chống replay.
- Consumer phải idempotent.
- Monitor consumer lag và dead-letter queue.
- Không nhận invalidation event từ client header/public topic.
- Khi consumer restart, replay/snapshot phải tái tạo trạng thái deny mà không resurrect positive cache.

### 9.5. Stale-fill race

Kịch bản:
1. RS cache miss và bắt đầu introspection.
2. AS trả `active:true` ở thời điểm trước khi revoke commit.
3. Revoke commit và invalidation event được phát.
4. Consumer xóa cache.
5. Request in-flight nhận response cũ rồi ghi lại `active:true`.

Giải pháp có thể gồm:
- version/fencing token trên cache writes;
- kiểm revoke generation/version trước khi cache fill;
- tombstone có thời hạn và precedence cao hơn positive entry;
- compare-and-set với monotonic state;
- không ghi entry nếu response/verification bắt đầu trước invalidation watermark;
- bounded max age và revalidation.

### 9.6. Tombstone

Tombstone là marker rằng token/grant đã bị revoke, có precedence hơn positive cache. Nó phải:
- có namespace issuer/RS context;
- được bảo vệ integrity/ACL;
- tồn tại đủ lâu để vượt mọi positive TTL/replication delay;
- không được xóa sớm do cache eviction bình thường;
- không lộ raw token/reference ở logs.

Nếu tombstone bị xóa trước khi mọi pod/region đã hết positive evidence, stale cache có thể tái xuất hiện.

### 9.7. Invalidation thất bại

Nếu event bus/Redis/region không nhận invalidation:
- ghi nhận propagation failure;
- giảm/disable positive cache theo emergency mode;
- ép online introspection cho protected/high-risk routes nếu AS khỏe;
- fail closed khi không có fresh evidence;
- kiểm từng pod/region qua probe;
- không đánh dấu incident contained cho tới khi đạt SLO hoặc có biện pháp compensating control được phê duyệt.

## 10. L1/L2/gateway invalidation theo thứ tự

| Layer | Ví dụ | Revoke action | Bằng chứng |
| --- | --- | --- | --- |
| AS token store | Token status/grant | Mark revoked/disable grant | Admin audit state |
| L1 RS cache | Caffeine/in-memory | Invalidate key/tombstone | Per-pod cache probe |
| L2 shared cache | Redis | Delete/tombstone namespace entry | Cache version/lookup result |
| Gateway/sidecar | Auth decision cache | Purge/reload policy | Synthetic endpoint deny |
| Regional cache | Regional AS/RS replica | Propagate revoke generation | Region probe |
| App session/job | Background job/session | Cancel/re-auth/revoke session | Side-effect counters |
| Downstream policy cache | Tenant/object permission | Invalidate affected decision | Domain authorization test |

Không giả định xóa Redis sẽ tự xóa Caffeine của từng pod. Cần owner và evidence cho mỗi layer.

## 11. Fail-closed và hành vi khi AS unavailable

Emergency revoke thường đi kèm tải AS tăng, network incident hoặc cache invalidation outage. RS phải biết khi nào còn fresh evidence và khi nào không.

### 11.1. Ma trận quyết định

| Cache/evidence | AS status | Hành vi |
| --- | --- | --- |
| Fresh positive, chưa có revoke signal | AS khỏe | Cho phép sau các policy/proof checks |
| Fresh positive, revoke tombstone mới hơn | AS bất kỳ | Reject |
| Positive cache hết deadline | AS trả `active:false` | Reject |
| Cache miss | AS trả `active:false` | Reject |
| Cache miss | AS 503/timeout | Fail closed |
| Cache expired | AS 503/timeout | Không dùng stale positive |
| Cache integrity error | AS chưa xác minh | Fail closed |
| Invalidation consumer lag vượt SLO | AS khỏe | Emergency mode/revalidate hoặc disable cache |
| Sender proof thiếu/sai | AS `active:true` | Reject request bound token |

### 11.2. Không fallback thành authenticated user

Anti-pattern:

```java
// SAI: AS down nhưng tự cấp quyền.
try {
    return introspector.introspect(token);
} catch (Exception unavailable) {
    return defaultAuthenticatedPrincipal("ROLE_USER");
}
```

Lỗi dependency không phải verdict token active. Không dùng `ROLE_USER`, default scope hoặc stale principal vượt policy để giữ uptime.

### 11.3. High-risk endpoints có policy riêng

Payout, account recovery, admin, key rotation hoặc export nhạy cảm có thể yêu cầu fresh introspection/strong invalidation hoặc additional step-up. Không tự áp policy “cache TTL ngắn hơn” cho mọi endpoint mà không tính AS capacity và SLO; phân loại risk theo route và threat model.

### 11.4. Circuit breaker

Circuit breaker mở khi AS lỗi có thể bảo vệ AS khỏi overload. Khi open:
- không tạo principal giả;
- dùng fresh cache chỉ khi emergency policy cho phép và không có revoke/tombstone mới;
- với protected high-risk routes, fail closed nếu không có evidence đủ mới;
- ghi `as_unavailable`/`circuit_open` low-cardinality metrics;
- không biến breaker open thành `active:false` trong audit.

## 12. Thu hồi trong multi-region và nhiều Resource Server

Một token có thể được dùng ở nhiều RS hoặc region. “Revoke ở AS primary” chưa đủ nếu RS đọc replica/cache riêng.

### 12.1. Inventory theo audience

Ví dụ:

| Resource Server | Audience | Caller alias | Region |
| --- | --- | --- | --- |
| Orders | `orders-api` | `orders-rs` | ap-southeast, eu-west |
| Billing | `billing-api` | `billing-rs` | ap-southeast, eu-west |
| Reports | `reports-api` | `reports-rs` | ap-southeast, us-east |

Probe và invalidation cần kiểm đúng caller/audience/region. Một `active:false` ở Orders không chứng minh Billing đã nhận deny event.

### 12.2. Regional replication

Kiểm:
- AS primary commit timestamp/version;
- replication lag;
- regional introspection `active` verdict;
- RS cache deadline;
- invalidation event consumer offset/lag;
- stale-fill race;
- regional failover có thể quay lại replica cũ hay không.

Không route sang replica stale chỉ để giảm RTT trong emergency revoke.

### 12.3. Cross-region event delivery

Nếu event bus bị partition:
- record affected region;
- disable local positive cache hoặc giảm trust theo emergency policy;
- query AS authoritative endpoint nếu network route đáng tin;
- nếu không có authoritative evidence mới, fail closed cho protected operations;
- sau khi partition phục hồi, replay invalidation events và verify state convergence.

### 12.4. Shared cache isolation

Nếu Redis namespace chung, cache keys phải tách issuer/caller/audience/profile/policy version. Invalidation cho Orders không được vô tình xóa nhầm hoặc giữ lại Billing entries vì key format không rõ. Test cùng token string trong hai caller contexts.

## 13. Thu hồi khẩn cấp theo loại incident

### 13.1. Một bearer access token bị lộ

1. Xác nhận issuer/RS audience và token owner qua secure workflow.
2. Revoke token tại AS.
3. Xác minh `active:false` với các RS callers liên quan.
4. Phát invalidation và evict cache/gateway.
5. Probe protected endpoints, kiểm side effect bằng 0.
6. Kiểm token có bị dùng sau thời điểm lộ không.
7. Nếu có refresh credential/grant bị ảnh hưởng, mở rộng revoke.

### 13.2. Refresh-token reuse detected

1. Đánh dấu reuse signal là security event.
2. Revoke refresh-token family/session theo AS policy.
3. Revoke access tokens của grant nếu AS hỗ trợ/contract yêu cầu.
4. Ngăn refresh tiếp tục.
5. Yêu cầu user re-authenticate qua trusted flow.
6. Kiểm token mint sau thời điểm reuse.
7. Kiểm các RS caches và jobs sử dụng access tokens đã phát hành.

### 13.3. User account compromise

1. Disable account/identity sessions ở authoritative identity system.
2. Revoke grants/families của subject theo AS capabilities.
3. Xác định client/device sessions và token audiences.
4. Revoke privileged access và refresh credentials.
5. Invalidate cache ở mọi RS.
6. Kiểm hành vi sau revoke và side effects.
7. Chỉ mở lại account sau identity recovery/step-up process.

### 13.4. Client secret/private key compromise

1. Quarantine client hoặc disable credential.
2. Rotate secret/certificate/key theo cutover policy.
3. Kiểm attacker có thể mint tokens trong exposure window không.
4. Revoke grants/token families/client-issued tokens theo risk.
5. Thu hẹp scopes/audiences/client permissions nếu cần.
6. Kiểm AS audit, token issuance và RS usage.
7. Verify old credential không còn được chấp nhận.

### 13.5. RS introspection caller credential compromise

1. Rotate RS caller credential.
2. Revoke old client credential/disable key.
3. Restrict introspection authorization của caller.
4. Kiểm AS audit và source IP/workload identity.
5. Đánh giá token metadata đã bị đọc trái phép hay không.
6. Không tự động revoke mọi user token nếu chưa có lý do.
7. Deploy secret mới, verify caller auth và retire old config.

### 13.6. AS token store hoặc revoke endpoint compromise

1. SEV-1/security incident command.
2. Contain issuance/revocation admin surfaces theo policy.
3. Preserve AS database/audit/replica evidence.
4. Xác định trust boundary bị xâm nhập.
5. Reconcile token/grant state từ authoritative records.
6. Revoke/rotate affected clients, grants và tokens theo blast radius.
7. Verify introspection consistency tại mọi RS.
8. Chỉ resume issuance sau security owner sign-off.

## 14. Emergency client/secret rotation

Revoke access tokens không thay thế rotation nếu secret cho phép mint token mới.

### 14.1. Rotation có overlap window

Một số client credentials cần overlap ngắn để deploy secret mới:
1. Tạo credential mới tại AS/secret manager.
2. Deploy sang RS/client workloads bằng secure delivery.
3. Verify authentication với credential mới.
4. Disable/revoke credential cũ.
5. Verify mọi instance đã bỏ credential cũ.
6. Kiểm logs/metrics không còn `client_auth_failed` do stale pods.
7. Kết thúc overlap theo deadline.

Trong incident compromise, overlap có thể **không an toàn**; security owner quyết định disable ngay hoặc dùng staged cutover có containment. Không giữ secret cũ lâu chỉ để tránh deploy.

### 14.2. Private-key JWT/mTLS credentials

Nếu AS caller dùng private-key JWT hoặc mTLS:
- rotate key/certificate qua trust configuration;
- kiểm JWKS/certificate propagation;
- thu hồi key/cert cũ;
- kiểm clock skew, `kid`, certificate chain;
- không log private key, assertion JWT, certificate private material;
- xác minh old identity không còn introspect/revoke sau cutover.

### 14.3. Secret rotation không tự revoke access tokens

Client secret là credential của OAuth client; access token đã cấp là một object khác. Rotate secret có thể ngăn mint token mới nhưng không nhất thiết làm access token cũ inactive. Cần revoke token/grant hoặc disable client token family theo AS policy và xác minh introspection.

## 15. Background jobs, queues và long-running requests

Một token bị revoke khi đã được dùng để khởi chạy một job có thể không tự dừng job.

### 15.1. Job đã nhận token

- Job runner có thể đã cache `Authentication`/principal.
- Message queue có thể chứa serialized credentials.
- Job có thể chạy lâu sau khi access token hết hạn/revoke.
- Batch workers có thể dùng service account token riêng.
- Downstream API có thể có cache/authorization state riêng.

Không serialize raw bearer token vào message/job state nếu có thể dùng workload identity hoặc short-lived exchange. Khi revoke, kiểm job registry và policy cancellation.

### 15.2. In-flight HTTP request

Một request đã qua authentication trước thời điểm revoke có thể đang chạy transaction. Xác định boundary:
- revoke có chặn request mới hay cả request đã auth?
- transaction commit có thể xảy ra sau revoke?
- high-risk operation có cần re-check authorization trước commit?
- idempotency/compensation có cần kích hoạt?
- side effect downstream đã được gửi chưa?

Không tuyên bố “mọi truy cập đã dừng tại thời điểm T” nếu chỉ mới ngăn các request mới.

### 15.3. Queue consumer

Nếu queue event được authorized khi enqueue:
- kiểm quyền tại enqueue và/hoặc execution theo policy;
- tránh lưu access token gốc trong payload;
- job dùng workload identity có thể revoke độc lập;
- cancellation/deny marker phải được kiểm ở consumer;
- replay/dead-letter queues cũng cần policy.

### 15.4. Long-running stream/WebSocket

HTTP authentication lúc handshake có thể không tự revalidate trong suốt stream. Với WebSocket/SSE/streaming:
- có max session lifetime;
- revalidate theo interval/risk policy;
- push disconnect/revoke events;
- close active connections khi identity/grant bị revoke;
- kiểm gateway và backend connection registries.

## 16. Emergency verification: chứng minh mọi nơi đã deny

Một revoke incident chỉ được coi là contained khi có **bằng chứng theo phạm vi**.

### 16.1. Verification matrix

| Layer | Probe | Expected |
| --- | --- | --- |
| AS authoritative store | Admin/audit query | Token/grant revoked |
| AS introspection | Caller đúng từng RS | `active:false` |
| Orders L1 | Per-pod cache lookup | Miss/tombstone/inactive |
| Orders L2 | Redis namespace | No positive entry |
| Billing L1/L2 | Per-pod/Redis | No positive entry |
| Reports L1/L2 | Per-pod/Redis | No positive entry |
| Gateway/sidecar | Protected endpoint probe | Deny |
| Regional replicas | Introspection per region | Inactive after consistency bound |
| Background jobs | Job registry/worker probe | Cancelled/re-authorized |
| Long-lived sessions | Session registry | Closed/revoked |
| Business side effects | DB/payment/export counters | No unauthorized operation |

### 16.2. Probe bằng synthetic request

Dùng harness được phê duyệt, inject credential test/secure test reference và kiểm:
- authentication result;
- authorization result;
- expected HTTP status;
- `SecurityContext`/principal absent khi inactive;
- handler không được gọi;
- DB/payment/export side effect count unchanged.

Không paste real token vào curl history, CI output hoặc probe logs. Nếu cần kiểm token-specific AS record, sử dụng protected admin console.

### 16.3. Status code không đủ

- 401 thường cho thấy bearer credential không được authenticate.
- 403 có thể là authenticated nhưng thiếu scope/role hoặc domain policy deny.
- 503 có thể cho thấy AS unavailable.
- 200 từ endpoint public/health route không chứng minh token đã bị revoke.
- Custom error mapping có thể thay đổi status.

Kiểm decision reason qua safe test hooks và side effects; không dựa một HTTP code duy nhất.

### 16.4. Mọi region/pod phải có evidence

Một canary pod deny không chứng minh mọi pods deny. Probe theo inventory:
- tất cả RS audiences;
- mọi deployment/region;
- gateway/sidecars;
- L1 cache nodes;
- background workers;
- downstream authorization caches.

Nếu inventory không đầy đủ, incident status phải ghi **containment chưa được xác minh toàn diện**.

## 17. Revoke enforcement SLO và thời gian propagation

Đặt chỉ số từ lúc AS commit revoke đến lúc mọi protected RS deny.

\[
T_{\mathrm{enforcement}} =
T_{\mathrm{AS\ commit}}
+ T_{\mathrm{event\ delivery}}
+ T_{\mathrm{cache\ invalidation}}
+ T_{\mathrm{verification}}
\]

Đây là cách chia thành phần để điều tra; thực tế có thể song song. Đo **worst relevant path**, không chỉ trung bình.

### 17.1. SLO ví dụ

| Risk class | Mục tiêu minh họa | Biện pháp có thể cần |
| --- | --- | --- |
| Low-risk read | Bounded seconds theo policy | Short positive cache + invalidation |
| Sensitive data read | Ngắn hơn low-risk | Faster invalidation/fresh introspection |
| Payment/admin/credential change | Near-immediate policy | Fresh state/strong propagation/step-up |
| AS compromise | Emergency containment | Disable issuance + force deny/reconcile |

Các mục tiêu thời gian phải do security/product owner phê duyệt; đây không phải giá trị RFC.

### 17.2. Đo p50/p95/p99 và max

Một vùng có p50 100 ms nhưng một region mất 60 giây vẫn là vấn đề nghiêm trọng. Theo dõi:
- AS commit-to-event;
- event delivery per region;
- consumer processing;
- cache eviction;
- last positive cache hit;
- first deny probe;
- maximum stale acceptance;
- retry/dead-letter counts.

### 17.3. TTL chỉ là upper bound nếu mọi nơi tuân đúng

Một positive TTL 5 giây không đảm bảo revoke lag dưới 5 giây nếu:
- cache hit refreshes TTL;
- L1 reset TTL khi hydrate từ L2;
- stale-fill race ghi entry sau revoke;
- gateway có cache khác;
- region replica stale;
- worker giữ principal trong memory;
- clock skew lớn.

Phải test absolute deadlines, event delivery và in-flight behavior.

### 17.4. Clock và ordering

Dùng timestamp/monotonic version cho event ordering. Wall-clock có thể skew giữa regions; không chỉ so `revoked_at` timestamp nếu không có clock discipline. Version/fencing token do AS cấp hoặc monotonic sequence có thể đáng tin hơn timestamp thuần.

## 18. Security audit và evidence không chứa raw token

Emergency revoke cần audit nhưng không tạo thêm nơi rò credential.

### 18.1. Audit event mẫu

```json
{
  "event": "oauth.emergency_revoke",
  "incident_id": "INC-2030-0042",
  "issuer_alias": "auth-primary",
  "scope_type": "refresh_token_family",
  "affected_resource_group": "orders,billing",
  "initiated_by_role": "security_on_call",
  "approval_reference": "SEC-APPROVAL-18",
  "result": "as_revocation_confirmed",
  "propagation_result": "all_regions_verified",
  "started_at": "2030-01-01T00:00:00Z",
  "completed_at": "2030-01-01T00:00:03Z"
}
```

Không có raw token, refresh token, secret, `sub`, email hoặc token fingerprint. `incident_id` và `approval_reference` là identifiers của hệ thống nội bộ, cũng cần access/retention policy.

### 18.2. Audit tối thiểu cần có

- Actor/role/approval và thời điểm.
- AS alias/issuer.
- Scope của hành động (token, family, grant, client, subject).
- Lý do theo taxonomy.
- Kết quả AS revoke request.
- Introspection/RS verification outcomes.
- Cache/event propagation results.
- Affected regions/RS inventory.
- Exception/compensating controls và sign-off.

### 18.3. Không ghi raw token để chứng minh revoke

AS internal record ID có thể liên kết sự kiện với token state trong protected audit store. Không đưa ID/secret đó vào general logs hoặc metrics nếu nó tạo stable tracking handle. Bằng chứng có thể là AS state transition ID và verified inactive outcome.

### 18.4. Retention và access

Incident evidence có thể chứa identity/authorization metadata. Giữ theo policy, encryption/RBAC, audit access/export và legal hold khi cần. Không upload raw dumps sang chat/ticket/third-party tools không được duyệt.

## 19. Communication trong incident

### 19.1. Internal updates

Thông báo cần trả lời:
- loại credential/grant bị ảnh hưởng;
- RS/audience/region phạm vi;
- revoke request đã gửi/chưa;
- AS state đã xác minh chưa;
- cache invalidation đã đến đâu;
- những nơi còn stale/unknown;
- protected operation có bị chặn không;
- quyết định disable client/issuance;
- ETA và owner cho bước tiếp theo.

Không đưa token string, client secret, DPoP proof hay raw log snippets.

### 19.2. Client/user communication

Nếu user phải re-authenticate hoặc client phải rotate credentials:
- giải thích hành động cần thực hiện;
- deadline/cutover window;
- endpoint/flow được phê duyệt;
- impact và retry behavior;
- support path;
- không yêu cầu họ gửi token/secret qua email/chat.

### 19.3. Status vocabulary

| Status | Ý nghĩa |
| --- | --- |
| `DETECTED` | Có dấu hiệu incident |
| `SCOPED` | Đã xác định phạm vi sơ bộ |
| `AS_REVOKE_REQUESTED` | Đã gửi request revoke |
| `AS_REVOKE_CONFIRMED` | AS authoritative state đã xác minh |
| `PROPAGATING` | Cache/regions đang nhận invalidation |
| `PARTIALLY_CONTAINED` | Một phần RS đã deny, còn nơi chưa xác minh |
| `CONTAINED` | Mọi đường được xác định đã deny theo SLO |
| `RECOVERY` | Khôi phục issuance/client sau kiểm soát |
| `CLOSED` | Evidence/postmortem/action owners đã chốt |

Không chuyển từ `AS_REVOKE_REQUESTED` sang `CONTAINED` chỉ vì endpoint trả 200.

## 20. Recovery và rollback sau emergency revoke

### 20.1. Revoke thường không rollback được như config deploy

Khi token/grant bị revoke, phát hành token mới hoặc yêu cầu re-authentication thường là cách phục hồi. Không “unrevoke” token cũ trừ khi AS có semantics rõ ràng và security owner phê duyệt; thông thường coi token đã revoke là terminal.

### 20.2. Khôi phục client

- Tạo credential mới và verify.
- Re-enable client theo staged rollout.
- Cấp grant/token mới theo least privilege.
- Kiểm audience/scope/expiry và token profile.
- Monitor issuance, introspection và error rates.
- Không restore old secret hoặc cached active entries.

### 20.3. Khôi phục cache

Chỉ bật lại positive cache khi:
- event consumer healthy;
- cache namespaces đúng;
- tombstone/version state được reconcile;
- TTL absolute deadline;
- revoke propagation SLO được chứng minh;
- AS capacity và rate budget đủ;
- no stale-fill race unresolved.

### 20.4. Rollback sai lầm cần tránh

- Rollback code về version bỏ revocation checks.
- Rehydrate Redis từ snapshot cũ có positive entries trước revoke.
- Re-enable client secret đã compromise.
- Cho phép stale active khi AS outage để tăng availability.
- Xóa tombstone để giảm cache memory trước khi TTL cũ hết.
- Dùng `permitAll`/default role tạm để chữa 401/503.

## 21. Các lỗi thường gặp trong emergency revoke

| Lỗi | Hậu quả | Cách phòng |
| --- | --- | --- |
| Chỉ gọi RFC 7009 rồi đóng incident | Cache vẫn accept token | End-to-end verification |
| Hiểu HTTP 200 là mọi RS đã deny | Sai containment status | Probe per RS/region |
| Chỉ revoke access token, quên refresh token | Attacker mint token mới | Family/grant assessment |
| Rotate client secret nhưng không revoke issued tokens | Old access tokens vẫn active | Token/grant revocation riêng |
| Revoke user grant nhưng quên service account | Workload tiếp tục access | Inventory client identities |
| Xóa Redis nhưng quên L1 | Pod vẫn dùng positive cache | Per-pod invalidation |
| Quên API gateway/sidecar cache | Edge cho request qua | Gateway owner/probe |
| Invalidation event không authenticated | Attacker giả revoke hoặc poison state | Signed/secured event |
| Event duplicate/out of order | Cache state không nhất quán | Idempotency/version/fencing |
| Stale-fill race | Positive entry tái xuất hiện | Tombstone/CAS/version |
| TTL sliding | Token stale vô hạn | Absolute deadline |
| Cache key token-only | Cross-RS/context confusion | Context-scoped key |
| AS 503 bị coi `active:false` | Sai audit/alert | Error taxonomy |
| AS 503 được coi `active:true` | Fail-open | Fail closed |
| Retry không giới hạn | AS overload | Budget/backoff |
| Revoke endpoint gọi sai issuer | Token thực vẫn active | Trusted issuer inventory |
| Probe bằng caller context sai | Kết quả không phản ánh RS | Probe per caller/audience |
| Chỉ test một pod | Region khác vẫn accept | Full inventory |
| Quên job/queue/WebSocket | Access tiếp tục qua session/job | Long-running workload plan |
| Revoke proof token nhưng cache proof | Bound-token bypass | Proof mỗi request |
| Log token trong incident ticket | Mở rộng exposure | Secure evidence workflow |
| Re-enable old secret | Compromise quay lại | Rotation/cutover verification |

### 21.1. Bốn câu hỏi bắt buộc trước khi close

1. **AS đã revoke object nào?** Token, refresh family, grant, client hay subject sessions?
2. **Ai còn có thể mint token mới?** Refresh token, client secret, device session hay compromised account?
3. **Nơi nào còn positive evidence?** L1/L2/gateway/replica/job/long-lived connection?
4. **Bằng chứng nào cho thấy mọi đường đã deny?** Probe nào, caller nào, region nào, thời điểm nào và side effect nào đã được kiểm?

## 22. Test strategy cho emergency revoke

Không nên chỉ viết unit test cho hàm `revoke()`. Cần kiểm AS semantics, cache propagation, RS filter chain và business side effects.

### 22.1. Test layers

| Layer | Mục tiêu | Ví dụ |
| --- | --- | --- |
| AS contract | RFC 7009/7662 behavior | Revoke, idempotent request, active false |
| Unit | Decision logic | Scope of revoke, TTL, tombstone precedence |
| Cache integration | L1/L2 invalidation | Redis + Caffeine + stale fill |
| Spring RS integration | Real Bearer flow | active false → 401/no principal |
| Multi-RS E2E | Caller/audience/region | Orders/Billing/Reports deny |
| Concurrency | In-flight requests | No stale refill |
| Chaos | AS/Redis/event bus outage | Fail closed |
| Operations drill | Human runbook | Approval, audit, communication |
| Security regression | No bypass | No default principal, no stale token |

### 22.2. Synthetic token fixtures

- Token strings không đại diện token production.
- AS test client credentials lấy từ test secret store cô lập.
- Test token records có issuer, audience, scope, expiry, grant/family relation.
- Fixture có thể trigger revoke và introspection inactive.
- CI output không in raw synthetic token; logs phải được sanitize.
- Dùng controllable Clock/ticker và event version deterministic.

### 22.3. Test revocation idempotency

Gọi revoke hai lần không được reactivate hoặc làm hỏng state. RFC 7009 semantics tránh tiết lộ token tồn tại; AS có thể trả success cho token đã invalid/unknown. Test observable contract thay vì kỳ vọng đúng một database transition nội bộ.

### 22.4. Test no principal/no side effect

Với revoked token:
- authentication provider reject;
- SecurityContext không có authenticated principal;
- controller/service handler không được gọi;
- DB mutation/payment/export side effect count giữ nguyên;
- logs/metrics chỉ có safe reason.

### 22.5. Test trước và sau cache expiry

- Trước revoke: token valid.
- Revoke commit.
- Ngay sau đó: invalidation event/tombstone phải chặn.
- Giả lập event delay: đo stale window tối đa.
- Tái tạo stale-fill race: không positive resurrection.
- Test cache restore/restart: tombstone/version vẫn thắng.

## 23. Ma trận 80 tình huống kiểm thử emergency revoke

Bảng này là **test requirements**, không phải tuyên bố rằng 80 automated tests đã chạy. Mỗi hàng cần có owner, test layer, fixture, expected outcome và execution evidence.

| # | Tình huống kiểm thử | Assertion bắt buộc |
| ---: | --- | --- |
| 1 | RFC 7009 revoke valid access token | AS xử lý request theo contract |
| 2 | Revoke token đã inactive | Idempotent/HTTP semantics đúng |
| 3 | Revoke token không tồn tại | Không leak existence qua response |
| 4 | Thiếu form `token` | Request bị từ chối |
| 5 | `token_type_hint` bị bỏ | AS vẫn xử lý lookup theo contract |
| 6 | Hint access nhưng token là refresh | Hint không thay actual token validation |
| 7 | Caller credentials sai | Revoke không được thực hiện trái quyền |
| 8 | Caller không có revoke permission | Reject authorization |
| 9 | HTTP 429 revoke endpoint | Bounded retry/backoff |
| 10 | HTTP 503/timeout | Reconcile state vì request có thể đã commit |
| 11 | Revoke token đúng issuer | Token state đổi tại authoritative AS |
| 12 | Gửi nhầm issuer/AS | Không đóng incident; target token vẫn được kiểm |
| 13 | Active token introspection trước revoke | `active:true` theo fixture |
| 14 | Introspection sau revoke | `active:false` sau propagation |
| 15 | HTTP 200 `active:false` | RS không tạo principal |
| 16 | HTTP 200 missing `active` | Protocol error/fail closed |
| 17 | HTTP 200 `active:"false"` string | Reject sai type |
| 18 | AS 401 caller auth failed | Không nhầm với token inactive |
| 19 | AS 503 cache miss | Fail closed |
| 20 | AS 503 cache expired | Không dùng stale positive |
| 21 | Revoke access token | Đúng access token bị inactive |
| 22 | Revoke refresh token | Refresh token không thể mint token mới |
| 23 | Refresh revoke liên quan access tokens | SHOULD behavior theo AS contract được xác minh |
| 24 | Access revoke có revoke refresh token | MAY behavior theo AS contract được xác minh |
| 25 | Revoke grant | Tất cả token liên quan theo policy bị vô hiệu |
| 26 | Revoke refresh family | Không member nào tiếp tục refresh |
| 27 | Refresh token reuse detection | Family/session bị revoke theo policy |
| 28 | Disable OAuth client | Client không thể mint token mới |
| 29 | Rotate client secret | Credential cũ bị từ chối sau cutover |
| 30 | Old access token sau secret rotation | Được revoke riêng nếu policy yêu cầu |
| 31 | RS introspection secret bị lộ | Rotate RS caller credentials |
| 32 | RS caller secret cũ sau rotation | AS từ chối caller cũ |
| 33 | User account disable | Grants/sessions bị revoke theo contract |
| 34 | Privileged client compromise | Scope/client blast radius được xử lý |
| 35 | AS admin compromise | Incident escalation/containment |
| 36 | L1 cache positive entry | Invalidation/tombstone chặn reuse |
| 37 | L2 Redis positive entry | Delete/tombstone đúng namespace |
| 38 | Gateway decision cache | Protected route deny |
| 39 | Sidecar cache | Mọi sidecar nhận invalidation |
| 40 | Multi-region cache | Tất cả regions converge |
| 41 | Same token Orders/Billing context | Cache namespace không cross-share |
| 42 | Invalidation event duplicate | Consumer idempotent |
| 43 | Invalidation event out-of-order | Version/fencing ngăn rollback state |
| 44 | Event bus partition | Emergency cache disable/revalidate policy |
| 45 | Consumer dead-letter queue | Lag/failure được alert |
| 46 | Stale-fill race | Active response cũ không ghi đè tombstone |
| 47 | Tombstone eviction sớm | Test phát hiện stale resurrection |
| 48 | L1 hydrate từ L2 sát expiry | Absolute deadline giữ nguyên |
| 49 | Sliding TTL hit | Không kéo dài positive cache |
| 50 | Redis restart/restore snapshot cũ | Reconcile tombstone/version |
| 51 | AS replica stale sau revoke | Revoke lag được đo/giới hạn |
| 52 | Failover sang replica khác | Không accept stale token |
| 53 | Request đang in-flight lúc revoke | Side-effect boundary được kiểm |
| 54 | Background job dùng token revoked | Job bị cancel/re-authorize theo policy |
| 55 | Queue message replay | Không bypass current authorization |
| 56 | WebSocket/SSE session | Revoke disconnect/revalidate |
| 57 | DPoP token active nhưng proof sai | Request reject |
| 58 | mTLS-bound token certificate sai | Request reject |
| 59 | Cache hit sender-bound token | Proof vẫn kiểm mỗi request |
| 60 | High-risk payout route | Freshness/step-up policy được áp |
| 61 | Missing Authorization header | Protected route deny |
| 62 | Revoke rồi request GET protected | 401/no principal theo contract |
| 63 | Revoke rồi request POST write | No business side effect |
| 64 | Authenticated token thiếu scope | 403/insufficient scope theo policy |
| 65 | Wrong audience sau revoke | Không tạo principal |
| 66 | Wrong issuer sau revoke | Không tạo principal |
| 67 | Expired token cùng lúc revoke | Audit phân biệt expired vs revoke nếu AS cung cấp |
| 68 | Revocation API response 200 | Không kết luận mọi RS đã deny |
| 69 | Probe bằng caller context đúng | Introspection verdict đúng RS |
| 70 | Probe bằng caller context khác | Không thay thế verification |
| 71 | Probe tất cả RS pods | Mỗi pod deny sau propagation |
| 72 | Probe tất cả regions | Không có region stale |
| 73 | Business DB side effect counter | Không có unauthorized write |
| 74 | Payment/export side effect | Không có payout/export trái phép |
| 75 | Audit event | Có actor, scope, approval, timestamps |
| 76 | Logs/metrics | Không chứa raw token/client secret |
| 77 | Incident ticket/export | Không có bearer/refresh token |
| 78 | AS caller credential rotation | Old secret không còn hoạt động |
| 79 | Recovery client/grant | Token mới least privilege; token cũ vẫn inactive |
| 80 | Post-incident replay/rollback | Cache restore không resurrect token |

### 23.1. Priority release gates

**P0:** revoke semantics, active false, caller auth, cache invalidation, stale-fill race, AS outage fail-closed, all-RS/region probes, no side effects, client/refresh family compromise.

**P1:** long-running jobs/streams, multi-region failover, event bus replay, credential rotation, proof binding và audit/communication.

**P2:** scale drills, extreme token spraying, cache restore chaos, multi-hour incident exercises. Với payment/admin systems, một số P1/P2 trở thành blocking P0 theo risk appetite.

### 23.2. Test chứng minh gì?

Một unit test tombstone PASS chứng minh **decision logic**, không chứng minh AS đã nhận revoke. Một MockMvc test dùng synthetic opaque token có thể không gọi AS HTTP. Một probe ở một pod không chứng minh tất cả region đã deny. Ghi rõ coverage từng tầng và execution evidence.

## 24. Gherkin: xử lý revoke và kiểm chứng deny

```gherkin
Feature: Emergency revocation opaque access tokens

  Scenario: Revoke một access token bị lộ
    Given AS đã cấp synthetic opaque access token T cho orders-api
    And Orders có positive cache entry cho T
    When security operator revoke T qua RFC 7009
    And AS xác nhận token state inactive
    And invalidation event tới mọi Orders pod
    Then introspection trả active false
    And GET protected Orders bị từ chối
    And không có business side effect

  Scenario: HTTP 200 revoke không tự chứng minh containment
    Given revoke endpoint trả HTTP 200 cho request T
    When incident commander kiểm tra trạng thái
    Then incident vẫn chưa là CONTAINED
    Until AS state, caches, gateways, regions và RS probes đã được xác minh

  Scenario: Refresh token bị compromise
    Given refresh token family F bị compromise
    When AS revoke refresh token và family theo policy
    Then không thể mint access token mới từ F
    And access tokens liên quan bị revoke theo AS capability
    And mọi RS cache được invalidated

  Scenario: AS outage trong lúc revoke
    Given revoke request timeout và kết quả commit chưa rõ
    When operator kiểm AS authoritative state
    Then không tuyên bố revoke confirmed
    And RS không cấp principal khi thiếu fresh evidence
    And operator reconcile request theo AS contract

  Scenario: Invalidation event bị trễ
    Given AS đã commit revoke
    And một region chưa nhận event
    When emergency propagation SLO bị vượt
    Then incident ở trạng thái PARTIALLY_CONTAINED
    And region đó disable stale positive cache hoặc fail closed
    And on-call được alert

  Scenario: Stale-fill race
    Given request A bắt đầu introspection trước revoke
    And AS trả active true cũ sau khi revoke event đã commit
    When request A hoàn thành cache write
    Then tombstone/version fencing chặn positive entry cũ
    And request B bị từ chối

  Scenario: AS 503 không bị coi là active false
    Given AS introspection trả 503
    And RS không có fresh positive evidence
    When client gọi protected API
    Then RS fail closed
    And audit ghi as_unavailable riêng inactive

  Scenario: Wrong RS caller không xác minh được revoke
    Given Orders caller đã probe active false cho T
    And Billing caller context chưa được kiểm
    When incident commander xem status
    Then Billing vẫn là NOT_VERIFIED
    And incident không được đóng toàn bộ

  Scenario: Client secret rotation không tự revoke old tokens
    Given OAuth client C có secret bị lộ và đã rotate secret
    And C đã phát hành access token T trước rotation
    When RS introspect T
    Then quyết định revoke T theo grant/client incident policy
    And không giả định secret rotation đã làm T inactive

  Scenario: Sender-constrained token vẫn cần proof
    Given AS trả active true cho token có cnf
    And current request không có DPoP/mTLS proof hợp lệ
    When RS xử lý token
    Then RS từ chối request
    And không dùng cached proof result từ request khác

  Scenario: Revoke user grant và cancel background job
    Given user grant G đã bị revoke
    And background job J còn giữ authorization context cũ
    When worker J kiểm current authorization
    Then J bị cancel hoặc re-authorize theo policy
    And không tạo side effect trái phép

  Scenario: Multi-region convergence
    Given AS primary đã commit revoke version V
    And Orders Billing Reports chạy ở nhiều regions
    When invalidation V được phát và probes chạy
    Then mọi protected path được xác minh deny
    And max revoke enforcement lag nằm trong SLO

  Scenario: Audit không chứa bearer token
    Given operator revoke một synthetic token
    When audit event được ghi
    Then audit có actor, incident id, scope và result
    And audit không chứa raw token, refresh token hoặc client secret

  Scenario: Recovery sau revoke
    Given token cũ đã bị revoke và client đã rotate credential
    When client được re-enable theo staged rollout
    Then chỉ token mới theo least privilege được chấp nhận
    And token cũ vẫn inactive

  Scenario: Rollback không khôi phục stale cache
    Given một release đã ghi tombstone cho token T
    When service rollback và Redis snapshot cũ được restore
    Then tombstone/version vẫn có precedence
    And token T không được chấp nhận lại
```

Gherkin là **đặc tả hành vi**; cần step definitions, AS test instance, cache/event harness, synthetic tokens và probes để thành executable tests.

## 25. Mẫu incident timeline và báo cáo trạng thái

### 25.1. Timeline mẫu

| Thời điểm | Event | Evidence |
| --- | --- | --- |
| T+00:00 | Phát hiện token exposure | Incident ID, source |
| T+00:02 | Incident commander/severity | Scope sơ bộ |
| T+00:04 | Revoke request gửi AS | Request reference, no raw token |
| T+00:05 | AS revoke confirmed | Protected AS audit |
| T+00:06 | Invalidation event publish | Event ID/version |
| T+00:07 | L1/L2/gateway eviction | Consumer lag/ack |
| T+00:09 | Orders/Billing probes deny | Per-region probe IDs |
| T+00:10 | Background jobs cancelled | Job counters |
| T+00:12 | Monitor attempts/reuse | Safe metrics |
| T+00:30 | Containment sign-off | Owner + evidence |
| T+24h | Post-incident review | Root cause/actions |

Các timestamp chỉ minh họa; dùng clock/monotonic ordering đã đồng bộ và giữ incident evidence theo policy.

### 25.2. Incident update template

```text
Incident ID:
Severity:
Credential category:
Issuer / AS alias:
Affected client / grant / family:
Affected audiences / RS / regions:
AS revoke status:
Introspection verification:
Cache invalidation status:
Background jobs / long-lived sessions:
Last stale-positive observation:
Protected side-effect verification:
Outstanding unknowns:
Next action / owner / deadline:
Status: DETECTED | SCOPED | AS_REVOKE_REQUESTED |
        AS_REVOKE_CONFIRMED | PROPAGATING |
        PARTIALLY_CONTAINED | CONTAINED | RECOVERY | CLOSED
```

Không thêm raw bearer token, refresh token, client secret, DPoP proof, private key hoặc raw introspection response vào template.

### 25.3. Status vocabulary

| Status | Ý nghĩa |
| --- | --- |
| `DETECTED` | Có dấu hiệu incident |
| `SCOPED` | Đã xác định phạm vi sơ bộ |
| `AS_REVOKE_REQUESTED` | Đã gửi request revoke |
| `AS_REVOKE_CONFIRMED` | AS authoritative state đã xác minh |
| `PROPAGATING` | Cache/regions đang nhận invalidation |
| `PARTIALLY_CONTAINED` | Một phần RS đã deny, còn nơi chưa xác minh |
| `CONTAINED` | Mọi đường được xác định đã deny theo SLO |
| `RECOVERY` | Khôi phục issuance/client sau kiểm soát |
| `CLOSED` | Evidence/postmortem/action owners đã chốt |

Không chuyển từ `AS_REVOKE_REQUESTED` sang `CONTAINED` chỉ vì endpoint trả 200.

## 26. Metrics và alert cho revoke operations

### 26.1. Metrics gợi ý

| Metric | Labels an toàn | Mục đích |
| --- | --- | --- |
| `oauth_revocation_requests_total` | AS alias, result, token type class | Revoke attempts |
| `oauth_revocation_confirmed_total` | AS alias, scope type | Confirmed transitions |
| `oauth_invalidation_events_total` | region, result | Event delivery |
| `oauth_invalidation_lag_seconds` | region, RS | Propagation delay |
| `oauth_cache_tombstones` | cache tier, RS | Active deny markers |
| `oauth_stale_positive_rejected_total` | RS, region | Fencing effectiveness |
| `oauth_introspection_inactive_total` | RS, AS alias | Verified inactive |
| `oauth_introspection_unavailable_total` | RS, AS alias | Dependency failures |
| `oauth_revoke_enforcement_lag_seconds` | RS, region, risk class | Commit-to-deny |
| `oauth_revocation_probe_failures_total` | RS, region, reason enum | Verification failures |
| `oauth_refresh_reuse_detected_total` | client class, result | Family compromise |
| `oauth_rs_caller_rotation_failures_total` | RS alias, environment | Credential rotation |
| `oauth_background_job_cancelled_total` | workload, result | Long-running cleanup |

Không dùng token, token hash/HMAC fingerprint, `sub`, email, `jti`, raw audience strings không giới hạn hoặc client-supplied labels.

### 26.2. Alert nên có

- Revoke event consumer lag vượt SLO.
- Một region chưa ack invalidation.
- `active:true` xuất hiện sau revoke confirmation ở probe.
- Tombstone count giảm bất thường trước TTL window.
- Cache positive hit sau expiry/tombstone.
- AS caller auth 401/403 tăng sau rotation.
- AS 429/503 hoặc timeout tăng mạnh trong emergency.
- Refresh-token reuse detected.
- Protected side effect vẫn xảy ra sau deny probe.
- Invalidation DLQ có events chưa xử lý.

### 26.3. Không alert theo raw token

Alert phải chỉ chứa incident ID, RS/region/AS alias, reason và timestamp. Không gửi raw token trong PagerDuty/Slack/email webhook; thông tin liên kết token cụ thể phải ở secure incident store.

## 27. Post-incident review

Sau containment, xác định **vì sao token bị compromise**, **vì sao revoke mất bao lâu**, và **vì sao các controls có/không hoạt động**.

### 27.1. Các câu hỏi gốc

- Token/secret lộ từ đâu: browser, gateway, logs, CI, support, code, endpoint?
- Scope/audience có quá rộng?
- Access token TTL/cache TTL có phù hợp risk?
- Refresh rotation/reuse detection có hoạt động?
- AS revoke commit mất bao lâu?
- Event bus/Redis/L1/regions có stale?
- Có stale-fill race?
- RS nào chấp nhận token sau revoke?
- In-flight requests/jobs có tạo side effects?
- Caller credentials có bị dùng trái phép?
- Logging/monitoring có lộ raw token?
- Incident được phát hiện từ đâu, có delay?
- Runbook/approval/escalation có rõ?

### 27.2. Action items có owner/deadline

Phân loại:
- immediate fix: revoke, rotate, disable unsafe logging;
- short-term: cache invalidation/fencing/TTL, tests, alert;
- medium-term: AS architecture, event consistency, token family model;
- long-term: least privilege, client inventory, workload identity, regional reliability.

Không đóng action item chỉ bằng “đã viết tài liệu”; phải có test/measurement evidence.

### 27.3. Blameless nhưng có accountability

Ghi rõ config/technical/process factors, owner remediation và due date. Không đưa raw credential vào postmortem hoặc blame một cá nhân thay vì sửa control.

## 28. Checklist trước khi tuyên bố CONTAINED

### AS/token state

- [ ] Đúng issuer/AS và đúng token/grant/family/client scope.
- [ ] RFC 7009 request đã được AS xử lý theo contract.
- [ ] HTTP 200 không bị hiểu nhầm là mọi RS đã deny.
- [ ] AS authoritative state/audit xác nhận đối tượng đã revoke.
- [ ] Introspection trả `active:false` ở caller contexts liên quan.
- [ ] Refresh-token family/grant đã được xử lý nếu có nguy cơ mint mới.
- [ ] Client/account/RS caller credentials đã được disable/rotate khi cần.
- [ ] Không còn đường cấp token mới cho attacker.

### Cache và propagation

- [ ] L1 mọi RS pods đã invalidate/tombstone.
- [ ] L2 Redis/cache namespace đã xử lý.
- [ ] Gateway/sidecar decision caches đã invalidate.
- [ ] Event bus consumer lag/DLQ trong giới hạn.
- [ ] Stale-fill race được fencing/tombstone ngăn.
- [ ] TTL absolute, không sliding refresh.
- [ ] AS replicas/regions đã converge.
- [ ] Cache restore/rollback không resurrect token.

### Resource Server và workloads

- [ ] Orders/Billing/Reports từng caller/audience đã probe.
- [ ] Mọi region/pod được kiểm theo inventory.
- [ ] Revoked token không tạo principal.
- [ ] Protected handler/DB/payment/export side effect bằng 0.
- [ ] Background jobs/queues/streams đã cancel hoặc re-authorize.
- [ ] mTLS/DPoP proof vẫn được kiểm từng request.
- [ ] AS outage không kích hoạt fallback principal.
- [ ] High-risk routes có freshness/step-up controls.

### Operations và evidence

- [ ] Incident commander/security owner sign-off.
- [ ] Incident status và timeline có evidence.
- [ ] Audit có actor/approval/scope/result/timestamps.
- [ ] Không raw token/secret trong logs/tickets/alerts.
- [ ] Revoke enforcement lag nằm trong SLO hoặc exception được phê duyệt.
- [ ] Monitoring sau containment được duy trì.
- [ ] User/client communication được thực hiện qua kênh an toàn.
- [ ] Postmortem/action owners/deadlines được tạo.
- [ ] Recovery không bật lại old credentials hoặc stale cache.

## 29. Câu hỏi tự kiểm tra

1. Revoke khẩn cấp khác logout thông thường ở điểm nào?
2. RFC 7009 và RFC 7662 giải quyết hai nhiệm vụ nào?
3. Vì sao RFC 7009 HTTP 200 không chứng minh token đã được mọi RS từ chối?
4. `token_type_hint` có bắt buộc không?
5. `active:false` có thể biểu thị những tình trạng nào?
6. Vì sao AS HTTP 503 không phải token inactive?
7. Revoke một access token có thể ảnh hưởng refresh token liên quan như thế nào theo RFC 7009?
8. Revoke refresh token có khuyến nghị gì với access tokens cùng grant?
9. Vì sao chỉ revoke access token có thể chưa đủ khi refresh token bị compromise?
10. Khi nào cần revoke grant/family thay vì một token?
11. Client secret rotation có tự revoke access tokens đã phát hành không?
12. RS introspection credential bị lộ khác user access token bị lộ thế nào?
13. Khi AS bị compromise, vì sao phải mở rộng incident command?
14. Những lớp cache nào có thể giữ `active:true`?
15. Vì sao xóa Redis không tự xóa L1 Caffeine?
16. Stale-fill race xảy ra theo trình tự nào?
17. Tombstone có vai trò gì?
18. Vì sao invalidation event cần authentication và version?
19. TTL sliding có thể làm token stale sống vô hạn ra sao?
20. Cache key cần namespace theo những context nào?
21. Vì sao cùng token string không được share principal giữa Orders và Billing?
22. AS outage và cache miss nên xử lý thế nào?
23. Khi nào cache positive còn được dùng trong emergency?
24. High-risk routes có thể cần freshness policy gì?
25. Một pod deny có chứng minh tất cả regions deny không?
26. Vì sao probe phải dùng caller/audience context đúng?
27. HTTP 401/403/503 có thể khác nhau thế nào trong verification?
28. Vì sao phải kiểm side effect, không chỉ status code?
29. In-flight HTTP request có tự dừng khi token revoke không?
30. Background job/queue có thể tiếp tục hành động sau revoke thế nào?
31. WebSocket/SSE cần cơ chế gì để phản ứng với revoke?
32. DPoP/mTLS-bound token có thể bị bypass nếu cache gì?
33. Revoke enforcement lag nên đo từ thời điểm nào đến thời điểm nào?
34. Vì sao p50 không đủ để xác nhận propagation?
35. Wall-clock skew ảnh hưởng event ordering ra sao?
36. Khi nào cần disable OAuth client?
37. RS caller secret rotation có cần revoke user tokens không?
38. Làm thế nào tránh raw token trong incident evidence?
39. Khi nào incident được chuyển `AS_REVOKE_CONFIRMED`?
40. Khi nào mới được chuyển `CONTAINED`?
41. Vì sao rollback không được restore Redis snapshot cũ?
42. Tại sao HTTP 200 revoke và `active:false` vẫn chưa đủ cho closeout?
43. Các failure modes của event bus/Redis cần test gì?
44. Làm thế nào phân biệt AS caller auth failure và user token revocation?
45. Tại sao token spray không được xử lý bằng log raw token?
46. Những metric nào cần cho emergency revoke?
47. Khi nào cần user re-authentication?
48. Postmortem nên tập trung vào những root causes nào?
49. Làm sao chứng minh mọi protected business operations đã dừng?
50. Checklist nào phải đạt trước khi tuyên bố incident đã contained?

## 30. Ghi nhớ

**Emergency revoke là quy trình chặn quyền truy cập trên toàn đường đi của token.** AS phải revoke đúng token/grant/family/client; introspection phải phản ánh `active:false`; mọi positive cache, gateway, region và worker phải nhận deny; RS phải fail closed khi thiếu fresh evidence; và đội vận hành phải chứng minh protected side effects đã dừng.

Những bất biến:

- RFC 7009 HTTP 200 không chứng minh token đã tồn tại hoặc mọi RS đã deny.
- RFC 7662 `active:false` là verdict inactive, không phải một reason code duy nhất.
- Refresh token/family/grant/client compromise có thể cho phép mint token mới nếu không containment đúng phạm vi.
- Rotate client secret không tự revoke access tokens đã cấp.
- Invalidation phải bao phủ L1, L2, gateway, sidecars, regions, jobs và long-lived sessions.
- Event cần authenticated transport, idempotency, version/fencing và tombstone.
- Không dùng stale positive evidence vượt deadline; không fallback principal khi AS outage.
- Mọi RS caller/audience/region phải được probe; status code không thay side-effect verification.
- mTLS/DPoP proof vẫn phải kiểm trên từng request.
- Incident audit/runbook không ghi raw bearer/refresh token, client secret hay proof.
- Chỉ tuyên bố `CONTAINED` khi mọi đường trong blast radius đã deny theo SLO hoặc compensating control được phê duyệt.

```text
Detect -> Classify -> Contain issuance/client
      -> RFC 7009 revoke token/family/grant
      -> Verify AS state + RFC 7662 active:false
      -> Publish authenticated invalidation/tombstone
      -> Evict L1/L2/gateway/regions
      -> Probe every RS + jobs + long-lived sessions
      -> Assert no protected side effects
      -> Monitor + audit + recover + postmortem
```

**Revoke thành công tại AS là mốc bắt đầu propagation; containment chỉ hoàn tất khi mọi đường truy cập bị ảnh hưởng đã được xác minh deny.**

### Tài liệu chuẩn và tham khảo

**OAuth và token lifecycle:**

- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revoke request, client authentication và semantics của response.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata và RS caller authorization.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access/refresh tokens, grants và client roles.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token handling và `invalid_token`/`insufficient_scope`.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): security guidance cho OAuth deployments.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client auth và certificate-bound tokens.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof-of-possession và replay protections.

**Spring, incident response và operations:**

- [Spring Security — Opaque Token Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection và resource server behavior.
- [Spring Security — Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html): authentication provider và SecurityContext.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session invalidation và lifecycle.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): credential rotation và secret handling.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): audit/logging và sensitive data.
- [NIST SP 800-61 Rev. 2 — Computer Security Incident Handling Guide](https://csrc.nist.gov/pubs/sp/800/61/r2/final): incident response lifecycle (đối chiếu phiên bản hướng dẫn hiện hành tại tổ chức).
- [Google SRE Book — Managing Incidents](https://sre.google/sre-book/managing-incidents/): incident command, communication và response.
- [OpenTelemetry — Semantic Conventions](https://opentelemetry.io/docs/specs/semconv/): telemetry labels và attributes.

*Các endpoints, clients, regions, incident IDs, JSON events, thời gian, TTL và test fixtures là ví dụ. Cần xác minh semantics revoke/family/consent theo AS implementation và hợp đồng nội bộ; không có một bulk-revoke API chuẩn duy nhất cho mọi AS. Bài STEP 4 là học liệu/runbook tham khảo, không khẳng định đã thực hiện revoke, chạy tests hoặc hoàn tất Content QA chuyên môn ở STEP 6.*

