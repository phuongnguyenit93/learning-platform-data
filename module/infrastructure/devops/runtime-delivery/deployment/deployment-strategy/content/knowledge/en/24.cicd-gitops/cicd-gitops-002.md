# Phân biệt pipeline điều phối với bộ điều khiển duy trì trạng thái mong muốn

> **Chương:** CI/CD và GitOps  
> **Học phần:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — so sánh Recreate, Rolling Update, Blue-Green và Canary theo downtime, tài nguyên và mức rủi ro; thực hành chuyển lưu lượng, kiểm tra sức khỏe, quan sát bản phát hành, bảo đảm tương thích dữ liệu và rollback trên Kubernetes hoặc cloud.

Trong một quy trình phát hành hiện đại, CI/CD pipeline và GitOps controller có thể cùng tham gia triển khai một ứng dụng nhưng đảm nhiệm hai loại công việc khác nhau. Pipeline điều phối một chuỗi bước có điểm bắt đầu và kết thúc: build, test, scan, ký artifact, xin approval, cập nhật cấu hình hoặc gọi một hệ thống khác. GitOps controller chạy liên tục: đọc trạng thái mong muốn từ nguồn khai báo, quan sát trạng thái thực tế trong cluster, so sánh hai bên rồi áp dụng thay đổi để đưa hệ thống về trạng thái mong muốn.

Sự khác biệt cốt lõi nằm ở cơ chế vận hành. Pipeline thường thực hiện một workflow theo sự kiện hoặc lịch chạy. Controller duy trì một vòng lặp reconciliation (đối soát và hội tụ) trong suốt vòng đời workload. Pipeline có thể tạo ra revision mới trong Git; GitOps controller phát hiện revision đó và đồng bộ xuống cluster. Kubernetes controller tiếp tục quản lý các object runtime như Deployment, ReplicaSet và Pod. Các controller chuyên dụng khác có thể điều khiển Canary, Blue-Green hoặc tự động scale.

Không phải mọi tổ chức đều cần tách hai hệ thống. Một pipeline có thể trực tiếp deploy bằng Helm hoặc `kubectl`; một nền tảng GitOps có thể tự động hóa promotion. Điều quan trọng là xác định rõ ai sở hữu desired state, ai được phép sửa live state, cơ chế retry/rollback nằm ở đâu và cách ngăn hai bộ điều khiển ghi đè lẫn nhau.

Sau bài học, người học có thể:

- Phân biệt CI, CD pipeline, GitOps controller và Kubernetes workload controller.
- Giải thích desired state, live state và vòng lặp reconciliation.
- Phân biệt push-based deployment với pull-based GitOps.
- Thiết kế source of truth và quyền sở hữu field/resource để tránh controller conflict.
- Kết hợp pipeline build artifact với GitOps promotion theo environment.
- Quản lý drift, sync failure, retry, health check và progressive delivery.
- Rollback bằng cách sửa desired state có kiểm soát và hiểu giới hạn của Git revert.
- Bảo vệ Git repository, cluster credentials, secret và audit trail.
- Diễn tập CI/CD + GitOps trên Kubernetes hoặc cloud.

## 1. Pipeline điều phối và controller duy trì trạng thái khác nhau thế nào?

### 1.1. CI/CD pipeline là workflow có trình tự

Pipeline thường được kích hoạt bởi commit, pull request, tag, lịch chạy hoặc thao tác được phê duyệt. Nó thực hiện một chuỗi bước được định nghĩa trước, ví dụ:

1. Checkout source code.
2. Build binary/container image.
3. Chạy unit, integration và contract test.
4. Scan dependency, image và policy.
5. Ký artifact và tạo provenance.
6. Publish artifact vào registry.
7. Tạo pull request cập nhật image digest trong environment repository.
8. Chờ review/approval.
9. Gửi thông báo hoặc gọi bước post-deploy verification.

Pipeline có thể giữ trạng thái workflow: bước nào thành công, bước nào thất bại, approval nào đang chờ, retry nào đã chạy. Khi workflow kết thúc, pipeline thường dừng. Nếu ai đó sửa một Deployment trực tiếp sau đó, pipeline không nhất thiết phát hiện hoặc sửa lại trừ khi có một workflow khác chạy.

### 1.2. Controller duy trì desired state bằng reconciliation loop

Controller liên tục quan sát một hoặc nhiều nguồn trạng thái. Với GitOps controller, nguồn desired state thường là Git repository, Helm chart hoặc artifact khai báo khác. Controller so sánh nội dung mong muốn với object trong cluster rồi áp dụng thay đổi.

Vòng lặp khái niệm:

1. Đọc revision mong muốn từ source of truth.
2. Render manifests/chart/kustomize overlays.
3. Đọc live state từ Kubernetes API.
4. Tính diff giữa desired state và live state theo ownership policy.
5. Apply thay đổi được phép.
6. Theo dõi health/sync status và chờ controller con hội tụ.
7. Lặp lại khi có commit mới, live drift hoặc retry event.

Nếu một người sửa replicas trực tiếp bằng `kubectl scale` trong khi Git vẫn khai báo replicas cũ, GitOps controller có thể đưa replicas trở lại giá trị trong Git. Đây là hành vi tự sửa drift, không phải pipeline chạy lại.

### 1.3. Kubernetes cũng có controller riêng

GitOps controller không trực tiếp tạo mọi Pod theo cách thủ công. Nó thường apply một object mong muốn như Deployment. Deployment controller quan sát Deployment và ReplicaSet; ReplicaSet controller duy trì số Pod; scheduler chọn node; kubelet chạy container và health probe.

