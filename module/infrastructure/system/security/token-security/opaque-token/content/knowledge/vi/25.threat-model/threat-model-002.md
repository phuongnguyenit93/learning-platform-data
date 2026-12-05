# Kẻ tấn công tiềm năng trong threat model của OAuth 2.0 opaque token

## 1. Bắt đầu từ câu hỏi: ai có thể tấn công hệ thống token?

Trong OAuth 2.0, **opaque access token** là một giá trị khó đoán, không mang cấu trúc claims mà Resource Server (RS) có thể tự đọc để xác định quyền. RS thường phải hỏi **Authorization Server (AS)** qua **token introspection** (RFC 7662), sau đó kiểm trạng thái `active`, audience, scope, thời hạn và quyền truy cập tài nguyên.

Thiết kế này giúp AS có điểm kiểm soát tập trung đối với hiệu lực token và thu hồi, nhưng **không có nghĩa token không thể bị đánh cắp, replay hoặc bị lạm dụng**. Giá trị opaque có thể hoàn toàn không tiết lộ nội dung mà vẫn là một **bearer credential**: ai sở hữu nó có thể thử gọi API được cấp quyền, trừ khi có ràng buộc người gửi hoặc kiểm soát khác.

Khi lập **threat model**, câu hỏi “kẻ tấn công là ai?” cần chính xác hơn câu trả lời “hacker Internet”. Một đối tượng có thể là:

- Người ngoài chưa đăng nhập nhưng tìm cách lấy token từ log hoặc mạng.
- Người dùng đã đăng nhập, cố truy cập tài nguyên của người dùng khác.
- Một ứng dụng OAuth Client hợp pháp đã bị compromise hoặc có chủ đích độc hại.
- Một **Resource Server** đáng tin ở một audience nhưng cố dùng token ở audience khác.
- Một nhà vận hành, administrator hoặc nhà thầu có quyền xem logs, cache hoặc secret.
- Một thành phần hạ tầng bị chiếm: gateway, CI/CD, DNS, reverse proxy, Redis, database hoặc AS instance.
- Một bot gây quá tải introspection để làm hệ thống xác minh token gián đoạn.

Mỗi nhóm có **năng lực, vị trí trong trust boundary và mục tiêu khác nhau**. Cần mô tả họ có thể **đọc gì, sửa gì, gửi request tới đâu và giả danh được ai**; sau đó mới chọn biện pháp giảm thiểu.

Bài học thuộc chương **Threat model**, đề mục **Kẻ tấn công tiềm năng**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bối cảnh bao gồm cơ chế opaque token, khác biệt với JWT, xác minh qua introspection, quản lý scope/audience/expiration/revocation/caching và khả năng chịu lỗi.

> **Nguyên tắc:** **Threat actor là mô hình năng lực, không nhất thiết là một loại người.** Một Client hợp pháp có thể trở thành điểm xâm nhập; một insider có quyền quản trị vẫn có thể vượt chính sách; một cuộc tấn công có thể chuyển qua nhiều nhóm năng lực khi leo thang.

## 2. Kết quả cần đạt sau bài học

Người học cần có thể:

1. Liệt kê tài sản cần bảo vệ trong luồng OAuth 2.0 và những trust boundaries liên quan.
2. Phân loại kẻ tấn công theo **điểm đặt chân**, **đặc quyền** và **tài sản đã chiếm**, không chỉ theo nhãn “external/internal”.
3. Phân biệt token theft, Bearer replay, refresh-token reuse, token substitution, privilege escalation và DoS.
4. Xác định các biện pháp scope, audience, sender constraint, introspection, rotation và revocation **chặn được loại năng lực nào**.
5. Nhìn ra các điểm giả định sai như “opaque token không đọc được nên không thể bị lộ”, “`active=true` là đủ” hoặc “API Gateway đã auth nên backend không cần kiểm”.
6. Xây kịch bản có **điều kiện tiên quyết → đường đi → hành động → tác động → bằng chứng → kiểm soát**.
7. Đề xuất kiểm thử, logging, cảnh báo và ứng phó sự cố dựa trên **risk level** và blast radius.

## 3. Phạm vi hệ thống mẫu và sơ đồ luồng tin cậy

Giả sử một nền tảng Tasks và Billing có:

- **Authorization Server (AS):** `https://auth.example.com`.
- **OAuth Client:** Web BFF `tasks-web-bff`, mobile `tasks-mobile`, service `report-worker`.
- **Resource Server:** Tasks API `https://tasks-api.example.com` và Billing API `https://billing-api.example.com`.
- **Token store có thẩm quyền:** lưu trạng thái opaque access/refresh token, grant, expiry và revoke.
- **Cache:** token-store cache ở AS và introspection cache ở RS/gateway.
- **Kênh quản trị:** admin API thu hồi session/grant/token theo quyền.

```mermaid
flowchart LR
    U[Resource Owner / User] --> CL[OAuth Client Web / Mobile / BFF]
    CL -->|Authorization / Token request| AS[Authorization Server]
    AS --> DB[(Authoritative Token & Grant Store)]
    AS --> K[(AS Token Cache)]
    CL -->|Opaque Bearer Access Token| GW[API Gateway]
    GW --> TASKS[Tasks Resource Server]
    GW --> BILL[Billing Resource Server]
    TASKS -->|Introspection| AS
    BILL -->|Introspection| AS
    TASKS --> RC[(RS Introspection Cache)]
    BILL --> BC[(RS Introspection Cache)]
    SEC[Security Admin] --> M[Admin Management API]
    M --> AS
    EXT[Potential Attacker] -.->|Web / Client / Credential / Service paths| CL
    EXT -.->|Malicious request| GW
```

Đường nét đứt chỉ **điểm có thể bị lợi dụng**; kẻ tấn công không tự có quyền truy cập database hoặc admin API. Một threat model phải gắn mỗi đường đi với **điều kiện tiên quyết** cụ thể.

### 3.1. Các giả định phải ghi rõ

Ví dụ mô hình ban đầu:

| Giả định | Điều cần xác minh |
|---|---|
| Tất cả token endpoint và introspection dùng TLS. | Có proxy/edge nào terminate TLS không, upstream TLS được bảo vệ thế nào? |
| Access token opaque có entropy đủ lớn. | Token generator có dùng CSPRNG, không chứa ID đoán được? |
| RS chỉ tin AS đã cấu hình. | Có thể thay introspection URL bằng đầu vào từ Client không? |
| Mỗi API có expected audience rõ. | Gateway/backend có kiểm `aud` đúng route/issuer không? |
| RS cần caller authentication tại introspection. | Credential RS được phân quyền, rotate và không lộ? |
| Refresh token rotation có state atomic. | Multi-node/failover có thể double-consume RT không? |
| Cache có TTL và invalidation. | Revoke đã commit bao lâu mới tới mọi RS? |
| Admin API giới hạn tenant và target. | Có lỗ hổng IDOR/BOLA hoặc shared superadmin credential không? |

Nếu một giả định chưa được xác nhận, đánh dấu **UNKNOWN** thay vì tự coi nó là kiểm soát đã tồn tại.

## 4. Tài sản mà kẻ tấn công muốn lấy hoặc điều khiển

| Tài sản | Giá trị đối với attacker | Ảnh hưởng nếu bị lộ/chỉnh sửa |
|---|---|---|
| **Opaque access token** | Gọi RS trong thời hạn và quyền đã cấp. | Truy cập API trái phép, lộ dữ liệu hoặc thao tác nghiệp vụ. |
| **Refresh token** | Xin access token mới nhiều lần nếu AS chấp nhận. | Duy trì quyền truy cập dài hơn lifetime một access token. |
| **Authorization code** | Đổi lấy token nếu vượt được các ràng buộc Client/PKCE/redirect. | Chiếm một grant trong cửa sổ code còn hiệu lực. |
| **Client secret/private key/certificate** | Giả danh confidential Client tại AS. | Xin token mới, phá tách biệt giữa dịch vụ. |
| **DPoP private key hoặc mTLS private key** | Cung cấp proof of possession. | Vượt ràng buộc sender khi đi kèm token bị đánh cắp. |
| **AS token/refresh-family state** | Quyết định token active/revoked/current. | Hồi sinh token đã revoke, tạo successor hoặc sửa quyền. |
| **Audience/scope/subject/tenant metadata** | Xác định quyền của token. | Cross-API, cross-tenant hoặc privilege escalation nếu bị sửa sai. |
| **Introspection credential và endpoint** | Hỏi AS về trạng thái token, có thể truy cập metadata theo quyền. | Lộ metadata, tăng tải AS, giả quyền RS hoặc tạo oracle. |
| **AS/RS cache và invalidation** | Bản sao của quyết định bảo mật. | Stale `active=true` sau revoke hoặc cache poisoning. |
| **Audit/telemetry** | Biết token nào được dùng, route, principal và sự cố. | Lộ credential, xóa dấu vết, phá điều tra hoặc tạo false alarms. |
| **Admin session và management privilege** | Revoke/disable Client, grant hoặc user. | Phá tính sẵn sàng hoặc che dấu chiếm đoạt. |
| **Dữ liệu nghiệp vụ ở RS** | Mục tiêu cuối: tasks, invoices, payments, reports. | Đọc, thay đổi hoặc xóa dữ liệu ngoài quyền. |

### 4.1. Tính bí mật, toàn vẹn và sẵn sàng

- **Confidentiality:** không cho kẻ tấn công đọc raw token, secret hoặc dữ liệu nghiệp vụ.
- **Integrity:** không cho sửa token state, audience, scope, authorization decision hoặc audit.
- **Availability:** không để tấn công làm token endpoint/introspection/RS tê liệt, nhưng cũng không hy sinh bảo mật bằng **fail open**.
- **Accountability:** ghi nhận ai yêu cầu, ai được phép, lần nào đã bị chặn, và việc thu hồi có hiệu lực hay chưa.

Cần xem **revocation correctness** và **khả năng điều tra** là thuộc tính bảo mật, không chỉ latency/uptime.

## 5. Trust boundaries quan trọng

**Trust boundary** là ranh giới nơi dữ liệu chuyển từ bên ít tin cậy sang bên có quyền quyết định bảo mật.

| Ranh giới | Dữ liệu vượt ranh giới | Kịch bản tấn công |
|---|---|---|
| Browser/mobile → Client backend | Cookie phiên, redirect, authorization code, proof, request. | XSS, CSRF, code interception, token theft. |
| OAuth Client → AS token endpoint | Grant, Client authentication, refresh token. | Secret theft, wrong Client binding, refresh replay. |
| Client → RS/Gateway | Bearer/DPoP access token, route, tenant input. | Token replay, token substitution, request forgery. |
| Gateway → Backend RS | Verified identity/claims context, forwarded headers. | Giả header, bypass gateway, confused deputy. |
| RS → AS introspection | Token và RS credential. | Introspection oracle, stolen RS secret, AS outage. |
| AS → token store/cache | Token digest, state, scope/audience, revoke markers. | State tampering, stale read, cache poisoning. |
| AS → RS introspection response | `active` và metadata được phép. | Thiếu `aud`, sai issuer, cache mixing, response tampering. |
| Admin → management API | Quyền đặc biệt và target cần revoke. | IDOR, cross-tenant, privilege abuse. |
| CI/CD/operator → production | Bản build, secrets, config, roles. | Supply-chain compromise, malicious deployment. |

**Không có ranh giới nào tự đáng tin chỉ vì chạy trong mạng nội bộ.** Một backend RS bị compromise có thể làm giả headers hoặc gọi thẳng service nội bộ nếu segmentation và service identity yếu.

## 6. Phân loại theo năng lực thay vì chỉ theo “external/internal”

