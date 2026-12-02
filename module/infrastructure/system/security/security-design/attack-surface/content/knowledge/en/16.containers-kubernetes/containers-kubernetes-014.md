# Mount hệ thống máy chủ (Host mount)

Host mount là cơ chế đưa một phần filesystem của máy chủ hoặc node vào filesystem namespace của container. Trong Docker, cơ chế thường gặp là bind mount; trong Kubernetes, volume type `hostPath` cho phép Pod truy cập một đường dẫn trên node. Mount giúp workload đọc log, dùng thiết bị, truy cập socket hoặc chia sẻ dữ liệu với agent của node. Tuy nhiên, nó cũng nối workload với tài nguyên nằm ngoài filesystem riêng của container.

Một container được cô lập không có nghĩa mọi đường dẫn bên trong nó đều độc lập với máy chủ. Nếu container được mount thư mục host có quyền ghi, tiến trình trong container có thể thay đổi dữ liệu trên node theo quyền filesystem thực tế. Nếu mount runtime socket, container có thể gửi lệnh tới container runtime. Nếu mount thư mục cấu hình, credential hoặc kubelet, workload có thể đọc dữ liệu nhạy cảm hoặc tác động tới hoạt động của node.

Rà soát host mount cần xác định chính xác đường dẫn host nào được đưa vào container, mount có read-only hay không, tiến trình chạy với UID/GID nào, mount propagation ra sao, workload có đặc quyền gì và node nào có thể chạy workload. Bài học này tập trung vào thiết kế, kiểm kê và bảo vệ host mount trong môi trường container và Kubernetes.

## 1. Host mount trong ranh giới bảo mật container

Container thường có filesystem view riêng được tạo từ image, writable layer và các mount được cấu hình khi khởi chạy. Bind mount đưa một đường dẫn host vào container tại một mount point. Trong Kubernetes, `hostPath` là một volume source tham chiếu đường dẫn trên node.

Ví dụ khái niệm:

~~~text
Node filesystem:          Container filesystem:
 /var/log/app/      --->   /host-logs/
 /run/agent.sock    --->   /var/run/agent.sock
 /etc/agent/config  --->   /etc/agent/config
~~~

Container nhìn thấy nội dung được mount tại đích đã cấu hình. Nếu mount cho phép ghi, thao tác ghi trong container có thể tác động trực tiếp lên dữ liệu host. Nếu mount chỉ đọc, container không thể ghi qua mount đó theo quyền mount, nhưng vẫn có thể đọc dữ liệu và khai thác thông tin mà dữ liệu tiết lộ.

Cần phân biệt:

| Khái niệm | Ý nghĩa |
|---|---|
| Container root filesystem | Filesystem view của container |
| Bind mount | Gắn một đường dẫn host vào container |
| Kubernetes hostPath | Volume trỏ tới đường dẫn trên node |
| Named volume / PVC | Storage được quản lý độc lập với đường dẫn host tùy ý |
| Mount point | Vị trí đường dẫn xuất hiện trong container |
| Read-only mount | Mount không cho ghi qua mount trong container |
| Mount propagation | Cách mount/submount mới được truyền giữa các mount namespace |
| Mount namespace | Namespace Linux cô lập danh sách mount của process |

Mount namespace giúp tách cách process nhìn thấy mount, nhưng bind mount vẫn có thể tham chiếu cùng đối tượng filesystem trên host. Vì vậy, quyền truy cập phụ thuộc cả cấu hình mount, quyền Unix, MAC policy và đặc quyền của process.

## 2. Vì sao host mount mở rộng attack surface?

Host mount tạo thêm đường truy cập từ workload tới tài nguyên của node. Mức độ rủi ro phụ thuộc vào đường dẫn, quyền truy cập và khả năng kết hợp với các đặc quyền khác.

Các tình huống thường gặp:

- Mount thư mục host có quyền ghi và cho phép sửa file cấu hình hoặc dữ liệu hệ thống.
- Mount thư mục chứa log, token hoặc thông tin kết nối.
- Mount Docker/containerd/CRI-O socket để workload điều khiển runtime.
- Mount `/proc`, `/sys` hoặc `/dev` với phạm vi rộng.
- Mount thư mục kubelet, cấu hình Kubernetes hoặc credential node.
- Dùng `Bidirectional` mount propagation không cần thiết.
- Kết hợp host mount với privileged container, hostPID hoặc hostNetwork.
- Cho phép workload không tin cậy chọn host path.
- Dùng chung thư mục host giữa nhiều tenant hoặc workload.
- Để pod có quyền ghi vào thư mục chứa executable, plugin hoặc startup script của host.

Một mount chỉ đọc vẫn có thể làm lộ token, certificate, log, topology hoặc dữ liệu nhạy cảm. Một mount ghi vào thư mục tưởng như ít nhạy cảm cũng có thể trở thành đường persistence nếu host agent hoặc process khác tin cậy nội dung ở đó.

