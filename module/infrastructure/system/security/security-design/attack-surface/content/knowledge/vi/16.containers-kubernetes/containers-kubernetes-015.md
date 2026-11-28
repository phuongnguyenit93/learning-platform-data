# Privileged container: kiểm kê và kiểm soát workload có đặc quyền

**Privileged container** là container được cấu hình chạy ở chế độ đặc quyền của container runtime. Trong Kubernetes, thuộc tính `securityContext.privileged: true` yêu cầu runtime cấp cho container mức quyền cao hơn đáng kể so với container thông thường. Trên Linux, chế độ này thường cấp toàn bộ Linux capabilities, cho phép truy cập nhiều thiết bị của host và làm suy yếu hoặc vô hiệu hóa một số lớp cô lập như seccomp hay LSM tùy runtime. Một tiến trình bị chiếm trong container như vậy có thể tác động đến kernel, thiết bị hoặc tài nguyên node với phạm vi lớn hơn nhiều.

Trong quản lý bề mặt tấn công container và Kubernetes, **privileged container surface** là tập hợp các container, Pod, workload controller, node và quyền host liên quan đến việc chạy ở chế độ đặc quyền hoặc có khả năng tương đương. Không chỉ tìm `privileged: true`: các cấu hình như `hostPath` tới runtime socket, host namespace, device access, capability nguy hiểm, quyền sửa workload và service account rộng cũng có thể tạo đường đi đến node hoặc workload khác.

`privileged: true` không tự động đồng nghĩa container đã trở thành root trên host trong mọi cấu hình. Tác động thực tế còn phụ thuộc user trong container, namespace, mount, thiết bị, runtime, kernel và cấu hình node. Tuy nhiên, đây là một ngoại lệ có rủi ro cao vì làm giảm mạnh các lớp phòng vệ mặc định. Cần tránh dùng cho workload ứng dụng thông thường; nếu một agent hạ tầng thực sự cần quyền host, phải giới hạn chức năng, node, danh tính, đường mạng, thời hạn và bằng chứng phê duyệt.

## 1. Privileged container là gì?

Container thông thường dựa vào Linux namespaces, cgroups, Linux capabilities, seccomp và các cơ chế LSM như AppArmor hoặc SELinux để giới hạn những gì tiến trình có thể làm. Container runtime thiết lập các giới hạn này khi tạo container. Chế độ privileged yêu cầu runtime nới lỏng nhiều giới hạn và cấp quyền bổ sung để container thực hiện các tác vụ hệ thống.

Trong Kubernetes, cấu hình thường nằm ở cấp container:

```yaml
spec:
  containers:
    - name: app
      securityContext:
        privileged: true
```

Thuộc tính này có thể xuất hiện trong container ứng dụng, init container hoặc container được thêm cho mục đích debug tùy API và policy cluster. Vì vậy, kiểm kê cần kiểm tra tất cả container trong Pod spec và các đối tượng runtime liên quan, không chỉ container chính.

### 1.1. Privileged khác với chạy bằng root

`runAsUser: 0` hoặc chạy tiến trình UID 0 trong container không tự động tương đương `privileged: true`. Root trong container thông thường vẫn chịu ảnh hưởng của user namespace, capabilities được cấp, seccomp, LSM, mount namespace và các giới hạn runtime. Ngược lại, container privileged thường được cấp toàn bộ capabilities và quyền truy cập thiết bị rộng hơn, ngay cả khi cần xem xét riêng UID/GID và các namespace khác.

| Cấu hình | Ý nghĩa | Rủi ro chính |
|---|---|---|
| `runAsUser: 0` | Tiến trình chạy với UID 0 trong user namespace của container | Quyền trong container cao; tác động lên host phụ thuộc cơ chế cô lập và quyền khác |
| `privileged: true` | Runtime cấp chế độ đặc quyền và nới lỏng nhiều hạn chế | Tăng mạnh khả năng tác động đến host/kernel/device |
| `allowPrivilegeEscalation: true` | Cho phép tiến trình có thể đạt quyền cao hơn qua một số cơ chế hệ điều hành | Tạo thêm đường nâng quyền trong container |
| `CAP_SYS_ADMIN` | Cấp một capability Linux rất rộng | Có thể cho phép nhiều thao tác quản trị kernel/mount/namespace tùy môi trường |
| `hostPath` tới `/var/run/...` | Mount một đường dẫn từ filesystem node | Có thể lộ socket hoặc dữ liệu host; tác động tùy quyền và loại đường dẫn |

Không đánh giá chỉ bằng UID. Cần xem `privileged`, capabilities, device, host namespace, mount, service account, node placement và runtime policy cùng nhau.

Trong Kubernetes, `allowPrivilegeEscalation` được xem là bật khi container chạy privileged hoặc được cấp `CAP_SYS_ADMIN`. Vì vậy, đặt `allowPrivilegeEscalation: false` không thể bù lại rủi ro của `privileged: true` hay capability này; cần loại bỏ quyền gốc hoặc thiết kế lại workload.

