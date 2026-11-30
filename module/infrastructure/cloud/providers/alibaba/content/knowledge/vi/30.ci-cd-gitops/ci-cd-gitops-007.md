# GitOps cho ACK với cấu hình được quản lý trong Git

## 1. Mục tiêu và tình huống thực tế

Trong module `CLOUD_PROVIDERS_ALIBABA`, ứng dụng thường chạy trên **Container Service for Kubernetes (ACK)**, lấy container image từ **Alibaba Cloud Container Registry (ACR)**, dùng **VPC**, **RAM**, **OSS**, cơ sở dữ liệu và các dịch vụ sự kiện. Khi nhiều nhóm cùng thao tác với Kubernetes bằng `kubectl apply`, Helm CLI, console và script CI, trạng thái thật của cluster có thể không còn khớp với cấu hình được review. Việc xác định **ai đã triển khai phiên bản nào**, **có thay đổi nào ngoài quy trình** và **cách trở về phiên bản an toàn** trở nên khó khăn.

**GitOps** là cách quản lý triển khai bằng cách giữ **trạng thái mong muốn (desired state)** ở Git và dùng **controller trong hệ thống triển khai** liên tục đối chiếu trạng thái thật với Git. Trong hệ sinh thái Alibaba Cloud, người học có thể tự cài **Argo CD** hoặc **Flux** trên ACK, hoặc dùng **ACK One GitOps** (Argo CD được ACK One Fleet quản lý) để phân phối cấu hình tới nhiều cluster.

Bài học thuộc chương **CI/CD và GitOps**, tập trung vào **GitOps cho ACK với cấu hình được quản lý trong Git**. Sau khi học, bạn có thể:

1. Giải thích mô hình **Git → render manifest → reconcile → ACK**, phân biệt CI và CD, desired state với observed state.
2. Thiết kế repository chứa **Kustomize base/overlays** cho dev, staging, production; quản lý phiên bản image ACR bằng tag bất biến hoặc digest.
3. Khai báo **Argo CD Application** trỏ tới Git và ACK, đọc các trạng thái `Synced`/`OutOfSync`, `Healthy`/`Degraded`, hiểu các lựa chọn `automated`, `prune`, `selfHeal`.
4. Tổ chức promotion qua PR, kiểm tra trước deploy, rollback bằng **Git revert**, xử lý drift và phân định quyền can thiệp khẩn cấp.
5. Kiểm soát quyền RAM/RBAC, Git, registry và secrets; tránh lưu credential hoặc Kubernetes Secret thô trong Git.
6. Giám sát độ trễ reconcile, sync failure, image pull failure, rollout và chi phí vận hành nhiều cluster.

**Bài toán xuyên suốt:** nhóm phát triển xây một API Spring Boot tên `order-api`, container Java được build trong CI và push tới ACR. Có hai ACK clusters: staging và production. Nhóm platform đặt GitOps controller, nhà phát triển chỉ sửa code và gửi pull request; production chỉ cập nhật sau khi người có trách nhiệm phê duyệt.

> **Lưu ý phạm vi:** các tên cluster, repository, domain, namespace và digest bên dưới là **mẫu minh họa**, không phải cấu hình hoạt động sẵn. Các quy trình đặc thù của ACK One GitOps được tham chiếu từ tài liệu Alibaba Cloud đến **29/11/2026**; điều kiện dịch vụ, region, add-on và version cần xác minh trên tài khoản đang dùng.

## 2. Bốn khái niệm nền tảng của GitOps

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Declarative** | Mô tả *hệ thống cần như thế nào*, không phải một chuỗi lệnh sửa thủ công | Kubernetes `Deployment`, `Service`, `Ingress`, `ConfigMap` trong Git |
| **Versioned & immutable history** | Mỗi thay đổi có commit, PR, tác giả, review và khả năng truy vết | PR đổi image digest ứng dụng |
| **Reconciliation** | Controller so sánh trạng thái Git và cluster, báo diff hoặc áp dụng để hội tụ | Argo CD hiển thị `OutOfSync` khi ai đó sửa image bằng `kubectl set image` |
| **Pull-based CD** | Controller đọc Git và thực thi deployment trong phạm vi được cấp quyền | CI không cần giữ kubeconfig có quyền deploy production |

**GitOps không có nghĩa “Git tự bảo mật hệ thống”.** Nếu người có quyền đẩy trực tiếp vào nhánh production hoặc controller có cluster-admin rộng, GitOps chỉ làm thay đổi được triển khai nhanh hơn, kể cả thay đổi sai. Cần branch protection, approvals, least privilege và validation trước khi sync.

### 2.1. Git là nguồn mong muốn, không phải nguồn của mọi trạng thái

Kubernetes chứa nhiều trường **runtime state** như `status`, `resourceVersion`, IP của Pod, endpoint, số replica do HPA điều chỉnh và giá trị controller khác quản lý. **Không commit các trường runtime** vào desired manifests. Git quản lý phần cấu hình được phép (ví dụ image, môi trường, resources, network policy), còn controller trong ACK sở hữu phần trạng thái quan sát.

Cùng lúc đó, **GitOps không thay thế CI**: build ứng dụng, chạy test, quét image, ký provenance và push ACR vẫn do CI đảm nhiệm. GitOps bắt đầu ở bước thay đổi mã triển khai (manifest/Helm values/Kustomize overlays), không chạy Maven hay build Docker khi Argo CD sync.

```mermaid
flowchart LR
    DEV["Developer: code commit"] --> CI["CI: test, scan, build"]
    CI --> ACR["ACR: image digest bất biến"]
    ACR --> PR["PR cập nhật deployment repo"]
    PR --> REVIEW["Review / policy / approval"]
    REVIEW --> GIT["Git: desired Kubernetes manifests"]
    GIT --> ARGO["Argo CD / ACK One GitOps"]
    ARGO --> ACK["ACK cluster: apply & reconcile"]
    ACK --> OBS["Rollout, health, logs, metrics"]
    OBS --> ARGO
```

### 2.2. CI/CD kiểu push khác GitOps kiểu pull

| Đặc điểm | Push deployment từ CI | Pull-based GitOps |
| --- | --- | --- |
| Nơi chứa quyền cluster | Thường ở CI runner/job, cần bảo vệ kubeconfig/token | Controller có quyền hạn trên cluster, CI chỉ đề xuất thay đổi Git |
| Nguồn lịch sử deploy | CI logs và thao tác deploy | Git commit/PR + Argo CD sync history |
| Phát hiện drift | Phải có job so sánh riêng | Argo CD liên tục so sánh Git với live Kubernetes |
| Tự sửa thay đổi ngoài quy trình | Không mặc định | Có thể bật `selfHeal` theo policy |
| Cách rollback | Chạy job hoặc lệnh deploy phiên bản trước | Revert/change Git, sync và xác minh rollout |
| Rủi ro | Pipeline bị chiếm quyền, config ở nhiều nơi | Repo/Argo CD bị chiếm quyền, prune hoặc self-heal sai |

Không nên vừa để CI chạy `kubectl apply` trực tiếp **vừa** để Argo CD quản lý đúng các resource đó. Hai tác nhân có thể liên tục ghi đè trạng thái của nhau và khó xác định owner.

## 3. Hai mô hình triển khai GitOps trên Alibaba Cloud

### 3.1. ACK One GitOps: Argo CD được quản lý

**ACK One Fleet** hỗ trợ GitOps bằng Argo CD được Alibaba Cloud vận hành. Khi bật GitOps trên Fleet và liên kết ACK clusters, nhóm có thể quản lý nhiều cluster qua giao diện/CLI Argo CD tập trung, có tích hợp đăng nhập và phân quyền.

Điều kiện thực hành điển hình:

1. Có **ACK One Fleet instance** và đã bật chức năng Fleet management.
2. Các ACK clusters mục tiêu được liên kết/đăng ký vào Fleet.
3. Bật GitOps cho Fleet; truy cập Argo CD console hoặc CLI theo hướng dẫn ACK One.
4. Kết nối Git repository với credential đọc được cấp quyền.
5. Tạo Application cho cluster/namespace được phép, chọn sync policy.
6. Cấu hình RAM, Argo CD Project/RBAC và quyền tới target cluster.

**Ưu điểm:** không phải tự vận hành Argo CD server/controller HA, TLS, nâng cấp và nhiều khía cạnh multi-cluster control plane. **Giới hạn:** phải tuân thủ các vùng/tính năng hỗ trợ của ACK One, quota và quyền của Fleet; không giả định nó thay mọi cấu hình của Argo CD tự quản.

### 3.2. Tự quản lý Argo CD trên ACK

Có thể cài Argo CD vào một namespace riêng (thường là `argocd`), dùng Helm chart/operator/manifests **chính thức** được pin version. Nhóm tự chịu trách nhiệm:

- HA, CPU/memory, backup/restore, TLS, ingress và truy cập Argo CD.
- Nâng cấp Argo CD/CRDs và xử lý lỗ hổng.
- Secrets để đọc Git và credential cluster, RBAC và AppProject.
- Giám sát controller/repo-server/application-controller và sự cố sync.

Argo CD tự quản phù hợp khi cần tự cấu hình sâu hoặc hiện chưa sử dụng ACK One Fleet, nhưng vận hành phức tạp hơn.

### 3.3. Flux CD như một lựa chọn

**Flux** cũng theo GitOps; dùng `GitRepository`/`OCIRepository`, `Kustomization` và `HelmRelease` để đối chiếu cluster với nguồn. Không cần Argo CD nếu tổ chức đã chọn Flux, nhưng **không chạy Flux và Argo CD cùng quản lý một resource**. Bài học thực hành dùng Argo CD/ACK One vì tích hợp GitOps chính thức trên Alibaba Cloud sử dụng Argo CD.

| Quyết định | Chọn ACK One GitOps | Chọn Argo CD tự quản |
| --- | --- | --- |
| Nhiều ACK clusters và muốn giảm vận hành controller | Rất phù hợp | Có thể, cần tự quản control plane |
| Cần native Fleet/SSO | Có tích hợp | Phải cấu hình tích hợp riêng |
| Muốn kiểm soát version/config sâu | Theo khả năng dịch vụ quản lý | Linh hoạt hơn, đổi lại phải vận hành |
| Chỉ một ACK cluster để học | Có thể nếu đã có Fleet | Có thể đơn giản hơn trong lab |
| Yêu cầu phân tách tenant/permission | Argo Projects/RBAC + tích hợp Fleet | Argo Projects/RBAC + cluster identities |

## 4. Chuẩn bị môi trường và các ranh giới bảo mật

### 4.1. Checklist trước khi bắt đầu

- **ACK:** cluster mục tiêu đang hoạt động, version được hỗ trợ; người vận hành có quyền xem cluster và tạo namespace, ServiceAccount theo phê duyệt.
- **Git:** repository deployment (GitHub, GitLab hoặc Git server nội bộ), branch protection, CODEOWNERS, PR reviews, audit.
- **ACR:** image repository trong region phù hợp, quyền CI push và quyền ACK pull được phân tách; không bật anonymous pull chỉ để xử lý lỗi credential khi image cần private.
- **GitOps:** ACK One Fleet đã enable GitOps hoặc Argo CD đã được cài, TLS truy cập quản trị, repo credentials hợp lệ.
- **Network/VPC:** cluster/GitOps controller có DNS/TLS tới Git và ACR, node có đường pull image, Security Group/NAT/private endpoint phù hợp.
- **RAM/Kubernetes RBAC:** không sử dụng RAM root AccessKey, không cấp cluster-admin cho mọi developer.
- **Observability:** `kubectl`/Argo CD UI, Events, CloudMonitor/ARMS/SLS và health endpoints.
- **Backup:** bản khai báo Git có version; tài nguyên stateful (PVC, database, OSS) cần backup độc lập với Git.

Với production, nên thiết lập môi trường **staging trước**, nhập một ứng dụng có thể rollback dễ rồi mở rộng dần. Có thể chạy lab không có Alibaba Cloud bằng cách thiết kế manifests và kiểm tra `kustomize build`; **không tuyên bố đã triển khai ACK** nếu chưa có cluster.

### 4.2. Ba bộ quyền không được nhầm lẫn

| Lớp | Cần cho ai | Quyền tối thiểu |
| --- | --- | --- |
| **Git repository** | CI cập nhật deployment repo, Argo CD đọc desired state | CI chỉ push vào branch/bot PR cần thiết; Argo CD thường read-only |
| **Alibaba Cloud RAM/ACR** | CI build/push image, node ACK pull private image | Token ngắn hạn hoặc role đúng repo, không dùng static key toàn account |
| **Kubernetes + Argo CD RBAC** | Controller sync Deployment/Service/ConfigMap vào namespace | AppProject giới hạn repos/destinations, cluster ServiceAccount/Role theo scope |

Quyền trên Git **không tự cấp** quyền Kubernetes; quyền Argo CD Project **không thay** cluster RBAC. Đồng thời, Argo CD controller có thể được cấu hình quá rộng dù developer chỉ có quyền PR, nên cần audit cả service account mà controller dùng.

## 5. Thiết kế Git repository: code và cấu hình triển khai

### 5.1. Hai repository hay một monorepo?

**Mẫu hai repo** thường dễ tách quyền:

- `order-api-source`: Spring Boot Java, unit/integration tests, Dockerfile, CI pipeline; không chứa kubeconfig/production secrets.
- `order-api-deploy`: Kubernetes manifests/Kustomize overlays, Argo CD Application/AppProject/ApplicationSet definitions, policy tests và lịch sử promotion.

Nếu dùng monorepo vẫn có thể GitOps, nhưng cần CODEOWNERS, protected paths, branch policies và phân biệt nguồn của source code với cấu hình production.

Ví dụ cấu trúc repository triển khai:

```text
order-api-deploy/
├── README.md
├── apps/
│   └── order-api/
│       ├── base/
│       │   ├── kustomization.yaml
│       │   ├── deployment.yaml
│       │   └── service.yaml
│       └── overlays/
│           ├── staging/
│           │   └── kustomization.yaml
│           └── production/
│               └── kustomization.yaml
├── argocd/
│   ├── projects/
│   │   └── order-team.yaml
│   └── applications/
│       ├── order-api-staging.yaml
│       └── order-api-production.yaml
└── policies/
    └── README.md
```

**Không lưu** `kubeconfig`, `.env` chứa key, `Secret` dạng base64, registry passwords hay AccessKey trong repo. Kubernetes `Secret.data` chỉ được encode base64, **không phải mã hóa an toàn**.

### 5.2. Chọn cách biểu đạt cấu hình

| Cách | Ưu điểm | Khi cân nhắc |
| --- | --- | --- |
| **Kubernetes YAML thuần** | Rõ ràng, dễ học, có thể diff trực tiếp | Ít biến thể |
| **Kustomize base + overlays** | Dùng chung resource, khác image/replicas/namespace theo môi trường | Nhiều môi trường, cần review diff |
| **Helm chart + values** | Template/chart ecosystem rộng, phù hợp nhiều parameters | Cần kiểm soát chart version và values |
| **Jsonnet/CUE hoặc CMP** | Khả năng tùy biến cao | Chỉ khi tổ chức có năng lực quản trị công cụ render |

