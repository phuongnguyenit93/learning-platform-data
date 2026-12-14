# Rủi ro của host network, host PID và host IPC

Trong mô-đun **DEVSECOPS_CONTAINER_SECURITY**, bảo mật container không dừng ở việc tạo image sạch, quét lỗ hổng, lập SBOM hay bảo vệ registry. Sau khi một image được xác minh và đưa vào vận hành, **cách cấu hình container/Pod ở runtime** quyết định những tài nguyên nào của node mà tiến trình có thể quan sát và sử dụng. Một image ít lỗ hổng vẫn có thể trở thành điểm xâm nhập nguy hiểm nếu runtime cho nó dùng chung namespace với host.

Bài học thuộc chương **Cấu hình runtime**, tập trung vào ba lựa chọn cần xét kỹ: **host network**, **host PID** và **host IPC**. Chúng hữu ích trong một số tác vụ hạ tầng/giám sát, nhưng làm giảm khả năng cô lập mà container thông thường phải có. Mục tiêu không chỉ là nhớ các cờ nguy hiểm, mà còn biết **vì sao chúng nguy hiểm, khi nào có ngoại lệ hợp lý, cách kiểm tra và cách đặt rào chắn ở Docker/Kubernetes**.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vai trò của Linux network, PID và IPC namespace trong cô lập container.
2. Chỉ ra tài nguyên host mà một container có thể quan sát/truy cập khi dùng `--network host`, `--pid host`, `--ipc host` hoặc các trường Kubernetes tương ứng.
3. Phân biệt **chia sẻ namespace** với **được cấp quyền root/capability**; tránh kết luận rằng dùng host PID tự động có thể thao túng mọi process.
4. Nhận diện rủi ro lộ dịch vụ loopback, va chạm port, đọc metadata tiến trình, IPC chung và tương tác nguy hiểm với `privileged`, `hostPath` hoặc Linux capabilities.
5. Dùng Pod Security Admission, security context, RBAC, chính sách mạng và cơ chế review ngoại lệ để kiểm soát.
6. Thực hiện bài thực hành chỉ đọc ở Docker, kiểm thử chặn Pod không an toàn bằng Kubernetes admission và ghi nhận bằng chứng kiểm chứng.

## 1. Từ container đến namespace: ranh giới được tạo ra thế nào?

Container Linux là tập hợp các tiến trình sử dụng **kernel của host**; nhiều cơ chế cô lập dựa trên namespaces, cgroups, thông tin định danh người dùng, Linux capabilities và các bộ lọc bảo mật như seccomp/AppArmor/SELinux. Namespace giới hạn **tầm nhìn** của tiến trình đối với một loại tài nguyên; cgroups giới hạn hoặc phân bổ tài nguyên; quyền/capability quyết định tiến trình được phép làm gì.

Ba namespace ở bài này:

| Namespace | Khi cô lập mặc định | Khi dùng namespace của host |
| --- | --- | --- |
| **Network** | Container có interfaces, routing table, địa chỉ/port và network stack riêng theo cấu hình runtime/CNI | Dùng chung network namespace với node: interfaces, địa chỉ IP, routing, localhost và không gian port |
| **PID** | Process bên trong có PID namespace riêng; thường chỉ nhìn thấy những process trong phạm vi namespace đó | Nhìn thấy PID/process của host theo `/proc` và các giới hạn quyền/mount thực tế |
| **IPC** | System V IPC objects, POSIX message queues được cô lập; cơ chế shared memory còn chịu ảnh hưởng mount namespace | Dùng chung IPC namespace của node, làm tăng khả năng nhìn thấy hoặc tương tác với IPC objects của tiến trình khác |

Trong Kubernetes, các container **cùng một Pod** mặc định dùng chung network namespace và IPC namespace của **Pod**, không phải của node. PID namespace giữa các container trong Pod thường tách biệt trừ khi bật `shareProcessNamespace: true`; trường này cho phép các container trong **Pod** chia sẻ quan sát process của nhau, khác với `hostPID: true` dùng PID namespace của node.

```mermaid
flowchart TD
    H["Linux node / host kernel"] --> N["Host network namespace"]
    H --> P["Host PID namespace"]
    H --> I["Host IPC namespace"]
    H --> C["Pod / container mặc định"]
    C --> CN["Network namespace riêng của Pod"]
    C --> CP["PID namespace riêng của container/Pod"]
    C --> CI["IPC namespace riêng của Pod"]
    C -. "hostNetwork: true" .-> N
    C -. "hostPID: true" .-> P
    C -. "hostIPC: true" .-> I
```

**Quan trọng:** Tham gia namespace host **không tự cấp thêm UID, Linux capabilities, quyền đọc file, quyền ptrace hay mount host filesystem**. Một tiến trình không đặc quyền có thể thấy tài nguyên host mà vẫn bị từ chối thao tác lên chúng. Rủi ro tăng mạnh khi tính năng này kết hợp các quyền rộng khác, hoặc khi dịch vụ host có cơ chế xác thực yếu.

## 2. Bản đồ cấu hình Docker và Kubernetes

| Mục đích | Docker / Docker CLI | Kubernetes PodSpec | Nguyên tắc thông thường |
| --- | --- | --- | --- |
| Dùng network namespace host | `docker run --network host ...` | `spec.hostNetwork: true` | Tắt với workload ứng dụng thường |
| Dùng PID namespace host | `docker run --pid host ...` | `spec.hostPID: true` | Tắt, chỉ cân nhắc với agent giám sát node đã duyệt |
| Dùng IPC namespace host | `docker run --ipc host ...` | `spec.hostIPC: true` | Tắt, chỉ dùng trong tình huống tương thích thật sự cần |
| Chia sẻ process trong cùng Pod | Không có trường Pod tương đương trực tiếp; Docker có chế độ join PID namespace container khác | `spec.shareProcessNamespace: true` | Khác với host PID; chỉ dùng khi có nhu cầu các container cùng Pod |

