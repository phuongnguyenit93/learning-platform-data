# Phân biệt namespace của Application và namespace tài nguyên đích

Một Application là đối tượng quản lý của Argo CD. Deployment, Service và các tài nguyên ứng dụng là đối tượng mà Application phân phối. Hai nhóm đối tượng có thể ở namespace khác nhau và thậm chí ở hai cluster khác nhau.

Vì vậy, `metadata.namespace` của Application không có cùng ý nghĩa với `spec.destination.namespace`. Nhầm hai trường này có thể làm Argo CD không xử lý Application, làm workload tới sai nơi hoặc mở quyền quản trị ngoài dự kiến.

Bài học thuộc chương **Application**. Sau bài học, bạn có thể:

- Xác định cluster và namespace chứa đối tượng Application.
- Xác định cluster và namespace mà workload sẽ được triển khai.
- Giải thích namespace mặc định của manifest và namespace đã khai báo rõ.
- Chọn cách chuẩn bị namespace workload.
- Hiểu điều kiện của Applications in any namespace.
- Dùng đúng namespace khi truy vấn, phân quyền và chẩn đoán.

## 1. Đọc hai trường trong một ví dụ

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/platform/orders-runtime.git
    targetRevision: main
    path: apps/orders/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

URL trong bài là minh họa, cần thay bằng repository thật.

| Trường | Câu hỏi được trả lời |
|---|---|
| `metadata.namespace: argocd` | Đối tượng Application này được lưu ở namespace nào? |
| `spec.destination.server` | Workload được gửi tới Kubernetes API nào? |
| `spec.destination.namespace: orders-dev` | Namespace đích mặc định của các tài nguyên workload có namespace là gì? |
| `spec.project: orders` | Application sử dụng phạm vi chính sách AppProject nào? |

Trong mô hình cài đặt thông thường, Application ở namespace quản trị Argo CD, thường là `argocd`. Workload ở namespace riêng, chẳng hạn `orders-dev`. Hai tên không cần giống nhau.

Tham chiếu Application mô tả metadata của đối tượng quản lý và destination của workload ở các phần khác nhau. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/)

### Một cách gọi rõ ràng

Trong bài, dùng hai thuật ngữ:

- **Namespace Application:** namespace của chính custom resource Application.
- **Namespace workload:** namespace đích của Deployment, Service và tài nguyên ứng dụng.

“Namespace Argo CD” thường là nơi các thành phần Argo CD được cài. Với mô hình thông thường, nó cũng là namespace Application. Khi bật tính năng mở rộng, hai khái niệm đó có thể khác nhau.

## 2. Phân biệt cả cluster, không chỉ namespace

~~~mermaid
flowchart LR
    subgraph Management["Cluster quản trị"]
        subgraph Control["Namespace argocd"]
            Server["Argo CD components"]
            App["Application orders-dev"]
        end
    end
    subgraph Destination["Cluster workload"]
        subgraph WorkNS["Namespace orders-dev"]
            Deployment["Deployment orders"]
            Service["Service orders"]
        end
    end
    App -->|"source và destination"| Server
    Server -->|"đối soát qua Kubernetes API"| Deployment
    Server -->|"đối soát qua Kubernetes API"| Service
~~~

Cluster quản trị và cluster workload có thể là cùng một cluster hoặc hai cluster khác nhau.

### Cùng cluster

`https://kubernetes.default.svc` được hiểu từ môi trường Argo CD như địa chỉ Kubernetes API nội bộ của cluster đó. Application có thể ở `argocd` và workload ở `orders-dev` trong cùng cluster.

### Khác cluster

Application vẫn được lưu ở cluster nơi Argo CD quản lý các đối tượng của nó. Destination có thể là API server đã đăng ký của một cluster khác.

Ví dụ:

~~~yaml
metadata:
  name: orders-dev
  namespace: argocd
