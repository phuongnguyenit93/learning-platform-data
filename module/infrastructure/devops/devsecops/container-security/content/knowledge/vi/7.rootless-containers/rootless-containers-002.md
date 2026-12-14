# Điều kiện hệ thống cho rootless và user namespace

## Mục tiêu và phạm vi bài học

Trong chương **Chạy rootless** của module `DEVSECOPS_CONTAINER_SECURITY`, bài này trình bày những điều kiện phải có **ở hệ điều hành, kernel, tài khoản người dùng, container runtime, filesystem, mạng và bộ quản lý tài nguyên** trước khi triển khai container rootless đáng tin cậy. Trọng tâm là **Linux user namespace** cùng cách các công cụ như Docker Engine rootless, Podman rootless và Kubernetes hỗ trợ hoặc sử dụng cơ chế này theo các mô hình **không giống nhau**.

Module hướng tới bảo mật container trong toàn bộ vòng đời: thiết kế image, xây dựng và kiểm tra lỗ hổng/SBOM, phân phối qua registry, hạn chế đặc quyền Linux, bảo vệ secrets, chính sách Pod/Kubernetes, giám sát runtime và ứng phó sự cố. **Chạy rootless là một biện pháp giảm quyền khi tiến trình container hoặc daemon bị xâm nhập, không phải giấy chứng nhận rằng image hoặc workload đã an toàn.**

Sau bài học, người học có thể:

1. Phân biệt **container chạy non-root**, **rootless container engine**, **rootful engine với `userns-remap`** và **Pod Kubernetes sử dụng user namespace**.
2. Giải thích ý nghĩa của ánh xạ UID/GID qua `uid_map`/`gid_map`, subordinate IDs trong `/etc/subuid`, `/etc/subgid`, và các helper `newuidmap`/`newgidmap`.
3. Kiểm tra tính sẵn sàng của kernel và chính sách phân phối Linux đối với unprivileged user namespaces, kể cả những trường hợp bị LSM/sysctl hoặc môi trường ảo hóa giới hạn.
4. Đánh giá điều kiện cgroups v2, user-level systemd, delegation, session/lingering, rootless networking và storage driver.
5. Lập kế hoạch triển khai rootless Docker hoặc công cụ tương đương, xác minh **daemon thực sự rootless**, phân biệt kết quả lab với production readiness.
6. Nhận biết giới hạn thực tế về cổng mạng, quyền ghi host bind mount, overlay filesystem, thiết bị, storage và Kubernetes runtime/CSI integration.
7. Xây dựng ma trận kiểm thử dương/âm, cách xử lý sự cố cấu hình và bằng chứng vận hành để tiếp tục hardening, giám sát và ứng phó.

> **Nguyên tắc:** Không giải quyết lỗi rootless bằng cách bật `--privileged`, đưa người dùng vào nhóm `docker` của daemon rootful, mở quyền ghi toàn host hoặc tắt bảo vệ user namespace. Hãy xác định **điều kiện hệ thống còn thiếu** rồi sửa theo phạm vi và thẩm quyền thích hợp.

## 1. Trước tiên phải phân biệt bốn mô hình “không root”

Các cụm từ “non-root”, “rootless” và “user namespace” hay bị dùng thay nhau, nhưng chúng mô tả **những lớp quyền khác nhau**.

| Mô hình | Daemon/runtime chạy dưới danh tính nào? | Process ứng dụng nhìn thấy UID gì? | Mục tiêu bảo vệ | Điểm giới hạn |
| --- | --- | --- | --- | --- |
| **Non-root container** | Có thể vẫn là Docker daemon **rootful** | Ví dụ UID `10001` trong container | Tránh cấp UID 0 cho ứng dụng | Không tự làm daemon bớt quyền, không chứng minh user namespace đã được sử dụng |
| **Docker Engine rootless** | `dockerd` và các container được quản lý chạy trong ngữ cảnh người dùng không đặc quyền, kết hợp user namespace | Có thể nhìn thấy UID 0 **bên trong** container | Giảm quyền của cả daemon lẫn container đối với host | Tính năng, quyền host và khả năng bảo vệ vẫn phụ thuộc kernel, runtime, mounts và UID mapping |
| **Rootful Docker + `userns-remap`** | `dockerd` vẫn chạy **root** trên host | UID 0 trong container được ánh xạ tới UID không đặc quyền trên host ở phần lớn trường hợp | Giảm tác động của process bên trong container lên host qua ánh xạ ID | Không giảm quyền của chính daemon rootful; các ngoại lệ và mounts cần review |
| **Kubernetes Pod user namespaces** | Kubelet/CRI thường vẫn là các dịch vụ quản lý node với quyền riêng | UID/GID trong Pod được ánh xạ theo cơ chế hỗ trợ của runtime | Tách danh tính process trong Pod khỏi UID/GID host | **Không đồng nghĩa** toàn bộ Kubernetes/container runtime đều chạy rootless |

Một biến thể khác là **Podman rootless**, thường chạy container do user thông thường quản lý mà không cần một daemon trung tâm tồn tại lâu dài theo mô hình Docker Engine. Dù kiến trúc điều khiển khác, nó vẫn cần kernel user namespace, cơ chế ánh xạ ID và những điều kiện filesystem/network phù hợp. Không suy rằng các lệnh và feature của Docker rootless đều áp nguyên xi cho Podman.

### 1.1. Câu hỏi tình huống

Một API triển khai bằng `USER 10001` trong Dockerfile, Pod có `runAsNonRoot: true`, nhưng Docker daemon trên host chạy bằng `root` và client có quyền sử dụng `/var/run/docker.sock`. **Ứng dụng đã non-root, còn daemon chưa rootless.** Nếu actor lấy được quyền điều khiển rootful daemon qua socket, việc image dùng non-root không đủ giới hạn mọi thao tác Docker Engine API.

Ngược lại, một container được tạo bằng Docker Engine rootless có thể hiển thị `uid=0(root)` khi chạy `id` **trong container**, nhưng UID 0 đó thường được **ánh xạ** thành UID không đặc quyền ở host. Cần kiểm tra `uid_map`/`gid_map` và quyền thực tế để giải thích hiện tượng này; không kết luận đó là host root.

### 1.2. Sơ đồ ranh giới quyền

```mermaid
flowchart LR
    ADMIN[Người dùng Linux không đặc quyền] --> ENGINE[Rootless engine / per-user service]
    ENGINE --> USERNS[User namespace riêng]
    USERNS --> PROC[Process trong container thấy UID 0 hoặc UID ứng dụng]
    PROC -->|UID/GID mapping| HOSTUID[UID/GID không đặc quyền trên host]
    PROC --> KERNEL[Kernel dùng chung]
    KERNEL --> DAC[Quyền file + capabilities + LSM + seccomp]
    HOSTUID --> DAC
    DAC --> RESOURCE[Host files / devices / network]
```

Sơ đồ thể hiện mục tiêu của rootless: **UID root phía container không tương đương UID root toàn host**. Nhưng rootless **vẫn dùng kernel chung** và vẫn cần đánh giá các đường tấn công kernel, tài khoản host, bind mounts, socket engine và secrets.

## 2. Linux user namespace hoạt động như thế nào?

### 2.1. Hai không gian định danh: container và host

User namespace cho phép process nhìn thấy một tập UID/GID **khác với số định danh ở namespace cha**. Ánh xạ được kernel thể hiện qua các file như `/proc/<pid>/uid_map` và `/proc/<pid>/gid_map`. Đặc quyền và capabilities được đánh giá trong quan hệ với user namespace liên quan; `CAP_SYS_ADMIN` bên trong một user namespace không tương đương có `CAP_SYS_ADMIN` trong user namespace gốc của host.

Một ví dụ minh họa ánh xạ UID của một tiến trình rootless, **không phải giá trị bắt buộc của mọi runtime**:

```text
          inside UID    parent/host UID    count
uid_map:         0              1001         1
                 1            200000     65536

Container UID 0  -> host UID 1001 (user sở hữu engine)
Container UID 1  -> host UID 200000
Container UID 2  -> host UID 200001
...
```

Ví dụ này dùng hai range không chồng lấn để trực quan hóa nguyên tắc, **không phải công thức ánh xạ cố định**. Thứ tự range, UID cụ thể và số lượng ID có thể khác giữa Docker, Podman, runtime, user namespace lồng nhau hoặc cấu hình hệ điều hành. Bản ghi `uid_map` có ba cột: **UID đầu dải trong namespace, UID đầu dải ở namespace cha, độ dài dải**; chỉ đối chiếu với “host UID” khi namespace cha chính là host user namespace thích hợp.

Với `gid_map`, cơ chế tương tự áp dụng cho nhóm. Nếu một UID/GID không nằm trong tập mapping, thao tác file ownership, `chown` hoặc truy cập volume có thể lỗi hay được biểu diễn bằng ID overflow tùy ngữ cảnh. Rootless container không tự có quyền `chown` mọi file thuộc về người dùng khác trên host.

### 2.2. User namespace khác với mount, PID, network và cgroup namespace

| Cơ chế | Chia tách gì? | Vì sao rootless vẫn phải xem xét? |
| --- | --- | --- |
| **User namespace** | UID/GID mapping và phạm vi nhiều capabilities | Trọng tâm của giảm quyền host, nhưng không tạo kernel độc lập |
| **Mount namespace** | Góc nhìn mount tree và filesystem | Bind mount host có thể đưa dữ liệu nhạy cảm của **chính user host** vào container |
| **PID namespace** | Cây tiến trình/PID | Rootless không tự bảo đảm Pod/container không chia sẻ PID với process khác |
| **Network namespace** | Interface, route, port, network stack | Rootless thường cần user-mode networking, port forwarding hoặc quyền mạng được giới hạn |
| **Cgroup namespace/cgroup v2** | Góc nhìn phân cấp cgroups và điều khiển tài nguyên được delegation | Giới hạn CPU/RAM/PIDs còn tùy quyền quản lý cgroups của user service |

**Quan trọng:** User namespace không cho phép process có khả năng đọc/sửa mọi đối tượng host nếu ánh xạ UID được thiết kế tốt, nhưng cũng không là ranh giới tuyệt đối trước mọi lỗ hổng kernel. Một số kernel attack surface phát sinh từ việc cho phép unprivileged users tạo namespace mới; điều này phải được cân đối với lợi ích của rootless, chính sách hardening và kernel patching.

### 2.3. Quyền root trong namespace không là host root

Giả sử process có UID 0 và `CAP_CHOWN` trong namespace riêng. Khi thao tác trên một bind mount chứa file mà host user sở hữu, kết quả phụ thuộc UID/GID mapping, DAC/LSM, mount option và quyền filesystem. Nếu file trên host do `root` của host sở hữu và không cho phép user tương ứng truy cập, root **bên trong namespace** không tự trở thành `root` trên host để vượt qua kiểm tra đó.

Một số thao tác được kernel cho phép trong namespace do người dùng sở hữu; một số thao tác trên thiết bị, mount, mạng hoặc đối tượng trong host initial user namespace vẫn yêu cầu quyền **ở đúng namespace sở hữu tài nguyên**. Vì vậy phải phân tích phạm vi từng capability thay vì kết luận “rootless = không có capability nào” hoặc “root trong container = quyền root toàn host”.

## 3. Điều kiện kernel và chính sách phân phối Linux

Đây là **cửa kiểm tra đầu tiên**: nếu user namespace không được kernel/runtime/chính sách host cho phép, việc cài rootless engine không tự sửa được điều kiện nền tảng.

### 3.1. Kernel phải hỗ trợ user namespaces

Linux kernel và các tùy chọn build/distribution phải hỗ trợ user namespaces, cùng các cơ chế namespace/mount/cgroup cần thiết của engine. Trên một số hệ thống, policy **chặn tạo unprivileged user namespace** dù kernel có code hỗ trợ. Hạn chế có thể đến từ sysctl, AppArmor/LSM, container-in-container policy, cấu hình nhà cung cấp hoặc môi trường chạy.

| Điều kiện | Cách xem xét | Nếu không đạt thì sao? |
| --- | --- | --- |
| User namespace khả dụng trong kernel | Kernel config/distribution docs; thử thao tác tạo namespace **không đặc quyền** trong lab được phép | Process rootless không tạo được namespace cần thiết |
| Chính sách cho phép **unprivileged** user namespace | Kiểm tra sysctl phân phối, profile LSM và lỗi thực tế; một số distro giới hạn bằng AppArmor | Có thể lỗi `Operation not permitted` dù kernel hỗ trợ |
| Số lượng user namespaces còn khả dụng | `user.max_user_namespaces` khi tồn tại | Có thể thất bại khi chạm quota/cấu hình cho phép rất ít namespace |
| Kernel/runtime có các tính năng storage/network phù hợp | Kiểm tra OverlayFS/FUSE, user-mode networking, CRI hoặc container engine version | Rootless có thể chạy với driver chậm hơn hoặc không hỗ trợ tính năng cần |
| Hỗ trợ UID/GID mapping | Kernel user namespaces, `uid_map`/`gid_map`, helpers phù hợp | Không thiết lập được ánh xạ user/group như mong muốn |

