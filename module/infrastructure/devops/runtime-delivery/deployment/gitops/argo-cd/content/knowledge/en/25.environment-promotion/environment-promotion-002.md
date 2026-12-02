# Chuyển cùng một artifact đã kiểm chứng giữa các môi trường

Promotion là thay đổi môi trường nào được phép triển khai một artifact đã được chọn và kiểm chứng. Nếu dev đã kiểm tra image A, nhưng pipeline build lại một image khác cho staging rồi build thêm lần nữa cho production, bằng chứng ở dev không trực tiếp chứng minh nội dung sẽ chạy ở production.

Trong GitOps với Argo CD, cách tổ chức rõ ràng là tách hai công việc: CI tạo và công bố artifact có định danh cụ thể; quy trình promotion cập nhật desired state của từng môi trường để tham chiếu artifact đó. Argo CD đối soát desired state với cluster, còn các gate kiểm chứng quyết định khi nào artifact đủ điều kiện sang môi trường tiếp theo.

Bài này tập trung vào giữ nguyên artifact qua các môi trường, cho phép cấu hình môi trường khác nhau có chủ đích, và ghi bằng chứng gắn đúng artifact, config revision và target.

## 1. “Cùng artifact” nghĩa là gì?

Với container image, một cách định danh mạnh là repository và digest của manifest hoặc image index:

~~~text
registry.example.com/payments@sha256:<REAL_DIGEST>
~~~

Cùng tag không đủ:

~~~text
dev:     payments:release-42 → digest A
staging: payments:release-42 → digest B
prod:    payments:release-42 → digest C
~~~

Tên tag giống nhau nhưng nội dung có thể khác nếu registry cho phép thay tag. Ngược lại, hai tên tham chiếu có thể trỏ cùng artifact nếu nội dung/manifest tương ứng thực sự giống nhau và được kiểm chứng.

Một luồng promotion giữ cùng artifact:

~~~text
Source commit S
    → CI build/publish artifact A
    → dev chạy A và kiểm chứng
    → staging chạy A và kiểm chứng
    → production chạy A và kiểm chứng sau triển khai
~~~

Nếu cần artifact cho nhiều architecture, có thể giữ một image index đã chọn và ghi rõ các platform manifest thuộc index đó. Không nhầm việc amd64 và arm64 dùng manifest platform khác nhau với việc rebuild tùy tiện mỗi môi trường. [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/).

Artifact cũng có thể là chart package, OCI bundle hoặc tập manifest đã render. Phải nói rõ loại artifact đang được giữ nguyên; “cùng release” có thể là một tập nhiều artifact được định danh chung.

## 2. Cùng artifact không có nghĩa cùng mọi cấu hình

Một ứng dụng thường cần khác nhau giữa môi trường:

| Thành phần | Ví dụ khác nhau hợp lệ |
|---|---|
| Namespace/destination | payments-dev và payments-prod |
| Replica/resource | Một replica ở dev, nhiều replica ở prod |
| Endpoint | Database và dịch vụ tương ứng môi trường |
| Credential reference | Secret được quản lý riêng mỗi môi trường |
| Logging/feature flag | Giá trị được phê duyệt cho từng môi trường |
| Network/storage | Ingress, storage class, policy của target |

Những khác biệt đó không nhất thiết đòi build lại code. Nếu ứng dụng hỗ trợ runtime configuration, artifact có thể giữ nguyên trong khi config thay theo môi trường.

Điều cần kiểm chứng là:

~~~text
Artifact A
    + cấu hình môi trường E
    + desired config revision C
    + target T
    → kết quả triển khai được chấp thuận
~~~

Không sao chép toàn bộ overlay dev sang prod chỉ để “giữ giống”. Có thể vô tình mang theo log debug, replica thấp, endpoint thử nghiệm hoặc quyền không phù hợp.

Nếu một ứng dụng bắt buộc bake cấu hình môi trường vào build, phải thừa nhận mỗi build có thể là artifact khác. Có thể điều chỉnh kiến trúc cấu hình khi phù hợp, hoặc quản lý một release bundle có nhiều artifact riêng; không dùng cùng một nhãn để che sự khác biệt.

