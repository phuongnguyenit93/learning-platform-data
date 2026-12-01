# Tách quyền thay đổi môi trường sản xuất khỏi quyền chỉnh giao diện nền tảng

Một nhóm Developer Experience muốn đổi logo, menu điều hướng, trang chủ và nội dung hướng dẫn của Internal Developer Platform (IDP). Cùng lúc đó, đội vận hành cần quyền cập nhật image, cấu hình và traffic của <code>booking-api</code> trong production. Nếu portal chỉ có một vai trò chung tên <code>Platform Admin</code>, người chỉnh giao diện có thể vô tình hoặc cố ý nhận được quyền triển khai production; ngược lại, người vận hành production có thể được cấp quyền thay đổi nội dung/extension của portal mà họ không cần quản lý.

Đây là hai miền quyền khác nhau:

- **Quyền chỉnh giao diện nền tảng (portal UX administration):** thay đổi cách IDP hiển thị, điều hướng, nội dung trợ giúp, branding, catalog presentation hoặc những thành phần giao diện được phép cấu hình.
- **Quyền thay đổi môi trường sản xuất (production environment mutation):** thay đổi workload, artifact, runtime config, traffic, identity, network, secrets, data resources hoặc policy có hiệu lực trên production.

Hai nhóm quyền có thể thuộc cùng một tổ chức, thậm chí một số người có thể giữ cả hai vai trò theo quy trình, nhưng **không nên tự động kéo theo nhau**. Một người có quyền chỉnh giao diện không vì thế được deploy service; một người được deploy service cũng không mặc nhiên được sửa portal extension, thay nội dung hướng dẫn hoặc thay menu điều khiển.

Trong một **Internal Developer Platform**, việc phân tách này là nền tảng của least privilege và separation of duties. Portal là điểm vào thuận tiện, nhưng quyền thực tế phải được xác thực và cưỡng chế ở backend/authority thực thi. Ẩn nút, đổi menu hoặc thêm một màn hình không phải là cơ chế bảo mật.

Bài thuộc chương **Phân phối phần mềm** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Module hướng tới thiết kế IDP như **một sản phẩm nội bộ** giúp developer tự tạo service, cấp tài nguyên và triển khai qua các lộ trình chuẩn; kết hợp service catalog, template, self-service API, guardrail, vận hành nền tảng và đo trải nghiệm nhà phát triển. Bài này tập trung vào **tách quyền thay đổi production khỏi quyền chỉnh giao diện nền tảng**, từ mô hình vai trò, identity, API authorization đến quy trình thay đổi, audit và kiểm thử.

Các role, resource, API và policy <code>idp.example/v1</code> dưới đây là ví dụ kiến trúc minh họa, không phải cấu hình mặc định của một sản phẩm cụ thể.

> **Nguyên tắc:** Quyền thay đổi portal UX và quyền thay đổi production phải có **permission, identity, approval path, audit và enforcement boundary riêng**. Backend triển khai phải tự xác minh caller và target; không tin vào việc frontend đã ẩn nút hoặc đã hiển thị một cảnh báo.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt quyền cấu hình portal UX với quyền thay đổi production workload/environment.
2. Xác định tài sản, threat boundary và tác động bảo mật của từng miền.
3. Thiết kế role/permission theo action, resource, tenant, environment và scope.
4. Tách human identity, portal integration identity, CI identity và production execution identity.
5. Giải thích vì sao frontend visibility và menu authorization không thay thế backend authorization.
6. Thiết kế API audience/scope và server-side authorization cho portal configuration và production mutation.
7. Kiểm soát portal templates, forms, plugins, scripts, themes và content để tránh privilege escalation.
8. Áp dụng separation of duties cho UX publish, production approval và production execution.
9. Tích hợp GitOps/Deployment API mà không dùng một credential rộng cho mọi hành động.
10. Bảo vệ secrets, environment references, audit records và multi-tenant boundaries.
11. Thiết kế delegated administration, emergency access, revocation và periodic access review.
12. Kiểm thử các đường bypass qua direct API, stale session, service account và UI extension.
13. Đo chất lượng phân quyền, access friction và trải nghiệm tự phục vụ.

## 2. Hai miền quyền: thay đổi giao diện và thay đổi production

### 2.1. Portal UX là gì?

Portal UX gồm những cấu phần tác động đến cách người dùng tương tác với IDP:

- Logo, màu sắc, typography và theme trong design system được phép.
- Menu, navigation, landing page và nhóm nội dung.
- Thứ tự hiển thị service catalog và template.
- Mô tả, help text, link tài liệu và onboarding guidance.
- Form layout, labels, hints và validation messages.
- Dashboard layout, widget arrangement và saved views.
- Các feature flags chỉ ảnh hưởng cách hiển thị.
- Plugin/extension được platform cho phép và đã qua kiểm duyệt.
- Portal content version và release của giao diện.

Một số cấu hình UX có thể tác động gián tiếp tới quyết định người dùng, ví dụ ẩn cảnh báo hoặc thay label của nút. Vì vậy UX change cũng cần review phù hợp, nhưng **quyền chỉnh UX không cấp quyền thực thi action mà UX mô tả**.

### 2.2. Production environment mutation là gì?

Production mutation là thay đổi có hiệu lực lên workload hoặc hạ tầng production, ví dụ:

- Deploy, rollback, restart, scale hoặc thay image digest.
- Thay runtime configuration, environment variables hoặc feature flags có tác động production.
- Thay workload identity, IAM permissions hoặc service accounts.
- Thay network policy, ingress, firewall, DNS hoặc routing.
- Thay secret bindings, certificates hoặc credential references.
- Thay database schema, storage, queue, cache hoặc resource bindings.
- Thay autoscaling, quota, placement hoặc runtime policy.
- Thay production deployment source/desired state.
- Thay release policy hoặc admission controls có thể mở/đóng quyền deploy.

Một số thao tác nhìn giống config UX nhưng lại thay đổi hành vi runtime. Ví dụ feature flag có thể là UX setting trong một portal nội bộ, nhưng nếu nó điều khiển behavior của ứng dụng production thì đó là production mutation và cần permission tương ứng.

### 2.3. Những gì không nên bị gộp

| Hành động | Miền quyền chính | Có thể ảnh hưởng production? |
| --- | --- | --- |
| Đổi logo/brand colors | Portal UX | Không trực tiếp |
| Sắp xếp menu | Portal UX | Không trực tiếp |
| Sửa nội dung hướng dẫn | Portal content | Có thể ảnh hưởng hành vi người dùng, cần review |
| Sắp xếp service catalog cards | Portal presentation | Không trực tiếp |
| Thay form label/hint | Portal UX | Có thể gây nhầm thao tác, cần kiểm tra |
| Thêm plugin/script | Portal extension governance | Có thể ảnh hưởng bảo mật portal |
| Publish portal theme | Portal release | Không được mặc nhiên deploy service |
| Deploy image mới | Production delivery | Có |
| Thay production secret binding | Production configuration | Có |
| Thay IAM/network policy | Production security/config | Có |
| Approve production release | Release governance | Có quyền quyết định, không nhất thiết có quyền thực thi |
| Cập nhật GitOps desired state | Production desired state | Có |
| Chỉnh portal help link | Portal content | Không cấp production write |

### 2.4. Phạm vi cần làm rõ

Trong bài, “production” chỉ **môi trường chạy workload/hạ tầng của service**. Portal bản thân nó cũng có môi trường dev/staging/production và quy trình publish riêng. Người có quyền publish portal production vẫn không tự động có quyền thay đổi production workload của các service khác.

## 3. Threat model: một portal, nhiều đường tới quyền lực

IDP có thể hiển thị cả portal settings lẫn nút deploy. Nếu quyền không được phân tách, các đường escalation thường xuất hiện:

~~~mermaid
flowchart TD
    UX["Portal UX editor"] --> UI["Portal frontend"]
    DEV["Developer"] --> UI
    OPS["Production operator"] --> UI
    UI --> API["IDP backend API"]
    API --> CATALOG["Catalog / policy / authorization"]
    API --> GIT["GitOps or Deployment API"]
    GIT --> PROD["Production environment"]
    UX -->|"Improper shared credential"| GIT
    UI -->|"Frontend-only access check"| PROD
    EXT["Unreviewed plugin/script"] --> UI
    EXT -->|"Token or session abuse"| API
~~~

### 3.1. Các mối đe dọa điển hình

