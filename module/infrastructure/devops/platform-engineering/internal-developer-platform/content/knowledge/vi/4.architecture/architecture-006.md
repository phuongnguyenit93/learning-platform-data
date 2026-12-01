# Phân chia chức năng giữa IDP và các hệ thống CI/CD, IaC, GitOps

## 1. Một Internal Developer Platform không thể làm thay mọi công cụ

**Internal Developer Platform (IDP)** là một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên, triển khai và vận hành ứng dụng theo những **lộ trình chuẩn (golden paths)**. Một IDP thường tích hợp các công cụ mà tổ chức đã có: Git, hệ thống CI/CD, công cụ Infrastructure as Code (IaC), GitOps, cloud provider, Kubernetes và hệ thống quản lý danh tính.

Khi phân chia chức năng không rõ, một yêu cầu tạo dịch vụ có thể được thực hiện qua nhiều nơi cùng giữ quyền thay đổi tài nguyên. Portal chạy Terraform trực tiếp; pipeline CI sửa Deployment; GitOps ghi đè lại; một script khác thay đổi labels. Kết quả là developer khó hiểu điều gì đang xảy ra, còn platform engineer khó xác định nguồn sự thật để điều tra sự cố.

Trong kiến trúc **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, hãy phân biệt bốn trách nhiệm:

- **IDP:** cung cấp trải nghiệm tự phục vụ, service catalog, template, danh tính người yêu cầu, chính sách bảo vệ, API, điều phối và trạng thái operation từ góc nhìn developer.
- **CI/CD:** kiểm tra và đóng gói phần mềm, quản lý artifact, kiểm soát phát hành và thực hiện hoặc kích hoạt các bước triển khai.
- **IaC:** mô tả hạ tầng bằng mã, tạo plan/diff, áp thay đổi tài nguyên hạ tầng, quản lý state và resource lifecycle trong phạm vi được giao.
- **GitOps:** sử dụng cấu hình khai báo được quản lý trong Git làm trạng thái mong muốn, đối soát với hệ thống đích và báo sync/health/drift.

Bốn năng lực **phối hợp** nhưng không nhất thiết là bốn hệ thống vật lý riêng. Một CI runner có thể chạy IaC, một CD pipeline có thể tạo thay đổi GitOps, còn IDP có thể gọi các adapter để đọc tiến trình. Ranh giới chính xác phải được xác định theo **ai quyết định, ai thực thi, ai sở hữu dữ liệu và bằng chứng nào chứng minh kết quả**.

> Điểm cốt lõi: **IDP chịu trách nhiệm về lời hứa sản phẩm với developer**; các hệ thống chuyên trách chịu trách nhiệm thực thi những phần việc mà chúng quản lý tốt nhất. Không nên biến IDP thành CI engine, IaC state engine hoặc GitOps reconciler mới nếu đã có các hệ thống này.

## 2. So sánh nhiệm vụ theo câu hỏi mà mỗi hệ thống trả lời

Giả sử nhóm payments muốn tạo dịch vụ billing-api trên staging, với repository, pipeline, PostgreSQL và Kubernetes Deployment.

| Hệ thống | Câu hỏi phải trả lời | Input chính | Output hoặc bằng chứng |
| --- | --- | --- | --- |
| IDP | Ai có quyền tạo gì, theo template nào, đã hoàn tất lời hứa tự phục vụ chưa? | Caller, owner team, template/version, môi trường, profile tài nguyên | Operation ID, policy decision, các bước thực thi và resource links |
| CI | Source code tại commit có vượt qua kiểm thử và đóng gói thành artifact hợp lệ không? | Repository, commit SHA, build config | Build run ID, test reports, image digest |
| CD | Artifact nào được đưa qua release gates đến môi trường nào? | Approved artifact, release policy, deployment target | Release/deploy run ID, approvals, rollout results |
| IaC | Tài nguyên hạ tầng cần có là gì, thay đổi nào sẽ được tạo và đã apply ra sao? | Module/version, variables, state backend | Plan, apply result, state reference, external IDs |
| GitOps | Cấu hình hiện có tại target đã khớp với revision Git được chọn chưa? | Git revision, manifests, policy/controller config | Synced/OutOfSync, observed revision, health conditions |

Phân tách **CI** với **CD** làm rõ rằng build thành công chưa chứng minh việc triển khai thành công. Continuous Delivery thường giữ sản phẩm ở trạng thái có thể phát hành, còn Continuous Deployment có thể tự động triển khai khi đủ điều kiện; cách tổ chức gate phụ thuộc hệ thống.

### Sơ đồ logic

~~~mermaid
flowchart TD
    Dev["Developer / CLI / Portal"] --> API["IDP API: AuthN, AuthZ, policy"]
    CAT["Catalog + golden-path templates"] --> API
    API --> OP["Operation store / audit"]
    OP --> WF["IDP workflow orchestrator"]
    WF --> Git["Git repository / source"]
    Git --> CI["CI: test, build, artifact"]
    CI --> Registry["Artifact registry: digest"]
    WF --> IaC["IaC runner: plan / apply"]
    IaC --> Cloud["Cloud: database / network / IAM"]
    Registry --> CD["CD: release gate"]
    WF --> CD
    CD --> Desired["GitOps desired config in Git"]
    Desired --> GitOps["GitOps reconciler"]
    GitOps --> K8s["Kubernetes: actual state"]
    Cloud --> Observed["Observed resource conditions"]
    K8s --> Observed
    CI --> Feedback["Run IDs and outcomes"]
    IaC --> Feedback
    GitOps --> Feedback
    Observed --> Feedback
    Feedback --> WF
    WF --> OP
    OP --> API
~~~