Bài này dùng **Kustomize** để tránh một hệ thống templating phức tạp. Argo CD hỗ trợ Kustomize và Helm, nên nguyên lý GitOps vẫn giữ nguyên khi thay cách render.

## 6. Thực hành Kustomize cho ứng dụng Spring Boot

### 6.1. Base Deployment

File `apps/order-api/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  labels:
    app.kubernetes.io/name: order-api
spec:
  replicas: 2
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app.kubernetes.io/name: order-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-api
    spec:
      serviceAccountName: order-api
      containers:
        - name: order-api
          # Base placeholder: overlay phải ghi đè trước khi deploy.
          image: order-api:replace-me
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 25
            periodSeconds: 10
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 200m
              memory: 384Mi
            limits:
              memory: 768Mi
          securityContext:
            allowPrivilegeEscalation: false
            runAsNonRoot: true
            runAsUser: 10001
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
```

**Giả định:** image chạy được bằng UID 10001, không cần ghi vào root filesystem, đã có Spring Boot Actuator và endpoint `/actuator/health/liveness`, `/actuator/health/readiness`. Nếu ứng dụng cần thư mục tạm hoặc log file, phải gắn `emptyDir`/PVC được giới hạn quyền/dung lượng; không tự tắt `readOnlyRootFilesystem` để chữa lỗi.

`serviceAccountName: order-api` yêu cầu ServiceAccount đã được tạo bằng **cấu hình được quản lý riêng** hoặc thêm vào base. Ở phần lab, tạo thêm file sau:

File `apps/order-api/base/serviceaccount.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: order-api
automountServiceAccountToken: false
```

Ứng dụng không gọi Kubernetes API nên không cần tự mount token. Nếu sử dụng RRSA để truy cập dịch vụ Alibaba Cloud, cần thiết kế ServiceAccount và projected token theo integration chính thức; không sao chép cấu hình này nguyên xi.

### 6.2. Base Service và kustomization

File `apps/order-api/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: order-api
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: order-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

File `apps/order-api/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
  - serviceaccount.yaml
commonLabels:
  app.kubernetes.io/part-of: order-platform
```

**Lưu ý:** ví dụ dùng `commonLabels` cho mục đích giảng dạy; Kustomize có thể thay đổi selector khi thêm label vào những resource đã tồn tại. Với triển khai production, cân nhắc `labels` với `includeSelectors` theo phiên bản Kustomize, và **không tùy tiện đổi selector immutable** của Deployment đang chạy.

### 6.3. Overlay staging

File `apps/order-api/overlays/staging/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: order-staging
resources:
  - ../../base
images:
  - name: order-api
    newName: registry.ap-southeast-1.aliyuncs.com/example/order-api
    newTag: "git-a1b2c3d"
replicas:
  - name: order-api
    count: 1
```

### 6.4. Overlay production

File `apps/order-api/overlays/production/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: order-production
resources:
  - ../../base
images:
  - name: order-api
    newName: registry.ap-southeast-1.aliyuncs.com/example/order-api
    # Thay PLACEHOLDER bằng 64 ký tự hex từ ACR/CI.
    digest: sha256:REPLACE_WITH_REAL_SHA256_DIGEST
replicas:
  - name: order-api
    count: 3
```

**Tại sao production dùng digest?** Tag có thể bị ghi lại nếu registry/policy không chặn. Digest `sha256:...` xác định **nội dung image** được build; để rollback đáng tin, lưu cả digest cũ và metadata provenance. Với multi-platform manifest list, phải biết digest đang tham chiếu manifest list hay một kiến trúc cụ thể, và tương thích node.

### 6.5. Kiểm tra bản render trước khi push

Trên máy quản trị đã cài `kubectl` có Kustomize hoặc bản Kustomize CLI tương thích:

```bash
# Chỉ render local: không thay đổi ACK.
kubectl kustomize apps/order-api/overlays/staging
kubectl kustomize apps/order-api/overlays/production

# Nếu có công cụ standalone:
kustomize build apps/order-api/overlays/staging

# Có thể đưa output qua validator được phê duyệt trong CI,
# rồi kiểm tra policy, schema, resource limits và image provenance.
```

Đọc kỹ kết quả: namespace, replicas, image, Service selector, probe và securityContext phải khớp yêu cầu. Đặc biệt không để `order-api:replace-me` hoặc digest mẫu lọt vào môi trường thật. `kubectl apply -k` là thao tác triển khai trực tiếp; khi đã chọn Argo CD làm owner, **không dùng để deploy thường xuyên**, chỉ dùng render/validate ở CI.

## 7. Xây image bằng CI, lưu trong ACR và cập nhật Git

### 7.1. Chia rõ trách nhiệm CI và GitOps

```mermaid
sequenceDiagram
    participant Dev as Developer
    participant CI as CI Runner
    participant ACR as Container Registry
    participant Git as Deployment Git
    participant Argo as ACK One GitOps / Argo CD
    participant ACK as ACK Cluster
    Dev->>CI: Merge code & chạy pipeline
    CI->>CI: Test, dependency scan, build, image scan
    CI->>ACR: Push image version bất biến
    ACR-->>CI: Image digest
    CI->>Git: Tạo PR đổi digest/tag overlay
    Git-->>Dev: Review & approval
    Dev->>Git: Merge PR
    Argo->>Git: Theo dõi commit/manifest
    Argo->>ACK: Sync resources theo quyền
    ACK-->>Argo: Sync & health state
```

**CI** cần quyền **push ACR repository** nhưng không nhất thiết có kubeconfig production; **Argo CD** cần quyền **đọc Git** và apply manifests vào ACK, nhưng không cần mã nguồn ứng dụng hay secret để build.

### 7.2. Đặt tên và khả năng truy xuất image

Một release nên gắn:

- Git commit SHA của source, ID build và version dependency quan trọng.
- Tag bất biến hoặc digest ACR; không deploy production bằng `latest`.
- Kết quả unit/integration tests, SAST/secret scan, container vulnerability scan, SBOM và provenance khi tổ chức hỗ trợ.
- Image digest được ghi vào **deployment repository**, không phụ thuộc việc CI build ra tag mới.

Ví dụ luồng (pseudocode CI, không chứa credential):

```text
on source merge to main:
  1. mvn -B verify
  2. build OCI image for Java application
  3. scan dependencies + image; enforce policy gate
  4. push ACR image tag "git-<short-commit>"
  5. fetch the immutable image digest from ACR
  6. create deployment-repo PR:
       apps/order-api/overlays/staging/kustomization.yaml
       images.digest = "sha256:<actual-digest>"
  7. wait for PR approval and checks
  8. Argo CD reconciles after merge
