# Kernel dùng chung và ranh giới của cơ chế cách ly

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Cách ly tiến trình  
> **Chủ đề:** Kernel dùng chung và ranh giới của cơ chế cách ly
>
> **Câu hỏi trọng tâm:** Nếu hai container không nhìn thấy tiến trình, file hoặc giao diện mạng của nhau, vì sao một lỗi trong kernel, runtime hay cấu hình host vẫn có thể ảnh hưởng tới cả hai?

## 1. Mục tiêu học tập

Container Linux thông thường sử dụng **chung kernel của hệ điều hành đang chạy container engine**. Kernel tạo ra cảm giác cô lập bằng namespaces, cgroups và các cơ chế kiểm soát truy cập. Nhưng chính kernel vẫn tiếp nhận system calls, quản lý tiến trình, bộ nhớ, filesystem, network stack và thiết bị cho nhiều container trên cùng node.

Bài này giúp người học chuyển từ quan điểm **“mỗi container giống một máy riêng”** sang cách nhìn chính xác hơn: **container là các tiến trình Linux được đặt trong những ranh giới cô lập có điều kiện**.

Sau khi học xong, người học có thể:

1. Phân biệt ranh giới của **container**, **node/host**, **kernel**, **máy ảo** và **cluster**.
2. Giải thích vì sao **image không mang kernel Linux riêng** và vì sao lỗ hổng kernel cần được xử lý ở cấp node.
3. Phân tích vai trò và giới hạn của **PID, mount, user, network, IPC, UTS, cgroup, time namespaces** cùng **cgroups**.
4. Phân biệt **che khuất tài nguyên**, **kiểm soát quyền truy cập**, **giới hạn tài nguyên** và **tách kernel**.
5. Nhận diện đường rủi ro từ một ứng dụng bị xâm nhập đến **host mounts, container runtime socket, đặc quyền kernel, lỗi kernel/runtime hoặc Kubernetes API**.
6. Lập chiến lược giảm thiểu bằng **non-root, user namespace, capabilities, seccomp, Linux Security Modules (LSM), quyền mount, rootless runtime, cập nhật host và chính sách Kubernetes**.
7. Thực hiện các bài lab quan sát an toàn để xác minh một số ranh giới cô lập, đọc bằng chứng trước khi kết luận.
8. Nêu rõ rủi ro còn lại và tình huống nên bổ sung **cô lập bằng máy ảo, sandbox runtime hoặc node chuyên dụng**.

Nội dung gắn với mục tiêu toàn học phần DEVSECOPS_CONTAINER_SECURITY: bảo mật xuyên suốt **build → image/registry/SBOM → triển khai → runtime → giám sát → ứng phó sự cố**. Bài này tập trung vào **ranh giới runtime và kernel**, nhưng vẫn liên hệ các kiểm soát ở những giai đoạn còn lại.

## 2. Sự khác nhau căn bản giữa tiến trình, container và máy ảo

### 2.1. Một container Linux thực chất là gì?

Một container Linux điển hình gồm:

- Một hoặc nhiều **tiến trình** được kernel lập lịch.
- Một góc nhìn tài nguyên riêng qua **Linux namespaces**.
- Các quy tắc phân bổ tài nguyên qua **cgroups**.
- Root filesystem hình thành từ **image layers**, writable layer và mounts.
- Cấu hình quyền: **UID/GID, capabilities, seccomp, AppArmor/SELinux, no-new-privileges**.
- Cấu hình mạng, danh tính workload, secrets và metadata do engine/orchestrator cung cấp.

Container engine và OCI runtime (ví dụ `containerd` và `runc` trong một số triển khai) chuẩn bị những yếu tố đó để khởi chạy process. **Process vẫn chạy trên kernel Linux của node** trong mô hình container truyền thống.

Một image gồm ứng dụng, thư viện, cấu hình và filesystem userspace. Dockerfile `FROM ubuntu:...`, `FROM alpine:...` hoặc `FROM scratch` **không tạo một kernel Linux mới**. Người học có thể chạy các userspace khác nhau nhưng vẫn nhận cùng phiên bản kernel từ `uname -r` nếu container cùng chạy trên một Linux kernel.

### 2.2. Máy ảo cô lập theo cách khác

Trong máy ảo truyền thống, hypervisor quản lý phần cứng ảo cho guest OS. Mỗi máy ảo thông thường có **guest kernel riêng**; lỗi trong guest kernel không mặc nhiên cho quyền truy cập kernel host/hypervisor. Ranh giới còn phụ thuộc hypervisor, virtual devices và cấu hình chia sẻ.

```mermaid
flowchart LR
    subgraph C["Container truyền thống trên một Linux node"]
        direction TB
        A1["Ứng dụng A + thư viện"]
        A2["Ứng dụng B + thư viện"]
        ISO["Namespaces / cgroups / quyền"]
        K["Kernel Linux dùng chung"]
        A1 --> ISO
        A2 --> ISO
        ISO --> K
    end
    subgraph V["Máy ảo trên một host"]
        direction TB
        B1["Ứng dụng VM 1"]
        B2["Ứng dụng VM 2"]
        GK1["Guest kernel 1"]
        GK2["Guest kernel 2"]
        HV["Hypervisor"]
        B1 --> GK1 --> HV
        B2 --> GK2 --> HV
    end
```

| Đặc điểm | Container Linux truyền thống | Máy ảo truyền thống |
|---|---|---|
| Kernel xử lý system calls của ứng dụng | Kernel Linux của node/host chạy container | Guest kernel của từng VM |
| Cơ chế chính | Namespace, cgroup, quyền kernel, runtime | Hypervisor, virtual hardware, guest kernel |
| Khởi động | Thường nhanh, ít overhead hơn | Thường có overhead của guest OS |
| Phạm vi chịu ảnh hưởng nếu kernel ứng dụng có lỗi | Có thể liên quan các workload trên cùng kernel host | Trước hết trong guest; cần lỗi/đường vượt hypervisor để ảnh hưởng host |
| Mức cô lập | Phụ thuộc cấu hình và kernel chung | Có ranh giới kernel guest riêng, vẫn cần cập nhật và kiểm soát |
| Điều kiện vẫn nguy hiểm | Host mount, privileged, socket, kernel/runtime bug | Hypervisor bug, guest agent, shared folder, device passthrough |

Không nên kết luận **“VM luôn an toàn”** hoặc **“container không an toàn”**. Mức bảo vệ thực tế phụ thuộc mô hình đe dọa, cấu hình, phiên bản, khả năng giám sát và tài sản cần bảo vệ.

### 2.3. Chú ý với Docker Desktop, WSL2 và Kubernetes

Trong Docker Desktop trên Windows/macOS, các Linux container thường chạy bên trong một **môi trường Linux/VM do Docker Desktop quản lý**. Vì vậy “kernel host” mà container chia sẻ trước hết là **kernel Linux trong môi trường đó**, không phải kernel Windows/macOS mà người dùng tương tác trực tiếp.

Với Kubernetes Linux worker node, các Pod sử dụng runtime truyền thống trên **cùng node** chia sẻ kernel Linux của node đó. Các Pod chạy trên **node khác** không mặc nhiên dùng cùng kernel. Một số runtime sandbox/VM-based tạo thêm lớp kernel/virtualization riêng; khi dùng chúng phải xác minh cấu trúc thực tế.

**Câu hỏi tự kiểm tra:** hai container có base image khác nhau và `uname -r` giống nhau có nghĩa gì? Nó hỗ trợ giả thuyết rằng chúng cùng sử dụng kernel của engine host; **không có nghĩa** image, filesystem, process hoặc network của chúng giống nhau.

## 3. Kernel là ranh giới chung ở đâu?

### 3.1. System call đi qua ranh giới userspace → kernel

Chương trình không tự quản lý tiến trình hay truy cập thiết bị vật lý. Khi cần mở file, tạo process, gửi packet, thay đổi quyền, chương trình gọi các giao diện kernel như `openat()`, `clone()`, `execve()`, `socket()`, `mount()` hoặc các nhóm `ioctl()`.

Ví dụ minh họa:

```mermaid
sequenceDiagram
    participant App as Tiến trình trong container
    participant Policy as Seccomp / quyền / LSM
    participant Kernel as Kernel Linux host
    participant Resource as Filesystem / network / process
    App->>Kernel: Gọi system call
    Kernel->>Policy: Kiểm tra quy tắc liên quan
    Policy-->>Kernel: Cho phép hoặc từ chối
    alt Được phép
        Kernel->>Resource: Thực hiện thao tác phù hợp namespace
        Resource-->>Kernel: Kết quả
        Kernel-->>App: Trả dữ liệu / mã thành công
    else Bị từ chối
        Kernel-->>App: Trả lỗi, ví dụ EPERM/EACCES
    end
```

Sơ đồ rút gọn: **thứ tự thực thi các kiểm tra không nhất thiết đúng như các bước tuần tự trong hình**, vì có nhiều hook và đường xử lý kernel. Ý chính là system call đi vào **kernel chung**, còn namespaces và chính sách quyết định khả năng tương tác.

### 3.2. Vì sao kernel dùng chung tạo rủi ro đặc biệt?

