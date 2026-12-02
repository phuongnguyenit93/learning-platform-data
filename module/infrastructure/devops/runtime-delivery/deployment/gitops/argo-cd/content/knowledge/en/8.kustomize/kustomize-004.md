# Sử dụng patches và components theo khả năng phiên bản

Patches giúp sửa một phần tài nguyên Kubernetes mà không sao chép toàn bộ manifest. Components đóng gói một khả năng tùy chọn gồm resource và các thay đổi liên quan để nhiều overlay cùng sử dụng. Cả hai được Kustomize xử lý khi build; Argo CD sử dụng kết quả đó làm desired manifests.

Để áp dụng đúng, cần biết cú pháp mà binary Kustomize đang chạy hỗ trợ và khả năng tích hợp của phiên bản Argo CD. Việc một ví dụ chạy được trên máy cá nhân chưa xác nhận repo-server sẽ tạo cùng kết quả.

Bài này xây một Deployment, hai loại patch và component audit. Image, repository và namespace đều là dữ liệu minh họa; có thể kiểm tra build trước khi chuẩn bị workload thực tế.

## 1. Chọn patch hay component theo mục đích

| Nhu cầu | Cách thể hiện phù hợp |
| --- | --- |
| Đổi một vài trường cho một môi trường | Patch trong overlay |
| Đổi image hoặc số replica | Cân nhắc transformer `images` hoặc `replicas` |
| Sửa dữ liệu theo cấu trúc resource chuẩn | Strategic merge patch |
| Chỉ rõ một đường dẫn và thao tác trên tài liệu | JSON patch |
| Bật một khả năng gồm resource mới và patch lên resource hiện có | Component |
| Tạo một đích triển khai hoàn chỉnh | Overlay chọn base, components và thay đổi riêng |

Patch là chỉ dẫn sửa tài nguyên. Component là đơn vị tổ chức để tái sử dụng một khả năng. Component có thể chứa patch nhưng không phải một loại patch mới.

Ví dụ audit cần một ConfigMap và thay đổi Deployment để đọc ConfigMap đó. Gói hai phần vào component giúp overlay lựa chọn cùng nhau, thay vì mỗi overlay sao chép cả hai file rồi phải giữ chúng đồng bộ.

Không cần biến mọi patch một dòng thành component. Component có ích khi khả năng đó được chọn độc lập, có hợp đồng đầu vào rõ ràng và thực sự cần dùng ở nhiều nơi.

## 2. Kiểm tra ba lớp khả năng phiên bản

~~~mermaid
flowchart LR
    A["Cú pháp trong repository"] --> B["Binary Kustomize trên repo-server"]
    B --> C["Desired manifests"]
    D["Application CRD và tích hợp Argo CD"] --> B
    C --> E["Kubernetes API và admission"]
~~~

Có ba câu hỏi độc lập:

1. Binary Kustomize có hiểu trường và định dạng file trong repository không?
2. Argo CD và Application CRD có hiểu các trường `spec.source.kustomize` bạn sử dụng không?
3. Kubernetes có chấp nhận resource cuối cùng sau build không?

