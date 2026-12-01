# Ranh giới cách ly container và phần nhân hệ điều hành dùng chung

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích vì sao **Linux containers trên cùng một Docker Engine thường chia sẻ cùng Linux kernel**, thay vì mỗi container tự khởi động một hệ điều hành khách đầy đủ như máy ảo truyền thống.
- Phân biệt **cách ly tầm nhìn/tên tài nguyên bằng namespaces**, **giới hạn tài nguyên bằng cgroups** và **giảm quyền hệ thống bằng capabilities, seccomp, AppArmor/SELinux**.
- Mô tả vai trò của các namespace quan trọng: PID, network, mount, IPC, UTS, user và cgroup; hiểu không phải tất cả đều được bật hoặc cấu hình giống nhau trong mọi môi trường.
- Nhận diện các đường làm suy yếu ranh giới: `--privileged`, `--pid=host`, `--network=host`, `--ipc=host`, bind mount nhạy cảm, chia sẻ device và cấp quyền truy cập Docker daemon/socket.
- Giải thích khác biệt giữa **process chạy bằng root trong container**, **user namespace remapping**, **Rootless Docker** và quyền root thực trên host.
- Đọc được bằng chứng runtime bằng `docker info`, `docker inspect`, `/proc/self/ns`, `/proc/self/uid_map` và `/proc/<pid>/status`, tránh suy luận từ tên image hoặc cấu hình YAML đơn thuần.
- Xây một ứng dụng HTTP nhỏ chạy với **non-root, read-only root filesystem, cap-drop, no-new-privileges, giới hạn process/bộ nhớ và host loopback port** rồi kiểm tra hành vi có kiểm soát.
- Phân tích threat model cho môi trường phát triển, production, CI và workload từ bên thứ ba; lựa chọn lúc nào cần một lớp cách ly mạnh hơn như VM/microVM.
- Biết rằng hardening và scan image **không thay thế** việc cập nhật kernel/daemon, kiểm soát Docker API, quản trị quyền và giám sát hạ tầng.

## 1. Vì sao container nhẹ hơn VM nhưng không phải VM?

Trong mô hình **Linux containers thông thường**, nhiều container có thể dùng chung kernel của hệ điều hành nơi Docker Engine thực thi. Mỗi container có những góc nhìn riêng về process, mạng, mount và một số tài nguyên hệ thống, nhưng các system call cuối cùng vẫn được xử lý bởi **một kernel chung**.

~~~mermaid
flowchart TB
    subgraph Host["Linux host hoặc Linux VM chạy Docker Engine"]
        subgraph A["Container A"]
            A1["Process API"]
            A2["Filesystem view / namespaces"]
        end
        subgraph B["Container B"]
            B1["Worker processes"]
            B2["Filesystem view / namespaces"]
        end
        subgraph C["Container C"]
            C1["Database process"]
            C2["Filesystem view / namespaces"]
        end
        K["Một Linux kernel chung<br/>syscalls, scheduler, memory, network, VFS"]
        A1 --> K
        B1 --> K
        C1 --> K
    end
~~~

Trong khi đó, mô hình VM truyền thống thường có mỗi VM một **guest kernel** được cách ly bằng hypervisor:

~~~text
VM A: app + guest OS/kernel ──┐
                             ├─ Hypervisor ── physical hardware
VM B: app + guest OS/kernel ──┘

Container A: app ────────────┐
                             ├─ Cùng một Linux kernel ── hardware/VM
Container B: app ────────────┘
~~~

Đây là sự khác nhau về kiến trúc, **không phải kết luận mọi container đều không an toàn**. Linux container có nhiều cơ chế isolation thực, nhưng kernel chung tạo ra **một miền lỗi và bề mặt tấn công cùng tồn tại**.

### Bảng so sánh ở mức cần nhớ

| Tiêu chí | Linux container truyền thống | VM truyền thống |
| --- | --- | --- |
| Kernel cho workload | Dùng kernel của host/VM chạy container. | Thường có guest kernel riêng trong mỗi VM. |
| System calls | Đi vào kernel chung sau các lớp kiểm soát. | Đi vào guest kernel; hypervisor tách khỏi host/VM khác. |
| Cách ly process/mạng | Linux namespaces, quyền, network stack. | Guest OS và hypervisor/virtual devices. |
| Giới hạn CPU/RAM | Cgroups và giới hạn runtime tương ứng. | Hypervisor và chính sách tài nguyên VM. |
| Khởi động, kích thước | Thường nhẹ, không boot toàn bộ guest OS. | Thường có chi phí boot/guest OS cao hơn. |
| Khi kernel có lỗ hổng nghiêm trọng | Có thể ảnh hưởng nhiều container dùng kernel đó. | Ranh giới khác; rủi ro chuyển thành guest/hypervisor escape tùy lỗ hổng. |

**Không tuyệt đối hóa:** VM vẫn có lỗ hổng hypervisor và cấu hình chia sẻ host; container vẫn có những ranh giới kernel được thực thi hiệu quả. Chọn mức cách ly phải dựa trên threat model, quyền và mức độ không tin cậy của workload.

## 2. “Host” là máy nào? Docker Engine local, remote hay Docker Desktop?

Để hiểu **kernel chung**, trước tiên xác định **Docker daemon đang chạy ở đâu**.

| Môi trường | Kernel mà Linux containers sử dụng | Điều cần tránh suy luận |
| --- | --- | --- |
| Docker Engine native trên Linux | Kernel Linux của host chạy daemon. | Không có guest kernel riêng cho từng container. |
| Docker Desktop trên macOS | Kernel Linux bên trong VM do Docker Desktop quản lý. | Không phải kernel Darwin/macOS của laptop. |
| Docker Desktop trên Windows chạy Linux containers | Kernel Linux của backend/VM/WSL2 tương ứng. | Không phải Windows NT kernel của host Windows. |
| Docker Desktop trên Linux | Kernel Linux của VM Desktop, tách khỏi Engine Linux cài độc lập nếu có. | Không tự đồng nhất với kernel của host Linux native. |
| Docker CLI trên laptop điều khiển remote Engine | Kernel của **host remote** chạy daemon/container. | Lệnh trên laptop không chuyển container sang kernel laptop. |
| Windows containers ở Windows runtime | Cơ chế cách ly và host/guest Windows kernel theo isolation mode được chọn. | Không lấy nguyên semantics Linux namespaces/seccomp để áp cho Windows containers. |

### Kiểm tra đúng Engine

~~~bash
docker context show
docker version
docker info --format 'Engine={{.Name}} OS={{.OSType}} Kernel={{.KernelVersion}}'
~~~

Khi `OSType=linux`, các bước Linux trong bài có ý nghĩa với kernel mà Docker Engine này dùng. Nếu dùng Docker Desktop trên macOS/Windows, `uname -r` **trong container** thường cho phiên bản kernel Linux của VM, không phải phiên bản kernel của OS laptop.

**Docker Desktop tạo thêm ranh giới VM giữa Linux containers và host OS**. Nó không làm các Linux containers trong cùng môi trường Desktop tự có kernel riêng mỗi container. Các tính năng bảo vệ bổ sung như Enhanced Container Isolation, nếu có và được bật, có thể thay đổi user namespace và những ràng buộc khác; cần kiểm tra cấu hình/phiên bản thực tế.

## 3. Mô hình phòng thủ nhiều lớp

Linux container isolation không phụ thuộc vào một cờ duy nhất. Cần đặt các cơ chế đúng chức năng:

~~~mermaid
flowchart LR
    U["Ứng dụng và image"] --> P["User/permissions<br/>least privilege"]
    P --> NS["Namespaces<br/>tầm nhìn tài nguyên"]
    NS --> CAP["Capabilities<br/>giảm đặc quyền"]
    CAP --> SC["Seccomp + LSM<br/>giới hạn hành vi"]
    SC --> CG["Cgroups<br/>tài nguyên"]
    CG --> K["Linux kernel dùng chung"]
~~~

Sơ đồ là mô hình **các lớp kiểm soát phối hợp**, không phải mọi syscall thực tế đi qua từng lớp theo thứ tự này.

| Cơ chế | Mục đích chủ đạo | Không tự bảo đảm điều gì? |
| --- | --- | --- |
| **Namespaces** | Tách góc nhìn tới PID, network, mount, IPC, hostname... | Không cấp riêng một kernel hoặc chặn mọi lỗ hổng kernel. |
| **Cgroups** | Giới hạn/ghi nhận mức dùng CPU, RAM, PIDs, I/O theo hỗ trợ. | Không phải cơ chế phân quyền tệp/socket; không xóa mọi khả năng DoS. |
| **Unix user/file permissions** | Xác định UID/GID có quyền thao tác gì. | Không cô lập kernel; root trong container cần xét userns/capabilities/mount. |
| **Linux capabilities** | Chia nhỏ một số quyền đặc biệt của root. | Không thay thế namespaces hoặc tất cả chính sách syscall. |
| **Seccomp** | Lọc một số Linux system calls theo profile. | Không tự kiểm soát mọi tham số cấp cao hoặc logic nghiệp vụ. |
| **AppArmor/SELinux** | Chính sách Mandatory Access Control theo LSM. | Không tự làm dependency/image an toàn hoặc áp dụng giống nhau mọi distro. |
| **Read-only filesystem** | Hạn chế ghi lên root filesystem container. | Không làm volume/bind mount khác tự read-only. |
| **Non-root + no-new-privileges** | Giảm quyền ứng dụng và đường tăng quyền khi exec. | Không xóa các quyền đã cấp trước đó hoặc khắc phục kernel CVE. |
| **VM/microVM/hypervisor** | Cung cấp một ranh giới kernel/virtualization bổ sung. | Không thay thế quản lý secrets, registry, mạng và vá lỗ hổng. |

**Tư duy đúng:** Hãy dùng nhiều lớp tương hỗ (defense-in-depth), đo khả năng thực tế rồi điều chỉnh theo ứng dụng. Không coi việc bật một lớp bảo vệ là “container đã an toàn tuyệt đối”.

## 4. Linux namespaces: một khái niệm, nhiều loại ranh giới

Namespace khiến một process nhìn thấy **một tập tài nguyên hoặc định danh được tách ra**. Docker thường tạo một số namespace riêng cho container Linux mặc định, nhưng chế độ daemon, user namespace, cgroup namespace và các cờ chia sẻ có thể thay đổi kết quả.

| Loại namespace | Những gì chủ yếu được tách | Cách liên hệ với Docker |
| --- | --- | --- |
| **PID** | Danh sách PID/process được nhìn thấy và định danh PID. | `--pid`/Compose `pid`; PID 1 bên trong không nhất thiết là PID host. |
| **Network** | Interfaces, routing, sockets, firewall/network stack trong namespace. | `--network`/Compose `network_mode`; container loopback riêng. |
| **Mount** | Tập mount points và cách process nhìn filesystem tree. | Image layers, bind mounts, volumes, `--mount`. |
| **IPC** | Một số tài nguyên IPC như System V và POSIX shared memory theo cơ chế namespace. | `--ipc`/Compose `ipc`; `/dev/shm`. |
| **UTS** | Hostname/domain name nhìn từ process. | `--hostname` hoặc Compose `hostname`. |
| **User** | Ánh xạ UID/GID và tập quyền trong phạm vi namespace. | `userns-remap`, Rootless mode, `userns_mode`; không mặc định giống nhau. |
| **Cgroup** | Góc nhìn đường dẫn/hierarchy cgroup. | Cgroup namespace riêng hay shared tùy Engine/runtime. |
| **Time** | Một phần clock namespace với kernel hỗ trợ. | Không giả định mọi Docker Engine mặc định tạo time namespace riêng. |

### Cần hiểu giới hạn của namespace

