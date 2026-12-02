# Rủi ro của --privileged, host namespace và gắn thiết bị máy chủ

Container Docker thường chia sẻ **kernel Linux** với máy chạy Docker Engine (hoặc với Linux VM của Docker Desktop), nhưng sử dụng nhiều cơ chế để giới hạn những gì tiến trình bên trong có thể nhìn thấy và thực hiện: namespaces, cgroups, Linux capabilities, seccomp, AppArmor/SELinux, user namespaces, quyền filesystem và giới hạn thiết bị.

Một số tùy chọn như `--privileged`, `--pid=host`, `--network=host`, `--ipc=host` và `--device` được thiết kế cho **nhu cầu hệ thống đặc biệt**. Dùng sai chúng có thể biến một lỗi ứng dụng hoặc lỗ hổng trong image thành khả năng đọc dữ liệu máy chủ, can thiệp tiến trình, quan sát mạng nội bộ, tác động thiết bị vật lý hoặc điều khiển Docker daemon.

Điều quan trọng không phải là “cấm mọi tùy chọn đặc biệt”, mà là **hiểu chính xác lớp bảo vệ nào bị nới lỏng, phạm vi tác động còn lại và giải pháp ít quyền hơn**. `--network=host` không tự làm container thành root trên host; ngược lại, chỉ gắn Docker daemon socket vào một container không privileged cũng có thể mang rủi ro kiểm soát host rất lớn. Phải đánh giá **tổ hợp các quyền**, không dựa vào một cờ duy nhất.

Bài thuộc chương **Bảo mật container** của module Docker, gắn với kiến trúc Docker Engine, network, volumes, resource controls, Dockerfile và Compose. Nội dung tập trung phân tích mối đe dọa, đối chiếu cơ chế quyền và kiểm tra các thiết lập đang được áp dụng. **Bài lab chỉ chạy container thông thường và container giảm quyền**, tuyệt đối không cần bật privileged, chia sẻ host namespace hoặc truyền thiết bị thật.

> **Giới hạn an toàn:** Các ví dụ nguy hiểm được ghi rõ **KHÔNG CHẠY** để nhận diện cấu hình trong review, không phải hướng dẫn thử leo thang đặc quyền. Không dùng Docker host sản xuất để thử các cờ này. Trên Docker Desktop, “host” trong nhiều ngữ cảnh trước hết là **Linux VM/daemon**, và mức tiếp cận host vật lý còn tùy nền tảng, version và cấu hình.

## 1. Kết quả học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao container **không phải một máy ảo với kernel độc lập**, và quyền root bên trong khác quyền root ngoài host khi có isolation.
2. Nêu chính xác các cơ chế bị mở rộng bởi `--privileged`: capabilities, seccomp, AppArmor/SELinux, host devices và các mount hệ thống.
3. Phân biệt `--network=host`, `--pid=host`, `--ipc=host`, `--uts=host`, `--cgroupns=host` và `--userns=host`.
4. Hiểu ý nghĩa của `--device=HOST_PATH:CONTAINER_PATH:PERMISSIONS` cùng `r`, `w`, `m`, và vì sao chỉ cấp một thiết bị vẫn cần review.
5. Nhận diện tác động của việc mount `/var/run/docker.sock`, `/`, `/proc`, `/sys` hoặc `/dev` từ host.
6. Sử dụng `docker inspect`, `docker info` và `docker compose config` để xem cấu hình quyền **mà không thử khai thác**.
7. Đề xuất thay thế theo nguyên tắc **least privilege** và lập checklist phê duyệt ngoại lệ cho workloads đặc biệt.

## 2. Docker cô lập tiến trình bằng những lớp nào?

Một tiến trình trong container vẫn dùng syscall của kernel Linux; Docker dựa vào nhiều cơ chế cùng lúc để giảm bề mặt truy cập:

| Lớp bảo vệ | Điều nó chủ yếu kiểm soát | Ví dụ khi bị nới lỏng |
| --- | --- | --- |
| **Namespaces** | Góc nhìn process ID, network, IPC, UTS, cgroups, user IDs và mount namespace | `--pid=host`, `--network=host`, `--ipc=host` |
| **Linux capabilities** | Tách quyền root thành những nhóm tác vụ kernel có thể được cấp/bỏ riêng | `--cap-add=SYS_ADMIN`, `--cap-add=NET_ADMIN` |
| **Seccomp** | Giới hạn tập syscalls được gọi | `--security-opt seccomp=unconfined` |
| **AppArmor/SELinux** | Mandatory access control theo profile/label khi host hỗ trợ | `--privileged`, profile unconfined hoặc label bị tắt |
| **Devices cgroup + quyền file thiết bị** | Thiết bị nào được container truy cập hoặc tạo node | `--device`, `--device-cgroup-rule`, `--privileged` |
| **Filesystem mounts** | Dữ liệu/đường dẫn nào xuất hiện bên trong container và quyền đọc/ghi | Bind mount host path nhạy cảm, rootfs writable |
| **User namespaces** | Ánh xạ UID/GID container tới UID/GID host | Tắt remapping ở container có `--userns=host` khi applicable |
| **Cgroups** | Giới hạn CPU, memory, PIDs, I/O và tài nguyên khác | Không đặt limit hoặc cấp khả năng quản trị cgroup host |
| **Docker daemon API** | Ai được tạo container, mount host path, thay đổi network và image | Bind mount Docker socket; cấp quyền Docker group quá rộng |

```mermaid
flowchart TD
    A["Ứng dụng / thư viện có lỗi<br/>trong container"] --> NS["Namespaces<br/>cô lập góc nhìn"]
    A --> CAP["Capabilities<br/>giới hạn tác vụ đặc quyền"]
    A --> SYS["Seccomp / AppArmor / SELinux<br/>giảm syscall và tài nguyên được dùng"]
    A --> FS["Filesystem / devices / socket<br/>giới hạn đối tượng tiếp cận"]
    NS --> K["Linux kernel và tài nguyên host/VM"]
    CAP --> K
    SYS --> K
    FS --> K
    P["privileged / host namespaces / devices"] -. "Mở rộng hoặc bỏ bớt một số rào chắn" .-> K
```

**Mỗi lớp giải quyết một phần khác nhau.** Container có thể chạy với UID 0 trong namespace riêng nhưng vẫn bị capability bounding set, seccomp, AppArmor/SELinux và device cgroup hạn chế. Ngược lại, dùng `USER 10001` không làm một container an toàn nếu container đó được cung cấp Docker socket có quyền quản trị daemon.

### 2.1. Đừng nhầm isolation với quyền quản trị Docker

Trên Docker Engine rootful truyền thống, người có quyền sử dụng Docker daemon API thường có khả năng tạo workload được mount host paths và điều chỉnh mức cô lập. Quyền chạy `docker` **không nên được xem là một quyền nhóm thông thường không nhạy cảm**. Bảo vệ Docker socket, CI runner và registry credentials là phần của thiết kế container security.

Rootless Docker và user namespace remapping có thể thu hẹp hậu quả ở tầng host, nhưng **không biến một thiết lập đặc quyền thành vô hại**: vẫn phải kiểm tra phạm vi daemon, thiết bị, mounts, network và quyền của người dùng đang vận hành nó.

## 3. --privileged: vì sao là ngoại lệ nguy hiểm nhất?

Theo Docker CLI, `--privileged` cho phép container có phạm vi quyền rất rộng, bao gồm:

- **Tất cả Linux capabilities** thay vì bộ capabilities mặc định đã giảm.
- **Quyền tiếp cận tất cả thiết bị của host/daemon environment** thay vì danh sách devices đã cấp hẹp.
- Vô hiệu **default seccomp profile** và **default AppArmor profile**, đồng thời vô hiệu SELinux process label theo cách Docker triển khai trên host tương ứng.
- Làm một số filesystem hệ thống như `/sys` và cgroup mounts trở thành **read-write** trong bối cảnh được Docker hỗ trợ.

