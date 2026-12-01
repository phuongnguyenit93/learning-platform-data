# Tích hợp hệ thống CI/CD hiện có thay vì tạo nguồn thực thi cạnh tranh

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Một IDP cần kết nối chặt với quy trình build, test, scan, đóng gói và phát hành phần mềm. Tuy nhiên, nếu nền tảng tự xây thêm một pipeline engine song song với hệ thống CI/CD mà tổ chức đang vận hành, đội ngũ có thể phải duy trì hai nơi định nghĩa workflow, hai hệ thống cấp quyền, hai kho trạng thái và hai cách xử lý sự cố.

Hướng thiết kế phù hợp là để IDP cung cấp trải nghiệm self-service, catalog, template, policy và điều phối hành trình; hệ thống CI/CD hiện có tiếp tục thực thi pipeline trong phạm vi chuyên môn của nó. IDP giúp developer khởi tạo, cấu hình, yêu cầu chạy, theo dõi và liên kết kết quả. CI/CD vẫn là nơi có thẩm quyền cho job, step, log, artifact và trạng thái thực thi pipeline. Deployment controller hoặc GitOps system tiếp tục chịu trách nhiệm đồng bộ desired state vào runtime nếu đó là mô hình delivery đang dùng.

Tích hợp tốt không chỉ là thêm một nút “Run pipeline” vào portal. Nó cần hợp đồng API/event rõ ràng, mapping service và repository, identity phù hợp, pipeline template được quản lý phiên bản, trạng thái có thể truy vết, xử lý retry/idempotency và ranh giới ownership giữa các hệ thống. Mục tiêu là giảm ma sát cho developer bằng một trải nghiệm thống nhất, đồng thời giữ các hệ thống thực thi hiện có làm nguồn sự thật cho công việc chúng quản lý.

## Vì sao không nên tạo một CI/CD engine cạnh tranh?

CI/CD là một năng lực vận hành có nhiều chi tiết khó duy trì: scheduler, worker/runner, queue, cache, artifact transfer, credential, plugin, retry, cancellation, concurrency, log streaming, retention, audit và nâng cấp. Một hệ thống nội bộ mới phải cung cấp các năng lực đó đủ tin cậy trước khi có thể thay thế hệ thống hiện tại.

Nếu IDP tạo pipeline engine riêng trong khi tổ chức vẫn dùng CI/CD hiện có, các vấn đề thường xuất hiện:

- **Định nghĩa workflow trùng lặp:** một pipeline được mô tả trong portal, một pipeline khác trong repository hoặc CI server.
- **Hai nguồn trạng thái:** portal báo thành công nhưng CI job vẫn đang chạy, hoặc CI đã thất bại nhưng portal chưa nhận được event.
- **Quyền và secret phân tán:** token có thể được lưu ở nhiều hệ thống, khó audit và rotation.
- **Trải nghiệm không nhất quán:** mỗi engine có cách retry, approval, log, cancellation và retention khác nhau.
- **Tăng chi phí vận hành:** đội platform phải trực cả CI engine mới lẫn hệ thống hiện có, quản lý runner và khắc phục lỗi tích hợp.
- **Khó chuyển đổi:** repository và nhóm ứng dụng bị phụ thuộc vào API riêng của IDP, làm tăng lock-in.
- **Khó phân định trách nhiệm:** không rõ pipeline owner, platform owner hay team ứng dụng chịu trách nhiệm khi build hoặc release lỗi.

Việc tích hợp giúp IDP tập trung vào những giá trị riêng: service catalog, developer portal, Golden Path, policy guardrail, self-service API, resource provisioning, trạng thái tổng hợp và trải nghiệm end-to-end. CI/CD engine vẫn làm công việc thực thi mà nó đã được tổ chức lựa chọn, vận hành và tích hợp với source control.

Điều này không có nghĩa một tổ chức chỉ được dùng một CI/CD product. Có thể tồn tại nhiều hệ thống vì lịch sử, workload hoặc yêu cầu tuân thủ. IDP nên cung cấp một lớp tích hợp và chuẩn hóa trải nghiệm, trong khi mỗi repository hoặc service được gắn với một hệ thống thực thi có thẩm quyền đã xác định.

## Phân biệt control plane, execution plane và delivery controller

Để tránh trùng trách nhiệm, cần tách ba vai trò:

| Lớp | Vai trò | Nguồn trạng thái có thẩm quyền |
| --- | --- | --- |
| IDP/control plane | Catalog, service metadata, template, policy, self-service request, điều phối và tổng hợp trải nghiệm | Service identity, ownership, resource mapping, operation liên quan đến IDP |
| CI/CD execution plane | Checkout, build, test, scan, package, publish artifact và job logs | Pipeline run, job/step, execution log, test report, artifact result |
| Deployment/GitOps controller | Áp dụng desired state, reconcile runtime, rollout và theo dõi deployment | Deployment revision, sync state, rollout health và runtime observed state |

