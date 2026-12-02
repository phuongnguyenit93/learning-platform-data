# Điều chỉnh image, replicas, namespace và metadata

Kustomize cho phép dùng một bộ manifest nền rồi khai báo những khác biệt cần thiết cho từng môi trường. Bốn nhóm thay đổi phổ biến nhất là image triển khai, số replica, namespace và metadata. Dùng đúng các transformer sẵn có giúp cấu hình ngắn gọn, đồng thời làm rõ những trường nào thực sự thay đổi trong manifest mà Argo CD sẽ đối soát với cluster.

Bài học thuộc chương **Kustomize** của module **DEVOPS_ARGO_CD**, tập trung vào cách điều chỉnh các trường này trong Git và kiểm chứng kết quả khi triển khai bằng Argo CD. Bạn sẽ tạo một base dùng chung, một overlay staging và phân biệt thay đổi metadata thông thường với thay đổi có thể ảnh hưởng selector hoặc kích hoạt rollout.

## 1. Chọn transformer theo mục đích

| Nhu cầu | Field trong `kustomization.yaml` | Điểm cần kiểm tra |
|---|---|---|
| Đổi registry, repository hoặc image tag/digest | `images` | `name` khớp image gốc, không phải tên container |
| Đổi số Pod mong muốn | `replicas` | Tên workload và bên sở hữu việc scale |
| Đặt namespace cho tài nguyên | `namespace` | Phạm vi namespaced, nguồn tạo namespace và quyền đích |
| Thêm label | `labels` | Có thêm vào Pod template hoặc selector không? |
| Thêm annotation | `commonAnnotations` | Annotation có lan vào Pod template hoặc được controller sử dụng không? |
| Đổi tên tài nguyên | `namePrefix`, `nameSuffix` | Đây có thể là thay đổi định danh, không chỉ metadata mô tả |

