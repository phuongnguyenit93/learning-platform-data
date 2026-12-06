# Đối soát quyền khi chuyển Resource Server sang opaque access token

Khi chuyển từ JWT access token hoặc cơ chế authorization cũ sang **OAuth 2.0 opaque access token**, thách thức lớn không chỉ là thay bộ xác minh token. Đội migration phải chứng minh rằng **principal, client, tenant và resource nhận đúng quyền trước và sau thay đổi**.

Token cũ có thể chứa roles, groups, permissions, scope, audience, tenant và custom claims. Token opaque mới được AS introspection trả về một phần metadata; authority mapping có thể đổi; permission có thể chuyển từ claim tĩnh sang policy lookup; revocation có thể có độ trễ do cache/event propagation. So sánh hai chuỗi token hoặc hai danh sách claims không đủ để kết luận quyền tương đương.

Bài **“Đối soát quyền”** thuộc chương **Migration** của mô-đun **SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN**. Bài hướng dẫn kiểm kê permission hiện hữu, xác định source of truth, xây canonical authorization model, so sánh quyết định cũ/mới, phát hiện overgrant/undergrant, chạy shadow evaluation, đo mismatch, triển khai canary/cutover và rollback có kiểm soát.

**Mục tiêu migration:** cùng principal, tenant, action, resource, object state và policy version phải tạo ra quyết định được giải thích rõ. Nếu hệ thống mới cấp quyền rộng hơn hệ thống cũ mà chưa được phê duyệt, đó là **security mismatch** cần chặn rollout. Nếu hệ thống mới từ chối quyền hợp lệ, đó là availability/product mismatch cần điều tra; không tự mở quyền rộng để làm tỷ lệ thành công đẹp hơn.

> **Nguyên tắc:** Đối soát theo **quyết định authorization trên cùng một request context**, không chỉ so token claims. Shadow path chỉ quan sát, không cấp quyền. Không có kết quả xác minh opaque token đáng tin cậy thì không tạo principal và không cho phép request.

## 1. Phạm vi và khái niệm

### 1.1. Migration có thể thay đổi điều gì?

- Token format: JWT access token sang opaque access token.
- Verification: local signature/claim validation sang AS introspection theo RFC 7662.
- Identity mapping: subject, client, authorized party và tenant identifiers.
- Authority mapping: legacy roles/permissions sang scope hoặc permission registry.
- Audience/resource model: audience cũ sang resource indicators hoặc AS-specific metadata.
- Authorization point: logic trong RS sang policy service/PDP hoặc ngược lại.
- Revocation: expiry-only/local denylist sang AS revocation + introspection/cache/event.
- Cache: cached JWT-derived principal sang cached introspection metadata.
- Error handling: invalid signature, expired token, AS unavailable, caller authentication failure.
- Operational ownership: application, IAM/AS, platform và security teams.

Nếu thay nhiều yếu tố cùng lúc mà không tách nguyên nhân, khi có permission mismatch sẽ khó biết lỗi nằm ở issuance, introspection, claim mapping, policy engine, cache hay business ACL.

### 1.2. Authentication khác authorization

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Credential có được xác minh và đại diện cho principal nào? | Opaque token active, subject đã map |
| Token validation | Token có đúng issuer, audience, expiry, token kind và holder binding? | Audience là Orders API |
| OAuth authorization | Token được cấp scope nào cho resource? | orders.read |
| Domain authorization | Principal có quyền với object/tenant cụ thể? | User được xem order thuộc tenant Alpha |
| Business policy | Hành động có hợp lệ theo trạng thái nghiệp vụ? | Chỉ approver được approve |
| Operational availability | Có thể lấy trusted token state/policy result? | AS introspection timeout |

Token active không đồng nghĩa user được truy cập mọi endpoint. Token có orders.read cũng không tự cấp quyền đọc mọi order trong mọi tenant.

### 1.3. Đối soát không phải so sánh byte-for-byte

Ví dụ hệ thống cũ tạo ROLE_ORDER_READER và ROLE_ORDER_EXPORTER. Hệ thống mới tạo SCOPE_orders.read và SCOPE_orders.export. Hai danh sách khác tên nhưng có thể tương đương ở một số routes.

Ngược lại, hai hệ thống cùng có ROLE_ADMIN nhưng một hệ thống áp tenant ACL còn hệ thống kia không áp thì **không tương đương**. Cần so sánh **effective permission** trên context chuẩn hóa và kiểm tra object-level rules.

## 2. Xác định source of truth

### 2.1. Liệt kê các nguồn quyền

| Nguồn | Dữ liệu có thể chứa | Câu hỏi cần trả lời |
| --- | --- | --- |
| Legacy JWT claims | roles, groups, permissions, scope | Ai cấp claim? Claim có stale không? |
| Authorization Server | Client grants, scopes, token active state | AS có phải source of truth cho grant không? |
| Identity Provider | User groups, account status | Group membership có sync tức thời? |
| Permission database | User/client/tenant grants | Ai được ghi? Có audit/version không? |
| Policy Decision Point | ABAC/ReBAC rules | Policy version và resource attributes là gì? |
| Application database | Owner, tenant, object status | ACL có cache hoặc replica lag? |
| Gateway | Route scopes, client allowlists | Có rule trùng/mâu thuẫn với RS không? |
| Local config | Role hierarchy, route mapping | Có drift giữa services/environments không? |

Không mặc định mọi claim trong legacy JWT là nguồn quyền authoritative. Có claim là snapshot lúc issuance; có claim là identity attribute; có claim chỉ là UI/application hint.

### 2.2. Phân loại identity, grant và policy

**Identity attributes** mô tả principal: subject, client, organization, tenant membership và authentication context.

**Token grants** mô tả AS đã cấp gì cho token: scope, audience/resource, expiry, token type, authorized party/client.

**Authorization policy** mô tả điều kiện truy cập: role hierarchy, tenant isolation, ownership, object state, separation of duties.

Không gộp ba nhóm vào một authorities list rồi coi đó là kết luận đầy đủ.

### 2.3. Source of truth theo thuộc tính

| Thuộc tính | Source of truth cần xác nhận | Consumer | Owner |
| --- | --- | --- | --- |
| Principal subject | Trusted IdP/AS subject mapping | RS/PDP | Identity/IAM |
| Client identity | AS client registration | RS/AS | IAM |
| Access token active | AS token state via introspection | RS | AS |
| Scope grant | AS authorization grant/token metadata | RS | IAM/product |
| Audience/resource | AS issuance/resource policy | RS | API/IAM |
| Token expiration | AS token metadata | RS/cache | AS |
| Tenant membership | Tenant/identity registry | RS/PDP | Tenant owner |
| Object ownership | Business database | Application/PDP | Domain owner |
| Revocation state | AS authoritative state + trusted deny channel | RS | AS/security |
| Route requirement | API authorization policy | RS/gateway | API owner |
| Role hierarchy | Approved policy registry | PDP/RS | Security/product |

Đây là mẫu. Tổ chức phải xác nhận source of truth thực tế, không sao chép đề xuất thành sự thật.

### 2.4. Không dùng legacy claim làm source mới nếu chưa xác minh

Nếu JWT cũ chứa isAdmin=true, cần hỏi:

- Claim do AS phát hành hay application tự thêm?
- Claim được ký bởi trusted issuer và đúng audience?
- Claim phản ánh role hay chỉ UI hint?
- Khi admin role bị revoke, claim cũ tồn tại tới exp hay có deny mechanism?
- Opaque token mới có cùng semantics không?
- Role có tenant/resource scope hay global?

Không ánh xạ isAdmin=true thành scope rộng chỉ vì tên claim trông có quyền cao.

## 3. Kiểm kê quyền hiện hữu

### 3.1. Bắt đầu từ routes và business actions

