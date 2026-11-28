# Propagate caller identity: truyền danh tính và ngữ cảnh ủy quyền xuyên microservices

Minh đăng nhập vào ứng dụng quản lý tài liệu và gọi `Document API` để đọc tài liệu D42 trong tenant A. `Document API` kiểm tra quyền rồi gọi `Search Service` lấy nội dung, `Profile Service` lấy tên chủ sở hữu và `Audit Service` ghi lịch sử truy cập. Nếu các service phía sau chỉ nhìn thấy credential của `document-api-service`, chúng biết service nào đang gọi nhưng **không biết Minh là người khởi xướng**, Minh thuộc tenant nào, và yêu cầu đang được thực hiện theo quyền của ai. Nếu ngược lại, `Document API` chỉ chuyển một header `X-User-Id: Minh` mà service đích tin ngay, attacker có thể tự khai mình là admin.

**Propagate caller identity** là việc truyền **danh tính và ngữ cảnh cần thiết của caller qua các ranh giới service** theo cách có thể xác minh tính toàn vẹn, nguồn phát, audience, phạm vi và thời hạn. Mục tiêu là để service đích biết ai đang gọi ở tầng transport, ai khởi xướng hành động nghiệp vụ, tenant principal/effective principal nào được dùng để đánh giá quyền, và service nào đang thực thi. Việc truyền identity giúp duy trì accountability và authorization xuyên chuỗi gọi; **nó không tự cấp quyền** cho caller và không thay thế kiểm tra tại từng service.

Bài thuộc chương **Microservices** của module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. Nội dung áp dụng mô hình **subject – action – resource – context**, phân biệt authentication với authorization, thực hành RBAC/ABAC, quyền object và tenant, thực thi tại server, quản lý policy, audit và kiểm thử lỗ hổng vượt quyền trong kiến trúc nhiều service.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **caller service identity**, **end-user identity**, **initiator**, **effective principal**, **tenant principal**, **delegator**, **executor** và resource owner.
- Giải thích vì sao service-to-service authentication bằng mTLS/client credentials không tự chứng minh end user có quyền trên object.
- Chọn cách truyền context phù hợp: token exchange, on-behalf-of/delegation, signed identity context, trusted gateway assertion hoặc workload-only authorization.
- Thiết kế token/context có issuer, audience, expiry, scope, subject/actor, tenant, delegation và integrity phù hợp.
- Ngăn caller giả mạo `X-User-Id`, `X-Tenant-Id`, `X-Role`, `X-On-Behalf-Of` và các header identity tương tự.
- Thực hiện authorization **ở từng service và từng action/resource**, không dựa vào việc gateway hoặc service trước đã kiểm tra.
- Phân biệt propagation với impersonation, delegation, token forwarding và credential sharing.
- Bảo vệ fan-out, service mesh, async jobs, message queues, scheduled jobs, retries và service-to-service callbacks.
- Quản lý token expiry, revocation, entitlement freshness, audience restriction, least privilege và confused deputy.
- Thiết kế audit/trace xuyên service và kiểm thử integrity, cross-tenant, privilege escalation, replay, confused deputy và side effects.

## 2. Vì sao cần truyền caller identity?

Một microservice thường nhận request từ một service khác. Nếu chỉ biết service caller, nó có thể thực hiện authentication nhưng không đủ dữ liệu để áp dụng chính sách theo end user:

```text
Browser
  -> API Gateway
  -> Document Service
  -> Billing Service
  -> Audit Service
```

Giả sử `Document Service` gọi `Billing Service` để lấy trạng thái thanh toán của tài liệu. `Billing Service` cần biết:

- **Workload nào gọi?** `document-service`, đã xác thực qua mTLS hoặc service token.
- **Ai khởi xướng request?** Minh, account `account-24`.
- **Principal nào được dùng?** `tp-A-24` trong tenant A.
- **Action nào đang được yêu cầu?** `billing:read_status`.
- **Resource nào?** Invoice `INV-42`, tenant A.
- **Context nào liên quan?** Delegation, MFA, purpose, request ID, policy revision, risk.

Nếu thiếu end-user identity, service có thể:

- Cho phép mọi user vì `document-service` có service role rộng.
- Ghi audit mọi hành động dưới tên `document-service`, mất accountability của Minh.
- Dùng quyền tenant A để truy cập dữ liệu tenant B.
- Không áp dụng được object-level policy, ownership, SoD hoặc privacy rule.

Nếu truyền identity không an toàn, service có thể:

- Tin `X-User-Id=admin` do caller tự khai.
- Chấp nhận token của audience khác.
- Dùng role claim cũ sau khi quyền đã bị revoke.
- Nhầm actor thực với người mà request đang hành động thay.

**Truyền identity đúng** giúp service đích đưa ra quyết định riêng, có đủ provenance và dữ liệu tin cậy.

## 3. Những danh tính khác nhau trong một request

Không nên gom mọi khái niệm vào một trường `userId`:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **End user / actor** | Người hoặc account đã khởi xướng request | `account-24` (Minh) |
| **Tenant principal** | Tư cách của actor trong một tenant cụ thể | `tp-A-24` |
| **Caller service** | Workload trực tiếp gọi service đích | `document-service` |
| **Workload identity** | Danh tính kỹ thuật của process/service | `spiffe://prod/document-service` |
| **Initiator** | Chủ thể khởi tạo hành động nghiệp vụ | Minh hoặc một system principal |
| **Effective principal** | Principal mà policy áp dụng quyền trong delegated/impersonated context | `tp-A-24` hoặc principal được ủy quyền |
| **Delegator** | Chủ thể trao quyền | Tenant admin hoặc Minh |
| **Executor** | Service/process thực thi side effect | `billing-service` |
| **Resource owner** | Principal sở hữu object | `tp-A-17` |
| **Approver** | Chủ thể phê duyệt workflow | `account-91` |

Trong một request bình thường, actor và effective principal có thể là cùng một người. Trong delegation, impersonation hoặc workflow service, chúng có thể khác nhau. **Caller service** luôn là danh tính của hop trực tiếp; nó không thay thế actor gốc.

### Ví dụ chuỗi gọi

```text
Minh / account-24
  authenticated at gateway
  tenant principal = tp-A-24
       |
       v
Document Service
  workload identity = spiffe://prod/document-service
       |
       v
Billing Service
  authenticated caller service = document-service
  propagated initiator = account-24
  effective tenant principal = tp-A-24
  action = billing:read_status
  resource = INV-42 / tenant-A
```

`Billing Service` cần xác minh cả **service caller** và **caller context** theo trust contract. Một service hợp lệ vẫn có thể gửi yêu cầu vượt quyền thay cho user.

## 4. Authentication và authorization ở từng hop

Mỗi service-to-service hop có ít nhất hai câu hỏi:

1. **Authentication:** workload nào đang kết nối với tôi? Credential có hợp lệ, issuer đúng và audience phù hợp không?
2. **Authorization:** workload này được gọi method nào? End user/initiator có được thực hiện business action trên resource cụ thể không?

| Lớp | Ví dụ kiểm tra | Không chứng minh điều gì |
| --- | --- | --- |
| Network identity | mTLS peer certificate | User có quyền đọc D42 |
| Workload token | Client credentials token | Initiator có quyền `invoice:approve` |
| Method permission | `document-service` được gọi `Billing.GetStatus` | Minh có quyền xem invoice |
| User authorization | Minh có `billing:read_status` trên INV-42 | Service caller có thể gọi mọi method |
| Object/tenant policy | INV-42 thuộc tenant A và ACL cho phép | Token không hết hạn hoặc grant còn hiệu lực nếu chưa kiểm |

**mTLS + service authorization + caller-context authorization** có thể cần cùng lúc. Nếu một service chỉ kiểm user token mà không xác minh caller workload, token có thể bị dùng trực tiếp từ một client không được phép gọi endpoint nội bộ.

## 5. Các mô hình truyền identity phổ biến

| Mô hình | Service đích nhận gì? | Ưu điểm | Giới hạn/rủi ro |
| --- | --- | --- | --- |
| **Token forwarding** | Access token gốc của user | Giữ subject/claims của user | Audience, scope, token leakage và token reuse |
| **Token exchange** | Token mới dành cho service/audience đích | Least privilege, audience riêng, delegation rõ | Cần authorization server/trust contract |
| **On-behalf-of** | Token thể hiện service gọi thay user | Phân biệt actor/service và user context | Phải xác minh chain/claims/issuer |
| **Signed identity context** | Assertion có chữ ký về actor/tenant/scope | Nhẹ, có thể gắn vào request | Cần key management, audience, expiry, replay controls |
| **Trusted gateway headers** | Header do gateway đáng tin thêm | Đơn giản trong trust boundary hẹp | Sai cấu hình ingress/header spoof rất nguy hiểm |
| **Workload-only** | Chỉ service principal | Phù hợp system-to-system task | Không đủ cho user-initiated business action nếu cần user rights |

Không có mô hình tốt nhất cho mọi hệ thống. Chọn theo authorization server, service topology, threat model, latency, revocation SLA và yêu cầu audit. **Không dùng shared user credentials hoặc một admin token toàn cục** để đơn giản hóa propagation.

## 6. Token forwarding: dùng token gốc có kiểm soát

Ví dụ Gateway chuyển access token của Minh đến `Document Service`, rồi `Document Service` chuyển tiếp đến `Billing Service`.

```http
GET /invoices/INV-42/status
Authorization: Bearer <user-access-token>
```

Service đích phải kiểm:

- Token có chữ ký/issuer đúng, chưa hết hạn, token type đúng.
- `aud` bao gồm service/resource server đích.
- Scope/permission có liên quan đến operation.
- Subject/account và tenant principal được resolve đúng.
- Token không bị revoke theo contract nếu action cần freshness.
- Caller workload được phép gọi method này.

### Rủi ro token forwarding

- Token ban đầu có `aud` chỉ dành cho API gateway hoặc `document-service`; gửi sang `billing-service` phải bị reject.
- Token có scope rộng hơn nhu cầu của hop tiếp theo.
- Một downstream service hoặc log vô tình ghi raw token, làm credential bị lộ.
- Token bị replay từ một service không được phép.
- Claim role/membership stale cho đến khi token hết hạn.
- Token của user bị chuyển qua nhiều service không cần biết danh tính user, làm tăng bề mặt truy cập.

**Không sửa `aud` hoặc scope bằng cách decode rồi encode lại token** nếu không có issuer được ủy quyền ký token mới. Một service không phải authorization server không được tự tạo token mới chỉ bằng việc đổi JSON claims.

## 7. Token exchange và audience-bound token

Token exchange cho phép service A trình bày credential phù hợp với authorization server để nhận token dành cho service B, với scope/audience hẹp hơn.

```mermaid
sequenceDiagram
    participant U as User Minh
    participant G as Gateway
    participant D as Document Service
    participant AS as Authorization Server
    participant B as Billing Service
    U->>G: User access token
    G->>D: Request + authenticated user context
    D->>AS: Exchange token for Billing audience
    AS->>AS: Validate actor, caller, grant, scope
    AS-->>D: Short-lived token aud=Billing
    D->>B: Request + exchanged token + mTLS
    B->>B: Verify issuer/aud/scope + caller
    B->>B: Authorize actor on invoice object
```

