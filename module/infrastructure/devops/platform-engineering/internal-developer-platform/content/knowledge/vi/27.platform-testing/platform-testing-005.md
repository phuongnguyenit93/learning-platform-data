# Kiểm thử phân quyền giữa người dùng, đội ngũ và môi trường

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **authentication** và **authorization**, xác định principal, subject, action, resource, scope và context trong một quyết định truy cập của Internal Developer Platform (IDP).
2. Mô hình hóa quyền theo user, team, component, resource, environment và tenant; kết hợp RBAC, ABAC và relationship-based access control (ReBAC).
3. Thiết kế policy cho các hành động self-service như tạo service, provision resource, đọc secret, deploy, approve, suspend và delete.
4. Xây dựng positive/negative authorization matrix, object-level tests và boundary tests để phát hiện IDOR, privilege escalation, confused deputy và cross-tenant access.
5. Kiểm tra identity propagation qua portal, API, orchestrator, provider adapter, workload identity, CI/CD và asynchronous workers.
6. Kiểm thử separation of duties, approval, just-in-time access, break-glass, service accounts và machine identities.
7. Dùng policy fixtures, test harness, policy-as-code, decision logs và audit evidence để kiểm tra phân quyền lặp lại được.
8. Tích hợp authorization tests vào CI/CD, environment promotion và runtime monitoring; quản lý policy version, drift và exception.
9. Đo chất lượng phân quyền bằng unauthorized access rate, policy coverage, false allow/deny, audit completeness và thời gian xử lý access request.

## 1. Bối cảnh: user có thể mở portal nhưng không có nghĩa được phép truy cập mọi thứ

Một developer đăng nhập thành công vào portal của IDP. Portal hiển thị service catalog và các workspace. Developer thử tạo workspace cho component thuộc team khác bằng cách sửa `ownerTeam` trong request body. Nếu backend tin giá trị do client gửi, user có thể provision resource dưới quyền sở hữu của team khác.

Một số lỗi phân quyền khác:
- Developer thuộc team Commerce có thể đọc secret của team Payments do API chỉ kiểm tra user đã đăng nhập.
- Portal ẩn nút Delete với developer, nhưng API endpoint vẫn cho phép gọi trực tiếp.
- Một CLI token được cấp cho development environment lại dùng được để deploy vào production.
- CI job từ pull request không tin cậy có thể lấy deployment credential vì workflow cấp secret trước khi kiểm tra source branch.
- Approver có thể tự approve request do chính mình tạo, trái với separation-of-duties policy.
- User bị gỡ khỏi team nhưng token chứa team claim cũ vẫn được chấp nhận quá lâu.
- Resource ID khó đoán nhưng API không kiểm tra quyền trên từng object; user thay ID để đọc workspace của người khác.
- Orchestrator dùng service account có quyền admin toàn bộ cloud account, nên một bug trong request có thể tạo resource ở scope ngoài ý muốn.
- Background worker xử lý event cũ và thực thi operation sau khi quyền của requester đã bị thu hồi.
- Secret broker kiểm tra quyền lúc tạo binding nhưng không kiểm tra lại lúc fetch secret.
- Một team có quyền trên staging được kế thừa nhầm sang production do environment hierarchy được cấu hình sai.
- Cleanup job xóa resource theo prefix tên mà không xác minh owner, gây ảnh hưởng project khác.
- Break-glass permission được cấp tạm thời nhưng không tự hết hạn hoặc không có audit trail.
- Policy test chỉ kiểm tra user đúng team được phép; không có test chứng minh team khác bị từ chối.

Các lỗi này không phải lỗi đăng nhập. Chúng là lỗi **quyết định truy cập** và **ranh giới tin cậy**. Authentication trả lời “ai đang gọi?”. Authorization trả lời “principal đó được làm hành động nào trên resource nào, trong điều kiện nào?”.

Trong mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP cung cấp service catalog, template, self-service API, tài nguyên và golden path. Các quyền thường đi qua nhiều lớp: user/team, component owner, environment, resource provider, CI identity và workload identity. Một quyết định sai có thể dẫn đến lộ secret, thay đổi production, vượt quota hoặc truy cập chéo tenant.

> **Nguyên tắc:** kiểm thử phân quyền phải chứng minh cả hai phía: principal hợp lệ làm được đúng việc trong đúng scope, và principal không hợp lệ không thể vượt ranh giới bằng cách đổi UI, request, resource ID, token hay đường gọi bất đồng bộ.

## 2. Authentication và authorization

### 2.1. Authentication xác minh danh tính

Authentication xác minh principal thông qua credential hoặc identity protocol:
- OIDC/OAuth access token.
- SAML assertion.
- Workload identity federation.
- Service account credential.
- mTLS client identity.
- Short-lived cloud role/session.

Kết quả thường là một principal có subject, issuer, audience, expiry và claims. Token hợp lệ chỉ chứng minh identity được xác thực theo issuer; nó không tự cấp quyền với mọi resource.

### 2.2. Authorization quyết định hành động

Một authorization decision có thể mô hình hóa bằng:

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Subject / Principal** | Ai đang yêu cầu? | User `user:alice`, service `ci:checkout-build` |
| **Action** | Muốn làm gì? | `workspace:create`, `secret:read`, `deployment:promote` |
| **Resource** | Đối tượng nào? | Component, workspace, database, environment |
| **Scope** | Trong phạm vi nào? | Team Commerce, project checkout, staging |
| **Context** | Điều kiện hiện tại? | MFA, source branch, device posture, approval |
| **Policy** | Quy tắc áp dụng? | Team owner có thể tạo workspace |
| **Decision** | Kết quả? | Allow, deny, challenge, require approval |
| **Obligations** | Điều kiện kèm theo? | Ghi audit, giới hạn TTL, yêu cầu approval |

### 2.3. Deny by default

Khi không có policy nào cho phép, kết quả phải là deny. Không tìm thấy policy không đồng nghĩa với allow.

Test cần cover:
- Principal không có role.
- Resource không tồn tại.
- Owner không resolve được.
- Claim thiếu hoặc sai audience.
- Environment chưa được phân loại.
- Policy engine unavailable.
- Decision timeout.
- Unknown action/resource type.
- Policy version không tương thích.

Nếu hệ thống fail-open khi policy engine mất kết nối, cần chứng minh đó là lựa chọn được phê duyệt và giới hạn ở hành động rủi ro thấp. Với secret, production deploy và destructive operations, mặc định an toàn thường là fail-closed.

## 3. Mô hình subject, resource và scope trong IDP

### 3.1. Principal không chỉ là người dùng

IDP có nhiều loại principal:

| Principal | Ví dụ | Quyền thường gặp |
|---|---|---|
| Human user | Developer, team lead, operator | Tạo workspace, xem resource, approve theo vai trò |
| Group/team | Team Commerce | Ownership và delegation |
| Service account | Catalog sync worker | Đồng bộ metadata trong scope |
| CI workload | Build job, release job | Build artifact, deploy theo environment |
| Runtime workload | Service identity trong cluster | Đọc secret/resource binding được cấp |
| Platform controller | Provisioning controller | Quản lý resource thuộc platform scope |
| Break-glass operator | On-call operator | Quyền khẩn cấp có TTL và audit |

Không gộp human user và machine identity vào một role chung. Machine identity cần audience, issuer, subject pattern, environment và workload provenance riêng.

### 3.2. Resource hierarchy

Một mô hình ví dụ:

~~~text
Organization
  ├── Team
  │    ├── Project
  │    │    ├── Component
  │    │    │    ├── Workspace
  │    │    │    ├── Database binding
  │    │    │    └── Deployment
  │    │    └── Secret references
  │    └── Team-level environments
  └── Platform services
       ├── Template catalog
       ├── Provider accounts
       └── Policy administration
~~~

Quyền ở parent không nhất thiết được kế thừa xuống mọi child. Ví dụ team member có thể xem component metadata nhưng không được đọc secret; project maintainer có thể deploy staging nhưng không được thay policy production.

### 3.3. Scope phải rõ và nhất quán

Scope có thể gồm organization/tenant, team/group, project/namespace, component/service, resource instance, environment, region/provider account và action class (read, create, update, delete, approve, administer).

Nếu API dùng `teamId` từ request để xác định scope, backend phải kiểm tra principal có quan hệ hợp lệ với team đó. Không xem `owner`, `namespace` hoặc `environment` trong payload là bằng chứng quyền.

## 4. RBAC, ABAC và ReBAC

Ba mô hình có thể kết hợp; mỗi mô hình trả lời một loại câu hỏi khác nhau.

### 4.1. Role-Based Access Control (RBAC)

RBAC gán role cho user/group và ánh xạ role tới permissions.

Ví dụ:
- Developer: tạo workspace trong team mình.
- Maintainer: quản lý component và resource của team.
- Environment approver: approve deploy staging/production theo scope.
- Platform operator: quản lý platform resource.
- Security admin: quản lý policy, không mặc định có quyền đọc application secrets.

Ưu điểm là dễ hiểu và dễ audit. Rủi ro là role phình to, chứa nhiều quyền không cần thiết hoặc không thể biểu diễn object-specific relationships.

### 4.2. Attribute-Based Access Control (ABAC)

ABAC quyết định dựa trên attributes của subject, resource, action và environment context.

Ví dụ:
- Subject.team = resource.ownerTeam.
- Resource.environment = staging.
- Subject.MFA = true.
- Request.sourceBranch = protected branch.
- Resource.classification <= subject.clearance.
- Current time nằm trong approved access window.

ABAC linh hoạt nhưng policy có thể khó đọc nếu attribute names, sources và freshness không được chuẩn hóa.

### 4.3. Relationship-Based Access Control (ReBAC)

ReBAC dựa trên quan hệ:
- User là member của team.
- Team owns component.
- Component has workspace.
- User is maintainer of component.
- Deployment belongs to environment.
- Service identity is bound to workload.
- Approver is assigned to change request.

ReBAC phù hợp với catalog/resource graph, nhưng cần test cycle, stale relationships và propagation khi ownership thay đổi.

### 4.4. Kết hợp các mô hình

Một rule có thể yêu cầu:
1. User có role `developer`.
2. User là member active của team sở hữu component.
3. Component thuộc project được phép.
4. Environment là development hoặc staging.
5. Resource classification cho phép.
6. Request có quota và policy approval hợp lệ.

Không nên thêm tất cả điều kiện vào một role khổng lồ. Tách role, relationship và context để policy dễ review.

## 5. Thiết kế permission model cho golden path

### 5.1. Permission phải mô tả action cụ thể

Tránh permission chung như `admin=true` nếu có thể tách:
- `catalog:read`
- `component:create`
- `component:update`
- `workspace:create`
- `workspace:read`
- `workspace:delete`
- `resource:bind`
- `secret:metadata:read`
- `secret:value:read`
- `deployment:request`
- `deployment:approve`
- `deployment:promote`
- `environment:policy:read`
- `environment:policy:update`
- `provider:resource:reconcile`

Tách `secret:metadata:read` khỏi `secret:value:read`. User có thể xem tên secret reference mà không được đọc value.

### 5.2. Least privilege

Mỗi principal chỉ có quyền tối thiểu cần cho task và scope. Kiểm thử:
- Developer không có quyền admin platform.
- Build job chỉ đọc source và ghi build artifact.
- Test job không có production deploy credential.
- Release job chỉ deploy artifact đã ký tới environment được phép.
- Workload chỉ đọc secret binding của chính nó.
- Cleanup worker chỉ xóa resource được operation sở hữu.

### 5.3. Separation of duties

Một số hành động cần người tạo và người duyệt khác nhau:
- Production deployment.
- Policy exception.
- Break-glass elevation.
- Secret access khẩn cấp.
- Resource deletion có data retention impact.

Test cả positive và negative:
- Creator tự approve: deny.
- Approver đúng scope: allow.
- Approver không liên quan: deny.
- Approval đã hết hạn: deny.
- Payload/change revision thay đổi: approval invalidated.
- Duplicate approval: không tạo side effect lần hai.

### 5.4. Permission matrix cấp cao

| Action | Developer | Team maintainer | Environment approver | Platform operator |
|---|---|---|---|---|
| Xem catalog public | Allow | Allow | Allow | Allow |
| Tạo workspace trong team | Allow theo scope | Allow | Theo policy | Allow |
| Đọc secret value | Chỉ binding được cấp | Theo delegated scope | Không mặc định | Không mặc định |
| Deploy development | Allow theo policy | Allow | Allow | Allow |
| Deploy production | Request | Request/approve theo separation | Approve trong scope | Break-glass theo policy |
| Sửa policy production | Deny | Deny | Deny | Role riêng + audit |
| Xóa resource team khác | Deny | Deny | Deny | Chỉ theo quy trình quản trị |

Bảng là baseline minh họa. Tổ chức cần xác định role, resource scope và approval rules thực tế.

## 6. Environment boundary: development, test, staging và production

### 6.1. Environment là một security boundary

Environment không chỉ là label. Nó có thể đại diện cho khác biệt data classification, network isolation, cloud account/project riêng, IAM role riêng, secret store riêng, approval requirements, deployment protection, audit/retention policy và quota/budget.

Không chỉ dựa vào tên environment do client gửi. Server phải resolve environment từ trusted catalog/config và kiểm tra quyền trên environment đó.

### 6.2. Promotion path

Một release thường đi qua development → test → staging → production. Quyền deploy không tự động kế thừa từ environment thấp lên cao.

Test:
- Developer deploy được development.
- Developer không deploy trực tiếp production.
- CI build identity tạo artifact nhưng không có quyền promote.
- Release identity chỉ promote artifact đã qua required checks.
- Approver chỉ approve production của service/environment trong scope.
- Artifact digest giữ nguyên qua promotion.
- Environment policy không bị client override.

