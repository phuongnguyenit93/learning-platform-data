# Thiết kế authentication, authorization và quota cho API trên Alibaba Cloud

> **Chương:** API và điều phối ứng dụng
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh học tập:** Xây dựng và vận hành ứng dụng trên Alibaba Cloud qua các dịch vụ tài khoản, phân quyền, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và sự kiện. Trọng tâm là kiến trúc an toàn, mở rộng, giám sát được và kiểm soát chi phí.

Một nền tảng học trực tuyến có ứng dụng **Spring Boot** trên **ACK/ECS**, giao diện web/mobile, **ApsaraDB RDS** lưu đăng ký học, **OSS** lưu học liệu và API cho đối tác. Một đối tác muốn gọi `GET /v1/courses` và `POST /v1/enrollments`; học viên muốn xem tiến độ của **chính mình**. Nếu chỉ đặt API Gateway ở trước backend mà không có thiết kế quyền và giới hạn tải, vẫn có thể xảy ra ba lỗi nghiêm trọng:

- Một token đăng nhập hợp lệ của học viên A được dùng để gọi `GET /v1/students/B/progress` và xem dữ liệu của học viên B.
- API key đối tác được cấp để đọc danh mục nhưng gọi cả endpoint ghi enrollment hoặc được sử dụng vượt phạm vi tenant.
- Một client được xác thực gửi 30.000 request/giây, làm cạn pool kết nối RDS/OSS, khiến mọi khách hàng đều timeout dù không có truy cập trái phép.

Giải pháp đòi hỏi **ba quyết định tách biệt**:

1. **Authentication (AuthN):** *ai* đang gọi API và bằng chứng danh tính có hợp lệ không?
2. **Authorization (AuthZ):** principal đã xác thực *được phép làm gì* với route, tenant và **object cụ thể**?
3. **Quota/throttling:** principal có *bao nhiêu ngân sách sử dụng* theo thời gian, chi phí và năng lực downstream? Khi vượt ngưỡng, hệ thống xử lý ra sao?

Bài học sử dụng **Alibaba Cloud Cloud-native API Gateway** làm ví dụ gateway managed, kết hợp **RAM**, **VPC/ACK**, **Spring Security**, **RDS**, **CloudMonitor/SLS** và giới hạn phía ứng dụng. Các chính sách mẫu, QPS, quota, giới hạn thời gian đều là **giả định để học tập**; không phải SLA hoặc báo giá của Alibaba Cloud.

**Cập nhật sản phẩm tại ngày 29/11/2026:** **API Gateway (Traditional Version)** đã ngừng mua mới từ **23/08/2026**, sẽ ngừng gia hạn/nâng phiên bản từ **21/03/2027**, và có lịch ngừng dịch vụ hoàn toàn **21/09/2027** (các mốc UTC+8). Alibaba Cloud khuyến nghị chuyển sang **Cloud-native API Gateway**. Bài này ưu tiên sản phẩm mới, nhưng vẫn phân biệt chức năng của Traditional Gateway cho hệ đang migration.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt AuthN, AuthZ, rate limit, concurrency limit, quota theo kỳ, billing quota và WAF.
2. Vẽ trust boundary `Client → Cloud-native API Gateway → Spring Boot → RDS/OSS`, chỉ rõ kiểm tra ở gateway và ở backend.
3. Chọn **Global Authentication** cho use case B2C hoặc **Consumer Authentication + Consumer Authorization** cho B2B.
4. Chọn phương thức xác thực **API key, JWT, HMAC, OIDC/OAuth 2.0, custom authorizer, mTLS** phù hợp loại client.
5. Thiết kế JWT verification gồm **signature, algorithm allowlist, issuer, audience, exp/nbf/iat, kid/JWKS và key rotation**.
6. Phân biệt **OAuth access token**, **OIDC ID token**, refresh token và API key; tránh dùng token sai mục đích.
7. Kết hợp **RBAC, ABAC, scopes, resource ownership, tenant isolation**; áp dụng default deny và least privilege.
8. Xây bản đồ quyền theo endpoint và hành động, xác định trường hợp cần `401`, `403`, `404` hoặc `429`.
9. Thiết kế throttling route-wide, per-consumer, per-tenant, per-IP, concurrent requests và quota ngày/tháng; biết bẫy tính theo từng gateway node.
10. Phân biệt **Cloud-native API Gateway QPS policy** với **AI Gateway token/credit quotas** và quota tự xây cho API business.
11. Tích hợp Spring Boot OAuth2 Resource Server/JWT và kiểm quyền cấp object bằng service/repository layer.
12. Thiết kế rotation/revocation, bảo vệ secrets, WAF, VPC, RAM, audit, alert, fault injection và runbook.
13. Thực hành ba kịch bản gateway, quota, tenant authorization và thực hiện ma trận kiểm thử không tác động production.

## 2. Ba câu hỏi khác nhau: AuthN, AuthZ và quota

| Câu hỏi | Khái niệm | Input đáng tin | Kết quả |
|---|---|---|---|
| “Ai gọi?” | **Authentication** | Chữ ký JWT hợp lệ, session/OIDC, HMAC, mTLS client cert, API key | Principal/consumer identity đã xác minh |
| “Có quyền nào?” | **API authorization** | Consumer grants, role/scope, policy, tenant ownership từ nguồn tin cậy | Permit/deny cho route/hành động/object |
| “Dùng bao nhiêu?” | **Throttling** | Counter per route/consumer/tenant/time window | Admit hoặc HTTP 429 khi vượt tốc độ |
| “Tổng quyền sử dụng còn bao nhiêu?” | **Quota** | Metered requests/credits/tokens per billing cycle | Chấp nhận hoặc từ chối khi hết hạn mức |
| “Hệ thống còn chịu nổi?” | **Capacity protection** | Concurrency, CPU, RDS connections, downstream latency | Backpressure, 429/503/circuit breaker |
| “Request có dấu hiệu tấn công?” | **WAF/bot/IP rules** | IP/rules/signatures/behavior | Block/challenge theo policy |

Một client có JWT đúng chữ ký **không có nghĩa** được đọc mọi khóa học. Một principal đã được cấp `courses:read` **không có nghĩa** chưa hết quota hoặc backend vẫn có capacity. Ngược lại, quota còn nhiều **không thay thế** xác thực danh tính.

### 2.1. Phân biệt các mã HTTP

| Mã | Trường hợp thường gặp | Lưu ý |
|---|---|---|
| `400 Bad Request` | Thiếu field, sai format ID, malformed request | Không biến validation thành 401 một cách máy móc |
| `401 Unauthorized` | Không có/không hợp lệ/đã hết hạn credential | Có thể kèm `WWW-Authenticate` cho Bearer |
| `403 Forbidden` | Đã biết principal nhưng bị từ chối quyền route/action | Không tiết lộ object details không cần thiết |
| `404 Not Found` | Object không tồn tại; hoặc cố tình che giấu sự tồn tại khi unauthorized | Policy phải nhất quán, tránh enumeration |
| `409 Conflict` | Vi phạm version/state/business conflict | Không retry mù quáng |
| `429 Too Many Requests` | Rate/usage threshold exceeded | `Retry-After` nếu biết, header quota theo contract |
| `503 Service Unavailable` | Backend/gateway tạm không đủ khả năng phục vụ | Retry budget; có thể dùng `Retry-After` |
| `502/504` | Gateway/backend response lỗi hoặc timeout | Tách monitoring gateway/upstream |

**Không dùng 403 để thông báo hết quota chỉ vì principal có danh tính hợp lệ** nếu hệ đang biểu diễn traffic throttling bằng 429. Với **quota thanh toán theo kỳ**, contract cần mô tả rõ mã và response body; một số dịch vụ trả code riêng khi vượt usage budget.

## 3. Kiến trúc nhiều lớp: Gateway là PEP, backend vẫn kiểm business

### 3.1. Sơ đồ tham chiếu

```mermaid
flowchart LR
    C["Web/Mobile / Partner API"] --> DNS["DNS + HTTPS/WAF"]
    DNS --> G["Cloud-native API Gateway\nAuthN + route AuthZ + limits"]
    IDP["OIDC Provider / Identity service\nJWKS, token issuer"] -.-> G
    G --> APP["Spring Boot trên ACK/ECS\nRBAC/ABAC + object ownership"]
    APP --> DB[("ApsaraDB RDS\nsource of truth")]
    APP --> OSS[("OSS/private objects")]
    G --> OBS["SLS/CloudMonitor/Tracing"]
    APP --> OBS
    APP --> CACHE[("Optional Redis/Tair\nquota/cache")]
```

- **Gateway** là một *policy enforcement point (PEP)* cho identity ở ingress, consumer permissions ở route, throttling và một số security policies.
- **Identity Provider (IdP)/Authorization Server** chịu trách nhiệm xác thực người dùng, đăng nhập, phát token và JWKS/rotation. Gateway thường **verify** chứ không nên tự lưu user passwords.
- **Backend** kiểm tra **nghiệp vụ**: học viên có sở hữu tiến độ này không, đối tác thuộc tenant nào, người dùng có được mua khóa học hay không. Những điều đó thay đổi thường xuyên trong RDS.
- **RAM** quản trị tài nguyên Alibaba Cloud; **database grants** kiểm truy cập RDS; **ACK RBAC** kiểm quyền Kubernetes; ba thứ này không tự cấp quyền cho API end user.
- **Observability** phải ghi cả gateway deny/429 và application deny/forbidden, nhưng không log token/PII.
- **TLS/VPC** giới hạn attack surface; nếu backend lộ public direct endpoint có thể bypass gateway, phá cơ chế AuthN/AuthZ/quota.

### 3.2. Thứ tự logic ở đường request

```mermaid
sequenceDiagram
    participant U as Client
    participant G as Cloud-native API Gateway
    participant I as Identity/JWKS
    participant A as Spring Boot API
    participant D as RDS
    U->>G: GET /v1/students/42/progress + Bearer
    G->>I: Resolve trusted JWKS (cached/controlled)
    I-->>G: Public key
    G->>G: Verify identity + route authorization
    G->>G: Apply rate/concurrency controls
    alt Reject
      G-->>U: 401 / 403 / 429
    else Admit
      G->>A: Forward request with trusted identity
      A->>A: Validate token/context, scope and tenant ownership
      A->>D: SELECT ... WHERE tenant_id=? AND student_id=?
      D-->>A: Authorized data only
      A-->>U: 200 (via gateway)
    end
```

Sơ đồ minh họa **phân lớp trách nhiệm**, không áp đặt thứ tự thực thi cố định giữa tất cả gateway plugins; thực tế authentication, rate limiting, WAF, CORS và rewrite có thể được áp dụng theo **plugin execution order** và policy. Phải kiểm cả đường reject không tiêu tốn tài nguyên backend, và **không được tin các identity headers do client tự điền**.

### 3.3. Threat model

| Đối tượng/rủi ro | Kiểm soát |
|---|---|
| Anonymous bot scan API | WAF/IP rule, public endpoint quota, syntax validation |
| Token giả mạo/sai `aud` | Signature + pinned algorithm + issuer/audience validation |
| JWT/Key bị đánh cắp | TLS, short TTL, rotation/revocation, monitoring misuse |
| Partner có key nhưng không được phép write | Consumer authorization theo route/operation, backend scope |
| User A truy cập object B | AuthZ theo tenant/owner **tại service + query SQL** |
| Headers `X-User-Id` giả | Drop/overwrite inbound identity headers ở trusted proxy |
| Một tenant flood API | Per-tenant rate limit + global hard cap + concurrency |
| Quota counter per node bị vượt | Distributed enforcement hoặc conservative budget |
| Revoked user vẫn có token dài hạn | Token TTL ngắn, authoritative checks, revocation/version policy |
| RDS overload sau retry | Bulkhead, circuit breaker, bounded retries, quotas |
| Gateway outage nhưng backend public | Private backend, bypass deny network policy |

## 4. Chọn sản phẩm Alibaba Cloud đúng vòng đời năm 2026

### 4.1. Traditional API Gateway đang có lộ trình ngừng dịch vụ

Theo thông báo chính thức **23/07/2026**:

| Mốc (UTC+8) | Thay đổi | Hành động |
|---|---|---|
| **23/08/2026** | Ngừng mua mới Traditional API Gateway | Không chọn cho dự án mới |
| **21/03/2027** | Ngừng gia hạn và nâng phiên bản | Hoàn tất kiểm thử/canary migration sớm |
| **21/09/2027** | Dừng hoàn toàn dịch vụ Traditional | Chuyển domain/traffic, xác minh quyền và quota |

Nguồn: [Alibaba Cloud API Gateway Traditional — Product introduction/retirement](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/what-is-api-gateway).

**Migrate không chỉ đổi tên dịch vụ:** ở Traditional, **API Group** tương ứng gần với **API** Cloud-native, còn một **API** truyền thống gần với **Operation** trong mô hình REST API Cloud-native. AppKey/AppSecret và AppCode/HMAC/rules có thể cần mapping, regenerate hoặc policy recreation.

Nguồn: [Migrate Traditional → Cloud-native (manual)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-existing-api-gateway-instances-to-cloud-native-api-gateway), [Migration tool overview](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-to-cloud-native-api-gateway-tool-migration).

### 4.2. Cloud-native API Gateway và AI Gateway có mục đích khác

| Sản phẩm | Định hướng | Liên quan tới bài |
|---|---|---|
| **Cloud-native API Gateway** | Ingress/API lifecycle, route/operation, service discovery ACK/Nacos, authentication, throttling, WAF, mTLS | **Lựa chọn chính** cho REST API business/partner |
| **AI Gateway** | Model/Agent/MCP API, consumer auth, token/credits, LLM FinOps, model-related policy | Khi API gọi model và quota tính theo tokens/credits |
| **API Gateway Traditional** | Legacy App/AppCode/SDK authorizer/throttling | Chỉ hỗ trợ hệ hiện hữu và migration |
| **ALB/Ingress** | L7 load balancing/routing | Không tự thay full consumer AuthZ/quota catalog |
| **WAF 3.0** | Chống tấn công web/API/bot | Phối hợp Gateway, **không** thay user business permission |
| **RAM/STS** | Quyền thao tác API **quản trị Alibaba Cloud** | Không thay public customer API authz |
| **MSE cloud-native gateway** | Dòng microservices gateway/plugin có tài liệu riêng | Một số công cụ tương tự, console/parameters có thể khác APIG Cloud-native |

Không lấy tài liệu **Traditional/AppKey** hoặc **AI Gateway quotas** rồi dán vào console **Cloud-native API Gateway** mà không đối chiếu đúng Edition/API type. Alibaba Cloud có nhiều tên gateway tương tự, nhưng **resource hierarchy và policy** không phải lúc nào giống nhau.