### 1.2. Privileged không tự động bật host namespace

`hostNetwork`, `hostPID`, `hostIPC` và `privileged` là các thuộc tính riêng. Bật privileged không tự động có nghĩa Pod đã chia sẻ network, PID hoặc IPC namespace của node. Tuy vậy, privileged container có quyền hệ thống rộng hơn và có thể tương tác với thiết bị/kernel theo cách container thường không được phép. Nếu đồng thời bật host namespace hoặc mount host filesystem, ranh giới bị suy yếu thêm.

## 2. Vì sao privileged container mở rộng attack surface?

Một container ứng dụng thông thường nên chỉ có quyền thực hiện chức năng nghiệp vụ. Khi được chạy privileged, một lỗi trong ứng dụng hoặc dependency có thể chuyển thành quyền thao tác hệ thống sâu hơn. Phạm vi tác động có thể vượt khỏi dữ liệu của chính container.

Các khả năng cần đánh giá:

- Truy cập thiết bị trong `/dev` hoặc các interface kernel mà runtime cho phép.
- Sử dụng capabilities rộng để thực hiện thao tác mount, network administration hoặc process inspection.
- Tương tác với kernel interface và subsystem vốn bị hạn chế trong container thông thường.
- Thay đổi network interface, route hoặc firewall nếu capability và namespace cho phép.
- Truy cập filesystem host khi kết hợp với mount phù hợp.
- Tương tác với container runtime hoặc kubelet khi có socket/đường truy cập tương ứng.
- Quan sát hoặc tác động đến process khác nếu host PID namespace hoặc quyền liên quan được bật.
- Tạo đường di chuyển ngang đến workload khác trên cùng node.

Đây là các khả năng phụ thuộc cấu hình, không phải kết quả chắc chắn của mọi container privileged. Khi rà soát, cần xác minh capability thực tế, thiết bị, mount, namespace và runtime thay vì suy diễn chỉ từ một trường cấu hình.

## 3. Các loại workload có thể yêu cầu quyền host

Một số thành phần hạ tầng cần tương tác sâu với node. Điều này không làm cho mọi workload đó mặc nhiên an toàn; nó chỉ cho thấy cần phân loại chức năng và đánh giá quyền theo từng tác vụ.

| Loại workload | Lý do có thể cần quyền cao | Kiểm soát cần xem xét |
|---|---|---|
| CNI/network agent | Cấu hình interface, route, eBPF hoặc dataplane | Chỉ chạy trên node cần thiết, image tin cậy, capability cụ thể và policy riêng |
| CSI/storage node plugin | Mount/unmount volume hoặc tương tác thiết bị lưu trữ | Tách node plugin khỏi workload ứng dụng, giới hạn hostPath và quyền mount |
| Node monitoring/observability agent | Thu thập metric, log hoặc thông tin kernel/process | Chỉ đọc dữ liệu cần thiết, giới hạn host mount và egress |
| Runtime/security sensor | Quan sát syscall, process hoặc event runtime | Giới hạn node, quyền đọc, version và cơ chế cập nhật |
| Device plugin/GPU agent | Phát hiện và phân phối thiết bị chuyên dụng | Chỉ truy cập device cần thiết, kiểm soát driver và node pool |
| Backup/restore agent | Đọc snapshot hoặc filesystem được bảo vệ | Tách danh tính, scope volume và thao tác ghi/khôi phục |
| Debug/forensics workload | Điều tra sự cố cần quan sát host | Break-glass, thời hạn ngắn, approval, recording và cleanup |

Trước khi chấp nhận privileged, xác định chính xác tác vụ yêu cầu, API/thiết bị cần dùng và liệu có thể đạt được bằng capability cụ thể, device plugin, CSI/CNI interface, read-only mount hoặc agent chạy trên host được quản lý. Không chấp nhận lý do chung chung như “ứng dụng cần quyền root”.

## 4. Kiểm kê privileged container surface

Inventory cần liên kết cấu hình mong muốn với trạng thái runtime. Một Pod có thể có nhiều container với quyền khác nhau; một DaemonSet có thể triển khai trên nhiều node; một init container privileged có thể chỉ chạy ngắn nhưng vẫn có quyền cao trong lúc khởi tạo.