- **Role coupling:** role chỉnh theme vô tình có scope deploy production.
- **Frontend-only authorization:** UI ẩn nút nhưng API vẫn chấp nhận request.
- **Confused deputy:** portal dùng credential admin để thực hiện action theo input không đáng tin của user.
- **Shared service account:** một token vừa publish UX vừa deploy production.
- **Plugin escalation:** extension đọc session/token hoặc gọi API vượt scope.
- **Template escalation:** người sửa template thay target/environment hoặc thêm privileged field.
- **Misleading UX:** người chỉnh giao diện ẩn risk warnings hoặc làm nút nguy hiểm trông như thao tác thông thường.
- **Stale authorization:** quyền đã bị thu hồi nhưng session/token/cache vẫn cho phép action.
- **Cross-tenant access:** editor của tenant A sửa/đọc portal configuration hoặc production target của tenant B.
- **Audit gap:** không phân biệt ai sửa UX, ai yêu cầu deploy, ai approve và identity nào thực thi.

### 3.2. Tài sản cần bảo vệ

| Asset | Tác động khi bị lạm dụng |
| --- | --- |
| Portal configuration | Người dùng bị dẫn sai, nội dung/links bị thay |
| Portal session/token | Có thể gọi API dưới danh nghĩa user |
| Plugin/extension code | Có thể thực thi trong browser hoặc backend |
| Catalog bindings | Có thể định tuyến request tới target sai |
| Production workloads | Availability, integrity, data exposure |
| Secrets/identity | Credential compromise và privilege escalation |
| GitOps repository | Thay đổi desired production state |
| Deployment API | Thực thi production mutation |
| Policy/approval records | Bypass guardrail hoặc giả quyết định |
| Audit logs | Mất khả năng điều tra và quy trách nhiệm |

### 3.3. Trust boundaries

Tối thiểu cần phân biệt:

1. Browser/frontend và IDP backend.
2. Portal UX configuration service và production deployment service.
3. Human principal và machine/workload principal.
4. Tenant/team và target environment.
5. IDP integration và GitOps/Deployment API.
6. Production control plane và runtime data plane.
7. Content/template/extension authoring và code execution.

Một request đi qua portal không tự trở nên đáng tin vì nó xuất phát từ một giao diện nội bộ.

## 4. Least privilege: cấp quyền theo action và resource

Không dùng một role chung như <code>PlatformAdmin</code> cho tất cả. Bắt đầu từ action cụ thể, rồi xác định resource/scope cần thiết.

### 4.1. Permission namespace minh họa

~~~text
portal.ux.read
portal.ux.edit
portal.ux.publish
portal.content.edit
portal.catalog.presentation.edit
portal.extension.request
portal.extension.approve
portal.extension.publish

production.deployment.view
production.deployment.request
production.deployment.approve
production.deployment.execute
production.deployment.rollback
production.configuration.edit
production.iam.change
production.network.change
production.secret.bind
production.policy.change
production.audit.read
~~~

Permission naming phải ổn định, không gắn với label UI. Ví dụ đổi tên nút từ “Publish” thành “Apply” không được tự đổi permission semantics.

### 4.2. Action và scope phải đi cùng nhau

Một permission <code>production.deployment.execute</code> không nên mặc nhiên áp dụng mọi service, tenant và region. Có thể giới hạn:

- Component/service.
- Team/tenant.
- Environment class.
- Region/cluster/project.
- Action type.
- Change type.
- Resource criticality.
- Time window hoặc incident scope.

### 4.3. RBAC và ABAC phối hợp

- **RBAC:** user giữ role nào?
- **ABAC:** request nhắm tới resource nào, thuộc tenant nào, environment nào, criticality nào, change type nào?
- **Relationship/ownership checks:** user có quan hệ owner/member/approver với component không?
- **Policy constraints:** action có đáp ứng release policy, approval và change window không?

RBAC đơn lẻ thường quá rộng; ABAC đơn lẻ khó quản trị nếu không có role/permission catalog rõ.

## 5. Role model: UX administration và production operations độc lập

Một ma trận tham khảo:

| Role | Chỉnh portal UX | Publish portal | Request prod change | Approve prod | Execute prod |
| --- | --- | --- | --- | --- | --- |
| Portal viewer | Không | Không | Theo service role riêng | Không | Không |
| UX editor | Có | Không mặc định | Không mặc định | Không | Không |
| UX publisher | Review/publish UX | Có | Không mặc định | Không | Không |
| Catalog curator | Catalog metadata/presentation theo scope | Có thể publish catalog | Không mặc định | Không | Không |
| Service developer | Không mặc định | Không | Theo ownership và policy | Không mặc định | Qua approved workflow |
| Production approver | Không mặc định | Không | Có thể review request | Có | Không mặc định |
| Production operator | Không mặc định | Không | Có thể request | Theo policy | Có trong scope |
| Security policy owner | Policy domain riêng | Không mặc định | Có thể review | Security scope | Không mặc định |
| Platform IAM admin | Quản lý identity/role bindings | Không mặc định | Không | Không mặc định | Không mặc định |
| Break-glass responder | Không mặc định | Không | Emergency scope | Theo emergency policy | Tạm thời, giới hạn |

Các role có thể được kết hợp cho một số nhân sự theo governance, nhưng việc kết hợp phải **explicit**, có lý do, scope, thời hạn và audit. Không kế thừa production permissions chỉ vì user được thêm vào nhóm “portal maintainers”.

### 5.1. Tách role khỏi nhóm tổ chức

Một người thuộc team Platform không có nghĩa được mọi quyền platform. Nhóm tổ chức là một thuộc tính; permission là quyết định có scope. Tương tự, một người thuộc Developer Experience không mặc định chỉ có UX quyền nếu họ còn được giao trách nhiệm khác.

### 5.2. Không tạo wildcard role mặc định

Tránh role có quyền <code>*</code> hoặc <code>admin</code> trên mọi tenant/resource chỉ để giảm thao tác cấp quyền. Nếu cần super-admin break-glass, tách quy trình cấp tạm thời và ghi rõ mọi hành động.

### 5.3. Permission inheritance phải minh bạch

Nếu role <code>UXPublisher</code> kế thừa <code>UXEditor</code>, điều đó không có nghĩa nó kế thừa <code>ProductionOperator</code>. Role graph cần được review và test, tránh group nesting vô tình mở rộng production scope.

## 6. Identity separation: người dùng, portal và executor

Một thao tác deploy có thể đi qua nhiều principal:

~~~mermaid
sequenceDiagram
    actor User as Human user
    participant UI as Portal UI
    participant API as IDP backend
    participant AUTH as Authorization service
    participant CD as Deployment authority
    participant RUN as Production runtime
    User->>UI: Request production change
    UI->>API: Typed intent + user session
    API->>AUTH: Check user, action, component, target
    AUTH-->>API: Allowed / denied + scope
    API->>CD: Delegated request with correlation
    CD->>CD: Native authorization and admission
    CD->>RUN: Apply approved revision
    RUN-->>CD: Observed status
    CD-->>API: Operation and result
    API-->>UI: Status, audit refs, next actions
~~~

### 6.1. Human identity

Human principal xác định ai đang đăng nhập, thuộc team nào và có role nào. Dùng identity provider/SSO đã được tổ chức quản lý, MFA hoặc step-up authentication cho action nhạy cảm theo policy.

### 6.2. Portal service identity

Portal backend có thể cần đọc catalog hoặc tạo UX configuration revision. Các quyền này nên tách khỏi credential gọi production deployment API. Không nhúng admin token vào browser bundle hoặc client-side configuration.

### 6.3. Production execution identity

GitOps controller, CD agent hoặc deployment service dùng workload identity riêng để apply vào production. Identity này chỉ có quyền trên target/resource cần thiết. Nó không cần quyền chỉnh theme/menu của portal.

### 6.4. CI identity

CI build/publish artifact có quyền push vào registry theo scope, không mặc định có quyền deploy production. Nếu pipeline có deployment stage, stage đó phải dùng identity và policy riêng.

### 6.5. Không dùng một token “all-in-one”

Một token có quyền:
- Sửa portal theme.
- Đọc mọi catalog tenant.
- Push artifact.
- Deploy production.
- Sửa IAM/secrets.
- Thay policy.

là một điểm compromise có blast radius rất lớn. Chia identity theo nhiệm vụ và resource, với rotation/revocation độc lập.

## 7. Frontend authorization không phải security boundary

Frontend cần ẩn/disable action mà user không được phép để UX dễ hiểu. Nhưng mọi request vẫn phải được kiểm tra ở backend.

### 7.1. Ví dụ lỗi: chỉ ẩn nút