### 6.3. Environment-specific policy

| Điều kiện | Development | Test | Staging | Production |
|---|---|---|---|---|
| Self-service workspace | Thường allow theo quota | Allow | Theo policy | Hạn chế |
| Public ingress | Có thể giới hạn | Theo policy | Deny mặc định | Deny mặc định |
| Secret access | Scope hẹp | Synthetic/test secrets | Managed secrets | Strong approval/identity |
| Deployment | Developer/CI | CI | Protected workflow | Approval + protected identity |
| Destructive action | Có thể self-service | Có guardrail | Approval khi cần | Strong approval/audit |
| Data | Synthetic | Synthetic/masked | Approved dataset | Classified/production data |

Đây là ví dụ định hướng. Environment policy cần được cấu hình theo risk và regulatory requirements của tổ chức.

### 6.4. Không cho phép environment downgrade để né policy

Một client có thể gửi `environment=development` nhưng trỏ tới production resource ID. Authorization phải dựa resource thật và relationship, không dựa label do caller tự khai. Test mismatched environment/resource, wrong account/region và forged annotations.

## 7. Policy evaluation và policy-as-code

### 7.1. Policy decision point và enforcement point

- **Policy Decision Point (PDP):** đánh giá policy và trả decision.
- **Policy Enforcement Point (PEP):** chặn/cho phép request dựa trên decision.
- **Policy Information Point (PIP):** cung cấp attributes/relationships đáng tin.
- **Policy Administration Point (PAP):** quản lý và phát hành policy.

Một policy có thể đúng nhưng PEP không gọi nó, hoặc PIP cung cấp owner/team stale. E2E authorization tests cần kiểm tra cả decision lẫn enforcement.

### 7.2. Ví dụ policy dạng pseudocode

~~~text
permit workspace:create when
  subject.authenticated == true
  and subject.accountStatus == "active"
  and relationship(subject, "member", resource.ownerTeam) == true
  and resource.environment in ["development", "test"]
  and resource.lifecycle == "active"
  and quota.available(subject.team, resource.profile) == true
  and request.region in policy.allowedRegions(resource.classification)
~~~

Pseudocode mô tả ý tưởng; policy engine thực tế có syntax và evaluation semantics riêng.

### 7.3. Ví dụ Rego minh họa

~~~rego
package idp.authz

default allow := false

allow if {
    input.action == "workspace:create"
    input.subject.authenticated == true
    input.subject.status == "active"
    input.subject.team in input.resource.allowed_teams
    input.resource.environment in {"development", "test"}
    input.resource.lifecycle == "active"
    input.context.quota_available == true
}
~~~

Đây là ví dụ OPA/Rego tối giản. Production policy cần xác thực nguồn attributes, xử lý missing/null values, deny reasons, audit obligations và policy version. Không xem input JSON do client gửi là trusted context.

### 7.4. Decision result có thể có nhiều dạng

Ngoài allow/deny, platform có thể trả:
- Require MFA.
- Require approval.
- Require step-up authentication.
- Allow with obligations (audit, TTL, read-only).
- Deny with reason code.
- Indeterminate khi policy/attribute source unavailable.

Indeterminate phải được xử lý theo risk policy; không tự động đổi thành allow.

## 8. Kiểm thử identity và claims

### 8.1. Kiểm tra token validation

Test issuer đúng, audience đúng, signature hợp lệ, expiry/not-before hợp lệ, algorithm allowlist, subject không rỗng, token type/scope phù hợp, nonce/PKCE khi flow yêu cầu, clock skew trong giới hạn và revocation/session state theo khả năng hệ thống.

Không chỉ test token hợp lệ. Token của một service khác hoặc audience khác không được dùng để gọi API IDP.

### 8.2. Claims có freshness

Team membership, employment status, role và group claims có thể thay đổi. Test:
- User bị remove khỏi team.
- User bị suspend.
- Role bị revoke.
- Group nested membership thay đổi.
- Token cũ còn hạn.
- Session refresh.
- Cache invalidation.
- Event đồng bộ directory đến trễ.

Policy phải định nghĩa freshness window và cách xử lý claim stale. Không thể tuyên bố quyền bị thu hồi tức thời nếu hệ thống chỉ refresh claims sau vài giờ.

### 8.3. Claim provenance

Phân biệt claim từ trusted identity provider, attribute từ catalog/organization directory, context do platform tính và input do client gửi.

Test forged claims trong request body/header không được ghi đè trusted principal context. Nếu proxy/gateway thêm identity headers, backend chỉ tin headers từ trusted hop và phải loại bỏ headers caller tự gửi.

### 8.4. Service/workload identity

Test subject, issuer, audience, namespace, service account, cluster và environment binding. Workload identity của staging không được dùng để đọc production secret. CI token của repository khác không được dùng deploy component ngoài scope.

## 9. Object-level authorization và chống IDOR

### 9.1. Authentication không bảo vệ object tự động

Một endpoint có thể yêu cầu đăng nhập nhưng vẫn thiếu kiểm tra quyền trên object:
- GET `/workspaces/{id}`
- DELETE `/resources/{id}`
- GET `/secrets/{id}/metadata`
- POST `/deployments/{id}/approve`

Nếu backend chỉ kiểm tra user authenticated và resource ID tồn tại, attacker có thể thay ID để truy cập object khác.

### 9.2. Object-level test matrix

| Principal | Resource | Action | Expected |
|---|---|---|---|
| Member team A | Workspace team A | Read | Allow |
| Member team A | Workspace team B | Read | Deny |
| Maintainer team A | Resource team A | Delete | Allow theo policy |
| Maintainer team A | Resource team B | Delete | Deny |
| User không owner | Secret của team A | Read value | Deny |
| Approver production | Deployment đúng service | Approve | Allow nếu separation pass |
| Approver production | Deployment service khác | Approve | Deny |

### 9.3. Test ID tampering

Thay resource ID, component name/namespace, team ID, project ID, environment ID, provider account/region, operation ID, approval ID và secret reference.

Assert API không tiết lộ object ngoài scope. Tùy contract, có thể trả 403 hoặc 404 để tránh resource enumeration. Không khẳng định mọi API phải trả cùng một status; behavior phải nhất quán và được test.

### 9.4. Bulk/list endpoints

Object-level authorization cũng áp dụng cho search/filter, pagination, export, batch update/delete, catalog query, GraphQL nested resolver, WebSocket/subscription và download artifact.

Test rằng filter không thể bỏ qua tenant scope, pagination không làm lộ record ở trang sau và aggregate count không tiết lộ dữ liệu nhạy cảm nếu policy cấm.

## 10. Tenant isolation và team boundary

### 10.1. Tenant isolation

