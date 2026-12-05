# Opaque token và quyền riêng tư trong OAuth 2.0

## 1. Đặt vấn đề: opaque token bảo vệ quyền riêng tư đến đâu?

Trong hệ thống OAuth 2.0, **access token** là chứng cứ mà Client dùng để yêu cầu Resource Server (RS) thực hiện thao tác được ủy quyền. Với **opaque access token**, RS thông thường không thể tự rút ra thông tin như `sub`, `scope` hoặc `aud` bằng cách đọc chuỗi token; thay vào đó, RS gọi **Authorization Server (AS)** qua cơ chế như **token introspection** theo RFC 7662 để lấy trạng thái và metadata phù hợp.

Ví dụ hai access token có thể được phát dưới dạng:

```text
Opaque token:
  opq_A6mNs9fKq8...         (chuỗi minh họa, không phải token thật)

JWT access token:
  eyJhbGciOi...eyJzdWIiOi...signature
```

Trong trường hợp JWT thông thường là **JWS ký nhưng không mã hóa**, người có chuỗi JWT có thể giải mã Base64URL phần payload và đọc claims ngay cả khi không có khóa xác minh chữ ký. Với opaque token đúng nghĩa — giá trị không có ý nghĩa đối với bên nhận chưa được cấp quyền giải nghĩa — người có chuỗi không tự có những claims đó.

Đây là một **ưu điểm về hạn chế tiết lộ metadata**, không phải phép bảo đảm ẩn danh tuyệt đối.

- **Opaque không đồng nghĩa mã hóa:** AS vẫn biết token gắn với Client, subject, grant, scope, audience, thời hạn và phiên nào. Một token opaque có thể là chuỗi ngẫu nhiên hoặc một định dạng được AS tự giải nghĩa; tính "opaque" được xét theo khả năng diễn giải của bên nhận.
- **Opaque không đồng nghĩa token vô dụng khi lộ:** nếu là **Bearer token**, ai sở hữu chuỗi có thể thử dùng nó ở RS phù hợp khi còn active.
- **Opaque không ngăn theo dõi tự động:** cùng một token ổn định trong nhiều request có thể là **định danh liên kết hoạt động** đối với bên nhìn thấy nó.
- **Opaque không làm introspection response trở nên riêng tư mặc định:** nếu AS trả nhiều metadata hơn nhu cầu, RS/nhân sự/logging vendor vẫn có thể đọc được.
- **Opaque không ngăn AS tập trung quan sát:** mỗi lần RS introspect có thể tiết lộ cho AS hoạt động xác minh token tại resource nào, khi nào, tùy payload và mô hình triển khai.

Bài học thuộc chương **Privacy**, đề mục **Opaque token và riêng tư**, trong module **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Phạm vi module là hiểu opaque access token trong OAuth 2.0, phân biệt với JWT, xác minh qua introspection và thiết kế an toàn với scope, audience, thời hạn, thu hồi, caching, khả năng chịu lỗi.

> **Thông điệp chính:** Opaque token **giảm thông tin hiển lộ trong chính chuỗi token**. Quyền riêng tư thực tế phụ thuộc thêm vào **ai có thể dùng token, AS tiết lộ metadata gì, RS ghi log gì, dữ liệu tồn tại bao lâu, khả năng liên kết danh tính giữa resource và việc thu hồi có hiệu lực đến đâu**.

## 2. Mục tiêu học tập

Sau khi hoàn thành bài, người đọc có thể:

1. Phân biệt **confidentiality**, **pseudonymity**, **anonymity**, **unlinkability** và **authorization** trong bối cảnh OAuth.
2. Nêu rõ những thông tin opaque token có thể che với người chỉ nhìn chuỗi, và những thông tin AS/RS vẫn thấy.
3. So sánh opaque token với JWT signed, JWT encrypted và token được sender-constrained theo góc độ quyền riêng tư.
4. Thiết kế introspection response **giới hạn metadata theo nhu cầu và quyền của RS**, không trả profile đầy đủ cho mọi caller.
5. Phân tích **stable token fingerprint, `sub`/`client_id`/`aud`, session/device IDs**, IP, DPoP key thumbprint và khả năng liên kết hoạt động.
6. Đánh giá ranh giới issuer, tenant, resource, Client và nhà cung cấp logging/analytics.
7. Thiết kế token storage, cache, logging, retention và deletion/erasure workflow phù hợp rủi ro.
8. Giải thích đánh đổi **privacy – security – availability** của introspection caching, revocation và online observation.
9. Dựng threat model, kiểm thử negative và runbook xử lý privacy incident mà không công khai raw token.
10. Tránh những kết luận sai như “token opaque là ẩn danh” hoặc “`active=true` đã đủ kiểm quyền”.

## 3. Những khái niệm không nên đánh đồng

| Khái niệm | Ý nghĩa trong bài học | Ví dụ |
|---|---|---|
| **Bảo mật bí mật (confidentiality)** | Chỉ bên được phép mới đọc dữ liệu. | Người đọc access log không thấy raw token, `sub` hay email. |
| **Tính mờ đục (opacity)** | Bên nhận không thể tự diễn giải nội dung token từ chuỗi. | Một opaque token ngẫu nhiên không chứa JWT payload có thể giải mã. |
| **Bí danh (pseudonymity)** | Thay định danh trực tiếp bằng mã vẫn có thể liên kết/tra ngược theo quyền. | `sub=tasks-user-9fb2` thay vì email. |
| **Ẩn danh (anonymity)** | Không thể nhận diện chủ thể bằng dữ liệu và bối cảnh hợp lý trong mô hình xem xét. | Không thể suy chỉ vì đã xóa username. |
| **Khó liên kết (unlinkability)** | Hai sự kiện không dễ được xác định là của cùng một chủ thể. | Tasks và Billing dùng subject IDs khác nhau theo resource. |
| **Giảm thiểu dữ liệu (data minimization)** | Chỉ thu thập/chia sẻ trường cần cho mục đích đã xác định. | RS Tasks nhận scope và subject pseudonym, không nhận địa chỉ nhà. |
| **Giới hạn mục đích (purpose limitation)** | Không dùng metadata token cho mục đích không liên quan nếu thiếu cơ sở thích hợp. | Introspection metadata dùng cho authorization, không tự đưa vào quảng cáo. |
| **Thời hạn lưu (retention)** | Định nghĩa dữ liệu được giữ bao lâu và vì sao. | Cache introspection ngắn; audit bảo mật có retention riêng. |
| **Token validity** | Token đang được AS chấp nhận theo policy. | `active=true` không cho biết presenter là người dùng thật. |
| **Authorization** | Cho phép thao tác trên resource cụ thể. | `tasks:read` chưa chứng minh được phép xem task của đồng nghiệp. |

Một mã `sub` không có email vẫn có thể là **dữ liệu cá nhân theo ngữ cảnh** nếu hệ thống có thể liên kết nó với một người. Quyền riêng tư không chỉ xoay quanh việc có hay không có tên thật.

## 4. Bản đồ các bên có thể thấy thông tin gì

Giả sử các vai trò:

- **Resource Owner:** người dùng ủy quyền hoặc chủ thể liên quan.
- **OAuth Client:** ứng dụng Web BFF, mobile hoặc backend service.
- **AS:** cấp token, quản lý grant, trạng thái và introspection.
- **RS:** Tasks API, Billing API, Reports API.
- **Gateway, proxy, logs, analytics, SIEM:** các thành phần vận hành và quan sát.
- **Operator/admin:** người có đặc quyền truy cập dữ liệu theo công việc.

```mermaid
flowchart LR
    U[Người dùng] --> C[OAuth Client]
    C -->|Xin quyền / nhận token| AS[Authorization Server]
    AS --> DB[(Token + Grant Store)]
    C -->|Opaque access token T| GW[API Gateway]
    GW --> RS[Resource Server]
    RS -->|Introspection: T| AS
    AS -->|active, scope, aud và metadata được phép| RS
    GW --> L[(Gateway Logs)]
    RS --> O[(Operational Logs / Metrics)]
    AS --> A[(AS Audit / Monitoring)]
    ADMIN[Privileged Operator] -.->|Quyền được cấp| A
    ADMIN -.->|Quyền được cấp| O
```

### 4.1. Ma trận khả năng nhìn thấy dữ liệu

| Bên | Thường thấy | Không nên tự động được thấy |
|---|---|---|
| Người dùng | Thông tin phiên/quyền trong giao diện phù hợp. | Secret của Client hoặc raw token của người khác. |
| OAuth Client | Token nó được cấp, expiry/scope được trả theo protocol. | Metadata của token Client khác, mọi grant của user. |
| AS | Token/grant state, Client/subject mapping, issuer, policy. | Không nhất thiết cần mọi dữ liệu nghiệp vụ ở RS. |
| RS Tasks | Token T trình tới nó, introspection metadata cần kiểm Tasks. | Profile đầy đủ, quyền Billing không liên quan. |
| RS Billing | Token trình tới Billing, metadata cần kiểm Billing. | Danh sách mọi task hoặc session thiết bị ngoài nhu cầu. |
| Gateway | HTTP request/token nếu là điểm terminate/verify. | Raw token trong access logs lâu dài. |
| Logging/analytics vendor | Chỉ operational fields tối thiểu được phép. | Raw `Authorization`, refresh token, response introspection đầy đủ. |
| Security operator | Audit đủ điều tra theo quyền. | Quyền truy xuất mọi credential thô mặc định. |

Một bên **có thể nhìn thấy** dữ liệu về mặt kỹ thuật không có nghĩa bên đó **được phép lưu hoặc sử dụng** dữ liệu cho mọi mục đích.

## 5. Threat model về riêng tư: ai có thể suy ra điều gì?

### 5.1. Người nghe lén hoặc người đọc URL/log

Nếu token đi qua TLS đúng cách và không rò endpoint, người quan sát mạng thụ động thường không đọc được HTTP payload. Nhưng **TLS terminator, reverse proxy, gateway hoặc log collector** có thể thấy raw header sau khi giải mã và ghi lại nếu cấu hình kém.

Nguy cơ: token theft, correlation hoạt động, nhận diện dịch vụ đang được gọi, lộ thời điểm và pattern truy cập.

### 5.2. Resource Server tò mò hoặc bị chiếm

RS có quyền kiểm token trình cho nó, nhưng có thể muốn xem `sub`, `username`, `client_id` hoặc audience của mọi token được quan sát. Nếu AS trả metadata quá mức, RS có thể xây profile người dùng ngoài nhiệm vụ.

Nguy cơ: **oversharing qua introspection**, cross-resource correlation, lưu PII trong logs và dùng sai mục đích.

### 5.3. OAuth Client hoặc SDK bên thứ ba

Client có access/refresh token theo thiết kế. XSS, malicious SDK, analytics, plugin hoặc supply-chain compromise có thể đọc token hoặc metadata và gửi ra ngoài.

Nguy cơ: bearer token leakage, device/session correlation, đưa identity claims vào telemetry không cần thiết.

### 5.4. Operator, nội bộ và logging provider

Một người có quyền đọc SIEM/APM hoặc DB snapshot có thể xem bản ghi lâu năm. Nếu logs chứa raw token, `sub`, IP và client metadata, actor đó có thể ghép nhiều sự kiện.

Nguy cơ: insider misuse, vendor overcollection, retention dài và truy cập không phù hợp.

### 5.5. Authorization Server tập trung

AS là **trust anchor** nhưng có thể biết các resource mà token được introspect, thời điểm sử dụng, Client ID và quan hệ với user nếu hệ thống giữ mapping. Đây là đánh đổi về quyền riêng tư của **online token introspection** so với verification offline.

