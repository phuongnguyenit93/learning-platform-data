# Quy trình xử lý rò rỉ opaque access token trong OAuth 2.0

Một **opaque access token** bị ghi vào log, một **refresh token** bị commit lên repository công khai hoặc một header `Authorization` được gửi nhầm tới hệ thống phân tích: đó là **sự cố rò rỉ credential**, không chỉ là lỗi làm lộ dữ liệu kỹ thuật. Nếu token sử dụng kiểu **Bearer**, người có bản sao chuỗi token có thể thử truy cập Resource Server (RS) trong phạm vi quyền và thời hạn token còn hiệu lực. **Opaque** chỉ có nghĩa RS không tự đọc được claims từ chuỗi; **không làm token bị sao chép trở nên vô dụng**.

Bài **“Quy trình xử lý rò rỉ”** thuộc chương **Token leakage** trong mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Nội dung trình bày quy trình **phát hiện → xác minh → đánh giá phạm vi → cô lập → thu hồi → xác nhận RS từ chối → điều tra → phục hồi → phòng ngừa**, dựa trên cơ chế OAuth 2.0, **Token Revocation RFC 7009** và **Token Introspection RFC 7662**. Bài cũng đề cập scope, audience, expiration, refresh-token rotation, caching, fail-closed, BFF/SPA, DPoP/mTLS và điều phối trên nhiều replica.

> **Nguyên tắc quan trọng nhất:** Không kết thúc xử lý chỉ vì đã xóa token khỏi nơi rò rỉ hoặc revocation endpoint trả HTTP 200. Cần biết **token/grant nào đã được vô hiệu hóa tại Authorization Server (AS)**, **có thể còn token nào được cấp mới**, và **những Resource Server liên quan có thực sự từ chối credential cũ hay không**.

## 1. Rò rỉ token khác gì token bị khai thác?

**Token leakage** nghĩa là credential xuất hiện tại người hoặc hệ thống **không được phép tiếp cận**. **Compromise** có thể bao gồm việc kẻ tấn công chiếm được và sử dụng credential. Rò rỉ không tự chứng minh đã bị dùng; ngược lại, việc không thấy request lạ **không chứng minh token chưa bị lạm dụng**.

| Nơi rò rỉ | Ví dụ nguyên nhân | Rủi ro |
| --- | --- | --- |
| **API gateway logs** | In nguyên `Authorization: Bearer ...` | Người đọc log có thể lấy token |
| **URL / query string** | `?access_token=...` | Lọt vào browser history, proxy logs, analytics, referrer tùy ngữ cảnh |
| **Browser storage** | XSS/dependency/extension đọc token | Sao chép hoặc sử dụng AT/RT |
| **Backend APM/tracing** | Instrumentation thu HTTP headers/body | Token đi qua nhiều hệ thống phụ trợ |
| **Git repository** | Commit config hoặc request mẫu chứa token thật | Token bị fork, clone, cache |
| **CI/CD pipeline** | Lệnh debug in secrets hoặc lưu artifact | Token được nhiều job/persona đọc |
| **Ticket/chat/screenshot** | Copy-paste curl hoặc browser DevTools | Token lọt vào kênh không được bảo vệ tương ứng |
| **Token store/cache/backup** | ACL quá rộng, dump không mã hóa | Lộ đồng thời nhiều token |
| **BFF open proxy / SSRF** | BFF gắn token vào URL caller tự chọn | Token bị chuyển sang domain attacker |
| **Network misconfiguration** | TLS disabled hoặc redirect credential sai host | Token bị đọc hoặc chuyển tiếp ngoài ý định |

### 1.1. Opaque token vẫn là một credential

Ví dụ chuỗi opaque:

```text
opq_7Dk2...opaque-example-value...
```

RS thường không thể tự giải mã ra scope, subject hay expiration. Nó phải gọi AS hoặc dùng một nguồn trạng thái tin cậy. Nhưng một attacker giữ chuỗi token có thể trình:

```http
GET /v1/orders/ord-123 HTTP/1.1
Host: api.orders.example
Authorization: Bearer opq_7Dk2...opaque-example-value...
```

Nếu token còn active, đúng audience, đủ scope và không có ràng buộc người trình bổ sung, RS **có thể chấp nhận request** khi attacker biết/có quyền sử dụng chuỗi đó. Vì vậy, một opaque Bearer token không được đưa vào log chỉ vì con người “không đọc được payload”.

### 1.2. Phân loại loại credential bị lộ

| Credential | Nguy cơ trọng tâm | Hành động cần cân nhắc |
| --- | --- | --- |
| **Access token (AT)** | Truy cập API khi token còn hợp lệ | Revoke AT, đảm bảo RS deny |
| **Refresh token (RT)** | Xin access token mới từ grant | Revoke RT/family/grant, đánh giá AT đã cấp |
| **BFF session cookie** | Chiếm phiên hoặc gửi request qua BFF | Invalidate session server-side, đánh giá token liên quan |
| **OAuth client secret** | Giả danh confidential client | Disable/rotate secret, kiểm tra token issuance |
| **`private_key_jwt` private key** | Tạo client assertion giả | AS ngừng tin key cũ, đánh giá grant/token được cấp |
| **DPoP private key** | Tạo proof hợp lệ nếu có token bound | Revoke token/key binding và cấp token/key mới |
| **mTLS private key** | Giả danh certificate holder | Rotate cert/key, revoke token liên quan |
| **AS JWT signing key** | Có thể tạo JWT giả theo trust profile | Emergency key rotation/trust invalidation |
| **RS introspection credential** | Truy vấn token metadata ngoài phạm vi quyền | Rotate/revoke credential, điều tra |

**Chỉ revoke AT là không đủ nếu RT hoặc client credential cũng bị lộ**. Khi xử lý sự cố phải xác định đúng thứ bị phơi bày thay vì áp một runbook chung cho mọi token và khóa.

## 2. Xác định vai trò và nguồn thẩm quyền

| Thành phần | Quyền/hành động có trách nhiệm | Không tự bảo đảm |
| --- | --- | --- |
| **Client / SPA** | Ngừng sử dụng, xóa local token, phối hợp reauth | Xóa local không làm AS revoke bản sao attacker giữ |
| **Backend for Frontend (BFF)** | Vô hiệu hóa session, chặn refresh, quản lý token server-side | Xóa cookie không làm AT/RT tại AS inactive |
| **Authorization Server** | Quyết định active/revoked, phát hành, thu hồi token/grant | HTTP 200 không bảo đảm RS hết cache |
| **Resource Server** | Xác minh token, audience, scope, object authorization | Token active không có nghĩa caller được đọc mọi dữ liệu |
| **API Gateway** | TLS, route, token policy, deny/cache nếu được giao | Backend có thể bị bypass nếu trust boundary sai |
| **Risk/SOC service** | Phân loại và điều phối incident, phê duyệt phạm vi | Heuristic không tự là bằng chứng attacker |
| **SRE/platform** | Cache invalidation, event delivery, failover, secrets | Fail-open không phải cách hợp lệ để sửa AS outage |
| **Privacy/legal** | Đánh giá ảnh hưởng dữ liệu và nghĩa vụ thông báo | Mọi sự cố không tự có cùng deadline pháp lý |

Quyết định cho phép request vẫn phải có đủ điều kiện:

```text
ALLOW =
    trustedTokenStatusActive
    AND expectedAudienceMatches
    AND requiredScopeIsPresent
    AND expirationAndRevocationPolicyPass
    AND senderConstraintPassIfRequired
    AND principalHasResourceAndTenantPermission
```

Sự cố rò rỉ ảnh hưởng trạng thái token và nguy cơ replay, nhưng không thay thế những chính sách authorization vốn phải được RS thực thi mọi lúc.

## 3. Mục tiêu và thứ tự ứng phó

Quy trình xử lý sự cố cần đạt năm mục tiêu:

1. **Containment:** ngăn credential tiếp tục bị lộ và bị sử dụng.
2. **Eradication:** sửa nguyên nhân gốc, loại bản sao không được phép trong phạm vi kiểm soát.
3. **Verification:** chứng minh AS/RS đã áp dụng chặn theo phạm vi và thời gian yêu cầu.
4. **Recovery:** cấp lại credential/session an toàn cho client hợp lệ.
5. **Learning:** kiểm tra hành vi đã xảy ra, cập nhật control/giám sát, ngăn tái diễn.