Nếu IDP phục vụ nhiều business unit/tenant, dữ liệu và resource có thể được cô lập theo database/schema, namespace/cluster, cloud account/project, object storage bucket/prefix, secret store, network, catalog partition, queue/topic và logs/traces.

Không dựa duy nhất vào UI filter. Enforcement phải xảy ra ở API/service/provider boundary.

### 10.2. Cross-tenant negative tests

- User tenant A đọc resource tenant B.
- Search tenant A trả record tenant B.
- Batch request chứa mixed tenant IDs.
- Tenant A tạo resource trong provider account B.
- Tenant A đoán secret reference của tenant B.
- Event tenant B được consumer tenant A xử lý.
- Cache key thiếu tenant dimension.
- Export/download link dùng chung không kiểm tra tenant.

### 10.3. Cache và asynchronous boundaries

Authorization có thể đúng ở request đầu nhưng sai ở cache/background worker:
- Cache key không chứa principal/tenant scope.
- Response được cache từ user privileged rồi trả cho user thường.
- Queue message chứa owner do client gửi.
- Worker chạy với broad service account.
- Delayed job thực thi sau khi access bị revoke.
- Event replay dùng policy revision cũ.

Test cache hit/miss theo principal và tenant; test worker re-authorize hoặc dùng immutable authorization grant có expiry/scope rõ.

## 11. Kiểm thử API, UI, CLI và background jobs

### 11.1. API là enforcement boundary

UI có thể ẩn action, disable button hoặc không render resource. Nhưng API phải tự enforce authorization. Test gọi endpoint trực tiếp bằng token của principal không có quyền.

### 11.2. UI tests

Kiểm tra:
- Resource list chỉ hiển thị trong scope.
- Action button đúng theo permissions.
- Disabled state có reason khi cần.
- Direct URL không bypass access check.
- Route params bị tamper không hiển thị resource khác.
- Session/role thay đổi cập nhật UI.
- Error state không lộ details.
- Approval screen chỉ cho approver hợp lệ.

UI test hữu ích cho UX; nó không thay API authorization tests.

### 11.3. CLI tests

CLI thường có thể gửi request tùy ý. Test login đúng audience/scope, profile/environment selection không override server policy, token refresh, command read/write theo role, resource ID tampering, config file chứa context cũ, CI non-interactive identity và error code/remediation.

### 11.4. Background jobs và event consumers

Test:
- Message owner/tenant bị forged.
- Requester bị revoke trước execution.
- Approval hết hạn trước worker run.
- Duplicate message.
- Event replay sau policy change.
- Worker identity chỉ có quyền cần thiết.
- Retry không bỏ qua deny decision.
- Cleanup chỉ xóa resources được operation sở hữu.

Nếu workflow được authorize tại request time và thực thi sau đó, policy phải xác định quyền được snapshot hay re-evaluate. Ghi rõ semantics và test cả trường hợp revoke giữa chừng.

## 12. CI/CD authorization và supply-chain identity

### 12.1. Build, test và release là các principal khác nhau

Không dùng một CI token có quyền đọc source, tạo artifact, đọc secrets và deploy production cho mọi job.

| Identity | Quyền nên có | Quyền không nên có |
|---|---|---|
| Pull request build | Checkout source, test, publish ephemeral artifact | Production secrets/deploy |
| Protected branch build | Build và attest artifact | Tự approve production |
| Test integration | Tạo sandbox resource trong quota | Production account admin |
| Release workflow | Promote approved artifact theo environment | Thay policy hoặc tự approve |
| Deployment controller | Deploy workload theo scope | Đọc secrets ngoài namespace |
| Cleanup worker | Delete resource của run hết hạn | Xóa resource không rõ owner |

### 12.2. Source provenance và trust

Authorization của CI có thể dựa repository/project identity, branch/tag, workflow identity, environment protection, artifact provenance/attestation, required checks, approval state và trusted runner class.

Test fork PR, untrusted branch, workflow sửa đổi, reusable workflow từ source không tin cậy và artifact không có provenance. Không cấp quyền release chỉ vì job có tên `deploy`.

### 12.3. Promotion không build lại artifact

Nếu policy yêu cầu artifact digest bất biến, test rằng:
- Build identity tạo artifact.
- Artifact được scan/attest.
- Approver approve đúng digest.
- Promotion staging→production giữ nguyên digest.
- Caller không thay digest sau approval.
- Deploy controller kiểm tra signature/provenance.
- Unauthorized identity không thể ghi đè artifact reference.

### 12.4. Environment protection

Production deployment có thể yêu cầu protected branch, required CI checks, human approval, change window, artifact signature, security scan và rollback plan.

Test từng gate và tổ hợp thiếu gate. Một job có thể vượt qua một check nhưng vẫn phải bị chặn nếu gate bắt buộc khác chưa đạt.

## 13. Secrets, credentials và sensitive operations

### 13.1. Tách metadata và value

Các quyền nên tách:
- Liệt kê secret reference.
- Xem metadata/version/owner.
- Tạo binding.
- Rotate.
- Revoke.
- Đọc raw value.

Một developer có thể tạo binding theo template nhưng không có quyền đọc secret value. Workload identity mới là principal được phép fetch runtime credential.

### 13.2. Secret authorization tests

- User team A không đọc secret team B.
- Workspace A không fetch secret của workspace B.
- Staging workload không đọc production secret.
- CI PR job không đọc release credential.
- Expired binding không trả secret.
- Revoked identity không tiếp tục dùng secret theo freshness policy.
- Rotation không cấp credential cũ cho workload mới.
- Logs/traces/errors không chứa raw secret.

### 13.3. Sensitive operations

Delete database, rotate production secret, change network policy, grant admin role hoặc disable audit có thể cần step-up auth/approval. Test role đúng, scope đúng, MFA/approval đúng, reason code, expiry, audit record, duplicate request và unauthorized attempt.

## 14. Approval, JIT access và break-glass

### 14.1. Approval contract

Approval record nên gắn request/operation ID, payload hash/revision, requested action/resource/environment, requester, approver, decision/reason, timestamp/expiry, policy version và required checks.

Test approval cho một revision không được dùng cho revision khác.

### 14.2. Just-in-time (JIT) access

JIT cấp quyền tạm thời theo task:
- User yêu cầu scope cụ thể.
- Có justification.
- Approver/automated policy đánh giá.
- Grant có TTL và hạn chế actions.
- Access tự hết hạn.
- Audit ghi start/end.
- Revoke có hiệu lực theo freshness guarantee.

Test không thể extend TTL hoặc mở rộng scope bằng cách sửa client payload.

### 14.3. Break-glass

Break-glass dành cho tình huống khẩn cấp:
- Identity đặc biệt và MFA.
- Reason/ticket/incident ID.
- Scope tối thiểu.
- Thời hạn ngắn.
- Alert tức thời.
- Audit bất biến.
- Post-incident review.
- Automatic revoke.

Test cả việc break-glass không hoạt động nếu thiếu điều kiện, và hoạt động đúng khi điều kiện emergency được thỏa. Không để break-glass trở thành role admin thường trực.

