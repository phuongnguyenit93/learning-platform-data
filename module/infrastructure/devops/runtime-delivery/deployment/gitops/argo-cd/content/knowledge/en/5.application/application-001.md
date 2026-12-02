# Cấu trúc metadata và spec của tài nguyên Application

`Application` là tài nguyên Kubernetes mà Argo CD dùng để khai báo một đơn vị phân phối: lấy manifest từ đâu, áp dụng đến đâu, thuộc phạm vi quản trị nào và đồng bộ theo chính sách nào. Đọc được cấu trúc này giúp bạn kiểm tra một ứng dụng trước khi triển khai, chuyển cấu hình từ UI/CLI sang Git và tìm đúng chỗ khi cấu hình bị từ chối.

Trong bài này, bạn sẽ đọc một Application dùng một nguồn Git, phân biệt metadata của Application với metadata của workload, rồi kiểm tra cấu hình qua API Kubernetes và Argo CD. Các ví dụ dành cho cluster lab; URL repository mẫu cần được thay bằng repository thực tế của bạn.

## 1. Application nằm ở đâu trong mô hình Kubernetes?

Application là một custom resource. Cài Argo CD cung cấp CRD tương ứng để Kubernetes API biết kiểu tài nguyên này; application controller mới thực hiện hành vi đối chiếu và đồng bộ. Chỉ có CRD mà không có controller hoạt động thì việc lưu được object chưa tạo ra vòng lặp phân phối.

Giống nhiều object Kubernetes khác, manifest có các phần chính:

| Phần | Câu hỏi cần trả lời |
| --- | --- |
| `apiVersion` | Object dùng nhóm và phiên bản API nào? |
| `kind` | Đây là loại tài nguyên gì? |
| `metadata` | Object mang tên gì, tồn tại ở namespace nào, có nhãn và chỉ dẫn nào? |
| `spec` | Người quản lý muốn Argo CD cấu hình ứng dụng thế nào? |
| `status` trên object đang chạy | Controller đang quan sát được gì? |

`spec` thể hiện ý định cấu hình, còn `status` phản ánh trạng thái được hệ thống quan sát. Không sửa `status.sync.status` thành `Synced` để triển khai ứng dụng; cần sửa nguồn cấu hình hoặc giải quyết nguyên nhân khiến controller chưa đạt trạng thái mong muốn. Quy ước spec/status thuộc mô hình object của Kubernetes. [Objects in Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/)

Đặc biệt, `spec` của Application **không phải** `spec` của Deployment. `replicas`, `containers`, image hay readiness probe nằm trong manifest workload hoặc đầu vào Helm/Kustomize tạo ra workload. Application chủ yếu chỉ tới nguồn và cấu hình quá trình phân phối các tài nguyên đó.

## 2. Một manifest để đọc từ trên xuống

Giả sử repository của bạn có thư mục `apps/first-web` chứa manifest Kubernetes thuần, không có manifest Namespace và các tài nguyên namespaced chưa khai báo `metadata.namespace`. Nhánh `main` đã được đẩy lên remote. Argo CD được cài trong namespace `argocd`, quản lý cluster lab tại chỗ và project `default` hiện cho phép nguồn, đích cùng các loại tài nguyên cần dùng.

Lưu cấu hình sau thành `application.yaml`, sau khi thay URL repository:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: first-web
  namespace: argocd
  labels:
    training.example.com/team: platform
    training.example.com/environment: lab
  annotations:
    training.example.com/purpose: "Thực hành đọc cấu trúc Application"
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/first-web
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Tên miền trong các key `training.example.com/...` là prefix minh họa để tổ chức nhãn riêng. URL có `your-org` là chỗ giữ chỗ, không phải repository mà bài học bảo đảm tồn tại. Ví dụ không khai báo automated sync: bạn có thể quan sát cấu hình và diff trước khi thực hiện sync thủ công.