Một actor có thể thay đổi nhóm khi xâm nhập thành công. Sử dụng bảng capability để cập nhật threat model theo từng bước.

| Profile | Quyền ban đầu | Có thể thử làm gì? | Không được mặc định có |
|---|---|---|---|
| **A0 — Anonymous Internet attacker** | Gửi request công khai tới endpoints. | Dò cấu hình lỗi, abuse API, fuzz token, DoS. | Token, Client secret, DB access. |
| **A1 — Authenticated low-privilege user** | Có user session/access token quyền thấp. | Horizontal/vertical privilege escalation, IDOR, scope abuse. | Quyền admin hay token của user khác. |
| **A2 — Stolen Bearer access token holder** | Có raw access token còn hạn. | Gọi audience được cấp trong scope; thử replay ở RS khác. | Refresh token, Client key, quyền mở rộng. |
| **A3 — Stolen refresh token holder** | Có refresh token của một Client/grant. | Thử refresh/replay/rotation race. | Confidential Client credential hoặc sender key nếu chưa chứng minh. |
| **A4 — Compromised OAuth Client runtime** | Điều khiển browser JS, mobile app hoặc BFF process. | Đọc token trong runtime, gửi request, đánh cắp storage. | AS DB hoặc quyền Client khác. |
| **A5 — Malicious/compromised RS** | Được nhận token cho một resource hoặc có credential introspection. | Exfiltrate Bearer token, probe metadata, token substitution. | Audience khác, AS admin privilege. |
| **A6 — Insider/operator** | Có quyền log, cache, CI/CD hoặc cấu hình một phần. | Copy secret, sửa routing, đọc audit, phát hành build. | Toàn quyền AS nếu role không cho phép. |
| **A7 — Compromised AS/token store** | Sửa trạng thái/phát token hoặc cấu hình ở phạm vi đã chiếm. | Mint/revoke/restore tokens, sửa metadata, che dấu audit. | Không tự vượt được mọi ranh giới bên ngoài nếu có kiểm soát độc lập. |
| **A8 — Network/intermediary adversary** | Kiểm soát một proxy, TLS terminator, DNS hoặc đường truyền cụ thể. | Ghi token nếu có điểm giải mã, sửa headers, retry/replay. | Phá TLS end-to-end đúng thiết kế nếu không có khóa hoặc điểm kết thúc. |
| **A9 — Resource exhaustion attacker** | Tạo lưu lượng lớn hoặc nhiều token rác. | Introspection amplification, cache flood, retry storm. | Credential hợp lệ nếu không có bước chiếm đoạt. |

Mỗi profile là một **giả thuyết kiểm thử**, không phải xác nhận rằng kẻ tấn công đã có năng lực đó. Ví dụ A0 có thể trở thành A2 sau khi tìm được raw token trong log công khai; lúc đó phạm vi rủi ro thay đổi.

## 7. Attacker A0 — Người ngoài chưa xác thực

### 7.1. Điểm vào

- Public authorization/token/introspection endpoints nếu triển khai Internet-facing.
- RS routes và API Gateway công khai.
- Public configuration, redirect URI hoặc metadata sai.
- API không rate limit, errors tiết lộ Client ID/token tồn tại.
- Debug endpoints, asset build và log vô tình public.

### 7.2. Năng lực thực tế

Một người ngoài có thể gửi **request tùy ý** và quan sát response. Họ có thể thử token ngẫu nhiên, sai headers, malformed JSON, CSRF trên app hoặc tấn công vào thư viện nhận request. Nhưng nếu access token được sinh bằng CSPRNG với entropy đủ mạnh, **brute-force đoán token không phải đường tấn công khả thi** chỉ vì token là opaque.

### 7.3. Kịch bản

```http
GET /v1/tasks HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer random-guess-placeholder
```

RS phải từ chối khi không có token hợp lệ. Nếu RS gọi introspection cho mọi chuỗi rác, attacker có thể tạo **load amplification** ngay cả khi không đoán trúng token nào.

### 7.4. Biện pháp kiểm soát

- Token entropy mạnh và không lộ dữ liệu dự đoán trong giá trị.
- Giới hạn độ dài header/body, rate limiting, timeout, circuit breaker.
- RS dùng issuer/introspection endpoint **đã cấu hình**, không lấy URL từ request.
- Không phân biệt chi tiết “token ID tồn tại nhưng bị thu hồi” với “token chưa tồn tại” trong response công khai.
- Không cache vô hạn negative results do attacker gửi hàng triệu token khác nhau.
- Lỗi AS/DB phải được phân loại **INDETERMINATE**, không trả `active=true` khi không xác minh được.

## 8. Attacker A1 — Người dùng hợp lệ nhưng có ý định vượt quyền

Một người dùng có thể sở hữu access token **hoàn toàn hợp lệ**, đã introspect `active=true` và có audience đúng. Rủi ro là họ dùng token đó để truy cập **tài nguyên không thuộc quyền**.

### 8.1. Horizontal privilege escalation

Ví dụ người dùng `user-42` có scope `tasks:read`:

```http
GET /v1/tasks/task-owned-by-user-77 HTTP/1.1
Host: tasks-api.example.com
Authorization: Bearer opq_user42_demo
```

Nếu RS chỉ kiểm `active=true` và `scope=tasks:read` rồi cho đọc mọi task, attacker là user đã đăng nhập có thể xem dữ liệu người khác. Đây là **IDOR/BOLA**; scope không thay thế **object-level authorization**.

### 8.2. Vertical privilege escalation

Một user thường cố gọi endpoint admin như `DELETE /v1/admin/users/77` hoặc API billing write. Token của họ có thể đúng issuer nhưng thiếu scope/role/policy. RS phải kiểm quyền theo operation, không dựa vào sự tồn tại của token.

### 8.3. Cross-tenant misuse

Nếu API lấy `tenant_id` từ header `X-Tenant-ID` và dùng nó làm nguồn sự thật, một user tenant A có thể thử đặt `tenant-B`. RS phải dựa trên **tenant membership đã xác minh** cùng object ownership, không tin Client tự định nghĩa tenant.

### 8.4. Kiểm soát

- Introspection/verification đầy đủ **issuer, audience, expiration, scope**.
- Authorization trên **action + resource + subject + tenant + context**.
- Query DB có tenant boundary và object-level checks.
- Không làm lộ sự tồn tại tài nguyên cross-tenant qua errors quá chi tiết.
- Test positive/negative theo từng role, tenant và object ID.

**Bài học:** Không phải mọi kẻ tấn công cần đánh cắp token. **Người dùng hợp lệ có thể là attacker khi cố dùng quyền thấp để vượt ranh giới nghiệp vụ.**

## 9. Attacker A2 — Người sở hữu Bearer access token bị đánh cắp

Opaque token có thể không đọc được bằng Base64 hay JSON parser, nhưng **raw bearer token vẫn đủ để thử truy cập RS** trong thời hạn và phạm vi token được cấp.

### 9.1. Đường lộ phổ biến

- Header `Authorization` bị ghi nguyên vào access logs, APM, error trace.
- Proxy/observability collector nhận request headers và lưu sai retention.
- XSS hoặc malicious dependency trong browser.
- Mobile backup, crash log hoặc clipboard.
- BFF memory dump, container env/config, CI artifacts.
- Redirect/referrer hoặc query string do ứng dụng tự đặt token sai cách.
- Người có quyền đọc cache/session store và lấy token chưa được bảo vệ.

### 9.2. Kịch bản tác động

```mermaid
sequenceDiagram
    autonumber
    participant V as Legitimate Client
    participant L as Log / Runtime Exposure
    participant A as Attacker holding Bearer token
    participant RS as Tasks Resource Server
    participant AS as Authorization Server
    V->>RS: API request với Bearer token T
    RS-->>L: Logging sai chứa raw Authorization header
    A->>L: Lấy T do lộ log/quyền đọc
    A->>RS: API request với Bearer T
    RS->>AS: Introspect T nếu cache miss
    AS-->>RS: active=true, aud=Tasks, scope=tasks:read
    RS-->>A: Kết quả nếu policy chỉ dựa vào bearer và quyền được cấp
```

Nếu T là **Bearer-only access token**, `active=true` không chứng minh người trình T là Client đã nhận token ban đầu. AS đang xác minh trạng thái **token**, không xác minh danh tính người đang cầm token ở RS.

### 9.3. Giới hạn kẻ tấn công

- T phải còn active và chưa hết hạn/revoked.
- T chỉ được RS cho phép khi đúng **audience, scope và object policy**.
- Nếu T được sender-constrained (DPoP/mTLS) và kẻ tấn công không có khóa/chứng chỉ, việc sử dụng có thể bị chặn.
- Không suy từ việc có access token rằng attacker có refresh token hoặc Client secret.

### 9.4. Phòng vệ

Không log raw token; TLS trên mọi hop; giảm token lifetime theo rủi ro; giới hạn audience/scope; DPoP/mTLS binding khi phù hợp; revoke nhanh và đo cache lag; phân quyền logs, telemetry và secret store; phát hiện sender behavior bất thường nhưng không dựa vào IP duy nhất.

## 10. Attacker A3 — Người sở hữu refresh token bị đánh cắp

**Refresh token** nguy hiểm vì nó có thể được dùng để xin access token mới. Phạm vi tấn công phụ thuộc Client type, ràng buộc với grant và trạng thái rotation.

### 10.1. Với public Client

Public Client không có static client secret có thể giữ bí mật như backend confidential. Kẻ trộm refresh token có thể thử `grant_type=refresh_token` nếu không có sender constraint hoặc biện pháp khác.

Theo **RFC 9700**, nếu AS cấp refresh token cho public Client, nó phải áp dụng **refresh token rotation hoặc sender-constrained refresh token** để phát hiện/giảm replay theo profile bảo mật.

### 10.2. Với confidential Client

Một refresh token bị lộ **chưa chắc đủ** để gọi AS thành công nếu Client authentication bắt buộc và attacker chưa có client secret/private key/certificate. Tuy nhiên, không được coi “có Client secret” là bất khả xâm phạm: token và credential có thể cùng lộ qua BFF/server compromise.

### 10.3. Rotation và reuse

```text
RT-A: CURRENT
Legitimate refresh RT-A -> RT-B, RT-A: CONSUMED
Attacker refresh RT-A -> AS thấy token đã consumed
```

Khi AS phát hiện RT-A được trình lại, đó là **protocol reuse**, không tự chứng minh attacker vì network retry/concurrent Client cũng có thể gây sự kiện. Chính sách có thể thu hồi **cả family** để chặn bên không biết là hợp lệ.

### 10.4. Grace period là một đánh đổi

Nếu AS cho RT-A tiếp tục đổi token trong một cửa sổ W sau rotation, attacker có bản sao RT-A cũng có thể thử trong W. **Không** trả RT-B cho ai chỉ biết RT-A hoặc một Idempotency-Key dễ sao chép. Grace không được thắng absolute expiry, idle timeout hoặc revocation.

### 10.5. Cơ chế giảm rủi ro

- Rotation atomic và reuse detection, sender constraint khi hỗ trợ.
- Gắn refresh token với Client/grant/tenant và giới hạn scope/resources.
- Hạn tuyệt đối, idle timeout, family revocation.
- Client single-flight và atomic storage để giảm false positives.
- Không tiếp nhận refresh token tại RS như access token.
- Phản ứng khi compromised: revoke family/grant, đánh giá access tokens còn sống và yêu cầu reauthorization.

## 11. Attacker A4a — JavaScript độc hại/XSS trong trình duyệt

Một SPA có thể có **authorization code + PKCE** nhưng vẫn bị XSS. PKCE bảo vệ việc đổi authorization code; nó **không tự ngăn JavaScript độc hại đọc/điều khiển token** nếu token nằm trong vùng JS có thể truy cập.