**Không chờ điều tra xong mọi log mới revoke một token production còn quyền nhạy cảm**. Có thể tiến hành thu hồi khẩn cấp và forensics song song theo quyền hạn/quy trình của tổ chức.

### 3.1. Sơ đồ workflow

```mermaid
flowchart TD
    A["Phát hiện nguồn nghi token leakage"] --> B["Xác minh loại credential<br/>không phát tán raw token"]
    B --> C{"Credential thật và có nguy cơ?"}
    C -->|Fixture / false positive| D["Ghi nhận và điều chỉnh detector"]
    C -->|Có| E["Triage issuer, grant,<br/>audience, scope, expiry, exposure"]
    E --> F["Khóa nguồn rò rỉ<br/>và chặn session/issuance khi cần"]
    F --> G["AS revoke token / RT family / grant<br/>đúng phạm vi"]
    G --> H["Invalidate cache / authoritative deny overlay"]
    H --> I{"Các RS đã từ chối token<br/>theo SLO?"}
    I -->|Chưa| J["Xử lý cache, event, region, bypass<br/>và escalation"]
    J --> I
    I -->|Có| K["Điều tra misuse, thu dọn bản sao<br/>và lưu evidence an toàn"]
    K --> L["Cấp lại credential và phục hồi<br/>theo policy"]
    L --> M["Post-incident review và regression tests"]
```

Đây là luồng minh họa. Việc điều tra, thu dọn và khôi phục có thể diễn ra song song tùy mức độ; sơ đồ không hàm ý có thể tự động xác nhận mọi rủi ro chỉ qua một API.

### 3.2. Trạng thái quản lý nội bộ

```text
DETECTED
TRIAGED
CONTAINMENT_STARTED
REVOKE_REQUESTED
AS_REVOKE_COMMITTED
RS_DENY_VERIFIED
SOURCE_REMEDIATED
CREDENTIAL_REISSUED
CLOSED

Nếu trạng thái không chắc chắn:
  PENDING_VERIFICATION / RETRY_WITH_BOUNDS / ESCALATED
```

Đây **không phải OAuth token states chuẩn**. Không ghi `RS_DENY_VERIFIED` nếu mới nhận revocation HTTP 200 hoặc mới kiểm tra database AS.

## 4. Bước 1 — Phát hiện mà không phát tán thêm token

Các nguồn phát hiện gồm secret scanner ở repository/CI, rule phát hiện token trong logs, DLP, báo cáo của người dùng, cảnh báo AS (refresh-token reuse), RS/gateway metrics và incident ticket nội bộ.

### 4.1. Alert nên chứa reference bảo vệ

Ví dụ:

```json
{
  "eventType": "POSSIBLE_TOKEN_LEAK",
  "incidentId": "inc-example-220",
  "source": "restricted-api-log-scanner",
  "evidenceRef": "restricted-log://event-8241",
  "credentialFingerprint": "hmac-sha256:example-fingerprint",
  "firstObservedAt": "2026-12-05T02:00:00Z",
  "environment": "production",
  "confidence": "HIGH"
}
```

Đây là **định dạng minh họa**. Detector không cần gửi raw token đến Slack, chat, pager, ticket, email hoặc dashboard. Khi phải xác minh token thật, người trực ca dùng **secure lookup/registry** hoặc evidence store phân quyền.

Sai:

```text
ALERT: leaked access_token = opq_REAL_SECRET_VALUE
```

Đúng hướng:

```text
ALERT: credential exposure suspected
Incident ID: inc-example-220
Evidence: restricted reference, access requires incident role
Fingerprint: internal HMAC-derived identifier
```

### 4.2. Secret detection không đồng nghĩa xác minh compromise

Một chuỗi `opq_EXAMPLE` trong documentation có thể chỉ là fixture. Một token đã hết hạn có thể xuất hiện trong backup. Cần xác định:

- **Thật hay synthetic?** Không dùng test bằng cách gọi một API nghiệp vụ trái quyền.
- **Production hay staging?**
- **Access token, refresh token hay identifier thông thường?**
- **Có record/metadata nào ở AS?**
- **Còn hoạt động hoặc còn khả năng phát hành token mới?**
- **Nơi bị lộ public hay restricted?** Ai đã truy cập?
- **Bằng chứng đã bị sử dụng** hay chỉ có exposure?

Dùng **AS/token registry có thẩm quyền** để đánh giá, không gửi token thô tới website kiểm tra trực tuyến hoặc tool không được phê duyệt.

### 4.3. Hạn chế false positives và DoS

Một detector tự khóa mọi user chỉ vì thấy mẫu chuỗi đáng ngờ có thể bị attacker lạm dụng làm **Denial of Service**. Tách tín hiệu **confidence** và **severity**, giới hạn phạm vi hành động, xác thực nguồn cảnh báo và yêu cầu review khi tác động lớn.

## 5. Bước 2 — Triage mức độ và phạm vi ảnh hưởng

Một câu hỏi trung tâm: **nếu kẻ tấn công nắm credential này, họ có thể làm gì, trong bao lâu, với những API nào?**

| Yếu tố | Điều cần thu thập | Ý nghĩa |
| --- | --- | --- |
| **Token/grant type** | AT, RT, client secret, key | Replay một lần hay có thể cấp thêm credential |
| **Issuer/AS** | AS nào có thẩm quyền | Đúng endpoint revoke và token registry |
| **Audience** | Orders, Billing, nhiều RS? | Những API có thể bị gọi |
| **Scope** | Đọc, ghi, admin/export? | Mức tác động tối đa theo grant |
| **Expiration** | `expires_in`, `exp` hoặc policy | Cửa sổ thời gian còn lại |
| **Revocation status** | Active/revoked/expired theo AS | Có thể còn bị sử dụng không |
| **Sender binding** | Bearer, DPoP, mTLS | Chỉ lộ chuỗi có đủ để replay không |
| **Subject/tenant/client** | Ai/đơn vị nào bị ảnh hưởng | Quy mô phục hồi/điều tra |
| **Exposure surface** | Public repo, internal log, third-party analytics | Ai có khả năng sở hữu bản sao |
| **Observed use** | Tần suất, endpoint, hành vi sau leak | Ước lượng mức đã khai thác |
| **RS cache** | TTL, invalidation, stale state | Khi nào chặn thực sự |

### 5.1. Ví dụ phân loại phản ứng

| Phân loại minh họa | Tình huống | Hành động |
| --- | --- | --- |
| **Informational** | Placeholder token hoặc fixture không có quyền | Xác minh, sửa scanner/logging |
| **Medium** | AT production scope hẹp trong log nội bộ ACL quá rộng | Revoke AT, hạn chế log, kiểm tra access |
| **High** | Bearer AT còn hạn trong nguồn public/third-party | Revoke khẩn, invalidation, audit API |
| **Critical** | RT/client credential/key bị lộ hoặc có lạm dụng xác nhận | Chặn grant/issuance, rotate secrets/keys, điều phối nhiều dịch vụ |

Đây chỉ là **thang nội bộ minh họa**, không phải chuẩn thời hạn hoặc phân loại bắt buộc của OAuth.

### 5.2. Chọn scope xử lý

```text
One AT leaked, no evidence of RT compromise
    -> revoke AT
    -> verify RS deny
    -> assess session and grant risk

RT leaked or RT reuse detected
    -> block/revoke RT family or grant per AS policy
    -> evaluate all issued ATs
    -> prevent new issuance from compromised session

Client secret or client signing key leaked
    -> disable/rotate client credential
    -> inspect token issuance during exposure window
    -> revoke affected grants/tokens when necessary

AS signing key leaked
    -> emergency signing-key trust revocation
    -> evaluate all token profiles signed with that key
```

**Ưu tiên phạm vi nhỏ nhất vẫn triệt tiêu nguy cơ**; không revoke tất cả user chỉ vì một token, nhưng cũng không chỉ revoke một AT khi attacker có RT hoặc client credential để tạo token mới.

## 6. Bước 3 — Cô lập nguồn rò rỉ

