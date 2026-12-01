# Kiểm soát nhánh, quyền ghi và quy trình pull request khi được hỗ trợ

Một image mới xuất hiện trong registry chưa nên trở thành một thay đổi production chỉ vì bot có thể đẩy Git. Cần xác định bot được đề xuất vào nhánh nào, ai chấp nhận đề xuất, credential nào cho phép ghi và Application thực sự đọc nguồn nào sau merge.

Bài này thiết kế luồng cập nhật image qua Git với Argo CD Image Updater. Ta phân biệt push trực tiếp, push sang nhánh riêng và tạo pull request/merge request; dùng PR native khi controller, CRD và SCM hỗ trợ, đồng thời có phương án CI bên ngoài khi chưa hỗ trợ. Mục tiêu là giữ một đường đi kiểm chứng được từ artifact tới thay đổi Git được duyệt rồi tới workload.

## 1. Phân biệt chọn image, ghi Git và chấp nhận phát hành

```mermaid
flowchart LR
    R[Registry có artifact mới] --> U[Updater chọn ứng viên theo policy]
    U --> H[Commit vào nhánh đề xuất]
    H --> P[PR và kiểm tra trên thay đổi cụ thể]
    P --> M[Người hoặc quy trình được phép merge]
    M --> B[Nhánh Application đang theo dõi]
    B --> A[Argo CD so sánh và sync theo policy]
    A --> K[Workload và kiểm tra runtime]
```

Mỗi mũi tên có thể thất bại riêng. “Đã chọn image”, “đã push”, “đã mở PR”, “đã merge” và “đã triển khai” là năm kết quả khác nhau. Khi báo trạng thái, gắn kết quả với repository, branch, commit và image cụ thể.

| Cách ghi | Đối tượng thay đổi | Khi nào Application có thể thấy image mới? | Có PR tự động không? |
| --- | --- | --- | --- |
| `argocd` write-back | Source parameters trên Application | Sau khi đối tượng đổi và render lại | Không do cách ghi này tạo ra |
| Git push vào nhánh đang theo dõi | File trong Git | Sau push và refresh/reconcile | Không mặc nhiên |
| Git push sang nhánh khác | File trên nhánh đề xuất | Sau khi thay đổi vào nguồn mà Application theo dõi | Chưa chắc; tạo nhánh không đồng nghĩa tạo PR |
| Git write-back với PR mode được hỗ trợ | Nhánh đề xuất và PR/MR | Khi merge vào nhánh được Application theo dõi | Có theo cấu hình provider |

Với Application được quản lý trong Git, source override trực tiếp có thể bị nguồn sở hữu Application ghi đè. Chọn write-back nhất quán với ownership, không dùng bot ghi Application để lách quy trình PR đang áp dụng cho manifest.

## 2. Kiểm tra khả năng trước khi chọn cấu hình

