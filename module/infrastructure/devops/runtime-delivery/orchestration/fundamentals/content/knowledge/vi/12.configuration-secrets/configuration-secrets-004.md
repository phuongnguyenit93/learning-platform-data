# Giới hạn quyền truy cập và phạm vi sử dụng bí mật

## 1. Vì sao Secret cần được bảo vệ theo cả quyền truy cập và phạm vi sử dụng?

Ứng dụng chạy trên cluster thường cần thông tin nhạy cảm để kết nối cơ sở dữ liệu, gọi API bên ngoài, xác thực với registry hoặc mã hóa kết nối. Những thông tin này có thể gồm mật khẩu, token, private key và chứng chỉ. Nếu lưu chúng trong image, manifest công khai, biến môi trường của pipeline hoặc log, bí mật có thể bị lộ cho người không cần sử dụng.

Kubernetes cung cấp tài nguyên **Secret** để lưu và cung cấp dữ liệu nhạy cảm cho workload. Tuy nhiên, việc tạo một Secret không tự động làm dữ liệu an toàn. Cần kiểm soát đồng thời:

- **Ai được phép truy cập:** người dùng, nhóm, ServiceAccount hoặc controller nào có thể đọc, tạo, sửa hay xóa Secret.
- **Secret được dùng ở đâu:** namespace, Pod, container, ServiceAccount và ứng dụng nào thực sự cần dữ liệu.
- **Dữ liệu được bảo vệ thế nào:** mã hóa khi lưu, truyền qua kênh an toàn, quản lý vòng đời và xoay vòng credential.
- **Hoạt động truy cập có được theo dõi không:** audit log, phát hiện truy cập bất thường và quy trình thu hồi quyền.

Mục tiêu là áp dụng nguyên tắc đặc quyền tối thiểu (*least privilege*): mỗi principal chỉ nhận đúng quyền cần thiết, trên đúng tài nguyên và trong khoảng thời gian cần thiết. Một ứng dụng chỉ cần mật khẩu đọc dữ liệu không nên được cấp quyền quản trị toàn bộ Secret trong cluster.

## 2. Secret trong Kubernetes lưu trữ điều gì?

Secret là tài nguyên API thuộc nhóm `v1`, được lưu trong namespace. Dữ liệu thường nằm trong trường `data` dưới dạng Base64; trường `stringData` cho phép gửi giá trị dạng chuỗi khi tạo hoặc cập nhật, sau đó API server chuyển thành `data` khi lưu.

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-db-credentials
  namespace: production
type: Opaque
stringData:
  username: orders_reader
  password: REPLACE_WITH_SECRET_VALUE
