# Khai báo project và ranh giới quyền của ứng dụng

Trường `spec.project` gắn một Application với AppProject. Đây là một phần quan trọng của ranh giới phân phối: ứng dụng được lấy cấu hình từ nguồn nào, triển khai tới cluster/namespace nào, dùng những loại tài nguyên nào và danh tính nào được thao tác qua Argo CD.

AppProject cần được thiết kế cùng quyền Git, Argo CD RBAC và Kubernetes RBAC. Đặt ứng dụng vào một project có tên phù hợp mới là bước tổ chức; các trường và policy có hiệu lực mới quyết định phạm vi thực tế.

Bài học thuộc chương **Application**. Sau bài học, bạn có thể:

- Khai báo Application tham chiếu đúng AppProject.
- Giới hạn repository, destination và loại tài nguyên.
- Tạo project role cho xem hoặc sync trong phạm vi cụ thể.
- Phân biệt policy của project với credential kết nối và quyền Kubernetes.
- Kiểm tra các đường có thể làm thay đổi cấu hình quản trị.
- Đánh giá việc đổi project hoặc mở rộng quyền một cách có thể review.

## 1. Application và AppProject liên hệ thế nào?

Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-api-dev
  namespace: argocd
spec:
  project: orders-dev
  source:
    repoURL: https://git.example.com/teams/orders-runtime.git
    targetRevision: main
    path: apps/orders-api/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

Địa chỉ trong bài là minh họa, cần thay bằng dữ liệu thật. Ví dụ dùng Application ở namespace quản trị thông thường `argocd` và workload ở `orders-dev`.

`spec.project: orders-dev` tham chiếu AppProject có tên đó. Project không được tạo ra chỉ vì Application ghi tên. Nó cần tồn tại và có cấu hình phù hợp trước khi ứng dụng được xử lý theo ý định.

### Ba tên dễ nhầm

| Giá trị | Ý nghĩa |
|---|---|
| `metadata.namespace: argocd` | Nơi lưu đối tượng Application trong ví dụ |
| `spec.project: orders-dev` | Project mà Application thuộc về |
| `spec.destination.namespace: orders-dev` | Namespace workload đích |

Project và namespace có thể trùng tên theo quy ước, nhưng chúng không phải cùng một đối tượng hoặc cùng một lớp quyền.

## 2. Ranh giới quyền có nhiều lớp

~~~mermaid
flowchart TD
    Git["Quyền Git: ai sửa nguồn"]
    Identity["Danh tính người hoặc automation"]
    ArgoRBAC["Argo CD RBAC: ai được thao tác"]
    Project["AppProject: nguồn, đích, loại tài nguyên"]
    Credentials["Credential và đường kết nối"]
    Kube["Kubernetes RBAC và admission"]
    Result["Tài nguyên được chấp nhận"]
    Git --> Project
    Identity --> ArgoRBAC
    ArgoRBAC --> Project
    Project --> Credentials
    Credentials --> Kube
    Kube --> Result
~~~

Sơ đồ là mô hình đánh giá, không phải thứ tự kiểm tra chi tiết của mọi API call.

| Lớp | Câu hỏi |
|---|---|
| Git | Ai có thể đưa thay đổi vào nguồn mà Argo CD tin cậy? |
| Argo CD RBAC | Người gọi có được xem, sync, sửa hoặc xóa Application không? |
| AppProject | Nguồn, destination và loại tài nguyên có được phép không? |
| Kết nối | Hệ thống có đọc được nguồn và truy cập được cluster không? |
| Kubernetes | Danh tính thực thi có quyền, và yêu cầu có qua admission không? |

Một project cho phép cluster không tự tạo credential cluster. Một người có quyền sync không tự có quyền trực tiếp dùng kubectl. Một controller có quyền rộng ở cluster không có nghĩa mọi ứng dụng nên được mở project rộng.

Quyền hiệu lực phải được đánh giá qua các lớp liên quan.

## 3. Thiết kế project theo phạm vi công việc

Có thể phân project theo nhóm, theo môi trường hoặc theo một miền triển khai cụ thể.

