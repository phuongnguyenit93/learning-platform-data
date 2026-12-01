# Phân biệt ghi thay đổi vào Application và ghi lại vào Git

Argo CD Image Updater có thể tìm được cùng một image mới nhưng lưu kết quả ở hai nơi khác nhau: tham số trên Application đang tồn tại hoặc một commit Git. Hai cách này có thể tạo cùng manifest tại một thời điểm, nhưng khác nhau về quyền ghi, lịch sử, khả năng dựng lại ứng dụng và quan hệ với controller quản lý Application.

Trong module **DEVOPS_ARGO_CD**, Git là nguồn trạng thái mong muốn và Argo CD đối soát với Kubernetes. Vì vậy, chọn write-back method không chỉ là chọn cách giúp image đổi nhanh. Cần quyết định nơi giữ cấu hình image hiệu lực, ai có quyền thay nó và nguồn nào sẽ thắng khi hệ thống được phục hồi hoặc đối soát lại.

Bài học dùng schema `ImageUpdater` CRD của tài liệu stable hiện hành. Kiểm tra phiên bản Image Updater, CRD và Argo CD trước khi dùng ví dụ; tài liệu annotation cũ có thể mô tả luồng khác. Tất cả URL, image, tag, context và tên resource dưới đây là minh họa, cần thay bằng dữ liệu lab. Không đặt credential thật vào nội dung cấu hình công khai.

## 1. Khác biệt chính là nơi lưu thay đổi

| Câu hỏi | `method: argocd` | `method: git` |
|---|---|---|
| Đối tượng ghi chính | Source parameters của Application trong cluster quản lý | File trong repository Git đích |
| Có tạo commit image tự động không? | Không do phương thức này tạo | Có khi ghi thành công |
| Application YAML trong repo tự được sửa không? | Không | Không mặc định; phụ thuộc target được chọn |
| Argo CD nhận image mới qua đâu? | Spec/overrides của Application hiện tại | Revision Git và dữ liệu render mà Application đọc |
| Cần quyền Git write cho thao tác image này không? | Không | Có, cùng quyền SCM API nếu dùng PR/MR |
| Điều gì cần kiểm tra thêm? | Ai quản lý và có thể ghi lại Application | Repo/branch/path, merge và thứ tự override |

Tên `argocd` không có nghĩa updater trực tiếp patch container trong Deployment. Nó thay đổi đầu vào của Argo CD; render và sync workload vẫn là các bước tiếp theo. Tài liệu hiện hành mô tả việc cập nhật Application qua Kubernetes API. Xem [Image Updater update methods](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/).

Trong bài, gọi đây là “ghi Application” và “ghi Git” để phân biệt vị trí lưu. Không nhầm với nơi controller chạy: cả hai phương thức đều có thể do Image Updater chạy trong cluster quản lý thực hiện.

Khai báo method rõ ràng trong cấu hình để người review thấy quyết định lưu trạng thái. Không suy ra method từ việc Application trỏ tới một Git repo: Application dùng Git vẫn có thể đang bị updater ghi tham số live.

## 2. Theo dõi bốn lớp trạng thái riêng

```mermaid
flowchart TD
    R[Registry có candidate image] --> U[Image Updater chọn phiên bản]
    U --> A[Tham số trên Application]
    U --> G[Commit cấu hình trong Git]
    A --> M[Manifest Argo CD render]
    G --> M
    M --> D[Diff và quyết định sync]
    D --> K[Workload thực trong cluster đích]
```

Bốn lớp cần đối chiếu gồm:

1. File/commit Git: chart, values, kustomization, source overrides và khai báo Application.
2. Application object: repo/ref/path cùng parameters hoặc overrides đang có trong cluster quản lý.
3. Desired manifests: kết quả Argo CD render từ các đầu vào hiệu lực.
4. Live resources: Deployment/Pod thực tại cluster/namespace đích.

Một image mới trong registry chưa nằm ở lớp nào trong bốn lớp nếu chưa được chọn. Một commit mới có thể chưa nằm trong revision Application đang theo dõi. Application spec đổi cũng chưa có nghĩa Pod đã rollout.

Với ghi Application, cùng Git SHA có thể render image khác vì tham số trên Application đã đổi. Do đó chỉ lưu config SHA mà bỏ qua overrides có thể không đủ để dựng lại cùng desired manifests.

Với ghi Git, hãy ghi nhận cả file/branch/commit thực được sửa. Nếu updater ghi vào branch đề xuất nhưng Application theo main, trạng thái mong muốn được Application dùng chưa đổi cho tới khi thay đổi tới được main theo quy trình.