IDP có thể khởi chạy pipeline qua API, nhận webhook hoặc đọc trạng thái từ CI/CD. Nhưng IDP không nên tự giả lập job state bằng cách chạy một tiến trình riêng rồi coi đó là kết quả pipeline. Tương tự, CI pipeline có thể cập nhật GitOps repository hoặc yêu cầu deployment, nhưng không nên tự tạo một trạng thái catalog độc lập mà không đồng bộ với control plane.

Một mô hình tổng quát:

~~~mermaid
flowchart LR
    D[Developer] --> I[IDP portal / API]
    I --> C[Service catalog và policy]
    I --> S[Source control]
    S --> CI[CI/CD hiện có]
    CI --> A[Artifact registry]
    CI --> E[Status events / API]
    E --> I
    A --> CD[GitOps / CD controller]
    CD --> R[Runtime platform]
    CD --> E
    R --> O[Observability]
    O --> I
    I --> D
~~~

IDP kết nối các bước và đưa ra một trang dịch vụ thống nhất. Mỗi hệ thống vẫn giữ trạng thái chi tiết trong phạm vi nó sở hữu. Khi người dùng cần xem log từng step, IDP cung cấp deep link đến CI run thay vì sao chép toàn bộ log và tự vận hành một log engine thứ hai.

## Xác định hệ thống có thẩm quyền cho từng dữ liệu

Tích hợp sẽ khó tin cậy nếu hai hệ thống cùng có thể sửa một thông tin mà không có quy tắc. Trước khi xây connector, hãy xác định system of record theo từng loại dữ liệu.

| Dữ liệu | Nguồn có thẩm quyền đề xuất | Vai trò của IDP |
| --- | --- | --- |
| Service ID, owner, lifecycle | Service catalog/control plane | Tạo, xác thực và hiển thị metadata |
| Repository URL và branch policy | Source control | Liên kết và hiển thị |
| Pipeline definition | Repository hoặc CI/CD system theo mô hình tổ chức | Tạo từ template, quản lý version và liên kết |
| Pipeline run/job status | CI/CD system | Khởi chạy, truy vấn, tổng hợp và deep link |
| Build log/test report | CI/CD system | Hiển thị tóm tắt hoặc liên kết theo quyền |
| Artifact digest và registry location | Artifact registry/build provenance | Gắn với service và release |
| Deployment desired state | GitOps/config repository hoặc CD system | Khởi tạo promotion và theo dõi |
| Runtime observed state | Deployment controller/runtime platform | Tổng hợp trạng thái và liên kết |
| Policy decision | Policy engine được chỉ định | Hiển thị kết quả và yêu cầu remediation |
| Approval record | Hệ thống change/approval được tổ chức chỉ định | Điều phối request và liên kết quyết định |

Một số tổ chức dùng CI server để lưu pipeline definition; một số khác lưu reusable workflow trong repository. IDP cần hỗ trợ mô hình thực tế và ghi rõ nguồn nào có quyền thay đổi cấu hình. Không nên copy pipeline definition sang database IDP rồi cho phép portal và repository cùng chỉnh sửa.

## Tích hợp qua API, webhook và source control events

Có nhiều kiểu kết nối. Chọn theo khả năng của CI/CD system, yêu cầu độ trễ và cách tổ chức đang vận hành.

### IDP gọi CI/CD API để khởi chạy

Khi developer chọn “Build”, “Run tests” hoặc “Deploy to staging”, IDP có thể gọi API của CI/CD để tạo pipeline run. Request cần xác định repository, ref/commit, workflow hoặc pipeline definition, parameters được cho phép và correlation metadata.

Phản hồi thường trả run ID và URL. IDP lưu liên kết operation ID với run ID rồi hiển thị trạng thái ban đầu. API call thành công chỉ có nghĩa CI/CD đã nhận lệnh, không có nghĩa pipeline đã thành công.

Ví dụ request minh họa:

~~~http
POST /ci/projects/order-api/pipelines
Authorization: Bearer <short-lived-token>
Idempotency-Key: idp-req-82d1
Content-Type: application/json
~~~

~~~json
{
  "ref": "refs/heads/main",
  "commit": "7f31a2c",
  "workflow": "standard-container",
  "parameters": {
    "environment": "staging"
  },
  "metadata": {
    "serviceId": "svc-7f31",
    "environmentId": "env-stg-01",
    "idpOperationId": "op-82d1"
  }
}
~~~

Phản hồi:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json
~~~

~~~json
{
  "runId": "ci-run-991",
  "status": "QUEUED",
  "webUrl": "https://ci.example/runs/ci-run-991"
}
~~~

