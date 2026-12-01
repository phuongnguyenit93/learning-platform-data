# Phân biệt xác thực, phân quyền và kiểm tra chính sách hành động

> **Chương:** Danh tính và quyền  
> **Module:** DEVOPS_INTERNAL_DEVELOPER_PLATFORM  
> **Ngữ cảnh:** Internal Developer Platform (IDP) là sản phẩm nội bộ giúp lập trình viên khám phá dịch vụ trong service catalog, tạo service từ template, cấp tài nguyên và triển khai qua self-service API/golden paths. Hệ thống cần thuận tiện cho developer nhưng phải bảo vệ tổ chức khi một yêu cầu dẫn tới thay đổi thật trên cloud, Kubernetes hoặc các dịch vụ dữ liệu.

## 1. Vấn đề: đã đăng nhập vẫn có thể không được thực hiện hành động

Giả sử developer **Lan** đang đăng nhập developer portal bằng SSO doanh nghiệp. Lan là thành viên nhóm **billing**, có thể xem service `invoice-api`, muốn làm ba việc:

1. Xem thông tin môi trường staging và tạo preview tăng compute.
2. Tạo database trong production cho service mình sở hữu.
3. Xóa object storage có dữ liệu tài chính để thu hồi một môi trường cũ.

Cả ba request đến từ cùng một người dùng đã đăng nhập, nhưng không thể được xử lý bằng cùng một điều kiện `if user.loggedIn then allow`. Với thao tác thứ nhất, Lan có thể được phép nếu có role phù hợp. Với thao tác thứ hai, Lan có thể đủ quyền **đề nghị** nhưng phải có approval, quota và network/data policies. Với thao tác thứ ba, dù Lan là service owner, retention hoặc legal hold có thể ngăn xóa.

Ba câu hỏi phải được trả lời riêng:

- **Xác thực (Authentication, AuthN):** Ai đang gửi yêu cầu, và bằng chứng danh tính có đáng tin cho ngữ cảnh này không?
- **Phân quyền (Authorization, AuthZ):** Principal đó được phép làm hành động nào trên tài nguyên/phạm vi nào?
- **Kiểm tra chính sách hành động (Action policy checks):** Hành động cụ thể có đáp ứng những điều kiện bắt buộc về rủi ro, dữ liệu, môi trường, ngân sách, thay đổi hạ tầng, approval và trạng thái hệ thống ngay lúc thực thi không?

**Chính sách hành động thường là một phần của quá trình authorization rộng hơn**, không bắt buộc phải là một microservice tách biệt. Việc tách ba câu hỏi trong thiết kế nhằm bảo đảm không có một bước “login success” hoặc một role rộng được dùng để bỏ qua các guardrail của tài nguyên.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Nêu rõ đối tượng đầu vào, bằng chứng và kết quả của AuthN, AuthZ và action policy evaluation.
2. Phân biệt danh tính người dùng, danh tính workload, quyền yêu cầu và quyền thực thi backend.
3. Thiết kế luồng portal/CLI/API → policy → plan → approval → apply → verify có kiểm tra lại điều kiện.
4. Mô hình hóa principal, action, resource, environment và context thành quyết định có thể audit.
5. Phân loại lỗi 401/403, policy deny, approval required và tình trạng backend, tránh đánh đồng.
6. Xử lý kiểm tra dữ liệu nguồn đã cũ, thay đổi ownership, plan stale và các trường hợp race.
7. Xây test matrix, runbook và chỉ số đánh giá cả bảo mật lẫn developer experience.

## 2. Bảng so sánh ba lớp kiểm soát

| Khía cạnh | Authentication (AuthN) | Authorization (AuthZ) | Action policy checks |
|---|---|---|---|
| Câu hỏi | “Ai đang gọi?” | “Người/automation này được làm gì trên target này?” | “Thao tác đang đề nghị có hợp lệ và an toàn theo policy hiện tại?” |
| Đầu vào | Token, session, issuer, credential, workload assertion | Principal, role/binding, group, ownership, action, scope | Desired change, plan, cost, quota, data class, môi trường, trạng thái thực, approval |
| Bằng chứng | Kết quả kiểm chứng token/session, nguồn định danh | Binding/membership, policy version, resource ownership | Policy decision, diff, required controls, observed resource, approval artifact |
| Kết quả | Authenticated / unauthenticated | Allow / deny; có thể đủ quyền gửi yêu cầu nhưng cần duyệt | Allow / deny / approval required / needs verification tùy hợp đồng |
| Ví dụ từ chối | Token sai issuer hoặc hết hạn | User team A sửa resource team B | Tạo bucket public trái baseline; xóa data còn retention |
| Thời điểm | Khi truy cập/gọi API, khi tạo/đổi phiên | Mỗi action nhạy cảm và khi target/context thay đổi | Preview, trước apply, khi reconcile/verify |
| Người vận hành | Identity/security + platform | Platform security, team owner, authorization service | Platform capability owner, security, data/compliance, finance |
| Không thay thế được | Role và policy | Chữ ký token và policy về retention | Xác thực chủ thể, phân quyền trên target |

Ví dụ kết quả:

~~~text
AUTHN: PASS
  principalRef = user://org/u-73
  issuer       = organization-idp
  session      = active

AUTHZ: ALLOW_REQUEST
  action       = resource.provision.request
  resource     = service://billing/invoice-api
  environment  = production
  binding      = service-resource-requester

ACTION_POLICY: APPROVAL_REQUIRED
  reason       = PROD_DATABASE_REVIEW
  conditions   = quota check + private network + backup policy
  next         = create plan and request independent approval
~~~

Đây là mô phỏng logic, **không phải log chứa token hoặc thông tin người dùng thực**.

### Một phép so sánh dễ nhớ

- **AuthN:** người cầm thẻ có phải nhân viên được nhận diện đúng không?
- **AuthZ:** thẻ và vai trò có cho phép vào phòng máy chủ cụ thể không?
- **Action policy:** ngay cả người được vào phòng có được tắt hệ thống trong giờ vận hành, khi chưa có kế hoạch, khi dữ liệu đang sao lưu hoặc chưa có phê duyệt không?

Ẩn dụ giúp phân biệt các lớp nhưng không thay thế việc kiểm tra cụ thể trên API và resource.

## 3. Danh tính thuộc lớp nào và có những loại principal nào?

Từ “user” có thể ám chỉ một người, một CI job, một agent hoặc một service. IDP cần phân loại **principal** vì chúng có trust source và quyền khác nhau.

| Principal | Ví dụ | Cách chứng thực điển hình | Quyền nên có |
|---|---|---|---|
| **Human interactive** | Developer trên portal | SSO tổ chức qua OIDC/SAML, ứng dụng có session | Quyền self-service đúng team/resource |
| **Human CLI** | Developer chạy lệnh | OIDC authorization code/PKCE hoặc device flow | Quyền API theo resource, không dùng mật khẩu cloud |
| **CI/GitOps workload** | Pipeline từ repository approved | Workload identity federation hoặc assertion đã kiểm chứng | Gửi desired revision/deploy request đúng repo/ref |
| **Platform controller** | Template engine, catalog syncer | Service identity do platform quản lý | Hành động theo chức năng, namespace hạn chế |
| **IaC execution runner** | Provisioner thực hiện plan | Scoped provider identity/credential ngắn hạn | Chỉ thực thi operation đã được phép |
| **Application workload** | `invoice-api` đang chạy | Runtime workload identity | Đọc/ghi resource được bind; không cấp phát tùy ý |
| **Emergency operator** | Operator đang xử lý incident | Quy trình xác thực/step-up và JIT grant có kiểm soát | Quyền đặc biệt giới hạn scope và TTL |

**ServiceRef trong catalog không phải bằng chứng xác thực.** Một client gửi `serviceRef: service://billing/invoice-api` không thể tự trở thành workload của service đó. Phải đối chiếu principal được xác thực với quyền và resource thực.

### Danh tính ổn định không nên dựa vào email

Đối với OIDC, `issuer + subject` thường là cơ sở để map người dùng bên ngoài vào một internal principal ID; tenant/issuer phải được xác minh. Email/display name là thuộc tính có thể thay đổi hoặc tái sử dụng. Với SAML, cần xác định NameID hoặc identifier ổn định theo federation contract.

Việc chuyển từ một IdP tổ chức sang IdP khác có thể làm external subject thay đổi. Account linking phải có quy trình xác thực và audit; không ghép hai account chỉ vì cùng email.

### Thời gian hiệu lực có nhiều lớp

Một human có thể còn portal session, access token đã hết hạn, role binding đã bị thu hồi và membership trong directory vừa thay đổi. **AuthN hợp lệ ở thời điểm ban đầu không đảm bảo AuthZ còn hợp lệ ở thời điểm sau**. Action policy cũng có thể đổi do resource state, quota hoặc legal hold mới.

## 4. Trust boundary từ portal tới cloud backend

Một số lỗ hổng xuất hiện vì coi tất cả request trong mạng nội bộ là đáng tin hoặc giả định reverse proxy đã xác thực là đủ.