Trong Pod Kubernetes, cả ba trường `hostNetwork`, `hostPID`, `hostIPC` đều là boolean, mặc định `false` khi không khai báo. Chúng thuộc **Pod spec**, không phải `containers[].securityContext`. Do đó, kiểm tra từng `securityContext` mà bỏ qua `spec.host*` sẽ không phát hiện được cấu hình nguy hiểm.

Mẫu Pod thông thường:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: safe-app
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  dnsPolicy: ClusterFirst
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/team/app@sha256:<digest-da-xac-minh>
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

`<digest-da-xac-minh>` là placeholder, cần thay bằng một digest OCI thật trước khi triển khai. `runAsUser` phải khớp với nhu cầu filesystem của image. Các kiểm soát khác như mount secret, ServiceAccount, resource limit, NetworkPolicy và AppArmor/SELinux vẫn cần thiết tùy ứng dụng; không có một trường YAML nào thay thế toàn bộ bảo mật runtime.

## 3. Host network: mất ranh giới network namespace

### 3.1 Điều gì thay đổi?

Với Docker trên Linux, `--network host` cho container sử dụng network namespace của Docker host. Nó không nhận địa chỉ IP riêng như bridge container. Khi tiến trình bind `0.0.0.0:8080` trong chế độ này, nó bind trực tiếp port 8080 trên host (nếu port khả dụng và tiến trình có quyền). Các lựa chọn publish `-p` hoặc `-P` không có ý nghĩa trong host networking và Docker có thể phát cảnh báo bỏ qua chúng.

Ví dụ:

```bash
# Tham khảo cú pháp; chỉ chạy trên môi trường lab được phép.
docker run --rm --network host alpine:3.23 \
  sh -c 'echo "Network namespace:"; readlink /proc/self/ns/net; head -n 3 /proc/net/route'
```

Trong Kubernetes:

```yaml
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
```

Với Pod Linux cần host networking nhưng vẫn dùng DNS của cluster, thường phải khai báo `dnsPolicy: ClusterFirstWithHostNet`. Nếu để `ClusterFirst` thông thường, phân giải DNS có thể rơi về cấu hình DNS của node. Chọn đúng DNS policy **không loại bỏ rủi ro** do dùng chung network namespace. Môi trường Windows có khác biệt hỗ trợ DNS policy này.

### 3.2 Các rủi ro thực tế

1. **Tiếp cận các dịch vụ ở localhost của node.** Một dịch vụ quản trị hoặc giám sát chỉ bind `127.0.0.1` trên node có thể bị process trong host-network container truy cập qua cùng loopback. Khả năng truy cập thực tế vẫn phụ thuộc cổng, xác thực và firewall.
2. **Phơi bày dịch vụ ra interfaces của node.** Một ứng dụng vô tình listen `0.0.0.0` có thể xuất hiện trên địa chỉ node mà không qua cơ chế `Service`/`Ingress` mong muốn. Việc port nào tới được từ xa vẫn phụ thuộc host firewall/cloud rules.
3. **Va chạm port và gây gián đoạn.** Hai Pod host-network trên cùng node cùng cố bind port sẽ xung đột; có thể ảnh hưởng service host khác.
4. **Khác biệt chính sách mạng.** Nhiều CNI triển khai Kubernetes NetworkPolicy cho lưu lượng Pod qua network riêng; hỗ trợ kiểm soát host-network traffic phụ thuộc CNI và cấu hình. Không được giả định một `NetworkPolicy` mặc định sẽ chặn mọi đường truy cập của Pod host-network.
5. **Giảm độ tin cậy của phân vùng tenant.** Ứng dụng không đáng tin có thể có đường mạng trực tiếp hơn tới dịch vụ nội bộ node hoặc các endpoint chỉ có host route; nguy cơ tăng nếu kết hợp `CAP_NET_RAW`, `CAP_NET_ADMIN` hoặc `privileged`.

**Không suy diễn quá mức:** `hostNetwork: true` tự nó không cấp `CAP_NET_ADMIN`, không cho phép bắt mọi gói tin hoặc thay routing table nếu thiếu quyền. Rủi ro đến từ việc mất cô lập và **quyền thực tế** mà process có được.

### 3.3 Phương án thay thế

- Với dịch vụ HTTP/TCP thông thường, dùng mạng Pod mặc định, `Service` (ClusterIP, LoadBalancer, NodePort khi phù hợp) và Ingress/Gateway.
- Với nhu cầu mở một hoặc vài port trên node, cân nhắc `hostPort` chỉ sau khi đánh giá scheduling/port collision và NetworkPolicy; nó vẫn là quyền truy cập gần host và **không phải ngoại lệ miễn review**.
- Với giám sát mạng, ưu tiên giải pháp agent đã thẩm định hoặc API/telemetry do hạ tầng cung cấp; nếu cần CNI daemon có host network, cô lập nó trong namespace/nhóm node được kiểm soát.
- Bảo vệ các dịch vụ node qua xác thực, TLS, firewall và giới hạn quyền; không dựa vào “chỉ bind localhost” như ranh giới an toàn trước host-network workload.

