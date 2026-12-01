# Thiết kế ủy quyền để tránh nền tảng dùng quyền cao thay người không được phép

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Bối cảnh:** Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua service catalog, template, self-service API và các golden paths. Nền tảng thường có quyền kỹ thuật mạnh trên cloud, Kubernetes, secret store và CI/CD; vì vậy phải giới hạn cách dùng quyền đó thay mặt cho yêu cầu đã được chứng minh và cho phép.

## 1. Bài toán: nền tảng có quyền cao nhưng người yêu cầu không có quyền tương ứng

Một developer thuộc team **billing** mở portal và yêu cầu tạo database cho `invoice-api/staging`. Developer chỉ có quyền yêu cầu capability database trong phạm vi service/team của mình. Họ không có quyền truy cập cloud account, không có quyền tạo IAM role và không được quản lý database của team khác.

Để hỗ trợ self-service, platform backend có worker sử dụng cloud role có khả năng tạo database, cấu hình backup, network và encryption. Worker nhận operation rồi gọi provider API. Đây là thiết kế bình thường: người dùng không cần giữ cloud credentials để làm công việc hạ tầng.

Rủi ro xuất hiện nếu nền tảng chỉ kiểm tra người dùng đã đăng nhập rồi dùng quyền cloud mạnh của mình để làm theo mọi request. Khi đó platform trở thành **deputy có đặc quyền**; một người có quyền thấp có thể khiến nó làm hành động mà người đó không được phép thực hiện.

Ví dụ attacker gửi request:

~~~http
POST /v1/provision
Authorization: Bearer <valid-platform-api-token>

{
  "serviceRef": "service://billing/invoice-api",
  "targetAccount": "finance-production",
  "providerRole": "organization-admin",
  "action": "create-and-grant-owner",
  "owner": "attacker-controlled-workload"
}
~~~

Nếu backend tin những field do client cung cấp, nó có thể sử dụng quyền của platform để vượt qua ranh giới mà user không thể tự vượt qua.

**Ủy quyền (delegation) an toàn** phải chứng minh ai cho phép ai, được làm hành động nào, trên tài nguyên nào, trong phạm vi và thời gian nào, theo điều kiện nào, và nền tảng được phép dùng quyền kỹ thuật của mình đến đâu.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích lỗi *confused deputy* và *ambient authority* trong nền tảng tự phục vụ.
2. Phân biệt impersonation, delegation, service identity và on-behalf-of access.
3. Thiết kế authority chain giữa requester, owner/approver, platform service, worker và provider identity.
4. Tạo delegation grant có subject, actor, action, resource, audience, purpose, constraints, TTL và provenance.
5. Bảo đảm quyền được ủy quyền không rộng hơn quyền mà grantor có thể cấp và policy cho phép.
6. Giới hạn delegation chain, chống replay, privilege amplification và confused-deputy calls.
7. Áp dụng OAuth token exchange/workload federation đúng mục đích, không chuyển tiếp token sai audience.
8. Kiểm tra thu hồi, rotation, audit và kiểm thử các đường khiến platform sử dụng quyền quá mức.

## 2. Confused deputy: nền tảng bị dùng làm công cụ vượt quyền

**Confused deputy** là tình huống một thành phần có đặc quyền hợp pháp bị caller có quyền thấp hơn dụ sử dụng đặc quyền đó cho mục đích mà caller không được phép. Deputy có thể xác thực caller thành công nhưng nhầm lẫn **quyền của chính nó** với **quyền mà caller được ủy quyền sử dụng**.

Trong IDP:

- Developer được phép tạo service trong namespace billing.
- Platform worker có quyền cloud tạo resource ở nhiều account.
- Requester gửi target ngoài scope hoặc thay đổi metadata.
- Worker dùng cloud credential của platform để thực hiện.
- Provider thấy role của platform và chấp nhận lệnh, dù requester không có quyền trên target.

Điểm nguy hiểm là cloud API có thể hoàn toàn đúng khi chấp nhận credential của worker. Lỗi nằm ở **quyết định ủy quyền trước khi credential được dùng**.

| Biến thể | Ví dụ | Hậu quả |
|---|---|---|
| **Target confusion** | User chọn account/resource ID tùy ý | Worker dùng quyền rộng tác động resource khác |
| **Identity confusion** | Body tự khai `requestedBy=admin` | Audit và policy gán sai chủ thể |
| **Scope confusion** | Quyền staging bị diễn giải thành quyền production | Leo thang theo environment |
| **Purpose confusion** | Credential backup được dùng để xóa resource | Sử dụng sai mục đích được cấp |
| **Tenant confusion** | Group/owner cùng tên ở tenant khác | Cross-tenant access |
| **Approval confusion** | Boolean `approved=true` bị coi là phê duyệt thật | Bỏ qua reviewer authority |
| **Delegation confusion** | Worker nhận delegation nhưng tự mở rộng scope | Privilege amplification |
| **Execution confusion** | Worker coi message queue là lệnh hợp lệ | Queue injection/replay |

AuthN chỉ chứng minh principal là ai theo trust source. Nó không tự cấp quyền dùng cloud role của platform. Một user hợp lệ có thể gửi yêu cầu sai scope; một CI workflow hợp lệ có thể chạy từ branch không được phép deploy production. **Caller hợp lệ vẫn có thể yêu cầu một hành động trái quyền.**

## 3. Ambient authority: quyền có sẵn trong môi trường dễ bị dùng nhầm

**Ambient authority** là quyền mà một thành phần có thể sử dụng chỉ vì nó đang chạy trong một môi trường hoặc có credential sẵn, không cần một grant cụ thể gắn với request hiện tại.

Ví dụ:

- Worker pod có cloud admin role gắn ở cấp namespace.
- Mọi job trong queue đều chạy dưới cùng service account.
- Terraform runner có quyền đọc mọi state file và assume mọi provider role.
- Internal API có thể gọi endpoint `/execute-anything` vì “chỉ service nội bộ mới truy cập”.
- Một plugin/template được quyền đọc toàn bộ secret store dù chỉ cần một secret reference.

Ambient authority làm cho code dễ viết, nhưng khó chứng minh **tại sao một operation cụ thể được phép**. Nếu bug khiến worker nhận sai target, quyền rộng đã có sẵn để thực hiện side effect.

### Giảm ambient authority

1. Không gắn global admin credential mặc định vào worker.
2. Worker chỉ claim capability/tenant mà identity của nó được phép xử lý.
3. Mỗi operation cần grant/decision riêng có target và action rõ.
4. Credential broker cấp quyền ngắn hạn khi preconditions đã đạt.
5. Không cho worker tự chọn provider account, role hoặc resource từ client input.
6. Tách quyền đọc state/secret khỏi quyền apply/destroy khi có thể.
7. Dùng account/project/namespace partition để giới hạn blast radius.
8. Giữ provider-side guardrails như một lớp phòng vệ bổ sung.

**Một service identity hợp lệ không phải giấy phép thực hiện mọi thao tác.** Nó chỉ là bằng chứng worker là thành phần nào; authorization vẫn cần đánh giá operation.

## 4. Mô hình các chủ thể: subject, actor, grantor và beneficiary

Một operation được ủy quyền thường có nhiều principal. Nếu chỉ lưu một trường `actor`, audit sẽ không thể giải thích đầy đủ trách nhiệm.

| Thuật ngữ | Ý nghĩa | Ví dụ IDP |
|---|---|---|
| **Subject** | Danh tính mà quyền truy cập hoặc hành động được xét thay mặt | Developer An hoặc CI workflow |
| **Actor** | Thành phần thực hiện request hiện tại | Platform API, worker hoặc broker |
| **Grantor** | Chủ thể có thẩm quyền cấp delegation | Service owner, resource owner hoặc policy authority |
| **Beneficiary** | Service/workload hoặc team nhận lợi ích từ thay đổi | invoice-api |
| **Requester** | Principal khởi tạo yêu cầu nghiệp vụ | user-73 |
| **Approver** | Người/authority phê duyệt operation nếu policy yêu cầu | Data owner |
| **Executor** | Worker thực sự thực thi | db-provisioner |
| **Provider principal** | Identity/role mà provider nhìn thấy | Cloud STS role session |
| **Runtime principal** | Identity của ứng dụng sau cấp phát | invoice-api/prod workload |

Trong request human, subject/requester có thể là user-73; actor ở API đầu tiên có thể là browser/BFF hoặc CLI; grantor có thể là service owner hoặc policy authority; executor là worker; provider principal là cloud role session; beneficiary/runtime principal là invoice-api.

