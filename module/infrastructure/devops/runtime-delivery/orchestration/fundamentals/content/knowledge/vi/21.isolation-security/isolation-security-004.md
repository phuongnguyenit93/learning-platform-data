# Đánh giá rủi ro dùng mạng hoặc namespace của nút thực thi

Kubernetes thường tạo ranh giới mạng và tiến trình riêng cho Pod. Một Pod thông thường có IP riêng, dùng network namespace riêng và không nhìn thấy toàn bộ tiến trình của node. Tuy nhiên, một số workload hạ tầng cần truy cập trực tiếp tài nguyên của node. Kubernetes cho phép Pod dùng các host namespace như `hostNetwork`, `hostPID` và `hostIPC`.

Các tùy chọn này hữu ích cho một số thành phần như CNI, node monitoring, log collector hoặc node-level agent. Chúng cũng làm giảm mức cô lập giữa workload và node. Nếu container bị xâm nhập, kẻ tấn công có thể quan sát hoặc tác động tới tài nguyên dùng chung rộng hơn, tùy theo UID, Linux capabilities, seccomp, AppArmor/SELinux và quyền truy cập filesystem.

Đánh giá rủi ro cần trả lời ba câu hỏi: Pod đang chia sẻ namespace nào với node, tiến trình trong container có quyền gì trong namespace đó, và node đang chạy những workload hoặc dịch vụ nào có thể bị ảnh hưởng.

## 1. Phân biệt Kubernetes Namespace với Linux namespace

Hai khái niệm cùng tên nhưng giải quyết hai vấn đề khác nhau:

| Khái niệm | Phạm vi | Mục đích |
| --- | --- | --- |
| Kubernetes Namespace | Nhóm API resources trong cluster | Phân chia tên, quota, RBAC và áp dụng policy cho workload |
| Linux network namespace | Ngăn xếp mạng của tiến trình | Cô lập interface, IP, route, socket và port |
| Linux PID namespace | Cây tiến trình | Cô lập PID và khả năng quan sát tiến trình |
| Linux IPC namespace | Cơ chế giao tiếp liên tiến trình | Cô lập System V IPC và một số tài nguyên shared memory |
| Linux mount namespace | Cây mount filesystem | Cô lập cách tiến trình nhìn thấy filesystem |

Kubernetes Namespace `commerce` không phải một máy ảo và không tự tạo một ranh giới kernel riêng. Các Pod ở hai Kubernetes Namespace khác nhau vẫn dùng chung kernel của node nếu được schedule trên cùng node. Namespace API hỗ trợ tổ chức và phân quyền; Linux namespaces tạo các góc nhìn cô lập ở cấp tiến trình.

Một Pod thông thường có network namespace riêng. Các container trong cùng Pod chia sẻ network namespace của Pod và có thể liên lạc qua `localhost`. Pod có thể chia sẻ process namespace giữa các container nếu bật `shareProcessNamespace: true`; tùy chọn này không làm Pod nhìn thấy PID namespace của node.

Ba tùy chọn host namespace chính ở Pod spec là:

- `hostNetwork: true`: dùng network namespace của node.
- `hostPID: true`: dùng PID namespace của node.
- `hostIPC: true`: dùng IPC namespace của node.

Chúng độc lập với nhau và có thể được bật riêng hoặc kết hợp. Không nên bật cả ba chỉ vì một agent cần một quyền truy cập hẹp ở mức node.

## 2. `hostNetwork`: chia sẻ network namespace của node

Khi Pod đặt `hostNetwork: true`, các container trong Pod sử dụng network namespace của node đang chạy Pod. Pod không có network namespace và địa chỉ IP riêng theo mô hình Pod thông thường; lưu lượng mạng sử dụng interface, địa chỉ IP và routing của node.

Ví dụ cấu hình:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: node-metrics-agent
  namespace: observability
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  containers:
    - name: agent
      image: example.com/ops/node-agent:1.0
      ports:
        - name: metrics
          containerPort: 9100
          protocol: TCP
