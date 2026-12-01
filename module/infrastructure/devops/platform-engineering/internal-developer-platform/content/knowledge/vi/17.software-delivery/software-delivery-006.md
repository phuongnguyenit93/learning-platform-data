# Tích hợp GitOps hoặc API triển khai theo mô hình vận hành đã chọn

Sau khi lập trình viên tạo dịch vụ và có artifact sẵn sàng, Internal Developer Platform (IDP) cần đưa phần mềm đến môi trường chạy theo cách có thể kiểm soát, truy vết và phục hồi. Có hai cách tích hợp phổ biến: GitOps, trong đó trạng thái mong muốn được khai báo trong Git và một controller chủ động đồng bộ môi trường; hoặc deployment API, trong đó IDP gửi yêu cầu đến một dịch vụ triển khai để điều phối việc phát hành. Hai cách có thể cùng tồn tại, nhưng cần xác định rõ hệ thống nào giữ trạng thái mong muốn, hệ thống nào thực hiện thay đổi và ai chịu trách nhiệm vận hành.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP là sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Việc tích hợp GitOps hoặc API cần xuất phát từ mô hình vận hành đã chọn: mức độ tự chủ của nhóm ứng dụng, ranh giới quyền, loại workload, nền tảng runtime, yêu cầu phê duyệt và năng lực đội vận hành. Bài viết giải thích hai mô hình, cách lựa chọn, cách thiết kế contract và workflow, cùng các nguyên tắc bảo mật, promotion, rollback và quan sát triển khai.

## 1. Xác định mô hình vận hành trước khi chọn cơ chế triển khai

GitOps và deployment API là hai cách tổ chức luồng thay đổi, không phải hai công nghệ thay thế hoàn toàn cho nhau. Trước khi chọn, cần xác định ai sở hữu trạng thái mong muốn, ai được phép thay đổi môi trường và hệ thống nào có thẩm quyền thực thi.

### 1.1. Những câu hỏi cần trả lời

- Nhóm ứng dụng có trực tiếp sở hữu manifest và cấu hình triển khai không?
- Đội nền tảng có vận hành runtime và controller tập trung không?
- Thay đổi production có cần pull request, approval hoặc change window không?
- Workload chủ yếu chạy trên Kubernetes, VM, serverless, managed platform hay kết hợp?
- Có cần hỗ trợ triển khai từ portal, CLI, API hoặc pipeline bên ngoài không?
- Hệ thống triển khai có thể xử lý rollout, health check, rollback và drift không?
- Ai chịu trách nhiệm khi desired state khác actual state?
- Có yêu cầu audit, segregation of duties hoặc phê duyệt theo môi trường không?

Những câu trả lời này xác định ranh giới vận hành. Ví dụ, một tổ chức cho phép nhóm ứng dụng tự quản lý manifest trong repository nhưng đội nền tảng quản lý cluster có thể phù hợp với GitOps. Một tổ chức có nhiều loại runtime và cần một control plane tập trung để áp dụng policy có thể chọn deployment API làm giao diện chung.

### 1.2. Phân biệt control plane và runtime

IDP thường đóng vai trò control plane cho trải nghiệm developer: nhận yêu cầu, xác thực, kiểm tra policy, tạo deployment intent và hiển thị kết quả. Runtime là nơi ứng dụng thực sự chạy. GitOps controller hoặc deployment service là thành phần thực hiện hoặc điều phối việc thay đổi runtime.

```mermaid
flowchart TD
    DEV[Developer / CI] --> IDP[IDP: catalog, policy, deployment request]
    IDP --> MODEL{Selected operating model}
    MODEL -->|GitOps| GIT[Environment Git repository]
    GIT --> CTRL[GitOps controller]
    CTRL --> RUN[Runtime environment]
    MODEL -->|Deployment API| API[Deployment service API]
    API --> ORCH[Deployment orchestrator / agent]
    ORCH --> RUN
    RUN --> OBS[Health, rollout and telemetry]
    OBS --> IDP
```

Sơ đồ thể hiện các vai trò logic. Trong một nền tảng thực tế, IDP có thể gọi API để tạo pull request vào GitOps repository, hoặc deployment API có thể chỉ ghi desired state vào một hệ thống mà controller khác sẽ reconcile. Cần mô tả đúng trách nhiệm của từng thành phần thay vì chỉ dựa vào tên sản phẩm.

## 2. GitOps là gì và phù hợp khi nào?

GitOps sử dụng repository Git làm nơi lưu trữ trạng thái mong muốn có phiên bản. Một controller chạy trong hoặc gần môi trường đích quan sát repository, so sánh desired state với actual state và thực hiện đồng bộ theo policy.

### 2.1. Các nguyên tắc cơ bản

- Desired state được khai báo bằng file hoặc artifact có thể version hóa.
- Git commit và review history tạo dấu vết thay đổi.
- Controller chủ động lấy (pull) trạng thái mong muốn và reconcile môi trường.
- Actual state được quan sát và so sánh với desired state.
- Thay đổi được áp dụng lặp lại theo quy tắc khai báo, thay vì chỉ chạy một lệnh một lần.
- Quyền truy cập runtime có thể tập trung ở controller, giảm nhu cầu cấp credential production cho developer hoặc CI.

