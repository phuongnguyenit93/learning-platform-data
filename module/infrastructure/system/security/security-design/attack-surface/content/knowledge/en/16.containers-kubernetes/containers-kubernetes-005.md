# Pod: kiểm kê và bảo vệ bề mặt tấn công của Kubernetes Pod

**Pod** là đơn vị triển khai nhỏ nhất mà Kubernetes lập lịch và quản lý. Một Pod chứa một hoặc nhiều container chạy cùng nhau, chia sẻ địa chỉ IP và network namespace; chúng có thể chia sẻ volume được khai báo trong Pod spec. Pod có vòng đời riêng, được gắn với một node tại một thời điểm và thường được tạo, thay thế bởi controller như Deployment, StatefulSet, DaemonSet, Job hoặc CronJob.

Trong quản lý bề mặt tấn công container và Kubernetes, **Pod** là ranh giới triển khai và một phần của ranh giới bảo mật workload. Pod kết nối image, container runtime, service account, volume, network policy, node, namespace và quyền truy cập API. Một Pod có thể nhận lưu lượng từ Service/Ingress, gọi dịch vụ nội bộ, đọc Secret, ghi dữ liệu vào volume hoặc tương tác với Kubernetes API. Vì vậy, cần kiểm kê cả Pod đang chạy lẫn template của workload controller tạo ra nó.

Pod không phải một ranh giới cô lập tuyệt đối. Các container trong cùng Pod chia sẻ network namespace; nếu được cấu hình, chúng có thể chia sẻ process namespace và volume. Tất cả container trên node vẫn dựa vào kernel của node và cơ chế cô lập của container runtime. Cấu hình `privileged`, host namespace, `hostPath`, capability nguy hiểm hoặc quyền service account rộng có thể làm tăng tác động vượt khỏi container. Bảo vệ Pod cần kết hợp cấu hình workload, IAM/RBAC, network segmentation, image supply chain, node hardening và giám sát runtime.

## 1. Pod trong kiến trúc Kubernetes

Pod gom một hoặc nhiều container có quan hệ vận hành chặt chẽ thành một đơn vị. Kubernetes lập lịch Pod lên node; kubelet trên node yêu cầu container runtime tạo sandbox và chạy các container. Pod có địa chỉ IP riêng trong mạng cluster và các container trong cùng Pod có thể giao tiếp qua `localhost`.

Các thành phần chính:

- **Pod spec:** mô tả container, image, command, port, volume, service account, security context, resource request/limit và các thuộc tính scheduling.
- **Container:** tiến trình ứng dụng hoặc sidecar chạy trong Pod.
- **Pod sandbox:** môi trường mạng và runtime cần thiết để các container cùng Pod hoạt động.
- **Volume:** vùng lưu trữ được mount vào một hoặc nhiều container trong Pod.
- **Service account:** danh tính Kubernetes mà workload có thể dùng khi gọi Kubernetes API hoặc tích hợp workload identity.
- **Node:** máy vật lý hoặc máy ảo chạy Pod và cung cấp kernel, kubelet, container runtime.
- **Controller:** đối tượng quản lý số lượng và vòng đời Pod, chẳng hạn Deployment hoặc StatefulSet.

### 1.1. Pod và container không giống nhau

| Thành phần | Phạm vi | Ý nghĩa bảo mật |
|---|---|---|
| Container | Một tiến trình/nhóm tiến trình và filesystem view riêng | Cần giới hạn user, capability, filesystem và resource |
| Pod | Một hoặc nhiều container cùng network namespace và vòng đời | Cần xem xét tương tác giữa container, volume và service account |
| Node | Kernel, kubelet, runtime và các Pod được lập lịch trên máy | Lỗi cô lập hoặc quyền host có thể ảnh hưởng nhiều Pod |
| Namespace | Phạm vi tổ chức và một số policy/RBAC của Kubernetes | Không phải ranh giới kernel hoặc network tự động |
| Cluster | Control plane, node, API và tài nguyên cluster | Quyền cluster-wide hoặc compromise control plane có phạm vi lớn |

Container trong cùng Pod không có network namespace độc lập như hai Pod riêng biệt. Chúng dùng chung IP và port space nên hai container không thể cùng bind một địa chỉ/port giống nhau trong cùng network namespace. Chúng có thể gọi nhau qua `localhost`. Volume chỉ được chia sẻ khi Pod spec mount cùng volume vào các container; filesystem root của mỗi container vẫn được cấu hình riêng.

Process namespace không nhất thiết được chia sẻ mặc định. Thuộc tính `shareProcessNamespace` có thể làm các container nhìn thấy process của nhau trong Pod; cần bật khi có lý do rõ ràng và đánh giá dữ liệu trong `/proc` cùng quyền signal/debug.

### 1.2. Pod là đối tượng ngắn hạn

Pod có thể bị xóa và tạo lại khi rollout, reschedule, node failure hoặc autoscaling. Tên Pod và IP có thể thay đổi; UID nhận diện một instance cụ thể. Vì vậy, inventory không nên chỉ ghi tên Pod tại một thời điểm. Cần liên kết Pod với owner reference, workload controller, namespace, label, revision, image digest và node.

Đánh giá cả:

- Pod template trong Deployment/StatefulSet/DaemonSet/Job/CronJob.
- Pod instance thực tế đang chạy.
- Init container, sidecar và ephemeral debug container.
- Job hoặc Pod chạy một lần, có thể không còn tồn tại khi kiểm tra sau đó.
- Pod cũ hoặc ReplicaSet revision cũ còn có thể được khởi chạy lại.

## 2. Pod như một phần của attack surface

Pod có thể bị tác động từ nhiều hướng: request của ứng dụng, event, dữ liệu volume, image, cấu hình runtime, quyền API và node. Một lỗi ở một lớp có thể tạo đường tấn công đến lớp khác.

Ví dụ các đường tác động:

- Request độc hại khai thác lỗ hổng ứng dụng trong container rồi đọc token service account được mount.
- Container bị chiếm quyền có thể truy cập volume dùng chung với sidecar hoặc init container.
- Pod có `hostPath` trỏ đến runtime socket hoặc thư mục nhạy cảm có thể mở rộng quyền lên node.
- Pod dùng `hostNetwork` hoặc host namespace có thể tương tác trực tiếp hơn với tài nguyên của node.
- Workload chạy với service account có RBAC rộng có thể đọc Secret hoặc sửa tài nguyên Kubernetes.
- Image hoặc dependency bị xâm phạm đưa mã độc vào Pod dù manifest có vẻ hợp lệ.
- Pod không có NetworkPolicy phù hợp có thể kết nối đến database, metadata endpoint hoặc dịch vụ quản trị không cần thiết.
- Resource limit thiếu có thể khiến workload tiêu thụ CPU, memory, PID hoặc ephemeral storage của node.

Kiểm kê cần nhìn Pod trong ngữ cảnh: ai tạo nó, image đến từ đâu, node nào chạy, danh tính nào được gắn, nó giao tiếp với ai và dữ liệu nào được mount.

## 3. Kiểm kê Pod và workload controller

Nên có bản ghi cho workload controller và quan sát các Pod instance được tạo ra. Controller template thường là nguồn cấu hình bền vững; Pod instance cho biết trạng thái runtime thực tế.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Cluster, namespace, Pod name, UID | Pod thuộc cluster và namespace nào? |
| Ownership | Owner reference, controller, workload revision | Đối tượng nào tạo và thay thế Pod? |
| Scheduling | Node, node pool, zone, taint/toleration, affinity | Pod chạy trên hạ tầng nào? |
| Container | Container name, image, digest, command, args | Mã nào đang chạy và từ nguồn nào? |
| Lifecycle | Init, app, sidecar, ephemeral container | Có những container nào và mục đích gì? |
| Identity | Service account, automount token, workload identity | Pod có thể đại diện cho principal nào? |
| Security context | runAsUser, capabilities, seccomp, privileged | Tiến trình có quyền gì trong container/host? |
| Host integration | hostNetwork, hostPID, hostIPC, hostPath, hostPort | Pod có chia sẻ tài nguyên host không? |
| Storage | Volume type, source, mountPath, readOnly | Dữ liệu nào được đọc/ghi? |
| Network | Pod IP, labels, Services, ingress/egress policy | Pod có thể giao tiếp với ai? |
| Secrets | Secret references, projected tokens, env vars | Bí mật nào được đưa vào runtime? |
| Resources | Requests, limits, ephemeral storage, QoS | Pod có thể tiêu thụ bao nhiêu tài nguyên? |
| Runtime | RuntimeClass, container runtime, node version | Cơ chế cô lập nào đang được dùng? |
| Policy | Pod Security Admission, admission policy, NetworkPolicy | Pod có vượt qua baseline bảo mật không? |
| Operations | Probe, restart, termination, rollout strategy | Hành vi vận hành có tạo rủi ro không? |
| Observability | Audit, logs, events, runtime alerts | Có thể phát hiện và truy vết không? |
| Ownership | Team, application, criticality, lifecycle | Ai chịu trách nhiệm và Pod còn cần không? |

### 3.1. Nguồn dữ liệu inventory

Kết hợp:

- Kubernetes API và workload manifests đã triển khai.
- GitOps/IaC repository và release pipeline.
- Container registry, image digest, signature và SBOM.
- Admission controller và Pod Security Admission configuration.
- RBAC, service account, RoleBinding và ClusterRoleBinding.
- NetworkPolicy, Service, Ingress/Gateway và CNI configuration.
- Node inventory, kubelet, container runtime và RuntimeClass.
- Cloud IAM, workload identity và secret manager.
- Audit log, runtime detection, metrics và cluster events.

Không chỉ đọc YAML trong repository. Manifest có thể khác cấu hình đã apply; mutating admission webhook có thể thêm sidecar hoặc volume; controller có thể tạo Pod khác với instance đã quan sát. Đối chiếu desired state với live state và ghi nhận thay đổi do admission/mutation.

### 3.2. Các lệnh quan sát chỉ đọc

Trong cluster và namespace thuộc phạm vi, có thể dùng các lệnh sau để quan sát Pod:

```bash
kubectl get pods -A -o wide
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

Để xem workload controller:

```bash
kubectl get deployments,statefulsets,daemonsets,jobs,cronjobs -A
kubectl get rs -n <namespace>
```

Các lệnh này đọc trạng thái cluster; quyền hiển thị phụ thuộc RBAC. Output có thể chứa tên Secret reference, image registry, annotation hoặc thông tin nội bộ. Không đưa nguyên output vào ticket/log công khai. Không dùng `kubectl exec`, `debug`, `port-forward` hoặc tạo Pod thử nghiệm nếu chưa được phê duyệt vì các thao tác đó có thể thay đổi trạng thái hoặc mở đường truy cập.

## 4. Ranh giới cô lập của Pod

Kubernetes dựa vào Linux namespaces, cgroups, capabilities, seccomp, LSM và container runtime để cô lập workload. Các cơ chế này giảm khả năng một container ảnh hưởng đến host hoặc workload khác, nhưng không biến container thành máy ảo có kernel riêng.

### 4.1. Chia sẻ trong cùng Pod

- Các container chia sẻ network namespace, Pod IP và port space.
- Các container có thể giao tiếp qua `localhost`.
- Volume được khai báo có thể được mount vào một hoặc nhiều container.
- Process namespace chỉ được chia sẻ khi cấu hình cho phép, ví dụ `shareProcessNamespace: true`.
- Container vẫn có filesystem root và security context riêng, nhưng quyền truy cập vào volume dùng chung phụ thuộc mount và permission.

Sidecar có thể đọc hoặc ghi dữ liệu của ứng dụng nếu cùng mount volume. Một container bị xâm phạm có thể gọi cổng localhost của container khác trong Pod. Vì vậy, không nên đặt container có mức tin cậy khác nhau vào cùng Pod nếu chúng không cần chia sẻ network/volume hoặc có thể tác động lẫn nhau.

### 4.2. Ranh giới giữa Pod và node

Container chia sẻ kernel của node. Một lỗ hổng kernel hoặc runtime có thể ảnh hưởng nhiều workload. Cấu hình host namespace, privileged mode, device access và hostPath có thể làm giảm mạnh hiệu lực cô lập.

Với workload đa tenant hoặc xử lý dữ liệu rất nhạy cảm, cân nhắc:

- Tách node pool hoặc cluster theo mức tin cậy.
- Dùng RuntimeClass với sandbox runtime như gVisor hoặc Kata Containers khi tương thích và được vận hành đúng.
- Hạn chế workload không tin cậy chạy chung node với workload đặc quyền.
- Không cho workload thông thường chạy trên control-plane node.
- Dùng node taint/label và admission policy để giới hạn placement.

Runtime sandbox không thay thế patching, RBAC, network policy và least privilege. Cần xác minh runtime class thực sự được node hỗ trợ và được Pod sử dụng.

### 4.3. Namespace không phải ranh giới bảo mật hoàn chỉnh

Kubernetes Namespace giúp tổ chức tài nguyên, áp dụng quota, policy và RBAC theo phạm vi. Nhưng Namespace không tự động tạo kernel riêng, network isolation hoặc tách biệt Secret. Pod trong các namespace khác nhau có thể giao tiếp nếu network policy cho phép; service account và cluster-scoped permission vẫn có thể tạo đường vượt phạm vi.

Với multi-tenancy, cần phối hợp namespace isolation, RBAC, Pod Security Admission, NetworkPolicy, quota, node separation và policy cho storage/secret. Với tenant có mức tin cậy khác biệt lớn, cluster riêng hoặc tài khoản cloud riêng có thể phù hợp hơn.

## 5. Service account và quyền Kubernetes API

Mỗi Pod có thể chạy dưới một Kubernetes service account. Nếu token được mount và Pod có thể kết nối API server, tiến trình trong container có thể sử dụng token đó để thực hiện các hành động mà RBAC cho phép.

### 5.1. Nguyên tắc service account

- Dùng service account riêng cho workload hoặc nhóm chức năng có cùng quyền.
- Không dùng `default` service account với quyền rộng.
- Tắt tự động mount token nếu ứng dụng không cần gọi Kubernetes API:

```yaml
spec:
  automountServiceAccountToken: false