Những thay đổi này làm suy yếu nhiều lớp bảo vệ cùng lúc. Chúng **không nhất thiết cấp quyền tuyệt đối trên mọi hệ điều hành**: rootless daemon, user namespace, VM của Docker Desktop, hypervisor hoặc chính sách kernel khác vẫn có thể hạn chế hành vi. Tuy nhiên, trên một Linux Docker daemon rootful, đây là một ngoại lệ có mức rủi ro rất cao, gần với quyền của tác vụ chạy trực tiếp trên host.

```mermaid
flowchart LR
    NORMAL["Container mặc định<br/>Namespace + capabilities giới hạn<br/>Seccomp + LSM + device rules"]
    NORMAL -->|"Thêm --privileged"| PRIV["Container với quyền mở rộng<br/>All capabilities, host devices<br/>nới seccomp/LSM, sysfs/cgroups"]
    PRIV --> RISK["Lỗi ứng dụng / image độc hại<br/>có thể tác động host/VM rộng hơn"]
    NORMAL -.-> ALT["Thay bằng quyền cụ thể<br/>capability hoặc thiết bị cần thiết<br/>kèm audit và thời hạn"]
```

### 3.1. Một cấu hình phải đánh dấu đỏ khi review

```yaml
# CHỈ MINH HỌA CẤU HÌNH RỦI RO - KHÔNG TRIỂN KHAI.
services:
  diagnostic:
    image: example/diagnostic:review-only
    privileged: true
```

Không cần chạy ví dụ này để hiểu rủi ro. Chỉ cần nhìn `privileged: true` là có cơ sở yêu cầu giải thích: **vì sao cần mọi capabilities và mọi devices, trong thời gian bao lâu, trên host nào, ai phê duyệt và có lựa chọn ít quyền hơn không?**

**Đừng bật privileged để sửa một thông báo `Operation not permitted` chưa điều tra.** Lỗi có thể đến từ một syscall bị chặn, permissions của file, device chưa mount, userns mapping hoặc ứng dụng chạy sai user. Mở tất cả quyền đôi khi làm triệu chứng biến mất nhưng biến lỗi cấu hình thành lỗ hổng bảo mật.

### 3.2. Những tình huống đội vận hành hay viện dẫn

| Lý do được nêu | Vì sao bật tất cả quyền thường quá rộng? | Cách tiếp cận tốt hơn |
| --- | --- | --- |
| “Cần sửa interface network” | Chức năng yêu cầu network management, không nhất thiết mọi devices và mọi kernel capability | Đánh giá một agent chuyên biệt, chỉ capability cần thiết, network namespace phù hợp |
| “Cần GPU/USB/serial” | Chỉ cần một tập thiết bị phần cứng cụ thể | Dùng `--device`, GPU runtime/CDI hoặc device plugin hỗ trợ, scope từng device |
| “Cần xem metrics host” | Nhiều metrics có thể lấy qua API read-only hoặc cgroup | Thu thập từ host agent có kiểm soát, metrics endpoint thay vì privileged |
| “Cần build image” | Docker build không tự yêu cầu privileged container | Dùng BuildKit/rootless builder/service build được quản trị phù hợp |
| “Cần debug một container khác” | Mở quyền toàn host để xem một workload là quá rộng | `docker logs`, `inspect`, `exec` theo quyền, debug image có kiểm soát |
| “Chỉ là môi trường CI” | CI thường xử lý source code chưa tin cậy và secrets, dễ trở thành điểm thoát isolation | Runner tách biệt, ephemeral, chính sách build sandbox, quyền daemon tối thiểu |

Ngay cả khi có use case hợp lệ, **đặc quyền phải là ngoại lệ được ghi nhận**, không phải cờ mặc định trên mọi manifest.

## 4. Linux capabilities và security profiles: bước trung gian giữa “không có” và “tất cả”

Docker mặc định giữ một số capabilities mà tiến trình cần cho hoạt động cơ bản, đồng thời loại nhiều quyền nhạy cảm. Các cờ sau giúp điều chỉnh **theo nhu cầu**:

```text
--cap-drop=ALL               # Bỏ tất cả capabilities khỏi container.
--cap-add=NET_BIND_SERVICE  # Minh họa một capability cụ thể.
--security-opt no-new-privileges:true
```

Đây là **các đoạn tùy chọn để nhận diện**, không phải một tổ hợp bắt buộc cho mọi image. `--cap-drop=ALL` có thể làm các ứng dụng cần quyền hệ thống ngừng hoạt động; phải kiểm thử từng workload.

| Capability hoặc policy | Khả năng được cấp / hạn chế | Rủi ro khi cấp sai |
| --- | --- | --- |
| `NET_BIND_SERVICE` | Cho phép bind cổng đặc quyền khi kernel yêu cầu | Thường hẹp hơn NET_ADMIN/SYS_ADMIN; vẫn phải xác định nhu cầu |
| `NET_ADMIN` | Quản trị nhiều cấu hình network interface/routing/firewall trong namespace có quyền | Nếu dùng chung **host network namespace**, tác động có thể lan lên mạng host |
| `SYS_ADMIN` | Nhóm quyền kernel rất rộng, gồm nhiều thao tác mount/quản trị | Đặc biệt nguy hiểm khi đi với host mounts/namespace |
| `SYS_PTRACE` | Cho phép một số hành vi quan sát/điều khiển process theo policy | Nguy cơ với dữ liệu memory/process khi dùng chung PID namespace |
| `SYS_MODULE` | Thao tác kernel modules trong điều kiện thích hợp | Không phù hợp cho ứng dụng nghiệp vụ thông thường |
| `DAC_READ_SEARCH`, `DAC_OVERRIDE` | Nới quy tắc filesystem discretionary access control | Tăng hậu quả nếu host paths nhạy cảm được mount |
| Default seccomp | Chặn/giới hạn nhiều syscalls nguy hiểm | Vô hiệu làm tăng diện syscall mà ứng dụng và lỗ hổng có thể dùng |
| AppArmor/SELinux | Hạn chế thao tác theo profile hoặc labels trên host hỗ trợ | Gỡ profile/label bỏ một lớp chặn đáng kể |
| `no-new-privileges` | Ngăn tiến trình có được thêm quyền qua các cơ chế exec nhất định | **Không thu hồi** capability đã có hoặc cô lập Docker socket |

**Cấp một capability cụ thể không tự động an toàn.** Ví dụ `NET_ADMIN` ở network namespace riêng có phạm vi khác với `NET_ADMIN` khi container chia sẻ **host network namespace**. Phải xem đồng thời **capabilities + namespace + filesystem/device access + seccomp/LSM**.

### 4.1. Seccomp, AppArmor, SELinux có cần tắt để debug không?

Không nên lấy `seccomp=unconfined` hoặc `apparmor=unconfined` làm bước đầu tiên. Docker default seccomp profile được thiết kế để ngăn một số syscalls không cần cho phần lớn workload, còn LSM bổ sung ranh giới truy cập khác.

Một quy trình tốt khi ứng dụng bị chặn:

1. Đọc lỗi và syscall/resource cụ thể mà ứng dụng cần.
2. Kiểm tra kernel, Docker Engine, runtime và profile hiện hành.
3. Đánh giá có thể bỏ nhu cầu quyền đó hoặc chuyển sang một service/host agent riêng không.
4. Nếu thật sự cần, tạo **custom profile hẹp**, kiểm thử trên môi trường không chứa dữ liệu nhạy cảm và review trước khi cấp quyền.
5. Ghi lại owner, phạm vi, expiry/review date và cách quay về default profile.

**Chính sách giảm quyền phải được kiểm chứng từ cấu hình và hành vi thực tế**, không chỉ từ tên image hoặc một checkbox “secure”.

## 5. Host namespace: chia sẻ từng góc nhìn, không phải một công tắc chung

Linux namespaces ngăn một container mặc định quan sát/ảnh hưởng trực tiếp đến những tài nguyên thuộc namespace khác. Docker cho phép bỏ **một số** ranh giới đó bằng các runtime flags.

