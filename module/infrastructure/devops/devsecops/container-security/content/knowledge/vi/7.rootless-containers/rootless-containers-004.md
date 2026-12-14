# Thiết lập rootless Docker hoặc Podman trong phòng thực hành

> **Chương:** Chạy rootless  
> **Mô-đun:** DEVSECOPS_CONTAINER_SECURITY  
> **Môi trường:** Linux VM/phòng lab riêng; chọn **một** trong hai nhánh Docker Rootless hoặc Podman Rootless, sau đó dùng bài kiểm chứng chung.

## 1. Mục tiêu học tập và kết quả đầu ra

Sau bài học, người học có thể:

1. Giải thích **rootless container** và sự khác biệt giữa *rootless engine*, *rootless container*, `USER` không phải root trong image và chế độ Docker `userns-remap`.
2. Mô tả cách **Linux user namespace** ánh xạ UID/GID bên trong container sang danh tính không đặc quyền bên ngoài, vai trò của `/etc/subuid`, `/etc/subgid`, `newuidmap`, `newgidmap`.
3. Kiểm tra điều kiện tiên quyết của host Linux và thiết lập **Docker Engine rootless** hoặc **Podman rootless** theo quy trình distro/vendor đã phê duyệt.
4. Xác định đúng **daemon/socket/context** đang sử dụng, đọc UID/GID map và chứng minh tiến trình/engine không dùng quyền root của host chỉ bằng tên hiển thị `root` trong container.
5. Chạy workload thử nghiệm với user, capabilities, `no-new-privileges`, port cao, loopback binding và filesystem phù hợp; xem xét cgroups, networking, storage và hạn chế hệ thống.
6. Khắc phục các lỗi điển hình: thiếu subordinate IDs, thiếu user session/systemd, xung đột socket rootful, bind port thấp, volume ownership, cgroup delegation và SELinux/AppArmor.
7. Vận dụng kết quả vào quy trình DevSecOps: xây image không đặc quyền, quản lý secrets, SBOM/quét CVE, registry, CI runner và chính sách Kubernetes.

### Kết quả bàn giao của một buổi lab

| Bằng chứng | Ý nghĩa |
|---|---|
| `id -u` của user host và kiểm tra `/etc/subuid`/`/etc/subgid` | Đã có danh tính non-root và subordinate ID ranges phù hợp |
| Docker `docker context` + `docker info` **hoặc** Podman `podman info` | Đã chọn đúng engine rootless, không nối nhầm daemon rootful |
| `/proc/self/uid_map`, `/proc/self/gid_map` trong container/user namespace | Có bằng chứng ánh xạ danh tính từ container tới host |
| HTTP chỉ mở ở `127.0.0.1:18080` | Có ứng dụng lab chạy, port không đặc quyền, không công khai mạng ngoài |
| `CapEff`/`NoNewPrivs` và cấu hình container | Kiểm chứng giới hạn quyền thay vì chỉ nhìn lệnh đã nhập |
| Log, kiểm thử dương tính/âm tính và bước dọn môi trường | Có thể lặp lại và kết thúc lab an toàn |

**Không bắt buộc cài cả Docker lẫn Podman.** Học viên nên chọn nhánh phù hợp môi trường được cấp. Nếu có cả hai, phải phân biệt rõ socket, image store và công cụ CLI, tránh so sánh thiếu kiểm soát.

## 2. Tại sao chạy container rootless?

Trong nhiều triển khai Docker truyền thống trên Linux, `dockerd` chạy với quyền **root trên host**. Docker client gửi lệnh tới daemon qua socket; người có quyền sử dụng socket rootful có thể thực hiện những thao tác rất mạnh. Dù process bên trong container không phải root, một daemon rootful vẫn là một thành phần đặc quyền cần bảo vệ.

**Rootless mode** nhằm giảm đặc quyền của engine/container so với host: daemon và container (Docker Rootless), hoặc tiến trình/container do Podman không đặc quyền tạo, vận hành dưới **một user bình thường**. Các quyền root mà container nhìn thấy, nếu có, thường được giới hạn trong **user namespace**, không tương đương UID 0 và toàn bộ capabilities ở user namespace ban đầu của host.

Ví dụ, tiến trình bên trong container hiển thị:

```text
uid=0(root) gid=0(root)
```

Điều này **không chứng minh** tiến trình là host root. Khi rootless và UID mapping được thiết lập, UID 0 trong container có thể ánh xạ thành UID của user lab ngoài host.

### 2.1. Khác biệt giữa bốn cơ chế hay bị nhầm

| Cơ chế | Tiến trình Docker/engine trên host | UID của app/container | Điều nên hiểu |
|---|---|---|---|
| Docker rootful mặc định | `dockerd` thường chạy root | Có thể là UID 0 hoặc non-root | Tạo container với quyền host do daemon quản lý; quyền socket rất nhạy cảm |
| Docker rootful + `userns-remap` | Daemon vẫn root | Container UID được ánh xạ sang subordinate IDs | Giảm quyền một số process container, **không biến daemon thành non-root** |
| Docker **rootless** | Daemon và container do user không đặc quyền sở hữu, có user namespace | UID 0 trong container không phải host root | Giảm quyền nền tảng của daemon, nhưng còn phụ thuộc kernel, mapping và socket |
| Podman **rootless** | CLI không cần root daemon trung tâm để chạy container; có thể có user socket/service nếu dùng API | Container user namespace theo cấu hình | Hoạt động dưới user thường, không phải Docker daemon rootful |

**Chỉ đặt `USER 10001` trong Dockerfile** là biện pháp giảm quyền của *ứng dụng trong container*; điều đó **không tự làm dockerd rootless**. Ngược lại, engine rootless **không thay** yêu cầu ứng dụng chạy non-root, giảm capabilities và giữ secret ngoài image.

### 2.2. Giới hạn lợi ích bảo mật

Rootless làm giảm nhiều tác động tiềm tàng của việc daemon/container bị chiếm so với một daemon rootful, nhưng **không tạo ranh giới an toàn tuyệt đối**:

- Container vẫn thường tương tác với **kernel của host**, chỉ được giới hạn bởi namespace và các chính sách khác.
- Lỗi trong kernel, runtime, helper hoặc daemon vẫn có thể tồn tại; cần cập nhật CVE và kiểm thử.
- Quyền **user host** có thể đọc/ghi file, credential, socket, SSH agent của chính user đó nếu được mount hoặc truy cập qua đường phù hợp.
- Socket điều khiển một rootless daemon vẫn có giá trị cao: ai điều khiển socket có thể thao tác dữ liệu/container/credential thuộc **user sở hữu daemon**.
- Nếu user lab còn có quyền `sudo` rộng hoặc truy cập socket rootful, mô hình rủi ro không chỉ giới hạn trong rootless engine.
- Networking, port forwarding, bind mounts và cgroups có hạn chế/đánh đổi phụ thuộc OS và runtime.

> **Thông điệp:** “Rootless” giảm một phần đặc quyền **ở ranh giới host**, không thay Linux patching, seccomp, AppArmor/SELinux, ít capability, secret management hoặc cô lập workload không tin cậy.

## 3. Cơ sở kỹ thuật: user namespace và UID/GID mapping

### 3.1. Tên root chỉ có nghĩa trong phạm vi namespace

Linux user namespace cho phép kernel diễn giải UID/GID/capabilities trong một không gian tên khác. Danh tính tiến trình bên trong có thể là `UID 0` nhưng được ánh xạ tới UID không đặc quyền ở namespace cha/host.

```mermaid
flowchart LR
  P["Ứng dụng trong container"]
  U["Trong user namespace: UID 0 / UID khác"]
  M["uid_map / gid_map"]
  H["Host Linux: user lab + subordinate IDs"]
  K["Kernel kiểm tra quyền và namespace của tài nguyên"]
  P --> U --> M --> H
  U --> K
  H --> K
```

Ví dụ **minh họa giả định**, không phải mapping bất biến cho mọi engine:

```text
# Bên trong user namespace
cat /proc/self/uid_map
         0       1001          1
         1     231072      65536
```

Giải thích:

- Dòng đầu: container UID 0 tương ứng host UID 1001 (user `student` giả định), có một ID trong vùng này.
- Dòng hai: UID 1–65536 trong namespace được ánh xạ tới UID 231072–296607 phía ngoài.
- Hai dòng dùng các **giá trị giả định**: mapping thực tế có thể khác giữa Docker/Podman, mode `keep-id`, user namespace được tạo và runtime/version.
- Cần xem `gid_map` riêng, vì ánh xạ nhóm không tự đồng nhất với UID map.

Nếu chương trình bên trong container đang là UID 0, nó vẫn có thể được cấp một số capabilities **trong user namespace**; các capability đó **không mặc nhiên có quyền quản trị toàn host**. Tuy nhiên không được suy rằng mọi tài nguyên host đều không thể chạm tới: bind mounts, dữ liệu của user, quyền nhóm và các lỗi kernel vẫn quan trọng.

### 3.2. Subordinate IDs dùng để làm gì?

Hai file của host:

- `/etc/subuid`: các dải UID bổ sung mà user có thể dùng cho user namespace.
- `/etc/subgid`: các dải GID bổ sung.

Ví dụ **chỉ để đọc hiểu**:

```text
/etc/subuid:
student:231072:65536

/etc/subgid:
student:231072:65536
```

Nghĩa là user `student` được quản lý một vùng subordinate IDs bắt đầu từ 231072, độ dài 65536. Những ID này không phải user account bình thường theo nghĩa “đã tạo 65536 tài khoản” và không nên cấp chồng lấn một cách tùy tiện giữa các account.

Helper `newuidmap`/`newgidmap` giúp thiết lập ánh xạ hợp lệ, thường là chương trình có quyền hạn đặc biệt do **gói hệ điều hành đáng tin cậy** cung cấp. Không tự biên dịch/chỉnh bit setuid của helper từ nguồn không được kiểm duyệt.

### 3.3. Rootless có phải luôn cần 65536 subordinate IDs?

Docker Rootless có yêu cầu thông thường về **ít nhất 65.536 subordinate UIDs và GIDs cho user** và các helper mapping tương ứng. Podman rootless cũng cần cấu hình ID mapping phù hợp cho phần lớn workload và image, nhưng khả năng hoạt động với mapping tối thiểu và các thao tác cụ thể phụ thuộc phiên bản/runtime.

Để tránh kết luận sai:

- Đọc **yêu cầu của engine/version** trước khi cấp dải ID.
- Không giả định một dòng `subuid` bất kỳ chắc chắn hợp lệ, không chồng lấn hoặc đủ lớn.
- Nếu image cần `chown` một UID/GID không có mapping, thao tác có thể thất bại dù container rootless được tạo.
- Mỗi user/rootless engine có thể có image store, volume, socket và process riêng; không nên dùng chung dải ID và thư mục storage không được thiết kế cho chia sẻ.

### 3.4. Rootless khác rootful `--userns-remap` thế nào?

Ở rootful Docker `userns-remap`, process container có thể được ánh xạ thành subordinate IDs nhưng **dockerd còn chạy root**. Rootless Docker tiến xa hơn: bản thân daemon dùng account thường và user namespace, giảm bề mặt có quyền root ở host. Cách chọn không chỉ dựa vào UID trong container, mà phải **xác minh UID của daemon/socket trên host**.

## 4. Phạm vi và quy tắc an toàn của phòng thực hành

### 4.1. Mô hình lab đề nghị

| Thành phần | Cấu hình đề nghị |
|---|---|
| Máy chủ | VM Linux dùng riêng; Debian/Ubuntu hoặc Fedora/RHEL-like được hỗ trợ |
| User thao tác | `student` hoặc user thông thường có home directory và phiên đăng nhập chuẩn |
| Quyền chuẩn bị | Administrator chỉ hỗ trợ cài gói, cấp subordinate IDs, cấu hình service khi cần |
| Engine | **Docker Rootless hoặc Podman Rootless**, không yêu cầu chạy đồng thời |
| Hình ảnh container | Image thử nghiệm đáng tin, phiên bản đã duyệt; production nên pin digest |
| Dịch vụ demo | HTTP đơn giản, chỉ publish `127.0.0.1:18080` |
| Dữ liệu | Không có secrets thật, không dùng database công ty, registry credential production |
| Network | Lab network được phép; không mở port ra Internet hoặc dùng host networking không cần thiết |
| Kết thúc | Stop/rm đúng container lab, xem lại user service, lưu kết quả không nhạy cảm |