Containment bao gồm **chặn tiếp tục phát tán** và **chặn tiếp tục sử dụng**.

### 6.1. Chặn phát tán

- Tắt/sửa middleware đang log nguyên `Authorization`, `Cookie`, token endpoint body.
- Hạn chế quyền truy cập log/artifact/repository/error tracker liên quan.
- Chặn gửi URL hoặc header credential tới analytics/third-party endpoint.
- Sửa open proxy/SSRF ở BFF, allowlist destination và xử lý redirect an toàn.
- Kiểm tra CDN, proxy, backup, log shipping, APM và những bản sao đã tạo.
- Bảo toàn evidence cần thiết trong **kho riêng có ACL/retention**; không xóa mù quáng mọi dấu vết trước khi quyết định forensics.

### 6.2. Chặn sử dụng

- Đánh dấu session BFF bị vô hiệu **phía server**, không chỉ xóa cookie.
- Ngăn refresh/access token issuance mới từ phiên/grant compromise.
- Yêu cầu AS revoke credential theo chính sách.
- Gửi invalidation/deny event đáng tin tới gateway/RS khi hạ tầng hỗ trợ.
- Cân nhắc temporary restriction ở API nhạy cảm khi không thể bảo đảm propagation và theo policy đã duyệt.

**Không kéo dài expiration hoặc fail open khi AS lỗi** chỉ vì cần duy trì availability.

### 6.3. Vì sao đổi mật khẩu hoặc xóa cookie chưa đủ?

Đổi password không mặc định khiến mọi AT/RT trở thành inactive, trừ khi AS/IdP hỗ trợ và policy có hiệu lực. Xóa cookie browser không ngăn một attacker đã giữ session ID hoặc OAuth AT sử dụng bản sao. Cần **vô hiệu hóa ở nơi thực sự quyết định quyền**.

## 7. Bước 4 — Revoke token qua RFC 7009

**RFC 7009 — OAuth 2.0 Token Revocation** cung cấp endpoint để client được phép yêu cầu AS thu hồi token.

Ví dụ AT:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Authorization: Basic <authorized-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=opq_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

Ví dụ RT:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.example
Authorization: Basic <authorized-client-credentials>
Content-Type: application/x-www-form-urlencoded

token=EXAMPLE_REFRESH_TOKEN&token_type_hint=refresh_token
```

Các điều kiện:

1. `token` là tham số **bắt buộc**.
2. `token_type_hint` là **gợi ý tùy chọn**, không phải bằng chứng loại token hoặc quyền thu hồi.
3. Endpoint phải được chọn từ **AS configuration tin cậy**, gửi qua HTTPS.
4. Caller được xác thực/ủy quyền theo client type và AS policy; **SPA public client không giữ client secret bí mật bằng JavaScript**.
5. Nếu SOC/risk controller thu hồi token không thuộc client của nó, dùng **AS administration/security API** có RBAC riêng khi cần; không giả mạo OAuth client.
6. Không đưa raw token vào URL, logs, telemetry hoặc message queue không bảo vệ.
7. Gắn incident/operation ID để retry có kiểm soát và audit mà không cần ghi token thô.

### 7.1. HTTP 200 từ revocation endpoint chứng minh gì?

```http
HTTP/1.1 200 OK
Cache-Control: no-store
```

Theo RFC 7009, AS có thể trả **HTTP 200** ngay cả khi token không tồn tại hoặc đã bị vô hiệu hóa. Vì vậy:

- **Không chứng minh token từng tồn tại**.
- **Không chứng minh mọi RS đã hết cached `active: true`**.
- **Không chứng minh toàn bộ AT/RT/grant có liên quan bị cascade**.
- **Không chứng minh không còn token mới được cấp trong race**.

Muốn biết token cũ thực sự bị RS từ chối, phải có **xác minh data-plane** hoặc cơ chế control-plane có bằng chứng tương ứng.

### 7.2. Thu hồi RT có tự thu hồi AT không?

Điều này phụ thuộc AS và chính sách token/grant. RFC 7009 cung cấp semantics chung; **không được giả định mọi AS cascade như nhau**.

| Hành động | Mục tiêu | Phải xác nhận thêm |
| --- | --- | --- |
| Revoke AT | Vô hiệu token dùng gọi API | RT cùng grant có còn xin AT mới? |
| Revoke RT | Ngăn RT xin AT tiếp | AT đã cấp có bị revoke theo policy? |
| Revoke grant/family | Chặn issuance từ quyền ủy nhiệm đó | AS có API/grant state quản lý đầy đủ không? |
| Disable client credential | Ngăn client authenticating bằng credential cũ | AT đã cấp có còn active? |
| Invalidate BFF session | Chặn session ID tại BFF | Token ở AS còn active không? |

Nếu AS không hỗ trợ revoke AT tức thời, cần thiết kế **RS denylist, token version check, TTL ngắn hoặc policy bù**; phải ghi nhận rõ hạn chế và kiểm thử, không tự suy từ thông báo “revoked”.

## 8. Bước 5 — Resource Server nhìn thấy revoke qua introspection

Một opaque access token thường được RS xác minh bằng **RFC 7662 Token Introspection**:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

token=opq_EXAMPLE_ACCESS_TOKEN&token_type_hint=access_token
```

Trước revoke:

```json
{
  "active": true,
  "client_id": "dashboard",
  "sub": "user-42",
  "aud": "https://api.orders.example",
  "scope": "orders.read",
  "exp": 1893456000
}
```

Sau revoke, nếu RS tra trạng thái mới:

```json
{
  "active": false
}
```

Theo RFC 7662, phản hồi introspection thành công có **`active`** kiểu JSON boolean. `aud`, `scope`, `exp` là optional theo chuẩn nhưng có thể là **điều kiện bắt buộc theo hợp đồng RS–AS**.

### 8.1. Không nhầm lỗi AS với token inactive

| Trạng thái | Diễn giải | Xử lý bảo mật |
| --- | --- | --- |
| HTTP 200 + `active: true` | Token active theo AS | Kiểm tra aud/scope/expiry/quyền |
| HTTP 200 + `active: false` | Token không active | Từ chối |
| HTTP 200 + `active: "true"` | Sai kiểu dữ liệu | Không cấp quyền |
| HTTP 200 thiếu `active` | Response sai hợp đồng | Không cấp quyền |
| Introspection HTTP 401/403 | Lỗi RS caller auth/authorization | Không cấp quyền, điều tra dependency |
| Introspection HTTP 5xx/timeout/TLS lỗi | Không có bằng chứng xác minh mới | Cache hợp lệ theo policy hoặc fail closed |
| Local authoritative deny có trạng thái mới | Đã có quyết định chặn đáng tin | Deny có ưu tiên so với cached allow |

**HTTP 200 không đồng nghĩa token active**. **AS timeout không chứng minh token bị revoke** nhưng cũng **không cho phép RS tự cho qua** khi không còn bằng chứng đủ tin cậy.

### 8.2. Không quên audience, scope, tenant và object

`orders.read` không tự cấp quyền đọc mọi order. Token đúng audience nhưng subject không thuộc tenant của `ord-999` vẫn phải bị từ chối.

```text
ALLOW =
    introspection.active === true
    AND expectedAudience in aud
    AND requiredScope in scopeSet
    AND unexpiredAndNotRevoked
    AND senderProofValidIfRequired
    AND domainPolicyAllows(subject, tenant, object)
```

Việc revoke token bị lộ không thay thế bất kỳ authorization check nào.

## 9. Bước 6 — Cache introspection và độ trễ chặn token

RS có thể cache metadata `active: true` để giảm số lần gọi AS. Điều này tạo **cửa sổ stale** sau khi token bị revoke.

### 9.1. Timeline minh họa

```mermaid
sequenceDiagram
    autonumber
    participant U as Client / Attacker
    participant RS as Orders Resource Server
    participant CA as Introspection Cache
    participant AS as Authorization Server
    participant SOC as Security Controller
    U->>RS: Bearer token T
    RS->>AS: Introspect T
    AS-->>RS: active=true
    RS->>CA: Cache active=true TTL 30s
    SOC->>AS: Revoke T
    AS->>AS: Commit revoked state
    AS-->>SOC: Revocation response
    U->>RS: Replay T sau 10 giây
    RS->>CA: Read cache
    CA-->>RS: active=true cũ nếu chưa invalidated
    Note over RS: Có thể vẫn nhận T theo cache policy
    AS-->>CA: Trusted invalidate event (nếu hỗ trợ)
    CA->>CA: Drop active entry, set deny marker
    U->>RS: Replay T
    RS-->>U: 401 - token không hợp lệ
```