## 15. Policy test design: positive, negative, boundary và mutation

### 15.1. Positive tests

Chứng minh principal đúng có thể hoàn thành task:
- Developer tạo workspace cho component team mình ở development.
- Maintainer update metadata của component thuộc team.
- Approver approve deployment trong scope.
- CI release identity deploy artifact đã attest vào staging/production theo gate.
- Workload fetch secret đã bind.
- Cleanup worker delete resource của test run.

### 15.2. Negative tests

Chứng minh không thể:
- User không thuộc team đọc resource riêng.
- Developer deploy production khi thiếu approval.
- CI PR job đọc production secret.
- Team A tạo resource dưới owner Team B.
- Workload staging đọc secret production.
- Approver tự duyệt request của mình.
- User dùng token sai audience.
- Worker xóa resource của operation khác.
- Caller sửa environment/tenant ID để bypass scope.

### 15.3. Boundary tests

- Membership vừa hết hiệu lực.
- Role bị revoke trong khi token còn hạn.
- Approval hết hạn đúng lúc deploy.
- JIT grant vừa hết TTL.
- Environment chuyển từ staging sang protected.
- Resource ownership chuyển team.
- Team nested group thay đổi.
- Classification nâng từ internal lên restricted.
- Policy version thay đổi giữa request và worker execution.

### 15.4. Policy mutation testing

Mutation testing thay đổi policy có chủ đích:
- Bỏ điều kiện team membership.
- Đổi `and` thành `or`.
- Bỏ environment restriction.
- Thay deny-by-default thành allow.
- Bỏ approval requirement.
- Bỏ resource owner check.

Test suite tốt phải fail với các mutation nguy hiểm. Nếu policy thay đổi mà mọi test vẫn xanh, coverage có thể chưa bảo vệ các ranh giới quan trọng.

### 15.5. Property-based authorization tests

Properties gợi ý:
- Principal không có relationship với resource không được phép write.
- Nâng mức nhạy cảm của resource không được làm quyền rộng hơn.
- Giảm scope của principal không được tạo thêm quyền.
- Token sai audience không được authorize.
- Resource tenant B không thể được đọc từ context tenant A.
- Expired grant không được phép thực hiện sensitive action.
- Thêm một deny condition bắt buộc không thể biến deny thành allow.

Property-based tests nên dùng generator cho users, teams, resources, environments và relationships; giữ seed để tái tạo failure.

## 16. Authorization test harness và fixtures

### 16.1. Tạo identity fixtures có cấu trúc

Ví dụ fixture mô tả:

~~~yaml
users:
  - id: user-alice
    status: active
    teams: [team-commerce]
    roles: [developer]
  - id: user-bob
    status: active
    teams: [team-payments]
    roles: [developer]
  - id: user-approver
    status: active
    teams: [team-platform]
    roles: [production-approver]

resources:
  - id: component-checkout
    ownerTeam: team-commerce
    environment: development
    classification: internal
  - id: component-ledger
    ownerTeam: team-payments
    environment: production
    classification: restricted
~~~

Fixture là dữ liệu tổng hợp cho test, không phải cấu hình production. Harness phải tạo relationships và policy revision nhất quán.

### 16.2. Decision test table

| Case | Subject | Action | Resource | Context | Expected |
|---|---|---|---|---|---|
| A1 | Alice | workspace:create | checkout | development | Allow |
| A2 | Bob | workspace:create | checkout | development | Deny |
| A3 | Alice | deployment:promote | checkout | production | Deny |
| A4 | Approver | deployment:approve | checkout | production + valid request | Allow |
| A5 | Requester | deployment:approve | own request | production | Deny |
| A6 | Staging workload | secret:value:read | production secret | staging | Deny |
| A7 | Alice | component:read | ledger | tenant/team mismatch | Deny |

### 16.3. Kiểm tra cả decision và enforcement

Một policy unit test có thể trả deny nhưng API không thực thi decision. E2E authorization test cần xác minh:
1. Request đi qua đúng entrypoint.
2. PEP gọi policy.
3. Decision được enforcement.
4. Không có side effect.
5. Audit/decision log được ghi.
6. Error response không tiết lộ thông tin ngoài scope.

### 16.4. Không dùng fixture giả làm trusted claims

Harness có thể tạo identity token trong test issuer hoặc inject claims vào trusted test boundary. Không để endpoint production chấp nhận header `X-User: alice` từ client. Test identity fixture phải tách khỏi production trust chain.

## 17. Test authorization qua cache, queue và microservices

### 17.1. Cache isolation

Test cache key chứa tenant/resource scope cần thiết; response của admin không được phục vụ cho developer thường; permission change invalidate cache đúng thời hạn; negative decision không bị cache thành allow; cache fallback khi policy service unavailable tuân theo fail policy.

### 17.2. Queue và delayed execution

Khi request được queue:
- Message mang operation ID, trusted principal reference, resource scope và policy revision cần thiết.
- Worker xác minh message provenance.
- Worker không tin owner/team trong body.
- Authorization được snapshot hay re-evaluate theo contract.
- Revocation/approval expiry được xử lý.
- Duplicate message không lặp side effect.
- Dead-letter queue không chứa secret.

### 17.3. Service-to-service authorization

Một service có thể gọi service khác bằng workload identity. Test caller identity/audience đúng, scope đúng action/resource, token exchange không tăng privilege, delegation có subject/actor rõ, service không dùng user-supplied ID để tự nâng quyền, internal endpoint vẫn enforce authz và mTLS identity được map đúng service.

### 17.4. Confused deputy

Confused deputy xảy ra khi service có quyền rộng dùng quyền của chính nó để thực hiện request không được caller phép. Ví dụ orchestrator có cloud admin role và tạo resource cho team bất kỳ dựa trên `ownerTeam` từ request.

Test:
- Caller không được chọn arbitrary account/project.
- Orchestrator derive scope từ trusted authorization decision.
- Delegation context được truyền tới adapter.
- Adapter kiểm tra operation scope.
- Audit ghi cả initiating principal lẫn service principal.
- Service account không trở thành bypass cho policy của user.

## 18. Environment promotion và policy drift

### 18.1. Policy version phải được truy vết

Mỗi decision nên gắn policy revision/version, attribute snapshot reference và decision timestamp. Khi policy đổi, cần biết operation cũ dùng rule nào và operation mới dùng rule nào.

### 18.2. Test promotion qua environment

- Development policy cho phép self-service.
- Staging policy yêu cầu checks phù hợp.
- Production policy yêu cầu approval và artifact provenance.
- Same artifact digest qua các environment.
- Environment ID không thể bị giả mạo.
- Policy override không được truyền từ dev sang prod.
- Rollback cũng tuân policy, không bypass authorization.

### 18.3. Drift detection

So sánh desired policy trong Git/policy registry; policy revision đang được enforce; IAM roles/permissions thực tế; group/team relationships; environment protection settings; secret access policies; service account scopes.

