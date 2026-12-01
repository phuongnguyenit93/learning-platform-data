# Thiết lập quy ước tên, nhãn, người sở hữu và hướng dẫn vận hành

Một repo GitOps dễ vận hành cần giúp người đọc trả lời nhanh: đây là ứng dụng nào, chạy ở môi trường và cluster nào, ai chịu trách nhiệm, cấu hình thật nằm ở đâu và khi có sự cố phải làm gì. Tên, metadata, ownership và runbook cần nối được với nhau thay vì trở thành bốn danh sách độc lập.

Trong module **DEVOPS_ARGO_CD**, Git lưu trạng thái mong muốn và Argo CD đối soát với Kubernetes. Quy ước tốt giúp xem diff, chọn đúng Application, tìm workload và xử lý drift hoặc rollback đúng phạm vi. Nó cũng giúp một thay đổi tổ chức như chuyển owner không vô tình trở thành đổi tên resource hay thay selector đang chạy.

Bài học dùng dịch vụ `checkout`, môi trường `dev`, cluster ID `c001` và owner `team-checkout`. Prefix `platform.example.com/`, repo URL, nhóm GitHub và runbook URL chỉ là ví dụ; thay bằng các giá trị thuộc tổ chức trước khi áp dụng. Các giới hạn nội bộ đề xuất trong bài là lựa chọn thiết kế minh họa, không phải mọi giới hạn API đều giống nhau.

## 1. Bắt đầu từ bản ánh xạ định danh

Định nghĩa rõ những tên nào biểu diễn dịch vụ, những tên nào biểu diễn một lần triển khai và những tên nào là object quản lý.

| Khái niệm | Ví dụ | Vai trò |
|---|---|---|
| Service ID ổn định | `svc-0042` | Đối chiếu lâu dài qua catalog, repo và hệ thống vận hành |
| Service slug | `checkout` | Tên ngắn dễ đọc, dùng trong path và tên resource |
| Application Argo CD | `checkout-dev-c001` | Một cấu hình phân phối vào một môi trường/cluster cụ thể |
| AppProject | `team-checkout-dev` | Nhóm phạm vi repo/destination/resource và quyền Argo CD |
| Namespace workload | `checkout-dev` | Phạm vi resource namespaced ở cluster đích |
| Cluster ID | `c001` | Khóa đối chiếu cluster, không phải URL API |
| Owner team | `team-checkout` | Nhóm chịu trách nhiệm vận hành hiện tại |
| Runbook ID | `rb-checkout` | Tham chiếu tới hướng dẫn vận hành |

Service ID nên ổn định khi đổi người trực hoặc thay owner. Owner team không nên được nhúng vào mọi tên resource nếu nó có thể thay đổi thường xuyên. Tương tự, không thêm phiên bản ứng dụng vào tên Application chỉ để thể hiện release mới; revision/image/metadata phiên bản có nơi quản lý riêng.

Application name, namespace và cluster không phải cùng một định danh. Có thể có cùng namespace `checkout-dev` ở hai cluster khác nhau. Khi vận hành phải luôn đối chiếu cả cluster ID/server và namespace, không chọn đích chỉ theo một tên quen mắt.

## 2. Chọn mẫu tên ngắn, ổn định và có phạm vi duy nhất

Một mẫu đơn giản cho Application là `<service>-<environment>-<cluster-id>`:

```text
checkout-dev-c001
checkout-staging-c002
checkout-prod-c003
```

Mẫu AppProject có thể là `<team>-<environment>`; mẫu namespace có thể là `<service>-<environment>` khi mỗi dịch vụ có namespace riêng. Đây là các lựa chọn phải được tổ chức thống nhất, không phải công thức bắt buộc của Argo CD.

Quy ước nội bộ minh họa:

- Dùng chữ thường, số và dấu gạch nối cho slug tạo tên resource.
- Chọn một từ điển environment: `dev`, `staging`, `prod`; không trộn `production`, `prd` và `prod` tùy người viết.
- Giữ Application name trong một ngân sách ngắn, chẳng hạn tối đa 50 ký tự theo quy ước đội, rồi kiểm tra thêm giới hạn của các hệ thống tiêu thụ tên.
- Tên phải duy nhất trong phạm vi Argo CD instance và namespace đang sử dụng theo bản cài; với hệ thống nhiều instance, catalog phải có cả instance ID.
- Không dùng timestamp, ticket hay tên cá nhân như thành phần bắt buộc của tên vận hành ổn định.