- **PID namespace** không có nghĩa process thoát khỏi kernel scheduler chung.
- **Network namespace** không có nghĩa hết mọi khả năng kết nối; Docker có thể nối container vào bridge network và publish host port.
- **Mount namespace** không có nghĩa dữ liệu host không bao giờ xuất hiện: bind mount có thể chủ động đưa thư mục host vào container.
- **User namespace** nếu không bật remap phù hợp sẽ có ánh xạ khác với trường hợp bật; đừng suy từ `id` một mình.
- **Cgroup namespace** không phải bản thân resource limit; cgroups được thực thi theo hierarchy/constraints.

## 5. PID namespace: “PID 1” của container không phải tiến trình khởi tạo host

Ví dụ trên Linux host:

~~~text
Host process list:
  host PID 1      systemd / init
  host PID 5294   docker container runtime/process
  host PID 5410   app process

Trong container:
  PID 1           app process
~~~

Các số chỉ để minh họa. Một process có thể có **PID khác nhau trong những PID namespace lồng nhau**.

### Lợi ích

- Một process bên trong container bình thường không được tự nhìn thấy toàn bộ process list của host.
- Kết hợp quyền Linux, ranh giới này hạn chế một số thao tác quan sát/điều khiển process không thuộc container.
- Process chính PID 1 giúp Docker quản lý vòng đời container.

### Giới hạn

PID 1 trong container **vẫn dùng kernel chung** và có quy tắc signal/child reaping đặc biệt. Nếu bật `--pid=host`, container có thể dùng chung PID namespace với host (khi runtime hỗ trợ/cho phép), làm giảm tầm cô lập. Khả năng đọc/chỉnh sửa process host vẫn chịu kiểm tra quyền khác như UID, capabilities, ptrace restrictions và LSM; **không suy rằng chỉ `--pid=host` là có mọi đặc quyền**.

**Không chạy `--pid=host` như bước khám phá tùy tiện trên production.** Bài lab sẽ xem namespace mặc định từ `/proc`, không phá ranh giới để “thử xem”.

## 6. Network namespace: localhost thuộc về ai?

Một container trên bridge network thường có:

- Loopback `lo`/`127.0.0.1` của **riêng namespace**.
- Network interface và địa chỉ được Docker cấp.
- Route tới những mạng mà Docker cho phép.
- DNS nội bộ/host settings tùy network.

~~~text
Host: localhost:18095
      |
      | Docker port publish
      v
Container A: 0.0.0.0:8080
      |
      X localhost của Container B không chỉ về Container A

Container B -> tên service/IP của Container A trên network chung
~~~

**Cùng kernel không có nghĩa cùng network namespace.** Một container không thể dùng `localhost` để tự kết nối sang app ở container khác nếu không có cơ chế chia sẻ network namespace có chủ đích.

### Những lựa chọn ảnh hưởng cách ly

| Cấu hình | Hành vi chính | Đánh giá bảo mật |
| --- | --- | --- |
| User-defined bridge | Các container cùng network có thể giao tiếp theo policy. | Nên phân đoạn frontend/backend khi cần. |
| `--network none` | Không có đường mạng bên ngoài được Docker cấu hình theo kiểu thông thường; vẫn có loopback. | Hữu ích cho batch/offline job, không cô lập mount/kernel. |
| `--network host` | Chia sẻ host network stack trong môi trường hỗ trợ. | Giảm ranh giới networking, cần lý do rõ. |
| `-p 127.0.0.1:HOST:CONTAINER` | Publish port vào host IPv4 loopback. | Thu hẹp bề mặt host port; không thay thế firewall/Engine version. |
| `-p HOST:CONTAINER` | Thường publish trên nhiều hoặc mọi host interfaces theo mặc định. | Có thể mở dịch vụ ra mạng ngoài nếu không kiểm soát. |

Docker Desktop host networking có các điều kiện/hạn chế khác Linux native. Không suy luận rằng `--network host` trên Desktop tương đương có quyền điều khiển toàn bộ network stack của macOS/Windows host.

## 7. Mount namespace: container thấy filesystem nào?

Docker tạo góc nhìn filesystem từ image layers, writable layer và các mount được chỉ định. **Cách nhìn khác nhau** không đồng nghĩa phần cứng hoặc file host hoàn toàn tách biệt.

~~~text
Container filesystem view
  /
  ├── /app             (image + writable layer, tùy read-only)
  ├── /data            (named volume, nếu cấu hình)
  ├── /host-workspace  (bind mount từ host, nếu cấu hình)
  ├── /proc            (procfs với namespace/masks/policies)
  └── /dev/shm         (shared-memory tmpfs trong chế độ phù hợp)
~~~

**Đường phá vỡ giả định phổ biến:** Bind-mount một thư mục nhạy cảm của host với quyền ghi vào container. Khi đó process có quyền tương ứng có thể thay đổi dữ liệu qua mount, kể cả khi image tự thân không có file đó.

### Read-only root filesystem có ý nghĩa gì?

~~~bash
docker run --rm --read-only alpine:3.21 sh -c 'echo "rootfs configured read-only"'
~~~

`--read-only` khiến root filesystem của container được mount read-only theo cơ chế runtime. Nhưng:

- Named volumes/bind mounts có thể **vẫn writable**, trừ khi cấu hình read-only riêng.
- `/dev/shm` hoặc tmpfs khác có thể là mount riêng có thể ghi.
- Ứng dụng cần vùng tạm có thể sử dụng `--tmpfs /tmp:...` với quota và quyền phù hợp.
- Read-only không có nghĩa container không thể gửi request mạng hoặc ghi ra database.

Không dùng mount trực tiếp `/var/run/docker.sock`, root filesystem host, khóa SSH hoặc cloud credentials vào container không tin cậy để “debug nhanh”.

## 8. IPC, UTS, cgroup namespace và lý do không chia sẻ tùy tiện

### IPC

IPC namespace ảnh hưởng các dạng IPC được namespaced. Với container Linux mặc định, Docker thường cấp vùng `/dev/shm` có quota riêng, thay đổi bằng `--shm-size` trong chế độ phù hợp.

`--ipc=host` chia sẻ IPC namespace host và làm giảm ranh giới trong môi trường hỗ trợ. Nếu một ứng dụng cần shared-memory giữa hai process, phải xác định chúng có thực sự cần chia sẻ **IPC namespace** hay có thể giao tiếp qua TCP/Unix sockets, queue hoặc một cơ chế ít quyền hơn.

### UTS

Đặt hostname cho container:

~~~bash
docker run --rm --hostname isolated-demo alpine:3.21 hostname
~~~

Kết quả dự kiến là `isolated-demo`. Tên này chỉ minh họa UTS namespace, **không phải bằng chứng host đã được cô lập khỏi mọi khả năng truy cập**.

### Cgroup namespace

Cgroup namespace ảnh hưởng **góc nhìn** về cgroup paths/hierarchy. Nó không tự tạo CPU/memory/PID limits. Muốn giới hạn tài nguyên cần các thiết lập thực tế ở cgroups/host runtime, chẳng hạn `--memory` và `--pids-limit`.

### Nguyên tắc

Không bật chia sẻ namespace như `--pid=host`, `--ipc=host` hay `--network=host` chỉ vì một script muốn nhìn một tài nguyên khác. Mỗi ngoại lệ cần threat model, quyền, lý do kỹ thuật và kiểm chứng trên backend thực.

## 9. Cgroups: tránh cạnh tranh tài nguyên, không phải hàng rào quyền truy cập

Cgroups cho phép kernel thống kê/giới hạn tài nguyên cho các nhóm process:

| Tài nguyên | Cờ Docker tiêu biểu | Mục đích |
| --- | --- | --- |
| Memory | `--memory=128m` | Ràng buộc mức sử dụng memory theo cơ chế cgroup/daemon hỗ trợ. |
| CPU | `--cpus=0.5` | Giới hạn lượng CPU theo quota/bandwidth policy. |
| PIDs | `--pids-limit=64` | Giới hạn số task/process/thread theo cơ chế kernel phù hợp. |
| Block I/O | Các lựa chọn `--device-read-bps`, `--blkio-weight`... | Điều tiết I/O tùy driver/kernel và khả năng runtime. |

**Cgroups không phải một user/permission namespace.** Một process có RAM nhỏ vẫn có thể truy cập socket/mount mà nó đã được cấp quyền. Ngược lại, tài nguyên hạn chế giúp giảm một số dạng ảnh hưởng tới workload khác khi một process lỗi hoặc bị lạm dụng.

### Không phải bảo đảm chống mọi DoS

- Host kernel vẫn phải xử lý nhiều system calls từ các container.
- Các giới hạn có thể phụ thuộc cgroup v1/v2, rootless mode, systemd delegation và Docker Desktop VM.
- Giới hạn quá nhỏ có thể khiến ứng dụng bị OOM hoặc không khởi động.
- Một container bị khóa chặt CPU/RAM vẫn có thể tạo tải cho dependency bên ngoài nếu network cho phép.

Vì vậy cgroups là một lớp **resource governance**, không thay thế phân đoạn mạng, giới hạn API, user permissions hay cập nhật kernel.

## 10. Root trong container có phải root của host?

Câu trả lời phụ thuộc **user namespace mapping, capabilities, daemon mode và tài nguyên được mount/cho phép**.

~~~bash
docker run --rm alpine:3.21 id
~~~

Ví dụ thường gặp:

~~~text
uid=0(root) gid=0(root) groups=0(root),...
~~~

Điều này cho biết process có UID 0 **trong góc nhìn container**. Nó **không tự chứng minh** process đang có mọi đặc quyền của host root. Docker thường khởi chạy container với tập capabilities bị giảm và chịu các lớp namespace/seccomp/LSM.

**Tuy nhiên, không được kết luận root trong container luôn vô hại.**

- Với một rootful Engine không dùng user namespace remap, UID 0 của container có thể tương ứng UID 0 ở host đối với các file/bind mounts, dù các năng lực kernel bị hạn chế.
- Nếu mount một đường dẫn nhạy cảm của host và cấp quyền ghi, root trong container có thể thay đổi dữ liệu host theo quyền được áp dụng.
- Nếu có quyền điều khiển Docker daemon/rootful socket, một process có thể yêu cầu daemon tạo những container/mount nguy hiểm.
- Nếu tồn tại lỗ hổng kernel/runtime đủ nghiêm trọng, ranh giới container có thể bị vượt qua.

**Best practice:** Chạy process ứng dụng bằng user không đặc quyền, cấp đúng quyền tệp, tránh mount nhạy cảm và xem quyền Docker API như quyền hạ tầng mức cao.

## 11. UID/GID mapping và user namespace

**User namespace** cho phép ánh xạ UID/GID nhìn thấy trong container sang các giá trị khác ở phía host/VM.

Ví dụ minh họa:

~~~text
Trong container: UID 0 (root)
    -> user namespace mapping
Trên Linux host: UID 100000 (user không đặc quyền)
~~~

Khi root được ánh xạ tới một UID không đặc quyền ở host, nhiều thao tác lên tài nguyên host bị giới hạn hơn so với ánh xạ trực tiếp. Nhưng mapping phải phù hợp với volume/bind mount ownership và các chính sách quyền khác.

### Đọc user namespace mapping

~~~bash
docker run --rm alpine:3.21 sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
~~~

Một kết quả kiểu:

~~~text
         0          0 4294967295
~~~

thường gợi ý identity mapping rộng trong trường hợp không dùng user namespace remap riêng. Một kết quả với container UID 0 ánh xạ tới một range UID khác gợi ý remapping. **Đừng hardcode một output làm chuẩn cho mọi Engine/VM**, vì rootless, ECI, host settings và kernel có thể tạo mapping khác.

`/proc/self/uid_map` giúp quan sát mapping nhưng không thể tự kết luận toàn bộ security posture. Phải xét daemon identity, capabilities, mounts và Docker API access.

## 12. `userns-remap` và Rootless Docker là hai lựa chọn khác nhau