- **Tập trung lỗi:** một lỗi có thể khai thác trong kernel chung có khả năng ảnh hưởng nhiều workload trên cùng node nếu điều kiện khai thác thỏa mãn.
- **Tập trung tài nguyên:** CPU, RAM, kernel memory, thiết bị mạng/lưu trữ vẫn thuộc một host; cgroups giúp giới hạn nhưng không bảo đảm chặn mọi kiểu cạn tài nguyên.
- **Tập trung cấu hình:** nhiều tùy chọn kernel, module, chính sách LSM và phiên bản runtime được quản lý ở cấp node.
- **Tập trung đặc quyền:** các daemon và agent quản lý container/node thường có quyền cao; lộ socket hoặc cấu hình quá rộng có thể mở đường sang host.
- **Tập trung tác động:** nếu node thực sự bị chiếm quyền, secret, process, volumes và các Pod khác trên node có thể cần điều tra, dù namespace của từng Pod khác nhau.

Kernel chung **không đồng nghĩa mọi container đọc được dữ liệu của nhau**. Phần lớn hoạt động bình thường được phân tách bởi namespaces, permissions và các lớp bảo vệ. Rủi ro xuất hiện khi một hoặc nhiều điều kiện bảo vệ bị bỏ qua, cấu hình mở rộng đặc quyền, hoặc có lỗi trong lớp thực thi.

### 3.3. Container boundary khác host boundary

Trong tài liệu kiến trúc, cần nêu rõ *ranh giới nào*:

1. **Ranh giới tiến trình:** process nào thấy process khác?
2. **Ranh giới filesystem:** process có thể mount/đọc/ghi đường dẫn nào?
3. **Ranh giới mạng:** interface, route, port và kết nối nào truy cập được?
4. **Ranh giới quyền:** UID/GID, capabilities, LSM, seccomp hạn chế hành động nào?
5. **Ranh giới tài nguyên:** một workload có thể tiêu thụ bao nhiêu CPU/RAM/PID?
6. **Ranh giới node:** một lỗi kernel/daemon có thể ảnh hưởng gì trên cùng host?
7. **Ranh giới control plane:** token, RBAC, admission cho phép thao tác tới những tài nguyên Kubernetes nào?

Một thiết kế có thể mạnh ở ranh giới PID nhưng yếu ở **runtime socket**, hoặc mạnh về filesystem nhưng yếu ở **API credentials/egress**. Không nên sử dụng một từ “isolated” để che đi các khác biệt đó.

## 4. Namespaces: che khuất hoặc phân chia phạm vi tài nguyên

### 4.1. Namespace không tạo kernel riêng

Namespace là một cơ chế của Linux để các nhóm process có **góc nhìn khác nhau về một loại tài nguyên**. Khi một process trong namespace không thấy tên hoặc ID của tài nguyên thuộc namespace khác, điều đó không có nghĩa kernel không quản lý tài nguyên kia.

| Namespace | Tài nguyên/góc nhìn chủ yếu | Ví dụ điều nhìn thấy | Giới hạn bảo mật |
|---|---|---|---|
| **PID** | PID và cây tiến trình | Container có PID 1 riêng | Không tách kernel hoặc tự loại bỏ quyền ptrace/host access |
| **Mount** | Cây mount và filesystem mounts | `/` trong container khác `/` của host | Host bind mount vẫn mở dữ liệu host nếu được cấp |
| **Network** | Interface, route, network stack, ports | `lo` và interface riêng | Host networking, shared interfaces, CNI/firewall và egress vẫn quan trọng |
| **User** | Ánh xạ UID/GID và phạm vi capabilities | UID 0 trong namespace có thể ánh xạ sang user không đặc quyền của host | Không ngăn mọi lỗi kernel/ứng dụng; cần hiểu UID mapping |
| **IPC** | Nhiều đối tượng System V/POSIX IPC | Hàng đợi hoặc shared memory riêng | Cấu hình chia sẻ IPC mở thêm tương tác |
| **UTS** | Hostname/domain name của hệ thống | Hostname container khác host | Chỉ che namespace định danh, không cô lập process hoặc file |
| **Cgroup** | Góc nhìn cgroup hierarchy | Process thấy một nhánh cgroup phù hợp | Không tự tạo giới hạn tài nguyên; giới hạn do controller/config |
| **Time** | Offset của một số đồng hồ kernel | Có thể có offset `CLOCK_MONOTONIC`/`CLOCK_BOOTTIME` | Không tạo clock vật lý mới và không tự cô lập wall clock |

Không phải mọi runtime, kernel hoặc môi trường đều cấu hình toàn bộ namespace nói trên. Đặc biệt **time namespace** và một số cách dùng user/cgroup namespace phụ thuộc phiên bản/cấu hình nền tảng.

### 4.2. Ví dụ hai container dùng PID namespace riêng

Trên Linux engine thông thường:

```text
Host PID namespace H
  ├── PID 4210: container-A init
  │     └── bên trong A: PID 1
  └── PID 5078: container-B init
        └── bên trong B: PID 1
```

Host có thể nhìn thấy process thuộc các namespace con bằng PID trong H; container A theo mặc định không nhìn thấy process B trong PID namespace riêng của A. Cả hai process có thể đồng thời nhận số `1` ở **hai namespace khác nhau**.

Điểm quan trọng là **PID namespace cô lập cách định danh process**, còn quyền đọc `/proc` hoặc gửi signal vẫn chịu các kiểm tra khác như UID, capabilities và LSM. Nếu Pod được đặt `hostPID: true`, phạm vi nhìn thấy thay đổi nhưng **không tự cấp quyền root host**.

### 4.3. Mount namespace và thư mục root

Root filesystem của container thường đến từ image cùng writable layer hoặc volumes. Đường dẫn `/etc` trong container và `/etc` trên host có thể hoàn toàn khác nhau nhờ mount namespace.

Tuy nhiên:

- Docker `--mount type=bind,...` và Kubernetes `hostPath` có thể gắn đường dẫn host vào container.
- Mount với quyền **đọc/ghi** mở ra khả năng sửa dữ liệu host nếu process có quyền tương ứng.
- `readOnlyRootFilesystem` chỉ khiến root filesystem container không ghi được; **không tự làm mọi mounted volume trở thành read-only**.
- `/proc` và `/sys` là các filesystem ảo chứa giao diện kernel; điều chúng hiển thị và thao tác được còn phụ thuộc mount, namespace, user/permission và policy.

**Kết luận đúng:** mount namespace che một phần cây filesystem; không tự chặn những đường dẫn host mà operator chủ động cấp cho workload.

### 4.4. Network namespace không đồng nghĩa “không có mạng”

Container có network namespace riêng thường có interface/route/ports riêng. Docker bridge, CNI, NAT, route, firewall và các service khác vẫn có thể nối network namespace đó với host hoặc hệ thống bên ngoài.

- `EXPOSE` trong Dockerfile là metadata, **không tự publish port**.
- `docker run -p 127.0.0.1:8080:80` publish port theo loopback của host, thường dùng khi thử nghiệm cục bộ.
- `docker run -p 8080:80` thường mở bind rộng hơn và cần xét firewall, IPv4/IPv6, engine/network mode.
- Docker `--network host` hoặc Kubernetes `hostNetwork: true` mở ranh giới network namespace, nhưng không tự có quyền host filesystem.
- Không publish port cũng **không bảo đảm chặn egress** hay kết nối giữa container/Pod theo mạng nội bộ.

Vì thế, để bảo mật mạng container cần policy ingress/egress, service authentication, TLS và đo kết nối thực tế; PID/mount namespace không thay các kiểm soát đó.

### 4.5. Namespace có thể bị chia sẻ có chủ đích

Nhiều use case hợp lệ cho phép chia sẻ một số namespace:

| Tình huống | Thiết lập thường gặp | Ý nghĩa |
|---|---|---|
| Sidecar cần quan sát process ứng dụng | Kubernetes `shareProcessNamespace: true` | Container trong Pod chia sẻ PID namespace |
| Agent giám sát node | `hostPID` hoặc khả năng đọc host process phù hợp | Tăng khả năng quan sát host |
| Agent mạng | `hostNetwork` và capabilities có phạm vi | Dùng network namespace host |
| Công cụ build/CI | Một số mount/capabilities đặc biệt | Cần review tác động host |
| Một số daemon hệ thống | Chia sẻ IPC hoặc thiết bị | Mở thêm tương tác ngoài process riêng |

Sự tồn tại của ngoại lệ không có nghĩa mọi ứng dụng nên dùng ngoại lệ. Mỗi lần chia sẻ namespace cần **lý do nghiệp vụ, quyền tối thiểu, policy, giám sát và điểm kiểm chứng**.

## 5. Cgroups: phân phối và giới hạn tài nguyên trên kernel chung

### 5.1. Cgroups giải quyết vấn đề khác namespace

**Control groups (cgroups)** quản lý mức sử dụng tài nguyên của nhóm process. Ví dụ, bộ điều khiển cgroup v2 có thể kiểm soát:

- `cpu`: thời gian CPU và trọng số chia sẻ.
- `memory`: bộ nhớ và các giới hạn/cảnh báo liên quan.
- `pids`: số lượng tasks/process được tạo trong phạm vi nhóm.
- `io`: I/O với thiết bị lưu trữ theo hỗ trợ kernel.
- Các controller khác theo cấu hình và quyền ủy quyền của host.