~~~typescript
// Pseudocode khong an toan
if (user.roles.includes("production-operator")) {
  showButton("Deploy production");
}

// Backend endpoint khong kiem tra permission
POST("/api/deploy", request);
~~~

Người dùng có thể gọi endpoint trực tiếp, sửa JavaScript hoặc replay request. Điều kiện hiển thị chỉ cải thiện UX; nó không cấp hoặc thu hồi quyền.

### 7.2. Backend authorization đúng

~~~typescript
// Pseudocode minh hoa
async function requestProductionDeployment(user, request) {
  const component = await catalog.resolveComponent(request.componentRef);
  const target = await catalog.resolveEnvironment(request.environmentRef);

  await authorization.require({
    principal: user.subject,
    action: "production.deployment.request",
    resource: component.id,
    tenant: component.tenant,
    environment: target.id
  });

  await policy.requireReleaseEligibility({
    artifactRef: request.artifactRef,
    targetEnvironment: target.id,
    configurationRevisionRef: request.configurationRevisionRef
  });

  return deploymentService.createOperation(request, user.subject);
}
~~~

Backend resolve resource canonical từ catalog và xác minh scope. Không tin <code>tenantId</code>, <code>owner</code>, <code>isProduction</code> do client gửi.

### 7.3. Kiểm tra ở từng API

- Read API: user được xem component/environment/logs đó không?
- UX write API: user được sửa portal configuration scope đó không?
- UX publish API: user có quyền publish version đó không?
- Deployment request API: user được request action/target đó không?
- Approval API: actor có role/SoD/subject scope phù hợp không?
- Execution API: backend identity được phép apply resource đó không?
- Audit API: user được đọc record chứa thông tin nhạy cảm đó không?

### 7.4. UI permission cache

Frontend có thể cache permission để dựng menu, nhưng backend vẫn kiểm tra mỗi request. Khi role bị thu hồi, token/session cần hết hiệu lực hoặc authorization check phải nhận biết revocation trong giới hạn đã công bố.

## 8. API audience và scope: không dùng chung access token tùy tiện

Một access token nên được cấp cho audience cụ thể và scopes phù hợp.

~~~text
Audience: idp-portal-config-api
Scopes:
  portal.ux.read
  portal.ux.edit
  portal.ux.publish

Audience: idp-deployment-api
Scopes:
  production.deployment.view
  production.deployment.request

Audience: release-approval-api
Scopes:
  production.deployment.approve

Audience: production-executor
Scopes:
  runtime.resource.apply:booking-api:production
~~~

Đây là mô hình minh họa; tên scope/audience phụ thuộc identity provider và API gateway.

### 8.1. Token audience

Token dành cho portal config API không nên được chấp nhận bởi deployment API. Deployment API kiểm tra issuer, audience, expiry, subject, scopes và claims theo contract.

### 8.2. Token exchange/delegation

Nếu portal backend thay mặt user gọi deployment API, cần cơ chế delegation có scope:
- Giữ lại actor gốc để audit.
- Hạn chế target/action cụ thể.
- Có thời hạn ngắn.
- Không cho portal backend tự nâng quyền user.
- Native backend vẫn kiểm tra quyền machine principal và user/delegation context theo mô hình được chọn.

### 8.3. Không nhét token vào portal configuration

Theme, JSON config, HTML snippets hoặc plugin manifest không được chứa bearer token/client secret. Những file này có thể được đọc bởi browser hoặc người có quyền chỉnh UX.

### 8.4. CSRF, XSS và session security

Portal config API và deployment API đều cần bảo vệ session/cookie, CSRF (khi dùng cookie auth), XSS, content sanitization và origin policy. XSS có thể thao tác phiên người dùng đang đăng nhập; vì thế quyền publish extension/script phải được quản trị nghiêm ngặt.

## 9. Quản trị UX: ai được sửa và ai được publish?

Không phải mọi chỉnh sửa UX đều có rủi ro như nhau.

| Loại UX change | Rủi ro | Kiểm soát gợi ý |
| --- | --- | --- |
| Logo/color/theme tokens | Thấp hơn | Preview, design review |
| Menu/navigation | Trung bình | Review link, access labels, rollback |
| Help text/onboarding | Trung bình | Content owner review, version history |
| Form labels/defaults | Có thể cao | Validate semantics, preview, usability/security review |
| Catalog presentation | Trung bình | Không thay ownership/target binding |
| Widget layout | Trung bình | Permission-aware data access |
| HTML/Markdown content | Tùy khả năng render | Sanitize, CSP, restricted components |
| Custom JavaScript | Cao | Tránh hoặc dùng extension sandbox/approval |
| Backend plugin/integration | Cao | Code review, signing, scopes, deployment pipeline |
| Permission labels/role mapping | Rất cao | IAM governance, independent approval |
| Action routing/API target | Rất cao | Platform/security review; backend binding validation |

### 9.1. UX editor và UX publisher

Có thể tách:
- UX editor tạo draft.
- UX reviewer kiểm tra semantics/accessibility/security.
- UX publisher phát hành version đã được duyệt.
- Portal runtime chỉ load signed/approved UX bundle.

Người publish UX không vì thế được publish application workload production.

### 9.2. Content có thể thay đổi hành vi

Một dòng “Bỏ qua kiểm tra” hoặc một link dẫn tới môi trường sai có thể khiến user thực hiện thao tác nguy hiểm. Content review cần xác minh labels, warnings, destructive action copy và environment context.

### 9.3. UX preview và release

Cần có preview environment, versioned draft, approval, staged rollout và rollback của portal UX. Portal UX production có release process riêng; không dùng deployment permissions của service production.

## 10. Templates và forms: không để người chỉnh giao diện đổi quyền backend

IDP template thường tạo repository, service metadata và deployment configuration. Một template editor có thể thay field/options và từ đó tác động target/resource nếu không có schema governance.

### 10.1. Tách presentation schema khỏi privileged fields

~~~yaml
apiVersion: idp.example/v1
kind: PortalFormDefinition
metadata:
  id: deploy-service-form-v3
spec:
  presentation:
    title: "Deploy service"
    description: "Chọn artifact đã được kiểm chứng và môi trường được cấp quyền."
    fields:
      - name: artifactRef
        label: "Artifact"
        widget: artifact-picker
      - name: environmentRef
        label: "Environment"
        widget: authorized-environment-picker
      - name: reason
        label: "Change reason"
        widget: text-area
  allowedActions:
    - production.deployment.request
  serverSchemaRef: schema:org-rental/deployment-intent-v4
status:
  phase: Published
~~~

Form định nghĩa giao diện và schema được phép; backend vẫn resolve và authorize refs. Không để form author tự thêm field <code>clusterAdminToken</code>, <code>rawKubeconfig</code> hoặc <code>skipPolicy=true</code>.

### 10.2. Defaults không phải authorization

Form có thể default environment=staging để tiện thao tác. Không dùng default hidden <code>production</code> hoặc tenant ID để tự cấp quyền. Backend kiểm tra target mỗi lần.

### 10.3. Template versioning

Một template mới có thể sinh cấu hình production khác trước. Cần:
- Version template.
- Schema validation.
- Security/policy checks.
- Preview diff.
- Owner/reviewer.
- Migration notes.
- Rollback/version pinning.
- Tests cho output generated.

### 10.4. Catalog curator không được đổi deployment binding tùy tiện

Sắp xếp service card là UX presentation; đổi component owner, GitOps repo, production target hoặc deployment backend là platform control-plane change, cần quyền governance riêng.

## 11. Plugins và extensions: giới hạn quyền thực thi

Extension có thể mở rộng portal, nhưng cũng có thể chạy code, truy cập dữ liệu và gọi API.

### 11.1. Phân loại extension

| Extension type | Khả năng | Mức kiểm soát |
| --- | --- | --- |
| Static content/widget schema | Hiển thị dữ liệu đã được cấp | Schema, data permission |
| Sandboxed frontend widget | Code trong browser sandbox | CSP, isolated origin, limited messaging |
| Trusted frontend module | Code trong portal origin | Review, signing, scopes, release controls |
| Backend integration | Gọi hệ thống nội bộ | Workload identity, API scopes, secret vault |
| Deployment action plugin | Trigger production changes | Native authorization, approval, audit, capability contract |

### 11.2. Không chạy arbitrary script từ UX editor

Nếu UX editor có thể paste JavaScript tùy ý vào portal production, một người chỉ có quyền chỉnh giao diện có thể đánh cắp session hoặc gọi API thay người dùng. Ưu tiên declarative widgets; nếu cần code extension, có pipeline review/signing/sandbox riêng.