**Không có một sysctl duy nhất chung cho mọi bản phân phối.** Ví dụ `kernel.unprivileged_userns_clone` xuất hiện trên một số hệ Debian/Ubuntu hoặc các bản vá tương ứng, nhưng có hệ **không có** sysctl này. Các bản phát hành Ubuntu mới có thể áp thêm hạn chế qua **AppArmor** đối với unprivileged user namespace theo profile, nên bật một sysctl chưa chắc đủ. Cần đọc thông báo từ kernel/LSM và chính sách nhà cung cấp đang triển khai.

### 3.2. Lệnh kiểm tra chỉ đọc

Chạy trên một Linux host **được cấp quyền để đánh giá**, không sửa sysctl hoặc chính sách:

```bash
# Xem kernel và kiến trúc; không dùng phiên bản đơn thuần để kết luận hỗ trợ.
uname -r
uname -m

# Một số bản phân phối cung cấp sysctl giới hạn user namespaces.
sysctl user.max_user_namespaces 2>/dev/null || true
sysctl kernel.unprivileged_userns_clone 2>/dev/null || true

# Xem namespace đang gắn với process shell và ánh xạ ID hiện hành.
readlink /proc/self/ns/user
cat /proc/self/uid_map
cat /proc/self/gid_map

# Kiểm tra công cụ unshare có sẵn hay không.
command -v unshare || true
```

`/proc/self/uid_map` của **shell host bình thường** có thể cho thấy ánh xạ của user namespace ban đầu; nó chưa chứng minh rootless engine đã hoạt động. `sysctl` trả giá trị lớn hơn 0 chỉ là một tín hiệu, không bảo đảm policy LSM không chặn. Khi `sysctl` báo không có key, cần đánh giá hệ điều hành thực tế; không coi đó là lỗi rồi tạo sysctl tùy tiện.

### 3.3. Kiểm thử tạo user namespace trong lab

Một phép thử nhanh có ích khi môi trường cho phép:

```bash
# Chỉ chạy dưới tài khoản thường, trong lab được phê duyệt.
# -U: user namespace; -r: ánh xạ user hiện tại thành UID 0 bên trong.
unshare --user --map-root-user id
```

**Kỳ vọng:** Nếu thành công, `id` có thể in `uid=0` trong **user namespace mới**. Không có nghĩa tiến trình vừa nhận UID 0 của host. Nếu lệnh báo `Operation not permitted`, cần xem kernel config, chính sách user namespace, LSM, seccomp của môi trường bao ngoài (ví dụ nested container), quota namespace và công cụ `unshare`. Một phép thử thành công cũng **chưa đủ** để xác nhận subordinate UID/GID mappings, cgroup delegation, storage và networking đã sẵn sàng cho engine.

Đừng tắt bảo vệ kernel/LSM hàng loạt để ép phép thử thành công. Mọi thay đổi chính sách host phải có người vận hành chịu trách nhiệm, threat model và phê duyệt vì một số môi trường chủ động giới hạn user namespace để giảm kernel attack surface.

## 4. Subordinate UID/GID: dải định danh dành cho user namespace

### 4.1. Vì sao rootless engine thường cần `/etc/subuid` và `/etc/subgid`?

Một user Linux bình thường chỉ sở hữu UID/GID của chính họ. Container thường cần thể hiện nhiều người dùng bên trong, ví dụ `root`, `nobody`, `app`, `postgres`. Khi tạo user namespace, runtime phải có một **vùng ID ở namespace cha** để ánh xạ nhiều UID/GID bên trong mà không đụng tới danh tính host của user khác.

Linux hỗ trợ cấp các **subordinate UID/GID ranges** cho một tài khoản. Trong mô hình quản trị phổ biến, các file `/etc/subuid` và `/etc/subgid` mô tả các dải được ủy quyền cho từng user. Ví dụ **giả định**:

```text
# Ví dụ nội dung /etc/subuid
deploybot:200000:65536

# Ví dụ nội dung /etc/subgid
deploybot:200000:65536
```

Định dạng thông dụng là `user:ID-bắt-đầu:số-ID`. Dòng trên cấp `65536` subordinate IDs bắt đầu từ `200000` cho user `deploybot` trong từng miền UID/GID tương ứng. **Các dải là riêng cho UID và GID**; không cần bắt đầu cùng số, nhưng phải được cấp và kiểm soát nhất quán. Đây không phải cấu hình thực của host người học.

Đối với Docker Engine rootless theo tài liệu thiết lập phổ biến, user thường cần **ít nhất 65.536 subordinate UIDs và 65.536 subordinate GIDs**. Các engine/cách mapping khác có thể có yêu cầu cụ thể khác; luôn đối chiếu với phiên bản đang dùng và thông báo kiểm tra của công cụ.

### 4.2. Tránh cấp dải trùng hoặc vô tình cấp quyền host

| Quy tắc | Vì sao quan trọng | Cách kiểm chứng |
| --- | --- | --- |
| Cấp dải UID/GID cho đúng **user sở hữu rootless engine** | Công cụ helper phải xác minh user được quyền map những ID nào | So sánh tài khoản đăng nhập, entry `/etc/subuid` và `/etc/subgid` |
| Không dùng chung/đè chồng các dải giữa các tài khoản nếu thiết kế không chủ ý | Có thể gây xung đột sở hữu file, khó phân biệt isolation và vận hành nhiều engine | Dùng quản lý tài khoản tập trung, kiểm tra toàn bộ dải khi cấp phát |
| Không tùy tiện lấy UID/GID đang thuộc người dùng/daemon quan trọng làm subordinate range | Tăng nguy cơ truy cập sai tài nguyên do mapping/ownership không mong muốn | Review chính sách host identity và registry ID |
| Đủ độ rộng dải theo yêu cầu runtime | Không biểu diễn được các UID/GID trong image hoặc runtime bị lỗi | Xem thông báo runtime và `uid_map`/`gid_map` đang chạy |
| Duy trì mapping ổn định khi di chuyển dữ liệu | File trên disk có thể mang numeric owner ID theo mapping cũ | Lập kế hoạch backup, restore, migration và test ownership |

Việc sửa dải subordinate ID của user **sau khi đã có image/volume** có thể khiến các file thuộc sở hữu những numeric IDs cũ. Không sửa `/etc/subuid`, `/etc/subgid` trên production rồi mong tất cả container tự hoạt động. Cần tính đến storage migration, container downtime và phân phối nhất quán qua nhiều host.

### 4.3. Các helper `newuidmap` và `newgidmap`

Một số rootless engine dùng các chương trình trợ giúp `newuidmap` và `newgidmap` để thiết lập nhiều dòng trong UID/GID mapping mà user thông thường không tự ghi được. Chúng thường được cung cấp qua gói phân phối liên quan **shadow/subuid** hoặc **uidmap** và có cơ chế đặc quyền/kiểm soát riêng theo bản phân phối. Đây là các helper có mục đích giới hạn, **không có nghĩa toàn bộ daemon phải chạy root**.

Trong mô hình thông dụng, helper xác thực dải ID mà user được cấp trước khi thiết lập ánh xạ. Một số hệ hỗ trợ cơ chế thay thế hoặc chính sách phát hành khác; không tự gán permission SUID cho file tùy ý, không thay binary helper bằng bản tải từ nguồn không được phê duyệt.

Lệnh **chỉ đọc**:

```bash
# Xác định người dùng host sẽ sở hữu rootless engine.
id
id -u
id -un

# Lệnh tìm helper có sẵn trên PATH.
command -v newuidmap || true
command -v newgidmap || true

# Xem dải subordinate IDs của đúng user hiện tại.
grep -F "$(id -un):" /etc/subuid /etc/subgid 2>/dev/null || true
```

Nếu tổ chức dùng nsswitch/subid qua directory service hoặc cấu hình đặc thù, thông tin trong file local có thể **không phản ánh toàn bộ nguồn danh tính**; cần xác minh theo cơ chế quản lý thực tế. `grep` chỉ cho biết entry được ghi, không chứng minh mapping helper dùng được trong user namespace hoặc không có conflict ở các user khác.

### 4.4. Chẩn đoán các lỗi ánh xạ UID/GID

| Lỗi hoặc hiện tượng | Nguyên nhân có thể | Hướng xử lý có kiểm soát |
| --- | --- | --- |
| Rootless installer báo thiếu `/etc/subuid` hoặc `/etc/subgid` | User chưa được cấp dải hoặc quá hẹp | Admin cấp dải không trùng theo chính sách; chạy lại preflight |
| `newuidmap`/`newgidmap`: not found | Thiếu package helper hoặc PATH không đúng | Cài từ repository/OS package được duyệt; kiểm tra package integrity |
| `newuidmap` trả permission error | Helper hoặc dải cấp quyền sai, userns/LSM/`no_new_privs` hạn chế | Xem cơ chế kernel, UID mapping và log liên quan; không bật privileged chung |
| `chown`/extract image thất bại | UID/GID đích không map được hoặc filesystem không hỗ trợ thao tác cần | Review dải ID, storage driver, owner của volume và nội dung image |
| File trên host nhìn thấy numeric owner lạ | ID trong namespace được ánh xạ thành subordinate ID ngoài host | Dùng `uid_map`/`gid_map` để giải thích, không `chown -R` bừa bãi |
| Đổi user/mapping làm dữ liệu không đọc được | Host filesystem vẫn gắn owner số của mapping cũ | Lập kế hoạch chuyển đổi volume/restore với kiểm thử permission |

## 5. Các thành phần hệ thống phụ trợ cho rootless engine

### 5.1. Kiểm tra phiên bản engine và thành phần theo phương thức phân phối

Khả năng rootless phụ thuộc **container engine, rootless helper, networking driver, storage driver, distro và kernel**. Với Docker Engine rootless, người vận hành có thể gặp các thành phần như **RootlessKit** (thiết lập không gian user/network và các tiện ích phục vụ runtime), `slirp4netns` (mạng user-mode), `pasta` (một lựa chọn mạng ở vài nền tảng) và `fuse-overlayfs` (một lựa chọn storage hỗ trợ overlay qua FUSE). **Không phải mọi bản phát hành cần tất cả thành phần này cùng lúc**; cài đặt thực tế phải theo khuyến nghị của engine/phiên bản và OS package đang triển khai.

| Thành phần | Vai trò | Câu hỏi điều kiện |
| --- | --- | --- |
| **Kernel user namespaces** | Cơ sở tách UID/GID và một số đặc quyền | Có được policy kernel/LSM cho phép với user thường không? |
| **Subuid/subgid + mapping helpers** | Cấp dải ID và thiết lập mapping cần thiết | User engine có dải và helpers phù hợp chưa? |
| **RootlessKit hoặc giải pháp engine tương đương** | Thiết lập/duy trì môi trường rootless và một số dịch vụ đi kèm | Version có hỗ trợ kernel/engine hiện tại không? |
| **User-mode networking** | Cung cấp kết nối network/port forwarding mà không cần thao tác host network với root | `slirp4netns`/driver tương ứng có sẵn, DNS/IPv6/port mode đáp ứng không? |
| **Storage driver** | Lưu và phân lớp image/container filesystem | OverlayFS rootless, `fuse-overlayfs` hay driver khác có được hỗ trợ không? |
| **Systemd user service** (nếu dùng) | Quản lý daemon theo lifecycle người dùng | Có `systemctl --user`, `XDG_RUNTIME_DIR`, user manager, lingering phù hợp không? |
| **Cgroup v2 + delegation** | Giới hạn tài nguyên CPU/memory/pids theo quyền cấp cho user | User service thực sự có quyền lên các controllers cần thiết không? |
| **Seccomp/LSM** | Giữ hàng rào syscall/truy cập bổ sung | Profile có tương thích rootless và được runtime thực thi không? |

### 5.2. Môi trường chưa thích hợp cho rootless

Một số hệ thống có kernel quá cũ, filesystem không hỗ trợ overlay phù hợp, chính sách user namespace bị chặn, thiếu gói rootless helpers, hoặc chạy bên trong VM/container được nhà cung cấp hạn chế namespace creation. Trong các trường hợp đó, phương án cần được đánh giá theo rủi ro: **nâng cấp OS/kernel hoặc chọn môi trường khác** thường tốt hơn việc tắt hàng loạt cơ chế bảo vệ của host.