Các controller khác có thể quản lý HPA, Ingress, Certificate, Rollout hoặc custom resource. Vì vậy, một cluster có nhiều vòng lặp reconciliation lồng nhau. Cần hiểu object nào do controller nào sở hữu.

### 1.4. Bảng so sánh

| Tiêu chí | CI/CD pipeline | GitOps controller | Kubernetes workload controller |
|---|---|---|---|
| Cách chạy | Workflow theo sự kiện/lịch/thao tác | Liên tục hoặc theo chu kỳ/event reconciliation | Liên tục dựa trên object trong API |
| Mục tiêu | Hoàn thành chuỗi build/test/approval/deploy | Giữ live state hội tụ với desired state trong source | Duy trì trạng thái workload như replica, Pod và rollout |
| Nguồn đầu vào | Source, pipeline config, artifact, approval | Git/chart/manifest và live cluster | Kubernetes API objects và trạng thái cluster |
| Hành động điển hình | Build, test, scan, ký, publish, mở PR, gọi API | Render, diff, apply, detect drift, retry sync | Tạo ReplicaSet/Pod, thay thế Pod, duy trì replica |
| Khi workflow kết thúc | Thường kết thúc và lưu kết quả | Tiếp tục theo dõi desired/live state | Tiếp tục chạy khi controller hoạt động |
| Drift ngoài pipeline | Không tự phát hiện nếu không có bước riêng | Có thể phát hiện và reconcile | Reconcile theo spec của object mà nó quản lý |
| Quyền truy cập | Runner thường cần quyền build/publish và có thể cần quyền deploy | Controller cần đọc source và quyền apply resource trong cluster | Controller dùng quyền Kubernetes API được cấp |
| Ví dụ | GitHub Actions, GitLab CI, Jenkins, Azure Pipelines | Argo CD, Flux | Deployment controller, ReplicaSet controller, HPA controller |

Tên công cụ chỉ là ví dụ. Một sản phẩm có thể cung cấp cả pipeline lẫn controller, nhưng vai trò logic vẫn cần phân biệt.

## 2. Desired state, live state và source of truth

### 2.1. Desired state

Desired state mô tả trạng thái hệ thống cần đạt. Trong Kubernetes, nó có thể gồm:

- Deployment cần có bao nhiêu replica.
- Container image digest nào được chạy.
- ConfigMap/Secret reference nào được mount.
- Service/Ingress route tới workload nào.
- Resource request/limit và probe.
- HPA, NetworkPolicy, ServiceAccount và các policy liên quan.

Trong GitOps, desired state thường được lưu bằng manifest declarative, Helm values hoặc Kustomize overlay trong Git. Commit/revision xác định phiên bản khai báo đã được review.

### 2.2. Live state

Live state là trạng thái hiện có trong cluster hoặc cloud:

- Deployment đang có spec nào.
- ReplicaSet/Pod thực tế đang chạy image nào.
- Pod nào Ready, Pending, CrashLoop hoặc Terminating.
- Ingress/LB đang route tới endpoint nào.
- Config/secret reference hiện tại.
- Replica count thực tế, event và condition của resource.

Live state có thể khác desired state vì rollout chưa xong, controller đang retry, người vận hành sửa tay, autoscaler thay đổi replica hoặc một admission webhook mutate object.

### 2.3. Source of truth

Source of truth là nơi được tổ chức công nhận để xác định desired state. Với GitOps, đó thường là repository branch/tag được bảo vệ hoặc một release artifact khai báo bất biến.

Không nên có hai nguồn cùng tuyên bố là nguồn chuẩn cho cùng một field. Ví dụ:

- Git khai báo `replicas: 4`.
- Một script pipeline chạy `kubectl scale --replicas=6`.
- GitOps controller lại đưa về 4.
- HPA cũng điều chỉnh replica theo CPU.

Đây là xung đột ownership nếu chưa thiết kế rõ. Có thể để HPA sở hữu `spec.replicas` trong runtime, còn Git khai báo min/max và target utilization. Cần cấu hình diff/ignore/field ownership phù hợp với controller đang dùng.

### 2.4. Desired state không phải snapshot của mọi runtime value

Một số giá trị runtime được sinh tự động: Pod IP, status, resourceVersion, timestamp, node assignment hoặc replica do HPA điều khiển. Không đưa những giá trị này vào Git như desired state nếu chúng thuộc quyền quản lý của cluster controller.

Git nên lưu cấu hình declarative có ý nghĩa và ổn định. Controller theo dõi status/observed state để đánh giá hội tụ.

## 3. Vòng lặp reconciliation

### 3.1. Sơ đồ tổng quát

```mermaid
flowchart TD
    A[Git commit / desired revision] --> B[GitOps controller fetch source]
    B --> C[Render manifests]
    C --> D[Read live state from cluster]
    D --> E[Compute diff and ownership]
    E --> F{Drift or new revision?}
    F -->|Yes| G[Apply permitted changes]
    F -->|No| H[Report in sync]
    G --> I[Kubernetes controllers reconcile]
    I --> J[Observe health and status]
    J --> K{Converged and healthy?}
    K -->|Yes| H
    K -->|No| L[Report degraded / retry / alert]
    L --> D
    H --> D
```

Sơ đồ mô tả một vòng lặp đơn giản. Thực tế controller có thể dùng event queue, watch API, polling, retry backoff và cache. Reconciliation thường là eventual consistency: desired state không nhất thiết xuất hiện ngay lập tức trong live state.

### 3.2. Idempotency

Một reconcile operation nên idempotent: chạy nhiều lần với cùng desired state không tạo thêm side effect ngoài ý muốn. Apply một Deployment spec giống nhau nhiều lần không nên tạo thêm Deployment khác hoặc lặp migration dữ liệu.