**Không thực hành trực tiếp trên Kubernetes production node, laptop chứa credential nhạy cảm hoặc VM dùng chung với team khác.** Việc thao tác user namespace/sysctl, cài gói hệ điều hành hay đổi service phải theo quyền được cấp.

### 4.2. Tách vai trò hai người

**Administrator phòng lab** được phép:

1. Cài package qua repository được duyệt.
2. Cấp dải subordinate IDs không chồng lấn.
3. Bảo đảm chính sách kernel cho phép user namespaces khi cần.
4. Thiết lập user session/systemd và hỗ trợ LSM/storage/network phù hợp.

**Người học user không đặc quyền**:

1. Đọc điều kiện trước khi cài.
2. Thiết lập rootless service/engine ở phạm vi **user riêng**, không chạy `sudo docker` cho bài test.
3. Chạy container với quyền hạn tối thiểu và quan sát kết quả.
4. Báo lỗi cấu hình thay vì tự tắt AppArmor/SELinux hoặc thay sysctl host trên production.

### 4.3. Cảnh báo về rootful Docker đang tồn tại

Nếu lab host có sẵn Docker daemon rootful:

- Hai daemon có thể tồn tại đồng thời và lắng nghe **hai socket khác nhau**.
- `docker` CLI có thể đang sử dụng context rootful (`/var/run/docker.sock`), dù user đã chạy setup rootless.
- Quyền vào group `docker` của daemon rootful thường tương đương quyền quản trị rất mạnh đối với host; nó **không phải biện pháp least privilege**.
- Không tự chạy `sudo systemctl disable --now docker` trên máy khác đang dùng Docker; điều này có thể gián đoạn workload.

**Luôn xác minh `docker context show`, endpoint và `docker info` trước khi kết luận buổi lab đang dùng Docker Rootless.**

## 5. Preflight chung cho Docker Rootless và Podman Rootless

Các lệnh trong phần này **chỉ đọc hoặc quan sát**, trừ khi được nêu rõ ở phần administrator.

### 5.1. Kiểm tra user đang đăng nhập

```bash
# Chạy trong terminal Linux của user lab, KHÔNG dùng sudo.
whoami
id
id -u
id -g
echo "$HOME"
echo "$XDG_RUNTIME_DIR"
uname -r
uname -m
cat /etc/os-release
```

Kỳ vọng:

- `id -u` khác `0`.
- `HOME` là home directory của user lab và có thể ghi.
- `XDG_RUNTIME_DIR` thường có dạng `/run/user/<UID>` khi hệ thống dùng systemd/logind, được tạo và bảo vệ theo phiên user; giá trị có thể khác theo distro.
- Kernel và nền tảng là Linux mà engine đã được distro/vendor hỗ trợ.

Nếu `id -u` bằng 0, bạn đang đăng nhập root. **Dừng bước cài rootless dưới user đó**; hãy chuyển sang phiên đăng nhập trực tiếp của một user bình thường trong VM lab.

### 5.2. Kiểm tra helper và subordinate ID ranges

```bash
# Các lệnh xem cấu hình, không sửa gì.
command -v newuidmap
command -v newgidmap

LAB_USER="$(id -un)"
grep -E "^$LAB_USER:" /etc/subuid || true
grep -E "^$LAB_USER:" /etc/subgid || true

# Dùng khi máy có tiện ích stat:
stat -c '%a %U:%G %n' /etc/subuid /etc/subgid
```

`grep` không có kết quả có thể nghĩa là user chưa có subordinate IDs **hoặc** cơ chế quản lý mapping đang dùng phương thức khác; cần đối chiếu tài liệu hệ điều hành. Tệp cấu hình có thể chứa tên user hoặc một dạng định danh được hệ thống hỗ trợ.

**Không tự sửa file này bằng cách copy một dải ID từ Internet.** Quản trị viên cần kiểm tra các dải hiện có và cấp riêng một vùng phù hợp, tránh chồng lấn với user khác.

Ví dụ **chỉ minh họa cú pháp quản trị trong VM lab, không thực thi nguyên mẫu**:

```bash
# Administrator: CHỈ sau khi đã xác minh 231072-296607 chưa dùng,
# user student có thật và hệ thống dùng usermod/subuid theo cách này.
# sudo usermod --add-subuids 231072-296607 \
#   --add-subgids 231072-296607 student
```

Quản trị viên có thể dùng công cụ khác do distro cung cấp. Sau khi thay subordinate ID mapping, người học nên **đăng xuất/đăng nhập lại** và thiết lập lại user namespace/container cũ theo hướng dẫn runtime trước khi kiểm chứng.

### 5.3. Kiểm tra khả năng tạo user namespace

```bash
# Trên những distro có sysctl này:
sysctl kernel.unprivileged_userns_clone 2>/dev/null || true

# Giới hạn số user namespaces trên host:
sysctl user.max_user_namespaces 2>/dev/null || true

# Nếu tool unshare có sẵn và policy lab cho phép:
unshare --user --map-root-user sh -c 'id; cat /proc/self/uid_map'
```

Trường `kernel.unprivileged_userns_clone` **không xuất hiện trên mọi kernel/distro**. Một số bản Linux còn có policy AppArmor hoặc các cơ chế hardening khác giới hạn unprivileged user namespaces. `unshare` thất bại không tự chứng minh Linux “không hỗ trợ rootless”; phải xem kernel configuration, LSM, user namespace limits, quyền user và đường setup của engine.

**Không đề xuất tắt AppArmor/SELinux hoặc đặt sysctl rộng cho toàn host chỉ để làm bài lab.** Nếu preflight thất bại, báo administrator để chọn VM lab/engine có cấu hình được phép.

### 5.4. Kiểm tra cgroup v2 và user session

```bash
stat -fc '%T' /sys/fs/cgroup
test -d /run/systemd/system && echo 'Co systemd system manager' || true
systemctl --user is-system-running 2>/dev/null || true
loginctl show-user "$(id -un)" -p Linger 2>/dev/null || true
```

Khi `stat -fc '%T' /sys/fs/cgroup` trả `cgroup2fs`, hệ thống đang sử dụng unified cgroup v2 trong namespace được quan sát. Để runtime rootless áp dụng đầy đủ CPU/memory/PIDs limits, còn cần **systemd user session và cgroup delegation** phù hợp, tùy engine/version.

Nếu systemd user manager chưa có trong một phiên `sudo su - student`, thử đăng nhập trực tiếp bằng SSH/console như user đó trong lab. **Không** ép `XDG_RUNTIME_DIR` tới thư mục của root hoặc một user khác.

## 6. Lựa chọn nhánh lab: Docker hay Podman?

| Tiêu chí | Docker Rootless | Podman Rootless |
|---|---|---|
| Mô hình vận hành | `dockerd` chạy trong user namespace, thường quản lý bằng systemd user service | Công cụ daemonless cho nhiều lệnh; có thể chạy user API service/socket tùy nhu cầu |
| Thiết lập rootless | `dockerd-rootless-setuptool.sh` và các gói phụ thuộc | Thường cài Podman qua distro và chạy CLI trực tiếp bằng user thường |
| CLI ví dụ | `docker run`, `docker info`, `docker context` | `podman run`, `podman info`, `podman unshare` |
| Socket API | Thường `$XDG_RUNTIME_DIR/docker.sock` | User socket `$XDG_RUNTIME_DIR/podman/podman.sock` nếu bật API service |
| Storage | User-owned data root, thường trong `~/.local/share/docker` | User-owned storage, thường trong `~/.local/share/containers/storage` |
| Networking | RootlessKit cùng network helper/backend theo phiên bản | `pasta` hoặc `slirp4netns` theo phiên bản/OS; nhiều cơ chế khác |
| Autostart | `systemctl --user` và tùy chọn linger nếu được phép | systemd user unit/Quadlet hoặc user socket nếu cần |
| Rủi ro cần xác minh | CLI có thể nối nhầm rootful daemon | `sudo podman` chuyển sang rootful storage/engine, không còn cùng thử nghiệm |

Chọn nhánh Docker khi cần học cách **daemon Docker vẫn tồn tại nhưng không chạy host root**. Chọn Podman khi cần học **daemonless container workflow dưới user không đặc quyền** và cách dùng systemd user units/Quadlet.

## 7. Nhánh A — Thiết lập Docker Engine Rootless trên Linux

**Phạm vi:** Docker Engine trên host Linux do người học/quản trị viên lab kiểm soát. Docker Desktop có cách tích hợp VM khác, không dùng hướng dẫn này để khẳng định engine Desktop đã rootless trên Linux host.

### 7.1. Cài dependency theo cách được distro hỗ trợ

Đầu vào đã đáp ứng `5.1–5.4`: user thường, có dải subuid/subgid, user namespaces được phép, cgroup/systemd phù hợp và kho phần mềm đã được quản trị viên cấu hình.

Với **VM Debian/Ubuntu sử dụng repository Docker chính thức được cấu hình trước**, quản trị viên có thể chuẩn bị các package theo hướng dẫn phiên bản:

```bash
# Chỉ administrator lab được phép thực hiện các thay đổi package này.
# Lệnh minh họa; kiểm tra repository / package name trước khi chạy.
sudo apt-get update
sudo apt-get install -y uidmap dbus-user-session \
  slirp4netns fuse-overlayfs docker-ce-rootless-extras
```

Lưu ý:

- `docker-ce-rootless-extras` thuộc cách đóng gói Docker CE; tên package và dependency có thể khác theo distro/version. Nếu Docker repo chưa được cấu hình, hãy thực hiện theo tài liệu **cài Docker Engine** của nhà cung cấp trước, không thêm repository tùy tiện.
- `uidmap` thường cung cấp `newuidmap` và `newgidmap`. Kiểm tra sau khi cài, không tự tải helper không rõ nguồn.
- `slirp4netns` và `fuse-overlayfs` có thể được dùng trong một số cấu hình kernel/rootless; phiên bản mới có thể chọn backend khác.
- Không cần thêm user vào group `docker` của daemon rootful cho mục đích cài rootless.

Trên Fedora/RHEL-like, quản trị viên chọn các package tương đương qua `dnf`/repository chính thức phù hợp, **không copy nguyên lệnh apt**. Một số OS immutable/managed chỉ hỗ trợ rootless qua image hoặc quy trình riêng.

### 7.2. Chạy setup tool dưới user không đặc quyền

Đăng nhập lại trực tiếp bằng user lab sau khi package/subordinate mapping đã chuẩn bị; **không** dùng `sudo` cho lệnh dưới đây:

```bash
id -u
command -v dockerd-rootless-setuptool.sh
dockerd-rootless-setuptool.sh install
```

Setup tool thường cấu hình daemon rootless và tạo Docker CLI context `rootless`, cùng một `systemd --user` service nếu môi trường hỗ trợ. Hãy đọc **output thật** của tool, bởi nó có thể yêu cầu thay PATH, thêm môi trường, sửa mapping hoặc báo thiếu systemd user session.

**Không thực thi đoạn hướng dẫn rootless bằng `sudo dockerd-rootless-setuptool.sh install`.** Khi cài với root, việc phân biệt rootless và rootful mất ý nghĩa và có thể tạo dữ liệu/owner không đúng trong home user.

### 7.3. Quản lý daemon bằng systemd user

Trong hệ thống có user manager:

```bash
# Không dùng sudo.
systemctl --user status docker --no-pager
systemctl --user start docker
systemctl --user is-active docker

# Xem socket rootless đã được tạo theo user session chưa:
echo "$XDG_RUNTIME_DIR"
ls -l "$XDG_RUNTIME_DIR/docker.sock"
```