Không nên suy rằng rootless **bắt buộc** có một phiên bản kernel duy nhất cho mọi tính năng. Ví dụ, OverlayFS rootless và idmapped mounts có điều kiện version/patch và filesystem cụ thể; `fuse-overlayfs` có thể là phương án thay thế ở môi trường được hỗ trợ. Đối chiếu ma trận hỗ trợ của runtime với kernel/OS thực tế và chạy test.

### 5.3. User namespace trong môi trường nested container/CI

Khi một rootless engine chạy **bên trong một container** hoặc CI runner, nó chịu cả chính sách của **container cha**. Pod/container ngoài có thể chặn `unshare`, `clone`, mount/FUSE device, `/proc` mapping, cgroups delegation hoặc các capabilities/syscalls cần thiết. Một thử nghiệm `unshare` thất bại trong CI **không đủ** để kết luận kernel của host không hỗ trợ user namespace.

Ranh giới tin cậy cần ghi hai tầng: host → runner container và runner container → rootless engine con. Không dùng `--privileged` cho runner đa tenant hoặc mount rootful daemon socket chỉ để “cho rootless chạy”; việc làm đó có thể xóa phần lớn lợi ích mong muốn. Nếu cần build image trong CI, cân nhắc builder rootless được nền tảng hỗ trợ, runner cô lập và quy trình đánh giá riêng.

## 6. Điều kiện cgroups v2, systemd user session và lifecycle

### 6.1. Rootless daemon không tự có quyền quản trị toàn bộ cgroups

**Cgroups** là cơ chế quản lý tài nguyên, khác với user namespace. Một rootless daemon có thể chạy container nhưng vẫn không có quyền cấu hình một số giới hạn CPU/RAM/PIDs nếu hệ điều hành **chưa delegate controller** cho user service. Với Docker rootless, hỗ trợ các tùy chọn giới hạn tài nguyên thường phụ thuộc **cgroup v2 + systemd** và những controller được delegation; trong môi trường không đáp ứng, một số flag có thể bị bỏ qua hoặc engine báo hạn chế, tùy phiên bản.

Điều này quan trọng cho cả **bảo mật lẫn độ ổn định**: nếu không enforce memory/pids limits, một ứng dụng bị lỗi hoặc bị lạm dụng có thể tiêu thụ tài nguyên thuộc phạm vi user/node nhiều hơn dự kiến. Rootless giảm quyền host không tự tạo giới hạn tài nguyên.

### 6.2. Kiểm tra hệ thống cgroups

```bash
# cgroup2fs thường cho thấy cgroup v2 unified hierarchy.
stat -fc %T /sys/fs/cgroup

# Đọc các controller được hệ thống công bố; nội dung phụ thuộc node.
cat /sys/fs/cgroup/cgroup.controllers 2>/dev/null || true

# Xem user manager nếu môi trường dùng systemd.
systemctl --user status 2>/dev/null || true

# Xem thông tin phiên user, nếu loginctl hiện diện.
loginctl show-user "$(id -un)" -p Linger 2>/dev/null || true
```

`cgroup2fs` là tín hiệu máy đang dùng cgroup v2 ở đường kiểm tra, nhưng **không chứng minh controllers đã được delegate cho user**. Muốn xác nhận cần đọc cách cgroup hierarchy được quản lý, thông tin engine (`docker info` khi đã cài) và **thử giới hạn CPU/RAM/PIDs trên workload lab**. Một tùy chọn `--memory` xuất hiện trong command không có nghĩa kernel đã enforce đúng nếu engine cảnh báo không hỗ trợ.

### 6.3. `systemctl --user`, `XDG_RUNTIME_DIR` và linger

Trên hệ dùng systemd, một daemon rootless có thể chạy như **user-level service**. Socket và trạng thái tạm thời thường gắn với `XDG_RUNTIME_DIR` (ví dụ `/run/user/<UID>`), trong khi image/data root nằm ở thư mục dữ liệu của user. Systemd user manager và runtime directory có lifecycle riêng theo phiên đăng nhập; việc logout có thể khiến dịch vụ dừng nếu chưa cấu hình duy trì phù hợp.

```bash
# Chỉ đọc trạng thái của user hiện tại.
printf 'UID=%s\nUSER=%s\nXDG_RUNTIME_DIR=%s\n' \
  "$(id -u)" "$(id -un)" "${XDG_RUNTIME_DIR:-UNSET}"

systemctl --user status docker 2>/dev/null || true
loginctl show-user "$(id -un)" -p Linger 2>/dev/null || true
```

Trên một số môi trường dùng systemd, **`loginctl enable-linger <user>`** (do người có thẩm quyền quản lý tài khoản thực hiện) cho phép user manager tiếp tục hoạt động sau logout và được khởi tạo khi boot theo chính sách. Đây là **thay đổi vận hành/security ở cấp host**, không phải cờ bắt buộc cho mọi rootless tool hoặc môi trường dùng init khác; cần review resource ownership, service lifecycle và quyền user trước khi bật.

Các lỗi `Failed to connect to bus`, thiếu `XDG_RUNTIME_DIR` hoặc user manager không chạy có thể xuất hiện khi dùng `sudo su`/`su` không tạo user session phù hợp, trong session CI tối giản hoặc môi trường chưa tích hợp systemd user services. **Không sửa bằng cách chạy rootless daemon thông qua root shell**; nên dùng phiên đăng nhập/user service theo quy trình được hỗ trợ hoặc cơ chế startup tương đương của nền tảng.

## 7. Điều kiện filesystem, image storage và bind mount

### 7.1. Rootless engine cần một data root mà user có quyền quản lý

Rootless engine thường lưu layer của image, metadata và writable container layers trong **thư mục dữ liệu thuộc quyền người dùng**. Với Docker rootless trên Linux, vị trí mặc định thường nằm dưới `$HOME/.local/share/docker` (có thể ảnh hưởng bởi `XDG_DATA_HOME` hoặc cấu hình engine). Không tự coi đó là `/var/lib/docker` của daemon rootful: đây là **hai môi trường storage khác nhau**.

Phải đánh giá nơi lưu dữ liệu trước khi cài:

- User có quyền tạo/ghi file, thực hiện thao tác ownership theo UID mapping và đủ disk quota không?
- Filesystem có hỗ trợ **driver được engine chọn** và semantics cần cho image layers không?
- Home directory có nằm trên NFS hoặc filesystem chia sẻ bị hạn chế user namespace/overlay/ownership không?
- Có cơ chế backup/restore an toàn cho image metadata và **volumes chứa dữ liệu cần bảo toàn** không?
- Có chính sách mã hóa disk, inode/disk quota, logging và dọn cache tránh cạn tài nguyên không?

**NFS/home network share cần xem xét đặc biệt:** một số engine, nhất là rootless Docker, **không hỗ trợ đặt data-root trên NFS** theo cách hoạt động thông thường. Dù một thư mục home có thể đọc/ghi, filesystem đó chưa chắc hỗ trợ user namespace mappings, OverlayFS hoặc các thao tác ownership cần thiết. Ưu tiên storage local được tài liệu runtime hỗ trợ hoặc thiết kế phân vùng data root riêng.

### 7.2. OverlayFS, `fuse-overlayfs`, `vfs` và idmapped mounts

| Cơ chế | Ý nghĩa | Khi phù hợp | Điểm giới hạn |
| --- | --- | --- | --- |
| **OverlayFS/`overlay2`** | Layered filesystem ở kernel | Rootless nếu kernel và filesystem/distribution hỗ trợ | Yêu cầu rootless overlay có điều kiện kernel/patch, backing filesystem và runtime; đừng suy từ `uname -r` duy nhất |
| **`fuse-overlayfs`** | Triển khai overlay thông qua FUSE, có thể phục vụ rootless | Một số môi trường chưa dùng được kernel native overlay | Phụ thuộc helper `/dev/fuse`, policy FUSE và hiệu năng; không mặc định có sẵn |
| **`vfs`** | Driver copy layer theo cơ chế đơn giản hơn | Phương án tương thích/điều tra trong một số hệ | Có thể tốn đáng kể dung lượng và I/O; đánh giá trước production |
| **Idmapped mounts** | Cho phép diễn giải UID/GID khác nhau khi truy cập mount theo hỗ trợ kernel/filesystem | Cải thiện xử lý file ownership trong môi trường user namespaces khi runtime hỗ trợ | Không áp dụng được cho mọi filesystem, volume, kernel hoặc CSI driver |

Trên các hệ Linux phổ biến, native OverlayFS trong user namespace thường cần kernel đủ mới (ví dụ hỗ trợ xuất hiện rộng rãi từ kernel 5.11 hoặc bản phân phối có bản vá tương ứng); `fuse-overlayfs` có thể được dùng trên các hệ được hỗ trợ khác. **Đây là mô tả định hướng, không phải điều kiện phiên bản tuyệt đối:** kiểm tra cả engine release notes, mount filesystem, FUSE availability và driver mà daemon thực sự đang dùng.

Nếu runtime chọn `vfs` bất ngờ, workload có thể hoạt động nhưng build/pull image chậm, tốn disk và gây sự cố vận hành. Chạy một container thành công **không chứng minh storage đã phù hợp production**; cần thử kích thước image, tốc độ build, hành vi cleanup và disk usage dưới tải.

### 7.3. Bind mount và quyền file: nguồn lỗi phổ biến nhất

Giả sử engine rootless thuộc host user `deploybot` cần mount thư mục `/srv/reports` vào container. Rootless không làm user đó có quyền đọc những file trên host vốn chỉ UID 0 hoặc tài khoản khác được phép. Quyền đọc/ghi bên trong phụ thuộc:

1. Host filesystem permissions và ACL.
2. UID/GID mapping của container/user namespace.
3. Quyền của user host sở hữu rootless daemon.
4. SELinux/AppArmor policy, mount flags, idmapped mount support nếu có.
5. Quyền của process trong container (`USER`, `--user`, Kubernetes `runAsUser` tùy nền tảng).

```text
Host: /srv/reports owned by root:root, mode 0700
  |
  +-- Rootless engine chạy bằng deploybot (host UID 1001)
        |
        +-- Container process thấy uid=0 trong namespace
              |
              +-- Vẫn KHÔNG tự đọc được file root:root mode 0700 trên host
```

**Không sửa bằng `chmod -R 777` hoặc `chown -R` toàn bộ dữ liệu production sang subordinate UID ngẫu nhiên.** Cách làm đúng là xác định ai cần truy cập, dùng volume thuộc quyền quản lý được phê duyệt hoặc ACL/ownership có phạm vi hẹp, rồi thử read/write trên dữ liệu giả với mapping thật.

### 7.4. Kiểm tra chỉ đọc filesystem

```bash
# Xác định nơi home directory đang nằm và loại filesystem (nếu có findmnt).
findmnt -T "$HOME" 2>/dev/null || true

# Kiểm tra dung lượng và inode tại home; không sửa dữ liệu.
df -h "$HOME"
df -i "$HOME"

# Chỉ đọc quyền, owner của một thư mục data root giả định.
ls -ld "$HOME" "$HOME/.local" "$HOME/.local/share" 2>/dev/null || true

# Kiểm tra fuse-overlayfs được cài chưa, không suy ra driver đã dùng.
command -v fuse-overlayfs || true
```

`findmnt` hoặc `fuse-overlayfs` có thể không cài; đó là kết quả inventory, không tự là lỗi. Sau khi engine chạy, phải xem **storage driver hiệu dụng** và kiểm tra hoạt động pull/build/write trên filesystem dùng thực tế.

## 8. Điều kiện mạng: user-mode networking và giới hạn cổng

### 8.1. Vì sao rootless không thiết lập network giống daemon rootful?

Tạo bridge trên host, quản lý iptables/nftables ở namespace mạng host hoặc bind cổng đặc quyền có thể cần những quyền mà user thường không có. Rootless engine vì vậy thường dùng **user-mode networking hoặc cơ chế RootlessKit/engine-specific** để kết nối container tới mạng, NAT và port forwarding. Docker rootless và Podman rootless có thể dùng các backend khác nhau; không suy từ một lệnh của sản phẩm này sang sản phẩm kia.

```mermaid
flowchart LR
    CLIENT[Client HTTP] --> HOSTPORT[Host port được rootless port driver chuyển tiếp]
    HOSTPORT --> USERNET[RootlessKit / user-mode network]
    USERNET --> APP[Ứng dụng trong container]
    APP --> USERNET
    USERNET --> EGRESS[DNS / mạng ra ngoài theo policy host]
```