```

Ví dụ chỉ minh họa cấu trúc. Giá trị `REPLACE_WITH_SECRET_VALUE` phải được thay bằng credential được cấp qua quy trình an toàn; không dùng mật khẩu thật trong file manifest lưu ở Git.

### 2.1. Base64 không phải mã hóa bảo mật

Base64 chỉ là cách biểu diễn dữ liệu để truyền trong YAML hoặc JSON. Người có nội dung Secret có thể giải mã Base64 mà không cần khóa bí mật. Vì vậy, không được xem việc giá trị trong `data` trông như chuỗi khó đọc là một biện pháp bảo vệ.

Mức bảo vệ của Secret phụ thuộc vào quyền truy cập API, cấu hình mã hóa dữ liệu tại nơi lưu, bảo mật etcd, kênh truyền, quyền trên node và cách workload sử dụng dữ liệu. Nếu người dùng có quyền đọc Secret, Base64 không ngăn họ lấy giá trị gốc.

### 2.2. Các loại Secret phổ biến

| Type | Mục đích | Ví dụ dữ liệu |
| --- | --- | --- |
| `Opaque` | Dữ liệu tùy ý do ứng dụng định nghĩa | Username, password, token |
| `kubernetes.io/tls` | Chứng chỉ TLS và private key | `tls.crt`, `tls.key` |
| `kubernetes.io/dockerconfigjson` | Thông tin xác thực image registry | `.dockerconfigjson` |
| `kubernetes.io/basic-auth` | Credential kiểu basic authentication | `username`, `password` |
| `kubernetes.io/ssh-auth` | Thông tin xác thực SSH | `ssh-privatekey` |
| `kubernetes.io/service-account-token` | Token gắn với ServiceAccount theo cơ chế legacy | `token`, thông tin CA và namespace |

Với Pod hiện đại, nên ưu tiên token ServiceAccount được cấp phát và mount tự động có thời hạn thông qua projected volume/TokenRequest. Không nên tự tạo token Secret dài hạn theo kiểu legacy nếu không có yêu cầu tương thích rõ ràng.

### 2.3. Secret có thể được đặt bất biến

Secret hỗ trợ `immutable: true`. Khi đã đặt bất biến, trường `data` không thể được chỉnh sửa; muốn thay đổi nội dung cần tạo Secret mới và cập nhật workload tham chiếu. Metadata vẫn có thể được quản lý theo các quy tắc API. Tính bất biến giảm nguy cơ dữ liệu bị sửa ngoài ý muốn, nhưng không ngăn người có quyền xóa Secret hoặc tạo tài nguyên thay thế cùng tên sau khi xóa.

## 3. Namespace giới hạn phạm vi tên và quyền quản lý

Secret là tài nguyên namespaced. Hai Secret có thể cùng tên nếu nằm trong hai namespace khác nhau, ví dụ:

```text
production/orders-db-credentials
staging/orders-db-credentials
```

Pod chỉ tham chiếu Secret trong cùng namespace của Pod. Một Pod ở namespace `production` không thể trực tiếp tham chiếu Secret ở namespace `staging` bằng trường `secretKeyRef` hoặc `volumes[].secret`. Nếu nhiều namespace cần cùng một credential, cần có quy trình phân phối có kiểm soát hoặc dùng hệ thống secret manager bên ngoài.

Namespace giúp tách phạm vi đặt tên, áp dụng RBAC, quota và một số chính sách. Tuy nhiên, namespace tự nó không phải ranh giới bảo mật tuyệt đối. Người có quyền cluster-wide, quyền tạo hoặc sửa Pod/Deployment tùy ý trong namespace có thể tạo workload tham chiếu Secret rồi đọc dữ liệu qua volume hoặc environment variable, ngay cả khi principal đó không có quyền `get secrets` trực tiếp. Người có quyền truy cập node cũng có thể có cách lấy dữ liệu mà workload được phép đọc. Cần kết hợp RBAC, admission policy, NetworkPolicy, bảo vệ node và mã hóa dữ liệu.

### 3.1. Tổ chức Secret theo ứng dụng và môi trường

Một cách tổ chức thường gặp là tách namespace theo môi trường hoặc nhóm ứng dụng:

| Namespace | Secret ví dụ | Workload được phép dùng |
| --- | --- | --- |
| `development` | `orders-db-credentials` | API và worker môi trường development |
| `staging` | `orders-db-credentials` | API và worker môi trường staging |
| `production` | `orders-db-credentials` | Chỉ workload production cần credential |

Không nên sao chép một credential production sang môi trường development chỉ để tiện kiểm thử. Mỗi môi trường nên có credential và quyền truy cập riêng; nếu một môi trường thử nghiệm bị xâm nhập, phạm vi ảnh hưởng sẽ được giới hạn hơn.

## 4. RBAC: giới hạn ai có thể đọc hoặc thay đổi Secret

Kubernetes Role-Based Access Control (RBAC) quyết định principal nào được thực hiện verb nào trên resource nào trong phạm vi namespace hoặc cluster.

Các thành phần cơ bản:

- **Role:** tập quyền trong một namespace.
- **ClusterRole:** tập quyền có phạm vi cluster hoặc có thể được bind vào namespace.
- **RoleBinding:** gắn Role hoặc ClusterRole cho user, group hoặc ServiceAccount trong một namespace.
- **ClusterRoleBinding:** gắn ClusterRole trên phạm vi cluster.

Đối với Secret, các verb quan trọng gồm `get`, `list`, `watch`, `create`, `update`, `patch` và `delete`. Cấp quyền đọc không phải lúc nào cũng chỉ là cấp `get`:

- `get` cho phép đọc một đối tượng Secret cụ thể nếu principal có thể truy cập tên đối tượng.
- `list` trả về danh sách đối tượng; nội dung dữ liệu Secret trong kết quả có thể bị lộ.
- `watch` cho phép theo dõi thay đổi đối tượng và có thể nhận nội dung tài nguyên qua sự kiện.
- `create`, `update` và `patch` cho phép tạo hoặc thay đổi credential mà workload có thể đang sử dụng.
- `delete` có thể làm gián đoạn workload hoặc kích hoạt quy trình tạo lại Secret.

Vì vậy, không cấp `list` hoặc `watch` chỉ vì một ứng dụng cần đọc một Secret. Nếu ứng dụng chỉ cần một Secret tên cố định, hãy giới hạn bằng `resourceNames` khi API và verb hỗ trợ.

### 4.1. Ví dụ: chỉ cho một ServiceAccount đọc một Secret cụ thể

Giả sử Pod `orders-api` trong namespace `production` cần đọc Secret `orders-db-credentials`. Ta tạo ServiceAccount riêng và một Role chỉ cho phép `get` Secret có tên đó.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: production
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-orders-db-credentials
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-db-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-read-db-credentials
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-orders-db-credentials
```