```

Ví dụ này minh họa Pod dùng mạng của node và cấu hình DNS để vẫn dùng cluster DNS. Nó không tự giới hạn tiến trình chỉ lắng nghe trên một interface; ứng dụng cần bind đúng địa chỉ và firewall cần kiểm soát đường truy cập.

### Rủi ro của hostNetwork

**Mở rộng bề mặt mạng:** container có thể nhìn thấy các interface và route của node. Nếu ứng dụng bind `0.0.0.0`, cổng có thể được mở trên nhiều interface của node thay vì chỉ trong Pod network.

**Xung đột port:** các Pod hostNetwork trên cùng node chia sẻ port space của node. Hai agent cùng bind `:9100` có thể xung đột; Pod thứ hai có thể không khởi động được hoặc ứng dụng báo lỗi `address already in use`.

**Truy cập dịch vụ node:** tiến trình có thể kết nối tới các dịch vụ lắng nghe trên địa chỉ loopback hoặc interface của node, tùy cấu hình mạng và firewall. Điều này có thể làm tăng khả năng tiếp cận kubelet, node-local agent, metadata endpoint hoặc dịch vụ quản trị nội bộ. Các dịch vụ nhạy cảm phải xác thực và giới hạn nguồn truy cập độc lập.

**Khó áp dụng network policy:** hành vi NetworkPolicy đối với Pod `hostNetwork` không được đặc tả nhất quán cho mọi implementation. Một số CNI có thể xem traffic như traffic từ IP node hoặc áp dụng chính sách riêng; không được mặc định rằng NetworkPolicy Pod sẽ bảo vệ hostNetwork Pod như Pod thông thường.

**Ảnh hưởng node:** cấu hình mạng sai, bind port rộng hoặc traffic lớn có thể làm ảnh hưởng dịch vụ khác trên cùng node. Nếu tiến trình có thêm `NET_ADMIN`, `NET_RAW` hoặc quyền cao khác, tác động có thể lớn hơn đáng kể.

### DNS khi dùng hostNetwork

Với Pod hostNetwork, nếu muốn phân giải tên Service bằng cluster DNS, hãy đặt:

```yaml
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
```

`ClusterFirstWithHostNet` giúp Pod dùng chính sách DNS cluster-first trong khi vẫn dùng network namespace của node. Nếu không cấu hình đúng, Pod có thể dùng DNS resolver của node và không phân giải được tên Service nội bộ như mong đợi.

## 3. Phân biệt `hostPort`, `hostNetwork` và Service NodePort

Ba cơ chế đều liên quan tới cổng trên node nhưng có ngữ nghĩa khác nhau:

| Cơ chế | Network namespace của Pod | Cách công bố cổng | Rủi ro chính |
| --- | --- | --- | --- |
| `hostNetwork: true` | Chia sẻ network namespace của node | Container bind trực tiếp socket trong port space của node | Phạm vi interface/route rộng, xung đột port và truy cập dịch vụ node |
| `hostPort` | Pod vẫn có network namespace riêng | CNI/runtime ánh xạ một cổng của node tới cổng Pod | Xung đột host port, phụ thuộc CNI và quy tắc firewall |
| Service `NodePort` | Pod vẫn dùng mạng Pod bình thường | Service dataplane mở một port trên các node để chuyển tiếp tới endpoint | Cổng được công bố trên các node theo cấu hình Service và firewall |

`hostPort` không đồng nghĩa `hostNetwork`. Nó thường chỉ ánh xạ một cổng của node tới Pod, trong khi Pod vẫn có IP/network namespace riêng. Tuy nhiên, hostPort vẫn cần kiểm soát xung đột cổng, địa chỉ bind và đường truy cập bên ngoài.

Nếu mục tiêu chỉ là cung cấp một endpoint cho client trong cluster, ưu tiên ClusterIP. Nếu cần truy cập từ ngoài, cân nhắc LoadBalancer, Ingress/Gateway hoặc NodePort theo mô hình mạng. Chỉ dùng hostNetwork khi ứng dụng thực sự cần gắn trực tiếp với network namespace của node, ví dụ một số CNI, node-local DNS cache hoặc agent mạng.

## 4. `hostPID`: chia sẻ PID namespace của node

Khi `hostPID: true`, tiến trình trong Pod nhìn thấy PID namespace của node. Điều này có thể cần cho công cụ quan sát node, process exporter hoặc agent chẩn đoán cần liệt kê tiến trình hệ thống.

Ví dụ cấu hình:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: node-process-observer
  namespace: observability
spec:
  hostPID: true
  containers:
    - name: observer
      image: example.com/ops/process-observer:1.0
      securityContext:
        runAsNonRoot: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Việc chia sẻ PID namespace không tự động cấp quyền điều khiển mọi tiến trình. Khả năng đọc `/proc`, gửi signal, attach debugger hoặc đọc thông tin tiến trình còn phụ thuộc UID/GID, Linux capabilities như `SYS_PTRACE`, quyền filesystem, proc mount, seccomp và LSM. Tuy vậy, hostPID làm tăng lượng thông tin tiến trình có thể quan sát và khiến cấu hình quyền sai nguy hiểm hơn.

### Rủi ro của hostPID

- **Lộ metadata tiến trình:** tên process, command line, PID, quan hệ cha-con và thông tin runtime có thể giúp kẻ tấn công lập bản đồ workload trên node.
- **Tiếp cận dữ liệu nhạy cảm:** một số thông tin trong `/proc` có thể tiết lộ tham số hoặc trạng thái tiến trình; quyền đọc cụ thể phụ thuộc cấu hình kernel và tiến trình.
- **Tác động tiến trình:** nếu kết hợp quyền thích hợp, tiến trình trong Pod có thể gửi signal hoặc attach vào process khác, làm dừng hoặc can thiệp workload trên node.
- **Rủi ro debug:** công cụ chẩn đoán có thể vô tình thu thập command line, thông tin môi trường hoặc dữ liệu vận hành nhạy cảm.
- **Tác động availability:** một thao tác kill nhầm hoặc process inspection quá nặng có thể làm gián đoạn dịch vụ node.

Chỉ bật hostPID khi công cụ thực sự cần quan sát PID của node. Nếu cần giám sát process trong một Pod, dùng metrics/log/trace hoặc `shareProcessNamespace` trong phạm vi Pod sẽ hẹp hơn.

## 5. `hostIPC`: chia sẻ IPC namespace của node

`hostIPC: true` cho phép Pod tham gia IPC namespace của node. IPC namespace liên quan tới các cơ chế như System V shared memory, semaphore và message queue. Một số ứng dụng hiệu năng cao hoặc công cụ chẩn đoán đặc thù có thể cần chia sẻ IPC ở mức host, nhưng đây là trường hợp hẹp.

### Rủi ro của hostIPC

- **Quan sát tài nguyên IPC rộng hơn:** tiến trình có thể nhìn thấy các IPC object trong namespace dùng chung, tùy quyền và cơ chế truy cập.
- **Rò rỉ hoặc sửa dữ liệu chia sẻ:** nếu quyền IPC cho phép, workload có thể đọc hoặc thay đổi vùng shared memory mà ứng dụng khác sử dụng.
- **Can thiệp semaphore/queue:** thao tác sai có thể làm ứng dụng khác không lấy được lock hoặc message.
- **Tấn công từ chối dịch vụ:** tạo quá nhiều IPC object hoặc chiếm tài nguyên có thể ảnh hưởng workload khác trên node.
- **Khó quy trách nhiệm:** nhiều workload dùng chung namespace làm việc điều tra owner và tác động của IPC object khó hơn.

Nếu chỉ các container trong cùng Pod cần chia sẻ dữ liệu, dùng volume hoặc cơ chế IPC trong phạm vi Pod nếu phù hợp. Không bật hostIPC để giải quyết một nhu cầu chia sẻ dữ liệu có thể xử lý bằng volume, socket hoặc queue riêng.

## 6. `shareProcessNamespace` không phải `hostPID`

Pod có thể đặt `shareProcessNamespace: true` để các container trong cùng Pod nhìn thấy tiến trình của nhau trong một PID namespace chung. Điều này hữu ích khi sidecar cần quan sát hoặc gửi tín hiệu cho tiến trình ứng dụng.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: app-with-sidecar
spec:
  shareProcessNamespace: true
  containers:
    - name: app
      image: example.com/apps/app:1.0
    - name: helper
      image: example.com/ops/helper:1.0
```