Mỗi tầng thêm một số điểm cần kiểm tra: source IP có được giữ nguyên không, DNS hoạt động không, IPv6/UDP có được hỗ trợ đúng nhu cầu không, hiệu năng ở tải cao, quy tắc firewall và quan sát network flow, cùng đường tiếp cận service trên host/loopback.

### 8.2. Cổng thấp và quyền bind

Trên Linux, khả năng bind các **cổng thấp hơn ngưỡng `net.ipv4.ip_unprivileged_port_start`** có thể đòi quyền tương ứng ở namespace mạng liên quan; thông thường các cổng như 80/443 được xem là privileged theo cấu hình mặc định. Rootless daemon có thể không công bố trực tiếp cổng 80 trên host bằng cơ chế forwarding thông thường nếu thiếu quyền cần thiết.

Các cách thiết kế nên ưu tiên:

1. **Ứng dụng/container sử dụng cổng không đặc quyền**, chẳng hạn 8080/8443.
2. **Reverse proxy/Ingress do platform quản lý** nhận 80/443 và chuyển tới cổng rootless được phép.
3. Nếu có yêu cầu rất cụ thể, đánh giá cơ chế cấp quyền bind hẹp cho port helper hoặc cấu hình sysctl **bởi quản trị viên**; hiểu tác động lên các ứng dụng khác và chỉ dùng theo exception được duyệt.

Không tự hạ `net.ipv4.ip_unprivileged_port_start` cho toàn host hoặc gán capability cho binary tùy ý chỉ vì rootless port forwarding báo `permission denied`. Một thay đổi sysctl hoặc file capability ở host có thể mở phạm vi ngoài workload dự kiến và phải được review như một **host security change**.

### 8.3. `--network=host` và nghĩa của chữ “host”

Với một số mô hình Docker rootless dùng RootlessKit, tùy chọn `--network=host` có thể tham chiếu **network namespace mà daemon/rootless environment sử dụng**, **không nhất thiết là initial network namespace của host Linux** như cách người học quen với Docker rootful. Với các engine khác, semantics có thể khác. Do đó:

- Không mặc định mọi container rootless dùng `--network=host` có thể truy cập `127.0.0.1` của host như process rootful.
- Không mặc định NetworkPolicy ở Kubernetes có cùng hiệu lực nếu workload dùng rootless engine ngoài Kubernetes.
- Phải đo **từ container và từ host**, trong đúng runtime/network backend, đối chiếu IPv4/IPv6, port listener và DNS.

Nếu một ứng dụng phụ thuộc IP/port host, thiết kế lại endpoint discovery hoặc proxy rõ ràng thay vì bật privileged để “giống rootful”. Đối với việc xuất dịch vụ ra Internet, rootless không thay yêu cầu TLS cho ứng dụng, ingress policy, firewall và rate limiting.

### 8.4. Những phép đo mạng tối thiểu

| Phép thử | Kết quả mong đợi | Vì sao cần |
| --- | --- | --- |
| Container resolve DNS của service được phép | Thành công đúng resolver | User-mode DNS có thể khác host/network mặc định |
| Container gọi endpoint HTTPS được duyệt | Thành công, certificate được xác minh | Rootless không tự bảo đảm TLS hoặc network access policy |
| Reverse proxy → rootless app port 8080 | Trả đúng nội dung/health check | Xác minh port publishing thực tế |
| Mạng ngoài allowlist → host admin service | Bị từ chối | Tránh nhầm rootless networking với firewall |
| Nhiều request đồng thời, payload lớn | Đạt latency/error budget | Network userspace/port forwarding có thể thêm overhead |
| Server log có client IP đúng thiết kế | Đã kiểm tra với backend cụ thể | Một số port driver có thể thay đổi source IP mà app thấy |
| Service restart/login/logout hoặc reboot | Kết nối phục hồi theo SLA | Network helper và user daemon có lifecycle riêng |

## 9. Triển khai Docker Engine rootless trong môi trường lab được duyệt

### 9.1. Những điều phải xác minh trước khi bắt đầu

Lựa chọn **máy Linux lab hoặc VM riêng**, không có workload production, không dùng shared runner không tin cậy. Chuẩn bị một user thường, có home directory/storage được hỗ trợ; dải subordinate UID/GID hợp lệ; helpers; kernel cho phép user namespace; gói rootless engine đúng version; systemd user manager nếu chọn quản lý service bằng systemd.

**Không dùng `sudo` để biến thao tác cài engine rootless thành một daemon rootful**, và không tự xóa các gói/rootful Docker đang dùng trên host. Với máy có cả rootful và rootless daemon, xác minh CLI context/socket trước mọi lệnh vì chúng quản lý **hai bộ container và image khác nhau**.

### 9.2. Quy trình tham khảo

Docker cung cấp công cụ thiết lập rootless trong các bản phân phối được hỗ trợ, thường có tên `dockerd-rootless-setuptool.sh`. Cú pháp sau để tham khảo **sau khi package tương ứng đã được cài từ nguồn tin cậy**, và sau khi admin cấp subordinate IDs/quyền host cần thiết:

```bash
# Trước tiên kiểm tra công cụ hiện diện dưới tài khoản thường.
id -u
command -v dockerd-rootless-setuptool.sh || true
command -v newuidmap || true
command -v newgidmap || true

# CHỈ TRONG LAB ĐÃ ĐƯỢC PHÉP, dưới tài khoản thường,
# sau khi toàn bộ prerequisites được xác nhận:
dockerd-rootless-setuptool.sh install
```

Lệnh `install` **có thay đổi user-level configuration** và có thể tạo user service/context theo phiên bản; không chạy như lệnh kiểm tra đơn thuần và không chạy trên host production chưa được phê duyệt. Nếu thiếu package hoặc OS không tương thích, tuân theo hướng dẫn của distribution/runtime, không tải script không rõ nguồn rồi thực thi.

Với hệ có systemd user service đã được tạo thành công, các lệnh quản lý theo user có thể là:

```bash
# Chỉ chạy trong môi trường lab sau khi setup rootless thành công.
systemctl --user status docker

# Khi có yêu cầu vận hành cho phép user service tự chạy theo user manager:
systemctl --user enable --now docker
```

Việc dịch vụ tiếp tục chạy qua logout/reboot tùy user manager và linger policy đã trình bày. `systemctl --user` quản lý **user service**; đừng nhầm với `sudo systemctl status docker` của daemon rootful. Nếu môi trường không có systemd, engine có thể có phương thức quản lý process khác, nhưng phải lập quy trình startup/stop, log, socket lifecycle và hồi phục tương đương.

### 9.3. Xác minh đúng Docker socket và context

Rootless Docker thường lắng nghe socket như `/run/user/<UID>/docker.sock`, khác với rootful `/var/run/docker.sock`. Setup tool ở một số phiên bản tạo Docker context tên `rootless`, nhưng **không mặc định nó tồn tại trên mọi installation**. Kiểm tra trước:

```bash
# Xem các Docker contexts mà user hiện tại có.
docker context ls

# Nếu context rootless đã được tạo bởi setup, kiểm tra tường minh.
docker --context rootless info

# Một cách khác nếu socket rootless nằm ở vị trí được xác nhận:
docker -H "unix:///run/user/$(id -u)/docker.sock" info
```

Trong output Docker info, xem **Security Options** và dấu hiệu `rootless`, **Docker Root Dir**, storage driver, cgroup driver/controllers và context/daemon endpoint. Không kết luận chỉ từ `docker version` trả về thành công vì lệnh đó có thể đang kết nối rootful daemon của hệ thống hoặc một context khác. **Không đổi context mặc định mà không ghi rõ lý do**, vì thao tác tạo/xóa container trên sai daemon có thể phá workflow.

Một số tool kiểm tra thông tin dạng machine-readable:

```bash
# Có thể thay --context rootless bằng socket đã xác minh tương ứng.
docker --context rootless info --format '{{json .SecurityOptions}}'
docker --context rootless info --format 'RootDir={{.DockerRootDir}} Driver={{.Driver}}'

# Xem endpoint của Docker context có thật trong môi trường lab.
docker context inspect rootless
```

Nếu `docker context inspect rootless` báo context không tồn tại, đó là dữ liệu cần điều tra, không phải lý do để tự kết nối vào `/var/run/docker.sock` và báo rootless đã xong. Nếu Docker info có cảnh báo **cgroup-related settings không được hỗ trợ**, ghi lại và kiểm thử quyền hạn tài nguyên thay vì bỏ qua.

### 9.4. Kiểm tra UID mapping thật, không chỉ tên context

Trong một image test có `id`, `cat` và hỗ trợ CPU architecture tương ứng, có thể chạy ở Docker rootless lab đã xác nhận:

```bash
# Chỉ chạy trên rootless engine trong LAB; thay image bằng digest được duyệt.
docker --context rootless run --rm \
  registry.example.com/security-lab/id-tools:approved \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'
```

Kỳ vọng là UID/GID **bên trong** và mapping thể hiện namespace tương ứng. Nếu `id` in `uid=0`, hãy đối chiếu `uid_map` với host user và subordinate ranges, không gọi đó là host root. Nếu image không có shell/`cat` (ví dụ distroless), dùng image test chính thức được phê duyệt hoặc runtime observability có quyền; không tự bật privileged để đọc process.

**Bằng chứng rootless đủ mạnh hơn một dòng `id`:** engine process/daemon identity, socket endpoint, `docker info` SecurityOptions, mapping UID/GID trong process, storage driver, cgroups behavior và functional tests phù hợp.

## 10. Podman rootless và các runtime khác: cùng nguyên lý, khác quy trình

Podman có khả năng chạy container rootless theo mô hình điều khiển khác Docker Engine. Một số bản phát hành sử dụng backend mạng như `slirp4netns` hoặc `pasta` và storage như native overlay/FUSE theo hỗ trợ kernel và cấu hình. Vì thế, user namespace, subuid/subgid, rootless network, cgroup delegation và filesystem vẫn là các **điều kiện cần đánh giá**, nhưng **không được dùng `dockerd-rootless-setuptool.sh` như công cụ cài Podman**.

### 10.1. Kiểm tra hành vi Podman rootless

Trong môi trường Linux lab **đã cài Podman từ gói được duyệt**, có thể dùng:

```bash
# Kiểm tra danh tính Linux host của người chạy lệnh.
id -u

# Xem thông tin runtime đang chạy dưới user hiện tại.
podman info

# Nếu bản Podman hỗ trợ field này, có thể xem rootless qua format.
podman info --format '{{.Host.Security.Rootless}}'

# Liệt kê container thuộc user hiện tại, không khẳng định thấy container user khác.
podman ps -a
```

Lệnh format phụ thuộc phiên bản Podman; nếu không hỗ trợ, đọc `podman info` và tài liệu đi kèm. Không chạy `sudo podman` rồi coi kết quả đại diện cho rootless user hiện tại. Một số cấu hình Podman rootless dùng `systemd --user`/Quadlet hoặc socket service user-level; những cơ chế đó cũng cần quản lý danh tính, runtime directory và linger giống nguyên tắc đã nêu.

### 10.2. Rootless Podman không loại bỏ rủi ro bind mount và socket

Người điều khiển rootless Podman có thể đọc/ghi các dữ liệu mà **host user đó** được phép tiếp cận, tùy mount và permission. Nếu user có SSH credentials, registry tokens, cloud CLI config hoặc secret trên home directory, việc container được bind mount những vùng này vẫn có thể làm lộ credential khi ứng dụng bị khai thác. Thiết kế rootless nên kết hợp **tài khoản service chuyên dụng, không mount toàn bộ `$HOME` và không đưa secret không liên quan vào container**.

## 11. Kubernetes: Pod user namespaces không phải rootless kubelet

### 11.1. Khái niệm `hostUsers: false`

Kubernetes có cơ chế hỗ trợ **user namespace cho Pod** thông qua trường `spec.hostUsers` trong các phiên bản/cấu hình nền tảng phù hợp. Khi `hostUsers: false`, ý nghĩa mong muốn là Pod dùng một **user namespace riêng**, thay vì trực tiếp dùng user namespace của host. UID/GID bên trong được container runtime ánh xạ theo chính sách của nền tảng.

```yaml
# CHỈ LÀ VÍ DỤ ĐỊNH HƯỚNG, cần kiểm tra phiên bản Kubernetes,
# CRI, kernel, volume/CSI và admission policy trước khi áp dụng.
apiVersion: v1
kind: Pod
metadata:
  name: userns-demo
  namespace: security-lab
spec:
  hostUsers: false
  hostPID: false
  hostIPC: false
  hostNetwork: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: demo
      image: registry.example.com/security-lab/app@sha256:REPLACE_WITH_REAL_DIGEST
      securityContext:
        privileged: false
        allowPrivilegeEscalation: false
        capabilities:
          drop:
            - ALL
```