~~~mermaid
flowchart TD
    DEV["Developer browser / CLI"] --> ENTRY["Portal BFF / API gateway"]
    ENTRY --> AUTHN["Verify session/token + principal"]
    AUTHN --> AUTHZ["Resolve target + evaluate roles/ownership"]
    AUTHZ --> POLICY["Action policy, quota, data, risk"]
    POLICY --> PLAN["Trusted plan + digest"]
    PLAN --> APPROVE["Approval when required"]
    APPROVE --> ORCH["Operation orchestrator"]
    ORCH --> RECHECK["Revalidate AuthZ, policy, plan/state"]
    RECHECK --> RUNNER["Scoped IaC / API / K8s runner"]
    RUNNER --> PROVIDER["Cloud / cluster / managed service"]
    PROVIDER --> OBS["Observe actual state + conditions"]
    OBS --> INV["Resource inventory + service catalog"]
    ORCH --> AUDIT["Operation + decisions + audit"]
~~~

Sơ đồ diễn tả **trách nhiệm logic**, không bắt buộc mỗi bước là một microservice.

### Bốn nơi cần thực thi quyết định

1. **Browser/CLI:** gợi ý action có thể làm, hỗ trợ xin quyền và thông báo lỗi. Không phải hàng rào cuối.
2. **Platform API / gateway:** xác thực principal, resolve target, đánh giá entitlement; từ chối request chưa hợp lệ.
3. **Orchestrator/runner:** chỉ nhận authorized operation đã được ký/ràng buộc; kiểm tra lại revision, policy và quyền trước thao tác thực.
4. **Backend cloud/Kubernetes:** dùng credentials hạn quyền và network controls để giảm hậu quả nếu tầng trên mắc lỗi.

Một nền tảng có thể có PDP/PEP riêng: **PDP** đánh giá policy, **PEP** thực thi quyết định. **PIP** cung cấp attribute tin cậy như directory và inventory; **PAP** quản lý policy. Nhưng nếu runner có đường riêng nhận raw cloud commands bỏ qua PEP, việc API từ chối chỉ còn mang tính trình diễn.

### Không tin header danh tính tùy ý

Một request gửi `X-User: admin@company.example` từ client không đáng tin không có giá trị xác thực. Nếu gateway đưa identity header tới backend, cần trust boundary bảo đảm chỉ gateway được tạo/sửa header, backend không bị gọi trực tiếp trái chính sách và thông tin được xác minh.

## 5. Authentication: bằng chứng danh tính cần được kiểm tra đúng mục đích

Đối với portal hiện đại, tổ chức thường dùng OIDC; ứng dụng lâu năm có thể dùng SAML. Trong cả hai, IDP là **Relying Party/Service Provider**, không tự tin một field user do browser gửi.

### OIDC, OAuth 2.0 và token purpose

- **OIDC ID token:** cung cấp thông tin xác thực login cho đúng client; không được mặc định dùng để gọi tất cả resource APIs.
- **OAuth access token:** phục vụ truy cập một API/resource server với audience/quyền được cấp thích hợp.
- **Refresh token:** credential để xin token mới theo điều kiện client/IdP; cần bảo vệ và rotation/revocation phù hợp.
- **Session cookie:** ứng dụng có thể dùng để duy trì phiên portal; cookie cần các biện pháp bảo vệ riêng.

**Sự có mặt của JWT không tự tạo độ tin cậy.** API cần xác minh signature, thuật toán được chấp nhận, issuer, audience, thời hạn và các điều kiện phù hợp token type; tránh decode payload rồi tin trường `role`. Scope trong access token có thể cho phép gọi loại endpoint nhưng vẫn phải kiểm tra quyền trên resource cụ thể.

### Luồng đăng nhập portal khái niệm

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant P as Portal/BFF
    participant ID as Organization IdP
    participant A as Platform API
    U->>P: Mở trang cần xác thực
    P->>P: Tạo state/nonce/PKCE context
    P-->>U: Redirect tới IdP
    U->>ID: Đăng nhập, MFA theo policy
    ID-->>U: Authorization code + state
    U->>P: Callback
    P->>P: Validate state and callback
    P->>ID: Exchange code + PKCE verifier
    ID-->>P: Token response
    P->>P: Validate ID token và tạo portal session
    U->>P: Yêu cầu tạo resource
    P->>A: Gọi API với cơ chế token/delegation hợp lệ
    A->>A: Validate AuthN rồi AuthZ/policy trên target
    A-->>P: Decision/operation
    P-->>U: Hiển thị kết quả
~~~

**PKCE, state, nonce có mục đích khác nhau**: bảo vệ code exchange, gắn request với callback và ràng buộc ID token với phiên đăng nhập theo luồng OIDC. Dùng thư viện/connector đã được kiểm chứng, không tự viết giao thức xác thực bằng xử lý chuỗi.

### SAML có những bằng chứng riêng

SP cần xác nhận chữ ký response/assertion theo trust, issuer, audience, recipient/ACS, điều kiện thời gian, request correlation khi phù hợp và chống replay. Một SAML assertion có email trông hợp lệ không đủ nếu chưa kiểm chứng toàn bộ trust. XML signature wrapping và metadata/certificate rotation là những lĩnh vực cần được xử lý bởi thư viện đã được kiểm nghiệm.

## 6. Authentication cho CLI và automation không nên sao chép browser

CLI của developer và CI runner có ngữ cảnh khác nhau.

### CLI interactive

CLI có thể dùng authorization code + PKCE qua browser hoặc OAuth device authorization khi không tiện callback. Không yêu cầu nhân viên nhập mật khẩu IdP vào CLI, không phát một personal access token toàn quyền không thời hạn để “đơn giản hóa”.

CLI cần lưu token trong credential storage phù hợp, không in vào terminal, shell history hoặc logs. Nên có lệnh `whoami` hiển thị principal, organization, token/permission summary đã lọc để developer biết đang thao tác bằng danh tính nào.

### Automation

CI/GitOps nên dùng workload federation, danh tính của repository/ref/environment được xác thực, hoặc credentials có scope và vòng đời được kiểm soát khi công nghệ chưa hỗ trợ federation.

| Tác vụ | Identity | Những điều không được nhầm |
|---|---|---|
| Developer xem portal | Human principal | Phiên SSO không cho phép cloud admin |
| CI gửi deployment request | CI workload principal | Repo owner không tự thành approval authority |
| IaC runner cấp bucket | Scoped executor identity | Runner credential không phải quyền của developer |
| Application đọc bucket | Workload runtime principal | ServiceRef không phải access token |
| Security review audit | Auditor principal | Quyền đọc audit không đồng nghĩa quyền apply |

Một CI job có token hợp lệ nhưng đến từ branch không được phép deploy production có thể **AuthN PASS, AuthZ DENY** hoặc bị policy từ chối theo yêu cầu release. Sự khác biệt phụ thuộc cách platform định nghĩa permission và policy; điều quan trọng là không coi token hợp lệ là đồng nghĩa deploy hợp lệ.

## 7. Authorization: principal–action–resource–context

Một câu hỏi phân quyền chuẩn nên được biểu diễn bằng bộ dữ liệu:

~~~text
subject  = user://org/u-73
action   = resource.provision.request
resource = environment://billing/invoice-api/production
context  = {
    capability: "managed-database",
    requestedProfile: "production-standard",
    requestedAt: "...",
    source: "developer-portal"
}
decision = evaluate(subject, action, resource, context)
~~~

**Principal** đã được AuthN chứng minh. **Action** nên là permission có ý nghĩa sản phẩm, không chỉ HTTP `POST`. **Resource** phải được resolve theo stable ID và source of truth, không tin tùy ý đường dẫn/ID do client tự khai. **Context** cần những thuộc tính đủ tin cậy để policy có thể quyết định.

### RBAC, ABAC và quan hệ sở hữu

- **RBAC:** người có role `environment-maintainer` được quyền preview/update một số hành động.
- **ABAC:** environment, data classification, quota, step-up freshness và time window là điều kiện đánh giá.
- **ReBAC/ownership:** user là thành viên của team sở hữu service; resource có owner/consumer và scope phù hợp.

Một quyết định thường kết hợp cả ba. Không cần tạo hàng nghìn role như `billing-prod-db-operator-2026` nếu có thể dùng role chung, binding tại scope đúng và guardrails theo environment/data.

### Những ví dụ quyền không tự kế thừa

| Role/quan hệ | Có thể làm | Không tự suy ra |
|---|---|---|
| Developer thuộc team billing | Xem thông tin service được phép | Xóa mọi resource của billing |
| Maintainer của invoice-api/staging | Update compute staging trong contract | Quản trị production |
| Team sở hữu service dùng shared DB | Xin access binding | Xóa shared DB của data team |
| Operator vận hành IaC | Khắc phục runner trong scope | Xem toàn bộ dữ liệu khách hàng |
| Security auditor | Xem evidence đúng quyền | Sửa IAM policy trực tiếp |
| Resource requester | Gửi yêu cầu tạo database | Tự duyệt và thực thi trái policy |

**Quyền trên control plane** không nên tự chuyển thành **IAM quyền lực rộng trên cloud backend**. Runner chịu trách nhiệm thực thi operation đã được kiểm soát bằng danh tính automation riêng.

## 8. Kiểm tra chính sách hành động: yêu cầu nào vượt qua quyền cơ bản?