Nguồn: [Cloud-native API Gateway overview](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/what-is-cloud-native-api-gateway), [Product comparison](https://www.alibabacloud.com/help/en/api-gateway/product-overview/).

## 5. Authentication: chọn cơ chế theo loại client và rủi ro

| Cơ chế | Bằng chứng danh tính | Dùng khi | Giới hạn chính |
|---|---|---|---|
| **API key** | Secret random gửi kèm request | Partner machine-to-machine đơn giản, rủi ro thấp | Bearer secret, lộ là sử dụng được; không truyền user identity |
| **HMAC / AK-SK signature** | Chữ ký request bằng shared secret | B2B cần request tamper detection | Canonicalization, replay protection và key rotation phức tạp |
| **JWT Bearer access token** | JWT chữ ký từ trusted issuer | Web/mobile/resource API, service-to-service | Must validate claims; token leak/revocation |
| **OAuth 2.0** | Authorization code/client credentials → access token | Delegated access, machine-to-machine | Scope/audience/token type policy |
| **OpenID Connect (OIDC)** | User login qua IdP, ID token/session | B2C SSO, browser app | ID token không tự đồng nghĩa API access token |
| **mTLS** | Client cert + TLS mutual authentication | B2B/service-to-service high assurance | PKI, cert rotation, CRL/identity mapping |
| **Custom authorization service** | Gateway gọi external decision endpoint | Opaque token/proprietary auth/policy | Latency, availability, fail-open/closed semantics |

### 5.1. API key có thể đủ, nhưng không phải giải pháp đăng nhập người dùng

API key chỉ nhận dạng **app/consumer**; không tự chứng minh user cuối đứng sau client có quyền học khóa X. Không đặt secret cố định trong JavaScript browser/public mobile binary, không gửi qua query string trừ khi thiết kế được review đặc biệt (dễ lọt logs/browser history/referrer). Ưu tiên header HTTPS, rotation, per-partner key, scope và quota theo consumer.

Tài liệu Cloud-native Gateway 2026 hỗ trợ **API key, JWT, HMAC** cho consumer authentication ở REST API; tạo consumer và **grant route/API** riêng. Nguồn: [Manage consumers](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/creating-a-consumer), [Authentication policy](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy).

### 5.2. HMAC có tác dụng gì?

HMAC ký một dạng **canonical request** gồm method/path/query/headers/body digest/timestamp theo giao thức cụ thể. Gateway tính lại signature bằng secret của consumer; nếu nội dung bị sửa sau khi ký, signature không khớp.

Tuy nhiên:
- **HMAC không tự ngăn replay** nếu một signed request có thể bị gửi lại; cần timestamp window và nonce/requestId/idempotency.
- Canonicalization ở client/server phải thống nhất Unicode, URL encoding, header casing, body hash và query order.
- Secret **không** truyền qua network, chỉ signature + public key ID; secret phải nằm trong secret manager.
- Nếu API Gateway HMAC plugin có format/signing policy riêng, dùng **SDK/docs chính thức**, không áp pseudocode tự chế.

### 5.3. mTLS tăng ràng buộc thiết bị/dịch vụ, không thay business AuthZ

mTLS giúp server xác minh client certificate, phù hợp trusted partner systems. Nhưng cert được cấp cho “partner-A” không có nghĩa partner-A được POST vào mọi tenant. Vẫn phải map certificate identity → principal, assign roles/scopes/route grants, áp quota và object-level policy. Kiểm cert renewal, trust anchors, revoked certs, SNI/hostname, và backend mTLS nếu chọn end-to-end.

## 6. JWT: xác thực đúng chữ ký và đúng ngữ cảnh sử dụng

Một JWT thường có ba phần `header.payload.signature` (Base64url encoded), các claim **không mã hóa** nếu là JWT/JWS thông thường; client có thể đọc payload. **Không đưa passwords, OTP, card data hoặc PII nhạy cảm vào JWT** chỉ vì đã ký.

### 6.1. Ví dụ claims khái niệm

```json
{
  "iss": "https://idp.example.invalid/",
  "sub": "student-1001",
  "aud": "lms-course-api",
  "iat": 1795924800,
  "nbf": 1795924800,
  "exp": 1795925700,
  "jti": "token-0029",
  "scope": "courses.read progress.read",
  "tenant_id": "t-13",
  "roles": ["STUDENT"]
}
```

Đây là **payload minh họa, không phải token đã ký và không cấp quyền thực**. Các số `iat/nbf/exp` chỉ minh họa Unix time; production phải phát token với current timestamps chính xác. API/backend không được tin claim cho tới khi xác minh signature và validator.

### 6.2. Checklist verifier tối thiểu

1. Parse token có giới hạn kích thước/độ sâu; từ chối malformed.
2. Chỉ chấp nhận các thuật toán có trong **allowlist cấu hình** (ví dụ RS256/ES256); tuyệt đối không chấp nhận `alg=none` hoặc algorithm confusion.
3. Lấy public key từ **trusted issuer JWKS** đã cấu hình, không fetch URL từ token claim/header không đáng tin.
4. Kiểm `kid` là key có thật, đúng issuer/algorithm/key usage; không tự chọn bất kỳ key bên ngoài.
5. Kiểm JWS signature đúng, không chỉ base64-decode.
6. Kiểm `iss` đúng **chuỗi issuer đã tin** và `aud` chứa resource/API identifier đúng; tránh dùng token phát cho API khác.
7. Kiểm `exp`, `nbf`, `iat` với clock skew **nhỏ, có policy**; từ chối token hết hạn/“future” không hợp lệ.
8. Kiểm token type/use và scopes, subject/tenant; không đánh đồng OIDC ID token với access token.
9. Kiểm principal/tenant vẫn active theo business khi cần (revocation, user suspended, security policy version).
10. Từ chối nếu cấu hình JWKS/issuer lỗi thay vì tự động bypass; có kế hoạch key cache và rotation.
11. Nếu proxy forward identity, strip client-supplied identity headers và chỉ chấp nhận thông tin từ trusted gateway.
12. Đối với quyền dữ liệu, đọc authorization state từ nguồn phù hợp (RDS/entitlement), không chỉ roles snapshot trong JWT dài hạn.

### 6.3. B2C Global Authentication và JWT

Cloud-native API Gateway có thể cấu hình **Global Authentication**: JWT, OIDC hoặc custom authentication service. Trong tài liệu 06/2026, cấu hình JWT tham chiếu JWKS/issuer/subject theo phương thức; **đừng giả định một gateway policy xác thực JWT ở ingress đã kiểm mọi `aud`/`roles` theo business** nếu chưa cấu hình hoặc test. Backend resource server nên kiểm audience/scope/ownership độc lập theo risk model.

Nguồn: [Global authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/global-authentication-1/), [JWT authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-jwt-authentication).

### 6.4. JWT revocation là vấn đề thực tế

JWT stateless nếu phát với `exp` 24 giờ có thể tiếp tục được chấp nhận sau khi người dùng bị khóa cho tới khi hết hạn, trừ khi có denylist/token version/revocation state. Chọn:

- Short-lived access token (ví dụ lab 15 phút) + refresh token rotation an toàn.
- Session/consent revocation ở IdP và application entitlement checks cho thao tác nhạy cảm.
- Security-event cache invalidation hoặc principal `tokenVersion`/`rolesVersion` khi cần.
- Key rotation theo issuer `kid`, overlapping JWKS trong thời gian chuyển.
- Revoke emergency compromised key có tác động toàn bộ tokens ký bởi key đó.

Không coi “đã đổi password” là bảo đảm mọi JWT cũ không sử dụng được nếu resource API chưa kiểm chính sách revoke tương ứng.

## 7. OAuth 2.0 và OIDC: token nào phục vụ việc gì?

### 7.1. Phân biệt các loại token

| Artifact | Được dùng để | Không nên dùng để |
|---|---|---|
| **Authorization code** | Browser callback đổi lấy token qua token endpoint | Gọi business API trực tiếp |
| **Access token** | Gọi resource server/API theo audience/scope | Kết luận browser đã login nếu không có cơ chế identity phù hợp |
| **ID token (OIDC)** | Chứng minh identity/login cho **OIDC client** theo audience client ID | Thay thế access token cho mọi REST API tùy ý |
| **Refresh token** | Xin access token mới theo client/session policy | Gửi tới resource API; không log hoặc nhúng public script |
| **API key** | Nhận dạng consumer/partner application | Chứng minh người dùng cuối hoặc quyền sở hữu object |
| **RAM STS token** | Gọi Alibaba Cloud APIs đúng RAM actions/resources | Tự cấp quyền học viên trong custom business API |

**OAuth 2.0** là framework cấp quyền truy cập; **OIDC** thêm lớp xác thực người dùng/ID token. Với browser/mobile, ưu tiên **Authorization Code + PKCE** theo khuyến nghị hiện đại, có `state`/`nonce` và redirect URI allowlist; không chọn implicit/password grant làm mặc định. Với machine-to-machine, **Client Credentials** phù hợp khi không có end user.

### 7.2. Sơ đồ OIDC browser login

```mermaid
sequenceDiagram
    participant B as Browser
    participant G as Cloud-native API Gateway
    participant I as OIDC IdP
    participant A as Spring Boot
    B->>G: GET protected route
    G-->>B: Redirect tới authorization endpoint
    B->>I: Login + consent (state, PKCE/nonce)
    I-->>B: Redirect callback code
    B->>G: Callback with code
    G->>I: Token exchange (secure channel)
    I-->>G: ID/access token per protocol
    G-->>B: Secure session cookie / login result
    B->>G: GET protected resource + session
    G->>G: Verify identity/session
    G->>A: Forward trusted request
    A->>A: Authorize tenant + object
    A-->>B: Response via gateway
```

Gateway hỗ trợ OIDC flow với IdP/callback/session cookies theo hướng dẫn; phải cấu hình **cookie Domain/Secure/HttpOnly/SameSite**, CSRF protection và redirect host allowlist cho app browser thực tế. Trong Cloud-native OIDC guide, callback path được mô tả `/oauth2/callback`; không hardcode path ngoài tài liệu product-specific.

Nguồn: [Cloud-native API Gateway OIDC (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-oidc-authentication).

### 7.3. B2B machine-to-machine

Đối tác internal service gọi API có thể dùng:
- API key/HMAC với consumer grant nếu cần integration đơn giản.
- OAuth2 client-credentials access token `aud=lms-partner-api`, scopes `courses.read` và `enrollments.create`.
- mTLS để xác minh workload identity ở network hop.

**Đừng gán `sub=partner-app` thành student user**; application identity khác end-user identity. Nếu đối tác hành động thay mặt học viên, cần user delegation/on-behalf-of contract và audit đầy đủ.

## 8. Consumer Authentication và Consumer Authorization trên Cloud-native API Gateway

### 8.1. B2B không chỉ bật một nút Authentication

Theo docs Cloud-native 2026:

1. Tạo **Consumer** với authentication method API key/JWT/HMAC.
2. Trên API/route phù hợp, **enable Consumer Authentication policy**.
3. Trong **Consumer Authorization**, cấp consumer quyền với API/route/operation cần thiết.
4. Publish/republish policy theo API type/version khi console yêu cầu; kiểm runtime trên từng instance.
5. Test **positive và negative cases** cho từng consumer.

**Quan trọng:** bật Consumer Authentication nhưng **chưa grant authorization** khiến API **deny by default**; trong tài liệu quản lý API/route, thay đổi một số cấu hình phải republish mới áp dụng. Không “sửa sự cố” bằng cách tắt auth để mọi partner vào được.

### 8.2. Ma trận quyền B2B

| Consumer | `GET /v1/courses` | `POST /v1/enrollments` | `GET /v1/admin/reports` |
|---|---|---|---|
| `partner-readonly` | Allow | Deny | Deny |
| `partner-enrollment` | Allow | Allow, tenant scoped | Deny |
| `partner-analytics` | Deny | Deny | Allow sau scope contract |
| Anonymous | Deny (ngoại trừ public route được công bố) | Deny | Deny |

Một partner được grant `POST /v1/enrollments` vẫn phải kiểm **tenantId, productId, event replay/idempotency, credit/payment rules** ở backend. **Gateway route-level authorization không biết tất cả business objects**.

### 8.3. Global Authentication B2C khác Consumer Auth B2B

| Tiêu chí | Global Authentication | Consumer Authentication |
|---|---|---|
| Persona | End user đăng nhập/SSO B2C | Partner, application, tenant API consumers |
| Phạm vi | Instance/domain/path với blacklist/whitelist exemption | API/route/operation + consumer grants |
| JWT config | Trusted issuer/JWKS và global policy | Consumer identity, key/JWKS + grants |
| Cấu hình cấp quyền | Path require/bypass auth theo policy | **Phải gán Consumer Authorization riêng** |
| Vẫn cần backend AuthZ? | **Có**: user scope/resource ownership | **Có**: tenant/object/action |
| Rủi ro | Whitelist/blacklist đảo nghĩa khiến public nhầm | Enable auth rồi chưa grant → deny all |

Trong Global Authentication, **Whitelist Mode** theo docs là *danh sách đường dẫn **bypass** auth*, còn ngoài danh sách phải auth; **Blacklist Mode** là đường dẫn **require** auth, còn ngoài danh sách có thể bypass. Tên “whitelist” dễ gây hiểu ngược: viết test cho route public/private trước khi rollout.

Nguồn: [Consumer Authentication & Authorization (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-consumer-authentication), [Consumer Authorization (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/authorized-consumer), [Manage consumers](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/creating-a-consumer).

### 8.4. Authorization scope

Cloud-native API Gateway quản lý quyền theo **REST Operation**, **HTTP Route** hoặc **API** tùy API type. Cấp quyền tối thiểu; tránh grant toàn API khi chỉ cần một GET operation. Đặt environment/instance ở scope đúng, không để credentials staging dùng production. Lưu change log khi grant, revoke và khi route/version được publish.

## 9. Authorization ở backend: RBAC, ABAC, scope và object-level checks

### 9.1. RBAC chỉ là lớp đầu

**RBAC (Role-Based Access Control)** gán quyền theo role:

- `STUDENT`: `courses:read`, `progress:read_self`.
- `INSTRUCTOR`: `courses:manage_owned`, `students:read_enrolled`.
- `TENANT_ADMIN`: `users:manage_tenant`, `reports:read_tenant`.
- `PLATFORM_ADMIN`: một số thao tác system-wide có audit và phê duyệt đặc biệt.
- `PARTNER_READONLY`: `courses:read_public`.

Vấn đề: user A và user B đều có `STUDENT`, nhưng user A **không được xem tiến độ của B**. Nếu chỉ kiểm role, lỗi **Broken Object Level Authorization (BOLA/IDOR)** xảy ra.

### 9.2. ABAC, ReBAC và resource ownership

**ABAC (Attribute-Based Access Control)** quyết định dựa trên subject, object, action và context:

```text
authorize(subject, action, resource, environment) -> PERMIT | DENY

Ví dụ:
  subject.tenantId = resource.tenantId
  AND action = "progress:read"
  AND (
    subject.studentId = resource.studentId
    OR subject has "progress:read_any_tenant" with approved role
  )
  AND subject.status = ACTIVE
  AND resource.visibility = ALLOWED
```

**ReBAC (Relationship-Based Access Control)** mô tả quan hệ, ví dụ người hướng dẫn được xem dữ liệu của học viên đang thuộc lớp của họ. Việc kiểm quan hệ có thể cần query database authoritative hoặc policy engine.

Quy tắc quan trọng: **default deny**, kiểm quyền trên **mỗi object**, không chỉ ở danh sách. Nếu API hỗ trợ batch IDs, kiểm **từng record**, không kiểm role một lần rồi trả toàn bộ.

### 9.3. Dữ liệu truy vấn phải có tenant scope

Cách nguy hiểm:

```sql
-- Sai: chỉ lọc ID do client cung cấp.
SELECT student_id, completed_lessons
FROM course_progress
WHERE student_id = ?;
```

Cách an toàn hơn (cùng với authorization check):

```sql
SELECT student_id, course_id, completed_lessons
FROM course_progress
WHERE tenant_id = ?
  AND student_id = ?
  AND course_id = ?;
```

Giá trị `tenant_id` lấy từ **trusted authenticated principal/entitlement context**, không từ `X-Tenant-Id` do client tự gửi. Query theo tenant không đủ nếu học viên A có thể đọc B trong cùng tenant; cần thêm **ownership/membership policy**.

### 9.4. API privilege matrix có action và object

| Route | Scope yêu cầu | Điều kiện object | Dấu vết audit |
|---|---|---|---|
| `GET /v1/courses` | `courses.read` hoặc public policy | Chỉ public courses, filter tenant | Anonymous/consumer |
| `GET /v1/students/{id}/progress` | `progress.read` | `studentId == principal` hoặc instructor relation | Actor, student, outcome |
| `POST /v1/enrollments` | `enrollments.create` | Tenant match, anti-replay, eligibility, billing | Idempotency key, actor |
| `GET /v1/tenants/{id}/reports` | `reports.read` | Tenant authorized, data sensitivity | Filters/export/action |
| `DELETE /v1/courses/{id}` | `courses.delete` | Owner/admin in tenant, approval | Change and reason |
| `GET /health` | Public only when safe | Không lộ secrets/internal topology | Health status |
| `POST /admin/quotas` | Internal admin permission | Change approval and owner | Before/after quota |

**Không lấy role `admin` từ JWT tự do phát bởi tenant khác** và coi là admin nền tảng. Role values phải được diễn giải theo **trusted issuer + audience + tenant + resource server**.

## 10. Phân tách quyền: RAM, gateway consumer, JWT scopes và RDS

Một dự án có ít nhất bốn danh tính độc lập:

| Danh tính | Được cấp ở đâu? | Làm được gì? |
|---|---|---|
| **RAM role cho DevOps** | Alibaba Cloud RAM policies | Tạo/sửa Cloud-native Gateway, WAF, SLS, ACK resources |
| **Gateway Consumer “partner-a”** | Gateway Consumers + Authorizations | Gọi một số API/operation đã grant |
| **End-user/OIDC subject** | IdP/OAuth authorization server | Sở hữu identity + scopes/claims |
| **RDS app account** | Database GRANT/role | `SELECT/INSERT/UPDATE` đúng bảng/schema |
| **ACK ServiceAccount/K8s RBAC** | ACK | Truy cập tài nguyên Kubernetes; RRSA có thể lấy RAM role theo setup |
| **OSS RAM role/STS** | RAM/OSS bucket policy | Đọc/ghi object đúng bucket/prefix |

**Không có quy tắc “RAM FullAccess ⇒ API consumer được gọi mọi route”**. RAM administrator có thể *cấu hình* gateway; điều đó khác việc client có valid token/authorization và quyền đọc row trong RDS.

### 10.1. Least-privilege trong vận hành

- Gateway owner quản lý policies; security team duyệt thay đổi AuthN/AuthZ; DevOps triển khai route; business owner phê duyệt partner scopes.
- Tài khoản CI/CD chỉ có quyền deploy các resources/instance của môi trường đó; không cấp wildcard Cloud-wide.
- Ứng dụng Spring Boot kết nối RDS bằng DB role ít quyền; không dùng root.
- Bộ log SLS và tracing có IAM riêng, hạn chế quyền export/unmask.
- Credential lifetime cho workload nên dùng RAM roles/STS (nếu thao tác Alibaba APIs); database/JWT keys quản lý qua KMS/Secrets Manager.

### 10.2. Token identity không tự chứng minh cloud resource permission

User B có JWT `course.read` không được upload OSS trực tiếp bằng token đó. Backend phải xác minh và sau đó dùng **RAM role của service** để truy xuất OSS có policy, hoặc phát STS/signed URL ngắn hạn, đúng object prefix và thời hạn.

## 11. API key, HMAC và key lifecycle

### 11.1. API key cho consumer

Đối tác nhận một **random high-entropy API key**; gateway chỉ chấp nhận qua HTTPS. Mỗi partner/env có secret riêng; gắn quota và authorization cho **consumer identity**, không dùng một global key tất cả khách hàng.

Tài liệu Cloud-native cung cấp key-auth plugin và consumer keys, có thể **tham chiếu key** trong plugin thay vì plaintext; tính năng reference key yêu cầu official plugin ≥2.1.10 và custom plugin ≥2.1.11 theo docs **07/2026**, và consumer key reference hỗ trợ API key authentication. Nguồn: [Reference keys](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/reference-key), [key-auth plugin](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-auth-plug-ins).

**API key trong URL query string** dễ lọt logs/proxy/cache/referrer, nên với ứng dụng mới ưu tiên credential header mà gateway/SDK hỗ trợ. Tuyệt đối không để API key permanent trong SPA hoặc app mobile có thể reverse engineer.

### 11.2. Quy trình rotation không gây downtime

1. Inventory consumer ID, owner, routes, expiration, last-used time.
2. Tạo key mới cho consumer hoặc credential tương ứng, **không log secret**.
3. Cho phép old+new trong thời gian chuyển **nếu policy/edition hỗ trợ**; nếu không, dựng kế hoạch switchover.
4. Trao key mới qua secret manager/out-of-band secure channel.
5. Canary requests với key mới, xác minh AuthN/AuthZ/quota.
6. Theo dõi tỉ lệ requests bằng key cũ; chốt deadline.
7. Revoke key cũ, kiểm 401/403 từ chính key đó.
8. Audit event và revoke emergency nếu lộ key; không chờ lịch định kỳ.

Nếu một key bị lộ, việc **tăng throttling không thay thế revoke**. Một attacker có thể vẫn đọc dữ liệu trong hạn mức cho phép.

### 11.3. HMAC anti-replay phải tách khỏi idempotency business

Một request signed `POST /enrollments` hợp lệ có thể được phát lại y nguyên trong thời gian timestamp acceptance window. Gateway signature chỉ chứng minh integritiy/possession of secret, còn business app cần:

- Nonce hoặc request ID cache/durable table với TTL theo replay window.
- Timestamp freshness policy (ví dụ trong vài phút, do contract quy định).
- Business `Idempotency-Key` để một enrollment/payment không ghi hai lần.
- Signature coverage của method/path/query/selected headers/body, không để body bị thay mà chữ ký vẫn hợp lệ.
- Đối chiếu scheme HMAC **chính xác theo gateway sản phẩm**: format canonical và headers khác giữa Traditional/AppKey và Cloud-native/HMAC.

**Không tự thiết kế thuật toán HMAC tùy ý khi SDK chính thức có sẵn.**

## 12. OAuth/OIDC token lifecycle, session và sự cố revoke

### 12.1. TTL và refresh

Một cấu hình học tập giả định:

- Access token TTL = 15 phút.
- Refresh token rotation + reuse detection theo IdP policy.
- Absolute session lifetime = vài giờ hoặc một ngày tùy rủi ro.
- Sign-in audit + logout/session revocation.
- Step-up authentication/MFA khi thao tác admin/xuất dữ liệu nhạy cảm.

Các giá trị này **không phải thông số mặc định Alibaba Cloud**. Khi dùng gateway OIDC cookie session, bảo vệ CSRF cho browser state-changing operations, cookies `Secure/HttpOnly/SameSite` và domain scope.

### 12.2. JWKS rotation

```mermaid
sequenceDiagram
    participant IDP as Trusted issuer
    participant G as Gateway / Resource Server
    participant C as Client
    IDP->>IDP: Generate key K2, keep K1 overlap
    IDP->>G: Publish JWKS K1 + K2
    G->>G: Refresh trusted JWKS/cache
    IDP->>C: Issue short-lived JWT kid=K2
    C->>G: Bearer JWT kid=K2
    G->>G: Verify with K2, iss/aud/exp
    G-->>C: Valid API result
    IDP->>IDP: Retire K1 after max token TTL + skew
```

Không dùng một JWKS URL do người dùng cung cấp từ `jku` header để fetch tùy ý: dễ gây SSRF/key substitution. Chỉ tải từ **trust-configured issuer**; validate TLS và cache bounded. Nếu K1 bị compromise, revoke ngay có thể làm hàng loạt JWT cũ vô hiệu; cần incident communication và reauthentication plan.

### 12.3. Logout không có nghĩa JWT vô hiệu ngay

Đối với browser OIDC, logout có thể xóa cookie gateway nhưng API access token đã phát có thể còn hiệu lực ở nơi khác đến `exp`. Dùng policy revocation, denylist, introspection hoặc token version cho use case rủi ro cao. Một payment/admin operation có thể cần tra lại authoritative entitlement dù token chữ ký vẫn valid.

## 13. Rate limiting khác quota theo kỳ và khác concurrency

| Kiểu giới hạn | Ngân sách | Ví dụ | Thường kiểm ở đâu |
|---|---|---|---|
| **Route QPS/RPS** | Requests/giây theo route | `GET /courses` 600 QPS toàn gateway | Gateway traffic control |
| **Per-consumer QPS** | Requests/giây theo identity | Partner A 20 QPS, B 100 QPS | Consumer-aware plugin/counter |
| **Per-user/per-tenant QPS** | Requests/giây theo verified user/tenant | Tenant t-13 50 QPS | Trusted identity → limiter |
| **IP-based limit** | Requests/giây theo source IP | Anonymous search 10 QPS/IP | WAF/gateway (IP proxy trust đúng) |
| **Concurrency** | In-flight requests đồng thời | Tối đa 80 report queries | Gateway concurrency + backend bulkhead |
| **Quota theo ngày/tháng** | Total requests/credits trong billing period | Partner A 100.000 requests/tháng | Durable quota service/AI gateway features riêng |
| **Spend/cost quota** | USD/credits hoặc tokens | AI model calls 5M tokens/tháng | **AI Gateway FinOps**, application metering |
| **Downstream safety cap** | DB pool, OSS TPS, CPU | RDS chỉ chịu 150 writes/s | App queue/bulkhead/admission control |

**Throttling bảo vệ tốc độ tức thời; quota bảo vệ tổng mức sử dụng theo chu kỳ; concurrency bảo vệ số operations đang chạy.** Một khách hàng có quota 10 triệu requests/tháng vẫn có thể gửi 500.000 requests trong 1 giây, đủ làm hệ thống sập nếu không có QPS/concurrency limits.

### 13.1. Ví dụ so sánh hai request patterns

- Client A dùng 100 requests đều trong 1 phút.
- Client B dùng 100 requests trong 50 mili-giây, rồi nghỉ 59,95 giây.

Cả hai có **100 requests/phút**, nhưng B gây burst rất lớn. Quota phút giống nhau không bảo vệ backend khỏi B, cần token bucket/leaky bucket/concurrency.

### 13.2. Chiều traffic và chiều billing

Một request bị `401` có nên trừ quota? Một request `500` có nên refund? Một bulk `POST /batch` xử lý 1.000 objects tính 1 request hay 1.000 units? Không có đáp án tự động: cần **hợp đồng metering**.

Khuyến nghị mô tả chính xác:

- Rate-limit requests trước khi vào backend, có thể tính cả invalid/bot requests vào IP quota.
- Billing quota theo **accepted business operations** hoặc **cost units** tùy product contract.
- Với cost-heavy/report/AI, chỉ đếm requests là chưa đủ; giới hạn scanned bytes, rows, tokens hoặc compute credits.
- Idempotent retries không được bị trừ tiền hai lần nếu hợp đồng yêu cầu exactly-once billing.

## 14. Cloud-native API Gateway traffic throttling: QPS, concurrency, circuit breaking

Tài liệu Cloud-native API Gateway **06/2026** mô tả route policy gồm:

1. **Traffic Control:** giới hạn tổng QPS; trả `429` mặc định hoặc fallback response/redirect theo cấu hình.
2. **Concurrency Control:** giới hạn **số requests đang được xử lý**; mặc định cũng có thể trả `429`.
3. **Circuit Breaking:** phát hiện slow call ratio/exception ratio trong statistical window, từ chối tạm thời rồi probe hồi phục để bảo vệ backend.

Nguồn: [Configure throttling policies](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-throttling-policy).

### 14.1. Bẫy per-node thresholds

Theo chính tài liệu này, gateway-level throttling threshold được phân chia cho node bằng:

```text
perNodeThreshold = ceil(gatewayLevelQps / numberOfNodes)

Ví dụ:
gatewayLevelQps = 1001
numberOfNodes = 2

perNodeThreshold = ceil(1001/2) = 501
Hai nodes có thể nhận 501 + 501 = 1002 trong cửa sổ.
```

Đây là **cơ chế phân bổ threshold** được docs công bố, **không phải cam kết global exact cap**. Vì rounding, autoscale, rolling windows và local counters, số requests thực tế ở ranh giới có thể khác kỳ vọng. Khi SLA/contract cần **hard aggregate limit** trên nhiều nodes/regions, cân nhắc distributed limiter (Redis/Tair/atomic store) hoặc quota service có đồng bộ, và thiết kế failure mode rõ.

### 14.2. Concurrency guard không phải rate limit

Nếu trung bình một request backend mất 200 ms và hệ thống nhận 300 QPS, số in-flight kỳ vọng khoảng:

```text
L = λ × W  (Little's Law trong điều kiện ổn định)
  = 300 requests/s × 0.2 s
  ≈ 60 concurrent requests
```

Khi p95 tăng lên 2 giây do RDS chậm, lượng in-flight có thể tăng mạnh dù incoming QPS không đổi. Vì vậy **QPS threshold và concurrency threshold bổ sung nhau**. Không dùng công thức 60 như capacity guarantee: cần kiểm peak burst, p95/p99, queue, retries, pool overhead.

### 14.3. Circuit breaker không thay quota

Circuit breaker mở khi upstream **không khỏe**, còn quota có thể từ chối một client dù upstream đang khỏe. Khi circuit breaker mở, gateway có thể trả 429/503/fallback theo policy; không gọi mọi 429 là abuse nếu nó xuất phát từ concurrency/circuit rules. Đặt dashboard theo **throttle_reason**, source gateway/upstream, route và consumer.

## 15. Per-consumer limit bằng key-rate-limit và rủi ro giả mạo header

Cloud-native API Gateway có plugin **key-rate-limit** hỗ trợ match một key từ HTTP **header** hoặc **URL parameter**, với ngưỡng `query_per_second/minute/hour/day` theo từng key.

Ví dụ cú pháp plugin được tài liệu mô tả:

```yaml
limit_by_header: x-ca-key
limit_keys:
  - key: partner-a-key-identifier
    query_per_second: 20
  - key: partner-b-key-identifier
    query_per_hour: 1000
```

**Chỉ dùng example identifier giả**, không đặt actual secrets trong chính sách hoặc log. Trong production, cần xác định plugin lấy `x-ca-key` từ client credential raw hay từ trusted normalized identity và có hợp đồng bảo mật phù hợp. Nếu limiter tính theo **header do client tự chọn**, attacker có thể đổi header để né quota. Gateway/authentication layer phải bind request vào consumer đã được xác thực, hoặc overwrite header bằng trusted identity trước limiter.

Nguồn: [Key-rate-limit plugin (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-rate-limit-plugin).

### 15.1. Plugin-specific limits không tự đồng nghĩa distributed consistency

Một rule `query_per_day=1000` trong local/plugin counter không thể mặc định coi là **1000 requests/day globally across all nodes**. Cần xác minh **counter scope, eviction, window, failover, rate enforcement accuracy** của plugin và version. Tài liệu Cloud-native có plugin `cluster-key-rate-limit` dùng Redis để phối hợp across Higress instances; phải kiểm dependency/Redis topology và auth trước khi dựa vào đó cho hard budgets.

### 15.2. Bảng per-consumer business tiers (giả định)

| Tier | QPS/consumer | Burst tokens | Concurrency | Monthly business requests |
|---|---:|---:|---:|---:|
| Free trial | 5 | 10 | 2 | 2.000 |
| Standard partner | 50 | 100 | 20 | 150.000 |
| Enterprise | 200 | 500 | 80 | 2.000.000 |

**Các số này là thiết kế đề xuất, không phải cấu hình mặc định API Gateway.** Gateway route QPS + plugin per-consumer QPS kết hợp **quota service** để kiểm monthly requests. Backend RDS/OSS vẫn có guardrails riêng.

## 16. Đếm quota business API theo kỳ: đừng coi một counter volatile là hợp đồng thanh toán

### 16.1. Mô hình dữ liệu

Một quota cho API thông thường cần:

- `consumer_id` đã xác thực.
- `plan_id` (trial/standard/enterprise).
- `metric` (accepted requests, successful operations, created enrollments, bytes, report credits).
- `period_id` (ví dụ `2026-11` theo timezone đã định).
- `limit`, `used`, `reserved` và `updated_at`.
- `request_id/idempotency_key` để chống double charge.
- `policy_version`/`effective_at` cho thay đổi plan giữa chu kỳ.

```mermaid
flowchart TD
    REQ["Verified consumer + requestId"] --> AUTH{"AuthN + AuthZ passed?"}
    AUTH -->|"No"| DENY["401/403 - no business quota charge"]
    AUTH -->|"Yes"| RATE{"QPS/concurrency allowed?"}
    RATE -->|"No"| TOO["429 with retry guidance"]
    RATE -->|"Yes"| Q{"Quota reserve atomically?"}
    Q -->|"No"| EX["Quota exhausted response"]
    Q -->|"Yes"| APP["Execute business operation\nidempotently"]
    APP --> RESULT{"Success/Failure/Unknown"}
    RESULT -->|"Success"| COMMIT["Commit metering record + result"]
    RESULT -->|"Failure"| REFUND["Apply contract refund/release policy"]
    RESULT -->|"Unknown"| REC["Reconcile with requestId\nno double debit"]
```

Sơ đồ là **một thiết kế tham khảo**, không phải built-in feature Cloud-native Gateway cho mọi business request. Rate limiting nên ở gateway, còn quota billing có thể cần một **durable metering service** và database transaction.

### 16.2. Tính atomic across Pods

Nếu hai Pods cùng đọc `used=999` và limit=1000, rồi mỗi Pod kiểm “còn 1” và tăng `used`, cả hai có thể được chấp nhận ⇒ over quota.

Cách giảm race:

- Atomic DB conditional update/row lock với unique per requestId trong transaction.
- Redis/Tair atomic Lua/INCR với TTL cho fast path, nhưng **không làm nguồn duy nhất của billing ledger** nếu failover/eviction có thể làm mất counts.
- Distributed ledger/quota service duy trì reservation/capture/refund.
- Định nghĩa tolerance nếu muốn eventual consistency thay hard cap (ví dụ cho phép vài requests vượt tại node partition).
- Xử lý period reset đúng timezone, DST và cycle boundaries, không lệ thuộc clock local từng Pod.

### 16.3. MySQL pseudo-SQL cho conditional quota reserve

```sql
-- SQL mô tả ý tưởng, phải kết hợp idempotency table + transaction.
UPDATE api_quota_usage
SET reserved = reserved + 1
WHERE consumer_id = ?
  AND period_id = ?
  AND metric = 'accepted_request'
  AND used + reserved < quota_limit;

-- Kiểm rows_affected = 1 trước khi bắt đầu business side effect.
-- Không chạy riêng lẻ ngoài transaction có idempotency/dedupe.
```

**Lưu ý:** update một row duy nhất đúng atomic ở DB transactional nhưng nếu `requestId` bị retry, không có unique reservation row thì vẫn có thể reserve hai lần. Hợp đồng tính phí phải xác định 4xx/5xx/refund và xử lý unknown outcome.

## 17. AI Gateway consumer quota khác Cloud-native REST API quota

Alibaba Cloud **AI Gateway** có FinOps consumer quotas **Token** hoặc **Credits**, giới hạn theo chu kỳ **ngày/tuần/tháng hoặc custom days**. Tài liệu cập nhật **20/10/2026** yêu cầu:

- Engine **≥2.1.21**.
- Không phải **Serverless (Legacy)**.
- Consumer đã được tạo.
- SLS đã bật để xem usage statistics.
- Quota consumer/token/credit và rule conflict tuân theo scope/config cụ thể.

Trong docs, **quota** quản lý **tổng token/credits theo cycle**; **throttling** quản lý QPS/concurrency tức thời. **Đây là chức năng của AI Gateway FinOps**, không mặc định áp nguyên quota UI cho Cloud-native API Gateway REST API.

Nguồn: [Manage consumer quotas — AI Gateway (10/2026)](https://www.alibabacloud.com/help/en/api-gateway/consumer-quotas-management), [AI Gateway throttling](https://www.alibabacloud.com/help/en/api-gateway/ai-gateway/user-guide/current-limiting).

### 17.1. Khi nào quota theo tokens/credits có ích?

Một API Spring AI chat endpoint có chi phí LLM khác biệt theo model/input/output tokens:

- Client A gọi 10 requests × 100 tokens.
- Client B gọi 10 requests × 100.000 tokens.

**Cùng số requests, chi phí rất khác**. Với model API cần budget theo tokens/credits và concurrency, nhưng với CRUD business API, quota theo `enrollments.create`/`reports.run` hoặc requests có thể phù hợp. Không gửi payload LLM nhạy cảm vào logs/quota counter và không giả định metadata tokens có sẵn ở mọi custom endpoint.

## 18. Rate limit algorithms: chọn theo burst và độ chính xác

### 18.1. Fixed window

Counter theo cửa sổ cố định 1 giây:

```text
key = rate:consumerA:2026-11-29T05:00:01Z
count += 1
deny if count > limit
```

Đơn giản/rẻ, nhưng có **boundary burst**: 100 requests cuối giây trước + 100 requests đầu giây sau được chấp nhận dù chỉ cách vài milliseconds.

### 18.2. Sliding window

Đếm events/requests trong **60 giây cuối** thay vì phút lịch. Accurate hơn cho moving interval nhưng cần thêm memory/CPU hoặc approximation, ảnh hưởng Redis high-cardinality. Nếu dùng sliding log per user, phải TTL/limit data structure và chi phí.

### 18.3. Token bucket

```text
bucket capacity B
refill rate r tokens/second

on request at time now:
   tokens = min(B, tokens + r * (now-lastRefill))
   if tokens >= cost:
       tokens -= cost
       allow
   else:
       deny or queue with bounded deadline
   lastRefill = now
```

Cho phép burst tối đa `B`, đồng thời average refill ≤`r`. Ví dụ plan 10 tokens/s, bucket 20 tokens có thể chấp nhận burst 20 requests khi bucket đầy. Nếu request chi phí không đều (report scan 10 GiB vs GET cheap), mỗi request có thể tiêu thụ nhiều tokens theo cost policy.

### 18.4. Leaky bucket và concurrency semaphore

- **Leaky bucket:** xử lý/đưa ra ở tốc độ tương đối đều, có queue bounded; phù hợp smoothing nhưng thêm latency.
- **Concurrency semaphore:** giữ tối đa N in-flight operations; release khi kết thúc/timeout. Nếu quên release, queue có thể bị khóa.
- **Distributed token bucket:** atomic clock/counter trên Redis/Tair hoặc gateway plugin có consistency đảm bảo; tránh mỗi Pod có bucket độc lập làm tổng quota nhân số Pods.
- **Local limiter:** latency thấp, dễ vận hành nhưng dễ oversubscribe khi autoscale.
- **Hierarchical limiter:** global cap → tenant cap → consumer cap → route cap → backend resource limit.

Không có thuật toán nào tự ngăn token theft/BOLA; limiter chỉ là một lớp resource protection.

## 19. Thiết kế quota có timezone, reset và usage transparency

### 19.1. Chu kỳ quota

| Plan | Ví dụ kỳ | Deadline/reset | Vấn đề phải giải quyết |
|---|---|---|---|
| Trial | 2.000 requests/7 ngày | Tính từ activation timestamp | Trial reuse/new account abuse |
| Partner daily | 10.000 calls/ngày | Theo timezone contract | Timezone/DST/cycle boundary |
| Monthly | 100.000 accepted requests | Lịch tháng, timezone đã chọn | Tháng 28–31 ngày, plan change giữa kỳ |
| Annual credits | 1.000.000 credits/năm | Renewal date | Carry-over/refund and cancellation |
| AI model token | 5M input/output tokens/tháng | AI Gateway FinOps support | Token metering/cost model/version |

**Một request đúng lúc 00:00** phải được tính vào **đúng một kỳ**, không bị double counted khi retry trên hai Pods. Lưu `period_start`/`period_end` trong UTC với timezone business contract, duy trì ledger/idempotency.

### 19.2. Headers và body quota response

Có thể định nghĩa API contract riêng:

```json
{
  "error": "quota_exceeded",
  "message": "Monthly API request allocation exhausted",
  "consumer": "partner-a",
  "metric": "accepted_request",
  "limit": 100000,
  "remaining": 0,
  "periodEnd": "2026-12-01T00:00:00+07:00",
  "requestId": "req-0031"
}
```

**Không tự khẳng định Cloud-native Gateway trả JSON/headers như trên theo mặc định**; đây là **schema minh họa do ứng dụng thiết kế**. Thông tin `remaining` chỉ tính sau khi đã xác thực consumer đúng, tránh lộ usage của tenant khác. Nếu có `Retry-After`/RateLimit headers, đặt theo response contract và bộ đếm thực tế; đừng quảng cáo một reset time mà hệ chưa enforce đúng.

### 19.3. Khi plan thay đổi giữa kỳ

Nếu partner mua thêm 50.000 credits giữa tháng:
- Cập nhật limit có audit, effective_at, owner/approval.
- Không reset used về 0 nếu contract là add-on.
- Nếu downgrade, xác định có hiệu lực ngay hay kỳ sau.
- Dedupe payment/order event tránh cộng credits hai lần.
- Khi quota service outage, quyết định fail-closed vs emergency budget theo mức rủi ro.

## 20. Kết hợp policy: AuthN trước AuthZ, rồi limit theo principal

Thứ tự **logic mong muốn** với protected partner API:

```mermaid
flowchart TD
    REQUEST["HTTPS request"] --> WAF["WAF / edge filtering\nIP + bot rules"]
    WAF --> AUTHN{"Verify token/key/signature?"}
    AUTHN -->|"No"| X401["401"]
    AUTHN -->|"Yes"| AUTHZ{"Consumer route grant + scopes?"}
    AUTHZ -->|"No"| X403["403"]
    AUTHZ -->|"Yes"| R{"Per-consumer + global rate limit?"}
    R -->|"No"| X429["429"]
    R -->|"Yes"| Q{"Business monthly quota?"}
    Q -->|"No"| QERR["Quota exhausted contract response"]
    Q -->|"Yes"| APP["Backend resource authorization\n+ transactional logic"]
    APP --> DB["RDS / OSS / events"]
```

**Đây là logic kiến trúc, không phải cam kết thứ tự chạy của mọi plugin Gateway.** Trong thực tế, WAF/global IP rate limiting có thể chạy **trước** authentication để giảm DDoS, còn per-consumer limiter cần identity đã xác thực. Phải test plugin order, headers và failure paths theo product/Edition.

### 20.1. Tránh double authorization lỗi

- Gateway check partner `courses.read`; backend check owner/tenant và có thể lại validate JWT.
- Backend không tin `X-Principal` đến từ Internet. Gateway phải xóa/ghi đè headers nhạy cảm và backend chỉ chấp nhận trusted gateway network/mTLS.
- Nếu backend kiểm cùng JWT, share issuer/audience/policy config được quản lý theo version, tránh “gateway allow nhưng app deny” khi rollout.
- Có intentional deny ở cả hai lớp tốt hơn bypass; monitor mismatch rates và reconcile policy.
- Nếu gateway policy lỗi hoặc JWKS unreachable, không tự chuyển tất cả APIs sang anonymous.

### 20.2. Route public vẫn có chống abuse

`/v1/courses/public` có thể anonymous nhưng cần WAF, per-IP/risk limits, cache, pagination size, max search complexity và global capacity guard. “Public” chỉ nghĩa không cần đăng nhập; **không** có nghĩa unlimited QPS hoặc không cần schema validation.

## 21. Spring Boot 3: OAuth2 Resource Server bảo vệ API bên trong

**Vai trò:** Cloud-native API Gateway chặn sớm request sai credentials/route, còn Spring Boot kiểm lại scope, audience và business authorization. Điều này làm giảm rủi ro khi có route sai hoặc backend bị gọi bypass gateway.

### 21.1. Cấu hình Resource Server

Dự án dùng `spring-boot-starter-web`, `spring-boot-starter-security`, `spring-boot-starter-oauth2-resource-server`, `spring-boot-starter-validation` cùng JDBC/RDS driver phù hợp (lấy version từ Spring Boot BOM).

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: ${LMS_ISSUER_URI}
          jwk-set-uri: ${LMS_JWKS_URI}
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_APP_USERNAME}
    password: ${DB_APP_PASSWORD}
    hikari:
      maximum-pool-size: 12

management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
```

- `issuer-uri` và `jwk-set-uri` là **trusted configuration**, không phải URL nhận từ JWT header. Có thể chỉ cấu hình issuer URI để library discover JWKS qua OIDC metadata khi thích hợp.
- Audience validation **phải bổ sung** theo resource identifier, không mặc định issuer validation là đủ.
- Không commit DB password/private key hay logs token; dùng secret manager/runtime env và RAM role để truy cập dịch vụ cloud đúng nhu cầu.
- `prometheus`/metrics endpoint không nên public không auth; chỉ monitor network/role được phép.

### 21.2. Route-level scope enforcement

```java
// Skeleton Spring Security 6 / Spring Boot 3; cần imports.
@Configuration
@EnableMethodSecurity
public class ApiSecurityConfig {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        http
            // CHỈ stateless Bearer API mới cân nhắc disable CSRF.
            .csrf(AbstractHttpConfigurer::disable)
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/actuator/health").permitAll()
                .requestMatchers(HttpMethod.GET, "/v1/courses/public")
                    .permitAll()
                .requestMatchers(HttpMethod.GET, "/v1/courses/**")
                    .hasAuthority("SCOPE_courses.read")
                .requestMatchers(HttpMethod.POST, "/v1/enrollments")
                    .hasAuthority("SCOPE_enrollments.create")
                .requestMatchers("/v1/admin/**")
                    .hasAuthority("SCOPE_admin.manage")
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth
                .jwt(Customizer.withDefaults()));
        return http.build();
    }
}
```

Spring Security mặc định có thể ánh xạ JWT `scope/scp` thành `SCOPE_*` authorities; nếu IdP custom claims, phải cấu hình `JwtAuthenticationConverter` riêng. Backend phải **kiểm scope và tenant/object**, không chỉ bearer token hợp lệ.

**CSRF:** mẫu disable CSRF chỉ áp dụng cho API stateless không dựa vào browser cookies. Với gateway OIDC browser session/cookie, vẫn cần CSRF protection, SameSite/Secure và origin restrictions. Không copy `disable()` sang session app.

### 21.3. Kiểm JWT audience rõ ràng

```java
// Pseudocode cấu trúc của Spring Security 6, chưa gồm imports/beans.
OAuth2TokenValidator<Jwt> audienceValidator = jwt ->
    jwt.getAudience().contains("lms-course-api")
        ? OAuth2TokenValidatorResult.success()
        : OAuth2TokenValidatorResult.failure(
              new OAuth2Error("invalid_token", "Invalid audience", null));

NimbusJwtDecoder decoder =
    NimbusJwtDecoder.withJwkSetUri(trustedJwksUri).build();
decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
    JwtValidators.createDefaultWithIssuer(trustedIssuer),
    audienceValidator));
// Register this decoder as @Bean JwtDecoder in a real application.
```

Chọn algorithms allowlist, từ chối `alg=none`, kiểm `iss/aud/exp/nbf/kid`, clock skew, trusted JWKS TLS và key rotation. Token được phát cho một API **không dùng để truy cập API khác** chỉ vì issuer giống nhau.

## 22. Authorization theo tenant và object: tránh BOLA/IDOR

### 22.1. Route đúng không có nghĩa object đúng

```java
// VÍ DỤ KHÔNG AN TOÀN: chỉ check role tại route, không check ownership.
@GetMapping("/v1/students/{studentId}/progress")
public ProgressView get(@PathVariable String studentId) {
    return repository.findByStudentId(studentId);
}
```

Một học viên A có scope `progress.read` có thể thay URL thành ID học viên B. Gateway consumer grant chỉ biết route/operation, không biết ownership quan hệ ở RDS.

### 22.2. Mẫu kiểm tenant/ownership tốt hơn

```java
// SKELETON: cần imports, DTO, repository/policy implementation.
@GetMapping("/v1/students/{studentId}/progress")
public ProgressView get(
        @PathVariable String studentId,
        JwtAuthenticationToken authentication) {
    Jwt jwt = authentication.getToken(); // already verified by Resource Server
    String tenantId = jwt.getClaimAsString("tenant_id");
    String callerStudentId = jwt.getClaimAsString("student_id");
    if (tenantId == null || callerStudentId == null) {
        throw new AccessDeniedException("Missing identity");
    }
    boolean self = studentId.equals(callerStudentId);
    boolean instructorCanRead = membershipPolicy.canReadStudent(
        jwt.getSubject(), tenantId, studentId); // authoritative DB membership

    if (!self && !instructorCanRead) {
        throw new AccessDeniedException("Object not authorized");
    }
    return repository.findByTenantIdAndStudentId(tenantId, studentId)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
}
```

**Không tin** `tenant_id` từ query string/header do client tự gửi. JWT claim phải từ issuer đã xác minh, còn những quan hệ thay đổi thường xuyên như “giảng viên còn quản lý lớp này?” phải đọc nguồn authoritative hoặc cache có invalidation. Với batch API, kiểm từng row/action.

### 22.3. Truy vấn SQL có scope

```sql
-- Sai vì thiếu tenant + business authorization:
SELECT completed_lessons FROM course_progress WHERE student_id = ?;

-- Tốt hơn, sau khi app xác nhận principal được phép đọc:
SELECT completed_lessons
FROM course_progress
WHERE tenant_id = ?
  AND student_id = ?
  AND course_id = ?;
```

Nếu trả 404 để che việc object tồn tại mà user không được phép, phải giữ policy nhất quán và không để latency/error differences tiết lộ dữ liệu nhạy cảm.

## 23. Quota business API trong Spring Boot/RDS: reservation và dedupe

### 23.1. Mô hình

API `POST /v1/enrollments` với quota 1.000 accepted operations/tháng có thể theo luồng:

```text
1. Verify JWT / API consumer, scopes và tenant.
2. Parse/validate Idempotency-Key, scope theo consumer.
3. Nếu requestId đã xử lý, trả kết quả cũ và KHÔNG trừ thêm quota.
4. Atomically reserve một quota unit trong kỳ hiện tại.
5. Run RDS enrollment transaction, validate business invariants.
6. Capture hoặc release quota theo kết quả và hợp đồng.
7. Nếu timeout/unknown outcome: reconcile requestId và business result.
8. Audit và expose remaining quota, không lộ thông tin tenant khác.
```

Tách quota ledger và enrollment business DB ở hai nơi có thể tạo **distributed transaction problem**; cần transaction trong cùng DB, outbox/reservation saga hoặc reconciliation. Không hứa hard exactly-once billing nếu kiến trúc chỉ có Redis volatile counter.

### 23.2. Schema MySQL lab

```sql
-- InnoDB LAB only, chưa bao gồm đầy đủ business transactions.
CREATE TABLE api_quota_usage (
    consumer_id VARCHAR(64) NOT NULL,
    period_id VARCHAR(32) NOT NULL,
    metric VARCHAR(64) NOT NULL,
    quota_limit BIGINT NOT NULL,
    used BIGINT NOT NULL DEFAULT 0,
    reserved BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_id, period_id, metric)
) ENGINE=InnoDB;