Nguy cơ: tập trung metadata hoạt động, truy cập quản trị rộng, lưu traces quá lâu, phân tích hành vi ngoài mục đích.

### 5.6. Kẻ có bearer token bị lộ

Ngay cả khi opaque token không có claims rõ, người giữ chuỗi có thể **trình token** tới RS hoặc thử các endpoint. Nếu token là Bearer-only, token có thể được dùng trước khi revoke/expire.

Nguy cơ: **bảo mật truy cập và quyền riêng tư dữ liệu nghiệp vụ cùng bị ảnh hưởng**, không chỉ metadata trong token.

## 6. Opaque token giảm tiết lộ claims ở lớp nào?

Giả sử hai token cùng cấp quyền đọc Tasks:

```text
Opaque:
    opq_1pZKj9...     (giá trị chỉ để minh họa)

JWT signed, payload có thể đọc sau Base64URL decoding:
    {
      "iss": "https://auth.example.com",
      "sub": "employee-42",
      "email": "person@example.com",
      "aud": "https://tasks-api.example.com",
      "scope": "tasks:read",
      "exp": 1893456000
    }
```

Với **JWT ký nhưng không mã hóa**, người nào giữ chuỗi có thể đọc payload như dữ liệu văn bản đã mã hóa Base64URL. **Chữ ký JWS bảo vệ tính toàn vẹn/xác thực nguồn theo điều kiện verify**, không tạo tính bí mật cho claims. Nếu muốn JWT có tính bí mật, phải xét **JWE/encryption** và quản lý khóa, không chỉ ký.

Với opaque token kiểu giá trị ngẫu nhiên, người đọc chuỗi không tự trích `email`, `sub`, `scope` hoặc `aud`. Muốn biết trạng thái, bên nhận cần có **khả năng tra cứu được AS ủy quyền** (hoặc quyền vào hệ thống lưu mapping).

### 6.1. Những gì opaque **không** che

- **Giá trị token:** bên nhận thấy nguyên chuỗi nếu Client gửi.
- **Việc cùng token được trình nhiều lần:** token ổn định giúp ghép các request trong lifetime.
- **HTTP metadata:** IP, thời điểm, route, User-Agent, TLS endpoint, network patterns tùy nơi quan sát.
- **Dữ liệu nghiệp vụ trả về:** RS được phép vẫn biết request và đối tượng được xử lý.
- **Introspection result:** bên gọi được ủy quyền có thể nhận claims được AS tiết lộ.
- **AS linkage:** AS thường giữ mapping token → subject/Client/grant.

### 6.2. Khi opaque token có thể có cấu trúc

"Opaque" nghĩa là **bên nhận không cần hoặc không thể tự diễn giải token theo hợp đồng**, không nhất thiết chuỗi là random bytes thuần. AS có thể dùng một handle, reference, hoặc định dạng tự bảo vệ để tự tra/giải mã.

Không nên kết luận "mọi opaque token đều 256-bit random" hay "opaque token luôn lưu database lookup". Tuy vậy, với **bearer handle không tự chứng minh quyền sở hữu**, entropy đủ mạnh và sinh bằng CSPRNG là yêu cầu bảo mật thực hành quan trọng để chống đoán.

## 7. So sánh opaque, JWT ký, JWT mã hóa và sender-bound token

| Thuộc tính | Opaque bearer access token | JWT ký không mã hóa | JWT mã hóa (JWE) | Sender-constrained access token |
|---|---|---|---|---|
| Claims tự đọc từ token đối với người giữ chuỗi? | Thông thường **không**. | **Có**, khi payload không mã hóa. | Không nếu không có khóa giải mã và triển khai đúng. | Tùy token opaque/JWT/JWE. |
| Người giữ chuỗi có thể thử dùng token? | Có nếu Bearer và active. | Có nếu Bearer và hợp lệ. | Có nếu token được chấp nhận như Bearer, dù claims mã hóa. | Cần thêm proof/key/cert theo profile. |
| RS kiểm trạng thái mới thế nào? | Thường introspection/online source. | Có thể offline; muốn revoke sớm cần cơ chế bổ sung. | Tùy thiết kế verify/decrypt/introspection. | Vẫn cần validity + proof-of-possession checks. |
| Rò claims khi copy token? | Thường giảm đáng kể. | Có nếu claims nằm trong payload. | Giảm nếu encryption đúng. | Không tự quyết định confidentiality claims. |
| Linkability qua giá trị token ổn định? | Có. | Có. | Có nếu token giữ nguyên. | Vẫn có thể; thêm key thumbprint có thể là identifier. |
| Điểm tập trung dữ liệu hoạt động tại AS? | Có thể lớn hơn khi RS introspect thường xuyên. | Có thể nhỏ hơn khi RS verify offline; còn issuance/telemetry khác. | Phụ thuộc kiến trúc. | Phụ thuộc nơi token/proof được kiểm và logs. |
| Revocation trước `exp` | Có thể thể hiện ở introspection mới; caching gây trễ. | Không tự xảy ra trong offline verification. | Phụ thuộc status architecture. | Cần revocation policy tương ứng. |

**Không chọn token format chỉ vì bảng này.** Xác định dữ liệu, rủi ro linkability, độ nhạy API, latency, revoke SLO, độ tin cậy AS và quy định vận hành. Format là **một phần** của thiết kế quyền riêng tư.

## 8. Một bearer token là định danh liên kết hoạt động

Nếu RS nhận cùng opaque token T trong 100 request, nó có thể suy những request đó liên quan tới **cùng credential**, dù không biết người dùng có tên gì:

```text
10:00  GET /v1/tasks          Authorization: Bearer T
10:02  GET /v1/projects       Authorization: Bearer T
10:04  GET /v1/tasks/health   Authorization: Bearer T
```

Đây là **linkability**. Với một token sử dụng nhiều audience/resource, nếu token đi qua một gateway/log collector dùng chung, khả năng ghép hoạt động có thể rộng hơn.

### 8.1. Những nguồn liên kết khác

| Trường | Có thể dùng để liên kết? | Giới hạn của kết luận |
|---|---|---|
| Token value hoặc HMAC fingerprint ổn định | Có, trong suốt khi giá trị giữ nguyên và HMAC namespace nhất quán. | Không tự cho tên người; fingerprint cũng cần bảo vệ. |
| `sub` | Có; global stable sub tạo liên kết dài hạn. | Có thể là bí danh; AS có mapping tới danh tính thật. |
| `client_id` | Có thể nhóm hoạt động theo Client. | Nhiều user có thể dùng cùng Client. |
| `aud` | Tiết lộ intended resource/service. | Không chứng minh user thực tế đã gọi mọi resource trong aud. |
| `scope` | Có thể tiết lộ chức năng hoặc nhóm quyền. | Không tự cho biết hành động nào đã thực thi. |
| IP/User-Agent | Tín hiệu liên kết có điều kiện. | NAT, proxy, roaming, spoofing và thiết bị dùng chung gây sai lệch. |
| Session ID / device ID | Có thể tạo profile dài hạn. | Chỉ nên dùng khi thực sự cần. |
| DPoP key thumbprint / mTLS cert identity | Có thể liên kết những giao dịch dùng cùng key/cert. | Không phải tên thật nhưng có thể là identifier ổn định. |

**Ẩn email không đủ** nếu `sub`, Client/session fingerprint hoặc key thumbprint được chia sẻ không kiểm soát giữa nhiều RS.

### 8.2. Token rotation có giúp unlinkability không?

Phát access token mới có thể thay đổi chuỗi T, giảm liên kết dựa trên **chính chuỗi token** giữa các khoảng thời gian. Tuy nhiên, `sub` ổn định, Client ID, IP hoặc token family ID vẫn có thể nối các hoạt động. Rotation không bảo đảm ẩn danh hay xóa lịch sử.

Với **refresh token rotation**, mục tiêu chính là giảm/nhận biết reuse của credential làm mới, **không** tự động là cơ chế bảo vệ quyền riêng tư toàn diện.

## 9. Đối tượng dữ liệu và phạm vi liên kết: subject, tenant, audience

Một token có thể liên quan tới:

```text
issuer         = https://auth.example.com
tenant         = tenant-A
subject        = employee-42
client         = tasks-web
audience       = https://tasks-api.example.com
scope          = tasks:read
session        = session-9
grant          = grant-17
```

Mỗi trường phục vụ authorization và vận hành, nhưng cũng có thể tạo liên kết:

- `issuer` chỉ miền có thẩm quyền phát token.
- `tenant` có thể tiết lộ tổ chức hoặc môi trường sử dụng.
- `subject` có thể là định danh trực tiếp hoặc bí danh.
- `client_id` có thể tiết lộ ứng dụng người dùng đang dùng.
- `aud` có thể gợi ý người dùng truy cập loại dịch vụ nào.
- `scope` có thể tiết lộ quyền nhạy cảm hoặc mục đích tích hợp.
- `session_id`/`device_id` có thể liên kết nhiều thời điểm sử dụng.
- `grant_id` và `family_id` giúp thu hồi nhưng không nên phổ biến ra mọi RS.

### 9.1. Global subject ID và pairwise subject ID

Nếu Tasks và Billing cùng nhận `sub=employee-42`, hai RS có thể dễ đối chiếu hoạt động nếu có kênh chia sẻ dữ liệu/log. Trong một số kiến trúc, AS có thể phát **pairwise pseudonymous identifiers** cho từng recipient hoặc nhóm recipient:

```text
AS internal principal: employee-42

Tasks introspection:
    sub = "tasks-pair-8b21"

Billing introspection:
    sub = "billing-pair-93d4"
```

Đây là **tùy chọn thiết kế bảo vệ riêng tư**, không phải trường bắt buộc có sẵn ở RFC 7662. Cần mapping nhất quán trong AS và xác định một cách có chủ đích bên nào cần hợp nhất danh tính.

**Cảnh báo:** Nếu hai RS cùng nhìn `employee_email`, global `client_user_id` hay token fingerprint chung, pairwise `sub` không đủ ngăn cross-resource correlation.

### 9.2. Pairwise ID không phải authorization

Tasks RS vẫn phải biết chủ thể có quyền trên task nào; Billing vẫn phải biết quyền trên invoice nào. Pseudonym không thay **object-level authorization** và tenant boundary. Thiết kế mapping không được khiến RS nhầm user, mất audit cần thiết hoặc gửi request đến tenant sai.

### 9.3. Client Credentials không nhất thiết có người dùng

Với `client_credentials`, token có thể đại diện cho một **service principal/Client**, không phải người dùng cuối. Không mặc định mọi `sub` là người thật. Metadata của service vẫn có thể nhạy cảm vì tiết lộ hạ tầng, integration hoặc workflow.

## 10. Introspection là nơi quyết định metadata nào được tiết lộ

RFC 7662 mô tả token introspection endpoint, trong đó RS được phép hỏi trạng thái token và metadata. Response ví dụ đầy đủ:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.example.com
Authorization: Basic <rs-introspection-credential>
Content-Type: application/x-www-form-urlencoded

token=opq_DEMO_TOKEN&token_type_hint=access_token
```

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "client_id": "tasks-web",
  "sub": "employee-42",
  "username": "person@example.com",
  "scope": "tasks:read",
  "aud": "https://tasks-api.example.com",
  "exp": 1893456000,
  "iat": 1893455700,
  "nbf": 1893455700,
  "token_type": "Bearer"
}
```