| Cơ chế | Daemon Docker | Container UID mapping | Điểm cần lưu ý |
| --- | --- | --- | --- |
| Rootful mặc định, không remap | Docker daemon thường chạy với root. | Có thể identity mapping rộng, container root gắn UID 0 host ở một số tài nguyên. | Giảm quyền app/capabilities và bảo vệ socket rất quan trọng. |
| **`userns-remap`** | Daemon **vẫn chạy root**. | Container root thường ánh xạ tới subordinate UID/GID không đặc quyền trên host. | Hạn chế một số rủi ro container UID 0; quản lý ownership bind mount phức tạp hơn. |
| **Rootless mode** | Daemon và container chạy trong user namespace mà **không cần daemon root**. | UID/GID mapping theo cơ chế rootless. | Giảm quyền daemon, nhưng networking, cgroups, storage driver có các điều kiện/giới hạn riêng. |
| Docker Desktop + Enhanced Container Isolation (khi bật) | Daemon trong Linux VM và runtime bảo vệ theo chế độ Desktop. | Các container dùng user namespace được phân tách theo tính năng. | Có thêm chính sách/giới hạn; không mặc định có trên mọi Desktop/account/backend. |

**Không coi userns-remap tương đương rootless.** Sự khác biệt trọng tâm là **quyền của Docker daemon**, không chỉ việc UID 0 của app được ánh xạ.

### Khi nào cần cân nhắc?

- Host multi-user hoặc CI runner có workload khác mức tin cậy.
- Ứng dụng cần tránh mapping root trực tiếp ra host files.
- Có chính sách giảm đặc quyền Docker daemon.
- Có môi trường Desktop được quản trị và dùng isolation policy nâng cao.

**Không bật thử trên daemon đang vận hành để làm lab.** Thay đổi user namespace/rootless có thể ảnh hưởng image store, bind mount ownership, network, cgroup delegation và khả năng chạy workload. Phần này được **quan sát** và thiết kế ở cấp host bởi người có quyền, không sửa daemon của người dùng trong bài.

## 13. Linux capabilities: “root” được chia thành các quyền nhỏ

Linux capabilities chia một số quyền đặc biệt của root thành các khả năng riêng như:

- `CAP_NET_BIND_SERVICE`: bind một số cổng đặc quyền theo cấu hình kernel.
- `CAP_NET_RAW`: sử dụng một số raw/network packet operations.
- `CAP_CHOWN`: thay đổi ownership file theo giới hạn.
- `CAP_SYS_PTRACE`: một số thao tác quan sát/điều khiển process.
- `CAP_SYS_ADMIN`: tập quyền rất rộng; phải được xem là quyền nhạy cảm.

Docker rootful thông thường **không cấp toàn bộ capabilities** cho container ngay cả khi process có UID 0. Docker cho phép điều chỉnh:

~~~bash
# Minh họa CLI: bỏ toàn bộ capabilities bổ sung được cấp.
docker run --rm --cap-drop ALL alpine:3.21 sh -c 'grep -E "^(CapEff|CapBnd):" /proc/self/status'
~~~

Với workload chỉ đọc file và phục vụ TCP cổng cao, có thể không cần thêm capability nào.

### Nguyên tắc tăng quyền tối thiểu

Nếu ứng dụng có yêu cầu đặc biệt, hãy xác định capability cụ thể, đánh giá rủi ro và chỉ `--cap-add` những gì thực sự cần. **Không nhảy thẳng sang `--privileged`** chỉ để một binary chạy được.

**Giới hạn:** `--cap-drop ALL` không loại bỏ mọi syscall, không cô lập mạng và không vá lỗ hổng kernel. Nó giảm một tập đặc quyền kernel mà process có thể dùng.

## 14. Seccomp: thu hẹp tập system calls

**Seccomp** là cơ chế trong Linux kernel có thể lọc system calls của process theo policy. Docker cung cấp default seccomp profile khi hỗ trợ và được cấu hình dùng, nhằm hạn chế một số syscall nhạy cảm trong khi giữ tính tương thích cho ứng dụng.

~~~text
Ứng dụng trong container
    -> syscall request
    -> seccomp filter (nếu được áp dụng)
    -> kernel xử lý theo các lớp permission/namespace/LSM...
~~~

**Không nhầm seccomp với capability:** Capability quyết định quyền của process với nhiều thao tác đặc biệt; seccomp quyết định syscall nào được phép theo filter. Hai lớp có thể bổ sung cho nhau.

### Kiểm tra dấu hiệu seccomp từ process

~~~bash
docker run --rm alpine:3.21 sh -c 'grep -E "^(Seccomp|NoNewPrivs):" /proc/self/status'
~~~

Giá trị `Seccomp: 2` thường chỉ ra process đang ở seccomp filter mode. **Nó không tự chứng minh profile Docker đang áp dụng đúng policy mà nhóm bảo mật mong muốn**; có thể có filter khác, hoặc Docker daemon đã được cấu hình lại.

### Những điều không nên làm

~~~text
--security-opt seccomp=unconfined
~~~

Đây là cú pháp được Docker hỗ trợ để **vô hiệu hóa confinement seccomp**; không sử dụng như cách “sửa lỗi permission denied” theo phản xạ. Nếu ứng dụng bị filter chặn, cần xác định syscall cụ thể, lý do cần thiết, bản cập nhật runtime và đánh giá profile hẹp hơn khi được phép.

**Lỗ hổng kernel vẫn cần được vá.** Seccomp giảm bề mặt syscall nhưng không phải lời hứa ngăn mọi cách khai thác.

## 15. AppArmor, SELinux và Mandatory Access Control

Linux Security Modules (LSM) có thể cung cấp chính sách bắt buộc lên các thao tác file, process và tài nguyên khác.

| Cơ chế | Thường gặp | Đặc điểm |
| --- | --- | --- |
| **AppArmor** | Nhiều distro Linux, Docker daemon có profile mặc định khi tích hợp. | Ràng buộc theo profile; Docker thường sử dụng `docker-default` nếu AppArmor được bật và policy tương ứng khả dụng. |
| **SELinux** | RHEL/Fedora và các hệ thống bật SELinux/container labeling. | Kiểm soát theo security label/type và chính sách SELinux. |
| Các LSM/host policies khác | Phụ thuộc kernel/distro/hạ tầng. | Có thể bổ sung hoặc tương tác với những lớp trên. |

### Một vài nguyên tắc

- `--security-opt apparmor=unconfined` hoặc `label=disable` **giảm confinement**; không coi là flag tiêu chuẩn.
- Bind mount có thể cần labeling phù hợp trên SELinux-enabled hosts; sai label có thể gây `permission denied` dù Unix mode nhìn có vẻ đúng.
- Không áp một cách máy móc cờ `:z`/`:Z` cho mọi host path, nhất là dữ liệu nhạy cảm hoặc dùng chung nhiều container; hiểu tác động relabel trước khi dùng.
- AppArmor/SELinux enforcement phụ thuộc distro/kernel/daemon; **`docker inspect .HostConfig.SecurityOpt` không nhất thiết liệt kê mọi policy mặc định**.

Chẩn đoán bằng cả Docker logs, kernel audit/LSM denials và host security policy được quyền xem. Không tắt LSM chỉ để lab “xanh”.

## 16. `no-new-privileges`: ngăn các đường tăng quyền qua exec

Linux có flag `no_new_privs`, được Docker expose qua security options. Khi bật, process và descendants không thể đạt một số đặc quyền mới khi `execve()` một chương trình, chẳng hạn qua setuid bit/file capabilities theo cơ chế kernel.

~~~bash
docker run --rm \
  --security-opt no-new-privileges:true \
  alpine:3.21 \
  sh -c 'grep -E "^(NoNewPrivs|CapEff):" /proc/self/status'
~~~

Kỳ vọng trường `NoNewPrivs` hiển thị giá trị bật trên môi trường hỗ trợ.

**No-new-privileges không có nghĩa:**

- Thu hồi những capabilities hoặc quyền process **đang có**.
- Từ chối mọi network request.
- Cô lập host mounts, Docker socket hay kernel theo cách VM làm.
- Tự làm ứng dụng chạy non-root.

Vì vậy thường phối hợp **non-root + cap-drop + no-new-privileges** và các chính sách khác, thay vì chỉ chọn một cờ.

## 17. `--privileged`: nới lỏng nhiều ranh giới cùng lúc

~~~text
# CÚ PHÁP RỦI RO, KHÔNG PHẢI BÀI LAB NÊN CHẠY:
docker run --privileged IMAGE
~~~

Trên Docker Engine Linux rootful thông thường, `--privileged` cấp rất nhiều quyền cho container, bao gồm capabilities và access tới devices, đồng thời thay đổi hoặc bỏ qua một số policy confinement mặc định. Mức độ cụ thể còn phụ thuộc Engine, user namespaces, rootless/Desktop ECI, kernel và runtime.

**Không có một lý do chung “ứng dụng cần root” đủ để bật privileged.** Hãy hỏi:

1. Ứng dụng cần thao tác cụ thể nào (bind port, đọc thiết bị, debug syscall...)?
2. Có thể cấp riêng capability hoặc device phù hợp không?
3. Có thể đưa thao tác cần quyền cao ra host agent/job được kiểm soát không?
4. Có thể dùng rootless mode/VM/sidecar được phân quyền riêng không?
5. Chính sách giám sát có ghi nhận/giải thích exception không?

Nếu bắt buộc phải chạy workload privileged (ví dụ một số hệ thống build/runtime đặc thù), nên đặt nó trên host hoặc VM chuyên biệt, giới hạn người có quyền, audit, bảo vệ credentials và không đặt chung với workload không tin cậy.

## 18. Docker daemon và docker.sock: ranh giới quản trị cực kỳ quan trọng

Docker daemon có khả năng tạo container, bind mount filesystem host, gắn devices, cấu hình networking và nhiều thao tác đặc quyền khác. Trong **rootful Docker Engine thông thường**, ai có quyền điều khiển Docker API/socket thường có thể đạt quyền ảnh hưởng host rất lớn, gần với quyền root thực tế.

~~~text
Ứng dụng bình thường chỉ cần:
  HTTP/DB/queue/object storage

Ứng dụng được mount Docker socket:
  có thể yêu cầu daemon tạo container, mounts, devices...
  -> bề mặt điều khiển hạ tầng tăng mạnh
~~~

**Đừng mount** `/var/run/docker.sock` vào web container chỉ để container có thể gọi `docker ps`. Đừng thêm user vào group `docker` như giải pháp “không cần sudo nên an toàn”: group này thường có quyền rất cao khi nói chuyện với rootful daemon.

### Trường hợp thật sự cần Docker API

CI/build agent hoặc một thành phần quản lý hạ tầng có thể cần API. Hãy thiết kế:

- Daemon/service account riêng, giới hạn scope/trust.
- Tách builder khỏi production host.
- Hạn chế endpoint, authentication, TLS và network access.
- Kiểm toán ai có thể gọi Docker API và thao tác nào được phép.
- Dùng rootless/remote builder phù hợp và kiểm tra các giới hạn.

**Không chạy các lệnh “khai thác docker.sock” trong bài này.** Mục tiêu là nhận diện kiến trúc đặc quyền và phòng ngừa, không chứng minh container escape bằng cách thực thi thao tác nguy hiểm.

## 19. Bind mounts và devices là ngoại lệ cần được quản trị

Khi người vận hành tạo một container với bind mount hay `--device`, họ đang **chủ động cho process tiếp cận tài nguyên bên ngoài phạm vi image**.

| Tài nguyên được đưa vào container | Rủi ro cần đánh giá | Mẫu an toàn hơn |
| --- | --- | --- |
| Source code host | Process có thể thay đổi/xóa code nếu writable. | Mount read-only khi chỉ cần đọc. |
| Folder chứa private key/credentials | Secret có thể bị lộ qua process hoặc logs. | Dùng secrets manager, scope quyền, tránh mount toàn bộ home. |
| Host filesystem hoặc thư mục quản trị | Có thể sửa cấu hình/dữ liệu nhạy cảm. | Không mount; chuyển sang API có phân quyền rõ. |
| Device node | Cấp quyền truy cập phần cứng/kernel interface. | Chỉ cấp device cụ thể, đánh giá khả năng runtime. |
| Docker socket | Cấp quyền điều khiển Docker daemon. | Không mount cho app thường; dùng quản trị riêng. |
| Shared writable volume | Ứng dụng có thể sửa dữ liệu của service khác. | Tách volume, quyền UID/GID, read-only và backup. |