| Tùy chọn Docker | Namespace/chức năng được dùng chung | Tác động rủi ro nổi bật | Điều KHÔNG tự động xảy ra |
| --- | --- | --- | --- |
| `--network=host` | Network namespace/stack của host tương ứng | Tiếp cận host listeners/routes, có thể chiếm cổng, tăng phạm vi quan sát traffic tùy quyền | Không tự có toàn bộ host capabilities hoặc root filesystem |
| `--pid=host` | PID namespace | Thấy process IDs của host, tăng khả năng thu thập metadata, tín hiệu/ptrace nếu quyền khác cho phép | Không tự được phép signal/đọc memory mọi process |
| `--ipc=host` | IPC namespace | Các IPC objects và shared memory trong cùng namespace có thể bị lộ/tác động theo permission | Không tự bỏ POSIX permissions/capability checks |
| `--uts=host` | UTS namespace | Chia sẻ hostname/domain name; nếu có quyền có thể ảnh hưởng tên ở host namespace | Không tự mở host filesystem/network/PID |
| `--cgroupns=host` | Cgroup namespace | Lộ đường dẫn/cấu trúc cgroups của host; nguy cơ lớn hơn nếu có writable cgroup mounts/capabilities | Không tự cho quyền ghi mọi cgroup |
| `--userns=host` | User namespace | Với daemon đang dùng userns remap, có thể bỏ ánh xạ UID/GID an toàn của container đó | Không tự gỡ seccomp/LSM/device restrictions |

**Host namespace không đồng nghĩa host root.** Nhưng mỗi boundary bị gỡ sẽ mở thêm dữ liệu và đối tượng mà process có thể tiếp cận. Nếu cùng lúc có capabilities, quyền file hoặc host mount phù hợp, hậu quả có thể tăng rất mạnh.

### 5.1. --network=host: mất network namespace riêng

Trong host networking mode:

- Container dùng network stack của host tương ứng; trên Linux Engine, container không được cấp IP riêng trên user-defined bridge đó.
- `-p`, `--publish` và `-P` **không có tác dụng**, Docker cảnh báo published ports bị bỏ qua.
- Một server bind `0.0.0.0:8080` có thể chiếm trực tiếp cổng 8080 của host nếu cổng còn trống và policy cho phép.
- `localhost` trong container chia sẻ network namespace này có ý nghĩa khác so với container bridge bình thường; việc truy cập host-local services trở thành điểm cần kiểm soát.
- Không có service-name DNS theo mạng bridge mặc định của Compose như `PROJECT_default` nếu service chỉ dùng `network_mode: host`.

```mermaid
flowchart LR
    subgraph HOST["Host network namespace (Linux Engine)"]
      H["Host services<br/>127.0.0.1:PORT"]
      C["Container dùng host network<br/>không có bridge endpoint riêng"]
      P["Host ports và interfaces"]
      H --- C
      C --- P
    end
    BR["Container bridge bình thường<br/>network namespace riêng"] -. "Qua routing/publishing/policy" .-> HOST
```

Về bảo mật, cờ này **không tự cấp `CAP_NET_ADMIN`**. Nhưng nếu một container vừa dùng `--network=host` vừa có quyền quản trị mạng, phạm vi tác động của các thao tác network có thể là network stack của host. Nó cũng có thể tiếp cận những dịch vụ vốn chỉ bind loopback host mà bạn không dự kiến cho container ứng dụng sử dụng.

**Khác biệt nền tảng:** Docker host networking trên Linux Engine khác Docker Desktop: Docker Desktop chỉ hỗ trợ có điều kiện theo phiên bản/tính năng và có giới hạn ở lớp giao thức mạng. Rootless cũng có các khác biệt theo version và RootlessKit. Đọc tài liệu **đúng daemon/platform** trước khi khẳng định một port hoặc interface thực sự được chia sẻ.

### 5.2. --pid=host: nhìn được process host không có nghĩa được phép điều khiển tất cả

Container chia sẻ PID namespace sẽ có góc nhìn tới process IDs của host. Dù vậy, thao tác `kill`, `ptrace` và truy cập `/proc/<pid>` còn phụ thuộc UID, capabilities, LSM và chính sách kernel khác.

Các rủi ro cần đánh giá:

- Thu thập tên tiến trình, đối số dòng lệnh hoặc metadata có thể chứa thông tin nhạy cảm, tùy permission của `/proc`.
- Tương tác sai với process khác nếu ứng dụng hoặc script vô tình dùng PID của host.
- Tăng hậu quả khi kết hợp `SYS_PTRACE`, `SYS_ADMIN`, quyền root tương ứng hoặc host `/proc` mount.
- Khó phân biệt sự cố workload với sự cố hệ thống khi cả hai cùng PID namespace.

Nếu mục tiêu chỉ là quan sát CPU/RAM/container processes, thường nên dùng Docker API, metrics exporter, cgroups hoặc hệ thống monitoring **có quyền đọc được giới hạn**.

### 5.3. --ipc=host: memory chia sẻ và IPC objects

IPC namespace liên quan tới System V IPC và các cơ chế shared memory được namespace hóa. Khi dùng `--ipc=host`, workload có thể nhìn thấy hoặc tác động IPC objects trong cùng namespace **nếu permission checks cho phép**.

Rủi ro gồm lộ dữ liệu shared memory, xung đột key/identifier, can thiệp tài nguyên IPC và tăng tác động khi container có các capabilities như `IPC_OWNER`. Nếu chỉ cần trao đổi dữ liệu giữa hai containers trong một nhóm, hãy cân nhắc socket/network API hoặc cơ chế IPC sharing **theo container cụ thể** có chủ đích thay vì đưa cả host IPC namespace vào.

### 5.4. --uts=host, --cgroupns=host và --userns=host

`--uts=host` cho phép container chia sẻ hostname/domainname ở UTS namespace. Điều đó không nhất thiết trao quyền sửa tên host; quyền thay đổi vẫn bị kernel kiểm tra. Nhưng cấp thêm capabilities phù hợp khiến một chương trình ngoài ý muốn có thể tác động cấu hình mà cả host dùng.

`--cgroupns=host` liên quan đến góc nhìn cgroup paths; nếu đồng thời có quyền ghi mounts cgroup, tác động có thể vượt khỏi container. **Phân biệt visibility với writability**: chỉ nhìn thấy đường dẫn cgroup chưa có nghĩa có quyền sửa limits của mọi service.

`--userns=host` đặc biệt cần review khi Docker daemon đang bật `userns-remap`: nó có thể vô hiệu việc remap root của container đó về một UID không đặc quyền trên host. **Rootless Docker** là mô hình khác với daemon rootful có userns-remap; không nên áp một kết luận “host root” chung cho tất cả nền tảng.

## 6. --device: cấp đúng thiết bị cần thiết nhưng vẫn là một quyền nhạy cảm

Docker hỗ trợ gắn host device vào container mà không bật `--privileged` cho mọi thứ. Cú pháp thường gặp:

```text
--device=HOST_DEVICE:CONTAINER_DEVICE:PERMISSIONS

PERMISSIONS gồm các chữ:
  r = read
  w = write
  m = mknod (tạo device node)

Nếu không chỉ rõ phần PERMISSIONS, Docker thường cấp rwm.
```

Đây là **quyền trong device access policy**, không phải cờ tuyên bố “thiết bị đã an toàn”. Muốn truy cập được thiết bị còn phải xem device node permissions, capabilities, user/group, driver kernel, interface của chính thiết bị và cơ chế quản lý thiết bị từ host.

### 6.1. Một thiết bị vẫn có thể mở lối đến tài nguyên nhạy cảm

| Loại thiết bị minh họa | Nhu cầu hợp lệ thường thấy | Nguy cơ cần review |
| --- | --- | --- |
| `/dev/ttyUSB0` | Máy đọc/thiết bị nối tiếp | Gửi lệnh điều khiển thiết bị, đọc dữ liệu sensor hoặc cấu hình phần cứng |
| `/dev/dri/renderD128` | Tăng tốc đồ họa/compute trên thiết bị phù hợp | Driver attack surface, GPU data isolation, device permissions |
| `/dev/kvm` | Workload tạo VM có kiểm soát | Tăng khả năng tương tác với virtualization interface của kernel |
| Block device như `/dev/sdX` | Quản trị lưu trữ chuyên biệt | **Rất nguy hiểm**: đọc/ghi thô lên dữ liệu/partition của host |
| Nhóm devices được cấp động | Thiết bị USB/hotplug | Quy tắc cấp theo class/major/minor có thể rộng hơn mong đợi |