Đọc cấu trúc theo một câu liền mạch: “Application `first-web` lưu tại `argocd`, thuộc project `default`, lấy thư mục `apps/first-web` trên nhánh `main` của repository, đưa workload tới namespace `gitops-demo` trên cluster tại chỗ, và được phép tạo namespace đích khi sync.” Cấu trúc trường được mô tả tại [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 3. `apiVersion`, `kind` và danh tính trong metadata

### 3.1. Phiên bản API khác phiên bản phần mềm

`argoproj.io/v1alpha1` xác định API dùng để biểu diễn Application. Nó không nói rằng bạn đang chạy Argo CD phiên bản `1.x`, cũng không phải phiên bản Kubernetes của cluster. Khi nâng cấp Argo CD, phải xem schema CRD và hướng dẫn phiên bản tương ứng; không tự đổi `apiVersion` theo số phiên bản phần mềm.

`kind: Application` phải khớp tài nguyên bạn muốn tạo. Một file trông giống Application nhưng ghi `kind: Deployment` sẽ được Kubernetes diễn giải theo một loại khác và không có các trường như `spec.source` của Argo CD.

### 3.2. `metadata.name` đặt tên cho Application

Trong ví dụ, danh tính bạn dùng để tìm object là Application tên `first-web` trong namespace `argocd`. Tên này giúp gọi đúng ứng dụng trong UI/CLI, nhưng không tự bắt mọi Deployment hay Service bên trong có cùng tên. Một Application có thể quản lý nhiều object với nhiều tên khác nhau.

Đổi tên trong file rồi apply không phải thao tác đổi tên object đang có; đó có thể tạo Application thứ hai. Nếu cả hai chỉ vào cùng manifest và đích, bạn có thể tạo xung đột quản lý tài nguyên. Trước khi đổi tên, phải có kế hoạch chuyển quyền quản lý và kiểm tra cách tài nguyên được theo dõi.

### 3.3. Hai namespace phục vụ hai vai trò

| Vị trí | Ý nghĩa trong ví dụ |
| --- | --- |
| `metadata.namespace: argocd` | Nơi lưu object Application trên cluster chứa control plane Argo CD |
| `spec.destination.namespace: gitops-demo` | Namespace đích cho workload được triển khai trên cluster đã chọn |

Hai namespace có thể nằm trên hai cluster khác nhau khi Argo CD quản lý cluster từ xa. Bạn chạy `kubectl -n argocd get application first-web` trên cluster chứa Argo CD để xem Application; còn kiểm tra Pod phải dùng context của cluster đích và namespace workload.

Argo CD có hỗ trợ Application ngoài namespace control plane khi được cấu hình. Tính năng này cần bật namespace cho các thành phần liên quan, quyền Kubernetes phù hợp và `sourceNamespaces` của AppProject cho phép namespace Application. Chỉ đổi `metadata.namespace` sang namespace của nhóm chưa đủ. `sourceNamespaces` ở đây nói về **nơi chứa Application**, không phải thư mục nguồn Git hay namespace workload. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/)

## 4. Labels, annotations và finalizers

### 4.1. Labels giúp chọn và nhóm Application

Các nhãn trong ví dụ cho phép tìm Application thuộc một nhóm hoặc môi trường:

```bash
kubectl -n argocd get applications.argoproj.io -l training.example.com/environment=lab
```

Label là dữ liệu dạng key/value có thể dùng trong selector. Đặt nhãn trên Application chỉ gắn nhãn cho object Application; nó không tự lan xuống Deployment, Pod hay Service mà nguồn tạo ra. Nếu cần nhãn trên workload, hãy khai báo ở manifest workload hoặc cấu hình bộ render tương ứng. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)

Ví dụ nhãn team có thể giúp lọc danh sách, nhưng không thay thế quyền trong AppProject hay RBAC. Người dùng tự đổi `training.example.com/team` không vì vậy có quyền triển khai tới namespace của nhóm khác.

### 4.2. Annotations lưu thông tin hoặc chỉ dẫn có ý nghĩa cụ thể

Annotation `training.example.com/purpose` trong ví dụ ghi chú mục đích. Kubernetes cho phép dùng annotations để gắn thông tin bổ sung; các công cụ có thể đọc những key mà chúng quy định. Một annotation tự đặt sẽ không tự tạo hành vi mới trong Argo CD. [Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/)