Khi setup đã tự start daemon, `start` chỉ xác nhận service, không nhất thiết phải thực hiện lần nữa. Một số hệ thống không hỗ trợ user systemd service; hãy theo phương án do Docker Rootless documentation chỉ dẫn, không chép system service rootful thành user service tùy ý.

Nếu cần daemon vẫn chạy khi user **đăng xuất**, admin có thể duyệt `loginctl enable-linger` cho user lab, nhưng điều này khiến tiến trình user tồn tại lâu hơn phiên tương tác. Đánh giá chi phí, bảo mật credential và chính sách tài nguyên trước:

```bash
# Chỉ ví dụ cho administrator của VM lab đã được phê duyệt:
# sudo loginctl enable-linger student
```

Không bật lingering mặc định trên máy đa người dùng hoặc production mà không có owner. Khi dọn lab, có thể tắt theo quy trình riêng nếu không còn cần dịch vụ.

### 7.4. Chọn đúng Docker context và socket

Lệnh `docker` chỉ là **client**; nó có thể kết nối đến rootful daemon bất kể shell đang chạy non-root. Trước mọi lệnh `docker run`, kiểm tra:

```bash
docker context ls
docker context show
docker context inspect rootless

# Chọn context rootless đã được setup tool tạo.
docker context use rootless
docker context show

# Kiểm tra thực tế daemon/server của context đã chọn:
docker info
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
```

Trong nhiều cấu hình, endpoint rootless là `unix:///run/user/<UID>/docker.sock` và `SecurityOptions` có dấu hiệu `rootless`. `DockerRootDir` thường nằm trong home user, không phải `/var/lib/docker` của daemon rootful.

**Cần kiểm chứng đồng thời:**

1. Context đang chọn là `rootless` hoặc context có endpoint user socket được cho phép.
2. `docker info` kết nối thành công tới daemon đó, không phải rootful daemon của host.
3. Security options và data root phù hợp với rootless; đối chiếu process owner nếu cần.
4. Biến `DOCKER_HOST`/`DOCKER_CONTEXT` hoặc tùy chọn CLI `--host`/`--context` có thể **override** lựa chọn context; xem giá trị môi trường trước khi kết luận.

```bash
# Chỉ đọc biến môi trường, không in token.
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
printf 'DOCKER_CONTEXT=%s\n' "$DOCKER_CONTEXT"
```

Nếu CLI đã set `DOCKER_HOST=unix:///var/run/docker.sock`, có thể vẫn dùng rootful daemon. Trên máy lab, chọn và thống nhất **một phương pháp cấu hình kết nối** rồi kiểm tra bằng `docker info`; không để cả context và biến môi trường cạnh tranh mà không biết thứ tự ưu tiên.

### 7.5. Đọc tiến trình daemon trên host

Trên VM lab:

```bash
# Xem các tiến trình liên quan tới user; không cần host-root.
ps -u "$(id -un)" -o pid,ppid,user,args | grep -E 'dockerd|rootlesskit|containerd' || true

# Kiểm tra data root và server status đã chọn.
docker info --format '{{.DockerRootDir}}'
docker version
```

Không chỉ dựa vào chuỗi tên tiến trình. Cần phân biệt `dockerd` của user và `dockerd` rootful nếu cả hai cùng có mặt. Rootless daemon có thể chạy thông qua `rootlesskit` hoặc tiến trình liên quan trong user namespace; chi tiết thay đổi theo phiên bản.

### 7.6. Trường hợp không sử dụng systemd user

Một số distro/VM tối giản không cung cấp `systemctl --user`, hoặc session chưa được cấu hình. Docker Rootless có thể hỗ trợ cách khởi chạy daemon thủ công theo tài liệu chính thức, nhưng các bước cần kiểm soát vòng đời `XDG_RUNTIME_DIR`, socket, filesystem và signal cleanup.

**Không** tự dùng `nohup sudo dockerd` để “giả lập rootless”; điều đó chỉ khởi động daemon rootful và làm sai mục tiêu lab. Nếu không đáp ứng điều kiện, báo `BLOCKED_BY_ENVIRONMENT` trong báo cáo thực hành và chọn VM phù hợp.

## 8. Nhánh B — Thiết lập Podman Rootless trên Linux

Podman cho phép người dùng không đặc quyền quản lý container mà **không phải cấp quyền dùng một daemon Docker rootful**. Điều này không có nghĩa Podman không dùng OCI runtime, user namespaces hoặc các helper: nó vẫn dựa vào kernel và các gói hỗ trợ tương ứng.

### 8.1. Cài Podman và dependency từ repository đã duyệt

Trong VM Debian/Ubuntu được administrator quản lý, ví dụ:

```bash
# Administrator lab, không chạy từ container hoặc trên production.
sudo apt-get update
sudo apt-get install -y podman uidmap slirp4netns fuse-overlayfs
```

Trên Fedora/RHEL-like, admin thường dùng `dnf install podman` và các package phụ trợ theo hướng dẫn distro. Tên gói network/storage và lựa chọn backend `pasta`/`slirp4netns` có thể thay đổi. Không tự ép gói/version từ kho không được duyệt để vượt lỗi dependency.

Sau khi cài, **trở về user thường**:

```bash
id -u
podman --version
podman info
```

`podman info` cho biết nhiều chi tiết về storage, graph root, cgroup manager, network backend và trạng thái rootless của Podman, nhưng trường/định dạng chính xác có thể thay đổi theo phiên bản.

### 8.2. Chứng minh đang dùng Podman rootless

```bash
# Chạy không sudo.
whoami
id -u
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
```

Kỳ vọng phổ biến:

- `id -u` khác 0.
- Giá trị `Rootless` của Podman là `true` nếu phiên bản hỗ trợ trường đó.
- `podman unshare` vào user namespace rootless và in mapping có liên hệ với user host + subordinate IDs.

Nếu `podman info --format` không hoạt động do template field của phiên bản, dùng `podman info` và đọc `host.security.rootless` trong output phù hợp. **Không** chuyển sang `sudo podman` để “sửa”: `sudo podman` thường điều khiển rootful container store và tạo ra bài thực hành khác.

### 8.3. Podman không yêu cầu API daemon cho lệnh `podman run` thông thường

Chạy `podman run` từ shell của user thường **không cần bật `podman.socket`**. Chỉ khi một công cụ khác cần Podman API service theo mô hình tương thích, người vận hành mới xem xét:

```bash
# Chỉ nếu user lab đã được phép dùng API socket và unit tồn tại:
systemctl --user status podman.socket --no-pager

# Không bật mặc định khi không cần:
# systemctl --user enable --now podman.socket
```

Khi bật, socket thường ở `$XDG_RUNTIME_DIR/podman/podman.sock`. Đừng tự cho phép socket này truy cập công khai qua TCP hoặc mount vào workload T3: **quyền điều khiển Podman rootless socket tương đương quyền thao tác container/tài nguyên của user sở hữu nó**. Mức thiệt hại có thể nhỏ hơn quyền quản trị node rootful, nhưng không hề vô hại.

### 8.4. Rootless storage và image store riêng

```bash
podman info --debug
podman images
podman volume ls
```

Rootless Podman thường lưu image/volume trong vùng user, ví dụ `~/.local/share/containers/storage`, nhưng config và `XDG_DATA_HOME` có thể thay đổi đường dẫn. Rootful Podman có store khác; hình ảnh được pull bằng `sudo podman` **không tự xuất hiện** trong rootless image store.

**Không đặt chung storage directory cho hai user hoặc cho Podman rootful/rootless** và không sửa ownership toàn bộ directory theo kiểu `sudo chown -R` khi chưa chẩn đoán. Storage chứa dữ liệu/app, image layers và volume; thay đổi owner sai có thể phá cấu hình hoặc làm lộ dữ liệu.

### 8.5. Rootless Podman và systemd user

Đối với container cần chạy lâu dài, Podman hỗ trợ tích hợp systemd user và trong những phiên bản được hỗ trợ có cơ chế **Quadlet**. Việc kích hoạt tự động còn phụ thuộc session, systemd version và policy host.

Không bắt buộc làm phần tự khởi động để hoàn thành bài lab, vì bật user services lâu dài có thể làm ảnh hưởng VM dùng chung. Phần thực hành chính chỉ cần `podman run` và dọn container sau đó.

## 9. Lab chung: chạy một HTTP container rootless và xác minh

### 9.1. Chuẩn bị image đã được cho phép

Ví dụ sử dụng image Python Alpine chỉ để mở HTTP server trong VM lab. Đối với phòng lab có registry nội bộ hoặc yêu cầu an toàn chuỗi cung ứng, thay image bằng bản **đã scan/kiểm duyệt và pin digest**. Không gửi token, cookie hay dữ liệu thật vào server mẫu.

```bash
# Ví dụ tag dễ thử trong một VM lab, KHÔNG phải pin an toàn production.
IMAGE='docker.io/library/python:3.12-alpine'
printf 'Lab image: %s\n' "$IMAGE"
```

Image tag có thể thay đổi theo thời gian; khi cần kết quả tái lập, pin bằng `@sha256:<digest-thuc>` từ registry đáng tin. **Không sao chép digest giả vào một lệnh định chạy**. Một số VM không có Internet/registry access; khi đó administrator cung cấp image tương đương qua registry lab.

Ứng dụng demo chạy:

```text
python -m http.server 8080 --bind 0.0.0.0
```

Server Python này phục vụ nội dung tĩnh từ working directory và **không có authentication**; chỉ phù hợp làm demo bị giới hạn network loopback, không triển khai Internet/production.

### 9.2. Docker Rootless: khởi động HTTP với ít quyền

**Chỉ chạy nếu đã PASS nhánh A** và `docker context show`/`docker info` xác nhận daemon rootless:

```bash
id -u
docker context show
docker info --format '{{json .SecurityOptions}}'

IMAGE='docker.io/library/python:3.12-alpine'
docker run -d \
  --name rootless-demo \
  --user 1000:1000 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -p 127.0.0.1:18080:8080 \
  "$IMAGE" python -m http.server 8080 --bind 0.0.0.0
```

Các thành phần đáng chú ý:

- `--user 1000:1000`: ứng dụng không chạy UID 0 **bên trong container**; UID host thực tế còn phụ thuộc user namespace mapping.
- `--cap-drop=ALL`: loại bỏ các Linux capabilities mặc định có thể bỏ; không được đồng nhất với toàn bộ cơ chế rootless.
- `--security-opt=no-new-privileges`: yêu cầu không cho quá trình exec nâng thêm quyền theo cơ chế Linux phù hợp.
- `--read-only`: root filesystem read-only; `--tmpfs /tmp` cung cấp vị trí tạm để Python/runtime sử dụng nếu cần.
- `PYTHONDONTWRITEBYTECODE=1`: giảm việc Python cố tạo bytecode cache trên filesystem không ghi được.
- `-p 127.0.0.1:18080:8080`: chỉ publish lên **IPv4 loopback của host lab** ở port cao, chuyển tới port 8080 bên trong container.

Không thêm `--privileged`, host PID/network hoặc socket Docker vào container. Việc publish loopback phải được **kiểm tra bằng lệnh quan sát** trên backend mạng đang dùng; không giả định mọi phiên bản có hành vi giống nhau.

### 9.3. Podman Rootless: khởi động HTTP với ít quyền

**Chỉ chạy nếu đã PASS nhánh B** và `podman info` xác nhận rootless:

```bash
id -u
podman info --format '{{.Host.Security.Rootless}}'

IMAGE='docker.io/library/python:3.12-alpine'
podman run -d \
  --name rootless-demo \
  --user 1000:1000 \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --read-only \
  --tmpfs /tmp \
  -e PYTHONDONTWRITEBYTECODE=1 \
  -p 127.0.0.1:18080:8080 \
  "$IMAGE" python -m http.server 8080 --bind 0.0.0.0
```

Với Podman, backend rootless networking có thể là `pasta`, `slirp4netns` hoặc cơ chế được distro/runtime chọn. Chúng có khác biệt về tốc độ, source IP, DNS, IPv6 và cách publish port. **Không cần ép `--network=host`** để sửa lỗi không kết nối được HTTP demo.

