# Tích hợp GitOps hoặc API triển khai theo mô hình vận hành đã chọn

Một developer vừa tạo <code>booking-api</code> từ template của **Internal Developer Platform (IDP)**, build thành OCI image đã được kiểm chứng, rồi chọn nút **Deploy staging** trong portal. Nhưng thao tác này nên làm gì? Tạo pull request vào GitOps repository? Gọi API của hệ thống CD hiện hữu? Hay trực tiếp gọi Kubernetes API để thay image?

Không có một câu trả lời chung cho mọi tổ chức. Điểm quyết định không phải giao diện có nút Deploy, mà là **mô hình vận hành nào đã được tổ chức chọn để quản lý trạng thái mong muốn, phân quyền, phê duyệt và triển khai thực tế**. Nếu môi trường production do một GitOps reconciler sở hữu, portal trực tiếp patch workload sẽ tạo một writer cạnh tranh. Nếu môi trường chạy theo một deployment service có API và transaction/audit rõ ràng, việc bắt mọi thao tác phải qua Git pull request có thể chỉ tạo thêm lớp quy trình không cần thiết.

Bài thuộc chương **Phân phối phần mềm** trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Module hướng tới việc thiết kế Internal Developer Platform như **sản phẩm nội bộ**: developer tự tạo service, cấp tài nguyên và triển khai qua golden path; service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và đo trải nghiệm nhà phát triển phối hợp thành một hành trình thống nhất.

Bài sẽ giúp bạn **tích hợp GitOps hoặc Deployment API theo mô hình đã chọn**, không áp đặt một công cụ, không xây thêm controller cạnh tranh, và không đánh đồng “đã chấp nhận yêu cầu” với “runtime thực sự Ready”. Các tên <code>idp.example/v1</code>, endpoint, lệnh và schema bên dưới là **ví dụ kiến trúc minh họa**, không phải API chính thức của một sản phẩm nào.

> **Nguyên tắc xuyên suốt:** IDP chuẩn hóa **ý định tự phục vụ**; hệ thống triển khai có thẩm quyền quyết định **cách áp dụng**; runtime/CD xác nhận **điều đã thực sự xảy ra**. Với mỗi resource và mỗi trường được quản lý, chỉ nên có **một writer chính thức** hoặc một cơ chế phối hợp quyền ghi đã được định nghĩa rõ.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **GitOps pull-based reconciliation** và **Deployment API push-based/orchestrated execution** theo trách nhiệm thật.
2. Phân biệt **source of truth**, **desired state**, **effective/admitted state**, **last-applied state** và **observed runtime**.
3. Chọn hình thức tích hợp theo hệ thống hiện có, security model, nhu cầu audit, rollback, multi-tenancy, latency và khả năng tự phục vụ.
4. Thiết kế **single writer/ownership contract** cho một component–environment.
5. Tạo hành trình GitOps: request → verify → change/PR → review/merge → CD sync → observed Ready.
6. Tạo hành trình Deployment API: request → authz/policy → operation → executor → rollout observation.
7. Thiết kế API IDP nhất quán, không phơi bày Git URL, kubeconfig, token hoặc chi tiết provider tùy ý.
8. Bảo toàn immutable artifact digest, config revision, provenance và release approval xuyên các mô hình.
9. Giải quyết concurrency, duplicate requests, timeout sau dispatch, webhook đến trễ và stale status.
10. Thiết kế rollback, progressive rollout, kiểm thử adapter/conformance, metrics và runbook cho các trường hợp lỗi.
11. Lập kế hoạch chuyển một service từ triển khai thủ công/native CI sang golden path mà không gây mất quyền điều khiển.
12. Nhận biết khi nào **hybrid GitOps + API** hợp lý và khi nào nó đang tạo xung đột không thể chấp nhận.

## 2. Bài toán sản phẩm: một nút Deploy, nhiều thực tế vận hành

Giả sử công ty có ba nhóm workload:

| Workload | Hiện trạng thực thi | Nhu cầu developer |
| --- | --- | --- |
| <code>booking-api</code> | Kubernetes production do GitOps controller quản lý | Chọn artifact D và release có kiểm soát |
| <code>notification-worker</code> | Deployment service nội bộ có API bất đồng bộ | Trigger job deploy, xem operation/health |
| <code>reporting-job</code> | Scheduler/executor có API để cập nhật job revision | Phát hành image và cấu hình lịch chạy |

Nếu IDP luôn gọi Kubernetes API trực tiếp, nó đi vòng GitOps, API deployment service hoặc scheduler. Nếu IDP luôn tạo Git PR, nó có thể không tận dụng được change authority và operation lifecycle của deployment service.

Thay vào đó, **service catalog** mô tả component, environment, execution backend và **deployment contract**. Developer nhìn thấy khả năng “Deploy verified artifact” giống nhau, nhưng platform **định tuyến qua adapter thích hợp**, có tính đến quyền và guardrail của đích.

### 2.1. Hai thứ phải được chuẩn hóa, không phải một engine

**Developer-facing contract:** component nào, artifact digest nào, environment nào, config revision nào, rollout profile nào, ai yêu cầu và vì sao.

**Backend execution contract:** làm thế nào thay desired state và theo dõi rollout trong GitOps/CD API đã được lựa chọn.

Không bắt mọi backend phải có cùng native semantics. Ví dụ GitOps có thể cần PR approval trước khi desired revision thay; một deployment API có thể có bước <code>WaitingForApproval</code> nội bộ. IDP hiển thị các trạng thái nhất quán **mà vẫn giữ native state, source và mốc thời gian**.

### 2.2. Định nghĩa “tích hợp thành công”

Một developer có thể:

- Chọn đúng component/target từ catalog, không tự tìm cluster URL.
- Chọn artifact đã được build/test/publish và release-eligible.
- Thấy yêu cầu đang chờ approval, đang reconcile hay đã Ready.
- Truy ra digest/config/source/approver và backend operation.
- Tự biết vì sao bị chặn và cần làm gì.
- Có thể rollback/forward-fix theo quyền mà không phá môi trường.
- Không có một backend thứ hai bất ngờ ghi đè thay đổi.

## 3. Từ điển: GitOps, CD API, deployment và reconciliation

| Thuật ngữ | Ý nghĩa thiết kế |
| --- | --- |
| **GitOps** | Git (hoặc source kiểm soát phiên bản đã chọn) chứa desired config; controller liên tục đối soát trạng thái đích với desired |
| **Pull-based CD** | Agent/controller ở phía đích đọc desired state rồi áp dụng theo quyền của nó |
| **Deployment API** | Interface cho caller gửi yêu cầu tạo/thay/rollback deployment qua một control plane |
| **Push-based execution** | Một orchestrator có thẩm quyền đẩy thay đổi tới runtime, có thể qua agent hoặc API |
| **Source of truth** | Nguồn xác định giá trị có thẩm quyền cho một loại dữ liệu/field |
| **Single writer** | Một hệ thống chịu trách nhiệm chính cập nhật desired state/field trong phạm vi cụ thể |
| **Reconciliation** | Quá trình so desired/effective với observed và cố đưa chúng hội tụ |
| **Drift** | Sự khác biệt giữa desired/expected và trạng thái hiện có |
| **DeploymentIntent** | Yêu cầu logic: component, artifact, target, config, rollout |
| **DeploymentOperation** | Một lần xử lý intent; có thể bất đồng bộ, thất bại hoặc bị hủy |
| **DeploymentRevision** | Trạng thái đã chọn của artifact + config + target tại một thời điểm |
| **Ready** | Runtime đạt điều kiện của revision hiện hành, không đơn thuần là lệnh apply đã trả success |

**GitOps cũng có API** để quan sát/sync, và **Deployment API cũng có thể thực hiện reconciliation**. Hai tên gọi mô tả *quyền điều khiển và nguồn desired state*, không phải hai bộ công cụ loại trừ nhau tuyệt đối.

## 4. Chọn nguồn có thẩm quyền trước khi chọn nút bấm

Một bảng phân công nguồn dữ liệu là bước đầu quan trọng:

| Đối tượng hoặc quyết định | Nơi có thẩm quyền gợi ý | IDP làm gì? |
| --- | --- | --- |
| Source commit | Repository/source provider | Liên kết component, source revision |
| CI execution và tests | CI hiện hữu | Đọc/hiển thị evidence |
| Artifact bytes và digest | Artifact registry | Verify artifactRef/digest |
| Release eligibility | Release policy/approval authority | Tạo request, hiển thị decision |
| Desired deployment GitOps | GitOps repository | Đề xuất PR/commit theo quyền |
| Desired deployment API | Deployment service | Gửi command theo contract |
| Observed deployment | CD/runtime controller | Đọc status/conditions thực |
| Service/team ownership | Catalog/directory governance | Enforce quyền và support route |
| Secrets và identity | Secret/IAM system | Dùng references, không copy giá trị |

### 4.1. “Một nguồn sự thật” có phạm vi

GitOps Git repo có thể là nguồn desired image, còn feature flag service là nguồn desired flags; CD controller xác nhận observed rollout; registry là nguồn bytes. Không phải mọi thông tin phải nằm trong Git. Quan trọng là **mỗi field có authority rõ** và khi tổng hợp phải ghi nguồn.

### 4.2. Hai writers gây ra vòng lặp

~~~mermaid
flowchart TD
    IDP["IDP direct Kubernetes patch"] --> CLUSTER["Deployment image = D2"]
    GIT["Git desired image = D1"] --> RECON["GitOps reconciler"]
    RECON --> CLUSTER
    CLUSTER --> DRIFT["Drift: IDP thấy D2, GitOps đưa về D1"]
    DRIFT --> IDP
~~~

Nếu portal tiếp tục patch D2 sau mỗi lần bị revert, hệ thống hình thành **tug-of-war** gây thay đổi lặp lại và khó audit.

### 4.3. Single writer không có nghĩa cấm hotfix

Một emergency path có thể được tổ chức cho phép nhưng phải **chuyển quyền hoặc đồng bộ lại desired source theo runbook**. Không để patch emergency tồn tại vô thời hạn ngoài GitOps rồi bị tự động xóa khi controller hoạt động trở lại.

## 5. Hai mô hình triển khai tham chiếu