| Service | Route template | Action | Quyền cũ | Quyền mục tiêu |
| --- | --- | --- | --- | --- |
| Orders | GET /orders/{id} | Read order | ROLE_ORDER_READER | orders.read |
| Orders | POST /orders | Create order | ROLE_ORDER_EDITOR | orders.write |
| Orders | POST /orders/{id}/export | Export | ROLE_ORDER_EXPORTER | orders.export |
| Billing | GET /invoices/{id} | Read invoice | ROLE_BILLING_VIEWER | billing.read |
| Billing | POST /refunds | Refund | ROLE_BILLING_ADMIN | billing.refund |
| Admin | POST /users/{id}/disable | Disable user | ROLE_ADMIN | identity.user.disable |

Tên scopes chỉ là ví dụ. Scope cần được thiết kế theo API/resource ownership và least privilege.

### 3.2. Không bỏ sót authorization ngoài annotations

Kiểm tra cả:

- Spring hasRole, hasAuthority, PreAuthorize và custom authorization managers.
- Gateway route policy.
- Controller/service checks.
- Repository filters theo tenant/owner.
- Feature flags và environment-specific grants.
- Batch/export/background job permission checks.
- Admin/support/break-glass paths.
- WebSocket, message consumer và scheduled job entry points.

Chỉ kiểm kê annotations sẽ bỏ sót domain ACL và side effects trong service layer.

### 3.3. Inventory cần owner và evidence

Mỗi rule cần stable rule ID, service/route/action, old/new rule expressions và versions, required scopes, issuer/resource/tenant assumptions, object-level checks, deny behavior/status, owner/approver, tests và mismatch severity. Không đưa raw user/token IDs vào inventory; dùng synthetic identities và stable rule aliases.

### 3.4. Tạo baseline có kiểm soát

Có thể dùng aggregate metrics và authorized audit data để hiểu decision distribution. Không log toàn bộ principal/claims/raw tokens. Nếu lấy sample requests, dùng safe request IDs và data access controls; sanitize PII/credentials.

Baseline phải phân biệt traffic người dùng, automation, admin, support, batch, service-to-service, public endpoints và invalid-token noise.

## 4. Xây canonical authorization model

### 4.1. Chuẩn hóa request context

Một decision input có thể được mô hình hóa:

~~~json
{
  "principal": {
    "kind": "user",
    "subject_ref": "synthetic-user-42",
    "client_ref": "orders-web",
    "tenant_ref": "tenant-alpha"
  },
  "credential": {
    "issuer_alias": "as-primary",
    "resource_alias": "orders-api",
    "active": true,
    "scopes": ["orders.read"],
    "expires_at": "2030-01-01T10:00:00Z",
    "sender_binding": "bearer"
  },
  "request": {
    "action": "orders.read",
    "resource_type": "order",
    "resource_ref": "synthetic-order-17",
    "http_method": "GET",
    "route_template": "/orders/{id}"
  },
  "policy": {
    "version": "orders-policy-v12",
    "tenant_isolation": true
  }
}
~~~

Đây là canonical model do ứng dụng/PDP định nghĩa, không phải RFC 7662 response. Không coi tenant_ref là trusted nếu nó chỉ đến từ client header.

### 4.2. Decision output

~~~json
{
  "decision": "DENY",
  "reason_code": "TENANT_MISMATCH",
  "policy_version": "orders-policy-v12",
  "obligations": [],
  "evaluated_at": "2030-01-01T10:00:01Z"
}
~~~

Reason code nên là enum ổn định, không chứa raw token, PII hoặc exception message. ALLOW phải dựa trên toàn bộ required checks, không chỉ scope.

### 4.3. Điều kiện bắt buộc trước authorization

1. Bearer credential được extract đúng.
2. Opaque token được introspect hoặc dùng verified cache còn fresh theo policy.
3. active phải là Boolean true.
4. Issuer/AS phải là trusted source.
5. Audience/resource phải phù hợp với RS.
6. Token chưa expired theo exp/AS contract.
7. Token kind/access-token usage đúng.
8. Sender binding DPoP/mTLS được kiểm tra nếu token bị ràng buộc.
9. Principal/tenant context được map từ nguồn tin cậy.
10. Scope/action, domain ACL và business policy được kiểm tra.

Nếu một điều kiện bắt buộc không thể xác minh, kết quả là **deny/fail closed**, không phải allow mặc định.

### 4.4. Canonical permission mô tả action/resource/condition

~~~text
subject class: user
action: orders.refund
resource: invoice
condition: tenant matches AND refund approval policy passes
scope prerequisite: billing.refund
~~~

Role có thể là input vào policy, nhưng effective decision còn phụ thuộc resource và conditions.

## 5. Mapping legacy claims sang opaque metadata

| Legacy JWT field | Ý nghĩa cần xác nhận | Target source | Không được giả định |
| --- | --- | --- | --- |
| sub | Subject identifier | AS introspection sub/identity mapping | ID luôn giống giữa issuers |
| client_id | OAuth client | AS introspection/client registry | Client là user |
| scope | OAuth grants | Introspection scope | Scope tự cấp object access |
| roles | App roles hay global roles | Role/policy registry | Mọi role đều thành scope |
| groups | Directory membership | IdP/group service | Group snapshot luôn fresh |
| aud | Intended recipient | Introspection audience/resource | Audience là role |
| exp | Token expiry | Introspection expiry | Missing exp nghĩa là vô hạn |
| tenant_id | Tenant context | Trusted tenant registry/AS contract | Client header có thể override |
| azp | Authorized party | AS/client registration | Luôn có trong opaque response |
| jti | Token identifier | AS-managed reference nếu được cung cấp | Raw token là token ID |
| acr/amr | Authentication context/method | AS/IdP metadata contract | Có thể thay scope |
| custom permissions | App-specific grants | Permission/PDP registry | Tự động tương đương scope |

Không phải mọi field JWT đều phải xuất hiện trong introspection response. RFC 7662 định nghĩa metadata tùy chọn; RS và AS phải có contract rõ cho attributes mà authorization phụ thuộc.

### 5.1. Subject mapping và principal stability

Một legacy token có sub=user-123 và opaque introspection trả sub=as-sub-884 không nhất thiết là hai user khác nhau; có thể AS dùng subject namespace mới. Nhưng không tự suy đoán từ email/display name.

| Legacy issuer | Legacy subject | Canonical principal ref | Target issuer | Target subject |
| --- | --- | --- | --- | --- |
| legacy-idp | user-123 | principal-7 | as-primary | as-sub-884 |

Mapping cần uniqueness, lifecycle, merge/deprovision policy, audit và access control. Email có thể đổi và không nên làm immutable primary key nếu identity system không bảo đảm.

### 5.2. Client credentials khác user delegation

Client-credentials token có thể có subject hoặc client identity tùy AS. Không map nó thành human user role. Canonical principal phải phân biệt user, client, workload, delegated actor và token exchange relationships nếu có.

### 5.3. Scope không thay role một-một

~~~text
Legacy:
  ROLE_ORDER_MANAGER
  ROLE_ORDER_READER

Target:
  orders.read
  orders.write
  orders.approve
~~~

Không ánh xạ ROLE_ORDER_MANAGER thành cả ba scopes nếu role cũ chỉ được approve trong tenant nhất định hoặc cần maker-checker policy. Target role có thể vẫn tồn tại trong PDP; scopes chỉ là coarse-grained token grants.

### 5.4. Audience không phải permission

Token audience=orders-api chỉ định resource recipient theo AS contract. Nó không tự nói token được đọc, sửa, export hay refund. Token có audience Orders nhưng chỉ scope orders.read không được phép POST write.

### 5.5. Expiration và revocation có semantics mới

JWT legacy có thể được chấp nhận đến exp nếu signature/claims hợp lệ; opaque token mới có thể bị revoke trước exp, và RS nhìn thấy điều đó qua introspection/deny channel/cache policy. Permission parity phải tính **time dimension**: quyền hợp lệ ở T0 có thể không còn ở T1 sau revoke/role removal.