Nếu container thất bại ở bước tạo vì thiếu UID/GID mapping, storage driver hoặc LSM restriction, **không chuyển sang `sudo podman run`**; quay lại preflight rootless và chẩn đoán.

### 9.4. Kiểm tra ứng dụng có thực sự chạy

Tùy engine đã chọn, chạy **một** nhóm lệnh:

```bash
# Docker Rootless:
docker ps --filter name=rootless-demo
docker logs rootless-demo

# Hoặc Podman Rootless:
podman ps --filter name=rootless-demo
podman logs rootless-demo
```

Kiểm tra kết nối từ chính host VM lab:

```bash
curl --max-time 5 -fsSI http://127.0.0.1:18080/

# Nếu có ss, xem listener trên host:
ss -lnt | grep ':18080' || true
```

**Kỳ vọng:** HTTP response thành công nếu container, image, backend mạng và port forward đều phù hợp. `ss` có thể thấy listener của helper user-space rootless thay vì Python trực tiếp, do việc forward port được xử lý khác nhau theo backend.

**Không dùng `curl http://IP_PUBLIC:18080` như test thành công:** bài lab có mục tiêu giới hạn trên loopback, không mở dịch vụ ra địa chỉ ngoài.

### 9.5. Kiểm tra danh tính và capability sets từ bên trong

```bash
# Docker Rootless:
docker exec rootless-demo sh -c '
  id
  cat /proc/self/uid_map
  cat /proc/self/gid_map
  grep -E "^(Name|Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):" /proc/self/status
'

# Hoặc Podman Rootless:
podman exec rootless-demo sh -c '
  id
  cat /proc/self/uid_map
  cat /proc/self/gid_map
  grep -E "^(Name|Uid|Gid|NoNewPrivs|Cap(Inh|Prm|Eff|Bnd|Amb)):" /proc/self/status
'
```

Kỳ vọng về ý nghĩa:

1. `id` bên trong thể hiện UID/GID được yêu cầu cho **tiến trình shell mới**; server Python có thể được kiểm tra riêng qua `/proc/1/status`.
2. `uid_map`/`gid_map` thể hiện ánh xạ của user namespace; không nhất thiết có cùng hai dòng như ví dụ ở phần 3.
3. `NoNewPrivs: 1` được kỳ vọng khi chính sách đó được áp có hiệu lực.
4. `CapEff` có thể bằng 0 do `--cap-drop=ALL`, nhưng cần đọc cùng `CapPrm`, `CapBnd`, `CapAmb`; không suy chỉ từ chuỗi hex bằng mắt.
5. Shell được `exec` vào container có thể có một số thuộc tính khác so với app PID 1, vì vậy quan sát **cả hai** nếu đang lập báo cáo kiểm chứng.

Để đọc **PID 1** của container, thay `/proc/self/status` bằng `/proc/1/status` nếu quyền cho phép. Với image distroless không có shell, dùng công cụ quan sát runtime được phê duyệt; không thêm công cụ debug không cần thiết vào image production.

### 9.6. Rootless Docker: đối chiếu daemon; rootless Podman: đối chiếu user

**Docker Rootless:**

```bash
docker context show
docker context inspect rootless
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
```

**Podman Rootless:**

```bash
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman info --debug
```

Một container report `uid=1000` không chứng minh Docker daemon đã rootless. Bằng chứng cần kết hợp **CLI endpoint, security options, process owner và user namespace mapping**.

### 9.7. Dọn tài nguyên đúng phạm vi

Chọn lệnh theo engine được dùng:

```bash
# Docker Rootless:
docker stop rootless-demo
docker rm rootless-demo

# Hoặc Podman Rootless:
podman stop rootless-demo
podman rm rootless-demo
```

Lệnh trên chỉ dừng và xóa đúng container tên `rootless-demo` trong engine hiện tại. Nếu container đã được xóa do thao tác trước, lệnh báo not found là bình thường. **Không** dùng `docker system prune -a --volumes` hoặc `podman system reset` để dọn lab: các lệnh đó có thể xóa dữ liệu/container/volume khác của user.

Không xóa user service/socket/rootless storage toàn bộ khi có workload khác dùng chung một user account. Dọn riêng image/lab volume chỉ sau khi xác nhận chủ sở hữu và phạm vi.

## 10. Rootless networking: cổng, DNS, địa chỉ nguồn và giới hạn

### 10.1. Vì sao cổng dưới 1024 có thể khó bind?

Trên Linux, việc bind **privileged ports** (thường là TCP/UDP nhỏ hơn 1024) của tiến trình host không đặc quyền tùy thuộc `net.ipv4.ip_unprivileged_port_start` trong network namespace liên quan và capability `CAP_NET_BIND_SERVICE` nếu cần.

Trong rootless networking, một helper/user process có thể phải bind cổng host. Vì thế:

- Container có thể listen cổng 80 **bên trong user/network namespace** nhưng không thể publish trực tiếp host port 80 bằng user thường.
- Container có thể dùng `-p 8080:80` để publish host port cao mà vẫn cho app nghe 80 bên trong.
- Có hệ thống đã đặt `ip_unprivileged_port_start` thấp hơn mặc định, nên kết quả cụ thể phải được kiểm tra, không kết luận tuyệt đối.

**Ưu tiên:** dịch vụ rootless bind `127.0.0.1:8080` hoặc `:18080`; cho reverse proxy/Ingress được quản lý riêng xử lý HTTPS/80/443.

Không tự đặt `net.ipv4.ip_unprivileged_port_start=0` hoặc `setcap cap_net_bind_service` trên rootless networking helper **cho cả host** chỉ để làm bài lab. Các thay đổi đó có phạm vi bảo mật lớn hơn mục tiêu bài học và phải được administrator review nếu thật sự cần.

### 10.2. Host port và container port không giống nhau

```text
HTTP client của VM lab
    |
    | http://127.0.0.1:18080
    v
Rootless port forwarding / network helper
    |
    | container port 8080
    v
Python HTTP server (user 1000 bên trong container)
```

`-p 127.0.0.1:18080:8080` có ba ý: host bind address, host port và container port. Không cần root để bind port cao theo cấu hình thông dụng.

Nếu ứng dụng container bind **chỉ 127.0.0.1 trong network namespace riêng**, port forwarding từ bên ngoài namespace có thể không tới được theo cách bạn kỳ vọng. Trong bài lab, Python server được chạy `--bind 0.0.0.0` **bên trong container**, còn host bind vẫn là 127.0.0.1; đây là hai phạm vi mạng khác nhau.

### 10.3. Hạn chế networking giữa các backend

| Chủ đề | Điều cần quan sát | Vì sao không nên suy đoán |
|---|---|---|
| Host source IP | Log HTTP ghi địa chỉ nào? | RootlessKit, slirp4netns và pasta có thể xử lý NAT/forwarding khác nhau |
| DNS | Container có resolve được tên được phép? | Backend, proxy, DNS config/namespace và policy OS khác nhau |
| IPv6 | Có được cấu hình và publish đúng không? | Không phải backend/version nào cũng hỗ trợ giống nhau |
| ICMP/ping | Ping có thành công không? | Linux ping socket, sysctl, capability và helper có thể khác |
| UDP/multicast | Ứng dụng dùng protocol nào? | Tính năng/hiệu năng của rootless network khác native bridge |
| Throughput/latency | Tốc độ với lưu lượng hợp lệ? | User-space network forwarding có overhead theo môi trường |
| Network isolation | Container có đường egress nào? | Rootless **không thay** firewall, mTLS, app auth hay policy tenant |

Nếu cần benchmark, đo trong VM lab với test tool hợp lệ, ghi kernel/engine/backend/arch và workload; không tuyên bố “Podman nhanh hơn Docker” hoặc ngược lại chỉ từ một phép ping.

## 11. Rootless storage và quyền file khi bind mount

### 11.1. Vì sao file ownership trông “lạ”?

Một file tạo bởi container UID 1000 có thể được nhìn từ host như subordinate UID khác, tùy ánh xạ. Ngược lại, thư mục trong `$HOME` của user host có thể không writable với UID/GID bên trong container nếu container sử dụng mapping không trùng.

Ví dụ:

| Quan sát | Giải thích có thể |
|---|---|
| App đọc được bind mount nhưng không ghi được | Mode/owner khác với UID map, rootfs/mount read-only hoặc LSM |
| Host thấy owner là số UID lớn | File được tạo dưới subordinate UID của user namespace |
| `chown` trong container báo không được phép | UID/GID mục tiêu chưa được map hoặc filesystem/mount policy giới hạn |
| Podman `--userns=keep-id` làm kết quả khác | Cơ chế ánh xạ host UID/GID của user vào user namespace khác default |
| Container dùng named volume chạy được, bind mount thất bại | Volume do runtime quản lý có owner/layout phù hợp hơn |

Không “sửa” bằng `chmod -R 777` hoặc `sudo chown -R` trên thư mục user/production. Làm như vậy có thể mở dữ liệu cho tài khoản khác hoặc hỏng storage của container.

### 11.2. Bắt đầu với volume riêng, không với host filesystem

Trong lab, nên dùng **named volume** cho dữ liệu ghi tạm thay vì mount đường dẫn host nhạy cảm:

```bash
# Docker Rootless:
docker volume create rootless-lab-data
docker volume inspect rootless-lab-data

# Hoặc Podman Rootless:
podman volume create rootless-lab-data
podman volume inspect rootless-lab-data
```

Chỉ tạo và kiểm tra volume, không cần ghi dữ liệu thật. Sau khi kết thúc và xác nhận volume không còn được container khác sử dụng:

```bash
# Docker:
docker volume rm rootless-lab-data

# Hoặc Podman:
podman volume rm rootless-lab-data
```

**Không dùng `--volumes` với lệnh prune toàn engine.** Khi có lỗi ownership trong volume có dữ liệu, xác minh UID/GID map, mode, mount options, SELinux/AppArmor trước khi sửa.

### 11.3. Bind mount và Podman `keep-id`

Podman có những chế độ user namespace như `--userns=keep-id` để thuận tiện khi làm việc với dữ liệu thuộc user host. Việc áp dụng có phụ thuộc image user, subuid/subgid và version runtime.

Ví dụ minh họa trên **thư mục lab không chứa dữ liệu nhạy cảm** (chạy bằng Podman rootless):

```bash
mkdir -p "$HOME/rootless-lab-share"
chmod 700 "$HOME/rootless-lab-share"

# Image chỉ đọc dữ liệu; command hiển thị mapping và quyền đường dẫn.
podman run --rm \
  --userns=keep-id \
  --cap-drop=ALL \
  --security-opt=no-new-privileges \
  --mount "type=bind,src=$HOME/rootless-lab-share,dst=/data,readonly" \
  docker.io/library/alpine:3.21 \
  sh -c 'id; ls -ld /data; cat /proc/self/uid_map'
```

Đây là ví dụ thử nghiệm với tag có thể thay đổi; môi trường cần dùng image digest được duyệt nếu yêu cầu reproducibility. `--mount ... readonly` bảo đảm command chỉ đọc dữ liệu ở `/data`; mode host `0700` vẫn có thể tạo khác biệt theo user namespace mapping.

Trên host bật SELinux enforcing, Podman bind mount có thể cần chính sách nhãn phù hợp (`:Z` hoặc `:z` với cú pháp volume tương ứng), nhưng **relabel đường dẫn host có thể gây ảnh hưởng ứng dụng khác**. Chỉ điều chỉnh nhãn cho thư mục lab do mình sở hữu và theo hướng dẫn nền tảng; không relabel `$HOME` toàn bộ hoặc thư mục shared của nhiều người.

### 11.4. Dùng `fuse-overlayfs` khi nào?

Rootless storage có thể dựa trên overlayfs được kernel hỗ trợ hoặc helper `fuse-overlayfs` tùy kernel/runtime. Nếu graph driver báo lỗi:

1. Đọc `podman info` hoặc `docker info` để xác định driver/backing filesystem.
2. Xem phiên bản kernel/overlayfs, FUSE availability, quyền user namespace và mount policy.
3. Kiểm tra storage root nằm trên filesystem được engine hỗ trợ; home trên NFS hoặc kiểu remote filesystem khác có thể gặp hạn chế.
4. Để administrator cài/chọn driver được distro hỗ trợ; không tự chỉnh kernel module, setuid helper hoặc mount option production.

