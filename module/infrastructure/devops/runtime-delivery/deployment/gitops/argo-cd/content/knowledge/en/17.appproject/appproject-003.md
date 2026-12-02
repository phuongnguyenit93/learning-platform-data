# Giới hạn destination theo cluster và namespace

Một tên namespace chưa đủ để xác định nơi ứng dụng được triển khai. `catalog-staging` trên cluster thử nghiệm khác với namespace cùng tên trên cluster production. Trong AppProject, destination cần được review như **một cặp cluster và namespace**.

Giới hạn đúng cặp này giúp nhóm ứng dụng phát hành trong phạm vi đã thống nhất. Nó cũng giúp phân biệt lỗi chính sách với lỗi kết nối, quyền Kubernetes hoặc namespace chưa được cấp.

Bài thuộc chương **AppProject** của module **DEVOPS_ARGO_CD**, tập trung vào khai báo destination, cách đọc allow/deny, namespace trong manifest và kiểm chứng những trường hợp được phép hoặc bị từ chối.

## 1. Tách destination của Application và policy của AppProject

Application nêu nơi nó muốn triển khai:

```yaml
spec:
  project: catalog-staging
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
```

AppProject nêu những nơi được phép:

```yaml
spec:
  destinations:
    - server: https://kubernetes.default.svc
      namespace: catalog-staging
```

Hai cấu hình phục vụ hai câu hỏi khác nhau:

| Đối tượng | Câu hỏi |
|---|---|
| Application | Lần đối soát ứng dụng này nhắm cluster/namespace nào? |
| AppProject | Những cluster/namespace nào nằm trong phạm vi được phép? |

Application không được phép chọn đích ngoài policy chỉ vì nó khai báo destination hợp lệ về schema. Ngược lại, project cho phép một đích không có nghĩa mọi Application tự triển khai tới đích đó.

### Namespace chứa Application là một trục khác

```yaml
metadata:
  name: catalog-api-staging
  namespace: argocd
```

Namespace `argocd` ở trên là nơi chứa Application CR trong ví dụ. Nó không tự trở thành namespace workload, cũng không quyết định thay `spec.destination.namespace`.

Khi review, ghi rõ namespace của control plane/Application và namespace của resource ứng dụng. Tên giống nhau trong một môi trường không làm hai vai trò này trở thành một.

## 2. Mỗi entry cho phép một cặp, không tạo tích chéo tùy ý

Ví dụ một project có hai đích:

```yaml
spec:
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-staging
    - server: https://production-api.example.com:6443
      namespace: catalog-production
```

Đọc theo từng dòng ghép cluster với namespace:

| Cluster | Namespace | Được hai entry trên cho phép? |
|---|---|---|
| staging-api | catalog-staging | Có |
| production-api | catalog-production | Có |
| staging-api | catalog-production | Không |
| production-api | catalog-staging | Không |

Hai server và hai namespace trong YAML không tạo ra bốn tổ hợp được phép. Từng destination cần khớp một entry phù hợp, rồi còn phải xét những rule từ chối và cấu hình hiệu lực khác.