Đừng đặt một tác vụ destructive như `DROP TABLE` trong hook được gọi lại mỗi lần reconcile nếu không có cơ chế one-shot/idempotency. Controller có thể retry sau timeout dù thao tác trước đó đã thực hiện một phần.

### 3.3. Retry và eventual convergence

Nếu cluster API tạm thời unavailable, controller có thể retry. Nếu registry hoặc Git không truy cập được, controller có thể giữ live state hiện tại và báo source error. Nếu manifest sai schema, reconcile có thể fail lặp lại cho tới khi commit được sửa.

Retry không có nghĩa mọi lỗi tự hết. Cần phân loại:

- Transient: network timeout, API throttling, registry tạm unavailable.
- Configuration error: YAML/schema sai, resource reference không tồn tại.
- Authorization error: controller không có quyền apply resource.
- Health failure: resource đã apply nhưng workload không Ready.
- Conflict: field bị nhiều controller hoặc actor cùng quản lý.

Mỗi loại cần message, alert và runbook phù hợp.

### 3.4. Reconcile status khác application health

`Synced` có thể chỉ có nghĩa live spec khớp desired spec; nó không tự chứng minh user request thành công. Deployment có thể được apply thành công nhưng Pod CrashLoop. Ngược lại, một service có thể đang phục vụ traffic trong lúc controller tạm thời mất kết nối Git.

Theo dõi riêng:

- Source fetch/render status.
- Sync/reconcile status.
- Kubernetes resource health.
- Application SLI/SLO và business outcome.
- Release promotion status.

Không dùng một badge `Healthy` hoặc `Synced` thay cho toàn bộ các lớp kiểm tra.

## 4. Push-based pipeline và pull-based GitOps

### 4.1. Push-based deployment

Trong mô hình push, pipeline runner có quyền truy cập cluster hoặc cloud API và trực tiếp apply release:

```mermaid
flowchart LR
    A[Source commit] --> B[CI build/test/scan]
    B --> C[Publish artifact]
    C --> D[CD runner]
    D --> E[Cluster API]
    E --> F[Workload controllers]
```

Ưu điểm:

- Luồng build và deploy nằm trong một workflow dễ nhìn.
- Có thể triển khai đơn giản cho môi trường nhỏ.
- Pipeline có thể truyền kết quả test/approval trực tiếp vào deploy step.

Điểm cần quản lý:

- Runner cần credential có quyền ghi vào cluster.
- Credential production xuất hiện trong execution context của CI.
- Runner network cần truy cập control plane.
- Pipeline kết thúc thì không tự tiếp tục sửa drift trừ khi có workflow khác.
- Nếu có nhiều pipeline cùng deploy một resource, dễ race hoặc ghi đè.

### 4.2. Pull-based GitOps

Trong mô hình pull, controller chạy gần cluster, chủ động đọc desired state từ repository/registry rồi apply vào cluster:

```mermaid
flowchart LR
    A[Source commit] --> B[CI build/test/scan]
    B --> C[Publish immutable artifact]
    C --> D[Update environment Git repository]
    D --> E[GitOps controller pulls revision]
    E --> F[Cluster API]
    F --> G[Kubernetes controllers]
```

Ưu điểm:

- CI runner không nhất thiết cần quyền ghi trực tiếp vào production cluster.
- Controller có thể chạy trong network nội bộ và chỉ cần quyền đọc Git cùng quyền apply trong cluster.
- Desired state có lịch sử review/diff trong Git.
- Drift có thể được phát hiện và sửa liên tục.
- Có thể quản lý nhiều cluster bằng cấu trúc repository/target có kiểm soát.

Điểm cần quản lý:

- Cần vận hành controller, source connectivity và quyền truy cập Git.
- Thay đổi có thể hội tụ trễ theo polling/event/retry.
- Một commit sai có thể liên tục được controller áp dụng cho tới khi sửa desired state.
- Cần thiết kế bootstrap, repository layout, promotion và rollback.
- Controller có quyền cluster vẫn là thành phần có đặc quyền cao và cần hardening.

### 4.3. Pull không có nghĩa controller tự chọn release

GitOps controller thường áp dụng revision đã được khai báo trong source. CI hoặc release automation vẫn có thể quyết định artifact digest nào được promote, tạo PR và chờ approval. Controller không thay thế trách nhiệm kiểm thử, ký artifact hoặc xác nhận release phù hợp.

### 4.4. Hybrid model

Mô hình phổ biến là:

- CI build/test/scan/sign và publish image.
- Release pipeline cập nhật image digest trong environment repository qua PR.
- Reviewer hoặc policy gate phê duyệt PR.
- GitOps controller đọc commit đã merge và sync vào cluster.
- Kubernetes controllers triển khai workload.
- Monitoring/quality gate đánh giá kết quả và có thể yêu cầu tạo PR rollback.

Pipeline điều phối thay đổi desired state; GitOps controller duy trì desired state trong cluster. Mỗi thành phần có nhiệm vụ và quyền riêng.

## 5. Ranh giới trách nhiệm giữa các controller

### 5.1. GitOps controller quản lý resource khai báo

GitOps controller có thể quản lý Deployment, Service, ConfigMap, Ingress, HPA và custom resources theo source. Nó apply desired spec và quan sát sync/health.

### 5.2. Deployment controller quản lý rollout cơ bản

Khi Deployment spec thay đổi image hoặc Pod template, Deployment controller tạo ReplicaSet mới và điều chỉnh replica theo strategy. ReplicaSet controller duy trì số Pod mong muốn. Kubelet và runtime thực thi container.