```

Để tránh tag dạng “commit” nhưng vẫn bị ghi đè, bật bảo vệ tag/registry policy và pin digest ở production. Pull image private từ ACR phải có quyền **read/pull**; quyền này khác quyền **write/push** của CI.

### 7.3. ACK pull image riêng tư từ ACR

Tùy edition và ngày tạo ACR, có thể dùng:

1. `imagePullSecrets` do một controller bảo mật quản lý và rotate, không đưa docker password thô vào Git.
2. `aliyun-acr-credential-helper` của ACK theo phiên bản/region/edition hỗ trợ để lấy credential tạm thời.
3. Tích hợp **RRSA/RAM role** theo loại cluster và thành phần; kiểm tra cross-account/cross-region khi dùng ACR Enterprise Edition.

**Giới hạn quan trọng cập nhật 2026:** credential-free add-on cho **ACR Personal Edition** chỉ hỗ trợ instance được tạo **trước hoặc vào 08/09/2024** theo chính sách nhà cung cấp; từ **28/05/2026** việc pull Personal Edition qua cơ chế này phải khớp vùng cấu hình. Với ACR Enterprise Edition cần xác minh model helper/cluster version và cấu hình cross-account. Không mở registry public chỉ vì lỗi `ImagePullBackOff`.

## 8. Khai báo Argo CD Application cho ACK

### 8.1. Kết nối repository và cluster

Với **ACK One GitOps**, vào Fleet/GitOps system, kết nối deployment repo bằng **deploy key/token chỉ đọc**, liên kết clusters qua Fleet và kiểm tra thông tin cluster đã đăng ký. Với **Argo CD tự quản**, cấu hình repository, credentials và cluster permissions theo quy trình riêng.

Các lệnh **quan sát** khi đã có `argocd` CLI và phiên đăng nhập hợp lệ:

```bash
argocd version --client
argocd repo list
argocd cluster list
argocd proj list
```

Không tự giả định cluster có tên `in-cluster` hoặc server URL `https://kubernetes.default.svc`. **ACK One Fleet dùng danh sách clusters đã đăng ký**; lấy đúng `name`/`server` từ console/CLI và dùng trong `Application.spec.destination`.

### 8.2. Staging: tự đồng bộ, nhưng chưa auto-prune

Manifest `argocd/applications/order-api-staging.yaml` (sửa repository, cluster và namespace trước khi dùng):

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: order-api-staging
  namespace: argocd
spec:
  project: order-team
  source:
    repoURL: https://git.example.com/platform/order-api-deploy.git
    targetRevision: main
    path: apps/order-api/overlays/staging
  destination:
    name: ack-staging
    namespace: order-staging
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - PruneLast=true
```

**Ý nghĩa:**

- `targetRevision: main` chọn nhánh được bảo vệ; Argo CD theo dõi commit mới. Trong hệ thống cần freeze release có thể pin Git tag/SHA do CI tạo.
- `path` trỏ đúng overlay; Argo CD tự nhận Kustomize khi có `kustomization.yaml`.
- `automated.enabled: true` cho controller tự sync nếu có diff.
- `selfHeal: true` cho phép khôi phục thay đổi live trái Git ở các field được quản lý, khi điều kiện reconcile cho phép.
- `prune: false` nghĩa là **không tự xóa** resource đã biến mất khỏi Git. Điều này an toàn hơn khi bắt đầu adoption; về sau có thể bật có điều kiện.
- `PruneLast=true` có ý nghĩa khi thực sự prune. Nó không biến `prune: false` thành auto-prune.

**Điểm cần lưu ý:** `metadata.namespace: argocd` trong ví dụ là namespace Argo CD **tự quản** hoặc nơi chứa Application CRs theo cài đặt; với **ACK One Fleet**, có thể cần tạo Application qua Argo CD UI/CLI hoặc apply ở **Fleet control plane**, không áp manifest này vào namespace của ACK workload tùy tiện. Tài liệu ACK One quy định cơ chế kết nối Fleet, không coi target cluster luôn có Application CRD.

### 8.3. Production: dùng manual sync + approval

Manifest `argocd/applications/order-api-production.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: order-api-production
  namespace: argocd
spec:
  project: order-team
  source:
    repoURL: https://git.example.com/platform/order-api-deploy.git
    targetRevision: main
    path: apps/order-api/overlays/production
  destination:
    name: ack-production
    namespace: order-production
  syncPolicy:
    # Không khai báo automated: production cần sync thủ công.
    syncOptions:
      - PruneLast=true
```

**Manual sync** không có nghĩa luôn an toàn: người được cấp quyền Argo CD vẫn có thể sync manifest có lỗi. Cần bắt buộc PR approval và kiểm tra change/rollout. Khi áp dụng production, vào Argo CD UI/CLI xem `diff` và `sync plan` trước; sau khi được phê duyệt mới thực hiện:

```bash
# Quan sát; thay đúng app name và quyền Argo CD đã cấp.
argocd app get order-api-production
argocd app diff order-api-production

# Chỉ thực thi sau khi QA/approval đã hoàn tất.
argocd app sync order-api-production
argocd app wait order-api-production --health --sync --timeout 300
```

Lệnh `argocd app wait` chỉ kiểm tra trạng thái do Argo CD/Kubernetes report; không thay thế smoke test HTTP, metric p95, database migration test và điều kiện kinh doanh.

### 8.4. Thực tế tạo Application

**Argo CD tự quản:** quản trị viên có thể khởi tạo AppProject/Application bằng `kubectl apply` **một lần** vào control-plane namespace `argocd`; sau đó đưa chính Argo CD/ApplicationSet vào quản lý khai báo theo quy trình bootstrap.

**ACK One GitOps:** dùng **Argo CD Console hoặc CLI** được tích hợp với Fleet; không giả định kubeconfig target cluster có thể quản lý Application CRD. Các bước logic là: thêm repo → chọn project/target cluster → khai báo path/branch/sync policy → Create → Sync/monitor.

## 9. AppProject và quyền multi-tenant

### 9.1. Chặn Application triển khai vào nơi không được phép

Argo CD **AppProject** giới hạn nguồn Git và đích deploy. Ví dụ tự quản Argo CD:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: order-team
  namespace: argocd
spec:
  description: Order API application delivery
  sourceRepos:
    - https://git.example.com/platform/order-api-deploy.git
  destinations:
    - name: ack-staging
      namespace: order-staging
    - name: ack-production
      namespace: order-production
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
    - group: ""
      kind: ServiceAccount
```

**Nhận xét:** AppProject là **lớp policy Argo CD**, không phải cluster RBAC. `namespaceResourceWhitelist` ở ví dụ hạn chế các loại resource namespace-scoped, nhưng cần hiểu các loại resource khác có được phép do default/project rules hay không; kiểm tra chính sách thực tế khi áp dụng. Trong production, tránh wildcard `sourceRepos: ["*"]` hay destinations trỏ tất cả namespaces, nhất là với nhóm multi-tenant.

Với ACK One GitOps, các bước phân quyền cụ thể còn bao gồm RAM/SSO, Argo CD local users/groups và Project RBAC. Team application không cần quyền sửa AppProject hoặc đăng ký cluster mới.

### 9.2. Quyền theo vai trò

| Vai trò | Git | Argo CD | Kubernetes/ACK |
| --- | --- | --- | --- |
| Developer | Tạo PR source và overlay dev/staging | Read-only ứng dụng hoặc sync dev theo policy | Không cần cluster-admin |
| Release manager | Phê duyệt PR production | Sync application production có ghi audit | Không cần kubeconfig write trực tiếp |
| Platform/SRE | Quản lý AppProject, repo, cluster registrations | Quản trị theo trách nhiệm | Role/ClusterRole cần thiết, không mở rộng vô hạn |
| Security | Review policy, secret integration, signing/provenance | Audit logs, read-only | Kiểm tra RAM/RBAC/KMS |
| CI robot | Push ACR, tạo PR deployment repo | Không cần quyền sync nếu pull-based | Không giữ kubeconfig production |

Nên có quy trình **break-glass** cho tình huống khẩn cấp, được ghi nhận lý do, thời hạn và cách đưa thay đổi về Git sau sự cố. Không để mọi người dùng trực tiếp `kubectl edit` trong production và sau đó bật `selfHeal` làm thay đổi mất đi mà không có thông báo.

## 10. Reconciliation: sync, health, drift và deletion

### 10.1. Hai trạng thái độc lập

**Sync status** trả lời: "Manifest live có khớp phiên bản Git đã render không?"

- `Synced`: không thấy diff có ý nghĩa giữa desired và live theo quy tắc compare.
- `OutOfSync`: có diff — có thể do Git đã đổi chưa sync, admin sửa bằng `kubectl`, HPA/controller sửa field hoặc resource thiếu.