## 4. Host PID: nhìn thấy không gian tiến trình của node

### 4.1 Điều gì thay đổi?

Trong chế độ thông thường, một container có PID namespace riêng, process bên trong có thể thấy PID 1 của chính container. Khi chạy `docker run --pid host ...` hoặc bật `hostPID: true` cho Pod, tiến trình đi vào PID namespace của node và có thể quan sát các process host qua `ps`, `/proc`, tùy thiết lập mount `/proc`, quyền và bảo vệ kernel.

Ví dụ Docker dùng **chỉ đọc**:

```bash
docker run --rm --pid host \
  --user 65534:65534 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only alpine:3.23 \
  sh -c 'echo "PID namespace:"; readlink /proc/self/ns/pid; echo "PID 1 command:"; head -n 1 /proc/1/comm'
```

`/proc/1/comm` thường cho biết tên tiến trình PID 1 của host Linux/VM Docker, không phải PID 1 của riêng container. Trên Docker Desktop, “host” của Docker daemon có thể là **Linux VM**; đừng đồng nhất kết quả với toàn bộ tiến trình của Windows/macOS.

### 4.2 Rủi ro theo từng mức quyền

| Điều kiện | Điều có thể xảy ra | Giới hạn cần hiểu |
| --- | --- | --- |
| Chỉ `hostPID`, user không đặc quyền, capabilities tối thiểu | Tăng khả năng thấy PID, tên process và một phần metadata | Kernel `/proc`, `hidepid`, quyền UID, Yama, ptrace restrictions vẫn giới hạn thông tin và thao tác |
| Cùng UID/quyền phù hợp với process host | Một số thông tin process, command line hoặc tương tác tín hiệu có thể truy cập | Phụ thuộc quyền thực tế và chính sách kernel/LSM |
| `hostPID` kết hợp `CAP_SYS_PTRACE` hoặc `privileged` | Tăng nguy cơ theo dõi, debug/đọc bộ nhớ hoặc can thiệp process host | Đây là kết hợp cần đặc biệt ngăn ngừa, không phải hiệu ứng mặc định của `hostPID` |
| `hostPID` kết hợp host filesystem mount | Có thể hỗ trợ dò cấu trúc process và tài nguyên node trong sự cố | HostPath, mount và capabilities mới quyết định khả năng thay đổi file host |

Ví dụ tình huống sự cố: ứng dụng có host PID và đặc quyền rộng bị khai thác; tiến trình tấn công có thể dùng metadata process để tìm agent giám sát, kubelet hoặc dịch vụ nội bộ, rồi khai thác quyền khác nếu có. Không được khẳng định nó “tự động kill mọi tiến trình trên host”: thao tác gửi signal hoặc ptrace phải vượt qua kiểm soát quyền tương ứng.

### 4.3 Phương án thay thế

- Dùng logging, metrics, tracing từ ứng dụng và các hệ thống quan sát được phân quyền.
- Với việc debug process **trong cùng Pod**, đánh giá `shareProcessNamespace: true` hoặc ephemeral container theo quy trình `kubectl debug`/RBAC, thay vì mở host PID cho cả Pod.
- Với giám sát node đặc thù, dùng DaemonSet agent đáng tin, policy riêng và tài khoản ít quyền; không cấp host PID cho service ứng dụng đại trà.
- Giữ `allowPrivilegeEscalation: false`, `capabilities.drop: ["ALL"]`, seccomp `RuntimeDefault` và user không phải root, kể cả với ngoại lệ đã được duyệt.

## 5. Host IPC: dùng chung đối tượng liên tiến trình với node

### 5.1 IPC namespace cô lập điều gì?

**IPC** (*Inter-Process Communication*) giúp các tiến trình trao đổi dữ liệu hoặc đồng bộ. Linux IPC namespace cô lập chủ yếu **System V IPC** (shared memory segments, semaphores, message queues) và **POSIX message queues**. POSIX shared memory thường được hiện thực qua file trong `/dev/shm` và còn phụ thuộc **mount namespace**: chỉ bật host IPC không tự khẳng định rằng container đang dùng cùng mount `/dev/shm` của host trong mọi runtime.

Với Docker:

```bash
# Xem namespace và danh sách System V shared memory, không đọc payload.
docker run --rm --ipc host \
  --user 65534:65534 \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --read-only alpine:3.23 \
  sh -c 'echo "IPC namespace:"; readlink /proc/self/ns/ipc; echo "System V SHM header:"; head -n 2 /proc/sysvipc/shm'
```

Trong Kubernetes:

```yaml
spec:
  hostIPC: true
```

`hostIPC: true` cho Pod dùng chung IPC namespace với node. Nó **không tự cấp quyền** đọc mọi vùng shared memory; việc xem/đọc/sửa một đối tượng còn phụ thuộc owner UID/GID, mode, capabilities và kiểm soát kernel. Tuy nhiên, metadata và các đối tượng cấp quyền sai có thể lộ, và các ID/tên namespace có thể xung đột với workload khác.

### 5.2 Các rủi ro chính

- **Rò rỉ thông tin qua IPC objects:** các segment/queue có phân quyền lỏng lẻo có thể bị process không mong muốn trên cùng namespace phát hiện hoặc truy cập.
- **Can thiệp và tranh chấp:** process có quyền có thể tác động System V semaphores/queues hoặc tài nguyên dùng chung, gây treo hoặc sai dữ liệu của dịch vụ khác.
- **Cạn tài nguyên/DoS:** các giới hạn tài nguyên IPC và hành vi tạo shared memory/queue có thể ảnh hưởng ứng dụng khác dùng cùng namespace, tùy kernel limits/cgroups và quyền.
- **Nhầm lẫn về `/dev/shm`:** nhiều workload muốn mở rộng shared memory chỉ cần thay kích thước tmpfs trong container/Pod; **không cần** tham gia IPC namespace host.