```

- Nếu cần API access, dùng projected service account token ngắn hạn với audience và thời hạn phù hợp theo nền tảng.
- Chỉ cấp Role/RoleBinding trong namespace cần thiết; tránh ClusterRoleBinding rộng.
- Không cấp quyền `create pods`, `pods/exec`, `pods/attach`, `pods/portforward`, `secrets`, `serviceaccounts/token` hoặc quyền sửa RBAC nếu workload không cần.
- Kiểm tra quyền thực tế của service account và các binding kế thừa.

Quyền tạo Pod trong một namespace có thể tạo đường truy cập đến tài nguyên mà người dùng không được đọc trực tiếp, ví dụ bằng cách tạo workload gắn Secret hoặc dùng service account đã có quyền trong namespace đó. Do vậy, quyền `create` trên Pod/Deployment cần được đánh giá như một quyền có thể dẫn đến thực thi workload, không chỉ là quyền tạo một object thông thường.

### 5.2. Workload identity cho cloud service

Nếu Pod cần truy cập cloud API, ưu tiên workload identity hoặc cơ chế federation do nền tảng hỗ trợ thay cho access key tĩnh. Gắn danh tính theo service account, namespace và workload cụ thể; giới hạn audience, resource và action. Không mount credential dùng chung cho cả node hoặc toàn cluster.

Rà soát cả đường truy cập metadata service của cloud VM. Nếu Pod có thể gọi metadata endpoint của node, nó có thể nhận credential node tùy cấu hình. Dùng cơ chế bảo vệ metadata, network policy/egress controls và workload identity đúng chuẩn; không dựa vào việc ứng dụng “không biết URL metadata”.

### 5.3. Kiểm tra quyền service account

Các câu hỏi cần trả lời:

- Pod dùng service account nào và token có được mount không?
- Token có audience và expiry phù hợp không?
- Service account có RoleBinding hoặc ClusterRoleBinding nào?
- Có thể đọc Secret, tạo Pod, exec vào Pod hoặc sửa workload khác không?
- Có thể sửa NetworkPolicy, RoleBinding, admission config hoặc node resource không?
- Workload identity cloud ánh xạ đến principal nào và có quyền gì?

## 6. Security context và quyền của container

Security context xác định một phần quyền và thuộc tính bảo mật của Pod/container. Có thuộc tính ở cấp Pod và thuộc tính chỉ áp dụng cho từng container. Cần xem cả hai cấp vì container có thể override một số thiết lập.

### 6.1. Chạy bằng user không đặc quyền

Ưu tiên chạy tiến trình bằng UID/GID không phải root. Có thể đặt `runAsNonRoot: true`, `runAsUser` và `runAsGroup` ở cấp Pod hoặc container. Image cần được xây dựng để hỗ trợ user đó, thư mục ứng dụng và volume cần có permission phù hợp.

Không giả định `runAsNonRoot` tự động giải quyết mọi quyền host. Root trong container thông thường không đồng nghĩa root trên host, nhưng vẫn có thể gây rủi ro nếu có capability, privileged mode, hostPath hoặc lỗ hổng runtime/kernel.

### 6.2. Tắt privilege escalation và giảm Linux capabilities

Với container không cần đặc quyền:

- Đặt `allowPrivilegeEscalation: false`.
- Drop toàn bộ Linux capabilities bằng `capabilities.drop: ["ALL"]`.
- Chỉ thêm lại capability cụ thể nếu có yêu cầu được phê duyệt.
- Tránh `CAP_SYS_ADMIN`, `CAP_SYS_PTRACE`, `CAP_NET_ADMIN` và capability có tác động rộng nếu không thật sự cần.
- Không đặt `privileged: true` cho workload thông thường.

`allowPrivilegeEscalation: false` ngăn một số đường nâng quyền qua setuid/setgid hoặc file capability, nhưng không thay thế việc giảm capability và chạy non-root.

### 6.3. Read-only root filesystem

`readOnlyRootFilesystem: true` giúp ngăn ứng dụng sửa filesystem root của container trong runtime. Nếu ứng dụng cần ghi tệp tạm, mount một `emptyDir` riêng vào đúng thư mục cần thiết và đặt giới hạn dung lượng. Không chuyển toàn bộ root filesystem sang writable chỉ để giải quyết một thư mục tạm.

### 6.4. Seccomp và Linux Security Modules

Ưu tiên `seccompProfile: RuntimeDefault` nếu runtime hỗ trợ. Seccomp giới hạn syscall mà tiến trình có thể gọi. AppArmor hoặc SELinux có thể bổ sung policy cho thao tác filesystem/process theo cấu hình node. Tính khả dụng và cách khai báo phụ thuộc Kubernetes version, runtime và hệ điều hành; cần kiểm tra cluster thực tế.

### 6.5. Các thuộc tính host cần tránh

| Thuộc tính | Tác động | Hướng xử lý |
|---|---|---|
| `privileged: true` | Cấp quyền gần với host và mở rộng device/capability access | Không dùng cho ứng dụng thông thường; tách workload đặc quyền |
| `hostNetwork: true` | Pod dùng network namespace của node | Chỉ dùng khi có lý do vận hành cụ thể và giới hạn node/source |
| `hostPID: true` | Pod có thể nhìn thấy process của host | Tránh; nếu cần agent đặc quyền phải có policy riêng |
| `hostIPC: true` | Chia sẻ IPC namespace của host | Tránh cho workload thông thường |
| `hostPath` | Mount đường dẫn filesystem của node | Tránh; nếu bắt buộc, giới hạn path, read-only và node pool |
| `hostPort` | Bind port trực tiếp trên node | Tránh nếu Service/Ingress có thể đáp ứng |
| `shareProcessNamespace: true` | Container trong Pod có thể nhìn thấy process của nhau | Chỉ bật khi sidecar cần phối hợp và được đánh giá |

## 7. Pod Security Standards và admission policy

Pod Security Standards (PSS) định nghĩa các mức kiểm soát cấu hình Pod phổ biến. Pod Security Admission (PSA) là cơ chế admission tích hợp trong Kubernetes để áp dụng các mức này theo namespace. Ba mức thường được nhắc đến:

- **Privileged:** không áp dụng các hạn chế PSS; dành cho workload cần quyền rộng và phải được quản lý rất chặt.
- **Baseline:** ngăn nhiều cấu hình privilege escalation phổ biến, nhưng vẫn cho phép một số cấu hình cần thiết cho workload thông thường.
- **Restricted:** áp dụng tập hạn chế chặt hơn, khuyến khích non-root, seccomp, giảm capabilities và các thuộc tính an toàn.

Có thể cấu hình namespace labels để enforce, audit và warn theo mức phù hợp. Ví dụ minh họa:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: payments
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Trước khi enforce, rà soát workload hiện có và xử lý các ngoại lệ. Label version có thể được pin theo phiên bản Kubernetes để tránh thay đổi hành vi ngoài dự kiến khi cluster nâng cấp. PSA/PSS là baseline cho Pod spec, không bao phủ mọi rủi ro của ứng dụng, RBAC, image, network, secret hoặc node.

### 7.1. Admission control bổ sung

Có thể dùng policy engine như ValidatingAdmissionPolicy, Gatekeeper hoặc Kyverno để áp dụng yêu cầu riêng: image registry được phép, image digest, signature verification, cấm hostPath, cấm privileged, yêu cầu resource limit, service account cụ thể hoặc volume read-only. Chọn một cơ chế có owner và quy trình thay đổi rõ ràng; tránh nhiều policy chồng chéo nhưng không ai chịu trách nhiệm.

Admission policy cần được kiểm tra ở cả create và update, đồng thời xem xét subresource hoặc controller có thể tạo Pod. Nếu policy chỉ kiểm tra Deployment nhưng không kiểm tra Pod thực tế, một loại workload khác có thể đi vòng.

## 8. Image và chuỗi cung ứng container

Pod chạy image được tham chiếu trong Pod spec. Nếu image bị thay đổi, lấy từ registry không đáng tin hoặc chứa dependency độc hại, cấu hình Pod tốt vẫn có thể chạy mã không an toàn.

Kiểm soát nên có:

- Dùng registry được tổ chức quản lý và allowlist repository.
- Pin image bằng digest (`@sha256:...`) để xác định nội dung bất biến; tránh tag `latest` cho workload production.
- Xác minh chữ ký image và provenance theo quy trình của tổ chức.
- Tạo SBOM và quét lỗ hổng cho image/base image.
- Dùng build pipeline có identity riêng, quyền tối thiểu và bảo vệ artifact.
- Hạn chế quyền push vào production repository.
- Quản lý imagePullSecret an toàn nếu registry cần xác thực; không nhúng credential trong manifest công khai.
- Cập nhật base image và runtime dependencies, có quy trình rebuild/redeploy.
- Xác minh image thực tế của Pod khớp với digest được phê duyệt.

`imagePullPolicy: Always` không thay thế pin digest hoặc signature verification. Tag có thể trỏ đến nội dung khác giữa các lần pull; digest giúp gắn workload với nội dung cụ thể. Registry, admission và runtime cần phối hợp để bảo đảm image được phê duyệt là image thực sự chạy.

### 8.1. Init container và sidecar

Init container chạy trước container ứng dụng theo thứ tự khai báo và có thể chuẩn bị dữ liệu, permission hoặc cấu hình. Sidecar chạy cùng Pod để hỗ trợ logging, proxy, telemetry hoặc service mesh. Cả hai đều là code được thực thi và cần kiểm kê image, quyền, network, volume mount và resource limit.

Không cấp cho sidecar quyền rộng hơn ứng dụng nếu không cần. Nếu sidecar mount volume chứa dữ liệu nhạy cảm, xem xét liệu sidecar có thực sự cần đọc/ghi toàn bộ nội dung không. Init container có thể để lại dữ liệu hoặc file permission mà container chính sử dụng; đánh giá cả quá trình khởi tạo.

### 8.2. Ephemeral container và debug

Ephemeral container hỗ trợ debug Pod đang chạy và có thể được thêm qua subresource `ephemeralcontainers`. Quyền này nhạy cảm vì người có thể inject công cụ debug vào workload, quan sát process hoặc truy cập volume tùy cấu hình. Giới hạn quyền `update` trên `pods/ephemeralcontainers`, ghi audit và dùng quy trình break-glass có thời hạn.

## 9. Volume, filesystem và Secret

Volume có thể là `emptyDir`, ConfigMap, Secret, PersistentVolumeClaim, CSI volume, projected volume hoặc hostPath. Mỗi loại có nguồn, quyền và vòng đời khác nhau.

| Loại volume | Mục đích | Rủi ro/kiểm soát |
|---|---|---|
| `emptyDir` | Dữ liệu tạm trong vòng đời Pod | Giới hạn dung lượng; có thể dùng memory-backed nhưng cần tính vào memory |
| ConfigMap | Cấu hình không bí mật | Không lưu password/token; giới hạn quyền và nội dung |
| Secret | Credential, key hoặc dữ liệu nhạy cảm | RBAC, encryption at rest, mount tối thiểu và rotation |
| PVC/PV | Dữ liệu bền vững | Access mode, storage class, encryption, snapshot và tenant separation |
| CSI | Storage hoặc secret integration qua driver | Kiểm tra driver, node plugin, quyền và supply chain |
| Projected | Gộp service account token/config/downward API | Giới hạn audience, expiry và các trường được chiếu |
| `hostPath` | Truy cập filesystem node | Rủi ro host compromise; tránh hoặc giới hạn cực chặt |

### 9.1. Secret trong Pod

Kubernetes Secret không nên được xem là an toàn chỉ vì giá trị hiển thị dạng Base64 trong manifest. Base64 là encoding, không phải encryption. Cần bật encryption at rest cho datastore theo khả năng của cluster, giới hạn RBAC đọc Secret, bảo vệ backup/etcd và audit thao tác truy cập.

Chỉ mount Secret cần thiết vào container cần dùng. Tránh đưa secret vào mọi container qua `envFrom`; biến môi trường có thể bị lộ qua debug, crash dump hoặc công cụ chẩn đoán. Nếu dùng volume, mount vào path cụ thể và read-only. Không ghi secret ra log hoặc image layer. Cân nhắc external secret manager/CSI provider với workload identity và rotation.

### 9.2. Mount và quyền filesystem

- Mount volume read-only khi ứng dụng chỉ cần đọc.
- Không mount cùng volume nhạy cảm vào sidecar nếu không cần.
- Tránh mount `/`, `/etc`, `/var/run` hoặc runtime socket của host.
- Kiểm tra `fsGroup`, UID/GID, mode và quyền ghi thực tế.
- Giới hạn `emptyDir` bằng `sizeLimit` và resource quota phù hợp.
- Không dùng mount propagation rộng nếu không có lý do rõ ràng.

## 10. Network exposure và NetworkPolicy

Pod có Pod IP trong mạng cluster. `containerPort` trong manifest chủ yếu mô tả cổng ứng dụng và hỗ trợ một số cơ chế cấu hình; tự khai báo `containerPort` không tự mở port ra Internet. Việc công bố phụ thuộc Service, Ingress/Gateway, load balancer, hostPort và network routing.

Kiểm kê cần xác định:

- Service nào chọn Pod qua label selector.
- Ingress/Gateway hoặc load balancer route đến Service nào.
- Có dùng `hostPort`, `hostNetwork`, NodePort hoặc LoadBalancer không.
- Pod nhận lưu lượng từ namespace, workload hoặc external source nào.
- Pod được phép gọi database, DNS, metadata endpoint và API nội bộ nào.
- NetworkPolicy có được CNI thực thi hay không.

### 10.1. Default deny và allowlist

NetworkPolicy có thể giới hạn ingress/egress ở lớp L3/L4 theo Pod/namespace selector và IP block. Một chiến lược phổ biến là default deny cho namespace/workload, sau đó mở đúng luồng cần thiết. Cần kiểm tra CNI hỗ trợ và thực thi NetworkPolicy; chỉ tạo resource không bảo đảm dataplane đang enforce.

Ví dụ minh họa policy chỉ cho phép gateway gọi API Pod trên TCP 8080 và cho API gọi DNS cùng database. Label selector và namespace label phải khớp với cluster thực tế:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: api-restricted-traffic
  namespace: payments
spec:
  podSelector:
    matchLabels:
      app: payments-api
  policyTypes:
    - Ingress
    - Egress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: edge
          podSelector:
            matchLabels:
              app: api-gateway
      ports:
        - protocol: TCP
          port: 8080
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: data
          podSelector:
            matchLabels:
              app: postgres
      ports:
        - protocol: TCP
          port: 5432
```