**Health status** trả lời: "Resource có hoạt động theo health check của Argo CD không?"

- `Healthy`: resources đáp ứng health assessment hiện hành.
- `Progressing`: đang rollout hoặc chờ readiness.
- `Degraded`: workload có vấn đề (CrashLoopBackOff, rollout không đạt, health check thất bại...).
- `Unknown`/`Missing`: chưa đánh giá được hoặc resource không tồn tại.

Một ứng dụng **Synced nhưng Degraded** vẫn là sự cố: Kubernetes có đúng manifest nhưng container không start/không pull image/không kết nối DB. Một ứng dụng **OutOfSync nhưng Healthy** vẫn cần xem diff trước khi kết luận phải sửa ngay.

### 10.2. Các cờ đồng bộ phải hiểu kỹ

| Thiết lập | Tác động | Nguy cơ |
| --- | --- | --- |
| `automated.enabled: true` | Khi diff và thỏa điều kiện, sync tự động | Merge nhầm có thể triển khai ngay |
| `selfHeal: true` | Reconcile thay đổi live trái Git | Ghi đè xử lý khẩn cấp qua console/kubectl |
| `prune: true` | Có thể tự xóa resource không còn trong Git | Xóa nhầm Service/PVC/CRD nếu cấu hình quản lý không tốt |
| `allowEmpty: true` (với prune) | Cho phép application về tập resource rỗng | Nguy cơ xóa toàn bộ app khi path/config bị lỗi |
| `ignoreDifferences` | Bỏ qua diff ở field cụ thể | Che drift bảo mật nếu ignore quá rộng |
| `retry` | Retry sync bị lỗi theo backoff | Cần deadline và alert; không che config sai bằng vô hạn retry |

**Khởi đầu an toàn:** dev/staging có thể dùng auto sync, `selfHeal: true` và `prune: false`; production manual. Chỉ bật auto-prune sau khi đã kiểm thử deletion, ownership của resource và chính sách dữ liệu. Không bật `allowEmpty` trong bài lab.

### 10.3. Tình huống drift do ai đó sửa image bằng kubectl

Giả sử Git yêu cầu digest `sha256:AAA...` nhưng operator chạy:

```bash
# Đây là minh họa hành động gây drift; KHÔNG chạy trên production.
kubectl set image deployment/order-api \
  order-api=registry.example.com/example/order-api:temporary-debug \
  -n order-staging
```

Argo CD có thể báo `OutOfSync`; nếu `selfHeal` bật, controller sẽ đưa image về Git sau vòng reconcile. Nếu tắt self-heal, app có thể ở trạng thái out of sync chờ manual/commit change.

**Runbook:** đối chiếu Argo CD diff, Git commit, Kubernetes Events, audit log và change ticket. Nếu thay đổi live là fix khẩn cấp hợp lệ, tạo PR sửa Git càng sớm càng tốt, cân nhắc tạm dừng auto sync theo quy trình. Nếu thay đổi trái phép, revert về Git rồi xem lại RAM/RBAC. Không bật `ignoreDifferences: all` để che cảnh báo.

### 10.4. Khi HPA thay số replicas

HPA có thể điều chỉnh `spec.replicas` của Deployment, trong khi Git khai báo một giá trị tĩnh. Để tránh nhiễu:

- Ưu tiên kiến trúc HPA với policy rõ ràng, không để Kustomize và HPA tranh quyền replicas trên mọi vòng sync.
- Nếu cần `ignoreDifferences`, giới hạn đúng **Deployment, namespace và field `/spec/replicas`**; không ignore toàn bộ `spec`.
- Với Argo CD, `ignoreDifferences` chủ yếu ảnh hưởng so sánh; nếu muốn cách sync **tôn trọng ignored fields**, xem tùy chọn `RespectIgnoreDifferences=true` và hành vi đồng bộ thực tế.
- Review các controller khác như Kruise Rollout, admission webhook, service mesh sidecar, KEDA và trạng thái được chúng quản lý.

## 11. Promotion từ staging sang production

### 11.1. Quy trình release theo Git

1. CI build image digest mới, test và quét bảo mật.
2. CI hoặc image updater tạo **PR thay đổi staging overlay**.
3. Merge PR sau validation, Argo CD auto sync staging.
4. Chạy smoke/integration/E2E trên staging, kiểm tra `Healthy`, latency, lỗi, database compatibility.
5. Tạo **PR production overlay** cập nhật **chính digest đã qua staging**; review bởi release owner.
6. Sau merge, release manager xem diff trong Argo CD production và **manual sync**.
7. Thực hiện rolling/canary, theo dõi metrics và điều kiện dừng rollout.
8. Ghi Git SHA, image digest, time UTC, approver, incident/change ID và bằng chứng test.

Không rebuild “cùng tag” riêng cho production: như vậy dễ tạo image khác dù source giống. **Promote cùng artifact immutable**, hoặc ký/đối chiếu provenance.

### 11.2. ACK One GitOps + ACR pipeline tích hợp

Theo best practices ACK One cập nhật 2026, có thể dùng **ACR Enterprise Edition** thực hiện CI, ACK One GitOps **Image Updater** phát hiện image mới và ghi thay đổi tag/digest vào deployment Git, sau đó Argo CD đồng bộ.

Luồng mẫu:

```text
Commit code → ACR build & push image
   → Image Updater lọc phiên bản hợp lệ
   → Git write-back (commit hoặc PR theo policy)
   → Argo CD detects Git change
   → Dev deploy tự động
   → Staging/Production dùng approval + canary rollout
```

Các prerequisite của ví dụ chính thức gồm Fleet/GitOps, repository riêng cho source/deployment và thành phần rollout tại cluster nhận. **Không mặc định chức năng image updater luôn sẵn hoặc an toàn**: quyền ghi Git của robot phải được hạn chế, có filter tag/version, và cần branch protection để không bypass review production. Với promotion qua nhiều region/cluster, đọc kỹ các bước bổ sung và khác biệt topology.

### 11.3. Canary và progressive delivery

**RollingUpdate** mặc định của Kubernetes giảm gián đoạn nhưng không cho đủ điều khiển tỉ lệ traffic ở mọi trường hợp. Khi cần, dùng **Argo Rollouts** hoặc **Kruise Rollout** được ACK One GitOps hướng dẫn, kết hợp ALB/Ingress/service mesh có tương thích và metric gate.

Một kế hoạch canary mẫu:

| Giai đoạn | Tỉ lệ traffic mới giả định | Điều kiện tiếp tục |
| --- | ---: | --- |
| Bước 1 | 5% | Lỗi 5xx và p95 trong SLO, không có crash |
| Bước 2 | 25% | DB/OSS latency ổn định, không tăng memory |
| Bước 3 | 50% | Không có regression nghiệp vụ, rollback path khả dụng |
| Bước 4 | 100% | Health & SLO pass theo thời gian quan sát đủ dài |

Tỉ lệ trên là **ví dụ**, không phải cách Argo Rollouts tự tính khi thiếu traffic router. Canary theo replica count không bảo đảm traffic ratio chính xác, nhất là khi session pinning hoặc lưu lượng không đều.

## 12. Rollback trong GitOps và phục hồi khi sync lỗi

### 12.1. Rollback ưu tiên bằng Git revert

Vì **Git là desired state**, cách rollback bền vững nhất là **PR revert commit thay image digest/config**, merge rồi sync lại. Cách này giữ lịch sử quyết định, không xung đột với auto reconciliation. Ví dụ:

```bash
# Chạy trong deployment repository đã review quyền/branch.
git log --oneline -- apps/order-api/overlays/production/

# Tạo nhánh sửa, revert commit xấu (đúng SHA).
git switch -c rollback/order-api-production
git revert <commit-that-changed-production-overlay>

# Mở PR tới nhánh được bảo vệ, rồi sync theo production policy.
```

