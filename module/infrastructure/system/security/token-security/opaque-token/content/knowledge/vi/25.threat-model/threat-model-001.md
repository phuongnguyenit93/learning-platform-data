# Tài sản cần bảo vệ trong threat model cho opaque access token

## Mục tiêu học tập

Sau bài **“Tài sản cần bảo vệ”** thuộc chương **Threat model**, bạn có thể:

- Định nghĩa **asset (tài sản)** trong threat modeling, phân biệt tài sản nghiệp vụ, credential, trạng thái ủy quyền, dữ liệu bảo mật và hạ tầng hỗ trợ.
- Liệt kê những tài sản quan trọng của kiến trúc OAuth 2.0 dùng **opaque access token**: access token, refresh token, grant/consent, client credential, token store, trạng thái thu hồi, dữ liệu introspection, cache, key, cấu hình tin cậy, log và dữ liệu API.
- Mô tả ba thuộc tính **Confidentiality – Integrity – Availability (CIA)** và bổ sung yêu cầu **quyền riêng tư, tính mới của dữ liệu xác minh, khả năng truy vết** khi phù hợp.
- Nhận diện **owner, nơi lưu, nơi truyền, bên được phép đọc/ghi, thời hạn tồn tại và điểm vượt ranh giới tin cậy** của từng tài sản.
- Phân biệt **lộ Bearer token** với **lộ client secret, refresh token, credential introspection hoặc key tạo digest**; mỗi sự cố có phạm vi tác động và cách khắc phục khác nhau.
- Giải thích vì sao **audience, scope, issuer, expiration, revocation và quyền đối tượng** đều là **dữ liệu quyết định ủy quyền** cần bảo vệ tính toàn vẹn, không chỉ là các chuỗi metadata.
- Vẽ luồng dữ liệu từ **Client → Authorization Server (AS) → token store → Resource Server (RS) → dữ liệu nghiệp vụ**; đánh dấu nơi xuất hiện credential và metadata cần tin cậy.
- Xây dựng **asset register, ma trận tài sản–mối đe dọa–biện pháp bảo vệ**, các kịch bản STRIDE, yêu cầu kiểm thử và phản ứng sự cố thực tế.

## 1. Threat model bắt đầu từ tài sản, không bắt đầu từ công cụ

Trong thiết kế bảo mật, **tài sản cần bảo vệ** là bất cứ thứ gì mà nếu bị **tiết lộ, sửa sai, sử dụng trái phép, mất mát hoặc không còn sẵn sàng**, hệ thống có thể gây thiệt hại cho người dùng, doanh nghiệp hoặc các thành phần khác.

Với OAuth 2.0, tài sản không chỉ là “token”. **Token là một credential hoặc đại diện của một grant**, cho phép truy cập những dữ liệu và thao tác nghiệp vụ có giá trị. Một threat model tốt cần trả lời:

1. **Chúng ta bảo vệ điều gì?** Ví dụ đơn hàng người dùng, tiền, quyền hoàn tiền, access token, refresh token, secret của backend.
2. **Tài sản hiện ở đâu?** Browser, thiết bị mobile, BFF, AS database, cache của RS, queue, backup, secret manager.
3. **Ai được phép sử dụng hoặc thay đổi?** AS, Client được đăng ký, RS được ủy quyền, quản trị viên và các workload chuyên biệt.
4. **Điều gì có thể xảy ra nếu tài sản bị lộ hoặc sửa đổi?** Replay Bearer token, tự xin token mới, vượt audience, nâng scope, mở rộng quyền đối tượng.
5. **Làm sao phát hiện và khắc phục?** Introspection, thu hồi, rotation, kiểm soát truy cập, audit, TTL, phân đoạn miền tin cậy, kiểm thử.

**Không nên chỉ lập danh sách các lỗ hổng như XSS, SQL injection, SSRF.** Chúng là phương thức tấn công; mức độ ưu tiên phải dựa vào **tài sản nào bị ảnh hưởng và hậu quả của việc xâm phạm**.

### 1.1. Ba thuộc tính CIA và những yêu cầu mở rộng

| Thuộc tính | Câu hỏi | Ví dụ trong opaque token |
|---|---|---|
| **Confidentiality – Bí mật** | Ai có thể đọc hoặc sao chép giá trị? | Refresh token và client secret không được lộ trong log/backup. |
| **Integrity – Toàn vẹn** | Ai có thể tạo, sửa, thu hồi hoặc giả mạo trạng thái? | Attacker không được sửa `aud`, `scope` hay `active` trong nguồn dữ liệu được RS tin. |
| **Availability – Sẵn sàng** | Thành phần cần thiết còn phục vụ trong mức độ cam kết? | RS cần có khả năng xác minh token, AS introspection không bị tê liệt do quá tải. |
| **Privacy – Quyền riêng tư** | Dữ liệu chủ thể/tenant bị tiết lộ quá phạm vi cần thiết không? | Introspection không để RS không liên quan đọc `sub` của token bên khác. |
| **Freshness – Độ mới của trạng thái** | Quyết định ủy quyền có phản ánh thu hồi/thay đổi quyền gần đây không? | Cache `active:true` cũ có thể làm chậm phát hiện token revoked. |
| **Accountability – Khả năng truy vết** | Có điều tra được sự kiện mà không lưu credential thô không? | Audit record việc cấp/thu hồi token bằng ID nội bộ và correlation ID. |

Trong phần còn lại, chúng ta dùng **CIA** làm trục đánh giá chính, đồng thời bổ sung **privacy, freshness, auditability** khi chúng làm thay đổi quyết định kiến trúc.

### 1.2. Tài sản gốc và tài sản hỗ trợ

- **Tài sản gốc (business assets):** dữ liệu đơn hàng, hồ sơ người dùng, số dư, quyền thực hiện thanh toán/hoàn tiền, dữ liệu khách hàng.
- **Tài sản cho phép truy cập (security assets):** access token, refresh token, grant, consent, session, client secret, khóa sender-binding.
- **Tài sản quyết định ủy quyền:** token state, scope, audience, issuer, expiry, revocation và policy kiểm soát đối tượng.
- **Tài sản hạ tầng hỗ trợ:** AS, token database, introspection endpoint, các cache, secret manager, cấu hình mạng, TLS, log và backup.

Một database token store có thể là tài sản hỗ trợ, nhưng **khi bị sửa trái phép** nó trực tiếp làm sai trạng thái token, ảnh hưởng đến tài sản gốc. Vì vậy, đánh giá mối đe dọa phải đi theo **chuỗi tác động**, không chỉ dừng ở tên thành phần.

## 2. Phạm vi hệ thống OAuth 2.0 được phân tích

Bài dùng kiến trúc mẫu:

| Thành phần | Ví dụ | Vai trò |
|---|---|---|
| **Authorization Server** | `auth.example.test` | Xác thực Client/grant, phát opaque token, introspect và revoke. |
| **Public Client** | `shopping-spa` | Xin token theo authorization code + PKCE, không giữ client secret tĩnh đáng tin. |
| **Confidential Client** | `billing-worker` hoặc BFF | Xác thực với AS bằng credential server-side, giữ token theo policy. |
| **Resource Server 1** | `orders-api` | Kiểm tra token và phân quyền đơn hàng. |
| **Resource Server 2** | `payments-api` | Kiểm tra token và phân quyền thanh toán. |
| **Token store** | Database do AS kiểm soát | Lưu khóa tra cứu, metadata và trạng thái cấp/thu hồi. |
| **Introspection endpoint** | `/oauth2/introspect` | Cung cấp trạng thái token cho caller đã được AS ủy quyền. |
| **Secret manager/KMS** | Kho bí mật quản lý riêng | Bảo vệ Client credential, khóa HMAC, khóa ký và credential RS. |
| **Cache** | Cache tại AS/gateway/RS | Lưu kết quả xác minh có TTL, giảm tải phụ thuộc. |
| **Hệ thống log/backup** | Audit, telemetry và snapshot | Điều tra và phục hồi, không được trở thành nơi phát tán credential. |

Đây là một **kiến trúc minh họa**, không phải cấu trúc triển khai duy nhất của OAuth. Một AS có thể dùng state store khác database quan hệ; RS có thể nhận dữ liệu xác minh qua một gateway đáng tin. Điều bất biến là phải xác định **nguồn thẩm quyền** của mỗi quyết định.

### 2.1. Sơ đồ luồng dữ liệu và vị trí tài sản

~~~mermaid
flowchart LR
    U["Người dùng / thiết bị"] -->|"Đăng nhập, thao tác"| C["Client hoặc Browser"]
    C -->|"Authorization Code + PKCE / token request"| AS["Authorization Server"]
    AS -->|"Đọc ghi token state"| DB[("Token Store")]
    AS -->|"Client secret/RS credential trong hệ thống bảo vệ"| SM["Secret Manager"]
    AS -->|"Opaque access token, refresh token nếu cấp"| C
    C -->|"Bearer access token qua TLS"| GW["API Gateway (tùy chọn)"]
    GW -->|"Route đã được xác thực"| RS["Resource Server"]
    RS -->|"Introspection bằng credential RS"| AS
    RS -->|"Tra scope/subject/tenant/object"| D[("Dữ liệu nghiệp vụ")]
    RS -->|"Cache trạng thái tạm"| CACHE[("Introspection Cache")]
    AS -->|"Audit đã giảm dữ liệu nhạy cảm"| LOG["Audit/Monitoring"]
    RS -->|"Audit đã giảm dữ liệu nhạy cảm"| LOG
~~~

Đường kết nối trong sơ đồ diễn tả **luồng dữ liệu/trách nhiệm**. Trong triển khai thật, có thể có proxy, WAF, load balancer, message broker và nhiều region. Mỗi cạnh đó cần xác định **credential nào đi qua, dữ liệu nào được phép tiết lộ và ai xác nhận bên gửi**.

### 2.2. Luồng yêu cầu từ Client tới dữ liệu

~~~mermaid
sequenceDiagram
    autonumber
    participant C as OAuth Client
    participant AS as Authorization Server
    participant DB as Token Store
    participant RS as Resource Server
    participant DATA as Business Data

    C->>AS: Token request theo grant và Client authentication phù hợp
    AS->>AS: Xác định client, subject, scope, audience, lifetime
    AS->>DB: Persist token metadata và trạng thái
    DB-->>AS: COMMIT / xác nhận
    AS-->>C: Opaque Bearer access token
    C->>RS: Authorization: Bearer token
    RS->>AS: POST /introspect bằng credential riêng của RS
    AS->>DB: Tra trạng thái token theo lookup key
    DB-->>AS: active/expiry/revocation/metadata
    AS-->>RS: active, scope, aud, exp... theo quyền caller
    RS->>RS: Kiểm tra issuer, audience, scope, sender proof nếu có
    RS->>DATA: Kiểm tra quyền user/tenant trên object
    DATA-->>RS: Dữ liệu được phép
    RS-->>C: API response
~~~

**Cần bảo vệ cả dữ liệu cấp quyền tại AS và việc áp dụng quyền tại RS.** Mã Client/HTTP header không thể tự chứng minh quyền truy cập dữ liệu doanh nghiệp.

## 3. Phương pháp lập danh mục tài sản

Để tránh bỏ sót, mỗi tài sản nên có ít nhất các thuộc tính:

| Trường trong asset register | Câu hỏi cần trả lời |
|---|---|
| **Asset ID / tên** | Định danh duy nhất, tránh “token” chung chung. |
| **Business purpose** | Giá trị mà tài sản hỗ trợ và hậu quả khi xâm phạm. |
| **Owner** | Nhóm chịu trách nhiệm kiểm soát, rotation, revocation và phục hồi. |
| **Trust boundary** | Thành phần, process, tenant hoặc vùng mạng nào được dùng. |
| **Storage / in-transit** | Nơi lưu, cache, backup và nơi dữ liệu đi qua. |
| **Authorized access** | Ai được đọc, tạo, cập nhật hoặc thu hồi. |
| **CIA priority** | Đặc biệt cần bảo mật, toàn vẹn hay tính sẵn sàng? |
| **Lifetime / retention** | Token TTL, log retention, key rotation, backup lifetime. |
| **Threat / abuse case** | Mối đe dọa gắn trực tiếp với tài sản. |
| **Controls / verification** | Cách giảm nguy cơ và test chứng minh control hoạt động. |