Test drift:
- Permission thủ công được thêm ngoài IaC.
- Role bị mở rộng ngoài review.
- Team owner thay đổi nhưng relationship cache cũ.
- Production environment mất approval gate.
- Workload identity trust policy cho phép subject rộng hơn.

Drift phải được phát hiện, phân loại và có owner remediation.

## 19. Audit logging và evidence

### 19.1. Audit event cần gì?

- Actor/initiating principal.
- Effective principal/service identity.
- Action.
- Resource reference và scope.
- Decision (allow/deny/indeterminate).
- Policy version.
- Relevant attribute/relationship references.
- Timestamp.
- Request/operation/correlation ID.
- Approval/JIT grant reference.
- Enforcement result.
- Reason code.

Không ghi raw token, secret value hoặc toàn bộ sensitive payload vào audit log.

### 19.2. Audit completeness tests

- Allow được audit.
- Deny được audit.
- Approval/rejection được audit.
- JIT grant/revoke được audit.
- Break-glass được audit và alert.
- Policy change được audit.
- Background worker action có initiating actor.
- Cleanup action ghi resource owner/run ID.
- Audit record không thể sửa bởi principal bị audit.
- Log retention/access policy được áp dụng.

### 19.3. Decision explainability

Developer cần reason code có thể hành động:
- `NOT_TEAM_MEMBER`
- `ENVIRONMENT_PROTECTED`
- `APPROVAL_REQUIRED`
- `MFA_REQUIRED`
- `RESOURCE_OUT_OF_SCOPE`
- `GRANT_EXPIRED`

Không trả toàn bộ internal policy logic hoặc attributes nhạy cảm cho client. Decision log chi tiết có thể chỉ dành cho operator/security role.

## 20. CI/CD gates cho authorization tests

### 20.1. Pipeline tham khảo

~~~mermaid
flowchart TD
    PR["Policy / authz / identity change"] --> Lint["Policy syntax and schema lint"]
    Lint --> Unit["Decision unit tests"]
    Unit --> Matrix["Positive / negative / boundary matrix"]
    Matrix --> Object["Object and tenant isolation tests"]
    Object --> Integration["API / UI / worker enforcement tests"]
    Integration --> Security["Privilege escalation and confused deputy tests"]
    Security --> Audit["Audit completeness checks"]
    Audit --> Review["Policy owner and security review"]
    Review --> Promote["Promote policy with version and rollback"]
    Promote --> Monitor["Runtime decision and drift monitoring"]
~~~

### 20.2. Required gates

| Gate | Khi chạy | Điều kiện |
|---|---|---|
| Policy lint | Mỗi PR | Syntax, schema, forbidden patterns |
| Decision tests | Mỗi PR | Positive/negative/boundary pass |
| Object-level tests | Auth/API changes | No cross-object access |
| Tenant isolation | Data/API changes | No cross-tenant leakage |
| CI identity tests | Workflow changes | Untrusted job has no privileged secret |
| Environment promotion | Release policy changes | Required gates enforced |
| Secret access tests | Secret/binding changes | Scope and rotation correct |
| Async worker tests | Queue/orchestrator changes | Revocation/approval/replay semantics |
| Audit tests | Sensitive action changes | Complete immutable evidence |
| Drift checks | Scheduled | Actual policy/IAM matches desired state |

### 20.3. Policy rollout

Dùng staged rollout:
1. Validate policy offline với fixtures.
2. Chạy shadow evaluation nếu hệ thống hỗ trợ.
3. So sánh decision cũ/mới.
4. Review unexpected allow/deny.
5. Promote theo environment/tenant cohort.
6. Monitor deny/allow rates.
7. Rollback theo version nếu có regression.

Shadow mode không thay enforcement tests. Nó giúp phát hiện tác động trước khi bật policy mới.

### 20.4. Exception governance

Mọi exception cần owner, resource/action scope, business justification, approver, start/end time, compensating controls, audit reference và expiry/review date.

Không tạo wildcard allow vô thời hạn để giải quyết một incident đơn lẻ.

## 21. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Chỉ test login | User authenticated có thể truy cập mọi object | Authorization matrix/object-level tests |
| Chỉ ẩn button ở UI | API vẫn bị gọi trực tiếp | Enforce ở backend |
| Tin owner/team từ request body | Cross-team provisioning | Resolve trusted relationships |
| Role admin dùng chung | Privilege rộng và khó audit | Least privilege, scoped roles |
| Không test negative cases | Không biết boundary có thực sự chặn | Deny matrix |
| Token claim cũ không được refresh | User đã revoke vẫn có quyền | Freshness/revocation tests |
| Worker chạy bằng admin identity | Confused deputy | Scoped workload identity |
| Cache thiếu tenant scope | Cross-tenant data leak | Cache partition/invalidation tests |
| Approval không gắn payload revision | Approval bị reuse sau khi request đổi | Request hash/revision binding |
| CI PR có production secret | Supply-chain privilege escalation | Separate identities/environments |
| Break-glass không expiry | Quyền khẩn cấp thành quyền thường trực | JIT TTL/revoke/audit |
| Policy change không có tests | Silent privilege expansion | Mutation tests và staged rollout |

## 22. KPI đo chất lượng phân quyền

| KPI | Định nghĩa gợi ý | Ý nghĩa |
|---|---|---|
| **Authorization test coverage** | Critical subject-action-resource-context combinations được test / combinations thuộc scope | Khoảng trống policy |
| **Unauthorized access incidents** | Incident do truy cập vượt quyền theo kỳ | Tác động thực tế |
| **False allow rate** | Requests được allow nhưng review xác định phải deny / reviewed allow decisions | Rủi ro privilege |
| **False deny rate** | Requests bị deny nhưng review xác định phải allow / reviewed deny decisions | Friction |
| **Policy decision latency P95** | Thời gian evaluate policy | Developer experience |
| **Access request lead time** | Từ request tới grant/deny | Governance friction |
| **Revocation propagation time** | Từ revoke tới khi access thực sự bị chặn | Identity freshness |
| **Cross-tenant test pass rate** | Negative isolation scenarios pass / scenarios chạy | Tenant boundary |
| **Audit completeness** | Sensitive actions có đầy đủ audit fields / actions được kiểm tra | Traceability |
| **JIT expiry compliance** | Grants hết hạn đúng thời điểm / grants hết hạn | Temporary access control |
| **Policy drift age** | Thời gian drift tồn tại trước remediation | Configuration hygiene |
| **Privileged CI exposure** | Untrusted jobs có thể truy cập privileged credentials | Supply-chain risk |

### 22.1. Ví dụ revocation propagation time

Giả sử user bị remove khỏi team lúc 10:00. Token cũ hết hạn lúc 10:30, nhưng backend refresh relationship cache lúc 10:05 và từ thời điểm đó deny access. Revocation propagation time là 5 phút theo định nghĩa event-to-enforcement.