RoleBinding trên giới hạn quyền cho ServiceAccount `orders-api` trong namespace `production`. `resourceNames` thu hẹp quyền `get` vào đúng Secret. Nếu một client cần `list` hoặc `watch`, việc giới hạn theo `resourceNames` có yêu cầu đặc biệt về field selector và không phải cách thay thế đơn giản cho quyền đọc theo tên; hãy tránh cấp các verb đó nếu không thực sự cần.

Nếu ServiceAccount này được dùng bởi tiến trình gọi Kubernetes API, token phải được cung cấp cho Pod; ví dụ trên giữ hành vi mount mặc định. Nếu ứng dụng chỉ nhận credential qua Secret volume hoặc environment variable và không cần gọi API server, có thể đặt `automountServiceAccountToken: false` ở ServiceAccount hoặc Pod để giảm credential không cần thiết. Nếu tắt automount nhưng ứng dụng vẫn cần API, hãy cấu hình projected service account token có chủ đích và cấp quyền RBAC tương ứng.

### 4.2. Tránh cấp quyền đọc toàn bộ Secret

Role sau đây rộng hơn nhiều:

```yaml
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list", "watch"]
```

Principal có các quyền này trong namespace có thể đọc dữ liệu của nhiều Secret trong phạm vi đó. Chỉ dùng khi một controller thực sự phải theo dõi toàn bộ Secret theo thiết kế và đã được bảo vệ tương ứng. Không gán Role rộng này cho mọi ServiceAccount của ứng dụng.

### 4.3. Kiểm tra quyền hiệu lực

Có thể dùng `kubectl auth can-i` để kiểm tra một principal có quyền thực hiện hành động hay không:

```bash
# Kiểm tra ServiceAccount có được đọc Secret được chỉ định không
kubectl auth can-i get secret/orders-db-credentials \
  --as=system:serviceaccount:production:orders-api \
  -n production

# Kiểm tra ServiceAccount có được liệt kê mọi Secret không
kubectl auth can-i list secrets \
  --as=system:serviceaccount:production:orders-api \
  -n production
```

Kết quả mong muốn trong ví dụ là `yes` cho lệnh `get` và `no` cho lệnh `list`. Cần bảo đảm người chạy lệnh có quyền impersonate principal được kiểm tra; nếu không, kết quả có thể bị từ chối do thiếu quyền impersonation.

## 5. ServiceAccount và danh tính của workload

Pod có thể sử dụng ServiceAccount để xác định danh tính khi gọi Kubernetes API hoặc các hệ thống tích hợp. Nếu không chỉ định, Pod thường dùng ServiceAccount `default` trong namespace. Dùng chung `default` cho mọi ứng dụng khiến quyền khó phân tách và làm tăng phạm vi ảnh hưởng nếu một workload bị xâm nhập.