Cần xem annotation nằm trên Application hay trên resource con. Cùng ý định “đặt thứ tự” hoặc “thay đổi sync” nhưng đặt sai object có thể không tác động tới tài nguyên bạn muốn. Hãy tra đúng tài liệu cho từng key thay vì sao chép toàn bộ annotations của một object đang chạy.

### 4.3. Finalizer liên quan tới xóa cả tài nguyên được quản lý

Một cấu hình bạn có thể gặp là:

```yaml
metadata:
  name: first-web
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

Finalizer này cho phép Argo CD xử lý xóa dây chuyền tài nguyên ứng dụng khi Application bị xóa. Biến thể có hậu tố `/background` dùng chế độ background. Finalizer không có nghĩa là tự bật prune khi một file workload bị bỏ khỏi Git; hai cơ chế xảy ra ở hai tình huống khác nhau. CLI/UI cũng có lựa chọn cascade nên phải xem thao tác xóa cụ thể. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/)

Manifest lab chưa thêm finalizer để phần đọc cấu trúc không ngầm lựa chọn chính sách xóa. Khi review một Application thực tế, luôn đọc trường này cùng quy trình vòng đời của ứng dụng và tài nguyên có dữ liệu.

## 5. `spec.project`: gắn Application vào phạm vi quản trị

`project: default` tham chiếu đến một AppProject đã tồn tại. Nó không tạo project mới và không chọn một namespace mang tên `default`.

AppProject giới hạn các repository nguồn, cluster/namespace đích và loại tài nguyên được phép triển khai; project còn có thể định nghĩa role cho quyền ứng dụng. Bản cài đặt ban đầu có project `default` với quyền rộng, nhưng quản trị viên có thể đã thay đổi nó. Vì vậy không suy ra rằng mọi Application dùng `default` đều được phép triển khai. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Trong lab, dùng project sẵn có giúp tập trung đọc Application. Với nhóm làm việc thực tế, nên dùng project có nguồn và đích cụ thể. Cấu hình ứng dụng chỉ hợp lệ về cú pháp chưa đủ: repository cần được cho phép, destination cần được cho phép, danh tính của Argo CD trên cluster đích cần quyền Kubernetes, và người thao tác cần quyền thực hiện hành động trong Argo CD.

Một cách review hữu ích là đọc `project`, `source.repoURL` và `destination` cùng lúc. Nếu đổi source sang repository mới hoặc chuyển destination, hãy xem project có cho phép tổ hợp mới đó trước khi thử sync.

## 6. `spec.source`: mô tả đầu vào tạo manifest

### 6.1. Bộ ba repository, revision và path

Trong một nguồn Git:

| Trường | Cách đọc |
| --- | --- |
| `repoURL` | Repository chứa cấu hình ứng dụng |
| `targetRevision` | Ref hoặc revision Git cần lấy |
| `path` | Thư mục tính từ gốc repository ở revision đó |

`path: apps/first-web` không phải đường dẫn trên laptop, thư mục của Pod hay tên namespace. Nếu thư mục có trên máy nhưng chưa được commit và push tới revision đã chọn, repo-server chưa thể đọc được nó từ remote.

URL nguồn không phải chỗ nhúng password hoặc token. Với repository cần xác thực, cấu hình kết nối và credentials theo cơ chế repository của Argo CD. Khai báo Application chỉ tới một URL không tự cấp quyền đọc URL đó. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)

### 6.2. Revision theo nhánh và revision cố định

`targetRevision: main` theo dõi một nhánh có thể tiến tới commit mới. Tag tham chiếu một tên phiên bản, nhưng khả năng di chuyển tag còn phụ thuộc chính sách repository. Commit SHA xác định trực tiếp commit cần dùng. Những lựa chọn này tác động tới cách bạn xét duyệt thay đổi và truy vết bản triển khai. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/)

Ví dụ, đội lab chọn `main` để thấy commit mới sau khi push. Một môi trường cần kiểm soát đợt phát hành có thể cập nhật Application qua pull request sang SHA cụ thể. Dù chọn kiểu nào, luôn ghi lại revision thực tế khi kiểm chứng một lần triển khai; tên nhánh một mình chưa mô tả duy nhất nội dung ở mọi thời điểm.

### 6.3. Nguồn Git có thể cần bộ render khác nhau

Argo CD có thể phát hiện công cụ dựa trên nội dung thư mục, chẳng hạn Helm chart có `Chart.yaml`, Kustomize có file kustomization, hoặc thư mục manifest thuần. Cấu hình công cụ tường minh phải phù hợp với loại nguồn. Không thêm cả `helm`, `kustomize` và `directory` như các công tắc phải bật đồng thời. [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/)

Đối với directory thuần, cấu hình thêm có thể là:

```yaml
source:
  repoURL: https://github.com/your-org/gitops-demo.git
  targetRevision: main
  path: apps/first-web
  directory:
    recurse: true