| Nhóm | Trường cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Định danh | Cluster, namespace, Pod UID, workload, revision | Workload nào sở hữu container? |
| Container | Tên, loại app/init/sidecar/ephemeral, image digest | Thành phần nào chạy với quyền cao? |
| Privilege | `privileged`, UID/GID, `allowPrivilegeEscalation` | Chế độ đặc quyền được bật ở đâu? |
| Capabilities | Capabilities được add/drop | Có quyền nào rộng hơn nhu cầu? |
| Device | `devices`, device plugin, `/dev` mount | Container truy cập thiết bị nào? |
| Host namespace | `hostNetwork`, `hostPID`, `hostIPC` | Pod chia sẻ namespace nào với node? |
| Host filesystem | `hostPath`, mount propagation, runtime socket | Đường dẫn host nào được mount và theo mode nào? |
| Runtime | RuntimeClass, container runtime, kernel/node version | Cơ chế cô lập thực tế là gì? |
| Placement | Node selector, affinity, toleration, node pool | Pod có thể chạy trên node nào? |
| Identity | Service account, RBAC, cloud workload identity | Container có quyền API/cloud nào? |
| Network | NetworkPolicy, ingress/egress, service exposure | Container giao tiếp được với ai? |
| Admission | PSS/PSA, Gatekeeper/Kyverno hoặc policy khác | Ai ngăn cấu hình đặc quyền không được phép? |
| Supply chain | Registry, digest, signature, SBOM, build owner | Image và dependency có đáng tin không? |
| Operations | Owner, approval, exception expiry, audit | Ai chịu trách nhiệm và ngoại lệ hết hạn khi nào? |

### 4.1. Nguồn phát hiện

Đối chiếu các nguồn sau:

- Pod spec đang chạy và Pod template của Deployment, StatefulSet, DaemonSet, Job, CronJob.
- Init container, sidecar và ephemeral container configuration.
- GitOps/IaC repository cùng bản manifest đã triển khai.
- Admission controller, Pod Security Admission và policy engine.
- Node inventory, RuntimeClass, container runtime và kernel version.
- RBAC, service account, RoleBinding và ClusterRoleBinding.
- Volume, hostPath, device plugin, CSI/CNI manifest và socket mount.
- Image registry, digest, chữ ký, provenance và SBOM.
- Kubernetes audit log, runtime telemetry và node security events.

Manifest trong repository có thể khác Pod thực tế do admission mutation, controller, patch thủ công hoặc drift. Đối chiếu desired state với live state; ghi nhận ai tạo thay đổi và vì sao. Không chỉ tìm chuỗi `privileged: true`: cần tìm cả capability nguy hiểm, hostPath, runtime socket, device và quyền tạo workload.

### 4.2. Quan sát cấu hình bằng lệnh chỉ đọc

Trong cluster/namespace thuộc phạm vi, có thể đọc Pod spec:

```bash
kubectl get pods -A -o wide
kubectl get pod <pod-name> -n <namespace> -o yaml
kubectl describe pod <pod-name> -n <namespace>
```

Để kiểm tra template controller:

```bash
kubectl get deployment,statefulset,daemonset,job,cronjob -n <namespace> -o yaml
```

Các lệnh này chỉ đọc trạng thái Kubernetes; output có thể chứa annotation, image path, Secret reference và dữ liệu nội bộ. Không đưa output đầy đủ vào nơi công khai. Không chạy `exec`, `debug`, `attach` hoặc tạo Pod privileged để kiểm tra trên production nếu chưa có phê duyệt riêng.

## 5. Linux capabilities và quyền hệ thống

Linux capabilities chia quyền root truyền thống thành các nhóm nhỏ hơn. Thay vì cấp toàn bộ quyền, có thể chỉ cấp capability cần thiết cho một tác vụ cụ thể. Ví dụ, một ứng dụng cần bind port thấp có thể chỉ cần `CAP_NET_BIND_SERVICE`; một agent quản trị network có thể cần một tập quyền khác nhưng phải được giới hạn theo chức năng.

Một số capability cần rà soát kỹ:

| Capability | Khả năng tổng quát | Lưu ý |
|---|---|---|
| `CAP_SYS_ADMIN` | Nhóm thao tác quản trị hệ thống rất rộng | Tránh cấp cho ứng dụng thông thường; thường là dấu hiệu cần xem xét lại thiết kế |
| `CAP_SYS_MODULE` | Thao tác với kernel module | Có thể ảnh hưởng kernel; không cấp cho workload ứng dụng |
| `CAP_SYS_RAWIO` | Truy cập I/O mức thấp | Có thể tác động phần cứng hoặc bộ nhớ theo môi trường |
| `CAP_SYS_PTRACE` | Tracing/quan sát process | Có thể lộ dữ liệu hoặc điều khiển tiến trình khác tùy namespace/policy |
| `CAP_NET_ADMIN` | Thay đổi cấu hình network | Có thể thay route/interface/firewall trong namespace được phép |
| `CAP_NET_RAW` | Tạo raw/packet socket | Có thể mở rộng khả năng thao tác packet và discovery mạng |
| `CAP_DAC_OVERRIDE` | Bỏ qua một số kiểm tra quyền truy cập file | Có thể đọc/ghi file trong phạm vi filesystem mà tiến trình nhìn thấy |
| `CAP_CHOWN` | Thay đổi owner file | Có thể thay quyền sở hữu dữ liệu trong filesystem được mount |
| `CAP_SETUID` / `CAP_SETGID` | Thay đổi UID/GID tiến trình | Có thể hỗ trợ chuyển danh tính trong container |
| `CAP_MKNOD` | Tạo special file/device node | Cần kiểm soát cùng device cgroup và runtime policy |

