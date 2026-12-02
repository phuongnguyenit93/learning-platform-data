# Chạy Docker ở chế độ rootless và các giới hạn cần kiểm tra

## 1. Vì sao cần Docker rootless?

Docker Engine thông thường trên Linux chạy daemon `dockerd` với quyền `root`. Người dùng có quyền thao tác trên Docker socket của daemon này có thể yêu cầu daemon tạo container, gắn thư mục host, điều chỉnh thiết bị và thực hiện các hành động có tác động lớn đến hệ thống. Vì thế, quyền truy cập socket Docker rootful thường cần được bảo vệ tương đương quyền quản trị máy.

**Rootless mode** là chế độ chạy **cả Docker daemon và các container do daemon tạo ra dưới một tài khoản Linux thông thường**, thông qua cơ chế *user namespace*. Mục đích là giảm quyền của các tiến trình Docker đối với Docker host nếu daemon hoặc ứng dụng bị khai thác.

Ví dụ, tài khoản `deploy` trên Linux có thể có một Docker Engine riêng, socket riêng, kho image/container riêng và dùng lệnh `docker` mà không phải kết nối đến daemon chạy quyền root. Tuy nhiên, rootless không làm ứng dụng tự động an toàn: tiến trình vẫn sử dụng kernel chung và có thể truy cập những tệp, socket hay dữ liệu mà tài khoản `deploy` được phép truy cập.

```mermaid
flowchart TB
    U["Người dùng Linux: deploy (UID thông thường)"]
    CLI["Docker CLI"]
    SOCKET["Socket user: /run/user/UID/docker.sock"]
    DAEMON["Rootless dockerd + RootlessKit"]
    C1["Container A: tiến trình và user namespace"]
    C2["Container B: tiến trình và user namespace"]
    K["Kernel Linux của Docker host"]
    U --> CLI
    CLI --> SOCKET
    SOCKET --> DAEMON
    DAEMON --> C1
    DAEMON --> C2
    C1 --> K
    C2 --> K
```

Docker CLI chỉ là công cụ gửi lệnh. **CLI đang được chạy bởi người dùng không phải root chưa đủ để kết luận Docker chạy rootless**: nếu CLI kết nối tới socket `/var/run/docker.sock` của một daemon rootful thì các thao tác vẫn đi qua daemon đặc quyền. Phải kiểm tra **daemon đích**, không suy đoán từ lời nhắc shell hoặc việc có dùng `sudo` hay không.

### 1.1. Phân biệt các cách giảm đặc quyền

| Cấu hình | Quyền của daemon | Quyền của tiến trình container | Ý nghĩa |
|---|---|---|---|
| Docker rootful mặc định | `dockerd` thường chạy root | Có thể chạy root trong container, với cơ chế cô lập và khả năng được cấp | Cấu hình phổ biến nhưng socket daemon rất nhạy cảm. |
| Rootful + `USER 10001` trong Dockerfile | Daemon vẫn có quyền root | Ứng dụng mặc định chạy UID 10001 trong container | Giảm quyền ứng dụng nhưng **không** giảm quyền daemon. |
| Rootful + `userns-remap` | Daemon vẫn root | UID/GID của container được ánh xạ sang dải ID ít đặc quyền trên host | Cô lập ánh xạ người dùng của container; daemon vẫn đặc quyền. |
| **Rootless Docker Engine** | Daemon chạy bằng user thường | Tiến trình container nằm trong user namespace và không có quyền root thực trên host | Giảm quyền của cả daemon lẫn container. |
| Docker Desktop với Linux container trên Windows/macOS | Engine chạy trong môi trường Linux do Desktop quản lý | Container dùng kernel Linux của môi trường đó | **Không đồng nghĩa** đã cài một daemon rootless theo quy trình Linux bên dưới. |

Chế độ rootless cần được kết hợp với việc chạy ứng dụng theo nguyên tắc quyền tối thiểu, giới hạn tài nguyên, bảo vệ secrets, kiểm tra image và thiết kế volume/network hợp lý. Đây là một lớp phòng vệ trong chuỗi bảo mật và vận hành Docker.

## 2. Rootless hoạt động như thế nào?

Trọng tâm của rootless là **user namespace** của Linux:

- Tài khoản Linux thông thường trên host có thể được ánh xạ thành UID 0 (root) **ở bên trong** user namespace. UID 0 này không có quyền root trên toàn host.
- Các UID/GID khác trong namespace thường ánh xạ tới các dải *subordinate UID/GID* (subuid/subgid) đã được cấp cho tài khoản.
- `newuidmap` và `newgidmap` là những công cụ hỗ trợ thiết lập ánh xạ UID/GID theo các dải đã được hệ thống cho phép. Việc chuẩn bị chúng có thể cần quản trị viên thực hiện trước.
- RootlessKit hỗ trợ thiết lập môi trường chạy, mạng và publish cổng phù hợp với giới hạn của một daemon không có đặc quyền host.
- Kernel vẫn thực thi mọi system call, kiểm soát quyền đối với filesystem, cgroups và tài nguyên mạng.

Ví dụ khái niệm về ánh xạ ID:

```text
Trong container            Trên Linux Docker host
--------------------       -----------------------
UID 0 (root)           -->  UID 1000 (tài khoản deploy)
UID 1                  -->  UID 231072 (subuid)
UID 2                  -->  UID 231073 (subuid)
...
```

**Các số trên chỉ để minh họa**; ánh xạ thực tế phụ thuộc `/etc/subuid`, `/etc/subgid` và cấu hình namespace. Vì vậy:

1. Chạy `id` trong container và thấy `uid=0(root)` **không chứng minh** tiến trình đang có quyền root trên host.
2. Tiến trình trong container có thể không đọc hoặc ghi được tệp host dù chủ sở hữu trông giống root ở bên trong.
3. Rootless không tách riêng kernel như một máy ảo. Một lỗi kernel hoặc một mount/secret được cấu hình nguy hiểm vẫn có thể ảnh hưởng đến host hoặc tài khoản đang chạy Docker.

## 3. Điều kiện tiên quyết trên Linux

Quy trình bên dưới dành cho **Linux Docker host có hỗ trợ user namespaces**. Nên thực hiện trên một tài khoản thường dùng riêng cho môi trường Docker, chẳng hạn tài khoản triển khai, và kiểm tra yêu cầu quyền quản trị trước khi sửa cấu hình host.

### 3.1. User namespace và công cụ ánh xạ ID

Kiểm tra tài khoản hiện tại và công cụ thiết lập UID/GID:

```bash
id
command -v newuidmap
command -v newgidmap
command -v dockerd-rootless-setuptool.sh
```

Trên Debian/Ubuntu, gói `uidmap` thường cung cấp `newuidmap` và `newgidmap`; khi triển khai thực tế cần đối chiếu với tên gói và phiên bản Docker của bản phân phối. Script `dockerd-rootless-setuptool.sh` thường được phân phối qua gói hỗ trợ rootless của Docker Engine; nếu lệnh không tồn tại, cần cài gói tương ứng trước khi tiếp tục.

Kiểm tra các dải ID được cấp cho **tài khoản đang chạy daemon**:

```bash
awk -F: -v u="$(id -un)" '$1 == u {print}' /etc/subuid
awk -F: -v u="$(id -un)" '$1 == u {print}' /etc/subgid
```

Ví dụ:

```text
deploy:231072:65536
```

Dòng trên nghĩa là tài khoản `deploy` có một dải gồm 65.536 subordinate UID, bắt đầu từ 231072. Rootless Docker cần các dải subuid **và** subgid đủ lớn, thông thường **ít nhất 65.536 ID cho mỗi loại**. Hai tệp thiếu cấu hình hoặc có dải chồng lấn cần được quản trị viên sửa theo chính sách hệ thống. Không tự lấy một dải số tùy ý vì có thể va chạm với tài khoản khác.

Tùy Linux distribution, việc cho phép user namespaces có thể chịu ảnh hưởng bởi `kernel.unprivileged_userns_clone`, `user.max_user_namespaces` hoặc chính sách bảo mật bổ sung. Một số khóa `sysctl` không tồn tại trên mọi kernel; chỉ tra cứu chúng khi áp dụng cho môi trường:

```bash
sysctl user.max_user_namespaces
sysctl kernel.unprivileged_userns_clone
```

Nếu một khóa không tồn tại, đó chưa phải kết luận user namespaces bị tắt. Hãy dựa vào lỗi thực tế của bước kiểm tra/cài đặt cùng cấu hình của bản phân phối. Không nên vô hiệu hóa cơ chế bảo vệ hệ thống chỉ để một lệnh chạy được; cần đánh giá thay đổi với quản trị viên host.

### 3.2. Systemd user service và thư mục runtime

