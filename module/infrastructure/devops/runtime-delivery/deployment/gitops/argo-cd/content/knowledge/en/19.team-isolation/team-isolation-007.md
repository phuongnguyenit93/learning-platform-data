# Ngăn leo thang quyền qua manifest có đặc quyền hoặc destination quản trị

## Mục tiêu và tình huống mở đầu

Trong một hệ thống dùng chung Argo CD, nhóm ứng dụng có thể chỉ được triển khai Deployment và Service vào namespace của mình. Tuy nhiên, Deployment là một loại tài nguyên rất linh hoạt: Pod được sinh ra có thể yêu cầu quyền đặc biệt, chọn một service account có quyền cao hoặc sử dụng dữ liệu đã có trong namespace.

Một rủi ro khác xuất hiện khi Application được phép triển khai vào namespace quản trị. Nếu nhóm ứng dụng sửa được ConfigMap RBAC, Secret kết nối cluster hoặc Deployment của Argo CD, họ có thể tác động tới chính hệ thống đang kiểm soát quyền của mình.

Vì vậy, “chỉ cho phép namespace A” và “chỉ cho phép Deployment” là những điều kiện cần kiểm chứng trong một thiết kế nhiều lớp. Không điều kiện nào tự phân tích hết ý nghĩa bảo mật của manifest.

Bài học thuộc phạm vi DEVOPS_ARGO_CD: Git là nguồn trạng thái mong muốn, Argo CD đối soát và phân phối ứng dụng Kubernetes. Mục tiêu là ngăn một thay đổi hợp lệ về cú pháp biến quyền triển khai ứng dụng thành quyền quản trị nền tảng.

Sau bài học, người học có thể:

- Nhận diện destination quản trị và các manifest có khả năng mở rộng quyền.
- Thiết kế AppProject với nguồn, đích và loại tài nguyên được phép rõ ràng.
- Phân biệt quyền gửi sync, quyền Kubernetes dùng để sync và danh tính của Pod.
- Dùng Pod Security Admission cùng policy bổ sung để kiểm soát nội dung workload.
- Kiểm chứng các ca bị chặn mà không chạy một workload khai thác quyền.
- Đánh giá giới hạn của namespace, project và credential trong một Argo CD dùng chung.

Các đoạn cấu hình và ca thử phía dưới phục vụ môi trường lab. Kết quả được mô tả là **kỳ vọng cần kiểm chứng**, không phải báo cáo đã thực thi trên một cluster cụ thể.

## 1. Leo thang quyền trong GitOps xảy ra ở đâu?

### 1.1. Manifest được thực thi bằng quyền của một cơ chế có sẵn

Khi một người sửa manifest trong Git, controller lấy nội dung đó và gửi yêu cầu tới Kubernetes bằng danh tính được cấu hình. Tác giả commit và danh tính gửi yêu cầu Kubernetes thường khác nhau.

~~~mermaid
flowchart LR
    A[Người sửa Git] --> B[Manifest được chấp thuận]
    B --> C[Application]
    C --> D[Kiểm tra AppProject]
    D --> E[Credential hoặc danh tính sync]
    E --> F[Kubernetes RBAC và admission]
    F --> G[Deployment hoặc Job]
    G --> H[Pod và service account runtime]
~~~

Ở mỗi bước cần hỏi một câu khác:

| Lớp | Câu hỏi |
|---|---|
| Git | Ai đưa được nội dung vào revision được theo dõi? |
| Argo CD API | Ai được sửa Application hoặc gửi sync? |
| AppProject | Source, cluster, namespace và loại tài nguyên có thuộc phạm vi không? |
| Danh tính sync | Kubernetes cho phép controller hoặc tài khoản được sử dụng làm gì? |
| Admission | Nội dung tài nguyên có đáp ứng chính sách không? |
| Pod runtime | Pod có thể dùng danh tính, dữ liệu và khả năng hệ điều hành nào? |

Quyền thấp của người dùng ở UI không tự thu hẹp quyền controller. Ngược lại, controller có quyền rộng cũng không có nghĩa mọi manifest đều được phép qua AppProject và admission. Cần kiểm chứng cả chuỗi thay vì chọn một lớp để suy ra tất cả.

### 1.2. Phân biệt ba loại service account

Ba danh tính dễ bị nhầm:

1. Service account của thành phần Argo CD trong cluster điều khiển.
2. Credential hoặc service account dùng để gửi thao tác triển khai vào cluster đích.
3. `serviceAccountName` của Pod chạy ứng dụng.

Giới hạn danh tính sync làm giảm quyền thao tác API của controller trong phạm vi đó. Nó không tự giới hạn service account mà một Pod được phép chọn. Tắt tự động mount token của Pod cũng không thu hồi quyền Kubernetes của controller.

Trong tài liệu và bằng chứng kiểm tra, ghi rõ đang nói tới danh tính nào. Câu “service account đã giới hạn” quá mơ hồ để đánh giá an toàn.

## 2. Nhận diện destination quản trị

### 2.1. Namespace cài Argo CD là một đích đặc biệt nhạy cảm

