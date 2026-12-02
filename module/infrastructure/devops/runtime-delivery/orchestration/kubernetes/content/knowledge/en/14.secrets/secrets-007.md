# Bảo vệ Secret bằng RBAC, mã hóa khi lưu trữ và kiểm soát bản sao lưu

Trong Kubernetes, một ứng dụng có thể cần mật khẩu cơ sở dữ liệu, khóa ký, chứng chỉ TLS hoặc token để gọi dịch vụ khác. **Secret** là đối tượng API dùng để quản lý những dữ liệu như vậy và cung cấp chúng cho workload. Nhưng việc dữ liệu được đặt trong đối tượng có tên “Secret” **không tự động có nghĩa dữ liệu đã được mã hóa toàn diện hoặc không thể bị đọc bởi tài khoản khác**.

Giả sử doanh nghiệp áp dụng RBAC để chỉ tài khoản vận hành được đọc Secret, đồng thời bật mã hóa Secret trong etcd. Sau đó, một tài khoản khác được cấp quyền tạo Pod trong cùng namespace và mount Secret vào container do họ điều khiển; hoặc một snapshot etcd được sao chép lên kho backup có quyền truy cập rộng, trong khi khóa giải mã nằm cùng bản sao. Những trường hợp này cho thấy **phải bảo vệ Secret theo toàn bộ đường đi của dữ liệu**, không chỉ một trường YAML.

Bài thuộc chương **Secret** trong lộ trình điều phối Kubernetes từ Pod, Deployment, Service tới networking, lưu trữ, scheduling, RBAC, autoscaling và xử lý sự cố. Trọng tâm là ba lớp bảo vệ phối hợp:

1. **RBAC và kiểm soát đường truy cập:** ai được đọc Secret qua API, ai có thể tạo workload để sử dụng Secret và ai có thể truy cập container đã được cấp Secret?
2. **Mã hóa khi lưu trữ (encryption at rest):** giá trị Secret trong storage API server/etcd được bảo vệ bằng cấu hình nào, khóa do ai quản lý và xoay vòng ra sao?
3. **Sao lưu và khôi phục (backup/restore):** snapshot, file xuất cấu hình và khóa giải mã được lưu ở đâu, truy cập bởi ai, giữ bao lâu và đã thử khôi phục chưa?

Sau bài này, bạn có thể kiểm tra RBAC theo nguyên tắc quyền tối thiểu, hiểu ranh giới của mã hóa khi lưu trữ, phân biệt snapshot etcd với backup ứng dụng, thiết kế rotation/restore và thực hành an toàn với **Secret giả** mà không làm lộ thông tin thật.

## 1. Secret đi qua những thành phần nào?

Để bảo vệ đúng, cần nhận diện **đường đi** của giá trị bí mật từ nguồn cấu hình tới nơi được sử dụng.

~~~mermaid
flowchart TB
    SRC["Nguồn bí mật / secret manager"] --> API["Kubernetes API server"]
    API --> ETCD["etcd: lưu trữ trạng thái API"]
    API --> K["kubelet trên node được phép chạy Pod"]
    K --> V["Secret volume hoặc biến môi trường"]
    V --> APP["Tiến trình ứng dụng"]
    ETCD --> BK["Snapshot/backup etcd"]
    API --> AUD["API audit metadata"]
    APP --> LG["Application logs / diagnostics"]
    BK --> REST["Khôi phục control plane"]
~~~

Các đường có nguy cơ khác nhau:

| Vị trí | Dữ liệu có thể xuất hiện dưới dạng nào? | Cơ chế bảo vệ cần thiết |
| --- | --- | --- |
| Manifest và pipeline | `stringData` rõ chữ, `data` base64, tham số công cụ | Không commit bí mật, CI/CD secret store, kiểm soát log/artifact |
| Kubernetes API | Đối tượng Secret trả về cho danh tính được phép | TLS, authentication, **RBAC/admission**, audit |
| etcd | Object và giá trị Secret sau xử lý storage API server | **Encryption at rest** cho resource phù hợp, bảo vệ máy/etcd |
| Kubelet và container | Dữ liệu giải mã để ứng dụng sử dụng | Quyền node, mount đúng container, securityContext, hạn chế exec/log |
| Snapshot, bản export, bản sao offsite | Bản chụp dữ liệu API hoặc plaintext export | Mã hóa backup riêng, quản lý khóa, phân quyền, retention |
| Ứng dụng và hệ thống bên ngoài | Mật khẩu/token trong bộ nhớ, request, file tạm, log nếu bị in nhầm | TLS đầu-cuối, chống rò log, rotation, giới hạn phạm vi sử dụng |

**Không có một lớp bảo vệ đơn lẻ bao phủ hết bảng này.** Mã hóa Secret trong etcd không giấu giá trị khỏi người được RBAC cho `get secret`. Ngược lại, RBAC tốt không đủ bảo vệ snapshot etcd bị sao chép nếu snapshot có thể được giải mã bằng khóa bị lộ.

### 1.1. Secret không phải là “mật khẩu đã mã hóa” chỉ vì có data

Một Secret có thể được khai báo:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-credentials
type: Opaque
data:
  username: ZGVtbw==
  password: ZmFrZS1vbmx5
~~~

Các giá trị base64 trên là **dữ liệu thử nghiệm giả**, không phải tài khoản thật. Base64 chỉ biểu diễn byte dưới dạng ký tự an toàn cho YAML/JSON; ai đọc được trường `data` có thể giải mã rất dễ dàng. **Base64 không cung cấp tính bí mật**.

Trường `stringData` cho phép nhập giá trị rõ chữ để API server chuyển đổi thành `data` khi tạo/cập nhật, nhưng điều đó không biến manifest có `stringData` thành thứ an toàn để đưa vào Git:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: example-credentials
type: Opaque
stringData:
  username: demo
  password: FAKE_ONLY_NOT_A_PASSWORD
~~~

**Chỉ dùng giá trị giả trong ví dụ.** Nếu manifest chứa credential thật, nội dung đã xuất hiện ở nơi lưu file, lịch sử editor, công cụ CI, hệ thống review hoặc nhật ký lệnh trước cả khi API server tiếp nhận.

### 1.2. Các loại Secret không tự quyết định quyền

Secret có thể có type `Opaque`, `kubernetes.io/tls`, `kubernetes.io/dockerconfigjson` và các type phục vụ use case khác. Type giúp mô tả định dạng/dữ liệu và một số kiểm tra cấu trúc; **không tự gán RBAC bảo mật hơn**. Một private key TLS trong Secret vẫn có thể bị lộ nếu Role cho phép đọc nó hoặc workload mount nó không đúng.

Secret là tài nguyên **namespaced**. Pod thường chỉ tham chiếu trực tiếp Secret trong **cùng namespace**, nhưng điều đó không phải rào chắn tuyệt đối: người dùng hoặc ServiceAccount có thể có quyền trên nhiều namespace, ClusterRoleBinding có thể cấp quyền rộng, và các đặc quyền điều khiển workload có thể tạo đường đọc gián tiếp.

## 2. Mô hình đe dọa: cần bảo vệ trước ai và sự cố nào?

Thay vì hỏi chung “Secret có an toàn không?”, hãy liệt kê đối tượng tấn công hoặc lỗi vận hành cần chống:

| Rủi ro | Ví dụ | Lớp kiểm soát chủ yếu |
| --- | --- | --- |
| Đọc trực tiếp qua API | Danh tính có `get/list/watch secrets` ngoài nhu cầu | RBAC tối thiểu, authentication, audit |
| Đọc gián tiếp qua workload | Người được `create pods` mount Secret vào Pod do họ điều khiển | Quyền Pod/Deployment, admission policy, tách namespace |
| Đọc qua container đang chạy | Có quyền `pods/exec`, runtime/node hoặc debug container | RBAC subresource, node hardening, admission, least privilege |
| Secret xuất hiện trong log | Script in biến môi trường, stack trace dump cấu hình | Coding convention, log redaction, tracing control |
| Lấy dữ liệu storage | Đọc snapshot etcd hay ổ đĩa storage | Encryption at rest, mã hóa backup, hạn chế truy cập etcd |
| Lộ khóa mã hóa | EncryptionConfig chứa key đặt cùng nơi chứa bản mã | Quản lý khóa/KMS, tách quyền, rotation, phục hồi khóa |
| Sao lưu quá rộng | `kubectl get secrets` xuất ra file rồi upload vào chỗ chia sẻ | Quy trình backup có kiểm soát, cấm export tùy tiện |
| Credential bị thu hồi không triệt để | Token cũ còn trong Pod/env/log/backup | Rotation, revoke tại hệ thống phát hành, rollout và retention |
| Khôi phục sai môi trường | Restore cluster backup vào lab nhưng vẫn kết nối hệ thống production | Cô lập mạng/identity, quy trình restore, xoay lại credential |

**Điều bảo mật cần đo không phải chỉ là số Secret đang có**, mà là số danh tính có thể tiếp cận dữ liệu, thời gian credential còn hiệu lực, vị trí bản sao và mức độ khôi phục/thu hồi được khi có sự cố.

