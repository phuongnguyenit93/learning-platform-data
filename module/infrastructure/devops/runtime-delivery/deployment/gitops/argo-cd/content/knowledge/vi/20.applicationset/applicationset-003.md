# Phân biệt ApplicationSet controller và application controller

ApplicationSet controller quản lý **tập đối tượng Application**; application controller quản lý việc **đối soát tài nguyên mà từng Application mô tả**. ApplicationSet sinh được Application chưa có nghĩa workload đã được triển khai, và ApplicationSet không thay thế application controller.

Hai controller tạo thành các vòng điều khiển nối nhau. Khi điều tra một thay đổi chưa tới cluster, cần xác định nó đang dừng ở tầng generator/template, tầng Application, hay tầng render/sync của workload. Bài này giải thích trách nhiệm, chính sách và vòng đời của từng tầng, rồi quan sát chúng bằng lab hai Application chỉ quản lý ConfigMap.

## 1. Hai vòng reconcile, hai loại đầu ra

```mermaid
flowchart LR
    S[ApplicationSet và đầu vào generator] --> C1[ApplicationSet controller]
    C1 --> A1[Application Blue]
    C1 --> A2[Application Green]
    A1 --> C2[Application controller]
    A2 --> C2
    C2 --> R[Repo-server tạo manifest mong muốn]
    R --> C2
    C2 --> K[Kubernetes API của cluster đích]
    K --> L[ConfigMap, Deployment, Service và workload khác]
```

Có thể mô tả bằng hai câu hỏi:

```text
Vòng 1: Các Application hiện có có khớp tập Application
        mà generator và template của ApplicationSet mô tả không?

Vòng 2: Tài nguyên live của từng Application có khớp
        manifest mong muốn ở source/revision/path của nó không?
```