### 5.3. Progressive delivery controller quản lý traffic/rollout nâng cao

Rolling Update cơ bản được Kubernetes Deployment hỗ trợ. Canary/Blue-Green có thể cần controller hoặc platform hỗ trợ thêm để điều phối traffic, analysis và promotion, ví dụ Argo Rollouts hoặc Flagger cùng ingress/service mesh phù hợp.

GitOps controller có thể apply một custom resource `Rollout` hoặc `Canary`; controller chuyên dụng mới thực hiện các bước progressive delivery. Không giả định việc sync manifest đồng nghĩa traffic đã được chuyển.

### 5.4. HPA và autoscaling controller

HPA điều chỉnh replica theo metric. Nếu GitOps liên tục ghi đè `spec.replicas` trong khi HPA sở hữu field đó, hai controller có thể tạo dao động. Cấu hình ownership/ignore differences đúng theo công cụ và khai báo min/max trong HPA.

### 5.5. Bảng ownership

| Resource/field | Owner thường gặp | Vai trò của GitOps |
|---|---|---|
| Deployment Pod template/image | GitOps desired state | Apply revision đã review |
| Deployment rollout status | Deployment controller | Quan sát status, không tự ghi status |
| ReplicaSet/Pod lifecycle | Kubernetes controllers | Thường không khai báo trực tiếp từng Pod |
| `spec.replicas` khi có HPA | HPA/runtime scaling policy | Không tranh quyền ghi field nếu HPA quản lý |
| Ingress/Service desired routing | GitOps hoặc traffic controller tùy thiết kế | Quản lý policy hoặc resource nền |
| Canary weight/analysis step | Progressive delivery controller | Apply Rollout/Canary spec và theo dõi |
| Secret value | Secret manager/external secret controller | Quản lý reference/policy, không commit value |
| ConfigMap revision | GitOps/config source | Apply immutable revision đã pin |
| Live status/conditions | Controller tương ứng | Read/observe |

Ownership phải được ghi rõ trong architecture/runbook. Một field chỉ nên có một nguồn quản lý có thẩm quyền tại một thời điểm.

## 6. Thiết kế Git repository cho GitOps

### 6.1. Cấu trúc repository theo ứng dụng và môi trường

Một cách tổ chức thường gặp:

```text
platform-config/
  apps/
    checkout-api/
      base/
        deployment.yaml
        service.yaml
        hpa.yaml
      overlays/
        dev/
          kustomization.yaml
        staging/
          kustomization.yaml
        production/
          kustomization.yaml
  clusters/
    dev-cluster/
      apps.yaml
    staging-cluster/
      apps.yaml
    production-cluster/
      apps.yaml
```

Có thể dùng một repository cho platform và application config hoặc tách repo theo trust boundary, team và quyền truy cập. Không có layout duy nhất đúng cho mọi tổ chức.

### 6.2. Base và overlay

Base chứa cấu hình chung. Overlay chứa khác biệt có chủ đích theo environment/cluster như replica, resource limits, domain, policy và secret reference. Tránh copy toàn bộ manifest giữa môi trường vì dễ tạo drift.

### 6.3. Pin artifact bằng digest

Trong desired state, ưu tiên image digest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.test/checkout@sha256:REPLACE_WITH_VERIFIED_DIGEST
          ports:
            - name: http
              containerPort: 8080
