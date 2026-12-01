# Tổ chức cấu hình development, staging và production

Ba môi trường thường chạy cùng một sản phẩm nhưng có mục đích, dữ liệu, quyền và tốc độ thay đổi khác nhau. Cấu hình GitOps cần thể hiện được phần nào dùng chung, phần nào khác có chủ ý và phiên bản nào được phép chạy tại từng nơi. Chép ba bộ manifest rồi sửa tay dần sẽ khó giữ nhất quán; để mọi môi trường dùng một nguồn không có ranh giới cũng dễ triển khai nhầm.

Bài này tổ chức cấu hình bằng base và ba overlay Kustomize, ánh xạ mỗi môi trường vào Application/destination riêng, rồi thực hành chọn revision độc lập. Cuối bài, bạn có thể đọc một bản cấu hình và xác định nó thuộc môi trường nào, từ nguồn nào, do ai kiểm soát và thay đổi sẽ đi tới đâu.

## 1. Xác định mục đích trước khi tạo thư mục

| Môi trường | Mục đích chính | Đặc điểm cấu hình thường gặp | Tiêu chí chấp nhận điển hình |
| --- | --- | --- | --- |
| Development | Phản hồi nhanh cho phát triển/tích hợp sớm | Dữ liệu thử, log chi tiết, phụ thuộc sandbox, có thể thay đổi thường xuyên | Build/tích hợp cơ bản hoạt động, cấu hình hợp lệ |
| Staging | Kiểm chứng ứng viên phát hành trong điều kiện đại diện | Cấu trúc gần production ở các đặc tính cần kiểm tra, credential/dữ liệu riêng | Luồng nghiệp vụ, migration, tương thích và rollout đáp ứng kế hoạch |
| Production | Phục vụ người dùng/hệ thống thực tế | Quyền, dữ liệu, domain và chính sách vận hành chính thức | Tiêu chí sẵn sàng, quan sát, phê duyệt và phục hồi của dịch vụ |

Bảng này là khung thiết kế, không quy định development phải thiếu bảo vệ hoặc staging phải bằng production về mọi kích thước. Staging cần giống ở những đặc tính có ý nghĩa đối với phép kiểm tra. Nếu staging dùng database engine hay cơ chế ingress khác production, kết quả kiểm thử phải được hiểu trong giới hạn đó.

Tên `staging` không tự bảo đảm một phiên bản đã được kiểm chứng. Một quy trình cần nêu rõ kiểm tra nào diễn ra ở đây, dùng dữ liệu gì và bằng chứng nào cho phép chuyển tiếp.

## 2. Tách ba loại quyết định

### 2.1. Cấu trúc ứng dụng dùng chung

Ví dụ: các Deployment/Service thuộc dịch vụ, tên container, cổng nội bộ, cấu trúc ConfigMap và mặc định hợp lệ. Đây là phần phù hợp với base hoặc chart có phiên bản.

Cần biết phạm vi ảnh hưởng khi sửa phần dùng chung. Nếu cả ba Application theo cùng branch, một thay đổi base có thể làm desired state của cả ba cùng đổi dù chỉ một thư mục base bị sửa.

### 2.2. Khác biệt cố hữu của môi trường

Ví dụ: hostname, endpoint phụ thuộc, namespace/cluster, mức log, tham chiếu secret, khả năng quan sát và một số giới hạn năng lực. Những giá trị này đi theo môi trường, không được sao chép nguyên trạng từ development sang production khi promotion.

Một timeout khác giữa staging và production có thể hợp lệ nếu có lý do và người sở hữu. Nhưng khác biệt không được giải thích sẽ làm việc kiểm chứng khó tin cậy hơn. Nên có bảng so sánh và lý do cho các giá trị quan trọng.

### 2.3. Lựa chọn phiên bản phát hành

Ví dụ: Git SHA manifest, image digest, Helm chart version và values revision. Development có thể ở phiên bản mới, staging ở ứng viên đang kiểm tra và production vẫn ở bản ổn định trước đó.

Promotion thường thay lựa chọn phiên bản tại môi trường đích. Nó không có nghĩa thay production bằng toàn bộ thư mục development, bao gồm cả endpoint và credential.

Có thể biểu diễn:

```text
Desired state của môi trường
  = cấu trúc được chọn tại một revision
  + cấu hình riêng của môi trường
  + destination và chính sách được phép
```

## 3. Quyết định nơi đặt và nơi chạy

### 3.1. Thư mục, repository và cluster là các ranh giới khác nhau