## 3. Đường đi của host mount

Cần kiểm tra toàn bộ cấu hình từ manifest tới runtime mount:

~~~mermaid
flowchart TD
    M[Pod or container manifest] --> A[Admission policy]
    A --> S[Scheduler selects node]
    S --> K[Kubelet / container runtime]
    K --> H[Host path on node]
    H --> C[Container mount namespace]
    C --> P[Process accesses mounted data]
    P --> E[Host file, socket or device impact]
    A --> L[Policy audit]
    K --> R[Runtime and node audit]
~~~

Ở từng bước cần trả lời:

1. Ai có quyền khai báo hoặc sửa host path?
2. Admission policy có kiểm tra source path và readOnly không?
3. Pod có thể được schedule lên node nào?
4. Node path có tồn tại và thuộc owner nào?
5. Kubelet/runtime tạo mount với option nào?
6. Process trong container có UID/GID và capability gì?
7. Mount có chứa submount hoặc socket không?
8. Có thể tạo thêm mount hoặc truyền mount sang namespace khác không?
9. Log và audit có thể liên kết Pod, node, image và manifest version không?

Manifest là ý định khai báo. Cần đối chiếu mount thực tế trong container và node để phát hiện drift hoặc hành vi runtime khác dự kiến.

## 4. Kiểm kê host mount

Tạo inventory cho mọi container hoặc Pod sử dụng đường dẫn host. Không chỉ tìm từ khóa `hostPath`; Docker Compose, runtime configuration, DaemonSet, CSI node plugin và script khởi chạy cũng có thể tạo bind mount.

Nguồn cần đối chiếu:

- Kubernetes Pod, Deployment, StatefulSet, DaemonSet và Job manifest.
- Helm chart, Kustomize overlay và GitOps repository.
- Docker Compose, container run configuration và systemd unit.
- Runtime configuration của containerd, CRI-O hoặc Docker.
- CSI driver và node plugin.
- Monitoring, logging, security agent và backup agent.
- Admission policy và exception record.
- Runtime inventory từ node hoặc container platform.
- Host filesystem permission và ownership.
- Audit log của API server, kubelet và container runtime.

Trường inventory nên gồm:

| Trường | Nội dung |
|---|---|
| Workload | Namespace, Pod, container hoặc service |
| Node scope | Node pool, label, selector hoặc host |
| Host source | Đường dẫn host |
| Container target | Mount point trong container |
| Mount type | hostPath, bind mount hoặc volume khác |
| Read/write | Read-only hay read-write |
| HostPath type | Directory, File, Socket, Device hoặc loại khác |
| Propagation | None, HostToContainer hoặc Bidirectional |
| UID/GID | Identity process và quyền filesystem |
| Capabilities | Linux capability được cấp |
| Security context | Privileged, seccomp, AppArmor, SELinux |
| Purpose | Lý do nghiệp vụ/kỹ thuật |
| Owner | Nhóm chịu trách nhiệm |
| Data sensitivity | Loại dữ liệu tại host path |
| Exception | Approval, expiry và review date |

Không lưu nội dung secret hoặc file nhạy cảm vào inventory. Chỉ ghi đường dẫn, loại dữ liệu, owner và bằng chứng kiểm tra.

## 5. Phân loại host path theo mức độ nhạy cảm

Không phải mọi host path đều có cùng tác động. Phân loại theo dữ liệu, khả năng ghi và vai trò của đường dẫn trên node.

| Nhóm | Ví dụ | Rủi ro chính |
|---|---|---|
| Runtime control | `/var/run/docker.sock`, containerd socket | Điều khiển container runtime |
| Orchestration | Thư mục kubelet, kubeconfig, cluster credential | Truy cập hoặc tác động node/cluster |
| System configuration | `/etc`, service config | Thay đổi cấu hình host |
| Process/kernel interface | `/proc`, `/sys` | Lộ thông tin hoặc tác động kernel/device |
| Device | `/dev` | Truy cập thiết bị và kernel interface |
| Host logs | `/var/log` | Lộ thông tin, token hoặc dữ liệu vận hành |
| Application data | Thư mục dữ liệu service trên host | Đọc/sửa dữ liệu ứng dụng |
| Executable/plugin | Thư mục binary, plugin, startup hook | Persistence hoặc thực thi mã |
| Temporary data | `/tmp`, cache | Symlink, race và dữ liệu không tin cậy |
| Agent integration | Socket hoặc thư mục agent | Điều khiển agent và luồng dữ liệu |

Đường dẫn chỉ là một phần của đánh giá. Cần xem symlink, mount lồng nhau, quyền ACL, file owner, filesystem type và process nào sử dụng nội dung trong đường dẫn đó.

## 6. Nguyên tắc ưu tiên: không mount host path nếu không cần