Nên tạo ServiceAccount riêng cho từng ứng dụng hoặc nhóm workload có cùng nhu cầu quyền. Gắn ServiceAccount vào Pod template:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      serviceAccountName: orders-api
      automountServiceAccountToken: false
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
```

Khi `automountServiceAccountToken` bị tắt, Pod không tự nhận token API theo cách mount mặc định. Ứng dụng vẫn có thể sử dụng Secret được khai báo riêng trong Pod spec nếu quyền và namespace cho phép. Nếu cần truy cập API server, hãy bật token có chủ đích hoặc cấu hình projected service account token với audience và thời hạn phù hợp.

### 5.1. Token ServiceAccount hiện đại

Kubernetes hiện đại sử dụng TokenRequest API để cấp token ServiceAccount có thời hạn và audience xác định. Token được mount vào Pod qua projected volume và kubelet có thể tự làm mới trước khi hết hạn. Cơ chế này an toàn hơn việc tạo Secret token dài hạn rồi gắn thủ công.

Token ServiceAccount là credential để xác thực principal với API server; nó không tự quyết định principal có thể làm gì. RBAC vẫn quyết định quyền của ServiceAccount. Một token có thời hạn dài hay ngắn không thay thế việc cấp quyền tối thiểu.

## 6. Cung cấp Secret cho container mà không mở rộng quyền API

Nếu ứng dụng chỉ cần dùng credential khi chạy, thường có thể mount Secret vào Pod hoặc đưa một key cụ thể vào environment variable. Kubelet xử lý việc lấy Secret theo cơ chế của cluster; ứng dụng không nhất thiết cần quyền gọi API để đọc Secret.

### 6.1. Mount Secret dưới dạng volume

```yaml
spec:
  containers:
    - name: api
      image: registry.example.com/orders-api:1.4.0
      volumeMounts:
        - name: db-credentials
          mountPath: /var/run/secrets/orders-db
          readOnly: true
  volumes:
    - name: db-credentials
      secret:
        secretName: orders-db-credentials
        defaultMode: 0440
        items:
          - key: username
            path: username
          - key: password
            path: password
```

Ứng dụng đọc hai file `/var/run/secrets/orders-db/username` và `/var/run/secrets/orders-db/password`. Mount read-only giảm nguy cơ tiến trình vô tình ghi đè file trong container. Cần cấu hình UID/GID và quyền file phù hợp với người dùng chạy ứng dụng; không giả định mọi image đều chạy bằng root.

Khi một Secret mutable được cập nhật, nội dung volume được Kubernetes cập nhật theo cơ chế eventual consistency. Ứng dụng cần có khả năng đọc lại file hoặc reload credential. Nếu mount Secret qua `subPath`, nội dung file không tự được cập nhật khi Secret thay đổi.

### 6.2. Dùng một key làm environment variable

```yaml
spec:
  containers:
    - name: api
      image: registry.example.com/orders-api:1.4.0
      env:
        - name: DB_USERNAME
          valueFrom:
            secretKeyRef:
              name: orders-db-credentials
              key: username
        - name: DB_PASSWORD
          valueFrom:
            secretKeyRef:
              name: orders-db-credentials
              key: password