**30 giây chỉ là ví dụ**, không phải khuyến nghị. Nếu hệ thống yêu cầu chặn trong 5 giây nhưng không có invalidation hoặc revalidation, cache 30 giây **không đạt mục tiêu**.

### 9.2. TTL không được vượt `exp`

```text
remaining = max(
    0,
    tokenExpSeconds - trustedNowUnixSeconds - smallSkewMargin
)

positiveTtl = min(configuredMaxPositiveTtl, remaining)
```

Nếu introspection không trả `exp`, cần TTL hữu hạn theo AS–RS contract hoặc không cache đường nhạy cảm. **Giới hạn TTL theo expiration không tự giải quyết việc revoke trước hạn**.

### 9.3. Deny overlay và stale response

Có thể dùng **authoritative deny marker** do AS hoặc security controller tin cậy phát, gắn với token handle/fingerprint an toàn. Cần đảm bảo:

- Deny mới có quyền ưu tiên cached active cũ.
- Event được xác thực và phân quyền đúng issuer/tenant.
- Event lặp/đảo thứ tự được xử lý idempotent.
- Cache entry và deny marker không bị response introspection cũ ghi đè.
- Mất event có cơ chế retry/TTL fallback.
- Không ghi raw Bearer token vào event/log.

Ví dụ race:

```text
T0: RS introspect token T, AS trả active=true.
T1: AS commit revoke T.
T2: RS nhận revoke event v42, lưu deny marker.
T3: Response active=true từ T0 đến trễ.
Expected: RS vẫn deny T, không overwrite v42.
```

### 9.4. Revoke-to-deny SLO

Định nghĩa minh họa:

```text
t_as_revoke = thời điểm AS commit revoked state
t_rs_deny  = thời điểm RS thực tế từ chối token cũ

revokeToDenyLatency(rs) = t_rs_deny - t_as_revoke
globalLatency = max(latency across in-scope RS/regions)
```

Cần đo trên **tất cả Resource Server/audience liên quan**, không chỉ endpoint introspection hoặc một region dễ truy cập.

## 10. Bước 7 — Chặn cấp token mới từ refresh token/grant

Một RT hoặc client credential bị lộ có thể tạo ra AT mới ngay cả sau khi AT cũ bị revoke.

### 10.1. Refresh-token rotation và reuse

```text
AS cấp RT1.
Client gửi RT1 hợp lệ -> AS cấp AT2 + RT2, vô hiệu RT1.

RT1 bị dùng lại:
  - Attacker có thể đang replay.
  - Hai browser tab/BFF replicas có thể gửi đồng thời.
  - Client có thể retry sau khi response RT2 bị mất.
```

Theo **RFC 9700 OAuth Security BCP**, public clients cần cơ chế chống replay RT thích hợp, ví dụ refresh token rotation hoặc sender-constraining. Nhưng **reuse không tự xác nhận danh tính attacker**.

### 10.2. Race giữa refresh và incident revoke

```text
T0: Session S nắm AT1 + RT1.
T1: Worker A bắt đầu refresh RT1.
T2: Incident controller đánh dấu S bị compromise.
T3: AS đã xử lý refresh và có thể cấp AT2 + RT2.
T4: Controller chỉ revoke RT1 cũ.
T5: AT2/RT2 có thể còn tồn tại nếu AS không cascade.
```

Giải pháp:

1. **Session/grant fencing** trong store có thẩm quyền.
2. Chặn mọi refresh mới.
3. Luồng refresh in-flight kiểm tra session version trước khi lưu token.
4. Nếu AS cấp token mới trong race, đưa vào **reconciliation/revoke** theo policy.
5. Dùng distributed coordination, CAS/transaction khi nhiều replica.
6. Không retry RT cũ vô hạn sau network timeout.
7. Xác minh AS family/grant revocation behavior thực tế.

### 10.3. Pseudocode BFF fencing

```text
function blockCompromisedSession(sessionId, incidentId):
    sessionStore.atomicallyTransition(
        sessionId,
        expectedStates = [ACTIVE, SUSPECTED],
        newState = SECURITY_BLOCKED,
        bumpVersion = true
    )

    stopNewApiRequestsAndRefreshForSession(sessionId)

    refs = protectedTokenStore.snapshotForRevocation(sessionId)
    scheduleDurableRevokeAndReconciliation(incidentId, refs)

function completeRefresh(sessionId, startingVersion, newTokens):
    current = sessionStore.read(sessionId)

    if current.status != ACTIVE or current.version != startingVersion:
        securelyRevokeOrReconcile(newTokens)
        return SESSION_BLOCKED

    if !tokenStore.compareAndSwapVersion(sessionId, startingVersion, newTokens):
        securelyRevokeOrReconcile(newTokens)
        return CONFLICT

    return newTokens.accessToken
```

Đây là pseudocode, không phải API tiêu chuẩn. Tính đúng đắn phụ thuộc AS grant state, distributed fencing, token store transaction và cách xử lý lỗi khi AS đã cấp token nhưng client mất response.

## 11. Bước 8 — Điều tra việc sử dụng trước và sau revoke

Thu hồi token chỉ **ngăn sử dụng tiếp theo** theo thời gian RS nhận trạng thái. Nó không thể tự hoàn tác những dữ liệu đã đọc hoặc các giao dịch đã commit.

### 11.1. Những mốc cần xác định

- **Earliest observed exposure**: khi nào hệ thống lần đầu quan sát token bị lộ.
- **Potential exposure window**: khoảng thời gian credential có thể đã truy cập được.
- **First confirmed misuse**: sự kiện trái phép đầu tiên được chứng minh, nếu có.
- **AS revoke commit time**: khi token/grant trở thành revoked có thẩm quyền.
- **RS first effective deny**: khi các RS thực tế bắt đầu từ chối.
- **Source containment time**: khi nguồn rò rỉ ngừng tiếp tục phát tán.
- **Credential reissuance time**: khi client nhận credential mới đúng quy trình.

Không dùng “scanner phát hiện lúc 10:00” làm bằng chứng chắc chắn “token bắt đầu lộ lúc 10:00”.

### 11.2. Dữ liệu nên xem

- Issuer, client, subject/tenant, audience, scope, expiry và grant theo nguồn đáng tin.
- Những request sau mốc exposure, route, method, response code, lượng dữ liệu, export.
- Các dấu hiệu token được trình sai audience/scope hoặc sau logout.
- Refresh-token reuse, DPoP proof replay hoặc sender-binding failures.
- Request có side effect: ghi, xóa, thanh toán, thay quyền hoặc xuất dữ liệu.
- Các đường gọi trực tiếp backend bỏ qua gateway.
- Ai có quyền đọc log/artifact bị lộ; có evidence của việc truy cập hay tải về không.
- Các request sau revoke ở các region khác nhau, đặc biệt khi cache còn active.

### 11.3. Ba mức kết luận

**Confirmed misuse** nghĩa là có bằng chứng truy cập trái phép. **Potential misuse** nghĩa credential lộ nhưng chưa đủ chứng cứ. **No observed misuse** nghĩa chưa thấy dấu hiệu trong phạm vi nguồn log và thời gian giữ dữ liệu; **không phải bảo đảm không hề bị dùng**.

Lưu chứng cứ trong kho có ACL, mã hóa, audit và retention phù hợp; tránh sao chép raw token qua ticket hoặc báo cáo phổ biến. Pháp lý/quyền riêng tư quyết định nghĩa vụ thông báo theo bối cảnh áp dụng.

## 12. Bước 9 — Sửa root cause và dọn các bản sao có thể kiểm soát

### 12.1. Trong logs/APM

