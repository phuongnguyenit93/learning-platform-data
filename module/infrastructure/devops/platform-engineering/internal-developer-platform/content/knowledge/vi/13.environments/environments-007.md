# Giữ khả năng tái tạo môi trường từ đầu vào có phiên bản

Hãy tưởng tượng một nhóm phát triển đã tạo môi trường kiểm thử cho **orders-api** vào thứ Hai. Đến thứ Sáu, developer khác chọn cùng tên template, chạy cùng lệnh “Create environment”, nhưng lại nhận phiên bản PostgreSQL khác, quy tắc network mới, một image đã đổi nội dung dù tag không đổi và bộ dữ liệu test chứa các trường hợp khác. Hai người tưởng rằng đang kiểm chứng cùng một hệ thống, trong khi kết quả không còn so sánh được.

Một **Internal Developer Platform (IDP)** chỉ thật sự hỗ trợ tự phục vụ hiệu quả khi developer có thể nói: **“Tôi cần dựng lại môi trường đã dùng để kiểm tra bản phát hành này”** và nền tảng biết chính xác **đầu vào nào tạo ra môi trường đó**, đầu vào nào phải được thay thế có kiểm soát, phần nào không thể tái tạo giống hệt và **bằng chứng nào xác nhận việc tái tạo đạt mục đích**.

Trong phạm vi module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như **sản phẩm nội bộ** để lập trình viên tự tạo dịch vụ, cấp tài nguyên, triển khai theo golden paths; kết nối **service catalog, software templates, self-service API, policy guardrails, CI/CD, vận hành nền tảng và đo trải nghiệm developer**. Chủ đề này tập trung vào **khả năng tái tạo môi trường từ đầu vào có phiên bản** (*environment reproducibility*), một yêu cầu giao thoa giữa Platform Engineering, DevOps, SRE, bảo mật và application teams.

Thông điệp cốt lõi:

> **Một môi trường có thể tái tạo khi những đầu vào cần thiết được xác định, khóa phiên bản hoặc có quy tắc giải quyết phiên bản tường minh; quy trình cấp phát có thể lặp lại; và kết quả được kiểm chứng bằng những thuộc tính quan trọng — không chỉ bằng thông báo “apply thành công”.**

Bài học giải thích ranh giới giữa tái tạo và khôi phục dữ liệu, cách xây environment blueprint/lock manifest, quản lý IaC và dependency versions, cấu hình, secrets, test data, drift, policy, vòng đời, bằng chứng và các tình huống lỗi thường gặp.

## 1. “Tái tạo môi trường” nghĩa là tái tạo điều gì?

**Environment reproducibility** là khả năng tạo lại một môi trường theo **hợp đồng đầu vào đã được định danh** để đạt trạng thái và hành vi đáp ứng **tiêu chí tương đương đã công bố**.

Điểm quan trọng là **tương đương theo mục tiêu**, không nhất thiết **giống từng byte**. Hai environments được provision từ cùng blueprint có thể có IP khác nhau, resource IDs khác nhau, chứng chỉ được cấp vào thời điểm khác hoặc secrets đã được rotate. Nếu network policy, loại tài nguyên, API contracts, schema và hành vi kiểm thử đều đúng thì chúng vẫn có thể được xem là tái tạo đạt yêu cầu.

### Những cấp độ có thể yêu cầu

| Cấp độ | Điều muốn tái tạo | Bằng chứng phù hợp |
| --- | --- | --- |
| **Cấu trúc/topology** | Loại resource, network boundaries, account/region policy, quan hệ dependency. | IaC plan, provider inventory, policy checks. |
| **Runtime** | Kubernetes/runtime versions, controller capabilities, application artifact. | Version/digest, observed runtime, health probes. |
| **Cấu hình** | Non-secret settings và cách resolve overrides. | Config revision/hash, schema validation, effective config checks. |
| **Danh tính và quyền** | Workload có đúng những quyền được phép. | IAM evaluation, positive/negative access tests. |
| **Dữ liệu kiểm thử** | Schema và fixtures tái tạo kết quả test. | Migration version, fixture version/seed, dataset checks. |
| **Hành vi** | Những kịch bản người dùng, API và integration tests cần đi qua. | Test results, contract tests và smoke tests. |
| **Vận hành** | Logs, metrics, backup/recovery capability cần thiết. | Observability checks, runbook và policy evidence. |

Một preview dùng để review giao diện có thể chỉ cần mức tương đương thấp hơn một môi trường thử migration trước production. Do đó **reproducibility phải gắn với mục đích môi trường và risk profile**, không biến thành lời hứa chung “100% giống production”.

## 2. Phân biệt tái tạo, tính lặp lại, tính bất biến và khôi phục

Các khái niệm thường bị nhầm:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Reproducibility** | Có thể dựng lại môi trường đáp ứng các tiêu chí tương đương từ input đã biết không? | Dựng lại orders-pr-217 từ blueprint và artifact digest. |
| **Repeatability** | Cùng quy trình chạy nhiều lần trong điều kiện tương tự cho kết quả nhất quán đến đâu? | Tạo preview bằng cùng profile nhiều lần không lỗi. |
| **Idempotency** | Gửi lặp cùng ý định có tạo thêm resource hoặc thay đổi ngoài mong muốn không? | Retry Create không cấp hai database. |
| **Immutability** | Một phiên bản artifact/input sau khi phát hành có được bảo vệ khỏi sửa nội dung không? | Image được pin bằng digest. |
| **Reconciliation** | Desired state và observed state được đối chiếu, xử lý drift thế nào? | GitOps phát hiện replica count sai. |
| **Backup/restore** | Có thể khôi phục dữ liệu/trạng thái đã lưu từ thời điểm trước không? | Restore PostgreSQL từ backup. |
| **Disaster recovery** | Có thể phục hồi dịch vụ và dữ liệu trong mục tiêu RPO/RTO không? | Khôi phục ứng dụng + DB + DNS sau mất vùng. |

**Recreate không phải restore.** Terraform có thể cấp lại database rỗng giống loại cũ, nhưng không khôi phục hàng triệu đơn hàng production. Việc phục hồi dữ liệu cần backup/replication, mục tiêu RPO/RTO, quy trình kiểm chứng và quyền riêng.

**Idempotency không tự đảm bảo reproducibility.** Một request tạo trùng được dedupe nhưng blueprint vẫn lấy image tag latest thì môi trường hôm nay và tuần sau có thể khác.

## 3. Bốn nhóm đầu vào cần xác định

Để tái tạo environment, cần mô hình hóa ít nhất bốn lớp:

1. **Desired blueprint:** topology, loại runtime, resource plans, network, quota và policy.
2. **Workload release:** artifact digest, config revision, migration/contract requirements và workload type.
3. **Data/identity dependencies:** dataset profile/seed, secret references, IAM/workload identity và upstream bindings.
4. **Execution context:** cloud account/region, cluster capabilities, provider APIs, capacity, external service versions và thời điểm.

Không phải mọi thuộc tính execution context đều đóng băng được. Nhà cung cấp có thể thay đổi API, chứng chỉ hết hạn hoặc vùng cloud không còn capacity. Vì vậy cần mô tả **thuộc tính được pin**, **thuộc tính chỉ ràng buộc bằng điều kiện** và **thuộc tính cần phát hiện lúc thực thi**.

### Ma trận đầu vào có phiên bản

| Đầu vào | Định danh/khóa phiên bản nên lưu | Có nên lưu nguyên giá trị trong manifest? |
| --- | --- | --- |
| Software template | Template ID + version/commit | Lưu tham chiếu và metadata phù hợp. |
| Environment blueprint | Blueprint ID + revision/hash | Lưu khai báo được quản lý. |
| IaC module | Source + immutable commit/digest hoặc version bị kiểm soát | Lưu source/ref; không chứa credentials. |
| IaC provider | Provider name, version constraints và lock selection | Lưu lockfile/provider identity. |
| Container image | OCI digest + registry reference | Lưu digest; tag chỉ để hiển thị. |
| Helm chart / deployment package | Chart version + immutable source/commit/digest nếu khả dụng | Lưu source/ref và values version. |
| Config | Config schema + revision/hash + precedence | Chỉ non-secret values hoặc references. |
| Secret | Secret manager ref + policy/version strategy | **Không** lưu plaintext secret. |
| Workload identity | Identity profile/policy revision | Lưu scope và reference, không lưu access token. |
| Data fixture | Generator version, dataset ID, seed, schema version | Lưu recipe; data payload theo policy. |
| Database schema | Migration ID/version và compatibility requirements | Lưu references, không sao chép DB thật. |
| External dependency | API contract version, sandbox/live profile, target policy | Lưu logical binding và verification strategy. |
| Platform policy | Policy bundle ID/version + decision evidence | Lưu rule/reference và thời điểm đánh giá. |

Danh sách này là **hợp đồng đầu vào**, không đòi tất cả hệ thống đều phải dùng cùng một định dạng tệp.

## 4. Mô hình quan hệ của phiên bản môi trường

Một môi trường có thể có nhiều incarnation (lần cấp lại), nhiều deployment và resource bindings. **Template version** khác **blueprint revision**, **artifact version** và **observed runtime version**.