Đây là ví dụ hợp đồng, không phải endpoint của một nhà cung cấp cụ thể. Token cần có scope tối thiểu, thời hạn ngắn và được cấp qua cơ chế identity được tổ chức phê duyệt. IDP không nên lưu token dài hạn trong service metadata hoặc gửi token vào browser.

### CI/CD gửi webhook về IDP

CI/CD có thể phát event khi pipeline bắt đầu, kết thúc, job thất bại hoặc artifact được publish. IDP nhận event, xác thực nguồn, kiểm tra schema và cập nhật bản ghi tổng hợp.

Webhook cần:

- Chữ ký hoặc cơ chế xác thực sender.
- Timestamp và event ID để chống replay và deduplicate.
- Run ID, repository, commit SHA, branch/ref và trạng thái.
- Correlation metadata như service ID và IDP operation ID.
- Retry policy và xử lý event đến trùng hoặc sai thứ tự.
- Phản hồi nhanh sau khi event được lưu bền vững.

Không nên tin payload chỉ vì nó đến từ một URL bí mật. Một event giả có thể khiến portal hiển thị pipeline thành công hoặc kích hoạt bước tiếp theo sai thời điểm.

### Source control events khởi chạy pipeline

Nhiều CI/CD system tự tích hợp với source control và chạy pipeline khi có push, pull request hoặc tag. Trong mô hình này, IDP không cần thay thế trigger. Portal có thể tạo repository từ template và thiết lập webhook/app integration; source control event tiếp tục kích hoạt CI/CD theo rule đã có.

IDP có thể theo dõi run được tạo từ commit hoặc pull request, hiển thị check status và liên kết đến run. Cần tránh việc vừa source control event vừa IDP gọi API tạo một pipeline khác cho cùng commit nếu không có mục đích riêng.

### Polling khi không có webhook phù hợp

Nếu CI/CD system không hỗ trợ event đáng tin cậy, IDP có thể truy vấn run status theo lịch. Polling cần backoff, giới hạn tốc độ, dừng khi run kết thúc và dùng cursor/version nếu API hỗ trợ. Không nên poll từng run với tần suất cao trong thời gian dài.

Webhook và polling có thể bổ trợ: webhook cập nhật nhanh, polling reconciliation sửa trạng thái khi event bị mất. Nguồn xác nhận cuối cùng vẫn là CI/CD API.

## Adapter và chuẩn hóa nhiều hệ thống CI/CD

Một tổ chức có thể dùng nhiều CI/CD system. IDP có thể cung cấp adapter interface chung cho các thao tác phổ biến:

- Validate repository và pipeline configuration.
- Trigger pipeline run.
- Get run status và timestamps.
- Get job/step summary.
- Cancel run nếu người dùng có quyền.
- Get artifact references và test/security summaries.
- Generate deep links đến log, report và run.
- Receive/verify event.

Adapter chỉ nên chuẩn hóa những khái niệm thật sự chung. Không nên ép mọi CI/CD system vào một mô hình có quá ít khả năng biểu đạt, khiến tính năng đặc thù bị mất hoặc phải tạo nhiều cờ cấu hình khó hiểu.

Một interface nội bộ minh họa:

~~~typescript
type PipelineRequest = {
  repositoryId: string;
  ref: string;
  commitSha?: string;
  pipelineKey: string;
  parameters: Record<string, string>;
  idempotencyKey: string;
  correlation: {
    serviceId: string;
    environmentId?: string;
    idpOperationId: string;
  };
};

type PipelineRun = {
  provider: string;
  runId: string;
  status: "QUEUED" | "RUNNING" | "SUCCEEDED" | "FAILED" | "CANCELLED";
  webUrl: string;
  startedAt?: string;
  completedAt?: string;
};

interface CiProviderAdapter {
  trigger(request: PipelineRequest): Promise<PipelineRun>;
  getRun(runId: string): Promise<PipelineRun>;
  cancel(runId: string): Promise<void>;
}
~~~

Đây là pseudo-code để minh họa hợp đồng. Adapter thực tế cần xử lý authentication, rate limit, pagination, retry, timeout, provider-specific state và lỗi. Một provider có thể có trạng thái paused, manual approval hoặc partially successful; adapter phải giữ được thông tin quan trọng thay vì biến mọi trường hợp thành RUNNING.

Mỗi service/repository nên được cấu hình rõ CI provider, project/repository ID và pipeline key. Không nên tự đoán provider bằng tên branch hoặc URL nếu mapping có thể được lưu trong catalog.

## Service catalog là điểm liên kết

Catalog giúp IDP biết dịch vụ nào dùng repository và pipeline nào. Một service record có thể liên kết:

- Service ID, tên, owner team và lifecycle.
- Repository ID, URL, default branch và source control provider.
- CI/CD provider, project ID, pipeline/workflow key.
- Template ID và template version.
- Artifact registry/repository.
- Deployment target và GitOps repository nếu có.
- Environments, resource IDs, dashboard và runbook.