### 11.1. Năng lực và hậu quả

Attacker chạy script trong origin Client có thể:

- Đọc access/refresh token nếu ứng dụng lưu ở `localStorage`/`sessionStorage` hoặc biến JS bị truy cập.
- Gửi request từ origin theo quyền của user (kể cả khi cookie có `HttpOnly`, tùy CSRF/application flow).
- Gọi token endpoint qua luồng được trình duyệt cho phép hoặc exfiltrate token ra ngoài.
- Sửa UI/phishing, tạo authorization request giả hoặc đánh cắp dữ liệu API response.
- Tác động đến flow logout/refresh/consent của Client.

### 11.2. Phòng vệ có giới hạn

- Ngăn XSS bằng output encoding, CSP phù hợp, dependency review, hạn chế script bên thứ ba.
- Ưu tiên **BFF** khi cần giữ token server-side và sử dụng cookie `HttpOnly`/`Secure`/`SameSite` có CSRF protection đúng.
- PKCE `S256`, state/issuer/redirect URI validation cho authorization flow.
- Nếu SPA trực tiếp giữ refresh token, tuân profile/BCP về rotation hoặc sender constraint và lifetime/risk.
- Không gọi `localStorage` là secret vault.

**Lưu ý:** BFF và HttpOnly cookie giảm khả năng JS đọc raw token, nhưng XSS vẫn có thể **gửi request trên phiên người dùng**. Vì thế authorization/CSRF/operation protection vẫn cần.

## 12. Attacker A4b — Thiết bị mobile/native hoặc máy người dùng bị chiếm

Ứng dụng mobile có thể lưu refresh token trong Keychain/Keystore và dùng PKCE. Nhưng attacker có quyền trên thiết bị có thể lấy token từ runtime hooking, backup sai, log debug hoặc thao tác ứng dụng bằng chính phiên đang mở.

### 12.1. Những năng lực cần phân biệt

| Năng lực | Hệ quả |
|---|---|
| Đọc file/app storage bị bảo vệ kém | Lấy refresh/access token. |
| Hook tiến trình trên thiết bị đã root/jailbreak | Có thể quan sát runtime credentials/proofs. |
| Điều khiển UI ứng dụng | Có thể gọi API như người dùng mà không cần xuất token. |
| Đọc backup/crash report | Lấy token nếu app ghi log/sao lưu không đúng. |
| Có private key DPoP hoặc chứng chỉ mTLS cùng token | Có thể vượt sender constraint. |
| Chỉ biết Client ID/public bundle | Không tự chứng minh sở hữu session/refresh token. |

### 12.2. Kiểm soát

Secure storage, hạn chế backup/token logging, device/session binding theo hỗ trợ, rotation/sender constraint, phát hiện compromise, revoke per-device family và recovery khi mất thiết bị.

**Không giả định “app native nên Client secret nhúng vào binary là bí mật”.** Code trên thiết bị của user có thể bị phân tích; public Client vẫn cần được xử lý như public Client.

## 13. Attacker A4c — Confidential Client/BFF/service bị compromise

Một backend confidential Client giữ credential mà browser/mobile không nên có. Nếu process hoặc container bị chiếm, attacker có thể lấy **Client secret/private key, access token, refresh token và khả năng gửi request trong service context**.

### 13.1. Những hậu quả đặc thù

- Xin access token mới bằng `client_credentials` nếu Client được phép.
- Làm refresh cho token families thuộc service.
- Lộ token từ in-memory cache/log/session store.
- Giả mạo request tới RS với mTLS credential hoặc DPoP key nếu bị lấy.
- Gửi token nhầm audience hoặc scope; nếu RS validation yếu có thể cross-service access.
- Dùng service account quyền rộng làm **confused deputy** để truy cập dữ liệu user khác.

### 13.2. Kiểm soát theo least privilege

- Mỗi service có Client ID/credential riêng, không dùng shared “super-client”.
- Token `scope` và `audience` hẹp theo nghiệp vụ, lifetime ngắn.
- Secret/key ở secret manager/HSM khi phù hợp, quyền đọc tối thiểu, rotation.
- Service identity trên network, egress control, workload isolation.
- Không nhúng Client secret vào Docker image hoặc source repository.
- Giám sát token issuance rate và grants bất thường; disable Client + revoke tokens/grants khi compromise.
- Không coi Client authentication thành công là chứng minh request nghiệp vụ được phép.

### 13.3. Supply-chain attacker

Một npm/package dependency, build script, container image hoặc CI/CD pipeline bị chiếm có thể đưa mã độc vào Client/backend và đánh cắp credential **sau deployment**. Đây là điểm cho thấy attacker không cần đi qua public API để lấy token.

Kiểm soát: package review, pinned dependencies, SBOM/provenance khi phù hợp, protected CI secrets, build signing, deploy approvals, runtime egress monitoring và incident process với khả năng rotate toàn bộ credential bị ảnh hưởng.

## 14. Attacker A5 — Resource Server hoặc API Gateway có chủ đích xấu

RS được phép thấy Bearer access token dùng để gọi **chính RS đó** và có thể có credential để gọi introspection. Đây là điểm đặt chân quan trọng: attacker không nhất thiết cần chiếm AS để lạm dụng những token mà RS nhận.

### 14.1. Malicious RS với token audience của chính nó

RS-A nhận token T có audience RS-A. Một kẻ điều khiển RS-A có thể lưu/copy T hoặc thử gọi RS-B bằng T. RS-B phải kiểm **expected audience**; nếu RS-B chỉ tin `active=true` mà không kiểm `aud`, đây là **cross-resource token replay/substitution**.

### 14.2. RS introspection credential bị lộ

Attacker có credential introspection có thể:

- Hỏi AS về token mà nó có được, trong giới hạn authorization của introspection caller.
- Thu thập metadata như `sub`, `client_id`, `scope`, `aud` nếu AS tiết lộ quá nhiều.
- Tăng tải introspection hoặc dò token qua một endpoint thiết kế kém.
- Gây false sense of trust nếu credential đó bị dùng ngoài workload hợp lệ.

AS phải **xác thực và ủy quyền introspection caller**, có thể lọc metadata theo RS được phép và hạn chế volume. Một valid RS credential không phải quyền đọc mọi thông tin token của mọi issuer/tenant.

### 14.3. Gateway header spoofing

Một gateway sau khi xác minh token có thể thêm:

```http
X-Verified-Subject: user-42
X-Verified-Scope: tasks:read
X-Verified-Tenant: tenant-A
```

Nếu backend nhận trực tiếp request Internet với các header tương tự do Client tự gửi, attacker có thể giả danh. Gateway phải **strip header đến từ bên ngoài**, tạo context mới, bảo vệ hop tới backend và chặn đường direct access. Backend cần có trust contract/service identity; với operation nhạy cảm có thể tự xác minh hoặc yêu cầu signed internal context.

### 14.4. Confused deputy

Service A có quyền gọi Billing API nhưng nhận yêu cầu từ một user không có quyền billing. Nếu A dùng **token quyền rộng của chính mình** để thực hiện lệnh không kiểm quyền user, attacker lợi dụng A như **deputy**.

Giải pháp gồm authorization trên từng yêu cầu, token exchange/delegation đúng audience/scope khi cần (RFC 8693), không truyền token rộng vô điều kiện và kiểm ownership ở đích.

## 15. Attacker A6 — Insider, administrator và operator

**Internal network access hoặc chức danh nhân viên không tự tương đương đáng tin tuyệt đối.** Một insider có thể hành động sai, hoặc chính tài khoản operator bị compromise.

### 15.1. Điểm đặt chân thường gặp

- Đọc application logs/APM/tracing chứa request headers.
- Đọc Redis/cache, DB snapshot hoặc backup.
- Truy cập secret manager với role quá rộng.
- Sửa cấu hình AS registration, scope policy, introspection URL hoặc gateway.
- Gọi admin management API để revoke hoặc disable token/Client.
- Thay CI/CD pipeline để đưa mã độc vào workload.
- Xóa/sửa audit logs nhằm che dấu truy cập.

### 15.2. Lạm dụng admin revocation

Một actor có `tokens:revoke` chưa chắc được phép revoke mọi family trong tenant khác. Nếu management API chỉ kiểm role rồi tin `target_id`/`tenant_id` trong request, có thể gây **IDOR/BOLA** và DoS qua thu hồi hàng loạt.

### 15.3. Phòng vệ

- Least privilege và separation of duties giữa người cấp quyền, người vận hành, người xem audit.
- MFA/step-up cho hành động nhạy cảm, dual approval với mass revoke, break-glass có kiểm toán.
- Auditing bất biến/hạn chế sửa, alert truy cập secret và thay đổi policy.
- Token/secret redaction trong logs, encrypted backups và retention.
- Không dùng “operator có thể SSH vào Redis” như phương án quản lý revocation mặc định.
- Bảo vệ tài khoản service và CI/CD như tài sản cấp cao.

**Threat model nên ghi cả insider cố ý và account compromise.** Kỹ thuật tấn công có thể giống nhau, nhưng bằng chứng và phương án điều tra khác nhau.

## 16. Attacker A7 — Authorization Server hoặc token store đã bị chiếm

Đây là tình huống có **blast radius lớn**: AS có thẩm quyền cấp token, quyết định `active`, grant/scope/audience và revocation.

### 16.1. Năng lực nếu AS bị chiếm

- Phát token không được policy cho phép.
- Trả introspection `active=true` cho token giả hoặc đã revoke.
- Sửa issuer/client/grant metadata và token store.
- Tắt refresh replay detection, làm sai family generation.
- Rò Client credentials, signing keys và user information.
- Xóa hoặc sửa audit, trì hoãn sự kiện revoke.
- Cấp token với audience/scope rộng để vượt RS kiểm soát yếu.

### 16.2. Giới hạn của một số kiểm soát

Nếu **chính AS có thẩm quyền** bị chiếm và trả false metadata, RS tin AS qua introspection có thể bị lừa. Đây không thể giải quyết chỉ bằng “RS kiểm `active` một lần nữa”. Cần bảo vệ AS như **security-critical system**:

- Workload isolation, patching, restricted admin/API access.
- Secret/key management phù hợp, HSM khi yêu cầu, không xuất private key dễ dàng.
- Dual control với thay đổi policy hoặc signing keys nhạy cảm.
- Durable/tamper-evident audit và monitoring độc lập với AS process.
- Integrity checks, deployment attestation/provenance khi có hạ tầng.
- Incident response có phương án revoke/disable Client/grant, rotate credentials và khôi phục trạng thái đáng tin.

### 16.3. Token store bị sửa riêng

Nếu attacker chỉ sửa một database replica hoặc cache, cần xác định **đường đọc nào có thẩm quyền**. Cache entry `active=true` đã cũ, tenant field bị sửa hoặc revoked marker bị xóa có thể khiến AS introspection trả sai nếu không có version/consistency check.

Không cho phép một bản sao cũ ghi đè state revocation mới; dùng atomic transaction/CAS, version/epoch và recovery log theo thiết kế.

## 17. Attacker A8 — Mạng, reverse proxy và hạ tầng trung gian

**TLS** bảo vệ dữ liệu đang truyền chống nghe lén/chỉnh sửa trên những đoạn kết nối có TLS được thiết lập và xác minh đúng. Nhưng nơi **TLS chấm dứt** có thể nhìn thấy HTTP headers/body; proxy bị chiếm là một attacker có quyền khác với kẻ nghe trộm mạng thụ động.

### 17.1. Những kịch bản