Đây là ví dụ policy theo selector; tên label DNS và cách CNI xử lý cần được xác minh trong cluster. Một số hệ thống DNS chạy ngoài Pod selector thông thường hoặc dùng node-local DNS. Policy này cũng không tự tạo TLS, xác thực ứng dụng hoặc authorization dữ liệu. Cần kết hợp mTLS/service identity và kiểm soát ở tầng ứng dụng khi phù hợp.

### 10.2. Egress và metadata service

Pod có thể gọi các địa chỉ nội bộ hoặc metadata endpoint nếu route cho phép. Đặc biệt, ứng dụng có chức năng fetch URL, webhook proxy hoặc image importer cần bảo vệ SSRF. Giới hạn egress đến destination cần thiết; chặn loopback/link-local/private range nếu không phải đích hợp lệ; kiểm tra DNS resolution và redirect. Không để Pod thông thường truy cập metadata endpoint của node nếu không cần.

## 11. Scheduling, node placement và runtime class

Pod spec có thể điều khiển vị trí chạy thông qua `nodeSelector`, node affinity, pod affinity/anti-affinity, taints/tolerations và topology spread. Những thuộc tính này ảnh hưởng đến ranh giới tin cậy vì Pod có thể được đặt lên node có phần cứng, quyền hoặc workload khác biệt.

