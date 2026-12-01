# Tích hợp hệ thống CI/CD hiện có thay vì tạo nguồn thực thi cạnh tranh

Khi xây dựng **Internal Developer Platform (IDP)**, đội platform thường muốn cung cấp một nút **Build**, **Deploy** hoặc **Promote to production** ngay trong developer portal. Nhưng doanh nghiệp có thể đã vận hành hệ thống CI/CD với runner, workflow, branch protection, secrets, approval, lịch sử build và dashboard riêng. Nếu IDP xây thêm một bộ runner và pipeline engine độc lập chỉ để tạo trải nghiệm “một cú nhấp”, doanh nghiệp sẽ phải vận hành **hai hệ thống thực thi cạnh tranh**. Chúng có thể triển khai cùng service vào cùng môi trường, dùng chính sách khác nhau và cung cấp hai bộ trạng thái trái ngược.

Cách tiếp cận tốt hơn trong nhiều tổ chức là **IDP làm lớp sản phẩm và điều phối tự phục vụ**, còn **hệ thống CI/CD hiện có tiếp tục thực thi những công việc mà nó đã làm tốt**. IDP chuẩn hóa cách developer yêu cầu build, kiểm thử, phát hành artifact, xin phê duyệt và triển khai; CI/CD chịu trách nhiệm thực thi job/pipeline, quản lý runner và xuất bằng chứng. Một deployment controller hoặc GitOps reconciler hiện hữu có thể tiếp tục là thành phần áp dụng thay đổi vào runtime. Nền tảng phải kết nối các thành phần ấy bằng **hợp đồng**, **quyền**, **định danh** và **trạng thái có thể kiểm chứng**.

Bài thuộc chương **Phân phối phần mềm** trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**: thiết kế IDP như một sản phẩm nội bộ để lập trình viên tự tạo dịch vụ, cấp tài nguyên, triển khai qua các golden path, với service catalog, template, self-service API, guardrail, khả năng vận hành và phép đo trải nghiệm developer. Các tên API, YAML và sơ đồ dưới đây là **thiết kế tham khảo**, không phải endpoint chính thức của GitHub Actions, GitLab CI, Jenkins, Tekton, Argo CD hoặc bất kỳ nhà cung cấp nào.

> **Nguyên tắc cốt lõi:** Đơn giản hóa trải nghiệm developer **không đồng nghĩa tái tạo bộ máy thực thi**. IDP có thể làm một cổng vào thống nhất, nhưng mỗi hành động phải có **một nơi chịu trách nhiệm thực thi và một nguồn sự thật cho trạng thái thực tế**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt trách nhiệm **IDP control plane**, **CI runner/orchestrator**, **artifact registry**, **release controller** và **CD/GitOps reconciler**.
2. Giải thích rủi ro khi hai hệ thống cùng có quyền build, promote hoặc deploy một service vào một environment.
3. Lập bản đồ hệ thống CI/CD hiện hữu, quyền truy cập, trigger, pipeline, approval, secret, artifact và trạng thái.
4. Chọn mẫu tích hợp: **native workflow invocation**, **reusable pipeline template**, **event/webhook**, **read-only federation**, **GitOps pull-based deployment** hoặc adapter nhiều provider.
5. Thiết kế self-service API và adapter dùng ID ổn định, idempotency, correlation ID và status mapping không làm mất ngữ nghĩa.
6. Xác định ranh giới quyền: IDP được yêu cầu điều gì, CI/CD được thực thi điều gì, ai được phê duyệt release và ai được sửa hạ tầng.
7. Tích hợp test evidence, artifact digest, provenance và security checks mà không tạo đường đi né các gate hiện có.
8. Thiết kế quan sát, retry, timeout, reconciliation và giải quyết sự kiện đến trễ/đến lặp.
9. Lập kế hoạch đưa một service lên golden path **theo giai đoạn**, không phá pipeline cũ hoặc tạo hai deployment controllers.
10. Đo trải nghiệm developer và hiệu quả vận hành bằng thời gian đến artifact/deployment, tỉ lệ tự phục vụ và số lần phải chuyển công cụ.

## 2. Bài toán: developer portal mới, CI/CD cũ vẫn hoạt động

Giả sử công ty có:

- **Service catalog** lưu <code>service:org-rental/booking</code> và <code>component:org-rental/booking-api</code>.
- **Repository** chứa source, tests, lockfile và các pipeline definitions.
- **CI platform** hiện hữu chạy unit/integration tests, build OCI image và publish vào registry.
- **Artifact registry** lưu image và digest; một số build có SBOM, provenance hoặc signature.
- **CD/GitOps system** triển khai image sang staging/production theo repository deployment.
- **Approval workflow** hiện hữu áp dụng cho production.
- **Developer portal** mới của IDP muốn cung cấp hành trình tự phục vụ theo golden path.

Một phương án tồi:

~~~mermaid
flowchart TD
    SRC["Source repository"] --> OLD["CI hiện hữu: build + test + publish"]
    SRC --> NEW["IDP tự dựng runner: build + test + publish"]
    OLD --> REG["Artifact registry"]
    NEW --> REG
    OLD --> CD["CD hiện hữu"]
    NEW --> DIRECT["IDP trực tiếp sửa cluster"]
    CD --> PROD["Production"]
    DIRECT --> PROD
~~~

Ở đây có **hai con đường ghi** vào registry hoặc production, có thể dùng branch, toolchain, kiểm thử và approval khác nhau. Portal báo một lần deploy <code>Ready</code> nhưng CD hiện hữu ngay sau đó reconcile về revision khác.

Phương án định hướng:

~~~mermaid
flowchart TD
    DEV["Developer / Portal / CLI / Template"] --> IDP["IDP: intent + authorization + policy"]
    IDP --> API["Integration adapter"]
    API --> CI["CI/CD hiện hữu: pipeline execution"]
    CI --> TEST["Test + Build + Evidence"]
    TEST --> REG["Artifact registry: digest"]
    REG --> CAT["Artifact/Release catalog"]
    IDP --> RELEASE["Release/promotion request"]
    RELEASE --> CD["CD hoặc GitOps reconciler hiện hữu"]
    CAT --> CD
    CD --> RUNTIME["Runtime staging/production"]
    CI --> EVENTS["Status events + API queries"]
    CD --> EVENTS
    EVENTS --> IDP
    IDP --> DEV
~~~

IDP chịu trách nhiệm trải nghiệm và hợp đồng; CI và CD **giữ quyền thực thi của mình**. Điều này không cấm nền tảng bổ sung khả năng mới khi có khoảng trống thật, nhưng phải xác định rõ **khả năng nào chưa được cung cấp**, tại sao cần tạo mới và cách tránh hai source of truth.

## 3. Phân biệt điều phối, thực thi và quan sát

| Lớp | Câu hỏi | Thành phần thường đảm nhận |
| --- | --- | --- |
| **Developer experience** | Tôi có thể yêu cầu build/deploy thế nào? | IDP portal, CLI, template |
| **Intent/admission** | Người này được yêu cầu làm gì? | IDP API, catalog, policy |
| **Workflow orchestration** | Nên gọi luồng nào, theo thứ tự nào? | IDP hoặc CI/CD workflow controller |
| **Execution** | Ai chạy commands/tests/build/deploy? | CI runners, jobs, deployment/GitOps controller |
| **Artifact custody** | Bytes nào đã publish, có bất biến không? | Registry và artifact metadata |
| **Release authorization** | Digest này được dùng ở môi trường nào? | Policy/approval/release service |
| **Desired runtime state** | Environment nên chạy digest và cấu hình gì? | GitOps repo hoặc deployment API |
| **Observed runtime state** | Thực tế đang chạy revision nào, khỏe không? | CD controller, runtime, telemetry |
| **Support and audit** | Ai xử lý khi lỗi, dấu vết nằm đâu? | Platform service ownership, CI/CD logs, audit |

Có tổ chức dùng CI engine vừa build vừa deploy; tổ chức khác dùng CI để build và GitOps cho CD. IDP không nên áp một kiến trúc mới chỉ vì portal muốn có trạng thái thống nhất.

### 3.1. IDP không phải “một CI mới với giao diện đẹp hơn”

IDP cung cấp **developer-facing contract** như “build component tại commit này bằng profile đã phê duyệt”, còn engine có thể thực hiện các bước kiểm thử và packaging bằng hệ thống đã được đội vận hành tin cậy. Lợi ích của IDP là giảm quyết định lặp lại, hiển thị entitlement/capability, tiêu chuẩn hóa trải nghiệm và hỗ trợ, không nhất thiết là chạy lệnh <code>go test</code> hay <code>docker build</code> trong một bộ runner riêng.

### 3.2. Trách nhiệm chỉ có một nơi chính, dù nhiều nơi có dữ liệu

IDP có thể lưu bản sao projection của build status để hiển thị. Nhưng **CI platform** vẫn là nơi có thẩm quyền với kết quả của job mà nó đã chạy. CD controller là nguồn xác nhận deployment đã được reconcile. Registry là nguồn xác nhận artifact bytes và digest. **Projection trong catalog không được giả vờ là nguồn quan sát mới nhất** nếu chưa được đối soát.

## 4. Khảo sát hệ thống hiện có trước khi thiết kế tích hợp

Không nên bắt đầu bằng câu hỏi “IDP cần loại CI nào?” trước khi biết tổ chức đã có gì.

### 4.1. Bảng inventory tối thiểu

