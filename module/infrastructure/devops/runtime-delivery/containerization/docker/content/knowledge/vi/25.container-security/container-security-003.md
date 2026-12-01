# Phân biệt non-root trong container với Docker rootless

Một Dockerfile kết thúc bằng `USER 10001:10001` và lệnh `docker run --user 10001:10001` có thể khiến ứng dụng chạy như người dùng không đặc quyền **bên trong container**. Nhưng Docker daemon (`dockerd`) trên Linux host vẫn có thể chạy với quyền **root** và cho phép người có quyền truy cập Docker socket tạo container với những mount/đặc quyền nguy hiểm. Ngược lại, **Docker Rootless mode** chạy chính daemon và container runtime dưới một tài khoản host không phải root, sử dụng **Linux user namespaces**. Trong rootless mode, tiến trình bên trong container **vẫn có thể hiện `uid=0(root)`**, dù không có đặc quyền root của host.

Hai câu nói “container chạy non-root” và “Docker chạy rootless” vì vậy **không đồng nghĩa**, không thay thế và không loại trừ nhau. Có thể áp dụng **cả hai** để bảo vệ theo nhiều lớp.

Bài thuộc chương **Bảo mật container** của mô-đun Docker. Bạn sẽ phân tích ranh giới đặc quyền ở từng tầng: **ứng dụng → container user/UID/GID → Linux user namespace → Docker daemon/socket → host kernel/filesystem**. Nội dung có bảng so sánh bốn tổ hợp non-root/rootless, phân biệt thêm `userns-remap`, ví dụ Dockerfile/Compose, các phép kiểm tra an toàn bằng `id`, `docker inspect`, `docker info`, `/proc/self/uid_map` và những lab tự kiểm chứng trên host được phép.

**Mục tiêu đầu ra:** phân biệt được ai thực sự chạy với quyền gì, giải thích vì sao chạy `docker` không cần `sudo` **không chứng minh** Rootless, nhận ra giới hạn của `USER` và Rootless, xử lý lỗi quyền trên bind mount/named volume, chọn chính sách runtime phù hợp và thu bằng chứng thay vì suy luận chỉ từ tên user.

**Phạm vi:** Linux containers trên Docker Engine, đặc biệt host Linux native. Docker Desktop Windows/macOS chạy Docker Engine trong Linux VM/backend: “người dùng trên Windows/macOS không phải Administrator” **không tự chứng minh** daemon Linux rootless; cần phân biệt thêm Enhanced Container Isolation (ECI) và Docker Desktop VM. Các hướng dẫn về kernel, UID map và cgroups có thể thay đổi theo phiên bản, distro, rootless implementation và Docker context.

## 1. Phân biệt ba chữ “root” ở ba tầng

Trong Docker, “root” không chỉ là một nhãn người dùng. Muốn trả lời có quyền cao tới đâu, cần biết **trong namespace nào và đối với tài nguyên nào**:

| Tầng | Câu hỏi đúng | Bằng chứng |
| --- | --- | --- |
| **Tiến trình trong container** | Process web chạy UID/GID nào? | `id`, `/proc/self/status`, Dockerfile `USER`, `docker inspect .Config.User` |
| **Ánh xạ user namespace** | UID 0/10001 bên trong tương ứng UID nào bên ngoài namespace? | `cat /proc/self/uid_map`, `gid_map`, Docker/security configuration |
| **Docker daemon/host** | `dockerd` và các runtime components có chạy dưới quyền host root không? Ai điều khiển socket? | `docker info`, Docker context/socket, host process/systemd nếu có quyền |

```mermaid
flowchart TB
    USER["Developer / CI<br/>docker CLI"] --> SOCKET["Docker API socket/context"]
    SOCKET --> DAEMON["dockerd: rootful hay rootless?"]
    DAEMON --> RUNTIME["containerd / runtime"]
    RUNTIME --> NS["User namespace mapping<br/>container UID → host UID"]
    NS --> PROCESS["Process ứng dụng<br/>USER 0 hoặc 10001"]
    PROCESS --> DATA["Filesystem, network, volumes, kernel"]
    POLICY["Linux capabilities, seccomp, LSM,<br/>mount & cgroup permissions"] -.-> PROCESS
    POLICY -.-> DATA
```

**Một câu hỏi bảo mật có ít nhất hai đáp án:** “UID trong container là gì?” và “UID đó có quyền gì đối với host?”. Chỉ nhìn `whoami`, hoặc chỉ nhìn người gọi CLI có dùng `sudo` hay không, đều chưa đủ.

### Ví dụ của hai trường hợp tưởng giống nhau

**Trường hợp A — non-root container với daemon rootful:**

```text
Host: dockerd thường chạy UID 0 (root)
Container: Python chạy UID 10001
Docker API socket: quyền điều khiển daemon vẫn rất mạnh
```

**Trường hợp B — rootless daemon với process root trong container:**

```text
Host: dockerd thuộc UID 1000 (người dùng thường; ví dụ)
User namespace: container UID 0 ánh xạ tới host UID 1000
Container: lệnh id có thể in uid=0(root)
```

Trong A, việc đặt `USER 10001` **không hạ đặc quyền của daemon**. Trong B, `id -u = 0` trong container **không đồng nghĩa root của host**. Hai kết luận quan trọng này phải được kiểm chứng qua context, daemon và UID mapping thực.

## 2. Non-root trong container là gì?

**Non-root container** trong ngữ cảnh ứng dụng nghĩa là tiến trình phục vụ nghiệp vụ chạy dưới một **UID khác 0 trong user namespace của container**, thường là UID cố định như 10001, có ít quyền filesystem và capabilities hơn root trong cùng namespace.

Thiết lập phổ biến:

```dockerfile
FROM python:3.13-alpine

RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app

WORKDIR /app
COPY server.py /app/server.py

USER 10001:10001
CMD ["python", "-u", "/app/server.py"]
```

Hoặc ghi đè user tại runtime:

```bash
docker run --rm --user 10001:10001 alpine:3.23 id
```

Hoặc Compose:

```yaml
services:
  app:
    image: alpine:3.23
    user: "10001:10001"
    command: ["id"]
```

Đây là **đổi UID/GID của process bên trong container**, **không phải bật Docker Rootless mode**.

### 2.1. `USER`, `--user` và `user:` khác vị trí cấu hình

| Cách cấu hình | Tầng | Hành vi |
| --- | --- | --- |
| `USER app` hoặc `USER 10001:10001` trong Dockerfile | Image metadata | Đặt user mặc định cho lệnh `RUN` ở những bước build tiếp theo và cho process container khi chạy image |
| `docker run --user 10001:10001` | Container runtime | Ghi đè user mặc định của image cho container đó |
| `services.app.user: "10001:10001"` | Compose runtime | Chuyển thành user của service container qua Engine |
| `docker exec --user 0 CONTAINER sh` | Tiến trình debug mới | Có thể chạy **một process exec khác** với UID 0; không chứng minh server gốc đang chạy root |
| `docker run --userns=host` | User namespace (tầng khác) | Thay đổi cách cô lập UID theo cấu hình daemon, **không đồng nghĩa chọn user ứng dụng** |

**Lưu ý:** nếu image đặt `USER app` nhưng người chạy có quyền với Docker daemon, họ vẫn có thể tạo một container khác từ image với `--user 0`, hoặc sửa Compose config. Không dùng Dockerfile `USER` như một ranh giới phân quyền đối với người đã kiểm soát Docker Engine.

### 2.2. Tại sao chạy non-root có ích?

- Một process bị khai thác sẽ không mặc nhiên có quyền UID 0 trong namespace của nó.
- Giảm khả năng ghi vào đường dẫn root-owned của image và các mount không cấp quyền.
- Giảm phạm vi tác động của lỗi “ghi nhầm vào filesystem” hay thao tác với file thuộc user khác.
- Tạo điều kiện cho chính sách least privilege, read-only filesystem, drop capabilities, network/mount restrictions.

Nhưng **non-root không phải sandbox tuyệt đối**. Process vẫn có thể đọc bí mật mà chính user của nó được cấp, kết nối mạng được phép, ghi volume có quyền, khai thác lỗ hổng kernel/runtime hoặc lợi dụng Docker socket nếu được mount/cấp quyền.

### 2.3. Không đồng nhất “không root” với “không thể làm điều nguy hiểm”

Một non-root app vẫn có thể:

- Xóa toàn bộ file trong volume mà UID của nó sở hữu.
- Gửi dữ liệu nhạy cảm ra mạng nếu egress không được hạn chế.
- Kết nối database bằng credential của app và thay đổi bảng/dữ liệu.
- Tạo quá nhiều processes/threads hoặc dùng hết tài nguyên nếu thiếu giới hạn.
- Thực thi code tùy ý bằng quyền ứng dụng nếu tồn tại lỗ hổng.

Do đó, **ít quyền filesystem không thay thế** kiểm soát secrets, network segmentation, read-only mounts, cgroup limits và bản vá ứng dụng.

## 3. Docker Rootless mode là gì?

**Docker Rootless mode** là chế độ chạy **Docker daemon và các container trong một user namespace dưới danh tính host không phải root** nhằm giảm tác động khi có lỗ hổng ở daemon/container runtime.

Trong mô hình Linux rootful thông thường:

```text
Docker CLI -> /var/run/docker.sock -> dockerd (host root)
                                    -> containers/runtime
```

Trong rootless mode phổ biến:

```text
Docker CLI -> /run/user/<UID>/docker.sock
             -> dockerd (host user không phải root)
             -> runtime + containers trong user namespace
```

