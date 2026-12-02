# Service-to-service authorization — Phân quyền giữa các dịch vụ trong kiến trúc microservices

> **Chương:** Microservices  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Trọng tâm:** Khi một dịch vụ gọi dịch vụ khác, server đích phải xác minh **danh tính workload gọi** và quyết định **service nào được làm hành động gì trên tài nguyên nào, của tenant nào, trong bối cảnh nào**. Kết nối nội bộ, mTLS hoặc token hợp lệ **không tự tạo quyền nghiệp vụ**.

Một nền tảng SaaS có luồng:

~~~text
Browser -> API Gateway -> order-service -> invoice-service
                                     \-> notification-service
batch-worker -----------------------> invoice-service
support-service --------------------> invoice-service
~~~

Một lời gọi:

~~~http
POST /internal/tenants/t1/invoices/inv42/approve
Authorization: Bearer <service-token>
Content-Type: application/json

{"approvedBy":"u17","tenantId":"t1"}
~~~

Nếu `invoice-service` chỉ xác minh rằng request đến từ một service đã kết nối mTLS, service này có thể bị lợi dụng để chọn hóa đơn tenant khác, giả người phê duyệt hoặc thực hiện hành động vượt quyền. `order-service` có thể cần đọc invoice để hiển thị đơn hàng, nhưng **không vì thế được approve, xóa hoặc refund invoice**.

**Service-to-service authorization** là việc cấp và thực thi **quyền của workload/service gọi tới API/tài nguyên thuộc service khác**, có thể kèm quyền được ủy quyền bởi end user, tenant/object policies, ABAC workflow, deny rules và audit. Đây là phần mở rộng tự nhiên của mô hình **subject – action – resource – context**, RBAC, ABAC, object-level, tenant isolation và server-side enforcement.

### Kết quả học tập

Sau bài học, người học có thể:

- Phân biệt service authentication, service authorization và user delegation/on-behalf-of.
- Thiết kế workload identity và service permissions theo least privilege.
- Hiểu mTLS, service mesh, SPIFFE-style identities, OAuth 2.0 service tokens, audience/scope/expiry.
- Chặn token substitution, confused deputy, BOLA, BFLA và lateral movement.
- Áp dụng PEP/PDP/PIP/PAP tại service đích, kiểm actor service, user, tenant, action và resource.
- Viết ví dụ TypeScript middleware/PDP, guarded SQL, authorization trên gRPC, queue và worker.
- Thiết kế policy versioning, token rotation/revocation, consistency, audit và ma trận kiểm thử.

## 1. Authentication khác authorization giữa các service

**Service authentication** trả lời: “Request này chứng minh danh tính workload nào?”  
**Service authorization** trả lời: “Workload đó được làm gì trên API/action/resource này?”  
**End-user authorization** trả lời: “Nếu lời gọi đại diện người dùng, người dùng có quyền đó trên object cụ thể không?”

Ví dụ:

~~~text
callerService = service:order-service
targetService = service:invoice-service
businessAction = invoice.readSummary
resource = invoice:inv42
resourceTenant = t1
originalUser = user:u17 (nếu có delegated flow)
~~~

Một certificate mTLS hợp lệ có thể xác định `order-service`. Nó **không chứng minh** `order-service` có quyền `invoice.approve`, và không chứng minh `u17` đã phê duyệt.

| Kiểm tra | Loại | Ví dụ |
|---|---|---|
| Chứng thư/token hợp lệ? | Authentication | Verify certificate, JWT signature, issuer/audience |
| Service được gọi function? | Function-level | `order-service` có `invoice.readSummary` |
| Tenant được phép? | Tenant-level | Grant cho `t1` |
| Object được phép? | Object-level | `inv42` thuộc đúng tenant/order |
| User gốc có quyền? | Delegated authorization | `u17` có quyền xem `inv42` |
| State/business policy hợp lệ? | ABAC/SoD | Invoice ở state thích hợp, approval độc lập |
| Field nào được xuất? | Field-level | Amount được đọc, không lộ payment secret |
| Quyền còn hiệu lực lúc ghi? | Enforcement | Conditional update/transaction |

**Authenticated ≠ authorized.** Không bỏ object-level checks vì service gọi là “nội bộ”.

## 2. Phân biệt actor, workload và resource

Trong microservices, “ai đang gọi” đôi khi có nhiều lớp:

| Thành phần | Ý nghĩa | Nguồn tin cậy |
|---|---|---|
| `callerService` | Workload trực tiếp gọi API đích | Validated mTLS/token |
| `targetService` | Workload/API nhận request | Service routing/audience |
| `originalUser` | End user khởi phát yêu cầu nếu có | Validated user/delegation context |
| `effectiveSubject` | Subject dùng trong policy nghiệp vụ | PDP-defined |
| `tenantId` | Tenant của object và access scope | Trusted DB/PIP, membership |
| `resourceId` | Resource bị yêu cầu | Request ID + DB resolution |
| `delegationGrant` | Được phép thay mặt user trong action nào | Trusted issuer/authorization service |
| `purpose` | Lý do nghiệp vụ/job | Verified workflow/ticket |

### Hai kiểu operation

Machine-owned:

~~~text
retention-worker ->
document-service: document.expireByRetentionPolicy
subject = service:retention-worker
~~~

On-behalf-of:

~~~text
u17 -> order-service -> invoice-service
callerService = order-service
originalUser = u17
requestedAction = invoice.readSummary
~~~

Trong flow sau, đích thường phải kiểm **cả service caller và original user**. Không biến original user thành service và không dùng một Boolean `isInternal=true` để bỏ quyền của user.

## 3. Threat model: vì sao mạng nội bộ chưa đủ an toàn?

Những giả định nguy hiểm:

- “Chạy cùng Kubernetes namespace/VPC thì mọi service có quyền.”
- “mTLS thành công nên approve invoice được.”
- “API gateway đã xác thực user nên downstream không cần authz.”
- “`X-Service-Name` trong header là identity đáng tin.”
- “Workload có `invoice.read` thì cũng có quyền `invoice.refund`.”
- “Worker không có user nên có thể ghi mọi tenant.”
- “JWT cùng issuer thì service đích nào cũng nhận được.”
- “Nếu PDP timeout nên allow để tránh downtime.”

Rủi ro thực tế:

1. **Lateral movement:** Một service ít quyền bị chiếm và gọi API service đặc quyền cao.
2. **Confused deputy:** Service có đặc quyền bị dùng để làm thay actor không đủ quyền.
3. **Cross-tenant BOLA:** Caller chọn object ID thuộc tenant khác.
4. **BFLA:** Caller gọi nhầm action quản trị vượt scope.
5. **Token substitution:** Token có audience khác hoặc token loại khác bị nhận.
6. **Header spoofing:** Caller gửi `X-User-Id`/`X-Tenant-Id` giả.
7. **Stale grants:** Role/service grant đã thu hồi nhưng cache vẫn ALLOW.
8. **Overprivileged service principal:** Mọi workload dùng chung root secret.
9. **Data-layer bypass:** Raw SQL/worker ghi DB không qua guard.
10. **Audit mất actor:** Log chỉ ghi target service hoặc target user.

**Thiết kế với giả định một workload nội bộ có thể bị xâm nhập** và chỉ được quyền tối thiểu.

## 4. Kiến trúc zero trust và trách nhiệm các lớp

~~~mermaid
flowchart TD
    A[User hoặc Scheduler] --> B[Caller service]
    B --> C[Workload identity và token mTLS]
    C --> D[Target PEP verify caller token]
    D --> E[PIP roles membership resource tenant]
    F[PAP policies grants deny rules versions] --> G[PDP evaluate action object context]
    E --> G
    G --> H{PERMIT?}
    H -- No --> I[DENY audit]
    H -- Yes --> J[Handler repository guards]
    J --> K[DB transaction output projection]
    K --> L[Audit decision và outcome]