## 6. Mapping matrix và rule specification

| Rule ID | Legacy requirement | Target requirement | Conditions | Owner |
| --- | --- | --- | --- | --- |
| ORD-READ-01 | ROLE_ORDER_READER | orders.read | Tenant match + object ACL | Orders |
| ORD-WRITE-02 | ROLE_ORDER_EDITOR | orders.write | Draft state + tenant match | Orders |
| ORD-EXP-03 | ROLE_ORDER_EXPORTER | orders.export | Export quota + tenant match | Orders |
| BILL-REF-04 | ROLE_BILLING_ADMIN | billing.refund | Approval + separation of duties | Billing |
| IAM-DIS-05 | ROLE_ADMIN | identity.user.disable | Privileged workflow + audit | IAM |

Mapping không nhất thiết là 1:1. Một legacy role có thể thành nhiều granular permissions, hoặc nhiều legacy roles có thể tương đương một action sau khi domain conditions được áp dụng. Mọi many-to-many mapping cần rationale và approver.

### 6.1. Rule schema đề xuất

~~~yaml
rule_id: ORD-READ-01
resource_alias: orders-api
route:
  method: GET
  template: /orders/{id}
action: orders.read
required_scopes:
  - orders.read
principal_kinds:
  - user
conditions:
  - token.active == true
  - token.audience contains orders-api
  - token.not_expired == true
  - principal.tenant == resource.tenant
  - principal.can_read(resource)
deny:
  default: true
  reason_codes:
    - INVALID_TOKEN
    - WRONG_AUDIENCE
    - INSUFFICIENT_SCOPE
    - TENANT_MISMATCH
owner: orders-security
version: 12
~~~

Đây là schema minh họa cho policy registry, không phải cấu hình chuẩn Spring Security. Cần xác định cách evaluate contains, tenant comparison, null/missing values và policy version semantics.

### 6.2. Deny-by-default và missing attributes

Nếu target introspection không trả audience nhưng route policy yêu cầu audience validation, không tự bỏ check. AS–RS contract phải được cập nhật hoặc RS phải có trusted way khác để ràng buộc resource. Missing tenant/subject/expiry metadata không được mặc định thành wildcard.

### 6.3. Permission hierarchy

Nếu role hierarchy tồn tại, chuyển hierarchy thành explicit policy graph và kiểm tra cycles/overbroad inheritance. orders.manager có thể bao gồm orders.read và orders.write nhưng không nhất thiết bao gồm orders.refund. Không tự động kế thừa mọi action chỉ từ tên role.

### 6.4. Route-level và object-level rules

Một route gate hasAuthority với SCOPE_orders.read chỉ kiểm tra coarse scope. Service/repository vẫn cần query theo trusted tenant và object ACL. Đối soát phải cover cả route-level decision lẫn data-level filtering để tránh BOLA/IDOR.

## 7. Phân loại mismatch giữa hệ thống cũ và mới

| Legacy decision | Target decision | Diễn giải | Hành động |
| --- | --- | --- | --- |
| ALLOW | ALLOW | Parity về decision | Kiểm tra reason/obligations nếu cần |
| DENY | DENY | Parity về decision | Kiểm tra reason có đúng |
| ALLOW | DENY | Possible undergrant | Điều tra mapping/freshness/source |
| DENY | ALLOW | Possible overgrant | **Security-critical; block rollout** |

### 7.1. Overgrant

Target ALLOW trong khi legacy DENY có thể tạo privilege escalation:

- Target union scopes từ hai tokens.
- Role hierarchy mapping quá rộng.
- Target bỏ tenant condition.
- Wrong audience vẫn được chấp nhận.
- Revoked token còn positive cache.
- Custom converter cấp ROLE_ADMIN khi thiếu attribute.
- Client token bị map thành user principal.
- PDP fallback ALLOW khi timeout.

Một overgrant xác nhận được trên route/resource nhạy cảm cần chặn rollout và điều tra.

### 7.2. Undergrant

Legacy ALLOW nhưng target DENY có thể do scope grant chưa được cấp, role mapping thiếu, subject mapping sai, audience/resource contract chưa đúng, tenant membership chưa sync, policy version mới chặt hơn, dependency unavailable hoặc revocation/account disable thực sự đã xảy ra.

Undergrant ảnh hưởng availability/product, nhưng không nên giải quyết bằng cấp quyền rộng. Xác định mismatch có phải expected policy tightening hay bug.

### 7.3. Same decision nhưng khác obligations

Cả hai engine có thể trả ALLOW nhưng một engine yêu cầu mask fields, audit, step-up authentication hoặc approval. Decision parity không đủ nếu obligations khác. So sánh decision, reason code, obligations, resource filters, field masks, tenant/row predicates, policy version và freshness.

### 7.4. Không thể so sánh (UNKNOWN)

Nếu một evaluator không chạy được do AS timeout, missing policy, missing resource snapshot hoặc identity mapping unresolved, ghi UNKNOWN/NOT_EVALUATED, không ghi DENY hay ALLOW giả. Unknown không phải parity. Trong live request, target auth path vẫn fail closed nếu token state không xác minh được.

### 7.5. Taxonomy mismatch

| Reason code | Ví dụ | Severity |
| --- | --- | --- |
| TARGET_OVERGRANT | Target allow, legacy deny | Critical |
| TARGET_UNDERGRANT | Target deny, legacy allow | High/medium theo action |
| IDENTITY_MAPPING | Subject/client mapping lệch | High |
| SCOPE_MAPPING | Missing/extra scope | High |
| AUDIENCE_MISMATCH | Resource binding khác | Critical |
| TENANT_ISOLATION | Tenant condition khác | Critical |
| REVOCATION_FRESHNESS | Target dùng stale active | Critical |
| POLICY_VERSION_DRIFT | Hai evaluator chạy policy khác version | Medium/high |
| OBLIGATION_MISMATCH | Mask/audit/approval khác | High |
| DEPENDENCY_UNKNOWN | AS/PDP unavailable | Operational |
| DATA_SNAPSHOT_DRIFT | Object state khác thời điểm | Investigate |
| EXPECTED_POLICY_CHANGE | Approved tightening/loosening | Documented |

Reason codes là enum do tổ chức định nghĩa. Không đưa token/user/object IDs vào labels.

## 8. Shadow evaluation an toàn

### 8.1. Dùng cùng immutable request snapshot

Hai evaluator cần cùng canonical principal identity, principal kind, tenant context, action/method/route, resource/object snapshot hoặc version, authentication context, policy versions và evaluation timestamp/time window trong giới hạn consistency.

Nếu legacy engine dùng DB snapshot T0 còn target dùng object state T1 sau khi owner đổi, mismatch có thể là data drift chứ không phải mapping bug.

### 8.2. Tách token validation parity khỏi policy parity

**Token/identity parity:** Legacy JWT principal và target introspection metadata có map về cùng canonical subject/client/tenant/resource context không?

**Authorization parity:** Với canonical context đó, legacy policy và target policy có trả cùng effective decision/obligations không?

Nếu gộp hai bước, subject mapping bug có thể bị hiểu nhầm thành scope policy bug.

### 8.3. Shadow mode chỉ quan sát

~~~mermaid
flowchart TD
    R["Inbound request"] --> L["Current production auth path"]
    L --> LIVE["Live decision controls request"]
    L --> SNAP["Sanitized immutable decision snapshot"]
    SNAP --> OLD["Legacy evaluator (read-only)"]
    SNAP --> NEW["Target evaluator (read-only)"]
    OLD --> CMP["Decision comparator"]
    NEW --> CMP
    CMP --> MET["Bounded metrics / protected audit"]
    CMP --> AL["Mismatch alert"]
    LIVE --> API["Business operation only if live path allows"]