spec:
  destination:
    server: https://api.dev.example.com:6443
    namespace: orders-dev
~~~

Đây là trích đoạn, không phải manifest đầy đủ.

Tạo Application trực tiếp trong namespace `argocd` của cluster workload không tự khiến một instance Argo CD ở cluster quản trị tìm thấy nó. Instance cần theo dõi Application ở nơi nó được cấu hình quản lý.

### Luôn dùng cặp cluster–namespace

~~~text
Application:
  cluster = management
  namespace = argocd
  name = orders-dev

Workload:
  cluster = development
  namespace = orders-dev
  kind/name = Deployment/orders
~~~

Chỉ ghi “namespace orders-dev” là chưa đủ khi hệ thống có nhiều cluster.

## 3. Namespace của manifest workload được quyết định ra sao?

Có ba trường hợp chính.

### 3.1. Tài nguyên có namespace nhưng không ghi metadata.namespace

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 1
~~~

Đây là trích đoạn giải thích. Khi một tài nguyên namespaced không khai báo namespace, destination namespace của Application được dùng cho việc triển khai theo cơ chế Argo CD.

Trong ví dụ đầu bài, đích là `orders-dev`.

### 3.2. Tài nguyên ghi namespace rõ ràng

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: orders-dev
spec:
  selector:
    app: orders
  ports:
    - port: 80
      targetPort: 8080
~~~

Namespace đã xuất hiện trong manifest là một phần cần được review. Đừng giả định thay destination sẽ tự viết lại mọi namespace đã được render rõ.

Một Application có thể có đầu ra ở nhiều namespace khi thiết kế và quyền cho phép. Điều đó cần được khai báo, cho phép và quản lý có chủ đích, thay vì phát sinh do file cũ còn sót namespace.

### 3.3. Tài nguyên cấp cluster

Namespace, ClusterRole, CRD và nhiều tài nguyên khác không thuộc namespace workload.

Ví dụ tạo một namespace:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orders-dev
~~~

Ở đây tên namespace là `metadata.name` của đối tượng Namespace. Không đặt `metadata.namespace` như thể Namespace là tài nguyên nằm bên trong chính nó.

Destination namespace không biến một tài nguyên cấp cluster thành tài nguyên namespaced.

## 4. Helm và Kustomize thêm một lớp xử lý

Với đầu vào có template, cần xem **manifest cuối cùng**, không chỉ đọc Application.

### Helm

Chart có thể dùng namespace của lần render, có thể không khai báo metadata.namespace, hoặc có values/template ghi namespace rõ. Application cũng có các thiết lập Helm ảnh hưởng đầu ra.

Không nên suy ra namespace mọi tài nguyên chỉ từ tên Helm release hoặc tên Application. Render để kiểm tra các giá trị có hiệu lực.

### Kustomize

Kustomize có thể dùng trường `namespace` để biến đổi namespace của tài nguyên. Overlay dev và prod có thể tạo đầu ra khác nhau dù dùng chung base.

Nếu overlay render `orders-prod` nhưng Application dự kiến triển khai dev, cần sửa thiết kế nguồn trước khi sync.

### Namespace trong tham chiếu và chuỗi dữ liệu

Có những chuỗi cũng chứa namespace nhưng không phải metadata.namespace của đối tượng:

- Namespace của ServiceAccount trong subject của RoleBinding/ClusterRoleBinding.
- Tên DNS dịch vụ như `database.data-dev.svc`.
- Cấu hình kết nối chứa địa chỉ theo namespace.
- Giá trị được ứng dụng đọc từ ConfigMap.
- Reference do một custom resource định nghĩa.

Không giả định Argo CD sẽ tự hiểu và viết lại mọi chuỗi này khi destination đổi. Công cụ render có thể xử lý một số tham chiếu theo quy tắc của nó, nhưng đầu ra vẫn cần được kiểm tra.

## 5. Destination namespace không tự có nghĩa namespace đã tồn tại