Phần lớn trường ngoài `active` là metadata theo tiêu chuẩn hoặc extension có điều kiện xuất hiện; **không có nghĩa AS phải luôn trả toàn bộ**. Cần xem contract, loại token, quyền introspection caller và policy từng RS.

### 10.1. Vấn đề privacy nếu trả quá nhiều

Tasks API chỉ cần xác nhận token hợp lệ, đúng audience và scope đọc task của pseudonymous subject. Nó có thể **không cần**:

- Email hoặc username.
- Địa chỉ hoặc số điện thoại.
- Danh sách các audience khác.
- Tên thiết bị hoặc IP gốc.
- Mọi nhóm vai trò và consent.
- Refresh token family ID hoặc grant lineage.
- Lịch sử hoạt động ở Billing.

Một introspection response đầy đủ không cần thiết có thể bị log, lưu cache, đưa vào tracing hoặc cho operator đọc, làm tăng lượng metadata bị phổ biến.

### 10.2. Chỉ trả những trường cần cho quyết định

Một response giới hạn cho Tasks API:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "tasks-pair-8b21",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000,
  "token_type": "Bearer"
}
```

AS chỉ nên tiết lộ những trường đã xác định cần theo contract, nhưng RS vẫn cần đủ dữ liệu để **kiểm validity, issuer, audience, scope, expiration, sender binding nếu có và quyền nghiệp vụ**. Privacy không phải lý do để bỏ kiểm authorization.

### 10.3. Khi token không active hoặc caller không được phép xem

Response chuẩn tối thiểu cho token không active:

```json
{
  "active": false
}
```

Khi token không hợp lệ hoặc RS không được phép introspect token theo chính sách, AS có thể hạn chế thông tin và trả `active=false` theo điều kiện RFC/profile. Khi **chính introspection caller không được xác thực/ủy quyền với endpoint**, AS cần xử lý lỗi caller authentication/authorization, không biến lỗi dependency thành một kết luận token inactive giả.

**Không trả “token này thuộc user X ở tenant B nhưng caller không được phép”** cho một RS chỉ thuộc tenant A. Điều đó tạo privacy/token-existence oracle.

## 11. Xác thực và ủy quyền introspection caller

Một URL `/introspect` được bảo vệ chỉ bằng TLS là chưa đủ: AS cần xác định **ai đang hỏi** và **được biết những gì**.

### 11.1. Caller identity

Các lựa chọn triển khai gồm Client authentication qua credential chuyên dùng, mTLS hoặc cơ chế AS hỗ trợ. Cần tách credential introspection của Tasks và Billing thay vì dùng shared super-secret cho mọi RS.

```text
Tasks RS introspection identity:
    rs-client-id = tasks-rs
    allowed audiences = [tasks-api]
    allowed metadata = [active, iss, sub_pairwise_tasks, scope, aud, exp]

Billing RS introspection identity:
    rs-client-id = billing-rs
    allowed audiences = [billing-api]
    allowed metadata = [active, iss, sub_pairwise_billing, scope, aud, exp]
```

Đây là **policy minh họa**, không phải YAML chuẩn RFC.

### 11.2. Kiểm target token theo recipient

AS có thể áp policy chỉ tiết lộ kết quả có ích khi token thuộc audience của RS hỏi. Nếu Tasks RS trình token dành riêng cho Billing:

- AS không nên trả profile Billing chi tiết cho Tasks.
- Có thể trả trạng thái không active/không tiết lộ metadata theo policy và RFC.
- Tasks RS **vẫn phải kiểm expected audience** nếu nhận response.

### 11.3. Tránh introspection làm oracle

Một RS credential bị đánh cắp có thể bị dùng để dò token IDs hoặc liên kết metadata nếu AS cho tra cứu rộng. Cần:

- Token khó đoán, rate limit và caller authorization.
- Chỉ metadata cần thiết và hạn chế audience.
- Không phân biệt quá chi tiết unknown/expired/revoked/other tenant với caller không được phép.
- Không trả raw token lại trong response.
- Audit introspection queries theo mức cần thiết, không thu PII quá mức.

### 11.4. Không cho Client tự chọn introspection URL

RS phải dùng AS/issuer trust configuration đáng tin. Nếu một request có `iss=https://attacker.example` và RS tự gửi raw bearer token tới URL đó, token có thể bị lộ. Dynamic discovery (nếu có) cần validation/allowlist và chống SSRF theo contract.

## 12. Data minimization không có nghĩa thiếu trường bảo mật

Giảm thiểu metadata cần đi kèm một **minimum security contract**.

| Kiểm tra của RS | Dữ liệu cần hoặc cơ chế tương đương | Nếu thiếu |
|---|---|---|
| Token active | `active` Boolean từ AS tin cậy. | Không chấp nhận token. |
| Đúng issuer/trust domain | `iss` hoặc cấu hình AS được chứng minh tương đương. | Không đoán issuer từ token. |
| Đúng audience | `aud` hoặc một cơ chế audience binding có thẩm quyền. | Không mặc định token dùng được tại mọi API. |
| Đúng scope | `scope`/policy tương ứng. | Không mở quyền theo phỏng đoán. |
| Không quá hạn | `exp` hoặc bảo đảm thời gian hợp lệ theo hợp đồng AS/RS. | Không kéo dài hợp lệ vô hạn khi thiếu expiry evidence. |
| Đúng chủ thể/tenant cho object | Pseudonym/claims hoặc server-side authorization lookup đủ tin cậy. | Không cho truy cập object theo tham số Client tự khai. |
| Sender-bound token | Proof và key/cert binding được xác minh. | Không xem token như Bearer thuần nếu profile yêu cầu binding. |

**Không biến tối giản response thành bỏ kiểm `aud` hoặc `scope`.** Nếu một trường không có trong introspection response, kiến trúc phải định nghĩa bằng chứng thay thế đáng tin hoặc fail closed theo resource policy.

### 12.1. Scope không phải dữ liệu cần hiển thị cho người dùng

Một RS có thể cần `scope=tasks:read` để authorization, nhưng không nhất thiết hiển thị toàn bộ scope hoặc lưu vào analytics. **Dữ liệu cần cho security decision** không đồng nghĩa **dữ liệu cần cho mọi downstream consumer**.

### 12.2. Issuer và recipient phải được gắn đúng bối cảnh

Một AS có thể phát tokens cho nhiều resources. RS cần kiểm token được cấp **cho chính RS đó**, không chỉ `active=true`. Càng chia sẻ token cho nhiều resource, nguy cơ correlation và token leakage rộng hơn; audience scoping vừa là control bảo mật vừa hỗ trợ privacy boundary.

## 13. Privacy by design trong việc cấp opaque access token

### 13.1. Giá trị token và khả năng đoán

Nên sinh Bearer opaque token với nguồn ngẫu nhiên mật mã đủ mạnh, tránh chứa:

```text
KHÔNG NÊN:
    employee-42__tenant-A__tasks:read__2027-01-01

ƯU TIÊN:
    một chuỗi opaque có entropy đủ lớn,
    không suy ra subject, tenant, scope, thời gian hoặc ID tuần tự
```

Nếu token chứa ID tuần tự, email hoặc policy rõ chữ, nó không đạt kỳ vọng privacy của token opaque bất kể được gọi bằng tên "opaque".

### 13.2. Separate token per audience khi phù hợp

Giả sử một Client cần gọi cả Tasks và Billing. Một lựa chọn là phát các access token riêng, mỗi token có audience và scope riêng:

```text
AT-TASKS:
  audience = https://tasks-api.example.com
  scope    = tasks:read

AT-BILLING:
  audience = https://billing-api.example.com
  scope    = billing:read
```

Lợi ích:

- RS không cần biết mọi quyền của Client ở API khác.
- Token Tasks bị lộ không trở thành token dùng được ở Billing.
- Chuỗi token khác nhau giảm correlation **dựa chỉ vào token equality** giữa hai RS.
- Mỗi resource có thể nhận pairwise subject ID.

Đây là **cách thiết kế** cần cân nhắc theo grant/protocol, không phải bắt buộc rằng mọi ứng dụng chỉ được có một audience. Quyền sử dụng nhiều resource có thể cần kiểm soát cross-service correlation và token exchange phù hợp.

### 13.3. Scope vừa giới hạn quyền vừa có thể tiết lộ hành vi

Scope `health:records:read` hoặc `payments:approve` có thể tiết lộ loại chức năng/tài nguyên người dùng liên quan. Không đưa danh sách scope của một grant rộng vào mọi RS nếu RS chỉ cần subset. Dùng scope tối thiểu, Client/resource registration và policy hạn chế metadata.

### 13.4. Đừng nhúng PII vào token value

Ngay cả khi giá trị token được random hóa, việc AS trả `username`, email và toàn bộ profile trong introspection cho mọi caller vẫn làm yếu mục tiêu privacy. Cần phối hợp **token representation** và **metadata disclosure policy**.

## 14. Quyền riêng tư của subject ID: bí danh có thể bị ghép ngược

Một `sub` không phải email vẫn có thể được AS ánh xạ lại:

```text
subject_pseudonym "tasks-pair-8b21"
    -> AS mapping
    -> internal principal employee-42
    -> user profile theo quyền
```

### 14.1. Vì sao vẫn là dữ liệu cần bảo vệ?

- RS có thể liên kết nhiều request của cùng bí danh.
- Khi kết hợp IP, device, timestamps và business records, RS có thể nhận diện người dùng.
- AS hoặc người có quyền mapping có thể tìm user thật.
- Leak data warehouse chứa pseudonyms + activity có thể tạo profile.

Pseudonymization giúp giảm sự hiển lộ trực tiếp; không đồng nghĩa anonymization hay không còn nghĩa vụ bảo vệ dữ liệu.

### 14.2. Pairwise pseudonym cần ổn định trong phạm vi đúng

Nếu Tasks RS cần tham chiếu user qua nhiều request, bí danh trong Tasks cần ổn định theo chính sách. Nếu mỗi request có `sub` ngẫu nhiên không có mapping, RS có thể không thực hiện object authorization/audit đúng.

Một thiết kế có thể tạo định danh theo **issuer + subject + recipient/sector** bằng cơ chế bảo vệ khóa và lifecycle riêng, thay vì tái sử dụng global username. Đây là lựa chọn của AS, không nên để RS tự tính từ email bằng hàm hash không có salt/key.

### 14.3. Hash email không biến thành ẩn danh

`hash(email)` có thể bị dictionary attack vì email có entropy thấp và có thể đoán. Dùng HMAC có khóa hoặc mapping bí danh được bảo vệ giúp giảm rủi ro nhưng vẫn cần access controls, retention và hạn chế sử dụng sai mục đích.

## 15. Một RS tò mò có thể học gì từ introspection?

Giả sử Tasks RS chỉ cần xác định user có thể đọc `task-88`.

### 15.1. Response quá mức

```json
{
  "active": true,
  "sub": "employee-42",
  "username": "person@example.com",
  "email": "person@example.com",
  "department": "Finance",
  "device_name": "Personal iPhone",
  "ip_last_seen": "203.0.113.20",
  "aud": [
    "https://tasks-api.example.com",
    "https://billing-api.example.com"
  ],
  "scope": "tasks:read billing:pay health:read",
  "exp": 1893456000
}
```

Phần lớn các trường ở đây **không phải claims bắt buộc của RFC 7662**; chúng được đưa vào để mô phỏng một AS triển khai tùy biến, quá rộng. Tasks có thể ghi chúng trong logs/cache hoặc tạo profile, ngay cả khi không có nhu cầu.