Đây là **một phương án tham khảo**: CD cập nhật Git desired state, GitOps áp dụng. Một kiến trúc khác có thể dùng CD triển khai trực tiếp và không sử dụng GitOps cho cùng tài nguyên. Điều quan trọng là tránh để hai cơ chế **đồng thời quản lý một thuộc tính** mà không thống nhất nguồn sự thật.

## 3. Ranh giới của IDP: trải nghiệm và ý định của developer

### 3.1. Các năng lực IDP nên sở hữu

**Service catalog** mô tả dịch vụ, owner, system/domain, repository, tài liệu, dependency, dashboard và runbook. Catalog giúp người dùng tìm và hiểu tài nguyên, nhưng không thay thế trạng thái runtime hoặc IaC state.

**Template/golden path registry** quy định cách tạo loại dịch vụ hoặc môi trường đã được phê duyệt. Một template cần có input schema, version, giá trị mặc định an toàn, các bước cần chạy, policy và **completion contract**.

**Identity và policy** xác thực caller, quyền trên team/service/environment, quota, chi phí và approval. API không được tin ownerTeam do người dùng tự nhập là bằng chứng phân quyền.

**Self-service API** nhận hành động có cấu trúc từ portal/CLI/automation, validate đầu vào, tạo operation bền vững và trả ID theo dõi. Các action dài cần trả acknowledgment, không giữ HTTP request chờ nhiều bước cấp phát.

**Workflow/orchestrator** điều phối việc tạo repository, kích hoạt CI, yêu cầu IaC, chuẩn bị GitOps config, chờ readiness và xử lý lỗi/compensation. Workflow nên dùng adapter, không đặt chi tiết SDK của mọi cloud vào API handler.

**Trạng thái trải nghiệm và audit** lưu người yêu cầu, template/policy version, step status, provider run IDs, resource bindings, kết quả cuối, thời gian xử lý và reason của thất bại.

### 3.2. IDP không cần tự tái tạo các công cụ đã có

Một IDP không nên tự thay thế:

- Máy build, test runner, cache và artifact registry của CI.
- Release pipeline và history đặc thù của CD.
- Provider dependency graph, state locking và plan/apply engine của IaC.
- Vòng lặp theo dõi Git và reconciliation lâu dài của GitOps.
- Runtime autoscaler, ingress router, database engine hoặc hệ thống logging chuyên dụng.

IDP có thể **gọi** CI/CD/IaC/GitOps qua API, event, Git PR hoặc adapter; nó nên giữ **mã tham chiếu và bằng chứng** để diễn giải tiến trình, thay vì chép toàn bộ dữ liệu nội bộ của các công cụ khác về một database trung tâm.

### 3.3. Hợp đồng hoàn tất thuộc IDP

Ví dụ action “Tạo service skeleton” có thể hoàn thành khi repository được tạo đúng template và có pipeline config. Action “Tạo staging environment có thể sử dụng” có thể phải đợi database available, Deployment Ready và smoke test thành công.

Điểm khác biệt này không thể suy ra từ một lệnh build hoặc apply. **IDP phải công bố cấp độ thành công đã hứa với developer và xác minh bằng tín hiệu phù hợp.**

## 4. CI: trách nhiệm của build, test và artifact

**Continuous Integration (CI)** xử lý mã nguồn và trả kết quả kiểm tra có thể tái hiện theo commit.

Các bước thường gặp:

1. Checkout code theo commit SHA hoặc PR reference.
2. Build và chạy unit/integration tests.
3. Chạy các gate về chất lượng, dependency hoặc security theo quy định.
4. Đóng gói container image hoặc binary.
5. Công bố artifact vào registry và ghi immutable digest.
6. Trả run ID, test report, artifact reference và trạng thái.

Một pseudo pipeline độc lập nhà cung cấp:

~~~yaml
# Ví dụ thiết kế, không phải cú pháp chuẩn của mọi CI.
pipeline: billing-api-build
trigger:
  events: [pull_request, push]
steps:
  - checkout:
      revision: commit-sha
  - run: ./gradlew test
  - run: ./gradlew build
  - build_container:
      repository: registry.example.internal/payments/billing-api
  - push_artifact:
      immutable_digest: true
outputs:
  - build_run_id
  - test_report
  - commit_sha
  - image_digest
~~~

Artifact đã được CI tạo nên có **định danh bất biến**, ví dụ image digest. Một tag di động như tên phiên bản phát triển hoặc latest có thể đổi trỏ tới artifact khác và gây khó tái hiện. Khi IDP yêu cầu deploy, nó nên truyền artifact reference đã được xác minh bởi CI.

### IDP và CI giao tiếp như thế nào?

IDP có thể nhận commit do người dùng chọn, yêu cầu CI run, rồi chờ kết quả theo run ID. Trong golden path tạo service mới, IDP cũng có thể chỉ tạo repository với CI config và kết thúc ở đó; **có chạy pipeline lần đầu hay không** phải nằm trong completion contract.

Khi test fail, CI sở hữu test log và lỗi chuyên môn; IDP sở hữu việc **hiển thị operation thất bại ở bước build**, đường dẫn tới report và cách developer tiếp tục. Không cần chép toàn bộ logs CI vào catalog.

## 5. CD: trách nhiệm của phát hành và triển khai

**Continuous Delivery/Deployment (CD)** đưa artifact đã đạt các gate đến môi trường đích.

Tùy tổ chức, CD có thể:

- Kiểm tra artifact digest và điều kiện test/security.
- Áp release policy, approval, change window.
- Chọn target environment và deployment strategy.
- Triển khai trực tiếp qua API, hoặc cập nhật Git desired config để GitOps áp dụng.
- Ghi release ID, deployment run, người phê duyệt và kết quả rollout.
- Kích hoạt smoke test và quy trình rollback theo điều kiện đã định.