GitOps không chỉ là lưu YAML trong Git. Một quy trình chỉ chạy `kubectl apply` từ pipeline khi có commit có thể có Git trong luồng, nhưng chưa chắc đã có mô hình pull-based reconciliation, drift management và ownership cần thiết của GitOps.

### 2.2. Luồng GitOps điển hình

1. Developer thay đổi source code và tạo pull request.
2. CI build, test, scan và publish artifact bất biến.
3. Một thay đổi cấu hình triển khai tham chiếu artifact version hoặc digest được tạo.
4. Thay đổi cấu hình được review và merge vào repository môi trường.
5. GitOps controller phát hiện commit mới.
6. Controller kiểm tra trạng thái và đồng bộ runtime.
7. Health check và rollout status được ghi nhận.
8. IDP hiển thị commit, artifact, môi trường và trạng thái triển khai.

```mermaid
sequenceDiagram
    participant D as Developer
    participant C as CI pipeline
    participant G as Git environment repo
    participant K as GitOps controller
    participant R as Runtime
    participant I as IDP
    D->>C: Push source commit
    C->>C: Build, test, scan, publish artifact
    C->>G: Propose artifact digest update
    G->>G: Review and merge
    K->>G: Pull desired state
    K->>R: Reconcile resources
    R-->>K: Health and rollout status
    K-->>I: Sync status and commit reference
    I-->>D: Deployment result
```

### 2.3. Khi GitOps phù hợp

GitOps thường phù hợp khi:

- Workload được mô tả tốt bằng declarative configuration.
- Nhóm cần review thay đổi và lịch sử cấu hình trong Git.
- Tổ chức muốn controller ở môi trường đích giữ quyền truy cập runtime.
- Cần phát hiện và sửa drift theo desired state.
- Có nhiều môi trường cần promotion bằng thay đổi cấu hình có thể kiểm tra.
- Hệ sinh thái runtime có controller hoặc agent hỗ trợ reconcile đáng tin cậy.

GitOps đặc biệt hữu ích với Kubernetes và các hệ thống hỗ trợ khai báo trạng thái. Nó cũng có thể quản lý một số tài nguyên khác thông qua controller hoặc provider phù hợp, nhưng không nên giả định mọi hệ thống đều có semantics reconcile giống nhau.

### 2.4. Những điều GitOps không tự giải quyết

GitOps không tự quyết định ai được merge production, không thay thế policy review, không bảo đảm artifact an toàn và không tự tạo quy trình migration dữ liệu đúng. Một controller có thể liên tục áp dụng manifest hợp lệ về cú pháp nhưng sai về nghiệp vụ. Cần kiểm tra trước khi merge, policy tại runtime và quan sát sau deploy.

## 3. Deployment API là gì và phù hợp khi nào?

Deployment API là giao diện có cấu trúc để client yêu cầu một hệ thống triển khai thực hiện hoặc điều phối một deployment. Client có thể là portal IDP, CLI, CI pipeline hoặc một hệ thống phát hành khác.

### 3.1. Luồng API triển khai điển hình

1. Developer hoặc CI gửi yêu cầu triển khai với service, artifact, version và target environment.
2. IDP hoặc deployment service xác thực actor và kiểm tra quyền.
3. Policy engine đánh giá môi trường, artifact, approval và quota.
4. Deployment service tạo operation và điều phối các bước.
5. Adapter hoặc agent cập nhật runtime qua API của nền tảng đích.
6. Hệ thống theo dõi rollout, health và kết quả.
7. Client truy vấn trạng thái operation hoặc nhận event.
8. IDP lưu audit history và hiển thị kết quả.

### 3.2. Khi deployment API phù hợp

- Có nhiều loại runtime với API triển khai khác nhau.
- Cần một giao diện thống nhất cho portal, CLI và CI.
- Workflow cần approval, scheduling, canary, progressive delivery hoặc orchestration nhiều bước.
- Muốn tập trung policy, authorization, audit và quota ở deployment control plane.
- Có workload không được mô tả tự nhiên bằng Git repository hoặc controller reconcile.
- Cần tích hợp với hệ thống phát hành hiện hữu hoặc managed deployment service.

Deployment API có thể phù hợp cho VM, serverless, managed application platform, database migration job hoặc những workload mà việc triển khai được điều phối qua API. Tuy nhiên, API không tự bảo đảm tính an toàn; contract phải định nghĩa idempotency, trạng thái bất đồng bộ, rollback và quyền rõ ràng.

### 3.3. Những rủi ro của API push trực tiếp

Nếu mỗi client được cấp credential có quyền thay đổi production, ranh giới bảo mật bị phân tán. Nếu API chỉ nhận lệnh `deploy` mà không lưu operation state, client timeout sẽ không biết deployment đã bắt đầu hay chưa. Nếu nhiều hệ thống cùng gọi API runtime, việc kiểm soát thứ tự, concurrency và drift trở nên khó khăn.

Vì vậy, nên có một deployment service hoặc adapter có ownership rõ, lưu trạng thái bền vững, kiểm tra policy và sử dụng identity giới hạn quyền. Client không nên được tự do gọi trực tiếp mọi runtime API chỉ vì đã có endpoint triển khai.

## 4. So sánh GitOps và deployment API

Hai mô hình có điểm mạnh khác nhau. Không nên chọn dựa trên xu hướng công nghệ; hãy so sánh theo cách vận hành, quyền và loại workload.