Ngay cả quyền `:r` (**read-only** trên device cgroup) cũng có thể gây **rò rỉ dữ liệu** nếu device chứa thông tin nhạy cảm. Ngược lại, quyền `:w` trên thiết bị điều khiển có thể thay đổi trạng thái phần cứng. Không cấp block devices chứa dữ liệu host cho container ứng dụng thông thường.

### 6.2. Ví dụ cấu hình được phép review nhưng không thực thi

```yaml
# CHỈ LÀ VÍ DỤ CẤU HÌNH ĐỂ REVIEW, KHÔNG UP.
services:
  sensor-reader:
    image: example/sensor-reader:review-only
    devices:
      - "/dev/ttyUSB0:/dev/ttyUSB0:r"
```

Trước khi cho phép trường `devices` ở dự án thật, cần xác nhận:

1. Thiết bị có đúng serial/path/identity mong muốn không? Tên `/dev/ttyUSB0` có thể đổi khi cắm lại thiết bị.
2. App có thật sự chỉ cần `r`, hay protocol yêu cầu tương tác hai chiều? Quyền quá hẹp có thể làm ứng dụng lỗi; quyền quá rộng có thể khiến thiết bị bị thao tác ngoài ý muốn.
3. Có lựa chọn bằng **host agent/serial gateway** cung cấp API hẹp thay vì chuyển device trực tiếp vào container không?
4. Quyền ownership/group trên device node có được cấu hình bằng chính sách host/udev không? Tránh giải quyết bằng `--privileged`.
5. Thiết bị có chứa dữ liệu cá nhân, key material, firmware update interface hoặc khả năng làm gián đoạn vận hành không?
6. Có giới hạn tenant/host, audit, hotplug policy, rollback và thu hồi quyền sau khi xong việc không?

### 6.3. --device-cgroup-rule và truy cập cả /dev

`--device-cgroup-rule` cho phép xây các quy tắc truy cập device theo loại/major/minor; nó có thể hữu ích khi thiết bị được tạo động. Tuy nhiên, nếu pattern bao phủ cả một nhóm devices rộng, **phạm vi quyền có thể lớn hơn một `--device` chỉ định chính xác**.

Tương tự, bind mount cả `/dev` của host vào container để “khỏi phải khai báo từng device” **không phải lựa chọn mặc định an toàn**. Một bind mount file/device node và một device cgroup allowance là các lớp khác nhau; thay đổi mount không có nghĩa kernel tự cấp toàn bộ device permissions. Nhưng việc làm lộ các device nodes, cộng thêm capabilities và các quyền khác, vẫn tăng đáng kể bề mặt tấn công.

Với GPU, tùy runtime/platform có thể dùng `--gpus`, CDI/device plugins hoặc khả năng tương ứng của Compose. Những cơ chế này cần review số lượng thiết bị, các capabilities runtime và isolation giữa jobs; **`--gpus all` không luôn là least privilege**.

## 7. Docker socket và host mounts: con đường rủi ro dù không --privileged

Một ví dụ nguy hiểm khác là cho ứng dụng truy cập **Docker daemon socket**, thường tại `/var/run/docker.sock` trên Linux. Trên Docker daemon rootful, API này có quyền tạo container, gắn filesystem host, điều khiển workloads, volumes và networks. Nếu tiến trình không đáng tin được quyền dùng socket, **tác động có thể tương đương khả năng điều khiển daemon/host**.

```text
# CHỈ NHẬN DIỆN ANTI-PATTERN TRONG REVIEW:
# KHÔNG MOUNT SOCKET DOCKER CHO ỨNG DỤNG WEB.
volumes:
  - /var/run/docker.sock:/var/run/docker.sock
```

**Đặc biệt:** Chỉ chuyển mount thành `:/var/run/docker.sock:ro` **không tự biến Docker API thành read-only**. Một Unix socket vẫn nhận các yêu cầu giao thức API nếu tiến trình được phép kết nối và daemon chấp nhận. Read-only bind mount giới hạn thao tác trên mount path theo lớp filesystem, **không phải quyền phương thức HTTP/API**.

| Host mount / kênh | Rủi ro chính | Nguyên tắc |
| --- | --- | --- |
| `/var/run/docker.sock` | Điều khiển Docker daemon, tạo workload/mounts có quyền rộng | Không gắn vào app không cần quản trị daemon |
| `/:/host` | Làm lộ filesystem host, nhất là writable bind | Không mount toàn bộ root host vào workload thông thường |
| Host `/proc` | Lộ process/kernel metadata; tác động phụ thuộc permissions/caps | Dùng metrics API hẹp và không mount nếu không cần |
| Host `/sys` | Lộ sysfs, một số điều khiển kernel/thiết bị nếu writable | Chỉ mount path cụ thể, read-only nếu đủ, review driver |
| Host `/dev` | Lộ device nodes, phần cứng và device cgroup considerations | Cấp đúng device qua cơ chế chuyên dụng |
| Host credentials hoặc config dirs | Lộ secret, SSH keys, cloud credentials | Dùng secrets/API được phân quyền, không mount home/root dirs |

**`read_only: true` cho root filesystem container không phủ nhận quyền ghi vào một bind mount writable**. Tương tự, `no-new-privileges` không ngăn một ứng dụng sử dụng Docker socket nếu ứng dụng đã có quyền giao tiếp với socket.

### 7.1. Bẫy khi dùng agent tự động, CI và Compose file không tin cậy

Một Compose file tải từ repository/PR là **đầu vào có quyền lực**: `privileged`, `devices`, `volumes`, `network_mode: host`, `pid: host` hoặc một image lạ đều có thể thay đổi phạm vi quyền thực thi. Người review phải xem **Compose model sau khi merge/interpolation**, không chỉ file YAML đầu tiên.

Với CI chạy source từ nhánh chưa được tin cậy, không gắn daemon socket nhiều quyền và secrets production vào runner chỉ để tiện build. Dùng build sandbox/isolated runner, chính sách permissions và artifact provenance phù hợp. **Một pipeline bị compromise có thể gây tác hại dù container chạy non-root**, nếu socket/credentials đặc quyền đã được trao.

## 8. Ma trận mối đe dọa: quyền nào kết hợp với nhau làm tăng rủi ro?

| Cấu hình / tổ hợp | Tài sản có thể ảnh hưởng | Mức độ cần chú ý | Điều kiện / ghi chú |
| --- | --- | --- | --- |
| Default container, không host mount | Workload/container resources | Vẫn phải kiểm soát | Kernel shared và lỗ hổng ứng dụng vẫn có thể xảy ra |
| `--privileged` | Host/VM devices, kernel-facing interfaces, processes/resources | **Rất cao** | Nhiều lớp isolation bị nới đồng thời |
| `--network=host` | Host network stack, ports, localhost services | Cao theo bề mặt dịch vụ | Không tự cấp host-root; tăng khi thêm NET_ADMIN |
| `--pid=host` | Process metadata và tác động process nếu quyền khác cho phép | Cao ở host có dữ liệu nhạy cảm | Khả năng signal/ptrace vẫn chịu access checks |
| `--ipc=host` | IPC/shared memory objects | Phụ thuộc dữ liệu/permissions | Dễ bị bỏ sót trong review |
| `--device` với block device host | Dữ liệu/partition của host | **Rất cao** | Ngay cả read có thể lộ nội dung |
| `--device` cho serial/GPU | Firmware, sensor/GPU runtime | Phụ thuộc thiết bị và driver | Cần host/udev và isolation policy |
| Docker socket khả dụng | Docker daemon và workloads khác | **Rất cao** trên rootful daemon | Không cần `--privileged` vẫn nhạy cảm |
| `--pid=host` + `SYS_PTRACE` | Process memory/debug surfaces | Rất cao nếu quyền phù hợp | LSM/UID vẫn có thể hạn chế |
| `--network=host` + `NET_ADMIN` | Host network configuration | Rất cao nếu runtime cho phép | Tổ hợp mở rộng tác động hơn từng flag |
| Host root bind writable + quyền UID/caps phù hợp | Host files và secrets | Rất cao | Không nhất thiết cần privileged |
| `--userns=host` khi daemon có userns remap | Giảm isolation UID/GID | Cao theo quyền process/mount | Khác với rootless daemon |