### 5.1. GitOps: desired trong Git

~~~mermaid
flowchart TD
    P["IDP request"] --> G["PR/commit GitOps"]
    G --> A["Review/merge"]
    A --> R["GitOps reconciler"]
    R --> K["Runtime"]
    K --> O["Observed status"]
~~~

### 5.2. Deployment API: desired trong control plane

~~~mermaid
flowchart TD
    P["IDP request"] --> A["Deployment API"]
    A --> O["Operation/job"]
    O --> X["Executor/agent"]
    X --> K["Runtime"]
    K --> S["Observed status"]
~~~

Hai sơ đồ minh họa đường đi của yêu cầu qua nguồn desired state và executor có thẩm quyền; chúng không thay thế việc xác định quyền, policy và nguồn quan sát cho từng environment.

### 5.3. Luồng GitOps

1. IDP xác thực developer/team.
2. Verify artifact digest, release eligibility và config.
3. Tạo change có ID trong repo desired config.
4. Review/check/approval theo branch protection.
5. Merge/commit đưa desired revision mới vào Git.
6. GitOps controller đọc revision và reconcile runtime.
7. CD/runtime công bố observed digest, config, health.
8. IDP cập nhật operation projection và link tới native logs.

### 5.4. Luồng Deployment API

1. IDP xác thực request và entitlement.
2. Verify digest, config, environment policy.
3. Gọi Deployment API của hệ thống có thẩm quyền, với idempotency/correlation.
4. Backend tạo operation và thực thi qua agent/controller.
5. Backend trả phase/events/observations.
6. IDP đối soát desired, effective và observed.
7. Developer thấy kết quả, native diagnostics và rollback capabilities.

### 5.5. Quan trọng hơn hình thức trigger

Một GitOps API có thể có nút **Sync** nhưng authority của desired state vẫn ở Git. Một deployment service có thể lưu audit dưới dạng Git commit nội bộ. Đừng phân loại dựa trên việc có HTTP hay không; hãy kiểm tra **ai sửa desired**, **ai áp dụng**, **ai giữ lịch sử và ai có thể ghi đè**.

## 6. Ma trận chọn mô hình vận hành

| Tiêu chí | GitOps pull-based | Deployment API theo control plane |
| --- | --- | --- |
| Desired source | Git repository/branch được quản trị | Backend deployment store/model |
| Review/change workflow | PR, CODEOWNERS, branch policies | API policy, change/approval workflow |
| Audit | Git commit/PR + CD events | API audit + operation history |
| Reconciliation | Controller theo dõi Git | Backend controller hoặc executor đã chọn |
| Rollback desired | Revert/commit revision có kiểm soát | API action/update revision có kiểm soát |
| Latency thao tác | Phụ thuộc PR/merge/sync cadence | Phụ thuộc API queue/executor |
| Độ dễ hiểu với developer | Diff dễ review; nhiều bước Git nếu UX chưa tích hợp | UX có thể trực tiếp; backend phải cung cấp diff/audit |
| Ranh giới network | Controller có thể pull từ environment | Backend có thể cần đường push/agent |
| Quyền cluster | Chỉ controller cần quyền apply | Deployment service/agent cần quyền apply |
| Quản lý config | Files/overlays có review | API schema/model versioned |
| Drift | Thường tự reconcile về Git desired | Tùy backend, có thể reconcile hoặc chỉ execute one-shot |
| Hệ thống hiện hữu | Hợp nếu đã vận hành GitOps | Hợp nếu đã có CD API đáng tin |
| Multi-tenant | Repo/project + controller isolation | Tenant scoping + API authz/agent isolation |
| Restore/DR | Git history + registry/secret/controller recovery | Backend state backup + operation/event recovery |
| Khả năng lock-in | Tùy tool và cấu trúc repo | Tùy API và execution engine |

### 6.1. Khi GitOps là lựa chọn tự nhiên

- Kubernetes hoặc hạ tầng declarative đã có controller vận hành.
- Team cần PR review, versioned diffs và policy-as-code.
- Desired config có thể được biểu diễn dưới dạng file an toàn.
- Có quy trình quản lý reconciliation, drift và controller upgrades.
- Network/policy khuyến khích agent tại environment pull desired.

### 6.2. Khi Deployment API phù hợp hơn

- Tổ chức đã có CD/deployment service với SLO, authz, operations, audit và approval ổn định.
- Các workload không phù hợp với Git-native desired model hoặc deployment gồm nhiều bước giao dịch.
- API cung cấp capabilities như pause, preview, rollback, progressive rollout và event trace.
- Quyền và dữ liệu runtime đã được quản trị trong control plane riêng.
- Việc ép Git làm giao diện ghi duy nhất chỉ lặp lại workflow và gây ma sát.

### 6.3. Khi chọn mô hình khác nhau cho các target

IDP có thể phục vụ **cả GitOps và Deployment API** với một catalog/contract chung nếu mỗi component–environment có **executionMode và writer authority rõ**, không để hai backend cùng ghi một target.

## 7. Mô hình trách nhiệm theo component và environment

Một catalog binding minh họa:

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentBinding
metadata:
  id: booking-api-prod-binding
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  executionMode: gitops
  desiredSource:
    gitRepositoryRef: repository:org-rental/deployment-config
    directory: environments/production/booking-api
    targetBranch: main
  controllerRef: cd-controller:org-rental/prod-gitops
  artifactPolicyRef: release-policy:org-rental/production-standard
  ownerTeamRef: team:org-rental/team-rentals
  supportTeamRef: team:org-rental/team-platform-delivery
status:
  phase: Active
  lastVerifiedAt: "2026-12-01T08:00:00Z"
~~~

Với một workload dùng API, trường <code>executionMode</code> có thể là <code>deployment-api</code>; <code>desiredSource</code> là deployment service binding thay vì Git repository.

### 7.1. Đừng để caller tự chọn backend admin URL

Developer chọn <code>environment:org-rental/production</code>; platform tra <code>DeploymentBinding</code> đã xác minh. Nếu người dùng được tự gửi cluster endpoint và token bất kỳ, IDP dễ thành một **confused deputy**, thực thi quyền rộng thay người không có quyền.

### 7.2. Binding là contract vận hành

Nên ghi:

- Component, environment và tenant.
- Execution mode, native target và authority.
- Owner và on-call route.
- Capabilities: sync, diff, rollback, cancel, pause, canary, health.
- Required artifact/evidence/config policies.
- Status freshness, API/webhook transport và giới hạn của backend.
- Version của adapter/template nếu cần.

### 7.3. Drift của binding

Repo/path, CD project hoặc deployment ID có thể đổi ngoài catalog. Controller/adapter cần phát hiện <code>BindingInvalid</code>/<code>Degraded</code> và báo hướng sửa; không tiếp tục điều khiển một target không chắc thuộc component.

## 8. GitOps flow chi tiết: từ self-service tới Git change

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP Deployment API
    participant POL as Policy/Artifact Verifier
    participant GIT as Desired GitOps Repo
    participant CD as GitOps Reconciler
    participant R as Runtime
    Dev->>IDP: Deploy digest D with config P to staging
    IDP->>POL: Authorize owner, verify D and P
    POL-->>IDP: Allowed + decisionRef
    IDP->>GIT: Create PR/change to desired D + P
    GIT-->>IDP: Change ID, PR URL/status
    GIT->>GIT: Review + required checks + merge
    GIT-->>CD: New desired Git revision G
    CD->>R: Reconcile D + P
    R-->>CD: Observed digest/config + health
    CD-->>IDP: Sync/rollout status
    IDP-->>Dev: Operation + native change + observed revision
~~~

### 8.1. Git repository là nguồn gì?

- Git là nguồn **desired deployment files**.
- Git commit là **revision của cấu hình triển khai**, không phải source commit của ứng dụng.
- Registry là nguồn **artifact bytes/digest**.
- CD/runtime là nguồn **observed revision và health**.
- Policy authority là nguồn **eligibility/approval**.

Nên lưu **hai commits**: app source commit C tạo digest D; GitOps commit G thể hiện target dùng D+P.

### 8.2. PR vs direct commit

**PR-based:** phù hợp khi thay đổi cần code review, automated checks hoặc production change approval. Developer self-service có thể xem trạng thái chờ review, thay vì bị buộc vào Git UI nếu portal hỗ trợ.

**Direct commit theo policy:** có thể hợp lệ cho sandbox/staging, nếu workflow được bảo vệ và audit đầy đủ. Không dùng credential admin bypass branch protection chỉ vì muốn zero-click.

### 8.3. Tránh kiểm tra policy rồi bị thay payload

Nếu IDP đã verify digest D/config P nhưng PR được edit sau đó thành D2/P2, phải **revalidate nội dung cuối trước merge/rollout** hoặc có policy/admission ở CD đích. Approval gắn với subject cụ thể, không phải tên PR bất biến.

## 9. Ví dụ cấu trúc GitOps repository và revision

Một cấu trúc tham khảo:

~~~text
deployment-config/
  environments/
    development/
      booking-api/
        release.yaml
    staging/
      booking-api/
        release.yaml
    production/
      booking-api/
        release.yaml
  policies/
    rollout-profiles/
      standard-http.yaml
~~~

Repo này chứa desired deployment **tham chiếu artifact/config**, không cần copy source code application. Tên folder chỉ là ví dụ; một số tổ chức chọn repository per-team hoặc per-environment để phân quyền riêng.

### 9.1. Release intent trong Git

~~~yaml
# Vi du platform manifest trong GitOps repo
apiVersion: idp.example/v1
kind: DesiredRelease
metadata:
  name: booking-api
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  artifact:
    repositoryRef: artifact-repo:org-rental/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-prod-19
  releaseDecisionRef: release:org-rental/booking-api-prod-42
  rolloutProfileRef: rollout-profile:org-rental/production-canary
~~~

Đây là **CR/spec giả định**, không phải một Kubernetes native kind có thể apply trực tiếp khi chưa cài controller/translator. Một GitOps renderer/controller có thể chuyển nó thành native workload resources, hoặc tổ chức dùng Helm/Kustomize/manifests theo chuẩn đã chọn.