Các rule destination và quy tắc cho phép/từ chối được mô tả trong [Projects — Managing Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#managing-projects).

### Khi nào nên tách project thay vì thêm đích?

Nếu production có nguồn đáng tin cậy hoặc người được sync khác staging, thêm production vào cùng project có thể mở rộng trách nhiệm vượt ý định. Hãy cân nhắc một project riêng cho production và các role tương ứng.

Nếu nhiều đích thật sự thuộc cùng trách nhiệm, giữ một project vẫn có thể phù hợp. Quyết định dựa trên quyền và quy trình vận hành, không chỉ dựa trên số lượng cluster.

## 3. Xác định đúng cluster trước khi viết policy

Trong Application, cluster có thể được chỉ định bằng server hoặc tên cluster đã đăng ký. Ví dụ chọn server:

```yaml
destination:
  server: https://staging-api.example.com:6443
  namespace: catalog-staging
```

Hoặc chọn tên đã đăng ký tương ứng:

```yaml
destination:
  name: staging-eu
  namespace: catalog-staging
```

Chọn một cách xác định cluster cho Application, không điền cả server và name như hai yêu cầu độc lập. Xem cấu trúc destination trong [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### Không nhầm tên cluster với kube-context

| Giá trị | Vai trò |
|---|---|
| Tên cluster trong Argo CD | Danh tính cluster do Argo CD đăng ký/tra cứu |
| Server URL của cluster | Kubernetes API endpoint trong cấu hình đích |
| Kube-context cục bộ | Cách kubectl trên máy người vận hành chọn cluster/user/namespace |
| Argo CD CLI context | Cách CLI chọn endpoint của server Argo CD |

Những giá trị này có thể được đặt tên tương tự cho dễ nhớ nhưng không tự thay thế nhau.

Đặc biệt, `--server` của CLI Argo CD dùng để chọn server Argo CD trong ngữ cảnh lệnh tương ứng; đừng lấy nó làm bằng chứng `spec.destination.server` đã nhắm đúng Kubernetes API.

### Đọc inventory có mục tiêu

```bash
argocd cluster list
argocd cluster list -o json
```

Đối chiếu server, tên, phạm vi đăng ký và tình trạng kết nối của cluster mà người đọc có quyền xem. Lệnh list và các dạng output được mô tả tại [argocd cluster list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_list/).

Dùng URL thực tế trong inventory thay vì tự gõ một hostname có vẻ tương đương. Hai endpoint hoặc alias cần được xác minh theo cấu hình đăng ký, không suy từ việc cùng trỏ vào một hạ tầng mạng.

### Server và name trong AppProject

Project specification hiện hành cho phép định danh cluster bằng server, name hoặc các trường tương ứng trong destination. Mã matching hiện hành xét server **hoặc** name cho phần cluster; thêm cả hai không biến nó thành điều kiện bắt buộc cả hai cùng khớp. [Project Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/), [Destination matching implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/app_project_types.go).

Bài dùng server trong policy để dễ đối chiếu cặp đích. Nếu dùng name, xác minh hỗ trợ và cách matching của đúng phiên bản API/CLI đang vận hành; không trộn hai cách biểu đạt để tạo một mức hạn chế chỉ tồn tại trong suy đoán.

## 4. Bắt đầu từ đích cụ thể trước khi mở wildcard

Một policy dễ review:

```yaml
spec:
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-api-staging
    - server: https://staging-api.example.com:6443
      namespace: catalog-worker-staging
```

Nếu tổ chức quản lý nhất quán một dải namespace, có thể cân nhắc glob:

```yaml
spec:
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-staging-*
```

Ý nghĩa vận hành phụ thuộc những namespace nào có tên khớp. Quy ước đặt tên cần gắn với quy trình cấp namespace và ownership thật.

| Pattern | Phạm vi cần review |
|---|---|
| catalog-staging-api | Một namespace cụ thể |
| catalog-staging-* | Những namespace khớp tiền tố |
| catalog-* | Có thể gồm cả môi trường/trách nhiệm khác của Catalog |
| * | Mọi namespace trong phần cluster được matching |

Pattern không chứng minh ai sở hữu namespace. Nếu một namespace production cũng khớp `catalog-*`, tên pattern không tự biết đó là production để loại ra.

### Hai wildcard mở hai chiều

```yaml
spec:
  destinations:
    - server: "*"
      namespace: "*"
```

Phạm vi này rất rộng. Một ngoại lệ từ chối vài namespace không làm nó tương đương một allow-list nhỏ, vì những cluster/namespace mới xuất hiện sau này vẫn cần được xét theo policy đó.

Chỉ dùng phạm vi rộng khi nó đúng trách nhiệm đã được giao. Không thêm wildcard tạm thời để xử lý một lỗi chưa được phân loại rồi quên thu hồi.

## 5. Dùng deny để biểu đạt ngoại lệ rõ ràng

Ví dụ cho phép nhóm namespace staging nhưng loại một namespace đã dành riêng:

```yaml
spec:
  destinations:
    - server: https://staging-api.example.com:6443
      namespace: catalog-staging-*
    - server: https://staging-api.example.com:6443
      namespace: "!catalog-staging-reserved"
```

Bảng cần kiểm chứng cho policy ví dụ:

| Cluster | Namespace | Kỳ vọng |
|---|---|---|
| staging-api | catalog-staging-api | Cho phép |
| staging-api | catalog-staging-reserved | Từ chối |
| staging-api | billing-staging-api | Từ chối vì ngoài phần cho phép |
| production-api | catalog-staging-api | Từ chối vì cluster không được cho phép |

Dùng dấu `!` ở rule từ chối theo cú pháp hỗ trợ; quote chuỗi trong YAML. Không dùng một danh sách chỉ có phủ định rồi suy rằng nó là thiết kế allow-list hoàn chỉnh.

### Deny không bị ghi đè bằng cách đặt allow xuống dưới

Đừng đọc danh sách như firewall theo kiểu gặp một dòng allow cuối cùng là thắng. Mục tiêu là có rule cho phép phù hợp và không bị rule từ chối áp dụng.

Một rule từ chối namespace cần phần cluster đúng phạm vi. Muốn chỉ chặn một namespace trên cluster staging, hãy biểu đạt cluster đó; một deny có server wildcard có thể tác động nhiều cluster hơn ý định.

Không dùng `!*` như cách tạo policy không cho phép gì. Với nhu cầu đóng phạm vi, dùng cấu hình được hỗ trợ và kiểm chứng trạng thái hiệu lực thay vì tạo một pattern bị tài liệu coi là không hợp lệ.

### Giữ số ngoại lệ vừa đủ hiểu

Một allow-list nhỏ thường dễ soát hơn nhiều rule wildcard xen kẽ phủ định. Nếu phải giải thích quá lâu vì sao một cặp được phép, cân nhắc chia project hoặc chuyển sang các entry cụ thể hơn.

Các thay đổi deny cần có ví dụ được phép và bị chặn đi kèm. Chỉ kiểm tra một trường hợp thành công có thể bỏ sót phạm vi được mở rộng ngoài ý định.

## 6. Namespace trong manifest mới là nơi resource sẽ được gửi tới

Ví dụ Application có destination namespace `catalog-staging`, nhưng manifest chứa:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: shared-services
data:
  mode: staging
```

Không suy rằng Argo CD sẽ tự viết lại namespace trên thành `catalog-staging`. Field destination cung cấp namespace cho resource namespaced chưa khai báo giá trị tương ứng; namespace đã có trong manifest cần được đọc riêng.

Controller hiện hành kiểm tra namespace của resource namespaced với destination policy khi đánh giá quyền sync. [Sync permission validation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync.go).

### Vì sao chỉ review Application là chưa đủ?

Một nguồn có thể render nhiều namespace. Helm values, Kustomize namespace transform hoặc manifest thô có thể làm namespace cuối khác với điều người review nhìn thấy ở một file đầu vào.

Dùng một bảng inventory của **kết quả render**:

| Group/kind | Tên | Namespace sau render | Cluster đích |
|---|---|---|---|
| ConfigMap | catalog-settings | catalog-staging | staging-api |
| apps/Deployment | catalog-api | catalog-staging | staging-api |
| Service | internal-api | shared-services | staging-api |

Dòng thứ ba cần được giải thích bằng quyền và ownership riêng. Đừng tự mở cả `shared-services` vào project chỉ vì một chart mặc định chọn namespace đó.

### Application nhiều namespace

Nếu một Application thực sự cần nhiều namespace trên cùng cluster, project phải cho phép những cặp tương ứng và manifest phải thể hiện chúng đúng ý định.

Làm rõ nhóm chịu trách nhiệm từng namespace và tác động khi thay đổi/xóa Application. Được phép deploy vào nhiều nơi không tự bảo đảm lifecycle của mọi consumer ở những nơi đó đã được thiết kế.

## 7. Destination không thay chính sách cho resource cấp cluster

Namespace, CRD, ClusterRole hoặc những loại resource cluster-scoped không nằm bên trong namespace workload theo cùng cách ConfigMap nằm trong namespace.

Một destination namespace cụ thể không tự hạn chế tên của mọi resource cấp cluster mà Application có thể khai báo. Cần đọc policy resource kind và các ràng buộc hỗ trợ tương ứng.

Ví dụ một project lab chỉ dùng ConfigMap:

```yaml
spec:
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thiết kế này tách việc triển khai workload namespaced khỏi trách nhiệm cung cấp Namespace hoặc CRD. Namespace đích được chuẩn bị trước trong lab.

### Tạo namespace là một quyết định riêng

`CreateNamespace=true` là một sync option cho việc cung cấp namespace đích theo cơ chế của Argo CD. Nó không phải cách bỏ qua project destination hoặc cấp thêm quyền Kubernetes cho controller. Xem hành vi của tùy chọn tại [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace).

Nếu nguồn có cả một manifest Namespace, còn phải review ownership, resource policy và dữ liệu trong namespace đó khi thu hồi. Không mở toàn bộ cluster resource chỉ để làm một lần tạo namespace vượt qua lỗi.

## 8. Phạm vi hiệu lực có thể đến từ nhiều nguồn cấu hình

Đọc `spec.destinations` là bước cần thiết nhưng có thể chưa đủ trong một hệ thống dùng tính năng nâng cao.

### Project-scoped cluster

Tài liệu hiện hành mô tả rằng cluster được gắn với một project có thể bổ sung destination ngầm khi đánh giá. Nếu không giới hạn namespaces trên cấu hình cluster đó, phạm vi bổ sung có thể tương đương mọi namespace của cluster.

Những entry hiệu lực này không nhất thiết xuất hiện trong spec hoặc UI giống các entry được viết trực tiếp. Cần kiểm tra cấu hình cluster liên quan khi đánh giá phạm vi. [Project scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

Ví dụ tình huống điều tra:

```text
File AppProject chỉ ghi catalog-staging
Nhưng cluster được gắn project và không giới hạn namespaces
Người vận hành cần kiểm tra phạm vi được bổ sung khi đánh giá
```

Không khẳng định “chỉ một namespace” chỉ từ file đầu tiên.

### permitOnlyProjectScopedClusters

Tùy chọn sau ràng buộc việc dùng cluster theo phạm vi gắn project trong cơ chế tương ứng:

```yaml
spec:
  permitOnlyProjectScopedClusters: true
```

Nó không có nghĩa “chỉ cho namespace được viết trong file này” và không tự tạo một danh sách namespace nhỏ. Phải hiểu cả destination matching, cluster được gắn project và cấu hình namespace của cluster.

### Global project và nguồn sở hữu policy

Nếu có global project hoặc chính sách được kế thừa, đọc cấu hình hiệu lực của phiên bản đang vận hành. Nếu AppProject được Helm, Kustomize hay một ứng dụng quản trị tạo ra, sửa đúng nguồn đó.

Một patch live không được giữ trong nguồn có thể bị khôi phục. Ngược lại, một commit chưa được áp dụng không phải bằng chứng controller đã dùng policy mới.

## 9. Cho phép destination không bảo đảm operation thành công

Tách các lớp kiểm tra để tránh mở quyền sai nguyên nhân:

| Lớp | Câu hỏi |
|---|---|
| Đăng ký cluster | Argo CD có biết và phân giải được cluster đích không? |
| Destination policy | Cặp cluster–namespace có nằm trong phạm vi hiệu lực không? |
| Resource policy | Những loại resource render có được cho phép không? |
| Argo CD RBAC | Người hoặc automation có quyền yêu cầu operation không? |
| Kubernetes authorization | Identity thực thi có quyền API cần thiết không? |
| Admission/API | Nội dung resource có được chấp nhận không? |
| Trạng thái môi trường | Namespace, API hoặc controller cần thiết đã sẵn sàng chưa? |

Cluster management là một phần cấu hình riêng với project policy. [Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/).

Một lỗi `Forbidden` từ API không tự chứng minh destination thiếu entry. Một namespace chưa tồn tại không tự chứng minh cần server wildcard. Một lỗi credential không được giải quyết bằng cách cho phép mọi namespace.

### Namespace control plane cần được nhận diện riêng

Destination mở vào namespace cài Argo CD có thể cho ứng dụng khả năng thay đổi những thành phần quản trị hệ thống phân phối. Tài liệu declarative setup coi project triển khai được vào namespace Argo CD là phạm vi ở mức quản trị. [Declarative Setup — Projects](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Không đưa namespace control plane vào pattern sản phẩm chỉ vì tên của nó vô tình khớp quy ước hoặc vì một chart đòi tạo cấu hình ở đó.

## 10. Lab: kiểm chứng destination bằng một ConfigMap

Lab không cần production hay nhiều cluster để quan sát giới hạn namespace. Chuẩn bị:

- Argo CD ở namespace `argocd` trên cluster lab.
- Kube-context `workload-lab` đã được xác minh cho cluster này.
- Namespace `destination-lab-a` được cấp trước; phạm vi thử từ chối cũng chỉ dùng tên namespace lab.
- Repository lab có thể truy cập từ Argo CD.
- Project riêng không nhận destination bổ sung từ global/project-scoped cluster ngoài ý định.

Application trong bài không bật automated sync. Mục tiêu là đọc từng trường hợp, không tạo tài nguyên ngoài phạm vi cho phép.

### 10.1. Project cho phép đúng một cặp

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: destination-lab
  namespace: argocd
spec:
  description: Kiểm chứng cặp cluster và namespace đích
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: destination-lab-a
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay repository bằng địa chỉ thật. Tạo project qua quy trình lab và đọc lại cấu hình:

```bash
argocd proj get destination-lab
kubectl --context workload-lab get appproject destination-lab -n argocd -o yaml
```

Nếu control plane ở cluster khác, lệnh kubectl đọc AppProject phải trỏ cluster control plane tương ứng. Trong giả định lab hiện tại, hai nơi là cùng một cluster.

### 10.2. Manifest chưa khai báo namespace

Đặt tại path `labs/destination-policy`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: destination-demo
data:
  purpose: destination-policy-lab
```

Không có metadata.namespace trong nguồn này để quan sát việc dùng destination namespace. Xác minh tên object chưa bị nguồn khác quản lý trong namespace lab.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: destination-demo
  namespace: argocd
spec:
  project: destination-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/destination-policy
  destination:
    server: https://kubernetes.default.svc
    namespace: destination-lab-a
```

Commit/push nguồn, tạo Application đúng quy trình, review rồi sync:

```bash
argocd app get destination-demo --refresh
argocd app diff destination-demo
argocd app sync destination-demo
kubectl --context workload-lab get configmap destination-demo -n destination-lab-a -o yaml
```

Ghi namespace thật, UID, tracking metadata phù hợp và kết quả operation.

### 10.3. Chọn namespace không có trong allow-list

Đổi riêng destination namespace của Application lab sang `destination-lab-b` trong nguồn sở hữu Application. Không thay policy để thêm namespace này.

Làm mới và đọc condition/message:

```bash
argocd app get destination-demo --refresh
kubectl --context workload-lab get application destination-demo -n argocd -o yaml
```

Kỳ vọng là cặp đích không được project cho phép. Không cần cố phát operation triển khai vào namespace bị từ chối để chứng minh lỗi policy.

Phục hồi Application về `destination-lab-a`, xác nhận cấu hình hợp lệ trở lại. Đổi destination không phải phương án di chuyển ConfigMap cũ; bản đã triển khai vẫn cần được quan sát theo lifecycle thực tế.

### 10.4. Destination hợp lệ nhưng manifest nhắm namespace khác

Giữ destination của Application là `destination-lab-a`. Sửa ConfigMap trong nguồn:

```yaml
metadata:
  name: destination-demo
  namespace: destination-lab-b
```

Commit/push, đọc manifest render và review khác biệt. Trong phạm vi lab đã chuẩn bị, yêu cầu sync để quan sát kiểm tra namespace của resource; **không bật prune** cho thử nghiệm này.

Ghi resource result/message phù hợp và xác minh không có ConfigMap mới được tạo ở namespace ngoài policy qua operation đó. Việc giữ prune tắt giúp tránh dùng một thử nghiệm policy làm thao tác dọn object đã triển khai trước đó.

Nếu namespace lab-b chưa được cấp, lỗi API về namespace cũng là dữ liệu cần phân biệt. Bằng chứng về destination policy phải đến từ message kiểm tra quyền/phạm vi tương ứng, không chỉ từ việc không thấy object.

Phục hồi nguồn ConfigMap không có namespace như ban đầu, commit/push và đối soát lại Application. Lưu dấu vết thử nghiệm thay vì đổi sang credential rộng để bỏ qua kiểm tra.

### 10.5. Mở prefix và thêm ngoại lệ có chủ đích

Sau khi baseline đã được phục hồi, cập nhật nguồn AppProject lab:

```yaml
spec:
  destinations:
    - server: https://kubernetes.default.svc
      namespace: destination-lab-*
    - server: https://kubernetes.default.svc
      namespace: "!destination-lab-blocked"
```

Giữ nguyên source/resource policy khác. Áp dụng và đọc lại project live trước khi thử.

Chuẩn bị bảng xét policy:

| Namespace | Kỳ vọng trong cluster lab |
|---|---|
| destination-lab-a | Cho phép |
| destination-lab-b | Cho phép theo prefix, nếu các điều kiện khác phù hợp |
| destination-lab-blocked | Từ chối do ngoại lệ |
| unrelated-lab | Từ chối vì ngoài allow-list |

Dùng thay đổi Application có kiểm soát, mỗi lần chỉ một destination, để đọc validation tương ứng. Không sync sang nhiều namespace chỉ để tạo đủ object minh họa. Khả năng chọn destination và khả năng triển khai thành công cần được ghi riêng.

Kết thúc, phục hồi Application và policy lab về trạng thái đã chọn. Thu hồi đúng resource thực hành theo ownership đã ghi; không mặc định được xóa namespace được cấp trước.

## 11. Kiểm chứng nhiều cluster bằng ma trận trước khi thao tác

Khi có hai cluster lab đã được đăng ký và được phép dùng, mở rộng bảng kiểm thử theo cả hai chiều:

| Cluster | Namespace | Lý do kỳ vọng |
|---|---|---|
| lab-east | catalog-staging | Có entry cho phép đúng cặp |
| lab-west | catalog-staging | Chưa có entry cho phép cluster này |
| lab-east | billing-staging | Namespace ngoài phạm vi |
| lab-west | billing-staging | Không có cặp phù hợp |

Không đăng ký thêm cluster production hoặc cấp credential mới chỉ để hoàn thành một bài thử policy. Ma trận vẫn có giá trị để review cấu hình; kiểm chứng runtime cần môi trường và quyền đã được chuẩn bị.

### Điều cần ghi khi một cặp được cho phép bất ngờ

```text
Application và project:
Cluster đã được phân giải: name + server:
Namespace đích hoặc namespace resource:
Entry allow trực tiếp có thể khớp:
Entry deny liên quan:
Project-scoped cluster/namespaces:
Global policy hoặc nguồn kế thừa:
Phiên bản và message thực tế:
```

Không tự kết luận lỗi matching chỉ vì file nguồn đầu tiên có ít entry. Tìm đầy đủ các phần tạo policy hiệu lực trước khi sửa phạm vi.

## 12. Quản lý thay đổi destination bằng nguồn khai báo

Khi một đội cần namespace mới, yêu cầu nên nêu cặp cluster–namespace, nguồn ứng dụng, loại resource và người chịu trách nhiệm. Thêm destination là thay đổi quyền triển khai cho những Application dùng project đó.

Một trình tự có thể review:

1. Kiểm kê Application hiện thuộc project và đích chúng đang dùng.
2. Đọc source policy hiệu lực và cấu hình cluster liên quan.
3. Nêu cặp cần thêm/bỏ cùng ví dụ phải được phép và phải bị từ chối.
4. Sửa nguồn AppProject với phạm vi nhỏ nhất đáp ứng nhu cầu đã chốt.
5. Đọc lại project live, kiểm chứng Application và kết quả operation phù hợp.
6. Ghi trách nhiệm đối với resource đã triển khai ở đích cũ hoặc đích mới.

### Lệnh CLI và nguồn quản lý phải nhất quán

CLI hiện hành có cú pháp thêm destination như sau:

```bash
argocd proj add-destination catalog-staging https://staging-api.example.com:6443 catalog-staging
```

Nếu dùng tên cluster theo khả năng phiên bản hỗ trợ, CLI có tùy chọn tương ứng; xem [argocd proj add-destination](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_add-destination/).

Đây là ví dụ thao tác cấu hình, không phải chỉ dẫn sửa live khi project đang do một nguồn GitOps khác quản lý. Trong trường hợp đó, thay đổi nguồn và đọc lại hiệu lực là đường giữ chính sách bền vững.

### Bỏ destination không phải xóa tài sản

Khi bỏ một cặp khỏi project, những resource đã được triển khai không tự trở thành một kế hoạch thu hồi hoàn chỉnh. Operation hoặc quan sát sau đó có thể bị ảnh hưởng bởi phạm vi mới.

Lập kế hoạch bàn giao/thu hồi riêng, bao gồm dữ liệu, consumer và khả năng quản lý còn lại. Không dùng thay đổi policy để thay một lần migration namespace hoặc cluster chưa được chuẩn bị.

### Đổi destination của Application không phải migration dữ liệu

Một Application nhắm sang cluster hoặc namespace mới có thể tạo một tập resource ở nơi mới theo nguồn. Nó không tự chuyển PV, credential, DNS hoặc mọi consumer từ nơi cũ.

Trước khi thay, xác định định danh resource ở hai nơi, ý định giữ hay thu hồi bản cũ và phương án phục hồi. Tránh gộp đổi destination với bật prune khi chưa review đầy đủ tác động.

## 13. Điều tra lỗi destination theo đúng bằng chứng

| Quan sát | Điều kiểm tra trước |
|---|---|
| Destination không được cho phép | Cặp server/name đã phân giải và namespace có khớp policy hiệu lực không? |
| Application dùng name nhưng policy có vẻ sai | Tên đó phân giải tới server nào, phiên bản matching xử lý ra sao? |
| Cùng tên namespace nhưng một cluster bị chặn | Entry có cho phép đúng cluster đó không? |
| App destination hợp lệ nhưng ConfigMap bị chặn | Namespace sau render của chính resource là gì? |
| Pattern cho phép rộng ngoài ý định | Glob khớp những namespace/cluster nào, có phạm vi ngầm không? |
| Namespace not found | Namespace đã được cấp hoặc có cơ chế tạo phù hợp chưa? |
| Forbidden từ Kubernetes API | Credential thực thi có quyền trên namespace/resource đó không? |
| Lỗi kết nối cluster | Endpoint, credential và trạng thái đăng ký cluster |
| Sửa policy rồi trở về cũ | Nguồn Helm/Kustomize/operator/GitOps nào đang đối soát? |
| Thu hẹp project rồi không quản lý được tài sản cũ | Kế hoạch lifecycle và phạm vi cho operation tiếp theo đã được review chưa? |

Khi đọc kết quả, gắn chúng với cùng instance Argo CD, cùng cluster đích và cùng thời điểm. Một kube-context đang chọn cluster khác có thể khiến lệnh kiểm chứng sự tồn tại của resource dẫn đến kết luận sai.

Không chữa lỗi bằng cách mở `server: "*"` và `namespace: "*"` trước khi biết lớp nào từ chối operation. Mục tiêu của điều tra là xác định điều kiện sai hoặc nhu cầu quyền thật, rồi sửa đúng nguồn tương ứng.

## 14. Kết quả cần đạt

Bạn cần đọc được destination như một cặp cluster–namespace, giải thích được allow/deny của những cặp cụ thể và kiểm tra namespace cuối của resource sau render.

Một policy tốt có phạm vi rõ, nguồn quản lý ổn định và ví dụ kiểm chứng cả trường hợp thành công lẫn bị chặn. Khi kết hợp thêm inventory cluster, quyền thực thi và kế hoạch lifecycle tài nguyên, giới hạn destination trở thành một ranh giới vận hành có thể review trong GitOps.