# Chọn repository, revision, đường dẫn và namespace đích

## Mục tiêu bài học

Sau bài này, bạn có thể chọn đúng nguồn cấu hình và đích cho một Application đầu tiên, giải thích ý nghĩa của repository/revision/path/namespace và kiểm chứng rằng các lựa chọn đó tạo ra đúng tập manifest trước khi triển khai.

Bài thuộc chương **Ứng dụng đầu tiên** của module `DEVOPS_ARGO_CD`. Mục tiêu là nối trạng thái mong muốn trong Git với đúng môi trường Kubernetes, làm nền tảng cho thao tác tạo Application, xem diff và sync ở các bài tiếp theo.

## 1. Một Application cần chọn đủ nguồn và đích

Hãy bắt đầu bằng bộ thông tin:

```text
Nguồn: repository + revision + path + thiết lập render nếu có
Đích:  cluster + namespace
Quyền: project và danh tính triển khai phù hợp
```

| Câu hỏi | Field thường đọc trong Application |
| --- | --- |
| Đọc cấu hình từ đâu? | `spec.source.repoURL` |
| Đọc phiên bản nào? | `spec.source.targetRevision` |
| Đọc thư mục nào? | `spec.source.path` với nguồn Git |
| Gửi tài nguyên tới cluster nào? | `spec.destination.server` hoặc `name` |
| Dùng namespace đích nào? | `spec.destination.namespace` |
| Application thuộc phạm vi quyền nào? | `spec.project` |