```

Environment variable dễ tích hợp với nhiều ứng dụng, nhưng giá trị được cố định vào môi trường tiến trình khi container khởi động. Khi Secret thay đổi, container đang chạy không tự nhận giá trị mới. Cần tạo lại Pod hoặc rollout workload để ứng dụng nhận credential mới.

Environment variable cũng có thể bị lộ qua dump môi trường, công cụ debug, crash report hoặc log nếu ứng dụng vô tình in toàn bộ environment. Nếu cần reload an toàn, mount Secret volume và đọc file thường thuận lợi hơn, miễn là ứng dụng hỗ trợ reload.

### 6.3. Chỉ cung cấp đúng phần dữ liệu cần thiết

Nếu Secret có nhiều key, hãy dùng `items` hoặc `secretKeyRef` để chỉ đưa những key cần thiết vào container. Không mount toàn bộ một Secret lớn vào mọi container nếu mỗi container chỉ cần một credential. Tách Secret theo mục đích và quyền sử dụng giúp giới hạn ảnh hưởng khi một container bị xâm nhập.

## 7. Bảo vệ Secret tại nơi lưu trữ và trên đường truyền

### 7.1. Mã hóa dữ liệu tại rest

Secret được lưu trong etcd. Trong cấu hình mặc định, dữ liệu Secret không nhất thiết được mã hóa tại rest. Base64 trong API object không thay thế mã hóa. Với cluster production, cần cấu hình encryption at rest cho tài nguyên Secret, sử dụng provider phù hợp và quản lý khóa mã hóa an toàn.

Một số môi trường dùng encryption provider tích hợp với Kubernetes; môi trường khác tích hợp KMS bên ngoài. Khi cấu hình, cần xác định:

- Provider và thuật toán mã hóa được sử dụng.
- Khóa mã hóa được tạo, lưu và truy cập bởi ai.
- Quy trình rotate khóa và mã hóa lại dữ liệu hiện có.
- Khả năng khôi phục khi KMS hoặc hệ thống quản lý khóa tạm thời không khả dụng.
- Backup etcd có chứa dữ liệu nhạy cảm hay không và cách bảo vệ backup.

Bật encryption at rest không tự mã hóa các bản backup cũ. Cần kiểm tra quy trình backup, quyền truy cập file backup và quy trình phục hồi tương ứng.

### 7.2. Bảo vệ kênh truyền và quyền trên node

Kubernetes API nên được truy cập qua TLS và xác thực phù hợp. Quyền truy cập etcd cần giới hạn cho control plane và hệ thống backup được phép. Trên node, quyền root hoặc quyền truy cập runtime có thể cho phép đọc dữ liệu đã mount vào container; do đó cần bảo vệ node, hạn chế privileged container, tránh hostPath không cần thiết và kiểm soát quyền exec vào Pod.

Secret volume thường được kubelet cung cấp cho Pod dưới dạng file trên node. Người có quyền quản trị node hoặc quyền thực thi đủ mạnh trong Pod có thể lấy dữ liệu mà workload sử dụng. Vì vậy, RBAC Kubernetes chỉ là một lớp trong mô hình bảo vệ; bảo mật node và quyền vận hành cũng quan trọng.

### 7.3. Tránh đưa Secret vào nơi không phù hợp

Không nên:

- Commit password, token hoặc private key vào Git, kể cả repository private.
- Đưa credential vào Dockerfile, image layer hoặc build argument có thể lưu trong metadata/log.
- In giá trị Secret ra stdout/stderr, exception, trace hoặc audit message.
- Đặt credential trong command-line argument nếu có thể xuất hiện trong process listing hoặc log.
- Chia sẻ một credential duy nhất giữa development, staging và production.
- Cấp quyền `get/list/watch secrets` cho tài khoản chỉ cần dùng một Secret.

Nếu Secret đã bị commit hoặc ghi vào log, xóa dòng đó khỏi repository không làm credential cũ mất hiệu lực. Cần thu hồi hoặc rotate credential, kiểm tra lịch sử truy cập và xử lý các bản sao đã phát tán.

## 8. Quản lý Secret bên ngoài cluster

Với hệ thống production hoặc tổ chức có nhiều cluster, có thể dùng secret manager bên ngoài như một kho lưu trữ trung tâm. Kubernetes workload lấy credential thông qua CSI driver, External Secrets Operator hoặc cơ chế tích hợp của nền tảng.

Hai mô hình thường gặp:

| Mô hình | Cách hoạt động | Điểm cần lưu ý |
| --- | --- | --- |
| Đồng bộ thành Kubernetes Secret | Controller đọc secret manager bên ngoài rồi tạo/cập nhật Secret trong namespace | Credential vẫn tồn tại trong Kubernetes API và etcd; cần RBAC và encryption at rest |
| Mount trực tiếp qua Secrets Store CSI Driver | Pod mount dữ liệu từ secret provider vào filesystem qua CSI volume | Cần bảo vệ provider identity, node plugin, rotation và quyền truy cập file |

External secret manager giúp tập trung rotation, audit và quyền truy cập. Tuy nhiên, nó không tự loại bỏ rủi ro: workload vẫn cần danh tính để xác thực với provider; quyền provider phải giới hạn theo ứng dụng và môi trường. Nếu controller đồng bộ dữ liệu về Kubernetes Secret, cần bảo vệ bản sao trong etcd như mọi Secret khác.

### 8.1. Dùng danh tính workload thay cho credential tĩnh

Khi nền tảng hỗ trợ, nên dùng workload identity hoặc cơ chế federation để Pod nhận danh tính ngắn hạn từ cloud/secret provider. Cách này giảm nhu cầu lưu một access key dài hạn trong Kubernetes Secret.

Quyền của workload identity nên được giới hạn theo namespace, ServiceAccount, audience, cluster hoặc thuộc tính workload phù hợp. Nếu nhiều ứng dụng dùng chung một ServiceAccount hoặc identity, phạm vi ảnh hưởng khi một ứng dụng bị xâm nhập sẽ lớn hơn.

## 9. Rotation và thu hồi bí mật

Credential có thể bị lộ, hết hạn hoặc cần thay đổi theo chính sách. Rotation là quá trình thay giá trị cũ bằng giá trị mới mà ứng dụng vẫn duy trì hoạt động. Một quy trình tốt cần phối hợp hệ thống cấp credential, Secret store, Kubernetes và ứng dụng.

Một chu trình rotation thường gồm:

1. Tạo credential mới ở hệ thống đích, có thể cho phép credential cũ và mới cùng hợp lệ trong một khoảng chuyển tiếp.
2. Cập nhật Secret hoặc secret manager bằng giá trị mới.
3. Đảm bảo Pod nhận được giá trị mới: reload volume, restart container hoặc rollout theo cơ chế ứng dụng hỗ trợ.
4. Kiểm tra kết nối và xác thực bằng credential mới.
5. Thu hồi credential cũ sau khi các client đã chuyển đổi.
6. Theo dõi lỗi xác thực, kết nối và các lần sử dụng credential cũ còn sót.

Không nên thu hồi credential cũ ngay sau khi ghi Secret mới nếu Pod vẫn đang dùng environment variable cũ hoặc ứng dụng chưa reload file. Điều này có thể làm request đang chạy hoặc workload chưa rollout bị lỗi.

### 9.1. Secret volume và environment variable khi rotation

| Cách cung cấp | Khi Secret thay đổi | Việc ứng dụng cần làm |
| --- | --- | --- |
| Secret volume thông thường | File được cập nhật sau một khoảng trễ theo cơ chế kubelet | Đọc lại file hoặc reload cấu hình |
| Secret volume qua `subPath` | File mount không tự cập nhật | Tạo lại Pod hoặc thay đổi cách mount |
| `secretKeyRef` thành environment variable | Environment của tiến trình không đổi | Restart/rollout Pod để nhận giá trị mới |
| Secret manager qua CSI | Phụ thuộc driver/provider và cấu hình rotation | Theo dõi cập nhật mount và reload theo hướng dẫn của driver |

Ứng dụng cần xử lý credential rotation như một thay đổi runtime. Với connection pool, có thể cần tạo kết nối mới, đóng kết nối cũ theo thời gian và tránh làm rơi request đang xử lý.

## 10. Audit và giám sát truy cập Secret

Audit log của Kubernetes API có thể ghi nhận principal nào thực hiện hành động trên tài nguyên Secret, vào thời điểm nào và từ nguồn nào. Cần cấu hình audit policy phù hợp để theo dõi các hành động nhạy cảm như `get`, `list`, `watch`, `create`, `update`, `patch` và `delete` trên Secrets.

Khi thiết kế audit, cần cân nhắc mức độ ghi chi tiết. Không nên đưa nội dung request/response chứa dữ liệu Secret vào hệ thống log nếu không cần thiết. Mục tiêu là ghi nhận ai đã truy cập tài nguyên và hành động gì, đồng thời bảo vệ chính hệ thống audit khỏi truy cập trái phép.

Các hoạt động nên được cảnh báo hoặc rà soát:

- Principal mới được cấp quyền đọc nhiều Secret.
- ServiceAccount ứng dụng thực hiện `list` hoặc `watch` toàn bộ Secret trong namespace.
- Người dùng hoặc workload truy cập Secret ngoài phạm vi công việc.
- Secret production bị sửa hoặc xóa ngoài cửa sổ thay đổi.
- Tạo Pod mới gắn Secret nhạy cảm hoặc thay đổi ServiceAccount của workload.
- Truy cập node, exec vào container hoặc thay đổi RBAC bất thường.

## 11. Ví dụ: giới hạn Secret cho API và worker

Giả sử hệ thống `orders` có hai workload:

- `orders-api` chỉ cần credential đọc cơ sở dữ liệu.
- `orders-worker` cần credential riêng để ghi kết quả vào một dịch vụ xử lý nền.

Không nên cấp một Secret tổng hợp chứa cả hai credential cho cả hai workload. Thay vào đó, tạo hai Secret và hai ServiceAccount, mỗi Role chỉ cho phép đọc Secret tương ứng. Các workload dùng Secret qua volume hoặc key reference, không cần quyền gọi API để đọc các Secret khác.

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: orders-api-db
  namespace: production
type: Opaque
stringData:
  username: orders_reader
  password: REPLACE_WITH_API_DB_PASSWORD
---
apiVersion: v1
kind: Secret
metadata:
  name: orders-worker-token
  namespace: production
type: Opaque
stringData:
  token: REPLACE_WITH_WORKER_TOKEN
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-api
  namespace: production
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-worker
  namespace: production
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-api-secret-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-api-db"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-api-secret-reader
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-api
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-api-secret-reader
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-worker-secret-reader
  namespace: production
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["orders-worker-token"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-worker-secret-reader
  namespace: production
subjects:
  - kind: ServiceAccount
    name: orders-worker
    namespace: production
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-worker-secret-reader
```