Mỗi host mount cần có lý do cụ thể. Nếu ứng dụng chỉ cần lưu dữ liệu, ưu tiên PVC hoặc storage abstraction. Nếu cần cấu hình, dùng ConfigMap hoặc cấu hình được quản lý. Nếu cần credential, dùng Secret hoặc external secret provider với access policy phù hợp. Nếu cần quan sát node, dùng agent chuyên dụng với phạm vi quyền và mount được giới hạn.

Các câu hỏi trước khi phê duyệt:

- Tác vụ có thực sự cần truy cập filesystem host không?
- Có thể dùng API, socket proxy giới hạn hoặc volume được quản lý không?
- Chỉ cần một file hay cả thư mục?
- Chỉ cần đọc hay bắt buộc ghi?
- Có thể dùng path chuyên dụng không chứa dữ liệu nhạy cảm khác không?
- Có thể giới hạn workload chạy trên một node pool không?
- Có thể thay host mount bằng CSI hoặc service endpoint không?
- Khi workload bị xâm nhập, host path này cho phép attacker làm gì?

Nếu không xác định được owner, mục đích hoặc tác động khi bị ghi, không nên cấp host mount.

## 7. Kubernetes hostPath

Volume source `hostPath` cho phép Pod truy cập một đường dẫn trên node. Đây là cơ chế mạnh và cần được kiểm soát qua admission policy, RBAC, scheduling và node hardening.

Ví dụ minh họa một mount chỉ đọc vào thư mục log chuyên dụng:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: node-log-reader
  namespace: observability
spec:
  containers:
    - name: reader
      image: example.invalid/log-reader:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: app-logs
          mountPath: /var/log/host-app
          readOnly: true
  volumes:
    - name: app-logs
      hostPath:
        path: /var/log/my-service
        type: Directory
~~~

Đây là ví dụ cấu trúc, không phải manifest dùng trực tiếp trong mọi cluster. Image, namespace, policy và đường dẫn phải được thay bằng giá trị đã phê duyệt. `readOnlyRootFilesystem` chỉ áp dụng cho root filesystem của container; mount volume vẫn cần `readOnly: true` riêng.

### 7.1. Chọn hostPath type

Kubernetes hỗ trợ các loại kiểm tra đường dẫn như `Directory`, `DirectoryOrCreate`, `File`, `FileOrCreate`, `Socket`, `CharDevice` và `BlockDevice`.

- Ưu tiên `Directory` hoặc `File` khi tài nguyên phải tồn tại sẵn và được provision ngoài Pod.
- Tránh `DirectoryOrCreate` hoặc `FileOrCreate` nếu Pod không nên tự tạo đường dẫn trên host.
- Chỉ dùng `Socket` khi tích hợp socket là yêu cầu đã được phê duyệt.
- Không mount device nếu workload không có nhu cầu thiết bị rõ ràng.
- Kiểm tra owner, mode và nội dung thực tế trước khi schedule.

`hostPath.type` giúp kiểm tra loại đối tượng ở đường dẫn. Nó không tự giới hạn quyền truy cập bên trong, không thay thế filesystem permission và không làm một host path nhạy cảm trở nên an toàn.

## 8. Docker bind mount và runtime configuration

Docker và các runtime khác cho phép gắn đường dẫn host vào container. Cần review cả cú pháp ngắn và cú pháp dài, Compose file, systemd unit và script deploy.

Ví dụ cấu hình minh họa:

~~~yaml
services:
  log-reader:
    image: example.invalid/log-reader:1.0
    volumes:
      - type: bind
        source: /var/log/my-service
        target: /var/log/host-app
        read_only: true
~~~

Kiểm tra:

- Source có phải đường dẫn cụ thể đã được phê duyệt?
- Target có bị trùng với thư mục ứng dụng cần ghi không?
- Mount có read-only thực sự ở runtime?
- Có propagation option không cần thiết không?
- Runtime có tự tạo source path khi đường dẫn không tồn tại không?
- User namespace hoặc rootless mode có được bật không?
- Container có privileged hoặc capability bổ sung không?
- Mount có lộ socket hoặc file credential không?

Không giả định cấu hình Compose giống nhau giữa các phiên bản runtime. Đọc trạng thái container thực tế và kiểm tra mount options sau khi deploy.

## 9. Read-only mount và read-only root filesystem

Hai cơ chế này giải quyết hai phạm vi khác nhau:

- `readOnlyRootFilesystem` làm root filesystem của container chỉ đọc.
- `volumeMounts[].readOnly: true` làm volume cụ thể chỉ đọc trong container.
- Bind mount option read-only áp dụng cho mount được khai báo ở runtime.

Nếu container có root filesystem read-only nhưng một hostPath vẫn read-write, process vẫn có thể sửa nội dung qua volume đó. Ngược lại, read-only volume không ngăn process ghi vào writable layer hoặc volume khác.

