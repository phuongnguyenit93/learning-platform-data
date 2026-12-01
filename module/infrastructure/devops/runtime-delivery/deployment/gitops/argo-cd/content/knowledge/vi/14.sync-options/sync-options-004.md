# Sử dụng CreateNamespace và quản lý metadata namespace có chủ đích

Một Application cần namespace đích tồn tại trước khi những resource có phạm vi namespace được tạo thành công. `CreateNamespace` giúp Argo CD xử lý nhu cầu này trong lúc đồng bộ. Khi muốn duy trì thêm labels hoặc annotations trên namespace đó, `managedNamespaceMetadata` cung cấp một vị trí khai báo riêng.

Hai khả năng cần đi cùng quyết định về chủ sở hữu namespace. Label trên namespace có thể ảnh hưởng chính sách mạng, admission hoặc những công cụ vận hành, còn nhận ownership namespace có thể ảnh hưởng vòng đời tài nguyên bên trong.

Bài học thuộc chương **Tùy chọn đồng bộ** của module **DEVOPS_ARGO_CD**, tập trung vào cấu hình, phạm vi và cách kiểm chứng những thay đổi namespace trong quy trình GitOps.

## 1. Phân biệt các vị trí có từ namespace

Một Application có thể chứa nhiều thông tin namespace với vai trò khác nhau:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-staging
  namespace: argocd
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
```

| Vị trí | Ý nghĩa |
|---|---|
| `Application.metadata.namespace` | Nơi chứa object Application |
| `Application.spec.destination.namespace` | Namespace đích mặc định cho resource phù hợp |
| `metadata.namespace` trong workload manifest | Namespace được khai báo trên từng resource |
| `Namespace.metadata.name` | Tên của một object Namespace cấp cluster |

Trong ví dụ, Application nằm ở `argocd`, workload hướng tới `catalog-staging`. Việc tự tạo namespace đích không giúp tạo namespace chứa Application trước khi Application đó có thể tồn tại.

Namespace bản thân là resource có phạm vi cluster. Những resource như Pod, Service hoặc ConfigMap mới nằm trong namespace. [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

### Namespace đích không ghi đè mọi namespace đã render

Destination namespace được dùng cho những resource namespace-scoped chưa khai báo namespace tương ứng. Một manifest đã trỏ namespace khác cần được kiểm tra ở kết quả render; không giả định Argo CD tự sửa nó về destination. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

Nếu nguồn tạo resource ở nhiều namespace, phải thiết kế cách cung cấp từng namespace. Một dòng CreateNamespace không thể thay một kế hoạch provisioning cho mọi namespace xuất hiện trong nguồn.

## 2. Khai báo CreateNamespace ở Application

Ví dụ tối thiểu phần liên quan:

```yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Lựa chọn này yêu cầu Argo CD tạo namespace có tên trong `spec.destination.namespace` khi cần. Namespace của child manifest nên khớp destination hoặc được bỏ để nhận đích phù hợp. [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace).

Những điều cần chốt trước sync:

- Namespace đích đúng môi trường và đúng cluster.
- Namespace chưa tồn tại hay đã có bên quản lý.
- Nguồn workload thực sự hướng tới namespace đó.
- Danh tính triển khai có quyền cần thiết.
- Chính sách môi trường chấp nhận cách cấp namespace này.

### Cấu hình nguồn khác với hành động đã thực hiện

Có dòng option trong Git chưa chứng minh namespace đã được tạo. Application cần nhận cấu hình mới và có lần sync tương ứng; sau đó mới kiểm tra object Namespace thật trên cluster.

Nếu dùng nhiều instance Argo CD, cùng tên namespace ở hai cluster vẫn là hai đối tượng khác nhau. Luôn giữ cluster trong thông tin định danh khi điều tra.

## 3. Khai báo labels và annotations qua managedNamespaceMetadata

Ví dụ có chủ đích rõ ràng:

```yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
  syncPolicy:
    managedNamespaceMetadata:
      labels:
        learning.example.com/team: catalog
        learning.example.com/environment: staging
      annotations:
        learning.example.com/change: CHG-142
    syncOptions:
      - CreateNamespace=true
```

Các key trong ví dụ là minh họa. Thay bằng quy ước của tổ chức và ghi rõ bên chịu trách nhiệm từng key.

`managedNamespaceMetadata` là cấu hình ngang hàng với `syncOptions` dưới `syncPolicy`. Nó không nằm trong `automated`, không nằm ở metadata của Application và không phải một chuỗi thêm vào danh sách syncOptions.

Bảng đọc cấu hình:

| Thành phần | Vai trò |
|---|---|
| `managedNamespaceMetadata.labels` | Những labels được yêu cầu trên namespace đích |
| `managedNamespaceMetadata.annotations` | Những annotations được yêu cầu trên namespace đích |
| `CreateNamespace=true` | Điều kiện để cơ chế quản lý metadata này có hiệu lực |

Trong implementation hiện hành, đường xử lý namespace phân biệt tạo mới với quản lý metadata và dùng SSA cho phần namespace được quản lý theo cơ chế này. [Namespace sync implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync_namespace.go).

### Dùng string cho giá trị metadata

Khai báo giá trị theo kiểu chuỗi:

```yaml
annotations:
  learning.example.com/ticket: "142"
  learning.example.com/temporary: "true"
```

Labels/annotations không phải nơi lưu token, mật khẩu hoặc dữ liệu bí mật. Những giá trị này xuất hiện rộng trong manifest, API và giao diện vận hành.

## 4. Chọn một nguồn quyết định cho namespace

Có ba mô hình thường gặp:

| Mô hình | Nơi khai báo | Khi phù hợp |
|---|---|---|
| Namespace được cấp trước | Hệ thống nền tảng hoặc quy trình cluster | Namespace dùng chung, có lifecycle độc lập |
| Namespace đích được tạo theo nhu cầu sync | CreateNamespace và metadata cần quản lý | Ứng dụng được cấp namespace riêng theo thiết kế |
| Namespace là resource khai báo trực tiếp | Manifest `kind: Namespace` trong nguồn sở hữu | Cần quản lý đầy đủ resource và lifecycle tương ứng |

Mục tiêu là có một đường giải thích rõ ràng cho giá trị cuối. Nếu nhiều Application cùng đặt một label namespace thành các giá trị khác nhau, reconcile của từng Application có thể tạo cạnh tranh ghi.

### Khi có Namespace manifest cùng tên

Ví dụ nguồn đã chứa:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-staging
  labels:
    learning.example.com/team: platform