```

Đây là phần `source` để thay cho phần tương ứng trong ví dụ, không phải một Application hoàn chỉnh. `recurse` yêu cầu đọc các thư mục con; không nên bật ở gốc repository chứa nhiều ứng dụng hay các file YAML phục vụ mục đích khác. Directory source còn hỗ trợ lọc include/exclude. [Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/)

### 6.4. Nhìn ra cấu trúc Helm và Kustomize

Với chart nằm trong Git, `path` chỉ tới thư mục chart và `source.helm` chứa cấu hình render. Với chart lấy trực tiếp từ Helm repository, dùng `chart` để chọn chart; `targetRevision` mang ý nghĩa phiên bản chart, và không dùng Git path để chọn chart. Argo CD sử dụng Helm để tạo manifest, còn vòng đời triển khai do Argo CD quản lý. [Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/)

Với Kustomize, `path` thường chỉ tới overlay của môi trường. `source.kustomize` chứa các tùy chỉnh được Argo CD hỗ trợ; chính file kustomization trong nguồn vẫn là đầu vào quan trọng. Chẳng hạn `source.kustomize.namespace` là đầu vào cho quá trình biến đổi namespace và cần được đọc cùng namespace đích. [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/)

Điểm cần giữ khi đọc Application: các trường con của source thay đổi **cách tạo manifest**. Kết quả render mới là cấu hình tài nguyên mà Argo CD đối chiếu với cluster.

### 6.5. `source` số ít và `sources` số nhiều

Application nhiều nguồn dùng `spec.sources`, là một danh sách các nguồn được kết hợp. Khi `sources` được khai báo, trường `source` số ít bị bỏ qua; đừng để cả hai rồi giả định chúng được cộng lại. Đây là cách kết hợp đầu vào cho một ứng dụng, không phải cách gom mọi ứng dụng độc lập vào một Application. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/)

Ví dụ hiện tại chỉ dùng `source`. Nếu sau này dùng chart từ một nơi và values từ Git khác, phải review đủ từng nguồn, revision và cơ chế tham chiếu values thay vì chỉ nhìn URL đầu tiên.

## 7. `spec.destination`: chọn cluster và namespace đích

`destination.server` là địa chỉ Kubernetes API dùng để xác định cluster đã được Argo CD biết tới. Giá trị `https://kubernetes.default.svc` chọn cluster tại chỗ theo cấu hình thông thường. Nó không phải địa chỉ UI Argo CD, không phải URL Service của ứng dụng và không phải địa chỉ Git.

Có thể chọn bằng tên cluster đã đăng ký qua `destination.name` thay cho `server`. Hai cách là lựa chọn thay thế; không khai báo cả hai để mong Argo CD kiểm tra chéo tên và URL. Kiểu dữ liệu chính thức mô tả destination cùng các trường cấu hình Application. [Application API types](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/pkg/apis/application/v1alpha1/types.go)

`destination.namespace` cung cấp namespace cho tài nguyên namespaced chưa có `metadata.namespace` trong manifest. Nó không tự ghi đè một namespace đã hiện diện, và không biến tài nguyên cluster-scoped như ClusterRole thành tài nguyên namespaced. Với Helm/Kustomize, phải kiểm tra đầu ra render vì bộ render có thể đã đặt namespace.