Docker Rootless dựa vào **Linux user namespace** và thường cần cơ chế phụ như `rootlesskit`, network stack người dùng và ánh xạ subordinate UIDs/GIDs. Người dùng có thể điều khiển Docker daemon của **chính tài khoản đó** mà không cần daemon host root.

### 3.1. Những gì thay đổi ở Rootless

- Daemon không chạy với quyền host root theo cơ chế rootless bình thường.
- Container processes được cô lập theo user namespaces; root trong container không tự có quyền host root.
- Docker socket thường nằm dưới `$XDG_RUNTIME_DIR/docker.sock` (ví dụ `/run/user/1000/docker.sock`).
- Docker data root mặc định thường nằm ở `~/.local/share/docker`; daemon config tại `~/.config/docker`, **khác** client config `~/.docker`.
- Network/port publishing, cgroups, storage drivers và bind mounts có thể có **giới hạn hoặc khác biệt** so với rootful daemon.

**Không nhầm:** Rootless không có nghĩa mọi process container đều chạy UID khác 0. Rootless làm **dịch chuyển ranh giới đặc quyền ra khỏi host root**; vẫn nên chạy ứng dụng bằng user non-root để giảm đặc quyền **bên trong namespace**.

### 3.2. Tiền đề của Rootless trên Linux

Theo tài liệu Docker Engine, việc cài rootless mode thường cần:

- Kernel/distro cho phép tạo user namespaces theo chính sách hiện hành.
- `newuidmap` và `newgidmap`, và dải subordinate UIDs/GIDs phù hợp trong `/etc/subuid`, `/etc/subgid`.
- Runtime/daemon cùng helper và cấu hình network/overlay filesystem phù hợp.
- Với resource constraints qua cgroup, cần **cgroup v2 + systemd/delegation** theo hỗ trợ của môi trường.

**Không tự thay đổi sysctl, user namespace policies, `/etc/subuid`, Docker system daemon hoặc firewall trên máy dùng chung** chỉ để hoàn thành bài. Lab sẽ ưu tiên kiểm tra trạng thái sẵn có; phần cài đặt Rootless được mô tả như một quy trình do quản trị viên phê duyệt.

### 3.3. Rootless vẫn không phải VM

Rootless hạn chế đặc quyền theo user namespaces, nhưng containers vẫn phụ thuộc kernel Linux và các cơ chế cô lập khác. Nó **không thay thế hypervisor/VM**, seccomp, AppArmor/SELinux, cập nhật kernel, kiểm soát supply chain hay chính sách truy cập Docker API.

## 4. So sánh bốn tổ hợp ứng dụng và daemon

Bạn có thể áp dụng non-root trong container **có hoặc không có** Rootless Docker. Ma trận:

| Docker daemon | User của process bên trong container | Trạng thái | Đánh giá |
| --- | --- | --- | --- |
| **Rootful** (dockerd host root) | **root / UID 0** | Cấu hình phổ biến trong nhiều image cũ | Cần hardening mạnh, rủi ro cao hơn nếu container/daemon bị xâm nhập |
| **Rootful** | **non-root / UID 10001** | Chạy app least privilege | **Giảm đặc quyền ứng dụng**, nhưng Docker daemon vẫn host root |
| **Rootless** (dockerd host user) | **root / UID 0** | Root trong container **được map**, không phải host root | Giảm rủi ro đặc quyền daemon/host; app vẫn root trong namespace |
| **Rootless** | **non-root / UID 10001** | Hai lớp hạn chế phối hợp | Lựa chọn tốt khi host/runtime/workload hỗ trợ, vẫn cần hardening khác |

Hãy phân biệt **rootful/rootless của daemon** (quyền quản trị Docker ở host) với **root/non-root của container process** (quyền tiến trình bên trong namespace).

### Một phép kiểm tra không đủ

```bash
# Ví dụ cùng xuất uid=10001 cả trên daemon rootful và rootless:
docker run --rm --user 10001:10001 alpine:3.23 id
```

Lệnh này **không cho biết dockerd có rootless hay không**. Phải đọc Docker context/daemon security options và ánh xạ namespace riêng. Tương tự:

```bash
# Có thể in uid=0 ngay cả khi daemon rootless:
docker run --rm alpine:3.23 id
```

`uid=0(root)` không tự chứng minh tiến trình có **quyền host root**.

## 5. Sự khác biệt giữa Rootless mode và `userns-remap`

Docker Engine có một chế độ khác tên **`userns-remap`**. Nó cũng dùng Linux user namespaces để **map UID root bên trong container sang UID không đặc quyền ở host**, nhưng **Docker daemon vẫn chạy bằng host root**.

| Khía cạnh | Không user namespace remap | `userns-remap` | Rootless Docker |
| --- | --- | --- | --- |
| UID daemon trên Linux host | root (thông thường) | **root** | **User không phải root** |
| Root trong container có UID host nào? | Thường là UID 0 nếu không có mapping | Subordinate UID được cấp cho remap user | UID của tài khoản host chạy rootless daemon |
| Container UID khác 0 | Cùng UID số ở host nếu không remap | Mapping vào subordinate range | Mapping vào subordinate range theo quy tắc rootless |
| Phạm vi bảo vệ tăng lên | Namespaces/capabilities khác | Cô lập UID container khỏi host UID 0 | Cô lập **cả daemon lẫn containers** khỏi host root |
| Docker API socket | Thường do rootful daemon quản lý | Vẫn là rootful daemon API | Socket riêng của user theo rootless config |
| Cấu hình triển khai | Docker rootful mặc định | `userns-remap` trong daemon config | Rootless daemon/user service riêng |
| Rủi ro còn lại | Daemon host-root; app có thể root | **Daemon vẫn host-root** | App/namespace và kernel vẫn cần hardening |

**Không gọi `userns-remap` là Rootless.** Đó là hai mô hình threat boundary khác nhau, dù cùng dựa vào user namespace.

### 5.1. User namespace ánh xạ UID như thế nào?

Ví dụ **minh họa** với host user UID 1000 và subordinate range bắt đầu ở 231072:

| UID trong container | Rootful không userns | `userns-remap` | Docker Rootless |
| --- | --- | --- | --- |
| 0 | Host UID 0 | Host UID 231072 | Host UID **1000** |
| 1 | Host UID 1 | Host UID 231073 | Host UID **231072** |
| 10001 | Host UID 10001 | Host UID 241073 | Host UID **241072** |

Đây là mô hình theo quy tắc ánh xạ hiện hành khi dùng **một contiguous subordinate range phù hợp**; máy thật có thể có ranges khác. Docker Rootless thường map **container UID 0 → host UID của người chạy daemon**, còn các UID 1 trở lên → subordinate range; `userns-remap` map **container UID 0 → subordinate UID đầu dải**. GIDs tương tự qua `/etc/subgid`.

**Hệ quả thực tế:** một host directory thuộc sở hữu user UID 1000 có thể được nhìn thấy là **root (UID 0) bên trong rootless container**. Nếu process trong container lại chạy `USER 10001`, nó không tự nhiên có quyền ghi vào directory đó. Đây là vấn đề *identity mapping + filesystem permissions*, không phải dấu hiệu Rootless bị hỏng.

### 5.2. User namespace có cấp root host không?

Không. UID 0 **trong user namespace** có thể thực hiện những thao tác được kernel cho phép trong namespace đó, nhưng không tự có các capabilities tương ứng trong **initial user namespace của host**. Những hành động như sửa tùy tiện host network, mount device, load kernel modules hoặc thay chính sách global có thể thất bại dù `id` trong container hiển thị root.

**Lưu ý đặc biệt:** user namespace và `--privileged`/`--userns=host` có các hạn chế/tương tác phức tạp tùy Rootless, `userns-remap`, Docker Desktop ECI và runtime. **Không dùng `--privileged` hoặc `--userns=host` để chữa lỗi permission một cách máy móc**.

## 6. Kiểm chứng đúng daemon: Docker context, socket và Security Options

Trước khi đánh giá một container, xác định CLI đang kết nối **Docker Engine nào**. Cùng một laptop có thể có rootful Linux daemon, một rootless daemon của user, Docker Desktop backend hoặc remote server.

### 6.1. Các lệnh read-only nên thực hiện đầu tiên

```bash
docker context ls
docker context show
docker version
docker info
docker info --format '{{json .SecurityOptions}}'
docker info --format 'cgroup_version={{.CgroupVersion}} cgroup_driver={{.CgroupDriver}}'
```

Trong kết quả `docker info`, **Security Options có mục `rootless`** là bằng chứng quan trọng khi bạn đang kết nối một Docker rootless daemon hỗ trợ reporting như tài liệu. Không có mục đó không tự chứng minh mọi container chạy host-root, vì còn mô hình `userns-remap` và Docker Desktop isolation; hãy đối chiếu thêm daemon config/namespace.

**`docker context show` = `rootless` chỉ là một gợi ý, không phải chứng cứ duy nhất.** Context có thể được người dùng tự đặt tên tùy ý, ví dụ `lab`, `prod` hay `rootless-test`. Xác định endpoint và server thực:

```bash
docker context inspect "$(docker context show)"
```

Context metadata có thể chứa endpoint/socket/hostname; **không chia sẻ URI, certificate paths hoặc thông tin máy chủ nhạy cảm** lên issue công khai mà không kiểm tra trước.

### 6.2. Rootless socket và data-root

Một cấu hình rootless Linux phổ biến:

```text
Daemon user:       host UID 1000 (ví dụ)
Docker socket:     /run/user/1000/docker.sock
Docker data-root:  /home/<user>/.local/share/docker
Daemon config:     /home/<user>/.config/docker/daemon.json
Client config:     /home/<user>/.docker/config.json
```

Các đường dẫn là **defaults thường gặp**, không cố định cho mọi distro/systemd/user. So sánh với rootful daemon, thường có socket `/var/run/docker.sock` và data-root `/var/lib/docker` trên Linux. Không dùng đường dẫn để tự suy đoán chế độ nếu admin đã customize.

### 6.3. Tại sao `docker ps` chạy được không cần `sudo` chưa đủ?

Với rootful Docker, người dùng thuộc **group `docker`** có thể truy cập socket của daemon chạy với quyền root. Docker cảnh báo quyền nhóm `docker` **tương đương mức đặc quyền root trên host** vì daemon có thể được yêu cầu tạo container và mount tài nguyên host nhạy cảm. Người dùng không cần gõ `sudo docker` **không có nghĩa daemon đã trở thành rootless**.

```bash
# Trên Linux host, chỉ đọc; không sửa group hoặc socket permission:
id
ls -l /var/run/docker.sock

# Tiếp tục xem Docker Engine nào được kết nối:
docker context show
docker info --format '{{json .SecurityOptions}}'
```

Trên Docker Desktop và môi trường không dùng Unix socket đó, file `/var/run/docker.sock` trên shell host có thể không tồn tại hoặc không phản ánh backend Engine; hãy dựa vào context/daemon đang được sử dụng.

### 6.4. Vì sao không được mở Docker socket cho mọi người?

**Không dùng `chmod 666 /var/run/docker.sock`, không bind Docker socket vào service Internet-facing, không expose Docker API TCP không TLS** để sửa lỗi `permission denied`. Những cách này có thể cho phép người khác điều khiển daemon và tạo container có mount nhạy cảm.

Với rootless daemon, socket thường chỉ có quyền của user chủ sở hữu. Điều khiển rootless daemon **vẫn là quyền mạnh đối với dữ liệu mà user đó được phép truy cập**, dù nó không mặc nhiên là host root. Phân tách người dùng và hạn chế truy cập socket vẫn rất cần thiết.

## 7. Lab 1 — Chứng minh `USER` non-root không đổi daemon

**Mục tiêu:** cùng một Docker context/daemon, chạy hai container từ cùng image nhưng dùng UID ứng dụng khác nhau. Thay đổi `--user` chỉ tác động **tiến trình container**, còn `docker info` ở bên ngoài không đổi.

**Điều kiện:** quyền tải `alpine:3.23`, Docker Engine/Compose hoạt động, container thử nghiệm chỉ chạy một lệnh rồi thoát. Các lệnh **không thay cấu hình host** và không cần `--privileged`.

### Bước 1. Ghi nhận daemon hiện tại

```bash
docker context show
docker info --format '{{json .SecurityOptions}}'
```

Lưu giá trị để đối chiếu trước/sau. Nếu đang ở remote daemon hoặc host dùng chung, xác nhận bạn được phép tạo container thử nghiệm.

### Bước 2. Chạy image với user mặc định

```bash
docker run --rm alpine:3.23 id
docker run --rm alpine:3.23 sh -c 'id -u; id -g; cat /proc/self/uid_map'
```

Image Alpine thông thường dùng root mặc định, nên có thể hiện `uid=0(root)`. Nhưng kết quả `/proc/self/uid_map` phụ thuộc rootful/rootless/userns-remap/ECI đang áp dụng; **không tự suy ra host root chỉ từ `uid=0`**.

### Bước 3. Ghi đè bằng non-root UID/GID

```bash
docker run --rm --user 10001:10001 alpine:3.23 id
docker run --rm --user 10001:10001 alpine:3.23 \
  sh -c 'id -u; id -g; cat /proc/self/uid_map'
```

Đầu ra `id` phải cho biết UID/GID 10001, dù Alpine có thể không có tên tương ứng trong `/etc/passwd`. Khi sử dụng **UID số chưa có username**, một số ứng dụng cố tìm home directory/username qua `getpwuid` sẽ không chạy đúng; do đó image production nên tạo user/group rõ ràng.

### Bước 4. Xem lại daemon

```bash
docker info --format '{{json .SecurityOptions}}'
```

Giá trị daemon security options về cơ bản **không bị thay đổi bởi `docker run --user`**. Dù thử cả UID 0 và 10001, bạn vẫn đang dùng **cùng daemon**.

### Rút ra từ Lab 1

- `--user 10001` chứng minh process trong container dùng UID 10001, **không chứng minh daemon rootless**.
- `--user` không cấu hình lại subordinate UIDs/GIDs, Docker socket hay data-root.
- UID trong container và UID host là hai giá trị cần xét qua namespace.
- `docker run --rm` xóa container thử nghiệm sau khi command kết thúc, không xóa image.

## 8. Lab 2 — Dựng ứng dụng non-root thực sự, không chỉ in `id`

Lab này mô phỏng một web app với **UID/GID cố định 10001**, cổng cao `8080`, root filesystem read-only và một named volume được cấp quyền ghi cho app. Nó chạy được trên **rootful hoặc rootless daemon phù hợp**, bởi user trong image là độc lập với chế độ daemon.

Thư mục:

```text
sec003-nonroot-lab/
├── compose.yaml
└── app/
    ├── Dockerfile
    └── server.py
```

### 8.1. File `app/server.py`

```python
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def read_map(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().strip()
    except OSError as exc:
        return f"unavailable: {exc.__class__.__name__}"


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            data = {"status": "ok"}
            status = 200
        elif self.path == "/identity":
            data = {
                "uid": os.getuid(),
                "gid": os.getgid(),
                "pid": os.getpid(),
                "uid_map": read_map("/proc/self/uid_map"),
                "gid_map": read_map("/proc/self/gid_map"),
                "data_writable": os.access("/data", os.W_OK),
            }
            status = 200
        else:
            data = {"error": "not found"}
            status = 404

        body = (json.dumps(data, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        print(json.dumps({
            "path": self.path, "status": status, "pid": os.getpid()
        }), flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print(json.dumps({
        "event": "started",
        "uid": os.getuid(),
        "gid": os.getgid(),
        "pid": os.getpid(),
        "port": 8080,
    }), flush=True)
    server.serve_forever()
```

`/identity` cố tình trả UID maps **để học**. Trong môi trường thật, **không nên công khai route debug** tiết lộ thông tin namespace, runtime, tên file hoặc internal metadata cho Internet. Lab chỉ publish trên host loopback và không có token/secret.

### 8.2. File `app/Dockerfile`

```dockerfile
FROM python:3.13-alpine

# Tạo user/group cố định. Lệnh này chạy khi build image, không chứng minh
# daemon khi chạy image là rootless.
RUN addgroup -S -g 10001 app \
    && adduser -S -D -H -u 10001 -G app app \
    && mkdir -p /app /data \
    && chown 10001:10001 /data

WORKDIR /app
COPY server.py /app/server.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

USER 10001:10001
EXPOSE 8080
CMD ["python", "-u", "/app/server.py"]
```

**Giải thích các bước:**

- `RUN addgroup/adduser` trong **build stage** chuẩn bị danh tính non-root. Nó không làm rootless daemon xuất hiện.
- `COPY` tạo file source trong image, thường root-owned nếu không chỉ định `--chown`; user 10001 vẫn **đọc** được file có quyền đọc phù hợp.
- `/app` thường root-owned và không có quyền ghi cho user 10001, còn `/data` được `chown` cho app.
- `USER 10001:10001` chọn user mặc định của process **tại runtime**.
- `EXPOSE 8080` chỉ là metadata; cổng được publish từ Compose bên dưới.

### 8.3. File `compose.yaml`

```yaml
name: sec003-nonroot-lab

services:
  app:
    build:
      context: ./app
    image: sec003-nonroot-app:lab

    # Cấu hình runtime tương ứng với USER trong Dockerfile.
    user: "10001:10001"
    read_only: true
    cap_drop:
      - ALL
    security_opt:
      - no-new-privileges:true

    ports:
      - "127.0.0.1:18083:8080"
    volumes:
      - type: volume
        source: app-data
        target: /data
    tmpfs:
      - /tmp

    environment:
      PYTHONDONTWRITEBYTECODE: "1"
    pids_limit: 64
    mem_limit: 128m

volumes:
  app-data:
```

**Các lớp bảo vệ được ghép:**

| Lớp | Cấu hình | Tác dụng |
| --- | --- | --- |
| App user | `USER` + `user: "10001:10001"` | Process không chạy UID 0 |
| Root filesystem | `read_only: true` | Không ghi writable layer của root filesystem |
| Writable data path | Named volume `/data` | Chỉ rõ nơi app được phép ghi theo ownership |
| Temporary path | `tmpfs: /tmp` | Cho file tạm, không giữ lâu dài |
| Linux capabilities | `cap_drop: [ALL]` | Loại bỏ capabilities mặc định không cần cho HTTP server cổng cao |
| Privilege escalation | `no-new-privileges:true` | Chặn tăng đặc quyền qua `execve` theo cơ chế kernel |
| Network publish | `127.0.0.1:18083:8080` | Chỉ publish host loopback trong lab |
| Resource bounds | `pids_limit` và `mem_limit` | Bảo vệ tài nguyên khi host/controller hỗ trợ |

