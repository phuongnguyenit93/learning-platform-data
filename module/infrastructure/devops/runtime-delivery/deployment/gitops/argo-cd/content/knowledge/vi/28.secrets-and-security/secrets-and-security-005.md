# Bảo vệ Secret chứa thông tin repository, registry và cluster

Các Secret phục vụ Argo CD có thể mở đường vào repository riêng, registry hoặc Kubernetes cluster khác. Một token đọc Git có thể làm lộ mã nguồn và manifest; một credential ghi Git có thể thay đổi desired state; một credential cluster có thể cho phép thực hiện thao tác trên tài nguyên ở môi trường đích.

Vì vậy, bảo vệ các Secret này cần bao phủ cả dữ liệu đang lưu, quyền API, quyền sử dụng credential và vòng đời thu hồi. Việc giao diện không hiển thị password hoặc dữ liệu trong Secret được mã hóa base64 chưa đủ để kết luận hệ thống đã được bảo vệ.

Bài học phân loại các Secret theo thành phần sử dụng, sau đó xây dựng cách cấp quyền, quan sát và xoay credential mà không đưa giá trị bí mật vào báo cáo chẩn đoán.

## 1. Xác định credential đang phục vụ đường nào

Một hệ thống có thể dùng cùng một registry hoặc nhà cung cấp Git cho nhiều công việc nhưng cần những credential khác nhau.

| Nhóm | Thành phần sử dụng | Quyền cần đánh giá |
|---|---|---|
| Git/Helm repository | Argo CD đọc source | Đọc repository/chart cần thiết |
| Repository credential template | Argo CD chọn credential theo URL | Phạm vi các nguồn được hưởng template |
| OCI chart/artifact source | Argo CD lấy source từ registry | Đọc artifact tương ứng kiểu source |
| Registry cho Image Updater | Image Updater đọc tag và metadata | Đọc repository image cần theo dõi |
| Registry cho CI | Pipeline publish image | Ghi artifact theo phạm vi build |
| Registry cho workload | Kubelet kéo image | Đọc image khi khởi chạy container |
| Git write-back | Image Updater hoặc bot promotion | Ghi nhánh/file hoặc tạo PR được phép |
| Cluster connection | Argo CD truy cập API server đích | Các verb/resource/namespace thực tế được cấp |

Một password “dùng chung cho mọi thứ” làm khó việc giới hạn quyền và thu hồi. Nếu token của CI có quyền push nhưng updater chỉ cần đọc, dùng chung token khiến phạm vi hậu quả của một sự cố lớn hơn nhu cầu công việc.

Không đặt mọi Secret trong bảng trên vào namespace `argocd` theo thói quen. Nơi lưu phải phù hợp với consumer. Runtime imagePullSecret thường cần ở namespace workload; credential updater cần ở nơi controller có thể đọc theo cơ chế hỗ trợ của phiên bản.

## 2. Nhận diện Secret cấu hình Argo CD

Argo CD dùng label để nhận diện một số Secret cấu hình:

~~~text
argocd.argoproj.io/secret-type: repository
argocd.argoproj.io/secret-type: repo-creds
argocd.argoproj.io/secret-type: cluster
~~~

Các giá trị này chỉ ra loại cấu hình mà Argo CD xử lý, không phải mức bảo mật được Kubernetes tự áp dụng.

Một label tên `team` hoặc `environment` cũng không tự làm dữ liệu chỉ đọc được bởi đội hoặc môi trường đó. Kubernetes RBAC và các cơ chế kiểm soát khác mới quyết định ai có thể gọi API.

Không tự tạo `secret-type: registry` rồi kỳ vọng mọi thành phần sẽ dùng credential. Cách khai báo registry phụ thuộc đó là source Helm/OCI của Argo CD, credential Image Updater hay imagePullSecret của Pod.

### 2.1. Repository Secret

Ví dụ cấu trúc minh họa:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: team-a-config-repository
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://git.example.com/team-a/config.git
  project: team-a
  username: "<repository-reader>"
  password: "<read-token-from-approved-source>"
~~~

Đây là cấu trúc để đọc hiểu, không phải file chứa credential thật nên được commit nguyên vào Git. Giá trị trong ngoặc nhọn cần được cấp qua cơ chế quản lý bí mật phù hợp.

Các field khác có thể chứa SSH private key, client certificate hoặc credential của ứng dụng GitHub tùy phương thức kết nối. Xem [ví dụ repository Secret của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-repositories-yaml/).

Field `project` biểu diễn phạm vi sử dụng theo cơ chế Argo CD. Nó không biến Secret Kubernetes thành tài nguyên mà chỉ người của project đó đọc được qua API Kubernetes.

### 2.2. Credential template repo-creds