| Tiêu chí | GitOps | Deployment API |
|---|---|---|
| Nơi lưu desired state | Git repository hoặc artifact declarative có version | Deployment service/control plane; có thể lưu desired state trong hệ thống riêng hoặc Git |
| Cách kích hoạt | Controller pull và reconcile | Client gọi API; service điều phối push hoặc gọi agent |
| Audit thay đổi | Commit, PR, review và controller history | API request, actor, approval, operation/event history |
| Drift management | Thường là năng lực cốt lõi của reconcile loop | Phải được API/service hoặc controller tích hợp bổ sung |
| Runtime access | Controller thường giữ quyền truy cập môi trường | Deployment service/agent giữ quyền; cần bảo vệ credential và API |
| Phù hợp với | Declarative workload và environment configuration | Nhiều runtime, workflow điều phối và thao tác deployment theo API |
| Rollback | Revert desired state hoặc chọn artifact/config version trước | Gọi rollback/redeploy operation theo deployment history |
| Developer workflow | Thường qua PR/merge và sync status | Request, approval, operation status và action |
| Dependency | Git provider, controller, manifest/tooling | API service, orchestrator, adapters/agents và operation store |
| Rủi ro chính | Drift bị ghi đè, cấu hình Git sai, controller quyền quá rộng | Push credential, request trùng, state không bền vững, orchestration phức tạp |

GitOps mạnh ở desired-state reconciliation và audit bằng Git. Deployment API mạnh ở abstraction thống nhất và workflow orchestration. Cả hai đều cần policy, identity, artifact provenance, observability và quy trình phục hồi.

## 5. Chọn mô hình theo ranh giới ownership và trách nhiệm

Mô hình triển khai cần khớp với operating model. Cần xác định ai sở hữu application configuration, ai sở hữu environment configuration, ai phê duyệt và ai xử lý drift.

### 5.1. Mô hình nhóm ứng dụng sở hữu cấu hình

Trong mô hình này, application team sở hữu manifest hoặc deployment definition trong repository của họ. Đội nền tảng cung cấp template, controller, policy và runtime.

Phù hợp khi:

- Nhóm có năng lực vận hành và chịu trách nhiệm dịch vụ.
- Quy trình review trong Git là một phần của workflow.
- Cần truy vết thay đổi cấu hình theo service owner.
- Platform team muốn cung cấp paved road và guardrail thay vì thực hiện mọi deploy.

### 5.2. Mô hình nền tảng quản lý deployment tập trung

Trong mô hình này, application team yêu cầu triển khai qua portal, CLI hoặc API. Deployment service chọn strategy, kiểm tra policy, gọi adapter và theo dõi operation. Team ứng dụng vẫn sở hữu artifact và hành vi ứng dụng; platform team sở hữu control plane và runtime integration.

Phù hợp khi:

- Có nhiều loại runtime hoặc provider.
- Muốn tập trung approval, policy, rollout và audit.
- Nhóm ứng dụng không cần quản lý trực tiếp mọi chi tiết deployment.
- Cần cung cấp self-service nhất quán cho nhiều client.

### 5.3. Ma trận trách nhiệm tham khảo

| Hoạt động | Application team | Platform team | Security/Change owner |
|---|---|---|---|
| Source code và test | Responsible | Consulted | - |
| Artifact build và version | Responsible hoặc shared | Cung cấp pipeline chuẩn | Định nghĩa supply-chain policy |
| Deployment manifest | Responsible trong GitOps model | Cung cấp schema/template | Review policy khi cần |
| Runtime controller/agent | Consulted | Responsible | Đánh giá quyền và audit |
| Production approval | Request/justify | Enforce workflow | Approve theo policy |
| Application health | Responsible | Cung cấp telemetry platform | - |
| Runtime platform health | Consulted | Responsible | - |
| Rollback quyết định nghiệp vụ | Responsible | Cung cấp cơ chế | Có thể yêu cầu approval |

Ma trận thực tế cần được điều chỉnh theo tổ chức. Quan trọng là tránh tình trạng cả application team và platform team cùng nghĩ bên kia đang chịu trách nhiệm cho một bước.

## 6. Thiết kế GitOps repository và promotion model

Nếu chọn GitOps, cấu trúc repository phải thể hiện rõ ranh giới giữa source code, artifact và desired state theo môi trường.

### 6.1. Tách source repository và environment repository

Có thể dùng một repository cho ứng dụng và một repository riêng cho cấu hình môi trường:

```text
orders-api/
  src/
  tests/
  Dockerfile
  build.gradle
  .github/workflows/build.yml

platform-environments/
  apps/
    orders-api/
      base/
        deployment.yaml
        service.yaml
      overlays/
        development/
          kustomization.yaml
        staging/
          kustomization.yaml
        production/
          kustomization.yaml
```

Đây là một cấu trúc ví dụ. Có thể dùng mono-repo, repo riêng theo team hoặc repo riêng theo environment. Quyết định cần cân nhắc quyền truy cập, số lượng dịch vụ, blast radius, review ownership và khả năng tái sử dụng.

### 6.2. Artifact phải bất biến

CI nên build một artifact từ source commit và publish artifact với version hoặc digest bất biến. GitOps configuration tham chiếu đến digest đó, không dùng tag có thể bị ghi đè như `latest` cho production.

