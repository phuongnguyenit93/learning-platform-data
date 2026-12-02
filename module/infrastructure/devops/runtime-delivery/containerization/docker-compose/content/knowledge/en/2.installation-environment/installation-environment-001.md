# Chuẩn bị Docker Engine hoặc Docker Desktop và kiểm tra daemon

> **Chương:** Cài đặt và môi trường  
> **Phạm vi:** Docker Compose — vận hành một ứng dụng nhiều container bằng service, network, volume, biến môi trường và healthcheck.

Một tệp `compose.yaml` hợp lệ vẫn không thể khởi chạy ứng dụng nếu máy chưa có Docker Engine đang hoạt động. Bài này hướng dẫn chọn phương án cài đặt phù hợp với hệ điều hành, thiết lập Docker Compose V2, kiểm tra kết nối đến Docker daemon và phân biệt lỗi cài đặt với lỗi mạng hoặc quyền truy cập. Đây là bước chuẩn bị trước khi dựng stack phát triển/kiểm thử tích hợp có thể tái tạo.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt Docker Engine, Docker daemon, Docker CLI, Docker Desktop và Docker Compose.
2. Chọn và chuẩn bị môi trường Docker trên Windows, macOS hoặc Linux.
3. Kiểm tra chính xác **client**, **Compose plugin**, **daemon** và khả năng chạy container.
4. Chẩn đoán những lỗi khởi động, quyền truy cập, context và tải image thường gặp.
5. Chạy một bài kiểm tra Compose nhỏ rồi dọn sạch tài nguyên vừa tạo.

**Yêu cầu đầu vào:** Có quyền cài phần mềm trên máy, kết nối Internet để tải bộ cài/image lần đầu, một terminal (PowerShell, Terminal hoặc Bash) và khả năng dùng `sudo` nếu cài Docker Engine trên Linux. Nếu dùng máy công ty, áp dụng chính sách phần mềm và quyền quản trị của tổ chức.

## 2. Hiểu các thành phần trước khi cài đặt

| Thành phần | Vai trò | Cách kiểm tra |
|---|---|---|
| **Docker Engine** | Nền tảng chạy container, cung cấp API và quản lý image, network, volume. | `docker version` phải hiển thị phần **Server**. |
| **Docker daemon** (`dockerd`) | Tiến trình phía server của Docker Engine, nhận yêu cầu và quản lý tài nguyên container. | `docker info` trả về thông tin **Server** thay vì lỗi kết nối. |
| **Docker CLI** (`docker`) | Chương trình dòng lệnh gửi yêu cầu đến Docker API. | `docker --version` chỉ xác nhận CLI đã cài. |
| **Docker Desktop** | Ứng dụng cho Windows/macOS (và một số bản Linux), đóng gói môi trường chạy Engine cùng công cụ tích hợp. | Desktop báo Engine đang chạy; `docker info` làm việc được. |
| **Docker Compose V2** | Plugin CLI đọc `compose.yaml`, phối hợp với Engine để tạo service, network, volume. | `docker compose version` xác nhận plugin; `docker compose ls` cần kết nối Engine. |

Sơ đồ luồng cơ bản:

```text
Terminal
  |
  +-- docker / docker compose  (client)
            |
            | Docker API qua Unix socket, named pipe hoặc endpoint cấu hình
            v
       Docker daemon (server)
            |
            +-- Containers
            +-- Networks
            +-- Volumes
            +-- Images
```

Trên **Linux với Docker Engine**, daemon thường chạy như dịch vụ hệ thống. Trên **Windows/macOS với Docker Desktop**, Linux containers chạy trong môi trường Linux do Desktop quản lý (thường dùng WSL 2 trên Windows). Vì vậy, lệnh `systemctl` dùng để quản lý Engine Linux **không phải** cách khởi động Docker Desktop trên Windows/macOS.

> **Phân biệt quan trọng:** `docker --version` và `docker compose version` có thể chạy thành công ngay cả khi daemon đang tắt. Muốn kết luận Docker sẵn sàng vận hành stack Compose, phải kiểm tra đường kết nối **Client → Server**.

## 3. Chọn cách cài đặt