Một token exchange contract nên xác định:

- **Subject/actor:** user hoặc principal gốc.
- **Actor/caller chain:** service yêu cầu exchange và service nào đang hành động thay user.
- **Audience:** đúng resource server đích.
- **Scope:** chỉ action cần cho hop tiếp theo.
- **Tenant/resource constraints:** nếu token profile hỗ trợ và policy cho phép.
- **Expiry:** ngắn phù hợp độ dài công việc.
- **Delegation/consent:** nguồn cho phép service dùng identity user.
- **Issuer/key/claims semantics:** service đích hiểu và xác minh đúng profile.

### Token exchange không tự tạo business permission

Authorization server có thể cấp token `aud=billing-service` với scope `billing:read_status`, nhưng `Billing Service` vẫn cần kiểm invoice INV-42, tenant A, owner/ACL và context. Một token exchange được phép không có nghĩa **mọi resource** trong audience đều được phép.

### Audience restriction

Một access token dành cho `billing-service` không nên được chấp nhận bởi `audit-service` hoặc `admin-service`. Service đích phải kiểm audience chính xác theo contract, không chỉ kiểm token có chữ ký hợp lệ.

## 8. OAuth 2.0 on-behalf-of và actor context

Trong một số hệ thống, token có thể thể hiện:

- **Subject (`sub`):** người dùng mà access đang đại diện.
- **Actor (`act` hoặc claim tương đương theo profile):** service/client đang hành động thay subject.
- **Audience (`aud`):** service đích.
- **Scope (`scope`):** quyền được cấp cho resource server.
- **Client identity (`client_id` hoặc tương đương):** OAuth client đã xin token.

Tên và semantics claims phụ thuộc token profile/authorization server. **Không tự thêm `act` vào JWT rồi tuyên bố tương thích chuẩn**; issuer phải phát token theo profile được thống nhất, service đích phải xác minh claim chain và semantics.

### Không nhầm subject với actor

Nếu `sub=Minh`, `act=document-service`, audit cần giữ:

```text
end_user_subject = account-24
calling_service = document-service
effective_tenant_principal = tp-A-24
resource_owner = tp-A-17
```

Nếu `sub=document-service`, `act` hoặc delegation context có thể thể hiện user tùy profile; phải thống nhất chính xác semantics. Không suy end user từ một claim có tên `user_id` không được issuer bảo đảm.

## 9. Signed identity context: khi không chuyển raw user token

Một service có thể nhận context assertion có chữ ký:

```json
{
  "iss": "trusted-context-issuer",
  "aud": "billing-service",
  "iat": 1795838400,
  "exp": 1795838700,
  "jti": "ctx-901",
  "actor": {
    "accountId": "account-24",
    "tenantPrincipalId": "tp-A-24"
  },
  "callingService": "document-service",
  "tenantId": "tenant-A",
  "requestedAction": "billing:read_status",
  "correlationId": "corr-913"
}
```

Đây là **payload minh họa**, không phải chuẩn JWT/OAuth bắt buộc. Assertion phải được ký bởi issuer được tin; service đích kiểm chữ ký, thuật toán/khóa được phép, issuer, audience, `iat`/`exp`, `jti`/replay semantics và claims theo contract. Nếu cần resource scope, delegation hoặc effective principal, phải có field và nguồn xác minh phù hợp.

### Chữ ký không biến claim thành sự thật nghiệp vụ

Assertion ký hợp lệ chứng minh issuer đã ký nội dung; nó không chứng minh issuer đã resolve đúng tenant, membership, owner hoặc resource. Nếu gateway ký `tenantId` lấy trực tiếp từ header client, service đích vẫn nhận một claim được ký nhưng **sai về mặt authorization**.

### Không dùng assertion lâu hạn

Identity context nên ngắn hạn và ràng buộc audience. Một assertion cũ không được replay để thực hiện action mới sau khi role/delegation bị revoke nếu policy yêu cầu current rights. `jti` chỉ chống replay nếu service có cơ chế theo dõi/nonce/idempotency phù hợp.

## 10. Trusted gateway headers: chỉ an toàn trong boundary xác định

Một kiến trúc có thể dùng:

```http
X-Authenticated-Actor: account-24
X-Tenant-Principal: tp-A-24
X-Verified-Tenant: tenant-A
X-Request-Id: req-501
```

**Chỉ được tin** nếu:

1. Ingress public loại bỏ mọi header cùng tên do client gửi.
2. Gateway xác thực user và resolve tenant principal từ nguồn tin cậy.
3. Chỉ gateway/service được phép mới có thể gọi backend (network + mTLS/service authn).
4. Service đích xác minh caller đúng gateway hoặc trusted upstream.
5. Header contract có semantics, version, expiry/replay strategy nếu cần và integrity protection phù hợp.
6. Không có public path/direct service exposure bỏ qua gateway.

Nếu backend có thể nhận request trực tiếp từ user hoặc một workload khác, header plain text **không có integrity** có thể bị giả. Một proxy header tin cậy phải là một trust boundary được enforce bằng hạ tầng và configuration, không phải quy ước đặt tên.

### Xóa header spoof tại ingress

Nếu client gửi:

```http
X-Authenticated-Actor: admin
X-Verified-Tenant: tenant-B
X-Role: super_admin
```

Gateway phải loại bỏ hoặc overwrite những trường reserved trước khi tự gắn giá trị xác thực. Nếu chỉ “thêm header” mà giữ giá trị client có thể tạo duplicate header, framework/proxy có thể chọn một giá trị khác nhau giữa các hop.

## 11. mTLS và service mesh: xác thực workload, không xác thực end user

mTLS giúp hai workload xác thực lẫn nhau và mã hóa đường truyền. Service mesh có thể cấp workload certificate, áp peer identity, policy network/method và telemetry.

**mTLS không chứng minh Minh có quyền xem invoice**. Nó chứng minh kết nối đến từ workload có identity tương ứng, trong phạm vi trust domain và certificate policy.

Một policy ở mesh có thể cho:

```text
document-service -> billing-service: allow POST /internal/invoices/status
other-service -> billing-service: deny
```

Sau đó `Billing Service` vẫn phải đánh giá:

```text
authenticated caller = document-service
initiator = account-24
tenant principal = tp-A-24
action = billing:read_status
resource = invoice INV-42 / tenant-A
```

Mesh policy thường phù hợp để giới hạn **service-to-service reachability/method**, còn business authorization trên user/resource cần được kiểm tại application/PDP hoặc một enforcement layer có đủ thông tin đáng tin.

## 12. Mỗi hop phải kiểm caller và business context

Một chuỗi gọi:

```text
Gateway -> Order Service -> Inventory Service -> Warehouse Service
```

Ở mỗi hop:

| Hop | Authentication | Authorization cần xét |
| --- | --- | --- |
| Gateway → Order | Gateway/user token | Order API method, actor/tenant |
| Order → Inventory | `order-service` workload + context | `inventory:reserve` theo initiator và order scope |
| Inventory → Warehouse | `inventory-service` workload + delegated context | `warehouse:pick` theo warehouse/tenant/order state |

Không nên nghĩ “Order Service đã kiểm user” là mọi downstream action đều hợp lệ. `Inventory Service` có thể có resource state/stock/tenant policy riêng; `Warehouse Service` có thể cần system action và approval. Mỗi service phải hiểu **phần policy mà nó chịu trách nhiệm**.

### Chia sẻ policy hay chia sẻ quyết định?

Có thể:

- Mỗi service gọi PDP chung với context đã verify.
- Mỗi service có policy local nhưng dùng cùng policy contract/versioning.
- Upstream truyền decision evidence có chữ ký/scope/version và downstream verify theo một contract được thiết kế rõ.

Không nên truyền một Boolean `isAuthorized=true` qua mọi service. Một decision cần gắn **subject, action, resource, tenant, policy version, time/freshness và obligations**. Nếu downstream resource/action khác, phải có decision riêng.

## 13. Service identity và user identity: token nào ở đâu?

Một request có thể cần hai credential:

1. **Workload credential:** chứng minh `document-service` đang gọi `billing-service`.
2. **Delegated/user context credential:** chứng minh request gắn với Minh, tenant principal A và scope được ủy quyền.

Có thể gửi hai token riêng hoặc một token profile thể hiện cả subject/actor; phụ thuộc kiến trúc. Không gửi raw user access token tới mọi service nếu service đó không cần user identity. Không dùng client secret của service như thể đó là quyền của user.

### Ví dụ hai credentials

```http
POST /internal/invoices/INV-42/status
Authorization: Bearer <token-for-billing-service>
X-Workload-Identity: <verified-by-mTLS-or-platform>
```

Nếu workload identity đã được chứng minh qua mTLS, header `X-Workload-Identity` không nhất thiết cần thiết và không được tin riêng. Delegated user context có thể là claim trong access token hoặc assertion được xác minh theo contract; không đặt raw user token trong query string hoặc log.

## 14. Propagation chain: giữ nguồn gốc qua nhiều service

Trong chuỗi nhiều hop, service đích cần hiểu **caller trực tiếp** và **actor gốc**:

```text
User Minh
  -> Gateway
  -> Order Service
  -> Inventory Service
  -> Warehouse Service
  -> Audit Service
```

Ví dụ tại Warehouse Service:

```text
directCaller = inventory-service
originalActor = account-24
tenantPrincipal = tp-A-24
effectivePrincipal = tp-A-24
delegationChain = [gateway -> order -> inventory]
resource = warehouse-W7 / tenant-A
action = warehouse:pick
```

Không nên ghi `caller=account-24` nếu connection thực tế do `inventory-service` mở. Cũng không nên chỉ ghi `caller=inventory-service` nếu cần xác định Minh có được yêu cầu lấy hàng hay không. **Cả hai danh tính phục vụ hai quyết định khác nhau.**

### Chuỗi actor không được tự mở rộng

Mỗi service có thể:

- Giữ nguyên actor/initiator đã được xác minh.
- Nhận token exchange/assertion mới dành cho audience tiếp theo.
- Thêm thông tin caller trực tiếp của hop hiện tại theo trust contract.
- Thu hẹp scope cho operation tiếp theo nếu được phép.

Service trung gian **không được tự đổi actor thành admin**, thêm tenant membership, nâng scope hoặc bỏ delegation restriction. Nếu service cần hành động với identity riêng của nó, phải chuyển sang **system/workload action explicit**, có policy riêng và audit riêng.

### Delegation chain có cấu trúc

Một context có thể ghi:

```json
{
  "subject": "account-24",
  "tenantPrincipal": "tp-A-24",
  "actorChain": [
    {"service": "api-gateway", "audience": "order-service"},
    {"service": "order-service", "audience": "inventory-service"}
  ],
  "effectivePrincipal": "tp-A-24",
  "delegationGrantId": null
}
```

Đây là cấu trúc minh họa. Với token profile hỗ trợ actor/delegation chain, dùng semantics chuẩn của profile. Nếu tự thiết kế chain, phải chống việc caller tự thêm service name, kiểm từng issuer/actor transition và giới hạn chiều sâu/size để tránh context giả hoặc quá lớn.

## 15. Caller identity không phải trace identity