### 15.2. Response giảm thiểu

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "sub": "tasks-pair-8b21",
  "aud": "https://tasks-api.example.com",
  "scope": "tasks:read",
  "exp": 1893456000
}
```

Tasks dùng pseudonym và quyền đã kiểm để tiếp tục xác minh ownership của `task-88`. AS không cần tiết lộ email/department/device details nếu chính sách không yêu cầu.

### 15.3. Metadata thiếu và profile endpoint khác

Nếu nghiệp vụ **thực sự** cần tên hiển thị để trình bày UI, có thể dùng **endpoint riêng có quyền truy cập cụ thể**, không nhồi mọi PII vào introspection response. Đừng biến introspection endpoint — vốn dùng để xác minh token — thành API hồ sơ người dùng không kiểm soát.

## 16. Introspection tập trung: đánh đổi về khả năng quan sát

Với opaque token, mỗi khi RS **cache miss**, nó có thể gọi AS:

```text
Tasks RS  --> AS: "Token T có hiệu lực không?"
Billing RS --> AS: "Token U có hiệu lực không?"
Reports RS --> AS: "Token V có hiệu lực không?"
```

AS có thể quan sát thông tin về **thời điểm**, **caller RS**, **token/grant** và đôi khi resource/operation khi hợp đồng gửi thêm context. Dù AS tin cậy để authorization, dữ liệu truy cập tập trung có thể trở thành một bộ lịch sử hoạt động.

### 16.1. Những câu hỏi phải đặt cho AS

- AS có lưu một bản ghi cho **mỗi introspection** không?
- Log có raw token, subject ID, Client ID hoặc IP của RS không?
- Ai được xem audit và retention là bao lâu?
- AS có thể suy user đã truy cập dịch vụ nhạy cảm từ audience/caller không?
- Có analytics chung ghép các hoạt động giữa nhiều ứng dụng không?
- Có cần tất cả trường để xử lý bảo mật, hay có thể aggregate/cắt giảm?
- Hạ tầng lưu audit nằm ở nhà cung cấp nào và ai được truy cập?

### 16.2. Caching có thể giảm quan sát tập trung nhưng tạo tradeoff

Nếu RS cache kết quả introspection trong 30 giây, AS có thể nhận ít request hơn. Tuy nhiên:

- RS giữ một bản sao metadata lâu hơn.
- Thu hồi tại AS có thể chưa được RS thấy ngay.
- Cache log/backup tạo thêm bề mặt tiết lộ thông tin.
- Nếu metadata chứa PII, nó được nhân bản giữa các RS nodes.

**Cân bằng privacy – revocation – availability** bằng TTL hữu hạn, giảm metadata, chỉ cache các trường cần thiết và định nghĩa SLO thu hồi. Không dùng caching như lý do bỏ kiểm quyền ở từng request.

## 17. Privacy của cache key và cached introspection response

### 17.1. Không lưu raw bearer token làm tên key dễ quan sát

Ví dụ không nên:

```text
Redis key:
    introspection:opq_RAW_ACCESS_TOKEN_HERE
Redis value:
    {"active":true, "sub":"person@example.com", ...}
```

Nếu Redis metadata, monitoring hoặc dump bị đọc, raw access token có thể bị lộ trực tiếp.

Một mô hình cache key theo digest có khóa:

```text
cacheKey = HMAC_SHA256(
    secretKeyForCache,
    "introspection|" + trustedIssuerId + "|" +
    trustedRecipientId + "|" + rawAccessToken
)
```

Key HMAC phải được bảo vệ, xoay theo policy và không đưa ra public logs. Nếu hệ thống có cách đảm bảo tenant/context đúng qua cache namespace, thêm phân vùng phù hợp để ngăn cache result của một RS được dùng cho RS khác.

### 17.2. Không dùng cùng cached view cho mọi RS

Nếu Tasks và Billing có quyền nhận **metadata khác nhau**, cache một JSON introspection response đầy đủ theo token **rồi phát cho mọi RS** có thể phá vỡ privacy policy.

Cache nên ràng buộc với:

- Trusted issuer / realm.
- Authenticated introspection caller/recipient policy.
- Token identity dưới dạng digest có khóa.
- Token status/version, expiry và revocation epoch khi kiến trúc hỗ trợ.
- Metadata projection tương ứng recipient.
- Tenant partition nếu cần và dựa trên nguồn tin cậy.

### 17.3. Positive TTL và `exp`

Không được cache `active=true` vượt deadline an toàn của token. Với token expiration `exp` và revocation SLO, TTL thực tế cần nằm trong giới hạn của cả hai.

```text
effectivePositiveTTL <= min(
    configuredPrivacyAndPerformanceTTL,
    remainingTokenLifetime,
    revocationStalenessBudget
)
```

Đây là **nguyên tắc thiết kế** chứ không phải một công thức bắt buộc của RFC. Nếu có event invalidation, cần xử lý race/stale read và không coi event delivery tức thì là bảo đảm.

### 17.4. Negative caching và quyền riêng tư

Cache kết quả `active=false` có thể giảm token guessing load nhưng attacker có thể gửi nhiều token giả để làm tăng cardinality. Không lưu raw random guesses vô hạn; giới hạn kích thước, TTL và phân quyền logs. Tránh response timing tiết lộ token ID có tồn tại hay không khi không cần.

## 18. Logging và telemetry: nơi opaque token dễ mất tính riêng tư nhất

Opaque token có thể không chứa email, nhưng logging hệ thống thường nối token với:

```text
Authorization: Bearer opq_...
sub=employee-42
client_id=tasks-mobile
ip=203.0.113.20
route=/v1/tasks/sensitive
request_time=2026-12-05T03:00:00Z
```

Một tổ hợp như vậy đủ tạo lịch sử hoạt động chi tiết, đồng thời raw token có thể bị lạm dụng nếu còn hạn.

### 18.1. Không log raw credentials

Tránh lưu:

- Raw `Authorization` header.
- Raw access token, refresh token, token response, DPoP proof có dữ liệu nhạy cảm.
- Client secret, private key, mTLS private-key material.
- URL path/query chứa bearer credential.
- Full introspection response không cần thiết.
- Raw session cookies và refresh-token family secrets.

### 18.2. Chỉ ghi trường phục vụ vận hành

Ví dụ:

```json
{
  "timestamp": "2026-12-05T03:00:00Z",
  "request_id": "req-93",
  "service": "tasks-api",
  "route_template": "/v1/tasks/{taskId}",
  "auth_decision": "DENY_INSUFFICIENT_SCOPE",
  "issuer_partition": "auth-main",
  "client_category": "mobile",
  "token_fingerprint": "hmac-demo-fingerprint",
  "audience_match": true
}
```

Ngay cả `token_fingerprint` và `issuer_partition` vẫn cần phân quyền và thời hạn lưu, không đưa lên metric labels công khai hoặc trộn giữa môi trường khi không có nhu cầu.

### 18.3. HMAC fingerprint để điều tra có kiểm soát

```text
fingerprint = HMAC_SHA256(
    forensicKey,
    token_kind + "|" + issuer_partition + "|" + raw_token
)
```

HMAC giúp liên kết event theo token trong phạm vi được phép mà không log token thô. Nhưng:

- Fingerprint ổn định **vẫn là identifier có thể liên kết**.
- Key bị lộ hoặc thiết kế oracle sai làm suy yếu bảo vệ.
- Không sử dụng fingerprint thay authentication.
- Không đồng nhất fingerprint giữa nhiều vendor/service nếu muốn giữ boundary.
- Có retention và access policy riêng cho forensic datasets.

### 18.4. Metrics cần aggregate thay vì per-user tracking

Các metric hữu ích:

```text
introspection_requests_total{service, outcome}
introspection_latency_seconds{service}
token_validation_failures_total{reason_class}
refresh_reuse_detected_total{client_category}
revocation_propagation_seconds{region}
```

Không đặt raw token, email, subject ID, full IP hoặc session ID vào label có cardinality cao. Kết hợp aggregate metrics với **protected audit** có chi tiết tối thiểu cần khi điều tra.

## 19. Front channel, URL và browser privacy

Không đặt bearer access token/refresh token trong:

```text
?access_token=...
/sessions/<token>
#access_token=...
```

- **Path/query** có thể vào proxy/CDN/server logs, browser history, Referer tùy policy, analytics và copied links.
- **Fragment** không đi trong HTTP request-target thông thường và không được gửi trong Referer, nhưng JavaScript, extension, history, copy/share và client analytics có thể đọc.
- HTTPS không ngăn endpoint/TLS terminator thấy request URL; `Referrer-Policy` chỉ giảm một đường rò rỉ.

### 19.1. Authorization Code + PKCE

Ưu tiên Authorization Code + PKCE theo Client profile. Callback có thể mang **authorization code ngắn hạn** và `state`, không trả access token trực tiếp vào URL. AS và Client phải kiểm `state`, PKCE, redirect URI, issuer/session binding phù hợp.

Authorization code vẫn cần được bảo vệ, nhưng có tính chất khác Bearer access token; không đánh đồng hai loại credential.

### 19.2. BFF và browser cookies

Kiến trúc Backend-for-Frontend có thể giữ access/refresh token **server-side**, browser dùng session cookie có `HttpOnly`, `Secure`, `SameSite` và bảo vệ CSRF đúng.

BFF giảm việc token có mặt trong JavaScript/browser URLs, nhưng **không loại bỏ XSS hoặc quyền thực hiện request trên phiên người dùng**. Token vẫn có thể lộ qua BFF logs, storage và backend compromise nếu không bảo vệ.

### 19.3. Third-party analytics trên callback

Không gửi `location.href` chứa code/token/session state tới analytics hoặc error vendor. Callback page nên tối giản và được thiết kế để tránh thu thập nhầm credential trước khi dọn URL.

## 20. OAuth Client và privacy của refresh token

Refresh token có thể gắn với authorization grant, Client và một user/session/device. Nó là credential nhạy cảm hơn access token ở khía cạnh **khả năng xin token mới**, nên cần bảo vệ kỹ:

- Client type (public/confidential) và Client authentication đúng.
- Refresh rotation hoặc sender constraint theo yêu cầu RFC 9700 áp dụng cho public clients.
- Absolute lifetime, idle timeout và revocation.
- Lưu trữ trong protected client/server storage phù hợp.
- Không gửi qua URL, logs, crash reports hoặc analytics.
- Không truyền cho RS như access token.
- Không dùng refresh-token family ID làm định danh tracking công khai.

### 20.1. Family metadata cũng có thể lộ riêng tư

Một record nội bộ như:

```yaml
family_id: fam-42
subject_id: employee-42
client_id: tasks-mobile
device_label: personal-phone
last_used_at: 1893455700
revoked_at: null
```

giúp rotation/revocation nhưng cũng có thể suy lịch sử thiết bị và người dùng. Tránh trả toàn bộ family metadata trong introspection hoặc logs. Các trường device label/IP không nên được thu nếu không cần policy vận hành.

### 20.2. Reuse detection không đồng nghĩa attacker

Một consumed refresh token bị trình lại có thể do attacker hoặc **HTTP retry/lost response/concurrency bug**. Sự kiện điều tra nên có mã kết quả và evidence tin cậy, không tự ghi “user bị hack” vào hồ sơ cá nhân chỉ từ reuse event.

## 21. Sender constraint: tăng bảo vệ token nhưng có thể tạo identifier

DPoP (RFC 9449) và mTLS-bound token (RFC 8705) giúp giảm lạm dụng khi attacker chỉ lấy được chuỗi token nhưng **không có private key/chứng chỉ tương ứng**. Tuy nhiên, chúng cũng tạo metadata mà cần quản trị riêng tư.

### 21.1. DPoP key thumbprint

DPoP proof dùng khóa và có thể được ràng buộc với token theo `cnf.jkt`. Nếu Client dùng cùng một DPoP key lâu dài trên nhiều resources/contexts, key thumbprint có thể là **một tín hiệu linkability**.

Các lựa chọn thiết kế:

- Xác định scope và lifecycle của key theo Client/instance/session phù hợp.
- Không dùng một key thumbprint làm universal user ID trong mọi analytics.
- Giảm log proof/JWK/`jti` đầy đủ; chỉ giữ metadata cần kiểm replay.
- Đánh giá tác động của key rotation tới session/refresh tokens và UX.

### 21.2. mTLS client certificate

Certificate subject/serial/thumbprint có thể liên kết workload và đôi khi tổ chức. Không đưa certificate identity chi tiết vào mọi application log nếu chỉ cần kiểm sender binding. RS/AS vẫn phải verify certificate binding đúng trust context.

### 21.3. Proof-of-possession không phải ẩn danh

DPoP/mTLS trả lời câu hỏi **bên trình token có giữ khóa được liên kết hay không**, không trả lời **bên đó có thể được liên kết với cùng một người qua nhiều lần truy cập hay không**.

## 22. Tenant boundary và nguy cơ ghép dữ liệu giữa tổ chức

Một hệ thống đa tenant có thể có:

```text
tenant-A:
  user principal 42
  Tasks RS A
  Client A