Ý nghĩa chính xác còn phụ thuộc kernel, user namespace và các cơ chế kiểm soát khác. Không nên coi một capability đơn lẻ luôn dẫn đến host compromise, nhưng các quyền như `SYS_ADMIN`, `SYS_MODULE` hoặc `SYS_RAWIO` cần được xem là đặc biệt nhạy cảm.

### 5.1. Drop all và chỉ thêm quyền cần thiết

Với workload thông thường, bắt đầu bằng việc drop toàn bộ capability rồi chỉ thêm lại capability cụ thể nếu có yêu cầu được chứng minh:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
```

Nếu cần bind port thấp, có thể cân nhắc:

```yaml
securityContext:
  capabilities:
    drop:
      - ALL
    add:
      - NET_BIND_SERVICE
```

Kiểm tra capability thực tế trong container/runtime và policy admission. Không thêm `SYS_ADMIN` như cách sửa nhanh cho lỗi mount hoặc permission nếu chưa xác định chính xác thao tác hệ thống cần thiết.

## 6. Privileged kết hợp với host namespace, hostPath và device

Rủi ro thường tăng khi privileged xuất hiện cùng các cấu hình cho phép container nhìn thấy hoặc tác động trực tiếp đến tài nguyên node.

### 6.1. Host namespace

- `hostPID: true` cho phép Pod dùng PID namespace của host; tiến trình trong Pod có thể quan sát process host tùy quyền và cơ chế bảo vệ.
- `hostNetwork: true` cho phép Pod dùng network namespace của host; Pod chia sẻ network stack và port space của node.
- `hostIPC: true` cho phép Pod dùng IPC namespace của host.

Các thuộc tính này độc lập với `privileged`. Khi được kết hợp, chúng làm tăng phạm vi quan sát và tương tác với node. Chỉ bật khi chức năng hạ tầng thực sự cần và có node pool/identity/policy riêng.

### 6.2. hostPath và runtime socket

`hostPath` mount một đường dẫn từ filesystem node vào container. Các đường dẫn như `/var/run`, `/run/containerd`, `/var/lib/kubelet`, `/etc`, `/proc` hoặc `/sys` có thể chứa socket, cấu hình, credential hoặc interface quản trị. Tác động phụ thuộc đường dẫn, mount mode, user, capability và runtime.

Đặc biệt, mount Docker/containerd/CRI socket có thể cho phép container điều khiển runtime với quyền rất cao nếu socket cho phép. `readOnly: true` trên mount không tự biến API socket thành an toàn: thao tác điều khiển qua socket vẫn có thể thay đổi trạng thái nếu giao thức cho phép. Tránh mount runtime socket vào ứng dụng; nếu agent hạ tầng cần truy cập, giới hạn node, danh tính, image, network và audit.

### 6.3. Device access

Truy cập `/dev` hoặc thiết bị host có thể cho phép workload giao tiếp trực tiếp với phần cứng hoặc driver. Kubernetes có device plugin để phân phối thiết bị theo resource và giới hạn nhu cầu; ưu tiên cơ chế này thay vì mount device tùy ý. Ghi nhận loại device, node pool, quyền truy cập và driver.

### 6.4. Mount propagation

Mount propagation có thể làm thay đổi mount trong một mount namespace xuất hiện ở namespace khác theo cấu hình. Các chế độ `Bidirectional` hoặc `HostToContainer` cần được rà soát kỹ, nhất là khi dùng hostPath và agent quản lý mount. Chỉ dùng chế độ cần thiết và giới hạn thư mục host được phép.

## 7. Privileged container và ranh giới node

Container thông thường chia sẻ kernel với node nhưng bị giới hạn bởi runtime. Privileged container làm giảm các lớp giới hạn đó. Nếu tiến trình bị khai thác có thể tác động đến kernel hoặc runtime, sự cố có thể ảnh hưởng các Pod khác trên cùng node.

Các biện pháp giảm phạm vi:

- Không chạy workload privileged trên node dùng chung với workload ứng dụng không tin cậy nếu có thể tránh.
- Tạo node pool riêng cho agent cần quyền host; dùng taint/toleration và admission policy để giới hạn placement.
- Không cho Pod đặc quyền chạy trên control-plane node nếu không có lý do vận hành được phê duyệt.
- Cân nhắc cluster riêng cho workload có mức tin cậy khác biệt lớn.
- Giữ kernel, kubelet, container runtime và firmware được vá theo quy trình.
- Dùng RuntimeClass/sandbox runtime cho workload không tin cậy khi phù hợp; không giả định sandbox bảo vệ được một container được cấp host privilege rộng.
- Giới hạn egress, service account, secret và host mount ngay cả khi workload cần quyền đặc biệt.

Tách node pool giảm khả năng ảnh hưởng chéo nhưng không loại bỏ rủi ro nếu node pool vẫn chia sẻ control plane, storage, cloud identity hoặc mạng quản trị. Đánh giá toàn bộ đường truy cập và quyền điều khiển.

## 8. Vì sao không nên dùng privileged cho ứng dụng thông thường?

Một ứng dụng web, API, worker hoặc batch processor thường chỉ cần đọc/ghi dữ liệu được mount, mở port trong container và gọi một số dịch vụ downstream. Các nhu cầu này thường có thể đáp ứng bằng user không đặc quyền, volume phù hợp, capability hẹp, service account và network policy.

Dùng privileged cho ứng dụng thông thường tạo các vấn đề:

- Một lỗi RCE trong ứng dụng có thể có tác động lớn hơn dự kiến.
- Kẻ tấn công có thể sử dụng capability/device để tìm đường tác động đến node.
- Admission policy khó phân biệt workload cần quyền thật với cấu hình tiện tay.
- Mọi Pod được schedule trên node có thể chịu ảnh hưởng nếu ranh giới node bị vượt qua.
- Khó chứng minh quyền thực tế và khó thu hồi vì ứng dụng có thể phụ thuộc vào quyền rộng không được tài liệu hóa.
- Runtime detection có thể khó phân biệt hành vi quản trị hợp lệ với hoạt động bất thường.

Nếu một ứng dụng không chạy khi tắt privileged, hãy xác định syscall, file, device hoặc thao tác cụ thể bị từ chối. Từ đó cấp capability, volume hoặc API phù hợp; không bật privileged chỉ để làm lỗi biến mất.

## 9. Các biện pháp thay thế privileged

Trước khi cấp quyền cao, xác định nhu cầu thực tế và thử các phương án hẹp hơn.

| Nhu cầu | Phương án ưu tiên xem xét | Điều cần xác minh |
|---|---|---|
| Bind port dưới 1024 | `CAP_NET_BIND_SERVICE` hoặc bind port cao sau Service | Ứng dụng có thể chạy ở port cao không? |
| Đọc log host | Host log agent chuyên dụng, mount read-only đúng thư mục | Agent chỉ đọc log cần thiết và không truy cập secret khác |
| Quan sát metric | Node exporter/agent với capability và mount tối thiểu | Trường dữ liệu nào cần đọc? |
| Quản lý network | CNI/plugin hoặc agent chuyên biệt | Có thể giới hạn capability và node pool không? |
| Mount volume | CSI driver hoặc storage interface được hỗ trợ | Quyền mount có thể tách khỏi ứng dụng không? |
| Truy cập GPU/device | Kubernetes device plugin và resource request | Thiết bị có được cấp theo node/resource cụ thể không? |
| Debug host | Công cụ break-glass có thời hạn, audit và approval | Có thể dùng snapshot/telemetry thay cho shell đặc quyền không? |
| Quản lý container runtime | API quản trị qua service identity hoặc node agent | Có thể giới hạn thao tác và xác thực caller không? |
| Cần ghi file tạm | `emptyDir` hoặc volume riêng | Có thể dùng read-only root filesystem không? |
| Cần sửa permission | UID/GID, `fsGroup`, init container hẹp hoặc CSI ownership | Có thể sửa quyền tại thời điểm provision thay vì runtime không? |

Phương án thay thế cũng cần được đánh giá. Ví dụ, một init container có quyền rộng vẫn là workload đặc quyền; chuyển tác vụ sang sidecar không làm rủi ro biến mất nếu quyền vẫn như cũ. Mục tiêu là giảm quyền thực tế và phạm vi truy cập.

## 10. Pod Security Standards và admission control

Pod Security Standards xác định các mức cấu hình Pod. Mức **Restricted** không cho phép container chạy privileged; **Baseline** cũng chặn privileged và nhiều cấu hình host nguy hiểm phổ biến; **Privileged** không áp dụng các hạn chế PSS. Pod Security Admission có thể enforce, audit và warn theo namespace.

Ví dụ áp dụng mức Restricted cho namespace ứng dụng:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: app-workloads
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
```