Template giúp tái sử dụng credential cho các repository có URL phù hợp:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: team-a-git-reader
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repo-creds
type: Opaque
stringData:
  type: git
  url: https://git.example.com/team-a/
  username: "<repository-reader>"
  password: "<read-token-from-approved-source>"
~~~

Dùng một prefix quá rộng có thể làm credential được chọn cho nhiều nguồn ngoài ý định. Prefix là một quy tắc lựa chọn, không phải một bản thay thế cho policy của nhà cung cấp Git hoặc AppProject.

[Tài liệu credential templates](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#credential-templates) mô tả việc chọn prefix phù hợp nhất và điều kiện repository không có credential riêng. Cần kiểm tra URL thực, dấu phân cách, template chồng lấn và credential riêng trên từng repository.

Ví dụ một repository có credential riêng cũ có thể không chuyển sang token template mới sau khi bạn xoay Secret template. Rotation phải xác định nguồn credential có hiệu lực.

### 2.3. Cluster Secret

Một cluster connection có thể chứa bearer token, client key/certificate hoặc cấu hình lấy credential động qua cơ chế cloud/exec phù hợp.

Cấu trúc minh họa:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: catalog-cluster-connection
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: catalog-cluster
  server: https://api.cluster.example.com
  namespaces: catalog
  clusterResources: "false"
  config: |
    {
      "bearerToken": "<cluster-token>",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<base64-encoded-trusted-ca>"
      }
    }
~~~

Các placeholder không phải token hoặc CA hợp lệ để áp vào cluster. Ví dụ chỉ giúp xác định các field cần được bảo vệ và kiểm tra.

Theo [cấu hình cluster trong Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters), `namespaces` và `clusterResources` điều khiển phạm vi Argo CD quản lý. Chúng không tự thu hẹp quyền của token ở API server đích.

Nếu token có quyền toàn cluster, một người lấy được token có thể gọi API trực tiếp ngoài phạm vi mà cấu hình Argo CD dự định sử dụng. Biên quyền thực phải được thiết lập bằng RBAC hoặc IAM ở hệ thống đích.

## 3. “Registry Secret” không phải một định dạng duy nhất

### 3.1. Source Helm/OCI do Argo CD đọc

Argo CD có thể dùng repository Secret cho chart hoặc artifact nguồn phù hợp. Kiểu nguồn, URL và field như `enableOCI` cần khớp phiên bản cùng cơ chế tích hợp.

Không chuyển tùy ý giữa URL Helm OCI và native OCI bằng cách thêm/bỏ scheme mà chưa đọc tài liệu của kiểu nguồn. Credential có thể đúng nhưng Application vẫn dùng sai cơ chế kết nối.

Cấp quyền đọc chart/artifact cần thiết; không mặc định dùng tài khoản registry có quyền quản trị hoặc xóa toàn bộ project.

### 3.2. Image Updater đọc registry

Image Updater có nguồn credential riêng, chẳng hạn reference tới Docker config Secret hoặc một field generic Secret. Nó không tự sử dụng mọi repository Secret của Argo CD theo cách bạn đoán.

[Tài liệu authentication của Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/basics/authentication/) mô tả các nguồn như Kubernetes Secret, biến môi trường và script cấp token. Đối chiếu đúng release và quyền đọc Secret.

Một credential cho updater đọc tag không cần có quyền publish của pipeline build. Nếu bot còn cần Git write-back, credential Git ghi nguồn là một đường quyền khác.

### 3.3. Kubelet kéo image

Kubernetes dùng imagePullSecrets hoặc cơ chế credential runtime phù hợp để lấy image cho Pod. Secret đó cần được khai báo đúng nơi workload sử dụng.

Ví dụ tham chiếu trong Pod template:

~~~yaml
spec:
  template:
    spec:
      imagePullSecrets:
        - name: catalog-runtime-registry
~~~

Fragment này không cấp cho Image Updater quyền đọc tag và cũng không cấp cho Argo CD quyền đọc chart. Nó phục vụ đường kéo image của workload.

Cùng dùng một định dạng Docker config không có nghĩa nên dùng chung một danh tính. Tách theo nhu cầu giúp thu hồi một consumer mà không làm mọi đường phân phối đồng thời mất quyền.

## 4. Những đường truy cập cần được bảo vệ

~~~mermaid
flowchart LR
    A[Nguồn cấp credential] --> B[Kubernetes Secret ở control plane]
    B --> C[Argo CD hoặc Image Updater]
    C --> D[Git và registry]
    C --> E[API cluster đích]
    F[Người và automation có quyền API] --> B
    G[Backup và audit] -.-> B
    H[Pod, exec và quyền quản trị] -.-> C
~~~

Đánh giá ít nhất các đường sau:

- Đọc Secret trực tiếp bằng Kubernetes API.
- Lấy dữ liệu qua list/watch.
- Chạy hoặc sửa workload có thể sử dụng Secret.
- Exec/debug vào container đang có credential.
- Sửa Secret hoặc cấu hình endpoint để ảnh hưởng kết nối.
- Đọc backup, export hoặc dữ liệu etcd.
- Đọc log/artifact chứa đầu ra chẩn đoán.
- Chiếm danh tính hoặc quyền ở provider đích.

Không tập trung hoàn toàn vào quyền `get secret` mà bỏ qua các đường sử dụng gián tiếp. Bảo vệ dữ liệu và bảo vệ quyền dùng credential là hai phần của cùng bài toán.

## 5. Kubernetes RBAC, Argo CD RBAC và AppProject có phạm vi khác nhau

| Lớp | Kiểm soát gì? | Không thay thế được gì? |
|---|---|---|
| Kubernetes RBAC control plane | Ai đọc/sửa Secret, Pod, Deployment trong cluster quản lý | Quyền thực ở Git hoặc cluster đích |
| Argo CD RBAC | Ai gọi các thao tác API/UI của Argo CD | Kubernetes API trực tiếp |
| AppProject | Nguồn, đích và loại tài nguyên được phép theo Argo CD | Thu hồi token tại provider |
| RBAC/IAM cluster đích | Credential có thể làm gì ở cluster đích | Bảo vệ bản sao token đang lưu |
| Quyền Git/registry | Credential đọc/ghi repository nào | Quyền đọc Kubernetes Secret chứa credential |

Một người bị giới hạn trong UI Argo CD vẫn có thể đọc Secret nếu họ có quyền Kubernetes tương ứng. Ngược lại, không đọc được token không có nghĩa họ không thể dùng quyền sync của Argo CD để thực hiện thay đổi được cho phép.

[Tài liệu Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/) cần được đọc cùng Kubernetes RBAC, thay vì coi một lớp là bao phủ tất cả.

### 5.1. List và watch không phải chỉ xem tên

Kubernetes `list` hoặc `watch` Secret có thể trả cả nội dung dữ liệu. Một dashboard chỉ hiển thị tên không biến quyền phía server thành metadata-only.