Tài liệu tích hợp mô tả ApplicationSet controller như một nơi tạo Application, còn việc triển khai tài nguyên của các Application thuộc Argo CD. [Argo CD: How ApplicationSet controller interacts with Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

Không coi một `Application` là bản sao Deployment. Nó là đối tượng khai báo nguồn, đích, project và chính sách đối soát cho một đơn vị ứng dụng.

## 2. Bảng trách nhiệm

| Công việc | ApplicationSet controller | Application controller và thành phần phối hợp |
|---|---|---|
| Đọc `ApplicationSet.spec.generators` | Có | Không dùng generator để sinh tập Application |
| Tạo tham số từ List/Git/Cluster hoặc generator khác | Có, theo generator | Không phải trách nhiệm chính |
| Áp template tạo desired Application | Có | Không thay template ApplicationSet |
| Tạo/update/delete Application được quản lý | Theo policy hiệu lực | Không phải vòng generator/template |
| Theo dõi source/path/revision của Application | Dùng giá trị đó khi sinh spec | Dùng spec để đối soát ứng dụng |
| Render Helm/Kustomize/manifests | Không phải vòng triển khai workload | Repo-server hỗ trợ tạo manifest cho application controller |
| So sánh desired/live workload | Không phải nhiệm vụ tạo tập Application | Có |
| Thực thi sync và hook của Application | Không trực tiếp apply workload theo vòng generator | Có, theo operation/policy và quyền |
| Phát hiện drift tài nguyên workload | Không thay vòng đối soát của Application | Có |
| Đăng ký cluster mới và cấp credentials | Không tự làm từ một dòng generator | Được chuẩn bị qua luồng quản lý cluster riêng |

Application controller liên tục quan sát trạng thái ứng dụng và so sánh live với desired state. Repo-server nhận thông tin source để tạo manifest, còn API server phục vụ UI/CLI và yêu cầu operation. [Argo CD: Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

Bảng trên mô tả trách nhiệm cốt lõi, không phủ nhận các tính năng phối hợp như Progressive Syncs. Những tính năng đó có thể điều phối thời điểm/nhóm Application được triển khai, nhưng thao tác đối soát và áp tài nguyên vẫn đi qua cơ chế Application tương ứng. Phải kiểm tra tính năng/phiên bản đang bật, thay vì áp một mô hình orchestration đặc biệt cho mọi ApplicationSet. [Argo CD: Progressive Syncs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Progressive-Syncs/).

## 3. Generator không phải công cụ render workload

Ví dụ một List generator có hai phần tử:

```yaml
generators:
  - list:
      elements:
        - environment: blue
          namespace: appset-loop-blue
          repoPath: lab/appset-loops/v1
        - environment: green
          namespace: appset-loop-green
          repoPath: lab/appset-loops/v1
```

Generator tạo hai bộ tham số. Template dùng chúng để tạo hai Application:

```text
environment=blue  -> Application appset-loop-blue
                    source.path=lab/appset-loops/v1
                    destination.namespace=appset-loop-blue

environment=green -> Application appset-loop-green
                    source.path=lab/appset-loops/v1
                    destination.namespace=appset-loop-green
```

Sau đó từng Application mới dẫn tới việc render ConfigMap từ path đã chọn và đối soát với cluster đích. List generator không tự đọc file ConfigMap rồi tạo ConfigMap ở từng namespace.

Với Git generator cũng cần phân biệt hai mục đích đọc Git:

| Đường đọc Git | Mục đích |
|---|---|
| Git generator đọc file/thư mục | Tìm tham số hoặc tập Application cần sinh |
| Source của Application được sinh | Tạo desired manifests cho workload |

Hai đường có thể dùng cùng repo/nhánh hoặc khác nhau. Revision của generator không tự đồng nghĩa revision workload trong `template.spec.source.targetRevision`; phải đọc cả hai cấu hình. Một commit chỉ sửa manifest workload có thể khiến Application OutOfSync mà không cần tập Application thay đổi.

Cluster generator dùng thông tin cluster đã đăng ký làm đầu vào phù hợp. Nó không tự cấp quyền Kubernetes hoặc tạo cluster credentials chỉ vì một entry mới xuất hiện trong danh sách. [Argo CD: List Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-List/).

## 4. Hai vị trí `syncPolicy` có ý nghĩa khác nhau

```yaml
spec:
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    spec:
      syncPolicy: {}
```

Cả hai có tên `syncPolicy` nhưng ở hai cấp API khác nhau:

| Vị trí | Điều khiển |
|---|---|
| `ApplicationSet.spec.syncPolicy` | Chính sách quản lý Application/vòng đời liên quan của ApplicationSet |
| `ApplicationSet.spec.template.spec.syncPolicy` | Giá trị syncPolicy được ghi vào Application con, điều khiển sync workload |
| `Application.spec.syncPolicy` sau khi sinh | Cấu hình thực tế application controller đọc cho ứng dụng đó |

Ví dụ chính sách tạo/update/delete Application:

```yaml
spec:
  syncPolicy:
    applicationsSync: create-update
```

Ví dụ automation workload được đưa vào Application con:

```yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: true
          prune: false
          selfHeal: true
```

`applicationsSync: create-update` không có nghĩa “workload chỉ được create và update, không bị prune”. Ngược lại, `automated.prune: false` ở Application con không ngăn ApplicationSet xóa chính Application đó khi tập đầu ra thay đổi theo policy.

### Policy hiệu lực có thể chịu cấu hình controller

ApplicationSet có các policy như `sync`, `create-only`, `create-update`, `create-delete`. Chúng giới hạn loại thay đổi controller thực hiện lên Application được quản lý. Cấu hình `--policy` và cơ chế cho phép override theo ApplicationSet ảnh hưởng policy hiệu lực; không chỉ nhìn một field trong YAML rồi kết luận controller chắc chắn làm theo nó. [Argo CD: Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

| Policy | Tạo Application | Update Application | Xóa theo chênh lệch tập sinh |
|---|---|---|---|
| `sync` | Có | Có | Có |
| `create-only` | Có | Không | Không |
| `create-update` | Có | Có | Không |
| `create-delete` | Có | Không | Có |

Bảng không phải cam kết chặn mọi đường xóa Application, đặc biệt khi owner ApplicationSet bị xóa. Cần xét vòng đời Kubernetes riêng ở phần sau.

## 5. Vì sao sửa Application con có thể bị ghi lại?

ApplicationSet giữ desired spec của Application theo generator/template. Nếu bạn sửa `source.path` hoặc `targetRevision` trực tiếp trên Application con, controller có thể đưa nó trở lại giá trị template ở lần reconcile sau khi policy cho update và field đó không được bỏ qua.

Điều này khác drift của Deployment:

```text
Sửa Application.spec.source.path bằng tay
    -> drift ở tầng ApplicationSet quản lý Application

Sửa ConfigMap.data hoặc Deployment.spec bằng tay
    -> drift ở tầng Application quản lý workload
```

Muốn đổi lâu dài, sửa nguồn generator/template hoặc nguồn Git đang quản lý ApplicationSet. Không sửa con rồi tăng quyền hoặc restart controller vì thấy thay đổi bị trả lại.

Có các ngoại lệ như `ignoreApplicationDifferences` hoặc chính sách không update. Chúng cần được cấu hình chủ đích; đồng thời có giới hạn khi patch các danh sách. Đừng mặc định mọi field live của Application đều luôn bị ghi lại hoặc đều luôn được giữ. [Argo CD: Ignore certain changes to Applications](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/#ignore-certain-changes-to-applications).

Đặc biệt, tắt auto-sync trực tiếp trên Application con có thể bị template bật lại. Muốn tạm dừng workload, phải xác định nguồn và policy nào quản lý field đó, cùng các nguồn gọi manual sync khác.

## 6. Tạo được Application không đồng nghĩa triển khai được

Có nhiều trạng thái hợp lệ:

| ApplicationSet | Application con | Workload | Diễn giải |
|---|---|---|---|
| Sinh đúng Application | Manual sync, OutOfSync | Chưa có ConfigMap | Tầng tạo Application đã đạt; chưa yêu cầu triển khai |
| Sinh đúng Application | Repo/render lỗi | Chưa đạt desired state | Kiểm tra source và đường render |
| Sinh đúng Application | Destination/project không hợp lệ | Chưa triển khai | Kiểm tra policy/đăng ký cluster |
| Sinh đúng Application | Sync bị Kubernetes Forbidden | Chưa hoàn tất | Kiểm tra principal/quyền ở cluster đích |
| Template/generator lỗi | Application cũ có thể còn | Workload cũ có thể tiếp tục chạy | Lỗi sinh tập mới chưa tự mô tả toàn bộ trạng thái runtime |
| Không có thay đổi tập sinh | Application phát hiện commit workload mới | OutOfSync | Hai vòng có đầu vào thay đổi độc lập |

Một condition tốt ở ApplicationSet chủ yếu cung cấp bằng chứng về việc sinh/áp tập Application theo cơ chế đó. Muốn kết luận rollout đã đạt, phải đọc sync/health/operation của Application và workload live. Không dùng “ApplicationSet reconcile thành công” thay cho kiểm tra hoạt động dịch vụ.

Cũng cần phân biệt lỗi lấy đầu vào với một kết quả generator hợp lệ nhưng rỗng. Kết quả rỗng có thể dẫn tới xóa Applications không còn mong muốn khi policy cho phép. Đừng gọi mọi trường hợp “không sinh được app” là tương đương và tự xóa tài nguyên để sửa.

## 7. Vòng đời khi bỏ một phần tử hoặc xóa ApplicationSet

```mermaid
flowchart TD
    G[Đầu ra generator không còn Application X] --> P{Policy cho xóa Application?}
    P -->|Có| D[Yêu cầu xóa Application X]
    P -->|Không| K[Application X có thể được giữ theo policy]
    D --> F{Finalizer và chính sách vòng đời của X}
    F --> W[Dọn hoặc giữ workload theo cơ chế tương ứng]
```

Đó là một đường. Đường khác là xóa đối tượng ApplicationSet: Applications sinh ra thường có owner reference về ApplicationSet, nên Kubernetes garbage collection có thể tham gia xóa chúng.

`create-update` hoặc `create-only` không phải nút chặn mọi cascade qua owner reference khi xóa ApplicationSet. Với finalizer dọn tài nguyên trên Application, việc xóa con tiếp tục có thể dẫn tới dọn workload. [Argo CD: Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

`preserveResourcesOnDeletion: true` ở ApplicationSet phục vụ giữ tài nguyên triển khai khi kết thúc Application theo cơ chế được mô tả; nó không tắt prune trong một Application còn tồn tại. Luôn đọc owner references, finalizers và policy live trước thao tác xóa, nhất là khi cấu hình đã thay đổi sau lần tạo ban đầu.

Một label ghi tên ApplicationSet giúp lọc trong lab nhưng không thay owner reference. Một hàng biến mất khỏi generator không đồng nghĩa ConfigMap đã mất ở cluster đích; phải đọc kết quả từng tầng.

## 8. Thực hành hai vòng reconcile với Blue và Green

Lab dùng hai namespace đã chuẩn bị: `appset-loop-blue` và `appset-loop-green`. Hai Application chỉ quản lý một ConfigMap trong namespace tương ứng, không có dữ liệu thật, Namespace manifest, PVC hoặc hook. Không bật Progressive Syncs trong bài này.

Cần ApplicationSet controller hoạt động với policy cho phép tạo và update Application. Nếu controller được cấu hình create-only hoặc dry-run, ghi lại giới hạn thay vì thay cấu hình toàn instance để làm bài. Project lab và destination credentials được người vận hành chuẩn bị đúng phạm vi.

### 8.1. Manifest workload trong Git

Cấu trúc repository:

```text
lab/
  appset-loops/
    v1/
      configmap.yaml
    v2/
      configmap.yaml
bootstrap/
  appset-loop-project.yaml
  appset-loops.yaml
```

`lab/appset-loops/v1/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: loop-demo
  labels:
    training.example.com/lab: appset-loops
data:
  message: "version one from the Application source"
```

`lab/appset-loops/v2/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: loop-demo
  labels:
    training.example.com/lab: appset-loops
data:
  message: "version two from the Application source"
```

Không ghi namespace; Application con chọn namespace đích. Hai path tạo cùng kind/name để khi Blue chuyển path, ConfigMap có thể được cập nhật tại chỗ thay vì đổi danh tính. Không tự ghi tracking metadata vào Git.

Commit/push cả hai path theo quy trình repository lab trước khi tạo ApplicationSet. Thay URL ví dụ trong các bước sau bằng repository thật đã được Argo CD cho phép đọc.

### 8.2. Project lab

`bootstrap/appset-loop-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: appset-loop-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: appset-loop-blue
    - server: https://kubernetes.default.svc
      namespace: appset-loop-green
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
```

Lab dùng cluster chứa bản cài làm destination để `https://kubernetes.default.svc` rõ nghĩa. Nếu dùng cluster remote, thay endpoint đăng ký và context đích nhất quán. Namespace được chuẩn bị riêng; không cần `CreateNamespace=true`.

### 8.3. ApplicationSet baseline

`bootstrap/appset-loops.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: appset-loops
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions: ["missingkey=error"]
  generators:
    - list:
        elements:
          - environment: blue
            namespace: appset-loop-blue
            repoPath: lab/appset-loops/v1
          - environment: green
            namespace: appset-loop-green
            repoPath: lab/appset-loops/v1
  syncPolicy:
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'appset-loop-{{ .environment }}'
      labels:
        training.example.com/set: appset-loops
    spec:
      project: appset-loop-lab
      source:
        repoURL: https://git.example.com/platform/gitops-training.git
        targetRevision: main
        path: '{{ .repoPath }}'
      destination:
        server: https://kubernetes.default.svc
        namespace: '{{ .namespace }}'
      syncPolicy: {}
```

Dùng Go Template và `missingkey=error` để tham số thiếu được báo rõ. Các field templated trong ví dụ đều là chuỗi; không template toàn bộ object syncPolicy hoặc bool như một chuỗi. [Argo CD: Go Template](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/GoTemplate/).

Baseline cố ý không có automated sync trong `template.spec.syncPolicy`. `preserveResourcesOnDeletion` ở cấp ApplicationSet hỗ trợ tránh dọn workload ngoài ý định trong lab; kiểm tra finalizers live trước khi dựa vào nó.

### 8.4. Apply ApplicationSet, quan sát tầng Application

Các lệnh dùng Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd

kubectl --context "$TARGET_CONTEXT" get namespace appset-loop-blue appset-loop-green
argocd version --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/appset-loop-project.yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/appset-loops.yaml
```

Đây là bootstrap đúng hai đối tượng lab do người có quyền thực hiện; không cấp quyền quản trị ApplicationSet dùng chung cho mọi developer chỉ để làm bài.

Đọc ApplicationSet và Applications được sinh:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applicationset appset-loops -o yaml

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get applications -l training.example.com/set=appset-loops \
  -o custom-columns=NAME:.metadata.name,PATH:.spec.source.path,DESTINATION:.spec.destination.namespace

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application appset-loop-blue -o yaml
```

Kỳ vọng có đúng hai Application, source path v1, namespace tương ứng, owner reference về ApplicationSet và không có automated sync. Điều kiện/status ApplicationSet có thể khác tên theo phiên bản; đọc thông điệp và generation liên quan, không chỉ tìm một từ `Ready`.

Nếu chưa có Applications, điều tra conditions/events của ApplicationSet, generator/template, quyền tạo Application và controller namespace/watch configuration. Không chuyển ngay sang lỗi quyền tạo ConfigMap vì chưa tới tầng đó.

### 8.5. Chưa sync: workload chưa được tạo theo baseline

```bash
argocd app get appset-loop-blue --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n appset-loop-blue \
  get configmap loop-demo
```

Trong namespace lab ban đầu không có ConfigMap và không có nguồn ghi khác, kỳ vọng ConfigMap chưa tồn tại, Application có thể OutOfSync/Missing. ApplicationSet đã hoàn thành việc sinh Application nhưng không trực tiếp tạo ConfigMap.

Nếu ConfigMap đã có, kiểm tra UID, metadata, lịch sử và nguồn automation trước khi kết luận ApplicationSet tự sync. Các namespace phải là fixtures riêng để kết quả dễ giải thích.

### 8.6. Manual sync Blue, giữ Green chưa sync

```bash
argocd app diff appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n appset-loop-blue \
  get configmap loop-demo -o yaml

kubectl --context "$TARGET_CONTEXT" -n appset-loop-green \
  get configmap loop-demo
```

Kỳ vọng Blue có message v1 còn Green chưa có ConfigMap. Cả hai Application vẫn được ApplicationSet quản lý, nhưng trạng thái triển khai riêng biệt theo operation của chúng. Không cần sync toàn bộ set để sửa một app.

`app diff` có thể trả exit code báo có khác biệt; đọc output để phân biệt với lỗi render. Không dùng prune, force hoặc replace ở lab ConfigMap này.

### 8.7. Đổi một tham số generator, quan sát hai bước riêng

Trong ApplicationSet, chỉ đổi `repoPath` của phần tử Blue thành `lab/appset-loops/v2`; giữ tên/environment/namespace Blue và toàn bộ phần Green. Đưa thay đổi qua nguồn quản lý và apply lại đúng file ApplicationSet.

Đọc Application Blue:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application appset-loop-blue \
  -o jsonpath='{.spec.source.path}{"\n"}{.spec.destination.namespace}{"\n"}'

argocd app get appset-loop-blue --refresh \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n appset-loop-blue \
  get configmap loop-demo -o jsonpath='{.data.message}{"\n"}'
```

Trước manual sync mới, kỳ vọng source.path của Application đã là v2 nhưng live ConfigMap vẫn v1. Đây là hai bằng chứng ở hai vòng khác nhau:

```text
ApplicationSet controller: cập nhật desired Application sang path v2
Application controller: thấy desired workload v2 khác live v1
Chưa có manual sync và không auto-sync: live chưa được cập nhật
```

Sau khi diff đúng ConfigMap, sync riêng Blue:

```bash
argocd app diff appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app sync appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Đọc lại message và UID ConfigMap. Kỳ vọng message v2, UID giữ nguyên nếu chỉ cập nhật tại chỗ. Green vẫn trỏ v1 và không tự có ConfigMap vì lab chưa sync nó.

Nếu path không đổi, kiểm tra policy create/update, template, ignored fields và conditions của ApplicationSet. Nếu path đổi nhưng live không đổi sau yêu cầu sync, chuyển sang operation/source/permission của Application; không sửa generator lặp lại để chữa một lỗi Kubernetes.

### 8.8. Chỉ sửa manifest workload, không sửa ApplicationSet

Đổi message trong file Git v2 thành một nội dung mới, commit/push nhánh mà Blue đang theo dõi. Không sửa generator hoặc template.

Refresh/diff Blue. Kỳ vọng Application phát hiện desired workload mới dù source.path vẫn v2 và tập Applications không thay đổi. Manual sync Blue sẽ áp message mới theo vòng đối soát Application.

Bước này chứng minh ApplicationSet không cần được apply lại cho mọi commit của workload. Cũng không cần Git generator tham gia để Application hiện có theo dõi source của chính nó.

### 8.9. Phiếu kết quả

| Mốc | ApplicationSet/Applications | Workload Blue | Workload Green |
|---|---|---|---|
| Apply baseline | Có hai app, đều path v1 | Chưa có | Chưa có |
| Manual sync Blue | Tập app không đổi | v1 | Chưa có |
| Đổi tham số Blue sang v2 | Blue path v2, Green path v1 | Vẫn v1 trước sync | Chưa có |
| Manual sync Blue tiếp | Tập app không đổi | v2 | Chưa có |
| Commit workload v2 mới | AppSet không đổi, Blue OutOfSync | Giá trị trước sync | Chưa có |
| Sync Blue | AppSet không đổi | Giá trị mới | Chưa có |

Bảng dựa trên điều kiện lab không có auto-sync hay nguồn ghi khác. Nếu kết quả khác, ghi nguồn điều khiển thực tế thay vì sửa bằng tay cho giống bảng.

## 9. Dọn lab mà vẫn hiểu từng tầng

Có thể giữ lab để tiếp tục học. Nếu dọn, xác nhận đúng set chỉ có hai Application và chúng chỉ quản lý ConfigMap bài học.

Một cách dọn tường minh là giữ Applications trước rồi kết thúc từng app theo phạm vi đã kiểm tra:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  delete applicationset appset-loops --cascade=orphan
```

Lựa chọn orphan ở đây giữ Application dependents khi xóa set. Đọc lại Applications và owner references; set không còn nên không tạo lại con. Nó không tự tuyên bố workload đã bị dọn.

Sau đó dùng Argo CD xóa từng Application có cascade tường minh:

```bash
argocd app delete appset-loop-blue --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

argocd app delete appset-loop-green --cascade=true --wait \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

CLI cascade có thể thêm cơ chế finalizer cần thiết cho yêu cầu dọn Application. Đọc prompt và phạm vi trước xác nhận; Green chưa có ConfigMap cũng phải kiểm tra trước khi kết thúc.

Xác minh Application đã mất và ConfigMap lab không còn ở cả hai namespace. Chỉ dọn project sau khi không còn Application tham chiếu; không xóa namespace do quy trình khác chuẩn bị. Cập nhật nguồn bootstrap để lab không được tái tạo ngoài ý muốn.

Không xóa một Application con trong khi ApplicationSet vẫn sinh nó rồi kết luận rằng thao tác xóa “không có tác dụng”: controller có thể đang khôi phục đúng tập mong muốn. Muốn bàn giao hoặc ngừng quản lý cần xử lý nguồn sinh trước.

## 10. Chọn nơi bắt đầu điều tra

| Triệu chứng | Tầng kiểm tra trước |
|---|---|
| Không sinh Application hoặc số lượng sai | Generator output, template, ApplicationSet conditions/events |
| Tên Application trùng hoặc không hợp lệ | Cách tạo metadata.name từ tham số và tính duy nhất đầu ra |
| Source/path/project của con không cập nhật | Policy update hiệu lực, template và ignore rules |
| Sửa con bị quay về | Nguồn generator/template đang quản lý field |
| Có Application nhưng repo/render lỗi | Source/revision/path và repo-server/credentials |
| Có Application OutOfSync nhưng không triển khai | Manual/automated policy, sync windows và operation |
| Sync Kubernetes Forbidden | Principal và quyền tại destination |
| AppSet không lỗi nhưng Deployment không Healthy | Application health và điều kiện workload/controller liên quan |
| Xóa con rồi nó xuất hiện lại | ApplicationSet còn sinh con, không phải workload self-heal |
| Bỏ phần tử khiến workload bị dọn | Policy xóa Application, owner references/finalizers và cơ chế cascade |

Các lệnh đọc hữu ích:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  describe applicationset appset-loops

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get application appset-loop-blue -o yaml

argocd app get appset-loop-blue \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"
```

Nếu cần logs, xác định deployment/Pod controller thật của bản cài và quyền đọc trước. ApplicationSet controller logs phục vụ generator/template/quản lý con; application controller logs phục vụ đối soát/operation; repo-server logs phục vụ đường render. Không cần restart mọi thành phần để thay cho việc đọc đúng trạng thái.

## 11. Quyền và phạm vi của hai controller

ApplicationSet có thể tạo nhiều Application và chọn các field có ý nghĩa quản trị như project/destination/source. Vì vậy, quyền sửa ApplicationSet hoặc nguồn generator cần được kiểm soát phù hợp; quyền này khác quyền sync một app có sẵn. [Argo CD: ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

ApplicationSet controller chủ yếu thao tác các Application trong phạm vi Kubernetes mà nó được cấu hình theo dõi/quản lý. Mô hình thường đặt set và con trong namespace Argo CD; các tính năng any-namespace thay đổi phạm vi được hỗ trợ theo cấu hình. Không biến mô tả triển khai mặc định thành khẳng định mọi bản cài đều chỉ có đúng một namespace có thể được theo dõi.

Còn application controller cần đường đọc nguồn và credentials/quyền destination cho workload. Người dùng được sửa template không tự cấp credentials remote mới. Khi hai tầng quyền khác nhau, có thể sinh được Application nhưng không triển khai được tài nguyên; đó là trạng thái phải chẩn đoán theo đúng API/principal.

Đừng cho dữ liệu generator không được tin cậy tự lựa chọn project rộng hoặc namespace control plane trong template chỉ vì generator giúp tự động hóa. Tự động hóa tạo Application làm tăng nhu cầu hiểu quyền của field, không giảm nhu cầu đó.

## 12. Tự kiểm tra hiểu biết

**1. ApplicationSet vừa tạo hai Application, có chắc hai ConfigMap đã có không?**

Không. Cần xem manual/automated sync và kết quả của từng Application.

**2. ConfigMap bị sửa live, controller nào phát hiện drift workload?**

Application controller theo desired manifests của Application. ApplicationSet controller không thay vòng đó.

**3. Thay source.path của Application con rồi bị trả lại, có phải Git workload sai không?**

Chưa thể kết luận. Có thể ApplicationSet đang đưa spec con trở về template theo policy update.

**4. `applicationsSync: create-update` có ngăn workload bị prune không?**

Không. Nó điều khiển cách ApplicationSet sửa tập Application; prune workload là chính sách/operation của Application.

**5. Chỉ sửa message trong path workload đang được con theo dõi có cần apply lại ApplicationSet không?**

Không theo baseline. Application hiện có tiếp tục theo dõi source/revision của chính nó và có thể phát hiện thay đổi.

**6. Vì sao phải đọc owner references và finalizers khi xóa set?**

Vì vòng đời xóa đi qua ApplicationSet, Application và workload, với Kubernetes garbage collection và Argo CD finalization ở các tầng khác nhau.

Khi nhìn một thay đổi, hãy chỉ ra object đầu vào và object đầu ra của mỗi vòng reconcile. ApplicationSet quản lý tập Application; từng Application tiếp tục quản lý desired/live của workload. Cách tách này giúp đặt policy đúng chỗ và tìm đúng tầng khi việc triển khai chưa đạt trạng thái mong muốn.