### Hai kiểu tích hợp CD thường gặp

**Kiểu A: CD deploy trực tiếp.** CD runner gọi Kubernetes API/Helm hoặc nhà cung cấp cloud. Phù hợp khi tổ chức chọn pipeline làm owner của deployment. Cần kiểm soát quyền target, audit và drift; không chạy song song một GitOps controller khác ghi đè cùng đối tượng.

**Kiểu B: CD cập nhật desired state cho GitOps.** CD ghi image digest/config vào repository qua PR hoặc commit đã được duyệt, còn GitOps controller áp lên cluster. Phù hợp khi Git là nguồn trạng thái mong muốn và muốn có reconciliation dài hạn.

| Khía cạnh | CD deploy trực tiếp | CD cập nhật Git cho GitOps |
| --- | --- | --- |
| Bên thực thi thay đổi lên cluster | CD runner | GitOps controller |
| Nguồn desired state | Pipeline/deploy config được chỉ định | Git revision |
| Quyền cần dùng | Runner có quyền deploy tại target | Runner có quyền ghi Git, controller có quyền apply |
| Bằng chứng | Deployment run và runtime status | Git commit, sync revision và runtime status |
| Drift sau deploy | Cần cơ chế khác để phát hiện/sửa | GitOps tiếp tục đối soát theo policy |
| Nguy cơ | Runner token rộng, trạng thái nằm ngoài Git | Sync lag, conflict, merge/approval chậm |

IDP chọn **đường chuẩn** cho từng golden path và ghi nhận hành động đã kích hoạt. CI/CD giữ thẩm quyền về artifact và release process; IDP tổng hợp kết quả trong operation của developer.

## 6. IaC: mô tả và quản lý hạ tầng bằng mã

**Infrastructure as Code (IaC)** dùng cấu hình khai báo hoặc chương trình để quản lý tài nguyên như mạng, database, IAM, cluster và nhiều dịch vụ cloud. Terraform/OpenTofu là ví dụ về công cụ có module, plan, apply, state và provider.

### Trách nhiệm chính của IaC

- Xác định module chuẩn và version cho resource profile được phép.
- Tính thay đổi dự kiến: tạo, sửa, thay thế hoặc xóa tài nguyên.
- Kiểm soát plan review trước thao tác có nguy cơ.
- Áp thay đổi qua provider bằng workload identity được phân quyền.
- Duy trì state và resource address/external IDs để quản lý vòng đời.
- Xử lý state locking, lỗi provider và phát hiện drift trong phạm vi được giao.

Ví dụ yêu cầu từ IDP ở mức **logic**:

~~~yaml
# Input chuẩn hóa từ IDP, không chứa cloud credential.
resourceRequest:
  logicalId: payments/billing-api/staging/postgres
  kind: ManagedPostgres
  ownerTeam: payments
  environment: staging
  profile: small
  moduleVersion: 4.2.0
~~~

Adapter IaC chuyển request thành input cho module đã được phê duyệt:

~~~hcl
# HCL minh họa ý tưởng dùng module.
module "billing_db" {
  source  = "registry.example.internal/platform/postgres"
  version = "4.2.0"

  name        = "billing-api-staging"
  owner_team  = "payments"
  environment = "staging"
  profile     = "small"
}
~~~

Đây chỉ là ví dụ học thuật; thực tế còn có cấu hình provider, backend state, quyền, network, backup và policy theo tổ chức.

### IaC không thay thế IDP

IaC không phải nơi quyết định cách hiển thị form, team nào có quyền yêu cầu resource hay action self-service đã hoàn tất các bước khác chưa. Những vấn đề đó thuộc IDP/policy. Ngược lại, IDP không nên tự xây lại dependency graph, resource address và khóa state của IaC.

### State locking và concurrency

Hai operation cùng thay một state hoặc resource có thể gây tranh chấp. Cần thống nhất:

1. State được phân vùng theo account, environment, tenant hoặc nhóm tài nguyên nào?
2. Khi plan/apply, ai giữ lock và cơ chế timeout/thu hồi lock là gì?
3. Operation của IDP có chờ, retry hay báo conflict?
4. Quyền apply production và quyền destroy tài nguyên dữ liệu được kiểm soát ra sao?
5. Kết quả apply lưu run ID, state reference và external resource IDs ở đâu?
6. Khi apply timeout mà kết quả chưa rõ, cách đối chiếu resource trước khi retry thế nào?

IaC state hoặc plan có thể chứa dữ liệu nhạy cảm tùy resource/provider. **Không đưa state thô, password, token hay secret vào operation log hoặc service catalog**.

### Apply thành công chưa chắc ứng dụng Ready

IaC apply thành công có thể chỉ chứng minh provider đã xử lý thay đổi theo nghĩa của công cụ đó. Database có thể cần thời gian để available; ứng dụng vẫn có thể thiếu mạng hoặc secret để kết nối. IDP phải xác định các **verification conditions** cần chờ ngoài kết quả apply.

## 7. GitOps: quản lý desired state và vòng lặp đối soát

**GitOps** dùng repository Git được chỉ định làm nguồn desired state cho các đối tượng thuộc quyền quản lý. Controller theo dõi Git revision và **reconcile** với trạng thái thực tế của cluster hoặc hệ thống đích.

Các năng lực:

- Nhận revision cấu hình ứng dụng đã qua review.
- Render manifests/Helm/Kustomize theo đường chuẩn.
- Áp các đối tượng Kubernetes trong phạm vi controller sở hữu.
- Theo dõi sync status, observed revision và health conditions.
- Phát hiện drift hoặc xung đột và đưa resource về desired state theo policy.
- Tiếp tục hoạt động sau khi một operation triển khai của IDP đã kết thúc.