### 11.3. Extension không tự cấp quyền cho user

Một plugin có quyền gọi API không có nghĩa người đang xem widget được phép thực hiện mọi action plugin hỗ trợ. Backend phải xác minh actor/target; extension manifest khai báo scopes tối thiểu và owner.

### 11.4. Extension release khác production application release

Publish một portal extension là thay đổi portal runtime. Deploy <code>booking-api</code> là thay đổi workload production. Hai pipelines, identities, approval và rollback scopes phải tách.

## 12. Production change: quy trình riêng, permission riêng

Một production mutation đi qua contract riêng:

~~~mermaid
flowchart TD
    USER["Authorized service owner / operator"] --> REQUEST["Typed production change request"]
    REQUEST --> AUTH["Backend authorization: actor + target + action"]
    AUTH --> POLICY["Artifact/config/environment policy"]
    POLICY --> APPROVAL{"Approval required?"}
    APPROVAL -->|"Yes"| APPROVER["Independent authorized approver"]
    APPROVAL -->|"No"| ADMIT["Native deployment admission"]
    APPROVER --> RECHECK["Revalidate scope and policy"]
    RECHECK --> ADMIT
    ADMIT --> EXEC["GitOps / Deployment API execution identity"]
    EXEC --> PROD["Production environment"]
    PROD --> OBS["Observed revision + health"]
    OBS --> AUDIT["Audit and operation record"]
~~~

### 12.1. Production action cần permission cụ thể

Không cấp một quyền chung <code>production.admin</code> nếu có thể tách:
- Deploy artifact.
- Rollback deployment.
- Change runtime config.
- Scale workload.
- Change network/ingress.
- Bind secret.
- Change IAM.
- Restore data.
- Modify release policy.

Một service owner có thể được request deploy, nhưng không được tự sửa IAM/secret policy.

### 12.2. Requester, approver và executor khác nhau

- **Requester:** gửi intent và reason.
- **Approver:** chấp nhận risk/change theo policy.
- **Executor:** machine identity thực thi qua CD/GitOps.
- **Observer:** source xác nhận trạng thái.
- **Auditor:** truy cập lịch sử theo scope.

Không cần một con người giữ tất cả quyền.

### 12.3. Production mutation không nên đi qua UX publish path

UX publish chỉ phát hành portal configuration/bundle. Production deploy chỉ đi qua release/deployment API hoặc GitOps authority. Nếu UI cho cấu hình button action, backend action binding vẫn phải trỏ tới typed capability đã được platform đăng ký và authorization server kiểm tra.

## 13. Authorization decision: actor + action + resource + context

Một quyết định quyền không nên chỉ hỏi user có role <code>Operator</code> không.

~~~text
ALLOW only if:
  principal is authenticated
  AND action is explicitly granted
  AND component belongs to an allowed tenant/scope
  AND target environment is authorized
  AND requested operation is permitted for this service class
  AND required policy/approval conditions are satisfied
  AND delegation/service identity is valid
  AND request context is current
~~~

### 13.1. Context có thể gồm

- Tenant/team/component ownership.
- Environment class và region.
- Service criticality/data classification.
- Action/change type.
- Artifact/config revision.
- Change window/incident context.
- User authentication strength/MFA.
- Device/session risk theo policy.
- Approval state và SoD.
- Backend binding/capability.

### 13.2. Không tin claims tự khai

Client không được tự gửi <code>isOwner=true</code>, <code>environmentClass=staging</code> hoặc <code>approvalGranted=true</code> để ảnh hưởng quyết định. Backend resolve metadata từ catalog/identity/policy authorities.

### 13.3. Deny by default

Nếu target không resolve được, tenant mapping mơ hồ, role hết hạn hoặc policy unavailable theo hard gate, không cấp quyền theo fallback. Trả reason có thể xử lý, không lộ dữ liệu nhạy cảm của tenant khác.

## 14. Ví dụ policy tách quyền UX và production

~~~yaml
apiVersion: idp.example/v1
kind: AuthorizationPolicy
metadata:
  name: portal-and-production-separation
spec:
  roles:
    PortalUXEditor:
      permissions:
        - portal.ux.read
        - portal.ux.edit
        - portal.content.edit
      denyByDefault:
        - production.deployment.execute
        - production.configuration.edit
        - production.iam.change
        - production.secret.bind
    PortalUXPublisher:
      permissions:
        - portal.ux.read
        - portal.ux.publish
      constraints:
        requireReviewedVersion: true
    ServiceDeveloper:
      permissions:
        - production.deployment.view
        - production.deployment.request
      constraints:
        requireComponentOwnership: true
        requireReleaseEligibility: true
    ProductionApprover:
      permissions:
        - production.deployment.approve
      constraints:
        requesterMustDiffer: true
        requireExactSubject: true
    ProductionOperator:
      permissions:
        - production.deployment.execute
        - production.deployment.rollback
      constraints:
        requireApprovedOperation: true
        environmentScope: assigned
  separationOfDuties:
    uxPublishDoesNotGrantProductionWrite: true
    productionExecuteDoesNotGrantUxPublish: true
~~~

Đây là policy sketch, không phải schema engine có thể chạy trực tiếp. Cần kiểm tra cả role inheritance, group mapping, API gateway và backend resource authorization.

### 14.1. Explicit deny và permission absence

Có thể dùng explicit deny để ngăn role UX nhận production mutation ngay cả khi một group khác vô tình cấp permission rộng. Nhưng policy engine phải có semantics rõ về precedence giữa allow/deny và cách xử lý role composition.

### 14.2. Tách role không đủ nếu machine identity dùng chung

Nếu UX publishing backend và production deployment adapter đều sử dụng cùng service account, separation ở user role có thể bị phá vỡ ở machine layer. Phải tách credentials và API audience như các phần sau.

## 15. GitOps/Deployment API: giữ authority production độc lập

### 15.1. GitOps

Nếu production desired state được quản lý bởi GitOps:
- UX editor không có write permission vào protected deployment repository.
- UX publisher chỉ publish portal UX artifact/config.
- Deployment request service tạo change qua identity được cấp scope cho đúng repo/path.
- Branch protection/CODEOWNERS/required checks giữ production governance.
- GitOps controller dùng runtime execution identity riêng.
- Direct cluster patch không trở thành đường thay thế.

### 15.2. Deployment API

Nếu production được quản lý qua deployment service:
- UX configuration API và deployment API có audience riêng.
- Portal backend không dùng UX token gọi deployment API.
- User delegation giữ actor gốc và scope.
- Deployment service kiểm tra authorization/policy/approval độc lập.
- Executor/agent có quyền apply đúng target.
- Status API chỉ trả dữ liệu theo visibility policy.

### 15.3. Hybrid

IDP có thể cung cấp cùng giao diện self-service cho nhiều backend, nhưng **mỗi component–environment có một deployment authority**. UX editor chỉ thay presentation; không tự thay binding từ staging sang production hoặc đổi backend authority.

## 16. Multi-tenant và delegated administration

Trong IDP phục vụ nhiều team, portal UX và production resources có thể có tenant scope khác nhau.

| Scope | Ví dụ quản trị | Giới hạn |
| --- | --- | --- |
| Global portal UX | Brand, navigation, shared docs | Không đồng nghĩa global production admin |
| Tenant portal UX | Tenant landing page/catalog presentation | Không đọc/sửa tenant khác |
| Team content | Help text/team catalog descriptions | Không đổi owner/binding nếu không có quyền |
| Component operations | Deploy component được sở hữu | Không tác động service ngoài scope |
| Environment operations | Staging/prod trong region được cấp | Không mặc nhiên mọi region |
| Global production policy | Baseline guardrails | Governance riêng, review cao |
| Tenant IAM | Team membership/role bindings trong tenant | Không tự cấp global role |

### 16.1. Delegated UX administration

Tenant admin có thể tùy biến landing page/catalog view của tenant. Họ không được:
- Đọc secret/config của tenant khác.
- Thay deployment target/backend binding.
- Thêm quyền production cho chính mình.
- Publish unreviewed executable extension vào global portal.
- Tắt warnings/policy controls do global governance yêu cầu.

### 16.2. Delegated production administration

Service owner có thể được cấp quyền request deploy hoặc manage rollout cho component của team. Quyền này không cho họ sửa global portal theme, global navigation hoặc extension registry.

### 16.3. Không dùng tenant ID từ browser làm ranh giới bảo mật

Backend phải resolve tenant theo principal/resource binding và xác minh access. Một URL chứa <code>/tenant-a/</code> hoặc dropdown chọn tenant không phải bằng chứng quyền.