Đánh giá theo các trục **độ tin cậy image/code**, **quyền được cấp**, **tài sản host có thể chạm tới**, **thời gian tồn tại** và **khả năng giám sát/thu hồi**. Hai container cùng có một cờ có thể có rủi ro rất khác nếu một container chạy trên laptop dev cô lập còn container kia chạy trên host nhiều tenant chứa credentials sản xuất.

## 9. Bài lab an toàn: quan sát mặc định so với least privilege

**Mục tiêu:** Tự xem trạng thái Docker/namespace/capabilities của một container bình thường và một container đã giảm quyền, **không chạy `--privileged`, không sử dụng `host namespace`, không truyền `--device` và không mount Docker socket**.

Lab dùng hai container BusyBox. Để tránh trùng với tài nguyên thật, tất cả có tiền tố `sec-lab-`. Chỉ chạy trên Docker daemon được phép dùng cho thực hành.

### 9.1. Kiểm tra daemon và môi trường trước khi tạo container

```bash
docker version
docker context show
docker info --format 'CgroupVersion={{.CgroupVersion}} SecurityOptions={{json .SecurityOptions}}'

# Tên lab có bị dùng trước không?
docker ps -a --filter name=sec-lab-
docker network ls --filter name=sec-lab-
```

`docker context show` giúp tránh chạy nhầm vào daemon remote hoặc production. `.SecurityOptions` gợi ý host đang dùng seccomp, AppArmor, SELinux, userns/rootless hay chính sách khác. **Không suy từ output là mọi cơ chế đã chắc chắn được thực thi hoàn hảo**; vẫn cần xem kernel và policy runtime.

Nếu tên lab đã có đối tượng của người khác, hãy **đổi tên đồng bộ trong toàn bộ các lệnh**, không xóa container/network không thuộc sở hữu.

### 9.2. Chạy container mặc định

```bash
docker run -d --name sec-lab-default busybox:1.36 sleep 3600

docker inspect --format \
  'name={{.Name}} privileged={{.HostConfig.Privileged}} net={{.HostConfig.NetworkMode}} pid={{.HostConfig.PidMode}} ipc={{.HostConfig.IpcMode}}' \
  sec-lab-default

docker exec sec-lab-default sh -c \
  'id; grep -E "^(CapEff|CapPrm|CapBnd|NoNewPrivs):" /proc/self/status'
```

Container mặc định **không phải privileged**. Trong một Engine Linux rootful, BusyBox thường chạy với UID 0 *bên trong container* nhưng capability set đã được giới hạn. Các trường `CapEff`, `CapPrm`, `CapBnd` trong `/proc/self/status` biểu diễn capability bitmasks của tiến trình hiện tại, **không phải bảng kê quyền host bằng tên**.

**Không cần cố truy cập file nhạy cảm hoặc thực hiện thao tác có khả năng phá hệ thống để chứng minh thiếu quyền.** Đủ để kiểm tra cấu hình bằng `docker inspect` và đọc trạng thái process.

### 9.3. Chạy container ít quyền hơn

Tạo một user-defined bridge network nội bộ dành riêng cho lab:

```bash
docker network create --driver bridge --internal sec-lab-private

docker run -d --name sec-lab-hardened \
  --network sec-lab-private \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,nosuid,noexec,size=16m,mode=1777 \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  busybox:1.36 sleep 3600
```

Mục đích từng cờ:

| Cờ | Hạn chế/giả định | Lưu ý |
| --- | --- | --- |
| `--network sec-lab-private` | Gắn vào bridge network được quản trị riêng | `--internal` hạn chế kết nối ra ngoài từ network này; không phải firewall hoàn chỉnh |
| `--user 10001:10001` | Tránh chạy process bằng root UID trong container | Cần đảm bảo image/file permissions phù hợp |
| `--read-only` | Root filesystem read-only | Không làm các bind/volume mounts khác tự read-only |
| `--tmpfs /tmp:...` | Cấp chỗ ghi tạm riêng có kích thước giới hạn | Tmpfs là memory-backed; dữ liệu mất khi stop |
| `--cap-drop ALL` | Bỏ capabilities | Có thể làm service đặc thù không hoạt động |
| `no-new-privileges:true` | Ngăn nâng quyền qua exec được kernel hỗ trợ | Không ngăn quyền đã có trước đó |
| `--pids-limit 64` | Hạn chế số tasks theo pids controller | Không áp nguyên 64 cho JVM/service nhiều threads |
| `--memory 128m` | Hạn chế memory theo cgroup nếu hỗ trợ | Không bảo đảm đủ cho mọi workload |

**Đây là cấu hình phù hợp với tiến trình `sleep` đơn giản.** Một app thật có thể cần socket, ghi cache, init process, DNS hoặc quyền file khác; hardening phải được test chức năng, performance và lifecycle, không sao chép y nguyên rồi bỏ qua lỗi.

### 9.4. Đọc cấu hình quyền từ Docker inspect

```bash
docker inspect --format \
  'privileged={{.HostConfig.Privileged}} net={{.HostConfig.NetworkMode}} pid={{.HostConfig.PidMode}} ipc={{.HostConfig.IpcMode}} cgroupns={{.HostConfig.CgroupnsMode}} userns={{.HostConfig.UsernsMode}}' \
  sec-lab-hardened

docker inspect --format '{{json .HostConfig.Devices}}' sec-lab-hardened
docker inspect --format '{{json .HostConfig.CapAdd}}' sec-lab-hardened
docker inspect --format '{{json .HostConfig.CapDrop}}' sec-lab-hardened
docker inspect --format '{{json .HostConfig.SecurityOpt}}' sec-lab-hardened
docker inspect --format '{{json .Mounts}}' sec-lab-hardened
```

Kỳ vọng: `Privileged=false`, không có thiết bị host được khai báo tường minh trong `.HostConfig.Devices`, `CapDrop` chứa `ALL`, có cấu hình no-new-privileges và tmpfs mount. Một số field có thể là `null`, rỗng hoặc giá trị mặc định tùy API/Engine. **Không coi một field vắng mặt là đã an toàn hoàn toàn**; đối chiếu Compose/Docker CLI, daemon security và các mounts/capabilities thực tế.

### 9.5. Quan sát process và filesystem với phép thử vô hại

```bash
docker exec sec-lab-hardened sh -c \
  'id; grep -E "^(CapEff|CapPrm|CapBnd|NoNewPrivs):" /proc/self/status'

docker exec sec-lab-hardened sh -c \
  'echo temporary-ok > /tmp/check.txt && cat /tmp/check.txt'

# Thử ghi file vô hại mới vào root filesystem read-only.
docker exec sec-lab-hardened sh -c \
  'if touch /etc/sec-lab-write-test 2>/dev/null; then echo "unexpected-write"; else echo "read-only-rootfs-works"; fi'
```

Kỳ vọng: ghi file trong `/tmp` được vì có tmpfs writable; tạo file mới trong `/etc` thất bại vì root filesystem read-only và user không có quyền. **Không cần xóa file bảo mật thực, không đọc secrets và không thử truy cập thiết bị host.**

### 9.6. Xem network namespace mà không chia sẻ host namespace

```bash
docker exec sec-lab-default readlink /proc/self/ns/net
docker exec sec-lab-hardened readlink /proc/self/ns/net
docker exec sec-lab-hardened readlink /proc/self/ns/pid

docker network inspect sec-lab-private
```

`readlink` thường trả namespace identifier dạng `net:[NNNN]`. Hai container tạo riêng có thể có namespace ID khác nhau. Điều này giúp quan sát isolation ở mức thông tin, **không phải chứng minh chống được mọi lỗ hổng kernel**. Trên Docker Desktop, identifier thuộc Linux VM, không phải Windows/macOS kernel.

### 9.7. Dọn tài nguyên lab

```bash
docker rm -f sec-lab-default sec-lab-hardened
docker network rm sec-lab-private
```

Chỉ xóa **đúng các đối tượng bạn vừa tạo**. Không dùng `docker system prune`, không xóa container/network của dự án khác và không tăng quyền Docker chỉ để thực hiện dọn dẹp.