Ví dụ Docker:

```bash
docker run --rm \
  --memory 128m \
  --cpus 0.5 \
  --pids-limit 64 \
  busybox:1.36 sh -c 'id; echo "resource limits configured"'
```

Lệnh trên yêu cầu các giới hạn từ Docker Engine. Cách thực thi phụ thuộc kernel, cgroup version, runtime và khả năng controller hoạt động; nên kiểm tra trạng thái thật khi học.

### 5.2. Những giới hạn của cgroups

- Cgroups **không tạo ranh giới bảo mật quyền truy cập** tương tự user namespace hoặc LSM.
- Memory limit không đảm bảo tránh hoàn toàn DoS cấp host; vẫn có thể có shared kernel resources, I/O hoặc contention.
- `--pids-limit` chặn một số tình huống tạo process quá nhiều nhưng không xác minh ứng dụng đáng tin cậy.
- Requests/limits trong Kubernetes còn cần kết hợp quota, scheduler, monitoring và chính sách vận hành.
- Một workload gây nhiều thao tác kernel có thể ảnh hưởng host qua các dạng contention mà một resource limit đơn lẻ không bao quát.

**Phân biệt:** “container chỉ dùng tối đa 128 MiB memory theo cấu hình” là mục tiêu giới hạn tài nguyên; điều đó **không chứng minh** container không thể đọc secret hoặc leo thang quyền.

## 6. Quyền Linux: giới hạn điều mà process được phép làm

### 6.1. UID/GID và quyền file

Một ứng dụng chạy UID 10001 thay cho UID 0 giúp giảm quyền mặc định đối với file và process. Nhưng “non-root” không có nghĩa:

- không thể đọc secret được cấp cho user 10001;
- không thể gọi API bằng token có quyền cao;
- không thể tạo outbound connection;
- không thể tận dụng host mount đang cho phép ghi;
- không thể bị ảnh hưởng bởi một lỗi kernel/runtime.

Quyền thực tế phụ thuộc **effective UID/GID**, quyền file, ACL, capabilities, user namespace và policy.

### 6.2. Capabilities: quyền root được chia thành nhiều nhóm

Linux capabilities cho phép tách một số quyền thường liên quan root thành các nhóm nhỏ hơn.

| Capability ví dụ | Khả năng liên quan | Rủi ro cần xét |
|---|---|---|
| `CAP_NET_ADMIN` | Quản trị nhiều thiết lập mạng trong phạm vi phù hợp | Có thể thay đổi mạng/interface/route được phép |
| `CAP_SYS_PTRACE` | Tăng phạm vi kiểm tra/trace process khi các điều kiện cho phép | Lộ nội dung hoặc can thiệp process |
| `CAP_SYS_ADMIN` | Nhóm quyền rất rộng trên Linux | Bề mặt kernel lớn, thường phải tránh cho ứng dụng nghiệp vụ |
| `CAP_SYS_MODULE` | Liên quan tải/gỡ kernel module trong điều kiện phù hợp | Quyền nhạy cảm cấp host nếu khả dụng |
| `CAP_DAC_OVERRIDE` | Có thể vượt một số kiểm tra DAC filesystem | Giảm hiệu lực của permission bits |

**Lưu ý:** tên capability không tự xác định hết tác động. Kernel còn xét user namespace, nơi capability có hiệu lực, các điều kiện system call, seccomp và LSM.

Các nguyên tắc phù hợp cho ứng dụng:

- Bắt đầu từ **`capabilities.drop: ["ALL"]`**; thêm riêng những quyền đã chứng minh cần thiết.
- Không dùng `--privileged` để xử lý lỗi permission.
- Thử nghiệm chức năng khi giảm capabilities; các ứng dụng hoặc agent đặc biệt có nhu cầu khác nhau.
- Kiểm chứng **effective capabilities** trong `/proc/self/status` chứ không chỉ đọc manifest.

### 6.3. `no_new_privs` và seccomp

**`no_new_privs`** là một cờ trên process: nó ngăn một số cách thu thêm quyền qua `execve`, ví dụ từ cơ chế setuid hoặc file capabilities. Trong Docker có thể dùng `--security-opt no-new-privileges:true`; trong Kubernetes có `allowPrivilegeEscalation: false` đối với Linux process khi điều kiện áp dụng.

Nó **không thu hồi** quyền mà process đã có và không chặn toàn bộ hậu quả của lỗi ứng dụng.

**Seccomp** là cơ chế lọc system calls trước khi chúng được xử lý theo policy, thường được thiết lập theo profile. Trong Kubernetes có thể khai báo:

```yaml
securityContext:
  seccompProfile:
    type: RuntimeDefault
```

`RuntimeDefault` dùng profile seccomp mặc định của container runtime; nội dung cụ thể có thể khác theo runtime/phiên bản. Seccomp giảm bề mặt syscall **không thay cho** cập nhật kernel hoặc sửa lỗi logic ứng dụng.

### 6.4. AppArmor, SELinux và các cơ chế LSM

Linux Security Modules cho phép áp các chính sách kiểm soát truy cập bắt buộc:

- **AppArmor:** có thể áp profile hạn chế cách process truy cập file và một số hành động.
- **SELinux:** kiểm soát tương tác theo nhãn và policy, đặc biệt hữu ích trong phân tách workload.
- **Các cơ chế bổ sung**, ví dụ Yama, có thể thay đổi điều kiện trace process.

Mức bảo vệ thực tế phụ thuộc distro/kernel, profile được nạp, nhãn và cơ chế runtime áp dụng. Một policy được ghi trong tài liệu nhưng không có hiệu lực trên host **không nên được tính như một lớp phòng thủ đang hoạt động**.

## 7. User namespace và rootless: giảm sức nặng của UID 0

### 7.1. Root trong container có thể khác root trên host

Một process có thể mang UID 0 **bên trong user namespace**, trong khi kernel ánh xạ UID đó sang một UID không đặc quyền trên host. Điều này làm giảm hậu quả của một số loại thao tác lên tài nguyên host.

Ví dụ logic:

```text
Container user namespace        UID trên host
UID 0 (root bên trong)   --->   UID 100000 (không đặc quyền)
UID 1                    --->   UID 100001
...
```

Đây là **ví dụ ánh xạ giả định**, không phải mọi container đều được cấu hình theo dãy số đó. Có thể quan sát ánh xạ của process bằng:

```bash
cat /proc/self/uid_map
cat /proc/self/gid_map
id
```

Nếu không bật user namespace phù hợp, UID 0 trong container truyền thống có thể tương ứng UID 0 trên host về danh tính số, dù vẫn bị hạn chế bởi namespace, capabilities, mounts và policy. Vì vậy cần **xác minh mapping thực tế** trước khi đánh giá quyền.

### 7.2. Phân biệt ba lớp thường bị gọi là “không dùng root”

| Giải pháp | Thay đổi chủ yếu | Điều chưa được giải quyết |
|---|---|---|
| `USER app` / `--user 10001` | UID/GID của ứng dụng trong container | Chưa chắc Docker daemon rootless; chưa bảo đảm user namespace có ánh xạ |
| User namespace / userns-remap | Ánh xạ danh tính user trong container sang danh tính khác trên host | Không sửa lỗ hổng ứng dụng, image hoặc API credential |
| Rootless container engine | Daemon và môi trường container chạy dưới user không đặc quyền theo chế độ rootless | Vẫn chung kernel Linux và chịu các giới hạn của runtime, kernel, user/network configuration |

Các cơ chế có thể kết hợp, tùy nền tảng. Không nên quảng bá một cờ là **cách ly hoàn toàn** khỏi host.

### 7.3. Khi user namespace không thể giải quyết mọi thứ

- Kernel Linux vẫn chung; một số lỗi có thể liên quan những syscall được phép từ user namespace.
- Dữ liệu được mount hoặc credential được giao cho ứng dụng vẫn có thể bị sử dụng theo quyền đã cấp.
- Network egress hoặc quyền gọi Kubernetes API/cloud IAM có thể đưa attacker ra khỏi phạm vi Pod mà không cần host UID 0.
- Một số workload cần thiết bị/kernel features khó sử dụng trong rootless; cần đánh giá tính tương thích và lớp bảo vệ bổ sung.

## 8. Các đường có thể vượt hoặc làm suy yếu ranh giới container

Một cuộc tấn công cần **khả năng ban đầu** (foothold) và **đường mở rộng quyền cụ thể**. Dưới đây là các tình huống dùng để thiết kế phòng thủ, không phải hướng dẫn khai thác.

### 8.1. Kịch bản A — RCE ứng dụng kết hợp mount nhạy cảm

**Giả định:** dịch vụ web trong container bị lỗi thực thi mã từ xa (RCE). Process có quyền đọc hoặc ghi một đường dẫn host đã được bind mount vào container.

Chuỗi điều kiện:

1. Endpoint lỗi thực sự truy cập được từ khu vực của attacker.
2. Lỗ hổng cho phép tác động bằng quyền của process ứng dụng.
3. Host mount tồn tại, process có quyền trên đường dẫn được mount.
4. Dữ liệu host có thể bị đọc hoặc sửa tùy quyền thực tế.

