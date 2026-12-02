# Quản lý releaseName, namespace và nhãn theo dõi tài nguyên

## Mục tiêu bài học

Sau bài này, bạn có thể phân biệt tên Application với Helm releaseName, xác định namespace của Application và namespace của tài nguyên được triển khai, đồng thời đọc đúng metadata dùng cho resource tracking. Bạn cũng sẽ biết cách kiểm tra selector và lập kế hoạch khi thay đổi tên hoặc namespace.

Bài thuộc chương **Helm** của module `DEVOPS_ARGO_CD`. Trọng tâm là định danh và quyền quản lý tài nguyên sau render. Một thay đổi có vẻ chỉ là đổi tên có thể làm xuất hiện tài nguyên mới, thay đổi selector hoặc ảnh hưởng phạm vi prune.

## 1. Có nhiều tên và namespace cùng xuất hiện

Xét một Application minh họa:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-prod
  namespace: argocd
spec:
  project: platform-prod
  source:
    repoURL: https://git.example.com/platform/catalog-chart.git
    targetRevision: main
    path: charts/catalog
    helm:
      releaseName: catalog
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-prod
```

Các giá trị này có vai trò riêng:

| Vị trí | Giá trị | Ý nghĩa |
| --- | --- | --- |
| Application metadata.name | catalog-prod | Tên đối tượng Application |
| Application metadata.namespace | argocd | Namespace chứa đối tượng Application |
| source.helm.releaseName | catalog | Tên release đưa vào quá trình Helm render |
| destination.namespace | catalog-prod | Namespace đích cho tài nguyên có phạm vi namespace theo cấu hình |
| Tên tài nguyên render | Phụ thuộc chart | Có thể được tạo từ releaseName, chart name hoặc override |

URL và project trong ví dụ là giả định, cần thay theo môi trường. `metadata.namespace: argocd` không có nghĩa mọi Pod, Service hoặc ConfigMap của ứng dụng sẽ nằm trong namespace argocd.

## 2. releaseName là đầu vào template, không phải tên bắt buộc của mọi tài nguyên

Helm cung cấp `.Release.Name` và `.Release.Namespace` cho template. Chart quyết định sử dụng những giá trị đó thế nào. [Built-in Objects](https://helm.sh/docs/chart_template_guide/builtin_objects/).

Ví dụ:

```yaml
metadata:
  name: {{ .Release.Name }}-config
  namespace: {{ .Release.Namespace }}
```

Với releaseName `catalog`, namespace render `catalog-prod`, kết quả sẽ có:

```yaml
metadata:
  name: catalog-config
  namespace: catalog-prod
```

Chart khác có thể dùng helper tạo tên, key như `fullnameOverride` hoặc tên cố định. Không suy rằng đổi releaseName luôn đổi mọi tên, hoặc không có ảnh hưởng vì chart có override. Cần render trước và đọc các tài nguyên thực tế.

Trong Argo CD, releaseName mặc định bằng tên Application nếu không khai báo override. Việc đặt `source.helm.releaseName` cho phép hai tên khác nhau. [Helm Release Name](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-release-name).

Đây vẫn là luồng Helm tạo manifest cho Argo CD quản lý. Field releaseName không biến Application thành một Helm release độc lập để điều hành song song bằng Helm CLI.

## 3. Phân biệt namespace quản lý, namespace render và namespace tài nguyên

Có thể theo dõi theo chuỗi:

```mermaid
flowchart TD
    A[Application nằm trong namespace quản lý] --> D[spec.destination.namespace]
    D --> H[Namespace mặc định đưa vào Helm render]
    H --> M[Manifest được sinh ra]
    M --> N[metadata.namespace của từng tài nguyên]
    N --> K[Đích thực tế khi đồng bộ]
```

Theo Application Specification, destination namespace chỉ bổ sung cho tài nguyên có phạm vi namespace khi manifest chưa có metadata.namespace. Nó không ghi đè mọi namespace đã được template khai báo. Cấu hình Helm còn có namespace render riêng ở các phiên bản hỗ trợ; khi để trống, mặc định lấy destination namespace. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Ví dụ chart hardcode:

```yaml
metadata:
  name: catalog-config
  namespace: legacy