Namespace cần workload privileged, nếu thực sự có, nên được tách riêng và có owner. Không gắn nhãn `privileged` cho toàn cluster chỉ để một DaemonSet hoạt động. Có thể dùng admission policy bổ sung để giới hạn chính xác workload được phép, image registry, service account, node selector, hostPath và capability.

### 10.1. Kiểm soát ở cấp admission

Policy nên kiểm tra:

- `securityContext.privileged` trên mọi app/init/ephemeral container được API hỗ trợ.
- `allowPrivilegeEscalation`, capability add/drop và `runAsNonRoot`.
- `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort` và mount propagation.
- Device access, RuntimeClass và node placement.
- Namespace, workload identity, image registry/digest và owner label.
- Ngoại lệ theo tên workload/service account/namespace cụ thể cùng thời hạn.

Admission policy cần được kiểm tra trên các loại workload và API path thực tế. Nếu chỉ kiểm tra Deployment, một DaemonSet, Job hoặc Pod tạo trực tiếp có thể đi theo đường khác. Rà soát cả update và subresource phù hợp, cũng như mutating webhook có thể thay đổi spec sau khi policy khác đánh giá.

### 10.2. Không coi nhãn namespace là bằng chứng duy nhất

Namespace label chỉ thể hiện cấu hình yêu cầu. Cần xác minh Pod Security Admission thực sự được bật, version policy phù hợp, request bị enforce và các admission webhook khác không tạo đường bỏ qua. Kiểm tra cả audit event và hành vi từ một manifest thử nghiệm trong cluster lab.