Đây là ví dụ minh họa nguyên tắc tách quyền cho trường hợp tiến trình trong Pod gọi Kubernetes API để đọc Secret theo tên; các ServiceAccount giữ hành vi mount token mặc định để có thể xác thực với API server. Nếu Pod chỉ mount Secret qua Pod spec, kubelet thực hiện việc cung cấp dữ liệu và ứng dụng thường không cần Role `get` Secret. Trong trường hợp đó, hãy bỏ Role/RoleBinding và đặt `automountServiceAccountToken: false` ở ServiceAccount hoặc Pod nếu không cần gọi Kubernetes API; vẫn có thể giữ ServiceAccount riêng để phân tách danh tính workload.

## 12. Quy trình kiểm tra quyền và phạm vi sử dụng

Khi triển khai một Secret mới, có thể rà soát theo trình tự:

1. **Xác định dữ liệu:** Secret chứa credential nào, do hệ thống nào cấp và khi nào cần rotation?
2. **Xác định consumer:** Pod/container nào cần dữ liệu? Có sidecar hoặc init container nào thực sự cần không?
3. **Chọn phạm vi:** đặt Secret trong namespace của workload; tách môi trường và ứng dụng theo nhu cầu quản trị.
4. **Chọn cách cung cấp:** volume, environment variable, CSI driver hay secret manager; chọn cách hỗ trợ reload nếu cần rotation.
5. **Cấp quyền tối thiểu:** ServiceAccount riêng; Role chỉ có verb và resource cần thiết; dùng `resourceNames` khi phù hợp.
6. **Bảo vệ nơi lưu:** encryption at rest, backup, etcd, node và kênh truyền.
7. **Kiểm tra thực tế:** xác minh quyền được phép và bị từ chối; kiểm tra Pod chỉ nhận đúng key cần thiết.
8. **Theo dõi và thu hồi:** audit truy cập, xoay vòng, xóa credential cũ và loại bỏ quyền không còn cần.