## 3. Bốn định danh nên được ghi riêng

| Định danh | Ý nghĩa |
|---|---|
| Source code commit | Nội dung dùng để build ứng dụng |
| Build/publish record | Pipeline, toolchain và kết quả tạo artifact |
| Artifact digest | Nội dung artifact được chọn |
| GitOps config commit | Desired state môi trường, tham số và reference artifact |

Ví dụ:

~~~yaml
releaseId: payments-candidate-42
sourceCommit: "<FULL_SOURCE_COMMIT>"
buildRun: "<BUILD_RUN_ID>"
artifact:
  repository: registry.example.com/payments
  digest: "sha256:<REAL_DIGEST_A>"
promotions:
  dev:
    configCommit: "<DEV_CONFIG_COMMIT>"
    verification: "<DEV_EVIDENCE_ID>"
  staging:
    configCommit: "<STAGING_CONFIG_COMMIT>"
    verification: "<STAGING_EVIDENCE_ID>"
  prod:
    configCommit: "<PROD_CONFIG_COMMIT>"
    verification: "<PROD_EVIDENCE_ID>"
~~~

Đây là hồ sơ release minh họa, không phải schema Argo CD có sẵn. Không đưa token hoặc secret values vào hồ sơ phổ thông.

Các config commit dev/staging/prod có thể khác nhau trong khi artifact digest giống nhau. Cũng có thể nhiều ứng dụng dùng chung config repo commit nhưng tham chiếu artifact khác nhau. Một Git SHA không tự thay thế artifact identity.

## 4. Phân chia vai trò CI, promotion và Argo CD

~~~mermaid
flowchart LR
    S["Source code commit"] --> C["CI build / test / publish"]
    C --> A["Artifact A có digest"]
    A --> D["Promotion dev"]
    D --> V1["Kiểm chứng dev gắn A và config"]
    V1 --> ST["PR promotion staging giữ A"]
    ST --> V2["Kiểm chứng staging gắn A và config"]
    V2 --> P["PR promotion prod giữ A"]
    P --> V3["Kiểm chứng sau triển khai prod"]
    G["GitOps desired state"] --> AR["Argo CD đối soát"]
    D --> G
    ST --> G
    P --> G
~~~

### CI tạo artifact

CI chịu trách nhiệm build từ source đã chọn, kiểm tra phù hợp, publish artifact và ghi digest từ registry. Nếu có provenance/SBOM hoặc chữ ký, gắn chúng với đúng artifact theo trust workflow.

Sau khi chọn artifact A, các bước promotion không được âm thầm gọi lại build ứng dụng rồi lấy artifact mới dưới cùng tên release.

Build lại cùng source commit cũng chưa bảo đảm cùng bytes: base image, dependency tải qua mạng, timestamp hoặc build environment có thể đã đổi.

### Promotion cập nhật desired state

Promotion chọn artifact cụ thể, target và config tương ứng, qua review/gate đã định. Kết quả thường là một commit/PR thay image digest hoặc reference release tại môi trường đích.

### Argo CD thực hiện đối soát

Argo CD lấy config đã được chọn, render, diff và sync theo operation/policy. Nó không tự biết toàn bộ bằng chứng kiểm thử nghiệp vụ chỉ từ trạng thái Synced/Healthy.

Tài liệu CI automation của Argo CD mô tả luồng build/publish, cập nhật cấu hình Git rồi đồng bộ. Khi autosync đã được cấu hình phù hợp, pipeline có thể chỉ cần cập nhật Git thay vì giữ thêm quyền gọi sync target. [Automation from CI](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/).

## 5. Quy trình promotion có bằng chứng

Một lần chuyển A từ dev sang staging nên trả lời:

1. Artifact nào được đề nghị?
2. Ai/CI nào tạo artifact đó từ source nào?
3. Bằng chứng dev có thật sự kiểm tra A không?
4. Config staging sẽ dùng là gì?
5. Diff có nằm trong phạm vi được duyệt không?
6. Sau sync, staging có thực sự chạy A không?
7. Các kiểm tra chức năng/tải/quan sát cần thiết có đạt không?
8. Nếu không đạt, nguồn desired và kế hoạch phục hồi là gì?