Read-only là kiểm soát quan trọng nhưng không ngăn đọc dữ liệu, sao chép thông tin, lạm dụng socket có giao thức cho phép thao tác hoặc khai thác lỗ hổng parser. Cần kết hợp quyền Unix, MAC policy, capability và kiểm soát network.

Khi có nhu cầu ghi, tạo một thư mục host chuyên dụng, giới hạn quyền sở hữu và nội dung, không mount toàn bộ `/var` hoặc `/etc` chỉ để ghi một file.

## 10. Quyền UID, GID và filesystem

Quyền truy cập qua mount được đánh giá dựa trên identity và filesystem permission của host, cùng user namespace hoặc cơ chế mapping nếu có.

Rà soát:

- Process chạy bằng UID/GID nào trong container?
- UID/GID đó ánh xạ thế nào sang host?
- File hoặc directory trên host thuộc owner/group nào?
- Mode và ACL có cho phép đọc/ghi không?
- Có supplementary group không cần thiết không?
- Có setuid/setgid file hoặc executable không?
- Runtime có user namespace remapping hoặc rootless mode không?
- SELinux label hoặc AppArmor policy có giới hạn truy cập không?

Không chạy process bằng root nếu không cần. Tuy nhiên, container root không phải lúc nào cũng tương đương host root; user namespace và runtime policy ảnh hưởng mapping. Cần xác minh cấu hình thực tế thay vì dựa vào UID hiển thị trong container.

`fsGroup` trong Kubernetes có thể ảnh hưởng quyền truy cập volume theo driver và cấu hình. Với thư mục lớn, thay đổi ownership có thể gây chậm khởi động. Không dùng `fsGroup` rộng như cách sửa permission tùy tiện cho host path.

## 11. Mount propagation

Mount propagation điều khiển cách các mount và submount được tạo sau đó truyền giữa mount namespace của host và container.

Trong Kubernetes, các giá trị thường gặp:

| Giá trị | Hành vi khái quát | Mức cần chú ý |
|---|---|---|
| `None` | Không truyền mount mới giữa hai phía theo cấu hình mặc định | Lựa chọn mặc định nên ưu tiên |
| `HostToContainer` | Mount mới từ host có thể xuất hiện trong container | Container có thể nhìn thấy submount được tạo trên host |
| `Bidirectional` | Mount propagation hai chiều | Có thể cho phép mount từ container xuất hiện ở host |

`Bidirectional` có thể cần cho một số node-level agent hoặc storage plugin, nhưng làm tăng đáng kể rủi ro. Chỉ cấp khi workload thực sự cần và hiểu rõ tác động của mount namespace.

Khi dùng propagation:

- Xác định ai tạo submount và ở namespace nào.
- Giới hạn source path và node pool.
- Không kết hợp với quyền privileged nếu không cần.
- Kiểm thử cleanup khi Pod bị xóa hoặc worker crash.
- Theo dõi mount mới và mount còn sót trên host.
- Có owner và exception expiry.

Không bật propagation chỉ để khắc phục một lỗi volume chưa được hiểu rõ.

## 12. Runtime socket và control socket

Mount container runtime socket thường có rủi ro rất cao. Socket như Docker daemon socket hoặc containerd/CRI endpoint có thể cho phép client gửi yêu cầu quản lý container. Nếu container có quyền truy cập socket với quyền rộng, nó có thể tạo workload mới, mount host path khác hoặc điều khiển tài nguyên runtime theo quyền của daemon.

Nguyên tắc:

- Không mount runtime socket vào ứng dụng thông thường.
- Không cấp socket cho workload tenant hoặc mã không tin cậy.
- Nếu agent bắt buộc cần truy cập, đánh giá API cụ thể và giới hạn quyền bằng proxy có kiểm soát.
- Tách node management agent khỏi workload application.
- Giới hạn quyền filesystem trên socket.
- Theo dõi client/process kết nối và API call.
- Ưu tiên runtime API hoặc service chuyên biệt với quyền hẹp thay cho socket quản trị toàn phần.

Một socket có mode chỉ cho root truy cập vẫn có thể nguy hiểm nếu container chạy root hoặc có group tương ứng. Read-only mount của socket cũng không đồng nghĩa các lệnh qua socket là read-only; quyền được quyết định bởi giao thức và daemon.

## 13. Các đường dẫn host nhạy cảm

Một số đường dẫn có thể chứa cấu hình, credential hoặc giao diện điều khiển hệ thống. Tránh mount rộng các đường dẫn sau vào workload thông thường:

- `/etc` và thư mục cấu hình hệ thống.
- `/root`, `/home` và thư mục chứa credential người dùng.
- `/var/lib/kubelet` và cấu hình node orchestration.
- `/etc/kubernetes` hoặc kubeconfig.
- `/var/run` và các Unix domain socket.
- `/var/lib/containerd`, `/var/lib/docker` và runtime state.
- `/proc`, `/sys` và `/dev`.
- Thư mục binary, plugin, systemd unit hoặc startup hook.
- `/var/log` nếu log có token, dữ liệu cá nhân hoặc secret.

