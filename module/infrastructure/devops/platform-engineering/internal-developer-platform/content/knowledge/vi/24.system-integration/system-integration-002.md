# Xác định nguồn có thẩm quyền cho danh tính, catalog và trạng thái triển khai

Khi xây dựng **Internal Developer Platform (IDP)**, một trải nghiệm tự phục vụ có vẻ đơn giản — đăng nhập, chọn dịch vụ trong catalog, bấm **Deploy** rồi xem trạng thái — thực chất phải kết hợp thông tin từ nhiều hệ thống. Nhà cung cấp danh tính (Identity Provider, IdP) biết ai đang đăng nhập; hệ thống quản trị nhân sự hoặc directory có thể biết một nhân sự còn hoạt động hay không; service catalog lưu ai sở hữu dịch vụ; Git lưu cấu hình mong muốn; CI ghi kết quả build; container registry giữ artifact; Kubernetes hoặc cloud API cho biết tài nguyên thực đang tồn tại và khỏe đến đâu.

Rủi ro xuất hiện khi các bản sao dữ liệu mâu thuẫn. Catalog ghi `orders-api` thuộc team A, còn một tệp trong repository ghi team B. Portal nói lần deploy mới đã thành công vì pipeline chạy xong, nhưng cluster vẫn phục vụ image cũ. Token đăng nhập còn hiệu lực một thời gian sau khi quyền production bị thu hồi. Một callback từ hệ thống bên ngoài báo resource `Ready` nhưng thuộc revision đã bị thay thế.

Nếu IDP chọn “giá trị mới nhất nhận được” mà không xác định **ai có quyền quyết định giá trị đó**, nó có thể cấp quyền sai, ghi đè metadata sở hữu, báo trạng thái sai hoặc sửa hạ tầng dựa trên nguồn không đáng tin.