| Lựa chọn | Giải quyết điều gì? | Điều không tự giải quyết |
| --- | --- | --- |
| Ba thư mục overlay | Biểu diễn khác biệt cấu hình dễ so sánh | Quyền ghi từng môi trường trong Git |
| Repository production riêng | Có thể tạo ranh giới quyền/review/credential riêng | Đảm bảo ứng dụng/runtime an toàn nếu quyền cluster vẫn quá rộng |
| Namespace riêng | Tách tên tài nguyên namespaced và hỗ trợ phạm vi quyền/chính sách | Cách ly mạng/tài nguyên/tin cậy hoàn chỉnh |
| Cluster riêng | Tách control plane và phạm vi vận hành cluster theo thiết kế | Chống mọi lỗi nếu Git/credential/automation vẫn có quyền rộng |
| Application/AppProject riêng | Tách desired state, operation và chính sách Argo CD | Thay thế quyền Git hoặc kiểm tra đầu ra render |

Chia môi trường theo namespace trong một cluster có thể phù hợp cho lab hoặc một số nhu cầu. Khi cần mức tách biệt cao hơn, đánh giá cluster riêng cùng quyền truy cập và chi phí vận hành thực tế. Namespace cần đi cùng các cơ chế như RBAC, quota và network policy phù hợp; xem [Multi-tenancy của Kubernetes](https://kubernetes.io/docs/concepts/security/multi-tenancy/).

### 3.2. Một branch với ba thư mục là mô hình dễ quan sát

```text
app-config/
├── apps/demo/base/
├── apps/demo/overlays/development/
├── apps/demo/overlays/staging/
├── apps/demo/overlays/production/
└── control/
```

Mô hình này cho phép review khác biệt giữa môi trường trong một cây cấu hình. Nếu dùng branch theo môi trường, cần quản lý merge/cherry-pick và xung đột để không mang nhầm endpoint hoặc giá trị môi trường khác sang production.

Branch theo môi trường không tự sai, nhưng nên có lý do cụ thể và quy trình chuyển thay đổi rõ ràng. Không dùng tên branch `prod` như một thay thế cho review bắt buộc và giới hạn credential.

Nếu các nhóm có miền tin cậy/quyền khác nhau, có thể giữ base/chart dùng chung và values/overlay production ở repository riêng. Khi ấy phải quản lý revision của các nguồn liên quan, tránh dependency không được ghim làm kết quả render cũ thay đổi.

## 4. Phân loại cấu hình để tránh kế thừa nhầm

| Loại cấu hình | Nơi đặt tham khảo | Ví dụ |
| --- | --- | --- |
| Cấu trúc Kubernetes chung | Base/chart | Tên workload, Service, định dạng cấu hình |
| Giá trị môi trường không nhạy cảm | Overlay/values theo môi trường | Log level, hostname, endpoint sandbox |
| Lựa chọn bản phát hành | Cấu hình promotion hoặc pin của từng Application | Git SHA, image digest, chart version |
| Credential/giá trị bí mật | Hệ thống quản lý secret được phê duyệt | Mật khẩu DB, API token |
| Destination/quyền Argo CD | Cấu hình điều khiển được bảo vệ | Cluster server, namespace, AppProject |
| Giá trị do controller khác quản lý | Thiết kế quyền sở hữu trường tương ứng | Một số trường do autoscaler/operator điều khiển |

Tránh đặt endpoint production làm mặc định trong base rồi trông chờ mọi overlay development luôn nhớ ghi đè. Với giá trị bắt buộc theo môi trường, dùng kiểm tra rõ ràng để đầu ra thiếu/sai bị phát hiện trước triển khai.

ConfigMap chỉ dành cho dữ liệu không nhạy cảm. Repository private và giá trị Secret mã hóa base64 không thay thế cơ chế quản lý bí mật. Có thể lưu tham chiếu tới secret được cấp tại destination theo giải pháp nền tảng; xem [Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

## 5. Mô hình Application cho ba môi trường

```mermaid
flowchart LR
    B[Base ứng dụng] --> D[Overlay development]
    B --> S[Overlay staging]
    B --> P[Overlay production]
    D --> AD[Application development]
    S --> AS[Application staging]
    P --> AP[Application production]
    AD --> ND[Destination development]
    AS --> NS[Destination staging]
    AP --> NP[Destination production]
```

Mỗi Application có source path, revision, project và destination được khai báo rõ. Các namespace có thể dùng cùng tên resource bên trong, vì identity còn bao gồm namespace và cluster.

Không dùng một Application để chuyển qua lại namespace development rồi production như cách promotion. Destination là nơi app quản lý tài nguyên; đổi nó còn kéo theo câu hỏi về tài nguyên ở đích cũ. Nên giữ Application của từng môi trường ổn định và thay revision/cấu hình được chọn.

Có thể sinh ba Application bằng ApplicationSet từ danh sách được quản trị. Tuy nhiên tên `environment` trong generator không tự áp dụng chính sách; template vẫn phải tạo đúng project, source path, server và namespace.

## 6. Lab: base và ba overlay Kustomize

### 6.1. Phạm vi và điều kiện

Lab triển khai một ConfigMap cho từng môi trường trong ba namespace của cùng cluster thử nghiệm. Tên `production` trong lab chỉ là nhãn học tập; bài không thao tác production thật. Không có Pod hay kết nối API thực tế, nên lab chỉ kiểm chứng cấu hình Git/Kubernetes, không kiểm chứng ứng dụng sẵn sàng.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Repository cấu hình | `https://git.example.com/platform/environment-demo.git` |
| Kubernetes context | `gitops-lab` |
| Namespace Argo CD | `argocd` |
| Argo CD CLI context | `lab-control` |
| Namespace development | `env-demo-development` |
| Namespace staging | `env-demo-staging` |
| Namespace production | `env-demo-production` |

Cần Argo CD đã hoạt động, repository đọc được, công cụ Git/kubectl/argocd và quyền seed AppProject/Application trong lab. Thay URL/context bằng giá trị thật và bảo đảm các tên chưa thuộc ứng dụng khác.

Cấu trúc nguồn:

```text
environment-demo/
├── apps/demo/
│   ├── base/
│   │   ├── kustomization.yaml
│   │   └── configmap.yaml
│   └── overlays/
│       ├── development/
│       │   ├── kustomization.yaml
│       │   └── environment-patch.yaml
│       ├── staging/
│       │   ├── kustomization.yaml
│       │   └── environment-patch.yaml
│       └── production/
│           ├── kustomization.yaml
│           └── environment-patch.yaml
└── control/
    ├── projects.yaml
    ├── development-app.yaml
    ├── staging-app.yaml
    └── production-app.yaml
```

Kustomize hỗ trợ base dùng chung và overlay tham chiếu base để tùy biến. Ví dụ dùng trường `patches`; xem [Bases and Overlays](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/#bases-and-overlays).

### 6.2. Base không mang danh tính môi trường thật

`apps/demo/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`apps/demo/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
  labels:
    learning.example.com/lab: environment-configuration
data:
  release: v1
  environment: unset
  logLevel: info
  apiEndpoint: https://replace-me.invalid
  requestTimeout: "5s"
  experimentalFeature: "false"
```

Các giá trị `unset`/`replace-me.invalid` là dấu hiệu cần được overlay thay thế và kiểm tra. Chúng không phải cơ chế validation tự động. Không đưa base này vào một Application triển khai trực tiếp.

`release` là dữ liệu minh họa cho phiên bản trong bài. Với workload thực tế, cần chọn artifact thực như image digest/chart version; đổi chuỗi này trong ConfigMap không tự build hoặc thay image.

### 6.3. Development

`apps/demo/overlays/development/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/demo/overlays/development/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  environment: development
  logLevel: debug
  apiEndpoint: https://api.development.example.test
  requestTimeout: "3s"
  experimentalFeature: "true"
```

### 6.4. Staging

`apps/demo/overlays/staging/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/demo/overlays/staging/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  environment: staging
  logLevel: info
  apiEndpoint: https://api.staging.example.test
  requestTimeout: "5s"
  experimentalFeature: "false"
```

Staging giữ cấu trúc và một số lựa chọn giống production để kiểm chứng điều kiện chính thức, nhưng endpoint vẫn riêng. Nếu feature toggle bật ở development nhưng tắt ở production, cần nêu rõ phạm vi tính năng được kiểm tra ở staging. Không coi phép kiểm tra với toggle tắt là bằng chứng cho hành vi khi bật.

### 6.5. Production

`apps/demo/overlays/production/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
patches:
  - path: environment-patch.yaml
```

`apps/demo/overlays/production/environment-patch.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: demo-settings
data:
  environment: production
  logLevel: info
  apiEndpoint: https://api.production.example.test
  requestTimeout: "5s"
  experimentalFeature: "false"
```

Các hostname `example.test` chỉ là dữ liệu mẫu; lab không truy cập các endpoint này. ConfigMap data đều là chuỗi, nên các giá trị boolean/timeout được biểu diễn rõ bằng chuỗi.

### 6.6. Render cả ba trước khi commit

Từ thư mục gốc repository:

```powershell
kubectl kustomize apps/demo/overlays/development
kubectl kustomize apps/demo/overlays/staging
kubectl kustomize apps/demo/overlays/production
```

Đối chiếu:

| Khóa | Development | Staging | Production |
| --- | --- | --- | --- |
| `release` | v1 | v1 | v1 |
| `environment` | development | staging | production |
| `logLevel` | debug | info | info |
| `apiEndpoint` | Endpoint development | Endpoint staging | Endpoint production |
| `requestTimeout` | 3s | 5s | 5s |
| `experimentalFeature` | true | false | false |

Mỗi đầu ra có đúng một ConfigMap `demo-settings`, không còn sentinel và không có Secret/Namespace/Application. Hai nơi cùng một giá trị vẫn có thể khai báo rõ ở overlay nếu muốn reviewer thấy quyết định của môi trường; tránh thêm tầng kế thừa khó theo dõi chỉ để giảm vài dòng.

Commit, review và push đầy đủ base/overlay. Lấy SHA đầy đủ đã merge trên remote, gọi là `C1`:

```powershell
git fetch origin
git rev-parse origin/main
```

Các file control tạo sau có thể tham chiếu SHA `C1`. Cả ba Application ban đầu chọn cùng snapshot nhưng render các overlay khác nhau.

## 7. Tạo project và Application với ánh xạ tường minh

### 7.1. Project cho từng namespace lab

Tạo `control/projects.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: env-demo-development
  namespace: argocd
spec:
  description: Cau hinh development cua lab
  sourceRepos:
    - https://git.example.com/platform/environment-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: env-demo-development
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: env-demo-staging
  namespace: argocd
spec:
  description: Cau hinh staging cua lab
  sourceRepos:
    - https://git.example.com/platform/environment-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: env-demo-staging
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
---
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: env-demo-production
  namespace: argocd
spec:
  description: Cau hinh production gia lap cua lab
  sourceRepos:
    - https://git.example.com/platform/environment-demo.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: env-demo-production
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay ba URL bằng repository thật. AppProject hỗ trợ hạn chế nguồn, destination và loại tài nguyên; xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Các project lab không cho tạo Namespace, Secret, Deployment hoặc tài nguyên cluster-scoped. Với workload thật, cấp thêm đúng kind cần thiết sau khi review; không mở tất cả chỉ để bỏ qua một lỗi permission.

Ba project không tự tạo quyền Git theo thư mục. Người có quyền sửa manifest Application hoặc project cũng có thể tác động ánh xạ môi trường. Phần control cần thuộc luồng quản trị được bảo vệ, còn quyền vận hành app/project được cấp theo chính sách tổ chức.

### 7.2. Application development

`control/development-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: env-demo-development
  namespace: argocd
  labels:
    learning.example.com/lab: environment-configuration
    learning.example.com/environment: development
spec:
  project: env-demo-development
  source:
    repoURL: https://git.example.com/platform/environment-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/demo/overlays/development
  destination:
    server: https://kubernetes.default.svc
    namespace: env-demo-development
  syncPolicy: {}
```

### 7.3. Application staging

`control/staging-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: env-demo-staging
  namespace: argocd
  labels:
    learning.example.com/lab: environment-configuration
    learning.example.com/environment: staging
spec:
  project: env-demo-staging
  source:
    repoURL: https://git.example.com/platform/environment-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/demo/overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: env-demo-staging
  syncPolicy: {}
```

### 7.4. Application production của lab

`control/production-app.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: env-demo-production
  namespace: argocd
  labels:
    learning.example.com/lab: environment-configuration
    learning.example.com/environment: production
spec:
  project: env-demo-production
  source:
    repoURL: https://git.example.com/platform/environment-demo.git
    targetRevision: REPLACE_WITH_CONFIG_COMMIT_C1
    path: apps/demo/overlays/production
  destination:
    server: https://kubernetes.default.svc
    namespace: env-demo-production
  syncPolicy: {}
```

Thay URL và cả ba placeholder bằng SHA `C1` thật đã push. Không thêm `source.directory` vì các path chứa Kustomize; Argo CD nhận diện `kustomization.yaml`. Xem [Kustomize trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

`metadata.namespace: argocd` là nơi lưu đối tượng Application. `spec.destination.namespace` là nơi triển khai ConfigMap. Đừng nhầm hai namespace này khi copy manifest giữa môi trường.

`syncPolicy: {}` không bật automated sync. Bài dùng sync thủ công để quan sát thứ tự; đây không phải quy định rằng production thật luôn phải manual. Có thể dùng auto-sync với review/Git policy và các điều kiện phát hành phù hợp khi thiết kế đã đáp ứng yêu cầu.

## 8. Bootstrap và kiểm tra trước sync

### 8.1. Chuẩn bị namespace

Kiểm tra context và các tên lab:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab -n argocd get applications.argoproj.io
```

Chỉ tạo namespace sau khi xác nhận đây là phạm vi thử nghiệm riêng:

```powershell
kubectl --context gitops-lab create namespace env-demo-development
kubectl --context gitops-lab create namespace env-demo-staging
kubectl --context gitops-lab create namespace env-demo-production
```

Nếu đã tồn tại, kiểm tra ownership và nội dung trước khi dùng lại. Không xóa namespace chỉ để lệnh tạo chạy thành công.

Commit/review các file control theo quy trình quản trị. Từ thư mục repository, với lab độc lập:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/projects.yaml
kubectl --context gitops-lab -n argocd apply -f control/development-app.yaml
kubectl --context gitops-lab -n argocd apply -f control/staging-app.yaml
kubectl --context gitops-lab -n argocd apply -f control/production-app.yaml
```

Nếu Application/AppProject đã do App of Apps hoặc công cụ khác sở hữu, đưa cấu hình vào nguồn đó rồi triển khai qua luồng tương ứng. Không tạo hai nguồn cùng đối soát một tài nguyên.

Với repository private, cấu hình quyền đọc riêng qua cơ chế nền tảng; không đưa Git credential vào base/overlay. `kubectl --context` chọn Kubernetes context, còn `argocd --argocd-context` chọn kết nối Argo CD CLI.

### 8.2. Xem ánh xạ live

Ví dụ đọc Application development:

```powershell
$dev = kubectl --context gitops-lab -n argocd get application env-demo-development -o json | ConvertFrom-Json
[pscustomobject]@{
  Project = $dev.spec.project
  Repository = $dev.spec.source.repoURL
  Revision = $dev.spec.source.targetRevision
  Path = $dev.spec.source.path
  Server = $dev.spec.destination.server
  Namespace = $dev.spec.destination.namespace
}
```

Lặp lại với staging/production. Đối chiếu:

| Application | Project | Source path | Namespace đích |
| --- | --- | --- | --- |
| `env-demo-development` | `env-demo-development` | `apps/demo/overlays/development` | `env-demo-development` |
| `env-demo-staging` | `env-demo-staging` | `apps/demo/overlays/staging` | `env-demo-staging` |
| `env-demo-production` | `env-demo-production` | `apps/demo/overlays/production` | `env-demo-production` |

Cả ba dùng SHA `C1` và server của cluster lab. Không có app trỏ base hoặc root repository.

### 8.3. Xem manifest và diff từng môi trường

```powershell
argocd app get env-demo-development --refresh --argocd-context lab-control
argocd app manifests env-demo-development --argocd-context lab-control
argocd app diff env-demo-development --argocd-context lab-control
argocd app get env-demo-staging --refresh --argocd-context lab-control
argocd app manifests env-demo-staging --argocd-context lab-control
argocd app diff env-demo-staging --argocd-context lab-control
argocd app get env-demo-production --refresh --argocd-context lab-control
argocd app manifests env-demo-production --argocd-context lab-control
argocd app diff env-demo-production --argocd-context lab-control
```

Mỗi output manifest chỉ có ConfigMap `demo-settings` với đúng dữ liệu môi trường. Trong lab mới, diff chỉ được tạo ConfigMap tại namespace tương ứng. Nếu thấy tài nguyên khác, xóa tài nguyên cũ hoặc nhận quản lý dữ liệu có sẵn, dừng để kiểm tra nguồn/ownership.

Một exit code khác 0 từ lệnh diff có thể chỉ báo có khác biệt; đọc thông báo để phân biệt lỗi kết nối/render. Render cục bộ bằng kubectl và render ở Argo CD cần được đối chiếu khi phiên bản Kustomize/build options khác nhau.

## 9. Sync C1 và xác minh ba cấu hình riêng

Đặt SHA `C1` thật, rồi sync development trước:

```powershell
$configC1 = 'REPLACE_WITH_CONFIG_COMMIT_C1'
argocd app sync env-demo-development --revision $configC1 --argocd-context lab-control
argocd app wait env-demo-development --sync --timeout 120 --argocd-context lab-control
kubectl --context gitops-lab -n env-demo-development get configmap demo-settings -o jsonpath='{.data}'
```

Không chạy khi còn placeholder. Development phải có `environment=development`, endpoint development, debug, timeout `3s` và feature `true`.

Sau khi kiểm tra development, sync staging:

```powershell
argocd app sync env-demo-staging --revision $configC1 --argocd-context lab-control
argocd app wait env-demo-staging --sync --timeout 120 --argocd-context lab-control
kubectl --context gitops-lab -n env-demo-staging get configmap demo-settings -o jsonpath='{.data}'
```

Staging phải dùng endpoint staging, info, timeout `5s` và feature `false`. Sau đó sync production của lab:

```powershell
argocd app sync env-demo-production --revision $configC1 --argocd-context lab-control
argocd app wait env-demo-production --sync --timeout 120 --argocd-context lab-control
kubectl --context gitops-lab -n env-demo-production get configmap demo-settings -o jsonpath='{.data}'
```

Production phải có dữ liệu của production, không phải dữ liệu development vừa triển khai. Khi hết timeout, đọc condition/operation thay vì tự động lặp lệnh sync.

Sau refresh, ba app cần `Synced` với revision tương ứng. Có thể đọc nhanh một app:

```powershell
$prod = argocd app get env-demo-production --refresh --argocd-context lab-control -o json | ConvertFrom-Json
[pscustomobject]@{
  Desired = $prod.spec.source.targetRevision
  Observed = $prod.status.sync.revision
  Sync = $prod.status.sync.status
  Operation = $prod.status.operationState.phase
}
```

Trạng thái app và dữ liệu live bổ sung cho nhau. Đọc ConfigMap đúng namespace là bằng chứng cấu hình tới đúng môi trường; nó chưa chứng minh một ứng dụng thật đã nạp lại cấu hình.

## 10. Chọn revision từng môi trường để chuyển tiếp có kiểm soát

### 10.1. Tạo một snapshot C2

Trong base, chỉ đổi `release: v1` thành `release: v2`. Giữ nguyên ba overlay. Review, commit và push, gọi SHA mới là `C2`.

Ở snapshot `C2`, cả ba overlay đều có release v2 nếu được render từ snapshot đó. Nhưng ba Application vẫn ghim `C1`, nên việc push `C2` chưa tự chuyển cả ba môi trường.

Với Git source, ghim commit cố định nội dung được chọn; theo dõi branch sẽ lấy đầu branch được resolve khi làm mới. Xem [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

### 10.2. Development chọn C2 trước

Sửa duy nhất `source.targetRevision` trong `control/development-app.yaml` sang SHA `C2`, rồi triển khai thay đổi qua luồng sở hữu Application. Với lab seed độc lập:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/development-app.yaml
```

Refresh và diff development. Chỉ `release` trong ConfigMap được đổi thành v2; endpoint/log level/toggle vẫn theo overlay development. Staging và production vẫn chọn `C1`.

```powershell
$configC2 = 'REPLACE_WITH_CONFIG_COMMIT_C2'
argocd app get env-demo-development --refresh --argocd-context lab-control
argocd app diff env-demo-development --argocd-context lab-control
argocd app sync env-demo-development --revision $configC2 --argocd-context lab-control
argocd app wait env-demo-development --sync --timeout 120 --argocd-context lab-control
```

Đọc lại ba ConfigMap. Development phải v2, staging/production vẫn v1. Nếu môi trường khác đã thay đổi, kiểm tra pin, nguồn sở hữu Application và các operation đã chạy trước khi tiếp tục.

### 10.3. Staging rồi production chọn cùng snapshot

Sau khi chấp nhận development, sửa pin staging sang cùng SHA `C2`. Review ánh xạ/diff, triển khai Application rồi sync staging. Sau khi đạt tiêu chí staging, làm tương tự với production.

Đừng copy patch development đè lên staging/production. Chuyển tiếp lựa chọn revision vẫn giữ mỗi Application trỏ overlay của môi trường mình.

| Giai đoạn | Development | Staging | Production |
| --- | --- | --- | --- |
| Ban đầu | `C1` / v1 | `C1` / v1 | `C1` / v1 |
| Sau kiểm tra development | `C2` / v2 | `C1` / v1 | `C1` / v1 |
| Sau kiểm tra staging | `C2` / v2 | `C2` / v2 | `C1` / v1 |
| Sau chuyển production | `C2` / v2 | `C2` / v2 | `C2` / v2 |

Trong toàn bộ quá trình, endpoint, log level và toggle vẫn khác theo thiết kế. Một trạng thái cả ba cùng `Synced` không bắt buộc cả ba dùng cùng revision trong lúc chuyển tiếp.

Lab chỉ đổi dữ liệu release để quan sát. Với ứng dụng thật, cần chuyển đúng artifact đã kiểm tra cùng cấu hình được phê duyệt, xác nhận rollout/nghiệp vụ và dữ liệu tương thích. Việc cùng một config SHA không tự chứng minh image/dependency từ xa cũng bất biến.

### 10.4. Cấu hình môi trường mới có thể không đi cùng release cũ

Giả sử production cần sửa endpoint hoặc timeout khẩn cấp nhưng chưa nhận release v2. Cần tạo snapshot thể hiện chính xác release v1 cùng cấu hình production mới, thay vì trỏ bừa sang `C2` chỉ vì file sửa nằm ở đó.

Rollback về `C1` cũng có thể quay cả cấu hình riêng của môi trường về trạng thái tại `C1`. Trước khi rollback, xem toàn bộ đầu ra sẽ thay đổi. Nếu phải giữ một bản sửa cấu hình mới, tạo commit thể hiện tổ hợp mong muốn và review nó.

## 11. Phương án Helm với values theo môi trường

Nếu ứng dụng dùng chart, có thể tổ chức:

```text
charts/demo/
├── Chart.yaml
├── templates/
├── values.yaml
└── values/
    ├── common.yaml
    ├── development.yaml
    ├── staging.yaml
    └── production.yaml
```

Ví dụ source cho chart giả định nằm trong Git, sau khi chart và các file tương ứng đã có:

```yaml
source:
  repoURL: https://git.example.com/platform/demo-chart.git
  targetRevision: REPLACE_WITH_CHART_GIT_COMMIT_SHA
  path: charts/demo
  helm:
    valueFiles:
      - values/common.yaml
      - values/staging.yaml
```

Development/production chọn file riêng của mình. Đường dẫn trong ví dụ là tương đối với thư mục chart. Không ghép cả ba file môi trường vào cùng một Application.

Với nhiều values file, file ở sau có ưu tiên cao hơn khi trùng khóa. Argo CD còn có thứ tự override `parameters > valuesObject > values > valueFiles > values.yaml` của chart. Vì vậy phải kiểm tra cả Application spec và manifest cuối, không chỉ nhìn một file values. Xem [Helm Value Precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Nếu chart từ Helm repository, `targetRevision` là chart version, không phải SHA Git. Nếu values nằm ở Git repository khác, dùng nhiều source theo thiết kế đã kiểm soát và ghim từng revision liên quan. Với `ref` cho source values, đường dẫn `$values/...` bắt đầu từ root repository tham chiếu. Xem [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Đừng bật bỏ qua values file bị thiếu cho một file môi trường bắt buộc: việc âm thầm dùng mặc định có thể render cấu hình khác ý định. Với giá trị quan trọng, có schema/policy hoặc kiểm tra manifest để phát hiện thiếu/sai trước khi triển khai.

## 12. Kiểm soát cấu hình theo môi trường trong review và CI

Một quy trình cấu hình nên kiểm tra ít nhất các lớp sau:

| Lớp kiểm tra | Câu hỏi |
| --- | --- |
| Nguồn | Đúng repository/revision/path/values file không? |
| Ánh xạ | Application/project/server/namespace có đúng môi trường không? |
| Đầu ra | Loại tài nguyên, tên, namespace, endpoint và secret reference đúng không? |
| Chính sách | Môi trường này có cho phép kind/quyền/toggle đó không? |
| Tính nhất quán | Những khác biệt với staging/production có lý do không? |
| Runtime | Ứng dụng có nạp cấu hình, rollout và đáp ứng tiêu chí môi trường không? |

Render thành công hoặc Kubernetes chấp nhận ConfigMap không xác nhận `environment=unset` là một cấu hình ứng dụng hợp lệ. Trong lab, các sentinel và bảng mong đợi là tiêu chí bổ sung. Trong hệ thống thật, viết điều kiện kiểm tra rõ ràng cho endpoint, namespace, tham chiếu secret và các giá trị bắt buộc.

Với PR sửa base, render cả ba overlay và chỉ ra môi trường nào sẽ chọn snapshot mới. Với PR chỉ sửa overlay production, vẫn đọc đầu ra production và kiểm tra dependency dùng chung nếu có. Không chỉ dựa vào tên file thay đổi để kết luận phạm vi tác động.

Một bản đề xuất promotion nên nêu:

```text
Môi trường đích: staging
Application: env-demo-staging
Revision được chọn: C1 -> C2, bằng SHA đầy đủ trong thực tế
Source path: vẫn overlays/staging
Destination: giữ đúng server/namespace staging
Đầu ra thay đổi: release v1 -> v2
Giá trị môi trường: endpoint staging, info, feature=false
Bằng chứng: kết quả development và các kiểm tra staging cần hoàn tất
Phục hồi: revision/tổ hợp cấu hình được phê duyệt để quay lại
```

Quyền review/merge production cần được thực thi bằng cơ chế Git và quyền Argo CD, không chỉ ghi trong mô tả. Ngay cả người không có quyền bấm sync vẫn có thể gián tiếp gây triển khai nếu được phép thay nguồn mà app auto-sync đang theo dõi.

## 13. Những lỗi dễ gặp

| Hiện tượng | Nguyên nhân cần xét | Hướng điều chỉnh |
| --- | --- | --- |
| Production có endpoint development | Copy cả patch/values của development hoặc chọn sai path | Sửa nguồn môi trường, đối chiếu manifest cuối và destination |
| Cả ba đổi khi chỉ định thử development | Cùng theo branch với giá trị release/base dùng chung | Chọn revision/giá trị phát hành từng môi trường rõ ràng |
| Staging khác production mà không ai giải thích được | Bản sao manifest phân kỳ, nhiều lớp override | Giảm lặp cấu trúc và ghi nhận khác biệt có chủ ý |
| Sửa values nhưng output không đổi | Giá trị bị parameters/valuesObject hoặc file sau ghi đè | Kiểm tra thứ tự ưu tiên ở Application và render cuối |
| App báo thiếu kustomization/values | Path không tồn tại ở revision đang ghim | Chọn commit chứa đủ file, kiểm tra đúng chữ hoa/thường |
| Trỏ đúng overlay nhưng deploy nhầm namespace | Application destination sai hoặc manifest tự đặt namespace khác | Đối chiếu namespace hiệu lực của từng resource |
| Development truy cập nhầm dữ liệu thật | Dùng chung endpoint/credential hoặc quyền chưa tách | Sửa thiết kế dữ liệu/phụ thuộc và quyền môi trường |
| Merge cấu hình rồi không thấy thay đổi | Application ghim commit cũ hoặc chưa sync | Đọc spec live, pin và operation; không đổi tùy tiện sang HEAD |
| App Synced nhưng ứng dụng vẫn dùng giá trị cũ | Cơ chế nạp ConfigMap/restart chưa phù hợp | Xác minh cách chương trình đọc cấu hình và rollout thực tế |
| Rollback làm mất cấu hình production mới | Quay snapshot kéo theo cả overlay cũ | Tạo và review đúng tổ hợp release/cấu hình cần phục hồi |

## 14. Hoàn thành và dọn lab

Bạn đạt mục tiêu khi chỉ ra được:

- Base chứa cấu trúc/phần chung, ba overlay biểu diễn khác biệt có chủ ý.
- Không còn sentinel trong đầu ra của bất kỳ môi trường nào.
- Ba Application giữ path/project/destination ổn định và đúng ánh xạ.
- Cùng snapshot có thể tạo ba cấu hình hợp lệ khác nhau; cùng trạng thái Synced không yêu cầu cùng revision trong lúc chuyển tiếp.
- Development chọn `C2` trước, staging/production giữ `C1` cho tới khi được thay pin riêng.
- Promotion giữ cấu hình môi trường đích, không sao chép endpoint/toggle của môi trường nguồn.
- Có thể phân biệt việc lưu cấu hình, sync tài nguyên và xác nhận ứng dụng nạp cấu hình.

Nếu dọn, kiểm tra nguồn sở hữu Application để tránh tự tạo lại, đọc finalizer live và chọn rõ giữ hay xóa workload. Chỉ dọn đúng ba ConfigMap/namespace lab khi đã xác nhận ownership và không có tài nguyên khác cần giữ. Project chỉ được bỏ khi không còn app sử dụng; credential Git/cluster dùng chung tiếp tục theo chính sách nền tảng.