`git revert` không hoàn tác **dữ liệu đã ghi bởi ứng dụng**, database migration không tương thích, xóa object OSS hoặc side effect của worker; cần kế hoạch rollback schema/event/queue và backup độc lập.

### 12.2. Vì sao không dùng Argo CD rollback button tùy tiện?

Theo Argo CD docs, `argocd app rollback` **không hoạt động khi automated sync đang bật**; lịch sử rollback của controller có thể bị Git state mới ghi đè khi controller reconcile. Với production manual có thể dùng rollback trong một tình huống đã kiểm soát, nhưng sau đó vẫn cần chỉnh Git để desired state thống nhất. Nếu dùng staging auto sync, ưu tiên revert Git.

### 12.3. Runbook khi Argo CD sync không thành công

| Triệu chứng | Nơi kiểm tra | Hành động |
| --- | --- | --- |
| `ComparisonError` / repository unreachable | Argo CD repo credentials, DNS, TLS, Git URL/branch | Sửa quyền read-only/certificate, không tắt TLS verification |
| Render Kustomize/Helm lỗi | `argocd app manifests`, `kustomize build`, chart version | Sửa YAML/schema, PR rồi reconcile |
| `Forbidden` khi apply | Cluster RBAC, AppProject destinations/whitelist | Chỉnh quyền tối thiểu, không cấp cluster-admin mặc định |
| `ImagePullBackOff` | `kubectl describe pod`, ACR region/credential helper | Xác minh digest, imagePullSecrets, RAM, network |
| `CrashLoopBackOff` | Logs, config, probes, CPU/memory | Sửa ứng dụng/config, rollback release khi cần |
| `Synced/Degraded` | Kubernetes rollout/health, application logs | Không đồng nghĩa sync success = business success |
| `OutOfSync` liên tục | HPA, mutating webhook, field ownership | Dùng ignore differences hẹp hoặc sửa ownership |
| Prune xóa nhầm resource | Git diff, Application history, policy | Dừng auto-prune, khôi phục qua Git/backup |
| Ứng dụng bị xóa khi thay Git path | Prune/allowEmpty/namespace/branch changes | Review deletion risk, ngăn auto-prune production |
| Repo có credential lộ | Git history, CI logs, Argo repo secret | Thu hồi/rotate, incident response, policy scan |

## 13. Secrets, configuration và dữ liệu nhạy cảm

### 13.1. Không đưa Secret thô vào Git

`Secret.data` của Kubernetes chỉ là **base64-encoded**, không phải encryption at rest trong Git. Nếu commit raw `Secret`, bất kỳ người đọc repo đều có thể giải mã dữ liệu. Cần một trong các mẫu được tổ chức hỗ trợ:

- **External Secrets Operator** đọc secret từ hệ thống quản lý secrets (chẳng hạn Alibaba Cloud KMS Secrets Manager qua provider/integration được hỗ trợ) và tạo Kubernetes Secret trong cluster với RAM/RRSA/quyền tối thiểu.
- **Secrets Store CSI Driver** hoặc cơ chế mount secret được Alibaba Cloud/ACK hỗ trợ, với refresh và authorization rõ ràng.
- **SOPS + age/KMS** lưu ciphertext trong Git, giải mã chỉ trong pipeline/controller tin cậy, quản lý key và audit riêng.
- **Sealed Secrets** hoặc công cụ tương đương nếu đã quản trị key và phạm vi cluster, có chính sách backup/restore.

Không triển khai cùng lúc nhiều cơ chế với ownership mơ hồ. Khi chuyển giữa cluster/region, đảm bảo decrypt key hoặc IAM/RAM permissions đã được cấp hợp lệ; Git chứa ciphertext không đủ để ứng dụng đọc được secret nếu KMS mất hoặc role bị sai.

### 13.2. Configuration thông thường và secrets khác nhau

| Thông tin | Nơi quản lý | Ghi chú |
| --- | --- | --- |
| Replicas, image digest, resources, port, probe | Git/Kustomize/Helm | Có thể review và diff |
| Feature flag không nhạy cảm | Git hoặc config service | Có kế hoạch rollout |
| DB password/API token | KMS Secrets Manager hoặc secret backend chuyên dụng | Không commit plaintext/base64 |
| ACR pull credential | Credential helper/RRSA hoặc Secret được controller quản lý | Scope và rotation |
| RAM role name / service account mapping | Git nếu không chứa secret | Kiểm soát privilege escalation |
| TLS private key | Secret backend chuyên dụng | Certificate lifecycle và quyền đọc |
| Database migration state | Database/tool migration | Không tự xóa/revert bằng prune |

Cần kết hợp **KMS/OSS/VPC/RAM** của Alibaba Cloud với Kubernetes RBAC. Một Pod có `ServiceAccount` không tự được phép đọc OSS/RDS/KMS; quyền đó phải được gắn qua cơ chế identity được hỗ trợ và audit.

## 14. GitOps cho nhiều cluster và nhiều nhóm

### 14.1. ApplicationSet

**Argo CD ApplicationSet** sinh nhiều `Application` từ một template với danh sách cluster/environment, giảm sao chép config. Ví dụ chỉ triển khai **staging** và **test** (đều auto sync theo policy giống nhau):

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: order-api-nonprod
  namespace: argocd
spec:
  generators:
    - list:
        elements:
          - env: staging
            cluster: ack-staging
            namespace: order-staging
          - env: test
            cluster: ack-test
            namespace: order-test
  template:
    metadata:
      name: "order-api-{{env}}"
    spec:
      project: order-team
      source:
        repoURL: https://git.example.com/platform/order-api-deploy.git
        targetRevision: main
        path: "apps/order-api/overlays/{{env}}"
      destination:
        name: "{{cluster}}"
        namespace: "{{namespace}}"
      syncPolicy:
        automated:
          enabled: true
          prune: false
          selfHeal: true