Điều này giúp biết chính xác artifact nào được deploy ở từng môi trường. Promotion từ development sang staging và production nên thay đổi reference đến cùng artifact đã được kiểm tra, thay vì build lại một artifact mới ở mỗi môi trường.

### 6.3. Promotion qua pull request

Một promotion flow có thể là:

1. CI publish artifact digest.
2. IDP hoặc automation tạo pull request cập nhật overlay development.
3. Controller sync development và báo kết quả.
4. Khi test đạt, automation tạo pull request promotion sang staging.
5. Production promotion yêu cầu review/approval theo policy.
6. Merge commit kích hoạt controller reconcile production.
7. IDP liên kết commit, artifact digest và rollout status.

PR giúp reviewer nhìn thấy chính xác thay đổi desired state. Cần tránh để automation merge production mà bỏ qua approval hoặc policy bắt buộc.

### 6.4. Kustomize, Helm hoặc manifest khác

GitOps có thể quản lý manifest trực tiếp, Helm chart, Kustomize overlay hoặc một định dạng declarative khác. Dù chọn cách nào, cần quản lý version, values, schema validation và nguồn chart/image. Không nên để một overlay production phụ thuộc vào file local hoặc chart không được pin.

### 6.5. Bí mật không nên lưu dạng plaintext trong Git

Environment repository không nên chứa password, token hoặc private key ở dạng rõ. Có thể dùng external secret reference, encrypted secret workflow hoặc secret manager integration. Controller chỉ nên có quyền đọc secret trong phạm vi namespace/environment cần thiết.

## 7. Thiết kế deployment API contract

Nếu chọn deployment API, contract cần mô tả rõ request, authorization, idempotency, trạng thái operation, kết quả và lỗi. API thường xử lý bất đồng bộ vì rollout có thể kéo dài hơn thời gian HTTP request.

### 7.1. Request contract

Một request triển khai nên chứa những thông tin sản phẩm cần thiết:

- `serviceId` và `environment`.
- `artifact` gồm registry, immutable digest và source revision.
- `deploymentProfile` hoặc strategy đã được hỗ trợ.
- `configurationRef` nếu cấu hình được quản lý riêng.
- `requestedBy`, `changeReference` hoặc approval context do server xác thực.
- `idempotencyKey` để xử lý request lặp.

Không nên cho client truyền trực tiếp cluster admin credential, tùy ý chọn namespace production hoặc gửi một shell command tự do. Những quyết định này thuộc policy và mapping của deployment service.

### 7.2. Ví dụ API tạo deployment

```http
POST /api/v1/deployments
Idempotency-Key: 72c9d1b3-8c12-4b42-9a21-2f5d9b1e4a70
Content-Type: application/json
```

```json
{
  "serviceId": "orders-api",
  "environment": "staging",
  "artifact": {
    "image": "registry.example.internal/orders-api",
    "digest": "sha256:9b1d...e82a",
    "sourceRevision": "4a81c2d"
  },
  "deploymentProfile": "rolling-standard",
  "configurationRef": "orders-api-staging-v12"
}
```

Server có thể trả `202 Accepted`:

```http
HTTP/1.1 202 Accepted
Location: /api/v1/deployments/dpl-8421
Retry-After: 3
```

```json
{
  "deploymentId": "dpl-8421",
  "state": "accepted",
  "statusUrl": "/api/v1/deployments/dpl-8421"
}
```

`202 Accepted` chỉ xác nhận yêu cầu đã được tiếp nhận, không có nghĩa ứng dụng đã chạy thành công. Client cần theo dõi operation đến trạng thái cuối.

### 7.3. Idempotency và concurrency control

Nếu client timeout và gửi lại cùng request, server nên trả về cùng deployment operation theo idempotency key, thay vì tạo một deployment khác. Cùng key nhưng payload khác cần bị từ chối.

Ngoài idempotency, cần concurrency control. Ví dụ, hai deployment production của cùng service có thể xung đột nếu chạy đồng thời. Server có thể dùng deployment lock, environment lease hoặc version precondition để bảo đảm thứ tự. Lock cần có timeout và recovery nếu worker chết.

### 7.4. Trạng thái và event contract

API nên phân biệt trạng thái operation với trạng thái runtime:

| Deployment state | Ý nghĩa |
|---|---|
| `accepted` | Request đã được tiếp nhận |
| `validating` | Đang kiểm tra artifact, policy và target |
| `waiting_for_approval` | Đang chờ người có thẩm quyền |
| `deploying` | Đang áp dụng thay đổi |
| `verifying` | Đang kiểm tra health và rollout |
| `succeeded` | Deployment đạt điều kiện hoàn tất |
| `failed` | Deployment không đạt điều kiện hoàn tất |
| `rolling_back` | Đang thực hiện rollback hoặc recovery |
| `cancelled` | Operation đã dừng theo quy tắc |

Event nên có `eventId`, `deploymentId`, `sequence`, `occurredAt`, `eventType`, actor, artifact digest và environment. Client có thể dùng polling, Server-Sent Events hoặc webhook đã xác thực để nhận cập nhật. Endpoint GET trạng thái vẫn cần tồn tại để khôi phục sau khi mất kết nối.

## 8. Tích hợp GitOps với IDP

IDP có thể giữ trải nghiệm self-service thống nhất trong khi GitOps đảm nhiệm reconcile. Developer không nhất thiết phải tự biết repository môi trường nằm ở đâu hoặc cách viết manifest chi tiết.