**Mount read-only không phải bảo vệ tuyệt đối:** Nó giảm đường ghi, nhưng vẫn có thể làm lộ **dữ liệu nhạy cảm** nếu container có quyền đọc. Cần phân biệt bí mật không nên xuất hiện và dữ liệu chỉ được đọc.

Đối với bind mount từ Docker Desktop, đường dẫn host được chia sẻ thông qua cơ chế file sharing của Desktop; với remote daemon, source path thường thuộc host chạy daemon. Cần xác minh **đúng host** thay vì dựa vào shell laptop.

## 20. “Container escape” là loại rủi ro nào?

**Container escape** là tình huống process từ môi trường container tác động hoặc giành được khả năng vượt ranh giới dự kiến sang host/VM hoặc workload khác. Các con đường rủi ro có thể bao gồm:

- Lỗ hổng kernel do nhiều container dùng chung.
- Lỗ hổng runtime/daemon hoặc thành phần quản lý filesystem/network.
- Cấu hình cấp quyền quá rộng như privileged, host namespaces, thiết bị nhạy cảm.
- Docker API/socket hoặc host mount được cấp không phù hợp.
- Thông tin xác thực bị lộ dẫn đến chiếm hạ tầng thông qua control plane hợp lệ.

**Không phải mọi thao tác vào host mount được phép đều là kernel escape.** Nếu quản trị viên đã bind-mount một folder writable từ host, việc process thay đổi file trong folder đó là hành vi **theo quyền đã cấp**, dù hậu quả bảo mật có thể nghiêm trọng.

### Ma trận các kiểu thất bại

| Dạng thất bại | Ví dụ mô tả | Lớp phòng vệ nổi bật |
| --- | --- | --- |
| **Misconfiguration** | Bind mount quá rộng, privileged không cần thiết. | IaC review, policy-as-code, least privilege. |
| **Control-plane compromise** | Lộ credentials hoặc quyền Docker socket. | Access control, TLS, daemon isolation, audit. |
| **Kernel/runtime vulnerability** | Lỗi ảnh hưởng ranh giới container/host. | Vá kernel/Engine/runtime, seccomp/LSM, VM isolation. |
| **Cross-container exposure** | Mạng/volume chung sai chính sách. | Network segmentation, volume isolation, secrets. |
| **Resource exhaustion** | Fork storm, memory pressure, socket flood. | Cgroups, quotas, application limits, monitoring. |
| **Supply-chain compromise** | Image chứa binary độc hại hoặc dependency rủi ro. | Image provenance, digest pinning, scan, controlled registry. |

## 21. Threat model: những gì thực sự cần bảo vệ

Khi đánh giá một Docker workload, hãy xác định:

1. **Assets:** host kernel, Docker daemon, image store, application data, credentials, network và các workload khác.
2. **Trust boundary:** image/app từ nội bộ hay bên thứ ba? Có chạy code do người dùng tải lên hoặc một plugin không tin cậy?
3. **Attacker capability:** chỉ gửi HTTP request, thực thi code trong container, hay kiểm soát user có quyền Docker API?
4. **Impact:** đọc dữ liệu của container khác, sửa file host, chiếm daemon, rò rỉ secret, gây DoS.
5. **Control:** namespaces, userns/rootless, cap-drop, seccomp/LSM, read-only mounts, network policy, resource limits, cập nhật runtime.
6. **Residual risk:** kernel shared, lỗ hổng mới, DoS ngoài cgroup, lỗi con người và hạ tầng bên ngoài.

### Ví dụ bốn mức tin cậy

| Bối cảnh | Mức rủi ro | Gợi ý kiến trúc |
| --- | --- | --- |
| Một CLI nội bộ chạy tạm trên laptop cá nhân | Tương đối thấp nếu image được tin cậy. | Non-root, không mount secrets không cần, dọn sau chạy. |
| API production phục vụ Internet | Có khả năng RCE qua ứng dụng. | Defense-in-depth, least privilege, network/storage boundaries, patching. |
| CI chạy pull request từ bên ngoài | Code có thể chưa đáng tin cậy, có thể có secrets/build tokens. | Runner cô lập, không dùng Docker socket/rootful host chung với production, credentials tạm và scope hẹp. |
| Nền tảng multi-tenant chạy code không tin cậy của nhiều khách | Đối thủ có thể cố tình khám phá kernel/runtime attack surface. | Cân nhắc VM/microVM/sandbox mạnh hơn container thường, cấp tài nguyên/identity theo tenant. |

**Không có một bộ cờ Docker dùng được cho mọi threat model.** Mức cách ly phải tương ứng với người có thể thực thi code và dữ liệu họ có cơ hội tác động.

## 22. Kiểm tra trước khi thực hành: xác nhận ngữ cảnh an toàn

Từ đây, các ví dụ được thiết kế để **quan sát và giảm quyền**, không thử exploit hay truy cập tài nguyên host nhạy cảm. Chỉ thực hiện trên Docker Engine local/lab mà bạn có quyền quản lý, dùng Linux containers.

Điều kiện:

- Docker CLI và Docker Engine hoạt động, context không trỏ tới production.
- Có quyền pull image `alpine:3.21` và `python:3.12-alpine` nếu image chưa được cache.
- Có thể tạo một vài container tạm và build một image chỉ chứa code lab.
- Host TCP port **18095** chưa bị sử dụng cho thử nghiệm HTTP.
- Docker Compose là tùy chọn cho phần lab mở rộng.
- Các cờ cgroups/capabilities/seccomp cần được Engine và kernel hiện tại hỗ trợ; nếu runtime từ chối, **ghi nhận giới hạn môi trường**, không vội thêm privileged.

### Preflight chỉ đọc

~~~bash
docker context show
docker version
docker info --format 'Name={{.Name}} OSType={{.OSType}} Kernel={{.KernelVersion}}'
docker ps -a --filter name=sec001-
docker image ls sec001-demo
~~~

**Bước xác định ownership:** Nếu tên `sec001-a`, `sec001-b`, `sec001-web` hoặc `sec001demo` đã thuộc người khác, chọn tên mới và dùng nhất quán trong mọi lệnh. Không stop/delete container có tên trùng mà chưa xác định chủ sở hữu.