GitOps thường được triển khai với các công cụ như Argo CD hoặc Flux. IDP không cần sao chép vòng lặp reconcile vào một workflow chạy vĩnh viễn.

Ví dụ manifest Deployment mô phỏng:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: billing-api
  namespace: payments-staging
  labels:
    app: billing-api
    owner-team: payments
spec:
  replicas: 2
  selector:
    matchLabels:
      app: billing-api
  template:
    metadata:
      labels:
        app: billing-api
    spec:
      containers:
        - name: billing-api
          image: registry.example.internal/payments/billing-api:1.2.3
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health/ready
              port: 8080
            periodSeconds: 10
~~~

Trong triển khai thực tế, **pin theo image digest** giúp xác định artifact chính xác hơn tag có thể bị ghi đè. Cũng phải áp nguyên tắc phân quyền và quản lý secret; manifest không nên chứa giá trị secret trực tiếp.

### Không đồng nhất GitOps Synced với ứng dụng khỏe

| Tín hiệu | Điều có thể kết luận | Điều chưa chắc chắn |
| --- | --- | --- |
| Commit đã merge | Git desired config có revision mới | Controller đã nhận revision chưa |
| GitOps đã thấy revision | Reconciler đã ghi nhận cấu hình | Resource đã được apply hoặc Ready chưa |
| Synced | Cấu hình được áp/đồng bộ theo semantics của công cụ | Workload có vượt readiness check chưa |
| Healthy/Ready | Conditions của resource đã đạt | Một giao dịch nghiệp vụ hoàn chỉnh có đúng không |
| Smoke test passed | Đường sử dụng được kiểm thử đã đạt | Chất lượng lâu dài vẫn cần runtime SLO |

IDP phải xác minh điều kiện phù hợp với golden path. Nếu action hứa “môi trường có URL truy cập được”, **merge commit hoặc Synced thôi là chưa đủ**.

## 8. Phân chia trách nhiệm bằng ma trận ownership

Đối với action **Tạo billing-api staging**, một phương án phân công như sau:

| Bước | Hệ thống sở hữu quyết định | Hệ thống thực thi | Bằng chứng IDP nên lưu |
| --- | --- | --- | --- |
| Chọn template, owner, profile | IDP | Portal/CLI | Template ID/version, input |
| Xác thực caller | IDP và identity provider | API | Verified subject/team |
| Kiểm tra quota/approval | IDP policy | API, workflow | Decision/version, approval |
| Tạo operation | IDP | Operation DB/outbox | Operation ID và status |
| Tạo repository skeleton | IDP chọn template | Git adapter/provider | Repository ID, commit |
| Build/test code | CI policy/pipeline | CI runner | CI run ID, test report |
| Tạo artifact | CI | CI + registry | Immutable image digest |
| Tạo database, network, identity nền tảng | IaC module/policy | IaC runner/provider | IaC run/state reference, resource IDs |
| Chọn artifact/đường release | CD release gate | CD | Release run, approved digest |
| Ghi deployment desired config | CD hoặc workflow theo ownership | Git automation/PR | Commit SHA, PR approval |
| Apply cấu hình Kubernetes | GitOps | GitOps/Kubernetes controller | Sync status, revision |
| Chờ deployment Ready | IDP completion contract | Observer và controller | Condition theo revision |
| Smoke test | Golden path định nghĩa | CI/CD job hoặc verifier chuyên trách | Test run/result |
| Công bố metadata catalog | IDP/catalog owner | Catalog importer/API | Service entity ID, links |
| Hoàn tất operation | IDP | Workflow | SUCCEEDED và outputs |
| Theo dõi drift về sau | Owner resource spec | GitOps/IaC/controller | Drift và observed conditions |

Một chức năng có thể được **ủy quyền thực thi** nhưng **quyết định nghiệp vụ** vẫn ở IDP. Ví dụ policy IDP cho phép tạo database staging nhỏ; IaC runner áp module tương ứng; cloud provider có quyền cuối cùng từ chối do quota thực hoặc quyền IAM.

## 9. Luồng end-to-end: từ tự phục vụ tới ứng dụng chạy được

Hãy theo dõi một operation tạo billing-api từ golden path java-http-api, môi trường staging.

1. Developer chọn template và môi trường trong portal, xác nhận owner team là payments.
2. IDP API xác thực, kiểm tra catalog, policy và quota; ghi operation bền vững, trả 202 và operation ID.
3. Workflow dùng template đã pin phiên bản để tạo Git repository và CI config, lưu repository ID và commit SHA.
4. CI build/test commit theo cấu hình chuẩn, tạo image và lưu digest vào registry.
5. Workflow yêu cầu IaC plan/apply profile PostgreSQL, ghi IaC run ID, state reference và database external ID.
6. CD chọn image digest đã đủ điều kiện, tạo thay đổi GitOps desired manifest qua PR hoặc commit.
7. GitOps controller phát hiện revision mới, áp Deployment, Service và các resource nằm trong scope đã chỉ định.
8. Observer kiểm tra database available, GitOps sync, Kubernetes rollout/readiness và smoke test.
9. IDP cập nhật metadata trong service catalog, công bố repository, pipeline, database reference, staging URL và runbook.
10. Operation chỉ chuyển SUCCEEDED khi các điều kiện bắt buộc của golden path đạt; controller tiếp tục reconcile các resource mà nó sở hữu về sau.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP API / Workflow
    participant Git as Git
    participant CI as CI Pipeline
    participant IaC as IaC Runner
    participant Cloud as Cloud Provider
    participant CD as CD Pipeline
    participant Ops as GitOps Controller
    participant Cluster as Kubernetes
    participant Catalog as Service Catalog

    Dev->>IDP: Tạo billing-api staging
    IDP->>IDP: AuthN, AuthZ, template và policy
    IDP-->>Dev: 202 Accepted + operationId
    IDP->>Git: Create repository from template
    Git-->>IDP: Repository ID + commit SHA
    IDP->>CI: Build and test commit
    CI-->>IDP: CI run + image digest
    IDP->>IaC: Plan/apply PostgreSQL module
    IaC->>Cloud: Ensure infrastructure
    Cloud-->>IaC: Resource references + phase
    IaC-->>IDP: IaC run + external ID
    IDP->>CD: Release approved artifact
    CD->>Git: Update desired deployment config
    Git-->>Ops: New Git revision
    Ops->>Cluster: Reconcile Kubernetes resources
    Cluster-->>Ops: Observed state + conditions
    Ops-->>IDP: Sync revision + health
    IDP->>IDP: Verify readiness and smoke test
    IDP->>Catalog: Register service metadata
    IDP-->>Dev: SUCCEEDED + verified outputs
    Note over Ops,Cluster: Controller tiếp tục reconcile sau khi operation hoàn tất