Các lệnh hữu ích:

```bash
# Liệt kê tên Secret trong namespace, không hiển thị giá trị
kubectl get secrets -n production

# Xem metadata và type của một Secret
kubectl describe secret orders-api-db -n production

# Kiểm tra ServiceAccount có quyền get Secret theo tên không
kubectl auth can-i get secret/orders-api-db \
  --as=system:serviceaccount:production:orders-api \
  -n production

# Kiểm tra quyền list Secret
kubectl auth can-i list secrets \
  --as=system:serviceaccount:production:orders-api \
  -n production

# Xem Pod đang tham chiếu Secret nào trong spec
kubectl get pod <pod-name> -n production -o yaml
```

Tránh dùng `kubectl get secret -o yaml` trong terminal hoặc log chia sẻ nếu không cần thiết, vì kết quả có thể chứa dữ liệu Secret được biểu diễn bằng Base64. Khi cần kiểm tra nội dung, hãy thực hiện trong môi trường được kiểm soát và không lưu output vào log hoặc ticket công khai.

## 13. Những lỗi bảo mật thường gặp

| Lỗi | Rủi ro | Cách giảm thiểu |
| --- | --- | --- |
| Cho rằng Base64 là mã hóa | Credential có thể được giải mã trực tiếp | Dùng encryption at rest và kiểm soát RBAC |
| Dùng chung ServiceAccount `default` | Các workload thừa hưởng cùng phạm vi quyền | Tạo ServiceAccount riêng theo ứng dụng |
| Cấp `list`/`watch` Secret rộng | Principal có thể đọc nhiều credential | Chỉ cấp `get` theo `resourceNames` nếu đủ dùng |
| Đặt mọi credential trong một Secret | Container nhận dữ liệu vượt nhu cầu | Tách Secret theo consumer và mục đích |
| Lưu Secret trong Git hoặc image | Dữ liệu tồn tại trong lịch sử và artifact | Dùng secret manager, quy trình cấp phát an toàn và rotate nếu đã lộ |
| Tắt RBAC nhưng quên quyền node | Người có quyền node có thể đọc dữ liệu đã mount | Bảo vệ node, runtime và quyền exec |
| Dùng environment variable nhưng không rollout khi rotation | Pod tiếp tục dùng credential cũ | Thiết kế restart/reload và quy trình chuyển tiếp |
| Xóa Secret ngay sau khi cập nhật | Workload chưa nhận giá trị mới có thể lỗi | Xác minh rollout/reload rồi mới thu hồi credential cũ |
| Bật `automountServiceAccountToken` không cần thiết | Pod có credential truy cập API server | Tắt automount hoặc dùng projected token có chủ đích |
| Không audit thao tác nhạy cảm | Khó điều tra ai đã đọc hoặc sửa Secret | Bật audit policy, lưu log an toàn và cảnh báo bất thường |