tenant-B:
  user principal 42
  Billing RS B
  Client B
```

Nếu các giá trị `user_id=42` trùng nhau, **không** được coi là cùng principal. Cần issuer/tenant/recipient namespace và kiểm object-level authorization.

### 22.1. Metadata projection theo tenant

AS phải xác minh introspection caller được phép thấy token thuộc tenant nào. Một RS tenant A không được nhận `username`, grant details hoặc resource history của tenant B khi không có quyền.

### 22.2. Tránh cache mix-up

Cache key thiếu issuer/tenant/recipient có thể dẫn tới metadata của tenant A được dùng cho token/RS tenant B. Đây là **security bug và privacy incident** cùng lúc.

### 22.3. Admin query và report đa tenant

Một admin thuộc tenant A có thể có quyền revoke family của user A nhưng không xem mọi metadata tenant B. Management API cần **object-level authorization** đối với target và audit scope; danh sách session không nên lộ PII của tổ chức khác.

## 23. Thời hạn lưu, xóa và quyền riêng tư trong vòng đời token

Một AS có thể cần trạng thái token/family để xác minh token còn active, phát hiện replay, thu hồi và phục vụ audit. **Không phải tất cả dữ liệu đều cần giữ cùng một thời gian**.

| Dữ liệu | Mục đích | Hướng retention theo thiết kế |
|---|---|---|
| Active token state | Introspection/authorization. | Giữ khi cần xác minh, hết hạn rồi áp chính sách dọn. |
| Revoked/consumed token marker | Ngăn token sống lại hoặc reuse. | Giữ đủ lâu để bảo vệ lifetime/recovery window theo policy. |
| Refresh family/grant state | Rotation, revocation, sessions. | Theo grant lifetime + nhu cầu audit/recovery. |
| Positive introspection cache | Giảm latency/network. | TTL ngắn theo `exp` và revoke SLO. |
| Negative cache | Bảo vệ AS trước token rác. | Bounded TTL/cardinality; không lưu token thô. |
| Security audit | Điều tra, chứng minh hành động. | Retention theo risk, hợp đồng và quy định áp dụng. |
| Application analytics | Vận hành trải nghiệm. | Aggregate/minimize, không giữ token metadata nếu không cần. |
| Raw HTTP traces | Debug sự cố có kiểm soát. | Tránh raw credentials; ngắn hạn và phân quyền chặt nếu thực sự bắt buộc. |

### 23.1. Vì sao không xóa hết revoked markers ngay?

Giả sử family `F` đã bị revoke, nhưng một backup trước revoke được restore. Nếu không giữ revocation epoch/log đáng tin, token đã bị chặn có thể **trở lại active**. Giữ một số trạng thái kỹ thuật tối thiểu có thể là cần thiết để **ngăn replay và bảo vệ user**.

Giải pháp là **tách dữ liệu tối thiểu cần cho integrity/security** khỏi profile/analytics/PII không cần giữ. Không dùng lý do “cần audit” để giữ mọi raw token và metadata vô thời hạn.

### 23.2. Người dùng yêu cầu xóa dữ liệu

Một yêu cầu liên quan dữ liệu cá nhân cần xem loại dữ liệu, cơ sở xử lý, nghĩa vụ giữ log/audit và luật áp dụng. Không có một thao tác `DELETE token` phổ quát nào tự đáp ứng toàn bộ yêu cầu xóa dữ liệu.

Một quy trình có thể gồm:

1. Xác định user/tenant/issuer liên quan qua hệ thống có quyền.
2. Revoke sessions/grants còn active khi phù hợp.
3. Xóa/anonymize profile hoặc metadata không còn cần thiết theo policy.
4. Giữ **minimum security tombstone/audit** nếu có căn cứ và thời hạn hợp lệ.
5. Xử lý replicas, cache, analytics/vendor datasets, backups theo quy trình và giới hạn thực tế.
6. Ghi lại các bước đã hoàn thành và giới hạn chưa thể kiểm chứng.

Đây là **khuyến nghị kiến trúc/quản trị dữ liệu**, không phải kết luận pháp lý áp dụng tự động cho mọi nơi. Cần phối hợp privacy/legal theo luật và nghĩa vụ của tổ chức.

### 23.3. Token hết hạn không có nghĩa metadata tự biến mất

`exp` chỉ điều khiển tính hợp lệ của token theo profile. Nó **không** tự xóa access logs, token store backups, APM traces hoặc archived audit chứa subject ID. Retention phải được thiết kế, cấu hình và kiểm tra riêng.

## 24. Quyền riêng tư khi thu hồi token và theo dõi phiên

Để xử lý mất thiết bị hoặc incident, admin thường muốn biết **thiết bị nào/phiên nào đang hoạt động**. Trang quản lý session có thể tăng bảo mật nhưng cũng là nguồn dữ liệu hoạt động nhạy cảm.

### 24.1. Trang session nên hiển thị gì?

| Hiển thị phù hợp theo quyền | Cần hạn chế hoặc cân nhắc |
|---|---|
| Ứng dụng/Client, trạng thái phiên, lần sử dụng gần đây ở mức cần thiết. | Raw access/refresh tokens. |
| Thiết bị gắn nhãn do user chọn hoặc mô tả chung. | Định danh thiết bị vĩnh viễn trên mọi ứng dụng. |
| Phạm vi tenant và thao tác "thu hồi phiên". | Thông tin phiên của tenant khác. |
| Thời điểm cấp/hết hạn/thu hồi. | Vị trí chính xác lịch sử không cần thiết. |
| Session ID quản trị có quyền hạn. | Token family internals, security secret hoặc telemetry nhạy cảm. |

### 24.2. Thu hồi bởi admin phải được kiểm quyền

API admin cần xác thực mạnh, RBAC/ABAC trên **target**, tenant/issuer binding, step-up hoặc phê duyệt khi hành động rộng và audit không lộ credential. Một admin có role quản trị không tự được xem mọi lịch sử duyệt dịch vụ của mọi người.

### 24.3. Revoke và privacy incident

Khi access token lộ, có thể:

- Revoke token hoặc family/grant phù hợp.
- Kiểm AS authoritative commit.
- Đo khi RS introspection mới trả `active=false`.
- Theo dõi RS cache/invalidation để biết cửa sổ token còn có thể được chấp nhận.
- Điều tra dữ liệu đã truy cập bằng audit được phân quyền.
- Xóa/hạn chế metadata đã leak trong logs/vendors theo quy trình.

Không bảo đảm “đã thu hồi là không có ai từng đọc dữ liệu”; token theft có thể gây hậu quả trước khi revoke.

## 25. Privacy vs availability: introspection failure phải xử lý đúng

Một hệ thống opaque token phụ thuộc AS introspection có thể gặp timeout, HTTP 5xx, TLS error hoặc authentication failure của RS credential.

### 25.1. Phân biệt trạng thái

| Kết quả | Ý nghĩa | RS nên làm gì |
|---|---|---|
| HTTP 200, `{"active":false}` | AS không xác nhận token active cho caller. | Từ chối token, không tiết lộ nguyên nhân chi tiết. |
| HTTP 200, `active=true` và metadata hợp lệ | Bằng chứng token đang active theo AS/trust contract. | Kiểm audience/scope/expiry/object policy. |
| HTTP 401 từ AS vì credential introspection RS sai | RS không được AS xác thực đúng. | Không kết luận token inactive; fail closed nếu không có cache còn hiệu lực. |
| AS timeout/5xx/TLS failure | Không xác minh được token. | Fail closed, báo lỗi dịch vụ phù hợp; không phát metadata sai. |
| Malformed response / `active` là string | Response không tin cậy. | Fail closed và ghi lỗi contract nội bộ. |

### 25.2. Không tạo privacy leak khi báo lỗi

Nếu RS trả “Token của email X đã bị admin revoke vì thiết bị Y”, response có thể lộ metadata cho bearer presenter, bao gồm attacker. Thường chỉ trả lỗi phù hợp (`invalid_token` hoặc tương đương theo RFC 6750) và giữ lý do chi tiết trong protected audit.

### 25.3. Không log token raw khi AS outage

Trong outage, developer có thể bật debug tracing toàn bộ request/response để điều tra. Đây là thời điểm dễ vô tình làm lộ credential. Cần **redaction luôn bật** và controlled sampling không chứa raw token ngay cả khi incident severity cao.

## 26. Privacy vs security: token lifecycle và hồ sơ hoạt động

Một mô hình token lifecycle:

```mermaid
stateDiagram-v2
    [*] --> ISSUED
    ISSUED --> ACTIVE: Token bắt đầu hợp lệ
    ACTIVE --> EXPIRED: Đến thời hạn
    ACTIVE --> REVOKED: Admin / user / policy thu hồi
    ISSUED --> REVOKED: Thu hồi trước khi sử dụng
    EXPIRED --> RETENTION_REVIEW: Xét dọn metadata
    REVOKED --> RETENTION_REVIEW: Giữ tombstone tối thiểu theo policy
    RETENTION_REVIEW --> PURGED: Dọn dữ liệu đủ điều kiện
    PURGED --> [*]