~~~

Sơ đồ là **một kiến trúc tham khảo**, với CD ghi Git, GitOps áp tài nguyên. Nếu tổ chức chọn CD deploy trực tiếp thì phải sửa sơ đồ và hợp đồng ownership tương ứng.

### Ví dụ trạng thái giữa chừng

~~~json
{
  "operationId": "op-2194",
  "action": "service.create",
  "target": "payments/billing-api",
  "status": "WAITING_EXTERNAL",
  "currentStep": "verify-workload-ready",
  "links": {
    "repositoryRef": "repo-491",
    "ciRunId": "ci-782",
    "iacRunId": "iac-506",
    "databaseRef": "db-274",
    "gitDesiredRevision": "commit-8ab3"
  },
  "conditions": [
    {"type": "BuildPassed", "status": "True"},
    {"type": "InfrastructureProvisioned", "status": "True"},
    {"type": "GitOpsSynced", "status": "True"},
    {"type": "WorkloadReady", "status": "False", "reason": "ReadinessProbeFailed"}
  ]
}
~~~

Ví dụ này **chưa thể SUCCEEDED** nếu golden path yêu cầu workload Ready. Cần giữ operation đang chờ hoặc chuyển FAILED/NEEDS_ATTENTION theo timeout và loại lỗi; giao diện cần cung cấp link điều tra.

## 10. Hợp đồng tích hợp giữa IDP với các hệ thống chuyên trách

Ranh giới trách nhiệm cần đi kèm **API/event contract được phiên bản hóa**. Tích hợp không nên dựa vào việc đọc trực tiếp bảng dữ liệu nội bộ của CI/CD/IaC/GitOps.

### 10.1. Input của một adapter

~~~yaml
# Request logic từ IDP tới IaC adapter.
operationId: op-2194
stepId: provision-postgres
logicalResourceId: payments/billing-api/staging/postgres
module:
  id: managed-postgres
  version: 4.2.0
parameters:
  ownerTeam: payments
  environment: staging
  profile: small
~~~

Adapter nhận **ý định và profile đã được policy xét**, rồi chuyển thành biến và lệnh đặc thù. Credentials do runner/service identity quản lý, không gửi từ portal như một trường của payload.

### 10.2. Output từ hệ thống đích

~~~json
{
  "operationId": "op-2194",
  "stepId": "provision-postgres",
  "provider": "iac-runner",
  "providerRunId": "iac-506",
  "phase": "APPLYING",
  "logicalResourceId": "payments/billing-api/staging/postgres",
  "externalResourceId": "db-274",
  "observedAt": "2026-12-01T09:55:00Z"
}
~~~

Những field này là **ví dụ về hợp đồng**, không phải API của Terraform/OpenTofu. Nếu provider chưa xác định được external ID, trạng thái phải thể hiện pending/unknown, tránh tạo dữ liệu giả để coi là thành công.

### 10.3. Các định danh cần nối được

| Định danh | Sở hữu chính | Vai trò |
| --- | --- | --- |
| Service ID, owner team | Catalog/IDP | Khám phá và phân quyền |
| Operation ID, step ID | IDP | Lịch sử một lần yêu cầu |
| Repository ID, commit SHA | Git | Source và cấu hình |
| CI run ID, image digest | CI/registry | Artifact được kiểm thử |
| CD release/deployment run | CD | Lịch sử phát hành |
| IaC run ID, state ref, external resource ID | IaC/provider | Tài nguyên hạ tầng thực |
| Desired Git revision | Git | Cấu hình đích của GitOps |
| Observed revision/Ready conditions | GitOps/Kubernetes | Trạng thái đã áp và sức khỏe hiện hành |
| Correlation/trace ID | IDP và hệ tích hợp | Truy vết xuyên hệ thống |

### 10.4. Nhận kết quả qua callback, event hay polling

- **Callback/webhook:** cập nhật nhanh, nhưng cần xác thực nguồn, chống replay và kiểm tra correlation/run ID.
- **Event bus:** hỗ trợ nhiều consumer; phải chịu được message trùng, đến muộn và schema evolution.
- **Polling:** hữu ích khi provider chỉ có read API; cần backoff, timeout và giới hạn tải.
- **Push qua Git PR:** phù hợp review/reconciliation nhưng cần trạng thái approval, merge conflict và thời gian chờ.

Một webhook “build completed” đến muộn không nên ghi đè trạng thái của operation đã triển khai phiên bản khác. Cần so sánh **operation ID, run ID và commit/digest/revision**.