`shareProcessNamespace` chỉ mở rộng khả năng nhìn thấy process trong Pod; nó không cho Pod tham gia PID namespace của node. Dù vậy, các container trong Pod cần được xem là cùng một miền tin cậy ở mức process visibility. Không đặt container không đáng tin cậy vào cùng Pod với container giữ dữ liệu nhạy cảm nếu không cần thiết.

## 7. Rủi ro tăng lên khi kết hợp host namespace và quyền Linux

Host namespace làm rộng phạm vi tài nguyên có thể nhìn thấy; Linux capabilities, privileged mode và mount host filesystem quyết định tiến trình có thể tác động sâu tới đâu.

| Cấu hình | Tác động bổ sung |
| --- | --- |
| `hostNetwork` | Dùng mạng node; `NET_ADMIN` có thể cho phép thay đổi network interface, route hoặc firewall tùy môi trường |
| `hostPID` | Nhìn thấy PID node; `SYS_PTRACE` và quyền tương ứng có thể cho phép attach/debug process khác |
| `hostIPC` | Dùng IPC namespace node; quyền IPC có thể cho phép tương tác với shared memory, semaphore hoặc queue của workload khác |
| `privileged: true` | Cấp gần như toàn bộ Linux capabilities và nới nhiều giới hạn thiết bị/kernel; rủi ro rất cao |
| `hostPath` vào `/proc`, `/sys`, `/dev` hoặc filesystem node | Cho container tiếp cận dữ liệu hoặc giao diện quản trị host qua mount |
| Mount `/var/run/containerd/containerd.sock` hoặc Docker socket | Có thể cho phép điều khiển container runtime trên node, thường tương đương quyền rất cao trên node |

