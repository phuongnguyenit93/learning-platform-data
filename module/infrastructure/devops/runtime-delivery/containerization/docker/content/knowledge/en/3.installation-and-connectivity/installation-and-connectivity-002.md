# Cài đặt Docker Engine trên Linux

## Mục tiêu bài học

Docker Engine là nền tảng chạy container trên Linux. Trong module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, việc cài đặt Engine là bước chuẩn bị để tìm hiểu kiến trúc daemon, image, container, mạng, volume, Dockerfile, BuildKit và Compose; các bước kiểm tra sau cài đặt còn tạo nền tảng cho thực hành kiểm soát tài nguyên, bảo mật chuỗi cung ứng và chẩn đoán sự cố triển khai.

Sau bài này, người học có thể:

1. Xác định bản phân phối Linux, kiến trúc CPU, trình quản lý gói và các điều kiện cần trước khi cài Docker.
2. Cài **Docker Engine từ kho chính thức của Docker** trên Ubuntu, Debian, Fedora hoặc Red Hat Enterprise Linux (RHEL).
3. Phân biệt Docker Engine, Docker CLI, `containerd`, Buildx và Compose plugin; kiểm chứng daemon và một container chạy thực tế.
4. Cấu hình cách khởi động với `systemd`, lựa chọn quyền truy cập Docker socket và nhận diện rủi ro khi thêm người dùng vào nhóm `docker`.
5. Xử lý những lỗi thường gặp về package, daemon, network, DNS, registry, firewall và môi trường Linux bị giới hạn quyền.