## 11. Nguồn sự thật: ai sở hữu loại dữ liệu nào?

Một trong các quyết định quan trọng nhất là **nguồn có thẩm quyền cho từng loại state**:

| Dữ liệu | Nguồn có thẩm quyền thường phù hợp | Projection trong IDP |
| --- | --- | --- |
| Service owner, system, repository | Catalog metadata từ nguồn được chỉ định | Entity tìm kiếm/links |
| User/team membership | Identity provider/directory | Verified caller context |
| Template và version | Template registry hoặc Git source chuẩn | Template snapshot của operation |
| Source code | Git repository | Repository URL/commit |
| Test/build result | CI | CI run status/report URL |
| Image bytes và digest | Artifact registry | Artifact reference đã qua gate |
| IaC config và module version | Versioned IaC configuration | Logical resource specification |
| IaC state | State backend được bảo vệ | Run/state reference, external resource binding |
| GitOps desired manifest | Git repository được chỉ định | Desired revision |
| Kubernetes actual state | Kubernetes API/observability | Observed conditions có timestamp |
| Lịch sử yêu cầu tự phục vụ | IDP operation store | Operation, steps, decisions, outputs |
| Runtime availability | Observability/runtime telemetry | Links/summary theo quyền |

**Catalog không phải bản sao toàn quyền của mọi nguồn sự thật.** Nếu catalog cập nhật chậm sau khi database đã được IaC tạo, IDP có thể hiển thị resource output từ operation và thông báo metadata đang đồng bộ. Không chạy lại IaC chỉ vì catalog chưa hiện resource.

### Tránh nhiều chủ thể sửa một thuộc tính

**Ví dụ A:** CI/CD deploy image trực tiếp lên Kubernetes, trong khi GitOps đặt image từ Git. GitOps có thể ghi đè phiên bản vừa deploy. Giải pháp: CD cập nhật Git desired revision và để GitOps áp, hoặc chuyển hẳn ownership sang pipeline.

**Ví dụ B:** IaC và GitOps cùng quản lý namespace labels/RBAC. Hai bộ công cụ có thể áp giá trị khác nhau. Giải pháp: một chủ thể sở hữu namespace hoặc quy tắc phân chia field rõ.

**Ví dụ C:** Portal cập nhật replicas trực tiếp lên cluster dù GitOps coi replicas trong Git là nguồn sự thật. Controller sẽ tự sửa trở lại. Giải pháp: self-service action cập nhật desired state ở đúng nguồn, đợi reconcile và báo kết quả.

## 12. Identity, policy và secrets xuyên các tầng

Một developer được phép yêu cầu database trên staging không có nghĩa họ phải nhận cloud admin token. Cần tách các principal:

| Principal | Phạm vi quyền hợp lý |
| --- | --- |
| Developer | Yêu cầu action và đọc resource/operation trong team được phép |
| IDP API | Kiểm tra auth và policy, ghi operation, đọc catalog |
| Workflow service | Kích hoạt run và đọc kết quả theo operation |
| CI runner | Đọc source, build/test, đẩy artifact vào registry được giao |
| CD runner | Quản lý release gate, cập nhật GitOps config hoặc target đã định |
| IaC runner | Plan/apply đúng workspace/account/profile |
| GitOps controller | Reconcile những cluster/namespace/resource thuộc phạm vi |
| Application workload | Truy cập database/secret nghiệp vụ tối thiểu |

**Policy xuyên nhiều điểm:** IDP áp team/ownership/quota/approval; CI/CD áp quality/release gate; IaC áp module/plan/provider IAM; GitOps/Kubernetes áp RBAC/admission/network policy. Một giới hạn quan trọng cần được thực thi ở **đường ghi tài nguyên thật**, vì mọi người có thể không gọi API thông qua portal.

Ưu tiên workload identity/federated credential có thời hạn ngắn. Không lưu cloud keys, kubeconfig, password hoặc Terraform state thô trong operation record, catalog hay log. Nếu IDP cần trả thông tin kết nối, nên cung cấp **secret reference** mà ứng dụng dùng với quyền runtime phù hợp.

### Approval được xét ở đâu?

IDP có thể quyết định action production cần approval; CD có thể là nơi lưu release approval; IaC có thể cần duyệt plan nguy hiểm. Cần chọn **nguồn có thẩm quyền cho quyết định**, đồng thời truyền reference để audit xuyên bước. Không dùng một chuỗi “approved=true” do người gọi gửi làm bằng chứng.

Nếu workflow chờ nhiều giờ, các điều kiện **team membership, quota, policy và approval validity** có thể đã đổi. Cần recheck trước bước nhạy cảm.

## 13. Failure handling: một thành phần xanh chưa chắc end-to-end xanh

| Tình huống lỗi | Nơi phát hiện chính | IDP nên làm gì? |
| --- | --- | --- |
| CI unit test fail | CI pipeline | Báo step build failed, link test report |
| Registry không push/pull được image | CI/CD và registry | Retry có giới hạn, giữ run ID và error |
| IaC plan chứa thay đổi xóa DB dữ liệu | IaC plan + policy | Chặn apply hoặc yêu cầu approval thích hợp |
| IaC state locked | IaC backend | Chờ/ghi lỗi có reason, không phá lock tùy ý |
| Cloud create DB timeout | IaC/provider | Tra cứu resource theo logical/external ID trước retry |
| GitOps không thấy revision mới | GitOps | Chờ có deadline, kiểm tra source/branch/access |
| GitOps Synced nhưng pod CrashLoop | Kubernetes/GitOps health | Không báo Ready nếu completion contract yêu cầu |
| Catalog chưa đồng bộ | Catalog/importer | Retry metadata riêng, không tạo resource trùng |
| CI/CD webhook trùng | IDP event consumer | Dedup theo run/operation/revision |
| Worker IDP restart | Operation store | Resume từ checkpoint và observed state |
| GitOps reconcile liên tục với field khác IaC | Chủ thể ownership | Chặn đường ghi xung đột, thống nhất source of truth |