**Tác động:** ranh giới filesystem từ container sang host bị yếu do cấu hình mount. Đây có thể là **host impact qua quyền được cấp**, không tự chứng minh đã khai thác một lỗ hổng kernel.

**Phòng vệ:** loại bỏ mount không cần; dùng volume có phạm vi và quyền phù hợp; `readOnly` khi có thể; non-root, user namespace, admission hạn chế `hostPath`, audit path access, vá RCE.

### 8.2. Kịch bản B — Socket điều khiển runtime được đưa vào workload

**Giả định:** một container nghiệp vụ được mount Unix socket của Docker daemon hoặc container runtime API mà process có quyền gọi.

Điểm quan trọng: socket không đơn giản là “một file đọc được”. Nó có thể là **cổng điều khiển một dịch vụ đặc quyền**. Nếu API cho phép điều khiển container, mounts hay tài nguyên host, hậu quả có thể lớn hơn nhiều so với quyền shell ban đầu trong workload.

Cần kiểm tra:

- Socket/API nào được gắn và thực sự phục vụ thao tác gì?
- Process chạy UID/GID nào, có quyền kết nối socket không?
- Daemon/runtime phía sau socket chạy với quyền nào?
- Có authorization proxy, audit và giới hạn API hay không?
- Có phương án dùng API riêng với phạm vi nhỏ hoặc hoàn toàn không cần socket?

**Phòng vệ:** không mount runtime socket vào ứng dụng nghiệp vụ. Nếu một agent hệ thống bắt buộc cần API runtime, cần quyền hẹp, isolation, audit và quy trình exception được duyệt.

### 8.3. Kịch bản C — Cấu hình `privileged` và host namespaces

`--privileged` hoặc Kubernetes `securityContext.privileged: true` thường nới lỏng nhiều biện pháp kiểm soát quyền/thiết bị. Tương tự, chia sẻ `hostPID`, `hostIPC`, `hostNetwork` làm giảm một phần ranh giới cụ thể.

| Cấu hình | Ranh giới bị tác động | Không tự suy ra |
|---|---|---|
| `hostPID: true` | Góc nhìn PID và process host | Tự có quyền signal/đọc memory của mọi process |
| `hostNetwork: true` | Network namespace host | Có quyền sửa toàn bộ host filesystem |
| `hostIPC: true` | Namespace IPC host | Được phép đọc mọi secret trong cluster |
| `hostPath` | Truy cập đường dẫn host được mount | Có thể khai thác kernel |
| `privileged: true` | Nhiều hạn chế device/capability và policy bị nới lỏng | Tất cả đường tấn công đều thành công bất kể host/runtime |
| `CAP_SYS_ADMIN` | Năng lực kernel nhạy cảm trong phạm vi được cấp | Đương nhiên có quyền quản trị Kubernetes API |

**Không dùng các cờ đặc quyền để “cho chạy được trước”**. Hãy tìm syscall, mount, device hoặc capability cần thiết rồi thiết kế quyền nhỏ nhất phù hợp.

### 8.4. Kịch bản D — Lỗ hổng kernel hoặc OCI runtime

Một lỗi kernel hoặc runtime có thể khiến tiến trình trong container vượt được một số ranh giới bảo vệ **nếu** phiên bản, cấu hình, quyền, đường gọi system call và điều kiện khai thác phù hợp.

Phân tích cần có:

1. **Kernel của node** và bản vá thực tế, không chỉ version userspace trong image.
2. **Runtime/OCI runtime** và cách nó quản lý namespaces/mounts/process.
3. **Quyền của attacker:** UID, user namespace, capabilities, seccomp/LSM, mounts.
4. **Điều kiện CVE:** feature/syscall có bật? Package/kernel có được backport fix? Vulnerable path có reachable?
5. **Bằng chứng:** advisory nhà cung cấp, kernel logs, runtime events, crash/audit, integrity check và hành vi thực.

Một scanner image báo CVE của thư viện ứng dụng **không tự chứng minh** lỗi kernel có thể khai thác. Một chuỗi `uname -r` trông cũ cũng **không đủ** xác nhận thiếu bản vá vì distro có thể backport fix.

### 8.5. Kịch bản E — Cạn tài nguyên trên node

Workload bị khai thác hoặc bị lỗi có thể sinh nhiều process, giữ nhiều bộ nhớ hoặc thực hiện I/O bất thường. Cgroups giúp giới hạn một phần ảnh hưởng, nhưng **mức độ bảo vệ khác nhau** theo controller và tài nguyên liên quan.

**Điểm cần làm:** đặt resource requests/limits phù hợp, `pids-limit` hoặc pids cgroup khi có hỗ trợ, quota cho namespace, giám sát pressure và chiến lược phân bố workload. Những việc này bảo vệ availability nhưng không thay việc sửa lỗi ứng dụng.

### 8.6. Kịch bản F — Pivot qua Kubernetes API mà không thoát host

Nếu Pod chứa ServiceAccount token hoặc cloud credential có quyền quá rộng, attacker có thể dùng danh tính đó để gọi API, đọc tài nguyên hoặc tạo workload khác **mà không cần khai thác kernel**.

Điều kiện phải xác minh: token có được mount và đọc được? RBAC cho phép verbs/resources nào? NetworkPolicy/egress có cho phép kết nối API? Admission có chặn privileged workload được tạo từ API không?

**Phòng vệ:** ServiceAccount/RBAC/IAM tối thiểu, `automountServiceAccountToken: false` khi không cần, giới hạn egress, admission enforce, audit API và rotate credentials nếu bị lộ.

## 9. Mô hình đe dọa trên cùng một kernel node

### 9.1. Ví dụ giả định: ba Pod trên một node

Một node Linux chứa:

- `web`: ứng dụng public nhận request từ người dùng.
- `worker`: xử lý dữ liệu nội bộ, có quyền đọc queue.
- `agent`: giám sát host, có một số quyền kernel đặc biệt theo thiết kế.

```mermaid
flowchart TD
    INTERNET["Internet / input không tin cậy"] --> WEB["Pod web: process non-root"]
    WORKER["Pod worker: đọc queue"] --> K["Kernel Linux của node"]
    WEB --> K
    AGENT["Pod agent: quyền host được duyệt"] --> K
    K --> HOST["Filesystem / thiết bị / network của node"]
    WEB -. "Có thể pivot nếu RBAC hoặc credential quá quyền" .-> API["Kubernetes API"]
    K -. "Một số lỗi kernel/runtime có thể gây tác động vượt workload" .-> WORKER
    K -. "Một số lỗi kernel/runtime có thể gây tác động vượt workload" .-> AGENT
```

**Phân biệt hệ quả:**

- `web` bị RCE: chưa chứng minh có quyền trên `worker` hay `agent`.
- `web` có secret queue: có thể truy cập queue theo danh tính; đây là vấn đề credential/network.
- `web` được mount runtime socket đặc quyền: có thể có đường host access qua daemon.
- Node kernel thực sự bị chiếm quyền: cần xem toàn bộ workload và credential trên node, không chỉ Pod `web`.
- `agent` được cấp quyền host cao: cần kiểm soát chặt vì lỗi ở agent có thể có **blast radius** lớn.

### 9.2. Bảng theo dõi ranh giới

| Đường tấn công | Điều kiện cần | Tài sản bị ảnh hưởng | Bằng chứng | Kiểm soát |
|---|---|---|---|---|
| Public input → RCE | Endpoint reachable và vulnerable code path | Process và dữ liệu ứng dụng | App logs, code/dependency, image digest | Vá code, SCA, AuthN/AuthZ, giảm exposure |
| RCE → host filesystem | Mount host tồn tại và process có quyền | File/credential trên host | Pod volumes, mounts, UID/GID | Không dùng hostPath, read-only, user mapping |
| RCE → runtime control | Socket/API được cấp quyền gọi | Node/container workload khác | Runtime socket mounts, daemon config/audit | Gỡ socket, quyền API tối thiểu |
| RCE → lỗi kernel | Kernel/runtime vulnerable và khai thác được trong bối cảnh thật | Host/node và có thể Pod khác | Host patch level, advisory, kernel/runtime telemetry | Vá node, hạn chế syscall/capability, isolation bổ sung |
| RCE → Kubernetes API | Token + RBAC + đường mạng | Cluster resources trong scope permission | ServiceAccount, RoleBinding, API audit | RBAC, token policy, admission, egress |
| Process storm → node pressure | Workload tạo được nhiều task/resource consumption | Availability và workload lân cận | Metrics, cgroup events, logs | PIDs/memory/CPU limits, quota, alert |

Bảng này là **mẫu phân tích**, không mô tả rằng mọi điều kiện đều đang tồn tại trên một cluster cụ thể.

### 9.3. Mức độ tin cậy của một kết luận

Khi viết threat model, dùng ba cấp:

- **Quan sát:** “Pod manifest chứa `hostPID: true`.”
- **Suy luận có điều kiện:** “Workload có thể nhìn thấy thêm process host nếu kernel/procfs/permissions cho phép.”
- **Kết luận được kiểm chứng:** “Đã quan sát được process X trong namespace host; UID và policy Y cho phép/không cho phép hành động Z.”

Hãy tránh viết “container đã escape” chỉ vì thấy PID host, chạy UID 0 trong namespace hoặc quét ra CVE.