~~~mermaid
erDiagram
    TEAM ||--o{ ENVIRONMENT : owns
    ENVIRONMENT_CLASS ||--o{ ENVIRONMENT : defines_profile
    ENVIRONMENT ||--o{ ENVIRONMENT_RUN : instantiated_as
    BLUEPRINT_REVISION ||--o{ ENVIRONMENT_RUN : specifies
    ENVIRONMENT_RUN ||--o{ RESOURCE_BINDING : provisions
    RESOURCE ||--o{ RESOURCE_BINDING : used_by
    ENVIRONMENT_RUN ||--o{ DEPLOYMENT : hosts
    ARTIFACT ||--o{ DEPLOYMENT : runs
    CONFIG_REVISION ||--o{ DEPLOYMENT : configures
    DATASET_RECIPE ||--o{ ENVIRONMENT_RUN : seeds
    POLICY_BUNDLE ||--o{ ENVIRONMENT_RUN : evaluated_by
~~~

**Environment** là đối tượng logic mà developer nhìn thấy. **Environment run/incarnation** là một lượt cấp cụ thể, có request/run ID, thời điểm, inputs resolution, resource IDs và lifecycle riêng. Tách hai lớp tránh lỗi khi PR bị đóng rồi mở lại, resource được tạo mới nhưng tên environment giữ nguyên.

### Ví dụ các định danh

| Khóa | Ví dụ giả định | Bất biến hay có thể đổi? |
| --- | --- | --- |
| serviceId | orders-api | Ổn định theo service. |
| environmentId | orders-pr-217 | Ổn định cho scope PR/profile. |
| incarnationId | orders-pr-217/run-03 | Mỗi lần recreate có ID mới. |
| blueprintRevision | env-blueprints@commit-4a31 | Bất biến nếu source được bảo vệ. |
| artifactDigest | sha256:... | Theo nội dung artifact. |
| configRevision | orders-test-cfg-18 | Theo lần công bố config. |
| dataRecipe | orders-fixtures-v3/seed-217 | Theo tập dữ liệu tái tạo. |
| resourceRef | cloud/account-a/region-a/db-628 | Resource cụ thể của lần cấp, có thể khác mỗi incarnation. |

Không dùng **branch name hoặc namespace name** làm khóa duy nhất cho cả lịch sử: tên có thể tái sử dụng hoặc thay đổi trong khi resource ID, owner hoặc permissions đã khác.

## 5. Blueprint là hợp đồng, lock manifest là bằng chứng phiên bản đã resolve

Hai đối tượng nên được tách:

- **Environment blueprint:** mô tả **ý định** và những lựa chọn được phép, ví dụ “testing, shared sandbox, PostgreSQL plan small, synthetic fixtures”.
- **Resolved environment manifest/lock record:** ghi **phiên bản đầu vào cụ thể** và nguồn đã được resolve khi cấp, ví dụ template commit, IaC provider versions, artifact digest và config revision.

Một blueprint có thể chọn một **dải phiên bản được hỗ trợ**; khi cấp môi trường, phải ghi lại giá trị cụ thể đã được chọn. Nếu không, hai request dùng cùng profile nhưng chạy ở hai thời điểm có thể nhận kết quả khác mà không truy nguyên được.

### Blueprint khai báo (giả định)

~~~yaml
# Schema minh họa cho IDP, không phải API/CRD chuẩn cài sẵn.
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentBlueprint
metadata:
  name: orders-preview-small
  labels:
    environmentClass: testing
spec:
  ownerPolicyRef: policy://team-owned-preview/v3
  isolationProfile: sandbox-namespace
  runtimeProfile: kubernetes-preview-standard
  infrastructure:
    sourceRef: git://platform/blueprints/orders-preview
    revision: commit-4a31
    databasePlan: postgres-ephemeral-small
  deployment:
    templateRef: template://services/http-api/v7
  data:
    recipeRef: dataset://orders-fixtures/v3
    seedSource: proposal-id
  lifecycle:
    defaultTtlHours: 24
    maxLifetimeHours: 168
  checks:
    - network-isolation
    - identity-bound
    - dataset-ready
    - workload-health
~~~

Các URI và IDs đều mang tính minh họa. Một bản blueprint thực tế phải được validate schema, quyền sửa, owner và compatibility với các runtime đã hỗ trợ; không thể đem nguyên YAML này apply vào Kubernetes.

### Resolved lock record (giả định)

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: ResolvedEnvironmentInputs
metadata:
  environmentId: orders-pr-217
  incarnationId: run-03
spec:
  blueprint:
    source: git://platform/blueprints/orders-preview
    revision: commit-4a31
  provisioner:
    moduleRevision: commit-b72e
    providerLockRef: artifacts://platform/locks/preview-2026-12
  runtime:
    profileRevision: kubernetes-preview-standard/v6
    capabilitySet: preview-capabilities/v3
  workload:
    serviceId: orders-api
    sourceRevision: commit-abc123
    artifactRef: registry.example.org/orders-api
    artifactDigest: sha256:illustrative-placeholder
    configRevision: orders-test-cfg-18
  data:
    recipeRef: dataset://orders-fixtures/v3
    seed: 217
    schemaVersion: orders-schema-18
  security:
    policyBundleRef: policy://team-owned-preview/v3
    workloadIdentityProfile: identity://orders/test-restricted/v2
    secretRef: secret://team-checkout/test/orders-api
    secretVersionPolicy: current-approved-at-provision
  constraints:
    region: sandbox-region-a
    isolationTier: shared-sandbox
~~~

**Digest thay thế chưa hợp lệ** để chạy image thật. Khóa và đường dẫn là schema giả định; các tệp lock dùng trong thực tế cần có content hash/chữ ký nếu tổ chức yêu cầu xác minh tính toàn vẹn.

Quan trọng: **secretVersionPolicy: current-approved-at-provision** không pin đúng một giá trị bí mật qua thời gian. Nếu cần tái hiện một version credential để điều tra, phải dùng cơ chế/permissions được kiểm soát; không tự giữ secret cũ ngoài retention, rotation và security policy.

## 6. “Same inputs” không đồng nghĩa “same outputs”

Các nguồn không xác định (*nondeterminism*) có thể làm hai môi trường khác nhau dù blueprint version giống nhau:

- Cloud tạo resource IDs, IP, timestamps khác nhau.
- Managed database chọn patch version mới được nhà cung cấp áp dụng tự động.
- Image tag hoặc IaC module branch thay đổi nội dung.
- Helm chart tham chiếu base image mutable.
- Secret current version được rotate giữa hai lượt cấp.
- External sandbox API thay hành vi hoặc rate limit.
- Fixture generator dùng random seed hệ thống hoặc thời gian hiện tại.
- Capacity thiếu khiến scheduler chọn vùng/node khác.
- Runtime controllers, admission policies và CRDs được nâng cấp.
- Dữ liệu stateful tiếp tục biến đổi sau khi tạo.

Vì vậy môi trường cần **reproduction contract** nêu:

1. Những đầu vào **khóa được và phải khóa**.
2. Những đầu vào **được resolve theo policy** và cần ghi kết quả.
3. Những thuộc tính **chấp nhận khác nhau** (ID, timestamp, IP) nhưng phải thỏa constraints.
4. **Verification assertions** chứng minh mức độ tương đương cần thiết.
5. Những yếu tố **không thể hoặc không được phép tái tạo** (production data, secret bị thu hồi).

Không nên khẳng định “deterministic 100%” khi còn cloud APIs, data và external dependencies nằm ngoài quyền kiểm soát.

## 7. Kiến trúc luồng: từ yêu cầu đến bằng chứng tái tạo

~~~mermaid
flowchart TB
    DEV["Developer / CI / Portal request"]
    API["IDP Environment API"]
    POL["Identity + policy + quota"]
    RESOLVE["Resolve blueprint, modules, images, config, data recipe"]
    LOCK["Persist resolved inputs + provenance"]
    IAC["IaC / provisioner"]
    TARGET["Runtime, network, resources"]
    DEP["Deploy workload pinned digest"]
    VERIFY["Read observed state + contract tests"]
    REC["Environment registry + resource inventory"]
    CAT["Service catalog / status / evidence"]

    DEV --> API --> POL
    POL -->|"authorized"| RESOLVE
    POL -->|"denied"| STOP["Explain reason / allowed alternative"]
    RESOLVE --> LOCK --> IAC --> TARGET --> DEP --> VERIFY
    VERIFY -->|"pass"| REC --> CAT
    VERIFY -->|"fail / unknown"| FAIL["Failed / Reconciling + runbook"]
    FAIL -. "safe retry" .-> IAC
~~~

**Lock record phải được tạo ở đúng thời điểm resolve.** Nếu hệ thống chỉ lưu blueprint name mà không lưu phiên bản artifact/config thực đã chọn, không thể biết lần cấp đó chạy cái gì. Khi provider source thay đổi sau đó, lock record vẫn giúp giải thích bản cũ.

### Những ranh giới quyền

Developer yêu cầu qua API có quyền theo team/environment; resolver lấy metadata từ nguồn có thẩm quyền; provisioner dùng **machine identity riêng có scope hạn chế**. Không chạy code PR chưa được tin cậy cùng quyền cloud administrator chỉ để làm quá trình tạo môi trường tiện hơn.

## 8. Version hóa software template và golden path

Software template tạo skeleton service, CI/CD config, IaC references, health checks và metadata. Nhưng template thay đổi theo thời gian: bản v2 thêm observability, bản v3 đổi security defaults, bản v4 nâng runtime.

### Hai lớp version phải thấy rõ

- **Template release:** ví dụ http-api-template/v7, dùng khi tạo service hoặc environment.
- **Generated project/repository state:** code và cấu hình mà developer đã tiếp tục thay đổi sau khi dùng template.

Không được suy rằng service tạo từ template v7 **luôn chạy đúng nội dung v7**. Template là điểm khởi đầu; sau khi copy vào repository, code có thể diverge. Để tái tạo phải ghi **revision của repository thực** và **version của workflow/provisioning templates đang sử dụng**.

### Quản trị thay đổi template

1. Phát hành template có version và changelog tương thích.
2. Kiểm tra breaking changes đối với blueprint và services hiện có.
3. Có migration guide cho service tạo từ phiên bản cũ.
4. Pin template reference cho các lần recreate cần fidelity.
5. Không ép toàn bộ environments cũ nhận thay đổi “latest” ngầm.
6. Theo dõi deprecation/security fixes; pin cũ không có nghĩa được dùng mãi khi đã có lỗ hổng.

**Reproducibility và security patching là hai nhu cầu cần hòa giải**: bản cũ có thể tái hiện trong sandbox cô lập phục vụ điều tra, nhưng production phải tuân chính sách phiên bản được hỗ trợ.

## 9. IaC: pin modules, providers và quyền thực thi

Infrastructure as Code (IaC) là cơ chế quan trọng để mô tả topology và resource plans. Tuy nhiên **“có file Terraform” chưa đủ để tái tạo** nếu dùng module từ branch mutable, provider version không cố định hoặc phụ thuộc vào cấu hình tài khoản cloud không được quản lý.

### Những đầu vào của một IaC run

| Nhóm | Cần quản lý |
| --- | --- |
| **Source IaC** | Repository/commit, module source/commit hoặc version cố định được bảo vệ. |
| **Provider selection** | Version constraints + provider lock selection. |
| **Toolchain** | CLI/engine version, runners/container tool images. |
| **Variables** | Non-secret input versions và thứ tự resolve. |
| **Backend/state** | State location, lineage/locking, quyền, encryption và audit. |
| **Credentials** | Workload identity/provider role đúng scope; không commit plaintext. |
| **Policy** | Module/config validations, cost/quota, security checks và approvals. |
| **Provider context** | Cloud account, region, quotas, available services và API behavior. |

### Ví dụ minh họa cấu hình Terraform

~~~hcl
terraform {
  required_version = "~> 1.9.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

module "preview_network" {
  source = "git::https://git.example.org/platform/preview-network.git?ref=COMMIT_SHA_PINNED"
  environment_id = var.environment_id
}
~~~

**Đây là mẫu minh họa, không phải hướng dẫn sử dụng version mới nhất hay lựa chọn provider cho hệ thống thật.** Dòng ref phải được thay bằng commit hash tồn tại và được quản trị; cách chọn tool/provider versions phải phù hợp môi trường đang vận hành. Với Terraform, tệp **.terraform.lock.hcl** ghi lựa chọn provider dependency và checksums trong phạm vi hỗ trợ. Nó **không tự khóa mã remote module Git nếu module ref vẫn mutable**, cũng không khóa cloud API hoặc dịch vụ managed bên ngoài.

### Vì sao version constraint chưa phải pin tuyệt đối?

Ràng buộc như ~> 5.0 cho phép nhiều bản provider. Khi muốn tái tạo chính xác lựa chọn, cần **lockfile**, cách cài đặt có kiểm tra integrity và ghi version thực của provisioner. Không dựa vào máy của developer vô tình có plugin khác phiên bản.

### IaC state khác desired manifest

State chứa thông tin về resources đã quản lý, IDs và đôi khi cả dữ liệu nhạy cảm. Nó là **trạng thái vận hành** cần bảo vệ, không phải “file đầu vào công khai” hay bản backup nghiệp vụ. Mất state có thể gây khó khăn cho việc tiếp tục quản lý; nhưng **sao chép state cũ sang một môi trường mới** có thể trỏ nhầm tài nguyên thật. Recreate cần **state mới có identity mới**, trừ những quy trình import/restore được kiểm soát và có mục đích.

## 10. GitOps, Kubernetes, Helm và runtime versions

GitOps giúp quản lý desired manifests, nhưng để tái tạo cần version hóa cả **nội dung render** và những thành phần tạo ra nó.

### Những gì cần ghi

- Git commit của manifests/values.
- Helm chart version hoặc source revision và các chart dependencies.
- Values files/config revision theo môi trường cùng quy tắc override.
- Immutable container image digest và pull policy thích hợp.
- Kubernetes API/cluster/runtime capability versions liên quan.
- CRDs, admission controllers, operators và policy bundle revisions.
- Network/storage/ingress class và những tính năng môi trường cần.

### Mẫu deployment pin image bằng digest

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: orders-pr-217
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      containers:
        - name: orders-api
          image: registry.example.org/orders-api@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            initialDelaySeconds: 3
            periodSeconds: 5
~~~

Đây là manifest minh họa; placeholder digest phải thay bằng SHA-256 digest hợp lệ lấy từ registry, readiness path phải khớp ứng dụng và security resources cần cấu hình phù hợp. **Kubernetes không biến một image tag mutable thành immutable chỉ vì manifest nằm trong Git.**

### Rendered output khác source values

Khi Helm chart hoặc Kustomize sinh manifests, đầu ra chịu ảnh hưởng template version, values, plugins, tool version và có thể phụ thuộc vào cluster capability. Có thể lưu **rendered manifests checksum** hoặc artifact của bước render để tái hiện/so sánh khi điều tra. Không mặc định “cùng chart version” nghĩa là cùng Kubernetes objects nếu values hoặc công cụ render khác.

## 11. Container artifact và chuỗi cung ứng phần mềm

Nhiều sai khác môi trường bắt nguồn từ quá trình build, không phải provisioning:

- Một Dockerfile dùng FROM image:latest.
- Package manager resolve dependency không có lockfile.
- Build đọc ngày giờ hiện tại hoặc fetch script từ URL mutable.
- Toolchain trên runner đổi version.
- Repository tag được gắn lại sang artifact khác.
- Artifact được build lại sau kiểm thử thay vì promote bản đã kiểm chứng.

### Đầu vào build nên có

| Thứ cần định danh | Ví dụ | Mục đích |
| --- | --- | --- |
| Source commit | Git SHA | Xác định code. |
| Build definition | Pipeline revision, Dockerfile commit | Xác định cách build. |
| Toolchain | Builder image digest, compiler/runtime versions | Giảm khác biệt do công cụ. |
| Dependency resolution | Lockfiles, module/package versions | Tránh lấy phụ thuộc mới ngoài ý định. |
| Base image | OCI digest | Hạn chế thay đổi image nền bất ngờ. |
| Artifact result | OCI digest và registry ref | Pin nội dung được triển khai. |
| Build evidence | Tests, scan results, provenance/attestation khi có | Hỗ trợ xác minh nguồn và tính toàn vẹn. |

**Reproducible builds** ở mức byte-identical là một mục tiêu chuyên sâu: một số build vẫn thêm timestamps, thứ tự file khác nhau hoặc metadata không ổn định. Với IDP, trước hết cần bảo đảm **artifact được triển khai có đúng digest đã kiểm thử**; muốn tái build ra đúng byte-for-byte phải có thêm kiểm soát riêng và phép so sánh digest thực.

### Build once, promote digest

Một golden path là build, kiểm thử và publish artifact digest, rồi promote **cùng digest** sang test, preprod và production theo policy. Điều này giảm rủi ro “production được build lại khác với bản preprod”. Nhưng **cùng image không đảm bảo cùng hành vi** nếu config, dữ liệu, secrets và upstream khác nhau; các yếu tố ấy vẫn phải được version hóa/kiểm chứng.

## 12. Effective configuration phải được xác định có version

Cấu hình môi trường thường gồm **base defaults + environment profile + region/team/tenant overrides + service-specific values**. Cần chỉ rõ thứ tự ưu tiên và khóa nào không được override.

~~~yaml
# Schema minh họa để giải thích config resolution.
serviceId: orders-api
configuration:
  schemaRevision: orders-config-schema-v3
  baseRevision: base-http-service-v5
  environmentProfileRevision: testing-v6
  teamOverrideRevision: checkout-overrides-v2
  allowedOverrides:
    - logLevel
    - requestTimeoutMs
    - featureFlags
  enforcedByPolicy:
    - paymentEndpointClass
    - dataClassification
    - workloadIdentityProfile
  effectiveConfigHash: sha256:illustrative-config-hash
~~~

Các tên khóa và hash đều giả định. **Effective config** là kết quả đã resolve theo precedence; **config sources** là đầu vào riêng có version. Nếu chỉ lưu version của base profile mà bỏ qua team override, tái tạo có thể sai hành vi.

### Tách config và code

Nên phân biệt:

- **Artifact digest:** nội dung mã/nhị phân.
- **Non-secret config revision:** cách chương trình được cấu hình.
- **Secret refs/version strategy:** quyền truy cập được cấp từ hệ thống có thẩm quyền.
- **Runtime policy revision:** giới hạn identity/network/quota.

Feature flags có thể là config động; với flag được quản lý bởi dịch vụ ngoài, cần lưu **snapshot hoặc change event reference** khi muốn điều tra behavior tại thời điểm cũ. Không có snapshot/phiên bản, việc “tái tạo bản phát hành” có thể dùng trạng thái flag mới.

## 13. Secrets: không khóa bằng cách sao chép mật khẩu

Bí mật có vòng đời riêng. Credential phải được rotate/revoke khi cần; **pin secret plaintext mãi mãi để phục vụ tái tạo là thiết kế nguy hiểm**.

### Cách biểu diễn đúng

Lưu:

- **Secret reference** trong secret manager có thẩm quyền.
- **Workload identity profile** và scope IAM/network được phép.
- **Version/alias strategy**: version cố định được policy cho phép, current-approved, hoặc dynamic credential.
- **Rotation policy** và thông tin version metadata an toàn khi cần truy vết.
- **Verification**: workload có thể truy cập đúng resource, không có quyền đọc resource khác.

Không lưu:

- Plaintext tokens, API keys, DB passwords, private keys.
- Secrets trong image layers, build logs, CI artifacts, catalog snapshots.
- Secret cũ đã hết hạn/revoked để “recreate chính xác” nếu retention không cho phép.

### Khi secret đã rotate

Một preview recreate từ blueprint cũ có thể nhận credential mới. Điều này **vẫn phù hợp reproducibility về chức năng** nếu quyền, issuer/audience, resource scope và behavior đạt contract. Nếu mục tiêu là điều tra sự cố do secret version cũ, cần bằng chứng metadata/log audit trong giới hạn chính sách, không giả định được phép khôi phục credential đã revoke.

**Identity của build runner, provisioner và workload phải tách nhau.** Một request từ PR chưa tin cậy không được dùng quyền cloud admin hay prod secrets chỉ vì nó có thể tái tạo môi trường.

## 14. Test data là một đầu vào có version, không phải dữ liệu tùy hứng

Thử nghiệm cần lặp lại cùng điều kiện dữ liệu để xác định lỗi đến từ code hay fixtures. Một dataset recipe có thể gồm:

- Schema/migration target.
- Fixture generator source/version.
- Random seed cố định theo PR/test run.
- Data shape, edge cases và relationship constraints.
- External sandbox/mocks version.
- Reset strategy và retention.
- Checksum của dataset xuất ra, khi khả thi và không vi phạm bảo mật.

### Ví dụ một recipe dữ liệu

~~~yaml
# Ví dụ IDP TestDataRecipe, không phải cấu hình chuẩn có sẵn.
apiVersion: platform.example.org/v1alpha1
kind: TestDataRecipe
metadata:
  name: orders-fixtures-v3
spec:
  generator:
    imageRef: registry.example.org/testdata/orders-generator
    digest: sha256:illustrative-placeholder
    seed: 217
  databaseSchema:
    requiredVersion: orders-schema-v18
  scenarios:
    - successful-checkout
    - payment-declined
    - inventory-timeout
    - duplicate-event
  safety:
    classification: synthetic
    externalSideEffects: sandbox-only
  reset:
    mode: recreate-from-seed
~~~

Một **fixed seed** không đủ nếu generator code, thư viện, locale/timezone hoặc đồng hồ hệ thống vẫn thay đổi logic sinh dữ liệu. Khi cần test tái lập cao, cần khóa cả **generator artifact, schema, config và clock assumptions**.

### Không sao chép production data mặc định

Production-derived data chỉ nên dùng khi thật sự cần, qua phân loại, giảm thiểu, xử lý/khử nhận dạng phù hợp và đánh giá nguy cơ tái nhận dạng; có owner, quyền, retention và cleanup. **Không coi database production backup là một fixture phổ thông**.

## 15. Database migration làm ranh giới tái tạo phức tạp hơn

Một lần recreate từ đầu có thể chạy migration 1 → 18 để có schema v18. Nhưng production database có thể đã tiến hóa qua nhiều năm với dữ liệu và các migration một lần, nên kết quả không nhất thiết tương đương với “đang chạy production ở schema 18”.

### Hai chiều cần xét

1. **Schema reproducibility:** schema cuối cùng, indexes, constraints, extensions và các thuộc tính quan trọng có thể dựng được từ migrations và engine versions hay không?
2. **Data state reproducibility:** dữ liệu kiểm thử/khôi phục có xuất phát từ nguồn có quyền, version/backup nào và đạt consistency constraints không?

| Trường hợp | Khả năng tái tạo | Điều kiện |
| --- | --- | --- |
| Test DB rỗng, migration có version | Thường tốt nếu scripts và runtime tương thích. | Pin migration bundle, engine và các dependencies. |
| Synthetic fixtures | Tốt khi generator/seed/schema được kiểm soát. | Kiểm chứng dataset checksum/behavior. |
| Production DB có lịch sử giao dịch | Không thể tạo lại từ schema và artifact đơn thuần. | Backup/replication/recovery plan. |
| Migration phá hủy cột/dữ liệu | Recreate schema không khôi phục data đã mất. | Compatibility/migration design và recovery controls. |

### Expand-and-contract

Khi cần ứng dụng A và B cùng hoạt động trong rolling update, ưu tiên migration tương thích theo giai đoạn: thêm cấu trúc mới, chuyển consumer, rồi bỏ cấu trúc cũ khi an toàn. IDP có thể cung cấp workflow, policy gates và migration evidence nhưng **application/data owner** chịu trách nhiệm logic schema/domain.

## 16. External dependencies và những đầu vào không thể đóng băng

Một môi trường không sống độc lập. Nó có thể phụ thuộc vào payment sandbox, identity provider, email sandbox, upstream APIs hoặc managed database được cập nhật tự động.

| Phụ thuộc | Có thể khóa/ghi lại | Phần khó bảo đảm |
| --- | --- | --- |
| Internal API | API contract version, service ID, sandbox target. | Trạng thái runtime, dữ liệu, traffic và availability. |
| Managed PostgreSQL | Engine family/version yêu cầu, schema version. | Provider patch windows, storage topology, maintenance. |
| Payment sandbox | Account/mode và API contract version. | Sandbox data reset, rate limit, provider behavior. |
| Identity provider | Client/app registration config và identity profile. | Token expiry, key rotation, external availability. |
| Email/SMS sandbox | Provider account, test sink, allowlist. | Message delivery timing và external service policies. |
| Network/DNS | Logical service endpoints và route policy. | Dynamic IPs, DNS propagation và transient errors. |

Một **reproduction contract** cần biết dependency nào có thể **stub/mock**, dependency nào cần dùng bản thực và giới hạn chấp nhận sai khác. Nếu buộc phải dùng external system live, phải quản lý side effects và quyền theo chính sách chứ không “tái hiện” bằng cách chạy giao dịch thật.

### Time, randomness và scheduling

Test nhạy cảm với thời gian có thể dùng fake clock, time freezing ở lớp ứng dụng hoặc dữ liệu theo mốc tương đối. Test xử lý song song có thể phụ thuộc thứ tự scheduling; thay vì hứa một kết quả tuyệt đối, nên định nghĩa **invariants** như eventual convergence, at-least-once processing và idempotency.

## 17. Reproducibility profiles theo mức fidelity

Một IDP có thể cung cấp các mức tái tạo khác nhau:

| Profile | Mục đích | Bắt buộc tái tạo/kiểm chứng |
| --- | --- | --- |
| **Preview-functional** | Review PR/UI, integration cơ bản. | Artifact/revision, config, synthetic fixtures, access và smoke tests. |
| **Integration-contract** | Kiểm tra API/message dependencies. | Contract versions, sandbox resource bindings, schema và integration tests. |
| **Migration-validation** | Xác nhận schema migration và backward compatibility. | DB engine range, schema versions, migration scripts/data recipes. |
| **Release-candidate** | Kiểm chứng ứng viên production. | Cùng artifact digest, runtime/policy/config semantics quan trọng, rollout checks. |
| **Performance-experiment** | Đánh giá tải và hiệu năng. | Capacity assumptions, topology, load generator version, dataset scale. |
| **Recovery-drill** | Thử phục hồi service/data. | Infrastructure blueprint, backup references, restore procedure, RPO/RTO verification. |

Một environment có thể dùng profile **preview-functional** mà không có dữ liệu production. Không nên gắn nhãn “production parity 100%” cho một staging nhỏ vì không thể kiểm chứng capacity, dữ liệu thật hoặc tất cả external services.

**Fidelity nên là tập tiêu chí có thể kiểm chứng**, không phải huy hiệu marketing.

## 18. Truy vết nguồn và bằng chứng cần ghi sau mỗi lần tạo

Một environment creation run nên tạo một **provenance record** có thể dùng khi debug và điều tra:

| Trường | Ý nghĩa |
| --- | --- |
| requestId / environmentId / incarnationId | Liên kết yêu cầu, môi trường logic và lần cấp cụ thể. |
| actor / ownerTeamId | Ai yêu cầu và ai chịu trách nhiệm. |
| blueprint ID/revision | Desired topology và các rule đã chọn. |
| resolver version | Logic và policy giải quyết profile/inputs. |
| toolchain / providers / module locks | Những công cụ và module đã được dùng. |
| artifact digest / build provenance | Bản workload thực được triển khai. |
| config revision / secret refs | Cấu hình và credential contract (không plaintext). |
| data recipe/seed/schema version | Điều kiện dữ liệu và migration. |
| policy decision ID/version | Guardrails được đánh giá tại thời điểm tạo. |
| resource IDs / execution target | Những tài nguyên thật đã tạo với provider và scope. |
| observed status/evidence | Kết quả kiểm tra Ready, network, DB, identity và tests. |
| timestamps / source freshness | Khi nào nguồn đã xác nhận trạng thái. |

**Ghi manifest lock trước provisioning** giúp biết request đang muốn tạo gì; **ghi observed inventory sau provisioning** giúp biết đã thực sự tạo gì. Cả hai cần có nếu muốn xử lý partial failures, drift và tái hiện một lần cấp cũ.

## 19. Hợp đồng Self-service API: Create và Recreate khác nhau

Một IDP nên phân biệt **tạo mới theo profile hiện hành** và **tái tạo theo đầu vào đã khóa**:

- **CreateFromBlueprint:** chọn blueprint được phép, resolve input versions theo policy hiện hành, ghi lock record rồi cấp.
- **RecreateFromRun:** đọc lock record của một run cũ, kiểm quyền, xác định thành phần nào có thể dùng lại và thành phần nào phải thay thế an toàn.
- **CloneForInvestigation:** tạo **môi trường mới** phục vụ debug từ recipe hợp lệ, không đụng data/resource của production.
- **ReconcileExisting:** so sánh hiện trạng một environment với desired spec; không tự đồng nghĩa việc xóa rồi tạo lại.

### Ví dụ request tái tạo (schema giả định)

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: EnvironmentRecreateRequest
metadata:
  name: orders-pr-217-replay
spec:
  source:
    environmentId: orders-pr-217
    incarnationId: run-03
    resolvedInputsRef: manifest://environments/orders-pr-217/run-03
  target:
    environmentClass: testing
    profile: preview-functional
    region: sandbox-region-a
  reproduction:
    mode: equivalent-with-approved-substitutions
    preserveArtifactDigest: true
    preserveConfigRevision: true
    regenerateCredentials: true
    data:
      recipe: orders-fixtures-v3
      seed: 217
  lifecycle:
    ttlHours: 24
    cleanupOnExpiry: true
~~~

**equivalent-with-approved-substitutions** thể hiện chủ ý: một policy bundle hoặc provider phiên bản cũ có thể không còn được phép chạy vì lỗ hổng. IDP cần chỉ rõ thay thế nào đã diễn ra, bằng chứng tương thích và **khác biệt so với run gốc**, không âm thầm nói “tái tạo giống hệt”.

### Trả trạng thái bất đồng bộ

~~~json
{
  "requestId": "recreate-req-904",
  "environmentId": "orders-pr-217-replay",
  "incarnationId": "run-01",
  "status": "accepted",
  "inputResolution": {
    "sourceRun": "orders-pr-217/run-03",
    "lockRef": "manifest://environments/orders-pr-217-replay/run-01",
    "substitutionsPendingApproval": 0
  },
  "statusUrl": "https://platform.example.org/environments/orders-pr-217-replay"
}
~~~

Response ví dụ không mang secrets và chưa chứng minh environment đã sẵn sàng. Backend phải kiểm tra **actor, owner, input integrity, policy, data classification, network, quota, TTL, target và permissions** trước khi cấp tài nguyên.

## 20. State machine: khóa đầu vào trước, Ready sau kiểm chứng

Tái tạo là một **workflow có trạng thái**, không phải “chạy lệnh init rồi báo xanh”.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: invalid / unauthorized
    Validating --> Resolving: policy allows
    Resolving --> Blocked: missing or incompatible input
    Resolving --> Locked: version resolution complete
    Locked --> Provisioning: quota reserved
    Provisioning --> Verifying: resources created
    Provisioning --> Failed: partial error
    Verifying --> Ready: invariants verified
    Verifying --> Failed: assertion fails
    Failed --> Reconciling: safe retry
    Reconciling --> Verifying: resources aligned
    Ready --> Updating: authorized input change
    Updating --> Verifying: new generation deployed
    Ready --> Deleting: TTL / owner request
    Failed --> Deleting: cleanup requested
    Deleting --> Deleted: verified cleanup
    Deleting --> CleanupFailed: residual resource
    CleanupFailed --> Deleting: safe retry
    Deleted --> [*]
    Rejected --> [*]
    Blocked --> [*]
~~~

Một implementation có thể tách Requested/Ready trạng thái environment và các trạng thái deployment run. Điều quan trọng là **không đặt Ready chỉ vì provisioner trả exit code 0**.

### Điều kiện để trả Ready

- Blueprint/lock record hợp lệ, có nguồn và version resolution đầy đủ.
- Những resources bắt buộc đã tồn tại với đúng scope/owner.
- Network/identity guardrails thực thi đúng, không chỉ có tên policy object.
- Artifact digest, config version và workload placement khớp yêu cầu.
- Data schema, fixtures và upstream contracts được kiểm chứng trong phạm vi profile.
- Runtime readiness, endpoint và smoke/integration checks đạt.
- Resource inventory, TTL, quota và support links được cập nhật.

Nếu provider chưa thể xác minh trạng thái hoặc dependency source bị mất kết nối, nên trả **Unknown/Reconciling/Failed** theo contract, không tự động giả định pass.

## 21. Tạo lại từ zero hay sửa environment hiện có?

Hai hành trình có mục đích khác nhau:

| Chiến lược | Cách làm | Khi phù hợp | Rủi ro |
| --- | --- | --- | --- |
| **Clean recreate** | Tạo incarnation mới từ lock/blueprint, cấp resource mới. | PR preview, sandbox, test fixtures. | Chi phí cấp mới; data/state cũ có thể mất nếu không giữ có chủ đích. |
| **In-place reconciliation** | Điều chỉnh resource đang chạy về desired state. | Môi trường dài hạn và cập nhật không phá hủy. | Drift, nguy cơ thay thế tài nguyên có dữ liệu. |
| **Immutable replacement** | Tạo target mới, verify rồi chuyển traffic/consumer. | Runtime slots, một số stateless services. | Cần migration, routing và cleanup đúng. |
| **Restore from backup** | Dựng hạ tầng rồi restore state đã lưu. | Recovery drill hoặc data recovery có thẩm quyền. | RPO/RTO, consistency, mất giao dịch sau snapshot. |
| **Logical clone** | Nhân bản cấu trúc và data recipe thay vì data thực. | Debug/reproduce trong sandbox. | Không mô phỏng mọi tương tác với dữ liệu thật. |

**Clean recreate** thường dễ kiểm chứng hơn khi muốn phát hiện IaC/script có thể dựng lại từ đầu. **In-place reconcile** cần thiết cho tài nguyên stateful hoặc production, nhưng có thể che lỗi vì dựa vào trạng thái đã được sửa tay từ trước.

### “Cattle vs pets” không phải phép xóa dữ liệu

Có thể coi stateless preview workloads là thay thế được, nhưng database với dữ liệu thật vẫn cần quản lý state, backup và retention. Không dùng mục tiêu reproducibility để hợp thức hóa xóa production DB và “tạo lại” mà không có recovery plan.

## 22. Idempotency, concurrency và generation

Một developer bấm Recreate hai lần do mạng chậm. Hai CI jobs cùng tạo preview cho một PR. Một webhook cũ đến sau khi blueprint đã cập nhật. Không có xử lý đồng thời, IDP có thể cấp nhiều tài nguyên hoặc tái áp version cũ.

### Các invariant quan trọng

1. **Stable request identity:** cùng ý định và idempotency key trả về cùng request/run.
2. **Environment generation:** mỗi lần thay desired input tạo generation rõ.
3. **Incarnation identity:** khi môi trường bị xóa rồi tạo lại, không tái dùng resource IDs đã thu hồi.
4. **Compare-and-swap/fencing:** worker cũ không được cập nhật trạng thái generation mới.
5. **Atomic quota reservation:** concurrent requests không vượt team quota.
6. **Resource identity by provider:** timeout không dẫn tới create trùng.
7. **Immutable lock record:** sau khi một run bắt đầu, input selection được ghi tường minh; chỉnh sửa tạo record/version mới.

### Ví dụ cạnh tranh

PR #217 có desired revision B. Build B chậm; người dùng push C, build C hoàn tất trước. Nếu IDP lấy “build hoàn tất gần nhất” mà không kiểm tra **desired generation**, B có thể được deploy sau C dù không còn là revision mong muốn.

Vì vậy bộ điều khiển cần xác minh **source revision, run generation và artifact digest** tại lúc apply và xác nhận observed state trước khi ghi catalog “Ready for C”.

## 23. Drift detection: khi môi trường sống khác blueprint

Ngay cả khi được tạo từ input versioned, môi trường vẫn có thể thay đổi trong vòng đời:

- Người vận hành chỉnh IAM/network trực tiếp.
- DB engine được provider tự cập nhật patch.
- Deployment controller đang chạy digest khác desired.
- Feature flag thay đổi mà không có snapshot trong run.
- Cloud resource bị thay thế nhưng binding vẫn giữ provider ID cũ.
- Một dependency API được upgrade lên contract không tương thích.

### So sánh ba lớp

~~~mermaid
flowchart LR
    DES["Desired: blueprint + resolved inputs"]
    AP["Applied: IaC / GitOps / deployment history"]
    OBS["Observed: runtime + cloud + DB + IAM"]
    DIFF["Versioned compare + scope + timestamp"]
    DEC{"Drift / unknown / expected divergence?"}
    SAFE["Safe reconcile trong policy"]
    REVIEW["Review data, security, destructive changes"]
    REPORT["Update evidence + catalog + alert"]
    DES --> DIFF
    AP --> DIFF
    OBS --> DIFF
    DIFF --> DEC
    DEC -->|"không drift"| REPORT
    DEC -->|"an toàn"| SAFE --> REPORT
    DEC -->|"nguy cơ cao"| REVIEW --> REPORT
~~~

| Loại drift | Ví dụ | Quyết định |
| --- | --- | --- |
| **Artifact drift** | Desired digest A, observed B. | Kiểm tra rollout, source event/generation và policy. |
| **Config drift** | Runtime hash khác lock config revision. | Phân biệt update hợp lệ, manual change và incident mitigation. |
| **Security drift** | Test identity được cấp quyền production. | Ưu tiên cách ly, điều tra và sửa policy/permissions. |
| **Data/schema drift** | DB schema lên v19 dù contract yêu cầu v18. | Đánh giá compatibility và dữ liệu trước mọi rollback. |
| **Infrastructure drift** | Storage plan/region khác desired. | Đánh giá capacity, blast radius và tác động thay thế. |
| **Metadata drift** | Registry còn resourceRef đã bị provider xóa. | Reconcile IDs, không tự phỏng đoán resource mới. |
| **Approved divergence** | Nhà cung cấp nâng patch version nằm trong supported range. | Ghi observed version, bằng chứng tương thích và ngoại lệ có hạn nếu cần. |

**Không auto-reconcile mù quáng những thay đổi phá hủy.** “Khớp blueprint” không quan trọng hơn bảo toàn dữ liệu, an toàn người dùng và quy trình khôi phục.

## 24. Kế hoạch kiểm chứng khả năng tái tạo

Muốn khẳng định môi trường tái tạo được, phải **thử recreate có kiểm chứng** chứ không chỉ đọc tệp YAML.

### Bộ kiểm chứng nhiều tầng

| Lớp | Kiểm chứng | Ví dụ tín hiệu |
| --- | --- | --- |
| **Static validation** | Schema, source refs, pinned versions, policy và lock integrity. | Không có mutable latest hoặc commit không tồn tại. |
| **Provisioning** | IaC apply, resource IDs, owner labels, quota và target. | Các resources bắt buộc đã cấp đúng plan. |
| **Security** | IAM, network, data isolation và secret ref access. | Testing không có quyền đọc production resource. |
| **Workload** | Observed digest, config hash, runtime readiness. | Artifact B và config cfg-18 thực tế được áp dụng. |
| **Data** | Schema, fixture seed, checksums và test invariants. | Migration 18, dataset có tình huống cần kiểm thử. |
| **Integration** | API/message contracts, sandbox-only side effects. | Payment sandbox trả kết quả mong đợi, live access bị chặn. |
| **Operational** | Logs/metrics/traces, cleanup/TTL, support links. | Developer tìm được failure reason và runbook. |
| **Equivalence** | So sánh run mới với nguồn theo tolerance/invariant đã công bố. | Khác IP nhưng cùng network boundary và contract. |

### Positive và negative tests

**Positive:** workload test có thể đọc test DB và gọi mock payment được phép.

**Negative:** workload test **không thể** đọc prod DB, prod secret hoặc gọi live payment endpoint. Nên dùng canary/test-only targets để thử denial an toàn thay vì thử nguy hiểm trên dữ liệu khách hàng thật.

### Bằng chứng không nên chỉ là một boolean

Ghi test ID, version của bộ kiểm tra, nguồn dữ liệu, timestamp, target, kết quả và liên kết logs. Một điểm đạt ở môi trường testing hôm qua không chứng minh production environment hôm nay đạt cùng chính sách.

## 25. Recreate test mỗi khi nào?

Không nhất thiết dựng lại toàn bộ tất cả environments sau mọi commit. Nên chọn lịch theo **rủi ro và giá trị kiểm chứng**.

| Trigger | Phép thử hữu ích |
| --- | --- |
| **Blueprint/template update** | Clean recreate sandbox + policy/isolation checks. |
| **IaC provider/module upgrade** | Plan/diff review, integration environment và resource lifecycle test. |
| **Runtime/cluster upgrade** | Recreate profile tiêu chuẩn, CRD/admission compatibility. |
| **Application release candidate** | Artifact digest, config, schema và smoke/contract tests. |
| **Data fixture generator update** | Deterministic replay và data assertions. |
| **Secrets/IAM policy change** | Positive/negative access tests, rotation/revoke checks. |
| **Before critical release** | Release candidate fidelity và recovery plan rehearsal theo rủi ro. |
| **Scheduled control assessment** | Drift, unsupported versions, stale resources, reproducibility failures. |
| **After incident** | Recreate run liên quan trong sandbox, xác minh root cause hypothesis. |

Nếu clean recreate tốn chi phí, có thể dùng **test matrix** trên một số profiles đại diện và kiểm thử static ở lớp sớm; với các trường hợp dữ liệu/production critical, cần bằng chứng mạnh hơn. Không dùng một pipeline xanh trên sample duy nhất để khẳng định mọi tổ hợp cloud/region/workload đều được hỗ trợ.

## 26. Thay đổi đầu vào có phiên bản mà không phá khả năng tái tạo

Mọi input cần cập nhật: security patches, provider versions, runtime upgrades, API contracts, policy rules. Việc khóa phiên bản không có nghĩa mãi mãi giữ bản cũ.

### Một quy trình nâng version có thể kiểm toán

1. Đề xuất version mới và lý do (feature, fix, security, deprecation).
2. Phân loại tác động tới API/schema, network, IAM, resource replacement, cost và dữ liệu.
3. Tạo blueprint/config/lock revision mới, không sửa ngầm record cũ.
4. Dựng thử sandbox bằng clean recreate để phát hiện sai khác.
5. Chạy test compatibility, negative security tests và cleanup/restore khi cần.
6. Ghi migration/rollback plan; với dữ liệu stateful, yêu cầu phê duyệt thích hợp.
7. Promote profile mới theo wave/canary hoặc nhóm pilot.
8. Ghi observed versions và đánh giá drift; xử lý môi trường cũ theo deprecation policy.

### Khi bản pin cũ không còn an toàn

Nếu một image/provider version cũ có lỗ hổng nghiêm trọng, IDP có thể **từ chối dựng lại nguyên trạng** trên hạ tầng chia sẻ. Có thể:

- Chạy trong sandbox cô lập dành cho điều tra nếu được phép.
- Dùng bản vá được duyệt và ghi **substitution manifest**.
- Dùng artifact/config snapshot chỉ để so sánh ngoại tuyến.
- Hạn chế quyền và không kết nối hệ thống có dữ liệu thật.

Thông điệp phải minh bạch: **“Đã tái tạo với các thay thế được phê duyệt”** khác với **“đã tái tạo đúng các inputs gốc”**.

## 27. Tái tạo giữa dev, test, preprod và production

Một IDP nên có **mô hình chung**, nhưng không copy toàn bộ thuộc tính giữa các lớp môi trường.

| Thành phần | Thường có thể chung | Phải tách hoặc kiểm chứng theo môi trường |
| --- | --- | --- |
| **Artifact digest** | Có thể promote cùng digest qua test → preprod → prod. | Policy release và runtime readiness. |
| **IaC modules/templates** | Có thể dùng modules được version hóa. | Plans, tenant/account, region, availability zones và SLO. |
| **Config schema** | Kiểu dữ liệu và validation rules. | Effective values, business flags, endpoints. |
| **Secret integration mechanism** | Secret manager patterns, workload identity mechanisms. | Secret values, version scope, IAM permissions. |
| **Data schema** | Migration patterns và compatibility tests. | Dữ liệu thật/synthetic, retention, backups. |
| **API/message contracts** | Contract definitions và test tooling. | Sandbox/live providers và side effects. |
| **Observability** | Labels, tracing standards, dashboard templates. | SLI/SLO, alert routing, retention, data access. |
| **Lifecycle tooling** | Registry, status, audit, reconciliation. | TTL cho preview; production decommission controls. |

**Production parity** nên diễn giải là **độ tương đồng ở những thuộc tính quan trọng cho mục tiêu kiểm chứng**, không phải tất cả secrets/data/replicas giống nhau. Một preprod nhỏ có thể tái tạo deployment mechanics nhưng không chứng minh hiệu năng tại tải production.

### Promotion fidelity

Nếu artifact đã qua preprod có digest B, production nên deploy cùng digest B khi golden path yêu cầu. Đồng thời cần xác định config revision, secret/access, dependency compatibility và policy gates của production. Một artifact giống nhau không tự cho biết phiên bản DB schema và payment API contract.

## 28. Reproducibility và Disaster Recovery: bổ sung chứ không thay thế

Khả năng tái tạo environment hữu ích khi chuẩn bị khôi phục thảm họa, nhưng **không thể thay backup dữ liệu hoặc kiểm thử failover**.

### Một kế hoạch khôi phục cần hai nhóm đầu vào

**Hạ tầng và ứng dụng có version:**

- Blueprint/module/provider versions, accounts/regions, identities.
- Runtime/container artifacts, config, policy và resource bindings.
- Network routing, DNS, observability và deployment controls.

**Trạng thái cần khôi phục:**

- Backup/snapshot/replication references và khóa giải mã cần thiết.
- Restore point, consistency metadata, encryption và access controls.
- Quy trình khôi phục database, queues, object stores và các external integrations.
- RPO/RTO, thứ tự khởi động dependency, validation và chuyển traffic.

### Những giới hạn cần công bố

- **RPO** đo lượng dữ liệu có thể mất tính theo thời gian so với mục tiêu recovery.
- **RTO** là mục tiêu thời gian phục hồi dịch vụ ở mức đã được cam kết.
- Việc tạo VPC, cluster, workloads thành công chưa chứng minh dữ liệu được restore chính xác.
- Một backup có thể không tự tương thích với schema/runtime mới.
- Khóa giải mã hoặc credentials để restore phải được quản lý theo recovery policy, không nhúng vào blueprint Git.

Một recovery drill cần đo **environment rebuild + data restore + service validation + routing**, không chỉ chạy terraform apply.

## 29. Sử dụng lock record để tái hiện lỗi production an toàn

Giả sử orders-api production gặp lỗi tại artifact B với config cfg-42, PostgreSQL schema 19 và payment API v3. Developer cần tái hiện lỗi để sửa.

Một hành trình phù hợp:

1. Chọn incident time window và deployment record đúng region/target.
2. Lấy source commit, artifact digest, config revision và dependency versions tại thời điểm đó.
3. Lấy blueprint/lock manifest, policy versions và resource bindings đã được ghi.
4. Quyết định những dữ liệu cần mô phỏng bằng synthetic fixtures hoặc production-derived data đã được duyệt.
5. Tạo **incarnation mới trong sandbox**, dùng workload identity và secret refs riêng.
6. Thay live payment provider bằng sandbox/mock có contract tương thích, ghi rõ substitution.
7. Chạy test tái hiện, so sánh observed behavior và bằng chứng với incident.
8. Không tuyên bố “root cause đã được chứng minh” nếu những khác biệt dữ liệu/traffic còn có thể ảnh hưởng.
9. Sau điều tra, cleanup theo TTL, giữ test evidence phù hợp và revoke quyền.

### Điều có thể và không thể tái hiện

Có thể tái hiện **artifact, config structure, schema, controlled fixtures, policy behavior** trong giới hạn. Khó hoặc không được phép tái hiện **giao dịch khách hàng thật, ephemeral credentials đã revoke, external provider outage cùng thời điểm hoặc sự kiện mạng ngẫu nhiên**. Hãy ghi rõ độ tin cậy của kết luận.

## 30. Cleanup, TTL và danh tính của lần tái tạo

Một môi trường tạm có thể được recreate nhiều lần khi PR cập nhật. Mỗi lần cấp phải có **incarnation ID** và **resource inventory** để cleanup không xóa nhầm môi trường mới.

~~~mermaid
sequenceDiagram
    actor Dev as Developer / CI
    participant API as IDP Environment API
    participant REG as Environment registry
    participant POL as IAM / Policy / Quota
    participant WF as Provisioning + Cleanup
    participant CLOUD as Cloud / Runtime

    Dev->>API: Recreate environment from locked run
    API->>REG: Resolve source inputs + new generation
    API->>POL: Authorize, quota, data and policy
    POL-->>API: Approved + reservation
    API->>WF: Create incarnation run-04
    WF->>CLOUD: Provision scoped resources
    CLOUD-->>WF: Resource IDs + observed versions
    WF->>REG: Persist inventory + verification evidence
    REG-->>API: Ready / Failed + conditions
    API-->>Dev: Environment ID, incarnation and status
    Dev->>API: Delete old incarnation / TTL expires
    API->>WF: Cleanup run-03 with generation fencing
    WF->>CLOUD: Delete only run-03 owned resources
    CLOUD-->>WF: Verified deletion or partial failure
    WF->>POL: Reconcile quota after confirmation
~~~

### Những bảo vệ cần có

- Cùng environmentId nhưng **run-03 và run-04 không dùng chung resource ownership ngầm**.
- Worker cleanup cũ không được xóa resource mới chỉ vì chúng có tên gần giống.
- Resource dùng chung còn consumers không bị xóa cùng preview cũ.
- Secrets, IAM grants, DNS, volumes, managed DB và backups có vòng đời/retention rõ.
- Xác nhận Deleted dựa trên provider/resource state, không chỉ lệnh delete được chấp nhận.
- Quota chỉ release theo trạng thái tài nguyên thực và policy đã công bố.

**Tái tạo tốt phải có khả năng thu hồi tốt.** Nếu mỗi lần recreate sinh thêm database/IP mà không bao giờ dọn, reproducibility trở thành công cụ tạo tài nguyên mồ côi nhanh hơn.

## 31. Service catalog: từ môi trường đang chạy về bộ đầu vào đã khóa

Developer nên đi được theo hai chiều:

**Current view:** service → environment → deployment → observed artifact/config → resource bindings.

**History/replay view:** deployment/run → resolved inputs → blueprint/template/IaC modules/provider versions → test/verification evidence.

| Thuộc tính hiển thị | Nguồn có thẩm quyền phù hợp |
| --- | --- |
| Service ID/owner | Service metadata/team registry. |
| Environment class/instance/lease | Environment registry/control plane. |
| Blueprint/lock record | Versioned manifest repository/artifact store. |
| Artifact digest/provenance | CI/registry/build evidence. |
| Desired deployment/config | GitOps/config service. |
| Observed deployment/runtime | Runtime/deployment controller. |
| Resource existence/versions | Cloud/DB provider, IaC inventory. |
| Data recipe/schema | Dataset/migration registry và database actual state. |
| Secret ref/version policy | Secret manager/IAM metadata trong phạm vi quyền. |
| Policy assessment | Policy engine và evidence provider. |
| Health/SLI/alerts | Monitoring systems với observedAt/freshness. |

Catalog có thể **tổng hợp snapshot và deep link**, nhưng không trở thành nguồn sự thật cạnh tranh. Không cho phép người dùng sửa “observed artifact digest” bằng tay nếu runtime mới là nơi có thẩm quyền. Khi nguồn không truy cập được, hiển thị **Unknown/Stale** kèm thời điểm quan sát và đường xử lý.

### Một thẻ thông tin hữu ích cho developer

~~~text
Service: orders-api               Owner: team-checkout
Environment: orders-pr-217        Incarnation: run-04
Blueprint: orders-preview-small / commit-4a31
Toolchain: pinned provisioner + provider lock
Artifact digest: sha256:<verified-digest>
Config revision: orders-test-cfg-18
Dataset: orders-fixtures-v3 / seed=217
DB schema: orders-schema-v18
Policy: team-owned-preview/v3
Reproduction: Verified for preview-functional profile
Observed: runtime verified at 2026-12-01 10:00 UTC
Expires: policy-defined TTL
Links: resolved inputs | provisioning run | resources |
       tests | runtime | drift report | recreate | cleanup
~~~

Đây là ví dụ giao diện, không phải trạng thái thực. IDP nên cho developer xem **differences between runs** khi hệ thống có substitutions hoặc observed drift.

## 32. Đo khả năng tái tạo và trải nghiệm developer

Không nên đo capability này chỉ bằng số blueprint được lưu vào Git. Đích đến là **developer dựng lại một môi trường có thể dùng đúng mục đích với ít thao tác, rủi ro và thời gian chờ hợp lý**.

| Chỉ số | Định nghĩa gợi ý | Phân tích cần kèm theo |
| --- | --- | --- |
| **Locked input coverage** | Tỷ lệ environment runs có bản ghi đủ các input bắt buộc và provenance. | Theo profile, resource type và mức quan trọng. |
| **Clean recreate success rate** | Tỷ lệ yêu cầu hợp lệ đạt verification criteria khi tạo từ trạng thái sạch. | Không đếm policy rejection đúng là lỗi provisioning. |
| **Time to verified recreation** | Từ request được duyệt đến lúc đạt checks, phân vị p50/p90. | Tách resolving, queue, provisioning, data, deployment và verify. |
| **Equivalence assertion pass rate** | Tỷ lệ invariants thuộc reproduction contract đạt. | Không suy từ khác nhau ở IDs/IPs. |
| **Unpinned dependency rate** | Tỷ lệ input quan trọng phụ thuộc mutable refs không được ghi resolved version. | Theo artifact, provider, module, chart, fixture. |
| **Unsupported pinned versions** | Số runs/templates dùng version ngoài support/security policy. | Pin phiên bản không đồng nghĩa an toàn. |
| **Drift detection/recovery time** | Thời gian phát hiện và xử lý drift theo mức rủi ro. | Tách approved vs unauthorized divergence. |
| **Recreate failure cause distribution** | Tỷ lệ lỗi do source missing, version incompatibility, quota/capacity, provider, policy. | Giúp ưu tiên cải thiện golden path. |
| **Cross-environment isolation violations** | Số sự kiện IAM/network/data vượt boundary được xác minh. | Không đánh đổi an toàn để cải thiện tỷ lệ xanh. |
| **Recreation cost per useful run** | Chi phí tài nguyên cho mỗi lần tái tạo được dùng/kiểm chứng. | Đo billing lag, storage và cleanup. |
| **DX task completion** | Developer dựng lại và debug được mà không cần can thiệp thủ công. | Kết hợp telemetry, khảo sát và phỏng vấn. |
| **Cleanup completeness** | Tỷ lệ resource của run cũ được dọn hoặc retained hợp lệ. | Kiểm cả cloud DB, IAM, DNS, snapshots. |

### Ví dụ tính tỷ lệ tái tạo thành công

Trong một pilot có **80 yêu cầu recreate hợp lệ** theo profile preview-functional; **72 yêu cầu** đạt đầy đủ checks trong thời hạn mục tiêu.

\[
\text{Clean recreate success rate}
=\frac{72}{80}\times100\%=90\%
\]

Đây là số liệu giả định. Để diễn giải cần biết tám thất bại thuộc loại nào: source image bị xóa, fixture generator đổi, thiếu capacity, secret policy deny, provider lỗi hay tests không đạt. **Không khắc phục bằng cách bỏ verification checks** chỉ để tăng tỷ lệ.

### Metric về thời gian phải đi cùng chất lượng

Một môi trường provision trong 90 giây nhưng database chưa seed và runtime chưa Ready **không nhanh hơn** môi trường mất 4 phút nhưng thật sự có thể dùng ngay cho review. Bắt đầu và kết thúc đo theo **contract Ready đã công bố**, không theo nút Create hoặc lệnh IaC apply.

## 33. Lộ trình triển khai capability trong IDP

### Giai đoạn 1 — Chọn một hành trình cụ thể

Chọn một nhóm có nhu cầu tái tạo preview/integration environment sau PR update hoặc khi phát hiện bug. Quan sát các đầu vào đang được ghi đâu và những sai khác đang làm test khó lặp lại.

### Giai đoạn 2 — Chuẩn hóa identity và hợp đồng phiên bản

Định nghĩa environment ID, incarnation/run ID, blueprint revision, artifact digest, config schema/revision, dataset recipe, policy/version và resource refs. Phân biệt **có thể pin**, **phải resolve** và **chỉ kiểm chứng theo constraints**.

### Giai đoạn 3 — Khóa những nguồn quan trọng nhất

Pin source IaC/modules, provider selections/lockfiles, builder/toolchain, image digest, config revision và fixture generator. Quản lý secret references bằng IAM/secret manager thay vì plaintext.

### Giai đoạn 4 — Xây API và bằng chứng theo từng run

Tạo CreateFromBlueprint và RecreateFromRun cho một profile nhỏ; ghi resolved lock manifest, observed resource inventory, run status và verification results. Có idempotency, quota và cleanup.

### Giai đoạn 5 — Thử failure modes

Thử provider timeout, resource tạo một phần, image missing, module version không còn hỗ trợ, webhook trùng, PR push revision mới, config drift, credential rotation, schema mismatch và cleanup stuck.

### Giai đoạn 6 — Pilot cùng developer

Yêu cầu một developer khác tạo lại môi trường mà không được hỏi người dựng lần đầu. Ghi thời gian, số lần cần thao tác thủ công, lỗi, khác biệt thực tế và các thuộc tính khó hiểu trong UI.

### Giai đoạn 7 — Mở rộng bằng bằng chứng

Thêm profiles cho migration-validation, release candidate và recovery drill. Tích hợp service catalog, chính sách version lifecycle, security/deprecation, drift reports và DX metrics. Không áp cùng mức fidelity cho mọi workload.

~~~mermaid
flowchart LR
    NEED["User journey + reproduction contract"]
    ID["Stable identities + owners"]
    LOCK["Versioned blueprint + resolved lock"]
    WF["Provision / deploy / verify"]
    QA["Recreate + negative tests + failure drills"]
    DX["Developer pilot + metrics"]
    EXP{"Đạt fidelity, safety và DX?"}
    SCALE["Mở rộng profiles / teams"]
    FIX["Sửa contract, policy hoặc tooling"]
    NEED --> ID --> LOCK --> WF --> QA --> DX --> EXP
    EXP -->|"Có"| SCALE
    EXP -->|"Chưa"| FIX
    FIX -. "iterate" .-> LOCK
~~~

## 34. Những anti-pattern thường gặp

| Anti-pattern | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| **“Cùng Terraform là tái tạo được.”** | Provider/modules/cloud khác giữa các lần chạy. | Pin và ghi versions, context, lockfile; verify observed state. |
| **Image tag latest hoặc nhãn mutable là nguồn danh tính.** | Nội dung workload thay đổi ngoài ý định. | Pin artifact digest, provenance và kiểm tra observed image. |
| **Chỉ lưu blueprint name, không lưu resolved versions.** | Không giải thích được lần cấp cũ đã dùng dependency nào. | Resolved lock manifest theo run/incarnation. |
| **Lưu mọi secret value để tái tạo chính xác.** | Tăng rủi ro lộ quyền và phá rotation/revocation. | Secret references, version policy và identity checks. |
| **Dùng dữ liệu production làm fixtures mặc định.** | Lộ dữ liệu, compliance, side effects. | Synthetic data/versioned generators; quy trình riêng khi thật cần dữ liệu nguồn. |
| **Random fixtures không có seed/phiên bản.** | Test thất bại khó lặp lại. | Seed + generator digest + schema/time assumptions. |
| **Coi IaC apply success là environment Ready.** | Workload, DB, identity hoặc network chưa hoạt động. | Readiness, policy, schema và integration verification. |
| **Gộp environment ID với cloud resource ID.** | Recreate hoặc chuyển vùng làm mất lịch sử/mapping. | Environment identity, incarnation và resource inventory riêng. |
| **Copy state file cũ để tạo môi trường mới.** | State trỏ tới resource thật, nguy cơ sửa/xóa nhầm. | State/ownership mới; import/restore chỉ theo quy trình kiểm soát. |
| **Tự giữ phiên bản cũ mãi cho fidelity.** | Runtime/provider có lỗ hổng hoặc hết support. | Version lifecycle, substitutions minh bạch, sandbox cô lập. |
| **Không ghi config overrides và feature flags.** | Cùng image nhưng khác hành vi. | Effective config hash/version, precedence và flags snapshot refs. |
| **Tái tạo production bằng cách xóa DB rồi provision lại.** | Mất dữ liệu, không đạt DR. | Backup/restore, recovery workflow và RPO/RTO checks riêng. |
| **Không kiểm chứng network/IAM negative paths.** | Test environment có thể truy cập prod dù YAML ghi sandbox. | Enforced IAM/egress + negative tests. |
| **Reconcile mọi drift bằng replace resource.** | Xóa dữ liệu hoặc phá shared dependency. | Risk-aware plan, retention, approval và recovery constraints. |
| **Event đến cuối cùng thắng, bất kể generation.** | Run cũ ghi đè observed state run mới. | Fencing/version ordering và periodic reconciliation. |
| **Xóa namespace coi như xóa environment.** | Database, DNS, tokens, snapshots còn. | Cleanup inventory + provider verification + quota reconciliation. |
| **Đo số lượng manifest mà không thử recreate.** | Nhiều tệp nhưng không biết có hoạt động không. | Clean recreation drills, fidelity assertions và DX task success. |

## 35. Bài tập tình huống: dựng lại môi trường lỗi orders-api

Một công ty có **sáu nhóm backend** và IDP dùng template để tạo preview/integration environments. Vào ngày 1/12, orders-api gặp lỗi trong một PR. Developer muốn dựng lại chính môi trường đã phát hiện lỗi để xác minh bản vá, nhưng gặp vấn đề:

- Blueprint tên **preview-small** luôn lấy phiên bản module IaC mới nhất.
- Một provider được chọn bằng range version nhưng nhóm không commit lockfile.
- Docker image dùng tag **pr-217**, đã bị ghi đè khi PR force-push.
- Helm chart ghi version nhưng values được lấy từ nhánh main tại thời điểm deploy.
- Fixture generator dùng current timestamp và random seed ngẫu nhiên.
- Payment sandbox vừa thay API behavior; contract version không được ghi lại.
- Secret manager đã rotate token; developer muốn copy token cũ vào Git để “giống môi trường ban đầu”.
- Database managed đã nâng patch version tự động và namespace tạo lại nhận IP khác.
- Một test environment vô tình có network access tới production event topic.
- CI báo “deploy succeeded” nhưng observed runtime vẫn chạy digest cũ.
- Khi xóa preview, database managed và DNS record vẫn tồn tại ngoài cluster.

### Nhiệm vụ phân tích

1. **Định nghĩa reproduction contract:** điều gì phải giống, điều gì có thể khác và những khác biệt nào cần ghi rõ?
2. **Danh tính:** đề xuất serviceId, environmentId, incarnation/runId, artifactDigest, resourceRefs và owner.
3. **Đầu vào IaC:** chọn chính sách pin module commit, provider lock và toolchain version; phân biệt lockfile với cloud observed state.
4. **Artifact:** sửa quy trình tag mutable để build/test/deploy dùng digest bất biến có provenance.
5. **Helm/GitOps:** lưu chart, values/config revision và rendered manifests checksum nếu cần.
6. **Test data:** tạo fixture generator có version/seed/schema rõ; phân biệt determinism với dữ liệu thật.
7. **External API:** ghi payment sandbox contract, đánh giá liệu lỗi có tái hiện với provider hiện tại; đề xuất mock/contract test khi cần.
8. **Secrets:** xử lý credential đã rotate mà không copy token cũ vào Git.
9. **Network/IAM:** viết negative tests bảo đảm test workload không truy cập production topic.
10. **Desired/observed:** giải thích CI success khác runtime Ready và cách thể hiện artifact đang chạy.
11. **Version substitution:** nếu module/provider cũ có CVE hoặc không còn support, người dùng có thể làm gì?
12. **State và recovery:** phân biệt recreate test DB synthetic với khôi phục production DB từ backup.
13. **Race:** xử lý webhook PR cũ đến muộn và nhiều requests recreate đồng thời.
14. **Cleanup:** liệt kê resource inventory, shared/dedicated/retained và điều kiện release quota.
15. **KPI:** chọn reproducibility success, version coverage, fidelity test, build provenance, cost và DX metrics.

### Một thiết kế tham khảo

Xây **EnvironmentBlueprint có version** và **ResolvedEnvironmentInputs** riêng cho mỗi run. Gắn artifact digest, IaC provider/module selections, chart/values revision, config hash, data generator digest/seed, secret reference policy và external contract references. Khi recreate, tạo **incarnation mới** bằng identity và sandbox resources khác, không sao chép token hay production data; ghi **substitutions** nếu provider patch hoặc security policy bắt buộc thay phiên bản. Backend trả request ID, trạng thái theo bước và **verification evidence** gồm runtime observed digest, schema, fixtures, network/IAM checks và smoke tests. Cleanup dùng resource inventory của incarnation để tránh xóa nhầm resource dùng chung.

**Điều không thể kết luận chỉ từ YAML:** rằng cloud IP phải giống trước, payment provider không đổi behavior, credentials cũ hợp lệ hoặc bug đã tái hiện với mọi điều kiện. Hãy dùng assertions, timestamps và bằng chứng để mô tả đúng mức độ fidelity.

## 36. Checklist triển khai và tự đánh giá

### Đầu vào và danh tính

- [ ] Có environment ID, incarnation ID, service ID, owner và purpose.
- [ ] Blueprint/template/module source có version hoặc commit rõ.
- [ ] Provider/toolchain versions và lockfile được lưu có integrity phù hợp.
- [ ] Artifact deploy được pin bằng digest và gắn source/build provenance.
- [ ] Config schema, resolution precedence và effective revision được ghi.
- [ ] Secret references/identity scope có version policy, không plaintext values.
- [ ] Data recipe có generator version/seed/schema và classification.
- [ ] External dependencies có contract, sandbox/live policy và nguồn có thẩm quyền.

### Provisioning và kiểm chứng

- [ ] API phân biệt Create/Recreate/Reconcile, có actor authorization.
- [ ] Lock record được ghi trước khi cấp, observed inventory được ghi sau khi cấp.
- [ ] Có idempotency, generation, quota reservation và recovery khi partial failure.
- [ ] Trạng thái Ready dựa trên resource, runtime, data, IAM và verification assertions.
- [ ] Có negative tests cho cross-environment secrets/network/data access.
- [ ] Đánh giá source freshness, drift và substitutions minh bạch.

### Vòng đời, dữ liệu và vận hành

- [ ] Recreate không tùy tiện phá production/shared state hoặc dùng token đã revoke.
- [ ] Có kế hoạch phục hồi dữ liệu/backup riêng với infrastructure recreation.
- [ ] TTL, cleanup, retained evidence và resource ownership được xác định.
- [ ] Quota và resource inventory được đối soát sau cleanup.
- [ ] Catalog hiển thị links, owner, lock/provenance và observed state với timestamps.
- [ ] Có runbook cho source missing, version incompatibility, provider errors và drift.
- [ ] Đo clean recreate success, verified equivalence, lead time, security và DX.

## 37. Ghi nhớ

- **Khả năng tái tạo môi trường là một hợp đồng kiểm chứng được**, không phải chỉ có IaC và một nút “Create”.
- **Blueprint mô tả ý định; resolved lock record ghi những phiên bản thật được chọn; observed inventory chứng minh tài nguyên nào đã được tạo.** Cần cả ba để truy nguyên.
- **Pin đầu vào quan trọng:** template, modules, providers, builder, artifact digest, config, fixture generator/schema và policy revisions; ghi rõ phụ thuộc bên ngoài nào chỉ có thể kiểm chứng theo constraints.
- **Không lưu plaintext secrets để “tái tạo giống hệt”.** Quản lý secret references, workload identity, rotation và quyền truy cập theo môi trường.
- **Artifact reproducibility, environment reproducibility và data recovery khác nhau**. Không thể khôi phục production state chỉ bằng dựng lại cluster và database rỗng.
- **Tái tạo là tương đương theo thuộc tính quan trọng**, có thể chấp nhận IP, resource IDs hoặc credentials mới nếu đạt các invariants.
- **Accepted/apply succeeded không phải Ready.** Phải xác minh runtime digest, config, data, dependency contracts, IAM/network và các kiểm thử thích hợp.
- **Có version vẫn có drift:** provider, data, dynamic config, external API và events có thể thay đổi; cần provenance, timestamps, reconciliation và substitution records.
- **Tái tạo và thu hồi phải cùng được thiết kế:** incarnation IDs, resource ownership, idempotency, TTL, cleanup và quota để không tạo tài nguyên mồ côi.
- **Đo kết quả với developer:** khả năng tạo lại từ đầu, độ chính xác của môi trường, thời gian tới verified Ready, chi phí, an toàn và mức dễ debug.

**Câu hỏi tự ôn tập:** Nếu một preview của orders-api được tạo từ blueprint v3, artifact digest B, config cfg-18 và fixture generator v3 nhưng tuần sau cloud provider đã đổi patch version, payment sandbox thay hành vi và credentials đã rotate, hãy thiết kế **recreate workflow** cho phép developer kiểm chứng lại lỗi mà không dùng production secrets/data. Cần lưu những nguồn/version nào, những khác biệt nào được chấp nhận, test gì để chứng minh fidelity và trạng thái nào được trả về nếu một dependency không còn tái hiện được?

