# Hạn chế cấp thông tin xác thực không cần thiết cho workload

Mỗi workload trong Kubernetes chạy dưới một danh tính nhất định. Danh tính đó có thể được dùng để gọi Kubernetes API, truy cập dịch vụ bên ngoài, lấy secret hoặc thực hiện một thao tác trong hệ thống cloud. Nếu mọi Pod đều dùng chung một tài khoản và được cấp credential rộng, một container bị xâm nhập có thể trở thành đường vào các tài nguyên mà ứng dụng không cần.

Nguyên tắc an toàn là **mỗi workload chỉ nhận danh tính và thông tin xác thực cần thiết cho nhiệm vụ của nó**. Workload không gọi Kubernetes API thì không cần tự động nhận ServiceAccount token. Workload chỉ đọc một ConfigMap thì không cần quyền sửa Deployment hoặc đọc Secret khác. Ứng dụng truy cập cloud storage nên dùng danh tính workload được giới hạn vào bucket cần thiết thay vì dùng khóa truy cập của node hoặc một khóa tĩnh dùng chung.

## 1. Phân biệt danh tính tiến trình và danh tính Kubernetes

Một container có nhiều khái niệm danh tính khác nhau:

| Loại danh tính | Phạm vi | Dùng để làm gì? | Ví dụ |
| --- | --- | --- | --- |
| Linux UID/GID | Bên trong container và filesystem | Xác định người dùng/nhóm chạy tiến trình, quyền đọc ghi tệp | `runAsUser: 10001`, `runAsGroup: 10001` |
| Kubernetes ServiceAccount | Trong cluster | Xác định workload khi gọi Kubernetes API hoặc dùng tích hợp workload identity | `system:serviceaccount:payments:payment-api` |
| Credential của dịch vụ ngoài | Trong hệ thống đích | Xác thực ứng dụng với database, object storage, message broker hoặc API | Database password, OAuth token, cloud workload identity |
| Danh tính node | Máy worker và thành phần hạ tầng | Cho kubelet/runtime thực hiện thao tác hạ tầng, ví dụ kéo image hoặc gọi API của nhà cung cấp | Node role hoặc node service identity |

Các danh tính này không thay thế lẫn nhau. `runAsUser` kiểm soát quyền của tiến trình trên filesystem trong container; nó không quyết định quyền RBAC khi ứng dụng gọi Kubernetes API. ServiceAccount xác định danh tính workload trong Kubernetes; nó không tự động cho phép đọc database hoặc bucket nếu hệ thống đích chưa cấu hình quyền tương ứng.

## 2. ServiceAccount là danh tính của workload

### 2.1. Mỗi workload nên có ServiceAccount riêng

ServiceAccount (SA) là danh tính API dành cho tiến trình chạy trong Pod. Pod có thể khai báo `serviceAccountName` để sử dụng một ServiceAccount trong cùng namespace. Nếu không chỉ định, Pod thường sử dụng ServiceAccount tên `default` của namespace.

Dùng chung `default` cho nhiều ứng dụng khiến việc cấp quyền khó kiểm soát: nếu SA đó được bind thêm quyền cho một ứng dụng, các Pod khác dùng cùng SA cũng có thể nhận quyền tương tự. Tạo SA riêng cho từng workload hoặc nhóm workload có cùng chức năng giúp giới hạn phạm vi khi credential bị lộ và giúp audit rõ ứng dụng nào đã thực hiện thao tác.

Ví dụ tạo ServiceAccount riêng cho API thanh toán:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: payment-api
  namespace: payments