Ví dụ component chính thức yêu cầu Kustomize từ `v3.7.0` trở lên. Trong khi đó, khả năng tham chiếu component trực tiếp qua `Application.spec.source.kustomize.components` được Argo CD thêm từ `v2.10.0`. Hai mốc nói về hai khả năng khác nhau. Xem [Kustomize component example](https://github.com/kubernetes-sigs/kustomize/blob/master/examples/components.md) và [Argo CD components](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#components).

Các lệnh kiểm tra tham khảo:

~~~powershell
kustomize version
kubectl version --client
argocd version
~~~

Nếu có quyền đọc môi trường repo-server và cài đặt dùng tên chuẩn:

~~~powershell
kubectl -n argocd exec deployment/argocd-repo-server -c argocd-repo-server -- kustomize version
~~~

Tên namespace, Deployment và container cần theo cài đặt thật. Nếu Application chọn một phiên bản Kustomize riêng, phải xác định đúng binary đã đăng ký cho phiên bản đó; chỉ xem binary mặc định trên PATH chưa đủ.

`kubectl version --client` có thể cho biết phiên bản Kustomize nhúng trong kubectl. Nó không cho biết Kustomize đang chạy bên trong repo-server. Tham khảo [kubectl version](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_version/).

## 3. Dùng trường patches thống nhất

Dạng cấu hình dùng trong bài:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

patches:
  - path: patch-resources.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
  - path: patch-log-level.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

Mỗi phần tử là một object có `path` hoặc `patch`, có thể kèm `target`. Patch có thể đọc từ file hoặc viết inline. Danh sách `patches` được xử lý theo thứ tự khai báo. Target có thể chọn một hoặc nhiều resource, nên cần giới hạn đúng phạm vi. Xem [Kustomize patches](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/patches/).

Đừng nhầm một patch file với resource hoàn chỉnh. File chỉ chứa phần Deployment cần sửa nên được tham chiếu trong `patches`, không đưa vào `resources` như một Deployment thứ hai.

Trong ví dụ, target chỉ rõ group, version, kind và name. Với selector rộng hơn, một patch có thể chạm nhiều Deployment. Khi review cần đếm và xác định resource thực tế được sửa, không chỉ xem nội dung patch.

## 4. Chuẩn bị base tự chứa

Cấu trúc bài thực hành:

~~~text
apps/patch-demo/
├── base/
│   ├── kustomization.yaml
│   └── deployment.yaml
├── components/
│   └── audit/
│       ├── kustomization.yaml
│       ├── configmap.yaml
│       └── patch-audit-env.yaml
└── overlays/
    ├── dev/
    │   ├── kustomization.yaml
    │   ├── patch-resources.yaml
    │   └── patch-log-level.yaml
    └── minimal/
        └── kustomization.yaml
~~~

`base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
~~~

`base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
  annotations:
    platform.example.com/config-owner: orders
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.0.0
          env:
            - name: LOG_LEVEL
              value: info
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
~~~

Base cố ý có một container `api` và một biến môi trường `LOG_LEVEL`. Hai điều kiện này là đầu vào mà JSON patch ở phần sau sẽ kiểm tra.

Các mức CPU, memory dùng để minh họa chỉnh sửa manifest, không phải thông số sizing cho mọi ứng dụng.

## 5. Strategic merge patch sửa theo cấu trúc tài nguyên

`overlays/dev/patch-resources.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: api
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
~~~

Patch chỉ đổi requests của container `api`. Trong Deployment chuẩn, Kustomize có thông tin merge để nhận diện container theo `name`. Những trường không bị thay đổi như image, env và limits vẫn cần xuất hiện trong kết quả build.

Kết quả dự kiến cho resources:

~~~yaml
resources:
  requests:
    cpu: 200m
    memory: 256Mi
  limits:
    cpu: 500m
    memory: 256Mi
~~~

Điểm thuận tiện của dạng này là có thể đọc patch gần giống phần tài nguyên muốn sửa. Tuy vậy, danh sách không phải lúc nào cũng được merge như `containers` của Deployment. Hành vi phụ thuộc schema và patch strategy của loại trường.

Với custom resource, không suy ra rằng một list có khóa `name` sẽ tự merge theo khóa đó. Kustomize có schema dựng sẵn cho các loại Kubernetes chuẩn; custom resource có thể cần OpenAPI bổ sung để cung cấp merge key và chiến lược. Xem [Kustomize OpenAPI](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/openapi/).

Nếu chưa có schema phù hợp, JSON patch có thể diễn đạt thao tác rõ hơn, nhưng vẫn cần kiểm soát vị trí và cấu trúc đầu vào.

## 6. JSON patch mô tả thao tác theo đường dẫn

`overlays/dev/patch-log-level.yaml`:

~~~yaml
- op: test
  path: /spec/template/spec/containers/0/name
  value: api
- op: test
  path: /spec/template/spec/containers/0/env/0/name
  value: LOG_LEVEL
- op: replace
  path: /spec/template/spec/containers/0/env/0/value
  value: debug
~~~

Patch dùng vị trí `0` để chọn container và biến môi trường đầu tiên. Hai thao tác `test` xác minh đúng tên trước khi thay giá trị. Nếu base đổi thứ tự hoặc đổi tên, build cần thất bại để người sửa kiểm tra lại ý định.

Không dùng số thứ tự của list như thể đó là danh tính ổn định. Một sidecar được thêm vào đầu danh sách có thể làm đường dẫn `containers/0` trỏ sang đối tượng khác.

Một số thao tác cần hiểu:

| Thao tác | Ý nghĩa cần lưu ý |
| --- | --- |
| `test` | Kiểm tra giá trị hiện tại; không khớp là lỗi |
| `replace` | Thay giá trị tại đường dẫn đang tồn tại |
| `add` | Thêm trường hoặc phần tử theo ngữ nghĩa JSON patch |
| `remove` | Loại bỏ đối tượng tại đường dẫn tồn tại |

`add` không tự tạo mọi object cha còn thiếu. Khi thêm vào cuối list bằng `/-`, list cha phải có cấu trúc phù hợp. Các thao tác được đánh giá tuần tự theo [RFC 6902 — JSON Patch](https://datatracker.ietf.org/doc/html/rfc6902).

Một patch JSON có thể được viết bằng YAML như ví dụ; tên “JSON patch” nói về mô hình thao tác, không buộc file phải có đuôi `.json`.

## 7. Escape đúng khóa annotation và label

Nếu muốn thêm annotation `platform.example.com/tier` vào object có map `metadata.annotations`, đoạn JSON patch có thể là:

~~~yaml
- op: add
  path: /metadata/annotations/platform.example.com~1tier
  value: dev
~~~

Trong JSON Pointer, `/` bên trong tên khóa được biểu diễn bằng `~1`, còn `~` được biểu diễn bằng `~0`. Nếu viết dấu gạch chéo của annotation trực tiếp như một phần đường dẫn, bạn đang mô tả thêm một cấp object. Xem [RFC 6901 — JSON Pointer](https://datatracker.ietf.org/doc/html/rfc6901).

Base của bài đã có `metadata.annotations` nên map cha tồn tại. Nếu map cha chưa có, cần chọn cách tạo map hoặc patch phù hợp. Không thêm nguyên một map annotations mới rồi vô tình thay thế các annotation cần giữ.

Ví dụ này là một patch bổ sung để thử riêng; nó chưa nằm trong danh sách `patches` mẫu. Muốn áp dụng, cần khai báo file hoặc nội dung inline trong Kustomization.

## 8. Tạo component audit gồm resource và patch

Component biểu diễn một khả năng tùy chọn: cung cấp ConfigMap `orders-audit` và nối nó vào container `api`.

`components/audit/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1alpha1
kind: Component
resources:
  - configmap.yaml
patches:
  - path: patch-audit-env.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

`components/audit/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-audit
data:
  AUDIT_ENABLED: "true"
  AUDIT_FORMAT: json
~~~

`components/audit/patch-audit-env.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: api
          envFrom:
            - configMapRef:
                name: orders-audit
~~~

Component giả định tài nguyên nhận có Deployment `orders-api` và container `api`. Đây là một phần hợp đồng của component. Nó không tự tạo Deployment gốc và không có mục đích trở thành một Application riêng trong bài.

`kind: Component` cùng API `v1alpha1` là cú pháp Kustomize đọc ở bước build. Không cần cài một CRD tên Component vào cluster để sử dụng mẫu này. Đầu ra đưa cho Kubernetes là Deployment và ConfigMap đã được kết hợp.

Bài sử dụng một ConfigMap có tên ổn định để dễ quan sát. Với workload thật, cách ứng dụng nhận thay đổi cấu hình và cơ chế rollout cần được thiết kế riêng; cập nhật ConfigMap không tự chứng minh process đã đọc lại cấu hình.

## 9. Overlay lựa chọn component và patch riêng

`overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: patch-demo-dev

components:
  - ../../components/audit

patches:
  - path: patch-resources.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
  - path: patch-log-level.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

`overlays/minimal/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: patch-demo-minimal
~~~

Hai overlay dùng cùng base nhưng minimal không chọn component audit. Điểm khác biệt cần thấy:

| Thuộc tính | minimal | dev |
| --- | --- | --- |
| Resource đầu ra | Một Deployment | Deployment và ConfigMap audit |
| LOG_LEVEL | `info` | `debug` |
| CPU request | `100m` | `200m` |
| Container envFrom | Chưa khai báo | Tham chiếu `orders-audit` |
| Namespace | `patch-demo-minimal` | `patch-demo-dev` |

Đường dẫn `../../components/audit` tính từ thư mục overlay. Đường dẫn patch bên trong component lại tính theo thư mục component. Không dịch chuyển tất cả đường dẫn về gốc repository khi ghép cấu hình.

Component được chọn bằng `components`, không đặt vào `resources` như một base thường. Kustomize kết hợp khả năng đó trong build của overlay; không cần một lần apply component riêng.

## 10. Kiểm tra tổ hợp, không chỉ từng file

Từ gốc repository:

~~~powershell
kustomize build ./apps/patch-demo/overlays/minimal
kustomize build ./apps/patch-demo/overlays/dev
~~~

Hoặc dùng Kustomize nhúng trong kubectl:

~~~powershell
kubectl kustomize ./apps/patch-demo/overlays/minimal
kubectl kustomize ./apps/patch-demo/overlays/dev
~~~

Build chưa apply tài nguyên. Hãy kiểm tra:

- Đúng số và danh tính resource.
- Container `api` còn image, env và limits từ base.
- Requests trong dev được thay, không làm mất limits.
- LOG_LEVEL đổi thành debug chỉ ở dev.
- ConfigMap audit và tham chiếu envFrom cùng xuất hiện.
- Minimal không còn resource hoặc tham chiếu từ audit.

Không chỉ build component một mình để đánh giá. Component patch lên tài nguyên do base cung cấp nên phải kiểm tra trong tổ hợp sử dụng thực tế.

Nếu có nhiều component tùy chọn, lập ma trận những tổ hợp được tổ chức hỗ trợ. Một component chạy riêng với base không bảo đảm mọi tổ hợp component đều tương thích.

Ví dụ hai component cùng đặt `serviceAccountName` về hai giá trị khác nhau là xung đột ý định. Việc một thứ tự build chọn được một giá trị không giải quyết câu hỏi nghiệp vụ về cấu hình đúng.

## 11. Dùng patches và components trong Application

Cách thuận tiện để giữ kết quả local và Argo CD dễ đối chiếu là khai báo patch, component trong repository, rồi trỏ Application vào overlay:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: patch-demo-dev
  namespace: argocd
spec:
  project: labs
  source:
    repoURL: https://git.example.com/labs/argocd-training.git
    targetRevision: main
    path: apps/patch-demo/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: patch-demo-dev
~~~

Namespace đích cần được chuẩn bị hoặc có cơ chế tạo rõ ràng. Project phải cho phép nguồn, đích và các kind được component bổ sung. Một component thêm ConfigMap hay ClusterRole có thể thay đổi phạm vi quyền cần thiết so với base.

Argo CD còn hỗ trợ khai báo patch inline ở `source.kustomize.patches`. Nó phù hợp khi cấu hình được sinh từ ApplicationSet hoặc dữ liệu đích, nhưng phải tính thêm đầu vào này khi so sánh với local build.

Ví dụ phần source bổ sung một annotation bằng strategic merge:

~~~yaml
kustomize:
  patches:
    - target:
        group: apps
        version: v1
        kind: Deployment
        name: orders-api
      patch: |-
        apiVersion: apps/v1
        kind: Deployment
        metadata:
          name: orders-api
          annotations:
            platform.example.com/validation-channel: lab
~~~

Đây là đoạn bổ sung vào `spec.source`, không phải một manifest độc lập. Đọc [Argo CD Kustomize patches](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#patches) để kiểm tra hỗ trợ của phiên bản đang chạy.

Tránh khai báo cùng thay đổi ở cả repository và Application chỉ để “chắc chắn nó được áp dụng”. Chọn nơi thể hiện ý định rõ ràng và kiểm tra đầu ra thực tế.

## 12. Component trực tiếp trong Application và ignoreMissingComponents

Trên phiên bản Argo CD hỗ trợ, có thể thêm component từ Application:

~~~yaml
spec:
  source:
    repoURL: https://git.example.com/labs/argocd-training.git
    targetRevision: main
    path: apps/patch-demo/overlays/minimal
    kustomize:
      components:
        - ../../components/audit
~~~

Đường dẫn component tương đối với Kustomization ở `source.path`. Đoạn trên tạo biến thể minimal có thêm audit; nó khác kết quả local khi chỉ build thư mục minimal mà không đưa component bổ sung vào.

Chỉ dùng **một nơi lựa chọn audit** trong mỗi biến thể: repository overlay hoặc Application. Không giữ cả hai tham chiếu đến cùng component mà chưa xác minh tác động.

`ignoreMissingComponents` cho phép bỏ qua component không tồn tại hoặc thiếu Kustomization theo hành vi tích hợp được tài liệu mô tả. Nó dành cho thiết kế lựa chọn có chủ đích, không phải cách bỏ qua mọi lỗi component.

Nếu audit là bắt buộc của một môi trường, việc bỏ qua thư mục gõ sai tên có thể tạo bộ manifests thiếu cấu hình yêu cầu. Khi đó nên để build thất bại và sửa tham chiếu. Tùy chọn bỏ qua component thiếu cũng không làm một component có patch sai tự trở thành hợp lệ.

Kiểm tra cả CRD Application và phiên bản server. File repository sử dụng Component thành công không tự chứng minh trường `source.kustomize.components` có mặt trên hệ thống Argo CD cũ.

## 13. Di chuyển cú pháp patch cũ có kiểm chứng

Các trường `patchesStrategicMerge` và `patchesJson6902` được đánh dấu deprecated từ Kustomize `v5.0.0`. Deprecated không đồng nghĩa mọi binary đã xóa hỗ trợ ngay. Tài liệu hướng dẫn chuyển sang `patches` và mô tả kế hoạch tương thích theo API Kustomization. Xem [patchesStrategicMerge](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/patchesstrategicmerge/) và [patchesJson6902](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/patchesjson6902/).

Ví dụ cũ:

~~~yaml
patchesStrategicMerge:
  - patch-resources.yaml
~~~

Dạng chuyển đổi:

~~~yaml
patches:
  - path: patch-resources.yaml
~~~

Với JSON patch, giữ target cùng nội dung thao tác khi chuyển:

~~~yaml
patches:
  - path: patch-log-level.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

Không chỉ đổi tên trường rồi giữ nguyên mọi cấu trúc cũ. Một file cũ có `patches` là danh sách chuỗi cũng cần được đối chiếu với cú pháp binary mục tiêu hỗ trợ.

`kustomize edit fix` có thể hỗ trợ chuyển cấu hình. Lệnh này sửa file nguồn, nên thực hiện trong thay đổi có thể review và kiểm tra diff. Sau chuyển đổi, build mọi overlay bị ảnh hưởng bằng phiên bản dự kiến và so sánh manifests trước/sau.

Nếu mục tiêu chỉ là đổi cú pháp, đầu ra tài nguyên cần giữ ý nghĩa triển khai. Đổi tên resource, namespace hoặc mất phần tử list là thay đổi cần giải thích riêng, không coi là hệ quả mặc định phải chấp nhận.

## 14. Quản lý phiên bản Kustomize trong Argo CD

Argo CD cho phép đăng ký thêm binary Kustomize và chọn theo Application. Đặt một chuỗi phiên bản trong Application không tự tải hay cài binary đó.

Ví dụ cấu hình do đội vận hành chuẩn bị:

~~~yaml
data:
  kustomize.path.v5.6.0: /custom-tools/kustomize_5_6_0
~~~

Sau khi binary tương ứng có sẵn và đã được đăng ký trong `argocd-cm`, Application có thể chọn:

~~~yaml
spec:
  source:
    kustomize:
      version: v5.6.0
~~~

Phiên bản `v5.6.0` chỉ minh họa cách ánh xạ tên và đường dẫn, không phải khuyến nghị sử dụng một bản cụ thể. Chọn bản được đội vận hành kiểm chứng với các repository liên quan. Xem [Custom Kustomize versions](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

Các build options chung hoặc theo phiên bản cũng ảnh hưởng kết quả. Không thay cấu hình chung như load restrictor chỉ để làm một overlay lỗi chạy qua khi chưa hiểu đường dẫn và phạm vi truy cập mong muốn.

Trong môi trường có nhiều repo-server replica, giữ binary và cấu hình nhất quán. Một lần local build trên bản mới không đủ để bỏ qua việc kiểm tra môi trường render thực tế.

## 15. Phân loại lỗi trước khi sửa

| Biểu hiện | Lớp cần kiểm tra | Cách điều tra |
| --- | --- | --- |
| Unknown field hoặc không đọc được Kustomization | Cú pháp và binary Kustomize | Xác định phiên bản đang build, đối chiếu cấu trúc trường |
| Application không nhận trường kustomize mới | Tích hợp Argo CD hoặc CRD | Kiểm tra server, CRD và tài liệu đúng phiên bản |
| Không tìm thấy component | Đường dẫn và lựa chọn component | Tính lại path từ source/overlay, xác minh file Kustomization |
| Không tìm thấy target duy nhất | Identity hoặc phạm vi patch | Kiểm tra group, kind, name, namespace và tài nguyên đã load |
| JSON test thất bại | Giả định đầu vào đã đổi | Đọc base và tổ hợp trước patch, sửa ý định hoặc đường dẫn |
| Replace báo thiếu đường dẫn | Trường không tồn tại tại thời điểm patch | Kiểm tra cấu trúc và ngữ nghĩa add/replace |
| List bị mất phần tử | Merge strategy hoặc schema | Đối chiếu loại resource và OpenAPI, xem output từng phần |
| Hai component tạo resource trùng | Thiết kế tổ hợp | Xác định một nơi cung cấp resource hoặc tách trách nhiệm |
| Local đúng nhưng Argo CD khác | Revision, binary, options hoặc Application override | So sánh toàn bộ đầu vào render |
| Build thành công nhưng sync bị từ chối | Kubernetes API, policy hoặc quyền | Xem manifests cuối và lỗi apply, không chỉ sửa patch |

Patch của Kustomize hoạt động trên manifests đầu vào khi build. Nó không phải lệnh patch trực tiếp lên live resource và không tự đọc những trường chỉ có sau khi cluster default hoặc admission mutate.

Vì vậy, một đường dẫn tồn tại trên live Deployment chưa bảo đảm nó tồn tại trong tài liệu mà JSON patch đang xử lý. Đây là lý do cần nhìn đúng bước của quá trình.

## 16. Bài thực hành và bằng chứng cần giữ

Thực hiện trên repository và Application thử nghiệm:

1. Ghi nhận phiên bản Kustomize local và môi trường repo-server.
2. Build minimal, lưu nhận xét về số resource và các trường từ base.
3. Build dev, kiểm tra kết quả strategic merge và LOG_LEVEL debug.
4. Xác nhận audit tạo đủ ConfigMap cùng tham chiếu envFrom.
5. Đổi thứ tự container trong một nhánh thử nghiệm và quan sát JSON test chặn thay đổi sai.
6. Khôi phục đầu vào, sau đó thử thêm annotation có dấu `/` bằng JSON Pointer đã escape.
7. So sánh desired manifests Argo CD với đầu ra local tại cùng revision.
8. Chỉ sync sau khi đã xác nhận phạm vi tài nguyên và cấu hình cần triển khai.

Các lệnh quan sát Application:

~~~powershell
argocd app get patch-demo-dev
argocd app manifests patch-demo-dev
argocd app diff patch-demo-dev
~~~

Nếu cần hard refresh, kiểm tra chính sách auto-sync trước vì việc phát hiện diff mới có thể dẫn đến sync theo chính sách hiện có. Ví dụ Application trong bài chưa bật auto-sync.

Bằng chứng hoàn thành:

~~~text
Argo CD server version:
Application CRD compatibility:
Kustomize binary/version:
Build options:
Repository revision:
Overlay path:
Selected components:
Patch targets:
Expected changes:
Resource identities after build:
Local/Argo CD comparison:
~~~

Bạn hoàn thành bài khi giải thích được patch nào cần merge theo schema, patch nào phụ thuộc vị trí list, component cung cấp gì và phiên bản công cụ nào thực sự tạo ra manifests đã kiểm tra.