- Redact `Authorization`, `Cookie`, `Set-Cookie`, token endpoint bodies.
- Dùng **allowlist fields** cho structured logs thay vì in nguyên request.
- Kiểm tra error path, debug mode, tracing SDK và response logging.
- Hạn chế quyền đọc, thời hạn lưu và bản sao ở SIEM/APM/backup.
- Đưa negative test phát hiện token thô vào CI.
- Giữ evidence tối thiểu ở khu vực phân quyền nếu cần điều tra.

### 12.2. Trong Git và build artifacts

- **Revoke credential trước**, không chờ rewrite Git history.
- Khóa quyền repo/artifact theo policy, nhưng nhớ fork/clone/cache có thể còn bản sao.
- Di chuyển credential sang secret manager; không hardcode trong code, image hoặc test fixture.
- Dọn history/artifact theo quy trình được phép.
- Áp pre-commit scanning, PR checks, CI secret masking và artifact retention.
- Đánh giá việc token cũ đã được dùng trước khi bị revoke.

**Xóa commit không thu hồi credential đã bị sao chép.**

### 12.3. Trong URL và analytics

Tránh:

```text
https://api.orders.example/orders?access_token=opq_SECRET
https://app.example/callback#access_token=opq_SECRET
```

Ưu tiên Authorization header qua HTTPS và **Authorization Code + PKCE** cho web/public client thay cho implicit flow trong ứng dụng mới. Kiểm tra history, referrer policy, redirect chain, monitoring và nơi analytics thu thập URL.

### 12.4. Trong SPA/BFF

Nếu SPA dùng `localStorage` hoặc `sessionStorage`, script cùng origin có thể đọc token khi XSS xảy ra. Memory-only giảm dấu vết lưu bền nhưng không ngăn script đang chạy sử dụng token. Nếu có backend đáng tin, cân nhắc **BFF giữ OAuth token server-side**.

BFF cũng phải bảo vệ token store, session cookie, CSRF, server logs và chống open proxy. **HttpOnly cookie không ngăn XSS gửi request thay user đang đăng nhập**.

## 13. Bước 10 — Phục hồi và cấp credential mới

Sau khi chặn credential cũ theo chính sách, client hợp lệ cần lấy credential mới qua luồng tin cậy.

| Tình huống | Hướng phục hồi |
| --- | --- |
| AT đơn lẻ bị lộ, grant/RT còn an toàn | AS có thể cấp AT mới theo grant/policy |
| RT bị lộ hoặc family bị revoke | Reauthorization hoặc flow được AS cho phép, không retry RT cũ |
| BFF session bị compromise | Invalidate session server-side, tạo session mới sau authentication phù hợp |
| OAuth client secret bị lộ | Rotate/disable secret, redeploy qua vault, audit issuance |
| `private_key_jwt` key bị lộ | Đăng public key mới với AS, ngừng tin key cũ, điều tra grants |
| DPoP/mTLS key bị lộ | Cấp key/cert mới và token mới bind key/cert mới |
| User account bị chiếm quyền | Rà soát tất cả session/grant, step-up/re-auth theo policy |

**Không “unrevoke” token cũ** sau khi đã xác nhận nó bị lộ; attacker có thể vẫn giữ bản sao. Hãy phát hành credential mới thay vì tái kích hoạt chuỗi cũ.

### 13.1. Đừng để client retry 401 vô hạn

Nếu RS trả `401 invalid_token` sau revoke:

1. Client ngừng dùng AT cũ.
2. Chỉ thử xin AT mới khi grant được phép và có cơ chế refresh hợp lệ.
3. Nếu token endpoint trả `invalid_grant`, dừng refresh và thực hiện auth flow phù hợp.
4. Không cố tăng scope khi RS trả `403 insufficient_scope`.
5. Với POST/PUT/PATCH/DELETE có side effect, chỉ retry khi idempotency/transaction policy cho phép.
6. Không log access/refresh token trong error reporting.

## 14. BFF và SPA: hai threat model khác nhau

### 14.1. BFF giữ token ở server

```mermaid
flowchart LR
    B["Browser<br/>session cookie HttpOnly"] -->|"HTTPS"| F["BFF"]
    F -->|"Bearer access token"| RS["Resource Server"]
    RS -.->|"Introspection"| AS["Authorization Server"]
    F -->|"Refresh / revoke"| AS
```

Browser không cần cầm AT/RT trực tiếp, giúp giảm nguy cơ trích xuất token từ JavaScript. Nhưng session cookie bị lộ, XSS dùng session, BFF token store bị đọc hoặc backend log token vẫn tạo sự cố.

Khi bị compromise:

- Vô hiệu hóa session server-side trước/đồng thời với revocation.
- Ngăn refresh và API requests mới từ session bị chặn.
- Revoke AT/RT/grant theo policy.
- Đảm bảo mọi instance BFF không dùng session/token store cũ.
- Kiểm tra RS denial và cấp session mới sau khi đánh giá an toàn.

### 14.2. SPA trực tiếp giữ token

Một SPA thường là **public OAuth client** dùng Authorization Code + PKCE. JavaScript đọc AT để gắn Authorization header, nên XSS/extension/dependency có thể làm lộ token.

| Nơi lưu | Đặc điểm | Hạn chế |
| --- | --- | --- |
| Memory JS | Không lưu bền qua reload | XSS đang chạy vẫn có thể dùng token |
| `sessionStorage` | Theo tab | JS cùng origin đọc được |
| `localStorage` | Lưu bền | XSS và thời gian tồn tại dài làm tăng rủi ro |
| IndexedDB | Lưu linh hoạt | JS cùng origin có thể truy cập |
| BFF server token store | Token không ở frontend JS | BFF/session/threat model vẫn cần bảo vệ |

Chỉ xóa token trong storage **không thu hồi bản sao attacker đã lấy được**. Phải phối hợp AS revoke và kiểm tra RS.

## 15. Sender-constrained token: rò chuỗi chưa chắc đủ để replay

### 15.1. DPoP theo RFC 9449

DPoP gắn AT với khóa công khai, thường thông qua `cnf.jkt`; client phải tạo proof JWT do private key tương ứng ký cho request, gồm các trường `htm`, `htu`, `iat`, `jti`, `ath` và nonce nếu yêu cầu.

| Rò rỉ | Nguy cơ |
| --- | --- |
| Chỉ chuỗi DPoP-bound AT | Attacker thường thiếu private key để tạo proof hợp lệ |
| Chuỗi AT + private key | Có thể giả holder và tạo proof đúng |
| XSS trong SPA | Có thể sử dụng key đang có trong runtime |
| RS bỏ proof validation | Toàn bộ binding bị downgrade |
| DPoP proof bị replay | RS cần kiểm tra `jti`/freshness/nonce |

Không tự giảm severity chỉ vì client khai dùng DPoP: phải xác minh **AS thật sự bind token** và **RS thật sự enforce proof**.

### 15.2. mTLS theo RFC 8705

Certificate-bound AT có thể trả metadata:

```json
{
  "active": true,
  "cnf": {
    "x5t#S256": "BASE64URL_SHA256_DER_CLIENT_CERT"
  }
}
```

RS phải so thumbprint của **client certificate đã được TLS handshake xác thực** với metadata token. Nếu token string bị lộ nhưng private key/cert còn an toàn, attacker ngoài holder có thể bị chặn. Nếu private key bị lộ, cần **rotate certificate/key và revoke token bind cert cũ**.

Với TLS termination ở gateway, backend chỉ được tin **verified client certificate context** qua kênh được xác thực. Không tin `X-Client-Cert` do browser tự khai.

### 15.3. Binding không thay thế revoke và phân quyền

Một attacker đã chiếm cả token và key vẫn có thể trình token. Sender constraint không sửa lỗi thiếu object authorization hoặc quá hạn cache introspection. Khi có key compromise, phải xử lý **cả key, token và grant** theo policy.

## 16. Nhiều Resource Server và audience

Giả sử AS cấp token:

```json
{
  "active": true,
  "aud": [
    "https://api.orders.example",
    "https://api.inventory.example"
  ],
  "scope": "orders.read inventory.read"
}
```

Nếu token bị lộ, cả Orders và Inventory có thể nằm trong phạm vi. AS revoke token có thể làm `active: false` ở introspection mới, nhưng các RS có thể đang cache metadata khác nhau.