Khai báo:

~~~yaml
spec:
  destination:
    namespace: orders-dev
~~~

là chọn đích; không nên coi đó là bằng chứng namespace đã được tạo.

Có ba cách tổ chức thường gặp:

| Cách | Ai quản lý Namespace? | Điều cần làm rõ |
|---|---|---|
| Nền tảng chuẩn bị trước | Quy trình nền tảng | Namespace tồn tại và được cấp đúng policy |
| Manifest Namespace riêng | Application hoặc cơ chế nền tảng được giao | Quyền cấp cluster, vòng đời và phạm vi xóa |
| `CreateNamespace=true` | Argo CD theo sync option | Quyền tạo và ý định quản lý metadata |

### Namespace được tạo trước

Phù hợp khi nhóm nền tảng muốn quản lý quota, label chính sách, NetworkPolicy và những điều kiện chung.

Application workload chỉ quản lý Deployment, Service và các tài nguyên ứng dụng được cho phép.

### Namespace nằm trong nguồn

Nếu đầu ra Application có Namespace, cần xem nó như tài nguyên cấp cluster. AppProject và Kubernetes phải cho phép thao tác tương ứng.

Cần đánh giá rõ tác động khi bỏ Namespace khỏi nguồn hoặc xóa Application. Xóa namespace có phạm vi lớn hơn xóa một Deployment.

### CreateNamespace

Trích đoạn:

~~~yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
~~~

Tùy chọn này hỗ trợ tạo namespace trong destination nếu chưa có. Nó không tạo namespace chứa chính Application. Các manifest con trong mô hình này cần bỏ namespace hoặc khớp namespace đích theo hướng dẫn. [Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/)

Nó cũng không tự tạo mọi namespace khác mà một manifest ghi rõ. Nếu nguồn cố ý quản lý nhiều namespace, cần kế hoạch chuẩn bị và vòng đời riêng cho chúng.

### Quyền vẫn phải đủ

Sync option không phải credential. Controller vẫn cần quyền phù hợp; project và các chính sách tại cluster vẫn cần đáp ứng.

Nếu namespace đã tồn tại, việc quản lý label/annotation cũng cần có chủ thể rõ. Tránh để nhiều Application cùng tranh quyền quản lý một namespace dùng chung.

## 6. Vì sao không đặt mọi workload vào argocd?

Namespace quản trị chứa các thành phần và cấu hình điều khiển hệ thống phân phối. Triển khai workload nhóm ứng dụng vào đó làm phạm vi quản lý khó phân biệt.

Các câu hỏi cần tách:

- Ai quản trị hệ thống Argo CD?
- Ai chỉ phát hành ứng dụng?
- Nguồn Git nào được phép tạo tài nguyên quản trị?
- Credential và cấu hình nhạy cảm nằm ở phạm vi nào?

Tài liệu declarative setup xem project có thể triển khai vào namespace Argo CD là phạm vi quản trị cao và yêu cầu bảo vệ người dùng cùng quyền ghi nguồn. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)

Với ứng dụng Orders, một cấu trúc dễ kiểm tra hơn là:

~~~text
argocd:
  Application, AppProject và các thành phần quản trị được cho phép

orders-dev:
  Deployment, Service và tài nguyên Orders dev

orders-prod:
  Workload production theo cơ chế quyền riêng
~~~

Các namespace là một phần của thiết kế. NetworkPolicy, quota, Pod Security và quyền Kubernetes cần được cấu hình thêm theo yêu cầu, không tự có chỉ từ tên namespace.

## 7. Applications in any namespace là một tính năng riêng

Argo CD hỗ trợ đặt Application ngoài namespace control plane khi tính năng được bật và cấu hình phù hợp. Đây không phải hành vi mặc định có thể đạt bằng việc đổi một trường YAML.

