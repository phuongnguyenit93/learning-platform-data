# Kiểm tra quyền truy cập Docker và danh tính người thực thi

Khi làm việc với Docker Compose, việc chạy được lệnh `docker` chưa đủ để kết luận môi trường đã sẵn sàng. Docker CLI có thể tồn tại nhưng không kết nối được Docker daemon; người dùng trên máy có thể có quyền gọi Docker API nhưng tiến trình trong container lại không có quyền ghi vào thư mục được mount. Trước khi dựng một stack nhiều service, cần xác định **lệnh đang chạy dưới danh tính nào**, **CLI đang kết nối daemon nào** và **container thực thi với UID/GID hoặc tài khoản nào**.

Bài học thuộc chương **Cài đặt và môi trường** của module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu là xác nhận môi trường thực thi Docker Compose, phân biệt lỗi kết nối và lỗi phân quyền, đồng thời biết cách kiểm tra quyền truy cập trước khi chạy một stack có service, network, volume và dữ liệu bền vững.

## 1. Ba lớp cần phân biệt

```text
Người dùng trên máy (terminal/CI)
       │ chạy docker / docker compose
       ▼
Docker CLI + Compose plugin
       │ chọn context, endpoint, credentials
       ▼
Docker daemon (cục bộ hoặc từ xa)
       │ tạo network, volume và container
       ▼
Tiến trình trong container (USER, UID, GID)
       │ đọc/ghi dữ liệu trong filesystem hoặc bind mount
       ▼
Tệp và thư mục mà tiến trình được phép truy cập
```

| Lớp | Câu hỏi cần trả lời | Cách kiểm tra | Điểm dễ nhầm |
| --- | --- | --- | --- |
| **Host user** | Ai đang chạy lệnh từ terminal, IDE hoặc CI? | `id`, `whoami`, `whoami /user` | Tài khoản đăng nhập có thể khác tài khoản chạy job CI hoặc lệnh `sudo`. |
| **Docker CLI/daemon** | CLI đang gọi endpoint nào, có kết nối và được daemon chấp nhận không? | `docker context show`, `docker version`, `docker info`, `docker ps` | Có Compose plugin không chứng minh có quyền truy cập daemon. |
| **Container process** | Service trong container chạy với người dùng nào và có quyền với dữ liệu không? | `docker compose run ... id`, `docker compose exec ... id` | UID 0 trong container không đồng nghĩa luôn là root trên host; phụ thuộc rootless/user namespace và cách mount. |

Docker Compose V2 là plugin của Docker CLI. Các lệnh `docker compose ...` được gọi từ host rồi giao việc tạo service, network và volume cho Docker daemon đang được chọn. **Quyền kiểm soát Docker daemon rất nhạy cảm**: trong cấu hình Docker Engine rootful phổ biến trên Linux, quyền truy cập socket Docker thường cho phép đạt đặc quyền tương đương root của host.

## 2. Kiểm tra nhanh trước khi chạy stack

Trên Linux/macOS (terminal Bash, Zsh hoặc shell tương tự):

```bash
# Danh tính phiên terminal đang sử dụng
whoami
id

# Có Docker CLI và Compose V2 plugin hay không?
docker --version
docker compose version

# CLI đang chọn context nào, có endpoint nào được cấu hình?
docker context show
docker context ls

# Client có bắt tay được với Docker daemon không?
docker version
docker info

# Yêu cầu một thao tác chỉ đọc qua Docker API
docker ps
```

Trên Windows PowerShell:

```powershell
# Người dùng Windows và nhóm hiện tại
whoami
whoami /user
whoami /groups

# Docker CLI, plugin và daemon
docker --version
docker compose version
docker context show
docker context ls
docker version
docker info
docker ps
```

**Cách đọc kết quả:**