| Thành phần | Điều phải xác minh |
| --- | --- |
| Orders region 1 | T bị từ chối sau revoke |
| Orders region 2 | Cached allow không kéo dài quá SLO |
| Inventory | Token đa audience cũng bị từ chối theo state mới |
| API gateway | Không có đường bypass backend |
| AS | T/grant/RT status đúng phạm vi |
| BFF | Không tạo token mới từ session compromised |
| Log/telemetry | Không còn raw token và có audit an toàn |

Một token khác cùng `sub` không tự nhiên bị thu hồi nếu không thuộc scope incident. Ngược lại, chỉ thử một region thành công **không chứng minh deny toàn hệ thống**.

## 17. Race condition trong incident response

### 17.1. Revoke timeout nhưng AS đã xử lý

```text
Controller -> AS: revoke T
AS commits revoked state
Network timeout before response reaches controller
```

Controller không biết chắc request thành công. Cần idempotency, retry có giới hạn và kiểm tra lại qua nguồn có thẩm quyền khi có thể. Không mở lại T hoặc session chỉ vì không nhận 200.

### 17.2. Introspection cũ đến sau deny mới

```text
RS sends introspection, AS reads active=true.
AS revokes T; RS receives authenticated DENY event.
Old active=true response arrives later.
```

**Deny/tombstone mới phải thắng**. Nếu response cũ ghi đè deny, attacker có thể tiếp tục dùng token sau revoke.

### 17.3. Refresh token được cấp mới khi session đang chặn

Một luồng refresh bắt đầu trước incident có thể được AS xử lý và phát RT mới. BFF/AS cần session fencing, versioning, distributed coordination và reconcile AT/RT mới, không chỉ revoke RT cũ.

### 17.4. Multi-region propagation gap

Một RS nhận deny event sớm, region khác vẫn dùng stale cache. Cần metric revoke-to-deny, TTL/invalidation phù hợp và fallback fail closed trên route nhạy cảm nếu mất chứng cứ xác minh.

## 18. Phân biệt HTTP errors sau containment

| Tình huống | Mã thường phù hợp | Client/RS nên làm |
| --- | --- | --- |
| AT bị revoke, introspection `active: false` | **401** + `invalid_token` khi phù hợp | Không dùng lại AT |
| Token active nhưng thiếu scope | **403** + `insufficient_scope` | Không refresh cùng scope vô hạn |
| Token active nhưng sai tenant/owner | **403/404** theo policy | Không lộ object khác tenant |
| AS introspection lỗi, cache expired | **503** nếu phù hợp | Không fail open; retry có backoff |
| RS introspection caller auth fail | Dependency/integration error | Sửa credential RS→AS |
| Revocation endpoint 200 | Operation response | Không kết luận RS global deny |
| DPoP/mTLS proof sai | **401/challenge** theo profile | Không downgrade sang Bearer |

Ví dụ Bearer challenge:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api", error="invalid_token"
Cache-Control: no-store
```

Không cung cấp cho caller ngoài thông tin điều tra nhạy cảm như nơi token bị lộ, nguồn phát hiện hoặc danh tính nghi vấn.

## 19. Pseudocode điều phối xử lý sự cố

```text
function processTokenLeak(signal):
    assert verifySignalOriginAndIntegrity(signal)
    assert responderHasAuthorizedScope(signal.issuer, signal.tenant)

    case = incidentStore.openIdempotent(signal.eventId)
    evidence = secureEvidenceStore.readRestricted(signal.evidenceRef)

    credential = authoritativeRegistry.lookupSafely(evidence)
    if credential is unconfirmed:
        case.markNEEDS_TRIAGE()
        return

    impact = riskPolicy.assess(
        credentialType = credential.type,
        exposureSurface = evidence.source,
        audience = credential.audience,
        scope = credential.scope,
        expiration = credential.expiration,
        senderBinding = credential.binding
    )

    action = approvedPolicy.decide(impact)

    if action.requiresContainment:
        sessionAndGrantControl.blockNewIssuance(action.scope)

        result = asSecurityControl.revokeOrBlock(
            credential,
            requestedScope = action.scope,
            idempotencyKey = case.id
        )

        if result uncertain:
            case.markPENDING_RECONCILIATION()

        revocationBus.publishAuthenticatedEvent(
            safeTokenRef = credential.internalReference,
            trustedStateVersion = result.versionIfKnown,
            operationId = case.id
        )

        verification.scheduleForAffectedResourceServers(
            case.id,
            credential.audience
        )

    audit.recordMetadataWithoutSecrets(case, action)
    return ACTION_STARTED_NOT_GLOBAL_DENY_GUARANTEED
```

Điểm cần bảo đảm:

- Event nguồn được xác thực, không tin user tự khai token của người khác.
- Lookup token ở AS/registry có quyền, không thử token trên API nghiệp vụ trái phép.
- Revocation API có RBAC, tenant scoping và audit.
- Với thao tác quy mô lớn cần approval phù hợp.
- Không log/store raw token ở event bus và incident ticket.
- Không báo cáo global success khi RS chưa được kiểm chứng.
- Có retry/reconciliation khi AS hoặc event bus không phản hồi.

**Đây là pseudocode kiến trúc**, không phải API chuẩn RFC 7009 hay mã production hoàn chỉnh.

## 20. Pseudocode Resource Server: từ chối token đã lộ

```text
function authorizeOrderRequest(request, route):
    token = parseExactlyOneAccessToken(request, route.expectedScheme)
    if token is missing or malformed:
        return 401

    fingerprint = HMAC(cacheFingerprintSecret, token)
    if trustedDenyOverlay.contains(fingerprint):
        return 401

    metadata = trustedIntrospectionOrUnexpiredCache(
        token,
        issuer = route.configuredIssuer,
        callerContext = route.configuredResourceIdentity
    )

    if metadata unavailable:
        return 503

    if metadata.active is not exactly boolean true:
        return 401
    if !audienceMatchesExactly(metadata.aud, route.expectedAudience):
        return 401
    if !scopeContainsExact(metadata.scope, route.requiredScope):
        return 403
    if !tokenTimeAndRevocationPolicyPass(metadata):
        return 401
    if !senderConstraintValidIfRequired(metadata, request):
        return 401

    // Có thể có revoke event đến trong lúc introspect.
    if trustedDenyOverlay.contains(fingerprint):
        return 401

    principal = buildVerifiedPrincipal(metadata)
    order = ordersStore.load(request.orderId)

    if !objectPolicy.canAccess(principal, order, route.action):
        return 403 or 404 according to concealment policy

    return ALLOW
```

Đây là ví dụ khái niệm. Hai lần check deny **không tự bảo đảm revocation tuyến tính trên mọi region** nếu state chưa đồng bộ. Các route nhạy cảm có thể cần revalidation tại điểm commit. RS phải kiểm tra audience/scope/object authorization trên mọi request, không chỉ sau sự cố.

### 20.1. Cache key và token fingerprint

```text
cacheKey = HMAC(cacheSecret, rawOpaqueToken)
         + trustedIssuerNamespace
         + introspectionCallerOrResourceContext