Với CI, subject có thể là workload principal của pipeline; người tạo commit và người duyệt PR là metadata trách nhiệm liên quan, không tự động thay thế CI identity.

### Không gộp actor và subject

Nếu worker gọi cloud API, provider audit thấy worker role. Không nên ghi rằng user-73 trực tiếp gọi cloud nếu họ không giữ credential đó. Cũng không được bỏ user-73 khỏi audit và chỉ ghi worker. **Cần lưu cả actor và subject, cùng chuỗi delegation/operation nối chúng.**

## 5. Delegation khác impersonation và service identity

| Mô hình | Điều xảy ra | Rủi ro/điều kiện |
|---|---|---|
| **Impersonation** | Thành phần hành động như thể là user | Cần quyền impersonate rất hạn chế; audit phải ghi actor thật |
| **Delegation** | Một principal cho phép actor thực hiện hành động giới hạn thay mặt hoặc vì lợi ích của mình | Scope, purpose, duration và revocation phải rõ |
| **Service identity** | Thành phần chứng minh chính nó là một workload/service | Không tự đại diện cho quyền của user |
| **On-behalf-of (OBO)** | Service đổi token/nhận token downstream mang ngữ nghĩa delegation của user theo cơ chế được hỗ trợ | Audience/scope/subject/actor chain và consent phải đúng |
| **Workload federation** | Hệ thống đổi workload assertion thành credential của service/provider | Chứng minh workload, không tự chứng minh user đã ủy quyền operation |
| **Shared service account** | Nhiều workload dùng chung một principal/credential | Khó attribution, blast radius lớn, dễ ambient authority |

### Delegation không phải “giả làm user”

Trong mô hình delegation, worker vẫn là worker. Nó không cần giả rằng nó là developer, không dùng password của developer, không ghi log giả `user-73 executed cloud delete`. Nó thực hiện operation có bằng chứng rằng requester/owner/policy đã cho phép.

### Khi nào impersonation có thể xuất hiện?

Một số công cụ admin hoặc hệ thống legacy có chức năng impersonate để hỗ trợ. Đây là quyền đặc biệt, không phải cách mặc định để provision hạ tầng. Cần kiểm soát người được impersonate, phạm vi, thời hạn, thông báo/audit và ngăn tự nâng quyền. Nếu không có nhu cầu tương thích rõ, **ưu tiên delegation rõ ràng với actor riêng**.

## 6. Authority chain: từ quyền yêu cầu tới quyền kỹ thuật

Một authority chain tốt trả lời:

1. Ai là requester và nguồn xác thực nào chứng minh principal?
2. Requester có quyền đề nghị action trên service/resource không?
3. Owner hoặc approver nào có thẩm quyền cấp/duyệt phần quyền bổ sung?
4. Policy nào xác nhận action/capability hợp lệ?
5. Platform component nào được phép xử lý operation?
6. Credential broker cấp provider identity nào và giới hạn ra sao?
7. Resource/workload nào được hưởng quyền sau cấp phát?
8. Ai kiểm tra và lưu kết quả?

~~~mermaid
flowchart TD
    U["Requester principal"] --> A["API: AuthN + resource AuthZ"]
    A --> O["Trusted operation intent"]
    O --> P["Policy: action, target, constraints"]
    P --> R["Owner / approver authority when required"]
    R --> G["Constrained delegation grant"]
    G --> W["Authorized worker service identity"]
    W --> B["Credential broker / STS"]
    B --> C["Scoped provider principal"]
    C --> I["Cloud / Kubernetes / managed API"]
    I --> V["Observed resource conditions"]
    V --> K["Catalog / runtime access binding"]
    A --> L["Audit chain"]
    R --> L
    W --> L
    B --> L
    V --> L
~~~

Một số hệ thống gộp policy và approval, hoặc không cần approval cho low-risk actions. Nhưng **không được bỏ bước xác định authority** chỉ vì backend service có credential mạnh.

### Hai quyền cần phân biệt ở control plane

- **Quyền của requester:** được đề nghị tạo/sửa resource.
- **Quyền của platform actor:** được xử lý một operation cụ thể, theo capability và tenant mà platform được giao.

Một quyền nội bộ `worker.canProvisionDatabase` chỉ nói worker có thể xử lý loại công việc nào. Nó không nói request nào hợp lệ hoặc target nào được phép.

## 7. Delegation grant: một hợp đồng có phạm vi và điều kiện

Delegation nên được biểu diễn thành grant hoặc authorization record có thể kiểm chứng. Không cần phát token bearer cho mọi job; thường an toàn hơn khi lưu grant trong operation store và chỉ gửi reference.

### Các trường quan trọng

| Trường | Ý nghĩa |
|---|---|
| `grantId` | Định danh duy nhất, chống nhầm grant |
| `grantorRef` | Ai/authority nào có quyền cấp |
| `subjectRef` | Requester/subject mà operation dựa trên |
| `actorRef` | Worker/service được ủy quyền |
| `beneficiaryRef` | Service/workload được hưởng thay đổi |
| `actionSet` | Các hành động cụ thể được cho phép |
| `resourceScope` | Tenant, service, environment, resource |
| `audience` | API/provider/backend được phép nhận grant |
| `purpose` | Mục đích nghiệp vụ của delegation |
| `constraints` | Quota, data class, region, approval, plan digest |
| `notBefore` / `expiresAt` | Khoảng thời gian hiệu lực |
| `maxUses` / `operationRef` | Giới hạn replay/số lần sử dụng |
| `policyVersion` | Quy tắc đã đánh giá |
| `provenance` | Request, approval, identity evidence |
| `revocationRef` | Nguồn/trạng thái thu hồi |

### Mẫu delegation grant minh họa

~~~yaml
apiVersion: platform.example.org/v1
kind: DelegationGrant
metadata:
  grantId: grant://op-271/execution
spec:
  grantor:
    type: policy-authority
    ref: policy://platform/provisioning/v5
  subject:
    ref: user://org/u-73
  actor:
    ref: worker://platform/storage-provisioner
  beneficiary:
    ref: service://billing/invoice-api
  operationRef: operation://op-271
  audience:
    - credential-broker://cloud-staging
  actions:
    - storage.create
    - storage.configure-encryption
    - storage.block-public-access
  resourceScope:
    tenantRef: tenant://company
    environmentRef: environment://billing/invoice-api/staging
    capabilityRef: object-storage/private-standard
  constraints:
    planDigest: "sha256:illustrative-only"
    maxCost: "team-quota-policy"
    requirePrivateAccess: true
    allowPublicAccess: false
  purpose: provision-private-storage-for-invoice-api
  notBefore: "2026-12-01T08:10:00Z"
  expiresAt: "2026-12-01T08:25:00Z"
status:
  phase: Active
~~~

Đây là **contract minh họa**, không phải schema chuẩn của IAM provider. Grantor không nhất thiết là người dùng; quyền có thể xuất phát từ policy/owner authority đã được kiểm chứng. Quota/cost phải lấy từ policy có thẩm quyền, không từ số liệu requester tự điền.

### Grant không được tự phê duyệt chính nó

Một operation có thể có grant cho worker sau khi approval hoàn tất. Không cho requester tạo grant với phase Active hoặc tự ghi grantor là security admin. Trạng thái và evidence phải được sinh bởi trusted authorization/approval service.

## 8. Nguyên tắc attenuation: quyền được ủy quyền phải hẹp hơn, không rộng hơn

**Attenuation** là thu hẹp quyền qua mỗi bước ủy quyền. Nếu service owner cho phép worker tạo database staging trong một service, worker không thể từ đó cấp tiếp quyền tạo database production cho actor khác.

Một delegation grant an toàn nên đáp ứng các bất biến:

- Action được ủy quyền là tập con của quyền grantor được phép cấp.
- Resource scope không rộng hơn phạm vi grantor có thẩm quyền.
- Audience chỉ gồm downstream service/provider cần nhận quyền.
- TTL không vượt giới hạn policy hoặc authority của grantor.
- Purpose/constraints không bị bỏ khi chuyển tới actor tiếp theo.
- Không cho phép tự nâng privilege qua việc đổi role/target.
- Delegation không transitive mặc định; quyền cấp tiếp phải được cho phép rõ.
- Approval/plan digest không thể tái sử dụng cho operation khác.
- Grant bị thu hồi hoặc hết hạn thì không cấp thêm credential mới.

### Ví dụ thu hẹp quyền