1. `docker --version` thành công chỉ xác nhận CLI đã được cài và có trong `PATH`.
2. `docker compose version` thành công chỉ xác nhận Compose V2 plugin sẵn sàng. Nếu thấy `docker: 'compose' is not a docker command` thì cần kiểm tra việc cài plugin và phiên bản Docker, chưa phải lỗi quyền daemon.
3. `docker context show` cho biết tên context được chọn; `docker context ls` hiển thị các context và endpoint đã khai báo. Context có thể trỏ đến Docker Desktop, socket Docker Engine trên Linux, daemon rootless hoặc host từ xa.
4. `docker version` thành công khi có cả thông tin **Client** và **Server**. Nếu chỉ thấy Client kèm lỗi kết nối Server, hãy kiểm tra endpoint, trạng thái daemon và quyền truy cập.
5. `docker info` và `docker ps` thành công là bằng chứng tài khoản hiện tại có thể gửi những yêu cầu này tới daemon đang chọn. Chúng chưa bảo đảm tài khoản có quyền ghi vào mọi bind mount, pull từ registry riêng hoặc khởi tạo mọi service của dự án.

Không cần tạo container ngay ở bước này. Việc `docker ps` trả về danh sách rỗng vẫn là kết quả hợp lệ nếu không báo lỗi.

### Context và biến môi trường có thể làm lệch kết quả

Docker CLI có thể lấy endpoint từ context đang chọn hoặc từ biến môi trường như `DOCKER_HOST` và `DOCKER_CONTEXT`. Khi `DOCKER_CONTEXT` được thiết lập, nó ưu tiên so với `DOCKER_HOST`; tùy chọn `--context` trên lệnh cũng có thể chỉ định đích rõ ràng. Vì vậy, hai terminal trên cùng máy có thể đang thao tác với hai daemon khác nhau.

Trên Linux/macOS:

```bash
printf 'DOCKER_HOST=%s\n' "${DOCKER_HOST:-<unset>}"
printf 'DOCKER_CONTEXT=%s\n' "${DOCKER_CONTEXT:-<unset>}"
docker context show
docker context ls
```

Trên PowerShell:

```powershell
Write-Output "DOCKER_HOST=$env:DOCKER_HOST"
Write-Output "DOCKER_CONTEXT=$env:DOCKER_CONTEXT"
docker context show
docker context ls
```

Nếu kết quả không đúng daemon dự kiến, kiểm tra các biến được kế thừa từ terminal, IDE, runner CI hoặc cấu hình Docker Desktop. Chỉ đổi context bằng `docker context use <ten-context>` khi đã xác minh đích; việc chuyển context có thể khiến các lệnh `up`, `down` hoặc `volume rm` tác động lên một daemon khác. Khi chia sẻ kết quả chẩn đoán, che tên máy nội bộ, địa chỉ từ xa, đường dẫn chứng chỉ và dữ liệu nhạy cảm.

## 3. Quyền truy cập Docker Engine trên Linux

### 3.1. Docker Engine rootful với Unix socket

Thiết lập Linux phổ biến sử dụng daemon rootful và socket `/var/run/docker.sock`. CLI cần quyền truy cập socket này, trực tiếp hoặc qua cơ chế cấp quyền được quản trị viên cấu hình.

```bash
id -un
id -nG
ls -l /var/run/docker.sock

# Chỉ áp dụng trên hệ thống dùng systemd và service tên docker
systemctl status docker --no-pager
```

Ví dụ đầu ra socket thường gặp:

```text
srw-rw---- 1 root docker ... /var/run/docker.sock
```

Trong ví dụ này, chủ sở hữu `root` và thành viên nhóm `docker` có quyền đọc/ghi socket theo permission bits. `id -nG` hiển thị nhóm **đang có hiệu lực trong phiên hiện tại**, hữu ích hơn việc chỉ xem nhóm đã khai báo trong cơ sở dữ liệu hệ thống. Có thể gặp ACL hoặc cấu hình socket khác, nên không kết luận chỉ từ tên nhóm.

Nếu daemon đang hoạt động nhưng `docker ps` báo `permission denied while trying to connect to the Docker daemon socket`, hãy xác minh quyền của chính phiên đang chạy. Khi chính sách của tổ chức cho phép, quản trị viên có thể cấp quyền qua nhóm `docker`; sau khi cấp, người dùng cần mở phiên đăng nhập mới hoặc làm mới nhóm rồi kiểm tra lại bằng `id -nG` và `docker ps`. Ví dụ thao tác do **quản trị viên phê duyệt**:

```bash
sudo usermod -aG docker <tai-khoan>
# Đăng xuất và đăng nhập lại, rồi kiểm tra:
id -nG
docker ps
```

Không dùng `chmod 666 /var/run/docker.sock` để xử lý nhanh lỗi: thao tác này có thể mở quyền điều khiển daemon cho mọi tài khoản cục bộ. Cũng không tự động thêm mọi người vào nhóm `docker`: với daemon rootful, đây là quyền tương đương đặc quyền quản trị máy. Nếu chính sách không cho cấp quyền đó, hãy dùng môi trường rootless hoặc endpoint đã được quản trị viên cấu hình phù hợp.

### 3.2. Docker rootless

Với Docker Engine rootless, daemon chạy dưới tài khoản thông thường, thường dùng socket dạng `/run/user/<uid>/docker.sock` và có thể có context `rootless`. Điều này thay đổi vị trí socket, UID mapping và phạm vi quyền trên host; không nên suy luận rằng socket `/var/run/docker.sock` phải tồn tại.

```bash
id -u
docker context ls
docker info --format '{{json .SecurityOptions}}'

# Khi hệ thống triển khai Docker rootless bằng systemd user service:
systemctl --user status docker --no-pager
```

Kiểm tra phần `SecurityOptions` để nhận diện `rootless` khi được daemon báo cáo. Nếu context hoặc biến `DOCKER_HOST` trỏ sai socket, lỗi có thể trông giống lỗi daemon chưa chạy. Việc dùng `sudo docker ...` thường đổi danh tính, biến môi trường và context của CLI; nó không phải cách khắc phục mặc định cho môi trường rootless.

## 4. Windows, macOS và môi trường CI

**Docker Desktop trên Windows/macOS:** Đảm bảo Docker Desktop đã khởi động và engine đang hoạt động trước khi thử `docker version`/`docker ps`. CLI trên host thường đi qua context do Docker Desktop quản lý; Docker daemon thực tế có thể chạy bên trong máy ảo hoặc môi trường WSL2. Vì thế, UID/GID và filesystem trong container Linux không đồng nhất với tài khoản Windows/macOS ngoài host.

Trên Windows, có thể dùng `whoami /groups` để xem nhóm đăng nhập hiện tại; tùy cấu hình và chính sách Docker Desktop, nhóm cục bộ `docker-users` liên quan đến một số thao tác đặc quyền. Nếu vừa thay đổi nhóm, cần đăng nhập lại để token đăng nhập được cập nhật. Không coi tư cách thành viên nhóm này là bằng chứng Docker daemon đang chạy; vẫn phải thử `docker version` và `docker ps`.

**WSL2:** Xác định rõ terminal đang gọi Docker Desktop tích hợp WSL hay Docker Engine cài riêng trong distro. `docker context ls`, `docker info` và biến môi trường Docker giúp nhận diện đích; không mặc định sửa socket Linux khi thực tế CLI đang kết nối Docker Desktop.

**CI/CD:** Job thường chạy bằng tài khoản dịch vụ, runner container hoặc máy ảo khác với tài khoản nhà phát triển. Đưa các lệnh không tiết lộ bí mật vào bước kiểm tra môi trường của job: `whoami`/`id`, `docker compose version`, `docker context show`, `docker version`, `docker ps`. Nếu CI dùng Docker-in-Docker, remote daemon hoặc bind mount Docker socket, cần kiểm tra endpoint, cấu hình TLS và quyền thực tế của job. Không tự suy ra quyền từ trạng thái thành công ở laptop cá nhân.

## 5. Thực hành với Docker Compose: ai thực sự chạy trong container?

Tạo một thư mục thực hành riêng và đặt tệp `compose.identity.yml` dưới đây vào đó:

```yaml
services:
  identity-check:
    image: alpine:3.20
    command:
      - sh
      - -c
      - |
        echo 'Danh tinh ben trong container:'
        id
        echo 'Thu muc lam viec:'
        pwd
```

Chạy từ thư mục chứa tệp:

```bash
# Phân tích cấu hình Compose; chưa cần kết nối daemon để tạo container
docker compose -f compose.identity.yml config --quiet

# Tạo một container ngắn hạn qua daemon đang chọn
docker compose -p identity-lab -f compose.identity.yml run --rm identity-check

# Dọn network/project tài nguyên của bài thực hành
docker compose -p identity-lab -f compose.identity.yml down
```

Trên PowerShell, ba lệnh `docker compose` này giữ nguyên cú pháp. Nếu image chưa có tại máy, Docker có thể cần kết nối registry để pull `alpine:3.20`. Vì vậy lỗi DNS, proxy hoặc xác thực registry khi pull image **khác** lỗi permission của Docker socket.

Trong image Alpine mặc định, lệnh `id` thường cho kết quả tương tự `uid=0(root) gid=0(root)`. Đây là danh tính mặc định **bên trong container**. Lệnh `whoami` hoặc `id` chạy trên host trước đó vẫn cho tài khoản trên host; hai kết quả độc lập.

### Đổi danh tính của service và kiểm tra bind mount (Linux)

Một lỗi thường gặp khi chạy Compose là service tạo tệp root-owned trong thư mục dự án qua bind mount. Để kiểm chứng, tạo sẵn thư mục `data` trên máy Linux bằng tài khoản đang phát triển:

```bash
mkdir -p data
printf 'HOST_UID=%s\nHOST_GID=%s\n' "$(id -u)" "$(id -g)"
```

Sau đó thay service trong `compose.identity.yml` bằng:

```yaml
services:
  identity-check:
    image: alpine:3.20
    user: "${HOST_UID}:${HOST_GID}"
    working_dir: /work
    volumes:
      - ./data:/work
    command:
      - sh
      - -c
      - |
        id
        touch identity-check.txt
        ls -ln identity-check.txt
```

Truyền UID/GID của phiên Linux vào Compose trước khi chạy (hai biến này chỉ áp dụng cho dòng lệnh tương ứng):

```bash
HOST_UID="$(id -u)" HOST_GID="$(id -g)" docker compose -f compose.identity.yml config --quiet
HOST_UID="$(id -u)" HOST_GID="$(id -g)" docker compose -p identity-lab -f compose.identity.yml run --rm identity-check
ls -ln data/identity-check.txt
HOST_UID="$(id -u)" HOST_GID="$(id -g)" docker compose -p identity-lab -f compose.identity.yml down
```

Kỳ vọng: `id` trong container cho UID/GID đã truyền, `touch` thành công và tệp dưới `data/` mang quyền sở hữu phù hợp trong cấu hình Docker Engine rootful Linux thông dụng. Nếu `touch` báo `Permission denied`, kiểm tra owner, mode, ACL của `data/`, cách mount, SELinux/AppArmor và việc Docker có sử dụng rootless hoặc user namespace remapping hay không. Trong những cấu hình này, ánh xạ UID trên host có thể khác kết quả nhìn từ container. Trên Docker Desktop Windows/macOS, cơ chế chia sẻ tệp của máy ảo cũng có thể làm kết quả owner khác Linux thuần.

Xóa tệp thử nghiệm bằng lệnh phù hợp với hệ điều hành nếu không cần giữ lại. Ví dụ trên Linux, từ thư mục thực hành: `rm -f data/identity-check.txt`.

**Vì sao dùng `user:`?** Thuộc tính `user` của Compose xác định danh tính tiến trình chính trong service. Điều này hữu ích với các service ghi log, cache, artifact hoặc dữ liệu vào bind mount. Tuy nhiên, giá trị UID/GID cần phù hợp mục tiêu deploy; không áp dụng máy móc UID của laptop vào tất cả môi trường production hoặc volume do daemon quản lý.

### Nếu container đã chạy

Với một service đã tồn tại trong dự án, có thể kiểm tra:

```bash
docker compose ps
docker compose exec <ten-service> id
```

`exec` yêu cầu container của service đang chạy; nếu service đã dừng hoặc chưa tạo, dùng `docker compose run --rm <ten-service> id` để chạy một container tạm theo cấu hình service. Lệnh `run` có thể phát sinh network, image pull, volume hoặc dependency theo Compose file, vì vậy phải hiểu cấu hình dự án trước khi dùng trên hệ thống đang vận hành.