[Tài liệu thực hành Secret của Kubernetes](https://kubernetes.io/docs/concepts/security/secrets-good-practices/) nhấn mạnh hạn chế các verb này, cũng như quyền tạo Pod dùng Secret.

Vì vậy, không cấp `list secrets` cho mọi người chỉ để xem inventory. Có thể cung cấp một báo cáo metadata đã được một thành phần tin cậy tạo ra, với quyền và nơi lưu phù hợp.

### 5.2. Quyền tạo/sửa workload có thể dẫn tới đọc credential

Một người có thể tạo Pod trong namespace control plane hoặc sửa Deployment của consumer có thể tạo đường sử dụng Secret ngoài ý định, tùy các cơ chế admission và quyền hiện có.

Các quyền như `pods/exec`, ephemeral containers, sửa Pod template, ServiceAccount, RoleBinding và impersonation cũng cần được xem xét. Không chỉ tìm chuỗi `resources: ["secrets"]` trong Role để đánh giá toàn bộ khả năng truy cập.

[Hướng dẫn RBAC tốt của Kubernetes](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) giải thích các đường leo thang quyền và nguyên tắc cấp quyền tối thiểu.

### 5.3. Không cho ứng dụng thông thường triển khai vào namespace Argo CD

Một Application có thể tạo workload trong namespace control plane có thể chạm tới các danh tính và dữ liệu đặc quyền hơn ứng dụng thông thường.

Thiết kế AppProject cần giới hạn destination và loại tài nguyên phù hợp. Không dùng một project mặc định rộng cho mọi đội rồi chỉ dựa vào quy ước đặt tên Secret.

Với [project-scoped repositories và clusters](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-scoped-repositories-and-clusters), cần đánh giá cả registration và quyền tạo/sửa chúng. Phạm vi hiệu lực có thể bao gồm cấu hình project-scoped; không chỉ đọc một danh sách URL trong AppProject rồi kết luận đã thu hồi mọi đường sử dụng.

## 6. Ví dụ quyền đọc một Secret theo tên

Một consumer phụ trợ chỉ cần đọc một Secret đã biết có thể dùng Role hẹp:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-registry-reader
  namespace: argocd
rules:
  - apiGroups:
      - ""
    resources:
      - secrets
    resourceNames:
      - catalog-registry-reader
    verbs:
      - get
~~~

Role trên là ví dụ cho một consumer cụ thể, không phải thay thế Role của application controller, API server hoặc mọi thành phần Argo CD. Các controller cần list/watch để làm việc phải được thiết kế và kiểm chứng theo mô hình riêng.

RoleBinding phải gắn vào đúng ServiceAccount; tạo Role một mình không cấp quyền cho ai.

Điểm cần hiểu:

- Role áp dụng trong namespace đã khai báo.
- `resourceNames` giới hạn tên cho các request phù hợp.
- Không tự có một cơ chế “chỉ đọc Secret mang label team-a”.
- Kubernetes RBAC cộng các quyền đã cấp; một Role khác rộng hơn có thể vẫn cho phép truy cập.
- Không thể dùng resourceNames để giới hạn mọi kiểu request tạo tài nguyên.

[Tài liệu Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) nêu các giới hạn của resourceNames, bao gồm list/watch cần field selector phù hợp nếu dùng kiểu hạn chế đó.

### 6.1. Kiểm tra quyền bằng danh tính thực tế

Ví dụ trong môi trường có quyền impersonation:

~~~bash
CHECK_SA="catalog-registry-consumer"

kubectl auth can-i get secret/catalog-registry-reader \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$CHECK_SA"

kubectl auth can-i list secrets \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$CHECK_SA"

kubectl auth can-i get secret/catalog-cluster-connection \
  --namespace argocd \
  --as="system:serviceaccount:argocd:$CHECK_SA"
~~~

Kết quả mong muốn của ví dụ hẹp là cho phép request đầu và từ chối các request ngoài phạm vi. Nếu không đạt, xem toàn bộ quyền được bind cho danh tính thay vì chỉ xem Role vừa viết.

Lỗi do người kiểm tra không được impersonate khác với kết quả danh tính được kiểm tra không có quyền. Không nhầm hai trường hợp khi báo cáo.

## 7. Giới hạn quyền ở nguồn Git và registry

Secret trong cluster chỉ nên chứa một danh tính có quyền phù hợp.

### 7.1. Repository reader

Argo CD thường cần đọc source để render, không cần push vào cùng repository. Cân nhắc deploy key, ứng dụng Git hoặc token có scope repository theo khả năng provider.

Tài liệu [GitHub App credential của Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#github-app-credential) mô tả yêu cầu quyền đọc Contents cho đường đọc repository. Phạm vi installation và danh sách repository cũng cần được quản lý.

Private key của một GitHub App vẫn là bí mật quan trọng dù access token được tạo có thời hạn ngắn. Không gọi cả hệ thống là “không có long-lived secret” nếu khóa gốc vẫn đang được lưu.

### 7.2. Git write-back

Bot ghi desired state cần được tách khỏi reader khi yêu cầu quyền khác nhau. Hạn chế repo, branch và cơ chế review phù hợp.

Một token ghi vào nhánh triển khai có khả năng thay đổi ứng dụng mà không cần trực tiếp đọc cluster token. Đánh giá nó như quyền ảnh hưởng phân phối, không chỉ quyền “sửa một file text”.

Bảo vệ branch không tự ngăn token đọc dữ liệu riêng; quyền đọc và ghi đều cần được xem xét.

### 7.3. Registry reader

Cấp quyền đọc tag/manifest của các image cần theo dõi. Không dùng tài khoản admin registry hoặc credential CI push rộng nếu không cần.

Nếu một registry dùng chung token cho nhiều repository, ghi rõ phạm vi hậu quả và cách thay token cho toàn bộ consumer liên quan. Một label Kubernetes không thu hẹp quyền của token tại registry.

## 8. Giới hạn quyền credential cluster ở nơi cưỡng chế thực sự

Cluster Secret có thể là credential mạnh nhất trong control plane. Quyền của nó được quyết định tại API server hoặc cloud IAM đích.

Một thiết kế cần nêu rõ:

~~~text
Danh tính:
Namespace được phép:
API groups và resources:
Verbs:
Quyền cluster scoped:
Quyền quản lý RBAC/ServiceAccount:
Quyền đọc Secret:
Cách cấp và hết hạn:
Cách thu hồi:
~~~

Không mặc định mọi workload deployment cần cluster-admin. Đồng thời, đừng bỏ qua quyền gián tiếp: quyền tạo workload, mount Secret hoặc quản lý RBAC có thể tạo tác động rộng hơn một danh sách apply đơn giản.

Nếu ứng dụng thực sự cần tài nguyên cluster scoped, xác định quyền đó như một ngoại lệ cụ thể. Một checkbox trong UI không làm nhu cầu đó trở nên ít đặc quyền hơn.

### 8.1. Namespace trong registration không phải token sandbox

Cấu hình `namespaces: catalog` giúp Argo CD giới hạn hoạt động theo registration. Nếu token vẫn được cấp nhiều quyền ở namespace khác, token bị lấy ra vẫn có thể dùng quyền đó qua API trực tiếp.

Do đó cần kiểm tra hai hướng:

- Argo CD có được cấu hình đúng phạm vi không?
- Danh tính đích có thực sự bị từ chối khi truy cập ngoài phạm vi không?

### 8.2. Credential ngắn hạn cần consumer biết cấp lại

Một token ngắn hạn được chép vào `bearerToken` không tự có cơ chế refresh chỉ vì thời hạn ngắn hơn. Khi hết hạn, controller có thể mất kết nối nếu không có đường cấp lại được thiết kế.

Với cloud identity hoặc exec credential, kiểm tra hỗ trợ của Argo CD, công cụ trong image, danh tính gốc, trust policy và quyền đích.

Cơ chế sinh token tự động không loại bỏ nhu cầu bảo vệ ServiceAccount, IAM role hoặc quyền cấu hình trust. Nó chuyển một phần bài toán từ lưu token sang quản lý danh tính cấp token.

## 9. Bảo vệ Secret khi lưu và khi chuyển

### 9.1. Base64 và stringData

`data` chứa dữ liệu base64; `stringData` cho phép nhập dữ liệu dạng chuỗi. Cả hai đều biểu diễn giá trị nhạy cảm trong object khi đi qua API.

Đổi `stringData` sang `data` không phải mã hóa bảo mật. Một manifest Secret có base64 vẫn cần được xử lý như credential thật.

Không để token trong URL repository, annotation, tên Secret hoặc một ConfigMap chỉ để tránh nhìn thấy field password.

### 9.2. Mã hóa dữ liệu at rest

Kiểm tra cluster có cơ chế mã hóa Secrets trong storage phù hợp và cách quản lý khóa. Với managed Kubernetes, xác nhận phạm vi bảo vệ thực tế của dịch vụ; với self-managed, đối chiếu cấu hình API server.

[Tài liệu encryption at rest của Kubernetes](https://kubernetes.io/docs/tasks/administer-cluster/encrypt-data/) giải thích việc cấu hình provider và xử lý dữ liệu hiện có. Bật một cấu hình mới không nên được mặc định là mọi bản ghi hoặc backup cũ đã được chuyển đổi.

Mã hóa at rest không chặn người có quyền API đọc Secret. Nó bảo vệ một lớp lưu trữ; RBAC, danh tính và audit vẫn cần thiết.

### 9.3. TLS và trust

Giữ xác minh TLS cho Git HTTPS, registry và cluster API. Với CA nội bộ hoặc SSH known hosts, quản lý trust theo cơ chế hỗ trợ.

Không dùng bỏ qua certificate/host verification làm giải pháp lâu dài cho lỗi kết nối. Credential gửi tới endpoint không được xác thực đúng có thể bị lộ hoặc được dùng sai nơi.

CA công khai thường không phải bí mật như private key, nhưng tính toàn vẹn của trust configuration rất quan trọng. Người sửa trust hoặc server URL có thể ảnh hưởng endpoint mà consumer tin cậy.

## 10. Quản lý nguồn sinh Secret và quyền sửa Secret

Bảo vệ đọc chưa đủ. Quyền sửa một credential Secret có thể ảnh hưởng toàn bộ chuỗi phân phối.

Ví dụ người sửa cluster connection có thể thay:

- API endpoint.
- Credential.
- CA hoặc tùy chọn xác minh.
- Phạm vi project/namespace được đăng ký.

Người sửa repo-creds có thể thay URL prefix và danh tính dùng cho nhiều nguồn. Vì vậy, write access vào Secret phải được coi là quyền thay đổi kết nối đặc quyền.

### 10.1. Lưu desired configuration ở nơi có kiểm soát

Có thể dùng một hệ thống quản lý bí mật để tạo Secret trong cluster hoặc lưu ciphertext theo cơ chế được tổ chức chấp nhận. Không commit credential plaintext vào Git chỉ để thuận tiện khai báo.

Git có thể lưu metadata, policy và reference phù hợp. Nếu có ciphertext, quyền giải mã, lịch sử và khả năng khôi phục phải được quản lý riêng.

Đối với Secret bootstrap giúp Argo CD đọc chính repository của nó, cần một điểm khởi đầu có thể khôi phục. Tránh vòng phụ thuộc yêu cầu đã có credential trong repository để lấy credential đầu tiên từ repository đó.

### 10.2. Một nguồn sở hữu rõ ràng

Nếu Secret do operator hoặc hệ thống cấp phát quản lý, một sửa live thủ công có thể bị ghi đè. Nếu Argo CD quản lý Secret trực tiếp trong khi một operator cũng cập nhật cùng dữ liệu, có thể phát sinh cạnh tranh.

Ghi rõ:

~~~text
Secret:
Nguồn canonical:
Controller quản lý:
Ai được tạo/sửa:
Ai được đọc/sử dụng:
Quy trình rotation:
Quy trình recovery:
~~~

Không dùng `immutable: true` như một mặc định cho mọi credential. Nó có thể không phù hợp với rotation cập nhật cùng object. Xem vòng đời và cách consumer đổi sang Secret mới trước khi chọn cơ chế đó.

## 11. Kiểm tra cấu hình mà không in giá trị bí mật

Người được phép quản lý có thể cần inventory, nhưng báo cáo thường chỉ cần metadata.

Ví dụ:

~~~bash
kubectl -n argocd get secrets \
  -l 'argocd.argoproj.io/secret-type in (repository,repo-creds,cluster)' \
  -o custom-columns='NAME:.metadata.name,TYPE:.metadata.labels.argocd\.argoproj\.io/secret-type,CREATED:.metadata.creationTimestamp'
~~~

Lệnh không in `data` trong đầu ra được chọn. Tuy nhiên, tài khoản thực hiện list vẫn có quyền nhận nội dung Secret theo API; đây không phải cách cấp quyền metadata-only.

Secret registry của updater hoặc workload có thể không mang các label trên nên sẽ không xuất hiện. Inventory phải dựa vào consumer và nguồn quản lý, không chỉ một label selector.

### 11.1. Kiểm tra tên key không lộ value

Ví dụ với một Secret repository đã được phép đọc:

~~~bash
kubectl -n argocd get secret team-a-config-repository \
  -o go-template='{{range $key, $value := .data}}{{$key}}{{"\n"}}{{end}}'
~~~

Lệnh chỉ in tên key. Tên key vẫn có thể là thông tin nội bộ, nhưng thường đủ để phát hiện thiếu `url`, `username` hoặc field cần thiết mà không in token.

Đừng dùng lệnh giải mã base64 toàn bộ Secret để hỏi “nó có đúng cấu trúc không”. Chỉ truy cập value khi có lý do chẩn đoán cụ thể và dùng một quy trình phù hợp.

### 11.2. Báo cáo trạng thái thay cho credential

Báo cáo kết nối nên có:

~~~text
Secret reference:
consumer:
provider/endpoint:
credential source version hoặc change ID:
thời điểm kiểm tra mới:
thao tác đã thử:
kết quả:
lỗi đã loại bỏ giá trị nhạy cảm:
~~~

Không đưa token, private key hoặc Docker auth string vào ticket, chat, screenshot hay PR comment.

Argo CD có cơ chế che dữ liệu nhạy cảm ở các đường API/log của nó, nhưng không nên suy rằng mọi plugin, wrapper, proxy và script bên ngoài đều được che tương tự. Chính đầu ra chẩn đoán tùy biến cũng cần được kiểm tra.

## 12. Rotation gồm chuyển consumer và thu hồi credential cũ

Một quy trình tổng quát:

~~~mermaid
flowchart LR
    A[Inventory consumer] --> B[Cấp credential mới]
    B --> C[Kiểm tra quyền hẹp]
    C --> D[Cập nhật nguồn Secret]
    D --> E[Consumer đọc giá trị mới]
    E --> F[Chứng minh truy cập mới thành công]
    F --> G[Thu hồi credential cũ]
    G --> H[Theo dõi sau rotation]
~~~

Việc Secret có resourceVersion mới chỉ chứng minh object đã đổi. Nó chưa chứng minh mọi consumer đã dùng credential mới.

### 12.1. Repository và credential template

Kiểm tra repository có credential riêng hay đang dùng template nào. Sau khi đổi token, thực hiện một kiểm tra nguồn mới hoặc render revision chưa được cache theo cách được hỗ trợ, đồng thời đối chiếu audit của provider nếu có.

Một lần clone đã cache thành công từ trước không phải bằng chứng token mới còn đủ quyền.

Với SSH key hoặc GitHub App key, kiểm tra cả key được lưu và quyền tương ứng tại provider. Xóa key khỏi Secret không tự gỡ public key hoặc installation permission tại nguồn.

### 12.2. Registry credential

Kiểm tra cache credential của consumer. Registry configuration, per-image reference và environment variable có cơ chế cập nhật khác nhau.

[Tài liệu registry Image Updater](https://argocd-image-updater.readthedocs.io/en/stable/configuration/registries/#credentials-caching) mô tả credential caching và expiry. Cập nhật Secret có thể cần một lần đọc lại theo TTL hoặc một rollout phù hợp, tùy nguồn.

Thành công của updater không chứng minh kubelet đã được chuyển credential runtime. Nếu hai đường dùng các Secret khác nhau, có thể cần hai quy trình chuyển đổi riêng.

### 12.3. Cluster credential

Xác định trước loại xác thực: bearer token, client certificate hay cloud identity. Không dùng một lệnh rotation chung cho tất cả.

Cần thử truy cập API đích bằng danh tính mới trong phạm vi cho phép và xác nhận controller thực sự dùng cấu hình mới. Trạng thái connection được cache có thể chưa phản ánh lần xác thực mới.

Không thu hồi một ServiceAccount hoặc IAM role dùng chung cho nhiều consumer chỉ để thay credential của một registration mà chưa đọc inventory.

### 12.4. Thu hồi tại nơi cấp quyền

Xóa một Secret repository khỏi Argo CD không tự làm token Git hết hiệu lực. Xóa cluster registration không tự chứng minh bearer token đã bị thu hồi ở cluster đích.

Thao tác thu hồi cần thực hiện tại provider hoặc hệ thống quyền đích theo cơ chế của credential đó. Sau đó cập nhật hoặc loại bỏ các bản sao không còn cần thiết.

Nếu quy trình thất bại giữa chừng, ghi rõ trạng thái: Secret đang trỏ credential nào, credential cũ còn hiệu lực không và consumer nào đã chuyển. Không báo rotation hoàn tất chỉ vì đã tạo được token mới.

## 13. Audit cần ghi ai làm gì, không sao chép bí mật

Ba nguồn audit có thể bổ sung nhau:

| Nguồn | Bằng chứng |
|---|---|
| Kubernetes control plane | Danh tính đọc/sửa Secret, sửa workload hoặc RBAC |
| Argo CD | Người gọi thao tác repository/cluster/application |
| Git, registry, cluster đích hoặc cloud IAM | Credential được sử dụng và quyền thực thi ở nguồn/đích |

Kubernetes audit policy nên được thiết kế để không ghi request/response body chứa Secret vào kho log phổ biến.

Fragment minh họa:

~~~yaml
apiVersion: audit.k8s.io/v1
kind: Policy
rules:
  - level: Metadata
    namespaces:
      - argocd
    resources:
      - group: ""
        resources:
          - secrets
~~~

Đây là fragment định hướng trong một audit policy đầy đủ. Thứ tự rule quan trọng: một rule rộng hơn đứng trước có thể được áp dụng trước. Không thay toàn bộ audit policy của cluster bằng một ví dụ chỉ có một nhóm tài nguyên.

[Tài liệu Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) mô tả các mức audit và thứ tự chọn rule. Metadata giúp ghi nhận request mà không cần body Secret ở đường đó.

Cũng kiểm tra proxy, admission webhook, backup job và công cụ debug. Dữ liệu có thể bị log ở một lớp khác dù audit rule của Secret đã đúng.

### 13.1. Các tín hiệu đáng theo dõi

- Đọc nhiều Secret ngoài nhịp hoạt động bình thường.
- Một danh tính con người bắt đầu list/watch Secrets thường xuyên.
- Sửa URL, CA hoặc credential template ngoài change đã được chấp nhận.
- Tạo RoleBinding, Pod hoặc exec trong namespace control plane bất thường.
- Token repository/cluster được sử dụng từ nguồn không mong đợi.
- Authentication thất bại liên tục sau một thay đổi credential.

Đây là các gợi ý cho xây dựng quan sát theo môi trường, không phải danh sách đảm bảo phát hiện mọi sự cố. Cần baseline của các controller hợp lệ để tránh báo động do hoạt động bình thường.

## 14. Backup, export và khôi phục

Backup có thể chứa toàn bộ credential dù được gọi là “backup cấu hình Argo CD”.

Các yếu tố cần quản lý:

- Quyền tạo và tải backup.
- Mã hóa và nơi giữ khóa backup.
- Retention và các bản sao ngoài kho chính.
- Log của job backup.
- Export tạm trên workstation hoặc CI.
- Khả năng khôi phục credential từ nguồn cấp sau sự cố.

[Tài liệu disaster recovery của Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/disaster_recovery/) cung cấp cơ chế export/import. Đầu ra có thể chứa dữ liệu cấu hình nhạy cảm cần được xử lý như một bản sao có đặc quyền, không lưu vào repository thường hoặc ticket.

Không đặt khóa giải mã backup vào cùng một nơi mà cùng một nhóm quyền có thể tải cả hai nếu yêu cầu là phân tách quyền truy cập.

### 14.1. Restore có thể đưa credential cũ trở lại

Sau khi khôi phục từ bản backup trước một đợt rotation, Secret có thể chứa token đã bị thu hồi.

Runbook restore cần đối chiếu phiên bản nguồn credential và cấp lại theo quy trình, thay vì cố bật lại token cũ để khớp backup.

Nếu credential cũ chưa bị thu hồi, restore cũng có thể tạo thêm một consumer dùng danh tính cũ ngoài inventory. Vì vậy kiểm chứng fresh connection sau restore là một phần của khôi phục, không chỉ thấy Pod Running.

## 15. Xử lý khi credential bị lộ

Nếu đã xác định token hoặc private key xuất hiện ngoài phạm vi cho phép, xóa dòng trong Git hoặc log chưa đủ.

Một khung xử lý:

1. Xác định credential nào và quyền của nó ở nguồn/đích.
2. Khoanh vùng consumer và các thao tác đang chạy theo quy trình sự cố.
3. Thu hồi hoặc vô hiệu hóa credential bị lộ tại hệ thống cấp quyền.
4. Cấp credential mới với quyền phù hợp và chuyển consumer.
5. Tìm những bản sao có thể còn tồn tại trong Git history, artifact, backup và log.
6. Đối chiếu audit để đánh giá việc sử dụng ngoài ý muốn.
7. Kiểm chứng truy cập hợp lệ và quyền ngoài phạm vi bị từ chối.
8. Ghi lại nguyên nhân và thay đổi để tránh lặp lại.

Không tiếp tục dùng token đã lộ chỉ vì repository hiện đã được đặt private. Một bản sao có thể đã rời khỏi hệ thống.

Nếu cluster credential có quyền lớn bị lộ, phạm vi điều tra không chỉ là Secret trong Argo CD. Cần đánh giá tác động tại cluster đích, bao gồm khả năng đã tạo thêm quyền hoặc credential khác theo quyền mà token cho phép.

Làm sạch lịch sử và thu hồi là hai việc riêng. Rewrite Git history có thể giảm việc lộ tiếp, nhưng không làm một credential đã sao chép tự mất hiệu lực.

## 16. Bài thực hành với credential giả và quyền hẹp

Dùng namespace và danh tính lab riêng. Không sử dụng token production để thử khả năng đọc.

### 16.1. Lập inventory không chứa giá trị

Tạo một bảng thiết kế:

| Secret lab | Consumer | Nguồn/đích | Quyền cần | Cách thu hồi |
|---|---|---|---|---|
| `lab-repo-reader` | Argo CD lab | Git repo lab | Read | Gỡ quyền tại Git |
| `lab-registry-reader` | Updater lab | Image repo lab | Read | Thu hồi robot/token |
| `lab-cluster-connection` | Argo CD lab | Namespace lab đích | Các verb cụ thể | Thu hồi tại đích |

Chỉ ghi reference và metadata cần thiết. Không điền token vào bảng.

### 16.2. Kiểm tra biên Kubernetes

Với ServiceAccount lab chỉ được đọc `lab-registry-reader`:

- Request get Secret được phép phải thành công.
- Request get Secret khác phải bị từ chối.
- List Secrets không cần thiết phải bị từ chối.
- Quyền tạo Pod hoặc exec phải được đánh giá riêng.

Thực hiện bằng các lệnh `auth can-i` hoặc phép thử được môi trường cho phép. Kết quả chỉ có giá trị với danh tính và tập binding đang được kiểm tra.

### 16.3. Kiểm tra biên provider

Reader Git của lab đọc được repo được phép nhưng không đọc repo thử ngoài phạm vi. Registry reader đọc được image cần thiết nhưng không có quyền publish. Danh tính cluster truy cập được namespace mục tiêu và bị từ chối ngoài phạm vi đã đặt.

Không chỉ dùng tên token như `read-only` làm bằng chứng. Provider policy thực tế mới quyết định quyền.

### 16.4. Thử rotation và restore

1. Cấp credential lab mới.
2. Chuyển nguồn Secret.
3. Làm mới consumer theo cơ chế được hỗ trợ.
4. Chứng minh một truy cập mới thành công.
5. Thu hồi credential cũ.
6. Chứng minh đường cũ không còn hợp lệ theo semantics của provider.
7. Thử khôi phục cấu hình lab cũ trong môi trường tách biệt và xác nhận runbook nhận ra credential lỗi thời.

Bài tập không cần in giá trị credential. Dùng change ID, thời điểm và audit để liên kết bằng chứng.

## 17. Báo cáo kết quả có giới hạn rõ ràng

Một mẫu record:

~~~text
Credential class:
Secret namespace/name:
Consumer:
Canonical source:
Provider target:
Effective permissions:
Kubernetes access checked:
Indirect workload/exec access checked:
Encryption-at-rest evidence:
Rotation method:
Fresh connection evidence:
Old credential revocation evidence:
Backup/restore handling:
Unverified limitations:
~~~

Phân biệt các kết luận:

~~~text
Secret tồn tại
  ≠ consumer đang dùng nó

UI không hiển thị token
  ≠ Kubernetes API không đọc được token

Connection từng thành công
  ≠ credential mới đã được kiểm chứng

Xóa registration
  ≠ thu hồi quyền tại provider
~~~

Bảo vệ tốt các Secret kết nối nghĩa là biết credential mở được cánh cửa nào, ai có thể đọc hoặc sử dụng nó và làm sao đóng cánh cửa đó khi cần. Từ repository reader tới cluster credential, mỗi đường cần có owner, quyền phù hợp, nguồn cấp rõ ràng và bằng chứng cho cả chuyển đổi lẫn thu hồi.