Các trường `traceparent`, `tracestate`, `x-request-id`, correlation ID và span ID phục vụ observability. Chúng **không chứng minh** ai là actor hoặc service đã xác thực.

| Loại | Mục đích | Có dùng làm authorization principal? |
| --- | --- | --- |
| Workload certificate/principal | Authentication service | Có, sau verify |
| Access token/verified assertion | Caller/delegation context | Có, theo claims contract |
| Tenant principal từ identity store | Membership context | Có, sau verify |
| Trace ID | Liên kết spans | Không |
| Request ID | Theo dõi request | Không |
| Client IP | Risk/telemetry/context | Không phải identity |
| User-Agent | Telemetry/risk | Không phải identity |

Client có thể gửi `X-Request-Id=admin-approved`; điều đó không biến request thành hành động của admin. Server có thể tạo correlation ID nội bộ hoặc lưu client request ID như metadata untrusted.

### Trace context cũng có thể bị giả

Trace headers từ bên ngoài có thể chứa dữ liệu tùy ý, cardinality lớn hoặc làm nhiễu trace. Hãy validate/normalize theo observability policy. Không ghi raw token hoặc PII vào span attributes. Trace có thể giúp điều tra identity propagation, nhưng **authorization decision phải dựa trên credential/context đã xác minh**, không dựa trên trace metadata.

## 16. Tenant context phải được bind với caller principal

Một user có thể là member của nhiều tenant. `tenantId` trong request URL hoặc header chỉ là **tenant được yêu cầu**, không phải bằng chứng membership.

```text
Minh:
  account = account-24
  tenant A = tp-A-24 / finance_analyst
  tenant B = no active membership

Request:
  GET /tenants/B/invoices/INV-42
```

Gateway hoặc service đầu tiên phải resolve `account-24` có principal active ở tenant B hay không. Nếu không, request bị Deny. Khi propagation, phải mang **tenant principal đã xác minh**, không chỉ `tenantId=B`.

### Mỗi service vẫn kiểm resource tenant

`Billing Service` không được nghĩ `Document Service` đã bind tenant nên có thể bỏ kiểm. Nó cần:

1. Xác minh identity context có tenant principal phù hợp.
2. Load invoice canonical theo tenant + resource ID.
3. Kiểm resource thật thuộc tenant được bind.
4. Kiểm action/object policy tại service đích.

Nếu invoice được chuyển tenant hoặc account bị suspend sau hop trước, service đích phải áp dụng consistency contract tương ứng.

### Không merge role giữa tenants

Không tạo `roles = allRoles(account-24)` rồi gửi sang downstream. Role `finance_analyst` ở tenant A không có hiệu lực ở B. Claims role nếu có phải gắn tenant/scope và freshness; service đích có thể resolve membership hiện hành thay vì tin snapshot dài hạn.

## 17. Resource scope: identity không đủ nếu thiếu object context

Một token nói Minh có `invoice:read` trong tenant A chưa chắc cho phép đọc mọi invoice A. Policy có thể giới hạn:

- Project/cost center cụ thể.
- Invoice do Minh tạo hoặc được phân công.
- Classification/amount/state.
- Customer/vendor relation.
- Purpose, approval hoặc step-up.
- Destination và field projection.

Ví dụ:

```text
subject = tp-A-24
action = invoice:read
resource = INV-42 / tenant-A / project-A1
context = purpose=support_case_704
```

`Billing Service` phải load owner, project, amount, state và classification từ dữ liệu có thẩm quyền. Không coi `resourceId` trong token hoặc header là quyền truy cập; nó chỉ giới hạn/định vị tài nguyên theo contract.

### Scope broad và resource-specific grant

OAuth scope `invoice:read` thường là quyền theo API/resource server. Nếu ứng dụng cần ACL trên từng invoice, cần kiểm thêm object policy hoặc token/authorization grant có resource indicator/constraint phù hợp. **Không suy rằng một scope API đã mô tả đầy đủ mọi ACL nội bộ.**

## 18. Khi nào dùng workload-only identity?

Không phải request nào cũng cần mang human identity. Một số tác vụ thực sự là system-to-system:

| Tác vụ | Principal phù hợp | Quyền cần xét |
| --- | --- | --- |
| Đồng bộ search index từ domain event | `search-indexer` workload | `search:index_document`, field visibility |
| Dọn file hết retention | `retention-worker` | `retention:delete_expired` + legal hold |
| Health check | `health-monitor` | `service:health_read` |
| Tổng hợp metrics kỹ thuật | `metrics-agent` | `metrics:collect` |
| Gửi event settlement đã xác minh | `ledger-worker` | `ledger:record_settlement` |

Nếu tác vụ system principal được quyền xuyên tenant, hãy cấp explicit scope, tách role và audit. Không thêm `system=true` vào user context để bỏ kiểm tra.

### User-initiated không biến thành system task chỉ vì chạy nền

Một export do Minh yêu cầu vẫn là user-initiated job khi chạy trong worker. **Async execution không làm mất authorization của initiator**. Worker có technical privilege cao chỉ là executor; nó phải áp dụng policy user/system đã chọn.

### System event và user event cần handler contract riêng

Không dùng cùng handler với nhánh:

```ts
if (message.initiatorId) {
  authorizeUser(message.initiatorId);
} else {
  allowAsSystem();
}
```

Thiếu `initiatorId` có thể là message lỗi hoặc bị giả, không phải bằng chứng đây là system job. Hãy phân loại message type, source và system grant từ cấu hình server.

## 19. Delegation, impersonation và on-behalf-of

Ba khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Identity cần giữ |
| --- | --- | --- |
| **On-behalf-of** | Service gọi downstream trong context user | User/subject + actor service + scope |
| **Delegation** | Chủ thể trao một tập quyền cụ thể cho delegatee | Delegator + delegatee + grant + scope |
| **Impersonation** | Actor hoạt động dưới effective identity của target theo phiên/policy | Actor thật + effective principal + session |

Một service dùng on-behalf-of không tự có toàn bộ quyền của user. Một delegation grant có thể giới hạn action/object/time. Một phiên impersonation không được xóa actor khỏi audit hoặc cho phép hành động ngoài scope.

### Ví dụ delegation

Lan cấp cho Minh quyền đọc trạng thái invoice INV-42 trong tenant A đến cuối ngày:

```text
delegator = tp-A-17 (Lan)
delegatee = tp-A-24 (Minh)
grant = grant-901
action = invoice:read_status
resource = INV-42
tenant = A
expiresAt = ...
```

Khi Minh gọi `Document Service`, service có thể chuyển grant reference/context sang `Billing Service`. Billing phải resolve grant từ source of truth hoặc verify assertion đáng tin, kiểm scope và expiry. Không tin `delegationId=grant-901` nếu caller chỉ gửi một string.

### Không thay actor bằng delegator

Nếu Minh dùng grant của Lan, actor thật là Minh, delegator là Lan và effective permission được trao theo grant. Audit không được ghi “Lan đọc invoice” nếu Minh là người thực hiện. Nếu sản phẩm có yêu cầu hiển thị hành động “on behalf of Lan”, vẫn phải giữ initiator Minh trong audit nội bộ.

## 20. Service-to-service authorization ở downstream

Một policy có thể kết hợp **service caller permission** và **end-user/resource permission**:

```text
PERMIT =
  AuthenticatedWorkload(document-service)
  AND WorkloadCanInvoke(billing-service, billing:read_status)
  AND VerifiedInitiator(account-24, tp-A-24)
  AND InitiatorCan(invoice:read_status, INV-42)
  AND ResourceTenantMatches(tenant-A)
  AND ContextAndObligationsSatisfied
```

Đây là mô hình minh họa, không phải phép kết hợp chuẩn bắt buộc cho mọi PDP. Một số system action chỉ có workload principal; một số user action yêu cầu cả hai. Điều quan trọng là **service role không thay user permission và user permission không thay service caller permission**.

### Vì sao cần kiểm service caller?

Nếu token của Minh bị lộ, attacker có thể cố gọi trực tiếp `Billing Service`. Nếu Billing chỉ kiểm user token mà không giới hạn workload/method path theo threat model, một client không được phép có thể bypass gateway/service flow. mTLS, audience-bound access token, network policy và method ACL giúp ràng buộc caller.

### Vì sao cần kiểm initiator?

Nếu `document-service` có quyền `billing:read_status` cho tất cả invoice để phục vụ backend, một bug trong Document API có thể truy vấn invoice bất kỳ. Initiator/resource policy giảm nguy cơ **confused deputy**: service không thể dùng technical access của mình để làm mọi thứ user yêu cầu hoặc payload gợi ý.

## 21. PEP/PDP/PIP/PAP trong kiến trúc nhiều service

| Thành phần | Vai trò xuyên microservices |
| --- | --- |
| **PEP** | Mỗi service/method kiểm request trước protected action/response |
| **PDP** | Đánh giá subject/action/resource/context và trả decision |
| **PIP** | Resolve tenant membership, owner, ACL, classification, delegation, state |
| **PAP** | Quản trị policy, role mapping, versions, review và rollout |

Một cách tổ chức:

```mermaid
flowchart TD
  GW["Gateway PEP"] --> DS["Document Service PEP"]
  DS --> BS["Billing Service PEP"]
  DS --> PS["Profile Service PEP"]
  BS --> PDP["Shared PDP"]
  PS --> PDP
  DS --> PDP
  PDP --> PIP["PIP: identity, tenant, ACL, resource"]
  PAP["PAP: policy governance"] --> PDP
```

Gateway có thể kiểm authentication và quyền gọi API; `Billing Service` phải kiểm `billing:read_status` trên invoice; `Profile Service` phải kiểm `user:read_email` trên target user. Một PDP chung giúp nhất quán nhưng **không làm mất trách nhiệm PEP tại service đích**.

### Chia sẻ policy không có nghĩa chia sẻ toàn bộ dữ liệu

Service chỉ cần những attributes cần để quyết định. `Billing Service` không cần biết toàn bộ profile hoặc raw access token của Minh. PIP có thể cung cấp principal ID, tenant, membership status và các thuộc tính được phép; service không nên truyền toàn bộ user object khắp hệ thống.

### Policy version và rollout

Nếu service A dùng policy v13 còn service B dùng v11, cùng context có thể cho kết quả khác. Cần version/compatibility strategy, rollout theo giai đoạn, test cross-service và khả năng từ chối context không tương thích cho action nhạy cảm. Không để token chứa `policyVersion=v13` bị hiểu là service đích đã chạy policy v13 nếu thực tế chưa.

## 22. Claims tối thiểu và data minimization

Caller identity propagation không phải lý do để gửi toàn bộ hồ sơ user qua mọi service.

Một context tối thiểu có thể cần:

- Stable subject/account reference.
- Tenant principal ID và tenant scope đã xác minh.
- Caller workload identity được xác minh độc lập.
- Action/scope hoặc delegation reference cần thiết cho hop.
- Audience, issuer, expiry và integrity metadata.
- Correlation/request ID nội bộ.
- Policy/entitlement revision nếu contract cần.

Không nên truyền mặc định:

- Password, MFA secret, recovery codes, raw cookies.
- Refresh token hoặc toàn bộ access token gốc khi service không cần.
- Toàn bộ role/group list của account ở mọi tenant.
- PII không liên quan, email/phone/address chỉ để tiện debug.
- Toàn bộ request body hoặc tài liệu nhạy cảm trong header.
- Internal risk score hoặc security notes tới service không có quyền.