Không có một quy tắc đơn giản rằng `hostNetwork` luôn tương đương privileged container. Một Pod hostNetwork vẫn có thể chạy non-root và bỏ toàn bộ capabilities. Ngược lại, container không dùng host namespace vẫn có thể nguy hiểm nếu được cấp privileged, mount hostPath nhạy cảm hoặc truy cập runtime socket.

Đánh giá phải xem toàn bộ Pod spec: host namespace flags, `securityContext`, volume mounts, ServiceAccount, capabilities, seccomp, AppArmor/SELinux và node placement.

## 8. Ảnh hưởng tới NetworkPolicy và ranh giới mạng

NetworkPolicy chuẩn Kubernetes mô tả cách chọn traffic vào/ra Pod dựa trên selector, namespace và IP block. Tuy nhiên, cách implementation xử lý Pod dùng host network không được quy định đồng nhất. CNI có thể xử lý traffic hostNetwork theo chính sách host endpoint riêng, theo IP node hoặc theo cách khác.

Vì vậy:

- Không giả định NetworkPolicy áp dụng cho Pod hostNetwork giống hệt Pod thông thường.
- Kiểm tra tài liệu và hành vi thực tế của CNI đang dùng.
- Dùng host firewall, cloud security group, ACL mạng hoặc host-level policy để bảo vệ cổng và interface của node.
- Hạn chế bind `0.0.0.0` nếu chỉ cần lắng nghe trên loopback hoặc interface quản trị riêng.
- Chặn truy cập từ workload không tin cậy tới dịch vụ quản trị node và metadata endpoint.
- Xác thực mọi endpoint node-level; không dựa vào việc endpoint “chỉ nằm trong mạng nội bộ”.

Với Pod thông thường, NetworkPolicy có thể tạo ranh giới mạng giữa namespace hoặc workload nếu CNI hỗ trợ. Với hostNetwork, cần một lớp kiểm soát host-aware và phải thử nghiệm từ đúng vị trí mạng của workload.

## 9. Pod Security Standards và Admission Control

Kubernetes Pod Security Standards (PSS) định nghĩa các mức policy cho Pod:

- **Privileged:** không áp dụng các giới hạn bảo vệ của Baseline/Restricted; dành cho workload hạ tầng có ngoại lệ được kiểm soát.
- **Baseline:** chặn một số cấu hình làm suy yếu cô lập, bao gồm host namespaces như hostNetwork, hostPID và hostIPC, cùng hostPath volumes.
- **Restricted:** áp dụng các yêu cầu chặt hơn Baseline, bao gồm non-root, hạn chế capabilities và cấu hình bảo mật container.