Một số hệ thống cần `fuse-overlayfs`, số khác chạy rootless với kernel overlayfs hiện đại. **Không bắt buộc mọi máy rootless phải dùng FUSE**, và thay storage driver thiếu kế hoạch có thể làm dữ liệu image/volume không còn truy cập theo cách cũ.

## 12. Rootless và cgroups: tài nguyên vẫn phải được kiểm soát

Rootless không đồng nghĩa một tiến trình sẽ bị giới hạn CPU/memory/PIDs tự động. Các bộ điều khiển cgroup là một lớp độc lập giúp giảm DoS/noisy neighbor.

### 12.1. Vì sao cgroups trong rootless có thể bị giới hạn?

Trên Linux cgroup v2, việc user không đặc quyền được thao tác resource controllers thường cần **delegation** từ systemd/cgroup parent. Rootless Docker đặc biệt có những ràng buộc cgroup tùy version, cgroup v2 và systemd. Podman rootless cũng cần lựa chọn cgroup manager/controller được môi trường hỗ trợ.

Một số trường hợp:

- `docker run --memory` được CLI chấp nhận nhưng hạn chế thực tế có thể bị bỏ qua hoặc báo không hỗ trợ nếu cgroup setup không phù hợp.
- `podman run --pids-limit` có thể phụ thuộc cgroup controller và quyền delegation.
- Một VM hỗ trợ rootless container nhưng không hỗ trợ đầy đủ hạn mức CPU/I/O như host rootful.
- Dung lượng storage, kernel PID limit và tài nguyên toàn host vẫn cần quản trị.

**Không đánh giá rootless “đã sẵn sàng multi-tenant” chỉ vì một container chạy được.** Kiểm tra controller và giới hạn thật trên môi trường sẽ vận hành.

### 12.2. Đọc cgroups từ host và container

```bash
# Host Linux lab:
stat -fc '%T' /sys/fs/cgroup
cat /sys/fs/cgroup/cgroup.controllers 2>/dev/null || true

# Docker Rootless:
docker info | grep -i -E 'Cgroup|Rootless' || true

# Hoặc Podman Rootless:
podman info --debug
```

Trong container đã được tạo và chưa bị xóa, có thể đọc `/proc/self/cgroup` và những file cgroup mà runtime cho phép quan sát. Đường mount/cgroup namespace có thể làm kết quả khác với host. Không giả định container luôn có quyền đọc mọi file trong `/sys/fs/cgroup`.

### 12.3. Ví dụ test resource limit theo cách vô hại

Trong môi trường lab, có thể tạo một container ngắn chạy `sleep` với memory/PID limits. **Các lệnh minh họa cần image đã được phê duyệt và engine đã kiểm chứng rootless.**

```bash
# Docker Rootless:
docker run --rm \
  --network=none \
  --memory=128m \
  --pids-limit=32 \
  --cap-drop=ALL \
  docker.io/library/alpine:3.21 \
  sh -c 'cat /proc/self/cgroup; sleep 2'

# Hoặc Podman Rootless:
podman run --rm \
  --network=none \
  --memory=128m \
  --pids-limit=32 \
  --cap-drop=ALL \
  docker.io/library/alpine:3.21 \
  sh -c 'cat /proc/self/cgroup; sleep 2'
```

Đây **không phải phép đo xác nhận 128 MiB/32 PIDs đã được thực thi**: command `sleep` không tiêu thụ tới giới hạn. Để xác nhận enforcement, cần xem `memory.max`/`pids.max` tại cgroup đúng và các metrics được runtime/node cung cấp; không tạo fork bomb hoặc cố làm OOM host.

Nếu engine cảnh báo controller không được hỗ trợ, **không chạy tiếp workload không tin cậy với giả định limits vẫn có hiệu lực**. Chọn VM/node có cgroup delegation phù hợp hoặc dùng quota và node isolation khác.

### 12.4. Giám sát rootless workload

Các tín hiệu cần có:

| Tín hiệu | Ý nghĩa |
|---|---|
| CPU usage/throttling | Có job vượt ngân sách CPU gây latency không? |
| Memory usage/OOM | Có giới hạn memory thực thi và xảy ra OOM không? |
| PIDs/thread count | Có giới hạn tiến trình và ngăn tạo quá nhiều task không? |
| Disk/ephemeral storage | Có làm đầy home filesystem hoặc overlay store không? |
| Network connections | Port forward/egress đúng nhu cầu và không lộ ra interface khác? |
| Engine/socket health | User service có restart/crash, socket bị truy cập bất thường? |
| Image/runtime/kernel versions | Có CVE mới và version drift không? |

Đối với CI runner chạy code không tin cậy, nên dùng **user account/VM/job isolation riêng** thay vì gom mọi pipeline vào một daemon rootless dùng chung credential và image cache.

## 13. Rootless và Linux security hardening phải đi cùng nhau

### 13.1. Rootless không thay user trong ứng dụng

Một image được chạy dưới rootless engine vẫn có thể khởi động entrypoint bằng `UID 0` **bên trong user namespace**. Điều đó không phải host UID 0, nhưng chương trình vẫn có thể được hưởng các quyền trong namespace, và việc chạy non-root **bên trong** là một lớp giảm quyền bổ sung.

Baseline cho workload HTTP thường gồm:

| Kiểm soát | Ví dụ | Tác dụng |
|---|---|---|
| App UID/GID | `--user 1000:1000` hoặc Dockerfile `USER` | Giảm thao tác bằng UID 0 trong container |
| Capabilities | `--cap-drop=ALL` | Bỏ các đặc quyền kernel không cần |
| No new privileges | `--security-opt=no-new-privileges` | Giới hạn nhận thêm quyền khi exec |
| Seccomp | Runtime default phù hợp, custom có kiểm thử | Giảm syscall attack surface |
| LSM | AppArmor/SELinux profile phù hợp host | Bảo vệ đối tượng/tài nguyên theo policy |
| Filesystem | `--read-only` và volume riêng chỉ ở nơi cần | Giảm khả năng sửa root filesystem |
| Networking | Bind loopback, egress controls, TLS/app auth | Giảm phơi nhiễm dịch vụ |
| Resources | CPU/memory/PIDs/storage limits được kiểm chứng | Giảm resource exhaustion |
| Image | Registry đáng tin, pin digest, quét CVE/SBOM | Giảm rủi ro supply-chain và dependency |

Chỉ bật `--privileged` để giải quyết một lỗi file/mount làm giảm ý nghĩa của hardening và có thể tạo các quyền không cần, ngay cả trong rootless mode.

### 13.2. Bảo vệ Docker rootless socket và Podman user socket

| Socket | Đường dẫn thường gặp | Điều cần nhớ |
|---|---|---|
| Rootful Docker | `/var/run/docker.sock` | Quyền điều khiển daemon rootful rất nhạy cảm đối với host |
| Rootless Docker | `$XDG_RUNTIME_DIR/docker.sock` | Có thể điều khiển container/storage/credential của user rootless |
| Rootless Podman API | `$XDG_RUNTIME_DIR/podman/podman.sock` nếu bật | Chỉ bật khi API thật sự cần; bảo vệ quyền truy cập và user session |

Không mount các socket này vào container CI không tin cậy, dù là “rootless”. Một người chiếm được socket user có thể thao tác engine/container store và đọc dữ liệu mà user đó có quyền truy cập.

**Quyền socket không thể được thay bằng một cờ `--cap-drop=ALL` cho client container**: client vẫn có thể gửi API request tới daemon thông qua socket nếu được mount và phép truy cập OS cho phép.

### 13.3. Secrets và credential khi chạy rootless

Rootless engine lưu nhiều dữ liệu dưới home user. Rủi ro thường gặp:

- Để registry token nằm trong file config user không được bảo vệ.
- Mount `$HOME` vào container để “tiện đọc source”, kéo theo SSH key, cloud credentials hoặc file cấu hình khác.
- Dùng cùng user rootless engine cho job CI T3 và release/signing job T1.
- Cho container ghi vào thư mục lưu SSH agent socket hoặc user runtime directory.
- In config hoặc `podman info --debug` công khai làm lộ đường dẫn và metadata nội bộ.

Thực hành tốt:

1. Tách user/VM/job identity theo trust boundary.
2. Chỉ mount thư mục dữ liệu lab cần thiết; không bind toàn bộ home.
3. Dùng registry credential phạm vi tối thiểu, TTL ngắn và cơ chế store theo nền tảng.
4. Không đưa secret vào Dockerfile `ARG`/`ENV` theo cách làm tồn tại trong image history.
5. Nếu phát hiện rootless user account bị chiếm, đánh giá tất cả containers, cache, volume, sockets và credential của user đó.

### 13.4. Patch kernel và helper rootless

Rootless vẫn dựa vào **Linux kernel, runc/crun, containerd/Podman, RootlessKit, slirp4netns/pasta, fuse-overlayfs, libseccomp, uidmap helper**, tùy stack.

Cần:

- Inventory phiên bản host và runtime; đọc advisory của distro và upstream.
- Xác minh bản vá **đã áp dụng** chứ không chỉ có gói mới được cài; kernel update có thể cần reboot.
- Giữ `newuidmap`/`newgidmap` từ gói được quản lý; không đổi setuid bits bừa bãi.
- Đánh giá CVE user namespace và đường I/O/network khác nhau theo backend.
- Kiểm thử lại port mapping, file ownership, cgroups và LSM khi nâng kernel/runtime.

**Kết luận:** Rootless là một lớp bảo vệ trong chiến lược DevSecOps, không cho phép bỏ các biện pháp khác vì cảm giác “engine không còn root nên an toàn tuyệt đối”.

## 14. Troubleshooting: tìm đúng nguyên nhân, không sửa bằng `sudo`

### 14.1. Bảng lỗi thường gặp

| Triệu chứng | Khả năng thường gặp | Cách xử lý được khuyến nghị |
|---|---|---|
| `dockerd-rootless-setuptool.sh: command not found` | Thiếu gói Docker rootless extras/PATH | Xác nhận package/repository/version hỗ trợ |
| `newuidmap`/`newgidmap` không có | Thiếu gói uidmap hoặc helper không ở PATH | Nhờ administrator cài gói đáng tin cậy |
| Không tạo user namespace | Kernel/LSM/system policy, `max_user_namespaces`, subordinate IDs | Kiểm tra `unshare`, sysctl, AppArmor/SELinux và logs theo quyền |
| `systemctl --user` không kết nối được bus | Không có user session/logind, thiếu dbus-user-session | Đăng nhập trực tiếp, kiểm tra user manager, hỏi admin |
| `XDG_RUNTIME_DIR` rỗng hoặc sai owner | Phiên đăng nhập không tạo runtime dir | Không gán sang root; sửa user session theo distro |
| Docker CLI vẫn nói về rootful daemon | Context hoặc `DOCKER_HOST` sai | Kiểm tra context/endpoint/`docker info` trước khi chạy |
| Rootless Docker socket không tồn tại | User service chưa chạy hoặc đã lỗi | `systemctl --user status docker`, logs trong lab |
| Podman rootless storage khác `sudo podman` | Hai image stores độc lập | Luôn chạy Podman với user thường trong bài lab |
| Pull image thất bại | Registry auth, TLS CA, DNS/egress policy | Kiểm tra nguồn image, network, login được duyệt |
| Port `80` báo permission denied | Host privileged port policy hoặc helper | Dùng host port 18080, reverse proxy được quản lý |
| Published port không kết nối được | Sai listen address, rootless port forwarding, firewall | Kiểm tra container logs, `ss`, bind loopback và backend |
| Bind mount `Permission denied` | UID/GID map, mode, SELinux hoặc read-only | Kiểm tra `id`, `stat`, mount flags, LSM logs |
| Overlay storage không mount được | Kernel/storage/FUSE/remote filesystem | Xem engine storage config, vendor hỗ trợ |
| CPU/memory limits không hiệu lực | Cgroup v1 hoặc thiếu cgroup delegation | Xác minh cgroup v2/controller và user systemd |
| Container có `uid=0` bên trong | Mapping về host không hiểu đúng | Xem `/proc/self/uid_map`, UID host và daemon user |
| `NoNewPrivs` không như kỳ vọng | Cấu hình/tiến trình được đo khác | Xem command, runtime policy, `/proc/1/status` |

