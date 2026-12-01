# Lựa chọn cơ chế xác thực cluster và quyền của service account

Khi Argo CD quản lý nhiều cluster, mỗi kết nối tới Kubernetes API cần một danh tính được xác thực và một tập quyền được cấp trên cluster đích. Quyền đăng nhập Argo CD, quyền truy cập repository Git và quyền gọi Kubernetes API là các lớp khác nhau. Cấp đúng lớp giúp triển khai được ứng dụng mà vẫn giới hạn phạm vi ảnh hưởng khi cấu hình sai hoặc credential bị lộ.

Bài này tập trung vào việc chọn cơ chế xác thực cho cluster đích, thiết kế quyền của service account, kiểm chứng quyền hiệu lực và vận hành vòng đời credential. Trong luồng GitOps, Git chứa trạng thái mong muốn; credential và Kubernetes authorization quyết định Argo CD có thể biến trạng thái đó thành thay đổi nào trên cluster.

Các ví dụ dùng namespace và tên phục vụ lab. Phải kiểm tra phiên bản Argo CD, Kubernetes, CRD, image và dịch vụ cloud thực tế trước khi sử dụng.

## 1. Ba danh tính cần phân biệt

Một hệ thống có thể đồng thời có ba service account hoặc principal khác nhau:

| Danh tính | Nằm ở đâu | Vai trò |
|---|---|---|
| Service account của thành phần Argo CD | Cluster quản lý, ví dụ namespace `argocd` | Cho Pod Argo CD truy cập API của cluster quản lý hoặc tham gia workload identity |
| Danh tính Argo CD dùng trên cluster đích | ServiceAccount tại cluster đích hoặc cloud principal được API đích chấp nhận | Đọc trạng thái và tạo, sửa, xóa resource được phép |
| Service account của ứng dụng | Namespace workload trên cluster đích | Cho Pod ứng dụng truy cập Kubernetes API hoặc dịch vụ khác |

Ví dụ:

~~~text
Cluster quản lý:
  argocd/argocd-application-controller

Cluster đích:
  argocd-access/argocd-payments      ← danh tính triển khai
  payments/payments-api            ← danh tính runtime của ứng dụng
~~~

Pod application-controller chạy bằng service account thứ nhất không có nghĩa Kubernetes API của cluster đích nhận nó là service account thứ nhất. Argo CD có thể dùng một token của `argocd-payments` hoặc dùng workload identity để lấy credential cho một cloud role.

Tương tự, `spec.template.spec.serviceAccountName` trong Deployment ứng dụng chỉ định danh tính của Pod ứng dụng. Nó không chọn credential để Argo CD áp dụng Deployment.

~~~mermaid
flowchart LR
    U["Người dùng / CI"] -->|Argo CD API và RBAC| A["Application trong Argo CD"]
    G["Git / Helm / Kustomize"] --> A
    A --> C["Application controller"]
    C -->|Credential của cluster registration| K["Kubernetes API cluster đích"]
    K -->|Authorization + admission| W["Resource ứng dụng"]
    W --> P["Pod dùng workload ServiceAccount"]
~~~

Một cluster registration thường là cấu hình kết nối dùng chung cho các Application chọn kết nối đó. Không mặc định mỗi người bấm Sync được chuyển thành một Kubernetes principal riêng trên target. Khi cần truy vết, nối audit Argo CD với audit target theo Application, thời điểm và request; audit target thường nhìn thấy danh tính triển khai.

## 2. Mô hình đánh giá một kết nối

Đánh giá lần lượt năm câu hỏi:

1. **Đường mạng:** thành phần Argo CD cần thiết có tới được API endpoint không?
2. **TLS:** endpoint có chứng thư hợp lệ với CA và hostname đã cấu hình không?
3. **Xác thực:** API chấp nhận credential thành principal nào?
4. **Phân quyền:** principal đó được phép làm gì ở namespace và resource nào?
5. **Chính sách triển khai:** Argo CD và admission có cho phép manifest cụ thể không?

Không dùng `insecure: true` để sửa lỗi permission. Không cấp `cluster-admin` để sửa DNS. Không thay đổi IAM trust policy khi lỗi thật sự là RoleBinding sai namespace.

Một request có thể đi qua xác thực rồi bị từ chối bởi Kubernetes RBAC, authorizer của nền tảng hoặc admission. “Token còn hạn” không đồng nghĩa “có quyền sync”.

## 3. Chọn cơ chế xác thực dựa trên khả năng vận hành

### 3.1. Bảng lựa chọn

| Cơ chế | Điểm phù hợp | Yêu cầu vận hành |
|---|---|---|
| Bearer token của target ServiceAccount | Lab, tích hợp đơn giản, môi trường không có federation thích hợp | Biết token thuộc SA nào, hạn sử dụng, cách thay và cách thu hồi |
| Token ngắn hạn được lấy động | Hệ thống có bộ cấp credential đáng tin cậy | Tự lấy lại trước/sau hết hạn, xử lý audience và sự cố bộ cấp |
| Workload identity và cloud role | Môi trường cloud có hỗ trợ identity cho Pod | Trust đúng subject, cấp quyền target, cấu hình plugin và refresh |
| Client certificate và private key | PKI có quy trình cấp, thay, thu hồi phù hợp | Bảo vệ key, theo dõi hạn, hiểu cơ chế thu hồi của API server |
| Credential tương tác của người dùng | Thao tác quản trị từ máy cá nhân | Thường không phù hợp cho controller chạy không có người thao tác |

Không có một lựa chọn đúng cho mọi cluster. Một hệ thống federation tốt có thể giảm việc lưu secret dài hạn nhưng vẫn thất bại nếu chỉ một replica có đúng token mount hoặc IAM role được cấp quá rộng.