### Claims càng nhiều, bề mặt rủi ro càng rộng

Mỗi downstream có thể log, cache, trace hoặc lưu context. Một token chứa hàng trăm roles và PII có thể bị lộ tại service vốn chỉ cần kiểm một action. Hãy dùng **minimal claims, narrow audience, short expiry và server-side lookups** cho thuộc tính cần mới nhất.

### Opaque subject reference

Có thể truyền ID nội bộ thay email hoặc tên. Opaque ID không phải anonymization tuyệt đối; nó vẫn có thể liên kết lại với người dùng qua identity store. Hãy bảo vệ quyền truy cập và retention của context như dữ liệu định danh.

## 23. Header propagation và duplicate-header attacks

Các proxy/framework có thể xử lý duplicate headers khác nhau:

```http
X-Authenticated-Actor: account-24
X-Authenticated-Actor: admin
```

Một hop chọn giá trị đầu, hop khác chọn giá trị cuối hoặc nối chuỗi. Điều này tạo cơ hội **identity confusion**.

Biện pháp:

1. Ingress loại bỏ mọi reserved identity headers do client gửi.
2. Gateway tạo một representation canonical, reject duplicates/invalid encodings.
3. Service đích xác minh caller workload và chỉ nhận context từ issuer/peer được tin.
4. Nếu cần integrity xuyên proxy, dùng token/assertion ký thay vì plain headers.
5. Không chuyển header tùy ý từ inbound request sang outbound request.
6. Kiểm header case normalization, whitespace, comma-joining và HTTP/2-to-HTTP/1 translation.

### Forwarded headers không phải identity

`Forwarded`, `X-Forwarded-For`, `X-Forwarded-Host` và client IP giúp xác định đường truyền/risk. Chúng không phải end-user principal. Một proxy phải xóa/ghi lại các trường forwarded theo trust chain; không dùng chúng để gán actor.

## 24. Context propagation trong HTTP, gRPC và RPC

### HTTP

Có thể dùng bearer token dành cho audience đích và mTLS/service identity. Header identity tự thiết kế chỉ dùng nếu trust boundary và integrity được xác định rõ.

### gRPC

Metadata có thể truyền token/assertion, nhưng interceptor cần:

- Xác minh workload caller.
- Xác minh delegated token/audience.
- Tạo immutable verified context cho handler.
- Không tin metadata `x-user-id`, `x-tenant-id` từ peer không được xác thực.
- Enforce method và resource authorization trong domain service.

### RPC nội bộ

Một function call cùng process có thể nhận context object đã verify. Không serialize/deserialize context qua một boundary không đáng tin rồi giữ nguyên nhãn `trusted`. Nếu context đi qua process/network, phải xác minh lại theo contract.

### Ví dụ contract

```text
HTTP/gRPC inbound:
  authenticated peer identity
  + delegated caller context token
  -> verifier
  -> immutable VerifiedCallContext
  -> business handler
```

Transport metadata là **vỏ mang dữ liệu**; chỉ verifier mới có thể tạo trusted context sau khi kiểm credential, issuer, audience, signature, expiry và claims.

## 25. TypeScript: context bất biến sau khi xác minh

Một kiểu dữ liệu có thể phân biệt workload với user principal:

```ts
type VerifiedWorkload = Readonly<{
  kind: "WORKLOAD";
  serviceId: string;
  audience: string;
  certificateThumbprint?: string;
}>;

type VerifiedUserPrincipal = Readonly<{
  kind: "USER";
  accountId: string;
  tenantId: string;
  tenantPrincipalId: string;
  entitlementVersion: number;
}>;

type VerifiedSystemPrincipal = Readonly<{
  kind: "SYSTEM";
  serviceId: string;
  grantId: string;
  tenantScope: readonly string[];
}>;

type VerifiedCallerContext = Readonly<{
  callerWorkload: VerifiedWorkload;
  initiator: VerifiedUserPrincipal | VerifiedSystemPrincipal;
  effectivePrincipalId: string;
  actionScope: readonly string[];
  requestId: string;
  issuedAt: number;
  expiresAt: number;
  delegationGrantId?: string;
  impersonationSessionId?: string;
}>;
```

**TypeScript type không phải security boundary.** Một caller có thể gửi JSON giống hệt type hoặc developer có thể cast tùy tiện. Chỉ một module verifier được phép tạo `VerifiedCallerContext` sau khi xác minh credentials và claims; không deserialize request body trực tiếp thành type này.

### Không dùng object mutable xuyên các tầng

Sau khi tạo trusted context, không để business handler sửa `tenantId`, `initiator`, `actionScope` hoặc `effectivePrincipalId`. Dùng immutable/read-only structures, encapsulate constructor và không expose API kiểu `withAdminRole()` tùy tiện. Nếu cần đổi audience/scope cho hop kế tiếp, yêu cầu token exchange hoặc assertion mới có nguồn xác minh, không mutate claims tại chỗ.

### Tách dữ liệu claim và dữ liệu đã xác minh

Nên phân biệt:

```ts
type UntrustedIdentityClaims = {
  sub?: unknown;
  tenant_id?: unknown;
  scope?: unknown;
  aud?: unknown;
};

type VerifiedIdentity = {
  subjectId: string;
  tenantPrincipalId: string;
  tenantId: string;
  scopes: readonly string[];
  audience: string;
};
```

Hàm verifier phải validate runtime types, signature, issuer, audience, expiry, token type, allowed algorithms, key rotation, tenant membership semantics và scope. **Không dùng TypeScript assertion để thay runtime validation.**

## 26. TypeScript: tạo outbound request theo audience

Một service không nên copy mọi inbound headers sang downstream. Thay vào đó, tạo outbound credentials theo đích:

```ts
async function getInvoiceStatus(
  inbound: VerifiedInboundRequest,
  invoiceId: string
) {
  const invoice = await invoiceRepository.loadPolicyAttributes({
    tenantId: inbound.caller.tenantId,
    invoiceId
  });
  if (!invoice) throw new NotFoundError();

  const decision = parseValidatedDecision(await pdp.evaluate({
    subject: inbound.caller.initiator,
    action: "invoice:read_status",
    resource: {
      id: invoice.id,
      tenantId: invoice.tenantId,
      ownerPrincipalId: invoice.ownerPrincipalId,
      state: invoice.state
    },
    context: { requestId: inbound.requestId }
  }));
  if (decision.effect !== "PERMIT") {
    throw new ForbiddenError();
  }

  const downstreamToken = await tokenExchange.exchange({
    subjectToken: inbound.verifiedUserToken,
    actorCredential: workloadCredentials.forService("document-service"),
    audience: "billing-service",
    requestedScope: ["billing:read_status"],
    tenantPrincipalId: inbound.caller.tenantPrincipalId,
    resourceRef: invoice.id
  });

  return billingClient.getStatus({
    invoiceId: invoice.id,
    tenantId: invoice.tenantId,
    accessToken: downstreamToken
  });
}
```

Đây là **pseudocode**, không phải API của một thư viện OAuth cụ thể. Thứ tự và số lần check tùy contract; token exchange server phải kiểm grant/actor/caller/scope và chỉ phát token phù hợp. `billing-service` vẫn phải xác minh token, workload caller, audience, tenant, invoice canonical và policy tại chính service đó.

### Không lấy invoice ID từ client làm resource proof

Ví dụ trên load invoice theo tenant từ verified context rồi đánh giá policy. Nếu downstream nhận `invoiceId` khác với ID đã được kiểm, có thể xảy ra confused deputy. Outbound request cần bind **resource ID và action đã authorize** hoặc downstream phải tự load/check lại; không để một decision trên INV-42 được dùng cho INV-99.

## 27. Service token và delegated token: contract phải rõ

Một số hệ thống gửi hai credential:

```text
Authorization: Bearer <audience-bound-service-token>
X-Delegated-Context: <signed-user-context>
```

Đây là một pattern, không phải chuẩn header. Service đích cần:

1. Xác minh service token và audience/method permission.
2. Xác minh delegated context do issuer được tin phát.
3. Kiểm delegated context bind với caller workload hiện tại (nếu contract yêu cầu).
4. Kiểm tenant principal, action scope, expiry và delegation chain.
5. Load canonical resource và áp object-level authorization.
6. Không chấp nhận delegated context nếu service caller không được phép dùng context đó.

### Ràng buộc hai credentials với nhau

Nếu kẻ tấn công lấy được delegated context token của Minh và một service token của service khác, không nên ghép chúng tùy ý. Có thể dùng token exchange có actor/client binding, certificate-bound token, sender-constrained token hoặc một signed context gắn với workload audience. **Cách bind cụ thể phụ thuộc profile/hạ tầng**, nhưng phải có threat model cho token substitution.

### Không dùng token của service như delegated context

Client credentials token thường thể hiện workload/client, không phải end user. Nếu `sub=document-service`, service đích không thể tự suy rằng Minh là initiator chỉ vì request có `X-User-Id=Minh`. Cần credential/context user được verify riêng hoặc canonical request/job record.

## 28. Gateway assertion và trust boundary

Gateway có thể phát một signed assertion nội bộ sau khi:

- Xác thực user token/session.
- Resolve active tenant principal.
- Kiểm request-level action nếu gateway chịu trách nhiệm.
- Gắn request ID và provenance.
- Xóa untrusted identity headers.

Service đích vẫn phải kiểm assertion audience, issuer, signature, expiry, tenant principal semantics và caller workload. Nếu service được expose trực tiếp, nó không được bỏ qua verifier chỉ vì “normally requests come through gateway”.

### Gateway không nên ký dữ liệu chưa kiểm

Một lỗi thường gặp:

```text
client sends X-Tenant-ID: tenant-B
gateway signs the received header as verifiedTenant
service trusts signed tenant-B
```

Chữ ký hợp lệ nhưng nguồn claim sai. Gateway phải resolve membership từ identity store và bind tenant principal; **ký một input không đáng tin không biến nó thành fact đáng tin**.

### Gateway policy và downstream policy

Gateway phù hợp để:

- Authentication và coarse-grained API access.
- Rate limiting, request size, route/method allowlist.
- Xóa spoofed headers và tạo trace context.
- Token exchange/identity assertion theo trust contract.

Service đích phù hợp để:

- Resource-specific action authorization.
- Tenant/object/ownership/relationship checks.
- Field-level privacy và state machine.
- Domain obligations, SoD và side-effect enforcement.

Có thể chia trách nhiệm khác đi, nhưng phải chỉ rõ **điểm nào là final PEP** cho từng business action và làm sao không bypass nó.

## 29. Fan-out và parallel calls: một actor, nhiều resource decisions

Một `Dashboard Service` có thể gọi song song:

```text
Dashboard
  -> Billing Service (invoice status)
  -> Profile Service (display name)
  -> Project Service (project summary)
  -> Audit Service (recent activity)
```

Không phải mọi downstream đều cần cùng scope. Hãy exchange token/context **theo audience và action**:

| Downstream | Scope/action cần | Dữ liệu không nên tự động cấp |
| --- | --- | --- |
| Billing | `billing:read_status` | Payment instrument/token |
| Profile | `user:read_display_name` | Email, phone, recovery data |
| Project | `project:read_summary` | Member list/secret settings |
| Audit | `audit:read_activity` | Raw security logs, credentials |

### Fan-out không tạo union quyền

Không lấy quyền rộng nhất từ các downstream rồi gộp thành một token tổng quyền cho cả fan-out. Mỗi call cần **narrow audience + scope**, cùng actor/tenant provenance. Nếu một service trả field sensitive, response aggregation layer vẫn phải enforce projection/authorization trước khi trả cho user.

### Partial failure

Nếu Billing Permit nhưng Audit Deny/timeout, Dashboard có thể trả phần Billing theo product contract nếu không có obligation bắt buộc giữa hai phần. Không nên vì một downstream lỗi mà mặc định cho phép field của nó; cũng không nhất thiết biến mọi Deny thành fail toàn bộ request nếu phần dữ liệu còn lại độc lập. Quyết định này phải rõ và được audit.

## 30. Batching, retries và service callbacks

Một service có thể gọi downstream theo batch:

```text
Billing.GetStatuses([INV-42, INV-43, INV-99])
```

Không dùng một Permit trên INV-42 cho toàn batch. Downstream phải:

- Xác thực caller và delegated context.
- Resolve tenant/resource canonical cho từng invoice.
- Kiểm action/object policy từng item hoặc batch decision có semantics tương đương.
- Trả kết quả theo item mà không leak metadata của item bị Deny.
- Giữ đúng mapping ID/order để không gắn kết quả invoice A vào B.

### Retry

Retry có thể xảy ra sau khi actor bị revoke hoặc resource đổi owner/state. Không dùng cached Permit ban đầu vô thời hạn. Với GET idempotent vẫn cần re-evaluate theo freshness policy; với mutation, cần idempotency key, expected version và state guard.

### Callback

Khi `Billing Service` callback sang `Document Service`, caller trực tiếp bây giờ là `billing-service`, không còn là `document-service`. Nếu callback thực hiện action thay user, cần propagation/delegation context được ràng buộc và verify; không tái dùng header cũ hoặc tin `originalCaller` do callback tự khai.

## 31. Asynchronous handoff: HTTP request chuyển thành job

Khi một request tạo job bất đồng bộ, propagation không nên chỉ copy raw access token vào queue:

```text
HTTP request:
  verified actor + tenant principal + action/resource
      |
      v
canonical job record:
  initiator, scope, purpose, expiry, grant reference
      |
      v
message:
  jobId + tenant-bound reference + revision
      |
      v
worker:
  authenticated workload + load canonical job
  + reauthorize according to execution contract
```

Job record phải được tạo từ trusted context, có state/version/expiry và audit. Message payload là phương tiện đánh thức worker, không nên trở thành một **bearer authorization object** chứa quyền rộng.

### Khi nào snapshot authorization được phép?

Một workflow đã được phê duyệt có thể có intent độc lập với quyền hiện tại của initiator, ví dụ một giao dịch đã được maker-checker hoàn tất. Khi đó job có thể tiếp tục nếu:

- Approval record canonical, immutable và gắn action/resource/amount/tenant.
- Policy cho phép intent tồn tại sau thay đổi role hoặc session.
- Có expiry, cancellation và revocation semantics.
- Commit kiểm expected state/version, không mở rộng scope.
- Audit giữ initiator, approver, executor và bằng chứng.

Nếu không có contract như vậy, **đừng coi token/claims snapshot lúc enqueue là quyền hiện tại**.

## 32. Service mesh và application context: phối hợp đúng

Service mesh có thể cung cấp:

- Workload certificates và peer identity.
- mTLS tự động giữa services.
- Authorization policy ở L4/L7 cho service/method/path.
- Telemetry và tracing.

Application vẫn cần:

- End-user/initiator context đã verify.
- Tenant principal và resource attributes.
- Action semantics và object-level permission.
- Business state/SoD/approval.
- Field-level filtering và obligations.

### Mesh identity không nên bị nhầm với application subject

Ví dụ SPIFFE ID `spiffe://prod/ns/finance/sa/billing` xác định workload trong trust domain. Nó không tự chứa membership của Minh ở tenant A. Nếu mesh policy cho `document` gọi `billing`, ứng dụng Billing vẫn phải hỏi **request cụ thể này có được phép đọc INV-42 không?**

### Sidecar/proxy có thể trở thành trusted identity issuer

Nếu application nhận header đã được sidecar thêm, phải chứng minh:

- Sidecar xóa header client giả.
- App chỉ nhận traffic qua sidecar/peer được tin.
- Identity assertion có integrity hoặc transport boundary phù hợp.
- Không có direct port/alternate path bypass proxy.
- Config rollout không vô tình disable auth policy.

Không dựa vào giả định deployment; kiểm bằng network policy, listener config, certificate validation và integration tests.

## 33. Token expiry, revocation và entitlement freshness

Caller identity có thể được xác minh đúng tại t1 nhưng không còn hợp lệ tại t2:

```text
t1: Minh có membership tenant A và billing:read_status.
t2: Admin revoke membership hoặc account bị suspend.
t3: Document Service dùng token cũ gọi Billing.
```

Service đích phải áp dụng revocation contract phù hợp:

| Cơ chế | Đặc điểm | Hạn chế |
| --- | --- | --- |
| Short-lived token | Giới hạn cửa sổ stale | Không thu hồi tức thì trước expiry |
| Token introspection | Có thể kiểm trạng thái hiện tại | Phụ thuộc availability/latency và cache |
| Entitlement/session version | Phát hiện claim/version cũ | Cần version source và propagation |
| Revocation event/cache invalidation | Nhanh nếu delivery tin cậy | Event loss/order/consumer lag |
| Online PDP/PIP check | Quyết định theo policy hiện hành | Phụ thuộc service và consistency |

Không có một cơ chế hoàn hảo cho mọi hệ thống. Chọn theo risk và SLA; phải biết **khoảng trễ tối đa** quyền đã revoke vẫn có thể được chấp nhận. Với action nhạy cảm, cần online recheck hoặc fencing gần commit/release.

### Expiry không giải quyết mọi revocation

Token chưa hết hạn không đồng nghĩa membership còn active. Token hết hạn cũng không tự hủy một request đã Permit và đang chạy. Cần định nghĩa thời điểm authorization decision có hiệu lực, commit semantics và in-flight request handling.

### Clock skew và time validation

Verifier cần clock synchronization và một clock-skew policy có giới hạn. Không chấp nhận token sống quá lâu vì cấu hình leeway rộng. Kiểm `iat`, `nbf`, `exp` theo contract; không tự tính expiry từ header client.

## 34. Replay, sender constraint và token theft

Một bearer token bị lấy cắp có thể được replay bởi bất kỳ bên nào giữ token trong thời hạn hợp lệ. Rủi ro tăng khi token được forward qua nhiều services/logs.

Biện pháp có thể dùng:

- TLS/mTLS và audience restriction.
- Token ngắn hạn, scope hẹp.
- Sender-constrained tokens như certificate-bound hoặc proof-of-possession theo profile/hạ tầng hỗ trợ.
- Không log token, không để token trong URL, queue payload hoặc exception.
- `jti`/nonce/replay cache khi contract yêu cầu single-use assertion.
- Rotation/revocation và incident response cho key/credential compromise.
- Bind token/assertion với caller workload/audience để giảm substitution.

### Không phải mọi access token đều single-use

Nhiều access tokens là bearer credential có thể dùng lặp trong thời gian hiệu lực. Không giả định `jti` tự ngăn replay nếu service không lưu/truy vấn replay state. Nếu token được thiết kế reusable, phải dựa vào scope/audience/expiry/sender constraint và authorization mỗi lần.

### Token trong logs và traces

HTTP instrumentation đôi khi tự capture Authorization headers. Phải cấu hình redaction ở gateway, service, tracing agent, APM, error tracker và debug logs. Không chỉ xóa token trong application logger mà bỏ quên proxy/access logs.

## 35. Fail closed và xử lý lỗi propagation

Service đích phải phân biệt lỗi:

| Tình huống | Hành vi |
| --- | --- |
| Không có workload authentication | Reject caller |
| Token issuer/audience sai | Reject token |
| Identity context signature sai | Reject context |
| Tenant principal không active | Deny |
| Actor chain không hợp lệ | Deny hoặc reject delegation |
| Scope không bao gồm action | Deny |
| Resource tenant/owner không khớp | Deny |
| PDP/PIP timeout | Fail closed cho protected action |
| Claim bắt buộc thiếu/malformed | Reject, không tự default Allow |
| Policy version không tương thích | Re-evaluate hoặc fail closed theo contract |
| Context quá hạn/replay | Reject |
| Obligations không thể thực thi | Không phát data/side effect |

Không nhất thiết mọi lỗi trả cùng HTTP status. Token/authentication lỗi có thể là `401`; authenticated caller thiếu quyền có thể là `403`; PDP outage có thể là `503`. Điểm bất biến: **không có Permit hợp lệ thì không thực thi protected operation**.

### Không fallback sang service admin

Một anti-pattern:

```ts
try {
  return await delegatedClient.getInvoice(ctx);
} catch {
  // SAI: fallback bằng admin token để request vẫn thành công.
  return await adminClient.getInvoice(ctx.invoiceId);
}
```

Nếu delegated authorization thất bại hoặc dependency lỗi, fallback admin có thể biến outage thành privilege escalation. Một system recovery path phải là **workflow đặc biệt**, được phê duyệt, giới hạn, giám sát và audit riêng; không tự chạy ngầm trong catch block.

## 36. Rego v1 minh họa authorization tại service đích

Một policy **Rego v1** có thể kết hợp workload caller, user initiator và resource:

```rego
package microservices.billing

import rego.v1

default allow := false

trusted_workload if {
  input.workload.authenticated == true
  input.workload.service_id == "document-service"
  input.workload.audience == "billing-service"
  input.workload.allowed_methods[_] == "billing:read_status"
}

trusted_user if {
  input.initiator.kind == "USER"
  input.initiator.account_active == true
  input.initiator.tenant_membership_active == true
  input.initiator.tenant_id == input.resource.tenant_id
}

valid_resource if {
  input.resource.type == "invoice"
  input.resource.state != "DELETED"
  input.resource.project_scope_verified == true
}

user_permission if {
  input.action == "billing:read_status"
  input.initiator.can_read_this_invoice == true
}

allow if {
  trusted_workload
  trusted_user
  valid_resource
  user_permission
  input.context.identity_context_verified == true
  input.context.policy_obligations_supported == true
}
```

Đây là **policy minh họa**, không phải policy production hoàn chỉnh. Các cờ `authenticated`, `tenant_membership_active`, `project_scope_verified`, `can_read_this_invoice` phải đến từ verifier/PIP đáng tin; không lấy trực tiếp từ header/body. Policy thật cần kiểm issuer/key/audience/expiry, resource owner/ACL, explicit deny, classification, SoD, delegation, policy version và obligations theo nghiệp vụ.

### Policy workload-only cần riêng

Một health check có thể chỉ cần:

```text
subject = health-monitor workload
action = service:health_read
resource = billing-service health state
```