Ví dụ bản ghi ngắn:

~~~yaml
# Ví dụ asset register; không chứa credential thực
id: A01
name: Opaque access token
owner: Identity Platform + OAuth Client owner
where: Client memory/BFF token cache, request Authorization header
sensitive: true
lifetime: short, defined by AS
protected_properties: [confidentiality, integrity, freshness]
threats: [token_theft, same_audience_replay, cross_api_substitution]
controls: [TLS, redaction, audience_scope, introspection, expiry, revocation]
verification: [wrong_audience_401, revoked_token_401, log_redaction]
~~~

Đây là **mẫu công cụ tư duy**, không phải schema YAML chuẩn OAuth. Các trường `owner` và `controls` cần được điền theo tổ chức thực tế, không chỉ sao chép ví dụ.

## 4. Danh mục tài sản ưu tiên cho hệ thống opaque token

Bảng dưới đây là điểm bắt đầu cho một buổi threat modeling. **C/I/A** biểu diễn mức ưu tiên tương đối trong kiến trúc mẫu (C=bí mật, I=toàn vẹn, A=sẵn sàng), không phải phép chấm điểm rủi ro tự động.

| ID | Tài sản | Nơi xuất hiện | Ưu tiên | Chủ sở hữu gợi ý |
|---|---|---|---|---|
| **A01** | Raw opaque **access token** | Client/BFF, HTTP header, token endpoint response. | **C, I** | Client owner; AS quản lý trạng thái. |
| **A02** | **Refresh token / token family** | Client/BFF, AS token store. | **C, I** đặc biệt cao | AS và Client owner. |
| **A03** | **Authorization code, PKCE verifier, state/nonce** | Browser redirect, Client transaction, AS. | **C/I** theo từng giá trị | Auth flow owner. |
| **A04** | **Client secrets, private keys, mTLS certificates/keys** | Confidential Client, secret manager, AS. | **C, I** | Workload/Identity owner. |
| **A05** | **RS introspection credentials** | RS/gateway và AS. | **C, I, A** | RS owner và AS. |
| **A06** | **AS token store + lookup HMAC keys** | AS database, KMS, backup. | **I, C, A** | Identity Platform. |
| **A07** | **Grant, consent, session và revocation state** | AS, grant store, event/cache. | **I, freshness** | Identity Platform + product. |
| **A08** | **Audience, scope, issuer và route policy** | AS registration, RS/gateway config. | **I** rất cao | Identity + API owners. |
| **A09** | **Introspection responses và authorization cache** | AS–RS link, RS memory, gateway. | **I, freshness, privacy** | RS owner. |
| **A10** | **Protected user/business data** | RS, dữ liệu nghiệp vụ, API response. | **C, I, A, privacy** | Business/API owner. |
| **A11** | **Sender-constraining keys/proofs** nếu có | Client key store, TLS, DPoP proof. | **C/I** | Client/RS/AS owners. |
| **A12** | **Configuration trust anchors** | AS issuer metadata, TLS trust, allowed audiences. | **I, A** | Platform/SRE/Identity. |
| **A13** | **Audit logs, traces, security events** | Telemetry và SIEM. | **I, C, A** | Security Operations. |
| **A14** | **Backup, snapshots, deployment artifacts** | Storage/CI/CD/DR. | **C, I, A** | SRE/Platform. |
| **A15** | **Khả dụng token issuance/introspection** | AS, DB, network, gateway, caches. | **A**, nhưng có tác động tới I nếu fail open | SRE + Identity/RS. |

**Tài sản quan trọng nhất thường là dữ liệu và quyền thao tác nghiệp vụ (A10)**. Access token và các credential đứng trước nó trong chuỗi tấn công: nếu bị lộ hoặc cấu hình sai, tài sản gốc có thể bị truy cập trái phép.

### 4.1. Độ nhạy không bằng độ dài của bí mật

- Token 256 bit ngẫu nhiên có thể là **credential mạnh** nhưng nếu bị lộ vẫn dùng được theo Bearer semantics.
- `client_id` công khai không phải bí mật, nhưng bản ghi Client registration/policy phải được bảo vệ **tính toàn vẹn**.
- `aud` và `scope` không nhất thiết là bí mật, nhưng nếu kẻ tấn công sửa được nguồn dữ liệu AS/RS tin, thiệt hại có thể lớn.
- Introspection response có thể chứa `sub`, Client ID, scope và những metadata nhạy cảm, dù không chứa raw token.
- Một key dùng tra cứu HMAC không phải access token, nhưng lộ key và database cùng lúc làm giảm hiệu quả các lớp bảo vệ.

**Threat model không chỉ bảo vệ “secret”** mà còn bảo vệ những **giá trị quyết định** và **dịch vụ làm chứng** cho quyền truy cập.

## 5. A01 — Raw opaque access token là tài sản có thể bị lạm dụng

Bearer access token là **credential được Client trình với Resource Server**. Trong module này, token là opaque, nên RS **không tự đọc scope/audience/exp từ chuỗi** mà thường xác minh qua AS introspection.

Ví dụ:

~~~http
GET /orders/123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <opaque-access-token>
~~~

### 5.1. Những nơi token có thể lộ

- JavaScript/browser memory nếu SPA trực tiếp giữ token; **XSS** có thể đọc hoặc sử dụng token.
- Mobile app storage, crash dump, thiết bị root/jailbreak hoặc malware.
- Proxy/gateway log, tracing, analytics có capture `Authorization`.
- URL query, redirect, Referer/history nếu Client truyền token sai kênh.
- Debug dumps, exception messages, CI integration tests hoặc support ticket.
- Dịch vụ downstream bị forward token không đúng audience.
- Shared cache có khóa từ raw token bị đưa vào logs.

**Mất bí mật của token không nhất thiết phải có khả năng sửa token store.** Attacker chỉ cần chuỗi Bearer còn hiệu lực và một API mà token được cấp quyền.

### 5.2. Lộ token dẫn tới hậu quả gì?

| Điều kiện | Khả năng tác động |
|---|---|
| Token vẫn **active**, audience đúng RS, scope đủ, không có sender binding. | Attacker có thể thử dùng token ở **chính RS đó**. |
| Token active nhưng được gửi sang RS khác không thuộc audience. | RS phải từ chối **cross-resource token substitution**. |
| Token có scope đọc nhưng endpoint cần scope ghi. | RS phải từ chối **insufficient_scope**. |
| Token đã hết hạn/thu hồi và AS trả inactive. | RS phải từ chối khi có kết quả xác minh tin cậy. |
| Token là mTLS/DPoP-bound và attacker không có bằng chứng khóa phù hợp. | Việc replay giá trị token đơn lẻ bị giảm hiệu lực. |
| Token đúng scope/aud nhưng object không thuộc chủ thể. | Quyền object/tenant phải chặn. |

**Opaque không đồng nghĩa không thể đánh cắp hoặc replay.** Nó chỉ không cho RS/Client suy nội dung từ chuỗi bằng cách decode như JWT claim.

### 5.3. Các biện pháp bảo vệ A01

1. Sinh token bằng **CSPRNG**, entropy phù hợp; không dùng ID tuần tự có thể đoán.
2. Dùng **TLS** cho token endpoint và API; không chuyển Bearer token qua URL query khi có phương án an toàn.
3. Không log token thô, dùng **redaction** cho header và request body nhạy cảm.
4. Bảo vệ Client: chống XSS, dependency compromise, secure storage, cân nhắc **BFF** để giữ token server-side khi phù hợp.
5. Giới hạn **scope, audience và lifetime**; không phát token “dùng mọi API” nếu không cần.
6. Kiểm tra **active, expiry, revocation** tại RS theo cơ chế tin cậy.
7. Khi mô hình yêu cầu, dùng **sender-constrained token** như mTLS-bound hoặc DPoP-bound.
8. Có cơ chế thu hồi và giới hạn TTL introspection cache để kiểm soát cửa sổ lạm dụng.

### 5.4. Bằng chứng cần kiểm thử

Một bài test phải xác nhận:

~~~text
Token O: active=true, aud=orders-api, scope=orders:read

Test 1: GET orders-api /orders/123
    -> Xét tiếp quyền dữ liệu, không chỉ check token.

Test 2: GET payments-api /payments/456
    -> Reject do wrong audience.

Test 3: POST orders-api /orders/123/cancel
    -> Reject khi thiếu orders:cancel.

Test 4: Revoke Token O, chờ cache hết hạn theo SLO
    -> Reject token đã revoked.

Test 5: Gửi token có sender binding nhưng không có proof
    -> Reject theo profile.
~~~

Nếu Test 2 fail, vấn đề thường là **tính toàn vẹn của audience policy** hoặc thiếu kiểm tra ở RS, không nhất thiết là token bị tạo sai định dạng.

## 6. A02 — Refresh token và token family có giá trị dài hạn hơn

**Refresh token** dùng để xin access token mới theo grant khi AS cho phép. Nếu attacker có refresh token hợp lệ, họ có thể thử tạo **nhiều access token** thay vì chỉ lạm dụng một token ngắn hạn.

### 6.1. Tài sản cần bảo vệ

- **Giá trị refresh token** Client đang giữ.
- **Token family/generation**, nếu AS hỗ trợ refresh token rotation.
- **Trạng thái đã dùng, thay thế, revoked, expired** ở AS.
- **Ràng buộc với Client, grant, subject và sender**.
- **Quy tắc phát hiện reuse/replay** và quy trình thu hồi family.

Ví dụ rotation:

~~~text
Client có RT1
  -> POST /token grant_type=refresh_token, RT1
AS cấp AT2 + RT2; RT1 không còn được dùng theo policy.

Attacker gửi lại RT1 sau đó:
  -> AS phát hiện reuse theo cơ chế rotation
  -> có thể thu hồi token family/grant theo policy.
~~~

**Rotation không tự ngăn attacker đang điều khiển phiên hợp lệ** hoặc có khả năng sử dụng refresh token trước Client. Nó giúp phát hiện một số dạng replay; yêu cầu triển khai nhất quán và phối hợp nhiều instance.

### 6.2. Nguy cơ và bảo vệ khác access token

| Rủi ro | Vì sao nghiêm trọng | Kiểm soát |
|---|---|---|
| RT xuất hiện trong log/token endpoint body. | Có thể xin AT mới nhiều lần. | Redaction, TLS, quyền truy cập log. |
| SPA lưu RT lâu dài và bị XSS. | Script độc hại có thể chiếm phiên hoặc thực hiện refresh. | Chống XSS, BFF, rotation/sender constraint theo policy. |
| Nhiều instance dùng cùng RT1 sau khi rotate. | Có thể kích hoạt reuse detection và family revocation. | Single-flight, distributed coordination/CAS, atomic token bundle. |
| AS timeout sau khi tiêu thụ RT1. | Client không biết RT2 đã được cấp chưa. | Recovery theo AS, không retry mù RT1. |
| RT không có absolute/inactivity lifetime. | Credential có thể tồn tại lâu ngoài dự kiến. | Chính sách thời hạn và thu hồi grant/session. |
| Client secret bị lộ cùng RT. | Attacker có thể đáp ứng cả xác thực Client và refresh grant. | Xoay secret, thu hồi RT/grant, điều tra token đã cấp. |