Pod Security Admission (PSA) có thể enforce, audit và warn theo từng Kubernetes Namespace. Ví dụ áp dụng Baseline cho namespace ứng dụng:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: commerce
  labels:
    pod-security.kubernetes.io/enforce: baseline
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Trong ví dụ, Pod không đạt Baseline bị từ chối khi tạo; vi phạm Restricted được ghi audit và cảnh báo để nhóm có thể tiến tới mức chặt hơn. Có thể pin phiên bản policy bằng các nhãn `pod-security.kubernetes.io/*-version` để tránh thay đổi hành vi ngoài dự kiến khi cluster nâng cấp.

### Ngoại lệ cho workload hạ tầng

Một số DaemonSet như CNI, node monitoring hoặc node-local DNS cache có thể cần hostNetwork hoặc hostPath. Không nên chuyển cả namespace ứng dụng sang `privileged` chỉ để một agent chạy được. Hãy:

1. Đặt workload hạ tầng vào namespace riêng.
2. Chỉ cấp ngoại lệ đúng Pod/service account/namespace cần thiết.
3. Dùng admission policy để giới hạn chính xác cờ host namespace, hostPath, hostPort và capabilities được phép.
4. Ghi nhận owner, lý do, node pool và ngày rà soát ngoại lệ.
5. Theo dõi thay đổi Pod spec bằng audit log.

RBAC kiểm soát ai được tạo hoặc sửa Pod, nhưng RBAC không lọc chi tiết trường `hostNetwork`, `hostPID` hay `hostIPC` trong Pod spec. Cần dùng Pod Security Admission, ValidatingAdmissionPolicy hoặc policy engine như Kyverno/Gatekeeper để kiểm tra nội dung object.

## 10. Giảm thiểu quyền trong Pod cần host namespace

Nếu một workload thật sự cần host namespace, hãy thu hẹp quyền còn lại:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: node-observer
  namespace: observability
spec:
  selector:
    matchLabels:
      app: node-observer
  template:
    metadata:
      labels:
        app: node-observer
    spec:
      hostPID: true
      containers:
        - name: observer
          image: example.com/ops/node-observer:1.0
          securityContext:
            runAsNonRoot: true
            runAsUser: 10001
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
            seccompProfile:
              type: RuntimeDefault
```

Ví dụ chỉ minh họa cách giảm quyền trong Pod có hostPID; một image observer thực tế có thể cần quyền đọc procfs cụ thể. Nếu cần capability bổ sung, hãy thêm đúng capability đã được chứng minh cần thiết, thay vì bật `privileged: true`.

Các biện pháp nên áp dụng:

- Chạy non-root nếu ứng dụng cho phép.
- Đặt `allowPrivilegeEscalation: false`.
- Drop toàn bộ Linux capabilities rồi chỉ thêm capability tối thiểu cần dùng.
- Dùng seccomp `RuntimeDefault` và AppArmor/SELinux profile phù hợp.
- Dùng root filesystem read-only; chỉ mount volume ghi cho thư mục thực sự cần.
- Không mount hostPath rộng hoặc runtime socket.
- Tắt tự động mount ServiceAccount token nếu agent không gọi Kubernetes API; nếu cần, cấp RBAC hẹp.
- Đặt CPU/memory requests và limits, giới hạn file descriptors và concurrency để tránh ảnh hưởng node.
- Dùng image tối giản, ký/xác minh image và cập nhật bản vá kernel/runtime theo quy trình node.

Các biện pháp này giảm rủi ro nhưng không biến host namespace thành Pod isolation thông thường. Một container vẫn dùng chung namespace host cần được xem là workload đặc quyền hơn workload ứng dụng.

## 11. Cô lập node và scheduling cho workload hạ tầng

Nếu workload cần host namespace, nên chạy nó trên node pool chuyên dụng hoặc nhóm node đã được quản trị. Có thể kết hợp:

- Node labels để chọn node phù hợp.
- Taints để ngăn workload thông thường schedule lên node chuyên dụng.
- Tolerations chỉ cấp cho DaemonSet/agent được phê duyệt.
- Node affinity để giới hạn workload vào node pool đã định danh.
- Network ACL và firewall riêng cho node pool.

Ví dụ node pool dành cho agent:

```yaml
spec:
  template:
    spec:
      nodeSelector:
        node-restriction.kubernetes.io/pool: infrastructure
      tolerations:
        - key: dedicated
          operator: Equal
          value: infrastructure
          effect: NoSchedule