~~~text
Initial authority:
  organization policy:
    platform may provision approved storage capabilities
    in company-owned accounts, subject to service ownership.

  service owner:
    permits storage provisioning for invoice-api/staging.

  platform policy:
    permits private-standard storage, quota <= team allowance.

  operation plan:
    create one bucket, encryption enabled, public access blocked.

  worker grant:
    storage.create + storage.configure-encryption
    for this operation and target scope only.

  provider role:
    only the cloud APIs and account scope required
    to execute the approved plan.
~~~

Nếu ở bất kỳ bước nào quyền được mở rộng thành `organization-admin` hoặc cho phép sửa IAM tùy ý, chain đã bị phá vỡ. **Worker không được tự cấp quyền rộng hơn cho chính nó** để hoàn thành request.

### Quyền kỹ thuật không luôn có thể thu hẹp tới từng object

Một số cloud provider chỉ hỗ trợ IAM ở cấp account/project hoặc loại resource. Khi đó, platform cần giảm phạm vi bằng account/project separation, namespace isolation, dedicated roles, provider organization policies, operation-specific adapters và kiểm tra target trong control plane. Không nên tuyên bố resource-level least privilege nếu backend không hỗ trợ.

## 9. Grantor có thẩm quyền cấp quyền nào?

Một lỗi khác là coi service owner có thể cấp bất cứ quyền gì cho bất cứ ai. **Grantor phải có quyền delegate đúng action và scope**, không chỉ có quyền sử dụng tài nguyên.

### Những câu hỏi trước khi cấp delegation

1. Grantor có quyền trên resource hoặc capability này không?
2. Policy có cho phép grantor delegate action này không?
3. Có cần data/security/platform owner đồng ý riêng không?
4. Quyền có bị ràng buộc bởi tenant, environment, data class hay region không?
5. Grantor có thể cấp quyền cho worker cụ thể này không?
6. Worker có được phép nhận loại delegation này không?
7. Có điều kiện non-transitive, TTL và revocation không?
8. Approval có độc lập với requester khi cần không?

Ví dụ: team billing sở hữu invoice-api có thể đề nghị tạo bucket trong account được phân bổ, nhưng không thể cấp cho mình quyền đọc secrets của toàn bộ tổ chức hoặc thay policy network global. Resource owner và platform security authority vẫn giữ ranh giới riêng.

### Grantor có thể là policy authority

Với thao tác low-risk, tổ chức có thể định nghĩa policy tự động cấp delegation khi requester có role phù hợp và guardrails đạt. Không cần một người duyệt mỗi lần. Trong trường hợp này, **policy engine là authority phát grant**, nhưng quyết định vẫn phải có provenance, version, scope và audit.

### Không nhầm quyền approve với quyền delegate

Approver có thể xác nhận một plan cụ thể, nhưng điều đó không tự làm họ có quyền cấp worker identity hoặc sửa cloud IAM. Grant phát hành sau approval phải dựa trên policy/credential broker đã được ủy quyền.

## 10. Constrained delegation: actor được làm gì thay mặt subject?

Một hệ thống cần tránh delegation quá rộng như `worker may act as any user`. Thay vào đó, dùng **constrained delegation** theo:

- Subject/requester.
- Actor/worker cụ thể hoặc loại workload được tin.
- Audience downstream.
- Action set.
- Target resource/tenant/environment.
- Purpose và operation ID.
- Plan digest hoặc request revision.
- Time window và số lần sử dụng.
- Điều kiện policy bổ sung.

| Actor | Subject | Delegation cho phép | Không cho phép |
|---|---|---|---|
| Storage provisioner | Billing requester | Tạo bucket private cho invoice-api/staging | Tạo public bucket cho tenant khác |
| DB provisioner | Service owner | Tạo DB theo capability và quota được duyệt | Đọc dữ liệu DB hoặc xóa DB khác |
| GitOps controller | CI workload principal | Apply approved app revision vào namespace được phép | Tự thay cluster IAM |
| Secret binding controller | Service workload | Cấp secret reference đã duyệt | In secret ra logs hoặc trả cho requester không có quyền |
| Recovery worker | Incident operator | Khôi phục state/resource trong incident scope | Bypass retention hoặc dùng global admin vô thời hạn |

### Không dùng một boolean

Một field `isDelegated=true` không cho biết subject là ai, actor nào được phép, target nào, action nào hay thời hạn. Delegation phải là một **authority relationship có thể kiểm chứng**, không phải nhãn trong payload.

## 11. OAuth token exchange, OBO và token forwarding

Một số hệ thống downstream cần biết **user nào là subject** đồng thời biết **service nào đang hành động**. OAuth có các pattern để truyền/đổi quyền, nhưng phải hiểu đúng semantics và audience.

### Forward token trực tiếp: thường sai

Giả sử browser có access token cho Platform API. Forward nguyên token đó sang cloud provider hoặc Secret API không tự hợp lệ. Token có thể sai audience, scope và token purpose; hơn nữa nó có thể bị lộ ở queue/logs hoặc tồn tại lâu hơn phiên mong muốn.

**Không chuyển tiếp token chỉ vì đã có sẵn.** Downstream API phải nhận token được phát cho đúng audience và scope.

### Token exchange

OAuth 2.0 Token Exchange (RFC 8693) định nghĩa cơ chế một client gửi subject token và có thể cả actor token để yêu cầu token mới từ authorization server. Kết quả và ý nghĩa delegation phụ thuộc policy, client registration và resource server; việc đổi token không tự chứng minh request nghiệp vụ đã được duyệt.

- **Subject token:** token đại diện subject theo trust của authorization server.
- **Actor token:** token xác định actor đang thực hiện exchange.
- **Audience/resource:** nơi token mới được sử dụng.
- **Scope:** quyền được cấp cho downstream resource.
- **Actor/subject claims:** thông tin giúp resource server hiểu ai là người được đại diện và service nào đang hành động, theo profile/implementation.

### OBO (On-Behalf-Of)

OBO là pattern được một số hệ sinh thái hỗ trợ để service gọi downstream API bằng quyền delegated của user. Không phải mọi IdP/provider đều triển khai cùng cách, và không phải workload provisioning nào cũng nên dùng OBO.

OBO phù hợp khi downstream thực sự cần áp quyền dữ liệu của user, ví dụ đọc tài liệu mà user được phép xem. Với IaC provisioning bất đồng bộ, thường phù hợp hơn khi **worker dùng service identity riêng + operation delegation record**, vì job có thể kéo dài, cần approval, provider IAM khác quyền người dùng và cần audit actor riêng.

### Nguyên tắc

1. Không forward ID token làm API bearer.
2. Không dùng access token có audience sai.
3. Không nhúng human refresh token vào job.
4. Nếu token exchange/OBO được dùng, giới hạn audience, scope, subject, actor và TTL.
5. Resource server phải validate token mới và authorization trên target.
6. Không coi token exchange là approval hoặc thay action policy.
7. Audit cả subject và actor; không giả rằng service là user.

## 12. Workload identity federation và cloud role assumption

Worker cần chứng minh **chính nó** với credential broker hoặc STS. Workload federation giúp đổi assertion từ trust domain như orchestrator/CI thành credential của provider mà không cần key dài hạn trong image.

~~~mermaid
sequenceDiagram
    participant W as Platform worker
    participant O as Operation store
    participant P as Authorization/policy
    participant B as Credential broker
    participant S as STS / identity provider
    participant C as Cloud API
    W->>O: Load and claim operation
    O-->>W: Trusted operation reference
    W->>P: Revalidate subject, actor, target, plan
    P-->>W: Delegation eligible
    W->>B: Request scoped execution grant
    B->>O: Verify operation, generation, approval
    B->>S: Exchange workload assertion / assume role
    S-->>B: Short-lived provider credential
    B-->>W: Credential or secure reference
    W->>C: Apply exact approved plan
    C-->>W: Result
    W->>O: Persist evidence and status
~~~

### Những claim/thuộc tính có thể dùng

- Issuer/audience của workload assertion.
- Subject/workload identity, namespace, service account, runner pool.
- Repository/project/ref/environment với CI.
- Operation ID/generation và capability do control plane xác minh.
- Tenant/account/region mapping được broker quản lý.
- TTL, allowed role và session attributes mà provider hỗ trợ.

**Một workload assertion chứng minh worker là worker nào**, không tự chứng minh requester có quyền. Broker cần kiểm tra cả workload trust lẫn operation delegation.

### Session tags/claims có giới hạn