```

Digest placeholder cần được thay bằng digest thực từ registry. Mutable tag có thể trỏ tới image khác sau khi commit; controller có thể thấy spec không đổi dù nội dung artifact đã thay đổi. Pin digest giúp release có thể tái lập.

### 6.4. Promotion giữa môi trường

Một luồng promotion có kiểm soát:

1. CI build artifact một lần và publish digest.
2. Dev environment repository cập nhật digest.
3. Test và health gate chạy trên dev.
4. Pipeline mở PR promote cùng digest sang staging.
5. Sau staging validation/approval, mở PR sang production.
6. GitOps controller sync commit production.
7. Quan sát rollout và business SLI.

Không rebuild artifact khác nhau cho từng môi trường nếu không có lý do được kiểm soát. Cấu hình environment-specific có thể khác nhưng phải được version hóa và review.

### 6.5. Branch promotion và commit promotion

Có thể dùng branch riêng cho từng environment hoặc một branch chính với folder overlay. Chọn mô hình sao cho:

- Có diff rõ ràng giữa environment.
- Không thể promote nhầm digest hoặc config.
- Approval và protection rule gắn đúng environment.
- Có lịch sử commit để rollback.
- Controller theo dõi đúng branch/path/revision.

Không dùng force-push hoặc sửa lịch sử đã được deploy nếu cần audit và reproducibility. Ưu tiên commit revert hoặc commit sửa mới.

## 7. GitOps sync, drift detection và self-heal

### 7.1. Drift là gì?

Drift xảy ra khi live state khác desired state. Ví dụ:

- Người vận hành sửa replicas hoặc image trực tiếp trong cluster.
- Một pipeline khác apply manifest khác.
- Admission webhook mutate field.
- HPA thay replica count.
- Một operator cập nhật status hoặc field thuộc quyền của nó.
- Secret/config controller cập nhật resource từ external provider.

Không phải mọi diff đều là lỗi. Phải phân biệt drift ngoài ý muốn với runtime field được controller khác quản lý.

### 7.2. Self-heal

Nếu policy bật self-heal, GitOps controller có thể tự apply desired state khi phát hiện drift. Điều này giúp khôi phục cấu hình chuẩn, nhưng có thể ghi đè thao tác khẩn cấp hoặc thay đổi do controller khác tạo ra nếu ownership chưa rõ.

Trước khi bật self-heal cho production:

- Xác định field/resource do GitOps sở hữu.
- Khai báo ignore/diff rule cho field được controller khác quản lý.
- Có quy trình break-glass và ghi nhận thay đổi khẩn cấp vào Git.
- Test hành vi khi admission webhook/HPA/operator mutate object.
- Theo dõi audit log và sync event.

### 7.3. Auto-sync

Auto-sync cho phép controller tự apply revision mới sau khi source thay đổi. Auto-sync không đồng nghĩa tự promotion giữa mọi môi trường. Việc commit nào được merge vào branch/path mà controller theo dõi vẫn do governance/pipeline quyết định.

Có thể bật auto-sync ở dev/staging nhưng yêu cầu approval hoặc sync window ở production. Cách cấu hình cụ thể tùy GitOps product.

### 7.4. Prune và deletion

Nếu bật prune, resource không còn trong desired source có thể bị controller xóa. Đây là hành vi mạnh và cần policy rõ:

- Tách resource có lifecycle riêng hoặc stateful data.
- Dùng retention/finalizer/protection phù hợp.
- Review diff có resource deletion trước khi sync production.
- Không để một lỗi path/overlay khiến hàng loạt resource biến mất.
- Với PVC/database, không giả định xóa manifest luôn an toàn.

### 7.5. Ignore differences có kiểm soát

Một số field có thể thay đổi hợp lệ do controller khác. Ignore diff chỉ nên áp dụng cho đúng field và resource; ignore quá rộng che drift thực sự. Ghi rõ owner của field và lý do ignore trong repository/runbook.

## 8. CI/CD pipeline tích hợp GitOps

### 8.1. Pipeline build và publish

CI nên:

- Build từ commit xác định.
- Chạy test và scan.
- Tạo image bất biến.
- Ký artifact/provenance nếu quy trình yêu cầu.
- Publish vào registry.
- Xuất digest và metadata build.

Pipeline không nên đẩy một tag mutable vào production mà không xác định artifact thực tế.

### 8.2. Pipeline cập nhật desired state

Sau khi artifact đạt gate, automation có thể:

- Tạo commit/PR cập nhật digest trong environment repository.
- Cập nhật chart version hoặc values.
- Thêm release metadata/change ID.
- Chạy config/schema validation.
- Đính kèm test/scan evidence vào PR.
- Chờ approval theo environment policy.

Pipeline chỉ cần quyền ghi vào repository branch/PR theo policy; nó không nhất thiết cần quyền cluster-admin.

### 8.3. GitOps controller sync

Sau khi commit được merge, controller:

- Fetch revision đã cấu hình.
- Render manifests/chart.
- Kiểm tra diff và policy.
- Apply resource được phép.
- Theo dõi sync/health và retry.
- Báo status về dashboard/notification.

### 8.4. Post-deploy verification

Pipeline hoặc release orchestrator có thể đợi controller sync và rollout health, sau đó chạy smoke test, synthetic transaction và business metric gate. Nếu gate fail, automation tạo PR revert hoặc gọi quy trình rollback được phê duyệt.

Không nên để pipeline và GitOps controller cùng sửa một resource trong lúc rollout. Pipeline có thể chờ/đánh giá, nhưng Git nên tiếp tục là nguồn desired state nếu cluster đang theo GitOps.

### 8.5. Ví dụ pipeline khái niệm

```yaml
stages:
  - build
  - test
  - scan
  - publish
  - update-desired-state
  - verify

publish:
  script:
    - build-container
    - push-image
    - resolve-image-digest

update-desired-state:
  script:
    - validate-environment-config
    - open-pull-request-with-image-digest
  rules:
    - if: release_checks_passed

verify:
  script:
    - wait-for-gitops-sync
    - wait-for-workload-health
    - run-smoke-and-business-checks