~~~

Shadow evaluator không trả principal cho live request, không mutate permission DB, không thực hiện business side effects, không gọi admin APIs, không làm chậm critical path quá budget. Nó có timeout/circuit/bulkhead riêng. Nếu shadow fail, ghi NOT_EVALUATED; không ảnh hưởng live decision. Không capture raw token/full claims.

### 8.4. Shadow evaluation không có nghĩa gọi hai AS cho mọi request

Có thể canonicalize principal/context từ live verified path rồi chạy policy engines độc lập. Nếu cần so token semantics, dùng synthetic controlled fixtures hoặc authorized parallel issuance/test flows. Không gửi token tới AS không phải issuer của token hoặc fan-out raw token sang nhiều AS để tìm nơi nhận.

### 8.5. Bounded asynchronous evaluation

Nếu mỗi inbound request gọi hai policy engines đồng bộ, migration có thể tăng latency/AS load. Dùng asynchronous bounded evaluation, sampling có chủ đích, replay từ sanitized audit events hoặc offline fixtures. Nếu snapshot không đủ dữ liệu để đánh giá object ACL, đánh dấu unknown thay vì đoán.

### 8.6. Sampling phải bao phủ nhóm rủi ro

Chọn strata theo route/action sensitivity, principal kind, issuer/resource alias, tenant tier/region, admin/support/break-glass flow, read/write/export/refund/disable actions, token lifecycle states và cache hit/miss path. Không chỉ sample read-only routes rồi suy parity cho privileged operations.

## 9. Decision comparator

### 9.1. Canonical decision type

~~~java
public enum Decision {
    ALLOW,
    DENY,
    UNKNOWN
}

public record AuthorizationDecision(
    Decision decision,
    String reasonCode,
    String policyVersion,
    java.util.Set<String> obligations
) {}

public record ComparisonResult(
    String ruleId,
    String mismatchClass,
    Decision legacyDecision,
    Decision targetDecision,
    boolean securityCritical
) {}
~~~

Đây là model minh họa do ứng dụng định nghĩa. Không lưu raw token, principal PII hoặc object IDs trong metric tags.

### 9.2. Comparator đơn giản

~~~java
public final class DecisionComparator {

    public ComparisonResult compare(
            String ruleId,
            AuthorizationDecision legacy,
            AuthorizationDecision target) {

        String mismatch;
        boolean critical = false;

        if (legacy.decision() == Decision.UNKNOWN
                || target.decision() == Decision.UNKNOWN) {
            mismatch = "NOT_COMPARABLE";
        } else if (legacy.decision() == Decision.DENY
                && target.decision() == Decision.ALLOW) {
            mismatch = "TARGET_OVERGRANT";
            critical = true;
        } else if (legacy.decision() == Decision.ALLOW
                && target.decision() == Decision.DENY) {
            mismatch = "TARGET_UNDERGRANT";
        } else if (!legacy.obligations().equals(target.obligations())) {
            mismatch = "OBLIGATION_MISMATCH";
            critical = true;
        } else {
            mismatch = "DECISION_PARITY";
        }

        return new ComparisonResult(
            ruleId, mismatch, legacy.decision(),
            target.decision(), critical
        );
    }
}
~~~

Code chỉ minh họa decision diff. Production comparator cần chuẩn hóa obligations, policy version, missing values, resource filters và data snapshot versions. Nếu ALLOW có obligation khác nhau, không coi là parity chỉ vì decision giống nhau.

### 9.3. Đừng để comparator trở thành authorization engine

Comparator chỉ phân loại outputs. Nó không chọn output “mạnh hơn”, union scopes/roles, override DENY bằng ALLOW, chuyển UNKNOWN thành ALLOW, tạo principal hoặc gọi business side effects. Live request chỉ sử dụng một path được chỉ định rõ trong từng migration phase.

### 9.4. Ghi mismatch event an toàn

~~~json
{
  "event": "authorization_migration_mismatch",
  "rule_alias": "ORD-READ-01",
  "resource_alias": "orders-api",
  "issuer_alias": "as-primary",
  "legacy_decision": "ALLOW",
  "target_decision": "DENY",
  "mismatch_class": "TARGET_UNDERGRANT",
  "legacy_policy_version": "legacy-v8",
  "target_policy_version": "orders-v12",
  "snapshot_consistent": true,
  "trace_id": "synthetic-trace-17"
}
~~~

Đây là event synthetic. Dùng bounded aliases và reason codes. Nếu cần drill-down đến subject/object cụ thể, lưu trong protected audit store với access controls, retention và privacy review; không đưa identifiers vào Prometheus labels.

## 10. Dữ liệu không đồng bộ và time-dependent permissions

### 10.1. Identity group sync lag

Nếu IdP remove user khỏi group nhưng permission DB/legacy JWT claims chưa cập nhật, legacy có thể còn ALLOW trong khi target đã DENY. Ghi source timestamp/version và phân biệt approved tightening, sync lag, stale token claims và identity mapping bug. Không “sửa parity” bằng cách giữ stale permission vô thời hạn.

### 10.2. Token expiry và cache freshness

JWT cũ có thể còn valid đến exp; opaque token có thể bị revoke trước đó. Target positive cache cần TTL bounded theo expiry và revocation policy. Không so legacy snapshot T0 với target state T1 mà bỏ qua timestamps.

### 10.3. Revocation trong shadow evaluation

Nếu token bị revoke giữa live authentication và asynchronous shadow evaluation, comparator cần ghi evaluation time và state version. Shadow active:false sau đó không được hủy business request đã được live path cho phép, trừ khi live policy explicitly rechecks state trước side effect. Shadow không có quyền điều khiển request.

### 10.4. Object ownership changes

Nếu order chuyển tenant/owner trong khi shadow evaluation chạy, cần snapshot/version hoặc transactional read. Không coi mismatch là token permission drift nếu hai engines nhìn thấy hai object states khác nhau.

### 10.5. Clock skew

exp và cache TTL phụ thuộc clock. Đồng bộ clocks, có skew allowance được phê duyệt và ghi timestamp source. Không tự tăng skew window lớn để giảm expired-token rejects.

## 11. Xử lý mismatch theo mức độ

### 11.1. Critical: target overgrant

Ví dụ: legacy DENY/target ALLOW; wrong audience được chấp nhận; tenant Alpha đọc object Beta; revoked token còn cache active; client credential map thành admin user; missing policy attribute default ALLOW; target scope mapping rộng hơn AS grant.

Hành động:

1. Dừng canary/cutover của rule/service liên quan.
2. Giữ live path an toàn hiện tại.
3. Preserve sanitized evidence và policy versions.
4. Xác định root cause ở identity, token metadata, mapper, PDP, cache hay domain ACL.
5. Thêm regression tests cho negative case.
6. Re-run shadow/controlled tests trước khi resume.

### 11.2. High: privileged undergrant

Legacy ALLOW, target DENY cho admin/support/refund/disable/export có thể gây outage nghiệp vụ. Điều tra source of truth, identity mapping và approval workflow. Không cấp wildcard scope để bypass.

### 11.3. Medium: ordinary undergrant

Có thể do scope chưa cấp, route mapping thiếu hoặc migration policy chặt hơn. Tạo owner/action để sửa, nhưng không thay đổi live grants cho tới khi có approval.

### 11.4. Expected mismatch

Policy tightening được phê duyệt (ví dụ bỏ global role, bắt buộc tenant match) cần change/approval reference, expected mismatch classification, effective date, affected routes/principals, communication và metrics riêng. Không gộp expected mismatch với accidental regression.

### 11.5. Unknown/not evaluated

Nếu AS/PDP timeout hoặc snapshot thiếu, ghi UNKNOWN. Không tính là parity, không lấy mẫu unknown ra khỏi report mà không công bố. Tỷ lệ unknown cao làm kết quả shadow không đủ tin cậy để cutover.