```

Chỉ đổi destination.namespace sang `catalog-prod` không tự biến dòng `legacy` thành `catalog-prod`. Cần sửa đầu vào/template thích hợp và kiểm tra manifest cuối cùng cùng các giới hạn project/quyền cluster.

Tài nguyên cấp cluster như ClusterRole không được đưa vào namespace bằng cách đặt destination.namespace. Phạm vi tài nguyên thuộc định nghĩa API của Kubernetes.

## 4. Namespace đích tồn tại là một điều kiện khác với render namespace

Helm có thể render chuỗi `namespace: catalog-lab` mà không tạo namespace đó trên cluster. Khi đồng bộ, namespace cần tồn tại hoặc được tạo bằng quy trình phù hợp.

Argo CD có sync option:

```yaml
syncPolicy:
  syncOptions:
    - CreateNamespace=true
```

Tùy chọn này tạo namespace trong destination nếu cần và quyền cho phép. Nó không cấp quyền Kubernetes, không tạo tùy ý mọi namespace hardcode trong chart và không giải quyết xung đột namespace. [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace).

Metadata của namespace có thể được quản lý bằng cơ chế khai báo tương ứng, nhưng cần xác định bên sở hữu, nhất là namespace dùng chung. Đừng gắn tracking metadata vào namespace chia sẻ chỉ để làm nó xuất hiện dưới một Application.

Trong bài thực hành bên dưới, namespace lab được chuẩn bị trước để tách việc quan sát tên và nhãn khỏi việc quản lý vòng đời namespace.

## 5. Nhãn mô tả, selector và tracking có ba vai trò riêng

Một resource có thể có nhãn như:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/instance: catalog
    app.kubernetes.io/component: api
```

Những key này có thể được nhiều công cụ sử dụng. Chỉ thấy một nhãn không đủ để biết nó đang được ai ghi hoặc có tham gia điều kiện chọn tài nguyên không.

| Vai trò | Câu hỏi |
| --- | --- |
| Nhãn mô tả | Đây là ứng dụng/thành phần nào? |
| Selector | Thành phần này chọn những đối tượng nào? |
| Resource tracking | Argo CD liên hệ tài nguyên với Application nào? |

Ví dụ, Service selector chọn **nhãn của Pod**, không phải chỉ nhãn metadata của Service hoặc Deployment. Kubernetes dùng label selector để xác định tập đối tượng phù hợp. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Do đó, khi điều tra Service không có backend, cần đối chiếu selector với Pod thực tế. Việc tên Application và releaseName khác nhau mới là đầu mối, chưa phải kết luận nguyên nhân.

## 6. Biết hệ thống đang dùng phương thức tracking nào

Argo CD có các phương thức:

| Phương thức | Dữ liệu dùng để tracking |
| --- | --- |
| annotation | Annotation tracking-id |
| annotation+label | Annotation tracking-id; nhãn instance còn phục vụ thông tin |
| label | Nhãn instance đã được cấu hình |

Tài liệu stable hiện tại mô tả annotation là mặc định. Hệ thống cũ hoặc có cấu hình riêng có thể khác, nên kiểm tra phiên bản và cấu hình thực tế. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Những key cần nhận diện trong argocd-cm:

```yaml
data:
  application.resourceTrackingMethod: annotation
  application.instanceLabelKey: argocd.argoproj.io/instance
```

Đây là ví dụ các key để đọc, không phải yêu cầu áp dụng cả khối này vào hệ thống. instanceLabelKey liên quan key nhãn khi cơ chế tương ứng dùng/ghi nhãn; đừng suy rằng chỉ đổi key này đã đổi phương thức tracking.

Với quyền đọc cấu hình trên cluster quản lý Argo CD:

```bash
kubectl --context management-cluster -n argocd get configmap argocd-cm -o yaml
```

Thay context và namespace bằng giá trị thật. Nếu key vắng mặt, tra mặc định của phiên bản đang chạy; không áp dụng một mặc định nhớ từ bản khác.

## 7. Vì sao releaseName khác Application có thể gây xung đột nhãn?

