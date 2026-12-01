# Vai trò của AppProject trong tổ chức và giới hạn Application

Khi Argo CD phục vụ nhiều đội, một Application hợp lệ về YAML chưa chắc được phép lấy nguồn bất kỳ, triển khai vào bất kỳ cluster hoặc tạo mọi loại tài nguyên. Cần một nơi biểu đạt phạm vi mà nhóm ứng dụng được hoạt động.

**AppProject là đơn vị nhóm logic và đặt chính sách cho Application trong Argo CD.** Nó giúp tổ chức trách nhiệm theo đội hoặc môi trường, đồng thời giới hạn nguồn triển khai, đích triển khai, loại resource và quyền thao tác trên các ứng dụng thuộc project.

Bài thuộc chương **AppProject** của module **DEVOPS_ARGO_CD**. Mục tiêu là hiểu vai trò của project trong GitOps, thiết kế phạm vi có thể review và thực hành một Application được phép hoạt động trong phạm vi nhỏ.

## 1. Vì sao cần một lớp chính sách chung?

Giả sử một instance Argo CD phục vụ ba nhóm:

| Nhóm | Nhu cầu thông thường | Phạm vi không nên tự có |
|---|---|---|
| Catalog | Triển khai API và cấu hình ở môi trường staging | Thay CRD hoặc cấu hình control plane |
| Billing | Phát hành ứng dụng ở namespace riêng | Triển khai vào namespace của Catalog |
| Platform | Cung cấp API/controller dùng chung | Mọi đội sản phẩm cùng sửa lại tài nguyên nền tảng |

Chỉ đặt tên Application theo đội chưa tạo ra những giới hạn này. Một label `team=catalog` cũng chưa tự quyết định repository hoặc destination nào được phép.

AppProject biến một phần thỏa thuận tổ chức thành cấu hình được Argo CD kiểm tra. Khi review Application, người vận hành có thể đối chiếu với phạm vi project thay vì đọc từng ứng dụng như một ngoại lệ hoàn toàn riêng.

### Tổ chức và kiểm soát đi cùng nhau

Một project hữu ích thường trả lời được:

```text
Nhóm ứng dụng này thuộc trách nhiệm của ai?
Nguồn nào được tin cậy để triển khai?
Những cluster/namespace nào là nơi được phép triển khai?
Những loại resource nào thuộc trách nhiệm của nhóm?
Ai được xem, đồng bộ hoặc thay đổi ứng dụng qua Argo CD?
```

Nếu project chỉ có tên đẹp nhưng mọi nguồn, mọi đích và mọi quyền đều là wildcard, giá trị tổ chức vẫn có thể còn nhưng khả năng giới hạn thực tế rất rộng.

## 2. Quan hệ giữa AppProject và Application

Mỗi Application thuộc một project. Application chọn project bằng `spec.project`; nếu không chỉ rõ, nó dùng `default`. Đây là quan hệ được tài liệu Projects mô tả. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Ví dụ:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-api-staging
  namespace: argocd
spec:
  project: catalog-staging
  source:
    repoURL: https://git.example.com/commerce/catalog-config.git
    targetRevision: main
    path: environments/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
```

Đọc ví dụ theo ba đối tượng khác nhau:

| Giá trị | Ý nghĩa trong ví dụ |
|---|---|
| metadata.namespace: argocd | Namespace chứa Application CR |
| spec.project: catalog-staging | AppProject áp dụng chính sách |
| destination.namespace: catalog-staging | Namespace đích cho workload theo khai báo |

Tên project và namespace đích có thể giống nhau do quy ước. Chúng vẫn là hai khái niệm khác nhau.

### Một project có thể chứa nhiều Application

```mermaid
flowchart LR
    P[AppProject catalog-staging] --> A[Application catalog-api-staging]
    P --> B[Application catalog-worker-staging]
    P --> C[Application catalog-ui-staging]
    A --> N[Phạm vi namespace/cluster được phép]
    B --> N
    C --> N