~~~

Vai trò:

- **PEP:** Chặn tại service đích trước side effects; gateway/mesh có thể bổ sung rào chắn.
- **PDP:** Trả PERMIT/DENY/obligations với caller, action, resource và context.
- **PIP:** Cung cấp caller identity, grants, user memberships, tenant/resource/ACL/state.
- **PAP:** Quản lý permissions, role assignments, policy versions và thu hồi.
- **Repository/DB:** Enforce đúng hàng/trường và điều kiện mutation.
- **Audit:** Ghi đủ service actor, delegated user nếu có, action/resource, decision và outcome.

**Zero trust** nghĩa là không kế thừa đặc quyền chỉ vì mạng/namespace/cluster đã được kết nối. Mỗi ranh giới phải xác minh theo bằng chứng thẩm quyền phù hợp.

## 5. Ma trận quyền giữa các service

Giả sử có:

~~~text
order-service
invoice-service
payment-service
notification-service
retention-worker
admin-service
~~~

| Caller → Target | Business action | Policy mặc định |
|---|---|---|
| order → invoice | `invoice.readSummary` | Có thể PERMIT đúng tenant/order |
| order → invoice | `invoice.approve` | DENY |
| payment → invoice | `invoice.markPaidFromVerifiedSettlement` | Chỉ khi settlement evidence hợp lệ |
| notification → invoice | `invoice.readRecipientMetadata` | PERMIT hẹp, lọc field |
| notification → invoice | `invoice.updateAmount` | DENY |
| retention-worker → document | `document.expireByRetentionPolicy` | Theo tenant/job scope |
| admin → invoice | `invoice.refund` | Không tự PERMIT vì tên “admin” |
| Unknown workload → bất kỳ target | Bất kỳ action | DENY |

**Tên endpoint hoặc tên service không tự ban quyền.** Một `POST /internal/invoices/markPaid` phải map tới business action chính xác.

Một permission catalog:

~~~text
invoice.readSummary
invoice.readSensitive
invoice.createFromOrder
invoice.markPaidFromVerifiedSettlement
invoice.approve
invoice.cancel
invoice.refund
serviceGrant.manage
~~~

Service chỉ cần `invoice.readSummary` không nên được cấp wildcard `invoice.*`. Quyền đọc không tự cấp quyền ghi, approve, refund hoặc cấp quyền mới.

## 6. Workload identity: xác định đúng service đang gọi

Một **workload identity** được cấp cho tiến trình/service chứ không phải người dùng. Có thể được thể hiện bằng:

- **mTLS client certificate** liên kết workload và CA đáng tin.
- **SPIFFE-style ID** như `spiffe://prod.example/ns/orders/sa/order-service` trong hệ thống áp dụng SPIFFE/SPIRE hoặc tương tự.
- **OAuth 2.0 client credentials** cấp access token cho service principal.
- **Cloud managed/workload identity** gắn service account runtime với identity provider.
- **Short-lived service credential/capability** có audience, scope, expiration và issuer.

Phân biệt:

~~~text
prod/order-service
staging/order-service
prod/payment-service
prod/notification-service
~~~

Không nên dùng một danh tính chung `service=backend` cho mọi workload. Môi trường staging không được tự gọi các tài nguyên production chỉ vì service có cùng tên.

### Service identity khác service permission

~~~text
Authenticated identity:
  spiffe://prod.example/ns/orders/sa/order-service

Authorization policy:
  MAY invoke invoice.readSummary
  MAY NOT invoke invoice.approve
  MAY read only invoices authorized for requested tenant/order
~~~

Certificate xác minh peer identity; nó không biết invoice thuộc tenant nào, ai tạo hóa đơn hay có rule SoD đang áp dụng.

## 7. mTLS: bảo vệ transport, không thay quyền nghiệp vụ

**Mutual TLS** cho phép client và server xác minh chứng chỉ của nhau theo trust configuration. Khi cấu hình đúng, nó cung cấp transport encryption và authentication cho peer workload.

Các yêu cầu chính:

1. Verify certificate chain, issuer/CA, expiry và expected peer identity.
2. Gắn certificate identity với workload thực, không chỉ namespace hoặc IP.
3. Tách trust domains/prod–staging hoặc quản lý federation chặt.
4. Cấp certificate ngắn hạn, tự rotate; không dùng private key chung cho nhiều service.
5. Không cấp wildcard workload identity trừ khi thật sự được thiết kế có scope chặt.
6. Nếu TLS terminate tại sidecar/ingress, phải xác định **đường nào được phép gọi app trực tiếp**.
7. Identity headers do proxy thêm phải được proxy **xóa/ghi đè** từ client; không tin giá trị tự khai.
8. Kiểm chính sách sau rotation, revoke và reconnect; long-lived connections có thể tiếp tục dùng bối cảnh đã xác thực cũ theo lifecycle.
9. Kết hợp network policy/service mesh với PEP ở service.

Một anti-pattern:

~~~ts
// SAI: attacker/client có thể tự gửi header.
const caller = request.headers["x-service-name"];
if (caller === "payment-service") {
  await invoice.markPaid();
}
~~~

Ngay cả khi mTLS thành công, server đích vẫn phải kiểm **caller có permission `invoice.markPaidFromVerifiedSettlement`**, invoice đúng tenant và settlement evidence hợp lệ.

### Service mesh là lớp phòng vệ bổ sung

Mesh có thể kiểm peer identity, allowed methods/routes hoặc một số claims. Nhưng mesh thường thiếu dữ kiện business như `invoice.ownerId`, `document.classification`, `amount`, `SoD` hoặc `expectedVersion`. Do đó **service handler và repository** vẫn phải enforce object/action/field-level policy.

## 8. OAuth service tokens: issuer, audience, scope và thời hạn

Một service access token có thể chứa payload JWT **minh họa, chưa có chữ ký**:

~~~json
{
  "iss": "https://identity.example.invalid",
  "sub": "service:order-service",
  "aud": "invoice-api",
  "scope": "invoice.readSummary",
  "tenant_scope": ["t1"],
  "iat": 1800000000,
  "nbf": 1800000000,
  "exp": 1800000900,
  "jti": "service-token-42"
}
~~~

Điều kiện cần:

- `iss` nằm trong trusted issuers, token signature/alg được library chuẩn verify.
- `aud` chứa **đúng target API**, không chỉ cùng tổ chức.
- `sub`/`client_id` được hiểu theo hợp đồng issuer và ràng buộc service principal.
- `scope` là quyền tối đa mà issuer cấp cho token; target phải map tới action chính xác.
- `tenant_scope` là custom claim và **chỉ đáng tin khi do issuer được phép cấp**; tenant thực còn phải kiểm với resource.
- `iat`, `nbf`, `exp` tuân validation thời gian và clock skew được cấu hình hợp lý.
- `jti` có thể dùng cho audit/denylist/replay policy, không tự chứng minh permission.
- Không nhận token từ query string hay log raw token.
- TTL ngắn, refresh/rotation được bảo vệ; short TTL không thay revoke design.

Một token `invoice.readSummary` **không cho service đọc tất cả invoices** vì mỗi invoice còn chịu tenant, user delegation, object ACL và data classification.

### Chống token substitution

~~~text
Token A:
  aud = notification-api
  scope = notification.send

Request:
  POST invoice-api/invoices/inv42/approve
~~~

Dù JWT có signature hợp lệ từ issuer chung, `invoice-service` phải từ chối vì **audience không hợp lệ**, scope không phù hợp và action trái policy.

Nếu một token được phát cho nhiều audience, phải có lý do bảo mật/kiến trúc rõ, không mặc định chia sẻ toàn bộ access token giữa các service.

## 9. Client credentials khác quyền đại diện người dùng

**Client credentials** là flow máy gọi máy, dùng danh tính service:

~~~text
subject = service:retention-worker
action = document.expireByRetentionPolicy
resource = document:doc42
context = approvedJobId, tenant t1, retention policy version
~~~

Nó **không tạo ra bằng chứng user u17 đã đồng ý hoặc hoàn thành MFA**.

**Delegated/on-behalf-of request** có end user khởi phát:

~~~text
u17 -> order-service -> invoice-service
callerService = order-service
originalUser = u17
resource = inv42@t1
action = invoice.readSummary
~~~

Đích cần kiểm tối thiểu:

~~~text
serviceAllowed(order-service, invoice.readSummary)
AND delegationValidForUser(u17)
AND userAllowed(u17, invoice.readSummary, inv42)
AND resourceTenant(inv42) = t1
AND noExplicitDeny
~~~

Không nên chuyển tiếp một raw user bearer token cho mọi downstream không quan tâm audience và scope. Có thể dùng **token exchange/on-behalf-of** do authorization server thực hiện, tạo token riêng cho target, hoặc cơ chế delegation khác có provenance và ranh giới rõ.

## 10. Token exchange và provenance của actor chain

Một token đại diện người dùng có thể chứa claims **minh họa**:

~~~json
{
  "iss": "https://identity.example.invalid",
  "sub": "user:u17",
  "act": {"sub": "service:order-service"},
  "aud": "invoice-api",
  "scope": "invoice.readSummary",
  "tenant_id": "t1",
  "exp": 1800000900
}
~~~

Trong các thiết kế sử dụng actor-chain claims, `sub` biểu diễn user đại diện và `act` biểu diễn actor đang hành động. **Không phải mọi token exchange protocol/issuer đều phát claims theo cấu trúc này**, nên receiver phải dùng **hợp đồng issuer đã định**, không tự suy `act` luôn tồn tại.

Một flow khái quát:

~~~mermaid
sequenceDiagram
    participant U as User u17
    participant O as order-service
    participant AS as Authorization server
    participant I as invoice-service
    U->>O: GET order invoice view
    O->>AS: Request delegated token for invoice-api
    AS-->>O: Audience-scoped token with user/actor provenance
    O->>I: GET inv42 + delegated token + workload identity
    I->>I: Verify target audience caller actor user scope tenant
    I->>I: Check object permission and fields
    I-->>O: Only authorized invoice summary
~~~

**Không được cho service tự đặt `act=user:u17` hoặc `userId=u17` trong JSON rồi tin là ủy quyền.** Provenance phải được xác minh từ identity provider/authorization server, signed capability hoặc nguồn tin cậy tương đương. Nếu dùng mTLS và token, cần định nghĩa rõ có ràng buộc token với workload hay không và xử lý khi claims mâu thuẫn với peer certificate.

### Token forwarding cần giới hạn rõ

Nếu một API gateway nhận user token `aud=gateway` rồi forward nguyên token sang `invoice-service`, backend invoice không được chấp nhận token sai audience chỉ vì qua gateway. Phải dùng token phù hợp target hoặc kiến trúc mà receiver xác minh trust/authentication context một cách có cơ sở.

## 11. Confused deputy: service bị lợi dụng làm thay việc cấm

Tình huống:

~~~text
u17 được xem order ord42 của tenant t1.
order-service có service token đọc invoice trong nhiều tenants.
u17 gửi invoiceId=inv44 thuộc tenant t2 trong query.
order-service dùng service credential đọc inv44 rồi trả cho u17.
~~~

Nếu `invoice-service` chỉ kiểm service token mà bỏ user/tenant/object context, `order-service` trở thành **confused deputy**.

Phòng vệ kết hợp:

1. `order-service` kiểm user có được gọi nghiệp vụ này không.
2. `invoice-service` verify caller service identity, target audience và service permission.
3. Delegated context/user authority phải được xác minh (không tin user ID raw).
4. Invoice tenant/order linkage và user permission phải được kiểm từ DB/PIP.
5. Data layer query có `tenant_id`, `invoice_id`, order link/ACL guards.
6. Trả chỉ fields `invoice.readSummary`, không trả full invoice entity.
7. Audit cả user u17, caller order-service, invoice và outcome.
8. Không cho request “internal” bypass bởi caller là order-service.

### Không dùng `isAdminService` làm shortcut

Một service `admin-service` vẫn phải có permission cụ thể cho `invoice.cancel` hoặc `user.roleGrant`, approval/SoD nếu cần. Nếu có break-glass, phải là **policy khẩn cấp riêng**, scope/time/actor/audit rõ, không là header `skipAuthorization=true`.

## 12. Quyền hiệu lực: giao của nhiều điều kiện

Một công thức cho delegated flow:

~~~text
PERMIT =
  ValidCallerIdentity
  AND ValidTokenForTargetService
  AND CallerAllowedForBusinessAction
  AND ValidDelegationForOriginalUser
  AND OriginalUserAllowedOnResource
  AND TenantAndObjectScopeSatisfied
  AND WorkflowStateAndABACSatisfied
  AND NoExplicitDeny
~~~

Đối với machine-owned flow:

~~~text
PERMIT =
  ValidWorkloadIdentity
  AND ServicePrincipalHasExactActionGrant
  AND JobPurposeOrTriggerAuthorized
  AND TenantResourceScopeSatisfied
  AND BusinessStateAndHardConstraintsSatisfied
  AND NoExplicitDeny
~~~

**Không cố tạo `userId=system` rồi tự động cho toàn quyền.** Machine-owned jobs cần service principal, action và scope hợp lệ, không phải user giả.

Ví dụ:

~~~text
order-service: invoice.readSummary=t1
user u17: invoice.readSummary(inv42@t1)=true
=> có thể PERMIT nếu context/field policy đạt.

order-service: invoice.approve=false
user u17: invoice.approve(inv42@t1)=true
=> DENY vì service không có action grant.

order-service: invoice.readSummary=t1
user u17: invoice.readSummary(inv44@t2)=false
=> DENY dù service có khả năng kỹ thuật truy vấn DB.
~~~

**Không dùng union giữa quyền service và quyền user** để tăng quyền. Với một số workflow hỗ trợ riêng, có thể có explicit support action và approval riêng; không giả đó là user thường có quyền rộng hơn.

## 13. Nguồn dữ kiện tin cậy và tenant isolation

Một request có thể chứa:

~~~http
GET /tenants/t1/invoices/inv42
X-User-Id: u17
X-Tenant-Id: t2
X-Service-Name: payment-service
~~~

Header này có thể bị giả. Server đích nên:

- Lấy `callerService` từ verified mTLS identity hoặc service access token.
- Lấy user gốc từ verified delegated token/capability, không tự dùng `X-User-Id` không bảo vệ.
- Kiểm `tenantId` từ server-side context/verified claims rồi đối chiếu resource tenant trong DB.
- Resolve invoice thật theo `(tenant_id, invoice_id)`, không lấy tenant từ path làm bằng chứng quyền.
- Với actor có membership nhiều tenant, không tự áp role t1 cho resource t2.
- Không để service broker/job chuyển tenant tùy ý bằng một field không có provenance.
- Gắn action/policy-version/object scope vào decision và query.
- Không cấp wildcard tenant cho service thông thường chỉ vì muốn dễ xử lý batch.

Một query chỉ theo `id` dễ dẫn đến **BOLA**:

~~~sql
-- SAI: tìm invoice theo ID không có tenant/permission.
SELECT * FROM invoices WHERE id = $1;
~~~

Tối thiểu cần tenant/object scope và các permission guards bổ sung. `tenant_id` một mình cũng chưa đủ khi user chỉ có quyền trên một phần invoices trong tenant.

## 14. Trình tự quyết định tại service đích