automountServiceAccountToken: false
```

`automountServiceAccountToken: false` tắt việc tự động mount API token vào Pod sử dụng ServiceAccount này. Đây là lựa chọn phù hợp khi ứng dụng không cần gọi Kubernetes API bằng token mặc định. Nếu một Pod cụ thể cần hành vi khác, trường `spec.automountServiceAccountToken` của Pod có thể ghi đè cấu hình ở ServiceAccount.

### 2.2. Tắt tự động mount token khi không cần

Kubernetes thường cung cấp ServiceAccount token cho Pod để tiến trình có thể xác thực với API server. Token là bearer credential: bất kỳ ai có token và có thể gửi request phù hợp đều có thể thử sử dụng danh tính đó. Nếu ứng dụng không gọi Kubernetes API, việc mount token không mang lại lợi ích cho ứng dụng nhưng tạo thêm một credential có thể bị đánh cắp.

Có thể tắt tự động mount ở cấp Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payment-api
  namespace: payments
spec:
  serviceAccountName: payment-api
  automountServiceAccountToken: false
  containers:
    - name: api
      image: example/payment-api:1.0
```

Khi tắt tự động mount, ứng dụng không nhận đường dẫn token mặc định. Những thư viện client Kubernetes trong ứng dụng có thể không còn tự xác thực được; nếu ứng dụng thực sự cần gọi API, phải cấp một token theo cách có chủ đích và giới hạn phù hợp.

Không nên giữ token chỉ vì một thư viện có khả năng tự dò tìm nó. Hãy xác định rõ workload có thực sự cần đọc hoặc thay đổi tài nguyên Kubernetes hay không.

### 2.3. Projected, bound ServiceAccount token

Trong các phiên bản Kubernetes hiện đại, token được cấp cho Pod thường là token ngắn hạn, gắn với danh tính và vòng đời đối tượng (bound token), được kubelet cung cấp qua projected volume. Token có thể chứa audience và thời hạn hết hiệu lực; kubelet có thể luân chuyển token trước khi hết hạn.

Nếu workload cần Kubernetes API hoặc cần chứng minh danh tính với một hệ thống bên ngoài qua workload identity federation, có thể khai báo projected ServiceAccount token với audience cụ thể. Audience giúp giới hạn nơi token được chấp nhận. Một token dành cho Kubernetes API không nên được dùng tùy tiện cho một dịch vụ khác nếu dịch vụ đó không được cấu hình để xác minh audience tương ứng.

Ví dụ projected token dành cho một dịch vụ xác thực ngoài:

```yaml
spec:
  serviceAccountName: payment-api
  automountServiceAccountToken: false
  volumes:
    - name: workload-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: payments.example.internal
              expirationSeconds: 3600
  containers:
    - name: api
      image: example/payment-api:1.0
      volumeMounts:
        - name: workload-identity
          mountPath: /var/run/workload-identity
          readOnly: true
```

Đây là cấu hình minh họa. Hệ thống nhận token phải tin cậy issuer của cluster, xác minh chữ ký, audience, subject và các điều kiện cần thiết. `expirationSeconds` là thời hạn được yêu cầu; API server áp dụng giới hạn theo cấu hình và chính sách phiên bản. Ứng dụng phải đọc lại token đã được luân chuyển thay vì lưu một bản token cũ vô thời hạn.

### 2.4. Tránh token tĩnh trong Secret

Không nên tự tạo Secret chứa ServiceAccount token dài hạn cho workload mới. Cách cấp token tĩnh này làm credential có thể tồn tại lâu hơn Pod và khó thu hồi hoặc xoay vòng. Ưu tiên projected bound token do Kubernetes cấp và luân chuyển.

Nếu phát hiện Secret kiểu ServiceAccount token cũ, hãy xác định Pod hoặc quy trình nào còn phụ thuộc trước khi thu hồi. Không xóa credential đang được dùng mà chưa có kế hoạch thay thế và xác minh.

## 3. RBAC giới hạn workload được phép làm gì

ServiceAccount trả lời câu hỏi “workload là ai”; Role-Based Access Control (RBAC) trả lời câu hỏi “danh tính đó được phép làm gì với Kubernetes API”. Có token không đồng nghĩa với quyền quản trị cluster. Quyền được cấp thông qua Role/ClusterRole và RoleBinding/ClusterRoleBinding.