```

Project không phải một nguồn manifest bổ sung được ghép tự động vào từng ứng dụng. Application vẫn khai báo source, destination và sync policy của mình; những lựa chọn đó phải nằm trong chính sách project.

### Project không sở hữu workload theo nghĩa ownerReference

Không dùng tên AppProject để suy ra ownerReference Kubernetes của Deployment, Pod hoặc ConfigMap. Resource tracking, controller Kubernetes và lifecycle khi xóa Application là những cơ chế cần đọc riêng.

Việc gán Application vào một project giúp chọn chính sách; nó không thay quan hệ controller của resource và không là bản sao lưu tài nguyên.

## 3. Bốn nhóm câu hỏi khi đọc project

| Nhóm chính sách | Câu hỏi thực tế | Field liên quan thường gặp |
|---|---|---|
| Nguồn | App được lấy manifest/chart từ nguồn nào? | sourceRepos |
| Đích | App được triển khai vào cluster/namespace nào? | destinations |
| Tài nguyên | Loại object nào được phép hoặc bị chặn? | Các resource whitelist/blacklist |
| Người và automation | Ai được làm gì với app qua Argo CD? | roles và chính sách RBAC liên quan |

Ngoài ra project có thể mang các chính sách như sync window, orphan monitoring hoặc cấu hình liên quan khác. Hãy hiểu chúng như những quyết định bổ sung; một project không cần bật mọi tính năng để có ích.

Cấu trúc API định nghĩa AppProject như một nhóm ứng dụng với các kiểm soát về nơi triển khai, nội dung triển khai và quyền truy cập/thao tác. [AppProject API implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/pkg/apis/application/v1alpha1/app_project_types.go).

### Chọn phạm vi dựa trên trách nhiệm chung

Những Application cùng project nên có những giới hạn và trách nhiệm tương đối nhất quán. Nếu cùng một đội nhưng staging và production có nguồn được tin cậy, đích và người duyệt khác nhau, tách project theo môi trường có thể làm chính sách dễ hiểu hơn.

Nếu mỗi Application bị đặt vào một project riêng mà policy giống hệt nhau, chi phí bảo trì có thể tăng mà chưa thêm được ranh giới hữu ích. Dùng nhu cầu quyền và vận hành để quyết định, thay vì chỉ sao chép cấu trúc thư mục Git.

## 4. Giới hạn nguồn: được phép dùng repo chưa có nghĩa đã có credential

Ví dụ một phần project:

```yaml
spec:
  sourceRepos:
    - https://git.example.com/commerce/catalog-config.git
```

Nó biểu đạt repository được phép cho Application thuộc project. Nó không tự tạo repository, cấp quyền đọc Git hoặc đăng ký credential của private repository.

Tách hai câu hỏi khi gặp lỗi nguồn:

```text
Project có cho phép dùng nguồn này không?
Argo CD có kết nối và đọc được nguồn đó không?
```

Một repository có credential hợp lệ vẫn có thể nằm ngoài chính sách project. Ngược lại, nguồn đã nằm trong allow-list vẫn có thể lỗi xác thực, certificate, URL hoặc revision.

### Source policy không thay quy trình review nội dung

Một repository được tin cậy có thể chứa nhiều path và nhiều thay đổi qua thời gian. `sourceRepos` không phải một cơ chế CODEOWNERS cho từng thư mục hoặc một chính sách duyệt pull request theo nhánh.

Khi nhóm ứng dụng dùng Helm/Kustomize, cần review cả dependency hoặc remote base. Tài liệu bảo mật nêu rằng repository allow-list giới hạn repository ban đầu; công cụ dựng manifest có thể tham chiếu những repository bổ sung. [Git & Helm repository security](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#remote-bases-and-helm-chart-dependencies).

Vì vậy, nhóm có quyền sửa nguồn được tin cậy cũng có khả năng thay đổi nội dung sẽ được render. Chính sách project và quy trình Git cần được thiết kế cùng nhau.

## 5. Giới hạn đích: cluster và namespace cần được đọc cùng nhau

Ví dụ:

```yaml
spec:
  destinations:
    - server: https://kubernetes.default.svc
      namespace: catalog-staging