## 10. Kernel CVE, image CVE và phạm vi vá lỗi

### 10.1. Lỗ hổng nằm ở lớp nào?

| Lớp | Thành phần ví dụ | Công cụ/bằng chứng phù hợp | Cách xử lý điển hình |
|---|---|---|---|
| Ứng dụng | Source, framework, API logic | Code review, SAST/DAST, app tests, logs | Sửa code, kiểm thử và phát hành lại |
| Image userspace | OS packages, runtime libraries | Image scanner, SBOM, package inventory | Rebuild image, nâng package/base image |
| Build/registry | Runner, build secrets, image tags | CI audit, provenance, registry audit | Phân quyền, ký/xác minh, bảo vệ artifact |
| Container runtime | Docker/containerd/CRI-O/runc | Runtime version/config, vendor advisory | Vá runtime, cập nhật node/daemon |
| **Kernel host** | Linux kernel, drivers, kernel modules | Host inventory, kernel package/advisory, config | Vá/reboot hoặc thay node, cấu hình giảm thiểu |
| Kubernetes control plane | API server, RBAC, admission | Cluster version, RBAC review, audit | Vá cluster, sửa policy và quyền |
| Cloud host/hypervisor | Hypervisor, device passthrough | Provider advisory, host security review | Cập nhật nền tảng, điều chỉnh isolation |

**Bài học quan trọng:** quét image mà không quét/cập nhật **host kernel và container runtime** sẽ bỏ sót một phần bề mặt rủi ro. Ngược lại, vá host kernel không thay việc sửa các thư viện lỗi trong image.

### 10.2. Vì sao không thể dùng `uname -r` để chấm CVE một cách máy móc?

Một bản phân phối Linux có thể **backport** bản sửa lỗ hổng vào kernel package duy trì version chính cũ. Vì vậy:

1. Ghi lại `uname -r`, distro/kernel package và kernel build thực tế.
2. Xem advisory của **nhà cung cấp hệ điều hành** và trạng thái patch.
3. Đối chiếu điều kiện feature, cấu hình, privilege, namespace của CVE.
4. Xác định node nào chạy version/config đó.
5. Kiểm tra rollout/reboot đã thực sự đưa kernel được vá vào sử dụng hay chưa.

“Image đã cập nhật” không chứng minh “node đang chạy kernel đã vá”. Việc cập nhật Linux package trong Dockerfile không làm đổi kernel host đang chạy container.

### 10.3. Vì sao cập nhật kernel cần thiết nhưng chưa đủ?

Ngoài vá host, cần:

- Giảm quyền kernel exposure của workload (capabilities, seccomp, LSM).
- Không dùng mount/socket đặc quyền không cần thiết.
- Thiết lập cơ chế kiểm soát workload trước khi được admit.
- Quan sát hành vi bất thường và chuẩn bị ứng phó node.
- Xem xét sandbox/VM isolation cho workload không tin cậy hoặc đa thuê có yêu cầu cao.

Không thể hứa rằng **drop capabilities + seccomp** chặn toàn bộ lỗi kernel; chúng có thể làm giảm số đường gọi kernel hoặc điều kiện khai thác, nhưng hiệu quả phụ thuộc lỗ hổng cụ thể.

## 11. Cấu hình Docker theo hướng ít đặc quyền

### 11.1. Ví dụ an toàn cho một tiến trình đơn giản

Mẫu sau chỉ dùng image BusyBox để quan sát các lớp phòng thủ. Chạy trên **Linux host lab hoặc Docker Desktop** có engine đang hoạt động:

```bash
docker run --rm \
  --name kernel-boundary-demo \
  --network none \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.5 \
  busybox:1.36 \
  sh -c 'id; uname -r; grep -E "^(CapEff|NoNewPrivs|Seccomp):" /proc/self/status; touch /tmp/probe'
```

**Ý nghĩa từng thành phần:**

| Thiết lập | Bảo vệ điều gì? | Không bảo vệ điều gì? |
|---|---|---|
| `--network none` | Không gắn network interface ngoài loopback vào container trong lab | Không ngăn lỗi kernel hoặc dữ liệu nằm trong filesystem/mount |
| `--user 10001:10001` | Giảm quyền process mặc định theo UID/GID | Không xóa secret mà UID được phép đọc |
| `--cap-drop ALL` | Thu hồi các capability được cấp trong tập quyền container | Không thay thế UID/file permissions hay user namespace |
| `no-new-privileges` | Hạn chế một số cách thu thêm đặc quyền qua execution | Không thu hồi quyền hiện tại và không vá kernel |
| `--read-only` | Không cho ghi root filesystem | `/tmp` được mount writable vẫn ghi được |
| `--tmpfs` | Cấp vùng ghi tạm có giới hạn cho ứng dụng | Không tạo lưu trữ bền vững; dữ liệu tồn tại theo vòng đời container |
| `--pids-limit`, `--memory`, `--cpus` | Giảm rủi ro chiếm dụng một số tài nguyên | Không bảo đảm chống mọi dạng DoS hoặc kernel bug |

Nếu lỗi do policy host hay thiếu hỗ trợ controller, hãy **ghi lại lỗi và kiểm tra nền tảng**, đừng cấp `--privileged` chỉ để bỏ qua giới hạn.

### 11.2. Các dấu hiệu cấu hình cần review

| Cấu hình | Mức ưu tiên review | Hướng xử lý |
|---|---|---|
| `--privileged` | Rất cao | Xác định nhu cầu thật; loại bỏ hoặc cô lập đặc biệt |
| `--pid=host`, `--network host`, `--ipc=host` | Cao | Kiểm tra lý do chia sẻ namespace và quyền còn lại |
| Bind mount `/var/run/docker.sock` | Rất cao | Không mount vào ứng dụng nghiệp vụ |
| Bind mount rộng như `/`, `/etc`, `/var` | Rất cao | Thu hẹp path, chỉ đọc nếu phù hợp |
| `--cap-add SYS_ADMIN` hoặc capability rộng | Cao | Xác minh nhu cầu, cấp tối thiểu |
| Chạy root mặc định | Tùy tài sản, nhưng cần xử lý | Dùng USER non-root, user namespace nếu thích hợp |
| Không có giới hạn tài nguyên | Cần đánh giá | Cấu hình limits, theo dõi saturation |
| Dùng image tag biến động | Cần kiểm soát supply chain | Pin digest khi policy yêu cầu, xác minh artifact, rebuild khi vá |
| Chạy image từ nguồn không rõ | Cao | Registry tin cậy, scan, SBOM, provenance |

Các cảnh báo là tiêu chí review, **không có nghĩa mọi cấu hình được liệt kê đều là một cuộc tấn công thành công**.

## 12. Kubernetes: ranh giới runtime ở mức Pod và node

### 12.1. Từ Pod tới kernel của worker node

Pod Kubernetes chứa một hoặc nhiều container. Với runtime Linux thông thường trên một node:

- Các container trong cùng Pod thường **chia sẻ network namespace**.
- PID namespace giữa container trong Pod **không nhất thiết chia sẻ** trừ khi bật `shareProcessNamespace`.
- Worker node vẫn dùng **một kernel chung** cho nhiều Pod.
- Kubelet/container runtime quản lý việc khởi chạy process, các ranh giới và chính sách theo cấu hình.
- Container trong Pod có thể có quyền khác nhau; cần review **từng container và init container** nếu có.

```mermaid
flowchart TD
    CP["Kubernetes control plane: API / admission / RBAC"] --> NODE["Linux worker node"]
    subgraph N["Một node: kernel Linux chung"]
        P1["Pod A: app + sidecar"]
        P2["Pod B: worker"]
        P3["Pod C: agent có quyền được cấp"]
        R["Kubelet / container runtime"]
        K["Kernel Linux + namespaces / cgroups / LSM"]
        P1 --> K
        P2 --> K
        P3 --> K
        R --> K
    end
    NODE --> N
```

### 12.2. Mẫu Pod hạn chế quyền

Ví dụ dưới đây mang tính minh họa để đọc Pod spec trong cluster **lab**. Image chưa pin digest và không đại diện production release hoàn chỉnh:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: kernel-boundary-lab
  namespace: lab
  labels:
    app: kernel-boundary-lab