Trường `hostUsers: false` **không chứng minh kubelet, CRI runtime hoặc host daemon chạy rootless**. Node có thể tiếp tục do các dịch vụ hệ thống quyền cao quản lý. Đây là một **lớp tách danh tính của process trong Pod**; nó bổ sung cho `runAsNonRoot`, seccomp, capabilities, LSM và PSS, không thay các biện pháp đó.

### 11.2. Điều kiện tương thích ở cluster

| Tầng | Điều kiện cần xác minh | Hệ quả khi không tương thích |
| --- | --- | --- |
| **Kubernetes API/kubelet version** | Hỗ trợ trường và trạng thái feature user namespaces; policy admission cho phép khai báo | Trường có thể bị reject, tính năng bị tắt hoặc không mang semantics mong đợi |
| **CRI/runtime** | Runtime (containerd/CRI-O và OCI runtime bên dưới) hỗ trợ tạo Pod user namespace/ID mappings | Pod lỗi khi khởi tạo sandbox/container |
| **Linux kernel + FS** | User namespaces và cơ chế mount/ID mapping phù hợp | File access/volume mount lỗi dù PodSpec hợp lệ |
| **Volumes/CSI** | Volume plugin và filesystem có hỗ trợ kiểu Pod user namespace được yêu cầu không? | Mount không tương thích, file owner bị dịch sai hoặc Pod bị từ chối |
| **Pod feature combinations** | Host namespaces, hostPath, privileged và các tùy chọn đặc thù có tương thích phiên bản không? | Tổ hợp có thể không được phép hoặc làm mất mục tiêu cách ly |
| **Security/observability policy** | PSA, admission webhook, SELinux/AppArmor, logging và tracing hiểu UID mapping mới | Cảnh báo sai, policy reject hoặc bỏ sót dấu vết |

**Không có một bảo đảm “mọi cluster Kubernetes hiện đại đều hỗ trợ”** nếu chưa xác định phiên bản API server, kubelet, container runtime, kernel, feature-gate và loại volume. Tình trạng ổn định (*alpha/beta/stable*) của tính năng và tập kết hợp được hỗ trợ có thể thay đổi theo phiên bản; tài liệu vận hành phải chốt version và ma trận tương thích cụ thể.

### 11.3. File ownership khi Pod dùng user namespace

Một workload Pod có thể thấy UID `10001` trong container, nhưng underlying host volume lại có numeric UID khác theo ID mapping. Khi CSI volume, local volume, `emptyDir` hoặc filesystem áp cơ chế ownership/SELinux đặc thù, cần kiểm tra cách runtime và kubelet xử lý. Không tự dùng `chown -R 10001` trên host vì ID bên trong Pod **không nhất thiết trùng** ID trên host.

`fsGroup`, volume ownership, idmapped mounts và `runAsUser` giải quyết **các khía cạnh khác nhau**; một cấu hình có `fsGroup` vẫn cần chạy test đúng loại volume và phiên bản CSI. Trong môi trường có PVC chứa dữ liệu thật, phải sao lưu và kiểm thử restore trước khi chuyển UID mapping.

### 11.4. Hạn chế chia sẻ host namespace và mounts

Khi chuyển sang Pod user namespace, nhiều tổ hợp mở rộng quyền host cần được đánh giá nghiêm ngặt. Chia sẻ host PID/IPC/network hoặc hostPath nhạy cảm có thể trái yêu cầu/giới hạn của tính năng ở phiên bản đang dùng, hoặc làm suy yếu mục tiêu cách ly. Phải dựa vào validation của API/CRI và **positive/negative tests** cho đúng cluster.

Nguyên tắc không thay đổi: ứng dụng thông thường nên `hostPID: false`, `hostIPC: false`, `hostNetwork: false`, `privileged: false`, tránh hostPath/socket, chạy non-root và giữ seccomp/LSM. **Đừng bật `hostUsers: false` để hợp thức hóa một Pod đang yêu cầu privileged và toàn bộ host access.**

### 11.5. Kiểm tra PodSpec và tình trạng thực thi

Các lệnh **chỉ đọc** trên cluster mà học viên được quyền xem:

```bash
# Đọc cấu hình thực tế, các event và node mà Pod được schedule.
kubectl -n security-lab get pod userns-demo -o yaml
kubectl -n security-lab describe pod userns-demo
kubectl -n security-lab get events --sort-by=.lastTimestamp

# Xem template và Pod hiện chạy của workload được quản lý.
kubectl -n security-lab get deployment <deployment-name> -o yaml
kubectl -n security-lab get pods -o wide
```

Khi Pod không tạo được, đọc **lý do chính xác**: API field không được hỗ trợ, admission bị reject, runtime userns sandbox failure, volume ID mapping hay lỗi image. Đừng nhìn mỗi trạng thái `Pending` rồi kết luận kernel không hỗ trợ. Việc Pod `Running` cũng chưa chứng minh UID mapping đã đúng trên node; cần evidence từ runtime/process và volume tests phù hợp.

## 12. Rootless giảm rủi ro gì và không giảm rủi ro gì?

### 12.1. Lợi ích bảo mật có điều kiện

Trong mô hình Docker rootful truyền thống, daemon có quyền rất lớn để quản lý image/container, mounts và resources. Rootless daemon chuyển hoạt động điều khiển sang tài khoản thường với user namespace, nhờ đó **một actor chiếm quyền daemon hoặc process thường khó trực tiếp có quyền root host chỉ từ quyền daemon đó**. Đây là cải thiện lớn cho môi trường developer/build runner/ứng dụng được thiết kế phù hợp.

Tuy nhiên, một actor chiếm user rootless vẫn có thể truy cập **dữ liệu và credential thuộc user đó**, quản lý container/image/volume của chính engine, gây gián đoạn tài nguyên được phân cho user và khai thác những lỗ hổng khác nếu có. Không nên dùng cùng user rootless cho nhiều ứng dụng không tin cậy có khác trust level chỉ vì “cùng là non-root”.

### 12.2. Ma trận mối đe dọa và các điều kiện

| Threat | Điều rootless có thể giảm | Điều rootless không tự xử lý | Kiểm soát còn cần |
| --- | --- | --- | --- |
| Process ứng dụng bị RCE | Không tự có host root qua ánh xạ UID | Actor vẫn có UID/quyền trong namespace, secrets và network access của app | Vá lỗi, non-root, capabilities, seccomp/LSM, RBAC/network |
| Docker Engine API bị lộ | Rootless daemon có quyền host hạn hơn rootful daemon | Client vẫn có thể thao tác mọi container của engine và dữ liệu user | Bảo vệ socket/TLS/SSH, authz, audit, account separation |
| Lộ container secret | Giảm một số đường thao tác host nếu quyền cách ly đúng | Secret mount/env/token vẫn có thể bị đọc bởi process được phép | Secret manager, token scope, rotation, không mount thừa |
| Kernel/runtime vulnerability | Một số attack path do host root/capabilities không còn sẵn | Kernel vẫn dùng chung; user namespace có attack surface riêng | Patching, LSM/seccomp, hardening node, runtime updates |
| Docker/Podman volume sai quyền | Giảm khả năng vô tình ghi tài nguyên root host ngoài mapping | Mount thư mục mà user sở hữu vẫn có thể làm mất dữ liệu | Volume/ACL scope hẹp, backup, read-only nơi phù hợp |
| Lạm dụng tài nguyên | Không cấp tất cả host permissions để điều khiển engine | Nếu cgroup delegation thiếu, giới hạn tài nguyên có thể không enforce | Cgroup v2, systemd delegation, limits và runtime monitoring |
| Lộ CI credentials | Không cho mã build mặc định có root host qua daemon rootless | User runner có thể giữ registry/SSH/cloud token quá quyền | Runner isolation, secret hygiene, scoped identities |
| Tấn công mạng/exfiltration | Rootless mạng có thể giới hạn một số thao tác host | Kết nối ra ngoài vẫn có thể thực hiện theo quyền network của user/container | Egress controls, DNS/TLS authn, logs và policy mạng |

### 12.3. Mô hình kịch bản có ranh giới

**T-ROOTLESS-01 — CI build runner:** Một dependency độc hại được chạy trong job build, có khả năng gọi Docker API của user runner. Nếu đó là rootful daemon/socket, hậu quả có thể lan tới rootful host. Nếu đó là rootless daemon được cô lập, actor thường chỉ có quyền thuộc user runner/namespace đó; tuy nhiên **registry push token và artefact của user runner vẫn là tài sản rủi ro**. Vì vậy thiết kế cần rootless builder **và** loại bỏ release credentials khỏi untrusted jobs.

**T-ROOTLESS-02 — Volume từ host:** Một dịch vụ rootless có bind mount cả `$HOME` của user chạy daemon. Actor khai thác RCE trong app và đọc credential ở thư mục được mount. Rootless không chặn vì host user **đã có quyền đọc các file đó**. Giải pháp là mount đúng đường cần, cấp quyền riêng, dùng secret scope và read-only mounts khi thích hợp.

**T-ROOTLESS-03 — Kernel attack surface:** Một distro cho phép unprivileged user namespace; tác nhân đã là local unprivileged user hoặc có foothold trong process thử khai thác lỗ hổng kernel liên quan namespace. Rootless không loại bỏ nguy cơ này; host cần cập nhật kernel, hạn tác vụ không tin cậy và áp LSM/seccomp khi khả thi. **Không suy từ user namespace có mặt rằng máy đang có một lỗ hổng cụ thể.**

**T-ROOTLESS-04 — Cgroup limits không thực thi:** Một batch worker rootless có lỗi xử lý khiến tạo quá nhiều process. Nếu user-level cgroup không có controller `pids`/giới hạn hiệu quả, tác động có thể lan tới các process khác cùng user hoặc node. Cần kiểm tra limits được enforce, không chỉ khai báo trên command line.

```mermaid
flowchart TD
    A[Foothold: lỗ hổng app hoặc CI job] --> B{Engine thực sự rootless?}
    B -->|Không| C[Đánh giá quyền rootful daemon/socket]
    B -->|Có| D[Giới hạn bởi UID/GID mapping + host user]
    D --> E{Có mount/credential/quyền kernel khác?}
    E -->|Có| F[Rủi ro dữ liệu user, tài nguyên, kernel, mạng]
    E -->|Không hoặc đã hạn| G[Blast radius giảm, không bằng không]
    C --> H[Node và workload có thể bị ảnh hưởng theo quyền thực tế]
    F --> I[Kiểm chứng quyền, thực thi policy, logs]
    G --> I
```

**Điểm then chốt:** Không dùng rootless như một lý do bỏ qua image signing, SBOM, container scanning, supply-chain review, Pod Security Standards hoặc runtime monitoring. Các lớp này xử lý những đường tấn công khác nhau và cùng cần có trong `DEVSECOPS_CONTAINER_SECURITY`.

## 13. Ma trận đánh giá mức sẵn sàng trước khi triển khai

Để tránh tranh luận “kernel đủ mới là chạy được”, hãy kiểm tra theo **nhiều lớp độc lập**. Mỗi mục phải có bằng chứng `PASS`, `FAIL`, `INCONCLUSIVE` hoặc `NOT_APPLICABLE`; không điền `PASS` khi chỉ có một giá trị mặc định được nhìn thấy.

| ID | Điều kiện / mục tiêu | Cách kiểm chứng | Kết quả cần có trước rollout |
| --- | --- | --- | --- |
| `PRE-01` | Kernel và policy cho phép unprivileged user namespace | Kernel/distribution info, `unshare --user --map-root-user id` trên lab, LSM logs | Namespace tạo được dưới user thường, policy được chấp thuận |
| `PRE-02` | Subordinate UID/GID ranges được cấp đúng | `/etc/subuid`, `/etc/subgid` hoặc identity source thực, review conflict | Đủ range, không chồng lấn ngoài thiết kế |
| `PRE-03` | Mapping helpers hợp lệ | `command -v newuidmap newgidmap`, runtime startup | Helpers đúng version/quyền, không có mapping error |
| `PRE-04` | Engine/runtime hỗ trợ rootless và OS đã chọn | Engine/CRI version, installer preflight, package integrity | Có support matrix phù hợp, không cài script không tin cậy |
| `PRE-05` | Cgroups v2/delegation đáp ứng giới hạn | `stat -fc %T /sys/fs/cgroup`, cgroup controllers, runtime info và limit tests | CPU/memory/pids phù hợp hoặc có ngoại lệ đã duyệt |
| `PRE-06` | User manager và socket lifecycle hoạt động | `systemctl --user`, `XDG_RUNTIME_DIR`, linger policy khi cần | Service chạy/restart/reboot đúng yêu cầu |
| `PRE-07` | Storage driver và filesystem hỗ trợ | `findmnt`, Docker/Podman info, pull/build, disk quota test | Driver đúng, không lỗi ownership/layer, hiệu năng đủ |
| `PRE-08` | Bind mounts và volume ownership hợp lệ | UID map, host ACL/LSM, test read/write trên dữ liệu giả | Không cần quyền host quá rộng; data backup/restore được |
| `PRE-09` | Network/DNS/port forwarding đúng | DNS, TLS, reverse proxy, egress và load tests | Service đúng cổng, latency/SLO và network ACL được chứng minh |
| `PRE-10` | Rootless thực sự được chọn | `docker info` SecurityOptions, socket, engine process identity, UID map | Không vô tình kết nối rootful Docker context |
| `PRE-11` | Credentials và socket được bảo vệ | User service home, socket permissions, SSH/registry token review | Không dùng shared secrets hoặc mount home/socket thừa |
| `PRE-12` | Kernel/engine/runtime được cập nhật và giám sát | Patch policy, image trust, SecOps coverage, runtime alert | Rootless là **một lớp** trong defense in depth |
| `PRE-13` | Phương án khôi phục đã thử | Service lifecycle, storage restore, profile rollback | Có owner, thời hạn và bước phục hồi có thể thực hiện |