## 3. RBAC: cấp quyền truy cập trực tiếp tới Secret

Kubernetes RBAC sử dụng các đối tượng `Role`, `ClusterRole`, `RoleBinding` và `ClusterRoleBinding` để mô tả quyền theo động từ API, tài nguyên và phạm vi.

Với Secret, những quyền cần xem xét đặc biệt:

| Quyền API | Ý nghĩa | Mức rủi ro |
| --- | --- | --- |
| `get` trên `secrets` | Đọc một Secret khi biết tên | Có thể đọc toàn bộ `data`/metadata của Secret đó |
| `list` trên `secrets` | Liệt kê các Secret trong phạm vi được cấp | Có thể nhận **nội dung nhiều Secret**, không chỉ tên |
| `watch` trên `secrets` | Theo dõi thay đổi đối tượng Secret | Có thể nhận dữ liệu bí mật từ những Secret mới/cập nhật |
| `create` | Tạo Secret | Có thể ảnh hưởng môi trường ứng dụng nếu được dùng sai |
| `update`/`patch` | Sửa Secret hiện có | Có thể thay credential/cấu hình, gây chiếm quyền hoặc ngừng dịch vụ |
| `delete` | Xóa Secret | Có thể làm Pod mới không khởi động được hoặc mất khả năng tải cấu hình |
| `*` | Bao trùm nhiều động từ | Quá rộng cho hầu hết workload |

Điểm thường bị bỏ qua là **`list secrets` không chỉ là quyền xem tên**. Response của API cho phép liệt kê các đối tượng Secret có nội dung `data`. Vì vậy một Role chỉ cấp `list` nhưng không cấp `get` không phải phương án an toàn để “chỉ xem danh sách”.

### 3.1. Role và ClusterRole có phạm vi khác nhau

- **Role** là đối tượng thuộc namespace; nó diễn đạt quyền đối với tài nguyên trong namespace tương ứng.
- **RoleBinding** liên kết Role hoặc ClusterRole với subject trong **một namespace**.
- **ClusterRole** là định nghĩa quyền ở cấp cluster; có thể được dùng lại thông qua RoleBinding theo namespace.
- **ClusterRoleBinding** áp dụng các quyền phù hợp của ClusterRole ở phạm vi toàn cluster, thường nhạy cảm hơn.

Ví dụ, một ClusterRole `secret-reader` được gắn bằng **RoleBinding trong namespace `team-a`** không tự cấp quyền trên toàn cluster. Nhưng nếu có **ClusterRoleBinding** phù hợp, quyền Secret có thể mở rộng đến nhiều namespace.

Không trao `get/list/watch secrets` trên toàn cluster cho agent quan sát, dashboard hoặc pipeline nếu chúng chỉ cần đọc trạng thái Pod/Job. Một hệ thống chỉ dùng để xem health nên được cấp quyền đọc health/status, không cần lấy credential.

### 3.2. Giới hạn quyền bằng resourceNames

Giả sử một ServiceAccount chỉ thực sự cần đọc **một** Secret qua Kubernetes API. Role có thể hạn chế `get` theo tên:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-secret
  namespace: secret-security-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["demo-app-credentials"]
    verbs: ["get"]
~~~

Với Role này, subject được bind có thể `get` Secret tên `demo-app-credentials` nhưng không có quyền đọc Secret khác **nhờ Role này**. Cần kiểm tra các RoleBinding/ClusterRoleBinding khác, vì quyền RBAC trong Kubernetes thường **cộng gộp**: không có deny rule để một Role hẹp tự “xóa bỏ” quyền rộng hơn đã cấp nơi khác.

**Giới hạn của `resourceNames`:** nó có thể giới hạn quyền `get` theo tên, và có thể áp dụng với `list`/`watch` trong các yêu cầu chỉ rõ `metadata.name` bằng field selector phù hợp; nó không cung cấp cơ chế ràng buộc tổng quát cho mọi `create`. Ví dụ của bài chỉ cấp `get` để tránh sự phức tạp không cần thiết.

### 3.3. Nối quyền vào đúng ServiceAccount

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
  namespace: secret-security-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-read-one-secret
  namespace: secret-security-lab
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: secret-security-lab
roleRef:
  kind: Role
  name: read-one-secret
  apiGroup: rbac.authorization.k8s.io
~~~

Một Pod muốn gọi API bằng danh tính `audit-reader` sẽ cần khai báo `serviceAccountName: audit-reader` và token/credentials phù hợp. Trong nhiều trường hợp, Kubernetes cung cấp projected ServiceAccount token có vòng đời và audience được kiểm soát; **không mặc định tạo token Secret dài hạn**. Không nên bật mount token cho container chỉ cần đọc file cấu hình từ volume.

Quan trọng: **ServiceAccount không có RoleBinding cấp `get secret` vẫn có thể được Pod mount Secret dưới dạng volume**, nếu Pod được tạo hợp lệ và kubelet thay mặt node lấy dữ liệu. Sự khác nhau giữa quyền API của ứng dụng và quyền workload được cấp file là chủ đề tiếp theo.

## 4. Quyền đọc gián tiếp: create Pod có thể quan trọng ngang get Secret

Đây là điểm quyết định khi kiểm tra RBAC.

Một người dùng không có quyền `get secrets` nhưng **có quyền tạo Pod trong namespace** có thể tạo Pod sử dụng Secret của namespace đó dưới dạng volume hoặc biến môi trường. Khi Pod chạy, ứng dụng trong container có thể đọc dữ liệu được mount. Việc này có thể tạo **đường đọc gián tiếp** không hiển thị trong phép kiểm `auth can-i get secrets`.

~~~mermaid
flowchart LR
    U["Danh tính triển khai"] -->|create pods| API["API server"]
    API --> POD["Pod có spec.volumes.secret"]
    POD --> K["kubelet lấy Secret từ API"]
    K --> M["Secret được mount trong Pod"]
    M --> APP["Process đọc nội dung"]
    U -. "Có thể không có get secrets" .-> S["Secret API object"]
    S --> K
~~~

Vì thế, khi đánh giá ai có thể tiếp cận Secret, còn phải rà:

- `create`/`update`/`patch` Pod hoặc controller có khả năng tạo Pod như Deployment, StatefulSet, Job.
- Quyền `create pods/exec`, truy cập debug container, logs hoặc quyền quản trị node/runtime.
- Quyền sửa ServiceAccount, RoleBinding hoặc workloads.
- Pod Security Admission, admission policy và các quy tắc chỉ cho phép mount Secret được phê duyệt.
- Phân tách namespace giữa môi trường cần có ranh giới tin cậy khác nhau.

**Namespace tự nó không phải cơ chế cô lập hoàn chỉnh.** Trong cùng namespace, người có quyền quản trị workload rộng thường có khả năng ảnh hưởng đáng kể tới credential mà workload khác dùng. Với các nhóm không cùng mức tin cậy, nên cân nhắc namespace riêng kèm RBAC và admission thích hợp, thậm chí cluster riêng khi rủi ro đủ lớn.

### 4.1. Tách quyền API và quyền đọc file trong container

| Tình huống | Có cần ứng dụng `get secret` qua Kubernetes API không? | Secret có thể được sử dụng không? |
| --- | --- | --- |
| Pod mount Secret volume đúng tên/key | Thông thường **không** | Có, kubelet triển khai volume và tiến trình đọc file |
| Pod lấy biến môi trường bằng `secretKeyRef` | Thông thường **không** | Có, giá trị được đưa vào môi trường khi container khởi tạo |
| Ứng dụng tự dùng Kubernetes client gọi `GET /api/v1/.../secrets` | **Có**, cần authentication và RBAC tương ứng | Có nếu cấp quyền phù hợp |
| Người dùng được quyền `create pods` nhưng không `get secrets` | Không qua API trực tiếp | Có khả năng tạo workload được mount Secret nếu admission cho phép |

Không nên cấp quyền API `get secrets` cho một app **chỉ cần mount Secret từ Pod spec**. Hạn chế bề mặt lộ dữ liệu bằng cách chỉ mount những Secret/key thực sự cần cho từng container.

### 4.2. Những quyền không nên cấp đại trà

Tránh những Role kiểu:

~~~yaml
# CẤU HÌNH NGUY HIỂM - CHỈ ĐỂ NHẬN DIỆN ANTI-PATTERN
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["*"]
~~~

Một lỗ hổng phổ biến khác là trao ClusterRoleBinding đọc mọi Secret cho namespace service account của một agent chỉ cần gửi metrics. Đừng sửa đơn giản thành `list` hoặc `watch` để “nhẹ hơn”; cả hai đều có thể tiếp cận dữ liệu bí mật.

Khi sử dụng danh tính thuộc nhóm `system:authenticated` hoặc `system:serviceaccounts`, cần đặc biệt cẩn thận với RoleBinding/ClusterRoleBinding vì có thể vô tình mở quyền cho rất nhiều principal.