Không nên giải quyết mọi lỗi bằng `--privileged`, `sudo docker`, `sudo podman`, `chmod 777`, tắt LSM hoặc hạ thấp bảo vệ kernel.

### 14.2. Cây chẩn đoán nhanh

```mermaid
flowchart TD
  A["Lỗi trong rootless lab"]
  B{"Engine không khởi động?"}
  C["Xem user session, subuid/gid, newuidmap, sysctl/LSM"]
  D{"Container không tạo được?"}
  E["Xem runtime, image, storage, UID map"]
  F{"HTTP không kết nối?"}
  G["Xem bind address, port, network helper, curl/ss"]
  H{"App thiếu quyền file?"}
  I["Xem UID mapping, mount, SELinux/AppArmor"]
  J["Xem cgroup limits, logs, app behavior"]
  A --> B
  B -->|"Có"| C
  B -->|"Không"| D
  D -->|"Có"| E
  D -->|"Không"| F
  F -->|"Có"| G
  F -->|"Không"| H
  H -->|"Có"| I
  H -->|"Không"| J
```

### 14.3. Ghi nhận lỗi an toàn

Trong báo cáo lab, lưu:

```text
OS / distro / kernel:          <ghi từ VM lab>
User UID/GID (không phải root):<ghi>
Engine và version:            <Docker Rootless hoặc Podman Rootless>
UID/GID mapping:              <trích đoạn không nhạy cảm>
User namespace preflight:     <PASS/FAIL + lý do>
Context/socket/endpoint:      <đã xác minh rootless?>
Rootless security mode:       <bằng chứng thực tế>
Image:                        <tag/digest đã duyệt>
Run command:                  <không kèm credential>
Failure:                      <log/errno ngắn>
Hypothesis:                   <nguồn lỗi có bằng chứng>
Mitigation:                   <sửa tối thiểu>
Retest:                       <PASS/FAIL>
```

Đừng đưa output chứa token/registry password, environment secrets hoặc nội dung home directory nhạy cảm vào tài liệu chia sẻ rộng. Thông báo lỗi “permission denied” chưa đủ để kết luận thiếu capability hoặc user namespace.

## 15. Kiểm thử dương tính và âm tính sau khi thiết lập

### 15.1. Các trường hợp hợp lệ phải thành công

| Ca thử | Kỳ vọng | Cách kiểm chứng |
|---|---|---|
| Chạy CLI không `sudo` | Client giao tiếp đúng rootless engine hoặc Podman rootless | Context/`podman info`, UID của user |
| Tạo container HTTP demo | Container chạy và tạo log | `ps`, `logs` |
| HTTP loopback `18080` | Nhận HTTP response khi lab còn chạy | `curl -fsSI` |
| Image không cần host secret | Container chạy mà không mount home/socket host | `inspect` và command/manifest |
| App UID 1000 và no-new-privileges | Có bằng chứng ở tiến trình đúng | `id`, `/proc/1/status` |
| Dọn đúng demo container | HTTP dừng, container không còn | `ps -a` và `curl` thất bại phù hợp |

Nếu app không chạy do một lệnh thử không tương thích image, sửa **cách khởi tạo app** trước khi thay đổi bảo mật nền tảng.

### 15.2. Các trường hợp không được phép phải bị từ chối theo thiết kế

| Ca kiểm thử | Kết quả cần diễn giải | Điều không nên làm |
|---|---|---|
| User không có quyền Docker rootful socket | Không thể điều khiển rootful daemon qua socket đó | Không thêm user vào group `docker` chỉ để bài lab PASS |
| Rootless container cố bind trực tiếp host port thấp | Có thể bị chặn tùy kernel/sysctl/backend | Không đổi sysctl toàn host để ép kết quả |
| Container không được mount thư mục secret user | Không thấy secret nếu không được cấp đường truy cập | Không mount `$HOME` để chứng minh có thể đọc |
| Container non-root/drop ALL làm thao tác privileged không cần | Bị chặn theo cơ chế thích hợp | Không thử thao tác phá host hoặc exploit kernel |
| Khai báo host port loopback | Không công khai listener lên external interface | Không mở firewall hoặc `--network host` để tiện test |

**Phân biệt "bị chặn" với "không có khả năng":** một thao tác vốn không cần capability có thể vẫn thành công dù `CapEff=0`; ví dụ ứng dụng dùng TCP thường. Test phải chọn thao tác có kỳ vọng chính xác theo kernel/runtime, không dùng `ping`/port 80 làm bằng chứng chung cho mọi distro.

### 15.3. Câu hỏi kiểm chứng then chốt

Khi một báo cáo ghi **“đã chạy Docker rootless”**, hãy yêu cầu chứng cứ theo thứ tự:

1. `id -u` host là bao nhiêu?
2. Docker context/endpoint nào đang dùng? Có biến `DOCKER_HOST`/`DOCKER_CONTEXT` ghi đè không?
3. `docker info` server báo những security options gì? Data root nào?
4. Daemon đang chạy dưới user host nào?
5. `uid_map`/`gid_map` của container là gì?
6. Container chạy quyền gì ở PID 1, có `NoNewPrivs`/capability limits không?
7. Port, filesystem và resource limits được xác minh ra sao?

Đối với **Podman rootless**, thay câu hỏi context/daemon bằng `podman info`/user namespace và câu hỏi socket API chỉ khi dùng API; không dựng yêu cầu Docker daemon lên một hệ thống không có daemon.

## 16. So sánh vận hành Docker Rootless và Podman Rootless

| Tình huống | Docker Rootless | Podman Rootless |
|---|---|---|
| Khởi động container | Cần user daemon hoạt động và CLI nối đúng context | CLI có thể tự tạo container; không bắt buộc API daemon |
| Chạy ứng dụng lâu dài | Quản lý rootless daemon service và restart policy phù hợp | Có thể quản lý bằng systemd user/Quadlet nếu hỗ trợ |
| Multi-user | Mỗi user có daemon/data root/socket riêng nếu thiết kế như vậy | Mỗi user có rootless storage/containers riêng |
| Storage | Data root user-owned, snapshotter/overlay phù hợp | Graph root user-owned, overlay/fuse tùy môi trường |
| Publish port | RootlessKit/network helper và host port privilege | Pasta/slirp4netns/rootless port handling tùy version |
| Resource limits | Cgroup v2 + systemd delegation có ý nghĩa | Cgroup manager/delegation cũng cần kiểm chứng |
| API socket | Rootless Docker daemon socket mặc định được sử dụng | Podman user socket chỉ khi cần API service |
| CI/job isolation | Dùng daemon/socket riêng theo runner và phân tách identity | Có thể chạy CLI theo job/user; vẫn cần VM/sandbox khi code không tin cậy |
| Ưu tiên lựa chọn | Workflow đã dựa mạnh vào Docker Engine API và muốn giảm quyền daemon | Workflow muốn Podman CLI dưới user thường và systemd integration |

Không xếp hạng “Docker hay Podman an toàn hơn tuyệt đối”. Kết quả phụ thuộc **kernel, runtime versions, user IDs, policy, socket exposure, image, sandbox, cgroups và nghiệp vụ**. Cả hai đều có thể bị cấu hình sai.

## 17. Tích hợp rootless vào DevSecOps và Kubernetes

### 17.1. Đặt rootless vào đúng vòng đời container

Mô-đun DEVSECOPS_CONTAINER_SECURITY hướng đến bảo vệ từ image build, phân phối, registry, SBOM đến runtime, Linux privileges, Pod policy, monitoring và incident response. Rootless chủ yếu làm giảm quyền **của môi trường chạy/build container trên host**, nhưng có liên quan nhiều bước:

| Giai đoạn | Cách ứng dụng rootless | Kiểm soát bổ sung bắt buộc xem xét |
|---|---|---|
| Build | Docker/Podman rootless builder dưới user/runner riêng | Không mount host daemon socket, giới hạn credential, kiểm soát cache và dependency |
| Image design | Dockerfile sử dụng `USER` non-root, filesystem ít writable | Scan CVE, SBOM, digest/signature, build provenance |
| Registry | User runner chỉ có push/pull đúng repository | Token ngắn hạn, không lộ credential trong cache/log |
| Deploy | Xác nhận môi trường thực sử dụng runtime/rootless như thiết kế | Kubernetes admission, service account, network/storage |
| Runtime | Giảm host-root quyền daemon/container | Capabilities, seccomp, LSM, cgroup limits, kernel patching |
| Monitoring | Theo dõi user-owned daemon/socket, container lifecycle, logs, node pressure | Audit, SLO, resource and policy drift |
| Incident response | Khoanh vùng tất cả dữ liệu/credential thuộc rootless user | Thu thập evidence, rotate secrets, rebuild user/VM/runner từ nguồn sạch |

### 17.2. CI runner dùng rootless có an toàn trước code chưa tin cậy?

**Chưa đủ để kết luận.** Nếu CI chạy code từ PR không tin và dùng chung:

- User account với release pipeline.
- Rootless Docker/Podman socket đã có credential registry.
- Home directory chứa SSH key hoặc cloud token.
- Cache/volume dùng chung với build tin cậy.
- VM/host với dịch vụ dữ liệu nhạy cảm.

thì code T3 có thể ảnh hưởng tài sản của cùng user và có thể khai thác rủi ro kernel/runtime còn tồn tại.

Mô hình an toàn hơn:

1. Runner **ephemeral** theo job hoặc nhóm tin cậy, không tái sử dụng credential lâu dài.
2. Dùng user, rootless engine/socket, workspace, cache và storage **tách khỏi release/signing**.
3. Không mount rootful socket hoặc socket của user khác vào job.
4. Giới hạn egress, CPU/memory/PIDs/storage và đăng ký log/audit phù hợp.
5. Với mã chưa tin và rủi ro cao, xem xét VM/microVM hoặc sandbox và node pool riêng.
6. Chỉ đưa artifact sang release stage sau khi policy/scan/provenance xác nhận; quyền ký/đẩy registry nằm ở trust domain khác.

**Rootless không phải sandbox cho mọi kẻ tấn công.** Khi workload có khả năng chạy code tùy ý, mô hình đe dọa phải xét kernel host, các mount, network và identity.

### 17.3. Kubernetes `runAsNonRoot` có phải Docker Rootless không?

**Không.** Trong Kubernetes:

```yaml
securityContext:
  runAsNonRoot: true
  runAsUser: 10001
```

giúp đảm bảo process ứng dụng chạy non-root theo cơ chế Kubernetes/runtime. Cấu hình đó **không tự chuyển kubelet, containerd hoặc runc trên node thành một rootless engine**.

Tương tự:

- `capabilities.drop: ["ALL"]` giảm Linux capabilities được cấp cho container, không tự làm CRI daemon không đặc quyền.
- `allowPrivilegeEscalation: false` hạn chế việc nhận quyền mới qua exec, không tự cấu hình host user namespace.
- Một số phiên bản Kubernetes hỗ trợ cấu hình **Pod user namespaces** trên các tổ hợp runtime/kernel được hỗ trợ; đây là tính năng riêng cần đọc hướng dẫn triển khai và compatibility. Không đồng nhất với Docker Engine rootless trên máy phát triển.
- `RuntimeClass` chọn runtime handler có cấu hình phù hợp, không phải phép biến mọi runtime thành rootless.

Ví dụ Pod security context **chỉ nói về bảo vệ workload**, không phải hướng dẫn cài Docker Rootless trên worker:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: rootless-concepts-example
  namespace: sandbox-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: app
      image: registry.example.com/apps/worker@sha256:REPLACE_WITH_REAL_DIGEST
      resources:
        requests:
          cpu: "100m"
          memory: "128Mi"
        limits:
          cpu: "500m"
          memory: "256Mi"
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Manifest này **không chạy nguyên trạng** vì image digest và namespace chỉ là placeholder. Nó minh họa chính sách Pod, không phải thiết lập daemon rootless.