Authorization cơ bản có thể cho phép developer yêu cầu tạo object storage. Nhưng **action policy** quyết định việc tạo storage cụ thể có được thực hiện hay không.

Ví dụ, platform có những nguyên tắc:

- Production storage chứa dữ liệu nhạy cảm phải encryption và private-only.
- Resource phải nằm trong vùng cho phép theo data residency.
- Quota team phải đủ; cost preview phải không che các hạng mục quan trọng.
- Database production cần backup/restore profile phù hợp và approval nếu risk tier yêu cầu.
- Không được xóa resource khi retention hoặc legal hold chưa cho phép.
- Mọi thay đổi có nguy cơ replace phải có plan cụ thể và policy kiểm tra lại.
- Network exposure public cần security review hoặc bị cấm theo data class.
- Operation xung đột trên cùng resource phải đợi lock/queue và đánh giá lại.

Những điều kiện này **không chỉ kiểm tra người dùng có role gì**, mà kiểm tra tính hợp lệ của **thao tác cùng trạng thái hệ thống**.

### Phân biệt policy bắt buộc, điều kiện có thể duyệt và constraint kỹ thuật

| Loại | Ví dụ | Kết quả phù hợp |
|---|---|---|
| **Hard guardrail** | Resource tài chính không được public | Deny; không thể duyệt bằng một request tự khai |
| **Approval gate** | Xóa resource production đã đủ điều kiện retention | ApprovalRequired trước apply |
| **Quota/capacity** | Request vượt quota đã cấp | Reject/RequestQuotaIncrease tùy quy trình |
| **Data lifecycle** | Retention hoặc legal hold còn hiệu lực | Deny/DeferredDeletion, ghi reason |
| **Implementation constraint** | Region/profile không hỗ trợ feature bắt buộc | CapabilityNotSatisfied |
| **State/concurrency** | Plan dựa trên state cũ hoặc resource đang được sửa | StalePlan/WaitingForLock/replan |
| **Security verification** | Không xác nhận được hiệu lực private access | NeedsVerification; không đánh dấu Ready |

**Approval không phải cơ chế xóa bỏ mọi hard guardrail.** Nếu chính sách cấm chuyển dữ liệu ra ngoài vùng, một approver thông thường không thể “duyệt ngoại lệ” bằng cách bấm nút trừ khi có policy exception riêng được ủy quyền và hợp pháp.

## 9. Quyết định nhiều trạng thái và nơi thực thi

Không phải mọi policy evaluation đều chỉ là allow/deny. Với workflow bất đồng bộ, cần ghi nhận một tập **outcomes có ngữ nghĩa rõ**.

| Outcome logic | Ý nghĩa | Hành động tiếp |
|---|---|---|
| `UNAUTHENTICATED` | Chưa chứng minh được principal | Login/refresh theo giao thức |
| `AUTHZ_DENIED` | Principal thiếu quyền trên target/action | Không tạo operation gây tác dụng phụ |
| `POLICY_DENIED` | Hành động vi phạm guardrail bắt buộc | Nêu điều kiện, không apply |
| `APPROVAL_REQUIRED` | Có quyền đề nghị; chưa đủ approval | Lập preview và mở workflow duyệt |
| `NEEDS_VERIFICATION` | Thuộc tính/observed state không đủ tin cậy | Đối soát hoặc review, không fail-open |
| `WAITING_FOR_LOCK` | Operation hợp lệ đang chờ xung đột | Xếp hàng theo scope, replan khi đến lượt |
| `ALLOW_TO_PLAN` | Có thể tạo preview, chưa chắc được apply | Chạy plan an toàn |
| `ALLOW_TO_APPLY` | Quyền, policy, approval, plan còn hợp lệ | Giao runner thực hiện |
| `EXECUTION_FAILED` | Backend không đạt kết quả | Recovery/retry có kiểm soát |
| `VERIFIED_READY` | Điều kiện thực đã được xác nhận | Công bố resource usable |

Những outcomes trên là **gợi ý state model nội bộ**, không phải enum chuẩn bắt buộc của giao thức OAuth/OIDC. Quan trọng là không dùng một field `authorized: true` để thay thế cả approval, quota, plan validity và provider readiness.

### Quyết định phải được thực thi

PDP có thể trả `DENY`, nhưng nếu PEP không kiểm tra ở API/runner thì kết quả vô nghĩa. Tất cả write paths gồm portal, CLI, GitOps, webhook và operator recovery phải có trust boundary tương ứng. Quyền đặc quyền của runner không được dùng để vượt qua quyết định của control plane.

## 10. Sơ đồ đầy đủ: request tạo database production

~~~mermaid
sequenceDiagram
    participant U as Developer
    participant API as Platform API/PEP
    participant DIR as Identity/Group Authority
    participant CAT as Catalog/Inventory
    participant PDP as AuthZ/Policy PDP
    participant PLAN as IaC Planner
    participant APP as Approval Service
    participant RUN as Scoped Runner
    participant CL as Cloud Provider
    U->>API: Create database(prod, serviceRef)
    API->>API: AuthN token/session validation
    API->>DIR: Principal active? teams/roles?
    DIR-->>API: Verified attributes + version
    API->>CAT: Resolve service owner/environment
    CAT-->>API: Target details + resource version
    API->>PDP: Action=resource.request, principal, target
    PDP-->>API: Allow to plan + requirements
    API->>PLAN: Validate capability, quota, preview
    PLAN-->>API: Plan digest + cost/risk + state context
    API->>PDP: Evaluate action policy on exact plan
    PDP-->>API: ApprovalRequired
    API->>APP: Create approval bound to plan digest
    APP-->>API: Approved by authorized reviewer
    API->>API: Revalidate requester, target, policy, plan
    API->>RUN: Execute scoped approved operation
    RUN->>CL: Apply with limited backend identity
    CL-->>RUN: Provider result
    RUN-->>API: Observed state + resource references
    API-->>U: Operation status + verified conditions
~~~

Các bước lập plan hoặc tạo approval có thể là operations có trạng thái riêng. **Không bắt buộc giữ state lock của IaC trong suốt thời gian chờ approval**. Khi sẵn sàng apply, phải xác minh lại plan/state và quyền. Nếu backend không hỗ trợ một plan chi tiết, phải công bố giới hạn và chuyển đến quy trình review thích hợp.

### Ba kết quả riêng trong cùng một request

1. **AuthN PASS:** user đúng là người đã chứng thực.
2. **AuthZ ALLOW_TO_REQUEST:** user có quyền yêu cầu database trên service của team.
3. **Action policy APPROVAL_REQUIRED:** production database có điều kiện duyệt và backup.

Sau khi reviewer duyệt đúng plan, hệ thống có thể nhận `ALLOW_TO_APPLY` nhưng **chưa phải `Ready`**. Resource phải được tạo và kiểm chứng policy/connection conditions.

## 11. Nguồn thuộc tính tin cậy: không được lấy policy input từ client mà không kiểm chứng

Một authorization engine phải biết từng thuộc tính đến từ đâu, ai có quyền sửa và dữ liệu còn mới hay không.

| Thuộc tính | Nguồn có thẩm quyền | Không tin trực tiếp |
|---|---|---|
| Human principal | IdP/session/token đã kiểm chứng và internal principal mapping | `userId` trong JSON request |
| Group membership | Directory/SCIM/IdP có issuer, group ID và freshness | `groups=["platform-admin"]` do client gửi |
| Service owner | Registry/catalog ownership có transfer workflow | `ownerTeam` có thể sửa trong repo không review |
| Environment | Inventory/resourceRef do platform resolve | Tên namespace viết trong URL để suy prod/dev |
| Data classification | Metadata/data governance đã được kiểm chứng | Người yêu cầu tự giảm từ restricted xuống public |
| Quota | Platform quota/tenant allocator | Số quota do frontend hiển thị |
| Resource actual state | Provider/controller observation với timestamp | Status do client tự khai |
| Plan impacts | Trusted IaC/adapter planner và signed artifact reference | Client gửi bản diff text do mình tạo |
| Approval | Workflow đã xác thực approver, policy và plan digest | Trường `approvedBy` tùy ý |
| Policy version | Version/digest được PAP quản lý | `policyVersion: old` để tránh rule mới |
| Runner execution identity | Broker/infra trust và operation authorization | Cloud credential được user nhúng vào request |

Nếu dữ liệu nguồn thiếu hoặc quá cũ, đó là **tình trạng kiểm soát**, không phải cớ để giả định mọi yêu cầu hợp lệ. Đối với các action nhạy cảm, cần fail-safe hoặc `NeedsVerification` trong khi chờ đồng bộ.

### Ví dụ đổi owner qua pull request

Một developer sửa `owner: team-platform` trong repository. Service catalog có thể nhận PR như một **đề nghị thay đổi** nhưng authorization engine không được trao quyền platform owner ngay. Cần xác thực người yêu cầu, current owner, new owner acceptance và audit trước khi cập nhật owner relation có hiệu lực.

## 12. Plan và approval không thay thế authorization

Plan là mô tả những thay đổi kỹ thuật sẽ xảy ra. Approval là quyết định của người có thẩm quyền với **một kế hoạch cụ thể**. Cả hai có thể đúng nhưng quyền requester hoặc trạng thái resource đã đổi trước khi backend chạy.