Ví dụ:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: team-orders
spec:
  project: orders
  source:
    repoURL: https://git.example.com/platform/orders-runtime.git
    targetRevision: main
    path: apps/orders/overlays/dev
  destination:
    server: https://api.dev.example.com:6443
    namespace: orders-dev
~~~

Trong ví dụ:

- `team-orders` chứa đối tượng Application ở cluster quản trị.
- `argocd` vẫn có thể là namespace cài các thành phần Argo CD và AppProject.
- `orders-dev` là namespace workload ở cluster đích.

### Các điều kiện cần phối hợp

1. Cài đặt Argo CD hỗ trợ phạm vi theo dõi cần thiết.
2. API server và application controller được cấu hình cho phép namespace Application đó.
3. AppProject cho phép namespace nguồn của Application qua `sourceNamespaces`.
4. Kubernetes RBAC của các thành phần và người dùng phù hợp.
5. Argo CD RBAC cùng tracking được đánh giá cho mô hình tên mở rộng.

Tài liệu tính năng yêu cầu đồng thời cấu hình namespace Application ở toàn hệ thống và `sourceNamespaces` của project; bản cài chỉ giới hạn namespace không phải mô hình hỗ trợ tính năng này. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/)

### Ví dụ cấu hình ở mức ý định

Cấu hình tham số hệ thống có thể dùng giá trị tương ứng:

~~~yaml
data:
  application.namespaces: team-orders
~~~

Project có thể chứa:

~~~yaml
spec:
  sourceNamespaces:
    - team-orders
~~~

Đây là các trích đoạn để giải thích hai lớp cho phép, không phải bộ cài đầy đủ. Việc áp dụng, cập nhật quyền, restart thành phần khi cần và xác minh phải do người quản trị thực hiện qua nguồn cấu hình phù hợp.

Không bật mọi namespace bằng wildcard chỉ để một Application thử nghiệm được nhìn thấy nếu mục tiêu thực sự chỉ là một namespace nhóm.

## 8. sourceNamespaces không phải destination namespace

Ba trường có chữ “source” hoặc “namespace” nhưng phục vụ ba việc khác nhau:

| Trường | Ý nghĩa |
|---|---|
| `Application.spec.source` | Nguồn manifest như Git/chart và tham số |
| `AppProject.spec.sourceNamespaces` | Namespace nào được phép chứa Application sử dụng project khi dùng tính năng mở rộng |
| `Application.spec.destination.namespace` | Namespace workload đích |

Ví dụ:

~~~text
Application ở team-orders
Project orders cho sourceNamespaces = team-orders
Git source là orders-runtime.git
Destination namespace là orders-dev
~~~

Không cần đặt `sourceNamespaces: orders-dev` chỉ vì workload chạy ở orders-dev. Chỉ làm vậy nếu bạn chủ định cho phép Application được lưu ở namespace đó và cấu hình toàn hệ thống tương ứng.

### Namespace quản trị có tính chất đặc biệt

Các Application ở namespace control plane có hành vi tương thích ngược đối với việc sử dụng AppProject. Không nên dùng sourceNamespaces như cơ chế duy nhất hạn chế người đã có quyền trực tiếp tạo/sửa Application trong namespace quản trị.

Vì vậy, quyền Kubernetes ở `argocd` cần được bảo vệ theo phạm vi quản trị. Quyền tự phục vụ ở namespace nhóm phải được kết nối với các project đủ hẹp.

## 9. Định danh và RBAC khi Application nằm ở namespace nhóm

Tên Application có thể cần kèm namespace để tránh mơ hồ.

Ví dụ:

~~~powershell
argocd app get team-orders/orders-dev
~~~

Hoặc dùng cờ namespace Application theo lệnh hỗ trợ:

~~~powershell
argocd app get orders-dev --app-namespace team-orders
~~~

Đây là namespace của Application, không phải namespace Deployment.

### Object trong policy

Với Application ngoài namespace quản trị, định dạng object RBAC xét namespace Application, chẳng hạn:

~~~csv
p, role:orders-reader, applications, get, orders/team-orders/orders-dev, allow
g, org:orders-developers, role:orders-reader
~~~

Ứng dụng ở namespace control plane vẫn có quy tắc tương thích cho dạng object truyền thống. Khi đánh giá wildcard, cần xem nó có match nhiều namespace ngoài ý định không. Tham chiếu RBAC mô tả định dạng object cho Applications in any namespace và cách policy được áp dụng. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)

### Tracking cũng cần được xem lại

Tên có thêm namespace có thể dài hơn và ảnh hưởng cách định danh tài nguyên. Khi triển khai tính năng, đánh giá phương thức tracking phù hợp của Argo CD thay vì dựa vào label theo giả định cũ.

Việc đổi phương thức hoặc namespace Application có thể ảnh hưởng quyền sở hữu tài nguyên; đây là thay đổi cấu hình quản trị cần kế hoạch.

## 10. Truy vấn đúng nơi để chẩn đoán

### Mô hình thông thường, cùng cluster

~~~powershell
kubectl --context MANAGEMENT_CONTEXT --namespace argocd get application orders-dev

kubectl --context MANAGEMENT_CONTEXT --namespace orders-dev get deployment orders
~~~

### Application ở namespace nhóm, workload ở cluster khác

~~~powershell
kubectl --context MANAGEMENT_CONTEXT --namespace team-orders get application orders-dev

kubectl --context WORKLOAD_CONTEXT --namespace orders-dev get deployment orders
~~~

Các context là placeholder cần thay bằng giá trị thật. Quyền của người chạy kubectl khác quyền mà controller đang dùng.

### Vì sao kubectl -n không chuyển workload?

Khi chạy:

~~~text
kubectl --namespace team-orders apply --filename application.yaml
~~~

Bạn đang thao tác đối tượng trong file Application qua Kubernetes. Cờ namespace liên quan tới nơi lưu đối tượng đó và phải phù hợp namespace đã ghi trong file; nó không sửa trường destination để chuyển Deployment tới team-orders.

Tương tự, context dùng để tạo Application quyết định cluster nơi lưu custom resource, không tự ghi đè cluster trong destination.

## 11. Đổi namespace không phải một phép đổi tên đơn giản

### Đổi namespace workload

Nếu Deployment chuyển từ orders-dev sang orders-test, nó trở thành một đối tượng ở namespace khác. Cần đánh giá:

- Namespace mới đã được chuẩn bị chưa.
- Project và Kubernetes credential có cho phép không.
- Secret, ServiceAccount và cấu hình tham chiếu có tồn tại không.
- Service DNS và các dependency có đổi không.
- Tài nguyên cũ được giữ, chuyển giao hay prune.
- Có dữ liệu bền vững cần xử lý riêng không.

Chỉ đổi destination trong khi manifest vẫn ghi namespace cũ có thể không đạt kết quả mong muốn.

### Đổi namespace Application

Đối tượng Application ở namespace mới là một danh tính Kubernetes khác. Cần đánh giá:

- Instance có theo dõi namespace mới không.
- Project có cho phép không.
- RBAC và tên CLI/API thay đổi ra sao.
- Tracking của tài nguyên hiện có được xử lý thế nào.
- Application cũ có tiếp tục đối soát cùng tài nguyên không.
- Chính sách xóa/finalizer có gây tác động không.

Không tạo hai Application cùng quản lý một tập tài nguyên rồi xóa một đối tượng tùy ý để thử chuyển đổi. Cần thiết kế chuyển giao chủ sở hữu và vòng đời trước.

### ApplicationSet hoặc Application cha

Nếu đối tượng được sinh từ template hoặc quản lý bởi một nguồn khác, phải sửa đúng tầng nguồn. Chỉnh namespace trực tiếp không thay được danh tính của đối tượng đã tồn tại theo cách cập nhật thông thường; thường sẽ liên quan tạo đối tượng mới và xử lý đối tượng cũ.