## 5. Kiểm tra RBAC mà không đọc giá trị Secret thật

Mục tiêu kiểm tra bảo mật là xác định **ai có quyền**, không phải sao chép nội dung bí mật ra màn hình.

### 5.1. Kiểm tra quyền của danh tính hiện tại

~~~bash
kubectl config current-context
kubectl auth can-i get secrets -n TEN_NAMESPACE
kubectl auth can-i list secrets -n TEN_NAMESPACE
kubectl auth can-i watch secrets -n TEN_NAMESPACE
kubectl auth can-i create pods -n TEN_NAMESPACE
kubectl auth can-i create pods/exec -n TEN_NAMESPACE
~~~

Lệnh `kubectl auth can-i` sử dụng API authorization review để kiểm tra quyền. Kết quả `yes` không có nghĩa thao tác chắc chắn được admission cho qua, và kết quả `no` của `get secrets` không chứng minh không thể đọc Secret **qua Pod**.

### 5.2. Kiểm tra quyền của ServiceAccount khác

Nếu danh tính quản trị có **quyền impersonate** phù hợp, có thể kiểm tra:

~~~bash
kubectl auth can-i get secret/demo-app-credentials \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:audit-reader
kubectl auth can-i list secrets \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:audit-reader
~~~

Kỳ vọng với Role hẹp của phần trước: `get` Secret được chỉ định có thể là `yes`, `list` thường là `no` nếu không có grant bổ sung.

**Lưu ý:** `--as` không phải chức năng chuyển danh tính tùy ý. Nếu principal hiện tại không được phép impersonate, API sẽ trả lỗi `Forbidden`; đó là giới hạn của quyền kiểm tra, **không** chứng minh subject mục tiêu có hoặc không có quyền. Không tự xin quyền admin để vượt qua phép thử này.

Ngoài ra, quyền có thể đến từ nhiều binding. Kiểm tra cấu hình:

~~~bash
kubectl -n TEN_NAMESPACE get roles,rolebindings
kubectl get clusterroles,clusterrolebindings
~~~

Lệnh liệt kê cluster role/binding có thể đòi hỏi quyền cao và output lớn; trong môi trường thật nên giới hạn theo đối tượng hoặc thông qua công cụ rà soát RBAC được đội bảo mật phê duyệt.

### 5.3. Audit cần tập trung vào hành động nhạy cảm

Nếu tổ chức bật Kubernetes audit logging, cần theo dõi các thao tác bất thường như:

- `get/list/watch` Secret của principal không nằm trong nhóm đã phê duyệt.
- Thay đổi Role/RoleBinding/ClusterRoleBinding liên quan Secret.
- Tạo hoặc sửa Pod/Deployment bổ sung Secret volume hoặc `secretKeyRef` ngoài chuẩn.
- `pods/exec` hoặc ephemeral debugging vào workload nhạy cảm.
- Truy cập quản trị API server/etcd và các thao tác restore/snapshot.

**Audit policy phải tránh ghi nguyên văn nội dung Secret** trong request/response log. Ưu tiên metadata và sự kiện truy cập có kiểm soát; cấp độ `RequestResponse` cho API Secret có thể làm lộ bí mật ngay trong hệ thống audit nếu cấu hình không phù hợp.

## 6. Mã hóa khi lưu trữ: đang bảo vệ tầng nào?

**Encryption at rest** trong Kubernetes là cơ chế để API server mã hóa nội dung một số resource trước khi lưu vào storage backend (thường là etcd). Đối tượng Secret được API client nhận lại qua một request đã **xác thực và được cấp quyền** vẫn chứa dữ liệu mà client có thể sử dụng.

~~~text
Client được phép        API server                     etcd
       |                   |                           |
       | POST Secret       |                           |
       +------------------>| serialize + encrypt       |
       |                   +-------------------------->| ciphertext
       |                   |                           |
       | GET Secret        |                           |
       +------------------>| read + decrypt            |
       |<------------------+ plaintext Secret API      |
~~~

Điều cần tách bạch:

- **TLS in transit:** bảo vệ giao tiếp trên đường truyền, ví dụ client–API server hoặc giữa các thành phần theo cấu hình tương ứng.
- **Encryption at rest:** bảo vệ dữ liệu được API server ghi vào storage.
- **RBAC:** quyết định principal có được đọc/sửa object qua API hay không.
- **Application encryption:** nếu ứng dụng tự mã hóa payload trước khi ghi, đó là một lớp bảo vệ khác với resource encryption của Kubernetes.
- **Backup encryption:** bảo vệ bản sao lưu ở hệ thống khác; không được suy ra chỉ từ việc bật resource encryption.

### 6.1. Vì sao base64 không liên quan đến encryption at rest?

Khi `kubectl get secret` trả về trường `data` dưới dạng base64, đây là **định dạng trả dữ liệu của API**. Dù Secret trong etcd đã mã hóa bằng KMS, một principal có quyền đọc qua API vẫn nhận giá trị có thể giải mã base64 thành dữ liệu gốc.

Do đó:

**Thấy base64 trong YAML không chứng minh Secret được mã hóa trong etcd.** Và bật mã hóa etcd không thể sửa việc một RoleBinding đã cho người dùng đọc Secret qua API.

### 6.2. Cấu hình mã hóa là trách nhiệm control plane

Trong Kubernetes tự quản lý, encryption at rest thường được cấu hình tại **kube-apiserver** bằng đối tượng `EncryptionConfiguration` và các tùy chọn khởi động/cấu hình tương ứng. Việc này cần quyền quản trị control plane, quản lý khóa và kế hoạch thay đổi; **không phải một resource namespaced có thể bật bằng cách apply YAML vào namespace**.

Một ví dụ cấu trúc với KMS provider:

~~~yaml
# MINH HỌA CHO QUẢN TRỊ VIÊN CONTROL PLANE;
# không phải manifest để kubectl apply, endpoint chỉ là ví dụ
apiVersion: apiserver.config.k8s.io/v1
kind: EncryptionConfiguration
resources:
  - resources:
      - secrets
    providers:
      - kms:
          apiVersion: v2
          name: organization-kms
          endpoint: unix:///var/run/kmsplugin/socket.sock
      - identity: {}
~~~

Trong mô hình này:

- `resources: [secrets]` lựa chọn Secret là loại cần xử lý.
- Provider **đầu tiên** dùng cho những bản ghi được mã hóa mới sau khi cấu hình có hiệu lực.
- `kms` trỏ tới plugin KMS triển khai thực tế; chỉ khai báo endpoint **không tạo ra KMS plugin**.
- `identity` có thể đóng vai trò hỗ trợ đọc dữ liệu chưa mã hóa trước đây khi được đặt sau provider mã hóa. **Nếu `identity` đứng đầu, dữ liệu mới có thể được ghi không mã hóa**, trái với mục tiêu.

Ví dụ trên chỉ mô tả ý tưởng: cấu trúc provider, phiên bản hỗ trợ, plugin KMS, khả năng tương thích và cách reload/restart API server **phải được xác nhận theo phiên bản/distribution thực tế**. Với dịch vụ Kubernetes được cloud quản lý, nhà cung cấp có thể điều khiển phần lớn cơ chế này; hãy kiểm tra tài liệu và trạng thái cấu hình của dịch vụ thay vì tự sửa tham số control plane.

### 6.3. Provider khóa nội bộ và KMS khác nhau ở đâu?

Kubernetes hỗ trợ các provider mã hóa phù hợp theo phiên bản, bao gồm phương án sử dụng khóa đặt trong cấu hình API server và phương án qua **KMS plugin**.

| Mô hình | Khóa được quản lý ở đâu? | Điểm cần quan tâm |
| --- | --- | --- |
| Provider dùng khóa cục bộ, như AES-based provider | Key material được cung cấp cho API server qua cấu hình và quy trình quản trị | Nếu file chứa khóa bị lộ cùng snapshot etcd, lợi ích bảo mật suy giảm |
| KMS plugin (khi được hỗ trợ) | Hệ thống quản lý khóa riêng và plugin tương tác với API server | Phân quyền KMS, khả năng sẵn sàng, audit, latency, recovery và key lifecycle |
| Không cấu hình resource encryption, hoặc provider identity ghi dữ liệu rõ | Storage có thể chứa object không được mã hóa ở lớp API server | Phải đánh giá lại threat model cho etcd/snapshot |

Mã hóa đòi hỏi **khả năng giải mã khi vận hành**. Nếu khóa hoặc KMS không sẵn sàng, API server có thể gặp lỗi khi xử lý tài nguyên cần giải mã/ghi. Vì vậy key rotation và khôi phục KMS không thể chỉ là quyết định bảo mật riêng lẻ; chúng còn ảnh hưởng **availability của control plane**.

### 6.4. Mã hóa at rest không bảo vệ những gì?

Nó **không** tự động:

1. Cấm principal có RBAC đọc Secret qua API.
2. Ngăn kubelet cấp dữ liệu Secret cho Pod được phép mount.
3. Ngăn root hoặc runtime trên node truy cập dữ liệu trong container theo mức đặc quyền thực tế.
4. Mã hóa biến môi trường trong bộ nhớ process hoặc ngăn ứng dụng in ra log.
5. Mã hóa snapshot, export YAML hoặc file backup **được tạo sau khi dữ liệu đã giải mã qua API**.
6. Thu hồi giá trị credential đã bị sao chép trước đây.
7. Bảo đảm restore được nếu toàn bộ khóa giải mã bị mất.

Đó là lý do bảo vệ Secret phải kết hợp **RBAC + storage encryption + backup policy + runtime hardening + credential rotation**.

## 7. Kiểm tra và xoay vòng khóa mã hóa ở cấp cluster

Với môi trường có nhiều API server, cấu hình encryption phải được quản lý nhất quán trên các instance để tránh một server không đọc được object do server khác ghi.

### 7.1. Kiểm chứng encryption at rest đúng cách

Không thể xác nhận bằng cách chạy:

~~~bash
# Lệnh này CHỈ đọc API object nếu có quyền; KHÔNG chứng minh at-rest encryption
kubectl -n TEN_NAMESPACE get secret TEN_SECRET -o yaml
~~~

Output ở trên có `data` base64 bất kể storage đã mã hóa hay chưa. Nó còn **làm hiện dữ liệu Secret** trước terminal/log nếu dùng trên Secret thật; **không thực thi lệnh này để thử độ an toàn của môi trường production**.

Thay vào đó, một kiểm toán phù hợp sẽ:

- Xác định kiểu cluster: self-managed hay managed, phiên bản API server và chính sách encryption thực tế.
- Đọc bằng chứng cấu hình kube-apiserver, provider order, phạm vi resources và cơ chế KMS **qua kênh quản trị được phê duyệt**.
- Kiểm tra khóa/provider có sẵn, các API server áp cấu hình nhất quán, audit truy cập KMS và cảnh báo lỗi.
- Với self-managed cluster, đội quản trị có thể kiểm tra trạng thái dữ liệu trong etcd theo quy trình bảo mật **không in giá trị bí mật** và không làm thay đổi storage tùy tiện.
- Chứng minh khả năng phục hồi khi một phiên bản khóa bị đổi hoặc KMS tạm không sẵn sàng trong môi trường staging.

**Đừng sao chép nguyên văn nội dung etcd/Secret hoặc encryption key vào ticket để làm “bằng chứng kiểm toán”.** Kết luận nên dựa trên metadata cấu hình và quy trình đánh giá có kiểm soát.

### 7.2. Xoay vòng khóa khác xoay vòng mật khẩu ứng dụng

**Encryption key rotation** thay đổi vật liệu khóa dùng mã hóa dữ liệu trong storage. **Credential rotation** đổi chính mật khẩu/token mà ứng dụng dùng đăng nhập dịch vụ ngoài. Hai quá trình độc lập:

| Hoạt động | Đổi thứ gì? | Có buộc ứng dụng dùng mật khẩu mới không? |
| --- | --- | --- |
| Rotate encryption provider key | Khóa bảo vệ bản mã trong etcd | Không; giá trị Secret logic giữ nguyên |
| Rotate password trong Secret | Credential mà ứng dụng dùng | Có, nếu hệ thống đích đổi password và Pod/app nhận giá trị mới |
| Rotate KMS root/master key | Khóa/phương thức bảo vệ data keys trong hệ thống KMS | Không tự thay password ứng dụng |
| Rotate ServiceAccount token | Token danh tính workload theo cơ chế cấp phát | Có thể tự cập nhật nếu projected token và client đọc lại đúng cách |

Không được gỡ key cũ ngay khi chuyển provider mới, vì một số object có thể còn được mã hóa bằng key cũ. Thông thường quy trình xoay vòng storage encryption cần:

1. Thêm provider/key mới ở vị trí ưu tiên cho dữ liệu ghi mới.
2. Giữ khả năng **giải mã dữ liệu cũ** trong lúc chuyển tiếp.
3. Thực hiện quy trình **đọc/ghi lại các object** được kiểm soát để chuyển sang định dạng/khóa mới, không phải chỉ thay file cấu hình.
4. Kiểm chứng mọi API server có thể đọc dữ liệu và các object cũ đã được xử lý.
5. Chỉ sau khi an toàn mới loại bỏ khả năng dùng key cũ, vẫn giữ chính sách khôi phục theo yêu cầu.

Việc rewrite hàng loạt Secret có thể ảnh hưởng API, audit, controller và availability; **không đưa ra lệnh “get all secrets rồi replace” như một thao tác tự động an toàn**. Đội quản trị phải dùng runbook chính thức được kiểm thử tương thích với bản Kubernetes, provider và KMS đang chạy.

### 7.3. Sao lưu khóa cần tách khỏi sao lưu dữ liệu

Nếu bản sao etcd đã mã hóa nhưng **khóa hoặc credentials truy cập KMS bị lưu rõ chữ ngay trong cùng thư mục backup có cùng ACL**, kẻ lấy được backup có thể có đủ điều kiện giải mã.

Mặt khác, nếu không còn bất kỳ bản sao/khả năng phục hồi khóa nào, bản backup **có thể không thể khôi phục**. Do đó cần cân bằng:

- Lưu khóa trong KMS hoặc kho có kiểm soát độc lập, tách nhiệm vụ quản trị backup và key.
- Có phương án phục hồi KMS/key được tổ chức phê duyệt, không phụ thuộc duy nhất một người hoặc một tài khoản.
- Hạn chế quyền giải mã và audit mọi hoạt động dùng key.
- Xác định retention khóa cũ tương ứng với tuổi các backup còn phải restore được.
- Kiểm thử restore với đầy đủ dependency KMS ở **môi trường cô lập**, không chỉ kiểm tra file snapshot còn tồn tại.

## 8. Kiểm soát bản sao lưu: bí mật có thể bị nhân bản ở đâu?

Không phải chỉ có một “bản backup Kubernetes”. Tùy hệ thống, giá trị bí mật hoặc khả năng khôi phục chúng có thể xuất hiện tại nhiều nơi.

| Nguồn backup | Có thể chứa gì? | Rủi ro cần kiểm soát |
| --- | --- | --- |
| **Snapshot etcd** | Object API, gồm Secret dưới biểu diễn lưu trữ hiện hành | Ai đọc snapshot, bản mã/khóa, phạm vi dữ liệu, tính nhất quán |
| **Backup file cấu hình/API export** | Manifest Secret hoặc dữ liệu đã được API trả về | Có thể chứa base64 dễ giải mã hoặc `stringData` rõ chữ |
| **Backup GitOps/CI** | Values, environment file, secret-injection artifact hoặc lịch sử commit | Bí mật có thể bị lưu dài hạn và nhân rộng qua fork/cache |
| **Snapshot disk/node** | File, cache, log, dữ liệu ứng dụng trên node hoặc storage | Secret từng hiện diện trong process/log/temp file |
| **PVC/database backup** | Credential nếu ứng dụng ghi vào data/log/metadata | Chính sách retention riêng với etcd |
| **Log và trace archive** | Request header, biến môi trường hoặc exception chứa token do lỗi lập trình | Redaction, access control, TTL và phạm vi export |
| **Kho quản lý bí mật ngoài cluster** | Bản phát hành, version trước và audit metadata | Key lifecycle, backup riêng, quyền service/workload |

**Mã hóa at rest của Secret trong etcd không bảo đảm mọi bản sao trên các hệ thống trong bảng đều đã mã hóa.** Đặc biệt, export qua Kubernetes API có thể trở thành file chứa giá trị rõ hoặc base64 có thể giải mã.

### 8.1. Vì sao tránh xuất toàn bộ Secret bằng kubectl?

Một thao tác kiểu “lấy tất cả Secret của mọi namespace rồi lưu vào file” tạo ra một **bộ dữ liệu nhạy cảm tập trung**. Nếu file được tải lên kho object chung, đính kèm ticket hoặc thêm vào artifact CI, hậu quả có thể lớn hơn việc một Secret đơn lẻ bị lộ.

Vì vậy:

- Không dùng việc liệt kê/xuất hết Secret làm bước kiểm tra thường nhật.
- Dùng công cụ backup chuyên dụng, có mã hóa, ACL, audit và retention rõ.
- Nếu bắt buộc cần export phục hồi theo quy trình, hạn chế phạm vi, dùng kênh mã hóa và không tạo bản sao không kiểm soát.
- Không xem base64 là biện pháp bảo vệ của file export.
- Sau sự cố rò bản export, đánh giá **tất cả credential nằm trong phạm vi bản export**, không chỉ credential của workload đầu tiên bị phát hiện.

### 8.2. Nguyên tắc thiết kế chính sách backup

Một kế hoạch backup cho Secret nên mô tả:

1. **Asset inventory:** Secret/namespace nào cần khôi phục, nguồn gốc là Kubernetes hay secret manager?
2. **Source of truth:** Secret được đồng bộ từ kho ngoài hay tồn tại trực tiếp trong API? Khôi phục nguồn hay khôi phục bản chụp?
3. **Mã hóa backup:** dùng cơ chế mật mã đã được phê duyệt, khóa tách biệt, kiểm soát quyền giải mã.
4. **Phân quyền:** người tạo backup, người đọc file backup và người dùng khóa giải mã có cần cùng quyền hay không?
5. **Retention/immutability:** giữ bao lâu, có bản immutable/offsite và cách xóa bản hết hạn?
6. **Vùng lỗi:** backup có nằm cùng zone/account/cluster với hệ thống gốc hay không?
7. **Integrity:** checksum, xác minh file backup và kiểm tra định kỳ.
8. **Restore test:** đã thử restore trong môi trường cô lập và xác nhận ứng dụng hoạt động chưa?
9. **Audit:** ai thực hiện backup/restore, thời điểm, mục tiêu và dữ liệu nào đã được truy cập?
10. **Thu hồi credential:** backup cũ có thể chứa mật khẩu đã bị thu hồi; việc restore không được vô tình kích hoạt lại quyền cũ.

### 8.3. RPO và RTO khi phục hồi Secret

- **RPO (Recovery Point Objective):** mốc mất dữ liệu tối đa chấp nhận khi restore. Với Secret thường cập nhật, RPO không chỉ là mất object mới mà còn khả năng restore nhầm credential cũ đã hết hạn.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục API, Secret, KMS, quyền truy cập và workload có thể hoạt động trở lại.

Ví dụ một snapshot etcd 24 giờ tuổi có thể phục hồi object Secret cũ, nhưng database đã rotate password cách đây 2 giờ. Nếu chỉ restore snapshot mà không đồng bộ với hệ thống cấp credential, Pod mới có thể không đăng nhập được. **“Restore thành công etcd” không đồng nghĩa “dịch vụ sử dụng Secret hoạt động”**.

## 9. Khôi phục Secret an toàn: restore là một quá trình, không phải một lệnh

Một quy trình phục hồi cần đặt câu hỏi **Secret nào là nguồn chân lý tại thời điểm phục hồi**.

### 9.1. Luồng kiểm tra trước khi restore

~~~mermaid
flowchart TD
    A["Có sự cố hoặc cần thử restore"] --> B["Xác định nguồn Secret: etcd hay secret manager"]
    B --> C["Xác định version, RPO/RTO, phạm vi ảnh hưởng"]
    C --> D["Kiểm tra backup integrity + quyền truy cập"]
    D --> E["Đảm bảo KMS/key phục hồi được"]
    E --> F["Dựng môi trường restore cô lập"]
    F --> G["Phục hồi dữ liệu và RBAC cần thiết"]
    G --> H["Đối chiếu credential với hệ thống phát hành"]
    H --> I["Chạy kiểm tra ứng dụng và truy cập tối thiểu"]
    I --> J["Ghi nhận kết quả và thu hồi môi trường test"]
~~~

Đây là mô hình tổng quát. Trong thực tế restore toàn bộ etcd có thể kéo theo nhiều loại tài nguyên API chứ không chỉ Secret. Cần runbook riêng cho cluster/distribution, thời điểm snapshot, etcd membership, cluster identity và các controller sau khôi phục.

### 9.2. Quy tắc môi trường khôi phục cô lập

Khi thử phục hồi backup production, môi trường staging có thể nhận được credential còn hiệu lực tới database hoặc API production nếu không kiểm soát. Do đó:

- Chặn outbound network không cần thiết từ môi trường restore.
- Không dùng lại các workload identity hoặc quyền cloud production nếu chưa được phê duyệt.
- Tách DNS, service endpoint, namespace và hệ thống audit.
- Chỉ cấp quyền cho nhóm restore cần thiết; dùng tài khoản tạm, có thời hạn.
- Không cho các CronJob/Job có tác dụng ngoài hệ thống tự chạy trên bản restore trước khi kiểm soát.
- Ghi lại bằng chứng thành công nhưng **không chụp màn hình/in giá trị Secret** vào báo cáo.
- Dọn dữ liệu test, snapshot phụ và temporary credentials sau khi kết thúc.

### 9.3. Điều gì xảy ra nếu chỉ còn backup mà không còn key?

Nếu backup chứa dữ liệu mã hóa bằng provider mà hệ thống hiện tại không thể giải mã, phục hồi đầy đủ có thể thất bại. Ví dụ KMS đã bị xóa phiên bản khóa quá sớm hoặc không thể khôi phục plugin/endpoint ở môi trường DR. Điều này giải thích vì sao key retention phải được thiết kế **theo vòng đời của backup**, không chỉ theo vòng đời Secret hiện tại.

Ngược lại, giữ mọi key mãi mãi mà không có kiểm soát lại làm tăng rủi ro. Cần phân loại backup, định nghĩa hạn giữ, phương án re-encrypt/expire và quy trình xóa key sau khi đã hết nhu cầu khôi phục hợp lệ.

## 10. Xoay vòng credential và xử lý Secret bị lộ

**Encryption key rotation không thu hồi mật khẩu đã lộ.** Nếu người có quyền không phù hợp đã đọc được password, việc mã hóa lại etcd chỉ thay lớp lưu trữ; người đó vẫn biết giá trị mật khẩu cũ.

### 10.1. Quy trình credential rotation có kiểm soát

1. Xác định Secret và hệ thống đích sử dụng credential đó.
2. Kiểm kê workload mount Secret, biến môi trường, external secret manager và dependency.
3. Tạo credential mới theo cơ chế của hệ thống đích; ưu tiên giai đoạn **cho phép cả cũ/mới** nếu hệ thống hỗ trợ.
4. Cập nhật nguồn bí mật được quản lý và đồng bộ Secret tới cluster.
5. Tạo Pod mới/rollout hoặc kích hoạt reload theo cách ứng dụng thực sự sử dụng Secret.
6. Kiểm tra khả năng đăng nhập và metrics của workload trên credential mới.
7. Thu hồi credential cũ ở **hệ thống phát hành/đích** khi an toàn.
8. Rà log, backup, cache, môi trường CI và thiết lập thời hạn giữ dữ liệu có thể chứa giá trị cũ.

Với Secret được mount dạng volume toàn thư mục, file có thể cập nhật **sau độ trễ** kubelet. Với Secret được dùng qua biến môi trường hoặc mount bằng `subPath`, tiến trình đang chạy **không tự cập nhật** giá trị theo cơ chế thông thường. Cần xác định ứng dụng có thể reload hay phải rollout.

### 10.2. Xử lý tình huống nghi rò Secret

| Ưu tiên | Việc cần làm |
| --- | --- |
| Khoanh vùng | Xác định Secret, namespace, thời gian, principal và hệ thống nhận credential |
| Hạn chế tiếp tục truy cập | Thu hẹp RBAC/RoleBinding và quyền Pod/exec/admission phù hợp; không xóa dữ liệu điều tra tùy tiện |
| Thu hồi credential | Rotate/revoke tại nơi credential có hiệu lực, không chỉ sửa Secret object |
| Điều tra | Audit Kubernetes, CI/CD, logs, backup access, KMS audit, hành vi workload |
| Phục hồi | Cập nhật workload an toàn, kiểm tra readiness/Service, rollback theo quy trình nếu lỗi |
| Ngăn tái diễn | Tách namespace/quyền, sửa pipeline, log redaction và chính sách backup |

**Xóa Secret object khỏi API không bảo đảm bản sao trong Pod đang chạy, memory, log hoặc backup lập tức biến mất.** Khi cần chấm dứt khả năng sử dụng credential, phải thu hồi nó tại **hệ thống đã cấp/kiểm tra credential**.

### 10.3. External secret manager không tự bỏ qua mọi rủi ro

Các hệ thống như Vault hoặc dịch vụ secret manager của cloud có thể quản lý version, rotation, audit và phát credential động. Một controller/operator có thể **đồng bộ** giá trị đó vào Kubernetes Secret. Khi đó:

- Secret đồng bộ vẫn tồn tại như Kubernetes API object và có thể được lưu trong etcd.
- RBAC, encryption at rest và backup của Kubernetes **vẫn cần xem xét**.
- Nếu ứng dụng lấy secret trực tiếp từ hệ thống ngoài thay vì đồng bộ vào API, bề mặt dữ liệu ở etcd có thể khác, nhưng phải quản lý workload identity, token, network, cache và khả năng sẵn sàng.

Không nên quảng bá một công cụ đồng bộ Secret như biện pháp thay thế toàn bộ các lớp bảo mật. Kiến trúc cụ thể quyết định dữ liệu có mặt ở đâu.

## 11. Thực hành RBAC an toàn với Secret hoàn toàn giả

Bài lab minh họa hai ý: Role chỉ cho **đọc một Secret theo tên** và Pod có thể được mount Secret dù ServiceAccount **không có quyền API `get secrets`**. **Không sử dụng credential thật, không in giá trị Secret ra màn hình hay log.**