```

Fingerprint có thể giúp tương quan mà không xuất raw token, nhưng nếu AS dùng secret khác RS thì không tự suy ra chúng map cùng token. Cần secure registry/mapping, **không dùng fingerprint như Bearer credential**.

## 21. Kịch bản: AT bị lộ trong reverse-proxy log

Giả sử token T của user có scope `orders.read`, audience Orders và thời hạn còn 8 phút. Proxy vô tình ghi nguyên header Authorization vào hệ thống log có quyền đọc quá rộng.

| Thời điểm minh họa | Sự kiện | Trạng thái |
| --- | --- | --- |
| 10:00:00 | Proxy ghi raw token T | EXPOSED |
| 10:01:00 | Scanner phát hiện fingerprint | DETECTED |
| 10:01:10 | SOC xác minh T là credential thật, còn active | TRIAGED |
| 10:01:15 | Hạn chế log ACL, tắt header logging | SOURCE CONTAINED |
| 10:01:17 | AS commit revoke T | AS REVOKED |
| 10:01:18 | Phát cache invalidation tới RS | PROPAGATING |
| 10:01:20 | Orders region 1 từ chối T | DENIED |
| 10:01:23 | Orders region 2 từ chối T | DENIED |
| Sau đó | Điều tra request và vá cấu hình logging | INVESTIGATE / REMEDIATE |

Các mốc là **giả định giáo dục**, không phải SLA tiêu chuẩn của OAuth.

**Cần làm rõ:** Ai đã đọc log? Có token của user khác bị ghi không? Có RT cũng bị lộ không? T có audience đa RS không? Các RS cache bao lâu? Có request đáng ngờ trước/sau revoke không? Token mới có tiếp tục bị ghi log nếu chưa sửa root cause không?

## 22. Kịch bản: RT lộ trong CI artifact

Nếu artifact build chứa refresh token RT1, attacker có thể xin access token mới trong phạm vi grant còn hiệu lực.

Quy trình:

1. Restrict artifact access và sửa script đang in secrets.
2. Xác minh client/grant/tenant qua kho tin cậy.
3. Chặn token issuance theo grant/session bị compromise.
4. Revoke RT/family/grant; xem AT đã cấp có cần revoke riêng theo AS policy không.
5. Kiểm tra race RT1→RT2 và token issuance sau mốc containment.
6. Nếu client secret/private key cùng bị lộ, rotate/disable credential đó.
7. Điều tra AS token endpoint calls và API activity trong exposure window.
8. Cấp lại credential cho workload qua vault/secrets manager.
9. Kiểm thử CI logs, stdout, artifact, image layers không còn raw token.

**Không chỉ revoke RT1 nếu AS đã phát RT2 trong một refresh race mà RT2 vẫn còn hợp lệ.**

## 23. Kịch bản: SPA bị XSS lấy token

SPA dùng `localStorage` có nguy cơ script cùng origin đọc AT. Chuyển sang memory-only có thể giảm việc lưu token bền qua reload, nhưng XSS đang chạy vẫn có thể sử dụng credential.

Response gồm:

1. Chặn XSS injection point hoặc dependency bị xâm nhập.
2. Revoke AT và RT/grant nếu có khả năng lộ.
3. Invalidate session liên quan; điều phối các tab khi cần.
4. Kiểm tra dấu hiệu truy cập/ghi dữ liệu trái quyền.
5. Xác minh RS deny token cũ sau cache propagation.
6. Cấp token mới sau khi client/app đã được khắc phục an toàn.
7. Bổ sung CSP, sanitization, dependency policies và security regression tests.
8. Cân nhắc BFF để OAuth token không nằm trong JavaScript khi có backend phù hợp.

**Không phát token mới vào cùng một SPA vẫn còn XSS rồi giả định sự cố đã khắc phục**: attacker có thể lấy token mới ngay.

## 24. Kịch bản: client secret và AT cùng bị lộ

Khi log chứa cả AT và OAuth client secret, có hai đường rủi ro khác nhau:

```text
AT compromise
  -> revoke T
  -> RS deny old token

Client credential compromise
  -> disable / rotate secret
  -> review AS issuance
  -> revoke related grants/tokens if necessary