Các điểm cần kiểm tra:

- Pod có thể được lập lịch lên node pool nào?
- Có label node nào do workload hoặc tenant có thể tự gán không?
- Taint/toleration có bị dùng để đưa workload không tin cậy vào node đặc quyền không?
- Workload có chạy trên control-plane node hoặc node chứa dữ liệu nhạy cảm không?
- RuntimeClass có được hỗ trợ và thực sự áp dụng không?
- Có tách node pool cho workload privileged, storage, ingress hoặc multi-tenant không?
- Pod disruption, eviction và rescheduling có tạo ra đường chạy trên node khác mức tin cậy không?

Không tin label do người dùng workload tự kiểm soát để quyết định node bảo mật. Label node quan trọng nên được quản lý bởi control plane/operator có quyền và được bảo vệ bằng admission/RBAC. Với workload nhạy cảm, dùng node label/taint riêng và policy ngăn người không có quyền sửa scheduling constraints.

## 12. Resource limits và khả năng sẵn sàng

Pod không có request/limit phù hợp có thể ảnh hưởng node và workload khác. Một container có thể tiêu thụ CPU, memory, PID, ephemeral storage hoặc tạo quá nhiều log/connection.

Các kiểm soát cần có:

- CPU và memory requests để scheduler tính toán tài nguyên.
- CPU và memory limits phù hợp với profile ứng dụng.
- Ephemeral storage request/limit cho dữ liệu tạm và log trên node.
- PID limit ở runtime/node khi nền tảng hỗ trợ.
- Namespace ResourceQuota và LimitRange.
- Giới hạn concurrency, queue depth và connection đến downstream.
- Timeout, retry và circuit breaker để tránh khuếch đại lỗi.
- Readiness/liveness/startup probe được thiết kế đúng mục đích.