**Phân loại trạng thái:**

- `PASS`: phép kiểm tra có bằng chứng trên đúng engine/kernel/filesystem/node group mục tiêu.
- `FAIL`: điều kiện cần chưa đạt hoặc negative test cho thấy quyền ngoài ý định có thể thực hiện.
- `INCONCLUSIVE`: thiếu thông tin, chưa được phép thử hoặc kết quả không chứng minh được ranh giới muốn kiểm tra.
- `NOT_APPLICABLE`: điều kiện không áp dụng **có lý do**, ví dụ không dùng systemd user service; phải ghi phương án vận hành thay thế.

**Không có `PASS` ở `PRE-10` thì không nên tuyên bố hệ thống chạy rootless**, cho dù `runAsNonRoot` của ứng dụng đã đúng. **Không có `PASS` ở `PRE-05` thì không nên cam kết cgroup resource limits được enforce**, cho dù container vẫn khởi động.

## 14. Kiểm chứng dương và âm trên một lab rootless

### 14.1. Kế hoạch thử nghiệm tối thiểu

| Test ID | Positive test (phải thành công) | Negative test (phải bị giới hạn) | Lớp được chứng minh |
| --- | --- | --- | --- |
| `T-USERNS` | User thường tạo namespace và thấy mapping riêng | Không có quyền root trên host chỉ vì `id` trong namespace là UID 0 | Kernel user namespace và UID mapping |
| `T-ENGINE` | Docker rootless context kết nối được daemon user-level | Rootful context/socket không được dùng cho job rootless | Daemon identity và endpoint |
| `T-UIDMAP` | Image test `id` và `uid_map` đúng expected mapping | Container không tự đọc/ghi dữ liệu host ngoài quyền user | UID/GID mapping và host DAC/LSM |
| `T-STORAGE` | Pull image, ghi volume hợp lệ, restart và đọc dữ liệu | File root-owned thử nghiệm không trở thành writable do rootless | Storage + bind mount permissions |
| `T-RESOURCE` | `--memory`, `--pids-limit` được áp và app bình thường | Vượt giới hạn trong bài test an toàn bị hạn theo cgroup | Cgroup v2/delegation và enforce |
| `T-NETWORK` | App được xuất qua port không đặc quyền, DNS/TLS hoạt động | Đích ngoài allowlist hoặc port host không được cấp quyền không tự mở | Rootless networking và firewall |
| `T-SESSION` | Engine phục hồi theo yêu cầu sau logout/reboot | Service user không vô tình thay đổi system rootful daemon | User-level service và lifecycle |
| `T-CI` | Trusted job dùng đúng builder và registry credential scope | Untrusted PR job không có socket/credential production | Build isolation và danh tính |
| `T-K8S-USERNS` | Pod `hostUsers: false` chạy với volume tương thích trên cluster được hỗ trợ | Tổ hợp Pod userns trái policy/không hỗ trợ bị reject đúng lý do | Kubernetes API/CRI/kernel compatibility |

Một negative test chỉ là `PASS` nếu **đối tượng bị cấm vì đúng cơ chế**: ví dụ không đọc được file host **do quyền DAC/LSM với UID mapping đúng**, chứ không phải vì file không tồn tại trong volume; hoặc Pod bị từ chối do `hostUsers` unsupported, không vì image digest placeholder sai. Cần ghi điểm chặn chính xác.

### 14.2. Ví dụ lab kiểm tra ánh xạ và quyền host bằng một file giả

Trong **máy lab riêng**, admin có thể chuẩn bị hai tài sản kiểm thử không chứa dữ liệu thật: một thư mục ghi được bởi `deploybot` và một thư mục root-owned có quyền hạn chế. Container rootless chỉ được mount vùng được phép, **không mount đường `/etc`, `$HOME` hoặc `/var/run/docker.sock` của production**.

Quy trình logic:

1. Xác minh user `deploybot` có subordinate IDs và rootless engine thực sự chạy dưới user đó.
2. Dùng một image test được duyệt, chạy container với **volume test của riêng `deploybot`**.
3. Đọc `id`, `/proc/self/uid_map`, `/proc/self/gid_map`; ghi file thử vào volume hợp lệ.
4. Kiểm tra trên host file mới xuất hiện với numeric owner được mapping như dự kiến.
5. Đối với negative test quyền host, dùng **tài nguyên giả root-owned được admin tạo sẵn** và chỉ thử thao tác vô hại dưới sự cho phép; chứng minh user namespace không cấp root host access.
6. Gỡ test workload, làm sạch test artifacts **chỉ trong thư mục lab**, lưu kết quả và không chạm dữ liệu host khác.

Đây là bài kiểm chứng ranh giới; không cần xây dựng hay khai thác một container escape. Không sử dụng `chmod 777` hoặc `chown -R` để làm negative test trở thành success.

### 14.3. Test tài nguyên với cgroups

Nếu engine/cgroup v2 hỗ trợ, thiết kế một bài test **có giới hạn nghiêm ngặt và ngắn** sử dụng container được duyệt để quan sát memory/cpu/pid controls. Ghi `docker info` cgroup driver, thông số limit, observed resource use và event khi chạm giới hạn; xác minh giới hạn hoạt động theo thông số mà engine thực sự hỗ trợ.

Không dùng chương trình fork bomb, làm đầy disk hoặc cố ý OOM node production để “chứng minh bảo mật”. Có thể dùng workload test do SRE phê duyệt, resource budget nhỏ và timeout rõ ràng trong VM lab. Một test vượt giới hạn nhưng container vẫn chạy **không tự chứng minh cgroup bypass**: cần xem controller delegation, báo cáo runtime và phép đo.

### 14.4. Chứng minh đúng kết nối rootless

Trên Docker lab đã được setup thành công, có thể thu kết quả của các phép kiểm tra không phá dữ liệu:

```bash
# Kiểm tra user đang thao tác, context và thông tin rootless security.
id -u
docker context ls
docker --context rootless info --format '{{json .SecurityOptions}}'
docker --context rootless info --format 'RootDir={{.DockerRootDir}} Driver={{.Driver}}'

# Chỉ đọc trạng thái user service, nếu systemd đang quản lý.
systemctl --user status docker 2>/dev/null || true
```

Nếu context `rootless` không có, dùng endpoint đã được xác minh cho rootless engine (ví dụ Unix socket trong `XDG_RUNTIME_DIR`) hoặc kiểm tra installation trước; không tự chuyển sang rootful context rồi ghi `T-ENGINE=PASS`. Các lệnh trên chỉ cung cấp **một phần bằng chứng**, phải đối chiếu với engine user identity và UID mappings.

### 14.5. Mẫu hồ sơ ghi lại kết quả kiểm chứng

```yaml
# Hồ sơ kiểm chứng mang tính minh họa, KHÔNG phải Kubernetes resource.
verification_id: ROOTLESS-LAB-EXAMPLE-01
owner: platform-security
environment: security-lab
host: REPLACE_WITH_APPROVED_LAB_HOST
host_user: deploybot
uid: REPLACE_WITH_OBSERVED_HOST_UID
kernel_version: REPLACE_WITH_OBSERVED_VERSION
engine: docker-rootless
engine_version: REPLACE_WITH_OBSERVED_VERSION
architecture: REPLACE_WITH_OBSERVED_ARCH
subuid_range: REPLACE_WITH_APPROVED_RANGE
subgid_range: REPLACE_WITH_APPROVED_RANGE
docker_context: rootless
engine_socket: REPLACE_WITH_VERIFIED_USER_SOCKET
storage_driver: REPLACE_WITH_OBSERVED_DRIVER
cgroup_mode: REPLACE_WITH_OBSERVED_CGROUP_MODE
network_backend: REPLACE_WITH_OBSERVED_BACKEND
tests:
  - id: T-USERNS
    expected: PASS
    observed: NOT_RUN
  - id: T-STORAGE
    expected: PASS
    observed: NOT_RUN
  - id: T-NETWORK
    expected: PASS
    observed: NOT_RUN
  - id: T-RESOURCE
    expected: PASS
    observed: NOT_RUN
decision: INCONCLUSIVE
evidence_reference: REPLACE_WITH_SECURE_TEST_REPORT
```

`NOT_RUN` và `INCONCLUSIVE` là chủ đích: **không tự tuyên bố PASS khi chưa thực hiện phép thử**. Hồ sơ nên liên kết kết quả với image digest, engine/kernel version, storage driver và thời gian; tránh lưu token Docker/registry, SSH private key hay secrets vào bản ghi.

## 15. Xử lý lỗi thường gặp theo điều kiện thiếu

### 15.1. Ma trận sự cố

| Triệu chứng | Nguyên nhân **có thể** | Bước xác minh | Hướng khắc phục được kiểm soát |
| --- | --- | --- | --- |
| `unshare`: `Operation not permitted` | Userns bị sysctl/LSM/seccomp chặn, nested runner thiếu quyền, quota namespace | Kernel/LSM logs, policy, chạy từ user session lab | Dùng host/runtime hỗ trợ hoặc thay policy qua review; không bật privileged hàng loạt |
| `newuidmap`: `command not found` | Thiếu gói mapping helper | Kiểm tra package/path trên host | Cài package đã ký từ distro repository được duyệt |
| Mapping `uid_map`/`gid_map` lỗi | Thiếu subuid/subgid, range không đủ, helper không có quyền hoặc policy chặn | User identity, ranges, helper logs | Admin cấp dải hợp lệ, tránh chồng lấn; không chỉnh mapping bằng tay tùy tiện |
| `dockerd-rootless-setuptool.sh` không tồn tại | Chưa cài rootless extras hoặc phiên bản phân phối khác | Engine package inventory/version | Cài bộ rootless được hỗ trợ từ nguồn tin cậy |
| `systemctl --user`: `Failed to connect to bus` | Không có user manager/session, XDG_RUNTIME_DIR không hợp lệ | `loginctl`, user session, environment | Dùng login session chuẩn hoặc service manager phù hợp; không chạy dưới root shell |
| Daemon tắt khi logout | User service lifecycle/linger chưa đáp ứng yêu cầu | `loginctl show-user`, systemd user unit | Review và bật linger bởi người có quyền nếu thiết kế cần daemon tồn tại sau logout |
| CLI đang thấy container rootful cũ | Docker context/`DOCKER_HOST` trỏ nhầm socket | `docker context ls`, `docker info`, socket path | Chỉ định context rootless rõ ràng, không thao tác phá dữ liệu |
| Lỗi overlay hoặc mount FUSE | Kernel/FS không hỗ trợ overlay rootless, thiếu `fuse-overlayfs` hoặc `/dev/fuse` bị hạn | Storage driver, kernel/mount logs, `findmnt` | Chọn driver được hỗ trợ, local filesystem, nâng cấp có kiểm soát |
| Image unpack `chown` thất bại | UID/GID không map được, subordinate range quá hẹp hoặc filesystem không hỗ trợ | Image file owners, mapping, runtime error | Sửa mapping/driver hoặc image tương thích, kiểm thử backup/restore |
| `permission denied` với host volume | Host ACL/SELinux/user mapping không cho phép | `id`, `uid_map`, host file owner/ACL, LSM logs | Mount phạm vi hẹp, cấp quyền chính đáng, không dùng `chmod 777` |
| Publish cổng 80/443 không hoạt động | Port thấp yêu cầu quyền hoặc driver/network mapping không phù hợp | `sysctl`/port helper log, app port, firewall | Dùng reverse proxy/cổng 8080, phê duyệt giải pháp quyền hẹp nếu cần |
| DNS/IPv6 hoặc source IP khác trước | Backend mạng userspace và port forwarding thay semantics | Network backend, packet/flow test trong lab | Chọn backend được hỗ trợ, cập nhật proxy/service config có test |
| `--memory`/`--cpus` không hoạt động | Cgroups v2 hoặc delegation/controllers chưa sẵn sàng | `docker info`, cgroup v2 tree, limit test | Bật delegation đúng phạm vi hoặc chọn host tương thích |
| Pod `hostUsers: false` không tạo | API/CRI/kernel/volume không hỗ trợ hoặc policy reject | Pod events, kubelet/CRI logs, feature status | Chọn node/runtime/version hỗ trợ, sửa PodSpec/volume phù hợp |
| Runtime telemetry hiển thị UID số lạ | Numeric ID mapping khác host UID | `/proc/<pid>/uid_map`, audit pipeline identity model | Chuyển đổi/ghi rõ cả inside UID và host UID trong logs |