| Cách tổ chức | Khi có ích | Điều cần cân nhắc |
|---|---|---|
| Theo nhóm | Nhiều ứng dụng có chung người sở hữu và phạm vi | Dev/prod có thể cần các cổng quyền khác nhau |
| Theo nhóm và môi trường | Cần tách quyền và destination production | Số project và cấu hình lặp tăng |
| Theo nền tảng dùng chung | Quản lý ingress, operator hoặc tài nguyên cluster | Quyền mạnh cần đầu mối quản trị riêng |
| Theo miền ứng dụng | Nhiều thành phần được phát hành theo một phạm vi | Tránh gom các quyền không thực sự cần chung |

Ví dụ bài học chọn `orders-dev` để giới hạn ứng dụng Orders ở môi trường dev. Một project production có thể dùng repository/destination/roles riêng nếu thiết kế tổ chức yêu cầu.

Không nên gom mọi ứng dụng vào một project quyền rộng chỉ vì tất cả đều chạy trên cùng cluster.

### Project default cần được kiểm tra

Argo CD có project `default`. Cấu hình ban đầu của project này thường rất rộng để hỗ trợ bắt đầu sử dụng, nhưng instance đang vận hành có thể đã được quản trị viên thay đổi.

Dùng project riêng với nguồn và đích rõ giúp thể hiện ý định dễ kiểm tra hơn. Trước khi sửa default, cần kiểm kê các Application đang phụ thuộc vào nó để tránh làm thay đổi hàng loạt ứng dụng ngoài phạm vi.

## 4. Khai báo AppProject có phạm vi hẹp

Ví dụ dành cho workload ứng dụng, không quản lý tài nguyên cấp cluster:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: orders-dev
  namespace: argocd
spec:
  description: Phân phối ứng dụng Orders trong môi trường dev
  sourceRepos:
    - https://git.example.com/teams/orders-runtime.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: orders-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
~~~

Ví dụ này giả định namespace đã được nhóm nền tảng chuẩn bị. Các tài nguyên đầu ra mong muốn là Deployment, Service và ConfigMap. Helm/Kustomize có thể sinh loại khác, nên phải kiểm tra kết quả render trước khi áp dụng project.

Các trường giới hạn nguồn, destination và resource kind được mô tả trong tham chiếu AppProject. Dùng API group, không ghép version vào trường `group`. [Project Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/)

### Core API group

Service và ConfigMap thuộc core API group nên dùng:

~~~yaml
group: ""
~~~

Deployment thuộc group `apps`. Không viết `group: apps/v1` cho rule loại tài nguyên.

### Giới hạn theo loại không thay kiểm tra nội dung

Cho phép Deployment không tự bảo đảm Pod template đáp ứng mọi chính sách bảo mật. Cho phép ConfigMap không có nghĩa nội dung của mọi ConfigMap đều phù hợp.

Các yêu cầu chi tiết về image, quyền container, ServiceAccount, host access hoặc nội dung cần được kiểm tra bằng policy và cơ chế Kubernetes phù hợp.

## 5. sourceRepos: tin cậy nguồn nào?

Trong ví dụ, chỉ một repository được cho phép. Đây là allowlist về nguồn cấu hình, không phải credential.

Cần đánh giá:

- URL Application dùng có khớp nguồn được cho phép không?
- Có dùng cùng dạng HTTPS/SSH và hậu tố cần thiết không?
- Repository có được kiểm soát quyền ghi và review không?
- Có dependency bên ngoài mà công cụ render sẽ đọc không?
- Với Application nhiều nguồn, từng nguồn có nằm trong phạm vi không?

### Repository không đồng nghĩa một thư mục bảo mật riêng

`sourceRepos` giới hạn repository. Nó không thay một cơ chế phân quyền riêng cho từng path trong cùng repository.

Nếu một repo chứa cả dev, prod và cấu hình quản trị, phải đánh giá ai được sửa source/path/revision của Application, ai ghi được từng phần Git và những gì project có thể triển khai. Chỉ đổi tên thư mục không tạo ra cô lập quyền.

### Dependency cũng cần được hiểu

Một Kustomize base hoặc Helm dependency có thể tham chiếu nguồn khác. Việc project cho phép repository đầu vào không tự giải thích đầy đủ chuỗi dependency và nội dung được render.

Nhóm cần khóa và review các dependency theo mô hình của mình. Đặc biệt với công cụ hoặc plugin được dùng lúc render, nguồn được tin cậy có ảnh hưởng rộng hơn một file YAML đơn lẻ.