Một số provider hỗ trợ session tags hoặc condition keys giúp ràng role session vào tenant/resource/action. Chỉ sử dụng thuộc tính provider thực sự kiểm chứng và có thể áp policy. Không giả định mọi provider đều hỗ trợ gắn operation ID thành IAM condition có hiệu lực. Nếu không, giữ enforcement ở broker/worker và giảm blast radius bằng account/project isolation.

## 13. Thiết kế credential broker: không cấp quyền chỉ dựa trên tên role

Credential broker là điểm cấp quyền backend. Nó cần biết **worker nào**, **operation nào**, **target nào**, **grant nào** và **quyền thực tế provider hỗ trợ**.

### Trách nhiệm

1. Xác thực workload identity của worker.
2. Xác định operation đang Eligible và được worker claim hợp lệ.
3. Đọc delegation grant và authorization evidence từ trusted store.
4. Kiểm tra target tenant/account/region/environment.
5. Kiểm tra exact action set, plan digest, approval và policy version.
6. Chọn provider role theo capability và environment từ cấu hình được kiểm soát.
7. Phát credential ngắn hạn hoặc secure credential reference.
8. Ghi audit issuance, expiry, target và executor.
9. Từ chối grant hết hạn, revoked, replay, sai audience hoặc sai worker.
10. Không cho client yêu cầu role ARN/account/secret tùy ý.

### Pseudocode

~~~text
issueCredential(worker, operationId, expectedGeneration):
    verifyWorkerIdentity(worker)

    op = operationStore.load(operationId)
    require(op.phase == "Eligible" or op.phase == "Claimed")
    require(op.generation == expectedGeneration)
    require(worker.canExecute(op.capability, op.tenantRef))

    grant = delegationStore.load(op.delegationGrantRef)
    require(grant.activeAndNotExpired())
    require(grant.actorRef == worker.identity)
    require(grant.subjectRef == op.requesterRef)
    require(grant.operationRef == op.id)
    require(grant.targetScope.contains(op.targetRef))
    require(grant.actions.covers(op.plan.actions))
    require(grant.audience.contains("cloud-staging-api"))
    require(grant.planDigest == op.plan.digest)

    require(policy.revalidate(op))
    return sts.exchangeForConfiguredRole(
        worker, serverConfiguredRoleFor(op.capability, op.environment),
        boundedSessionPolicy(grant)
    )
~~~

Pseudocode cần điều chỉnh theo backend và provider. Nếu provider không hỗ trợ session policy, broker phải chọn role/account boundary tương ứng và giữ control-plane enforcement. **Không truyền role/provider account từ request body**.

### Least privilege có thể kiểm chứng

Một role tên `invoice-api-provisioner` vẫn có thể quá rộng nếu có quyền `iam:PassRole` tùy ý hoặc `*:*` trên account. Review **effective permissions**, trust policy, permission boundaries, session duration và resource conditions, không chỉ tên role.

## 14. Ngăn delegation chain mở rộng qua nhiều service

Một request có thể đi qua portal, API, orchestrator, worker, credential broker và provider. Mỗi hop không được tự động tạo ra delegation rộng hơn.

### Nguyên tắc của chain

- Mỗi actor được xác thực độc lập với hop trước.
- Chain giữ nguyên subject/requester và operation reference.
- Mỗi bước chỉ thu hẹp actions, target, audience, time và constraints.
- Chỉ cho phép actor delegate tiếp khi policy nói rõ.
- Không để downstream service tự thay subject hoặc grantor.
- Giới hạn độ sâu chain, loại actor và service-to-service trust.
- Khi một grant bị revoke, child grants/credentials được xử lý theo semantics đã định.
- Không dùng token của hop trước như bằng chứng vô hạn cho hop sau.

~~~text
Initial authority:
  subject = user-73
  action  = resource.provision.request
  target  = invoice-api/staging

Policy grants:
  actor = platform-orchestrator
  action = operation.create-and-coordinate
  target = operation-271

Worker delegation:
  actor = storage-provisioner
  action = storage.create + configure-private
  target = invoice-api/staging/documents

Provider credential:
  role = configured-storage-staging-role
  scope = permitted account/actions for this capability
  ttl = short-lived
~~~

Nếu worker cố delegate tiếp `iam.admin` cho plugin, đó không phải attenuation và phải bị chặn. **Một chain dài không tự tăng tính hợp pháp**; mọi edge phải có grantor authority, policy và provenance.

## 15. Service ownership, resource ownership và quyền grant

Một service owner có thể được quyền đề nghị thay đổi resource của service, nhưng không nhất thiết là owner của mọi dependency mà service sử dụng.

Ví dụ:

- Team billing sở hữu `invoice-api`.
- Team data-platform sở hữu shared database.
- Invoice-api có binding read-only tới database.
- Developer billing muốn tăng database capacity.

Request có thể hợp lệ trên source service, nhưng target database cần authority riêng. Platform không được dùng quyền cloud của mình để bỏ qua data-platform owner.

| Hành động | Authority cần có |
|---|---|
| Tạo resource riêng cho service | Service owner/team entitlement + capability policy |
| Cấp runtime access tới shared DB | Source service permission + target data owner/policy |
| Xóa resource có dữ liệu | Resource/data owner + retention + approval policy |
| Chuyển owner service | Current owner authority + new owner acceptance |
| Thay network shared | Network/platform owner authority |
| Gán role cho team | IAM/policy authority, không chỉ service owner |
| Tạo provider credential | Credential broker policy, không phải requester |

### Không để catalog metadata tự cấp authority

Nếu repository có `owner: team-platform` và developer có thể merge PR sửa field đó, đây là input yêu cầu chuyển owner, không phải quyền owner mới đã có hiệu lực. Owner transfer cần xác minh người đề nghị, team nguồn/đích, acceptance và audit.

### Delegation của resource owner

Một data owner có thể cấp quyền consumer đọc schema cụ thể cho workload trong thời hạn. Grant đó không tự cấp quyền cho developer đọc secret hoặc cho worker xóa database. **Delegation phải diễn đạt chính xác loại quyền và beneficiary**.

## 16. Delegation cho shared services, plugins và template

IDP có thể mở rộng qua plugin, catalog processor, template engine, secret broker hoặc provider adapter. Một plugin nhận quyền đọc toàn bộ catalog hoặc secret store sẽ có thể bị lợi dụng vượt mục đích.

| Thành phần | Capability cần | Không nên cấp |
|---|---|---|
| Template renderer | Đọc template đã publish, tạo repo theo namespace được phép | Sửa global role definitions |
| Catalog synchronizer | Ghi metadata thuộc integration của nó | Đổi owner tùy ý hoặc cấp admin |
| Secret reference binder | Gắn reference theo approved service binding | Đọc mọi secret value |
| Network provisioner | Tạo rule theo capability/profile đã duyệt | Tùy ý mở ingress public |
| Database provisioner | Tạo DB/profile và backup theo scope | Query dữ liệu ứng dụng |
| Notification worker | Gửi trạng thái operation tới người có quyền nhận | Đọc raw plan/state/secret |
| Cost estimator | Đọc usage/price metadata cần thiết | Thay budget hoặc apply resource |
| Policy reporter | Đọc decision metadata trong scope | Override decision hoặc phát grant |

### Delegation theo capability, không theo nhãn “plugin tin cậy”

Một plugin có chữ ký và được cài đặt không có nghĩa nó được quyền đọc mọi dữ liệu. Platform cần khai báo capability, target scope, data access, network access và grantor. Quyền được cấp theo tác vụ, không theo nhãn `trustedPlugin=true`.

### Template không thể tự trao quyền

Template có thể yêu cầu capability `managed-database/private-standard` hoặc workload access profile. Nó không thể tự phát quyền admin cho service owner, chọn tùy ý cloud account hoặc cấp quyền truy cập shared resource nếu chưa qua authorization/owner policy.

## 17. Quyền thay mặt người dùng trên dữ liệu downstream

Không phải mọi tác vụ đều là cloud provisioning. Portal có thể cần gọi source control, artifact registry, documentation, ticketing hoặc secret store thay mặt user.

### Phân biệt nhu cầu

- **User-context access:** downstream phải áp dụng quyền của chính user. Ví dụ portal đọc repository mà user không có quyền truy cập.
- **Platform-service access:** downstream cần platform thực hiện công việc do platform sở hữu, như đồng bộ catalog hoặc gửi notification.
- **Delegated business operation:** user được phép yêu cầu platform thao tác trên resource mà platform quản lý, nhưng action vẫn cần scope/policy rõ.
- **Background execution:** job chạy độc lập với phiên user, có owner và authorization context được lưu.