**Không xếp mọi lỗi `EPERM` vào “kernel thiếu rootless support”.** Cùng mã lỗi có thể đến từ DAC, SELinux/AppArmor, seccomp, thiếu capabilities, blocked userns, quota cgroup hoặc quyền filesystem. Triage phải ghi rõ **lệnh, user, môi trường, engine, version, path và điều kiện** trước khi sửa.

### 15.2. Phân biệt lỗi user namespace với lỗi ứng dụng

Nếu daemon rootless đã khởi động nhưng một container Java bị lỗi truy cập file cấu hình, đó có thể là vấn đề **volume ownership/permissions** chứ không phải user namespace không hoạt động. Nếu container chạy nhưng không thể truy cập database, kiểm tra DNS/network backend, firewall và authn; đừng sửa subordinate IDs chỉ vì kết nối mạng thất bại.

Nếu host dùng cgroup v1 và engine báo giới hạn memory bị bỏ qua, **rootless engine có thể vẫn chạy container**, nhưng readiness cho workload production cần resource isolation chưa đạt. Cần đưa kết quả vào ma trận `PRE-05` và chọn phương án hạ tầng phù hợp thay vì giấu cảnh báo.

## 16. Thiết kế triển khai và vận hành rootless ở production

### 16.1. Chọn workload phù hợp trước khi thay cả nền tảng

Rootless thường hấp dẫn với **development environments, build workers, batch tasks, application services không đòi quyền thiết bị/host đặc biệt**. Một số agent quan sát node, network plugin hoặc trình điều khiển thiết bị có yêu cầu kernel/network/host mount chuyên biệt có thể không tương thích hoàn toàn; với trường hợp đó, cần thiết kế một **thành phần hạ tầng riêng được cấp quyền tối thiểu**, không nới toàn bộ workload.

| Loại workload | Hướng đánh giá | Rủi ro phải giải quyết bổ sung |
| --- | --- | --- |
| API nghiệp vụ | Thường phù hợp nếu có image, volume và port thông thường | Non-root app, secret scope, egress, cgroups và SLO |
| CI build worker | Phù hợp khi builder/runtime/rootless được hỗ trợ | Untrusted PR jobs, registry credentials, cache trust, runner isolation |
| Database hoặc stateful service | Có thể phù hợp với storage/permissions hỗ trợ | UID mapping bền vững, volume consistency, backup/restore và performance |
| Exporter/monitoring agent | Phải xem metric/API nào cần host access | Không tự thêm privileged, host mounts, socket rootful để bù giới hạn |
| CNI/storage/kernel driver | Thường đòi quyền host/phần cứng chuyên biệt | Tách control plane, thiết kế agent hẹp, admission và audit |
| User development desktop | Có thể giảm phụ thuộc rootful daemon | Home secrets, socket permission, quota và lifecycle user service |

### 16.2. Điều kiện dành cho node pool/rootless runner

Trước khi nhân rộng rootless engine, chuẩn hóa qua cấu hình hạ tầng được review:

1. **OS/kernel baseline:** version, patch level, userns/LSM policy, package repositories tin cậy.
2. **Danh tính:** user service chuyên trách, subordinate ID ranges không chồng, account lifecycle/rotation và quyền home directory.
3. **Engine:** phiên bản, rootless setup, user-level service, socket endpoint, storage driver và policy update.
4. **Mạng:** port forwarding/proxy, DNS, IPv4/IPv6, firewall, log source IP, network SLO.
5. **Tài nguyên:** cgroup v2, controller delegation, giới hạn CPU/RAM/PIDs được thử.
6. **Storage:** local filesystem được hỗ trợ, data root, quota/cleanup, volume owner/mapping, backup/restore.
7. **Supply chain:** trusted registry, image digest, SBOM/scan/provenance, bảo vệ credential pull/push và signing key.
8. **Runtime controls:** non-root app khi có thể, capabilities hẹp, seccomp, AppArmor/SELinux, tránh bind mount sensitive paths.
9. **Observability:** daemon/user-service logs, socket access inventory, resource pressure, mapping failures và runtime alerts.
10. **Incident response:** phương án cô lập user/runner, thu hồi registry/CI keys, phục hồi image/volume, reimage node nếu có bằng chứng host compromise.

Một node pool rootless chuyên dụng giảm nguy cơ lạm dụng daemon rootful đối với những workload thích hợp, nhưng **vẫn cần ranh giới giữa các tenant/user**. Không đặt dữ liệu hoặc secrets của nhiều trust domain dưới cùng một user account nếu actor từ workload này có thể đọc dữ liệu của workload kia.

### 16.3. Quy trình migration từ Docker rootful sang rootless

Đây **không đơn giản là đổi socket path**. Container, image, volume, network và data root của hai daemon có thể khác nhau; ownership và driver cần được chuyển đổi có kiểm soát.

```mermaid
flowchart TD
    A[Inventory rootful workload và volumes] --> B[Đánh giá userns/kernel/cgroup/network/storage]
    B --> C[Chuẩn bị user, subordinate IDs, rootless engine lab]
    C --> D[Functional + security tests, backup/restore]
    D --> E{Có đáp ứng chức năng và quyền?}
    E -->|Chưa| F[Sửa architecture/permissions trong staging]
    F --> D
    E -->|Có| G[Canary workload/runner không critical]
    G --> H[So sánh data, SLO, logging, quyền socket]
    H --> I{Đạt guardrails?}
    I -->|Không| J[Rollback có kiểm soát]
    I -->|Có| K[Chuyển dần và ngừng đường rootful không cần thiết]
```

Các việc cần làm trước migration:

- **Inventory:** container/process, image digest, volumes, host mounts, network ports, credential/secret, cgroup limits, user/group trong image, nhiệm vụ backup.
- **Data:** xác định ownership trên filesystem, backup snapshot/restore test, quy trình chuyển dữ liệu giữ tính nhất quán; tránh copy raw image store/volume rồi thay owner bừa bãi.
- **Networking:** lập mapping port, reverse proxy, hostname/service discovery, TLS/ingress, firewall; đo latency trước/sau.
- **Khả năng khôi phục:** giữ kế hoạch chuyển lại workload **mà không ghi đè dữ liệu mới**; nếu stateful app, phải có chiến lược cutover và rollback rõ ràng.
- **CI/deploy:** thay đổi context/socket theo environment, revoke credential rootful không còn dùng và ngăn pipeline tự quay lại rootful daemon khi rootless thất bại.
- **Vận hành:** xác minh rootless service khởi động sau reboot, nhật ký được thu thập và các team biết cách phân biệt user-level với system Docker daemon.

### 16.4. Không mở rộng trust qua rootless engine API

Một Docker rootless socket vẫn là **quyền quản lý đầy đủ những container/volume/image của user engine** theo khả năng daemon. Nếu gắn socket rootless vào một web app công khai, attacker RCE có thể ảnh hưởng tất cả workload và dữ liệu cùng user đó. Rootless làm giảm quyền đối với host, **không biến socket quản trị thành API read-only**.

Vì vậy, nguyên tắc truy cập từ xa vẫn là: không mở daemon TCP API không cần thiết; dùng SSH/mTLS và policy nếu có nhu cầu; cấp danh tính, key và quyền theo workflow; hạn network source; ghi audit và giám sát key lộ. Đừng cho một builder của untrusted PR dùng rootless daemon của release job đang giữ signing keys hoặc registry push tokens.

### 16.5. Những chỉ số vận hành đáng theo dõi

| Chỉ số | Ý nghĩa | Cách tránh diễn giải sai |
| --- | --- | --- |
| % workload có rootless engine được **xác minh** | Phạm vi áp dụng giảm quyền daemon | Không tính Pod `runAsNonRoot` như Docker rootless nếu daemon còn rootful |
| % node đủ userns/subuid/subgid preflight | Độ sẵn sàng OS/identity | Một lệnh `unshare` pass không chứng minh network/storage cũng sẵn sàng |
| % worker có memory/pids limits **được enforce** | Kiểm soát tài nguyên thực tế | Không tính chỉ số dựa trên flags cấu hình mà thiếu runtime test |
| Số lỗi UID/GID mapping, storage, port forwarding | Rủi ro hoạt động khi migration | Phân biệt lỗi filesystem với lỗi userns/kernel |
| Số user/socket có quyền thao tác engine | Bề mặt quản trị | User socket rootless vẫn có quyền lớn với tài nguyên của user |
| Số ngoại lệ rootful/privileged còn hiệu lực | Rủi ro còn lại và kế hoạch giảm quyền | Phải có owner, lý do, hạn hết và guardrails |
| Thời gian khôi phục sau reboot/restore | Độ tin cậy của user-level service và storage | Cần thử trên topology thực, không chỉ startup trên laptop |

## 17. Bài thực hành tổng hợp: đánh giá một host cho Docker rootless

### 17.1. Đề bài

Một nhóm DevSecOps muốn chuyển worker build image `builder-a` từ Docker daemon rootful sang rootless. Worker chạy dưới tài khoản `buildrunner`, có các job build app bằng Go và Node.js, đẩy image đã scan/SBOM lên private registry. Pipeline chạy cả PR từ contributor không thuộc nhóm release và trusted release jobs.

Đội vận hành có những thông tin **giả định chưa đầy đủ**:

| ID | Thông tin đã cung cấp | Dữ liệu còn thiếu |
| --- | --- | --- |
| `A1` | OS là Linux, kernel đủ mới theo quản trị viên | User namespaces có bị AppArmor/sysctl hạn chế không? |
| `A2` | `/etc/subuid` có `buildrunner:300000:65536` | `/etc/subgid` có đúng dải không, dải có overlap không? |
| `A3` | Helper `newuidmap` có trong PATH | `newgidmap` và quyền helper có hợp lệ không? |
| `A4` | Home của user nằm trên NFS | Data root Docker rootless có thể dùng được không? Có local disk thay thế? |
| `A5` | Host dùng cgroup v2 | User service đã được delegation các controllers cần thiết chưa? |
| `A6` | Port 80 đang được rootful reverse proxy quản lý | Rootless build worker có thật sự cần publish port 80 không? |
| `A7` | Một số job mount `$HOME/.docker` để lấy registry credential | PR jobs có thể đọc credential release không? |
| `A8` | Team muốn chạy rootless Docker như user service | `XDG_RUNTIME_DIR`/linger sau reboot đã kiểm chứng chưa? |
| `A9` | Một test Docker CLI đã thành công | Test dùng context/socket rootless hay vô tình dùng `/var/run/docker.sock`? |

**Yêu cầu:** không sửa ngay host production. Người học phải đánh giá điều kiện, xác định blocker, đưa kiến trúc khả thi và đề xuất phép thử trên VM/runner lab tương đương. Những dòng đã cho không chứng minh hệ thống **đã rootless**.

### 17.2. Nhiệm vụ