Với host dùng systemd, rootless Docker thường hoạt động dưới **user service**, không phải system service toàn máy. Một phiên đăng nhập người dùng bình thường giúp `systemd --user` và biến `XDG_RUNTIME_DIR` được thiết lập đúng:

```bash
echo "$XDG_RUNTIME_DIR"
systemctl --user status
id -u
```

Đường dẫn runtime thường có dạng `/run/user/1000` và cần thuộc quyền của tài khoản tương ứng. Không nên tự đặt `XDG_RUNTIME_DIR` trỏ đến một thư mục chung như `/tmp` để che lỗi thiếu phiên đăng nhập.

Nếu Docker cần chạy **sau khi người dùng đăng xuất hoặc sau khi host khởi động**, quản trị viên có thể cho phép *linger* cho tài khoản theo chính sách vận hành:

```bash
sudo loginctl enable-linger "$(id -un)"
```

Lệnh này thay đổi cách duy trì dịch vụ user của host nên cần được quản trị viên chấp thuận. Nếu chỉ thực hành trong phiên đăng nhập, chưa cần bật linger.

### 3.3. Cgroups và filesystem

Trước khi dùng giới hạn CPU/RAM, cần kiểm tra host có cgroup v2 và systemd delegation thích hợp hay không. Tham khảo nhanh:

```bash
stat -fc %T /sys/fs/cgroup
```

Kết quả `cgroup2fs` cho biết hệ thống tệp cgroup v2 đang được mount tại vị trí đó. Đây chỉ là bước đầu: rootless daemon còn cần được cấp quyền quản lý các controller phù hợp. Nếu không, các tùy chọn giới hạn tài nguyên có thể bị từ chối hoặc không có hiệu lực như mong đợi.

Storage driver cũng chịu ảnh hưởng bởi kernel, filesystem và thành phần hỗ trợ. Rootless thường dùng `overlay2` khi kernel/filesystem cho phép, hoặc `fuse-overlayfs` khi cần; một số môi trường có thể rơi về `vfs`, tiêu tốn dung lượng và thời gian build hơn. Phải kiểm tra driver thực tế sau cài đặt.

## 4. Cài và khởi động Docker Engine rootless

Các bước giả định đã có Docker CLI, gói Docker Engine/rootless phù hợp, `newuidmap`/`newgidmap` và subuid/subgid hợp lệ. **Chạy phần cài đặt rootless dưới tài khoản Linux thường**, không chạy script dưới `sudo`:

```bash
dockerd-rootless-setuptool.sh check
dockerd-rootless-setuptool.sh install
```

Script cài đặt kiểm tra các yêu cầu và, nếu môi trường hỗ trợ systemd user service, thiết lập dịch vụ daemon của người dùng. Nếu báo thiếu gói, subuid/subgid hoặc quyền user namespace, xử lý đúng lỗi trước khi lặp lại.

Trên hệ thống dùng systemd:

```bash
systemctl --user enable --now docker
systemctl --user status docker
```

Socket rootless thường nằm tại:

```text
unix:///run/user/<UID>/docker.sock
```

Trong đó `<UID>` là UID của tài khoản Linux, không phải chữ `<UID>` viết nguyên văn trong lệnh. Đường dẫn có thể khác nếu người vận hành thay đổi cấu hình runtime. Dịch vụ rootless quản lý data root riêng, thường ở `~/.local/share/docker`, và đọc cấu hình daemon thuộc tài khoản, thường ở `~/.config/docker/daemon.json`; xác nhận đường dẫn thực tế bằng `docker info`.

### 4.1. Chọn đúng Docker daemon từ CLI

Script cài đặt rootless của Docker hiện đại thường tạo Docker context tên `rootless`. Kiểm tra:

```bash
docker context ls
docker context use rootless
docker context show
```

Nếu môi trường không có context rootless nhưng socket user đã hoạt động, một cách chỉ định kết nối trong shell POSIX là:

```bash
export DOCKER_HOST="unix:///run/user/$(id -u)/docker.sock"
docker version
```

**Chọn một cách quản lý endpoint rõ ràng**. Biến môi trường `DOCKER_HOST`/`DOCKER_CONTEXT` hoặc tùy chọn `--context` có thể thay đổi daemon mà CLI kết nối. Nếu vừa dùng context vừa thiết lập biến môi trường, hãy kiểm tra thứ tự ưu tiên trong môi trường đang chạy. Để sử dụng context đã chọn mà không bị `DOCKER_HOST` từ shell cũ chi phối, có thể bỏ biến đó:

```bash
unset DOCKER_HOST
docker context use rootless
```

Trên Docker Desktop Windows/macOS, đường dẫn socket Linux vừa nêu không phải đường dẫn socket native trong Windows/PowerShell. Bài này hướng dẫn **rootless Docker Engine trên Linux**, không hướng dẫn chuyển Docker Desktop thành rootless bằng cách thay biến môi trường.

### 4.2. Xác minh daemon thực sự rootless

Chạy các lệnh **sau khi đã chọn endpoint**:

```bash
docker info --format '{{json .SecurityOptions}}'
docker info --format 'RootDir={{.DockerRootDir}} Driver={{.Driver}} Cgroup={{.CgroupDriver}} Version={{.CgroupVersion}}'
docker context ls
docker ps
```

Cần đối chiếu:

| Trường / kết quả | Dấu hiệu cần tìm | Cách diễn giải |
|---|---|---|
| `SecurityOptions` | Có thông tin `rootless` | Bằng chứng đáng tin cậy rằng endpoint đang là rootless daemon. |
| `DockerRootDir` | Thường nằm trong vùng dữ liệu của user | Rootless daemon thường có kho image/container khác rootful daemon. Đường dẫn cụ thể có thể tùy chỉnh. |
| `Driver` | `overlay2`, `fuse-overlayfs` hoặc driver khác | Cho biết storage driver thực tế, cần đánh giá tương thích và hiệu năng. |
| `CgroupDriver`, `CgroupVersion` | Ưu tiên cgroup v2 và driver hỗ trợ delegation | Nếu driver là `none`, không giả định giới hạn `--memory`/`--cpus` đang được thực thi. |
| `docker context ls` | Endpoint rootless đúng như mong đợi | Context hiển thị khác biệt kết nối; đừng suy đoán chỉ từ tên context. |

Kết quả `docker version` thành công **chỉ xác nhận CLI nói chuyện được với một daemon**, chưa xác nhận daemon đó rootless. Với nhiều Docker daemon trên cùng máy, chuyển context có thể làm danh sách image, container và volume khác hẳn; đó thường là **hai kho dữ liệu độc lập**, không phải image bị xóa.

## 5. Thực hành: chạy HTTP service bằng rootless daemon

Sau khi `SecurityOptions` cho thấy endpoint rootless, thử một dịch vụ Nginx:

```bash
docker run -d --rm --name rootless-web -p 127.0.0.1:8080:80 nginx:alpine
docker ps
docker logs rootless-web
curl -I http://127.0.0.1:8080/
```

Ví dụ sử dụng tag `nginx:alpine` để thuận tiện thực hành; trong quy trình release cần lựa chọn phiên bản cụ thể và tốt hơn là pin digest đã kiểm duyệt. Cần có kết nối để tải image nếu cache của daemon rootless chưa có sẵn.

Giải thích lệnh:

- Cổng **80 bên trong container** là cổng mà Nginx lắng nghe trong network namespace của container.
- Host chỉ mở **`127.0.0.1:8080`** cho thử nghiệm trên máy, tránh vô tình tiếp nhận yêu cầu từ mạng bên ngoài.
- Do daemon rootless không có quyền bind cổng thấp trên host theo mặc định, chọn host port **8080** giúp tránh trở ngại về cổng đặc quyền. Container port 80 và host port 8080 là hai phạm vi khác nhau.
- Tùy cấu hình RootlessKit và network driver, cơ chế chuyển tiếp cổng có thể sử dụng user-space networking; kết nối qua `-p` có thể có đặc tính khác Docker rootful, ví dụ địa chỉ IP nguồn mà ứng dụng quan sát được.

Nếu truy cập thành công, bạn đã kiểm tra được ít nhất ba điều: daemon rootless chạy được container, container khởi động tiến trình ứng dụng, và đường publish từ host loopback tới container hoạt động.

Để kiểm tra các hạn mức tài nguyên, trước tiên đọc driver cgroup:

```bash
docker info --format '{{.CgroupDriver}} / {{.CgroupVersion}}'
```

**Chỉ thử khi host có cgroup delegation phù hợp**:

```bash
docker stop rootless-web
docker run -d --rm --name rootless-web -p 127.0.0.1:8080:80 --memory=128m --cpus=0.5 nginx:alpine
docker inspect --format 'Memory={{.HostConfig.Memory}} NanoCpus={{.HostConfig.NanoCpus}}' rootless-web
docker stats --no-stream rootless-web
```