Một gate có thể yêu cầu:

~~~text
Artifact digest được chọn: A
Config revision đã render: C
Environment/target: staging/T
Test suite và phiên bản: Q
Kết quả: PASS
Khoảng quan sát: đã đủ theo chính sách
Approval: gắn đúng bộ A/C/T
~~~

Không có lỗi được báo không đồng nghĩa đã có kiểm tra thành công. Test chưa chạy, dữ liệu metrics không có hoặc target không quan sát được phải được phân biệt với PASS.

Các ngưỡng latency, error rate và thời gian quan sát cần do đội vận hành định nghĩa theo dịch vụ; không dùng một con số phổ thông làm bảo đảm cho mọi hệ thống.

## 6. Chuẩn bị artifact trước khi sửa GitOps

Có thể xem digest registry bằng công cụ phù hợp. Ví dụ nếu đã có Docker Buildx và quyền đọc:

~~~bash
docker buildx imagetools inspect \
  registry.example.com/payments:candidate-42
~~~

Xem digest cấp manifest/index và các platform được công bố. Không tự lấy digest của một layer hoặc Docker local image ID thay cho artifact identity cần triển khai. [Docker imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/).

Sau khi lấy digest:

- Ghi lại từ nguồn registry đáng tin cậy.
- Kiểm chứng identity/provenance và policy bảo mật phù hợp.
- Bảo đảm các target có quyền và route để pull.
- Giữ artifact trong thời gian rollout/rollback cần thiết.
- Kiểm tra architecture và runtime phù hợp.
- Ghi lại digest, không để bước sau chỉ resolve lại mutable tag.

Nếu một tag candidate đã chuyển sang B sau khi A được duyệt, promotion A vẫn phải dùng digest A trong hồ sơ, không đọc tag một lần nữa rồi coi kết quả mới là A.

## 7. Lab: một artifact qua dev, staging và prod

Lab dùng ba namespace trên một cluster lab để tập trung vào promotion. Có thể mở rộng sang ba cluster bằng cách thay destination mapping; nguyên tắc artifact identity không đổi.

Các tên prod trong lab không có nghĩa dùng hạ tầng production thật.

### 7.1. Điều kiện chuẩn bị

Cần:

- Một artifact ứng dụng A đã được CI publish và có digest thật.
- Một artifact cũ D0 để quan sát sự chuyển phiên bản; nếu chỉ có một artifact thì vẫn kiểm tra reference nhưng chưa mô phỏng đầy đủ thay đổi.
- Image ứng dụng tương thích manifest lab; ví dụ bên dưới giả định HTTP port 8080 và endpoint `/healthz`.
- Một GitOps repo Argo CD đọc được.
- Namespace `payments-dev`, `payments-staging`, `payments-prod` đã được bootstrap.
- AppProject và target rights chỉ cho đúng repo/destination/resource cần dùng.
- Registry credential phù hợp từng namespace nếu cần.
- Đồng bộ thủ công trong giai đoạn thực hành, chưa bật autosync.
- Không có promotion khác ghi đè các path lab trong thời gian thử.

Nếu image không có giao diện HTTP như ví dụ, điều chỉnh probe/port theo artifact thật trước khi kiểm chứng. Không coi manifest mẫu là hợp đồng cho mọi ứng dụng.

### 7.2. Cấu trúc repository

~~~text
gitops/
├── apps/
│   └── payments/
│       └── base/
│           ├── deployment.yaml
│           └── kustomization.yaml
├── environments/
│   ├── dev/kustomization.yaml
│   ├── staging/kustomization.yaml
│   └── prod/kustomization.yaml
└── argocd/
    └── applications/
~~~

Base chứa resource dùng chung. Mỗi overlay sở hữu reference artifact và cấu hình riêng của môi trường.

### 7.3. Base ứng dụng