### 3.1. Role và ClusterRole

| Đối tượng | Phạm vi | Mục đích |
| --- | --- | --- |
| `Role` | Một namespace | Định nghĩa quyền với tài nguyên namespaced trong namespace đó |
| `ClusterRole` | Phạm vi cluster hoặc có thể được bind trong namespace | Định nghĩa quyền với tài nguyên cấp cluster, non-resource URL hoặc bộ quyền có thể tái sử dụng |

Role thường phù hợp khi workload chỉ cần truy cập tài nguyên trong namespace của nó. ClusterRole cần thiết cho tài nguyên cấp cluster như Node hoặc PersistentVolume, hoặc khi muốn định nghĩa một bộ quyền dùng lại ở nhiều namespace. Một ClusterRole có thể được tham chiếu bởi RoleBinding để quyền chỉ có hiệu lực trong namespace của RoleBinding đó.

### 3.2. RoleBinding và ClusterRoleBinding

RoleBinding gắn một Role hoặc ClusterRole với User, Group hoặc ServiceAccount trong một namespace. Quyền được cấp qua RoleBinding chỉ có hiệu lực trong namespace đó đối với tài nguyên namespaced.

ClusterRoleBinding gắn ClusterRole với subject ở phạm vi toàn cluster. Nếu bind một ServiceAccount bằng ClusterRoleBinding, workload có thể nhận quyền tương ứng trên toàn cluster, bao gồm các namespace khác hoặc tài nguyên cấp cluster tùy rule. Vì vậy, không dùng ClusterRoleBinding khi RoleBinding đã đáp ứng nhu cầu.