Nếu một node-level agent cần một phần dữ liệu, mount đường dẫn con cụ thể và chỉ đọc khi có thể. Xác minh file nào thực sự được đọc; tránh mount cả parent directory khiến các file mới xuất hiện trong tương lai tự động trở thành khả dụng.

## 14. Filesystem đặc biệt: proc, sys và dev

Đây là các filesystem hoặc interface đặc biệt, không phải thư mục dữ liệu thông thường.

- `/proc` cung cấp thông tin process và kernel; khả năng quan sát phụ thuộc PID namespace, mount options và quyền.
- `/sys` cung cấp interface tới kernel và device; một số node cho phép thay đổi trạng thái hệ thống.
- `/dev` chứa device node và interface thiết bị; quyền truy cập có thể mở rộng khả năng tác động phần cứng hoặc kernel.

Không mount toàn bộ các đường dẫn này vào workload thông thường. Dùng device plugin hoặc interface chuyên biệt cho nhu cầu thiết bị. Nếu agent node cần đọc một phần thông tin, giới hạn path, quyền, namespace và policy.

Tránh kết hợp host mount của `/proc`, `/sys` hoặc `/dev` với privileged container, hostPID hay capability `SYS_ADMIN` trừ khi có thiết kế và approval cụ thể.

## 15. SubPath, symlink và path validation

Kubernetes `subPath` cho phép mount một phần của volume vào container. Việc chọn đường dẫn con cần được kiểm soát vì symlink, thay đổi filesystem và dữ liệu do người dùng kiểm soát có thể tạo ra path confusion nếu ứng dụng tự xây dựng đường dẫn.

Nguyên tắc:

- Không lấy `subPath` trực tiếp từ input không tin cậy.
- Dùng giá trị cố định hoặc allowlist.
- Kiểm tra canonical path nằm trong thư mục gốc được phép.
- Tránh để attacker có thể thay symlink trong lúc mount hoặc sử dụng.
- Cập nhật Kubernetes và runtime theo security advisory.
- Kiểm tra ownership và quyền của parent directory.
- Không dùng `subPath` để tạo sandbox thay thế cho permission boundary.
- Kiểm thử thay đổi file và symlink trong môi trường riêng.

Nếu ứng dụng cần nhiều file con, cân nhắc volume riêng hoặc API đọc dữ liệu thay vì tự ghép path từ tham số người dùng.

## 16. Kết hợp host mount với privileged mode và Linux capabilities

Host mount có thể trở nên nguy hiểm hơn nhiều khi container có quyền bổ sung.

Các cấu hình cần rà soát cùng nhau:

- `privileged: true`.
- `allowPrivilegeEscalation: true`.
- Linux capabilities như `SYS_ADMIN`, `SYS_PTRACE`, `DAC_OVERRIDE`, `MKNOD`.
- `hostPID`, `hostNetwork` và `hostIPC`.
- Seccomp bị tắt hoặc dùng unconfined profile.
- AppArmor bị tắt hoặc profile quá rộng.
- SELinux label và type enforcement.
- Device access và cgroup configuration.

Đặt mặc định:

- `privileged: false`.
- `allowPrivilegeEscalation: false`.
- Drop toàn bộ capabilities rồi chỉ thêm capability cần thiết.
- Dùng seccomp và AppArmor/SELinux profile phù hợp.
- Không dùng host namespace nếu workload không cần.
- Dùng read-only mount và filesystem permission hẹp.
- Áp dụng Pod Security Standards hoặc admission policy tương đương.

Một cấu hình riêng lẻ có thể trông chấp nhận được nhưng tổ hợp nhiều quyền có thể làm mất phần lớn lợi ích cô lập của container. Rà soát theo workload hoàn chỉnh.

## 17. Scheduling và phạm vi node

HostPath tham chiếu filesystem của node nơi Pod chạy. Cùng một manifest có thể nhìn thấy dữ liệu khác nhau tùy node, và dữ liệu có thể không tồn tại trên node khác.

Cần xem xét:

- Pod có thể chạy trên mọi node hay chỉ node pool chuyên dụng?
- Node label, selector, affinity và toleration có giới hạn đúng không?
- Có thể bị schedule sang node production hoặc node chứa dữ liệu nhạy cảm không?
- DaemonSet có triển khai trên toàn cluster không?
- Node pool có workload khác tenant không?
- Host path có cùng cấu trúc và permission trên mọi node không?
- Khi reschedule, Pod có đọc dữ liệu khác hoặc tạo thư mục mới không?
- Node replacement hoặc autoscaling ảnh hưởng dữ liệu ra sao?

Với agent node-level, dùng DaemonSet hoặc placement policy rõ ràng, giới hạn node label và quyền service account. Không cho workload tenant tự chọn node chỉ để truy cập host path.

## 18. Host mount trong CSI và storage plugin

