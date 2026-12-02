# Tổ chức base và overlay theo mục đích triển khai

Kustomize giúp giữ một bộ cấu hình Kubernetes dùng chung và mô tả phần khác biệt của từng đích triển khai. Với Argo CD, thư mục được Application trỏ đến trở thành điểm bắt đầu để tạo desired manifests. Vì vậy, cách tổ chức base và overlay ảnh hưởng trực tiếp đến phạm vi thay đổi, khả năng review và việc xác định môi trường nhận thay đổi.

Bài học hướng dẫn xây một base cho ứng dụng orders và hai overlay dev, prod. Bạn sẽ biết thay đổi nào thuộc base, thay đổi nào thuộc overlay, cách build từng đích và cách kết nối cấu trúc đó với Application.

Các tên registry, repository và tag image là dữ liệu minh họa. Có thể build manifests mà không cần image thật; để chạy workload, cần thay bằng image phù hợp của môi trường thực hành.

## 1. Base và overlay là quan hệ tham chiếu

**Base** là một Kustomization được Kustomization khác tham chiếu. Nó thường chứa các tài nguyên và thiết lập dùng chung. Base không cần biết overlay nào sẽ sử dụng mình.

**Overlay** là một Kustomization sử dụng base rồi bổ sung hoặc điều chỉnh cấu hình để tạo một biến thể triển khai. Một overlay cũng có thể trở thành base của lớp khác. Các định nghĩa này được trình bày trong [Kustomize Glossary](https://kubectl.docs.kubernetes.io/references/kustomize/glossary/#base).

~~~mermaid
flowchart LR
    B["Base orders: Deployment + Service"] --> D["Overlay dev"]
    B --> P["Overlay prod"]
    D --> DR["Desired manifests dev"]
    P --> PR["Desired manifests prod"]
    DR --> DA["Application orders-dev"]
    PR --> PA["Application orders-prod"]
~~~

Mũi tên thể hiện quan hệ sử dụng cấu hình. Dev và prod không dùng chung một Deployment trong cluster chỉ vì chúng dùng chung file base. Chúng tạo ra các tài nguyên có danh tính và đích triển khai riêng.

Tên thư mục `base` và `overlays` là quy ước dễ đọc, không phải từ khóa làm Kustomize tự suy ra quan hệ. Quan hệ thật nằm trong `kustomization.yaml`, chẳng hạn trường `resources` tham chiếu `../../base`.

## 2. Chọn mục đích của từng overlay trước khi chia thư mục

Một overlay nên trả lời rõ: **bộ manifests này dành cho lần triển khai nào**?

Mục đích có thể là:

- Một môi trường: dev, staging, prod.
- Một cluster hoặc vùng triển khai: prod-hanoi, prod-hcm.
- Một loại cài đặt: nội bộ, public hoặc có khả năng tích hợp riêng.
- Một instance dành cho một nhóm sử dụng, nếu mỗi instance có vòng đời riêng.

Không cần tạo tất cả các lớp ngay từ đầu. Với một ứng dụng chỉ có dev và prod, hai overlay ngang hàng thường dễ hiểu hơn nhiều tầng kế thừa.

| Câu hỏi | Quyết định cấu trúc |
| --- | --- |
| Hai đích có chung cùng loại tài nguyên và chỉ khác một số cấu hình? | Dùng chung base, tạo overlay riêng |
| Một thay đổi phải đi vào mọi đích cùng lúc? | Cân nhắc đặt trong base |
| Thay đổi chỉ đúng cho một môi trường hoặc instance? | Đặt trong overlay tương ứng |
| Hai hệ thống có vòng đời và quyền quản lý rất khác nhau? | Cân nhắc base hoặc Application riêng |
| Một khả năng tùy chọn được nhiều overlay chọn độc lập? | Cân nhắc component sau khi nhu cầu đã rõ |

“Dùng chung” cần dựa trên ý nghĩa cấu hình. Hai YAML giống vài dòng chưa đủ để gom vào một base lớn cho mọi ứng dụng. Một base quá tổng quát có thể buộc overlay liên tục xóa và sửa phần không cần thiết.

## 3. Cấu trúc repository cho ví dụ

~~~text
runtime-config/
├── apps/
│   └── orders/
│       ├── base/
│       │   ├── kustomization.yaml
│       │   ├── deployment.yaml
│       │   └── service.yaml
│       └── overlays/
│           ├── dev/
│           │   └── kustomization.yaml
│           └── prod/
│               ├── kustomization.yaml
│               └── patch-resources.yaml
└── applications/
    ├── orders-dev.yaml
    └── orders-prod.yaml
~~~

Cấu trúc phân tách hai loại thông tin:

- `apps/orders` mô tả tài nguyên ứng dụng và các biến thể cấu hình.
- `applications` mô tả cách Argo CD lấy nguồn và triển khai từng biến thể.

Bài này quy ước namespace đích do nền tảng chuẩn bị trước. Base không tạo namespace và hai overlay chỉ gán namespace cho tài nguyên namespaced.

Đối với nhiều ứng dụng, có thể dùng cách tổ chức theo môi trường ở cấp trên. Điều cần giữ là từ một Application có thể tìm ra chính xác thư mục build, các base liên quan và chủ sở hữu thay đổi. Không có một cây thư mục duy nhất phù hợp mọi tổ chức.

## 4. Tạo base với tài nguyên dùng chung

`apps/orders/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
~~~

`apps/orders/base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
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
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
~~~

`apps/orders/base/service.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Base xác định cấu trúc chung: một Deployment, một Service, selector nhất quán và cổng dùng chung. Các giá trị tài nguyên chỉ minh họa cách tổ chức; sizing thực tế cần dựa trên workload.

Base chưa đặt `metadata.namespace` vì đích triển khai sẽ quyết định namespace. Việc chưa có namespace không làm base tự chọn dev hay prod.

`kustomization.yaml` là chỉ dẫn cho Kustomize, khác với một Deployment gửi trực tiếp lên Kubernetes API. Kustomize đọc các tài nguyên được khai báo, áp dụng biến đổi rồi xuất ra manifests Kubernetes. Quy trình build được mô tả trong [Declarative Management Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

## 5. Tạo overlay dev cho thử nghiệm

`apps/orders/overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: orders-dev

replicas:
  - name: orders-api
    count: 1

images:
  - name: registry.example.com/orders-api
    newTag: 1.1.0-rc1

labels:
  - pairs:
      platform.example.com/environment: dev
    includeSelectors: false
    includeTemplates: true
~~~

Overlay dev thay ba nhóm thông tin:

1. Namespace thành `orders-dev`.
2. Số replica thành `1` và image tag thành `1.1.0-rc1`.
3. Thêm nhãn môi trường vào metadata và Pod template, giữ selector ứng dụng theo thiết kế base.

`resources: ../../base` là đường dẫn tính từ thư mục overlay dev. Nó không tính từ thư mục hiện tại của shell hay từ gốc repository Argo CD.

Đây là khai báo kết quả mong muốn. Không cần sao chép toàn bộ Deployment sang dev chỉ để đổi hai trường. Các khả năng như `images` và `replicas` phù hợp khi thay đổi đúng loại trường mà transformer hỗ trợ.

Nhãn môi trường trong ví dụ không được thêm vào selector vì đã đặt `includeSelectors: false`. Tùy chọn `includeTemplates` cho phép thêm vào Pod template. Đối chiếu khả năng với phiên bản Kustomize đang sử dụng; tham khảo [labels transformer](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/labels/).

## 6. Tạo overlay prod với khác biệt có chủ đích

`apps/orders/overlays/prod/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: orders-prod

replicas:
  - name: orders-api
    count: 3

images:
  - name: registry.example.com/orders-api
    newTag: 1.0.0

labels:
  - pairs:
      platform.example.com/environment: prod
    includeSelectors: false
    includeTemplates: true

patches:
  - path: patch-resources.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

`apps/orders/overlays/prod/patch-resources.yaml`:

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
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

Patch chỉ mô tả phần khác biệt về resources của container `api`. Với Deployment chuẩn trong ví dụ, tên container giúp strategic merge xác định đúng phần tử cần điều chỉnh. Không áp dụng máy móc giả định merge list này cho mọi custom resource.

`target` giới hạn patch vào Deployment dự kiến. Tên file `patch-resources.yaml` không tự làm file trở thành patch: nó được sử dụng vì `kustomization.yaml` tham chiếu trong `patches`.

Kustomize hỗ trợ patch dạng strategic merge và JSON patch; chọn dạng thể hiện thay đổi rõ ràng, không cần trộn cả hai cho một chỉnh sửa đơn giản. Tham khảo [patches](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/patches/).

Prod chọn tag khác dev để minh họa hai đích có quyết định phát hành riêng. Trong vận hành, có thể chọn digest image đã kiểm chứng khi cần khóa nội dung.

## 7. Dự đoán kết quả của từng điểm build

| Thuộc tính | Base | Overlay dev | Overlay prod |
| --- | --- | --- | --- |
| Namespace được render | Chưa đặt | `orders-dev` | `orders-prod` |
| Deployment name | `orders-api` | `orders-api` | `orders-api` |
| Replicas | `2` | `1` | `3` |
| Image tag | `1.0.0` | `1.1.0-rc1` | `1.0.0` |
| CPU request container api | `100m` | `100m` | `250m` |
| Memory limit container api | `256Mi` | `256Mi` | `512Mi` |
| Nhãn môi trường | Chưa đặt | `dev` | `prod` |
| Service type | `ClusterIP` | `ClusterIP` | `ClusterIP` |

Hai Deployment cùng tên `orders-api` không xung đột trong ví dụ vì nằm ở namespace khác nhau. Nếu hai overlay cùng xuất Deployment với cùng tên vào cùng cluster và namespace, tên thư mục dev/prod không tạo ra sự tách biệt.

Build base có thể hữu ích để kiểm tra cấu hình chung, nhưng kết quả đó chưa phải mục tiêu triển khai đã chọn trong bài. Dev và prod dùng kết quả build overlay tương ứng.

Base có khả năng được build không có nghĩa cần một Application riêng để triển khai base trước. Overlay đã đưa tài nguyên của base vào kết quả cuối.

## 8. Build từng overlay trước khi nối với cluster

Từ gốc repository:

~~~powershell
kubectl kustomize ./apps/orders/base
kubectl kustomize ./apps/orders/overlays/dev
kubectl kustomize ./apps/orders/overlays/prod
~~~

Hoặc dùng binary Kustomize độc lập:

~~~powershell
kustomize build ./apps/orders/overlays/dev
kustomize build ./apps/orders/overlays/prod
~~~

Các lệnh build trên tạo manifests, không apply tài nguyên lên cluster. Kiểm tra:

- Đủ Deployment và Service.
- Namespace, image và replicas đúng bảng dự đoán.
- Container `api` vẫn giữ cổng cùng các trường không bị patch thay thế.
- Service selector vẫn khớp nhãn Pod.
- Không có tài nguyên prod lẫn trong kết quả dev hoặc ngược lại.

Khi so sánh hai kết quả, không coi thứ tự các đối tượng hoặc các khóa YAML là ý nghĩa triển khai duy nhất. Cần đối chiếu danh tính tài nguyên và trường cấu hình.

Phiên bản Kustomize nhúng trong kubectl, binary độc lập và công cụ trên repo-server có thể khác nhau. Ghi lại công cụ dùng để kiểm tra và đối chiếu với cấu hình Argo CD nếu local build khác desired manifests.

Build thành công chưa xác nhận image tồn tại, namespace có sẵn hoặc AppProject cho phép sync. Những kiểm tra đó thuộc các lớp sau của quy trình.

## 9. Application phải trỏ đúng overlay

Application dev, lưu ở `applications/orders-dev.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: apps/orders/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Application prod tương tự nhưng chọn đúng đích:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-prod
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: apps/orders/overlays/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-prod
~~~

Thay repository và destination theo môi trường thực hành. Hai Application chưa bật auto-sync trong các manifest này.

Khi có `kustomization.yaml` tại đường dẫn nguồn, Argo CD có thể dùng Kustomize để render. Muốn triển khai overlay, `spec.source.path` cần trỏ vào overlay đó; tham khảo [Argo CD Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Không trỏ Application dev vào `apps/orders/base` rồi kỳ vọng Argo CD tự chọn thư mục dev ở bên cạnh. Cũng không trỏ vào thư mục `overlays` chỉ vì nó chứa cả hai đích; điểm build phải có Kustomization mô tả kết quả bạn muốn.

Argo CD còn cho phép một số override Kustomize trực tiếp trong Application. Trong ví dụ, khác biệt môi trường được giữ trong overlay để dễ truy vết. Nếu hệ thống thật có override image, replicas hoặc patch tại Application, phải tính cả những đầu vào đó khi đối chiếu local build.

## 10. Giữ namespace và danh tính tài nguyên nhất quán

Trường `namespace` trong Kustomization biến đổi namespace của những tài nguyên phù hợp trong kết quả build. Nó không tự tạo một Namespace object chỉ vì bạn đặt tên ở đây. Xem [Kustomize namespace](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/namespace/).

Trong ví dụ:

~~~text
Overlay dev namespace: orders-dev
Application destination.namespace: orders-dev
Namespace đã được nền tảng tạo: orders-dev
~~~

Giữ ba thông tin nhất quán giúp tránh việc Application trỏ đích dev nhưng manifests đã mang namespace prod. Không dựa vào destination để “sửa lại” mọi namespace khai báo trong manifests.

Có hai cách tổ chức namespace thường dùng:

- Đội nền tảng quản lý namespace bằng một phạm vi riêng; overlay ứng dụng chỉ sử dụng namespace đó.
- Overlay chứa cả Namespace resource và đội ứng dụng được giao quyền quản lý vòng đời namespace.

Chọn rõ một cách. Nếu nhiều Application cùng khai báo một Namespace resource, cần giải quyết quyền quản lý dùng chung trước khi bật prune hay xóa ứng dụng.

Các resource cluster-scoped như ClusterRole hoặc CRD không được tách biệt bằng namespace dev/prod. Đưa chúng vào base sẽ khiến mọi overlay cùng chứa chúng. Cần quyết định chúng thuộc một Application nền tảng riêng hay có cơ chế sở hữu rõ ràng.

`namePrefix` và `nameSuffix` có thể thay đổi tên tài nguyên, nhưng không thay thế việc chọn đúng namespace hoặc quyền. Đổi tên sau triển khai có thể tạo tài nguyên mới và khiến tên cũ trở thành đối tượng cần prune. Kiểm tra cả các trường tham chiếu trước khi thực hiện.

## 11. Chọn nơi đặt thay đổi bằng phạm vi ảnh hưởng

Hãy hỏi: “Thay đổi này đúng với những overlay nào, và các đích đó có nên nhận nó cùng lúc không?”

| Thay đổi | Vị trí thường phù hợp trong ví dụ |
| --- | --- |
| Sửa tên cổng chung mà ứng dụng và Service cùng dùng | Base |
| Đổi image dev để thử bản mới | Overlay dev |
| Tăng replica prod | Overlay prod |
| Bổ sung thiết lập bắt buộc cho mọi Pod orders | Base, sau khi kiểm tra tất cả overlay |
| Thêm endpoint chỉ đúng với môi trường prod | Overlay prod hoặc cấu hình được overlay prod tham chiếu |
| Tạo tài nguyên platform dùng chung nhiều ứng dụng | Phạm vi platform riêng, nếu vòng đời và quyền khác |

Đây là quy tắc thiết kế cho ví dụ, không phải lệnh bắt buộc của Kustomize. Nếu yêu cầu phát hành của tổ chức khác, cấu trúc cần phản ánh điều đó.

Cẩn thận với thay đổi base khi mọi Application cùng theo dõi branch `main`. Dù pull request chỉ sửa một file, tất cả overlay tham chiếu base đó có thể tạo desired manifests mới. Nếu prod bật auto-sync, base chung không tạo ra hàng rào chờ dev kiểm chứng.

Một số cách quản lý có chủ đích gồm pin revision cho môi trường, tách bước cập nhật reference hoặc tổ chức promotion theo cấu hình đã kiểm chứng. Cần chọn theo quy trình phát hành; chỉ chia thư mục dev/prod chưa tự tạo kiểm soát promotion.

Trong một repository chứa cả dev và prod, sửa overlay dev không nhất thiết đổi prod. Nhưng muốn kết luận phạm vi, cần kiểm tra đồ thị tham chiếu và kết quả build, không chỉ nhìn tên file đã sửa.

## 12. Giữ đồ thị cấu hình đơn giản và dễ đọc

Tổ chức base/overlay là một đồ thị tham chiếu. Một số lựa chọn làm đồ thị khó theo dõi:

**Overlay prod kế thừa trực tiếp overlay dev.** Cách này có thể vô tình kéo image thử nghiệm, endpoint dev hoặc cấu hình debug vào prod. Nếu hai môi trường có phần chung, thường nên đặt phần chung vào base phù hợp rồi để chúng là hai đích ngang hàng.

**Đưa mọi ứng dụng vào một base lớn.** Mỗi overlay sau đó phải xóa nhiều resource không cần thiết. Dấu hiệu này cho thấy ranh giới base chưa theo mục đích chung.

**Một trường được sửa ở nhiều nơi.** Ví dụ replica được đặt trong manifest, nhiều patch, transformer và Application override. Dù có thể build được, việc tìm nơi có thẩm quyền trở nên khó khăn. Chọn một nơi chủ yếu để thể hiện khác biệt môi trường.

**Thêm tầng chỉ để giảm vài dòng YAML.** Kế thừa quá sâu khiến một thay đổi nhỏ đòi hỏi đọc nhiều thư mục. Chỉ tạo tầng khi nó mang ý nghĩa chung rõ ràng và có chủ sở hữu.

**Tham chiếu vòng hoặc đưa cùng tài nguyên vào nhiều đường.** Kết quả có thể lỗi build hoặc xuất hiện danh tính tài nguyên trùng. Không dùng việc đổi tên file để xử lý một xung đột về identity.

Nếu một khả năng tùy chọn cần tái sử dụng, Kustomize component có thể đóng gói resource và patch để overlay lựa chọn. Nó không phải lý do tách mọi patch đơn lẻ thành component. Khả năng hỗ trợ phụ thuộc phiên bản; tham khảo [Argo CD Kustomize components](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#components).

## 13. Phân biệt tái sử dụng file và quản lý tài nguyên

Hai overlay cùng đọc một file base là tái sử dụng cấu hình. Hai Application cùng ghi một Deployment là xung đột quyền quản lý.

Ví dụ gây xung đột:

~~~text
Application A:
  path: apps/orders/base
  destination namespace: orders-dev

Application B:
  path: apps/orders/overlays/dev
  destination namespace: orders-dev
~~~

Cả hai có thể tạo Deployment `orders-api` và Service `orders-api` trong cùng đích. Application A mong replicas `2`, Application B mong replicas `1`. Chúng không phải quan hệ “base được cài trước, overlay được cài sau”.

Trong cách tổ chức của bài, chỉ triển khai kết quả overlay bằng Application tương ứng. Base được sử dụng trong quá trình build.

Argo CD có tùy chọn `FailOnSharedResource=true` giúp phát hiện tài nguyên đã được Application khác quản lý, nhưng cần hiểu phạm vi và không xem đây là cách thay thế thiết kế ownership. Xem [Sync Options — shared resource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

Kubernetes controller tạo resource con là quan hệ khác. Deployment sinh ReplicaSet và Pod không có nghĩa phải đưa cả ReplicaSet, Pod vào base để Argo CD quản lý trực tiếp.

Đối với tài nguyên dùng chung, ghi rõ Application nào quản lý vòng đời và Application nào chỉ tham chiếu. Sự phân công này đặc biệt quan trọng trước khi xóa resource khỏi base hoặc bật prune.

## 14. Dùng remote base và bí mật có chủ đích

Base có thể nằm trong cùng repository hoặc ở nguồn từ xa. Local base giúp mọi cấu hình trong ví dụ thay đổi cùng một Git revision và không phát sinh thêm nguồn tải trong bước build.

Với remote base, cần giữ thêm thông tin:

- Nguồn và revision cụ thể của base.
- Ai được quyền thay đổi base đó.
- Cách repo-server truy cập, xác thực và kiểm tra trust.
- Những overlay chịu ảnh hưởng khi thay reference.

Một base theo branch thay đổi được là đầu vào có thể thay đổi độc lập với commit overlay. Khi cần tái tạo cấu hình, khóa reference phù hợp và kiểm tra chính sách lưu giữ nguồn.

Private remote base không tự được truy cập chỉ vì Argo CD đã lưu credential cho một repository khác. Tích hợp có các giới hạn về credential kế thừa; cần đối chiếu với [Private Remote Bases](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#private-remote-bases).

Đối với cấu hình nhạy cảm, overlay có thể ghi tham chiếu đến Secret do cơ chế khác quản lý. Không sao chép mật khẩu thật vào base chung chỉ vì nhiều môi trường cần cùng tên biến. Secret riêng môi trường và cơ chế bootstrap cần có phạm vi quyền phù hợp.

Kustomize tổ chức và biến đổi manifests; nó không tự biến dữ liệu Secret dạng rõ trong Git thành một quy trình bảo vệ bí mật hoàn chỉnh.

## 15. Kiểm tra thay đổi theo từng đích triển khai

Một thay đổi base cần kiểm tra mọi overlay phụ thuộc. Một thay đổi overlay prod cần kiểm tra ít nhất prod và những lớp có liên quan.

Quy trình đề xuất cho pull request:

1. Xác định những overlay phụ thuộc các file bị sửa.
2. Build các điểm đích đó bằng phiên bản công cụ phù hợp.
3. Xem thay đổi danh tính tài nguyên: group, kind, namespace, name.
4. Xem thay đổi chức năng: image, replicas, selector, resources, cấu hình.
5. Kiểm tra resource bị bỏ khỏi đầu ra và tác động prune.
6. Đối chiếu Application path, revision cùng destination.

Có thể kiểm tra lần lượt các điểm build trong ví dụ:

~~~powershell
$buildTargets = @(
  './apps/orders/overlays/dev',
  './apps/orders/overlays/prod'
)

foreach ($buildTarget in $buildTargets) {
  kubectl kustomize $buildTarget
  if ($LASTEXITCODE -ne 0) {
    throw "Kustomize build failed: $buildTarget"
  }
}
~~~

Đây là mẫu kiểm tra build, chưa thay thế validation API hay thử hoạt động ứng dụng. Không cần tạo một bản YAML render rồi chỉnh tay làm nguồn thứ hai: thay đổi nên nằm trong base, overlay hoặc đầu vào quản lý có chủ đích.

Sau khi Application được cấu hình, kiểm tra bằng Argo CD:

~~~powershell
argocd app get orders-dev
argocd app manifests orders-dev
argocd app diff orders-dev
argocd app get orders-prod
argocd app manifests orders-prod
argocd app diff orders-prod
~~~

Các lệnh trên giúp nối kết quả local với desired manifests mà Argo CD thực sự tạo. Nếu lệch nhau, điều tra revision, path, phiên bản Kustomize và Application override trước khi sửa live resources.

## 16. Bài thực hành và câu hỏi tự kiểm tra

Với repository mẫu, hoàn thành lần lượt:

1. Tạo base và build thành công.
2. Tạo overlay dev, xác nhận namespace, tag image và một replica.
3. Tạo overlay prod, xác nhận ba replica và resource patch.
4. Tạo Application trỏ đúng overlay trong môi trường thử nghiệm.
5. Chỉ xem manifests và diff trước; chưa bật auto-sync.
6. Đổi image dev và chứng minh prod không đổi trong cấu trúc hiện tại.
7. Sửa một trường chung ở base, build cả hai overlay và giải thích phạm vi ảnh hưởng.
8. Thực hiện sync khi đã xác nhận image thật, namespace và quyền triển khai.

Thử nghiệm lỗi có kiểm soát: đổi Application dev sang path base, xem desired manifests khác dự đoán như thế nào, rồi khôi phục cấu hình qua nguồn quản lý. Không sync biến thể sai lên môi trường dùng chung.

Bạn cần trả lời được:

- Base có biết danh sách overlay dùng nó không?
- Tại sao `../../base` phải đặt trong `resources`?
- Vì sao không cần cài base trước overlay?
- Thay đổi base nào làm dev và prod cùng đổi?
- Hai tài nguyên cùng tên được tách biệt bằng yếu tố nào?
- Namespace trong Kustomization có tự tạo Namespace resource không?
- Vì sao thư mục overlay không phải ranh giới quyền Kubernetes?
- Ở đâu ghi lại quyết định promotion vào prod?

Mẫu mô tả một đích triển khai:

~~~text
Application:
Git repository and revision:
Kustomize build path:
Base references:
Purpose of overlay:
Target cluster/namespace:
Namespace lifecycle owner:
Environment differences:
Shared-resource ownership:
Kustomize version used for validation:
Expected resource identities:
Validation result:
~~~

Bài thực hành đạt yêu cầu khi từ một Application bạn lần ra được các đầu vào build, dự đoán đúng khác biệt dev/prod và chỉ ra được toàn bộ đích chịu ảnh hưởng của một thay đổi base.