Ví dụ Role chỉ cho phép API đọc một ConfigMap cụ thể:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-payment-settings
  namespace: payments
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["payment-settings"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: payment-api-read-settings
  namespace: payments
subjects:
  - kind: ServiceAccount
    name: payment-api
    namespace: payments
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-payment-settings
```

Trong ví dụ, ServiceAccount `payment-api` chỉ được `get` ConfigMap `payment-settings` trong namespace `payments`. Nó không được list mọi ConfigMap, đọc Secret, tạo Pod hoặc sửa Deployment. Nếu ứng dụng có thể nhận cấu hình qua volume thì thậm chí không cần quyền đọc ConfigMap qua API; khi đó có thể bỏ Role và RoleBinding.

### 3.3. Hiểu apiGroups, resources và verbs

Một RBAC rule thường xác định:

- `apiGroups`: nhóm API chứa tài nguyên. Nhóm core dùng chuỗi rỗng `""`; ví dụ Pod, Service, ConfigMap và Secret.
- `resources`: loại tài nguyên, ví dụ `pods`, `services`, `configmaps`, `secrets` hoặc subresource như `pods/log`.
- `verbs`: hành động như `get`, `list`, `watch`, `create`, `update`, `patch` và `delete`.
- `resourceNames`: giới hạn một số thao tác với tên tài nguyên cụ thể khi API request hỗ trợ kiểm tra theo tên.

Chỉ cấp các verb cần thiết. Ứng dụng đọc một đối tượng có thể chỉ cần `get`; controller theo dõi tập đối tượng có thể cần `list` và `watch`. Tránh cấp `*` cho apiGroups, resources hoặc verbs vì quyền sẽ mở rộng khi API có thêm tài nguyên hoặc hành động mới.

Một số quyền đặc biệt có ảnh hưởng lớn:

| Quyền | Tác động |
| --- | --- |
| `get`, `list`, `watch` trên `secrets` | Có thể làm lộ thông tin xác thực trong phạm vi được phép |
| `create`, `update`, `patch`, `delete` trên workload | Có thể thay đổi hoặc phá hủy ứng dụng và cấu hình |
| `create` trên `pods/exec` hoặc quyền tương đương | Có thể cho phép thực thi lệnh trong container |
| `create` trên `serviceaccounts/token` | Có thể yêu cầu cấp token cho ServiceAccount |
| `bind`, `escalate`, `impersonate` | Có thể tạo đường nâng quyền hoặc hành động dưới danh tính khác |
| Quyền sửa Role/RoleBinding hoặc ClusterRole/ClusterRoleBinding | Có thể tự mở rộng quyền truy cập nếu không được kiểm soát |

Không cấp quyền quản lý RBAC cho workload ứng dụng thông thường. Các quyền này nên dành cho quy trình quản trị hoặc controller chuyên biệt đã được đánh giá.

### 3.4. RBAC là additive

RBAC Kubernetes cấp quyền thông qua các rule cho phép; không có rule deny để phủ định một quyền đã được cấp từ binding khác. Vì vậy, để giảm quyền, cần rà soát và loại bỏ binding hoặc rule dư thừa. Tạo thêm một Role hạn chế không thể thu hồi quyền rộng mà một ClusterRoleBinding khác đã cấp cho cùng ServiceAccount.

## 4. Cấp credential cho từng nhu cầu cụ thể

Không phải workload nào cũng cần cùng một loại credential. Hãy chọn cơ chế theo đích mà ứng dụng cần truy cập.

| Nhu cầu | Cách cấp phù hợp | Tránh |
| --- | --- | --- |
| Gọi Kubernetes API để đọc một tài nguyên | ServiceAccount riêng và Role/RoleBinding giới hạn | Dùng token của admin hoặc ClusterRoleBinding rộng |
| Không gọi Kubernetes API | Tắt `automountServiceAccountToken` | Mount token mặc định chỉ vì tiện |
| Truy cập object storage trên cloud | Workload identity federation hoặc cơ chế danh tính workload của nhà cung cấp | Khóa access key tĩnh dùng chung trong image hoặc ConfigMap |
| Kết nối database | Credential riêng cho ứng dụng, lưu trong Secret manager/Secret phù hợp và có rotation | Dùng chung tài khoản database admin cho mọi dịch vụ |
| Kéo private image | `imagePullSecrets`, ServiceAccount image pull secret hoặc credential provider của node theo thiết kế nền tảng | Đưa registry password vào environment của ứng dụng |
| Gọi API SaaS | OAuth client/credential với scope tối thiểu, thời hạn ngắn và quy trình rotation | Dùng token có quyền toàn tổ chức cho một workload nhỏ |

### 4.1. Workload identity cho dịch vụ cloud

Nhiều nền tảng cloud hỗ trợ liên kết danh tính Kubernetes ServiceAccount với danh tính cloud thông qua OIDC federation hoặc cơ chế tương đương. Workload nhận token có audience phù hợp; nhà cung cấp xác minh issuer, subject và audience rồi cấp credential ngắn hạn hoặc cho phép truy cập tài nguyên.

Ví dụ luồng khái quát:

1. Pod chạy với ServiceAccount `report-worker` trong namespace `analytics`.
2. Kubelet cung cấp projected token có audience được cấu hình cho identity provider.
3. Workload hoặc SDK gửi token tới dịch vụ trao đổi danh tính.
4. Identity provider xác minh issuer, subject, audience và policy.
5. Workload nhận credential ngắn hạn chỉ có quyền đọc bucket báo cáo.

Subject thường gắn với namespace và tên ServiceAccount. Cần giới hạn trust policy đúng cluster, namespace, ServiceAccount và audience; không tin cậy mọi token từ một issuer nếu không có điều kiện bổ sung.

### 4.2. Không dựa vào quyền của node cho ứng dụng

Một số môi trường cũ cho phép mọi Pod truy cập metadata service của node và nhận credential gắn với node role. Nếu node role có quyền rộng, container bị xâm nhập có thể sử dụng credential đó để truy cập tài nguyên cloud ngoài phạm vi ứng dụng.

Ưu tiên workload identity riêng cho từng ứng dụng. Hạn chế truy cập metadata endpoint từ Pod nếu nền tảng hỗ trợ, và không gán quyền cloud rộng cho node chỉ để một workload có thể đọc một bucket.

### 4.3. ImagePullSecrets không phải credential runtime của ứng dụng

`imagePullSecrets` được kubelet/container runtime dùng để xác thực với registry khi kéo image. Credential này phục vụ quá trình lấy image; nó không cần được đưa vào environment của tiến trình ứng dụng.

Nếu nhiều workload dùng cùng registry, có thể cấu hình pull secret theo namespace hoặc ServiceAccount phù hợp. Tuy nhiên, quyền đọc Secret vẫn cần được giới hạn vì registry credential có thể cho phép truy cập image riêng tư.

## 5. Secret nên được mount ở phạm vi hẹp

Khi ứng dụng cần credential, ưu tiên mount Secret vào đúng container cần dùng, tại đúng đường dẫn và với quyền filesystem phù hợp. Không đưa Secret vào mọi container trong Pod nếu sidecar hoặc init container không cần nó.

Ví dụ:

```yaml
spec:
  containers:
    - name: api
      image: example/payment-api:1.0
      volumeMounts:
        - name: db-credentials
          mountPath: /var/run/db-credentials
          readOnly: true
  volumes:
    - name: db-credentials
      secret:
        secretName: payment-db
        defaultMode: 0440
```

`defaultMode` đặt quyền file cho nội dung được mount; cần kiểm tra UID/GID và `fsGroup` nếu ứng dụng cần đọc file dưới user không phải root. Không giả định rằng `readOnly: true` làm nội dung trở nên bí mật trước mọi tiến trình trong cùng container. Bất kỳ process nào có quyền đọc file đều có thể lấy credential.

Biến môi trường cũng có thể dùng để cấp Secret, nhưng giá trị có thể xuất hiện trong môi trường của tiến trình con, dump chẩn đoán hoặc công cụ kiểm tra process. Chọn file mount hay environment theo khả năng ứng dụng, mô hình threat và cách quản lý log; không có một cách duy nhất phù hợp cho mọi trường hợp.

## 6. Least privilege trong thiết kế workload

Để giảm quyền một cách có hệ thống, thực hiện các bước:

1. **Liệt kê thao tác thật sự cần:** ứng dụng cần gọi Kubernetes API hay chỉ cần kết nối Service? Nó cần đọc một ConfigMap, ghi status hay quản lý Pod?
2. **Tách workload theo trách nhiệm:** API, worker, migration job và controller thường cần quyền khác nhau. Không dùng chung một ServiceAccount nếu quyền khác nhau.
3. **Tắt credential mặc định không cần:** đặt `automountServiceAccountToken: false` khi Pod không cần token API.
4. **Chọn scope nhỏ nhất:** ưu tiên Role/RoleBinding trong một namespace; chỉ dùng ClusterRole/ClusterRoleBinding khi có yêu cầu cụ thể.
5. **Giới hạn resource và verb:** không dùng wildcard; tránh quyền đọc Secret hoặc thực thi trong Pod nếu không cần.
6. **Dùng credential ngắn hạn và có audience:** ưu tiên projected token/workload identity thay khóa tĩnh dài hạn.
7. **Giới hạn nơi credential xuất hiện:** mount vào container cần dùng, tránh log và tránh đưa vào image.
8. **Kiểm thử quyền thực tế:** dùng `kubectl auth can-i` hoặc audit log để xác nhận quyền cho phép và từ chối.
9. **Rà soát định kỳ:** loại bỏ ServiceAccount, RoleBinding, Secret và credential không còn được workload sử dụng.

## 7. Kiểm tra quyền trước khi triển khai

### 7.1. Dùng `kubectl auth can-i`

Có thể kiểm tra quyền của một ServiceAccount bằng impersonation:

```bash
kubectl auth can-i get configmaps \
  --as=system:serviceaccount:payments:payment-api \
  -n payments

kubectl auth can-i list secrets \
  --as=system:serviceaccount:payments:payment-api \
  -n payments

kubectl auth can-i create deployments \
  --as=system:serviceaccount:payments:payment-api \
  -n payments
```

Lệnh đầu có thể trả `yes` nếu Role ví dụ đã được bind. Hai lệnh sau nên trả `no` nếu ServiceAccount không có binding khác cấp các quyền đó. Người chạy `kubectl auth can-i --as` cần có quyền impersonate subject tương ứng; nếu không, hãy nhờ người quản trị có quyền phù hợp thực hiện kiểm tra.

Có thể kiểm tra danh tính hiện tại của Pod bằng cách xem `serviceAccountName` trong Pod spec. Tránh in token ra terminal để xác minh; dùng API kiểm tra quyền thay vì đọc nội dung bearer token.

### 7.2. Rà soát RoleBinding và ClusterRoleBinding

```bash
kubectl get serviceaccounts -n payments
kubectl get roles,rolebindings -n payments
kubectl get clusterroles,clusterrolebindings
kubectl describe role read-payment-settings -n payments
kubectl describe rolebinding payment-api-read-settings -n payments
```

Khi điều tra một ServiceAccount, cần tìm tất cả RoleBinding trong namespace và ClusterRoleBinding có subject trỏ tới SA đó. Chỉ đọc Role mà bỏ qua binding khác có thể dẫn tới kết luận sai về quyền thực tế.

### 7.3. Kiểm tra quyền của Pod và container

```bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

Kiểm tra `serviceAccountName`, `automountServiceAccountToken`, volume projected token, Secret volume, `env`/`envFrom` và container nào được mount credential. Không chia sẻ output nếu có thể lộ Secret hoặc thông tin nhạy cảm.

## 8. Các tình huống lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Ứng dụng nhận `401 Unauthorized` khi gọi Kubernetes API | Token không được mount, token hết hạn, audience sai hoặc token không được xác minh | Kiểm tra ServiceAccount, projected token, audience và cách client đọc token mới |
| Ứng dụng nhận `403 Forbidden` | Danh tính đã xác thực nhưng RBAC không cho phép thao tác | Kiểm tra Role/ClusterRole, binding, namespace, apiGroup, resource và verb |
| Pod không có token ở đường dẫn mặc định | `automountServiceAccountToken: false` được đặt ở Pod hoặc ServiceAccount | Nếu API access thực sự cần, cấp projected token tường minh với audience và quyền giới hạn |
| Pod có quyền rộng ngoài dự kiến | Dùng chung ServiceAccount hoặc có ClusterRoleBinding khác cấp quyền | Rà soát toàn bộ bindings và tách ServiceAccount theo workload |
| Workload truy cập được Secret không liên quan | RBAC cho `get/list/watch secrets` quá rộng hoặc Secret được mount vào Pod | Thu hẹp RBAC, loại mount dư thừa và rà soát credential đã lộ |
| Cloud API trả lỗi access denied | Trust policy hoặc quyền cloud của workload identity sai | Kiểm tra issuer, subject, audience và policy trên tài nguyên đích |
| Image pull thất bại nhưng ứng dụng không chạy tới bước xác thực | `imagePullSecrets` thiếu, sai hoặc không có quyền registry | Kiểm tra pull secret/credential provider và quyền kéo image |
| `kubectl auth can-i --as` bị từ chối | Người kiểm tra không có quyền impersonate | Dùng tài khoản quản trị được ủy quyền để thực hiện kiểm tra |

Phân biệt `401` và `403`: `401` thường chỉ ra vấn đề xác thực hoặc credential; `403` thường chỉ ra danh tính đã được nhận diện nhưng không có quyền cho hành động đó. Hệ thống đích có thể dùng cách phản hồi khác, nên cần đối chiếu log của API server hoặc dịch vụ đích.

## 9. Những lỗi thiết kế cần tránh

- **Dùng ServiceAccount `default` cho mọi ứng dụng.** Quyền của nhiều workload bị gắn chung, khó thu hẹp và audit.
- **Tự động mount token vào mọi Pod.** Token trở thành credential không cần thiết đối với ứng dụng không gọi Kubernetes API.
- **Dùng ClusterRoleBinding vì tiện.** Một binding phạm vi cluster có thể cấp quyền rộng hơn nhiều so với namespace mà workload cần.
- **Cấp `cluster-admin` cho ứng dụng để sửa một tài nguyên.** Hãy tạo Role chỉ chứa resource và verb cần thiết.
- **Dùng wildcard trong RBAC.** Quyền có thể tự mở rộng khi API thêm tài nguyên hoặc verb mới.
- **Cho workload quyền đọc mọi Secret.** Một lỗi trong ứng dụng có thể làm lộ credential của các dịch vụ khác trong namespace.
- **Lưu cloud key dài hạn trong image hoặc ConfigMap.** Image và cấu hình có thể bị sao chép, lưu cache hoặc commit vào repository.
- **Dùng node role thay workload identity.** Một Pod có thể tiếp cận quyền cloud rộng của node nếu metadata endpoint không được bảo vệ.
- **Không kiểm tra quyền hiệu lực từ tất cả bindings.** Một Role hẹp không làm mất quyền rộng được cấp từ binding khác.
- **Coi `runAsNonRoot` là thay thế RBAC.** Quyền filesystem của Linux và quyền Kubernetes API là hai lớp kiểm soát riêng.

## 10. Ví dụ tổng hợp: API và worker có quyền khác nhau

Một hệ thống thanh toán có API nhận request và worker xử lý tác vụ nền. API chỉ cần đọc một ConfigMap để lấy tham số hoạt động; worker cần truy cập hàng đợi và database nhưng không cần gọi Kubernetes API. Có thể thiết kế như sau:

| Thành phần | ServiceAccount | Kubernetes API token | Quyền cần có |
| --- | --- | --- | --- |
| Payment API | `payment-api` | Không tự động mount nếu chỉ đọc ConfigMap qua volume | Không cần RBAC cho ConfigMap nếu dùng volume mount |
| Payment worker | `payment-worker` | Tắt automount nếu không gọi Kubernetes API | Không cần RBAC; credential queue/database cấp riêng |
| Migration Job | `payment-migrator` | Chỉ cấp nếu job cần đọc API resource | Credential database có quyền migration trong thời gian chạy job |
| Deployment controller/operator | ServiceAccount riêng | Có token | Chỉ các quyền quản lý tài nguyên thuộc trách nhiệm controller |

API và worker không nên dùng chung một database admin account hoặc ServiceAccount nếu nhu cầu khác nhau. Nếu worker chỉ cần đọc/ghi một schema, credential database cũng nên giới hạn trong schema và thao tác đó. Kubernetes RBAC không thay thế quyền database.

## 11. Quy trình cấp và thu hồi credential

Khi một workload cần credential mới, hãy xác định rõ chủ sở hữu, mục đích, scope, thời hạn và cách thu hồi:

1. Xác định hệ thống đích và thao tác tối thiểu workload cần thực hiện.
2. Chọn danh tính phù hợp: ServiceAccount, workload identity, database user hoặc OAuth client.
3. Cấp quyền ở hệ thống đích theo scope nhỏ nhất; tránh cấp quyền quản trị mặc định.
4. Cung cấp credential qua projected token, Secret manager hoặc Secret mount theo thiết kế.
5. Kiểm tra workload có nhận đúng danh tính và chỉ thực hiện được thao tác được phép.
6. Ghi nhận chủ sở hữu và quy trình rotation/expiry.
7. Khi workload bị loại bỏ hoặc chuyển trách nhiệm, thu hồi binding và credential liên quan.
8. Kiểm tra audit log để xác nhận credential cũ không còn được sử dụng.

Khi credential bị lộ, cần coi nó là đã bị xâm phạm: thu hồi hoặc rotate, tìm các lần sử dụng bất thường, kiểm tra phạm vi quyền và xác minh workload đang dùng credential mới. Chỉ xóa Secret khỏi manifest không làm credential cũ mất hiệu lực ở hệ thống đích.

## 12. Bài thực hành

### Bài 1: Tắt automount token

Tạo Pod lab dùng ServiceAccount riêng với `automountServiceAccountToken: false`. Kiểm tra Pod không có token ở đường dẫn mặc định. Thử gọi Kubernetes API từ Pod và ghi nhận kết quả.

Trả lời: Vì sao Pod không thể dùng client tự dò token? Khi nào nên cấp projected token tường minh?

### Bài 2: Tạo Role giới hạn

Tạo Role chỉ cho phép `get` một ConfigMap cụ thể trong namespace lab, sau đó bind vào ServiceAccount của Pod. Dùng `kubectl auth can-i` kiểm tra quyền đọc ConfigMap được phép và quyền list Secret bị từ chối.

Trả lời: Sự khác biệt giữa Role và ClusterRole là gì? RoleBinding giới hạn phạm vi quyền ra sao?

### Bài 3: So sánh ServiceAccount dùng chung và riêng

Trong namespace thử nghiệm, tạo hai workload có nhiệm vụ khác nhau. Ban đầu dùng chung một ServiceAccount, sau đó tách thành hai SA và hai RoleBinding. So sánh khả năng audit và tác động khi một workload bị xâm nhập.

### Bài 4: Thiết kế workload identity

Vẽ luồng từ Pod tới identity provider và dịch vụ cloud. Ghi rõ issuer, subject, audience, scope quyền cloud và thời điểm token/credential hết hạn. Không dùng khóa truy cập thật trong bài lab.

## 13. Checklist trước khi cấp danh tính

- [ ] Workload có thực sự cần gọi Kubernetes API không?
- [ ] Nếu không cần, đã tắt `automountServiceAccountToken` chưa?
- [ ] Mỗi workload có ServiceAccount riêng theo chức năng chưa?
- [ ] Token có thời hạn và audience phù hợp không?
- [ ] RBAC có dùng Role/RoleBinding trong namespace khi có thể không?
- [ ] Resource và verb đã được giới hạn; có wildcard hoặc quyền quản trị dư thừa không?
- [ ] Có binding khác cấp thêm quyền cho cùng ServiceAccount không?
- [ ] Workload có quyền đọc Secret không cần thiết hoặc mount credential vào container dư thừa không?
- [ ] Cloud access dùng workload identity thay khóa tĩnh khi nền tảng hỗ trợ chưa?
- [ ] Database, queue và SaaS credential có scope riêng và quy trình rotation không?
- [ ] ImagePullSecrets có được tách khỏi credential runtime của ứng dụng không?
- [ ] Có cách kiểm tra quyền hiệu lực và audit hành động của danh tính không?
- [ ] Có quy trình thu hồi khi workload bị xóa hoặc credential bị lộ không?

Người học nắm vững chủ đề khi có thể xác định workload nào cần ServiceAccount token, tắt tự động mount khi không cần, tạo Role/RoleBinding với scope nhỏ nhất và chọn credential phù hợp cho từng dịch vụ đích. Mục tiêu là giới hạn tác động khi một workload gặp sự cố, đồng thời giúp danh tính và quyền truy cập có thể kiểm tra, xoay vòng và thu hồi rõ ràng.