~~~text
1. Verify peer workload hoặc service credential.
2. Verify token signature/issuer/audience/type/expiry.
3. Map endpoint sang business action cụ thể.
4. Kiểm service caller được action đó ở target.
5. Nếu delegated: verify nguồn user/actor chain và quyền user.
6. Resolve resource/tenant/owner/ACL/state từ DB/PIP.
7. Check ABAC, SoD, explicit deny và version.
8. Nếu thiếu điều kiện -> DENY, không side effect.
9. Nếu PERMIT -> guarded data-layer operation.
10. Audit quyết định và execution outcome tách biệt.
~~~

Các loại kết quả:

| Decision | Ý nghĩa | Enforcement |
|---|---|---|
| `PERMIT` | Đủ điều kiện theo policy | Chạy guarded operation |
| `DENY` | Trái quyền | Không đọc/ghi dữ liệu cấm |
| `INDETERMINATE` | Lỗi PDP/PIP hoặc thiếu chứng cứ | Không fail-open |
| `STEP_UP_REQUIRED` | Cần approval/MFA bổ sung | Chưa thực thi |
| `NOT_APPLICABLE` | Policy không áp cho action | Không tự động cho phép |

Đừng thực thi business mutation rồi mới kiểm quyền. Không lấy `action` trực tiếp từ JSON như bằng chứng; route/domain command phải map tới permission được PAP quản lý.

## 15. TypeScript: định nghĩa identity và resource

~~~ts
type ServiceId = "order-service" | "payment-service"
  | "notification-service" | "retention-worker";

type BusinessAction = "invoice.readSummary" |
  "invoice.readSensitive" | "invoice.approve" |
  "invoice.markPaidFromVerifiedSettlement";

type VerifiedWorkload = {
  serviceId: ServiceId;
  environment: "prod" | "staging";
  identityRef: string;
};

type VerifiedToken = {
  issuer: string;
  audience: string;
  callerServiceId: ServiceId;
  type: "service" | "delegated";
  actions: readonly BusinessAction[];
  tenantScope: readonly string[];
  delegatedUserId: string | null;
  expiresAtMs: number;
  tokenId: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  orderId: string;
  status: "draft" | "issued" | "paid" | "cancelled";
  classification: "normal" | "restricted";
  version: number;
};

type UserGrant = {
  userId: string;
  tenantId: string;
  active: boolean;
  invoiceId: string;
  canReadSummary: boolean;
  canReadRestricted: boolean;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
  policyVersion: string;
};

const POLICY_VERSION = "invoice-authz-v4";

function deny(reasonCode: string): Decision {
  return { effect: "DENY", reasonCode,
           policyVersion: POLICY_VERSION };
}
function permit(reasonCode: string): Decision {
  return { effect: "PERMIT", reasonCode,
           policyVersion: POLICY_VERSION };
}
~~~

`VerifiedWorkload` và `VerifiedToken` là **kết quả từ bộ xác minh đáng tin**, không phải object do client gửi. `UserGrant` lấy từ PIP/database; classification, invoice tenant và version lấy từ nguồn resource thật.

TypeScript type chỉ hỗ trợ developer, **không tự xác minh JSON runtime**.

## 16. TypeScript: xác minh caller và token

Không tự cài thuật toán JWT. Dùng verifier/library tiêu chuẩn được cấu hình đúng issuer, audience, thuật toán/khoá và token type. Pseudocode:

~~~ts
interface WorkloadVerifier {
  verifyPeer(req: Request): Promise<VerifiedWorkload>;
}
interface TokenVerifier {
  verifyForAudience(
    bearer: string, audience: string
  ): Promise<VerifiedToken>;
}

type VerifiedContext =
  | { ok: true; workload: VerifiedWorkload;
      token: VerifiedToken }
  | { ok: false; reason: string };

async function verifyCaller(
  req: Request,
  workloadVerifier: WorkloadVerifier,
  tokenVerifier: TokenVerifier
): Promise<VerifiedContext> {
  try {
    const peer = await workloadVerifier.verifyPeer(req);
    const bearer = readBearerHeader(req);
    if (!bearer) return { ok: false, reason: "TOKEN_MISSING" };

    // Verifier kiểm signature, issuer, audience, exp/nbf,
    // algorithm/key, schema và token class.
    const token = await tokenVerifier.verifyForAudience(
      bearer, "invoice-api"
    );

    if (peer.environment !== "prod" ||
        token.callerServiceId !== peer.serviceId ||
        token.audience !== "invoice-api") {
      return { ok: false, reason: "CALLER_TOKEN_MISMATCH" };
    }
    return { ok: true, workload: peer, token };
  } catch {
    return { ok: false, reason: "CREDENTIAL_INVALID" };
  }
}
~~~

Ví dụ yêu cầu **cả verified peer identity và token**, nhưng không phải mọi kiến trúc đều bắt buộc hai lớp này. Một kiến trúc chỉ dùng workload token cần có trust boundary và validation tương đương. Quan trọng là không coi header client `X-Service-Name` là chứng chỉ.

**Không nhận token sai `aud` chỉ vì cùng issuer.** Nếu endpoint yêu cầu delegated user, không lấy `userId` từ body làm cách thay thế cho token delegation.

## 17. TypeScript: PDP service + user + tenant + object

~~~ts
type ReadContext = {
  trustedTenantId: string;
  nowMs: number;
  policyVersion: string;
};

function decideInvoiceRead(
  workload: VerifiedWorkload,
  token: VerifiedToken,
  invoice: Invoice | null,
  grant: UserGrant | null,
  ctx: ReadContext
): Decision {
  if (workload.environment !== "prod" ||
      workload.serviceId !== "order-service") {
    return deny("CALLER_SERVICE_DENIED");
  }
  if (token.issuer !== "https://identity.example.invalid" ||
      token.audience !== "invoice-api" ||
      token.callerServiceId !== workload.serviceId ||
      token.type !== "delegated" ||
      !token.actions.includes("invoice.readSummary")) {
    return deny("SERVICE_ACTION_OR_TOKEN_DENIED");
  }
  if (!Number.isFinite(ctx.nowMs) ||
      ctx.nowMs >= token.expiresAtMs ||
      ctx.policyVersion !== POLICY_VERSION ||
      !token.tenantScope.includes(ctx.trustedTenantId)) {
    return deny("TOKEN_OR_POLICY_OUT_OF_SCOPE");
  }
  if (!invoice || invoice.tenantId !== ctx.trustedTenantId) {
    return deny("INVOICE_NOT_ACCESSIBLE");
  }
  if (!token.delegatedUserId || !grant?.active ||
      grant.userId !== token.delegatedUserId ||
      grant.tenantId !== invoice.tenantId ||
      grant.invoiceId !== invoice.id ||
      !grant.canReadSummary) {
    return deny("DELEGATED_USER_NOT_ALLOWED");
  }
  if (invoice.classification === "restricted" &&
      !grant.canReadRestricted) {
    return deny("CLASSIFICATION_DENIED");
  }

  return permit("INVOICE_SUMMARY_ALLOWED");
}
~~~

**Ví dụ giả định PIP đã tính grant theo object, service permissions đã được issuer/PAP quản trị**, chứ không dùng `grant.canReadSummary` do user gửi. Trong production cần các rule bổ sung về direct ACL, order ownership, account state, expiration, explicit deny và permission revision.

Không cache PERMIT chỉ theo `(serviceId, action)` rồi dùng trên mọi invoice. Cache key/decision phải gắn action, resource, tenant, subject/delegation và policy version, đồng thời đáp ứng revoke consistency.

## 18. TypeScript: PEP của invoice-service và response projection