### Không mặc định dùng wildcard để sửa lỗi

Nếu Application bị từ chối vì source URL khác, trước tiên xác nhận URL đúng và phạm vi cần thiết. Mở mọi repository có thể làm mất ranh giới mà project đang được tạo để duy trì.

Khi dùng rule cho phép/phủ định, phải kiểm tra kết quả match thực tế. Không suy đoán wildcard theo cách glob của một công cụ khác.

## 6. destinations: triển khai ở đâu?

Một destination trong ví dụ gồm:

~~~yaml
server: https://kubernetes.default.svc
namespace: orders-dev
~~~

Nó cho phép phạm vi cùng cluster nơi Argo CD đang dùng địa chỉ in-cluster tương ứng và namespace đã chọn.

Với cluster ngoài, dùng định danh destination đã được đăng ký và được instance nhận diện. Không lấy tùy tiện URL từ kubeconfig của laptop nếu Argo CD không có đường kết nối phù hợp.

### Namespace workload và namespace chứa Application

Destination namespace giới hạn nơi workload được triển khai. Nó không phải danh sách namespace được phép chứa Application.

Nếu tổ chức bật Applications in any namespace, `sourceNamespaces` của AppProject cùng cấu hình toàn hệ thống tham gia xác định namespace nào được dùng project. Tính năng này cần được bật rõ ràng; không thể chỉ đổi metadata.namespace của Application là đủ. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/)

### Tài nguyên có namespace khai báo trực tiếp

Manifest workload có thể chứa `metadata.namespace`. Cần kiểm tra nó nhất quán với phạm vi deployment dự kiến.

Đừng giả định destination namespace sẽ tự ghi đè mọi namespace đã xuất hiện trong đầu ra Helm/Kustomize. Review toàn bộ kết quả render và xác nhận các namespace đều thuộc phạm vi được cho phép.

### Tránh đích quản trị ngoài ý định

Namespace Argo CD chứa cấu hình có thể điều khiển chính hệ thống phân phối. Tài liệu declarative setup xem project có thể triển khai vào namespace Argo CD là phạm vi quản trị cao, cần hạn chế người dùng và quyền ghi nguồn tương ứng. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)

Vì vậy, project cho workload Orders không nên tiện tay nhận thêm destination `argocd` chỉ để triển khai một ConfigMap nào đó. Cần tách việc quản trị hệ thống phân phối khỏi quyền phát hành ứng dụng.

## 7. Giới hạn loại tài nguyên

### Tài nguyên namespaced

Các loại như Deployment, Service và ConfigMap có namespace. Có thể thiết kế danh sách được phép và danh sách bị chặn theo khả năng của AppProject.

Nếu dùng whitelist, đầu ra chart có thêm Secret, Job, Ingress hoặc ServiceAccount cần được đánh giá và cho phép có chủ đích nếu thực sự cần.

Không nên thêm loại tài nguyên chỉ vì một lần sync bị từ chối mà chưa hiểu tài nguyên đó được sinh để làm gì.

### Tài nguyên cấp cluster

Namespace, ClusterRole, CRD và nhiều tài nguyên khác có phạm vi cluster. Trong ví dụ, whitelist cấp cluster rỗng thể hiện project không được dùng để quản lý chúng.

Một ứng dụng cần CRD thường phải phối hợp với quy trình nền tảng để cài schema phù hợp. Nhu cầu sử dụng custom resource không mặc nhiên trao quyền nâng CRD cho mọi nhóm ứng dụng.

### Quyền ảnh hưởng đến khả năng quan sát cây

Ở các phiên bản có hành vi được tài liệu hiện tại mô tả, `namespaceResourceWhitelist` còn lọc các GroupKind tài nguyên con xuất hiện trong cây Application. Nếu chỉ cho phép Deployment và Service, ReplicaSet/Pod có thể không hiện dù Kubernetes đã tạo chúng.

Khi cần mở khả năng quan sát tài nguyên con, đánh giá các loại được thêm cùng tác động quyền tương ứng; đối chiếu hành vi của đúng phiên bản đang chạy. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

Không thấy Pod trên cây chưa đủ để kết luận cluster chưa có Pod. Có thể dùng quyền đọc Kubernetes thích hợp để đối chiếu.

### Project không thay namespace isolation