```

Việc rotate client secret **không tự làm AT cũ inactive**. Việc revoke AT **không ngăn client secret bị lộ tiếp tục xác thực** theo grant đang có.

Secret mới phải được phân phối qua secrets manager/vault, không gửi qua chat/ticket. Đảm bảo các workload cập nhật đúng credential mới và có kế hoạch ứng phó nếu cần disable secret cũ khẩn cấp gây gián đoạn.

## 25. Ma trận kiểm thử incident response

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 01 | Scanner phát hiện placeholder token | Không revoke nhầm user |
| 02 | Scanner thấy AT production có reference tin cậy | Incident được tạo và triage |
| 03 | Alert vô tình chứa raw AT | Test phát hiện, chặn phát tán |
| 04 | Token nằm trong URL/log/analytics | Nguồn lộ được phát hiện và khắc phục |
| 05 | Chỉ xóa commit nhưng token chưa revoke | Test phát hiện containment chưa đủ |
| 06 | RFC 7009 revoke AT, trả HTTP 200 | Chưa đánh dấu RS_DENY_VERIFIED |
| 07 | RFC 7009 revoke token không tồn tại | Endpoint không lộ token existence |
| 08 | Revoke RT, AS không cascade AT | Pipeline phát hiện và xử lý AT riêng |
| 09 | Revoke AT, RT vẫn hợp lệ | Grant/issuance risk được đánh giá |
| 10 | AS revoke timeout nhưng đã xử lý | Retry/reconciliation an toàn, không mở lại T |
| 11 | Introspection HTTP 200 + `active: false` | RS từ chối |
| 12 | Introspection HTTP 200 + `active: "true"` | RS không ép kiểu sai |
| 13 | Introspection thiếu `active` | RS không cấp quyền |
| 14 | Introspection HTTP 401 do RS credential sai | Không cấp quyền, báo lỗi tích hợp |
| 15 | AS introspection 5xx, cache hết hạn | Fail closed, lỗi dependency |
| 16 | Token active nhưng sai audience | RS từ chối |
| 17 | Token scope `orders.readall` khác `orders.read` | Exact scope match, từ chối |
| 18 | Token đúng aud/scope nhưng tenant khác | RS từ chối object |
| 19 | Token hết hạn nhưng positive cache còn | Không cho phép qua `exp` |
| 20 | AT bị revoke khi cache active 30 giây | Đo revoke-to-deny theo SLO |
| 21 | Deny event mới và introspection active cũ | Deny có ưu tiên |
| 22 | Response active cũ đến sau deny event | Không hồi sinh T |
| 23 | Region A đã deny, B vẫn cache active | Propagation gap được phát hiện |
| 24 | Gateway deny nhưng backend có đường bypass | Không được bypass auth |
| 25 | Event revoke từ producer không xác thực | Bị từ chối |
| 26 | Tenant A cố revoke token của tenant B | RBAC/tenant scoping chặn |
| 27 | RT1 rotation đồng thời với revoke grant | Reconcile RT2/AT2 phù hợp |
| 28 | BFF replicas refresh RT1 đồng thời | Coordination/reuse policy xử lý |
| 29 | Browser logout, BFF session store vẫn active | Test phát hiện lỗi |
| 30 | DPoP-bound AT lộ chuỗi, attacker không có key | RS từ chối proof sai |
| 31 | DPoP AT và private key cùng lộ | Revoke key-bound tokens và rotate key |
| 32 | DPoP proof sai `ath`/`htu`/`jti` | RS từ chối |
| 33 | mTLS-bound AT được gửi qua cert khác | RS từ chối thumbprint mismatch |
| 34 | Proxy tin `X-Client-Cert` từ Internet | Test phát hiện và chặn spoofing |
| 35 | Multi-audience token bị revoke | Mọi RS liên quan từ chối theo SLO |
| 36 | Token khác cùng subject ngoài scope sự cố | Không revoke ngoài policy |
| 37 | Client secret cùng AT bị lộ | Rotate secret, audit AS issuance |
| 38 | Private-key JWT client key bị lộ | AS ngừng tin key, đánh giá grants |
| 39 | AS signing key bị compromise | Emergency trust/key rollover |
| 40 | Token bị lộ trong backup còn retention | Bảo vệ backup và bảo đảm token inactive |
| 41 | Exception handler vẫn log token khi AS lỗi | Regression test chặn |
| 42 | SIEM/APM chứa raw Bearer token | Redaction và xử lý bản sao |
| 43 | Incident controller restart giữa revoke | Durable work/idempotency |
| 44 | Revocation event trùng/đảo thứ tự | Không làm sai state |
| 45 | Client nhận 401 sau revoke | Không refresh vô hạn nếu grant invalid |
| 46 | POST đã có side effect trước 401 | Không retry thiếu idempotency |
| 47 | Không thấy log misuse | Báo cáo “no observed misuse”, không khẳng định tuyệt đối |
| 48 | Token được revoke nhưng đã commit transaction | Không tuyên bố giao dịch được rollback |
| 49 | Detector gỡ risk flag sau confirmed revoke | Token không được tự un-revoke |
| 50 | RS mất event, không thể introspect, cache hết hạn | Fail closed |
| 51 | Sai cache issuer/caller/audience context | Metadata không được dùng chéo |
| 52 | Token mới cấp vào frontend chưa sửa XSS | Test phát hiện nguy cơ leak lặp |
| 53 | Token raw xuất hiện trong test snapshot | Chặn, dùng synthetic token |
| 54 | AT đã revoke nhưng queue giữ raw AT không mã hóa | Phát hiện và thay secure reference |
| 55 | UI thông báo global revoke trước khi RS deny | Test đánh dấu claim chưa đúng |

Nên kiểm thử trong môi trường được ủy quyền bằng synthetic credentials, fake clock, AS timeout, stale cache, multi-region và event reordering. **Không thử token thật bị lộ tại API ngoài quyền** để “đánh giá khả năng attacker”.

## 26. Metrics, audit và evidence

### 26.1. Chỉ số

- **Detection latency**: từ earliest observed exposure tới khi phát hiện.
- **Containment latency**: từ phát hiện tới khi session/grant/credential bị chặn.
- **Revoke-to-deny latency**: từ AS revoke commit tới RS thực sự deny.
- **Tỷ lệ RS/region đã nhận revocation** theo audience/issuer.
- **AS revocation/introspection errors**, phân biệt 401 caller auth với token inactive.
- **Cache hit/miss, stale active và invalidation failures**.
- **Refresh-token reuse/issuance sau session fence**.
- **Số token cũ bị trình lại sau revoke**, dùng fingerprint an toàn.
- **Pending reconciliation/retry tasks** và backlog quá SLO.
- **Credential exposure recurrence** sau khi đã sửa logging.
- **False positive rate** của detector để tránh khóa nhầm diện rộng.

### 26.2. Incident summary không chứa raw token

```text
Incident ID: INC-example
Credential type: OAuth 2.0 opaque Bearer access token
Environment: Production
Exposure: Gateway logs with overly broad ACL
Affected audience: Orders API
Scope: orders.read
Reference: internal token ID or restricted safe fingerprint
Containment: AS revoked token
Verification: all in-scope RS regions confirmed deny
Root cause: Authorization header logging
Remediation: redaction + CI regression test
Residual risk: documented separately with evidence limitations
```

Thông tin trong ví dụ là giả định. Token raw, RT, secret, private key và chi tiết PII không cần thiết **không được xuất vào báo cáo phổ biến**.

Duy trì chain of custody/evidence access audit khi pháp lý hoặc điều tra yêu cầu. Chỉ kết luận “không quan sát thấy misuse trong nguồn log đã kiểm tra” thay vì khẳng định không có misuse nếu telemetry không đầy đủ.

## 27. Kiểm soát phòng ngừa lâu dài

### 27.1. Token/grant design

- Giới hạn **audience và scope** tối thiểu theo API, có thể dùng resource indicators RFC 8707.
- TTL access token cân bằng bảo mật và khả năng vận hành.
- Áp refresh-token rotation hoặc sender constraint theo RFC 9700 khi phù hợp.
- DPoP/mTLS cho token nhạy cảm nếu threat model và client hỗ trợ.
- Có khả năng revoke/deny token trước expiration, không chỉ chờ token tự hết hạn.
- Thiết kế RS cache TTL/invalidation đáp ứng SLO revoke-to-deny.

### 27.2. Application

- Tránh đưa Bearer token vào URL, DOM, console và storage bền không cần thiết.
- Dùng Authorization Code + PKCE cho public client.
- Chống XSS/CSRF, kiểm soát third-party scripts và dependency.
- Đánh giá BFF nếu có backend đáng tin để giữ token khỏi JavaScript.
- Không cho BFF forward token tới URL/redirect không được allowlist.
- Không tin identity header tự khai; chặn gateway bypass.

### 27.3. Logging và CI/CD

- **Allowlist log fields**, redact credential trước khi logging/tracing.
- Kiểm thử cả success path và error path, debug mode, HTTP middleware.
- Secret scanning ở commit/PR/build artifacts/container images.
- Least privilege cho log/APM/backup và secrets manager.
- Không đưa client secrets vào repository, image hoặc environment dump.
- Diễn tập incident định kỳ với synthetic tokens và đo hiệu lực các RS.

## 28. Checklist thực hiện

1. **Phát hiện** từ nguồn có kiểm soát, không gửi raw credential vào alert.
2. **Xác minh** loại credential, môi trường, issuer và tính thật bằng kênh có quyền.
3. **Triage** audience, scope, subject/client/tenant, expiration và exposure surface.
4. **Xác định phạm vi** token, RT family, grant, session hoặc credential/key cần chặn.
5. **Ngăn phát tán**: logging, URL, repository, CI, telemetry, open proxy.
6. **Khóa session/issuance** khi compromise liên quan RT, session hoặc client credential.
7. **Revoke có thẩm quyền** theo RFC 7009 hoặc AS security API, đúng quyền caller.
8. **Không đoán cascade** của AS giữa AT, RT, grant và session.
9. **Invalidate cache/deny overlay** khi yêu cầu revoke nhanh và hạ tầng hỗ trợ.
10. **Đo RS deny** ở mọi audience/region/route được bảo vệ.
11. **Không cache active quá `exp`**, không để stale allow ghi đè deny.
12. **Fail closed** khi thiếu bằng chứng introspection hợp lệ.
13. **Kiểm tra sender constraint** và đánh giá nếu private key/certificate cũng bị lộ.
14. **Điều tra request đã xảy ra**, gồm xuất dữ liệu/giao dịch có side effect.
15. **Phân biệt evidence** với suy đoán; không coi thiếu log là bằng chứng an toàn.
16. **Bảo toàn/thu dọn bản sao** theo ACL, retention và quy trình forensics.
17. **Cấp credential mới**, không tái kích hoạt token đã bị revoke.
18. **Phòng retry lỗi**: RT rotation, 401 loops và non-idempotent POST.
19. **Thông báo** đúng người/đơn vị theo policy và nghĩa vụ áp dụng.
20. **Post-incident review**: root cause, owner, control, regression test và SLO.

**Kết luận:** Xử lý rò rỉ **opaque access token** là một quy trình xuyên **client, BFF, Authorization Server, Resource Server, gateway, cache và hệ thống giám sát**. Phải phân biệt **lộ một Bearer AT** với **lộ RT, session hoặc key**, bởi chúng tạo khả năng tấn công khác nhau. Sau khi cô lập nguồn lộ, cần thu hồi credential/grant đúng phạm vi tại AS và **kiểm chứng Resource Server thật sự từ chối** token cũ, kể cả trong tình huống cache stale, refresh race và multi-region. Việc xóa raw token khỏi Git/log hoặc nhận HTTP 200 từ revocation endpoint **chưa đủ chứng minh rủi ro đã được loại bỏ**. Một quy trình an toàn kết thúc bằng đánh giá misuse, cấp credential mới, khắc phục root cause, negative tests và số liệu revoke-to-deny rõ ràng.

### Tài liệu chuẩn tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client, AS, RS, grant, access và refresh token.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** Bearer credential, `invalid_token` và `insufficient_scope`.
- **RFC 7009 — OAuth 2.0 Token Revocation:** revocation endpoint, semantics và phạm vi thu hồi.
- **RFC 7662 — OAuth 2.0 Token Introspection:** `active`, `scope`, `aud`, `exp` và nguồn trạng thái opaque token.
- **RFC 7636 — Proof Key for Code Exchange (PKCE):** bảo vệ authorization code của public client.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** giới hạn token theo resource/audience.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** certificate-bound token.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** sender-constrained tokens và proof.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** refresh-token replay protection và OAuth security.
- **RFC 9701 — OAuth 2.0 Token Introspection with JWT Response:** signed introspection response khi triển khai.
- **NIST SP 800-61 Rev. 3 — Incident Response Recommendations and Considerations for Cybersecurity Risk Management:** tổ chức ứng phó sự cố.
- **OWASP Logging Cheat Sheet:** bảo vệ credential trong logs và telemetry.
- **OWASP Session Management Cheat Sheet:** session invalidation và cookie.
- **OWASP Cross Site Scripting Prevention Cheat Sheet:** phòng XSS và session abuse.
- **OWASP API Security Top 10:** kiểm soát object-level authorization và API security.