Không ép phải có human initiator cho mọi system operation. Nhưng **thiếu initiator trong một request vốn yêu cầu user context không được tự động biến thành workload-only**.

### PDP errors và decision semantics

PEP phải phân biệt `PERMIT`, `DENY`, `NOT_APPLICABLE`, `INDETERMINATE` và lỗi kết nối theo contract thực tế. Không dùng logic kiểu `if (decision !== DENY) allow`; chỉ một Permit hợp lệ đúng subject/action/resource/context mới cho thực thi.

## 37. Audit xuyên microservices: giữ actor và caller theo từng hop

Một audit event ở Billing Service có thể ghi:

```json
{
  "eventType": "service_action_authorized",
  "requestId": "req-501",
  "traceId": "trace-901",
  "directCallerServiceId": "document-service",
  "executorServiceId": "billing-service",
  "initiatorAccountId": "account-24",
  "tenantPrincipalId": "tp-A-24",
  "effectivePrincipalId": "tp-A-24",
  "tenantId": "tenant-A",
  "action": "billing:read_status",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "audience": "billing-service",
  "policyVersion": "billing-authz-v8",
  "decision": "PERMIT",
  "enforcementOutcome": "DATA_RETURNED"
}
```

Đây là **format minh họa**. Các field cần thiết phụ thuộc hệ thống; không nhất thiết lưu toàn bộ actor chain ở mọi event nếu có reference immutable tới chain record. Nhưng audit phải trả lời được:

- Workload nào gọi trực tiếp?
- Actor/initiator gốc là ai (nếu có)?
- Tenant principal/effective principal nào được áp dụng?
- Action/resource nào đã được quyết định?
- Token/assertion audience và policy revision nào liên quan?
- Service đích đã Permit/Deny và thực tế có side effect/data release không?
- Request/job/trace nào nối được các hop?

### Không ghi một actor giả duy nhất

Không ghi `userId=document-service` nếu đó là service principal, cũng không ghi `userId=Minh` làm mất caller workload. Hãy dùng các trường có tên rõ như `directCallerServiceId`, `initiatorAccountId`, `effectivePrincipalId`, `executorServiceId`.

### Decision và enforcement outcome

Một log `decision=PERMIT` không chứng minh DB đã commit; một log `decision=DENY` không chứng minh không có data release nếu service gọi downstream trước khi check. Ghi outcome như `NOT_EXECUTED`, `DB_COMMITTED`, `DATA_RETURNED`, `ARTIFACT_PUBLISHED`, `EXTERNAL_CALL_COMPLETED` theo contract.

### Correlation ID không thay identity

Trace ID giúp nối gateway, service A, service B và database spans. Không dùng trace ID để quyết định actor hoặc tenant. Nếu request ID đến từ client, lưu riêng `clientRequestId` và cấp `internalRequestId` do server tạo để tránh collision/forgery.

## 38. Privacy, data minimization và bảo vệ credential

Caller context có thể chứa thông tin định danh, tenant membership và quyền nhạy cảm. Mỗi hop tăng số nơi có thể:

- Log token/header.
- Ghi payload vào queue retention.
- Cache claims hoặc decision.
- Đưa claims vào trace/span attributes.
- Gửi error report ra hệ thống observability.
- Persist message/job để retry hoặc điều tra.

### Quy tắc bảo vệ

- Không log raw access token, refresh token, client secret, private key, cookie, MFA secret.
- Redact Authorization và delegated-context headers ở gateway, proxy, APM và error tracker.
- Không truyền PII không cần thiết; dùng stable internal IDs khi phù hợp.
- Mã hóa message/job stores và giới hạn quyền đọc payload.
- Tách quyền xem audit, xem payload, replay message và quản trị credentials.
- Đặt retention/expiry cho assertion, job metadata, trace và audit theo policy.
- Không để token trong URL, exception message, SQL log hoặc shell output.
- Key rotation, issuer allowlist, audience allowlist và incident response phải được vận hành.

### Signed context vẫn là dữ liệu nhạy cảm

Chữ ký bảo vệ integrity, không bảo vệ confidentiality. Nếu assertion chứa account ID, tenant, delegation hoặc risk attributes, cần transport encryption, access controls, hạn dùng và redaction. Một signed JWT có thể được đọc bởi bất kỳ ai có payload nếu không mã hóa; **không nhét secrets vào claims chỉ vì token đã ký**.

### Data minimization không được xóa accountability

Có thể chỉ truyền actor ID và tenant principal ID thay vì email/phone. Nhưng nếu cần truy trách nhiệm, phải giữ một mapping đáng tin để auditor có quyền xác định actor thực. Pseudonymous ID không đồng nghĩa không thể truy vết; hãy bảo vệ mapping và audit.

## 39. Cache và context propagation

Các service có thể cache:

- JWKS/public keys để verify token.
- Token introspection results.
- Tenant membership/role attributes.
- PDP decisions.
- Resource attributes.
- User/profile projections.

Mỗi loại cache có freshness và rủi ro riêng. **Không cache một quyết định Allow chỉ theo user ID**:

```text
Sai:
  cache["account-24"] = true

Cần phân biệt ít nhất:
  caller workload
  + initiator / tenant principal
  + effective principal / delegation
  + audience + action
  + resource + tenant
  + relevant context
  + policy / entitlement / resource versions
```

Không phải tất cả yếu tố phải nằm trong key nếu có invalidation/version validation đáng tin; nhưng mọi thuộc tính có thể làm đổi decision phải được phản ánh. Cache `billing:read_status` trên INV-42 không được dùng cho `billing:approve` hoặc INV-99.

### Cache context khác cache decision

Cache một verified token hoặc keyset không đồng nghĩa cache quyền. Nếu membership đã revoke, token signature vẫn có thể verify nhưng current authorization phải thay đổi theo SLA. Không tái sử dụng user context của request trước trong singleton HTTP/gRPC client nếu client không reset per-request metadata.

### Connection pool và thread-local context

Trong async runtimes, request context có thể bị rò qua:

- Shared mutable headers trên HTTP client.
- Thread-local/async-local context không được clear.
- Reused gRPC metadata builder.
- Singleton DataLoader/cache.
- Background callback chạy sau khi request context kết thúc.

Hãy tạo outbound request context immutable theo từng call, không sửa một shared client default header thành `X-User-Id` rồi để request khác dùng lại. Kiểm concurrency bằng hai users/tenants gọi song song.

## 40. Fan-out, async context và thread boundaries

Một service có thể spawn background task:

```ts
async function createOrder(ctx: VerifiedCallerContext, input: OrderInput) {
  const order = await orders.createAuthorized(ctx, input);

  queue.enqueue({
    orderId: order.id,
    tenantId: ctx.initiator.kind === "USER"
      ? ctx.initiator.tenantId
      : ctx.initiator.tenantScope[0],
    initiatorRef: ctx.initiator,
    correlationId: ctx.requestId
  });

  return order;
}
```

Đây chỉ là pseudocode. Không serialize toàn bộ `VerifiedCallerContext` như credential; nên tạo canonical job record và message reference theo contract. Nhánh system principal ở ví dụ cũng cần tenant selection logic riêng, không dùng phần tử đầu tiên của tenant scope như cách chọn tenant production.

### Context mất khi chạy nền

Một background task có thể chạy sau khi HTTP request đã kết thúc. Không dựa vào ambient request context hoặc global `currentUser`; lưu initiator/effective principal/tenant/action/purpose có kiểm soát trong canonical job. Consumer xác thực workload của chính nó và resolve lại context theo policy.

### Không truyền token raw qua queue nếu không cần

Queue có retention, DLQ, replication và nhiều consumer/operator có thể đọc. Lưu raw bearer token khiến credential có thể sống lâu hơn dự kiến và khó revoke. Thường tốt hơn lưu job ID + actor/scope references và dùng authorization server hoặc canonical job lookup để resolve context mới. Nếu bắt buộc lưu token, cần encryption, short expiry, access controls, redaction và lifecycle chặt chẽ.

## 41. Propagation trong hệ thống đa vùng và nhiều trust domain

Microservices có thể chạy ở nhiều cluster, cloud account hoặc region. Không phải mọi trust domain đều được quyền xác minh cùng issuer/workload:

- Mỗi domain có trust anchors và issuer allowlist.
- Audience phải xác định đúng service/resource server ở domain đích.
- Workload identity cần mapping có kiểm soát giữa cluster/region.
- Tenant/resource data residency và policy jurisdiction phải được xét.
- Clock synchronization/key rotation/revocation propagation có thể khác nhau.
- Token exchange server cần biết actor/caller được tin trong trust domain nào.

### Không mở trust toàn cục

Nếu một service ở staging có thể phát identity assertion được production tin, staging compromise có thể trở thành production identity compromise. Tách issuer, keys, audience, service principals, network path và secrets theo environment. Không dùng wildcard issuer/audience chỉ để giảm cấu hình.

### Cross-domain delegation

Nếu một partner service được phép gọi nội bộ thay user, cần explicit trust agreement: partner workload identity, subject mapping, tenant mapping, allowed actions, expiry, consent/delegation evidence, audit và revocation. Một email hoặc `X-Partner-User` không phải identity proof.

### Resource ownership không chuyển theo token

Khi service đích resolve resource, nó phải dùng source of truth thuộc domain chịu trách nhiệm. Token do domain A phát không thể ép domain B chấp nhận `ownerId` hoặc classification do A tự khai nếu B có canonical record khác.

## 42. Những anti-pattern thường gặp

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| **Tin X-User-Id từ client** | Caller tự chọn actor/admin | Ingress strip/overwrite; verify token/assertion |
| **Chỉ dùng mTLS** | Biết workload nhưng không biết initiator | Kết hợp workload authn và business context |
| **Forward mọi inbound headers** | Rò cookie/token, duplicate identity | Allowlist headers và tạo outbound context riêng |
| **Một admin service token cho mọi hop** | Confused deputy, blast radius lớn | Workload identity riêng, scope hẹp, token exchange |
| **Dùng audience wildcard** | Token dùng ở service ngoài intended target | Audience-bound token, verifier exact |
| **Đổi sub/aud bằng decode/encode** | Service tự giả token/issuer | Token exchange bởi authorization server |
| **Gộp roles mọi tenant** | Cross-tenant privilege escalation | Resolve tenant principal theo tenant |
| **Tin gateway đã authorize** | Downstream bỏ object/action checks | PEP tại service đích |
| **Truyền Boolean isAuthorized** | Không bind subject/action/resource/version | Decision evidence có scope và verify hoặc PDP check mới |
| **Gộp actor với caller service** | Mất accountability và nhầm quyền | Ghi direct caller, initiator, executor riêng |
| **Gộp initiator với effective principal** | Delegation/impersonation sai attribution | Giữ delegator/delegatee/actor/effective |
| **Dùng trace ID làm principal** | Trace ID không phải credential | Chỉ dùng credential đã verify |
| **Ký tenant header chưa kiểm** | Signed assertion chứa claim sai | Resolve membership trước khi ký |
| **Tin service name từ env** | Env label có thể giả/misconfigure | Verify workload credential |
| **Forward raw token tới mọi service** | Token leakage, audience/scope sai | Token exchange/minimal claims |
| **Service A có quyền rộng thay user** | Confused deputy tại B | Kiểm cả service method và initiator/object |
| **System fallback khi thiếu user** | Request lỗi biến thành privileged task | System principal/action riêng, không auto fallback |
| **Cache Allow chỉ theo user** | Reuse khác tenant/action/resource | Key/version/invalidation đủ context |
| **Không xử lý revoke** | Token/grant stale vẫn được dùng | TTL, introspection, version/fencing |
| **Context mutable/shared** | Request A ghi đè identity request B | Immutable per-call context |
| **Tin callback originalCaller** | Callback tự khai chain | Authenticate caller trực tiếp + signed context |
| **Đẩy raw token vào queue** | Credential lưu lâu trong retention/DLQ | Canonical job reference, re-resolve |
| **Không audit từng hop** | Không truy được service nào làm gì | Correlation + identity provenance + outcome |
| **Log raw Authorization** | Credential bị lộ qua APM/logs | Redaction ở mọi tầng |
| **Gateway public headers duplicate** | Proxy chọn identity khác nhau | Reject duplicate, canonical parsing |
| **Downstream tin internal network** | SSRF/compromised service có thể gọi | mTLS + service ACL + application PEP |
| **Role claim stale là current** | Revoked permission vẫn có hiệu lực | Entitlement freshness check |
| **One Permit for all fan-out** | Scope Billing dùng cho Profile/Audit | Audience/action-specific decision |
| **Retry dùng decision cũ** | Quyền/resource đã đổi | Reauthorize theo retry/commit contract |
| **Không kiểm resource canonical** | ID/tenant do upstream tự khai | Load resource từ domain source of truth |