```

Đây là một Namespace được khai báo trực tiếp. Tài liệu Argo CD nêu manifest Namespace cùng tên được ưu tiên hơn cấu hình managedNamespaceMetadata. Vì vậy, không phân tán ý định cho cùng một key sang cả hai nơi rồi mong chúng được cộng tự động theo ý muốn.

Trong mã sync engine, việc tạo namespace tự động cũng xét resource Namespace đã có trong tập nguồn. [Namespace task trong sync engine](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

### Namespace dùng chung cần một chủ sở hữu rõ

Nếu platform quản lý namespace và nhiều Application triển khai workload vào đó, các Application có thể chỉ dùng namespace đã cấp. Những key muốn thay đổi cần đi qua nguồn sở hữu tương ứng hoặc một thỏa thuận quản lý field đã xác minh.

Không để mỗi ứng dụng tự suy rằng destination.namespace khiến nó sở hữu toàn namespace.

## 5. Tạo namespace, quản lý metadata và resource tracking là ba chuyện riêng

Một namespace được tạo tự động có thể tồn tại mà không trở thành resource được Application tracking theo cách giống manifest workload.

Tài liệu stable hiện hành mô tả namespace được tạo theo cơ chế này thường không được gắn tracking mặc định. Việc chủ động gắn tracking để nhận ownership có thể đưa namespace vào phạm vi quản lý/xóa; cần đánh giá theo phiên bản và cấu hình thật. [Namespace Metadata](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#namespace-metadata).

Vì thế, phân biệt:

```text
CreateNamespace        → khả năng tạo namespace đích khi cần
managedNamespaceMetadata → những key metadata được khai báo
Resource tracking     → liên hệ ownership với Application
```

Không coi việc khai báo maps metadata rỗng là bằng chứng namespace tự động được nhận ownership. Cũng không tự thêm tracking annotation/label để bắt chước một ví dụ của phiên bản khác.

### Kiểm chứng tracking theo môi trường

Argo CD có các phương pháp tracking khác nhau, cùng thông tin installation khi nhiều instance tham gia. Đọc cấu hình instance và metadata live để biết ý nghĩa của những key đó. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Với namespace, nhận ownership có ảnh hưởng lớn vì những ứng dụng khác có thể cùng dùng tài nguyên bên trong. Quyết định đó cần thể hiện rõ trong thiết kế lifecycle.

## 6. Adoption namespace hiện hữu cần đọc metadata trước

Namespace có sẵn có thể mang dữ liệu từ nhiều nguồn:

| Nhóm metadata | Ví dụ mục đích |
|---|---|
| Phân loại môi trường | Team, cost center, environment |
| Chính sách bảo mật | Labels được admission sử dụng |
| Kết nối | Labels được namespaceSelector sử dụng |
| Hệ thống vận hành | Backup, quan sát, nền tảng hoặc integration |
| Metadata hệ thống | Những key do Kubernetes/controller tạo |

Trước khi bật quản lý metadata, chụp dữ liệu hiện hành:

```bash
kubectl get namespace catalog-staging -o yaml --show-managed-fields
```

Ghi những key đang có, giá trị cần giữ, manager tương ứng và nguồn chịu trách nhiệm. Không export toàn bộ live YAML rồi đưa nguyên cả status, UID hoặc managedFields vào Git.

### Xem lịch sử CSA/SSA

Namespace cũ có thể được tạo bằng client-side apply. Việc đưa một workflow SSA vào cần xét last-applied và field management để tránh xóa metadata ngoài ý định.

Tài liệu namespace metadata khuyến nghị chuyển namespace hiện hữu sang SSA phù hợp trước khi adoption khi nó đã có metadata được quản lý theo cách cũ. Kế hoạch cụ thể cần khớp phiên bản, manager và scope field.

Kubernetes cung cấp cơ chế field management và chuyển đổi giữa cách apply; những field từng quản lý và những manager khác ảnh hưởng kết quả. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

### Một kế hoạch adoption có thể kiểm chứng

1. Xác nhận namespace thuộc bên nào và có dùng chung không.
2. Lập danh sách key được chuyển, key cần giữ và key không được chạm.
3. Đọc cơ chế apply/ownership đang có.
4. Chuẩn bị chuyển đổi trên môi trường tương đương theo đúng phiên bản.
5. Áp dụng một phạm vi metadata nhỏ có mục tiêu.
6. So sánh trước/sau và kiểm tra hệ thống sử dụng các key đó.

Không suy rằng “chỉ thêm hai labels” luôn là thao tác không ảnh hưởng tới phần còn lại. Cần chứng minh kết quả merge và quyền quản lý field thực tế.

## 7. Metadata namespace có thể đổi hành vi hệ thống

Labels không chỉ để sắp xếp trong UI. Ví dụ Pod Security Admission dùng những labels namespace để lựa chọn cách áp dụng chính sách. Thay đổi chúng cần được hiểu như thay đổi hành vi admission. [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/).

NetworkPolicy có thể dùng namespaceSelector; đổi một label được selector tham chiếu có thể thay đổi tập namespace khớp chính sách. [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Những câu hỏi nên hỏi trong review:

- Key mới được ai đọc?
- Nó ảnh hưởng tài nguyên mới, tài nguyên đang chạy hay cả hai theo cơ chế của hệ thống?
- Có chính sách selector/admission nào đang dùng giá trị cũ không?
- Có controller khác ghi lại key đó không?
- Đổi key cần bước triển khai hoặc kiểm tra tiếp theo nào?

### Dùng key có mục đích và chủ sở hữu

Ví dụ bảng metadata:

| Key | Nguồn quyết định | Bên sử dụng | Cách xác minh |
|---|---|---|---|
| `learning.example.com/team` | Nguồn namespace | Báo cáo nội bộ | Đọc label trên API |
| `learning.example.com/environment` | Cấu hình môi trường | Quy trình vận hành | Đối chiếu namespace đúng đích |
| Một key chính sách thật | Nguồn chính sách tương ứng | Admission/controller | Kiểm tra theo chức năng chính sách |

Các key mẫu trong lab không được dùng để ngầm kích hoạt chính sách thật. Khi thay bằng key hệ thống thực tế, bổ sung phép kiểm tra chức năng tương ứng.

## 8. Quyền tạo namespace và chính sách project

Namespace là resource cấp cluster, nên cần xem quyền theo danh tính Argo CD thực sự dùng trên cluster đích. Quyền của người đang chạy kubectl trên máy cá nhân không tự chứng minh quyền của controller.

Khi đồng bộ thất bại, phân biệt:

| Dấu hiệu | Vùng kiểm tra |
|---|---|
| Forbidden khi tạo/patch Namespace | Quyền danh tính triển khai trên cluster |
| Destination không được phép | Cấu hình AppProject và destination |
| Admission từ chối namespace/metadata | Chính sách admission, label bắt buộc |
| Resource vẫn dùng namespace khác | Manifest cuối sau render |
| Namespace đang Terminating | Lifecycle xóa và controller liên quan |
| Không truy cập được cluster | Kết nối và credential đúng cluster |

AppProject giới hạn những nguồn, destination và loại tài nguyên được phép theo thiết kế. Xem nó cùng quyền Kubernetes và message thực tế. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### Namespace có mặt chưa đồng nghĩa môi trường đã đầy đủ

Một môi trường có thể còn cần ResourceQuota, LimitRange, NetworkPolicy, RBAC hoặc cấu hình nền tảng khác. Hãy khai báo và phân phối những resource đó ở nguồn sở hữu của chúng.

Nếu workload chỉ được phép triển khai sau khi những điều kiện nền tảng hoàn tất, mô hình hóa thứ tự/điều kiện đó trong quy trình. Một Namespace vừa tạo xong chưa tự chứng minh những điều kiện ấy đã đạt.

## 9. Vòng đời namespace phải được đánh giá từ đầu

Trước khi để một Application quản lý namespace như một resource, cần trả lời:

- Ai còn dùng namespace?
- Namespace có chứa dữ liệu hoặc workload ngoài Application không?
- Khi Application bị xóa, namespace được giữ hay thu hồi theo cơ chế nào?
- Khi đổi destination, namespace cũ và tài nguyên cũ được xử lý thế nào?
- Khi không dùng CreateNamespace nữa, ai tiếp tục quản lý metadata?

Xóa Application có lựa chọn cascade và finalizer riêng. Không dùng sự hiện diện của CreateNamespace để suy ra mọi trường hợp namespace sẽ được giữ hoặc luôn bị xóa. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

### Đổi destination không phải phép di chuyển namespace

```diff
 destination:
-  namespace: catalog-staging
+  namespace: catalog-next
```

Đây là thay đổi đích triển khai. Nó chưa mô tả việc chuyển dữ liệu, service client, quyền hay tài nguyên còn lại ở namespace trước.

Nếu cần đổi môi trường, lập danh sách tài nguyên và bước migration cụ thể. Namespace không phải một thư mục được đổi tên bằng cách sửa một chuỗi trong Application.

## 10. Quan sát đúng lớp khi metadata chưa như mong muốn

Một bộ lệnh đọc minh họa:

```bash
argocd app get catalog-staging --refresh --show-operation
kubectl get application catalog-staging -n argocd -o yaml
kubectl get namespace catalog-staging -o yaml --show-managed-fields
```

Đối chiếu ba phần:

```text
Nguồn Application → spec live → Namespace live sau operation
```

Nếu nguồn đúng mà spec live khác, tìm lớp quản lý Application. Nếu spec live đúng nhưng namespace chưa đổi, kiểm tra đã có sync, CreateNamespace có hiệu lực, Namespace manifest có mặt hay có lỗi API.

### Namespace tạo theo cơ chế sync có thể không phải manifest nguồn

Output manifest workload và nhiệm vụ tạo namespace trong operation không nhất thiết là cùng một danh sách. Đọc thêm operation và object Namespace thật, thay vì chỉ kết luận từ việc không thấy Namespace trong một file render.

### Thay metadata không bảo đảm operation tự khởi phát

Khi chỉ đổi cấu hình managed namespace, cần xác nhận cơ chế môi trường có tạo lần sync phù hợp. Trong lab, chủ động manual sync giúp quan sát một lượt rõ ràng.

Một Application đang Synced không thay việc kiểm tra key metadata quan trọng trên Namespace live.

## 11. Lab: tạo namespace đích mới và cập nhật metadata

Lab dùng Application riêng, repository riêng và namespace mới `gitops-namespace-lab`. Trước khi làm, xác minh tên chưa tồn tại; nếu đã có, kiểm tra ownership hoặc chọn tên lab khác. Không xóa namespace có sẵn để chuẩn bị bài thực hành.

### 11.1. Nguồn workload không khai báo Namespace

Trong path `labs/namespace-metadata`, tạo ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: namespace-demo
data:
  release: lab-v1
```