```

Nhãn bảo vệ trong ví dụ cần được quản trị cùng NodeRestriction admission plugin và quyền cập nhật Node. Nếu người dùng không đáng tin cậy có thể tự gắn nhãn node hoặc thêm toleration, họ có thể vượt qua mục tiêu placement. Taint/toleration và nodeSelector là cơ chế scheduling; tự chúng không phải ranh giới bảo mật tuyệt đối.

Không chạy workload tenant không tin cậy trên node chuyên dụng cho agent host namespace. Nếu có yêu cầu multi-tenancy mạnh, cân nhắc node pool riêng, cluster riêng hoặc sandbox runtime phù hợp với threat model.

## 12. Các lựa chọn thay thế ít rủi ro hơn

Trước khi bật host namespace, xác định nhu cầu cụ thể và xem có thể giải quyết bằng giao diện hẹp hơn không:

| Nhu cầu | Lựa chọn ưu tiên xem xét | Khi nào mới cần host namespace? |
| --- | --- | --- |
| Nhận traffic từ client trong cluster | ClusterIP Service | Khi agent cần bind trực tiếp vào interface/port của node |
| Công bố HTTP từ cluster | Ingress/Gateway hoặc LoadBalancer | Khi cần dataplane node-level đặc thù |
| Cấp một cổng node tới Pod | hostPort hoặc NodePort theo mô hình mạng | Khi cần socket trực tiếp trong network namespace node |
| Thu thập log container | Runtime log pipeline hoặc node agent có mount hẹp | Khi agent cần đọc log file host theo thiết kế đã kiểm soát |
| Quan sát process của ứng dụng | Metrics, tracing, eBPF agent có quyền giới hạn hoặc shareProcessNamespace trong Pod | Khi cần liệt kê process của toàn node |
| Chia sẻ dữ liệu giữa container cùng Pod | Volume, Unix socket hoặc shared memory trong Pod | Khi ứng dụng thật sự cần IPC namespace của node |

Một node agent có thể cần quyền đọc một số đường dẫn host, nhưng điều đó không đồng nghĩa cần mount toàn bộ `/` hoặc runtime socket. Dùng mount read-only, đường dẫn cụ thể và policy admission giới hạn hostPath.

## 13. Rà soát và phát hiện workload dùng host namespace

Khi audit cluster, kiểm tra toàn bộ Pod spec chứ không chỉ tên workload. Một Pod có thể được tạo từ Deployment, DaemonSet, StatefulSet, Job hoặc CronJob template.

Các trường cần tìm:

- `spec.hostNetwork: true`
- `spec.hostPID: true`
- `spec.hostIPC: true`
- `spec.containers[*].ports[*].hostPort` hoặc init/ephemeral container tương ứng
- `spec.volumes[*].hostPath`
- `securityContext.privileged: true`
- `securityContext.capabilities.add`
- `serviceAccountName` và token automount
- Node selector, affinity, toleration và node đang chạy Pod

Ví dụ liệt kê các cờ host namespace:

```bash
kubectl get pods -A -o custom-columns='NAMESPACE:.metadata.namespace,NAME:.metadata.name,NODE:.spec.nodeName,HOSTNETWORK:.spec.hostNetwork,HOSTPID:.spec.hostPID,HOSTIPC:.spec.hostIPC'
```

Xem chi tiết một Pod:

```bash
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

Kiểm tra policy namespace:

```bash
kubectl get namespaces --show-labels
kubectl get namespace observability -o yaml
```

Pod Security Admission thường được cấu hình qua admission plugin và nhãn namespace, không phải một object `PodSecurityAdmissionConfiguration` tiêu chuẩn để truy vấn bằng kubectl. Hãy kiểm tra nhãn `pod-security.kubernetes.io/*`, cấu hình API server và policy engine đang triển khai.