~~~ts
app.get(
  "/internal/tenants/:tenantId/invoices/:invoiceId/summary",
  async (req, res) => {
    const verified = await verifyCaller(
      req, workloadVerifier, tokenVerifier
    );
    if (!verified.ok) return res.sendStatus(401);

    const tenantId = parseTenantId(req.params.tenantId);
    const invoiceId = parseInvoiceId(req.params.invoiceId);
    if (!tenantId || !invoiceId) return res.sendStatus(400);

    if (!verified.token.delegatedUserId) {
      return res.sendStatus(403);
    }

    const invoice = await invoiceRepo.findScoped({
      tenantId, invoiceId
    });
    const grant = await authorizationInfo.loadInvoiceGrant({
      userId: verified.token.delegatedUserId,
      tenantId, invoiceId
    });
    const decision = decideInvoiceRead(
      verified.workload, verified.token, invoice, grant,
      {
        trustedTenantId: tenantId,
        nowMs: serverClock.now(),
        policyVersion: POLICY_VERSION
      }
    );
    await auditDecision({
      callerService: verified.workload.serviceId,
      delegatedUser: verified.token.delegatedUserId,
      action: "invoice.readSummary",
      tenantId, invoiceId, decision
    });
    if (decision.effect !== "PERMIT") return res.sendStatus(403);

    // Final query phải có DB scope và permission guards.
    const summary = await invoiceRepo.readSummaryAuthorized({
      tenantId, invoiceId,
      delegatedUserId: verified.token.delegatedUserId,
      expectedVersion: invoice?.version
    });
    if (!summary) return res.sendStatus(404);

    return res.json({
      id: summary.id,
      orderId: summary.orderId,
      status: summary.status,
      totalMinor: summary.totalMinor
    });
  }
);
~~~

Đây là **pseudocode**: `app`, verifier, parser, repo và audit là những interface cần được triển khai. Data layer và serializer chỉ trả **fields được phép**, không serialize toàn bộ object (payment secrets, risk flags, internal notes). `PERMIT` ở PDP nhưng final query trả 0 hàng không được báo là đọc thành công.

## 19. SQL: tenant- và object-scoped read

Ví dụ quyền đọc có bảng `invoice_read_grants`, `tenant_memberships`:

~~~sql
-- $1 tenantId tin cậy, $2 invoiceId,
-- $3 userId từ verified delegated token,
-- $4 expectedVersion (nếu contract yêu cầu).
SELECT i.id, i.order_id, i.status, i.total_minor
FROM invoices AS i
WHERE i.tenant_id = $1
  AND i.id = $2
  AND i.version = $4
  AND EXISTS (
    SELECT 1 FROM tenant_memberships AS m
    WHERE m.tenant_id = i.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
  )
  AND EXISTS (
    SELECT 1 FROM invoice_read_grants AS g
    WHERE g.tenant_id = i.tenant_id
      AND g.invoice_id = i.id
      AND g.user_id = $3
      AND g.permission = 'readSummary'
      AND (g.expires_at IS NULL
           OR g.expires_at > CURRENT_TIMESTAMP)
  );
~~~

Đây chỉ là policy grant minh họa. Nếu quyền được xác định bằng owner, project relationships, classification hoặc deny overrides, phải bổ sung vào PDP/query. **Tenant guard không thay object authorization**.

Nếu dùng RLS, database runtime role không là superuser và không có `BYPASSRLS`; context tenant đặt từ server trong đúng transaction/connection, không tin body. RLS tenant-only không thay chức năng invoice-level và field-level policy.

## 20. Guarded write: payment-service không thể tự markPaid tùy ý

Một anti-pattern:

~~~sql
-- SAI: service có credential mạnh có thể ghi mọi invoice.
UPDATE invoices SET status = 'paid' WHERE id = $1;
~~~

Một guarded command `invoice.markPaidFromVerifiedSettlement`:

~~~sql
-- $1 tenantId, $2 invoiceId
-- $3 paymentId đã xác minh, $4 expectedVersion
UPDATE invoices AS i
SET status = 'paid',
    paid_payment_id = $3,
    version = i.version + 1
WHERE i.tenant_id = $1
  AND i.id = $2
  AND i.status = 'issued'
  AND i.version = $4
  AND EXISTS (
    SELECT 1 FROM verified_settlements AS s
    WHERE s.tenant_id = i.tenant_id
      AND s.invoice_id = i.id
      AND s.payment_id = $3
      AND s.status = 'settled'
      AND s.amount_minor = i.total_minor
      AND s.currency = i.currency
  )
RETURNING i.id, i.version;
~~~

**Bắt buộc ngoài query:** Target PEP xác minh caller là payment-service, action/tenant scope hợp lệ và settlement record từ pipeline đáng tin, không phải body user tự khai. Cần idempotency, chống duplicate settlement, isolation/locking phù hợp, audit payment evidence và outbox nếu phát `InvoicePaid`.

Nếu `RETURNING` rỗng, không được ghi `APPLIED`. Nếu có action khác như `invoice.refund`, `invoice.approve`, `invoice.cancel`, phải có permission/workflow khác; không tái dùng token markPaid làm quyền wildcard.

## 21. Gateway, service mesh và PEP tại đích

Một request có thể đi qua:

~~~text
Browser -> API Gateway -> order-service
        -> mesh sidecar -> invoice-service
        -> repository / DB
~~~

Mỗi lớp có vai trò:

| Lớp | Có thể kiểm | Không thể tự suy ra |
|---|---|---|
| Gateway | User authentication, route policy, throttling | Quyền trên invoice cụ thể ở DB đích |
| Mesh | mTLS peer identity, service allowlist, routing | Invoice state, owner, SoD |
| Target service | Token audience, caller permission, delegation, action/object | Không được tin header user tùy ý |
| Repository | Tenant/object/field guards và version | Một PERMIT chung là quyền mọi row |
| Broker/worker | Workload provenance và job scope | Message nội bộ luôn đủ quyền |

**Không chỉ bảo vệ gateway** nếu còn đường direct tới invoice-service. Service đích phải verify caller và business authorization dù request đi từ mesh, debug endpoint hay mạng private.

Nếu sidecar chuyển client identity qua header, sidecar phải strip/overwrite incoming header do client tự gửi và app không được bị gọi trực tiếp theo đường bypass.

## 22. gRPC, GraphQL và API nội bộ khác REST

Một action `invoice.readSummary` có thể xuất hiện ở:

~~~text
REST: GET /invoices/:id/summary
gRPC: InvoiceService.GetSummary
GraphQL: invoiceSummary(id)
Worker: GenerateInvoiceSummaryJob
~~~

Mọi entry point phải map vào **cùng business action/policy**. Một gRPC interceptor có thể verify service principal và method-level permission, nhưng handler vẫn phải resolve invoice thật và kiểm tenant/user/object. GraphQL resolver, gRPC, legacy REST và worker không được dùng repository `findById` mở chỉ vì không đi qua REST middleware.

Cần test paths có thể trực tiếp truy cập, nested GraphQL field resolvers, gRPC reflection/admin methods và interceptors. **Mã method không phải authorization**: biết tên `InvoiceService.Refund` không tạo quyền refund.

## 23. Queue và async worker: không tin payload như grant

Flow:

~~~text
u17 -> order-service: place order ord42
order-service -> queue: InvoiceCreateRequested
invoice-worker -> invoice-service: create invoice
~~~

Payload minh họa:

~~~json
{
  "jobId": "job42",
  "producerService": "order-service",
  "originalUserId": "u17",
  "tenantId": "t1",
  "action": "invoice.createFromOrder",
  "orderId": "ord42",
  "policyVersion": "orders-v4",
  "idempotencyKey": "create-invoice-ord42"
}
~~~

**Không coi JSON này là bằng chứng quyền.** Worker cần xác minh trusted producer/job record, workload identity, action, tenant, order linkage, policy/approval và current resource state.

Có hai mô hình:

1. **Recheck at execution:** Actor/user và service grant phải còn hợp lệ khi worker chạy.
2. **Committed authorization artifact:** Một operation được phê duyệt/commit ở bước trước, worker được phép hoàn tất theo grant có provenance, action/resource binding, TTL, revocation và semantics rõ.

Không tự chọn (2) chỉ vì token người dùng hết hạn hoặc recheck khó. Một service-owned background operation cần identity riêng, job purpose và permission cụ thể, không phải `userId=system` với toàn quyền.