Ví dụ metadata:

~~~yaml
apiVersion: platform.example/v1
kind: Service
metadata:
  serviceId: svc-7f31
  name: order-api
  owner: team-commerce
spec:
  source:
    provider: scm-main
    repositoryId: repo-184
    url: scm.example/team-commerce/order-api
    defaultBranch: main
  delivery:
    ciProvider: ci-primary
    projectId: project-42
    pipelineKey: standard-container
    templateVersion: 3.4.0
    artifactRepository: registry.example/team-commerce/order-api
    deploymentMode: gitops
    gitopsRepository: scm.example/platform/order-api-config
~~~

Đây là metadata minh họa. IDP cần xác minh các reference với hệ thống tương ứng và phân biệt trường do developer khai báo với trường do integration cập nhật. Không lưu credential trong catalog. Nếu repository hoặc pipeline được chuyển sang project khác, cần cập nhật mapping qua một workflow có audit.

## Golden Path dùng pipeline template có sẵn

Golden Path nên cung cấp cấu hình pipeline chuẩn theo loại workload, đồng thời sử dụng cơ chế template/reusable workflow của CI/CD system hiện có. Ví dụ một container service có thể cần:

1. Validate metadata và cấu hình.
2. Lint, type check và unit test.
3. Integration/contract test.
4. Secret, dependency, SAST và container scan.
5. Build image và tạo SBOM.
6. Ký artifact và tạo provenance.
7. Publish artifact bất biến.
8. Cập nhật deployment config hoặc phát hành release candidate.
9. Chạy smoke test và báo kết quả về IDP.

Template có thể được quản lý tập trung và tham chiếu bằng version. Repository chứa một file pipeline mỏng gọi reusable workflow hoặc template đã phát hành. Cách này giữ pipeline definition trong hệ sinh thái CI/CD hiện tại, nhưng giúp đội platform chuẩn hóa bước kiểm soát và cập nhật có lộ trình.

### Quản lý phiên bản template

Mỗi template nên có:

- Template ID và semantic version.
- Workload type và capability được hỗ trợ.
- Input schema, default và validation.
- Pipeline stages và quality gates.
- Quyền cần thiết và secret scope.
- Artifact format và provenance requirement.
- Compatibility matrix với runtime/registry/deployment system.
- Changelog, deprecation date và migration guide.
- Owner chịu trách nhiệm và support path.

Không nên âm thầm thay đổi workflow đang được nhiều repository sử dụng nếu thay đổi có thể ảnh hưởng release. Có thể pin version, thông báo phiên bản mới, chạy thử trên nhóm pilot và yêu cầu nâng cấp trước thời hạn deprecation. Với policy security bắt buộc, tổ chức có thể cần áp dụng nhanh hơn nhưng vẫn phải công bố tác động và phương án remediation.

## Trạng thái pipeline và trải nghiệm người dùng

IDP cần phân biệt trạng thái của request, pipeline run, deployment và resource. Không nên hiển thị một nhãn “Success” chung khi chỉ một phần hành trình đã hoàn tất.

| Đối tượng | Trạng thái ví dụ | Nguồn có thẩm quyền |
| --- | --- | --- |
| IDP request | ACCEPTED, WAITING, COMPLETED, FAILED | IDP operation store |
| CI pipeline run | QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELLED | CI/CD system |
| Artifact | BUILT, SIGNED, PUBLISHED, REJECTED | Build/registry/provenance service |
| Deployment | PENDING, SYNCING, HEALTHY, DEGRADED, FAILED | CD/GitOps controller |
| Runtime resource | PROVISIONING, READY, DEGRADED, DELETED | Runtime/control plane |

Một request “Deploy to staging” có thể được IDP tiếp nhận, CI pipeline chạy test thành công, artifact được publish, GitOps controller đang sync và workload chưa Ready. Trang dịch vụ cần thể hiện rõ từng bước thay vì báo toàn bộ deployment đã thành công.

Giao diện có thể cung cấp:

- Pipeline status và thời điểm cập nhật.
- Commit SHA, branch/ref và người khởi chạy.
- Run URL để mở log chi tiết trong CI/CD system.
- Test/security summary và artifact digest.
- Deployment revision và trạng thái rollout.
- Operation ID để hỗ trợ truy vết xuyên hệ thống.
- Hành động retry/cancel theo quyền và khả năng provider.

Không cần sao chép toàn bộ log vào IDP. Có thể hiển thị summary và deep link; nếu cần log preview, phải áp dụng cùng quyền truy cập và redaction như nguồn.

## Không tạo vòng lặp trigger và trạng thái