Một trường hợp user-context có thể dùng OAuth OBO/token exchange nếu downstream hỗ trợ và user có quyền. Một background job provision resource thường cần **operation grant + worker identity**, không giữ refresh token của user trong queue.

| Nhu cầu | Mô hình phù hợp | Cần lưu ý |
|---|---|---|
| Xem repo theo quyền cá nhân | Delegated token/OBO được hỗ trợ | Token đúng audience, scope và consent |
| Tạo repo trong namespace team | Platform service identity + request delegation | Xác minh team/namespace ownership |
| Đồng bộ catalog | Dedicated service identity | Chỉ read/write catalog integration scope |
| Provision cloud resource | Worker identity + scoped provider grant | Exact operation, plan, target, TTL |
| Runtime app đọc secret | Workload identity + secret access binding | Không đưa raw secret vào portal |
| Gửi notification | Notification service identity | Chỉ nhận metadata cần gửi |

### Không dùng user refresh token làm credential background mặc định

Refresh token có vòng đời và semantics do IdP quy định; lưu nó vào operation store hoặc queue làm tăng nguy cơ lộ và khiến operation gắn chặt với tài khoản cá nhân. Nếu tác vụ cần quyền của user trong background, phải dùng flow được hỗ trợ, consent và revocation rõ ràng. Nếu tác vụ là trách nhiệm của platform, dùng service principal riêng với audit.

## 18. Thu hồi delegation: hủy quyền ở mọi lớp liên quan

Thu hồi grant ở authorization store không tự thu hồi mọi credential đã được phát hoặc side effect đã xảy ra.

### Những sự kiện có thể cần revoke

- Requester bị disable hoặc chuyển team.
- Service owner/resource owner thay đổi.
- Approver mất quyền hoặc approval bị rút.
- Operation bị cancel hoặc hết hạn.
- Policy đổi và không còn cho phép action.
- Worker/service identity bị compromise.
- Provider credential hoặc workload assertion bị lộ.
- Resource chuyển sang legal hold hoặc data classification mới.

### Revoke propagation

1. Đánh dấu delegation grant Revoked trong trusted store.
2. Không cấp thêm credential mới cho operation.
3. Chặn worker claim/continue ở checkpoint tiếp theo.
4. Thu hồi provider session/token nếu provider hỗ trợ.
5. Nếu không thu hồi tức thì được, để TTL ngắn và hạn chế scope.
6. Xử lý job đang apply theo recovery policy; không giả định side effect có thể rollback.
7. Revoke child grants nếu delegation chain cho phép và quan hệ phụ thuộc.
8. Audit thời điểm revoke, actor, lý do và operation bị ảnh hưởng.
9. Đối soát provider actual state để phát hiện hành động đã chạy trước khi revoke.

### Revoke không đồng nghĩa delete resource

Nếu user rời team, cần thu hồi quyền của họ và xem xét operation còn pending. Không tự động xóa database/service mà họ từng tạo. Ownership phải được chuyển cho team/owner mới theo quy trình.

### Quyết định cho operation đang chạy

- **Chưa claim:** mark canceled/rejected, không cấp credential.
- **Đã claim, chưa side effect:** dừng ở checkpoint và release lease.
- **Đang apply:** xử lý theo action/provider semantics; dừng an toàn nếu có thể, ghi partial state.
- **Đã apply, chưa verify:** observe/reconcile; không retry mù.
- **Đã hoàn tất:** giữ audit; thu hồi quyền tiếp theo, không sửa lịch sử.

## 19. Delegation TTL, replay và idempotency

Một grant không có thời hạn có thể tồn tại sau khi request, team hoặc resource đã thay đổi. Một grant bearer bị lộ có thể bị sử dụng lại ở audience khác nếu không ràng buộc.

### Ràng buộc thời gian và sử dụng

- `notBefore` và `expiresAt`.
- Operation ID/generation.
- Audience/backend cụ thể.
- Exact target/action set.
- Plan digest hoặc request revision.
- Worker identity/actor binding.
- Nonce hoặc replay control khi token/protocol cần.
- Max use/one-operation semantics nếu phù hợp.
- Revocation state và credential TTL.
- Clock skew policy cho token validation.

### Replay và duplicate

Queue thường giao at-least-once. Một operation có thể được nhận nhiều lần. Worker cần atomic claim/CAS, state transition guard và idempotency. **Grant còn hạn không có nghĩa job đã hoàn thành được chạy lại**; operation state và generation vẫn phải cho phép.

### Không dùng một grant cho nhiều resource

Một grant tạo bucket staging không được dùng để tạo thêm bucket khác, đổi account hoặc chuyển thành quyền delete. Nếu muốn cấp một lô resource, target set và actions phải được xác định/duyệt rõ trước, giới hạn số lượng và scope.

## 20. Kiểm tra pre-apply: grant còn hợp lệ trong bối cảnh hiện tại không?

Trước side effect, worker/broker cần kiểm tra lại **delegation và điều kiện nền**:

| Điều kiện | Câu hỏi |
|---|---|
| Subject | Requester hoặc delegated principal có còn phù hợp policy? |
| Grantor | Authority cấp grant còn hợp lệ, đúng scope không? |
| Actor | Worker hiện tại có phải actor được phép nhận grant? |
| Audience | Credential có dành cho backend đang gọi không? |
| Action | API calls thực tế có nằm trong allowed action set? |
| Target | ResourceRef/tenant/environment có đúng plan? |
| Purpose | Operation còn phục vụ mục đích được ủy quyền? |
| Approval | Approval đúng plan, approver và còn hiệu lực? |
| Plan | Digest, module/version và state generation có khớp? |
| Policy | Hard guardrails và exception còn hợp lệ? |
| Time | Grant, lease và provider credential chưa hết hạn? |
| Concurrency | Resource/state không có conflicting operation? |
| Revocation | Grant/worker/subject không bị revoke? |

### TOCTOU

~~~text
10:00 Requester có quyền trên invoice-api/staging.
10:02 Owner/policy cấp delegation grant G1 cho operation O1.
10:05 Service chuyển owner sang team khác.
10:08 Worker claim O1.
10:09 Pre-apply check phát hiện ownership/version thay đổi.
10:10 O1 bị Reauthorize/Blocked/Transferred theo policy.
~~~

**Không coi một grant đã phát lúc T0 là giấy phép không điều kiện tới T1.** Với action ít rủi ro có thể cho phép khoảng hiệu lực được định nghĩa; với deletion/production IAM cần revalidation chặt hơn. Policy phải chỉ rõ điều gì được kế thừa và điều gì cần approval lại.

## 21. Bảo vệ delegation khi qua queue và internal APIs

Queue message không phải credential và cũng không phải bằng chứng authorization. Nó chỉ là tín hiệu để worker tra một operation đã được lưu và bảo vệ.

### Message tối thiểu

~~~json
{
  "eventType": "OperationEligible",
  "operationId": "op-271",
  "generation": 3
}
~~~

Worker phải:

1. Xác thực service identity của producer/queue theo trust model.
2. Xác minh quyền claim operation.
3. Đọc trusted operation và delegation grant.
4. Kiểm tra state/generation, grantor/subject/actor/audience/target.
5. Atomic claim để tránh nhiều worker cùng thực hiện.
6. Revalidate trước apply.
7. Lấy credential qua broker, không dùng role từ message.
8. Ghi checkpoint, observed result và audit.

### Các field không bao giờ tin từ queue nếu chưa resolve/verify

- `requestedBy` hoặc `approvedBy`.
- `providerRole`, `accountId`, `targetResourceId`.
- `planDigest`, `policyVersion`.
- `tenantId` hoặc `ownerTeam`.
- `executeNow`, `skipApproval`, `forceDelete`.
- Credential, token, password hoặc raw state.

Nếu event chứa các field trên như hint, worker vẫn phải đối chiếu với trusted store. Tốt hơn là queue chỉ mang reference và version tối thiểu.

## 22. Audit: chứng minh nền tảng đã được ủy quyền thay ai

Provider logs thường ghi cloud role/worker principal. Điều đó không cho biết ai đã khởi tạo operation hoặc authority nào cho phép. Audit chain phải giữ **subject và actor** cùng grant/approval.

~~~text
authnEventRef
  -> subject/requester principalRef
  -> requestId + source + target + action
  -> requester authorization decision + policy version
  -> grantor authority + delegationGrantId
  -> approvalRef + approver principalRef
  -> operationId + generation + planDigest
  -> worker actorRef + claim lease
  -> credential issuance/sessionRef + provider role
  -> provider operation/resource IDs
  -> observed conditions + catalog state
  -> revocation/recovery events if any
