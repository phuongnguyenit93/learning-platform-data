# Service identity — Định danh dịch vụ và phân quyền giữa các microservices

## Mục tiêu học tập

Trong mô-đun **SECURITY_AUTHORIZATION_FUNDAMENTALS**, quyết định phân quyền xét **principal, action, resource và context**; xác thực không đồng nghĩa cấp quyền. Trong kiến trúc **Microservices**, principal có thể là **service, workload, background job, batch worker, CI/CD runner hoặc service account**, không chỉ người dùng cuối.

Bài **Service identity** giúp người học:

1. Phân biệt **service identity, workload identity, service principal, credential, user actor và delegated principal**.
2. Thiết kế **service-to-service authentication** và authorization theo action, resource, tenant, environment; không tin “mạng nội bộ” là ranh giới quyền.
3. Hiểu vai trò khác nhau của **mTLS, SPIFFE/SVID, OAuth 2.0 client credentials, OIDC workload federation, Kubernetes ServiceAccounts và cloud managed identities**.
4. Áp dụng **least privilege** và tách danh tính workload khỏi danh tính user trong delegated calls để ngăn **confused deputy**.
5. Xử lý vòng đời cấp phát, rotation, revocation, token/audience validation, audit và lỗi hạ tầng theo **fail closed**.
6. Vận dụng PEP/PDP/PIP/PAP, TypeScript, SQL, sơ đồ luồng, kiểm thử âm tính, bài tập và checklist.

## 1. Service identity là gì?

Giả sử ứng dụng bán hàng gồm:

~~~text
User An -> API Gateway -> Order Service
                             |-> Inventory Service
                             |-> Payment Service
                             |-> Event Broker
~~~

**Service identity** là danh tính logic được gán và xác thực cho một dịch vụ hoặc workload, độc lập với danh tính của người dùng đang sử dụng ứng dụng.

~~~text
Authenticated service = svc:orders:prod
Authenticated user    = user:an@north
Called service        = inventory-service
Action                = inventory.reserve
Resource              = product-81
Context               = tenant=north, environment=prod
~~~

Có danh tính hợp lệ **svc:orders:prod** chỉ chứng minh **ai gọi** theo cơ chế identity; không tự cho quyền **inventory.reserve**, càng không cho quyền **payment.refund** hay **roles.assign**.

### 1.1. Từ vựng nền tảng

| Thuật ngữ | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| **Service identity** | svc:orders:prod | Danh tính logic của một service |
| **Workload identity** | orders pod trong production | Danh tính gắn với workload đang chạy |
| **Service principal** | IAM application principal | Chủ thể được cấp quyền trong policy |
| **Credential** | Token, certificate, private key | Bằng chứng để xác thực principal, không phải quyền tổng quát |
| **Caller/peer identity** | svc:orders:prod | Principal của bên mở kết nối |
| **User actor** | user:an | Người thực sự khởi tạo nghiệp vụ |
| **Delegated principal** | user:an trong lời gọi thay mặt | Quyền user cần xét bổ sung |
| **Audience** | inventory-api | Đích mà token được phát để sử dụng |
| **Scope/action** | inventory.reserve | Hành động được cấp cho service |
| **Resource** | product-81 thuộc north | Đối tượng thật được thao tác |
| **PEP/PDP/PIP/PAP** | Middleware / Policy / Attribute source / Policy admin | Các trách nhiệm của hệ thống quyền |

**Service identity không phải IP, hostname, DNS name hoặc tên container.** Các thông tin đó có thể hỗ trợ định tuyến hoặc attestation, nhưng không tự chứng minh danh tính trong một trust boundary có thể kiểm tra.

### 1.2. Danh tính service logic và workload instance

Một service có 20 replicas. Các pod có thể cùng mang service principal **svc:orders:prod** để áp dụng policy, nhưng audit và workload attestation có thể cần biết **pod/instance cụ thể**, deployment, namespace và cluster.

Nếu pod A có thể lấy credential của service B, policy theo hai service names không còn tạo cách ly thực tế. Hệ thống phát hành credential phải xác minh đúng **workload nào được nhận danh tính nào**, không chỉ đặt tên giống nhau.

## 2. Phân biệt user và service identity qua nhiều hop

~~~mermaid
sequenceDiagram
    participant U as User An
    participant G as API Gateway
    participant O as Order Service
    participant I as Inventory Service
    participant P as Authorization PDP
    U->>G: POST /orders (user credential)
    G->>G: Verify user
    G->>O: Trusted user/delegated context
    O->>P: Can An create order in north?
    P-->>O: PERMIT or DENY
    O->>I: Reserve stock (service credential)
    I->>I: Verify order-service identity
    I->>P: Can this service reserve stock-81?
    P-->>I: PERMIT or DENY
    I-->>O: Result
    O-->>G: Business outcome
    G-->>U: Response
~~~

Cần hai câu hỏi độc lập:

1. **An** có được **order.create** trên object và tenant này không?
2. **order-service** có được **inventory.reserve** trên stock object đó không?

Broker, inventory hoặc payment service không nên tin **“gateway đã kiểm tra rồi”** nếu không có một trust contract, binding và propagation được thiết kế rõ.

### 2.1. Các kiểu hành động

| Kiểu | Principal tại service đích | Phép kiểm cần thiết |
| --- | --- | --- |
| User gọi API trực tiếp | Verified user | User/action/resource/context |
| Service gọi service | Workload/service principal | Service/action/resource/context |
| Service làm thay user | Service identity + delegated user evidence | **Cả service scope và user scope** |
| Scheduler không có user | Scheduled workload | System-purpose permission riêng, job scope |
| Event consumer | Consumer service + event provenance | Broker topic permission và business action authorization |
| CI/CD deployment | Deployment identity | Quyền deploy/namespace/cluster, không tự có quyền business data |

Một job được chạy theo lịch có thể không có user actor. Không nên tự gán “system admin user” chung rồi bỏ kiểm tra; phải có **system principal và policy có mục đích cụ thể**.

### 2.2. Anti-pattern: confused deputy

~~~text
User An thiếu payment.release
  -> gọi order-service
  -> order-service dùng svc:superadmin gọi payment-service
  -> payment-service chỉ kiểm service credential
  -> payment được release trái quyền user
~~~

**Service permission không thay được business authorization**. Nếu dịch vụ hành động vì một user, cần truyền chứng cứ ủy quyền đáng tin hoặc service đích phải tái đánh giá user/action/object. Không tin userId và role do request body/header tự khai.

## 3. Những cơ chế xác thực service-to-service

| Cơ chế | Bằng chứng | Giá trị | Điều không được suy |
| --- | --- | --- | --- |
| **mTLS** | Peer certificate | Xác thực hai bên và mã hóa kênh | Cert hợp lệ = quyền mọi API |
| **SPIFFE/SVID** | Workload identity document | Định danh workload theo trust domain | SPIFFE ID trong header là đủ |
| **OAuth 2.0 client credentials** | Short-lived access token | Machine-to-machine API với scope/audience | Token scope = quyền mọi object |
| **OIDC workload federation** | Token issuer được tin để exchange | Không lưu cloud static key | Mọi subject cùng issuer đều đáng tin |
| **Cloud managed identity** | Credential ngắn hạn do nền tảng cấp | Giảm secret management | IAM role có quyền vô hạn |
| **Kubernetes ServiceAccount** | ServiceAccount JWT/identity | Workload→Kubernetes/federation | Kubernetes RBAC = business authorization |
| **Static API key/secret** | Shared secret | Legacy integration hạn chế | Không cần rotation/attribution |
| **Network location** | IP/subnet/hostname | Routing/segmentation | Authentication hoặc authorization đáng tin |

Các cơ chế có thể kết hợp: **mTLS cho peer/transport**, **OAuth access token cho API audience/scopes**, **PDP cho resource-level authorization**. Không cần tất cả ở mọi hệ thống.

### 3.1. mTLS không tự cho quyền gọi API

Một certificate từ CA tin cậy chỉ có giá trị khi server kiểm tra trust chain, thời hạn, peer identity, key usage và chính sách được liên kết. Một CA có thể cấp danh tính cho **orders** và **finance**; cả hai đều là workloads hợp lệ nhưng không nên được phép gọi cùng một action.

Cần policy:

~~~text
principal=svc:orders:prod
action=inventory.reserve
resource=inventory:north/*
effect=PERMIT

principal=svc:orders:prod
action=payment.release
effect=DENY
~~~

**Cùng trust domain không đồng nghĩa cùng quyền.**

### 3.2. SPIFFE/SVID

Ví dụ SPIFFE IDs:

~~~text
spiffe://prod.example/ns/commerce/sa/orders
spiffe://prod.example/ns/finance/sa/payments
~~~

SVID có thể ở dạng **X.509-SVID** hoặc **JWT-SVID**, với quá trình xác minh khác nhau. Server phải kiểm tra **trust bundle/trust domain**, issuer và audience khi dùng JWT, identity được chứng minh và mapping vào policy. Không tin **X-Workload-Id: spiffe://...** do client tự gửi.

Nếu chấp nhận federation giữa các trust domains, cần quy tắc explicit; identity từ staging không được tự có quyền production.

### 3.3. OAuth 2.0 client credentials

~~~text
client identity   = svc-orders-prod
grant_type        = client_credentials
token audience    = inventory-api
requested scope   = inventory.reserve
~~~

Service đích phải kiểm:

- Token signature hoặc introspection với authority đáng tin.
- **Issuer, audience, exp/nbf**, loại token và allowed algorithms theo thư viện đã kiểm chứng.
- Service/client principal cùng permission/scope.
- Resource/tenant/object-level policy từ PIP đáng tin.
- Rotation, revocation/epoch và thời gian đồng bộ phù hợp.

**Payment API không được chấp nhận token chỉ cấp cho inventory-api** dù hai API tin cùng issuer; tránh audience confusion.

### 3.4. Kubernetes ServiceAccount và cloud workload federation

Kubernetes ServiceAccount đại diện workload trong cluster và có thể được dùng làm OIDC federated identity theo cấu hình thích hợp. Nó không tự cấp quyền business trong payment-service.

Cần kiểm tra:

- Trusted issuer, audience, subject/namespace/serviceAccount, token lifetime và workload binding khi phù hợp.
- Mỗi workload dùng ServiceAccount riêng có scope hẹp; tránh dùng **default SA** quá rộng.
- Không mount token Kubernetes API cho pod không cần dùng API đó, khi có thể cấu hình.
- Federation trust policy không dùng wildcard mọi namespace/pod để cấp finance role.
- Không lưu cloud long-lived access keys trong source code hoặc image khi đã có cơ chế short-lived federation.

Một token được cấp thành công chỉ xác minh identity/scope của token, **không phải final PERMIT cho một resource nghiệp vụ**.

## 4. Service mesh, gateway và zero trust

~~~mermaid
flowchart LR
    U["User"] --> G["API Gateway"]
    G --> O["Order Service"]
    O --> I["Inventory Service"]
    O --> P["Payment Service"]
    I --> D1[("Inventory DB")]
    P --> D2[("Payment DB")]
    O --> B[("Event Broker")]
    A["Identity / PDP"] -.-> G
    A -.-> O
    A -.-> I
    A -.-> P
~~~

Một service mesh có thể enforce peer identity, mTLS và policy theo source/destination/path. Tuy nhiên mesh **không mặc nhiên biết invoice-81 thuộc tenant nào, owner là ai hoặc user có quyền approve không**.

Vì vậy:

~~~text
Mesh PERMIT order-service -> payment-service
  != PERMIT payment.release(invoice-81)
~~~

Ứng dụng đích phải kiểm **business action, resource tenant/object, user/delegation và mandatory DENY**.

### 4.1. Mạng nội bộ không đủ

IP private, VPC, localhost, cùng Kubernetes namespace hoặc một certificate do CA chung cấp không tự tạo business permission. Một service bị compromise vẫn có thể gửi HTTP request đến mọi service mà network cho phép.

### 4.2. Header identity giả

~~~http
X-Service-Name: finance-service
X-Service-Role: superadmin
X-Tenant-Id: north
X-Authenticated: true
~~~

Các header này **không đáng tin tự thân**. Nếu gateway truyền verified identity headers, phải loại bỏ client-supplied versions, bảo vệ hop gateway→service bằng cơ chế xác thực, chặn bypass backend trực tiếp và có trust contract rõ. Khi khả thi, service tự xác minh token hoặc peer identity.

## 5. Service permission vẫn phải xét tenant/object

~~~http
POST /inventory/reservations
Authorization: Bearer <service-token>
Content-Type: application/json

{
  "tenantId": "north",
  "productId": "product-81",
  "quantity": 2
}
~~~

Chỉ thấy service token có scope **inventory.reserve** chưa đủ. PDP phải xét:

- Workload có quyền reserve trong tenant/namespace nào?
- Product-81 thật sự thuộc tenant nào ở data store?
- User actor hoặc delegated grant có còn quyền trên order/stock không nếu đang thay user?
- Status, quantity, rate limit, policy/ABAC và mandatory DENY có phù hợp không?
- Một operation được PERMIT ở tenant north có bị dùng sang south do sửa body không?

**TenantId, ownerId hoặc isAuthorized trong request body không phải nguồn cấp quyền.**

### 5.1. Multi-tenant service hợp lệ

Một billing engine xử lý nhiều tenants có thể dùng identity **svc:billing-engine:prod**, không cần giả một service user cho từng tenant. Tuy nhiên mỗi operation phải được bind với **job, business purpose, tenant, invoice/charge object, action** và scope đáng tin.

~~~text
servicePrincipal = svc:billing-engine:prod
action           = invoice.charge
tenantContext    = tenant north (verified)
resource         = invoice-81 (actual tenant north)
purpose          = scheduled-charge-v3
~~~

Cross-tenant grant có thể hợp lệ theo policy, nhưng không được cho caller tùy chọn tenant nào cũng nhận dữ liệu/side effect.

### 5.2. Database và broker cũng cần service identities riêng

Một service có thể cần SELECT stock và UPDATE reservation nhưng không cần DROP TABLE hoặc SELECT payroll. Một event publisher cần Write đúng topic, không mặc nhiên Read mọi topic hay Manage ACL.

Không dùng chung **database root**, **broker superuser** hoặc **cloud admin role** giữa mọi microservice chỉ để dễ vận hành; điều này xóa attribution và tăng blast radius.

## 6. Chính sách service-to-service theo action và resource

Một quyết định authorization không nên dừng ở câu hỏi **“Service này có được gọi service kia không?”**. Nó cần xét:

~~~text
principal = svc:orders:prod
action = inventory.reserve
resource = stock:product-81
context = tenant north, environment prod,
          workload identity verified, purpose order-checkout

decision = PERMIT | DENY | NOT_APPLICABLE | INDETERMINATE
~~~

### 6.1. Action catalog và least privilege

| Service đích | Action | Principal có thể được cấp | Giới hạn |
| --- | --- | --- | --- |
| Inventory | inventory.stock.read | orders, warehouse | Tenant/product scope |
| Inventory | inventory.reserve | order-service | Verified order và tenant |
| Inventory | inventory.adjust | warehouse workflow | Approval, audit và ABAC |
| Payment | payment.intent.create | checkout service | Order, amount, tenant |
| Payment | payment.release | settlement worker | SoD và approvals |
| Identity | user.profile.read_summary | support gateway | Field projection |
| Identity | user.mfa.disable | identity recovery | Bắt buộc có workflow riêng |
| Authorization | role.grant | IAM admin workflow | Scope, four-eyes, audit |
| Broker | topic.publish | Producer xác định | Topic/tenant/env |
| Storage | object.read | Report processor | Object ACL, tenant và KMS |

**Không cấp một role service.call toàn cluster** rồi coi mọi action tương đương. Phân quyền nên bám **business action** và resource thực.

### 6.2. RBAC, ABAC và quyền object

- **RBAC:** Role order-reservation-producer chỉ chứa inventory.reserve, không có inventory.adjust.
- **ABAC:** Workload phải chạy trong environment tin cậy, session chưa hết hạn, resource thuộc tenant phù hợp, purpose hợp lệ.
- **ACL:** Service chỉ được đọc một số buckets/projects/tài liệu đã cấp.
- **ReBAC/ownership:** Processor được giao xử lý job hoặc project cụ thể.
- **Mandatory DENY:** Chặn payment.release với orders-service dù role khác vô tình grant.

Khi một quyết định phụ thuộc người dùng thực, **business PDP** còn phải xét user/tenant/object grants, không chỉ role service.

### 6.3. Deny by default và fail closed

~~~text
No matching allow rule -> NO PERMIT
Wrong audience -> NO PERMIT
Unknown service identity -> NO PERMIT
Missing tenant mapping -> NO PERMIT
Expired/revoked service principal -> NO PERMIT
Policy/PIP unavailable -> NO PERMIT
Protected operation without explicit action -> NO PERMIT
~~~

Những trường hợp trên có thể là DENY hoặc INDETERMINATE về mặt nội bộ, nhưng **PEP không được thực hiện protected action** khi không có PERMIT đáng tin.

### 6.4. Cô lập môi trường và cấp quyền xuyên tenant

Permission của **svc:orders:staging** không tự áp dụng cho **svc:orders:prod**. Một service multi-tenant hợp lệ có thể xử lý nhiều tenants nhưng mỗi request vẫn cần **tenant context từ nguồn đáng tin, action và object thực**.

Không sử dụng tên service hoặc tiền tố chuỗi như **svc-billing-north** để tự kết luận workload thực thuộc north nếu không có identity registry/issuer binding tương ứng.

## 7. Delegation, token exchange và confused deputy

Khi service hành động thay người dùng, phải giữ **hai danh tính**:

~~~text
callingWorkload = svc:orders:prod
userActor = user:an
targetService = payment-api
requestedAction = payment.intent.create
resource = payment for order-81
tenant = north
~~~

Chỉ giữ service identity có thể bỏ qua user permission. Chỉ giữ user identity có thể che giấu service nào gọi và mở khả năng service bị compromise dùng quyền user ngoài mục đích.

### 7.1. Hai cách thiết kế quyền ủy nhiệm

**Cách A — Delegated access token:** Identity authority phát hành token **đúng audience payment-api**, hạn ngắn, bound với actor/subject/calling service/action và scope được cấp. Service đích xác minh token cùng workload peer identity và business policy.

**Cách B — Server-side reauthorization:** Service đích nhận **user context có provenance đáng tin**, sau đó tra quyền user/action/resource hiện hành từ PDP/PIP. Một trường userId từ body không phải delegated evidence.

Cả hai cần giữ ranh giới: **permission của downstream không được cao hơn quyền user và service đã được ủy nhiệm**, trừ một system-purpose workflow riêng được mô tả và phê duyệt.

### 7.2. Token exchange

~~~mermaid
sequenceDiagram
    participant U as User An
    participant G as Gateway
    participant O as Order Service
    participant T as Token Service
    participant P as Payment Service
    participant D as PDP
    U->>G: Checkout request
    G->>G: Authenticate user
    G->>O: Verified user context
    O->>T: Exchange for payment-api audience
    T->>T: Verify caller, actor and requested scope
    T-->>O: Short-lived delegated token
    O->>P: Service peer auth + delegated token
    P->>P: Verify both credentials/audiences
    P->>D: Service + user + action + resource
    D-->>P: PERMIT/DENY
    P-->>O: Operation result
~~~

Nguyên tắc:

1. Token dùng cho **inventory-api** không được dùng ở payment-api.
2. Caller không được tự nâng **scope, role hoặc subject** khi yêu cầu token exchange.
3. Token exchange phải xác minh identity nguồn, user authority và **allowed delegation chain**.
4. Mỗi hop kiểm tra action/resource/tenant; không dùng một token audience=all-services theo mặc định.
5. Audit giữ actor user, calling workload, effective principal, delegation reference và outcome.
6. Revocation/expiry/reauthorization phải được định nghĩa theo tính nhạy cảm của action.

### 7.3. Confused deputy

~~~text
Attacker không có permission invoice.charge của tenant south.
Attacker gọi API public với invoiceId của south và
isScheduled=true trong body.
Billing engine dùng service role all-tenants gọi payment-api.
Payment API chỉ check role của billing engine.
=> Có thể charge invoice ngoài quyền nếu thiếu business context.
~~~

Để chặn, hệ thống phải xác minh **scheduled job provenance từ scheduler có thẩm quyền, đúng tenant/invoice, action, business state và các điều kiện policy**. Không tin **isScheduled=true** do client gửi.

### 7.4. Impersonation không giống delegation

Phiên hỗ trợ impersonate user có thể chỉ được xem tóm tắt. Nó không được tự tạo permission **payment.release**, **MFA reset** hay **roles.assign** trong downstream service. Context cần giữ **real support actor, target subject và session action restrictions**, hoặc một cơ chế tương đương đáng tin.

### 7.5. Background job không có người dùng cuối

Một scheduled settlement có thể được phép gọi invoice.charge mà không có user actor. Hãy dùng **system principal, workflow/job identity, business purpose, tenant/object scope, approval** và audit riêng. Không bịa user “system-admin” để bỏ qua authorization.

## 8. PEP, PDP, PIP và PAP trong microservices

~~~mermaid
flowchart TD
    A["Service request"] --> B["Verify peer/token/issuer/audience"]
    B --> C{"Identity valid?"}
    C -->|"Không"| X["Reject without protected side effect"]
    C -->|"Có"| D["Resolve service principal and delegated user"]
    D --> E["Canonical action from endpoint"]
    E --> F["Load trusted resource tenant, owner, status"]
    F --> G["PDP: service and business authorization"]
    G --> H{"All mandatory checks PERMIT?"}
    H -->|"Không/unknown"| X
    H -->|"Có"| I["Execute projection/transaction"]
    I --> J["Audit decision and execution outcome"]
~~~

| Thành phần | Nhiệm vụ |
| --- | --- |
| **Service PEP** | Xác minh identity và cưỡng chế authorization tại server |
| **PDP** | Kết hợp service grants, user grants, resource, tenant, ABAC, mandatory DENY |
| **PIP** | Cung cấp workload registry, token issuer trust, ACL, tenant/object metadata |
| **PAP** | Quản lý service roles, token exchange policy, grant/exception, publish version |
| **Identity issuer/STS** | Cấp credential/token với audience, thời hạn và identity claims |
| **Audit/outbox** | Phân biệt authz decision, enforcement, commit, publish |

Không phải mỗi thành phần cần là một microservice riêng. Nếu gateway/mesh đã enforce peer policy, **business PEP** ở service đích vẫn cần kiểm tra resource-sensitive actions.

### 8.1. Route permission không tự tạo object permission

~~~text
Token scope includes inventory.reserve
  -> service có thể gọi route theo scope.
Inventory object thuộc tenant south
  -> service chỉ có delegated scope north.
Result: DENY.
~~~

**Không lấy tenantId từ body/client tự khai** để tạo sự thật về object. PIP phải load metadata từ nguồn có thẩm quyền.

### 8.2. Gateway trusted headers có điều kiện

Một gateway có thể truyền thông tin verified actor/peer sang backend, nhưng phải **strip client-supplied identity headers**, xác thực gateway→backend, ngăn bypass đường truy cập trực tiếp và định nghĩa ranh giới tin cậy. Nếu không, attacker có thể tự gửi **X-User-Role: admin** hoặc **X-Service-Name: payments**.

## 9. Policy-as-code minh họa

~~~yaml
# Minh họa giáo dục, không phải DSL chuẩn của IAM/Istio/OPA.
policyId: service-identity-v5
default: DENY
services:
  - principal: svc:orders:prod
    workload:
      trustDomain: prod.example
      namespace: commerce
      serviceAccount: orders
    grants:
      - action: inventory.reserve
        resourceType: inventory_stock
        tenantScope: trusted-delegated-tenant
        constraints:
          authorizedOrderRequired: true
          requiredAudience: inventory-api
    mandatoryDenies:
      - payment.release
      - user.mfa.disable
      - role.grant
  - principal: svc:billing-engine:prod
    grants:
      - action: invoice.charge
        resourceType: invoice
        constraints:
          verifiedScheduledJobRequired: true
          requiredAudience: payment-api
lifecycle:
  shortLivedCredentials: required
  revokedPrincipal: deny
  unknownResourceTenant: deny
audit:
  servicePrincipal: required
  delegatedActor: when-present
  actionResourceOutcome: required
~~~

Một YAML đẹp **không thay broker/mesh/cloud/database enforcement**. Phải kiểm tra **actual effective permissions**, superuser exceptions, IAM resource policies, role hierarchy, chính sách đã deploy và drift.

### 9.1. Tách quyền data plane và control plane

Service chỉ cần inventory.reserve không được tự:

- Thay Kubernetes RoleBinding/ClusterRoleBinding.
- Impersonate ServiceAccount của finance.
- Đọc secrets hoặc token-signing keys của service khác.
- Sửa cloud IAM, mesh authorization, token issuer trust hoặc audit retention.
- Cấp chính nó quyền mới để bypass PEP.

Quyền phát hành credential/chỉnh policy cần review, approval và audit; áp dụng separation of duties cho author/reviewer/publisher khi rủi ro cao.

## 10. TypeScript: xác minh service identity và delegated user trước thao tác

Một API Inventory nhận request:

~~~http
POST /internal/inventory/product-81/reservations
Authorization: Bearer <service-access-token>
X-Delegation-Token: <separate-delegated-token>
Content-Type: application/json

{"quantity":2}
~~~

Ví dụ dùng hai token chỉ để **minh họa hai bằng chứng riêng**. Không dùng header tên **X-Delegation-Token** như một chuẩn bắt buộc; trong production cần quy ước HTTPS, token storage, audience, gateway forwarding, telemetry redaction và threat model cụ thể.

**Không tự viết hàm decode JWT rồi tin payload.** Dùng một thư viện/adapter được kiểm chứng có khả năng xác minh chữ ký hoặc introspection, issuer, audience, expiry, token type và policy theo trusted configuration.

### 10.1. Kiểu dữ liệu tại trust boundary

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedServiceIdentity = {
  principalId: string;
  trustDomain: string;
  environment: "production" | "staging";
  active: boolean;
  credentialId: string;
};

type VerifiedDelegation = {
  actorUserId: string;
  callingServiceId: string;
  audience: "inventory-api";
  action: "inventory.reserve";
  tenantId: string;
  expiresAtMs: number;
  delegationId: string;
};

type StockItem = {
  id: string;
  tenantId: string;
  productId: string;
  available: number;
  version: number;
  deleted: boolean;
};

type Reservation = {
  id: string;
  stockItemId: string;
  quantity: number;
};

interface ServiceAuthenticator {
  // Phải verify token/mTLS identity, issuer, audience và validity.
  authenticateForAudience(
    credential: string,
    audience: "inventory-api"
  ): Promise<VerifiedServiceIdentity | null>;
}

interface DelegationVerifier {
  // Chỉ trả VerifiedDelegation khi token hợp lệ, không tin JSON header.
  verifyForCaller(
    credential: string,
    caller: VerifiedServiceIdentity,
    action: "inventory.reserve"
  ): Promise<VerifiedDelegation | null>;
}

interface InventoryStore {
  loadStockMetadata(itemId: string): Promise<StockItem | null>;

  // Một conditional mutation thật trong DB transaction.
  reserveWhenCurrent(input: {
    stockItemId: string;
    tenantId: string;
    expectedVersion: number;
    quantity: number;
    actorUserId: string;
    callerServiceId: string;
    delegationId: string;
  }): Promise<
    | { state: "committed"; reservation: Reservation }
    | { state: "conflict" }
  >;
}

interface InventoryAuthorization {
  checkService(
    caller: VerifiedServiceIdentity,
    action: "inventory.reserve",
    resource: StockItem
  ): Promise<Decision>;

  checkDelegatedUser(
    context: VerifiedDelegation,
    action: "inventory.reserve",
    resource: StockItem
  ): Promise<Decision>;
}

type InventoryResult =
  | { status: "committed"; reservationId: string }
  | { status: "unauthenticated" }
  | { status: "forbidden" }
  | { status: "conflict" }
  | { status: "unavailable" };
~~~

Các kiểu **Verified...** là hợp đồng lập trình. Chúng không có giá trị bảo mật nếu adapter thật chỉ đọc claims mà không verify hoặc dùng client-controlled headers.

### 10.2. Handler fail closed

~~~typescript
async function reserveInventoryForUser(
  serviceCredential: string,
  delegationCredential: string,
  requestedStockId: string,
  rawQuantity: unknown,
  authn: ServiceAuthenticator,
  delegationVerifier: DelegationVerifier,
  store: InventoryStore,
  pdp: InventoryAuthorization,
  nowMs: () => number
): Promise<InventoryResult> {
  if (typeof rawQuantity !== "number" ||
      !Number.isInteger(rawQuantity) ||
      rawQuantity < 1 ||
      rawQuantity > 100) {
    return { status: "forbidden" };
  }
  if (!/^[A-Za-z0-9_-]{1,128}$/.test(requestedStockId)) {
    return { status: "forbidden" };
  }

  const caller = await authn.authenticateForAudience(
    serviceCredential, "inventory-api"
  );
  if (!caller?.active || caller.environment !== "production") {
    return { status: "unauthenticated" };
  }

  const delegated = await delegationVerifier.verifyForCaller(
    delegationCredential, caller, "inventory.reserve"
  );
  if (!delegated) {
    return { status: "forbidden" };
  }

  // Chống token dành cho service khác hoặc bị dùng sau expiry.
  if (delegated.callingServiceId !== caller.principalId ||
      delegated.audience !== "inventory-api" ||
      delegated.action !== "inventory.reserve" ||
      nowMs() >= delegated.expiresAtMs) {
    return { status: "forbidden" };
  }

  const item = await store.loadStockMetadata(requestedStockId);
  if (!item || item.deleted) return { status: "forbidden" };

  // Tenant của item là metadata của server, không do caller khai.
  if (item.tenantId !== delegated.tenantId) {
    return { status: "forbidden" };
  }

  const serviceDecision = await pdp.checkService(
    caller, "inventory.reserve", item
  );
  if (serviceDecision === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (serviceDecision !== "PERMIT") {
    return { status: "forbidden" };
  }

  const userDecision = await pdp.checkDelegatedUser(
    delegated, "inventory.reserve", item
  );
  if (userDecision === "INDETERMINATE") {
    return { status: "unavailable" };
  }
  if (userDecision !== "PERMIT") {
    return { status: "forbidden" };
  }

  const result = await store.reserveWhenCurrent({
    stockItemId: item.id,
    tenantId: item.tenantId,
    expectedVersion: item.version,
    quantity: rawQuantity,
    actorUserId: delegated.actorUserId,
    callerServiceId: caller.principalId,
    delegationId: delegated.delegationId
  });

  if (result.state === "conflict") return { status: "conflict" };
  return {
    status: "committed",
    reservationId: result.reservation.id
  };
}
~~~

### 10.3. Những gì ví dụ bảo vệ

- **Caller service** được xác thực cho đúng audience Inventory API.
- **Delegation evidence** được bind với calling service, action, audience, tenant, expiry.
- Stock item được tìm bằng ID nhưng **tenant thật** từ database phải khớp delegated scope.
- Có **hai phép kiểm**: service grant và user/delegation grant. Cả hai phải PERMIT.
- DENY/NOT_APPLICABLE/INDETERMINATE không thực hiện mutation.
- Mutation có **tenant + expected version** và quantity validation để chống ghi trên snapshot cũ.

### 10.4. Những gì production còn phải làm

1. **Exception handling:** token verifier, store hoặc PDP có thể throw. Global error handler phải fail closed, không catch exception rồi PERMIT.
2. **Token audience và issuer:** Token signature verification thực sự phải kiểm issuer, audience, exp, nbf, key rotation, algorithm allowlist, token type và trusted subject mapping.
3. **Service principal validity:** Principal.active phải được tính từ identity registry/policy hiện hành, không đơn thuần là claim do token chứa từ lâu.
4. **User permission:** checkDelegatedUser phải xét user active, tenant membership, object grant, ABAC, action restrictions và revocation. Không chỉ so delegated.actorUserId với ownerId.
5. **Quantity/payload validation:** Code chỉ minh họa một số nguyên, cần kiểm schema toàn request và quota.
6. **Audit:** Handler phải ghi decision, caller, actor, resource, tenant, policy version, enforcement và DB commit outcome; code tập trung luồng quyền nên chưa có audit adapter.
7. **Transaction:** reserveWhenCurrent phải atomic, tránh negative stock, đúng version, không dùng SELECT rồi UPDATE thiếu lock.
8. **TOCTOU:** Item version không thay đổi khi group/user grants ở IAM khác bị revoke. Cần authz epoch/online check/consistency protocol phù hợp SLA.
9. **Replay:** Delegated token hợp lệ có thể bị reuse trong expiry nếu bị đánh cắp; cân nhắc token binding, short TTL, idempotency key, replay protection theo nhu cầu.
10. **MFA/workflow:** Một action nhạy cảm có thể yêu cầu step-up hoặc approval riêng; scope token không tự bảo đảm obligation đã được thực hiện.
11. **Response mapping:** 401/403/404/409/503 phải theo API contract và conceal-existence policy, không tiết lộ stock của tenant khác.
12. **Monitoring:** Ghi sai audience, principal mismatch, cross-tenant attempts và authorization failures; không log raw tokens.
13. **Peer mTLS:** Nếu kiến trúc dùng mTLS bên cạnh access token, cần bind peer identity với caller principal thay vì tin chúng độc lập không liên quan.
14. **System jobs:** Code này yêu cầu delegated user. Job không có user phải dùng endpoint/policy **system-purpose riêng**, không gửi user ID giả.
15. **Policy update:** Token/role có thể stale; không dùng cache PERMIT sau revoke ngoài thời hạn được chấp nhận.

### 10.5. Đừng cho middleware lỗi rồi fallback vào “service trusted”

Anti-pattern:

~~~typescript
// SAI: authorization exception biến thành PERMIT.
let allowed = true;
try {
  allowed = await pdp.canReserve(caller, stockId);
} catch (_) {
  allowed = true;
}
if (allowed) await inventory.reserve(stockId, quantity);
~~~

Đúng về nguyên tắc: **chỉ explicit PERMIT mới được chạy**, lỗi PIP/PDP trả unavailable và không có side effect.

## 11. SQL: service grants phải kết hợp với resource scope

Giả sử một inventory IAM nội bộ có cấu trúc:

~~~text
service_principals(
  id, environment, active
)
service_grants(
  service_id, action, tenant_id, active, expires_at
)
stock_items(
  id, tenant_id, product_id, available, version, deleted
)
user_tenant_memberships(
  user_id, tenant_id, active
)
user_stock_grants(
  user_id, stock_item_id, action, active
)
~~~

Đây là **mô hình giản lược** cho học tập, không đại diện chính xác IAM của Kubernetes, cloud hay policy engine sản phẩm.

### 11.1. Query xác minh service có grant và resource đúng tenant

~~~sql
-- $1 = verified service principal ID
-- $2 = requested stock ID
-- $3 = verified delegated tenant ID
SELECT s.id, s.tenant_id, s.available, s.version
FROM stock_items AS s
WHERE s.id = $2
  AND s.tenant_id = $3
  AND s.deleted = FALSE
  AND EXISTS (
    SELECT 1 FROM service_principals AS p
    JOIN service_grants AS g ON g.service_id = p.id
    WHERE p.id = $1
      AND p.environment = 'production'
      AND p.active = TRUE
      AND g.action = 'inventory.reserve'
      AND g.tenant_id = s.tenant_id
      AND g.active = TRUE
      AND (
        g.expires_at IS NULL
        OR g.expires_at > CURRENT_TIMESTAMP
      )
  );
~~~

Nếu query không trả row, có thể do resource không có, resource khác tenant, principal disabled hoặc grant thiếu/hết hạn. **Không suy row rỗng là principal chắc chắn không có lỗi**; database timeout/exceptions là trạng thái **unknown/unavailable**.

### 11.2. Kiểm tra user/delegation ở tầng riêng

~~~sql
-- $1 = verified delegated user ID
-- $2 = requested stock ID
-- $3 = verified tenant ID
SELECT 1
FROM stock_items AS s
WHERE s.id = $2
  AND s.tenant_id = $3
  AND EXISTS (
    SELECT 1
    FROM user_tenant_memberships AS tm
    WHERE tm.user_id = $1
      AND tm.tenant_id = s.tenant_id
      AND tm.active = TRUE
  )
  AND EXISTS (
    SELECT 1
    FROM user_stock_grants AS ug
    WHERE ug.user_id = $1
      AND ug.stock_item_id = s.id
      AND ug.action = 'inventory.reserve'
      AND ug.active = TRUE
  );
~~~

**Hai truy vấn này không tự xác minh token/delegation**, cũng chưa mô hình hóa role inheritance, explicit DENY, ABAC, owner, approval và transactional consistency. Dùng chúng như minh họa cho nguyên tắc **service permission và user permission đều cần thiết**, không phải production authorization engine.

### 11.3. Conditional update tại database

~~~sql
-- $1 stock ID; $2 verified tenant; $3 expected version
-- $4 validated quantity; chỉ chạy sau authorization PERMIT.
UPDATE stock_items AS s
SET available = s.available - $4,
    version = s.version + 1
WHERE s.id = $1
  AND s.tenant_id = $2
  AND s.version = $3
  AND s.deleted = FALSE
  AND s.available >= $4
RETURNING s.id, s.version, s.available;
~~~

Chỉ báo commit khi transaction thực sự thành công và row được cập nhật đúng điều kiện. **Version stock item không bảo vệ tự động trường hợp user/service grant bị revoke đồng thời ở một nguồn ngoài database.**

### 11.4. Database RLS và service identity

Row-Level Security có thể bảo vệ tenant/object boundaries trong PostgreSQL, nhưng nếu mọi microservices dùng **shared DB superuser** hoặc cấu hình session context do caller tự đặt, RLS không tự nhận ra user/workload đáng tin.

Một thiết kế RLS cần kiểm soát **database principal, trusted tenant/user context, transaction boundaries, bypass roles, table ownership và grant updates**. RLS là defense in depth; vẫn phải kiểm permission nghiệp vụ và identity ở PEP.

## 12. Service identity trên event/queue và background workers

Microservices không chỉ giao tiếp HTTP:

~~~text
User API -> Order Service -> Event Broker
                              -> Payment Worker
                              -> Email Worker
~~~

Broker có thể biết **svc:payment-worker:prod** được consume topic; điều đó không chứng minh message chứa **payment.refund** là request được phê duyệt. Consumer phải kiểm producer provenance, business actor/tenant/resource và workflow state trước side effect.

### 12.1. Service principal của producer và consumer khác nhau

- Producer **order-service** có quyền **topic.publish orders.events**.
- Consumer **payment-worker** có quyền **topic.consume orders.events** và group tương ứng.
- Payment worker có thể tạo payment intent nhưng không tự có quyền **role.grant** hoặc **user.mfa.disable**.
- DLQ/replay service có identity và action scope riêng; không mặc định có quyền đọc mọi tenant hoặc replay bất kỳ destination.

### 12.2. Confused deputy ở worker

Một attacker có thể tạo job message chứa:

~~~json
{
  "tenantId": "south",
  "actorId": "finance-admin",
  "authorized": true,
  "resourceId": "payment-81",
  "operation": "payment.release"
}
~~~

**Message header/body không chứng minh identity và quyền.** Worker cần source provenance/issuer, integrity, job origin, action/resource/tenant policy, idempotency, expiry/delegation và authorization tại thời điểm xử lý theo contract.

### 12.3. Scheduled jobs và service identity

Một scheduler có thể giao việc cho worker bằng signed job descriptor hoặc trusted queue. Nó cần:

- Scheduler principal xác thực và có quyền giao đúng job.
- Worker principal có permission execute trên resource.
- Job scope/action/tenant/purpose đã được cấp.
- Audit real service/initiating actor nếu có.
- Expiry, replay controls, cancellation và revocation của job.

Không dùng **“message ở queue nội bộ”** làm bằng chứng quyền.

## 13. Threat model: attacker chiếm được một service

Giả sử attacker khai thác RCE ở **web-frontend service** và muốn đọc dữ liệu tài chính.

~~~mermaid
flowchart TD
    A["Compromise web-frontend workload"] --> B["Steal mounted credentials or use running process"]
    B --> C["Call internal payment API"]
    C --> D{"Peer/workload identity valid for payment?"}
    D -->|"Không"| X["Reject"]
    D -->|"Có"| E{"Action and resource scope PERMIT?"}
    E -->|"Không"| X
    E -->|"Có"| F["Business user/delegation constraints"]
    F --> G{"All conditions PERMIT?"}
    G -->|"Không"| X
    G -->|"Có"| H["Only authorized operation"]
~~~

Một thiết kế mạnh phải giới hạn **blast radius**. Nếu mọi pod dùng cùng static secret hoặc cloud admin role, attacker có thể di chuyển ngang dễ dàng.

### 13.1. Các đường tấn công cần xét

| Đường | Rủi ro | Phòng vệ |
| --- | --- | --- |
| Lộ service token | Gọi service khác dưới identity nạn nhân | Short TTL, audience, revocation, key hygiene |
| Lộ mTLS private key | Mạo danh workload | Hardware/storage protections, rotation, workload attestation |
| ServiceAccount token quá rộng | Gọi Kubernetes API/role escalation | Kubernetes RBAC tối thiểu, scoped SA, token mounting policy |
| SSRF đến metadata service | Lấy cloud credential | IMDS controls, egress policy, workload identity hardening |
| Static key trong image/repo | Credential bị copy lâu dài | Secretless federation và secret scanning |
| Token audience=all | Dùng token ở service không phải đích | Audience restriction/token exchange |
| Header X-Role giả | Tự nâng role | Trusted ingress, verify claims, block direct bypass |
| IAM wildcard all resources | Cross-tenant/data exfiltration | Per-resource least privilege, permission reviews |
| Shared DB superuser | Bỏ mọi tenant/row permissions | DB roles tách service, RLS đúng cách |
| Compromised internal producer | Giả payment/role events | Event provenance, business authz, idempotency |
| Untrusted CI/CD deployment | Triển khai workload mạo danh service | Deploy identity/attestation, pipeline approval |
| Namespace/service account reuse | Pod khác nhận quyền của service mục tiêu | Workload identity binding, namespace isolation |
| Sidecar/gateway policy gap | HTTP route bypass policy | Defense in depth ở destination PEP |

### 13.2. Không tự tin vào service name

Một request đến từ DNS hostname **payment-service.internal** không tự chứng minh identity của process gọi. DNS/IP route xác định endpoint theo mạng; authenticated peer identity chứng minh workload trong một trust domain; authorization quyết định các action được phép.

### 13.3. “Trusted service” vẫn cần audit

Ngay cả khi service có quyền đúng, các hành vi không thường gặp như **tăng đột biến calls payment.release, đổi destination tenant, truy cập ngoài giờ, tạo role grants hoặc gọi từ workload instance lạ** phải có monitoring và audit. Điều này bổ trợ PEP, không thay quyền thực thi.

## 14. Vòng đời service identity: cấp phát, vận hành, thu hồi

Một danh tính dịch vụ không chỉ tồn tại lúc ứng dụng khởi động. Nó có **owner, phạm vi, credential issuance, rotation, policy changes, revocation và decommissioning**.

~~~mermaid
flowchart LR
    A["Register workload + owner"] --> B["Approve role/scope"]
    B --> C["Issue short-lived credential"]
    C --> D["Authenticate and authorize operations"]
    D --> E["Rotate credential / review grants"]
    E --> D
    D --> F["Revoke or retire workload"]
    F --> G["Disable grants + sessions + secrets"]
    G --> H["Reconcile audit and residual access"]
~~~

### 14.1. Provisioning phải ràng buộc một workload cụ thể

Khi tạo service identity:

1. Khai báo **service owner**, business purpose và environment.
2. Định nghĩa trust domain, cluster, namespace, service account hoặc workload selectors.
3. Xác định **ai được triển khai workload mang identity này**.
4. Kiểm tra role/action/resource/tenant scope cần thiết trước khi cấp.
5. Thiết lập credential issuer, audience, TTL, rotation và revocation mechanism.
6. Gắn identity với **audit/monitoring**; bảo đảm không tái sử dụng một principal cho dịch vụ không liên quan.
7. Đánh giá control-plane permissions như **ai có thể sửa deployment để chạy pod dưới SA có quyền cao**.

**Workload attestation quan trọng không kém token validation.** Nếu bất cứ pod nào có thể tự xin identity finance-service, token ngắn hạn vẫn được phát cho workload sai.

### 14.2. Credential issuance: tránh secret lâu dài

Các lựa chọn tốt hơn hard-coded API key thường gồm:

- Certificate ngắn hạn được cấp qua workload identity control plane.
- OIDC federation và cloud STS cấp credential tạm thời.
- Managed identity của nền tảng.
- Token client credentials với key/secret được bảo vệ và rotation tự động.
- SPIFFE/SVID với identity attestation phù hợp.

**Short-lived không tự đồng nghĩa an toàn.** Nếu attacker đã chiếm process, họ có thể yêu cầu token mới trong suốt thời gian compromise. Phải phối hợp runtime isolation, secret protections, threat detection và identity revocation.

### 14.3. Rotation và key rollover

Cần phân biệt:

- **Key/certificate rotation:** Thay chứng cứ mật mã.
- **Secret rotation:** Thay client secret/API key cũ, cập nhật deployment.
- **Identity policy update:** Đổi những action mà cùng một principal được phép.
- **Principal replacement:** Thay hẳn identity khi migration hoặc phát hiện compromise.

Khi key rotation:

1. Phát hành credential mới từ nguồn tin cậy.
2. Thiết lập giai đoạn overlap đủ ngắn cho workload rollout.
3. Xác minh service đích chấp nhận key mới, từ chối key ngoài policy.
4. Thu hồi/expire key cũ đúng cam kết.
5. Kiểm tra active sessions, sidecars, token caches và autoscaling replicas.
6. Ghi audit việc phát hành/rotate/revoke, không ghi private key.

Không để hệ thống **fallback về shared secret toàn cluster** khi certificate/STS gặp sự cố.

### 14.4. Revocation khác expiration

- **Expiration:** Credential hết hạn theo thời gian đã phát hành.
- **Revocation:** Authority chủ động vô hiệu hóa credential hoặc principal trước expiry.
- **Deprovision:** Workload ngừng được phép tồn tại và mọi grants/capabilities bị rà soát/xóa.
- **Authorization change:** Policy đổi, cùng credential có thể không còn được phép một action.

Một JWT được ký đúng vẫn có thể mang role cũ hoặc đại diện workload đã bị disable. Với action nhạy cảm, cần strategy kiểm tra **principal active state, authz epoch, policy revision, online PDP hoặc token invalidation**.

### 14.5. Khi workload bị compromise

Một runbook khả thi:

1. Xác định principal và credential IDs liên quan, những services/audiences đã dùng.
2. Chặn action nhạy cảm bằng policy/PEP khi cần và bảo đảm quyết định không fail-open.
3. Revoke credential/role, khóa service account hoặc ngắt workload theo khả năng hạ tầng.
4. Rotate secrets hoặc trust material bị ảnh hưởng, kiểm tra token caches/sessions.
5. Kiểm tra delegated tokens, cross-tenant access, database/broker grants và các jobs còn chờ.
6. Phân tích audit những action đã thực hiện, đặc biệt data export, payment và role changes.
7. Khôi phục service bằng identity/credential an toàn, có approval cho exception cần thiết.
8. Reconcile policy và test quyền từ một principal đã bị thu hồi.

Không tự xóa audit hoặc giả định revoke token có thể thu hồi những dữ liệu đã bị tải ra ngoài.

## 15. Authorization freshness, cache và TOCTOU

Microservices thường cache JWT claims, policy decisions, service registry và ACL để giảm độ trễ. Một cache sai phạm vi có thể biến một permission đã revoke thành PERMIT cũ.

### 15.1. Cache key theo quyết định

Ví dụ nguy hiểm:

~~~text
cache["inventory.reserve"] = PERMIT
cache["product-81"] = "access_ok"
~~~

Một cache đúng phải ràng buộc hoặc revalidate mọi yếu tố quan trọng:

~~~text
authenticatedServicePrincipal,
credential/token identity and validity,
delegatedActor and allowed scope,
action, resourceId, realTenantId,
policyVersion, resourceVersion, serviceAuthzEpoch,
userMembershipRevision, classification, ABAC context
~~~

Không bắt buộc đặt tất cả vào một chuỗi key; nhưng **không được tái sử dụng quyết định giữa hai principals, audiences, tenants, actions hoặc projections khác nhau**.

**Cache key chính xác vẫn không bảo đảm revoke tức thì.** Cần TTL, invalidation, online check hoặc epoch theo SLA.

### 15.2. TOCTOU khi grant thay đổi

~~~text
t0 svc:orders:prod có inventory.reserve trên north.
t1 PDP trả PERMIT product-81.
t2 IAM thu hồi permission này.
t3 Service vẫn thực hiện update bằng kết quả cũ.
~~~

Nếu ACL/IAM và database nằm ở hai transaction domains, một database row version có thể không phản ánh revoke. Cần **consistency contract**: revoke có hiệu lực ở đầu request, ở commit hoặc sau khoảng propagation tối đa? Tùy action, thiết kế có thể dùng authorization epoch, near-commit check hoặc state machine tránh side effect.

**Gọi PDP hai lần không tự xóa mọi race** khi quyền vẫn có thể đổi giữa kiểm cuối và commit. Hãy mô tả mức bảo đảm thực tế.

### 15.3. TOCTOU khi đối tượng đổi tenant

~~~text
t0 product-81 thuộc tenant north.
t1 service PDP kiểm tra north và PERMIT.
t2 product-81 được chuyển sang south.
t3 UPDATE theo id mà không kiểm tenant/version.
~~~

Cần **conditional UPDATE theo ID + tenant thật + version/row lock** phù hợp, và tái xét business rules khi resource chuyển parent/tenant. Client không được tự gửi tenantId cũ làm căn cứ.

### 15.4. Propagation qua mesh, gateway, broker và cloud IAM

Thu hồi ở policy store chưa chắc đồng bộ tức thời với:

- API gateway token caches.
- Sidecar/service mesh policy snapshots.
- Service registry/group membership.
- Broker ACL caches và connections.
- Cloud STS temporary credentials.
- Database connection pools hoặc quyền thực thi trong transaction.
- Background workers và queues.

Đặt **revocation propagation SLA**, theo dõi drift, và dùng short-lived identities nhưng không hứa “revoke tức thì” khi cơ chế không bảo đảm.

### 15.5. Replay và token theft

Một access token ngắn hạn bị đánh cắp có thể bị replay trong lifetime nếu là bearer token. Có thể cân nhắc mTLS-bound tokens, proof-of-possession, sender-constraining, audience binding, JTI/replay detection hoặc server-side session revoke tùy threat model.

Không thể chỉ nhìn claim **jti** rồi kết luận replay đã bị ngăn; cần thực thi cơ chế lưu/check nếu policy đòi one-time.

## 16. Xử lý lỗi trong service identity và service authorization

Một request giữa microservices có thể lỗi theo những nguyên nhân khác nhau:

| Trường hợp | Ý nghĩa | Hướng xử lý |
| --- | --- | --- |
| Thiếu service credential | Không xác thực được | 401/UNAUTHENTICATED theo giao thức |
| Chữ ký/issuer/audience token sai | Authentication invalid | 401, không thực thi |
| mTLS peer identity không thuộc trust | Authentication failure | Reject handshake/connection |
| Service xác thực đúng nhưng thiếu action | Authorization DENY | 403/PERMISSION_DENIED |
| Service có grant route nhưng object ngoài tenant | Object-level DENY | 403 hoặc 404-hide-existence theo contract |
| Delegated token không bound với calling service | Delegation invalid | DENY, audit |
| User actor có token hợp lệ nhưng thiếu object grant | Business DENY | Không thực thi |
| Policy trả NOT_APPLICABLE | Không tìm thấy allow rule | Default deny |
| Policy trả INDETERMINATE | Không xác minh được | Fail closed; thường 503 khi outage tạm |
| IAM/PIP/PDP timeout | Dependency unavailable | Không fallback dùng admin credential |
| Credential hết hạn sau khi job enqueue | Identity/authorization không còn hợp lệ | Revalidate hoặc scoped delegation theo contract |
| Resource version conflict | Trạng thái đã đổi | 409/412 theo HTTP contract sau disclosure checks |
| Database đã commit, response timeout | Outcome unknown phía caller | Idempotency và trạng thái giao dịch |
| Broker publish timeout | Không biết message đã persist chưa | Outbox, event IDs và retry an toàn |

Không nên biến mọi lỗi thành “access denied” trong audit, vì vận hành cần phân biệt **service không có quyền** với **identity provider đang lỗi**. Nhưng **dù lỗi là gì, protected side effect không được thực thi khi thiếu PERMIT**.

### 16.1. Cơ chế fail-safe không được tạo đường vòng

Anti-pattern:

~~~typescript
// SAI: đường fallback dùng root client khi service authn fail.
try {
  return await inventoryClient.reserve(input, serviceToken);
} catch (err) {
  return await rootInventoryClient.reserve(input);
}
~~~

Một hệ thống có thể có break-glass được phê duyệt riêng, nhưng nó không phải “nếu authz lỗi thì tự dùng quyền admin”; phải có identity actor thật, scope hẹp, approval, expiry, audit và hậu kiểm.

### 16.2. Thông điệp lỗi không tiết lộ identity metadata

Nếu service không được biết tài nguyên thuộc tenant khác, error không nên trả **real resource tenant, owner, policy role path hoặc secret**. Internal audit có thể lưu reason chi tiết theo quyền truy cập hạn chế, còn public response dùng mã an toàn, requestId và HTTP/gRPC semantics phù hợp.

### 16.3. Retry có thể lặp business action

Một HTTP 503 hoặc timeout không luôn chứng minh action chưa commit. Với **payment.intent.create**, **inventory.reserve**, **role.grant**, retry phải có idempotency key/transaction semantics để tránh tác dụng lặp. Token expiry không được khiến worker retry bằng một identity quyền rộng hơn.

## 17. Audit, monitoring và điều tra hoạt động service identity

### 17.1. Audit giữ cả service và business actor

Một event mẫu:

~~~json
{
  "eventId": "audit-svc-771",
  "requestId": "req-811",
  "time": "2026-11-28T10:30:00Z",
  "servicePrincipalId": "svc:orders:prod",
  "serviceCredentialReference": "cred-rotating-17",
  "delegatedActorReference": "user:an",
  "delegationReference": "delegate-118",
  "targetService": "inventory-api",
  "action": "inventory.reserve",
  "resourceId": "product-81",
  "resourceTenantId": "north",
  "environment": "production",
  "policyVersion": "service-identity-v5",
  "serviceDecision": "PERMIT",
  "userDecision": "DENY",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

**Điều đáng chú ý:** Service được PERMIT nhưng user không được PERMIT, do đó **enforcement vẫn blocked**. Nếu log chỉ ghi serviceDecision=PERMIT, người vận hành có thể hiểu nhầm authorization đã thành công.

### 17.2. Phân biệt decision, enforcement, commit

~~~text
Authorization: service PERMIT + delegated user DENY
Enforcement: blocked
Execution: not_started
~~~

khác:

~~~text
Authorization: both PERMIT
Enforcement: allowed
Execution: database_version_conflict / rolled_back / committed
~~~

Một lỗi nghiêm trọng cần cảnh báo là **DENY nhưng business transaction vẫn committed** hoặc một service được giao action hẹp nhưng có truy cập data ngoài scope.

### 17.3. Giữ bí mật credential trong log

Không ghi:

- Access/refresh tokens, JWT raw, authorization headers, session cookies.
- Private keys, mTLS key material, ServiceAccount tokens.
- Cloud STS credentials, client secrets, Kubernetes secrets.
- Payload chứa PII hay business secrets không cần cho quyết định.
- Full user identity claims, email/phone hoặc request body nhạy cảm khi không có mục đích.

Dùng **credential ID/key ID reference, service principal, action, resource type/scope, policy version và safe reason code** để audit. Chính audit cũng cần IAM/tenant restrictions và retention.

### 17.4. Các chỉ số giám sát

| Metric | Ý nghĩa |
| --- | --- |
| service_authn_failed_total | Credential/mTLS/JWT xác thực thất bại |
| service_authn_wrong_audience_total | Token bị dùng sai service |
| service_authz_denied_total | Service/action/resource bị từ chối |
| service_authz_cross_tenant_denied_total | Cố truy cập ngoài tenant |
| service_delegation_invalid_total | Delegation thiếu binding/expiry/scope |
| service_business_authz_denied_total | Workload PERMIT nhưng user/business DENY |
| service_identity_revocation_lag_seconds | Độ trễ thu hồi |
| service_credential_near_expiry_total | Credential gần hết hạn |
| service_policy_indeterminate_total | PDP/PIP không thể quyết định |
| service_policy_drift_total | Desired vs actual grants khác nhau |
| service_iam_wildcard_grants_total | Các grants quá rộng cần review |
| service_unauthorized_control_plane_total | Attempt tạo role/secret/SA ngoài quyền |
| service_authz_enforcement_mismatch_total | Denied action nhưng side effect vẫn xảy ra |
| service_replay_or_duplicate_total | Request/job trùng cần xử lý |
| service_legacy_shared_secret_usage_total | Dùng credentials lâu dài/dùng chung cần giảm |
| service_unexpected_identity_assumption_total | Workload nhận/assume identity không nằm trong allowlist |

Không dùng nguyên token, requestId hoặc hàng triệu user IDs làm nhãn metrics. Chi tiết để trong audit có giới hạn truy cập.

### 17.5. Điều tra khi service bất ngờ được PERMIT

1. Xác minh **identity thật** qua issuer, token subject, peer mTLS hoặc workload attestation.
2. Truy nguồn **effective grants** từ role, group, cloud IAM, resource policy, mesh, DB và broker.
3. Xác định audience, action, tenant/resource và các claims ABAC đã được tin.
4. Kiểm tra token/credential có bị replay, leak, reuse giữa environments hay workloads không.
5. Xem delegated user context, request purpose và workflow state.
6. Đối chiếu PDP decision với DB/broker commit và audit output.
7. Sửa policy/identity binding/secret; invalidate cache và đánh giá lại các phiên đang hoạt động.
8. Chạy regression/negative tests trước khi khôi phục quyền nhạy cảm.

**Service identity không chỉ được quản lý trong Identity Provider.** Rà soát cả đường thực thi ở mesh, API, database, broker, workload registry và deploy pipeline mới thể hiện effective authorization.

## 18. Ma trận kiểm thử Service identity

**Dữ liệu giả lập:**

- Tenant **north** và **south**.
- Services **svc:orders:prod**, **svc:inventory:prod**, **svc:payments:prod**, **svc:billing-engine:prod**, **svc:analytics:prod** và bản staging tương ứng.
- User **An** thuộc north, có quyền tạo order north; user **Bình** thuộc south.
- Stock **stock-N81** ở north, stock **stock-S91** ở south.
- Token service dùng issuer tin cậy, tách audience **inventory-api** và **payment-api**.
- Một số workloads dùng mTLS/SPIFFE; một số dùng OIDC federation/managed identity.
- Có gateway, service mesh, PDP, authorization caches, database, event broker, background worker và audit.

### 18.1. Authentication và workload binding

| Test | Kết quả mong đợi |
| --- | --- |
| svc:orders:prod trình token đúng issuer, audience, expiry | Có thể xác thực, chưa tự PERMIT |
| Không có service credential | Không thực thi protected action |
| Token sai signature | Reject |
| Token sai issuer dù chữ ký hợp lệ với key khác | Reject |
| Token audience=payment-api gọi inventory-api | Reject |
| Token audience=inventory-api gọi payment-api | Reject |
| Token hết hạn | Reject |
| Token nbf ở tương lai ngoài clock skew đã định | Reject |
| Token dùng algorithm không trong allowlist | Reject |
| Token chứa scope được client tự sửa sau khi ký | Reject |
| Token là ID token nhưng API kỳ vọng access token | Reject theo token type/issuer contract |
| Client tự gửi X-Service-Role=admin | Không tạo permission |
| Client tự gửi X-Service-Name=payments | Không thay identity thật |
| Caller dùng credential của staging ở production | Reject theo environment/trust policy |
| Pod staging có cùng ServiceAccount name với pod prod | Không tự được quyền prod |
| ServiceAccount token có audience Kubernetes nhưng được dùng ở business API | Reject nếu API không chấp nhận audience đó |
| Workload có namespace service account sai | Không được nhận identity/role mục tiêu |
| Pod thường giả SPIFFE ID trong header | Reject |
| Certificate mTLS hết hạn | Reject |
| Certificate mTLS CA không tin cậy | Reject |
| Certificate mTLS trust domain khác policy | Reject |
| Certificate hợp lệ nhưng workload không được action | Authorization DENY |
| JWT và mTLS peer identity không khớp nhau | Reject theo binding policy |
| Service instance đã bị disable | Không dùng quyền mới ngoài revoke SLA |
| Workload mount credential không thuộc mình | Phát hiện credential boundary failure |
| Static API key bị lộ và dùng từ workload lạ | Detect/revoke theo threat model |
| CI runner không đúng repo/branch/environment cố nhận cloud role prod | Reject federation trust conditions |
| Service có cloud managed identity nhưng role quá rộng | Negative permissions test phát hiện overgrant |

### 18.2. Authorization theo action, resource, tenant

| Test | Kết quả mong đợi |
| --- | --- |
| Orders service reserve stock north theo order đã được phép | Có thể PERMIT |
| Orders service gọi payment.release | DENY |
| Orders service gọi roles.assign | DENY |
| Orders service gọi inventory.adjust không có grant | DENY |
| Orders service có inventory.reserve scope nhưng stock ở south | DENY nếu delegated tenant north |
| Client gửi tenantId=north cho stock ở south | Server tin tenant thật, DENY |
| Client gửi ownerId=An và authorized=true | Không tạo PERMIT |
| Orders service có grant Read stock nhưng dùng route Delete | DENY |
| Service có Read object-81, thử đọc object-82 ngoài ACL | DENY |
| Service role có grant tenant-wide nhưng object-level policy hạn chế | Chỉ PERMIT khi cả hai rào chắn thỏa |
| Resource classification bị tăng lên restricted | Reevaluate ABAC/field permissions |
| Resource chuyển project/tenant sau policy check | Conditional operation bảo vệ scope/version |
| Unknown action mới thêm vào API | Default deny |
| No matching policy | NOT_APPLICABLE, không PERMIT |
| Explicit DENY áp dụng dù role khác có PERMIT | Theo combining/mandatory policy, không bypass |
| PDP trả INDETERMINATE | Fail closed |
| IAM/PIP timeout | Không fallback admin service account |
| Gateway PERMIT route nhưng service object-level DENY | Không thực thi |
| Mesh PERMIT peer nhưng business PDP DENY | Không thực thi |
| Broker cho service publish nhưng business actor thiếu quyền tạo event | Không tạo business event |
| Shared database root bypass RLS của app | Test phát hiện thiếu data boundary |
| Service có DB role chỉ đọc nhưng cố ALTER/DROP | DENY ở DB |
| Service có KMS decrypt north nhưng cố decrypt key south | DENY |
| Service có quyền write orders topic nhưng cố consume payments topic | DENY |

### 18.3. Delegation và người dùng thực

| Test | Kết quả mong đợi |
| --- | --- |
| Orders service và An đều PERMIT inventory.reserve | Có thể xử lý nếu business state hợp lệ |
| Orders service PERMIT, An DENY | Không reserve |
| An PERMIT, service caller không có quyền | Không reserve |
| Calling service đưa token delegated dành cho service khác | Reject |
| Delegated token được phát cho service A nhưng dùng từ service B | Reject caller binding |
| Delegation scope là read, gọi update | DENY |
| Delegation scope chỉ north, resource ở south | DENY |
| ActorUserId bị đổi trong request body | Không thay user identity đáng tin |
| Service tự xin token cho user finance_admin khác | STS/PDP không tự cấp nếu không có delegation |
| User An bị revoke role khi token chưa hết hạn | Xử lý theo authz freshness/revocation SLA |
| User account bị disable khi job đang chờ | Reauthorize hoặc scoped delegation theo policy |
| Support impersonation read-only gọi MFA disable | DENY cả ở downstream |
| Payment-service chỉ thấy service role nhưng không xét user/payment object | Negative test phải phát hiện confused deputy |
| Một scheduled job không có user actor thật | Dùng system-purpose principal/scope, không user giả |
| Attacker gửi isScheduled=true để kích hoạt billing engine | Không tạo system-purpose grant |
| Chain order→inventory→payment dùng token all-services | Test phát hiện audience/scope quá rộng |
| Correlation ID của request bị attacker sửa | Không dùng correlation ID như authorization |
| Token delegated bị replay | Chặn/giới hạn theo binding, TTL, idempotency và policy |
| Worker nhận message với actorRole=admin trong header | Không tin header làm quyết định quyền |

### 18.4. Vòng đời credentials và consistency

| Test | Kết quả mong đợi |
| --- | --- |
| Service token bị rotate, key mới hợp lệ | Workload tiếp tục hoạt động theo policy |
| Token cũ sau revoke/expiry | Reject theo SLA |
| JWKS/key rollover | Không chấp nhận key ngoài issuer trust, không gây fail-open |
| Issuer key service unreachable | Không cho phép token chưa kiểm chứng mới |
| Stale role cache sau khi revoke service grant | Không dùng vượt freshness SLA |
| Principal disabled ở registry nhưng JWT vẫn còn hạn | Quyết định theo principal status/freshness |
| Service account bị xóa nhưng pod cũ còn sống | Không dùng quyền ngoài revocation policy |
| Policy mới giới hạn inventory.reserve vào north | Không tiếp tục ALLOW south do cache |
| PDP trả PERMIT rồi tenant của stock thay trước commit | Transaction/conditional update ngăn ghi sai scope |
| Grant được revoke giữa check và commit | Kiểm mức consistency đã định, không hứa revoke tức thì nếu không có cơ chế |
| Service identity đổi tên khi rollout | Không mở quyền bằng tên alias sai hoặc dùng principal cũ ngoài policy |
| Credentials trong logs | Secret scanning/test phát hiện leakage |
| Static key dùng chung ở nhiều services | Review và giảm phạm vi/rủi ro |
| Cloud role wildcard bất ngờ mở quyền service mới | Effective grants drift detection |
| Mesh policy chưa đồng bộ trên một sidecar | Kiểm propagation và policy fail closed |
| Retry sau 503 của inventory.reserve | Idempotency, không double reserve |
| Token expiry làm worker retry bằng credential root | Không có fallback quyền cao |
| Background job pending sau khi principal bị disable | Revalidate/stop theo policy |
| Service decommission nhưng grants/keys còn | Orphan identity audit phát hiện |
| Credential issuance xảy ra ngoài approval workflow | Control-plane alert/deny |

### 18.5. Audit và phản hồi

| Test | Kết quả mong đợi |
| --- | --- |
| Service DENY nhưng DB vẫn UPDATE | Phát hiện enforcement mismatch |
| Service PERMIT, user DENY nhưng API trả success | Phát hiện thiếu dual authorization |
| User và service PERMIT, transaction conflict | Audit outcome conflict, không committed |
| Public error tiết lộ tenant thực của object ngoài quyền | Sanitized 403/404 theo disclosure policy |
| Raw JWT/client secret ghi vào audit | Test phát hiện secret leak |
| Audit chỉ có userId mà không có calling service | Test phát hiện thiếu attribution |
| Audit chỉ có serviceId khi action thay user | Test phát hiện thiếu actor attribution |
| Policy version thiếu trong sự kiện nhạy cảm | Traceability failure |
| Metrics có user ID/token làm high-cardinality labels | Sửa cấu trúc metrics |
| RequestId client tự khai chứa newline/log injection | Validate hoặc sinh server ID |
| Cross-tenant access spike từ một service | Alert/incident review |
| Workload hợp lệ gọi action không bình thường nhiều lần | Alert dựa trên behavior và policy |
| IdentityPIP unavailable nhưng error converter trả 200 | Test phát hiện fail-open |

**Test phải chạy qua PEP/API và database/broker thực**, không chỉ unit test function so service name. Với token/certificate, dùng **issuer/audience/trust đúng và sai** theo fixtures, kiểm tra không có dữ liệu hoặc side effect khi DENY.

### 18.6. Kiểm thử “đổi một biến”

Giữ bối cảnh:

~~~text
caller service = svc:orders:prod
delegated user = user:an
action = inventory.reserve
resource = stock-N81
tenant = north
audience = inventory-api
~~~

Sau đó:

1. Đổi **service** sang svc:analytics:prod → DENY.
2. Đổi **user** sang user không có grant → DENY.
3. Đổi **action** thành inventory.adjust → DENY.
4. Đổi **resource** sang stock-S91 thuộc south → DENY.
5. Đổi **audience** thành payment-api → reject authentication.
6. Giữ mọi thứ, revoke service principal → reject theo SLA.
7. Giữ mọi thứ, revoke user grant → business DENY theo SLA.
8. Giữ mọi thứ, đổi stock version khi concurrent reserve → conflict, không overbook.
9. Giữ mọi thứ, token missing/invalid → không business side effect.
10. Giữ mọi thứ, gọi đường GraphQL/batch/worker thay vì REST → cùng bất biến quyền.

## 19. Bài tập tình huống: service account mạnh che lấp quyền user

**Bối cảnh:** Một SaaS có tenant **atlas** và **nova**, chạy Kubernetes và dùng cloud managed IAM.

- User An thuộc atlas, có quyền tạo order nhưng không được release payment.
- User Bình thuộc nova, chỉ được xem order của nova.
- **orders-service** chạy với ServiceAccount **orders-sa** và có mTLS identity **svc:orders:prod**.
- **inventory-service** chỉ nhận service credential có audience **inventory-api**.
- **payments-service** chấp nhận access token do cùng issuer cấp nhưng chưa kiểm tra audience.
- **billing-worker** dùng cloud IAM role cho phép charge invoices của nhiều tenants.
- Gateway xác thực user nhưng chuyển **X-User-Id** và **X-Tenant-Id** vào downstream mà không strip header do client gửi.
- orders-service dùng quyền service role mạnh để gọi **payment.release** mà chưa kiểm tra quyền An.
- Một pod test trong namespace khác có thể chọn ServiceAccount **orders-sa** do policy triển khai quá rộng.
- payments-service cho phép token inventory-api gọi payment route vì chỉ kiểm signature.
- PDP có cache PERMIT theo **action + serviceId**, không đưa tenant/resource/user.
- Một background job được enqueue với tenantId=nova do client gửi và service worker dùng admin credential.
- Team vừa revoke grant của billing-worker nhưng token tạm thời vẫn còn hạn.
- Audit chỉ ghi **servicePrincipal=orders-service**, không ghi user actor hoặc tenant/resource thật.

**Câu hỏi:**

1. orders-service được xác thực bằng mTLS có đồng nghĩa được payment.release không?
2. Vì sao payment-service phải kiểm token audience?
3. User An có order.create thì có tự được payment.release không?
4. Gateway tin X-User-Id/X-Tenant-Id client gửi sẽ tạo đường lạm dụng nào?
5. Một pod test lấy identity orders-sa gây rủi ro gì?
6. Cache PERMIT theo action+serviceId thiếu yếu tố nào?
7. Billing-worker có quyền charge nhiều tenants có nghĩa caller tùy chọn tenantId sẽ hợp lệ không?
8. Nên dùng quyền user hay quyền system-purpose cho scheduled charge?
9. Delegated token cần bind những danh tính và thuộc tính nào?
10. Khi token inventory-api được dùng ở payments-service, phải trả kết quả gì?
11. Khi grants bị revoke nhưng token chưa expiry, có thể hứa thu hồi tức thì không?
12. Nếu payment resource chuyển tenant sau PDP check, cần bảo vệ commit thế nào?
13. Sửa audit để truy cứu được ai/cái gì thực hiện payment action ra sao?
14. Bộ negative tests quan trọng nhất để chứng minh bản vá có hiệu quả là gì?
15. Nên tách roles của orders, inventory, payments, billing-worker và deployment pipeline ra sao?
16. Nếu STS/PDP outage, có nên dùng root credential cho workflow khỏi bị dừng không?
17. Tại sao ServiceAccount và Kubernetes RBAC không đủ cho business authorization?
18. Nếu worker nhận event có actorRole=finance_admin, có nên tin không?

### 19.1. Gợi ý lời giải

1. **Không.** mTLS xác minh workload peer; payment.release vẫn phải có action/resource/business authorization và SoD/approval.
2. Audience tránh một access token cấp cho inventory được dùng sai sang payment, ngăn token confusion.
3. **Không.** order.create và payment.release là actions khác nhau, có ràng buộc riêng.
4. Client có thể giả user/tenant admin để hưởng quyền; phải strip headers, bảo vệ gateway→backend và dùng verified context.
5. Pod không được phép có thể mạo danh orders-service; phải ràng buộc workload attestation, SA/namespace/deploy permission.
6. Thiếu **delegated actor, tenant, resource ID/metadata, policy version, grant/credential revision, ABAC context** và cơ chế invalidate/recheck.
7. **Không.** Billing worker phải xác minh trusted job purpose, invoice tenant thật, action và scope được giao.
8. Scheduled workflow có thể dùng **system-purpose principal/job authorization**, không bịa user finance admin; nếu làm thay user phải có delegated grant thực.
9. Caller service, user actor, target audience, action, tenant/object scope, expiry, issuer và token/session reference; revoke policy phù hợp.
10. **Reject** vì token sai audience dù chữ ký hợp lệ.
11. Không mặc định. Cần kiểm tra revocation epoch/online status hoặc mô tả TTL/propagation SLA thật.
12. Conditional DB operation với tenant/version/lock và consistency policy đủ mạnh, tránh update theo ID thuần.
13. Lưu **authenticated service, delegated user, verified tenant, resource, action, policy revision, decision, enforcement và commit outcome**, không log raw token.
14. Kiểm **wrong audience, spoofed header, cross-tenant, missing user grant, service-only PERMIT, pod sai SA, stale cache, revoke race, PDP timeout, worker privilege** và kết quả DB.
15. Mỗi workload chỉ có actions cần thiết; tách data plane khỏi IAM/deploy/secret admin, tránh shared root và cluster-wide wildcard.
16. **Không.** Root fallback sẽ biến outage thành fail-open; cần fail closed hoặc workflow break-glass riêng có kiểm soát.
17. Kubernetes SA xác thực workload và RBAC quản lý Kubernetes resources; business API cần quyền theo invoice/tenant/action.
18. **Không.** Event payload/header có thể bị giả; cần producer provenance, business state và PDP/ủy quyền đáng tin.

## 20. Checklist thiết kế Service identity

- [ ] Mọi service/workload có identity rõ, owner và business purpose.
- [ ] Không dùng IP, DNS, shared secret hoặc network membership làm bằng chứng quyền duy nhất.
- [ ] Phân biệt user actor, authenticated service caller và delegated principal.
- [ ] Chọn cơ chế workload identity phù hợp: mTLS/SPIFFE, OAuth2, OIDC federation hoặc cloud managed identity.
- [ ] Token verification kiểm issuer, signature/introspection, audience, expiry, token type và subject mapping.
- [ ] Workload attestation ràng buộc đúng pod/namespace/SA/deployment với identity được cấp.
- [ ] Kubernetes ServiceAccount và Kubernetes RBAC không được nhầm với business API permission.
- [ ] Mỗi service role có action/resource/tenant/environment scope tối thiểu.
- [ ] Policy ABAC, owner/ACL/ReBAC và mandatory DENY được kết hợp khi cần.
- [ ] Service-to-service route permission không thay object-level authorization.
- [ ] Lời gọi thay user kiểm cả service scope và user/delegated scope.
- [ ] Token exchange chỉ cấp audience/scope hẹp, không tự nâng quyền actor.
- [ ] Gateway không tin identity headers client khai, ngăn đường bypass trực tiếp.
- [ ] Service mesh có thể bảo vệ peer nhưng business PEP vẫn enforce đúng object/action.
- [ ] Shared multi-tenant services phải bind trusted tenant/job/resource cho mỗi request.
- [ ] Không dùng service/root/admin identity chung để bỏ qua authorization khi error.
- [ ] Phân tách DB, broker, storage, KMS và IAM roles cho từng workload.
- [ ] Dùng short-lived credentials, rotation và revocation, hạn chế static secrets.
- [ ] Tách quyền phát hành credential/quản lý policy khỏi data-plane service role.
- [ ] Cấu hình cloud federation trust policy giới hạn issuer/audience/subject/workload.
- [ ] Access token không được dùng sai audience và không forward tùy tiện qua mọi hop.
- [ ] Cache PERMIT không tái sử dụng sai service/user/action/tenant/resource/context.
- [ ] Có revocation propagation SLA và kiểm thử stale credential/grants.
- [ ] Transaction dùng điều kiện tenant/version để chống TOCTOU ở dữ liệu.
- [ ] Background jobs và events kiểm provenance, delegated/system purpose, workflow state, idempotency.
- [ ] PIP/PDP unavailable hoặc decision INDETERMINATE phải fail closed.
- [ ] Error contract phân biệt authn/authz/outage và không tiết lộ metadata ngoài quyền.
- [ ] Audit giữ service caller, user actor khi có, action, resource, tenant, policy version và outcome.
- [ ] Negative tests bao phủ audience, issuer, mTLS trust, SA spoofing, cross-tenant, delegation và credential revocation.
- [ ] Soát orphan identities, wildcard IAM grants, policy drift và credential leaks định kỳ.
- [ ] Đánh giá sự cố giả danh/compromise workload trên toàn bộ API, DB, broker và CI/CD.

## Ghi nhớ

**Service identity xác minh dịch vụ/workload nào đang gọi, nhưng không tự cấp quyền trên mọi API hoặc tài nguyên.** Trong microservices, mỗi hop cần có **workload authentication** và **server-side authorization theo principal–action–resource–context**, đồng thời phải giữ **user actor/delegated principal** khi thực hiện nghiệp vụ thay người dùng. **mTLS, SPIFFE, OAuth2, OIDC federation, Kubernetes ServiceAccounts và cloud managed identities** là các cách chứng minh hoặc phát hành identity; **RBAC/ABAC, tenant/object scope, mandatory DENY và business PDP** mới quyết định action cụ thể được PERMIT. Với **least privilege, audience binding, token rotation/revocation, chống confused deputy, fail closed, conditional transactions, audit và negative tests**, hệ thống có thể giới hạn ảnh hưởng khi một workload bị cấu hình sai hoặc bị chiếm quyền.