### 5.3 Phương án thay thế cho shared memory

Với Docker, nhu cầu tăng dung lượng POSIX shared memory bên trong container thường có thể dùng:

```bash
# Container vẫn giữ IPC namespace riêng; không dùng --ipc host.
docker run --rm --shm-size=256m alpine:3.23 \
  sh -c 'df -h /dev/shm'
```

Với Kubernetes, có thể dùng `emptyDir` kiểu memory và mount vào `/dev/shm` để tạo vùng chia sẻ phù hợp cho các container trong **cùng Pod**, kèm `sizeLimit`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: shm-demo
spec:
  hostIPC: false
  volumes:
    - name: shared-memory
      emptyDir:
        medium: Memory
        sizeLimit: 256Mi
  containers:
    - name: worker
      image: busybox:1.36.1
      command: ["sh", "-c", "df -h /dev/shm; sleep 60"]
      volumeMounts:
        - name: shared-memory
          mountPath: /dev/shm
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile:
          type: RuntimeDefault
```

Memory-backed `emptyDir` sử dụng tài nguyên bộ nhớ node và được tính vào giới hạn thích hợp của Pod/container; cấu hình cả memory request/limit, `sizeLimit` và quan sát sử dụng. Với workload dùng System V IPC cần một kiến trúc chia sẻ khác, phải đánh giá đặc tính ứng dụng và các namespace liên quan; `emptyDir` không phải cơ chế chia sẻ System V IPC tùy ý qua các Pod.

## 6. Ba cờ nguy hiểm khi kết hợp đặc quyền khác

`hostNetwork`, `hostPID` và `hostIPC` là các **cờ giảm cô lập**, nhưng mức độ nghiêm trọng phụ thuộc các ranh giới còn lại. Cần review tổng hợp thay vì xem từng cờ độc lập.

| Kết hợp | Nguy cơ tăng lên | Hướng kiểm soát |
| --- | --- | --- |
| Host network + `NET_ADMIN`/`NET_RAW` | Có thể tác động hoặc quan sát tài nguyên mạng vượt nhu cầu ứng dụng | Drop capabilities không cần, bảo vệ network policy/node firewall |
| Host PID + `SYS_PTRACE` | Có thể tăng khả năng debug/đọc dữ liệu process khác nếu kiểm soát quyền cho phép | Không cấp `SYS_PTRACE`, dùng công cụ quan sát đã được duyệt |
| Host IPC + `privileged` | Dễ vượt kiểm soát quyền IPC hơn và tác động workload khác | Không dùng privileged, thu hẹp mục đích agent |
| Bất kỳ host namespace nào + `hostPath` nhạy cảm | Có thể kết hợp thông tin namespace và file/socket host để mở rộng tấn công | Không mount `/`, `/proc` hoặc container runtime socket nếu không cần; kiểm tra quyền volume |
| Host namespaces + chạy root + `allowPrivilegeEscalation` | Mở rộng đường lợi dụng lỗ hổng/hệ thống quyền | Run as non-root, `allowPrivilegeEscalation: false`, seccomp/AppArmor/SELinux |
| Host namespaces + thiếu NetworkPolicy/admission | Có thể bỏ qua mục tiêu segmentation và không bị kiểm soát ở lúc tạo Pod | PSA/validating admission, RBAC, giới hạn namespace và node |

Không dùng `privileged: true`, `hostNetwork: true`, `hostPID: true`, `hostIPC: true` như một “bộ công tắc gỡ lỗi” chung. Những tổ hợp này thường làm mất phần lớn các lợi ích cô lập container, nhất là khi thêm quyền mount/capabilities.

## 7. Lab A — So sánh namespace trong Docker (chỉ đọc)

**Môi trường:** một Linux VM thử nghiệm do bạn quản lý, có Docker Engine, shell và quyền chạy `docker`. Không chạy `--network host`/`--pid host`/`--ipc host` trên máy production hoặc host đa tenant chưa được chấp thuận. Mọi ví dụ chỉ đọc namespace và bảng kernel, **không gửi signal, tạo socket lắng nghe, thao tác IPC hay thay đổi cấu hình host**.

Docker Desktop trên Windows/macOS có thể chạy Docker daemon trong VM; namespace host ở ví dụ sẽ thuộc môi trường daemon/VM, nên kết quả khác khi chạy Docker Engine trực tiếp trên Linux.

Nếu dùng Docker Engine **ngay trên Linux VM đang thực hành**, hãy ghi thêm inode namespace từ shell của chính VM làm mốc so sánh:

```bash
readlink /proc/self/ns/net
readlink /proc/self/ns/pid
readlink /proc/self/ns/ipc
```

Các ID từ container dùng host namespace tương ứng sẽ khớp với host Linux trong điều kiện này. Nếu Docker daemon chạy từ xa hoặc trong Docker Desktop VM, namespace của máy chạy Docker CLI có thể khác namespace của Docker host; không dùng kết quả từ hai kernel khác nhau để kết luận cấu hình sai.

### 7.1 Kiểm tra network namespace

```bash
echo 'A. Mạng container bình thường'
docker run --rm \
  --cap-drop ALL --security-opt no-new-privileges \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/net; head -n 3 /proc/net/route'