Một lỗi tích hợp thường gặp là IDP gọi CI/CD, CI/CD gửi event về IDP, rồi IDP cập nhật repository hoặc trạng thái theo cách kích hoạt pipeline mới, tạo vòng lặp. Ví dụ:

1. IDP ghi file metadata vào branch main.
2. Push event kích hoạt pipeline.
3. Pipeline cập nhật badge hoặc file trạng thái trong cùng repository.
4. Commit mới lại kích hoạt pipeline.

Để tránh vòng lặp:

- Xác định loại event nào được phép trigger pipeline.
- Dùng commit bot hoặc path filter cho thay đổi metadata tự động.
- Tách repository cấu hình deployment nếu cần.
- Đặt correlation ID và nguồn phát sinh thay đổi.
- Bỏ qua event do bot tạo nếu thay đổi không cần build.
- Không ghi trạng thái run vào file nguồn mà pipeline đang theo dõi nếu không có quy tắc rõ.
- Dùng idempotency key để tránh cùng một thao tác trigger nhiều run.

Event handler cũng cần chống duplicate. CI/CD có thể gửi lại webhook khi IDP không phản hồi đúng hạn. IDP lưu event ID hoặc run ID và version đã xử lý, sau đó upsert state thay vì tạo run record mới.

## Identity, quyền và secret giữa IDP với CI/CD

Tích hợp CI/CD thường cần quyền trigger pipeline, đọc status, đọc artifact metadata hoặc cancel run. Không nên cấp một token quản trị toàn bộ organization cho IDP nếu chỉ cần thao tác trên một project.

Các nguyên tắc:

- Dùng workload identity, OAuth app hoặc credential broker được tổ chức phê duyệt.
- Scope quyền theo project/repository và hành động cụ thể.
- Tách quyền trigger, đọc status, cancel, approve và deploy.
- Ưu tiên short-lived token; rotate và revoke theo lifecycle.
- Không lưu token trong browser, repository, service catalog hoặc log.
- Xác thực webhook bằng signature/mTLS hoặc cơ chế tương đương.
- Gắn audit với service ID, actor, operation ID và CI run ID.
- Không dùng danh tính người dùng cuối để chạy pipeline nếu policy yêu cầu một automation identity được kiểm soát; ngược lại, không làm mất thông tin actor đã yêu cầu hành động.

Một mô hình có thể ghi cả hai danh tính: **requesting actor** là developer khởi chạy và **execution identity** là workload principal dùng để gọi CI/CD. Nhờ vậy, audit biết ai yêu cầu và credential nào thực thi.

Với pipeline chạy mã từ pull request không tin cậy, CI/CD system cần áp dụng trust boundary riêng. IDP không được truyền secret hoặc token deploy production vào workflow chỉ vì portal là thành phần nội bộ. Quyền phải phụ thuộc nguồn mã, branch protection, approval và policy.

## Artifact và promotion qua môi trường

CI/CD nên tạo artifact bất biến và gắn kết quả build với commit. IDP lưu hoặc hiển thị quan hệ giữa service, pipeline run và artifact digest. Promotion qua development, staging và production nên dùng cùng artifact đã được xác minh, thay đổi cấu hình theo môi trường.

Một release record có thể chứa:

- Service ID và environment.
- Source repository, commit SHA và pipeline run ID.
- Artifact repository và digest.
- SBOM, signature và provenance reference.
- Security/quality gate result.
- Approval/change reference.
- Deployment revision và rollout result.

Ví dụ:

~~~json
{
  "serviceId": "svc-7f31",
  "releaseId": "rel-2026-184",
  "source": {
    "repositoryId": "repo-184",
    "commitSha": "7f31a2c"
  },
  "ci": {
    "provider": "ci-primary",
    "runId": "ci-run-991",
    "status": "SUCCEEDED"
  },
  "artifact": {
    "uri": "registry.example/team-commerce/order-api",
    "digest": "sha256:abc123...",
    "provenance": "attestation://builds/ci-run-991"
  },
  "deployment": {
    "environment": "staging",
    "revision": "gitops-commit-88e1",
    "status": "HEALTHY"
  }
}
~~~

Đây là release record minh họa. IDP nên lưu reference và metadata cần truy vấn; registry, CI/CD và deployment controller vẫn giữ chi tiết có thẩm quyền. Không dùng tag mutable như latest làm định danh duy nhất cho release.

## Phê duyệt và kiểm soát thay đổi

IDP có thể là điểm bắt đầu cho yêu cầu promotion hoặc production deployment. Tuy nhiên, quyết định approval cần nằm trong hệ thống được tổ chức chỉ định: CI/CD environment protection, change management, pull request review hoặc approval service.

Một workflow production có thể:

1. Developer yêu cầu promotion từ staging.
2. IDP xác minh service owner, artifact digest, staging result và policy.
3. IDP tạo approval request hoặc cập nhật deployment configuration qua cơ chế được kiểm soát.
4. Approver xem thay đổi, risk, test result và rollback plan.
5. Khi được duyệt, CI/CD hoặc GitOps system thực thi promotion.
6. IDP theo dõi rollout và chỉ đánh dấu hoàn tất khi deployment controller xác nhận health.

Không nên để portal có nút “Approve” rồi tự ghi trạng thái thành Approved mà không gọi hệ thống approval có thẩm quyền. Cũng không nên cho CI/CD bypass branch protection hoặc environment protection chỉ vì pipeline được khởi chạy từ IDP.

## Xử lý lỗi tích hợp

Các hệ thống tích hợp có thể gặp timeout, rate limit, webhook delivery failure, credential expiry hoặc trạng thái không đồng bộ. Cần phân loại lỗi và tránh tạo thêm run ngoài ý muốn.

| Tình huống | Cách xử lý |
| --- | --- |
| IDP timeout sau khi trigger | Dùng idempotency/correlation key hoặc truy vấn run theo metadata trước khi trigger lại |
| CI/CD trả 429/rate limit | Backoff có jitter, tôn trọng retry-after và giới hạn concurrency |
| Webhook bị mất | Reconcile bằng API polling theo run ID |
| Webhook gửi trùng | Deduplicate bằng event ID và upsert run state |
| Event đến sai thứ tự | So sánh sequence/version hoặc query trạng thái mới nhất từ CI/CD |
| Credential hết hạn | Làm mới qua identity broker, không yêu cầu developer dán token vào portal |
| Pipeline bị cancel ngoài CI | Đồng bộ trạng thái CANCELLED và lý do nếu có |
| Artifact publish thành công nhưng event lỗi | Query registry/provenance để khôi phục release mapping |
| Deployment sync thất bại | Hiển thị riêng CI success và deployment failure; mở link đến controller |
| Provider adapter lỗi | Giữ provider request ID, phân loại retryable/permanent và cảnh báo owner adapter |
| CI/CD outage | Không giả lập thành công; giữ request ở trạng thái chờ hoặc lỗi có thể retry |

Retry chỉ an toàn khi biết request trước đã được xử lý đến đâu. Nếu IDP không nhận được response từ CI/CD, pipeline có thể đã được tạo. Trước khi gửi lại, cần kiểm tra idempotency key hoặc tìm run có cùng correlation metadata.

## Tính idempotent và correlation xuyên hệ thống

Mỗi thao tác từ portal nên có request ID và operation ID. Khi gọi CI/CD, IDP truyền correlation metadata vào pipeline variables, labels hoặc build parameters nếu provider hỗ trợ.

Một chuỗi định danh có thể gồm:

- idpRequestId: yêu cầu ban đầu của developer.
- idpOperationId: operation điều phối trong IDP.
- serviceId: dịch vụ trong catalog.
- environmentId: môi trường đích.
- repositoryId và commitSha: nguồn mã chính xác.
- ciProvider/projectId/runId: lần thực thi CI.
- artifactDigest: kết quả build bất biến.
- deploymentRevision: thay đổi được đồng bộ vào runtime.
- traceId: liên kết telemetry khi cần.

Correlation giúp từ một service page truy được pipeline run, artifact, deployment và runtime event. Không nên dùng tên hiển thị làm correlation key vì tên có thể đổi hoặc trùng.

Idempotency key cần ổn định cho cùng một yêu cầu logic. Nếu người dùng chủ động chọn “Run again” sau khi pipeline đã kết thúc, đó là một lần chạy mới với operation key mới. Nếu client retry vì timeout, nó phải dùng lại key cũ để tránh tạo run trùng.

## Tránh nhân bản chức năng giữa IDP và CI/CD

IDP có thể cung cấp một giao diện đơn giản hơn CI/CD UI, nhưng cần chọn đúng phần nên tổng hợp và phần nên để hệ thống thực thi sở hữu.

| Năng lực | IDP nên làm | CI/CD nên tiếp tục làm |
| --- | --- | --- |
| Khởi tạo pipeline | Chọn template, kiểm tra quyền/parameters, trigger qua API | Lập lịch và thực thi run |
| Pipeline definition | Cấp reusable template hoặc tham chiếu version | Parse và chạy workflow theo semantics của engine |
| Job/step logs | Tóm tắt và deep link | Lưu, stream, redact và retention log chi tiết |
| Test report | Hiển thị quality summary và liên kết | Chạy test và lưu report có thẩm quyền |
| Security scan | Định nghĩa policy baseline, hiển thị findings | Thực thi scanner theo pipeline và lưu output |
| Artifact | Liên kết digest với service/release | Build, publish và quản lý artifact |
| Approval | Khởi tạo yêu cầu và hiển thị quyết định | Thực thi gate nếu CI/CD là approval authority |
| Retry/cancel | Cung cấp thao tác theo quyền và gọi API | Thực hiện cancel/retry run |
| Runner/worker | Chọn capability/profile qua cấu hình | Quản lý runner, scheduler, queue và execution isolation |
| Deployment | Liên kết release và theo dõi trạng thái | CD/GitOps controller thực thi và reconcile |
| Audit | Liên kết actor, service và operation | Ghi audit chi tiết của run và job |

