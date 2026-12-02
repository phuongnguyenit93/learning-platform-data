# Luồng CD đề xuất hoặc áp dụng phiên bản khai báo mới

Continuous Delivery (CD) đưa phiên bản ứng dụng đã được build và kiểm thử tới môi trường chạy theo một quy trình có thể kiểm soát, truy vết và lặp lại. Với workload Kubernetes được quản lý theo cấu hình khai báo, phiên bản cần chạy được thể hiện trong manifest, Helm values hoặc Kustomize overlay. Một luồng CD có thể đề xuất thay đổi cấu hình để người có trách nhiệm review, hoặc tự động áp dụng thay đổi đã được policy cho phép.

Điểm quan trọng là tách artifact đã build khỏi quyết định triển khai artifact đó. CI tạo image bất biến, kiểm thử và xuất thông tin provenance. CD chọn đúng image digest, cập nhật cấu hình môi trường, kiểm tra thay đổi, rồi đưa desired state tới cluster. Controller trong cluster hoặc pipeline có quyền triển khai sẽ thực hiện rollout; hệ thống quan sát xác nhận phiên bản mới thật sự phục vụ.

Trong mô hình GitOps, Git repository chứa desired state là nguồn khai báo chuẩn. Agent như Argo CD hoặc Flux theo dõi repository và reconcile cluster về trạng thái đã khai báo. Trong mô hình pipeline push-based, pipeline có thể gọi Kubernetes API hoặc Helm để áp dụng cấu hình trực tiếp. Hai mô hình có điểm chung là thay đổi phiên bản phải có nguồn gốc, được kiểm soát và xác minh sau khi áp dụng.

## 1. Phân biệt CI, CD và reconciliation

Ba hoạt động thường được kết hợp trong quy trình phát hành nhưng có trách nhiệm khác nhau:

| Hoạt động | Trách nhiệm | Đầu ra |
| --- | --- | --- |
| Continuous Integration (CI) | Build, test, scan và đóng gói ứng dụng | Image/package bất biến, digest, SBOM và provenance |
| Continuous Delivery/Deployment (CD) | Chọn phiên bản, thay đổi cấu hình môi trường, review/approve và kích hoạt triển khai | Commit/PR thay đổi desired state hoặc lệnh triển khai được kiểm soát |
| Reconciliation | So sánh desired state với actual state và đưa cluster về trạng thái khai báo | Workload được tạo/cập nhật, drift được phát hiện hoặc sửa |

CI không nên tự ý thay đổi workload production chỉ vì build thành công. Artifact có thể được build một lần rồi promote qua dev, staging và production; mỗi môi trường có cấu hình riêng nhưng dùng cùng một digest nếu chính sách phát hành yêu cầu.

CD cũng không chỉ là lệnh apply manifest. Một quy trình đầy đủ phải biết:

- Artifact nào được đề xuất hoặc áp dụng?
- Thay đổi thuộc môi trường/cluster nào?
- Ai hoặc policy nào cho phép thay đổi?
- Thay đổi có hợp lệ và tương thích với workload hiện tại không?
- Cluster đã nhận desired state chưa?
- Rollout có tiến triển và phiên bản mới có khỏe không?
- Khi thất bại, làm sao quay lại desired state trước đó?

## 2. Luồng tổng thể từ artifact tới workload

Một luồng GitOps điển hình:

~~~mermaid
flowchart TD
    A[Developer merge source code] --> B[CI build và test]
    B --> C[Scan, SBOM, sign image]
    C --> D[Push image và ghi nhận digest]
    D --> E[CD tạo thay đổi manifest]
    E --> F[Pull request đề xuất phiên bản]
    F --> G[Review, policy và approval]
    G --> H[Merge desired state vào Git]
    H --> I[GitOps controller phát hiện commit mới]
    I --> J[Render và validate manifests]
    J --> K[Reconcile cluster]
    K --> L[Deployment/StatefulSet rollout]
    L --> M[Health, SLO và smoke verification]
    M -->|Đạt| N[Release được xác nhận]
    M -->|Không đạt| O[Rollback desired state]
    O --> I
~~~