Lệnh `docker inspect` trên kiểm tra **cấu hình yêu cầu**; số liệu `docker stats` và cgroup hiệu lực mới giúp đánh giá giới hạn thực sự hoạt động hay không. Nếu daemon báo không hỗ trợ cgroup hoặc controller, quay về chạy ví dụ **không có giới hạn**, đồng thời ghi nhận môi trường để cấu hình hệ thống. Đừng xem thông báo cảnh báo hoặc việc CLI chấp nhận tham số là bằng chứng đã giới hạn được tài nguyên.

Dừng và dọn:

```bash
docker stop rootless-web
```

Do có `--rm`, container được xóa khi dừng; image vẫn còn trong kho của daemon rootless.

## 6. Các giới hạn cần kiểm tra trước khi đưa vào vận hành

Rootless phù hợp nhiều ứng dụng web/API, worker và các tác vụ build thông thường. Một số tính năng phụ thuộc đặc quyền host hoặc kernel nên phải kiểm tra theo từng bản Linux và Docker Engine:

| Hạng mục | Giới hạn/điểm khác biệt có thể gặp | Kiểm tra hoặc cách thiết kế |
|---|---|---|
| **Cổng host dưới 1024** | Rootless port forwarder có thể không được phép bind host port `80`/`443`. | Dùng host port từ 1024 trở lên và đặt reverse proxy/load balancer phù hợp phía trước; chỉ thay đổi thiết lập cổng đặc quyền khi có quyết định quản trị host. |
| **Địa chỉ IP nguồn** | Một số chế độ mạng RootlessKit chuyển tiếp qua user space và không giữ nguyên IP nguồn theo cách ứng dụng kỳ vọng. | Gửi request từ một máy thử nghiệm; kiểm tra log HTTP và lựa chọn driver/mô hình proxy phù hợp. |
| **Network nâng cao** | Một số thao tác host networking, driver cần cấu hình interface host, iptables, raw socket hoặc đặc quyền kernel có thể không hoạt động như ở rootful Docker. | Xác minh bridge, publish port, DNS, ingress/egress, VPN và nhu cầu mạng thật; tránh mặc nhiên coi `--network host` giống hệt host rootful. |
| **CPU/RAM/PID limits** | Cần cgroup v2, systemd delegation và controller tương thích; môi trường khác có thể không áp được limit. | Xem `CgroupDriver`, `CgroupVersion`, chạy thử có đo đạc; không chỉ đọc `HostConfig`. |
| **Storage driver** | Kernel/filesystem không hỗ trợ overlay rootless có thể cần `fuse-overlayfs` hoặc fallback `vfs`. | Kiểm tra `DockerRootDir`, `Driver` và tốc độ build/I/O; tránh chọn giải pháp chỉ vì daemon khởi động được. |
| **Bind mount và ownership** | UID/GID trong container ánh xạ sang ID của host; `chown` hoặc ghi tệp bind-mounted có thể thất bại. | Kiểm tra `id` trong container, quyền tệp host, subuid/subgid và chạy thử đọc/ghi đúng đường dẫn. |
| **Thiết bị phần cứng** | Quyền mở `/dev/*`, GPU, USB, KVM và runtime đặc thù phụ thuộc khả năng truy cập của user host. | Kiểm tra quyền thiết bị cùng cấu hình runtime; không dựa vào `--privileged` để vượt qua quyền host. |
| **Quan sát tiến trình và namespace host** | Rootless bị giới hạn khả năng can thiệp toàn host; thao tác đòi quyền quản trị có thể bị từ chối. | Kiểm tra tooling quan sát, chính sách namespace, khả năng đọc host metrics và nhu cầu debug trước triển khai. |
| **Bảo vệ bằng LSM/seccomp** | Mức hỗ trợ AppArmor/SELinux, seccomp và các cấu hình bảo mật phụ thuộc kernel/distribution/runtime. | Đọc `docker info`, kiểm tra profile đang áp dụng; không giả định rootless thay thế các cơ chế này. |
| **Hệ thống nhiều người dùng** | Mỗi user có socket, data root, image và volume của mình; port host và tài nguyên máy vẫn dùng chung. | Quy hoạch UID, subordinate ID, quota, port và quyền truy cập tài khoản; tránh trộn context. |
| **Khởi động sau reboot** | User service có thể dừng khi logout nếu không có cấu hình linger thích hợp. | Kiểm tra `systemctl --user`, tình trạng sau logout/reboot và chính sách `loginctl enable-linger`. |
| **Compose/CI-CD** | Compose và pipeline thường dựa trên Docker context/socket đang chọn; bước CI có thể chạy bằng tài khoản khác. | Ghi rõ Docker endpoint cho runner; thử `docker compose` với đúng daemon và quyền volume/network. |