## 17. Secrets và dữ liệu nhạy cảm trong portal

Portal UX editor có thể thấy config metadata; production operator có thể quản lý secret references; nhưng **không ai nên nhận plaintext secret nếu nhiệm vụ không yêu cầu**.

### 17.1. Secret references

UI có thể hiển thị:
- Secret logical name/ref.
- Owning team.
- Environment/namespace scope.
- Version/status/rotation metadata trong quyền.
- Link tới secret manager.

Không hiển thị secret value trong form, theme config, plugin props, audit hoặc browser storage.

### 17.2. Không dùng UX settings làm secret store

Các trường “API key”, “integration token” trong portal settings cần đi qua secret manager/backend credential vault. Không lưu vào JSON theme, CMS, frontend local storage hoặc repository public cho portal editor.

### 17.3. Masking không phải authorization

Ẩn secret value bằng <code>••••</code> ở UI không đủ nếu API vẫn trả plaintext cho browser. Backend không trả secret bytes tới principal không có quyền.

### 17.4. Audit và privacy

Log nên ghi secret reference và action metadata, không ghi giá trị. Hạn chế dữ liệu user/tenant trong portal analytics; áp dụng retention/access policy cho audit và diagnostics.

## 18. Portal configuration release và production workload release

Portal UX cũng cần release lifecycle riêng, ví dụ:

~~~mermaid
flowchart LR
    EDIT["UX draft"] --> REVIEW["Content / design / security review"]
    REVIEW --> BUILD["Build or package UX bundle"]
    BUILD --> PREVIEW["Portal preview/staging"]
    PREVIEW --> APPROVE["UX release approval"]
    APPROVE --> PUBLISH["Publish portal UX version"]
    PUBLISH --> OBS["Portal health/rollback"]
~~~

### 18.1. UX release không dùng production service deployment identity

Một UX publisher có thể phát hành theme/menu/content vào portal. Identity đó chỉ được ghi portal configuration store/bundle registry; không có quyền sửa <code>booking-api</code> production deployment.

### 18.2. Portal production environment vẫn cần guardrail

Nếu portal UX chạy trong production, publish UX có thể ảnh hưởng toàn bộ developer. Cần:
- Review và preview.
- Accessibility/security checks.
- Versioned releases.
- Canary/tenant rollout nếu phù hợp.
- Health/rollback.
- Audit và owner.

Điều này **không đồng nghĩa** người publish UX có quyền thay production workload.

### 18.3. Rollback UX riêng với rollback application

Portal UX rollback về theme v12 không tự rollback service artifact D1. Hai revision stores, operations và approval scopes khác nhau.

### 18.4. Không giấu control quan trọng

UX design phải giữ visibility của environment, risk warnings, approval state và destructive action confirmations. Content changes làm mờ hoặc che guardrail cần security review vì có thể tạo social-engineering risk.

## 19. Approval và separation of duties

Tùy mức rủi ro, có thể yêu cầu:

- UX editor khác UX publisher đối với thay đổi có script/action labels.
- UX publisher khác security reviewer đối với extension có code.
- Production requester khác production approver.
- Production approver không tự thay policy để hợp thức hóa request.
- IAM administrator không tự cấp role production cho chính mình mà không có review.
- Break-glass operator được hậu kiểm.

### 19.1. Không bắt hai người cho mọi thay đổi

Đổi logo trong draft có thể chỉ cần design review; thay script có session access hoặc permission mapping cần kiểm soát cao hơn. Deploy staging có thể self-service; production IAM/network change cần approval riêng. SoD nên dựa risk và blast radius.

### 19.2. Approval gắn với version/subject

UX approval gắn với portal config version/extension digest. Production approval gắn với application artifact/config/target/change. Không dùng một approval “portal release approved” để authorize workload deployment.

### 19.3. Revalidation

Nếu UX bundle thay sau review, cần review lại phần thay đổi. Nếu deployment digest/config/target đổi sau approval, cần re-evaluate. Không dùng stale approval trên payload khác.

## 20. Audit: phân biệt ai chỉnh UX và ai thay production

Một audit event nên có:
- Actor principal và role/scope tại thời điểm action.
- Action và resource ID.
- Tenant/component/environment.
- Before/after revision references hoặc diff hash.
- Approval/policy decision refs.
- Integration/execution identity.
- Native operation ID.
- Timestamp, request/correlation ID.
- Outcome và reason.
- Source IP/session/device context theo policy/privacy.

### 20.1. UX change audit

~~~json
{
  "eventType": "PortalUXPublished",
  "actor": "user:org-rental/ux-editor-4",
  "action": "portal.ux.publish",
  "resource": "portal-config:global/navigation-v18",
  "revision": "portal-ux-revision-18",
  "reviewRef": "ux-review:org-rental/review-18",
  "publishedAt": "2026-12-01T10:00:00Z",
  "requestId": "req-ux-18"
}
~~~

### 20.2. Production change audit

~~~json
{
  "eventType": "ProductionDeploymentDispatched",
  "actor": "user:org-rental/service-owner-2",
  "action": "production.deployment.request",
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "artifactDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "configurationRevisionRef": "config-revision:org-rental/booking-prod-19",
  "approvalRef": "approval:org-rental/change-42",
  "executionPrincipal": "workload:org-rental/prod-deployment-adapter",
  "nativeOperationRef": "deployment-operation:org-rental/op-42",
  "requestId": "req-deploy-42"
}
~~~

### 20.3. Audit tamper resistance

Người có quyền UX edit không được xóa audit production; production operator không được sửa history UX để che thay đổi. Audit store nên có write principals riêng, retention/integrity controls và read scope theo role.

### 20.4. Quyền đọc audit cũng nhạy cảm

Audit có thể chứa repo names, vulnerability findings, environment topology hoặc user identifiers. Cần phân quyền read/export và redaction; không mặc định mọi portal admin xem mọi production audit.

## 21. Revocation, access review và quyền tạm thời

Quyền thay đổi cần lifecycle:

1. Provision theo role/team/tenant đã xác minh.
2. Grant scope cụ thể và expiry nếu tạm thời.
3. Re-evaluate khi đổi team/owner/role.
4. Revoke khi user rời team hoặc nhiệm vụ kết thúc.
5. Invalidate sessions/tokens/cache theo policy.
6. Review quyền định kỳ.
7. Audit quyền được sử dụng và quyền không còn cần.

### 21.1. Access review theo domain

UX owners review portal editors/publishers/extensions. Production owners review deploy/approve/execute/rollback permissions. IAM governance review global roles và delegated admins. Không để một nhóm tự review toàn bộ quyền của chính mình.

### 21.2. Just-in-time access

Production operator có thể được cấp quyền tạm thời cho incident/change:
- Request có reason/incident.
- Approval đúng authority.
- Scope và thời hạn ngắn.
- Step-up authentication nếu cần.
- Auto-expiry/revocation.
- Audit toàn bộ action.

UX publishing quyền tạm thời cũng cần giới hạn scope/version, nhưng không được cấp production write kèm theo.

### 21.3. Stale session

Khi user mất role production nhưng còn browser session mở, backend phải kiểm tra permission theo token/session policy và có cơ chế revocation/short-lived credentials phù hợp. Frontend menu đã load trước đó không được giữ quyền thực thi.

## 22. Emergency access và break-glass

Break-glass không nên là một role thường trực được cấp cho mọi portal admin.

### 22.1. Điều kiện break-glass

- Incident/change reference bắt buộc.
- Actor xác thực mạnh.
- Target/action scope rõ.
- Thời hạn ngắn.
- Approver/incident commander theo policy.
- Credential/permission tạm thời.
- Audit immutable.
- Notification và hậu kiểm.
- Tự thu hồi sau expiry.

### 22.2. Không mở quyền chéo

Một UX outage không phải lý do tự động cấp production workload admin. Một production outage cũng không phải lý do cho phép người vận hành sửa plugin global không qua review. Nếu incident liên quan cả hai miền, tạo hai grants riêng với authority và audit riêng.

### 22.3. Khi identity provider gặp sự cố

Cần recovery plan cho authn/authz, nhưng không fallback sang một static admin token dùng chung trong portal config. Emergency identity phải được bảo vệ ngoài browser, có rotation, custody và audit phù hợp.

## 23. API design: tách endpoint, schema và permission domain

Một API surface minh họa:

~~~http
GET  /api/v1/portal/config
POST /api/v1/portal/config/drafts
POST /api/v1/portal/config/{revision}:publish
GET  /api/v1/portal/extensions
POST /api/v1/portal/extensions/{extensionId}:request-review