## 10. Docker Compose: kiểm tra manifest trước khi up

Compose có thể khai báo các cấu hình đặc quyền tương ứng với CLI: `privileged`, `pid`, `network_mode`, `ipc`, `uts`, `userns_mode`, `devices`, `cap_add`/`cap_drop`, `security_opt` và `volumes`.

Một manifest **chỉ dùng cho review cấu hình nguy hiểm**:

```yaml
# KHÔNG CHẠY, KHÔNG GẮN THIẾT BỊ THẬT:
services:
  risky-maintenance:
    image: example/maintenance:review-only
    privileged: true
    pid: host
    network_mode: host
    ipc: host
    # Gắn host paths/devices ở đây sẽ làm rủi ro tăng thêm.
```

Không cần chạy `docker compose up` để nhận diện những cờ cần phê duyệt. Một workflow review nên dùng `docker compose config` trên file được tin cậy và **kiểm tra các fields sau khi Compose merge/interpolate**, đồng thời chú ý biến môi trường, overrides và nguồn file có thể đọc dữ liệu local.

### 10.1. Mẫu Compose giảm quyền cho service đơn giản

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,noexec,size=16m,mode=1777
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: 128m
    networks:
      - task_net

networks:
  task_net:
    driver: bridge
    internal: true
```

Mẫu này không có `privileged`, `pid: host`, `network_mode: host`, `ipc: host`, `devices` hay Docker socket mount. `worker` chỉ thực thi `sleep`; **không biểu diễn một ứng dụng production hoàn chỉnh**.

Trong thư mục có file Compose vừa tạo để thực hành:

```bash
docker compose -p sec-lab-compose config
docker compose -p sec-lab-compose up -d
docker compose -p sec-lab-compose ps

# Kiểm chứng thực tế khi có container.
docker inspect --format \
  'privileged={{.HostConfig.Privileged}} pid={{.HostConfig.PidMode}} net={{.HostConfig.NetworkMode}}' \
  "$(docker compose -p sec-lab-compose ps -q worker)"

docker compose -p sec-lab-compose down
```

Giữ project name riêng, không dùng `down -v` hoặc `--remove-orphans` trên shared host. **Khi chuyển sang image thực**, kiểm thử file permissions, DNS, certificates, outbound requirements, startup/healthcheck và shutdown. Không phải mọi ứng dụng đều hoạt động với `cap_drop: [ALL]` hoặc `read_only: true` mà không chỉnh thiết kế.

### 10.2. Security review phải nhìn cả overrides và merged config

Trên cùng một project, nhiều Compose files có thể ghi đè/merge cấu hình. Ví dụ:

```bash
docker compose -f compose.yaml -f compose.override.yaml config
```

Đây là **cú pháp minh họa**, chỉ chạy nếu hai file đó thực sự thuộc project của bạn. Đừng cho rằng file đầu tiên “an toàn” nên kết quả cuối an toàn; override có thể thêm `privileged: true`, `devices` hoặc mount Docker socket. **Chỉ chạy cấu hình từ nguồn tin cậy**; ngay cả bước cấu hình Compose có thể đọc files tại host thông qua fields tham chiếu file.

## 11. Thay thế least privilege theo từng nhu cầu

| Nhu cầu thực tế | Đừng mặc định làm | Cách tiếp cận ít quyền hơn |
| --- | --- | --- |
| App web/API thông thường | `--privileged`, `--network=host` | User-defined bridge, publish cổng cần thiết, auth/TLS, non-root |
| HTTP service cần cổng 80/443 | Full privileged để bind cổng thấp | Reverse proxy/ingress hoặc port cao; chỉ đánh giá capability nhỏ nhất nếu cần |
| Thu thập CPU/memory metrics | `--pid=host` + `--privileged` | Metrics API, exporter với quyền giới hạn, host agent được quản lý |
| Network troubleshooting | `--network=host` và NET_ADMIN mặc định | Test từ đúng network container, `docker network inspect`, debug sidecar scoped |
| Nhu cầu thao tác firewall host | Đưa app thường vào host network + NET_ADMIN | Host service chuyên biệt, policy/role rõ, review thay đổi |
| Truy cập một USB/serial device | `--privileged` hoặc mount toàn `/dev` | Chỉ định thiết bị cần thiết và quyền cụ thể; host gateway API nếu hợp lý |
| GPU/accelerator | Cấp toàn bộ thiết bị theo quán tính | GPU runtime/CDI/device plugin với GPU/instance được phê duyệt |
| Workload cần chia sẻ dữ liệu | Mount `/:/host` writable | Named volume, bind đúng thư mục cần, `:ro` khi có thể |
| CI cần build image | Gắn rootful Docker socket vào job không tin cậy | Isolated runner, rootless BuildKit/builder được quản lý, provenance |
| Debug process | `--pid=host` + SYS_PTRACE cho mọi job | `docker logs/inspect/exec`, profiling theo workload và quyền có thời hạn |
| Container cần tệp cấu hình | Host root bind hoặc secrets qua image | Compose configs/secrets và quyền đọc hẹp |

Không có cấu hình tối ưu cho mọi ứng dụng. **Ít quyền nhất đủ dùng, có thể chứng minh bằng kiểm thử và có hạn dùng rõ ràng** là mục tiêu.

### 11.1. Khi nào chấp nhận ngoại lệ?

Ví dụ một agent quản trị node có thể cần quan sát host namespace, một workload virtualization cần `/dev/kvm`, hoặc nhà sản xuất thiết bị yêu cầu truy cập driver chuyên biệt. Một ngoại lệ hợp lệ cần ít nhất:

1. **Mục đích:** chức năng nào không làm được với policy mặc định?
2. **Quyền cụ thể:** namespace/device/capability/path nào thật sự cần?
3. **Tài sản liên quan:** có secrets, devices, process, network hoặc data volume nào có thể bị tác động?
4. **Giới hạn triển khai:** chỉ node chuyên dụng, tài khoản/runner riêng, thời hạn và giám sát phù hợp.
5. **Bằng chứng:** test với cấu hình tối thiểu, security review và tài liệu từ nhà cung cấp.
6. **Thu hồi/rollback:** ai có quyền bỏ ngoại lệ, thay image, rotate credential hoặc cách ly node?

Nếu không có owner và expiry/review date, một ngoại lệ debug dễ trở thành cấu hình đặc quyền tồn tại nhiều năm.

## 12. Quan sát và điều tra một container đã tồn tại (read-only)

Trước khi quyết định sửa cấu hình, thu thập bằng chứng từ **đúng Docker daemon** và **đúng container**. Trên máy có quyền Docker, chỉ chạy những lệnh inspect nếu được phép kiểm tra workload đó.

```bash
docker context show
docker ps -a

# Thay CONTAINER_NAME bằng tên container cần kiểm tra.
docker inspect --format \
  'privileged={{.HostConfig.Privileged}}' CONTAINER_NAME

docker inspect --format \
  'network={{.HostConfig.NetworkMode}} pid={{.HostConfig.PidMode}} ipc={{.HostConfig.IpcMode}} uts={{.HostConfig.UTSMode}} cgroupns={{.HostConfig.CgroupnsMode}} userns={{.HostConfig.UsernsMode}}' \
  CONTAINER_NAME

docker inspect --format \
  'cap_add={{json .HostConfig.CapAdd}} cap_drop={{json .HostConfig.CapDrop}} security={{json .HostConfig.SecurityOpt}}' \
  CONTAINER_NAME