## 11. Ví dụ workload ứng dụng không cần privileged

Ví dụ dưới đây minh họa Pod ứng dụng chạy non-root, tắt privilege escalation, drop capability, dùng seccomp RuntimeDefault và root filesystem read-only:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: catalog-api
  namespace: app-workloads
  labels:
    app: catalog-api
spec:
  serviceAccountName: catalog-api
  automountServiceAccountToken: false
  containers:
    - name: api
      image: registry.example.com/catalog/api@sha256:REPLACE_WITH_APPROVED_DIGEST
      securityContext:
        privileged: false
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
      resources:
        requests:
          cpu: 100m
          memory: 128Mi
        limits:
          cpu: 500m
          memory: 512Mi
```

Đây là cấu hình khởi điểm, không phải cấu hình hoàn chỉnh cho mọi ứng dụng. Cần xác minh image hỗ trợ UID/GID, thư mục ghi được mount riêng nếu cần, runtime hỗ trợ seccomp, service account không có quyền không cần thiết và NetworkPolicy giới hạn luồng mạng. Nếu ứng dụng cần capability cụ thể, thêm đúng capability đó sau khi có bằng chứng; không bật privileged như phương án thay thế.

## 12. Ví dụ workload hạ tầng cần ngoại lệ có kiểm soát

Một node agent có thể cần quyền host để thu thập telemetry hoặc quản lý một thành phần hạ tầng. Ví dụ này chỉ minh họa hồ sơ kiểm soát; không phải khuyến nghị bật privileged mặc định:

```yaml
privileged_workload_exception:
  id: NODE-AGENT-EXCEPTION-001
  workload:
    kind: DaemonSet
    namespace: platform-security
    name: approved-node-agent
    owner_team: platform-security
  purpose: collect-approved-node-telemetry
  privilege:
    privileged: true
    required_capabilities: documented-by-vendor-and-owner
    host_namespaces: none-unless-required
    host_paths: explicitly-listed
    devices: none-unless-required
  placement:
    node_pool: dedicated-platform-pool
    tolerations: narrowly-scoped
    control_plane_nodes: prohibited
  identity:
    service_account: node-agent-runtime
    rbac: minimum-required
    cloud_identity: dedicated-workload-identity
  network:
    ingress: management-path-only
    egress: approved-telemetry-destinations
  supply_chain:
    registry: approved-registry
    image_digest: pinned-and-verified
    signature: required
    sbom_and_scan: required
  operations:
    audit: enabled
    runtime_monitoring: enabled
    change_approval: required
  exception:
    approver: platform-security-owner
    reason: documented-technical-need
    compensating_controls: dedicated-node-pool-and-restricted-egress
    expires_at: "2026-12-31"
    review_frequency: quarterly