Trong ví dụ, `CreateNamespace=true` yêu cầu tạo namespace đích nếu chưa tồn tại khi sync. Namespace cần được ghi rõ trong `destination.namespace`; Argo CD vẫn cần quyền thực hiện thao tác đó. Một lựa chọn khác là cấp namespace trước qua quy trình nền tảng hoặc quản lý manifest Namespace riêng. Không suy ra “đã ghi destination namespace” đồng nghĩa namespace đã tồn tại ngay khi lưu Application. [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace)

Chuyển `destination` không phải thủ tục di chuyển dữ liệu. Ví dụ đổi `gitops-demo` sang `gitops-prod` không tự chuyển PVC, dữ liệu database, cấu hình DNS và luồng truy cập; đó là thay đổi đích cần được thiết kế như một đợt triển khai riêng.

## 8. `spec.syncPolicy`: chính sách nằm cạnh nguồn và đích

Trong manifest lab, `syncPolicy` chỉ có `syncOptions`; thiếu `automated` nghĩa là không bật automated sync. Controller vẫn có thể đọc nguồn, so sánh và báo khác biệt. Việc quan sát không đòi hỏi luôn bật quyền tự áp dụng thay đổi.

Một cấu hình automated thường gặp có dạng:

```yaml
syncPolicy:
  automated:
    enabled: true
    prune: false
    selfHeal: false
  syncOptions:
    - CreateNamespace=true
```

Đoạn này minh họa cấu trúc, không phải yêu cầu thay cấu hình lab ngay. `enabled` bật/tắt automated sync; `prune` liên quan việc xóa tài nguyên không còn được khai báo trong nguồn; `selfHeal` cho phép tự xử lý drift chỉ phát sinh phía cluster theo cơ chế automated sync. Các lựa chọn không đồng nghĩa với nhau. Đặc biệt, `automated: {}` có thể bật tự đồng bộ, nên không thêm object rỗng như một chỗ giữ chỗ vô hại. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

`syncOptions` là danh sách chuỗi `TênTùyChọn=giáTrị`, khác kiểu với các boolean bên trong `automated`. Những trường như retry hoặc ignoreDifferences cũng có vị trí và ý nghĩa riêng; hãy thêm khi có yêu cầu đã hiểu, thay vì sao chép mọi tùy chọn từ một manifest tham khảo.

## 9. Manifest khai báo khác bản xuất object đang chạy

Khi lấy Application bằng `kubectl ... -o yaml`, bạn thường thấy thêm `uid`, `resourceVersion`, `creationTimestamp`, `managedFields` và `status`. Đây không phải bộ trường cần chép nguyên vào file khai báo trong Git.

Một bản khai báo nên tập trung vào danh tính, metadata do bạn quản lý và spec mong muốn. Nếu xuất từ cluster để bắt đầu quản lý bằng Git, phải loại các trường runtime phù hợp và xác định ai đang quản lý từng phần. Với Application được ApplicationSet sinh ra, thay đổi spec trực tiếp còn có thể bị controller ApplicationSet đưa về template; nguồn sửa đúng thường là cấu hình sinh Application.

`status` có thể cho biết trạng thái sync, health, conditions, danh sách tài nguyên và kết quả operation. Các thông tin này giúp giải thích chuyện gì đang xảy ra, không phải đầu vào để yêu cầu ứng dụng healthy. Một Application vừa lưu thành công có thể vẫn báo lỗi nguồn hoặc chưa có workload do chưa sync.

Vì vậy cần đọc theo hai lượt: trước hết xem metadata/spec có đúng ý định, sau đó xem status có xác nhận controller đã xử lý được ý định ấy hay chỉ ra lỗi cần giải quyết.

## 10. Bài thực hành kiểm tra cấu trúc

### 10.1. Chuẩn bị đúng context và schema

Các lệnh Kubernetes dưới đây chạy với context của **cluster cài Argo CD**. Cần có quyền xem CRD, xem/tạo Application trong namespace lab và tài khoản Argo CD có quyền đọc ứng dụng.