Theo [RFC 9700](https://www.rfc-editor.org/rfc/rfc9700), bảo vệ refresh token khỏi replay là một yêu cầu quan trọng, nhất là với public clients được cấp refresh token; các cơ chế gồm sender constraint và refresh token rotation theo profile/policy.

## 7. A03 — Authorization code, PKCE verifier, state và nonce

Đây là các **tài sản ngắn hạn**, thường chỉ sống trong một giao dịch ủy quyền, nhưng nếu bị can thiệp có thể dẫn đến **cấp token trái phép hoặc gắn nhầm phiên**.

| Giá trị | Vai trò | Cần bảo vệ gì? |
|---|---|---|
| **Authorization code** | Giá trị AS trả cho Client để đổi access token; ngắn hạn, dùng một lần. | Không lộ qua open redirect/log; ràng buộc Client và redirect. |
| **PKCE `code_verifier`** | Bí mật tạm thời do Client tạo cho giao dịch code. | Giữ khỏi kẻ chặn code, không log, không dùng chung giữa giao dịch. |
| **`code_challenge`** | Giá trị dẫn xuất từ verifier gửi tới AS khi authorize. | Tính toàn vẹn của ràng buộc `S256`; không phải secret giống verifier. |
| **`state`** | Liên kết callback với giao dịch Client đã khởi tạo. | Giá trị ngẫu nhiên và kiểm tra đúng để chống CSRF/nhầm giao dịch. |
| **OIDC `nonce`** | Ràng buộc ID token/authorization flow theo profile OIDC. | Kiểm tra khi profile yêu cầu; không phải access token hoặc PKCE. |
| **Redirect URI** | Đích nhận authorization response. | Đăng ký, so khớp chính xác theo quy tắc áp dụng, tránh open redirect. |

**PKCE không phải Client authentication** và cũng không ngăn Bearer token đã cấp bị replay nếu token bị đánh cắp. Nó bảo vệ **authorization code exchange**, một ranh giới khác với introspection và API authorization.

### Kịch bản thay đổi toàn vẹn

Một Client làm việc với nhiều AS có thể bị **authorization-server mix-up** nếu không ràng buộc callback với issuer thực. Có thể sử dụng issuer identification theo [RFC 9207](https://www.rfc-editor.org/rfc/rfc9207) hoặc cơ chế tương đương theo profile. Không gửi code/verifier đến token endpoint không được xác định tin cậy.

### Cần bảo đảm

- Code verifier sinh từ CSPRNG, dùng **PKCE S256** theo chính sách.
- Code ngắn hạn, dùng một lần, gắn đúng Client và redirect URI.
- State được xác minh khi nhận callback; không bỏ qua chỉ vì redirect cùng domain.
- Authorization response không bị đưa tới domain tấn công.
- Không ghi code/verifier/token response vào telemetry công khai.

## 8. A04 — Client credential, key và quyền cấp token

Confidential Client như `billing-worker` có thể được AS xác thực bằng:

- **client_secret_basic** hoặc phương thức client secret được hỗ trợ;
- **private_key_jwt** với private key được bảo vệ;
- **mTLS** với certificate/private key và chính sách AS;
- Những phương thức client authentication khác đã được AS cho phép.

**Client credential không phải access token.** Nếu attacker đánh cắp client secret, họ có thể cố xin **token mới** trong phạm vi Client/grant được phép; nếu đánh cắp một access token, họ có thể cố gọi **API** ngay khi token còn hiệu lực.

### 8.1. Đánh giá theo từng loại Client

| Môi trường | Phân loại thường gặp | Quy tắc bảo vệ |
|---|---|---|
| SPA chạy JavaScript ở browser | **Public client** | Không hardcode secret làm bằng chứng confidential; Authorization Code + PKCE. |
| Mobile/desktop phân phối rộng | **Public client** trong nhiều mô hình | Không nhúng shared secret; OS storage/PKCE/external browser theo profile. |
| Backend/BFF kiểm soát server | Có thể **confidential** | KMS/secret manager, runtime identity, rotation, TLS và audit. |
| Service-to-service worker | Có thể **confidential** | Credential scope hẹp, Client authentication và token lifetime ngắn. |

**Không coi một secret đóng gói trong mobile binary hoặc frontend bundle là tài sản được giữ bí mật đáng tin.** Ai có bản ứng dụng cũng có thể nghiên cứu/giải mã nó.

### 8.2. Nguy cơ với A04

| Threat | Tác động | Giảm rủi ro |
|---|---|---|
| Secret lộ trong Git hoặc image. | Attacker giả danh Client để xin token. | Revoke/rotate credential, secret manager, scanning và hạn quyền. |
| Private key bị xuất hoặc dùng trái phép. | Attacker tạo Client assertion/proof. | HSM/KMS, quyền ký tách biệt, khóa mạnh, audit và rotation. |
| Sửa Client registration/grant/scope. | Client được cấp quyền lớn hơn mong đợi. | RBAC, change control, audit, kiểm thử policy. |
| Xoay secret nhưng quên job cũ. | Lỗi `invalid_client`, gián đoạn cấp token. | Inventory, canary, dual-secret overlap nếu AS hỗ trợ và không có compromise. |
| Chỉ xoay secret sau sự cố. | Token đã được attacker xin vẫn có thể active. | Đánh giá revoke access/refresh token/grant và cache. |

**Client secret rotation không tự làm access token cũ inactive.** Khi có incident phải đánh giá cả **khả năng xin token mới** và **các token đã phát hành**.

## 9. A05 — Credential introspection của Resource Server

Với opaque token, một Resource Server thường cần gọi **introspection endpoint** của AS theo [RFC 7662](https://www.rfc-editor.org/rfc/rfc7662). AS phải **xác thực và/hoặc ủy quyền** caller để không biến endpoint thành oracle tra cứu token bất kỳ.

Ví dụ:

~~~http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.test
Authorization: Basic <credential-cua-orders-rs>
Content-Type: application/x-www-form-urlencoded

token=<opaque-access-token>&token_type_hint=access_token
~~~

**Credential của `orders-rs` để introspect không nhất thiết là Client secret của `shopping-spa`**. Hai loại credential thuộc hai nhiệm vụ và ranh giới tin cậy khác nhau.

### 9.1. Hậu quả khi A05 bị lộ

Kẻ có credential introspection có thể:

- Gọi AS để tìm trạng thái token mà họ có, trong phạm vi AS cho phép.
- Thu thập metadata như `scope`, `aud`, `sub`, `client_id`, `exp` nếu AS tiết lộ sai phạm vi.
- Tạo tải truy vấn lớn, làm tăng chi phí AS/DB hoặc gây DoS khi thiếu rate limiting.
- Lợi dụng cấu hình quyền quá rộng để kiểm tra token thuộc RS/tenant khác.

**Credential introspection bị lộ không tự cho attacker khả năng phát access token mới** trừ khi cùng credential được phép thực hiện grant khác. Vì vậy nên tách **introspection caller identity** khỏi Client registration có quyền token issuance quá rộng.

### 9.2. Biện pháp bảo vệ

- Credential lưu **server-side** tại RS/gateway, không đưa vào SPA/mobile.
- TLS, URL AS tin cậy và certificate validation.
- **Mỗi RS identity riêng** hoặc phương thức xác thực có quyền giới hạn.
- AS kiểm tra quyền caller được xem loại token/audience/metadata nào.
- Rotation và revocation độc lập với Client secret của ứng dụng xin token.
- Rate limit, audit truy vấn, chống brute-force và không log token thô.
- Kiểm thử khi credential RS bị vô hiệu: RS **fail closed** thay vì bỏ introspection.

### 9.3. Lỗi credential RS không chứng minh token invalid

Nếu AS trả HTTP 401/403 cho introspection vì `orders-rs` xác thực sai, kết luận là **RS không được AS xác minh quyền tra cứu**. Nó **không phải** bằng chứng token mà Client trình đã bị thu hồi.

RS phải tránh cả hai sai lầm:

~~~text
Sai 1: introspection credential không hoạt động -> allow() để giữ uptime.
Sai 2: introspection 401 do credential RS sai -> coi mọi access token inactive.
~~~

Đúng hơn là phân loại **authorization dependency failure**, dùng cache đã xác minh còn hạn theo policy hoặc từ chối với lỗi phụ thuộc phù hợp, thường có thể là HTTP 503. Đây là một yêu cầu **Integrity + Availability** cho quyết định kiểm soát truy cập.

## 10. A06 — Token store và khóa tra cứu là tài sản bảo mật lõi của AS

Trong kiến trúc opaque token có state, AS có thể lưu:

- Lookup key hoặc **digest/HMAC dẫn xuất từ raw token**;
- `client_id`, subject/grant, issuer, tenant;
- `scope`, `audience`, `issued_at`, `expires_at`, `not_before`;
- `revoked_at`, grant/session generation;
- Sender-binding metadata như certificate thumbprint hoặc khóa DPoP khi hỗ trợ.

### 10.1. Quyền sửa bản ghi là quyền tác động tới authorization

Nếu attacker sửa `revoked_at` từ mốc thời gian thành null, token trước đó bị thu hồi có thể **trông active trở lại**. Nếu sửa scope từ `orders:read` thành `orders:read orders:cancel`, RS có thể được AS cung cấp metadata quyền quá rộng.

Vì vậy, với token store, **Integrity đặc biệt quan trọng**: chỉ AS components được phê duyệt mới có quyền tạo, sửa, thu hồi token. Quyền DB write sai có thể nguy hiểm hơn quyền DB read ở một số threat scenario.

| Thao tác trái phép | Tác động lên tài sản |
|---|---|
| Đọc raw access token nếu AS lưu plaintext. | Lộ credential sử dụng được tại RS. |
| Đọc subject, scope, tenant, grant. | Lộ metadata người dùng và tổ chức. |
| Đặt `revoked_at=NULL` cho token đã thu hồi. | Có thể **phục hồi quyền** trái phép. |
| Kéo `expires_at` dài hơn. | Kéo dài cửa sổ lạm dụng token. |
| Thay audience hoặc scope. | Mở rộng RS/endpoint có thể chấp nhận token. |
| Xóa nhiều bản ghi hoạt động. | Gây lỗi xác minh, ảnh hưởng availability. |
| Thay lookup digest của token. | Làm sai ánh xạ token–metadata, có thể gây lỗi hoặc cấp quyền sai. |

### 10.2. Lưu digest thay vì raw token

Một thiết kế có thể dùng:

~~~text
rawOpaqueToken = Base64URL(CSPRNG.randomBytes(32))
lookupDigest = HMAC_SHA256(
    serverLookupKey,
    "oauth2:access-token:v1:" || rawOpaqueToken
)

Database stores:
    lookup_key_version
    lookup_digest
    token metadata
~~~

Đây là **mã giả kiến trúc**, không phải cú pháp ngôn ngữ cụ thể. Nếu raw token ngẫu nhiên đủ entropy, SHA-256 cũng có thể dùng làm digest tra cứu; **HMAC thêm một lớp bảo vệ** khi khóa riêng được giữ tại AS/KMS. HMAC không khắc phục token yếu dễ đoán và không chặn người đã có raw token.

**Lưu digest không làm metadata không còn nhạy cảm.** Subject, tenant, scope, audience và nhật ký cấp quyền vẫn phải giới hạn truy cập.

### 10.3. Xoay HMAC key là một rủi ro availability nếu thiết kế sai

Nếu chỉ có `HMAC(key_v1, rawToken)` trong DB và AS bỏ key_v1 trước khi token cũ hết hạn, AS **không tính được digest tương ứng** để tra cứu token cũ bằng key_v2.

Cần key version, cửa sổ duy trì khóa cũ giới hạn theo lifetime hoặc thu hồi/cấp lại có kế hoạch. Không bao giờ dùng shared key HMAC chung cho mọi môi trường/tenant không có ranh giới đã được đánh giá.

### 10.4. Token issuance phải commit trước response

~~~mermaid
flowchart TD
    A["AS xác thực grant và quyền"] --> B["Sinh token khó đoán"]
    B --> C["Tính lookup digest và metadata"]
    C --> D["Ghi token record trong transaction"]
    D --> E{"COMMIT thành công?"}
    E -->|"Không"| F["Không trả token như đã phát hành"]
    E -->|"Có"| G["Trả opaque token tới Client"]
    G --> H["RS có thể introspect trạng thái đã ghi"]
~~~

Nếu token đã đến Client nhưng record chưa persist, RS có thể từ chối bất ngờ. Nếu AS có read replica chậm, còn phải tính **read-after-write consistency** sau issuance và propagation sau revocation.

### 10.5. Database restore có thể làm sống lại quyền đã thu hồi

~~~text
10:00  Backup chứa Token A đang active.
10:05  AS thu hồi Token A trên primary.
10:10  Khôi phục DB từ backup 10:00 mà không replay revocation.
10:11  Token A có thể lại được coi active.
~~~

Phải bảo vệ **backup integrity/freshness** và quy trình WAL/PITR, revocation log, grant version hoặc cơ chế vô hiệu rộng khi mất dữ liệu trạng thái. **Disaster recovery của token store là một vấn đề authorization integrity**, không chỉ phục hồi database chạy được.

## 11. A07 — Grant, consent, session và revocation state

Một access token không tự tồn tại ngoài ngữ cảnh. Nó có thể phụ thuộc:

- Client đã được đăng ký và còn hoạt động;
- Người dùng/chủ thể đã xác thực/ủy quyền;
- Grant và consent còn hiệu lực;
- Session, tenant, entitlement và chính sách còn phù hợp;
- Token chưa bị AS thu hồi hoặc hết hạn;
- Refresh-token family chưa bị đánh dấu reuse/compromise.

Các trạng thái này là **tài sản quyết định quyền**. Nếu attacker thay đổi consent thành `payments:refund` hoặc đảo lại trạng thái revoked, hậu quả có thể tương tự chỉnh metadata trực tiếp trên token.

### 11.1. Thu hồi grant và mọi token liên quan

Giả sử một người dùng yêu cầu ngắt quyền của Client. Nếu AS chỉ xóa cookie session mà **không thực hiện chính sách vô hiệu token/grant**, access token đang active có thể vẫn được dùng tới khi hết hạn.

Cần xác định trong threat model:

1. **Logout** có thu hồi access token hay chỉ kết thúc phiên Client?
2. **Revocation endpoint RFC 7009** ảnh hưởng loại token/related grant nào?
3. Nếu đổi mật khẩu hoặc phát hiện compromise, có buộc thu hồi refresh token/grant không?
4. Nếu scope/consent thay đổi, token đã cấp còn hiệu lực theo snapshot hay phải bị vô hiệu ngay?
5. Cửa sổ giữa AS commit và RS nhận biết revocation là bao lâu?

Không có một chính sách áp dụng chung cho mọi hệ thống; **hậu quả nếu trạng thái trở nên cũ** phải được ghi vào yêu cầu bảo mật và SLO.

### 11.2. Race condition giữa cấp và thu hồi

Ví dụ:

~~~text
T1: AS bắt đầu revoke grant G.
T2: AS đang issue token mới theo grant G.
T1: UPDATE các token hiện có thành revoked.
T2: COMMIT token mới sau truy vấn cập nhật.
=> Một token mới có thể vẫn active dù grant vừa bị thu hồi.
~~~

Cần transaction/version/lock hoặc kiểm tra generation thích hợp để việc cấp và thu hồi không tạo kết quả trái kỳ vọng. Không tin rằng một câu lệnh UPDATE batch tự giải quyết mọi race condition.

### 11.3. Khả năng truy vết

Security Operations cần biết:

- Ai yêu cầu cấp/thu hồi token;
- Client/subject/grant/issuer nào liên quan;
- Thời điểm state thay đổi và có event invalidation nào;
- Tác động tới RS nào, scope/audience nào;
- Những token nào được AS ghi nhận đã cấp trong cửa sổ nghi bị lạm dụng.

Những thông tin này nên dùng **internal IDs/correlation IDs**, không sao chép raw Bearer/refresh token vào incident report.

## 12. A08 — Scope, audience, issuer và chính sách route là tài sản toàn vẹn

Bản thân các tên như `orders:read` và `orders-api` thường không bí mật. Nhưng **quyền chỉnh chúng ở AS/RS** có thể dẫn đến vượt quyền trên dữ liệu.

| Tài sản chính sách | Nếu sai sẽ ra sao? | Control chủ đạo |
|---|---|---|
| **Trusted issuer/AS** | RS hỏi/nhận metadata từ AS giả hoặc môi trường khác. | Issuer allowlist, TLS, endpoint cấu hình tin cậy. |
| **Audience mapping** | Token dành cho API A được API B chấp nhận. | Exact match hoặc ánh xạ AS–RS tường minh. |
| **Scope catalog** | Endpoint nhạy cảm bị coi chỉ cần scope đọc. | Policy as code, review, integration tests. |
| **Client grant/registration** | Client public được cấp quyền workload quá rộng. | Grant allowlist, Client auth, registration change control. |
| **Resource indicator** | Client được cấp token cho API không có quyền. | AS kiểm tra resource theo RFC 8707 khi hỗ trợ. |
| **Route-to-RS mapping** | Gateway xác minh audience của nhầm backend. | Route-specific policy và tránh bypass gateway. |
| **Tenant/object policy** | Token đúng scope nhưng đọc dữ liệu người khác. | Server-side authorization, isolation và test IDOR/BOLA. |

### 12.1. Đừng nhầm public `client_id` với chứng cứ Client authentication

`client_id` chỉ là định danh. Một SPA biết `client_id=shopping-spa` không có khả năng giữ client secret tĩnh như backend. AS phải dùng **grant/redirect/PKCE** thích hợp, không dựa vào secret hardcode trong bundle.

### 12.2. AS xác định audience, không phải header Client

Ví dụ Client xin token theo [RFC 8707](https://www.rfc-editor.org/rfc/rfc8707):

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <client-authentication>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=orders%3Aread&resource=https%3A%2F%2Fapi.example.test%2Forders
~~~

`resource` là **yêu cầu**, không phải quyền tự cấp. AS quyết định metadata audience thực cấp theo Client/grant/policy. RS chỉ tin audience từ kết quả introspection hoặc hợp đồng xác minh được bảo vệ.

Không tin:

~~~http
X-Audience: payments-api
X-Scopes: payments:refund
X-User: admin
~~~

do Client tự đưa như bằng chứng cấp quyền.

### 12.3. Bảo vệ chống cross-resource replay

Một token:

~~~json
{
  "active": true,
  "aud": ["orders-api"],
  "scope": "orders:read"
}
~~~

phải bị payments-api từ chối **dù `active:true`**. Nếu RS chỉ kiểm tra active và cho phép bất kỳ token nào từ cùng AS, hệ thống dễ bị token substitution giữa những API có ranh giới khác nhau.

**Audience restriction không ngăn replay tại đúng audience**. Nếu Bearer token orders-api bị lộ, attacker có thể thử dùng ở orders-api; khi có yêu cầu cao cần sender constraint như mTLS-bound token [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705) hoặc DPoP [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449).

### 12.4. Policy change là sự kiện an ninh

Khi đổi scope bắt buộc cho endpoint hoặc audience đích của gateway, cần:

- Review code/config bởi owner;
- Phân tách môi trường dev/staging/prod;
- Kiểm thử policy mới và token đã cấp trước đó;
- Audit người thay đổi, lý do và thời gian;
- Invalidate authorization decision cache nếu policy version khác;
- Rollback có kiểm soát, tránh khôi phục cấu hình nguy hiểm.

Không coi file YAML chứa audience/scopes là “không nhạy cảm” chỉ vì không có mật khẩu; nó là tài sản **Integrity**.

## 13. A09 — Introspection response và cache của RS

Theo RFC 7662, AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "active": true,
  "client_id": "shopping-web",
  "sub": "user-42",
  "scope": "orders:read",
  "aud": ["orders-api"],
  "exp": 1893492600
}
~~~

**`active` là trường bắt buộc và phải là Boolean**. Các metadata còn lại là tùy chọn/được AS giới hạn tùy caller và token profile.

### 13.1. Vì sao response là tài sản quan trọng?

RS có thể dùng dữ liệu đó để quyết định **truy cập dữ liệu nhạy cảm**. Nếu một attacker giả mạo response:

~~~json
{
  "active": true,
  "scope": "payments:refund",
  "aud": ["payments-api"]
}
~~~

và RS tin nó, attacker có thể khiến API mở quyền ngoài ý định. Vì vậy, **tính toàn vẹn của kênh AS–RS, endpoint, danh tính AS và bộ xử lý JSON** là tài sản bảo mật cốt lõi.

### 13.2. Không lấy HTTP 200 làm bằng chứng token active

AS có thể trả:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{"active": false}
~~~

Khi token không tồn tại, hết hạn, bị thu hồi hoặc AS không được phép tiết lộ thông tin cho caller, **`active:false`** là kết luận hợp lệ. **HTTP 200 chỉ là thành công của HTTP/introspection request**, không có nghĩa Bearer token hợp lệ.

Ngược lại, **AS timeout/5xx/401 do RS credential sai** là tình trạng **chưa xác minh được**, không được tự biến thành `active:true` hay một kết luận `active:false` đã kiểm tra xong.

### 13.3. Chỉ tin metadata trong đúng ngữ cảnh

| Câu hỏi RS cần trả lời | Lý do |
|---|---|
| AS/issuer nào đã cấp token? | Tránh chấp nhận metadata từ miền tin cậy khác. |
| Caller introspection nào được phép nhìn metadata? | Không lộ thông tin token của RS/tenant khác. |
| Token `active:true` có `aud` đúng API đích? | Chống cross-API replay. |
| Scope có đủ cho endpoint không? | Chống thao tác vượt quyền. |
| `exp`, `nbf` nếu có và binding còn hợp lệ? | Chặn token sai thời gian/bên gửi. |
| Chủ thể có quyền trên object/tenant này? | Chống BOLA/IDOR trên dữ liệu thực. |

**Thiếu `aud` trong response không mặc định nghĩa token được chấp nhận tại mọi API**. Nếu audience là yêu cầu bắt buộc, RS cần nguồn xác minh tin cậy thay thế hoặc từ chối.

### 13.4. Cache active là tài sản có độ mới hạn chế

Giả sử RS cache `active:true` trong 30 giây. AS thu hồi token sau 5 giây. Dù AS đã ghi `revoked_at`, RS có thể vẫn chấp nhận token trong **khoảng 25 giây** còn lại nếu hệ thống không invalidate sớm.

~~~text
cacheTTL = min(configuredMaxTTL, max(0, exp - nowUnixSeconds))
~~~

TTL phải hữu hạn; cache không được chấp nhận token sau expiration. Nếu AS không trả `exp`, policy cần TTL hữu hạn và nguồn thông tin tuổi token đáng tin.

### 13.5. Cache key phải đúng ranh giới

Đừng dùng một cache `active:true` chia sẻ global cho mọi RS mà không xét **issuer, audience, RS caller, tenant hoặc policy**. AS có thể trả metadata khác nhau theo caller, nên kết quả cache của orders-api không tự áp dụng được cho payments-api.

Không đưa raw Bearer token vào cache key hiển thị trong logs/metrics. Có thể dùng khóa dẫn xuất được bảo vệ và encoding namespace không mơ hồ.

**Authorization decision cache** (cho phép object cụ thể) còn nhạy cảm hơn metadata cache: nếu `allow(user-42, order-123)` được lưu, phải ràng buộc với action, object, tenant, policy version và trạng thái thay đổi. Không dùng cache quyết định cũ sau khi quyền đã bị gỡ chỉ vì token vẫn active.

## 14. A10 — Dữ liệu và thao tác nghiệp vụ mới là mục tiêu cuối

Threat model OAuth không nên dừng ở “bảo vệ token”. Attacker thường muốn truy cập hoặc thay đổi **dữ liệu/tài nguyên mà token cho phép tiếp cận**.

Ví dụ trong hệ thống bán hàng:

| Business asset | Tác động nếu C bị phá | Tác động nếu I bị phá | Tác động nếu A bị phá |
|---|---|---|---|
| **Hồ sơ khách hàng** | Rò rỉ PII, địa chỉ, lịch sử mua. | Sai danh tính, thay đổi quyền nhận hàng. | Không truy cập được thông tin cần thiết. |
| **Đơn hàng** | Lộ lịch sử, giá, khách hàng. | Hủy/sửa đơn trái phép, gian lận. | Gián đoạn xử lý giao hàng. |
| **Thanh toán và hoàn tiền** | Lộ dữ liệu giao dịch. | Thanh toán trùng, refund sai tài khoản. | Không xử lý giao dịch hợp lệ. |
| **Tồn kho** | Tiết lộ thông tin kinh doanh. | Đặt sai tồn kho, gây bán quá số lượng. | Không tính được khả năng đáp ứng đơn. |
| **Quyền quản trị** | Lộ danh sách quyền và user. | Tự nâng quyền, thay đổi chính sách. | Không thể quản trị và thu hồi quyền. |

Một Bearer token với `aud=["orders-api"]`, `scope="orders:read"` có thể vẫn gây rò rỉ dữ liệu nếu orders-api **không kiểm tra đơn hàng thuộc user/tenant nào**.

### 14.1. Ba lớp quyết định không được thiếu

~~~text
Layer 1 — Token validity:
    AS có công nhận token đang active không?

Layer 2 — API authorization:
    Token có đúng audience và đủ scope cho endpoint không?

Layer 3 — Object/business authorization:
    Chủ thể/Client có quyền với order-123, payment-456,
    tenant-A và hành động cụ thể không?
~~~

Một số API còn cần thêm risk check, approval nhiều cấp, quota, step-up authentication, idempotency hoặc transaction guards.

**Đúng scope không đồng nghĩa đúng object.** `payments:refund` cũng không tự có nghĩa được hoàn tiền bất kỳ giá trị nào, trong bất kỳ trạng thái nào.

### 14.2. Asset owner nghiệp vụ phải tham gia threat modeling

Team Identity có thể bảo vệ token issuance/introspection, nhưng chỉ **team nghiệp vụ** biết quy tắc như:

- Không được hoàn tiền vượt giá trị đã thanh toán;
- Người dùng chỉ được xem đơn hàng thuộc tài khoản/tenant của họ;
- Một giao dịch đã hoàn tiền không được hoàn lại lần hai;
- Một vai trò support không được xem dữ liệu thanh toán đầy đủ;
- Các hành động rủi ro cao cần phê duyệt bổ sung.

Do đó, asset register phải ghi **business owner** và **security owner**, không gán toàn bộ trách nhiệm cho team OAuth.

## 15. A11 — Khóa và bằng chứng sender-constrained token

**Audience restriction** giúp ngăn token của API A bị dùng tại API B. Nó **không tự ngăn** Bearer token bị phát lại ngay tại API A nếu giá trị token lộ.

Khi yêu cầu giảm rủi ro này, có thể dùng **sender-constrained access token**.

### 15.1. mTLS certificate-bound access token

Theo [RFC 8705](https://www.rfc-editor.org/rfc/rfc8705), AS có thể cấp token ràng buộc với chứng chỉ mTLS của Client. RS phải xác minh bên trình token có chứng chỉ/chứng cứ TLS tương ứng.

**Tài sản cần bảo vệ:**

- Private key của Client;
- Chứng chỉ/chains và cấu hình trust;
- Thumbprint/binding metadata trong AS token state hoặc introspection;
- Kết quả xác thực mTLS tại gateway/RS;
- Channel bảo vệ việc chuyển tiếp thông tin chứng chỉ nếu TLS terminate trước backend.

Một header `X-Client-Cert` đến từ Internet **không phải bằng chứng cryptographic** nếu gateway chưa xác thực và chống spoofing. Token có `cnf` đúng nhưng RS bỏ qua binding vẫn có thể bị lạm dụng như Bearer thuần túy.

### 15.2. DPoP-bound access token

Theo [RFC 9449](https://www.rfc-editor.org/rfc/rfc9449), Client dùng private key để ký DPoP proof; access token được ràng buộc với public key thumbprint. RS phải kiểm tra những thuộc tính phù hợp:

| Tài sản / trường | Cần đảm bảo |
|---|---|
| **Private key DPoP** | Không bị xuất hoặc lạm dụng để ký proof trái phép. |
| **Public key/thumbprint `cnf.jkt`** | Token và proof phải ràng buộc cùng khóa. |
| **`htm`, `htu`** | Proof áp dụng đúng HTTP method/URI theo profile. |
| **`iat`** | Proof nằm trong khoảng thời gian chấp nhận. |
| **`jti` replay cache** | Proof cũ bị phát lại trong cửa sổ cần bị từ chối. |
| **`ath`** | Proof của resource request gắn với access token được trình. |
| **Nonce nếu được yêu cầu** | Client đáp ứng thử thách do AS/RS kiểm soát. |

**DPoP không loại trừ mọi nguy cơ khi môi trường Client bị xâm phạm.** Attacker có thể không xuất được private key nhưng vẫn có thể điều khiển ứng dụng dùng khóa để ký. Cần kết hợp chống XSS/malware, scope/audience hẹp, expiry, revoke và object policy.

### 15.3. Sender binding không thay API authorization

Dù proof hợp lệ, RS vẫn cần:

~~~text
active == true
AND trusted_issuer
AND audience == expected_resource
AND required_scopes_satisfied
AND sender_proof_valid
AND object_tenant_permission_granted
~~~

Một attacker có khóa DPoP/Client đúng nhưng token audience orders-api **không được dùng** tại payments-api. **Proof of possession và audience bảo vệ hai chiều khác nhau**.

## 16. A12 — Trust anchors, cấu hình và chuỗi cung ứng cấu hình

Những giá trị sau có thể không bí mật nhưng phải bảo vệ tính toàn vẹn nghiêm ngặt:

- Issuer và introspection/token endpoint URI do RS/Client sử dụng;
- TLS trust store, certificate validation, danh sách AS đáng tin;
- Client registration, grant type, allowed redirect URI và resource list;
- Audience ID của từng RS, route mapping gateway và scope catalog;
- Policy cache TTL, sender-binding requirement và cờ fail-open/fail-closed;
- Key references (KMS secret version, mTLS key, HMAC key version);
- CI/CD configuration, feature flags và deployment manifests.

### 16.1. Đổi URL introspection có thể phá toàn bộ ranh giới

Nếu RS xây introspection URL từ token, request parameter hoặc header Client:

~~~text
introspectionEndpoint = request.headers["X-AS-URL"]
~~~

attacker có thể khiến RS gửi Bearer token và credential introspection tới đích không tin cậy. **Endpoint phải được lấy từ cấu hình đáng tin, gắn với issuer/tenant/AS đã được phê duyệt**, đồng thời xác thực TLS.

### 16.2. Không được bật fail-open để “chữa” outage

Một cấu hình:

~~~yaml
# Ví dụ cấu hình NGUY HIỂM
authorization:
  skipIntrospectionWhenASUnavailable: true
~~~

có thể làm hệ thống cấp quyền cho token **không có bằng chứng hợp lệ** khi AS lỗi. Đây là một thay đổi **Integrity**, không chỉ Availability.

Thay vì fail open, thiết kế cache còn hạn, high availability, timeout/retry có giới hạn, điều phối rate limit, circuit breaker và thông báo lỗi phụ thuộc nếu không thể xác minh.

### 16.3. Policy as code cần kiểm thử

Một thay đổi audience `orders-api` thành `*"` hoặc so prefix `orders-api*` có thể mở rộng quyền sang API khác. Kiểm tra:

- So khớp audience chính xác hoặc ánh xạ tin cậy tường minh.
- So khớp scope-token đúng, không dùng substring.
- Quyền cập nhật policy chỉ cấp cho owner và được review.
- Test staging/dev/prod không chấp nhận token chéo môi trường.
- Security regression khi thêm route/API mới.
- Audit người đổi policy và rollback có kiểm soát.

## 17. A13 — Logs, metrics, traces và sự kiện bảo mật

Logs vừa là **tài sản để điều tra**, vừa có thể là **nguồn làm lộ credential** nếu không kiểm soát.

### 17.1. Điều nên có trong audit

| Dữ liệu | Giá trị khi điều tra | Cần hạn chế gì? |
|---|---|---|
| Correlation/request ID | Nối chuỗi issuance–introspection–API–revoke. | Không dùng ID làm credential. |
| Client ID/issuer | Xác định bên xin token và miền AS. | Phân quyền xem metadata. |
| Token internal ID/fingerprint dẫn xuất | Tương quan sự kiện một token. | Không log raw token; quản lý retention và khóa nếu dùng HMAC. |
| Scope/audience category | Phân tích quyền bị lạm dụng. | Không sao chép PII/grant payload không cần thiết. |
| Result code và reason class | Phân biệt invalid_client, invalid_grant, invalid_token, insufficient_scope, unavailable. | Không tiết lộ chi tiết xác minh cho caller ngoài. |
| Issued/revoked/cache timings | Đo thời gian sống và propagation lag. | Đồng bộ thời gian/đánh dấu nguồn dữ liệu. |
| Deployment/policy version | Đối chiếu thay đổi config. | Kiểm soát quyền ghi/audit trail. |

### 17.2. Tuyệt đối tránh credential trong telemetry

Những giá trị cần redaction và hạn chế thu thập:

- Raw opaque access token, refresh token;
- Client secret và RS introspection credential;
- DPoP/mTLS private key hoặc Client assertion nhạy cảm;
- Authorization code, PKCE code verifier;
- Header `Authorization`, introspection form body, token endpoint form body;
- URL có token hoặc session secret;
- Full JSON response chứa metadata người dùng quá nhu cầu.

**Một hệ thống log có quyền đọc rộng có thể trở thành đường tấn công quan trọng hơn database token store.** Nên kiểm tra cấu hình proxy, tracing middleware và HTTP debug ở cả AS lẫn RS.

### 17.3. Tính toàn vẹn của audit trail

Nếu attacker có thể xóa/sửa log:

- Hành vi phát token trái phép có thể bị che giấu;
- Không xác định được token nào đã bị cấp khi client secret lộ;
- Không đo được revocation lag hoặc số request bypass;
- Incident response có thể ra quyết định sai phạm vi.

Cần quyền ghi append-only/WORM khi phù hợp, retention, integrity protection, đồng hồ được quản lý, alert khi log pipeline đứt và quy trình truy xuất chứng cứ.

## 18. A14 — Backup, snapshot và artifact triển khai

Một bản backup có thể chứa:

- Token state chưa cleanup;
- Grant, subject, metadata quyền và tenant;
- Phiên bản secret/key nếu quản lý sai;
- Audit log và dấu vết hành vi người dùng;
- Cấu hình issuer, audience, policy tại thời điểm backup.

### 18.1. Bảo vệ confidentiality

- Mã hóa dữ liệu lưu/backup và TLS khi truyền;
- Tách quyền restore, read và delete;
- Không trộn secret production vào môi trường phát triển;
- Chính sách retention, xóa dữ liệu cũ và audit truy cập backup;
- Tránh snapshot chứa raw Bearer/refresh token nếu không cần.

### 18.2. Bảo vệ integrity/freshness khi restore

**Thử nghiệm DR phải bao gồm tình huống token/grant đã bị thu hồi sau thời điểm snapshot.** Nếu restore khiến bản ghi cũ active, cần replay log/transaction, PITR hoặc chính sách vô hiệu hóa an toàn những token bị ảnh hưởng.

Một ứng dụng quay lại code/config cũ cũng có thể **khôi phục policy yếu** như chấp nhận audience wildcard. Backup và artifact vì thế phải được coi là tài sản Integrity, không chỉ Availability.

## 19. A15 — Khả dụng của Authorization Server và đường xác minh

Khi RS cần introspect opaque token, khả năng sẵn sàng của AS/token store/network trở thành **phụ thuộc trực tiếp của API**. Kẻ tấn công có thể nhắm vào endpoint introspection bằng truy vấn khối lượng lớn hoặc token đoán ngẫu nhiên.

### 19.1. Availability không được đánh đổi bằng bypass

| Tình trạng | Quyết định đúng |
|---|---|
| AS trả HTTP 200 `active:true` và metadata hợp lệ. | RS kiểm tra audience/scope/expiry/object trước khi cho phép. |
| AS trả HTTP 200 `active:false`. | Token inactive; thường RS trả 401 invalid_token. |
| AS timeout hoặc DB outage. | Không có bằng chứng mới; dùng cache còn hạn theo policy hoặc fail closed. |
| AS từ chối credential introspection của RS. | Lỗi xác thực hệ thống; không coi mọi token inactive hoặc bỏ kiểm tra. |
| AS quá tải do token lookup bruteforce. | Rate limit, quota, retry/backoff, capacity; không cho phép token chưa xác minh. |
| Cache RS hết hạn khi AS down. | Không dùng cache stale vô hạn chỉ để giữ uptime. |

**Fail closed** bảo vệ tính toàn vẹn của quyết định nhưng có thể làm giảm availability. Threat model phải công khai đánh đổi này và thiết kế HA, caching được phê duyệt, connection pooling, retry hữu hạn và circuit breaker.

### 19.2. Độ sẵn sàng cần đo

- Token endpoint/introspection p95/p99 latency;
- Lỗi xác thực RS caller, timeout và HTTP 429/5xx;
- DB read-after-write và replica lag;
- Rate limit và cache hit ratio theo RS;
- Cache TTL theo expiration, trạng thái invalidation;
- Số request bị fail closed và hậu quả tới API;
- Tỷ lệ token bị revoke vẫn được nhận trong cửa sổ cache.

**Đừng nhầm “RS trả 503 do AS down” với “token bị thu hồi”**. Client không nên refresh token hàng loạt chỉ vì dịch vụ xác minh đang outage.

## 20. Đánh dấu trust boundary trước khi liệt kê tấn công

**Trust boundary** là nơi dữ liệu đi từ miền ít tin cậy hơn sang miền được trao quyền kiểm soát lớn hơn. Mỗi lần một credential hoặc metadata vượt boundary, hệ thống cần xác định **ai xác thực bên gửi, ai kiểm tra tính toàn vẹn và ai chịu trách nhiệm ủy quyền**.

### 20.1. Các ranh giới quan trọng

| Boundary | Dữ liệu đi qua | Bên nhận phải bảo vệ |
|---|---|---|
| **Browser/mobile → AS authorize** | Client ID, redirect URI, state, code challenge, resource/scope request. | Không tin Client tự khai quyền, chống redirect/code interception, kiểm tra grant/PKCE. |
| **Browser/mobile → token endpoint** | Authorization code + verifier hoặc grant hợp lệ. | Code binding, token endpoint security, Client authentication khi cần. |
| **Backend Client → AS token endpoint** | Confidential credential, grant, scope/resource. | TLS, secret storage, client registration/policy. |
| **AS → Client** | Access token, refresh token, TTL, scope. | Kênh truyền bảo vệ, `no-store` khi phù hợp, không log credential. |
| **Client → RS/gateway** | Bearer access token và API request. | Token validation, audience/scope, sender proof nếu có, object auth. |
| **RS → AS introspection** | Raw token, RS caller credential. | AS endpoint tin cậy, TLS, caller authorization, giới hạn metadata. |
| **AS → token database** | Digest lookup, scope/audience/state. | DB RBAC, atomic transactions, integrity, consistency, key separation. |
| **Gateway → backend** | Authenticated identity/authorization context hoặc token. | Không tin header bên ngoài, chống bypass và spoofing, audience đích đúng. |
| **AS/RS → logging/analytics** | IDs, errors, event metadata. | Redaction, retention, access control, log integrity. |
| **DB → backup/DR** | Snapshot state, grant/consent, audit. | Encryption, integrity, replay revocation, restore testing. |

### 20.2. Sơ đồ ranh giới tin cậy

~~~mermaid
flowchart TD
    subgraph Untrusted["Thiết bị / vùng Client không tin cậy hoàn toàn"]
        UI["SPA / Mobile / Browser"]
    end
    subgraph ControlledClient["Môi trường backend Client được kiểm soát"]
        BFF["BFF / Confidential Client"]
    end
    subgraph IdentityDomain["Miền Authorization Server"]
        AS["Token endpoint + Introspection"]
        Store[("Token State + Grant DB")]
        Keys["KMS / Secret Manager"]
        AS --> Store
        AS --> Keys
    end
    subgraph ResourceDomain["Miền Resource Server"]
        Gate["API Gateway"]
        API["orders-api / payments-api"]
        Policy["AuthZ policy / cache"]
        Data[("Dữ liệu nghiệp vụ")]
        Gate --> API
        API --> Policy
        API --> Data
    end
    UI -->|"Authorization Code / Token request"| AS
    UI -->|"Bearer token / session request"| Gate
    BFF -->|"Confidential Client auth"| AS
    BFF -->|"Bearer token"| Gate
    API -->|"Introspection caller auth"| AS
~~~

Một **miền backend được kiểm soát** cũng không đáng tin vô điều kiện: cần least privilege, secret management, audit, hardening và kiểm tra giả mạo nội bộ. Phân chia boundary để quyết định control **ở đâu**, không phải để tuyên bố vùng nội bộ an toàn tuyệt đối.

### 20.3. Ví dụ tài sản đi qua nhiều boundary

Raw access token có thể:

1. Tạo tại AS;
2. Trả tới BFF qua TLS;
3. Lưu tạm ở token cache của BFF;
4. Gửi tới gateway/RS trong Authorization header;
5. Được RS trình tới AS introspection;
6. Không nên xuất hiện trong log/traces hoặc backup không cần thiết.

Nếu bất kỳ thành phần nào **ghi token thô vào hệ thống log truy cập rộng**, confidentiality của A01 có thể bị phá ngay cả khi AS token store rất an toàn.

## 21. Dùng STRIDE để liên kết tài sản với kiểu mối đe dọa

**STRIDE** là một cách phân loại tình huống tấn công, không phải checklist tự động chứng minh hệ thống an toàn.

| STRIDE | Câu hỏi cần đặt | Ví dụ và tài sản bị ảnh hưởng |
|---|---|---|
| **S — Spoofing** | Ai có thể giả danh Client/AS/RS? | Lộ client secret A04; AS URL bị đổi A12; RS introspection caller giả A05. |
| **T — Tampering** | Ai sửa dữ liệu quyết định quyền? | Sửa scope/audience A08, revoked_at/grant A06–A07, cache active A09. |
| **R — Repudiation** | Ai có thể phủ nhận hành động? | Log thiếu integrity A13, không truy vết issued/revoked grant. |
| **I — Information Disclosure** | Credential/PII nào bị đọc trái phép? | Bearer token A01, refresh token A02, metadata introspection A09, dữ liệu đơn hàng A10. |
| **D — Denial of Service** | Phụ thuộc bảo mật nào có thể bị tê liệt? | Introspection/token DB A15, rate-limit sai, credential RS bị rotate hỏng A05. |
| **E — Elevation of Privilege** | Có thể tăng quyền bằng cách gì? | RS bỏ audience/scope A08, sửa grant/policy A07, BOLA tại business API A10. |

**Cách dùng đúng:** Chọn một tài sản cụ thể, xác định boundary, nêu cách kẻ tấn công đạt mục tiêu, hậu quả, điều kiện tiên quyết, control hiện có và kiểm thử xác thực. Không chỉ ghi “STRIDE: Tampering” rồi coi như đã có threat model.

### 21.1. Mẫu ghi một threat scenario

~~~yaml
# Ví dụ threat register, không chứa dữ liệu sản xuất
threat_id: T-004
asset_ids: [A01, A08, A10]
trust_boundary: Client_to_payments_RS
actor: attacker_holds_stolen_orders_token
precondition: token_active_and_bearer
attack: replay_token_to_payments_API
impact: unauthorized_access_if_audience_not_checked
current_controls:
  - trusted_introspection
  - exact_audience_match
  - endpoint_scope_check
  - object_tenant_authorization
verification:
  - test_stolen_orders_token_rejected_by_payments_API
owner: Payments_API_team
status: mitigated_pending_regression_test
~~~

Dòng `status` mô tả **trạng thái giả định của ví dụ**, không phải kết luận về hệ thống đang triển khai. Khi thực hành, mỗi rủi ro phải có owner, điều kiện hoàn tất và bằng chứng từ test/monitoring thật.

## 22. Ưu tiên bảo vệ tài sản theo tác động và khả năng bị khai thác

Không có nghĩa mọi tài sản đều có cùng mức độ rủi ro. Ví dụ:

- **Access token orders:read** bị lộ có thể làm lộ dữ liệu đơn hàng trong một phạm vi nhất định.
- **Refresh token** bị lộ có thể cho attacker tiếp tục xin nhiều access token.
- **Client secret của payments:refund workload** bị lộ có thể mở khả năng xin token mới với quyền rủi ro cao.
- **RS policy chấp nhận mọi audience** có thể mở một loại lỗ hổng cho nhiều Client/token.
- **AS database write permission** bị chiếm có thể ảnh hưởng trạng thái hàng loạt token/grant.

### 22.1. Mô hình đánh giá định tính

Một cách đơn giản là đánh giá **Likelihood (L)** và **Impact (I)** theo mức 1–3. Đây là **ví dụ phương pháp**, không phải tiêu chuẩn xếp hạng an ninh bắt buộc.

| Mức | Likelihood | Impact |
|---|---|---|
| **1 — Thấp** | Cần điều kiện khó xảy ra hoặc quyền truy cập hiếm. | Phạm vi nhỏ, dễ phục hồi, không chạm dữ liệu nhạy cảm. |
| **2 — Trung bình** | Có một số điều kiện khả thi, tồn tại bề mặt tấn công. | Ảnh hưởng một Client/RS hoặc nhóm người dùng. |
| **3 — Cao** | Bề mặt dễ bị khai thác hoặc có tín hiệu compromise. | Mất quyền truy cập/hàng loạt dữ liệu, gian lận, lộ credential dài hạn. |

**Điểm ưu tiên sơ bộ = L × I**, sau đó điều chỉnh bởi khả năng phát hiện, blast radius, dependency và nghĩa vụ pháp lý. Đây là **công cụ hỗ trợ thảo luận**, không được biến thành công thức khẳng định rủi ro khách quan khi chưa có threat intelligence và bằng chứng vận hành.

### 22.2. Ví dụ ma trận ưu tiên

| Kịch bản giả định | Tài sản | L | I | Điểm | Biện pháp ưu tiên |
|---|---|---:|---:|---:|---|
| SPA log raw access token vào analytics. | A01, A13 | 3 | 2 | **6** | Redact logs, cắt quyền đọc, revoke token có nguy cơ. |
| payments-api bỏ qua audience khi introspect. | A08, A09, A10 | 2 | 3 | **6** | Enforce exact audience, regression test gateway/RS. |
| AS database cho introspection worker quyền UPDATE scope. | A06, A08 | 2 | 3 | **6** | DB least privilege, audit, restrict write access. |
| Một BFF worker lỡ dùng refresh token đã rotate. | A02 | 2 | 2 | **4** | Single-flight/CAS, recovery, reuse detection. |
| RS introspection không có timeout/circuit breaker. | A15 | 2 | 2 | **4** | SLO, timeout, bounded retry và HA. |
| Backup cũ phục hồi token revoked thành active. | A06, A07, A14 | 1 | 3 | **3** | PITR/replay revocation, DR testing và invalidation policy. |

Những điểm trên **chỉ minh họa cách quyết định thứ tự làm việc trong một workshop**. Một kịch bản likelihood thấp nhưng tác động thảm họa vẫn có thể cần ưu tiên cao theo chính sách tổ chức.

### 22.3. Xếp ưu tiên theo chuỗi gây hại

Một asset register tốt trả lời **đường dẫn hậu quả**:

~~~text
Attacker đánh cắp Client secret
  -> Xin opaque access token mới từ AS
  -> Token còn active, aud=payments-api, scope=payments:refund
  -> RS thiếu business approval hoặc idempotency
  -> Refund trái phép / gây thiệt hại tài chính
~~~

Từ chuỗi này, kiểm soát cần đặt ở **nhiều lớp**: secret manager/rotation, Client authorization hẹp, token issuance audit, audience/scope check, business approval, idempotency và cơ chế thu hồi.

Nếu chỉ “tăng độ dài client secret” mà không kiểm soát lộ log, scope hoặc quyền hoàn tiền, threat model chưa giải quyết được chuỗi tấn công.

## 23. Ba kịch bản tấn công xuyên suốt

### 23.1. Kịch bản A — Access token bị lộ rồi replay tại đúng audience

**Tài sản bị đe dọa:** A01, A09, A10.

**Giả định:** shopping-spa có Token O cho `orders-api`, `scope=orders:read`. Script độc hại do XSS đọc được Bearer token.

~~~mermaid
sequenceDiagram
    autonumber
    participant Victim as SPA người dùng hợp lệ
    participant Attacker as Attacker
    participant RS as orders-api
    participant AS as Authorization Server

    Victim-->>Attacker: Token O bị lộ qua XSS/log
    Attacker->>RS: GET /orders/123 với Bearer Token O
    RS->>AS: Introspection Token O
    AS-->>RS: active=true, aud=orders-api, scope=orders:read
    RS->>RS: Audience/scope đúng, kiểm tra quyền object
    RS-->>Attacker: Có thể trả dữ liệu nếu object thuộc quyền và không có sender binding
~~~

**Quan sát:** Chỉ có audience restriction và `active:true` **không đủ ngăn same-audience replay**.

**Bảo vệ ưu tiên:** giảm token exposure trong SPA (BFF nếu phù hợp), chống XSS, TTL ngắn, thu hồi khi nghi lộ, sender-constrained token mTLS/DPoP nếu có thể, object authorization, audit bất thường.

**Test:** Sau khi revoke Token O, RS phải từ chối theo SLO đã phê duyệt; một Token O gửi sang payments-api phải bị từ chối vì sai audience.

### 23.2. Kịch bản B — Credential introspection của RS bị lộ

**Tài sản bị đe dọa:** A05, A09, A13, A15.

**Giả định:** credential của orders-rs nằm trong log CI. Attacker thử gọi introspection với nhiều token khác nhau.

**Tác động có thể có:**

- Đọc metadata token thuộc phạm vi mà caller được phép tra cứu;
- Lộ subject/Client/scope nếu AS trả quá rộng;
- Dò trạng thái token bất thường;
- Gây quá tải introspection token DB.

**Control:** xoay/revoke credential RS, tách RS caller quyền hẹp, mTLS/private_key_jwt khi phù hợp, rate limit, metadata minimization, redaction và audit.

**Test:** Dùng credential orders-rs thử introspect token chỉ dành cho payments-api; AS không được tiết lộ metadata vượt quyền. Sau revoke credential, AS từ chối caller và orders-api không bỏ qua introspection.

### 23.3. Kịch bản C — Attacker sửa metadata hoặc policy của AS

**Tài sản bị đe dọa:** A06, A07, A08, A09, A10.

**Giả định:** một role database của introspection service bị cấp quyền UPDATE `scope_text` và `revoked_at`.

~~~text
Before:
  token A revoked_at = 10:05
  token A scope      = orders:read

Unauthorized change:
  token A revoked_at = null
  token A scope      = orders:read orders:cancel

After:
  AS introspection có thể trả active=true và scope rộng hơn
  nếu không có kiểm soát integrity bổ sung.
~~~

**Control:** least-privilege DB roles, tách issuer/introspection/revocation permissions, immutable audit/outbox, policy review, DB monitoring và kiểm thử khôi phục từ backup không làm sống lại token revoked.

**Test:** Tài khoản DB chỉ dùng cho introspection **không thể sửa** token state; mọi thay đổi scope/revocation qua đường quản trị hợp lệ đều được audit, có authorization và có chiến lược cache invalidation.

## 24. Ma trận kiểm soát nhiều lớp theo tài sản

| Tài sản | Phòng ngừa | Phát hiện | Ứng phó/khôi phục |
|---|---|---|---|
| **A01 Access token** | TLS, no logs, scope/audience/TTL, sender constraint. | Token anomaly, 401 sai audience, token use bất thường. | Revoke token/grant, invalidate cache khi có, điều tra nguồn lộ. |
| **A02 Refresh token** | Protected storage, rotation/sender binding, lifetime. | Reuse detection, refresh failure pattern. | Revoke family/grant, reauthorize và bảo vệ Client. |
| **A03 Code/PKCE** | S256, exact redirect, state/issuer binding. | invalid_grant, PKCE mismatch, redirect abuse. | Chặn Client/redirect sai, điều tra flow và khắc phục. |
| **A04 Client credential** | KMS, RBAC, secret rotation, không frontend. | invalid_client spike, unexpected issuance. | Revoke/rotate secret, đánh giá token đã cấp. |
| **A05 RS introspection credential** | Phân quyền caller, TLS, secret manager. | Introspection auth failure, query spike. | Revoke/rotate credential, fail closed, restore RS. |
| **A06 Token store** | HMAC digest, DB RBAC, transaction, encryption. | DB audit, suspicious updates, integrity checks. | Restore/repair đúng revocation state, rotate keys nếu cần. |
| **A07 Grant/revocation** | Approval, transaction/version, policy. | Revocation lag, grant updates bất thường. | Revoke affected grants, reconcile state và caches. |
| **A08 Audience/scope/issuer policy** | Exact match, policy review, config integrity. | Wrong-audience metrics, policy drift. | Rollback an toàn, revoke tokens nếu policy đã mở quyền. |
| **A09 Introspection/cache** | AS authenticity, TTL bound exp, caller isolation. | Cache lag, mismatch, schema errors. | Invalidate cache, fail closed khi thiếu evidence. |
| **A10 Business data** | Object authorization, least privilege, idempotency. | BOLA/IDOR detection, audit thao tác. | Cô lập user/Client, điều tra, phục hồi giao dịch. |
| **A11 Sender keys** | Secure key handling, proper proof validation. | DPoP replay, mTLS thumbprint mismatch. | Rotate key/rebind token, revoke compromised tokens. |
| **A12 Configuration** | Code review, signed/configured deployment, RBAC. | Drift detection, unauthorized config change. | Restore trusted policy, regression tests. |
| **A13 Audit logs** | Redaction, append-only permission, retention. | Missing events, log tamper, token in logs. | Seal evidence, clean source, revoke exposed credential. |
| **A14 Backups** | Encryption, access controls, PITR design. | Restore tests, snapshot integrity checks. | Replay revocation/state, invalidate unsafe tokens. |
| **A15 Availability** | HA, rate limit, cache policy, timeouts. | p95/p99, 429/5xx, cache misses. | Bounded retry, fail closed, incident recovery. |

**Một control có thể bảo vệ nhiều tài sản**, nhưng vẫn cần kiểm thử trên đúng ranh giới. Ví dụ TLS cho AS–RS vừa bảo vệ raw token khỏi lộ, vừa bảo vệ introspection response khỏi bị sửa trên đường truyền; nó không thay thế quyền caller hoặc logic audience.

## 25. Ma trận kiểm thử tài sản cần bảo vệ

Ma trận này kiểm chứng **bất biến an ninh** chứ không chỉ “API trả HTTP 200”. Mỗi test nên có owner và bằng chứng trong pipeline hoặc tài liệu nghiệm thu.

| ID | Kiểm thử | Tài sản | Kết quả an toàn mong đợi |
|---|---|---|---|
| **V01** | Raw Bearer access token xuất hiện trong HTTP debug log. | A01, A13 | Log pipeline phải redact/ngăn lưu token, cảnh báo khi cấu hình sai. |
| **V02** | Token có entropy thấp/ID tự tăng. | A01, A06 | Thiết kế bị từ chối; phải sinh bằng CSPRNG với entropy đủ. |
| **V03** | Token revoked nhưng Client vẫn trình trước `exp`. | A01, A07, A09 | RS từ chối sau cửa sổ xác minh/cache được phê duyệt. |
| **V04** | Token `aud=orders-api` gửi tới payments-api. | A08, A10 | Từ chối, thường 401 invalid_token; không tin `active:true` riêng lẻ. |
| **V05** | Token đúng audience nhưng thiếu `orders:cancel`. | A08, A10 | 403 insufficient_scope khi phù hợp. |
| **V06** | Token đúng audience/scope nhưng user khác sở hữu object. | A10 | 403/404 theo policy; không lộ dữ liệu object. |
| **V07** | Token active nhưng introspection thiếu audience bắt buộc. | A08, A09 | Không mặc định chấp nhận mọi RS. |
| **V08** | AS trả `active:"true"` dạng chuỗi. | A09 | Reject schema; không ép kiểu thành Boolean true. |
| **V09** | AS trả HTTP 200 `{"active":false}`. | A01, A09 | RS coi token inactive, không suy từ HTTP status. |
| **V10** | AS trả 5xx/timeout khi introspect. | A09, A15 | Không fail open, không đánh đồng inactive; lỗi phụ thuộc/cache còn hạn. |
| **V11** | AS trả 401 do RS introspection credential sai. | A05, A15 | RS không bỏ xác minh; không gán token Client bị revoked. |
| **V12** | SPA public client chứa hardcoded client secret. | A04 | Kiến trúc bị từ chối; dùng public client flow/PKCE hoặc BFF. |
| **V13** | Authorization code bị chặn nhưng thiếu PKCE verifier. | A03 | Token endpoint từ chối đổi code. |
| **V14** | Redirect URI không được đăng ký hoặc state không khớp. | A03, A12 | AS/Client từ chối callback theo vai trò. |
| **V15** | Refresh token RT1 đã rotate bị dùng lại. | A02, A07 | AS phát hiện/reject reuse theo policy, xử lý family phù hợp. |
| **V16** | Hai backend instance refresh đồng thời. | A02 | Single-flight/CAS hoặc recovery tránh reuse không mong muốn. |
| **V17** | Lộ client secret của billing-worker. | A04, A07 | Khóa/rotate secret, điều tra token đã cấp, revoke khi cần. |
| **V18** | Introspection caller orders-rs hỏi token payments-only. | A05, A09 | AS chỉ tiết lộ metadata được phép hoặc trả inactive theo policy. |
| **V19** | Tài khoản DB introspection thử UPDATE scope/revocation. | A06, A08 | Không có quyền UPDATE. |
| **V20** | Token issuance COMMIT thất bại. | A06, A15 | AS không trả token như đã phát hành thành công. |
| **V21** | AS đọc replica chưa thấy token mới cấp. | A06, A15 | Đường đọc đáp ứng read-after-write/SLO; không tạo trạng thái bất định ngoài policy. |
| **V22** | Primary revoked nhưng replica chưa cập nhật. | A06, A07, A09 | Đo/giới hạn propagation lag theo SLO. |
| **V23** | Restore backup trước khi token bị thu hồi. | A07, A14 | Token revoked không sống lại; replay/có invalidation policy. |
| **V24** | RS cache `active:true` vượt expiration. | A09 | TTL chặn, token không tiếp tục được chấp nhận. |
| **V25** | Cache của orders-rs được dùng cho payments-rs. | A08, A09 | Không dùng dữ liệu cache sai caller/audience context. |
| **V26** | Gateway bị gửi `X-Verified-Scope` giả từ Internet. | A08, A12 | Strip/không tin header; không vượt RS authorization. |
| **V27** | Backend API được gọi trực tiếp ngoài gateway. | A10, A12 | Không bypass xác minh token/audience/quyền. |
| **V28** | Token mTLS-bound dùng chứng chỉ không khớp. | A01, A11 | RS từ chối dù token active. |
| **V29** | DPoP proof dùng lại `jti` trong cửa sổ replay. | A11 | RS từ chối proof replay theo RFC 9449. |
| **V30** | DPoP proof `htm`, `htu` hoặc `ath` sai. | A11 | Từ chối proof; không downgrade sang Bearer. |
| **V31** | Token đúng audience/scope gửi lệnh hoàn tiền lần hai. | A10 | Business idempotency/transaction state chặn thực hiện trùng. |
| **V32** | AS quá tải do nhiều token đoán ngẫu nhiên. | A15 | Rate limit/backoff bảo vệ AS; RS không bỏ kiểm tra. |
| **V33** | AS outage và cache RS đã hết hạn. | A09, A15 | RS fail closed, không dùng cache stale vô hạn. |
| **V34** | Xoay HMAC key khi token cũ còn hạn. | A06 | Key-version lookup/reissue policy hoạt động, không mất quyền ngoài dự kiến. |
| **V35** | Security log bị sửa/xóa bởi tài khoản ứng dụng. | A13 | Quyền ứng dụng không cho phép xóa/sửa audit chứng cứ. |
| **V36** | Token/secret có trong crash dump, snapshot hoặc CI artifacts. | A01, A02, A04, A14 | Phát hiện/giảm thiểu lộ, giới hạn quyền, retention và incident response. |

**Gợi ý nghiệm thu:** Kiểm thử cả luồng **thành công** lẫn **thất bại**, ở gateway và RS trực tiếp, cùng các tình huống **race condition, outage và failover đa vùng**. Một test thành công trong local environment không đủ chứng minh security SLO ở production.

### 25.1. Bất biến quyền có thể viết thành assertion

~~~text
assert tokenIsActiveFromTrustedSource();
assert tokenAudienceContains(expectedResourceServer);
assert endpointRequiredScopesSatisfied();
assert senderConstraintValidIfConfigured();
assert objectAndTenantAuthorizationGranted();

assert noRawTokenInLogsOrMetrics();
assert revokedTokenRejectedWithinApprovedSLO();
assert introspectionUnavailableNeverAllowsUncheckedToken();
~~~

Các dòng này là **assertion diễn đạt yêu cầu**, không phải code sẵn sàng chạy. Mỗi assertion cần người/nhóm sở hữu và cách đo ở đúng lớp hệ thống.

## 26. Quy trình workshop threat modeling theo tài sản

Một workshop hiệu quả không cần khởi đầu từ hàng trăm lỗ hổng lý thuyết. Có thể thực hiện theo sáu bước:

### Bước 1 — Chốt mục tiêu nghiệp vụ

Ví dụ: “Chỉ chủ tài khoản được xem đơn của mình; chỉ workload thanh toán được hoàn tiền sau khi thỏa chính sách.”

Bước này xác định **tài sản gốc** A10 và các hậu quả kinh doanh cần ngăn chặn. Nếu không có mục tiêu này, threat model dễ biến thành danh sách công cụ OAuth.

### Bước 2 — Vẽ data flow và boundary

Liệt kê Client, AS, token store, gateway, RS, business database, logging, backup. Đánh dấu nơi nào:

- Có raw access/refresh token;
- Có secret hoặc private key;
- Có metadata scope/audience/grant được tin cậy;
- Có quyết định cho phép/từ chối;
- Có dữ liệu nghiệp vụ/PII.

### Bước 3 — Tạo asset register

Với mỗi asset, ghi owner, location, trust boundary, CIA, lifetime, authorized readers/writers và nguồn quyết định có thẩm quyền.

Không bỏ qua những tài sản **không bí mật** nhưng quyết định quyền như audience map, policy, revocation state và feature flag.

### Bước 4 — Phân tích attacker và khả năng

Ví dụ các tác nhân/khả năng cần thảo luận:

| Tác nhân | Năng lực giả định | Điều không được tự suy |
|---|---|---|
| Người dùng bên ngoài | Gửi API request, có thể biết Client ID. | Không tự có quyền đọc AS DB hoặc secret. |
| Attacker giữ Bearer token bị lộ | Replay token tại RS còn hiệu lực. | Không tự sở hữu sender private key nếu token bound. |
| Attacker chiếm frontend/XSS | Thực thi JavaScript trong origin, có thể dùng session. | Không mặc định kiểm soát server-side KMS. |
| Workload nội bộ bị xâm phạm | Có quyền của service identity và network reachability. | Không mặc nhiên có DBA/AS admin role. |
| Insider có quyền đọc telemetry | Có thể thấy dữ liệu log được cấp phép. | Không tự có quyền sửa token state nếu RBAC chặt. |
| Attacker kiểm soát route/config | Có thể định tuyến sai AS/RS theo quyền thực có. | Không tự giả mạo TLS nếu trust được kiểm soát. |

**Không phải mọi attacker có mọi quyền**. Việc mô tả điều kiện tiên quyết rõ ràng giúp tránh đánh giá rủi ro vô căn cứ hoặc bỏ sót quyền nội bộ.

### Bước 5 — Liên kết threats với controls và owner

Mỗi threat item cần **một control được triển khai tại đúng lớp**, một bằng chứng test và chủ sở hữu. Ví dụ wrong audience phải được chặn ở **RS/gateway bảo vệ đúng tài nguyên**, không chỉ do Client “hứa” không gửi nhầm token.

### Bước 6 — Quyết định residual risk và theo dõi

Sau khi có control, vẫn còn rủi ro như:

- Cache introspection có TTL khiến revoke nhận biết trễ;
- Bearer token chưa có sender constraint có thể bị replay tại đúng audience;
- Public client có thể bị XSS ngay cả khi PKCE đúng;
- Single-region AS outage làm RS fail closed;
- DBA hoặc insider đặc quyền có thể làm sai token store nếu quyền quá rộng.

Cần ghi rõ **rủi ro còn lại, người chấp nhận, thời hạn, SLO và kế hoạch cải thiện**. Không gọi một control “đã xử lý” chỉ vì có trong tài liệu thiết kế.

## 27. Checklist xác nhận danh mục tài sản đã đủ

- [ ] Đã xác định **dữ liệu và thao tác nghiệp vụ** có giá trị cao nhất, không chỉ OAuth token.
- [ ] Đã phân biệt **access token**, refresh token, authorization code/PKCE và session.
- [ ] Đã phân biệt **confidential/public Client** và nơi có thể giữ Client credential.
- [ ] Đã xác định secret manager và key/version cho mTLS/DPoP/HMAC nếu có.
- [ ] Đã liệt kê **credential introspection riêng của từng RS** và quyền AS trả metadata.
- [ ] Đã mô tả nguồn có thẩm quyền của scope/audience, issuer, expiry và revocation.
- [ ] Đã mô tả token state/grant state và những quy trình làm thay đổi trạng thái.
- [ ] Đã kiểm tra gateway, reverse proxy, microservice và đường bypass trực tiếp.
- [ ] Đã xác định **object/tenant authorization** sau khi token active và đủ scope.
- [ ] Đã tính **độ trễ cache/replica** vào yêu cầu thu hồi.
- [ ] Đã xác định **fail closed** khi AS không xác minh được token, đồng thời có phương án availability.
- [ ] Đã kiểm tra thông tin nào đi vào logs/traces/metrics/backup.
- [ ] Đã có runbook khi client secret, refresh token hoặc Bearer token bị lộ.
- [ ] Đã xác định nhóm sở hữu mỗi asset, người duyệt thay policy và người xử lý incident.
- [ ] Đã có kiểm thử audience sai, thiếu scope, token revoked, token expired, AS outage và metadata giả.
- [ ] Đã có kiểm thử DPoP/mTLS proof nếu API yêu cầu sender-constrained token.
- [ ] Đã xác nhận disaster recovery không làm sống lại token/grant bị thu hồi.
- [ ] Đã có số đo, ngưỡng và dashboard cho security/availability SLO.
- [ ] Đã ghi residual risk và kế hoạch follow-up; không để threat register thành tài liệu bị bỏ quên.

## 28. Những hiểu nhầm phổ biến về tài sản cần bảo vệ

| Hiểu nhầm | Hiểu đúng |
|---|---|
| “Tài sản cần bảo vệ chỉ là token và password.” | Cả dữ liệu nghiệp vụ, policy, grant, cache và khả năng xác minh đều có giá trị. |
| “Client ID không bí mật nên registration không quan trọng.” | Client ID có thể công khai, **tính toàn vẹn registration/grant policy rất quan trọng**. |
| “Opaque token an toàn hơn vì không xem được payload.” | Opaque token Bearer vẫn có thể bị đánh cắp và replay. |
| “Lưu HMAC digest thì database không còn nhạy cảm.” | Metadata subject/scope/tenant và quyền sửa revoked state vẫn nhạy cảm. |
| “AS trả active true là đủ.” | RS còn cần audience, scope, expiry, sender proof và quyền đối tượng. |
| “Scope là quyền truy cập mọi dữ liệu thuộc API.” | Scope không thay object/tenant authorization. |
| “Audience chống mọi replay.” | Nó chỉ hạn chế đích token; không tự chống same-audience Bearer replay. |
| “PKCE biến SPA thành confidential Client.” | PKCE ràng buộc authorization code, không làm secret tĩnh trở nên bảo mật. |
| “Xoay client secret tự thu hồi access token cũ.” | Token đã cấp có state riêng, cần revoke nếu policy yêu cầu. |
| “Refresh token bị lộ chỉ ảnh hưởng một access token.” | Có thể cho phép xin nhiều token mới; cần rotation/binding/revocation. |
| “Credential introspection là cùng secret với Client xin token.” | Thường là quyền caller riêng của RS, cần bảo vệ/rotate độc lập. |
| “AS introspection HTTP 200 đồng nghĩa token active.” | Phải đọc `active` Boolean trong response. |
| “AS timeout thì token inactive.” | Đó là **không xác minh được**, cần fail closed theo chính sách. |
| “Cache càng dài hệ thống càng an toàn.” | TTL dài có thể kéo dài thời gian token revoked được chấp nhận. |
| “Đổi policy không cần xóa decision cache.” | Quyết định `allow` cũ có thể không còn đúng. |
| “Có DPoP thì không cần kiểm tra audience.” | Sender proof và audience là các ràng buộc độc lập. |
| “Backup restore thành công nghĩa security state đúng.” | Phải bảo vệ revocation/grant freshness sau khôi phục. |
| “Log càng nhiều thông tin càng tốt.” | Log token/secret làm tạo nguồn lộ credential mới. |
| “Threat model hoàn thành khi có sơ đồ.” | Cần asset owner, threat, control, evidence test và residual risk. |

## 29. Câu hỏi tự kiểm tra

1. **Tài sản gốc** và **tài sản bảo mật hỗ trợ** khác nhau thế nào trong một API thanh toán?
2. Vì sao phải áp dụng CIA cho cả scope, audience và revocation state, dù chúng không phải secret?
3. Hãy xác định những nơi raw Bearer token có thể xuất hiện từ lúc AS cấp đến lúc RS introspect.
4. Vì sao lưu access token bằng HMAC digest thay plaintext có thể giảm rủi ro từ DB leak, nhưng không ngăn replay khi token lộ từ Client?
5. Refresh token bị lộ nguy hiểm khác access token bị lộ ở điểm nào?
6. Authorization code, PKCE verifier và state cần bảo vệ điều gì trong một phiên ủy quyền?
7. Vì sao client secret nhúng trong SPA/mobile không thể được coi là bí mật đáng tin?
8. Nếu secret của billing-worker bị lộ, cần xử lý cả những token đã phát hành như thế nào?
9. Credential introspection bị lộ có thể gây lộ metadata nào và tại sao nên tách danh tính RS?
10. Khi RS introspection nhận HTTP 401 vì credential RS sai, tại sao không được kết luận access token inactive?
11. Sửa trái phép `revoked_at`, `scope` hoặc `audience` trong token store có thể ảnh hưởng tài sản gốc ra sao?
12. Vì sao read replica chậm có thể làm token vừa cấp bị từ chối hoặc token vừa revoked vẫn được xác nhận active?
13. Tại sao khôi phục backup trước thời điểm thu hồi có thể làm sống lại token không còn hợp lệ?
14. Token active, audience đúng và scope đủ: RS còn cần kiểm tra quyền nào trước khi trả đơn hàng?
15. Audience restriction khác sender-constrained token trong bảo vệ replay thế nào?
16. Hãy nêu các tài sản để RS xác minh một DPoP proof hợp lệ và phát hiện proof replay.
17. Nếu AS không thể introspect vì outage và RS cache đã quá hạn, nên ưu tiên CIA/availability ra sao?
18. Phân biệt “lộ token”, “sai audience policy”, “sửa grant state” và “AS DoS” theo các nhóm STRIDE.
19. Tại sao một kiểm thử wrong audience phải bao gồm cả gateway và đường truy cập backend trực tiếp?
20. Khi team đổi requirement scope của endpoint, authorization decision cache cần xử lý gì?
21. Hãy điền mẫu asset register cho **refresh token family**: owner, nơi lưu, lifetime, threats và control.
22. Đề xuất quy trình security incident khi phát hiện access token ở log analytics truy cập rộng.
23. Một team muốn “giải quyết AS outage” bằng cách skip introspection: tài sản nào bị đe dọa và giải pháp thay thế là gì?
24. Hãy lập top 5 tài sản ưu tiên cho ứng dụng hoàn tiền, ghi rõ vì sao một số policy không bí mật vẫn quan trọng hơn secret ít quyền.
25. Hãy vẽ trust boundaries từ public SPA tới orders-api và đánh dấu ít nhất bốn credential/metadata cần kiểm tra tại mỗi boundary.

**Ghi nhớ:** Trong threat model của **opaque access token**, tài sản cần bảo vệ không chỉ là chuỗi Bearer token. Các tài sản cốt lõi còn gồm **refresh token, Client/RS credential, token/grant state, scope/audience/issuer policy, introspection response/cache, key, dữ liệu nghiệp vụ, audit, backup và khả năng xác minh**. Tính **bí mật** bảo vệ credential và dữ liệu; tính **toàn vẹn** bảo vệ quyết định cấp quyền và trạng thái thu hồi; tính **sẵn sàng** duy trì đường xác minh mà không được fail open. Một threat model có giá trị khi mỗi tài sản có **owner, trust boundary, mối đe dọa, control và bằng chứng kiểm thử**, đồng thời công khai rủi ro còn lại.

## Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207)
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)