## 12. Metrics cho đối soát quyền

### 12.1. Counters chính

| Metric đề xuất | Type | Mục đích |
| --- | --- | --- |
| authz_migration_evaluations_total | Counter | Comparison attempts |
| authz_migration_parity_total | Counter | Same decision/obligations |
| authz_migration_mismatch_total | Counter | Mismatch theo class |
| authz_migration_overgrant_total | Counter | Target ALLOW, legacy DENY |
| authz_migration_undergrant_total | Counter | Target DENY, legacy ALLOW |
| authz_migration_unknown_total | Counter | Không thể so sánh |
| authz_migration_shadow_errors_total | Counter | Shadow evaluator failures |
| authz_migration_snapshot_drift_total | Counter | Input snapshots không tương thích |
| authz_migration_obligation_mismatch_total | Counter | Obligations khác |
| authz_migration_target_dependency_unknown_total | Counter | AS/PDP unavailable |
| authz_migration_live_denials_total | Counter | Live path denies, separate |

Đây là schema metric đề xuất, không phải metrics có sẵn của Spring Security. Mỗi metric cần event definition, denominator, owner và bounded labels.

### 12.2. Labels an toàn

Dùng service_alias, resource_alias, route_template, rule_alias, issuer_alias, region, mismatch_class, decision và policy_version_alias nếu tập giá trị được giới hạn. Không dùng raw subject, email, token, token fingerprint, order ID, raw tenant ID hay exception message.

### 12.3. Tỷ lệ parity

\[
Parity =
\frac{N_{\mathrm{same\ decision\ and\ obligations}}}
{N_{\mathrm{comparable\ evaluations}}}.
\]

Comparable loại evaluation có input snapshot/version không tương thích hoặc một path UNKNOWN; nhưng phải báo riêng unknown ratio để không làm parity trông đẹp giả tạo.

### 12.4. Overgrant rate

\[
OvergrantRate =
\frac{N_{\mathrm{legacy\ DENY,\ target\ ALLOW}}}
{N_{\mathrm{comparable\ evaluations}}}.
\]

Đối với high-risk rules, mục tiêu là **zero unexplained overgrant**; không lấy tỷ lệ thấp làm chấp nhận tự động.

### 12.5. Unknown rate

\[
UnknownRate =
\frac{N_{\mathrm{unknown\ evaluations}}}
{N_{\mathrm{all\ scheduled\ evaluations}}}.
\]

Nếu shadow evaluator timeout 30% nhưng 70% còn lại parity 99%, kết quả chưa đủ để kết luận migration an toàn.

### 12.6. PromQL minh họa

~~~promql
sum by (resource_alias, mismatch_class) (
  rate(authz_migration_mismatch_total[15m])
)
~~~

~~~promql
sum by (resource_alias, rule_alias) (
  rate(authz_migration_overgrant_total[5m])
)
~~~

~~~promql
sum(rate(authz_migration_unknown_total[15m]))
/
clamp_min(sum(rate(authz_migration_evaluations_total[15m])), 1)
~~~

Các truy vấn giả định metrics đã được instrument và tên/labels được export đúng. Không đưa raw identifiers vào labels.

### 12.7. Alerting

- **Critical:** bất kỳ target overgrant nào trên high-risk rule.
- **High:** audience/tenant/revocation mismatch; unknown rate vượt threshold trong canary.
- **High:** shadow evaluator có thể tác động live path hoặc phát side effects.
- **Medium:** undergrant tăng theo route/scope.
- **Medium:** identity/policy version drift.
- **Info:** expected policy tightening đã được phê duyệt.

Alert thresholds cần dựa trên traffic, severity và false-positive tests. Không suppress overgrant vì traffic thấp.

## 13. Giai đoạn migration và tiêu chí cutover

### Phase 0 — Discovery
- Inventory routes, actions, roles, scopes, claims, tenant/object policies.
- Xác định issuer/client/resource ownership.
- Chốt source of truth cho từng attribute.
- Ghi policy versions và owners.
- Xác định routes high-risk.
- Tạo synthetic test fixtures.

**Exit:** không còn protected routes chưa có owner/permission specification.

### Phase 1 — Contract design
- Định nghĩa AS introspection metadata contract.
- Chốt subject/client/tenant mapping.
- Chốt scope names và audience/resource semantics.
- Chốt expiration, revocation, cache freshness.
- Chốt error semantics và fail-closed mapping.
- Chốt Spring authorities conversion.
- Viết canonical decision schema.

**Exit:** IAM, API owner, security và AS owner ký xác nhận contract.

### Phase 2 — Offline reconciliation

Dùng fixtures/sanitized audit snapshots để evaluate old/new policy. Cover allow/deny, role hierarchy, tenants, object ACL, missing attributes, expiry/revocation, service clients và privileged actions.

**Exit:** không có unexplained overgrant; undergrant/expected changes có owner; unknown rate đủ thấp và được giải thích.

### Phase 3 — Shadow mode

Legacy path tiếp tục quyết định live request. Target opaque path chỉ introspect/evaluate read-only và ghi mismatch event an toàn. Có timeout/bulkhead để shadow không ảnh hưởng production.

**Exit:** parity theo risk tiers đạt threshold; zero unexplained high-risk overgrant; revoke/tenant/audience probes đạt; telemetry privacy pass.

### Phase 4 — Canary live

Chuyển một service/route/tenant tier hoặc tỷ lệ traffic được phê duyệt sang target path. Feature flag phải có owner, audit và rollback. Chỉ target decision được chọn cho live request theo rule rõ ràng; không union allow giữa old/new.

**Exit:** latency, 401/403, dependency unknown, parity, revocation freshness và business outcomes đều trong SLO.

### Phase 5 — Progressive rollout

Tăng dần theo risk tier, không chỉ theo traffic percentage. Admin/refund/disable routes cần criteria nghiêm hơn. Giữ synthetic probes và compare metrics xuyên rollout.

**Exit:** tất cả routes/clients trong scope đã chuyển, old path không còn được dùng cho production decisions theo inventory.

### Phase 6 — Retire legacy

- Chấm dứt issuance/acceptance legacy theo plan.
- Chờ token overlap window/expiry hoặc revoke theo contract.
- Xóa legacy code/config sau approval.
- Giữ audit evidence và rollback artifact theo retention.
- Cập nhật runbooks, ownership và support.
- Kiểm tra không còn gateway/service/job nào gửi legacy token.

**Exit:** không có legacy traffic ngoài approved exceptions; old signing keys/client secrets retire theo quy trình riêng.

## 14. Dual-run và dual-acceptance

### 14.1. Shadow evaluation không phải dual authorization

Shadow chỉ tạo decision comparison. Nó không thay live decision và không cấp quyền.

### 14.2. Dual-acceptance trong overlap

Một RS có thể tạm chấp nhận legacy JWT và opaque token trong migration window. Cần:

- Phân biệt token type/issuer qua trusted config và explicit validation paths.
- Không dựa vào prefix/length để quyết định trust.
- Mỗi token đi qua đúng validator.
- Cùng canonical authorization policy sau authentication.
- Giới hạn thời gian dual-acceptance.
- Metrics riêng cho legacy vs opaque path.
- Không union authorities nếu cả hai credential cùng xuất hiện.
- Reject ambiguous/multiple credential cases theo contract.
- Có expiry/retirement plan rõ ràng.

### 14.3. Không dùng hai tokens để tạo quyền hợp nhất

~~~text
legacy JWT: orders.read
opaque token: orders.write
combined authorities: orders.read + orders.write
~~~

Một request chỉ nên được authorize từ **credential được chọn và xác minh** theo protocol. Không cộng quyền của hai tokens khác nhau nếu không có explicit token-exchange/delegation model.