Bài học thuộc chương **Tích hợp hệ thống** trong mô-đun `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. Mục tiêu là thiết kế IDP **như một sản phẩm nội bộ** giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua golden paths chuẩn; kết hợp **service catalog, template, self-service API, policy guardrails, vận hành và đo trải nghiệm developer** trên cơ sở những ranh giới thẩm quyền có thể kiểm chứng.

> **Ý chính:** nguồn có thẩm quyền (*authoritative source*) không nhất thiết là nơi hiển thị dữ liệu nhanh nhất hoặc nơi phát sự kiện mới nhất. Nó là nơi được **giao quyền xác định một sự thật cụ thể**, kèm phạm vi, phiên bản, quy tắc thay đổi và đường kiểm chứng. Cần xác định thẩm quyền **theo thực thể và thuộc tính**, không chỉ theo tên hệ thống.

## 1. Nguồn có thẩm quyền khác kho lưu trữ và bản sao đọc

Ba khái niệm thường bị gộp thành “source of truth”:

| Khái niệm | Chức năng | Ví dụ trong IDP |
| --- | --- | --- |
| **Authoritative source** | Có quyền xác định hoặc phê duyệt giá trị của một thuộc tính | Directory/IdP xác nhận membership; catalog xác nhận service owner; GitOps repo xác định desired image |
| **System of record** | Ghi nhận giao dịch/lịch sử chính thức cho một nghiệp vụ | HRIS cho employment lifecycle; release registry cho lịch sử promotion |
| **Projection/cache/index** | Bản sao tối ưu cho tìm kiếm, hiển thị và liên kết | Portal search index, catalog UI cache, dashboard deploy status |
| **Observed system** | Cung cấp bằng chứng trạng thái thực của tài nguyên | Kubernetes API cho Pod/Deployment; cloud provider cho database |
| **Event producer** | Phát tín hiệu một thay đổi hoặc một sự kiện đã xảy ra | Webhook CI, sự kiện catalog, Kubernetes watch |
| **Decision authority** | Đánh giá chính sách trên bối cảnh và dữ kiện hiện hành | Policy decision point (PDP) của IDP |

Một hệ thống có thể đảm nhận nhiều vai trò, nhưng **không đồng nghĩa các vai trò có cùng bảo đảm**. Ví dụ catalog có thể là nguồn có thẩm quyền về `service.ownerTeamId`, nhưng chỉ chứa **projection** về `deployment.currentImage`; nó không thể thay thế việc đọc trạng thái thực từ Kubernetes.

### Năm câu hỏi để chỉ định thẩm quyền

Với mỗi trường dữ liệu cần hiển thị hoặc sử dụng để ra quyết định, hãy ghi rõ:

1. **Ai được phép thay đổi?** Người dùng, team owner, hệ thống quản trị, controller hay workflow đã được duyệt?
2. **Thay đổi ở đâu là quyết định chính thức?** Một giao dịch trong catalog, một commit được merge, một quyết định policy hoặc một resource version?
3. **Đọc ở đâu để xác minh?** API authoritative, replica có freshness guarantee hay một hệ thống quan sát thực?
4. **Xử lý bất đồng thế nào?** Source version, compare-and-set, quy trình review, quarantine hay manual resolution?
5. **Điều gì xảy ra khi nguồn không truy cập được?** Đọc cache kèm cảnh báo, chặn quyền đặc biệt, hay đợi và retry?

Nếu không thể trả lời năm câu hỏi này, việc đồng bộ dữ liệu giữa các hệ thống sẽ dễ biến thành một cuộc cạnh tranh “ai ghi cuối cùng thắng” không kiểm soát.

## 2. Tình huống xuyên suốt: Deploy một service có nhiều nguồn dữ liệu

Giả sử developer yêu cầu deploy `orders-api` lên môi trường `production`:

| Thông tin cần dùng | Nguồn/cơ quan quyết định phù hợp | Điểm phải đối chiếu |
| --- | --- | --- |
| Người gọi là ai? | Identity provider phát token, có xác thực issuer/audience | `issuer + subject`, token validity và thời gian |
| Người đó còn quyền deploy production? | Hệ thống policy/authorization hiện hành, dùng group/entitlement đã xác minh | Approval, service owner, environment, quyền đã thu hồi |
| Service này thuộc team nào? | Service catalog với ownership governance | `serviceId → ownerTeamId` ổn định |
| Team có những service/resources nào? | Catalog liên kết resource registry | Không tin label tự khai của caller |
| Image nào đã build và kiểm chứng? | CI/build attestations + container registry | Immutable digest, provenance, scan/policy |
| Image nào **được mong muốn** ở prod? | GitOps repo/CRD hoặc release desired-state store được chỉ định | Approved commit/generation |
| Cluster đang chạy image nào? | Kubernetes API/controller status | Pod/ReplicaSet/Deployment, generation, digest |
| Ứng dụng có thật sự Ready? | Kubernetes conditions + probe phù hợp hợp đồng | Revision hiện hành, replicas/endpoint |
| Portal hiển thị gì? | Projection tổng hợp có source/time/version | Không gọi pipeline `green` là deployment `Ready` |

~~~mermaid
flowchart TD
    DEV["Developer đăng nhập và yêu cầu Deploy"] --> API["IDP self-service API"]
    IDP["Identity provider / directory"] --> AUTH["Authentication + subject"]
    API --> AUTH
    CAT[("Service catalog: owner và service identity")] --> PDP["Policy decision"]
    AUTH --> PDP
    API --> PDP
    PDP -->|Allow theo scope| WF["Release workflow"]
    CI["CI + registry: artifact digest"] --> WF
    WF --> DS[("Desired deployment revision: Git/CRD")]
    DS --> CTRL["GitOps / Kubernetes controller"]
    CTRL --> CL["Cluster và workload"]
    CL --> OBS["Observed state + health"]
    DS --> REC["Status reconciler"]
    OBS --> REC
    CAT --> REC
    REC --> UI["Portal: desired vs observed vs verified"]
~~~

Điểm mấu chốt là **không có một thành phần nào là nguồn duy nhất cho tất cả câu hỏi**. API IDP nên tổng hợp các câu trả lời, nhưng phải giữ thẩm quyền và phiên bản của từng câu để không biến kết quả tổng hợp thành một nguồn sự thật mới không được quản trị.

## 3. Lập ma trận thẩm quyền ở cấp thuộc tính

Một bản thiết kế có thể bắt đầu bằng **authority matrix**. Đây là hợp đồng tổ chức/kỹ thuật, không phải danh sách endpoint:

| Thực thể / thuộc tính | Nguồn có thẩm quyền | Bản sao/consumer | Cách thay đổi hợp lệ |
| --- | --- | --- | --- |
| Person employment status | HRIS hoặc nguồn nhân sự được tổ chức chỉ định | IdP/directory, onboarding | Quy trình nhân sự; không sửa từ portal IDP |
| Login subject / authentication | IdP theo issuer cụ thể | IDP API, gateway | Quản trị danh tính, token/session lifecycle |
| Team/group membership | Directory/IdP hoặc IAM governance theo tổ chức | Policy cache, catalog projection | Group management/SCIM với audit |
| Service canonical ID | Catalog registry | Template, CI, observability | Catalog create/update theo governance |
| Service owner | Catalog governance hoặc Git metadata **nếu được chỉ định là nguồn** | Policy, portal, inventory | Quy trình transfer ownership |
| Template approved revision | Template registry/Git repository được quản trị | Workflow/job snapshot | Review/merge và policy |
| Build artifact digest | Container registry và CI provenance | Release workflow, deployments | Pipeline được tin cậy xuất bản artifact |
| Release approval | Release/change management system | Policy, job store | Quy trình phê duyệt có thời hạn/phạm vi |
| Desired deployment config | GitOps main/release branch hoặc CRD/API desired store | GitOps/controller, portal | PR/merge hoặc CAS cập nhật desired generation |
| Actual Deployment/Pod state | Kubernetes API/controller status | Reconciler, dashboard | Controller/watch/read; không tự ghi status từ portal |
| Database actual state | Cloud provider resource API | Inventory, workflow verifier | Provider lifecycle/observe |
| Resource logical owner mapping | Catalog + resource registry với governance | Worker, cleanup, policy | Managed provisioning/adoption/transfer |
| Policy rules | Policy repository/service được quản trị | PDP và workers | Review/version/rollout policy |
| Current permission decision | PDP trên context hiện hành | API admission, worker | Đánh giá, không copy `ALLOW` mãi mãi |
| Secret value | Secret manager hoặc vault được phân quyền | Workload theo scope | Rotate/revoke qua nguồn quản trị |
| Job progress / attempts | Durable workflow/job store | Portal, metrics | Conditional transition theo attempt/version |

**Không có một ma trận chung áp dụng cho mọi doanh nghiệp.** Ví dụ một tổ chức quản lý catalog owner từ tệp `catalog-info.yaml` trong Git; tổ chức khác cho phép cập nhật qua portal và lưu catalog database là nguồn chính. Phải **chọn một nơi ghi chính cho từng trường**, giải thích cơ chế review rồi kiểm thử đồng bộ theo lựa chọn đó.

### Mẫu authority contract

~~~yaml
# Schema minh họa, không phải định dạng bắt buộc của Backstage/SCIM/GitOps.
authorityContracts:
  - field: service.ownerTeamId
    authority: catalog-governance
    key: [tenantId, serviceId]
    writePath: catalog-reviewed-change
    readPath: catalog-authoritative-api
    projectionConsumers: [idp-portal, policy-cache, resource-inventory]
    conflictPolicy: reject-stale-version
    evidence: [catalogRevision, changedBy, approvedAt]

  - field: deployment.desiredImageDigest
    authority: gitops-approved-revision
    key: [serviceId, environment]
    writePath: reviewed-git-commit
    readPath: gitops-desired-state
    projectionConsumers: [deployment-dashboard, release-workflow]
    conflictPolicy: generation-or-commit-precondition
    evidence: [commitSha, desiredGeneration, releaseId]

  - field: deployment.actualReadiness
    authority: kubernetes-observation
    key: [clusterId, namespace, deploymentUid]
    readPath: kubernetes-api
    projectionConsumers: [idp-portal, slo-metrics]
    conflictPolicy: reject-stale-observation
    evidence: [resourceVersion, observedGeneration, observedAt]
~~~

Tập trường trên giúp review kiến trúc và onboarding adapter mới; nó không cần là một cấu hình runtime duy nhất. Quan trọng là **ai có thẩm quyền quyết định, ai chỉ sao chép, và cách chứng minh giá trị đang dùng còn hợp lệ**.

## 4. Danh tính con người: HRIS, directory và IdP có trách nhiệm khác nhau

Trong nhiều tổ chức, dữ liệu con người đi qua các tầng:

~~~mermaid
flowchart LR
    HR["HRIS: vòng đời nhân sự"] --> DIR["Directory / identity governance"]
    DIR --> IDP["IdP: tài khoản, group, authentication"]
    IDP --> TOKEN["OIDC/SAML token / session"]
    TOKEN --> API["IDP API"]
    DIR --> PDP["Entitlement/group inputs"]
    API --> PDP
    CAT["Service catalog owner mapping"] --> PDP
    PDP --> DEC["Quyết định quyền theo service/env/action"]
~~~

Tuy nhiên phải **xác định theo hệ thống thực tế của tổ chức**:

- HRIS thường có thẩm quyền về thông tin tuyển dụng/nghỉ việc và một số thông tin nhân sự, **không nhất thiết** là nơi cấp role kỹ thuật cho production.
- Directory/identity governance có thể quản lý vòng đời account và membership; một số group được cấp quyền bởi quản trị team hoặc qua approval workflow.
- IdP có thẩm quyền về **xác thực token/session mà nó phát hành**, không tự biết owner của một service trong catalog trừ khi có đồng bộ đáng tin.
- Policy engine có thẩm quyền về **quyết định cho phép thao tác trong một ngữ cảnh**, chứ không thay đổi bản chất danh tính hoặc ownership.

### Định danh ổn định, không dùng email làm khóa chính

Một email có thể thay đổi do đổi tên, đổi domain, merge công ty hoặc tái sử dụng. Không nên lưu:

~~~text
service.owner = "alice@example.com"
authorization: "email == ownerEmail"
~~~

Thay vào đó, dùng cặp `(issuer, subject)` từ IdP hoặc một **canonical principal ID** được tổ chức cấp, kèm bảng ánh xạ rõ ràng. Với OIDC, `sub` chỉ có ngữ nghĩa duy nhất trong phạm vi `iss`; một IdP có thể có pairwise subjects khác nhau giữa clients. Không được giả định `sub` ở hai issuer bằng nhau tức là cùng người.

~~~json
{
  "principal": {
    "issuer": "https://identity.example.internal",
    "subject": "00u-user-419",
    "canonicalPrincipalId": "person-419",
    "type": "HUMAN"
  },
  "display": {
    "name": "Người dùng nội bộ",
    "email": "alias@example.internal"
  },
  "provenance": {
    "source": "identity-directory",
    "lastSyncedAt": "2026-12-01T08:00:00Z"
  }
}
~~~

Đây là **dữ liệu minh họa**. `canonicalPrincipalId` phải được tạo và liên kết bởi một quy trình quản trị đáng tin; không lấy email rồi hash và coi đó là canonical identity bất biến. Tên/email là thuộc tính hiển thị, không nên là duy nhất căn cứ phân quyền.

### Phân biệt bốn loại định danh

| Loại | Ví dụ | Dùng cho |
| --- | --- | --- |
| Human principal | `person-419` | Actor yêu cầu/approve, audit |
| Team/group | `team-payments` | Ownership, delegation, entitlements |
| Service identity | `service:orders-api` | Resource mapping/công khai dịch vụ |
| Workload principal | ServiceAccount/workload identity của worker | Quyền gọi API cloud/Kubernetes thực tế |

Một developer bấm Deploy dưới identity con người, nhưng worker thực thi bằng workload identity đã ràng buộc scope. **Không được đồng nhất quyền của workload với quyền của người yêu cầu.** IDP phải kiểm tra cả user authorization và worker scope; token workload có quyền cao không biến một request trái policy thành hợp lệ.

## 5. Quyền thao tác không thể suy trực tiếp từ một group claim

Việc người dùng thuộc group `team-payments` có thể là điều kiện cần để deploy `orders-api`, nhưng không nhất thiết đủ. Production còn có thể yêu cầu:

- Service thật sự thuộc group đó trong catalog đang được quản trị.
- Người dùng có entitlement `deploy-production` hoặc role tương ứng.
- Release artifact được build từ source và pipeline được phê duyệt.
- Change window/approval còn hiệu lực.
- Không có freeze hoặc security policy đang chặn.
- Môi trường/account mapping chính xác.
- Operation không bị cancel hoặc desired revision đã bị supersede.

Một quyết định policy nên dựa trên tập context có nguồn rõ:

~~~json
{
  "subject": "person-419",
  "action": "DEPLOY",
  "resource": {
    "tenantId": "tenant-a",
    "serviceId": "orders-api",
    "environment": "production"
  },
  "facts": {
    "identityMembershipRevision": "dir-r105",
    "catalogOwnershipRevision": "cat-r82",
    "releaseApprovalId": "approval-718",
    "desiredRevision": "release-143"
  },
  "decision": "ALLOW",
  "policyVersion": "deploy-policy-v9",
  "evaluatedAt": "2026-12-01T08:05:00Z"
}
~~~

Đây là model minh họa; không nhất thiết PDP trả mọi trường trên. Tuy nhiên việc lưu `policyVersion`, nguồn/ràng buộc và thời điểm sẽ giúp kiểm toán “vì sao một request từng được phép”.

**Không lưu một quyết định `ALLOW` từ admission rồi dùng vô hạn.** Khi worker bắt đầu side effect sau hàng giờ chờ, cần kiểm lại những điều kiện nhạy cảm như owner, entitlement, approval và policy hiện tại. Nếu không thể xác minh, tác động đặc quyền nên **fail closed** hoặc đợi theo hợp đồng, không biến cache hết hạn thành quyền.

## 6. Đồng bộ identity qua SCIM, directory events và token claims

Identity data có thể được cấp phát qua **SCIM** (đồng bộ user/group), webhook quản trị, directory API, hoặc đọc claims tại thời điểm login. Mỗi đường có độ trễ và rủi ro khác nhau.

| Cơ chế | Phù hợp | Điều phải phòng |
| --- | --- | --- |
| SCIM provisioning/deprovisioning | Tạo/disable account, đồng bộ group | Event đến trễ, duplicate, thiếu mapping ID |
| OIDC token claims | Xác thực và vài claim tại thời điểm phát token | Claim có thể cũ đến khi token hết hạn |
| Directory lookup | Kiểm membership hiện hành khi cần | Outage/latency/rate limit |
| Event-driven identity projection | Tìm kiếm nhanh, prefill UI | Cần version, event replay và resync |
| Periodic reconciliation | Phát hiện event mất và drift | Tránh ghi đè dựa trên snapshot cũ |

**SCIM là giao thức đồng bộ danh tính, không phải bảo đảm mọi hệ thống nhận cập nhật đồng thời.** Khi quyền bị thu hồi, phải xem xét:
- Cửa sổ hiệu lực của token đã phát;
- Chính sách session revocation;
- Cache policy/group membership của IDP;
- Các approval hoặc job đang chờ;
- Credential workload/service account độc lập;
- Quyền còn tồn tại tại Git/CI/cloud nếu có provisioning riêng.

Một nhân viên bị disable trong directory không tự động chứng minh một access token còn sống đã bị vô hiệu tức thì; các hệ thống downstream cần TTL, revocation, short-lived credential hoặc bước kiểm quyền bổ sung phù hợp mức rủi ro.

### Khi thông tin đồng bộ mâu thuẫn

Ví dụ:
- Directory API cho thấy user không còn trong group.
- Token phát 40 phút trước vẫn chứa group cũ.
- Catalog projection chưa nhận owner change event.

Với thao tác production có rủi ro, không chọn “token có group nên cho qua”. PDP cần dùng chính sách **freshness và authoritative lookup** được định nghĩa; nếu lookup hiện hành không thực hiện được, quyết định deny/defer theo risk tier. Với việc chỉ hiển thị tên team, cache cũ có thể tạm dùng nếu được đánh dấu `stale` và không cấp quyền từ đó.

## 7. Catalog: thẩm quyền về service identity và ownership

Service catalog là trục liên kết **dịch vụ – nhóm sở hữu – repository – runtime – tài nguyên – API – documentation**. Nhưng catalog không tự động có thẩm quyền với mọi trường mà nó lưu.

Một entity mẫu:

~~~yaml
# Ví dụ mô hình catalog entity, không bắt buộc là schema của sản phẩm cụ thể.
apiVersion: internal.platform/v1
kind: Component
metadata:
  name: orders-api
  namespace: tenant-a
  annotations:
    git.repository: "git://source.example.internal/payments/orders-api"
spec:
  type: service
  lifecycle: production
  ownerTeamId: team-payments
  systemId: commerce-platform
  repositoryRef: repo-uid-123
  runtimeRefs:
    - clusterId: prod-cluster-a
      namespace: payments
      resourceUid: deployment-uid-456
~~~

Với kiến trúc này, cần chọn thẩm quyền cho từng phần:

- `serviceId`: catalog cấp và giữ ổn định, không suy ngẫu nhiên từ URL repo mỗi lần.
- `ownerTeamId`: quản trị catalog hoặc một tệp Git **được chọn làm nguồn chính**.
- `repositoryRef`: liên kết đã xác minh với Git provider; catalog có thể quản lý mapping, nhưng Git API xác minh repo thực.
- `runtimeRefs`: resource registry/control plane ghi nhận association; Kubernetes xác minh UID và trạng thái runtime.
- `lifecycle`: quy trình governance, không được tự đánh “production” chỉ vì thấy Deployment trong cluster prod.

### Service ID ổn định quan trọng hơn display name

Nếu service được đổi tên từ `orders-api` thành `checkout-api`, không nên tạo một service mới về mặt identity rồi làm mất lịch sử deploy/ownership. Dùng **canonical service ID bất biến** hoặc cơ chế alias/migration có audit; tên hiển thị và URL repo có thể thay đổi.

Mọi resource ref phải được **namespace bởi tenant và provider scope**: `team-a/orders-api` và `team-b/orders-api` không phải cùng entity chỉ vì display name giống nhau.

## 8. Catalog từ Git hay catalog từ database: chọn một đường ghi chính

Hai mô hình thường gặp:

### Mô hình A — Git metadata là nguồn có thẩm quyền

~~~mermaid
flowchart LR
    G["Reviewed metadata in Git"] --> ING["Catalog ingestion"]
    ING --> DB[("Catalog read model")]
    DB --> UI["Portal/search"]
    DB --> PDP["Policy read projection"]
    UI -->|Change request| PR["PR / review"]
    PR --> G
~~~

Ưu điểm: audit qua commit, review cùng code, declarative state. Nhược điểm: thay owner cần PR; đồng bộ có độ trễ; metadata trong nhiều repo cần chuẩn hóa và governance; ai có quyền merge metadata phải được kiểm soát.

Trong mô hình này, portal **không** nên sửa thẳng `ownerTeamId` trong database catalog rồi sau đó bị importer Git ghi đè. Portal tạo change request/PR, trạng thái hiển thị là `PENDING` đến khi commit được duyệt và ingestion hội tụ.

### Mô hình B — Catalog API/database là nguồn có thẩm quyền

~~~mermaid
flowchart LR
    UI["Portal/API"] --> GOV["Catalog governance + authz"]
    GOV --> DB[("Catalog authoritative DB")]
    DB --> EVT["Outbox/entity changed event"]
    EVT --> G["Git metadata projection nếu cần"]
    EVT --> SEA["Search index/projections"]
    DB --> PDP["Policy read API"]
~~~

Ưu điểm: thay đổi qua workflow giao dịch có cấu trúc, trải nghiệm UI nhanh. Nhược điểm: phải có audit, review, idempotency và quản lý projection; Git file nếu còn tồn tại phải có cơ chế phân biệt được **generated/projection**, không phải một writer độc lập.

**Quy tắc:** hai mô hình đều có thể đúng; sai là để Git importer và portal API **cùng có quyền chỉnh cùng field theo những nguồn không điều phối**. Nếu tổ chức cần nhiều nơi khởi tạo thay đổi, chúng vẫn phải đi qua **một quy trình commit authoritative**.

## 9. Ownership không chỉ là một nhãn: transfer, orphan và accountability

Ownership có thể thay đổi khi tái tổ chức. Một service được bàn giao từ team A sang team B không nên chỉ đổi chuỗi `ownerTeamId` rồi bỏ quên tài nguyên, quyền cloud, on-call và các workflow đang chờ.

Một quy trình transfer có thể gồm:

1. Kiểm tra service canonical ID và owner hiện hành.
2. Xác minh team B tồn tại trong nguồn danh tính/organization được tin cậy.
3. Có approval của owner/authority được quy định.
4. Đổi ownership trong **nguồn chính**, tạo revision mới.
5. Đồng bộ quyền Git/CI, cloud IAM, Kubernetes namespace binding, alerting/on-call và inventory theo kế hoạch.
6. Đối soát những bước chưa hoàn tất và pending operations; ngăn worker cũ với policy context trước transfer thực thi trái quyền.
7. Xác minh hiệu lực và cung cấp audit liên kết revision/approval/actor.
8. Nếu một phần đồng bộ thất bại, ghi `TRANSFER_IN_PROGRESS/PARTIAL` thay vì báo hoàn tất.

~~~mermaid
stateDiagram-v2
    [*] --> OWNED_BY_A
    OWNED_BY_A --> TRANSFER_PENDING: Bắt đầu yêu cầu chuyển
    TRANSFER_PENDING --> APPROVED: Xác nhận đủ quyền
    APPROVED --> REBINDING: Commit catalog revision và đồng bộ
    REBINDING --> OWNED_BY_B: Các ràng buộc bắt buộc đã xác minh
    REBINDING --> TRANSFER_PARTIAL: Một hệ thống chưa hội tụ
    TRANSFER_PARTIAL --> REBINDING: Reconcile / sửa lỗi
    TRANSFER_PENDING --> REJECTED: Không đủ quyền hoặc điều kiện
~~~

Không tự gán các resource không rõ owner cho team đang nhìn thấy chúng trên portal. **Orphan** cần điều tra, đối chiếu provider identity, catalog history, operation journal và retention trước khi adoption hoặc cleanup.

## 10. Desired deployment state: GitOps, CRD hay release store?

Một IDP có thể sử dụng một trong các phương án sau làm **nguồn có thẩm quyền cho desired deployment**:

| Lựa chọn | Điểm commit authoritative | Cơ chế quan sát |
| --- | --- | --- |
| GitOps repository | Merge/commit vào branch/path đã được bảo vệ | Git revision + GitOps controller sync |
| Kubernetes CRD desired state | API write được phê duyệt kèm resourceVersion/generation | CRD status/observedGeneration và workload |
| Release/config database | Transaction/CAS cập nhật desired release | Controller đọc revision rồi reconcile xuống cluster |
| Deployment service riêng | API release có revision/approval rõ | Deployment engine và runtime observers |

Không nhất thiết Git luôn là nguồn chính. Nhưng **một trường/tài nguyên phải có một writer authority rõ tại một thời điểm**. Ví dụ:
- Nếu Git là desired source, portal/CI cập nhật qua PR/commit; worker không patch trực tiếp cùng `spec.image` rồi mong GitOps tự hiểu.
- Nếu CRD là desired source, các Git manifests liên quan phải được coi là projection hoặc do một pipeline duy nhất áp; tránh hai controller giằng co.
- Nếu release store là nguồn chính, cần durable reconciliation và revision ordering để đáp ứng trạng thái sau restart.

### Desired vs applied vs observed vs healthy

| Cấp | Nội dung | Câu hỏi |
| --- | --- | --- |
| `DESIRED` | Revision đã được duyệt và commit ở nguồn chính | Muốn chạy image gì? |
| `SUBMITTED/APPLIED` | Controller/cluster đã nhận desired revision | Cấu hình đã đến hệ thống đích chưa? |
| `OBSERVED` | Controller thấy generation/revision nào | Thay đổi đã được quan sát chưa? |
| `READY` | Tài nguyên của revision mong muốn đạt tiêu chí | Workload đã sẵn sàng theo contract chưa? |
| `HEALTHY` | Tình trạng sử dụng trong thời gian tiếp theo | Ứng dụng hiện đang khỏe không? |
| `DEGRADED/DRIFTED` | Runtime lệch desired/health | Cần sửa hoặc can thiệp gì? |

**CI pipeline thành công không chứng minh production đã deploy.** CI có thể build image và tạo release candidate, nhưng chỉ authority của desired state xác nhận bản nào được chọn để rollout, và chỉ runtime observer xác nhận thực tế đang chạy/Ready.

## 11. CI, artifact registry và release approvals có thẩm quyền khác nhau

Một golden path an toàn thường gồm:

~~~mermaid
flowchart LR
    SRC["Source Git commit"] --> BUILD["CI build/test"]
    BUILD --> REG[("Artifact registry: immutable digest")]
    BUILD --> AT["Provenance / attestations"]
    REG --> VERIFY["Artifact policy / signature verification"]
    AT --> VERIFY
    VERIFY --> APP["Approval / release authority"]
    APP --> DS[("Desired deployment revision")]
    DS --> CTRL["Deploy controller"]
    CTRL --> K8S["Runtime"]
    K8S --> STATUS["Observed status"]
~~~

**Phân tách:**
- Source repository ghi commit nguồn.
- CI chứng minh pipeline nào chạy, test nào đạt và artifact nào được tạo theo quy trình tin cậy.
- Registry giữ **artifact digest/bytes**, không tự quyết định artifact được phép deploy production.
- Policy/approval quyết định release candidate có hợp lệ cho một môi trường.
- Desired-state authority quyết định revision nào **được yêu cầu triển khai**.
- Runtime observer xác minh revision/image nào **đang chạy**.

Nên dùng image digest bất biến thay vì chỉ tag `latest`. Tag có thể được trỏ lại; artifact được xác minh phải liên kết với digest, provenance và policy. Một webhook `BuildSucceeded` phải được liên kết với đúng build/run, commit và digest, không chỉ service name. Không tin payload báo `productionReady=true` từ một CI job không được xác thực và không có quan hệ release approval.

### Release ID khác deployment revision

Một release candidate có thể được promote lần lượt qua dev, staging và production. Mỗi environment có **desired revision** và lịch sử riêng. Không dùng một timestamp “release mới nhất toàn hệ thống” để suy ra mọi môi trường đã cập nhật.

## 12. Trạng thái triển khai thực: Kubernetes là nguồn quan sát, không phải mọi sự thật

Trong Kubernetes, trạng thái thực có nhiều tầng:

- `Deployment.spec`: cấu hình đã lưu trong API;
- `metadata.generation`: thế hệ spec tại resource;
- `status.observedGeneration`: thế hệ controller đã quan sát;
- `updatedReplicas, readyReplicas, availableReplicas` và conditions;
- ReplicaSet/Pod status: revision, image và readiness thực;
- Service/Ingress/DNS/TLS: khả năng truy cập tùy lời hứa của IDP.

Ví dụ snapshot **rút gọn**:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  namespace: payments
  name: orders-api
  uid: deployment-uid-456
  generation: 23
spec:
  replicas: 3
  template:
    spec:
      containers:
        - name: app
          image: registry.example.internal/orders@sha256:<digest-B>
status:
  observedGeneration: 23
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
~~~

Các trường này là bằng chứng hữu ích, nhưng **không đủ cho mọi completion contract**. Deployment có ba Pod Ready vẫn có thể có Ingress cấu hình sai hoặc một ReplicaSet cũ chưa được thay thế hoàn toàn. Cần đối chiếu đúng revision/image và điều kiện rollout theo Kubernetes API thực tế, cộng health của endpoint nếu golden path hứa URL dùng được.

### Status của Kubernetes có tính thời điểm

Nếu job deploy được xác minh `Ready` lúc 09:00 rồi tới 09:30 Pod `CrashLoopBackOff`, có hai sự thật:

1. **Job deploy đã đạt điều kiện kết thúc ở 09:00** — lịch sử operation cần được giữ.
2. **Workload hiện suy giảm ở 09:30** — lifecycle/health projection cần cập nhật mới.

Không sửa lịch sử thành “job chưa từng thành công”. Portal nên hiển thị **last verified at** và **current health** riêng, với nguồn và độ mới của quan sát.

## 13. Resource inventory khác runtime state và service catalog

Một cloud API có thẩm quyền về **resource tồn tại và thuộc account/region nào**, nhưng IDP cần biết resource đó được cấp cho service/tenant nào theo governance. Một resource registry/inventory có thể liên kết:

~~~json
{
  "resourceKey": "tenant-a/orders-api/prod/database",
  "serviceId": "orders-api",
  "ownerTeamId": "team-payments",
  "providerScope": {
    "provider": "cloud-a",
    "account": "prod-account-1",
    "region": "region-1"
  },
  "resourceRef": {
    "providerResourceId": "db-uid-219",
    "resourceType": "ManagedPostgres"
  },
  "managedByOperation": "op-719",
  "desiredProfile": "postgres-ha-v3",
  "observedState": "AVAILABLE",
  "observedAt": "2026-12-01T09:00:00Z",
  "catalogOwnerRevision": "cat-r82"
}
~~~

Đây là schema minh họa. **Resource ID/UID** thường đáng tin hơn tên hiển thị. Khi tài nguyên bị xóa rồi một tài nguyên mới dùng lại cùng tên, callback và cleanup cũ **không** được nhận resource mới là resource cũ.

| Bản ghi | Thẩm quyền chính |
| --- | --- |
| Catalog entity | Service identity và ownership |
| Resource registry | Liên kết resource logic ↔ provider resource ↔ operation |
| Cloud/Kubernetes API | Tài nguyên thực đang có và trạng thái ở thời điểm quan sát |
| Desired-state store | Cấu hình tài nguyên cần hội tụ |
| Job/effect journal | Thao tác nào đã gửi, có evidence gì, attempt nào sở hữu |
| Audit/event log | Ai đã đổi gì và khi nào trong phạm vi tương ứng |

**Không xóa một database chỉ vì catalog entry biến mất.** Catalog là nguồn governance; database tồn tại và dữ liệu/retention phải được xác minh với provider. Cleanup cần policy, owner, resource UID, backup và active consumers, không chỉ dựa trên việc tìm tên không còn trong catalog.

## 14. Authority mapping cần một mô hình khóa liên kết chuẩn

Kết nối các hệ thống bằng các trường `name` không đủ. IDP nên định nghĩa các khóa:

| Khóa | Phạm vi/ý nghĩa |
| --- | --- |
| `principalId` / `(issuer, sub)` | Human/workload actor đã xác minh |
| `teamId` | Nhóm canonical được quản trị |
| `tenantId` | Phạm vi cách ly dữ liệu và quyền |
| `serviceId` | Service canonical, ổn định qua đổi tên |
| `environmentId` | Môi trường có policy và provider bindings |
| `operationId` | Một yêu cầu self-service |
| `releaseId` | Artifact/release candidate được duyệt |
| `desiredRevision` | Phiên bản cấu hình mong muốn cho một service/env |
| `providerRequestId` | Lệnh bất đồng bộ ở hệ thống đích |
| `providerResourceId`/`resourceUid` | Tài nguyên vật lý đã được quan sát |
| `correlationId` | Liên kết logs/traces/events, không phải khóa authz |

Một record liên kết có thể là:

~~~json
{
  "tenantId": "tenant-a",
  "serviceId": "orders-api",
  "environmentId": "production",
  "desiredRevision": "release-143",
  "resource": {
    "clusterId": "prod-cluster-a",
    "namespace": "payments",
    "kind": "Deployment",
    "name": "orders-api",
    "uid": "deployment-uid-456"
  },
  "catalogOwnershipRevision": "cat-r82",
  "lastObservedAt": "2026-12-01T09:10:00Z"
}
~~~

**Các quan hệ phải được xác minh khi tạo và khi thay đổi ownership.** Không cho một client gửi `teamId` hoặc `clusterId` tùy ý rồi khiến IDP dùng workload credential có quyền cao ghi vào tài nguyên ngoài phạm vi.

## 15. Một kiến trúc đồng bộ: authority APIs, events, projections và reconciler

IDP có thể đọc trực tiếp mọi nguồn ở mọi request, nhưng cách này có latency cao và phụ thuộc thời gian chạy của nhiều hệ thống. Có thể dùng **projection** để portal tìm kiếm nhanh, nhưng phải có đường trở về authority khi cần quyết định an toàn.

~~~mermaid
flowchart TD
    ID["IdP / directory authoritative"] --> IE["Identity events / SCIM"]
    CAT["Catalog authoritative"] --> CE["Catalog outbox/events"]
    GIT["Git desired state"] --> GE["Approved revision events"]
    K8S["Kubernetes runtime"] --> KE["Watch / observations"]
    CLOUD["Cloud resources"] --> PE["Provider events / inventory scans"]
    IE --> ING["Validate + normalize + dedup"]
    CE --> ING
    GE --> ING
    KE --> ING
    PE --> ING
    ING --> PR[("IDP projections + provenance")]
    PR --> UI["Portal/search/status APIs"]
    PR --> REC["Reconciliation scheduler"]
    REC --> ID
    REC --> CAT
    REC --> GIT
    REC --> K8S
    REC --> CLOUD
    REC --> AUD["Drift / conflicts / audit"]
~~~

Thiết kế ingestion nên có:

1. **Source binding**: sự kiện xuất phát từ hệ thống đáng tin nào, cho tenant/account nào?
2. **Schema/version**: payload có thể giải mã và hiểu được không?
3. **Identity correlation**: event thuộc user/service/resource UID nào?
4. **Deduplication**: `source + eventId` và semantic dedup khi cần.
5. **Ordering**: sequence/generation **trong phạm vi aggregate**; không giả định thứ tự toàn cục.
6. **Freshness**: thời điểm nguồn quan sát/commit và thời điểm projection nhận.
7. **Conflict rules**: chỉ source được giao thẩm quyền mới được ghi thuộc tính tương ứng.
8. **Resync**: nếu bỏ lỡ event hoặc callback bị duplicate/out-of-order, đọc lại authority.
9. **Audit**: ghi quyết định áp, bỏ qua hoặc quarantine, không chỉ ghi raw webhook.

### Event thường là tín hiệu thay đổi, không phải giá trị authoritative vĩnh viễn

Một event `ServiceOwnerChanged` có thể giúp cập nhật nhanh cache, nhưng nếu event đến muộn sau một owner change khác, **không** được ghi đè bằng giá trị cũ. Với dữ liệu có revision tin cậy, chỉ áp revision phù hợp; với dữ liệu không có reliable ordering, event nên **đánh thức reconciler** đọc latest state từ authority.

## 16. Projection: lưu provenance, revision và độ mới dữ liệu

Bản sao đọc phải giữ metadata đủ để đánh giá độ tin cậy:

~~~sql
-- PostgreSQL minh họa; cần tenant isolation, indexes và audit.
CREATE TABLE authoritative_projections (
    tenant_id         TEXT NOT NULL,
    entity_type       TEXT NOT NULL,
    entity_id         TEXT NOT NULL,
    attribute_name    TEXT NOT NULL,
    authority_source  TEXT NOT NULL,
    authority_key     TEXT NOT NULL,
    source_revision   TEXT,
    value_json        JSONB NOT NULL,
    source_observed_at TIMESTAMPTZ,
    ingested_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    verification_state TEXT NOT NULL DEFAULT 'UNVERIFIED',
    PRIMARY KEY (tenant_id, entity_type, entity_id, attribute_name)
);

CREATE TABLE authority_contracts (
    entity_type       TEXT NOT NULL,
    attribute_name    TEXT NOT NULL,
    authority_source  TEXT NOT NULL,
    contract_version  INTEGER NOT NULL,
    conflict_policy   TEXT NOT NULL,
    PRIMARY KEY (entity_type, attribute_name)
);
~~~

**Không dùng** truy vấn kiểu “lấy bản ghi có `ingested_at` lớn nhất” để quyết định giá trị thẩm quyền. Một sự kiện cũ tới trễ có ingestion time mới hơn nhưng source revision thấp hơn. Nếu nguồn có revision chỉ có thứ tự trong phạm vi một aggregate, phải so sánh đúng phạm vi đó.

Một lần cập nhật projection an toàn cần kiểm nguồn:

~~~sql
-- Pseudocode SQL: minh họa kiểm thẩm quyền + version.
BEGIN;

-- Tra authority_contracts cho đúng entity_type/attribute;
-- chỉ cho phép source được chỉ định cập nhật field.
-- Sau đó so source_revision theo quy tắc của source đó,
-- kiểm row version/CAS và ghi event decision/audit.

COMMIT;
~~~

Không nên biểu diễn `source_revision` mọi hệ thống bằng chuỗi rồi so sánh lexicographic tùy ý. Kubernetes `resourceVersion` là token API, Git commit SHA không có toán tử “lớn hơn”, directory revision có thể thuộc stream riêng. Adapter phải cung cấp **comparator hoặc freshness strategy** phù hợp; khi không thể so sánh, ưu tiên **re-read authority**.

### ObservedAt khác IngestedAt

- `sourceObservedAt`: thời điểm nguồn hoặc observer thật ghi nhận trạng thái.
- `ingestedAt`: thời điểm projection nhận và lưu.
- `verifiedAt`: thời điểm IDP xác minh contract bằng nguồn đủ tin.
- `effectiveAt` (nếu có): thời điểm một thay đổi về mặt nghiệp vụ có hiệu lực.

Những mốc này không thay thế nhau. **Timestamp của máy nguồn có thể lệch đồng hồ**, và một timestamp cũ không nhất thiết là dữ liệu không còn hợp lệ; điều quan trọng là version/contract và freshness guarantee.

## 17. Đồng bộ có giới hạn độ trễ và chính sách dùng dữ liệu cũ

Một portal có thể hiển thị danh sách service từ search index cập nhật cách đây vài phút; điều đó có thể chấp nhận được. Nhưng **phê duyệt xóa production database** không được dựa trên owner cache nhiều giờ trước.

Hãy đặt **freshness policy theo mức rủi ro**:

| Tình huống | Khi authority tạm thời không đọc được | Hướng thiết kế |
| --- | --- | --- |
| Hiển thị tên service và mô tả | Có thể dùng cache nếu hiển thị độ cũ | `stale` badge/observedAt, không dùng làm authz |
| Tìm kiếm tài liệu | Dùng index có thể trễ | Eventual consistency được công bố |
| Bấm Deploy dev | Dựa vào policy/risk; có thể defer nếu ownership chưa xác minh | Không vượt tenant scope |
| Deploy production | Cần entitlement, catalog owner, approval còn hiệu lực | Fail closed/defer khi dữ liệu thiết yếu không tin cậy |
| Delete database hoặc rotate secret | Phải xác minh UID/owner/policy hiện hành | Không dựa vào cache cũ |
| Xem tình trạng rollout | Hiển thị last observed + nguồn | Nêu rõ “chưa xác minh hiện tại” |
| Sửa catalog owner | Đi qua authority write path | Không ghi cache thay cho commit |

Mốc cache TTL phải dựa trên yêu cầu tổ chức và độ nhạy; không có một TTL chuẩn cho mọi field. Một **cache miss** không có nghĩa chủ thể/resource không tồn tại. Một **cache hit** không có nghĩa entitlement vẫn hợp lệ.

## 18. Conflict resolution: không dùng “last write wins” làm quy tắc chung

Giả sử:
- `ownerTeamId` tại catalog authority là team B, revision 12.
- Một webhook cũ từ Git metadata báo team A, revision không liên quan.
- Một operator cập nhật portal cache thành team C.

Nếu catalog đã được giao thẩm quyền, cả hai nguồn còn lại **không được** ghi trực tiếp lên `ownerTeamId`. Chúng có thể:
1. Tạo **proposed change** cho authority xét duyệt;
2. Phát cảnh báo drift/conflict;
3. Cập nhật một thuộc tính khác, ví dụ `repositoryDeclaredOwner`, để phục vụ so sánh;
4. Kích hoạt reconciler đọc lại catalog và sửa projection.

### Ba loại xung đột khác nhau

| Loại xung đột | Ví dụ | Cách giải |
| --- | --- | --- |
| **Authority conflict** | Git và portal cùng sửa owner | Chỉ một nguồn ghi chính; nguồn khác tạo change request |
| **Version conflict** | Hai PR cùng sửa desired image trên một environment | CAS/merge/rebase/review, không ghi đè stale revision |
| **Observation conflict** | K8s callback Ready thuộc generation 21, desired generation 22 | Không hoàn tất release 22; tiếp tục observe/reconcile |

### Thứ tự theo authority trước, thời gian sau

Một quy trình đánh giá cập nhật:

~~~mermaid
flowchart TD
    E["Nhận sự kiện / cập nhật"] --> A{"Source có authority cho field?"}
    A -->|Không| P["Proposal / drift event, không overwrite"]
    A -->|Có| V{"Revision/generation còn hợp lệ?"}
    V -->|Cũ| D["Bỏ qua stale; lưu audit"]
    V -->|Không so được| R["Read authoritative state"]
    V -->|Hợp lệ| C["CAS/update projection + audit"]
    R --> C
    C --> N["Notify consumers và reconcile"]
~~~

Không gộp version của identity group, catalog owner và deployment generation vào một số tăng chung. Chúng là **những sự thật độc lập có vòng đời khác nhau**; policy cần ghi lại tổ hợp revision nào đã được dùng khi ra quyết định.

## 19. Trạng thái workflow/job có thẩm quyền khác runtime health

Workflow engine hoặc job store có quyền quyết định **trạng thái tiến trình**: bước nào đang chạy, attempt nào sở hữu lease, retry lúc nào, operation đã được xác minh thành công ở mốc nào.

Nhưng job store **không** tự biết Kubernetes/DB hiện nay có khỏe hay không nếu không quan sát nguồn thật.

| Trường | Nguồn có thẩm quyền |
| --- | --- |
| `job.status, step.status, attempt, lease` | Durable workflow/job store |
| `operation.requestedImage` | Immutable request snapshot |
| `deployment.desiredImage` | Desired-state authority cho service/environment |
| `deployment.observedImage` | Kubernetes/cloud runtime observer |
| `deployment.lastVerifiedReadyAt` | Verification ledger kèm evidence |
| `deployment.currentHealth` | Observability/runtime health theo contract |
| `service.ownerTeamId` | Catalog governance |
| `user.canDeploy` | Policy decision trên identity/owner/context hiện hành |

Một job `SUCCEEDED` lúc 09:00 không cần trở thành `FAILED` chỉ vì app bị suy giảm lúc 10:00. Thay vào đó, lifecycle health chuyển sang `DEGRADED` với sự kiện mới. Nếu IDP quản lý toàn bộ vòng đời, reconciler phải có trách nhiệm xử lý drift; nếu IDP chỉ làm provisioning, ownership của runtime incident cần được giao rõ.

## 20. API trạng thái nên trả desired, observed và nguồn bằng chứng

Hợp đồng status của IDP có thể hiển thị đồng thời **ý định**, **thực tế** và **thời điểm quan sát**, thay vì một trạng thái mơ hồ.

~~~http
GET /v1/services/orders-api/environments/production/status HTTP/1.1
Authorization: Bearer <user-access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
ETag: "service-status-r108"

{
  "serviceId": "orders-api",
  "environment": "production",
  "owner": {
    "teamId": "team-payments",
    "source": "service-catalog",
    "catalogRevision": "cat-r82"
  },
  "deployment": {
    "desired": {
      "releaseId": "release-143",
      "imageDigest": "sha256:<digest-B>",
      "source": "gitops",
      "commit": "git-commit-B"
    },
    "observed": {
      "imageDigest": "sha256:<digest-B>",
      "generation": 23,
      "observedGeneration": 23,
      "readyReplicas": 3,
      "desiredReplicas": 3,
      "source": "kubernetes",
      "observedAt": "2026-12-01T09:12:30Z"
    },
    "verification": {
      "result": "MATCHED_READY",
      "verifiedAt": "2026-12-01T09:12:31Z"
    }
  },
  "dataFreshness": "CURRENT_AS_OF_LAST_OBSERVATION"
}
~~~

Đây là contract minh họa, không phải chuẩn công khai. Không nhất thiết tiết lộ mọi revision/provider ID trên UI. Nhưng API/portal nên cung cấp đủ:

- **Source** của dữ liệu quan trọng.
- **Version/revision** tương ứng.
- **Observed/verified time**.
- **Trạng thái khi không đủ bằng chứng**: `UNKNOWN`, `STALE` hoặc `VERIFYING`.
- **Hành động người dùng**: đợi, sửa input, xin quyền hay liên hệ platform.

ETag của **projection status** không tự biến projection thành authority. Nếu client dùng `If-Match` để sửa desired state, precondition phải được kiểm tại **desired-state authority**, không chỉ ở bản cache UI.

### Authorization của read API

Người dùng biết `serviceId` không nhất thiết có quyền xem secret refs, resource IDs hoặc thông tin production của tenant khác. API status phải kiểm quyền theo tenant/team/environment; **không sử dụng ID khó đoán như một biện pháp bảo mật duy nhất**.

## 21. Webhook và sự kiện: xác thực nguồn trước khi chuyển authority

Một webhook có thể báo `OwnerChanged`, `BuildSucceeded` hoặc `DeploymentReady`. Nếu consumer tin payload chỉ vì nó chứa service ID chính xác, attacker hoặc hệ thống cấu hình nhầm có thể ghi đè projection và kích hoạt workflow trái quyền.

Các kiểm soát:

1. Xác minh chữ ký HMAC/mTLS/token theo hợp đồng provider.
2. Kiểm timestamp/nonce hoặc cơ chế replay protection được provider hỗ trợ.
3. Tra `providerRequestId` và mapping đã đăng ký; không tin `operationId` do body tùy ý khai.
4. Ánh xạ event source sang đúng **authority contract**.
5. Kiểm tenant, account, resource UID và service mapping bằng dữ liệu tin cậy.
6. Validate schema/event version; unknown enum không tự chuyển thành `SUCCEEDED`.
7. Dùng inbox `source + eventId` chống duplicate; vẫn cần semantic dedup/versions.
8. Không cho callback cũ ghi lùi desired/observed generation.
9. Commit event ingestion và quyết định state transition trong giao dịch phù hợp; ACK sau durable commit.
10. Quarantine/safe audit khi có mâu thuẫn hoặc giả mạo; không đưa raw secret vào log.

### Event đúng nguồn vẫn có thể lỗi thời

Một callback có chữ ký hợp lệ của Git provider về repository là bằng chứng nguồn gửi đáng tin, nhưng không có thẩm quyền đổi owner service nếu catalog governance là nguồn chính. **Authenticity khác authority.** Đó là ranh giới then chốt trong tích hợp hệ thống.

## 22. Xây một policy decision an toàn từ nhiều nguồn

Một authorization decision cần tổng hợp identity, ownership, environment và release context. Quy tắc thực hiện có thể mô tả:

~~~python
async def authorize_deploy(actor, service_id, environment, release_id):
    principal = await identity.resolve_verified_principal(actor)

    # Đọc authoritative hoặc projection có freshness được policy chấp nhận.
    memberships = await identity.get_current_entitlements(principal)
    service = await catalog.get_authoritative_service(service_id)
    release = await releases.get_approved_release(release_id)
    desired = await deployment_desired.get_current(service_id, environment)

    context = {
        "principalId": principal.id,
        "teamMemberships": memberships.team_ids,
        "serviceOwnerTeam": service.owner_team_id,
        "environment": environment,
        "releaseApproval": release.approval,
        "desiredRevision": desired.revision,
    }
    decision = await policy.evaluate("DEPLOY", context)

    if not decision.allowed:
        raise PermissionDenied(decision.safe_reason)

    return {
        "decisionRef": decision.id,
        "policyVersion": decision.version,
        "identityRevision": memberships.revision,
        "catalogRevision": service.revision,
        "desiredRevision": desired.revision,
    }
~~~

Đây là **mã giả**. Implementation thật cần timeout, caching policy, bảo mật dữ liệu và tránh TOCTOU. Khi một workflow bắt đầu thực thi sau thời gian chờ hoặc trước side effect đặc quyền, phải **đánh giá lại** những điều kiện còn hiệu lực. Một policy decision không có hiệu lực vĩnh viễn chỉ vì request ban đầu được chấp nhận.

### Phân biệt read access và write authority

Một engineer có thể có quyền **xem** catalog entity nhưng không có quyền **đổi owner**. Một worker có thể đọc trạng thái Deployments toàn cluster để hiển thị dashboard, nhưng chỉ được patch đúng namespace/service được duyệt. Một verifier có thể dùng read-only role; mutating reconciler dùng role khác cùng preconditions và audit.

## 23. Reconciliation khi nguồn không đồng bộ hoặc mất sự kiện

Không thể giả định webhook, SCIM delta, Git change event và Kubernetes watch luôn đến đúng một lần, đúng thứ tự. Cần cơ chế **đọc lại nguồn có thẩm quyền** và sửa projection.

~~~mermaid
sequenceDiagram
    participant SRC as Authority
    participant EVT as Event/notification
    participant ING as IDP ingestion
    participant PROJ as Projection store
    participant REC as Reconciler

    SRC->>EVT: Record changed at source revision r12
    EVT->>ING: Event r12
    ING->>PROJ: Apply if authoritative + valid revision
    Note over ING: Event r11 đến muộn
    EVT->>ING: Event r11
    ING->>PROJ: Ignore stale r11 + audit
    REC->>SRC: Periodic authoritative read
    SRC-->>REC: Current revision r12
    REC->>PROJ: Compare and repair if needed
~~~

### Ba kiểu reconciliation

| Kiểu | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Projection repair** | Đưa cache/search/catalog read model về authoritative value | Owner team trong portal cache khác catalog |
| **Desired vs observed convergence** | Đưa hạ tầng về trạng thái mong muốn đã phê duyệt | Kubernetes runtime dùng image khác Git desired |
| **Resource inventory reconciliation** | Phát hiện thiếu/thừa/mồ côi và liên kết nhầm | Provider có DB không có operation/resource mapping |

**Không dùng cùng một quyền cho cả ba**. Projection repair có thể chỉ sửa cache; deployment reconciliation có quyền thay workload; inventory cleanup có thể xóa dữ liệu. Mỗi loại phải có policy, phạm vi và approval phù hợp.

### Mã giả cho reconcile projection

~~~python
async def reconcile_catalog_owner(service_id):
    authoritative = await catalog_authority.get_service(service_id)
    local = await projection_store.get(service_id, "ownerTeamId")

    if local is None or local.source_revision != authoritative.revision:
        await projection_store.upsert_if_current(
            entity_id=service_id,
            attribute="ownerTeamId",
            authority_source="catalog-governance",
            source_revision=authoritative.revision,
            value=authoritative.owner_team_id,
        )
        await audit.record_projection_reconciliation(
            service_id, authoritative.revision
        )
~~~

Mã giả; `upsert_if_current` phải kiểm concurrency/version, tenant scope và authority tại transaction. Việc `local.source_revision != authoritative.revision` không mặc định một revision có thứ tự; phương pháp ở đây **đọc chính nguồn có thẩm quyền**, không tự so hơn-kém giữa các hệ thống khác nhau.

## 24. Những trạng thái lỗi cần phân biệt trong tích hợp

| Tình huống | Phân loại nên có | Không nên làm |
| --- | --- | --- |
| Identity provider không truy cập được | `IDENTITY_SOURCE_UNAVAILABLE` | Tự cấp quyền từ email hoặc cache hết hạn |
| Catalog owner thiếu | `CATALOG_OWNER_UNKNOWN` | Gán owner đầu tiên tìm thấy |
| Catalog projection trễ | `CATALOG_PROJECTION_STALE` | Coi stale cache là dữ liệu quyền hiện hành |
| Owner trong Git khác catalog authority | `OWNERSHIP_PROPOSAL_CONFLICT` | Last write wins |
| Build artifact đã có nhưng chưa approved | `RELEASE_NOT_APPROVED` | Đánh dấu production deploy hợp lệ |
| Desired commit đã merge nhưng controller chưa sync | `DEPLOYMENT_PENDING_SYNC` | Báo Ready chỉ vì CI green |
| Deployment đã sync spec nhưng Pod chưa Ready | `DEPLOYMENT_NOT_READY` | Coi patch 2xx là hoàn tất |
| Runtime đang chạy digest khác desired | `DEPLOYMENT_DRIFT` | Patch theo bản job cũ không kiểm version |
| Provider read trả `404` sau create | `RESOURCE_NOT_FOUND_PENDING` nếu eventual consistency | Retry Create mù |
| Resource cùng tên nhưng UID/owner khác | `RESOURCE_IDENTITY_CONFLICT` | Adopt hoặc delete không kiểm tra |
| Callback hợp lệ nhưng thuộc generation cũ | `STALE_RESULT` | Ghi đè current status |
| Policy/approval hết hạn | `AUTHORIZATION_RECHECK_REQUIRED` | Dùng cached ALLOW vô hạn |
| Nguồn identity/catalog mâu thuẫn không thể giải | `NEEDS_GOVERNANCE_ACTION` | Tự chọn ngẫu nhiên một nguồn |

Một lỗi trạng thái đọc không nhất thiết là lỗi một job đã hoàn thành trước đây. API nên tách **job outcome lịch sử**, **desired state** và **current resource health** để không làm lịch sử mất ý nghĩa.

## 25. Lifecycle: onboarding, transfer, offboarding và xóa tài nguyên

Authority contract cần bao quát **cả vòng đời** chứ không chỉ Create:

### Onboarding

1. Identity/team có nguồn chính và canonical ID hợp lệ.
2. Catalog service ID được cấp theo governance.
3. Template và repository liên kết bằng resource/provider IDs ổn định.
4. Lộ trình cấp tài nguyên ghi inventory và owner.
5. Desired release revision được commit qua write authority.
6. Runtime được xác minh rồi mới công bố dịch vụ Ready.

### Transfer ownership

1. Đề xuất/chấp thuận thay owner qua catalog authority.
2. Kiểm team mới còn tồn tại/đủ điều kiện trong directory.
3. Rebind permissions Git/CI/cloud/Kubernetes và on-call.
4. Chặn pending jobs với owner revision cũ khi chúng chuẩn bị side effect.
5. Đối soát, công bố trạng thái transfer hoàn tất hoặc một phần.

### Offboarding/archive

1. Đánh dấu service lifecycle `DECOMMISSIONING` tại nguồn governance.
2. Xác định resource inventory, active consumers, retention và dữ liệu.
3. Chặn deploy mới theo policy.
4. Thực hiện từng thao tác archive/revoke/deprovision có approval, UID/version và audit.
5. Quan sát provider deletion/retention trước khi ghi `REMOVED`.
6. Giữ tombstone và lịch sử liên kết nếu callback cũ hoặc incident cần tra cứu.

**Không dùng thao tác xóa catalog entry như chứng cứ mọi tài nguyên cloud đã được xóa.** Ngược lại, xóa resource ở provider không có nghĩa catalog lifecycle đã tự động đóng; cần sự kiện và đối soát qua ranh giới được chỉ định.

## 26. Bảo mật và mô hình tin cậy xuyên hệ thống

Vì IDP có thể giữ credentials tạo/xóa tài nguyên, một sai lầm về nguồn thẩm quyền có thể trở thành **privilege escalation**. Các biện pháp:

- **Authentication:** chỉ chấp nhận token từ issuer được tin cậy; validate signature, audience, expiry, issuer, nonce/PKCE khi áp dụng.
- **Authorization:** policy dựa trên verified subject, catalog owner, resource scope và approval hiện hành; không dựa trên display name.
- **Least privilege:** worker/adapters dùng workload identity theo provider/account/namespace và action class.
- **No client-supplied authority:** tenant ID, cloud account, cluster và group không được tin vì có trong request body.
- **Secret boundaries:** secret manager có thẩm quyền lưu secret; job store giữ reference, không log raw credential.
- **Webhook trust:** verify source, replay, correlation và authorization, không cho event tự nhận là authority.
- **Audit:** lưu policy decision reference, source revision, action/result, actor, operation ID; kiểm retention và quyền xem.
- **Cross-tenant isolation:** API read/write, inventory, projection và search đều phải kiểm tenant; ID khó đoán không phải biện pháp kiểm quyền.
- **Reconciliation safety:** verifier read-only khi có thể; mutation dùng expected version, owner check và policy riêng.
- **Fail closed theo rủi ro:** không tự dùng cache stale để xóa DB hoặc deploy production khi nguồn quyền không rõ.

**Authenticity (đúng người/đúng hệ thống gửi)**, **authorization (được phép hành động)** và **authority (có quyền quyết định thuộc tính này)** là ba câu hỏi khác nhau. Một webhook có chữ ký hợp lệ vẫn không có quyền sửa service owner nếu catalog governance là nguồn chính.

## 27. Contract tests và fault injection để kiểm ranh giới authority

Một bộ test tích hợp cần xác nhận cả **schema** và **ngữ nghĩa nguồn có thẩm quyền**:

| Kịch bản | Kết quả phải đạt |
| --- | --- |
| IdP token chứa group cũ nhưng directory quyền đã thu hồi | Không cho production deploy trái policy hiện hành |
| User đổi email nhưng subject/canonical ID không đổi | Audit và ownership không bị tách thành người mới |
| Hai IdP phát cùng `sub` nhưng khác `iss` | Không ghép nhầm principal |
| SCIM event deprovision đến muộn | Quy trình reconciliation/phân quyền vẫn thu hồi theo policy |
| Git metadata và catalog owner khác nhau | Chỉ authority được chọn ghi field; conflict có audit |
| Hai proposal chuyển owner cùng lúc | CAS/revision ngăn lost update |
| Team owner bị xóa/disable | Catalog báo owner-invalid/orphan, không tự chọn owner khác |
| Git desired revision 20, cluster observed revision 19 | Portal báo chưa hội tụ, không Ready |
| CI job thành công nhưng image chưa approved | Release không được promote production |
| Tag image bị trỏ lại digest khác | Verification dùng digest/provenance bất biến |
| Callback `Ready` của revision cũ đến sau revision mới | Không đánh dấu revision mới thành công |
| Kubernetes Pod Ready nhưng Ingress 502 | Không báo URL usable khi contract yêu cầu endpoint health |
| Cloud DB cùng tên nhưng account/UID khác | Không nhận nhầm hoặc xóa resource ngoài scope |
| Catalog cache cũ nhưng authority API lỗi | UI ghi stale; thao tác đặc quyền không dựa cache cũ |
| Event có chữ ký đúng nhưng source không có authority cho field | Không overwrite projection |
| Webhook giả mạo hoặc replay | Reject/quarantine, không kích hoạt job trái quyền |
| Ingestion crash sau commit trước ACK | Dedup/replay phục hồi không nhân side effect |
| Event revision cũ đến sau revision mới | Bỏ qua stale, giữ audit |
| Watch bị ngắt/mất event | Periodic authoritative resync sửa projection |
| Scheduler restart giữa approval và deploy | Dùng durable workflow, recheck policy |
| Owner transfer đang một phần | Portal thể hiện trạng thái; worker không dùng owner revision cũ tùy ý |
| Offboarding chỉ xóa catalog entry | Inventory vẫn phát hiện resource còn tồn tại |
| Resource bị xóa/tạo lại cùng tên | UID/tombstone ngăn callback cũ áp vào resource mới |
| Adapter mới đổi semantics trạng thái Ready | Contract version/tests phát hiện false success |
| Cross-tenant API query | Không lộ dữ liệu/secret reference/resource ID của tenant khác |

**Tiêu chí PASS** phải đánh giá cả quan sát thực của provider, quyết định quyền và trạng thái projection, không chỉ kiểm một HTTP 200 từ adapter. Fault injection nên bao gồm outage identity/catalog, event đến sai thứ tự, network partition và rolling upgrade.

## 28. Metrics và SLO cho chất lượng dữ liệu tích hợp

Một catalog “có dữ liệu” nhưng owner sai hoặc stale có thể gây tác động nghiêm trọng hơn catalog tạm không mở được. Nên theo dõi cả **độ đúng, độ mới và khả năng hội tụ**:

| Metric | Ý nghĩa |
| --- | --- |
| `identity_entitlement_lookup_errors_total` | Quyền bị không thể xác minh bao nhiêu lần |
| `identity_projection_lag_seconds` | Độ trễ đồng bộ membership/profile |
| `catalog_owner_conflicts_total` | Số lần owner giữa authority và projection mâu thuẫn |
| `catalog_projection_age_seconds` | Độ cũ của bản sao catalog |
| `catalog_orphan_services_total` | Service thiếu owner/không ánh xạ team hợp lệ |
| `deployment_desired_observed_drift_total` | Bao nhiêu resource lệch desired |
| `deployment_convergence_seconds` | Từ commit desired revision đến verified Ready |
| `deployment_stale_callback_ignored_total` | Số kết quả cũ bị chặn đúng |
| `resource_inventory_orphans_total` | Provider resources chưa ánh xạ inventory |
| `authority_reconciliation_total{result}` | Tỷ lệ reconcile match/repair/conflict |
| `policy_decision_deferred_total{reason}` | Quyết định phải trì hoãn vì thiếu dữ liệu tin cậy |
| `source_read_failures_total{source}` | Độ sẵn sàng của từng authority |
| `self_service_time_to_ready_seconds{template}` | Developer nhận resource dùng được khi nào |

Metric labels phải có cardinality thấp; không đưa email, `principalId`, `serviceId` hay `resourceUid` vào labels nếu có nhiều giá trị. Log/trace có quyền đọc phù hợp mới chứa correlation IDs, source revisions và resource references.

Một SLO minh họa có thể là: “95% thay đổi service owner được đồng bộ tới policy projection trong 2 phút” hoặc “95% release dev hợp lệ đạt Ready đúng revision trong 5 phút”. Đây **chỉ là ví dụ**; cần xác định thời điểm bắt đầu, ngoại lệ outage/approval và khả năng đo thực tế trước khi cam kết.

Đừng tối ưu tốc độ propagation bằng cách bỏ kiểm authority. Một projection nhanh nhưng cấp quyền sai không phải thành công sản phẩm.

## 29. Runbook khi các nguồn đưa ra thông tin trái ngược

Ví dụ portal hiển thị owner team A; directory/team registry có team B; GitOps báo desired release 143; Kubernetes runtime vẫn dùng release 142. Không nên “đồng bộ mọi thứ về bản mới nhất” một cách mù quáng.

### Bước 1 — Xác định câu hỏi đang tranh chấp

Có phải lỗi **ownership**, **entitlement**, **desired revision**, **observed deployment** hay **cache display**? Một incident có thể có nhiều vấn đề độc lập.

### Bước 2 — Đọc authority matrix và contract version

Đừng suy đoán. Tra nơi có quyền quyết định field, write path, conflict rule, revision/sequence và policy risk tier.

### Bước 3 — Thu thập evidence theo từng nguồn

Ghi source, provider/resource ID, tenant, owner, source revision, observedAt, verification time và operation/correlation ID. Tránh dùng thông tin PII/secret không cần thiết trong ticket.

### Bước 4 — Không biến thông tin không rõ thành quyền

Nếu identity/owner/approval không xác minh được, trì hoãn thao tác đặc quyền. Nếu chỉ portal display cache stale, vẫn có thể hiển thị bản gần nhất kèm nhãn độ cũ và hướng xem nguồn.

### Bước 5 — So sánh desired và observed bằng đúng revision

Nếu Git desired 143, Kubernetes observed 142, cần kiểm controller sync/rollout; không sửa Git theo observed 142 chỉ vì cluster hiện đang chạy 142. Nếu cluster có một desired revision mới hơn hợp lệ từ nguồn khác, phải giải quyết authority conflict trước khi ghi.

### Bước 6 — Sửa tại nơi có thẩm quyền

Đổi owner qua catalog governance; đổi membership qua identity governance; đổi release qua desired-state write path. Sửa projection qua resync/replay, không dựng một writer mới để ghi đè thẩm quyền.

### Bước 7 — Đối soát hệ thống phụ thuộc

Sau owner transfer, xem Git/CI/cloud/Kubernetes permissions; sau release change, xem runtime readiness; sau resource deletion, xem inventory và retention.

### Bước 8 — Đóng incident bằng trạng thái đã xác minh

Ghi source revisions cuối, verifiedAt, quyết định policy và những trường còn stale/partial. Portal và audit phải phân biệt “đã sửa cache” với “quyền/resource thật đã thay đổi”.

## 30. Bài tập thực hành

### Bài tập 1 — Email thay đổi

Một developer đổi email do thay domain công ty; catalog đang dùng email làm owner key. Hệ quả có thể xảy ra và cần sửa thế nào?

**Gợi ý:** tạo user/owner giả mới, mất lịch sử và quyền sai. Chuyển sang canonical subject/team ID được identity governance cấp, giữ email là thuộc tính hiển thị và migration alias có audit.

### Bài tập 2 — Hai nguồn cùng tự nhận owner authority

File Git ghi owner team A, portal catalog cho đổi thành team B, importer Git chạy lại và đổi về A. Chọn cách thiết kế.

**Gợi ý:** xác định duy nhất authoritative write path cho `ownerTeamId`. Nếu Git là nguồn chính, portal mở PR; nếu catalog API là nguồn chính, Git metadata là projection/đề xuất. Có revision và audit, không last-write-wins.

### Bài tập 3 — Pipeline xanh, deployment đỏ

CI build thành công image digest D. Git desired state đã merge digest D, nhưng Kubernetes Deployment vẫn chạy digest C và Pod chưa Ready. Portal có được hiển thị “Deploy thành công” không?

**Gợi ý:** chưa đạt completion contract. CI chỉ xác minh artifact; Git xác minh desired; Kubernetes/runtime xác minh applied/observed/Ready đúng revision. UI thể hiện `WAITING_CONVERGENCE` và evidence.

### Bài tập 4 — Người dùng bị thu hồi quyền

User bị xóa khỏi group production, nhưng token đã phát trước đó còn hiệu lực và policy cache chưa nhận SCIM event. Worker đang chuẩn bị deploy sau 30 phút chờ approval. Hành động an toàn?

**Gợi ý:** recheck entitlement/owner/approval hiện hành trước side effect; nếu không xác minh được, defer/fail closed theo risk policy. Không dùng `ALLOW` cũ mãi mãi.

### Bài tập 5 — Resource mồ côi

Cloud inventory thấy DB có tên `orders-api-prod` nhưng không có mapping trong catalog. Có được gán nó cho owner team hiện tại rồi xóa vì không có desired state?

**Gợi ý:** không. Kiểm account/resource UID, creator/operation key, dữ liệu/backup và retention. Quarantine/triage, adoption hoặc cleanup qua governance riêng; tên không đủ làm bằng chứng.

### Bài tập 6 — Event hợp lệ nhưng không có thẩm quyền

Một CI webhook có chữ ký đúng gửi `serviceOwner=team-x` trong metadata build. Catalog authority đang ghi owner team-y. Có nên cập nhật owner không?

**Gợi ý:** không. Chữ ký chứng minh nguồn event, không trao quyền sửa catalog. Ghi metadata riêng hoặc conflict proposal; chỉ catalog governance quyết định owner.

### Bài tập 7 — Revision không so sánh bằng số

Một catalog importer nhận hai Git commit SHA khác nhau. Handler chọn SHA “lớn hơn” theo thứ tự chuỗi làm bản mới. Điều này có đúng?

**Gợi ý:** không. Git SHA không có thứ tự thời gian/tuyến tính theo giá trị chuỗi. Cần branch history, approved ref và nguồn có thẩm quyền; hoặc đọc trạng thái hiện tại từ Git.

### Bài tập 8 — Đổi owner trong lúc job chạy

`op-A` đã được team A phê duyệt, đang chờ quota. Catalog transfer service sang team B. Khi quota có lại, có cho `op-A` thực thi theo phê duyệt cũ không?

**Gợi ý:** phải đánh giá lại quyền/owner revision hiện hành và policy. Có thể yêu cầu reapproval, cancel hoặc transition khác; không coi authorization từ thời điểm tiếp nhận là bất biến vô hạn.

## 31. Checklist thiết kế nguồn có thẩm quyền cho IDP

1. **Lập authority matrix theo từng trường:** identity, group, service ID, owner, template, release, desired, observed, inventory và policy.
2. **Phân biệt authority với cache/index/event producer:** bản sao thuận tiện không được trở thành nơi ghi chính ngoài quy trình.
3. **Dùng canonical IDs:** `issuer+subject` cho principal, canonical team/service IDs và provider resource UID.
4. **Bảo vệ quyền dựa trên dữ kiện hiện hành:** danh tính, entitlement, catalog ownership, approval và environment.
5. **Không dùng token claim cũ làm nguồn quyền duy nhất** cho thao tác đặc quyền; có freshness/revocation strategy.
6. **Chọn một đường ghi chính cho owner:** Git reviewed metadata hoặc catalog governance API; không để hai writer giằng co.
7. **Bảo vệ desired state bằng revision/CAS:** Git commit/CRD generation/release store có owner rõ.
8. **Tách CI result khỏi deploy status:** digest/provenance khác desired release và khác runtime Ready.
9. **Đọc observed state từ hệ thống thật:** Kubernetes/cloud API/health checks theo completion contract.
10. **Liên kết resource registry:** tenant/service/environment ↔ account/cluster ↔ resource UID ↔ operation.
11. **Lưu provenance và freshness:** source revision, observedAt, ingestedAt, verifiedAt, decision code.
12. **Không dùng last-write-wins mặc định:** source authority và version semantics quyết định conflict.
13. **Xác thực webhook:** authenticity, correlation, replay, tenant và source authority.
14. **Có reconciliation và periodic resync:** chịu được event mất, trùng, sai thứ tự và cache stale.
15. **Policy cho nguồn không sẵn sàng:** phân biệt read-only display với delete/production mutation.
16. **Bảo vệ ownership lifecycle:** onboarding, transfer, offboarding có audit và kiểm resource còn tồn tại.
17. **Phân tách quyền worker:** workload identity tối thiểu; không tin client-supplied account/namespace.
18. **Giữ job history khác current health:** không viết lại thành công lịch sử vì runtime suy giảm về sau.
19. **Thiết kế API minh bạch:** desired/observed/status source, last verified và hành động hợp lệ.
20. **Contract tests và fault injection:** token cũ, Git/catalog conflict, stale callback, outage và resource UID mismatch.
21. **Đo chất lượng dữ liệu:** projection lag, owner conflicts, drift, reconciliation, authorization deferrals và time-to-ready.
22. **Có runbook giải quyết mâu thuẫn:** sửa ở authority, sau đó reconcile projection/dependencies.

## Ghi nhớ

**Không có một “source of truth” duy nhất cho toàn Internal Developer Platform.** Nguồn danh tính có thẩm quyền xác thực principal và quản trị membership theo thiết kế tổ chức; catalog có quyền xác định service identity và ownership theo governance; Git/CRD/release store xác định **deployment mong muốn**; CI và registry chứng minh artifact; Kubernetes/cloud API mô tả **tài nguyên thực**; policy engine quyết định quyền theo ngữ cảnh hiện hành; job store lưu tiến trình và kết quả lịch sử.

IDP đáng tin phải **gán quyền quyết định theo thuộc tính**, giữ canonical IDs, provenance, revision và freshness, ngăn bản sao ghi đè nguồn chính, đối soát sai lệch và không thực hiện hành động đặc quyền dựa trên dữ liệu lỗi thời. Nhờ đó portal hiển thị đúng điều developer cần biết — **ai sở hữu dịch vụ, ai được phép thay đổi, bản nào được yêu cầu deploy và thực tế đang vận hành ra sao** — mà vẫn giữ khả năng tự phục vụ, kiểm toán và vận hành an toàn qua nhiều hệ thống.