### 8.1. IDP tạo deployment intent

Một luồng thường gặp:

1. Developer chọn service, artifact và target environment trong portal.
2. IDP kiểm tra quyền, policy, artifact provenance và approval requirement.
3. IDP render cấu hình từ template/profile đã được version hóa.
4. IDP tạo pull request hoặc commit theo operating model.
5. Git provider trả commit/PR reference.
6. GitOps controller reconcile sau khi thay đổi được chấp nhận.
7. IDP lấy sync/health status và liên kết với deployment request.

### 8.2. Không để IDP và controller cùng sở hữu desired state

Nếu IDP ghi manifest trực tiếp và một pipeline khác cũng sửa cùng trường, hai hệ thống có thể ghi đè lẫn nhau. Cần xác định owner cho từng file/field hoặc một luồng duy nhất tạo thay đổi. Git là source of truth cho desired state trong mô hình GitOps; trạng thái hiển thị của IDP nên là projection từ commit và controller status.

### 8.3. API có thể là facade cho GitOps

Một endpoint như `POST /deployments` không nhất thiết phải push trực tiếp vào cluster. Nó có thể:

- Tạo pull request vào environment repository.
- Ghi desired state vào một branch được quản lý.
- Gửi yêu cầu promotion và chờ approval.
- Trả deployment ID liên kết đến PR, commit và reconciliation status.

Đây là mô hình kết hợp: API cung cấp trải nghiệm và contract; GitOps giữ cơ chế desired-state reconciliation. Cần nói rõ API trả về “request accepted”, “change merged” hay “runtime healthy” vì đó là các mốc khác nhau.

## 9. Hybrid model: dùng đúng cơ chế cho từng loại workload

Một IDP có thể hỗ trợ GitOps và deployment API cùng lúc nếu mỗi loại workload có operating model và owner rõ ràng. Không nên ép tất cả workload vào một cơ chế khi semantics triển khai khác nhau.

### 9.1. Ví dụ phân chia

| Workload | Mô hình có thể chọn | Lý do |
|---|---|---|
| Kubernetes service | GitOps | Declarative manifests, controller reconcile và drift management |
| Static web app trên CDN | Deployment API hoặc GitOps-backed config | Có thể cần invalidate cache, publish asset và kiểm tra propagation |
| VM-based legacy service | Deployment API/agent | Có thể cần orchestration, package install và health check theo host |
| Serverless function | Deployment API hoặc declarative GitOps provider | Phụ thuộc provider API, version và traffic routing |
| Database migration job | Deployment API/workflow | Cần sequencing, approval, lock và kết quả migration |
| Cluster/platform configuration | GitOps | Desired state lâu dài và review thay đổi hạ tầng |

### 9.2. Tránh hai hệ thống cùng điều khiển một resource

Hybrid không có nghĩa hai controller cùng quản lý một đối tượng. Ví dụ, nếu GitOps controller quản lý Deployment Kubernetes thì deployment API không nên trực tiếp sửa replica count hoặc image field của cùng resource mà không cập nhật desired state. Nếu API quản lý release của một serverless service, một GitOps controller khác không nên đồng thời ghi đè cùng version.

Mỗi resource hoặc field cần có một owner có thẩm quyền. Các hệ thống khác gửi intent đến owner đó hoặc cập nhật nguồn desired state qua contract được định nghĩa.

### 9.3. Chuẩn hóa trải nghiệm, không nhất thiết chuẩn hóa implementation

Developer có thể nhìn thấy cùng một giao diện: chọn artifact, môi trường, deployment profile, approval và status. Phía sau, IDP chọn GitOps adapter hoặc deployment API adapter theo workload type và operating model. Điều này giúp giảm cognitive load mà vẫn tôn trọng semantics riêng của runtime.

## 10. Promotion, approval và kiểm soát thay đổi

Phát hành phần mềm cần có quy tắc khác nhau theo môi trường và mức độ rủi ro. Development có thể tự động deploy khi CI pass; production có thể cần approval, maintenance window hoặc canary.

### 10.1. Promote cùng artifact

Build một artifact bất biến từ source revision, sau đó promote digest đó qua các môi trường. Không build lại ở mỗi môi trường nếu mục tiêu là kiểm chứng cùng một artifact. Cấu hình runtime có thể khác theo môi trường nhưng phải được quản lý và kiểm tra riêng.

### 10.2. Approval dựa trên policy

Policy có thể xét:

- Target environment và criticality của service.
- Artifact provenance, signature và vulnerability result.
- Test và quality gate đã hoàn tất.
- Change window hoặc change reference.
- Người yêu cầu và người phê duyệt có tách biệt không.
- Deployment strategy và blast radius.
- SLO/error budget và incident đang diễn ra.

Không nên yêu cầu approval thủ công cho mọi deployment nếu policy cho phép tự động hóa an toàn. Ngược lại, không nên bỏ qua approval production chỉ để giảm thời gian pipeline.

### 10.3. Progressive delivery

Với workload quan trọng, có thể dùng canary, blue/green hoặc rollout theo tỷ lệ. Cơ chế triển khai cần xác định metric đánh giá, thời gian quan sát và điều kiện tiếp tục/rollback.