docker inspect --format '{{json .HostConfig.Devices}}' CONTAINER_NAME
docker inspect --format '{{json .Mounts}}' CONTAINER_NAME
```

**Diễn giải output:**

- `privileged=true` là dấu hiệu ngoại lệ cần review nghiêm ngặt.
- `NetworkMode=host`, `PidMode=host`, `IpcMode=host` chỉ ra những lớp namespace chia sẻ; các field trống có thể là mặc định.
- `Devices` là device mappings được khai báo trực tiếp; **không chỉ dựa vào mảng này** khi container có `Privileged=true`.
- `Mounts` phải được kiểm tra **Source → Destination → RW**; tìm Docker socket, host root/sys/proc/dev paths hoặc dữ liệu nhạy cảm.
- `CapAdd`, `CapDrop`, `SecurityOpt` cho biết phần cấu hình; cần kết hợp actual process capabilities, LSM policy và daemon environment.
- Trên container do Compose quản lý, so sánh với `docker compose config`; thay đổi thủ công trên runtime không tự cập nhật manifest.

**Không ghi secrets từ inspect ra log công khai.** `docker inspect` có thể chứa environment variables, mount sources, labels và những dữ liệu cấu hình nhạy cảm. Chỉ trích xuất fields cần thiết cho security review.

## 13. Troubleshooting: đừng sửa lỗi bằng privileged theo phản xạ

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý an toàn |
| --- | --- | --- |
| `Operation not permitted` khi chạy app | Thiếu capability, seccomp/LSM, UID permission hoặc syscall không phù hợp | Xác định syscall/resource, dùng quyền hẹp hoặc thay thiết kế |
| `Permission denied` trên thiết bị | Device node permissions/group, device cgroup hoặc SELinux/AppArmor | Chọn thiết bị cụ thể, kiểm tra host udev/policy, không bật privileged |
| Không tìm thấy `/dev/ttyUSB0` | Thiết bị không tồn tại trên **daemon host/VM**, sai path hoặc hotplug | Xác minh phần cứng ở đúng host, device identity, runtime support |
| Đã dùng `:r` nhưng app vẫn không hoạt động | App cần write/ioctl/driver access | Review protocol thực, không tự cấp `rwm` nếu chưa hiểu |
| `-p` không publish được cổng khi host networking | `--network=host` bỏ qua publish | Dùng bridge + `-p` hoặc thiết kế lại host networking |
| Bật `--pid=host` mà vẫn không đọc được process khác | User/ptrace permissions, proc mounts, kernel policy/LSM | Dùng host monitoring API hoặc quyền debug scoped |
| `--ipc=host` khiến app xung đột IPC | Shared keys/objects, permission hoặc cleanup scope | Cô lập IPC hoặc chia sẻ theo container cụ thể |
| `--cgroupns=host` nhưng không sửa được limits | Cgroup mount read-only hoặc thiếu capability/parent access | Không tự bật privileged; điều chỉnh resource qua Docker/host admin |
| Docker socket mount với `:ro` nhưng vẫn nguy hiểm | Socket là API endpoint, không phải file cấu hình | Bỏ socket; dùng API proxy có policy hoặc runner tách biệt |
| Container non-root không thể ghi `/tmp` | Read-only rootfs, tmpfs/mode hoặc ownership | Cấp tmpfs/writable volume đúng path, không chuyển sang root |
| `--cap-drop ALL` làm workload lỗi | App cần capability cụ thể | Đo và chỉ bổ sung đúng capability cần, review rủi ro kết hợp namespace |
| Host namespace không giống kỳ vọng trên Docker Desktop | Linux VM, tính năng opt-in, RootlessKit và phiên bản Engine | Xem đúng Docker docs của nền tảng/daemon |
| Image bị compromise nhưng không privileged | Secrets, writable bind mounts, network/API access vẫn có thể bị lợi dụng | Defense in depth; giảm quyền vẫn quan trọng |
| CI runner có quyền Docker quá rộng | CI có Docker socket/daemon credentials và PR chưa tin cậy | Runner cô lập, cấp quyền tối thiểu, tách secrets/prod |
| Compose an toàn nhưng runtime lại privileged | Override file, config interpolation hoặc thủ công chạy khác model | Xem merged `docker compose config` và `docker inspect` |

### 13.1. Quy trình điều tra theo tầng

```mermaid
flowchart TD
    A["Workload đòi quyền cao / báo lỗi"] --> B["Chọn đúng daemon/context<br/>và nhận diện container"]
    B --> C["Inspect namespace, capabilities,<br/>security profile, mounts, devices"]
    C --> D{"Quyền hiện tại có thực sự thiếu?"}
    D -->|"Không"| E["Điều tra ứng dụng, driver,<br/>filesystem, platform mismatch"]
    D -->|"Có"| F{"Có API/agent ít quyền hơn?"}
    F -->|"Có"| G["Tách quyền sang service<br/>chuyên trách hoặc bỏ nhu cầu"]
    F -->|"Không"| H["Cấp quyền hẹp nhất có thể,<br/>review và test"]
    H --> I["Audit, monitoring,<br/>expiry và rollback"]
    E --> I
    G --> I