### 9.2. Ví dụ native workload tham chiếu digest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: booking-api
  labels:
    app: booking-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: booking-api
  template:
    metadata:
      labels:
        app: booking-api
    spec:
      containers:
        - name: booking-api
          image: registry.internal.example/org-rental/booking-api@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
          ports:
            - containerPort: 8080
~~~

Đây là Deployment rút gọn, chưa có probes/resources/secrets/network policy. **Kubernetes spec có image digest** chưa tự chứng minh release đủ điều kiện hoặc pod đã Ready; admission và runtime observation vẫn cần.

### 9.3. Không commit secret plaintext

GitOps có thể giữ secret **reference**, encrypted resource theo quy trình đã chọn hoặc metadata an toàn; không lưu plaintext password/API token. Cần thiết kế secret rotation và khả năng xác nhận workload đã dùng secret version hiệu lực mà không để lộ bytes.

## 10. GitOps controller: sync, drift và health là ba vấn đề khác nhau

Một controller có thể báo:

- **Desired Git revision G đã đọc**.
- **Resource manifests đã apply/synced**.
- **Workload đang progressing**.
- **Runtime health Ready/Degraded**.
- **Application business SLO đạt/chưa đạt**.

Không gộp thành <code>Synced=True → DeploymentReady=True</code>. Một Deployment đã apply image D nhưng pod pull thất bại hoặc readiness probe fail là tình huống thường gặp.

### 10.1. Đồng bộ tự động hay thủ công?

| Cơ chế | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| Auto-sync | Desired mới được reconcile đều đặn | Đòi policy/review trước khi merge; tránh bad commit |
| Manual sync | Có điểm kiểm soát trước apply | Tăng thao tác, cần owner và audit |
| Progressive sync/rollout | Giảm blast radius bằng canary | Phải có health metrics và stop condition |
| Self-heal | Sửa drift không chủ đích | Emergency patch có thể bị revert |
| Prune/delete | Dọn tài nguyên không còn trong Git | Rủi ro xóa data/stateful resources; cần guard |

### 10.2. Drift có loại được phép và không được phép

Một platform controller khác có thể cập nhật HPA-managed replica count, status hoặc runtime defaults; không phải mọi khác biệt đều là drift cần ép về Git. Cần **field ownership/ignore rules** được review. Nhưng không cho phép ignore bất cứ image/secret/policy field nào để che sự khác biệt nguy hiểm.

### 10.3. Khả năng tách authority

GitOps quản lý image, replica baseline và deployment resource; feature flag service quản lý targeting rules; secret manager quản lý secret versions. Mỗi field có authority riêng. Nếu nhiều controllers thay cùng field, cần cơ chế ownership rõ hoặc chuyển chức năng về một nơi.

## 11. GitOps pull-based: ranh giới bảo mật

Một lợi ích có thể có của GitOps là runtime controller ở environment có thể **tự pull desired config**, giảm nhu cầu cho portal giữ quyền cluster admin. Tuy nhiên điều này **không tự động an toàn**; security phụ thuộc identity, repo policy, controller permissions và admission.

### 11.1. Quyền tối thiểu theo actor

| Actor | Quyền cần | Không nên có |
| --- | --- | --- |
| Developer | Request change cho component/environment được phép | Push trực tiếp protected production branch nếu không được cấp |
| IDP integration service | Tạo PR/commit có scope, đọc trạng thái | Cluster-admin hoặc mọi repo admin |
| Git reviewer/approver | Review change theo CODEOWNERS/policy | Tự giả evidence test/provenance |
| GitOps reconciler | Đọc desired repo, apply đúng target scope | Toàn cluster/tenant khác nếu không cần |
| Artifact registry pull identity | Read đúng repo/digest được phép | Push/delete/admin registry |
| Runtime workload | Chạy application và truy dependencies được cấp quyền | Source repo/admin credentials |
| Security verifier | Kiểm tra artifact/config/evidence | Bỏ qua policy từ user input |

### 11.2. Repo access là một guardrail, không phải tất cả

Một PR có thể chứa image tag mutable, privileged container hoặc cross-tenant Secret reference. Cần **schema validation/policy checks** trong PR và **admission/enforcement** ở deployment target. Nếu chỉ dựa vào review bằng mắt, rủi ro phụ thuộc người duyệt.

### 11.3. Khi controller bị xâm nhập

Cần cô lập controller theo environment/tenant, audit các apply, pin và verify nguồn toolchain, tránh dùng cùng credential rộng cho mọi cluster. GitOps vẫn là một execution agent có quyền đáng kể.

## 12. Deployment API flow: một request, một operation có danh tính

Trong một mô hình Deployment API, IDP gửi ý định vào backend có thẩm quyền với **typed request và operation tracking**, không gọi raw shell/cluster command tùy ý.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP API
    participant POL as Artifact/Policy
    participant BACK as Deployment Service
    participant EXEC as Executor/Agent
    participant RUN as Runtime
    Dev->>IDP: Deploy verified artifact D + config P
    IDP->>POL: Authz + release eligibility
    POL-->>IDP: Allowed
    IDP->>BACK: POST deployment intent (idempotent)
    BACK-->>IDP: Native operation ID
    BACK->>EXEC: Apply admitted revision
    EXEC->>RUN: Rollout D + P
    RUN-->>BACK: Observed revision and health
    BACK-->>IDP: Status/events
    IDP-->>Dev: Operation ID + progress/results
~~~

### 12.1. Hợp đồng API triển khai nên gồm

- ComponentRef và environmentRef.
- ArtifactRef/immutable digest.
- ConfigurationRevisionRef.
- RolloutProfileRef và capability được hỗ trợ.
- Caller/tenant context và change reason.
- Idempotency key/request fingerprint hoặc backend operation ID.
- Optional expected current revision/ETag để tránh ghi đè.
- Quyết định policy/approval refs được server xác thực.
- Trạng thái, timestamps, native links và error codes.

### 12.2. Không expose arbitrary execution command

Một request kiểu <code>command: kubectl apply -f https://...</code> hoặc <code>clusterAdminToken</code> làm mất abstraction và mở rủi ro confused deputy. Client nên chọn **năng lực đã được catalog đăng ký**, không tự đưa endpoint hay executor tùy ý.

### 12.3. API thực thi không nhất thiết one-shot

Một deployment service tốt có thể giữ desired state và tự reconcile; nếu chỉ chạy task rồi kết thúc, IDP phải biết **ai giám sát drift và health** về sau. Không tự cho rằng mọi API đều có continuous reconciliation như GitOps.

## 13. Ví dụ self-service DeploymentIntent

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentIntent
metadata:
  id: booking-api-production-42
  tenant: org-rental
  generation: 7
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  artifact:
    artifactRef: artifact:org-rental/booking-api-build-381
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-prod-19
  rolloutProfileRef: rollout-profile:org-rental/production-canary
  releaseRef: release:org-rental/booking-api-production-42
  reason: "Phat hanh booking-api theo change da duoc phe duyet"
~~~

Một **DeploymentIntent** không chứa <code>observedReady</code>, native access token, runtime namespace tùy ý hoặc trường tự khai <code>policyPassed</code>. Controller/backend tạo những status fields từ hệ thống có thẩm quyền.

### 13.1. HTTP request bất đồng bộ

~~~http
POST /api/v1/deployments HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: booking-api-prod-d-p19