~~~

### Những trường quan trọng

| Trường | Ý nghĩa |
|---|---|
| `subjectRef` | Quyền được xét cho ai? |
| `actorRef` | Thành phần nào thực hiện request/hop này? |
| `grantorRef` | Authority nào cấp delegation? |
| `beneficiaryRef` | Service/workload nào nhận lợi ích? |
| `delegationGrantRef` | Grant nào ràng buộc quyền? |
| `operationRef` | Job nào được xử lý? |
| `targetRef`/`actionSet` | Resource và hành động nào? |
| `approvalRef` | Ai duyệt plan nào? |
| `executorRef` | Worker/provider identity nào thi hành? |
| `credentialSessionRef` | Credential session nào được phát? |
| `observedOutcome` | Thực tế backend đã làm gì? |
| `revocationRef` | Grant bị thu hồi lúc nào/vì sao? |

**Không ghi raw bearer token, refresh token, secret, private key hoặc Terraform state** vào audit/queue. Dùng opaque references, correlation IDs, append-only/tamper-evident storage và quyền xem theo trách nhiệm.

### Không ghi sai actor

Không ghi mọi hành động là `user-73 deleted database` nếu thực tế worker role gọi provider. Cách diễn đạt chính xác hơn: `user-73 requested deletion; data owner approved plan P1; worker db-provisioner executed operation O1 using provider role R1`. Cách ghi này vừa giữ trách nhiệm con người vừa không che giấu quyền kỹ thuật.

## 23. Threat model cho delegation và quyền cao của platform

| Rủi ro | Kịch bản | Kiểm soát |
|---|---|---|
| **Confused deputy** | Worker admin dùng quyền của nó cho target requester không có quyền | Per-resource AuthZ, operation-bound delegation |
| **Ambient authority** | Pod có global cloud role không cần grant cụ thể | Remove standing privilege, brokered short-lived grant |
| **Grant forgery** | Client tự tạo `grantor=admin` | Trusted grant service, signature/store ACL |
| **Privilege amplification** | Worker delegate rộng hơn grant ban đầu | Attenuation invariants, non-transitive default |
| **Audience confusion** | Token platform API dùng ở cloud API | Token exchange đúng audience |
| **Subject/actor confusion** | Audit ghi worker như user | Separate subject/actor chain |
| **Owner spoofing** | Client sửa owner field | Verified catalog ownership transfer |
| **Approval forgery** | `approved=true` trong payload | Reviewer AuthN/AuthZ, plan-bound approval |
| **Target substitution** | Grant staging dùng cho production | Immutable target/tenant/environment |
| **Grant replay** | Delegation dùng lại cho operation khác | TTL, generation, audience, one-operation binding |
| **Cross-tenant delegation** | Grantor tenant A cấp cho actor/target tenant B | Tenant-aware grant policy |
| **Credential theft** | Long-lived key trong worker image | Federation, TTL, isolation, rotation |
| **Worker compromise** | Worker dùng service identity để đọc mọi state | Capability-scoped roles, sandbox, partition |
| **Revocation gap** | Grant revoke nhưng cloud token còn hiệu lực | Short TTL, provider revocation, checkpoint |
| **CI trust confusion** | Fork/branch không tin cậy lấy deploy role | Verify CI issuer, subject, repo/ref/environment |
| **OBO misuse** | Forward human token sai resource | Audience-specific exchange, consent, actor chain |
| **State backend abuse** | Worker đọc/sửa state team khác | Workspace ACL, backend role isolation |
| **Audit omission** | Provider event không nối được requester | Correlation chain và provider reconciliation |
| **Compensation abuse** | Worker xóa dữ liệu để rollback | Separate destructive policy and approval |

### Những bất biến cần chứng minh

- Không thể lấy provider credential nếu operation chưa Eligible và delegation không hợp lệ.
- Worker không thể mở rộng action/resource/audience/TTL so với grant.
- Một grant không thể được dùng để thay target sau approval.
- Một user không thể chọn worker/provider role tùy ý.
- Revocation ngăn cấp credential mới và được xử lý ở checkpoint.
- Runtime workload không kế thừa quyền provisioning.
- Cross-tenant request bị chặn ở API, broker và provider boundary phù hợp.

## 24. Kiểm thử: xác minh cả subject, actor, grant và side effect

Không chỉ test token hợp lệ. Cần chứng minh **quan hệ ủy quyền** đúng và không thể bị thay đổi giữa các bước.

### Ma trận API/delegation

| Case | Thử nghiệm | Kết quả |
|---|---|---|
| D01 | Requester thiếu role trên service | Deny; không tạo grant |
| D02 | Requester có quyền staging, đổi target thành prod | Deny hoặc yêu cầu policy/approval đúng |
| D03 | Client tự gửi `grantorRef=admin` | Bị bỏ qua/từ chối |
| D04 | Client tự gửi `approved=true` | Không tạo approval tin cậy |
| D05 | User đổi `providerRole` trong payload | Broker chỉ dùng mapping server-side |
| D06 | Subject token sai issuer/audience | Token validation reject |
| D07 | Delegation audience là API A, gọi API B | Resource server từ chối |
| D08 | Grant action không bao gồm delete | Delete bị chặn |
| D09 | Grant scope staging, target production | Deny |
| D10 | Grant đã hết hạn/revoke | Không cấp credential |
| D11 | Grantor không có quyền delegate action | Không phát grant |
| D12 | Worker không đúng actorRef | Broker/operation store từ chối |
| D13 | Worker yêu cầu action rộng hơn plan | Credential broker deny |
| D14 | Grant chain tự thêm child grant admin | Attenuation/non-transitive rule chặn |
| D15 | User chọn tenant/account khác | Cross-tenant deny |
| D16 | OBO token forwarded sai audience | Downstream deny |
| D17 | User chuyển team trước pre-apply | Reauthorize/transfer/block theo policy |
| D18 | Shared DB consumer xin quyền delete | Target owner policy deny |
| D19 | Resource có legal hold | Hard guardrail deny dù có role |
| D20 | Runtime workload xin provisioning permission | Deny; runtime role không có quyền đó |

### Ma trận worker/broker

| Case | Thử nghiệm | Kết quả |
|---|---|---|
| W01 | Worker identity không hợp lệ | Không claim, không credential |
| W02 | Worker sai capability | Không claim operation |
| W03 | Queue message chứa operation ID giả | Không tìm thấy trusted operation |
| W04 | Queue replay generation cũ | Không thực thi |
| W05 | Operation Cancelled/Rejected | Không claim/execute |
| W06 | Approval digest không khớp plan | Block/reapprove |
| W07 | Target/tenant bị đổi trong message | Bỏ payload, đọc trusted store, detect mismatch |
| W08 | Grant bị revoke sau claim | Chặn credential mới/pre-apply |
| W09 | Provider credential TTL hết giữa apply | Reconcile partial state |
| W10 | Credential broker outage | Không fallback global admin key |
| W11 | STS session có scope rộng hơn action set | Policy/role config test phát hiện |
| W12 | Hai worker claim cùng operation | Một atomic claim; idempotent handling |
| W13 | Worker crash sau provider create | Observe/reconcile trước retry |
| W14 | Runtime workload token dùng để gọi provisioner | Audience/role deny |
| W15 | Worker đọc state team khác | Backend ACL deny |
| W16 | Provider apply 202 nhưng condition chưa đạt | Không Ready trước verify |
| W17 | Audit event thiếu subject hoặc grant reference | Operation bị lỗi/quarantine theo policy |
| W18 | Break-glass grant hết hạn | Không cấp credential tiếp; alert/review |

### Test không side effect

Trong sandbox, instrument provider adapter và broker để kiểm tra:

- Không phát credential khi requester AuthZ fail.
- Không phát credential khi grant/approval sai target hoặc hết hạn.
- Không gọi provider nếu worker không claim được operation.
- Không có call vượt action/resource set.
- Không có delete khi policy retention unknown/deny.
- Duplicate/replay không tạo resource thứ hai.
- Audit lưu đủ subject/actor/grant/operation nhưng không chứa raw secrets.

Chỉ assert HTTP 403 là chưa đủ: nếu API đã enqueue trước khi deny hoặc worker đã gọi provider trước khi kiểm tra grant, hệ thống vẫn bị lỗi.