AppProject không tự cấu hình quota, NetworkPolicy, Pod Security hoặc mọi ranh giới runtime. Cần xem nó là một lớp kiểm soát phân phối trong thiết kế bảo mật nhiều lớp.

## 8. Project role: ai được thao tác ứng dụng?

Nguồn–đích–loại tài nguyên giới hạn **ứng dụng có thể triển khai gì**. Role giới hạn **danh tính có thể làm gì qua Argo CD**.

Có thể thêm các role vào `spec.roles`:

~~~yaml
roles:
  - name: reader
    description: Xem ứng dụng Orders dev
    groups:
      - org:orders-developers
    policies:
      - p, proj:orders-dev:reader, applications, get, orders-dev/*, allow

  - name: releaser
    description: Xem và sync ứng dụng orders-api-dev
    groups:
      - org:orders-dev-releasers
    policies:
      - p, proj:orders-dev:releaser, applications, get, orders-dev/orders-api-dev, allow
      - p, proj:orders-dev:releaser, applications, sync, orders-dev/orders-api-dev, allow
~~~

Đây là trích đoạn thêm vào project mẫu. Tên nhóm chỉ để minh họa và phải khớp claim danh tính thực tế.

Policy role của project dùng định danh dạng `proj:<project-name>:<role-name>`. Trong mô hình Application ở namespace quản trị thông thường, object ứng dụng được viết theo dạng `<project>/<application>`. Các mô hình namespace Application khác cần định dạng phù hợp. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

### Ý nghĩa của ví dụ

| Danh tính | Quyền được khai báo trong ví dụ |
|---|---|
| Nhóm developers | Xem Application trong project orders-dev |
| Nhóm releasers | Xem và sync riêng orders-api-dev |
| Người quản trị project | Được quản lý project theo RBAC quản trị đã giao, không tự được cấp bởi đoạn trên |

Các policy trên không cấp quyền thay source/destination, xóa Application, quản trị cluster hoặc exec vào workload. Quyền hiệu lực cuối cùng vẫn có thể rộng hơn nếu người dùng còn nhận role khác.

### Sync là một quyền có ảnh hưởng

Người có quyền sync có thể yêu cầu thực thi cấu hình mà Application đang trỏ tới. Vì vậy, họ cần biết nguồn và revision đang được chấp thuận.

Quyền merge Git cũng quan trọng: nếu auto-sync bật, một thay đổi được merge vào nguồn có thể dẫn tới deploy mà không cần người đó gọi API sync.

### Không tạo token nếu quy trình không cần

Project role có thể dùng token cho automation theo mô hình được hỗ trợ. Nếu CI chỉ tạo pull request còn auto-sync thực hiện sau merge, CI không nhất thiết cần token Argo CD.

Nếu cần token, cấp scope và thời hạn phù hợp, ghi người sở hữu và quy trình thu hồi. Không lưu giá trị token vào project YAML hoặc commit cùng policy.

## 9. Kiểm tra RBAC có hiệu lực

RBAC có thể đến từ cấu hình toàn hệ thống, project role, ánh xạ nhóm và policy mặc định. Một đoạn allow hẹp không tự loại bỏ quyền rộng mà danh tính đã có ở nơi khác.

Argo CD nêu rõ `policy.default` tạo quyền tối thiểu mọi người dùng xác thực nhận được; thiết kế quyền mặc định phải phù hợp với yêu cầu của instance. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)

### Xác nhận đúng danh tính

~~~powershell
argocd account get-user-info
~~~

Đối chiếu nhóm đang nhận với những nhóm đã khai báo. Một chuỗi tên nhóm trông hợp lý trong YAML không có tác dụng nếu identity provider không gửi claim tương ứng.

### Kiểm tra các quyền dự kiến

Ví dụ với danh tính releaser:

~~~powershell
argocd account can-i get applications orders-dev/orders-api-dev
argocd account can-i sync applications orders-dev/orders-api-dev
argocd account can-i delete applications orders-dev/orders-api-dev
argocd account can-i sync applications orders-prod/orders-api-prod
~~~

Trong thiết kế role mẫu và không có quyền bổ sung, hai quyền đầu được phép; hai quyền sau không được cấp.

Không dùng tài khoản admin để xác minh ranh giới của người dùng thông thường. Kết quả admin cho biết quyền admin, không chứng minh policy đã hạn chế nhóm developers.

### Quan sát dữ liệu quản lý

~~~powershell
argocd proj get orders-dev
argocd app get orders-api-dev
~~~

Đọc source, destination, policy và điều kiện lỗi thực tế. Các lệnh cần quyền tương ứng; việc một danh tính không được xem cấu hình project có thể là một phần của mô hình quản trị.

## 10. Project cho phép nhưng Kubernetes vẫn từ chối

Ví dụ:

1. Project cho phép Deployment trong namespace orders-dev.
2. Người gọi có quyền sync Application.
3. Argo CD cố áp dụng Deployment.
4. Kubernetes trả Forbidden vì credential controller không có quyền cần thiết.

Đây không phải bằng chứng AppProject bị bỏ qua. Project và Kubernetes RBAC đang trả lời hai câu hỏi khác nhau.

Tương tự, nguồn được project cho phép vẫn có thể lỗi TLS hoặc thiếu credential Git. Destination hợp lệ vẫn có thể không truy cập được qua mạng.

### Bảng phân loại lỗi

| Thông báo hoặc giai đoạn | Lớp cần xem trước |
|---|---|
| Không đủ quyền gọi sync | Argo CD RBAC của người hoặc token |
| Project không tồn tại | Định nghĩa AppProject và tham chiếu |
| Source repository không được phép | sourceRepos và nguồn có hiệu lực |
| Destination không được phép | Cluster/namespace và rule destinations |
| Resource kind không được phép | Whitelist/blacklist và đầu ra render |
| Repository authentication failed | Credential và kết nối nguồn |
| Kubernetes Forbidden khi apply | Credential controller và RBAC cluster |
| Admission từ chối tài nguyên | Chính sách nội dung tại cluster |
| Sửa project rồi giá trị bị đổi lại | Nguồn Git/ApplicationSet hoặc cơ chế quản lý project |

Không mở project thành mọi nguồn và đích để xử lý một credential bị hết hạn. Sửa đúng lớp sẽ giữ được ranh giới đã thiết kế.

## 11. Bảo vệ quyền thay đổi project và nguồn quản trị

Người được sửa AppProject có thể ảnh hưởng:

- Những repository ứng dụng được tin cậy.
- Những namespace/cluster được triển khai.
- Loại tài nguyên có thể tạo.
- Role và policy trong project.
- Những danh tính được hưởng các quyền đó.

Vì vậy, quyền quản lý project là quyền quản trị cần được giao rõ. Nó không nên là hệ quả tình cờ của việc một nhóm chỉ cần cập nhật image.

### Hai đường thay đổi phải được xem cùng

| Đường | Điều cần kiểm soát |
|---|---|
| Qua UI/CLI/API Argo CD | RBAC create/update/delete đối tượng phù hợp |
| Qua Kubernetes API hoặc Git quản trị | Kubernetes RBAC, quyền ghi Git và controller áp dụng |

Một người không có quyền update project qua Argo CD nhưng có quyền Kubernetes sửa AppProject vẫn có một đường thay đổi khác. Tương tự, merge được repository quản trị mà controller tin cậy có thể tác động tới policy.

### ApplicationSet cần kiểm soát nguồn sinh

Nếu project của Application được template hóa từ dữ liệu ApplicationSet, người sửa dữ liệu nguồn có thể ảnh hưởng project được chọn.

Tài liệu bảo mật ApplicationSet nhấn mạnh kiểm soát cả quyền sửa tài nguyên ApplicationSet lẫn nguồn dữ liệu generator, đặc biệt trường project được template hóa. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)

Một thiết kế dễ kiểm tra là giữ project cố định trong template khi nhóm chỉ được tự phục vụ các giá trị ứng dụng trong phạm vi đó.

## 12. Thay đổi project của một Application

Chuyển từ `orders-dev` sang project khác là thay đổi ranh giới quản lý, không chỉ đổi nhãn.

Trước khi chuyển cần đánh giá:

- Project mới cho phép source hiện tại không.
- Destination và các resource kind có còn hợp lệ không.
- Role cũ và role mới tác động ai.
- Credential scoped theo project có thay đổi khả năng truy cập không.
- Sync window hoặc policy được áp dụng khác đi không.
- Application có đang do ApplicationSet hoặc Application cha quản lý không.
- Có operation hoặc sự cố đang diễn ra không.

Đổi project không có nghĩa workload tự chuyển namespace hoặc cluster. Các trường destination vẫn cần được đọc riêng.

Nếu cần thay đổi lâu dài, cập nhật đúng nguồn định nghĩa Application. Một lệnh sửa live có thể bị cơ chế quản lý tầng trên hoàn nguyên.

### Mở rộng quyền theo một thay đổi cụ thể

Giả sử chart mới tạo thêm Job. Thay vì mở tất cả namespaced resource, hãy:

1. Đọc Job được render và mục đích của nó.
2. Xem image, quyền, ServiceAccount và vòng đời.
3. Xác định project thực sự cần cho phép Job.
4. Bổ sung đúng rule qua review.
5. Kiểm tra các danh tính và ứng dụng bị ảnh hưởng.
6. Triển khai và theo dõi kết quả.

Một rule được thêm có thể tác động nhiều Application trong cùng project. Phạm vi review phải tương ứng với phạm vi đó.

## 13. Thiết kế kiểm tra ranh giới

Không chỉ kiểm tra trường hợp được phép. Cần ghi trước các trường hợp phải bị từ chối và quan sát chúng trong môi trường thực hành.

| Trường hợp | Kỳ vọng theo project mẫu |
|---|---|
| Nguồn đúng, Deployment vào orders-dev | Hợp lệ nếu các lớp khác đáp ứng |
| Repository ngoài allowlist | Bị project từ chối |
| Workload vào namespace orders-prod | Bị destination rule từ chối |
| Tạo ClusterRole | Không được project mẫu cho phép |
| Chart sinh Secret khi chưa có rule phù hợp | Cần bị phát hiện ở kiểm tra loại tài nguyên |
| Reader yêu cầu sync | Không được role mẫu cấp |
| Releaser sync orders-api-dev | Được role mẫu cấp nếu không có điều kiện chặn khác |
| Releaser sửa AppProject | Không được đoạn role mẫu cấp |

Kết quả của bài phải phản ánh quyền hiệu lực thực tế. Nếu danh tính còn nhận role toàn hệ thống, cần ghi và điều chỉnh thiết kế trước khi kết luận ranh giới đạt yêu cầu.

### Kiểm tra schema chưa đủ

Một manifest AppProject hợp lệ về schema không chứng minh policy match đúng ý định. Tương tự, dry-run Kubernetes không thay việc kiểm tra quyền API Argo CD và các rule source/destination của Application.

Dùng danh tính đại diện, đầu ra render thực tế và trường hợp dương/âm phù hợp. Không cần triển khai tài nguyên đặc quyền lên cluster thật chỉ để chứng minh một rule phải từ chối.

## 14. Thực hành khai báo và bàn giao project

Thực hiện trên project dev riêng hoặc môi trường được giao.

1. Ghi danh sách Application và nhóm sử dụng dự kiến.
2. Chọn repository, destination và các loại tài nguyên từ nhu cầu thực tế.
3. Khai báo AppProject bằng nguồn quản lý đã thống nhất.
4. Khai báo `spec.project` của Application phù hợp.
5. Render nguồn để kiểm tra loại tài nguyên và namespace.
6. Thêm role đọc/sync với nhóm danh tính thật theo phạm vi được giao.
7. Dùng các tài khoản đại diện kiểm tra quyền được phép và không được phép.
8. Kiểm tra credential nguồn và quyền Kubernetes riêng.
9. Ghi các trường hợp lỗi vào đúng lớp.
10. Bàn giao người sở hữu và quy trình mở rộng quyền.

Mẫu thông tin bàn giao:

~~~text
Project:
Người/nhóm quản trị project:
Nguồn định nghĩa project:

Repository được tin cậy:
Destination:
Resource kind được phép:
Namespace Application nếu dùng tính năng mở rộng:

Nhóm chỉ đọc:
Nhóm được sync:
Automation/token liên quan nếu có:

Kubernetes credential và phạm vi:
Quyền Git có ảnh hưởng:
Các kiểm tra được phép/không được phép:
Điều kiện mở rộng hoặc thu hồi quyền:
~~~

Không đưa secret hoặc token vào mẫu. Kết quả cần giải thích được cả hai vế: Application được phép triển khai trong phạm vi nào và danh tính nào được yêu cầu các thao tác tương ứng.