echo 'B. Mạng host (chỉ đọc)'
docker run --rm --network host \
  --cap-drop ALL --security-opt no-new-privileges \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/net; head -n 3 /proc/net/route'
```

**Quan sát:** inode namespace (ví dụ `net:[402653....]`) và route có thể khác giữa hai lần chạy. Host mode trỏ tới network namespace của Docker host; route còn tùy cấu hình bridge/CNI/VM. Lệnh không test cổng để tránh phát sinh dịch vụ lắng nghe trên host.

### 7.2 Kiểm tra PID namespace

```bash
echo 'A. PID riêng'
docker run --rm \
  --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/pid; echo "PID 1:"; head -n 1 /proc/1/comm'

echo 'B. PID của host (chỉ đọc)'
docker run --rm --pid host \
  --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/pid; echo "PID 1:"; head -n 1 /proc/1/comm'
```

**Quan sát:** container riêng thường thấy PID 1 là tiến trình entrypoint của nó, còn container host-PID nhìn thấy tiến trình PID 1 của host Linux/VM. Trên hệ thống có `hidepid` hoặc bảo vệ `/proc` chặt, lệnh đọc metadata có thể bị từ chối; đó là một kiểm soát hữu ích, không phải lý do hạ bảo mật.

### 7.3 Kiểm tra IPC namespace

```bash
echo 'A. IPC riêng'
docker run --rm \
  --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/ipc; head -n 2 /proc/sysvipc/shm'

echo 'B. IPC host (chỉ xem danh sách)'
docker run --rm --ipc host \
  --user 65534:65534 --cap-drop ALL \
  --security-opt no-new-privileges --read-only \
  alpine:3.23 sh -c \
  'readlink /proc/self/ns/ipc; head -n 2 /proc/sysvipc/shm'
```

**Quan sát:** namespace ID khác nhau là dấu hiệu cô lập. Danh sách System V SHM có thể trống ở cả hai bên nếu host không có đối tượng nào; **không dùng số dòng SHM** làm chứng cứ duy nhất cho việc cô lập. Các lệnh không truy cập payload và không chứng minh mọi cơ chế IPC đều chịu cùng một namespace.

### 7.4 Kiểm chứng cấu hình từ Docker daemon

Với các container đang chạy mà bạn **được phép xem**, có thể kiểm tra read-only:

```bash
docker ps -q | while read -r id; do
  docker inspect --format \
    '{{.Name}} network={{.HostConfig.NetworkMode}} pid={{.HostConfig.PidMode}} ipc={{.HostConfig.IpcMode}}' \
    "$id"
done
```

**Kỳ vọng:** container có `host` ở trường tương ứng phải được đưa vào danh sách review. Không kết luận an toàn chỉ vì tên container không chứa chữ “host”; đánh giá các trường cấu hình thực. Lab dùng `--rm` nên container thử nghiệm được xóa sau mỗi lệnh. Không chạy lệnh `docker system prune` trên máy chung để “dọn lab”.

## 8. Lab B — Dùng Pod Security Admission chặn host namespaces

**Môi trường:** cluster Kubernetes **thử nghiệm** có Pod Security Admission và quyền tạo namespace, áp dụng Pod. Không thay đổi policy của namespace đang chạy workload thật. Cài `kubectl` và truy cập cluster theo hướng dẫn của đội hạ tầng.

Kubernetes Pod Security Standards (PSS) **Baseline** và **Restricted** đều cấm `spec.hostNetwork`, `spec.hostPID`, `spec.hostIPC` bằng giá trị `true`. Pod Security Admission (PSA) có ba chế độ: `enforce` (từ chối Pod vi phạm), `warn` (cảnh báo) và `audit` (đánh dấu vào audit). Chính sách mức namespace được cấu hình bằng labels, với ngoại lệ cluster-wide do quản trị thiết lập. PSA thường đánh giá lúc tạo Pod; đổi policy không tự xóa hoặc sửa những Pod đã tồn tại.

### 8.1 Tạo namespace thử nghiệm

```bash
kubectl create namespace runtime-namespace-lab

kubectl label namespace runtime-namespace-lab \
  pod-security.kubernetes.io/enforce=restricted \
  pod-security.kubernetes.io/warn=restricted \
  --overwrite

kubectl get namespace runtime-namespace-lab --show-labels
```

Nếu namespace đã tồn tại, kiểm tra trước khi dùng lại và xác nhận bạn là người sở hữu lab đó. `enforce-version` có thể được pin vào minor version Kubernetes đang chạy để tránh thay đổi hành vi bất ngờ khi nâng cluster; ví dụ không cố định sẵn một version trong bài vì cluster của người học khác nhau.

### 8.2 Tạo manifest Pod không an toàn, giữ các kiểm soát khác hợp lệ

Trong thư mục lab, tạo file `hostnet-denied.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: hostnet-denied
spec:
  hostNetwork: true
  dnsPolicy: ClusterFirstWithHostNet
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Lệnh **server-side dry run** kiểm tra admission mà không tạo Pod thật:

```bash
kubectl apply --dry-run=server \
  -n runtime-namespace-lab \
  -f hostnet-denied.yaml
```

**Kết quả mong đợi:** API server từ chối với thông báo đại ý `violates PodSecurity "restricted"` và `host namespaces` / `hostNetwork=true`. Nếu lệnh lỗi vì không kết nối được API server, thiếu RBAC hoặc YAML không hợp lệ thì **chưa chứng minh** PSA chặn đúng host namespace.