## 25. Lộ trình triển khai delegation trên IDP

### Giai đoạn A — Kiểm kê đặc quyền và đường thực thi

- Liệt kê human, CI, service, worker và runtime principals.
- Kiểm kê cloud roles, service accounts, Kubernetes RBAC, state backends, secrets và provider integrations.
- Tìm long-lived admin keys, shared service accounts và arbitrary execution endpoints.
- Xác định operation có side effect và resource scopes.
- Vẽ authority chain hiện tại, chỉ rõ nơi subject/actor/grant bị mất.

**Đầu ra:** Inventory quyền và threat model confused deputy.

### Giai đoạn B — Định nghĩa quyền sản phẩm và delegation contract

- Tách request, approve, execute và runtime permissions.
- Chuẩn hóa subject, actor, grantor, beneficiary và resourceRef.
- Định nghĩa delegation grant: action, scope, audience, purpose, TTL, constraints, revocation.
- Đặt default non-transitive và quy tắc attenuation.
- Tạo operation record bất biến, approval gắn exact plan.
- Bảo vệ trusted store và audit provenance.

**Đầu ra:** Authorization contract và test fixtures.

### Giai đoạn C — Worker identity và credential broker

- Xác thực worker bằng workload identity/federation.
- Chặn queue message giả/replay và claim sai tenant.
- Chuyển cloud role từ long-lived/global sang role/capability hẹp theo backend hỗ trợ.
- Broker kiểm tra operation/grant/policy trước khi phát credential.
- Pre-apply revalidation và idempotent execution.
- Giữ provider-side guardrails và state backend ACL.

**Đầu ra:** Worker chỉ thực hiện operation được ủy quyền.

### Giai đoạn D — Cutover và vận hành

- Chạy test trong sandbox, đối chiếu quyền hiệu lực và provider logs.
- Rollout theo capability/tenant/environment với monitoring.
- Revoke shared admin keys sau khi xác nhận đường thay thế.
- Diễn tập rotation, worker compromise, IdP outage và revocation gap.
- Rà soát delegation grants, service owners và executor roles định kỳ.
- Công bố runbook, SLO và hướng xin quyền cho developer.

**Đầu ra:** Delegation được vận hành và audit, không phụ thuộc vào shared ambient admin.

### Cutover cần giữ khả năng vận hành

Một số resource cũ có thể cần quyền đọc state hoặc cập nhật IAM hiện không còn trong role mới. Trước khi thu hồi role cũ, thử plan/apply/read/modify/backup/restore trong sandbox, kiểm tra state access và quy trình recovery. Không thu hồi global role một cách mù quáng làm mất khả năng quản lý resource, nhưng cũng không giữ quyền cũ vô hạn vì sợ migration.

## 26. Developer experience: giải thích ai đang làm gì thay mặt ai

Developer không cần thấy credential cloud hoặc grant nội bộ đầy đủ. Họ cần hiểu:

- Request được gửi dưới danh tính nào?
- Service/team nào là beneficiary/owner?
- Cần ai duyệt?
- Platform sẽ thực hiện loại hành động nào?
- Resource nào bị tác động?
- Khi nào operation bắt đầu/kết thúc?
- Vì sao request bị từ chối hoặc cần thêm authority?

### Ví dụ trạng thái trên portal

> **Provision private storage — invoice-api/staging**  
> Yêu cầu bởi: tài khoản tổ chức của bạn.  
> Phạm vi: bucket private cho invoice-api/staging.  
> Thực thi bởi: platform storage provisioner.  
> Điều kiện: quota team đạt, encryption và public access guardrails đã kiểm tra.  
> Trạng thái: Đang cấp phát.  
> Sau khi hoàn tất: invoice-api workload được gắn quyền ghi theo access profile đã duyệt.

Không hiển thị raw provider role ARN, token, secret, session claims của người khác hoặc chi tiết cross-tenant. Nhưng phải tránh thông báo mơ hồ khiến user nghĩ chính họ đang dùng cloud admin.

### Mã trạng thái gợi ý

| Mã | Giải thích cho developer |
|---|---|
| `REQUESTER_NOT_AUTHORIZED` | Bạn chưa có quyền yêu cầu thao tác trên service/resource này |
| `OWNER_APPROVAL_REQUIRED` | Cần owner hoặc reviewer có thẩm quyền duyệt |
| `DELEGATION_NOT_AVAILABLE` | Nền tảng chưa thể cấp quyền thực thi theo scope được yêu cầu |
| `WORKER_NOT_ELIGIBLE` | Operation đang chờ thành phần thực thi phù hợp |
| `CREDENTIAL_ISSUANCE_BLOCKED` | Không cấp được credential an toàn cho operation |
| `PLAN_OR_GRANT_STALE` | Kế hoạch hoặc quyền ủy quyền cần đánh giá lại |
| `POLICY_DENIED` | Thay đổi vi phạm điều kiện bảo vệ |
| `EXECUTION_UNKNOWN` | Kết quả backend chưa xác định; hệ thống đang đối soát |
| `VERIFICATION_PENDING` | Provider đã nhận thao tác nhưng resource chưa đủ điều kiện Ready |

Không tiết lộ thông tin của resource ngoài quyền xem; reason code hiển thị phải được lọc theo visibility.

## 27. Đo chất lượng delegation và blast radius

| Chỉ số | Ý nghĩa | Hướng xử lý |
|---|---|---|
| **Delegation issuance success/deny** | Tỷ lệ grant được phát đúng policy | Phân biệt lỗi cấu hình với từ chối đúng |
| **Grant scope width** | Số action/resource/account mà grant có thể tác động | Thu hẹp grants quá rộng |
| **Credential lifetime** | Thời gian provider credentials có hiệu lực | Giảm rủi ro lộ credential |
| **Ambient privilege inventory** | Số worker còn quyền thường trực/global | Chuyển sang brokered grant |
| **Privilege amplification attempts** | Yêu cầu mở rộng scope/action/tenant | Cải thiện detection/controls |
| **Cross-tenant delegation denied** | Các grant sai tenant bị chặn | Kiểm tra tenant mapping |
| **Revocation propagation latency** | Từ revoke tới lúc broker/worker từ chối | Cải thiện checkpoint và TTL |
| **Credential issuance latency p95** | Độ trễ broker/STS phát grant | Tối ưu federation mà không bỏ policy |
| **Worker execution attribution** | Operation có subject/actor/provider refs đầy đủ | Khắc phục audit gap |
| **Unattributed provider actions** | Cloud events không nối được operation | Điều tra out-of-band access |
| **Failed/partial execution recovery time** | Thời gian đối soát sau worker crash | Nâng checkpoint/idempotency |
| **Overprivileged role findings** | Effective provider permissions rộng hơn capability | Role redesign/account isolation |
| **Developer time to self-service** | Thời gian từ request hợp lệ tới resource Ready | Giảm ma sát hợp lệ |
| **Access/approval support tickets** | Ticket vì delegation/approval/identity | Cải thiện portal và policy docs |

### Không tối ưu issuance success bằng mọi giá

Credential broker từ chối một grant có thể là kết quả bảo mật đúng. Mục tiêu không phải 100% grant được phát; mục tiêu là **request hợp lệ được phục vụ nhanh, request trái quyền không gây side effect và mọi quyền kỹ thuật đều có lý do/truy vết**.

Đo theo capability, tenant, environment, worker pool, provider và risk tier. Không dùng một tỷ lệ tổng thể che giấu việc production đang dùng shared admin role.

## 28. Tình huống thực hành: worker có thể tạo database, nhưng ai cho phép?

Một IDP có:

- Developer Mai thuộc team billing, có role `resource.provision.request` trên invoice-api/staging.
- Service owner xác nhận billing sở hữu invoice-api.
- Team data-platform sở hữu database dùng chung.
- Platform worker `db-provisioner` có cloud role có khả năng tạo database trong một account.
- Credential broker phát provider session theo operation nếu đủ điều kiện.
- Workload `invoice-api/staging` cần quyền đọc/ghi database sau khi tạo.

Mai gửi request tạo một database mới. Sau đó, một API bug cho phép thêm trường `targetAccount=finance-prod`. Worker vẫn có service identity hợp lệ và credential cloud mạnh.

### Câu hỏi