Luồng push-based có thể thay bước I–K bằng pipeline dùng credential để gọi API server, Helm hoặc công cụ deploy. Dù chọn cách nào, phải xác định một nguồn quản lý desired state rõ ràng và tránh để pipeline, GitOps controller và người vận hành cùng ghi đè một trường cấu hình.

## 3. Artifact phải bất biến và có thể truy xuất

CI nên tạo artifact có định danh ổn định. Với container image, tag như `latest` hoặc tag có thể bị ghi đè không đủ để xác định chính xác nội dung đã chạy.

Nên triển khai bằng image digest:

~~~yaml
containers:
  - name: api
    image: registry.example.com/orders/api@sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Digest xác định nội dung image; tag có thể thay đổi để trỏ tới image khác. Dùng digest giúp:

- Đảm bảo môi trường staging và production dùng đúng cùng một artifact.
- Xác định chính xác image cần rollback.
- Truy vết image về commit, build và pipeline.
- Hạn chế rủi ro tag bị ghi đè sau khi review.
- Áp dụng policy chữ ký và provenance cho đúng artifact.

Một bản ghi release nên có tối thiểu:

| Trường | Mục đích |
| --- | --- |
| Application/service | Xác định workload |
| Source revision | Commit nguồn tạo artifact |
| Image digest | Định danh bất biến của artifact |
| Build run | Liên kết tới pipeline build/test/scan |
| SBOM/provenance | Mô tả thành phần và nguồn gốc build |
| Target environment | Môi trường/cluster/namespace đích |
| Desired-state revision | Commit manifest được promote |
| Approver/change reference | Ai hoặc policy nào chấp thuận |
| Deployment result | Trạng thái sync, rollout và health verification |

Không đưa credential, Secret, private key hoặc token vào manifest/repository. Dùng Secret manager, sealed/encrypted secret workflow hoặc external secret controller theo chuẩn của nền tảng.

## 4. Repository desired state

Repository cấu hình triển khai thể hiện phiên bản và cấu hình mong muốn của workload. Có thể tổ chức theo môi trường:

~~~text
deploy/
  base/
    orders-api/
      deployment.yaml
      service.yaml
  overlays/
    dev/
      kustomization.yaml
      image-patch.yaml
    staging/
      kustomization.yaml
      image-patch.yaml
    production/
      kustomization.yaml
      image-patch.yaml
~~~

Hoặc dùng Helm chart với values riêng cho từng môi trường. Điều quan trọng là thay đổi phải có thể render, review và xác định rõ target.

### 4.1. Ví dụ Kustomize image override

Base Deployment có thể dùng placeholder hoặc image mặc định; overlay production chỉ định digest cần chạy:

~~~yaml
# overlays/production/kustomization.yaml
resources:
  - ../../base/orders-api
images:
  - name: registry.example.com/orders/api
    newName: registry.example.com/orders/api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

Kustomize render ra manifest cuối cùng với image digest cụ thể. Trong thực tế, kiểm tra cú pháp và output bằng công cụ cùng phiên bản với pipeline/controller.

### 4.2. Ví dụ Helm values

~~~yaml
image:
  repository: registry.example.com/orders/api
  digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  pullPolicy: IfNotPresent

replicaCount: 3

resources:
  requests:
    cpu: 250m
    memory: 256Mi
  limits:
    cpu: "1"
    memory: 1Gi
~~~

Chart cần được thiết kế để render image theo digest. Không giả định mọi chart hỗ trợ field digest theo cùng cách; kiểm tra template thực tế và output render.

## 5. Đề xuất phiên bản qua Pull Request

Một cách CD an toàn là để automation tạo Pull Request thay đổi image digest hoặc version reference trong repository desired state. PR giúp con người và policy kiểm tra thay đổi trước khi cluster nhận nó.

PR nên hiển thị:

- Service và môi trường đích.
- Digest cũ và digest mới.
- Source commit và build pipeline.
- Test, scan, SBOM và chữ ký artifact.
- Thay đổi cấu hình đi kèm.
- Migration hoặc yêu cầu thứ tự triển khai.
- Kết quả render manifest và policy checks.
- Kế hoạch rollout, quan sát và rollback.

Ví dụ nội dung thay đổi:

~~~diff
 images:
   - name: registry.example.com/orders/api
     newName: registry.example.com/orders/api