```

Đây là **mô hình minh họa**; không phải mọi AS có đúng trạng thái như vậy. Ý nghĩa quan trọng:

1. **Token authorization state** (active/revoked/expired) khác **data retention state**.
2. Có thể cần giữ tombstone đủ lâu để chống hồi sinh token, nhưng không cần giữ mọi PII.
3. Cần phân quyền và audit các thao tác xem/xóa dữ liệu.
4. Phải xác định hệ thống nào giữ bản sao: AS DB, Redis, RS caches, SIEM, analytics, backups, vendor services.

### 26.1. Privacy-preserving revocation log

Một log có thể chứa `family_id`, `revoked_at`, `reason_code`, `operation_id` và tenant partition thay vì raw token hoặc username. Tuy vậy các ID nội bộ vẫn có thể là identifiers có thể liên kết; cần tiếp tục giới hạn quyền.

### 26.2. Không dùng refresh family ID làm advertising identifier

Family ID phục vụ rotation/revoke. Nếu đem nó sang analytics giữa nhiều app, nó trở thành một mã theo dõi dài hạn, phá vỡ mục đích giảm metadata. Nên ngăn các đường dùng lại trái mục đích.

## 27. Case study A: Tasks API cần authorization, không cần email

### 27.1. Bối cảnh

Một nền tảng doanh nghiệp có Tasks API. Client dùng opaque token:

```text
Client: tasks-web
AS: https://auth.example.com
RS: https://tasks-api.example.com
Scope: tasks:read
Object: task-88
```

AS hiện trả `sub=employee-42`, `username=person@example.com`, `department=Finance`, `device_label=Personal Phone` cho tất cả RS.

### 27.2. Vấn đề riêng tư

Tasks RS chỉ cần một principal ID ổn định đủ để kiểm ownership của task. Email/phòng ban/thiết bị có thể bị ghi vào request traces, data warehouse hoặc do support đọc; không cần cho quyết định access `task-88`.

### 27.3. Thiết kế cải thiện

- AS xác thực introspection caller `tasks-rs`.
- AS xác nhận token đúng audience Tasks.
- Response chỉ trả `active`, issuer/trust context, pairwise `sub`, `aud`, `scope`, `exp`.
- Tasks RS tra ownership theo pseudonym mapping hoặc access-control service đáng tin.
- RS log `request_id`, route template và decision, không log raw response/token.
- Nếu UI cần tên, gọi profile API riêng theo quyền, không yêu cầu introspection cung cấp profile.

### 27.4. Đánh đổi

Phải duy trì mapping pseudonym và đảm bảo support/audit truy vết có phân quyền. Data minimization không được khiến task ownership bị kiểm tra sai hoặc không thể điều tra security incidents.

## 28. Case study B: một token nhiều audience làm hai RS liên kết user

### 28.1. Bối cảnh

Client có một opaque token T dùng được cho cả Tasks và Billing:

```json
{
  "active": true,
  "sub": "global-user-42",
  "aud": [
    "https://tasks-api.example.com",
    "https://billing-api.example.com"
  ],
  "scope": "tasks:read billing:read",
  "exp": 1893456000
}
```

Cả hai RS cùng ghi `sub` và token fingerprint vào data warehouse dùng chung.

### 28.2. Rủi ro

- Hai nhóm xử lý có thể nối lịch sử hoạt động theo global `sub`.
- Nếu logging nhận raw token, có rủi ro bearer theft.
- Nếu token T bị lộ, attacker có thể dùng ở **cả hai audiences** trong scope.
- Billing có thể thấy người dùng có quyền Tasks dù không cần.

### 28.3. Phương án cải thiện

- Cân nhắc access token riêng theo resource/audience bằng `resource` indicators (RFC 8707) hoặc kiến trúc tương ứng.
- AS chỉ trả metadata cho RS thực sự được phép.
- Dùng pairwise `sub` theo resource nếu nghiệp vụ cho phép.
- Không hợp nhất token fingerprint giữa RS chỉ để phục vụ analytics.
- Scope tối thiểu và RBAC/ABAC trên từng object.
- Audit vẫn có correlation được kiểm soát ở AS/security domain khi cần incident response.

### 28.4. Không tuyệt đối hóa

Một tổ chức có thể cần liên kết danh tính giữa Tasks và Billing để thực hiện thanh toán hoặc báo cáo pháp lý. Khi đó phải có **mục đích rõ, quyền truy cập hẹp và data governance**, thay vì giả định cross-resource linkage luôn bị cấm.

## 29. Case study C: introspection logs trở thành lịch sử sử dụng dịch vụ

### 29.1. Bối cảnh

AS lưu mọi introspection request:

```json
{
  "time": "2026-12-05T03:00:00Z",
  "subject": "employee-42",
  "resource_server": "health-records-api",
  "token_id": "tok-1234",
  "caller_ip": "203.0.113.10",
  "result": "active"
}
```

AS đã **không lộ email trong token** nhưng logs lại tiết lộ ai kiểm token ở một service nhạy cảm và khi nào.

### 29.2. Rủi ro

Insider có quyền xem SIEM có thể suy thói quen hoặc sự kiện truy cập dịch vụ nhạy cảm; vendor logs có thể lưu lâu. `active` là metadata authorization, không phải sự cho phép phân tích thói quen cá nhân.

### 29.3. Cải thiện

- Dùng aggregate metrics cho hoạt động thường nhật thay vì per-subject histories.
- Chỉ ghi chi tiết security audit khi cần, đúng mục đích, với RBAC và retention.
- Pseudonymize identifiers trong logs và lưu mapping tại security domain hạn chế.
- Tách quyền xem logs vận hành khỏi forensic access theo approval.
- Tránh raw access token và full introspection payload.
- Đánh giá thời hạn lưu theo risk, hợp đồng, quy định và nhu cầu incident response.

### 29.4. Kết luận

**Không thấy claims trong token không có nghĩa không tạo metadata về người dùng ở bên ngoài token.** Hệ thống introspection và observability có thể trở thành nơi tập trung dữ liệu cá nhân nếu không có policy.

## 30. Case study D: RS cache leak làm lộ PII nhiều tenant

### 30.1. Bối cảnh

Một RS dùng Redis cache:

```text
key = sha256(raw_token)
value = full_introspection_response
```

Response chứa `email`, `tenant`, `scope`, `device_name`. Redis được chia sẻ với nhiều ứng dụng và key không gắn authenticated RS identity.

### 30.2. Nguy cơ

- Ứng dụng ngoài phạm vi có thể đọc metadata RS khác.
- Cache key/value bị dump có thể tạo database liên kết token fingerprint ↔ PII.
- Cùng token được introspect bởi các caller khác nhau nhưng nhận chung response, dẫn đến **oversharing**.
- Nếu cache TTL quá dài hoặc invalidation sai, RS có thể chấp nhận token đã revoke.

### 30.3. Cải thiện

- HMAC digest có khóa, namespace issuer/recipient/policy phù hợp.
- Metadata projection tối thiểu cho đúng RS.
- Access control/network isolation tới Redis, encryption/transport phù hợp.
- TTL giới hạn theo token `exp`, revoke SLO và privacy retention.
- Không ghi Redis keys/values trong debug logs.
- Test cross-tenant/cross-RS cache isolation và stale revocation races.

### 30.4. Giới hạn

HMAC key không tự thay quyền đọc Redis. Một operator có full Redis access vẫn đọc cached metadata; cần **least privilege, encryption/storage policy và minimization ở value**.

## 31. Mô hình STRIDE/LINDDUN theo vấn đề riêng tư

STRIDE hỗ trợ nhìn các mối đe dọa bảo mật, còn LINDDUN là một khung thường dùng để phân tích privacy threats. Không cần coi tên framework là bằng chứng hệ thống đã an toàn; mục tiêu là hỏi đúng câu hỏi.

| Vấn đề | Ví dụ trong OAuth opaque | Ranh giới/biện pháp |
|---|---|---|
| **Linkability** | Cùng `sub` hoặc token fingerprint nối Tasks và Billing. | Pairwise IDs, tách token theo audience, policy log aggregation. |
| **Identifiability** | Introspection trả email, device, IP không cần thiết. | Selective disclosure, pseudonymization, caller ACL. |
| **Non-repudiation / over-retention** | Audit chi tiết lưu vĩnh viễn các hoạt động cá nhân. | Purpose/retention rules, access controls; cân bằng accountability. |
| **Detectability** | Unauthorized RS dò token tồn tại qua timing/metadata. | Caller authentication, rate limit, giảm token-existence oracle. |
| **Information disclosure** | Raw token/PII xuất hiện trong logs hoặc analytics. | Redaction, encrypted storage, least privilege. |
| **Unawareness** | Người dùng không biết token metadata được giữ để phân tích hành vi. | Transparency và data governance phù hợp. |
| **Non-compliance risk** | Giữ dữ liệu lâu, chia sẻ vendor không có kiểm soát. | Rà soát luật/hợp đồng, data inventory và privacy review. |
| **Spoofing/token theft** | Attacker dùng Bearer token lộ. | Sender constraint, TLS, scope/audience, revoke. |
| **Tampering** | Sửa cache introspection để đổi `sub`/`aud`. | Trusted AS, integrity, CAS/version, cache isolation. |
| **Denial of service** | Introspection overload, ép fail open. | Rate limit, HA, fail closed với cache hợp lệ có giới hạn. |

Một privacy risk register nên ghi **actor, asset, data recipient, legal/business purpose, control, owner, mức độ rủi ro còn lại** thay vì chỉ liệt kê “opaque token” như một kiểm soát đầy đủ.

## 32. Thiết kế hệ thống theo nguyên tắc privacy by default

### 32.1. Token issuance

- Opaque values khó đoán, không nhúng email/PII.
- Scope/audience hạn chế theo Client/resource.
- Access token lifetime ngắn theo risk; refresh token bảo vệ bằng rotation/sender constraint, absolute/idle expiry.
- Không để Client tự xin quyền vượt grant hoặc audience không được đăng ký.
- Không dùng `sub` toàn cục nếu pairwise ID khả thi và không phá nhu cầu nghiệp vụ.

### 32.2. Introspection

- AS xác thực/ủy quyền **từng RS caller**.
- Cấu hình metadata projection theo recipient/resource.
- Không trả profile đầy đủ, danh sách devices hoặc cross-audience grants nếu không cần.
- Với token không active hoặc unauthorized caller, tránh tiết lộ token-existence/user details.
- Response được RS xử lý như security-sensitive data, không tự xuất sang analytics.

### 32.3. Resource Server

- Kiểm active, trusted issuer, audience, scope, expiration, token type và object/tenant rights.
- Giới hạn cache duration và visibility.
- Không để Client giả `X-Verified-Subject` hoặc introspection results.
- Không log raw token, header, full URL query hay metadata quá mức.
- Không coi `active=true` chứng minh bearer presenter là legitimate user.

### 32.4. Operations

- Role-based access cho logs, token store, forensic search và admin UI.
- Retention riêng cho logs, tombstones, active state, analytics và backups.
- Secret/key management, audit về quyền xem dữ liệu.
- Dashboard aggregate metrics; forensic dataset chỉ theo vụ việc/nhu cầu.
- Vendor due diligence, dữ liệu được chuyển đi, hợp đồng và chính sách xử lý tương ứng.

### 32.5. Incident response

- Revoke token/family/grant đúng scope.
- Kiểm RS/AS cache lag và end-to-end revoke SLO.
- Giới hạn quyền xem bản ghi chứa token/PII đã lộ.
- Xóa/sanitize dữ liệu ở nơi có thể, thông báo/cân nhắc nghĩa vụ theo luật áp dụng.
- Kiểm hậu quả API thực tế; không tự khẳng định “không có dữ liệu bị đọc”.

## 33. Pseudocode: introspection và metadata projection theo caller

Một kiến trúc minh họa có thể dùng:

```text
function introspect(token, authenticatedCaller):
    if not authenticatedCaller.canUseIntrospectionEndpoint:
        return HTTP_401_OR_403

    record = authoritativeLookupSecureDigest(token)

    if record unavailable due infrastructure failure:
        return DEPENDENCY_ERROR  // Không tự coi active=false

    if record missing or inactive or expired or revoked:
        return { "active": false }

    if not authorizedForTokenAudience(
        authenticatedCaller,
        record.issuer,
        record.audiences,
        record.tenant
    ):
        return { "active": false }  // hoặc policy hạn chế disclosure

    view = projectMinimalMetadata(
        record,
        authenticatedCaller.recipientPolicy
    )

    return {
        "active": true,
        "iss": view.issuerIfRequired,
        "sub": view.pairwiseSubjectIfRequired,
        "aud": view.allowedAudience,
        "scope": view.allowedScope,
        "exp": view.expiry
    }