### Idempotency và retry

Nên bảo vệ **ba tầng**: API request (idempotency key + payload hash), workflow step (checkpoint/lease) và provider ensure (logical ID/external ID). Queue thường có thể giao message nhiều lần. **Không giả định exactly-once effect** chỉ vì dùng một queue hoặc outbox.

Nếu cloud trả timeout sau create, worker không biết tài nguyên đã được tạo hay chưa. Việc gửi create tiếp có thể sinh duplicate. Cần quan sát bằng external reference, tag/owner/logical ID và dùng token idempotency của provider khi được hỗ trợ.

**Retry budget** nên phân chia: IDP không lặp toàn bộ workflow vô hạn trong khi CI/IaC/GitOps đều tự retry bên trong. Backoff, rate limit và phân loại lỗi permanent/transient giúp tránh retry storm.

### Partial failure và dọn dẹp an toàn

Giả sử repository và database đã có nhưng Deployment không Ready. Operation FAILED không có nghĩa mọi tài nguyên đã rollback. IDP cần lưu **partial outputs**, thông tin owner và cleanup policy. Có thể giữ resource để debug hoặc bù trừ những phần an toàn. **Database đã có dữ liệu không nên tự xóa** chỉ vì một bước rollout thất bại.

## 14. Vận hành và đo developer experience xuyên công cụ

| Góc quan sát | Chỉ số | Dữ liệu đến từ |
| --- | --- | --- |
| IDP API | Acceptance latency, request failure/denial | API |
| Golden path | Submit-to-ready p95, operation success, stuck steps | IDP operation store |
| CI | Queue time, build/test success, artifact availability | CI/registry |
| CD | Release duration, approval wait, deployment outcome | CD |
| IaC | Plan/apply duration, lock contention, provider errors | IaC runner |
| GitOps | Sync lag, drift age, observed revision, degraded status | GitOps/controller |
| Runtime | Availability, error rate, request latency | Kubernetes/monitoring |
| Developer experience | Time to first deploy, support tickets, action abandonment | IDP/support feedback |
| Resource lifecycle | Orphan resources, cleanup lag, quota utilization | Cloud inventory/IDP bindings |

Một self-service API trả 202 trong vài trăm mili giây chưa có nghĩa developer có môi trường nhanh. **Submit-to-ready** cần đo từ lúc yêu cầu được chấp nhận tới khi các điều kiện hoàn tất đã hứa đạt. Tương tự, CI xanh chưa chứng minh triển khai xong và GitOps Synced chưa chứng minh giao dịch nghiệp vụ khỏe.

### Dashboard vận hành nên liên kết được

- Operation ID, caller/team, template version, policy/approval decision.
- Repository/commit, CI run và image digest.
- IaC plan/apply run, state reference và external resource IDs theo quyền.
- CD release và Git desired revision.
- GitOps sync, observed revision, Kubernetes conditions và smoke-test result.
- Error reason, retryability, runbook và resource vẫn còn sau lỗi.

Mỗi nguồn giữ logs chi tiết riêng; IDP hiển thị tóm tắt và link với **correlation ID**, đồng thời tuân thủ phân quyền đọc thông tin.

## 15. Tùy chọn kiến trúc theo quy mô

### Giai đoạn đầu

Một IDP có thể chỉ cần portal, service catalog, một API với operation store, một workflow worker, vài template chuẩn và adapter cho CI/CD/IaC/GitOps. Điều đáng đầu tư sớm là **hợp đồng action, identity/policy, ID truy vết, chống tạo trùng và completion conditions**.

Không cần xây thêm một CI runner, một IaC state engine hoặc một GitOps reconciler mới nếu tổ chức đã có các hệ thống đủ tin cậy.

### Khi mở rộng nhiều team và môi trường

Cần bổ sung:

1. **Adapter contracts/versioning:** thay provider bên dưới mà vẫn giữ API/UX ổn định.
2. **Tenant isolation:** resource scope, quota, account/cluster boundaries và workload identity.
3. **Policy-as-code:** bảo đảm quy tắc nhất quán tại API, workflow và điểm ghi tài nguyên thật.
4. **Workflow resilience:** outbox, queue, checkpoint, compensation và trạng thái dở dang.
5. **Source-of-truth mapping:** tránh IaC/GitOps/CD cùng sửa một field.
6. **Observability cross-system:** correlation, step latency, drift và business outcome.
7. **Product metrics:** số ticket, golden-path adoption, time-to-first-deploy và mức hài lòng developer.

Kiến trúc phân ranh giới tốt cho phép đội platform đổi CI provider, IaC runner hoặc GitOps target với ảnh hưởng hạn chế tới trải nghiệm của lập trình viên.

## 16. Những lỗi kiến trúc thường gặp