-    digest: sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
+    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
~~~

PR cần được kiểm tra như thay đổi hạ tầng:

1. Xác nhận digest tồn tại và thuộc registry tin cậy.
2. Xác minh source revision/build provenance.
3. Chạy manifest render và schema validation.
4. Chạy policy checks về resource, security context, image registry và namespace.
5. Kiểm tra thay đổi có vượt quota hoặc làm tăng capacity yêu cầu không.
6. Kiểm tra migration/config compatibility.
7. Yêu cầu approval theo mức độ nhạy cảm của môi trường.
8. Merge và để controller/pipeline triển khai theo chính sách.

### 5.1. Tách quyền đề xuất và quyền phê duyệt

Automation có thể được quyền tạo branch/PR nhưng không có quyền tự approve thay đổi production. Quyền merge production nên tuân theo branch protection, required reviews, CODEOWNERS hoặc cơ chế approval tương đương.

Với thay đổi rủi ro thấp, policy có thể tự động approve nếu tất cả điều kiện được thỏa mãn. Với thay đổi ảnh hưởng database, security boundary hoặc production critical path, cần người sở hữu dịch vụ/platform review.

Không dùng một credential toàn quyền cho mọi pipeline. Tách quyền đọc registry, tạo PR, merge, cập nhật cluster và quản trị controller theo trách nhiệm tối thiểu.

## 6. Áp dụng phiên bản tự động

Không phải mọi môi trường đều cần PR thủ công. Có thể tự động cập nhật desired state khi policy cho phép, ví dụ môi trường development sau khi CI pass.

Luồng tự động:

1. CI build image và ghi nhận digest.
2. CI chạy test, scan và tạo provenance.
3. Promotion service kiểm tra branch, commit, kết quả test và policy.
4. Bot cập nhật image digest trong overlay dev.
5. Commit được ký hoặc gắn danh tính automation.
6. GitOps controller phát hiện commit và reconcile.
7. Smoke test và integration test xác nhận môi trường.
8. Khi đạt, hệ thống đề xuất hoặc tự động promote cùng digest lên staging.
9. Production yêu cầu approval theo policy.

Nếu pipeline push trực tiếp lên cluster, cần có:

- Credential ngắn hạn và giới hạn namespace/resource.
- Kiểm tra manifest trước khi apply.
- Audit log gắn với release/change ID.
- Quy tắc tránh chạy đồng thời hai pipeline ghi cùng workload.
- Cơ chế xác định trạng thái khi pipeline timeout sau khi API server đã nhận thay đổi.
- Quy trình rollback dựa trên desired state.

### 6.1. Không build lại artifact ở từng môi trường

Build lại image cho staging hoặc production có thể tạo artifact khác dù source commit giống nhau do base image, dependency hoặc build environment thay đổi. Quy trình promotion nên chuyển cùng image digest giữa các môi trường; chỉ thay config môi trường được quản lý riêng.

Nếu cần build khác nhau vì lý do kỹ thuật, phải coi đó là artifact khác và chạy lại đầy đủ test, scan, provenance và approval.

## 7. GitOps reconciliation: desired state và actual state

Trong GitOps, controller liên tục hoặc định kỳ so sánh cấu hình đã khai báo với trạng thái cluster. Khi có commit mới, controller render manifest và áp dụng thay đổi. Nếu một người sửa trực tiếp resource trong cluster, controller có thể phát hiện drift và đưa resource về desired state trong Git nếu self-heal được bật.

Các khái niệm thường gặp:

- **Desired state:** cấu hình đã commit và được controller theo dõi.
- **Actual state:** trạng thái resource hiện có trong API server/cluster.
- **Sync status:** mức độ actual state khớp với desired state.
- **Health status:** đánh giá resource có hoạt động khỏe theo health rules hay không.
- **Drift:** khác biệt giữa desired state và actual state.
- **Reconciliation:** quá trình phát hiện và điều chỉnh khác biệt.

Sync thành công không đồng nghĩa ứng dụng đã khỏe. Ví dụ Deployment object được apply thành công nhưng Pod không schedule được, readiness fail hoặc smoke test lỗi. Cần xem cả trạng thái controller, rollout và tín hiệu runtime.