Để biến kiểm tra thành gate có phân biệt nguyên nhân:

```bash
if kubectl apply --dry-run=server \
     -n runtime-namespace-lab \
     -f hostnet-denied.yaml > psa-result.txt 2>&1; then
  printf '%s\n' 'FAIL: unsafe Pod was accepted' >&2
  exit 1
elif grep -Eq 'host namespaces|hostNetwork' psa-result.txt; then
  printf '%s\n' 'PASS: PSA rejected host network usage'
else
  printf '%s\n' 'INCONCLUSIVE: another failure occurred' >&2
  cat psa-result.txt >&2
  exit 1
fi
```

`psa-result.txt` chỉ là log lab; trong CI thực tế, lọc dữ liệu nhạy cảm trước khi lưu/chia sẻ log. Kết quả test chỉ xác minh tình huống cụ thể, không chứng minh toàn cluster có policy nhất quán.

### 8.3 Xác minh Pod an toàn được phép

Tạo `pod-safe.yaml`, giữ cấu hình tương tự nhưng không tham gia namespace host:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-safe
spec:
  hostNetwork: false
  hostPID: false
  hostIPC: false
  dnsPolicy: ClusterFirst
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36.1
      command: ["sh", "-c", "sleep 60"]
      securityContext:
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

```bash
kubectl apply --dry-run=server \
  -n runtime-namespace-lab \
  -f pod-safe.yaml
```

**Kết quả mong đợi:** yêu cầu dry-run được chấp nhận nếu cluster không có policy bổ sung cấm hình thức Pod này. Không nhất thiết phải tạo/đợi Pod chạy; mục tiêu bài lab là kiểm tra **admission**, không phải hành vi image. Để thử `hostPID` và `hostIPC`, thay đúng một trường ở bản manifest kiểm thử bằng `true` rồi chạy lại dry-run; ghi rõ nguyên nhân từ chối.

### 8.4 Audit các Pod hiện có (chỉ đọc)

Với quyền `list pods` ở phạm vi được phép và `jq`, kiểm kê Pod đang dùng namespace host:

```bash
kubectl get pods -A -o json | jq -r '
  .items[]
  | select(
      (.spec.hostNetwork // false)
      or (.spec.hostPID // false)
      or (.spec.hostIPC // false)
    )
  | [
      .metadata.namespace,
      .metadata.name,
      (.spec.hostNetwork // false),
      (.spec.hostPID // false),
      (.spec.hostIPC // false)
    ]
  | map(tostring)
  | @tsv
'
```

Nếu thiếu quyền list toàn cluster, dùng `kubectl get pods -n <namespace> -o json` với namespace được cấp. Audit cả manifest của Deployment, DaemonSet, StatefulSet, Job/CronJob trong GitOps/CI vì một số template có thể chưa tạo Pod; Pod Security Admission có thể cảnh báo ở controller nhưng enforcement thường áp dụng khi Pod được tạo. Kiểm tra cả các namespace hệ thống/ngoại lệ được phê duyệt.

### 8.5 Dọn namespace lab

```bash
# Chỉ xóa namespace lab do chính bạn tạo và xác nhận không có resource khác.
kubectl delete namespace runtime-namespace-lab
```

Không chạy lệnh này với namespace có Pod của người khác. Lưu bằng chứng kiểm tra, thời điểm, phiên bản Kubernetes, policy label và thông báo admission trong nơi lưu được cấp quyền nếu bài lab phục vụ đánh giá.

## 9. Biện pháp phòng vệ ở nhiều lớp

### 9.1 Admission: cấm từ lúc tạo workload

Pod Security Admission mức **Baseline** hoặc **Restricted** ngăn ba trường `host*` được đặt `true` trong Pod mới thuộc namespace có `enforce`, trừ ngoại lệ đã cấu hình. Mức Restricted còn ràng buộc non-root, capabilities, seccomp, privilege escalation và các kiểm soát khác. Đừng chỉ bật `warn` rồi nghĩ rằng workload đã bị chặn.

Thêm ValidatingAdmissionPolicy, Kyverno, Gatekeeper hoặc policy engine được tổ chức chọn nếu cần rule theo namespace, ServiceAccount, image, owner, node pool hay exception record. Các policy này phải được kiểm thử với Pod thật và với controller templates; không nên chỉ dựa vào một script grep trong repository.

### 9.2 Network, identity và quyền runtime

- Dùng network namespace mặc định, `Service` và NetworkPolicy/CNI phù hợp; đồng thời bảo vệ dịch vụ lắng nghe trên node bằng xác thực và firewall.
- Dùng `runAsNonRoot`, UID/GID tối thiểu, `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem` khi ứng dụng cho phép.
- Drop `ALL` capabilities rồi chỉ bổ sung từng capability thật sự cần, với phê duyệt riêng; không tự bổ sung `SYS_ADMIN`/`SYS_PTRACE`/`NET_ADMIN` để “chạy cho được”.
- Dùng seccomp `RuntimeDefault`, AppArmor/SELinux và runtime sandbox khi phù hợp.
- Không mount host filesystem hoặc container runtime socket vào application Pod; giảm quyền ServiceAccount và hạn chế secrets được mount.
- Kết hợp bảo mật image: ký/xác minh digest, quét lỗ hổng, SBOM và kiểm soát registry, vì runtime hardening không sửa được image độc hại.

### 9.3 Giám sát cấu hình và hành vi