## 6. Khoanh vùng lỗi theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `docker: command not found` hoặc CLI không được nhận diện | Chưa cài Docker CLI, `PATH` chưa đúng | Kiểm tra cách cài Docker CLI và mở terminal mới nếu vừa sửa `PATH`. |
| `docker: 'compose' is not a docker command` | Thiếu Compose V2 plugin hoặc cài chưa đúng | Xác minh `docker compose version`; cài plugin phù hợp môi trường. |
| `Cannot connect to the Docker daemon` | Daemon chưa chạy, context/endpoint sai hoặc không truy cập được | Kiểm tra `docker context show`, biến `DOCKER_HOST`/`DOCKER_CONTEXT`, trạng thái Docker Desktop/Engine và kết nối mạng nếu dùng host từ xa. |
| `permission denied ... docker.sock` | Tài khoản không có quyền với socket đang dùng | Kiểm tra `id -nG`, `ls -l` đúng socket, ACL và chính sách phân quyền; nhờ quản trị viên cấp quyền phù hợp. |
| `docker ps` thành công nhưng `docker compose up` lỗi | Pull image, registry, port, bind mount, network, volume hoặc cấu hình Compose | Chạy `docker compose config --quiet`, đọc dòng lỗi cụ thể và kiểm tra tài nguyên được yêu cầu. |
| `Permission denied` khi service ghi `/work` | Quyền trong container hoặc mapping bind mount không phù hợp | Kiểm tra `docker compose exec <service> id`, owner/permission thư mục host và `user:` trong service. |
| Local chạy được nhưng CI thất bại | Runner dùng identity, context hoặc daemon khác | In danh tính và thông tin Docker an toàn trong log CI; đối chiếu với môi trường local. |
| Lệnh tác động tới sai máy | Context/biến môi trường đã trỏ tới daemon khác | Dừng thao tác ghi, xác minh context và endpoint trước khi chạy lại. |

Thứ tự kiểm tra hữu ích khi gặp lỗi là: **CLI/Compose có tồn tại → daemon nào được chọn → client có kết nối được không → host user có quyền API không → service có quyền với tài nguyên bên trong không**. Cách này tránh xử lý lỗi mount bằng cách tăng quyền Docker daemon hoặc xử lý lỗi registry bằng cách sửa socket.

## 7. Checklist đạt yêu cầu trước khi vận hành stack

- [ ] Xác định đúng tài khoản/runner đang chạy lệnh Docker Compose.
- [ ] `docker --version` và `docker compose version` hoạt động.
- [ ] `docker context show`, `DOCKER_HOST` và `DOCKER_CONTEXT` trỏ đến daemon dự kiến.
- [ ] `docker version` hiển thị Server; `docker info` và `docker ps` không báo lỗi quyền hoặc kết nối.
- [ ] Biết daemon chạy rootful/rootless/remote hay trong Docker Desktop để đánh giá quyền và đường dẫn dữ liệu.
- [ ] File Compose hợp lệ theo `docker compose config --quiet` và đã kiểm tra biến nội suy cần thiết.
- [ ] Với service ghi dữ liệu, đã kiểm tra UID/GID hoặc user bên trong container và quyền thư mục/volume cần dùng.
- [ ] Không mở rộng quyền socket thiếu kiểm soát; không công khai secrets hay endpoint nhạy cảm trong log chẩn đoán.

**Tự kiểm tra kiến thức:** Nếu `docker compose version` chạy được nhưng `docker ps` báo lỗi socket, lỗi đang ở lớp nào? Nếu `docker ps` hoạt động nhưng ứng dụng không ghi được file vào `./data`, cần kiểm tra lớp nào tiếp theo? Đáp án lần lượt là **kết nối/quyền truy cập daemon** và **danh tính tiến trình container cùng quyền của mount**.

Khi các kiểm tra trên đều đạt, bạn có cơ sở tin cậy để chuyển sang khai báo và vận hành stack Docker Compose nhiều service, cấu hình network, volume, healthcheck và phụ thuộc service mà không nhầm lỗi môi trường với lỗi cấu hình ứng dụng.
