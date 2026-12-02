# Bootstrap Argo CD tự quản lý với đường phục hồi độc lập

Argo CD có thể dùng một Application để quản lý manifest cài đặt và cấu hình của chính nó. Cách này đưa việc nâng cấp, thay cấu hình và sửa drift vào GitOps. Tuy nhiên, nếu chính controller hoặc repo-server hỏng, không thể đặt toàn bộ kế hoạch phục hồi vào việc yêu cầu Application đó tự sync.

Trong module **DEVOPS_ARGO_CD**, Git là nguồn trạng thái mong muốn và Argo CD đối soát với Kubernetes. Với hệ thống tự quản lý, cần thêm một đường vận hành độc lập: người được giao trách nhiệm dùng Kubernetes API, hiện vật đã kiểm chứng và credential được bảo vệ để khôi phục lớp điều khiển trước khi trả quyền đối soát cho GitOps.

Bài học thiết kế bootstrap, chuyển ownership, nâng cấp và diễn tập phục hồi trên cluster lab. Tên repo, context và phiên bản placeholder trong ví dụ phải được thay bằng thông tin môi trường thật. Không dùng diễn tập phá namespace hoặc gỡ CRD trên cluster đang quản lý workload thật.

## 1. Tự quản lý không loại bỏ nhu cầu bootstrap

Có hai giai đoạn khác nhau:

1. **Bootstrap:** công cụ bên ngoài cài CRD, RBAC, workload Argo CD và cấu hình truy cập ban đầu.
2. **Tự quản lý:** một Application đã hoạt động đọc Git và đối soát manifest Argo CD từ nguồn đã chọn.

```mermaid
flowchart TD
    O[Người vận hành hoặc công cụ bootstrap] --> K[Kubernetes API quản lý]
    K --> A[Argo CD hoạt động]
    A --> G[Git: cấu hình Argo CD đã review]
    G --> A
    R[Hiện vật tốt và credential phục hồi độc lập] --> O
```

Vòng tự quản lý chỉ hoạt động sau khi đã có các thành phần đủ khả năng đọc Git và gọi API. Repo credential không thể được tạo lần đầu bằng một Application chưa đọc được repo riêng chứa chính credential đó, trừ khi đã có một cơ chế bootstrap khác phá vòng phụ thuộc.

Tự quản lý cũng không phải tự phục hồi mọi loại sự cố. Deployment có thể được Kubernetes dựng lại khi Pod chết, nhưng một cấu hình repo-server sai, RBAC bị mất hay phiên bản không khởi động được có thể làm vòng đối soát ngừng hoạt động. Đường phục hồi phải được chuẩn bị lúc hệ thống còn khỏe.