Ví dụ, canary chỉ tăng traffic khi error rate và latency nằm trong ngưỡng đã định. Nếu telemetry không đủ hoặc metric không sẵn sàng, hệ thống nên dừng ở trạng thái chờ hoặc yêu cầu đánh giá thay vì tự động coi rollout thành công.

## 11. Rollback và recovery theo từng mô hình

Rollback cần được thiết kế trước khi deploy. Việc “quay lại version cũ” có thể đơn giản với stateless service nhưng nguy hiểm nếu database schema hoặc dữ liệu đã thay đổi.

### 11.1. Rollback trong GitOps

Một cách phổ biến là revert commit đã thay đổi desired state hoặc tạo commit mới tham chiếu artifact/config version trước. Controller sẽ reconcile về trạng thái mong muốn mới.

Ưu điểm là lịch sử vẫn thể hiện cả thay đổi và quyết định rollback. Không nên sửa lịch sử Git đã được chia sẻ hoặc force-push để che giấu thay đổi production. Với thay đổi cấu hình có migration, revert manifest không tự động đảo ngược migration dữ liệu.

### 11.2. Rollback qua deployment API

Deployment API có thể cung cấp endpoint hoặc action rollback, tham chiếu deployment trước hoặc artifact digest đã biết. API cần kiểm tra:

- Version trước còn được hỗ trợ và artifact còn tồn tại không.
- Configuration tương thích với version đó không.
- Schema/data migration có cho phép rollback không.
- Approval có cần thiết không.
- Health và traffic sau rollback được xác minh thế nào.

Rollback phải là operation có ID, audit và status riêng. Không chỉ trả HTTP success ngay khi lệnh rollback được gửi.

### 11.3. Roll-forward có thể an toàn hơn rollback

Nếu database migration đã phá vỡ tương thích ngược hoặc có dữ liệu mới, triển khai một bản sửa tiếp theo (roll-forward) có thể an toàn hơn quay về binary cũ. Thiết kế migration theo expand/contract giúp nhiều version ứng dụng cùng hoạt động trong giai đoạn chuyển đổi.

### 11.4. Phân biệt deploy success với application health

Runtime API chấp nhận manifest hoặc deployment service báo `succeeded` chưa chắc người dùng đã có trải nghiệm tốt. Cần xác minh readiness, error rate, latency, dependency health và các tín hiệu nghiệp vụ phù hợp sau khi rollout.

## 12. Bảo mật và phân quyền triển khai

Deployment là hành động có quyền thay đổi môi trường. Quyền cần được giới hạn theo service, environment và loại thao tác.

### 12.1. Identity và credential boundary

- Developer xác thực với IDP bằng danh tính cá nhân hoặc workload identity được hỗ trợ.
- CI dùng identity riêng cho build và publish artifact.
- GitOps controller dùng credential giới hạn theo repository và target environment.
- Deployment service/agent dùng workload identity có scope theo runtime và service.
- Không chia sẻ cluster-admin hoặc cloud-admin credential với project template hay developer workstation.

### 12.2. Authorization theo service và environment

Một actor có thể được phép deploy development nhưng không được deploy production. Policy cần kiểm tra service ownership, team membership, environment entitlement và approval context. Việc biết deployment ID hoặc repository URL không được xem là quyền truy cập.

### 12.3. Bảo vệ pipeline và GitOps repository

- Bảo vệ branch và yêu cầu review theo environment.
- Giới hạn ai được sửa controller config, source repo và environment repo.
- Kiểm tra artifact signature/provenance trước deploy.
- Không lưu secret plaintext trong Git hoặc deployment request.
- Giới hạn quyền controller theo namespace/cluster cần thiết.
- Bảo vệ webhook, token, runner và deployment API bằng authentication phù hợp.
- Ghi audit cho approval, merge, deploy, rollback và thay đổi policy.

### 12.4. Supply chain và artifact trust

Deployment system nên xác minh artifact đến từ pipeline và source revision được phép. Có thể kiểm tra signature, provenance attestation, scan result và policy trước khi chấp nhận deployment. Chỉ pin image digest mà không xác minh nguồn gốc chưa đủ để chứng minh artifact đáng tin cậy.

## 13. Quan sát trạng thái và drift

Developer cần biết request đã được tiếp nhận, thay đổi đã được áp dụng và ứng dụng đã sẵn sàng hay chưa. Các trạng thái này cần được phân biệt.

### 13.1. Các mốc cần theo dõi

| Mốc | Ý nghĩa |
|---|---|
| Request accepted | IDP/deployment service đã nhận yêu cầu |
| Change proposed | PR hoặc desired-state change đã được tạo |
| Change approved/merged | Thay đổi đã được chấp nhận theo quy trình |
| Reconciliation started | Controller bắt đầu đồng bộ |
| Runtime updated | Runtime đã nhận cấu hình/artifact mới |
| Rollout healthy | Điều kiện rollout và health đã đạt |
| Service verified | Kiểm tra sau deploy ở cấp ứng dụng hoàn tất |

Với GitOps, `Synced` và `Healthy` có thể là hai trạng thái khác nhau. Với deployment API, `request accepted` không đồng nghĩa `deployment succeeded`. UI cần giải thích trạng thái chờ và bước tiếp theo.

### 13.2. Drift detection

Trong GitOps, controller có thể phát hiện actual state khác desired state và tùy policy sẽ tự sửa hoặc cảnh báo. Không phải mọi drift đều nên tự động ghi đè; thay đổi khẩn cấp hoặc được thực hiện qua quy trình break-glass cần được điều tra và nhập lại vào source of truth.