### Confused deputy qua worker

~~~ts
// SAI: worker tin tenant và user ID trong message.
await invoiceRepo.create({
  tenantId: job.tenantId,
  ownerId: job.originalUserId,
  orderId: job.orderId
});
~~~

Nếu message bị giả hoặc producer có quyền quá rộng, worker có thể tạo invoice sai tenant. Hãy đối chiếu order/tenant/actor trong trusted data source, dùng guarded write và DB role có quyền tối thiểu.

## 24. Idempotency và retries giữa services

HTTP/gRPC timeout hoặc queue at-least-once delivery có thể khiến cùng command chạy hai lần:

~~~text
Call #1: payment-service -> markPaid, DB commit nhưng response timeout.
Call #2: retry -> markPaid cùng payment.
~~~

Nếu không có idempotency, có thể phát hai events, trừ quota nhiều lần hoặc tạo side effects trùng.

Idempotency key phải ràng:

~~~text
callerServiceIdentity
delegatedUser/grant nếu có
tenantId + resourceId
businessAction
canonical request fingerprint
idempotencyKey
~~~

Không để actor khác dùng lại key như bearer capability. Key ngăn trùng side effect, **không thay authentication/authorization**.

### Outbox

DB transaction của invoice-service không tự bao phủ broker, payment gateway hoặc email provider. Dùng transactional outbox và consumer idempotent khi cần; audit và reconciliation xác định operation đã được commit thật hay chưa. Không tuyên bố all-or-nothing toàn hệ phân tán chỉ vì một câu SQL COMMIT.

## 25. Credential lifecycle, token rotation và revocation

Token có chữ ký đúng nhưng vẫn phải bị chặn nếu:

- Hết hạn/chưa đến hiệu lực hoặc sai issuer/audience/type.
- Caller service bị suspended hoặc mất permission.
- Tenant scope hoặc delegated user ACL đã đổi.
- Workload certificate/issuer trust bị thu hồi.
- Policy version mới cấm action.
- Token bị rò và được replay ở peer/workload khác.
- Service account bị xóa hoặc chuyển môi trường.

Biện pháp phối hợp:

- Short-lived service tokens; key/cert rotation tự động.
- Managed workload identity thay static shared secrets trong repo.
- Verify service principal và sender binding khi dùng mTLS-bound tokens.
- Introspection/denylist hoặc server-side revision checks nếu cần revoke nhanh.
- Permission/ACL cache invalidation và policy versioning.
- Monitor identity issuance, anomalous peer calls và failed verification.
- Cleanup stale sessions/connections sau revoke.

**Một token còn 15 phút TTL không bảo đảm quyền được thu hồi ngay.** SLA revoke phải tính cả verifier cache, mesh connections, background workers, replication và token state.

## 26. Policy cache, latency và fail closed

Một cache key quá rộng:

~~~text
allow[order-service] = true
allow[u17, invoice.read] = true
~~~

sẽ áp sai target action, invoice hoặc tenant.

Một decision cache cần xét:

~~~text
caller workload identity + environment
target audience + business action
token type + relevant scopes
delegated user/grant nếu có
tenant ID + object ID
policy version + ACL/membership revision
context thời gian/state/risk khi cần
~~~

Ngay cả khi cache key đủ, phải có expiration/invalidation/consistency. Các hành động sensitive (approve/refund/grant) cần recheck gần commit và conditional writes phù hợp.

Nếu PDP/PIP timeout hay unavailable, **không được cho `allowAllInternalServices`**. Trả lỗi retryable hoặc DENY theo contract; không tự dùng stale ALLOW không có bảo đảm. Rate limit và circuit breaker giúp giảm tải nhưng không tạo permission.

## 27. SoD, approvals và quyền nhạy cảm xuyên services

Một workflow:

~~~text
order-service tạo invoice inv42.
payment-service xác nhận settlement.
admin-service yêu cầu refund.
~~~

Mỗi bước có action và actor provenance riêng. `admin-service` có permission refund **chưa đủ** nếu nghiệp vụ đòi reviewer độc lập, MFA, amount threshold hoặc customer approval.

- Check caller service có exact action/tenant/scope.
- Check original human requester/approver nếu workflow cần.
- Không tin body `approvedBy`, `mfaComplete`, `ticketApproved`.
- Enforce maker–checker dựa trên **actor thật**, không chỉ effective user.
- Approval artifact ràng đúng action/resource/reviewer/TTL.
- Không cho caller impersonate admin/user để tự grant/approve.
- Với permissions bulk, kiểm từng role/resource/recipient, ngăn self-grant.
- Ghi audit quyền, evidence và business transition.

**Machine token không được coi là sự đồng ý của con người** đối với những hành động đòi ý chí người dùng hoặc approval độc lập.

## 28. Audit và truy vết xuyên microservices

Một request đi qua nhiều service cần audit giúp trả lời:

- Caller service thực là ai, lấy identity từ đâu?
- Original user/delegated actor có tồn tại và hợp lệ không?
- Target service/API, action, resource, tenant nào đã được yêu cầu?
- Token audience/scope và policy version nào đã được áp dụng?
- PDP trả `PERMIT`, `DENY`, `ERROR` hay yêu cầu step-up?
- Data layer thực sự đọc/ghi bao nhiêu rows, có commit không?
- Trace ID, job ID, request ID nào liên kết các hop?

Ví dụ audit:

~~~json
{
  "eventType": "authorization.service_request",
  "requestId": "req-invoice-42",
  "traceId": "trace-1024",
  "callerService": "order-service",
  "targetService": "invoice-service",
  "delegatedUserId": "u17",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.readSummary",
  "tokenAudience": "invoice-api",
  "policyVersion": "invoice-authz-v4",
  "decision": "PERMIT",
  "enforcementResult": "RETURNED_FILTERED_SUMMARY"
}
~~~

Một trường hợp `PERMIT` nhưng database không cập nhật được:

~~~json
{
  "eventType": "authorization.service_write",
  "callerService": "payment-service",
  "tenantId": "t1",
  "resourceId": "inv42",
  "action": "invoice.markPaidFromVerifiedSettlement",
  "decision": "PERMIT",
  "enforcementResult": "CONFLICT",
  "affectedRows": 0,
  "requestId": "req-markpaid-42"
}
~~~

**PERMIT không đồng nghĩa APPLIED.** Quyền có thể đúng lúc policy evaluation nhưng mutation bị từ chối do state/version/transaction conflict. Audit phải phân biệt **authorization decision** và **enforcement outcome**.

### Không ghi bí mật

Không log raw bearer tokens, mTLS private keys, cookies, payment credentials hoặc toàn bộ dữ liệu khách hàng. Log có thể ghi identity reference, service subject, issuer/audience, reason code, resource ID và correlation ID theo retention và quyền xem phù hợp.

### Monitoring

Những tín hiệu có giá trị:

1. Workload chưa có grant liên tục thử gọi action nhạy cảm.
2. Token sai audience/type/issuer dù signature hợp lệ.
3. Caller identity mTLS khác service principal trong token.
4. Cross-tenant object access attempts.
5. Service gọi action bất thường như refund, role grant hoặc export.
6. PDP/PIP errors tạo spikes hoặc phát hiện fallback ALLOW.
7. Worker thiếu trusted job provenance.
8. Cache PERMIT sau role/ACL revoke.
9. Một token ID được sử dụng từ nhiều workload identity.
10. PDP PERMIT nhưng guarded writes trả 0 rows bất thường.

## 29. Kịch bản tấn công và phòng vệ

### A. Nội bộ không có nghĩa được tin tuyệt đối

Một `notification-service` bị chiếm gọi `invoice-service /refund`. Nếu đích chỉ kiểm IP nội bộ, attacker được refund. **Phòng vệ:** Workload identity, exact service action grant, business policy, approval/SoD và guarded writes.