### Thông tin cần ràng buộc

~~~yaml
# Hợp đồng operation minh họa, không phải schema chuẩn của Terraform
apiVersion: platform.example.org/v1
kind: InfrastructureOperation
metadata:
  operationId: op-invoice-db-184
spec:
  requestedBy: user://org/u-73
  serviceRef: service://billing/invoice-api
  environmentRef: environment://billing/invoice-api/production
  action: resource.provision
  requestedCapability: managed-database/production-standard
  desiredRevision: "git:beef123"
status:
  phase: AwaitingApproval
  authorization:
    principalVerified: true
    decisionRef: authz://decision-184
    policyVersion: "v5"
  plan:
    planRef: plan://restricted/plan-184
    digest: "sha256:illustrative-not-real"
    stateVersion: "version-37"
    expiresAt: "2026-12-01T10:30:00Z"
  approval:
    phase: Pending
    requiredRole: production-data-approver
~~~

Một plan có thể hết hạn do thay desired revision, Terraform state, quota, owner, policy hoặc data class. Việc phê duyệt plan cũ **không chuyển thành quyền áp dụng plan mới có diff khác**.

### Kiểm tra trước apply

- Principal requester và approver vẫn hợp lệ theo policy.
- Approval gắn đúng digest, target và risk tier.
- Không có role escalation hoặc team ownership transfer ngoài luồng.
- State/desired revision còn phù hợp; planner/adapter phát hiện plan stale.
- Quota/region/data residency và hard guardrails vẫn được đáp ứng.
- Không có operation xung đột trên resource/shared dependency.
- Runner có thể thực hiện bằng identity scope đúng, không cần đặc quyền mới ngoài plan.

**Không dùng `approved: true` từ client hoặc một bản ghi approval không gắn plan** làm điều kiện đủ cho thao tác phá hủy.

## 13. Preflight, apply và verify: kiểm tra chính sách tại nhiều thời điểm

Chính sách không chỉ chạy khi user nhấn Submit. Một số điều kiện thay đổi trong khi request đang chờ approval, lock hoặc resource provisioning.

| Giai đoạn | Kiểm tra | Bằng chứng |
|---|---|---|
| **Admission** | AuthN, scope quyền gửi request, schema và quota sơ bộ | Principal + decision code |
| **Planning** | Implementation hỗ trợ? Diff update/replace/delete? Data, cost, region? | Plan/ref + risk classification |
| **Approval** | Ai được duyệt, có độc lập với requester không? | Approval event gắn digest |
| **Pre-apply** | AuthZ mới nhất, plan revision, policy và state context | Short-lived authorization grant |
| **Execution** | Runner identity, provider permissions, lock, step integrity | Operation checkpoint, provider IDs |
| **Verification** | Encryption, private access, workload binding, backup/readiness | Observed conditions + timestamp |
| **Drift/lifecycle** | Resource còn thỏa hợp đồng sau cấp phát không? | Reconciliation findings, remediation |

### Ví dụ thay đổi policy giữa chờ duyệt

Ngày đầu, môi trường staging cho phép profile compute X. Trong lúc request chờ, security nâng baseline yêu cầu runtime patch level mới hoặc quota team giảm vì sự cố capacity. Nếu PDP chỉ nhớ quyết định ban đầu và áp dụng nguyên plan, IDP có thể vi phạm policy hiện hành.

**Revalidation không phải lập kế hoạch lại vô điều kiện**. Nó cần biết điều kiện nào thay đổi và plan còn hợp lệ hay không. Nếu diff khác bản người dùng duyệt, phải preview/approval lại theo hợp đồng.

### Không đồng nhất “apply exit 0” với “policy verified”

Một Terraform apply có thể kết thúc thành công nhưng IAM binding chưa effective hoặc DNS chưa phân giải. Kubernetes API có thể nhận manifest nhưng workload chưa Ready. Managed API có thể trả HTTP 202 Accepted. **Verification** cần dựa trên điều kiện thực đã cam kết; không gọi resource Ready khi những điều kiện quan trọng chưa đạt.

## 14. Ví dụ policy thực tế theo môi trường và loại thao tác

Quyền “có thể yêu cầu resource” cần được đánh giá theo **đối tượng, data classification, tác động và môi trường**. Một rule chung `developer can manage infrastructure` không cho biết điều gì xảy ra ở production.

| Hành động | AuthN | AuthZ cơ bản | Action policy / guardrail |
|---|---|---|---|
| Xem service catalog được phép | Principal hợp lệ | Có quyền catalog.read theo scope | Visibility và phân loại thông tin |
| Tạo service từ template approved | Human/CI identity hợp lệ | Được tạo service cho team/namespace | Template maturity, quota, naming, repo ownership |
| Tăng compute trong dev | Có | Maintainer của môi trường | Capacity, quota, limits và health/rollout |
| Deploy staging | Có | Deploy role + repository/environment binding | Branch/ref policy, artifact provenance, admission |
| Tạo DB production | Có | Resource requester trên service | Private access, backup, quota, region, cost, approval |
| Mở public network ingress | Có | Network change requester đúng scope | Security policy; có thể deny hoặc yêu cầu review |
| Đọc secret value | Có | Entitlement riêng với secret/scope | Session freshness, audit, access boundaries |
| Xóa production database | Có | Quyền gửi deletion request | Backup/restore, retention, owner consent, approved plan |
| Force-unlock IaC state | Operator identity hợp lệ | Emergency operation scope | Incident, lock owner evidence, no active writer |
| Sửa role/policy platform | User quản trị hợp lệ | PAP administrator scope | Independent review, version, tests, deployment control |

**AuthZ cơ bản PASS vẫn có thể dẫn tới PolicyDenied.** Một người được phép xóa resource của team chưa thể xóa object nằm trong legal hold. Một người có role `network-operator` chưa thể mở public ingress trái baseline.

### Case đối chiếu: hai environment của cùng service

Developer team billing có role `environment-maintainer` trên staging. Họ gửi hai request identical về compute profile, chỉ khác environmentRef. Staging được auto-allow trong quota; production có thể trả `ROLE_OR_SCOPE_MISSING` vì binding chưa bao phủ production, hoặc `APPROVAL_REQUIRED` nếu role cho phép đề nghị nhưng policy đòi duyệt. Sự khác nhau phải được giải thích nhất quán, không chỉ hiển thị “403” chung cho mọi trường hợp.

## 15. Policy-as-code và quyền quản trị chính sách

Khi số capability và team tăng, logic authorization/policy đặt rải rác trong controller, portal và template sẽ không thể audit nhất quán. Nên quản lý policy có version, reviews và tests, dù dùng một engine policy chuyên dụng hay code của control plane.

### Chính sách có nhiều lớp

- **Global security baseline:** mã hóa, audit, phân tách tenant, không chấp nhận public data sai phạm vi.
- **Capability policy:** storage retention, database backup, network connection profile, compute quota.
- **Environment policy:** production protection, release windows, approval/step-up.
- **Team entitlement:** role binding và quota cho team/service.
- **Resource-specific policy:** data owner, legal hold, access bindings, sensitive flag.
- **Temporary exception:** ngoại lệ có scope, approver, hạn dùng, lý do và hậu kiểm.

Cần định nghĩa cách **kết hợp các lớp**, nhất là khi role cấp phép nhưng hard guardrail từ data security từ chối.

### Policy mẫu ở cấp ý tưởng

~~~yaml
# Policy contract minh họa, không phải cú pháp của một engine hiện hành
apiVersion: platform.example.org/v1
kind: ActionPolicy
metadata:
  name: production-database-provision
  version: "v5"
spec:
  appliesWhen:
    action: resource.provision
    capability: managed-database
    environment: production
  required:
    - requester-has-service-request-role
    - resource-owner-verified
    - private-network-profile
    - approved-data-residency
    - backup-and-restore-profile
    - valid-cost-and-quota
  approvals:
    - service-owner-or-designated-delegate
    - independent-data-approver-when-sensitive
  safeguards:
    disallowSelfApproval: true
    revalidateBeforeApply: true
    bindApprovalToPlanDigest: true
~~~

Policy này không tự chạy khi chỉ lưu YAML; cần engine đánh giá đúng semantics, binding, evidence và deny/approval result.

### Quy trình thay policy

1. Thay rule trong nguồn quản lý được ủy quyền, nêu tác động quyền và capability.
2. Review bởi security/platform/domain owner liên quan.
3. Chạy unit/negative regression tests trên các bộ principal–action–resource mẫu.
4. Có thể chạy shadow evaluation để so kết quả bản mới với bản cũ, nhưng **không tự áp dụng quyền trong shadow mode**.
5. Phát hành policy version/digest, canary hoặc rollout có kiểm soát.
6. Quan sát denial rate, quyền hiệu lực, operations bị chặn và rủi ro.
7. Có rollback plan; chú ý rollback policy không tự thu hồi một resource đã được tạo trong khoảng thời gian rule sai.
8. Rà soát role grants, exceptions và approvals còn chờ sau thay đổi.

**Không để client chọn một `policyVersion` cũ để né quy định mới.** Control plane quyết định policy effective, đồng thời lưu version vào audit để có thể giải thích vì sao một quyết định được đưa ra.