```

Đây là **pseudocode**, không phải endpoint hoặc response builder chuẩn sẵn có. Trường nào cần đưa vào response phải phù hợp RFC 7662, contract, token type và yêu cầu validation của RS. Không trả các key chứa `undefined` thực tế; pseudocode chỉ biểu thị lựa chọn projection.

### 33.1. Không cấp metadata chỉ dựa vào caller-supplied audience

Nếu RS tự khai `aud=billing-api`, AS vẫn phải xác thực identity của RS và kiểm đối chiếu audience với registration/quyền thực. Input tự khai không tạo authorization.

### 33.2. Không che trường bắt buộc để đạt “ít dữ liệu” bằng mọi giá

Nếu Tasks RS cần subject pseudonym để kiểm ownership, phải có dữ liệu/mapping đủ tin cậy. Privacy-safe design không được biến `if no sub then allow` thành fail-open.

## 34. Ma trận kiểm thử privacy của opaque token

| # | Tình huống | Kỳ vọng |
|---|---|---|
| 1 | Người chỉ nhìn opaque token T không có quyền AS. | Không tự trích email, subject hoặc scope từ chuỗi token. |
| 2 | Opaque token có embedded plain email/tenant ID. | Security/privacy review thất bại; thiết kế token value phải sửa. |
| 3 | Token có entropy thấp hoặc ID tuần tự. | Kiểm thử đánh dấu nguy cơ guessing và correlation. |
| 4 | JWT JWS có `email` trong payload. | Review nhận ra claims đọc được; không coi signature là encryption. |
| 5 | JWE không có decryption key. | Payload không được đọc nếu encryption/key management đúng. |
| 6 | Bearer opaque token bị lộ. | Vẫn là credential có thể bị lạm dụng; incident policy áp dụng. |
| 7 | Tasks RS introspect token aud=Tasks. | Chỉ nhận metadata Tasks được phép. |
| 8 | Tasks RS introspect token aud=Billing. | Không nhận Billing profile, token existence metadata bị hạn chế. |
| 9 | RS chưa xác thực gọi introspection. | AS từ chối endpoint access. |
| 10 | RS credential đúng nhưng thiếu quyền tenant. | AS không tiết lộ metadata tenant khác. |
| 11 | Introspection request chứa token không tồn tại. | `active=false` tối thiểu theo policy, không lộ user. |
| 12 | Token expired/revoked. | Không trả profile chi tiết của token inactive. |
| 13 | AS introspection timeout. | RS fail closed; không giả `active=false` đã xác minh. |
| 14 | Introspection trả `active="true"` dạng string. | RS từ chối malformed schema. |
| 15 | RS thấy `active=true` nhưng aud sai. | RS từ chối; privacy không thay audience validation. |
| 16 | RS thấy đúng aud nhưng thiếu scope. | Từ chối operation thiếu quyền. |
| 17 | RS có scope đúng nhưng subject không sở hữu object. | Object/tenant authorization từ chối. |
| 18 | Introspection response chứa `username` không cần thiết. | Metadata minimization kiểm phát hiện và loại bỏ. |
| 19 | Tasks và Billing nhận global `sub` chung ngoài nhu cầu. | Review đánh giá linkability và áp pairwise khi hợp lý. |
| 20 | Pairwise subject IDs cùng user giữa hai recipients. | IDs khác nhau theo policy nhưng mapping AS ổn định. |
| 21 | Pairwise `sub` không được mapping tới ownership đúng. | Access control không cho sai user; test báo lỗi thiết kế. |
| 22 | Một token nhiều aud được dùng ở hai RS. | Không vô tình dùng chung full metadata view/forensic fingerprint. |
| 23 | Access token value dùng lặp trong một RS. | Hệ thống nhận diện linkability risk dù token opaque. |
| 24 | DPoP key thumbprint xuất hiện ở nhiều app. | Review đánh giá cross-app linkability/retention. |
| 25 | mTLS identity được log đầy đủ trong APM. | Redact/limit theo mục đích và quyền. |
| 26 | API Gateway ghi `Authorization` header. | Redaction kiểm thử thất bại nếu raw token còn trong log. |
| 27 | Client đưa access token vào URL query. | Security test chặn/ghi cảnh báo, không lưu raw token. |
| 28 | Callback analytics gửi `code`/`state`/access token. | Không được gửi dữ liệu nhạy cảm tới vendor không có nhu cầu. |
| 29 | RS cache key là raw token. | Test/review phát hiện và chuyển sang protected digest. |
| 30 | Cache response của Tasks được trả cho Billing. | Recipient/issuer/tenant isolation ngăn metadata mix-up. |
| 31 | Cache positive TTL vượt `exp`. | Không chấp nhận token quá expiration. |
| 32 | AS revoke, RS cache vẫn active. | Đo propagation, không vượt revocation SLO. |
| 33 | Cache stale write ghi đè revoked tombstone. | Version/CAS/invalidation ngăn hồi sinh state cũ. |
| 34 | Redis dump bị truy cập trái phép. | Không có raw bearer token trong key; metadata projection tối thiểu. |
| 35 | Negative cache chứa 1 triệu token ngẫu nhiên. | Bounded cardinality/TTL tránh DoS và over-retention. |
| 36 | SIEM logs chứa subject/email và route nhạy cảm lâu năm. | Retention/access minimization review phát hiện rủi ro. |
| 37 | Metrics label chứa raw token hoặc `sub` per-user. | Test linter/telemetry policy từ chối. |
| 38 | HMAC fingerprint được dùng xuyên mọi tenant. | Review đánh giá linkage; partition theo domain khi phù hợp. |
| 39 | Hash email không có khóa được dùng làm anonymous ID. | Test privacy analysis chỉ ra nguy cơ dictionary/linkability. |
| 40 | User yêu cầu revoke toàn bộ sessions. | AS commit revoke; RS reject trong SLO, không để token sống lại. |
| 41 | Admin tenant A xem session metadata tenant B. | Object-level authorization từ chối. |
| 42 | Admin dùng endpoint chỉ có role, không kiểm target. | BOLA test fail; bắt buộc target binding. |
| 43 | Refresh family state chứa device label nhạy cảm. | Không đưa qua introspection hoặc logs nếu không cần. |
| 44 | Client Credentials token có service identity. | Không nhầm service principal với user subject. |
| 45 | Backup trước revoke được restore. | Revocation log/epoch ngăn hồi sinh token. |
| 46 | Token hết hạn nhưng APM vẫn giữ raw header. | Retention/redaction remediation, không coi exp đã xóa log. |
| 47 | Analytics vendor nhận full introspection JSON. | Data minimization/privacy review chặn. |
| 48 | AS introspection audit ghi mọi user/resource chi tiết. | Kiểm purpose, RBAC, retention, aggregate metrics. |
| 49 | Introspection caller bị compromise, dò token metadata. | Authorization/rate limits, hạn chế disclosure. |
| 50 | DPoP token bị lộ nhưng sender key không lộ. | Token use bị chặn theo proof binding đúng. |
| 51 | Attacker có token và private key. | Không coi sender constraint đủ; revoke/monitor vẫn cần. |
| 52 | Security incident cần truy vết user từ pseudonym. | Quy trình giải bí danh có approval/least privilege, không public mapping. |
| 53 | User deletion request tới AS/RS/vendor stores. | Data inventory, retention exceptions và completion audit theo policy. |
| 54 | RS introspection outage, nhân viên bật full debug. | Redaction vẫn hoạt động, không log raw credentials. |
| 55 | API responses tiết lộ “user X bị revoke”. | Public error không tiết lộ identity/reason quá mức. |
| 56 | Multi-region cache invalidation trễ. | Revoke SLO được đo, metadata không dùng stale ngoài giới hạn. |
| 57 | Shared gateway đọc token rồi forward verified header. | Strip client headers, backend trust boundary đúng và log tối thiểu. |
| 58 | Token Tasks bị gửi vào Billing. | Billing không nhận token ngoài audience; không leak Tasks metadata. |
| 59 | Synthetic canary trong tracing pipeline. | Không còn raw token hoặc secret ở collector/export. |
| 60 | Synthetic test toàn vòng đời issue → introspect → revoke → purge. | Security state đúng, audit tối thiểu, retention được thực thi. |

### 34.1. Kiểm thử metadata projection thực tế

```text
Given:
    Token T active=true
    issuer=AS-1
    subject=internal-user-42
    aud=[tasks-api]
    scope=tasks:read

When:
    Authenticated Tasks RS introspects T

Then:
    active=true
    aud includes tasks-api
    scope sufficient for requested operation
    sub is Tasks pseudonym (if contract uses it)
    no username/email/device/history outside approved fields

When:
    Authenticated Billing RS introspects T

Then:
    no Tasks-only personal metadata is disclosed
    Billing RS cannot authorize T for billing-api