## 14. Câu hỏi tự kiểm tra

1. Vì sao Base64 trong trường `data` của Secret không bảo vệ dữ liệu?
2. Namespace giới hạn phạm vi Secret như thế nào và vì sao không phải ranh giới bảo mật tuyệt đối?
3. `get`, `list` và `watch` Secret khác nhau ra sao về phạm vi dữ liệu có thể bị lộ?
4. `resourceNames` giúp thu hẹp quyền RBAC như thế nào?
5. Khi Pod chỉ mount Secret qua volume, ứng dụng có nhất thiết cần quyền `get secrets` không? Vì sao?
6. ServiceAccount riêng và `automountServiceAccountToken: false` giúp giảm rủi ro nào?
7. Secret volume, `subPath` và environment variable phản ứng khác nhau thế nào khi Secret được rotation?
8. Encryption at rest bảo vệ lớp nào và cần bổ sung biện pháp gì cho backup, node và audit?
9. Vì sao không nên thu hồi credential cũ trước khi xác minh workload đã nhận credential mới?

Secret chỉ là cơ chế cung cấp dữ liệu nhạy cảm cho workload. Mức an toàn thực tế đến từ việc giới hạn ai có thể đọc hoặc thay đổi Secret, giới hạn workload nào được nhận dữ liệu, bảo vệ nơi lưu và đường truyền, cùng quy trình rotation và audit. Khi mỗi ứng dụng có danh tính riêng và chỉ được dùng đúng credential cần thiết, sự cố ở một workload sẽ khó lan sang các ứng dụng và môi trường khác.
