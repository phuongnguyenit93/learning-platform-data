# Tách repository cấu hình nền tảng khỏi repository ứng dụng

Tách repository giúp tách quyền thay đổi hệ thống phân phối khỏi quyền thay đổi workload. Đội ứng dụng có thể sửa manifest, values hoặc image version của dịch vụ mà không đồng thời được sửa AppProject, RBAC, cluster credentials hay ApplicationSet của nền tảng.

Ranh giới có ý nghĩa khi quyền ghi, review, credentials tự động hóa và policy Argo CD cùng phản ánh cách chia đó. Chỉ tạo hai thư mục `platform/` và `apps/` trong một repository mà mọi người đều ghi trực tiếp được vào mọi file chưa tạo ra cùng mức phân tách.

Bài này trình bày cách phân loại cấu hình, bố trí nguồn Git, nối Application từ repo nền tảng tới repo ứng dụng, và tổ chức promotion/rollback khi thay đổi trải qua nhiều repository.

## 1. Phân biệt ba loại repository

| Loại | Nội dung thường có | Nhịp thay đổi và chủ quản |
|---|---|---|
| Source code ứng dụng | Mã nguồn, unit test, Dockerfile, cấu hình build | Đội phát triển, pipeline build/test |
| Cấu hình triển khai ứng dụng | Manifest workload, Helm values, Kustomize overlays, image/digest theo môi trường | Đội ứng dụng và người phụ trách phát hành theo phạm vi |
| Cấu hình nền tảng | Cấu hình Argo CD, AppProject/RBAC, Application/ApplicationSet, policy và add-on nền tảng | Platform team và các chủ quản có quyền tương ứng |

Tài liệu Argo CD khuyến nghị cân nhắc tách cấu hình Kubernetes khỏi source code để làm rõ lịch sử thay đổi và quyền truy cập. Việc tách tiếp **platform config** với **application config** trong bài này phát triển từ nhu cầu phân quyền và vòng đời quản trị của hai nhóm cấu hình đó. [Argo CD: Best Practices](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/).

Không bắt buộc mỗi dịch vụ phải có đúng ba repository. Một tổ chức có thể có app-config monorepo cho nhiều dịch vụ hoặc nhiều repo theo miền quản lý. Điều cần rõ là ai thay được phần nào và thay đổi đó có thể gây tác động gì.

### Không phân loại chỉ theo Kind

Một NetworkPolicy có thể do platform áp chuẩn chung hoặc do đội ứng dụng quản lý theo quyền được giao. ServiceAccount/Role có thể phục vụ workload cụ thể nhưng vẫn cần review theo quyền mà chúng cấp. CRD và controller dùng chung thường có vòng đời khác custom resource của một ứng dụng.

Hãy phân loại theo trách nhiệm, phạm vi ảnh hưởng và quyền cần để quản lý, thay vì đưa tất cả file YAML vào một repo chỉ vì chúng cùng định dạng.

## 2. Quyền sửa Git có thể trở thành quyền triển khai

Nếu Application theo dõi một nhánh và automated sync đang bật, một thay đổi được đưa vào nhánh đó có thể trở thành desired state áp dụng lên cluster. Do đó, quyền merge vào config repo là một phần của quyền phát hành.

Cần đọc cả hai mặt:

```text
Ai có thể thay đổi nguồn Git được Application theo dõi?

Ai có thể thay đổi chính Application, project, destination,
source, revision và các chính sách triển khai?
```

Đội được sửa cấu hình workload không mặc nhiên phải được chọn một project rộng hơn hoặc sửa global RBAC. Tách repo nền tảng giúp tổ chức rõ luồng thay đổi ở mặt thứ hai.

Repo tách riêng cũng chưa đủ nếu cùng một token CI có quyền ghi toàn bộ cả hai repo, hoặc một nhóm có quyền bypass mọi kiểm soát review. Phải xem quyền hiệu lực của người và automation, không chỉ danh sách chủ quản trong tài liệu.

## 3. Bố trí repository mẫu

### Repository nền tảng

```text
platform-config/
  clusters/
    training/
      projects/
        demo-team.yaml
      applications/
        demo-training.yaml
      platform-addons/
        ingress-controller.yaml
        policy-controller.yaml
    production/
      projects/
      applications/
      platform-addons/
  argocd/
    rbac/
    settings/
  policies/
  .github/
    CODEOWNERS
```