Với deployment API, drift detection phải được cung cấp bởi deployment service, runtime controller hoặc một hệ thống quan sát riêng. Nếu API chỉ ghi nhận lệnh đã gửi mà không so sánh desired và actual state, nó không tự biết cấu hình có bị thay đổi ngoài luồng hay không.

### 13.3. Liên kết log, metric và trace

Mỗi deployment nên gắn các định danh:

- Service ID và environment.
- Source revision và artifact digest.
- Deployment ID hoặc Git commit/PR reference.
- Actor, approver và change reference.
- Runtime resource ID và rollout revision.
- Correlation ID cho log, metric và trace.

Những thông tin này giúp điều tra lỗi sau deploy và xác định thay đổi nào có thể liên quan đến incident.

## 14. Thiết kế adapter và contract dùng chung trong IDP

Nếu IDP hỗ trợ nhiều operating model, không nên để giao diện developer phụ thuộc vào từng công cụ triển khai. Có thể định nghĩa một deployment contract chung và adapter riêng cho GitOps hoặc API.

### 14.1. Deployment intent

Một intent chung có thể gồm:

```yaml
apiVersion: platform.example.io/v1
kind: DeploymentIntent
metadata:
  serviceId: orders-api
  requestedBy: team-order-platform
spec:
  environment: staging
  artifact:
    uri: registry.example.internal/orders-api
    digest: sha256:9b1d...e82a
    sourceRevision: 4a81c2d
  strategy: rolling-standard
  configurationRef: orders-api-staging-v12
  changeReference: CHG-2026-1042
```

Intent mô tả điều người dùng muốn đạt. Adapter quyết định cách thực thi theo operating model:

- GitOps adapter tạo hoặc cập nhật pull request/commit trong environment repository và liên kết controller status.
- API adapter gọi deployment service với idempotency key, theo dõi operation và trả trạng thái.

### 14.2. Output contract thống nhất

IDP có thể chuẩn hóa một số trường:

- `deploymentId` hoặc operation reference.
- `serviceId`, `environment` và artifact digest.
- `requestedAt`, `acceptedAt`, `completedAt`.
- `state` và `availableActions`.
- `changeReference` (PR/commit/API operation).
- `runtimeRevision` và health summary.
- `failureReason` cùng hướng dẫn khắc phục an toàn.

Các trường đặc thù như Git commit, controller sync status hoặc provider operation ID có thể nằm trong `details` theo adapter. Không nên giả vờ hai mô hình có cùng semantics nếu thực tế khác nhau.

### 14.3. Version hóa contract

Khi thay đổi API hoặc intent schema, cần có version, validation và compatibility test. Một adapter mới không được âm thầm đổi ý nghĩa `succeeded`, `rollback` hoặc `healthy`. Nếu một operating model không hỗ trợ action nào đó, contract cần thể hiện action đó không khả dụng.

## 15. Kiểm thử tích hợp trước khi đưa vào golden path

Deployment integration cần được kiểm thử không chỉ ở happy path mà cả khi hệ thống mất kết nối, quyền thay đổi hoặc rollout không đạt health.

### 15.1. Kiểm thử GitOps

- Commit hợp lệ được controller phát hiện và reconcile.
- Manifest sai schema hoặc policy bị chặn trước khi ảnh hưởng runtime.
- PR chưa được merge không làm thay đổi production desired state.
- Controller mất kết nối Git rồi tự phục hồi.
- Drift được phát hiện và xử lý theo policy.
- Secret reference được resolve mà không lộ secret.
- Rollback bằng commit mới tạo desired state hợp lệ.
- Controller không ghi đè resource ngoài phạm vi ownership.

### 15.2. Kiểm thử deployment API

- Request thiếu artifact digest hoặc environment không hợp lệ bị từ chối.
- Request lặp với cùng idempotency key không tạo deployment trùng.
- Timeout sau khi nhận request có thể truy vấn lại operation.
- Authorization và approval được kiểm tra ở server.
- Runtime provider lỗi tạm thời được retry theo policy.
- Rollout unhealthy kích hoạt stop/rollback hoặc manual review.
- Cancel và rollback được audit và có trạng thái cuối rõ ràng.
- Event lặp hoặc đến muộn không làm trạng thái lùi.

### 15.3. Kiểm thử promotion và recovery

- Cùng artifact digest được promote qua môi trường.
- Production approval không thể bị bỏ qua bằng cách gọi API trực tiếp.
- Deployment thất bại không để lại resource hoặc operation không có owner.
- Rollback được kiểm tra cùng schema/data migration.
- Deployment service hoặc controller restart có thể tiếp tục theo state đã lưu.

## 16. Đo lường chất lượng tích hợp triển khai

IDP nên đo cả thời gian phát hành, độ tin cậy và mức độ tự phục vụ. Chỉ số cần được phân tích theo workload, environment và operating model.