### 14.4. Issuer routing

Nếu service tạm hỗ trợ nhiều issuers, mapping issuer→validator phải là trusted static/managed configuration. Không parse opaque token hoặc gửi token tới tất cả issuers để tìm kết quả active. Một issuer trả inactive không cho phép thử token ở issuer khác.

### 14.5. Client migration

Client cần biết khi nào nhận opaque token, resource/audience nào được cấp, scope nào yêu cầu và refresh/re-auth behavior. Không gửi refresh token tới RS. Khi nhận 401/403/503, client phải xử lý đúng semantics, tránh refresh storm hoặc retry write không idempotent.

## 15. Spring Security target Resource Server

### 15.1. Servlet configuration sketch

~~~java
@Configuration
@EnableMethodSecurity
public class ResourceServerSecurity {
    @Bean
    SecurityFilterChain api(HttpSecurity http) throws Exception {
        return http
            .sessionManagement(sm ->
                sm.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.read")
                .requestMatchers(HttpMethod.POST, "/api/orders/**")
                    .hasAuthority("SCOPE_orders.write")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth2 ->
                oauth2.opaqueToken(opaque -> {}))
            .build();
    }
}
~~~

Đây là configuration sketch. Introspection URI/client auth cần cấu hình theo Spring Boot/Security version. Audience/issuer validation và tenant/object ACL không tự phát sinh từ hasAuthority checks; phải được thiết kế/test riêng. CSRF chỉ disable nếu threat model là stateless Bearer-header API phù hợp; cookie/BFF flows cần CSRF assessment.

### 15.2. Authority conversion

Spring thường map scopes thành SCOPE_... authorities tùy introspector/config. Nếu cần custom converter, chỉ tạo authorities từ metadata đã xác minh và contract đã phê duyệt. Không tự tạo ROLE_ADMIN khi attribute thiếu, không union scopes giữa credentials và không chuyển user/client principal lẫn nhau.

### 15.3. Audience validator

Nếu AS introspection contract cung cấp aud, validate đúng resource alias. Không assume framework mặc định validate mọi audience theo business policy. Test đúng audience, wrong audience, missing audience khi bắt buộc và multi-audience allowlist.

### 15.4. Method security và domain ACL

PreAuthorize/hasAuthority có thể gate scope; service vẫn cần object/tenant check. Không chuyển toàn bộ ACL thành một scope global.

### 15.5. WebFlux

Target reactive path dùng ReactiveOpaqueTokenIntrospector; cần đảm bảo cancellation, timeout, cache freshness và error mapping đúng. Không block trên event loop. Shadow evaluation phải bounded và không chặn live authentication.

## 16. Cache/revocation parity

### 16.1. Cache policy là một phần authorization behavior

Legacy JWT signature validation có thể không biết token bị revoke trước exp, trừ khi legacy có denylist/introspection. Opaque target có thể nhìn thấy revoke sớm hơn, nhưng cache positive/event lag có thể tạo stale acceptance.

So sánh token state source, cache TTL/absolute expiry, last successful introspection, deny marker version/generation, event consumer lag, revocation commit/probe timestamps và per-region stable deny result.

### 16.2. Deny-wins

Nếu AS revoke token trong lúc introspection active:true đang in-flight, late response không được ghi đè deny marker. Cache eviction đơn thuần có thể không đủ; cần conditional write/generation fencing phù hợp architecture.

### 16.3. Không coi legacy ALLOW là target phải giữ mãi

Nếu legacy JWT chứa role stale và target opaque introspection phản ánh revoke/account disable đúng, target DENY có thể là **security improvement** được phê duyệt. Ghi expected tightening, effective date và owner. Không ép target ALLOW chỉ để parity 100%.

### 16.4. Không coi target DENY luôn là an toàn

Mapper lỗi làm mọi token bị deny vẫn fail closed, nhưng migration chưa hoàn thành về availability. Đo undergrant và client impact; sửa source/mapping đúng, không nới quyền toàn cục.

## 17. Test strategy

### 17.1. Test dimensions

- Principal kinds: user, client, workload, delegated actor.
- Token state: active, inactive, expired, revoked, unknown.
- Issuer: expected, untrusted, missing.
- Audience: correct, wrong, multiple, missing.
- Scope: exact, subset, missing, extra, malformed.
- Tenant: same, cross-tenant, absent, changed.
- Object ACL: owner, non-owner, shared, deleted, transferred.
- Policy: same version, drift, approved tightening.
- Cache: fresh, expired, stale, deny marker, unavailable.
- Dependencies: AS 401/403, 429, 5xx, timeout, malformed response.
- Sender binding: bearer, DPoP valid/replay, mTLS match/mismatch.
- Runtime: Servlet, WebFlux, gateway, async job.

### 17.2. Negative tests bắt buộc

- Wrong audience không được ALLOW.
- Missing scope không được ALLOW.
- Cross-tenant object không được ALLOW.
- Revoked token không được ALLOW sau security bound.
- AS timeout không được biến thành principal.
- Unknown policy result không được default ALLOW.
- Missing exp không tạo infinite cache TTL.
- Client token không được map thành user admin.
- Legacy và target authorities không được union.
- Shadow path không được gây side effects.

### 17.3. Regression tests qua security filter chain

Dùng synthetic token và mock AS HTTP endpoint thực tế. Spring Security Test opaqueToken() có thể test authorization với mock principal, nhưng không chứng minh RFC 7662 request, RS client authentication, cache, timeout hay revocation propagation.