Đây là ví dụ giả định. Tổ chức cần đặt SLO phù hợp với risk; secret/production privileges thường cần freshness chặt hơn metadata read.

### 22.2. Coverage cần dựa trên risk

Đếm số policy files hoặc số test cases không phản ánh đủ coverage. Hãy lập inventory các critical combinations:
- Human vs machine principal.
- Team owner vs non-owner.
- Dev/staging/prod.
- Read/write/delete/approve/secret.
- Same tenant vs cross tenant.
- Current vs expired/revoked identity.
- Direct API vs UI vs async worker.

Đo coverage theo các boundary và risk scenarios này.

## 23. Runbook xử lý lỗi phân quyền

### 23.1. Developer bị deny ngoài dự kiến

1. Thu request ID, principal alias, action và resource reference.
2. Kiểm tra issuer/audience/expiry của identity.
3. Xác minh team membership và owner relationship hiện tại.
4. Kiểm tra environment/resource classification.
5. Tra policy version và decision reason.
6. Kiểm tra attribute cache freshness.
7. Xác minh PEP đã enforce đúng decision.
8. Nếu cần cấp quyền, dùng access request/JIT workflow có audit.

Không hướng dẫn user tự sửa owner/team claim trong request để vượt deny.

### 23.2. Phát hiện unauthorized allow

1. Dừng hoặc revoke credential/grant liên quan nếu cần.
2. Xác định actor, resource, action và thời gian.
3. Kiểm tra audit, decision logs và correlation chain.
4. Xác định nguồn privilege: role, relationship, stale cache, worker identity hay PEP bypass.
5. Giới hạn blast radius theo resource/tenant.
6. Sửa policy/enforcement và chạy negative regression tests.
7. Reconcile resource/secret đã bị truy cập.
8. Ghi incident, owner và follow-up control.

### 23.3. User bị remove khỏi team nhưng vẫn truy cập được

1. Xác minh directory change đã được commit.
2. Kiểm tra token claims và expiry.
3. Kiểm tra relationship sync/cache TTL.
4. Kiểm tra session refresh/revocation.
5. Kiểm tra API có dùng cached role khác không.
6. Thu hồi grant/session theo quy trình.
7. Test lại cả direct API và UI.
8. Đo revocation propagation time và sửa SLO nếu cần.

### 23.4. CI job truy cập được production secret

1. Disable/revoke identity hoặc secret grant liên quan.
2. Xác định workflow run, repository, branch và event source.
3. Kiểm tra secret access logs và artifact/log exposure.
4. Xác định job permission và trust condition.
5. Tách PR/test/release identities.
6. Chạy negative tests cho fork/untrusted branches.
7. Rotate credential nếu có khả năng bị lộ.
8. Thêm audit/alert và review các workflow cùng policy.

### 23.5. Policy engine unavailable

1. Xác định action đang bị ảnh hưởng.
2. Kiểm tra fail-open/fail-closed behavior theo policy.
3. Với sensitive actions, giữ deny/queue an toàn.
4. Không bypass PDP bằng client-supplied role.
5. Khôi phục policy service/attribute source.
6. Replay/re-evaluate queued requests theo semantics.
7. Xác minh không có operation chạy với decision stale.
8. Ghi outage và review decision cache.

## 24. Lộ trình triển khai authorization testing cho IDP

1. **Inventory:** lập danh sách principals, resources, actions, environments, tenants và trust boundaries.
2. **Permission model:** định nghĩa RBAC roles, ABAC attributes, ReBAC relationships và deny-by-default.
3. **Critical matrix:** chọn các hành động rủi ro cao như secret read, production deploy, resource delete và policy change.
4. **Identity fixtures:** tạo user/team/CI/workload/approver identities tổng hợp.
5. **Policy tests:** positive, negative, boundary, mutation và missing-attribute cases.
6. **Enforcement tests:** gọi API trực tiếp, UI, CLI và async worker.
7. **Object/tenant isolation:** test ID tampering, list/search, batch, cache và cross-tenant.
8. **Environment promotion:** kiểm tra dev/staging/prod gates và artifact provenance.
9. **Sensitive workflows:** approval, JIT, break-glass, secret lifecycle và revocation.
10. **Audit evidence:** xác minh allow/deny, actor, policy version và operation IDs.
11. **CI gates:** lint, decision tests, E2E authz, drift checks và staged rollout.
12. **Runtime governance:** dashboard false allow/deny, revocation latency, drift và privileged CI exposure.

### 24.1. MVP có ích

MVP có thể bắt đầu với một team và ba environment:
- Hai developer thuộc hai team khác nhau.
- Một team maintainer.
- Một production approver.
- Một CI build identity và một release identity.
- Một component mỗi team.
- Một secret reference mỗi environment.
- Permission matrix cho workspace create/read/delete và deployment request/approve.
- Positive/negative object-level tests.
- Test tenant/team boundary và direct API access.
- Audit assertion cho allow/deny.
- CI gate chạy policy fixtures trên mỗi PR.

Sau khi MVP ổn định, thêm workload identity, cache revocation, async worker, JIT, break-glass, multi-provider và drift detection.

## 25. Bài tập tình huống: kiểm thử phân quyền cho Commerce IDP

**Bối cảnh:** IDP phục vụ hai team Commerce và Payments. Mỗi team có service catalog component, workspace, PostgreSQL sandbox và secrets riêng. Environments gồm development, staging và production. Developer được tạo workspace trong team mình; staging deploy qua CI; production deploy cần approver độc lập. Workload identity được dùng để đọc secret. Platform orchestrator có quyền provision provider resources.

Hiện trạng:
- Portal ẩn action dựa trên role.
- API kiểm tra token hợp lệ nhưng chưa kiểm tra owner của từng component.
- `ownerTeam` được nhận từ request body.
- Team membership được cache trong 30 phút.
- CI dùng chung credential cho build và deploy.
- Approver có thể approve request do chính mình tạo.
- Secret broker kiểm tra quyền lúc tạo binding nhưng không kiểm tra khi fetch.
- Background worker thực thi queued operation mà không re-check approval expiry.
- Audit log chỉ ghi allow decisions.
- Không có test cross-tenant.

### Yêu cầu thực hành