Audit log nên ghi nhận ai tạo Pod có host namespace, namespace nào, image nào và node nào được chọn. Rà soát cả template nguồn trong GitOps/Helm để một lần reconcile không đưa cấu hình rủi ro trở lại sau khi đã sửa trực tiếp trong cluster.

## 14. Tình huống rủi ro và cách xử lý

| Tình huống | Rủi ro | Biện pháp |
| --- | --- | --- |
| Agent hostNetwork bind `0.0.0.0:9100` | Metrics port có thể lộ trên interface node không mong muốn | Bind interface cụ thể, firewall/ACL, xác thực và giới hạn nguồn truy cập |
| Hai DaemonSet cùng dùng hostNetwork port 9100 | Xung đột socket trên node | Quản lý port registry, kiểm tra rollout và dùng port riêng nếu cần |
| Pod hostNetwork truy cập node-local service | Có thể tiếp cận endpoint quản trị hoặc metadata không dành cho workload | Xác thực endpoint, host firewall và chặn đường truy cập không cần thiết |
| Pod hostPID có SYS_PTRACE | Có thể attach/debug process node nếu các quyền khác cho phép | Bỏ capability, giới hạn proc visibility và dùng node agent chuyên dụng đã kiểm soát |
| Pod hostIPC tạo nhiều shared memory object | Cạn tài nguyên IPC hoặc ảnh hưởng ứng dụng khác | Giới hạn tài nguyên, tách node/namespace và giám sát IPC usage |
| Pod hostPath mount runtime socket | Có thể điều khiển container runtime và workload trên node | Không mount socket; nếu bắt buộc, coi workload như node-admin và cô lập riêng |
| Workload không tin cậy được phép tạo Pod trong namespace privileged | Có thể yêu cầu host namespace/hostPath nếu admission không chặn | RBAC least privilege kết hợp PSA và admission policy field-level |
| NetworkPolicy không chặn traffic của hostNetwork Pod như kỳ vọng | Luồng mạng node-level không nằm trong enforcement path dự kiến | Dùng host firewall/CNI host policy và kiểm thử từ node network namespace |

### Khi nghi ngờ Pod đã bị xâm nhập

1. Xác định Pod, node, host namespace flags, capabilities, volume mounts và ServiceAccount.
2. Dùng quy trình incident response để cô lập workload và đường mạng ở cấp node/CNI/firewall; tránh chỉ dựa vào NetworkPolicy Pod nếu hostNetwork đang bật.
3. Kiểm tra process, socket, route, audit log và runtime events trên node bằng công cụ quản trị tin cậy.
4. Xác định credential, token hoặc secret mà workload có thể truy cập; thu hồi/rotation theo quy trình.
5. Kiểm tra các Pod và workload khác trên cùng node, đặc biệt runtime socket, hostPath và privileged container.
6. Rebuild hoặc thay node nếu có dấu hiệu node compromise; không chỉ xóa Pod rồi tiếp tục dùng node chưa được xác minh.
7. Sửa admission policy và nguồn manifest để cấu hình rủi ro không tái xuất hiện.

## 15. Những nhầm lẫn thường gặp

- **Kubernetes Namespace là ranh giới kernel:** không đúng. Nó là phạm vi tổ chức API; Pod trên cùng node vẫn dùng chung kernel.
- **`hostNetwork` đồng nghĩa `privileged: true`:** không đúng. Đây là các cấu hình khác nhau, nhưng hostNetwork làm rộng phạm vi mạng mà Pod sử dụng.
- **`hostPort` giống `hostNetwork`:** không đúng. hostPort ánh xạ một cổng node tới Pod; hostNetwork chia sẻ toàn network namespace của node.
- **`hostPID` tự động cho phép kill mọi process:** không đúng. Quyền tác động còn phụ thuộc UID, capabilities, LSM, seccomp và quyền filesystem; tuy nhiên phạm vi quan sát rộng hơn.
- **`shareProcessNamespace` cho Pod thấy mọi process trên node:** không đúng. Nó chỉ chia sẻ PID namespace trong phạm vi Pod.
- **NetworkPolicy luôn bảo vệ hostNetwork Pod:** không đúng. Hành vi hostNetwork không được chuẩn hóa đồng nhất giữa các CNI; cần host-level controls.
- **Chỉ cần RBAC để chặn hostNetwork:** không đúng. RBAC không kiểm tra từng field Pod spec; cần PSA hoặc admission policy.
- **Taint bảo đảm node chuyên dụng không chạy workload lạ:** không đúng. Workload có toleration vẫn có thể schedule; cần bảo vệ quyền sửa Pod và node labels.
- **Mount hostPath chỉ là chia sẻ file:** không đúng. Mount `/proc`, `/sys`, `/dev`, filesystem node hoặc runtime socket có thể mở rộng quyền đáng kể.
- **Một agent cần host namespace thì phải chạy privileged:** không đúng. Hãy cấp đúng capability và mount tối thiểu; tránh `privileged: true` nếu không có lý do được chứng minh.