```

Ví dụ đòi repository có **overlay test** và AppProject cho phép namespace `order-test`, cluster `ack-test`. **Chưa có hai điều kiện đó thì đây chỉ là template**, không thể apply ngay. Với production manual, nên dùng Application hoặc ApplicationSet riêng có policy tương ứng, không nhét production vào AppSet auto-sync không điều kiện. ApplicationSet quản lý Application con; đổi sync policy trực tiếp trên Application con có thể bị controller ApplicationSet ghi lại.

### 14.2. Tách multi-tenant qua Argo CD Project

Nếu nhiều team dùng chung ACK One GitOps instance:

- Tách AppProject theo team/namespace/cluster và repo được phép.
- Phân biệt quyền tạo Application, sync, override parameters, quản lý repository và AppProject.
- Hạn chế destinations, resource kinds và người được phê duyệt production.
- Có tenant quota, Namespace ResourceQuota/LimitRange và Pod security admission.
- Kiểm tra Project RBAC cùng với RAM/SSO của ACK One Fleet.

Không cho team application tự thêm source repo không kiểm soát hoặc thay destination sang namespace hệ thống như `kube-system`.

## 15. Quan sát và kiểm soát chi phí GitOps

### 15.1. Metric và log quan trọng

| Chỉ số | Ý nghĩa | Cách phản ứng |
| --- | --- | --- |
| Số application `OutOfSync` kéo dài | Manifest Git và live bị khác | Kiểm tra drift, PR chưa sync hoặc controller |
| Số application `Degraded` | Workload chưa đạt health | Điều tra readiness, images, config, dependencies |
| Sync duration / failure rate | Độ trễ và độ tin cậy CD | Kiểm tra repo-server, cluster API, timeout |
| Git revision → production live time | Thời gian promotion | Phân biệt chờ phê duyệt và lỗi reconcile |
| ImagePullBackOff rate | ACR credential/network/digest | Xem Events, helper logs và registry |
| Controller CPU/RAM/reconcile queue | Capacity GitOps control plane | Scale/tune theo tài liệu, tránh quét quá thường xuyên |
| Drift remediation lead time | Thời gian xử lý live changes ngoài Git | Review owner và break-glass |
| Rollback frequency / failed rollouts | Chất lượng release | Cải thiện tests, canary và policy gates |
| ACR storage/image retention | Dung lượng image | Xóa tag cũ theo policy nhưng giữ digest rollback cần thiết |
| ACK compute/network và Fleet service usage | Chi phí vận hành GitOps | Đối chiếu billing theo region/edition |

Có thể kết hợp **CloudMonitor/ARMS**, **Simple Log Service (SLS)**, Kubernetes Events và Argo CD metrics/notifications theo cách triển khai. GitOps controller cung cấp trạng thái rollout, nhưng không thay các metric nghiệp vụ như `POST /orders` lỗi thanh toán hoặc độ trễ DB/RDS.

### 15.2. Tác động chi phí

GitOps giúp giảm thao tác thủ công, nhưng vẫn có chi phí:

- ACK node/pod resources, API server/reconcile workload.
- Argo CD tự quản (server/controller/repo-server) hoặc chi phí dịch vụ ACK One theo mô hình đang áp dụng.
- ACR image build, storage, pull traffic, vulnerability scanning.
- Git hosting/CI runner minutes, policy checks.
- SLS/ARMS/CloudMonitor logs, metrics và alert.
- KMS/secret manager, private network và backup resources.

Đặt polling interval/webhook có kiểm soát để tránh API quota/throttling; không dùng image updater quét registry mỗi giây mà không có nhu cầu. Các giá và hạn mức phải lấy từ **region, edition và thời điểm** cụ thể; bài này không đưa một đơn giá cố định.

## 16. Bảo mật chuỗi cung ứng và governance

**GitOps đảm bảo truy vết cấu hình, không tự chứng minh artifact là an toàn.** Một pipeline có thể build đúng image từ mã độc được merge hoặc lấy dependency đã bị đầu độc. Xây kiểm soát theo từng lớp:

1. **Git:** branch protection, required reviewers, CODEOWNERS, signed commits khi có chính sách, repository deploy private và audit.
2. **CI:** dependency/SAST/secret scans, tests, SBOM, build isolation, provenance/attestation; không đưa static AccessKey vào workflow.
3. **ACR:** repository access minimum, image scan/signature/immutability phù hợp edition; pin digest trước production.
4. **GitOps controller:** cập nhật bản vá, TLS, repo credential read-only, AppProject scope, permission to target clusters.
5. **ACK admission:** Kubernetes RBAC, Pod Security Admission, policies từ OPA Gatekeeper/Kyverno theo cluster được hỗ trợ; không chấp nhận privileged/container root trừ ngoại lệ được duyệt.
6. **Runtime:** Security Center và log/metric/trace của ACK, NetworkPolicy/Security Groups, RAM/RRSA/KMS, secret rotation.
7. **Change management:** dev auto, production manual/canary; audit ai phê duyệt thay Git và ai nhấn Sync.

### 16.1. Rủi ro hay gặp với `prune` và resource stateful

Một manifest Git quản lý `PersistentVolumeClaim` hoặc database operator. Nếu auto-prune xóa manifest, Kubernetes có thể xóa PVC và tùy **reclaim policy** có thể mất dữ liệu. **Git revert không chắc khôi phục data**. Với resource stateful:

- Tách data layer khỏi GitOps app có nguy cơ prune, hoặc đặt chính sách sync/prune phù hợp.
- Có backup độc lập, snapshot/restore test và deletion protection khi tính năng hỗ trợ.
- Đánh giá kỹ `Prune=false` (annotation), resource finalizers và behavior controller.
- Không đặt `allowEmpty: true` ở production nếu không có guardrail mạnh.

## 17. Runbook và bảng xử lý sự cố

| Sự cố | Triệu chứng | Khoanh vùng |
| --- | --- | --- |
| Repo không kết nối | `ComparisonError`, failed fetch | Git URL/branch, deploy key/token, network DNS/TLS |
| Repo đã cập nhật nhưng cluster chưa đổi | `OutOfSync` hoặc Application chưa refresh | App targetRevision/path, manual vs automated, reconciliation |
| Application `Synced` nhưng ứng dụng lỗi | `Degraded`/CrashLoopBackOff | Pod Events/logs, probes, DB/OSS, image/startup |
| Cluster không có trong destination | Argo CD không nhận cluster name | ACK One Fleet association, cluster registration, AppProject |
| Sync bị Forbidden | RBAC/AppProject giới hạn | Kiểm tra namespace, ServiceAccount, role, destination |
| Image không pull được | `ImagePullBackOff` | ACR region, private network, helper/Secret, digest |
| Drift liên tục sau sync | HPA/webhook thay field | Xác định field ownership, `ignoreDifferences` hẹp |
| Lỡ thay live config và bị self-heal | Config bị controller đưa về Git | Ghi break-glass và PR chính thức; điều chỉnh policy tạm có phê duyệt |
| Rollback xong lại bị auto sync lên bản lỗi | Git vẫn trỏ digest lỗi | Revert Git và sync, không chỉ dùng nút rollback |
| Auto-prune xóa resource | Resource biến mất khỏi Git | Dừng pruning, phục hồi manifest/data backup theo quy trình |
| AppSet ghi đè cấu hình Application | Sửa Application con trực tiếp | Chỉnh ApplicationSet template và sync policy nguồn |
| Secret lộ trong repo | Có Secret.data hoặc env key | Thu hồi/rotate, đánh giá exposure trong Git history, dùng secret backend |
| Cấu hình prod bị áp vào staging | Sai overlay/path/cluster/namespace | PR check, Project restrictions, policy tests |
| Chi phí tăng | Reconcile quá dày, registry/image storage, log volume | Capacity monitoring và billing alerts |

### 17.1. Runbook: Argo CD OutOfSync không rõ nguyên nhân

1. Ghi lại **app name, target cluster, namespace, desired Git SHA, live revision, time UTC**.
2. Xem `argocd app get` và `argocd app diff`; phân loại resource và field cụ thể.
3. Đối chiếu PR gần nhất, release history, Kubernetes Events, `kubectl get ... -o yaml` và controller đang quản lý field.
4. Nếu Git thay đổi hợp lệ nhưng production manual chưa sync, chờ approval. Nếu live drift trái phép, rollback bằng controller theo change process.
5. Nếu diff do HPA/webhook, sửa ownership hoặc `ignoreDifferences` hẹp; không bỏ qua toàn bộ manifest.
6. Sync lại, chờ health, chạy smoke test và đóng incident cùng bằng chứng.

### 17.2. Runbook: Pod ImagePullBackOff với ACR

1. Xem `kubectl describe pod` và Events để biết lỗi auth, not found, TLS, DNS, quota hay architecture.
2. Xác nhận **full image name** và **digest** có trong ACR đúng region và repository.
3. Kiểm tra mạng node tới endpoint ACR (VPC/NAT/Private Link theo kiến trúc).
4. Xác minh `aliyun-acr-credential-helper`/ServiceAccount/imagePullSecrets và quyền RAM, đặc biệt ACR Personal Edition mới và cross-region.
5. Nếu digest không có, rollback PR về image digest đã test; **không sửa tag latest** để che lỗi.
6. Theo dõi trạng thái rollout, log ứng dụng và health sau khi pull thành công.

### 17.3. Runbook: production deploy lỗi sau khi sync

1. Đánh dấu release đang lỗi; hạn chế promotion mới.
2. Ghi image digest, Git SHA, App sync history, metrics, trace và database migration đã chạy.
3. Nếu có canary, ngừng tăng traffic và chuyển lại bản khỏe theo controller.
4. Tạo PR **revert production overlay** về digest đã kiểm thử, review nhanh theo quy trình incident.
5. Sync production có kiểm soát, kiểm tra `Healthy`/`Synced` và SLO kinh doanh.
6. Điều tra root cause ở CI, manifest, dependency, registry, secret và database; bổ sung test/policy để tránh tái diễn.

## 18. Thực hành end-to-end với ACK

### Phần A — tổ chức repository

1. Tạo source repository Java/Spring Boot và deployment repository.
2. Tạo Kustomize `base`, `overlays/staging` và `overlays/production` như ví dụ.
3. Chạy `kubectl kustomize`/`kustomize build`, đảm bảo mọi container có requests/limits, probes, UID không phải root và namespace đúng.
4. Thêm branch protection và review rule: staging có 1 reviewer, production có owner release + security review khi thay privilege/ingress.

### Phần B — build và push ACR

1. Build/test image trong CI staging; quét lỗ hổng/dependencies.
2. Push image tới ACR private repository, lấy digest thật.
3. Tạo PR cập nhật overlay staging; **không** lưu credential registry vào repo.
4. Đọc kết quả CI/policy, merge nếu đạt.

### Phần C — tạo Argo CD Application

1. Bật ACK One GitOps trên Fleet (hoặc dùng Argo CD tự quản ở cluster test), kết nối repository chỉ đọc.
2. Kiểm tra cluster names qua `argocd cluster list`; tạo AppProject với repo/destination được phép.
3. Tạo `order-api-staging` có auto sync/self-heal, auto-prune tắt; quan sát `Synced` và `Healthy`.
4. Mở PR production với cùng digest, review và manual sync; chạy smoke test HTTP và giám sát rollout.
5. Chỉ ghi "đã triển khai ACK" khi có bằng chứng từ cluster/Argo CD thật.

### Phần D — kiểm chứng drift và rollback

1. Trong **staging**, sửa một annotation không nhạy cảm hoặc image của Deployment bằng thao tác đã được cho phép.
2. Quan sát `OutOfSync` và `selfHeal`, ghi thời điểm controller hội tụ về desired Git.
3. Tạo một commit cấu hình sai có kiểm soát trên nhánh thử nghiệm hoặc canary test; chứng minh `Degraded` không đồng nghĩa `OutOfSync`.
4. Revert Git, kiểm tra Argo CD sync/health, không chạy thử prune resource stateful thật.
5. Ghi lại rollback time và các hiện tượng Kubernetes/ACR.

### Phần E — kiểm tra bảo mật và vận hành

1. Xác minh chỉ CI push image, Argo CD đọc repo, developer không có cluster-admin.
2. Kiểm tra `AppProject` giới hạn namespace/destination; thử request sync vượt quyền trong lab và ghi nhận bị từ chối.
3. Không commit Secret thô; mô tả tích hợp KMS/external secret có quyền tối thiểu.
4. Xây dashboard `OutOfSync`, `Degraded`, sync failure, ImagePullBackOff và Git SHA → live time.
5. Đề xuất cảnh báo cho ứng dụng production `Degraded` kéo dài và controller không reconcile được vì mạng/Git.

**Tiêu chí hoàn thành:** có repo khai báo rõ base/overlays, image ACR digest xác định được, PR pipeline và AppProject/Argo CD Application hợp lệ; staging tự đồng bộ, production có bước phê duyệt; giải thích được `prune`/`selfHeal`; drift test và rollback theo Git đều có bằng chứng; secrets không xuất hiện dạng plaintext/base64 trong Git; nêu rõ những thành phần cần test ở tài khoản ACK thật.

## 19. Câu hỏi ôn tập

1. Tại sao CI cần push image vào ACR nhưng không nhất thiết có kubeconfig production?
2. `Synced` khác `Healthy` như thế nào khi Pod `CrashLoopBackOff`?
3. Nếu Argo CD tự đồng bộ với `selfHeal`, khi admin sửa live Deployment để xử lý sự cố có thể xảy ra điều gì?
4. Vì sao không bật `prune: true` và `allowEmpty: true` ngay khi import mọi resource vào GitOps?
5. Dùng Kustomize overlays lợi gì so với sao chép toàn bộ `deployment.yaml` cho từng môi trường?
6. Tại sao digest bất biến giúp promotion/rollback đáng tin hơn `latest`?
7. `AppProject` bảo vệ điều gì và vì sao còn cần RAM/Kubernetes RBAC?
8. Khi HPA thay `replicas`, nên thiết kế field ownership/ignoreDifferences ra sao?
9. Vì sao Git revert không đủ để phục hồi database migration hoặc dữ liệu bị xóa?
10. Khi ACK One Fleet có nhiều cluster, ApplicationSet giúp gì và rủi ro nào xuất hiện nếu tất cả clusters dùng một auto-sync policy?

## 20. Tài liệu tham khảo

- [Alibaba Cloud — ACK One GitOps overview](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/user-guide/gitops-overview): Fleet, managed Argo CD, multi-cluster GitOps và tích hợp SSO.
- [Alibaba Cloud — ACK One GitOps best practices](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/best-practice-overview): kết hợp CI, ACR, GitOps, Image Updater, dev/staging/production và canary.
- [Alibaba Cloud — Build a CI/CD pipeline using ACK One GitOps and ACR](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/build-a-ci-cd-pipeline-with-ack-one-gitops-and-acr): hướng dẫn ACR Enterprise Edition và workflow qua deployment repo.
- [Alibaba Cloud — Deploy an application using ACK One GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/deploy-an-application-using-ack-one-gitops): connect repository, tạo Application, sync và cập nhật.
- [Alibaba Cloud — Configure multi-tenant permissions for ACK One GitOps](https://www.alibabacloud.com/help/en/ack/distributed-cloud-container-platform-for-kubernetes/use-cases/configure-multi-tenant-permissions-for-ack-one-gitops): project-scoped RBAC và các nhóm quyền.
- [Alibaba Cloud — aliyun-acr-credential-helper](https://www.alibabacloud.com/help/en/ack/product-overview/aliyun-acr-credential-helper): credential-free image pull và giới hạn ACR Personal Edition.
- [Alibaba Cloud — Cross-account ACR image pulls](https://www.alibabacloud.com/help/en/acr/user-guide/use-secret-free-components-to-pull-images-across-accounts): RRSA, RAM role và quyền.
- [Argo CD — Application specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/): AppProject, sources, destinations, sync policy.
- [Argo CD — Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/): `automated`, `selfHeal`, `prune`, `allowEmpty` và semantics.
- [Argo CD — Diff customization](https://argo-cd.readthedocs.io/en/stable/user-guide/diffing/): `ignoreDifferences` và field ownership.
- [Argo CD — Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/): resource ordering, hooks và release tasks.
- [Argo CD — ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/): quản lý nhiều Application bằng templates/generators.
- [Kubernetes — Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/): base/overlay và render resources.
- [Flux — GitOps Toolkit](https://fluxcd.io/flux/): lựa chọn controller GitOps khác khi cần.

*Tài liệu này phục vụ bước viết nội dung kiến thức, chưa phải vòng kiểm định học thuật/Content QA cuối cùng. Trước khi dùng trong production, xác minh phiên bản Argo CD/ACK One Fleet, cluster/region, quyền RAM/RBAC, add-ons, Image Updater, ACR edition và bảng giá hiện hành.*