### 17.4. Quản lý identity và container image

Rootless còn có lợi ích vận hành là phân vùng image store và socket theo user. Nhưng để an toàn thực tế, hãy:

- Pin image digest và hạn chế registry được phép.
- Dùng SBOM để theo dõi package, kernel/runtime vẫn được kiểm kê riêng.
- Quản lý token pull/push trong credential store phù hợp, không bind toàn bộ `~/.docker` hoặc `~/.config/containers` vào container.
- Chia riêng quyền release/signing với quyền chạy test từ PR.
- Rà soát quyền của user host và các nhóm bổ sung; một user “không phải root” nhưng nằm trong group `docker` rootful vẫn có đường đặc quyền mạnh.

## 18. Tình huống thực tế và cách xử lý

### Tình huống A — Docker CLI hiện `rootless` nhưng job dùng rootful daemon

Một kỹ sư cài Docker Rootless thành công, `docker context show` ban đầu là `rootless`. Nhưng script CI đặt `DOCKER_HOST=unix:///var/run/docker.sock`, khiến lệnh Docker sau đó đi qua daemon rootful.

**Điều tra:** Kiểm tra endpoint thực của CLI trong môi trường job, các biến cấu hình và `docker info` từ **chính process pipeline**. Không chỉ dựa vào screenshot context ở terminal cá nhân.

**Khắc phục:** Xóa override sai hoặc truyền explicit context/rootless endpoint theo cơ chế đã phê duyệt. Không cho CI untrusted quyền rootful socket. Viết test fail khi endpoint sai.

**Bài học:** Rootless phải được chứng minh ở **server đang nhận lệnh**, không chỉ ở user của client.

### Tình huống B — Podman chạy dưới sudo “cho nhanh”

Người học có `id -u=1001`, nhưng vì pull image/volume báo lỗi nên đổi sang `sudo podman run`. Container chạy được, song image store và user namespace lúc này không còn cùng điều kiện rootless ban đầu.

**Điều tra:** Đọc lại `podman info` dưới user thường, subuid/subgid, storage permission, registry auth hoặc SELinux. Phân biệt rootful Podman với rootless Podman.

**Khắc phục:** Giải quyết lỗi ở cấu hình user/engine, không đổi mode để vượt kết quả. Báo bài lab chưa PASS nếu chỉ có lệnh `sudo podman` chạy được.

### Tình huống C — UID 0 trong container bị hiểu thành host root

Một reviewer thấy `id` bên trong rootless container in `uid=0(root)` và kết luận buổi thực hành thất bại.

**Điều tra:** Xem `/proc/self/uid_map`, `/proc/self/gid_map` và rootless engine/socket. Thử đối chiếu UID process ngoài host bằng công cụ quản trị được phép.

**Kết luận:** UID 0 **bên trong user namespace** không nhất thiết là UID 0 của host. Tuy nhiên để harden ứng dụng, vẫn có thể yêu cầu UID không phải 0 bên trong container và kiểm tra capabilities/volumes.

### Tình huống D — App không bind được host port 80

Rootless web app cần phục vụ HTTP. Team định hạ `net.ipv4.ip_unprivileged_port_start` toàn host để mở port 80.

**Điều tra:** Xác định app cần host port 80 hay chỉ cần được người dùng truy cập qua gateway. Kiểm tra sysctl/port binding, tính năng backend rootless networking.

**Giải pháp ưu tiên:** Publish trên host port cao, ví dụ `127.0.0.1:18080`, và cho reverse proxy/service gateway được quản lý riêng xử lý 80/443. Nếu bắt buộc dùng port thấp, phải có phương án, quyền và review bảo mật cụ thể của administrator.

### Tình huống E — Bind mount đọc được nhưng không ghi được

Container Python rootless cần viết vào thư mục host user. Nó báo `Permission denied`, dù file có mode `0644` và thư mục `0755`.

**Điều tra:** Đọc `id` của app, `uid_map`/`gid_map`, `stat` owner/mode của host directory, volume mount flags, SELinux/AppArmor policy. Với Podman, xem `--userns=keep-id` có phù hợp không; với Docker, xem user namespace mapping.

**Giải pháp:** Tạo dữ liệu/volume với owner và mapping hợp lý; nếu có thể dùng named volume hoặc thay thiết kế app để không cần ghi vào home host. **Không `chmod 777` và không tắt SELinux**.

### Tình huống F — Memory limit không có hiệu lực

Job trong rootless engine được tạo với `--memory=256m`. Theo dõi thực tế lại cho thấy một số giới hạn không được áp như kỳ vọng.

**Điều tra:** Hệ cgroup v1/v2, systemd user manager, delegation của `memory` controller, thông báo engine và file `memory.max` của đúng cgroup. Chú ý việc chỉ thấy flag trong `inspect` chưa đủ.

**Khắc phục:** Sử dụng OS/runtime hỗ trợ cgroup v2 + delegation theo vendor, tách runner theo VM/user và thiết lập node quota. Không chạy mã không tin cậy trên host shared nếu giới hạn chưa được xác nhận.

### Tình huống G — Docker Rootless mất service khi user đăng xuất

Buổi lab chạy thành công, nhưng sau khi user SSH logout rồi login lại, `docker info` không kết nối được.

**Điều tra:** `systemctl --user status docker`, user session, lingering và socket location. Không đặt `XDG_RUNTIME_DIR` thành giá trị cố định trỏ tới session cũ.

**Khắc phục:** Với workload lab ngắn, start user service khi cần. Nếu cần service tồn tại sau logout, administrator có thể duyệt lingering hoặc một phương án vận hành được quản lý; ghi rõ lý do security và cách cleanup.

### Tình huống H — Rootless user bị đánh cắp registry token

Một container CI dùng rootless engine nhưng vẫn được mount thư mục cấu hình credential của host user, dẫn đến token có khả năng bị đọc.

**Điều tra:** Xem mount list, image/command, identity đang dùng, log và runtime/socket exposure. Xác định token còn hiệu lực và quyền push/pull.

**Khắc phục:** Thu hồi/rotate token theo quy trình, xóa mount nhạy cảm, dùng credential scope ngắn hạn và tách user/job trust domain. Không coi rootless là biện pháp giải quyết lộ secret **nếu chính secret đã được mount vào container**.

## 19. Bài tập thực hành và câu hỏi củng cố

### Bài tập 1 — Phân biệt các chế độ

Điền đúng/sai và giải thích:

1. “`USER 10001` trong Dockerfile tự làm Docker daemon rootless.”
2. “Docker rootful có `userns-remap` đồng nghĩa daemon không còn quyền root.”
3. “Podman chạy bằng user thường thường không cần rootful daemon.”
4. “`uid=0` bên trong rootless user namespace chắc chắn là host root.”
5. “Chạy rootless không cần vá Linux kernel hoặc runc.”
6. “Cho CI truy cập rootless socket không tạo rủi ro gì.”
7. “`--cap-drop=ALL` và `--security-opt=no-new-privileges` là các lớp bổ sung cho rootless.”

**Gợi ý:** Câu 3 và 7 mô tả các nguyên tắc đúng trong điều kiện tương ứng; các câu còn lại sai như khẳng định tuyệt đối.

### Bài tập 2 — Viết preflight checklist cho VM

Hãy thu thập lệnh và kết quả:

```text
Host OS / arch / kernel:         ______________________
User / UID/GID:                ______________________
Subuid / subgid ranges:        ______________________
newuidmap / newgidmap:         ______________________
User namespace allowed?        ______________________
Cgroup version/delegation:     ______________________
XDG_RUNTIME_DIR:               ______________________
Engine chosen:                 Docker / Podman
Relevant software versions:   ______________________
```

Khi một điều kiện chưa đủ, ghi `BLOCKED` và chỉ ra nhóm admin phải hỗ trợ. Không tự thay sysctl/LSM hoặc dải subordinate ID.

### Bài tập 3 — Phân tích UID map

Cho mapping giả định:

```text
         0       1001          1
         1     231072      65536
```

Hãy trả lời:

1. UID 0 trong namespace ánh xạ tới host UID nào?
2. UID 1000 trong namespace ánh xạ tới host UID nào?
3. Vì sao container UID 0 không thể tự coi là host UID 0?
4. Nếu container tạo file dưới UID 1000 vào bind mount, host có thể thấy owner nào (trong trường hợp filesystem và mapping cho phép)?
5. Vì sao vẫn cần kiểm tra `gid_map` và host permissions?

**Gợi ý tính toán:** UID 1000 nằm trong đoạn bắt đầu từ container UID 1, nên host UID tương ứng bằng `231072 + (1000 - 1)` trong ví dụ này. Kết quả còn chịu ràng buộc bởi mount/ID-mapped filesystem và user namespace mà engine thực tế sử dụng.

### Bài tập 4 — Chứng minh Docker Rootless thật

Người học chạy:

```bash
id -u
docker context show
docker info --format '{{json .SecurityOptions}}'
docker info --format '{{.DockerRootDir}}'
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
```

Hãy viết một đoạn kết luận **chỉ dựa trên output thật**: rootless hay chưa rõ? Context nào? Có dấu hiệu rootful socket? Những kiểm tra nào còn thiếu để kết luận chắc chắn?

**Không được trả lời “PASS” chỉ vì `id -u` của Docker client khác 0.**

### Bài tập 5 — Chứng minh Podman Rootless thật

Chạy không `sudo`:

```bash
id -u
podman info --format '{{.Host.Security.Rootless}}'
podman unshare cat /proc/self/uid_map
podman unshare cat /proc/self/gid_map
```

Lập báo cáo so sánh UID host với UID trong namespace. Nếu Podman báo lỗi mapping, nêu các nhóm nguyên nhân và ai có quyền xử lý.

### Bài tập 6 — Review lệnh chạy container

Lệnh demo chưa an toàn:

```bash
# CHỈ ĐỂ PHÂN TÍCH; không chạy nguyên mẫu:
sudo docker run --privileged \
  -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$HOME:/host-home" \
  -p 0.0.0.0:80:80 \
  IMAGE_UNREVIEWED
```

**Yêu cầu:** Tìm ít nhất sáu vấn đề (daemon rootful, privileged, socket, home mount, bind public/port thấp, image không được kiểm duyệt, thiếu giới hạn). Viết lại ý định theo rootless, non-root, drop ALL, no-new-privileges, port loopback 18080, filesystem chỉ đọc và image được phê duyệt. Giải thích điều nào rootless giúp giảm rủi ro và điều nào vẫn phải sửa riêng.

### Bài tập 7 — Troubleshooting theo triệu chứng

Ghép nguyên nhân khả dĩ và bước kiểm tra:

| Triệu chứng | Các dữ kiện cần thu |
|---|---|
| `systemctl --user` báo không có bus | ? |
| `dockerd-rootless-setuptool.sh` báo thiếu subordinate IDs | ? |
| `sudo podman` chạy được, `podman` không chạy | ? |
| Bind port 80 thất bại | ? |
| Container rootless không ghi được host directory | ? |
| `--memory` không được thực thi | ? |
| HTTP 18080 không kết nối được | ? |

**Gợi ý:** Cần phân biệt user session, mapping, rootful/rootless mode, port privilege, file permission/LSM, cgroup delegation và rootless networking.

### Bài tập 8 — Thiết kế CI runner rootless

Giả sử CI chạy code từ PR công khai và phải build một image, quét CVE/SBOM, đưa artifact sang pipeline release sau review.

Hãy thiết kế:

1. Identity và VM/node/runner isolation cho code chưa tin.
2. Rootless engine/socket được tạo và dọn thế nào cho từng job?
3. Secret nào **không** được xuất hiện trong PR job?
4. Cgroups, network egress và storage cleanup ra sao?
5. Cách chuyển artifact được kiểm chứng sang pipeline ký và push registry.
6. Khi kernel/runtime có CVE, update và rotate credential như thế nào?
7. Nếu rootless user bị chiếm, blast radius giới hạn ở đâu và bằng chứng thu thập là gì?