Câu hỏi quyết định là: “Sau khi credential hiện tại hết hạn, bị thu hồi hoặc Pod khởi động lại, hệ thống tự phục hồi bằng đường nào và ai kiểm chứng được đường đó?”

### 3.2. Token ngắn hạn không tự gia hạn khi sao chép vào Secret

Kubernetes hỗ trợ TokenRequest và projected token có thời hạn. Kubelet có thể xoay token được mount cho Pod theo cơ chế projection. Điều này không làm một bản token đã sao chép sang `bearerToken` trong Argo CD cluster Secret tự thay đổi.

Ví dụ:

~~~text
kubectl create token argocd-payments --duration=30m
             ↓
copy giá trị JWT vào cluster Secret
             ↓
Argo CD sử dụng cùng giá trị đó
             ↓
token hết hạn: các request mới có thể bị từ chối
~~~

Muốn dùng token ngắn hạn lâu dài cần một đường refresh thật: exec credential plugin, cơ chế federation hoặc một dịch vụ cập nhật Secret có kiểm soát. Nếu dịch vụ gia hạn cũng chỉ có token sắp hết hạn và không có quyền cấp mới độc lập, thiết kế có thể tự khóa mình.

Thời lượng đề nghị qua `--duration` không phải cam kết API server cấp đúng từng giây như yêu cầu. Theo dõi hạn thực tế và khả năng cấp mới. Audience phải phù hợp với API nhận token; token cấp cho một dịch vụ khác không tự hợp lệ với Kubernetes API. [Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/), [kubectl create token](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_create/kubectl_create_token/).

### 3.3. Token dài hạn là một quyết định có vòng đời

Kubernetes không còn tự tạo permanent token Secret cho mọi ServiceAccount như các phiên bản cũ. Vẫn có cơ chế tạo Secret kiểu `kubernetes.io/service-account-token` thủ công; không nhầm nó với TokenRequest có hạn.

Ở mã nguồn Argo CD `v3.6.0` được đối chiếu, nhánh CLI dùng target ServiceAccount gọi helper lấy hoặc tạo Secret token dài hạn. Vì vậy:

- Không khẳng định mọi credential do `argocd cluster add` tạo đều tự hết hạn sau một giờ.
- Không khẳng định tạo mới ServiceAccount trên Kubernetes hiện đại luôn có sẵn `.secrets[0]` chứa token.
- Không xem “CLI thêm cluster thành công” là đã có thiết kế rotation.