1. AuthN của Mai chứng minh điều gì và không chứng minh điều gì?
2. Role `resource.provision.request` có quyền xóa/tạo database ở mọi account không?
3. Service owner có thể tự cấp quyền trên shared database của data-platform không?
4. Worker identity hợp lệ có đủ điều kiện để claim operation bất kỳ không?
5. Credential broker cần xác minh những thuộc tính nào trước khi cấp role?
6. Nếu request target account bị sửa sau khi approval, grant/plan có còn hợp lệ?
7. Vì sao token của Mai không nên nằm trong queue?
8. Nếu cần OBO tới downstream document API, điều kiện audience/subject/actor nào phải giữ?
9. Nếu Mai chuyển team trước khi apply, operation được xử lý ra sao theo policy?
10. Runtime workload có được dùng cloud role của db-provisioner không?
11. Audit cần ghi những principal nào và event nào?
12. Hãy thiết kế negative tests cho account injection, grant replay và cross-tenant worker.

### Hướng phân tích

**Mai:** SSO chứng minh danh tính người gửi, còn quyền chỉ cho phép request trong service/environment scope. Field account tùy ý không thể mở rộng scope.

**Service owner:** Có thể quản lý service theo policy, nhưng shared database thuộc data-platform cần target owner authorization/consent.

**Worker:** Workload authentication chỉ chứng minh worker là db-provisioner. Operation store, grant, tenant, capability, plan và state mới xác định worker được làm gì.

**Credential broker:** Dùng mapping server-side từ capability/environment sang provider role, xác minh grantor/subject/actor/audience/action/target/TTL/approval, rồi cấp credential ngắn hạn nếu backend hỗ trợ.

**Token:** Không đưa token human vào queue; worker dùng service identity và operation delegation. Nếu downstream cần user context, dùng token exchange/OBO được hỗ trợ và token đúng audience.

**Thay đổi quyền:** Revalidate theo policy trước apply; có thể cancel, transfer owner hoặc reapprove. Không dùng decision cũ vô hạn.

**Runtime:** invoice-api nhận access binding read/write đúng database/schema; không nhận provisioning role.

**Audit:** requestedBy=Mai; grantor/service-owner hoặc policy authority; approvedBy nếu cần; executedBy=db-provisioner; provider session; beneficiary invoice-api; observed resource/result.

## 29. Bài tập thiết kế: sửa pipeline dùng shared cloud admin

Một IDP cũ có cách triển khai:

~~~text
POST /platform/create-resource
    user = decodeJwt(request.header.Authorization).email
    if user.endsWith("@company.example"):
        queue.send(request.body)

worker:
    job = queue.receive()
    cloudAdminKey = readGlobalSecret("prod-cloud-admin")
    cloud.createResource(job.accountId, job.resourceType, job.parameters)
~~~

### Nhiệm vụ

1. Chỉ ra ít nhất sáu lỗ hổng/trust boundary thiếu: token validation, resource ownership, tenant/account selection, queue trust, admin credentials, policy, audit và plan.
2. Định nghĩa permission `resource.provision.request` theo service/environment, tách khỏi execute permission.
3. Thiết kế operation schema với immutable intent, plan digest, generation, approval refs và observed state.
4. Chuyển queue message thành operation reference; ngăn user publish job giả.
5. Thiết kế worker authentication và atomic claim theo tenant/capability.
6. Đề xuất cách cấp short-lived provider identity theo target/backend.
7. Nếu provider không hỗ trợ resource-level role, cần tách account/project hoặc phạm vi nào?
8. Thiết kế check ngay trước apply khi requester đã bị rút role.
9. Chỉ ra cách CI requester khác human requester.
10. Thiết kế audit fields lưu requester/approver/worker/cloud session mà không lưu token.
11. Xử lý worker crash sau create và duplicate queue message mà không tạo resource thứ hai.
12. Viết negative tests chứng minh đổi accountId/target hoặc `approved=true` không tạo side effect.

### Hướng giải

**API:** dùng thư viện xác minh access token đúng issuer, audience, signature và expiry; map stable principal; resolve service/environment/account từ inventory có provenance; kiểm tra role và action policy; lập plan; ghi operation đáng tin.

**Operation:** chứa targetRef và implementation do platform chọn, không dùng raw cloud account do client tùy ý truyền. Approval là event độc lập gắn digest/target/expiry, không phải boolean client.

**Queue/worker:** chỉ truyền operation ID/generation; worker nhận service identity, load operation, atomic claim, pre-apply revalidation và lấy scoped credential từ broker. Quyền cloud không được phát trực tiếp cho requester.

**Sau apply:** observe provider, cập nhật inventory/catalog và audit. Nếu outcome không rõ, đánh dấu RecoveryRequired và reconcile trước khi retry.

**Kiểm thử:** dùng fake provider hoặc sandbox, assert caller không hợp lệ không tạo eligible operation và provider không nhận lệnh. Đặc biệt kiểm thử user team A cố chọn account/target team B, replay event bị hủy và worker dùng expired/wrong-tenant identity.

## 30. Checklist nghiệm thu thiết kế delegation an toàn

- [ ] Subject/requester, actor, grantor, approver, executor, provider principal và beneficiary được phân biệt.
- [ ] Authentication của caller không tự tạo quyền dùng platform/cloud credentials.
- [ ] Delegation grant có action set, target scope, audience, purpose, constraints, TTL, provenance và revocation.
- [ ] Grantor có authority delegate đúng action/scope; không suy từ quyền xem hoặc service ownership chung.
- [ ] Quyền ủy quyền được attenuate qua từng hop, không mở rộng action/resource/audience/TTL.
- [ ] Delegation không transitive mặc định; delegation chain có depth/type controls.
- [ ] Operation ID là reference, không phải bearer capability.
- [ ] API kiểm tra principal/resource/action/tenant/environment trước khi tạo operation.
- [ ] Worker có workload identity riêng và entitlement claim operation theo capability/tenant.
- [ ] Credential broker xác minh operation/grant/plan/approval trước khi cấp provider credential.
- [ ] Không dùng global/shared admin key hoặc ambient authority làm mặc định.
- [ ] Provider role được review theo effective permissions, trust policy, session duration và resource conditions.
- [ ] Giới hạn provider không hỗ trợ resource-level scope được bù bằng account/project/namespace isolation.
- [ ] Human access token không được forward sai audience hoặc lưu trong queue/job.
- [ ] OBO/token exchange chỉ dùng khi downstream cần user-context và có flow/consent đúng.
- [ ] CI/GitOps workload identity tách khỏi human identity, xác minh issuer/repo/ref/environment.
- [ ] Runtime workload identity chỉ nhận data access binding, không provisioning privileges.
- [ ] Shared resource owner/consumer được phân biệt; target owner authority được kiểm tra.
- [ ] Approval gắn exact plan digest/target/policy/approver, không phải boolean client.
- [ ] Pre-apply kiểm tra grant, actor, subject, target, policy, approval, state và expiry.
- [ ] Revocation ngăn cấp credential mới, xử lý credential đã phát và job đang chạy.
- [ ] Retry/replay/duplicate không dùng lại grant cho operation/target khác.
- [ ] Audit nối subject, actor, grantor, beneficiary, approver, worker, provider session và observed result.
- [ ] Logs/queue/audit không chứa raw tokens, private keys, passwords hoặc full IaC state.
- [ ] Có threat model confused deputy, ambient authority, privilege amplification và cross-tenant.
- [ ] Test bao gồm grant forgery, scope widening, audience confusion, queue injection, replay và revoke.
- [ ] Test xác minh không có provider side effect khi delegation invalid.
- [ ] Có runbook worker compromise, credential rotation, revocation gap, partial failure và break-glass.
- [ ] Metrics theo dõi grant width, credential TTL, overprivileged roles, attribution và developer DX.

### Kết luận

**Thiết kế ủy quyền để tránh nền tảng dùng quyền cao thay người không được phép** là bài toán kiểm soát authority giữa nhiều chủ thể, không chỉ là phát một service token cho worker. Người dùng có quyền yêu cầu không tự có quyền cloud; worker có credential mạnh không tự có quyền quyết định request; approver không tự có quyền thực thi; workload nhận resource không được thừa kế quyền provisioning.

Một IDP an toàn cần **authority chain có thể kiểm chứng, delegation grant giới hạn theo subject/actor/action/resource/audience/purpose/TTL, quyền được thu hẹp qua từng hop, operation gắn plan/approval, worker identity riêng, credential broker cấp quyền ngắn hạn, pre-apply revalidation, revocation và audit cả subject lẫn actor**. Khi các ranh giới này rõ ràng, platform có thể thực hiện self-service thay developer mà không trở thành confused deputy sử dụng đặc quyền hạ tầng vượt quá điều đã được ủy quyền.