## 16. Approval và separation of duties không phải một dấu tích tùy ý

Một request có thể đạt AuthN và quyền cơ bản nhưng cần người có thẩm quyền phê duyệt. Approval phải là sự kiện có xác thực, gắn với một **đối tượng thay đổi cụ thể**.

### Ai phê duyệt?

Ví dụ:

- **Service owner:** xác nhận thay đổi phù hợp nhu cầu service.
- **Data owner:** chịu trách nhiệm xóa, khôi phục, retention và sử dụng dữ liệu.
- **Security/network reviewer:** đánh giá exposure, IAM privilege và network boundary.
- **Finance/quota owner:** đánh giá tăng quota hoặc chi phí theo ngưỡng.
- **Incident authority:** cho phép một hành động khẩn cấp theo thời hạn.

Một người có thể đảm nhận nhiều vai trò nhưng **separation of duties** có thể cấm chính requester duyệt thao tác phá hủy nhạy cảm. Chính sách phải quy định khi nào cần độc lập, không nên áp hai người duyệt cho mọi thao tác low-risk nếu không cần thiết.

### Tài liệu hóa bằng approval event

~~~yaml
# Ví dụ audit record do workflow tin cậy sinh ra
approvalId: approval-8291
operationRef: operation://invoice-db-184
planDigest: "sha256:illustrative-not-real"
targetRef: environment://billing/invoice-api/production
action: resource.provision
requestedBy: user://org/u-73
approvedBy: user://org/u-41
approverRole: production-data-approver
decision: approved
decisionAt: "2026-12-01T10:10:00Z"
validUntil: "2026-12-01T10:40:00Z"
policyVersion: "v5"
~~~

**Không bao giờ tin trực tiếp `approvedBy` hoặc `decision: approved` trong payload do requester tự gửi.** Thông tin này phải đến từ workflow đã xác minh approver, quyền, plan digest và thời hạn.

### Khi approver chuyển team hoặc nghỉ việc

Một approval đã ban hành có tiếp tục hiệu lực không phụ thuộc policy cụ thể: có tổ chức giữ quyết định đã hoàn thành nếu lúc duyệt hợp lệ, có tổ chức yêu cầu duyệt lại khi approver bị deactivated trước execution. Hệ thống cần **quy tắc rõ và audit**, không mặc định mọi approval bất biến hoặc mọi approval lập tức mất hiệu lực mà không xét chính sách.

## 17. Phân tách quyền yêu cầu, quyền thực thi và quyền sử dụng tài nguyên

Một IDP thường thực hiện hành động đặc quyền thay developer để đơn giản hóa trải nghiệm. Đây là vùng dễ mắc lỗi **confused deputy**.

### Ba tầng quyền

| Tầng | Principal | Quyền có ý nghĩa | Không được suy ra |
|---|---|---|---|
| **Product request** | Human/CI principal | Có quyền yêu cầu một capability cho service/environment | Quyền cloud admin |
| **Execution** | IaC/cloud runner | Có quyền áp dụng plan approved trong phạm vi backend | Quyền truy cập dữ liệu ứng dụng |
| **Runtime usage** | Workload principal | Có quyền đọc/ghi resource theo binding | Quyền tạo/xóa resource hoặc thay policy |

Ví dụ developer được phép yêu cầu object storage private. Runner dùng cloud credential để tạo bucket và policy; sau đó identity controller cấp cho `invoice-api` quyền ghi theo resourceRef. Developer **không vì vậy có quyền tải toàn bộ dữ liệu** trong bucket, và workload **không có quyền tự mở public access**.

### Luồng trust tới runner

~~~mermaid
flowchart LR
    HUMAN["Human principal + request"] --> GATE["Platform API AuthN/AuthZ"]
    GATE --> P["Action policy + plan approval"]
    P --> O["Approved operation record"]
    O --> BROKER["Scoped execution credential broker"]
    BROKER --> R["Provisioner runner"]
    R --> C["Cloud resource"]
    APP["Application workload identity"] --> B["Access binding policy"]
    B --> C
    R --> AUDIT["Execution audit"]
    GATE --> AUDIT
~~~

Runner nên lấy **operation details từ nguồn control plane đáng tin**, không nhận một blob tùy ý từ client rồi sử dụng IAM credential mạnh. Cần scope credentials theo cloud account/project, region, resource namespace, action và TTL mà backend hỗ trợ.

### Runner không phải đường vòng bỏ qua phân quyền

Nếu một internal API cho phép bất kỳ user đã đăng nhập gửi lệnh `terraform apply -var=account=prod` trực tiếp đến runner, việc portal có authorization tốt không ngăn được bypass. Cần bảo vệ execution endpoint, ràng buộc operation ID và plan digest, xác nhận issuer của service-to-service call và kiểm tra policy trước khi lấy credential.

## 18. Kiểm tra lại quyền trong workflow bất đồng bộ

Self-service API có thể trả HTTP 202 Accepted và tạo operation chạy vài phút hoặc nhiều giờ. Trong thời gian đó:

- User có thể chuyển team hoặc bị disabled.
- Service có thể chuyển owner.
- Database có thể phát sinh legal hold.
- Quota hoặc policy có thể đổi.
- Plan có thể stale vì một operation khác thay state.
- Approver có thể mất entitlement.
- Backend có thể đang trong tình trạng thiếu capacity.

### Mẫu trạng thái operation

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> Authenticating
    Authenticating --> Unauthenticated: Invalid session/token
    Authenticating --> Authorizing
    Authorizing --> Denied: Role/scope missing
    Authorizing --> Planning
    Planning --> PolicyBlocked: Hard guardrail
    Planning --> AwaitingApproval: Approval gate
    Planning --> Eligible: Auto-allow
    AwaitingApproval --> Eligible: Approval bound to plan
    AwaitingApproval --> Rejected: Reviewer declines
    Eligible --> PreApplyCheck
    PreApplyCheck --> Planning: State/plan stale
    PreApplyCheck --> Denied: AuthZ or policy changed
    PreApplyCheck --> Applying: Conditions valid
    Applying --> Verifying
    Applying --> RecoveryRequired: Partial/unknown result
    Verifying --> Ready: Conditions verified
    Verifying --> Degraded: Conditions not met
    Ready --> [*]
    Denied --> [*]
    Unauthenticated --> [*]
    PolicyBlocked --> [*]
    Rejected --> [*]
~~~

Có thể implement state machine khác tùy product, nhưng **mỗi trạng thái phải có ngữ nghĩa, owner và bước tiếp theo**. Không tự động chạy lại plan đã được duyệt khi bị stale nếu diff khác, và không tạo resource trùng khi retry sau timeout.

### Giữ hay hủy operation khi requester mất quyền?

Đây là quyết định chính sách:

- Một số request chưa thực thi phải bị hủy khi requester không còn quyền.
- Một số provisioning operation đã được owner hợp lệ chấp nhận có thể **chuyển trách nhiệm sang owner mới** hoặc tiếp tục theo approved workflow.
- Với deletion/migration nguy hiểm, nên yêu cầu reauthorization rõ ràng.

Điểm cốt lõi là **không để quyết định cũ có hiệu lực vô hạn**, và không tự phá tài nguyên để “hủy operation” khi đã thực hiện một phần.

## 19. Quyền trên dữ liệu, resource dùng chung và ownership

Một service có thể dùng shared database do một platform team sở hữu. Quyền dùng dữ liệu không phải quyền quản trị vòng đời database.

Ví dụ:

- Team billing sở hữu `invoice-api`.
- Team data-platform sở hữu `customer-db`.
- Invoice-api có access binding read-only được data-platform cho phép.
- Developer billing có role maintainer của invoice-api/staging.

Khi developer muốn tăng quota shared DB, AuthN vẫn PASS; AuthZ cần kiểm tra **resource owner và action target**. Nếu developer chỉ có quyền tại source service, họ có thể **request a change** nhưng không được apply trực tiếp trên target database.

### Kiểm tra source và target

| Hành động | Quyền trên source service | Quyền trên target resource |
|---|---|---|
| Xin kết nối read-only | Được yêu cầu dependency | Data owner policy chấp thuận permission profile |
| Xem connection reference | Được xem metadata/binding | Không phát raw secret ngoài quyền |
| Thu hồi binding của chính workload | Có quyền request remove | Bảo đảm không ảnh hưởng consumer khác |
| Tăng kích thước shared database | Được gửi proposal | Shared resource owner/operation policy |
| Xóa database dùng chung | Không suy từ quyền consumer | Owner, data retention, approvals và dependency graph |
| Chuyển ownership DB | Quyền transfer theo workflow | Source/new owner acceptance, audit |

**Service catalog relationship graph** cung cấp owner và consumer nhưng cần xác minh: field owner do client có thể sửa không đủ để trở thành authorization source. Role assignment phải gắn với **stable resource identity**, tránh string matching theo tên.

## 20. Bảo vệ dữ liệu: hard guardrails không thể được bypass bằng role cao

Có những điều kiện độc lập với role người gửi:

- **Data residency:** dữ liệu có quyền nằm ở vùng địa lý cụ thể hay không?
- **Retention/legal hold:** có được xóa/sửa trong thời điểm hiện tại không?
- **Data classification:** quyền xem/di chuyển dữ liệu khác nhau với public, internal và restricted.
- **Encryption/key policy:** dữ liệu phải được mã hóa với cách quản trị khóa phù hợp.
- **Backup/recovery:** trước destroy có backup khả dụng và thử restore khi policy yêu cầu không?
- **Consumer dependencies:** có workload khác còn sử dụng resource không?
- **Production change risk:** thao tác có tạo downtime, replace hoặc network exposure bất ngờ không?

### Delete storage: minh họa logic

~~~text
request = delete(storage://billing/invoice-api/prod/invoices)

AUTHN:
  token valid, principal user://org/u-73             -> PASS

AUTHZ:
  role resource-owner on target scope               -> ALLOW_REQUEST

ACTION POLICY:
  production data classification = financial        -> TRUE
  minimum retention reached                         -> FALSE
  legal hold resolved                               -> UNKNOWN
  independent data owner approval                   -> PENDING
  backend delete plan reviewed                      -> FALSE

FINAL DECISION:
  DENY/DEFER deletion until required conditions hold
  explanation = DATA_RETENTION_NOT_SATISFIED
~~~

Một approver không thể biến điều kiện retention chưa hết hạn thành “đã đủ” bằng click duyệt, trừ khi tổ chức có cơ chế exception hợp lệ với thẩm quyền rõ ràng. **Delete resource và xóa record trong catalog là hai hành động khác nhau**; che resource khỏi UI không làm dữ liệu biến mất an toàn.

### Quản lý unknown

Nếu không đọc được provider status do thiếu quyền, không thể kết luận legal hold “không tồn tại”. Đối với data deletion, **Unknown phải dẫn tới kiểm tra lại hoặc chặn thao tác**, không tự chuyển thành False rồi xóa.

## 21. Lỗi cần phân loại để tránh nhầm bảo mật với hạ tầng

Một platform API nên trả về mã lỗi đủ ổn định để portal/CLI hiển thị đúng đường khắc phục.

| Lỗi | Nguyên nhân | Phản hồi gợi ý |
|---|---|---|
| `UNAUTHENTICATED` | Token/session thiếu, hết hạn hoặc không hợp lệ | HTTP 401, login/refresh an toàn |
| `TOKEN_WRONG_AUDIENCE` | Token dành cho API khác | HTTP 401 theo hợp đồng bảo mật |
| `ROLE_OR_SCOPE_MISSING` | Người dùng thiếu quyền trên target | HTTP 403, đề nghị xin access |
| `RESOURCE_NOT_ACCESSIBLE` | Target ngoài phạm vi hoặc không được tiết lộ | HTTP 403/404 theo disclosure policy |
| `APPROVAL_REQUIRED` | Có quyền đề nghị nhưng chưa được duyệt | Mở approval workflow, giữ operation status |
| `POLICY_GUARDRAIL_DENIED` | Vi phạm data/region/exposure policy | Nêu điều kiện an toàn, không apply |
| `IDENTITY_ATTRIBUTES_STALE` | Membership/owner không đủ mới | Tạm chặn action nhạy cảm, sync/retry |
| `PLAN_STALE` | Desired/state version thay đổi | Replan và xin duyệt lại nếu khác |
| `LOCK_CONTENTION` | Resource/state đang có writer khác | Queue/wait, không tắt lock |
| `QUOTA_EXCEEDED` | Yêu cầu vượt quota | Workflow xin tăng quota hoặc chọn profile khác |
| `PROVIDER_UNAVAILABLE` | Backend không khả dụng | Retry có kiểm soát, giữ idempotency |
| `VERIFY_FAILED` | Apply xong nhưng conditions chưa đạt | Degraded/RecoveryRequired, không Ready |

HTTP status có thể tùy API contract; **không phải tất cả trường hợp approval, quota hoặc plan stale đều là lỗi AuthN/AuthZ**. Cần mô hình hóa chúng theo trạng thái workflow chính xác.

### Hạn chế lộ thông tin

Một API không nên thông báo “Database team secret tồn tại nhưng bạn thiếu role admin” cho user thậm chí không được phép biết resource đó. Với target ngoài tenant, dùng thông báo tối thiểu theo disclosure policy. Với resource mà requester được quyền biết, thông báo nên nêu role/scope, policy precondition và đường xử lý.

## 22. Fail-open, fail-closed và khả dụng của policy engine

Khi directory hoặc Policy Decision Point (PDP) bị lỗi, một fallback **“nếu không kiểm tra được thì Allow”** có thể biến sự cố mạng thành cơ hội xóa database hoặc cấp quyền cloud.

| Tình huống | Hành vi nên cân nhắc | Lý do |
|---|---|---|
| User login chưa xác minh | Từ chối authentication | Không có principal tin cậy |
| User xóa dữ liệu nhưng directory timeout | Fail-safe/NeedsVerification | Không được đoán quyền |
| Public ingress request nhưng policy engine lỗi | Không apply | Không thể xác minh hard guardrail |
| Xem tài liệu không nhạy cảm | Có thể dùng cache được phép theo policy | Hạn chế gián đoạn, không nâng quyền |
| Job đã chấp nhận nhưng provider timeout | Giữ operation, reconcile | Không lặp create/delete vô điều kiện |
| Incident cần truy cập khẩn cấp | Break-glass có hạn dùng, audit | Không sửa rule thành global allow |

Không có một fallback phù hợp cho mọi hành động: với thông tin công khai có thể thiết kế cache theo policy; với privileged operations **không được fail-open mặc định**.

### Khả năng phục hồi

- Cache có TTL, source version và invalidation.
- HA cho PDP và backing stores, cùng dashboard latency/availability.
- Ưu tiên deprovisioning event cập nhật quyền nhạy cảm.
- Có runbook cho IdP, SCIM, ownership registry và policy engine.
- Emergency access có scope, người duyệt, thời hạn, giám sát và hậu kiểm.
- Không tắt kiểm tra chữ ký token/MFA để sửa một outage tạm thời.

**Token/role cũ không được cho phép vô hạn khi directory mất kết nối.**

## 23. TOCTOU: quyền đúng lúc preview nhưng sai lúc apply

**Time-of-check/time-of-use** xảy ra khi điều kiện được kiểm tra ở thời điểm A nhưng hành động diễn ra ở B sau khi điều kiện đã đổi:

~~~text
10:00  User thuộc billing, tạo preview production database.
10:02  Plan P1 được gửi duyệt.
10:05  Service owner chuyển sang team payments.
10:07  Reviewer duyệt trên trang chưa refresh.
10:10  IaC runner sắp chạy P1.
~~~

Nếu runner chỉ dựa vào quyết định cũ, nó có thể thực thi trái quyền/ownership mới.

### Cơ chế phòng ngừa

1. Operation mang principalRef, action, stable resourceRef, tenant/environment.
2. Giữ request revision, policy version, plan digest và approval evidence.
3. Decision có thời hạn hoặc điều kiện tái kiểm tra, không phải quyền vĩnh viễn.
4. Trước apply, đọc lại owner/membership đủ mới theo chính sách rủi ro.
5. Kiểm tra state/plan context, không có conflicting operation; lock ở scope phù hợp.
6. Nếu điều kiện đổi, chuyển Replan/NeedsReauthorization/Denied.
7. Lưu audit về điều kiện trở nên không hợp lệ.

Không giữ state lock backend nhiều giờ khi chờ người duyệt. Hàng đợi operation bảo vệ thứ tự, còn state lock dùng khi backend cần thao tác. Một request timeout cũng **không chứng minh backend chưa nhận**; retry theo operationId/idempotencyKey thay vì tạo/xóa trùng.

## 24. Audit: ba câu hỏi khác nhau và một chuỗi bằng chứng

Audit cần phân biệt **ai đã được xác thực**, **vì sao quyền/chính sách cho phép** và **backend có thực hiện đúng không**.

~~~text
authnEventId / sessionRef
  -> internalPrincipalRef
  -> requestId + action + resourceRef + environmentRef
  -> authorizationDecisionId + bindingRefs + membershipVersion
  -> actionPolicyDecisionId + policyVersion + reasonCode
  -> planDigest + approvalRef + approverPrincipalRef
  -> operationId + executionIdentityRef
  -> providerAction + observedConditions
  -> inventoryCatalogUpdate
~~~

Sử dụng opaque references và dữ liệu đã lọc, **không lưu raw access/refresh tokens, cookies, credential hay Terraform state**. Quyền xem audit phải được hạn chế theo trách nhiệm điều tra.

Nếu policy Allow nhưng provider trả quota error, đó là **execution failure**, không phải AuthN failure. Nếu tạo resource xong mà IAM binding chưa hiệu lực, đó là **verification failure**. Phân loại chuẩn giúp khắc phục đúng bộ phận và đo đúng SLO.

## 25. Threat model chuỗi AuthN–AuthZ–policy–execution

| Mối đe dọa | Tình huống | Kiểm soát |
|---|---|---|
| Forged identity | Client gửi `X-User: admin` | Verify token/session tại boundary |
| Token substitution | ID token dùng làm API bearer | Validate token purpose/audience/issuer |
| Cross-tenant collision | Email/group name trùng giữa hai tenant | Stable issuer+subject/group ID |
| IDOR/BOLA | User đổi resource ID trong URL | Per-resource authorization |
| Owner spoofing | User sửa owner trong template | Verified owner transfer |
| Group spoofing | Client gửi `groups=["admins"]` | Membership lấy từ directory |
| Role inheritance bug | Role team vô tình cho delete prod | Explicit scope rules + negative tests |
| Self-approval | Requester tự gắn `approvedBy` | Trusted approval workflow và SoD |
| Plan substitution | Duyệt P1 nhưng apply P2 | Plan digest/approval binding |
| Stale privilege | User đổi team nhưng token giữ quyền cũ | Membership freshness + revalidation |
| Confused deputy | Runner admin nhận raw target của user | Scoped approved operation |
| Policy bypass | CLI/GitOps gọi runner trực tiếp | PEP ở mọi write path |
| Fail-open | PDP timeout được coi như Allow | Fail-safe cho privileged actions |
| Retention bypass | Xóa dữ liệu còn legal hold | Hard guardrail và verify provider |
| Approval replay | Dùng approval cho target/plan khác | Operation/ref/digest/TTL |
| Secret disclosure | Raw plan/state trên catalog | Quyền riêng cho sensitive artifacts |
| Break-glass misuse | Emergency grant không hết hạn | TTL, incident và audit |

**Không suy an toàn từ một lớp riêng lẻ**: token có chữ ký đúng không chứng minh quyền; role đúng không chứng minh plan không mất dữ liệu; plan được duyệt không chứng minh resource state chưa đổi; apply exit 0 không chứng minh policy đã có hiệu lực.

## 26. Kiểm thử cả ba lớp và toàn bộ workflow

Ma trận test cần bao gồm cả đường được phép lẫn bị chặn:

| Kịch bản | AuthN | AuthZ | Policy | Kết quả |
|---|---|---|---|---|
| Token đúng, xem service mình | Pass | Allow | Allow | Chỉ trả metadata có quyền |
| Token hết hạn, issuer/audience sai | Fail | Không chạy | Không chạy | 401/reauth |
| Developer team A sửa resource team B | Pass | Deny | Không apply | 403 hoặc che target |
| Maintainer staging tăng compute trong quota | Pass | Allow | Allow | Plan/apply/verify |
| User staging xin prod deployment | Pass | Deny/request-only | Review theo policy | Không tự deploy |
| Prod owner xin DB mới | Pass | Allow request | ApprovalRequired | Chờ duyệt đúng plan |
| Reviewer không có role trên target | Pass | Deny approval | Không chấp nhận chữ ký giả | Chặn |
| Requester tự approve delete | Pass | Có quyền request | SoD deny | Không destroy |
| Owner xóa dữ liệu còn retention | Pass | Allow request | Hard deny | Không destroy |
| User xin public storage trái baseline | Pass | Allow request | Hard deny | Không apply |
| Directory membership stale | Pass | Chưa xác minh | NeedsVerification | Fail-safe |
| User đổi team sau plan | Pass | Recheck | Recheck approval | Không áp quyền cũ |
| Plan digest đổi sau approval | Pass | Có thể allow | StalePlan | Replan/approve lại |
| Provider trả 202 Accepted | Pass | Allow | Allow | Chưa Ready trước verify |
| Create thành công một phần rồi timeout | Pass | Allow | Allow | RecoveryRequired, retry idempotent |
| Tenant khác có group trùng tên | Pass issuer khác | Deny | Không chạy | Không cross-tenant |
| Principal disabled nhưng session còn | Session có thể còn | Inactive deny | Không chạy | Chặn action đặc quyền |
| User xem catalog xin raw state | Pass | Deny | Không lộ secret | 403 |
| PDP outage lúc xóa production | Pass | Không xác minh | Fail-safe | Blocked |
| Emergency grant đúng scope/TTL | Pass/step-up | Scoped allow | Incident checks | Chỉ action được duyệt |
| Grant hết hạn | Pass | Deny | Không chạy | Không bypass |

### Phân tầng kiểm thử

1. **AuthN contract:** issuer, audience, signature, session, token type, callback/nonce, SAML signature.
2. **AuthZ unit:** principal/role/scope, owner/consumer, tenant isolation, inheritance.
3. **Action policy:** data class, retention, quota, region, network, approval, fail-safe.
4. **Approval integrity:** digest, approver role, self-approval, expiry, context changes.
5. **End-to-end:** portal/CLI/CI → API → PDP/PEP → runner → provider → observations.
6. **Negative security:** spoofed claims, IDOR, direct runner call, secret leakage.
7. **Failure-injection:** directory outage, stale cache, provider timeout, duplicate event, state lock.
8. **Regression:** policy version update, IdP migration, new capability and environment.

Không chạy destructive tests trên production chỉ để xem quyền có được chặn hay không. Dùng sandbox và test principals/resources, kiểm tra rằng backend thực tế không nhận privileged calls trái policy.

## 27. Developer experience: nói đúng điều gì đang bị chặn

Developer không cần hiểu toàn bộ sơ đồ IAM, nhưng cần biết **chưa đăng nhập, thiếu quyền hay yêu cầu đang vi phạm chính sách hành động**. Một thông báo “Forbidden” duy nhất làm người dùng không biết nên đăng nhập lại, xin quyền, điều chỉnh resource hay chờ phê duyệt.

### Ba thông báo mẫu

**Trường hợp A — Authentication failure**

> Phiên đăng nhập tổ chức đã hết hạn hoặc token không hợp lệ. Đăng nhập lại trước khi truy cập developer platform.

**Trường hợp B — Authorization denied**

> Bạn đã đăng nhập nhưng chưa có quyền update môi trường production của invoice-api. Hãy xem role cần thiết hoặc gửi yêu cầu cấp quyền đúng scope tới owner.

**Trường hợp C — Policy action blocked**

> Bạn có quyền yêu cầu thu hồi storage, nhưng tài nguyên còn trong thời gian giữ dữ liệu. Không có tài nguyên nào bị xóa. Xem điều kiện retention và thời điểm được đánh giá lại.

Các lời giải thích phải **không tiết lộ sự tồn tại hoặc thuộc tính của resource mà requester không được phép xem**.

### API response minh họa

~~~http
POST /v1/services/invoice-api/environments/production/databases
Authorization: Bearer <access-token-for-platform-api>
Content-Type: application/json

{
  "profile": "production-standard"
}
~~~

~~~json
{
  "requestId": "req-db-184",
  "decision": "APPROVAL_REQUIRED",
  "reasonCode": "PRODUCTION_DATABASE_REVIEW",
  "resourceRef": "service://billing/invoice-api",
  "nextAction": "request-approval",
  "planRef": "plan://restricted/plan-184",
  "policyVersion": "v5"
}
~~~

Đây là **endpoint và response giả định**, không phải API đang hoạt động. HTTP status và luồng async cần được định nghĩa nhất quán. Không cho phép client biến `APPROVAL_REQUIRED` thành `ALLOW` bằng cách sửa response hoặc gửi lại một field.

### Điều nên hiện trên portal/CLI

| Trạng thái | Thông tin có ích | Hành động tiếp theo |
|---|---|---|
| AuthN failed | Loại lỗi token/session đã lọc | Login hoặc xử lý IdP |
| AuthZ denied | Action, scope, role cần có nếu được phép hiển thị | Xin access hoặc chuyển team/owner đúng |
| Policy denied | Guardrail và điều kiện phải đáp ứng | Sửa yêu cầu theo contract hoặc dừng |
| Approval pending | Plan/diff, approver role, trạng thái | Yêu cầu duyệt, theo dõi |
| WaitingForLock | Operation đang chờ theo scope | Chờ/kiểm tra tiến trình, không force-unlock |
| Verification failed | Điều kiện backend chưa đạt, owner hỗ trợ | Reconcile hoặc escalation |
| Ready | ResourceRef, output references và conditions | Sử dụng capability theo hướng dẫn |

Tình trạng `Ready` không được hiển thị dựa trên một quyết định AuthZ `Allow`; đó là kết quả xác minh backend.

## 28. Quan sát: đo riêng authentication, authorization và policy action

Nếu dashboard chỉ có một chỉ số “request denied”, sẽ rất khó phân biệt lỗi SSO, mapping quyền hay guardrail bảo mật.

| Chỉ số | Định nghĩa gợi ý | Quyết định hỗ trợ |
|---|---|---|
| **Authentication success rate** | Tỷ lệ request có identity hợp lệ sau validation | IdP/session/token integration |
| **AuthN latency p50/p95** | Thời gian kiểm chứng token/phiên | Session store, IdP dependency |
| **AuthZ decision latency** | Từ principal/action/resource tới decision | PDP, role resolver, inventory, directory |
| **AuthZ denial by reason** | Thiếu role/scope, tenant mismatch, principal inactive | Quyền và access-request UX |
| **Policy denial by guardrail** | Region, data class, quota, retention, network, backup | Hướng dẫn capability và policy |
| **Approval cycle time** | Từ plan hợp lệ tới quyết định được ủy quyền | Quy trình reviewer và risk tier |
| **Revalidation/stale plan rate** | Tỷ lệ operation phải kiểm lại do context đổi | Plan/approval lifecycle |
| **Blocked unauthorized execution** | Runner/API chặn lệnh ngoài approved operation | Kiểm soát confused deputy |
| **Identity freshness** | Độ trễ membership/owner update đến hiệu lực | SCIM, cache, revocation |
| **Deprovisioning latency** | Từ principal disable tới PEP từ chối | Leaver security |
| **Policy engine error/unknown rate** | Timeout, missing attributes, conflict | Mức đủ tin cậy của policy |
| **Break-glass incidents** | Số lần, nguyên nhân, scope, thời hạn | Thiếu hụt lộ trình chuẩn hay sai quyền |
| **Time to authorized action** | Thời gian user hợp lệ xin và nhận quyền | DX của role/approval |
| **Developer satisfaction** | Dễ hiểu lý do, đường xin quyền, thao tác hoàn thành | Cải thiện sản phẩm nội bộ |

**Deny rate cao không tự chứng minh hệ thống kém**: có thể guardrails đã ngăn một loạt request nguy hiểm. Ngược lại, Allow rate 100% có thể là dấu hiệu role quá rộng hoặc thiếu policy. Đánh giá phải kết hợp **security outcomes, legitimate self-service completion và trải nghiệm**.

Một mục tiêu như “95% thay đổi compute staging trong quota được đánh giá quyền/chính sách dưới ngưỡng do platform công bố” chỉ là **cách thiết kế SLO minh họa**. Ngưỡng thực phải được đo theo backend, tenant, loại request và mức rủi ro.

## 29. Bài tập thực hành: một developer, bốn yêu cầu

Một IDP giả định có:

- User `u-73` đăng nhập SSO hợp lệ, thuộc team billing.
- U-73 có role `service-maintainer` chỉ trên `invoice-api/staging`.
- Team billing sở hữu invoice-api, data-platform sở hữu shared database customer-db.
- Storage `invoice-records/prod` còn trong minimum retention và legal hold chưa được xác minh kết thúc.
- Policy mạng yêu cầu private access cho mọi tài nguyên dữ liệu nội bộ.
- IaC runner có quyền backend nhưng chỉ được sử dụng qua approved operation.

Bốn yêu cầu được gửi trong một phiên:

**A.** Tăng compute staging từ small lên medium trong quota.

**B.** Tạo database production với backup/private access và cost preview.

**C.** Xóa invoice-records/prod để giảm chi phí.

**D.** Gắn quyền read-only cho runtime invoice-api vào shared customer-db.

### Câu hỏi

1. Với A–D, AuthN phải kiểm tra gì và có thể cho cùng kết quả không?
2. AuthZ phải giải quyết resource/scope nào cho từng request?
3. Tình huống nào có thể `ALLOW_TO_PLAN` ngay, tình huống nào thiếu entitlement?
4. Trong B, khi nào là `AUTHZ_DENIED` và khi nào `APPROVAL_REQUIRED`?
5. Trong C, ngay cả khi cấp role owner production, data retention dẫn đến kết quả gì?
6. Với D, vì sao quyền trên invoice-api không đủ để sửa shared database?
7. Nếu client gửi `ownerTeam: data-platform` hoặc `approvedBy: admin`, có được tin không?
8. Nếu A đang chờ lock và user chuyển sang team khác, điều gì cần revalidate?
9. Backend trả HTTP 202 sau request B. Resource có thể Ready chưa?
10. Hãy đề xuất negative tests cho wrong audience, cross-tenant scope, stale privilege và retention deny.
11. Portal nên hiển thị thông báo nào tương ứng với AuthN, AuthZ và PolicyDenied?
12. Audit cần lưu những reference nào mà không lưu secret?

### Hướng giải

**AuthN:** Cả bốn có thể cùng từ principal đã đăng nhập, nhưng identity proof không tự phân quyền. Token/session phải đúng issuer/audience, còn hiệu lực và không được lấy thông tin team chỉ từ client payload.

**A:** Nếu role staging bao gồm quyền update compute, AuthZ Allow. Policy kiểm tra quota, rollout, current operation, plan và health conditions; chỉ Ready sau verify.

**B:** Theo giả định hiện tại, user không có entitlement production nên AuthZ Deny. Nếu tổ chức tạo role cho phép **đề nghị** resource prod, AuthZ có thể AllowRequest, nhưng action policy đòi preview, backup, region, network, quota và independent approval. Hai kết quả khác nhau tùy permission contract, không được suy rằng maintainer staging đủ quyền prod.

**C:** Resource có retention/legal hold chưa rõ nên hard guardrail chặn hoặc yêu cầu xác minh ngay cả khi requester có role production. Không xóa dữ liệu để dọn resource khỏi catalog.

**D:** Source service có thể gửi dependency request, nhưng shared customer-db do team data-platform sở hữu; cần target authorization/consent, runtime identity binding và effective permission verification.

**Ngữ cảnh thay đổi:** Nếu user chuyển team trong lúc chờ, operation cần tái kiểm tra quyền/request, plan state và approvals theo policy. Không coi quyết định cũ là quyền không giới hạn.

**Provider 202:** Chỉ là tiếp nhận thao tác. Resource cần đạt backup, private connection, access binding và các điều kiện đã công bố.

**Audit:** principalRef → request/action/resourceRef → AuthZ/policy decision → plan/approval → operation/executor → observed result/catalog. Không ghi raw token hoặc credentials.

## 30. Checklist nghiệm thu chuỗi AuthN–AuthZ–policy

- [ ] Portal, CLI và API phân biệt rõ xác thực, phân quyền và policy action checks.
- [ ] Token/session validation xác minh issuer, client/audience, chữ ký, lifetime và purpose thích hợp.
- [ ] API không mặc định dùng ID token làm access token hoặc tin payload JWT chưa kiểm chữ ký.
- [ ] Internal principalRef bền vững; không dùng email/display name làm nguồn quyền duy nhất.
- [ ] Human principal, CI identity, IaC runner và runtime workload được tách trust boundary.
- [ ] Mỗi action có permission name và phạm vi sản phẩm rõ.
- [ ] ResourceRef/tenant/environment được resolve từ inventory/registry đã xác thực.
- [ ] Role bindings, membership và owner có provenance/version/freshness phù hợp rủi ro.
- [ ] RBAC/ABAC/ownership kết hợp nhất quán, default deny cho quyền thiếu.
- [ ] Không cấp quyền chỉ dựa trên owner/team/role labels do requester tự sửa.
- [ ] Product requester role không tự sinh cloud admin credential.
- [ ] IaC runner chỉ xử lý approved operation với scoped, short-lived execution identity.
- [ ] Action policy kiểm tra security, data class, residency, quota, cost, backup, retention và shared dependencies.
- [ ] Hard guardrails không bị thay bằng approval tùy tiện.
- [ ] Approval gắn target, plan digest, policy, approver, thời hạn và separation of duties khi cần.
- [ ] Plan có state/revision context và được revalidate trước apply.
- [ ] Operation bất đồng bộ có status, idempotency, lock và partial failure handling.
- [ ] API/runner PEP bao phủ portal, CLI, GitOps và các đường nội bộ.
- [ ] Directory hoặc PDP lỗi không mặc định khiến privileged actions fail-open.
- [ ] Role/policy definitions được version hóa, review và kiểm thử regression.
- [ ] Owner transfer, SCIM deactivation, role revoke và token expiry ảnh hưởng quyền hiệu lực.
- [ ] Quyền consumer của shared resource không tự thành quyền owner.
- [ ] Backend 202/apply success không đồng nghĩa resource Ready trước verification.
- [ ] API có reason codes nhất quán, giới hạn thông tin với resource ngoài scope.
- [ ] Audit nối AuthN, AuthZ, policy, plan, approval, execution và observed result.
- [ ] Logs/catalog không chứa raw tokens, cookies, IaC state, credentials hoặc secrets.
- [ ] Tests có token substitution, IDOR, tenant isolation, stale privilege, SoD và retention deny.
- [ ] Dashboard phân tách login, authorization, action policy, approval, execution và verification failures.
- [ ] Developer có đường xin quyền/approval rõ thay vì bypass qua cloud console.
- [ ] Platform/security/domain owners có runbook và lịch rà soát policy.

### Kết luận

**Xác thực, phân quyền và kiểm tra chính sách hành động** là ba câu hỏi liên kết nhưng không thay thế nhau trong Internal Developer Platform. Xác thực trả lời **ai đang gọi**; phân quyền xác định **principal được làm gì trên resource nào**; còn kiểm tra chính sách đánh giá **thao tác cụ thể có thể thực hiện an toàn và đúng quy định trong trạng thái hiện tại hay không**.

Một IDP vận hành như sản phẩm nội bộ cần giữ chuỗi bằng chứng từ SSO/session tới role/ownership, capability/plan, approval, executor và kết quả backend. Khi mỗi bước có trust boundary, guardrails, kiểm tra lại trước apply, audit và trạng thái rõ ràng, developer có thể tự tạo dịch vụ, xin tài nguyên và triển khai theo golden paths mà không được trao quyền cloud quá mức hoặc vô tình vượt qua những điều kiện bảo vệ dữ liệu và vận hành.