- **Admission/audit events:** cảnh báo khi Pod bị từ chối vì host namespaces hoặc khi ngoại lệ được dùng.
- **Inventory liên tục:** theo dõi `hostNetwork`, `hostPID`, `hostIPC` trong manifest GitOps và trên cluster; xem ai thay đổi chúng.
- **Runtime signals:** theo dõi port bất thường trên node, access đến loopback service, process inspection không mong đợi, IPC object bất thường và log từ agent được cấp phép.
- **Drift detection:** so sánh cấu hình đang chạy với chuẩn bảo mật và manifest đã duyệt; không đợi sự cố mới kiểm tra.

Không mặc định rằng mọi host network Pod là kẻ tấn công. CNI/monitoring components có thể cần truy cập node; quan trọng là **ngoại lệ có chủ sở hữu, lý do, phạm vi và rào chắn bù đắp**.

## 10. Phân tích ngoại lệ: khi nào có thể cân nhắc?

| Nhu cầu | Cờ thường được đề xuất | Cách thẩm định trước khi duyệt |
| --- | --- | --- |
| CNI hoặc node-level network agent | `hostNetwork: true` | Có API/agent không cần host network không? Port và đường mạng nào bắt buộc? Node firewall và RBAC ra sao? |
| Giám sát process/node | `hostPID: true` | Có thể dùng metrics, eBPF hoặc API giám sát thay thế không? Có cần quyền ptrace không? |
| Ứng dụng legacy dùng System V IPC giữa process host và container | `hostIPC: true` | Đối tượng IPC nào, quyền file/UID/mode nào, có thiết kế dịch vụ hoặc shared memory cục bộ thay được không? |
| Ứng dụng cần nhiều shared memory | Thường bị đề xuất `hostIPC` không cần thiết | Thử `--shm-size` hoặc `emptyDir medium: Memory` trước |
| Debug sự cố khẩn cấp | Nhiều cờ host cùng lúc | Dùng runner/ephemeral debug đã được phê duyệt, thời hạn ngắn, quan sát và audit |

Một ngoại lệ chấp nhận được nên có **ticket**, chủ sở hữu, workload/namespace/ServiceAccount cụ thể, node pool cụ thể nếu cần, lý do kỹ thuật, rủi ro còn lại, compensating controls, thời gian hết hạn và kế hoạch thu hồi. Node selectors/taints hỗ trợ **phân bố workload**, nhưng tự chúng không phải cơ chế xác thực độc lập nếu người tạo Pod cũng có thể tự chọn labels/tolerations. Cần admission/RBAC kiểm soát nơi và cách ngoại lệ được sử dụng.

## 11. Tình huống sự cố: Pod host-network truy cập dịch vụ node

Giả sử một ứng dụng thường bất ngờ chạy với `hostNetwork: true` và từ đó phát sinh yêu cầu tới dịch vụ quản trị trên `127.0.0.1` của node:

1. **Xác nhận bằng chứng:** lưu Pod UID, namespace, node, digest image, `hostNetwork/hostPID/hostIPC`, ServiceAccount, events và logs liên quan; không sao chép secrets nguyên văn.
2. **Khoanh vùng quyền:** xem ai có quyền sửa workload/namespace, có ngoại lệ PSA/admission không và credential nào đã cấp cho Pod.
3. **Giảm tiếp xúc:** theo runbook, chặn traffic không cần thiết đến dịch vụ node, cập nhật node firewall hoặc isolation; cân nhắc cô lập workload bị ảnh hưởng.
4. **Đánh giá hành vi:** kiểm tra node/service access logs, dấu hiệu gọi API trái phép, port/service bất thường và tác động đến workload cùng node.
5. **Khắc phục cấu hình:** bỏ `hostNetwork` nếu không cần, chuyển sang Pod network + Service; giảm capability, mount và ServiceAccount permissions.
6. **Khôi phục theo nguồn đáng tin:** triển khai lại image đã xác minh, kiểm tra admission, hành vi và health; nếu có lộ credential thì thu hồi/xoay vòng.
7. **Phòng tái phát:** bổ sung gate trong GitOps/CI, audit và alert khi có trường `host*` không được phê duyệt, review các namespace ngoại lệ.

Với sự cố liên quan `hostPID` hoặc `hostIPC`, thay trọng tâm điều tra bằng metadata process, các thao tác process/ptrace (nếu có), quyền IPC và tương tác với đối tượng System V/POSIX tương ứng. Đừng mặc định tắt toàn bộ node hoặc chạy thao tác chẩn đoán nguy hiểm trước khi có quy trình xử lý sự cố phù hợp.

## 12. Những hiểu lầm phổ biến

| Nhận định | Giải thích đúng |
| --- | --- |
| “Container chạy non-root thì `hostNetwork` hoàn toàn an toàn.” | Non-root giảm quyền, nhưng tiến trình vẫn có thể truy cập dịch vụ node qua mạng nếu chúng cho phép. |
| “Có `hostPID` là kill được bất kỳ process host nào.” | Thấy PID khác với có quyền gửi signal hoặc ptrace; UID/capabilities/LSM vẫn có tác dụng. |
| “`hostIPC` đồng nghĩa luôn mount cùng `/dev/shm` với host.” | IPC namespace và mount namespace là hai cơ chế khác; kiểm tra runtime/mount thực tế. |
| “Bật `hostNetwork` nhưng chỉ dùng `Service` nên NetworkPolicy luôn áp dụng.” | Xử lý host network phụ thuộc CNI và chính sách host firewall; phải xác nhận cách triển khai thực tế. |
| “Đã bật PSA `warn=restricted` nên Pod nguy hiểm bị từ chối.” | `warn` chỉ cảnh báo; phải dùng `enforce` và kiểm tra các ngoại lệ. |
| “Chặn HostNetwork trong một Deployment đủ bảo vệ cluster.” | Có Pod từ DaemonSet, Job, CronJob, manifest khác; kiểm tra runtime và admission toàn namespace. |
| “Container trong Pod share PID mặc định như network.” | Network và IPC thường chia sẻ trong Pod; PID mặc định riêng, trừ `shareProcessNamespace` hoặc `hostPID` được bật. |
| “`--network host` vẫn cần `-p 8080:8080`.” | Docker host mode dùng trực tiếp port namespace của host; publish `-p` bị bỏ qua. |