| Môi trường | Phương án khuyến nghị cho bài thực hành | Điểm cần lưu ý |
|---|---|---|
| **Windows 10/11 được Docker Desktop hỗ trợ** | Docker Desktop với backend WSL 2; làm việc với **Linux containers**. | Bật virtualization, cài/cập nhật WSL 2 và chọn đúng chế độ Linux containers. |
| **macOS được Docker Desktop hỗ trợ** | Docker Desktop đúng kiến trúc Apple silicon/Intel. | Khởi chạy ứng dụng Docker Desktop và chờ Engine sẵn sàng. |
| **Ubuntu Linux cài trực tiếp** | Docker Engine từ repository chính thức, kèm `docker-compose-plugin`. | Kiểm tra systemd, quyền truy cập socket và khả năng chạy dịch vụ. |
| **Một bản Linux khác** | Làm theo tài liệu Engine chính thức cho đúng distribution. | Tên gói và lệnh quản lý dịch vụ có thể khác Ubuntu. |
| **WSL 2 trên Windows đã dùng Docker Desktop** | Bật tích hợp WSL cho distribution đang dùng. | Tránh cài thêm một daemon Linux riêng khi không chủ động thiết kế môi trường hai Engine. |

Kiểm tra [yêu cầu hệ thống của Docker Desktop](https://docs.docker.com/desktop/setup/install/) trước khi tải bộ cài, vì phiên bản hệ điều hành, CPU và tính năng ảo hóa được hỗ trợ có thể thay đổi.

## 4. Cài trên Windows với Docker Desktop và WSL 2

### Bước 1 — Kiểm tra WSL và virtualization

Mở **PowerShell** và chạy:

```powershell
wsl --status
wsl --list --verbose
```

- Với distribution Linux dùng làm môi trường phát triển, cột `VERSION` nên là `2`.
- Nếu WSL chưa được cài, xem hướng dẫn Microsoft về `wsl --install`; có thể cần bật virtualization trong BIOS/UEFI và khởi động lại.
- Khi WSL đã có nhưng phiên bản cũ, có thể cập nhật bằng `wsl --update`.
- Nếu cần chuyển một distribution sang WSL 2, dùng `wsl --set-version <TenDistro> 2` sau khi kiểm tra tên thật qua `wsl --list --verbose`.

Các thao tác cài WSL hoặc bật tính năng Windows có thể yêu cầu PowerShell chạy với quyền quản trị.

### Bước 2 — Cài và khởi động Docker Desktop

1. Tải bản phù hợp từ [Docker Desktop cho Windows](https://docs.docker.com/desktop/setup/install/windows-install/).
2. Trong quá trình cài, chọn backend **WSL 2** khi phù hợp với cấu hình máy.
3. Mở **Docker Desktop**, hoàn tất các màn hình thiết lập và chờ Docker Engine báo đang chạy.
4. Chọn **Linux containers** cho các ví dụ Compose trong khóa học.
5. Nếu chạy lệnh Docker **bên trong terminal WSL**, bật tích hợp cho distribution tại **Docker Desktop → Settings → Resources → WSL Integration** (vị trí giao diện có thể thay đổi theo phiên bản).

Mở terminal mới (PowerShell hoặc terminal WSL đã bật tích hợp) rồi kiểm tra:

```powershell
docker --version
docker compose version
docker version
```

Kỳ vọng: có phiên bản Docker CLI, Compose V2 và trong kết quả `docker version` có cả **Client** lẫn **Server**. Nếu chỉ thấy **Client** kèm lỗi kết nối, hãy kiểm tra Docker Desktop đã khởi chạy và chọn đúng context hay chưa.

## 5. Cài trên macOS với Docker Desktop

1. Xác định máy dùng **Apple silicon** hay **Intel**, rồi tải đúng bản từ [Docker Desktop cho Mac](https://docs.docker.com/desktop/setup/install/mac-install/).
2. Cài ứng dụng theo hướng dẫn của bộ cài và khởi chạy **Docker Desktop**.
3. Hoàn tất yêu cầu cấp quyền cần thiết, chờ Engine chạy.
4. Mở cửa sổ Terminal mới và chạy:

```bash
docker --version
docker compose version
docker version
docker info
```

Hai lệnh đầu kiểm tra chương trình phía client. Hai lệnh sau xác nhận Terminal giao tiếp được với daemon của Docker Desktop. Không dùng `sudo systemctl start docker` trên macOS; Docker Desktop tự quản lý môi trường Engine của ứng dụng.

## 6. Cài Docker Engine trên Ubuntu Linux

Các lệnh dưới đây áp dụng cho **Ubuntu có systemd**, chạy trực tiếp trong terminal Bash. Nếu bạn đang ở một máy chủ Debian/Fedora/RHEL hay môi trường Linux không dùng systemd, hãy theo [hướng dẫn Engine cho distribution tương ứng](https://docs.docker.com/engine/install/).

### Bước 1 — Kiểm tra và tránh xung đột gói

Xác định liệu máy đã có bản Docker chạy cho dự án khác hay chưa:

```bash
command -v docker || true
docker --version
sudo systemctl status docker
```

Một số lệnh có thể báo chưa tìm thấy Docker, điều đó bình thường trên máy mới. Nếu máy đã cài `docker.io`, Compose bản cũ hoặc các gói xung đột, xem danh sách gói cần xử lý trong tài liệu Ubuntu chính thức **trước khi thay đổi**; việc gỡ gói trên máy đang chạy workload có thể gây gián đoạn. Không tùy tiện xóa dữ liệu ở `/var/lib/docker`.

### Bước 2 — Thêm kho gói chính thức của Docker

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc

sudo tee /etc/apt/sources.list.d/docker.sources > /dev/null <<EOF
Types: deb
URIs: https://download.docker.com/linux/ubuntu
Suites: $(. /etc/os-release && echo "$VERSION_CODENAME")
Components: stable
Architectures: $(dpkg --print-architecture)
Signed-By: /etc/apt/keyrings/docker.asc
EOF
```

Với các bản Ubuntu có biến `UBUNTU_CODENAME`, Docker có thể dùng biến đó để xác định suite. Trên các bản dẫn xuất từ Ubuntu, tên mã suite của bản dẫn xuất có thể khác Ubuntu gốc: kiểm tra [tài liệu cài đặt Ubuntu mới nhất](https://docs.docker.com/engine/install/ubuntu/) trước khi sửa repository.

### Bước 3 — Cài Engine, CLI và Compose V2

```bash
sudo apt-get update
sudo apt-get install -y \
  docker-ce \
  docker-ce-cli \
  containerd.io \
  docker-buildx-plugin \
  docker-compose-plugin

sudo systemctl enable --now docker
sudo systemctl is-active docker
```

`systemctl is-active docker` dự kiến trả về `active`. Nếu dịch vụ không hoạt động, kiểm tra:

```bash
sudo systemctl status docker --no-pager
sudo journalctl -u docker --no-pager -n 50
```

Sau khi cài, xác nhận:

```bash
sudo docker version
sudo docker info
docker compose version
```

`sudo` trong hai lệnh đầu giúp phân biệt lỗi quyền socket với daemon chưa chạy. Nếu muốn gọi `docker` mà không dùng `sudo`, xem bước tiếp theo.

### Bước 4 — Quyền sử dụng Docker của tài khoản thường

Mặc định socket Docker Engine trên Linux có thể chỉ cho phép root hoặc nhóm `docker` truy cập. Trên máy phát triển **được phép cấp quyền quản trị Docker** cho tài khoản hiện tại, có thể chạy:

```bash
sudo usermod -aG docker "$USER"
```

Đăng xuất/đăng nhập lại hoặc chạy `newgrp docker` trong một shell mới, sau đó thử `docker info` **không có** `sudo`. **Thành viên nhóm `docker` có quyền rất cao, tương đương khả năng kiểm soát máy chủ**; trên máy dùng chung hoặc môi trường production, trao đổi với người quản trị thay vì tự cấp quyền. Rootless mode là lựa chọn khác, nhưng có cách thiết lập và quản lý daemon riêng.

## 7. Kiểm tra theo từng lớp: CLI → Compose → daemon → container

Thực hiện trong terminal nơi bạn dự định chạy dự án Compose:

```bash
docker --version
docker compose version
docker context show
docker context ls
docker version
docker info
docker run --rm hello-world
```

| Phép thử | Kết quả đạt | Nếu chưa đạt |
|---|---|---|
| `docker --version` | In phiên bản Docker CLI. | Cài Docker CLI/Desktop hoặc kiểm tra `PATH`. |
| `docker compose version` | In phiên bản **Docker Compose V2**. | Cài/cập nhật Compose plugin; dùng cú pháp `docker compose` với dấu cách. |
| `docker context show`, `docker context ls` | Thấy context hiện tại và các endpoint khả dụng. | Kiểm tra context đang trỏ đến daemon mong muốn. |
| `docker version` | Có cả vùng **Client** và **Server**. | Daemon chưa chạy, context sai hoặc không có quyền kết nối. |
| `docker info` | Có các trường thông tin **Server**, ví dụ số container và storage driver. | Xem thông báo lỗi kết nối/quyền truy cập. |
| `docker run --rm hello-world` | In thông báo bắt đầu bằng **“Hello from Docker!”** và container kết thúc. | Phân biệt lỗi kết nối daemon với lỗi tải image từ registry. |

**Cách diễn giải:** `docker version` có đủ Client/Server và `docker info` hoạt động chứng minh CLI liên lạc được với daemon tại endpoint hiện tại. Bài thử `hello-world` kiểm tra thêm việc lấy image (nếu chưa có), tạo/chạy container và dọn container sau khi thoát. Vì nó có thể cần mạng, lỗi `pull access denied`, DNS, proxy hoặc timeout khi tải image **không tự động có nghĩa daemon bị hỏng**.

### Docker context có ý nghĩa gì?

Context lưu thông tin endpoint mà CLI sẽ dùng. Một máy có thể có nhiều context (local Engine, Docker Desktop, daemon từ xa). `docker context show` chỉ tên context đang chọn; `docker context ls` hiển thị danh sách và dấu `*` ở context hiện hành.

Để đổi sang một context đã xác minh đúng mục tiêu:

```bash
docker context use TEN_CONTEXT
```

Thay `TEN_CONTEXT` bằng tên thật từ `docker context ls`. Sau khi đổi, chạy lại `docker info`. Nếu biến môi trường `DOCKER_HOST` hoặc `DOCKER_CONTEXT` được đặt, chúng cũng có thể ảnh hưởng endpoint được sử dụng; kiểm tra cấu hình shell trước khi kết luận context bị lỗi. Không đổi tùy tiện sang context production hoặc máy từ xa.

## 8. Bài thực hành: xác nhận Compose điều khiển được daemon

Tạo một thư mục thử nghiệm riêng, ví dụ `docker-compose-smoke`, rồi tạo tệp **`compose.yaml`** với nội dung:

```yaml
name: compose-installation-smoke

services:
  smoke:
    image: hello-world:latest
```

Trong thư mục chứa tệp, chạy:

```bash
docker compose config --quiet
docker compose up --exit-code-from smoke
docker compose down
```

Giải thích:

1. `docker compose config --quiet` kiểm tra cú pháp và mô hình cấu hình Compose; lệnh này **chưa xác nhận daemon hoạt động**.
2. `docker compose up --exit-code-from smoke` yêu cầu daemon tạo và chạy service `smoke`. Image `hello-world` in thông báo xác nhận rồi thoát mã `0`; tùy môi trường, Docker sẽ tải image nếu chưa có.
3. `docker compose down` dọn container và network do project thử nghiệm tạo. Image đã tải có thể vẫn nằm trong cache; không cần xóa để hoàn thành bài.

Nếu bài thử thất bại tại `config`, hãy sửa tệp YAML. Nếu `config` đạt nhưng `up` thất bại, hãy xem lỗi daemon/context/quyền hoặc network/registry tương ứng. Nếu daemon chạy được và `up` kết thúc mã `0`, môi trường đã sẵn sàng cho các ví dụ Compose phức tạp hơn với nhiều service, volume và healthcheck.

## 9. Xử lý sự cố theo triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Hướng kiểm tra/khắc phục |
|---|---|---|
| `docker: command not found` hoặc PowerShell không nhận lệnh | Chưa cài CLI hoặc terminal chưa cập nhật `PATH`. | Xác nhận bộ cài; mở terminal mới; kiểm tra đường dẫn thực thi. |
| `docker compose` không tồn tại | Chưa có Compose V2 plugin hoặc đang dùng bộ Docker cũ. | Desktop: cập nhật phiên bản; Ubuntu Engine: kiểm tra gói `docker-compose-plugin`. |
| `Cannot connect to the Docker daemon` | Daemon chưa chạy, endpoint/context không đúng. | Linux: `sudo systemctl status docker`; Desktop: mở ứng dụng và chờ Engine; kiểm tra `docker context ls`. |
| `permission denied` khi truy cập `/var/run/docker.sock` | Tài khoản Linux chưa được cấp quyền socket. | Thử `sudo docker info` để xác định nguyên nhân; cân nhắc cấp nhóm `docker` theo chính sách máy. |
| Docker chạy trong PowerShell nhưng lỗi trong WSL | Distribution WSL chưa bật tích hợp Docker Desktop hoặc đang trỏ tới Engine khác. | Kiểm tra `wsl --list --verbose` và mục **WSL Integration** trong Desktop. |
| Lệnh bị trỏ đến daemon không mong muốn | Context hoặc biến `DOCKER_HOST`/`DOCKER_CONTEXT` trỏ endpoint khác. | Kiểm tra context và biến môi trường của terminal đang dùng; chỉ đổi khi đã xác định endpoint đúng. |
| `docker info` thành công nhưng `hello-world` không tải được | Lỗi mạng, DNS, proxy, certificate, chặn registry hoặc giới hạn truy cập. | Kiểm tra kết nối đến Docker Hub/registry và cấu hình proxy của **daemon**; không vội cài lại Engine. |
| Image Linux không chạy như mong đợi trên Windows | Desktop đang ở chế độ Windows containers hoặc chọn sai nền tảng. | Chuyển sang Linux containers cho ví dụ trong bài. |
| Linux báo lỗi khi chạy `systemctl` | Máy không dùng systemd (một số container/WSL hoặc distro đặc biệt). | Dùng cơ chế quản lý daemon phù hợp môi trường; nếu ở WSL dùng Docker Desktop, kiểm tra tích hợp trước. |

### Quy trình chẩn đoán ngắn

```text
docker --version có chạy?
  |-- Không --> Kiểm tra cài đặt CLI / PATH.
  |
  +-- Có --> docker compose version có chạy?
                |-- Không --> Kiểm tra Compose V2 plugin.
                |
                +-- Có --> docker version có Server?
                              |-- Không --> Kiểm tra daemon, context, quyền.
                              |
                              +-- Có --> docker run --rm hello-world có thành công?
                                            |-- Không --> Đọc lỗi image/registry/runtime.
                                            +-- Có --> Thử docker compose up.
```

Để điều tra sâu trên máy Linux dùng systemd, xem log dịch vụ qua `journalctl -u docker`. Trên Docker Desktop, dùng mục **Troubleshoot/Diagnostics** của ứng dụng. Không công khai Docker API qua cổng TCP không mã hóa/chưa xác thực (đặc biệt `2375`) chỉ để “sửa” lỗi kết nối; cách đó có thể cấp quyền điều khiển máy chủ cho người ngoài.

## 10. Checklist hoàn thành

- [ ] Đã chọn đúng Docker Desktop hoặc Docker Engine cho môi trường.
- [ ] `docker --version` và `docker compose version` in phiên bản.
- [ ] `docker version` hiển thị cả **Client** và **Server**.
- [ ] `docker info` kết nối daemon thành công tại context dự định sử dụng.
- [ ] `docker run --rm hello-world` hoạt động, hoặc lỗi tải image đã được phân loại rõ.
- [ ] Bài thử `docker compose config` và `docker compose up` thành công; đã chạy `docker compose down`.
- [ ] Biết kiểm tra Docker Desktop hoặc dịch vụ Docker Linux khi daemon ngừng chạy.

**Tự kiểm tra hiểu biết**

1. Vì sao `docker compose version` chạy được nhưng `docker compose up` vẫn có thể báo không kết nối được daemon?
2. `docker context ls` giúp chẩn đoán loại lỗi nào khi bạn làm việc trên nhiều môi trường?
3. Tại sao lỗi tải `hello-world` từ registry không đủ để khẳng định Docker daemon chưa chạy?
4. Trên Ubuntu, vì sao cần cân nhắc quyền của nhóm `docker` trước khi thêm một user?

## Tài liệu tham khảo chính thức

- [Docker Engine — Install](https://docs.docker.com/engine/install/)
- [Docker Engine — Ubuntu](https://docs.docker.com/engine/install/ubuntu/)
- [Docker Desktop — Install](https://docs.docker.com/desktop/setup/install/)
- [Docker Desktop — Windows](https://docs.docker.com/desktop/setup/install/windows-install/)
- [Docker Desktop — macOS](https://docs.docker.com/desktop/setup/install/mac-install/)
- [Docker Compose — Install](https://docs.docker.com/compose/install/)
- [Docker Engine — Linux post-installation](https://docs.docker.com/engine/install/linux-postinstall/)
- [Docker — Contexts](https://docs.docker.com/engine/manage-resources/contexts/)

Các lệnh trong tài liệu dùng cú pháp **Compose V2**: `docker compose ...`. Khi nâng cấp Docker hoặc chuyển hệ điều hành, luôn đối chiếu yêu cầu hệ thống và lệnh cài đặt với tài liệu chính thức hiện hành.