- Reverse proxy ghi nguyên `Authorization` hoặc `refresh_token` vào debug logs.
- Proxy retry `POST /token` sau khi AS đã commit refresh rotation.
- Reverse proxy giả header certificate metadata, làm AS tin client mTLS identity không được xác minh.
- DNS/route sai khiến Client gọi token endpoint môi trường khác hoặc gửi credential tới host không tin cậy.
- TLS verification bị tắt ở Client/RS, attacker chiếm kênh upstream.
- Gateway không xóa client-supplied `X-Verified-Subject` trước khi tạo header tin cậy mới.
- Header/URL normalization không nhất quán gây sai DPoP `htm`/`htu` verification.
- Direct route vào backend bỏ qua policy gateway.

### 17.2. Biện pháp

- HTTPS/mTLS ở hop cần bảo vệ; kiểm cert trust/hostname, không tắt verification khi gặp sự cố.
- Redaction raw tokens ở proxy/edge log.
- Không tự retry các request refresh/code redemption như GET idempotent.
- Authenticated service-to-service channel và trusted proxy configuration.
- Header sanitization và chống spoofing.
- Cấu hình issuer/token/introspection URLs tĩnh hoặc từ discovery đã xác minh, không tin URL Client tự gửi.
- Monitoring thay đổi cấu hình gateway và bất thường outbound traffic.

## 18. Attacker A9 — Gây cạn tài nguyên và ép hệ thống fail open

Opaque token thường kéo theo **introspection network call** khi RS cache miss. Attacker có thể tận dụng sự phụ thuộc này để làm quá tải AS hoặc RS.

### 18.1. Các kiểu tấn công

- Gửi hàng triệu chuỗi Bearer ngẫu nhiên để RS gọi introspection.
- Tạo nhiều token khác nhau để làm **negative cache flooding**.
- Gây cache stampede bằng các hot tokens hoặc phá TTL synchronization.
- Dùng refresh-token guesses/sai credential để tạo token endpoint retries.
- Gửi request lớn/malformed để tốn CPU xử lý token/proof JWT.
- Khai thác circuit breaker cấu hình sai để hệ thống bỏ kiểm authorization.

### 18.2. Mục tiêu gián tiếp

Một attacker không cần lấy được dữ liệu ngay; họ có thể cố tạo một outage rồi gây áp lực “tạm chấp nhận token mà không introspect”. **Fail-open trong sự cố xác minh** là mục tiêu an ninh phải ngăn.

### 18.3. Thiết kế resilience

- Rate limit theo nguồn và loại endpoint; admission control và body size limits.
- RS positive cache có TTL giới hạn, không vượt expiration/revocation SLO.
- Circuit breaker/bulkhead cho introspection với fallback **chỉ dùng cache còn hợp lệ**.
- Khi không có bằng chứng active đáng tin, **fail closed**, trả lỗi dịch vụ như `503` khi phù hợp; không gán `active=false` như kết luận đã xác minh.
- Token hashing/HMAC keys cho cache, giới hạn negative cache cardinality.
- AS token store HA, backpressure và giám sát p95/p99 latency, timeout, `429/5xx`.

## 19. Attacker cấp cao: phối hợp nhiều năng lực

Một cuộc tấn công thực tế thường kết hợp nhiều điểm đặt chân.

### 19.1. Chain từ XSS tới refresh-token persistence

```text
XSS trong SPA
  -> đọc refresh token nếu JS-accessible
  -> attacker gửi refresh tới AS
  -> access token mới được cấp nếu policy/binding yếu
  -> gọi RS bằng token hợp lệ
  -> tiếp tục truy cập đến khi revoke/expiry/rotation detection
```

PKCE chỉ bảo vệ đoạn **authorization code exchange**; không xóa nhu cầu bảo vệ token trong runtime.

### 19.2. Chain từ CI secret leak tới Client Credentials

```text
CI pipeline log chứa client_secret
  -> attacker lấy client_id + secret
  -> token endpoint chấp nhận client_credentials
  -> attacker nhận access token đúng scope/audience của Client
  -> gọi RS bằng credential cấp hợp lệ nhưng bị lạm dụng
```

Trong chain này, introspection có thể trả `active=true` **đúng theo trạng thái AS**. RS không thể tự biết token mới được lấy bởi attacker nếu chỉ nhìn active. Cần hạn quyền Client, secret hygiene, egress/workload identity, detection và disable/revoke nhanh.

### 19.3. Chain từ RS compromise tới Billing

```text
Tasks RS bị chiếm
  -> attacker sao chép Bearer token audience Tasks
  -> thử gọi Billing RS bằng cùng token
  -> Billing không kiểm aud
  -> token bị chấp nhận trái intended resource boundary
```

**Audience check tại từng RS** chặn được bước cuối dù Tasks RS đã bị compromise, nếu Billing RS vẫn có trust boundary và validation đúng.

### 19.4. Chain từ admin compromise tới DoS

```text
Operator session bị lấy
  -> attacker vào management API
  -> API không kiểm approval/target scope
  -> mass revoke tất cả Client/grants
  -> users/services buộc đăng nhập lại hoặc lỗi 5xx
```

Tấn công nhắm **availability/integrity**, không cần lấy token. Cần scoped admin permissions, approval, audit và khả năng khôi phục theo policy.

## 20. Sơ đồ attack tree: làm sao truy cập API trái phép?

```mermaid
flowchart TD
    GOAL[Truy cập dữ liệu API trái quyền]
    GOAL --> T[Giữ token quyền hợp lệ]
    GOAL --> B[Bỏ qua token validation]
    GOAL --> P[Lạm dụng quyền trên resource]
    T --> A1[Đánh cắp Bearer access token]
    T --> A2[Lấy refresh token và đổi token]
    T --> A3[Giả danh confidential Client bằng secret/key]
    B --> B1[RS chỉ kiểm active, bỏ audience]
    B --> B2[Header spoofing / gateway bypass]
    B --> B3[Cache stale / AS compromise]
    P --> P1[IDOR/BOLA]
    P --> P2[Confused deputy]
    P --> P3[Cross-tenant policy gap]
```

Attack tree không nói tất cả đường đều có xác suất như nhau. Khi ưu tiên, cần hỏi **điều kiện tiên quyết** của mỗi nhánh là gì và kiểm soát nào đã được kiểm chứng.

## 21. Phân biệt attacker identity, capability và precondition

Hai vụ việc cùng có “IP lạ” có thể khác nhau căn bản:

| Thuộc tính | Ví dụ 1 | Ví dụ 2 |
|---|---|---|
| Đối tượng | Mobile user di chuyển qua mạng mới. | Attacker lấy được token từ log. |
| IP | Thay đổi đột ngột. | Thay đổi đột ngột. |
| Credential | Token hợp lệ của chính user. | Bản sao Bearer token. |
| Năng lực | Không có quyền ngoài user. | Có thể gọi API trong scope token. |
| Dấu hiệu quyết định | Sender binding/device telemetry khớp. | Exfiltration evidence hoặc cryptographic binding thất bại. |
| Hành động | Không cần revoke vô cớ. | Revoke/incident response theo bằng chứng và rủi ro. |

**IP/ASN/địa lý/User-Agent** là tín hiệu phụ dễ biến động/giả mạo. Không dùng chúng làm bằng chứng duy nhất để “cho qua” một request thiếu token hoặc để khẳng định compromise.

### 21.1. Kẻ tấn công có cả token và khóa thì sao?

Sender constraint làm giảm rủi ro khi chỉ **chuỗi token** bị lộ. Nếu attacker đồng thời chiếm **private key DPoP hoặc client certificate**, sender constraint không còn đủ. Threat model phải có cấp năng lực rõ:

```text
B0: không có token
B1: có Bearer access token
B2: có refresh token
B3: có token + Client credential
B4: có token + sender private key
B5: có quyền sửa AS/token store
```

Mức năng lực càng cao, cần thêm defense-in-depth, incident response và blast-radius containment. Không có một kiểm soát mật mã đơn lẻ thay thế mọi lớp.

## 22. OAuth authorization flow: kẻ tấn công có thể chiếm token từ đâu?

Mối nguy không chỉ bắt đầu sau khi token được phát. Có thể có lỗi ngay tại bước ủy quyền.

### 22.1. Authorization code interception/injection

Một attacker có thể chiếm authorization code qua redirect URI yếu, OS URL handler hoặc callback bị lộ. **PKCE** gắn code với `code_verifier` ở lần đổi token; AS phải kiểm ràng buộc này đúng.

### 22.2. CSRF, state và redirect URI

Nếu Client không kiểm `state`/session binding đúng, attacker có thể tìm cách gắn authorization response vào sai user session. Redirect URI phải được đăng ký và so khớp theo quy tắc AS/profile; không dùng wildcard mở rộng tùy tiện cho sensitive clients.

### 22.3. Issuer mix-up

Khi Client tích hợp nhiều AS, attacker có thể lợi dụng việc Client nhận nhầm issuer/authorization response rồi gửi code/credential tới AS sai. Cần xác minh issuer theo metadata/discovery và cơ chế issuer identification áp dụng (ví dụ RFC 9207 khi được hỗ trợ).

### 22.4. Request tampering

Attacker sửa requested `scope`, `resource`/audience, redirect URI hoặc Client ID. AS phải dựa vào **Client registration, consent/grant/policy** để xác định quyền được cấp; không tin rằng giá trị Client yêu cầu đều hợp lệ.

### 22.5. Không đánh đồng PKCE với Client authentication

PKCE giúp bảo vệ authorization code flow; nó **không xác nhận một public Client giữ được secret** và không thay yêu cầu Client authentication của confidential Client theo profile.

## 23. Token issuance: kẻ tấn công muốn gì ở Authorization Server?

Một AS phát token đúng quy tắc vẫn có thể bị kẻ tấn công lợi dụng nếu Client credential hoặc grant bị chiếm.

| Mục tiêu attacker | Điều kiện tiên quyết | Kiểm soát trọng tâm |
|---|---|---|
| Xin token từ `client_credentials` bằng Client bị lộ secret. | Có credential hợp lệ. | Secret rotation, Client allowlist scope/audience, issuance anomaly detection. |
| Xin token mới bằng refresh token bị đánh cắp. | Có RT và thỏa Client/sender binding. | Rotation, sender constraint, family expiry/revocation. |
| Đổi authorization code của user khác. | Code bị lộ và vượt ràng buộc code. | PKCE, redirect URI, Client binding và one-time code. |
| Xin scope/admin quyền cao hơn. | AS hoặc policy tin requested scope không kiểm. | Granted scope ≤ allowed scope, consent/approval. |
| Xin token cho audience khác. | AS không kiểm resource indicator/registration. | Restrict `resource`/`aud` theo grant và Client. |
| Giả Client qua assertion JWT. | Có private key hoặc AS verification sai. | Kiểm signature, issuer/sub/aud/exp, replay policy. |
| Gây retry storm tạo nhiều tokens. | Client/proxy retries và AS không có rate limiting. | Backoff, quota, idempotency/rotation consistency, alert. |

### 23.1. Token response cũng cần bảo vệ

Token endpoint trả access/refresh token là dữ liệu nhạy cảm. Dùng TLS, `Cache-Control: no-store`/`Pragma: no-cache` theo contract và không ghi JSON response chứa token trong logs/monitoring. Proxy/cache trung gian sai cấu hình có thể biến một lần phát token hợp lệ thành secret leak.

## 24. Introspection: điểm kiểm soát tập trung và bề mặt tấn công

Với opaque token, RS thường gửi token tới introspection endpoint:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <credential-rieng-cua-RS>
Content-Type: application/x-www-form-urlencoded

