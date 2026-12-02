# Mối quan hệ giữa Git, manifest, Application và tài nguyên Kubernetes

## Mục tiêu bài học

Bài học giúp bạn lần theo một thay đổi từ commit Git đến tài nguyên đang chạy; phân biệt file cấu hình với đối tượng trong cluster; đọc vai trò của `Application`; xác định nguồn cần sửa khi cấu hình, kết quả render hoặc trạng thái thực tế không như dự định.

Đây là kiến thức nền của module `DEVOPS_ARGO_CD`: dùng Git làm nơi quản lý trạng thái mong muốn và dùng Argo CD đối soát, phân phối ứng dụng Kubernetes. Mô hình trong bài cũng hỗ trợ học ApplicationSet, Helm/Kustomize, drift và khôi phục cấu hình ở các bước tiếp theo.

## 1. Bốn khái niệm nằm ở những tầng khác nhau

| Khái niệm | Nó là gì? | Ví dụ |
| --- | --- | --- |
| Git | Hệ thống lưu và kiểm soát phiên bản của nguồn cấu hình | Repository triển khai với nhánh `main` và lịch sử commit |
| Manifest | Khai báo tài nguyên Kubernetes, trực tiếp hoặc được sinh ra từ cấu hình | Deployment và Service dạng YAML |
| Application | Đối tượng Argo CD nối nguồn cấu hình với một đích triển khai và chính sách | `catalog-dev` đọc overlay dev rồi quản lý tài nguyên ở namespace tương ứng |
| Tài nguyên live | Đối tượng đã tồn tại trong Kubernetes API | Deployment, Service, ReplicaSet và Pod thực tế |