> **Phạm vi:** Lệnh trong bài dành cho máy Linux có quyền quản trị (`sudo`), dùng `systemd` và một bản phân phối được Docker hỗ trợ. Một số môi trường WSL, container lồng nhau, thiết bị nhúng hoặc hệ điều hành không dùng `systemd` cần quy trình riêng. Đọc lại yêu cầu hệ điều hành trên [Docker Engine installation](https://docs.docker.com/engine/install/) trước khi triển khai lên hệ thống thật.

## 1. Hiểu thứ sẽ được cài

Docker Engine không đơn thuần là lệnh `docker`. Một bộ cài tiêu chuẩn từ kho Docker thường gồm:

| Gói hoặc thành phần | Vai trò | Cách nhận biết |
| --- | --- | --- |
| `docker-ce` | Docker Engine, bao gồm Docker daemon (`dockerd`) và các thành phần hỗ trợ | `systemctl status docker` |
| `docker-ce-cli` | Docker CLI gửi yêu cầu đến daemon | `docker --version`, `docker version` |
| `containerd.io` | Container runtime hỗ trợ quản lý vòng đời container | `systemctl status containerd` |
| `docker-buildx-plugin` | `docker buildx` dùng BuildKit cho việc build image | `docker buildx version` |
| `docker-compose-plugin` | Compose V2, quản lý nhiều service từ `compose.yaml` | `docker compose version` |

Luồng chạy điển hình:

```mermaid
flowchart LR
    A["Người dùng<br/>docker CLI"] -->|"Docker API qua Unix socket"| B["dockerd<br/>Docker Engine"]
    B --> C["containerd"]
    C --> D["OCI runtime"]
    D --> E["Tiến trình container<br/>trên Linux kernel"]
    B --> F["Image, network, volume"]
    G["Registry<br/>Docker Hub / private"] <--> B
```

CLI và daemon có thể ở hai máy khác nhau, nhưng cài đặt cơ bản trong bài dùng cả hai trên **cùng một host**. Theo cấu hình Linux rootful thường gặp, CLI liên lạc với daemon qua Unix socket `/var/run/docker.sock` (tương đương đường dẫn `/run/docker.sock` trên nhiều hệ thống). Lệnh `docker --version` chỉ cho biết CLI hiện diện; muốn kết luận Engine hoạt động phải kiểm tra cả phía **Server**.

Phân biệt các lựa chọn cài đặt:

- **Docker Engine từ kho Docker (`docker-ce`)**: lựa chọn chính của bài vì có luồng cập nhật, Buildx và Compose plugin theo tài liệu nhà cung cấp.
- **Gói của bản phân phối (`docker.io` trên một số hệ)**: có thể được duy trì theo lịch của distro, nhưng phiên bản và cách đóng gói có thể khác. Không trộn tùy tiện các gói này với `docker-ce`.
- **Docker Desktop for Linux**: sản phẩm khác, dùng môi trường ảo hóa và bộ công cụ desktop; không phải yêu cầu để chạy Docker Engine trên máy chủ Linux.
- **Podman**: công cụ container khác; lệnh tương tự không chứng minh Docker daemon đã được cài.

Không nên chọn một bộ cài chỉ vì có lệnh `docker` trong `PATH`: cần biết CLI sẽ kết nối tới daemon nào, phiên bản nào và dữ liệu được lưu ở đâu.

## 2. Chuẩn bị và kiểm tra hệ thống

### 2.1. Kiểm tra distro, kiến trúc và systemd

Chạy trên chính máy Linux dự định cài Docker:

```bash
cat /etc/os-release
uname -m
uname -r
ps -p 1 -o comm=
command -v docker || true
command -v apt-get || command -v dnf || true
```

Diễn giải:

- `ID` và `VERSION_ID` trong `/etc/os-release` giúp chọn đúng tài liệu và repository. `VERSION_CODENAME`/`UBUNTU_CODENAME` dùng để tạo nguồn APT.
- `uname -m` thường trả `x86_64` hoặc `aarch64`. Chỉ chọn kiến trúc mà Docker phát hành gói cho distro/version của bạn.
- `ps -p 1 -o comm=` trả `systemd` trên những host được bài hướng dẫn. Nếu là `init`, `busybox` hoặc trình quản lý tiến trình khác, cách bật daemon sẽ khác.
- `command -v docker` có thể cho biết CLI cũ đã tồn tại; **không dùng kết quả này để bỏ qua kiểm tra xung đột gói**.

Kiểm tra quyền và khả năng truy cập mạng:

```bash
sudo -v
getent hosts download.docker.com
curl -I https://download.docker.com/
```

`curl -I` có thể trả HTTP 403/404 trên một endpoint mà không đồng nghĩa DNS hoặc TLS lỗi. Điều cần xác minh là tên miền phân giải được, có thể thiết lập kết nối HTTPS hợp lệ và repository tương ứng tải được metadata. Trong môi trường air-gapped phải chuẩn bị gói `.deb`/`.rpm` cùng dependency và image offline theo quy trình được phê duyệt.

Trước khi thay đổi một host đang dùng container, ghi lại:

```bash
sudo docker version
sudo docker info
sudo docker ps -a
sudo docker volume ls
```

Các lệnh có thể báo lỗi trên máy chưa cài Docker, đó là kết quả bình thường của bước khảo sát. Nếu host **đã có** Docker, cần xác định daemon nào đang chạy, package nào sở hữu file, container/volume quan trọng và kế hoạch backup hoặc thời gian bảo trì. Việc thay gói có thể làm dịch vụ gián đoạn.

### 2.2. Điều kiện cần và lỗi xung đột package

Ở distro hiện đại, Linux kernel và các tính năng namespaces, cgroups, overlay filesystem, network filtering cần được hỗ trợ bởi hệ điều hành/nhà cung cấp. Với VM hoặc môi trường container lồng nhau, host ngoài có thể không cho phép những tính năng đó dù có quyền root bên trong.

Các gói thường xung đột với bản chính thức:

- Ubuntu/Debian: `docker.io`, `docker-compose`, `docker-compose-v2`, `docker-doc`, `podman-docker`, và trong một số trường hợp `containerd`, `runc`.
- Fedora/RHEL: các gói Docker cũ hoặc gói tương thích CLI do distro cung cấp, tùy phiên bản.

Đầu tiên **liệt kê gói đã cài**:

```bash
# Ubuntu / Debian
dpkg -l | grep -E 'docker|containerd|runc|podman' || true

# Fedora / RHEL
rpm -qa | grep -E 'docker|containerd|runc|podman' || true
```

Nếu gói xung đột tồn tại, chỉ gỡ **những gói thực sự cần thay thế** sau khi đã xem phụ thuộc và dữ liệu đang được sử dụng. Ví dụ trên Ubuntu/Debian, khi xác nhận `docker.io` và `docker-compose` là gói cũ không còn cần giữ:

```bash
sudo apt-get remove docker.io docker-compose
```

Điều chỉnh danh sách theo máy thực tế; không chạy lệnh gỡ hàng loạt trên host production chưa kiểm tra. Gỡ gói thông thường không bảo đảm xóa hay sao lưu images, containers và volumes. Những thư mục dữ liệu mặc định như `/var/lib/docker` hay `/var/lib/containerd` cần được bảo toàn, kiểm kê và quản lý riêng.

## 3. Cài trên Ubuntu bằng kho APT chính thức

Áp dụng cho **Ubuntu được Docker hỗ trợ**. Tài liệu trực tiếp: [Install Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Hướng dẫn dùng định dạng nguồn APT `docker.sources` và khóa GPG trong `/etc/apt/keyrings`; tránh cách cũ `apt-key add`.

### Bước 1: Cài công cụ và khóa ký repository

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
```

Khóa GPG giúp APT xác minh chữ ký metadata repository. Việc tải qua HTTPS và dùng `Signed-By` giới hạn khóa xác thực cho nguồn Docker; đây không phải chứng nhận rằng mọi image tải sau này đều an toàn.

### Bước 2: Khai báo repository stable

```bash
sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt-get update
```

Vì ký hiệu `EOF` ở đây **không được đặt trong dấu nháy**, shell thay biểu thức `$(...)` bằng codename distro hiện tại trước khi ghi file. Ví dụ với Ubuntu 24.04, trường `Suites` phải phù hợp codename của bản phát hành đó. Khi sử dụng Ubuntu derivative, đừng giả định `VERSION_CODENAME` tự động khớp nguồn Ubuntu; kiểm tra bản Ubuntu nền và phạm vi hỗ trợ trước.

Đọc lại cấu hình:

```bash
cat /etc/apt/sources.list.d/docker.sources
apt-cache policy docker-ce
```

Trong đầu ra `apt-cache policy docker-ce`, candidate nên xuất phát từ nguồn `download.docker.com` dành cho bản Ubuntu phù hợp. Nếu xuất hiện lỗi `Release file` hoặc `does not have a Release file`, kiểm tra codename/kiến trúc/hỗ trợ trước khi tiếp tục.

### Bước 3: Cài Engine, CLI, Buildx và Compose

```bash
sudo apt-get install -y \
  docker-ce \
  docker-ce-cli \
  containerd.io \
  docker-buildx-plugin \
  docker-compose-plugin
```

Các gói được cài bằng APT giúp cập nhật và kiểm soát phiên bản theo cơ chế của hệ điều hành. Docker có thể tự khởi động daemon sau cài đặt trên Ubuntu, nhưng không nên giả định dịch vụ đang hoạt động nếu chưa kiểm tra.

### Bước 4: Khởi động và xác minh

```bash
sudo systemctl status docker --no-pager
sudo systemctl enable --now docker
sudo docker version
sudo docker run --rm hello-world
docker buildx version
docker compose version
```

Lệnh `enable --now` yêu cầu khởi động Docker hiện tại và bật tự khởi động cùng hệ thống; thực hiện theo chính sách của host. `hello-world` sẽ pull image thử nghiệm nếu chưa có và chạy một container in thông báo xác nhận rồi thoát. `--rm` xóa container thử sau khi thoát, không xóa image đã pull.

## 4. Cài trên Debian bằng kho APT chính thức

Debian có cùng trình quản lý gói APT nhưng **đường dẫn repository và codename khác Ubuntu**. Đọc thêm [Install Docker Engine on Debian](https://docs.docker.com/engine/install/debian/). Chỉ dùng hướng dẫn này với phiên bản Debian/kiến trúc được Docker hỗ trợ.

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/debian/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/debian
Suites: $(. /etc/os-release && echo "$VERSION_CODENAME")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF

sudo apt-get update
sudo apt-get install -y \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
sudo docker run --rm hello-world
```

Với Debian testing hoặc các distro bắt nguồn từ Debian, `VERSION_CODENAME` có thể không tương ứng một bản Debian mà kho Docker hỗ trợ. Cần thay bằng codename **của bản Debian nền đã xác định**, và hiểu rằng Docker không bảo đảm hỗ trợ chính thức mọi distro phái sinh. Không thay tùy tiện bằng `stable` nếu chưa hiểu hệ quả nâng cấp chéo phiên bản.

### So sánh nhanh Ubuntu và Debian

| Thành phần | Ubuntu | Debian |
| --- | --- | --- |
| Kho APT | `https://download.docker.com/linux/ubuntu` | `https://download.docker.com/linux/debian` |
| Khóa | `.../linux/ubuntu/gpg` | `.../linux/debian/gpg` |
| Trường `Suites` | `${UBUNTU_CODENAME:-$VERSION_CODENAME}` | `$VERSION_CODENAME` |
| Gói Docker | `docker-ce`, `docker-ce-cli`, `containerd.io`, Buildx/Compose plugins | Cùng tên gói |
| Quản lý dịch vụ | `systemd` trong cấu hình thông thường | `systemd` trong cấu hình thông thường |

Không trộn nguồn Ubuntu với Debian dù cả hai dùng `.deb`.

## 5. Cài trên Fedora và RHEL bằng DNF

Các distro RPM dùng `dnf`. Tùy phiên bản Fedora/RHEL, cú pháp bổ sung repository khác nhau, vì vậy phải chọn **một** nhánh phù hợp.

### 5.1. Fedora

Tài liệu: [Install Docker Engine on Fedora](https://docs.docker.com/engine/install/fedora/). Với Fedora dùng DNF phiên bản mới theo hướng dẫn hiện hành:

```bash
sudo dnf config-manager addrepo \
  --from-repofile https://download.docker.com/linux/fedora/docker-ce.repo

sudo dnf install -y \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin

sudo systemctl enable --now docker
sudo docker run --rm hello-world
```

Nếu `config-manager addrepo` không được nhận diện, kiểm tra phiên bản DNF và hướng dẫn Fedora tương ứng, thay vì tự đoán các cờ trong cấu hình hệ thống. Có thể kiểm tra nguồn được nhận:

```bash
sudo dnf repolist
sudo dnf list docker-ce --showduplicates
```

### 5.2. Red Hat Enterprise Linux (RHEL)

Tài liệu: [Install Docker Engine on RHEL](https://docs.docker.com/engine/install/rhel/). Hướng dẫn kho hiện hành cho RHEL sử dụng plugin quản lý repository và tùy chọn `--add-repo`:

```bash
sudo dnf -y install dnf-plugins-core
sudo dnf config-manager --add-repo \
  https://download.docker.com/linux/rhel/docker-ce.repo

sudo dnf install -y \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin

sudo systemctl enable --now docker
sudo docker run --rm hello-world
```

Trong quá trình DNF yêu cầu chấp nhận khóa, xác minh fingerprint Docker RPM được tài liệu công bố: `060A 61C5 1B55 8A7F 742B 77AA C52F EB6B 621E 9F35`; chỉ chấp nhận khi khớp. Với CentOS Stream, AlmaLinux, Rocky Linux hoặc Oracle Linux, mở **đúng trang cài đặt của distro đó** từ [danh sách nền tảng hỗ trợ](https://docs.docker.com/engine/install/) thay vì mặc định dùng kho RHEL cho mọi hệ RPM.

### 5.3. Điểm khác biệt thường gặp ở hệ RPM

Trên Fedora/RHEL, sau bước `dnf install`, Docker daemon thường **chưa được chạy tự động**. Cần `sudo systemctl enable --now docker` hoặc ít nhất `sudo systemctl start docker`. Một số host có SELinux, firewalld và quy tắc mạng sẵn có; phải giữ chính sách bảo mật vận hành và kiểm tra tương thích, không tắt toàn bộ firewall/SELinux chỉ để thử chạy container.

## 6. Kiểm tra việc cài đặt theo từng lớp

Trước khi kết luận Docker đã cài thành công, xác minh từ package đến ứng dụng:

```bash
# 1. Client có trong PATH
docker --version
docker buildx version
docker compose version

# 2. Daemon và runtime trên host systemd
sudo systemctl is-active docker
sudo systemctl status docker --no-pager
sudo systemctl status containerd --no-pager

# 3. CLI giao tiếp được với daemon
sudo docker version
sudo docker info

# 4. Registry, runtime, image và container
sudo docker run --rm hello-world

# 5. Kết quả trạng thái
sudo docker ps -a
sudo docker images
```

`docker version` thường có phần **Client** và **Server**. Chỉ thấy Client, còn Server báo lỗi kết nối, nghĩa là chưa kiểm chứng được Engine. `docker info` giúp nhận biết server version, storage driver, cgroup driver, logging driver, operating system và các tùy chọn bảo mật.

| Bằng chứng | Chứng minh được | Chưa chứng minh |
| --- | --- | --- |
| `docker --version` | CLI đã cài và có thể thực thi | Daemon hoạt động |
| `systemctl is-active docker` → `active` | Dịch vụ systemd báo đang chạy | Docker API và network hoạt động đúng |
| `docker version` có phần Server | CLI giao tiếp được daemon | Container có thể pull và chạy |
| `docker run --rm hello-world` thành công | Có thể lấy image và tạo tiến trình container thử nghiệm | Mọi image/port/network/volume đều hoạt động |
| `docker compose version` | Compose V2 plugin hiện diện | Một `compose.yaml` bất kỳ đã hợp lệ |
| `docker buildx version` | Buildx plugin hiện diện | Build multi-platform hoặc BuildKit builder được cấu hình đúng |

Nếu host không có Internet, pull `hello-world` có thể thất bại dù daemon vẫn chạy tốt. Cần phân biệt lỗi **kết nối registry** với lỗi **khởi tạo container** bằng `docker info`, log daemon và thử bằng một image có sẵn phù hợp.

## 7. Quản lý Docker daemon bằng systemd

Trên host Linux dùng systemd, các lệnh thường gặp:

```bash
sudo systemctl status docker --no-pager
sudo systemctl start docker
sudo systemctl stop docker
sudo systemctl restart docker
sudo systemctl enable docker
sudo systemctl disable docker
sudo journalctl -u docker -b --no-pager -n 100
sudo journalctl -u containerd -b --no-pager -n 100
```

- `start` khởi động dịch vụ ngay; `enable` cấu hình cho các lần boot tương lai.
- `stop` dừng daemon và có thể ảnh hưởng workload đang chạy; ứng xử container còn phụ thuộc cấu hình Engine và runtime.
- `restart` có thể làm gián đoạn dịch vụ, đặc biệt nếu container không có cơ chế phục hồi/điều phối phù hợp.
- `journalctl -u docker -b` lọc log từ lần khởi động hệ điều hành hiện tại, thường là đầu mối chẩn đoán khi daemon không start.

Trên nhiều bản Debian/Ubuntu, Docker đã được enable khi cài. Trong production, nên kiểm tra đơn vị systemd hiện có, trạng thái khởi động và chính sách rolling update trước khi sửa.

### Cấu hình daemon.json ở mức nhập môn

Docker Engine rootful trên Linux thường đọc cấu hình từ `/etc/docker/daemon.json`. Ví dụ một host độc lập muốn giới hạn việc log tăng không kiểm soát có thể chọn logging driver `local`:

```json
{
  "log-driver": "local"
}
```

Driver `local` có cơ chế luân chuyển log mặc định. Cấu hình này là **mẫu nội dung** của `daemon.json`, không phải lệnh tạo file; nếu đã có file phải hợp nhất đúng JSON, tránh ghi đè các giá trị trước đó. Trước khi restart daemon, kiểm tra cấu hình theo phiên bản đang dùng:

```bash
sudo dockerd --validate --config-file=/etc/docker/daemon.json
sudo systemctl restart docker
sudo docker info --format '{{.LoggingDriver}}'
```

Chạy `restart` chỉ trong thời điểm được phép gián đoạn. Việc thay default logging driver thường áp dụng cho container **được tạo mới**, không tự đổi cơ chế lưu log của mọi container cũ. Nếu `daemon.json` đồng thời đặt cùng tùy chọn đã khai báo trong cờ khởi động của service, daemon có thể từ chối start; đọc log để điều chỉnh.

## 8. Quyền truy cập Docker socket và bảo mật sau cài

### 8.1. Vì sao ban đầu cần `sudo docker`?

Ở cấu hình Docker Engine rootful, `dockerd` thường có quyền cao và Unix socket do `root` quản lý. Tài khoản thông thường không có quyền kết nối socket sẽ gặp lỗi:

```text
permission denied while trying to connect to the Docker daemon socket
```

Cách đơn giản và dễ kiểm soát là chạy lệnh quản trị bằng `sudo docker ...`. Trên máy phát triển cá nhân, có thể thêm tài khoản được tin cậy vào nhóm `docker`:

```bash
sudo groupadd --force docker
sudo usermod -aG docker "$USER"
```

Sau đó **đăng xuất hoàn toàn và đăng nhập lại** (hoặc dùng `newgrp docker` cho shell mới) rồi kiểm tra:

```bash
id -nG
docker run --rm hello-world
```

**Cảnh báo quyền hạn:** Thành viên nhóm `docker` có thể điều khiển daemon rootful, bao gồm yêu cầu tạo container có mount tới dữ liệu host; vì vậy nhóm `docker` thực tế trao quyền tương đương quyền root ở nhiều kịch bản. Không tự động thêm mọi developer, job CI hoặc service account vào nhóm này. Với máy nhiều người dùng hoặc workload không đáng tin cậy, cân nhắc kiểm soát socket nghiêm ngặt, Rootless mode hoặc cô lập VM.

Không dùng `chmod 666 /var/run/docker.sock` để chữa lỗi permission: thao tác đó mở quyền điều khiển Docker daemon cho tất cả user trên host.

### 8.2. Rootless mode là một lựa chọn riêng

Rootless mode chạy Docker daemon và container trong ngữ cảnh user không đặc quyền, giảm rủi ro từ daemon rootful. Nó cần điều kiện riêng như `newuidmap`, `newgidmap`, dải subordinate UID/GID trong `/etc/subuid`, `/etc/subgid` và cơ chế user namespaces của kernel. Trên cài đặt package phù hợp, công cụ cấu hình có thể là:

```bash
dockerd-rootless-setuptool.sh install
systemctl --user status docker
docker context ls
docker info
```

Các lệnh trên là phác thảo cho **môi trường rootless được chuẩn bị riêng**, không áp dụng máy móc lên host đang chạy rootful. Khi rootless, socket và data directory thường nằm dưới không gian người dùng, cgroup/network có các điều kiện và giới hạn khác. Xem [Rootless mode](https://docs.docker.com/engine/security/rootless/) trước khi triển khai, và kiểm tra CLI đang dùng context nào để tránh vô tình quản lý nhầm daemon.

### 8.3. Không mở Docker API ra Internet tùy tiện

Unix socket thường chỉ sẵn có cục bộ. Không cấu hình Docker daemon lắng nghe TCP không mã hóa/không xác thực như `tcp://0.0.0.0:2375` trên host có mạng ngoài; quyền điều khiển Engine tương đương quyền nhạy cảm trên host. Nếu cần quản lý từ xa, ưu tiên Docker context qua SSH hoặc cấu hình TLS đúng cách và giới hạn mạng/định danh, thay vì mở cổng daemon công khai.

```bash
docker context ls
docker context show
echo "${DOCKER_HOST:-<chua-dat>}"
```

Một `DOCKER_HOST` tồn dư hoặc context trỏ tới remote có thể làm `docker ps` thao tác **trên host khác** với máy bạn đang dùng. Trước mọi lệnh có tác động, xác định rõ daemon đích.

## 9. Kiểm tra kết nối registry, DNS và port publishing

Docker Engine cần kết nối registry để pull image chưa có cục bộ. Đường đi cơ bản:

```mermaid
flowchart LR
    A["docker pull nginx:alpine"] --> B["dockerd"]
    B --> C["DNS + HTTPS/TLS"]
    C --> D["Registry"]
    D --> E["Image layers trên host"]
    E --> F["docker run"]
    F --> G["Container trong Docker network"]
```

Có ba luồng mạng nên phân biệt:

1. **Host/daemon → registry:** DNS, proxy, CA trust, firewall outbound.
2. **Container → mạng:** DNS container, bridge networking, NAT/forwarding, mạng riêng của Compose.
3. **Client → container qua port:** Docker publish cổng từ host đến container và áp dụng quy tắc firewall tương ứng.

Ví dụ xác minh cơ bản khi có Internet và không có service khác chiếm cổng 18080:

```bash
sudo docker pull nginx:alpine
sudo docker run -d --rm \
  --name nginx-connect-check \
  -p 127.0.0.1:18080:80 \
  nginx:alpine

curl -I http://127.0.0.1:18080/
sudo docker logs nginx-connect-check
sudo docker port nginx-connect-check
sudo docker stop nginx-connect-check
```

Kết quả HTTP từ Nginx chứng minh daemon đã chạy container, network namespace và port mapping đáp ứng bài thử. Ràng buộc `127.0.0.1` nhằm giới hạn truy cập trên loopback của host trong trường hợp điển hình; không dùng `-p 18080:80` nếu không có lý do công bố service lên các interface khác.

Docker cấu hình quy tắc mạng với firewall backend của Engine. Theo thiết lập và phiên bản, các quy tắc này có thể tương tác bất ngờ với UFW, firewalld, iptables/nftables và chính sách NAT. Đặc biệt, port đã publish có thể đi qua đường xử lý firewall khác với cổng dịch vụ trên host; **không chỉ dựa vào `ufw status`** để kết luận container đã bị chặn. Docker Engine 29 có backend nftables nhưng tài liệu ghi nhận các điều kiện/tính năng riêng; kiểm tra [Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/) và [Docker with nftables](https://docs.docker.com/engine/network/firewall-nftables/) khi cần thay backend. Không tắt firewall hoặc đặt mặc định `iptables=false` chỉ để làm kiểm tra thành công.

### 9.1. Proxy doanh nghiệp

Nếu host phải đi qua HTTP/HTTPS proxy, biến `HTTP_PROXY` trên terminal của người dùng không nhất thiết được Docker daemon `systemd` kế thừa. Có thể đặt proxy trong cấu hình daemon hoặc systemd drop-in theo [Daemon proxy configuration](https://docs.docker.com/engine/daemon/proxy/). Ví dụ **mẫu** systemd drop-in `/etc/systemd/system/docker.service.d/http-proxy.conf`:

```ini
[Service]
Environment="HTTP_PROXY=http://proxy.example.com:3128"
Environment="HTTPS_PROXY=http://proxy.example.com:3128"
Environment="NO_PROXY=localhost,127.0.0.1,.internal.example.com"
```

Thay hostname bằng proxy thực tế; không ghi mật khẩu proxy trực tiếp trong tài liệu công khai. Sau khi người vận hành tạo/sửa drop-in hợp lệ, sử dụng:

```bash
sudo systemctl daemon-reload
sudo systemctl restart docker
sudo systemctl show --property=Environment docker
```

Nếu `docker pull` lỗi TLS do doanh nghiệp dùng CA nội bộ, quản lý chứng chỉ tin cậy theo quy trình tổ chức. Tránh tắt kiểm tra TLS hoặc mặc định cấu hình `insecure-registries` để bỏ qua lỗi.

## 10. Cập nhật phiên bản và quản lý vòng đời

Khi sử dụng kho chính thức, nên cập nhật thông qua APT/DNF để giữ nhất quán bộ gói:

```bash
# Ubuntu / Debian: kiểm tra ứng viên trước khi cập nhật
apt-cache policy docker-ce
apt list --all-versions docker-ce

# Fedora / RHEL: kiểm tra phiên bản có sẵn
sudo dnf list docker-ce --showduplicates
```

Khi quyết định nâng cấp theo quy trình bảo trì:

```bash
# Chỉ trên Ubuntu / Debian
sudo apt-get update
sudo apt-get install \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

```bash
# Chỉ trên Fedora / RHEL
sudo dnf upgrade \
  docker-ce docker-ce-cli containerd.io \
  docker-buildx-plugin docker-compose-plugin
```

Lựa chọn một phiên bản cụ thể cần lấy đúng **version string của distro** từ `apt list --all-versions docker-ce` hoặc `dnf list docker-ce --showduplicates`, sau đó pin gói Engine và CLI ở phiên bản tương thích. Không copy chuỗi phiên bản từ bài hướng dẫn cũ vì nó có thể không còn trong repository.

Với host production, bản nâng cấp có thể thay đổi API, network, storage driver hoặc hành vi container runtime. Cần đọc release notes, có backup/snapshot thích hợp, thử trên staging và chuẩn bị đường rollback. Việc hạ gói không phải lúc nào cũng hoàn nguyên dữ liệu/metadata mà daemon mới đã ghi.

### Gỡ Docker Engine khác xóa dữ liệu Docker

`apt remove`/`apt purge` hoặc `dnf remove` có thể gỡ package, nhưng không nên hiểu đó là một thao tác xóa sạch images, containers và volumes. Tách ba khái niệm:

- **Gỡ phần mềm:** loại package và có thể tắt dịch vụ.
- **Dọn artifact:** xóa images, container, cache và network không còn dùng, chỉ khi đã đánh giá tác động.
- **Xóa dữ liệu:** loại volume và thư mục lưu trữ thực tế; có thể không thể khôi phục nếu không có backup.

Trước khi gỡ, lập danh sách dữ liệu và các tiến trình phụ thuộc; dùng [hướng dẫn uninstall của distro](https://docs.docker.com/engine/install/) thay vì thực hiện lệnh xóa đệ quy trên thư mục Docker. Trong phạm vi bài học, không cần xóa `/var/lib/docker` để chứng minh cài đặt đúng.

## 11. Bảng chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân thường gặp | Hướng điều tra |
| --- | --- | --- |
| `docker: command not found` | Chưa cài CLI, PATH không đúng, lệnh chạy ở host khác | Kiểm tra `command -v docker`, package `docker-ce-cli`, phiên làm việc |
| `Cannot connect to the Docker daemon` | Daemon chưa chạy, socket không có, Docker context/`DOCKER_HOST` sai | `systemctl status docker`, `journalctl -u docker`, `docker context ls` |
| `permission denied ... docker.sock` | User thiếu quyền kết nối socket | `sudo docker info`; xem xét `sudo`, nhóm `docker` hoặc rootless |
| `Unable to locate package docker-ce` | Repository chưa thêm, `apt update` lỗi, distro/codename không được hỗ trợ | Kiểm tra `docker.sources`, `apt-cache policy`, URL và codename |
| `NO_PUBKEY`, `GPG error` | Keyring sai, quyền đọc thiếu, cấu hình `Signed-By` trỏ sai | Kiểm tra `/etc/apt/keyrings/docker.asc`, quyền file và URL khóa chính thức |
| DNF báo conflict package | Gói Docker cũ hoặc các runtime/package thay thế | `rpm -qa`, thông báo dependency; lên kế hoạch gỡ đúng gói |
| `failed to start daemon` | Cấu hình daemon sai, xung đột cờ, runtime/network/storage không khởi tạo được | `sudo journalctl -u docker -b -n 100`, xác minh `daemon.json` |
| `lookup ... no such host` khi pull | DNS host hoặc môi trường proxy sai | `getent hosts`, kiểm tra DNS/proxy của daemon |
| `TLS handshake timeout`/`x509` | Proxy, thời gian host, CA trust hoặc chặn kết nối | Kiểm tra đồng hồ, HTTPS proxy, chuỗi chứng chỉ |
| `toomanyrequests` khi pull | Registry rate limit | Kiểm tra chính sách registry, dùng đăng nhập hợp lệ hoặc registry mirror được quản lý |
| `iptables ... failed` | Thiếu công cụ/kernel feature, xung đột firewall backend | Log Docker, gói iptables/nft, chính sách forwarding, tài liệu distro |
| `address already in use` khi publish port | Cổng trên host đã có tiến trình hoặc container chiếm | `ss -ltnp`, `docker ps`, đổi cổng hoặc dừng đúng service |
| `no space left on device` | Đĩa/inode hết, log hoặc image cache tăng | `df -h`, `df -i`, `docker system df`; tránh xóa nhầm volume |
| `operation not permitted` trong VM/container lồng nhau | Thiếu capability, user namespace, overlay mount, seccomp | Kiểm tra giới hạn của host ngoài; cân nhắc VM Linux riêng |

Ví dụ quy trình phân loại lỗi khi `docker run hello-world` thất bại:

```mermaid
flowchart TD
    A["docker run thất bại"] --> B{"docker version có Server?"}
    B -- "Không" --> C["Kiểm tra daemon, socket, context"]
    B -- "Có" --> D{"docker pull hello-world được?"}
    D -- "Không" --> E["Kiểm tra DNS, proxy, TLS, registry"]
    D -- "Có" --> F["Kiểm tra container runtime, cgroup, storage, network"]
    C --> G["Đọc journalctl -u docker"]
    E --> H["Đọc lỗi pull và cấu hình proxy"]
    F --> I["docker info + journalctl + kernel/host"]
```

Nếu `docker info` thành công nhưng `hello-world` không chạy, không nên cài lại package ngay. Giữ thông báo lỗi gốc, kiểm tra giai đoạn lỗi (pull image, tạo container, khởi chạy runtime hay mạng) và sửa đúng thành phần.

## 12. Bài thực hành xác minh một lần cài mới

**Bối cảnh:** Một VM Ubuntu hoặc Debian mới, có `sudo`, có Internet, Docker chưa được cài. Mục tiêu là cài Engine, xác minh ba tầng CLI/daemon/container rồi thử một cổng HTTP chỉ truy cập từ host.

**Các bước:**

1. Ghi nhận `ID`, `VERSION_ID`, CPU architecture, PID 1 và các gói Docker có trước; chọn nhánh Ubuntu **hoặc** Debian.
2. Cấu hình nguồn package và cài đúng năm gói `docker-ce`, `docker-ce-cli`, `containerd.io`, `docker-buildx-plugin`, `docker-compose-plugin`.
3. Kiểm tra `systemctl is-active docker`, `docker version` (Client và Server), `docker buildx version`, `docker compose version`.
4. Chạy `sudo docker run --rm hello-world`; ghi lại xem image đã có sẵn hay được tải từ registry.
5. Khởi chạy Nginx bằng `-p 127.0.0.1:18080:80`, dùng `curl -I` kiểm tra HTTP rồi dừng container thử.
6. Đọc `docker info` để ghi nhận storage driver, cgroup driver, logging driver và security options.
7. Đăng nhập bằng user thông thường, thử `docker ps` **không dùng `sudo`**; ghi nhận quyền socket và đề xuất chính sách `sudo`/group/rootless phù hợp.

Mẫu bảng ghi bằng chứng:

| Kiểm tra | Kết quả quan sát | Tiêu chí đạt |
| --- | --- | --- |
| Distro, kiến trúc | Ghi lại từ `/etc/os-release`, `uname -m` | Đúng phiên bản được hỗ trợ |
| Docker package | Phiên bản và nguồn package | Gói chính thức cùng repository |
| Daemon | Trạng thái systemd, Server của `docker version` | Server phản hồi |
| Buildx / Compose | Phiên bản của hai plugin | CLI nhận hai subcommand |
| `hello-world` | Exit code, thông báo | Tạo và chạy container thành công |
| Kiểm tra HTTP | HTTP response ở `127.0.0.1:18080` | Port mapping hoạt động |
| Quyền truy cập | Kết quả `sudo docker ps` và `docker ps` | Hiểu đúng mô hình quyền |

**Câu hỏi phân tích:**

1. Vì sao `docker --version` thành công trong khi `docker ps` có thể báo `Cannot connect to the Docker daemon`?
2. Tại sao Ubuntu và Debian dùng cùng APT nhưng không được dùng chung một URL repository?
3. Điều gì xảy ra nếu thêm tài khoản CI vào nhóm `docker` trên máy chủ chứa dữ liệu quan trọng?
4. Khi `docker run hello-world` lỗi DNS, bằng chứng nào phân biệt lỗi Docker Engine với lỗi outbound network?
5. Vì sao cài Engine và chạy Nginx thành công chưa chứng minh được ứng dụng có backup, HA, bảo mật image hay quản lý tài nguyên đúng?

## 13. Các nguyên tắc cần ghi nhớ

| Quyết định | Nguyên tắc |
| --- | --- |
| Chọn phương thức cài | Ưu tiên repository Docker chính thức, đúng distro và kiến trúc |
| Quản lý phiên bản | Cập nhật bằng package manager và kiểm tra compatibility/release notes |
| Xác minh thành công | Cần bằng chứng từ CLI, daemon, runtime và một container thực tế |
| Truy cập Docker | Docker socket là tài nguyên đặc quyền; cấp quyền theo mức tin cậy |
| Mạng và firewall | Đánh giá riêng đường ra registry, mạng của container và cổng publish |
| Ổn định vận hành | Quan sát log daemon, giới hạn log và thiết kế backup/khôi phục |
| Lỗi cài đặt | Đọc log và phân loại giai đoạn lỗi trước khi thay đổi lớn |

Cài Docker Engine chỉ là bước đầu của năng lực vận hành container. Sau khi daemon và network đã được xác minh, các chủ đề tiếp theo về Dockerfile, BuildKit, Compose, volume, resource limits và supply chain security sẽ sử dụng đúng môi trường này để minh họa quá trình đóng gói và triển khai ứng dụng.

## Tài liệu tham khảo

- [Docker Docs — Install Docker Engine](https://docs.docker.com/engine/install/): các distro, kiến trúc và phương thức được hỗ trợ.
- [Docker Docs — Ubuntu](https://docs.docker.com/engine/install/ubuntu/) và [Debian](https://docs.docker.com/engine/install/debian/): cấu hình APT `docker.sources`, khóa GPG, gói cài và kiểm tra.
- [Docker Docs — Fedora](https://docs.docker.com/engine/install/fedora/) và [RHEL](https://docs.docker.com/engine/install/rhel/): kho RPM/DNF và systemd.
- [Docker Docs — Linux post-installation](https://docs.docker.com/engine/install/linux-postinstall/): Docker group, tự khởi động và logging.
- [Docker Docs — Start the daemon](https://docs.docker.com/engine/daemon/start/) và [Configure daemon](https://docs.docker.com/engine/daemon/): vận hành `dockerd` bằng systemd và cấu hình JSON.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): mô hình cài và quản lý daemon không có quyền root.
- [Docker Docs — Daemon proxy](https://docs.docker.com/engine/daemon/proxy/) và [Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): kết nối mạng và bảo vệ đường truyền.
- [Docker Docs — Configure logging drivers](https://docs.docker.com/engine/logging/configure/): quản lý log để tránh đầy đĩa.