Các file nền tảng cần được render/quản lý bằng cơ chế đã chọn; một cây thư mục tự nó không khiến Argo CD tự đọc mọi file. Mỗi bootstrap/ApplicationSet/Application phải trỏ đúng path cần quản lý.

### Repository cấu hình ứng dụng

```text
demo-app-config/
  apps/
    demo/
      base/
        deployment.yaml
        service.yaml
        kustomization.yaml
      overlays/
        development/
          kustomization.yaml
        production/
          kustomization.yaml
  environments/
    training/
      configmap.yaml
  .github/
    CODEOWNERS
```

Cây này minh họa nơi lưu cấu hình. Lab bên dưới chỉ dùng ConfigMap ở `environments/training` để không cần triển khai workload hoặc dữ liệu thật.

### Liên kết giữa hai repo

```mermaid
flowchart LR
    C[Mã nguồn ứng dụng và CI] --> I[Image được build và kiểm chứng]
    I --> A[Repo cấu hình ứng dụng]
    P[Repo cấu hình nền tảng] --> D[Định nghĩa Application và AppProject]
    D -->|source repo/path/revision| A
    A --> R[Argo CD render và đối soát]
    D --> R
    R --> K[Namespace workload được phép]
```

Repo nền tảng định nghĩa “Application nào được chạy từ đâu, vào đâu, dưới project nào”. Repo ứng dụng định nghĩa “workload mong muốn của Application đó là gì”. Hai phía phối hợp nhưng không cần nhận cùng quyền sửa.

## 4. Ma trận quyền và credentials

| Chủ thể | Repo source code | Repo app config | Repo platform config | Quyền Argo CD/Kubernetes |
|---|---|---|---|---|
| Đội ứng dụng | Theo phạm vi phát triển | Đề xuất/merge theo môi trường được giao | Đề xuất thay đổi qua luồng platform nếu cần | get/sync hoặc quyền khác có phạm vi |
| CI build | Đọc nguồn và xuất artifact | Có thể mở PR cập nhật version nếu được cấp | Không tự có quyền sửa governance | Không mặc nhiên cần credentials ghi cluster |
| Automation promotion | Đọc version đã kiểm chứng | Cập nhật đúng phần/môi trường | Chỉ cập nhật pin/catalog khi thiết kế yêu cầu | Quyền tối thiểu cho công việc cụ thể |
| Platform team | Không cần quyền phát triển mọi ứng dụng để quản lý nền tảng | Quyền hỗ trợ theo quy trình | Quản lý policy, bootstrap, ApplicationSet và hệ thống | Quyền nền tảng phù hợp |
| Argo CD | Đọc nguồn cần render | Đọc repo/path được cho phép | Đọc repo nền tảng nếu dùng GitOps cho bootstrap | Credentials destination và policy riêng |

Phân biệt **Git credentials đọc của Argo CD** với **Git credentials ghi của CI**. Argo CD đọc manifest không đồng nghĩa cần token có quyền push vào repo. CI chỉ cập nhật file version cũng không vì thế cần token quản trị Argo CD hoặc kubeconfig cluster-admin.

Với private repositories, credential templates có thể khớp theo URL prefix và phục vụ nhiều repo. Vì vậy, hai repo khác tên chưa chắc được dùng credentials có phạm vi khác nhau. Kiểm tra phạm vi token/SSH key/provider app và template thực tế; AppProject source policy là một lớp kiểm soát riêng. [Argo CD: Private Repositories — Credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates).

Không đặt bearer token, kubeconfig hoặc client secret plaintext vào repo nền tảng chỉ vì nó là repo private. Repo có thể chứa tham chiếu và cấu hình tích hợp secret theo thiết kế; cơ chế quản lý secret cần được quyết định riêng. [Argo CD: Secret Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/secret-management/).

## 5. Review và bảo vệ nhánh phải thực thi được

Một cách tổ chức trên GitHub là dùng CODEOWNERS kết hợp rule yêu cầu review/status checks. Ví dụ trong repo nền tảng:

```text
* @example/platform-team
/clusters/production/ @example/platform-production
/.github/CODEOWNERS @example/repository-admins
```