**Không phải cấu hình nào cũng chạy giống nhau trên mọi host/rootless backend.** Nếu resource flags/capability/mount fail, điều tra feature support trước khi kết luận Docker non-root không hoạt động; không tự thêm `privileged: true` để ép lab chạy.

### 8.4. Chạy ứng dụng

```bash
docker context show
docker compose version
docker compose config -q
docker compose up -d --build
docker compose ps
docker compose logs --tail 25 app
```

Với terminal hỗ trợ `curl`:

```bash
curl -i http://127.0.0.1:18083/healthz
curl -i http://127.0.0.1:18083/identity
```

Kết quả minh họa về mặt **process UID**:

```json
{
  "uid": 10001,
  "gid": 10001,
  "pid": 1,
  "uid_map": "0          0 4294967295",
  "gid_map": "0          0 4294967295",
  "data_writable": true
}
```

**Chú ý:** JSON này chỉ minh họa **daemon Linux rootful không bật userns mapping**. Với Rootless, `userns-remap` hoặc Docker Desktop ECI, `uid_map` và `gid_map` **khác hoàn toàn**. PID có thể khác nếu thêm init/entrypoint. Đừng kỳ vọng mọi máy có cùng một chuỗi.

### 8.5. Xác nhận image user và container user

```bash
docker image inspect sec003-nonroot-app:lab \
  --format 'image_user={{.Config.User}}'

APP_ID="$(docker compose ps -q app)"
docker inspect --format \
  'container_user={{.Config.User}} read_only={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}}' \
  "$APP_ID"

docker compose exec app id
docker compose exec app sh -c \
  'cat /proc/self/uid_map; cat /proc/self/gid_map; grep "^Uid:" /proc/1/status'
```

Kiểm tra này phân biệt **cấu hình mong muốn của image**, **cấu hình Engine áp dụng**, và **process đang chạy thật**. Lệnh `docker compose exec app id` tạo một process debug mới nhưng thường dùng user mặc định của container; muốn kiểm tra PID 1, xem `/proc/1/status` và application log.

### 8.6. Thử quyền ghi mà không đụng dữ liệu host

```bash
# Kỳ vọng thành công: đường dẫn /data được cấp quyền ghi cho app.
docker compose exec app sh -c \
  'printf "ok\n" > /data/permission-lab.txt; cat /data/permission-lab.txt'

# Kỳ vọng THẤT BẠI: root filesystem read-only và /app không được cấp quyền ghi.
docker compose exec app sh -c \
  'printf "should-not-work\n" > /app/deny-me.txt'
```

Nếu lệnh thứ hai trả `Read-only file system` hoặc `Permission denied`, đó là hành vi mong muốn của lab, **không phải lỗi cần sửa bằng root user**. Với `read_only: true`, kể cả app vô tình có quyền sở hữu file trong image cũng chưa được phép ghi root filesystem, trừ các mount writable cụ thể.

### 8.7. Dọn project lab

```bash
docker compose ps
docker compose down
```

Lệnh này giữ named volume `app-data`. Nếu muốn xóa **toàn bộ dữ liệu lab** sau khi xác minh không còn cần:

```bash
# XÓA dữ liệu trong named volume của project lab:
# docker compose down --volumes
```

Không dùng `down -v` để “reset” project có dữ liệu thật. **Lab này không yêu cầu bạn thay daemon sang rootless; toàn bộ non-root hardening có thể kiểm tra trên daemon hiện có.**

## 9. Lab 3 — So sánh với một Rootless Docker daemon đã có

Lab này **chỉ thực hiện nếu rootless Docker Engine đã được cấu hình hợp lệ và bạn được phép dùng nó**. Không tự vô hiệu hóa daemon system-wide, thay `/etc/subuid`, `/etc/subgid`, sysctl hay Docker Desktop settings chỉ để so sánh.

### 9.1. Kiểm kê context và daemon hiện tại

```bash
docker context ls
docker context show
docker info --format '{{json .SecurityOptions}}'
```

Một máy Linux có thể có context `default` và `rootless`, nhưng **tên `rootless` không bắt buộc**. Context là nhãn do người dùng đặt; dùng `docker context inspect` và `docker info` để xác định daemon thực.

### 9.2. Chỉ rõ một rootless context đã tồn tại

Các lệnh sau giả định context `rootless` đã có và trỏ đến **rootless daemon thật**:

```bash
docker --context rootless info \
  --format '{{json .SecurityOptions}}'

docker --context rootless info \
  --format 'cgroup={{.CgroupVersion}} driver={{.CgroupDriver}}'

docker --context rootless run --rm alpine:3.23 \
  sh -c 'id; cat /proc/self/uid_map; cat /proc/self/gid_map'

docker --context rootless run --rm \
  --user 10001:10001 alpine:3.23 \
  sh -c 'id; cat /proc/self/uid_map'
```

**Chỉ sau khi `docker info` xác nhận rootless trong Security Options** và endpoint phù hợp mới kết luận daemon đang rootless. Lệnh đầu có thể in `uid=0` trong container nhưng `uid_map` cho thấy ánh xạ khác host root.

### 9.3. Nếu có rootful context thử nghiệm

Trên daemon rootful **được phép dùng để học**, có thể thực hiện phép đối chiếu tương tự, nhưng không tự thử trên production/remote server:

```bash
# ROOTFUL_CONTEXT là placeholder cho context thử nghiệm đã xác minh.
docker --context ROOTFUL_CONTEXT info \
  --format '{{json .SecurityOptions}}'
docker --context ROOTFUL_CONTEXT run --rm alpine:3.23 \
  sh -c 'id; cat /proc/self/uid_map'
```

Ghi nhận **context, daemon security options, UID trong container, UID/GID maps và Engine version**. Hai container cùng hiển thị `uid=0` không có nghĩa host privileges giống nhau.

**Kết luận:** `id` trả lời process UID bên trong; `uid_map` trả lời ánh xạ namespace; `docker info` và daemon endpoint trả lời chế độ Engine. `--user 10001` **không cài Rootless**.

## 10. Lab 4 — Ownership khi bind mount trên Rootful và Rootless

Khi mount một thư mục host vào container, **UID số trong container không nhất thiết là UID số đó ở host**.

### 10.1. Trường hợp rootful không dùng user namespace

```text
Host directory owner: UID 1000, mode 0700
Container process:    UID 10001
Bind mount target:    /workspace/data
```

Container UID 10001 thường không có quyền ghi vào thư mục host chỉ cho UID 1000 quyền ghi. Tăng process lên UID 0 trong rootful container có thể làm truy cập host files trở nên nguy hiểm; **đừng dùng `--user 0` như cách sửa chung**.

### 10.2. Trường hợp rootless

```text
Host owner:                UID 1000 (user rootless daemon)
Container root UID 0:      mapped -> host UID 1000
Container app UID 10001:   mapped -> subordinate host UID
```

Host directory owner UID 1000 có thể hiển thị là root trong rootless container. Process `USER 10001` lại không tự có quyền ghi vì UID mapped khác. Cần giải quyết theo **uid_map/gid_map, POSIX mode, ACL và volume driver**, không chỉ nhìn `ls -l` hoặc username.

### 10.3. Kiểm tra an toàn với bind mount read-only

Nếu bạn đang trên Linux local, làm việc trong thư mục cá nhân được phép mount:

```bash
mkdir -p sec003-bind-test
printf 'sample\n' > sec003-bind-test/host-note.txt

docker run --rm --user 10001:10001 \
  --mount "type=bind,source=$(pwd)/sec003-bind-test,target=/input,readonly" \
  alpine:3.23 sh -c \
  'id; ls -ld /input; cat /input/host-note.txt'
```

Nếu phép đọc bị `Permission denied`, đó có thể do directory mode/traverse permissions hoặc mapped UID không có quyền. **Không chmod 777** hoặc chown đệ quy thư mục home để ép lab chạy. Khi chỉ cần đọc config, dùng mount `readonly` và thiết kế quyền host tương ứng.

### 10.4. Quy tắc xử lý quyền khi chọn loại mount

| Nhu cầu | Phương án | Cần tránh |
| --- | --- | --- |
| App ghi state lâu dài | Named volume, owner/group của path phù hợp | Ghi vào writable layer ngẫu nhiên |
| Bind host directory có owner cụ thể | UID/GID mapping, group/ACL, quyền host có phạm vi | `chmod -R 777` và chạy root |
| Image có UID 10001 nhưng volume root-owned | Cấu hình ownership image path/volume và migration hợp lệ | Cấp `--privileged` |
| Rootless app 10001 không ghi bind của host user | Đọc mapping rồi xử lý ownership tại host một cách có kiểm soát | Giả định UID container 10001 = host 10001 |
| Đưa source build vào image | `COPY --chown=10001:10001` nếu cần | Mount host nhạy cảm vào runtime |
| Chỉ cần đọc secrets/config | Read-only mounts hoặc secret facilities thích hợp | Gắn cả thư mục home writable |

**Named volume cũng có ownership.** Rootless không tự làm mọi path writable cho mọi UID. Volume mới có thể nhận quyền từ path trong image khi populate, còn volume cũ có metadata sở hữu khác không tự đổi chỉ vì rebuild Dockerfile. Lab 2 chuẩn bị `/data` thuộc user 10001 để giải thích một đường ghi cụ thể.

## 11. Rootless: networking, port publishing và filesystem khác rootful

Rootless Docker thường dùng RootlessKit và network stack không yêu cầu host root, chẳng hạn `slirp4netns` hoặc `pasta` tùy phiên bản và cấu hình. Điều này tạo ra các khác biệt quan sát được.

### 11.1. Host ports dưới 1024