```

Mục tiêu là cho phép phạm vi tương ứng trong ví dụ. URL in-cluster nói về cluster nơi bản cài Argo CD chạy; với một cluster đích khác, dùng định danh đã đăng ký và được xác minh trong môi trường thực tế.

Không suy rằng tên namespace `catalog-staging` giống nhau trên hai cluster thì hai đích đó tương đương. Khi review, ghi cả cluster và namespace.

### Destination policy không tự cung cấp môi trường

Cho phép một destination không tự:

- Đăng ký cluster hoặc tạo credential truy cập cluster.
- Tạo namespace đích.
- Cấp quyền Kubernetes cho identity mà Argo CD sử dụng.
- Cài CRD/operator mà ứng dụng cần.

Những bước đó thuộc quy trình cung cấp nền tảng hoặc một nguồn quản lý phù hợp. Nếu cần tạo namespace qua Application, phải đánh giá cả cơ chế tạo và quyền cho resource cấp cluster tương ứng.

### Namespace của manifest cũng cần được kiểm tra

`destination.namespace` không phải lệnh viết lại mọi namespace đã được khai báo rõ trong manifest. Đừng nhìn một field Application rồi bỏ qua YAML đã render.

Controller hiện hành kiểm tra group/kind và namespace của resource khi đánh giá quyền sync. Manifest nhắm một namespace khác phải được đánh giá theo destination policy tương ứng. [Sync permission validation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync.go).

### Khi môi trường có project-scoped cluster

Phạm vi hiệu lực có thể cần đọc thêm cấu hình cluster được gắn với project. Tài liệu hiện hành mô tả các destination được bổ sung ngầm khi đánh giá project-scoped cluster; trường namespaces trên cấu hình cluster cũng có liên quan.

Vì vậy, với môi trường dùng tính năng đó, không kết luận toàn bộ phạm vi chỉ từ một ảnh chụp `spec.destinations`. Xác minh hành vi đúng phiên bản và các nguồn cấu hình liên quan. [Project scoped Repositories and Clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters).

## 6. Giới hạn loại resource và trách nhiệm nền tảng

Ứng dụng có thể chỉ cần Deployment, Service và ConfigMap. Nó không nhất thiết cần tự thay CRD, ClusterRole hoặc Namespace.

Phân biệt hai nhóm:

| Nhóm resource | Ví dụ | Câu hỏi review |
|---|---|---|
| Namespaced | Deployment, Service, ConfigMap, Secret | Nhóm có trách nhiệm quản lý loại object này không? |
| Cluster-scoped | CRD, ClusterRole, Namespace | Nguồn nào được quyết định cấu hình chung của cluster? |

Namespace là resource cấp cluster dù nó chứa nhiều resource namespaced. Không xếp Namespace vào nhóm namespaced chỉ vì tên của nó là tên nơi triển khai.

Kubernetes dùng namespace để tạo phạm vi cho những resource có hỗ trợ namespace; một số loại object không nằm trong phạm vi đó. [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

### Chọn danh sách cho phép đủ dùng

Ví dụ project ứng dụng có thể cho phép những loại cần thiết và không cho phép resource cấp cluster. Nếu Helm chart mới sinh thêm ServiceAccount hoặc Job, review lý do cần loại đó và cập nhật policy có phạm vi.

Không sửa thành `group: "*", kind: "*"` ngay khi gặp lỗi đầu tiên. Lỗi loại resource đôi khi cho thấy một chart đang kéo theo trách nhiệm platform ngoài mong muốn.

Tên các field và ví dụ khai báo có trong [Project Specification Reference](https://argo-cd.readthedocs.io/en/stable/operator-manual/project-specification/). Khi kết hợp allow/deny hoặc dùng các trường mới hơn, kiểm tra đúng schema và quy tắc của phiên bản thật.

### Cho phép kind không thay chính sách field

Cho phép Deployment không tự giới hạn mọi thuộc tính của container, volume hoặc service account mà Deployment có thể sử dụng. Những yêu cầu về nội dung Pod, networking hoặc quyền runtime cần các chính sách Kubernetes phù hợp.

Project là lớp giới hạn ở Argo CD. Nó không thay admission policy, quota, NetworkPolicy hoặc mô hình cô lập workload của nền tảng.

## 7. Quyền của người dùng và quyền của controller là hai lớp

Giả sử một kỹ sư được phép sync app trong project Catalog. Để operation thành công, cần phân biệt:

| Lớp | Câu hỏi |
|---|---|
| Argo CD RBAC | Danh tính người/automation có được yêu cầu thao tác này không? |
| AppProject policy | Application và resource có nằm trong phạm vi được project cho phép không? |
| Kubernetes authorization | Identity thực hiện thao tác API có quyền với tài nguyên đích không? |
| Kubernetes admission và API | Nội dung resource có được chấp nhận không? |

Có quyền bấm Sync không bảo đảm API sẽ cho phép tạo Deployment. Có credential cluster rộng cũng không tự cho một người dùng quyền sửa project qua Argo CD.

### Ví dụ role chỉ xem và đồng bộ

Đoạn bổ sung vào một project đã có source/destination/resource policy:

```yaml
spec:
  roles:
    - name: deployer
      description: Xem và đồng bộ ứng dụng staging của Catalog
      policies:
        - p, proj:catalog-staging:deployer, applications, get, catalog-staging/*, allow
        - p, proj:catalog-staging:deployer, applications, sync, catalog-staging/*, allow
      groups:
        - org:catalog-engineers
```

Đây là ví dụ về phạm vi thao tác, không tự cấu hình SSO hay tự tạo group. Giá trị groups phải khớp claims và cấu hình danh tính thật.

Đọc tổng quyền hiệu lực, bao gồm policy mặc định và các role/global policy khác. Một role project nhỏ không tự thu hẹp quyền rộng mà người dùng đã có từ nơi khác. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### Ai được sửa chính ranh giới?

Người được sync Application không nhất thiết phải được sửa AppProject. Nếu nhóm có thể tự mở destination sang production hoặc thêm mọi resource kind mà không review, ranh giới vừa thiết kế có thể bị thay đổi ngay tại nguồn.

Xác định owner cho nguồn AppProject, quy trình review thay đổi quyền và quyền truy cập trực tiếp Kubernetes vào control plane. Không chỉ review quyền của nút bấm trong UI.

## 8. default project và phạm vi control plane

`default` thuận tiện khi thử nghiệm ban đầu nhưng cấu hình ban đầu của nó rộng. Khi tổ chức nhiều đội, hãy kiểm kê ứng dụng đang dùng nó rồi chuyển sang những project có phạm vi phù hợp; không thu hẹp hàng loạt mà chưa biết tác động.

Những câu hỏi kiểm kê có ích:

```text
Application nào đang ở default, kể cả do không khai báo spec.project?
Chúng lấy nguồn nào và đang hướng tới cluster/namespace nào?
Loại resource thực tế được render là gì?
Những tài khoản hoặc automation nào đang thao tác?
```

### Đích là namespace Argo CD mang quyền lực lớn

Namespace control plane chứa những đối tượng có thể tác động cấu hình và quyền của hệ thống phân phối. Tài liệu declarative setup lưu ý rằng project được triển khai vào namespace Argo CD có quyền ở mức quản trị; nguồn và quyền truy cập phải được kiểm soát tương ứng. [Declarative Setup — Projects](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Bởi vậy một project ứng dụng thông thường không nên được mở vào `argocd` chỉ để vượt qua lỗi cấu hình hoặc cho chart cài một thứ chưa được phân loại trách nhiệm.

Nếu platform quản lý Argo CD bằng GitOps, dành một nguồn/project quản trị có ownership rõ ràng. Đừng trộn đường tự quản trị đó vào project phát hành sản phẩm chỉ vì cùng dùng một instance.

## 9. Namespace chứa Application không phải destination namespace

Trong cách dùng phổ biến của ví dụ, Application CR và AppProject nằm ở namespace control plane `argocd`; workload hướng tới namespace ứng dụng.

Argo CD còn có tính năng Application ở các namespace khác. Khi dùng tính năng này, phải đọc cả phạm vi namespace được bật cho hệ thống và `sourceNamespaces` của project.

```yaml
spec:
  sourceNamespaces:
    - catalog-apps
```

Đoạn trên nói về nơi được đặt Application CR trong cấu hình tính năng tương ứng. Nó không cho workload tự triển khai vào `catalog-apps`, cũng không là tên khác của `sourceRepos`.

Tài liệu cũng mô tả xử lý tương thích cho Application trong namespace control plane; không dùng `sourceNamespaces` như ranh giới duy nhất để tự phục vụ từ chính namespace quản trị. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

### Đọc ba trục một cách độc lập

```text
sourceRepos        → nguồn nội dung ứng dụng
sourceNamespaces   → nơi chứa Application CR theo tính năng tương ứng
destinations       → nơi workload được phép triển khai
```

Tên có chữ source không có nghĩa hai field kiểm soát cùng một tài sản.

## 10. Lab: một project nhỏ cho một ConfigMap

Lab dùng namespace đích `appproject-lab` đã được chuẩn bị. Không thay project production hoặc policy default để thực hành.

Giả định:

- Argo CD nằm ở namespace `argocd`, cùng cluster với namespace lab.
- Repository lab có thể được đọc bởi Argo CD.
- Người thực hành được cấp quyền tạo project/Application lab qua quy trình phù hợp.
- Không có global project hoặc project-scoped cluster bổ sung phạm vi ngoài dự kiến cho project lab.
- Application không bật automated sync; những kiểm tra từ chối được thực hiện có kiểm soát.

### 10.1. Khai báo project có phạm vi hẹp

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: appproject-lab
  namespace: argocd
spec:
  description: Thực hành giới hạn Application vào một nguồn và một namespace
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: appproject-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

Thay repository bằng địa chỉ thật. Cấu hình này chỉ phục vụ bài thực hành ConfigMap; namespace đích được cấp trước để không cần tạo Namespace qua Application.

Đưa AppProject vào nguồn quản lý phù hợp rồi áp dụng theo quy trình lab. Đọc lại:

```bash
argocd proj get appproject-lab
kubectl get appproject appproject-lab -n argocd -o yaml
```

CLI cung cấp lệnh đọc thông tin project. [argocd proj get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_get/).

Đối chiếu repo URL, server, namespace và danh sách loại resource với nguồn vừa review. Chỉ nhìn tên project trong UI chưa đủ xác nhận chính sách.

### 10.2. Khai báo một nguồn hợp lệ

Trong path `labs/appproject-basics` của repository lab:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: appproject-demo
  namespace: appproject-lab
data:
  message: deployed-with-project-boundaries
```

Commit/push nguồn. Khai báo Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: appproject-demo
  namespace: argocd
spec:
  project: appproject-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/appproject-basics
  destination:
    server: https://kubernetes.default.svc
    namespace: appproject-lab
```

Thay URL nhất quán với project. Tạo Application theo quy trình đã cấp quyền, đọc desired/diff rồi đồng bộ:

```bash
argocd app get appproject-demo --refresh
argocd app diff appproject-demo
argocd app sync appproject-demo
kubectl get configmap appproject-demo -n appproject-lab -o yaml
```

Ghi kết quả operation và sự tồn tại của ConfigMap. Có resource thật đúng namespace là bằng chứng khác với việc Application CR đã được tạo thành công.

### 10.3. Kiểm tra nguồn nằm ngoài policy

Trên Application lab, chuẩn bị một thay đổi được review: đổi repoURL sang một URL lab khác không nằm trong sourceRepos. Chỉ đổi một yếu tố, giữ project và các field khác để dễ phân tích.

Không mở thêm nguồn vào project ngay khi thấy lỗi. Làm mới và đọc Application/conditions:

```bash
argocd app get appproject-demo --refresh
kubectl get application appproject-demo -n argocd -o yaml
```

Kỳ vọng cần xác minh là Argo CD không cho Application dùng nguồn ngoài phạm vi project. Lưu message thực tế; phân biệt nó với lỗi kết nối hay xác thực của repository.

Sau khi ghi nhận, phục hồi repoURL hợp lệ ở đúng nguồn sở hữu Application. Xác nhận lỗi chính sách đã được xử lý trước khi chuyển sang tình huống tiếp theo.

### 10.4. Kiểm tra namespace đích ngoài policy

Đổi riêng `spec.destination.namespace` của Application lab thành một namespace lab khác không được project cho phép. Không dùng namespace production hoặc control plane làm mục tiêu thử.

Làm mới, đọc condition/message rồi phục hồi cấu hình hợp lệ. Không cố sync để tạo resource ngoài phạm vi đã được cho phép trong bài.

ConfigMap nguồn vẫn khai báo namespace ban đầu. Chi tiết này nhắc rằng destination của Application và namespace trong manifest đều phải được review. Nếu muốn thực hành riêng kiểm tra namespace của manifest, tạo một kịch bản lab độc lập, đổi đúng field đó và giữ các yếu tố khác cố định.

### 10.5. Kiểm tra một loại resource ngoài allow-list

Phục hồi Application về source/destination hợp lệ. Trong nguồn lab, thêm một Service thử nghiệm hợp lệ về cấu trúc:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: appproject-denied-demo
  namespace: appproject-lab
spec:
  selector:
    app: appproject-demo
  ports:
    - port: 80
      targetPort: 8080
```

Project lab chỉ cho phép ConfigMap. Review manifest render và yêu cầu sync trong phạm vi lab để quan sát kiểm tra loại resource. Ghi resource result/message và xác minh Service thử nghiệm không được tạo qua operation bị chặn này.

Đây không phải bài kiểm chứng networking; selector không cần có workload phục vụ. Mục tiêu là phân biệt một Service hợp lệ về schema với một Service được project cho phép.

Loại Service thử khỏi nguồn, commit/push và phục hồi trạng thái bài về ConfigMap ban đầu. Không mở wildcard để làm kịch bản từ chối chuyển thành thành công.

### 10.6. Hồ sơ kết quả lab

| Tình huống | Bằng chứng cần ghi |
|---|---|
| Repo, destination và ConfigMap được phép | Project live, Application, operation và ConfigMap thật |
| Repo ngoài policy | Condition/message chỉ rõ vấn đề nguồn phù hợp |
| Destination ngoài policy | Condition/message và không có operation triển khai ngoài ý định |
| Service ngoài allow-list | Resource result và API xác nhận Service không được tạo |
| Khôi phục cấu hình hợp lệ | Nguồn đã phục hồi, Application được đối soát và ConfigMap đúng nội dung |

Nếu kết quả khác dự kiến, giữ log/message và kiểm tra version, policy hiệu lực, global project, project-scoped cluster hoặc nguồn đang ghi lại cấu hình. Không lặp operation bằng credential rộng hơn chỉ để bỏ qua nguyên nhân.

Kết thúc thực hành, chỉ thu hồi những object lab do bài tạo theo quy trình lifecycle tương ứng. Namespace đã được cấp trước không tự trở thành tài sản được phép xóa cùng một ConfigMap.

## 11. Tổ chức project theo đội, môi trường và nền tảng

Không có một sơ đồ project duy nhất cho mọi tổ chức. Có thể dùng các câu hỏi sau để chọn ranh giới:

| Câu hỏi thiết kế | Hệ quả thường cần cân nhắc |
|---|---|
| Hai nhóm có nguồn đáng tin cậy khác nhau? | Tách source policy và owner review |
| Staging và production có người thao tác khác nhau? | Tách project/role hoặc phạm vi chính sách tương ứng |
| Một nhóm quản lý cả tài nguyên cluster và app? | Làm rõ đường platform và đường sản phẩm |
| Nhiều app có cùng phạm vi quyền? | Dùng project chung để tránh lặp policy vô ích |
| Một app là ngoại lệ đáng kể? | Xác định policy riêng hoặc quy trình ngoại lệ có chủ đích |

Ví dụ một cách chia:

```text
platform-core       → CRD/operator và hạ tầng được platform quản lý
catalog-staging     → ứng dụng Catalog ở staging
catalog-production  → ứng dụng Catalog ở production
billing-staging     → ứng dụng Billing ở staging
billing-production  → ứng dụng Billing ở production
```

Tên chỉ là quy ước. Tính giới hạn nằm trong source, destination, resource policy và quyền hiệu lực thật.

### Project khác nhau vẫn có thể tranh cùng resource

Nếu hai project đều cho phép cùng destination và hai Application render cùng danh tính object, việc khác project không tự phân chia quyền sở hữu object đó.

Cần xác định một nguồn quản lý cho tài nguyên dùng chung và consumer của nó. AppProject giúp tổ chức phạm vi, còn resource tracking, thiết kế ownership và các kiểm tra xung đột giải quyết những vấn đề liên quan khác.

### Dùng hồ sơ trách nhiệm đơn giản

Với mỗi project, ghi tối thiểu đội chịu trách nhiệm, nguồn quản lý chính sách, phạm vi nguồn/đích, loại resource cần thiết và quy trình thay đổi phạm vi.

Hồ sơ này giúp người mới hiểu vì sao project bị giới hạn như vậy. Nó cũng giúp phân biệt một lỗi cấu hình với một yêu cầu mở quyền mới cần được review.

## 12. Thay đổi project là thay đổi quyền hiệu lực

Một chỉnh sửa `destinations` hoặc allow-list có thể tác động nhiều Application cùng lúc. Trước khi thu hẹp, kiểm kê các app đang dựa vào phạm vi sắp bỏ. Trước khi mở rộng, xác định chính xác nhu cầu và nguồn được hưởng quyền mới.

Trình tự có thể review:

1. Nêu Application hoặc nhóm app cần thay đổi hành vi nào.
2. Đọc project live và nguồn chính sách thật.
3. Kiểm kê source, destination và resource render liên quan.
4. Tạo thay đổi nhỏ, ghi tác động tới cả app hiện có.
5. Thử với phạm vi lab/staging phù hợp và đọc message thực tế.
6. Áp dụng qua nguồn, đối chiếu lại policy hiệu lực và kết quả operation.

### Đổi spec.project không phải di chuyển workload

Chuyển Application từ project A sang B là thay đổi chính sách áp dụng cho Application. Nó không tự chuyển Deployment sang namespace mới hoặc sao chép dữ liệu sang cluster khác.

Project mới cần cho phép những nguồn, đích và loại resource cần thiết. Khi có role, project-scoped repository/cluster hoặc automation liên quan, kiểm tra chúng theo project mới. Nếu muốn đổi cả nơi triển khai, lập kế hoạch migration resource/dữ liệu riêng.

### Thu hẹp không tự hoàn tác những gì đã triển khai

Policy mới có thể khiến bước đối soát/operation tiếp theo bị từ chối hoặc cần xử lý khác biệt. Không coi việc xóa một destination khỏi project là phương án dọn toàn bộ tài nguyên đã triển khai ở đó.

Thu hồi quyền và thu hồi tài sản là hai quyết định cần phối hợp nhưng phải được kiểm chứng riêng. Đọc tình trạng live và khả năng quản lý còn lại trước khi kết luận lifecycle đã hoàn tất.

## 13. Điều tra lỗi theo đúng lớp

| Quan sát | Câu hỏi điều tra đầu tiên |
|---|---|
| App tham chiếu project không tồn tại | spec.project có đúng tên, đúng bản cài và project đã được tạo chưa? |
| Repo không được phép | URL nguồn có khớp policy hiệu lực không? |
| Repo được phép nhưng fetch lỗi | Credential, certificate, URL và revision có hợp lệ không? |
| Destination không được phép | Cluster/namespace có đúng phạm vi, có cấu hình project-scoped/global liên quan không? |
| Resource kind bị chặn | Manifest render sinh thêm loại nào, thuộc trách nhiệm của ai? |
| Sync bị từ chối cho người dùng | Kiểm tra Argo CD RBAC và tổng quyền hiệu lực |
| Controller nhận Forbidden từ API | Kiểm tra identity và quyền Kubernetes thực hiện operation |
| Namespace đích chưa có | Quy trình cấp namespace hoặc cơ chế tạo namespace đã được chuẩn bị chưa? |
| Sửa project rồi quay về cũ | Nguồn GitOps/Helm/operator nào đang sở hữu chính sách? |
| App ở namespace khác không được xử lý | Kiểm tra tính năng Application ở namespace khác và sourceNamespaces |

Bắt đầu từ message cụ thể của Application/operation. Không chuyển mọi lỗi thành “project thiếu quyền” rồi mở toàn bộ source, destination và resource kind.

Khi cần đọc cấu hình, dùng những lệnh có mục tiêu:

```bash
argocd proj get catalog-staging
argocd app get catalog-api-staging --refresh --show-operation
kubectl get appproject catalog-staging -n argocd -o yaml
kubectl get application catalog-api-staging -n argocd -o yaml
```

Đối chiếu cùng instance, đúng cluster control plane và đúng thời điểm. Một file Git chưa được áp dụng không phản ánh chắc chắn chính sách controller đang dùng.

## 14. Kết quả cần đạt

Bạn cần giải thích được Application thuộc project nào, project đó cho phép nguồn/đích/loại tài nguyên nào và ai được yêu cầu những thao tác liên quan qua Argo CD.

Một AppProject rõ ràng nối thỏa thuận tổ chức với giới hạn có thể quan sát trong hệ thống. Khi được quản lý bằng nguồn khai báo, có owner và được kiểm chứng bằng cả trường hợp cho phép lẫn từ chối, nó giúp nhiều đội dùng chung Argo CD mà vẫn giữ phạm vi triển khai dễ hiểu và dễ review.