Trong repo ứng dụng:

```text
* @example/app-maintainers
/apps/demo/overlays/production/ @example/app-release
/.github/CODEOWNERS @example/repository-admins
```

Đây là ví dụ cú pháp, không phải tên nhóm thật. CODEOWNERS xác định người/nhóm được yêu cầu review, còn yêu cầu approval trước merge phải được cấu hình bằng cơ chế repository tương ứng. GitHub mô tả riêng việc yêu cầu code owner review và branch protection. [GitHub: About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners), [GitHub: About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Cần kiểm tra quyền bypass và quyền sửa chính file ownership/rules. Đừng coi có một file CODEOWNERS là bằng chứng không ai có thể ghi thẳng vào nhánh triển khai.

Với nhà cung cấp Git khác, áp dụng mô hình tương đương theo tính năng thực tế. Ý định cần giữ là: một thay đổi app thông thường không tự sửa policy nền tảng, và một thay đổi production đi qua luồng review phù hợp.

## 6. Các đối tượng bootstrap có mức quyền đặc biệt

### Application trong repo nền tảng

Một Application chọn project, source, destination, revision và sync policy. Đổi các field đó có thể thay đổi ranh giới quản lý, không chỉ sửa một giá trị nghiệp vụ của ứng dụng.

Trong mô hình tập trung của bài, platform quản lý Application definitions. Đội ứng dụng đề xuất thay đổi source/destination/project khi cần qua luồng nền tảng; họ vẫn có thể đổi manifest workload trong app repo theo phạm vi được cấp.

Nếu tổ chức cần self-service Application ở namespace của đội, phải thiết kế thêm mô hình namespace/permission phù hợp. Việc chuyển file Application sang app repo tự nó chưa tạo một cơ chế self-service được kiểm soát.

### App of Apps

Một Application cha có thể tạo các Application con. Repository nguồn của cha vì thế mang khả năng quản trị quan trọng, đặc biệt khi có thể lựa chọn project của con. Tài liệu Argo CD nêu App of Apps là công cụ cần được kiểm soát ở mức admin, chú ý review trường `project`. [Argo CD: Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/).

Không trỏ một root bootstrap có quyền cao vào một thư mục mà mọi app developer đều có thể thay tùy ý. Cũng không đặt root bootstrap bên trong chính path workload với glob/recurse quá rộng khiến một file mới trở thành cấu hình quản trị ngoài dự kiến.

### ApplicationSet và nguồn generator

ApplicationSet có thể sinh số lượng lớn Application. Nếu template cho phép project hoặc destination đến từ dữ liệu người khác sửa được, quyền ghi vào nguồn generator có thể tác động đến governance.

Một cách giảm phạm vi trong mô hình phù hợp là giữ các field ranh giới quan trọng cố định/được kiểm soát trong template, rồi chỉ để dữ liệu app cung cấp phần đã chấp nhận. Nhưng vẫn phải review phạm vi nguồn generator, số lượng đầu ra và cách xóa Application. [Argo CD: ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Không chỉ bảo vệ file ApplicationSet mà bỏ qua repo chứa các file generator. Nguồn dữ liệu cũng là đầu vào có quyền ảnh hưởng hành vi.

## 7. Chọn cách theo dõi version giữa hai repo

### Theo dõi nhánh app-config

```yaml
source:
  repoURL: https://git.example.com/demo/demo-app-config.git
  targetRevision: main
  path: apps/demo/overlays/development
```

Một thay đổi merge vào `main` có thể được Application nhìn thấy mà không cần sửa repo nền tảng. Mô hình này giảm số bước cho thay đổi app thường lệ, nhưng quyền merge vào nhánh/app path đang theo dõi chính là một phần của quyền thay đổi môi trường đó.

### Pin commit app-config trong repo nền tảng

```yaml
source:
  repoURL: https://git.example.com/demo/demo-app-config.git
  targetRevision: <commit SHA đã được chọn>
  path: apps/demo/overlays/production
```

Chuỗi trong dấu ngoặc là chỗ cần thay bằng SHA thật, không phải revision hợp lệ để apply nguyên xi. Với cách pin, thay đổi app-config chưa được triển khai cho đến khi Application được chuyển sang commit đã chọn. Repo nền tảng hoặc một release catalog có một bước cập nhật pin rõ ràng.

| Cách theo dõi | Ai quyết định desired revision được triển khai? | Điều cần cân nhắc |
|---|---|---|
| Branch | Người/quy trình đưa commit vào nhánh theo dõi, cùng policy sync | Phạm vi review và quyền merge phải khớp môi trường |
| Commit pin | Người/quy trình cập nhật ref của Application/catalog | Có thêm bước promotion; cần tránh biến platform thành nút nghẽn không cần thiết |
| Tag/version | Theo semantics và cơ chế bảo vệ tag/artifact thực tế | Không mặc định mọi tag đều bất biến nếu hệ thống cho ghi đè |

Đây là lựa chọn quản trị phát hành, không có một đáp án cho mọi môi trường. Development có thể theo nhánh, production có thể chọn pin; cũng có thể dùng nhánh bảo vệ và review production trong app-config repo nếu đó là mô hình đã chọn.

### Phụ thuộc phải đủ tái lập

Pin commit của repo app chưa chắc làm toàn bộ output bất biến nếu repo đó dùng remote base hoặc dependency trôi nổi. Tài liệu Argo CD nêu ví dụ manifest thay đổi ý nghĩa khi nguồn Helm/Kustomize phía trên thay đổi mà Git của bạn không đổi. [Argo CD: Ensuring manifests at Git revisions are truly immutable](https://argo-cd.readthedocs.io/en/stable/user-guide/best_practices/#ensuring-manifests-at-git-revisions-are-truly-immutable).

Ghi rõ chart version, remote base revision và cách giữ artifact/image theo quy trình. Tách repo phải đi kèm quản lý dependency, không tạo một mạng tham chiếu tới `main` ở mọi nơi rồi gọi đó là bản phát hành đã khóa.

## 8. Multiple sources không thay thế ranh giới quản trị

Một Application có thể dùng nhiều source, ví dụ chart được nền tảng lựa chọn và values ở repo ứng dụng. Tính năng này kết hợp đầu ra thành **một Application**, không tạo hai vùng quyền độc lập bên trong nó. [Argo CD: Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

Khi dùng:

- Đọc toàn bộ source/ref và tập tài nguyên kết hợp.
- Xác định ai được thay chart, values, overrides và revision.
- Kiểm tra values có thể làm thay đổi những phần chức năng/quyền nào của chart.
- Điều tra trùng danh tính tài nguyên giữa các source, không dùng override như một cơ chế ownership mơ hồ.

Không gom tất cả platform add-ons và mọi app độc lập vào một Application multi-source chỉ để có một nút Sync. Chúng có vòng đời, quyền quản trị và kế hoạch xóa khác nhau.

## 9. Thực hành hai repository với một ConfigMap

Lab dùng repo nền tảng giữ AppProject/Application, repo ứng dụng giữ một ConfigMap. Nó minh họa liên kết qua source URL/path và chứng minh thay đổi app không cần sửa chính sách nền tảng.

Không cần tạo hosted repository mới bằng bài này nếu đã có môi trường lab tương ứng; chuẩn bị hai repository được phép dùng và credentials đọc thích hợp. Không chứa Secret hoặc workload thật. Namespace `repo-split-lab` đã được nền tảng chuẩn bị, không do Application bài học quản lý.

### 9.1. Repository ứng dụng

Repo ví dụ:

```text
demo-app-config/
  environments/
    training/
      configmap.yaml
```

Nội dung `environments/training/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: repo-split-demo
  namespace: repo-split-lab
  labels:
    training.example.com/lab: repository-split
data:
  message: "baseline from application configuration repository"
```

Commit/push vào nhánh `main` của app repo bằng luồng Git lab. Ghi commit baseline. Nếu chỉ đẩy vào một feature branch chưa được Application theo dõi, đừng chờ `main` tự có thay đổi đó.

### 9.2. Project trong repository nền tảng

`clusters/training/projects/demo-team.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: demo-team
  namespace: argocd
spec:
  description: "Separate application desired state from platform governance"
  sourceRepos:
    - https://git.example.com/demo/demo-app-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: repo-split-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
  roles:
    - name: deployer
      groups:
        - org:demo:developers
      policies:
        - p, proj:demo-team:deployer, applications, get, demo-team/*, allow
        - p, proj:demo-team:deployer, applications, sync, demo-team/*, allow
```

Thay URL và group bằng môi trường lab đã chuẩn bị. Group mapping không tạo người dùng; nếu kiểm tra bằng tài khoản platform admin, đừng dùng kết quả đó đại diện cho quyền developer.

Project chỉ cho workload source là app repo, destination namespace riêng và Kind ConfigMap. Repo nền tảng chứa đối tượng project nhưng không vì thế tự phải được thêm vào sourceRepos của **workload project** này; quá trình bootstrap nền tảng là luồng quản lý khác.

### 9.3. Application trong repository nền tảng

`clusters/training/applications/demo-training.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: demo-training
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: demo-team
  source:
    repoURL: https://git.example.com/demo/demo-app-config.git
    targetRevision: main
    path: environments/training
  destination:
    server: https://kubernetes.default.svc
    namespace: repo-split-lab
  syncPolicy: {}
```

Application nằm ngoài path workload. Baseline không bật automated sync để dễ quan sát từng bước. Lab dùng cluster chứa Argo CD làm destination; nếu dùng cluster remote, thay đúng server URL đăng ký và context đích tương ứng.

Ghi hai file trên qua Git repo nền tảng. Bài dùng bootstrap có kiểm soát bằng Kubernetes CLI; không cần tạo thêm root App of Apps hoặc ApplicationSet chỉ để triển khai một đối tượng lab.

### 9.4. Bootstrap đúng hai đối tượng nền tảng

Các lệnh dùng Bash; đặt đường dẫn tuyệt đối tới hai working copy lab thực tế:

```bash
PLATFORM_REPO=/work/platform-config
APP_CONFIG_REPO=/work/demo-app-config
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd
APP=demo-training

kubectl --context "$TARGET_CONTEXT" get namespace repo-split-lab

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f "$PLATFORM_REPO/clusters/training/projects/demo-team.yaml"

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f "$PLATFORM_REPO/clusters/training/applications/demo-training.yaml"
```

Người thực hiện bootstrap phải có quyền phù hợp cho namespace quản lý. Không cấp quyền này cho developer chỉ để họ thay ConfigMap.

Đọc Application và manifest được render:

```bash
argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app manifests "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Kỳ vọng source là app repo, path là `environments/training`, project `demo-team`, destination `repo-split-lab`, và chỉ ConfigMap được render. Một diff có khác biệt có thể trả exit code riêng; đọc output để phân biệt với lỗi repository/render.

### 9.5. Sync baseline

```bash
argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n repo-split-lab \
  get configmap repo-split-demo -o yaml
```

Ghi message baseline, UID ConfigMap và revision được sync. Không bật prune, force hoặc replace; một ConfigMap lab không cần các lựa chọn đó để chứng minh liên kết repository.

Đọc project live ở cluster quản lý để xác nhận cấu hình đã được áp dụng đúng nguồn nền tảng:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get appproject demo-team -o yaml
```

### 9.6. Chỉ thay đổi app repo

Sửa message trong `APP_CONFIG_REPO/environments/training/configmap.yaml`:

```yaml
data:
  message: "updated through the application configuration workflow"
```

Đưa qua commit/review/push của app repo, không sửa Application hoặc project trong platform repo. Refresh/diff Application để thấy đúng revision mới, rồi manual sync.

```bash
argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n repo-split-lab \
  get configmap repo-split-demo -o yaml
```

Kỳ vọng message mới được áp dụng, UID giữ nguyên và policy project không thay đổi. Repo nền tảng không cần commit mới vì Application baseline theo dõi branch `main` của app repo.

Nếu Application được pin SHA, kết quả khác: cần cập nhật ref theo luồng promotion đã chọn. Không sửa file Application bằng tay ngoài nguồn quản lý rồi quên ghi nhận nó trong repo nền tảng.

### 9.7. Kiểm tra ranh giới quyền bằng phiên developer

Nếu có phiên SSO lab đại diện nhóm developer, đọc principal rồi hỏi quyền:

```bash
argocd account get-user-info --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications demo-team/demo-training \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i update applications demo-team/demo-training \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i update projects demo-team \
  --argocd-context "$ARGO_CONTEXT"
```

Theo role tối thiểu, developer sync được nhưng không có update Application/project từ role này. Global/default policy hoặc nhóm khác có thể cấp thêm quyền, nên phải đọc quyền hiệu lực. Đồng thời kiểm tra tại Git provider rằng developer không có quyền merge/bypass policy nền tảng ngoài thiết kế.

Không có phiên developer thì ghi giới hạn kiểm chứng, không dùng admin rồi suy rằng mọi vai trò đã đúng. Các phép can-i kiểm tra quyết định quyền, chưa chứng minh mọi điều kiện sync thực tế đều hợp lệ.

### 9.8. Ca thiết kế âm

Không cần apply các manifest sai sau vào cluster thật. Nêu lớp phải chặn trong môi hình:

| Thay đổi ngoài thiết kế | Lớp cần ngăn/chỉ cho qua review phù hợp |
|---|---|
| App repo thêm AppProject để mở quyền cho chính nó | Resource policy/destination và quyền quản trị bootstrap |
| Developer đổi `spec.project` sang project rộng | Quyền sửa Application và nguồn platform repo |
| CI app dùng token để sửa global RBAC | Phạm vi credentials Git và quyền API/nguồn quản lý |
| AppSet lấy project tùy ý từ file đội tự sửa | Kiểm soát template và nguồn generator |
| Thay một remote base theo branch làm mọi app đổi cùng lúc | Chính sách version/dependency và review render output |

Sửa tên thư mục không đủ xử lý những đường tác động này; cần chính sách và credentials thực thi ranh giới.

### 9.9. Kết thúc lab

Có thể giữ cấu hình để học tiếp. Nếu dọn, xác nhận Application chỉ quản lý ConfigMap của bài rồi chọn xóa có cascade theo quy trình lab. Sau đó xử lý manifest Application/project trong repo nền tảng và app path theo quyền sở hữu đã định.

Không chỉ xóa file Application khỏi platform repo rồi kết luận ConfigMap đã mất; kết quả còn tùy cơ chế bootstrap/prune/finalizer. Không xóa namespace do quy trình khác chuẩn bị để rút ngắn bước dọn.

Báo cáo gồm hai repository/ref/path, commit baseline và thay đổi app, nguồn bootstrap, destination, UID/message trước/sau và quyền kiểm chứng của developer.

## 10. Promotion và thay đổi liên repository

Hai repository không có một giao dịch Git chung tự động. Có thể tồn tại trạng thái platform đã đổi nhưng app chưa đổi, hoặc app đã có commit mới nhưng ref pin chưa được cập nhật.

Một luồng promotion có thể là:

```text
Build và kiểm chứng artifact
    -> PR app-config cập nhật version/digest cho development
    -> kiểm tra môi trường
    -> PR promotion production hoặc cập nhật revision pin
    -> đối soát và kiểm tra phục vụ
```

Khi platform dependency thay đổi, cần thêm điều kiện tương thích:

```text
Chuẩn bị controller/API/policy nền tảng tương thích
    -> xác nhận readiness
    -> cho app sử dụng khả năng mới
    -> loại bỏ phần cũ khi không còn consumer
```

Không coi sync wave trong một Application là giao dịch phối hợp mọi Application và mọi repository. Khi CRD/controller và custom resource nằm ở các vòng đời khác nhau, cần kiểm tra API và readiness thực tế trước thao tác phụ thuộc.

Để tránh nút nghẽn, có thể giữ thay đổi app thường lệ trong app-config repo và chỉ yêu cầu platform review khi thay đổi ranh giới/dependency nền tảng. Nếu production cần platform-controlled revision pin, hãy chuẩn hóa automation promotion thay vì để người vận hành sửa SHA thủ công thiếu dấu vết.

## 11. Rollback theo đúng nguồn đã thay đổi

| Loại thay đổi | Nguồn cần xem trước |
|---|---|
| Chỉ đổi message/image/values app | App-config commit và revision Application đang theo dõi |
| Đổi source/path/project/destination | Manifest Application hoặc catalog trong platform repo |
| Đổi AppProject/RBAC | Nguồn governance nền tảng và các Application chịu tác động |
| Đổi chart/base dùng chung | Dependency/version và các consumer liên quan |
| Thay đổi dữ liệu ứng dụng | Cơ chế khôi phục dữ liệu, không chỉ revert YAML |

Với lab ConfigMap, có thể tạo commit mới revert thay đổi app đã xác định, rồi sync theo luồng bình thường. Nếu Application vẫn pin commit khác, chỉ revert nhánh app repo chưa làm desired revision thay đổi.

Không rollback mọi repo về “cùng thời điểm” mà chưa kiểm tra tương thích. Một platform rollback có thể ảnh hưởng nhiều Application; một app rollback có thể không tương thích API/controller vừa bị hạ. Ghi rõ trạng thái nào cần khôi phục và bằng chứng mong đợi.

Giữ hai loại dấu vết:

- Dấu vết quyết định: PR/review/ref/version đã chọn.
- Dấu vết thực thi: revision sync, operation result, tài nguyên live và kiểm tra phục vụ.

Git cho biết ý định đã được ghi, không tự chứng minh cluster đã đạt trạng thái đó.

## 12. Khi nào nên dùng monorepo hoặc tách thêm?

| Lựa chọn | Có cơ sở khi | Điều phải giải quyết |
|---|---|---|
| Một repo với phân vùng rõ | Cùng miền tin cậy, kiểm soát review/path và CI thực thi được | Không coi thư mục là quyền truy cập mặc định |
| Platform repo riêng, app-config monorepo | Nhiều app chia cùng luồng quản lý nhưng governance cần tách | Ownership từng app/môi trường, tác động CI/render và phạm vi bot |
| Platform repo riêng, nhiều app repos | Đội/vòng đời/quyền ghi cần độc lập hơn | Chuẩn hóa promotion, dependency và inventory |
| Tách production config riêng | Cần quyền merge/credentials/lịch phát hành riêng | Tránh lệch cấu hình và xác định nguồn sự thật mỗi môi trường |

Không có cấu trúc thư mục nào thay thế việc hiểu ranh giới tin cậy. Nhiều repository có thể tăng phối hợp và trùng lặp; quá ít repository có thể gom quyền và lịch sử ngoài mong muốn. Chọn theo quyền cần thực thi, vòng đời thay đổi và khả năng vận hành.

## 13. Tự kiểm tra hiểu biết

**1. Tạo hai thư mục platform và apps có tự tách quyền ghi không?**

Không. Cần quyền repository/path, review/rules và credentials automation thực thi cách chia đó.

**2. Vì sao Application thường thuộc repo nền tảng trong mô hình này?**

Vì nó chọn project, nguồn, destination, revision và sync policy — những field có thể thay đổi phạm vi quản lý. Đây là một lựa chọn quản trị, không phải yêu cầu mọi tổ chức phải dùng cùng cây thư mục.

**3. App repo có commit mới nhưng Application pin SHA cũ. Có phải Argo CD không phát hiện Git không?**

Không nhất thiết. Desired revision vẫn là SHA đã chọn; cần bước promotion/update ref theo thiết kế.

**4. Hai repo riêng nhưng dùng một CI token ghi mọi nơi đã tạo ranh giới credentials tốt chưa?**

Chưa đủ. Phạm vi token có thể cho phép pipeline app sửa cấu hình nền tảng; cần phân quyền đúng mục đích.

**5. Multiple sources có biến chart nguồn platform và values nguồn app thành hai vùng quyền độc lập không?**

Không. Chúng được kết hợp trong một Application; phải đánh giá quyền thay đổi và output toàn bộ.

**6. Chỉ revert Git app có phục hồi mọi thay đổi dữ liệu hoặc platform policy không?**

Không. Cần xử lý đúng nguồn và trạng thái đã thay đổi, cùng cơ chế phục hồi dữ liệu khi liên quan.

Một cách tách repo hiệu quả làm rõ ai được thay workload, ai được thay cơ chế phân phối, và mỗi thay đổi đi qua nguồn quản lý nào. Khi quyền Git, quyền Argo CD, credentials và quy trình promotion cùng khớp mô hình đó, việc phân tách mới giúp giảm nhầm lẫn và giữ phạm vi thay đổi có thể kiểm chứng.