```bash
kubectl config current-context
kubectl get crd applications.argoproj.io
kubectl explain application.spec --api-version=argoproj.io/v1alpha1
kubectl explain application.spec.source --api-version=argoproj.io/v1alpha1
```

Lệnh `explain` đọc schema mà API server đang công bố, nên hữu ích khi tài liệu bạn xem mới hơn CRD đã cài. Nếu API không nhận Application hoặc thiếu trường cần dùng, cần kiểm tra bộ cài và CRD của phiên bản đang vận hành trước.

### 10.2. Kiểm tra rồi lưu Application

Sau khi thay URL, xác nhận project và repository đã sẵn sàng, chạy:

```bash
kubectl apply --dry-run=server -f application.yaml
kubectl apply -f application.yaml
kubectl -n argocd get application first-web -o yaml
```

Server dry-run kiểm tra request với API server và các bước kiểm tra áp dụng tương ứng, nhưng không chạy toàn bộ vòng đối soát của Argo CD. Nó không chứng minh repository đọc được, path render được, quyền đích đủ hay workload hoạt động. Bước apply thật trong ví dụ chỉ lưu cấu hình manual Application, chưa phải lệnh sync workload.

### 10.3. Đọc lại qua Argo CD

Với CLI đã đăng nhập đúng server:

```bash
argocd app get first-web --app-namespace argocd --refresh
argocd app get first-web --app-namespace argocd -o yaml
```

`--refresh` yêu cầu làm mới việc quan sát; định dạng YAML giúp thấy đầy đủ các trường của Application. Đối chiếu project, repo, revision, path, destination và policy với file đã review. Sau đó đọc conditions cùng sync/health để hiểu kết quả xử lý. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

Nếu workload chưa tồn tại, `OutOfSync` trước lần sync đầu tiên có thể phù hợp với ý định manual. Nếu có lỗi repository, project hoặc render, cần giải quyết lỗi trước. Chỉ sau khi đã review manifest sinh ra và diff, bạn mới tiếp tục bước sync theo quy trình triển khai của lab.

## 11. Những nhầm lẫn cần nhận ra khi review

| Nhận định trong buổi review | Cách kiểm tra lại |
| --- | --- |
| “Namespace là `argocd` nên Pod cũng ở đó” | Đọc riêng metadata namespace và destination namespace |
| “Đặt tên Application `first-web` sẽ tạo Deployment cùng tên” | Xem tên trong manifest workload hoặc đầu ra render |
| “Repository có trên máy nên Argo CD đọc được” | Kiểm tra URL remote, revision đã push, path và quyền truy cập |
| “Project đúng tên là đã có toàn bộ quyền” | Xem giới hạn AppProject, quyền người dùng và quyền cluster đích |
| “Đã thêm labels vào Application là Pod có labels” | Kiểm tra metadata của workload được render |
| “Chỉ khai báo `destination.namespace` là tạo namespace” | Xem namespace có sẵn, manifest Namespace hoặc sync option phù hợp |
| “Apply Application trả thành công tức là đã chạy ứng dụng” | Đọc conditions, operation, sync, health rồi kiểm tra workload |
| “Thêm `source` bên cạnh `sources` để bổ sung một nguồn” | Chọn đúng mô hình nguồn; không trông đợi hai trường được cộng |
| “Đổi destination sẽ tự chuyển ứng dụng và dữ liệu” | Lập kế hoạch triển khai ở đích mới cùng xử lý dữ liệu, tài nguyên cũ |

Để tự kiểm tra, hãy trả lời bốn câu với chính file lab: object Application được lưu ở đâu; manifest lấy từ vị trí nào của revision nào; workload được gửi tới cluster/namespace nào; ai hoặc cơ chế nào được phép khởi động sync? Sau đó chỉ ra phần nào phải sửa nếu muốn đổi image và phần nào phải sửa nếu muốn đổi repository. Khi trả lời được bằng các trường cụ thể, bạn đã có nền tảng để đọc và review các Application dùng Helm, Kustomize hoặc nhiều nguồn phức tạp hơn.