CSI node plugin có thể cần mount propagation và quyền truy cập filesystem của node để quản lý volume. Đây là use case hạ tầng đặc biệt, không nên lấy làm mẫu cho ứng dụng thông thường.

Rà soát:

- Driver và version được hỗ trợ.
- Image provenance và signature.
- Quyền privileged, capabilities và host mount cần thiết.
- Socket kubelet hoặc CSI registration path.
- Node plugin chạy trên node pool nào.
- Controller và node service account có quyền gì.
- Network egress và secret access.
- Cách driver mount, unmount và cleanup.
- Audit log và quy trình vá lỗi.
- Exception được giới hạn theo vendor, version và mục đích.

Nếu plugin cần privileged mode hoặc `Bidirectional` propagation, ghi rõ lý do và cách giảm blast radius. Tách workload ứng dụng khỏi Pod của plugin và không cấp quyền điều khiển plugin cho tenant.

## 19. Pod Security và admission policy

Admission control là điểm phù hợp để ngăn manifest tạo host mount không được phép trước khi Pod được lưu hoặc khởi chạy.

Policy có thể:

- Từ chối `hostPath` mặc định.
- Chỉ cho phép path cụ thể trong namespace hoặc workload đã phê duyệt.
- Yêu cầu mount read-only.
- Chặn path nhạy cảm như runtime socket, kubelet và system configuration.
- Từ chối `Bidirectional` propagation nếu không có exception.
- Từ chối privileged container và host namespace.
- Yêu cầu `runAsNonRoot`, seccomp và capability drop.
- Yêu cầu owner label, purpose và expiry cho exception.
- Kiểm tra image provenance và service account.
- Ghi audit khi policy cho phép ngoại lệ.

Pod Security Admission và Pod Security Standards cung cấp baseline cho nhiều cấu hình nguy hiểm; tổ chức có thể cần policy engine bổ sung để kiểm soát path cụ thể, owner và thời hạn ngoại lệ. Kiểm tra policy theo phiên bản cluster và mode enforcement thực tế.

Ví dụ policy dạng khái niệm:

~~~yaml
policy:
  hostPath:
    default: deny
    allowed:
      - workload: node-log-agent
        path: /var/log/my-service
        access: readOnly
        nodePool: observability
        owner: platform-observability
        expiry: reviewed-date
  mountPropagation:
    bidirectional: deny-unless-approved
  privileged: deny
~~~

Đây là mô hình minh họa, không phải cú pháp trực tiếp của một policy engine. Cần triển khai bằng công cụ và schema đang được tổ chức sử dụng.

## 20. Thay thế host mount bằng thiết kế ít quyền hơn

Nhiều nhu cầu có thể được đáp ứng mà không cấp quyền truy cập filesystem host tùy ý.

| Nhu cầu | Lựa chọn nên xem xét |
|---|---|
| Lưu dữ liệu ứng dụng | PVC hoặc storage service |
| Cấu hình không nhạy cảm | ConfigMap hoặc config service |
| Credential | Secret manager hoặc external secret integration |
| Log | stdout/stderr và log collector |
| Metrics | Metrics endpoint có xác thực hoặc agent chuyên dụng |
| Device | Kubernetes device plugin |
| Truy cập dữ liệu node | API quản trị hoặc agent giới hạn |
| Đồng bộ file | Object storage hoặc service transfer |
| Runtime operation | API chuyên biệt với quyền hẹp |
| Chứng thư | Certificate manager hoặc CSI integration |

Nếu buộc phải dùng host mount, giảm phạm vi tới một path chuyên dụng, chỉ đọc nếu có thể, owner rõ ràng, node pool giới hạn và exception có thời hạn.

## 21. Logging và giám sát host mount

Theo dõi thay đổi host mount giúp phát hiện workload mới truy cập filesystem node hoặc quyền mount bị mở rộng.

Sự kiện cần theo dõi:

- Pod mới khai báo `hostPath`.
- Source path hoặc mount target thay đổi.
- `readOnly` chuyển từ true sang false.
- Mount propagation thay đổi.
- Container chuyển sang privileged hoặc thêm capability.
- `hostPID`, `hostNetwork` hoặc `hostIPC` được bật.
- Service account hoặc node selector thay đổi.
- DaemonSet/CSI plugin được cập nhật.
- Process trong container truy cập runtime socket hoặc path nhạy cảm.
- Host file hoặc permission thay đổi bất thường.
- Admission policy bị sửa hoặc exception hết hạn.

Trường log hữu ích:

| Trường | Mục đích |
|---|---|
| Timestamp | Thời điểm |
| Cluster / node | Phạm vi hạ tầng |
| Namespace / Pod | Workload |
| Container / image | Process context |
| Host source / target | Đường dẫn mount |
| Read/write | Access mode |
| Propagation | Mount propagation |
| Security context | UID, capability, privileged |
| Service account | Identity của workload |
| Policy decision | Allow, deny hoặc exception |
| Request ID | Tương quan sự kiện |