## Tự kiểm tra

**Tình huống 1:** Một Pod dùng `hostNetwork: true` và lắng nghe metrics tại `0.0.0.0:9100`. Những interface nào có thể nhận kết nối và cần kiểm soát gì để chỉ hệ thống monitoring được phép truy cập?

**Tình huống 2:** Một agent cần xem process của các container trong cùng Pod. Có nên dùng `hostPID: true` không? Hãy so sánh với `shareProcessNamespace: true`.

**Tình huống 3:** Một Pod hostNetwork không phân giải được tên Service trong cluster. Trường DNS policy nào cần kiểm tra và vì sao?

**Tình huống 4:** NetworkPolicy đã chặn ingress tới Pod thông thường nhưng traffic vẫn tới hostNetwork Pod. Vì sao có thể xảy ra và nên dùng lớp bảo vệ nào?

**Tình huống 5:** Một nhóm muốn cho phép deployer tạo Pod trong namespace observability, nơi DaemonSet dùng hostPID và hostPath. Vì sao RBAC namespace đơn thuần chưa đủ để bảo vệ node?

**Tình huống 6:** Một Pod hostPID chỉ chạy non-root và drop ALL capabilities. Rủi ro đã biến mất hoàn toàn chưa? Cần đánh giá thêm những gì?

Gợi ý trả lời:

1. Pod dùng network namespace node nên socket có thể lắng nghe trên các interface mà địa chỉ bind bao phủ. Bind vào interface quản trị cần thiết, áp dụng host firewall/ACL, xác thực và giới hạn nguồn monitoring.
2. Không cần hostPID nếu chỉ cần process visibility giữa các container trong Pod. `shareProcessNamespace: true` giới hạn phạm vi trong Pod và giảm khả năng quan sát process của node.
3. Kiểm tra `dnsPolicy: ClusterFirstWithHostNet` để Pod hostNetwork vẫn dùng cluster DNS. Đồng thời kiểm tra resolver, CoreDNS và đường mạng tới DNS service.
4. NetworkPolicy cho hostNetwork có hành vi phụ thuộc CNI và không được chuẩn hóa đồng nhất. Dùng host firewall, cloud security group hoặc CNI host policy; xác minh bằng kiểm thử traffic thực tế.
5. RBAC cho phép tạo Pod nhưng không giới hạn `hostPID`, `hostPath`, privileged hay capabilities trong Pod spec. Cần PSA và admission policy chặn field rủi ro, cùng namespace hạ tầng riêng và quyền deployer hạn chế.
6. Rủi ro giảm nhưng chưa bằng không. Cần xem hostPath, proc mount, capabilities thực tế, seccomp, AppArmor/SELinux, node placement, quyền đọc procfs, ServiceAccount và image. HostPID vẫn mở rộng process visibility.

Host namespace chỉ nên được dùng khi workload có nhu cầu node-level rõ ràng. Hãy xác định namespace nào được chia sẻ, đánh giá quyền thực tế của container, giới hạn node placement và network exposure, rồi thực thi ngoại lệ bằng admission policy có thể audit. Đối với workload ứng dụng thông thường, giữ Pod trong network/PID/IPC namespace riêng giúp duy trì ranh giới cô lập dễ hiểu và dễ kiểm soát hơn.