Trong chế độ dùng nhãn, Argo CD có thể ghi nhãn instance bằng tên Application, trong khi chart dùng cùng key để thể hiện `.Release.Name`. Tài liệu Helm của Argo CD cảnh báo trường hợp override releaseName có thể ảnh hưởng selector. [Cảnh báo release name và instance label](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/#helm-release-name).

Ví dụ ý định chart:

```text
Application: catalog-prod
Helm release: catalog
Nhãn instance chart dự định: catalog
Nhãn instance tracking dự định: catalog-prod
```

Một key đang mang hai ý nghĩa khác nhau. Nếu các giá trị liên quan đến selector và nhãn được chọn không còn khớp, kết nối hoặc quyền quản lý tập tài nguyên có thể sai.

Không kết luận rằng mọi Application có releaseName khác tên đều hỏng. Với annotation tracking, hoặc chart không phụ thuộc key bị thay, kết quả có thể bình thường. `annotation+label` vẫn có nhãn thông tin được ghi, nên cũng cần kiểm tra tác động thực tế của nhãn đó.

Cách điều tra là đọc manifest sau xử lý và tài nguyên live, xác định key nào được ghi ở vị trí nào. Không giả định Argo CD sửa mọi nhãn nested hoặc mọi selector giống nhau trong tất cả phiên bản.

## 8. Selector phải khớp đúng nhãn tại đúng vị trí

Một ví dụ rút gọn:

```yaml
# Service
spec:
  selector:
    app.kubernetes.io/name: catalog
    app.kubernetes.io/instance: catalog
```

```yaml
# Deployment: phần Pod template
spec:
  template:
    metadata:
      labels:
        app.kubernetes.io/name: catalog
        app.kubernetes.io/instance: catalog
```

Hai đoạn cùng khớp là điều kiện cần để Service chọn các Pod phù hợp theo các key đó. Nếu nhãn Pod thực tế là `catalog-prod` nhưng selector vẫn đòi `catalog`, selector không chọn Pod ấy.

Đọc riêng ba vị trí khi kiểm tra Deployment:

```text
metadata.labels                     → Nhãn của Deployment
spec.selector                       → Điều kiện Deployment chọn Pod
spec.template.metadata.labels       → Nhãn dự định của Pod mới
```

Không sửa một vị trí rồi cho rằng cả ba đã đổi. Với Deployment apps/v1, selector có giới hạn bất biến sau khi tạo; một lần thay nhãn có thể đòi hỏi kế hoạch thay thế tài nguyên, không phải patch tùy ý. [Deployment selectors](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#label-selector-updates).

Tránh bật Force hoặc Replace chỉ để vượt lỗi chưa hiểu. Trước tiên xác định định danh, selector và ảnh hưởng tới workload/dữ liệu.

## 9. Chọn cách đặt tên theo mục tiêu quản lý

Có thể cân nhắc các lựa chọn:

| Nhu cầu | Thiết kế cần xem xét |
| --- | --- |
| Ít khác biệt và dễ đọc | Giữ releaseName mặc định theo Application nếu chart phù hợp |
| Tên Application chứa môi trường nhưng resource dùng tên ổn định | Override releaseName sau khi kiểm tra render và tracking |
| Giảm va chạm giữa nhãn chart và tracking | Phương thức annotation hoặc key nhãn riêng theo chuẩn nền tảng |
| Nhiều instance Argo CD cùng tác động một cluster | Installation identity và phạm vi quản lý rõ ràng |

Đổi phương thức/key tracking là cấu hình của cả hệ thống Argo CD. Không xử lý như một tùy chọn riêng của chart. Cần kế hoạch chuyển đổi metadata, quan sát ứng dụng và kiểm soát prune theo phiên bản thực tế.

Với nhiều Argo CD instance, cơ chế installation ID giúp phân biệt dấu vết tracking; nó không tự biến hai cấu hình cạnh tranh cùng một resource thành thiết kế hợp lệ. Vẫn cần một bên có thẩm quyền quản lý cho mỗi tài nguyên cụ thể.

Bài lab không yêu cầu đổi argocd-cm. Mục tiêu là nhận diện cơ chế đang dùng và kiểm tra kết quả.

## 10. Thực hành chart quan sát tên và namespace

Chuẩn bị một chart nhỏ trong repository thực hành:

```text
charts/identity-demo/
├── Chart.yaml
└── templates/
    └── configmap.yaml
```

File `charts/identity-demo/Chart.yaml`:

```yaml
apiVersion: v2
name: identity-demo
version: 0.1.0
type: application
```

File `charts/identity-demo/templates/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: {{ .Release.Name }}-config
  namespace: {{ .Release.Namespace }}
  labels:
    app.kubernetes.io/name: identity-demo
    app.kubernetes.io/instance: {{ .Release.Name | quote }}
data:
  renderRelease: {{ .Release.Name | quote }}
  renderNamespace: {{ .Release.Namespace | quote }}
```

Chart chỉ tạo ConfigMap, không có selector hoặc workload. Hai field data giữ lại đầu vào render để bạn so sánh với metadata tracking mà Argo CD có thể thêm/đổi.

Render từ root repository:

```bash
helm template catalog ./charts/identity-demo --namespace catalog-lab
```

Các giá trị cần thấy:

```text
metadata.name:            catalog-config
metadata.namespace:       catalog-lab
Nhãn instance từ chart:    catalog
data.renderRelease:       catalog
data.renderNamespace:     catalog-lab
```

Lệnh chỉ render local. Chưa có ConfigMap nào được tạo trong cluster bởi bước này.

## 11. Quan sát Application có tên khác releaseName

Giả định Argo CD đã hoạt động, repository đọc được, project cho phép nguồn/đích và namespace `catalog-lab` được chuẩn bị. Không có Application khác quản lý cùng ConfigMap.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-identity-lab
  namespace: argocd
spec:
  project: platform-lab
  source:
    repoURL: https://git.example.com/platform/gitops-demo.git
    targetRevision: main
    path: charts/identity-demo
    helm:
      releaseName: catalog
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-lab
```

Thay URL ví dụ bằng nguồn thật; xác nhận commit thực tế khi quan sát. Ví dụ không bật automated sync để có thời điểm đọc manifest và diff trước khi áp dụng.

```bash
argocd app get catalog-identity-lab --refresh
argocd app manifests catalog-identity-lab
argocd app diff catalog-identity-lab
```

Kiểm tra tên và namespace của ConfigMap đúng dự kiến. Sau khi diff được chấp thuận trong lab, sync theo quy trình đang dùng và đọc tài nguyên live tại đúng context:

```bash
kubectl --context lab-cluster -n catalog-lab get configmap catalog-config -o yaml
```

Thay context thật của cluster đích. So sánh:

- data.renderRelease có vẫn là `catalog` không?
- data.renderNamespace có là `catalog-lab` không?
- Có tracking annotation hay nhãn tracking nào?
- Nhãn instance có mang giá trị chart ban đầu hay bị cơ chế đang dùng thay đổi?

Kết quả metadata phụ thuộc cấu hình tracking. Đừng chỉnh tay annotation hoặc label để ép đầu ra giống ảnh chụp từ một hệ thống khác.

## 12. Tracking, ownerReferences và định danh Kubernetes không thay thế nhau

Argo CD dùng tracking để liên hệ tài nguyên với Application. Kubernetes dùng ownerReferences cho quan hệ chủ sở hữu/phụ thuộc và garbage collection, như ReplicaSet với Deployment. Nhãn theo dõi không tự tạo một ownerReference tương đương. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

Khi xem phạm vi tài nguyên cần nghĩ tới cluster, loại/group tài nguyên, namespace và name. Hai ConfigMap cùng tên ở hai namespace khác nhau là hai tài nguyên khác nhau; UID còn phân biệt những lần tạo lại cùng tên. [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/).

Vì thế, cùng releaseName ở hai namespace chưa chắc xung đột tài nguyên có namespace. Nhưng chart vẫn có thể tạo ClusterRole, CRD hoặc tài nguyên tên cố định cấp cluster. Không lấy việc namespace khác nhau làm bằng chứng toàn bộ chart đã được cô lập.

Tương tự, nhãn instance khác nhau không làm hai Application được quyền quản lý cùng một resource có cùng định danh.

## 13. Ngăn hai Application tranh một tài nguyên

Giả sử hai Application cùng cluster/namespace, cùng chart và cùng releaseName. Nếu template sinh cùng tên resource, chúng có thể nhắm tới cùng đối tượng dù metadata.name của Application khác nhau.

Một tùy chọn hỗ trợ phát hiện là:

```yaml
syncPolicy:
  syncOptions:
    - FailOnSharedResource=true
```

Argo CD có thể làm sync thất bại khi gặp resource đã được Application khác quản lý theo cơ chế hỗ trợ. [Fail On Shared Resource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

Tùy chọn này hỗ trợ bảo vệ; thiết kế vẫn cần kiểm tra danh tính tài nguyên, nguồn sở hữu và mọi controller bên ngoài. Nó không phải cơ chế phối hợp để hai bên cùng ghi những spec cạnh tranh.

Không thử tạo Application thứ hai lên tài nguyên production chỉ để xem tracking thay đổi thế nào. Bài lab có thể dự đoán xung đột bằng cách render và so định danh trước khi đồng bộ.

## 14. Đổi releaseName, tên Application hoặc namespace cần một kế hoạch chuyển đổi

Mỗi thay đổi tác động khác nhau:

| Thay đổi | Điều phải kiểm tra |
| --- | --- |
| releaseName | Tên resource, label, selector, reference và chart helper |
| Tên Application | Đối tượng Application mới, tracking và nguồn sinh nó |
| destination namespace | Manifest thực sự đổi namespace chưa; tài nguyên và dữ liệu ở đích mới |
| Key/phương thức tracking | Phạm vi toàn hệ thống và metadata hiện có |

Đổi releaseName có thể làm manifest sinh tài nguyên tên mới và bỏ tên cũ khỏi desired. Khi prune được phép, vòng đời tài nguyên cũ là vấn đề thực tế; khi chưa prune, tài nguyên cũ có thể còn tồn tại.

Đổi namespace không di chuyển nguyên đối tượng Kubernetes sang namespace mới. Cần xét Secret, PVC/dữ liệu, cấu hình mạng, Service DNS, quyền và những reference có namespace. Tên mới cũng không tự di chuyển dữ liệu hoặc chuyển traffic.

Quy trình chuẩn bị gồm render cả cấu hình cũ/mới, so danh tính và reference, xác định bên sở hữu, lập bước chuyển traffic/dữ liệu phù hợp và chỉ dọn tài nguyên cũ sau khi kiểm chứng. Với ApplicationSet hoặc Application do Git quản lý, sửa tại nguồn sở hữu đúng thay vì chỉ đổi Application con.

## 15. Điều tra theo bằng chứng cụ thể

| Dấu hiệu | Kiểm tra đầu tiên |
| --- | --- |
| Resource nằm sai namespace | metadata.namespace sau render, namespace render và destination |
| Service không có backend mong đợi | Service selector, Pod labels, namespace và readiness |
| Nhãn instance khác releaseName | Phương thức tracking, key đang dùng và bên ghi nhãn |
| Có tài nguyên cũ sau đổi tên | Desired mới, tracking và chính sách prune |
| Shared resource warning | Định danh tài nguyên và Application hiện quản lý |
| Không tạo được namespace | Namespace đích, sync option và quyền thực tế |
| Selector immutable | Thay đổi selector cũ/mới và kế hoạch thay thế |

Nếu điều tra ứng dụng có Service và Pod trong lab, có thể xem:

```bash
kubectl --context lab-cluster -n catalog-lab get service catalog -o yaml
kubectl --context lab-cluster -n catalog-lab get pods --show-labels
```

Những tài nguyên này không được chart ConfigMap của bài tạo; chỉ dùng lệnh khi chúng có thật trong bài thực hành riêng. Không thay releaseName hoặc key tracking theo phỏng đoán trước khi chỉ ra field nào không khớp.

## 16. Tự kiểm tra

Một Application tên `catalog-prod` đặt releaseName `catalog` và destination namespace `catalog-prod`. Chart hardcode một ConfigMap ở namespace `legacy`, dùng nhãn instance theo release name và tạo một ClusterRole có tên cố định.

Hãy giải thích:

1. Namespace chứa Application có quyết định namespace ConfigMap không?
2. Đổi destination có tự sửa namespace hardcode không?
3. Cần đọc gì để biết nhãn instance có bị tracking tác động?
4. Vì sao namespace khác chưa đủ cô lập ClusterRole tên cố định?
5. Trước khi đổi releaseName, bạn phải so tên, selector và reference nào?

Hoàn thành bài khi bạn phân biệt được **tên dùng để quản lý Application, tên đưa vào Helm render, định danh tài nguyên Kubernetes và dấu vết tracking**. Khi đó, việc đổi tên hoặc namespace có thể được đánh giá bằng manifest và vòng đời cụ thể.