`apps/payments/base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
  labels:
    app.kubernetes.io/name: payments
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
    spec:
      containers:
        - name: application
          image: application-image
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 5
          envFrom:
            - configMapRef:
                name: payments-config
~~~

`apps/payments/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
~~~

`application-image` là tên để overlay thay thế, không phải artifact thật để áp trực tiếp. Base chưa có ConfigMap môi trường; chỉ render/deploy các overlay hoàn chỉnh.

### 7.4. Dev nhận artifact A

`environments/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments-dev
resources:
  - ../../apps/payments/base
images:
  - name: application-image
    newName: registry.example.com/payments
    digest: "sha256:<REAL_DIGEST_A>"
configMapGenerator:
  - name: payments-config
    literals:
      - APP_ENV=dev
      - LOG_LEVEL=debug
~~~

### 7.5. Staging ban đầu giữ artifact D0

`environments/staging/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments-staging
resources:
  - ../../apps/payments/base
images:
  - name: application-image
    newName: registry.example.com/payments
    digest: "sha256:<REAL_DIGEST_D0>"
configMapGenerator:
  - name: payments-config
    literals:
      - APP_ENV=staging
      - LOG_LEVEL=info
~~~

### 7.6. Prod ban đầu giữ artifact D0 và cấu hình riêng