Transformer thực hiện thay đổi trên manifest, không sửa trực tiếp workload đang chạy. Argo CD lấy kết quả build đó làm trạng thái mong muốn, sau đó so sánh và sync theo chính sách ứng dụng. [Quản lý Kubernetes bằng Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

## 2. Chuẩn bị base và overlay minh họa

Giả sử repository có cấu trúc:

```text
apps/
└── payments/
    ├── base/
    │   ├── kustomization.yaml
    │   ├── deployment.yaml
    │   └── service.yaml
    └── overlays/
        └── staging/
            └── kustomization.yaml
```

Các repository, URL và image trong bài là dữ liệu minh họa. Để chạy workload thật, thay image bằng bản phát hành có thể truy xuất được và ứng dụng có cổng phù hợp.

### Manifest Deployment nền

File `apps/payments/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
  labels:
    app.kubernetes.io/name: payments
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
    spec:
      containers:
        - name: api
          image: payments-api:dev
          ports:
            - name: http
              containerPort: 8080
```

Selector định danh Pod của ứng dụng bằng label ổn định `app.kubernetes.io/name: payments`. Tên container là `api`, còn tên image là `payments-api`; hai khái niệm này sẽ quan trọng khi khai báo image transformer.

### Manifest Service nền

File `apps/payments/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: payments
  labels:
    app.kubernetes.io/name: payments
spec:
  selector:
    app.kubernetes.io/name: payments
  ports:
    - name: http
      port: 80
      targetPort: http
```

Service chọn Pod bằng cùng label ổn định và trỏ tới container port có tên `http`.

### Khai báo base

File `apps/payments/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

Base không chọn một môi trường cụ thể. Overlay sẽ quyết định image, scale và metadata vận hành của staging.

## 3. Một overlay điều chỉnh đủ bốn nhóm trường

File `apps/payments/overlays/staging/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: payments-staging

images:
  - name: payments-api
    newName: registry.example.com/team/payments-api
    newTag: "2026.11.0"

replicas:
  - name: payments
    count: 3

labels:
  - pairs:
      environment: staging
      app.kubernetes.io/part-of: payments-platform
    includeSelectors: false
    includeTemplates: true

commonAnnotations:
  ops.example.com/owner: payments-team
  ops.example.com/runbook: https://docs.example.com/runbooks/payments
```

Overlay này thể hiện các quyết định vận hành:

- Dùng image từ registry của tổ chức thay cho image `dev` trong base.
- Đặt ba replica cho workload `payments`.
- Triển khai tài nguyên namespaced vào `payments-staging`.
- Gắn label phân loại lên tài nguyên và Pod template, giữ nguyên selector ứng dụng.
- Thêm annotation để truy vết đội sở hữu và runbook.

`includeTemplates` yêu cầu phiên bản Kustomize hỗ trợ field này. Kiểm tra công cụ local và công cụ Argo CD thực sự dùng trước khi chuẩn hóa cú pháp cho toàn bộ repository.

## 4. Điều chỉnh image: khớp theo image reference

Trong khai báo:

```yaml
images:
  - name: payments-api
    newName: registry.example.com/team/payments-api
    newTag: "2026.11.0"
```

`name` khớp phần tên image trong manifest nguồn. Nó không khớp `metadata.name: payments` của Deployment hay `containers[].name: api`. Kết quả mong muốn là:

```yaml
containers:
  - name: api
    image: registry.example.com/team/payments-api:2026.11.0
```

Nếu base đổi thành `image: old-registry.example.com/team/payments-api:dev`, cần xem lại tên mà transformer đang khớp. Đừng suy ra transformer vẫn hoạt động chỉ vì tên workload không đổi. [Kustomize images](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/images/).

### Tag và digest

Dùng tag giúp người đọc nhận ra bản phát hành:

```yaml
images:
  - name: payments-api
    newName: registry.example.com/team/payments-api
    newTag: "2026.11.0"
```

Nếu cần tham chiếu nội dung image cụ thể, có thể dùng digest:

```yaml
images:
  - name: payments-api
    newName: registry.example.com/team/payments-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

Digest trên chỉ minh họa cú pháp; thay bằng digest thật từ registry. Kết quả image reference có dạng `repository@sha256:...`. Để ý định dễ đọc, chọn rõ tag hoặc digest cho mỗi thay đổi phát hành. [Image name, tag và digest](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/images/).

Nếu tag bị ghi đè nội dung trong registry nhưng chuỗi image trong Git không đổi, Argo CD không có một khác biệt manifest mới để giải thích bản binary đã thay đổi. Quy trình phát hành nên dùng tag bất biến hoặc digest khi cần khả năng tái tạo cụ thể.

Một entry `images` có thể ảnh hưởng nhiều nơi dùng cùng tên image trong các field mà transformer nhận diện. Nếu chỉ muốn đổi một container trong một workload, hoặc image nằm trong một Custom Resource chưa được nhận diện, cân nhắc patch có target rõ ràng thay vì mở rộng một transformer toàn cục theo phỏng đoán.

## 5. Điều chỉnh replicas: ai sở hữu số Pod?

Overlay dùng:

```yaml
replicas:
  - name: payments
    count: 3
```

Tên ở đây là tên tài nguyên workload `payments`; kết quả `spec.replicas` của Deployment thành `3`. `replicas` là một danh sách nên có thể khai báo nhiều workload. Cơ chế này không dùng tên container để chọn đích. [Kustomize replicas](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/replicas/).

Giá trị `count: 0` biểu đạt mong muốn scale xuống không Pod, không phải xóa Deployment. Khi áp dụng, cần đánh giá ứng dụng có được phép dừng và Service còn phục vụ được gì.

### Khi có HorizontalPodAutoscaler

HPA cũng điều chỉnh số replica của workload. Nếu Git và HPA cùng liên tục đặt `spec.replicas`, có thể xuất hiện khác biệt hoặc hành vi ghi đè qua lại. Trước khi dùng transformer, quyết định rõ môi trường dùng số replica cố định hay autoscaling.

Với Deployment được HPA quản lý, Kubernetes khuyến nghị không đặt `.spec.replicas` trong manifest ứng dụng. Điều đó đòi hỏi xem lại cả base lẫn overlay; chỉ bỏ entry `replicas` khỏi overlay trong khi base vẫn có `replicas: 1` chưa loại bỏ field này khỏi manifest. [Deployment replicas và autoscaling](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#replicas).

Khi chuyển quyền sở hữu từ giá trị cố định sang HPA, cần xem cả hành vi apply, diff và scale trong quy trình triển khai hiện có. Không mở rộng ngoại lệ diff cho toàn bộ Deployment để che một field chưa được xác định chủ sở hữu.

## 6. Namespace transformer khác với namespace đích Argo CD

Khai báo trong overlay:

```yaml
namespace: payments-staging
```

Kustomize đưa namespace vào các tài nguyên namespaced mà transformer xử lý; với tài nguyên đã có namespace, khai báo này có thể thay namespace đó trong kết quả build. Vì vậy, không gộp tài nguyên cố ý thuộc nhiều namespace vào một overlay có namespace toàn cục mà chưa kiểm tra đầu ra. [Kustomize namespace](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/namespace/).

Phân biệt ba nơi dễ nhầm:

| Vị trí | Ý nghĩa |
|---|---|
| `Application.metadata.namespace` | Namespace chứa đối tượng `Application`, thường là `argocd` |
| `Application.spec.destination.namespace` | Namespace đích mặc định khi tài nguyên đầu ra còn thiếu namespace |
| `kustomization.yaml.namespace` hoặc `spec.source.kustomize.namespace` | Namespace được Kustomize đưa vào manifest khi render |

`spec.destination.namespace` chỉ bổ sung namespace khi manifest chưa có. Nó không ghi đè một namespace đã được Kustomize tạo trong đầu ra. Argo CD cũng hỗ trợ đặt namespace qua `spec.source.kustomize.namespace`; nếu cùng đặt với destination, namespace do Kustomize tạo được ưu tiên trong manifest. [Setting the manifests’ namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#setting-the-manifests-namespace).

### Namespace tồn tại và phạm vi tài nguyên

Khai báo namespace trong Kustomize không tự bảo đảm một đối tượng `Namespace` được tạo. Có thể quản lý Namespace bằng manifest riêng, ứng dụng nền tảng, hoặc dùng `CreateNamespace=true` trong Argo CD khi phù hợp. Phương thức nào cũng cần quyền và chính sách project tương ứng.

Tài nguyên ở cấp cluster như `ClusterRole` không trở thành namespaced chỉ vì overlay có field `namespace`. Với namespace reference nằm sâu trong resource hoặc Custom Resource, kiểm tra field mà transformer thực sự hiểu; không dùng thao tác thay chuỗi toàn file làm bằng chứng.

Thay namespace của Deployment từ A sang B cũng không phải di chuyển cùng một đối tượng đang chạy. Đó là thay đổi định danh tài nguyên: Argo CD có thể thấy tài nguyên mới ở B và tài nguyên cũ ở A cần được xử lý theo chính sách prune. Kế hoạch cần xét dữ liệu, Service, Secret, quyền và các tham chiếu liên namespace.

## 7. Metadata: label phân loại, label chọn Pod và annotation

Ba vị trí label trên Deployment có vai trò khác nhau:

```yaml
metadata:
  labels:
    environment: staging
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
        environment: staging
```

- `metadata.labels` gắn cho chính Deployment.
- `spec.selector.matchLabels` xác định Pod mà Deployment quản lý.
- `spec.template.metadata.labels` trở thành label của Pod mới.

Thêm label vào Deployment metadata không có nghĩa Pod tự nhận label đó. Nếu hệ thống log, metrics hoặc policy chọn Pod theo label, cần kiểm tra label trong Pod template.

### Dùng labels để kiểm soát phạm vi lan truyền

Overlay minh họa chọn:

```yaml
labels:
  - pairs:
      environment: staging
    includeSelectors: false
    includeTemplates: true
```

Kết quả mong muốn là label môi trường có trên metadata và Pod template, nhưng không được thêm vào selector. `includeSelectors` và `includeTemplates` cho phép diễn đạt hai lựa chọn riêng này. [Kustomize labels](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/labels/).

Field `commonLabels` trong `kustomization.yaml` cũ có thể thêm label cả vào selector; tài liệu Kustomize hiện khuyến nghị dùng `labels` để kiểm soát hành vi rõ ràng hơn. Không chuyển đổi cú pháp trên ứng dụng đang chạy mà bỏ qua diff selector.

Với Deployment `apps/v1`, selector bất biến sau khi tạo. Thêm label môi trường hoặc phiên bản vào selector của Deployment hiện hữu có thể khiến cập nhật bị API server từ chối. Selector Service thay đổi còn có thể làm tập Pod nhận traffic thay đổi. [Deployment label selector updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#label-selector-updates).

### Annotation có thể ảnh hưởng rollout

Ví dụ:

```yaml
commonAnnotations:
  ops.example.com/owner: payments-team
  ops.example.com/runbook: https://docs.example.com/runbooks/payments
```

Annotation phù hợp cho thông tin mô tả như runbook hoặc mã thay đổi, nhưng vẫn có thể được controller đọc để điều khiển hành vi. Transformer annotation cũng có thể áp dụng vào template workload theo field mà nó hỗ trợ; cần nhìn manifest sau build để biết phạm vi thực tế.

Một annotation chỉ đổi ở `Deployment.metadata.annotations` không có cùng tác động với annotation đổi trong `spec.template.metadata.annotations`. Khi Pod template đổi, Deployment có thể tạo rollout mới; việc scale replica đơn thuần không tạo một phiên bản Pod template mới. [Deployment rollout và revision](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment).

Nếu một mã ticket chỉ nhằm mô tả Deployment, dùng patch đúng metadata của Deployment có thể diễn đạt mục tiêu chính xác hơn một annotation toàn cục. Tương tự, tránh chèn thời gian hiện tại vào Pod template sau mỗi lần render nếu không có ý định rollout tương ứng.

## 8. Kết quả chính cần thấy sau khi build

Đoạn Deployment dưới đây đã rút gọn để tập trung vào các trường cần đối chiếu, không phải toàn bộ manifest đầu ra:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
  namespace: payments-staging
  labels:
    app.kubernetes.io/name: payments
    app.kubernetes.io/part-of: payments-platform
    environment: staging
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
        app.kubernetes.io/part-of: payments-platform
        environment: staging
    spec:
      containers:
        - name: api
          image: registry.example.com/team/payments-api:2026.11.0
```

Các bất biến quan trọng:

1. Deployment và Service cùng namespace `payments-staging`.
2. Image gốc được thay đúng registry và tag.
3. Deployment có ba replica mong muốn.
4. Label `environment` có trong Pod template.
5. Selector Deployment và selector Service vẫn khớp label định danh ổn định.

Đây là những điều cần kiểm chứng trực tiếp, kể cả khi lệnh build trả thành công.

## 9. Khai báo Application trỏ đúng overlay

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: main
    path: apps/payments/overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Argo CD cần đọc thư mục overlay chứa `kustomization.yaml`, thay vì trỏ vào base rồi mong staging được chọn tự động. Ví dụ dùng `main` cho môi trường thử nghiệm; đợt phát hành cần kiểm soát có thể chọn tag được bảo vệ hoặc commit cụ thể theo quy trình của đội. [Kustomize trong Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Namespace đích và namespace trong overlay được đặt cùng tên để người đọc không phải xử lý hai ý định khác nhau. Project cần cho phép nguồn và đích; Argo CD cần quyền tạo namespace và quản lý tài nguyên nếu dùng tùy chọn tạo namespace.

## 10. Khi dùng override ngay trong Application

Argo CD còn cho phép đưa các tùy chỉnh Kustomize vào `spec.source.kustomize`. Ví dụ một đoạn cấu hình thay thế có chủ đích:

```yaml
spec:
  source:
    kustomize:
      namespace: payments-staging
      images:
        - payments-api=registry.example.com/team/payments-api:2026.11.1
      replicas:
        - name: payments
          count: 4
      commonLabels:
        ops.example.com/owner: payments-team
      labelWithoutSelector: true
      labelIncludeTemplates: true
      commonAnnotations:
        ops.example.com/change: CHG-531
```

Trong kiểu khai báo của Argo CD, `images` là danh sách chuỗi override; trong `kustomization.yaml` ở phần trước, `images` là danh sách object có `name`, `newName`, `newTag` hoặc `digest`. Không sao chép nguyên cấu trúc của bên này vào bên kia.

`labelWithoutSelector: true` dùng để tránh đưa common label vào selector; kết hợp `labelIncludeTemplates: true` nếu muốn label có trong Pod template. Các tùy chọn này thuộc API của Argo CD, cần kiểm tra khả năng hỗ trợ của phiên bản đang vận hành. [Các tùy chọn Kustomize của Application](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Chọn một nơi sở hữu chính cho mỗi thay đổi. Nếu image và replicas đã nằm trong overlay, lại đặt giá trị khác trong `Application`, người kiểm tra chỉ chạy build overlay local có thể không thấy cấu hình mà Argo CD thực sự tạo ra. Khi có override từ Application, lấy manifest do Argo CD render làm bằng chứng đối chiếu.

### Không nhầm metadata của Application với metadata workload

```yaml
metadata:
  labels:
    environment: staging
```

Đặt đoạn này ở gốc manifest `Application` chỉ gắn label cho đối tượng `Application`. Nó không tự thêm label đó vào Deployment hay Pod. Để thay workload, dùng overlay hoặc cấu hình Kustomize tương ứng.

Argo CD cũng có metadata dùng cho theo dõi tài nguyên. Tránh ghi đè các key tracking đang được hệ thống sử dụng bằng nhãn nghiệp vụ trùng tên; kiểm tra phương thức tracking của môi trường trước khi chuẩn hóa label chung.

## 11. Quy trình kiểm chứng trước và sau sync

Từ gốc repository, xem kết quả overlay:

```bash
kubectl kustomize apps/payments/overlays/staging
```

Hoặc khi dùng Kustomize độc lập:

```bash
kustomize build apps/payments/overlays/staging
```

Công cụ Kustomize nhúng trong `kubectl`, binary standalone và bản Argo CD sử dụng có thể khác phiên bản. Nếu local build được nhưng Argo CD lỗi field hoặc tạo kết quả khác, kiểm tra phiên bản, build options và override của Application. Argo CD hỗ trợ cấu hình các bản Kustomize bổ sung theo thiết lập của hệ thống. [Custom Kustomize versions](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

Sau khi ứng dụng lab được tạo hoặc cập nhật bằng nguồn GitOps của hệ thống:

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

Đối chiếu image, replicas, namespace, label của Pod template và selector. Nếu diff cho thấy tạo tài nguyên mới hoặc xóa tài nguyên cũ, kiểm tra thay đổi định danh như namespace, prefix, suffix hoặc tên trước khi sync.

Sau khi chấp nhận thay đổi và sync theo chính sách môi trường, quan sát workload:

```bash
kubectl get deployment payments -n payments-staging -o yaml
kubectl get pods -n payments-staging --show-labels
kubectl get service payments -n payments-staging -o yaml
```

Render đúng không bảo đảm image kéo được, Pod đủ tài nguyên hoặc ứng dụng đáp ứng được request. Trạng thái Healthy và hành vi ứng dụng cần được kiểm tra ở giai đoạn vận hành phù hợp.

## 12. Các lỗi dễ gặp

| Hiện tượng | Nguyên nhân nên kiểm tra trước | Hướng xử lý |
|---|---|---|
| Image không thay đổi | `images.name` đang dùng tên container hoặc khớp sai tên image gốc | Đọc image trong base và kết quả build, sửa entry đúng tên |
| Image mới nhưng không có phiên bản binary mong muốn | Tag bị thay nội dung hoặc quy trình phát hành không nhất quán | Đối chiếu digest và chính sách bất biến của artifact |
| Replica render vẫn là `1` | Argo CD trỏ base, tên workload sai hoặc có override khác | Kiểm tra `path`, `replicas.name` và cấu hình Application |
| Replica liên tục lệch | HPA và Git cùng đặt cùng field | Quyết định chủ sở hữu, xem lại base và cấu hình sync |
| Tài nguyên vào namespace khác dự kiến | Namespace đã có trong output hoặc có source override | Xem manifest render, không chỉ nhìn destination |
| Namespace không tồn tại | Chỉ đặt namespace mà chưa có cơ chế tạo | Quản lý Namespace riêng hoặc cấu hình tạo phù hợp |
| Label có trên Deployment nhưng thiếu trên Pod | Chưa áp dụng label vào Pod template | Dùng lựa chọn template phù hợp hoặc patch đúng chỗ |
| Sync báo selector bất biến | Metadata transformer đã sửa selector Deployment hiện hữu | Giữ selector ổn định hoặc chuẩn bị kế hoạch thay tài nguyên |
| Service không chọn được Pod | Selector và label Pod không còn khớp | So sánh chính xác hai tập key-value trong cùng namespace |
| Annotation mô tả lại gây rollout | Annotation được đưa vào Pod template | Giới hạn phạm vi metadata nếu chỉ cần mô tả đối tượng |
| Local build khác Argo CD | Khác phiên bản/build options hoặc có override ở Application | So sánh toàn bộ đầu vào render, lấy manifest Argo CD để xác minh |

## 13. Bài thực hành

Dùng repository lab có base và overlay như ví dụ:

1. Build staging và chỉ ra nơi quyết định image, replicas, namespace của Deployment.
2. Đổi image tag qua một commit riêng; xác minh selector không đổi.
3. Đổi `count` từ `3` sang `2`; giải thích vì sao đây là scale thay vì thay image.
4. Thêm label chỉ vào metadata rồi kiểm tra Pod template. Sau đó bật lựa chọn thêm vào template và so sánh diff.
5. Trên manifest chưa triển khai, thử `includeSelectors: true` để thấy phạm vi thay đổi. Không dùng thử nghiệm này để cập nhật selector của Deployment production hiện hữu.
6. Tạo một override replicas trong Application lab, so sánh build local với manifest Argo CD rồi đưa quyền sở hữu cấu hình về một nơi rõ ràng.

Bạn nắm được bài học khi có thể truy mỗi giá trị cuối cùng về đúng field trong Git, đồng thời giải thích tác động của thay đổi: cập nhật workload, scale, rollout, thay tập Pod nhận traffic hay tạo một định danh tài nguyên mới.