### 7.1. Ví dụ Argo CD Application

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-api-production
  namespace: argocd
spec:
  project: production
  source:
    repoURL: https://git.example.com/platform/deployments.git
    targetRevision: main
    path: deploy/overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-prod
  syncPolicy:
    automated:
      prune: false
      selfHeal: true
    syncOptions:
      - CreateNamespace=false
~~~

Ví dụ minh họa Application theo dõi overlay production. Cần thay repository, revision, project và destination theo môi trường thực tế. Automated sync tự áp dụng thay đổi đã commit; self-heal điều chỉnh drift; prune false tránh tự xóa resource bị loại khỏi source. Chỉ bật prune khi ownership và quy trình xóa resource đã được kiểm soát.

Với Flux, các resource như GitRepository, Kustomization hoặc HelmRelease thể hiện nguồn và cách reconcile. Cấu trúc khác nhau nhưng nguyên tắc vẫn là khai báo nguồn, revision, target và chính sách áp dụng.

### 7.2. Quản lý drift có chủ đích

Không phải mọi thay đổi trực tiếp trong cluster đều là drift cần tự sửa. Một số trường được controller khác quản lý hoặc do runtime cập nhật. Cần xác định field ownership và cấu hình ignore/diff rules có kiểm soát.

Không dùng ignore rule rộng để che mọi khác biệt. Nếu bỏ qua quá nhiều field, controller có thể không phát hiện thay đổi trái phép. Mọi ngoại lệ phải có owner, lý do và thời hạn review.

## 8. Kiểm tra trước khi reconcile

Trước khi áp dụng desired state mới, pipeline/controller nên kiểm tra nhiều lớp:

| Lớp kiểm tra | Ví dụ |
| --- | --- |
| Cấu trúc | YAML parse, schema, API version và Kustomize/Helm render |
| Kubernetes policy | Namespace, RBAC, Pod Security, admission constraints |
| Tài nguyên | Requests/limits, quota, replica, surge capacity |
| Scheduling | Node selector, affinity, topology spread, tolerations |
| Storage | PVC, StorageClass, access mode, migration |
| Network | Service, ingress, NetworkPolicy, dependency endpoint |
| Artifact | Image digest, registry allowlist, signature, provenance |
| Tương thích | Config schema, API contract, database migration |
| Quy trình | Approval, change window, owner và rollback reference |

Một số kiểm tra cần chạy trước merge; một số khác chỉ có thể xác nhận sau khi workload chạy trong cluster. Không coi kết quả render thành công là bằng chứng Pod sẽ schedule hoặc ứng dụng sẽ Ready.

## 9. Rollout và xác minh phiên bản mới

Sau khi desired state được áp dụng, Kubernetes controller thực hiện rollout theo loại workload.

Với Deployment, chiến lược RollingUpdate dùng `maxSurge` và `maxUnavailable` để điều khiển số Pod mới/cũ trong giai đoạn chuyển đổi. Readiness probe và `minReadySeconds` ảnh hưởng tới thời điểm Pod được xem là available.

Ví dụ:

~~~yaml
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
~~~

`progressDeadlineSeconds` giúp Deployment đánh dấu rollout không tiến triển trong giới hạn thời gian. Nó không tự rollback; pipeline hoặc rollout controller cần quyết định hành động tiếp theo.

### 9.1. Phân biệt sync, rollout và application verification

Một release chỉ nên được xác nhận sau khi các lớp đều đạt:

1. Desired-state revision đã được controller nhận.
2. Resource manifest được áp dụng hợp lệ.
3. Deployment/StatefulSet đạt tiến độ mong muốn.
4. Pod mới schedule, container start và đạt Ready.
5. Service/EndpointSlice trỏ tới backend mới phù hợp.
6. Smoke test hoặc synthetic check thành công.
7. Error rate, latency và business metrics không vượt ngưỡng.
8. Không có migration, queue backlog hoặc dependency regression bất thường.

### 9.2. Progressive delivery

Với dịch vụ quan trọng, không nhất thiết chuyển toàn bộ traffic ngay. Có thể triển khai theo:

- **Rolling update:** thay Pod theo từng đợt trong cùng Deployment.
- **Canary:** đưa một tỷ lệ traffic nhỏ tới phiên bản mới, quan sát rồi tăng dần.
- **Blue/green:** chuẩn bị môi trường/nhóm workload mới và chuyển traffic khi đạt điều kiện.
- **Ring deployment:** triển khai lần lượt cho nhóm cluster/region/tenant.

Canary và blue/green thường cần ingress/service mesh hoặc controller chuyên dụng như Argo Rollouts/Flagger; Deployment Kubernetes cơ bản không tự cung cấp đầy đủ phân chia traffic theo phần trăm. Cần xác định ai điều khiển traffic và ai là nguồn desired state cho rollout.

## 10. Rollback bằng cách khôi phục desired state

Trong GitOps, cách rollback rõ ràng thường là revert commit thay đổi phiên bản hoặc tạo commit mới trỏ về digest đã biết là tốt. Controller reconcile cluster về desired state đã khôi phục.

Quy trình:

1. Xác định release revision và image digest gây lỗi.
2. Đối chiếu thời điểm release với error rate, latency và business metrics.
3. Revert manifest về digest trước đó hoặc chọn release đã được xác nhận.
4. Review/approve theo quy trình khẩn cấp.
5. Merge thay đổi rollback.
6. Chờ controller reconcile và workload rollout lại.
7. Chạy smoke test, kiểm tra endpoint và business flow.
8. Đối soát dữ liệu nếu phiên bản lỗi đã tạo side effect.

Không nên dùng `kubectl set image` như rollback lâu dài trong cluster do GitOps quản lý. Thay đổi trực tiếp có thể bị controller ghi đè và không được lưu vào lịch sử desired state. Trong tình huống khẩn cấp, thao tác trực tiếp chỉ nên là biện pháp tạm thời có audit, sau đó phải đồng bộ lại repository.

Rollback ứng dụng không tự đảo ngược database migration. Dùng chiến lược expand/contract:

1. Thêm schema mới theo cách code cũ vẫn tương thích.
2. Deploy code mới và chuyển dần sử dụng schema mới.
3. Xác minh không còn consumer dùng schema cũ.
4. Chỉ xóa schema cũ trong release sau khi rollback window kết thúc.

## 11. Xử lý các lỗi thường gặp trong CD workflow

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| PR không tạo được | Bot thiếu quyền branch/repository hoặc conflict | Kiểm tra token scope, branch protection và base revision |
| Manifest render lỗi | Helm values/Kustomize patch sai hoặc API schema không hợp lệ | Render bằng đúng phiên bản tool và chạy schema validation |
| Merge thành công nhưng cluster chưa đổi | Controller chưa poll/webhook chưa nhận, source auth lỗi hoặc reconcile paused | Kiểm tra source revision, controller logs và sync status |
| Application OutOfSync liên tục | Drift do người sửa trực tiếp hoặc field ownership conflict | Xác định writer của field, sửa source hoặc cấu hình ownership có kiểm soát |
| Sync thành công nhưng Pod Pending | Thiếu capacity, quota, affinity, taint hoặc PVC | Kiểm tra scheduler events và node capacity |
| Pod không Ready | Probe, config, Secret, image hoặc dependency lỗi | Kiểm tra events, logs và startup/readiness |
| Rollout không tiến triển | Pod mới không available, quota/capacity thiếu hoặc image pull lỗi | Kiểm tra Deployment conditions và ReplicaSet |
| Image không kéo được | Digest sai, registry auth hoặc network lỗi | Kiểm tra image reference, pull secret và registry |
| Release dùng nhầm phiên bản | Tag bị ghi đè hoặc overlay sai môi trường | Dùng digest, kiểm tra target path và release metadata |
| Rollback không khôi phục chức năng | Database/schema hoặc side effect không tương thích | Thực hiện migration recovery và business reconciliation |
| Hai pipeline ghi đè lẫn nhau | Cùng cập nhật một overlay/workload | Serialize promotion hoặc dùng optimistic concurrency/rebase |
| Controller tự sửa lại hotfix | Git desired state chưa được cập nhật | Commit thay đổi có kiểm soát về source of truth |

## 12. Bảo mật và quyền trong luồng CD