## 43. Ma trận kiểm thử bảo mật Propagate caller identity

### Dữ liệu và topology kiểm thử

- Tenant A: Minh `account-24` / `tp-A-24`, role finance analyst, có quyền đọc trạng thái INV-42.
- Tenant A: Lan `account-17` / `tp-A-17`, owner INV-42; một invoice khác INV-43 thuộc project mà Minh không được truy cập.
- Tenant B: INV-99 và principal khác; Minh không có membership.
- Gateway, Order/Document Service, Billing Service, Profile Service, Audit Service và một workload-only indexer.
- Workload principals có credential/audience khác nhau; có authorization server/token exchange, JWKS, mTLS, PDP/PIP, cache và revocation event.
- Test có thể giả lập direct service access, header spoof, duplicate headers, token replay, wrong audience, stale entitlement, policy mismatch, concurrent requests và downstream failure.

| Ca | Tình huống | Kỳ vọng |
| --- | --- | --- |
| 1 | Gateway xác thực token user Minh hợp lệ | Tạo actor context từ verified claims |
| 2 | Client tự gửi `X-User-Id=admin` | Ingress strip/overwrite, không nhận admin |
| 3 | Client tự gửi `X-Tenant-Id=tenant-B` | Không thành membership B |
| 4 | Client gửi `X-Role=super_admin` | Không nâng role |
| 5 | Client gửi duplicate identity headers | Reject hoặc canonicalize an toàn |
| 6 | Gateway ký tenant header lấy trực tiếp từ client | Test phát hiện sai nguồn claim |
| 7 | Gateway resolve tenant principal đúng từ identity store | Context bind đúng account/tenant |
| 8 | User không có membership tenant B | Request B bị Deny |
| 9 | User có role finance ở A nhưng gọi invoice B | Không merge role xuyên tenant |
| 10 | Service A dùng mTLS certificate hợp lệ | Xác thực workload thành công |
| 11 | Service không có certificate/trust anchor | Reject |
| 12 | Certificate hết hạn hoặc issuer không tin | Reject |
| 13 | Service A gọi method không được cấp | Service-level authorization Deny |
| 14 | mTLS hợp lệ nhưng user initiator thiếu invoice permission | Business authorization Deny |
| 15 | User có permission nhưng caller service không được gọi method | Service caller Deny |
| 16 | Token audience dành cho gateway gửi tới Billing | Billing reject wrong audience |
| 17 | Token audience dành cho Billing gửi tới Audit | Audit reject |
| 18 | Token signature sai | Reject |
| 19 | Token issuer không nằm allowlist | Reject |
| 20 | Token algorithm không được phép | Reject |
| 21 | Token hết hạn/nbf chưa tới | Reject |
| 22 | Token subject/actor claims malformed | Reject, không default |
| 23 | Service decode rồi sửa scope/aud mà không ký issuer | Signature validation fail |
| 24 | Token exchange với client/service caller hợp lệ | Cấp token audience/scope hẹp |
| 25 | Token exchange xin scope rộng hơn grant | Authorization server Deny |
| 26 | Token exchange bind nhầm actor service | Reject token substitution |
| 27 | Delegated context đúng actor nhưng audience sai | Reject |
| 28 | Delegated context đúng audience nhưng service caller sai binding | Reject theo trust contract |
| 29 | Workload token hợp lệ, thiếu delegated user context cho user action | Deny |
| 30 | User token hợp lệ nhưng caller workload không được phép | Deny |
| 31 | Signed assertion chữ ký hợp lệ và issuer/aud đúng | Có thể tạo verified context |
| 32 | Assertion bị sửa tenant/subject | Signature validation fail |
| 33 | Assertion signed nhưng tenant claim lấy từ input sai | PIP/canonical membership check Deny |
| 34 | Assertion bị replay theo jti single-use contract | Reject duplicate |
| 35 | Assertion hết hạn | Reject |
| 36 | Assertion dùng cho service audience khác | Reject |
| 37 | Header plain text đến từ caller trực tiếp không tin | Không coi là trusted identity |
| 38 | Direct service port bypass gateway | Service đích vẫn authenticate/authorize |
| 39 | Gateway strips spoofed header rồi tạo trusted context | Context được verify đúng |
| 40 | Proxy nối duplicate headers thành comma-separated value | Parser reject/normalize theo contract |
| 41 | HTTP/2-to-HTTP/1 header normalization làm identity đổi | Integration test phát hiện mismatch |
| 42 | gRPC metadata có fake user/tenant | Interceptor không tin metadata unverified |
| 43 | gRPC caller hợp lệ nhưng method không được cấp | Permission denied |
| 44 | Callback từ Billing có workload identity riêng | Audit caller trực tiếp là Billing |
| 45 | Callback tự khai originalCaller=Gateway | Không tin nếu thiếu verified chain |
| 46 | Context qua nhiều hops giữ actor gốc | Actor không bị thay bằng service |
| 47 | Service trung gian tự nâng scope | Token exchange/PDP chặn |
| 48 | Service trung gian đổi effective principal thành admin | Deny; không sửa context |
| 49 | Resource INV-42 thuộc tenant A, context tenant B | Deny cross-tenant |
| 50 | User có invoice:read nhưng không có ACL trên INV-43 | Deny object-level |
| 51 | Scope billing:read_status dùng cho billing:approve | Không tái sử dụng scope |
| 52 | Permit trên INV-42 dùng cho INV-99 | Không tái sử dụng resource decision |
| 53 | User mất membership sau token issue | Revocation theo SLA |
| 54 | Token còn hạn nhưng entitlement version cũ | Recheck/reject |
| 55 | Revocation event bị consumer lag | Online freshness/TTL giữ SLA |
| 56 | PDP timeout ở Billing | Fail closed, không data release |
| 57 | PIP thiếu resource owner/classification | Không suy Allow |
| 58 | Policy version không tương thích giữa services | Re-evaluate/fail closed |
| 59 | Delegation grant hết hạn trước downstream call | Deny |
| 60 | Delegation chain ancestor bị revoke | Deny theo grant semantics |
| 61 | Impersonation session hết hạn | Không tiếp tục on-behalf-of |
| 62 | Actor thực Minh, effective principal Lan | Audit giữ cả hai |
| 63 | System job không có human initiator nhưng có grant riêng | Xử lý theo system policy |
| 64 | User request thiếu initiator bị coi là system | Test fail, không fallback |
| 65 | Fan-out Billing token được gửi sang Profile | Wrong audience/scope reject |
| 66 | Fan-out dùng một broad token cho mọi service | Test phát hiện scope overreach |
| 67 | Profile chỉ được displayName nhưng trả email | Field projection Deny/redact |
| 68 | Aggregator trả field từ downstream mà user không được đọc | Response-level policy chặn |
| 69 | Batch gồm INV-42 được phép và INV-99 bị cấm | Per-item decisions, không leak |
| 70 | Concurrent requests dùng chung mutable user header | Không identity cross-contamination |
| 71 | HTTP client giữ Authorization header từ request trước | Không reuse credential sai |
| 72 | gRPC metadata builder dùng chung giữa tenants | Không rò context |
| 73 | Background task chạy sau request end | Dùng canonical job context, không ambient user |
| 74 | Queue message chứa raw bearer token | Không lưu/hoặc bảo vệ theo policy; ưu tiên job ref |
| 75 | Retry sau role revoke | Reauthorize hoặc approved intent contract |
| 76 | Resource owner/state đổi giữa check và commit | Recheck/version fencing |
| 77 | Trace ID giả mạo chứa text admin-approved | Không ảnh hưởng authorization |
| 78 | Trace/APM thu Authorization header | Redaction kiểm tra |
| 79 | Audit chỉ ghi document-service, không ghi initiator | Provenance gap được phát hiện |
| 80 | Service dùng admin token fallback khi PDP lỗi | Test fail, không có privileged side effect |

### Kiểm cả kết quả và side effect

Với mỗi ca Deny, không dừng ở status code. Xác minh:

- Downstream database không đọc/trả dữ liệu trái quyền.
- Không có mutation, payment, role change hoặc artifact trái quyền.
- Không có queue message, callback hoặc notification ngoài ý muốn.
- Cache không giữ decision/context stale cho request kế tiếp.
- Audit ghi direct caller, initiator/effective principal, tenant, action/resource và outcome.
- Logs/traces không chứa raw token, cookie hoặc PII không cần thiết.

Test cần chạy hai requests khác actor/tenant đồng thời để phát hiện shared-context bugs. Mock PDP trả Deny không đủ nếu một code path khác gọi repository hoặc admin client trực tiếp.

## 44. Property-based invariants cho identity propagation