```

**Không thử chứng minh lỗi bằng cách thao tác lên host process, block device, network firewall hoặc Docker socket**. Phần lớn câu hỏi có thể trả lời từ config/inspect, vendor docs và thử nghiệm chức năng trên môi trường được cô lập.

## 14. Docker Engine rootful, rootless và Docker Desktop: giới hạn kết luận

| Môi trường | Điều có thể thay đổi | Cách hiểu đúng |
| --- | --- | --- |
| Docker Engine rootful Linux | Daemon có quyền root, container dùng host Linux kernel | `--privileged`, Docker socket và host devices là ngoại lệ rất nhạy cảm |
| Rootful + `userns-remap` | Root trong container được ánh xạ sang UID/GID không đặc quyền trên host | `--userns=host` có thể vô hiệu một phần bảo vệ của container riêng đó |
| Docker Rootless mode | Daemon và containers chạy trong user namespace của user không root | Quyền kernel/device bị giới hạn theo host user, nhưng vẫn có nguy cơ tác động dữ liệu/tài nguyên của user |
| Docker Desktop macOS/Windows | Linux containers chạy trong Linux VM/WSL/backend | “Host network/host devices” phải hiểu theo abstraction và tính năng của Desktop, không mặc định là kernel/thiết bị hệ điều hành vật lý |
| Remote Docker context | CLI ở laptop, daemon trên máy khác | `--device` và bind host paths tham chiếu daemon host, không phải laptop |
| Orchestrator/managed platform | Admission policies, security contexts và device plugins riêng | Review cơ chế tương ứng của platform, không suy mọi field Compose đều được hỗ trợ |

**Rootless không phải câu trả lời duy nhất cho security.** Nó giảm blast radius trong một số trường hợp, nhưng không thay thế việc đánh giá image, network, devices, secrets, volumes và kiểm soát quyền Docker API.

Khi viết tài liệu vận hành, ghi rõ **Docker Engine version, rootful/rootless, cgroup version, host OS, Docker Desktop backend và các security options đã bật**. Cùng một flag có thể có hành vi thực tế khác trên các runtime.

## 15. Checklist security review trước khi phê duyệt container

| Câu hỏi cần trả lời | Tiêu chí an toàn mong muốn |
| --- | --- |
| Có `privileged: true` hoặc `--privileged` không? | Mặc định **không**; ngoại lệ có owner/approval/expiry |
| Có host network/PID/IPC/UTS/cgroup/user namespace không? | Chỉ chia sẻ namespace thực sự cần, có threat model |
| Có host devices không? | Danh sách device cụ thể, quyền r/w/m tối thiểu và quản trị driver |
| Có Docker socket không? | **Không mount vào ứng dụng thường**; quyền daemon tách riêng |
| Có bind mounts nhạy cảm không? | Source được kiểm kê, không mount host root/sys/proc/dev không cần thiết |
| Container chạy UID nào? | Non-root khi khả thi; quyền trên host mounts được kiểm soát |
| Capabilities đã review chưa? | Drop không cần, không cấp SYS_ADMIN/NET_ADMIN/SYS_PTRACE theo quán tính |
| Seccomp/AppArmor/SELinux có bị tắt không? | Giữ default profile/label nếu không có lý do đã được kiểm chứng |
| Root filesystem có thể read-only không? | Dùng `read_only` và writable paths hẹp phù hợp ứng dụng |
| Network exposure có tối thiểu không? | User-defined networks, ports cần thiết, policy/auth/TLS |
| Memory/PIDs/CPU có được kiểm soát không? | Resource budgets có kiểm thử, không làm service bị OOM khi harden |
| Đã xem Compose model cuối chưa? | `docker compose config` được review, không tin blind overrides |
| Đã kiểm tra container thực tế chưa? | `docker inspect` không mâu thuẫn manifest |
| Có CI và image source đáng tin không? | Scan/SBOM/provenance, không cấp secrets/daemon cho PR chưa tin |
| Có kế hoạch thu hồi quyền và giám sát không? | Audit logs, owner, thời hạn, escalation/rollback rõ ràng |

### 15.1. Mẫu câu hỏi phê duyệt ngoại lệ

Một change request ngắn nhưng đủ bằng chứng nên trả lời:

1. Workload cần **chính xác syscall, capability, namespace hoặc device** nào?
2. Vì sao khả năng đó không thể cung cấp qua service/API ít quyền hơn?
3. Container có đang chạy code từ nguồn chưa tin cậy, có secrets hoặc kết nối tới workloads nhạy cảm không?
4. Host nào chịu ảnh hưởng; tác động tới tenant khác nếu process bị compromise là gì?
5. Thử nghiệm giới hạn quyền đã chạy trong môi trường nào, với kết quả gì?
6. Ai chịu trách nhiệm review lại quyền đó và khi nào sẽ gỡ bỏ?

Nếu không trả lời được những câu này, không nên coi `--privileged` là cách “khắc phục lỗi chạy container” hợp lý.

## 16. Bài tập vận dụng và câu hỏi tự đánh giá

### 16.1. Bài tập an toàn

1. Lập bảng so sánh default Docker container và container `--privileged` về capabilities, seccomp, AppArmor/SELinux, host devices và `/sys`, **chỉ dựa vào tài liệu**, không chạy privileged.
2. Xem một Compose manifest mẫu và tìm các trường `privileged`, `pid`, `network_mode`, `ipc`, `devices`, `volumes` và `security_opt`.
3. Chạy bài lab ở mục 9, so sánh `id`, `CapEff`, `NoNewPrivs`, mounts và network của container mặc định với hardened.
4. Xác minh `--read-only` chặn tạo file ở `/etc` trong khi tmpfs `/tmp` vẫn ghi được, rồi dọn đúng hai container/network lab.
5. Giải thích vì sao `--network=host` làm `-p` mất tác dụng và tại sao nó **không tự cấp host root**.
6. Giả sử một app cần USB serial: thiết kế phương án host gateway có API hẹp so với truyền `/dev/ttyUSB0` trực tiếp. So sánh auditability và blast radius.
7. Viết security review cho CI job cần build image, phân biệt mount Docker socket với rootless/isolated builder; đề xuất tách secrets và source code chưa tin cậy.
8. Tạo Compose manifest của worker non-root với `cap_drop: [ALL]`, `read_only`, tmpfs và memory/PIDs limit; dùng `docker compose config` kiểm tra trước khi up.
9. Đánh giá một ngoại lệ giả định `--pid=host` cho monitoring: xác định thông tin gì thực sự cần, đề xuất metrics API thay thế.
10. Vẽ threat model của container vừa có Docker socket vừa có writable host bind mount; liệt kê cách cắt giảm quyền mà **không thử thao tác với socket hoặc host file**.

### 16.2. Câu hỏi suy luận

1. Vì sao container thông thường chạy root UID 0 vẫn không tương đương root không giới hạn trên host?
2. `--privileged` mở rộng những lớp bảo vệ nào ngoài Linux capabilities?
3. Vì sao `no-new-privileges` không giải quyết rủi ro của một container đã có quyền Docker socket?
4. `--network=host` có tự cấp `NET_ADMIN` hoặc `SYS_ADMIN` không? Tổ hợp với `NET_ADMIN` có gì khác?
5. `--pid=host` có tự cho phép đọc memory và gửi SIGKILL tới mọi process trên host không? Vì sao?
6. `--ipc=host` ảnh hưởng tài nguyên nào và tại sao permission checks vẫn quan trọng?
7. `--userns=host` cần được xem xét thế nào trên daemon đã bật userns-remap?
8. `--device=/dev/ttyUSB0:...:r` có luôn vô hại không? Tại sao read cũng có thể lộ dữ liệu?
9. Khi nào `--device-cgroup-rule` nguy hiểm hơn việc chỉ định một device cụ thể?
10. Vì sao mount `/var/run/docker.sock` với `:ro` **không làm Docker API read-only**?
11. `read_only: true` có làm writable bind mounts trở thành read-only không?
12. Vì sao một Compose file trong PR có `privileged`/`devices` phải được review như code có khả năng thay đổi quyền host?
13. Rootless Docker và userns-remap khác nhau cơ bản ở quyền của Docker daemon như thế nào?
14. Docker Desktop dùng Linux VM có làm mọi kết luận từ Linux host networking áp dụng nguyên vẹn lên Windows/macOS không?
15. Nếu app báo `Operation not permitted`, bạn sẽ kiểm tra những lớp nào trước khi cân nhắc cấp capability?
16. Vì sao khả năng bảo mật phải được đánh giá trên **tổ hợp các quyền và tài nguyên tiếp cận được**, không dựa vào một flag đơn lẻ?

## 17. Tổng kết: nguyên tắc least privilege cho Docker

| Quyết định | Mặc định nên chọn | Chỉ mở rộng khi |
| --- | --- | --- |
| Privilege | **Không privileged** | Nhu cầu đặc biệt có review/owner/expiry và không có thay thế phù hợp |
| Process user | Non-root khi khả thi | Cần quyền được chứng minh, không “root cho dễ” |
| Capabilities | Drop các capability không cần, tránh quyền rất rộng | Có bằng chứng syscall/chức năng cụ thể |
| Namespaces | Container namespaces riêng | Một namespace phải dùng chung và đã đánh giá rủi ro |
| Devices | Không cấp host devices | Chỉ device/path/permission được phê duyệt |
| Docker socket | Không mount vào ứng dụng | Quản trị daemon được tách và kiểm soát ở kênh khác |
| Filesystem | Read-only rootfs, writable paths hẹp | App có yêu cầu ghi được xác định rõ |
| Network | User-defined bridge, chỉ publish ports cần | Có lý do kỹ thuật chính đáng cho host networking |
| Seccomp/LSM | Giữ profiles mặc định/đã harden | Custom policy tối thiểu được kiểm thử |
| Monitoring | Inspect/logs/metrics từ kênh được phép | Host-level agent được thiết kế và phê duyệt riêng |

**Kết luận:** `--privileged`, chia sẻ host namespace và gắn thiết bị không phải “tùy chọn tăng tương thích” vô hại; chúng điều chỉnh các **ranh giới tin cậy** của container. Cách vận hành bền vững là **bắt đầu từ mặc định, chứng minh nhu cầu, cấp quyền hẹp nhất, kiểm tra runtime thực tế và thu hồi ngoại lệ khi không còn cần**.

## Tài liệu tham khảo

- [Docker CLI — docker container run: privileged và devices](https://docs.docker.com/reference/cli/docker/container/run/): danh sách hiệu lực `--privileged`, capabilities, seccomp/AppArmor/SELinux, `--device` và device cgroup rules.
- [Docker Docs — Running containers](https://docs.docker.com/engine/containers/run/): cấu hình capabilities, runtime privilege và devices.
- [Docker Docs — Host network driver](https://docs.docker.com/engine/network/drivers/host/): `--network=host`, cổng publish bị bỏ qua, giới hạn Docker Desktop.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): các lớp security và cơ chế isolation.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): default seccomp và nguyên tắc không tắt tùy tiện.
- [Docker Docs — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): chính sách AppArmor và liên hệ privileged.
- [Docker Docs — User namespace remapping](https://docs.docker.com/engine/security/userns-remap/): root UID remap và `userns=host`.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): chạy daemon/containers không root và giới hạn.
- [Docker Docs — Protect Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): quản trị quyền truy cập Docker API/daemon.
- [Docker Compose — Trust model](https://docs.docker.com/compose/trust-model/): nguy cơ khi chạy Compose files từ nguồn không tin cậy.
- [Docker Compose — Container specification](https://docs.docker.com/reference/compose-file/container-spec/): `privileged`, `devices`, `pid`, `ipc`, `cap_drop` và `security_opt`.
- [Docker Compose — Services specification](https://docs.docker.com/reference/compose-file/services/): service model, network mode và các quyền cần review.