CD có quyền thay đổi trạng thái chạy của ứng dụng, vì vậy credential và quyền deploy là tài sản nhạy cảm.

Thực hành:

- Dùng workload identity hoặc credential ngắn hạn thay token tĩnh lâu hạn.
- Tách quyền tạo PR, merge, sync và quản trị cluster.
- Giới hạn controller vào cluster/project/namespace cần quản lý.
- Không cấp cluster-admin cho pipeline ứng dụng nếu chỉ cần cập nhật Deployment.
- Bảo vệ branch, tag release và environment approval.
- Kiểm tra image signature, provenance và registry allowlist.
- Lưu audit trail cho commit, approver, controller revision và rollout result.
- Không lưu Secret plaintext trong Git hoặc log pipeline.
- Kiểm soát ai có quyền sửa Argo CD Project, Flux source và sync policy.
- Rà soát quyền xóa resource/prune và quyền quản lý cluster-scoped objects.

Một GitOps controller có quyền rộng có thể trở thành đường leo thang đặc quyền nếu repository hoặc credential bị xâm nhập. Repository protection, controller RBAC và admission policy phải được thiết kế cùng nhau.

## 13. Quan sát release end-to-end

Một release nên có correlation ID hoặc release ID được truyền qua:

- CI build run.
- Artifact digest và provenance.
- Pull Request/commit desired state.
- GitOps reconciliation event.
- Deployment revision/ReplicaSet.
- Pod labels/annotations.
- Smoke test và telemetry.

Dashboard release nên hiển thị:

| Chặng | Trạng thái cần quan sát |
| --- | --- |
| Build | Commit, test result, scan result, artifact digest |
| Propose | PR URL/ID, diff, review và approval |
| Promote | Target environment, desired-state commit |
| Reconcile | Controller, source revision, sync status, drift |
| Rollout | Desired/updated/ready/available replicas, progress |
| Verify | Smoke test, SLI/SLO, business metrics |
| Close/rollback | Release result, rollback commit và follow-up |

Các chỉ số nên có:

- Thời gian từ merge source tới artifact sẵn sàng.
- Thời gian từ PR desired state tới controller sync.
- Thời gian từ sync tới Pod Ready.
- Thời gian rollout và tỷ lệ rollout thất bại.
- Change failure rate và rollback frequency.
- Error rate/latency trước và sau release.
- Số lần drift và thời gian drift tồn tại.

Không dùng chỉ số “sync succeeded” làm release success duy nhất. Cần gắn với health và kết quả nghiệp vụ.

## 14. Quy trình chuẩn đề xuất phiên bản mới

1. Developer merge source code sau CI checks.
2. CI build image, test, scan, ký artifact và lưu digest.
3. Promotion automation xác minh provenance và policy.
4. Automation cập nhật digest trong overlay hoặc values của môi trường đích.
5. Tạo PR chứa diff, release notes, test evidence và rollback reference.
6. Reviewer kiểm tra scope, capacity, compatibility và approval.
7. Merge PR để desired state trở thành revision được quản lý.
8. GitOps controller render, validate và reconcile; hoặc pipeline deploy theo quyền đã cấp.
9. Kubernetes controller thực hiện rollout.
10. Theo dõi Pod scheduling, startup, readiness, events và workload health.
11. Chạy smoke/integration checks và đánh giá SLO/business metrics.
12. Đánh dấu release thành công hoặc revert desired state khi không đạt.
13. Lưu audit record, release metadata và kết quả xác minh.

Với môi trường development, một số bước review có thể được tự động hóa. Với production, cần approval, change window hoặc progressive delivery theo mức rủi ro.

## 15. Runbook khi CD bị dừng giữa chừng

Pipeline có thể timeout sau khi commit đã merge hoặc sau khi controller đã áp dụng resource. Không kết luận deploy thất bại chỉ từ trạng thái pipeline; phải xác minh trạng thái thực tế.

1. Ghi lại pipeline run ID, commit và image digest.
2. Xác định PR đã merge hay chưa.
3. Kiểm tra desired-state revision hiện được controller theo dõi.
4. Kiểm tra sync status, health status và controller logs.
5. Kiểm tra Deployment/StatefulSet conditions, ReplicaSet và Pod events.
6. Xác định có rollout đang tiếp tục hay đã dừng.
7. Kiểm tra smoke test và business metrics.
8. Nếu cần retry pipeline, bảo đảm thao tác idempotent và không tạo commit/rollout trùng không kiểm soát.
9. Nếu release lỗi, revert desired state theo quy trình.
10. Ghi kết quả và đồng bộ trạng thái release với hệ thống theo dõi change.