### 6.1. Vì sao không nên vội mở host port 80/443?

Trên Linux, cổng dưới 1024 thường là cổng đặc quyền. Docker rootless không mặc nhiên có khả năng bind các cổng đó ở **host network namespace**. Có những cấu hình host cho phép thay đổi ngưỡng cổng không đặc quyền hoặc cấp capability cho thành phần chuyển tiếp cổng, nhưng chúng thay đổi chính sách bảo mật trên host. Với ứng dụng web, cách vận hành dễ kiểm soát là để container rootless publish `127.0.0.1:8080`, rồi dùng reverse proxy/load balancer do hệ thống quản lý để nhận `80`/`443` và chuyển tiếp. Khi cần truy cập từ bên ngoài, phải thiết kế routing, TLS, firewall và healthcheck phù hợp.

### 6.2. Vì sao quyền ghi volume có thể khó đoán?

Trong rootless mode, UID 0 trong container thường được ánh xạ sang UID tài khoản chạy daemon. Các UID khác có thể ánh xạ sang subordinate UID trên host, và không có quyền ghi vào tệp do tài khoản host sở hữu. Ví dụ một ứng dụng chạy `USER 10001` bên trong container có thể ghi vào thư mục thuộc writable layer được chuẩn bị đúng quyền, nhưng thất bại khi ghi vào bind mount của host chỉ có quyền cho UID 1000.

Cách xử lý là kiểm tra **ánh xạ ID, quyền trên cả hai phía và cấu hình mount**, rồi chọn ownership hoặc cách chuẩn bị volume phù hợp. Không nên dùng `chmod 777` trên thư mục host hoặc chạy ứng dụng root ở mọi nơi để che vấn đề quyền truy cập.

### 6.3. Giới hạn tài nguyên phải được kiểm chứng bằng hành vi

Với cgroup driver `none`, Docker có thể không áp dụng đầy đủ các giới hạn `--memory`, `--cpus` hoặc `--pids-limit`. Khi vận hành nhiều ứng dụng trên cùng host, đây là vấn đề quan trọng: một tiến trình có thể sử dụng tài nguyên vượt mức tưởng tượng và ảnh hưởng container khác. Nên thực hiện một phép thử tải có kiểm soát và đối chiếu số liệu cgroup/host trên môi trường triển khai; không chỉ kiểm tra container có trạng thái `running`.

## 7. Kiểm tra bảo mật ngoài chế độ rootless

Rootless giảm quyền của daemon nhưng **không ngăn ứng dụng đọc/ghi dữ liệu mà user host có quyền**. Một container được cấp bind mount tới thư mục home của tài khoản chạy Docker có thể làm thay đổi hoặc xóa tệp trong đó nếu quyền cho phép. Tương tự, nếu ai đó chiếm được Docker socket rootless của tài khoản, họ có thể tạo container và thao tác trên tài nguyên trong phạm vi quyền của tài khoản ấy.

Để bảo vệ workload cần kết hợp:

1. **Dùng tài khoản dịch vụ riêng:** chỉ đặt dữ liệu, credentials, SSH keys và tài nguyên cần thiết trong phạm vi account vận hành; bảo vệ socket rootless bằng quyền filesystem và chính sách truy cập.
2. **Chạy ứng dụng non-root trong container khi khả thi:** rootless daemon và non-root application bổ sung cho nhau; cấu hình image `USER` phù hợp với mount.
3. **Giới hạn filesystem và mount:** mount chỉ những đường dẫn cần thiết, dùng `:ro`/`readonly` khi phù hợp, lưu secrets trong cơ chế quản lý bí mật thay vì nhúng vào image.
4. **Đặt giới hạn tài nguyên có hiệu lực:** xác minh cgroup delegation, CPU, memory, PID, số lượng container và dung lượng lưu trữ.
5. **Áp dụng kiểm soát runtime:** xem xét capabilities, seccomp, LSM và các quyền thiết bị đang thật sự có hiệu lực.
6. **Bảo vệ chuỗi cung ứng:** xác minh nguồn image, pin phiên bản/digest, rà soát lỗ hổng và cập nhật base image có kiểm soát.
7. **Quan sát vận hành:** log ra stdout/stderr, healthcheck phù hợp, giám sát lỗi khởi động, OOM, mức dùng dung lượng và restart.