Manifest không có namespace, để resource nhận destination tương ứng. Không thêm manifest Namespace trong lượt này, nhằm quan sát riêng cơ chế CreateNamespace.

### 11.2. Application đầy đủ

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: namespace-metadata-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/namespace-metadata
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-namespace-lab
  syncPolicy:
    managedNamespaceMetadata:
      labels:
        learning.example.com/team: demo
        learning.example.com/environment: lab
      annotations:
        learning.example.com/change: LAB-NS-01
    syncOptions:
      - CreateNamespace=true
```

Thay repository bằng nguồn thật, kiểm tra quyền/project/schema và tạo Application theo quy trình lab. Ví dụ không bật automated sync để có thể ghi rõ mốc quan sát.

### 11.3. Review rồi đồng bộ

```bash
argocd app get namespace-metadata-lab --refresh --show-operation
argocd app diff namespace-metadata-lab
argocd app sync namespace-metadata-lab
argocd app get namespace-metadata-lab --show-operation
kubectl get namespace gitops-namespace-lab -o yaml --show-managed-fields
kubectl get configmap namespace-demo -n gitops-namespace-lab -o yaml
```

Xác minh:

1. Namespace tạo ở đúng cluster và đúng tên.
2. Các key metadata mẫu có giá trị dự kiến.
3. ConfigMap nằm trong namespace đích.
4. Operation không có lỗi quyền/admission.
5. Tracking và managedFields được đọc đúng theo phiên bản/cấu hình, không suy từ tên Application.

### 11.4. Đổi một key metadata có chủ đích

Sửa nguồn sở hữu Application:

```diff
       annotations:
-        learning.example.com/change: LAB-NS-01
+        learning.example.com/change: LAB-NS-02
```

Áp dụng Application theo mô hình lab, sync lại và đọc Namespace live. Đối chiếu key vừa đổi cùng những key khác cần giữ.

Việc đọc toàn bộ metadata trước/sau giúp phát hiện ngoài tác động dự kiến. Không chỉ dùng một JSONPath lấy đúng key mới rồi bỏ qua phần bị mất nếu có.

### 11.5. Quan sát xung đột nguồn khai báo trong lượt riêng

Trong một lượt lab riêng, thêm manifest Namespace cùng tên với key `learning.example.com/team` khác giá trị managedNamespaceMetadata. Trước khi sync, dự đoán nguồn nào được ưu tiên rồi đối chiếu kết quả live.

Sau bài tập, đưa cấu hình về một nguồn quyết định rõ ràng. Không để hai giá trị trái nhau tồn tại như trạng thái vận hành thông thường.

## 12. Lab adoption một namespace hiện hữu dùng SSA

Dùng namespace lab khác, ví dụ `gitops-adopt-lab`, chưa chứa tài nguyên dùng chung. Một workflow nền tảng lab chuẩn bị namespace bằng file:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gitops-adopt-lab
  labels:
    learning.example.com/platform: retained
```

```bash
kubectl apply --server-side --field-manager=lab-platform -f namespace-baseline.yaml
kubectl get namespace gitops-adopt-lab -o yaml --show-managed-fields
```

Ghi key platform và manager trước adoption. Tạo một Application lab độc lập hướng tới namespace này, với managedNamespaceMetadata chỉ khai báo key riêng của ứng dụng:

```yaml
managedNamespaceMetadata:
  labels:
    learning.example.com/application: demo
  annotations:
    learning.example.com/change: LAB-ADOPT-01
```

Giữ `CreateNamespace=true`, không đưa Namespace manifest vào nguồn workload của lượt này. Sync rồi đọc toàn bộ metadata/managedFields để xác minh key platform còn được giữ và key mới có mặt.

Lab chuẩn bị namespace bằng SSA để quan sát phạm vi field rõ hơn. Nó chưa thay cho kế hoạch migration của namespace production đã có lịch sử CSA, manager khác hoặc metadata chính sách phức tạp.

## 13. Những chẩn đoán dễ gây thay đổi sai

| Kết luận vội | Điều cần kiểm tra |
|---|---|
| Bật CreateNamespace sẽ tạo mọi namespace trong YAML | Destination và từng namespace đã render |
| Metadata của Application chính là metadata Namespace | Vị trí managedNamespaceMetadata và object live |
| Có metadata là đã sở hữu toàn Namespace | Tracking, field management và lifecycle |
| Maps rỗng nghĩa tự nhận tracking | Hành vi đúng phiên bản, metadata live |
| Label mới đã có nên adoption không mất gì | Toàn bộ metadata trước/sau và những hệ thống liên quan |
| Mọi field SSA đều được giữ tự động | Ownership, migration, conflict policy và manifest intent |
| Namespace tồn tại nên rollout sẽ thành công | Quyền, quota, network, admission và workload |
| Đổi destination là di chuyển resource cũ | Kế hoạch migration và kiểm kê namespace cũ |
| Namespace manifest và metadata tự cộng như mong muốn | Nguồn có ưu tiên và giá trị render cuối |
| Xóa Application chắc chắn giữ namespace | Cơ chế tracking, cascade và quyền sở hữu thật |

Nếu một label bị controller khác đổi lại, tìm chủ sở hữu key đó trước khi tăng nhịp sync. Hai bên liên tục ghi đè nhau là vấn đề ranh giới quản lý, không chỉ là độ trễ reconcile.

## 14. Kết quả cần đạt khi quản lý namespace có chủ đích

Bạn nên chỉ ra được namespace nào được tạo, Application nào yêu cầu, những key nào do nguồn này duy trì và ai chịu trách nhiệm lifecycle namespace.

Khi kết hợp đúng destination, CreateNamespace, managedNamespaceMetadata và ownership thực tế, cấu hình GitOps có thể cung cấp môi trường theo ý định rõ ràng. Bằng chứng cuối cần nằm ở Namespace live cùng những resource và chính sách sử dụng metadata đó, không chỉ ở một file Application đã được lưu.