```

### 34.2. Kiểm thử log leakage

Tạo **synthetic token** không có quyền thực và cho nó đi qua API, gateway, error path và introspection; quét các điểm quan sát hợp lệ:

```text
CANARY_OPAQUE_TOKEN_PRIVACY_TEST_ONLY_01
```

Test phải phân biệt **raw token không được lưu** với **fingerprint nội bộ được phép**. Không dùng token production cho canary hoặc đẩy raw credential vào CI artifacts.

## 35. Checklist review riêng tư trước khi triển khai

1. Token value có thực sự opaque với recipient và không nhúng thông tin đoán được?
2. Nếu là JWT, claims có thể đọc từ JWS payload không; có trường nhạy cảm không cần thiết không?
3. Những actor nào có thể đọc **raw access/refresh token** ở Client, gateway, proxy, RS, AS và logs?
4. Token có được dùng tại nhiều resource/audience không? Có tăng linkability/blast radius không?
5. RS nào cần `sub`, `client_id`, `scope`, `aud`, `exp` để authorization?
6. Có **username/email/device/location** đang được AS trả dư trong introspection không?
7. AS có xác thực/ủy quyền caller introspection trên đúng issuer/tenant/audience không?
8. Token inactive/unknown/cross-tenant có tiết lộ user metadata qua response hoặc timing không?
9. Có thể dùng pairwise subject IDs đúng phạm vi mà không phá business authorization không?
10. Có dùng chung global identifier qua nhiều RS hoặc vendor analytics ngoài nhu cầu không?
11. HMAC fingerprint có namespace/key quản lý và retention riêng không?
12. RS cache có metadata projection theo recipient và key context đầy đủ không?
13. TTL cache có tuân `exp`, revocation SLO và data minimization không?
14. Caches, backups và logs có phân quyền, không lưu raw bearer token không?
15. AS có lưu toàn bộ introspection history theo user không? Vì sao, ai xem, retention bao lâu?
16. Client có đưa token vào URL, fragment, deep link hoặc third-party analytics không?
17. Browser SPA/BFF/native có bảo vệ token phù hợp Client profile không?
18. Refresh rotation/reuse detection/sender binding có giữ privacy của session/device metadata không?
19. DPoP/mTLS key identifiers có dùng lâu và cross-app linkage không?
20. Multi-tenant cache/audit/admin APIs có ngăn metadata của tenant này lộ cho tenant kia không?
21. Có quy trình revoke token/family/grant và đo RS rejection thực tế không?
22. Khi introspection outage, có fail closed mà không log credential dưới chế độ debug không?
23. Retention/deletion workflow phân biệt security tombstone với optional analytics data chưa?
24. Có privacy/legal review đối với dữ liệu cá nhân và bên xử lý thứ ba theo luật áp dụng chưa?
25. Có test cross-RS selective disclosure, synthetic log canary và replay/revoke/cache race chưa?

## 36. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| “Opaque token là token được mã hóa.” | Opaque chỉ nói recipient không tự diễn giải được; representation nội bộ tùy AS. |
| “Opaque token luôn là dữ liệu ẩn danh.” | Token, `sub`, IP và metadata có thể liên kết tới người dùng. |
| “Không có email trong token nghĩa không còn PII.” | Pseudonym, logs và metadata có thể là dữ liệu cá nhân theo ngữ cảnh. |
| “Opaque token bị lộ cũng không dùng được vì không đọc claims.” | Bearer credential bị lộ vẫn có thể được trình tại RS. |
| “JWT ký là JWT được giữ bí mật.” | JWS signature không mã hóa payload; claims thường đọc được. |
| “Cứ trả toàn bộ introspection metadata cho RS.” | Cần caller authorization và data minimization theo recipient. |
| “`active=true` là đủ cho mọi API.” | RS phải kiểm issuer, aud, scope, exp, sender proof và object/tenant authorization. |
| “AS không có dữ liệu về hành vi user vì chỉ thấy token opaque.” | AS có mapping token và có thể thấy introspection traffic theo caller/time. |
| “Dùng pairwise `sub` là hoàn toàn không thể liên kết.” | IP, client ID, token fingerprint, key thumbprint và business data vẫn có thể liên kết. |
| “Đổi token thường xuyên làm user hoàn toàn ẩn danh.” | Rotation giảm token equality window; không xóa identifier khác. |
| “Hash email là anonymization.” | Hash thông thường có thể bị đoán/tra ngược và vẫn linkable. |
| “Không ghi raw token nhưng log HMAC fingerprint vô hạn là riêng tư.” | Fingerprint vẫn là identifier; cần retention, quyền xem và mục đích. |
| “Càng cache lâu càng bảo vệ privacy vì ít introspection.” | RS giữ metadata lâu và chậm biết revoke; cần cân bằng SLO. |
| “Token hết `exp` là logs sẽ tự xóa.” | Expiration không điều khiển log/backup retention. |
| “Sender constraint ngăn mọi theo dõi.” | Key/cert identity có thể là định danh ổn định; proof-of-possession không phải anonymity. |
| “RS fail open khi AS outage sẽ cải thiện UX mà không ảnh hưởng privacy.” | Attacker có token có thể truy cập dữ liệu; phải fail closed. |
| “Xóa mọi revoked state ngay là tốt nhất cho privacy.” | Có thể hồi sinh token/replay sau restore; giữ tombstone tối thiểu theo policy. |
| “Scope OAuth đồng nghĩa người dùng đã đồng ý mọi cách xử lý dữ liệu.” | Scope là grant/authorization signal; cơ sở pháp lý, mục đích sử dụng và transparency cần xem riêng. |

## 37. Câu hỏi tự kiểm tra

**1.** Vì sao opaque access token giúp giảm disclosure so với JWT access token thông thường đã ký?  
**Trả lời:** Bên nhìn chuỗi opaque thường không đọc trực tiếp claims. JWT JWS thường có payload Base64URL đọc được dù signature bảo vệ integrity; không nên nhúng PII không cần thiết.

**2.** Người đọc một opaque Bearer access token không hiểu nội dung. Token có thể bị lạm dụng không?  
**Trả lời:** Có. Nếu token còn active, đúng audience/scope và không có sender binding cần thêm khóa, người giữ chuỗi có thể thử gọi RS.

**3.** Có `sub=user-42` nhưng không có email. Có thể nói dữ liệu hoàn toàn ẩn danh không?  
**Trả lời:** Không. `sub` ổn định có thể liên kết activity và AS có mapping user; còn IP, Client ID và business records.

**4.** Vì sao Tasks RS không nên nhận `username` và metadata thiết bị từ introspection nếu không cần?  
**Trả lời:** Vì tạo oversharing và tăng dữ liệu PII được cache/log/expose. RS chỉ cần metadata cho security/authorization decisions và nghiệp vụ đã xác định.

**5.** Nếu bỏ `aud` để response ngắn hơn, RS có an toàn không?  
**Trả lời:** Không tự động. RS cần kiểm audience qua một nguồn có thẩm quyền/contract tương đương; thiếu bằng chứng thì fail closed, không đoán token dùng được khắp nơi.

**6.** Pairwise subject ID giúp gì và không giúp gì?  
**Trả lời:** Giảm correlation dựa trên cùng `sub` giữa recipients; không loại linkability qua token, IP, Client ID, key thumbprint hoặc business records.

**7.** Cùng opaque token T được trình 20 lần tới Tasks RS. RS có thể liên kết những request đó không?  
**Trả lời:** Có. Equality của token là một identifier trong lifetime, dù RS không đọc claims trực tiếp.

**8.** AS introspection có thể làm tăng privacy risk nào?  
**Trả lời:** Tập trung dữ liệu về thời điểm, caller RS và token/grant, có thể tạo lịch sử truy cập nếu log quá chi tiết hoặc giữ quá lâu.

**9.** Vì sao introspection caller cần được xác thực và phân quyền?  
**Trả lời:** Để RS/Client không được phép không thể hỏi metadata token của nơi khác; giảm token-existence oracle và cross-resource information disclosure.

**10.** RS cache introspection metadata 1 giờ có chắc bảo vệ privacy tốt hơn 10 giây không?  
**Trả lời:** Không. Ít query tới AS hơn nhưng metadata nằm ở RS lâu hơn, revocation lag lớn hơn và tăng retention/exposure. Cần policy dựa `exp`, SLO và data minimization.

**11.** HMAC token fingerprint không phải raw token. Có cần bảo vệ nó không?  
**Trả lời:** Có. Nó có thể liên kết requests/sessions, được xem là security-sensitive identifier theo ngữ cảnh; cần key management, phân quyền và retention.

**12.** Refresh token family ID nên được đưa vào mọi RS introspection response để tiện tra cứu không?  
**Trả lời:** Thường không. Family ID phục vụ AS rotation/revocation; RS chỉ cần nếu có mục đích/contract cụ thể và quyền phù hợp.

**13.** DPoP key thumbprint có thể gây correlation không?  
**Trả lời:** Có nếu reuse key ổn định qua nhiều resources; sender binding tăng bảo mật nhưng không tự mang lại unlinkability.

**14.** Một admin tenant A truy vấn introspection/management để xem metadata user tenant B. Quy tắc nào cần?  
**Trả lời:** Caller/object-level authorization theo issuer/tenant/target và chỉ tiết lộ metadata được phép; không chỉ kiểm role admin chung.

**15.** Token `exp` đã qua, liệu tất cả dữ liệu về token tự động bị xóa khỏi SIEM/backup?  
**Trả lời:** Không. Expiration chỉ ảnh hưởng token validity; logs/backups/analytics cần retention/deletion lifecycle riêng.

**16.** Vì sao không xóa mọi revoked/consumed token marker ngay khi user yêu cầu dọn dữ liệu?  
**Trả lời:** Marker có thể cần tối thiểu để chống replay/hồi sinh token, nhất là backup restore, theo thời hạn và căn cứ lưu trữ hợp lệ; có thể giảm PII đi kèm.

**17.** AS không phản hồi introspection do timeout. RS nên xử lý thế nào?  
**Trả lời:** Không kết luận token inactive hay active; dùng cache đã được xác minh còn hạn theo policy hoặc fail closed với lỗi dịch vụ phù hợp.

**18.** `scope=tasks:read` có cho user đọc mọi task ở tenant khác không?  
**Trả lời:** Không. Scope không thay object/tenant authorization.

**19.** Có nên lưu `email` trong JWT để RS tiện làm giao diện?  
**Trả lời:** Phải xét purpose và privacy cost. Với JWS, email dễ được đọc bởi người giữ token; có thể chuyển sang pseudonym và profile endpoint được phân quyền khi thực sự cần.

**20.** Đổi access token riêng theo audience có thể giúp privacy thế nào?  
**Trả lời:** Hạn việc RS khác thấy/use cùng token, giảm correlation theo token equality và giới hạn blast radius khi lộ; vẫn cần quản lý `sub`/logs/Client context.

**21.** Một RS vẫn nhận token bị AS revoke trong vài giây; liên quan quyền riêng tư ở đâu?  
**Trả lời:** Attacker có Bearer token bị lộ có thể tiếp tục truy cập dữ liệu cho đến khi cache/invalidation phản ánh revoke theo SLO.

**22.** Điều cốt lõi của privacy-by-design cho opaque token là gì?  
**Trả lời:** Không chỉ ẩn claims khỏi chuỗi token mà phải hạn mức tiết lộ và lưu giữ ở **AS → RS → cache → logs → vendors**, bảo vệ subject identifiers, audience/scope, lifecycle và quyền truy cập dữ liệu ở từng boundary.

## 38. Tài liệu tham khảo

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): vai trò Client/AS/RS, grant, access/refresh token, scope và Client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer-token security, Authorization header và lưu ý về token trong URI/query.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): `active`, metadata, xác thực/ủy quyền introspection endpoint và cân nhắc riêng tư khi tiết lộ thông tin token.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): cơ chế thu hồi token, thời hạn và tác động tới access/refresh tokens liên quan.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): giới hạn access token theo resource/audience, giúp giảm token substitution và phạm vi lộ.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): bảo vệ OAuth hiện đại, refresh rotation/sender constraint và giảm token theft.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proof/key binding và `cnf.jkt`, cần xét cả linkability của key identifiers.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): client authentication/sender constraints dựa vào certificate.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): access JWT claims và xác minh tại RS; xem xét minimization claims.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): cấu trúc và claims của JWT, phân biệt signed token với encrypted token.
- [RFC 7516 — JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516): mã hóa thông tin trong JWE khi cần confidentiality.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): thực hành an toàn JWT, tránh validation/token confusion.
- [RFC 7636 — Proof Key for Code Exchange](https://www.rfc-editor.org/rfc/rfc7636): bảo vệ code flow khi trao đổi token.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): redirect/code flow cho native Client, tránh token leakage qua deep links.
- [RFC 9207 — OAuth 2.0 Authorization Server Issuer Identification](https://www.rfc-editor.org/rfc/rfc9207): giảm issuer mix-up trong authorization response khi có nhiều AS.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): cấp token downstream theo resource/delegation với scope/audience phù hợp.

**Kết luận:** **Opaque token có thể tăng quyền riêng tư bằng cách không phơi bày claims trực tiếp trong giá trị token**, đặc biệt khi so với JWT ký nhưng không mã hóa chứa thông tin nhận diện. Nhưng opaque token **không mặc nhiên ẩn danh, không ngăn Bearer token bị đánh cắp hoặc bị liên kết giữa nhiều request**, và **không ngăn AS/RS/logging hệ thống thu thập metadata**. Thiết kế đúng phải kiểm soát **token issuance, scope/audience, pairwise identifiers, introspection caller authorization và selective disclosure, RS object-level authorization, cache isolation/TTL, privacy-safe logging, retention và revocation SLO**. Quyền riêng tư được duy trì bằng **các ranh giới tiết lộ thông tin có kiểm chứng trong toàn vòng đời**, không chỉ bằng tên gọi “opaque”.