Các ví dụ nhiều dòng dùng dấu `\` cho Bash/Zsh. Trên Windows PowerShell, viết lệnh Docker tương ứng trên **một dòng**; không chép nguyên dấu `\` vì PowerShell có cú pháp nối dòng khác.

## 23. Lab A — chứng minh kernel dùng chung ở phía Docker Engine

### Bước 1: quan sát kernel mà Engine sử dụng

~~~bash
docker info --format 'Kernel={{.KernelVersion}}'
docker run --rm alpine:3.21 uname -r
~~~

Với Docker Engine Linux native, bạn có thể so sánh thêm:

~~~bash
# Chỉ có ý nghĩa so trực tiếp khi shell này chạy trên host Linux của daemon.
uname -r
~~~

**Diễn giải:**

- Trên Linux native cùng host, `uname -r` trong container thường cho cùng kernel release với host.
- Trên Docker Desktop, đó là kernel của **Linux VM/backend**, không phải kernel của macOS/Windows.
- Trên remote Docker context, kết quả phản ánh remote Engine.

**Kết quả không chứng minh:** Kernel có một version giống nhau không có nghĩa các container có cùng PID list, cùng mount namespace hoặc cùng quyền. Dữ liệu ở tầng kernel và cơ chế isolation là hai câu hỏi riêng.

### Bước 2: quan sát identity/user mapping

~~~bash
docker run --rm alpine:3.21 sh -c \
  'id; echo UID_MAP; cat /proc/self/uid_map; echo GID_MAP; cat /proc/self/gid_map'
~~~

Một container có thể in UID 0 bên trong và ánh xạ user ID rộng; một môi trường rootless/userns-remap/ECI có thể in mapping khác. **Không gán nhãn an toàn/không an toàn chỉ từ một dòng `id`**.

## 24. Lab B — hai container có namespace nào khác nhau?

### Bước 1: tạo hai container chỉ sleep

~~~bash
docker run -d --name sec001-a alpine:3.21 sleep 600
docker run -d --name sec001-b alpine:3.21 sleep 600
~~~

Hai container không mount host path nhạy cảm, không publish port và không yêu cầu privileged.

### Bước 2: xem namespace identifiers

~~~bash
docker exec sec001-a sh -c \
  'echo A; readlink /proc/1/ns/pid; readlink /proc/1/ns/net; readlink /proc/1/ns/mnt; readlink /proc/1/ns/ipc; readlink /proc/1/ns/uts'

docker exec sec001-b sh -c \
  'echo B; readlink /proc/1/ns/pid; readlink /proc/1/ns/net; readlink /proc/1/ns/mnt; readlink /proc/1/ns/ipc; readlink /proc/1/ns/uts'
~~~

Ví dụ output:

~~~text
A
pid:[4026532601]
net:[4026532603]
mnt:[4026532602]
ipc:[4026532604]
uts:[4026532605]

B
pid:[4026532701]
net:[4026532703]
mnt:[4026532702]
ipc:[4026532704]
uts:[4026532705]
~~~

Các ID trên **hoàn toàn minh họa**. Khi runtime tạo namespace riêng, PID/network/mount/IPC/UTS namespace identifiers thường khác nhau. Một số namespace có thể được chia sẻ hoặc trình bày khác do backend/configuration.

### Bước 3: xem process mà Engine quản lý

~~~bash
docker exec sec001-a sh -c 'echo "Container A PID 1:"; cat /proc/1/comm'
docker exec sec001-b sh -c 'echo "Container B PID 1:"; cat /proc/1/comm'
docker top sec001-a
docker top sec001-b
~~~

`/proc/1/comm` thường cho thấy `sleep` trong từng container. `docker top` lấy dữ liệu process qua daemon; output PID/định dạng có thể là host PID hoặc process details theo môi trường. Đừng mặc định số PID hai góc nhìn phải giống nhau.

### Bước 4: xem Docker metadata

~~~bash
docker container inspect \
  --format 'Network={{.HostConfig.NetworkMode}} PID={{.HostConfig.PidMode}} IPC={{.HostConfig.IpcMode}} Userns={{.HostConfig.UsernsMode}}' \
  sec001-a
~~~

Trường rỗng có thể có nghĩa **mặc định của daemon**, không tự chứng minh tất cả isolation options đều tắt. Phải kết hợp `/proc` và thông tin Engine.

### Bước 5: dọn đúng hai container lab

~~~bash
docker stop sec001-a sec001-b
docker rm sec001-a sec001-b
~~~

Nếu một trong hai tên không phải do bạn vừa tạo, không thực hiện lệnh xóa tên đó; dùng đúng ID/ownership của mình.

## 25. Lab C — quan sát trạng thái capabilities, seccomp, no-new-privileges

Trong một container mặc định:

~~~bash
docker run --rm alpine:3.21 sh -c \
  'id; grep -E "^(CapEff|CapBnd|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

Trong container yêu cầu giảm capabilities và cấm tăng đặc quyền qua exec:

~~~bash
docker run --rm \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  alpine:3.21 \
  sh -c 'id; grep -E "^(CapEff|CapBnd|NoNewPrivs|Seccomp):" /proc/self/status'
~~~

Ví dụ kết quả giảm quyền:

~~~text
CapEff: 0000000000000000
CapBnd: 0000000000000000
NoNewPrivs: 1
Seccomp: 2
~~~

**Không phụ thuộc các giá trị hex/cờ này sẽ luôn giống nhau trên mọi Engine.** Kiểm tra runtime thực; một số host không áp dụng seccomp hoặc có profile riêng. `CapEff=0` cho biết effective capability mask lúc đo, không tự bảo đảm rằng process không có quyền đọc dữ liệu nhạy cảm từ volume đã mount.

### Dữ liệu nên ghi lại cho audit

- Docker context/Engine version.
- Image tag và digest khi cần tính tái lập.
- UID/GID process, `uid_map`.
- `CapEff`, `CapBnd`, `NoNewPrivs`, `Seccomp`.
- User, mounts, ports, resource limits và security options ở `docker inspect`.

**Không cần chạy các thao tác bị cấm để “chứng minh” filter hoạt động.** Nếu cần kiểm thử chính sách syscalls chuyên sâu, thực hiện trong môi trường chuyên dụng với quy trình phê duyệt và công cụ audit.

## 26. Lab D — root filesystem read-only khác quyền file thông thường

Một ví dụ **không mount host path** và không tạo dữ liệu bền vững:

~~~bash
docker run --rm --read-only alpine:3.21 sh -c \
  'if touch /etc/sec001-proof 2>/dev/null; then echo "UNEXPECTED: write succeeded"; rm -f /etc/sec001-proof; else echo "EXPECTED: root filesystem read-only"; fi'
~~~

Trong image Alpine mặc định, process là root bên trong container, nhưng `--read-only` khiến thử ghi file vào root filesystem thất bại vì filesystem không writable.

**Vì sao tách test này khỏi test non-root?** Nếu process chạy UID 10001 và không ghi được `/etc`, lỗi có thể do **Unix file permissions** dù root filesystem vẫn writable. Test riêng với root trong image lab giúp minh họa tác dụng của `--read-only` rõ hơn; nó không cấp host root và không liên quan đến host filesystem.

### Khi ứng dụng cần thư mục tạm

~~~bash
docker run --rm \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  alpine:3.21 \
  sh -c 'echo "temp-data" > /tmp/probe; cat /tmp/probe'
~~~

Bạn đã cấp **một mount có thể ghi** cho `/tmp` trong khi root filesystem vẫn read-only. `noexec` hạn chế thực thi file từ mount theo semantics kernel, không chặn mọi cách một interpreter có thể đọc dữ liệu; `nosuid` làm giảm rủi ro từ setuid/setgid trên mount.

Không dùng `--read-only` nếu ứng dụng thật cần ghi cấu hình/cache mà bạn chưa thiết kế mount riêng, vì nó có thể khiến ứng dụng crash. Hãy xem đó là cơ hội làm rõ **write paths hợp lệ**, không phải lý do vô hiệu hóa hardening.

## 27. Lab E — quan sát network namespace khi không có network ngoài

Với một batch job không cần mạng, có thể dùng:

~~~bash
docker run --rm --network none alpine:3.21 sh -c \
  'echo Interfaces; ls -1 /sys/class/net; echo Routes; cat /proc/net/route'
~~~

Ở môi trường mặc định, thường chỉ còn loopback và không có route ra network bên ngoài. Đây là cấu hình giảm khả năng tiếp xúc mạng của một workload không cần Internet.

**Không kết luận:**

- `--network none` đã cô lập filesystem host hoặc Docker daemon.
- Một chương trình có host mount hoặc quyền đặc biệt chắc chắn không có đường tác động nào khác.
- `--network none` phù hợp với API HTTP cần phục vụ client. API cần network theo thiết kế.

Khi cần một container có outbound network giới hạn, thiết kế egress rules/proxy/network policy ở lớp phù hợp. Compose network riêng không mặc định chặn mọi đường egress ra Internet nếu gateway/NAT cho phép.

## 28. Lab chính — tạo ứng dụng HTTP đơn giản để harden

Mục tiêu: dựng một web process chỉ trả chuỗi nhỏ, không dùng database hay secret, rồi **giảm quyền có chủ đích** và vẫn xác minh nó hoạt động.

Tạo một thư mục mới do bạn sở hữu:

~~~text
sec001-lab/
├── Dockerfile
├── server.py
├── health.py
├── .dockerignore
└── compose.yaml
~~~

Các file trong sơ đồ là **file học viên tự tạo khi làm lab**; quá trình soạn bài này không tạo thêm file ngoài Markdown/YAML được giao trong module.

### Hợp đồng của ứng dụng demo

- `GET /` và `GET /health` trả HTTP 200 cùng body `ok`.
- Các URL khác trả 404.
- Process chạy foreground trên `0.0.0.0:8080` trong container.
- Không thay đổi dữ liệu nghiệp vụ, không cần token, network egress hoặc ghi file.
- Có handler `SIGTERM` đơn giản để dừng listener.
- Không yêu cầu root hay Linux capabilities đặc biệt cho port 8080.

Code chỉ dùng Python standard library, nên không cần pip install dependency từ ngoài sau khi pull base image.

## 29. File `server.py`: HTTP server không cần root

~~~python
import signal
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


stopping = threading.Event()


def on_stop(_signum, _frame):
    stopping.set()


signal.signal(signal.SIGTERM, on_stop)
signal.signal(signal.SIGINT, on_stop)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path not in ("/", "/health"):
            self.send_error(404)
            return

        body = b"ok\n"
        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        if self.path == "/health":
            return
        super().log_message(fmt, *args)


httpd = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
httpd.timeout = 0.5
httpd.daemon_threads = True
print("sec001-ready 0.0.0.0:8080", flush=True)

try:
    while not stopping.is_set():
        httpd.handle_request()
finally:
    httpd.server_close()
    print("sec001-stopped", flush=True)
~~~

### Những gì cần hiểu

1. Server bind `0.0.0.0` **bên trong container** để nhận traffic qua bridge port mapping.
2. `GET /health` chỉ kiểm tra khả năng HTTP handler phản hồi; không ghi database hoặc chạy lệnh hệ thống.
3. Event giúp main process nhận tín hiệu dừng; `handle_request()` có timeout ngắn để kiểm tra stop flag.
4. Không cần quyền root để bind port 8080.
5. Không ghi file log; stdout/stderr được Docker thu thập.

**Không suy luận đây là HTTP server production.** Python demo chưa có TLS, authentication, reverse proxy, concurrency budgeting hoặc cơ chế drain request dài. Bảo mật ứng dụng và bảo mật runtime là hai mảng phải được thiết kế song song.

## 30. File `health.py` và Dockerfile

Nội dung `health.py`:

~~~python
import sys
from urllib.error import URLError
from urllib.request import urlopen


try:
    with urlopen("http://127.0.0.1:8080/health", timeout=1.0) as resp:
        ok = resp.status == 200 and resp.read(16) == b"ok\n"
except (URLError, TimeoutError, OSError, ValueError):
    ok = False

sys.exit(0 if ok else 1)
~~~

Nội dung `Dockerfile`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM python:3.12-alpine

WORKDIR /app
COPY server.py health.py ./

# Không ghi .pyc khi root filesystem được dùng ở chế độ read-only.
ENV PYTHONDONTWRITEBYTECODE=1

# Chạy app không đặc quyền; port 8080.
USER 10001:10001

EXPOSE 8080/tcp
STOPSIGNAL SIGTERM
CMD ["python", "-B", "-u", "server.py"]
~~~

Nội dung `.dockerignore`:

~~~dockerignore
.git
.env
.env.*
__pycache__/
*.pyc
*.log
secrets/
~~~

**Lưu ý:** `USER 10001:10001` chỉ định UID/GID trong container, không tự bật user namespace remap. `PYTHONDONTWRITEBYTECODE=1` và `python -B` giúp tránh ghi `__pycache__`, nhưng ứng dụng khác vẫn có thể cần writable cache/log/tmp directory riêng.

**Không đưa secret vào image/build context.** `.dockerignore` là lớp hạn chế gửi một số file vào build context, không thay thế secret management và không bảo đảm xóa secret đã từng có trong layer cũ của image.

## 31. Lab: build image và khởi chạy bằng bộ ràng buộc giảm quyền

### Bước 1 — Build

Trong thư mục `sec001-lab`:

~~~bash
docker context show
docker build -t sec001-demo:1.0 .
docker image inspect \
  --format 'User={{.Config.User}} Cmd={{json .Config.Cmd}}' \
  sec001-demo:1.0
~~~

Kỳ vọng `User` là `10001:10001`. Đây là metadata image, **chưa chứng minh** container sẽ không bị runtime override user/capabilities.

### Bước 2 — Chạy hardened container

Trên Bash/Zsh:

~~~bash
docker run -d --name sec001-web \
  --user 10001:10001 \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=16m \
  --cap-drop ALL \
  --security-opt no-new-privileges:true \
  --pids-limit 64 \
  --memory 128m \
  --cpus 0.50 \
  --publish 127.0.0.1:18095:8080/tcp \
  sec001-demo:1.0
~~~

Trên Windows PowerShell:

~~~powershell
docker run -d --name sec001-web --user 10001:10001 --read-only --tmpfs /tmp:rw,noexec,nosuid,size=16m --cap-drop ALL --security-opt no-new-privileges:true --pids-limit 64 --memory 128m --cpus 0.50 --publish 127.0.0.1:18095:8080/tcp sec001-demo:1.0
~~~

### Vai trò từng lựa chọn

| Cấu hình | Mục đích | Không được suy luận |
| --- | --- | --- |
| `--user 10001:10001` | App không chạy UID 0. | Không tự bật userns mapping/rootless. |
| `--read-only` | Root filesystem read-only. | Không tự khóa volumes/tmpfs/network. |
| `--tmpfs /tmp:...` | Một nơi tạm bounded, không thực thi file theo policy mount. | Không tạo storage bền vững. |
| `--cap-drop ALL` | Loại tập Linux capabilities bổ sung được cấp. | Không cấm mọi syscall hay network. |
| `--security-opt no-new-privileges:true` | Ngăn một số đường tăng quyền qua exec. | Không thu hồi quyền hiện hữu hoặc chặn kernel CVE. |
| `--pids-limit 64` | Giảm khả năng phát sinh quá nhiều tasks. | Không bảo đảm host không thể bị DoS. |
| `--memory 128m` | Áp memory budget theo môi trường hỗ trợ. | Không đồng nghĩa kernel/host chỉ sử dụng 128 MiB. |
| `--cpus 0.50` | Giới hạn CPU quota cho workload. | Không cấp riêng 0,5 core vật lý. |
| `127.0.0.1:18095:8080/tcp` | Chỉ publish IPv4 loopback của Docker host theo mô hình thông thường. | Không phải cơ chế authentication/firewall toàn diện. |

**Nếu daemon từ chối resource flag hoặc networking setting:** Đọc error và kiểm tra rootless/cgroup/Engine version. Không thêm `--privileged` để vượt qua lỗi. Có thể thực hiện phần quan sát không phụ thuộc flag đó, nhưng phải ghi rõ **hạn chế lab** và không khẳng định cấu hình chưa áp dụng là PASS.

## 32. Lab: kiểm tra ứng dụng vẫn hoạt động sau khi giảm quyền

### Bước 1 — Trạng thái và log

~~~bash
docker ps --filter name=sec001-web
docker logs --tail 30 sec001-web
~~~

Kết quả mong đợi có:

~~~text
sec001-ready 0.0.0.0:8080
~~~

### Bước 2 — Kiểm tra HTTP thật từ host

Trên Linux/macOS:

~~~bash
curl -i --max-time 5 http://127.0.0.1:18095/
curl -i --max-time 5 http://127.0.0.1:18095/health
~~~

Trên Windows PowerShell:

~~~powershell
curl.exe -i --max-time 5 http://127.0.0.1:18095/health
~~~

Kỳ vọng HTTP `200` và body:

~~~text
ok
~~~

**Đây là điểm kiểm chứng quan trọng:** Giảm quyền không có nghĩa phá tính năng. Trên môi trường hỗ trợ, ứng dụng vẫn thực hiện các thao tác hợp lệ là **lắng nghe cổng 8080 và trả HTTP**.

### Bước 3 — Test health script trong container

~~~bash
docker exec sec001-web python -B /app/health.py
~~~

Script thành công trả exit code `0` và không nhất thiết in kết quả. Trong Bash, dùng `echo $?` ngay sau lệnh; trong PowerShell, dùng `$LASTEXITCODE`.

**Phạm vi bằng chứng:** Health nội bộ và request host loopback xác nhận app/mapping; chúng không chứng minh app an toàn trước mọi input độc hại hoặc mọi kernel vulnerability.

## 33. Lab: kiểm tra các ràng buộc runtime thay vì chỉ tin Dockerfile

### Kiểm tra Docker inspect

~~~bash
docker container inspect \
  --format 'User={{.Config.User}} Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}}' \
  sec001-web

docker container inspect \
  --format 'CapDrop={{json .HostConfig.CapDrop}} SecurityOpt={{json .HostConfig.SecurityOpt}}' \
  sec001-web

docker container inspect \
  --format 'PidsLimit={{.HostConfig.PidsLimit}} Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}}' \
  sec001-web

docker container inspect \
  --format 'Mounts={{json .Mounts}} PortBindings={{json .HostConfig.PortBindings}}' \
  sec001-web
~~~

**Chú ý:** `HostConfig.CapDrop`/`SecurityOpt` cho thấy **những yêu cầu cụ thể khi tạo container**, không luôn thể hiện mọi default seccomp/AppArmor/daemon policy. `.Mounts` phản ánh mounts theo runtime; đọc riêng rootfs, tmpfs và any volume/bind mount.

### Kiểm tra process thực bên trong

~~~bash
docker exec sec001-web sh -c \
  'id; echo UID_MAP; cat /proc/1/uid_map; echo STATUS; grep -E "^(CapEff|CapBnd|NoNewPrivs|Seccomp):" /proc/1/status'
~~~

Kỳ vọng:

- `id` có UID/GID 10001.
- `CapEff` và `CapBnd` bị giảm đáng kể, thường là 0 với cấu hình này.
- `NoNewPrivs` được bật khi runtime áp dụng.
- `Seccomp` phản ánh filter nếu daemon/kernel đang dùng profile seccomp.

### Kiểm tra giới hạn tạm và mount

~~~bash
docker exec sec001-web sh -c \
  'df -h /tmp; if touch /tmp/lab-ok; then echo TMP_WRITABLE; rm -f /tmp/lab-ok; else echo TMP_WRITE_FAILED; fi'
~~~

Nếu `/tmp` dùng tmpfs read-write đúng như cấu hình, thao tác ghi nhỏ sẽ thành công. **Đừng nhầm** `/tmp` writable với root filesystem writable. Cần đối chiếu thêm `ReadonlyRootfs=true` và mount flags.

## 34. Lab: xác minh giới hạn của bài và dọn tài nguyên

### Một phép thử rootfs read-only đơn giản

~~~bash
docker exec sec001-web sh -c \
  'if touch /etc/lab-test 2>/dev/null; then echo "UNEXPECTED: wrote /etc"; rm -f /etc/lab-test; else echo "EXPECTED: /etc not writable"; fi'
~~~

Với UID 10001 **và** read-only rootfs, lệnh thường thất bại. **Lưu ý khoa học:** Lỗi này có thể do cả Unix permissions lẫn mount read-only, nên không đủ để phân biệt nguyên nhân đơn lẻ. Test ở mục 26 đã dùng user root **trong một container riêng có rootfs read-only** để minh họa rõ hơn.

### Xem tác động tài nguyên trong phạm vi hợp lệ

~~~bash
docker stats --no-stream sec001-web
docker top sec001-web
~~~

Không viết stress test fork bomb, không thử cạn RAM hoặc bắn request flood vào host. Mục tiêu của lab là **cấu hình và kiểm chứng**, không gây gián đoạn hạ tầng.

### Dọn đúng tài nguyên của mình

~~~bash
docker stop sec001-web
docker rm sec001-web
~~~

Khi chắc chắn không container nào khác đang dùng image lab:

~~~bash
docker image rm sec001-demo:1.0
~~~

Không dùng `docker system prune -a --volumes` hoặc ép xóa các container lạ. Thư mục source lab trên host **không tự bị xóa** khi bạn xóa image/container.

## 35. Cấu hình Docker Compose tương đương cho lab

Nội dung file `compose.yaml` trong thư mục `sec001-lab`:

~~~yaml
name: sec001demo

services:
  web:
    build:
      context: .
      dockerfile: Dockerfile
    image: sec001-demo:1.0
    user: "10001:10001"
    read_only: true
    tmpfs:
      - /tmp:rw,noexec,nosuid,size=16m
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true
    pids_limit: 64
    mem_limit: "128m"
    cpus: 0.50
    ports:
      - "127.0.0.1:18095:8080/tcp"
    healthcheck:
      test: ["CMD", "python", "-B", "/app/health.py"]
      interval: 20s
      timeout: 3s
      retries: 3
      start_period: 10s
~~~

### Đối chiếu `docker run` và Compose

| Docker run | Compose service |
| --- | --- |
| `--user 10001:10001` | `user: "10001:10001"` |
| `--read-only` | `read_only: true` |
| `--tmpfs /tmp:...` | `tmpfs: ["/tmp:..."]` |
| `--cap-drop ALL` | `cap_drop: [ALL]` |
| `--security-opt no-new-privileges:true` | `security_opt: ["no-new-privileges:true"]` |
| `--pids-limit 64` | `pids_limit: 64` |
| `--memory 128m` | `mem_limit: "128m"` |
| `--cpus 0.50` | `cpus: 0.50` |
| `-p 127.0.0.1:18095:8080/tcp` | `ports: ["127.0.0.1:18095:8080/tcp"]` |

**Không chạy đồng thời manual `sec001-web` và Compose `web` cùng host port 18095.** Phải dừng/xóa container thủ công trước khi khởi động Compose, hoặc đổi port.

### Kiểm tra Compose đúng thứ tự

~~~bash
docker compose config
docker compose up -d --build
docker compose ps -a
docker compose logs --tail 30 web
~~~

`docker compose config` kiểm tra YAML/interpolation/schema, **không đủ chứng minh seccomp/capabilities/rootless/LSM enforcement**. Sau `up`, lấy đúng container ID rồi inspect:

~~~bash
docker compose ps -q web
~~~

Với Bash:

~~~bash
cid=$(docker compose ps -q web)
docker inspect --format 'Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} CapDrop={{json .HostConfig.CapDrop}}' "$cid"
~~~

Với PowerShell:

~~~powershell
$cid = docker compose ps -q web
docker inspect --format 'Privileged={{.HostConfig.Privileged}} ReadonlyRootfs={{.HostConfig.ReadonlyRootfs}} CapDrop={{json .HostConfig.CapDrop}}' $cid
~~~

Cuối lab:

~~~bash
docker compose down
~~~

`down` không tự xóa image và không xóa named volumes theo mặc định. Đây là lab không có named volume; tránh thêm `-v` ở project có dữ liệu khác.

## 36. Khi hardening gây lỗi, phải debug thế nào?

**Hardening không phải cuộc thi bật nhiều cờ nhất.** Ứng dụng cần những quyền hợp lệ để hoạt động; cấu hình quá chặt có thể khiến runtime hoặc application thất bại.

| Triệu chứng | Lớp cần kiểm tra | Cách xử lý có kiểm soát |
| --- | --- | --- |
| `Permission denied` khi ghi cache/log | Non-root UID, read-only rootfs hoặc mount owner. | Xác định write path; cấp tmpfs/volume hẹp với owner đúng. |
| Không bind được cổng thấp | Kernel privileged port rules/capability và app user. | Ưu tiên port cao trong container + publish host port phù hợp; chỉ thêm capability khi cần. |
| `Operation not permitted` khi gọi syscall | Capability, seccomp, LSM hoặc namespace. | Xem syscall, audit log, app requirement; không bật privileged ngay. |
| Service không start sau `cap_drop: [ALL]` | App cần capability đặc biệt hoặc file permission khác. | Xác định đúng capability, cấp riêng nếu được duyệt. |
| Process bị OOM | Memory limit thấp hoặc app leak. | `docker stats`, inspect OOMKilled, memory profile, điều chỉnh budget. |
| Tạo thread/process bị từ chối | `pids_limit`/ulimit và cgroup. | Đo concurrency thật, chỉnh giới hạn hoặc giảm worker count. |
| App không ghi được `/tmp` | Không có writable tmpfs/mode/ownership phù hợp. | Thêm mount nhỏ, kiểm tra `df` và quyền. |
| Container chạy nhưng host request lỗi | Host port, server listen address, network/firewall. | `docker port`, logs và request thật; không dùng host network tùy tiện. |
| Dockerfile đã có `USER` nhưng process root | Container/Compose override `user`, ENTRYPOINT đổi user, hoặc inspect nhầm. | Inspect `Config.User` và `id` của process thực. |
| `Seccomp: 0` ở môi trường lẽ ra phải dùng filter | Daemon/kernel không áp seccomp hoặc override. | Điều tra cấu hình Engine, không khẳng định profile đã bật. |
| Bật userns-remap làm bind mount permission lỗi | UID/GID mapping khác host owner. | Thiết kế file ownership/ID mapping, không tắt remap bằng phản xạ. |
| Rootless không áp resource flags như mong đợi | Cgroup delegation/driver/runtime support. | Đọc daemon logs, cgroup v2/systemd support, inspect runtime. |
| App cần GPU không chạy | Device/runtime/driver không đủ. | Cấp device/GPU reservation cụ thể; không mặc định privileged. |

### Quy trình phân loại lỗi

1. **Lỗi đến từ Docker daemon hay ứng dụng?** `docker run` không tạo được container khác process start rồi crash.
2. **Dùng đúng Engine/OS?** `docker context show`, `docker info`.
3. **Đọc các cờ đã thực sự áp dụng?** `docker inspect`, `/proc`, logs.
4. **Lỗi thuộc filesystem, kernel capability, seccomp, LSM, network hay cgroups?**
5. **Bổ sung đúng quyền nhỏ nhất** hoặc sửa thiết kế ứng dụng thay vì thêm toàn bộ đặc quyền.
6. **Recreate container** nếu cần thay HostConfig và kiểm tra lại ứng dụng.
7. Ghi lại lý do exception, hạn sử dụng và bài kiểm tra đảm bảo không có hồi quy.

## 37. Case study: API bị xâm nhập ở mức ứng dụng nhưng khó tác động host

Một API production có lỗ hổng cho phép kẻ tấn công thực thi code **bên trong process container**. Hai cấu hình dẫn tới mức ảnh hưởng khác nhau:

| Khía cạnh | Cấu hình rủi ro | Cấu hình giảm rủi ro |
| --- | --- | --- |
| User | Root trong container, không rõ userns. | Non-root với UID/GID rõ ràng. |
| Filesystem | Writable rootfs, bind mount host rộng. | Read-only rootfs, mount data hẹp và ít quyền. |
| Capabilities | Nhiều capability không cần, hoặc privileged. | Capabilities tối thiểu/cap-drop. |
| Docker API | docker.sock được mount vào API. | API không có quyền Docker daemon. |
| Network | Exposed management ports, egress rộng. | Network segmentation/ingress và egress policy. |
| Resources | Không có quotas. | Resource limits theo capacity test. |
| Host lifecycle | Kernel/runtime chậm vá. | Patch cadence, monitoring, rollback plan. |

**Điểm không được cường điệu:** Các lớp bảo vệ có thể **giới hạn thiệt hại**, không bảo đảm ngăn mọi kernel exploit hoặc mọi hành động có thể làm qua credentials hợp lệ mà API đang giữ.

**Bài học:** Mức độ an toàn phụ thuộc cả quyền được cấp cho workload. Nếu API chứa database credential có quyền ghi, non-root và read-only rootfs **không ngăn** API gửi câu lệnh ghi hợp lệ tới database khi bị chiếm.

## 38. Case study: mount Docker socket vào CI job không tin cậy

Một CI runner dùng Docker Engine rootful chung với nhiều dự án. Job của pull request bên ngoài được mount Docker socket để tự build image. Nếu code trong PR có quyền gọi daemon API, nó có thể tận dụng **quyền của daemon**, không chỉ quyền shell thông thường trong build container.

### Đường rủi ro

~~~text
Pull request chưa tin cậy
   -> job có thể thực thi code tùy ý
   -> Docker API/socket được cấp cho job
   -> daemon có quyền tạo containers/mounts/devices
   -> host/other workloads có thể bị ảnh hưởng
~~~

### Thiết kế thay thế

- Chạy untrusted PR jobs trên runner/VM riêng, thời gian sống ngắn.
- Không chia sẻ Docker API của production/runner chứa secrets nhạy cảm.
- Tách job build image không tin cậy khỏi job publish/sign image.
- Giảm quyền CI token, chỉ cấp registry write khi được phê duyệt.
- Cân nhắc builder/rootless/sandbox phù hợp, sau khi đánh giá tính tương thích.
- Xóa credentials của job khi kết thúc và có logs/audit.

**Không coi `docker.sock:ro` là giải pháp phân quyền API an toàn:** “Read-only mount” của Unix socket path không tự biến Docker API thành một API chỉ đọc. Khả năng gửi request qua socket còn phụ thuộc quyền truy cập và daemon policy; phải áp **kiểm soát API thực sự**, không chỉ mount mode.

## 39. Case study: “đã scan image” nhưng kernel vẫn là điểm rủi ro

Một nhóm scan image và thấy không có CVE quan trọng trong dependency packages tại thời điểm build. Họ kết luận cả platform container đã được bảo mật.

**Thiếu sót:**

- Image scan thường tập trung vào image packages/dependencies/artifacts.
- Kernel mà container Linux sử dụng là kernel của Docker Engine host/VM, **không phải kernel riêng được đóng gói trong image**.
- Docker Engine, container runtime, plugin, kernel/LSM và cấu hình host có vòng đời vá/đánh giá riêng.
- Một image sạch vẫn có thể chạy dưới `--privileged` hoặc mount docker.sock, làm tăng rủi ro.

**Hướng kiểm soát:**

1. Cập nhật/kiểm thử/vá **host kernel** và container runtime theo risk assessment.
2. Theo dõi CVE của image base, dependencies và build toolchain.
3. Quản trị registry, image signatures/provenance/digests theo nhu cầu.
4. Áp runtime hardening và kiểm tra mounts/capabilities/network.
5. Có lịch đánh giá lại khi Engine/host/ứng dụng thay version.

Đây là hai lớp bảo vệ **bổ sung nhau**, không thể chọn một bỏ một.

## 40. Case study: migration vào thư mục host bằng bind mount quá rộng

Một service được gắn folder host có dữ liệu quan trọng với quyền ghi để “đỡ phải sửa ứng dụng”. Một lỗi path traversal hoặc sai logic ứng dụng có thể khiến file ngoài phạm vi nghiệp vụ bị sửa/xóa, dù process vẫn nằm trong mount namespace của container.

**Phân tích:**

- Mount namespace là cơ chế tổ chức tầm nhìn, **không phủ nhận quyền truy cập** vào host folder mà operator đã chủ động mount.
- UID/GID, SELinux labels, ACL và mount flags quyết định các thao tác file được phép.
- Khi dữ liệu cần update, một bind mount root-writable rộng làm tăng blast radius.

**Cải thiện:**

- Mount đúng thư mục/subpath, chỉ read-write khi bắt buộc.
- Tách config/secrets read-only khỏi data mount.
- Chạy ứng dụng non-root, map owner phù hợp và có backup.
- Xác minh `.Mounts` bằng inspect và thử ghi trên **file lab vô hại**, không trên dữ liệu production.
- Thay một đường dẫn host nhạy cảm bằng service/API có phân quyền nếu phù hợp.

## 41. Những kiểm soát ở lớp image, build và registry

Isolation runtime không bảo vệ tốt nếu image đã chứa code độc hại hoặc secrets:

| Giai đoạn | Kiểm soát | Ý nghĩa |
| --- | --- | --- |
| **Build** | Base image tin cậy, multi-stage, không copy credential vào layer. | Giảm binary không cần và bí mật trong artifact. |
| **Dependencies** | Pin version/digest, cập nhật định kỳ, kiểm tra license và CVE. | Hạn chế supply-chain drift. |
| **Registry** | Authentication, least privilege push/pull, TLS. | Giảm thay thế image và credential theft. |
| **Provenance** | SBOM, signatures/attestations theo chính sách. | Tạo bằng chứng image được tạo/từ đâu. |
| **Deploy** | Dùng image digest khi cần tính bất biến, kiểm tra registry policy. | Tránh tag mutable thay đổi artifact ngoài ý muốn. |
| **Runtime** | Non-root, userns/rootless, caps/LSM/seccomp, network/storage isolation. | Giảm quyền khi code thực thi. |
| **Host** | Kernel/Engine/runtime patching, Docker API access controls. | Bảo vệ kernel chung và control plane. |

**Một image digest không phải chữ ký và không chứng minh image sạch.** Nó nhận diện nội dung image theo hash, còn trust/provenance là câu hỏi riêng.

**Một CVE scan sạch không có nghĩa không có lỗ hổng zero-day.** Cần defense-in-depth và khả năng vá/rollback nhanh.

## 42. Cần VM/microVM khi nào?

Container Linux mặc định là lựa chọn hiệu quả cho nhiều ứng dụng được quản trị và tương đối tin cậy. Nhưng với workload **không tin cậy hoặc đối thủ có động cơ cố ý phá cách ly**, một kernel chung có thể không đáp ứng yêu cầu risk isolation.

### Tình huống cần xem xét lớp isolation bổ sung

- Nền tảng chạy code do nhiều khách hàng không tin cậy tự gửi.
- CI executes arbitrary pull-request code cùng thời điểm với secrets hoặc workloads khác.
- Trình duyệt/script sandbox nhận nội dung người dùng và phải giới hạn tác động.
- Workload nhạy cảm về dữ liệu hoặc chịu yêu cầu compliance phân tách tenant mạnh.
- Có nhu cầu áp kernel/runtime patching theo từng nhóm workload/tenant độc lập.

### Các lựa chọn đánh đổi

| Phương án | Lợi ích | Đánh đổi |
| --- | --- | --- |
| Container Linux chuẩn + hardening | Nhẹ, dễ build/scale, hệ sinh thái rộng. | Chia sẻ kernel chung với nhiều workload. |
| Container dùng rootless/userns tốt | Giảm một số đường tăng quyền/host ownership. | Hỗ trợ mạng, devices, filesystem/cgroups có giới hạn khác. |
| Container bên trong VM hoặc microVM | Thêm ranh giới guest kernel/hypervisor. | Tốn tài nguyên và thêm phức tạp vận hành. |
| Sandbox runtime chuyên dụng | Có thể thu hẹp syscall/kernel interface và mức tin cậy. | Cần đánh giá compatibility, hiệu năng, isolation thực tế. |

**Không suy luận VM luôn an toàn tuyệt đối.** Hypervisor, shared folders, host API và image guest vẫn phải được bảo vệ. Thiết kế đúng là **chọn đủ mức cô lập cho trust boundary**, đo hiệu năng và cập nhật vận hành.

## 43. Ghi nhận security posture trong CI và release review

Một pipeline có thể kiểm tra:

1. Cấu hình Compose/kubernetes manifest có `privileged`, host namespace, socket mount hoặc bind mount nhạy cảm không?
2. Image/app có `USER` không đặc quyền và không buộc chạy root không?
3. Runtime có `CapDrop`/`SecurityOpt`/read-only phù hợp policy không?
4. Network ingress/egress có đúng service boundaries không?
5. CPU/memory/PID limits có đúng capacity plan không?
6. Có cần thiết bị cụ thể/secret access không, ai phê duyệt?
7. Kernel/Engine/runtime đang thuộc bản được hỗ trợ/đã vá chưa?
8. Image digest/provenance/scan có tương thích yêu cầu phát hành không?

### Không dựa vào `docker compose config` một mình

~~~bash
docker compose config
docker compose up -d --build
docker compose ps -a
docker compose logs --tail 50
~~~

Trong lab, sau khi tạo container hãy kiểm tra **runtime metadata + behavior**. `docker compose config` chỉ phản ánh mô hình sau parse/merge, không kiểm tra kernel đã áp seccomp, LSM nào đang thực thi, container có thật sự non-root hoặc AppArmor policy có bị override không.

Trong tổ chức, hãy lưu **bằng chứng theo môi trường/version** thay vì copy nguyên lệnh thử nghiệm từ laptop sang production mà không review.

## 44. Giám sát và ứng phó sự cố ranh giới container

Các tín hiệu đáng theo dõi:

- Container mới được tạo với `Privileged=true`, host namespace, device grants hoặc Docker socket mount bất thường.
- Quyền root, capability hoặc security_opt thay đổi ngoài deployment đã duyệt.
- Audit/LSM/seccomp denial tăng bất thường.
- Container có nhiều process, memory/OOM pressure hoặc network traffic lạ.
- Docker daemon API access không mong đợi, token registry bị dùng sai thời điểm.
- Image digest/version khác với release manifest đã phê duyệt.
- Kernel/container runtime advisory mới ảnh hưởng platform.

### Khi nghi ngờ container bị xâm nhập

1. Giảm phạm vi tác động bằng chính sách network/host isolation và điều phối có quyền.
2. Bảo toàn logs, runtime metadata, image digest và audit evidence theo quy trình incident response.
3. Không tùy tiện `docker exec` để “dọn dấu vết” nếu điều đó làm mất bằng chứng.
4. Đánh giá secret scope và khả năng thu hồi/rotate credentials.
5. Kiểm tra Docker daemon, host kernel, mounts và các container liên quan.
6. Khôi phục từ artifact đáng tin cậy, vá nguyên nhân và kiểm tra lại security posture.

**Không chạy container lạ trên production để diễn tập “escape”.** Incident response phải ưu tiên an toàn hệ thống, tính toàn vẹn dữ liệu và quyền được phép của người vận hành.

## 45. Tổng hợp những hiểu lầm thường gặp

| Nhận định sai | Cách hiểu chính xác |
| --- | --- |
| “Mỗi Docker container có một Linux kernel riêng.” | Linux containers cùng Engine thường **dùng chung kernel của host/VM đó**. |
| “Container nào cũng dùng kernel laptop.” | Docker Desktop/remote Engine dùng kernel của **daemon runtime**, không phải luôn host laptop. |
| “Namespaces là đủ để tránh mọi container escape.” | Namespaces tách tầm nhìn; vẫn cần quyền, seccomp/LSM, patching và host/API controls. |
| “Cgroups là firewall/security policy.” | Cgroups giới hạn/thống kê tài nguyên, không kiểm soát mọi quyền truy cập. |
| “PID 1 trong container là PID 1 của host.” | PID namespace có thể ánh xạ định danh khác nhau. |
| “`id` trả root thì chắc chắn có toàn quyền host.” | Phải xét userns mapping, capabilities, mounts, daemon và runtime. |
| “Root trong container hoàn toàn vô hại.” | Root + mount/API/device hoặc kernel bug có thể gây tác động nghiêm trọng. |
| “`--cap-drop ALL` khiến container không thể kết nối mạng.” | Cap-drop giảm capabilities, không tự bỏ network connectivity. |
| “`--read-only` làm mọi mount và database read-only.” | Nó áp vào root filesystem; volumes/tmpfs và remote DB cần chính sách riêng. |
| “`Seccomp: 2` chứng minh Docker default profile chính xác.” | Chỉ là chỉ báo filter mode; phải xác minh profile/policy riêng. |
| “`no-new-privileges` đã loại mọi quyền hiện tại.” | Nó hạn chế tăng quyền qua exec, không thu hồi đặc quyền đã có. |
| “`userns-remap` và Rootless Docker giống nhau.” | Rootless giảm quyền daemon, userns-remap vẫn có daemon rootful. |
| “`--privileged` là cách sửa lỗi permission bình thường.” | Nó nới nhiều ranh giới; phải xác định quyền cụ thể và cấp tối thiểu. |
| “docker.sock mount read-only sẽ biến Docker API thành read-only.” | Mount mode không tự áp authorization HTTP/API request trên socket. |
| “Scan image sạch là kernel/daemon đã an toàn.” | Image và host kernel/Engine/runtime cần được đánh giá/vá độc lập. |
| “Docker Desktop mặc định có mọi enhanced security option.” | Tính năng, cấu hình, phiên bản và entitlement khác nhau; phải kiểm tra thực tế. |

## 46. Câu hỏi tự kiểm tra

**Câu 1.** Hai Linux containers chạy trên cùng Docker Engine native có hai Linux kernels độc lập?

*Gợi ý:* Thường không. Chúng chia sẻ kernel host chạy Engine.

**Câu 2.** Vì sao Linux container trên Docker Desktop macOS không dùng trực tiếp kernel macOS?

*Gợi ý:* Linux containers chạy bên trong Linux VM/backend của Docker Desktop.

**Câu 3.** Namespace nào giúp một process thấy tập PID/process riêng?

*Gợi ý:* PID namespace.

**Câu 4.** `--network none` có bảo đảm process không thể đọc file host được bind mount vào container?

*Gợi ý:* Không. Network isolation và mount permissions là hai lớp khác nhau.

**Câu 5.** `--memory=128m` có chặn process truy cập Docker socket đã được mount không?

*Gợi ý:* Không. Memory limit không phải Docker API authorization.

**Câu 6.** Process có UID 0 bên trong container, nhưng `/proc/self/uid_map` cho biết UID 0 ánh xạ thành UID host 100000. Điều đó gợi ý gì?

*Gợi ý:* Có user namespace remapping; cần xem daemon, permissions và các lớp bảo vệ khác.

**Câu 7.** Khác biệt quan trọng nhất giữa `userns-remap` và Rootless Docker là gì?

*Gợi ý:* Daemon vẫn rootful với userns-remap; rootless giảm quyền cả daemon.

**Câu 8.** Vì sao `--privileged` là quyết định có rủi ro cao?

*Gợi ý:* Nó nới nhiều hạn chế về capabilities/devices/confinement.

**Câu 9.** `--cap-drop ALL` và seccomp có chức năng giống nhau không?

*Gợi ý:* Không. Một lớp giảm capabilities; lớp kia lọc syscall theo profile.

**Câu 10.** App có `--read-only` nhưng vẫn ghi vào named volume writable, có mâu thuẫn không?

*Gợi ý:* Không. Volume là mount riêng.

**Câu 11.** Trong lab, `CapEff=0` có nghĩa mọi rủi ro host đã được loại bỏ?

*Gợi ý:* Không. Cần xem mounts, network, secrets, syscalls/kernel và Docker API.

**Câu 12.** Tại sao mount `docker.sock` cho web container có thể nghiêm trọng hơn chỉ chạy UID 0?

*Gợi ý:* Quyền gọi rootful Docker daemon có thể cho phép yêu cầu daemon tạo containers/mounts với đặc quyền rộng.

**Câu 13.** `docker compose config` PASS chứng minh seccomp hoặc AppArmor runtime đang được enforce?

*Gợi ý:* Không. Cần inspect, process/kernel/LSM evidence và runtime test.

**Câu 14.** Với CI chạy code từ pull request bên ngoài, tại sao có thể cần VM runner riêng?

*Gợi ý:* Code có thể không tin cậy; VM thêm ranh giới kernel/host và phân tách secrets/control plane.

**Câu 15.** Khi ứng dụng bị từ chối ghi file dưới `--read-only`, lựa chọn đầu tiên nên là `--privileged`?

*Gợi ý:* Không. Xác định đúng write path và cấp tmpfs/volume hẹp với quyền thích hợp.

**Câu 16.** Docker image scan không phát hiện CVE có chứng minh kernel host không có lỗ hổng?

*Gợi ý:* Không. Kernel/daemon/runtime host có vòng đời vá riêng.

**Câu 17.** `/proc/self/ns/net` hiển thị namespace ID khác giữa hai container cho bạn biết điều gì?

*Gợi ý:* Hai process đang thấy network namespace khác nhau; không chứng minh mọi ranh giới khác đều an toàn.

**Câu 18.** User-defined bridge tự động ngăn mọi outbound Internet access?

*Gợi ý:* Không. Cần egress policy ở lớp phù hợp.

## 47. Checklist bảo mật ranh giới container

- [ ] Đã xác định **Docker context/daemon** và Linux kernel thực đang phục vụ container.
- [ ] Phân biệt Linux Engine native, Linux VM của Docker Desktop, remote daemon và Windows containers.
- [ ] Nắm các namespace PID/network/mount/IPC/UTS/user/cgroup và các ngoại lệ chia sẻ.
- [ ] Không gắn host PID/IPC/network namespace nếu không có threat model/approval.
- [ ] Ứng dụng chạy non-root, UID/GID/ownership của volume được thiết kế phù hợp.
- [ ] Kiểm tra có dùng user namespace remap/Rootless/ECI hay không; không tự suy từ `id`.
- [ ] Không dùng `--privileged` như workaround chung cho lỗi quyền.
- [ ] Linux capabilities được giảm tối đa theo yêu cầu ứng dụng, không thêm `CAP_SYS_ADMIN` tùy tiện.
- [ ] Seccomp và LSM/AppArmor/SELinux được áp dụng theo khả năng host và được kiểm chứng.
- [ ] Có `no-new-privileges` khi phù hợp và không giả định nó thay thế user/capabilities.
- [ ] Root filesystem read-only nếu app hỗ trợ, writable tmpfs/volume được cấp tối thiểu.
- [ ] Không mount Docker socket, thư mục host root, credential folder hoặc devices không cần thiết.
- [ ] Host bind mount có scope, mode, UID/GID và SELinux labels được review.
- [ ] Network được phân đoạn; chỉ publish host ports cần thiết; egress được kiểm soát khi cần.
- [ ] Memory/CPU/PIDs/I/O constraints được sizing, không coi là permission boundary.
- [ ] Image được build từ nguồn đáng tin cậy, scan, cập nhật và quản lý digest/provenance.
- [ ] Host kernel, Docker daemon, container runtime và LSM profiles có lịch vá/đánh giá riêng.
- [ ] Quyền Docker API/CI runner/registry được cấp theo nguyên tắc least privilege.
- [ ] Multi-tenant hoặc untrusted code có được xem xét VM/microVM/sandbox phù hợp.
- [ ] Đã kiểm tra Docker inspect, process `/proc`, logs và HTTP test thực, không chỉ YAML hợp lệ.
- [ ] Có cảnh báo privileged/runtime drift, nguồn audit và kế hoạch incident response.
- [ ] Đã kiểm tra Docker Desktop/Rootless/Compose version và khả năng hỗ trợ của platform đích.
- [ ] Mọi hardening exception được ghi lý do, owner, phạm vi và thời hạn xem xét lại.
- [ ] Không thử nghiệm gây container escape, stress kernel hoặc truy cập host bí mật trên daemon production.

## 48. Tổng kết

**Linux container là một cơ chế cô lập process/resource dùng chung kernel, không phải một VM có guest kernel riêng cho từng container.** Namespaces tách tầm nhìn PID, network, mount và nhiều tài nguyên; cgroups quản lý ngân sách tài nguyên; capabilities, seccomp, LSM, Unix permissions, user namespaces và runtime policies giúp giảm quyền.

Ranh giới này có giá trị thực nhưng **phụ thuộc cách triển khai**. Root trong container không tự đồng nghĩa toàn quyền host, song root cùng host mount, Docker socket, privileged hoặc một lỗ hổng kernel có thể tạo rủi ro nghiêm trọng. Docker Desktop có thêm Linux VM boundary; Rootless Docker và userns-remap giải quyết các phạm vi quyền khác nhau.

Để vận hành an toàn, hãy **xác định threat model → chọn isolation level → giảm quyền → tách network/storage → giới hạn tài nguyên → kiểm tra runtime thật → vá kernel/image/daemon → giám sát và review exceptions**. Các lab dùng non-root, read-only, cap-drop, no-new-privileges và `docker inspect` minh họa cách kiểm chứng cơ bản mà không phá ranh giới hoặc truy cập dữ liệu host.

Khi workload có code thật sự không tin cậy hoặc yêu cầu phân tách tenant mạnh, hãy đánh giá thêm **VM/microVM/sandbox** cùng kiểm soát API, secrets và registry. Không có một cờ Docker nào thay thế được thiết kế bảo mật có bằng chứng.

## Tài liệu tham khảo chính thức

- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): namespaces, cgroups, capabilities và Docker daemon attack surface.
- [Docker Docs — Seccomp security profiles](https://docs.docker.com/engine/security/seccomp/): default seccomp profile và giới hạn Linux syscalls.
- [Docker Docs — AppArmor security profiles](https://docs.docker.com/engine/security/apparmor/): AppArmor, profile mặc định và cách xem policy.
- [Docker Docs — Isolate containers with user namespace remapping](https://docs.docker.com/engine/security/userns-remap/): UID/GID mappings và khác biệt với rootless.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): Docker daemon/container không chạy với quyền root và các giới hạn liên quan.
- [Docker Docs — Rootless troubleshooting](https://docs.docker.com/engine/security/rootless/troubleshoot/): cgroup, storage driver và khác biệt networking/rootless.
- [Docker Docs — Running containers](https://docs.docker.com/engine/containers/run/): capabilities, devices, user và filesystem options.
- [Docker Docs — docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--read-only`, `--privileged`, `--cap-drop`, `--security-opt`, `--pids-limit` và `--memory`.
- [Docker Docs — Docker Compose container specification](https://docs.docker.com/reference/compose-file/container-spec/): `cap_drop`, `read_only`, `security_opt`, `pids_limit` và `user`.
- [Docker Docs — Docker Compose services](https://docs.docker.com/reference/compose-file/services/): cách cấu hình service và các giới hạn theo implementation.
- [Docker Docs — Platform FAQs](https://docs.docker.com/faqs/platform/): Docker Desktop Linux VM, host files và ranh giới với host OS.
- [Docker Docs — Enhanced Container Isolation](https://docs.docker.com/desktop/enterprise/hardened-desktop/enhanced-container-isolation/): lớp cách ly tăng cường và user namespaces trong Docker Desktop khi tính năng được bật.
- [Docker Docs — Enhanced Container Isolation limitations](https://docs.docker.com/desktop/enterprise/hardened-desktop/enhanced-container-isolation/limitations/): khác biệt backend và giới hạn bảo vệ.
- [Docker Docs — Runtime resource constraints](https://docs.docker.com/engine/containers/resource_constraints/): cgroups, CPU/memory limits và lưu ý nền tảng.
- [Docker Docs — docker container inspect](https://docs.docker.com/reference/cli/docker/container/inspect/): cấu hình HostConfig, mounts, security options và trạng thái container.
- [Linux man-pages — namespaces(7)](https://man7.org/linux/man-pages/man7/namespaces.7.html): cơ chế namespaces ở Linux kernel.
- [Linux man-pages — capabilities(7)](https://man7.org/linux/man-pages/man7/capabilities.7.html): Linux capabilities và quyền đặc biệt.
- [Linux kernel documentation — No New Privileges](https://docs.kernel.org/userspace-api/no_new_privs.html): semantics của `no_new_privs`.