### B. Token sai audience

~~~text
Token:
  aud = notification-api
  scope = notification.send

Target:
  invoice-api
~~~

Dù token được issuer ký hợp lệ, invoice-service phải **DENY** vì audience/action không phù hợp.

### C. Header spoofing

~~~http
X-Service-Name: payment-service
X-User-Id: finance-admin
X-Tenant-Id: t2
~~~

Không dùng các header client tự đặt như authority; phải xác minh identity và delegation từ trust boundary đáng tin.

### D. Confused deputy cross-tenant

~~~text
u17 được xem order ord42@t1.
u17 yêu cầu order-service đọc invoice inv44@t2.
order-service có token service rộng.
invoice-service chỉ kiểm token service, bỏ user/object rights.
~~~

**Phòng vệ:** Verify user delegation, tenant/order↔invoice relation, object permission, projection và audit tại đích.

### E. Self-approval qua service trung gian

`u17` tạo invoice rồi dùng `admin-service` approve nó. Nếu target chỉ nhìn `callerService=admin-service`, SoD có thể bị bỏ qua. **Phòng vệ:** Giữ original actor, kiểm maker–checker và approval artifact độc lập.

### F. Worker dùng quyền stale

~~~text
T0: u17 enqueue refund job.
T1: admin revoke role của u17.
T2: worker chạy bằng service credential mạnh.
~~~

**Phòng vệ:** Recheck permission at execution hoặc grant đã commit với action/resource/TTL/revocation rõ.

### G. Token replay từ workload khác

Service token của order-service bị đánh cắp và sử dụng từ notification-service. **Phòng vệ:** Verify token/peer binding nếu yêu cầu, giảm TTL/scope, monitor và revoke token/credential.

### H. Field-level leak sau PDP PERMIT

PDP cho `invoice.readSummary` nhưng query/serializer trả toàn bộ invoice kèm paymentSecret. **Phòng vệ:** DB query projection và serializer allowlist.

### I. Policy drift

Policy v5 thu hồi một grant nhưng service khác còn cache v4. **Phòng vệ:** Policy version/revision, invalidation, re-evaluate và SLA.

### J. Root service principal dùng chung

Tất cả pods có một secret với `invoice.*`, `payment.*`, `user.*`. Một pod bị chiếm làm lộ toàn hệ thống. **Phòng vệ:** Workload identities riêng, least-privilege grants, môi trường tách biệt, rotation và audit.

## 30. Ma trận kiểm thử Service-to-service authorization

| Tình huống | Kết quả |
|---|---|
| Workload, token, user và object grant đúng | Có thể PERMIT |
| Không có workload credential | DENY |
| mTLS peer ngoài trust domain | DENY |
| Certificate hết hạn hoặc sai peer | DENY |
| Thiếu service token khi endpoint yêu cầu | DENY |
| JWT signature/algorithm không hợp lệ | DENY |
| Token issuer không được tin | DENY |
| Token `aud=notification-api` gọi invoice-api | DENY |
| Token expired hoặc chưa đến `nbf` | DENY |
| Staging workload gọi prod | DENY |
| Peer notification nhưng token order-service | DENY |
| Header `X-Service-Name` giả | Không đổi identity |
| Header `X-User-Id` giả | Không tạo delegated grant |
| Order-service có readSummary nhưng gọi approve | DENY |
| Service có tenant scope t1 nhưng object thuộc t2 | DENY |
| User có object grant nhưng service thiếu action | DENY |
| Service có action nhưng user thiếu object grant | DENY |
| Delegated token thiếu user khi endpoint yêu cầu | DENY |
| User inactive/mất membership tenant | DENY |
| Object ID hợp lệ nhưng user không có ACL | DENY |
| Invoice tenant khác URL tenant | DENY |
| ReadSummary token gọi readSensitive | DENY |
| Response lộ payment secret hoặc fraud notes | Không xuất field |
| Client credentials gọi delegated-only endpoint | DENY |
| Role/ACL revoke sau token issuance | Không vượt consistency/revoke SLA |
| Service principal bị suspended khi token còn hạn | Không tiếp tục PERMIT quá policy |
| Policy version cũ đã bị thu hồi | DENY/migrate theo quy định |
| Sender-bound token bị dùng từ workload khác | DENY |
| Settlement chưa verified | Không markPaid |
| Settlement sai invoice/tenant/amount | Không markPaid |
| Invoice cancelled hoặc status không phải issued | Không markPaid |
| UPDATE có expectedVersion stale | CONFLICT/0 rows |
| UPDATE sai tenant | 0 rows |
| Bulk có một item cross-tenant | Không ghi item trái quyền |
| gRPC handler thiếu object check | Test phát hiện |
| GraphQL resolver query rộng | Test phát hiện |
| Debug/legacy endpoint bypass gateway | PEP tại đích DENY |
| Worker dùng queue message giả | Không coi là grant |
| User role revoke sau enqueue | Recheck hoặc committed grant đúng |
| Scheduler không có user gốc | Service-owned action scope riêng |
| Retry idempotency key giống body | Không side effect lặp |
| Reuse idempotency key khác actor/tenant/body | Không dùng lại authority |
| PDP/PIP timeout | Fail closed |
| Permission cache stale | Trong revoke contract |
| RLS thiếu tenant context | Không đọc rows ngoài scope |
| Runtime DB role có BYPASSRLS | Config test fail |
| PDP PERMIT, DB UPDATE 0 row | Outcome NOT_APPLIED |
| Gateway chặn nhưng direct target port mở | Target PEP vẫn chặn |
| SoD maker/checker cùng actor | DENY |
| Admin-service không có refund approval | DENY |

### Unit test PDP

~~~ts
const invoice: Invoice = {
  id: "inv42", tenantId: "t1", orderId: "ord42",
  status: "issued", classification: "normal", version: 3
};

const workload: VerifiedWorkload = {
  serviceId: "order-service", environment: "prod",
  identityRef: "spiffe://prod.example/ns/orders/sa/order-service"
};

const token: VerifiedToken = {
  issuer: "https://identity.example.invalid",
  audience: "invoice-api",
  callerServiceId: "order-service",
  type: "delegated",
  actions: ["invoice.readSummary"],
  tenantScope: ["t1"],
  delegatedUserId: "u17",
  expiresAtMs: 1_800_000_100_000,
  tokenId: "token42"
};

const grant: UserGrant = {
  userId: "u17", tenantId: "t1",
  invoiceId: "inv42", active: true,
  canReadSummary: true, canReadRestricted: false
};

const ctx: ReadContext = {
  trustedTenantId: "t1",
  nowMs: 1_800_000_000_000,
  policyVersion: POLICY_VERSION
};

expect(decideInvoiceRead(
  workload, token, invoice, grant, ctx
).effect).toBe("PERMIT");

expect(decideInvoiceRead(
  workload, { ...token, audience: "notification-api" },
  invoice, grant, ctx
).effect).toBe("DENY");

expect(decideInvoiceRead(
  workload, { ...token, actions: ["invoice.approve"] },
  invoice, grant, ctx
).effect).toBe("DENY");

expect(decideInvoiceRead(
  workload, token, { ...invoice, tenantId: "t2" },
  grant, ctx
).effect).toBe("DENY");

expect(decideInvoiceRead(
  workload, token, invoice, { ...grant, active: false },
  ctx
).effect).toBe("DENY");

expect(decideInvoiceRead(
  workload, token, invoice, grant,
  { ...ctx, nowMs: token.expiresAtMs }
).effect).toBe("DENY");
~~~

**Unit tests chỉ kiểm hàm PDP với objects giả định đã verified.** Cần integration tests qua token verifier, mTLS peers, REST/gRPC/GraphQL, PIP/DB roles, queue workers, concurrent writes và audit.

## 31. Bài tập thực hành

Giả sử:

~~~text
Target = invoice-service, audience=invoice-api
Caller = order-service (prod), mTLS verified
Service token: scope=invoice.readSummary, tenant=t1
Delegated user: u17, active member t1
u17 có quyền readSummary inv42@t1
u17 không có quyền inv44@t2
inv42: status=issued, classification=normal

payment-service: có markPaidFromVerifiedSettlement
notification-service: chỉ có readRecipientMetadata
~~~

**Câu hỏi:**

1. mTLS thành công có cho order-service quyền approve inv42 không?
2. Token đúng signature nhưng `aud=notification-api` có được invoice-api nhận không?
3. Header `X-Service-Name=payment-service` từ client có đáng tin không?
4. Vì sao scope `invoice.readSummary` không thay object ACL?
5. Có thể đọc inv44@t2 vì order-service là service nội bộ không?
6. Nếu u17 mất quyền inv42 nhưng token còn sống, xử lý thế nào?
7. Vì sao callerService và delegatedUser phải giữ riêng?
8. Nếu order-service không có action permission nhưng u17 có, PERMIT không?
9. Nếu order-service có permission nhưng u17 không có, PERMIT không?
10. Machine-owned retention-worker có bắt buộc original user không?
11. Worker nhận job `tenant=t2` do client khai có nguy cơ nào?
12. `userId=u17` trong JSON body chứng minh điều gì?
13. Khi nào nên dùng token exchange/on-behalf-of?
14. Vì sao không forward mọi raw user token sang downstream?
15. Peer là notification-service nhưng token claim order-service, xử lý sao?
16. Có nên dùng một service account root chung cho mọi workloads không?
17. Vì sao gateway PERMIT không chứng minh DB query an toàn?
18. gRPC `InvoiceService.GetSummary` cần object-level authorization không?
19. Payment-service có markPaid permission thì tự có refund permission không?
20. Settlement evidence phải lấy từ đâu?
21. UPDATE trả 0 rows có audit APPLIED không?
22. Vì sao idempotency key không thay permission?
23. Role được revoke giữa enqueue và worker execution thì sao?
24. Service token hết hạn sau 15 phút có đảm bảo revoke ngay không?
25. Quyền nào cần thể hiện trong authorization cache key?
26. Khi PDP/PIP timeout, có nên allow để hệ thống không gián đoạn không?
27. Có thể dùng `approvedBy` từ body để vượt SoD không?
28. Audit nào cần để điều tra confused deputy?
29. Phải kiểm thử đường API nào ngoài REST?
30. Vì sao response projection là một phần service authorization?

### Đáp án gợi ý

1. **Không**, cần `invoice.approve` và workflow SoD/approval.
2. **Không**, sai audience của target API.
3. Không, caller identity phải được verify từ workload/token/proxy đáng tin.
4. Scope là giới hạn action, quyền trên từng invoice vẫn cần tenant/ACL.
5. Không, sai tenant/object.
6. Recheck grants/revision theo revoke consistency contract.
7. Để biết workload nào thực thi và user nào được đại diện, giữ audit/SoD.
8. Không, caller permission là điều kiện bắt buộc.
9. Không, delegated user permission cũng bắt buộc.
10. Không; dùng service principal, job purpose và action scope riêng.
11. Confused deputy/cross-tenant write.
12. Chỉ chứng minh client gửi một chuỗi, không chứng minh authority.
13. Khi caller cần token target audience có user/actor provenance.
14. Có thể sai audience, lan quyền quá rộng và tăng rủi ro token theft.
15. DENY khi token/peer binding policy yêu cầu trùng danh tính.
16. Không nên; tăng blast radius và giảm accountability.
17. Gateway thiếu object/tenant/state của database downstream.
18. Có, cần interceptor + handler/repository enforcement.
19. Không, refund là action nghiệp vụ khác.
20. Trusted payment verification pipeline và settlement records có thẩm quyền.
21. Không; ghi NOT_APPLIED/CONFLICT.
22. Idempotency chống lặp, không tạo authorization grant.
23. Recheck khi execute hoặc dùng committed grant có semantics rõ.
24. Không; TTL không thay server-side revoke/revision checks.
25. Service identity, target/action, tenant, object, user/delegation, policy revision/context.
26. Không, fail closed.
27. Không; reviewer provenance phải được server xác minh.
28. Caller, delegated user, target, action, resource, tenant, policy decision và actual outcome.
29. gRPC, GraphQL, queue/worker, legacy/debug/admin/internal endpoints.
30. Đọc đúng row vẫn có thể lộ field nhạy cảm nếu serialize full entity.

## 32. Checklist triển khai Service-to-service authorization

- [ ] Cấp workload identities riêng theo service, environment, trust domain.
- [ ] Không dùng static root secret/service account toàn quyền chung.
- [ ] Xác thực peer/token: trust chain, issuer, signature/algorithm, audience, expiry, token class.
- [ ] Nếu có token sender binding, verify workload peer khớp caller principal.
- [ ] Không tin `X-Service-Name`, `X-User-Id`, `X-Tenant-Id` tự khai.
- [ ] Action/permission catalog rõ; không cấp wildcard scope cho service chỉ cần read.
- [ ] Gateway/mesh chặn sớm nhưng target service PEP luôn kiểm business permission.
- [ ] Direct routes, gRPC, GraphQL, admin/debug/legacy handlers không bypass.
- [ ] Caller service và original user/delegation có danh tính/provenance riêng.
- [ ] Delegated token chỉ cho target audience, action scope, user và tenant được phép.
- [ ] Machine-owned jobs có service action, purpose/tenant scope riêng, không user giả toàn quyền.
- [ ] PDP kiểm service permission **và** user permission khi action mang delegation.
- [ ] Tenant/resource từ trusted DB/PIP, không tin ID/path/body như bằng chứng quyền.
- [ ] Object-level, field-level, RBAC/ABAC/ReBAC, SoD và explicit deny vẫn áp.
- [ ] Projection response chỉ trả fields được phép.
- [ ] Data layer có tenant/object/state/version guards, transaction phù hợp chống TOCTOU.
- [ ] RLS/DB roles không bị bypass bởi shared root runtime credentials.
- [ ] Worker/queue verify producer/job grant, không tin raw message như authority.
- [ ] Idempotency/outbox giúp retry an toàn nhưng không thay authorization.
- [ ] Token/cert rotation, key management, revoke và policy versioning có SLA.
- [ ] Authorization cache theo caller/action/object/tenant/user/revision với invalidation.
- [ ] PDP/PIP lỗi hoặc thiếu context phải fail closed.
- [ ] Audit lưu caller, delegated actor, target, action, tenant/resource, decision và outcome.
- [ ] Logs không chứa raw token/private key/PII hoặc sensitive payload.
- [ ] Monitor lateral movement, token substitution, cross-tenant attempts, revoked grants.
- [ ] Test invalid/missing token, audience mismatch, expired claims và peer mismatch.
- [ ] Test confused deputy, BOLA/BFLA, data exposure, SoD và conditional DB writes.
- [ ] Test gRPC/GraphQL/worker, direct service bypass và cross-environment identity.
- [ ] Test concurrent permission changes, stale caches, token revoke, audit accuracy.
- [ ] Không coi “nội bộ”, “JWT hợp lệ” hoặc “mTLS connected” là PERMIT cuối.

**Điểm ghi nhớ:** **Xác thực workload không đồng nghĩa có quyền nghiệp vụ.** Mỗi lời gọi giữa microservices cần xác minh **caller identity**, **target audience**, **exact business action**, **tenant/object/field scope** và **user delegation nếu có**. Service đích phải thực thi PEP/PDP cùng guarded data access, bảo vệ worker/token lifecycle và audit **service nào đã làm gì, thay mặt ai, với kết quả thực tế nào**. Đó là cách ngăn confused deputy và privilege escalation lan truyền trong hệ thống phân tán.