Một lớp adapter có thể cung cấp trải nghiệm thống nhất mà không sở hữu scheduler hoặc worker riêng. Nếu IDP cần chạy một tác vụ nhỏ như validate metadata, tác vụ đó có thể thuộc control plane; nhưng build/test/deploy workflow nên tiếp tục chạy trong hệ thống CI/CD/CD được chỉ định.

## Di chuyển từ nhiều pipeline rời rạc sang Golden Path

Tích hợp không nhất thiết yêu cầu di chuyển toàn bộ repository sang một CI/CD system mới. Một lộ trình có thể bắt đầu bằng inventory và chuẩn hóa trải nghiệm.

1. **Inventory hiện trạng:** xác định repository, CI provider, pipeline key, runner, artifact registry, deployment system và owner.
2. **Phân loại workload:** container service, worker, batch, library, infrastructure repository hoặc workload đặc thù.
3. **Chọn chuẩn chung:** service metadata, pipeline input/output, artifact identity, status model và correlation fields.
4. **Xây adapter:** hỗ trợ trigger, status, cancel, artifact references và webhook cho các provider cần thiết.
5. **Tạo Golden Path:** template gọi reusable workflow hoặc pipeline template hiện có.
6. **Liên kết catalog:** map service/repository/provider/pipeline/artifact/deployment.
7. **Pilot:** chọn vài nhóm và đo time to first pipeline, failure rate, hỗ trợ thủ công.
8. **Mở rộng:** onboard dần các repository, không ép di chuyển engine nếu chưa có lý do.
9. **Deprecate pipeline cũ:** chỉ khi có owner, compatibility plan, migration guide và thời hạn rõ.

Nếu tổ chức quyết định hợp nhất CI/CD system vì chi phí hoặc governance, đó là một chương trình chuyển đổi riêng có phân tích lợi ích, rủi ro và kế hoạch migration. Không nên ngầm biến dự án IDP thành chương trình thay thế CI/CD mà không có quyết định và nguồn lực tương ứng.

## Ví dụ: tích hợp CI/CD cho order-api

Team Commerce tạo order-api từ Golden Path “Standard Container Service”. IDP tạo repository, service metadata, CODEOWNERS và file pipeline mỏng tham chiếu reusable workflow standard-container version 3.4.0. Catalog ghi service ID svc-7f31, repository ID repo-184, CI provider ci-primary và pipeline key standard-container.

Developer mở pull request. Source control phát event đến CI/CD hiện có. CI chạy lint, unit/integration test, dependency scan, secret scan và build image. Khi quality gates đạt, CI publish image digest, SBOM, signature và provenance. CI gửi webhook về IDP với run ID, commit SHA, status và artifact reference.

IDP xác thực event, cập nhật pipeline status và liên kết release record. Developer mở service page, xem trạng thái, test summary và link đến run log. Khi staging được yêu cầu, IDP gọi deployment workflow hoặc tạo thay đổi GitOps theo quyền. GitOps controller đồng bộ artifact digest vào runtime, chạy rollout và báo HEALTHY hoặc FAILED. IDP hiển thị riêng trạng thái CI, artifact và deployment để người dùng biết chính xác phần nào đã hoàn tất.

Khi production promotion cần approval, IDP tạo request trong hệ thống change/approval được tổ chức sử dụng. Sau khi được duyệt, CI/CD hoặc GitOps thực thi promotion cùng artifact digest đã kiểm tra. Không có pipeline engine mới nào được tạo trong IDP; portal chỉ kết nối và điều phối các hệ thống có thẩm quyền.

## Đo chất lượng tích hợp

Đội platform nên đo liệu tích hợp có làm giảm ma sát và tăng khả năng truy vết hay không:

| Chỉ số | Ý nghĩa |
| --- | --- |
| CI integration coverage | Tỷ lệ service có provider, repository và pipeline mapping hợp lệ |
| Golden Path adoption | Tỷ lệ service mới dùng pipeline template chuẩn |
| Trigger success rate | Tỷ lệ yêu cầu trigger được CI/CD tiếp nhận |
| Time to first pipeline | Thời gian từ bootstrap service đến pipeline đầu tiên thành công |
| Status sync latency | Thời gian từ CI/CD state change đến IDP display |
| Webhook delivery/reconciliation rate | Mức tin cậy của đồng bộ event và polling |
| Duplicate run rate | Tỷ lệ run trùng do retry hoặc trigger lặp |
| Pipeline success rate | Tỷ lệ pipeline đạt quality gates |
| Mean time to diagnose | Thời gian từ lỗi đến khi xác định được run/job gây lỗi |
| Artifact traceability coverage | Tỷ lệ release liên kết được commit, run, digest và provenance |
| Manual pipeline setup time | Công sức cấu hình pipeline thủ công cho service mới |
| Adapter error rate | Tỷ lệ lỗi do connector/provider integration |