| Mục tiêu | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Deployment lead time | Thời gian từ artifact ready đến rollout healthy | Đo độ nhanh của luồng phát hành |
| Deployment success rate | Tỷ lệ deployment đạt điều kiện hoàn tất | Đo độ tin cậy của integration |
| Change failure rate | Tỷ lệ thay đổi gây rollback/incident | Đánh giá chất lượng phát hành |
| Recovery time | Thời gian khôi phục sau deployment failure | Đo khả năng rollback/recovery |
| Reconciliation latency | Thời gian từ commit/intent đến desired state được áp dụng | Đánh giá GitOps/controller hoặc adapter |
| Drift duration | Thời gian phát hiện và xử lý drift | Đánh giá kiểm soát actual state |
| Approval latency | Thời gian chờ phê duyệt theo environment | Tìm điểm nghẽn trong governance |
| Self-service completion | Tỷ lệ deployment hoàn tất không cần can thiệp thủ công | Đánh giá trải nghiệm IDP |
| Policy rejection rate | Tỷ lệ request bị chặn theo reason code | Phát hiện form, policy hoặc nhu cầu chưa được hỗ trợ |
| Deployment support tickets | Ticket liên quan đến deploy trên mỗi số deployment | Đánh giá chất lượng tài liệu và tích hợp |

Không nên so sánh trực tiếp GitOps với API bằng một con số duy nhất nếu workload và quy trình approval khác nhau. Hãy phân tích cùng điều kiện, loại service và mức criticality. Một deployment có approval lâu hơn không nhất thiết là integration kém; có thể đó là kiểm soát cần thiết cho production.

## 17. Những sai lầm thường gặp

- **Chọn GitOps chỉ vì đang dùng Kubernetes:** cần xem xét ownership, review, controller, drift và năng lực vận hành thực tế.
- **Gọi deployment API trực tiếp từ browser với quyền rộng:** làm lộ credential và bỏ qua policy tập trung. Hãy dùng backend/identity có scope.
- **Nhầm API accepted với deployment succeeded:** request được tiếp nhận chưa có nghĩa runtime healthy. Theo dõi operation đến khi xác minh xong.
- **Dùng Git làm nơi chứa secret plaintext:** repository có thể bị sao chép rộng. Dùng secret manager hoặc cơ chế mã hóa được quản lý.
- **Để nhiều hệ thống cùng sửa desired state:** gây ghi đè và drift. Xác định một owner có thẩm quyền cho từng resource/field.
- **Build lại artifact ở từng môi trường:** tạo khác biệt giữa staging và production. Promote cùng artifact bất biến.
- **Chỉ kiểm tra controller sync:** manifest được áp dụng không đồng nghĩa ứng dụng hoạt động tốt. Kiểm tra health và SLO sau deploy.
- **Không quản lý concurrency:** hai deployment đồng thời có thể ghi đè nhau. Dùng lock hoặc precondition có thời hạn.
- **Rollback mà bỏ qua data migration:** binary cũ có thể không tương thích schema mới. Thiết kế migration và recovery cùng nhau.
- **Không có drift management trong API model:** actual state có thể khác điều API từng triển khai. Bổ sung reconcile hoặc kiểm tra định kỳ.
- **Tạo hybrid nhưng không phân định ownership:** GitOps và API cùng quản lý một resource. Chỉ định một nguồn có thẩm quyền.
- **Không liên kết deployment với artifact và source revision:** khó điều tra incident và tái lập release. Ghi digest, commit và deployment ID.

## 18. Checklist tích hợp GitOps hoặc deployment API

Trước khi công bố một golden path triển khai, hãy xác nhận:

- [ ] Operating model xác định rõ application owner, platform owner và người phê duyệt.
- [ ] Desired state và actual state có nguồn sự thật cùng owner rõ ràng.
- [ ] Đã chọn GitOps, deployment API hoặc hybrid theo loại workload và nhu cầu vận hành.
- [ ] GitOps controller hoặc deployment service có identity và quyền giới hạn.
- [ ] Artifact được build, scan, xác minh provenance và tham chiếu bằng version/digest bất biến.
- [ ] Promotion qua môi trường dùng cùng artifact và có policy phù hợp.
- [ ] GitOps repository có branch protection, review và secret handling an toàn.
- [ ] Deployment API có schema, authorization, idempotency, concurrency control và async status.
- [ ] API accepted, change merged, runtime updated và service healthy được phân biệt.
- [ ] Có health verification, progressive delivery hoặc rollout strategy phù hợp.
- [ ] Rollback/recovery đã được định nghĩa cùng rủi ro data/schema migration.
- [ ] Drift được phát hiện và xử lý theo policy.
- [ ] Log, metric, trace liên kết được service, artifact, commit và deployment ID.
- [ ] Hybrid model không để hai controller cùng sở hữu một resource hoặc field.
- [ ] Có kiểm thử failure, timeout, duplicate request, controller restart và permission boundary.
- [ ] Có dashboard, runbook, owner và chỉ số deployment/recovery.

Tích hợp GitOps hoặc deployment API hiệu quả khi cơ chế triển khai phản ánh đúng cách tổ chức phân chia trách nhiệm. GitOps cung cấp desired-state reconciliation và lịch sử thay đổi có review; deployment API cung cấp giao diện điều phối và contract thống nhất cho nhiều runtime. IDP có thể kết hợp cả hai, miễn mỗi tài nguyên có một nguồn trạng thái có thẩm quyền, quyền triển khai được giới hạn và kết quả được xác minh đến cấp ứng dụng. Khi đó, lập trình viên có một lộ trình phát hành rõ ràng, còn đội nền tảng duy trì được bảo mật, khả năng quan sát và độ tin cậy trong vận hành.