CPU limit quá thấp có thể gây throttling; memory limit quá thấp có thể khiến container bị OOMKilled. Ngược lại, không có giới hạn có thể cho phép một workload ảnh hưởng node. Đặt ngưỡng dựa trên quan sát và tải dự kiến, không sao chép cùng giá trị cho mọi Pod.

### 12.1. Probe và lifecycle hook

Readiness probe quyết định Pod có nhận traffic qua Service hay không; liveness probe giúp phát hiện tiến trình không còn hoạt động đúng; startup probe dành cho ứng dụng khởi động lâu. Cấu hình probe sai có thể tạo restart loop hoặc đưa Pod chưa sẵn sàng vào phục vụ. Lifecycle hook và termination grace period cần được kiểm tra để tránh xử lý request dở dang, mất dữ liệu hoặc bỏ qua bước cleanup.

## 13. Observability và runtime detection

Kubernetes audit log ghi lại request đến API server, còn container log và runtime telemetry cho biết hoạt động của workload. Cần kết hợp để truy vết ai tạo Pod, ai sửa spec, image nào chạy và hành động nào xảy ra trong container.

Sự kiện nên theo dõi:

- Tạo, sửa, xóa Pod và workload controller.
- Thay đổi service account, RoleBinding, ClusterRoleBinding và Secret reference.
- Pod chạy privileged, hostNetwork, hostPID, hostPath hoặc capability bất thường.
- Image registry/digest mới hoặc image không có signature/provenance.
- Thêm ephemeral container, exec, attach hoặc port-forward.
- Pod được schedule lên node pool nhạy cảm hoặc node không dự kiến.
- Network connection bất thường, DNS query lạ và egress đến metadata/private admin endpoint.
- Process, file, binary hoặc syscall bất thường theo runtime detection policy.
- OOMKilled, restart loop, eviction, CPU/memory/ephemeral storage tăng bất thường.
- Pod Security Admission hoặc admission policy từ chối cấu hình.

Log cần liên kết Pod UID, namespace, owner workload, node, container ID, image digest và request/audit identity. Không log token service account, Secret value hoặc payload nhạy cảm. Bảo vệ log tập trung khỏi bị xóa bởi quyền trong Pod.

## 14. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động có thể xảy ra |
|---|---|---|
| Ứng dụng nhận request độc hại | Lỗ hổng ứng dụng và token service account được mount | Chiếm tiến trình → dùng token → gọi Kubernetes API theo RBAC |
| Container trong Pod bị chiếm | Volume chia sẻ chứa dữ liệu hoặc socket nhạy cảm | Truy cập dữ liệu sidecar hoặc điều khiển thành phần khác trong Pod |
| Pod được phép tạo tùy ý | Admission yếu và namespace chứa Secret/service account nhạy cảm | Tạo Pod mới → mount Secret hoặc dùng service account có quyền |
| Container privileged | Host namespace/device/capability rộng | Từ container tác động đến node hoặc workload khác |
| HostPath mount runtime socket | Container có quyền truy cập socket | Gửi lệnh đến container runtime và ảnh hưởng workload trên node |
| Image bị xâm phạm | Registry/build pipeline không được bảo vệ | Mã độc chạy với quyền và network của Pod |
| NetworkPolicy thiếu | Pod có thể truy cập dịch vụ nội bộ không cần thiết | Di chuyển ngang đến database, admin API hoặc metadata endpoint |
| Node kernel/runtime yếu | Pod có thể khai thác lỗ hổng runtime/kernel | Vượt ranh giới container đến node và các workload khác |

Đây là các đường tấn công có điều kiện, không phải kết quả tự động của việc chạy Pod. Khi đánh giá, cần xác minh từng mắt xích: quyền tạo workload, admission, token/Secret, runtime, network route, node placement và khả năng truy cập tài nguyên.

## 15. Ví dụ Pod với cấu hình bảo mật cơ bản

Ví dụ sau minh họa một Pod ứng dụng không cần gọi Kubernetes API, chạy non-root, giảm capability, dùng seccomp mặc định, root filesystem read-only và giới hạn tài nguyên. Image digest, UID/GID, probe và đường dẫn cần được thay bằng giá trị phù hợp với ứng dụng thật.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: payments-api
  namespace: payments
  labels:
    app: payments-api
spec:
  serviceAccountName: payments-api-runtime
  automountServiceAccountToken: false
  hostNetwork: false
  hostPID: false
  hostIPC: false
  shareProcessNamespace: false
  terminationGracePeriodSeconds: 30
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: registry.example.com/payments/api@sha256:REPLACE_WITH_APPROVED_DIGEST
      imagePullPolicy: IfNotPresent
      ports:
        - name: http
          containerPort: 8080
          protocol: TCP
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
          ephemeral-storage: 64Mi
        limits:
          cpu: 500m
          memory: 512Mi
          ephemeral-storage: 256Mi
      startupProbe:
        httpGet:
          path: /health/startup
          port: http
        periodSeconds: 5
        failureThreshold: 24
      readinessProbe:
        httpGet:
          path: /health/ready
          port: http
        periodSeconds: 5
      livenessProbe:
        httpGet:
          path: /health/live
          port: http
        periodSeconds: 10
      volumeMounts:
        - name: tmp
          mountPath: /tmp
  volumes:
    - name: tmp
      emptyDir:
        sizeLimit: 128Mi