### 11.1. Kiểm tra cluster và quyền trước khi làm

~~~bash
kubectl config current-context
kubectl get namespace secret-security-lab
kubectl auth can-i create namespaces
~~~

Lệnh `get namespace` có thể trả `NotFound` nếu chưa có; đây là kết quả bình thường. Chỉ tiếp tục khi context là **cluster thử nghiệm được phép**, tên namespace chưa được chủ sở hữu khác dùng, và bạn có quyền tạo tài nguyên.

~~~bash
kubectl create namespace secret-security-lab
kubectl auth can-i create secrets -n secret-security-lab
kubectl auth can-i create roles -n secret-security-lab
kubectl auth can-i create rolebindings -n secret-security-lab
kubectl auth can-i create serviceaccounts -n secret-security-lab
kubectl auth can-i create pods -n secret-security-lab
~~~

Nếu bị `Forbidden`, không tự cấp quyền admin. Có thể nghiên cứu phần manifest và nhờ quản trị viên cấp **namespace thử nghiệm cùng quyền tối thiểu**, hoặc dừng phần thực hành.

### 11.2. Tạo một Secret giả

Lưu file `fake-secret.yaml`:

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: demo-app-credentials
  namespace: secret-security-lab
  labels:
    purpose: education-only
type: Opaque
stringData:
  username: demo
  password: FAKE_ONLY_NOT_A_PASSWORD
~~~

Lệnh:

~~~bash
kubectl apply -f fake-secret.yaml
kubectl -n secret-security-lab get secret demo-app-credentials
~~~

**PASS:** Secret xuất hiện trong namespace lab; lệnh `get secret` không yêu cầu in `-o yaml` hoặc giải mã dữ liệu. Dữ liệu trong file là hoàn toàn giả, được đưa vào để học manifest và không có quyền đăng nhập hệ thống thực nào.

Trong môi trường production, **không đặt mật khẩu thật dưới `stringData` trong manifest lưu ở repository**. Hãy sử dụng quy trình phát secret được tổ chức phê duyệt.

### 11.3. Tạo ServiceAccount với Role hẹp

Lưu file `secret-rbac-demo.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: audit-reader
  namespace: secret-security-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: no-api-secret-reader
  namespace: secret-security-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-one-secret
  namespace: secret-security-lab
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    resourceNames: ["demo-app-credentials"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: audit-reader-read-one-secret
  namespace: secret-security-lab
subjects:
  - kind: ServiceAccount
    name: audit-reader
    namespace: secret-security-lab
roleRef:
  kind: Role
  name: read-one-secret
  apiGroup: rbac.authorization.k8s.io
~~~

Áp dụng:

~~~bash
kubectl apply -f secret-rbac-demo.yaml
kubectl -n secret-security-lab get serviceaccounts
kubectl -n secret-security-lab get role read-one-secret
kubectl -n secret-security-lab get rolebinding audit-reader-read-one-secret
~~~

Giải thích:

- `audit-reader` được gắn Role có `get` **một** Secret.
- `no-api-secret-reader` không có RoleBinding nào do **bài lab này** tạo; tuy nhiên hãy nhớ quyền có thể đến từ binding khác của cluster.
- `automountServiceAccountToken: false` khiến Pod sử dụng ServiceAccount không tự có token API được mount theo cơ chế mặc định, trừ khi cấu hình khác cho phép. Nó **không ngăn Secret volume** do Pod spec khai báo.
- Nếu cần ứng dụng **thực sự gọi API** dưới danh tính `audit-reader`, phải cấp token/identity phù hợp; ở lab này ta chỉ kiểm tra manifest và authorization, không gửi yêu cầu lấy Secret value từ trong Pod.

### 11.4. Kiểm chứng quyền bằng impersonation khi được phép

~~~bash
kubectl auth can-i get secret/demo-app-credentials \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:audit-reader
kubectl auth can-i list secrets \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:audit-reader
kubectl auth can-i get secret/demo-app-credentials \
  -n secret-security-lab \
  --as=system:serviceaccount:secret-security-lab:no-api-secret-reader
~~~

Với cluster không có grant bổ sung, kết quả dự kiến lần lượt là **yes, no, no**. Phép thử `--as` **cần quyền impersonation** của người thực thi. Nếu không được phép, API trả `Forbidden` và bạn ghi `BLOCKED: impersonation`, không khẳng định điều kiện RBAC của subject dựa trên lỗi của danh tính kiểm tra.

**Không chạy `kubectl get secret ... -o jsonpath='{.data.password}'` trên dữ liệu thật** chỉ để xác minh Role. Quyền được kiểm tra bằng authorization review/audit, không cần trích nội dung.

### 11.5. Pod có Secret volume dù ServiceAccount không có get secrets

Lưu file `secret-mount-demo.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: secret-mount-demo
  namespace: secret-security-lab
  labels:
    purpose: education-only
spec:
  serviceAccountName: no-api-secret-reader
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 3600"]
      volumeMounts:
        - name: credentials
          mountPath: /run/credentials
          readOnly: true
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
  volumes:
    - name: credentials
      secret:
        secretName: demo-app-credentials
        items:
          - key: username
            path: username
          - key: password
            path: password
~~~

Áp dụng và chỉ **đọc tên/permission file**, không in giá trị:

~~~bash
kubectl apply -f secret-mount-demo.yaml
kubectl -n secret-security-lab wait --for=condition=Ready pod/secret-mount-demo --timeout=120s
kubectl -n secret-security-lab exec secret-mount-demo -- ls -la /run/credentials
kubectl -n secret-security-lab describe pod secret-mount-demo
~~~

**PASS:** mount tồn tại với tên file `username` và `password` (các mục có thể là symlink trong volume projection). Pod không cần token API được automount để kubelet cấp file Secret. Nếu người dùng được quyền `create pods`, họ có thể cấu hình một Pod khác để sử dụng Secret này; đó chính là đường đọc **gián tiếp** cần bảo vệ bằng quyền workload và admission.

**Không chạy `cat /run/credentials/password` trong lab**, kể cả giá trị đang là giả: bài học cần rèn thói quen kiểm tra **cấp quyền và metadata** mà không hiển thị dữ liệu nhạy cảm. Với image distroless hoặc Pod không cho exec, có thể dùng trạng thái mount/Events theo quyền được cấp thay vì thay đổi bảo mật production.

### 11.6. Đọc kết quả đúng ngữ nghĩa

| Quan sát | Điều chứng minh | Điều **không** chứng minh |
| --- | --- | --- |
| `auth can-i get secret/demo-app-credentials` → yes cho `audit-reader` | RoleBinding cho phép thao tác API cụ thể | Không chứng minh các Secret khác an toàn trước grant khác |
| `auth can-i list secrets` → no cho `audit-reader` | Lab Role không trao quyền list | Không tự chứng minh principal không có đường đọc gián tiếp |
| Pod mount Secret thành công dưới `no-api-secret-reader` | Kubelet cấp Secret volume cho Pod hợp lệ | Không có nghĩa app có quyền Kubernetes API `get secrets` |
| Secret đã mount nhưng không in giá trị | Có thể kiểm tra file metadata an toàn | Không chứng minh encryption at rest của etcd |

### 11.7. Vì sao bài lab không bật encryption at rest?

Encryption at rest là **cấu hình control plane** với yêu cầu quản lý key/KMS và đảm bảo tương thích API server; việc thay đổi nó chỉ để hoàn thành bài lab có thể ảnh hưởng toàn cluster. Do đó phần thực hành này **không sửa kube-apiserver, không đọc etcd trực tiếp và không tạo snapshot chứa dữ liệu thật**.

Đối với encryption và backup, mục tiêu kiểm tra thực hành phù hợp là **phân tích bằng chứng cấu hình/runbook được cấp quyền** cùng đội quản trị, và thử nghiệm restore trong môi trường do họ chuẩn bị — không đoán cấu hình từ một lệnh `kubectl get secret`.

## 12. Vận hành Secret an toàn trong Deployment, Job và CronJob

Secret thường được tiêu thụ ở ba hình thức:

| Hình thức | Ví dụ | Khi Secret thay đổi | Rủi ro chính |
| --- | --- | --- | --- |
| Secret volume | `volumes[].secret.secretName` | File có thể cập nhật theo kubelet sync nếu mount thông thường | Có thể bị đọc bởi container được mount; app cần reload |
| `env.valueFrom.secretKeyRef` | DB password qua biến môi trường | Process đã chạy không tự nhận giá trị mới | Leak qua log/diagnostics; cần rollout |
| Ứng dụng đọc qua Kubernetes API | Client có `get secret` | Phụ thuộc watch/poll và cache | Phải cấp RBAC trực tiếp, tăng attack surface |

Ngoài những con đường này, driver CSI hoặc secret manager bên ngoài có thể cấp Secret theo cơ chế riêng. Cần biết dữ liệu có được **đồng bộ vào Kubernetes Secret API** hay không để đánh giá rủi ro etcd/backup chính xác.