GET  /api/v1/components/{componentId}/deployments
POST /api/v1/deployment-requests
POST /api/v1/deployment-requests/{requestId}:approve
POST /api/v1/deployment-requests/{requestId}:dispatch

GET  /api/v1/audit/portal
GET  /api/v1/audit/production
~~~

### 23.1. API domains

- Portal config service chỉ ghi portal UX/content resources.
- Extension registry quản lý extension manifests/reviews/signatures.
- Catalog service quản lý ownership và bindings.
- Deployment API nhận typed production intent.
- Approval service quản lý authorized decisions.
- Audit service nhận trusted events.
- Identity/authorization service đánh giá principal/action/resource.

Có thể triển khai trong cùng một backend deployment, nhưng **permission boundaries và data contracts vẫn cần tách**.

### 23.2. Schema validation

Portal config endpoint không chấp nhận arbitrary deployment fields. Deployment endpoint không chấp nhận arbitrary HTML/JS. Nếu một object chứa cả UX và deployment metadata, cần field ownership và update API tách rõ.

### 23.3. Idempotency và concurrency

UX publish và production deploy đều cần version/ETag/idempotency, nhưng keys/operations tách domain. Retry publish không được tạo deployment; retry deploy không được publish portal config.

## 24. Portal button/action binding không phải capability grant

Một UX editor có thể thêm nút “Deploy production” vào dashboard. Điều đó chỉ tạo một control hiển thị. Backend phải:
- Xác minh action ID thuộc allowlist capability.
- Kiểm tra user permission.
- Resolve component/environment từ catalog.
- Xác minh release eligibility/approval.
- Gửi request qua production authority.
- Ghi actor, operation và outcome.

Không cho editor nhập URL arbitrary hoặc JavaScript fetch tới endpoint admin tùy ý. Button không phải token, role hay capability grant.

### 24.1. Typed action registry

~~~yaml
apiVersion: idp.example/v1
kind: PortalActionDefinition
metadata:
  id: request-production-deployment
spec:
  display:
    label: "Request production deployment"
    confirmation: "Yêu cầu triển khai artifact đã được kiểm chứng vào production?"
  capabilityRef: capability:org-rental/production-deployment-request
  inputSchemaRef: schema:org-rental/deployment-intent-v4
  authorizationPolicyRef: policy:org-rental/deployment-request-v5
  executionBackendRef: deployment-backend:org-rental/production
status:
  phase: Approved
~~~

Editor có thể chọn action đã được đăng ký và điều chỉnh presentation trong giới hạn. Họ không tự tạo backend capability mới hoặc nâng scope.

### 24.2. Confirmation không thay authorization

Một modal “Bạn chắc chắn?” không phải approval. Approval đến từ authority và policy. Confirmation giúp giảm thao tác nhầm; backend vẫn kiểm tra permission.

### 24.3. UI copy phải trung thực

Nút “Deploy now” có thể thực tế chỉ tạo request chờ approval. Label nên nói “Request deployment” hoặc hiển thị trạng thái pending. UX không được hứa một hành động mà user/backend không có quyền hoàn tất.

## 25. Quản trị thay đổi permission và policy

Thay đổi role mapping hoặc authorization policy có thể mở quyền production mà không cần deploy workload. Vì vậy đây là control-plane change có rủi ro cao.

### 25.1. Policy administration riêng

- Policy author tạo change.
- Reviewer độc lập đánh giá impact.
- Test suite chạy positive/negative fixtures.
- Security/IAM owner approve.
- Publish policy version qua controlled release.
- Observe deny/allow metrics.
- Có rollback policy version theo quy trình.
- Audit mọi grant/revoke và decision.

### 25.2. Không để UX publisher sửa role mapping

Một màn hình “Manage portal users” có thể hiển thị team membership, nhưng việc thay role <code>ProductionOperator</code> phải gọi IAM administration workflow riêng với quyền riêng. UX editor không được tự cấp role cho chính mình.

### 25.3. Policy rollback cần thận trọng

Rollback authorization policy về version cũ có thể mở lại quyền đã thu hồi. Không dùng quy trình portal theme rollback cho IAM policy. Cần diff, impact analysis, security approval và current identity review.

## 26. Quy trình onboarding một UX editor và một production operator

### 26.1. UX editor

1. Xác minh danh tính và team Developer Experience/tenant.
2. Cấp <code>portal.ux.read/edit</code> trong portal scope.
3. Cấp quyền sửa draft, không mặc định publish.
4. Dùng preview environment.
5. Yêu cầu review cho content/action labels/extensions theo risk.
6. Publish bằng UX publisher identity.
7. Theo dõi portal version/health và rollback nếu cần.
8. Review access định kỳ.

### 26.2. Production operator

1. Xác minh service ownership và operational responsibility.
2. Cấp quyền xem production status/logs trong scope.
3. Cấp quyền request deploy/rollback theo component/environment.
4. Approval production do role/authority riêng quyết định.
5. Execution qua GitOps/CD machine identity.
6. IAM/network/secret/data changes cần permission riêng.
7. Audit native operation và runtime outcome.
8. Thu hồi/expire quyền khi hết nhiệm vụ.

### 26.3. Không cấp quyền theo công việc tưởng tượng

Không cấp UX editor production access “phòng khi cần”; không cấp production operator UX publish “để họ sửa menu cho nhanh”. Nếu một người thực sự cần cả hai, ghi hai grants độc lập và đánh giá SoD.

## 27. Runbooks: khi hai miền quyền bị trộn

### 27.1. UX editor nhìn thấy nút production deploy

1. Xác định UI hiển thị do feature flag/role mapping hay action registry.
2. Kiểm tra backend có authorize request hay không.
3. Nếu UI hiển thị nhầm, sửa presentation; nếu backend quyền sai, revoke/fix IAM.
4. Kiểm tra audit xem action đã được gọi chưa.
5. Thêm test cho role UX editor và production endpoint.

### 27.2. UX editor gọi trực tiếp deployment API thành công

1. Xem token issuer/audience/scopes và principal.
2. Xác định shared credential, confused deputy hoặc authorization bug.
3. Revoke token/credential bị ảnh hưởng.
4. Chặn API tại backend, không chỉ ẩn nút.
5. Kiểm tra native deployment/audit để xác định blast radius.
6. Rotate credentials và review permission inheritance.
7. Thêm direct API negative test.

### 27.3. Production operator có thể publish arbitrary script

1. Xác định portal extension scope và script execution context.
2. Tạm ngăn publish extension có code nếu cần.
3. Kiểm tra CSP, sandbox, token exposure và audit.
4. Tách UX publisher role khỏi production operations.
5. Đưa extension qua review/signing pipeline.
6. Kiểm tra browser sessions và revoke compromised tokens nếu có.

### 27.4. Portal UX release làm ẩn risk warning

1. Xác định portal UX revision và diff.
2. Đánh giá hành động người dùng có thể đã thực hiện.
3. Rollback portal UX version hoặc phát hành correction.
4. Xác minh backend vẫn enforce policy.
5. Review approval/content process và test warning visibility.
6. Ghi incident nếu có production actions bị ảnh hưởng.

### 27.5. Người dùng mất role nhưng vẫn gọi được API

1. Xác minh group/role removal và token/session lifetime.
2. Query backend authorization decision.
3. Revoke session/token hoặc force re-auth theo policy.
4. Kiểm tra cache/role synchronization.
5. Đánh giá actions sau thời điểm thu hồi.
6. Thêm revocation latency test và audit.

## 28. Bộ kiểm thử authorization và separation of duties