```

Các giá trị trên là placeholder cần thay bằng bằng chứng thật. Đặc biệt, `required_capabilities`, host paths và thiết bị phải được liệt kê cụ thể; không chấp nhận mô tả “vendor needs full access” nếu chưa có tài liệu và thử nghiệm xác minh. Nếu có thể chạy bằng capability hẹp hoặc cơ chế device/CSI/CNI chuyên biệt, ưu tiên phương án đó.

## 13. Kiểm tra quyền và cấu hình có phạm vi

Rà soát bắt đầu từ YAML, live Pod spec, admission policy và RBAC. Chỉ thực hiện thử nghiệm tạo Pod hoặc thay đổi cấu hình trong cluster lab hoặc namespace thử nghiệm được phê duyệt.

Các bước xác minh:

1. Liệt kê Pod và controller; xác định owner, namespace, node và image digest.
2. Tìm `privileged: true` trong app container, init container và cấu hình debug được phép.
3. Kiểm tra capability add/drop, UID/GID, `allowPrivilegeEscalation` và seccomp.
4. Rà soát `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort`, device và mount propagation.
5. Kiểm tra service account, token mount, RoleBinding và ClusterRoleBinding.
6. Xác định quyền tạo/sửa Pod, DaemonSet, Job, ephemeral container và admission policy.
7. Kiểm tra image registry, digest, signature, provenance, SBOM và lỗ hổng.
8. Đối chiếu node placement, RuntimeClass, kernel/runtime version và node pool.
9. Xác minh NetworkPolicy/CNI, egress và các đường đến metadata hoặc control plane.
10. Kiểm tra audit log, runtime event và cảnh báo khi workload đặc quyền được tạo hoặc thay đổi.
11. Đối chiếu ngoại lệ với owner, lý do, phạm vi, kiểm soát bù và ngày hết hạn.
12. Xác minh cấu hình sau thay đổi và cập nhật inventory.

Có thể kiểm tra quyền API của danh tính được cấp bằng `kubectl auth can-i` trong phạm vi được phép. Không thử khai thác container escape, truy cập host filesystem, thao tác device hoặc chạy lệnh phá hoại trên production. Nếu cần chứng minh ranh giới runtime, dùng môi trường lab và bài kiểm thử do tổ chức phê duyệt.

## 14. Logging, audit và runtime detection

Privileged workload cần giám sát chặt hơn vì hành động của nó có thể ảnh hưởng node. Kết hợp Kubernetes audit log, node log, container runtime telemetry và cloud audit.

Sự kiện cần theo dõi:

- Tạo hoặc cập nhật Pod có `privileged: true`.
- Thay đổi capability, host namespace, hostPath, device hoặc mount propagation.
- Tạo DaemonSet/Job mới trong namespace có quyền đặc biệt.
- Thay đổi service account, RBAC hoặc quyền tạo ephemeral container.
- Image digest, registry hoặc signature của privileged workload thay đổi.
- Pod được schedule lên node pool ngoài dự kiến.
- Truy cập runtime socket, kubelet, host filesystem hoặc metadata endpoint bất thường.
- Process, syscall, module, mount hoặc network behavior khác baseline của agent.
- Thay đổi admission policy hoặc nhãn PSS/PSA.
- Sử dụng ngoại lệ sau ngày hết hạn hoặc không có change record.

Log nên liên kết cluster, namespace, Pod UID, owner controller, container ID, image digest, node, service account, actor và request ID. Không ghi Secret value, token hoặc nội dung nhạy cảm. Log tập trung cần được bảo vệ để Pod đặc quyền không thể dễ dàng sửa hoặc xóa bằng chính quyền của nó.

## 15. Attack path thường gặp

| Điểm bắt đầu | Điều kiện yếu | Đường tác động có thể xảy ra |
|---|---|---|
| Lỗ hổng RCE trong ứng dụng | Ứng dụng chạy privileged | Chiếm tiến trình → dùng capability/device → tác động kernel hoặc node |
| Image node agent bị xâm phạm | DaemonSet privileged trên nhiều node | Mã độc chạy trên diện rộng với quyền host |
| Runtime socket được mount | Container có thể truy cập socket điều khiển runtime | Tạo/sửa workload hoặc truy cập tài nguyên node theo quyền runtime |
| hostPath nhạy cảm | Mount writable hoặc quyền đọc quá rộng | Đọc credential/cấu hình hoặc sửa file host |
| Service account có RBAC rộng | Token được mount vào container | Gọi Kubernetes API để đọc Secret hoặc sửa workload |
| Capability nguy hiểm được cấp | Không có seccomp/LSM và workload bị khai thác | Tăng khả năng thao tác kernel/network/process |
| Node dùng chung nhiều tenant | Ranh giới runtime/kernel yếu | Sự cố ở một Pod ảnh hưởng workload khác trên node |

Các đường này phụ thuộc cấu hình và lỗ hổng cụ thể. Privileged không tự động cấp quyền cluster-admin, cũng không tự động mở hostPID hoặc hostNetwork. Cần xác minh cả đường host và đường Kubernetes API riêng biệt.

## 16. Ưu tiên phát hiện và hướng xử lý

| Phát hiện | Tác động tiềm tàng | Hướng xử lý ban đầu |
|---|---|---|
| Ứng dụng nghiệp vụ chạy privileged | Lỗi ứng dụng có thể có tác động đến host lớn hơn | Tắt privileged, chạy non-root và cấp quyền hẹp |
| Privileged DaemonSet chạy trên mọi node | Một image bị xâm phạm có thể ảnh hưởng toàn cluster | Giới hạn node pool, image và quyền; chia nhỏ phạm vi triển khai |
| `CAP_SYS_ADMIN` hoặc capability rộng không có lý do | Tăng khả năng thao tác kernel/mount/namespace | Xác định syscall/tác vụ và thay bằng capability cụ thể |
| Mount runtime socket | Có thể điều khiển runtime và workload trên node | Loại bỏ; dùng API/agent giới hạn nếu có thể |
| hostPath writable tới thư mục nhạy cảm | Có thể đọc/sửa dữ liệu host | Bỏ mount hoặc giới hạn path, read-only và node scope |
| Kết hợp privileged với hostPID/hostNetwork/hostIPC | Tăng mức quan sát và tương tác với node | Tắt thuộc tính không cần, tách node và kiểm soát egress |
| Không có admission policy chặn privileged | Workload mới có thể tự bật quyền cao | Enforce PSS/PSA và policy ngoại lệ theo owner |
| Image không pin digest hoặc không xác minh chữ ký | Code privileged có thể bị thay thế | Registry allowlist, digest, signature và provenance |
| Service account privileged workload có quyền quá rộng | Từ host-level compromise có thể mở rộng sang control plane | Tách identity và RBAC least privilege |
| Không có audit/runtime monitoring | Khó phát hiện hoặc điều tra hành vi host | Central audit, runtime detection và alert |
| Ngoại lệ không có thời hạn | Quyền đặc biệt tồn tại lâu dài | Owner, approval, expiry và review định kỳ |

Ưu tiên cao với privileged container chạy trên node dùng chung, có runtime socket/hostPath writable, quyền `SYS_ADMIN`/`SYS_MODULE`, image không được xác minh hoặc service account có quyền rộng. Workload đặc quyền cần thiết vẫn phải được xem là tài sản rủi ro cao và có kiểm soát bù tương ứng.

## 17. Vòng đời và quản lý ngoại lệ

Quyền privileged thường xuất hiện trong DaemonSet hoặc agent cài đặt ở giai đoạn đầu, sau đó bị giữ lại dù chức năng đã thay đổi. Cần đưa ngoại lệ vào vòng đời workload và rà soát khi image, node, capability hoặc đường truy cập thay đổi.

Một vòng đời tham khảo:

1. **Đăng ký:** ghi workload, container, mục đích và owner.
2. **Chứng minh nhu cầu:** liệt kê syscall, device, path hoặc API thực sự cần.
3. **Đánh giá phương án thay thế:** capability hẹp, device plugin, CSI/CNI, host agent hoặc read-only mount.
4. **Thiết kế phạm vi:** namespace, node pool, service account, network và image.
5. **Phê duyệt:** xác nhận rủi ro, kiểm soát bù và ngày hết hạn.
6. **Triển khai:** admission policy cho phép đúng workload đã đăng ký.
7. **Vận hành:** giám sát thay đổi, runtime behavior, node và image provenance.
8. **Rà soát:** xác minh nhu cầu còn tồn tại, capability/host path còn cần và owner vẫn chịu trách nhiệm.
9. **Thu hồi:** tắt privileged, xóa mount/device, thu hồi role và gỡ ngoại lệ khi không còn cần.

Mỗi ngoại lệ cần chỉ rõ workload, container, namespace, cluster, node pool, image digest, quyền cần thiết, owner, approver, kiểm soát bù và ngày hết hạn. Nếu image digest hoặc mục đích thay đổi, đánh giá lại thay vì tự động kế thừa phê duyệt cũ.

## 18. Checklist kiểm kê privileged container

- [ ] Đã kiểm kê Pod instance và controller template, bao gồm app/init/sidecar/ephemeral container.
- [ ] Đã tìm `privileged: true` và các quyền tương đương như capability rộng, device, hostPath hoặc runtime socket.
- [ ] Mỗi workload đặc quyền có mục đích kỹ thuật và owner xác định.
- [ ] Đã phân biệt privileged với UID 0, `allowPrivilegeEscalation` và host namespace.
- [ ] Capabilities được drop mặc định và chỉ thêm quyền cụ thể có bằng chứng.
- [ ] `CAP_SYS_ADMIN`, `CAP_SYS_MODULE`, `CAP_SYS_RAWIO`, `CAP_SYS_PTRACE` và `CAP_NET_ADMIN` được rà soát riêng.
- [ ] `hostNetwork`, `hostPID`, `hostIPC`, `hostPath`, `hostPort`, device và mount propagation được giới hạn.
- [ ] Runtime socket không được mount vào ứng dụng thông thường.
- [ ] Workload chạy non-root khi có thể; seccomp/LSM được áp dụng nếu runtime hỗ trợ.
- [ ] Privileged workload được tách node pool/cluster theo mức tin cậy phù hợp.
- [ ] Service account và cloud identity có quyền tối thiểu, token không tự mount nếu không cần.
- [ ] Image được lấy từ registry tin cậy, pin digest và xác minh signature/provenance.
- [ ] Pod Security Admission/PSS và admission policy chặn cấu hình đặc quyền không được phê duyệt.
- [ ] Ngoại lệ giới hạn đúng workload, namespace, node và thời hạn.
- [ ] Network ingress/egress và downstream access được giới hạn.
- [ ] Kubernetes audit, node audit và runtime detection được bật phù hợp.
- [ ] Kiểm thử chỉ thực hiện trong cluster/namespace/node thuộc phạm vi phê duyệt.
- [ ] Có quy trình rà soát, thu hồi quyền và xóa ngoại lệ khi workload không còn cần.

## Kết luận

Privileged container làm giảm đáng kể các lớp cô lập mặc định và có thể mở rộng tác động của một lỗi ứng dụng đến thiết bị, kernel hoặc node. Kiểm kê cần bao phủ mọi container trong Pod, Linux capabilities, host namespace, hostPath, device, runtime socket, service account, image và node placement. Với workload ứng dụng thông thường, nên chạy non-root, drop capabilities, tắt privilege escalation và dùng seccomp cùng filesystem read-only. Khi agent hạ tầng thực sự cần quyền host, hãy giới hạn node, danh tính, network, image và thời hạn, đồng thời áp dụng admission policy, audit và runtime monitoring. Mỗi ngoại lệ phải có lý do kỹ thuật, owner, kiểm soát bù và kế hoạch thu hồi để quyền đặc biệt không trở thành đường tấn công tồn tại lâu dài.