## 3. Ghi Application: thay đầu vào render của đối tượng hiện tại

Ví dụ chart có key image.repository và image.tag. Updater có thể thêm/cập nhật source parameters trên Application thành dạng:

```yaml
spec:
  source:
    helm:
      parameters:
        - name: image.repository
          value: registry.example.com/training/writeback-demo
          forceString: true
        - name: image.tag
          value: "1.4.1"
          forceString: true
```

Đây là hình dạng minh họa của các field cần quan sát, không phải toàn bộ Application. Updater không cần sửa values.yaml trong Git để các parameter này có hiệu lực khi Argo CD render.

Trong mô hình controller hiện hành, ServiceAccount và Kubernetes RBAC quyết định khả năng truy cập/cập nhật Application; không mặc định một Argo CD UI role đủ để kiểm soát mọi ghi qua Kubernetes API. Xem [Image Updater authentication](https://argocd-image-updater.readthedocs.io/en/stable/basics/authentication/).

Dữ liệu trên Application là trạng thái lưu trong Kubernetes, không phải biến RAM mất ngay khi Pod updater restart. Nhưng nó không tự được giữ trong nguồn khai báo Git của Application. Nếu Application bị dựng lại từ nguồn không chứa override, hoặc nguồn quản lý ghi đè field đó, thay đổi image có thể không còn.

Đừng coi re-apply một manifest cũ luôn chắc chắn xóa mọi field được controller khác thêm; kết quả còn phụ thuộc cơ chế apply/field ownership. Điều cần kiểm tra là effective Application spec sau hành động quản lý, không phải suy đoán chỉ từ lệnh apply đã chạy.

Ghi Application phù hợp hơn khi vòng đời Application được quản lý trực tiếp bằng công cụ/API và tổ chức chấp nhận giữ override trong control plane cùng cơ chế backup/audit tương ứng. Với Application do app-of-apps hoặc ApplicationSet quản lý, cần giải quyết quyền sở hữu field rõ ràng trước khi cho updater cùng ghi.

## 4. Ghi Git: lưu input có thể đọc lại từ repository

Phương thức Git tạo commit chứa thay đổi input render. Nó không mặc định đi tìm file Application YAML rồi sửa image trong đó. Target có thể là file source override riêng của app, Helm values hoặc Kustomization, tùy cấu hình và phiên bản hỗ trợ.

Một target thường gặp là file ở source directory:

```text
charts/demo/
├── Chart.yaml
├── values.yaml
├── templates/deployment.yaml
└── .argocd-source-wb-git.yaml
```

File ứng dụng cụ thể này có thể chứa Helm parameters. Argo CD hỗ trợ source overrides trong Git, gồm file riêng theo tên Application; khi dùng Applications in any namespace, cần kiểm tra quy ước filename có namespace của bản cài. Xem [Store Overrides In Git](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/#store-overrides-in-git).

Khác biệt cần nắm: values.yaml vẫn có thể chứa 1.4.0, trong khi file override được commit chọn 1.4.1 cho wb-git. Cấu hình đã ở Git, nhưng người chỉ đọc values.yaml hoặc chạy Helm thuần mà không đưa override vào có thể nhìn thấy kết quả khác Argo CD.

Nếu muốn values hoặc kustomization là input dùng chung cho cả công cụ local, chọn target ghi trực tiếp phù hợp. Việc này tăng mức rõ ràng với người đọc các file đó, đồng thời cần kiểm tra file có bị nhiều Application/môi trường dùng chung không.

Ghi Git không tự bảo đảm lịch sử đáng tin hoặc thay đổi đã được duyệt. Quyền bot, ruleset, required checks, ký commit theo policy và cơ chế merge vẫn cần được thiết kế. Một commit tồn tại cũng chưa chứng minh image có provenance tốt hoặc đã chạy thành công.

## 5. Quyền ghi, bằng chứng và nguồn quản lý Application

| Vai trò | Ghi Application | Ghi Git |
|---|---|---|
| Đọc registry | Cần cho việc chọn candidate | Cần cho việc chọn candidate |
| Đọc Application/CR | Cần trong vòng điều khiển | Vẫn cần để chọn app và source |
| Ghi Application parameters | Là thao tác chính của method | Không phải nơi lưu image update chính |
| Git clone/fetch | Argo CD vẫn đọc source theo cấu hình | Updater còn cần truy cập Git để ghi |
| Git push | Không phải quyền của method này | Cần theo repo/branch được giao |
| SCM API tạo PR/MR | Không phải thao tác của method | Cần nếu bật chế độ PR/MR |
| Kubelet pull image | Quyền riêng ở cluster workload | Quyền riêng ở cluster workload |

Credential Argo CD dùng để đọc repo có thể chỉ có quyền read. Không suy ra updater được push chỉ vì Argo CD clone thành công. Ngược lại, registry credential đọc tag không giúp push Git hoặc cập nhật Application.

Với ghi Application, thu thập audit phù hợp ở Kubernetes/control plane và lưu metadata image/release cần thiết. Đừng dùng việc không có Git diff để kết luận không có thay đổi desired state.

Với ghi Git, đối chiếu tác giả bot, diff, branch, commit/PR và các kiểm tra áp dụng. Nếu bot được bypass mọi protection, lịch sử commit chưa thay được cổng chấp nhận thay đổi mà tổ chức yêu cầu.

Xem ownership từ nguồn quản lý: nếu ApplicationSet đang sinh spec của Application, một live override bị đối soát lại không phải lý do để hai controller liên tục ghi qua ghi lại. Chọn input do nguồn khai báo đọc hoặc phương thức Git phù hợp để giảm tranh quyền.

## 6. Chuẩn bị lab hai Application dùng cùng chart

Lab dùng một repo GitOps riêng, branch `writeback-lab`, cluster quản lý context `management`, namespace Application/updater `argocd`, namespace workload `writeback-lab`. Chuẩn bị:

- Argo CD và Image Updater/CRD tương thích, controller theo dõi namespace argocd với quyền cần thiết.
- Project writeback-lab chỉ cho phép repo/đích/resource lab; namespace workload và quyền pull image đã có.
- Registry lab có image thật writeback-demo:1.4.0 và sau đó phát hành candidate 1.4.1 để quan sát.
- Credential Git write riêng trong Secret writeback-lab-git ở argocd, cho phép updater ghi branch lab; registry read credential được cấu hình riêng nếu private.
- Hai Application trong lab chưa do một parent/controller khác đồng thời ghi các parameters này; không có ImageUpdater CR khác sở hữu chúng.

Kiểm tra schema trước:

```bash
kubectl --context management get crd imageupdaters.argocd-image-updater.argoproj.io
kubectl --context management explain imageupdater.spec.writeBackConfig --recursive
kubectl --context management -n argocd get imageupdaters
```

Cấu trúc repo:

```text
writeback-config/
└── charts/demo/
    ├── Chart.yaml
    ├── values.yaml
    └── templates/deployment.yaml
```

`charts/demo/Chart.yaml`:

```yaml
apiVersion: v2
name: writeback-demo
version: 0.1.0
type: application
```

`charts/demo/values.yaml`:

```yaml
replicaCount: 1
image:
  repository: registry.example.com/training/writeback-demo
  tag: "1.4.0"
```

`charts/demo/templates/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ .Release.Name }}
spec:
  replicas: {{ .Values.replicaCount }}
  selector:
    matchLabels:
      app: {{ .Release.Name }}
  template:
    metadata:
      labels:
        app: {{ .Release.Name }}
    spec:
      containers:
        - name: app
          image: {{ printf "%s:%s" .Values.image.repository .Values.image.tag | quote }}
```

Manifest tối giản phục vụ so sánh nơi lưu image; dùng image lab thật có tiến trình phù hợp và bổ sung điều kiện vận hành nếu chạy. Không coi template này là cấu hình production.

Lưu hai Application vào file lab `applications.yaml`, thay repoURL bằng repo thật:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: wb-live
  namespace: argocd
  labels:
    tutorial.example.com/writeback-lab: enabled
spec:
  project: writeback-lab
  source:
    repoURL: https://git.example.com/platform/writeback-config.git
    targetRevision: writeback-lab
    path: charts/demo
    helm:
      releaseName: wb-live
  destination:
    server: https://kubernetes.default.svc
    namespace: writeback-lab
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: wb-git
  namespace: argocd
  labels:
    tutorial.example.com/writeback-lab: enabled
spec:
  project: writeback-lab
  source:
    repoURL: https://git.example.com/platform/writeback-config.git
    targetRevision: writeback-lab
    path: charts/demo
    helm:
      releaseName: wb-git
  destination:
    server: https://kubernetes.default.svc
    namespace: writeback-lab
```

Không bật automated sync để người học tách quan sát input, render và sync. Hai release name khác nhau tạo Deployment riêng. Cùng chart/path trong lab được dùng có chủ đích: file source override riêng theo app sẽ giúp thấy Git write-back không nhất thiết thay values chung cho cả hai.

## 7. Cấu hình cùng policy image nhưng khác write-back method

File `compare-updater.yaml`:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: writeback-compare
  namespace: argocd
spec:
  commonUpdateSettings:
    updateStrategy: semver
    forceUpdate: false
  applicationRefs:
    - namePattern: wb-live
      labelSelectors:
        matchLabels:
          tutorial.example.com/writeback-lab: enabled
      writeBackConfig:
        method: argocd
      images:
        - alias: app
          imageName: registry.example.com/training/writeback-demo:~1.4
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
    - namePattern: wb-git
      labelSelectors:
        matchLabels:
          tutorial.example.com/writeback-lab: enabled
      writeBackConfig:
        method: git:secret:writeback-lab-git
        gitConfig:
          branch: writeback-lab
      images:
        - alias: app
          imageName: registry.example.com/training/writeback-demo:~1.4
          manifestTargets:
            helm:
              name: image.repository
              tag: image.tag
```

Hai rule có tên chính xác và không chồng lấn. Policy semver/constraint cùng nhau giúp so sánh vị trí ghi thay vì so sánh thuật toán chọn image. Secret Git đã được chuẩn bị trong namespace argocd, được ServiceAccount updater đọc; YAML không chứa giá trị secret.

Rule wb-git cố ý không đặt writeBackTarget để quan sát file override mặc định theo Application. Rule wb-live khai báo method argocd rõ ràng. Write-back config được chọn ở cấp Application reference, có thể override mặc định global; không chọn một method khác cho từng container trong cùng Application. Xem [Application write-back configuration](https://argocd-image-updater.readthedocs.io/en/stable/configuration/applications/#configuring-the-write-back-method).

Các mẫu này dùng CRD explicit. Nếu bản cài dùng `useAnnotations: true`, phải kiểm tra cấu hình annotation thực đang được đọc thay vì kỳ vọng writeBackConfig trong CR điều khiển như ví dụ này. Đối chiếu [Migration Guide](https://argocd-image-updater.readthedocs.io/en/stable/configuration/migration/) khi làm việc với cấu hình cũ.

## 8. Chạy lab và đối chiếu bằng chứng ở cả hai nơi

### 8.1. Baseline trước khi bật updater

Commit chart vào branch writeback-lab trước. Tạo hai Application từ nguồn lab rồi xem diff/sync theo quyền đã chuẩn bị:

```bash
kubectl --context management apply -f applications.yaml
argocd app get wb-live --refresh
argocd app diff wb-live
argocd app sync wb-live
argocd app get wb-git --refresh
argocd app diff wb-git
argocd app sync wb-git
```

Xác nhận cả hai app báo đúng repository image, baseline 1.4.0 và workload có điều kiện chạy phù hợp. Nếu image không pull được hoặc Application chưa báo image, sửa nguyên nhân trước; không bật forceUpdate chỉ để làm phép thử tiến lên.

```bash
kubectl --context management -n argocd get application wb-live \
  -o jsonpath='{.status.summary.images}'
kubectl --context management -n argocd get application wb-git \
  -o jsonpath='{.status.summary.images}'
```

Trong một clone quan sát repo GitOps, ghi lại branch tip và values trước cập nhật:

```bash
git fetch origin writeback-lab
git rev-parse origin/writeback-lab
git show origin/writeback-lab:charts/demo/values.yaml
```

### 8.2. Bật CR lab và phát hành candidate

```bash
kubectl --context management apply --dry-run=server -f compare-updater.yaml
kubectl --context management apply -f compare-updater.yaml
kubectl --context management -n argocd get imageupdater writeback-compare -o yaml
```

Dry-run kiểm tra khả năng gửi resource/schema/admission, không kiểm tra trọn vẹn credential push, candidate registry hoặc hiệu lực key Helm. Sau khi cấu hình được chấp nhận, dùng CI lab phát hành 1.4.1 cho repository đã chọn. Nếu registry có phiên bản cao hơn trong cùng nhánh constraint, ghi nhận tập tag thật và candidate thực được updater chọn.

Đọc status/conditions/log controller theo bản cài. Hai rule có thể hoàn tất ở thời điểm khác nhau; không dùng trạng thái của wb-live làm bằng chứng wb-git đã push thành công.

### 8.3. Đọc Application và Git riêng biệt

```bash
kubectl --context management -n argocd get application wb-live \
  -o jsonpath='{.spec.source.helm.parameters}'
kubectl --context management -n argocd get application wb-git \
  -o jsonpath='{.spec.source.helm.parameters}'
```

Với wb-live, tìm image.repository/image.tag do updater đặt trên spec. Với wb-git, nơi lưu image update chính là file Git; không cần biến Application spec thành bản sao của tất cả override trong file.

Trong clone quan sát:

```bash
git fetch origin writeback-lab
git log --oneline origin/writeback-lab -5
git show origin/writeback-lab:charts/demo/values.yaml
git show origin/writeback-lab:charts/demo/.argocd-source-wb-git.yaml
```

File override Git được tạo có thể có cấu trúc tương đương:

```yaml
helm:
  parameters:
    - name: image.repository
      value: registry.example.com/training/writeback-demo
      forceString: true
    - name: image.tag
      value: "1.4.1"
      forceString: true
```

Đây là ví dụ hình dạng để nhận diện output, không yêu cầu tạo tay file nhằm giả lập updater thành công. Đối chiếu file/commit thật, các giá trị đã chọn và thông tin updater báo.

### 8.4. Đọc render rồi mới quyết định sync

```bash
argocd app get wb-live --refresh
argocd app manifests wb-live --source git
argocd app diff wb-live
argocd app get wb-git --refresh
argocd app manifests wb-git --source git
argocd app diff wb-git
```

`--source git` ở đây yêu cầu desired manifests từ luồng render Argo CD, vẫn cần hiểu các parameters/overrides hiệu lực của Application. Không coi nó là phép render một Application mới chỉ từ chart values mặc định.

Cả hai desired manifests có thể chọn image 1.4.1, nhưng bằng chứng lưu trữ khác nhau:

| Lớp | wb-live | wb-git |
|---|---|---|
| Chart values.yaml | Vẫn 1.4.0 trong lab | Vẫn 1.4.0 trong lab |
| Image parameters ở Application | Có cập nhật live | Không phải nơi lưu chính của method Git |
| File source override riêng trong Git | Không do rule wb-live tạo | Có .argocd-source-wb-git.yaml |
| Render trong Argo CD | Dùng override live để ra candidate | Dùng override đã commit để ra candidate |
| Pod đang chạy | Chưa suy ra nếu chưa sync/rollout | Chưa suy ra nếu chưa sync/rollout |

Vì hai app dùng chung branch, Git revision cả hai quan sát có thể cùng tiến lên do commit của wb-git. Revision mới không biến override live của wb-live thành dữ liệu đã được ghi vào Git.

Sau khi đọc và chấp nhận diff trong lab, sync từng app rồi kiểm tra rollout/image Pod thực. Không đồng nhất “write-back thành công”, “Synced” và “ứng dụng đáp ứng đúng yêu cầu nghiệp vụ”.

## 9. Thử khả năng dựng lại input mà không xóa Application

Mục tiêu là chứng minh nơi giữ image được chọn. Không cần xóa Application để thử persistence, vì xóa có thể liên quan cơ chế xóa tài nguyên được quản lý và làm lệch trọng tâm bài học.

Trước phép thử, tạm ngừng chọn cả hai app trong nguồn cấu hình updater: thay điều kiện label của hai rule sang một giá trị không Application nào thỏa, áp dụng thay đổi đúng quy trình lab, xác nhận controller đã nhận cấu hình và không còn thao tác ghi đang thực hiện. Nếu không làm bước này, updater có thể đặt lại override ngay sau khi bạn gỡ và che mất kết quả thử.

Trong lab này, Helm parameters chỉ gồm hai field image do updater thêm. Sau khi xác nhận đúng phạm vi và không có tham số nghiệp vụ khác cần giữ, có thể gỡ list parameters live để mô phỏng một Application trở về khai báo ban đầu:

```bash
kubectl --context management -n argocd patch application wb-live \
  --type merge --patch '{"spec":{"source":{"helm":{"parameters":[]}}}}'
```

Không áp dụng cách gỡ cả list lên app thật có parameter khác. Với trường hợp có nhiều field, chuẩn bị thay đổi giữ nguyên các parameter ngoài phạm vi image và review kết quả spec trước khi thực hiện.

Refresh wb-live rồi đọc desired manifests. Khi chart values vẫn 1.4.0 và không còn override khác, desired image quay về 1.4.0. Vì không bật automated sync, đây trước hết là thay đổi input/desired state; Pod chưa tự quay về chỉ vì phép gỡ parameter đã được gửi.

Trong khi đó, wb-git vẫn đọc file .argocd-source-wb-git.yaml từ branch hiện hành và render candidate đã commit. Việc tham số image không nằm trên Application spec không làm mất cấu hình đã ở Git.

Có thể quan sát thêm bằng Helm thuần:

```bash
helm template wb-git ./charts/demo --namespace writeback-lab
```

Lệnh này không tự áp dụng file .argocd-source của Argo CD, nên trong baseline nó vẫn đọc values 1.4.0. Muốn tái hiện kết quả ngoài Argo CD phải cung cấp cùng override hoặc chọn thiết kế ghi trực tiếp values phù hợp. Đây là khác biệt giữa input riêng của Argo CD và input gốc của Helm, không phải bằng chứng Git write-back thất bại.

Kết thúc phép thử bằng cách đưa nguồn cấu hình lab về trạng thái mong muốn có chủ đích. Ghi lại image dự kiến cho mỗi app, đọc diff rồi sync nếu cần; chỉ bật lại updater sau khi đã quyết định policy nào được phép thay image tiếp theo.

## 10. Chọn file Git, branch và luồng review phù hợp

Các dạng target phục vụ những hợp đồng khác nhau:

| Target | Dữ liệu được lưu | Công cụ đọc trực tiếp |
|---|---|---|
| Mặc định | Source overrides riêng cho Application | Argo CD khi render ứng dụng tương ứng |
| `helmvalues:<path>` | Key image trong Helm values file | Helm/Argo CD khi values file được sử dụng |
| `kustomization:<directory>` | Cấu hình image trong Kustomization | Kustomize/Argo CD khi build đường dẫn đó |

Target không thay việc ánh xạ key image hoặc chọn source. Viết đúng file nhưng Application không đọc file/branch đó thì desired manifests của nó vẫn có thể không đổi.

### 10.1. Ghi values riêng cho Application

Một biến thể của wb-git là tạo values-wb-git.yaml riêng, thêm file đó vào source Helm của Application và dùng target:

```yaml
writeBackConfig:
  method: git:secret:writeback-lab-git
  gitConfig:
    branch: writeback-lab
    writeBackTarget: helmvalues:/charts/demo/values-wb-git.yaml
```

Input Helm của wb-git phải có values file tương ứng, bên cạnh releaseName:

```yaml
helm:
  releaseName: wb-git
  valueFiles:
    - values-wb-git.yaml
```

Đường dẫn target bắt đầu `/` là từ root repo theo updater, còn valueFiles ở ví dụ được đọc tương đối với chart. Chuẩn bị values file hợp lệ trước. Không chuyển target giữa lúc còn source override cũ mà chưa kiểm tra thứ tự hiệu lực của tất cả input.

Không chọn ghi charts/demo/values.yaml dùng chung chỉ vì đường dẫn ngắn hơn nếu chỉ muốn thay wb-git. Khi cả hai Application dùng chung defaults đó, một lần ghi có thể tác động wb-live sau khi override live bị gỡ.

### 10.2. Branch được ghi phải đi tới branch được đọc

Nếu Application pin commit C0, ghi thêm commit C1 vào branch không làm C0 đổi. Nếu dùng branch đề xuất riêng, cần merge tới branch mà Application theo dõi. Khi chart source là Helm repository hoặc app có nhiều sources, phải xác định Git repo/values/source thực sẽ được đọc; đặt repository override cho updater chưa tự tạo quan hệ tiêu thụ dữ liệu đó.

Các tùy chọn Git/target phụ thuộc schema và bản updater. Xem [Git write-back examples](https://argocd-image-updater.readthedocs.io/en/stable/examples/) và đối chiếu CRD bản cài trước khi thêm biến thể vào lab.

### 10.3. Phân biệt direct push, branch đề xuất và PR/MR

Ghi Git không mặc định đồng nghĩa tạo PR. Direct push vào branch Application theo dõi có thể làm desired state tiến lên ngay ở vòng refresh. Push branch khác chưa tạo cổng review nếu không có luồng mở/merge đề xuất và kiểm tra tương ứng.

Tài liệu Image Updater hiện hành có cấu hình Git PR/MR theo provider. Kiểm tra phiên bản hỗ trợ và credential SCM API; một SSH deploy key đủ push không tự có token gọi API tạo PR. Khi dùng chế độ PR hiện hành, chọn base branch theo schema; không trộn tùy chọn base:target với pullRequest nếu schema cấm.

Dùng review/required checks khi tổ chức yêu cầu, xác nhận merge commit/revision thực được Application đọc và đừng báo “deployed” ở lúc mới mở PR. Những quyết định này thuộc luồng chấp nhận desired state, tách với thuật toán chọn tag/image.

## 11. Write-back không thay thế sync, self-heal hoặc rollback

Sau write-back, Argo CD có thể thấy một desired image mới và báo OutOfSync. Nếu không bật automated sync, cần thao tác sync theo quyền/quy trình. Nếu bật automated sync, controller thực hiện theo policy đã cấu hình. Xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Self-heal xử lý chênh lệch live resource so với desired state Argo CD đang dùng. Nó không tự ghi ngược một image mới vào Git, không xác nhận provenance và không giải quyết quyền sở hữu source parameters giữa nhiều controller.

Ví dụ desired image đang là 1.4.1 qua live parameter. Patch Deployment về 1.4.0 không xóa parameter đó; một sync/self-heal phù hợp có thể đưa Deployment lại 1.4.1. Ngược lại, muốn khôi phục lâu dài cần sửa đầu vào đang giữ desired image.

Với Git write-back, rollback cấu hình thường là một commit thay reference/override về artifact được chấp nhận, hoặc revert thay đổi đã chọn sau khi xem diff. Giữ đúng repository/digest/tag, khả năng truy xuất artifact và quan hệ với thay đổi dữ liệu/phụ thuộc.

Với ghi Application, cần sửa/gỡ đúng override hiện đang hiệu lực và ghi lại quyết định vào nơi tổ chức dùng để duy trì trạng thái. Sửa values Git nhưng để một parameter image ưu tiên cao hơn vẫn trỏ bản lỗi có thể không đổi render.

Trước rollback, xử lý phạm vi updater/policy candidate để image mới không bị chọn lại ngay vòng tiếp theo. Tạm dừng chọn image không tự hoàn tác commit trước đó hoặc thu hồi sync đang chạy; theo dõi kết quả và thao tác đúng nguồn mong muốn.

Không thử rollback bằng cách xóa cả file/list override khi trong đó có cấu hình khác cần giữ. Một thao tác phục hồi tốt có diff giới hạn, bằng chứng image đã chọn và quan sát rollout sau đó; nó không bảo đảm database được quay lui cùng ứng dụng.

## 12. Chuyển phương thức mà không để hai nguồn tranh quyền

Chỉ đổi `method: argocd` thành `method: git` không tự di chuyển những override live đã tồn tại vào Git, và cũng không tự gỡ chúng. Cần làm một lần chuyển trạng thái có kiểm soát.

Một quy trình chuyển từ ghi Application sang Git:

1. Kiểm kê Application/nguồn quản lý, image live override, render hiệu lực, file values/source overrides và artifact đang được chấp nhận.
2. Tạm ngừng updater cho phạm vi cần chuyển; đợi cấu hình dừng đã được quan sát và kiểm tra không còn thao tác ghi đang chạy.
3. Chuẩn bị thay đổi Git chứa đúng image mong muốn tại file/branch mà Application sẽ đọc; chạy render và kiểm tra policy.
4. Đưa thay đổi qua cơ chế review/merge theo yêu cầu, ghi commit thực đã vào branch đích.
5. Loại bỏ hoặc hòa giải riêng các live image overrides cũ, giữ nguyên các parameter ngoài phạm vi; đối chiếu effective render trước/sau.
6. Khai báo Git method/credential/target trong nguồn quản lý updater và xác nhận không còn writer khác sở hữu cùng field.
7. Bật lại phạm vi hẹp, quan sát một vòng cập nhật hoặc một candidate lab có kiểm soát, rồi mở rộng khi đủ bằng chứng.

Với Helm values, thứ tự ưu tiên của Argo CD là parameters, valuesObject, values, valueFiles rồi values.yaml của chart. Một live parameter có thể che một values file vừa được cập nhật. Xem [Helm value precedence](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-value-precedence).

Đối với file .argocd-source hoặc nhiều lớp source overrides, kiểm tra quy tắc merge của bản cài và output thật thay vì đoán một thứ tự chung cho mọi trường hợp. Đích kiểm tra là image reference trong manifest cuối, không chỉ việc field cũ đã được xóa khỏi một màn hình UI.

Khi chuyển theo chiều ngược lại, phải quyết định số phận dữ liệu image còn trong Git và ý nghĩa dựng lại Application. Nếu giữ cả Git override lẫn live override mà không phân vai rõ, người vận hành có thể hiểu nhầm nguồn nào điều khiển image hiện tại.

Thay chart version, đổi key Helm hoặc di chuyển source path cũng cần lặp lại kiểm kê. Một file override Git vẫn tồn tại nhưng không còn được tên/path Application mới đọc sẽ không giúp phục hồi cấu hình như trước.

## 13. Chẩn đoán theo nơi đáng lẽ phải ghi

| Triệu chứng | Bằng chứng cần xem | Cách xử lý phù hợp |
|---|---|---|
| Không có commit nhưng image render đổi | Effective method, Application parameters | Xác định có đang ghi Application không |
| Application parameters đổi lại sau một lúc | Parent app/ApplicationSet/field ownership | Giải quyết nguồn quản lý cùng field |
| Updater Pod restart nhưng parameter vẫn còn | Application spec trong Kubernetes | Đây không phải dữ liệu chỉ nằm trong RAM updater |
| Git push lỗi dù Argo CD clone được | Quyền read so với write, branch protection | Chuẩn bị đúng credential/luồng Git |
| Commit tồn tại nhưng values.yaml không đổi | File .argocd-source hoặc target khác | Đọc đúng file updater đã chọn |
| Helm local render khác Argo CD | Source overrides, values/parameters hiệu lực | Cung cấp cùng input hoặc đổi thiết kế target |
| Commit mới chưa đổi desired image | Ref/path/source Application, overrides và refresh | Đối chiếu revision và manifest cuối |
| File values mới bị image parameter che | Spec Helm parameters và precedence | Hòa giải override theo ownership |
| App khác cũng đổi image | File values/base dùng chung | Thu hẹp write-back target và đánh giá phụ thuộc |
| CR gửi thành công nhưng không ghi gì | Selection/image status/candidate/method thực | Không xem API acceptance là thành công nghiệp vụ |
| Có PR mới nhưng workload vẫn cũ | Trạng thái merge và branch được Application đọc | Tiếp tục luồng chấp nhận/sync đúng phạm vi |
| Image mới bị đặt lại ngay sau rollback | Updater vẫn theo policy chọn candidate đó | Điều chỉnh/tạm ngừng đúng phạm vi trước phục hồi |

Thu thập theo một lần quan sát có thời điểm: CR spec/status, Application source và overrides, repo/branch/commit hoặc PR, render image và Pod đang chạy. Không trộn commit của lần chạy trước với Application spec vừa bị writer khác sửa rồi kết luận sai về method.

Nếu log ghi thành công nhưng chưa thấy image mong muốn, xác định log nói về chọn candidate, cập nhật Application, push commit hay mở PR. Những mốc này có nghĩa khác nhau và cần được ghi nhận riêng.

Khi Git có cạnh tranh, giữ diff của các writer khác và dùng cơ chế retry/merge được kiểm soát; không force push để làm write-back “xanh”. Với ghi Application, cập nhật khác cùng field cũng cần xử lý xung đột, không xem việc retry API là quyền tự quyết mọi thay đổi nghiệp vụ.

## 14. Chọn phương thức theo cách duy trì desired state

| Bối cảnh | Hướng lựa chọn cần cân nhắc | Điều kiện đi kèm |
|---|---|---|
| Lab hoặc app tạo trực tiếp, chấp nhận live override | Ghi Application có thể phù hợp | Audit/backup, ownership và cách dựng lại được hiểu rõ |
| Application được quản lý từ Git/app-of-apps | Ưu tiên giữ image input trong Git | Target/ref thực được đọc, tránh live override đối kháng |
| Application do ApplicationSet sinh | Đồng bộ với nguồn template/input và Git write-back phù hợp | Không để generator/updater tranh field |
| Production cần review/checks trước image đổi | Git với branch/PR/MR theo policy | Bot không bypass các cổng bắt buộc |
| Muốn Helm/Kustomize local dùng cùng input | Target values/kustomization phù hợp | Tách phạm vi file, tái hiện được render |
| Source nằm ở repo/chart không có quyền commit | Thiết kế nơi chứa override được phép quản lý | Không tự giả định fork/repo mới được Application đọc |

Bài thực hành hoàn tất khi có thể chứng minh hai Application chọn cùng candidate nhưng dữ liệu được giữ ở hai nơi khác nhau, giải thích được điều gì xảy ra khi mất live override, và chỉ ra commit/file nào giúp dựng lại input Git.

Đối với hệ thống thật, cần thêm bằng chứng rằng nguồn quản lý Application không đối kháng với updater, credential đúng vai trò, thay đổi đi qua các cổng cần thiết và sync/rollout được quan sát riêng sau write-back.

Quyết định đúng bắt đầu từ nơi tổ chức muốn duy trì image được chấp nhận. Ghi Application đưa override vào đối tượng hiện tại; ghi Git lưu thay đổi để nguồn cấu hình có thể được đọc lại. Cả hai vẫn cần kiểm chứng effective render, quyền sở hữu và trạng thái workload để biết ứng dụng đang chạy đúng image mong muốn.