Trên nhiều Linux host, để bind **host port dưới 1024** cần quyền/cấu hình tương ứng (`CAP_NET_BIND_SERVICE`, `net.ipv4.ip_unprivileged_port_start`). Rootless daemon **không mặc nhiên có quyền bind host port 80/443** chỉ vì process container có UID 0.

Đối với lab, dùng **host port cao**:

```bash
# Dùng ứng dụng thật ở Lab 2, Python listen container port 8080.
docker compose port app 8080
curl -i http://127.0.0.1:18083/healthz
```

**Đừng thay sysctl host hoặc gán file capability cho rootlesskit trên máy dùng chung** để chữa lỗi bind 80/443. Nếu production cần public 80/443, đánh giá reverse proxy/ingress, firewall, quyền và mô hình TLS phù hợp.

### 11.2. IP container có thể không route trực tiếp từ host

RootlessKit sử dụng network namespace khác: địa chỉ IP container hiển thị bởi `docker inspect` có thể **không truy cập trực tiếp được từ Linux host**. Truy cập qua published port là đường thử phù hợp. Docker Desktop cũng có lớp VM/forwarding riêng nên không nên ping IP container từ laptop rồi kết luận service không hoạt động.

### 11.3. `--network host` phụ thuộc phiên bản

Hành vi host networking trong Rootless đã thay đổi theo phiên bản Docker Engine. Một số bản cũ chỉ chia sẻ namespace của RootlessKit chứ không phải host thật; các bản mới hơn có hỗ trợ thay đổi. **Không khẳng định tất cả rootless Engines có cùng semantics**. Thử đúng bản của bạn, và không dùng `--network host` như lối tắt để sửa port mapping.

### 11.4. Storage driver và data-root

Rootless có hỗ trợ storage drivers tùy kernel/distro và rootless setup (`overlay2`, `fuse-overlayfs` hoặc phương án khác). Docker data-root thường nằm trong home của user, không phải `/var/lib/docker` của daemon rootful. **Chuyển Docker context có thể khiến images/volumes/container nhìn như “biến mất”** dù chúng vẫn nằm ở daemon trước.

Không tự di chuyển/xóa storage directory hoặc dùng `docker system prune` trên daemon không đúng context. Rootless giảm đặc quyền host, **không thay thế backup và kiểm soát dung lượng**.

## 12. Rootless và resource constraints: kiểm tra cgroup thực tế

Docker Docs lưu ý rootless resource limits thường cần **cgroup v2 và systemd delegation**. Dù Compose khai báo `mem_limit`/`cpus`, một host rootless thiếu controller có thể không enforce như mong muốn.

### 12.1. Kiểm tra read-only

```bash
docker info --format \
  'cgroup_version={{.CgroupVersion}} cgroup_driver={{.CgroupDriver}}'
docker info --format '{{json .SecurityOptions}}'
```

Với rootless daemon, nếu `CgroupDriver=none`, các tùy chọn cgroup-related có thể **không được áp**. Với `systemd`, còn phải kiểm tra controller CPU/memory/PIDs thực được delegate cho user service. Không tự chỉnh `systemd` delegate config trên host dùng chung.

### 12.2. Xem ba lớp: cấu hình, cgroup, số đo

Nếu đang chạy Lab 2:

```bash
APP_ID="$(docker compose ps -q app)"
docker inspect --format \
  'memory={{.HostConfig.Memory}} nano_cpus={{.HostConfig.NanoCpus}} pids={{.HostConfig.PidsLimit}}' \
  "$APP_ID"

docker stats --no-stream "$APP_ID"

docker compose exec app sh -c '
  for f in memory.max cpu.max pids.max; do
    if test -r "/sys/fs/cgroup/$f"; then
      printf "%s: " "$f"
      cat "/sys/fs/cgroup/$f"
    fi
  done
'
```

Cgroup v2 thường dùng `memory.max`, `cpu.max` và `pids.max`. Nếu file không tồn tại hoặc field là `max`, cần xét parent limits, cgroup version và delegation chứ không kết luận từ YAML hoặc `docker stats` một mình.

### 12.3. Non-root/Rootless không giải quyết mọi DoS

Process vẫn có thể làm đầy log/volume, sử dụng hết tài nguyên được cấp, phát nhiều network requests hoặc làm cạn file descriptors. Kết hợp **memory/PIDs/CPU limits**, quotas, log rotation, application rate limits và monitoring. Rootless là một **lớp giảm rủi ro đặc quyền**, không phải giải pháp availability hoàn chỉnh.

## 13. Docker socket: điểm mù lớn khi chỉ kiểm tra `USER`

Giả sử một ứng dụng có:

```yaml
services:
  app:
    image: example/app:1.0
    user: "10001:10001"
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

**Đây là ví dụ KHÔNG NÊN áp dụng**, minh họa cấu hình nguy hiểm. Container process là non-root, nhưng nếu process đó **truy cập được Docker API socket** (do quyền file/group/ACL hoặc proxy) thì nó có thể yêu cầu daemon tạo/mount/xóa resources **trong phạm vi quyền của daemon**.

Với **rootful daemon**, Docker API có khả năng cao đối với host: có thể tạo một container mới với mount host nhạy cảm hoặc cấu hình quyền khác. Việc app hiện tại dùng UID 10001 **không giới hạn những yêu cầu Docker API mà daemon sẽ thực hiện thay app** nếu app có quyền gọi API.

Với **rootless daemon**, quyền qua socket không tự trở thành host root, nhưng người điều khiển daemon có thể thao tác containers, images, volumes và các host paths **mà user chạy daemon được phép truy cập**. Nó vẫn đủ để làm mất dữ liệu, đọc secrets của user đó hoặc phá hủy services.

### 13.1. Quyền của docker group không phải Rootless

```text
Người gọi docker CLI không dùng sudo
            |
            v
   Docker socket thuộc group docker
            |
            v
   dockerd trên Linux host vẫn là root