## 18. Ma trận kiểm thử — 100 trường hợp

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| 001 | Legacy role reader map sang orders.read | Decision parity nếu conditions giống |
| 002 | Legacy manager role map granular scopes | Mapping được approve/test từng action |
| 003 | isAdmin claim không có source evidence | Không tự map admin |
| 004 | sub namespace legacy khác AS | Canonical identity mapping rõ |
| 005 | Email thay đổi nhưng subject stable | Không đổi principal identity |
| 006 | Client credentials token | Principal kind là client/workload |
| 007 | User delegated token | Actor/subject semantics được giữ |
| 008 | Token active đúng aud/scope | Token validation pass |
| 009 | Token inactive | Invalid token deny |
| 010 | AS timeout | UNKNOWN/fail closed, không inactive |
| 011 | AS caller HTTP 401 | Integration error, không user invalid |
| 012 | AS caller HTTP 403 | Caller permission error |
| 013 | AS HTTP 429 | Bounded retry/fail closed |
| 014 | AS HTTP 503 | Dependency unknown |
| 015 | Malformed introspection JSON | Protocol error, no principal |
| 016 | active là string true | Reject schema |
| 017 | Missing active | Reject schema |
| 018 | Missing exp khi contract yêu cầu | Deny/no cache theo policy |
| 019 | Expired exp | Deny |
| 020 | Clock skew trong allowance | Boundary behavior rõ |
| 021 | Clock skew vượt allowance | Deny |
| 022 | Correct audience | Pass audience check |
| 023 | Wrong audience | Deny |
| 024 | Missing audience khi required | Deny |
| 025 | Multi-audience | Apply explicit allowlist |
| 026 | Scope exact match | Allow scope stage |
| 027 | Scope subset thiếu write | 403 insufficient_scope |
| 028 | Extra scope không được yêu cầu | Không mở thêm route quyền |
| 029 | Scope delimiter malformed | Reject/normalize theo contract |
| 030 | Scope string case variation | Case policy explicit |
| 031 | Role hierarchy cycle | Policy validation fails |
| 032 | Manager role không có refund | Refund deny |
| 033 | Tenant Alpha xem object Alpha | Allow nếu ACL pass |
| 034 | Tenant Alpha xem object Beta | Deny |
| 035 | Client đổi X-Tenant-Id | Không đổi trusted tenant |
| 036 | Tenant membership removed | Target deny theo source freshness |
| 037 | Object owner changed | Snapshot/version drift handled |
| 038 | Object deleted | Domain policy deny/not found |
| 039 | Object shared với user | ACL rule explicitly applies |
| 040 | Read scope gọi export | Deny nếu export scope riêng |
| 041 | Export scope thiếu quota | Business policy deny |
| 042 | Refund cần separation of duties | Enforce approval condition |
| 043 | Admin disable user | Privileged workflow + audit |
| 044 | Break-glass principal | Explicit bounded policy |
| 045 | Legacy ALLOW, target DENY do approved tightening | Expected mismatch documented |
| 046 | Legacy DENY, target ALLOW | Critical overgrant |
| 047 | Both ALLOW, obligations differ | Obligation mismatch |
| 048 | Both DENY, reason differs | Review reason semantics |
| 049 | One evaluator UNKNOWN | Not comparable |
| 050 | Shadow PDP timeout | Live path unchanged |
| 051 | Shadow evaluator tries DB mutation | Side-effect test fails |
| 052 | Shadow path adds request latency | Async/bulkhead regression |
| 053 | Shadow path logs raw token | Privacy test fails |
| 054 | Shadow result overrides live DENY | Critical architecture test fails |
| 055 | Canonical snapshot uses different policy versions | Mark drift/not comparable |
| 056 | Resource snapshot changes during compare | Snapshot drift |
| 057 | Legacy and target principal map different user | Identity mismatch |
| 058 | Client token maps to ROLE_ADMIN | Critical overgrant |
| 059 | Two tokens scopes are unioned | Critical overgrant |
| 060 | Issuer routing inferred from token prefix | Reject untrusted routing |
| 061 | Untrusted issuer token | Deny |
| 062 | Audience validation skipped after migration | Critical regression |
| 063 | Revoked token remains cached active | Critical stale allow |
| 064 | Late active response after revoke | Deny-wins fence |
| 065 | Revocation event consumer lag | Cache degraded/fail closed |
| 066 | Redis deny lookup unavailable | No stale allow |
| 067 | Positive TTL exceeds exp | Security regression |
| 068 | Missing exp gets infinite TTL | Security regression |
| 069 | Cache hit refreshes absolute TTL | Sliding TTL regression |
| 070 | AS timeout negative-cached inactive | Regression: no negative cache |
| 071 | Legacy JWT unexpired but target AS revoked | Approved tightening/deny |
| 072 | Token near expiry | TTL bounded and correct |
| 073 | DPoP proof valid | Holder binding passes |
| 074 | DPoP replay | Deny |
| 075 | mTLS cert matches token binding | Pass binding |
| 076 | mTLS cert mismatch | Deny |
| 077 | Servlet filter chain uses target opaque introspector | End-to-end integration passes |
| 078 | WebFlux reactive introspector timeout | Fail closed/cancel correctly |
| 079 | Spring mock principal only | Not accepted as introspection integration evidence |
| 080 | Gateway still authorizes legacy role | Gateway/RS policy parity investigated |
| 081 | Batch export checks ACL per object | No BOLA |
| 082 | Background job uses expired user token | Explicit delegation/job policy |
| 083 | Dual-acceptance legacy and opaque | Explicit validator selection |
| 084 | Both legacy and opaque credentials present | Reject ambiguity/use explicit contract |
| 085 | Authorities unioned from two tokens | Critical failure |
| 086 | Old token format after overlap window | Reject |
| 087 | Rollback code receives opaque-only token | Compatibility plan verified |
| 088 | Rollback uses stale JWT after revoke | No insecure rollback |
| 089 | Canary target undergrant spike | Pause/owner investigation |
| 090 | Canary overgrant detected | Stop immediately |
| 091 | Shadow sample excludes admin routes | Coverage gap reported |
| 092 | Unknown shadow rate high | No cutover decision |
| 093 | Expected tightening not documented | Governance failure |
| 094 | Policy version mismatch | Not comparable or explicit migration |
| 095 | Missing source-of-truth owner | Inventory blocker |
| 096 | sub mapping collision | Block rollout |
| 097 | Tenant registry stale | Dependency/identity freshness failure |
| 098 | AS metadata includes unexpected field | Ignore unless contract allows |
| 099 | Scope mapper grants wildcard on empty list | Critical failure |
| 100 | End-to-end cutover + revoke + rollback drill | No overgrant, no fail open, recovery proven |

## 19. Bài thực hành: đối soát quyền trước cutover

1. Chọn Orders API trong staging, có legacy JWT policy và target opaque AS. Xác định API owner, IAM/AS owner và security approver.
2. Inventory route template, method, action, legacy roles, target scopes, tenant/object ACL và owner.
3. Xác định source of truth cho subject, client, scope, audience, tenant membership, object ownership và revocation state.
4. Xây canonical principal mapping bằng synthetic identities; kiểm tra user/client/workload/delegated actor.
5. Viết mapping matrix; mọi many-to-many mapping có rationale và approver.
6. Viết canonical decision schema gồm principal kind, action, resource, tenant, scopes, audience, expiry, policy version và obligations.
7. Tạo fixtures read/write/export/refund, wrong audience, missing scope, cross tenant, object ownership và revoked token.
8. Chạy offline compare trên cùng canonical snapshots; phân loại parity/overgrant/undergrant/unknown/obligation mismatch.
9. Fix known overgrant trước shadow; thêm regression fixtures.
10. Enable shadow read-only; legacy vẫn quyết định live request.
11. Đo mismatch theo risk tier; tách admin/write/refund/disable khỏi read-only.
12. Test revoke synthetic token, deny marker, late active response và stable deny trên mọi region.
13. Canary một route/tier đã được approve; chỉ dùng một live authorization path.
14. Verify client nhận 401/403/503 đúng semantics; không refresh/retry loop; write retries có idempotency.
15. Diễn tập rollback bằng feature flag, không disable validation và không dùng stale credential.
16. Retire legacy chỉ khi inventory, traffic, client coverage, revocation, audit và owners xác nhận.
17. Lưu mapping version, policy approvals, test results, metrics, cutover/rollback IDs và owner sign-off; không lưu raw tokens.

## 20. Runbook khi permission mismatch xuất hiện

### 20.1. Target ALLOW, legacy DENY

1. Pause rollout cho rule/service/tenant tier liên quan.
2. Xác định cùng request snapshot/policy versions chưa.
3. Kiểm tra issuer/audience/resource binding.
4. Kiểm tra scope/role union và principal kind.
5. Kiểm tra tenant/object ACL và missing-attribute defaults.
6. Kiểm tra cache/revocation freshness.
7. Kiểm tra shadow/live path boundary.
8. Thêm negative regression test.
9. Chỉ resume sau security review và controlled replay.

### 20.2. Target DENY, legacy ALLOW

1. Xác định mismatch là expected tightening hay accidental.
2. Kiểm tra subject/client mapping.
3. Kiểm tra AS grant/scope metadata và authority converter.
4. Kiểm tra audience/tenant contract.
5. Kiểm tra group/permission sync lag.
6. Kiểm tra route policy version.
7. Kiểm tra expiry/revocation state.
8. Ghi owner cho từng rule và expected correction.
9. Không thêm wildcard/admin scope để sửa nhanh.

### 20.3. UNKNOWN hoặc target dependency failure

- Kiểm tra AS caller credentials, endpoint, DNS/TLS, pool và timeouts.
- Kiểm tra PDP/permission store/tenant registry availability.
- Không chuyển UNKNOWN thành ALLOW.
- Không tính UNKNOWN là parity.
- Trong live target path, fail closed.
- Shadow failure không được ảnh hưởng live legacy path.

### 20.4. Mismatch chỉ xuất hiện ở một region

Kiểm tra deployment version, policy version, AS replica consistency, cache namespace, event lag, clock skew và tenant routing. Không tăng rollout sang region khác cho đến khi nguyên nhân rõ.