`environments/prod/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: payments-prod
resources:
  - ../../apps/payments/base
images:
  - name: application-image
    newName: registry.example.com/payments
    digest: "sha256:<REAL_DIGEST_D0>"
replicas:
  - name: payments
    count: 2
configMapGenerator:
  - name: payments-config
    literals:
      - APP_ENV=prod
      - LOG_LEVEL=info
~~~

Thay mọi placeholder digest/repository bằng artifact thật trước render/sync. Khác namespace, ConfigMap hoặc replica là có chủ đích; không yêu cầu ba manifest hoàn toàn giống nhau.

Kustomize cung cấp các phép biến đổi image, replica và composition cho trường hợp này. [Kubernetes Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

### 7.7. Render để kiểm tra scope

~~~bash
kubectl kustomize environments/dev > rendered-dev.yaml
kubectl kustomize environments/staging > rendered-staging.yaml
kubectl kustomize environments/prod > rendered-prod.yaml

rg 'image:' rendered-dev.yaml rendered-staging.yaml rendered-prod.yaml
~~~

Kiểm tra từng lệnh thành công và output không rỗng. Kỳ vọng dev dùng A; staging/prod dùng D0. Không có tên placeholder trong output, namespace đúng và reference ConfigMap được viết lại phù hợp.

Một shared base có thể ảnh hưởng cả ba môi trường. Vì vậy một PR promotion cần xác nhận output của các môi trường không được nhắm tới không đổi ngoài mục tiêu; đừng chỉ kiểm tra tên file thay đổi.

## 8. Ánh xạ Application theo môi trường

| Application | Source path | Namespace |
|---|---|---|
| payments-dev | environments/dev | payments-dev |
| payments-staging | environments/staging | payments-staging |
| payments-prod | environments/prod | payments-prod |

Ví dụ Application staging:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: payments-lab
  source:
    repoURL: https://github.com/example/payments-gitops.git
    targetRevision: main
    path: environments/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
~~~

Tạo các Application còn lại bằng mapping tương ứng, giữ tên/destination đúng. Project, namespace, credential và quyền phải được chuẩn bị trước. Ví dụ không khai báo automated sync để người học chủ động thao tác.

Branch `main` là lựa chọn lab. Khi cần giữ một config revision chính xác qua một giai đoạn approval dài, có thể dùng desired pin hoặc cơ chế serialize/gate phù hợp. Một operation sync revision cụ thể không tự thay chính sách desired theo branch của Application.

Nếu Application do root/ApplicationSet quản lý, thay đổi field liên quan promotion ở nguồn điều khiển đó; không dùng patch live như một nguồn release thứ hai.

## 9. Kiểm chứng dev đang chạy đúng A

Trước khi dùng bằng chứng dev làm gate:

~~~bash
argocd app get payments-dev --refresh
argocd app diff payments-dev
argocd app sync payments-dev
argocd app wait payments-dev --sync --health --timeout 180
~~~

Sau đó kiểm tra target:

~~~bash
kubectl --context=target-lab -n payments-dev \
  rollout status deployment/payments --timeout=180s

kubectl --context=target-lab -n payments-dev get pods \
  -l app.kubernetes.io/name=payments -o json |
  jq '.items[] | {
    pod: .metadata.name,
    requested: [.spec.containers[].image],
    running: [.status.containerStatuses[]? | {
      name: .name,
      imageID: .imageID,
      ready: .ready
    }]
  }'
~~~

Đối chiếu requested image với digest A. Runtime `imageID` có định dạng phụ thuộc runtime/platform; nếu A là index digest, kiểm tra quan hệ platform manifest phù hợp thay vì so sánh mù chuỗi.

Tiếp tục kiểm tra chức năng bằng giao diện dịch vụ phù hợp, không chỉ readiness. Lưu kết quả gắn với artifact A, GitOps config revision thực sự áp và target dev.

Bằng chứng “dev Healthy” không đủ nếu dev vẫn chạy D0, hoặc các Pod mới chưa thay hết Pod cũ. Cần xác nhận workload đúng phiên bản và rollout hoàn tất theo tiêu chí.

## 10. Promotion A sang staging bằng thay đổi Git có phạm vi

Sau gate dev, sửa **đúng reference artifact của staging**:

~~~diff
 images:
   - name: application-image
     newName: registry.example.com/payments
-    digest: "sha256:<REAL_DIGEST_D0>"
+    digest: "sha256:<REAL_DIGEST_A>"
~~~

Giữ `APP_ENV=staging`, `LOG_LEVEL=info`, namespace và các cấu hình target riêng. Không copy nguyên overlay dev.

PR promotion nên có:

~~~text
Artifact: repository@digest A
Nguồn build: source commit và build record
Bằng chứng dev: đúng A/config/target
Môi trường đích: staging
Config changes: file và field thay
Artifact đang thay thế: D0
Kết quả render/diff: phạm vi dự kiến
Kiểm chứng sau sync:
Kế hoạch phục hồi:
~~~

Review không chỉ một dòng digest: kiểm tra PR có thay shared base, image khác, chart/values hoặc field nhạy cảm ngoài mục tiêu không.

Sau merge, ghi config commit thật. Refresh/diff Application và bảo đảm nó chọn đúng desired state đã được duyệt.

Trong lab không có thay đổi đồng thời:

~~~bash
argocd app get payments-staging --refresh
argocd app diff payments-staging
argocd app sync payments-staging
argocd app wait payments-staging --sync --health --timeout 180
~~~

Lệnh sync này không khóa branch khỏi một commit mới. Production cần gate/concurrency phù hợp; nếu input đã thay ngoài bộ đã được duyệt, phải đánh giá lại hoặc giữ desired revision chính xác.

CLI có hỗ trợ sync tới revision cụ thể:

~~~bash
argocd app sync payments-staging --revision "<APPROVED_CONFIG_COMMIT>"
~~~

Đó là lựa chọn operation theo revision và vẫn giữ parameter overrides theo semantics CLI, không tự sửa `spec.source.targetRevision` khỏi branch. Phải kiểm tra desired state sau đó và tránh có automation áp revision khác ngoài ý muốn. Với multiple sources cần xác định đầy đủ các revision tương ứng. [app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

Kiểm chứng staging tương tự dev, cộng những test tích hợp/phù hợp môi trường. Kết quả staging chỉ được coi là bằng chứng cho A nếu runtime và config đúng bộ đã ghi.

## 11. Promotion sang prod giữ A nhưng review config prod

Sau gate staging:

- Chọn lại **A từ hồ sơ đã duyệt**, không resolve một tag hoặc đọc “staging hiện tại” một cách mù.
- Đổi digest prod từ D0 sang A.
- Giữ namespace, replica và config prod đã được chấp thuận.
- Render và đánh giá mọi thay đổi.
- Kiểm tra dependency/data migration và khả năng rollback.
- Merge theo chính sách quyền/review.
- Sync theo cửa sổ/operation được cho phép.
- Kiểm tra runtime và nghiệp vụ sau triển khai.

Một sync window là điều kiện thời gian, không phải bằng chứng artifact đã qua staging. Approval promotion, policy thời gian và quyền sync cần được xem là các lớp riêng. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

Ví dụ thao tác lab:

~~~bash
argocd app get payments-prod --refresh
argocd app diff payments-prod
argocd app sync payments-prod
argocd app wait payments-prod --sync --health --timeout 180

kubectl --context=target-lab -n payments-prod \
  rollout status deployment/payments --timeout=180s
~~~

Đối chiếu requested/runtime artifact, trạng thái rollout, log/metrics và kiểm tra dịch vụ. Nếu ứng dụng cần thời gian quan sát sau Ready, ghi kết quả sau khoảng đó.

Bảng cuối kỳ vọng:

| Môi trường | Artifact | Config | Trạng thái kiểm chứng |
|---|---|---|---|
| dev | A | Dev config | PASS với bằng chứng tương ứng |
| staging | A | Staging config | PASS với bằng chứng tương ứng |
| prod | A | Prod config | Đã kiểm chứng sau triển khai |

Ba config có thể khác nhau; artifact được promotion là A.

## 12. Chặn stale approval và promotion chạy đồng thời

Một tình huống dễ sai:

~~~text
10:00 staging kiểm chứng A
10:10 PR prod cho A được duyệt
10:15 staging chuyển sang B
10:20 bot đọc digest hiện tại của staging rồi cập nhật prod
~~~

Nếu bot lấy B, approval cho A đã bị dùng sai. Cần promote định danh A đã ghi trong yêu cầu và bằng chứng, không lấy một con trỏ thay đổi.

Một approval nên ràng buộc tối thiểu:

~~~text
artifact digest
config/release input được duyệt
environment/target
bằng chứng kiểm thử
người/policy chấp thuận
thời điểm và điều kiện hết hiệu lực nếu có
~~~

Các biện pháp điều phối có thể gồm:

- Serialize các promotion cùng một môi trường/Application.
- Kiểm tra artifact hiện tại còn đúng expected prior state trước cập nhật.
- Kiểm tra PR không bị thay nội dung sau approval mà thiếu gate mới.
- Dùng candidate/release record bất biến thay vì “latest staging”.
- Làm thao tác idempotent: yêu cầu A đã được áp đúng thì kiểm chứng/hoàn tất, không tạo build mới.
- Dừng khi có conflict về desired state thay vì force overwrite.
- Đánh giá lại bằng chứng nếu chart, config, target hoặc điều kiện quan trọng thay đổi.

Không coi mọi config thay đổi đều buộc chạy lại toàn bộ test theo cùng một cách; policy nên nói rõ thay đổi nào làm mất hiệu lực gate. Nhưng không được im lặng gắn PASS cũ cho một bộ đầu vào khác.

## 13. Registry khác nhau giữa môi trường

Một tổ chức có thể cần registry dev/staging/prod riêng. Việc sao chép artifact không nên trở thành rebuild ngầm.

Quy trình cần làm rõ:

1. Chọn artifact nguồn A bằng digest.
2. Copy/mirror với công cụ và định dạng đã được kiểm chứng.
3. Kiểm tra digest/manifest/index và các platform ở đích.
4. Kiểm tra các layer/artifact cần thiết có thể tải.
5. Giữ hoặc thiết lập bằng chứng/chữ ký theo trust policy ở đích.
6. Ghi mapping nguồn/đích và artifact identity.
7. Kiểm tra target có quyền pull reference đích.

Không mặc định một thao tác retag/copy qua mọi tool/registry luôn giữ nguyên manifest digest. Chuyển đổi media type, đóng gói lại hoặc tạo index khác có thể đổi định danh.

Nếu digest đích khác, phải giải thích chính xác mối quan hệ và bằng chứng; không tuyên bố “đúng cùng bytes artifact” chỉ vì tên version giống. Với mục tiêu giữ nguyên artifact theo digest, chọn cách copy giữ manifest thích hợp và kiểm chứng.

SBOM, provenance, chữ ký hoặc OCI referrers không nên được mặc định đã copy theo image chính. Kiểm tra khả năng và policy của công cụ/registry thực tế.

## 14. Artifact ứng dụng và artifact cấu hình

Có ít nhất hai mô hình:

| Mô hình | Artifact giữ nguyên | Khác biệt môi trường |
|---|---|---|
| Image + cấu hình runtime | Image digest A | Values, ConfigMap/Secret reference, resource policy |
| Bundle manifest đã render | Bundle artifact cụ thể | Bundle có thể đã riêng cho môi trường hoặc còn phần biến đổi được định nghĩa |

Nếu đã render namespace/domain production vào một bundle, bundle dev và prod có thể không giống nhau dù dùng cùng image. Nên nói rõ “cùng image” thay vì gọi mọi output là cùng artifact.

Với Helm, pin cả chart và image khi đó là thành phần release cần giữ. Đổi chart ở prod trong khi chỉ giữ image A có thể thay resource/security/lifecycle; staging đã kiểm chứng chart khác chưa chứng minh bộ prod mới.

Với multiple sources, lưu revision của chart, values và các dependency. Với ApplicationSet, cần kiểm soát input sinh Application và source của child. Một digest trong values không đóng băng toàn bộ hệ thống.

## 15. Khi verification thất bại

### Trước khi prod nhận A

Nếu staging fail:

- Dừng promotion A sang prod.
- Xác định lỗi artifact, config, dependency hay target.
- Ghi kết quả FAIL/blocked với đúng input.
- Nếu sửa code và tạo artifact B, B là candidate mới.
- Nếu chỉ sửa config, ghi config mới và chạy lại gate phù hợp.
- Không chỉnh lại tag A sang B rồi giữ nguyên bằng chứng của A.

### Sau khi prod đã nhận A

Đánh giá phạm vi và kế hoạch ứng phó. Có thể cần giữ rollout, giảm traffic hoặc khôi phục artifact trước đó D0 bằng thay đổi desired state có review phù hợp mức sự cố.

Khôi phục không chỉ là thao tác runtime tạm thời:

~~~text
Cập nhật desired source của prod về bộ tốt
    → review diff và điều kiện dữ liệu
    → sync có kiểm soát
    → kiểm chứng runtime/dịch vụ
    → giữ nguồn Git và automation nhất quán
~~~

Nếu chỉ rollback live nhưng Git/root/ApplicationSet vẫn yêu cầu A, automation có thể áp lại A. Tài liệu autosync có các ràng buộc riêng về rollback; chọn luồng GitOps phù hợp và kiểm tra operation thực tế. [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Artifact cũ phải còn tải được. Rollback image không tự hoàn tác schema hoặc dữ liệu migration. Migration/hook image cũng cần định danh và kiểm chứng như phần của release.

## 16. Quan sát và hồ sơ promotion

Theo dõi đủ các lớp:

| Lớp | Bằng chứng |
|---|---|
| CI | Source, build run, artifact digest và kiểm tra artifact |
| GitOps | PR/merge commit, env path và diff được duyệt |
| Argo CD | Desired/resolved source, operation và sync result |
| Kubernetes | Workload/Pod spec, rollout và runtime image report |
| Dịch vụ | Functional check, error/latency và dữ liệu phù hợp |
| Quản trị | Approval đúng input/target, ngoại lệ và người chịu trách nhiệm |

Synced không đồng nghĩa artifact chắc chắn đã được kiểm thử ở môi trường trước. Healthy cũng không thay một phép thử nghiệp vụ.

Nếu một shared repo có commit mới chỉ sửa staging, dev có thể báo một config repository revision mới mà image digest vẫn là A. Vì vậy không chỉ nhìn commit mới/cũ để kết luận artifact đã đổi.

Ghi riêng desired artifact và observed artifact. Trong rollout có thể tạm có Pod D0 và A cùng tồn tại; thời điểm kết luận hoàn tất phải phù hợp tiêu chí rollout và quan sát.

## 17. Những lỗi làm mất ý nghĩa “đã kiểm chứng”

| Lỗi | Hệ quả |
|---|---|
| Build lại cho mỗi môi trường dưới cùng release ID | Bằng chứng kiểm thử không gắn chắc với nội dung cuối |
| Chỉ promote tag mutable | Reference có thể đổi sau phê duyệt |
| Copy toàn bộ overlay dev sang prod | Mang theo cấu hình không phù hợp |
| Duyệt A rồi bot lấy latest staging | Có thể deploy B bằng approval của A |
| Chỉ xem Argo CD xanh | Bỏ qua identity runtime và test dịch vụ |
| Pin image chính, bỏ migration/sidecar | Release còn artifact chưa kiểm chứng |
| Đổi chart ở prod nhưng giữ image A | Bộ manifest/security/lifecycle chưa được kiểm chứng tương đương |
| Không giữ artifact cũ | Rollback gặp lỗi pull |
| Sửa live mà không sửa desired source | Automation có thể áp lại trạng thái lỗi |
| Hai promotion force overwrite cùng path | Mất quyết định và bằng chứng của một candidate |
| Dùng PASS khi metrics/test không có dữ liệu | Không chứng minh đã đạt gate |
| Cùng source commit nhưng tạo image mới | Không đủ để gọi là cùng artifact |

## 18. Tiêu chí hoàn tất lab

Người học cần có:

1. Định danh artifact A và record CI/source tương ứng.
2. Bằng chứng dev thực sự chạy A.
3. PR staging chỉ promotion đúng A và giữ config staging.
4. Bằng chứng staging gắn A/config/target.
5. PR prod lấy A từ record đã duyệt.
6. Output render đúng namespace/resource và không có thay đổi ngoài mục tiêu.
7. Bằng chứng prod chạy artifact tương ứng và đạt kiểm tra sau rollout.
8. Phân biệt desired config revision với artifact digest.
9. Kế hoạch concurrency/stale approval và retry rõ.
10. Kế hoạch khôi phục có artifact cũ và giới hạn dữ liệu được ghi nhận.

Nếu thực hành trên cluster, cleanup đúng namespace/resource lab theo chính sách vòng đời, giữ kết nối/quyền cho tới khi cleanup hoàn tất. Không dọn registry artifacts cần giữ cho audit hoặc rollback ngoài kế hoạch đã chấp thuận.

## 19. Câu hỏi tự kiểm tra

1. Vì sao cùng source commit chưa bảo đảm hai build là cùng artifact?
2. Cùng image digest có bắt buộc cùng replica/endpoint giữa môi trường không?
3. Source commit, config commit và artifact digest trả lời ba câu hỏi nào?
4. Vì sao approval cho A không được dùng để deploy latest staging?
5. Cần kiểm tra gì ngoài Application Synced/Healthy?
6. Nếu chart đổi ở prod nhưng image A giữ nguyên, bằng chứng staging còn đủ không?
7. Sao chép qua registry cần kiểm chứng gì để giữ định danh artifact?
8. Runtime imageID và index digest cần đối chiếu ra sao khi nhiều architecture?
9. Khi config đổi mà artifact giữ nguyên, gate nào cần đánh giá lại?
10. Vì sao rollback phải đồng bộ với nguồn desired GitOps?

## Tài liệu tham khảo

- [Argo CD Automation from CI](https://argo-cd.readthedocs.io/en/stable/user-guide/ci_automation/): tách build/publish, cập nhật Git và sync.
- [Argo CD Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/): quản lý cấu hình và đầu vào bất biến.
- [Kubernetes Images](https://kubernetes.io/docs/concepts/containers/images/): tag/digest, pull policy và image platform.
- [Docker imagetools inspect](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/): xem artifact digest và manifest/index.
- [Kubernetes Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): overlay và image transformations.
- [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/): sync operation và revision.
- [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/), [Automated Sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): điều kiện sync và tương tác automation.