CREATE TABLE api_quota_request (
    consumer_id VARCHAR(64) NOT NULL,
    request_id VARCHAR(128) NOT NULL,
    period_id VARCHAR(32) NOT NULL,
    metric VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    units BIGINT NOT NULL,
    PRIMARY KEY (consumer_id, request_id)
) ENGINE=InnoDB;
```

`consumer_id` đến từ trusted identity, `period_id` từ clock/contract timezone ở server, không nhận tùy ý từ client. Atomic conditional `UPDATE` của mục 16 cần đi với transaction/unique requestId. Unknown outcome phải query durable status trước khi retry để tránh double charge.

### 23.3. Chính sách trừ/hoàn trả

| Kịch bản | Ví dụ xử lý theo hợp đồng |
|---|---|
| Không có token / bị 403 trước business | Không trừ business operation quota |
| Vượt QPS gateway | 429; thường không trừ accepted business quota |
| DB COMMIT thành công, client timeout | Operation đã xảy ra; retry cùng idempotency key trả kết quả cũ |
| DB rollback trước business effect | Release reservation/refund nếu policy |
| Batch một phần thành công | Meter theo accepted items/attempts theo hợp đồng đã công bố |
| Quota store outage | Fail closed hoặc cấp emergency credits có giới hạn và audit |
| Đổi plan giữa kỳ | Add-on/effective_at/approval, không reset sai `used` |

**Đừng tạo response “quota remaining=0” trước khi biết quota transaction đã commit**; với quota đồng thời, client có thể nhìn số cũ nếu API chỉ đọc cache eventual.

## 24. WAF, mTLS, IP controls, CORS và CSRF: các lớp không thay thế nhau

### 24.1. WAF 3.0

Cloud-native API Gateway tích hợp **WAF 3.0** ở cấp instance/route. Theo docs 06/2026, bật WAF có thể **restart gateway instance**, và WAF có **billing riêng** dù integration không thu phí riêng. WAF giúp chống SQL injection, XSS, bot/HTTP flood, **không kiểm user A có được xem tiến độ B**.

Nguồn: [Cloud-native API Gateway WAF](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-web-application-firewall).

### 24.2. IP allowlist

IP rule hữu ích với đối tác B2B có static egress CIDR, nhưng:
- Nhiều người dùng chung NAT, VPN/proxy thay source IP.
- Header `X-Forwarded-For` có thể bị client tự giả nếu proxy không strip/normalize.
- “Đến từ IP cho phép” không chứng minh consumer identity hoặc resource permission.
- Không mở public instance/`0.0.0.0/0` chỉ vì cấu hình VPC/whitelist chưa đúng.

### 24.3. CORS và browser security

CORS quyết định JavaScript origin nào được **trình duyệt** cho đọc response; curl/service-to-service không bị ràng buộc. Không cấu hình `Access-Control-Allow-Origin: *` cùng credentials; dùng allowlist origin cụ thể. `OPTIONS` preflight cần handling riêng, nhưng real `POST/GET` vẫn phải auth/limit.

Nếu dùng cookie session, **CSRF token/SameSite** là cần thiết với state-changing routes. Với Bearer token từ JS, chú ý XSS/token theft và Content Security Policy. HSTS không thay TLS verification, CORS không thay authorization.

### 24.4. HTTP headers phải thuộc trusted boundary

Gateway nên xóa/ghi đè những header như `X-User-Id`, `X-Tenant-Id`, `X-Consumer-Id` khi chúng biểu thị danh tính. Backend chỉ tin header sau **authenticated internal hop** (VPC/mTLS/network policy) hoặc kiểm lại JWT. Nếu reverse proxy thứ hai nối vào, review chính xác chain of trust.

## 25. API contract, OpenAPI và policy rollout

### 25.1. Mỗi operation cần nêu rõ bảo mật

Một API contract hữu ích gồm method/path, request/response schema, security schemes, scopes, tenant/object rule, allowed payload/query complexity, quota/QPS/burst, error 401/403/429/503, idempotency/retries, versioning, owner và data classification.

### 25.2. OpenAPI 3 minh họa

```yaml
openapi: 3.0.3
info:
  title: LMS Course API
  version: 1.0.0