## 12. Các nhầm lẫn thường gặp

| Nhận định | Cách hiểu đúng |
|---|---|
| Application ở argocd nên Pod cũng ở argocd | Pod nằm theo manifest/destination workload |
| Chọn destination namespace là đã tạo namespace | Cần namespace tồn tại hoặc cơ chế tạo được thiết kế |
| CreateNamespace tạo cả namespace Application | Tùy chọn nhắm namespace destination |
| Đổi kubectl -n là đổi nơi ứng dụng chạy | Cờ áp dụng cho đối tượng đang gửi tới Kubernetes, không sửa spec.destination |
| sourceNamespaces là danh sách namespace workload | Nó liên quan nơi lưu Application khi dùng tính năng mở rộng |
| Bất kỳ namespace nào có CRD Application đều được Argo CD theo dõi | Cần cấu hình controller/server, project và quyền phù hợp |
| Namespace cùng tên ở hai cluster là một | Chúng là hai phạm vi riêng |
| Destination sẽ viết lại mọi chuỗi namespace trong chart | Phải kiểm tra đầu ra và tham chiếu cụ thể |
| Namespace ngăn được mọi ảnh hưởng chéo | Cần phối hợp quyền, policy, mạng và tài nguyên cấp cluster |
| Không thấy Application trong UI nghĩa là không có đối tượng | Có thể sai namespace, scope theo dõi hoặc quyền người xem |

## 13. Quy trình chẩn đoán ngắn

Khi Application không được xử lý hoặc workload tới sai nơi:

1. Xác định cluster và namespace thực sự chứa Application.
2. Kiểm tra instance Argo CD có theo dõi nơi đó không.
3. Đọc project và sourceNamespaces nếu dùng tính năng mở rộng.
4. Xác định destination server/name và namespace.
5. Render nguồn để xem namespace tài nguyên cuối cùng.
6. Kiểm tra project destinations và resource kind.
7. Kiểm tra namespace workload tồn tại, cùng credential và quyền.
8. Xem lỗi operation/conditions trước khi sửa cấu hình.
9. Đối chiếu dữ liệu bằng kubectl ở đúng cặp cluster–namespace.
10. Sửa nguồn quản lý và xác minh lại.

Không chữa lỗi namespace của một Application bằng cách mở project cho mọi namespace hoặc bật quyền toàn cluster nếu chưa xác định đúng nguyên nhân.

## 14. Thực hành lập bản đồ vị trí

Chọn một Application dev có sẵn và điền bảng:

~~~text
Instance Argo CD:
Cluster quản trị:
Namespace cài Argo CD:

Application:
  name:
  namespace:
  nguồn định nghĩa:
  project:

Workload:
  destination server hoặc name:
  destination namespace:
  namespace xuất hiện rõ trong đầu ra render:

Project:
  destinations:
  sourceNamespaces nếu dùng:

Cách tạo namespace workload:
Người sở hữu namespace:
Cơ chế quyền và tracking liên quan:
~~~

Sau đó:

1. Dùng CLI đọc Application và destination.
2. Dùng kubectl ở cluster quản trị để xem đúng Application.
3. Dùng kubectl ở cluster đích để xem Deployment/Service.
4. Giải thích một tài nguyên không ghi namespace sẽ được đặt ở đâu.
5. Kiểm tra một tham chiếu namespace trong ServiceAccount, DNS hoặc cấu hình.
6. Mô tả điều phải thay đổi nếu workload chuyển namespace.
7. Mô tả các điều kiện bổ sung nếu Application chuyển sang namespace nhóm.

Không cần di chuyển tài nguyên thật để hoàn thành bài. Kết quả cần chỉ rõ vị trí của đối tượng quản lý và vị trí của workload, cùng các lớp quyền nối hai vị trí đó.