```

Điểm cần xác minh:

- Service account `payments-api-runtime` không có quyền rộng; token không tự mount vì ứng dụng không cần Kubernetes API.
- Image được pin bằng digest đã phê duyệt và registry được tin cậy.
- Image thực sự hỗ trợ UID/GID 10001 và ghi được vào volume `/tmp`.
- Không có privileged, host namespace, hostPath hoặc hostPort.
- Runtime hỗ trợ `RuntimeDefault` seccomp và policy admission cho phép cấu hình.
- Resource limits/probes phù hợp với profile thực tế; endpoint health không tiết lộ thông tin nhạy cảm.
- NetworkPolicy giới hạn ingress/egress theo đúng luồng nghiệp vụ.

## 16. Ví dụ bản ghi Pod attack surface

Inventory nên lưu cả cấu hình mong muốn và trạng thái runtime. Ví dụ YAML sau mô tả các thuộc tính quan trọng của một workload:

```yaml
pod_attack_surface:
  id: POD-PAYMENTS-API-001
  cluster: production-cluster
  namespace: payments
  workload:
    kind: Deployment
    name: payments-api
    revision: approved-release
  pod:
    labels:
      app: payments-api
    service_account: payments-api-runtime
    automount_service_account_token: false
    node_pool: application-pool
    runtime_class: default
  containers:
    - name: api
      image: registry.example.com/payments/api
      image_digest: sha256:approved-digest
      run_as_non_root: true
      privileged: false
      allow_privilege_escalation: false
      read_only_root_filesystem: true
      capabilities_drop_all: true
      seccomp: RuntimeDefault
  host_access:
    host_network: false
    host_pid: false
    host_ipc: false
    host_path: none
    host_port: none
  storage:
    secret_mounts: none
    writable_volumes:
      - /tmp
    persistent_data: application-managed-pvc
  network:
    ingress_policy: gateway-only
    egress_policy: dns-and-approved-data-service
    network_policy_enforced: true
  resources:
    requests_and_limits: configured
    ephemeral_storage_limit: configured
  controls:
    pod_security_standard: restricted
    image_signature_verification: required
    admission_policy: enforced
    runtime_monitoring: enabled
  ownership:
    owner_team: payments-platform
    criticality: high
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
```

Các giá trị chỉ minh họa cấu trúc inventory. Cần xác minh `network_policy_enforced` từ CNI thực tế, `image_signature_verification` từ admission/runtime policy và `pod_security_standard` từ namespace labels/admission configuration, không chỉ dựa vào trường khai báo trong hồ sơ.

## 17. Kiểm thử Pod security có phạm vi

Kiểm thử phải giới hạn theo cluster, namespace, workload, node pool và tài khoản được phê duyệt. Bắt đầu bằng đọc manifest, admission policy và RBAC; chỉ thực hiện thao tác runtime hoặc thay đổi workload trong môi trường thử nghiệm.

Các bước xác minh phù hợp:

1. Đối chiếu Pod instance với controller template, revision và image digest.
2. Kiểm tra service account, automount token, RoleBinding và quyền thực tế.
3. Xác minh Pod Security Admission và admission policy có chặn cấu hình privileged/hostPath ngoài policy.
4. Kiểm tra runAsNonRoot, user/group, capabilities, privilege escalation, seccomp và read-only root filesystem.
5. Kiểm tra hostNetwork, hostPID, hostIPC, hostPath, hostPort, device và runtime socket.
6. Rà soát volume mount, Secret reference, projected token, fsGroup và quyền ghi.
7. Xác minh image registry, digest, signature, SBOM và kết quả scan.
8. Kiểm tra Service, Ingress/Gateway, NetworkPolicy và egress từ Pod theo scope.
9. Xác minh resource request/limit, quota, probe, retry và hành vi khi OOM/eviction.
10. Kiểm tra node placement, RuntimeClass và mức cô lập phù hợp với loại workload.
11. Rà soát quyền exec/attach/port-forward/ephemeralcontainers và audit log.
12. Xác minh log không chứa Secret, token hoặc payload nhạy cảm.

Không tạo Pod privileged, mount host filesystem hoặc thử khai thác container escape trên production. Dùng fixture và cluster lab được phê duyệt để xác minh admission, runtime isolation và NetworkPolicy. Không chạy `kubectl exec` hoặc debug container trên workload của tenant khác nếu chưa có quyền và mục đích cụ thể.

## 18. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Container chạy privileged | Có thể tác động sâu đến node và thiết bị | Loại bỏ; tách workload đặc quyền và áp policy riêng |
| `hostPath` trỏ đến host root hoặc runtime socket | Truy cập filesystem/runtime của node | Thay bằng volume phù hợp; nếu bắt buộc, giới hạn path và quyền |
| `hostNetwork`, `hostPID` hoặc `hostIPC` không cần thiết | Giảm cô lập giữa Pod và node | Tắt và dùng Service/volume/network riêng |
| Service account token tự mount nhưng không cần | Tăng cơ hội đánh cắp token khi container bị chiếm | `automountServiceAccountToken: false` hoặc projected token tối thiểu |
| Service account có quyền cluster-wide | Compromise Pod có thể ảnh hưởng nhiều namespace/tài nguyên | RBAC least privilege, RoleBinding hẹp và tách identity |
| Người dùng có quyền tạo Pod tùy ý | Có thể mount Secret hoặc chọn service account trong namespace | Hạn chế create workload và enforce admission policy |
| Root filesystem writable, chạy root và capability rộng | Tăng khả năng thay đổi môi trường và tác động khi bị khai thác | Non-root, read-only rootfs, drop capabilities và seccomp |
| Image dùng tag mutable hoặc registry không tin cậy | Nội dung chạy có thể thay đổi hoặc bị xâm phạm | Pin digest, signature/provenance và registry allowlist |
| NetworkPolicy thiếu hoặc CNI không enforce | Pod có thể kết nối rộng đến tài nguyên nội bộ | Default deny, allowlist và xác minh dataplane |
| Secret mount vào mọi container | Sidecar hoặc container phụ có thể đọc credential không cần thiết | Mount tối thiểu theo container và rotation |
| Không có resource limit | Một Pod có thể gây cạn tài nguyên node | Requests/limits, quota và giám sát |
| Ephemeral container/exec không được kiểm soát | Có thể quan sát hoặc can thiệp workload | RBAC hẹp, approval, audit và thời hạn |
| Workload không tin cậy chạy chung node nhạy cảm | Tăng tác động nếu có lỗi kernel/runtime | Tách node pool hoặc dùng sandbox runtime phù hợp |

Ưu tiên cao với Pod có quyền host, service account mạnh, Secret nhạy cảm, network reachability rộng hoặc chạy trên node chứa workload quan trọng. Một cấu hình non-root đơn lẻ không đủ để đánh giá an toàn; cần xem toàn bộ Pod spec, RBAC, image, network và node boundary.

## 19. Vòng đời và quản lý ngoại lệ

Pod thay đổi thường xuyên, do đó kiểm soát cần gắn với template và pipeline thay vì chỉ kiểm tra một instance. Khi workload thay đổi image, service account, volume, port, security context hoặc node placement, cần rà soát lại attack surface.

Một vòng đời tham khảo:

1. **Đăng ký:** xác định owner, namespace, workload controller, dữ liệu và mức criticality.
2. **Thiết kế:** chọn image, service account, security context, volume, network và resource profile.
3. **Rà soát:** kiểm tra RBAC, admission, supply chain, node placement và downstream access.
4. **Phê duyệt:** xem xét ngoại lệ privileged, hostPath, host namespace, token hoặc quyền rộng.
5. **Triển khai:** áp manifest qua pipeline/GitOps có kiểm soát và lưu revision.
6. **Vận hành:** giám sát Pod runtime, image digest, node, network và audit event.
7. **Rà soát định kỳ:** đối chiếu desired/live state và loại bỏ quyền/volume không còn cần.
8. **Ngừng sử dụng:** scale down/xóa workload, thu hồi service account/Secret/RBAC và dọn tài nguyên liên quan.

Ngoại lệ cần có Pod/workload cụ thể, lý do kỹ thuật, owner, phạm vi node/namespace, kiểm soát thay thế, ngày hết hạn và audit. Tránh policy cho phép privileged hoặc hostPath trên toàn cluster chỉ vì một DaemonSet cần truy cập host.

Các thay đổi cần kích hoạt rà soát gồm thêm container/sidecar, image registry hoặc digest mới, service account mới, quyền RBAC mở rộng, volume/Secret mount mới, host namespace bật, NetworkPolicy thay đổi, RuntimeClass thay đổi và node pool mới.

## 20. Checklist kiểm kê Pod

- [ ] Đã kiểm kê Pod instance và workload controller tạo ra nó.
- [ ] Có cluster, namespace, owner, UID, revision, node và image digest.
- [ ] Đã liệt kê app container, init container, sidecar và ephemeral container.
- [ ] Hiểu rõ container nào chia sẻ network namespace, volume và process namespace.
- [ ] Service account riêng, RBAC tối thiểu và token không tự mount nếu không cần.
- [ ] Quyền tạo Pod, exec, attach, port-forward và ephemeralcontainers được giới hạn.
- [ ] Workload identity cloud được ánh xạ hẹp và không dùng credential tĩnh rộng.
- [ ] Container chạy non-root khi có thể, privilege escalation tắt và capabilities được drop.
- [ ] `readOnlyRootFilesystem` bật khi ứng dụng hỗ trợ; writable path được mount riêng.
- [ ] Seccomp RuntimeDefault và LSM policy được áp dụng theo khả năng runtime.
- [ ] Không dùng privileged, hostNetwork, hostPID, hostIPC, hostPath hoặc hostPort ngoài ngoại lệ.
- [ ] Pod Security Admission/PSS và admission policy được enforce ở namespace phù hợp.
- [ ] Image đến từ registry được phép, pin digest và có quy trình signature/SBOM/scan.
- [ ] Volume và Secret mount theo nguyên tắc tối thiểu; encryption at rest và RBAC được kiểm tra.
- [ ] Service, Ingress/Gateway và NetworkPolicy giới hạn ingress/egress; CNI thực sự enforce.
- [ ] Node placement và RuntimeClass phù hợp với mức tin cậy của workload.
- [ ] CPU, memory, ephemeral storage, PID và concurrency có giới hạn phù hợp.
- [ ] Probe, retry, termination và lifecycle hook không gây gián đoạn hoặc xử lý sai.
- [ ] Audit log, runtime monitoring và alert bao phủ thay đổi spec cùng hành vi bất thường.
- [ ] Kiểm thử được thực hiện trong cluster/namespace/node thuộc phạm vi phê duyệt.
- [ ] Ngoại lệ có owner, lý do, kiểm soát thay thế và thời hạn.

## Kết luận

Pod là đơn vị triển khai quan trọng của Kubernetes và kết nối nhiều ranh giới bảo mật: image, container, service account, volume, network, node và control plane. Kiểm kê cần theo dõi cả workload template lẫn Pod instance, phân biệt quyền invoke/API với quyền execution, hiểu rõ các tài nguyên được chia sẻ và xác minh cấu hình thực tế. Non-root, capability tối thiểu, seccomp, read-only filesystem, Pod Security Admission, image digest/signature, Secret mount tối thiểu, NetworkPolicy và resource limits giúp giảm bề mặt tấn công. Với workload đặc quyền hoặc đa tenant, cần tách node/runtime phù hợp và quản lý ngoại lệ theo vòng đời. Khi mọi Pod có owner, danh tính, đường mạng, nguồn image và bằng chứng kiểm soát rõ ràng, tổ chức có thể giảm nguy cơ một container bị xâm phạm trở thành đường đi đến node, namespace hoặc tài nguyên cloud khác.