`Application` cũng là một tài nguyên Kubernetes, nhưng thuộc API mở rộng của Argo CD. Vai trò của nó là khai báo cách quản lý một tập tài nguyên khác. File `application.yaml` lưu trong Git chỉ trở thành đối tượng Application có hiệu lực sau khi được tạo hoặc cập nhật trên cluster có Argo CD và CRD cần thiết. [Tham chiếu Application](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Ví dụ, repository có thể chứa cả file Application và cấu hình Deployment. Argo CD không tự biết toàn bộ nội dung của mọi repository: phải có một Application được đăng ký với nguồn, revision và đường dẫn cần xử lý.

## 2. Luồng dữ liệu từ Git đến workload

```mermaid
flowchart TD
    G[Git: repository và revision] --> S[Application chọn source và path]
    S --> R[Render YAML, Helm hoặc Kustomize]
    R --> D[Manifest mong muốn]
    D --> C[Argo CD so sánh và sync theo chính sách]
    L[Tài nguyên live trong Kubernetes API] --> C
    C -->|Tạo, cập nhật hoặc prune khi được cho phép| L
    L --> K[Controller Kubernetes]
    K --> W[ReplicaSet, Pod và trạng thái vận hành]
    W -->|Quan sát qua Kubernetes API| L
```

Có thể dùng mô hình tư duy sau:

```text
desired = Render(source tại revision, path, tham số, đầu vào phụ thuộc)
live    = Các tài nguyên thực tế được quan sát trong cluster đích
diff    = Khác biệt theo quy tắc so sánh của Argo CD
sync    = Đưa tài nguyên về desired theo chính sách và quyền được cấp
```

Đây là mô tả khái niệm, không phải công thức API. Bước render quyết định YAML cuối cùng được đối soát; việc chỉ mở một file đầu vào chưa đủ để kết luận chính xác những gì sẽ được triển khai.

Ví dụ, base khai báo một replica nhưng overlay dev sửa thành hai. Nếu Application trỏ đúng overlay, trạng thái đích là hai replica. Sửa base rồi chỉ nhìn base có thể khiến người vận hành hiểu sai cấu hình cuối cùng.

Argo CD cung cấp cơ chế render, so sánh và đồng bộ, còn controller Kubernetes thực hiện hành vi của từng loại tài nguyên. [Kiến trúc Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

## 3. Git xác định phiên bản nào của cấu hình?

Với nguồn Git, ba thông tin quan trọng là:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
```

- `repoURL` chọn repository.
- `targetRevision` chọn Git reference, chẳng hạn nhánh, tag hoặc commit.
- `path` chọn thư mục nguồn trong repository tại revision được chọn.

Nhánh `main` có thể tiếp tục nhận commit. Khi Application theo dõi nhánh này, phiên bản cấu hình đích có thể thay đổi theo nhánh. Nếu pin một commit SHA, thay đổi mới trên `main` không tự làm Application chuyển sang commit mới; cần cập nhật revision được theo dõi. Các tham số override của Application vẫn là đầu vào cần kiểm tra. [Chiến lược theo dõi revision](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

`targetRevision: main` không có nghĩa dùng image tag `main`. Revision Git chọn phiên bản cấu hình; trường `image` trong manifest chọn container image. Hai phiên bản có thể liên hệ qua quy trình CI nhưng không tự đồng nhất.

Ví dụ:

```text
Commit mã nguồn A → CI build image catalog-api:1.4.2
Commit cấu hình B → đổi manifest để dùng image catalog-api:1.4.2
Application      → theo dõi repository cấu hình ở commit B
```

CI build được image mới mà chưa cập nhật nguồn cấu hình thì trạng thái đích vẫn có thể giữ image cũ. Tương tự, push file lên nhánh feature không làm Application theo dõi `main` triển khai thay đổi đó.

Để truy vết một bản phát hành, nên ghi nhận cả revision cấu hình và danh tính image. Digest hoặc tag bất biến giúp tránh việc cùng một tham chiếu image trỏ đến nội dung khác theo thời gian.

## 4. Manifest đầu vào và manifest sau render

Manifest Kubernetes thường có dạng YAML hoặc JSON, mô tả loại tài nguyên, metadata và cấu hình. Khi được gửi tới Kubernetes API, khai báo này được dùng để tạo hoặc cập nhật đối tượng. Đối tượng live còn có các trường do hệ thống tạo và trạng thái do controller cập nhật. [Đối tượng trong Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/).

Trong repository, cấu hình có thể ở một trong các dạng sau:

| Dạng nguồn | Đầu vào thường gặp | Kết quả cần quan tâm |
| --- | --- | --- |
| YAML trực tiếp | `deployment.yaml`, `service.yaml` | Những đối tượng được đọc từ thư mục nguồn |
| Kustomize | Base, overlay, patch, `kustomization.yaml` | Các đối tượng sau khi ghép và biến đổi |
| Helm | Chart, values và tham số | Các đối tượng sau khi template được render |

Với Kustomize, Application thường trỏ tới overlay cần dùng. Khi có `kustomization.yaml` ở nguồn thích hợp, Argo CD có thể nhận diện và render bằng Kustomize. [Kustomize trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Với Helm, Argo CD dùng Helm để tạo manifest; vòng đời đồng bộ thuộc Argo CD. Vì vậy không thể suy ra hoạt động triển khai chỉ bằng việc tìm một Helm release được cài theo cách thủ công. [Helm trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Hãy kiểm tra kết quả render khi dùng patch, values hoặc override. Nếu values chứa `replicaCount: 2` nhưng tham số có độ ưu tiên cao hơn đặt giá trị khác, file values riêng lẻ không đại diện đầy đủ cho trạng thái đích.

## 5. Ví dụ xuyên suốt: một repository, một overlay, một Application

Ví dụ sau minh họa cấu trúc dữ liệu. Địa chỉ Git và image là địa chỉ mẫu, cần thay bằng nguồn thật nếu thực hành. Giả định Argo CD đã được cài trong namespace `argocd`, có quyền truy cập repository và namespace `catalog-dev` đã tồn tại trên cluster đích.

```text
catalog-deploy/
├── argocd/
│   └── catalog-dev.yaml
└── apps/
    └── catalog/
        ├── base/
        │   ├── deployment.yaml
        │   ├── service.yaml
        │   └── kustomization.yaml
        └── overlays/
            └── dev/
                └── kustomization.yaml
```

### 5.1. Base định nghĩa các tài nguyên dùng chung

File `apps/catalog/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:1.4.1
          ports:
            - name: http
              containerPort: 8080
```

File `apps/catalog/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

File `apps/catalog/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

Các manifest được rút gọn để làm rõ quan hệ dữ liệu. Khi đưa vào vận hành cần bổ sung cấu hình phù hợp cho ứng dụng, chẳng hạn resources và probes.

### 5.2. Overlay xác định cấu hình dev

File `apps/catalog/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: catalog-dev
resources:
  - ../../base
replicas:
  - name: catalog-api
    count: 2
images:
  - name: registry.example.com/catalog-api
    newTag: 1.4.2
```

Kết quả render có Deployment và Service trong namespace `catalog-dev`. Deployment cuối cùng dùng hai replica và image `1.4.2`, dù base vẫn ghi một replica và image `1.4.1`.

Không cần lưu thêm một bản sao manifest sau render trong cùng luồng quản lý chỉ để Argo CD đọc được overlay. Nếu tổ chức chọn quy trình lưu manifest đã render vào repository riêng, cần xác định rõ repository nào là nguồn mà Application thực sự theo dõi.

### 5.3. Application nối overlay với cluster đích

File `argocd/catalog-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-dev
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: apps/catalog/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-dev
  syncPolicy: {}
```

`server: https://kubernetes.default.svc` ở ví dụ chọn cluster nơi Argo CD đang chạy. `metadata.namespace: argocd` là nơi chứa Application; `destination.namespace: catalog-dev` là đích cho workload. Overlay cũng đặt namespace `catalog-dev`, nên hai phần thống nhất.

Đối với tài nguyên có namespace, destination cung cấp namespace khi manifest chưa đặt namespace riêng; nó không tự sửa mọi namespace đã ghi rõ trong manifest. Tài nguyên cluster scoped, như ClusterRole, không thuộc namespace chỉ vì Application khai báo một destination namespace. [Các trường source và destination](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Ví dụ chưa bật automated sync. Có thể tạo Application bằng `kubectl apply` trong context cluster quản lý, rồi kiểm tra và sync qua UI/CLI theo quy trình. File Application ở thư mục `argocd/` không nằm trong `path` của workload, nên không được overlay này tự đọc chỉ vì cùng repository.

## 6. Những đối tượng nào sẽ xuất hiện trong cluster?

Sau khi tạo Application và đồng bộ thành công, có hai nhóm đối tượng cần phân biệt:

```text
Namespace argocd
└── Application/catalog-dev

Namespace catalog-dev
├── Deployment/catalog-api       ← khai báo từ nguồn
│   └── ReplicaSet/...           ← controller Deployment quản lý
│       ├── Pod/...              ← controller ReplicaSet quản lý
│       └── Pod/...
└── Service/catalog-api          ← khai báo từ nguồn
```

Deployment mô tả mong muốn về Pod template và số replica. Kubernetes dùng các controller để tạo và duy trì tài nguyên phụ thuộc. Trong ví dụ, Git không cần chứa từng Pod có tên được sinh tự động. Quan hệ sở hữu giữa đối tượng Kubernetes có thể được biểu diễn bằng `ownerReferences`; cơ chế này còn liên quan đến garbage collection. [Owners và dependents trong Kubernetes](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Argo CD có thể hiển thị cây tài nguyên gồm cả Deployment, ReplicaSet và Pod để giúp quan sát. Việc một Pod hiện trong cây không có nghĩa người dùng đã khai báo trực tiếp Pod đó trong Git.

Cũng không nên hiểu rằng Application là owner Kubernetes của mọi workload qua `ownerReferences`. Quan hệ tracking của Argo CD và quan hệ owner/dependent của Kubernetes là những cơ chế riêng.

## 7. Argo CD biết tài nguyên thuộc Application nào bằng cách nào?

Argo CD có cơ chế resource tracking bằng annotation hoặc label tùy cấu hình. Ví dụ về annotation tracking:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/tracking-id: catalog-dev:apps/Deployment:catalog-dev/catalog-api
```

Cấu trúc này liên hệ Application với group, kind, namespace và name của tài nguyên. Khi chẩn đoán, cần kiểm tra phương thức tracking đang dùng trong hệ thống; tên Application giống tên namespace không phải cơ chế thiết lập quyền sở hữu. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Trong cluster đích, một tài nguyên được đối chiếu theo danh tính như:

```text
group=apps
kind=Deployment
namespace=catalog-dev
name=catalog-api
```

Tên file `deployment.yaml` không phải danh tính của Deployment trong Kubernetes. Từ đó có hai hệ quả thực tế:

- Đổi tên file nhưng giữ kết quả render và danh tính đối tượng có thể không làm workload thay đổi.
- Đổi `metadata.name` tạo ra danh tính khác; tài nguyên tên cũ có thể cần được prune theo chính sách.

Mỗi đối tượng live còn có UID do Kubernetes cấp. Xóa rồi tạo lại đối tượng cùng tên không làm UID cũ được giữ nguyên. Vì thế việc truy vết một lần tái tạo không nên chỉ dựa vào tên.

Một namespace có thể chứa tài nguyên của nhiều Application hoặc tài nguyên do cách khác tạo. Không nên cho rằng mọi đối tượng trong `catalog-dev` đều thuộc `Application/catalog-dev`.

## 8. Vì sao live YAML khác Git nhưng không nhất thiết là lỗi?

Sau khi API server tiếp nhận manifest, đối tượng live có thể có:

- Metadata do hệ thống tạo, như UID, resource version và thời điểm tạo.
- Giá trị mặc định hoặc trường do admission/controller bổ sung.
- `status` phản ánh tình trạng hiện tại.
- Thay đổi thuộc các field do controller khác quản lý.

Argo CD so sánh trạng thái theo quy tắc của nó; đây không phải so sánh nguyên văn hai file YAML. Cần phân biệt khác biệt có ý nghĩa đối với trạng thái mong muốn với dữ liệu vận hành do cluster tạo ra. Các khái niệm target state và live state được trình bày trong [Core Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

Ví dụ, `status.availableReplicas: 2` được Kubernetes cập nhật không cần copy về Git. Ngược lại, image bị sửa trực tiếp từ `1.4.2` sang `1.4.0` là thay đổi cấu hình cần điều tra nếu Git vẫn yêu cầu `1.4.2`.

Nếu có HPA, cần quyết định có quản lý `replicas` từ Git hay giao field này cho autoscaler và cấu hình so sánh thích hợp. Bỏ qua một khác biệt phải dựa trên quyền sở hữu field rõ ràng; bỏ qua quá rộng có thể làm mất tín hiệu drift cần thiết.

Không nên xuất toàn bộ live object rồi commit nguyên trạng làm manifest chuẩn. Trước hết cần loại các thông tin do hệ thống quản lý và xác định phần khai báo thực sự muốn sở hữu.

## 9. Một thay đổi có thể ảnh hưởng nhiều Application

Một repository có thể chứa nhiều ứng dụng hoặc môi trường. Một thư mục cũng có thể được nhiều Application sử dụng với đích hoặc tham số khác nhau. Không có quy tắc bắt buộc “một repository bằng một Application”.

Ví dụ, nếu sau này thêm overlay prod cùng tham chiếu `../../base`, sửa base có thể tác động tới cả kết quả render dev và prod. Mức ảnh hưởng còn phụ thuộc revision mà từng Application theo dõi và những patch của từng overlay. Review cần xét các bên sử dụng cấu hình chung, không chỉ tên thư mục vừa sửa.

Một Application cũng có thể tổng hợp nhiều nguồn qua `spec.sources`, chẳng hạn chart bên ngoài kết hợp values nằm trong Git. Khi dùng `sources`, trường `source` đơn bị bỏ qua. Nhiều nguồn giúp ghép các đầu vào có liên quan; không nên dùng nó để gom tùy tiện nhiều ứng dụng độc lập. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

ApplicationSet bổ sung một tầng sinh các Application từ generator và template. Nếu Application được ApplicationSet quản lý, cần tìm nguồn template khi muốn thay đổi bền vững phần cấu hình được sinh. [Giới thiệu ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/).

## 10. Thêm, sửa, xóa trong Git có tác động gì?

| Thao tác | Trạng thái mong muốn có thể thay đổi thế nào? | Điều cần xác minh |
| --- | --- | --- |
| Thêm manifest và đưa vào đầu vào render | Xuất hiện đối tượng mới | Manifest có thực sự được nguồn hiện tại đọc không? |
| Đổi image trong overlay được theo dõi | Pod template của Deployment đổi | Revision đã được Argo CD nhận và có diff chưa? |
| Đổi file nhưng không đổi kết quả render | Tập đối tượng đích có thể giữ nguyên | So sánh manifest cuối cùng |
| Xóa manifest khỏi tập render | Đối tượng cũ không còn trong desired | Prune có được yêu cầu hoặc cho phép không? |
| Di chuyển overlay sang đường dẫn khác | Source path cũ có thể không còn hợp lệ | Application có được cập nhật cùng thay đổi không? |
| Sửa trực tiếp Deployment live | Git và live có thể lệch | Ai sở hữu thay đổi và chính sách self-heal là gì? |

Auto-sync, self-heal và prune là các lựa chọn riêng. Xóa file khỏi Git không mặc định khiến tài nguyên tự bị xóa; cần xét chính sách và thao tác đồng bộ. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Xóa bản thân Application là tình huống khác với xóa một manifest workload. Tùy cách xóa và finalizer liên quan, tài nguyên được quản lý có thể được giữ lại hoặc bị xóa theo cơ chế cascading deletion. Không thể suy ra kết quả chỉ từ việc file Application biến mất khỏi repository; còn phải biết thành phần nào quản lý đối tượng Application đó. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

## 11. Lần theo nguồn khi kết quả không như mong muốn

Một trình tự kiểm tra hữu ích là đi từ Application tới kết quả render rồi tới tài nguyên live:

1. Xác định đúng Application và đúng cluster; đọc source, revision, path và destination.
2. Xác định revision thực tế đang được so sánh hoặc đã sync.
3. Xem manifest sau render, bao gồm ảnh hưởng của values, patch và override.
4. Xem diff với tài nguyên live.
5. Kiểm tra sync operation và tài nguyên Kubernetes nếu thao tác thất bại hoặc workload không sẵn sàng.

Ví dụ các lệnh quan sát, giả định CLI đã kết nối đúng Argo CD và `kubectl` đang dùng đúng context:

```bash
argocd app get catalog-dev
argocd app manifests catalog-dev
argocd app diff catalog-dev
kubectl get application catalog-dev -n argocd -o yaml
kubectl get deployment catalog-api -n catalog-dev -o yaml
kubectl get pods,services -n catalog-dev
```

Các lệnh này quan sát các tầng khác nhau. `argocd app manifests` giúp xem phía manifest của Application; `kubectl get deployment` cho biết đối tượng hiện có trong context Kubernetes được chọn. Nếu hai công cụ đang trỏ tới hai hệ thống khác nhau, phép so sánh của người vận hành sẽ sai ngay từ đầu.

Ví dụ: bạn thấy Git đã ghi image `1.4.2` nhưng cluster vẫn chạy `1.4.1`. Nguyên nhân có thể là sửa nhầm nhánh, Application pin commit cũ, path trỏ nhầm overlay, override chọn image khác, chưa sync hoặc sync thất bại. Trước khi sửa nóng, hãy xác định tầng nào làm thay đổi chưa đi tiếp được.

## 12. Tự kiểm tra mô hình

Với ví dụ trong bài, hãy trả lời:

1. Vì sao base ghi một replica nhưng desired có hai?
2. Commit thêm `notes/deployment.yaml` vào repository có tự tạo Deployment không?
3. Application ở namespace `argocd` có bắt buộc workload cũng ở `argocd` không?
4. Có cần commit YAML của hai Pod do Deployment tạo ra không?
5. Đổi tên `deployment.yaml` thành `api.yaml` có bắt buộc tạo Deployment mới không?
6. Vì sao sửa overlay dev có thể chưa làm prod thay đổi?

Gợi ý trả lời:

1. Overlay dev tham gia render và thay số replica thành hai.
2. Chỉ có tác động khi file thuộc đầu vào mà Application thực sự xử lý.
3. Không; nơi chứa Application và nơi chứa workload là hai thông tin riêng.
4. Không trong mô hình này; controller Kubernetes tạo và duy trì Pod từ khai báo Deployment.
5. Không; cần xét danh tính và kết quả manifest, không chỉ tên file.
6. Prod có thể đọc overlay hoặc revision khác; cần kiểm tra Application tương ứng.

Khi đọc một cấu hình triển khai, hãy tìm đủ bốn điều: **nguồn phiên bản nào, manifest cuối cùng là gì, Application nào nối nó với đích nào, và tài nguyên live nào đang được quản lý**. Nắm rõ chuỗi này giúp bạn chỉnh đúng nơi và giải thích được từng bước một thay đổi đi vào cluster.