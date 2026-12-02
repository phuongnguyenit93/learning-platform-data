# Quản lý Application và AppProject bằng cấu hình khai báo

Application và AppProject đều là Kubernetes custom resource của Argo CD. Khi khai báo chúng trong Git, đội vận hành có thể xem diff, review thay đổi, tạo lại cấu hình và biết ứng dụng đang dùng repo, revision, destination cùng phạm vi quyền nào. Đây là cách đưa chính cấu hình phân phối ứng dụng vào luồng GitOps.

Trong module **DEVOPS_ARGO_CD**, Git lưu trạng thái mong muốn, Argo CD đối soát trạng thái đó với Kubernetes. Với Application/AppProject theo khai báo, có hai lớp đối soát: lớp quản lý cấu hình Argo CD và lớp triển khai workload. Một Application cha đã Synced chưa chứng minh workload của mọi Application con đã sẵn sàng.

Bài học xây dựng ví dụ tự chứa cho một ứng dụng `shop-dev`: repo điều khiển lưu AppProject và Application; repo workload lưu một ConfigMap dùng thử. Các tên repo, namespace và commit trong bài là dữ liệu minh họa, cần thay bằng môi trường lab thực tế trước khi chạy.

## 1. Application mô tả việc phân phối, AppProject mô tả phạm vi cho phép

Một Application trả lời: lấy manifest ở đâu, revision nào, render từ path/chart nào, đưa vào cluster/namespace nào và sync theo chính sách nào. AppProject trả lời: nhóm Application này được dùng những nguồn nào, đến những đích nào, quản lý loại resource nào và ai được thao tác qua Argo CD.

| Resource | Các field chính | Điều không tự thực hiện |
|---|---|---|
| Application | `project`, `source`/`sources`, `destination`, `syncPolicy` | Không tự tạo quyền Kubernetes cho credential đích |
| AppProject | `sourceRepos`, `destinations`, quy tắc resource, `roles` | Không tự tạo repo credential hoặc đăng ký cluster |
| Repository/cluster Secret | Cấu hình kết nối và credential | Không thay thế project policy hay quy trình review Git |

Application tham chiếu AppProject qua `spec.project`. AppProject phải tồn tại trong phạm vi Argo CD đang sử dụng. Trong lab này, cả hai resource nằm ở namespace quản lý `argocd`; workload nằm ở namespace `shop-dev` của cluster đích.

Phân biệt hai namespace:

```yaml
metadata:
  namespace: argocd
spec:
  destination:
    namespace: shop-dev
```

Namespace ở metadata là nơi lưu Application CR. Namespace ở destination là nơi đặt các resource workload namespaced khi manifest không chỉ định namespace khác. Chúng không phải cùng một giá trị theo mặc định.