| Câu hỏi khảo sát | Thông tin cần ghi | Vì sao quan trọng |
| --- | --- | --- |
| CI/CD engine nào đang dùng? | Loại engine, API, phiên bản, owner | Khả năng tích hợp và support |
| Pipeline nằm ở đâu? | Repository, central templates, job definitions | Nguồn chân lý của workflow |
| Trigger là gì? | PR, push, tag, webhook, schedule, manual | Tránh trigger trùng |
| Identity của người/job? | SSO, CI service principal, workload identity | Tránh impersonation và credential rộng |
| Runner được vận hành ra sao? | Shared/dedicated, capacity, network, isolation | Không tạo runner cạnh tranh |
| Artifact publish tới đâu? | Registry, package store, naming, retention | Giữ một kho và một identifier |
| Tests và security gates? | Required suites, policy owners, exceptions | Không làm yếu baseline khi đưa qua IDP |
| Ai có quyền approve? | CODEOWNERS, release manager, environment admins | Không tạo approval song song |
| Deployment diễn ra ở đâu? | CI job trực tiếp, CD controller, GitOps repository | Tránh hai writers vào runtime |
| Rollback do ai làm? | Pipeline, GitOps revert, release manager | Tránh đảo chiều lẫn nhau |
| Status truy vấn bằng cách nào? | API, webhook, logs, history | Cơ chế đồng bộ và reconciliation |
| Quota và cost? | Concurrent jobs, build minutes, infra usage | Đánh giá capacity và fairness |
| Những điểm đau hiện tại? | Chờ lâu, cấu hình sai, thiếu docs, khó tìm logs | Đặt mục tiêu sản phẩm đúng |

### 4.2. Phân biệt vấn đề trải nghiệm với thiếu năng lực thực thi

Nếu developer phải đăng nhập ba công cụ để tìm artifact và deployment, nhưng CI/CD chạy ổn định, vấn đề có thể là **discovery, quyền và liên kết trạng thái**; chưa cần bộ runner mới. Nếu tổ chức chưa có build profile đáng tin, cần bổ sung **reusable workflow** trong CI hiện hữu trước khi xét tạo engine khác.

Một khoảng trống thực sự có thể là không có sandbox build an toàn, không có cơ chế xác thực artifact hoặc CI engine không hỗ trợ workload cần thiết. Khi đó bổ sung một backend mới có thể hợp lý, nhưng vẫn phải có **hợp đồng duy nhất qua IDP** và trách nhiệm thực thi rõ.

## 5. Quy tắc quyết định: tránh “hai hệ thống cùng điều khiển”

Một thao tác quan trọng cần có **single writer/authority** theo phạm vi.

| Nghiệp vụ | Nguồn có thẩm quyền khuyến nghị |
| --- | --- |
| Source commit được build | Repository/source provider |
| Pipeline execution và step status | CI engine đã nhận job |
| Test result gốc | Test runner/CI job output được xác minh |
| Artifact bytes và digest | Artifact registry |
| Quyết định release eligibility | Release policy/approval authority |
| Desired deployment version | GitOps repository hoặc deployment API — chọn một theo environment |
| Observed deployment revision | CD controller/runtime |
| Service/component ownership | Service catalog + directory/workflow có thẩm quyền |
| Quyền yêu cầu hành động self-service | IDP API và organizational policy |

**Một nguồn có thẩm quyền không có nghĩa chỉ một nơi được hiển thị dữ liệu**. Portal vẫn có thể hiển thị build, artifact, release, deployment, nhưng đó là projection có nguồn và thời điểm đồng bộ.

### 5.1. Hai nơi cùng ghi vào cùng environment là nguy hiểm

Ví dụ GitOps controller quản lý Deployment <code>booking-api</code>. Nếu IDP gọi Kubernetes API trực tiếp để đổi image, GitOps sẽ phát hiện drift và có thể đổi lại image theo desired manifest. Developer thấy deployment “thành công rồi tự biến mất”.

Quy tắc:

- Nếu environment do **GitOps** quản lý, IDP tạo đề xuất/commit/PR tới desired source và theo dõi reconcile; không ghi trực tiếp runtime cho cùng field.
- Nếu deployment do **CI pipeline** quản lý, IDP gọi workflow đó và đọc trạng thái; không mở đường song song cập nhật production ngoài policy.
- Nếu thực sự chuyển authority từ hệ này sang hệ khác, cần **mốc cutover, ngừng writer cũ, kiểm chứng trạng thái mới**, không chỉ bật nút Deploy mới.

### 5.2. Build cũng có thể bị trùng

Một push đã tự kích hoạt CI. Nếu portal nghe webhook push rồi đồng thời tạo thêm build run mới cho cùng commit, có thể build hai lần, chiếm runner và publish cùng tag. Phải xác định **trigger ownership**: portal có thể chỉ **theo dõi build được CI tự khởi chạy**, hoặc chủ động trigger cho những hành động manual đã quy định.

## 6. Các mẫu tích hợp CI/CD thường gặp

| Mẫu | Cơ chế | Phù hợp khi | Điều cần lưu ý |
| --- | --- | --- | --- |
| **Invoke native pipeline API** | IDP gọi job/workflow hiện hữu với tham số có kiểm soát | CI hỗ trợ trigger và query run | Authz, idempotency, parameter injection |
| **Reusable pipeline template** | Repo gọi workflow/library trung tâm có version | Nhiều repo, muốn golden path chuẩn | Versioning, khả năng tùy biến và migrations |
| **Event/webhook federation** | CI thông báo trạng thái, IDP tạo projection | CI đã tự kích hoạt theo SCM event | Signature, duplicate/out-of-order, missing events |
| **Polling/query adapter** | IDP đọc state từ CI API | Không có webhook đáng tin | Rate limit, freshness, pagination |
| **GitOps change request** | IDP cập nhật desired manifest/PR | CD pull-based đã là authority | Commit/PR authz, merge protection, reconcile status |
| **Plugin/provider adapter** | Nhiều engine được ánh xạ vào contract chung | Tổ chức có nhiều CI/CD backend | Không giả tương đương ở tính năng thiếu |
| **Read-only deep link** | IDP hiển thị pipeline và link điều tra | Giai đoạn tích hợp ban đầu, rủi ro thấp | UX chưa liền mạch nhưng không phá quyền |
| **Delegated approval** | IDP tạo request, quyền duyệt vẫn theo hệ thống chính | Existing release control đã ổn định | Một quyết định cuối, audit liên kết |

Có thể kết hợp nhiều mẫu: IDP **gọi** CI API, **nhận webhook** và **poll khi webhook mất**, sau đó gửi deployment intent qua **GitOps PR**. Điều quan trọng là tránh hai executor cho **cùng một loại hành động trên cùng resource**.

### 6.1. Khi nào không cần gọi API CI từ IDP?

Nếu build tự chạy từ commit trên protected branch, portal có thể chỉ gắn <code>serviceRef</code> với repository và đọc run mới nhất theo commit. Điều này có thể là tích hợp đủ tốt cho giai đoạn đầu và tránh nhân đôi trigger.

### 6.2. Khi nào cần một adapter nhiều engine?

Nếu team A dùng một CI engine, team B dùng engine khác, IDP có thể cung cấp cùng thao tác <code>RequestBuild</code> nhưng định tuyến tới backend được công bố trong service catalog. Cần **capability negotiation** để biết backend nào hỗ trợ manual trigger, cancellation, test reports, provenance hoặc environment approvals. Không “giả” engine B hỗ trợ một khả năng chỉ engine A có.

## 7. Định nghĩa delivery product contract thay vì phụ thuộc YAML của vendor

Một hợp đồng IDP nên mô tả **ý định và kết quả**, không sao chép API chi tiết của engine vào public schema.

### 7.1. BuildIntent tham khảo

~~~yaml
# Schema minh hoa; khong phai custom resource cua CI vendor
apiVersion: idp.example/v1
kind: BuildIntent
metadata:
  name: booking-api-protected-build
  tenant: org-rental
spec:
  componentRef: component:org-rental/booking-api
  source:
    repositoryRef: repository:org-rental/booking-api
    commit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  buildProfileRef: build-profile:go-http-v3
  qualityProfileRef: quality-profile:release-verified
  artifact:
    type: oci-image
  releasePurpose: staging-candidate
~~~

Developer chọn component, source revision và profile đã được hỗ trợ; không bắt chọn CI project ID, runner ID, cluster admin token hay raw vendor job YAML.

### 7.2. Lớp adapter ánh xạ intent sang workflow hiện hữu

~~~text
IDP BuildIntent:
  componentRef = booking-api
  sourceCommit = 2e7...
  buildProfile = go-http-v3

Catalog lookup:
  component -> trusted repository
  buildProfile -> approved workflow version
  environment -> policy & entitlement

CI provider adapter:
  native pipeline reference = project/workflow đã đăng ký
  input commit = commit đã xác minh
  profile version = pinned trusted parameter
  correlation = IDP operation ID

CI thực thi:
  source checkout -> tests -> build -> evidence -> publish
~~~

Không nhận một field kiểu <code>arbitraryShellCommand</code> từ portal rồi chuyển vào CI executor với quyền publish production. Nếu cần tính năng nâng cao, công bố các input được phép, kiểu dữ liệu và quyền.

### 7.3. Sản phẩm không bị khóa vào engine

Hợp đồng có thể gồm:

- <code>BuildIntent</code>: build một component từ revision đã xác định.
- <code>BuildRun</code>: identity, phase, timestamps và evidence.
- <code>ArtifactRecord</code>: digest, source, builder và refs.
- <code>ReleaseRequest</code>: quyết định eligibility/promotion.
- <code>DeploymentIntent</code>: environment, digest, rollout profile.
- <code>DeploymentStatus</code>: observed revision, readiness và conditions.

Không nhất thiết IDP phải lưu/điều khiển tất cả những đối tượng này. Nó có thể cung cấp projection từ những hệ thống có thẩm quyền và chỉ lưu correlation/metadata cần thiết.