Kiểm tra tên **sau render**. Helm chart có thể ghép release name vào tên workload; Kustomize có thể thêm prefix/suffix; ApplicationSet có thể ghép tên cluster và service. Từng phần ngắn không bảo đảm kết quả cuối hợp lệ hoặc không va chạm.

Đổi `metadata.name` của Application thường là tạo object mới và bỏ object cũ, không phải chỉ đổi dòng hiển thị. Nếu object cũ có finalizer hoặc nguồn cha bật prune, đổi tên có thể ảnh hưởng vòng đời workload. Đổi tên folder mà output vẫn giữ nguyên metadata.name lại có ý nghĩa khác; phải so sánh manifest kết quả trước khi quyết định.

## 3. Bộ nhãn bắt buộc nên nhỏ và có từ điển

Kubernetes có bộ nhãn khuyến nghị `app.kubernetes.io/*`. Có thể dùng chúng cùng prefix riêng cho dữ liệu tổ chức:

| Key | Ví dụ | Ý nghĩa |
|---|---|---|
| `app.kubernetes.io/name` | `checkout` | Tên ứng dụng/dịch vụ |
| `app.kubernetes.io/part-of` | `commerce` | Hệ thống lớn hơn mà dịch vụ thuộc về |
| `app.kubernetes.io/component` | `api` | Thành phần kiến trúc khi cần phân biệt |
| `app.kubernetes.io/version` | `1.4.2` | Phiên bản ứng dụng được khai báo theo quy trình release |
| `platform.example.com/service-id` | `svc-0042` | ID ổn định của dịch vụ |
| `platform.example.com/environment` | `dev` | Môi trường của lần triển khai |
| `platform.example.com/cluster-id` | `c001` | Cluster đích theo catalog |
| `platform.example.com/owner` | `team-checkout` | Owner vận hành hiện tại |

Không bắt mọi resource có mọi nhãn nếu ý nghĩa không phù hợp. Ví dụ version của một cấu hình nền tảng dùng chung có thể khác version dịch vụ; cluster-id trên Application chỉ là dữ liệu mong muốn cần đối chiếu với destination thật.

Nhãn phục vụ nhóm/chọn đối tượng nên có giá trị ngắn và ổn định. URL, email dài, nội dung hướng dẫn hoặc JSON không phù hợp làm label value. Kubernetes giới hạn cú pháp key/value; value tối đa 63 ký tự và có tập ký tự hợp lệ. Dùng chuỗi có dấu nháy cho giá trị giống boolean hoặc số trong YAML.