{
  "componentRef": "component:org-rental/booking-api",
  "environmentRef": "environment:org-rental/production",
  "artifactRef": "artifact:org-rental/booking-api-build-381",
  "expectedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "configurationRevisionRef": "config-revision:org-rental/booking-prod-19",
  "rolloutProfileRef": "rollout-profile:org-rental/production-canary"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-deploy-42

{
  "deploymentId": "booking-api-production",
  "operationId": "op-deploy-42",
  "phase": "Validating",
  "links": {
    "operation": "/api/v1/operations/op-deploy-42"
  }
}
~~~

**202 Accepted** không có nghĩa backend đã deploy. Cần phân biệt request đã được ghi, policy đã chấp thuận, backend đã dispatch, runtime Ready.

### 13.2. Adapter gọi API backend thế nào?

IDP ánh xạ component/environment và release profile qua catalog, kiểm tra quyền, rồi gửi typed command tới backend. Lưu **correlation giữa IDP operation và native backend operation**, không dùng tên deployment làm operation ID.

## 14. Thiết kế adapter để hỗ trợ hai mô hình mà không làm phẳng ngữ nghĩa

~~~typescript
// Pseudocode interface; không phải SDK có sẵn
type DeploymentRequest = {
  componentRef: string;
  environmentRef: string;
  artifactDigest: string;
  configurationRevisionRef: string;
  rolloutProfileRef: string;
  operationId: string;
  expectedDesiredRevision?: string;
};

type ExecutionRef = {
  backendRef: string;
  nativeOperationId?: string;
  desiredRevisionRef?: string;
};

type ObservedDeployment = {
  desiredRevisionRef?: string;
  observedArtifactDigest?: string;
  observedConfigRevisionRef?: string;
  observedGeneration?: number;
  phase: "Pending" | "Progressing" | "Ready" |
         "Failed" | "Cancelled" | "Unknown";
  observedAt: string;
  conditions: Array<{type: string; status: string; reason?: string}>;
};

interface DeploymentBackendAdapter {
  capabilities(componentRef: string, environmentRef: string): Promise<string[]>;
  requestDeployment(req: DeploymentRequest): Promise<ExecutionRef>;
  observeDeployment(execution: ExecutionRef): Promise<ObservedDeployment>;
  cancelOperation?(execution: ExecutionRef): Promise<void>;
  planRollback?(execution: ExecutionRef, target: string): Promise<string>;
}
~~~

Đây là interface **minh họa**, không hứa mọi backend hỗ trợ <code>cancel</code>, <code>rollback</code> hoặc <code>preview diff</code> giống nhau.

### 14.1. Mẫu capabilities

| Capability | GitOps backend | API backend |
| --- | --- | --- |
| Propose desired change | Create PR/commit | POST/PATCH deployment intent |
| Review/approval | PR/check/merge policy | Native approval workflow |
| Observe operation | Git change + CD status | Native operation/status |
| Preview diff | Git diff/rendered diff | API dry-run/plan nếu có |
| Reconcile drift | GitOps controller | Backend-specific |
| Pause/resume | CD/rollout API nếu hỗ trợ | API nếu hỗ trợ |
| Cancel pending | Close PR/sync request với điều kiện | Cancel operation nếu backend hỗ trợ |
| Rollback | Revert/create commit | Revision update/native rollback |
| Status history | Git/CD event history | Deployment audit/operation history |

Không đưa ra nút “Cancel deployment” khi backend chỉ có thể đóng PR nhưng rollout đã bắt đầu; phải giải thích rõ hành động cancel áp dụng **đến đâu**.

### 14.2. Không che capability gap bằng trạng thái giả

Nếu backend A hỗ trợ canary còn backend B không, API nên từ chối rollout profile canary ở B với <code>UNSUPPORTED_ROLLOUT_PROFILE</code> hoặc đề xuất path được hỗ trợ. Không tự coi “start deployment” tương đương canary.

### 14.3. Tách public contract khỏi vendor fields

Một ứng dụng vẫn chọn <code>rollout-profile:production-standard</code> khi backend được thay. Trường như GitOps project ID, CI native job ID, cluster name nên nằm trong verified bindings/adapter; chỉ expose khi phục vụ debug với quyền phù hợp.

## 15. Identity và phân quyền theo hai mô hình

IDP là một **cổng vào quyền lực**. Người dùng có thể yêu cầu thay đổi production bằng một API có credential tích hợp. Vì vậy phải thiết kế *ai yêu cầu*, *ai thực thi*, *ai phê duyệt*, *ai quan sát* riêng.

### 15.1. Ba identity quan trọng

- **Human/service principal:** người hoặc automation gọi IDP.
- **IDP integration principal:** identity mà adapter dùng để tạo Git change hoặc gọi deployment service.
- **CD execution identity:** controller/agent áp dụng thay đổi vào runtime.

Không nên dùng identity của developer để impersonate backend một cách không kiểm soát; cũng không để CD job dùng integration token của IDP nếu token đó có quyền trên nhiều tenant.

### 15.2. RBAC/ABAC theo phạm vi

Quyền được kiểm tra trên:

- Component/owner/team.
- Environment và service criticality.
- Artifact digest/release eligibility.
- ConfigurationRevision.
- Hành động: request, approve, deploy, rollback, cancel, view logs.
- Trust level, change window, incident exception.
- Backend binding và target resource.

Một developer biết tên <code>environment:production</code> của team khác không tự được deploy vào đó.

### 15.3. Policy enforcement tại backend

IDP kiểm tra quyền để phản hồi sớm, nhưng native Git/CI/CD controller và runtime admission phải duy trì guardrails cốt lõi. Nếu một user bỏ qua portal và gọi CD API trực tiếp, họ vẫn không được deploy artifact chưa phê duyệt.

## 16. Artifact, config và release evidence phải đi cùng nhau

Từ commit C, trusted CI tạo artifact digest D. Một deployment request chọn **D + configuration revision P + environment E**.

~~~mermaid
flowchart LR
    C["App commit C"] --> B["Trusted build run B"]
    B --> D["Artifact digest D"]
    B --> TEST["Test/provenance evidence"]
    D --> RELEASE["Release decision for target E"]
    TEST --> RELEASE
    P["Config revision P"] --> RELEASE
    RELEASE --> INTENT["DeploymentIntent D+P+E"]
    INTENT --> EXEC["GitOps or API backend"]
    EXEC --> OBS["Observed runtime D+P"]
~~~

### 16.1. Đừng dùng mutable tag làm identity

<code>booking-api:production</code> có thể chuyển sang digest khác. Trước khi approval/deployment, resolve và pin digest. Nếu tag đổi sau approval, runtime vẫn phải kéo đúng digest được chấp thuận hoặc từ chối do conflict.

### 16.2. Test subject phải chính xác

Test report từ commit C có thể chứng minh source-level tests, nhưng không tự chứng minh image D đã được chạy smoke test. Release policy cần biết **subject: commit, build, artifact digest hay deployment revision**.

### 16.3. Cấu hình môi trường khác nhau không buộc rebuild

Staging có config S và production có config P. Cùng D vẫn là một artifact; runtime config/secret bindings khác phải được versioned và kiểm tra. Nếu ứng dụng cần build-time config, phải công bố artifact variants, không giả chúng là một digest.

### 16.4. Database schema và các tài nguyên phụ thuộc

Một deployment có thể kèm database migration, topic/queue permissions hoặc feature rollout. **Image rollback không tự rollback dữ liệu**. Cần kế hoạch compatibility và operation riêng cho destructive changes.

## 17. Desired, effective, last-applied và observed

Một API/portal chất lượng phải trình bày những lớp trạng thái sau:

| Lớp | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Requested** | Caller muốn gì? | D + P19 đến production |
| **Admitted desired** | Đã ghi intent và authz chưa? | Generation 7 |
| **Effective** | Policy/placement/runtime class resolve thành gì? | D + P19, rollout canary |
| **Last-applied** | CD thực sự đã gửi revision nào? | Git commit G7 hoặc native execution N7 |
| **Observed** | Runtime thực đang chạy gì? | D-cũ ở 1/3 replicas, D mới ở 2/3 |
| **Conditions/health** | Điều kiện release hiện đạt không? | RolloutComplete=False |
| **Operation** | Lần thay đổi đã kết thúc chưa? | Progressing |

### 17.1. Ví dụ trạng thái đang hội tụ

~~~yaml
metadata:
  id: booking-api-production
  generation: 7
spec:
  artifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  configurationRevisionRef: config-revision:org-rental/booking-prod-19
effective:
  resolvedGeneration: 7
  rolloutProfileRef: rollout-profile:org-rental/production-canary
  policyRevisionRef: policy:org-rental/release-prod-v5
status:
  phase: Progressing
  observedGeneration: 6
  observedArtifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  observedConfigRevisionRef: config-revision:org-rental/booking-prod-18
  conditions:
    - type: DesiredRevisionApplied
      status: "False"
      reason: ReconciliationPending
    - type: PreviousRevisionServing
      status: "True"
      reason: HealthyFallback
~~~

Workload cũ có thể khỏe, nhưng request generation 7 **chưa được triển khai hoàn tất**.

### 17.2. Git merge không có nghĩa rollout thành công

GitOps PR merged cập nhật desired source. Chỉ CD/runtime mới quan sát được digest/config thực. Tương tự, Deployment API trả HTTP 202/operation success có thể chỉ nghĩa executor đã accept/apply; cần đọc contract để biết khi nào runtime health được xác nhận.

### 17.3. Effective revision độc lập với generation

Policy/default/placement có thể đổi dù user spec không đổi. Nếu desired gen7 giữ nguyên nhưng effective policy v6 thay v5, cần quan sát runtime phù hợp revision mới. Không chỉ so <code>observedGeneration == generation</code>.

### 17.4. Stale/Unknown phải được hiển thị

Khi CD status không truy cập được, <code>Ready</code> được quan sát hôm qua không nên tiếp tục được hiển thị như dữ liệu realtime. Ghi <code>observedAt</code>, source và ngưỡng freshness; chuyển thành <code>Unknown/Stale</code> nếu chưa xác minh được.

## 18. Concurrency: nhiều thay đổi vào một môi trường

Một deployment có thể nhận hai requests gần nhau: D1 từ release manager A và D2 từ automation B. Nếu không có kiểm soát, request đến muộn có thể ghi đè request mới.

### 18.1. GitOps

- IDP tạo PR dựa trên base commit G1.
- Trong lúc review, một PR khác được merge tạo G2.
- PR cũ phải rebase/revalidate policy/approval.
- Không auto-merge chỉ vì source branch từng pass tests.
- Kiểm tra target digest/config và owner trên revision cuối.
- Nếu conflict không giải được, báo owner review.

### 18.2. Deployment API

- Sử dụng <code>expectedRevision</code>/<code>ETag</code> và compare-and-swap khi backend hỗ trợ.
- Hoặc tạo queue/lock theo <code>componentRef + environmentRef</code>.
- Định nghĩa supersession, cancellation và last-writer policy rõ.
- Tránh thực thi hai rollout cùng workload nếu CD engine không hỗ trợ.

### 18.3. Một lỗi có ích

~~~json
{
  "error": {
    "code": "DEPLOYMENT_REVISION_CONFLICT",
    "message": "Desired deployment đã thay đổi sau khi request được tạo.",
    "retryable": false,
    "currentRevisionRef": "deployment-revision:org-rental/booking-prod-43",
    "nextActions": [
      {"action": "REVIEW_CURRENT_REVISION", "label": "Xem và so sánh bản triển khai mới"}
    ],
    "requestId": "req-deploy-42"
  }
}
~~~

Không “retry với quyền ghi đè” tự động trên production nếu người khác vừa deploy một revision khác.

## 19. Idempotency và timeout sau dispatch

Tích hợp Git/Deployment API đều có failure mode “backend đã nhận request nhưng IDP chưa ghi được kết quả”.

### 19.1. Idempotency key

~~~text
POST deployment D+P19, Idempotency-Key K
  → IDP ghi operation O42
  → Dispatch Git change hoặc native API request

Client timeout rồi gửi lại K với cùng payload
  → Trả O42, không tạo change/job mới.

Client dùng K nhưng payload đổi thành D2+P19
  → Conflict.
~~~

Key cần scope theo caller/tenant/action, cùng request fingerprint; không dùng chỉ tên component hoặc tag làm khóa duy nhất.

### 19.2. Dispatch timeout

- Nếu Git provider trả timeout, tìm PR/commit theo correlation marker trước khi tạo lại.
- Nếu Deployment API timeout, truy native operation theo idempotency/correlation nếu có.
- Nếu backend không hỗ trợ lookup, ghi <code>DispatchUnknown</code> và thực hiện reconciliation có kiểm soát.
- Không hứa **exactly-once execution** chỉ bằng một header ở IDP khi backend có khả năng tạo duplicate.
- Ghi audit mọi attempts và native refs.

### 19.3. Hủy không đồng nghĩa rollback

Đóng PR chưa merge có thể ngừng desired change. Hủy một CD operation đang chạy có thể để lại trạng thái đã apply một phần. Rollback là **một action riêng**, cần xác định artifact/config trước và trạng thái dữ liệu.

## 20. Event, polling và reconciliation

Git providers, CD controllers và Deployment APIs có thể phát webhook. Các event không được đảm bảo luôn đến đúng thứ tự hoặc chỉ một lần.

~~~mermaid
sequenceDiagram
    participant Backend as Git/CD backend
    participant Webhook as Event adapter
    participant Store as IDP operation store
    participant Poll as Reconciliation loop
    Backend-->>Webhook: status event (có thể trùng/trễ)
    Webhook->>Webhook: Verify sender + scope + event ID
    Webhook->>Store: Guarded state transition
    Poll->>Backend: Query current authoritative state
    Backend-->>Poll: Current revision/health
    Poll->>Store: Correct stale projection
~~~

### 20.1. Một event envelope giả định

~~~json
{
  "eventId": "event-deploy-42-3",
  "sourceSystem": "cd-controller:org-rental/prod",
  "operationId": "op-deploy-42",
  "nativeOperationId": "native-8742",
  "deploymentRef": "deployment:org-rental/booking-api-production",
  "desiredGeneration": 7,
  "eventType": "RolloutProgressed",
  "observedDigest": "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
  "observedAt": "2026-12-01T09:12:00Z"
}
~~~

Adapter phải kiểm chứng sender, signature/mTLS phù hợp, replay constraints, tenant/target mapping và transition guard. Không cho sự kiện tự khai một deployment của tenant khác là <code>Ready</code>.

### 20.2. Event đến sai thứ tự

Một <code>gen6 Ready</code> đến sau <code>gen7 Progressing</code> không cho phép IDP nói gen7 Ready. Dùng generation/native revision và state machine, không chỉ timestamp máy gửi.

### 20.3. Không phụ thuộc webhook 100%

Mất webhook, queue outage hoặc rate limit có thể làm projection stale. Cần periodic reconciliation dựa trên native Git/CD/API và runtime observation. Truy vấn authoritative source khi cần xác nhận cho production promotion hoặc rollback.

## 21. Approval, release policy và native guardrails

Một đường triển khai cần hai lớp quyết định tách biệt:

**Có được phép tạo desired change?** Xác thực, ownership, artifact trust, environment entitlement, cấu hình an toàn.

**Có được phép áp dụng và tiếp tục rollout?** Change approval/merge/native CD gate, admission, health/canary metrics, target capacity và runtime rights.

### 21.1. Ma trận gate theo môi trường

| Kiểm tra | Development | Staging | Production |
| --- | --- | --- | --- |
| Artifact digest | Có trong golden path | Bắt buộc | Bắt buộc |
| Source/build provenance | Theo class | Verified theo policy | Trusted builder và release policy |
| Required tests | Fast feedback | Integration/smoke | Release + target-specific checks |
| Config/IAM/network | Sandbox policy | Staging policy | Production policy |
| Approval | Có thể tự động | Theo risk | Theo change/risk policy |
| GitOps review | Có thể direct change theo quyền | PR hoặc checks | Protected branch/review nếu dùng GitOps |
| CD admission | Theo capability | Verified artifact/config | Defense in depth |
| Rollout | Basic | Staging verification | Canary/progressive/abort |
| Health | Basic | Readiness/smoke | SLO/health/alerts |

Không đặt ngưỡng hoặc thời hạn duyệt “chuẩn” nếu tổ chức chưa quyết định. Gate phải phản ánh service criticality, environment và security requirements.

### 21.2. Giữ native controls

- GitOps: CODEOWNERS, required checks, branch protection, signed commits nếu đã dùng.
- Deployment API: backend authz, native environment approval, policy và audit.
- Runtime: admission restrictions, image trust, least privilege, resource policy.
- Registry: immutable digest, pull entitlements.
- CI: trusted builder và provenance.

IDP không được tạo “đường nhanh” lách những control này. Pre-check ở portal chỉ là hỗ trợ sớm, không thay thế enforcement ở backend.

### 21.3. Approval gắn với subject

Phê duyệt cho D+P19 vào production không tự cho phép D2 hoặc P22. Nếu PR bị chỉnh hoặc API request thay config sau approval, revalidate/approval policy phải kiểm tra scope quyết định.

## 22. Runtime configuration và secrets theo mô hình đã chọn

### 22.1. Cấu hình riêng cho environment

~~~yaml
apiVersion: idp.example/v1
kind: ConfigurationRevision
metadata:
  id: booking-production-config-19
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/production
  sources:
    configRepositoryRef: repository:org-rental/deployment-config
    configCommit: "a7b53f0ad492c4e687fb4ec0eb8b66f2ce5324b6"
    policyRevisionRef: policy:org-rental/workload-prod-v6
  runtime:
    replicas: 3
    databaseRef: logical-db:org-rental/booking-prod
    secretRefs:
      - secret-ref:org-rental/booking-db-credentials
    featureProfileRef: feature-profile:org-rental/booking-prod-22
~~~

Một Deployment API cũng có thể quản lý revision nội bộ thay vì Git commit. Quan trọng là **config ID/version và source/provenance** được giữ.

### 22.2. Không xem secret manager như Git text file

Secrets cần quyền riêng, rotation, audit và khả năng thu hồi. GitOps/Deployment API lưu references hoặc encrypted configuration theo cơ chế đã được phê duyệt, không lộ plaintext trong deployment history. Một secret rotate có thể làm runtime thay behavior dù image digest và Git config commit không đổi.

### 22.3. Kết hợp app config và platform policy

Developer khai báo logical database ref, replica bounds hoặc feature profile; platform resolve namespace, IAM, network policy và resource class. Desired request khác **effective configuration**; runtime observation phải xác nhận đã áp dụng đúng revision được phép.

## 23. Progressive delivery và rollout strategy

Dù desired source là Git hay API, deployment controller có thể sử dụng canary, blue/green, rolling hoặc batch.

| Strategy | Ý tưởng | Phù hợp | Cần kiểm soát |
| --- | --- | --- | --- |
| Rolling update | Thay dần replicas | Service với readiness tốt | MaxUnavailable/surge, DB compatibility |
| Canary | Phát traffic nhỏ tới digest mới rồi mở rộng | Service có telemetry và routing | Metric/traffic representativeness |
| Blue/green | Hai nhóm runtime, chuyển routing | Cần cutover nhanh | Data compatibility và resource cost |
| Batch/job release | Thay phiên bản job | Scheduler/batch | Retry semantics, duplicate work |
| Worker consumer rollout | Thay dần consumer instances | Queue/message processing | Rebalancing, idempotency, lag |
| Stateful rollout | Có điều phối data/persistence | Database/cache/stateful services | Backup, ordering, quorum và rollback |

### 23.1. Gate canary

- Error rate/latency so với baseline.
- Readiness/restarts.
- Business success metrics trong phạm vi privacy.
- Queue lag và DB errors.
- SLO/error budget nếu có.
- Đủ mẫu quan sát; nếu thiếu dữ liệu, trả <code>Inconclusive/Paused</code> chứ không tự Passed.

### 23.2. Rollout không nhất thiết đi hết ngay

Có thể có trạng thái:

~~~yaml
status:
  phase: Progressing
  rollout:
    strategy: canary
    canaryTrafficPercent: 10
    targetDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    previousDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    analysisPhase: Running
  conditions:
    - type: FullRolloutReady
      status: "False"
      reason: CanaryAnalysisPending
~~~

Một canary ở 10% traffic **không đồng nghĩa toàn bộ production đã chạy artifact mới**.

### 23.3. Giao diện IDP không thay metric source

Portal chỉ tổng hợp health decisions; metric provider, CD controller hoặc analysis service có thẩm quyền phải quyết định gate. Nếu telemetry unavailable, không biến kết quả thành green mặc định.

## 24. Rollback và forward-fix theo từng mô hình

Một deployment fail có thể cần quay về known-good digest/config, nhưng không phải mọi thay đổi đều đảo ngược được.

### 24.1. GitOps rollback

- Xác định known-good desired revision G-old, artifact D-old và config P-old.
- Kiểm tra liệu rollback có hợp lệ với data/schema/current policy không.
- Tạo revert/new commit/PR để desired trở về D-old+P-old theo quy trình.
- Không tự sửa lịch sử Git; giữ audit và commit mới.
- CD reconcile rồi xác nhận observed digest/config/health.
- Nếu GitOps controller đang tạm ngừng, cần runbook khôi phục quyền điều khiển.

### 24.2. Deployment API rollback

- Truy native deployment history và known-good revision.
- Kiểm tra API có hỗ trợ rollback hay chỉ tạo deployment intent mới.
- Tạo operation mới hướng tới D-old+P-old trong quyền.
- Theo dõi native operation, rollout và observed health.
- Không báo rollback thành công chỉ vì API trả Accepted.

### 24.3. Known-good record

~~~yaml
componentRef: component:org-rental/booking-api
environmentRef: environment:org-rental/production
knownGood:
  artifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  configurationRevisionRef: config-revision:org-rental/booking-prod-18
  desiredRevisionRef: git-revision:org-rental/deploy-prod-41
  observedHealthRef: health:org-rental/booking-prod-41
  verifiedAt: "2026-11-30T17:00:00Z"
~~~

Đừng dùng tag <code>previous</code> làm nguồn duy nhất. Tag có thể đổi, và cùng digest khác config cũng có thể lỗi.

### 24.4. Database migration có thể làm rollback không an toàn

Nếu image mới đã ghi dữ liệu không tương thích, image cũ có thể không đọc được. Một chiến lược thường gặp là **expand → migrate → contract**, với compatibility window, backup và data rollback/forward-fix plan. Không tự tạo rollback tự động khi chưa hiểu ảnh hưởng dữ liệu.

## 25. Xử lý lỗi: từ API, Git, CD tới runtime

| Error code minh họa | Triệu chứng | Nguồn/next action |
| --- | --- | --- |
| <code>DEPLOYMENT_BINDING_NOT_FOUND</code> | Component/environment chưa có backend | Catalog/platform owner |
| <code>DEPLOYMENT_TARGET_UNAUTHORIZED</code> | Caller không có quyền target | Team/environment owner |
| <code>ARTIFACT_NOT_VERIFIED</code> | Digest/evidence không đạt | CI/security/registry |
| <code>CONFIG_POLICY_DENIED</code> | P vi phạm environment policy | Sửa config hoặc xin exception |
| <code>GIT_CHANGE_CONFLICT</code> | Base branch đã thay khi tạo PR | Rebase/revalidate/owner review |
| <code>GIT_APPROVAL_PENDING</code> | PR chưa được duyệt | Reviewer/approval authority |
| <code>GIT_CHANGE_MERGE_FAILED</code> | Merge/check/branch rules chặn | Sửa checks hoặc conflicts |
| <code>GITOPS_SYNC_PENDING</code> | Desired commit mới chưa được apply | CD controller/refresh |
| <code>DEPLOYMENT_API_UNAVAILABLE</code> | Không gửi được request | Retry/backoff/incident |
| <code>DISPATCH_RESULT_UNKNOWN</code> | Timeout sau native API call | Correlation lookup, không retry mù |
| <code>DEPLOYMENT_REVISION_CONFLICT</code> | Có thay đổi desired cạnh tranh | So sánh/serializing |
| <code>REGISTRY_PULL_DENIED</code> | Runtime không có quyền kéo image | Scoped pull identity |
| <code>IMAGE_DIGEST_NOT_FOUND</code> | Registry/mirror thiếu artifact | Verify replication/GC |
| <code>ADMISSION_POLICY_BLOCKED</code> | Runtime reject workload | Policy violation/next action |
| <code>ROLLOUT_NOT_READY</code> | Image được apply nhưng health chưa đạt | Readiness/events/dependencies |
| <code>CANARY_METRIC_INCONCLUSIVE</code> | Thiếu dữ liệu đủ tin cậy | Pause/review/telemetry |
| <code>DEPLOYMENT_OBSERVATION_STALE</code> | Status backend quá cũ | Query/reconcile/incident |
| <code>ROLLBACK_INCOMPATIBLE</code> | Schema/data không cho quay lại | Forward-fix/data recovery |

### 25.1. Không trộn lỗi source và lỗi integration

Nếu code không build, developer sửa source/tests. Nếu GitOps controller không pull được registry, platform/CD operator xử lý. Nếu adapter tạo PR sai đường dẫn, đội IDP integration chịu trách nhiệm. Error envelope phải có <code>stage</code>, <code>reasonCode</code>, <code>sourceSystem</code>, <code>requestId/operationId</code> và <code>nextActions</code> phù hợp.

### 25.2. Phân loại retry

| Lỗi | Retry? | Điều kiện |
| --- | --- | --- |
| Read/query API timeout | Có điều kiện | Backoff, freshness |
| Create PR timeout | Không mù | Lookup correlation/branch/commit trước |
| Deployment API dispatch timeout | Không mù | Query native operation |
| Policy denied | Không | Sửa yêu cầu hoặc approval |
| Image pull rate limited | Có điều kiện | Backoff/quota/capacity |
| Rollout health failed | Không tự lặp vô hạn | Điều tra, pause, rollback/forward-fix |
| Destructive migration failed | Cần runbook riêng | Data integrity và idempotency |

## 26. Sự cố vận hành và runbook

### 26.1. GitOps PR đã merge nhưng ứng dụng không đổi

1. Kiểm tra Git commit G và đúng branch/path/target.
2. Xác định GitOps controller thực sự đang theo dõi G chưa.
3. Kiểm tra sync policy, health, permissions, admission và diff.
4. Kiểm tra target image digest/config đã render đúng.
5. Đọc runtime events/pull/errors.
6. Nếu application vẫn phục vụ revision cũ, hiển thị Progressing/Blocked thay vì Ready.
7. Sửa nguyên nhân theo source authority; không patch runtime cạnh tranh.

### 26.2. Deployment API trả thành công nhưng runtime Degraded

Xác định success nghĩa là **job executed** hay **rollout Ready** trong native contract. Đọc observed digest, config, health probes, service dependencies, resource quota, registry pulls và canary metrics. Không đổi build history sang Failed vì deployment lỗi.

### 26.3. IDP portal báo Ready nhưng CD mất kết nối

Kiểm tra <code>lastObservedAt</code>, adapter queue/webhook, polling error. Hạ trạng thái về Unknown/Stale nếu không thể chứng minh hiện tại. Không tiếp tục hiển thị green vô thời hạn.

### 26.4. Hai controllers liên tục thay image

Tìm field ownership: GitOps, native API, HPA/operator, manual patch. Chọn writer có thẩm quyền, dừng đường cạnh tranh, cập nhật desired source và audit cutover. Không giải quyết bằng cách tắt reconciliation vĩnh viễn.

### 26.5. Emergency patch khi GitOps đang quản lý

Nếu policy cho break-glass, ghi incident ref, approver, target, time limit và exact change. Sau mitigation, cập nhật Git desired/ownership phù hợp hoặc rollback emergency patch trước khi reconciliation hoạt động lại. Không giữ hai desired states âm thầm.

## 27. Multi-environment và promotion: giữ cùng artifact

Một workflow đúng có thể như sau:

~~~mermaid
flowchart LR
    CI["Trusted CI C→D"] --> ST["Staging deployment D+S"]
    ST --> TEST["Staging verification"]
    TEST --> POL["Release policy + approval"]
    POL --> PROD["Production deployment D+P"]
    PROD --> OBS["Observed D+P Ready"]
~~~

Dù staging dùng GitOps và production dùng Deployment API, **artifact digest D phải được giữ** theo build-once contract. Config S/P, rollout authority và runtime observation có thể khác.

### 27.1. Mỗi environment có binding riêng

~~~yaml
componentRef: component:org-rental/booking-api
deploymentBindings:
  - environmentRef: environment:org-rental/staging
    executionMode: gitops
    backendRef: cd-backend:org-rental/staging-gitops
  - environmentRef: environment:org-rental/production
    executionMode: deployment-api
    backendRef: cd-backend:org-rental/prod-deployment-service
~~~

Đây là một **mô hình hybrid có phân vùng quyền rõ**, không phải hai writers cùng target.

### 27.2. Production có thể dùng mirror

Nếu registry vùng production phải mirror artifact D, kiểm tra object target, digest/evidence và pull quyền trước deploy. Nếu công cụ copy rewrite manifest làm digest thành D2, không tự khẳng định “same digest”; cần verify mapping/attestations mới hoặc đổi phương án copy để giữ identity.

### 27.3. Không áp permission staging cho production

Staging runtime identity không cần quyền production registry/secret; production CD không cần CI publish credential. Luồng thống nhất về UX không có nghĩa mọi environment chia sẻ credentials hoặc IAM.

## 28. Hybrid GitOps + API: cách kết hợp hợp lệ

Một hệ thống có thể dùng **API làm entry point** và **GitOps làm executor**:

~~~mermaid
flowchart TD
    DEV["Developer / IDP API"] --> INTENT["Validate DeploymentIntent"]
    INTENT --> GIT["Create/change desired GitOps commit"]
    GIT --> CONT["GitOps reconciler"]
    CONT --> RUN["Runtime"]
    RUN --> OBS["Status → IDP API"]
~~~

Đây **không phải hai writers** vì API chỉ tạo change vào Git source; controller vẫn là bên apply.

### 28.1. Một kiểu hybrid khác

GitOps quản lý deployment spec; CD API chỉ dùng để **quan sát, chạy sync, pause/resume rollout** trong giới hạn field ownership được định nghĩa. Không để API ghi trực tiếp image nếu Git đang là owner của image field.

### 28.2. Trường hợp không chấp nhận

- Portal patch Kubernetes image trực tiếp, GitOps vẫn auto-sync image từ Git.
- CI deploy qua native API cùng lúc GitOps quản lý deployment đó.
- Hai repo GitOps khác nhau đều reconcile cùng Kubernetes resource mà không có ownership model.
- API backend có desired store riêng nhưng GitOps vẫn tự heal về state khác.

### 28.3. Chuyển quyền từ GitOps sang API backend

Cần một migration/cutover:

1. Inventory ownership và current desired/observed revision.
2. Chuẩn bị API backend nhận state và policy tương đương.
3. Kiểm thử staging/canary với scope nhỏ.
4. Đóng/disable writer cũ cho resource/field mục tiêu theo runbook.
5. Import/apply desired state sang writer mới theo concurrency guard.
6. Xác minh observed state và health không đổi ngoài ý định.
7. Chuyển catalog binding/executionMode và support owner.
8. Kiểm thử rollback/cutback; lưu audit và backup.
9. Chỉ sau đó retire path cũ.

Không chuyển chỉ bằng cách đổi dropdown <code>executionMode</code> trong portal.

## 29. Kế hoạch onboarding từng bước

### 29.1. Giai đoạn A — Inventory và ranh giới

- Liệt kê service/environment đang deploy bằng CI, GitOps hoặc API.
- Ghi source of truth, writer, controllers, native approvals và owner.
- Đối chiếu cluster/namespace/project mapping từ catalog.
- Đếm các manual deploy paths hoặc shadow automations có thể cạnh tranh.
- Đặt mục tiêu developer experience và security baseline.

### 29.2. Giai đoạn B — Read-only federation

IDP hiển thị desired revision, observed runtime, artifact digest, backend health, native logs và support links. **Chưa bật quyền ghi mới.** Đây là bước kiểm tra mapping và status semantics rủi ro thấp.

### 29.3. Giai đoạn C — Typed intent và adapters

- Chuẩn hóa DeploymentIntent, operation, release/evidence refs.
- Adapter GitOps tạo PR/change đúng repo/path.
- Adapter API gọi đúng backend binding và scope.
- Identity/permission theo component–environment.
- Đọc status native, xử lý timeout/webhook/reconciliation.
- Thử contract/negative tests trước production.

### 29.4. Giai đoạn D — Pilot self-service

Chọn một service/staging với rollback rõ. Bật deployment qua IDP nhưng giữ cùng execution authority. Kiểm tra status, logs, concurrent changes, policy, scope và UX. Sau đó mở rộng các risk classes có kiểm soát.

### 29.5. Giai đoạn E — Production và dọn đường cũ

Production cần artifact/evidence verification, approval, progressive delivery và incident route. Chỉ gỡ legacy/manual writers sau khi đã biết golden path hoạt động; không xóa lịch sử Git/CI/CD và rollback artifacts quá sớm.

### 29.6. Definition of Done cho một component–environment

- [ ] Chỉ có một writer có thẩm quyền cho desired image/config.
- [ ] Catalog binding và execution mode đúng/backend reachable.
- [ ] Artifact digest/evidence/approval được verify.
- [ ] API/PR path enforce quyền bằng principal thật.
- [ ] Desired và observed revisions được phân biệt.
- [ ] Operation idempotency và concurrency được thử.
- [ ] Error diagnostics dẫn đúng owner.
- [ ] Rollback/forward-fix có runbook.
- [ ] Không tạo bypass từ native CI/manual deploy.
- [ ] Developer biết xem tình trạng và nhận hỗ trợ ở đâu.

## 30. Bộ kiểm thử hợp đồng cho GitOps và Deployment API

| Test case | Kỳ vọng |
| --- | --- |
| Owner deploy component mình tới staging | Request accepted và backend đúng binding |
| Caller thuộc team khác deploy production | Denied ở IDP/backend |
| IDP nhận native admin URL do user nhập | Reject/ignore, không dùng privileged integration token |
| Artifact chỉ có mutable tag | Resolve/pin digest hoặc reject |
| Artifact provenance không đủ trust | Release blocked |
| GitOps PR dùng base commit cũ | Rebase/revalidate hoặc conflict |
| PR merge đổi digest so với approval | Admission/revalidation chặn |
| GitOps PR merged, CD chưa sync | Desired updated, observed Pending/Progressing |
| GitOps synced nhưng pod ImagePullBackOff | Chưa Ready; diagnostic pull failure |
| GitOps self-heal đẩy lại manual patch | Phát hiện writer conflict, không retry patch vòng lặp |
| API backend trả 202 | Operation Accepted, không báo runtime Ready |
| API dispatch timeout sau khi backend tạo job | Correlate/lookup trước retry |
| Retry cùng idempotency key/payload | Cùng operation, không duplicate rollout |
| Cùng key payload khác | Conflict |
| Hai requests cùng environment khác artifact | Concurrency guard/supersession rõ |
| Webhook duplicate/đến trễ | Không tạo duplicate/không downgrade revision |
| Gen6 Ready đến sau Gen7 Progressing | Không đánh dấu gen7 Ready |
| CD API unreachable | Unknown/Stale, không giữ green giả |
| Runtime chạy D mới nhưng config P cũ | Condition ConfigApplied=False/Unknown |
| Canary chưa đủ metric | Paused/Inconclusive, không Passed |
| Backend không hỗ trợ cancel | Trả capability error, không báo Cancelled giả |
| Runtime principal thiếu pull permission | Deployment blocked, hướng sửa quyền |
| GitOps và API cùng ghi same image field | Test phát hiện/architecture chặn |
| Rollback target có DB schema incompatibility | Block/require remediation plan |
| Rollback candidate bị GC | Retention policy phải bảo vệ |
| API scope vượt tenant | Backend từ chối và không lộ sensitive config |
| Secret rotate không đổi image | Config/secret version observation phù hợp |
| Promotion staging→prod | Cùng digest nếu product contract yêu cầu |
| Multi-platform artifact thiếu evidence một architecture | Không tuyên bố verified toàn bộ |
| Schema/adapter version nâng cấp | Client cũ trong supported window vẫn hoạt động |

### 30.1. Contract tests cho adapter

Mỗi adapter cần chứng minh:

- **Capability discovery:** backend hỗ trợ action/strategy nào.
- **Intent mapping:** component/environment → đúng native target.
- **Authorization:** không vượt quyền tenant/team/environment.
- **Idempotency:** retry không tạo duplicate ngoài giới hạn đã công bố.
- **Status fidelity:** native phases → IDP phases không làm sai semantics.
- **Observed revision:** không giả Ready khi chưa có runtime evidence.
- **Diagnostic completeness:** error code/source/link đúng.
- **Security:** không nhận untrusted URL, token hoặc event.
- **Concurrency:** không ghi đè revision mới không được phép.
- **Recovery:** mất webhook/timeout được reconciliation.

### 30.2. End-to-end test

Từ component trong catalog → source commit → trusted build digest D → release policy → GitOps change hoặc API operation → runtime observed D+P → rollback candidate. Dùng principal thật, stage environment được kiểm soát và kiểm tra cả luồng âm tính.

## 31. Các anti-pattern thường gặp

| Anti-pattern | Hậu quả | Thay bằng |
| --- | --- | --- |
| Bắt mọi service dùng GitOps dù đã có CD API tốt | Chuyển đổi tốn kém, UX gượng ép | Chọn theo operational contract |
| Xây một CD engine mới trong IDP | Hai executors, guardrail phân kỳ | Tích hợp backend hiện hữu |
| Portal patch resource GitOps-managed | Drift và writer tug-of-war | Ghi desired Git source |
| API gọi cluster admin bằng target do user nhập | Confused deputy, vượt quyền | Verified catalog binding |
| Coi Git merge là deployment Ready | False green | Runtime observed revision |
| Coi HTTP 202 là deploy xong | False green | Operation tracking + health |
| Không tách source app commit và config Git commit | Không truy vết đúng | Source C + desired G |
| Sử dụng tag mutable làm image identity | Production chạy bytes không rõ | Digest pin/verification |
| Rebuild image khi production deploy | Không dùng artifact staging đã test | Build once, promote |
| Staging secret/credential dùng cho production | Mở rộng quyền/rò rỉ | Per-environment identity |
| Dùng một API user-supplied arbitrary script | Lộ executor internals/security | Typed intent + profiles |
| Chỉ kiểm tra policy trong portal | Backend có thể bypass | Native admission/enforcement |
| GitOps auto-sync mọi resource không xét delete | Có thể prune data | Resource-specific safety policy |
| Ignore toàn bộ drift để giữ manual hotfix | Mất source of truth | Break-glass + reconciliation |
| API backend không có history/observations | Khó audit/rollback | Revision/operation/evidence model |
| Retry tạo PR/API job mù khi timeout | Duplicate execution | Correlation lookup |
| Event cũ ghi đè current status | Sai Ready | Generation/state guards |
| Không công bố backend capabilities | Feature giả hoặc UX lỗi | Capability-aware self-service |
| Canary không có số liệu mà vẫn full rollout | Blast radius lớn | Pause/inconclusive policy |
| Rollback chỉ theo version tag | Không biết config/data | Known-good digest+config |
| Mở quyền CD trực tiếp cho mọi developer | Bypass change controls | Delegated identity/entitlement |
| Xóa native pipeline khi vừa bật portal | Mất đường support/rollback | Phased onboarding/cutover |
| Chỉ đo số lần Deploy click | Không đo giá trị thật | Lead time, Ready, recovery, feedback |

## 32. Quan sát vận hành và trải nghiệm developer

| Chỉ số | Định nghĩa tham khảo | Tác động tới sản phẩm |
| --- | --- | --- |
| **Request→desired accepted time** | Từ self-service request đến desired recorded | Latency IDP/approval |
| **Desired→observed Ready time** | Từ desired revision đến current Ready | CD/runtime hiệu quả |
| **Time to first actionable failure** | Từ lỗi tới reason/next action | Debuggability |
| **Git PR waiting time** | Thời gian chờ checks/approval/merge | Ma sát GitOps |
| **API dispatch latency** | Từ Accepted tới native operation acknowledged | Adapter/backend |
| **Stale status rate** | % projection quá ngưỡng freshness | Chất lượng quan sát |
| **False Ready rate** | Portal báo Ready sai current revision | Độ tin cậy |
| **Writer conflict incidents** | Hai hệ cùng cố đổi same field | Governance/design |
| **Duplicate deployment rate** | Operations trùng do retry/trigger | Idempotency |
| **Deployment success by backend/profile** | Tỷ lệ rollout đạt contract | Chất lượng golden path |
| **Rollback/forward-fix time** | Thời gian phục hồi hành vi mong muốn | Reliability |
| **Policy denial clarity** | % denial có reason/owner/next action | Khả năng tự sửa |
| **Artifact same-digest rate** | % promotion giữ digest đã duyệt | Supply-chain consistency |
| **Cross-tool context switches** | Số lần developer phải tự mở UI khác | Integration quality |
| **Support tickets/100 deployments** | Nhu cầu trợ giúp thủ công | Platform product maturity |
| **Developer satisfaction** | Feedback sau deploy/incident | Giá trị người dùng |

### 32.1. Phân nhóm đúng bối cảnh

Nên phân theo GitOps/API backend, environment, service class, criticality, rollout strategy, platform region và tenant. Không so production có change approval với sandbox trực tiếp rồi kết luận production “kém”.

### 32.2. Phân trách nhiệm theo nguyên nhân

Git PR waiting time thuộc release governance; API adapter errors thuộc IDP integration; CD health/reconcile thuộc CD operator; image build/test fail thuộc developer hoặc CI owner. Một dashboard cần phân loại để tối ưu đúng chỗ.

### 32.3. Chỉ số có thể bị chơi xấu

Cải thiện time-to-Ready bằng cách bỏ security checks hoặc không đợi runtime observation chỉ làm metric giả. Phải đo **quality/evidence coverage, false-green incidents và guardrail violations** cùng tốc độ.

## 33. Bài thực hành: chọn GitOps hay Deployment API cho booking-api và reporting-job

**Bối cảnh:** tổ chức đang triển khai IDP. <code>booking-api</code> chạy Kubernetes production có GitOps controller và protected deployment repo. <code>reporting-job</code> chạy trên một managed batch platform có Deployment API, hỗ trợ job revision/status/rollback và IAM. Cả hai được build qua CI hiện hữu, artifact OCI bất biến được lưu trong registry.

### 33.1. Nhiệm vụ A — Chọn mô hình và source of truth

1. Vẽ sơ đồ hai luồng từ portal tới runtime của từng component.
2. Xác định ai quản lý desired image/config, ai xác nhận observed health.
3. Giải thích vì sao booking-api không nên bị patch Kubernetes trực tiếp.
4. Giải thích vì sao reporting-job có thể không cần Git PR như đường duy nhất.
5. Định nghĩa <code>DeploymentBinding</code> cho mỗi component/environment.
6. Nêu những quyền cụ thể IDP integration principal cần cho mỗi backend.

### 33.2. Nhiệm vụ B — Thiết kế yêu cầu và kết quả

1. Viết DeploymentIntent của booking-api gồm digest D, production config P và rollout profile.
2. Thiết kế việc tạo PR GitOps có correlation marker, branch checks và approval.
3. Mô tả trạng thái khi PR merged nhưng observed vẫn digest D-old.
4. Thiết kế HTTP POST cho reporting-job qua Deployment API, có idempotency key.
5. Phân biệt native API operation Succeeded với batch job runtime health/trạng thái chạy.
6. Thiết kế error envelope nếu target API không hỗ trợ cancel nhưng developer nhấn Cancel.

### 33.3. Nhiệm vụ C — Quyền và an toàn

1. Tách human identity, IDP integration identity và CD execution identity.
2. Kiểm tra release eligibility/provenance/signature và đúng artifact subject.
3. Đưa ra một test “caller cố nhập cluster admin URL” và expected denial.
4. Thiết kế kiểm soát config revision để approval cho D+P không dùng được cho D+P2 ngoài quyền.
5. Xử lý secret refs và workload pull identity theo environment.
6. Định nghĩa rollback khi image cũ không còn tương thích database schema mới.

### 33.4. Nhiệm vụ D — Sự cố và test

1. GitOps sync bị lỗi pull image: tìm source lỗi và owner.
2. API dispatch timeout nhưng backend đã tạo operation: tránh tạo duplicate thế nào?
3. Có event gen6 Ready đến trễ sau gen7 Progressing: xử lý ra sao?
4. Hai requests promote hai digest khác nhau vào production: conflict policy nào?
5. Chọn mười test trong bảng contract tests để triển khai với principal thật.
6. Chọn năm metric đánh giá tốc độ, độ tin cậy và trải nghiệm developer.

### 33.5. Một phương án tham khảo

**Booking API:** IDP tạo PR/commit trong deployment GitOps repo, lưu change/revision ID, GitOps controller reconcile; portal không patch runtime. CI build digest D một lần; PR pin D+P, merge không tự là Ready. Controller trả observed digest/config và health.

**Reporting job:** IDP gọi Deployment API có typed intent và scoped principal; backend trả operation ID. Deployment revision/health lấy từ native API, không cố giả đây là GitOps. Có idempotency/correlation trước retry.

**Security:** ownership và environment authz ở IDP lẫn backend; registry/provenance verification; không cho client gửi raw cluster/token, plaintext secrets hay <code>Ready=True</code>.

**Recovery:** GitOps rollback bằng revert/new desired commit; API backend dùng revision update/rollback operation. Cả hai cần kiểm tra data/schema compatibility và xác nhận runtime state.

**Metrics:** desired→Ready time, duplicate execution rate, stale status rate, writer conflict incidents và developer satisfaction.

## 34. Câu hỏi tự kiểm tra

**Câu 1.** Có nút Deploy trong portal thì IDP có phải tự có Kubernetes admin token?  
**Đáp án:** Không. Nên ủy quyền qua GitOps/CD hoặc Deployment API có thẩm quyền, với scope phù hợp.

**Câu 2.** GitOps khác Deployment API chủ yếu ở chỗ có hay không có HTTP?  
**Đáp án:** Không. Khác quan trọng là ai giữ desired source và ai có quyền apply/reconcile.

**Câu 3.** IDP patch image trực tiếp khi GitOps quản lý cùng field có nguy hiểm?  
**Đáp án:** Có. Hai writers cạnh tranh có thể liên tục ghi đè nhau.

**Câu 4.** Git PR merged có nghĩa pod production đang chạy digest mới?  
**Đáp án:** Không. Cần CD/runtime observation.

**Câu 5.** API trả HTTP 202 có nghĩa rollout hoàn thành?  
**Đáp án:** Không. Đó là Accepted; phải theo operation và observed runtime.

**Câu 6.** Cùng source commit nhưng build lại cho production có bảo đảm cùng artifact?  
**Đáp án:** Không. Dùng digest đã được build/test/verify và promote nguyên artifact.

**Câu 7.** Có thể dùng GitOps ở staging và Deployment API ở production?  
**Đáp án:** Có, nếu mỗi target có writer authority riêng và policy thống nhất trong phạm vi cam kết.

**Câu 8.** Một GitOps API có thể cung cấp lệnh Sync mà không trở thành source desired?  
**Đáp án:** Có. Desired vẫn nằm trong Git; Sync chỉ điều khiển tiến trình reconcile.

**Câu 9.** Một deployment API chỉ chạy lệnh một lần có tự phát hiện drift về sau?  
**Đáp án:** Không nhất thiết. Phải kiểm tra backend có continuous reconciliation và observer không.

**Câu 10.** Nếu API dispatch timeout, nên gửi lại ngay để tiết kiệm thời gian?  
**Đáp án:** Không. Có thể backend đã tạo job; cần correlation/reconcile trước.

**Câu 11.** User có thể gửi <code>deploymentReady=true</code> để bỏ qua status?  
**Đáp án:** Không. Ready là kết quả quan sát của hệ thống có thẩm quyền.

**Câu 12.** Cùng digest ở staging và production có bảo đảm cùng hành vi?  
**Đáp án:** Không. Config, secrets, traffic, data và runtime khác.

**Câu 13.** Rollback image cũ có luôn an toàn sau database migration?  
**Đáp án:** Không. Cần đánh giá tương thích và kế hoạch phục hồi.

**Câu 14.** Nếu event gen6 Ready đến sau event gen7 Progressing, có thể đánh gen7 Ready?  
**Đáp án:** Không. Phải kiểm tra generation/operation/revision.

**Câu 15.** Vì sao cần <code>lastObservedAt</code>?  
**Đáp án:** Để biết trạng thái được xác nhận khi nào và phát hiện stale projections.

**Câu 16.** GitOps dùng PR có loại bỏ nhu cầu runtime admission policy không?  
**Đáp án:** Không. PR checks không thay enforcement ở đích.

**Câu 17.** Runtime pull identity có cần quyền push image không?  
**Đáp án:** Không. Chỉ pull scope cần thiết.

**Câu 18.** Có thể tự động tăng traffic canary khi không đủ metric?  
**Đáp án:** Không nên. Trả Inconclusive/Paused hoặc review theo policy.

**Câu 19.** Chuyển writer từ GitOps sang API chỉ cần đổi một field trong catalog?  
**Đáp án:** Không. Cần cutover, disable writer cũ, import desired và xác minh trạng thái.

**Câu 20.** Nếu GitOps và API đều cung cấp status, portal được xem là source of truth runtime?  
**Đáp án:** Không. Portal là projection; nguồn thực thuộc controller/runtime tương ứng.

## 35. Checklist triển khai một đường tích hợp đáng tin cậy

- [ ] Inventory và phân loại deployment authority cho từng component/environment.
- [ ] Xác định single writer/field ownership, không tạo đường ghi cạnh tranh.
- [ ] Service catalog có DeploymentBinding, owner và support route.
- [ ] User-facing DeploymentIntent chỉ chứa typed refs và lựa chọn hợp lệ.
- [ ] Artifact được pin digest; registry/provenance/test evidence được xác minh.
- [ ] Config revision và secret references tách khỏi image bytes.
- [ ] Authz theo caller, team, component, environment, action và policy.
- [ ] IDP integration identity không có quyền admin vượt phạm vi.
- [ ] GitOps path tạo PR/commit với branch checks, approval và audit.
- [ ] API path có native operation, idempotency, correlation và revision guard.
- [ ] Native backend/admission guardrails không bị bypass bởi portal.
- [ ] Desired/effective/last-applied/observed được mô hình hóa riêng.
- [ ] Ready gắn đúng digest/config/generation và runtime health.
- [ ] Webhooks được xác thực, de-dupe, chống stale và có reconciliation.
- [ ] Backend capabilities được công bố; không giả cancel/rollback/canary.
- [ ] Canary/rollout có health analysis, pause/abort và cảnh báo.
- [ ] Rollback chọn known-good artifact+config và đánh giá dữ liệu.
- [ ] GitOps sync và API execution đều có runbook lỗi/timeout/incident.
- [ ] Đã kiểm thử direct backend bypass, cross-tenant và concurrency.
- [ ] Có staged onboarding/cutover, bảo toàn lịch sử và rollback artifacts.
- [ ] Đo speed, status fidelity, duplicate writes, security và DX.
- [ ] Hướng dẫn developer cách xem native logs, diff, approval và next actions.
- [ ] Ghi STEP 4/readback hoàn thành không đồng nghĩa đã QA chuyên môn/triển khai production.

## 36. Tổng kết

**Tích hợp GitOps hoặc API triển khai theo mô hình vận hành đã chọn** là bài toán **giữ quyền điều khiển nhất quán** trong khi cung cấp một trải nghiệm self-service thống nhất cho developer. Với GitOps, IDP tạo thay đổi vào **desired source** và để reconciler có thẩm quyền áp dụng. Với Deployment API, IDP gửi **typed intent** tới control plane được tổ chức vận hành, theo dõi native operation và đọc trạng thái thực. Trong cả hai, portal không cần và không nên trở thành một executor cạnh tranh chỉ vì muốn có nút Deploy.

Những điều phải bảo toàn là: **một writer chính cho mỗi field/target**, **artifact bất biến được nhận diện theo digest**, **release/config/policy có revision**, **quyền theo principal và environment**, **operation có correlation/idempotency**, và **trạng thái Ready được chứng minh bởi runtime hiện hành**. Git commit đã merge và HTTP 202 đã Accepted đều chưa phải bằng chứng triển khai thành công.

Khi service catalog xác định đúng backend và owner, template tạo đường đi chuẩn, API của IDP che vendor complexity nhưng vẫn hiển thị native diagnostics, còn CI/CD/GitOps giữ guardrails cùng source of truth, một **Internal Developer Platform vận hành như sản phẩm nội bộ** có thể hỗ trợ nhiều mô hình vận hành mà không đánh đổi khả năng audit, phục hồi hay an toàn. Developer thấy một hành trình đơn giản; platform vẫn giữ được những ranh giới trách nhiệm quyết định độ tin cậy của software delivery.