```text
Invariant 1 — Workload authentication:
  Mỗi service-to-service hop có protected operation
  => direct caller workload được xác thực.

Invariant 2 — Audience:
  Token/assertion aud != receiving service
  => không chấp nhận context.

Invariant 3 — End-user provenance:
  User-initiated operation
  => initiator được resolve từ verified source,
     không từ untrusted header/body.

Invariant 4 — Identity separation:
  directCallerService != originalActor semantics;
  không ghi đè một danh tính bằng danh tính còn lại.

Invariant 5 — Tenant binding:
  Tenant principal phải thuộc tenant được yêu cầu
  và resource tenant phải khớp policy.

Invariant 6 — Least privilege:
  Outbound audience/scope không rộng hơn grant/need
  của hop tiếp theo.

Invariant 7 — No self-issued privilege:
  Service không thể tự sửa sub, aud, scope,
  effective principal hoặc role claim mà không có issuer.

Invariant 8 — Per-hop enforcement:
  Upstream Permit không tự tạo Permit cho
  action/resource khác tại downstream.

Invariant 9 — Object scope:
  Permission trên INV-42 không suy ra permission trên INV-99.

Invariant 10 — Delegation:
  On-behalf-of/delegation phải giữ actor, delegator,
  delegatee, grant, scope, expiry và revocation semantics.

Invariant 11 — System principal:
  Missing user context không tự fallback thành system admin.

Invariant 12 — Fail closed:
  Identity/PDP/PIP/tenant/context verification lỗi
  => protected side effects == 0.

Invariant 13 — Freshness:
  Role/grant/membership/token bị revoke
  => không dùng stale authorization vượt SLA.

Invariant 14 — Context isolation:
  Request A không thể dùng headers/context/cache
  của request B dù chạy song song cùng process.

Invariant 15 — No credential leakage:
  Raw tokens/secrets không xuất hiện trong logs,
  traces, URLs, errors hoặc queue payload ngoài contract.

Invariant 16 — Trace separation:
  trace/request ID không trở thành principal/credential.

Invariant 17 — Audit accountability:
  Protected effect truy được direct caller,
  initiator/effective principal, tenant, action/resource,
  policy decision và enforcement outcome.

Invariant 18 — Downstream field scope:
  Response aggregation chỉ phát fields
  mà caller được phép thấy ở mọi service.

Invariant 19 — Callback integrity:
  Caller chain callback phải được verify;
  original caller không do callback tự khai.

Invariant 20 — Async continuity:
  Background task giữ provenance qua canonical job,
  không dựa ambient request context hoặc raw token lâu hạn.
```

Các invariants này là tiêu chí kiểm thử, không phải policy engine hoàn chỉnh. Một số system action không có human initiator vẫn hợp lệ nếu có system principal/grant riêng; không ép mọi trường hợp phải có user ID. Ngược lại, một user-initiated operation không được chuyển thành system action chỉ vì context bị thiếu.

## 45. Ví dụ integration test: chống giả mạo actor

Các đoạn sau là **Jest/TypeScript pseudocode**; helper phải gọi verifier và service thật trong test environment:

```ts
it("does not trust an actor header supplied by the caller", async () => {
  const response = await testClient
    .asUser("account-24", "tenant-A")
    .get("/internal/invoices/INV-42/status", {
      headers: {
        "X-Authenticated-Actor": "admin",
        "X-Tenant-Principal": "tp-B-admin"
      }
    });

  expect(response.status).not.toBe(200);
  expect(await audit.hasInitiator({
    resourceId: "INV-42",
    initiatorAccountId: "admin"
  })).toBe(false);
});
```

**Kỳ vọng cụ thể phụ thuộc API contract**: gateway có thể strip header và tiếp tục request dưới actor Minh, hoặc reject duplicate/reserved headers. Test phải xác minh actor hiệu lực là account đã authenticated, không chỉ status code.

## 46. Integration test: service token không thay quyền user

```ts
it("does not use workload privilege as the end-user permission", async () => {
  const result = await billingTestClient.callAs({
    workload: "document-service",
    initiator: "viewer-tenant-A",
    action: "billing:read_status",
    resource: "invoice-private-A"
  });

  expectSecurityDenied(result);
  expect(await billingStore.wasRead({
    invoiceId: "invoice-private-A",
    throughPrivilegedPath: true
  })).toBe(false);
  expect(await audit.hasDeniedCaller({
    callerServiceId: "document-service",
    initiatorAccountId: "viewer-tenant-A"
  })).toBe(true);
});
```

Test này giả định policy không cho viewer đọc invoice private. Nếu workload cần đọc dữ liệu cho một system workflow khác, phải tạo **system action riêng** và fixture kiểm grant tương ứng, không dùng quyền rộng của service để lách user permission.

## 47. Integration test: không rò identity giữa requests đồng thời

```ts
it("isolates caller context across concurrent requests", async () => {
  const [a, b] = await Promise.all([
    serviceClient.callAsUser({
      accountId: "account-24",
      tenantId: "tenant-A",
      resourceId: "INV-A"
    }),
    serviceClient.callAsUser({
      accountId: "account-91",
      tenantId: "tenant-B",
      resourceId: "INV-B"
    })
  ]);

  expect(a.audit.initiatorAccountId).toBe("account-24");
  expect(a.audit.tenantId).toBe("tenant-A");
  expect(b.audit.initiatorAccountId).toBe("account-91");
  expect(b.audit.tenantId).toBe("tenant-B");
  expect(a.audit.tenantId).not.toBe(b.audit.tenantId);
});
```

Test cần dùng cùng HTTP/gRPC client pool hoặc cùng worker process như production để bắt lỗi shared mutable headers, global current-user state, async-local leakage và singleton metadata.

## 48. Bài tập tình huống: gateway truyền identity không an toàn

Một hệ thống có:

```ts
async function gateway(req, res) {
  const token = req.headers.authorization;
  const claims = decodeJwtWithoutVerification(token);
  const headers = {
    "X-User-Id": claims.sub,
    "X-Tenant-Id": req.headers["x-tenant-id"],
    "X-Role": claims.role
  };
  return documentService.forward(req, headers);
}

async function documentServiceHandler(req) {
  return billingService.getInvoice({
    invoiceId: req.params.id,
    userId: req.headers["x-user-id"],
    tenantId: req.headers["x-tenant-id"],
    role: req.headers["x-role"]
  });
}

async function billingServiceGetInvoice(input) {
  if (input.role === "admin") {
    return db.invoices.findById(input.invoiceId);
  }
  return db.invoices.findByTenantAndId(
    input.tenantId, input.invoiceId
  );
}
```

### Hãy xác định các lỗi

1. Gateway decode JWT nhưng không verify signature, issuer, audience hoặc expiry.
2. Tenant lấy trực tiếp từ header client.
3. Role claim không được resolve theo tenant principal/freshness.
4. Gateway không xác minh user active hoặc membership tenant.
5. Identity headers không có integrity; caller trực tiếp có thể spoof nếu service exposed.
6. Document Service không xác minh caller workload hoặc trusted gateway.
7. Billing Service tin user/tenant/role plain headers.
8. Role admin bypass object/tenant policy.
9. Lookup theo ID không tenant-bound khi nhánh admin chạy.
10. Không có invoice-level ACL/ABAC/state check.
11. Không phân biệt direct caller service với original initiator.
12. Không kiểm service method permission tại Billing.
13. Không có audit provenance hoặc enforcement outcome.
14. Token/claims có thể bị replay hoặc stale.
15. Không có failure semantics fail-closed cho verifier/PDP.

### Một kiến trúc thay thế

```text
Gateway:
  verify user credential (signature/issuer/aud/exp)
  -> resolve active tenant principal from trusted identity source
  -> authenticate downstream workload path
  -> issue/exchange short-lived audience-bound context

Document Service:
  verify gateway/workload + caller context
  -> load canonical document and tenant
  -> authorize document:read on object
  -> request narrow billing token/context if needed

Billing Service:
  verify direct caller workload and token audience
  -> verify initiator + tenant principal/delegation
  -> load canonical invoice by tenant+ID
  -> authorize billing:read_status on invoice
  -> return minimal allowed fields
  -> audit direct caller + initiator + outcome
```

**Câu hỏi thảo luận:** Nếu Billing Service được phép đọc mọi invoice để phục vụ một nightly reconciliation, có nên dùng cùng quyền với user-initiated request không? Một thiết kế hợp lý dùng **system principal riêng**, action `billing:reconcile`, tenant scope và lịch chạy được phê duyệt, đồng thời giữ user-facing `billing:read_status` policy độc lập.

## 49. Checklist triển khai Propagate caller identity

- Đã định nghĩa rõ **workload caller, end-user actor, initiator, tenant principal, effective principal, delegator, executor và resource owner** chưa?
- Mỗi hop có authentication workload/service riêng, audience và method permission không?
- Service đích có xác minh issuer, signature, algorithm/key, audience, token type, expiry và claims schema không?
- Token exchange/on-behalf-of có bind subject, actor/caller, audience, scope, resource và expiry theo contract không?
- Có tránh forward mọi inbound headers/cookies/raw tokens sang downstream không?
- Ingress có strip/overwrite reserved identity headers, reject duplicate headers và normalize parsing không?
- Gateway có resolve tenant membership từ trusted identity source thay vì ký tenant header client không?
- Service đích có verify direct caller workload, không tin internal network hoặc service name từ environment không?
- End-user/initiator context có được giữ nguyên qua multi-hop, fan-out, callback và async jobs không?
- System/workload-only operations có principal/action/grant riêng; missing user không tự fallback thành admin không?
- Tenant principal có gắn đúng tenant; roles không được union giữa tenants không?
- Resource ID/owner/state/classification có được load từ domain source of truth tại service đích không?
- Mỗi service có PEP cho action/resource của mình; gateway Permit không được coi là universal Permit không?
- Downstream có kết hợp service method permission với initiator/object/tenant permission khi nghiệp vụ cần không?
- Delegation/impersonation có giữ actor thật, effective principal, grant/session, expiry và revocation không?
- Scope/audience có hẹp theo service/action, không dùng wildcard hoặc admin token toàn cục không?
- Claims/context có tối thiểu, không chứa PII/secret không cần thiết không?
- Token/entitlement/policy caches có freshness/version và revocation SLA rõ không?
- Shared HTTP/gRPC clients không giữ mutable user/tenant headers giữa concurrent requests không?
- Async job có canonical initiator/scope record, không lưu raw bearer token lâu dài và worker reauthorize theo contract không?
- PDP/PIP timeout, malformed context, wrong audience hoặc policy mismatch có fail closed không?
- Audit có direct caller, initiator, effective principal, tenant, resource, action, policy version và enforcement outcome không?
- Logs/APM/traces/proxy có redact tokens/cookies/PII; trace ID không bị dùng làm principal không?
- Cross-service tests có cover spoof headers, token substitution, wrong audience, tenant mismatch, stale role, delegation revoke, confused deputy và callback replay không?
- Đã chạy concurrency tests để phát hiện context leakage và kiểm actual database/external side effects sau Deny chưa?

## Tổng kết

**Propagate caller identity** giúp các microservices giữ được ngữ cảnh ai khởi xướng request, service nào đang gọi trực tiếp, principal/tenant nào được dùng và quyền nào đang được ủy quyền. Một workload được xác thực bằng mTLS hoặc client credentials **không tự chứng minh** end user có quyền trên resource; một header `X-User-Id` cũng không trở thành identity đáng tin chỉ vì gateway chuyển tiếp nó. Cần phân biệt **workload authentication, initiator identity, effective principal, tenant principal và resource authorization** xuyên từng hop.

Một kiến trúc vững chắc xác minh credential và trust boundary, dùng token exchange hoặc signed context có audience/scope/expiry phù hợp, loại bỏ header spoof, giữ actor chain có integrity và chỉ truyền claims tối thiểu. Mỗi service áp dụng **PEP/PDP/PIP, RBAC/ABAC, quyền object/tenant và obligations** trên resource canonical của chính nó; đồng thời xử lý revocation, replay, cache, fan-out, callbacks và async jobs theo consistency contract. **Audit direct caller cùng initiator/effective principal và enforcement outcome**, rồi chứng minh bằng negative tests/concurrency tests, giúp hệ thống tránh confused deputy, cross-tenant access và mất accountability khi request đi qua nhiều service.