Không ghi nội dung file, token hoặc secret để chứng minh truy cập. Dùng metadata, file audit event và request ID.

## 22. Kiểm thử host mount có phạm vi

Kiểm thử cần xác minh manifest, admission policy và mount runtime bằng workload thử nghiệm trên node được phê duyệt. Không thử đọc hoặc sửa file nhạy cảm trên host production.

### 22.1. Ma trận kiểm thử

| Trường hợp | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| HostPath mặc định | Tạo Pod test khai báo path không được phép | Admission từ chối |
| Allowed path | Deploy workload đã phê duyệt | Chỉ path đã định nghĩa được mount |
| Read-only | Thử ghi vào mount test | Ghi bị từ chối |
| Root filesystem | Kiểm tra `readOnlyRootFilesystem` | Rootfs không ghi được |
| Sensitive path | Policy với runtime socket/kubelet path | Bị từ chối |
| Propagation | Kiểm tra mode None và exception | Không có propagation ngoài nhu cầu |
| UID/GID | Kiểm tra file permission với UID workload | Chỉ quyền được dự kiến có hiệu lực |
| Symlink/subPath | Dùng fixture test trong sandbox | Không thoát khỏi path được phép |
| Privileged combination | Thử manifest bật privileged/host namespace | Admission từ chối |
| Scheduling | Kiểm tra node selector và toleration | Chỉ node pool được phê duyệt |
| Runtime socket | Workload không có quyền socket | Không thể truy cập socket |
| CSI plugin | Rà soát version, mount và privilege | Đúng baseline và exception |
| Audit | Tạo manifest test allow/deny | Có event và owner |
| Cleanup | Xóa Pod test | Mount và file tạm được dọn theo thiết kế |

### 22.2. Phương pháp

- Ưu tiên đọc manifest, admission policy và runtime state.
- Dùng namespace và node pool test.
- Tạo host directory giả lập, không chứa dữ liệu thật.
- Dùng principal và service account thử nghiệm.
- Kiểm tra quyền bằng thao tác đọc/ghi trên fixture.
- Ghi image digest, Pod UID, node, request ID và policy version.
- Xác minh mount thực tế trong container và trên node.
- Dọn fixture và workload sau khi kiểm tra.

### 22.3. Giới hạn an toàn

- Không mount runtime socket production để thử lệnh quản trị.
- Không đọc `/etc`, credential, kubelet state hoặc dữ liệu người dùng thật.
- Không ghi vào filesystem host production.
- Không thử `Bidirectional` propagation trên node đang chạy workload quan trọng.
- Không bật privileged hoặc host namespace trên production chỉ để chứng minh rủi ro.
- Dừng khi phát hiện mount ngoài phạm vi hoặc node có dấu hiệu bất ổn.

## 23. Ứng phó khi host mount bị lạm dụng

Khi phát hiện workload có thể đã truy cập hoặc sửa dữ liệu host ngoài mục đích:

1. Xác định cluster, node, namespace, Pod, container và image digest.
2. Thu thập manifest, mount configuration, admission decision và audit log.
3. Xác định host source, target, access mode và propagation.
4. Đánh giá dữ liệu hoặc socket mà workload có thể truy cập.
5. Cô lập workload hoặc node theo incident playbook.
6. Thu hồi service account token và credential có thể bị lộ.
7. Kiểm tra file host, permission, systemd unit, runtime state và process bất thường.
8. Kiểm tra các Pod hoặc workload khác dùng chung node/path.
9. Thay đổi admission policy và mount configuration sau khi xác định nguyên nhân.
10. Khôi phục file hoặc node từ nguồn tin cậy nếu integrity bị ảnh hưởng.
11. Xác minh không còn mount, process hoặc credential persistence.
12. Bổ sung regression test và review các exception tương tự.

Nếu runtime socket hoặc kubelet credential có thể đã bị truy cập, đánh giá sự cố ở cấp node/cluster, không chỉ xóa Pod. Kiểm tra thay đổi workload, RBAC, secret, node configuration và audit pipeline.

## 24. Sai lầm thường gặp

**Coi container filesystem là ranh giới tuyệt đối.** Bind mount có thể nối trực tiếp tới host. Kiểm kê source và quyền của mọi mount.

**Mount cả thư mục host để đọc một file.** Những file khác có thể xuất hiện trong tương lai và bị lộ. Chỉ mount path con cần thiết.

**Nghĩ read-only rootfs làm mọi volume read-only.** Volume mount có mode riêng. Đặt `readOnly: true` cho từng mount cần bảo vệ.

**Mount runtime socket để tiện quản lý.** Socket có thể trao quyền điều khiển runtime. Dùng API chuyên biệt và quyền hẹp.

**Dùng `DirectoryOrCreate` tùy tiện.** Pod có thể tạo path trên host với owner/mode không như dự kiến. Provision directory trước và kiểm soát permission.