## 8. Service catalog là lớp liên kết, không phải source of truth cho mọi thứ

Mối quan hệ quan trọng:

~~~mermaid
erDiagram
    TEAM ||--o{ SERVICE : owns
    SERVICE ||--o{ COMPONENT : contains
    COMPONENT ||--o{ REPOSITORY : sourced_from
    COMPONENT ||--o{ PIPELINE_BINDING : built_by
    PIPELINE_BINDING ||--o{ BUILD_RUN : triggers_or_observes
    BUILD_RUN ||--o{ ARTIFACT : produces
    ARTIFACT ||--o{ RELEASE_RECORD : promoted_by
    RELEASE_RECORD ||--o{ DEPLOYMENT : requested_for
    ENVIRONMENT ||--o{ DEPLOYMENT : hosts
~~~

### 8.1. Pipeline binding và owner

Một catalog record ví dụ:

~~~yaml
apiVersion: idp.example/v1
kind: PipelineBinding
metadata:
  id: pipeline-binding-booking-api
spec:
  componentRef: component:org-rental/booking-api
  repositoryRef: repository:org-rental/booking-api
  executionBackendRef: ci-backend:org-rental/enterprise-ci
  workflowRef: ci-workflow:org-rental/standard-go-service-v3
  triggerMode: native-scm-trigger
  ownerTeamRef: team:org-rental/team-rentals
  supportTeamRef: team:org-rental/team-platform-delivery
status:
  phase: Active
  lastVerifiedAt: "2026-12-01T08:00:00Z"
~~~

Đây là metadata định tuyến và ownership, **không** phải cơ chế để IDP tự sửa pipeline của người khác mà không có quyền.

### 8.2. Tách “component owner” và “CI operator”

Team rentals chịu trách nhiệm mã nguồn, test ứng dụng và quyết định release trong quyền. Team platform delivery duy trì reusable workflow và adapter; đội quản trị CI vận hành runners, capacity và credentials. Khi build fail do compile, portal hướng team rentals; khi runner unavailable, hướng platform CI operator. **Một nút Build không xóa trách nhiệm của từng đội**.

### 8.3. Reconciliation catalog ↔ CI inventory

Pipeline có thể đổi tên, chuyển project hoặc bị xóa ngoài IDP. Adapter nên phát hiện mapping không còn hợp lệ và báo <code>PipelineBindingDegraded</code>, không chỉ trả lỗi 404 vô danh khi developer nhấn Build. Ngược lại, pipeline có thể còn chạy nhưng component đã retired; policy cần quyết định ngừng trigger và bảo toàn lịch sử/artifact.

## 9. API tự phục vụ có ranh giới rõ

Một request build nên được API nhận theo quyền, rồi **ủy quyền thực thi** cho CI hiện hữu.

~~~http
POST /api/v1/build-requests HTTP/1.1
Content-Type: application/json
Authorization: Bearer <access-token>
Idempotency-Key: booking-api-2e7-profile-v3

{
  "componentRef": "component:org-rental/booking-api",
  "sourceCommit": "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc",
  "buildProfileRef": "build-profile:go-http-v3"
}
~~~

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /api/v1/operations/op-build-381

{
  "operationId": "op-build-381",
  "phase": "Dispatching",
  "componentRef": "component:org-rental/booking-api",
  "links": {
    "operation": "/api/v1/operations/op-build-381"
  }
}
~~~

**202 Accepted** chỉ xác nhận IDP đã chấp nhận yêu cầu; CI có thể chưa tạo run vì adapter vẫn đang dispatch.

### 9.1. Tối thiểu một idempotency boundary

1. Client gửi idempotency key cho một ý định.
2. IDP lưu operation cùng request fingerprint sau validation.
3. IDP gọi CI native API với correlation token khi provider hỗ trợ.
4. Nếu CI trả run ID, IDP liên kết <code>operationId</code> ↔ <code>nativeRunId</code>.
5. Nếu HTTP timeout, IDP **tra cứu run theo correlation/source** hoặc dùng trạng thái <code>DispatchUnknown</code> trước khi gọi lại.
6. Retry cùng key/payload trả operation cũ; cùng key/payload khác nhận conflict.

Không phải mọi CI provider có cơ chế dispatch idempotent. Nếu thiếu, adapter phải thiết kế cách giảm duplicate/đối soát và công bố giới hạn; **không hứa exactly-once execution** chỉ bằng một header.

### 9.2. Hai định danh không nên gộp

| Định danh | Ý nghĩa |
| --- | --- |
| <code>requestId</code> | Một lần HTTP/API attempt để truy vết |
| <code>operationId</code> | Một yêu cầu self-service của IDP |
| <code>nativeRunId</code> | Một job/workflow thực thi trong CI engine |
| <code>buildRunId</code> | Bản ghi build logic của platform, liên kết native run |
| <code>artifactId</code> | Đối tượng catalog cho đầu ra build |
| <code>artifactDigest</code> | Định danh content artifact trong registry |
| <code>deploymentId</code> | Một deployment/rollout trong CD controller |
| <code>environmentRef</code> | Environment logic, không đồng nhất namespace/cluster |

Một operation IDP có thể kích hoạt một native pipeline gồm nhiều jobs, hoặc một pipeline có một lần retry. Cần nêu cardinality và mapping rõ để hỗ trợ debug.

## 10. Trạng thái thống nhất mà không bóp méo trạng thái gốc

Một portal cần ngôn ngữ nhất quán cho developer. Nhưng CI engine có thể dùng trạng thái như scheduled, pending, running, failed, canceled; CD engine có thể dùng progressing, suspended, healthy, degraded. **Mapping phải giữ ngữ nghĩa quan trọng**, không dồn mọi thứ vào <code>success: boolean</code>.

### 10.1. Operation phase tham khảo

| IDP phase | Ý nghĩa | Dữ liệu cần giữ |
| --- | --- | --- |
| **Accepted** | Yêu cầu đã hợp lệ và được ghi | Operation ID, requested target |
| **Dispatching** | Đang chuyển yêu cầu tới CI/CD | Adapter status, correlation ID |
| **Queued** | Backend xác nhận đã nhận, chờ runner | Native run ID, queue time |
| **Running** | Pipeline đang thực thi | Current stage, native link |
| **Verifying** | Đang tổng hợp test/artifact/evidence | Conditions và target digest |
| **Succeeded** | Hoàn thành đúng tiêu chí operation | Result/evidence refs |
| **Failed** | Terminal failure | Stage, reason, diagnostic |
| **Cancelled** | Đã xác nhận hủy | Who/when, native outcome |
| **Blocked** | Không thể tiếp tục do policy/approval/capability | Next actions, may be terminal or waiting theo contract |
| **Unknown** | Không xác minh được trạng thái backend | Last observed, retry/reconcile |

<code>Blocked</code> có thể được thiết kế terminal hoặc non-terminal; phải định nghĩa rõ, tránh để CLI chờ vô hạn. CI run Succeeded không đồng nghĩa production Ready; build, release và deployment có **đời sống riêng**.

### 10.2. Ví dụ response có cả trạng thái gốc

~~~json
{
  "operationId": "op-build-381",
  "phase": "Running",
  "source": {
    "providerRef": "ci-backend:org-rental/enterprise-ci",
    "nativeRunId": "run-8742",
    "nativePhase": "running",
    "nativeUrlRef": "ci-run-link:run-8742"
  },
  "progress": {
    "stage": "integration-tests",
    "stageStatus": "Running"
  },
  "observedAt": "2026-12-01T08:10:00Z",
  "desiredComponentRef": "component:org-rental/booking-api",
  "artifactRef": null,
  "error": null
}
~~~

Có thể hiển thị native URL trực tiếp khi nằm trong danh sách domain tin cậy và người dùng có quyền, nhưng không chấp nhận arbitrary URL từ webhook để chuyển hướng tự động.

### 10.3. Tránh false green

- CI build pass **không chứng minh** release policy pass.
- Publish image pass **không chứng minh** deployment thành công.
- CD reconcile pass **không chứng minh** ứng dụng đang đạt business SLO.
- Runtime <code>Ready</code> hiện tại **không chứng minh** observed đúng với desired revision mới nếu GitOps chưa hội tụ.

Mỗi giai đoạn cần conditions và source/time, không chuyển <code>CI job succeeded</code> thành <code>Production ready</code> một cách tự động.

## 11. Nhận sự kiện từ hệ thống hiện có một cách an toàn

Webhook có thể giúp portal cập nhật gần thời gian thực nhưng **không phải nguồn duy nhất có thể tin tuyệt đối**.

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP API
    participant CI as CI hiện hữu
    participant HOOK as Webhook adapter
    participant STORE as Operation store
    Dev->>IDP: Request build + idempotency key
    IDP->>STORE: Lưu operation
    IDP->>CI: Dispatch native workflow
    CI-->>IDP: Native run ID
    IDP->>STORE: Liên kết nativeRunId
    CI-->>HOOK: Job started event
    HOOK->>STORE: Validate + update state
    CI-->>HOOK: Job completed event
    HOOK->>STORE: Ghi kết quả + evidence refs
    Dev->>IDP: GET operation
    IDP-->>Dev: State + provenance + diagnostics
~~~

### 11.1. Bảo vệ webhook

1. Xác thực sender bằng signature/mTLS hoặc phương thức do provider hỗ trợ.
2. Kiểm tra timestamp/replay protection trong khả năng của giao thức.
3. Không tin các trường <code>tenant</code>, <code>componentRef</code> do event khai mà không đối chiếu mapping nội bộ.
4. Có idempotent event handling bằng event ID hoặc khóa thích hợp.
5. Lọc các loại event, project và workflow được phép.
6. Không để event tự mang arbitrary execution command hoặc URL dẫn tới SSRF.
7. Bảo vệ payload nhạy cảm, logs và audit theo quyền.
8. Giới hạn rate và kích thước event; xử lý hàng đợi an toàn.

### 11.2. Duplicate, out-of-order và missed event

Một sự kiện <code>completed</code> có thể tới trước <code>started</code> do network/retry. Không được chuyển <code>Succeeded</code> ngược về <code>Running</code> chỉ vì một started event đến trễ.

Cần:

- Trạng thái monotonic cho một native run terminal, hoặc state transition guard tương đương.
- So thời điểm/sequence theo **nguồn đáng tin** nếu provider cung cấp.
- Định kỳ đối soát với CI API thay vì phụ thuộc webhook 100%.
- Ghi <code>lastObservedAt</code> và giữ trạng thái <code>Unknown/Stale</code> khi nguồn không truy cập được.
- Chấp nhận event at-least-once và bảo vệ duplicate.

### 11.3. Khi event không chứa đủ chi tiết

Webhook “workflow completed” có thể chỉ chứa kết quả tổng. Adapter nên truy CI API để lấy step statuses, test evidence/artifact refs, sau đó xác minh registry digest. Không tự suy ra artifact đã đủ điều kiện release từ một status tổng.

## 12. Adapter của IDP phải mỏng nhưng có trách nhiệm

**Thin adapter** không đồng nghĩa proxy mọi API của vendor. Nó thực thi một hợp đồng hẹp có ý nghĩa cho IDP và chịu trách nhiệm map identity/inputs/outputs.

### 12.1. Interface khái niệm

~~~typescript
// Pseudocode độc lập vendor; chưa phải mã production
type BuildIntent = {
  componentRef: string;
  sourceCommit: string;
  buildProfileRef: string;
  operationId: string;
};

type NativeExecution = {
  providerRef: string;
  nativeRunId: string;
  nativeUrlRef?: string;
};

type ObservedRun = {
  nativeRunId: string;
  phase: "Queued" | "Running" | "Succeeded" | "Failed" | "Cancelled" | "Unknown";
  observedAt: string;
  resultRefs: string[];
  reasonCode?: string;
};

interface CiExecutionAdapter {
  discoverCapabilities(componentRef: string): Promise<string[]>;
  dispatchBuild(intent: BuildIntent): Promise<NativeExecution>;
  observeRun(run: NativeExecution): Promise<ObservedRun>;
  requestCancellation(run: NativeExecution): Promise<void>;
}
~~~

Đây là interface minh họa. Một backend có thể **không hỗ trợ** cancellation, report retrieval hoặc manual triggers. Khi đó capability API phải nói rõ, và IDP từ chối hành động không được hỗ trợ thay vì báo thành công giả.

### 12.2. Pseudocode điều phối có đối soát

~~~typescript
async function requestBuild(intent: BuildIntent): Promise<string> {
  const request = await admission.validateBuildIntent(intent);
  const operation = await operations.createOrReuse(
    request.idempotencyScope,
    request.fingerprint
  );

  if (operation.nativeRunId) return operation.id;

  const binding = await catalog.resolvePipelineBinding(request.componentRef);
  const adapter = adapters.forProvider(binding.executionBackendRef);

  const prior = await adapter.findRunByCorrelation?.(operation.id);
  if (prior) {
    await operations.attachNativeRun(operation.id, prior);
    return operation.id;
  }

  // Chỉ dispatch khi không tìm thấy run; vẫn phải xử lý timeout/unknown
  const dispatched = await adapter.dispatchBuild({
    ...request,
    operationId: operation.id
  });
  await operations.attachNativeRun(operation.id, dispatched);
  return operation.id;
}
~~~

**Cảnh báo:** mã trên chưa giải quyết hoàn toàn race, timeout và khả năng provider không hỗ trợ correlation lookup. Production cần transaction/outbox, locking, retry policy và xử lý tình huống **dispatch thành công nhưng lưu nativeRunId thất bại**. Trường hợp chưa biết phải để <code>DispatchUnknown</code> hoặc cơ chế đối soát tương đương, không gọi dispatch lại vô điều kiện.

### 12.3. Không tạo abstraction quá rộng

Nếu API IDP cung cấp 150 field tương ứng mọi tính năng của 5 CI engine, developer vẫn phải hiểu vendor internals. Hãy bắt đầu từ **năng lực chung có ích**: build từ commit, test, publish immutable artifact, release eligibility và deployment status. Khả năng chuyên biệt có thể dùng extension/capability được định nghĩa rõ, chứ không mở một trường raw YAML tùy ý.

## 13. Identity, authorization và credentials

IDP là **một cổng vào quyền lực**: người gọi có thể kích hoạt CI chạy mã, tải dependency, publish artifact và có thể deploy. Vì thế tích hợp phải có ranh giới trust chặt.

### 13.1. Ba identity khác nhau

| Identity | Mục đích | Cần kiểm tra |
| --- | --- | --- |
| **Human/automation caller** | Ai yêu cầu hành động qua IDP | SSO/service identity, team và quyền với component |
| **IDP-to-CI integration identity** | Ai gọi API CI để dispatch/query | Scope tối thiểu, project/workflow cụ thể, audit |
| **CI job workload identity** | Job đọc source, publish image hoặc ký artifact | Phân quyền theo stage và trust level |

Không để mọi job chạy bằng integration token của IDP. Token gọi pipeline chỉ nên có quyền **kích hoạt và quan sát trong phạm vi được cho phép**, không mặc định là admin registry hoặc production deploy.

### 13.2. Identity propagation và audit

Một audit record nên ghi:

~~~json
{
  "operationId": "op-build-381",
  "requestedBy": "principal:org-rental/developer-17",
  "onBehalfOfTeam": "team:org-rental/team-rentals",
  "componentRef": "component:org-rental/booking-api",
  "action": "Build",
  "policyDecision": "Allowed",
  "delegatedTo": "ci-backend:org-rental/enterprise-ci",
  "nativeRunId": "run-8742",
  "requestedAt": "2026-12-01T08:00:00Z"
}
~~~

Một CI run do service account của IDP trigger vẫn phải truy vết được **caller gốc** để điều tra. Không giả mạo user token hoặc bypass provider audit chỉ để “hiện tên người dùng”; hãy dùng correlation và delegated context có xác thực.

### 13.3. PR không đáng tin và build protected branch

- Untrusted PR không được dùng production secrets, signing key hoặc quyền publish vào trusted release registry.
- Pipeline cần tách trust level giữa verification và trusted release.
- Không cho caller đổi <code>workflowRef</code> sang workflow tùy ý có quyền cao.
- Các native approval và branch protection vẫn được thực thi.
- Có thể dùng short-lived workload credentials khi hạ tầng hỗ trợ; kiểm tra issuer, audience và scope.
- Bảo vệ cache/artifact uploads để untrusted job không làm nhiễm độc trusted build.

### 13.4. Đừng dùng proxy CI như “confused deputy”

Nếu IDP nhận một <code>projectId</code> hoặc <code>pipelineUrl</code> từ user rồi gọi CI bằng token mạnh, user có thể điều khiển IDP thực hiện hành động ngoài quyền của họ. Mapping project/workflow phải đến từ **catalog binding đã được kiểm chứng**, đối chiếu caller component/tenant/action. Bất kỳ override nào cần policy và audit.

## 14. Giữ các native security và quality gate đang có

Một tổ chức có thể đã dùng protected branch, required checks, code owner review, environment approval và runner isolation. IDP không nên đi vòng chúng bằng cách kích hoạt một luồng khác không có các gate đó.

### 14.1. Quy tắc tích hợp guardrail

1. Xác định gate hiện được **enforce ở đâu**: source provider, CI, registry, CD, environment.
2. Nếu IDP thêm pre-check, xem đó là **hướng dẫn sớm**, không thay thế enforcement ở backend.
3. Khi dùng native workflow, giữ protected source, approved templates và quyền runner.
4. Khi promotion, kiểm tra evidence/artifact digest theo release policy.
5. Nếu cần approval, bảo đảm **một quyết định có thẩm quyền** thay vì hai bộ approve không đồng bộ.
6. Nếu policy đổi giữa lúc IDP Accepted và CI dispatch/deploy, kiểm tra lại tại bước nguy cơ cao.
7. Lưu audit/correlation để hiểu tại sao một gate chặn.

### 14.2. Một policy cần nhiều điểm cưỡng chế

Ví dụ “chỉ artifact từ protected branch, trusted builder và signature hợp lệ được vào production” có thể cần:

- Source/CI: xác minh protected branch và trusted build identity.
- Registry: giữ artifact bất biến với digest.
- Release service: kiểm tra provenance, SBOM và policy.
- CD/admission: kiểm tra artifact digest/attestation khi deploy.

IDP hiển thị rule và next actions, nhưng không nên **thay thế** tất cả bằng một checkbox <code>securityPassed</code> tự khai.

### 14.3. Native approvals hay IDP approvals?

Nếu CI/CD hiện hữu đã có một **release approval authority** đáng tin, IDP có thể tạo approval request hoặc deep-link tới đó và quan sát kết quả. Nếu IDP muốn trở thành nơi phê duyệt mới, cần **chuyển quyền một cách chính thức**, tránh tình huống một nơi duyệt, nơi khác từ chối hoặc cả hai đều cho bypass.

## 15. Artifact, test evidence và provenance đi qua adapter

Một pipeline CI có thể tạo container image, test reports, SBOM và provenance. IDP cần liên kết chúng với **đúng source/build/artifact**, không chạy lại toàn bộ pipeline để “có dữ liệu của mình”.

### 15.1. ArtifactRecord

~~~yaml
apiVersion: idp.example/v1
kind: ArtifactRecord
metadata:
  id: artifact-booking-api-381
spec:
  componentRef: component:org-rental/booking-api
  sourceCommit: "2e7b4a8d9350b61e627d0f81b34cfa8d1a24e3cc"
  buildRunRef: build-run:org-rental/build-381
  profileRef: build-profile:go-http-v3
  artifact:
    registryRef: registry:org-rental/internal
    repository: services/booking-api
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  evidence:
    testReportRefs:
      - test-report:org-rental/build-381
    sbomRef: sbom:org-rental/build-381
    provenanceRef: provenance:org-rental/build-381
    signatureRef: signature:org-rental/build-381
status:
  phase: Published
  verifiedAt: "2026-12-01T08:30:00Z"
~~~

Với artifact image, digest trỏ nội dung, nhưng **digest tự thân không chứng minh** builder đáng tin hoặc tests pass. Platform phải xác minh registry object, provenance, signing identity và policy theo phạm vi đã công bố.

### 15.2. Build once, promote same artifact

~~~mermaid
flowchart LR
    COMMIT["Source commit"] --> CI["CI hiện hữu: build/test/package"]
    CI --> IMAGE["Immutable artifact digest D"]
    IMAGE --> STAGE["Staging: deploy D"]
    STAGE --> CHECK["Staging verification"]
    CHECK --> RELEASE["Release gate: allow D"]
    RELEASE --> PROD["Production: deploy D"]
~~~

IDP không nên yêu cầu CI build lại image khi chuyển staging → production nếu hợp đồng của product là **build once, deploy many**. Runtime config, secrets và binding của môi trường được gắn ở bước deployment, không bake production credentials vào artifact.

### 15.3. Không giả rằng mọi engine cung cấp evidence giống nhau

Một backend có test reports dạng JUnit, backend khác chỉ có log; một workflow có provenance, workflow khác chưa có. Adapter cần nêu **capability và evidence quality**. Nếu production policy yêu cầu provenance nhưng backend không hỗ trợ, phải chặn promotion hoặc dùng phương án nâng cấp quy trình đã được phê duyệt; không tự gán <code>ProvenanceVerified=True</code> chỉ vì pipeline xanh.

## 16. Tích hợp CD hiện hữu và GitOps

Sau khi đã có artifact, hệ thống cần quyết định **ai làm cho environment chạy digest đó**.

### 16.1. Mẫu CI-driven deployment

CI workflow nhận release request, kiểm tra gate và gọi deployment subsystem hiện hữu. IDP chỉ trigger/observe workflow đó. Trong trường hợp này, không tạo thêm một deployment agent IDP có quyền ghi vào cùng resource.

### 16.2. Mẫu GitOps pull-based

Nếu desired deployment nằm trong Git và CD controller đối soát từ repository:

~~~mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP Release API
    participant REG as Artifact Registry
    participant GIT as GitOps Repository
    participant CD as CD Reconciler
    participant RUN as Runtime
    Dev->>IDP: Promote artifact digest D to staging
    IDP->>REG: Verify D + evidence
    IDP->>GIT: Create change/PR for desired digest D
    GIT-->>IDP: Change ID / approval status
    GIT->>CD: Desired revision after merge
    CD->>RUN: Reconcile image D
    RUN-->>CD: Observed digest + health
    CD-->>IDP: Deployment status/event
    IDP-->>Dev: Result + observed revision
~~~

Ở đây **GitOps repository** là desired source of truth, còn CD controller là nguồn trạng thái apply. IDP có thể tự động tạo PR hoặc update theo quyền, nhưng **không được bypass branch protection** hay ghi trực tiếp Kubernetes để nhanh hơn.

### 16.3. Định danh môi trường không nên là cluster nội bộ

Developer chọn <code>environment:org-rental/staging</code>; IDP tra deployment target đã được phê duyệt. Không buộc developer nhập cluster name, namespace, service account hoặc kubeconfig. Mapping có thể thay khi platform nâng cấp mà hợp đồng môi trường vẫn giữ nguyên.

### 16.4. Một release có thể chờ hai kết quả

1. **Admission/approval:** artifact được phép deploy tới environment.
2. **Observed rollout:** target đã chạy digest và đáp ứng readiness contract.

Không gộp chúng. <code>ReleaseEligible</code> không có nghĩa <code>DeploymentReady</code>.

## 17. Hợp đồng DeploymentIntent cho hành trình thống nhất

~~~yaml
apiVersion: idp.example/v1
kind: DeploymentIntent
metadata:
  name: booking-api-staging
spec:
  componentRef: component:org-rental/booking-api
  environmentRef: environment:org-rental/staging
  artifact:
    digest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
    registryRef: registry:org-rental/internal
  rolloutProfileRef: rollout-profile:standard-http
  configurationRef: config:org-rental/booking-staging
  requestedByTeamRef: team:org-rental/team-rentals
~~~

Đây là **ý định**. Tùy product, IDP có thể chọn:

- Gửi request tới deployment workflow hiện hữu.
- Tạo một change ở GitOps repository.
- Gọi CD API có quyền cụ thể.
- Chỉ cung cấp deep link đến flow hiện hữu trong giai đoạn đầu.

Không bao giờ cho caller gửi <code>observed.phase=Ready</code> trong request.

### 17.1. Trạng thái cần tách

| Đối tượng | Trạng thái thường thấy |
| --- | --- |
| Deployment request | Accepted, WaitingForApproval, Dispatched, Failed |
| GitOps change | Open, Approved, Merged, Rejected |
| CD synchronization | Progressing, Synced, OutOfSync, Unknown |
| Runtime rollout | Ready, Degraded, Failed, Unknown |
| Service lifecycle | Active, Deprecated, Retired |

Nếu GitOps change đã merged nhưng CD không thể pull image, request change không phải thất bại cú pháp; **deployment chưa đạt** do runtime/admission problem. Portal phải liên kết đúng diagnostic.

### 17.2. Rollback đúng nơi có thẩm quyền

Với GitOps, rollback thường là thay desired revision về artifact đã biết và được policy cho phép, rồi để CD reconcile. Nếu CI-driven deployment, gọi native rollback/deployment workflow. Tránh chạy lệnh patch Kubernetes trực tiếp từ IDP khi GitOps vẫn đang quản lý field đó.

Rollback image không đồng nghĩa rollback dữ liệu hoặc database schema; migration cần kế hoạch compatibility riêng.

## 18. Quản lý trạng thái desired, effective và observed

Tích hợp CI/CD nhiều hệ thống thường có độ trễ. Để không hiển thị false green, IDP có thể lưu:

- **Requested/desired:** caller muốn build commit nào hoặc deploy digest nào.
- **Effective:** target được policy chấp thuận, workflow/profile và environment mapping đã resolve.
- **Observed:** CI run ID/status, artifact digest, GitOps revision và runtime state đã được hệ thống có thẩm quyền xác nhận.

### 18.1. Một trạng thái chưa hội tụ

~~~yaml
metadata:
  id: deployment-booking-staging-391
  generation: 3
spec:
  environmentRef: environment:org-rental/staging
  artifactDigest: "sha256:bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
effective:
  resolvedGeneration: 3
  executionMode: gitops
  desiredRevisionRef: git-revision:deployment-config-391
status:
  phase: Progressing
  observedGeneration: 2
  observedArtifactDigest: "sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
  conditions:
    - type: DesiredRevisionApplied
      status: "False"
      reason: ReconciliationPending
    - type: ExistingWorkloadServing
      status: "True"
      reason: PreviousRevisionHealthy
~~~

Ở đây workload cũ vẫn phục vụ tốt, nhưng **đích deployment generation 3 chưa được áp dụng**. Portal nên hiển thị “Đang cập nhật; hiện đang phục vụ bản cũ” thay vì “Đã deploy bản mới”.

### 18.2. Quan sát quá cũ

CD webhook có thể bị mất hoặc API backend unavailable. Nếu portal chỉ giữ trạng thái green của ngày hôm qua, người dùng có thể bị lừa. Cần trả <code>lastObservedAt</code>, source và condition <code>Unknown/Stale</code> theo ngưỡng phù hợp. Một source of truth vẫn có thể tạm không truy cập được; đừng tự suy trạng thái chắc chắn.

## 19. Approval, change management và quyền phát hành

Một mô hình phân quyền nên tách **quyền yêu cầu**, **quyền thực thi** và **quyền phê duyệt**.

| Hành động | Developer của service | IDP API | CI/CD/Release authority |
| --- | --- | --- | --- |
| Xem build logs thuộc quyền | Có | Liên kết/ủy quyền | Lưu kết quả gốc |
| Request build hợp lệ | Có | Kiểm tra quyền, dispatch | Chạy workflow |
| Sửa pipeline execution policy | Không mặc định | Không bằng user request | Platform/CI owner |
| Publish production artifact | Theo policy | Kiểm tra/điều phối | Trusted CI job/registry |
| Request production promotion | Theo role | Validate artifact và create request | Approval/gate được ủy quyền |
| Approve production change | Chỉ khi có thẩm quyền | Truy vết decision | Authority quy định trong policy |
| Patch production workload | Không mặc định | Không nếu GitOps quản lý | CD controller |
| Sửa shared runner secret | Không | Không | CI/platform operator |

### 19.1. Tránh “hai approval đều có vẻ hợp lệ”

Nếu native CD cần environment approval và IDP thêm approval riêng, có thể xảy ra: portal đã approved nhưng native pipeline blocked. Hoặc ngược lại, một approval qua native UI vô tình bỏ qua policy IDP. Cần chọn:

- **Native authority:** IDP tạo yêu cầu, hiển thị native approval và trạng thái.
- **Delegated authority:** IDP là nơi ra quyết định chính, chuyển kết quả có xác thực tới CD, nhưng vẫn không được bypass guardrail độc lập cần giữ.
- **Layered approval có mục đích khác nhau:** ví dụ security exception và business change approval, công bố rõ cả hai.

Không hiển thị một nút “Approved” như thể tất cả các chính sách đã được đáp ứng khi thực tế mới chỉ có một approval.

## 20. Vận hành tích hợp: retry, cancellation và recovery

Tích hợp hai control planes cần xử lý nhiều lỗi hơn một pipeline chạy riêng:

| Trục trặc | Nguyên nhân có thể | Hành động an toàn |
| --- | --- | --- |
| IDP không dispatch được | Authz, mapping, provider outage | Kiểm tra policy/adapter, retry có giới hạn |
| Dispatch timeout | CI có thể đã tạo run | Reconcile native run trước khi gửi lại |
| CI runner chờ lâu | Capacity/priority của runner | Theo dõi queue, quota và support route |
| CI run thất bại | Tests, dependency, build tool | Hiện stage và logs, không đổ lỗi cho IDP |
| Webhook không đến | Network/event delivery | Poll/query native run theo correlation |
| Webhook đến trễ | Reorder/duplicate | State transition guard, idempotent handling |
| CI job pass nhưng registry không có artifact | Publish/evidence lỗi | Không kết luận artifact Published |
| Artifact có digest nhưng chưa đủ policy | Signature/provenance/approval | Block release, hướng sửa |
| GitOps PR merged nhưng CD chưa sync | Reconcile delay/infra failure | Theo dõi desired/observed |
| CD báo Synced nhưng runtime Degraded | Health hoặc dependency | Runtime incident/rollback |
| IDP và CI status khác nhau | Projection stale/adapter mapping | Hiển thị source/time và đối soát |
| Không hủy được native job | Backend không hỗ trợ cancel hoặc đã terminal | Không báo Cancelled giả |
| Existing pipeline bị thay tên | Catalog binding stale | Phát hiện mapping drift, chuyển workflow có kiểm soát |

### 20.1. Retry nghĩa là thử lại điều gì?

Không phải mọi retry đều giống nhau:

- **Retry API read:** thường ít rủi ro, có backoff.
- **Retry CI dispatch:** nguy cơ duplicate, cần correlation/idempotency.
- **Retry failed test:** có thể hữu ích để xác minh flakiness, nhưng không xóa lần fail gốc.
- **Retry artifact publish:** cần kiểm tra digest và registry state trước.
- **Retry deployment:** có thể gây thay đổi runtime, cần kiểm tra desired revision và rollout state.
- **Retry destructive action:** có thể mất dữ liệu, cần policy và idempotency chuyên biệt.

Nếu backend thiếu khả năng tương ứng, adapter phải công bố hạn chế. Không tự biến tất cả thành nút **Retry** chung.

### 20.2. Cancellation không đồng nghĩa rollback

Hủy một CI job đang chạy có thể ngừng build, nhưng artifact có thể đã publish trước khi hủy; hủy deployment operation không tự đưa runtime về revision cũ. Trạng thái cancellation cần được backend xác nhận và kiểm tra hậu quả, không coi <code>requestCancellation</code> thành công là đã thu hồi mọi hiệu ứng.

### 20.3. Chuyển đổi authority khi backend lỗi dài hạn

Nếu hệ thống CI hiện hữu ngừng hoạt động, việc lập tức bật một runner IDP dự phòng với policy khác có thể làm tăng rủi ro supply chain. Disaster recovery phải có **định nghĩa writer mới, quyền, artifacts, policy equivalence và thời gian cutover**, được thử nghiệm trước. Failover không phải lý do bỏ guardrail.

## 21. Vận hành và phân chia trách nhiệm

| Chủ thể | Trách nhiệm cốt lõi |
| --- | --- |
| **Service owner** | Source, tests, build intent, ứng dụng và release decisions trong quyền |
| **IDP product owner** | Hợp đồng UX/API, catalog integration, golden paths và hỗ trợ |
| **CI operator** | Runner, workflow engine, capacity, credentials và native incidents |
| **Reusable workflow owner** | Build/test profile, template version và compatibility |
| **Artifact registry operator** | Availability, immutability, retention, mirror và access |
| **Security/release policy owner** | Provenance, signing trust, vulnerability/approval policy |
| **CD/GitOps operator** | Deployment controller, desired-state sync, runtime rollout |
| **Environment owner/on-call** | Sự cố runtime, SLO và phối hợp ứng cứu |

Một incident như “BuildRun Unknown” có thể do webhook IDP, CI API hoặc provider outage. Runbook nên có bước đối chiếu <code>operationId</code> với <code>nativeRunId</code>, CI URL, event history và lastObservedAt. Không để developer hỏi ba nhóm chỉ để biết job đang chạy hay chưa.

### 21.1. Hiển thị liên kết chẩn đoán đúng quyền

Portal có thể có một trang Delivery Journey:

~~~text
Component: booking-api
Source commit: 2e7...
Build (CI): run-8742 / Succeeded
Test report: test-report-381 / Passed
Artifact: digest D / Published
Release: Eligible for staging / production pending approval
Deployment staging: revision 391 / Ready
Deployment production: revision 387 / Ready (older digest)
~~~

Trang này tổng hợp trạng thái, nhưng vẫn cho link tới **CI native logs**, artifact registry và CD runtime khi người xem có quyền. Tránh proxy toàn bộ secrets/logs thô vào catalog.

## 22. Đường nâng cấp từ CI/CD hiện có sang golden path

Không cần “big bang migration”. Một chương trình tích hợp có thể triển khai theo giai đoạn.

### 22.1. Giai đoạn 0 — Inventory và ownership

- Chọn 2–3 service đại diện, bao gồm ít nhất một staging và một production flow.
- Ghi CI/CD engine, workflows, triggers, runner, artifact registry, approvals và CD authority.
- Khẳng định owner của từng hành động và nguồn trạng thái.
- Kiểm tra quyền API/webhook và giới hạn của backend.
- Phân loại shadow pipelines hoặc đường deploy trực tiếp ngoài chính sách.

**Đầu ra:** architecture/ownership map và danh sách xung đột cần xử lý trước khi cho portal trigger.

### 22.2. Giai đoạn 1 — Read-only federation

Portal hiển thị pipeline, recent runs, artifact digest, deployment status và support links từ hệ thống hiện hữu. Chưa tạo đường write mới.

Lợi ích: developer tìm được thông tin trong catalog, platform học cách map identity/status và thấy chỗ dữ liệu thiếu, mà không tác động execution.

### 22.3. Giai đoạn 2 — Reusable workflows trong CI hiện hữu

Đưa các logic build/test/publish chung vào versioned templates/libraries của engine hiện có. Service mới gọi workflow chuẩn; service cũ có đường migration. Xây test/evidence contract, artifact immutability và trust policy.

**Không** tạo một pipeline CI thứ hai trong IDP nếu chưa có lý do.

### 22.4. Giai đoạn 3 — IDP self-service trigger có kiểm soát

Bật <code>RequestBuild</code> hoặc <code>Promote</code> cho một nhóm pilot. Dùng idempotency, correlation, authz, native status và policy. Tránh đồng thời native SCM-trigger và IDP-trigger cho cùng một event trừ khi thực sự định nghĩa hai operation có mục tiêu khác nhau.

### 22.5. Giai đoạn 4 — Release và deployment integration

Nếu CD hiện hữu là GitOps, dùng PR/change vào desired repo và theo dõi rollout. Nếu CI-driven, gọi native release workflow đã được bảo vệ. Chỉ mở một đường write chính cho mỗi environment/resource.

### 22.6. Giai đoạn 5 — Mở rộng, đo lường và dọn đường cũ

- Theo dõi số service đã onboard và nhu cầu sử dụng.
- Ngừng các script/trigger trùng theo change plan.
- Bảo toàn lịch sử build/artifact/deploy để audit/rollback.
- Đo thời gian, lỗi, số lần phải chuyển công cụ và support tickets.
- Kiểm tra runbooks, quotas, native approvals và SLO.
- Không xóa hệ thống cũ khi còn service critical chưa migrate.

### 22.7. Điều kiện cutover

Một service/environment chỉ được xem đã chuyển sang golden path khi:

1. Owner và execution backend được xác định.
2. Trigger và write authority không bị nhân đôi.
3. CI tests/security gates vẫn có hiệu lực.
4. Artifact digest/evidence có thể truy vết.
5. Deployment observed đúng target.
6. Có rollback/incident route.
7. Người dùng có đường hỗ trợ khi tích hợp lỗi.

## 23. Ra quyết định tích hợp hay xây mới

Không phải mọi lần xây mới đều sai. Một hệ thống hiện hữu có thể không còn được hỗ trợ, quá thiếu an toàn, không đáp ứng multi-tenant isolation hoặc không thể cung cấp API/status cần thiết.

### 23.1. Khung quyết định

| Tiêu chí | Tích hợp hệ thống hiện hữu | Xây backend mới |
| --- | --- | --- |
| Chất lượng execution hiện tại | Đã ổn định, có owner và SLO | Không đáp ứng yêu cầu thiết yếu |
| CI/CD policy và audit | Có thể giữ nguyên | Cần thiết kế/kiểm chứng lại |
| Chi phí migration | Chủ yếu viết adapter/UX | Đào tạo, move pipelines, move secrets, operations |
| Khả năng mở rộng golden paths | Reusable workflow có thể đáp ứng | Có nhu cầu mà engine không hỗ trợ |
| Tình trạng lock-in | Adapter có thể che chi tiết backend | Tự xây có thể tạo lock-in nội bộ |
| Vận hành 24/7 | Đã có CI/CD on-call | Phải thành lập vận hành mới |
| Supply-chain controls | Có thể nâng cấp/giữ baseline | Cần triển khai lại toàn bộ |
| Đường rollback | Giữ execution path quen thuộc | Cutover có blast radius lớn |
| Developer experience | Cần hợp nhất discovery/UX | Có thể yêu cầu thay tooling trên diện rộng |

Không chọn “xây mới” chỉ vì IDP muốn có tất cả nút bấm dưới logo của mình. Chọn theo **khả năng của sản phẩm nội bộ**, mức an toàn và tổng chi phí sở hữu.

### 23.2. Khi có nhiều CI engine hợp lệ

Một tổ chức có thể tiếp tục dùng nhiều backend vì ngôn ngữ, môi trường hoặc lịch sử khác nhau. IDP công bố **build profiles và capabilities**, định tuyến theo component binding. Mục tiêu không nhất thiết hợp nhất tất cả runner thành một engine, mà là **một trải nghiệm và hợp đồng nhất quán**, cùng audit và policy trong phạm vi có thể bảo đảm.

## 24. Kiểm thử tích hợp: API, adapter, CI và CD

Để biết một connector thực sự an toàn, phải thử cả đường **thành công, thất bại, race và thiếu quyền**.

| Tình huống | Kết quả mong đợi |
| --- | --- |
| User đúng team gọi RequestBuild | Được dispatch tới native pipeline đã đăng ký |
| User thuộc team khác biết component ID | Không được trigger hoặc đọc logs vượt quyền |
| User gửi native workflow ID tùy ý | Server từ chối, không dùng integration token để thực thi |
| Push đã tự trigger CI, IDP chỉ observe | Không tự tạo duplicate build |
| Retry cùng idempotency key và payload | Trả cùng operation hoặc kết quả theo contract |
| Retry cùng key khác commit | Conflict, không dispatch mới |
| Timeout ngay sau dispatch | Đối soát native run trước khi gọi lại |
| Webhook completed tới trước running | Không chuyển terminal sang running |
| Webhook bị mất | Polling/reconciliation khôi phục trạng thái |
| Event giả mạo/không có signature hợp lệ | Từ chối, audit, không cập nhật status |
| CI run pass nhưng không có digest trong registry | Artifact chưa Published/Verified |
| Test report của commit khác | Không được dùng làm release evidence |
| Build từ untrusted PR | Không được quyền publish/sign protected release |
| Production approval chưa có | Release/Deployment request chờ hoặc Blocked |
| GitOps đang quản lý resource, IDP patch trực tiếp | Không cho tạo writer cạnh tranh |
| GitOps PR merged nhưng runtime chưa hội tụ | Deployment Progressing/Unknown, chưa Ready |
| CI/CD API unavailable | Hiển thị Unknown/Stale với source và timestamp |
| Native backend không hỗ trợ cancel | API không báo Cancelled giả |
| Artifact digest khác attestation | Chặn promotion, báo integrity error |
| Rollback image có migration database không tương thích | Chặn/yêu cầu change plan thay vì tự rollback |

### 24.1. Contract tests cho adapter

Mỗi adapter có bộ kiểm thử tối thiểu:

- Dispatch với input hợp lệ và đủ quyền.
- Reject unsupported capability/invalid profile.
- Correct nativeRunId/correlation mapping.
- Status mapping cho queued/running/succeeded/failed/cancelled/unknown.
- Terminal state không bị đổi bởi event đến trễ.
- Query/reconcile khi webhook mất.
- Không lộ secrets và native URL không đáng tin.
- Idempotency theo giới hạn provider thực tế.
- Observed status gắn đúng build/source revision.
- Error code có ownership và next actions.

Nếu một adapter chưa hỗ trợ một kiểm tra, phải **khai báo rõ capability gap**; đừng nói adapter conformant hoàn toàn.

### 24.2. End-to-end journey test

Từ component trong catalog → commit protected → CI build/test → artifact immutable digest → release gate → GitOps desired revision → CD rollout → observed runtime readiness. Kiểm tra ID/correlation và audit ở mỗi bước, cùng rollback path đã chọn.

## 25. Đo giá trị của tích hợp thay vì số nút mới

IDP có thể có giao diện đẹp nhưng không giúp developer nếu chỉ ẩn các lỗi khó hiểu sau một spinner.

| Chỉ số | Định nghĩa tham khảo | Dùng để cải thiện |
| --- | --- | --- |
| **Time to first useful feedback** | Từ commit/PR tới lỗi/test đầu tiên có ích | Giảm thời gian chờ của developer |
| **Time to verified artifact** | Từ build request tới digest/evidence hợp lệ | CI/profile/registry performance |
| **Queue wait time** | Thời gian chờ native runner | Capacity và scheduling |
| **Release/promotion lead time** | Artifact đủ điều kiện tới production approval | Gate UX và quy trình |
| **Time to deployment Ready** | Từ deployment intent tới observed revision Ready | CD/rollout performance |
| **Portal journey completion rate** | % hành trình hoàn tất không bị bỏ dở | Ma sát UX |
| **Cross-tool context switches** | Số lần phải rời portal để tìm trạng thái | Mức độ tích hợp thực |
| **Duplicate execution rate** | Số lần build/deploy trùng do trigger/adapter | Idempotency/trigger ownership |
| **Status freshness / mismatch rate** | % projection quá cũ hoặc khác backend | Reliability của adapter |
| **Policy bypass incidents** | Đường phát hành thiếu required gate | Security enforcement |
| **Self-service recovery rate** | % lỗi developer tự sửa theo hướng dẫn | Chất lượng diagnostics |
| **Support escalations per 100 operations** | Ticket phải nhờ platform | Product support burden |
| **Cost per verified artifact** | Chi phí runner/registry trên artifact hợp lệ | Capacity và cache policy |
| **Developer satisfaction** | Phản hồi sau workflow build/release | Giá trị sản phẩm |

Đo theo backend/profile/environment, vì một build nhỏ không nên so trực tiếp với integration-heavy monorepo hoặc production release có phê duyệt. **Số build xanh không đủ**: có thể tăng nếu bỏ required tests; cần kết hợp false-green incidents và evidence coverage.

### 25.1. Những chỉ số phải có ownership

Nếu queue wait cao, CI operator xử lý capacity; nếu adapter status mismatch cao, IDP integration team xử lý; nếu code test fail cao, service owner kiểm tra code. Một dashboard không phân loại nguồn lỗi có thể khiến đội platform bị đổ lỗi cho mọi lần compile fail.

## 26. Sai lầm phổ biến khi tích hợp CI/CD vào IDP

| Anti-pattern | Hậu quả | Cách sửa |
| --- | --- | --- |
| Xây runner IDP mới chỉ để thêm nút Build | Vận hành hai executor, policy phân kỳ | Gọi CI native/reusable workflows |
| Portal tự xây logic tests khác CI | Kết quả pipeline khác nhau | Một quality contract và native execution |
| Hai nơi cùng deploy production | GitOps/CI ghi đè nhau | Chọn single writer theo resource |
| Trigger lại job cho mọi push đã có CI trigger | Duplicate build, lãng phí | Quy định trigger owner và observe mode |
| Cho user nhập native job URL để IDP chạy | Confused deputy, vượt quyền | Catalog binding và strict input |
| Dùng integration token admin chung | Blast radius và audit kém | Scoped short-lived identity |
| Trả CI success thành Production Ready | False green, release không đủ policy | Trạng thái build/release/deploy tách riêng |
| Đồng bộ status chỉ bằng webhook | Mất sự kiện gây stale | Poll/query reconciliation |
| Không xử lý event đến lặp/đến trễ | Operation phase sai | Idempotent event handler và transition guard |
| Retry dispatch khi timeout không đối soát | Tạo run trùng | Correlation lookup và Unknown state |
| Coi artifact tag là identity | Deploy sai bytes | Digest + registry verification |
| Rebuild để promote production | Image khác staging | Build once, promote same digest |
| Duplicate approval ở portal và CD | Trạng thái phê duyệt mâu thuẫn | Delegated authority rõ |
| Adapter che feature thiếu bằng status giả | Sai kỳ vọng developer | Capability negotiation + explicit error |
| Không có link native logs | Debug khó hơn trước | Deep links có quyền, correlation IDs |
| Di chuyển tất cả service cùng ngày | Blast radius cao | Read-only → pilot → expand/cutover |
| Xóa pipeline cũ trước khi verify | Mất release/rollback path | Checklist cutover và retention |
| Không đo context switches | Portal “đẹp” nhưng tốn thao tác | Theo dõi hành trình end-to-end |

## 27. Bài thực hành: tích hợp CI/CD hiện hữu cho booking-api

**Bối cảnh:** service <code>booking</code>, component <code>booking-api</code> thuộc <code>team-rentals</code>. CI hiện hữu tự kích hoạt khi merge lên protected branch: lint → unit/integration tests → build OCI image → publish nội bộ. CD hiện hữu dùng GitOps repository cho staging/production. Production cần approval, artifact phải có provenance và signature hợp lệ. Developer portal mới muốn một màn hình thống nhất để xem kết quả, build manual khi cần và promote digest.

### 27.1. Phần A — Ranh giới và ownership

1. Vẽ các thành phần IDP, source provider, CI, registry, approval và GitOps/CD controller.
2. Đặt **một source of truth** cho source commit, CI run status, artifact digest, desired deployment và observed runtime.
3. Chỉ ra vì sao IDP không nên có runner riêng hoặc patch Kubernetes trực tiếp.
4. Xác định trigger owner cho build protected branch và cách portal chỉ **observe**, không tạo run trùng.
5. Định nghĩa <code>PipelineBinding</code> trong catalog, bao gồm component, repo, workflowRef, backend, support owner.
6. Xác định những trường user được phép đưa vào manual BuildIntent.

### 27.2. Phần B — API, adapter và security

1. Thiết kế API <code>POST /build-requests</code> có idempotency key, trả operation ID.
2. Thiết kế mapping operationId ↔ nativeRunId và cơ chế đối soát sau timeout.
3. Phân loại <code>Queued/Running/Succeeded/Failed/Cancelled/Unknown</code> từ native statuses.
4. Xử lý webhook trùng, đến trễ và mất; có signature/authorization check.
5. Chỉ rõ quyền của human caller, IDP integration principal, untrusted PR CI job và trusted publishing job.
6. Thiết kế error envelope cho trường hợp user cố trigger một workflow không thuộc component.
7. Định nghĩa cách lấy artifact digest, test report, provenance và signature từ CI/registry.
8. Mô tả cách chặn promotion khi pipeline xanh nhưng artifact evidence thiếu.

### 27.3. Phần C — Release, GitOps và rollout

1. Viết DeploymentIntent trỏ tới digest D, environment staging và rollout profile.
2. Mô tả cách IDP tạo PR/commit vào GitOps desired source thay vì patch runtime.
3. Tách trạng thái PR merged, CD Synced và runtime Ready.
4. Viết xử lý khi PR merged nhưng CD chưa có quyền pull image.
5. Thiết kế production approval delegation, chỉ một authority ra quyết định.
6. Giải thích cách rollback về digest D-cũ, đồng thời kiểm tra migration database.
7. Lập một kế hoạch pilot/cutover từ read-only federation đến write API có kiểm soát.

### 27.4. Phần D — Kiểm thử và đo lường

1. Nêu 8 test cho authentication, authorization, idempotency, webhook, CI/CD status, provenance và GitOps.
2. Chọn 5 metric đo nhanh/chậm và chất lượng của hành trình.
3. Xác định support route cho compile failure, adapter timeout, runner unavailable và rollout Degraded.
4. Đề xuất một runbook chẩn đoán bằng operationId và nativeRunId.

### 27.5. Phương án tham khảo

**Boundary:** CI tiếp tục build/test/publish. CD/GitOps tiếp tục quyết định desired deployment và thực thi reconcile. IDP quản lý self-service intent, policy, catalog mapping, trạng thái tổng hợp và hỗ trợ; không có runner mới.

**Trigger:** merge protected branch chỉ được CI native trigger. Portal hiển thị CI run theo commit. Manual builds dùng BuildIntent riêng với quyền, idempotency và commit cố định.

**Identity:** IDP integration identity chỉ có quyền kích hoạt/query approved workflow; untrusted PR không có production secrets; trusted CI job publish vào registry với scoped credential.

**Status:** IDP trả operation phase và native source/time. CI Succeeded không tự trở thành ReleaseEligible, GitOps Merged không tự là RuntimeReady.

**Artifact:** registry xác nhận immutable digest D, CI liên kết test/evidence đúng D; promotion kiểm tra trusted provenance/signature trước khi production.

**CD:** DeploymentIntent làm thay đổi GitOps desired ref qua chính sách, CD theo dõi observed digest/health. Rollback bằng thay desired digest có kiểm soát.

**Metrics:** time to verified artifact, time to deployment Ready, duplicate execution rate, status mismatch rate và support escalations/100 operations là bộ khởi đầu phù hợp.

## 28. Câu hỏi tự kiểm tra

**Câu 1.** IDP có cổng Build riêng thì có phải tự tạo runner mới?  
**Gợi ý:** Không. Có thể gọi pipeline native hoặc quan sát build từ CI hiện hữu.

**Câu 2.** Vì sao không để CI cũ và IDP đều có quyền deploy vào một GitOps-managed workload?  
**Gợi ý:** Hai writers tranh nhau desired state; controller có thể ghi đè và gây drift.

**Câu 3.** Một CI job đã Succeeded có đồng nghĩa artifact sẵn sàng production không?  
**Gợi ý:** Không. Cần artifact digest, test/evidence và release policy.

**Câu 4.** Có thể dùng URL native workflow do user nhập làm endpoint để integration token gọi không?  
**Gợi ý:** Không; cần catalog binding/allowlist và kiểm tra caller authority.

**Câu 5.** Webhook completed đến trước started nên cập nhật ra sao?  
**Gợi ý:** Giữ transition hợp lệ và đối soát native run, không chuyển terminal về Running.

**Câu 6.** CI trigger API timeout ngay sau dispatch. Nên gửi lại ngay?  
**Gợi ý:** Trước tiên tìm native run qua correlation, tránh duplicate.

**Câu 7.** GitOps PR đã merged nhưng runtime chưa đổi digest. Có Ready chưa?  
**Gợi ý:** Chưa. Theo CD reconciliation và observed runtime revision.

**Câu 8.** Một artifact đã ký có tự được phép deploy không?  
**Gợi ý:** Chưa. Phải verify signature/identity, artifact policy và quyền target environment.

**Câu 9.** Khi đã có native environment approval, có nên tạo thêm approval không liên kết ở portal?  
**Gợi ý:** Tránh hai authority cạnh tranh; ủy quyền hoặc phân lớp rõ.

**Câu 10.** Một client cũ dùng backend không có cancel API. IDP có nên giả trạng thái Cancelled?  
**Gợi ý:** Không. Công bố capability gap, trạng thái thực và next action.

**Câu 11.** Vì sao cần nativeRunId ngoài operationId?  
**Gợi ý:** Để liên kết operation self-service với job thực thi và log source of truth.

**Câu 12.** Một image tag staging và production giống nhau có đủ chứng minh cùng artifact?  
**Gợi ý:** Không. Dùng digest xác minh.

**Câu 13.** Vì sao read-only federation là bước mở đầu hữu ích?  
**Gợi ý:** Tạo UX giá trị và hiểu trạng thái trước khi thêm quyền ghi rủi ro.

**Câu 14.** Ai xử lý runner capacity outage và ai sửa unit test lỗi?  
**Gợi ý:** CI operator xử lý runner; service owner sửa test/code.

**Câu 15.** Khi nào có thể cân nhắc xây execution backend mới?  
**Gợi ý:** Khi có thiếu hụt thực sự không thể khắc phục bằng integration/extension, với đánh giá TCO, policy và cutover.

## 29. Checklist triển khai tích hợp CI/CD vào IDP

- [ ] Inventory CI/CD, runner, source, registry, CD, approval và support ownership đã đầy đủ.
- [ ] Chọn source of truth/single writer cho từng hành động và từng environment.
- [ ] Service catalog có component → repo → pipeline binding → backend mapping được xác minh.
- [ ] Trigger ownership rõ: SCM-native, manual IDP hoặc observe-only; không nhân đôi.
- [ ] Build/deployment intent là schema typed, không expose vendor admin config.
- [ ] API xác thực tenant/team/role, commit/ref, build profile và entitlement.
- [ ] Integration token chỉ có scope tối thiểu, CI job có identity riêng.
- [ ] Có correlation IDs, idempotency và xử lý dispatch timeout unknown.
- [ ] Webhook signature/replay/duplicate/out-of-order và polling reconciliation được thử.
- [ ] CI result, artifact digest, release eligibility và runtime readiness được tách riêng.
- [ ] Artifact/evidence được kiểm tra trong registry/trust policy, không chỉ dựa vào tag.
- [ ] Native branch protection, environment approvals và security gates không bị bypass.
- [ ] Nếu GitOps quản lý deployment, IDP không patch cùng resource trực tiếp.
- [ ] Có error catalog, diagnostic links, request/operation/native IDs và support route.
- [ ] Có cancellation/retry/rollback semantics rõ theo từng backend.
- [ ] Pilot và cutover có tiêu chí, rollback plan, không xóa pipeline cũ sớm.
- [ ] Contract/E2E tests bao gồm phân quyền, webhook, duplicate, release gate và rollout.
- [ ] Có metrics về thời gian, trạng thái sai lệch, duplicate execution và developer feedback.

## 30. Tổng kết

**Tích hợp CI/CD hiện hữu** không làm IDP kém “nền tảng” hơn. Ngược lại, nó tạo ra sản phẩm developer experience trên những khả năng thực thi mà tổ chức đã đầu tư và vận hành: repository, pipeline, runner, registry, release policy và CD controller. IDP cung cấp **golden path, một hợp đồng yêu cầu nhất quán, khả năng khám phá, phân quyền, audit, trạng thái dễ hiểu và hỗ trợ**; CI/CD tiếp tục thực hiện công việc chuyên môn ở đúng nguồn có thẩm quyền.

Trụ cột của thiết kế là **single writer theo resource**, **typed integration contract**, **stable IDs và correlation**, **delegated identity**, **native guardrail không bị bypass**, **artifact bất biến theo digest**, **status có nguồn và thời điểm**, cùng **đối soát sau lỗi mạng/sự kiện**. Hướng triển khai bền vững đi từ read-only federation, chuẩn hóa reusable workflows, mở trigger có kiểm soát, rồi tích hợp release/GitOps và đo hành trình end-to-end.

Khi service catalog cho developer biết đúng service nào chạy pipeline nào, template tạo tích hợp chuẩn thay vì sao chép logic, self-service API dẫn tới executor hiện hữu thay vì tạo thêm một executor, và platform team có thể đo thời gian đến artifact/Ready cũng như tỷ lệ lỗi có thể tự khắc phục, **Internal Developer Platform trở thành lớp sản phẩm nội bộ đáng tin cậy** mà không phải đánh đổi tính nhất quán của toàn bộ chuỗi phân phối phần mềm.