servers:
  - url: https://api.example.invalid
components:
  securitySchemes:
    LMSBearer:
      type: http
      scheme: bearer
      bearerFormat: JWT
paths:
  /v1/courses:
    get:
      security:
        - LMSBearer: []
      responses:
        "200":
          description: Authorized course list
        "401":
          description: Missing or invalid access token
        "403":
          description: Forbidden
        "429":
          description: Too many requests
```

**Spec mô tả contract, không tự enforce policy ở gateway** nếu không có IaC/console deployment mapping. OAuth scopes/audience/issuer cần tài liệu chi tiết hơn HTTP Bearer scheme trên, và API có GET public phải khai báo `security: []` phù hợp, không chỉ “mở” ở UI ngẫu nhiên.

### 25.3. Quy trình triển khai policy

1. Version-control route/policy definitions, **không commit secrets**.
2. Security review diff: route public/private, scopes, grants, whitelist, quota.
3. Deploy staging instance với synthetic issuer/consumers; test deny cases.
4. Cẩn thận API version/operation mapping và republish policy theo API type.
5. Canary theo consumer/route/instance, đo 401/403/429/5xx và backend latency.
6. Roll back có lộ trình được phê duyệt, không “tắt auth toàn bộ” để sửa sự cố.
7. Audit những thay đổi grant/revoke, billing quotas và policy versions.
8. Khi thêm operation mới, **default deny**, không thừa kế allow-all.

## 26. Lab A — Global Authentication B2C trên Cloud-native API Gateway

**Mục tiêu:** phân biệt public route và protected route, kiểm JWT/OIDC/cookie và object-level authorization, không dùng user thật.

### 26.1. Điều kiện

- Cloud-native API Gateway lab đúng Region/Edition, account được phép tạo instance/route/policy.
- Mock Spring Boot trên ECS/ACK/Function Compute, chỉ chứa dữ liệu học viên giả.
- Test issuer/JWKS riêng có TLS, token ký bằng key lab; không sử dụng private key production.
- HTTPS domain lab, private gateway→backend path, VPC/allowlist phù hợp.
- SLS/CloudMonitor sampling/retention và budget; có kế hoạch cleanup toàn bộ.

### 26.2. Thao tác

1. Tạo HTTP/REST API test với `GET /v1/courses/public` và `GET /v1/students/{id}/progress`.
2. Trong **Instance → Security Management → Global Authentication**, chọn JWT hoặc OIDC theo use case.
3. Thiết lập issuer/JWKS/cookie/callback theo tài liệu, không tự phát token không ký.
4. Dùng **Whitelist Mode** cho chính xác các paths **được bypass authentication** như `/v1/courses/public`. Không nhầm sang “chỉ whitelist route được auth”.
5. Test anonymous GET public → 200 với dữ liệu giả.
6. Test anonymous GET progress → 401 hoặc login redirect đúng mode.
7. Token chữ ký sai/issuer sai/expired → reject.
8. Token hợp lệ student A đọc object B → backend 403/404.
9. Token audience khác → backend resource server reject.
10. Kiểm direct backend private endpoint không bị gọi từ Internet.
11. Bật access logs đã che token, ghi 401/403 và success counters.
12. Cleanup all test policies/routes/instance/credentials.

**Kết quả đạt:** xác thực tại gateway, cấp quyền cấp object tại backend, public route exception không làm mở admin routes, không có bypass direct network.

## 27. Lab B — Consumer Authentication và Consumer Authorization B2B

**Mục tiêu:** hai consumers được xác thực bằng credentials hợp lệ nhưng chỉ được gọi **những operation đã cấp quyền**.

### 27.1. Topology và permission matrix

- `GET /v1/courses`: đối tác đọc danh mục.
- `POST /v1/enrollments`: đối tác nhập đăng ký qua API.
- `GET /v1/admin/reports`: chỉ cho admin nội bộ.
- `partner-readonly-lab`: grant GET courses.
- `partner-writer-lab`: grant GET courses + POST enrollments.
- Mỗi consumer có credential riêng (API key/JWT/HMAC trong phạm vi API type hỗ trợ).

### 27.2. Thực hành trên Cloud-native API Gateway

1. Tạo REST API/operations lab đã có backend giả.
2. Trong **Consumers**, tạo hai consumers với credentials khác nhau; quản lý secrets ngoài source code.
3. Enable **Consumer Authentication** cho operation/route theo tài liệu API type.
4. **Chưa grant Consumer Authorization**, kiểm requests → **deny by default**.
5. Grant `partner-readonly-lab` GET courses, tuyệt đối không grant POST.
6. Grant `partner-writer-lab` GET và POST, không grant admin.
7. Publish/republish policy nếu console/API type yêu cầu; kiểm một thay đổi chưa republish không được tính là effective.
8. Gọi GET bằng readonly → pass.
9. Gọi POST bằng readonly → deny.
10. Gọi POST bằng writer nhưng tenant khác principal → backend deny.
11. Revoke GET của readonly → request sau revoke bị deny.
12. Rotation key một consumer và kiểm key cũ hết giá trị; xóa resources lab.

### 27.3. Những điểm phải ghi evidence

| Phép thử | Expected |
|---|---|
| AuthN enabled, no grants | Denied |
| Key/token sai | Invalid credential denied |
| Readonly consumer GET | Allowed |
| Readonly consumer POST | 403/denied |
| Writer POST tenant thuộc quyền | Allowed nếu business validation đạt |
| Writer POST tenant khác | Backend denied |
| Admin route | Không lộ cho cả hai partners |
| Key revoked | Denied sau khi policy effective |
| Consumer chưa được tạo | Denied, không tự “guest” |

Không sử dụng AccessKey/SecretKey cấp RAM cloud administrator để gọi **business API** thay cho credential của Gateway Consumer.

Nguồn: [Consumer authentication](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-consumer-authentication), [Consumer authorization](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/authorized-consumer).

## 28. Lab C — Throttling route QPS, per-consumer và concurrency

**Mục tiêu:** một consumer đúng quyền vẫn có thể nhận `429` khi dùng quá nhanh hoặc làm hết concurrency.

### 28.1. Chuẩn bị

- Cloud-native API Gateway lab, HTTP route trỏ tới một **mock backend** có thể trả chậm giả.
- Bộ tải nội bộ được phê duyệt, giới hạn cứng số requests/duration, không tấn công public/production.
- Hệ thống SLS/metrics ghi gateway 2xx/4xx/429/upstream response times.
- Hai consumer keys giả hoặc một header trusted identity được normalize phù hợp.

### 28.2. Thực hành

1. Cấu hình route Traffic Control **20 QPS** (số lab).
2. Concurrency Control **5 concurrent requests** (số lab).
3. Cấu hình key-rate-limit per-consumer `partner-readonly=5 QPS`, `partner-writer=15 QPS` nếu policy edition hỗ trợ.
4. Gửi 10 QPS đều đặn vào mock backend nhanh, đo accepted/rejected.
5. Gửi burst giới hạn tối đa 50 QPS trong không quá 20 giây, quan sát gateway 429.
6. Mock backend delay 2 giây, gửi 10 concurrent requests, kiểm concurrency rejections.
7. Với hai gateway nodes, giải thích cách `ceil(globalThreshold/nodeCount)` ảnh hưởng kết quả; không yêu cầu exact hard cap ở window boundary.
8. Cố giả mạo `X-Consumer-Id` từ client nếu đang dùng key plugin; hệ thống **không được chuyển quota sang consumer khác**.
9. Bật bounded retry/backoff trên client theo `Retry-After` nếu response contract có; không gửi retry tight loop.
10. Rollback policies, xác minh backend được giải phóng và không còn 429 bất thường.

### 28.3. Thảo luận

- Rate limit 20 QPS khác monthly quota 10.000 requests.
- Một route query mất 5 giây có thể hết concurrency dù QPS dưới ngưỡng.
- Không có authentication, header consumer do client tự gửi không đủ làm billing identity.
- Overall QPS cap giúp bảo vệ cả instance, per-consumer limit tạo fairness; backend vẫn cần DB pool guard.

## 29. Lab D — Quota theo kỳ, concurrency race và idempotency

**Mục tiêu:** quota 5 accepted enrollments/tháng, request lặp với cùng Idempotency-Key không trừ hai lần.

### 29.1. Dataset giả

- Consumer `partner-a-lab`, period `2026-11`, `quota_limit=5`.
- Database lab có hai bảng `api_quota_usage`/`api_quota_request` từ mục 23.
- Mock Spring Boot endpoint `POST /lab/enrollments` nhận business ID giả.
- Client có Idempotency-Key riêng mỗi logical operation.

### 29.2. Các bước

1. Khởi tạo used/reserved = 0.
2. Gửi 5 logical requests khác nhau (nếu thành công) → used=5.
3. Request mới thứ 6 → quota exhausted response theo contract.
4. Retry logical request đã thành công với cùng key/payload → trả kết quả cũ, used vẫn 5.
5. Retry cùng key nhưng payload khác → conflict/deny để tránh reuse key sai ý nghĩa.
6. Reset dataset, đặt used=4; gửi **hai requests đồng thời** → tối đa một request mới được accept dưới hard quota.
7. Test RDS rollback: release quota reservation đúng theo policy.
8. Test unknown outcome (client timeout nhưng DB COMMIT) và reconcile theo requestId.
9. Chuyển kỳ sang `2026-12` với test clock, kiểm không charge chồng ranh giới timezone.
10. Test thêm credits giữa kỳ, approval/effective_at, audit before/after.
11. Kiểm giới hạn QPS gateway vẫn hoạt động dù quota còn.
12. Cleanup dữ liệu và account lab.

**Không dùng Redis volatile counter làm bằng chứng tính phí duy nhất** nếu failover/eviction có thể mất usage, và không mở public quota admin endpoint cho mọi tenant.

## 30. Lab E — JWT rotation, header spoofing và regressions

**Mục tiêu:** token đúng chữ ký vẫn phải đúng ngữ cảnh, và key rotation không tạo “auth bypass”.

1. Test issuer K1/JWKS, token học viên A chỉ có `courses.read`.
2. Route GET course hợp lệ trả dữ liệu đúng tenant.
3. Token `aud=unrelated-api`, expired/`nbf` future, ký bằng key lạ hoặc `alg=none` → reject.
4. Token có `courses.read` nhưng gọi `POST /enrollments` → 403 do thiếu scope.
5. Token đúng scopes của A gọi progress học viên B → backend 403/404.
6. Publish JWKS K1+K2 từ trusted IdP và verify K2, theo overlap window.
7. Retire K1 sau max token lifetime/skew; yêu cầu reauth với token K1 còn hiệu lực không còn đúng policy.
8. Revoke user A từ RDS entitlement; sensitive endpoint deny dù JWT chưa hết hạn.
9. Gửi `X-User-Id: admin`, `X-Tenant-Id: t-other` tự điền; backend phải bỏ qua.
10. Test backend direct private endpoint không thể gọi từ internet.
11. Token/secret có dấu hiệu leak trong logs → coi fail, xóa/rotate/sanitize.
12. Review WAF false positives và CORS preflight, không “cure” bằng tắt tất cả security.

Chỉ dùng **fake credentials, dữ liệu giả, own lab instances**; không thử kỹ thuật vượt quyền trên dịch vụ người khác hay gây tải vào môi trường shared.

## 31. Quan sát AuthN, AuthZ, quotas và lỗi gateway

### 31.1. Metrics cần có

| Metric | Labels an toàn | Ý nghĩa |
|---|---|---|
| `gateway_requests_total` | route, status class | Baseline QPS/burst |
| `authn_failed_total` | missing/expired/invalid_signature/jwks | Token issues/attack |
| `authz_denied_total` | route, policy category | Unauthorized partner |
| `object_access_denied_total` | endpoint, tenant tier đã ẩn danh | BOLA/IDOR |
| `rate_limited_total` | route, policy reason | QPS/concurrency |
| `quota_exhausted_total` | plan, quota metric | Product usage |
| `quota_reserved_inflight` | plan | Stuck reservations |
| `quota_reconciliation_diff` | period, operation type | Billing correctness |
| `jwks_unknown_kid_total` | trusted issuer group | Key rotation failure |
| `oauth_login_errors_total` | reason | Callback/SSO problems |
| `gateway_upstream_p95` | route, service | Availability/performance |
| `rds_pool_pending` | app, pool | DB saturation |
| `waf_block_total` | WAF rule group | Attack or false positive |
| `security_policy_change_total` | policy type, environment | Compliance/audit |

**Không gắn token/secret/studentId/email vào Prometheus labels hay access logs**; high-cardinality metrics tăng chi phí và log raw credentials tạo lộ thông tin. Để điều tra principal cụ thể dùng audit log được kiểm quyền/retention thích hợp.

### 31.2. Cloud-native Gateway observability

Dịch vụ hỗ trợ business/resource monitoring, **SLS access logs**, Managed Service for OpenTelemetry tracing và metrics delivery. Tài liệu **09/2026** cho biết gateway không tính phí riêng cho **log delivery**, nhưng **SLS tính phí lưu/truy vấn log**; tracing ở Gateway không tính phí riêng nhưng OpenTelemetry service có billing.

Nguồn: [Observation and Analysis](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/observation-analysis/), [Enable log delivery](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-log-delivery), [Enable tracing](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-link-tracing).

### 31.3. Không gộp mọi 429 vào một nguyên nhân

Cần tách:
- Route overall QPS.
- Consumer-specific QPS.
- Concurrency limit.
- Business quota exhausted.
- WAF/risk mitigation.
- Circuit breaker do backend chậm/lỗi.

Nếu chỉ xem HTTP `429`, đội vận hành dễ tăng monthly quota trong khi **RDS connection pool đang đầy**. Ghi `policy_source`/`reason` từ gateway/backend với privacy policy.

### 31.4. SLO ví dụ để học tập

```text
GET /v1/courses p95:                  < 150 ms
POST /v1/enrollments p95:            < 400 ms
Unauthorized 2xx after deny tests:   0
Cross-tenant leak test failures:      0
Quota duplicate debits:              0
Policy rollout propagation target:   < 60 s
Gateway availability target:          99.9% monthly
RDS pending connections:             below capacity threshold
```

Các chỉ số chỉ là **đề xuất trong lab**, không phải SLA của Alibaba Cloud. Với security, “0 violations measured” không chứng minh hệ thống không có lỗ hổng; cần threat modeling, tests thường xuyên và audit.

## 32. Dự toán công suất và tổng chi phí sở hữu (TCO)

### 32.1. Mô hình TCO

```text
Monthly API security and usage TCO =
    Cloud-native API Gateway instance/compute/traffic
  + WAF 3.0 protection and security rule usage
  + SLS access logs, metrics, traces and retention
  + IdP/OIDC licensing, MFA and user directory
  + KMS/Secrets Manager / key rotation
  + Redis/Tair counters if distributed throttling is needed
  + RDS durable business quota and idempotency ledger
  + ACK/ECS/Function Compute request CPU, memory, network
  + RDS/OSS downstream IOPS, storage and service fees
  + CI/IaC deployment, audits, on-call and incident cost