Cần ghi rõ chủ sở hữu credential, nơi lưu, chu kỳ thay, bằng chứng token cũ không dùng được và cách ứng phó khi lộ. [Mã cluster CLI v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/cmd/argocd/commands/cluster.go), [helper clusterauth](https://github.com/argoproj/argo-cd/blob/v3.6.0/util/clusterauth/clusterauth.go).

### 3.4. Exec credential plugin

Argo CD cluster config hỗ trợ `execProviderConfig` để chạy chương trình lấy credential. Đây là cấu hình cho runtime của Argo CD, không phải chỉ cho máy đang chạy CLI.

Một cấu trúc minh họa:

~~~json
{
  "execProviderConfig": {
    "command": "approved-k8s-auth",
    "args": ["get-token", "--target", "production-eu"],
    "apiVersion": "client.authentication.k8s.io/v1beta1"
  },
  "tlsClientConfig": {
    "insecure": false,
    "caData": "<BASE64_PEM_CA>"
  }
}
~~~

`approved-k8s-auth` là tên giả định; ví dụ này không chạy được nếu chưa xây chương trình tương ứng. Plugin phải có trong image, trả `ExecCredential` đúng phiên bản/giao thức mà client hỗ trợ, chạy không tương tác và báo thời hạn chính xác.

Kiểm tra cả trường hợp:

- Credential còn hạn và được tái sử dụng.
- Credential hết hạn, client gọi plugin lấy mới.
- Pod mới khởi động chưa có cache.
- Một replica khác cần cùng kết nối.
- Metadata/STS/identity endpoint tạm thời không truy cập được.
- Plugin thiếu binary, thiếu quyền đọc token file hoặc sai biến môi trường.

Không đưa stdout chứa credential vào log debug tập trung. Người được sửa cluster Secret có `execProviderConfig` có thể ảnh hưởng chương trình và tham số được chạy trong runtime; quyền sửa Secret đó cần được xem là quyền nhạy cảm.

Giao thức client-go mô tả `expirationTimestamp` và yêu cầu phiên bản `ExecCredential` khớp cấu hình. Phải dùng khả năng Argo CD thực sự hỗ trợ thay vì sao chép nguyên mọi field của kubeconfig người dùng. [Kubernetes credential plugins](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#client-go-credential-plugins).

### 3.5. Cloud workload identity

Chuỗi điển hình:

~~~text
ServiceAccount của Pod Argo CD
    → projected identity / cơ chế identity của nền tảng
    → cloud role hoặc cloud service account
    → credential được Kubernetes API đích chấp nhận
    → authorization trên cluster đích
~~~

Các bước khác nhau có thể cùng bị gọi là “cấp quyền cloud” nhưng phải kiểm tra độc lập:

| Nền tảng | Cần làm rõ |
|---|---|
| EKS | Identity của Pod, quyền assume target role, target access entry hoặc mapping, access policy/Kubernetes group, quyền namespace |
| GKE | Identity dùng lấy access token, IAM cần thiết, quyền API server và Kubernetes RBAC theo mô hình đang dùng |
| AKS | Microsoft Entra authentication, federation của workload, mode authorization là Azure RBAC hay Kubernetes RBAC và phạm vi quyền |

Trong EKS, access entries có thể gắn access policy hoặc Kubernetes groups. Không phải cứ có IAM role và gọi được STS là đã được sửa Deployment. [EKS access entries](https://docs.aws.amazon.com/eks/latest/userguide/access-entries.html).

GKE và AKS cũng tách các chức năng identity, API authentication và authorization. [GKE API server authentication](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/api-server-authentication), [AKS access and identity](https://learn.microsoft.com/en-us/azure/aks/concepts-identity).

Tài liệu Argo CD có cấu hình cụ thể cho `awsAuthConfig` và `argocd-k8s-auth`. Không trộn cấu hình token GitHub App cho repository với credential EKS/GKE/AKS: chúng phục vụ các API khác nhau. [Cluster authentication trong Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters).

Cấp identity cho những thành phần thật sự cần gọi target hoặc hệ thống cấp credential theo luồng tính năng và phiên bản. Application-controller là thành phần chính quản lý workload; argocd-server có thể cần truy cập cho các chức năng như logs; những tính năng khác có yêu cầu riêng. Không suy rằng một annotation trên một ServiceAccount tự áp dụng cho mọi Pod hoặc mọi component.

### 3.6. Client certificate

Nếu API server chấp nhận client certificate, cluster config có thể cung cấp `certData` và `keyData` cùng CA xác minh server.

Cần phân biệt:

- `caData` xác minh chứng thư của API server.
- `certData/keyData` là credential mà client trình bày để API server xác thực client.
- Danh tính và group trong client certificate phải được cấp quyền phù hợp.
- Đổi server CA và đổi client certificate là hai công việc khác nhau.

Phải có hạn sử dụng, quy trình cấp lại và cơ chế thu hồi đã được xác nhận với nền tảng. Không mặc định có thể vô hiệu hóa ngay một client certificate bất kỳ chỉ bằng cách xóa một RoleBinding; thao tác đó có thể bỏ quyền nhưng không nhất thiết làm chứng thư mất khả năng xác thực.

## 4. Quyền bootstrap và quyền runtime cần tách riêng

Khi thêm cluster, có hai nhóm công việc:

| Nhóm | Ví dụ | Ai nên thực hiện |
|---|---|---|
| Bootstrap kết nối | Tạo namespace quản lý, SA, Role/Binding, cấp credential, cấu hình trust | Platform admin hoặc pipeline bootstrap được kiểm soát |
| Runtime triển khai | List/watch trạng thái, apply/patch resource, prune được phép | Danh tính Argo CD dùng thường xuyên |

Argo CD không cần giữ mọi quyền đã dùng để cài kết nối. Nếu pipeline bootstrap cần tạo ClusterRoleBinding thì không suy ra service account runtime cũng cần quyền đó.

Trên nhánh mặc định của `argocd cluster add` ở release đã đối chiếu, khi không chỉ định SA có sẵn, CLI có thể tạo `argocd-manager` cùng quyền wildcard cấp cluster hoặc wildcard trong namespace đã chọn. Chọn `--namespace` giới hạn phạm vi namespace của nhánh bootstrap, nhưng không biến wildcard bên trong namespace thành bộ quyền nhỏ cho một ứng dụng.

Nếu tự tạo SA và quyền trước, một lệnh có dạng:

~~~bash
argocd cluster add target-payments \
  --name payments-prod \
  --service-account argocd-payments \
  --system-namespace argocd-access \
  --namespace payments
~~~

Ở đây `target-payments` là kubeconfig context trên máy thao tác; `--system-namespace` chỉ namespace chứa SA được dùng; `--namespace payments` là phạm vi quản lý được đăng ký. Kiểm tra semantics đúng release trước khi chạy.

Với nhánh SA có sẵn được đối chiếu, CLI lấy credential của SA đó thay vì tự xây bộ Role wildcard cho ứng dụng. Người chạy bootstrap vẫn cần các quyền cần thiết để helper lấy/tạo token Secret và gửi cấu hình đăng ký tới Argo CD. Bản thân lệnh này không tạo một bộ quyền tối thiểu theo manifest ứng dụng. [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/).

Đối với production dùng federation, đăng ký declarative với cấu hình cloud phù hợp có thể tránh nhánh token SA dài hạn. Chọn một nguồn điều khiển credential rõ ràng để tránh CLI và một controller quản lý Secret liên tục ghi đè nhau.

## 5. Xây quyền theo việc cần làm, resource và phạm vi

### 5.1. Role, ClusterRole và Binding

Trong Kubernetes RBAC:

- `Role` mô tả quyền trong một namespace.
- `ClusterRole` có thể mô tả resource cấp cluster, non-resource URL hoặc một bộ quyền dùng lại cho resource có namespace.
- `RoleBinding` cấp quyền trong namespace của binding, kể cả khi nó tham chiếu ClusterRole.
- `ClusterRoleBinding` cấp quyền ở phạm vi cluster.

SA có thể nằm ở `argocd-access` và được RoleBinding trong `payments` cấp quyền. Binding phải ghi đúng namespace của subject SA.

RBAC cộng dồn quyền từ các binding phù hợp và không có rule deny trong mô hình RBAC thông thường. Thêm một Role hạn chế không thu hẹp quyền `cluster-admin` đã có ở binding khác. [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

### 5.2. Chia quyền đọc trạng thái và quyền thay đổi

Một ứng dụng có thể cần:

| Hoạt động | Quyền thường liên quan | Lưu ý |
|---|---|---|
| Quan sát trạng thái | `get, list, watch` | Cache thường cần list/watch chứ không chỉ get một object |
| Tạo resource | `create` | Chỉ với kind cần quản lý |
| Áp dụng thay đổi | `patch` và/hoặc `update` | Phụ thuộc cách sync và thao tác |
| Prune, hooks hoặc replace | `delete` và các quyền tạo lại phù hợp | Phải kiểm tra cả đường kết thúc vòng đời |
| Xem log Pod | `get` trên `pods/log` | Không cần cấp nếu tính năng không dùng |
| Tương tác Pod | Quyền trên subresource tương ứng, ví dụ `pods/exec` | Nhạy cảm, không gộp vào quyền quan sát thông thường |
| Tạo namespace | `create` trên `namespaces` | Resource cấp cluster, không được cấp chỉ vì có quyền trong namespace |
| Tạo CRD hoặc ClusterRole | Quyền cấp cluster trên kind tương ứng | Thường thuộc luồng platform riêng |

Không cấp quyền `update/status` cho mọi kind chỉ vì cần quan sát health. Thông thường controller của resource đó cập nhật status. Cũng không mặc định cấp `deletecollection`, `impersonate`, `bind` hoặc `escalate` khi workload không cần.

Một manifest Helm có thể chứa ClusterRole, Namespace, webhook hoặc CRD ngay cả khi phần chính là Deployment. Kiểm tra output render để thiết kế quyền; chỉ nhìn `destination.namespace` là chưa đủ.

### 5.3. Những quyền nhỏ nhưng có hệ quả lớn

Cần đánh giá tác động thực tế, không chỉ tên verb:

- Đọc Secret cho phép lấy dữ liệu credential trong phạm vi được đọc.
- Tạo hoặc sửa workload có thể cho phép chạy container dùng một SA khác, mount Secret hoặc volume nhạy cảm nếu admission không ngăn.
- Quyền tạo Role/Binding có ràng buộc chống leo thang của Kubernetes, nhưng cấp thêm `bind/escalate` có thể mở rộng khả năng đó.
- Quyền `create` trên `serviceaccounts/token` cho phép yêu cầu token cho SA trong phạm vi được phép.
- Quyền sửa admission, CRD hoặc các operator đặc quyền có thể tác động rộng hơn namespace ứng dụng.

Do đó, không tuyên bố “không có `get secrets` nên chắc chắn không thể lấy secret” nếu danh tính được sửa Pod/Deployment tùy ý. Kubernetes RBAC không giới hạn từng field như `serviceAccountName` hoặc `hostPath` trong một Deployment. Cần kết hợp admission, Pod Security và tách namespace/danh tính. [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

Giới hạn `resourceNames` cũng không phải giải pháp tổng quát cho GitOps cache. Nó có hạn chế với top-level create, deletecollection và yêu cầu field selector phù hợp cho list/watch. Đừng áp dụng rule chỉ cho một tên rồi mặc định mọi luồng list/watch của Argo CD sẽ dùng selector đó.

## 6. Các giới hạn của Argo CD bổ sung cho quyền target

Một cấu hình có thể giới hạn cả ở phía Argo CD lẫn Kubernetes:

~~~text
Argo CD RBAC của người dùng
      +
AppProject và chính sách nguồn/destination/resource
      +
phạm vi cluster registration
      +
target authorization và admission
~~~

Những lớp này không cùng là một ACL:

| Lớp | Quyết định chính |
|---|---|
| Argo CD RBAC | Người dùng/API client nào được thao tác Application và chức năng Argo CD |
| AppProject | Application được phép dùng nguồn, destination và resource nào theo chính sách Argo CD |
| Cluster registration | Endpoint, credential và phạm vi namespace/resource Argo CD được cấu hình để quản lý |
| Target RBAC/cloud authorization | Credential có quyền gọi Kubernetes API nào |
| Admission | Manifest cụ thể có được chấp nhận theo ràng buộc nội dung không |

Field `namespaces` trong cluster Secret và `clusterResources` định hướng phạm vi quản lý của Argo CD; chúng không sửa RoleBinding tại target và không thu hồi quyền của token bị lấy ra dùng trực tiếp.

`clusterResources: "false"` chỉ có ý nghĩa theo semantics đăng ký, đặc biệt khi có danh sách namespace giới hạn. Không dùng field này như bằng chứng principal không thể tạo ClusterRoleBinding. Bằng chứng đó cần kiểm tra authorization trên target.

Tương tự, project chỉ định một destination không tự giảm quyền của target credential. Nếu một token có quyền cluster-wide bị lộ, kẻ giữ token có thể gọi target API ngoài giao diện Argo CD.

Với project-scoped cluster, kiểm tra chính sách hiệu lực của phiên bản đang chạy. Việc scope registration có thể bổ sung destination hiệu lực cho project; không suy quyền chỉ từ một đoạn `spec.destinations` đang nhìn thấy. Nếu cần tách biệt danh tính mạnh giữa nhiều tenant trên cùng cluster, thiết kế và kiểm thử riêng các registration/instance tương ứng; không giả định tạo hai entry cùng endpoint tự cho mỗi Application một credential độc lập đúng ý.

## 7. Cluster Secret: hình dạng và bảo vệ

Ví dụ cấu trúc cho bearer token:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: target-payments-prod
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: cluster
type: Opaque
stringData:
  name: payments-prod
  server: https://api.payments.example.com:6443
  namespaces: payments
  clusterResources: "false"
  config: |
    {
      "bearerToken": "<INJECTED_CREDENTIAL>",
      "tlsClientConfig": {
        "insecure": false,
        "caData": "<BASE64_PEM_CA>"
      }
    }
~~~

Đây là hình dạng cấu hình, không phải file để commit với credential thật. `stringData.config` là một chuỗi JSON. `caData` trong JSON mã hóa base64 nội dung PEM CA; còn `Secret.data` do Kubernetes biểu diễn bằng base64 là một lớp biểu diễn khác. Base64 không phải mã hóa bảo mật.

Cần kiểm soát:

- Ai được đọc/list/watch Secret chứa credential ở cluster quản lý.
- Ai được sửa endpoint, CA, project hoặc exec command của registration.
- Ai có thể tạo Pod/exec vào Pod có quyền đọc hoặc dùng những credential đó.
- Kho backup cluster quản lý và quy trình restore có bảo vệ secret không.
- Secret manager/encryption workflow có giữ được vòng rotation không.
- Cách ngăn token xuất hiện trong log, diff, shell history, artifact CI hoặc ticket.

CA và endpoint cần tính toàn vẹn dù chúng thường không phải bí mật. Sửa endpoint và trust config có thể thay đổi đích mà Argo CD gửi request tới.

Nếu token thật từng xuất hiện trong Git, xóa file ở commit mới không làm token cũ hết hiệu lực. Phải thu hồi/thay credential và xử lý lịch sử theo quy trình của tổ chức.

## 8. Lab: target ServiceAccount chỉ quản lý ConfigMap trong một namespace

Lab này cố ý dùng token ngắn hạn được cấp thủ công để làm rõ danh tính và quyền. Nó không cung cấp bộ tự gia hạn production. Nếu token hết hạn trong lúc thực hành, cấp lại có kiểm soát bằng identity bootstrap và cập nhật registration.

### 8.1. Môi trường và phạm vi

Chuẩn bị:

- Một cluster quản lý Argo CD lab và một target cluster lab.
- API endpoint target có thể được Pod Argo CD truy cập với chứng thư hợp lệ; endpoint localhost trong kubeconfig máy cá nhân thường không đáp ứng điều kiện này.
- Quyền bootstrap trên target để tạo đúng các đối tượng của lab.
- Quyền quản lý cluster Secret, AppProject và Application trong Argo CD lab.
- Bash, `kubectl` và `jq`.
- Một repository thử nghiệm có folder `configmap` chứa một ConfigMap.

Dùng hai context rõ ràng:

~~~bash
management_context=argocd-lab
target_context=target-lab

kubectl --context="$management_context" cluster-info
kubectl --context="$target_context" cluster-info
~~~

Không dùng target production. Danh tính runtime không được cấp quyền tạo Namespace; bootstrap tạo trước các namespace lab:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: argocd-access-lab
---
apiVersion: v1
kind: Namespace
metadata:
  name: payments-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: argocd-configmap-lab
  namespace: argocd-access-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: argocd-configmap-lab
  namespace: payments-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list", "watch", "create", "update", "patch", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: argocd-configmap-lab
  namespace: payments-lab
subjects:
  - kind: ServiceAccount
    name: argocd-configmap-lab
    namespace: argocd-access-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: argocd-configmap-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: argocd-configmap-lab-discovery
rules:
  - nonResourceURLs:
      - /api
      - /api/*
      - /apis
      - /apis/*
      - /version
      - /openapi/*
    verbs: ["get"]
  - apiGroups: ["authorization.k8s.io"]
    resources: ["selfsubjectaccessreviews"]
    verbs: ["create"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: argocd-configmap-lab-discovery
subjects:
  - kind: ServiceAccount
    name: argocd-configmap-lab
    namespace: argocd-access-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: argocd-configmap-lab-discovery
~~~

Lưu thành `target-rbac-lab.yaml` và apply bằng bootstrap identity:

~~~bash
kubectl --context="$target_context" apply -f target-rbac-lab.yaml
~~~

ClusterRole ở đây phục vụ discovery và tự đánh giá quyền. Nó không cấp quyền ghi resource cấp cluster hoặc đọc ConfigMap ngoài `payments-lab`. Một số quyền discovery/self-review có thể đã đến từ binding mặc định; lab ghi tường minh phần cần kiểm chứng.

`automountServiceAccountToken: false` ngăn tự mount token cho Pod sử dụng SA theo mặc định. Nó không ngăn bootstrap yêu cầu TokenRequest cho SA này.

### 8.2. Chuẩn bị cách cache tôn trọng quyền giới hạn

Argo CD cần quan sát trạng thái resource. Với SA bị hạn chế kind, có thể gặp lỗi list/watch các kind không được phép nếu cấu hình controller vẫn cố quan sát chúng.

Trong instance Argo CD lab cô lập, chuẩn bị cấu hình:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  resource.respectRBAC: "strict"
~~~

Đây là phần cấu hình cần hợp nhất vào ConfigMap hiện có, không phải chỉ thị thay toàn bộ ConfigMap đang chứa các cấu hình khác. Áp dụng bằng nguồn cài đặt của instance lab và xác nhận controller đã dùng giá trị đó theo phiên bản.

Chế độ `strict` có thể dùng `SelfSubjectAccessReview` khi list bị từ chối; vì vậy lab đã cấp quyền create self-review cho target principal. Nó không cấp thêm quyền resource, không chứng minh quyền patch/delete chỉ vì list được phép, và không thay thế các bài kiểm tra bên dưới. Nếu lựa chọn resource inclusions/exclusions thay thế, phải giới hạn đúng kind và phạm vi cho instance lab. [Auto respect RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#auto-respect-rbac-for-controller).

Không sửa cấu hình quan sát của Argo CD dùng chung để chỉ phục vụ lab nếu chưa đánh giá các Application khác.

### 8.3. Cấp token và tạo kubeconfig chỉ dùng danh tính lab

Trong terminal riêng, không bật shell tracing. Tạo thư mục tạm riêng tư:

~~~bash
umask 077
lab_dir="$(mktemp -d)"

kubectl --context="$target_context" \
  -n argocd-access-lab create token argocd-configmap-lab \
  --duration=30m > "$lab_dir/token"
~~~

Kiểm tra lệnh thành công và file không rỗng; không in token. Lab không tự cấp lại token; ghi thời điểm cấp và hạn thực tế được nền tảng áp dụng.

Lấy riêng endpoint và CA từ context target, không lưu toàn bộ kubeconfig admin:

~~~bash
kubectl --context="$target_context" config view \
  --minify --flatten --raw -o json |
  jq '{
    server: .clusters[0].cluster.server,
    caData: .clusters[0].cluster["certificate-authority-data"]
  }' > "$lab_dir/target-metadata.json"
~~~

Kiểm tra hai giá trị có nội dung, CA đúng và endpoint truy cập được từ Argo CD. Không sao chép username, client key, admin certificate hoặc exec login cá nhân vào cấu hình runtime.

Tạo kubeconfig riêng dùng token lab:

~~~bash
jq -n \
  --slurpfile metadata "$lab_dir/target-metadata.json" \
  --rawfile token "$lab_dir/token" '
  {
    apiVersion: "v1",
    kind: "Config",
    clusters: [{
      name: "target-lab",
      cluster: {
        server: $metadata[0].server,
        "certificate-authority-data": $metadata[0].caData
      }
    }],
    users: [{
      name: "argocd-configmap-lab",
      user: {
        token: ($token | rtrimstr("\n") | rtrimstr("\r"))
      }
    }],
    contexts: [{
      name: "target-lab",
      context: {
        cluster: "target-lab",
        user: "argocd-configmap-lab",
        namespace: "payments-lab"
      }
    }],
    "current-context": "target-lab"
  }' > "$lab_dir/kubeconfig"
~~~

File này chứa credential thật và phải được bảo vệ như Secret. Dùng nó để kiểm tra cả authentication lẫn authorization; không dùng context admin để đại diện cho quyền runtime.

### 8.4. Kiểm tra quyền dương và quyền âm

Các lệnh sau kiểm tra đúng token:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  list configmaps -n payments-lab

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  patch configmaps -n payments-lab

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  delete configmaps -n payments-lab
~~~

Kỳ vọng trả `yes`. Kiểm tra các quyền không được cấp:

~~~bash
kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  get secrets -n payments-lab

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  list configmaps -n default

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  create namespaces

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  create clusterrolebindings.rbac.authorization.k8s.io

kubectl --kubeconfig="$lab_dir/kubeconfig" auth can-i \
  create serviceaccounts/token -n argocd-access-lab
~~~

Kỳ vọng trả `no`. Phân biệt `no` với lỗi TLS, timeout hoặc credential hết hạn. Nếu bất kỳ quyền âm nào thành `yes`, điều tra các binding khác, group của principal hoặc authorizer nền tảng; một Role ít quyền mới tạo không hủy binding rộng đã có.

Có thể kiểm tra bằng impersonation từ admin để chẩn đoán RBAC, nhưng đó không kiểm chứng credential thật. Khi impersonate service account, cần xem cả groups tương ứng và quyền impersonate của người thử; một phép thử chỉ username có thể khác ngữ cảnh thực tế. Lab dùng token trực tiếp để giảm nhầm lẫn này.

### 8.5. Đăng ký cluster bằng Secret có đúng scope

Tạo JSON config trong file tạm riêng tư:

~~~bash
jq -n \
  --slurpfile metadata "$lab_dir/target-metadata.json" \
  --rawfile token "$lab_dir/token" '
  {
    bearerToken: ($token | rtrimstr("\n") | rtrimstr("\r")),
    tlsClientConfig: {
      insecure: false,
      caData: $metadata[0].caData
    }
  }' > "$lab_dir/cluster-config.json"

target_server="$(jq -r '.server' "$lab_dir/target-metadata.json")"
~~~

Tạo registration trên cluster quản lý, không tạo nhầm Secret này trên target:

~~~bash
kubectl --context="$management_context" -n argocd \
  create secret generic target-configmap-lab \
  --from-literal=name=target-configmap-lab \
  --from-literal=server="$target_server" \
  --from-literal=namespaces=payments-lab \
  --from-literal=clusterResources=false \
  --from-file=config="$lab_dir/cluster-config.json" \
  --dry-run=client -o json |
  jq '.metadata.labels = {"argocd.argoproj.io/secret-type":"cluster"}' |
  kubectl --context="$management_context" -n argocd \
    apply --server-side --field-manager=cluster-auth-lab -f -
~~~

Pipeline truyền Secret qua stdin, không in token. Bất kỳ lỗi ở bước tạo hoặc apply phải được xử lý trước khi tiếp tục; không coi file rỗng hoặc lệnh cuối thành công là bằng chứng toàn bộ pipeline đúng.

Kiểm tra registration qua Argo CD và log controller mà không dump `config`. Xác nhận URL đúng, namespace đúng, có kết nối TLS và principal đúng. Trạng thái connection thành công mới chứng minh một phần kết nối; vẫn cần thử thao tác resource.

### 8.6. Triển khai một ConfigMap bằng GitOps

Repository lab chứa `configmap/configmap.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: authentication-lab
data:
  lesson: "cluster-auth"
  revision: "one"
~~~

Không chứa Secret, Namespace, Deployment, Role hay CRD trong folder này. Dùng AppProject lab chỉ cho phép repository đó, target endpoint đã chọn, namespace `payments-lab` và kind ConfigMap. Để cluster-scoped resource không được phép.

Một Application có dạng:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: cluster-auth-lab
  namespace: argocd
spec:
  project: cluster-auth-lab
  source:
    repoURL: https://github.com/example/argo-cluster-auth-lab.git
    targetRevision: main
    path: configmap
  destination:
    name: target-configmap-lab
    namespace: payments-lab
~~~

URL repository là placeholder; thay bằng repository thật và thiết lập credential Git riêng nếu cần. Namespace target đã được bootstrap, nên không thêm `CreateNamespace=true`. Không có automated sync để người học chủ động từng thao tác.

Sau khi AppProject và Application đã được chuẩn bị đúng:

~~~bash
argocd app get cluster-auth-lab
argocd app diff cluster-auth-lab
argocd app sync cluster-auth-lab

kubectl --kubeconfig="$lab_dir/kubeconfig" \
  -n payments-lab get configmap authentication-lab
~~~

Đổi Git `revision: "one"` thành `revision: "two"`, commit rồi diff/sync lại. Xác nhận token runtime có đủ quyền cập nhật và Argo CD quan sát được trạng thái mới.

Thử kiểm soát âm ở cấp Application bằng một branch lab đưa kind ngoài phạm vi, chẳng hạn Secret. Kỳ vọng AppProject hoặc target authorization ngăn thay đổi theo lớp tương ứng. Nếu bị AppProject chặn trước, đó là bằng chứng lớp AppProject hoạt động; các lệnh `can-i` bằng token ở bước trước mới kiểm chứng riêng target authorization.

### 8.7. Chứng minh quyền delete và vòng credential

Để thử prune trong lab, xóa ConfigMap khỏi Git rồi sync có prune sau khi xem diff:

~~~bash
argocd app diff cluster-auth-lab
argocd app sync cluster-auth-lab --prune
~~~

Tùy cấu trúc nguồn, một folder hoàn toàn không còn tồn tại có thể gây lỗi render thay vì sinh thành công tập resource rỗng. Giữ cấu trúc nguồn hợp lệ khi thiết kế thử nghiệm. Đây là manual sync có prune của lab; kiểm tra diff phải chỉ ra đúng ConfigMap cần xóa.

Xác nhận ConfigMap đã mất bằng token runtime. Nếu delete bị Forbidden, không cấp wildcard để vượt qua; kiểm tra verb, namespace, identity và rule đang có hiệu lực.

Tiếp theo, diễn tập cấp token mới bằng bootstrap identity, cập nhật file private/config và cập nhật cùng Secret registration trước khi token cũ hết hạn. Kiểm tra request mới và một lần reconcile bằng credential mới. Token ngắn hạn cũ thường vẫn có thể xác thực cho tới khi hết hạn hoặc bị vô hiệu theo cơ chế nền tảng; cập nhật Secret không tự thu hồi mọi bản sao cũ.

Không cố tạo loop cấp token mới bằng chính runtime SA: lab cố ý không cấp quyền create `serviceaccounts/token`. Trong production, đường cấp lại phải được thiết kế riêng và được kiểm soát.

### 8.8. Dọn lab theo đúng thứ tự

Dọn resource ứng dụng khi credential và quyền target còn hoạt động. Chờ operation/finalizer liên quan hoàn tất trước khi gỡ quyền.

Sau đó:

1. Xóa Application và AppProject lab theo chính sách vòng đời đã chọn.
2. Gỡ đúng registration `target-configmap-lab` ở cluster quản lý, khi không còn Application hay ApplicationSet phụ thuộc.
3. Gỡ các RoleBinding, Role, ClusterRoleBinding, ClusterRole và SA riêng của lab.
4. Chỉ xóa namespace target nếu namespace đó hoàn toàn thuộc lab và đã kiểm kê.
5. Xóa từng file tạm chứa token/config/kubeconfig và thư mục tạm riêng.

Gỡ registration không phải thu hồi target credential. Gỡ RBAC có thể ngăn thao tác nhưng token vẫn có thể còn xác thực. Xóa SA là hành động khác và ảnh hưởng mọi token của SA đó; chỉ làm khi chắc chắn SA không còn consumer.

Lab đạt khi có bằng chứng quyền cần thiết hoạt động, quyền âm bị từ chối, sync/prune đúng phạm vi và credential được thay hoặc kết thúc có kiểm soát.

## 9. Mở rộng từ lab sang quyền ứng dụng thật

Không lấy Role chỉ có ConfigMap rồi mở ngay thành `resources: ["*"]`. Lập bảng quyền theo output render và thao tác thực tế.

Ví dụ một đội cần Deployment, Service và ConfigMap trong `payments`:

| API group | Resource | Đọc | Ghi | Lý do |
|---|---|---|---|---|
| `apps` | `deployments` | get/list/watch | create/update/patch/delete | Quản lý Deployment |
| `apps` | `replicasets` | get/list/watch | Không cấp mặc định | Quan sát cây con, do Deployment controller quản lý |
| core | `pods` | get/list/watch | Không cấp mặc định | Quan sát health/cây con |
| core | `services` | get/list/watch | create/update/patch/delete | Quản lý Service |
| core | `configmaps` | get/list/watch | create/update/patch/delete | Quản lý cấu hình không bí mật |
| core | `secrets` | Theo quyết định riêng | Theo quyết định riêng | Credential ứng dụng cần thiết kế bảo vệ |
| core | `pods/log` | get nếu dùng | Không | Tính năng xem log |
| `batch` | `jobs` | Theo nhu cầu | Theo nhu cầu | Hooks/migration có thể tạo Job |

Bảng này là điểm khởi đầu, không phải bộ quyền tối thiểu áp dụng cho mọi Helm chart. HPA, Ingress, NetworkPolicy, PDB, custom resource, hooks và sync options có thể cần quyền khác.

Khi thêm resource cần quyền cấp cluster, cân nhắc tách Application platform và danh tính riêng. Một ứng dụng không nên có quyền cài CRD toàn cluster chỉ vì chart gộp phần bootstrap với phần workload.

Kiểm tra cả trạng thái tạo mới, cập nhật, thất bại giữa chừng, rollback, prune và xóa Application. Quyền đủ cho deploy lần đầu có thể thiếu quyền kết thúc vòng đời; thu hẹp quá mức mà không diễn tập cũng có thể để resource bị kẹt.

## 10. Rotation, thu hồi và sự cố kết nối

### 10.1. Quy trình rotation

Một quy trình có thể gồm:

~~~text
Xác định consumer và hạn credential
    → cấp credential mới hoặc trust mới
    → kiểm chứng identity/quyền mới
    → cập nhật registration
    → xác minh tất cả replica cần thiết và request mới
    → thu hồi credential cũ
    → kiểm chứng bản cũ không còn thao tác được
~~~

Phải phân biệt ba bằng chứng:

- Credential mới **xác thực được**.
- Credential mới **có đúng quyền**.
- Credential cũ **đã hết quyền hoặc bị vô hiệu hóa theo mục tiêu thu hồi**.

Duy trì một đường bootstrap khẩn cấp độc lập, có kiểm soát và được audit. Không để credential Argo CD bị hỏng đồng thời làm mất khả năng sửa chính credential đó.

Đối với token được cấp qua workload identity, diễn tập restart Pod và refresh sau hết hạn. Đối với client certificate, diễn tập cấp mới và cập nhật trust khi cần. Đối với token dài hạn, xác nhận cơ chế vô hiệu hóa thực tế ở target thay vì chỉ xóa giá trị khỏi Secret Argo CD.

### 10.2. Phân loại lỗi

| Biểu hiện | Nhánh kiểm tra trước |
|---|---|
| DNS, connection refused, timeout | Mạng từ Pod Argo CD, route, private endpoint, firewall, proxy |
| `x509: certificate signed by unknown authority` | CA chain, đúng cluster endpoint, CA rotation |
| Chứng thư không khớp hostname | Endpoint và server name/SAN |
| `Unauthorized` | Hạn, audience, issuer, token file, plugin, target identity mapping |
| `Forbidden` kèm principal/verb/resource | Authorization, namespace, binding, API group, cloud access policy |
| Connection tốt nhưng sync Forbidden | Request kiểm tra connection khác quyền apply/prune cần dùng |
| Cache list/watch Forbidden | Scope namespace/kind và cấu hình quan sát |
| Controller sync được nhưng UI logs lỗi | Component/identity và `pods/log` có thể khác |
| Chỉ một replica lỗi | Image/plugin, mount, cloud binding, rollout hoặc cache giữa các Pod |
| Tự hết lỗi rồi tái phát theo chu kỳ | Token expiry/refresh, clock, metadata/STS availability |

Một watch/cache cũ hoặc status hiển thị trước đó có thể làm dashboard trông vẫn tốt. Dùng request mới và log sau thời điểm rotation để kiểm chứng đường xác thực hiện tại.

Khi cluster mất kết nối, không tự kết luận workload đã ngừng chạy. Workload đang tồn tại có thể tiếp tục phục vụ, trong khi Argo CD mất khả năng quan sát hoặc sửa drift. Cần kiểm tra trạng thái runtime bằng đường vận hành phù hợp.

## 11. Tiêu chí chọn phương án cho một cluster production

Trước khi chấp nhận registration, cần trả lời được:

| Nhóm | Câu trả lời cần có |
|---|---|
| Danh tính | Principal target cụ thể, SA namespace hoặc cloud role rõ ràng |
| Phạm vi | Namespace, kind và thao tác được phép; các quyền âm đã thử |
| Cấp mới | Ai/cơ chế nào cấp credential, trust subject và audience |
| Gia hạn | Cách chạy lại khi hết hạn, restart và scale replica |
| Thu hồi | Cách vô hiệu hóa credential cũ và bằng chứng kiểm tra |
| Mạng và TLS | Endpoint thực sự tới được từ Argo CD, CA và hostname đúng |
| GitOps | Config không bí mật được review, secret qua kênh quản lý phù hợp |
| Quan sát | Phân biệt authn/authz/cache/sync, cảnh báo trước hết hạn hoặc refresh lỗi |
| Vòng đời | Bootstrap, sync, rollback, prune và teardown đều được diễn tập |
| Trách nhiệm | Đội sở hữu target quyền, registration và sự cố được chỉ định |

Với nhiều cluster, chuẩn hóa mẫu nhưng giữ danh tính và phạm vi phù hợp cho từng môi trường. Dùng một credential có quyền rộng cho cả dev, staging và production làm tăng phạm vi ảnh hưởng của một lần lộ hoặc một cấu hình sai.

## 12. Câu hỏi tự kiểm tra

1. Vì sao service account của application-controller không nhất thiết là principal trên target cluster?
2. Token có hạn được copy vào `bearerToken` khác projected token được kubelet rotate như thế nào?
3. Vì sao quyền assume một cloud role chưa chứng minh có quyền patch Deployment?
4. `--namespace` khi đăng ký cluster có thay thế RoleBinding trên target không?
5. Tại sao thêm một Role ít quyền không thu hẹp một ClusterRoleBinding rộng đã tồn tại?
6. Khi không cấp get Secret nhưng cho sửa Deployment tùy ý, còn đường truy cập Secret nào cần đánh giá?
7. Vì sao connection status thành công chưa chứng minh sync và prune thành công?
8. `resource.respectRBAC` giúp xử lý cache như thế nào, và nó không cấp thêm quyền gì?
9. Cần kiểm chứng gì sau khi xoay credential để tránh chỉ một replica hoạt động?
10. Vì sao gỡ cluster registration không đồng nghĩa thu hồi credential của target?

## Tài liệu tham khảo

- [Argo CD Declarative Setup — Clusters](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#clusters): cấu trúc cluster Secret, cloud authentication và cấu hình scope.
- [Argo CD Cluster Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-management/): đăng ký và vòng đời kết nối cluster.
- [argocd cluster add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_cluster_add/): các tùy chọn bootstrap và sử dụng SA.
- [Cluster CLI v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/cmd/argocd/commands/cluster.go), [clusterauth v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/util/clusterauth/clusterauth.go): hành vi cụ thể của nhánh SA/token.
- [Kubernetes Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): TokenRequest, projected token và token Secret.
- [Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/), [RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): mô hình quyền và các đường leo thang cần cân nhắc.
- [Kubernetes credential plugins](https://kubernetes.io/docs/reference/access-authn-authz/authentication/#client-go-credential-plugins): giao thức ExecCredential.
- [EKS access entries](https://docs.aws.amazon.com/eks/latest/userguide/access-entries.html), [GKE API authentication](https://docs.cloud.google.com/kubernetes-engine/docs/how-to/api-server-authentication), [AKS identity](https://learn.microsoft.com/en-us/azure/aks/concepts-identity): đối chiếu mô hình identity/authorization của nền tảng.