### 12.1. Nguyên tắc chỉ cấp cho container cần dùng

Pod có nhiều container như app và sidecar logger. Nếu sidecar **không cần** DB password, không mount Secret vào sidecar chỉ để tiện thống nhất manifest. Mỗi container có `volumeMounts` riêng; chỉ container cần bí mật mới nên mount.

Một Secret volume thường hỗ trợ chọn key qua `items`, giúp thu hẹp những file được cấp cho container. Nhưng nếu principal có quyền API `get` toàn Secret, họ vẫn đọc được những key còn lại. Việc **lọc items** là bảo vệ bề mặt file, không phải chính sách RBAC theo key.

### 12.2. Dừng ứng dụng không tự thu hồi token

Scale Deployment về 0 hoặc xóa Pod không đảm bảo token đã từng xuất hiện trong log/backup bị vô hiệu hóa. Nếu token có thời hạn dài, kẻ đã lấy được bản sao có thể tiếp tục sử dụng ở ngoài cluster cho tới khi hết hạn hoặc bị thu hồi.

Đối với workload identity, ưu tiên **token ngắn hạn, có audience/scope phù hợp**, được rotate tự động khi hệ thống hỗ trợ. Đối với mật khẩu tĩnh, có lịch rotation, kiểm tra tác động và cơ chế revoke ở nguồn cấp.

### 12.3. Secret trong Job ngắn hạn vẫn cần bảo vệ

Job chạy vài giây có thể ghi credential vào logs hoặc tải dữ liệu lên nơi ngoài cluster. TTL dọn Job/Pod sau khi hoàn tất **không tự xóa** log tập trung, object backup hoặc credential đã bị lộ.

Với CronJob, quyền ServiceAccount nên phù hợp từng tác vụ; không cấp `get secrets` toàn namespace cho mọi job batch chỉ vì chúng cùng dùng namespace. Nếu có Secret dùng chung, kiểm tra quyền Pod create/exec và cách lịch/Job template sử dụng Secret.

## 13. Chẩn đoán sai quyền và sự cố encryption/backup

### 13.1. Phân loại lỗi theo tầng

| Dấu hiệu | Lớp nguyên nhân | Hướng kiểm tra an toàn |
| --- | --- | --- |
| `Forbidden` khi đọc Secret qua API | RBAC hoặc authentication/impersonation | `kubectl auth can-i`, RoleBinding và audit |
| Pod `ContainerCreating` với `FailedMount` | Secret không tồn tại, sai namespace/key, kubelet hoặc admission | `describe pod`, Events, Secret metadata |
| Pod chạy nhưng app báo không có file | Sai `secretName`/`items`/`mountPath`, volume chưa được mount như mong đợi | Pod spec, đường dẫn file, Events |
| App dùng password cũ sau khi update Secret | Biến môi trường hoặc `subPath` không cập nhật, ứng dụng không reload | Cách tiêu thụ Secret và quy trình rollout |
| API server không đọc được một số Secret sau đổi encryption | Provider/key/KMS hoặc cấu hình API server không nhất quán | Control-plane logs/KMS health qua admin, kế hoạch rollback key |
| Backup không restore được | Thiếu key/KMS, snapshot hỏng, phiên bản không tương thích, sai quy trình | Backup integrity, runbook và restore test cô lập |
| Secret bị lộ qua log | Ứng dụng in giá trị hoặc debug quá mức | Log redaction, incident response, rotate credential |
| Pod mount Secret dù ServiceAccount không có get | Kubelet cấp volume theo Pod spec; quyền create workload rộng | RBAC Pod/Deployment, admission, namespace boundary |
| Mã hóa etcd bật nhưng export YAML vẫn dễ đọc | API trả plaintext data cho principal được phép | Đây là khác biệt API authorization và storage encryption |
| Dữ liệu restore cũ không đăng nhập được | Credential bên ngoài đã rotate/revoke | So khớp version nguồn secret manager, rotate/reconcile |

### 13.2. Bộ lệnh quan sát ưu tiên metadata

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get secret
kubectl -n TEN_NAMESPACE get rolebindings
kubectl -n TEN_NAMESPACE get roles
kubectl -n TEN_NAMESPACE describe pod TEN_POD
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
kubectl auth can-i get secrets -n TEN_NAMESPACE
kubectl auth can-i create pods -n TEN_NAMESPACE
~~~

**`kubectl get secret` dạng bảng** thường hiển thị tên/type/số key, không cần mở dữ liệu. Nếu một nhóm cần inventory nâng cao, nên dùng công cụ được phê duyệt để xuất metadata/tình trạng rotation, không tự động dump `data` từ mọi Secret.

Để tìm lỗi volume, `describe pod` và Events có thể cho biết Secret/key thiếu mà không buộc phải in giá trị. Nếu ứng dụng lỗi xác thực, hãy kiểm tra credential version/đường cấp, không dán password vào chat/ticket.

### 13.3. Khi khôi phục storage encryption bị lỗi

Nếu sau thay đổi key/KMS một nhóm Secret không đọc được:

1. **Dừng thay đổi tiếp theo**, giữ bản config/key cũ theo runbook.
2. Kiểm tra trạng thái từng API server, provider order, KMS plugin/endpoint và KMS audit.
3. Phân biệt lỗi decryption với lỗi RBAC/admission hoặc storage availability.
4. Không xóa Secret để tạo lại hàng loạt trước khi xác định khả năng khôi phục dữ liệu và mức độ ảnh hưởng.
5. Thực hiện rollback/corrective action theo quy trình của nhóm quản trị control plane.

Không tự sửa file encryption config hoặc chạy lệnh etcd trên production từ bài học này; đây là thao tác độ rủi ro cao cần quyền, review và bản khôi phục đã kiểm chứng.

## 14. Tình huống thiết kế bảo mật

### 14.1. Dashboard chỉ cần liệt kê tên Secret?

Nếu dashboard có quyền `list secrets`, nó có thể nhận cả `data` từ API. Quyền này **không tương đương xem danh sách tên**. Hướng an toàn hơn là thiết kế controller/API trung gian trả **metadata đã lọc** với quyền được đánh giá, hoặc dùng danh sách tham chiếu/labels ở nguồn cấu hình không chứa bí mật. Đừng mở list Secrets cho mọi người chỉ để giao diện hiển thị số lượng.

### 14.2. Một nhóm có quyền tạo Deployment nhưng không get Secret

Người đó có thể sửa Pod template để mount Secret vào container họ điều khiển, nếu namespace/admission cho phép. Vì vậy **cấm get Secret qua API chưa đủ**. Cần giới hạn quyền sửa workload, phân tách namespace và admission kiểm soát danh sách Secret có thể mount, cùng audit các thay đổi Pod template.

### 14.3. Cluster đã bật KMS nhưng snapshot được chia sẻ cho nhiều người

Nếu snapshot chứa ciphertext, người tải được snapshot chưa chắc giải mã trực tiếp được khi khóa KMS còn được bảo vệ. Tuy nhiên snapshot vẫn là tài sản nhạy cảm: có thể chứa metadata, dữ liệu khác chưa được mã hóa theo tài nguyên, và tạo khả năng tấn công khi kết hợp key/config hoặc bản backup khác. Cần mã hóa backup, ACL, offsite retention và audit **riêng**, không coi KMS là lý do cho phép chia sẻ snapshot rộng.

### 14.4. Restore database nhưng Secret cũ hơn

Khôi phục PVC/database về thời điểm T nhưng Secret trong etcd về thời điểm T−1 có thể tạo credential không khớp. Nếu hệ thống đích đã rotate key, cần reconcile với secret manager và xác thực danh tính mới. Đừng ép database quay về mật khẩu cũ chỉ để khớp bản snapshot chưa được đánh giá.

### 14.5. Secret đã xóa khỏi Git nhưng vẫn tồn tại trong lịch sử

Xóa file ở commit mới không tự xóa bản trong lịch sử Git, fork, CI artifact hay cache. Nếu từng commit credential thật, xử lý như **credential đã bị lộ**: rotate/revoke, rà phạm vi phát tán và xử lý repository history theo quy trình bảo mật. Chỉ mã hóa file trong commit mới không vô hiệu hóa credential cũ.

### 14.6. Pod không còn chạy nên đã an toàn?

Không hẳn. Secret có thể từng được chuyển vào env, memory, tmp file, logs hoặc hệ thống crash dump. Kiểm tra thời gian sống credential và nơi dữ liệu được xuất, hạn chế quyền node/runtime và thu hồi khi cần.

## 15. Bài tập vận dụng