```

Mỗi API call có thể đi qua WAF + gateway + app + RDS và thêm log/trace. Bật full sampling/retention trên 100% traffic có thể làm **SLS/observability cost** lớn hơn dự toán. Lấy **giá thật theo Region, SKU, instance Edition, usage** từ Alibaba Cloud Pricing/Billing, không lấy các số lab làm báo giá.

### 32.2. QPS trung bình không đủ sizing

Giả sử tổng 8.640.000 requests/ngày:

```text
Average RPS = 8,640,000 / 86,400 = 100 RPS.

Nếu peak factor = 20:
Peak RPS = 2,000 RPS.

Nếu 20% request dùng query RDS nặng:
Peak heavy requests ≈ 400 RPS before caching/limits.
```

Peak factor phải đo thực từ logs/traffic, không áp một số 20 phổ quát. Sizing cần xem **request/response bytes, TLS, signature/JWT verify cost, QPS per route, p99 backend latency, gateway nodes, WAF overhead, 429 storms, logging/tracing**.

### 32.3. Quota month vs API instance size

Một partner được 1 triệu requests/tháng có average khoảng 0,386 QPS nếu phân bố đều 30 ngày, nhưng có thể gửi cả triệu trong 5 phút nếu không có rate limiter. Throttle/capacity phải dựa trên **peak**; quota/billing phải dựa trên **total usage**. Đừng chọn gateway cluster theo monthly quota rồi mặc định an toàn.

### 32.4. Chi phí quản trị keys cũng là chi phí

JWT rotation/JWKS outages, API key leaks, WAF false-positive và policy mismatch có thể gây downtime/vi phạm. Một giải pháp ít chi phí compute nhưng thiếu audit/rollback có thể có TCO cao hơn. Ưu tiên **data minimization, automated tests, controlled rollout, incident drills**, không chỉ kích thước gateway instance.

## 33. Migration từ Traditional Gateway sang Cloud-native: kiểm lại toàn bộ quyền và quota

### 33.1. Tại sao không thể chỉ đổi DNS

Traditional Gateway có **AppCode/AppKey/AppSecret**, API groups, API authorization và throttling plugins. Cloud-native Gateway dùng **Consumer/Consumer Authorization**, HTTP/REST API/Operation và policies/plugins khác. Migration tool/manual migration cần **map lại identity và grants**, không tin behavior tự tương đương.

Theo tài liệu Alibaba **08/2026**, migration tool có thể copy instance configuration, custom domains, Apps/API groups/APIs trong phạm vi hỗ trợ, **không tự chuyển live traffic**; cutover DNS/traffic phải làm sau validation.

Nguồn: [Traditional → Cloud-native manual migration](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-existing-api-gateway-instances-to-cloud-native-api-gateway), [Migration tool scope](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-to-cloud-native-api-gateway-tool-migration).

### 33.2. Checklist đối chiếu trước canary

1. Inventory tất cả Traditional API groups, APIs, Apps, authorizations và secrets.
2. Map **API Group → Cloud-native API**, **API → Operation** theo docs.
3. Map App/AppKey/AppCode/HMAC/JWT semantics thành Consumers/auth config mới.
4. Kiểm app-grant scope theo route/operation/instance và stage.
5. Kiểm Global Authentication exceptions và protected domains.
6. Kiểm API path rewrites/versioning, mTLS/TLS, backend private routing.
7. Kiểm throttling quotas, per-app/per-user rules, distributed vs node-local counters.
8. Kiểm WAF/real-IP trust chain, SLS logs/metrics và tracing.
9. Re-verify OIDC/JWT issuer/audience, client IDs, key rotation policy.
10. Dùng negative test suite để phát hiện “API public ngoài ý muốn” trước DNS cutover.
11. Canary 1–5% traffic/approved consumers (ví dụ), theo dõi 401/403/429, latency, cost.
12. Chỉ chuyển DNS khi route, app ownership, permissions và traffic quotas tương đương/đã chấp thuận.
13. Giữ rollback TTL và source instance cho tới khi traffic cũ đã drain và logs hết DNS cache.
14. Đóng kế hoạch trước **21/09/2027** thay vì chờ ngày dừng chính thức.

### 33.3. Bẫy khi migrate throttling

Ở Traditional, throttling plugin có thể giới hạn API/App/user/custom parameters và thứ tự binding ảnh hưởng hiệu lực. Cloud-native route throttling và key-rate-limit có cách cấu hình khác; phải mô tả **contract** trước (consumer A ≤20 QPS, tenant B ≤100 QPS, overall≤500, billing quota tháng...) rồi mới implement. Không copy số `20` mà không hiểu *scope/time window/node consistency*.

Nguồn: [Traditional Gateway throttling plugin (08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/throttling-2).

## 34. Runbook sự cố xác thực, phân quyền và quota

### 34.1. Lỗi 401 tăng đột biến

1. So sánh thời điểm tăng với IdP JWKS rotation, token expiry, gateway policy deploy.
2. Phân biệt `missing`, `expired`, `invalid_signature`, `unknown_kid`, `invalid_issuer/audience`.
3. Kiểm clock synchronization và small accepted skew.
4. Kiểm issuer JWKS endpoint TLS/DNS/availability và cache TTL.
5. Nếu key mới chưa vào trusted set, restore JWKS overlap/refresh; **không bật skip signature**.
6. Nếu consumer key compromised, revoke/rotate có kiểm soát, không chờ token hết hạn.
7. Xác minh 401 từ gateway hay backend, đối chiếu tracing/requestId.
8. Ghi incident owner, số users/consumers ảnh hưởng và playbook reauthentication.

### 34.2. Lỗi 403 tăng sau deploy

1. Kiểm Consumer Authentication có bật nhưng grants chưa tạo/republish.
2. Kiểm Global whitelist/blacklist direction, route/domain matching.
3. Kiểm source identity claims và scope mapping converter.
4. Kiểm tenant membership/ownership ở RDS, không tự cấp `admin` để bypass.
5. Kiểm route mới bị default deny có đúng kế hoạch hay không.
6. Canary rollback policy thay vì tắt toàn bộ AuthZ.
7. So sánh gateway 403 vs application 403 vs WAF 403; mỗi loại có owner khác.
8. Audit policy changes, xác nhận không có truy cập trái phép trong khoảng lỗi.

### 34.3. Lỗi 429 hoặc quota exhausted tăng

1. Xác định route/global/consumer/concurrency/business quota/AI tokens nào chặn request.
2. Kiểm measured QPS, burst, active requests, p99 latency, node count, per-node rounding.
3. Kiểm consumer identity có bị spoof header, sai key mapping hoặc plan change.
4. Kiểm quota usage/reservations/ledger: có double charge khi retries không?
5. Kiểm RDS/OSS headroom. Không nâng limit chỉ để “hết 429” nếu backend đã cạn capacity.
6. Cung cấp `Retry-After` và client backoff nếu hợp đồng/chỉ số cho phép.
7. Nếu service critical, dùng emergency quota có time limit/approval/audit; không bypass vô hạn.
8. Tính bill/credit adjustment nếu metering error.
9. Triển khai fix canary, theo dõi 2xx/429/5xx và tail latencies.
10. Ghi nguyên nhân và test regression vào pipeline.

### 34.4. Nghi ngờ cross-tenant data leak

1. Dừng hoặc cô lập operation ảnh hưởng theo incident protocol; ưu tiên giảm rủi ro lộ thông tin.
2. Xác định principal, tenant, resource IDs, timeframe và bằng chứng access logs đã che PII.
3. Chặn direct backend bypass, revoke compromised keys/tokens nếu cần.
4. Kiểm object authorization ở **Spring service/repository** và SQL scope.
5. Kiểm caching keys nếu response cached nhưng thiếu tenant/user permission scope.
6. Kiểm log/BI/export đã chia sẻ dữ liệu cho ai, theo quy trình security/privacy.
7. Sửa policy và rerun BOLA tests; không chỉ thêm route-level scope.
8. Reconcile data và xử lý notification obligations theo policy/pháp luật áp dụng.

## 35. Troubleshooting theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| 401 với JWT mới sau rotate | JWKS stale/unknown kid | K1/K2 overlap, trusted issuer/cache |
| 401 với token valid từ IdP khác | `iss`/`aud` sai | Resource audience/issuer allowlist |
| B2B Consumer API key đúng nhưng 403 | Chưa grant Consumer Authorization | Create grant & publish policy |
| User login qua OIDC cứ redirect vòng | Redirect URI/cookie domain/SameSite/clock | Callback, Secure cookie, issuer config |
| Global Whitelist làm `/admin` không auth | Hiểu sai bypass path/route matching | Whitelist chỉ public exemptions, deny tests |
| B2B HMAC ký sai | Canonicalization, encoding, timestamp | SDK/docs, request hash, skew |
| B2B HMAC valid nhưng replay nhiều lần | Thiếu nonce/idempotency | Anti-replay store, business requestId |
| Spring JWT pass signature nhưng trả 403 mọi GET | Scope mapping/`SCOPE_` prefix | JwtAuthenticationConverter & claims |
| Spring JWT accept token của API khác | Thiếu audience validator | Enforce issuer+aud+token type |
| API user A đọc tiến độ B | Broken object authorization | Tenant/owner relation & SQL predicate |
| Admin claim từ partner JWT thành full admin | Trust/role mapping sai | Issuer+aud+tenant scoped role vocabulary |
| Public route 401 | Authentication exemption không match | Host/path, publish/republish |
| Backend direct URL trả data ngoài gateway | Network public/bypass | Private VPC/SG and backend auth |
| `X-Tenant-Id` tự điền được cấp quyền | Trusted header spoofing | Strip/overwrite headers, JWT verify |
| 429 khi QPS nhỏ | Concurrency limit/backend p99 tăng | In-flight, circuit, pool metrics |
| QPS global 1001 nhưng hai nodes nhận 1002 | Per-node ceil rounding | Document scope, distributed hard cap |
| Per-tenant limiter bị né bằng đổi header | Key lấy từ client-controlled value | Bind to verified consumer identity |
| Client vừa đúng quota nhưng bị deny | Window boundary/clock skew/counter bug | UTC period ID, atomic counters |
| Monthly quota tăng used 2 lần cùng request | Thiếu idempotency unique row | Dedup requestId + transaction |
| Quota store down, mọi request bị reject | Fail-closed policy chưa có fallback | Emergency policy có hạn mức/audit |
| Quota reset sớm/muộn 7 giờ | Timezone mismatch | UTC storage + contract timezone |
| `Retry-After` khuyến nghị sai | Header tính không theo enforcement | Align limiter reset/window |
| WAF 403 nhiều sau policy | False positives | Rule ID, staging samples, canary |
| CORS lỗi browser nhưng curl vẫn được | Origin/preflight policy | CORS not AuthZ, OPTIONS config |
| Cookie-based POST bị CSRF | Disable CSRF sai | CSRF token + SameSite and method rules |
| API key xuất hiện trong SLS logs | Logging redaction thiếu | Remove/rotate key, access logs policy |
| Tracing không thấy backend | Sampling/trace context | W3C traceparent propagation |
| JWT verifier latency tăng | JWKS remote fetch per request | Cache trusted JWKS, bounded refresh |
| Gateway policy mới chưa hiệu lực | Chưa republish hoặc wrong instance | Check deployment scope/runtime |
| Traditional API Gateway không mua mới | Product sunset 2026 | Migrate to Cloud-native |
| AI Gateway quota credits không thấy ở Cloud-native REST API | Nhầm hai products | Implement business quota hoặc đúng AI Gateway |
| RAM FullAccess nhưng business API 403 | Nhầm RAM với consumer grants | Gateway identity vs IAM |
| RDS connections đầy dù gateway QPS thấp | Expensive queries/long latency/retries | Concurrency, DB pool bulkhead |

**Không tăng quyền hoặc mở toàn bộ routes để chữa lỗi khi chưa biết đúng nguồn 401/403/429.** Điều tra policy/metrics, rollback có kiểm soát và giữ audit evidence.

## 36. Ma trận 56 ca kiểm thử an toàn

| Test | Kịch bản | Kết quả kỳ vọng |
|---|---|---|
| T1 | Protected route không token | 401 hoặc login redirect theo auth method |
| T2 | Route public chính xác không token | Allowed nhưng vẫn có abuse protection |
| T3 | Token có signature sai | Reject |
| T4 | Token `alg=none` | Reject |
| T5 | Token đã expired | Reject |
| T6 | Token `nbf` trong tương lai | Reject nếu ngoài skew |
| T7 | Token issuer không được trust | Reject |
| T8 | Token `aud` thuộc API khác | Reject |
| T9 | JWKS kid unknown | Reject/refresh bounded, không bypass |
| T10 | K1→K2 JWKS overlap hợp lệ | Tokens đúng được chấp nhận trong overlap |
| T11 | K1 bị revoke sau compromise | K1 không còn được trust |
| T12 | User logout nhưng JWT chưa hết hạn | Áp revocation/short TTL policy cho sensitive operations |
| T13 | OAuth access token đưa vào OIDC client ID Token slot | Không dùng sai token type |
| T14 | ID token dùng làm API access token | Resource server reject nếu không đáp ứng access token contract |
| T15 | OAuth authorization code không PKCE ở public client | Fail security design |
| T16 | OIDC cookie domain quá rộng | Fail policy, hạn chế scope |
| T17 | Global auth Whitelist public exceptions | Protected routes còn yêu cầu auth |
| T18 | Global Blacklist chỉ bảo vệ một route | Những route ngoài có thể bypass, cần review |
| T19 | Consumer Auth bật không grants | Deny by default |
| T20 | Partner readonly gọi GET | Allowed nếu đúng credential |
| T21 | Partner readonly gọi POST | Forbidden |
| T22 | Partner writer gọi POST của tenant khác | Backend deny |
| T23 | Consumer revoked dùng key cũ | Deny sau policy propagation |
| T24 | API key gửi qua insecure HTTP | Fail security, HTTPS required |
| T25 | HMAC signed request bị sửa body | Signature verification fails |
| T26 | HMAC signed request replay trong window | Nonce/idempotency ngăn duplicate effect |
| T27 | RAM role admin nhưng không gateway consumer grant | Không tự có quyền business API |
| T28 | JWT `role=INSTRUCTOR` xem học viên không thuộc lớp | Object-level deny |
| T29 | Student A đọc B cùng tenant | Object-level deny |
| T30 | Student A đọc student cùng ID ở tenant khác | Tenant-scope deny |
| T31 | Client tự gửi `X-User-Id: admin` | Header bị strip/ignored |
| T32 | Direct backend public bypass gateway | Fail security design; private route |
| T33 | GET public bị bot flood | WAF/IP/route limiter chặn/giới hạn |
| T34 | Route QPS vượt threshold | 429/fallback theo policy |
| T35 | 1001 QPS gateway, hai nodes | Per-node ceil 501, không đòi global exact 1001 |
| T36 | 5 concurrency limit, 10 slow requests | Reject/queue bounded theo policy |
| T37 | Một consumer đổi header limiter identity | Không né hoặc đổ quota sang consumer khác |
| T38 | Token bucket B=20, refill 10/s | Burst ≤20 khi bucket đầy, average limited |
| T39 | Fixed-window boundary burst | Nhận ra limit boundary weakness |
| T40 | Monthly quota=5 accepted, request thứ 6 | Exhausted theo contract |
| T41 | Retry cùng Idempotency-Key/payload | Không double charge |
| T42 | Retry cùng key, payload khác | Conflict/deny |
| T43 | Hai requests cùng lúc khi chỉ còn 1 credit | Chỉ một được accepted dưới hard cap |
| T44 | DB COMMIT success, client timeout | Reconcile, không tạo/charge trùng |
| T45 | DB rollback before side effect | Release reservation theo policy |
| T46 | Quota reset timezone +07 | Phân kỳ theo contract |
| T47 | Thay plan giữa kỳ | Audit effective_at, không reset usage sai |
| T48 | AI Gateway token quota đưa vào Cloud-native REST route | Không tự có feature đó |
| T49 | WAF rule block request hợp lệ | Canary/false-positive control |
| T50 | Browser CORS allowed nhưng thiếu auth | Request vẫn bị 401/403 |
| T51 | Browser cookie POST không CSRF protection | Fail security design |
| T52 | Security log chứa raw Authorization header | Fail; redaction/rotate |
| T53 | SLS high-cardinality label theo token/jti | Fail observability/cost |
| T54 | Migration AppCode/AppKey từ Traditional | Kiểm mapping/grants/quotas, không copy mù |
| T55 | API added new operation nhưng không explicit grant | Default deny |
| T56 | Gateway/IdP outage không có fallback policy | Fail closed với recovery plan; không mở anonymous |

**Thử nghiệm JWT invalid/token forgery và tải cao chỉ thực hiện trên lab được ủy quyền.** Không nhắm dịch vụ bên ngoài, không gửi payload có PII/secret, không tắt WAF/auth/limit trên production để “thử”.

## 37. Case study: nền tảng học trực tuyến đa tenant và đối tác API

**Tình huống giả định:** một nền tảng có 1 triệu học viên, 200 tổ chức đào tạo và 40 đối tác gọi API. Ứng dụng ở ACK, RDS/OSS, qua Cloud-native API Gateway. Yêu cầu: học viên chỉ đọc tiến độ của mình, giảng viên chỉ đọc lớp đang dạy, đối tác chỉ đăng ký học cho tenant được cấp quyền, AI report có hạn mức token, không một đối tác nào có thể dùng toàn bộ năng lực RDS.

### 37.1. Ba persona

| Persona | AuthN | AuthZ | Throttle/quota |
|---|---|---|---|
| Học viên web/mobile | OIDC/OAuth2 JWT access token | Scope + student object ownership | Per-user/IP/global; chống bot |
| Giảng viên/tenant admin | OIDC JWT, MFA/step-up cho thao tác rủi ro | RBAC + lớp học/tenant ABAC/ReBAC | Per-tenant; export cap |
| Đối tác server-to-server | Consumer API key/HMAC/OAuth client credentials | Consumer route grants + partner tenant boundary | Tier QPS, concurrency, monthly ledger |
| Ops/DevOps quản trị gateway | Alibaba RAM with approval and audit | RAM policies, not business end-user permission | Cloud API quotas + change controls |
| AI reporting consumer | AI Gateway supported auth | Scope/model/tenant | Token/Credits FinOps quota nếu sử dụng AI Gateway |

### 37.2. Ma trận policy mẫu

| API | Học viên | Giảng viên | Đối tác readonly | Đối tác writer |
|---|---|---|---|---|
| `GET /v1/courses` | Public/allow | Allow | Allow | Allow |
| `GET /v1/students/{id}/progress` | Self | Assigned students | Deny | Deny |
| `POST /v1/enrollments` | Self theo business rules | Tùy quyền | Deny | Tenant scoped |
| `GET /v1/tenants/{id}/reports` | Deny | Authorized tenant | Deny | Deny |
| `POST /v1/admin/quotas` | Deny | Deny | Deny | Deny |

### 37.3. Bốn phương án thiết kế

| Phương án | Kiến trúc | Ưu điểm | Rủi ro |
|---|---|---|---|
| A — Chỉ check JWT ở gateway | JWT verify + forward all | Đơn giản | BOLA/object access, quota hard cap không rõ |
| B — Gateway AuthN/AuthZ + Spring RBAC/ABAC | Route grants + object checks | An toàn theo domain | Cần đồng bộ policy/audit |
| C — Thêm per-consumer gateway rate limiting | B + QPS, concurrency | Tenant fairness/backend protection | Node-local counter/hard quotas |
| D — Thêm durable quota ledger và AI FinOps khi cần | C + monthly metering/idempotency | Có contract usage và billing | Chi phí/complexity/reconciliation |

**Ưu tiên phát triển theo B → C → D khi business thực sự cần billing quota;** A không đáp ứng object-level authorization. Đừng triển khai distributed quota billing phức tạp nếu chưa có yêu cầu tính phí/hard caps thực tế.

### 37.4. Đầu ra bài tập

1. Vẽ sơ đồ end-to-end gateway/IdP/ACK/RDS/OSS/SLS.
2. Phân biệt Cloud-native API Gateway với Traditional (có mốc ngừng 2026–2027).
3. Thiết kế consumer identities, OAuth scopes và route grants.
4. Thiết kế ABAC học viên/giảng viên/tenant, giải thích BOLA và tenant isolation.
5. Chọn JWT validation policy (signature, issuer, audience, expiration, key rotation).
6. Thiết kế HMAC/API key rotation cho đối tác B2B.
7. Chọn rate limits route QPS, per-tenant, concurrency và fallback.
8. Đề xuất monthly quota metering + idempotency, reset timezone.
9. So sánh khi nào dùng AI Gateway Token/Credits quota thay business quota.
10. Lập regression suite từ 56 tests với evidence và owners.
11. Tính công suất peak/sustained theo request mix và backend latency.
12. Lập giám sát 401/403/429/5xx/latency/quota discrepancies.
13. Tính TCO Gateway/WAF/SLS/IdP/Redis/RDS/ACK theo Region.
14. Lập canary/rollback và emergency revoke/incident process.
15. Kiểm network không có direct backend bypass và secrets không lộ logs.

### 37.5. Architecture Decision Record (mẫu)

```text
Decision ID / review date:
API product, Edition, Region, instance:
Traditional migration required? Deadline:
Client categories (B2C/B2B/internal):
Trusted issuer, access token audience:
Auth method per client and key rotation:
Consumer grants per API/Route/Operation:
RBAC/ABAC/tenant object checks:
Public routes and explicit exemptions:
Global route QPS / concurrency:
Per-consumer/tenant key limiter:
Distributed counter consistency:
Quota plan, metric, billing period/time zone:
Idempotency key, ledger and refund policy:
Failure behavior (IdP/Gateway/quota outage):
WAF/IP/CORS/CSRF/mTLS and private connectivity:
SLO p95/p99, 401/403/429/5xx budgets:
Logging/audit retention, trace sampling:
Security incident and revoke runbook:
TCO and scale at peak x5:
POC evidence, open risks, owner, re-evaluation:
```

## 38. Câu hỏi tự kiểm tra

1. **Authentication là gì?** Xác minh danh tính caller.
2. **Authorization là gì?** Quyết định caller được làm gì trên route/object/context.
3. **Quota khác QPS như thế nào?** Total usage theo kỳ khác instantaneous request rate.
4. **JWT valid signature cho phép gọi mọi API?** Không, còn issuer/audience/scopes/resource.
5. **ID token OIDC có mặc định là access token?** Không, phục vụ xác thực client.
6. **B2B partner chỉ cần API key là đủ?** Không, cần route grants, object/tenant checks và limits.
7. **RAM FullAccess tự cấp quyền business API?** Không.
8. **Global Authentication và Consumer Auth khác nhau?** B2C unified login vs B2B consumer grants.
9. **Bật Consumer Auth mà chưa grant thì sao?** Deny by default.
10. **Global Auth Whitelist Mode có nghĩa gì?** Whitelist paths **bypass** auth; ngoài đó phải auth.
11. **BOLA là gì?** Truy cập object không thuộc quyền dù đã authenticated.
12. **RBAC role STUDENT đã đủ bảo vệ student ID chưa?** Chưa, cần ownership/ABAC.
13. **Tại sao kiểm tenant trong SQL?** Ngăn cross-tenant data leak và giữ scope.
14. **JWT payload có được mã hóa không?** Thông thường JWS chỉ ký, không mã hóa.
15. **JWT `alg=none` có hợp lệ không?** Phải reject.
16. **JWT `aud` có vai trò gì?** Ràng token với resource/API dự định.
17. **JWK `kid` lạ nên làm gì?** Refresh JWKS bounded từ trusted issuer rồi reject nếu không có key.
18. **Logout JWT đã vô hiệu ngay?** Không mặc định; cần revoke/short TTL policy.
19. **HMAC có tự chống replay?** Không, cần timestamp/nonce/idempotency.
20. **API key có nên đặt trong SPA public script?** Không, dễ bị lấy.
21. **mTLS có thay object authorization?** Không.
22. **IP allowlist có thay xác thực?** Không.
23. **CORS có bảo vệ API khỏi curl không?** Không.
24. **Cookie-based POST cần CSRF?** Có, theo session design.
25. **429 chỉ do abuse?** Không, có thể do concurrency hoặc policy.
26. **Một quota 1 triệu/tháng ngăn peak 100k QPS?** Không.
27. **Gateway 2 nodes, QPS cap 1001 có đúng 1001 absolute?** Không mặc định; per-node ceil có thể thành 501×2.
28. **Per-consumer limiter dựa header client-controlled có rủi ro?** Có, dễ giả identity.
29. **Token bucket capacity B biểu thị gì?** Burst maximum khi đầy.
30. **Fixed-window limit có boundary burst?** Có.
31. **Monthly quota store nên chỉ dùng Redis volatile?** Không cho billing-critical ledger.
32. **Retry Idempotency-Key giống nhau có được trừ thêm quota?** Không theo hợp đồng dedupe.
33. **Quota reset có cần timezone?** Có, boundary/timezone contract rõ.
34. **AI Gateway Credits/Token quota tự có trên Cloud-native REST API?** Không.
35. **Traditional API Gateway còn mua mới cuối 2026?** Không, dừng từ 23/08/2026.
36. **Traditional Gateway ngừng hoàn toàn khi nào?** 21/09/2027 UTC+8 theo thông báo.
37. **Có thể dùng WAF thay user authorization?** Không.
38. **Gateway AuthN có thay Spring Boot object checks?** Không.
39. **JWT private key có thể commit vào repo?** Không.
40. **SLO kiểm security chỉ cần 0 logged failures?** Không, cần tests/threat model/audit.

## 39. Tài liệu chính thức và tiêu chuẩn tham khảo (đối chiếu 29/11/2026)

Các đường dẫn dưới đây giúp kiểm tra **sản phẩm, Edition, Region, API type, plugin version và thời điểm áp dụng**. Docs Alibaba Cloud có thể thay đổi UI, bắt buộc đọc phiên bản thực tế trước khi vận hành production.

1. [Traditional API Gateway — Product introduction/retirement dates (07/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/product-overview/what-is-api-gateway): dừng mua mới 23/08/2026, renew 21/03/2027, hoàn toàn 21/09/2027.
2. [Traditional → Cloud-native migration (manual)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-existing-api-gateway-instances-to-cloud-native-api-gateway): map API Group/API thành API/Operation.
3. [Gateway migration tool overview](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/use-cases/migrate-to-cloud-native-api-gateway-tool-migration): migration resource scope, traffic cutover tách biệt.
4. [Cloud-native API Gateway — Overview](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/product-overview/what-is-cloud-native-api-gateway): ingress/API lifecycle, mTLS, WAF, routes.
5. [Alibaba Cloud API Gateway — Product comparison](https://www.alibabacloud.com/help/en/api-gateway/product-overview/): Cloud-native vs AI Gateway.
6. [Cloud-native API Gateway — Consumer Authentication & Authorization (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-consumer-authentication): Global Auth vs consumer grants, JWT/HMAC.
7. [Manage consumers (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/creating-a-consumer): API Key/JWT/HMAC consumer identity.
8. [Configure a consumer auth policy (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-an-authentication-policy): REST API authentication và republish.
9. [Consumer Authorization (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/authorized-consumer): grants theo API/route/operation.
10. [Global Authentication (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/global-authentication-1/): JWT/OIDC/custom, bypass paths.
11. [JWT authentication (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-jwt-authentication): JWKS/issuer/sub.
12. [OIDC Authentication (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-oidc-authentication): IdP callback, cookie session, login.
13. [Custom authentication (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-self-built-authentication): external auth service/opaque token.
14. [Reference keys (07/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/reference-key): secrets references & plugin version requirements.
15. [Key-auth plugin](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-auth-plug-ins): API key credential handling.
16. [Configure throttling policies (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/configure-a-throttling-policy): route QPS/concurrency/circuit breaker, per-node formula.
17. [Key-rate-limit plugin (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/key-rate-limit-plugin): request header/param and time window keys.
18. [Cloud-native throttling plug-ins](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/flow-control/): key-rate-limit, cluster-key-rate-limit/Redis.
19. [AI Gateway consumer quotas (10/2026)](https://www.alibabacloud.com/help/en/api-gateway/consumer-quotas-management): token/credits per cycle, engine prerequisites.
20. [AI Gateway throttling (08/2026)](https://www.alibabacloud.com/help/en/api-gateway/ai-gateway/user-guide/current-limiting): QPS/concurrency/token-based throttling for model APIs.
21. [Cloud-native Gateway WAF 3.0 (06/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-web-application-firewall): instance/route WAF integration.
22. [Cloud-native observation and analysis](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/observation-analysis/): metrics, access logs, tracing.
23. [Enable Gateway access log delivery (09/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-log-delivery): SLS metering/retention.
24. [Enable Gateway tracing (08/2026)](https://www.alibabacloud.com/help/en/api-gateway/cloud-native-api-gateway/user-guide/enable-gateway-link-tracing): OpenTelemetry/SkyWalking and sampling.
25. [Traditional Gateway authentication](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/api-authentication/): AppCode/AppKey/JWT legacy.
26. [Traditional Gateway authorization](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/api-authorization): legacy Apps/API grants.
27. [Traditional Gateway throttling plugin (08/2026)](https://www.alibabacloud.com/help/en/api-gateway/traditional-api-gateway/user-guide/throttling-2): legacy quota/rate controls and binding scope.
28. [Spring Security OAuth2 Resource Server JWT](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/jwt.html): issuer, audience, JWT decoding, authority mapping.
29. [OAuth 2.0 Security Best Current Practice — RFC 9700](https://www.rfc-editor.org/rfc/rfc9700): OAuth security guidance and deprecated unsafe flows.
30. [JSON Web Token — RFC 7519](https://www.rfc-editor.org/rfc/rfc7519): JWT structure/claims.
31. [OAuth 2.0 Bearer Token Usage — RFC 6750](https://www.rfc-editor.org/rfc/rfc6750): Authorization Bearer, `WWW-Authenticate` and errors.
32. [OAuth 2.0 for Browser-Based Apps — RFC 9700 / BCP](https://www.ietf.org/archive/id/draft-ietf-oauth-browser-based-apps-26.html): Browser flow/cookie/PKCE guidance (draft; verify current publication status before operational use).
33. [Alibaba Cloud Pricing](https://www.alibabacloud.com/pricing): lấy giá theo Region/SKU/usage, không thay benchmark.

**Ghi nhớ:** **AuthN** xác minh **ai gọi**, **AuthZ** quyết định **gọi gì và trên dữ liệu nào**, còn **QPS/concurrency/quota** xác định **dùng bao nhiêu và khi nào cần giới hạn**. Trên Alibaba Cloud năm 2026, ưu tiên **Cloud-native API Gateway**, áp **Consumer Authentication + Authorization** với B2B và **Global Authentication JWT/OIDC** với B2C khi thích hợp; luôn kiểm **tenant/object trong backend**, dùng **rate limits phân lớp**, và phân biệt **business quota theo kỳ** với **AI Gateway Token/Credits FinOps**. Bảo mật tốt cần thêm key rotation, audit, WAF, private network và rollback — không chỉ một API Gateway policy bật thành công.