```

Đây là pseudoconfiguration để minh họa trách nhiệm, không phải cú pháp CI của một nhà cung cấp cụ thể. Các lệnh placeholder phải được thay bằng action/script đã kiểm chứng.

## 9. GitOps và chiến lược triển khai

GitOps quản lý desired state; chiến lược rollout quyết định cách workload/traffic chuyển từ version cũ sang mới. Hai khái niệm liên quan nhưng không đồng nghĩa.

### 9.1. Recreate

GitOps controller cập nhật Deployment strategy hoặc apply resource mới theo cấu hình Recreate. Deployment controller dừng Pod cũ rồi tạo Pod mới theo semantics của strategy. GitOps theo dõi spec và health nhưng không tự loại bỏ downtime.

Gate trước sync cần xác minh maintenance window, capacity, migration compatibility và readiness. Nếu rollout thất bại, revert desired image/config revision chỉ an toàn khi binary cũ tương thích với schema/data hiện tại.

### 9.2. Rolling Update

GitOps apply Pod template mới. Deployment controller thực hiện Rolling Update dựa trên `maxSurge`, `maxUnavailable`, readiness và progress deadline.

GitOps controller không tự thay thế chức năng của Deployment controller. Nó có thể báo health/degraded khi rollout không hội tụ, nhưng quyết định rollback cần policy rõ. Theo dõi cohort Pod cũ/mới, version label và SLO trong khi rollout.

### 9.3. Blue-Green

Git repository có thể khai báo hai Deployment/Service (blue/green) và route resource. Một controller hoặc pipeline có thể cập nhật route sau khi green đạt health gate. Khi dùng progressive delivery controller, GitOps quản lý custom resource còn rollout controller điều phối traffic.

Không chỉ đổi manifest route rồi coi cutover đã hoàn tất. Kiểm tra endpoint, active connection, session drain, database compatibility và rollback window.

### 9.4. Canary

GitOps apply Rollout/Canary resource hoặc service routing policy. Controller chuyên dụng chia traffic theo các bước, chạy analysis và pause/promotion theo policy. CI/CD có thể tạo release revision, còn analysis controller đánh giá metric.

Một số nền tảng dùng weighted routing qua service mesh/Ingress; một số dùng replica-based approximation. Tỷ lệ Pod không nhất thiết bằng tỷ lệ request, đặc biệt với HTTP/2 và long-lived connection.

### 9.5. Bảng phân công

| Chiến lược | GitOps controller | Workload/traffic controller | Pipeline/release gate |
|---|---|---|---|
| Recreate | Apply desired Deployment | Dừng/tạo Pod theo strategy | Preflight, approval, post-deploy verify |
| Rolling Update | Apply Pod template mới | Deployment/ReplicaSet controller thay Pod | Đánh giá SLO/cohort, pause hoặc revert desired state |
| Blue-Green | Apply hai màu và route policy | Rollout/Ingress/mesh controller chuyển traffic | Health gate, approval cutover, rollback decision |
| Canary | Apply Rollout/Canary và analysis config | Progressive delivery controller chia traffic | Tạo revision, kiểm tra evidence, approval hoặc automation theo policy |

## 10. Rollback trong GitOps

### 10.1. Rollback bằng cách sửa desired state

Nếu release mới được khai báo bằng commit cập nhật image digest/config revision, rollback thường là tạo commit mới khôi phục desired state về revision đã biết là tốt. GitOps controller đọc commit mới và reconcile cluster về trạng thái đó.

Không nên chỉ chạy `kubectl set image` để rollback trong khi Git vẫn khai báo image mới. Controller có thể phát hiện drift và đưa image mới trở lại. Nếu cần break-glass, ghi nhận thay đổi và ngay sau đó cập nhật source of truth hoặc tạm dừng reconciliation theo runbook.

### 10.2. Git revert không tự giải quyết mọi rollback

Revert commit chỉ đổi desired manifest. Nó không tự:

- Hoàn tác database migration.
- Xóa message đã publish.
- Thu hồi credential đã lộ.
- Đảo side effect đã commit.
- Khôi phục dữ liệu đã bị xóa.
- Đảm bảo version cũ tương thích schema mới.
- Chuyển traffic/session nếu routing resource thuộc hệ thống khác.

Rollback cần đánh giá binary, config, secret, schema, data, message và routing riêng.

### 10.3. Roll-forward

Nếu version cũ không tương thích schema hoặc dữ liệu mới, tạo commit desired state cho bản sửa tiếp theo. Pipeline kiểm tra/test/approval; GitOps controller reconcile revision mới. Không ép Git revert nếu điều đó đưa cluster về trạng thái không thể chạy.

### 10.4. Sync failure sau revert

Nếu revert commit nhưng controller không sync được vì registry unavailable, manifest sai hoặc permission lỗi, live state có thể vẫn chạy candidate. Theo dõi controller sync status và cluster runtime; không tuyên bố rollback hoàn tất chỉ vì PR revert đã merge.

### 10.5. Git history và audit

Ưu tiên commit mới/revert commit thay vì force-push xóa lịch sử. Giữ release ID, artifact digest, approval và rollback reason để điều tra. Repository protection và audit log phải đủ để biết ai thay đổi desired state.

## 11. Conflict giữa pipeline, GitOps và runtime controller

### 11.1. Hai hệ thống cùng apply một Deployment

Nếu CI pipeline chạy `kubectl apply` trực tiếp trong khi GitOps controller cũng quản lý cùng Deployment, hai bên có thể ghi đè image, replicas, labels hoặc annotations. Một bên có thể revert thay đổi của bên kia ở lần reconcile tiếp theo.

Giải pháp:

- Chọn một owner cho desired spec.
- Pipeline cập nhật Git/PR thay vì apply live resource nếu GitOps sở hữu deployment.
- Tách resource/namespace nếu có workload tạm thời riêng.
- Khai báo field ownership rõ khi dùng Server-Side Apply/field manager.
- Không dùng ignore-diff rộng để che conflict.

### 11.2. HPA và replica count

Nếu HPA quản lý replica, GitOps không nên liên tục ép `spec.replicas` về giá trị tĩnh. Tùy GitOps tool, cấu hình ignore field hoặc manifest pattern phù hợp. Kiểm tra rằng HPA vẫn có thể scale và GitOps vẫn quản lý các field còn lại.

### 11.3. Admission webhook và mutating controller

Webhook có thể thêm sidecar, security context hoặc default field. Operator có thể cập nhật field do nó quản lý. GitOps cần so sánh theo semantic/ownership và không liên tục revert mutation hợp lệ.

### 11.4. Manual hotfix

Khi production incident cần sửa nhanh bằng `kubectl`, phải có break-glass procedure:

1. Ghi incident/change ID và người thực hiện.
2. Pause sync/self-heal nếu policy yêu cầu và có quyền.
3. Thực hiện thay đổi nhỏ nhất để containment.
4. Ghi lại diff/live state.
5. Tạo commit cập nhật desired state ngay sau đó.
6. Resume reconciliation và xác nhận không còn drift ngoài ý muốn.
7. Review quyền tạm thời và audit log.

Không để hotfix chỉ tồn tại trong live cluster vì controller có thể xóa nó hoặc môi trường khác không nhận được sửa lỗi.

## 12. Bảo mật GitOps và supply chain

### 12.1. Git repository là control plane quan trọng

Người có quyền merge vào production config repository có thể thay đổi workload, image, policy hoặc secret reference. Bảo vệ repository bằng:

- Branch protection và required review.
- CODEOWNERS/approval theo path hoặc environment.
- Signed commit/tag nếu policy yêu cầu.
- Audit log và identity cá nhân.
- Policy check cho image digest, namespace, privilege và resource limits.
- Separation of duties giữa build artifact và production promotion khi cần.

### 12.2. Least privilege cho controller

GitOps controller cần quyền đọc source và apply resource trong phạm vi được quản lý. Không cấp cluster-admin cho mọi controller nếu không cần. Tách controller/project/namespace/cluster role theo trust boundary.

Bảo vệ credential Git/repository, TLS, token và webhook. Dùng token ngắn hạn hoặc cơ chế workload identity khi hỗ trợ. Thu hồi credential khi controller hoặc repository bị compromise.

### 12.3. Artifact provenance

GitOps manifest chỉ định image digest không tự chứng minh image đáng tin. Pipeline cần scan, ký artifact/provenance và có policy admission/verification phù hợp để kiểm tra nguồn build.

Không cho phép bất kỳ digest nào chỉ vì nó xuất hiện trong Git. Gate cần kiểm tra registry, signature, provenance và policy của tổ chức.

### 12.4. Secrets

Không lưu secret plaintext trong Git. Dùng external secret manager, sealed/encrypted secret mechanism hoặc provider integration đã được phê duyệt. Git có thể khai báo reference, ExternalSecret hoặc SecretStore policy; controller có quyền lấy secret theo workload/environment scope.

Không log secret khi render/diff. Diff engine và controller status có thể lưu nội dung object; cấu hình redaction và access control cần được kiểm tra.

## 13. Observability cho pipeline và reconciliation

### 13.1. Pipeline telemetry

Theo dõi:

- Workflow run ID và source commit.
- Build/test/scan/sign/publish result.
- Artifact digest và provenance.
- PR/approval ID và thời gian chờ.
- Environment promotion và release ID.
- Post-deploy test result.

### 13.2. GitOps controller telemetry

Theo dõi:

- Repository revision đang được theo dõi và revision đã sync.
- Fetch/render/manifest validation errors.
- Sync status, drift count và reconcile duration.
- Apply conflicts, permission errors và API throttling.
- Resource health/degraded status.
- Self-heal/prune event và actor/source.
- Controller queue, retry/backoff và source connectivity.

### 13.3. Workload/application telemetry

Theo dõi Pod readiness, restart, rollout progress, request SLI/SLO, business success, dependency saturation, queue lag và traffic split. Kết hợp release ID/config revision trong telemetry để biết regression bắt đầu ở revision nào.

### 13.4. Phân biệt ba trạng thái

| Pipeline | GitOps sync | Workload | Cách hiểu |
|---|---|---|---|
| Pass | Synced | Healthy | Release có thể đạt điều kiện promotion nếu business gate cũng pass |
| Pass | Synced | Degraded | Desired state đã apply nhưng ứng dụng chưa khỏe |
| Pass | OutOfSync | Healthy tạm thời | Runtime có thể đang phục vụ nhưng source chưa hội tụ hoặc controller lỗi |
| Failed | Synced | Healthy | Deploy có thể đã thành công nhưng một gate khác thất bại; cần xác định trạng thái release |
| Pending | Synced | Healthy | Workflow approval/post-check có thể chưa hoàn tất; không tự coi release đã được phê duyệt |
| Pass | Unknown | Unknown | Thiếu bằng chứng về sync/runtime; không promotion |

Không dùng một trạng thái pipeline xanh làm bằng chứng duy nhất cho production health.

## 14. Multi-environment và multi-cluster

### 14.1. Một repository hay nhiều repository?

Monorepo GitOps giúp review thay đổi liên quan nhiều service/cluster cùng nhau, nhưng cần path ownership và pipeline phù hợp. Nhiều repo giúp tách quyền và lifecycle, nhưng promotion giữa repo có thể cần automation và đồng bộ version.

Chọn theo:

- Số lượng service/cluster và team.
- Trust boundary, compliance và quyền production.
- Tần suất thay đổi và blast radius của commit.
- Nhu cầu promotion cùng một release qua nhiều environment.
- Khả năng vận hành repository và controller.

### 14.2. Progressive promotion

Promotion có thể đi theo dev → staging → canary production → production full. Mỗi bước tạo desired revision mới hoặc thay đổi promotion state có audit. Không để một commit ở branch production tự động nhận mọi thay đổi thử nghiệm nếu chưa qua gate.

### 14.3. Cluster bootstrap

GitOps controller cần được cài đặt và cấp quyền trước khi nó có thể quản lý phần còn lại. Bootstrap thường dùng một quy trình ban đầu có quyền phù hợp để cài controller, source credentials và root application/tenant config. Sau đó controller quản lý các app/platform resource tiếp theo.

Bootstrap là trust root; cần bảo vệ credential, xác minh repository và có quy trình phục hồi nếu controller hoặc source không khả dụng.

### 14.4. Sync order và dependency

Một số resource cần tồn tại trước resource khác, ví dụ CRD trước custom resource, namespace trước workload, secret provider trước ExternalSecret. Dùng sync wave/ordering/dependency feature của công cụ hoặc tách bootstrap stage. Không dựa vào thứ tự file trong thư mục.

## 15. Runbook khi GitOps không hội tụ

1. **Xác định revision:** kiểm tra repository/branch/path và commit desired.
2. **Kiểm tra source:** Git/registry/chart repository có truy cập được không?
3. **Kiểm tra render:** manifest/Helm/Kustomize có hợp lệ và đầy đủ dependency không?
4. **Kiểm tra permission:** controller service account có quyền apply resource không?
5. **Kiểm tra conflict:** field/resource có controller khác hoặc pipeline khác quản lý không?
6. **Kiểm tra admission:** policy/webhook có từ chối hoặc mutate resource không?
7. **Kiểm tra sync:** resource nào đã apply, resource nào pending/failed/pruned?
8. **Kiểm tra workload:** Pod events, readiness, image pull, config/secret reference và application logs.
9. **Giảm blast radius:** pause promotion hoặc sync theo policy; không sửa tay đồng thời khi chưa xác định owner.
10. **Sửa desired state:** tạo commit sửa lỗi hoặc revert có kiểm soát.
11. **Xác nhận hội tụ:** sync revision mới, workload health và business SLI.
12. **Ghi audit:** release ID, commit, action, actor, reason và verification.

Nếu source repository unavailable, controller thường không có revision mới để áp dụng; live workload hiện tại có thể tiếp tục chạy. Không xóa cluster resource chỉ vì GitOps dashboard mất kết nối. Phục hồi source/controller và xác minh desired revision trước khi thay đổi live state.

## 16. Bài thực hành: CI pipeline cập nhật Git, GitOps controller triển khai

Thực hiện trong cluster staging hoặc môi trường local dùng Kubernetes. Dùng image thử nghiệm và namespace riêng.

1. **Tạo application repository.** Có Dockerfile, source code và pipeline build/test đơn giản.
2. **Tạo environment repository.** Khai báo Deployment/Service bằng manifest hoặc Kustomize base/overlay.
3. **Cài GitOps controller.** Cấu hình controller chỉ theo dõi path/branch staging và giới hạn quyền namespace.
4. **Bootstrap source.** Khai báo application/root resource để controller theo dõi environment repository.
5. **Build artifact.** CI chạy test, build image và publish digest bất biến.
6. **Cập nhật desired state.** Pipeline tạo PR đổi image digest trong staging overlay; đính kèm build ID và test evidence.
7. **Review/merge.** Sau khi PR được duyệt, GitOps controller fetch revision mới và sync.
8. **Quan sát workload.** Kiểm tra Deployment/ReplicaSet/Pod, readiness, rollout status và application smoke test.
9. **Tạo drift có kiểm soát.** Sửa replicas trực tiếp bằng `kubectl`; quan sát controller phát hiện và self-heal nếu policy bật. Ghi nhận field nào không nên bị GitOps quản lý khi có HPA.
10. **Mô phỏng sync failure.** Dùng manifest sai hoặc quyền thiếu trong namespace thử nghiệm; kiểm tra controller báo lỗi và retry.
11. **Rollback desired state.** Tạo revert commit hoặc PR khôi phục image digest trước; xác minh controller sync revision mới và workload thực sự chạy artifact cũ.
12. **Kiểm tra audit.** Từ Pod, truy ra release ID, Git commit, artifact digest, config revision và approval.

Bảng kết quả:

| Trường | Kết quả |
|---|---|
| Application source commit | … |
| Pipeline run ID | … |
| Artifact digest | … |
| Environment repository/commit | … |
| GitOps application/source revision | … |
| Sync status và reconcile duration | … |
| Kubernetes Deployment/ReplicaSet revision | … |
| Pod image digest thực tế | … |
| Readiness/rollout result | … |
| Drift detected/self-heal result | … |
| Sync failure reason và recovery | … |
| Rollback commit/revision | … |
| Business smoke test | … |

**Tiêu chí hoàn thành:** người học giải thích được pipeline đã làm những bước nào và dừng ở đâu; GitOps controller lấy desired state từ đâu và reconcile thế nào; xác định được controller sở hữu từng resource/field; chứng minh drift được xử lý theo policy; và rollback bằng commit desired state được xác nhận ở runtime.

## 17. Checklist thiết kế CI/CD + GitOps

- [ ] CI build/test/scan/sign artifact độc lập với quyền deploy production.
- [ ] Artifact được pin bằng digest bất biến và có provenance.
- [ ] Environment repository là source of truth được bảo vệ.
- [ ] Promotion tạo commit/PR có review, approval và release metadata.
- [ ] GitOps controller chỉ theo dõi branch/path/environment được chỉ định.
- [ ] Controller dùng least privilege và secret access được kiểm soát.
- [ ] Desired state và live state được phân biệt rõ.
- [ ] Mỗi resource/field có owner; không để pipeline/GitOps/HPA/operator tranh quyền ghi.
- [ ] Ignore-diff/self-heal/prune được cấu hình có chủ đích và có audit.
- [ ] Reconcile status, Kubernetes health và application SLO được theo dõi riêng.
- [ ] Sync failure có retry, alert và runbook.
- [ ] Progressive delivery controller được phân biệt với GitOps controller.
- [ ] Rollback cập nhật desired state; không để live patch bị controller ghi đè ngoài dự kiến.
- [ ] Schema/data/message compatibility được kiểm tra trước rollback.
- [ ] Break-glass có audit và cập nhật lại source of truth.
- [ ] Multi-environment promotion giữ cùng artifact digest khi phù hợp.
- [ ] CRD/bootstrap/sync order có kế hoạch rõ.
- [ ] Đã diễn tập drift, sync failure, rollback và controller/source outage.

**Nguyên tắc vận hành:** pipeline điều phối công việc phát hành và tạo revision mong muốn; GitOps controller liên tục đối soát desired state với live state; Kubernetes và các controller chuyên dụng quản lý vòng đời workload/traffic. Hãy chỉ định rõ source of truth và quyền sở hữu từng field để các vòng lặp phối hợp, không ghi đè lẫn nhau.