token=opq_8example&token_type_hint=access_token
```

AS có thể trả:

```json
{
  "active": true,
  "client_id": "tasks-web-bff",
  "sub": "user-42",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "iss": "https://auth.example.com",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

### 24.1. Kẻ tấn công muốn lợi dụng điều gì?

- **Unauthorized introspection:** xem metadata từ token không thuộc phạm vi caller.
- **AS outage:** ép RS chấp nhận token mà không kiểm tra.
- **Misleading active:** RS chỉ kiểm `active=true`, bỏ aud/scope/expiry.
- **Wrong AS:** RS introspect token ở issuer sai rồi chấp nhận metadata không thuộc trust domain.
- **Cache poisoning/mixing:** kết quả introspection của token A/tenant A được dùng cho token B/tenant B.
- **Credential leak:** lấy introspection Client secret/cert của RS để truy vấn AS.
- **High-cardinality probing:** tấn công nhiều token ngẫu nhiên để làm kiệt DB/cache.

### 24.2. Kết quả nào là “token không hợp lệ”?

- HTTP 200 với `{"active": false}`: AS không xác nhận token đang hoạt động.
- HTTP 401/403 của AS với introspection caller: có thể là **RS authentication/authorization failure**, không chứng minh bearer token inactive.
- HTTP 5xx/timeout/TLS/schema lỗi: **không thể xác minh**, không được mặc định `active=true`.
- HTTP 200, `active=true`: vẫn phải kiểm **issuer/AS tin cậy, audience, scope, expiration, token type và object permissions**.

**`active=false` không tiết lộ nguyên nhân chính xác**; có thể token hết hạn, revoked, không tồn tại hoặc AS không tiết lộ trạng thái cho bên gọi theo chính sách.

## 25. Audience và scope: giảm blast radius khi attacker có token

### 25.1. Ví dụ token của Tasks API

Một access token có metadata:

```json
{
  "active": true,
  "client_id": "tasks-web-bff",
  "aud": ["https://tasks-api.example.com"],
  "scope": "tasks:read",
  "exp": 1893456000
}
```

Nếu attacker lấy token này và gửi tới Billing API, Billing phải kiểm **expected audience** và từ chối. Nếu Tasks API nhận token cho `GET /tasks`, scope `tasks:read` vẫn không cho phép `DELETE /tasks/42` khi operation yêu cầu quyền khác.

### 25.2. Ba tầng authorization

```text
1. Token validity:
    active, issuer, type, expiration, revocation
2. OAuth authorization:
    audience, granted scope, client and policy restrictions
3. Business authorization:
    subject, tenant, object ownership, action, contextual rules
```

Không bỏ tầng 3 chỉ vì hai tầng đầu đã đạt. Một người dùng hợp lệ có thể cố vượt quyền đối tượng; một Client được cấp scope rộng có thể được dùng làm confused deputy.

### 25.3. Tránh so audience kiểu prefix

```text
expected = "https://billing-api.example.com"
actual   = "https://billing-api.example.com.attacker.test"
```

Không chấp nhận `actual.startsWith(expected)` hay substring match. So sánh **identifier audience đúng theo hợp đồng**; nếu `aud` là mảng, kiểm phần tử chính xác thuộc tập audience được phép, đồng thời áp policy multi-audience nếu có.

## 26. Replay: phân biệt Bearer token, refresh token và proof

| Loại | Sử dụng lặp có bình thường không? | Phát hiện replay đúng |
|---|---|---|
| **Bearer access token** | Có, nhiều API requests trong lifetime. | Anomaly/sender context; không báo tấn công chỉ vì token được dùng hai lần. |
| **Rotated refresh token** | Token đã consumed không còn là current. | AS detect reused generation, có thể revoke family. |
| **Authorization code** | Chỉ được đổi một lần. | AS atomic consume; reject reuse. |
| **DPoP proof** | Không được trình lại proof trong acceptance window theo policy. | Verify signature, `jti`, `iat`, `htm`/`htu`, `ath`, nonce/binding. |
| **JWT client assertion** | Theo profile và replay policy của AS. | Verify signature/issuer/audience/expiry, `jti` nếu áp dụng. |

Một Client có thể retry refresh vì mất HTTP response sau commit, làm AS thấy consumed token lặp lại. Đây là **sự kiện protocol reuse** nhưng chưa chứng minh attacker. Điều tra kết hợp Client/AS operation IDs, state version, network logs và proof binding.

### 26.1. Replay prevention với DPoP

DPoP dùng proof JWT ràng buộc với HTTP method/URI, key và access token khi áp dụng. RS không được chỉ nhìn `typ=dpop+jwt` hay `jti` rồi cho qua; phải kiểm chữ ký, `ath`, `htm`/`htu` và binding theo RFC 9449.

Nếu replay cache mỗi node lưu riêng, cùng một proof có thể được gửi tới node A/B và cả hai thấy `jti` mới. Cần **atomic insert-if-absent hoặc cơ chế tương đương** với replay key được đặt trong namespace đúng, có TTL theo acceptance window và fail closed khi trạng thái chống replay bắt buộc không khả dụng.

### 26.2. Sender constraint không làm token “không thể bị đánh cắp”

DPoP/mTLS giảm hiệu quả của việc đánh cắp **chỉ chuỗi token**. Nhưng nếu private key/chứng chỉ cũng bị đánh cắp hoặc Client runtime bị điều khiển, attacker có thể chứng minh possession. Các lớp expiration, revocation, scope/audience và monitoring vẫn cần.

## 27. Refresh rotation: điều kiện tấn công và race condition

Một mô hình family:

```text
family_id            = family-42
current_generation   = 7
current_refresh_hash = H(RT-7)
absolute_expires_at  = fixed deadline
idle_timeout         = policy-defined
revoked_at           = null
```

### 27.1. Tấn công double-consumption

```text
AS Node A reads RT-7 CURRENT
AS Node B reads RT-7 CURRENT
Node A issues RT-8A
Node B issues RT-8B
```

Nếu cả hai được commit, hệ thống đã cho một credential one-time tạo **hai successor**. Cần transaction/CAS/fencing trên nguồn có thẩm quyền, không dựa vào stale Redis cache.

### 27.2. Grace period có thể thành cửa sổ attacker

Cho phép RT-7 đã consumed tiếp tục được dùng trong W giây có thể giúp Client phục hồi request trùng, nhưng cũng cho attacker có RT-7 thử lấy successor. `Idempotency-Key` không phải authentication; không trả RT mới cho request chỉ sở hữu token cũ và key tự khai.

### 27.3. Expiration và revocation thắng grace

Một refresh token/family đã hết **absolute lifetime**, **idle timeout** hoặc bị revoke không được phép refresh kể cả nếu request nằm trong “grace”. Client authentication, sender binding và quyền grant tiếp tục phải được kiểm.

### 27.4. Attack detection

- `refresh_reuse_detected_total`.
- Hai successor commits cho cùng generation.
- Family `revoked_at` nhưng token issuance vẫn thành công.
- Reuse events từ nhiều sender contexts hoặc sau deploy Client.
- BFF multi-replica CAS conflict và retry storm.

Không kết luận mọi `invalid_grant` là replay: code/refresh token có thể expired, revoked hoặc không khớp Client.

## 28. Revocation, caching và chiến thuật khai thác độ trễ

Một kẻ tấn công có token bị lộ có thể tận dụng **cửa sổ trước khi RS biết trạng thái đã revoked**.

### 28.1. Hai lớp cache

```text
Client --> RS introspection cache --> AS token-store cache --> AS DB
```

Độ trễ có thể tích lũy qua các lớp, event invalidation và replica. Chỉ commit revoke ở AS DB không tự đảm bảo request mới của mọi RS bị chặn ngay lập tức.

### 28.2. Timeline minh họa

```text
10:00:00  RS cache active=true trong 10 giây.
10:00:04  Admin revoke token ở AS, DB commit.
10:00:06  RS vẫn còn positive cache entry.
10:00:10  RS cache hết hạn, introspect lại và thấy active=false.
```

Nếu API hứa **ngừng cho token truy cập trong 2 giây** sau revoke commit, thực tế 10:00:06 có thể vi phạm SLO. Nếu hệ thống cho phép TTL như vậy theo risk policy, đó là một cửa sổ tấn công đã được chấp nhận nhưng cần hiểu rõ.

### 28.3. Chống token “sống lại”

Race điển hình:

```text
T0 AS cache miss, đọc DB active v=7.
T1 Admin revoke, DB commit revoked v=8.
T2 Invalidate cache.
T3 Read cũ từ T0 ghi lại active v=7.
```

Chỉ `DEL` cache entry không ngăn stale write. Có thể cần version/tombstone/CAS, durable invalidation, authoritative recheck và TTL giới hạn. Recovery/restore snapshot trước revoke phải giữ revocation history hoặc fail closed, không hồi sinh token.

## 29. Multi-issuer, multi-tenant và token confusion

Một attacker có thể không đánh cắp secret, chỉ lợi dụng việc một hệ thống **tin nhầm issuer, tenant hoặc loại token**.

### 29.1. Issuer confusion

AS-A và AS-B đều trả introspection với `active=true` theo contract riêng. RS phải biết **AS nào có quyền phát token cho route/resource hiện tại**. Không cho Client gửi `issuer=attacker.example` rồi tự chọn introspection endpoint.

### 29.2. Tenant confusion

Một token của `tenant-A` không được dùng trong `tenant-B` chỉ vì `sub` hoặc Client ID cùng chuỗi. Partition cache key theo issuer/tenant được xác định từ ngữ cảnh đáng tin; RS còn kiểm membership/object-level policy.

### 29.3. Access token vs ID token vs refresh token

- **ID token** là token phục vụ Client xác thực danh tính theo OpenID Connect, không phải access token để gọi RS.
- **Refresh token** chỉ trình tới AS token endpoint cho grant phù hợp.
- **Access token** mới dùng tại RS với đúng audience/type.

Không chấp nhận token chỉ vì “là một chuỗi JWT có chữ ký hợp lệ” hoặc “được AS trả `active=true`” mà chưa kiểm token type/profile, aud/iss và quyền.

### 29.4. JWT và opaque token

| Vấn đề | Opaque access token | JWT access token |
|---|---|---|
| Khai báo claims | Không suy từ chuỗi; metadata server-side. | Có claims theo profile được ký. |
| Xác minh ở RS | Thường introspection online. | Signature/JWKS/issuer/audience/exp/type offline hoặc kết hợp. |
| Thu hồi trước expiry | AS có thể đổi `active`; RS cache gây trễ. | Offline verifier cần blocklist/epoch/online status hoặc chờ `exp`. |
| Attacker lấy raw Bearer token | Có thể thử replay. | Có thể thử replay tương tự. |
| Confusion rủi ro | Sai introspection issuer/cache/audience. | Sai alg/key/issuer/audience/type và JWT confusion. |

**Opaque không tự động an toàn hơn JWT trong mọi threat model**. Hai kiểu token có tradeoff về kiểm tra trạng thái, latency, visibility, revocation và key management.

## 30. STRIDE áp dụng cho các kẻ tấn công tiềm năng

STRIDE là một cách đặt câu hỏi có cấu trúc. Bảng sau là **mapping**, không thay threat model theo kiến trúc thực.

| STRIDE | Kẻ tấn công và hành động | Tài sản/ranh giới | Kiểm soát chính |
|---|---|---|---|
| **S — Spoofing** | Giả Client bằng secret lộ, giả admin, giả verified headers. | Client auth, gateway→backend, admin API. | Client authentication, mTLS/signed context, RBAC/MFA. |
| **T — Tampering** | Sửa token metadata, revoke marker, scope, cache value. | AS/token store/cache. | Transaction, ACL, integrity/version, audit. |
| **R — Repudiation** | Xóa dấu vết refresh replay/revoke hoặc giả operation ID. | Audit và logs. | Tamper-evident audit, correlation, clock/commit ordering. |
| **I — Information disclosure** | Lộ raw token/secret, metadata introspection hoặc user data. | Logs, storage, introspection, RS. | Redaction, least privilege, TLS, endpoint authorization. |
| **D — Denial of Service** | Token guessing flood, introspection overload, mass revoke. | AS/RS availability, admin API. | Rate limit, backpressure, admin approvals, HA/fail closed. |
| **E — Elevation of privilege** | IDOR, cross-tenant, wrong aud/scope, confused deputy. | RS authorization, Client/issuer boundary. | Per-operation access control, aud/scope/object checks. |

Mỗi dòng STRIDE nên được nối với **actor capability cụ thể**. Ví dụ “spoofing AS” khác “spoofing a Client” và yêu cầu trust boundary riêng.

## 31. Cách chấm rủi ro của các attacker profile

Một threat model thực tế phải ưu tiên, không chỉ liệt kê mọi khả năng lý thuyết.

### 31.1. Ma trận giản lược

| Yếu tố | Thấp | Trung bình | Cao |
|---|---|---|---|
| **Khả năng tiếp cận** | Cần quyền rất hiếm và nhiều lớp. | Cần một lỗi/vulnerability hoặc access nội bộ hạn chế. | Internet-facing, có exploit khả thi hoặc credential thường lộ. |
| **Khả năng khai thác** | Nhiều điều kiện khó đồng thời. | Cần thao tác/chuỗi bước phức tạp vừa phải. | Có thể tự động hóa hoặc đã có đường lộ thực. |
| **Tác động dữ liệu/quyền** | Một tài nguyên ít nhạy cảm. | Nhiều tài nguyên, một tenant/Client. | Toàn bộ user/tenant, dữ liệu nhạy cảm hoặc AS authority. |
| **Khả năng phát hiện/khống chế** | Phát hiện rõ, revoke/chặn nhanh. | Phụ thuộc log/cache/truyền sự kiện. | Không có audit, khó revoke, thời gian dwell dài. |

**Rủi ro không chỉ bằng tần suất sự cố.** Một compromise AS hiếm hơn XSS nhưng tác động có thể rộng hơn rất nhiều.

### 31.2. Ví dụ risk register

| ID | Threat actor + kịch bản | Tài sản | Kiểm soát hiện tại cần kiểm | Ưu tiên minh họa |
|---|---|---|---|---|
| TM-01 | A2 đọc raw Bearer từ log proxy. | Access token/Tasks data. | Log redaction, RBAC logs, token lifetime. | Cao nếu logs rộng quyền. |
| TM-02 | A3 lấy refresh token public Client. | Refresh family. | Rotation/sender constraint, expiry, reuse response. | Cao. |
| TM-03 | A1 dùng token hợp lệ đọc task tenant khác. | Object data. | Per-object/tenant checks. | Cao. |
| TM-04 | A5 dùng token Tasks ở Billing do sai `aud`. | Cross-API access. | Exact audience validation. | Cao. |
| TM-05 | A9 flood introspection với token rác. | AS availability. | Rate limit, cache admission, HA. | Trung bình–cao. |
| TM-06 | A6 lạm dụng superadmin revoke mọi Client. | Availability/grants. | Approval, tenant RBAC, audit. | Cao. |
| TM-07 | A7 sửa revocation state/AS metadata. | Token authority. | Strong storage, independent audit. | Rất cao, tùy exposure. |
| TM-08 | A4 BFF bị compromise lấy Client secret. | Client identity/grants. | Secret manager, rotation, scope/aud least privilege. | Cao. |
| TM-09 | A8 proxy giả mTLS certificate header. | Client authentication. | Trusted proxy boundary, mTLS verification. | Cao nếu cấu hình lỗi. |
| TM-10 | A3 replay refresh qua stale replica. | Token family integrity. | Atomic CAS/leader routing. | Cao. |

Các mức ưu tiên chỉ **minh họa cách đánh giá**, không phải risk assessment cho hệ thống thực chưa có dữ liệu.

## 32. Control matrix: kiểm soát nào chặn năng lực nào?

| Kiểm soát | Chặn/giảm được | Không giải quyết một mình |
|---|---|---|
| **Opaque token + introspection** | Xác minh trạng thái token tập trung, hỗ trợ revocation online. | Bearer theft nếu token còn active, AS compromise. |
| **CSPRNG và token entropy** | Token guessing. | Token lộ từ logs/XSS. |
| **TLS đúng** | Nghe lén/chỉnh sửa trên các hop được bảo vệ. | Proxy TLS terminator hoặc endpoint bị compromise. |
| **Scope tối thiểu** | Hạn phạm vi operations khi token bị lộ. | IDOR/object-level authorization lỗi. |
| **Audience chính xác** | Cross-resource token replay/substitution. | Replay trong chính audience được cấp. |
| **Access-token TTL ngắn** | Giảm thời gian dùng token bị lộ. | Attacker có refresh token/Client secret. |
| **Refresh rotation** | Phát hiện reused refresh token theo policy. | Kết luận attacker chính xác, compromised sender key. |
| **DPoP/mTLS sender constraint** | Dùng token bị lấy **mà thiếu khóa/chứng chỉ**. | Runtime/key compromise; quyền nghiệp vụ. |
| **Introspection caller authentication** | Truy vấn metadata trái phép ở AS. | Lạm dụng RS đã có credential nếu quyền quá rộng. |
| **RS object-level authorization** | Cross-user/tenant data access. | Token theft trên dữ liệu user thật có quyền. |
| **Revocation + cache SLO** | Chặn token/grant đã compromise trước hạn. | Tác động đã xảy ra trước revoke commit. |
| **Admin RBAC/approval/audit** | Lạm dụng thu hồi và thay đổi policy. | Tấn công qua workload/credential ngoài admin path. |
| **Rate limit/circuit breaker** | DoS/abuse introspection. | Privilege escalation do authorization logic. |
| **SIEM và tamper-evident audit** | Rút ngắn thời gian phát hiện/điều tra. | Tự ngăn mọi access trái phép nếu thiếu preventive controls. |

**Không kiểm soát nào là “silver bullet”.** Cần nhiều lớp độc lập sao cho một attacker phải vượt thêm ranh giới sau mỗi bước.

## 33. Thiết kế theo nguyên tắc Assume Breach

**Assume breach** không nghĩa mặc định toàn bộ hệ thống đã bị chiếm. Nó nghĩa thiết kế tiếp tục bảo vệ tài sản khi **một thành phần riêng** thất bại.

### 33.1. Nếu một access token bị lộ

Giới hạn audience/scope/lifetime, sender constraint khi có, object authorization và revocation SLO.

### 33.2. Nếu một Client secret bị lộ

Mỗi Client có scope/audience hẹp, cấp token bị rate-limit/monitor, credential dễ rotate, có cơ chế disable Client và revoke tokens liên quan.

### 33.3. Nếu một RS bị compromise

RS khác không chấp nhận token sai audience; network segmentation, introspection permissions được ràng buộc, internal verified headers không thể bị giả, downstream use of delegation kiểm đúng policy.

### 33.4. Nếu Redis cache bị đọc

Không có raw tokens làm keys/values không cần thiết; lưu digest/HMAC với server-side key; ACL, TLS, encryption/retention theo risk. Metadata vẫn là dữ liệu bảo mật.

### 33.5. Nếu AS cache bị sửa hoặc stale

Authoritative state, version/tombstone, CAS và bound TTL ngăn dữ liệu active cũ hồi sinh token revoke. Khi không xác minh được state, fail closed.

### 33.6. Nếu admin account bị chiếm

Scoped privileges, dual approval, step-up, audit độc lập, operation idempotency và impact preview hạn chế mass revoke/Client disablement trái phép.

## 34. Pseudocode Resource Server trước một request có thể độc hại

```text
function authorizeApiRequest(request, routePolicy):
    credential = extractBearerOrBoundToken(request)
    if missingOrMalformed(credential):
        return 401

    result = introspectWithTrustedAS(credential)
    if result is UNAVAILABLE_OR_UNTRUSTED:
        if policyAllowsStillValidVerifiedCache(credential):
            result = getVerifiedCachedResult(credential)
        else:
            return 503  // hoặc lỗi dịch vụ phù hợp, nhưng fail closed

    if result.active !== true:
        return 401 invalid_token

    if result.tokenType not acceptable for this RS:
        return 401 invalid_token

    if result.issuer is not trustedForRoute(routePolicy):
        return 401 invalid_token

    if not exactAudienceMatch(result.aud, routePolicy.expectedAudience):
        return 401 invalid_token

    if result.exp is present and now >= result.exp:
        return 401 invalid_token

    if requiredMetadataMissingOrInvalid(result, routePolicy):
        return 401 invalid_token

    if senderBound(result) and not verifySenderProof(request, result):
        return 401 invalid_token

    if not scopeAllows(result.scope, routePolicy.requiredScope):
        return 403 insufficient_scope

    if not businessPolicyAllows(
        result.subject,
        result.clientId,
        result.tenant,
        request.action,
        request.objectId
    ):
        return 403 or safeNotFoundAccordingToPolicy

    return PERMIT
```

Đây là **pseudocode để đọc threat model**, không phải implementation RFC đầy đủ. `issuer`/`token_type` và các metadata có thể không xuất hiện trong mọi introspection response; RS phải có **trust contract** và policy từ chối hoặc cơ chế xác minh thay thế phù hợp khi thiếu dữ liệu bắt buộc. Không xem một trường tùy chọn trống là bằng chứng đúng.

### 34.1. Vì sao `403` và `401` khác nhau?

- `401 invalid_token`: token không được chấp nhận làm credential cho API.
- `403 insufficient_scope`: token có hiệu lực nhưng thiếu quyền theo scope.
- `403` hoặc `404` cho object authorization: tùy policy không tiết lộ tồn tại tài nguyên.
- `503` khi introspection unavailable và không có cache hợp lệ: **không thể xác minh**, không khẳng định token đã revoked.

Phân biệt lỗi giúp người dùng và vận hành xử lý đúng mà không tiết lộ metadata nhạy cảm.

## 35. Các kịch bản abuse/misuse theo từng attacker

| Actor | Điều kiện tiên quyết | Hành động thử | Kỳ vọng hệ thống an toàn |
|---|---|---|---|
| A0 anonymous | Không có token. | Gửi Bearer ngẫu nhiên. | Từ chối, giới hạn introspection abuse. |
| A1 low-priv user | Có token `tasks:read`. | Đọc task của user khác. | Object authorization từ chối. |
| A1 tenant-A | Có token trong tenant A. | Đặt header tenant B. | Không tin tenant header tự khai; từ chối. |
| A2 token thief | Có opaque token Tasks. | Gọi Billing API. | Audience mismatch, `401`. |
| A2 token thief | Có token Tasks. | Gọi Tasks API trong scope. | Có thể được phép nếu Bearer-only; cần giảm rủi ro từ theft bằng binding/lifetime/revoke. |
| A3 refresh thief | Có RT-A của public Client. | Refresh sau khi RT-A consumed. | Detect reuse/revoke family theo policy. |
| A3 RT + no key | RT được DPoP/mTLS bound. | Dùng RT từ máy khác. | AS từ chối sender binding. |
| A4 XSS | Có JS execution trong SPA. | Đọc token `localStorage`. | Không đặt RT dễ đọc nếu architecture/risk không cho phép; giảm XSS. |
| A4 BFF compromise | Có Client secret. | Xin token cho Billing ngoài registration. | AS không cấp audience/scope ngoài policy. |
| A5 malicious RS | Có access token aud=Tasks. | Dùng tại Billing. | Billing kiểm aud chính xác. |
| A5 compromised gateway | Có request trực tiếp backend. | Giả `X-Verified-Subject`. | Backend yêu cầu trusted channel, header được strip. |
| A6 malicious admin | Có role tenant-A. | Revoke family tenant-B. | Management API object-level authorization từ chối. |
| A6 log-reader | Có quyền APM. | Tìm raw token trong trace. | Log redaction, token fingerprint và audit. |
| A7 AS state attacker | Có quyền ghi Redis cache. | Đặt active=true cho token revoked. | Authority/version và trust controls ngăn chấp nhận. |
| A8 proxy attacker | Kiểm TLS terminator. | Copy Authorization header. | Redaction/isolation, sender binding, incident detection. |
| A9 DoS attacker | Gửi token rác diện rộng. | Làm AS introspection quá tải. | Quota, cache admission, HA; RS fail closed. |

**Bảng không khẳng định mọi điều kiện hiện đã được đáp ứng.** Nó là mẫu cho việc biến profile thành testable threats.

## 36. Ma trận kiểm thử threat actors

Các test nên dùng **synthetic tokens và môi trường được cấp phép**, không dùng credential production thật hoặc cố tạo sự cố ngoài phạm vi được phép.

| # | Threat actor / kịch bản | Kết quả cần xác minh |
|---|---|---|
| 1 | Anonymous gửi token ngẫu nhiên dài quá mức. | Không crash hoặc leak; kích thước bị giới hạn. |
| 2 | Anonymous gửi nhiều random tokens. | Rate limit và không negative cache flood. |
| 3 | Anonymous gửi token sai định dạng. | Từ chối; không trích metadata tùy tiện. |
| 4 | Low-priv user đọc object user khác. | BOLA/IDOR bị chặn. |
| 5 | Low-priv user gọi admin route. | Scope/role/object policy từ chối. |
| 6 | Tenant A gửi `X-Tenant-ID: B`. | Không vượt tenant boundary. |
| 7 | Token Tasks gửi tới Billing. | Exact audience mismatch từ chối. |
| 8 | Token có `tasks:read` gọi delete endpoint. | Thiếu scope/quyền bị chặn. |
| 9 | Token không có `aud` khi RS yêu cầu aud. | Không mặc định chấp nhận. |
| 10 | Token đã hết `exp` nhưng cache còn entry. | Từ chối, không kéo dài expiry. |
| 11 | Token revoked, AS cache stale. | Version/invalidation giới hạn stale theo SLO. |
| 12 | Token revoked, RS positive cache cũ. | Đo end-to-end revocation SLO. |
| 13 | Một Bearer token dùng nhiều GET hợp lệ. | Không coi chỉ vì lặp là attacker. |
| 14 | Stolen Bearer dùng tại đúng audience. | Threat model xác nhận residual risk nếu không sender-bound. |
| 15 | DPoP token thiếu đúng proof/key. | RS/AS từ chối sender binding. |
| 16 | Cùng DPoP proof đến hai nodes. | At most one acceptance theo replay policy. |
| 17 | DPoP proof có `ath` sai. | Từ chối. |
| 18 | mTLS token dùng chứng chỉ khác. | Từ chối certificate binding. |
| 19 | Public Client có RT bị reuse sau rotation. | Detect reuse; family response theo policy. |
| 20 | Hai refresh request đồng thời. | Atomic transition chỉ một successor. |
| 21 | Refresh cache stale cho RT đã consumed. | Không tạo successor thứ hai. |
| 22 | Refresh token bị revoke trong grace. | Không dùng lại RT hoặc trả successor. |
| 23 | Client Credentials Client yêu cầu audience khác. | AS không cấp vượt registration. |
| 24 | Confidential Client secret sai. | Token endpoint từ chối authentication. |
| 25 | Client assertion sai `aud` hoặc signature. | Không xác thực Client. |
| 26 | Authorization code bị redeem lần hai. | Không cấp token mới, áp code reuse policy. |
| 27 | SPA gửi `client_secret` từ JavaScript bundle. | Review phát hiện thiết kế không giữ secret được. |
| 28 | Gateway không strip `X-Verified-Subject` từ Client. | Integration/security test fail cho tới khi sửa. |
| 29 | Backend direct access bỏ gateway. | Chặn bởi network/service identity/verification. |
| 30 | RS dùng introspection credential của tenant khác. | AS từ chối/trả metadata theo quyền. |
| 31 | RS gọi AS introspection HTTP 401. | Fail closed, không coi token inactive đã chứng minh. |
| 32 | AS introspection timeout, cache miss. | RS fail closed với lỗi dịch vụ phù hợp. |
| 33 | AS introspection trả `active=false`. | RS từ chối và không tiết lộ nguyên nhân. |
| 34 | Cache dùng key raw token. | Security review phát hiện/log redaction issue. |
| 35 | Cache token issuer A dùng cho issuer B. | Namespace và issuer check ngăn mixing. |
| 36 | User không có quyền revoke target của tenant khác. | Admin API từ chối BOLA. |
| 37 | Mass revoke thiếu approval. | Không thực thi. |
| 38 | Operator quyền logs thử xem secret store. | RBAC chặn khi không có quyền. |
| 39 | CI build xuất credential vào artifact. | Secret scanning/controls phát hiện. |
| 40 | Proxy bỏ mTLS certificate binding. | AS từ chối Client, không tin header giả. |
| 41 | AS cache miss khi DB outage. | Không active=true theo phỏng đoán. |
| 42 | Restore DB trước revoke. | Revocation history/epoch ngăn token hồi sinh. |
| 43 | DPoP replay store unavailable. | Fail closed theo contract. |
| 44 | AS replica stale xử lý refresh. | CAS/fencing ngăn double-use. |
| 45 | JWT access token sai issuer. | RS signature/issuer/profile check từ chối. |
| 46 | JWT token sai audience nhưng ký đúng. | RS từ chối. |
| 47 | JWT ID token gửi như access token. | RS từ chối sai token type/profile. |
| 48 | RS token metadata có scope đúng nhưng user không sở hữu object. | Business authorization từ chối. |
| 49 | WAF/proxy retry `POST /token` sau commit. | Rotation reuse được ghi và xử lý; không cấp hai successor. |
| 50 | User logout, attacker còn token trong cache RS. | Revocation SLO đo chính xác; không hứa tức thì. |
| 51 | AS admin account bị compromise. | Step-up/approval/audit hạn chế thao tác rộng. |
| 52 | APM có raw token trong trace. | Test/redaction audit fail; xử lý leak như incident. |
| 53 | Cùng token được gửi tới nhiều RS với multi-audience policy. | RS kiểm từng expected audience và policy. |
| 54 | Issuer mix-up khi Client dùng hai AS. | Không gửi code/credential sai issuer. |
| 55 | Token exchange/downstream delegation. | Token mới có đúng audience/scope, không truyền token gốc sai mục đích. |
| 56 | Synthetic load tăng traffic introspection. | AS/RS bounded load, circuit breaker, fail closed. |

### 36.1. Test xuyên trust boundary

Một test tốt phải chứng minh chính **boundary** chịu trách nhiệm chặn, ví dụ:

```text
Given:
  token T active=true
  aud(T)="https://tasks-api.example.com"
  scope(T)="tasks:read"

When:
  attacker presents T to Billing API

Then:
  Billing does not rely solely on active=true
  Billing rejects T for audience mismatch
  Billing records safe denial telemetry
  No Billing data is returned
```

### 36.2. Test tấn công kết hợp

```text
1. Tạo synthetic Client Credentials client có scope nhỏ.
2. Giả định attacker lấy Client secret.
3. Xin access token hợp lệ trong scope/audience được cấp.
4. Chứng minh AS từ chối resource/scope ngoài registration.
5. Chứng minh RS từ chối cross-tenant/object access.
6. Disable client + revoke grants/tokens theo policy.
7. Đo AS issuance denial và RS rejection trong revocation SLO.
```

Kiểm thử kết hợp phản ánh năng lực attacker tốt hơn chỉ test một HTTP 401.

## 37. Quan sát, logging và phát hiện attacker

### 37.1. Những tín hiệu nên có

| Hệ thống | Security signal |
|---|---|
| AS token endpoint | Failed Client auth, grant misuse, unexpected scope/resource, issuance spike. |
| AS refresh store | Consumed-token reuse, family revocation, concurrent CAS conflicts, double-successor anomaly. |
| AS introspection | Caller authentication failure, unusual request rate, metadata access denied. |
| RS/Gateway | Wrong audience, missing scope, object authorization denies, direct backend bypass. |
| DPoP/mTLS verifier | Proof replay, thumbprint mismatch, invalid cert chain/binding. |
| Token/permission cache | Stale version, revocation lag, cache poison/invalid schema, failover. |
| Secret manager/CI/CD | Unusual secret reads, key rotation, build/artifact leaks, policy changes. |
| Admin API | Cross-tenant attempts, mass revoke, approval bypass, privileged session anomalies. |
| Network | Suspicious egress, unexpected token endpoint destination, TLS verification errors. |

### 37.2. Không biến monitoring thành nguồn lộ credential

Log nên chứa **request ID, client ID khi được phép, issuer, tenant partition, outcome, source node, state version, token fingerprint HMAC**, không chứa raw tokens, refresh tokens, private keys hoặc nguyên `Authorization` header.

Nếu dùng HMAC fingerprint:

```text
fingerprint = HMAC_SHA256(
    forensic_server_key,
    token_kind + "|" + trusted_issuer_partition + "|" + raw_token
)
```

Khóa HMAC phải được quản lý riêng và phân quyền; fingerprint không thay authentication/authorization. Metric labels nên có cardinality thấp, không dùng token fingerprint hoặc user ID riêng lẻ làm nhãn Prometheus số lượng lớn.

### 37.3. Phân biệt anomaly và bằng chứng compromise

Một token dùng từ IP khác **không tự chứng minh** nó bị đánh cắp; VPN, NAT, mobile roaming và proxy có thể đổi IP. Ngược lại, một attacker có thể ở cùng IP hoặc dùng Client runtime hợp pháp.

Tăng độ tin cậy bằng **cryptographic sender binding, authoritative transaction/version, Client telemetry, access patterns và chứng cứ exfiltration**, và ghi rõ mức độ chắc chắn của kết luận.

## 38. Incident response khi nghi token compromise

### Bước 1 — Xác định credential và actor capability

Token bị lộ là access token, refresh token, Client secret hay DPoP/mTLS private key? Attacker có thể chỉ đang đoán token hay thực sự có credential?

### Bước 2 — Giữ bằng chứng an toàn

Ghi request/operation IDs, issuer/tenant/Client, token fingerprint, thời điểm, affected RS, authoritative state và audit. Không sao chép raw tokens vào ticket/chat.

### Bước 3 — Đánh giá scope và tác động

Có API requests thực sự được phép không? Scope/audience nào? Dữ liệu nào bị truy cập? Attacker có còn khả năng mint/refresh token mới không?

### Bước 4 — Khống chế đúng phạm vi

- Stolen access token: revoke token; cân nhắc grant/family nếu kênh lộ có liên quan.
- Stolen refresh token: revoke family/grant, đánh giá access tokens đang sống.
- Stolen Client credential: disable/rotate Client và revoke tokens/grants liên quan.
- Lost device/XSS: revoke session/family, sửa nguồn lộ, yêu cầu reauthorization.
- Compromised AS/key: kích hoạt quy trình khẩn rộng hơn, kiểm integrity, rotate và rebuild trust.
- Introspection abuse/DoS: rate-limit, isolation/HA mà không fail open.

### Bước 5 — Xác minh hiệu lực

Không chỉ kiểm admin API HTTP 200. Đo từ **AS authoritative revoke commit** tới **RS thực sự từ chối** token qua các vùng/cache; kiểm token endpoint ngừng cấp successor từ family bị revoke.

### Bước 6 — Khôi phục

Phục hồi service/token issuance bằng credential/grant chính đáng, không bật lại secret đã compromise, không “làm sống lại” token revoked để giảm lỗi người dùng.

### Bước 7 — Postmortem

Ghi root cause, attacker preconditions, các control đã thành công/thất bại, blast radius, SLO thực, telemetry gap và test hồi quy phải thêm.

## 39. Checklist dùng trong buổi threat-model review

1. Các **tài sản** access/refresh token, Client credentials, sender keys và token state đã được liệt kê đủ?
2. Ai có thể **đọc** raw token, secret, Redis/cache, logs và backups?
3. Ai có thể **sửa** scope/audience/Client registration, revocation và introspection configuration?
4. Có bản đồ rõ **issuer/tenant/RS audience** và các trust boundaries không?
5. Public Client có tránh nhúng shared secret không?
6. Confidential Client có credential riêng, rotation và scope/resource tối thiểu không?
7. Token entropy và storage/transport có chống guessing và accidental leak không?
8. RS có kiểm đúng issuer, `aud`, scope, expiry, token type và quyền object/tenant không?
9. Gateway có strip headers và bảo vệ đường backend direct access không?
10. AS introspection có xác thực/ủy quyền RS caller và giới hạn metadata không?
11. DPoP/mTLS (nếu có) được verify cryptographically, kể cả replay/key binding không?
12. Refresh rotation có atomic one-time transition, reuse detection và xử lý grace an toàn không?
13. Cache AS và RS có TTL/invalidation/version bảo đảm revocation SLO không?
14. Outage AS/store có **fail closed** mà không tự nhầm với token inactive không?
15. Admin API có per-target authorization, approval và audit chống abuse không?
16. CI/CD, SDK, browser/mobile, proxy và observability có thể làm lộ token từ đâu?
17. Multi-region failover/restore có làm state revoke/consumed lùi không?
18. Threat actor có **token thôi**, **token + secret**, hay **token + sender key**? Đã test từng mức năng lực?
19. Có biết **điều gì còn chưa xác minh**, và owner cần bổ sung bằng chứng không?
20. Có scenario tests cho cross-tenant, wrong audience, replay, revoke lag và DoS không?
21. Có log đủ forensic correlation nhưng **không lưu credential thô** không?
22. Khi Client/AS/RS compromise, có kế hoạch cô lập, revoke, rotate và phục hồi phù hợp không?

Checklist giúp cuộc review tránh “đã bật OAuth nên an toàn”; tính an toàn phụ thuộc **cách triển khai và vận hành ở mỗi boundary**.

## 40. Những hiểu lầm phổ biến về kẻ tấn công

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Chỉ người ngoài Internet mới là attacker.” | User quyền thấp, Client, RS, insider, operator hoặc supply chain đều có thể là điểm xâm nhập. |
| “Opaque token không đọc được nên không bị lạm dụng.” | Bearer token vẫn là credential, có thể bị replay nếu lộ. |
| “`active=true` chứng minh người gửi là Client thật.” | Nó xác nhận trạng thái token, không nhất thiết xác thực bearer presenter. |
| “Đã có scope là khỏi kiểm object ownership.” | Scope và quyền trên object/tenant là các phép kiểm khác nhau. |
| “Client Credentials secret đúng tức là request business hợp lệ.” | Client authentication không thay business authorization. |
| “PKCE ngăn JavaScript độc hại lấy refresh token.” | PKCE bảo vệ code exchange; XSS/runtime compromise là rủi ro riêng. |
| “DPoP/mTLS làm token không thể bị đánh cắp.” | Token và private key có thể cùng bị compromise. |
| “Có Redis cache thì revoke tức thì.” | Cache/replica có stale window và race; cần SLO/invalidation. |
| “AS không trả introspection thì cho qua để tránh downtime.” | Đó là fail open; không có metadata tin cậy thì fail closed. |
| “Cùng token được dùng hai lần là replay tấn công.” | Bearer access token dùng nhiều lần hợp lệ; refresh/proof/code có semantics khác. |
| “IP lạ luôn chứng minh attacker.” | Có roaming/VPN/NAT/proxy; cần nhiều bằng chứng. |
| “Admin có role là được revoke mọi token.” | Phải kiểm tenant/target/approval và audit. |
| “RS-A đã kiểm token nên RS-B không cần kiểm audience.” | Mỗi RS phải bảo vệ own resource boundary. |
| “JWT offline an toàn thu hồi hơn opaque.” | JWT offline thường cần cơ chế bổ sung để revoke trước `exp`. |
| “Một token bị revoke nghĩa attacker không thể xin token mới.” | Attacker còn Client secret/refresh token thì vẫn có thể mint/refresh. |

## 41. Câu hỏi tự kiểm tra

**1.** Attacker đọc được một opaque access token nhưng không hiểu nội dung. Token đó có vô dụng không?  
**Trả lời:** Không. Nếu là Bearer và còn active, attacker có thể thử trình nó tại RS được cấp quyền; opaque format không ngăn dùng chuỗi token.

**2.** Một user có token hợp lệ `tasks:read` cố đọc task thuộc user khác. Đây có phải lỗi Client authentication không?  
**Trả lời:** Không. Đây là rủi ro object-level authorization/IDOR. RS phải kiểm ownership và tenant.

**3.** Token audience Tasks bị gửi tới Billing API; introspection trả `active=true`. Billing có được chấp nhận không?  
**Trả lời:** Không. Billing phải kiểm audience đúng resource; `active=true` không đủ.

**4.** Một RS bị compromise có thể sao chép token Tasks. Kiểm soát nào ngăn token đó dùng ở RS khác?  
**Trả lời:** Audience validation tại từng RS, scope/object policy và sender constraint nếu hỗ trợ; quyền RS introspection cũng phải giới hạn.

**5.** Một SPA dùng PKCE có bảo đảm refresh token đặt trong `localStorage` không thể bị XSS đọc không?  
**Trả lời:** Không. PKCE không bảo vệ storage sau code exchange; cần XSS defenses, architecture token storage và rotation/sender constraint.

**6.** Confidential Client secret bị lộ nhưng refresh token không bị lộ. Attacker có thể gây gì nếu Client được phép `client_credentials`?  
**Trả lời:** Attacker có thể xin access token mới trong grant/scope/audience được phép nếu AS chỉ yêu cầu secret đó; cần rotate/disable Client và kiểm token đã phát.

**7.** Refresh token đã consumed được gửi lại. Có chắc attacker đánh cắp token không?  
**Trả lời:** Chưa chắc. Có thể là retry/lost response/multi-tab; AS phải áp replay policy và điều tra authoritative state.

**8.** RS có thể tin `X-Verified-Subject` do Client gửi tới backend trực tiếp không?  
**Trả lời:** Không. Chỉ dùng context được tạo qua trusted gateway/service identity, strip untrusted headers và chặn bypass.

**9.** DPoP access token có thể dùng nhiều requests không?  
**Trả lời:** Có, nếu mỗi request có proof hợp lệ và mới theo policy; không chấp nhận replay cùng proof `jti` trong acceptance window.

**10.** Người quản trị bị compromise và có quyền revoke một tenant. Điều gì ngăn ảnh hưởng tenant khác?  
**Trả lời:** Per-target authorization, tenant binding, least privilege, approval và audit management API.

**11.** AS introspection timeout khi RS cache miss. Có được mặc định token hợp lệ?  
**Trả lời:** Không. Không thể xác minh nên fail closed và dùng lỗi dịch vụ phù hợp.

**12.** Vì sao chỉ xóa Redis cache khi revoke chưa đủ?  
**Trả lời:** Một stale in-flight read có thể ghi active trở lại; cần version/tombstone/CAS và authoritative consistency theo SLO.

**13.** Một Bearer access token dùng 50 API calls trong 5 phút có tự chứng minh replay tấn công?  
**Trả lời:** Không. Bearer access token bình thường được sử dụng nhiều lần; cần nhìn hành vi, sender evidence, scope/audience và quyền.

**14.** RS nhìn token có scope đúng nhưng user không có quyền với record Billing. Có được cho phép?  
**Trả lời:** Không. Business authorization/object-level permissions vẫn bắt buộc.

**15.** Nếu attacker có cả refresh token và DPoP private key, sender constraint có còn chặn được họ chỉ vì token bound không?  
**Trả lời:** Không nhất thiết. Cần rotation/reuse detection, expiry/revoke, risk monitoring và incident response.

**16.** Nếu kiểm soát tất cả API đều đúng nhưng AS token store bị compromise, threat model có thể bỏ qua rủi ro không?  
**Trả lời:** Không. AS là trust anchor quyết định issuance/state; cần bảo vệ hạ tầng, audit độc lập, integrity và recovery.

**17.** Mass revocation có thể là một loại tấn công không?  
**Trả lời:** Có. Insider/admin account bị chiếm có thể dùng chức năng revoke để gây DoS; cần scoped admin policy và approval.

**18.** “Threat actor có Client ID” và “threat actor có Client secret” có gì khác?  
**Trả lời:** Client ID là định danh, không chứng minh Client identity; secret hợp lệ có thể cho attacker xác thực confidential Client nếu các điều kiện khác thỏa.

**19.** Opaque và JWT khác nhau ở đâu khi bị đánh cắp?  
**Trả lời:** Cả hai Bearer access token đều có thể bị dùng lại nếu lộ. Opaque thường kiểm trạng thái online, JWT có thể xác minh offline; revocation/cache/key considerations khác nhau.

**20.** Kết quả quan trọng nhất của threat model là gì?  
**Trả lời:** Tài liệu hóa năng lực attacker, assets, trust boundaries, đường tấn công, kiểm soát đã kiểm chứng, residual risk, tests và kế hoạch xử lý những giả định chưa được xác nhận.

## 42. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): Client/AS/RS, grants, access/refresh tokens, scope, Client authentication và authorization code.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer-token security, truyền token và lỗi `invalid_token`/`insufficient_scope`.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ authorization-code exchange, không thay token storage security.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, AS introspection endpoint, metadata và quyền truy vấn.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): thu hồi access/refresh tokens theo phạm vi và quyền phù hợp.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): ràng buộc tài nguyên/audience khi xin access token.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): delegation/downstream token exchange, tránh token sai audience.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication và sender-constrained token với mTLS.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof JWT, binding với token, `jti` và chống replay.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access-token JWT verification/type/claims, so sánh với opaque introspection.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): threat mitigation hiện đại, refresh rotation/sender constraint, client security.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): assertion JWT, chữ ký, Client identity và audience.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): kiểm thuật toán, keys, issuer/audience và tránh token confusion khi dùng JWT.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): hỗ trợ giảm issuer mix-up trong luồng authorization theo profile.

**Kết luận:** **Kẻ tấn công tiềm năng** trong hệ thống OAuth 2.0 không chỉ là người chưa đăng nhập. Đó có thể là **người dùng quyền thấp, người sở hữu token bị lộ, Client hoặc RS bị chiếm, insider, proxy, AS/token store compromise và bot gây cạn tài nguyên**. Một threat model hữu ích phải chỉ rõ **họ bắt đầu với quyền gì, có thể lấy tài sản nào, vượt boundary nào, gây tác động gì và lớp phòng vệ nào thực sự chặn được**. Opaque token và introspection hỗ trợ xác minh trạng thái, nhưng vẫn cần **least privilege, scope/audience/object authorization, token storage hygiene, rotation/sender constraint, revocation consistency, cache SLO, logging an toàn và fail-closed**. Không suy bảo mật từ tên token hoặc một kết quả `active=true` đơn lẻ; hãy kiểm chứng từng ranh giới bằng kịch bản tấn công và thử nghiệm có kiểm soát.