spec:
  hostPID: false
  hostIPC: false
  hostNetwork: false
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: busybox:1.36
      command: ["sh", "-c", "id; uname -r; sleep 3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

**Ý nghĩa:**

- Ba trường `hostPID`, `hostIPC`, `hostNetwork` đặt `false` để không yêu cầu chia sẻ các namespace host này.
- `automountServiceAccountToken: false` tránh tự động đưa token Kubernetes API vào Pod không cần gọi API.
- `runAsNonRoot` và `runAsUser` xác định danh tính ứng dụng.
- `RuntimeDefault` áp dụng profile seccomp mặc định của runtime.
- `allowPrivilegeEscalation: false` và `drop: ["ALL"]` giảm một số đường tăng quyền.
- `readOnlyRootFilesystem: true` hạn chế sửa root filesystem; ứng dụng có yêu cầu ghi cần thiết kế volume/tmpfs phù hợp.
- `requests`/`limits` hỗ trợ quản lý tài nguyên; không thay thế NetworkPolicy hay RBAC.

Manifest này **không bảo đảm** image không có CVE, node kernel đã vá, cluster có NetworkPolicy, mọi Secret được bảo vệ hoặc không có lỗi runtime. Kiểm tra cả policy admission, phiên bản node, CNI và trạng thái thực tế.

### 12.3. Pod Security Standards và admission

Kubernetes **Pod Security Standards (PSS)** xác định các mức tham chiếu như `Privileged`, `Baseline` và `Restricted`. **Pod Security Admission** là một cơ chế thực thi các mức này theo namespace; còn có thể có admission controllers/policy engines khác.

Trong bài này, cần đặc biệt nhận diện những cấu hình ảnh hưởng ranh giới kernel:

- `privileged` và capabilities được cấp.
- `hostPID`, `hostIPC`, `hostNetwork`.
- `hostPath` hoặc volume nhạy cảm.
- `seccompProfile`, `allowPrivilegeEscalation`, `runAsNonRoot`.
- Các cấu hình đặc thù như thiết bị, sysctl và user namespace khi nền tảng hỗ trợ.

**Phân biệt quan trọng:** “cluster có policy YAML” không tương đương “policy đã được **enforce**”. Phải xác minh namespace labels, phiên bản policy, admission, ngoại lệ và Pod được chấp nhận hoặc từ chối khi thử trong phạm vi lab.

### 12.4. NetworkPolicy, ServiceAccount và node isolation

Dù Pod không chia sẻ host PID, attacker vẫn có thể:

- Gọi dịch vụ nội bộ theo network policy hiện có.
- Đọc những file/Secret được mount.
- Sử dụng token ServiceAccount hoặc cloud workload identity có quyền.
- Đưa dữ liệu ra ngoài nếu egress được cho phép.

Vì vậy:

1. **NetworkPolicy** cần được CNI hỗ trợ thực thi, kiểm thử ingress và egress.
2. **ServiceAccount/RBAC** phải cấp quyền API tối thiểu và dùng token có phạm vi thích hợp.
3. **Admission policy** ngăn các cấu hình Pod quá đặc quyền.
4. **Node isolation** cân nhắc tách node pool cho workload nhạy cảm hoặc khác mức tin cậy.
5. **Kernel/runtime patch management** là nhiệm vụ của node lifecycle, không chỉ của ứng dụng.

## 13. Khi nào nên chọn sandbox runtime hoặc VM isolation?

### 13.1. Những tình huống có yêu cầu cô lập mạnh

Container truyền thống có thể phù hợp rất nhiều dịch vụ nội bộ đã biết nguồn gốc. Tuy nhiên, khi chạy:

- Mã không tin cậy do người dùng tải lên hoặc sinh động.
- Chương trình của nhiều khách hàng **khác mức độ tin cậy** trên cùng hạ tầng.
- Công việc build/CI tùy biến được phép chạy script của bên thứ ba.
- Tác vụ cần thao tác hệ thống đặc biệt nhưng phải giới hạn blast radius.
- Workload xử lý tài sản nhạy cảm có yêu cầu cô lập độc lập với kernel node.

...ta nên đánh giá tăng cường lớp cô lập ngoài namespaces/cgroups.

### 13.2. Một số lựa chọn

| Cơ chế | Cách tăng cô lập | Đánh đổi chính |
|---|---|---|
| **Node pool riêng** | Giảm số workload khác mức tin cậy dùng chung node/kernel | Tăng chi phí và nhu cầu quản lý node |
| **VM truyền thống** | Guest kernel riêng, ranh giới hypervisor | Overhead, lifecycle quản trị guest OS |
| **MicroVM / VM-based container runtime** | Container chạy trong guest VM/kernel thay vì gọi trực tiếp kernel node theo mô hình thông thường | Overhead, tương thích device/network/storage, observability |
| **Sandbox runtime kiểu syscall mediation** | Thêm lớp thực thi/lọc hoặc xử lý một phần giao diện syscall trong userspace sandbox | Compatibility, performance, giới hạn của sandbox implementation |
| **Rootless + user namespace** | Giảm đặc quyền của daemon/process đối với host | Không tạo kernel riêng và có khác biệt tính năng |
| **Kubernetes RuntimeClass** | Cho phép chọn runtime handler khi cluster đã được cấu hình | Phụ thuộc runtime implementation và hỗ trợ của node |

Ví dụ công nghệ có thể gặp trong tài liệu: **Kata Containers** dùng mô hình VM-based container; **gVisor** sử dụng mô hình sandbox chặn/triển khai một phần giao diện syscall trong userspace. Cần đọc tài liệu bảo mật/khả năng tương thích của phiên bản đang dùng; không coi tên một công nghệ là bằng chứng “không thể escape”.

### 13.3. Quyết định theo mô hình đe dọa

Tự hỏi:

1. Attacker có được phép thực thi **mã tùy ý** hay chỉ gửi dữ liệu đến ứng dụng?
2. Tác động nếu node kernel/daemon bị ảnh hưởng là gì?
3. Các workload cùng node có cùng mức tin cậy, cùng chủ sở hữu hay không?
4. Có thể giảm rủi ro đủ bằng non-root, capabilities, seccomp, LSM, cập nhật và policy?
5. Giới hạn performance/latency, vận hành và chi phí cho lớp cô lập bổ sung là gì?
6. Những bài kiểm chứng nào chứng minh cấu hình sandbox/runtime thật sự được áp dụng?

Mục đích là chọn **ranh giới cô lập phù hợp với độ tin cậy của workload và giá trị tài sản**, thay vì cố dùng một cấu hình cho mọi tình huống.

## 14. Bài lab 1 — Xác minh kernel dùng chung

### 14.1. Chuẩn bị

Yêu cầu máy Linux có Docker Engine, hoặc Docker Desktop/WSL2 hỗ trợ Linux containers. Chỉ làm trong máy/VM/cluster lab. Không dùng `--privileged`, host socket hoặc secrets thật.

Kiểm tra CLI:

```bash
docker version
docker info
```

Nếu báo lỗi kết nối daemon, kiểm tra trạng thái engine và Docker context theo quyền hiện có; **không tự ý đặt socket world-writable** để “sửa lỗi”.

### 14.2. Quan sát từ hai container

```bash
docker run --rm --name kernel-lab-a \
  busybox:1.36 sh -c 'echo "A kernel:"; uname -r; echo "A pidns:"; readlink /proc/self/ns/pid'

docker run --rm --name kernel-lab-b \
  busybox:1.36 sh -c 'echo "B kernel:"; uname -r; echo "B pidns:"; readlink /proc/self/ns/pid'
```

**Dự kiến:** hai container khởi chạy trên cùng engine host thường có `uname -r` giống nhau. Mỗi container vẫn có PID namespace riêng theo mặc định, nên handle `pid:[...]` thường khác nhau. Các giá trị handle không cố định.

**Hạn chế phép thử:** nếu công cụ thực thi theo thiết kế trên các engine/node khác nhau, việc so sánh không chứng minh chúng chia sẻ một kernel. Docker Desktop báo kernel của Linux VM nơi daemon chạy, không phải kernel Windows/macOS.

### 14.3. So sánh với host Linux của engine

Nếu có terminal trên đúng **Linux host của Docker daemon**:

```bash
uname -r
```

Giá trị thường khớp đầu ra từ các container truyền thống trên host đó. Nếu host bạn đang dùng là Windows PowerShell hoặc một distro WSL2 khác, so sánh trực tiếp không nhất thiết hợp lệ.

**Câu hỏi thảo luận:**

1. Vì sao thay image Ubuntu/Alpine/BusyBox không tự nâng version kernel?
2. Nếu kernel host có lỗi cần vá, có đủ chỉ rebuild image hay không?
3. Kết quả `uname -r` giống nhau có chứng minh file/process/network được chia sẻ không? Vì sao?

## 15. Bài lab 2 — Quan sát các lớp bảo vệ mà không cấp đặc quyền

Bài này dùng Docker để xem **quyền thực tế của process và runtime configuration**. Không chạy exploit hoặc thử đọc dữ liệu host.

### 15.1. Tạo container có cấu hình giới hạn

```bash
docker run -d --rm \
  --name kernel-hardening-lab \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --network none \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 sleep 300
```

### 15.2. Quan sát từ bên trong

```bash
docker exec kernel-hardening-lab \
  sh -c 'id; uname -r; grep -E "^(CapEff|NoNewPrivs|Seccomp):" /proc/self/status'

docker exec kernel-hardening-lab \
  sh -c 'readlink /proc/self/ns/pid; readlink /proc/self/ns/net; cat /proc/self/uid_map'
```

Dữ liệu cần ghi:

| Thông tin | Gợi ý đọc |
|---|---|
| `id` | Process thực sự chạy UID/GID nào? |
| `CapEff` | Capability hiệu lực có bị drop không? |
| `NoNewPrivs` | Cờ ngăn một số cơ chế tăng quyền có bật không? |
| `Seccomp` | Process có ở chế độ lọc seccomp không, nếu runtime hỗ trợ? |
| `pid:[...]`, `net:[...]` | Định danh namespace đang quan sát |
| `uid_map` | Có user namespace mapping hay identity map nào đang dùng? |
| `uname -r` | Kernel của môi trường Linux đang xử lý system calls |

Đừng đọc một trường riêng lẻ rồi kết luận “không thể thoát container”; cần xét tất cả các ranh giới và điều kiện cụ thể.

### 15.3. Quan sát từ Docker Engine

```bash
docker inspect kernel-hardening-lab --format \
  'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}'

docker inspect kernel-hardening-lab --format \
  'PidMode={{.HostConfig.PidMode}} NetworkMode={{.HostConfig.NetworkMode}}'

docker inspect kernel-hardening-lab --format '{{json .Mounts}}'
```

**Giải thích:** `docker inspect` thể hiện cấu hình container theo engine. `/proc/self/status` cho biết một số trạng thái của process tại thời điểm đọc. Kết hợp hai nguồn giúp phát hiện sai khác giữa cấu hình kỳ vọng và trạng thái thực.

### 15.4. Dọn dẹp

```bash
docker stop kernel-hardening-lab
```

Nếu container đã tự dừng sau 300 giây, lệnh dọn dẹp có thể báo không còn container; không cần tạo lại chỉ để xóa.

## 16. Bài lab 3 — Kiểm chứng filesystem read-only và tmpfs

### 16.1. So sánh root filesystem và vùng ghi tạm

Lệnh sau **chỉ ghi file tạm trong container**:

```bash
docker run --rm \
  --user 10001:10001 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --read-only \
  --tmpfs /tmp:rw,nosuid,nodev,size=16m \
  --network none \
  busybox:1.36 \
  sh -c 'touch /tmp/works; echo "tmpfs write: OK"; if touch /root/will-fail 2>/dev/null; then echo "unexpected root write"; else echo "root write: denied"; fi'
```

**Dự kiến:** `/tmp` là vùng ghi tạm và có thể ghi, trong khi thao tác ghi dưới root filesystem/đường dẫn không được phép thất bại. Trong ví dụ, `/root` còn chịu permission vì process chạy UID 10001; để tách hai nguyên nhân, cần đối chiếu thêm cấu hình `--read-only` và các mount thực tế.

**Không suy ra:** một container có root filesystem read-only thì mọi mounts đã được cấp cũng read-only. Trong ứng dụng thật, secret volume, PVC, hostPath và tmpfs phải được đánh giá riêng.

### 16.2. Câu hỏi mở rộng

- Nếu ứng dụng cần ghi log, cache hoặc upload tạm, nên phân chia vùng ghi thế nào?
- Khi xóa một secret trong Dockerfile bằng lệnh ở layer sau, secret có chắc biến mất khỏi image layer trước không?
- Vì sao không nên dùng `chmod 777` hoặc `--privileged` để giải quyết mọi lỗi ghi file?

Gợi ý: thiết kế path ghi rõ ràng, secret không được đưa vào image layer; quyền file được cấp theo UID/GID và mount policy.

## 17. Bài lab 4 — Đánh giá Pod security và kernel node trong cluster lab

### 17.1. Điều kiện và phạm vi

Yêu cầu Kubernetes cluster lab có namespace `lab` và quyền thao tác đúng phạm vi. Dùng manifest `kernel-boundary-lab` ở mục 12.2, lưu vào một file YAML của **môi trường lab do người học quản lý**. Không thay đổi resource production.

```bash
kubectl apply -f kernel-boundary-lab.yaml
kubectl get pod kernel-boundary-lab -n lab -o wide
kubectl describe pod kernel-boundary-lab -n lab
```

Nếu Pod không được admit vì policy, ghi lại thông báo và nguyên nhân. **Không tắt admission hoặc cấp privileged** chỉ để hoàn thành bài.

### 17.2. Kiểm tra trên Pod

```bash
kubectl get pod kernel-boundary-lab -n lab -o yaml

kubectl exec -n lab kernel-boundary-lab -c demo -- \
  sh -c 'id; uname -r; grep -E "^(CapEff|NoNewPrivs|Seccomp):" /proc/self/status'
```

Ở cluster được phép đọc thông tin node, có thể đối chiếu node kernel:

```bash
kubectl get pod kernel-boundary-lab -n lab \
  -o jsonpath='{.spec.nodeName}'

kubectl get nodes -o wide
```

Cột kernel version có thể cần lấy từ `.status.nodeInfo.kernelVersion` của node cụ thể và phụ thuộc quyền RBAC; không mặc định mọi user được quyền xem thông tin node.

### 17.3. Kết quả mong đợi và rủi ro còn lại

Hãy viết 3 nhóm ghi chép:

1. **Cấu hình dự kiến:** không hostPID/hostIPC/hostNetwork, không ServiceAccount token tự động mount, user 10001, drop capabilities, seccomp RuntimeDefault.
2. **Cấu hình/trạng thái quan sát:** YAML đã admit, namespace, UID/GID, `CapEff`, `NoNewPrivs`, `Seccomp`, kernel node.
3. **Rủi ro còn lại:** lỗi app, image CVE, kernel/runtime CVE, network egress, registry provenance, secrets, RBAC, tính hiệu lực policy.

Dọn dẹp:

```bash
kubectl delete pod kernel-boundary-lab -n lab
```

**Mục đích:** kiểm chứng một số lớp phòng thủ mà không sử dụng quyền host rộng. Chúng ta không cần cố tạo một “container escape” trong lab để hiểu ranh giới.

## 18. Kiểm tra cấu hình và điều tra sự cố

### 18.1. Các nguồn bằng chứng quan trọng

| Lớp | Bằng chứng / lệnh tiêu biểu | Câu hỏi được trả lời |
|---|---|---|
| Process | `id`, `ps`, `/proc/self/status` | Process chạy bằng quyền nào? |
| Namespace | `/proc/self/ns/*`, `docker inspect`, Pod YAML | Namespace nào chia sẻ hoặc tách biệt? |
| User mapping | `/proc/self/uid_map`, engine/rootless config | UID 0 trong container ánh xạ ra sao? |
| Mount | `docker inspect .Mounts`, `volumeMounts`/`hostPath` | Tài nguyên host hoặc Secret nào được đưa vào? |
| Capability/seccomp | `CapEff`, `NoNewPrivs`, `Seccomp`, securityContext | Kernel quyền nào được cấp và lọc bằng gì? |
| Resources | Docker HostConfig, K8s requests/limits, cgroup metrics | Workload có giới hạn tài nguyên không? |
| Host | Kernel package/advisory, runtime version, node configuration | Kernel/runtime có bản vá đúng chưa? |
| Network | NetworkPolicy + CNI, flow/DNS logs | Workload có thể giao tiếp những endpoint nào? |
| Control plane | ServiceAccount/RBAC, K8s audit | Workload/API identity có thể thao tác tài nguyên nào? |
| Supply chain | Image digest, SBOM, scanner, registry audit | Artifact chạy từ đâu và chứa gì? |

### 18.2. Tín hiệu có thể liên quan tới vượt ranh giới

- Container mới xuất hiện với `privileged` hoặc `hostPath`/socket runtime không nằm trong thiết kế.
- Có cập nhật Pod/DaemonSet cho phép `hostPID`, `hostNetwork` hoặc capabilities nhạy cảm.
- Process ứng dụng tạo thêm shell/helper ngoài baseline sau request bất thường.
- Xuất hiện syscall bị seccomp/LSM chặn lặp lại hoặc truy cập tài nguyên kernel hiếm gặp.
- Một ServiceAccount đột ngột gọi API nằm ngoài hành vi bình thường.
- Host kernel/runtime báo crash, integrity alert hoặc hành động quản trị container bất thường.
- Node có pressure bất thường về CPU, memory, PID hoặc I/O.

**Tín hiệu không đồng nghĩa sự cố đã được xác nhận.** Cần đối chiếu logs và timeline từ nhiều lớp, phiên bản deployment, process UID, Pod UID, node và image digest.

### 18.3. Quy trình phản ứng theo mức nghi ngờ

```mermaid
flowchart TD
    A["Cảnh báo từ app, runtime, node hoặc cluster"] --> B["Xác định Pod UID / container ID / node / image digest"]
    B --> C["Đối chiếu quyền, namespaces, mounts, phiên bản kernel/runtime"]
    C --> D{"Có dấu hiệu vượt ranh giới thật?"}
    D -->|"Chưa đủ"| E["Thu thêm logs và kiểm tra giả thuyết"]
    D -->|"Có hoặc nghi ngờ mạnh"| F["Cô lập workload/node theo runbook và giữ chứng cứ"]
    F --> G["Đánh giá Secret, API credential, Pod khác cùng node"]
    G --> H["Thu hồi quyền, vá root cause, thay node nếu cần"]
    H --> I["Kiểm chứng cấu hình, phiên bản, audit và giám sát"]
```

Nếu **nghi kernel/node đã bị chiếm**, không thể chỉ restart Pod rồi tuyên bố host sạch. Dữ liệu chứng cứ trên node có thể bị thao túng; cần điều tra bằng nguồn đáng tin cậy, cân nhắc cordon/drain, thay node từ image tin cậy và rotate credentials liên quan theo quy trình vận hành.

Nếu chỉ có lỗi ứng dụng **chưa có bằng chứng ảnh hưởng host**, cần tránh nâng cấp kết luận vô căn cứ thành “cluster bị chiếm”; phạm vi phải theo quyền và bằng chứng thật.

### 18.4. Bài học về phạm vi tác động

Khi đánh giá một sự cố container, đặt tuần tự:

1. **Điểm vào:** input, image, CI, registry, credential?
2. **Foothold:** attacker có quyền process nào, trong namespace nào?
3. **Điều kiện vượt ranh giới:** host mount, socket, capability, kernel/runtime, API token?
4. **Tài sản bị ảnh hưởng:** file, node, workload khác, registry, Kubernetes, cloud?
5. **Bằng chứng:** dữ liệu nào quan sát được; điều nào vẫn là giả thuyết?
6. **Giảm thiểu và hồi phục:** điểm nào phải sửa để chặn đường tấn công và xác nhận sạch?

Đây là cầu nối giữa **mô hình đe dọa**, **hardening runtime**, **giám sát** và **incident response**.

## 19. Những nhầm lẫn thường gặp

| Nhầm lẫn | Diễn giải chính xác |
|---|---|
| “Container có kernel riêng vì dùng image Ubuntu.” | Image mang userspace; container Linux truyền thống dùng kernel của host chạy engine. |
| “Docker Desktop container dùng kernel Windows.” | Linux container thường dùng kernel Linux trong VM/WSL của Docker Desktop. |
| “Namespace giúp một container không thể ảnh hưởng container khác.” | Namespace che/phân chia góc nhìn; còn kernel, mounts, quyền, API và tài nguyên chung. |
| “Không thấy process host thì không thể tác động host.” | Socket runtime, host mounts, credentials hoặc lỗi kernel là đường khác. |
| “Có UID 0 trong container nghĩa đã có mọi quyền host.” | Cần xét user namespace mapping, capabilities, policy, mounts và runtime. |
| “Chạy non-root nghĩa không có nguy cơ escape.” | Giảm một lớp đặc quyền nhưng không xóa kernel/runtime CVE hay lỗi ứng dụng. |
| “Cgroups là cơ chế xác thực giữa các container.” | Cgroups quản lý tài nguyên; xác thực/ủy quyền do các lớp khác đảm nhiệm. |
| “Read-only rootfs làm mọi thư mục không ghi được.” | Mounts/tmpfs/volumes riêng có thể vẫn writable. |
| “Seccomp RuntimeDefault chặn mọi kernel exploit.” | Profile giảm bề mặt syscall theo runtime; không thay bản vá kernel. |
| “Không bật `privileged` nghĩa không thể bị host compromise.” | Vẫn có thể có socket/mount/API hoặc lỗi kernel/runtime. |
| “Quét image là đã quét kernel đang chạy.” | Image scanner thường nhìn userspace artifact; kernel cần host inventory/advisory. |
| “Kernel version cũ chắc chắn chưa vá CVE.” | Nhà cung cấp distro có thể backport fix; phải xem advisory và package patch level. |
| “Mỗi Pod trên Kubernetes có kernel riêng.” | Các Pod Linux truyền thống trên cùng node dùng chung node kernel. |
| “Pod Security policy đã được khai báo tức là enforce.” | Cần xác minh chế độ admission, namespace labels, ngoại lệ và kết quả thực thi. |
| “Đổi sang VM/sandbox là loại bỏ hết rủi ro.” | Vẫn còn hypervisor, guest, shared devices, secrets, supply chain và quản trị quyền. |

## 20. Checklist tự đánh giá

Hãy đánh dấu chỉ khi bạn **giải thích được và có thể đưa ra bằng chứng/quan sát hợp lệ**:

- [ ] Tôi giải thích được vì sao các Linux container truyền thống cùng node chia sẻ kernel.
- [ ] Tôi phân biệt container image/userspace với kernel node.
- [ ] Tôi biết khi nào Docker Desktop/WSL2 dùng kernel Linux trong VM.
- [ ] Tôi phân biệt được phạm vi **namespace**, **cgroup**, **permission/capability**, **LSM/seccomp**.
- [ ] Tôi biết PID/mount/network namespace có thể che góc nhìn nhưng không tự cấp/tước mọi quyền.
- [ ] Tôi hiểu root trong user namespace khác thế nào với UID 0 ở host, tùy mapping.
- [ ] Tôi biết vai trò của rootless engine và hạn chế của nó.
- [ ] Tôi phân tích được ít nhất ba đường dẫn tới host impact: mount, runtime socket, kernel/runtime bug.
- [ ] Tôi không nhầm pivot qua ServiceAccount/RBAC với kernel escape.
- [ ] Tôi phân biệt vulnerability scanning image với host kernel/runtime patch management.
- [ ] Tôi đọc được những trường `securityContext`, `hostPID`, `hostPath` và `resources` trong Pod YAML.
- [ ] Tôi xác minh được kernel version, namespace handles và một số quyền thực tế bằng lệnh lab.
- [ ] Tôi nêu được khi nào cần VM/sandbox runtime hoặc node pool riêng.
- [ ] Tôi biết ghi nhận bằng chứng, khoanh vùng và đánh giá phạm vi node khi nghi host bị chiếm.

### 20.1. Câu hỏi ôn tập có đáp án ngắn

1. **Hai container dùng image khác nhau nhưng cùng `uname -r`, vì sao?** Chúng có thể đang dùng cùng Linux kernel của host chạy engine. Image không cung cấp kernel riêng.
2. **Namespaces bảo vệ điều gì?** Phân tách góc nhìn/phạm vi tài nguyên của process; không thay quyền và không tạo kernel độc lập.
3. **Cgroups và namespaces khác gì?** Cgroups điều tiết resource usage; namespaces tổ chức góc nhìn tài nguyên và danh tính.
4. **Tại sao một RCE ứng dụng chưa đủ kết luận “thoát container”?** Foothold mới có quyền của process; cần một đường vượt ranh giới và bằng chứng tác động ngoài phạm vi đó.
5. **Vì sao mount runtime socket nhạy cảm?** Socket có thể cho phép gọi daemon API với đặc quyền của daemon, tác động lên node.
6. **Rootless có tách kernel không?** Không trong mô hình container Linux truyền thống; nó giảm đặc quyền daemon/process với host.
7. **Vì sao `readOnlyRootFilesystem` chưa chặn mọi ghi?** Writable volumes/tmpfs/bind mounts vẫn có thể tồn tại.
8. **CVE trong image có xác định lỗ hổng kernel node không?** Không mặc định; cần host kernel inventory và advisory riêng.
9. **Vì sao cần xem backported fixes?** Kernel package mang version chính cũ có thể đã tích hợp bản vá từ nhà cung cấp.
10. **Khi nào nên cân nhắc sandbox/VM?** Khi chạy mã ít tin cậy, đa thuê hoặc có yêu cầu cô lập mạnh khỏi kernel node chung.
11. **Nếu node bị chiếm, vì sao không chỉ xóa Pod?** Các workload khác, credentials và trạng thái host có thể bị ảnh hưởng; cần điều tra và phục hồi node.
12. **Một Pod chạy `hostNetwork` có chắc đọc được host files không?** Không; network namespace và filesystem permissions/mounts là các ranh giới khác nhau.

## 21. Tài liệu tham khảo

Dùng các nguồn dưới đây để tra cứu sâu hơn và đối chiếu với **phiên bản Linux kernel, Docker, container runtime và Kubernetes của môi trường triển khai**:

- [Linux namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): các loại namespace, cách quan sát và semantics chung.
- [Linux user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): UID/GID mapping và capabilities trong user namespace.
- [Linux capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): quyền kernel được phân chia thành capabilities.
- [Linux seccomp(2)](https://man7.org/linux/man-pages/man2/seccomp.2.html): cơ chế lọc system calls.
- [Linux kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): resource controllers và hierarchy.
- [Docker Engine security](https://docs.docker.com/engine/security/): mô hình cô lập, daemon và các lớp bảo vệ.
- [Docker Rootless mode](https://docs.docker.com/engine/security/rootless/): giảm quyền daemon và container.
- [Docker container run reference](https://docs.docker.com/reference/cli/docker/container/run/): flags về user, mounts, resources và security.
- [Kubernetes — Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): quyền và chính sách container/Pod.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): các mức Privileged, Baseline, Restricted.
- [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): cách enforce, audit và warn ở namespace.
- [Kubernetes — RuntimeClass](https://kubernetes.io/docs/concepts/containers/runtime-class/): chọn runtime handler khi cluster hỗ trợ.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): rủi ro bảo mật container xuyên vòng đời.
- [Open Container Initiative — Runtime Specification](https://github.com/opencontainers/runtime-spec): cấu hình tạo và chạy container ở cấp runtime.

**Điểm chuyển tiếp:** ranh giới container phụ thuộc một **kernel dùng chung** cùng nhiều lớp bảo vệ bổ sung. Hiểu ranh giới này giúp người học biết khi nào cần sửa Dockerfile, giảm đặc quyền Linux, bảo vệ secrets/mounts, cập nhật kernel/runtime, áp policy Kubernetes, tách node hoặc sử dụng sandbox mạnh hơn. Khi phân tích một rủi ro, hãy luôn chỉ rõ **quyền ban đầu → ranh giới có thể vượt → điều kiện thực tế → tài sản bị ảnh hưởng → bằng chứng và phép kiểm chứng**.