```

Đây là trường hợp điển hình. **Không thêm user vào `docker` group chỉ vì muốn Rootless**; đó có thể là cấp quyền quản trị Docker rootful ở mức host.

### 13.2. Không kiểm tra bằng cách cố khai thác Docker socket

Để xác minh tính an toàn, ưu tiên **đọc cấu hình/metadata**:

```bash
docker compose config
docker inspect --format '{{json .Mounts}}' CONTAINER_ID
docker context show
docker info --format '{{json .SecurityOptions}}'
```

Không chạy các ví dụ leo thang đặc quyền, host-root mount hoặc thử “phá sandbox” trên máy người khác. Trong production, chỉ xem `docker compose config` và `docker inspect` khi có quyền, vì output có thể chứa **secret, đường dẫn nội bộ và cấu hình nhạy cảm**.

### 13.3. Giải pháp phù hợp khi app cần quản lý containers

- Tách chức năng provisioning vào một **service/bộ điều khiển đáng tin cậy** có API được xác thực, chỉ cấp quyền cần thiết.
- Nếu bắt buộc dùng Engine API, kiểm soát identity, TLS/socket access, authorization, audit và scope theo hạ tầng.
- Không gắn trực tiếp socket host vào web app hoặc CI job không đáng tin.
- Không cấp group/ACL rộng cho `docker.sock`, không dùng `chmod 666`.
- Với Docker Desktop ECI hoặc managed environments, tuân theo chính sách ngoại lệ socket nếu được quản trị viên phê duyệt; đừng vô hiệu hóa cơ chế cô lập chỉ vì app yêu cầu truy cập socket.

## 14. Rootless và non-root chưa đủ: capabilities, seccomp, LSM, mounts

**Least privilege** cần được xét theo nhiều quyền khác nhau, không chỉ UID:

| Lớp bảo vệ | Kiểm soát | Câu hỏi thực tế |
| --- | --- | --- |
| `USER` / `user:` | UID/GID của process | App có cần UID 0 không? |
| Rootless Docker | Đặc quyền daemon + user namespaces | Daemon có thật sự chạy không cần host root? |
| `userns-remap` | UID mapping cho containers | UID 0 trong container có bị ánh xạ khỏi host root chưa? |
| Linux capabilities | `cap_drop`, `cap_add` | App có cần capability nào ngoài mặc định? |
| Seccomp | System call filtering | Những syscall nguy hiểm có bị giới hạn? |
| AppArmor/SELinux | Mandatory access control theo host | Quy tắc host có giới hạn file/process/network phù hợp? |
| `no-new-privileges` | Chặn tăng quyền qua exec | Có thể ngăn setuid/file capability elevation không? |
| Read-only rootfs | `read_only: true` | App có thật cần ghi vào image filesystem? |
| Read-only mounts | Mount `read_only: true` | Secret/config có được giảm quyền ghi? |
| Networks | Segmentation/egress policy | App có kết nối được những nơi không cần thiết? |
| Resource limits | CPU/RAM/PIDs/IO/ulimits | App có thể gây quá tải host/daemon không? |
| Image supply chain | Scan, digest, provenance, signing | Có biết mình đang chạy artifact nào không? |

### 14.1. `--privileged` có làm Rootless vô nghĩa?

Một privileged container trên **rootful Docker** có rủi ro cao do có thể nhận nhiều capabilities, devices và nới các lớp cách ly. Trong **rootless daemon**, `--privileged` vẫn không tự cấp những đặc quyền thuộc **initial user namespace** của host mà user chạy daemon không có. Nhưng nó vẫn có thể nới quyền **trong phạm vi rootless environment** và làm tăng rủi ro.

**Không vì daemon Rootless mà cho phép `--privileged` mặc định.** Giảm quyền cả ở daemon và từng service.

### 14.2. `--cap-drop ALL` không phải lúc nào cũng đủ

Drop capabilities không tự động:

- Xóa mọi quyền truy cập filesystem cấp qua user/group/mount.
- Chặn application logic truy cập database bằng credential đúng của nó.
- Vô hiệu hóa network egress.
- Chặn mọi syscall hoặc mọi loại DoS.

Trong Lab 2, HTTP server ở cổng `8080` không cần Linux capability đặc biệt trong điều kiện thông thường, nên `cap_drop: [ALL]` là một lựa chọn dạy học hợp lý. Với workload khác, phải kiểm chứng capability cần thiết theo threat model, không copy một cấu hình rồi bỏ qua test.

### 14.3. `no-new-privileges` và setuid

`no-new-privileges` là cơ chế kernel ngăn tiến trình có thêm đặc quyền qua những lần `execve` về sau; nó không có nghĩa process hiện tại được xóa hết quyền đã có, và cũng không làm Docker daemon rootless. Nó bổ trợ `USER`, capabilities và các security policies khác.

### 14.4. Read-only filesystem không phải read-only dữ liệu

`read_only: true` chủ yếu áp dụng root filesystem; mounted named volumes/bind mounts có chính sách riêng. App vẫn có thể ghi hoặc xóa dữ liệu ở `/data` nếu mount đó writable. Vì vậy cần đánh giá **từng mount**, không kết luận “container read-only” từ một flag.

## 15. Trên Docker Desktop, root của Linux VM và host OS khác nhau

Docker Desktop chạy Linux containers trong một Linux backend/VM (tùy OS/engine mode). Điều này tạo **thêm ranh giới** so với Linux native host:

- Process UID 0 trong container không có nghĩa là Windows Administrator hoặc macOS root.
- Docker Engine có thể chạy với đặc quyền trong Linux VM, nhưng user Windows/macOS tương tác qua Desktop integration và file sharing.
- Một mount thư mục host được chia sẻ có thể cho phép container thay đổi dữ liệu của user trên host theo chính sách file sharing, ngay cả khi user trong container không phải root.
- `docker info`/`uid_map` phải được hiểu theo **Linux backend**, không suy từ Windows Task Manager hoặc macOS Activity Monitor.

### Enhanced Container Isolation (ECI) khác Rootless Docker Engine

Docker Desktop có tùy chọn **Enhanced Container Isolation** trong một số gói/phiên bản, sử dụng user namespaces và các giới hạn để tăng cô lập containers trong Desktop VM. Nó **không đồng nghĩa** người dùng đã cài **Rootless Docker Engine native trên Linux**. Tài liệu Docker Desktop mô tả cách kiểm tra UID mapping và runtime khi ECI được bật, nhưng điều kiện hỗ trợ, policy và phạm vi bảo vệ phụ thuộc phiên bản/gói.

Nếu làm việc trên Docker Desktop, hãy ghi rõ:

1. Docker Desktop version, backend (ví dụ WSL 2 hoặc Linux VM khác).
2. Docker context được chọn và daemon `SecurityOptions`.
3. ECI có được cấu hình không (nếu tính năng khả dụng).
4. User namespace mapping của container cụ thể.
5. Những host directories nào được chia sẻ và với quyền gì.

**Không mặc định “Desktop có VM nên gắn Docker socket thoải mái”, hoặc “ECI bật rồi nên không cần USER non-root”.** Mỗi lớp giải quyết một nhóm rủi ro khác nhau.

## 16. Chọn giải pháp theo threat model, không theo tên tính năng

### Trường hợp A — Web API nội bộ, Docker Engine rootful

Mục tiêu: giảm tác động khi attacker khai thác lỗi RCE trong web app.

**Nên làm:**

- Dockerfile `USER 10001:10001`, runtime user xác thực qua `inspect`/`id`.
- Image tối giản, root filesystem read-only, data path hữu hạn, secrets chỉ đủ dùng.
- `cap_drop`/`no-new-privileges`, security profiles, CPU/memory/PIDs limits.
- Không gắn Docker socket, không gắn host root directory, không chạy `--privileged`.
- Chỉ publish cổng cần thiết, giới hạn network và theo dõi logs/events.

**Điều chưa đạt:** daemon rootful vẫn có quyền host root. Nếu service/CI có thể gọi Docker API hoặc có lỗ hổng daemon/runtime/kernel, `USER 10001` không tự giải quyết rủi ro đó.

### Trường hợp B — Developer Linux không muốn host-root daemon

Mục tiêu: giảm quyền cần thiết cho daemon chạy workloads cá nhân, đặc biệt với images không hoàn toàn tin cậy.

**Nên cân nhắc Rootless Engine**, nếu distro hỗ trợ user namespaces, subordinate IDs, cgroups, storage/network phù hợp. Nhưng vẫn cấu hình ứng dụng non-root bên trong, không expose socket cho người khác, giới hạn cổng và bảo vệ thư mục user.

**Đánh đổi:** rootless networking có khác biệt, host ports thấp có thể hạn chế, resource flags cần delegation, storage driver/volumes có khác biệt, một số feature không tương thích.

### Trường hợp C — Docker Engine rootful nhưng có `userns-remap`

Mục tiêu: giảm hậu quả khi process UID 0 bên trong container truy cập tài nguyên host. `userns-remap` giúp chuyển container UID vào subordinate IDs.

**Cần nhớ:** daemon **vẫn rootful** và Docker API socket vẫn có quyền cao. Với bind mounts/volume drivers, UID mapping làm ownership phức tạp; cần thiết kế quyền trước khi triển khai.

### Trường hợp D — CI runner dùng Docker để build/test

Không để pipeline không đáng tin điều khiển Docker socket có đặc quyền rộng. Có thể chọn runner/cấu trúc isolation phù hợp, rootless builder/daemon khi supported, ephemeral VM, build service riêng, chính sách image registry/secret. **Rootless không tự tách biệt các CI jobs có chung user hoặc chung rootless Docker socket**; ai điều khiển cùng daemon vẫn có thể tác động tài nguyên của những jobs đó.

### Trường hợp E — Kubernetes Pods

Kubernetes có `runAsNonRoot`, `runAsUser`, `runAsGroup`, `allowPrivilegeEscalation` và Pod security context. Đây là **cấu hình danh tính/quyền của process trong container**, không có nghĩa Docker Engine của node chạy Rootless. Kubernetes có thể dùng containerd hoặc runtime khác, và cluster security model riêng; đừng gộp các khái niệm “pod chạy non-root” và “daemon rootless”.

### Ma trận quyết định ngắn

| Yêu cầu chính | Cơ chế ưu tiên | Bổ sung |
| --- | --- | --- |
| Không cho app đọc/ghi file root-owned | Non-root process + filesystem permissions | Read-only mount/rootfs, ACL |
| Giảm đặc quyền daemon trước lỗ hổng runtime | Docker Rootless khi khả thi | User namespaces, host policies, monitoring |
| Map container root khỏi UID 0 host nhưng vẫn dùng rootful daemon | `userns-remap` | Bảo vệ Docker API và mounts |
| Hạn chế tác động từ shell compromise trong app | Non-root + cap drop + seccomp/LSM | Secrets/network constraints |
| Cấm user không đáng tin điều khiển daemon | Socket authorization/isolation | Per-user daemons/runner isolation, policy |
| Ngăn mất dữ liệu trong volume | Permissions, backup, least privilege | Không chia sẻ volume ngoài ý muốn |
| Hạn chế CPU/memory/PIDs của rootless workload | Cgroup v2 + delegation khi supported | Giám sát áp dụng limits, app quotas |

## 17. Các lỗi thực tế khi đổi sang non-root hoặc Rootless

Thay user có thể khiến một ứng dụng trước đây chạy được bằng root bắt đầu gặp lỗi; đó thường là **một quyền ngầm mà app đã phụ thuộc**, không có nghĩa nên quay lại root ngay lập tức.

| Triệu chứng | Khả năng | Bằng chứng nên kiểm tra | Hướng giải quyết ít tăng quyền |
| --- | --- | --- | --- |
| `Permission denied` khi tạo file ở `/app` | App non-root, directory root-owned hoặc read-only rootfs | `id`, `ls -ld /app`, `inspect ReadonlyRootfs` | Chỉ cấp writable path cần thiết; dùng `/data`/tmpfs |
| Ghi named volume thất bại | UID/GID của volume không hợp với process | `.Mounts`, `ls -ln`, `uid_map` | Chỉnh ownership/ACL có kiểm soát hoặc mount volume phù hợp |
| Rootless bind mount từ home bị denied | Container UID map sang subordinate UID; host directory private | `uid_map/gid_map`, `ls -ld` trên host | Thiết kế quyền read-only/group/ACL, không chmod 777 |
| User trong image không có home | Chỉ ghi `USER 10001` nhưng không tạo entry passwd/home | `id`, `getent passwd` nếu có, app logs | Tạo user/group và writable home khi app cần |
| `Cannot bind address 0.0.0.0:80` | Non-root app thiếu quyền container port thấp ở runtime đó | Socket bind log, container sysctl/capabilities | App listen 8080; dùng proxy hoặc capability tối thiểu được duyệt |
| Rootless `-p 80:8080` thất bại | Host port thấp cần quyền RootlessKit/host policy | CLI stderr, daemon/rootless docs | Publish host port cao hoặc dùng ingress được cấp phép |
| `docker ps` được nhưng `docker info` không báo rootless | Docker group cho quyền gọi daemon rootful | `docker context inspect`, `docker info`, socket ownership | Không nhầm CLI non-sudo với rootless |
| `docker context use rootless` nhưng container vẫn có mapping lạ | Context có thể trỏ endpoint khác hoặc userns/ECI | `docker info SecurityOptions`, `uid_map` | Đối chiếu server thực, không tin context name |
| CLI rootless `Cannot connect to daemon` | User service/socket chưa chạy, `XDG_RUNTIME_DIR` sai | `systemctl --user status docker` nếu dùng systemd, context inspect | Sửa service/session bởi owner/admin, không cấp socket toàn hệ thống |
| Rootless không cài được | Không đủ subuids/subgids, user namespaces bị policy chặn | `/etc/subuid`, `/etc/subgid`, distro/AppArmor errors | Admin chuẩn bị prerequisites theo distro, không tắt security tùy ý |
| Rootless `docker info` có `CgroupDriver=none` | Chưa có cgroup v2/systemd delegation phù hợp | Docker info, cgroup controllers | Xem lại host support và policy, không tin resource limit từ YAML |
| `--memory=128m` trong inspect nhưng không có hard cap | Controller không thực sự enforce/parent rules | `memory.max`, cgroup mount | Sửa cgroup delegation bởi admin, xác minh workload |
| `docker inspect` thấy IP nhưng host không gọi được | RootlessKit namespace hoặc Docker Desktop VM | `docker port`, daemon network backend | Dùng published port, không hardcode container IP |
| Image có `USER app` nhưng container chạy root | Compose `user: "0"` hoặc `docker run --user 0` ghi đè | `docker image inspect` vs `container inspect` vs `id` | Sửa runtime override, kiểm tra CI/YAML |
| `docker compose exec id` ra UID khác app logs | Process exec có `-u` override hoặc app hạ quyền sau khởi động | `/proc/1/status`, process tree, Dockerfile entrypoint | Kiểm tra **process xử lý request thật** |
| Rootless image/persistent volume không thấy sau chuyển context | Daemon/data-root khác | Docker context, `docker volume ls`, data-root | Di chuyển dữ liệu bằng backup/restore có kiểm soát |
| `--cap-add` vẫn `Operation not permitted` | Capability chỉ có hiệu lực trong namespace, host resource vẫn cấm | Namespace mapping, capabilities, kernel policy | Chọn thiết kế không cần host capability; không escalate mù |
| Docker Desktop app non-root nhưng bind mount bị denied | File sharing/ACL/UID mapping khác Linux native | Desktop backend, host path permissions | Cấu hình file sharing và quyền cụ thể |
| Container có UID 10001 nhưng đọc được secret nhạy cảm | Secret được mount/readable cho chính UID đó | Mounts, file mode, app credential scopes | Thu hẹp quyền và rotation, không dựa vào UID |
| `docker run --privileged` làm “hết lỗi” | Đã bypass nhiều lớp bảo vệ | Docker config/security review | Quay lại, xác định capability/path/feature tối thiểu cần |

### Chuỗi kiểm tra gọn khi app không chạy sau hardening

```bash
docker context show
docker info --format '{{json .SecurityOptions}}'
docker compose config -q
docker compose ps -a
docker compose logs --tail 80 app
APP_ID="$(docker compose ps -q app)"
docker inspect --format \
  'user={{.Config.User}} read_only={{.HostConfig.ReadonlyRootfs}} privileged={{.HostConfig.Privileged}}' \
  "$APP_ID"