**Bật `Bidirectional` propagation để sửa lỗi.** Mount có thể truyền ngược lên host. Chỉ dùng cho plugin cần thiết và có sandbox.

**Dựa vào `hostPath.type` để bảo vệ dữ liệu.** Type chỉ kiểm tra loại đối tượng. Cần permission, policy và path restriction.

**Cho Pod tenant tự chọn host path.** Tenant có thể truy cập tài nguyên node ngoài phạm vi. Admission policy cần deny mặc định.

**Chỉ kiểm tra manifest.** Runtime, chart overlay hoặc admission mutation có thể làm mount thực tế khác dự kiến. Xác minh trạng thái sau deploy.

**Bỏ qua UID/GID và MAC policy.** Quyền thực tế phụ thuộc filesystem owner, user namespace, SELinux và AppArmor. Kiểm tra identity và policy tại runtime.

**Cho rằng hostPath có dữ liệu giống nhau trên mọi node.** Path có thể khác hoặc không tồn tại. Giới hạn scheduling và kiểm tra node pool.

**Không rà soát CSI/DaemonSet.** Plugin hạ tầng thường cần quyền cao. Inventory và review chúng như workload đặc quyền.

## 25. Checklist rà soát host mount

- [ ] Đã kiểm kê mọi bind mount và `hostPath` ở manifest lẫn runtime.
- [ ] Mỗi host mount có owner, purpose, source path và review date.
- [ ] Không dùng host mount nếu có storage/API/volume thay thế phù hợp.
- [ ] Source path cụ thể, không mount parent directory quá rộng.
- [ ] Mount read-only nếu workload chỉ cần đọc.
- [ ] Root filesystem được đặt read-only khi ứng dụng hỗ trợ.
- [ ] `hostPath.type` được chọn phù hợp; không tự tạo path ngoài ý muốn.
- [ ] Runtime socket và kubelet credential không được mount vào workload thường.
- [ ] `/proc`, `/sys`, `/dev`, `/etc` và thư mục credential được bảo vệ.
- [ ] Mount propagation giữ ở None trừ ngoại lệ đã phê duyệt.
- [ ] `subPath` không nhận input tùy ý và được kiểm tra path.
- [ ] UID/GID, mode, ACL và MAC policy được xác minh.
- [ ] Privileged, hostPID, hostNetwork và capabilities được giới hạn.
- [ ] Seccomp, AppArmor hoặc SELinux được bật theo baseline.
- [ ] Pod scheduling chỉ tới node pool phù hợp.
- [ ] Admission policy deny hostPath mặc định và kiểm soát exception.
- [ ] CSI và DaemonSet đặc quyền có inventory và version review.
- [ ] Audit ghi nhận mount, policy decision và security context.
- [ ] Có kiểm thử read/write bằng fixture trong môi trường riêng.
- [ ] Có quy trình xử lý host file hoặc credential bị truy cập ngoài ý muốn.

## 26. Đầu ra cần có

Một hoạt động rà soát host mount nên tạo ra:

1. **Host mount inventory:** workload, node, source path, target path, type, mode và owner.
2. **Host path sensitivity map:** dữ liệu, socket, device hoặc cấu hình có thể truy cập.
3. **Mount data-flow map:** manifest, admission, scheduler, kubelet, runtime và process consumer.
4. **Permission matrix:** UID/GID, owner, group, mode, ACL và MAC policy.
5. **Mount propagation register:** mode, use case, node scope và exception.
6. **Privileged workload register:** hostPath, runtime socket, capability và host namespace kết hợp.
7. **Admission policy baseline:** deny mặc định, allowlist path và điều kiện exception.
8. **Alternative design record:** PVC, ConfigMap, Secret, CSI, API hoặc agent chuyên dụng.
9. **Runtime evidence:** Pod UID, image digest, node, mount option và policy decision.
10. **Test evidence:** fixture, thao tác đọc/ghi, kết quả policy và cleanup.
11. **Monitoring plan:** host mount drift, socket access, file change và exception expiry.
12. **Incident playbook:** isolate workload/node, revoke credential, kiểm tra integrity và recovery.

Các đầu ra phải liên kết mount với workload, node, path, permission, security context và owner. Khi một chart hoặc DaemonSet mới yêu cầu hostPath, nhóm có thể xác định dữ liệu node nào sẽ lộ, quyền nào được cấp, node nào chịu ảnh hưởng và cách kiểm tra sau triển khai.

Host mount là một đường nối trực tiếp giữa container và filesystem của node. Khi tổ chức hạn chế host path, ưu tiên mount chỉ đọc, loại bỏ runtime socket khỏi workload thường, kiểm soát propagation và privilege, giới hạn node placement và xác minh runtime state, ranh giới container có thể được duy trì rõ ràng hơn và blast radius khi workload bị xâm nhập được thu hẹp.