Cấu trúc cơ bản được mô tả tại [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/) và [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 2. Quyền sửa cấu hình triển khai phải phù hợp quyền được giao

Khi một repo chứa Application/AppProject, người sửa repo đó có thể thay đổi source, destination, project hoặc policy. Đó là quyền điều khiển triển khai, không chỉ quyền sửa mã ứng dụng.

Đặc biệt, Application có thể tạo Application khác hoặc AppProject trong namespace Argo CD là luồng quản trị. Một project được phép deploy vào namespace cài Argo CD cần được bảo vệ như miền quản trị. Người chỉ cần thay ConfigMap ứng dụng không nên được tự sửa project để cho phép mọi cluster hoặc chuyển Application sang một project rộng hơn.

Tài liệu [Cluster Bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/#app-of-apps-pattern-alternative) xem App of Apps là công cụ dành cho quản trị viên và yêu cầu kiểm soát quyền ghi repo cha, nhất là field `project` của Application con.

Một cách phân trách nhiệm:

| Nội dung | Người/nhóm sở hữu minh họa |
|---|---|
| Bootstrap project và root Application | Quản trị nền tảng |
| AppProject của team | Nền tảng phối hợp với owner team |
| Source/revision/destination của Application | Luồng review được giao cho từng môi trường |
| Manifest workload | Team ứng dụng trong phạm vi repo được phép |
| Credential repo/cluster | Hệ thống quản lý secret và nhóm phụ trách truy cập |

Thư mục trong Git giúp tổ chức ownership, nhưng không tự là hàng rào phân quyền. Cần kết hợp quyền repository, branch protection, rule review và quyền Argo CD/Kubernetes. Đừng dựa vào việc file nằm dưới `teams/shop/` để kết luận người sửa file không ảnh hưởng nơi khác.

## 3. Khai báo AppProject có phạm vi hẹp cho ứng dụng

Ví dụ `project-shop-dev.yaml` cho repo workload và namespace dùng thử. Đổi URL repo thành repo thật:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: shop-dev
  namespace: argocd
  annotations:
    argocd.argoproj.io/sync-wave: "-10"
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  description: Pham vi trien khai ConfigMap lab cua shop-dev
  sourceRepos:
    - https://git.example.com/apps/shop-config.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: shop-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: deployer
      description: Xem va sync ung dung shop-dev
      groups:
        - shop-dev-deployers
      policies:
        - p, proj:shop-dev:deployer, applications, get, shop-dev/shop-dev, allow
        - p, proj:shop-dev:deployer, applications, sync, shop-dev/shop-dev, allow
```

Lab chỉ triển khai ConfigMap nên whitelist tương ứng không có Deployment hay Secret. Khi chuyển sang workload thật, mở đúng những loại resource cần dùng và đánh giá quyền Kubernetes đích tương ứng; không dùng `*` chỉ để bỏ qua một lỗi project.

`sourceRepos` cho phép dùng repo, không cấp credential đọc repo đó. `destinations` cho phép đích, không cấp quyền tạo resource ở Kubernetes. Role `deployer` kiểm soát thao tác qua Argo CD; nhóm SSO phải được hệ thống xác thực cung cấp đúng và người dùng có thể còn quyền từ các role khác.

Finalizer trên AppProject giúp ngăn xóa project khi vẫn còn Application tham chiếu. Nó có ý nghĩa khác resource deletion finalizer trên Application: một cái bảo vệ quan hệ project, một cái có thể điều khiển cleanup workload.

Không dùng project `default` như một vùng hạn chế sẵn có. Project mặc định được tạo với cấu hình rộng khi khởi tạo; một project riêng giúp thấy rõ ranh giới mong muốn. Xem [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) và [Project Specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/).

## 4. Khai báo Application tham chiếu project và revision cụ thể

Ví dụ `application-shop-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: shop-dev
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: shop-platform
    environment: dev
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  project: shop-dev
  source:
    repoURL: https://git.example.com/apps/shop-config.git
    targetRevision: '<WORKLOAD_COMMIT_SHA>'
    path: environments/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: shop-dev
```

Thay `<WORKLOAD_COMMIT_SHA>` bằng SHA thực có manifest cần triển khai. `path` tính từ gốc repo của chính `source.repoURL`, không phải từ repo đang chứa file Application. Đây là lỗi dễ gặp khi tách repo điều khiển và repo workload.

Ví dụ dùng local cluster nơi Argo CD chạy, với endpoint `https://kubernetes.default.svc`. Nếu muốn đưa workload sang cluster từ xa, đăng ký cluster trước rồi thay server ở **cả Application và AppProject** cho khớp. Application destination dùng `server` hoặc `name`, không đặt cả hai trong cùng một destination.

Application này chưa bật automated sync. Argo CD có thể đọc desired state và tính diff, nhưng bước ghi workload sẽ được người có quyền yêu cầu sync. Không cần nhúng credential vào Application: chúng được cung cấp qua cấu hình kết nối phù hợp.

Cũng chưa thêm resource deletion finalizer vào Application lab. Điều đó cho phép tập trung vào tạo/cập nhật cấu hình trước khi lựa chọn vòng đời xóa. Tuy nhiên, thao tác CLI delete có cascade có thể thêm finalizer để thực hiện cleanup; đừng suy rằng không có finalizer trong Git là chặn được mọi đường cascade.

## 5. Tổ chức repo để nhìn rõ hai lớp cấu hình

Repo điều khiển `gitops-control`:

```text
gitops-control/
├── bootstrap/
│   ├── project-platform-bootstrap.yaml
│   └── root-dev.yaml
└── clusters/
    └── dev/
        └── control/
            ├── kustomization.yaml
            ├── project-shop-dev.yaml
            └── application-shop-dev.yaml
```

Repo workload `shop-config`:

```text
shop-config/
└── environments/
    └── dev/
        ├── kustomization.yaml
        └── configmap.yaml
```

Hai file project/application ở phần trước nằm cùng thư mục control. `clusters/dev/control/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - project-shop-dev.yaml
  - application-shop-dev.yaml
```

`environments/dev/kustomization.yaml` ở repo workload:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

`environments/dev/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: shop-settings
data:
  environment: dev
  releaseMarker: v1
```

Workload manifest không chỉ định namespace nên được đặt vào destination `shop-dev`. Không thêm file bootstrap root vào thư mục root đang render, tránh để ví dụ tự quản lý root Application mà chưa có kế hoạch ownership rõ ràng.

Tách hai repo là một lựa chọn tổ chức cho bài học. Có thể dùng monorepo nếu quyền review và cấu trúc phù hợp. Điểm bắt buộc cần hiểu là file Application mô tả source riêng; repo chứa file đó và repo chứa workload có thể khác nhau, và revision của chúng là hai quyết định độc lập.

## 6. Chuẩn bị bootstrap project cho lớp quản trị

Trước khi một root Application tạo project/application con, chính root phải thuộc một project đã có. Đây là điểm bootstrap cần thực hiện bằng danh tính quản trị ban đầu hoặc công cụ bootstrap đã xác định.

`bootstrap/project-platform-bootstrap.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: platform-bootstrap
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  description: Quan ly cau hinh Application va AppProject cua lab
  sourceRepos:
    - https://git.example.com/platform/gitops-control.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: argocd
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: argoproj.io
      kind: AppProject
    - group: argoproj.io
      kind: Application
```

Project này có khả năng tạo/sửa AppProject và Application trong namespace quản lý, vì vậy vẫn là cấu hình quản trị dù whitelist chỉ có hai kind. Không giao quyền sửa repo điều khiển hoặc sync root cho người chỉ cần thay workload trong namespace ứng dụng.

Không cần dùng project này để quản lý cả Secret, ConfigMap hệ thống hay cài đặt Argo CD. Nếu mở rộng phạm vi tự quản lý Argo CD, cần một thiết kế và quy trình phục hồi tương ứng, không lặng lẽ thêm wildcard vào ví dụ bootstrap.

Các điều kiện trước khi bootstrap:

- Argo CD và CRD Application/AppProject đã được cài phù hợp phiên bản.
- Repo điều khiển và repo workload đã có credential đọc nếu cần.
- Người bootstrap có quyền tạo project/root Application trong namespace quản lý.
- Namespace `shop-dev` đã được nền tảng tạo và credential local cluster đủ quyền đọc/ghi ConfigMap lab.
- Repo/commit placeholder đã được thay; thư mục render ra đúng những resource mong đợi.

Một AppProject khai báo repo URL không tạo repo credential. Root cũng không tự cài các CRD của chính nó khi Argo CD chưa được bootstrap. Phải có điểm khởi đầu rõ ràng bên ngoài vòng đối soát đó.

## 7. Root Application quản lý project và Application con

`bootstrap/root-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: root-dev
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: platform-bootstrap
spec:
  project: platform-bootstrap
  source:
    repoURL: https://git.example.com/platform/gitops-control.git
    targetRevision: main
    path: clusters/dev/control
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
```

Root theo dõi nhánh `main` của repo điều khiển để nhận cấu hình đã review. Có thể pin root ở commit SHA nếu quy trình promotion yêu cầu; khi đó phải có bước cập nhật revision root để nhận commit mới. Không coi pin SHA là vẫn tự theo mọi commit về sau.

```mermaid
flowchart TD
    B[Bootstrap project và root-dev] --> R[Root đọc gitops-control]
    R --> P[AppProject shop-dev]
    R --> C[Application shop-dev]
    C --> G[Đọc shop-config tại workload SHA]
    G --> W[ConfigMap trong namespace shop-dev]
```

Đây là App of Apps ở phạm vi nhỏ, cùng quản lý thêm AppProject. Root sync các custom resource quản lý; Application con sync ConfigMap workload. Hai operation có kết quả và lỗi riêng.

Ví dụ chưa bật auto-sync cho root hay con để người học nhìn rõ từng bước. Sau khi hiểu luồng, có thể chọn bật tự động hóa theo môi trường và quyền sở hữu. Không cần biến mọi thay đổi cấu trúc repo thành một thao tác tự động prune ngay từ lần bootstrap đầu.

## 8. Bootstrap và kiểm tra hai operation riêng biệt

Trong repo điều khiển, kiểm tra output Kustomize trước:

```bash
kubectl kustomize clusters/dev/control
kubectl --context management apply --dry-run=server --validate=strict \
  -k clusters/dev/control
```

Output phải có đúng AppProject `shop-dev` và Application `shop-dev`, với namespace `argocd`. Server-side dry-run kiểm tra API server nhận resource và schema; nó không chứng minh Argo CD đọc repo thành công, project policy đúng cho workload hoặc credential có quyền sync đích.

Trong repo workload, kiểm tra riêng:

```bash
kubectl kustomize environments/dev
```

Output chỉ là ConfigMap `shop-settings` cho bài lab. Hai block trên được chạy từ gốc của hai repo tương ứng, không phải cùng một thư mục làm việc.

Tạo namespace workload nếu chưa có, rồi bootstrap project/root từ repo điều khiển:

```bash
kubectl --context management create namespace shop-dev
kubectl --context management apply -f bootstrap/project-platform-bootstrap.yaml
kubectl --context management apply -f bootstrap/root-dev.yaml
```

Nếu namespace đã tồn tại, kiểm tra đúng môi trường lab rồi bỏ qua lệnh tạo. `management` là context cluster đang cài Argo CD và cũng là cluster workload local của ví dụ. Không đổi context ngầm giữa các bước.

Sau đó xem diff và sync root:

```bash
argocd app get root-dev
argocd app diff root-dev
argocd app sync root-dev
argocd app wait root-dev --sync --timeout 120
kubectl --context management -n argocd get appproject shop-dev
kubectl --context management -n argocd get application shop-dev
```

Root sync xong mới có cấu hình project/application con ở live. Vì child chưa bật auto-sync, tiếp tục kiểm tra và sync child:

```bash
argocd app get shop-dev
argocd app diff shop-dev
argocd app sync shop-dev
argocd app wait shop-dev --sync --timeout 120
kubectl --context management -n shop-dev get configmap shop-settings \
  -o jsonpath='{.data.releaseMarker}'
```

Kết quả cuối phải là `v1`. Lệnh `app wait --sync` cho biết đạt trạng thái sync theo điều kiện chờ, không biến ConfigMap thành một bài kiểm tra readiness của dịch vụ. Với Deployment thật, cần chờ cả health và kiểm tra ứng dụng tương ứng.

Một lần bootstrap đạt yêu cầu phải có bằng chứng ở ba nơi: root đã apply cấu hình quản lý; child đọc đúng revision/source và sync được; resource live nằm đúng destination. Không chỉ nhìn thấy tên Application trên UI rồi kết luận workload đã triển khai.

## 9. Sync wave giải quyết thứ tự apply, không tạo điều phối toàn hệ thống

Project trong ví dụ có wave `-10`, Application con có wave `0`. Khi root thực hiện sync, thứ tự này giúp AppProject được apply trước Application tham chiếu nó.

| Lớp thao tác | Resource đang được root xem xét | Ý nghĩa của trạng thái |
|---|---|---|
| Root sync | AppProject và Application CR | Cấu hình quản lý đã được apply/đối soát |
| Child sync | ConfigMap workload | Desired state workload đã được áp dụng |
| Kubernetes controller của workload thật | Pod, replica, điều kiện resource | Workload đang tiến triển hoặc sẵn sàng |

Sync wave chỉ có ý nghĩa trong operation của Application đang quản lý các resource đó. Đặt wave trên hai Application con không tự đảm bảo workload của con thứ nhất đã Healthy trước khi con thứ hai bắt đầu trong mọi bản cài.

Tài liệu health mô tả health assessment mặc định của `argoproj.io/Application` đã được bỏ từ 1.8; nếu muốn dùng health của child cho cách điều phối App of Apps, phải thiết kế health customization phù hợp và kiểm thử. Không tự thêm một script luôn trả Healthy để làm root đi tiếp. Xem [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/#argocd-app) và [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

Bài lab chỉ cần thứ tự project trước Application và kiểm tra child riêng. Với quan hệ triển khai nhiều Application phức tạp, cần chọn cơ chế điều phối phù hợp thay vì biến một loạt annotation thành giả định phụ thuộc toàn hệ thống.

## 10. Thay đổi hằng ngày qua Git và promotion revision

Một luồng cập nhật có thể tách thành hai thay đổi rõ ràng:

1. Team sửa manifest workload, kiểm tra render và merge vào repo `shop-config`.
2. Luồng promotion cập nhật `targetRevision` của Application `shop-dev` sang workload SHA mới trong repo điều khiển, rồi review/merge.

Root theo nhánh `main`, nên sau khi nhận commit điều khiển mới nó có diff trên Application con. Trong baseline manual sync, chạy root sync để cập nhật Application CR, sau đó sync child để đưa workload mới xuống cluster.

```bash
argocd app diff root-dev
argocd app sync root-dev
argocd app get shop-dev
argocd app diff shop-dev
argocd app sync shop-dev
```

Ví dụ đổi `releaseMarker` từ `v1` sang `v2` ở repo workload rồi cập nhật child `targetRevision` sang SHA chứa `v2`. Sau hai bước sync, đọc lại ConfigMap live để xác nhận. Nếu child vẫn pin SHA cũ, việc repo workload có commit mới không tự thay desired state của child.

| Cách chọn revision | Hành vi | Điều cần tổ chức |
|---|---|---|
| Pin commit SHA | Desired state ổn định tại nội dung commit đã chọn | Cần thay SHA để promotion |
| Theo branch | Nhận thay đổi của branch khi Argo CD refresh/reconcile | Review và quyền merge branch là một phần kiểm soát phát hành |
| Theo tag | Dễ biểu diễn phiên bản | Cần quy ước tag không bị di chuyển ngoài ý muốn |

Đổi AppProject là thay đổi quyền hoặc phạm vi. Review cần xem diff các source repo, destination, loại resource và role; không xử lý như một thay đổi marker ứng dụng thông thường.

`sourceRepos` là điều kiện ở cấp repo, không phải một cơ chế chia quyền review cho từng file trong repo. Khi cần phân quyền theo phần cấu hình, thiết kế quyền Git và policy phù hợp thay vì giả định `path` của Application tự tạo ranh giới người sửa.

## 11. Auto-sync và drift ở hai lớp

Sau baseline, có thể bật auto-sync cho root bằng cách sửa **nguồn định nghĩa root** trong `bootstrap/root-dev.yaml` rồi áp dụng theo quy trình bootstrap. Fragment minh họa:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
```

Fragment này được hợp nhất vào root hiện hữu, không dùng để thay một Application đầy đủ. `prune: false` trong ví dụ cho phép bắt đầu tự động apply/sửa drift mà chưa tự động xóa resource khi file biến mất khỏi Git. Manual sync có yêu cầu prune riêng vẫn cần được đánh giá.

Nếu bật fragment tương tự trên Application con, sửa `application-shop-dev.yaml` trong repo điều khiển. Không chỉ đổi live child bằng CLI rồi kỳ vọng nó tồn tại lâu dài: root có thể đưa child trở lại nội dung đang khai báo.

| Drift | Ai đối soát? | Điều kiện để tự sửa |
|---|---|---|
| Label/project/source của child Application khác Git điều khiển | Root Application | Root sync/self-heal theo policy hiệu lực |
| ConfigMap workload khác Git workload | Child Application | Child sync/self-heal theo policy hiệu lực |
| AppProject live có destination rộng hơn nguồn khai báo | Root đang quản lý project | Root sync/self-heal, nếu field đó không bị bỏ qua |
| Root Application bị sửa live | Nguồn bootstrap hoặc hệ thống đang quản lý root | Không tự được bảo vệ chỉ vì root quản lý con |

Có thể diễn tập drift nhẹ trên label đã được khai báo của child khi root selfHeal thật sự được bật:

```bash
kubectl --context management -n argocd label application shop-dev \
  environment=live-test --overwrite
```

Theo dõi root và label live; kỳ vọng label trở lại `dev` sau reconcile phù hợp, trừ khi bản cài có ignore/mutation làm thay đổi hành vi. Kiểm tra bằng field thực, không chỉ đợi một khoảng thời gian cố định rồi kết luận.

Để thấy khác biệt hai lớp, giữ child ở chế độ manual rồi sửa ConfigMap live trong lab:

```bash
kubectl --context management -n shop-dev patch configmap shop-settings \
  --type merge -p '{"data":{"releaseMarker":"live-only"}}'
argocd app get root-dev
argocd app get shop-dev
```

Root có thể vẫn Synced vì Application CR và AppProject không đổi. Child mới là nơi phản ánh drift ConfigMap. Xem child diff rồi sync để khôi phục marker theo workload SHA đang pin. Sau bài diễn tập, kiểm tra lại giá trị live đúng desired state.

Không dùng `ignoreDifferences` rộng để che mọi drift của Application con. Nếu cần ngoại lệ vận hành tạm thời, phải xác định field, nguồn sở hữu, thời hạn và cách đưa về Git. Bỏ qua khác biệt source/project/destination có thể làm mất ý nghĩa quản lý khai báo.

## 12. Thiết kế prune, finalizer và xóa cấu hình

Có ba loại xóa dễ nhầm:

- File workload bị bỏ khỏi source của child.
- File Application con bị bỏ khỏi source của root.
- Root Application hoặc AppProject bị xóa khỏi Kubernetes.

Nếu root prune một Application con, đó là xóa Application CR. Resource workload có bị xóa tiếp hay không phụ thuộc finalizer và đường xóa của child. Việc `child.syncPolicy.automated.prune` là false không tự ngăn mọi cleanup khi **Application bị xóa**.

| Thay đổi | Cần kiểm tra trước |
|---|---|
| Bỏ ConfigMap khỏi repo workload | Child prune và chính sách giữ resource |
| Bỏ file Application khỏi repo điều khiển | Root prune, child finalizer, nguồn có tạo lại không |
| Bỏ AppProject khỏi root source | Còn Application tham chiếu không, finalizer project |
| Xóa root bằng CLI | Cascade/non-cascade và resource mà root đang quản lý |
| Đổi tên Application file nhưng giữ `metadata.name` | Có thể chỉ đổi vị trí file; vẫn kiểm tra output render |
| Đổi `metadata.name` Application | Có thể là tạo Application mới và bỏ Application cũ |

Trong baseline không auto-prune và chưa thêm child resource deletion finalizer, việc xóa file chưa tự thành một kế hoạch dọn ứng dụng. Resource có thể được giữ nhưng sẽ cần ownership rõ. Ngược lại, bật prune/finalizer có thể biến một thay đổi Git thành hành động xóa thực tế ở nhiều lớp.

Nếu muốn cascade lifecycle, khai báo finalizer trên Application theo quyết định đã review:

```yaml
metadata:
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

Không thêm nó như một boilerplate vô hại. Với root, nó có thể kéo theo xóa các resource quản lý gồm child Application và project; với child, nó có thể kéo theo xóa workload. Phải đọc cả hai cấp trước khi xóa.

AppProject finalizer có thể giữ project ở Terminating khi còn Application tham chiếu. Xử lý tham chiếu và thứ tự teardown, không xóa toàn bộ finalizer để làm giao diện sạch nhanh. Cơ chế được mô tả tại [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/) và [Project Specification](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/).

Khi tháo lab, trước tiên chọn giữ hay xóa ConfigMap; kiểm soát root để nó không tạo lại child; xử lý child theo quyết định đó; sau cùng mới gỡ project/root còn lại. Không chạy một lệnh delete hàng loạt theo folder khi chưa biết output và vòng đời của từng resource.

## 13. Chuyển cấu hình có sẵn sang khai báo mà không tạo quản lý chồng chéo

Nếu Application/AppProject đã được tạo bằng UI/CLI, việc chuyển sang Git nên bắt đầu từ inventory hiện tại. Ghi lại tên, namespace, project, source/revision/path, destination, syncPolicy, finalizer và người đang quản lý.

Có thể lấy object live làm tài liệu tham khảo, nhưng không commit nguyên output của API như desired state. Loại những field sinh bởi hệ thống như `status`, UID, resourceVersion, managedFields và timestamp; xem riêng field operation đang chạy. Giữ lại cấu hình có chủ đích như finalizer hoặc annotation cần thiết sau khi đã hiểu ý nghĩa.

Các giá trị Helm/Kustomize hoặc annotation có thể chứa dữ liệu nhạy cảm, nên phải xem trước khi đưa bản export vào repo. Credential repo/cluster không được nhập vào Application chỉ để làm cấu hình “tự chứa”.

Một thứ tự chuyển ownership có thể là:

1. Tạo manifest sạch với cùng tên/namespace và cùng desired spec cần giữ.
2. Render và so sánh với live để phát hiện thay đổi ngoài ý định.
3. Chọn duy nhất nguồn sẽ quản lý object sau chuyển đổi.
4. Bổ sung resource vào root hoặc luồng khai báo, kiểm tra diff trước sync.
5. Sync, đọc lại live và xác nhận workload không bị retarget/đổi revision ngoài kế hoạch.
6. Ngừng các job hoặc thao tác định kỳ cũ có thể ghi lại cấu hình khác.

Không đổi tên Application chỉ để phù hợp tên folder trong cùng lần chuyển ownership. Tên resource mới có thể tạo một Application thứ hai cùng quản lý workload, còn Application cũ có thể bị prune. Nếu cần đổi tên, thực hiện như thay đổi vòng đời riêng.

Đổi project cũng cần thứ tự: tạo project mới với phạm vi đủ trước; cập nhật các Application được chọn; xác minh quyền và sync; sau đó mới thu hẹp/gỡ project cũ khi không còn tham chiếu. Không xóa project cũ trước rồi để các Application thiếu project trong quá trình chuyển.

Revert commit có thể khôi phục desired spec, nhưng không tự phục hồi dữ liệu đã xóa hoặc undo mọi tác dụng của một lần sync. Với thay đổi source/destination, cần xem state thực trước khi sync bản revert, nhất là khi bản trước đã quản lý resource ở một cluster khác.

## 14. Kiểm tra trước merge và chẩn đoán lỗi

Trước merge, kiểm tra output render thay vì chỉ đọc từng file riêng. Một overlay có thể thay project, namespace hoặc revision khác với ý định trong base.

| Nhóm kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Danh tính resource | Tên/namespace có duy nhất và đúng Argo CD instance không? |
| Source | Repo thật, path/chart đúng, revision tồn tại, credential có sẵn không? |
| Destination | Cluster đã được quản lý, namespace đã có hoặc có quy trình tạo chưa? |
| Project | Repo/đích/kind được cho phép, role đúng phạm vi không? |
| Vòng đời | Auto-sync, selfHeal, prune và finalizer tác động ở lớp nào? |
| Ownership | Root, ApplicationSet, CLI hay công cụ khác cùng ghi object không? |
| Kết quả render | Có resource ngoài ý định, Secret nhạy cảm hoặc bootstrap tự lặp không? |

Có thể dùng `kubectl diff -k clusters/dev/control` để xem so sánh với cluster quản lý; công cụ có thể trả mã khác không chỉ vì lỗi, chẳng hạn có khác biệt cần áp dụng. Khi tự động hóa, xử lý exit code theo tài liệu và công cụ đang dùng. Dry-run/schema không thay cho kiểm tra quyền Argo CD hoặc kết nối repo/cluster.

| Triệu chứng | Kiểm tra ưu tiên |
|---|---|
| Root không đọc repo | Repo credential, URL, revision và kết nối của repo-server |
| Root báo không cho phép AppProject/Application | Whitelist và destination của project bootstrap |
| Child không thấy project | Project đã được apply chưa, namespace quản lý và tên tham chiếu |
| Child source không được phép | `sourceRepos` của đúng project, URL thực tế được dùng |
| Child destination bị từ chối | Server/namespace và phạm vi project hiệu lực |
| Sync workload Forbidden | Kubernetes RBAC của credential đích, không chỉ project role |
| Root Synced nhưng workload chưa đổi | Child operation, workload SHA pin và chế độ sync của child |
| Sửa live bị trả lại | Nguồn Git/root/ApplicationSet vẫn sở hữu field đó |
| Xóa file nhưng object còn | Prune chưa bật/chưa yêu cầu, resource retention hoặc finalizer |
| Project Terminating | Application vẫn tham chiếu project hoặc cleanup chưa hoàn tất |

Hoàn thành bài thực hành khi root tạo được project và Application con từ repo điều khiển, child triển khai đúng workload SHA vào đúng namespace, một lần promotion đổi marker thành công, drift được giải thích đúng lớp, và kế hoạch xóa có kết quả giữ/xóa resource rõ ràng.

Quản lý khai báo đem lại khả năng tái tạo và review cấu hình phân phối khi mỗi resource có nguồn sở hữu duy nhất, quyền sửa phù hợp và bằng chứng ở cả lớp điều khiển lẫn workload. Giữ các ranh giới đó rõ ràng giúp Application và AppProject trong Git trở thành cấu hình vận hành có thể kiểm chứng, thay vì chỉ là bản sao YAML của những gì đang hiện trên UI.