docker inspect --format '{{json .Mounts}}' "$APP_ID"
```

Đây là chuỗi dành cho **lab hoặc dự án app có quyền xem**; container `app` phải tồn tại, nếu không `APP_ID` rỗng và cần xử lý lỗi start/create trước. `inspect` đầy đủ có thể chứa environment/mount sources nhạy cảm; chỉ trích field cần thiết. Sau khi đã có container chạy, kiểm tra `id`, `uid_map` và path permission từ bên trong bằng các lệnh đọc-only.

## 18. Có nên cài Docker Rootless ngay cho mọi môi trường?

Rootless giảm đặc quyền daemon, nhưng quyết định triển khai cần tính **khả năng tương thích và đường di chuyển dữ liệu**.

### Checklist tiền đề cài đặt Rootless (không thay host)

Trên **Linux host riêng được phép quản trị**, có thể thu thập chỉ số:

```bash
id -u
id -g
docker version
docker info --format '{{json .SecurityOptions}}'
test -r /etc/subuid && grep "^$(whoami):" /etc/subuid
test -r /etc/subgid && grep "^$(whoami):" /etc/subgid
command -v newuidmap
command -v newgidmap
```

Nếu một điều kiện không có, lệnh có thể trả exit status khác 0; đó là bằng chứng cần ghi vào kế hoạch triển khai. **Không tự sửa /etc/subuid/subgid hoặc AppArmor/sysctl** trên host chưa được phê duyệt.

### Quy trình triển khai ở mức kiến trúc

1. **Đánh giá workload:** bind mounts, privileged ports, network drivers, cgroups, storage drivers, service discovery, Docker API clients và build cache.
2. **Chọn user host riêng:** giới hạn quyền trên filesystem, socket và thông tin nhạy cảm; tránh dùng user chung với mọi dịch vụ không đáng tin.
3. **Chuẩn bị prerequisites** bởi quản trị viên theo tài liệu Docker/distro; kiểm tra subordinate IDs không trùng nhau.
4. **Cài user daemon có kiểm soát:** công cụ `dockerd-rootless-setuptool.sh`/systemd user service phù hợp theo hướng dẫn chính thức và policy host; không vô hiệu hóa daemon rootful production để “thử”.
5. **Xác minh endpoint mới:** `docker info SecurityOptions` và `uid_map` phải tương ứng rootless daemon.
6. **Di chuyển image/volume bằng quy trình hợp lệ:** rootful và rootless thường có image store/data-root riêng; không copy directory `/var/lib/docker` bằng lệnh tùy tiện.
7. **Kiểm tra ứng dụng:** permission binds, named volumes, published ports, resource limits, startup/health và rollback.
8. **Áp dụng policy vận hành:** systemd user service, log retention, backup, socket permissions, monitoring, update/patching.

Nếu user service cần sống sau khi logout, systemd có các cơ chế như **lingering** nhưng chúng làm thay đổi vòng đời service; chỉ admin/owner có thẩm quyền mới cấu hình. Bài này không yêu cầu chạy các lệnh thay đổi systemd.

### Rootful và Rootless có thể cùng tồn tại, nhưng phải tránh nhầm context

Trên một host, rootful system daemon và rootless user daemon có thể có **container/image/volume sets khác nhau**, trừ những kiến trúc chia sẻ có chủ đích. Chuyển `docker context` có thể làm `docker ps` rỗng mà không phải container cũ đã bị xóa. Điều này quan trọng khi CI/deploy script chạy từ tài khoản/service khác.

**Không chạy `docker system prune` để “dọn những container bị mất” khi chưa xác minh daemon hiện tại.** Có thể bạn đang gọi một daemon khác hoàn toàn.

## 19. Kiểm chứng theo bằng chứng: ba câu hỏi trước khi báo đạt

Một báo cáo “dịch vụ chạy non-root và rootless” cần xác định cả **application, container và daemon**, không dùng một screenshot `id`.

### Câu hỏi 1 — Application process có thật sự non-root?

Thu thập:

Các lệnh bên dưới giả định **Lab 2 đang chạy và terminal ở đúng thư mục `sec003-nonroot-lab`**. Nếu bạn đã gọi `docker compose down`, hãy chạy `docker compose up -d` trong thư mục lab sau khi kiểm tra đúng project/context; không dùng lệnh trên project khác.

```bash
docker image inspect sec003-nonroot-app:lab \
  --format '{{.Config.User}}'

APP_ID="$(docker compose ps -q app)"
docker inspect --format '{{.Config.User}}' "$APP_ID"
docker compose exec app sh -c \
  'id; grep "^Uid:" /proc/1/status; grep "^Gid:" /proc/1/status'
```

Image/runtime config và **PID 1** nên cùng giải thích user model. Với web server fork worker processes, cần kiểm tra **worker nhận request**, không suy từ PID 1 nếu PID 1 là root-owned master.

### Câu hỏi 2 — UID/GID map ra host như thế nào?

```bash
docker compose exec app sh -c \
  'cat /proc/self/uid_map; cat /proc/self/gid_map'