Đặc biệt, tham số `--privileged` trong rootless container **không biến tiến trình thành root thực trên host**. Đồng thời, nó có thể nới lỏng đáng kể một số ràng buộc **bên trong** phạm vi namespace, nên không nên xem đây là giải pháp mặc định cho các lỗi permission.

## 8. Quy trình xử lý lỗi rootless

Khi Docker rootless hoạt động khác mong đợi, nên điều tra theo thứ tự **endpoint → daemon → namespace/quyền → network/storage → tài nguyên** để tránh sửa sai hệ thống.

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `Cannot connect to the Docker daemon` | Chưa chạy user service, context trỏ sai, socket không tồn tại, phiên đăng nhập thiếu `XDG_RUNTIME_DIR`. | `docker context ls`, `docker version`, `systemctl --user status docker`, đường dẫn socket user. |
| `dockerd-rootless-setuptool.sh: command not found` | Chưa cài thành phần rootless hoặc PATH thiếu. | Kiểm tra các gói Docker Engine/rootless extras được hỗ trợ trên distro, rồi dùng `command -v`. |
| Lỗi `newuidmap`/`newgidmap` | Thiếu gói, thiếu dải subuid/subgid hoặc user namespace bị hạn chế. | Kiểm tra công cụ, `/etc/subuid`, `/etc/subgid`, kernel/distro policy; nhờ quản trị viên chỉnh cấu hình hợp lệ. |
| `systemctl --user` không kết nối tới bus | Không có user session systemd hợp lệ hoặc đang chạy dưới cơ chế chuyển user không thiết lập phiên đầy đủ. | Đăng nhập bằng user đích theo cách được hệ thống hỗ trợ, kiểm tra `XDG_RUNTIME_DIR` và user service. |
| Bind host port 80/443 bị `permission denied` | Rootless port forwarder không có quyền bind host port đặc quyền. | Chuyển sang `8080`/`8443` hoặc triển khai reverse proxy do host quản lý. |
| Container chạy nhưng host không kết nối được | Publish nhầm IP/port, sai context, ứng dụng chỉ bind loopback nội bộ, khác biệt mạng RootlessKit. | `docker ps`, `docker logs`, `docker inspect`, `curl` từ host; so sánh host port/container port. |
| Resource flags bị cảnh báo hoặc không có tác dụng | Cgroup driver `none`, cgroup v1 hoặc thiếu systemd delegation. | `docker info` và trạng thái controller cgroup; thử lại có đo đạc sau khi cấu hình. |
| Build rất chậm/chiếm nhiều dung lượng | Rootless đang dùng storage driver `vfs` hoặc filesystem không phù hợp. | `docker info --format '{{.Driver}}'`; xem kernel, `fuse-overlayfs`, dung lượng data root. |
| Bind mount báo `permission denied` | UID/GID remapping và ownership host không tương thích. | Xem `id` trong container, quyền mount/host và ánh xạ user namespace; điều chỉnh quyền hợp lý. |
| Dịch vụ biến mất sau logout/reboot | User service không được duy trì ngoài phiên login. | Kiểm tra `systemctl --user enable docker` và `loginctl show-user ...`; cân nhắc linger theo chính sách. |
| Không thấy container vừa build | Docker CLI đã chuyển từ daemon rootful sang rootless hoặc ngược lại. | `docker context show` và `DockerRootDir`; chọn đúng daemon trước khi triển khai. |

### 8.1. Bộ lệnh chẩn đoán ngắn

```bash
id
echo "$XDG_RUNTIME_DIR"
docker context ls
docker context show
docker version
docker info --format '{{json .SecurityOptions}}'
docker info --format 'RootDir={{.DockerRootDir}} Cgroup={{.CgroupDriver}} Driver={{.Driver}}'
systemctl --user status docker
```

Kết quả trên giúp xác định CLI đang kết nối tới daemon nào, daemon có rootless hay không, và các khả năng runtime quan trọng. Khi báo lỗi cho nhóm hạ tầng, ghi lại phiên bản Docker, Linux distribution, kernel, context/socket, storage driver, cgroup driver và triệu chứng; tránh gửi đường dẫn chứa secrets, biến môi trường bí mật hoặc nội dung Docker socket.

## 9. Minh họa tình huống triển khai thực tế