Các key chuẩn là khuyến nghị để liên thông công cụ, không tự tạo quyền hoặc tự làm cho ứng dụng trở thành Healthy. Xem [Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/) và [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Nên ghi rõ key nào bắt buộc trên Application, key nào bắt buộc trên workload và key nào chỉ có ở cấp catalog. Một bộ label tối thiểu được dùng nhất quán thường dễ vận hành hơn nhiều key không có nơi cập nhật đáng tin cậy.

## 4. Annotation dành cho liên kết và thông tin dài

Ví dụ metadata của một Application:

```yaml
metadata:
  name: checkout-dev-c001
  namespace: argocd
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    platform.example.com/service-id: svc-0042
    platform.example.com/environment: dev
    platform.example.com/cluster-id: c001
    platform.example.com/owner: team-checkout
  annotations:
    link.argocd.argoproj.io/runbook: https://ops.example.com/runbooks/checkout
    link.argocd.argoproj.io/dashboard: https://metrics.example.com/d/checkout
    platform.example.com/catalog-path: catalog/services/checkout.yaml
```

`link.argocd.argoproj.io/{name}` là cơ chế Argo CD dùng để hiển thị liên kết trên UI cho resource. Nó không kiểm tra nội dung runbook đã đúng hoặc người trực có quyền mở dashboard. Cần kiểm tra liên kết và quyền truy cập trong diễn tập vận hành. Xem [Annotations and Labels used by Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/annotations-and-labels/).

| Thông tin | Nơi phù hợp |
|---|---|
| Owner slug để lọc danh sách | Label |
| Link runbook/dashboard | Annotation |
| Mô tả dài về trách nhiệm hoặc phạm vi | Catalog hoặc tài liệu |
| Ticket của thay đổi hiện tại | PR/commit hoặc annotation nếu có quy ước |
| Password, token, private key | Hệ thống quản lý secret, không phải metadata |

Không đặt token truy cập trong query string của URL runbook/dashboard. Link vận hành nên chỉ tới một tài nguyên được hệ thống xác thực bảo vệ, không mang credential cho người mở link.

## 5. Metadata tổ chức khác resource tracking và ownerReference

Có nhiều loại “owner” cùng xuất hiện nhưng mang ý nghĩa khác:

| Cơ chế | Nó trả lời câu hỏi nào? |
|---|---|
| Label `platform.example.com/owner` | Nhóm nào chịu trách nhiệm vận hành? |
| CODEOWNERS | Nhóm/người nào được yêu cầu review path Git? |
| Argo CD tracking metadata | Application/instance nào theo dõi resource? |
| Kubernetes `ownerReferences` | Object nào là owner theo quan hệ controller/garbage collection? |
| Argo CD/Kubernetes RBAC | Ai thực sự được làm thao tác nào? |

Đổi owner label không chuyển Kubernetes ownership, không đổi quyền SSO và không tạo RoleBinding. Ngược lại, xóa ownerReference hoặc tracking metadata để “chuyển team” có thể ảnh hưởng vòng đời resource theo cách không liên quan đến sơ đồ tổ chức.

Argo CD có các phương thức tracking theo annotation hoặc label tùy cấu hình. Tài liệu hiện hành mô tả annotation tracking là mặc định, nhưng cần đọc cấu hình live và lịch sử nâng cấp của bản cài. Với label tracking, `app.kubernetes.io/instance` có thể xung đột với công cụ khác hoặc bị giới hạn độ dài.

Vì vậy không dùng nhãn instance làm owner team. Không sao chép thủ công `argocd.argoproj.io/tracking-id` từ resource khác vào template chung. Cũng không tự thêm/xóa tracking annotation để làm resource tree trông đúng mà chưa có kế hoạch chuyển quản lý. Xem [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Nếu nhiều Argo CD instance cùng truy cập một cluster, cần thiết kế phạm vi và cơ chế nhận diện instance phù hợp. Label có tên giống nhau không tự ngăn hai hệ thống quản lý cùng một resource.

## 6. Lưu nguồn quyết định owner trong catalog

Một hồ sơ dịch vụ có thể lưu dữ liệu tổ chức không nhạy cảm:

```yaml
schemaVersion: 1
service:
  id: svc-0042
  slug: checkout
  partOf: commerce
  owner: team-checkout
  escalationGroup: commerce-oncall
  runbookId: rb-checkout
  runbookPath: docs/runbooks/checkout.md
  runbookUrl: https://ops.example.com/runbooks/checkout
  deploymentInstances:
    - application: checkout-dev-c001
      argocdInstance: management-primary
      project: team-checkout-dev
      environment: dev
      clusterId: c001
      namespace: checkout-dev
      sourcePath: workloads/checkout/overlays/dev-c001
```

Đây là schema catalog minh họa, không phải Kubernetes custom resource được Argo CD tự hiểu. Không apply trực tiếp tài liệu này. Nếu muốn sinh Application/label từ catalog, phải có công cụ hoặc template được định nghĩa rõ; chỉ đặt file vào repo không tạo ra cơ chế đồng bộ.

Chọn catalog làm nơi quyết định ID/owner/runbook, rồi render metadata hoặc đối chiếu qua CI. Trong ví dụ của bài, các YAML được đối chiếu cùng hồ sơ; chúng không có một phép tự cập nhật ngầm khi file catalog đổi.

Owner nên là nhóm ổn định có cách tìm người trực, thay vì tên một cá nhân có thể nghỉ hoặc chuyển đội. `escalationGroup` phải ánh xạ tới nhóm liên hệ thật trong hệ thống nội bộ; nhãn chỉ ghi một slug không chứng minh có người đang trực.

Ghi rõ trách nhiệm của owner: tiếp nhận sự cố, review thay đổi thuộc phạm vi, xác nhận rollback/dữ liệu, duy trì runbook và phối hợp nền tảng khi lỗi vượt ranh giới. Nhóm nền tảng có thể sở hữu cluster/Argo CD mà không mặc nhiên sở hữu logic nghiệp vụ của mọi dịch vụ.

## 7. Tổ chức path và CODEOWNERS theo trách nhiệm thực tế

Ví dụ repo dùng cho bài học:

```text
platform-gitops/
├── .github/
│   └── CODEOWNERS
├── catalog/services/checkout.yaml
├── projects/team-checkout-dev.yaml
├── applications/checkout/dev-c001.yaml
├── workloads/checkout/
│   ├── base/
│   │   ├── kustomization.yaml
│   │   └── configmap.yaml
│   └── overlays/dev-c001/kustomization.yaml
└── docs/runbooks/checkout.md
```

Khi dùng GitHub, CODEOWNERS minh họa có thể là:

```text
* @example/platform
/workloads/checkout/ @example/checkout
/catalog/services/checkout.yaml @example/checkout @example/platform
/docs/runbooks/checkout.md @example/checkout @example/platform
/projects/ @example/platform
/applications/ @example/platform
/.github/CODEOWNERS @example/platform
```

Tên tổ chức/team phải được thay bằng team thật có quyền phù hợp. Các pattern cụ thể đặt sau pattern mặc định; GitHub sử dụng pattern khớp cuối. Bảo vệ chính CODEOWNERS để người sửa workload không đơn giản tự đổi người review cho thay đổi của mình.

CODEOWNERS tự động yêu cầu review không đồng nghĩa mọi PR bắt buộc có phê duyệt. Cần cấu hình quy tắc branch/ruleset tương ứng. Nhiều owner trên một dòng cũng không tự có nghĩa phải nhận đủ phê duyệt của **tất cả** các nhóm; nếu cần cả review ứng dụng lẫn nền tảng, thiết lập yêu cầu phê duyệt phù hợp và kiểm tra hành vi thật. Xem [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

Trong ví dụ, Application/AppProject do nền tảng review vì thay source, destination hay project có thể thay phạm vi phân phối. Team ứng dụng review workload và runbook. Đây là lựa chọn trách nhiệm cho repo này; tổ chức khác có thể phân chia khác nhưng vẫn phải kiểm soát các field có ảnh hưởng quyền.

Với nền tảng Git khác, dùng cơ chế ownership/review tương đương và kiểm tra cú pháp riêng, không sao chép CODEOWNERS GitHub rồi giả định mọi chi tiết giống nhau.

## 8. Gắn quy ước vào AppProject và Application thật

Project cho lab chỉ cần cho phép ConfigMap trong namespace ứng dụng. `projects/team-checkout-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-checkout-dev
  namespace: argocd
  labels:
    platform.example.com/owner: team-checkout
spec:
  sourceRepos:
    - https://git.example.com/platform/platform-gitops.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: checkout-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Owner label trên project dùng để tìm nhóm chịu trách nhiệm; quyền sử dụng project vẫn cần Argo CD RBAC, còn credential đích vẫn cần Kubernetes RBAC. Không gắn owner team rồi kết luận group cùng tên đã được phép sync.

`applications/checkout/dev-c001.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: checkout-dev-c001
  namespace: argocd
  labels:
    app.kubernetes.io/name: checkout
    app.kubernetes.io/part-of: commerce
    platform.example.com/service-id: svc-0042
    platform.example.com/environment: dev
    platform.example.com/cluster-id: c001
    platform.example.com/owner: team-checkout
  annotations:
    link.argocd.argoproj.io/runbook: https://ops.example.com/runbooks/checkout
    platform.example.com/catalog-path: catalog/services/checkout.yaml
spec:
  project: team-checkout-dev
  source:
    repoURL: https://git.example.com/platform/platform-gitops.git
    targetRevision: '<WORKLOAD_COMMIT_SHA>'
    path: workloads/checkout/overlays/dev-c001
  destination:
    server: https://kubernetes.default.svc
    namespace: checkout-dev
```

Thay SHA và URL bằng dữ liệu thực. Cluster `c001` trong lab được ánh xạ có chủ đích tới local cluster của Argo CD; nhãn cluster-id không tạo ra ánh xạ này và không tự đổi destination. Nếu dùng cluster từ xa, sửa server phù hợp ở project/Application rồi kiểm tra đăng ký và credential.

Application chưa bật automated sync để có thể kiểm tra diff trước khi triển khai. Runbook cần mô tả đúng policy thực tế; nếu sau này bật auto-sync, selfHeal hay prune, tài liệu phải được cập nhật cùng thay đổi đó.

Metadata trên Application CR không tự được copy xuống ConfigMap, Deployment hoặc Pod. Cần khai báo ở workload source hoặc công cụ render tương ứng; nếu không, tìm Application theo owner sẽ được nhưng tìm workload theo owner lại có thể không ra kết quả.

## 9. Đưa label xuống workload mà không sửa selector ngoài ý định

`workloads/checkout/base/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
data:
  releaseMarker: v1
```

`workloads/checkout/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

Overlay `workloads/checkout/overlays/dev-c001/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base
labels:
  - pairs:
      app.kubernetes.io/name: checkout
      app.kubernetes.io/part-of: commerce
      platform.example.com/service-id: svc-0042
      platform.example.com/environment: dev
      platform.example.com/cluster-id: c001
      platform.example.com/owner: team-checkout
    includeSelectors: false
    includeTemplates: true
```

Kiểm tra tính năng `labels` với phiên bản Kustomize mà repo-server thực dùng. Các cờ này giúp phân biệt nhãn trên metadata, Pod template và selector. Không đổi sang `commonLabels` hoặc bật `includeSelectors: true` chỉ để “nhãn xuất hiện ở khắp nơi”. Xem [Kustomize labels](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/labels/).

Với ConfigMap lab, các nhãn xuất hiện trên metadata. Nếu overlay áp dụng cho Deployment/StatefulSet, `includeTemplates: true` còn đưa nhãn vào Pod template. Thay owner lúc đó có thể tạo rollout Pod mới dù không sửa selector. Nếu không muốn owner thay đổi gây rollout, thiết kế nhóm owner label riêng với includeTemplates false hoặc giữ owner ở cấp resource/catalog; ghi rõ đánh đổi tìm kiếm Pod.

Deployment selector trong `apps/v1` không được thay sau khi tạo. Vì vậy không đặt owner team, phiên bản release hoặc lịch trực vào selector chỉ để tiện lọc. Dùng các key nhận diện ổn định phù hợp với workload và kiểm tra selector/Pod template sau render. Tham khảo [Deployment selector](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#label-selector-updates).

Cũng cần xem selector Service, NetworkPolicy, ApplicationSet hoặc RollingSync có dùng các nhãn đang sửa không. Một thay đổi owner/environment có thể làm thay tập đích hoặc cách điều phối nếu những hệ thống đó chọn theo chính nhãn này. Đừng coi mọi label đều chỉ mang tính trang trí.

## 10. Runbook phải đủ cụ thể để dùng trong sự cố

Một runbook có ích cần chỉ rõ identity của ứng dụng, nơi đọc desired state, ai có quyền hành động, cách phân loại lỗi và điều kiện xác nhận phục hồi. Không chỉ ghi “vào Argo CD rồi sync lại”.

Mẫu rút gọn cho `docs/runbooks/checkout.md`:

```markdown
# Checkout — hướng dẫn vận hành

Service ID: svc-0042
Owner: team-checkout
Escalation group: commerce-oncall
Application: checkout-dev-c001
AppProject: team-checkout-dev
Argo CD instance: management-primary
Cluster ID: c001
Namespace workload: checkout-dev
Desired source: workloads/checkout/overlays/dev-c001
Policy hiện tại: sync thủ công; kiểm tra policy live trước hành động

## Trước khi thao tác

Xác nhận cluster ID/server, namespace, Application và revision.
Dùng danh tính được giao quyền; không dán credential vào ticket hoặc chat.
Xác định nguồn đang sở hữu Application: file khai báo, root app hoặc ApplicationSet.

## Thu thập trạng thái

~~~bash
argocd app get checkout-dev-c001
argocd app diff checkout-dev-c001
argocd app resources checkout-dev-c001
kubectl --context management -n checkout-dev get configmap checkout-settings
~~~

## Phân loại lỗi

Render/source: kiểm tra repo, SHA, path và công cụ render.
Project/quyền: đọc lỗi repo/destination/kind, hoặc Forbidden từ API đích.
Drift: so desired/live và xác định thay đổi được phép hay ngoài kế hoạch.
Workload: với dịch vụ thật, kiểm tra health, event, probe và phụ thuộc.

## Triển khai hoặc khôi phục cấu hình

Chọn revision đã được owner xác nhận; cập nhật Git ở nguồn sở hữu.
Xem diff trước khi sync; kiểm tra prune và resource có dữ liệu.
Sync theo quyền được giao, rồi kiểm tra resource live và tín hiệu phục vụ.
Revert manifest không tự khôi phục database hoặc dữ liệu đã xóa.

## Khi không thể tiếp tục

Escalate tới commerce-oncall; lỗi cluster/Argo CD phối hợp nhóm nền tảng.
Ghi thời điểm, instance, Application, revision và lỗi không nhạy cảm.
Không gỡ finalizer hoặc mở quyền rộng chỉ để xóa trạng thái lỗi trên UI.

## Kết thúc

Xác nhận desired/live và tín hiệu ứng dụng phù hợp.
Đưa thay đổi khẩn cấp về Git, ghi ngoại lệ còn lại và cập nhật runbook nếu thiếu bước.
```

`management` trong mẫu là context đã được xác nhận cho cluster lab. Với production, runbook phải có ánh xạ context/server đáng tin cậy và quy trình kiểm tra, không dùng một tên context bất kỳ như bằng chứng đã chọn đúng cluster.

Runbook dịch vụ thật cần thêm health endpoint, dashboard, log/tracing, phụ thuộc dữ liệu, thời gian quan sát, người phê duyệt rollback và cách kiểm tra hậu quả nghiệp vụ. Không lấy phép đọc ConfigMap của lab làm tiêu chí một API đang phục vụ tốt.

Ghi rõ điều kiện dừng và escalation: lỗi RBAC, nguồn Git không rõ, diff có xóa dữ liệu hoặc thao tác vượt quyền được giao. Runbook nên giúp người trực biết khi nào đủ bằng chứng để hành động và khi nào cần phối hợp owner khác.

## 11. Quy tắc kiểm tra trước merge

Kiểm tra nên bao phủ cả schema lẫn ý nghĩa, dựa trên output render thay vì chỉ từng file base/overlay.

| Kiểm tra | Ví dụ lỗi cần phát hiện |
|---|---|
| Tên theo mẫu và duy nhất | Hai generator tạo cùng `checkout-dev-c001` |
| Nhãn bắt buộc có giá trị hợp lệ | Owner rỗng, environment viết `production` ngoài từ điển |
| Nhãn nhất quán với spec | Label dev nhưng destination là namespace prod |
| Catalog có owner thật | Owner slug không còn ánh xạ tới nhóm vận hành |
| Runbook tồn tại và liên kết dùng được | File bị đổi path, URL cũ hoặc quyền mở link thiếu |
| Render đúng phạm vi | Label transformer vô tình thêm owner vào selector |
| Review đúng chủ thể | Thay project/source/destination nhưng thiếu review nền tảng |
| Vòng đời được giải thích | Đổi tên Application kéo theo tạo/xóa ngoài dự định |

Từ gốc repo lab, có thể xem output Kustomize và kiểm tra schema với cluster dùng thử:

```bash
kubectl kustomize workloads/checkout/overlays/dev-c001
kubectl --context management apply --dry-run=server --validate=strict \
  -k workloads/checkout/overlays/dev-c001 -n checkout-dev
kubectl --context management apply --dry-run=server --validate=strict \
  -f applications/checkout/dev-c001.yaml
```

Namespace phải tồn tại để phép thử server-side phù hợp. Dry-run không thay thế kiểm tra Argo CD project policy, CODEOWNERS hoặc link runbook. Kết quả render hợp lệ cũng chưa chứng minh owner/catalog có ý nghĩa đúng.

Nếu CI đọc catalog để so owner, dùng schema rõ và báo lỗi cụ thể như “owner không có trong danh sách nhóm”, “Application name lệch với deployment instance”, “runbook path không tồn tại”. Tránh tự sửa metadata hàng loạt rồi merge mà không cho người review thấy ảnh hưởng.

Một ngoại lệ cần có lý do, owner, phạm vi và thời hạn xem lại. Nếu mọi ứng dụng cũ được miễn toàn bộ quy tắc vĩnh viễn, catalog sẽ tiếp tục không đủ tin cậy để vận hành.

## 12. Lab: kiểm tra metadata ở cả Application và resource live

Chuẩn bị cluster dùng thử c001 với Argo CD trong namespace `argocd`, namespace workload `checkout-dev`, repo/credential đọc được và quyền quản lý ConfigMap. Trong lab, context `management` trỏ chính cluster này.

```bash
kubectl --context management config current-context
kubectl --context management create namespace checkout-dev
```

Nếu namespace đã có, kiểm tra phạm vi rồi bỏ qua bước tạo. Commit workload/catalog/runbook trước, lấy SHA thực có output workload, rồi điền `targetRevision` của Application. Với monorepo, Application có thể pin một commit đã có workload mà không cần cùng file Application tự chứa SHA của chính commit đang được tạo.

Tạo project/Application từ các file đã chuẩn bị:

```bash
kubectl --context management apply -f projects/team-checkout-dev.yaml
kubectl --context management apply -f applications/checkout/dev-c001.yaml
argocd app diff checkout-dev-c001
argocd app sync checkout-dev-c001
argocd app wait checkout-dev-c001 --sync --timeout 120
```

Kiểm tra nhãn quản lý và nhãn workload bằng hai lệnh riêng:

```bash
kubectl --context management -n argocd get applications \
  -l platform.example.com/owner=team-checkout \
  -L platform.example.com/environment,platform.example.com/cluster-id
kubectl --context management -n checkout-dev get configmaps \
  -l platform.example.com/service-id=svc-0042 \
  -L platform.example.com/owner,platform.example.com/environment
```

Kỳ vọng Application `checkout-dev-c001` và ConfigMap `checkout-settings` đều có owner/environment/cluster-id theo quy ước. Đối chiếu Application destination thật với catalog; nhãn cluster-id giống nhau chưa đủ chứng minh đích đúng.

Mở liên kết runbook từ UI khi đã thay URL ví dụ bằng nơi xuất bản thực tế của tổ chức. Nếu tài liệu chỉ có trong repo, cần một đường truy cập ổn định được phép cho người trực; file đã tồn tại không tự làm URL `ops.example.com` hoạt động.

Ghi UID Application và ConfigMap trước bài chuyển owner ở phần sau. Bằng chứng này giúp phân biệt cập nhật metadata với xóa/tạo lại object cùng tên.

## 13. Chuyển owner hoặc đổi quy ước mà giữ rõ vòng đời

Giả sử dịch vụ chuyển từ `team-checkout` sang `team-commerce-runtime`. Không đổi Application name thành một tên mới chỉ vì team mới nhận quản lý. Service ID, deployment identity và destination có thể giữ nguyên nếu phạm vi triển khai không đổi.

Một thay đổi bàn giao nên gồm:

1. Owner mới xác nhận trách nhiệm, người trực và escalation route hoạt động.
2. Cập nhật catalog, label Application/AppProject/workload và link runbook khi cần.
3. Cập nhật CODEOWNERS, quyền Git và quy tắc review phù hợp.
4. Review riêng quyền Argo CD/SSO/Kubernetes nếu có chuyển quyền; owner label không tự thực hiện bước đó.
5. Render và xem diff selector/Pod template cùng các selector ApplicationSet liên quan.
6. Triển khai metadata, kiểm tra UID/resource, truy vấn theo owner mới và thử tìm runbook.
7. Thu hồi quyền owner cũ theo quyết định bàn giao, không xóa credential dùng chung ngoài phạm vi.

Trong repo lab, commit thay đổi label workload trước rồi cập nhật Application pin SHA mới, đồng thời đưa metadata/catalog về cùng owner. Sau sync, kiểm tra ConfigMap vẫn giữ UID cũ và label owner mới. Application CR cũng phải giữ UID khi chỉ cập nhật metadata/spec cùng tên/namespace.

Nếu workload là Deployment, label mới trong Pod template có thể gây rollout; kiểm tra đó có nằm trong thay đổi dự kiến không. Nếu owner nằm trong selector cũ, không áp một đổi label đại trà: cần kế hoạch chuyển selector/resource riêng, vì Deployment selector không thể cập nhật tại chỗ.

Với đổi tên dịch vụ hoặc cấu trúc repo, tách các việc: đổi path, đổi slug hiển thị, đổi resource name và chuyển ownership. Đổi path có thể làm Argo CD không render được nếu Application chưa cập nhật; đổi resource name có thể tạo/xóa; đổi tracking không đúng có thể gây quản lý chồng chéo. Mỗi việc cần diff và điều kiện kiểm chứng tương ứng.

Khi rollback một thay đổi metadata, xem cả quyền và owner thực tế đã bàn giao. Revert label không tự đưa trách nhiệm hoặc quyền truy cập của các team trở lại trạng thái trước.

## 14. Kiểm kê định kỳ và tiêu chí quy ước có ích

Tạo báo cáo từ Application và catalog để tìm owner thiếu, nhãn lệch hoặc runbook cũ. Chỉ đọc các field cần thiết, không xuất Cluster Secret credential để làm một báo cáo metadata.

Một truy vấn nhanh cho các Application thuộc hệ thống commerce:

```bash
kubectl --context management -n argocd get applications \
  -l app.kubernetes.io/part-of=commerce \
  -L platform.example.com/service-id,platform.example.com/owner,platform.example.com/environment,platform.example.com/cluster-id
```

Kết quả này chỉ gồm object đã có nhãn part-of; nó không phát hiện được những object bị thiếu chính nhãn dùng để lọc. Vì vậy cần đối chiếu thêm danh sách Application thuộc phạm vi và catalog chuẩn. Tài khoản bị giới hạn Argo CD RBAC cũng có thể chỉ nhìn thấy một phần inventory.

| Dấu hiệu | Điều cần sửa |
|---|---|
| Application có owner nhưng Pod/resource không có | Cơ chế render/lan truyền metadata chưa được định nghĩa |
| Link runbook mở được nhưng không chỉ đúng ứng dụng | Ánh xạ identity và nội dung runbook |
| Team owner không còn tồn tại | Catalog, escalation và quyền truy cập liên quan |
| Nhãn dev nhưng destination prod | Sai cấu hình có ảnh hưởng triển khai, cần xử lý theo phạm vi thực |
| Đổi owner làm sync lỗi immutable selector | Quy ước label đã đi vào selector; cần kế hoạch sửa thiết kế |
| CODEOWNERS có file nhưng PR bỏ qua review | Rule bảo vệ branch/ruleset hoặc ownership path chưa hiệu lực |
| Hai Application cùng trỏ một resource | Danh tính deployment, tracking và nguồn sở hữu cần được xác định |
| Resource tree đúng nhưng owner label sai | Tracking kỹ thuật không thay tính đúng đắn của catalog |

Quy ước được coi là dùng được khi người chưa quen dịch vụ vẫn tìm đúng Application, xác nhận đúng cluster/namespace, tìm được owner thật, mở được runbook và hiểu rõ bước triển khai/khôi phục trong phạm vi được giao. Việc kiểm tra nên được lặp lại khi có đổi owner, đổi repo, thêm cluster hoặc thay topology dịch vụ.

Một bộ quy ước nhỏ, được kiểm tra trên output render và gắn với trách nhiệm thật sẽ có giá trị lâu dài hơn một danh sách tên đẹp. Giữ danh tính ổn định, tách metadata mô tả khỏi quyền và tracking, rồi dùng lab cùng diễn tập vận hành để kiểm chứng rằng những thông tin đó giúp người trực hành động đúng.