## 21. Rollback và compatibility

### 21.1. Điều kiện rollback

- Overgrant security mismatch.
- Target AS/RS dependency không đáp ứng availability SLO.
- Revocation propagation vi phạm security bound.
- Identity/tenant mapping collision.
- Authority converter cấp sai quyền.
- Shadow instrumentation gây side effects hoặc latency.
- Client incompatibility ảnh hưởng protected APIs.

### 21.2. Rollback an toàn

1. Dừng tăng canary/traffic.
2. Chọn lại live validator theo approved feature flag/route.
3. Giữ issuer/audience/scope validation của legacy path.
4. Không chấp nhận opaque token bằng legacy JWT decoder.
5. Không để legacy JWT path bỏ qua revocation policy đã có.
6. Đánh giá tokens đã issue trong target path và overlap window.
7. Nếu cần, phối hợp AS revoke tokens/grants theo policy.
8. Giữ audit/metrics và kiểm tra no stale allow.
9. Xác nhận business side effects không bị lặp do client retry.
10. Lập kế hoạch retry migration sau corrective action.

### 21.3. Không rollback bằng cách chấp nhận mọi token

~~~text
if introspection unavailable:
    accept token using unverified claims
~~~

~~~text
if old validator rejects opaque token:
    skip authentication for migration traffic
~~~

Đúng: route/token type phải có validator tương ứng, và không có validator trusted thì deny/fail closed.

### 21.4. Token overlap window

Legacy tokens có thể còn sống đến exp; opaque tokens có thể revoke ngay. Định nghĩa issuance cutoff, acceptance cutoff, max legacy token lifetime, clock skew allowance, refresh behavior, revocation handling, client upgrade timeline, emergency revoke procedure và rollback compatibility window.

Không kéo dài legacy acceptance vô hạn chỉ vì một client chưa migrate.

## 22. Governance và ownership

| Hạng mục | Accountable owner | Consulted |
| --- | --- | --- |
| AS introspection contract | IAM/AS owner | Security, RS teams |
| Scope/resource taxonomy | API/product owner | IAM, security |
| Subject/client mapping | Identity owner | Application teams |
| Tenant membership | Tenant/platform owner | Security |
| Domain/object ACL | Business service owner | Security/product |
| Legacy-to-target mapping | Migration owner | All affected owners |
| Shadow evaluator | RS/platform owner | SRE/security |
| Overgrant sign-off | Security owner | Product/API owner |
| Cutover/rollback | Incident/change owner | SRE, IAM, application |
| Legacy retirement | Migration owner | Client owners, IAM |

Mỗi mapping rule cần một người chịu trách nhiệm và bằng chứng test. Không chấp nhận mapping tự suy ra nếu nó thay đổi privileged permissions.

## 23. Checklist production

### Discovery và source of truth

- [ ] Tất cả protected routes/actions đã được inventory.
- [ ] Controller, service, gateway, repository, job và event consumers đã được kiểm tra.
- [ ] Mỗi rule có owner, version và approver.
- [ ] Source of truth cho subject/client/scope/audience/tenant/object/revocation đã rõ.
- [ ] Legacy claims được phân loại identity/grant/policy.
- [ ] Không dùng UI hints hoặc untrusted claims làm authority.
- [ ] Principal kinds user/client/workload/delegated được phân biệt.

### Mapping và canonical model

- [ ] Legacy role/scope mappings có rationale.
- [ ] Audience được tách khỏi permission.
- [ ] Scope không thay object ACL.
- [ ] Tenant isolation được mô tả rõ.
- [ ] Missing attributes mặc định deny khi required.
- [ ] Role hierarchy không có cycles/overbroad inheritance.
- [ ] Policy obligations/field masks/audit được so sánh.
- [ ] Subject mapping collision được kiểm thử.
- [ ] Token expiration/revocation được tính trong decision model.
- [ ] DPoP/mTLS sender binding được giữ.

### Shadow evaluation và telemetry

- [ ] Same-input snapshot có version/timestamp.
- [ ] Identity parity tách khỏi policy parity.
- [ ] Shadow path read-only/side-effect-free.
- [ ] Shadow không quyết định live request.
- [ ] Async evaluation có timeout/bulkhead.
- [ ] Unknown được đo riêng, không coi là parity.
- [ ] Overgrant/undergrant/obligation mismatch có reason codes.
- [ ] Labels bounded, không token/PII/object IDs.
- [ ] Sampling bao phủ privileged routes và tenants.
- [ ] Data snapshot drift được phân loại.

### Security và cutover

- [ ] Zero unexplained overgrant trên high-risk rules.
- [ ] Audience/wrong issuer/cross-tenant negative tests pass.
- [ ] Revocation stable-deny probes pass.
- [ ] Cache TTL không vượt exp và deny-wins hoạt động.
- [ ] AS timeout/PDP unavailable fail closed.
- [ ] Canary theo risk tier, có rollback owner.
- [ ] Dual-acceptance có validator selection explicit.
- [ ] Không union authorities giữa tokens.
- [ ] Client status/retry behavior được kiểm thử.
- [ ] Legacy retirement có cutoff/overlap plan.

### Recovery và governance

- [ ] Rollback không disable authentication.
- [ ] Target-only tokens có compatibility/revoke plan.
- [ ] Change/approval references được lưu.
- [ ] Incident runbook và on-call owners cập nhật.
- [ ] Post-cutover metrics theo dõi overgrant/undergrant/unknown.
- [ ] Regression suite chạy trên Spring filter chain thật.
- [ ] Không lưu raw tokens/secrets trong evidence.
- [ ] Security/API/IAM owners sign off trước retire legacy.

## 24. Kết luận

**Đối soát quyền** khi chuyển sang opaque access token là việc chứng minh **authorization behavior** được bảo toàn hoặc thay đổi theo một quyết định có chủ đích. Việc AS trả active:true chỉ xác minh trạng thái token theo introspection; RS vẫn phải kiểm tra issuer, audience, expiry, scope, tenant, sender binding và domain/object policy.

Một migration đáng tin cậy cần source of truth rõ, permission inventory đầy đủ, canonical decision model, same-input comparison, shadow evaluation read-only, mismatch taxonomy, telemetry bounded, synthetic revocation tests và staged cutover/rollback. **Target ALLOW khi legacy DENY là overgrant cần chặn; target DENY khi legacy ALLOW phải được phân loại là expected tightening hay undergrant; UNKNOWN không phải parity và không được default ALLOW.**

### Tài liệu tham khảo

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** clients, access tokens, scopes and grants.
- **RFC 6750 — OAuth 2.0 Bearer Token Usage:** bearer error semantics, invalid_token, insufficient_scope.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token/grant revocation lifecycle.
- **RFC 7662 — OAuth 2.0 Token Introspection:** active state and optional token metadata.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** resource/audience targeting.
- **RFC 8693 — OAuth 2.0 Token Exchange:** delegated token issuance.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** sender-constrained tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** proof-of-possession and replay defense.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** OAuth security hardening.
- **Spring Security Reference — OAuth 2.0 Resource Server Opaque Tokens:** introspection, principal and authorities.
- **Spring Security Reference — Method Security:** method authorization and authorization managers.
- **Spring Security Test Reference — MockMvc/WebTestClient and opaqueToken():** mock authentication vs real introspection integration.
- **Open Policy Agent Documentation — Policy Evaluation and Testing:** policy decision and test patterns.
- **OWASP API Security Top 10:** broken object-level authorization, broken authentication and privilege escalation.
- **OWASP Authorization Cheat Sheet:** deny-by-default, least privilege and authorization checks.
- **OWASP Logging Cheat Sheet:** protect credentials and personal data in audit/telemetry.
- **OWASP Secrets Management Cheat Sheet:** secure AS client credentials and key rotation.