Không xóa resource hoặc chạy apply lặp lại một cách mù quáng khi chưa biết controller đang reconcile revision nào.

## 16. Bài thực hành

### Bài 1: Tạo luồng đề xuất image digest

Triển khai một ứng dụng lab. Sau khi CI tạo image, tạo PR thay digest trong Kustomize overlay dev. Kiểm tra diff, render manifest và xác nhận reviewer có đủ thông tin source commit/build.

Trả lời: Vì sao dùng digest phù hợp hơn tag có thể thay đổi?

### Bài 2: GitOps reconcile

Kết nối repository lab với GitOps controller. Merge thay đổi digest, quan sát controller nhận revision, sync resource và rollout Deployment. Thay đổi trực tiếp một field trong cluster rồi quan sát drift/self-heal theo policy.

Trả lời: Khi nào sửa trực tiếp cluster có thể bị ghi đè? Nguồn desired state ở đâu?

### Bài 3: Phân biệt sync và health

Tạo phiên bản mới có readiness probe không đạt. Quan sát trường hợp manifest sync thành công nhưng Deployment không available. Xây điều kiện release success yêu cầu cả sync, rollout và smoke test.

### Bài 4: Rollback desired state

Triển khai hai digest lab liên tiếp. Khi phiên bản thứ hai lỗi, revert commit manifest về digest thứ nhất. Xác nhận controller reconcile và workload quay lại phiên bản cũ.

Trả lời: Vì sao rollback manifest không tự đảo ngược database migration?

### Bài 5: Promotion qua môi trường

Promote cùng image digest từ dev sang staging rồi production. Mỗi môi trường dùng values/config riêng. Ghi lại approval, desired-state commit và thời điểm Pod Ready.

Trả lời: Phần nào cần giống nhau giữa các môi trường và phần nào được phép khác?

## 17. Checklist trước và sau CD

**Trước khi đề xuất hoặc áp dụng**

- [ ] Artifact có digest bất biến và provenance truy xuất được?
- [ ] CI test, scan, SBOM và signature đạt policy?
- [ ] Target environment, cluster, namespace và owner đã rõ?
- [ ] Manifest render/schema validation thành công?
- [ ] Requests, quota, maxSurge và node headroom đủ cho rollout?
- [ ] Config/Secret và API contract tương thích?
- [ ] Database migration theo hướng tương thích rollback?
- [ ] PR có diff, release notes, evidence, approver và rollback reference?
- [ ] Credential/pipeline/controller có quyền tối thiểu?
- [ ] Promotion không ghi đè thay đổi đồng thời của release khác?

**Sau khi áp dụng**

- [ ] Controller theo dõi đúng desired-state revision?
- [ ] Sync status và health status đã được kiểm tra riêng?
- [ ] Deployment/StatefulSet đạt số replica mong muốn?
- [ ] Pod mới schedule, start và Ready trong giới hạn?
- [ ] Service/EndpointSlice chuyển traffic tới phiên bản mới?
- [ ] Smoke test và business flow thành công?
- [ ] Error rate, latency và SLO không xấu đi?
- [ ] Không có drift ngoài dự kiến hoặc lỗi admission?
- [ ] Release ID, commit, digest, approver và kết quả đã được lưu?
- [ ] Có thể revert desired state và khôi phục dịch vụ nếu cần?

Người học nắm vững chủ đề khi có thể mô tả và vận hành một luồng CD từ artifact bất biến tới desired state, biết khi nào nên đề xuất thay đổi qua PR và khi nào policy cho phép áp dụng tự động, giải thích vai trò của GitOps reconciliation, và xác minh rollout bằng health cùng tín hiệu nghiệp vụ. Mục tiêu là để mỗi lần thay đổi phiên bản đều có nguồn gốc rõ ràng, được kiểm soát, có thể quan sát và có đường phục hồi đáng tin cậy.