Argo CD và Image Updater có phiên bản, controller và API riêng. Tài liệu stable hiện mô tả ImageUpdater CRD dòng v1.x và có phần Git Pull Request; không suy rằng mọi controller v1.x hoặc hệ thống annotation cũ đều hỗ trợ các trường mới. Xem [Image Updater Overview](https://argocd-image-updater.readthedocs.io/en/stable/).

Trước lab, xác nhận thông tin cài đặt nền tảng và đối chiếu schema đang có:

```powershell
argocd version --client
argocd-image-updater version
kubectl --context gitops-lab get crd imageupdaters.argocd-image-updater.argoproj.io
kubectl --context gitops-lab explain imageupdaters.spec.writeBackConfig.gitConfig --api-version=argocd-image-updater.argoproj.io/v1alpha1
kubectl --context gitops-lab explain imageupdaters.spec.writeBackConfig.gitConfig.pullRequest --api-version=argocd-image-updater.argoproj.io/v1alpha1
```

Binary local không chứng minh controller chạy cùng bản. Ghi nhận image/version controller, CRD được cài và SCM thực tế. Kiểm tra release documentation của đúng bản, không lấy sự hiện diện của `v1alpha1` làm bằng chứng mọi field đều có.

Chọn một trong ba đường đi:

| Tình trạng đã xác nhận | Đường đi |
| --- | --- |
| Controller/CRD có PR native và SCM được hỗ trợ | Cấu hình `gitConfig.pullRequest` theo đúng provider |
| Có Git write-back ra nhánh riêng nhưng chưa có PR native | Bot tạo nhánh; CI/SCM automation tạo PR, cùng policy merge |
| Chỉ có khả năng cập nhật Application hoặc chưa xác định được write-back | Dùng một quy trình Git/PR riêng đã kiểm tra, hoặc dừng phần tự động ghi cho tới khi đủ khả năng |

Đừng bỏ trường `pullRequest` để “chạy được” rồi giữ nguyên credential có quyền push vào nhánh triển khai. Nếu field bị loại hoặc controller cũ không hiểu nó, hành vi có thể khác ý định. Bảo vệ nhánh ở SCM phải là hàng rào thực thi ngay cả khi cấu hình bot sai.

## 3. Bốn khái niệm về nhánh cần ghi rõ

Giả sử Application lấy manifest từ `main` của config repository:

| Khái niệm | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| Nhánh Application theo dõi | `main` | Nguồn Git dùng để tính desired state |
| Nhánh base cho đề xuất | `main` | Điểm bắt đầu và đích merge của PR |
| Nhánh head chứa cập nhật | Nhánh bot tạo | Chứa commit chưa được chấp nhận |
| Commit đã được chấp nhận | Commit trên main sau merge | Đầu vào cần đối chiếu khi kiểm chứng triển khai |

Tên nhánh không phải ranh giới quyền nếu token vẫn được push/bypass ở mọi nơi. Cũng không nên đổi `Application.spec.source.targetRevision` sang nhánh bot chỉ để thấy image thay đổi trước review: điều đó đưa đề xuất chưa merge vào nguồn triển khai.

### 3.1. Push trực tiếp và push nhánh riêng

Ví dụ chỉ minh họa cấu hình Git write-back trực tiếp:

```yaml
writeBackConfig:
  method: git:secret:image-update-git
  gitConfig:
    branch: main
    writeBackTarget: kustomization
```

Không có `pullRequest` trong cấu hình này. Nếu được quyền, updater có thể ghi vào main. Chỉ sử dụng cho môi trường đã chủ động chấp nhận kiểu tự động cập nhật đó.

Với Git write-back hỗ trợ tách nhánh, dạng sau có nghĩa lấy base main rồi ghi nhánh khác:

```yaml
writeBackConfig:
  method: git:secret:image-update-git
  gitConfig:
    branch: 'main:image-update-{{.SHA256}}'
    writeBackTarget: kustomization
```

Đây là tạo/push nhánh, chưa có bước gọi API mở PR. Một automation bên ngoài phải đảm nhận bước tiếp theo. Cần xác nhận cú pháp template của bản đang dùng; không nhét tên tag/image chưa kiểm soát vào tên nhánh theo cách gây lỗi ref hoặc xung đột.

### 3.2. PR native dùng base branch, không dùng base:head

Khi PR native được hỗ trợ, cấu hình `branch` chỉ chứa base, ví dụ `main`. Controller tự sinh head. Không kết hợp `branch: main:some-head` với `pullRequest`; tài liệu hiện hành nêu đây là cấu hình không hợp lệ. Xem [Branch configuration cho PR](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/#branch-configuration).

Đừng tự đặt `pullRequest: true` hoặc `method: pull-request`: đó không phải cấu trúc của ví dụ CRD trong bài. PR mode là cấu hình bổ sung cho Git write-back.

### 3.3. Pin SHA không tự theo commit mới

Nếu Application pin một SHA/tag, bot push vào main không tự làm Application chuyển sang SHA mới. Với mô hình pin revision, cần PR cập nhật đúng pin ở nguồn sở hữu Application/ApplicationSet, rồi kiểm chứng cả nguồn đó.

Ứng dụng dùng nhiều source có thể đọc chart từ registry và values từ Git. Repository được ghi, branch và file values phải tương ứng source thực sự được render. Đừng đẩy vào chart repository chỉ vì nó là `repoURL` đầu tiên, hoặc xem một SHA là đủ cho toàn bộ vector nguồn.

## 4. Quyền ghi: tách danh tính và cơ chế thực thi

Một bot có quyền mở PR vẫn cần có nơi ghi commit. Trên GitHub, quyền Contents write để push không tự tạo ra mô hình “chỉ đề xuất”; chính branch protection/ruleset và quyền bypass mới quyết định bot có thể đưa thay đổi vào main bằng cách nào.

| Danh tính/chức năng | Quyền cần theo thiết kế | Phạm vi nên cấp |
| --- | --- | --- |
| Argo CD đọc config | Đọc repository/ref cần triển khai | Config repo được phép; không cần quyền push để render |
| Updater đọc registry | Liệt kê/đọc tag, manifest theo strategy | Image repository đã chọn |
| Bot ghi đề xuất | Tạo/push head trong config repository | Repository cụ thể, nhánh được policy cho phép |
| Bot mở PR | Gọi API đọc/tạo PR trên SCM | Cùng repository/provider; credential tương thích API |
| Người/quy trình merge | Chấp nhận thay đổi đã qua checks/review | Theo branch policy và phân công vận hành |
| Argo CD sync workload | Quyền Kubernetes/Argo CD cho app | Cluster/namespace/kind theo thiết kế |

Với GitHub fine-grained token/App, API tạo PR cần Pull requests write; push Git và API merge có những yêu cầu quyền riêng. Không diễn giải token có Contents write là “không có quyền merge”. Cần kiểm tra branch rules có áp dụng cho bot/App đó và bot không nằm trong danh sách bypass. Xem [GitHub Pull requests API](https://docs.github.com/en/rest/pulls/pulls#create-a-pull-request).

Các quyết định thực tế cho lab:

1. Dùng một repository lab riêng, bot chỉ được cài/cấp quyền cho repository ấy.
2. Main yêu cầu PR, checks và review; không cho bot push trực tiếp/bypass, force push hoặc xóa nhánh triển khai.
3. Bot được tạo nhánh head trong repo; các quy tắc prefix head không vô tình chặn mọi nhánh nó sinh.
4. Việc sửa branch rules, workflow kiểm tra, ImageUpdater policy và credential do chủ sở hữu nền tảng kiểm soát.
5. Không cấp admin repository/organization hay cluster-admin chỉ để giải quyết một lỗi tạo PR.

Đây là thiết kế quyền của lab, không phải khẳng định mọi SCM cấp được ACL theo từng file. Nếu SCM/token chỉ giới hạn tới repository, đường dẫn trong CR là cấu hình hành vi, chưa phải ACL bảo vệ các file còn lại. Khi cần ranh giới chặt giữa nhóm/môi trường, dùng repository hoặc cơ chế policy phù hợp.

## 5. Credential và kết nối cho hai kênh khác nhau

### 5.1. Git transport và SCM API

Push Git thành công chưa chứng minh bot có thể mở PR. SSH key dùng được với Git không cung cấp bearer token cho API tạo PR native. Với ví dụ GitHub trong bài, dùng HTTPS và PAT hoặc GitHub App được hỗ trợ; không chép một SSH secret vào PR mode rồi kỳ vọng controller tự đổi thành token.

Secret tham chiếu bằng `git:secret:<name>` phải nằm cùng namespace với ImageUpdater CR theo API hiện hành và ServiceAccount của controller phải đọc được nó. Ví dụ CR sẽ dùng `git:secret:image-pr-writer` trong namespace `argocd`. Cấp secret từ cơ chế quản lý bí mật của nền tảng, không commit token vào config repository.

Thông tin hợp đồng của secret để người quản trị chuẩn bị:

| Cách xác thực được chọn | Các khóa theo tài liệu của công cụ | Điều cần kiểm chứng |
| --- | --- | --- |
| HTTPS user + PAT | `username`, `password`; đặt `insecure` thành chuỗi `"false"` | Token thật nằm trong password, đúng repo/scope, hết hạn/rotation được quản lý |
| GitHub App | `githubAppID`, `githubAppInstallationID`, `githubAppPrivateKey`; cấu hình TLS phù hợp | App được install đúng repo và có quyền cần thiết |
| SSH cho Git-only fallback | `sshPrivateKey`; đặt `insecure` thành chuỗi `"false"` | Host key được tin cậy; API mở PR do danh tính khác đảm nhận |

Không đưa token/private key vào lệnh `--from-literal` trong terminal có lịch sử/log chia sẻ. Không in `kubectl get secret -o yaml`, decoded secret hoặc toàn bộ environment để kiểm tra xác thực.

### 5.2. Kiểm chứng trust thay vì tắt xác minh

Đối với cấu hình secret-based, đặt xác minh TLS/SSH rõ ràng theo phiên bản và chuẩn bị CA/known hosts. Không giả định credential reader của Argo CD tự mang toàn bộ trust/config sang controller khác.

SCM API và Git transport có thể dùng host khác nhau, đặc biệt với enterprise. Kiểm tra repository URL, API host, proxy, CA và route từ Pod controller. Một lỗi API certificate sau khi push thành công không được giải quyết bằng mở rộng token.

Tài liệu hiện phân biệt đường dẫn trust cho SCM API và Git transport, cùng các default khác nhau giữa kiểu credential; đối chiếu [Git credentials và TLS](https://argocd-image-updater.readthedocs.io/en/stable/basics/update-methods/#specifying-git-credentials) của bản đang chạy. Nếu controller không đáp ứng được chính sách xác minh server của hệ thống, dùng luồng khác đã được kiểm tra thay vì tắt xác minh để tiếp tục.

### 5.3. Secret reference cũng là quyền sử dụng danh tính

Người sửa CR để chọn một secret có thể khiến controller thực hiện hành động bằng danh tính ấy nếu RBAC và cơ chế của controller cho phép. Vì vậy, quản lý quyền sửa ImageUpdater CR và secret reference cùng với credential, không chỉ giấu giá trị token.

AppProject giới hạn nguồn/đích/kind cho Application không thay thế SCM permissions, quyền đọc Secret của ServiceAccount hay policy ai được sửa CR. Chọn Git write-back cũng không tự thu hồi những quyền Kubernetes rộng mà controller đang có từ cài đặt trước.

## 6. Chính sách PR được thực thi ở SCM

Một PR tồn tại có thể vẫn được bot/nhân sự merge quá sớm nếu branch policy không yêu cầu kiểm tra. Đặt các điều kiện trên main trước khi bật updater:

| Điều kiện | Mục đích trong lab |
| --- | --- |
| Bắt buộc PR và review độc lập | Tách người đề xuất với người chấp nhận |
| Required checks có tên rõ ràng | Chặn merge khi render/policy/artifact validation thất bại |
| Review lại khi head thay đổi theo policy | Tránh approval cũ áp vào nội dung mới chưa xem |
| Không bypass cho bot | Ngăn token của bot đưa thay đổi thẳng vào main |
| Chặn force push/xóa main | Giữ lịch sử/nguồn triển khai theo quy trình |
| Kiểm tra branch mới nhất hoặc merge queue nếu dùng | Đánh giá kết quả kết hợp với base đang thay đổi |

Các tính năng và phạm vi áp dụng phụ thuộc SCM/plan/ruleset. Trên GitHub, branch protection có tùy chọn áp dụng hạn chế cho cả actor có quyền quản trị/bypass; phải kiểm tra cấu hình hiệu lực, không chỉ tên rule. Xem [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Ví dụ CODEOWNERS của repository lab, thay tổ chức/team bằng chủ sở hữu thật:

```text
/apps/promo-web/lab/ @example-org/app-release-reviewers
/control/ @example-org/platform-reviewers
/.github/ @example-org/platform-reviewers
```

CODEOWNERS gán trách nhiệm review; muốn dùng approval làm điều kiện merge còn phải bật yêu cầu tương ứng. Bảo vệ cả CODEOWNERS và workflow kiểm tra, nếu không một thay đổi có thể sửa chính người duyệt/checks của nó. Xem [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

CI của PR tối thiểu nên xác nhận tập file được thay đổi, render đúng công cụ/phiên bản, image chuyển đúng artifact được phép và không mở rộng resource/destination/quyền. Validation của manifest không cần token push hoặc kubeconfig production. Đừng checkout/chạy script từ head chưa tin cậy trong job có write token. Xem [GitHub Actions secure use](https://docs.github.com/en/actions/reference/security/secure-use).

## 7. Lab: Application chỉ đọc main, updater chỉ đề xuất

### 7.1. Điều kiện và phạm vi

Ví dụ dùng GitHub để minh họa cấu trúc PR native. Thay toàn bộ tổ chức/repo/registry bằng tài nguyên lab thật trước khi chạy. Không dùng repository production để thử quyền.

| Thành phần | Giá trị minh họa |
| --- | --- |
| Config repository | `https://github.com/example-org/image-pr-lab.git` |
| Base/nhánh Application theo dõi | `main` |
| Image repository | `registry.example.com/lab/promo-web` |
| Application và project | `image-pr-lab` |
| Namespace control | `argocd` |
| Namespace workload | `image-pr-workload` |
| Kubernetes / Argo CD CLI context | `gitops-lab` / `lab-control` |
| Secret writer được nền tảng cấp | `image-pr-writer` trong namespace argocd |

Cần có sẵn Argo CD, Image Updater controller/CRD hỗ trợ cấu hình sẽ dùng, source reader, registry access và writer theo policy ở trên. Bài không cài lại controller/CRD hay sửa quyền dùng chung.

Fixture registry chứa đúng hai bản stable 1.8.1 và 1.8.2 của image HTTP lab, chạy cổng 8080 và `GET /` thành công. Các tag stable không bị gán lại, có platform phù hợp node. Giữ fixture ổn định trong lúc thử để không có ứng viên khác xuất hiện giữa các bước.

Cây repository:

```text
image-pr-lab/
├── apps/promo-web/lab/
│   ├── kustomization.yaml
│   ├── deployment.yaml
│   └── service.yaml
└── control/
    ├── project.yaml
    ├── application.yaml
    └── image-updater.yaml
```

Workload Application chỉ đọc `apps/promo-web/lab`. Control files được quản trị riêng; project workload không được triển khai các tài nguyên điều khiển này.

### 7.2. Workload đường cơ sở 1.8.1

`apps/promo-web/lab/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
images:
  - name: registry.example.com/lab/promo-web
    newTag: 1.8.1
```

`apps/promo-web/lab/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: promo-web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: promo-web
  template:
    metadata:
      labels:
        app: promo-web
    spec:
      automountServiceAccountToken: false
      containers:
        - name: web
          image: registry.example.com/lab/promo-web:1.8.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
```

`apps/promo-web/lab/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: promo-web
spec:
  selector:
    app: promo-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Render trong workspace repository lab:

```powershell
kubectl kustomize apps/promo-web/lab
```

Output phải đúng hai resource, không có placeholder và image 1.8.1. Nếu image cần pull secret hoặc probe/resource khác, chuẩn bị đường cơ sở đã hoạt động trước khi thử updater; quyền registry của updater không cấp quyền pull cho Pod.

### 7.3. Project và Application manual sync

`control/project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: image-pr-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://github.com/example-org/image-pr-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: image-pr-workload
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
```

`control/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: image-pr-lab
  namespace: argocd
  labels:
    learning.example.com/image-workflow: reviewed-lab
spec:
  project: image-pr-lab
  source:
    repoURL: https://github.com/example-org/image-pr-lab.git
    targetRevision: main
    path: apps/promo-web/lab
  destination:
    server: https://kubernetes.default.svc
    namespace: image-pr-workload
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

Thay Git URL ở cả hai file. Cluster đích ở đây là cluster chứa Argo CD lab. Project giới hạn nguồn/đích/kind của workload, theo mô hình [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/). Không có automated sync trong bài để quan sát riêng bước merge và bước triển khai.

Commit/push cấu hình nền vào main theo quy trình lab, xác nhận tên/context/namespace chưa thuộc app khác rồi seed:

```powershell
kubectl --context gitops-lab get namespaces
kubectl --context gitops-lab create namespace image-pr-workload
kubectl --context gitops-lab -n argocd apply -f control/project.yaml
kubectl --context gitops-lab -n argocd apply -f control/application.yaml
argocd app get image-pr-lab --refresh --argocd-context lab-control
argocd app manifests image-pr-lab --argocd-context lab-control
argocd app diff image-pr-lab --argocd-context lab-control
```

Nếu namespace đã tồn tại, kiểm tra ownership thay vì xóa để tạo lại. Khi diff/inventory đúng, sync baseline:

```powershell
argocd app sync image-pr-lab --argocd-context lab-control
argocd app wait image-pr-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-workload rollout status deployment/promo-web --timeout=240s
```

Xác nhận desired/live image 1.8.1 và ứng dụng hoạt động. Chưa tạo ImageUpdater CR cho tới khi main được bảo vệ và writer đã được kiểm chứng theo phạm vi repository/nhánh dự kiến.

## 8. Cấu hình PR native khi đã xác nhận hỗ trợ

`control/image-updater.yaml` cho cùng repository GitHub:

```yaml
apiVersion: argocd-image-updater.argoproj.io/v1alpha1
kind: ImageUpdater
metadata:
  name: reviewed-image-lab
  namespace: argocd
spec:
  writeBackConfig:
    method: git:secret:image-pr-writer
    gitConfig:
      repository: https://github.com/example-org/image-pr-lab.git
      branch: main
      writeBackTarget: kustomization:/apps/promo-web/lab
      pullRequest:
        github: {}
  applicationRefs:
    - namePattern: image-pr-lab
      labelSelectors:
        matchLabels:
          learning.example.com/image-workflow: reviewed-lab
      useAnnotations: false
      images:
        - alias: web
          imageName: registry.example.com/lab/promo-web:1.8.x
          commonUpdateSettings:
            updateStrategy: semver
            forceUpdate: false
            allowTags: 'regexp:^1[.]8[.][0-9]+$'
          manifestTargets:
            kustomize:
              name: registry.example.com/lab/promo-web
```

Điều chỉnh repository/image thật và kiểm tra các điểm sau trước apply:

- CR nằm trong namespace của Application; `metadata.namespace: argocd` không phải namespace workload. Không thêm `spec.namespace`.
- `namePattern` chính xác kết hợp label chỉ nhằm chọn một Application lab. Không để CR khác/bot khác cùng quản lý image đó.
- `useAnnotations: false` giữ cấu hình trong CR; không bật chế độ annotation rồi cho rằng writeBackConfig/images ở đây vẫn điều khiển như trước.
- `branch: main` là base của PR. Head do controller tạo; Application vẫn đọc main.
- `writeBackTarget` trỏ thư mục Kustomization ở root repository, không phải tên file. PR mong đợi đổi `newTag` trong đúng file ấy.
- `manifestTargets.kustomize.name` ánh xạ tên image gốc; alias web không tự ánh xạ mọi container tên web.

Cấu trúc GitConfig/PullRequest hiện hành yêu cầu đúng một provider trong block pullRequest. Ví dụ chỉ có github; không khai báo cả github và gitlab để “tự nhận diện”. Đối chiếu [API types của Image Updater](https://github.com/argoproj-labs/argocd-image-updater/blob/master/api/v1alpha1/imageupdater_types.go) và schema của bản cài đặt; mã master là tham chiếu hiện hành, không thay thế API đã cài.

Tập tag/strategy là giới hạn ứng viên; trong fixture ổn định, 1.8.2 là patch cao nhất được phép. Nó không chứng minh artifact đã được kiểm thử hoặc người review đồng ý phát hành. Xem [Image configuration](https://argocd-image-updater.readthedocs.io/en/stable/configuration/images/).

Kiểm tra schema bằng server dry-run trước, trong context lab:

```powershell
kubectl --context gitops-lab -n argocd apply --dry-run=server --validate=strict -f control/image-updater.yaml
```

Dry-run thành công chỉ xác nhận request qua schema/admission tương ứng; chưa chứng minh Git credentials, SCM API, branch policy hay write-back hoạt động. Nếu bản công cụ không hỗ trợ option/field, dừng đường PR native và dùng phương án phù hợp ở phần 11.

Review/commit control config theo nguồn sở hữu của lab rồi apply:

```powershell
kubectl --context gitops-lab -n argocd apply -f control/image-updater.yaml
$iu = kubectl --context gitops-lab -n argocd get imageupdaters.argocd-image-updater.argoproj.io reviewed-image-lab -o json | ConvertFrom-Json
$iu.spec.writeBackConfig
$iu.status.conditions
$iu.status.recentUpdates
```

Đọc live CR để xác nhận pullRequest/provider/base/target còn đúng sau admission/defaulting. Theo dõi generation, observedGeneration và thời điểm kiểm tra theo schema đang dùng. Status/log updater hỗ trợ tìm lỗi chọn/ghi, không thay thế việc đọc PR và nguồn Argo CD.

Tài liệu hiện mô tả PR mode sinh head từ target/update set và tránh mở lặp khi đã có PR cùng head/base đang mở. Đây không phải khóa toàn bộ repository, không có nghĩa chỉ có một PR cho mọi image update, và không tự giải quyết xung đột với một bot khác.

## 9. Kiểm chứng trước merge: đề xuất chưa phải desired state

### 9.1. Đọc PR và commit head thực tế

Dùng tài khoản đọc SCM độc lập hoặc giao diện SCM; ví dụ GitHub CLI đã đăng nhập phù hợp:

```powershell
gh pr list --repo example-org/image-pr-lab --base main --state open --json number,url,headRefName,headRefOid,baseRefName,title
```

Chọn đúng PR do cập nhật lab tạo và ghi số PR/URL. Ví dụ dưới dùng 123; thay bằng số thực tế:

```powershell
$prNumber = 123
gh pr view $prNumber --repo example-org/image-pr-lab --json number,url,headRefName,headRefOid,baseRefName,state,isDraft,reviewDecision,statusCheckRollup,files
gh pr diff $prNumber --repo example-org/image-pr-lab
```

Các lệnh dùng snapshot hiện tại. Khi head thay đổi phải đọc lại commit/checks/diff; review một snapshot cũ không chứng minh snapshot mới đã qua cùng điều kiện. Xem [gh pr view](https://cli.github.com/manual/gh_pr_view) và [gh pr diff](https://cli.github.com/manual/gh_pr_diff).

PR hợp lệ của fixture phải có:

| Bằng chứng | Kỳ vọng |
| --- | --- |
| Repository/base | Chính config repo lab và main |
| Head | Nhánh đề xuất của workflow đã xác định, ghi lại SHA |
| Diff | Chỉ image/version cần thay trong Kustomization lab; không sửa destination, RBAC, secret, control workflow |
| Artifact | 1.8.2 tương ứng nội dung/build được phép, đúng platform |
| Checks | Render/policy/artifact checks chạy trên nội dung PR hiệu lực |
| Review | Chủ sở hữu được yêu cầu theo branch policy, không chỉ bot tự gắn label |

Nếu dùng write-back mặc định thay vì kustomization, file có thể là `.argocd-source-<app>.yaml` trong source path; CI phải hiểu định dạng đó. Argo CD có cơ chế đọc source overrides trong Git, được mô tả tại [Store Overrides In Git](https://argo-cd.readthedocs.io/en/stable/user-guide/parameters/#store-overrides-in-git). Không dùng tiêu chí “Git có commit” mà bỏ qua việc file đó có thực sự ảnh hưởng render hay không.

### 9.2. Đọc Application trong khi PR còn mở

```powershell
$app = argocd app get image-pr-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.spec.source
$app.status.sync
argocd app manifests image-pr-lab --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-workload get deployment promo-web -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
```

Kỳ vọng Application vẫn theo main, desired/live vẫn là 1.8.1 khi main chưa có cập nhật. App có thể đang Synced/Healthy ở phiên bản cũ: đó là hành vi đúng, chưa phải bằng chứng đã triển khai PR.

Nếu trước merge đã thấy image 1.8.2, tìm nguyên nhân: Application theo head, có source override trực tiếp, một writer khác đã đổi main, hay công cụ đang dùng sai context. Không merge cho “đồng bộ lịch sử” khi chưa hiểu nguồn thay đổi ngoài đường đi đã thiết kế.

### 9.3. Merge là hành động chấp nhận riêng

Chỉ người/quy trình được policy cho phép merge khi checks/review đạt. Lab không cấu hình bot tự approve/auto-merge; kiểm tra cả SCM automation khác để tránh một label hoặc integration vô tình bật hành vi ấy.

Nếu cần auto-merge trong thiết kế thật, quyết định các điều kiện artifact/môi trường/checks/review rõ ràng và thực thi chúng ở SCM. Việc thêm chữ “approved” vào title hoặc label không tạo ra ranh giới quyền.

PR bị đóng không merge chỉ từ chối đề xuất hiện tại. Nếu image vẫn là ứng viên và updater vẫn hoạt động, không nên coi đóng PR là blacklist image hoặc pause lâu dài. Cập nhật policy/freeze theo nguồn sở hữu khi cần ngăn đề xuất tiếp.

## 10. Sau merge: xác nhận commit được đọc và image được triển khai

### 10.1. Ghi nhận nguồn được chấp nhận

```powershell
gh pr view $prNumber --repo example-org/image-pr-lab --json number,state,mergedAt,mergeCommit,headRefOid,baseRefName,url
```

Commit head trước merge có thể khác commit trên main sau squash/rebase/merge. Không dùng một SHA head của PR để khẳng định Argo CD phải báo chính SHA ấy.

Trong workspace config repo lab đã xác nhận remote origin đúng, lấy main hiện tại:

```powershell
git remote get-url origin
$mainRef = git ls-remote --exit-code origin refs/heads/main
if ($LASTEXITCODE -ne 0) { throw 'Cannot resolve accepted main revision' }
$acceptedMain = ($mainRef -split '\s+')[0]
$acceptedMain
```

Đối chiếu main này có chứa thay đổi đã merge và không có thay đổi khác ngoài phạm vi quan sát. Đối với lab, giữ main/fixture ổn định trong cửa sổ kiểm chứng. Nếu main đã đi tiếp, phải kiểm tra desired state của tip mới và quan hệ commit; không tuyên bố PR cũ là trạng thái triển khai hiện tại chỉ vì nó từng được merge.

Theo dõi branch khác pin SHA/tag; xem [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/). Với source nhiều repository, cần bộ revision tương ứng thay vì một acceptedMain duy nhất.

### 10.2. Refresh và đọc manifest/diff trước sync

```powershell
$app = argocd app get image-pr-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.status.sync.revision
$app.status.sync.status
argocd app manifests image-pr-lab --argocd-context lab-control
argocd app diff image-pr-lab --argocd-context lab-control
```

Chờ Argo CD đã so sánh revision được chấp nhận; kiểm tra source repo/path/targetRevision/destination vẫn đúng, render image 1.8.2 và diff chỉ có thay đổi dự kiến. App ở manual sync có thể OutOfSync sau merge trong khi workload còn 1.8.1. Đó là bước riêng với PR merge.

Không giải quyết nguồn chưa cập nhật bằng `app sync --revision <PR-head>`: cách đó có thể bỏ qua nhánh được chấp nhận và chính sách đang muốn giữ. Tìm đúng nguyên nhân refresh/source pin/override/path trước.

### 10.3. Sync và kiểm chứng kết quả

Khi nguồn/diff đúng, vận hành lab sync từ nguồn Application hiện tại:

```powershell
argocd app sync image-pr-lab --argocd-context lab-control
argocd app wait image-pr-lab --sync --health --timeout 240 --argocd-context lab-control
kubectl --context gitops-lab -n image-pr-workload rollout status deployment/promo-web --timeout=240s
$app = argocd app get image-pr-lab --refresh --argocd-context lab-control -o json | ConvertFrom-Json
$app.status.sync.revision
$app.status.sync.status
$app.status.health.status
kubectl --context gitops-lab -n image-pr-workload get deployment promo-web -o jsonpath='{.spec.template.spec.containers[?(@.name=="web")].image}'
kubectl --context gitops-lab -n image-pr-workload get pods -l app=promo-web
```

Bằng chứng cần gắn với cùng Application/cluster/source hiệu lực: revision đã chấp nhận, Synced/Healthy, desired/live image đúng và Pod mới đáp ứng readiness; thêm HTTP test theo giao kèo lab. Lệnh wait thành công một mình có thể chỉ nhìn thấy trạng thái healthy cũ nếu chưa đối chiếu revision và image.

Nếu môi trường bật automated sync, merge có thể dẫn tới rollout ngay khi controller đối soát, chịu tác động của sync policy/windows/quyền. Review/merge là điểm cho phép desired state đổi, không phải lời hứa còn một lần bấm Deploy. Xem [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

## 11. Khi chưa có PR native: tách người ghi nhánh và người mở PR

### 11.1. Cấu hình Git-only ra nhánh đề xuất

Chỉ dùng nhánh fallback này thay thế cấu hình PR native, không chạy cả hai cho cùng target. Với bản hỗ trợ cú pháp base:target/template:

```yaml
writeBackConfig:
  method: git:secret:image-update-git
  gitConfig:
    repository: https://github.com/example-org/image-pr-lab.git
    branch: 'main:image-update-{{.SHA256}}'
    writeBackTarget: kustomization:/apps/promo-web/lab
```

Không có pullRequest block trong fallback. Updater ghi nhánh; CI/SCM automation dùng credential API riêng để mở PR. Application vẫn theo main. Writer Git có thể là SSH nếu nền tảng chọn, còn người gọi API phải có token phù hợp.

Nếu cả khả năng tách nhánh cũng không có trong bản cài, để CI/bot khác thực hiện toàn bộ thay đổi config trong workspace riêng rồi mở PR. Không để updater push main và mong CI tạo PR sau đó để bù lại review.

### 11.2. Hợp đồng của automation mở PR

Đầu vào phải đủ để xác minh:

```text
repository: repository lab được cho phép
base: main
head: nhánh bot tạo và SHA hiện tại
allowed target: apps/promo-web/lab/kustomization.yaml
application/environment: image-pr-lab / lab
artifact: repository + tag/digest đã kiểm tra
```

CI cần xác thực head có nguồn gốc phù hợp, base đúng, diff chỉ sửa đúng trường/file được phép và artifact tương ứng. Prefix nhánh, title PR hoặc SHA hash trong tên nhánh không tự chứng minh nội dung đáng tin.

Một luồng có thể triển khai như sau:

1. Nhận sự kiện nhánh/candidate rồi lấy head từ SCM, không tin giá trị do payload chưa xác thực tự khai.
2. Đọc/render thay đổi trong job không có write token; không chạy script tùy ý từ head.
3. Job được tin cậy chỉ nhận kết quả đã kiểm chứng, recheck head SHA và mở PR bằng token giới hạn.
4. Khóa cạnh tranh theo repo/base/target và candidate; đọc PR đã có trước khi tạo.
5. Nếu head thay đổi, kiểm tra lại; nếu đã merged thì ghi nhận, nếu đã closed/rejected thì theo policy chứ không tự mở lại vô hạn.
6. Lưu URL, base/head SHA và kết quả validation để truy vết, không lưu credential vào log.

Cơ chế check-then-create không nguyên tử. Hai job vẫn có thể cùng thấy “chưa có PR”; serialize theo khóa và xử lý phản hồi API là cần thiết. Timeout khi tạo PR là kết quả chưa xác định, không chứng minh server chưa tạo nó.

### 11.3. Ví dụ bước GitHub CLI sau khi head đã được kiểm tra

Đây là phần gọi API trong job tin cậy, không bao gồm toàn bộ pipeline validation. Dùng gh đã được cấp token phù hợp qua cơ chế secret của CI. Không nhúng token vào script.

```powershell
$repoSlug = 'example-org/image-pr-lab'
$baseBranch = 'main'
$headBranch = 'image-update-<hash-thuc-te-tu-nhanh-bot>'

# Chỉ tiếp tục sau khi thay placeholder và xác minh repo/base/head/diff.
if ($headBranch.Contains('<')) { throw 'Resolve and validate the actual head branch first' }
$existingJson = gh pr list --repo $repoSlug --base $baseBranch --head $headBranch --state all --limit 100 --json number,state,url,headRefOid,baseRefName
if ($LASTEXITCODE -ne 0) { throw 'Cannot read existing pull requests' }
$existing = @($existingJson | ConvertFrom-Json)
$existing
```

Dữ liệu đã phân trang/giới hạn phải được xử lý theo quy mô hệ thống; không coi danh sách bị cắt là chắc chắn chưa từng có PR. Trong lab chỉ có một update/candidate, đối chiếu lịch sử trên SCM khi kết quả không rõ. Xem [gh pr list](https://cli.github.com/manual/gh_pr_list).

Nếu có PR open, dùng lại URL và xác minh head; không tạo thêm. Nếu có MERGED, kiểm tra thay đổi đã vào base. Nếu có CLOSED không merge, chuyển theo quyết định từ chối/retry đã định. Chỉ khi đã chứng minh không có PR và lock còn thuộc job mới tạo.

Chuẩn bị mô tả review được bằng file UTF-8 bên ngoài checkout, thay vì nội suy body nhiều dòng vào shell:

```powershell
$bodyPath = Join-Path ([IO.Path]::GetTempPath()) ('image-pr-body-' + [Guid]::NewGuid().ToString('N') + '.md')
$body = @"
Update promo-web in lab from 1.8.1 to 1.8.2.

Target: apps/promo-web/lab/kustomization.yaml
Base: $baseBranch
Head: $headBranch

Validation: attach the actual render, policy and artifact evidence.
Deployment: Argo CD still follows main; merge does not prove rollout success.
"@
[IO.File]::WriteAllText($bodyPath, $body, [Text.UTF8Encoding]::new($false))

gh pr create --repo $repoSlug --base $baseBranch --head $headBranch --title 'chore: update promo-web image in lab' --body-file $bodyPath --no-maintainer-edit
$createExitCode = $LASTEXITCODE
if ($createExitCode -ne 0) {
    gh pr list --repo $repoSlug --base $baseBranch --head $headBranch --state all --limit 100 --json number,state,url,headRefOid
    throw 'Creation outcome requires reconciliation; inspect SCM before any retry'
}
```

Chỉ chạy đoạn tạo sau các điều kiện ở trên, với evidence thực thay dòng nhắc trong body. Bỏ qua output “validation” chưa thực hiện không biến nó thành kiểm tra đã pass. Sau create, đọc lại URL/head/base trên SCM và ghi nhận kết quả.

`--body-file` và `--base`/`--head` giúp chỉ định nội dung/đích rõ ràng; `--no-maintainer-edit` không thay thế quyền của writer hoặc branch rules. Xem [gh pr create](https://cli.github.com/manual/gh_pr_create). Không dùng `gh pr create --dry-run` như cam kết tuyệt đối không ghi remote: tài liệu CLI lưu ý nó vẫn có thể push Git.

CI fallback là thành phần bên ngoài, phải có vận hành/rotation/retry riêng. Nó không biến phiên bản Image Updater cũ thành có PR native và không nên đồng thời chạy bot PR native cho cùng update.

## 12. Cạnh tranh, PR tồn đọng và thay đổi bị từ chối

### 12.1. Nhiều cập nhật trong khi một PR đang mở

Có hai policy thường gặp, cần chọn có chủ ý:

| Policy đề xuất | Lợi ích | Điểm cần xử lý |
| --- | --- | --- |
| Một candidate/PR cố định | Reviewer xem một snapshot ổn định | PR cũ có thể bị vượt qua bởi candidate mới; cần supersede/dọn rõ ràng |
| Một PR được cập nhật theo nhóm app/môi trường | Giảm số PR | Head đổi làm checks/review cần chạy lại, không được dùng approval cũ theo cảm tính |

Không mặc định controller hỗ trợ đúng policy mong muốn chỉ vì tên head có hash. Khi nâng phiên bản, quy tắc đặt head có thể thay đổi; kiểm tra PR/branch cũ và mới để tránh hai đề xuất cùng target. Không tự xóa PR cũ khi chưa xác định nó đã được thay thế hoặc còn được reviewer dùng.

Một bot cập nhật Kustomization và bot khác cập nhật source override có thể làm PR đúng nhưng render ra image khác. Chọn một chủ sở hữu cho mỗi vị trí cấu hình image và kiểm chứng manifest cuối cùng.

### 12.2. Xung đột và non-fast-forward

Khi push bị từ chối vì branch thay đổi, fetch/recompute trên base hiện tại hoặc tạo lại proposal theo policy, rồi render/review lại. Không dùng force push vào main. Nếu cần cập nhật head đã có, chính sách force/lease/review phải được định nghĩa riêng; ví dụ bài không yêu cầu force push.

Git phân biệt cập nhật fast-forward và các trường hợp có thể ghi đè lịch sử; xem [git push](https://git-scm.com/docs/git-push). Đừng sửa lỗi xung đột bằng cách mở rộng quyền token hoặc tắt branch rules.

### 12.3. Freeze trước rollback hoặc từ chối dài hạn

Nếu artifact 1.8.2 phải bị ngăn tiếp tục đề xuất, cập nhật policy image hoặc đóng băng updater của đúng target qua nguồn sở hữu CR, chờ controller quan sát cấu hình mới, rồi xử lý PR/branch tồn đọng. Ví dụ tag filter ignore toàn bộ có thể ngăn ứng viên mới trong phạm vi image:

```yaml
commonUpdateSettings:
  updateStrategy: semver
  forceUpdate: false
  ignoreTags:
    - '*'
```

Đây không thu hồi một commit đã push, hủy PR, xóa source override hay dừng operation đang chạy. Tách rõ hành động pause/freeze khỏi xử lý thay đổi đã sinh.

Sau khi đã deploy, rollback qua Git cần đưa desired state được chấp nhận về artifact phù hợp, đánh giá dữ liệu/migration và kiểm chứng runtime. Nếu chỉ sửa live Deployment nhưng updater/Argo CD vẫn theo desired image mới, đối soát có thể đưa nó trở lại. Revert PR mà không chặn nguyên nhân bot đề xuất lại cũng có thể tạo vòng cập nhật.

Giữ artifact cũ và bằng chứng build còn dùng được theo chính sách retention. Một tag cũ còn nhìn thấy trong Git không chứng minh registry vẫn giữ đủ manifest/layer hoặc image còn chạy được với dữ liệu hiện tại.

## 13. Chẩn đoán theo ranh giới bị lỗi

| Hiện tượng | Ranh giới cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| CR không nhận pullRequest | Controller/CRD/API version | Đối chiếu bản thực; không xóa field rồi cho bot ghi main |
| Schema hợp lệ nhưng không có app | Namespace, exact name/label, source type | Sửa scope đúng app; không mở glob toàn namespace để thử |
| Có ứng viên nhưng không push được | Git URL, writer auth, branch policy, trust | Tách lỗi credential, TLS và bị policy từ chối |
| Push được nhưng không mở PR | API token/provider/endpoint/rate limit | SSH push không chứng minh token API tồn tại |
| PR tạo nhưng thiếu label | Bước label/quyền phụ trợ | Đọc PR/checks trực tiếp; label không được là hàng rào duy nhất |
| PR mở nhưng workload đổi trước merge | Application theo head, override hoặc writer khác | Dừng đường ghi gây xung đột và xác định nguồn desired state |
| Merge xong app vẫn image cũ | Pin/branch/path/file override/source vector | Đọc nguồn hiệu lực và render, không chỉ status PR |
| App Healthy nhưng đang phiên bản cũ | Revision/image chưa được đối chiếu | Kiểm tra accepted revision và desired/live image |
| Main đã đổi dù chưa review | Direct-write mode hoặc bot có bypass | Thu hồi đường bypass sai, sửa policy trước bật lại |
| Timeout tạo PR rồi retry có đề xuất lặp | Kết quả API chưa được đối soát/thiếu lock | Query theo repo/base/head và xác minh trước lần tạo mới |
| Đóng PR nhưng đề xuất lại xuất hiện | Candidate/policy vẫn cho phép | Ghi quyết định từ chối vào policy hoặc freeze có hiệu lực |
| Token hết hạn sau một thời gian | Credential lifecycle | Rotate qua secret manager, xác minh cả Git và API mà không in secret |

Không chẩn đoán mọi lỗi bằng hard refresh, restart controller hoặc cấp admin. Tìm bước cuối cùng đã có bằng chứng thành công rồi kiểm tra ranh giới ngay sau đó.

## 14. Tiêu chí hoàn thành và dọn lab

Hoàn thành phần thiết kế khi bạn chỉ ra được nguồn Application đang theo dõi, base/head của đề xuất, file/field được viết, danh tính đọc/ghi/merge và cơ chế SCM ngăn ghi thẳng main. Giải thích được vì sao push nhánh riêng chưa tự tạo PR và khi nào phải dùng CI fallback.

Hoàn thành lab khi có chuỗi bằng chứng nhất quán: baseline 1.8.1, PR đúng target chọn 1.8.2, main/workload giữ nguyên trước merge, checks/review theo policy, commit được chấp nhận sau merge, Argo CD render đúng image và rollout đạt tiêu chí. Nếu chỉ làm được PR creation thì ghi đúng mức hoàn thành đó, không gọi là triển khai thành công.

Khi dọn, ngăn updater/CI tiếp tục sinh đề xuất qua nguồn sở hữu trước, xác minh có hiệu lực rồi xử lý PR/branch của lab theo trạng thái thực. Không xóa head của PR người khác hoặc branch triển khai dùng chung. Writer/token/App installation chỉ được thu hồi khi chắc chắn dành riêng cho lab.

Sau đó chọn rõ giữ hay xóa Application/workload theo finalizer/cascade và ownership thực tế. Chỉ dọn namespace/tài nguyên lab đã xác nhận; không xóa CRD, controller, credential dùng chung hoặc artifact đang được môi trường khác sử dụng. Freeze bot không tự dọn các thay đổi đã sinh và cũng không thay thế kiểm chứng desired state còn lại.