1. **Portal chạy trực tiếp các lệnh với quyền admin:** khó audit, khó phục hồi, quyền quá rộng. Cần API/workflow bền vững và adapter riêng.
2. **Pipeline CI giữ toàn bộ thông tin owner/quota:** policy phân tán, mỗi repo một kiểu. Cần nguồn policy/catalog có thẩm quyền.
3. **Dùng IaC state như operation history của developer:** thiếu actor, approval, tiến độ Git/CI/CD và thông báo UX. Cần operation store riêng.
4. **Cho CD apply trực tiếp đồng thời với GitOps:** dễ ghi đè nhau. Cần ranh giới desired state rõ.
5. **Coi GitOps Synced là workload Ready:** bỏ qua health và smoke test. Cần completion contract đúng mức.
6. **Chỉ nhìn thấy resource trong catalog rồi quyết định có tạo hay không:** catalog có thể trễ. Cần logical ID và binding/provider lookup.
7. **Dùng một service account cho mọi bước:** blast radius rất lớn. Cần least privilege cho từng runner/controller.
8. **Gộp tất cả retry ở IDP:** nhiều lớp cùng retry gây bão request. Cần retry budget theo tầng.
9. **Không pin image/module/template version:** một operation khó tái hiện khi cấu hình đổi. Cần lưu version/digest/commit.
10. **Đo pipeline xanh thay cho trải nghiệm người dùng:** không biết developer có dùng được resource hay không. Cần submit-to-ready và phản hồi thực tế.

## 17. Bài tập thực hành: golden path cho preview environment

**Bối cảnh:** Tổ chức có Git repository, một hệ CI/CD, Terraform/OpenTofu, Kubernetes và GitOps. IDP cần cung cấp thao tác **Tạo preview environment cho pull request**. Environment gồm namespace, database tạm, container image từ commit PR, DNS/TLS và URL. Mỗi team được tối đa **ba** preview đang hoạt động và mỗi preview tự hết hạn sau **72 giờ**.

### Nhiệm vụ

1. Lập ma trận chức năng: IDP, CI, CD, IaC, GitOps nhận input gì, thay đổi gì và trả bằng chứng gì.
2. Thiết kế request schema và cách kiểm tra quyền team/PR từ nguồn đáng tin.
3. Định nghĩa cơ chế **quota reservation nguyên tử** khi hai yêu cầu tranh suất cuối.
4. Vẽ luồng **CI build → IaC cấp database → CD cập nhật Git config → GitOps sync → readiness/smoke test → IDP công bố URL**.
5. Chọn nguồn sự thật cho image digest, DB external ID, desired revision, runtime health và operation history.
6. Xử lý CI test fail, IaC timeout sau create, GitOps không sync và catalog đồng bộ chậm.
7. Thiết kế cleanup theo TTL mà **không phụ thuộc portal còn mở**, bảo vệ dữ liệu, tránh orphan resources.
8. Đề xuất chỉ số đo trải nghiệm: submit-to-ready, completion rate, ticket count, convergence/cleanup lag.

### Gợi ý lời giải

- **IDP:** xác minh caller, owner, policy/quota; ghi operation/outbox; điều phối và đưa ra trạng thái rõ.
- **CI:** build/test đúng commit, push image với digest và test report.
- **IaC:** plan/apply database/network profile theo module được duyệt, ghi state/resource binding.
- **CD:** đưa digest đã được phép vào desired config ở Git bằng quy trình review.
- **GitOps:** reconcile namespace/deployment/service theo revision, báo status và health.
- **IDP verifier:** chờ DNS/TLS/DB/Deployment Ready và smoke test trước khi SUCCEEDED.
- **Cleanup:** scheduler/controller hoặc workflow riêng xử lý TTL, xác nhận xóa theo owner/retention trước khi cập nhật quota; lưu trạng thái dở dang nếu cleanup thất bại.
- **Observability:** operation ID liên kết CI run, IaC run, Git commit, GitOps revision và resource conditions.

Kiểm tra xem nhóm có vô tình để **CI/CD và GitOps cùng sửa Deployment** hoặc **IDP và IaC cùng giữ nguồn sự thật riêng cho database** hay không. Nếu có, cần sửa ranh giới ownership trước khi triển khai.

## 18. Checklist kiến trúc để review

- **IDP** có hợp đồng self-service, quyền, catalog, template và operation rõ ràng?
- **CI** sở hữu build/test và trả artifact reference bất biến?
- **CD** sở hữu release gates và có đường triển khai được chỉ định?
- **IaC** sở hữu module/plan/apply/state, có state lock và quyền phù hợp?
- **GitOps** sở hữu desired Git config và reconciliation trong scope?
- **Ownership** từng resource/field có được ghi rõ giữa IaC, CD và GitOps?
- **IDs** operation, commit, image digest, IaC run, Git revision, external resource có nối được?
- **Policy** được kiểm tra ở điểm ghi tài nguyên thật, không chỉ trên giao diện?
- **Verification** phân biệt accepted, applied, synced, ready và smoke test?
- **Retry** và timeout có thể xử lý khi provider đã tạo resource nhưng trả response không rõ?
- **Partial failure** có giữ resource bindings và cleanup phù hợp chính sách dữ liệu?
- **DevEx** có đo submit-to-ready, số ticket và phản hồi người dùng ngoài uptime các công cụ?

## 19. Kết luận

Trong **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là **sản phẩm nội bộ thống nhất trải nghiệm tự phục vụ**: nhận ý định, xác minh quyền, áp policy, chọn template, điều phối workflow, hiển thị tiến trình và xác minh kết quả. **CI/CD** kiểm tra, đóng gói và phát hành phần mềm; **IaC** quản lý cấu hình và vòng đời tài nguyên hạ tầng; **GitOps** áp và đối soát trạng thái mong muốn của các tài nguyên mà nó sở hữu.

Một golden path tham khảo có thể diễn ra theo chuỗi: **IDP nhận yêu cầu → CI tạo artifact đã kiểm thử → IaC cấp hạ tầng → CD cập nhật Git desired config → GitOps reconcile → IDP xác minh readiness và công bố kết quả**. Khi mỗi bước có nguồn sự thật, quyền sở hữu và bằng chứng rõ ràng, developer nhận được trải nghiệm đơn giản, còn đội platform có thể thay đổi công cụ, khôi phục sau lỗi và vận hành hệ thống an toàn.