Các field được mô tả trong [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

```mermaid
flowchart LR
    R[Repository] --> V[Revision được chọn]
    V --> P[Path và công cụ render]
    P --> M[Manifest mong muốn]
    M --> C[Cluster đích]
    C --> N[Namespace và tài nguyên được quản lý]
```

Mỗi bước đều có thể đúng cú pháp nhưng sai ý định. Ví dụ, repository hợp lệ nhưng chọn overlay prod cho Application dev vẫn có thể render thành công. Vì vậy cần kiểm tra ý nghĩa của toàn bộ bộ thông tin, không chỉ việc UI chấp nhận tạo Application.

## 2. Chọn repository chứa cấu hình triển khai

Argo CD cần nguồn có manifest hoặc cấu hình có thể render thành tài nguyên Kubernetes. Repository mã ứng dụng chưa chắc có nội dung triển khai phù hợp.

Ví dụ cấu trúc:

```text
catalog-deploy/
├── apps/
│   └── catalog/
│       ├── base/
│       └── overlays/
│           ├── dev/
│           └── prod/
└── docs/
```

Nếu Application dev cần overlay dev, repository là nơi chứa toàn bộ cây trên; path sẽ chọn riêng `apps/catalog/overlays/dev`.

### Repository URL không phải URL xem file

Một URL clone Git có dạng:

```text
https://git.example.com/platform/catalog-deploy.git
```

URL trên trình duyệt như sau thường không phải giá trị repoURL cần dùng:

```text
https://git.example.com/platform/catalog-deploy/blob/main/apps/catalog/deployment.yaml
```

Nhánh và thư mục cần được đưa vào những field riêng. Tách các phần này giúp Argo CD resolve revision và lấy nguồn đúng cách.

### Public và private cần điều kiện truy cập khác nhau

Repository public có thể thuận tiện cho bài đầu vì giảm số biến liên quan đến credential. Repository private cần cấu hình xác thực, trust và quyền đọc thích hợp trong Argo CD. Credential Git của laptop không tự được chuyển vào Pod repo-server. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Cần xác nhận:

- Repository đúng tổ chức và mục đích lab.
- Argo CD được phép đọc nguồn đó.
- URL, giao thức HTTPS/SSH và cấu hình trust phù hợp.
- Người review biết thư mục này có thể tạo ra những loại tài nguyên nào.

AppProject còn có thể giới hạn repository được dùng. Đọc được Git không có nghĩa project sẽ cho phép Application sử dụng nguồn đó. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

## 3. Chọn revision theo cách bạn muốn thay đổi được đưa vào

Với nguồn Git, `targetRevision` chọn Git reference. Những lựa chọn cơ bản:

| Lựa chọn | Ví dụ | Hành vi cần hiểu |
| --- | --- | --- |
| Nhánh | `main` | Đích có thể thay đổi khi đầu nhánh thay đổi |
| Symbolic reference | `HEAD` | Resolve theo reference tương ứng của repository |
| Tag | `release-1.4.2` | Dùng commit mà tag trỏ tới; độ ổn định phụ thuộc chính sách tag |
| Commit SHA | Một SHA đầy đủ đã xác minh | Chọn một phiên bản cấu hình cụ thể |

Argo CD hỗ trợ theo dõi nhánh/tag và pin commit. Khi pin commit, thay đổi trên nhánh không tự làm Application chuyển sang commit mới; cần cập nhật revision được chọn. Các tham số override vẫn phải được tính vào đầu vào cấu hình. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

### Theo dõi nhánh

```yaml
targetRevision: main
```

Phù hợp khi quy trình đã định nghĩa rằng commit được merge vào `main` trở thành trạng thái mong muốn cho Application đó. Cần kiểm tra nhánh thật sự tồn tại, không mặc định mọi repository đều dùng tên `main`.

### Pin commit

```yaml
# Thay bằng SHA thực tế đã kiểm tra; đây là giá trị mô tả
# targetRevision: <FULL_COMMIT_SHA>
```

Pin giúp một lần thực hành tái hiện cùng phiên bản source. Nó không khóa mọi đầu vào bên ngoài: tag image có thể đổi nội dung, remote base có thể di động hoặc values có thể bị override ở nơi khác.

Tag Git cũng có thể bị di chuyển nếu phía quản lý cho phép. Nếu cần danh tính chặt chẽ, commit SHA cùng chính sách artifact bất biến cung cấp cơ sở rõ ràng hơn.

### Revision Git khác phiên bản image

```text
targetRevision: main
image: registry.example.com/catalog-api:1.4.2
```

Hai giá trị trên chọn hai thứ khác nhau. Argo CD có thể theo dõi `main` nhưng manifest ở đó vẫn yêu cầu image `1.4.2`. Một image mới xuất hiện trong registry không tự thay đổi Git hoặc Application.

Khi nhánh và tag có cùng tên, nên dùng reference rõ ràng theo chiến lược của repository, hoặc pin commit đã resolve, để tránh đọc nhầm nguồn.

## 4. Chọn path theo loại cấu hình thực tế

Với nguồn Git, `path` là thư mục tương đối từ gốc repository tại revision đã chọn.

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
```

Path không phải đường dẫn ổ đĩa trên laptop và không phải tên namespace. Thư mục phải tồn tại ở đúng revision, không chỉ tồn tại trong working tree local chưa commit.

| Loại cấu hình | Nên chọn path tới đâu? | Điều cần kiểm tra |
| --- | --- | --- |
| YAML trực tiếp | Thư mục chứa tập manifest cần quản lý | Tập file được đọc, bao gồm/loại trừ và recursion |
| Kustomize | Overlay của môi trường | `kustomization.yaml`, base và patches liên quan |
| Helm chart trong Git | Thư mục chart | `Chart.yaml`, values và dependency |

Argo CD có thể nhận diện Helm từ `Chart.yaml`, Kustomize từ file kustomization phù hợp và nếu không thì có thể xử lý như directory. Cấu hình source rõ ràng có thể tác động cách nhận diện. [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/).

### Với YAML trực tiếp

Directory application mặc định đọc file ngay trong path được cấu hình; không mặc nhiên thu toàn bộ thư mục con. Khi cần recursion, phải chọn rõ tùy chọn và kiểm tra phạm vi của nó. [Directory Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: manifests/dev
  directory:
    recurse: true
```

Đây là trích đoạn minh họa. Bật recurse vào một cây lớn có thể đưa thêm manifest ngoài dự định vào cùng Application. Nếu path chứa Helm/Kustomize, đừng ép directory để cố đọc template chưa render.

### Với Kustomize

Chọn `apps/catalog/overlays/dev`, không chọn base chung chỉ vì file Deployment ở đó. Overlay mới thể hiện namespace, replica, image hoặc cấu hình của môi trường dev sau biến đổi.

### Với Helm repository

Chart nằm trong Git và chart lấy từ Helm repository là hai dạng source khác nhau. Với chart từ Helm repository, Application dùng `chart` và `targetRevision` chọn phiên bản chart; không đọc `path` theo nghĩa thư mục Git. [Tham chiếu source trong Application](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 5. Chọn cluster trước khi chọn namespace

Namespace chỉ có ý nghĩa khi đã biết cluster nào. Hai cluster có thể cùng chứa namespace `demo-app` nhưng có những workload hoàn toàn độc lập.

Triển khai vào chính cluster nơi Argo CD đang chạy có thể dùng:

```yaml
destination:
  server: https://kubernetes.default.svc
  namespace: demo-app
```

Địa chỉ này là cluster nội bộ của instance Argo CD, không phải cluster đang được chọn trên laptop. Với cluster ngoài, phải có bản ghi và thông tin truy cập thích hợp trong Argo CD. [Chọn cluster triển khai](https://argo-cd.readthedocs.io/en/stable/getting_started/).

Có thể tham chiếu một cluster đã đăng ký theo tên:

```yaml
destination:
  name: dev-east
  namespace: demo-app
```

Chọn một trong hai field `name` hoặc `server`. Tên `dev-east` phải khớp bản ghi của instance Argo CD, không mặc định trùng kubeconfig context.

Một số lệnh quan sát:

```bash
argocd cluster list
kubectl config get-contexts
```

Danh sách đầu thuộc Argo CD; danh sách sau thuộc cấu hình client Kubernetes. Đừng ghép giá trị chỉ vì tên trông giống nhau.

## 6. Chọn namespace đích và xác định ai tạo nó

Namespace của Application khác namespace workload:

```yaml
metadata:
  namespace: argocd
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: guestbook-lab
```

- `argocd` là nơi chứa Application trong ví dụ cài đặt thông dụng.
- `guestbook-lab` là nơi workload dự kiến được triển khai.

Có ba cách thường dùng để namespace đích tồn tại:

| Cách | Trách nhiệm |
| --- | --- |
| Namespace được chuẩn bị trước | Người vận hành hoặc lớp platform tạo |
| Có manifest Namespace được quản lý | Nguồn khai báo quản lý vòng đời namespace |
| `CreateNamespace=true` | Application tạo destination namespace khi sync nếu chưa có, với quyền phù hợp |

Nếu chuẩn bị trước cho lab cùng cluster:

```bash
kubectl --context kind-argocd-lab get namespace guestbook-lab
kubectl --context kind-argocd-lab create namespace guestbook-lab
```

Chỉ chạy lệnh tạo khi namespace chưa tồn tại. Nếu dùng cluster đích khác, phải dùng context của cluster đích để kiểm tra và tạo, không phải mặc định context cluster quản lý.

Ví dụ tùy chọn tạo namespace qua sync:

```yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: guestbook-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Tùy chọn này áp dụng cho namespace được nêu trong destination và vẫn cần quyền. Nó không tự tạo mọi namespace xuất hiện tùy ý trong các manifest con. [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

### Namespace trong manifest phải thống nhất với ý định

Nếu manifest đã ghi rõ `metadata.namespace: prod`, destination `guestbook-lab` không phải cơ chế chuyển tất cả chúng sang lab. Hãy xem manifest sau render và bảo đảm namespace phù hợp hoặc được bỏ trống để dùng destination theo cách dự định.

Tài nguyên cluster scoped như CRD hoặc ClusterRole không bị giới hạn vào namespace chỉ vì Application có destination namespace. Nếu bài đầu chỉ cần Deployment và Service, hãy kiểm tra source không sinh thêm những loại tài nguyên ngoài dự kiến.

## 7. Ví dụ bộ lựa chọn cho ứng dụng đầu tiên

Tài liệu Argo CD dùng repository ví dụ có thư mục `guestbook` để minh họa. Có thể dùng nó trong lab khi đã kiểm tra manifest và tính tương thích của image với kiến trúc node. [Ứng dụng mẫu trong Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/).

| Trường | Lựa chọn minh họa | Lý do |
| --- | --- | --- |
| Tên Application | `guestbook-lab` | Phân biệt với các môi trường khác |
| Project | `default` trong lab đã kiểm tra quyền | Tập trung vào luồng nguồn/đích ban đầu |
| Repository | `https://github.com/argoproj/argocd-example-apps.git` | Nguồn ví dụ chính thức được tài liệu sử dụng |
| Revision | `HEAD` cho luồng bắt đầu | Dễ làm theo; cần ghi nhận commit đã resolve |
| Path | `guestbook` | Chọn riêng tập manifest mẫu |
| Cluster | `https://kubernetes.default.svc` | Dùng cùng cluster lab |
| Namespace | `guestbook-lab` đã chuẩn bị | Tách workload khỏi namespace quản lý |
| Sync policy | Manual | Kiểm tra manifest/diff trước khi sync lần đầu |

Một Application thể hiện bộ lựa chọn đó:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: guestbook-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/argoproj/argocd-example-apps.git
    targetRevision: HEAD
    path: guestbook
  destination:
    server: https://kubernetes.default.svc
    namespace: guestbook-lab
  syncPolicy: {}
```

Mẫu dùng để đọc các quyết định trong cùng một chỗ; bước tạo Application và sync phải được thực hiện theo quy trình bài thực hành. Nếu `default` đã bị giới hạn trong môi trường của bạn, chọn project lab được cấp phép thay vì thay đổi quyền project chỉ để mẫu chạy được.

`HEAD` là lựa chọn di động. Muốn cố định lần thực hành, resolve một commit thực tế đã kiểm tra và dùng SHA đó. Không sao chép một chuỗi SHA ngẫu nhiên hoặc giá trị ví dụ không tồn tại.

## 8. Kiểm tra source trước và sau khi tạo Application

Nếu có Git local, có thể xem remote references hoặc clone repository để đọc dữ liệu:

```bash
git ls-remote https://github.com/argoproj/argocd-example-apps.git HEAD
git clone https://github.com/argoproj/argocd-example-apps.git
git -C argocd-example-apps rev-parse HEAD
git -C argocd-example-apps ls-tree --name-only HEAD guestbook
```

Lệnh clone tạo một bản sao local trong thư mục đang làm việc; chọn nơi phù hợp cho bài lab. Kết quả chỉ xác nhận môi trường client. Argo CD vẫn cần tự truy cập source từ môi trường của nó.

Đọc các tài nguyên dưới path đã chọn. Nếu dùng Kustomize hoặc Helm, xem cả đầu vào phụ và kết quả render với công cụ phù hợp. Xác định tên, namespace, image, Service type và các tài nguyên có ảnh hưởng ngoài namespace.

Sau khi Application đã tồn tại, có thể quan sát:

```bash
argocd app get guestbook-lab
argocd app manifests guestbook-lab
argocd app diff guestbook-lab
```

`argocd app manifests` giúp xem manifest của Application. Xem manifest sau render là cách kiểm tra đầu vào mà Argo CD thực sự sử dụng, thay vì chỉ dựa vào file trên laptop. [Lệnh app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Cần kiểm tra:

- Source URL/path có đúng như đã chọn không?
- Revision mong muốn và commit thực tế được resolve là gì?
- Kết quả render có đúng các đối tượng dự kiến không?
- Namespace cuối cùng có phù hợp không?
- Diff có bao gồm tài nguyên bất ngờ hoặc va chạm với ứng dụng khác không?

Nếu manual sync chưa được thực hiện và workload chưa tồn tại, Application có thể báo `OutOfSync`/`Missing`. Điều đó khác với lỗi không lấy được source hoặc không render được manifest.

## 9. Khi điền UI, ánh xạ trường về YAML

Tên và bố cục UI có thể thay đổi theo phiên bản, nhưng ý nghĩa cần đối chiếu vẫn là:

| Nhóm trên UI | Thông tin cần chọn |
| --- | --- |
| General | Application name, project, sync policy |
| Source | Repository URL, revision, path và công cụ/cấu hình liên quan |
| Destination | Cluster và namespace |

Trước khi tạo, xem cấu hình đã nhập và xác nhận các giá trị tương ứng với `spec.source` và `spec.destination`. Đừng chọn namespace quản lý `argocd` chỉ vì nó đang xuất hiện sẵn trong terminal.

Nếu UI tự nhận diện công cụ khác kỳ vọng, kiểm tra nội dung path và các trường source đã đặt rõ. Ví dụ, đường dẫn chart cần được render bằng Helm; đọc nó như YAML trực tiếp có thể làm template không hợp lệ.

Các giá trị do UI gợi ý không thay thế quyết định của bạn về nguồn và môi trường. Một danh sách path có thể chứa cả dev và prod, nhưng quyền chọn không đồng nghĩa mọi path đều phù hợp bài lab hiện tại.

## 10. Những thay đổi tưởng nhỏ có thể đổi phạm vi triển khai

| Thay đổi | Tác động cần dự đoán |
| --- | --- |
| `main` thành một commit SHA | Ngừng theo các commit tiếp theo của nhánh cho đến khi revision đổi |
| Path từ overlay dev sang prod | Có thể đổi image, replica, Secret reference và tài nguyên |
| Path từ một thư mục con lên gốc | Có thể đọc sai công cụ hoặc mở rộng tập manifest |
| Bật directory recurse | Có thể đưa thêm tài nguyên trong thư mục con vào Application |
| Đổi destination cluster | Đổi Kubernetes API nơi sẽ áp dụng tài nguyên |
| Đổi namespace | Đổi danh tính của nhiều tài nguyên có namespace, không chỉ vị trí hiển thị |

Đổi cluster hoặc namespace của một Application đã quản lý tài nguyên cần được lập kế hoạch vòng đời riêng. Không nên coi đây như đổi tên một thư mục trên máy; còn phải xử lý tài nguyên cũ, ownership và dữ liệu liên quan theo chính sách.

## 11. Chẩn đoán theo từng lựa chọn

| Hiện tượng | Kiểm tra trước |
| --- | --- |
| Repository không kết nối được | URL clone, network, credentials và trust của Argo CD |
| Không tìm thấy revision | Reference có tồn tại và có quyền đọc không? |
| Path không tồn tại | Path tại đúng revision, chữ hoa/thường, dữ liệu đã commit chưa? |
| Render sai môi trường | Có trỏ đúng overlay/values và override không? |
| Không thấy file trong thư mục con | Source type và tùy chọn recursion |
| Destination không được phép | AppProject, cluster registration và phạm vi quyền |
| Namespace not found khi sync | Namespace đã được chuẩn bị hoặc có CreateNamespace phù hợp chưa? |
| Tài nguyên xuất hiện ngoài namespace dự kiến | Namespace rõ trong manifest và các tài nguyên cluster scoped |
| Registry có image mới nhưng Application vẫn khớp | Manifest/revision được chọn đã thay tham chiếu image chưa? |

Một lỗi `Forbidden` không được giải quyết bằng cách chọn bừa project quyền rộng. Cần xác định lớp chính sách nào từ chối và yêu cầu nguồn/đích có thuộc phạm vi đã được cấp hay không.

## 12. Bài tập quyết định nguồn và đích

Giả sử repository `catalog-deploy` có hai overlay dev/prod ở nhánh `main`. Application dev đang theo commit A, trong khi thay đổi mới chỉ tồn tại local hoặc ở nhánh feature. Namespace dev có ở cluster `lab`, còn máy người dùng đang chọn context `prod-admin`.

1. Vì sao thay đổi local chưa thể xuất hiện trong manifest do Argo CD đọc?
2. Nếu pin commit A, merge commit B vào main có tự cập nhật Application không?
3. Tên path chứa chữ `dev` có tự bảo đảm destination là cluster lab không?
4. Chạy `kubectl create namespace` bằng context hiện tại có thể tạo namespace ở đâu?
5. Cần kiểm tra gì nếu overlay dev vẫn sinh `metadata.namespace: prod`?

Gợi ý: source phải có ở remote/revision được theo dõi; pin commit cần được cập nhật; source và destination là các lựa chọn riêng; context điều khiển client Kubernetes; kết quả render và namespace phải được review trước sync.

Hoàn thành bài khi bạn mô tả được chính xác **đọc repository nào, tại revision nào, từ path nào, tạo manifest gì và đưa tới cluster/namespace nào**. Bộ lựa chọn rõ ràng này giúp các bước tạo Application và sync trở nên dễ kiểm chứng.