Tài liệu [Manage Argo CD Using Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#manage-argo-cd-using-argo-cd) mô tả mô hình dùng Kustomize cùng manifest gốc và overlay cấu hình. Bài này bổ sung thiết kế vận hành độc lập quanh mô hình đó.

## 2. Định nghĩa thế nào là đường phục hồi độc lập

Một đường phục hồi độc lập không yêu cầu Argo CD UI/API, repo-server hoặc Application đang lỗi phải hoạt động trước. Nó vẫn có các phụ thuộc, nhưng những phụ thuộc đó phải được chỉ rõ và thử nghiệm.

| Phụ thuộc | Điều cần có khi Argo CD hỏng |
|---|---|
| Kubernetes API của cluster quản lý | Đường mạng và danh tính được giao quyền bootstrap/phục hồi |
| Manifest phiên bản tốt | Bản render hoặc bundle có sẵn ngoài đường render Argo CD đang lỗi |
| Image container | Registry/mirror truy cập được theo kế hoạch phục hồi |
| Credential repo/cluster/SSO | Nguồn cấp lại hoặc backup được bảo vệ, cùng khóa giải mã cần thiết |
| Công cụ | kubectl, Argo CD CLI phù hợp phiên bản và công cụ render nếu cần |
| Người vận hành | Runbook, phạm vi được giao và cách nhận quyền khẩn cấp |

Nếu backup nằm trong chính namespace sẽ mất, hoặc khóa giải mã chỉ đọc được qua dịch vụ chưa khôi phục, đường đó chưa đủ độc lập. Nếu mọi artifact chỉ tải được từ Git đang gặp sự cố, cần một bản sao/mirror khác đã được kiểm chứng.

Nếu Kubernetes API của cluster quản lý không còn hoạt động, phải khôi phục lớp hạ tầng/control plane bằng cơ chế của nền tảng trước. `kubectl apply` không sửa được một API server không thể truy cập. Phục hồi Argo CD và phục hồi toàn bộ cluster là hai phạm vi cần tách rõ.

Đường truy cập Kubernetes cũng cần được kiểm tra khi SSO thông thường không hoạt động, nếu đó là kịch bản đã chọn. Không chờ đến sự cố mới phát hiện mọi danh tính vận hành cùng phụ thuộc một nhà cung cấp đăng nhập đang hỏng.

## 3. Chuẩn bị ba nhóm hiện vật phục hồi

Không dùng một file duy nhất cho mọi mục đích:

| Nhóm | Nội dung | Điều không được suy ra |
|---|---|---|
| Runtime tốt | CRD, RBAC, Deployment/StatefulSet, Service và cấu hình runtime đã render | Không mặc nhiên chứa đầy đủ repo/cluster credential hoặc trạng thái Argo CD |
| Backup dữ liệu Argo CD | Application, AppProject, ApplicationSet và cấu hình/secret thuộc phạm vi export thực tế | Không thay backup dữ liệu workload ở cluster đích |
| Hồ sơ phụ thuộc | Phiên bản, digest/checksum, replica, identity, DNS/registry/secret provider và thứ tự phục hồi | Không có tác dụng nếu chưa thử lấy được khi sự cố xảy ra |

Nên có runtime phục hồi ở hai dạng đã kiểm chứng: cấu hình bình thường và cấu hình **tạm giữ các controller đối soát**. Bản tạm giữ có application-controller và ApplicationSet controller ở replica 0 theo topology thật, còn những thành phần cần thiết khác được khởi động. Nó giúp kiểm tra/import cấu hình trước khi các Application restored bắt đầu tự sync.

Tên `runtime-good.yaml` và `runtime-paused.yaml` trong bài chỉ là quy ước hiện vật. Bản paused phải được chuẩn bị và review từ bản tốt; không phải một manifest upstream có sẵn để tải theo tên đó. Không dừng repo-server hoặc argocd-server nếu mục tiêu của giai đoạn đó là kiểm tra render/API và phục hồi truy cập.

Mỗi bộ artifact cần gắn với một Git commit điều khiển, phiên bản Argo CD, công cụ render và thời điểm kiểm chứng. Đặt chúng ở kho lưu trữ mà người phục hồi truy cập được ngoài Argo CD. Nếu chứa secret, áp cơ chế bảo vệ và quyền đọc tương ứng.

## 4. Cấu trúc repo và bản cài được khóa phiên bản

Ví dụ repo nền tảng:

```text
platform-gitops/
├── bootstrap/
│   ├── argocd-self-project.yaml
│   └── argocd-self-application.yaml
├── platform/
│   └── argocd/
│       ├── kustomization.yaml
│       ├── vendor/
│       │   └── install.yaml
│       └── patches/
│           └── argocd-cm.yaml
└── recovery/
    ├── runtime-good.yaml
    ├── runtime-paused.yaml
    └── runbook.md
```

Thư mục `recovery` biểu diễn bộ hiện vật được phát hành; không buộc lưu mọi file nhạy cảm vào Git. Backup chứa secret được giữ trong kho backup bảo vệ riêng. Bản runtime render không chứa credential thật cũng cần được kiểm tra trước khi công bố.

`vendor/install.yaml` là bản manifest chính thức của **một tag/revision đã được chọn và kiểm chứng**. Khi chuẩn bị, lấy từ nguồn chính thức phù hợp bản phân phối, kiểm tra checksum/nguồn gốc và ghi lại version. Không để bản phục hồi phụ thuộc một URL `stable` có thể thay nội dung về sau.

`platform/argocd/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: argocd
resources:
  - vendor/install.yaml
patches:
  - path: patches/argocd-cm.yaml
```

`platform/argocd/patches/argocd-cm.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/part-of: argocd
data:
  url: https://argocd.example.com
```

URL này không tự tạo Ingress, DNS hoặc certificate. Chỉ cấu hình URL thật khi các thành phần truy cập tương ứng đã được chuẩn bị. Các tùy chỉnh SSO/RBAC/HA/registry cần nằm trong overlay đã review và trong bộ phục hồi phù hợp.

Bài không cố định một số phiên bản bất kỳ làm “bản mới nhất”. Chọn bản được hỗ trợ theo chính sách môi trường, đọc upgrade notes và dùng cùng bản đã kiểm chứng cho lần bootstrap/phục hồi tương ứng. Với HA, tên workload, replica và phụ thuộc Redis có thể khác ví dụ cài đặt đơn giản.

## 5. Project và Application tự quản lý là cấu hình quản trị

`bootstrap/argocd-self-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: platform-self
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  description: Quan ly runtime Argo CD trong cluster quan ly
  sourceRepos:
    - https://git.example.com/platform/platform-gitops.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: argocd
  clusterResourceWhitelist:
    - group: apiextensions.k8s.io
      kind: CustomResourceDefinition
    - group: rbac.authorization.k8s.io
      kind: ClusterRole
    - group: rbac.authorization.k8s.io
      kind: ClusterRoleBinding
  namespaceResourceWhitelist:
    - group: '*'
      kind: '*'
```

Các kind cấp cluster này phản ánh một bản cài Argo CD thông thường; vẫn phải kiểm tra output của bản đã chọn. Nếu xuất hiện kind khác, đánh giá nhu cầu trước khi mở whitelist. Namespace `argocd` được bootstrap ngoài Application này, không giao mặc định vòng đời xóa namespace cho self Application.

Được sửa RBAC, CRD và resource trong namespace Argo CD là quyền quản trị. Whitelist không biến một nguồn cấu hình như vậy thành repo cho mọi team ứng dụng cùng ghi. Giới hạn người sửa, người review và người sync project này theo phạm vi quản trị nền tảng.

`bootstrap/argocd-self-application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: argocd-self
  namespace: argocd
spec:
  project: platform-self
  source:
    repoURL: https://git.example.com/platform/platform-gitops.git
    targetRevision: '<CONTROL_COMMIT_SHA_DA_KIEM_CHUNG>'
    path: platform/argocd
  destination:
    server: https://kubernetes.default.svc
    namespace: argocd
  syncPolicy:
    syncOptions:
      - ServerSideApply=true
```

Thay placeholder bằng commit thực chứa runtime đã kiểm chứng. Self Application và project nằm ngoài path `platform/argocd`, nên ví dụ không để Application tự render định nghĩa của chính nó trong cùng một vòng. Nguồn bootstrap quản lý hai object này được xác định riêng.

Baseline không có automated sync, prune hoặc resource deletion finalizer trên self Application. Đây là lựa chọn vận hành ban đầu để quan sát chuyển ownership và quyết định vòng đời; không phải bảo đảm rằng mọi lệnh delete có cascade đều vô hại. Một lệnh delete mặc định qua CLI có thể chọn cascade.

Tài liệu hiện hành yêu cầu `ServerSideApply=true` khi Argo CD tự quản lý. Hãy đối chiếu yêu cầu theo release, đặc biệt với kích thước CRD ApplicationSet và thay đổi phương thức apply. Xem [Server-Side Apply Requirement](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#server-side-apply-requirement).

## 6. Bootstrap lần đầu bằng Kubernetes API

Thực hiện trên cluster lab sạch hoặc môi trường đã có kế hoạch chuyển ownership. Từ repo đã kiểm chứng:

```bash
kubectl --context management config current-context
kubectl --context management create namespace argocd
kubectl kustomize platform/argocd
kubectl --context management apply --server-side \
  -k platform/argocd
```

Nếu namespace đã tồn tại, kiểm tra đúng cluster và mục đích rồi bỏ qua bước tạo. Xem output render trước khi apply; bản cài có CRD và RBAC cấp cluster, nên namespace flag không giới hạn tất cả tác động vào một namespace.

Với chuyển từ client-side apply/Helm hoặc nâng qua mốc có hướng dẫn đặc biệt, đọc phương án field ownership trước. Một số đường nâng cấp yêu cầu `--force-conflicts`; cờ đó chuyển ownership của field và có thể ghi lại tùy chỉnh ngoài nguồn, nên không thêm như cách xử lý chung cho mọi xung đột.

Chờ CRD và workload của topology đã chọn. Ví dụ tên thường gặp trong bản cài đơn giản:

```bash
kubectl --context management wait --for=condition=Established \
  crd/applications.argoproj.io --timeout=120s
kubectl --context management wait --for=condition=Established \
  crd/appprojects.argoproj.io --timeout=120s
kubectl --context management -n argocd get deployments,statefulsets,pods
kubectl --context management -n argocd rollout status \
  deployment/argocd-repo-server --timeout=180s
kubectl --context management -n argocd rollout status \
  statefulset/argocd-application-controller --timeout=180s
```

Bổ sung kiểm tra argocd-server, ApplicationSet controller, Redis và thành phần auth theo bản cài. Không suy mọi hệ thống đều có cùng kind/tên workload như ví dụ.

Sau khi runtime hoạt động, chuẩn bị repo credential bằng nguồn secret đã chọn. Đừng đặt credential thật vào `argocd-self-application.yaml`. Nếu dùng secret controller để cấp repo credential, cần bảo đảm controller đó có đường bootstrap/phục hồi riêng đủ sớm để self Application đọc được repo.

Cuối cùng tạo project và self Application bằng Kubernetes API:

```bash
kubectl --context management apply -f bootstrap/argocd-self-project.yaml
kubectl --context management apply -f bootstrap/argocd-self-application.yaml
```

Giai đoạn này không cần Argo CD tự cài chính nó từ trạng thái chưa hoạt động. Người bootstrap đã tạo đủ điều kiện để vòng GitOps bắt đầu một cách có kiểm soát.

## 7. Chuyển sang tự quản lý và kiểm tra ownership

Đăng nhập Argo CD theo cơ chế lab, xem diff trước lần sync tự quản lý đầu tiên:

```bash
argocd app get argocd-self
argocd app diff argocd-self
argocd app sync argocd-self
argocd app wait argocd-self --sync --health --timeout 300
```

Diff đầu tiên cần được giải thích: có đổi image, RBAC, replica, Service selector hay cấu hình auth ngoài ý định không? Một thao tác apply bootstrap thành công không có nghĩa mọi field đã được tiếp nhận đúng bởi self Application.

Không để Helm release, pipeline kubectl định kỳ và self Application cùng liên tục quản lý một bộ runtime theo nguồn khác nhau. Chọn nguồn sở hữu sau chuyển đổi và ngừng luồng ghi cạnh tranh; vẫn giữ quyền phục hồi bên ngoài cho tình huống được giao.

Sau khi baseline và phục hồi đã được diễn tập, có thể cân nhắc auto-sync có kiểm soát. Fragment minh họa:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: true
    syncOptions:
      - ServerSideApply=true
```

Cập nhật fragment trong nguồn bootstrap của self Application và triển khai theo quy trình. Với revision đang pin commit SHA, auto-sync không tự nhận commit mới ở repo; promotion vẫn cần cập nhật desired SHA. `prune: false` không cấm một người có quyền yêu cầu prune hoặc cascade delete qua đường khác.

Tự sửa drift có thể chống lại một patch khẩn cấp nếu self Application vẫn hoạt động với desired state cũ. Vì thế runbook cần bước kiểm soát nguồn tự ghi lại cấu hình trước khi người phục hồi can thiệp trực tiếp.

## 8. Nâng cấp như thay đổi lớp điều khiển

Nâng Argo CD tự quản lý có thể thay controller, repo-server, RBAC, CRD, công cụ render và cách đánh giá trạng thái. Review một image tag chưa đủ để hiểu toàn bộ thay đổi.

Trước nâng cấp, cần có phiên bản đang chạy, artifact tốt, backup còn khôi phục được và runbook tương ứng. Cập nhật manifest vendor/overlay trong một thay đổi có thể xem output render. Không đồng thời đổi phiên bản, chuyển ownership từ Helm, đổi registry và đổi toàn bộ cấu hình SSO nếu không có lý do và phép thử đủ bao phủ.

| Điểm kiểm tra | Bằng chứng cần có |
|---|---|
| Release/upgrade notes | Các bước giữa phiên bản hiện tại và đích đã được đọc |
| Manifest render | Image, RBAC, CRD, replica và cấu hình thay đổi đã được giải thích |
| Server-side apply | Cơ chế field ownership phù hợp với đường nâng cấp |
| Repo/cluster connectivity | Cấu hình xác thực vẫn hoạt động trên runtime mới |
| App/Project/ApplicationSet | CRD và tính năng đang dùng vẫn được nhận đúng |
| Phục hồi | Có artifact và credential để quay lại hoặc sửa tiến theo phương án đã thử |

Ví dụ tài liệu nâng từ 3.2 lên 3.3 nêu CRD ApplicationSet vượt giới hạn annotation của client-side apply và yêu cầu phương thức SSA phù hợp. Đây là một mốc minh họa cho việc phải đọc hướng dẫn nâng cấp, không phải khuyến nghị chọn 3.3 làm bản hiện tại. Xem [v3.2 to 3.3](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/3.2-3.3/).

Giữ lại output và phiên bản của cả lần tốt trước nâng cấp. Nhưng không coi “đổi image về tag cũ” là rollback hoàn chỉnh: CRD, field mới, cấu hình và trạng thái đã ghi có thể không tương thích ngược. Khi cần phục hồi, chọn artifact và phương án phiên bản đã diễn tập thay vì downgrade mù.

## 9. Backup cấu hình và dữ liệu Argo CD đúng phạm vi

Argo CD cung cấp `argocd admin export` và `argocd admin import` để sao lưu/khôi phục dữ liệu quản lý. Các lệnh admin dùng quyền truy cập Kubernetes phù hợp; runbook không cần phụ thuộc một phiên UI đang khỏe để đọc dữ liệu từ cluster.

Ví dụ xuất vào file bằng cờ output của CLI đã kiểm tra:

```bash
argocd admin export --help
argocd admin export --context management -n argocd --out backup.yaml
```

`backup.yaml` có thể chứa secret và credential. Lưu trong vùng bảo vệ, áp cơ chế mã hóa/kiểm soát truy cập của hệ thống backup và không commit bản này vào repo công khai. Không đưa toàn bộ file vào log của job hoặc báo cáo diễn tập.

Phải chỉ định đúng context và namespace. Tài liệu lưu ý export sai namespace có thể không báo lỗi; vì vậy file tồn tại và lệnh exit thành công chưa chứng minh backup đầy đủ. Đối chiếu số lượng/loại resource mong đợi bằng một quy trình không làm lộ giá trị secret.

Nếu dùng Applications/ApplicationSets ở nhiều namespace, kiểm tra cấu hình và cờ phạm vi export của đúng bản CLI. Không giả định chỉ namespace `argocd` chứa hết đối tượng. Khi import cũng cần chọn phạm vi namespace phù hợp, tránh khôi phục thiếu Application mà không nhận ra.

Tài liệu hiện hành còn mô tả `--strip-status` để xuất manifest sạch không có status. Cờ này phụ thuộc phiên bản; chỉ dùng sau khi xác nhận help và mục đích backup. Status lịch sử không chứng minh trạng thái workload sau khôi phục. Loại status cũng không làm file chứa secret trở thành file an toàn để công bố.

Tham khảo [Disaster Recovery](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/) và [admin export](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_export/). Ghi phiên bản CLI/runtime và thực hiện diễn tập import với phiên bản phù hợp thay vì chỉ tích lũy các file export chưa từng đọc lại.

Backup Argo CD không thay backup database/PVC của ứng dụng, hệ thống IAM cloud, DNS, registry hay cluster quản lý. Danh sách phụ thuộc ngoài export phải được đưa vào bộ phục hồi riêng.

## 10. Khi có sự cố: kiểm soát các nguồn ghi trước khi sửa

Bước đầu là xác định tầng lỗi: Kubernetes API, runtime Argo CD, truy cập UI/SSO, render Git hay xác thực cluster đích. Không xóa namespace để “cài lại cho nhanh” trước khi biết phần nào cần giữ.

Nếu Kubernetes API còn hoạt động, dùng danh tính phục hồi độc lập để đọc trạng thái:

```bash
kubectl --context management -n argocd get deployments,statefulsets,pods
kubectl --context management -n argocd get applications,appprojects,applicationsets
kubectl --context management -n argocd get events --sort-by=.lastTimestamp
```

Không xuất toàn bộ Secret. Đọc log đúng thành phần cần thiết và bảo vệ dữ liệu có thể nhạy cảm trong log.

Trước khi direct apply artifact tốt, kiểm soát self Application và những nguồn có thể ghi lại cấu hình. Với object còn tồn tại và bản cài hỗ trợ field tương ứng, có thể tạm tắt automated sync qua Kubernetes API:

```bash
kubectl --context management -n argocd patch application argocd-self \
  --type merge -p '{"spec":{"syncPolicy":{"automated":{"enabled":false}}}}'
```

Patch này không hủy operation đã chạy và không ngăn một hệ thống khác ghi đè Application. Kiểm tra nguồn bootstrap, Application cha, ApplicationSet hoặc pipeline liên quan. Không xóa self Application như một cách pause vì đường xóa có thể kéo theo resource runtime.

Với sự cố cần khôi phục diện rộng, có thể giữ application-controller và ApplicationSet controller ở replica 0 theo runbook để ngừng vòng ghi tự động. Việc này ảnh hưởng các Application mà instance quản lý, nên phải nằm trong phạm vi xử lý sự cố đã xác định. Ghi lại replica và topology trước thay đổi nếu còn đọc được.

```bash
kubectl --context management -n argocd scale \
  statefulset/argocd-application-controller --replicas=0
kubectl --context management -n argocd scale \
  deployment/argocd-applicationset-controller --replicas=0
```

Tên/kind trên theo topology minh họa, không phải mẫu dùng nguyên cho mọi bản cài. Chặn hoặc phối hợp các tác nhân bên ngoài vẫn có thể tạo operation mới. Workload Kubernetes và operator ở cluster đích không tự dừng chỉ vì các controller Argo CD được scale xuống.

## 11. Khôi phục runtime mà chưa bật lại đối soát hàng loạt

Runbook nên bắt đầu bằng artifact paused đã chuẩn bị. Nó phục hồi runtime đúng phiên bản đồng thời giữ các controller đối soát ở trạng thái chưa hoạt động.

Có thể sinh bản paused bằng một overlay phục hồi chỉ thay replica. Ví dụ bổ sung `recovery/paused/kustomization.yaml` vào bộ chuẩn bị lúc hệ thống khỏe:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../platform/argocd
replicas:
  - name: argocd-application-controller
    count: 0
  - name: argocd-applicationset-controller
    count: 0
```

Xác minh overlay tác động đúng kind/tên workload và không làm mất các tùy chỉnh khác. Phát hành hai bản render từ cùng baseline đã kiểm chứng:

```bash
kubectl kustomize platform/argocd > recovery/runtime-good.yaml
kubectl kustomize recovery/paused > recovery/runtime-paused.yaml
```

Đây là bước chuẩn bị artifact, không phải tạo file khẩn cấp từ một checkout chưa rõ chất lượng. Các manifest runtime không chứa thay credential thật nếu thiết kế của môi trường đặt credential ở nguồn bảo vệ riêng. Kiểm tra nội dung Secret/ConfigMap đã render trước khi quyết định nơi lưu trữ.

Khi phục hồi, xác nhận context/namespace, kiểm tra artifact và apply bằng Kubernetes API:

```bash
kubectl --context management apply --server-side \
  -f recovery/runtime-paused.yaml
kubectl --context management -n argocd get deployments,statefulsets,pods
```

Nếu có xung đột ownership, đọc hướng dẫn phiên bản và đối chiếu field cần tiếp nhận trước khi dùng phương án force conflicts được cho phép. Không dùng thao tác xóa CRD để giải quyết lỗi apply; xóa CRD có thể làm mất các custom resource đang lưu cấu hình quản lý.

Với namespace đã mất, tạo lại namespace và cài CRD/runtime bằng bộ đã kiểm chứng trước khi import dữ liệu cần CRD. Với namespace còn, xem các field cấu hình/secret hiện có để tránh khôi phục nhầm dữ liệu cũ lên credential đã được xoay vì sự cố.

Kiểm tra argocd-server, repo-server, Redis/auth và các phụ thuộc cần cho giai đoạn kiểm tra. Controllers đang paused là trạng thái mong muốn trong bước này; không coi replica 0 của chúng là lỗi rồi tự khởi động mọi thứ ngay.

## 12. Khôi phục cấu hình, secret và bật lại theo từng bước

Runtime tốt chỉ là nền. Cần phục hồi repository/cluster credential, TLS/known-hosts, cấu hình SSO/RBAC, project và Application theo inventory. Nếu dùng external secret provider, phải khôi phục đường xác thực và controller/provider đó đủ sớm; không để nó chỉ được cài bằng một Application chưa đọc được repo.

Có thể xem trước kế hoạch import trên bản CLI hỗ trợ:

```bash
argocd admin import backup.yaml --context management -n argocd \
  --application-namespaces argocd \
  --applicationset-namespaces argocd \
  --dry-run
```

Ví dụ trên chỉ dành cho các object lab trong namespace `argocd`. Thay phạm vi theo bản backup và cấu hình thực; kiểm tra help của đúng phiên bản trước. Sau khi đối chiếu nội dung và ảnh hưởng, import không có dry-run:

```bash
argocd admin import backup.yaml --context management -n argocd \
  --application-namespaces argocd \
  --applicationset-namespaces argocd
```

Không thêm `--prune` hoặc override conflict vào lệnh phục hồi mặc định. `--prune` có thể xóa secret/Application/project không có trong backup; một backup cũ hoặc thiếu phạm vi không nên tự quyết định xóa trạng thái hiện tại. Xem [admin import](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_import/).

Giữ các controller đang paused trong khi kiểm tra những Application restored. Backup có thể chứa auto-sync, prune, source revision cũ và operation/status lịch sử. Tạm giữ tự động hóa của các Application chưa được duyệt, kiểm tra cả template ApplicationSet và nguồn cha để chúng không ghi lại policy ngoài dự kiến.

Khi nguồn credential bị nghi lộ, ưu tiên cấp/khôi phục credential hợp lệ theo quy trình sự cố thay vì nhập lại nguyên credential cũ. Với secret chứa cấu hình auth/ký token, hiểu tác động phiên đăng nhập và thu hồi theo hệ thống đang dùng. Không đánh đồng việc backup giải mã được với việc mọi danh tính trong đó còn nên được tin cậy.

Trước bật lại đối soát, cần có những điều kiện sau:

- Source/revision/path của self Application trỏ đúng baseline dự định.
- Repo render được với công cụ runtime đã phục hồi.
- Các đăng ký cluster và destination được đối chiếu đúng môi trường.
- Application chưa được duyệt không tự sync/prune khi controller trở lại.
- Không có ApplicationSet/pipeline đồng thời tạo hoặc sửa object ngoài kế hoạch.

Sau đó khởi động application-controller theo số replica đã ghi nhận, kiểm tra một tập Application nhỏ bằng diff/manual sync, rồi mới khôi phục ApplicationSet controller và các policy tự động theo từng phạm vi. Không dùng `replicas=1` làm giá trị phục hồi chung cho mọi topology HA hoặc shard.

Nếu chỉ UI/Ingress hỏng nhưng runtime còn tốt, có thể dùng đường Kubernetes port-forward theo quy trình để truy cập argocd-server. Nó không bỏ qua xác thực hay sửa một SSO config sai; danh tính vận hành khẩn cấp và cơ chế cấp quyền vẫn phải được chuẩn bị riêng.

## 13. Diễn tập lỗi repo-server trong cluster lab

Diễn tập phải đo được đường độc lập, không chỉ chứng minh Argo CD đang khỏe có thể tự sync lại. Chọn cluster lab riêng, không có Application production, baseline manual sync và artifact/credential đã chuẩn bị.

Trước thử nghiệm, ghi image/digest, replica, self Application revision và kết quả một phép render/sync bình thường. Lấy được artifact bằng đường ngoài Argo CD. Không xóa namespace hoặc CRD để tạo lỗi.

Một lỗi nhỏ có thể là thay image repo-server sang địa chỉ không tồn tại. Chỉ chạy sau khi đã kiểm tra đúng tên container và lựa chọn lỗi này cho lab:

```bash
kubectl --context management -n argocd get deployment argocd-repo-server \
  -o jsonpath='{.spec.template.spec.containers[*].name}'
kubectl --context management -n argocd set image \
  deployment/argocd-repo-server \
  argocd-repo-server=registry.invalid/argocd:recovery-lab
```

Địa chỉ `.invalid` cố ý không dùng làm registry hoạt động. Tùy rolling update và replica, Pod cũ có thể vẫn phục vụ một phần; không kết luận lỗi render đã xảy ra chỉ vì lệnh set image thành công. Đọc rollout, Pod/event và thử một yêu cầu render theo phạm vi lab để quan sát tác động thật.

Sau khi xác nhận kịch bản, thực hiện runbook độc lập: giữ tự động hóa/nguồn ghi, pause các controller cần thiết, apply runtime-paused tốt bằng Kubernetes API và khôi phục những cấu hình cần thiết. Không dựa vào nút Sync của self Application để sửa repo-server đang không cung cấp được đường render mong muốn.

```bash
kubectl --context management -n argocd rollout status \
  deployment/argocd-repo-server --timeout=180s
kubectl --context management -n argocd get pods
```

Khi repo-server và phụ thuộc khỏe, kiểm tra desired baseline rồi resume controller theo replica đã ghi. Với lab một replica và đã xác nhận đúng topology, khôi phục từng controller về một replica; với topology khác, dùng số đã ghi trong hồ sơ.

Kiểm tra self Application diff trước khi sync. Bảo đảm image live trở lại baseline và việc render repo hoạt động. Sau đó thực hiện một thay đổi ConfigMap lab ít ảnh hưởng, đi qua review/revision/sync, để chứng minh hệ thống không chỉ có Pod Running mà còn triển khai được.

Đo thời gian từ phát hiện lỗi tới runtime truy cập được và tới khi một sync kiểm chứng thành công. Hai mốc này có thể khác nhau. Lưu bằng chứng về bước nào còn phụ thuộc Git, registry, secret provider hoặc người cấp quyền ngoài dự kiến.

Một diễn tập tiếp theo có thể kiểm tra SSO lỗi hoặc mất repo credential, nhưng nên tách kịch bản để xác định rõ nguyên nhân và phương án. Không tạo nhiều lỗi cùng lúc trước khi từng đường phục hồi riêng đã được hiểu.

## 14. Tiêu chí vận hành và những điểm dễ làm mất đường phục hồi

| Vấn đề | Hệ quả | Cách kiểm chứng thiết kế |
|---|---|---|
| Chỉ lưu cấu hình Git, không có credential/key phục hồi | Đọc được YAML nhưng không lấy được repo/cluster/secret | Thử lấy credential bằng đường đã định trong diễn tập |
| Artifact tải từ một ref thay đổi | Bản phục hồi không còn trùng bản từng chạy tốt | Gắn version, commit và checksum, lưu bản đã kiểm chứng |
| Backup ở sai namespace hoặc thiếu phạm vi | Import thành công nhưng thiếu ứng dụng/cấu hình | Đối chiếu inventory và diễn tập khôi phục |
| Bật controller ngay sau import | Có thể tự sync/prune desired state cũ chưa review | Dùng paused artifact, kiểm tra policy trước resume |
| Self-heal hoặc nguồn cha vẫn ghi cấu hình lỗi | Patch khẩn cấp bị ghi lại | Kiểm soát mọi nguồn sở hữu trước sửa trực tiếp |
| Coi image rollback là đủ | CRD/config/field ownership vẫn không tương thích | Phục hồi theo bộ phiên bản và hướng dẫn đã thử |
| Dùng một tài khoản SSO duy nhất cho mọi đường | Mất truy cập khi IdP hoặc cấu hình SSO hỏng | Có cơ chế quyền phục hồi độc lập được giao rõ |
| Xóa namespace/CRD để cài lại | Có thể mất cấu hình và credential quan trọng | Ưu tiên sửa/apply có kiểm soát, phân loại sự cố trước |
| Backup chưa từng được import | Không biết tương thích hoặc thiếu dữ liệu | Diễn tập restore và một lần sync kiểm chứng |

Đặt mục tiêu thời gian phục hồi và mức mất cấu hình chấp nhận được theo nhu cầu tổ chức. Ví dụ “phục hồi lớp điều khiển trong 30 phút, backup dữ liệu quản lý tối đa cách 24 giờ” chỉ là mục tiêu minh họa; phải được đo bằng diễn tập, không suy ra từ việc có file backup hằng ngày.

Tài liệu/runbook cần chỉ rõ người được giao quyền, nơi lấy artifact, cách giải mã backup, topology/replica, nguồn credential, bước kiểm tra trước resume và cách đưa thay đổi khẩn cấp trở lại nguồn Git. Nếu đã direct apply sửa runtime, phải cập nhật hoặc chọn lại desired source phù hợp trước khi trả quyền cho self-heal.

Một bootstrap tự quản lý đạt yêu cầu khi cài đặt ban đầu tái tạo được, ownership không chồng chéo, một thay đổi Git được triển khai đúng, backup khôi phục được và đường sửa độc lập hoạt động khi chính Argo CD đang lỗi. Khi đó tự quản lý giúp vận hành nhất quán mà vẫn giữ khả năng phục hồi từ bên ngoài vòng đối soát của nó.