```

Đọc các trường mapping tương ứng (inside UID, outside UID, length). **Nếu thấy identity mapping không có nghĩa mọi Docker Desktop host resources có cùng UID**; nó phản ánh mapping theo user namespace Linux backend.

### Câu hỏi 3 — Daemon có rootless không?

```bash
docker context show
docker info --format '{{json .SecurityOptions}}'
docker context inspect "$(docker context show)"
```

Xác nhận rootless báo trong daemon security options và endpoint hợp lệ; nếu là host native có quyền quan sát systemd/process, có thể bổ sung UID của `dockerd`. Chỉ được gọi báo cáo đạt khi ba phép kiểm chứng **cùng một Docker daemon/context, cùng container instance và cùng thời điểm**.

### Mẫu bảng evidence

| Hạng mục | Giá trị ghi nhận | Đánh giá |
| --- | --- | --- |
| Date/time, Docker Engine version, context | Từ CLI/log | Giúp tránh ghép sai daemon/phiên bản |
| Image digest, `Config.User` | `image inspect` | Cấu hình build |
| Container ID, `HostConfig`, `Config.User` | `docker inspect` | Cấu hình runtime thực |
| UID/GID PID 1 và workers | `/proc/.../status`, app logs | Danh tính process |
| UID/GID mappings | `/proc/.../uid_map`, `gid_map` | User namespace boundary |
| Daemon Security Options | `docker info` | Rootful/rootless và một số security features |
| Docker API socket access | Context/socket/policy | Ai có thể điều khiển daemon |
| Mount sources/permissions | `Mounts`, file owner/mode | Có quyền ghi/đọc host/data không |
| Capabilities, seccomp/LSM, read-only rootfs | Runtime config và host policy | Hardening bổ sung |
| Cgroup constraints thực áp | Cgroup files, stats/events | Host/resource protection |

## 20. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Dockerfile có `USER 10001:10001`. Có thể suy ra Docker daemon chạy rootless không? Vì sao?

**Câu 2.** `docker run --rm alpine id` trả `uid=0(root)`. Có đủ bằng chứng rằng process có quyền root đối với host không?

**Câu 3.** Tại sao chạy `docker ps` không cần `sudo` trên Linux chưa chứng minh Rootless Docker?

**Câu 4.** Nêu ba tầng mà bạn phải kiểm tra khi hỏi một container dùng “root” theo nghĩa nào.

**Câu 5.** Phân biệt `USER` trong Dockerfile, `docker run --user` và `docker compose user:`.

**Câu 6.** Một người kiểm soát rootful Docker socket có thể bỏ qua `USER non-root` của image bằng cách nào? Tại sao đây là rủi ro?

**Câu 7.** Phân biệt Docker Rootless mode và `userns-remap` theo đặc quyền của daemon.

**Câu 8.** Với rootless user host UID 1000, container UID 0 thường map tới host UID nào?

**Câu 9.** Với `userns-remap` subordinate range từ 231072, container UID 0 thường map tới UID host nào?

**Câu 10.** Trong Rootless, container UID 10001 có nhất thiết bằng host UID 10001 không?

**Câu 11.** Vì sao bind mount thư mục host owner UID 1000 có thể không writable đối với process UID 10001 trong rootless container?

**Câu 12.** `docker info` cần hiển thị điều gì để xác nhận daemon Rootless? Tên context có đủ không?

**Câu 13.** Vì sao `docker exec --user 0` có thể gây hiểu nhầm khi người học muốn biết PID 1 của web app có non-root không?

**Câu 14.** `read_only: true` có chặn mọi thao tác ghi vào named volume `/data` không?

**Câu 15.** Nếu container chạy non-root nhưng được gắn Docker socket của rootful daemon và có quyền gọi API, rủi ro là gì?

**Câu 16.** Rootless mode có tự cấm tất cả container privileged hoặc cấp quyền host root qua `--privileged` không?

**Câu 17.** Rootless daemon không publish được host port 80. Có nên tự sửa sysctl global hoặc bật `--network host` trên máy dùng chung không? Phương án khác?

**Câu 18.** Trên rootless daemon, Docker Compose nhận `mem_limit` nhưng `docker info` báo `CgroupDriver=none`. Bạn có thể tin hard limit đã áp không?

**Câu 19.** Docker Desktop Linux container chạy UID 0 có đồng nghĩa user Windows đang là Administrator hoặc host macOS root không?

**Câu 20.** Docker Desktop ECI và Docker Rootless Linux Engine có phải cùng một tính năng không?

**Câu 21.** Sau khi chuyển context sang rootless, `docker ps` không còn thấy container cũ. Có nên chạy prune hoặc coi container đã bị xóa không?

**Câu 22.** App cần ghi một thư mục nhưng `read_only: true` khiến lỗi. Cách khắc phục nào tôn trọng least privilege?

**Câu 23.** Vì sao `cap_drop: [ALL]` và `USER 10001` vẫn không thay thế network segmentation, secrets protection và resource limits?

**Câu 24.** Nêu chuỗi bằng chứng cần có trước khi kết luận “ứng dụng non-root **và** Docker daemon rootless”.

### Gợi ý đáp án

1. **Không.** `USER` chỉ chọn user cho process/image; daemon có thể vẫn rootful.
2. Không. UID 0 trong user namespace có thể map sang UID không đặc quyền ở host.
3. User có thể thuộc `docker` group để điều khiển daemon **rootful**, vẫn không cần `sudo`.
4. User của process, mapping của user namespace và quyền của Docker daemon/host.
5. Dockerfile `USER` là mặc định của image; `--user` và Compose `user:` ghi đè tại runtime.
6. Tạo container mới với `--user 0` hoặc cấu hình khác; quyền daemon không bị giới hạn bởi user mặc định image.
7. Rootless chạy **daemon + containers** dưới host user không phải root; `userns-remap` chỉ remap container UIDs, daemon vẫn root.
8. Thường là UID 1000, theo quy tắc mapping rootless và cấu hình host thực tế.
9. UID 231072 nếu đó là subordinate range được chọn cho remap user.
10. Không; UID container được dịch qua `uid_map` sang host UID tương ứng.
11. Process container UID 10001 có thể map sang subordinate UID, không phải host UID 1000 đang sở hữu directory.
12. `SecurityOptions` có `rootless` cùng endpoint hợp lệ; context name chỉ là gợi ý.
13. `docker exec` tạo **process mới** có thể override user, không phải process worker/server đã chạy.
14. Không. Rootfs read-only nhưng mounted volumes có chính sách `read_only`/ownership riêng và có thể writable.
15. App có thể yêu cầu rootful daemon thao tác host/containers/mounts với đặc quyền cao nếu có quyền socket.
16. Rootless không tự cấp host root qua privileged; vẫn tránh `--privileged` vì nó có thể nới quyền trong namespace và tăng rủi ro.
17. Không. Dùng host port cao hoặc reverse proxy/ingress được quản trị viên cấu hình phù hợp, kiểm tra docs/version.
18. Không. Thiếu cgroup delegation/driver có thể khiến limit bị bỏ qua; phải xác minh cgroup thực tế.
19. Không. Docker Desktop có Linux VM/backend; quyền host OS là tầng khác, nhưng bind mounts/VM vẫn có rủi ro.
20. Không. ECI tăng cô lập container trong Docker Desktop, không đồng nghĩa rootless Linux Engine native.
21. Không. Có thể đang nhìn daemon/data-root khác; kiểm tra context và volumes/containers trước.
22. Gắn writable volume hoặc tmpfs vào **đúng path** cần ghi, cấp ownership tối thiểu; giữ phần khác read-only.
23. App vẫn có quyền với mount, dữ liệu, network, credentials và khả năng tiêu thụ tài nguyên được cấp.
24. Kiểm tra image/runtime user, UID của PID/worker, `uid_map/gid_map`, `docker info SecurityOptions`, context/daemon endpoint và runtime security settings cho đúng container.

## Tài liệu tham khảo chính thức

- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): định nghĩa rootless daemon/containers và prerequisites.
- [Docker Docs — Rootless UID/GID mapping](https://docs.docker.com/engine/security/rootless/uid-gid-mapping/): so sánh mapping giữa Rootless và userns-remap.
- [Docker Docs — Rootless tips](https://docs.docker.com/engine/security/rootless/tips/): socket/data-root, systemd, privileged ports, cgroups.
- [Docker Docs — Rootless troubleshooting](https://docs.docker.com/engine/security/rootless/troubleshoot/): kernel/distro limitations, storage/network và chẩn đoán.
- [Docker Docs — Isolate containers with userns-remap](https://docs.docker.com/engine/security/userns-remap/): daemon vẫn rootful, UID mapping, bind mounts và limitations.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon attack surface, namespaces và security architecture.
- [Docker Docs — Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): docker group cấp quyền mạnh, khác rootless.
- [Docker Docs — Building best practices](https://docs.docker.com/build/building/best-practices/): dùng Dockerfile `USER` và explicit UID/GID.
- [Docker Docs — Docker container run](https://docs.docker.com/engine/containers/run/): `--user`, capabilities, security options.
- [Docker Docs — Compose service reference](https://docs.docker.com/reference/compose-file/services/): `user`, `cap_drop`, `security_opt`, `read_only`, mounts.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): chọn đúng daemon và endpoint.
- [Docker Docs — Enhanced Container Isolation](https://docs.docker.com/desktop/enterprise/hardened-desktop/enhanced-container-isolation/): ECI trong Docker Desktop không đồng nghĩa rootless Linux Engine.
- [Linux manual — user_namespaces(7)](https://man7.org/linux/man-pages/man7/user_namespaces.7.html): user namespace, UID/GID mapping và capabilities theo namespace.
- [Linux kernel — cgroup v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): resource controllers và delegation.

**Kết luận:** **non-root trong container** là chọn danh tính hạn chế cho **tiến trình ứng dụng** bằng `USER`/`--user`/Compose `user:`. **Docker Rootless** là chạy **Docker daemon cùng runtime/containers không cần host root** bằng user namespaces; còn **`userns-remap` giữ daemon rootful** dù remap UID trong container. Cùng một giá trị `id -u` có thể mang ý nghĩa host khác nhau tùy `uid_map` và daemon mode. Để bảo vệ nhiều lớp, ưu tiên ứng dụng non-root, chỉ cấp mount/capability/network/secret cần thiết, tránh Docker socket và `--privileged` không cần thiết, đồng thời cân nhắc Rootless cho daemon khi host/workload hỗ trợ. **Luôn xác minh cả process UID, UID map và daemon Security Options thay vì tin vào tên user hoặc Docker context.**