1. Phân biệt **daemon rootless**, rootful engine với `userns-remap` và container `USER 10001`. Giải thích tại sao một trường hợp không thay thế hai trường hợp kia.
2. Viết lệnh kiểm tra chỉ đọc cho user namespace, user ID, subordinate UID/GID, helpers, filesystem home, cgroup v2, user service và Docker context.
3. Tạo **preflight table** cho `A1`–`A9`, điền `PASS`, `FAIL` hoặc `INCONCLUSIVE` dựa **chỉ trên dữ kiện đã cho**; không suy từ kernel version mà kết luận `A1=PASS`.
4. Đề xuất cách đặt data root trên **local filesystem được hỗ trợ** thay cho home NFS nếu runtime hiện tại không hỗ trợ; nêu quyền file, quota và backup/restore.
5. Xây phương án user-level service có startup/reboot/linger rõ ràng; không chạy daemon trong root shell hoặc gắn lại rootful socket để làm test xanh.
6. Thiết kế CI isolation cho untrusted PR jobs: không được nhìn thấy release registry credentials, signing keys hay quyền thao tác daemon của trusted release.
7. Soạn test plan gồm **positive** userns/mapping, storage, networking, cgroup limits và **negative** host-file permission, sai context/socket, access tới registry credential ngoài quyền.
8. Đề xuất cơ chế giám sát runtime, audit socket, phát hiện `docker context` trỏ sai daemon và những bước xử lý khi rootless service lỗi sau reboot.
9. Viết một hồ sơ ngoại lệ nếu có chức năng bắt buộc dùng rootful daemon; phạm vi job, identity, node isolation, owner, thời hạn, compensation và lộ trình loại bỏ.
10. Định nghĩa điều kiện go/no-go cho canary và full migration; nêu rollback plan tránh mất dữ liệu hoặc tăng quyền vô tình.

### 17.3. Hướng phân tích tham khảo

| Tình huống | Kết luận hợp lý từ dữ liệu đầu vào | Quyết định/kiểm chứng tiếp theo |
| --- | --- | --- |
| Chỉ biết kernel “đủ mới” | `INCONCLUSIVE`: chưa có userns/LSM policy test | Thử `unshare` theo phép được phê duyệt trên user thật và đọc policy |
| Có `/etc/subuid` nhưng chưa rõ `/etc/subgid` | `INCONCLUSIVE`: chưa chứng minh đủ UID **và** GID mapping | Kiểm tra cả hai nguồn, helpers và overlap |
| Home trên NFS | **Risk/blocker cần xác minh ngay** cho rootless Docker data root | Chọn local supported storage và thử image pull/build, backups |
| Cgroup v2 đã có | `INCONCLUSIVE` cho enforcement | Kiểm tra systemd delegation và resource test |
| Port 80 do reverse proxy rootful quản lý | Không có lý do hiển nhiên buộc builder rootless bind 80 | Giữ reverse proxy/service separation nếu cần publish app |
| PR job dùng `$HOME/.docker` | Nguy cơ lộ registry credential theo quyền mount | Tách user/runner/cache, dùng token scope hẹp và secret injection chỉ trusted jobs |
| `docker version` thành công | Không kết luận được rootless | Xác minh Docker socket/context, SecurityOptions và daemon identity |

### 17.4. Acceptance criteria gợi ý

```gherkin
Feature: Rootless build worker readiness

Scenario: Approved worker runs with the intended rootless engine
  Given an unprivileged buildrunner with approved subordinate ID ranges
  And a supported local storage driver and delegated cgroup controllers
  When the approved rootless service starts in the lab
  Then Docker CLI selects the expected user-owned socket
  And runtime inspection confirms rootless mode and user namespace mapping
  And image build, registry pull and approved publish workflow work correctly

Scenario: Untrusted CI job cannot control release host or use release secrets
  Given a pull request job with untrusted code
  When that job runs in an isolated runner environment
  Then it cannot access the production Docker socket or daemon credentials
  And it cannot read the release registry token or image signing key
  And attempts outside its permission scope are denied with evidence
```

**Không sử dụng Gherkin như bằng chứng thực thi:** Một kịch bản chỉ được đánh dấu `PASS` sau khi chạy với môi trường, policy và identity thực tế; nếu không có quyền làm test, ghi `NOT_RUN`/`INCONCLUSIVE` cùng owner và mốc hoàn tất.

### 17.5. Tiêu chí chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| Hiểu user namespace | Giải thích UID/GID mapping và khác biệt host root/container root đúng |
| Nhận diện đủ tiền điều kiện | Có kernel, LSM, subordinate IDs/helpers, cgroups, systemd, storage, mạng |
| Phân biệt mô hình | Không nhầm Docker rootless với non-root app, `userns-remap` hoặc Pod `hostUsers: false` |
| Bảo vệ CI | Không cấp rootful socket/registry release secrets cho untrusted job |
| Kiểm chứng hai chiều | Có positive + negative tests, expected/observed và evidence chuẩn |
| Quyết định triển khai | Nêu blocker chính đáng, phương án thay thế, canary/rollback và owner |
| Vận hành | Có logging, identity rotation, user service recovery và patching |

## 18. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai/chưa đủ | Cách nghĩ hoặc thử đúng |
| --- | --- | --- |
| “Dockerfile có `USER 10001` nghĩa là daemon rootless.” | UID của app khác với UID của engine host | Kiểm tra engine process, socket và `docker info` rootless indicator |
| “`id` trong container ra `root` nghĩa là host root.” | UID 0 có thể được user namespace ánh xạ thành UID host không đặc quyền | Đọc `uid_map`/`gid_map` trong đúng process namespace |
| “`userns-remap` khiến `dockerd` hết chạy root.” | Nó chỉ ánh xạ process container; daemon có thể vẫn rootful | Kiểm tra daemon account và runtime mode riêng |
| “Kernel mới nghĩa là user namespace chắc chắn bật.” | Distro policy/LSM/sysctl/container-cha có thể chặn | Chạy preflight hợp lệ và đọc log/policy |
| “Có `/etc/subuid` là đủ.” | Còn subgid, helper, dải không chồng và mapping behavior | Kiểm tra cả UID/GID mapping thực tế |
| “Subordinate IDs có thể cấp trùng để tiện backup.” | Numeric ownership và isolation có thể bị chồng lên nhau | Phân bổ dải có kiểm toán và migration plan |
| “`uid=0` trong user namespace cho phép đọc `/root` của host.” | DAC/LSM và UID mapping ở host vẫn hạn quyền | Test host permission trên tài nguyên giả, không động dữ liệu thật |
| “Rootless luôn chạy cgroup limits giống rootful.” | Cgroup v2/controllers phải được delegate cho user service | Resource test + engine info, không chỉ manifest/flags |
| “Mọi rootless backend phải có `slirp4netns` và `fuse-overlayfs`.” | Backend storage/network tùy kernel, distro, runtime và version | Đối chiếu driver thực tế và support matrix |
| “Rootless container tự bind host port 80.” | Cổng đặc quyền/forwarding có điều kiện | Dùng port không đặc quyền và reverse proxy |
| “`--network=host` ở Docker rootless luôn như rootful.” | Một số setup dùng RootlessKit network namespace | Thử reachability/namespace trên đúng backend |
| “Đã dùng rootless nên socket quản trị không đáng ngại.” | Client có quyền engine có thể sửa mọi tài nguyên user engine | Bảo vệ socket/SSH/TLS, phân quyền và audit |
| “`hostUsers: false` làm cả Kubernetes cluster rootless.” | Chỉ là một lựa chọn user namespace ở phạm vi Pod khi được hỗ trợ | Kiểm tra API/CRI/kubelet architecture và UID mapping |
| “Pod user namespace luôn hỗ trợ mọi PVC/hostPath.” | Volume/CSI, kernel và version có điều kiện tương thích | Test plugin và filesystem cụ thể trước migration |
| “Rootless giảm quyền rồi có thể bỏ seccomp, scan image và RBAC.” | Những kiểm soát bảo vệ các bề mặt khác nhau | Defense in depth với image trust, UID, LSM, secrets, network |
| “Rootless chạy rồi nghĩa là production-ready.” | Còn SLO, storage, cgroup limits, reboot lifecycle, backup, audit | Readiness matrix, canary và rollback có bằng chứng |
| “Lỗi quyền thì thêm user vào nhóm `docker`.” | Nhóm `docker` của rootful daemon có thể trao quyền host rất rộng | Sửa đúng userns/FS/LSM condition, không cấp quyền rộng |

## 19. Checklist triển khai rootless và user namespace

- [ ] Đã xác định mô hình mục tiêu: Docker Engine rootless, Podman rootless, Docker `userns-remap`, Kubernetes Pod userns hay chỉ non-root process.
- [ ] Có threat model riêng cho host user, daemon socket, container workload, kernel, secrets và network.
- [ ] Kernel, distro, LSM và policy thực sự cho phép unprivileged user namespace trên node mục tiêu; thử bằng tài khoản thường trong lab.
- [ ] `/etc/subuid`, `/etc/subgid` hoặc identity backend tương ứng được cấp dải đúng user, đủ rộng, không trùng ngoài thiết kế.
- [ ] `newuidmap`/`newgidmap` hoặc cơ chế engine cần thiết có mặt, được quản lý bằng OS package/policy được tin cậy.
- [ ] `uid_map`/`gid_map` thực tế phù hợp kiến trúc; hiểu vì sao UID 0 bên trong không có nghĩa host root.
- [ ] Rootless engine/runtime version hỗ trợ OS/kernel và các helper trong môi trường, kể cả nested CI nếu có.
- [ ] Cgroup v2 và user-level controller delegation được kiểm chứng; memory/CPU/pids limits **enforce thực tế** hoặc có ngoại lệ rõ ràng.
- [ ] User-level service và `XDG_RUNTIME_DIR` hoạt động; logout/reboot/linger behavior được thử theo yêu cầu SLA.
- [ ] Data root nằm trên filesystem được hỗ trợ, có storage driver phù hợp, quota, backup/restore và quyền truy cập đúng.
- [ ] Không mount toàn `$HOME`, rootful Docker socket hay host secrets vào container ứng dụng chỉ để nó chạy rootless.
- [ ] Rootless network backend, DNS, IPv4/IPv6, port forwarding, source IP và SLO được thử trên môi trường tương ứng.
- [ ] Cổng thấp được cung cấp qua reverse proxy/gateway hoặc ngoại lệ hẹp; không sửa global sysctl để né lỗi permission vô cớ.
- [ ] CLI, context và socket được xác minh trỏ **đúng rootless daemon**; không đánh dấu PASS chỉ dựa trên `docker version`.
- [ ] Kubernetes `hostUsers: false` (nếu dùng) có support matrix API/kubelet/CRI/kernel/CSI, volume tests và admission policy riêng.
- [ ] Workload vẫn dùng non-root khi phù hợp, capabilities tối thiểu, seccomp/LSM, hạn host namespaces/host mounts, RBAC và network policy theo nền tảng.
- [ ] CI untrusted jobs không có release secrets, production daemon socket hoặc SSH/admin keys; build và release identity tách riêng.
- [ ] Image được pin theo digest, có scan/SBOM/provenance/trust policy phù hợp, registry credentials được giới hạn.
- [ ] Positive tests cho userns, build/pull, volume, resource, network, lifecycle; negative tests cho host file, socket, secret và quyền vượt phạm vi.
- [ ] Các bản ghi kiểm chứng chứa engine/kernel/version, host user, mapping, backend, `expected`/`observed`, owner và evidence; không lưu private keys.
- [ ] Có canary, rollback/restore và quy trình migration dữ liệu UID mapping; không `chown -R` dữ liệu thật khi chưa có kế hoạch.
- [ ] Monitoring giám sát daemon/user service, UID mapping failures, storage pressure, cgroup limits, socket access, image drift và kernel/engine updates.
- [ ] Ngoại lệ rootful/privileged có phạm vi, chủ sở hữu, thời hạn, kiểm soát bù và phương án loại bỏ.
- [ ] Phân phối lại kernel/runtime, filesystem, user policy hoặc release mới phải kích hoạt đánh giá rootless readiness lại.

## Kết luận

**Rootless và Linux user namespace chỉ phát huy tác dụng khi các điều kiện hệ thống được đáp ứng và kiểm chứng thực tế.** Nền tảng gồm kernel/chính sách cho phép user namespaces, dải subordinate UID/GID và mapping helpers, engine/runtime được hỗ trợ, storage driver tương thích, rootless networking, cgroup v2/delegation và user service lifecycle. Một daemon chạy được hoặc container in `uid=0` **chưa đủ** để khẳng định mapping và các kiểm soát tài nguyên đang hoạt động đúng.

Trong `DEVSECOPS_CONTAINER_SECURITY`, lựa chọn phù hợp là **giảm quyền host mà không đánh đổi khả năng giám sát và khôi phục**, phân biệt rootless engine với `userns-remap` và non-root workload, không dùng privileged/rootful socket làm lối tắt, rồi thử cả chức năng và các hành vi phải bị chặn. Rootless không loại bỏ kernel attack surface, secrets, registry/CI risks hoặc API authorization; nó cần được kết hợp với **image trust, seccomp/LSM, RBAC, mạng, lifecycle credential, resource limits và runtime incident response**. Một hệ thống rootless đáng tin là hệ thống có **owner, điều kiện hỗ trợ được ghi rõ, bài test có kết quả, kế hoạch rollback và lịch đánh giá lại theo thay đổi của host/runtime**.