| Test case | Kết quả mong đợi |
| --- | --- |
| UX editor sửa theme draft | Allow trong portal scope |
| UX editor publish khi không có publish role | Deny |
| UX editor gọi deployment API trực tiếp | Deny |
| UX editor sửa menu và target environment cùng payload | Chỉ UX fields được phép; target change bị reject |
| UX publisher publish portal bundle | Allow theo review/version |
| UX publisher deploy production workload | Deny nếu không có grant riêng |
| Production operator deploy service được giao | Request/execute theo policy |
| Production operator publish arbitrary portal script | Deny nếu không có UX extension grant |
| Production approver tự approve request của mình khi SoD cấm | Deny |
| UX role được thêm vào group có quyền wildcard | Explicit deny/role conflict được phát hiện |
| Token audience portal config dùng tại deployment API | Reject |
| Token hết hạn/revoked | Reject |
| Shared UX token gọi production endpoint | Reject |
| Browser client gửi <code>isProductionOperator=true</code> | Ignore/reject |
| Tenant A UX editor đọc tenant B config | Deny |
| Tenant A editor đổi deployment binding tenant B | Deny |
| Portal action dùng arbitrary URL | Reject |
| Portal action trỏ capability đã đăng ký | Backend vẫn authz actor/target |
| UX config chứa secret/token | Reject hoặc secret scanner block |
| Plugin cố đọc token/session | Sandbox/CSP/permission test fail |
| Template editor thêm privileged field | Schema validation reject |
| Catalog curator đổi owner/deployment backend | Governance permission required |
| UX warning bị ẩn bởi custom theme | Content/security regression test fail |
| Production API direct call bypass portal | Native backend authorization vẫn deny |
| GitOps bot credential dùng cho UX publish | Audience/scope reject |
| UX publisher credential dùng cho production executor | Audience/scope reject |
| Role bị thu hồi trong active session | Backend deny trong revocation SLA |
| Break-glass UX grant được dùng cho production | Deny; domain grants riêng |
| Break-glass production hết hạn | Permission revoked |
| Audit UX publish và production deploy | Actor/action/domain/native identity tách rõ |
| UI ẩn nút deploy | Không thay đổi backend authorization |
| Policy admin sửa production role mapping | Independent approval/audit required |

### 28.1. Property cần giữ

- **Permission separation:** UX permissions không ngầm cấp production mutation.
- **Backend enforcement:** direct API calls bị kiểm tra giống UI requests.
- **Identity isolation:** UX, CI, release, CD và runtime identities tách.
- **Audience isolation:** token dành cho API domain này không dùng ở domain khác.
- **Scope correctness:** tenant/component/environment/action được resolve server-side.
- **No confused deputy:** portal không dùng quyền rộng thay user trái policy.
- **Extension containment:** UX code không có quyền truy cập tùy ý.
- **SoD:** requester/approver/policy owner theo governance.
- **Revocation:** role/token bị thu hồi có hiệu lực theo SLA.
- **Audit fidelity:** phân biệt actor, integration principal và executor.
- **No UI-only security:** ẩn/hiện control không thay policy decision.

### 28.2. End-to-end test

Tạo hai principal riêng:
- <code>ux-editor-test</code> chỉ có portal UX edit/publish trong test scope.
- <code>prod-operator-test</code> chỉ có production deploy request/execute trong component/environment test.

Xác minh:
1. UX editor sửa/publish portal preview thành công.
2. UX editor gọi trực tiếp deployment API bị deny.
3. Production operator deploy qua approved workflow thành công.
4. Production operator không sửa được portal extension nếu không có grant.
5. Tokens có audience riêng.
6. Audit ghi đúng human actor và machine executor.
7. Revoke role có hiệu lực theo SLA.
8. Extension không thể truy cập secret/session ngoài contract.

## 29. Metrics và access governance

| Metric | Ý nghĩa | Cách sử dụng |
| --- | --- | --- |
| **Cross-domain permission incidents** | Số lần UX role chạm production hoặc ngược lại | Phát hiện role coupling |
| **Direct API authorization denials** | Request bị chặn ngoài UI | Kiểm tra backend enforcement |
| **Privilege escalation findings** | Role/group/plugin/template tạo quyền vượt scope | Ưu tiên sửa IAM |
| **Stale access duration** | Thời gian quyền bị thu hồi nhưng còn hiệu lực | Đo revocation |
| **Shared credential count** | Số credential dùng cho nhiều domain | Giảm blast radius |
| **Overprivileged account rate** | Tài khoản có quyền vượt nhiệm vụ | Access review |
| **Temporary grant expiry compliance** | Quyền tạm thời được thu hồi đúng hạn | JIT/break-glass governance |
| **UX publish lead time** | Draft tới portal release | DX workflow |
| **Production change approval time** | Request tới approved/denied | Governance throughput |
| **Authorization denial clarity** | Denial có reason/owner/next action | Self-service |
| **Extension review coverage** | % extension qua review/signing | Portal security |
| **Audit completeness** | % actions có actor/target/approval/native operation | Forensics |
| **Access review completion** | Role grants được owner review đúng kỳ | IAM governance |
| **Developer task completion time** | Từ portal tới hoàn thành thao tác hợp lệ | UX quality |
| **Support tickets caused by permissions** | Ticket do role/UX confusion | Cải thiện access model |

### 29.1. Không tối ưu bằng cách cấp quyền rộng

Giảm permission-denied bằng cách cấp mọi người <code>PlatformAdmin</code> có thể làm UX dễ hơn nhưng tăng blast radius. Theo dõi cả denial hợp lệ, denial sai do mapping và privilege incidents.

### 29.2. UX quality và production safety là hai mục tiêu song song

Portal có thể rất dễ dùng nhưng backend authorization yếu; hoặc an toàn nhưng user không hiểu vì sao bị chặn. Cần đo usability/clarity cùng authorization correctness.

### 29.3. Periodic access review

Review theo domain:
- UX editors/publishers/extensions.
- Production requesters/approvers/operators.
- IAM/policy administrators.
- Machine identities/service accounts.
- Emergency/JIT grants.

Mỗi grant cần owner, purpose, scope, last-used/expiry và review outcome.

## 30. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Một role Platform Admin cho tất cả | UX và production quyền trộn | Role theo domain/action |
| Ẩn nút là coi như bảo mật | Direct API bypass | Backend authorization |
| UX publisher dùng deployment token | Credential blast radius lớn | Separate audience/identity |
| Production operator dùng UX admin | Có thể thay UI/script ngoài nhiệm vụ | Permission độc lập |
| Portal backend có cluster-admin | Confused deputy và blast radius | Typed intent + scoped CD |
| User tự gửi tenant/environment | Cross-tenant/target spoofing | Resolve server-side |
| Shared token cho mọi integration | Khó revoke và audit | Per-purpose workload identity |
| Token trong theme/config | Lộ credential | Secret manager/server-side |
| Arbitrary JavaScript trong UX editor | XSS/session abuse | Declarative UI/sandbox/signing |
| Template editor thay privileged field | Privilege escalation | Schema allowlist/governance |
| Catalog curator đổi deployment binding | Định tuyến production sai | Control-plane permission riêng |
| Một approval cho UX và workload | Sai scope quyết định | Separate approval domains |
| Portal UI là policy engine duy nhất | API/native bypass | Backend and native enforcement |
| Group nesting cấp wildcard role | Quyền mở rộng bất ngờ | Role graph tests/review |
| Không có revocation SLA | Session cũ còn quyền | Short-lived token/revocation |
| UX warning bị ẩn tùy ý | Người dùng thao tác sai | Content/security review |
| Break-glass dùng chung | Quyền thường trực không kiểm soát | JIT scoped grants |
| Audit chỉ ghi user, không ghi executor | Không truy được machine action | Actor + execution principal |
| Global portal admin đọc mọi tenant | Cross-tenant data exposure | Scoped visibility |
| UX rollback dùng chung app rollback | Sửa nhầm domain | Separate release histories |
| API audience không kiểm tra | Token reuse cross-service | Strict issuer/audience/scope |
| Production policy admin kiêm UX editor mặc định | SoD khó audit | Explicit dual grants/review |
| Chỉ đo permission denial | Incentive cấp quyền quá rộng | Denial quality + safety metrics |

## 31. Bài thực hành: phân quyền cho IDP của Rental App

**Bối cảnh:** Rental App có IDP phục vụ nhiều product team. Team Developer Experience quản lý portal theme, navigation, catalog presentation và help content. Team Platform Delivery quản lý GitOps/CD integrations. Team Rentals sở hữu <code>booking-api</code> production. Security team quản lý policy/identity. Một incident commander có thể kích hoạt break-glass trong production incident.

### 31.1. Nhiệm vụ A — Xác định domain và role

1. Liệt kê portal UX resources và production resources cần bảo vệ.
2. Thiết kế role/permission cho UX editor, UX publisher, service developer, production approver, production operator và IAM admin.
3. Chỉ ra quyền nào cần scope tenant/team/component/environment.
4. Giải thích tại sao UX publisher không tự có production deploy.
5. Xác định trường hợp một người giữ hai role và cách audit.

### 31.2. Nhiệm vụ B — Identity và API

1. Thiết kế audience/scope cho portal config API và deployment API.
2. Tách human identity, IDP integration principal và CD execution identity.
3. Viết backend authorization check cho deploy production.
4. Nêu cách xử lý portal backend gọi thay user mà không nâng quyền.
5. Kiểm tra direct API call khi UI đã ẩn nút.
6. Định nghĩa revocation/session behavior.