1. Một Secret có trường `data.password: ZmFrZQ==`. Vì sao chuỗi base64 đó không chứng minh encryption at rest? Muốn kiểm chứng phải hỏi đội quản trị những bằng chứng nào?
2. Role cấp `list` nhưng không cấp `get` đối với `secrets`. Có an toàn nếu chỉ muốn cho xem tên Secret không? Vì sao?
3. Một ServiceAccount không có `get secret` nhưng Pod của nó mount Secret volume thành công. Có mâu thuẫn RBAC không? Ai lấy dữ liệu để cấp vào Pod?
4. Người dùng có quyền `create deployments` trong namespace chứa DB credential. Vì sao họ có thể vẫn là principal nhạy cảm dù không có `get secrets`?
5. Một cluster có ba API server, hai server sử dụng provider key mới còn một server chưa cập nhật. Rủi ro có thể xảy ra là gì?
6. Vì sao chỉ thay encryption key ở API server không đủ chuyển mọi Secret đã lưu sang bản mã mới? Cần gì trước khi loại key cũ?
7. Tại sao không nên giữ encryption key và snapshot etcd trong cùng một kho backup có cùng quyền truy cập? Ngược lại, mất hẳn key gây rủi ro gì?
8. Một ứng dụng dùng Secret qua biến môi trường. Sau khi cập nhật Secret object, process vẫn dùng mật khẩu cũ. Vì sao và cần làm gì?
9. Một log collector bắt đầu thu cả HTTP Authorization header vào hệ thống log. RBAC của Secret có ngăn được token bị đọc trong log không? Cần biện pháp nào?
10. Một Job đã upload artifact rồi crash trước khi thoát `0`. Nếu chạy lại với credential trong Secret, rủi ro nghiệp vụ gì có thể xảy ra và cách giảm?
11. Vì sao một bản backup etcd restore thành công chưa chứng minh toàn ứng dụng có thể đăng nhập hệ thống phụ thuộc sau credential rotation?
12. Tổ chức dùng external secret manager đồng bộ vào Kubernetes Secret. Có thể bỏ qua encryption at rest và RBAC của Kubernetes không?
13. Nếu một danh tính bị thu hồi quyền `get secrets` hôm nay, liệu các giá trị nó đã đọc tuần trước có tự biến mất hoặc không còn dùng được không?
14. Hãy nêu ít nhất năm trường dữ liệu **metadata** có thể ghi vào báo cáo kiểm toán Secret mà không tiết lộ giá trị bí mật.

### Gợi ý đáp án

- **Câu 1:** base64 là encoding; cần bằng chứng encryption config/provider order, phạm vi tài nguyên, KMS và kiểm tra bảo mật storage do admin thực hiện.
- **Câu 2:** không; list có thể trả nội dung object, gồm `data`, nên phải dùng cơ chế inventory metadata đã lọc.
- **Câu 3:** không; kubelet cấp Secret volume cho Pod hợp lệ, ứng dụng không cần API `get` trực tiếp.
- **Câu 4:** có thể sửa Pod template để mount Secret, vì thế quyền quản trị workload là đường đọc gián tiếp.
- **Câu 5:** cấu hình không nhất quán có thể làm API server không đọc được bản ghi hoặc sinh lỗi request; cần rollout cấu hình được quản trị đồng nhất.
- **Câu 6:** chỉ dữ liệu ghi mới dùng provider ưu tiên; cần quy trình rewrite/re-encrypt có kiểm soát, giữ khả năng đọc bằng key cũ cho tới khi xác minh.
- **Câu 7:** mất tách biệt khóa–bản mã làm giảm lợi ích encryption; mất key cần thiết có thể khiến backup không thể restore.
- **Câu 8:** env được tạo lúc container khởi động; cần rollout/restart có kiểm soát, xác nhận hệ thống đích cho phép credential mới rồi revoke cũ.
- **Câu 9:** không; log đã là bản sao khác; phải chặn ghi header, redact, kiểm soát log và rotate token đã lộ.
- **Câu 10:** retry có thể tạo output trùng; cần idempotency key, transaction/conditional write và log nghiệp vụ.
- **Câu 11:** Secret cũ có thể không còn hợp lệ với database/API hiện tại; phải kiểm tra version và reconcile nguồn phát credential.
- **Câu 12:** không nếu dữ liệu vẫn được đồng bộ thành Kubernetes Secret; API, etcd và backup vẫn chứa nó.
- **Câu 13:** không; cần revoke/rotate credential thật tại hệ thống đích và rà các bản sao đã phát tán.
- **Câu 14:** tên, namespace, type, resourceVersion, labels không nhạy cảm, owner, thời điểm tạo, phiên bản cấu hình, thời điểm rotation và số lần truy cập được tổng hợp; tuyệt đối không ghi `data` hoặc token.

## 16. Checklist bảo vệ Secret trước khi đưa workload lên production

| Cần xác nhận | Bằng chứng kỳ vọng |
| --- | --- |
| Secret không có trong Git/log ở dạng rõ hoặc base64 | Pipeline secret scanning, review manifest và CI artifact |
| RBAC đọc trực tiếp tối thiểu | Role có `resourceNames` khi phù hợp, không cấp `list/watch` rộng |
| Quyền tạo/sửa Pod/Deployment được đánh giá | Kiểm tra đường đọc Secret gián tiếp qua workload |
| Exec/debug được kiểm soát | RBAC `pods/exec`, ephemeral container, node/runtime access phù hợp |
| Secret chỉ mount vào container cần | Pod `volumeMounts`, `secretKeyRef` và key selection được review |
| Token workload ngắn hạn và có phạm vi | ServiceAccount token projection, audience, expiration, rotation |
| Encryption at rest được bật theo yêu cầu | Bằng chứng API server/provider/KMS, cấu hình thống nhất |
| Key lifecycle có quy trình | Rotation/re-encryption, key backup, KMS recovery và audit |
| Backup được bảo vệ độc lập | Mã hóa, ACL, retention, immutability/offsite và audit |
| Restore đã kiểm thử trong môi trường cô lập | Khôi phục Secret/keys, kiểm tra credential và application readiness |
| Không in Secret trong audit/log | Audit policy không ghi raw request/response nhạy cảm, app log redaction |
| Quy trình credential rotation và incident response | Thu hồi tại hệ thống đích, rollout, đánh giá bản sao cũ |
| External secret source of truth rõ ràng | Biết nơi sinh secret, nơi đồng bộ và nơi tạo bản sao |
| Quyền quản trị storage/etcd/KMS được tách | Không một principal dễ dàng đọc cả backup và key |
| RPO/RTO được đo, không chỉ ghi trên giấy | Đã diễn tập restore, có kết quả kiểm chứng và người sở hữu |

## 17. Dọn dẹp lab mà không ảnh hưởng dữ liệu khác

Sau lab, kiểm tra namespace `secret-security-lab` do **chính bạn tạo** và chỉ chứa dữ liệu giả:

~~~bash
kubectl -n secret-security-lab get pods
kubectl -n secret-security-lab get secrets
kubectl -n secret-security-lab get serviceaccounts
kubectl -n secret-security-lab get roles,rolebindings
~~~

Chỉ xóa **các đối tượng lab cụ thể** khi không còn ai sử dụng:

~~~bash
kubectl -n secret-security-lab delete pod secret-mount-demo --ignore-not-found
kubectl -n secret-security-lab delete rolebinding audit-reader-read-one-secret --ignore-not-found
kubectl -n secret-security-lab delete role read-one-secret --ignore-not-found
kubectl -n secret-security-lab delete serviceaccount audit-reader no-api-secret-reader --ignore-not-found
kubectl -n secret-security-lab delete secret demo-app-credentials --ignore-not-found
~~~

Nếu namespace đúng là của riêng lab và đã kiểm tra không có tài nguyên ngoài phạm vi:

~~~bash
kubectl delete namespace secret-security-lab
~~~

Lệnh xóa namespace có thể phá hủy nhiều tài nguyên namespaced, không chỉ Secret. Không dùng trên namespace dùng chung. Việc xóa Secret giả trong bài lab **không phải mô hình thu hồi credential thật**: với credential thực, phải revoke/rotate tại hệ thống phát hành và quản lý cả bản sao trong log, backup, Pod/runtime theo chính sách.

## Ghi nhớ

**Secret trong Kubernetes là đối tượng cần nhiều lớp bảo vệ, không phải “dữ liệu đã mã hóa” chỉ vì có trường `data` base64.** RBAC phải giới hạn `get/list/watch` và cả quyền điều khiển Pod/Deployment/exec có thể đọc Secret gián tiếp. Encryption at rest bảo vệ biểu diễn lưu trữ trong etcd theo cấu hình API server/KMS, **không che dữ liệu khỏi principal được phép dùng API**; key rotation phải đi kèm quy trình re-encryption và giữ khả năng restore. Snapshot etcd, bản export, log và backup ứng dụng cần **mã hóa, phân quyền, retention và thử restore độc lập**. Khi credential bị lộ, phải thu hồi nó tại hệ thống đích — không chỉ xóa Secret hoặc đổi khóa mã hóa storage. Kết hợp quyền tối thiểu, tách namespace/identity, quản trị khóa, kiểm soát bản sao và diễn tập phục hồi là nền tảng để vận hành workload Kubernetes có trạng thái và thông tin nhạy cảm một cách an toàn.