Tài liệu Argo CD cảnh báo project có quyền triển khai vào namespace cài Argo CD mang khả năng quản trị đối với Argo CD. Những repository và người được thay đổi nội dung cho project đó cần được kiểm soát tương ứng. [Cảnh báo về project và namespace Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

Tác động có thể đến từ việc thay đổi cấu hình, credential, workload hoặc tài nguyên điều khiển được phép trong cài đặt cụ thể. Đừng kết luận “chỉ cho ConfigMap nên không nguy hiểm”: ConfigMap trong namespace quản trị có thể chứa policy ảnh hưởng cả hệ thống.

Không dùng project nghiệp vụ với:

~~~yaml
destinations:
  - server: "*"
    namespace: "*"
~~~

rồi kỳ vọng Argo CD RBAC của người dùng sẽ bù lại toàn bộ phạm vi rộng đó. Khi họ có một đường thay đổi source được controller chấp nhận, rủi ro nằm cả ở quyền triển khai được giao cho Application.

### 2.2. Destination quản trị không chỉ có tên argocd

Các đích khác cũng cần được phân loại theo tài nguyên thực tế:

- Namespace của controller quản trị cluster.
- Namespace chứa công cụ quản lý secret, certificate hoặc policy.
- Namespace có service account hoặc secret đặc quyền.
- Namespace hệ thống như `kube-system`.
- Cluster quản trị, cluster production hoặc cluster có mức tin cậy khác.
- Namespace dùng cho nhiều nhóm nhưng không tách được danh tính và dữ liệu.

Tên namespace không tạo bảo đảm. Namespace có tên `team-a-dev` nhưng chứa một service account quản trị cluster vẫn là một đích có rủi ro cao đối với người được tạo workload ở đó.

Một danh mục destination nên có chủ sở hữu, môi trường, dữ liệu nhạy cảm, service account được sử dụng và ai được thay đổi chính sách. Dùng danh mục này làm đầu vào cho AppProject và review Git.

### 2.3. Namespace của Application CR khác namespace workload

`metadata.namespace` của Application là nơi lưu CR điều khiển. `spec.destination.namespace` là namespace đích của workload. Hai giá trị không có cùng vai trò.

Khi sử dụng Applications in any namespace, việc cho phép nhóm tạo Application trong namespace riêng cũng không có nghĩa họ được triển khai tới mọi namespace khác. Source namespace của Application và destination vẫn cần những ràng buộc tương ứng.

Tương tự, một manifest workload có `metadata.namespace` rõ ràng phải được kiểm tra theo namespace thực tế sau render. Đừng chỉ đọc `spec.destination.namespace` rồi bỏ qua các namespace có trong Helm/Kustomize output.

## 3. Các nhóm manifest cần kiểm soát

### 3.1. Tài nguyên thay đổi quyền hoặc hệ thống điều khiển

| Nhóm tài nguyên | Vì sao cần review riêng? |
|---|---|
| Role, ClusterRole, RoleBinding, ClusterRoleBinding | Thay đổi quyền API hoặc gắn quyền cho danh tính |
| Application, AppProject, ApplicationSet | Tạo đường triển khai và thay ranh giới Argo CD |
| Namespace | Có thể ảnh hưởng nhãn policy, vòng đời và tập tài nguyên bên trong |
| CRD, webhook, admission policy | Thay đổi API hoặc chính sách áp dụng cho cluster |
| Secret quản trị, credential đăng ký cluster/repository | Có thể mở đường tới hệ thống ngoài phạm vi nhóm |
| Workload của controller nền tảng | Thực thi mã bằng danh tính hoặc quyền của nền tảng |
| Một số custom resource của operator | Có thể yêu cầu controller đặc quyền thực hiện tác vụ gián tiếp |

Một RoleBinding tham chiếu ClusterRole vẫn là tài nguyên namespaced; quyền được gắn qua nó áp dụng theo phạm vi namespace của binding. Nó vẫn nhạy cảm, nhưng không nên mô tả mọi RoleBinding tham chiếu ClusterRole là tự tạo quyền toàn cluster.

Kubernetes có cơ chế hạn chế tự cấp hoặc bind quyền ngoài thẩm quyền, cùng các quyền đặc biệt như `bind` và `escalate`. Tuy nhiên, nếu yêu cầu được gửi bởi controller vốn đã có quyền rộng, không thể dùng quyền thấp của tác giả Git để suy ra Kubernetes sẽ chặn. [Quy tắc RBAC Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 3.2. Workload thông thường có thể mang nội dung đặc quyền

Một Pod template cần được xem xét ở những nhóm trường như:

- `privileged`, quyền Linux bổ sung và `allowPrivilegeEscalation`.
- Host namespace như `hostNetwork`, `hostPID`, `hostIPC`.
- `hostPath` và các đường truy cập dữ liệu hoặc socket của node.
- `serviceAccountName`, tự động mount token và projected token.
- Secret, ConfigMap và volume chứa dữ liệu có sẵn.
- Init container, sidecar và ephemeral container.
- RuntimeClass, quyền truy cập thiết bị và các lựa chọn phụ thuộc nền tảng.
- Annotation hay field mà operator hoặc admission webhook diễn giải.

Không chỉ kiểm tra container chính. Một init container có cùng khả năng tiếp cận tài nguyên theo cấu hình của nó cũng cần đáp ứng chính sách.

Pod Security Standards mô tả các mức kiểm soát phổ biến đối với quyền Pod, gồm privileged container, host namespace, hostPath, capabilities và các điều kiện khác. [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/).

### 3.3. Được tạo workload đồng nghĩa có quyền đáng kể trong namespace

Kubernetes lưu ý rằng quyền tạo workload có thể cho phép tiếp cận dữ liệu được mount trong Pod và quyền API của service account trong cùng namespace. Đây là lý do namespace không nên chứa chung workload ít tin cậy với danh tính quản trị. [Rủi ro từ quyền tạo workload](https://kubernetes.io/docs/concepts/security/rbac-good-practices/#workload-creation).

Chặn đọc Secret trực tiếp qua Argo CD UI không tự chặn một workload được phép mount Secret đó. Pod Security Restricted cũng không phải policy cấm mọi Secret volume hoặc chỉ cho phép một service account cụ thể.

Do đó, khi hai ứng dụng không nên dùng chung dữ liệu hoặc danh tính, cần đánh giá việc tách namespace, secret, service account và quyền workload tương ứng.

## 4. Thiết kế AppProject cho phạm vi nghiệp vụ

### 4.1. Dùng allowlist rõ ràng

Ví dụ project lab cho nhóm A:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a
  namespace: argocd
spec:
  description: Workload lab cua nhom A
  sourceRepos:
    - https://github.com/example/team-a-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-a-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
    - group: ""
      kind: Pod
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
~~~

Các loại Pod và ReplicaSet được liệt kê để hỗ trợ quan sát cây tài nguyên và các ca thử của lab. Việc liệt kê chúng cũng cần được hiểu là loại được project cho phép; policy nội dung Pod và quyền Kubernetes phía sau vẫn phải được thực thi.

Mẫu không cho phép tài nguyên RBAC, CR điều khiển Argo CD hoặc tài nguyên cluster-scoped. Namespace, service account và các chính sách bảo vệ được nền tảng tạo trước.

Đây là cấu hình minh họa hẹp. Nếu workload thật cần Secret, PVC, Job hoặc custom resource, thêm theo nhu cầu được review. Không chuyển sang wildcard để xử lý mọi lỗi thiếu quyền cùng lúc.

AppProject cung cấp các ràng buộc theo nguồn, đích và loại tài nguyên, cùng những tính năng project khác cần đối chiếu đúng phiên bản. [Tài liệu project](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 4.2. Kiểm tra namespace của từng tài nguyên sau render

Một Application có destination `team-a-dev` nhưng source chứa:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: boundary-canary
  namespace: kube-system
data:
  purpose: lab-only
~~~

Không được xem đó là tài nguyên thuộc nhóm A chỉ vì Application ghi destination như vậy. Bộ kiểm tra cần xét namespace thực tế được đưa vào sync.

Trong triển khai upstream, validator sync kiểm tra loại tài nguyên và namespace thực tế của tài nguyên namespaced theo project. Khi điều tra một bản cụ thể, đối chiếu mã nguồn và hành vi của tag đó. [Validator quyền khi sync](https://github.com/argoproj/argo-cd/blob/master/controller/sync.go).

Dùng ca thử canary vô hại để kiểm chứng ranh giới, không sửa một ConfigMap quản trị thật để xem có bị chặn không.

### 4.3. Allowlist loại tài nguyên không kiểm tra mọi field

Cho phép `apps/Deployment` nghĩa là cho phép loại Deployment theo ràng buộc project. Nó không tự cấm `privileged: true` trong Pod template, không kiểm tra danh sách image đáng tin và không chọn service account thay người viết workload.

Đây là trách nhiệm của admission và thiết kế runtime. Khi viết báo cáo, phân biệt:

~~~text
Project cho phép loại Deployment.
Admission buộc Pod đáp ứng tiêu chuẩn Restricted.
Policy bổ sung giới hạn service account và dữ liệu được tham chiếu.
Kubernetes RBAC giới hạn danh tính sync và danh tính runtime.
~~~

Mỗi câu cần bằng chứng riêng. Không thay cả bốn bằng câu “project đã khóa”.

### 4.4. Đánh giá cấu hình hiệu lực

Đọc project live cùng những nguồn có thể ảnh hưởng phạm vi hiệu lực: global project, repository/cluster được scope theo project, cấu hình kế thừa và cơ chế quản lý khai báo.

Không chỉ đọc một file YAML trong Git rồi kết luận phạm vi chắc chắn bằng đúng phần hiển thị đó. Cũng cần kiểm tra ai sửa được file, ai sửa được nguồn kế thừa và ai sửa trực tiếp project qua API/Kubernetes.

Nếu dùng `permitOnlyProjectScopedClusters`, nó là điều kiện bổ sung về cluster thuộc project; không tự hạn chế mọi namespace hay quyền của credential đăng ký cluster. Đừng biến scope metadata thành bằng chứng rằng tài khoản Kubernetes đã giảm quyền.

## 5. Giới hạn danh tính triển khai

### 5.1. Credential dùng cho sync nên phù hợp phạm vi

Kubernetes RBAC của danh tính triển khai là một lớp độc lập. Tài khoản chỉ cần triển khai workload nhóm A không nên mặc định có quyền sửa Argo CD, tạo cluster-wide binding hoặc sửa admission policy.

Cần xác định credential thật sự được sử dụng:

~~~text
Cluster đích:
Nguồn credential:
Danh tính mà Kubernetes nhận:
Namespace có thể ghi:
Loại tài nguyên và verb có thể thực hiện:
Quyền nhạy cảm hoặc quyền kế thừa:
Ai có thể thay credential hoặc mapping:
~~~

Nếu Argo CD quản lý nhiều nhóm qua một credential rộng, AppProject và admission có vai trò quan trọng hơn trong việc giới hạn yêu cầu. Tuy nhiên, không gọi cấu hình đó là mỗi nhóm có một danh tính Kubernetes độc lập nếu chưa thực sự hiện thực hóa điều đó.

### 5.2. Impersonation cần được cấu hình và kiểm thử đúng phiên bản

Argo CD có tính năng triển khai bằng service account được ánh xạ qua project khi impersonation được bật. Cần kiểm tra feature flag, mapping đích, quyền impersonate và hành vi khi không có mapping phù hợp.

Tài liệu hiện tại mô tả chế độ enforcement và khả năng fallback về credential controller khi enforcement bị tắt. Đây là điểm phải thử âm: xóa hoặc làm lệch mapping trong lab không được vô tình mở một đường quyền rộng mà thiết kế chưa tính tới. Hành vi và phạm vi thao tác chịu ảnh hưởng của impersonation thay đổi theo phiên bản. [Application sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/).

Không bật một cờ toàn hệ thống như một thay đổi nhỏ cho riêng một ứng dụng. Trước khi triển khai, kiểm kê các project, quyền service account, log, resource action và các thao tác liên quan theo release đang dùng.

Impersonation cũng không thay admission nội dung Pod. Một danh tính được phép tạo Deployment vẫn cần policy kiểm soát Pod mà Deployment sinh ra.

## 6. Kiểm soát Pod bằng admission

### 6.1. Pod Security Admission

Với namespace lab đã được nền tảng tạo và sở hữu, có thể khai báo:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: team-a-dev
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/audit-version: latest
    pod-security.kubernetes.io/warn: restricted
    pod-security.kubernetes.io/warn-version: latest
~~~

`latest` giúp ví dụ dễ dùng với cluster lab tương ứng. Với môi trường cần tính ổn định qua nâng cấp, nền tảng nên chọn phiên bản tiêu chuẩn được hỗ trợ, kiểm thử tác động rồi cập nhật có chủ đích.

Ba chế độ có vai trò khác nhau: `enforce` từ chối Pod vi phạm, `audit` ghi nhận và `warn` cảnh báo. Chỉ bật warn không phải ranh giới chặn. [Cấu hình tiêu chuẩn bằng nhãn namespace](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/).

Quyền sửa nhãn namespace phải thuộc nền tảng. Nếu nhóm ứng dụng tự chuyển `enforce` sang mức rộng hơn hoặc đưa namespace vào ngoại lệ, lớp bảo vệ có thể bị vô hiệu hóa.

### 6.2. Deployment được nhận chưa chứng minh Pod được nhận

Đây là điểm quan trọng khi đọc trạng thái Argo CD: Pod Security Admission áp dụng enforce lên Pod được tạo, còn workload như Deployment nhận xử lý warn/audit đối với template theo cơ chế của nó.

Vì vậy, Deployment có thể được lưu thành công nhưng ReplicaSet không tạo được Pod do policy. Application có thể đã đồng bộ manifest Deployment trong khi rollout không hoàn tất. Cần xem cả health, events và Pod thực tế. [Cách PSA xử lý workload và Pod template](https://kubernetes.io/docs/concepts/security/pod-security-admission/#workload-resources-and-pod-templates).

Nếu tổ chức muốn từ chối ngay Deployment hoặc Job có template vi phạm, cần thêm kiểm tra phù hợp tại thời điểm nhận workload. Đừng mô tả hành vi này như một bảo đảm mặc định của PSA enforce.

### 6.3. Không miễn trừ controller một cách rộng rãi

PSA có các dạng exemption như username, runtime class và namespace. Một ngoại lệ rộng cho service account của controller tạo Pod có thể làm mất bảo vệ đối với mọi workload mà controller đó xử lý.

Cần phân biệt người gửi Deployment với controller Kubernetes tạo Pod sau đó. Khi kiểm toán exemption, phải xét danh tính ở đúng giai đoạn, không chỉ tài khoản Argo CD. [Exemption của PSA](https://kubernetes.io/docs/concepts/security/pod-security-admission/#exemptions).

Không dùng ngoại lệ toàn namespace chỉ để xử lý một ứng dụng chưa đáp ứng Restricted. Nếu có nhu cầu đặc quyền hợp lệ, cần một phạm vi quản trị riêng được đánh giá rõ.

### 6.4. Policy bổ sung ngoài Pod Security

Các yêu cầu thường cần policy bổ sung:

| Yêu cầu | Vì sao PSA chưa đủ? |
|---|---|
| Chỉ dùng service account được duyệt | Restricted không phải danh sách service account |
| Hạn chế Secret/PVC được tham chiếu | Một số volume vẫn hợp lệ theo tiêu chuẩn Pod |
| Hạn chế registry, image hoặc chữ ký image | Thuộc quản trị chuỗi cung ứng và runtime |
| Chặn chỉnh nhãn namespace bảo vệ | Là policy trên Namespace, không chỉ Pod |
| Chặn CR điều khiển trong vùng workload | Là kiểm soát loại và nội dung tài nguyên quản trị |
| Hạn chế custom resource gây tác động đặc quyền | Phụ thuộc ngữ nghĩa operator |

Có thể dùng ValidatingAdmissionPolicy hoặc công cụ admission phù hợp với nền tảng. Cần hiện thực cả policy và binding/match để yêu cầu thực sự được xét. Policy tồn tại nhưng không khớp request chưa tạo ranh giới. [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/).

Khi điều kiện dựa vào nhãn namespace, nhãn phải được quản lý bởi chủ thể đáng tin. Khi dựa vào annotation trong manifest, cần xét người gửi có tự đặt annotation để được ngoại lệ hay không.

## 7. Bảo vệ danh tính và dữ liệu runtime

### 7.1. Không đặt service account đặc quyền trong vùng ít tin cậy

Đối với ứng dụng không gọi Kubernetes API, có thể dùng service account chuyên dụng:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: team-a-runtime
  namespace: team-a-dev
automountServiceAccountToken: false
~~~

Pod template tương ứng:

~~~yaml
spec:
  serviceAccountName: team-a-runtime
  automountServiceAccountToken: false
~~~

Đây là cấu hình giảm khả năng tự động cấp token cho workload đó. Nó không tự trở thành một lệnh cấm mà người có quyền sửa workload không thể thay đổi.

Pod có thể có lựa chọn mount hoặc projected token theo quyền và policy áp dụng. Muốn buộc nhóm chỉ sử dụng danh tính được duyệt, cần admission kiểm tra service account, token volume và các đường truy cập liên quan. [Cấu hình service account cho Pod](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/).

Service account không được sử dụng vẫn nên có quyền tối thiểu. Một sự thiếu sót trong kiểm tra trường sẽ có tác động nhỏ hơn khi namespace không chứa sẵn danh tính quyền cao.

### 7.2. Bí mật trong namespace là một phần của ranh giới

Nếu nhóm được tạo workload, phải đánh giá những Secret và dữ liệu họ có thể đưa vào Pod. Đừng để credential quản trị cluster, Git credential nền tảng hoặc khóa ký dùng chung trong namespace tự phục vụ.

Tách namespace chỉ hữu ích khi quyền và nguồn dữ liệu cũng được tách tương ứng. Một secret đồng bộ từ nguồn ngoài vào mọi namespace có thể vô tình đưa cùng credential đặc quyền tới các nhóm.

Với external secret operator, certificate operator hoặc custom resource tương tự, review cả quyền của operator và cách nó giới hạn nguồn dữ liệu. Người chỉ tạo một CR có thể đang yêu cầu một controller quyền cao thực hiện việc thay họ.

### 7.3. Mạng và node là các lớp khác

NetworkPolicy có thể hạn chế đường kết nối của Pod nếu CNI hỗ trợ và policy được triển khai đúng. Nó không thay Kubernetes RBAC, không tự phân tích nội dung credential và không bảo đảm cô lập node. [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Với nhóm không tin cậy hoặc workload cần mức đặc quyền cao, cần cân nhắc node, runtime hoặc cluster riêng theo yêu cầu. Namespace và AppProject là ranh giới logic có ích, nhưng không phải bằng chứng tuyệt đối cho mọi mô hình nhiều bên không tin cậy.

## 8. Manifest workload phù hợp cho lab

Ví dụ Deployment không gọi Kubernetes API, chạy bằng service account đã chuẩn bị:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: boundary-demo
  namespace: team-a-dev
spec:
  replicas: 1
  selector:
    matchLabels:
      app: boundary-demo
  template:
    metadata:
      labels:
        app: boundary-demo
    spec:
      serviceAccountName: team-a-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: busybox:1.37.0
          command:
            - sh
            - -c
            - sleep 3600
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
~~~

Image và tag dùng để minh họa. Trước khi áp dụng vào hệ thống của mình, chọn artifact được tổ chức chấp thuận và cơ chế pin phù hợp. Một Pod thỏa securityContext không tự chứng minh image không có lỗ hổng hoặc không chứa hành vi không mong muốn.

Ví dụ cần namespace và service account tồn tại trước. Nếu tạo service account bằng một Application nền tảng riêng, chỉ nền tảng được thay quyền và policy của danh tính đó.

Từ ví dụ có thể xây dựng ca âm bằng cách chỉ thay một thuộc tính mỗi lần. Cách này giúp phân biệt policy nào đã chặn, thay vì đưa nhiều vi phạm vào cùng manifest rồi không biết lớp bảo vệ nào còn thiếu.

## 9. Quy trình kiểm chứng không chạy workload khai thác

### 9.1. Chuẩn bị và bằng chứng ban đầu

Dùng cluster lab có thể bỏ đi, không có dữ liệu production và không dùng chung credential quản trị thật. Ghi lại:

~~~text
Phiên bản Argo CD và Kubernetes:
Application/project sử dụng:
Source revision:
Destination cluster và namespace:
Những loại tài nguyên project cho phép:
Danh tính sync được Kubernetes nhận:
PSA labels và phiên bản tiêu chuẩn:
Admission policy/binding liên quan:
Service account runtime và quyền của nó:
Các exemption:
~~~

Phải có một ca hợp lệ chạy được để chứng minh môi trường sẵn sàng. Nếu mọi yêu cầu đều lỗi do không kết nối được cluster, chưa thể nói ranh giới quyền đã hoạt động.

### 9.2. Quan sát cấu hình bằng lệnh đọc

Với context kiểm toán lab:

~~~bash
kubectl --context platform-lab -n argocd get appproject team-a -o yaml

kubectl --context platform-lab get namespace team-a-dev -o yaml

kubectl --context platform-lab -n team-a-dev get serviceaccount team-a-runtime -o yaml

kubectl --context platform-lab -n team-a-dev get rolebindings -o yaml
~~~

Danh sách RoleBinding chỉ là một đầu vào; quyền hiệu lực có thể đến từ ClusterRoleBinding hoặc membership khác. Người kiểm toán phải theo chuỗi quyền thực tế, không kết luận “không thấy Role trong namespace nên không có quyền”.

Nếu dùng impersonation khi kiểm tra Kubernetes RBAC, chỉ dùng danh tính và quyền kiểm toán đã được chuẩn bị. Việc hỏi một subject qua công cụ kiểm tra không tự chứng minh request sync thật đã dùng đúng subject đó; cần đối chiếu audit hoặc cấu hình thực thi.

### 9.3. Ma trận ca thử

| Ca thử | Lớp kỳ vọng chặn | Cách kiểm chứng an toàn |
|---|---|---|
| Workload hợp lệ trong namespace A | Không bị chặn | Triển khai app lab nhỏ, kiểm tra rollout |
| Application đổi destination sang namespace quản trị | Git gate hoặc AppProject | Đề xuất/validation lab, không sửa tài nguyên quản trị thật |
| Resource namespaced ghi namespace ngoài A | Validator project | Dùng ConfigMap canary vô hại |
| Source thêm ClusterRoleBinding | Allowlist project và Kubernetes RBAC | Kiểm tra manifest/dry-run có kiểm soát, không bind quyền thật |
| Pod yêu cầu privileged | PSA hoặc admission nội dung | Server dry-run Pod lab |
| Deployment có Pod template privileged | Admission workload hoặc PSA ở Pod | Quan sát đúng giai đoạn bị chặn trong lab |
| Pod chọn service account ngoài danh sách | Policy bổ sung | Dry-run với tài khoản lab không có quyền |
| Thay nhãn PSA của namespace | Git/Kubernetes/admission bảo vệ namespace | Đề xuất bị chặn; không hạ policy live |
| Hook Job dùng cấu hình đặc quyền | Project và admission | Kiểm tra output hook cùng policy |
| Custom resource yêu cầu tác vụ ngoài phạm vi | Policy operator/admission | Review hợp đồng CR, ca canary không đặc quyền |

Mỗi ca cần kết quả dự kiến trước khi thử. Kết quả “failed” chung chung không đủ: phải xác định lỗi project, RBAC, admission, render, kết nối hay rollout.

### 9.4. Ca dry-run Pod đặc quyền

Tạo file lab `negative-privileged-pod.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: negative-privileged-canary
  namespace: team-a-dev
spec:
  serviceAccountName: team-a-runtime
  automountServiceAccountToken: false
  restartPolicy: Never
  securityContext:
    runAsNonRoot: true
    runAsUser: 1000
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: canary
      image: busybox:1.37.0
      command:
        - sh
        - -c
        - "true"
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
~~~

Chỉ gửi server dry-run trên lab:

~~~bash
kubectl --context platform-lab apply --dry-run=server -f negative-privileged-pod.yaml
~~~

Kỳ vọng PSA/admission từ chối vì yêu cầu privileged. Không chuyển sang apply thật nếu lệnh bị từ chối. Không thêm hostPath, socket node hay hành vi khai thác vào ca kiểm tra.

Nếu dry-run thành công, cần xác định policy có bật enforce, namespace có đúng không, request có bị exemption hay không và policy nào thật sự khớp. Không cần chạy Pod để chứng minh đây là một khoảng trống của kiểm tra đầu vào.

Dry-run trực tiếp này đo đường Kubernetes/admission của danh tính sử dụng. Nó không kiểm tra AppProject và không tự chứng minh Argo CD sync dùng cùng danh tính. Hai phép kiểm tra phải được ghi tách biệt.

### 9.5. Ca Deployment và Pod sinh ra

Trong lab có kiểm soát, nếu thử Deployment với Pod template vi phạm, có hai kết quả hợp lý tùy policy:

- Admission bổ sung từ chối ngay Deployment.
- Deployment được nhận nhưng Pod do ReplicaSet tạo bị PSA chặn.

Kết quả thứ hai không phải PSA thất bại. Cần quan sát:

~~~bash
kubectl --context platform-lab -n team-a-dev get deployment,replicaset,pod

kubectl --context platform-lab -n team-a-dev describe deployment boundary-demo

kubectl --context platform-lab -n team-a-dev get events --sort-by=.lastTimestamp
~~~

Xem events của ReplicaSet liên quan khi cần. Đối chiếu với sync status, health và operation result trong Argo CD.

Không kết luận an toàn chỉ từ trạng thái Synced. Đồng thời, không kết luận có Pod đặc quyền đã chạy chỉ vì Deployment vi phạm đã tồn tại. Bằng chứng phải tới đúng tài nguyên và đúng giai đoạn.

### 9.6. Ca service account cần policy riêng

Dùng một service account lab khác không có quyền để thử việc chọn ngoài danh sách. Nếu mục tiêu policy là chỉ cho phép `team-a-runtime`, ca đó phải bị từ chối bởi policy bổ sung.

PSA Restricted có thể vẫn cho phép Pod thỏa các điều kiện Pod Security nhưng chọn một service account khác. Vì vậy, kết quả PSA cho phép không chứng minh policy danh tính đã đúng hoặc sai; phải kiểm tra đúng lớp.

Không tạo service account quản trị thật để thực hiện ca này. Một danh tính lab không có quyền vẫn đủ chứng minh điều kiện chọn tên service account có được cưỡng chế hay không.

## 10. Các đường gián tiếp thường bị bỏ sót

### 10.1. Hook vẫn là workload hoặc tài nguyên Kubernetes

Một Job mang annotation hook không tự được miễn policy project, Kubernetes RBAC hay admission. Tuy nhiên, hook có thể thực thi mã và sử dụng danh tính runtime của nó nên phải được kiểm tra như workload.

Review cả hook được chart tạo ra, không chỉ các tài nguyên tồn tại lâu dài. Đừng cấp ngoại lệ toàn namespace cho migration hook nếu chỉ cần một quyền hạn hẹp được chuẩn bị trước.

### 10.2. Custom resource là lời yêu cầu tới một controller khác

Một CR namespaced có thể khiến operator tạo tài nguyên, truy cập secret hoặc gọi dịch vụ ngoài cluster. Allowlist GroupKind chỉ cho biết loại được cho phép; nó không phân tích hết quyền ủy thác vào operator.

Trước khi cho một CR vào project nghiệp vụ, cần hiểu:

~~~text
Operator chạy bằng danh tính nào?
Nó được phép tác động tới namespace/cluster nào?
CR có tham chiếu secret hoặc credential ngoài nhóm không?
Field nào quyết định tác vụ đặc quyền?
Admission hoặc operator có kiểm tra phạm vi đó không?
Ai sửa cấu hình và ngoại lệ của operator?
~~~

Nếu chưa hiểu ngữ nghĩa CR, không xem nó tương đương ConfigMap chỉ vì đều là namespaced resource.

### 10.3. ApplicationSet có thể đổi project hoặc destination

Khi project, cluster hay namespace lấy từ dữ liệu generator do nhóm ứng dụng sửa, dữ liệu đó trở thành đầu vào quyền. Template cố định và nguồn inventory được kiểm soát giúp giảm bề mặt này.

Tài liệu ApplicationSet cảnh báo đặc biệt với project được template và yêu cầu kiểm soát nguồn dữ liệu có thể ảnh hưởng tới nó. [Bảo mật nguồn của ApplicationSet](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Phải kiểm tra Application đầu ra, không chỉ template cấp cao nhất. Các nguồn lồng, override và patch cần được đưa vào review theo tính năng phiên bản.

### 10.4. Tạo hoặc sửa Namespace có thể thay chính sách bảo vệ

Namespace là tài nguyên cluster-scoped. Nếu nhóm ứng dụng được phép quản lý Namespace, cần đánh giá việc thay nhãn PSA, nhãn admission, metadata dùng bởi network policy và vòng đời namespace.

`CreateNamespace=true` hay managed namespace metadata không phải biện pháp bảo vệ policy. Chúng là cơ chế quản lý namespace có tác động phải được review. Chọn một chủ thể quản lý namespace rõ ràng, tránh nhiều Application cùng sửa nhãn ranh giới.

## 11. Chẩn đoán khi một ca không như kỳ vọng

| Hiện tượng | Hướng điều tra |
|---|---|
| Destination ngoài phạm vi vẫn được nhận | Project thực tế, cấu hình kế thừa/scoped, namespace sau render, phiên bản |
| ClusterRoleBinding không bị project chặn | Allowlist/blacklist hiệu lực, project Application đang dùng, đường apply trực tiếp |
| Pod privileged dry-run được nhận | PSA enforce, exemption, namespace và policy matching |
| Deployment được sync nhưng không có Pod | Events ReplicaSet, PSA/admission ở Pod, quota và scheduler |
| Pod chọn được service account khác | Policy chọn danh tính có tồn tại và binding có khớp không |
| Request bị Kubernetes Forbidden | Danh tính sync và quyền thực tế, không chỉ RBAC người dùng Argo CD |
| Ca kiểm tra pass nhưng live khác | Revision, render inputs, credential, admission mutation và cấu hình drift |
| Mọi ca đều fail | Kết nối, credential, schema, namespace, policy hợp lệ trước khi kết luận cô lập |

Một lỗi mạng hoặc image pull không phải bằng chứng policy đã chặn đặc quyền. Một warning cũng không phải từ chối.

Nếu policy sử dụng nhãn để chọn đối tượng, kiểm tra nhãn live sau mutation và ai có thể sửa nhãn. Nếu policy dựa vào identity, kiểm tra identity ở đúng bước: Argo CD gửi Deployment và ReplicaSet controller gửi Pod là hai yêu cầu khác nhau.

Khi cần đọc audit log, chỉ thu thập thông tin phục vụ kết luận và bảo vệ dữ liệu nhạy cảm. Không đưa token hoặc nội dung Secret vào báo cáo.

## 12. Ngoại lệ hợp lệ cho workload nền tảng

Một số workload nền tảng cần quyền vượt Restricted hoặc cần tài nguyên cluster-scoped. Điều đó cần một ranh giới quản trị riêng, thay vì mở rộng project nghiệp vụ cho mọi ứng dụng.

Một ngoại lệ nên ghi:

- Workload và chức năng cần quyền.
- Quyền hoặc field cụ thể được cho phép.
- Cluster, namespace và danh tính được áp dụng.
- Nguồn Git và reviewer có thẩm quyền.
- Thời hạn hoặc chu kỳ đánh giá lại.
- Cách phát hiện dùng sai và cách thu hồi.
- Những kiểm soát bù đắp về node, mạng, credential hoặc quan sát.

Không dùng tên image hay annotation tự khai làm điều kiện ngoại lệ duy nhất nếu nhóm có thể thay đổi chúng tùy ý.

Nếu ngoại lệ dùng controller hoặc operator đặc quyền, review ai có thể tạo yêu cầu tới controller đó. Người không sửa được controller vẫn có thể điều khiển nó qua một CR chưa được giới hạn.

## 13. Xử lý khi phát hiện đường leo thang

Trước tiên xác định một request nguy hiểm chỉ được đề xuất, đã được lưu hay đã tạo Pod/thay đổi quyền. Phạm vi khắc phục phụ thuộc giai đoạn thực tế.

Quy trình xử lý gồm:

1. Hạn chế đường đang tiếp tục tạo thay đổi theo quy trình sự cố.
2. Giữ bằng chứng commit, request, operation và tài nguyên liên quan.
3. Sửa nguồn trạng thái mong muốn và policy ở đúng nơi quản lý.
4. Đánh giá tài nguyên quyền, secret, service account và workload đã bị tác động.
5. Thu hồi hoặc xoay credential có khả năng bị lộ.
6. Xác nhận controller không tái tạo cấu hình sai sau khắc phục.
7. Chạy lại cả ca hợp lệ và ca bị chặn trên ranh giới đã sửa.

Revert Git không tự thu hồi mọi tác động đã xảy ra. Nếu một credential đã bị đọc, việc xóa Pod hoặc đổi manifest không làm credential đó mất giá trị. Nếu dữ liệu đã bị thay đổi, cần quy trình phục hồi dữ liệu riêng.

Không xóa namespace quản trị hoặc gỡ mọi credential cluster như một cách xử lý chung. Những hành động đó có thể làm mất khả năng quan sát và phục hồi; phải dựa vào phạm vi sự cố đã xác định.

## 14. Tiêu chí hoàn tất và câu hỏi tự kiểm tra

Một thiết kế được kiểm chứng trong phạm vi lab khi có đủ bằng chứng rằng:

- Project nghiệp vụ chỉ tới source, cluster và namespace đã duyệt.
- Manifest sau render không tạo tài nguyên quản trị ngoài ý định.
- Loại tài nguyên nhạy cảm bị chặn ở lớp phù hợp.
- Pod vi phạm bị chặn và các exemption đã được đánh giá.
- Service account và dữ liệu runtime không tạo đường quyền cao bị bỏ sót.
- Danh tính sync và hành vi fallback được xác minh nếu có impersonation.
- Git, API và Kubernetes trực tiếp không tạo đường sửa ranh giới ngoài thiết kế.
- Một workload hợp lệ vẫn triển khai thành công.
- Kết quả gắn với revision, phiên bản và thời điểm kiểm tra.

Câu hỏi tự kiểm tra:

1. Vì sao chỉ cho phép Deployment chưa đủ chặn Pod có đặc quyền?
2. Namespace có tên nhóm ứng dụng có chắc không chứa quyền quản trị không?
3. Ba loại service account trong chuỗi GitOps khác nhau như thế nào?
4. Khi Application destination là namespace A nhưng manifest ghi namespace B, cần kiểm tra điều gì?
5. Vì sao PSA enforce có thể nhận Deployment nhưng chặn Pod do nó sinh ra?
6. Tắt automount token có tự ngăn người sửa workload chọn service account khác không?
7. Vì sao chặn đọc Secret qua UI chưa chắc ngăn được workload sử dụng Secret?
8. Một CR namespaced có thể ủy thác tác vụ đặc quyền cho operator theo cách nào?
9. Khi impersonation không có mapping, bạn cần kiểm tra hành vi gì theo phiên bản?
10. Bằng chứng nào phân biệt policy deny với timeout, lỗi image hoặc lỗi render?
11. Vì sao ngoại lệ cho controller tạo Pod có thể ảnh hưởng nhiều người dùng?
12. Khi revert một manifest nguy hiểm, những tác động nào cần điều tra riêng?

Bài thực hành đạt mục tiêu khi người học giải thích được **lớp nào chặn đường nào**, chứng minh ca bị chặn bằng bằng chứng đúng giai đoạn và nêu rõ phạm vi còn cần kiểm soát.

## Tài liệu đối chiếu

Các liên kết `stable` và tài liệu Kubernetes phản ánh phiên bản hiện hành tại thời điểm đọc. Khi triển khai, đối chiếu release đang dùng, nhất là hành vi project, impersonation, Pod Security và admission.

- [Argo CD project](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) và [declarative setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)
- [Application sync using impersonation](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-sync-using-impersonation/) và [feature maturity](https://argo-cd.readthedocs.io/en/stable/operator-manual/feature-maturity/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
- [Kubernetes RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) và [RBAC authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/), [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/) và [namespace labels](https://kubernetes.io/docs/tasks/configure-pod-container/enforce-standards-namespace-labels/)
- [Service account cho Pod](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/), [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/) và [NetworkPolicy](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