Nên phân biệt lỗi pipeline của ứng dụng với lỗi adapter hoặc CI/CD platform outage. Nếu gộp tất cả thành một “pipeline failure rate”, đội platform có thể bị đánh giá sai và nhóm phát triển không biết ai cần hành động. Đo status sync latency và duplicate run rate giúp phát hiện chất lượng integration chứ không chỉ chất lượng build.

## Các lỗi thiết kế thường gặp

- **Tạo pipeline engine mới trong IDP:** trùng scheduler, runner, secrets, logs và retry semantics.
- **Portal và repository cùng là nơi chỉnh pipeline:** hai định nghĩa nhanh chóng lệch nhau.
- **IDP tự đặt run status:** không khớp trạng thái thực tế của CI/CD.
- **Chỉ dùng webhook mà không reconcile:** event mất khiến trạng thái portal cũ vô thời hạn.
- **Không xác thực webhook:** payload giả có thể báo build thành công hoặc kích hoạt promotion.
- **Retry trigger mù:** timeout làm IDP tạo nhiều pipeline run cho một request.
- **Dùng token quản trị dài hạn:** tăng blast radius khi credential bị lộ.
- **Lưu log CI vào IDP như nguồn chính:** tạo bản sao, khác retention và quyền truy cập.
- **Không truyền correlation metadata:** khó nối service, operation, commit, run và artifact.
- **Kích hoạt pipeline hai lần:** source control webhook và IDP API cùng trigger một commit.
- **Đồng nhất CI success với deployment success:** artifact đã build nhưng runtime chưa sync hoặc chưa Ready.
- **Chuẩn hóa trạng thái quá mức:** mất thông tin manual approval, paused, partial failure hoặc provider-specific state.
- **Ép di chuyển mọi nhóm cùng lúc:** làm gián đoạn pipeline đang hoạt động mà không có migration plan.

## Checklist thiết kế tích hợp CI/CD

Trước khi công bố một Golden Path có tích hợp pipeline, hãy xác nhận:

1. CI/CD system có thẩm quyền cho pipeline execution đã được xác định chưa?
2. IDP chỉ giữ service mapping và operation correlation, không tạo state engine cạnh tranh chưa?
3. Repository, provider, project và pipeline key được lưu trong catalog chưa?
4. Pipeline template/reusable workflow có version, owner, changelog và deprecation policy chưa?
5. API trigger có idempotency key, timeout và xử lý response bất đồng bộ không?
6. Webhook có authentication, event ID, timestamp, deduplication và retry không?
7. Có polling/reconciliation khi event bị mất không?
8. Identity tích hợp có quyền tối thiểu, token ngắn hạn và audit không?
9. Pull request không tin cậy có bị giới hạn secret và quyền runner không?
10. Run status, artifact status và deployment status có được phân biệt không?
11. Commit SHA, run ID, artifact digest, service ID và operation ID có liên kết được không?
12. IDP cung cấp deep link đến log/report gốc thay vì tạo bản sao có thẩm quyền không?
13. Có chống trigger loop và duplicate run không?
14. Retry, cancel và approval có gọi hệ thống sở hữu hành động đó không?
15. Có metric cho trigger success, status sync latency, duplicate run và traceability không?
16. Migration/deprecation có pilot, compatibility và rollback plan không?

## Kết luận

IDP nên tích hợp hệ thống CI/CD hiện có bằng API, webhook, source control event và adapter, đồng thời giữ service catalog làm nơi liên kết service, repository, pipeline, artifact, environment và deployment. IDP cung cấp trải nghiệm self-service, template, policy, điều phối và trạng thái tổng hợp; CI/CD tiếp tục sở hữu pipeline definition/execution, job logs và kết quả build; artifact registry và deployment controller giữ trạng thái thuộc phạm vi của chúng.

Thiết kế đáng tin cậy cần xác định system of record, truyền correlation ID xuyên hệ thống, dùng identity tối thiểu, xác thực event, xử lý retry/idempotency và reconcile trạng thái khi webhook bị mất. Khi Golden Path tái sử dụng pipeline template đã có và portal chỉ điều phối các năng lực được hỗ trợ, developer có một trải nghiệm nhất quán mà tổ chức không phải duy trì thêm một nguồn thực thi cạnh tranh.