## 13. Checklist triển khai và kiểm thử

- [ ] Mọi image đã được quét/xác minh và deploy bằng digest đã duyệt; quản lý runtime config độc lập với việc image được ký.
- [ ] Workload ứng dụng thường có `hostNetwork: false`, `hostPID: false`, `hostIPC: false`.
- [ ] Docker Compose/Docker CLI không dùng `network_mode: host`, `pid: host`, `ipc: host` nếu thiếu review.
- [ ] Pod Security Admission `enforce=baseline` hoặc `enforce=restricted` được gán trên namespace thích hợp; xác minh admission thật.
- [ ] Cấu hình exception có owner, thời hạn, ServiceAccount, phạm vi node/namespace và audit.
- [ ] Dịch vụ node/loopback có xác thực, firewall và giới hạn quyền; không dựa duy nhất vào bind `127.0.0.1`.
- [ ] NetworkPolicy/CNI đã được kiểm chứng đối với host-network Pod; không suy đoán coverage.
- [ ] Pod/container chạy non-root, drop capabilities không cần, seccomp phù hợp, chặn privilege escalation.
- [ ] Không kết hợp host PID với quyền ptrace/privileged hoặc mount nhạy cảm trừ khi ngoại lệ được duyệt.
- [ ] Thay host IPC bằng IPC namespace riêng, `--shm-size` hoặc `emptyDir` khi mục tiêu chỉ là dung lượng shared memory.
- [ ] Có câu lệnh audit Kubernetes/Docker, kiểm tra GitOps templates và alert khi cấu hình `host*` thay đổi.
- [ ] Lab kiểm thử có cả **trường hợp từ chối** và **trường hợp được chấp nhận**, phân biệt lỗi cấu hình với lỗi kết nối/RBAC.
- [ ] Runbook có bước thu thập evidence, cô lập, thu hồi credential và kiểm chứng sau sửa.

## 14. Câu hỏi tự kiểm tra

1. Vì sao `hostNetwork: true` có thể biến một dịch vụ chỉ bind `127.0.0.1` trên node thành mục tiêu của ứng dụng container?
2. Điều gì khác nhau giữa khả năng **nhìn thấy PID** và **có quyền gửi signal/ptrace** tới process host?
3. `hostIPC` chia sẻ những loại IPC nào? Vì sao không thể kết luận chắc chắn về `/dev/shm` chỉ từ `hostIPC: true`?
4. Tại sao `shareProcessNamespace: true` của Pod không giống `hostPID: true`?
5. Vì sao chỉ dựa vào Kubernetes `NetworkPolicy` có thể chưa đủ với host-network Pod?
6. Nếu một Pod bị từ chối do `hostPID` nhưng cluster cho phép `hostNetwork` ở namespace khác, bạn sẽ kiểm tra những nhãn chính sách/ngoại lệ nào?
7. Khi ứng dụng chỉ cần `/dev/shm` lớn hơn, nên thử giải pháp gì trước khi xét host IPC?
8. Một DaemonSet giám sát node thực sự cần host PID: tài liệu phê duyệt phải ghi những ràng buộc gì?
9. Những dấu hiệu nào xác nhận Pod Security Admission **enforce** đang thực thi, thay vì chỉ cảnh báo?
10. Khi phát hiện host namespace bất thường sau deploy, thứ tự kiểm tra nào giúp bảo toàn bằng chứng và giảm tác động?

## Tài liệu tham khảo chính thức

- [Docker — Host network driver](https://docs.docker.com/engine/network/drivers/host/): chia sẻ network namespace, giới hạn publish port, hỗ trợ Docker Desktop.
- [Docker — docker container run (PID, IPC, capabilities)](https://docs.docker.com/reference/cli/docker/container/run/): tùy chọn `--pid`, `--ipc` và kiểm soát quyền.
- [Docker — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): phạm vi expose port và lưu ý khi publish.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): Baseline/Restricted cấm host namespaces.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): nhãn `enforce`, `audit`, `warn` và ngoại lệ.
- [Kubernetes — DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/): `ClusterFirstWithHostNet` khi cần DNS cluster với host network.
- [Kubernetes — Linux kernel security constraints](https://kubernetes.io/docs/concepts/security/linux-kernel-security-constraints/): seccomp, AppArmor, SELinux, Linux capabilities.

**Ghi nhớ:** Bật host network, host PID hoặc host IPC nghĩa là **tháo bỏ một lớp cô lập quan trọng** giữa workload và node. Chúng không tự cấp toàn quyền root, nhưng làm bề mặt tấn công rộng hơn và trở nên đặc biệt nguy hiểm khi kết hợp các đặc quyền khác. Với workload ứng dụng thông thường, hãy giữ namespace riêng; dùng policy chặn mặc định, thử nghiệm bằng chứng kỹ thuật, kiểm soát ngoại lệ và giám sát liên tục từ admission đến runtime.