**Gợi ý:** Rootless làm giảm một số quyền host nhưng **không thay VM isolation/identity separation** cho code chưa tin hoặc tác vụ signing.

### Bài tập 9 — So sánh đường triển khai

Đội A chạy rootless Docker trên Linux VM dev. Đội B chạy Podman rootless trong máy lab. Đội C deploy Pod Kubernetes với `runAsNonRoot: true` nhưng CRI runtime trên node vẫn do hệ thống quản lý.

Yêu cầu:

- Giải thích **cơ chế rootless nào thực sự đang có** ở từng đội.
- Kẻ tấn công có được quyền nào nếu chiếm CLI user/socket hoặc application process?
- Cần những bằng chứng nào để chứng minh host root không bị daemon user sử dụng?
- Đội C có được xem là đã “cài Docker Rootless trên Kubernetes” không?

### Bài tập 10 — Thiết kế bộ kiểm thử an toàn

Viết kế hoạch kiểm thử cho cả hai engine với:

- Ba kiểm tra thông tin nền tảng (user, mapping, engine rootless).
- Ba ca dương tính (start HTTP, loopback curl, log).
- Ba ca âm tính (rootful socket access không được cấp, không expose public interface, thao tác privileged không cần phải bị hạn chế).
- Hai điều kiện dừng (không có subordinate mapping; cgroup limit không được thực thi cho workload untrusted).
- Các thao tác dọn lab tối thiểu, không xóa volume/image thuộc người khác.

**Không dùng exploit container escape, fork bomb hoặc xóa file host để kiểm chứng an toàn.**

## 20. Checklist hoàn thành lab

### 20.1. Môi trường và điều kiện ban đầu

- [ ] VM Linux lab riêng, không chứa secrets production và không dùng chung với tenant khác.
- [ ] User chạy `id -u` khác 0, có home writable và phiên đăng nhập hợp lệ.
- [ ] `newuidmap`/`newgidmap` từ gói tin cậy; subordinate UID/GID ranges đủ và không chồng lấn.
- [ ] Unprivileged user namespace được hệ thống cho phép; không tự tắt AppArmor/SELinux.
- [ ] Cgroup version, controller delegation và user session đã được kiểm tra.
- [ ] Chỉ chọn **một** nhánh Docker Rootless hoặc Podman Rootless cho bài thực hành chính.

### 20.2. Docker Rootless (nếu chọn nhánh A)

- [ ] `dockerd-rootless-setuptool.sh install` chạy **không sudo** dưới user lab và được hoàn tất theo tài liệu vendor.
- [ ] `systemctl --user status docker`/user daemon được xác minh khi dùng systemd.
- [ ] `docker context show` và endpoint xác nhận đúng rootless socket.
- [ ] `DOCKER_HOST`/`DOCKER_CONTEXT` không vô ý chuyển sang daemon rootful.
- [ ] `docker info`/`SecurityOptions` cho bằng chứng rootless và data root thuộc user.
- [ ] Không thêm user vào group rootful Docker chỉ để chạy được lệnh lab.

### 20.3. Podman Rootless (nếu chọn nhánh B)

- [ ] `podman info` báo rootless khi chạy bằng user thường.
- [ ] `podman unshare` cho thấy UID/GID mapping đã hoạt động.
- [ ] Không chạy `sudo podman` thay cho lệnh rootless.
- [ ] Không bật/mở Podman API socket nếu không có nhu cầu cụ thể.
- [ ] Image store/volume thuộc phạm vi user được kiểm tra và không dùng chung với rootful store.

### 20.4. Ứng dụng và bảo mật

- [ ] Image demo đến từ nguồn đã được phê duyệt; khi cần tái lập đã pin digest.
- [ ] Container chạy `--user 1000:1000` (hoặc UID/GID khác có lý do), `--cap-drop=ALL`, no-new-privileges.
- [ ] Root filesystem được hạn chế; mọi vị trí cần ghi đều được khai báo riêng.
- [ ] HTTP chỉ publish `127.0.0.1:18080`, không mở public network ngoài ý định.
- [ ] `curl` và logs chứng minh server chạy, đúng engine/container.
- [ ] `/proc/self/uid_map`, `/proc/self/gid_map` và `/proc/1/status` đã được xem/giải thích.
- [ ] Không mount `$HOME` toàn bộ, secret, host runtime socket hoặc thư mục người khác.
- [ ] Resource limits được kiểm tra ở cgroup thực nếu mục tiêu là chống DoS.
- [ ] Có kiểm thử chức năng hợp lệ và kiểm thử những thao tác không được phép theo thiết kế.

### 20.5. Kết thúc và báo cáo

- [ ] Stop/rm đúng container lab; không `prune -a --volumes` hoặc `podman system reset`.
- [ ] Named volume lab nếu có đã được xóa khi không còn dùng và đã xác nhận không có dữ liệu quan trọng.
- [ ] Không để lại HTTP service không có authentication chạy ngoài phạm vi buổi học.
- [ ] Có bản ghi version, engine/context, mapping, network, kết quả, lỗi và khắc phục.
- [ ] Không công khai logs/config chứa credential, IP/directory nhạy cảm hoặc token.
- [ ] Nếu có blocker về user namespace, LSM hoặc cgroup delegation, đã ghi rõ thay vì tắt kiểm soát.

## 21. Các câu hỏi thường gặp

**1. Rootless Docker có nghĩa Docker client không bao giờ dùng `sudo`?**  
Trong bài lab đúng, Docker client chạy dưới user thường và kết nối daemon rootless. Nhưng từ việc không gõ `sudo` **không suy ra** server rootless; user có thể có quyền tới rootful daemon socket. Luôn xem context/endpoint và server info.

**2. Có thể chạy Docker Rootless và Podman Rootless trên cùng máy không?**  
Có thể trên một host phù hợp, nhưng chúng có image store, sockets, users/services và network/backend khác nhau. Trong phòng lab nên chọn một engine để tránh nhầm tên container, port xung đột và credential. Nếu chạy cả hai, ghi rõ mỗi command đang tác động engine nào.

**3. Vì sao container UID 0 vẫn có thể thao tác file?**  
Root trong user namespace có quyền theo mapping và các file/volume mà host user có thể truy cập; một số thao tác cũng được cho phép trong namespace đó. Đây không phải host-root toàn quyền. Hãy đọc UID map và host file ownership cụ thể.

**4. Tôi có thể bind TCP 80 mà không nâng quyền toàn host không?**  
Đôi khi, tùy cấu hình `ip_unprivileged_port_start` và cơ chế port forwarding. Nhưng lab an toàn nên dùng host port cao và reverse proxy được quản lý riêng nếu cần 80/443. Tránh mở rộng chính sách host chỉ vì demo.

**5. Rootless container có tự chặn Internet không?**  
Không. Nó có thể vẫn có network egress tùy backend và policy. Rootless không thay firewall/egress control, TLS hoặc authorization.

**6. Rootless có thay Pod Security Admission và Kubernetes namespaces không?**  
Không. Rootless engine trên Linux host là khái niệm khác với Kubernetes `runAsNonRoot`, Pod user namespaces, RuntimeClass và PSA. Cần xác minh từng tầng riêng theo runtime/cluster.

**7. Khi container không ghi được bind mount có nên sửa host folder thành `0777`?**  
Không. Cần tìm đúng UID/GID map, owner/mode, mount read-only, SELinux/AppArmor và volume type. Named volume hoặc `keep-id` trong trường hợp hỗ trợ có thể là phương án sạch hơn.

**8. Nếu rootless daemon bị chiếm thì có nguy hiểm không?**  
Có. Nó có thể ảnh hưởng containers, storage, dữ liệu và credential mà host user sở hữu; vẫn có nguy cơ từ kernel/runtime. Vì vậy nên dành user/job riêng và không đưa production secrets vào runner không tin cậy.

**9. Vì sao giới hạn CPU/RAM không có tác dụng?**  
Rootless cgroups cần controller/delegation mà OS/runtime hỗ trợ. Đọc cgroup v2, user systemd và giới hạn thực tế; không xem một flag CLI được chấp nhận là bằng chứng enforcement.

**10. Rootless có giúp tránh phải cập nhật kernel, containerd/runc và dependency?**  
Không. Đây vẫn là các thành phần liên quan đến user namespaces, syscall và khởi tạo container; lỗ hổng ở chúng có thể ảnh hưởng security boundary.

## 22. Tài liệu tham khảo và hướng dẫn kiểm chứng

- [Docker — Rootless mode](https://docs.docker.com/engine/security/rootless/): yêu cầu subordinate IDs, thiết lập `dockerd-rootless-setuptool.sh`, socket, systemd user, storage/network/cgroup restrictions.
- [Docker — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): quyền truy cập daemon và rủi ro điều khiển engine.
- [Docker — Run containers](https://docs.docker.com/engine/containers/run/): các tùy chọn `--user`, capabilities, resource limits và port publishing.
- [Podman — Documentation](https://docs.podman.io/): cách dùng Podman, rootless workflow và CLI theo phiên bản.
- [Podman — Rootless tutorial](https://github.com/containers/podman/blob/main/docs/tutorials/rootless_tutorial.md): subordinate IDs, rootless containers, storage và networking.
- [Podman — Run command](https://docs.podman.io/en/latest/markdown/podman-run.1.html): `--userns`, volumes, networking và security options.
- [Podman — Systemd/Quadlet units](https://docs.podman.io/en/latest/markdown/podman-systemd.unit.5.html): quản lý container bằng systemd user khi cần.
- [Rootless Containers — Getting started](https://rootlesscontaine.rs/getting-started/): khái niệm và điều kiện rootless trên Linux.
- [Linux manual — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): semantics UID/GID mapping và quyền trong user namespace.
- [Linux manual — subuid(5)](https://man7.org/linux/man-pages/man5/subuid.5.html): cú pháp và vai trò subordinate UIDs.
- [Linux manual — subgid(5)](https://man7.org/linux/man-pages/man5/subgid.5.html): cú pháp và vai trò subordinate GIDs.
- [Linux kernel — Cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): resource controller và delegation.
- [Kubernetes — User namespaces](https://kubernetes.io/docs/concepts/workloads/pods/user-namespaces/): cơ chế user namespaces ở Pod theo tổ hợp kernel/runtime hỗ trợ.
- [Kubernetes — Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/): `runAsNonRoot`, capabilities, seccomp và các field bảo vệ workload.
- [Kubernetes — Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): chính sách workload trong Kubernetes.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): mô hình rủi ro và defense-in-depth cho container.

Khi áp dụng vào một môi trường cụ thể, hãy ưu tiên **phiên bản tài liệu tương ứng với distro, Docker/Podman, kernel và runtime đang dùng**. Rootless networking, storage backend, cgroup delegation, user namespace policy và các package name có thể khác theo phiên bản; không áp dụng các giả định lab vào production mà không kiểm chứng.

## Tổng kết

Thiết lập rootless thành công không phải chỉ là lệnh `docker run` hoặc `podman run` trả về container ID. Nó là quy trình **xác định user host → kiểm tra subordinate UID/GID và user namespace → khởi chạy đúng engine dưới user không đặc quyền → xác minh socket/context và UID map → chạy ứng dụng ít quyền → xác minh network, storage, resources và dọn môi trường**.

**Docker Rootless** giúp daemon/container không chạy với host root theo mô hình rootless của Docker; **Podman Rootless** cho phép người dùng bình thường tạo/quản lý container, không cần daemon rootful cho các lệnh thông dụng. Cả hai vẫn phải bảo vệ kernel, helper, socket, credentials, image, networking và cgroup limits.

Để đưa vào quy trình DevSecOps lâu dài, cần kết hợp **image đã kiểm duyệt và pin digest, non-root application, drop capabilities, no-new-privileges, seccomp/LSM, quota, secret/registry identity tối thiểu, monitoring và node/VM isolation** cho workload có mức tin cậy khác nhau. Rootless là một **lớp giảm quyền host có giá trị**, không phải lời hứa rằng container đã có thể chạy mọi mã chưa tin một cách an toàn tuyệt đối.