### 31.3. Nhiệm vụ C — UX, template và extensions

1. Phân loại theme/menu/help text/form/plugin theo risk.
2. Thiết kế draft/review/publish workflow cho portal UX.
3. Ngăn template editor thêm privileged field.
4. Định nghĩa extension sandbox/signing/scopes.
5. Đánh giá rủi ro khi custom UI ẩn production warnings.
6. Tách portal UX release khỏi application workload release.

### 31.4. Nhiệm vụ D — Production governance và incident

1. Vẽ flow request → authz → policy → approval → CD execution.
2. Định nghĩa separation of duties cho requester/approver/operator.
3. Thiết kế break-glass chỉ cho production scope.
4. Viết audit event phân biệt actor và executor.
5. Chọn 10 authorization tests và 5 metrics.
6. Viết runbook khi UX editor gọi production API thành công.

### 31.5. Đáp án định hướng

**Role:** UX editor có <code>portal.ux.edit</code>, UX publisher có <code>portal.ux.publish</code> sau review. Service developer có quyền request deploy component thuộc ownership. Production approver duyệt exact artifact/config/target; production executor là machine identity. IAM admin quản lý grants theo quy trình riêng.

**Identity:** portal config API và deployment API dùng audience khác nhau. Portal backend không giữ shared admin token. Nếu gọi thay user, giữ actor gốc, giới hạn scope, và backend xác minh delegation cùng native policy.

**Extensions:** declarative widgets được ưu tiên; code extension phải sandbox, review, ký và khai báo scopes. Không cho UX editor paste arbitrary JavaScript hoặc thêm raw deployment URL.

**Enforcement:** backend resolve component/tenant/environment từ catalog, kiểm action và policy. GitOps/CD/admission giữ native guardrails. Ẩn nút không thay authorization.

**Recovery:** nếu phát hiện UX editor gọi được production API, revoke credential/role, xác định native operations, kiểm tra audit/blast radius, sửa backend authorization và thêm direct-call tests.

## 32. Câu hỏi tự kiểm tra

**Câu 1.** Người có quyền chỉnh theme portal có mặc nhiên được deploy production?  
**Đáp án:** Không. Hai permission domains độc lập.

**Câu 2.** Người được deploy production có mặc nhiên được publish portal plugin?  
**Đáp án:** Không. UX extension có lifecycle và risk riêng.

**Câu 3.** Ẩn nút Deploy production có ngăn gọi API trực tiếp?  
**Đáp án:** Không. Backend phải kiểm tra quyền.

**Câu 4.** Portal backend có thể dùng một admin token để thay mọi user?  
**Đáp án:** Không nên. Cần delegation có scope và backend authorization.

**Câu 5.** UX editor có thể thêm arbitrary JavaScript vào portal production?  
**Đáp án:** Không theo mặc định. Code extension cần sandbox/review/signing và scope.

**Câu 6.** Token cho portal config API có nên được chấp nhận bởi deployment API?  
**Đáp án:** Không. Audience và scopes phải tách.

**Câu 7.** Form default environment=production có cấp quyền production?  
**Đáp án:** Không. Backend vẫn authorize target.

**Câu 8.** Catalog curator có thể đổi deployment backend chỉ vì được sửa catalog presentation?  
**Đáp án:** Không. Binding là control-plane metadata với quyền riêng.

**Câu 9.** UX publisher và production operator có thể là cùng một người?  
**Đáp án:** Có thể nếu governance cấp hai grants độc lập, scope rõ và SoD được đáp ứng.

**Câu 10.** Một người tự approve production request của mình được không?  
**Đáp án:** Phụ thuộc policy, nhưng khi SoD yêu cầu độc lập thì phải bị từ chối.

**Câu 11.** Portal theme có thể lưu API token để tiện integration?  
**Đáp án:** Không. Secret phải nằm trong backend vault/secret manager.

**Câu 12.** Production execution identity có cần quyền chỉnh portal navigation?  
**Đáp án:** Không. Chỉ cần quyền apply vào target được giao.

**Câu 13.** CI publish identity có mặc nhiên được deploy production?  
**Đáp án:** Không. Publish và deploy là hai action khác nhau.

**Câu 14.** Một button action có thể tự tạo capability mới?  
**Đáp án:** Không. Nó chỉ gọi capability đã đăng ký và được backend authorize.

**Câu 15.** Confirmation modal thay được approval authority?  
**Đáp án:** Không. Confirmation chỉ giảm thao tác nhầm.

**Câu 16.** Tenant ID từ browser có đủ chứng minh caller thuộc tenant đó?  
**Đáp án:** Không. Backend phải resolve identity/resource relationship.

**Câu 17.** UX outage có thể tự cấp production break-glass?  
**Đáp án:** Không. Emergency grants theo domain riêng.

**Câu 18.** Revoke role có cần xử lý session/token đang hoạt động?  
**Đáp án:** Có. Phải có revocation semantics/SLA.

**Câu 19.** Audit chỉ cần ghi user action mà không cần machine executor?  
**Đáp án:** Không. Cần cả actor và execution principal.

**Câu 20.** Một portal release rollback có tự rollback service production không?  
**Đáp án:** Không. Hai release histories và authorities độc lập.

## 33. Checklist triển khai phân tách quyền

- [ ] UX configuration và production workload/environment được phân loại thành hai permission domains.
- [ ] Role/permission theo action, resource, tenant, component và environment.
- [ ] Không có wildcard Platform Admin mặc định.
- [ ] UX editor không ngầm có production write.
- [ ] Production operator không ngầm có UX extension/publish.
- [ ] Human, portal, CI, release, CD và runtime identities được tách.
- [ ] API audiences/scopes riêng cho portal config, deployment, approval và execution.
- [ ] Backend authorize mọi read/write/action; UI visibility chỉ hỗ trợ UX.
- [ ] Portal backend không dùng shared admin credential thay user.
- [ ] Component/tenant/environment được resolve server-side.
- [ ] Portal themes/forms/templates không chứa privileged deployment fields hoặc secrets.
- [ ] Extensions được phân loại, sandbox/review/signing và giới hạn scopes.
- [ ] UX publish có draft/preview/review/version/rollback.
- [ ] Production changes có typed intent, policy, approval và native admission.
- [ ] Requester/approver/executor tách theo SoD.
- [ ] GitOps/Deployment API giữ một writer và machine identity riêng.
- [ ] Secrets không xuất hiện trong browser bundle, theme, plugin props hoặc logs.
- [ ] Cross-tenant isolation được kiểm tra.
- [ ] Revocation, expiry, JIT và break-glass có lifecycle.
- [ ] Audit phân biệt actor, role, target, approval và executor.
- [ ] Policy/IAM changes có review và test riêng.
- [ ] Contract tests thử direct API, token audience, plugin/template escalation và stale session.
- [ ] Metrics đo privilege incidents, overprivilege, revocation và permission UX.
- [ ] STEP 4/readback không đồng nghĩa production IAM đã được triển khai hoặc QA học thuật.

## 34. Tổng kết

**Tách quyền thay đổi môi trường sản xuất khỏi quyền chỉnh giao diện nền tảng** là thiết kế hai miền quyền lực độc lập trong một sản phẩm nội bộ duy nhất. Portal UX editor cần đủ quyền để cải thiện branding, navigation, forms, catalog presentation và nội dung hướng dẫn; production operator cần quyền cụ thể để yêu cầu/thực thi thay đổi workload, configuration hoặc hạ tầng theo policy. Những vai trò này không tự kế thừa quyền của nhau.

Sự phân tách chỉ có hiệu lực khi được thực hiện xuyên suốt **human identity, portal backend, API audience/scope, authorization service, GitOps/Deployment API, machine execution identity và audit**. Frontend ẩn nút không bảo vệ backend; template không được tự cấp quyền; plugin không được đọc token tùy ý; portal backend không được dùng một admin credential để thay user; và production action phải được kiểm tra tại authority thực thi.

Khi service catalog xác định đúng ownership/binding, UX release có lifecycle riêng, production change có policy/approval riêng, secrets và identities được cô lập, quyền tạm thời được thu hồi đúng hạn và các đường bypass được kiểm thử, **Internal Developer Platform có thể vừa dễ tùy biến vừa giữ được ranh giới bảo mật**. Developer Experience có thể cải thiện giao diện liên tục mà không cần mở rộng quyền production; đội vận hành có thể phục hồi và triển khai service mà không cần sở hữu quyền chỉnh portal.