Một nhóm muốn chạy API nội bộ trên Linux host bằng tài khoản `svc-api`, phục vụ HTTP qua reverse proxy ở host và giới hạn RAM mỗi instance.

**Thiết kế đề xuất:**

```mermaid
flowchart LR
    USER["Client HTTPS"]
    PROXY["Reverse proxy nhận 443 trên host"]
    PORT["127.0.0.1:8080 ở host"]
    API["API trong rootless container, :8080"]
    D["User service: rootless dockerd của svc-api"]
    CG["Kernel Linux: network/user namespace + cgroups"]
    USER --> PROXY
    PROXY --> PORT
    PORT --> API
    D --> API
    API --> CG
```

Nhóm thực hiện lần lượt:

1. Cấp tài khoản `svc-api`, subuid/subgid và gói rootless cần thiết; kiểm tra chính sách user namespace.
2. Cài rootless daemon dưới user `svc-api`, thiết lập user service và linger nếu dịch vụ phải sống sau logout.
3. Chọn context/socket rootless; kiểm tra `SecurityOptions`, storage driver và cgroup driver.
4. Chạy API với cổng host loopback cao (`127.0.0.1:8080`), healthcheck và giới hạn tài nguyên **đã kiểm tra hiệu lực**.
5. Đặt reverse proxy ở host làm điểm tiếp nhận TLS, cấu hình firewall, log và quyền truy cập.
6. Chỉ mount đường dẫn dữ liệu cần thiết, kiểm tra UID/GID trên host và ứng dụng trong container.
7. Dự phòng thao tác rollback image theo digest, theo dõi tài nguyên và thử khởi động lại sau reboot.

Nếu yêu cầu nghiệp vụ đòi thiết bị host đặc biệt, mạng lớp 2, kernel tuning hoặc khả năng can thiệp trực tiếp toàn host, cần đánh giá kỹ giới hạn rootless. Có thể chọn cách triển khai khác với quyền được kiểm soát thay vì cố cấp `--privileged` rồi giả định mọi giới hạn đã được gỡ bỏ.

## 10. Câu hỏi tự kiểm tra

1. Tại sao người dùng không dùng `sudo docker` vẫn có thể đang thao tác với rootful daemon? Cần xem thông tin nào để xác nhận rootless?
2. Khác nhau giữa rootless Docker, `userns-remap` và `USER 10001` trong Dockerfile ở điểm nào?
3. Vì sao cần `/etc/subuid`, `/etc/subgid` và `newuidmap`/`newgidmap`? Ý nghĩa của dải `deploy:231072:65536` là gì?
4. Vì sao `docker run -p 127.0.0.1:8080:80` có thể chạy trong khi publish thẳng host port `80` bị từ chối?
5. Với `CgroupDriver=none`, có thể khẳng định giới hạn RAM/CPU đã có hiệu lực chỉ vì `docker inspect` hiển thị giá trị yêu cầu không?
6. Một chương trình chạy UID 10001 trong rootless container không ghi được vào bind mount của host. Cần kiểm tra những ánh xạ và quyền nào?
7. Nếu đổi Docker context và không thấy các image cũ, vì sao không nên kết luận chúng đã bị xóa?
8. Rootless giảm quyền của daemon như thế nào, và vì sao vẫn phải bảo vệ Docker socket cùng các thư mục được mount?
9. Khi user service dừng sau logout, cơ chế systemd nào cần kiểm tra nếu muốn dịch vụ tiếp tục chạy?

### Các ý chính cần nắm

- **Rootless** là cách chạy **daemon và container** bằng quyền user thông thường nhờ user namespace; cần xác minh qua daemon đang kết nối.
- **Cài đặt** phụ thuộc user namespaces, subuid/subgid, công cụ ánh xạ ID và môi trường user service; một số bước chuẩn bị host cần quản trị viên.
- **Vận hành** phải kiểm chứng cổng publish, hiệu lực cgroups, storage driver, network và quyền volume trên **hệ thống đang dùng**.
- **Bảo mật** vẫn cần chạy ứng dụng với quyền tối thiểu, quản lý secrets, mount và socket, kiểm tra image và theo dõi tài nguyên.

Nắm rõ các điều kiện và giới hạn này giúp chọn đúng nơi chạy Docker rootless, thiết lập Docker CLI kết nối chính xác, và phát hiện sớm các vấn đề về mạng, tài nguyên hoặc quyền truy cập trước khi đưa ứng dụng vào môi trường triển khai.