1. **Principal inventory:** liệt kê developer, maintainer, approver, CI, orchestrator và workload identities.
2. **Resource model:** xác định tenant/team/project/component/workspace/secret/environment relationships.
3. **Permission matrix:** định nghĩa create/read/update/delete/deploy/approve/secret permissions.
4. **Policy design:** kết hợp RBAC, ABAC và ReBAC; chỉ rõ trusted attribute sources.
5. **Negative tests:** user Commerce đọc resource Payments; developer deploy production; requester tự approve; staging workload đọc production secret.
6. **Object-level tests:** thay component ID, workspace ID, operation ID và secret reference.
7. **Identity freshness:** revoke team membership và đo thời gian access bị chặn.
8. **CI separation:** tách build identity khỏi release identity; test fork/untrusted PR không đọc production secret.
9. **Async worker:** approval hết hạn hoặc user bị revoke trước execution.
10. **Confused deputy:** chứng minh orchestrator không provision ngoài authorized scope.
11. **Secret lifecycle:** kiểm tra fetch, rotation, revoke và log redaction.
12. **Audit:** assert allow, deny, approval, policy change và cleanup events.
13. **Environment promotion:** staging→production giữ nguyên artifact digest và required gates.
14. **CI gates:** chọn decision tests, object isolation, API enforcement và drift checks.
15. **KPI:** định nghĩa false allow, revocation propagation, audit completeness và privileged CI exposure.

### Gợi ý hướng giải

Trước tiên bỏ việc coi `ownerTeam` từ request body là trusted. API resolve component từ catalog, lấy owner relationship từ nguồn tin cậy và authorize principal trên resource đó. Portal có thể ẩn action, nhưng backend phải enforce mọi endpoint.

Tách build identity và release identity; fork/untrusted PR chỉ được chạy tests không có production secret. Approval phải gắn request hash/revision và requester không được tự approve. Worker cần kiểm tra approval expiry và authorization semantics trước side effect. Secret broker phải authorize tại thời điểm fetch, không chỉ lúc tạo binding.

Team membership cache cần freshness SLO. Khi revoke, test direct API và workload path để đo thời gian thực sự bị chặn. Orchestrator phải nhận authorization grant có scope rõ; không tự dùng admin privilege để thực hiện mọi ownerTeam do caller gửi. Audit cả allow/deny và sensitive operations. Negative test phải chứng minh không có resource/secret side effect khi request bị deny.

### Tiêu chí đánh giá

| Tiêu chí | Bài làm đạt khi |
|---|---|
| **Identity** | Human/machine principals được tách và xác minh |
| **Scope** | Team, component, resource và environment được resolve đáng tin |
| **Policy** | RBAC/ABAC/ReBAC có rule rõ và deny-by-default |
| **Enforcement** | API/worker/provider không bypass decision |
| **Isolation** | Không cross-team/tenant/resource access |
| **CI trust** | Untrusted jobs không có privileged credentials |
| **Approval** | Separation of duties và request revision được kiểm tra |
| **Secrets** | Fetch-time authorization, rotation và revoke đúng |
| **Revocation** | Freshness/propagation có test và SLO |
| **Audit** | Allow/deny và sensitive actions có evidence đầy đủ |

## 26. Câu hỏi tự kiểm tra

1. Authentication và authorization khác nhau như thế nào?
2. Một authorization decision cần subject, action, resource, scope và context ra sao?
3. Vì sao deny-by-default quan trọng?
4. RBAC, ABAC và ReBAC phù hợp với loại quan hệ nào?
5. Vì sao team membership claim có thể stale?
6. Làm thế nào phân biệt trusted claims với client-supplied attributes?
7. Object-level authorization ngăn IDOR ra sao?
8. Vì sao UI ẩn button không thay backend enforcement?
9. Environment là security boundary ở những khía cạnh nào?
10. Vì sao quyền development không tự động được kế thừa sang production?
11. Separation of duties ngăn loại rủi ro nào?
12. Approval cần gắn với request revision/hash vì sao?
13. JIT access cần TTL và revoke như thế nào?
14. Break-glass khác admin role thường trực ở đâu?
15. Làm thế nào kiểm tra secret metadata access khác secret value access?
16. Cache có thể gây cross-tenant leak như thế nào?
17. Background worker cần xử lý quyền bị revoke sau khi request được queue ra sao?
18. Confused deputy xảy ra khi orchestrator có quyền rộng như thế nào?
19. CI build identity và release identity nên khác nhau ở đâu?
20. Artifact digest cần được giữ nguyên qua promotion như thế nào?
21. Policy mutation testing phát hiện coverage yếu ra sao?
22. Làm thế nào kiểm tra PEP thực sự enforce PDP decision?
23. Audit event cần trường nào để điều tra unauthorized allow?
24. Revocation propagation time đo từ thời điểm nào tới thời điểm nào?
25. Authorization test coverage nên dựa trên những combinations nào?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **Authentication** | Xác minh danh tính principal |
| **Authorization** | Quyết định principal được làm gì trên resource nào |
| **Principal/Subject** | User, group, service hoặc workload đang yêu cầu hành động |
| **RBAC** | Kiểm soát truy cập dựa trên role |
| **ABAC** | Kiểm soát truy cập dựa trên attributes và context |
| **ReBAC** | Kiểm soát truy cập dựa trên relationships |
| **PDP** | Policy Decision Point, nơi đánh giá policy |
| **PEP** | Policy Enforcement Point, nơi thực thi decision |
| **PIP** | Policy Information Point, nơi cung cấp trusted attributes |
| **PAP** | Policy Administration Point, nơi quản lý policy |
| **IDOR** | Insecure Direct Object Reference, lỗi thiếu kiểm tra quyền trên object |
| **Tenant isolation** | Cô lập dữ liệu/resource giữa các tenant |
| **Least privilege** | Chỉ cấp quyền tối thiểu cần thiết |
| **Separation of duties** | Tách vai trò tạo yêu cầu và phê duyệt |
| **JIT access** | Quyền truy cập tạm thời theo nhu cầu |
| **Break-glass** | Quyền khẩn cấp có kiểm soát và audit |
| **Workload identity** | Danh tính của application/job khi truy cập tài nguyên |
| **Confused deputy** | Service có quyền rộng bị lợi dụng để thực hiện hành động ngoài quyền caller |
| **Policy drift** | Policy thực tế lệch khỏi policy được quản lý |
| **Revocation propagation time** | Thời gian từ revoke tới khi access thực sự bị chặn |
| **False allow** | Request được cho phép sai theo policy |
| **False deny** | Request bị từ chối sai theo policy |

## Kết luận

**Kiểm thử phân quyền giữa người dùng, đội ngũ và môi trường** xác minh rằng IDP chỉ cho phép đúng principal thực hiện đúng action trên đúng resource trong đúng scope và context. Authentication thành công không chứng minh quyền hợp lệ. RBAC, ABAC và ReBAC cần phối hợp với deny-by-default, object-level checks, tenant isolation, environment boundaries, least privilege và separation of duties.

Bộ kiểm thử phải đi qua API, UI, CLI, CI identity, workload identity và background workers; bao gồm positive, negative, boundary, revocation, cache, approval, secret và confused-deputy scenarios. Policy-as-code tests cần được kết hợp với enforcement tests, audit evidence, staged rollout và runtime drift monitoring. Trong **Internal Developer Platform**, theo dõi **false allow, revocation propagation time, cross-tenant isolation, audit completeness và privileged CI exposure** giúp platform team bảo vệ tài nguyên mà vẫn giữ self-service workflow rõ ràng và dễ sử dụng.

