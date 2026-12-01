# CLI không kết nối được daemon hoặc bị từ chối quyền socket

Bạn vừa cài Docker, mở terminal và chạy:

~~~bash
docker ps
~~~

Nhưng thay vì danh sách container, Docker CLI trả lỗi tương tự:

~~~text
Cannot connect to the Docker daemon at unix:///var/run/docker.sock.
Is the docker daemon running?
~~~

Hoặc:

~~~text
permission denied while trying to connect to the Docker daemon socket
at unix:///var/run/docker.sock
~~~

Hai lỗi này **không có cùng cách khắc phục**. Trường hợp thứ nhất có thể là daemon chưa chạy, Docker CLI đang trỏ sai endpoint hoặc không thể truy cập transport. Trường hợp thứ hai thường liên quan tới **quyền truy cập Unix socket**, nhưng vẫn cần xem đường dẫn, user/group, ACL, SELinux/AppArmor và phiên làm việc.

Trong mô hình Docker, **`docker` là client** gửi yêu cầu tới **`dockerd` (Docker Engine daemon)**. Client và daemon không nhất thiết ở cùng một máy: endpoint có thể là Unix socket, Windows named pipe, SSH hoặc TCP/TLS. Vì vậy, một lệnh Docker lỗi **không tự chứng minh daemon đã chết**.

Bài thuộc chương **Sự cố và chẩn đoán**, module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Cách tiếp cận dùng bằng chứng, từ cấu hình client đến hệ điều hành host, giúp vận hành Docker Engine, Docker Compose/Buildx và CI/CD mà không vì muốn chạy một lệnh thành công rồi vô tình cấp quyền root hoặc mở Docker API ra mạng.

## 1. Mục tiêu và nguyên tắc an toàn

Sau bài học, người học có thể:

1. Phân biệt lỗi **không cài CLI**, **CLI trỏ sai daemon**, **daemon không chạy**, **transport không đến được**, **socket permission denied** và **lỗi phía daemon**.
2. Dùng `docker context show/ls/inspect`, `docker version`, `docker info`, `docker ps` để khoanh vùng vấn đề.
3. Hiểu vai trò `DOCKER_HOST`, `DOCKER_CONTEXT`, `DOCKER_CONFIG`, TLS variables và `--context`/`-H`.
4. Đọc Unix socket permissions, owner/group, session groups và các ACL/LSM controls có thể ảnh hưởng.
5. Kiểm tra `docker.service` và `docker.socket` trên hệ thống dùng systemd mà không restart dịch vụ theo phản xạ.
6. Phân biệt **rootful Docker Engine** và **rootless Docker**, đặc biệt đường dẫn socket và user systemd service.
7. Chẩn đoán Docker Desktop, WSL integration, Windows named pipes và remote SSH/TLS endpoint.
8. Tôn trọng mức đặc quyền của Docker socket và nhận ra vì sao `chmod 666`, `--privileged` hoặc mở TCP `2375` là những cách sửa không an toàn.
9. Xây dựng quy trình xử lý sự cố có **bằng chứng trước/sau**, mức tác động tối thiểu và điều kiện escalation rõ ràng.

**Ràng buộc thực hành:** phần lớn lệnh dưới đây là **read-only**. Lệnh thay group membership, khởi động/restart daemon, sửa cấu hình hoặc nâng quyền được tách riêng và chỉ dùng khi được quản trị viên cho phép. **Không thử đổi quyền Docker socket trên host production/shared**.

## 2. Hiểu đường đi của một lệnh Docker

~~~mermaid
flowchart LR
    TERM["Terminal / CI / IDE"] --> CLI["Docker CLI<br/>docker ps"]
    CLI --> CONFIG["Context + env + flags<br/>chọn endpoint"]
    CONFIG --> TRANSPORT{"Transport"}
    TRANSPORT --> UNIX["Unix socket<br/>/var/run/docker.sock"]
    TRANSPORT --> PIPE["Windows named pipe"]
    TRANSPORT --> SSH["SSH transport"]
    TRANSPORT --> TLS["TCP/TLS transport"]
    UNIX --> DOCKERD["Docker daemon · dockerd"]
    PIPE --> DOCKERD
    SSH --> REMOTE["Remote host socket"] --> DOCKERD
    TLS --> DOCKERD
    DOCKERD --> CONTAINERD["containerd / runtime"]
    DOCKERD --> OBJECTS["Images, containers,<br/>networks, volumes"]
~~~

Một request có thể thất bại tại từng bước:

| Tầng | Ví dụ lỗi | Nơi xác minh |
| --- | --- | --- |
| Shell/CLI | `docker: command not found` | PATH, binary, client installation |
| Cấu hình client | Context không tồn tại; `DOCKER_HOST` cũ | Context list, environment, flags |
| Transport | Unix socket không tồn tại; SSH timeout; pipe missing | Endpoint thực tế, network/service |
| Authorization | `connect: permission denied` trên socket | UID/GID, socket mode, ACL, LSM |
| Daemon lifecycle | `dockerd` stopped/failed | systemd/Docker Desktop diagnostics, logs |
| Daemon API | Server phản hồi lỗi HTTP/giao thức | `docker version`, daemon logs, API compatibility |
| Workload | `docker ps` được nhưng container exited | `docker ps -a`, container logs |

**Quy tắc chẩn đoán:** tìm **tầng đầu tiên không hoạt động**, rồi khắc phục ở đúng tầng đó. Nếu client còn chưa kết nối daemon, không nên khởi đầu bằng lệnh `docker restart` container; daemon chưa sẵn sàng để nhận lệnh.

## 3. Nhận diện lỗi qua thông báo nhưng đừng suy đoán quá mức

| Thông báo hoặc biểu hiện | Ý nghĩa khả dĩ | Bước kế tiếp |
| --- | --- | --- |
| `docker: command not found` | Chưa cài CLI hoặc PATH sai | Kiểm tra `command -v docker`, đường dẫn binary |
| `Cannot connect ... unix:///var/run/docker.sock` | Socket/daemon local không đến được hoặc endpoint sai | `docker context`, socket, systemd |
| `dial unix ... no such file or directory` | Socket path không tồn tại trong namespace hiện tại | Kiểm tra daemon/rootless/WSL/context |
| `dial unix ... connect: permission denied` | OS không cho process mở socket | Xem owner/mode/group/ACL/LSM |
| `dial unix ... connection refused` | Path có thể tồn tại nhưng không có listener phù hợp | Status daemon/socket activation, logs |
| `Cannot connect ... tcp://... ` | Remote endpoint unreachable, sai address/port | Route, firewall, daemon listener, TLS |
| `context deadline exceeded` / timeout | Không nhận phản hồi đúng hạn | Network, host state, proxy, hung daemon |
| `error during connect ... //./pipe/docker_engine ... file not found` | Windows pipe/engine chưa sẵn sàng hoặc context sai | Docker Desktop/backend/Windows service |
| `open //./pipe/...: Access is denied` | Quyền pipe hoặc chế độ cài đặt Windows | Docker Desktop identity/permissions |
| `ssh: connect ... timed out` | Kênh SSH không kết nối được | SSH reachability/identity/port |
| `Permission denied (publickey)` | SSH auth thất bại | Key/agent, SSH config và remote user |
| `x509: certificate ...` | TLS trust/name/expiry chưa phù hợp | CA, SAN, hostname, client/server cert |
| `docker compose: command not found` / unknown command | Compose plugin vắng mặt, khác lỗi daemon | CLI/plugin installation |
| `docker buildx ...` thiếu | Buildx plugin không có/không được load | Plugin install, CLI version |
| `docker version` có Client nhưng Server lỗi | CLI chạy; daemon/API chưa truy cập được | Tập trung context/transport/daemon |

**Thông báo lỗi chỉ là dấu hiệu.** Một `EPERM`/`EACCES` cũng có thể đến từ ACL hoặc LSM; một `connection refused` có thể liên quan rootless socket cũ. Phải xem endpoint và trạng thái host trước khi chốt nguyên nhân.

## 4. Quy trình 60 giây: bốn lệnh read-only

Bắt đầu **ngay trong terminal bị lỗi**, không mở terminal khác với biến môi trường/identity khác:

~~~bash
# 1. Đang chọn context nào?
docker context show

# 2. Có những endpoint cấu hình sẵn nào?
docker context ls

# 3. Client có gọi được Server API không?
docker version

# 4. Daemon có phản hồi thông tin không?
docker info
~~~

**Thứ tự có ý nghĩa:**

- `docker context show` và `docker context ls` thường đọc cấu hình client **không cần daemon chạy**.
- `docker version` có thể in thông tin **Client** rồi lỗi ở phần **Server**.
- `docker info` gọi daemon; nếu thất bại, tập trung vào endpoint và khả năng truy cập.
- Không cần `docker run hello-world` ở vòng đầu: lệnh đó có thể pull image và tạo container, không còn là kiểm tra read-only.

Tiếp theo ghi nhận environment ảnh hưởng tới CLI:

~~~bash
# Bash/Linux/macOS/WSL
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
printf 'DOCKER_CONTEXT=%s\n' "$DOCKER_CONTEXT"
printf 'DOCKER_CONFIG=%s\n' "$DOCKER_CONFIG"
printf 'DOCKER_TLS_VERIFY=%s\n' "$DOCKER_TLS_VERIFY"
printf 'DOCKER_CERT_PATH=%s\n' "$DOCKER_CERT_PATH"
~~~

Các biến này có thể tiết lộ hostnames hoặc đường dẫn nội bộ. **Không đăng raw output lên diễn đàn/issue công khai khi chưa rà soát thông tin nhạy cảm**. Không dùng `env` để dump toàn bộ secrets của môi trường CI.

### 4.1. Ghi đủ bối cảnh của một lần lỗi

Khi bàn giao sự cố, ghi:

- Docker context name và **endpoint protocol** (`unix`, `npipe`, `ssh`, `tcp`) đã được rút gọn thông tin nhạy cảm.
- Docker CLI version, OS/shell/WSL distribution nếu có.
- Lệnh lỗi và thông báo đã loại bỏ thông tin bí mật.
- Thời điểm xảy ra; user/session thực thi; local hay remote daemon.
- Trạng thái service/socket hoặc Docker Desktop, cùng những thay đổi gần đây.
- Bằng chứng từ `docker version`/`docker info` trước và sau khắc phục.
- Đã có workload nào bị ảnh hưởng và ai duyệt việc restart/sửa quyền.

**Tái hiện dưới cùng user + shell + context**. Nếu chạy từ VS Code integrated terminal lỗi nhưng terminal khác không lỗi, chính sự khác biệt environment/group/WSL context có thể là manh mối quan trọng.

## 5. Docker context và các biến môi trường chọn endpoint

CLI không tự “tìm một daemon Docker bất kỳ”. Nó tạo kết nối tới endpoint theo **flags, environment và cấu hình context**.

Ví dụ context:

~~~text
NAME            DESCRIPTION           DOCKER ENDPOINT
default *                             unix:///var/run/docker.sock
desktop-linux                         unix:///home/.../.docker/desktop/docker.sock
staging                               ssh://deploy@staging.example.net
~~~

Đây là **output minh họa**, không phải các endpoint mặc định bắt buộc trên mọi máy.

### 5.1. Các ưu tiên cần biết

- `docker --context TEN_CONTEXT ...` chọn context **cho một lệnh**, tránh đổi cấu hình toàn phiên.
- `docker -H unix:///duong-dan/docker.sock ...` chỉ định endpoint **cho một lệnh**.
- `DOCKER_CONTEXT` chọn context từ environment; theo Docker CLI, nó **ưu tiên hơn `DOCKER_HOST`** khi cả hai cùng được đặt.
- `DOCKER_HOST` chỉ định endpoint và có thể khiến bạn bỏ qua daemon local.
- `docker context use TEN_CONTEXT` **ghi cấu hình CLI mặc định**, ảnh hưởng các phiên khác dùng cùng Docker config; không nên thử bừa trên máy đang vận hành.
- `--context` và `--host` là hai cơ chế chọn endpoint thay thế; không phối hợp tùy tiện trong cùng command.

Ví dụ so sánh **không thay context mặc định**:

~~~bash
docker context ls
docker --context default version
docker --context default info
~~~

Nếu context `default` không đại diện cho daemon mong muốn (ví dụ Docker Desktop/rootless), lệnh vẫn có thể lỗi. Mục đích là **kiểm tra khác biệt**, không mặc định `default` luôn là đáp án.

### 5.2. Đọc endpoint nhưng không xuất toàn bộ thông tin xác thực

~~~bash
docker context inspect
docker context inspect default
~~~

`docker context inspect` cho biết endpoint và một số metadata; một context có thể chứa/có liên kết tới tài liệu TLS/SSH cấu hình. **Không chạy `docker context export` rồi gửi file context lên mạng**: exported context có thể chứa thông tin xác thực hoặc đường dẫn nhạy cảm.

### 5.3. Thử loại bỏ override chỉ trong một command

Trên Bash với hệ thống có `env -u`:

~~~bash
# Không sửa profile hoặc context lưu trên disk
env -u DOCKER_CONTEXT -u DOCKER_HOST docker context show

# Kiểm tra default context trong môi trường đã bỏ hai override
env -u DOCKER_CONTEXT -u DOCKER_HOST docker version
~~~

Nếu kết quả khác hẳn trước đó, environment là hướng điều tra. **Không tự xóa các biến trong pipeline** nếu chúng được dùng có chủ đích để chọn remote daemon; điều đó có thể khiến CI thao tác nhầm local host.

### 5.4. Biến khác cũng quan trọng

| Biến | Vai trò | Lỗi thường gặp |
| --- | --- | --- |
| `DOCKER_HOST` | Endpoint daemon | Trỏ socket/SSH/TCP đã cũ |
| `DOCKER_CONTEXT` | Context đang override | Trỏ tới remote daemon hoặc context đã xóa |
| `DOCKER_CONFIG` | Thư mục config CLI | Một terminal/CI đọc context khác |
| `DOCKER_TLS_VERIFY` | Bật xác minh TLS ở client theo thiết lập phù hợp | Lệch với endpoint/certs |
| `DOCKER_CERT_PATH` | Vị trí chứng chỉ/khóa client | File không có quyền đọc, cert sai |
| `XDG_RUNTIME_DIR` | Đường runtime directory của user, thường dùng trong rootless | Trỏ sai user/session; socket rootless không tìm thấy |

Một lệnh `docker context show` thành công **chỉ nói CLI đọc được cấu hình context**, không chứng minh daemon phía sau endpoint đã sống.

## 6. Linux rootful Docker: kiểm tra daemon và systemd

Phần này dành cho host Linux dùng Docker Engine **rootful** và systemd. Nếu bạn ở Docker Desktop trên macOS/Windows, **không** áp máy móc `systemctl` của Linux host vào máy desktop.

### 6.1. Kiểm tra service mà chưa làm thay đổi host

~~~bash
# Các lệnh chỉ đọc
systemctl is-active docker.service
systemctl status docker.service --no-pager
systemctl status docker.socket --no-pager

# Một số hệ thống có containerd.service riêng
systemctl status containerd.service --no-pager

# Tiến trình/daemon logs
journalctl -u docker.service -b --no-pager -n 100
~~~

Nếu không dùng systemd, xem hệ thống init thực (`service docker status`, process supervisor, distro docs); **không giả định `systemctl` tồn tại**.

### 6.2. Phân biệt service inactive và socket activation

Trên một số hệ thống, `docker.socket` có thể active và dùng **systemd socket activation** để khởi động daemon khi client kết nối. Vì thế `docker.service` chưa active trong một thời điểm **không tự kết luận Docker hoàn toàn không hoạt động**.

Kiểm tra **cả service và socket**, sau đó thử `docker version` và xem logs. Ngược lại, một socket file còn tồn tại **không đảm bảo** có tiến trình đang listen hoặc daemon có thể phục vụ API.

### 6.3. Khi Docker service failed

Các nguyên nhân thường gặp:

- `/etc/docker/daemon.json` có JSON không hợp lệ.
- Một daemon option được khai báo **đồng thời trong startup flags/systemd unit và daemon.json** (ví dụ `hosts`/ `-H`).
- Disk, inode hoặc filesystem metadata bị đầy/hỏng.
- Container runtime/storage backend không khởi động được.
- Socket path, quyền mount hoặc `/run` không khả dụng.
- Containerd service/storage dependency gặp lỗi.
- TLS certificates, network listener hoặc proxy configuration sai.
- Nâng cấp Engine, kernel hoặc migration dữ liệu chưa tương thích.

Chỉ chỉnh daemon config **sau khi có bằng chứng cụ thể trong logs** và có kế hoạch backup/rollback. Không xóa `/var/lib/docker`, `/var/lib/containerd` hoặc socket metadata tùy tiện.

### 6.4. Khi nào mới được start/restart daemon?

Chỉ người có quyền quản trị host và chấp nhận tác động workload mới nên dùng:

~~~bash
# CHỈ MINH HỌA: không thực hiện trong lab read-only
sudo systemctl start docker.service

# CHỈ sau đánh giá tác động, maintenance/rollback plan
sudo systemctl restart docker.service
~~~

**Restart dockerd trên host đang chạy workload có thể làm gián đoạn kết nối, builds, container management và thậm chí workloads tùy cấu hình/live-restore/runtime**. Không restart một daemon production chỉ vì một CLI user thiếu quyền truy cập socket.

Nếu `systemctl start` thất bại, kiểm tra `journalctl` và config; đừng lặp restart vô hạn.

## 7. Linux Unix socket: owner, group, mode và quyền hiện tại

Trong rootful Docker Engine điển hình, Docker daemon lắng nghe ở:

~~~text
unix:///var/run/docker.sock
~~~

Trên nhiều distro, `/var/run` liên kết tới `/run`. Socket thường là một Unix-domain socket được sở hữu bởi `root` và có quyền đọc/ghi cho group `docker`, ví dụ:

~~~text
srw-rw---- 1 root docker ... /var/run/docker.sock
~~~

Nhưng **không được giả định owner/group/mode này là cố định**. Daemon flags, systemd socket unit, distro packaging, ACL và rootless mode có thể tạo socket khác.

### 7.1. Lệnh read-only kiểm tra socket

~~~bash
# Socket có tồn tại và thuộc loại socket không?
ls -l /var/run/docker.sock
test -S /var/run/docker.sock && echo "socket exists"

# Quyền và owner/group (GNU/Linux)
stat -c '%F %A %a %U:%G %n' /var/run/docker.sock

# User/group của terminal hiện tại
id
id -un
id -nG

# Group docker trên hệ thống có NSS/getent
getent group docker
~~~

Nếu socket path không tồn tại, **đừng vội tạo file `docker.sock` bằng `touch`**: một file thường không trở thành Unix socket có listener. Cần quay lại endpoint/context và daemon lifecycle.

### 7.2. Một ví dụ permission denied

Giả sử output:

~~~text
srw-rw---- 1 root docker ... /var/run/docker.sock
uid=1001(learner) gid=1001(learner) groups=1001(learner)
~~~

User `learner` không phải owner root và không thuộc group docker; file mode không cấp quyền “others”, nên connect thường bị từ chối.

Điểm quan trọng: **`getent group docker` cho biết group database, còn `id -nG` cho biết nhóm hiệu lực của phiên/user**. Sau khi được admin thêm vào group, phiên login/terminal hiện tại có thể chưa nhận group mới.

### 7.3. Quyền trên đường dẫn cha cũng quan trọng

Nếu socket nằm trong một thư mục mà user không được phép traverse, quyền của chính socket có thể đúng nhưng kết nối vẫn lỗi. Khi khả dụng:

~~~bash
namei -l /var/run/docker.sock

# Nếu có ACL tools và có quyền đọc
getfacl -p /var/run/docker.sock
~~~

LSM như SELinux/AppArmor cũng có thể từ chối mặc dù mode bits nhìn có vẻ cho phép. Chỉ rà soát audit logs và policy khi có bằng chứng/host support; đừng chuyển toàn host sang permissive để “test”.

### 7.4. Test có được phép mở socket không?

~~~bash
# Những test shell này chỉ gợi ý quyền DAC,
# không chứng minh daemon thật sự đang listen.
test -r /var/run/docker.sock && echo "readable"
test -w /var/run/docker.sock && echo "writable"

# Kiểm tra thực tế bằng API qua Docker CLI:
docker version
~~~

`test -w` có thể cho tín hiệu nhưng không thay thế một kết nối thật, đặc biệt với ACL/LSM và namespace. Cần kết hợp service logs nếu `version` vẫn lỗi.

## 8. Group docker: giải pháp vận hành có rủi ro quyền cao

Docker Docs cảnh báo rõ: **thành viên group `docker` có quyền gần tương đương root trên host** khi được phép điều khiển rootful Docker daemon. Người dùng có thể yêu cầu daemon tạo container với host bind mounts và quyền tác động mạnh lên host.

Do đó câu “thêm user vào docker group cho hết lỗi” là một **quyết định phân quyền đặc quyền**, không phải mẹo sửa CLI vô hại.

### 8.1. Cách thường dùng khi được tổ chức cho phép

Trên máy phát triển Linux cá nhân, sau khi quản trị viên **đã phê duyệt** quyền Docker cho user:

~~~bash
# LỆNH THAY ĐỔI QUYỀN: chỉ chạy khi admin cho phép
sudo usermod -aG docker "$USER"
~~~

Phải giữ `-aG`, tránh thao tác thay thế danh sách nhóm phụ hiện có. Sau khi thay group membership:

- Đăng xuất/đăng nhập lại để nhận nhóm hiệu lực mới.
- Trong một số VM/SSH/desktop sessions, cần đóng session hoàn toàn.
- Có thể dùng `newgrp docker` cho **một shell mới** khi được phép; chương trình con của shell đó được hưởng group access.
- Kiểm tra `id -nG` trong **chính shell chạy Docker** rồi gọi `docker version`.

**Không tự thêm service account/CI user vào docker group chỉ vì build cần Docker**. Phải xem nó được phép điều khiển daemon ở mức nào và dùng giải pháp cô lập phù hợp.

### 8.2. Một shell mới chưa chắc nhận group mới

Nếu `getent group docker` đã hiển thị tên user nhưng `id -nG` trong terminal lỗi **chưa có `docker`**, nhóm hiệu lực của phiên chưa được cập nhật.

Đặc biệt với IDE/terminal chạy lâu, systemd user services, CI runner agent, SSH multiplexing hoặc container process đã khởi động, group membership **không tự thay đổi** chỉ vì hệ thống đã sửa database. Cần restart **đúng session/process được cấp quyền** theo quy trình an toàn, không nhất thiết restart Docker daemon.

### 8.3. Không chmod 666 hoặc thay owner socket bừa bãi

~~~bash
# CÁC LỆNH KHÔNG NÊN DÙNG ĐỂ CHỮA LỖI
sudo chmod 666 /var/run/docker.sock
sudo chown "$USER" /var/run/docker.sock
sudo chmod -R 777 /var/run/docker
~~~

Vì sao?

- `chmod 666` cho phép nhiều user local truy cập Docker API rootful.
- Thay owner/mode trên socket có thể bị daemon/systemd tạo lại, làm “fix” biến mất sau restart.
- Mở quyền theo cách này vượt qua security policy của tổ chức và có thể dẫn đến kiểm soát host.
- `chmod -R` hoặc `chown -R` trên Docker data-root có nguy cơ phá storage metadata và gây mất dữ liệu.

**Không áp dụng các lệnh minh họa nguy hiểm bên trên trong lab.** Nếu file mode sai do service packaging/config, sửa **nguồn cấu hình tạo socket** thông qua admin/change control, không chỉnh socket thủ công trong lúc daemon đang chạy.

### 8.4. sudo docker không phải giải pháp dài hạn

Chạy một lệnh `sudo docker info` **chỉ khi bạn được phép nâng quyền và hiểu daemon context** có thể phân biệt lỗi thiếu quyền user với lỗi daemon không chạy, nhưng:

- Nó không giải quyết user/group permissions thật.
- Nó có thể dùng **Docker config/context khác** do `sudo` thay HOME/environment.
- Nó có thể tạo file thuộc root trong `~/.docker`, dẫn tới lỗi đọc config về sau.
- Trên rootless Docker, dùng sudo có thể làm CLI **không** truy cập daemon của user thường.

Không đưa `sudo docker` vào CI/default scripts chỉ vì một permission error.

### 8.5. Trường hợp ~/.docker/config.json bị permission denied

Nếu từng chạy Docker bằng `sudo`, Docker Docs ghi nhận lỗi:

~~~text
WARNING: Error loading config file: /home/user/.docker/config.json:
stat /home/user/.docker/config.json: permission denied
~~~

Đây là **lỗi quyền file cấu hình CLI ở home**, không nhất thiết là quyền của `/var/run/docker.sock`.

Chẩn đoán trước:

~~~bash
id -un
ls -ld "$HOME/.docker"
ls -l "$HOME/.docker/config.json"
~~~

Nếu xác nhận ownership sai và người dùng có quyền sửa trong **chính home của mình**, nhờ admin điều chỉnh owner/perms **tối thiểu đúng path**. Không xóa thư mục `~/.docker` hoặc dùng `chmod -R 777`: nó có thể chứa Docker contexts, credential helper configuration và thông tin nhạy cảm.

## 9. Rootless Docker: socket thuộc người dùng chứ không phải rootful daemon

**Rootless mode** chạy Docker daemon và container trong user namespaces dưới một tài khoản không phải root. Nó khác với **userns-remap**, trong đó daemon rootful vẫn có thể chạy bằng root.

Rootless socket phổ biến:

~~~text
unix:///run/user/1001/docker.sock
~~~

Số `1001` chỉ là **UID minh họa**; đường thực tế thường lấy từ `$XDG_RUNTIME_DIR/docker.sock`.

### 9.1. Vì sao docker ps vẫn cố kết nối /var/run/docker.sock?

Nếu bạn đã cài rootless daemon nhưng CLI vẫn chọn context `default` (rootful) hoặc `DOCKER_HOST` sai, nó có thể báo:

~~~text
Cannot connect to the Docker daemon at unix:///var/run/docker.sock
~~~

**Daemon rootless có thể đang chạy tốt**; chỉ client trỏ sai socket.

### 9.2. Đọc trạng thái rootless theo user

~~~bash
id -u
printf 'XDG_RUNTIME_DIR=%s\n' "$XDG_RUNTIME_DIR"

docker context ls
docker context show

# Chỉ có ý nghĩa nếu rootless daemon được chạy qua user systemd
systemctl --user status docker.service --no-pager

# Tránh đoán path, xem thực tế
ls -l "$XDG_RUNTIME_DIR/docker.sock"
~~~

Nếu `XDG_RUNTIME_DIR` rỗng hoặc user systemd manager không chạy trong session hiện tại, lệnh đọc socket path có thể thất bại. Đây là tín hiệu để kiểm tra login session/rootless setup, **không tự tạo socket hoặc đổi ownership**.

### 9.3. Chọn rootless context cho một lệnh

Nếu `docker context ls` có context tên `rootless`:

~~~bash
docker --context rootless version
docker --context rootless info
~~~

Hoặc dùng host socket rõ ràng trong một lệnh, sau khi đã xác minh path:

~~~bash
docker -H "unix://$XDG_RUNTIME_DIR/docker.sock" version
~~~

Hai cách chỉ minh họa **cùng một endpoint được lựa chọn**, không nên kết hợp `-H` và `--context` trong một lệnh.

### 9.4. Không sửa rootless bằng docker group

Rootless daemon không dùng `/var/run/docker.sock` rootful để phục vụ user của nó, nên thêm user vào group `docker` **không phải cách sửa đúng**. Có thể nó còn vô tình cấp quyền truy cập rootful daemon khác trên cùng host.

Nếu rootless daemon không chạy, phải kiểm tra **user service**, `XDG_RUNTIME_DIR`, linger/session, `dockerd-rootless` logs, filesystem permissions và prerequisite phù hợp. Không tự bật `loginctl enable-linger` trên máy do người khác quản trị: đó là thay đổi lifecycle user services cần cân nhắc.

## 10. Docker Desktop trên Windows và macOS

Docker Desktop quản lý một Docker Engine (thường Linux backend trong VM/WSL hoặc hệ thống ảo hóa). Vì vậy các câu lệnh Linux `systemctl status docker` trên **Windows/macOS host** thường không mô tả trạng thái của Engine bên trong Desktop.

### 10.1. Windows: named pipe và Docker Desktop

Windows Docker CLI có thể kết nối qua named pipe:

~~~text
npipe:////./pipe/docker_engine
~~~

Các lỗi như:

~~~text
open //./pipe/docker_engine: The system cannot find the file specified
~~~

hoặc:

~~~text
open //./pipe/docker_engine: Access is denied
~~~

cần phân biệt:

- Docker Desktop chưa chạy/chưa khởi động xong backend.
- Đang chọn **sai context** hoặc chế độ Linux/Windows containers.
- Named pipe tương ứng không tồn tại trong cấu hình hiện tại.
- Quyền Windows user hoặc privileged helper không phù hợp.
- Desktop engine/backend thực sự gặp lỗi; cần xem Desktop diagnostics.

### 10.2. Các lệnh chỉ đọc trong PowerShell

~~~powershell
Get-Command docker
docker context show
docker context ls
docker version
docker info

# Kiểm tra WSL distributions và versions khi dùng WSL backend
wsl.exe --list --verbose
~~~

Nếu Docker Desktop không chạy, mở ứng dụng theo cách bình thường rồi kiểm tra trạng thái UI và `docker version`. Nếu Docker Desktop không start được, xem diagnostic/troubleshooting chính thức. **Không xóa VM disk hoặc “Reset to factory defaults” trên máy có image/volume dữ liệu cần giữ**.

### 10.3. Không mặc định mọi user Windows cần docker-users

Docker Desktop có nhiều chế độ cài đặt/backends. Theo Docker Docs, **per-user installation** khác **all-users installation** và privileged helper; với Linux containers dùng WSL 2, **docker-users group không mặc nhiên cần thiết**. Group có vai trò cho một số tính năng đặc quyền, Windows containers hoặc Hyper-V theo chế độ cài.

**Không thêm mọi user vào `docker-users` như phản xạ để sửa mọi named-pipe error.** Xác định installation mode, backend, owner Desktop session và quyền yêu cầu trước. Thành viên nhóm liên quan có thể được cấp quyền truy cập hệ thống nhạy cảm.

### 10.4. macOS: socket/context của Desktop

Trên macOS, Docker Desktop có endpoint/VM và context được quản lý bởi Desktop, thường là `desktop-linux`. Một `DOCKER_HOST` cũ trỏ `/var/run/docker.sock` không tồn tại, hoặc context `default` không trỏ Desktop, có thể làm CLI lỗi dù Desktop engine chạy tốt.

Kiểm tra:

~~~bash
docker context ls
docker context inspect
docker --context desktop-linux version
~~~

Lệnh cuối chỉ chạy khi context `desktop-linux` thực sự tồn tại. Tránh `sudo docker` trên macOS; nó thường tạo ra một cấu hình khác và không sửa Desktop backend.

## 11. WSL 2: Docker Desktop integration và xung đột nhiều Docker Engine

WSL 2 là môi trường Linux riêng với Windows host. Có thể có:

- Windows Docker CLI do Docker Desktop cài.
- Docker CLI bên trong WSL distro.
- Docker Engine do bạn tự cài trong WSL.
- Docker Desktop Engine tích hợp vào WSL qua Settings.

Nếu hai daemon tồn tại song song hoặc biến `DOCKER_HOST` bị override, cùng lệnh có thể cho kết quả khác ở Windows PowerShell và Ubuntu/WSL terminal.

### 11.1. Lệnh kiểm tra từ Windows và WSL

Trên Windows PowerShell:

~~~powershell
wsl.exe --list --verbose
docker context ls
docker version
~~~

Bên trong WSL distribution:

~~~bash
command -v docker
docker context ls
docker context show
docker version
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
~~~

Docker Docs hướng dẫn bật **Docker Desktop → Settings → Resources → WSL Integration** cho đúng distro khi dùng WSL 2 backend. Nếu cấu hình khác (như Docker VMM), cơ chế integration/socket có thể khác.

### 11.2. WSL 2 và Docker VMM có trường hợp đặc biệt

Docker Desktop hiện có nhiều backends. Với **Docker VMM**, tài liệu Docker mô tả khả năng gọi Windows `docker.exe` từ WSL thông qua interop trong một số cấu hình, **không cung cấp Unix socket bên trong distro như WSL 2 full integration**. Vì vậy:

- Một Linux SDK/Testcontainers trong WSL có thể không tìm thấy `/var/run/docker.sock` dù lệnh `docker.exe` hoạt động.
- Cách truyền biến môi trường từ WSL sang Windows CLI có thể khác.
- Không tự thêm `/var/run/docker.sock` symlink giả hoặc chạy một daemon thứ hai để “chữa” khi chưa hiểu backend.

**Phải xác định Docker Desktop backend trước khi áp runbook WSL cũ.**

### 11.3. Tránh cài hai Docker Engines không có kế hoạch

Nếu bạn đã cài Docker Engine độc lập trong WSL nhưng đồng thời dùng Docker Desktop integration, có thể có xung đột endpoint, service, port hoặc data store. Docker khuyến nghị làm rõ mô hình sử dụng; không dừng/xóa engine nào khi chưa sao lưu và kiểm kê workloads/volumes.

Một lệnh `docker ps` cho ra danh sách khác ở Windows so với WSL thường là dấu hiệu **đang nói chuyện với hai daemons**, không phải Docker tự xóa containers.

## 12. Remote daemon: SSH, TLS và network

Nếu context hiển thị:

~~~text
ssh://deploy@build.example.net
tcp://engine.example.net:2376
~~~

thì `docker ps` gửi yêu cầu tới daemon ở máy **remote**. Kiểm tra `/var/run/docker.sock` trên laptop sẽ không giải thích socket remote trừ khi remote access đi qua socket đó.

### 12.1. SSH context

Docker CLI hỗ trợ SSH transport:

~~~bash
docker context ls
docker context inspect TEN_REMOTE_CONTEXT

# Chọn context có sẵn cho một lệnh:
docker --context TEN_REMOTE_CONTEXT version
~~~

`TEN_REMOTE_CONTEXT` là placeholder cho context đã được tổ chức cấp. Với SSH, cần:

1. Network/DNS tới SSH server và đúng host key.
2. Identity/SSH key/agent được quyền đăng nhập.
3. SSH user được quyền truy cập **Docker socket trên host remote**.
4. Daemon remote đang chạy và có listener đúng.
5. Remote shell/path có Docker CLI hoặc cơ chế forwarding theo cấu hình hỗ trợ.

Kiểm tra host SSH bằng command read-only:

~~~bash
# Chỉ với host được cấp quyền và key đã tin cậy
ssh -T deploy@build.example.net docker version
~~~

Lệnh này chỉ minh họa; không chạy với hostname mẫu. Nếu SSH thành công nhưng output Docker báo `permission denied` ở remote Unix socket, **lỗi thuộc user/socket trên remote host**; thay group của tài khoản local không giúp.

Không dùng `StrictHostKeyChecking=no` hoặc đưa private key vào command line để “vượt” SSH lỗi.

### 12.2. TCP/TLS context

Docker hỗ trợ TCP/TLS endpoint, thường theo convention:

~~~text
tcp://engine.example.net:2376   # TLS theo cấu hình daemon/client
tcp://engine.example.net:2375   # convention cho insecure/non-TLS
~~~

Để kết nối an toàn qua TCP, cần TLS và kiểm tra **server certificate/CA**; khi daemon yêu cầu, cần client certificate. Docker Docs cảnh báo **client TLS key có thể tương đương quyền quản trị Docker daemon**, nên phải bảo vệ như credential đặc quyền.

Khi lỗi:

- `connection refused`: sai host/port, daemon không listen, firewall trả reject.
- `timeout`: DNS/routing/security group/firewall drop, host unresponsive.
- `x509`: CA/hostname/SAN/expiry hoặc clock không phù hợp.
- `remote error: tls ...`: client/server TLS settings hoặc auth khác nhau.

Không tắt verify TLS để “xem có chạy được không” rồi để nguyên. Không copy private key vào ticket/chat log.

### 12.3. Không mở Docker TCP API 2375 ra mạng

Các lệnh dạng:

~~~bash
# CẤU HÌNH NGUY HIỂM - KHÔNG TRIỂN KHAI
dockerd -H tcp://0.0.0.0:2375
~~~

có thể cho phép truy cập Docker API qua mạng **không có TLS/client auth**. Với daemon rootful, điều này có thể tạo đường chiếm quyền host.

Ưu tiên **SSH context hoặc mTLS** với access policy. Nếu cần listener TCP, phải có network isolation, firewall và authentication đầy đủ theo yêu cầu tổ chức. Không cài một port proxy công khai tới Unix Docker socket như cách chữa lỗi CLI.

## 13. Docker Compose và Buildx cũng dùng cùng Docker endpoint

Khi CLI không truy cập Engine:

~~~bash
docker compose ps
docker compose up -d
docker buildx build .
~~~

cũng có thể lỗi kết nối, vì Compose hoặc builder phải truy cập Docker API, tùy driver/exporter.

Tuy vậy, cần phân biệt:

| Lệnh | Có cần daemon không? | Ý nghĩa |
| --- | --- | --- |
| `docker context ls` | Thường không | Đọc cấu hình client |
| `docker compose config` | Thường không cần daemon khi chỉ resolve YAML/env | Kiểm tra effective Compose model |
| `docker compose ps` | Có | Liệt kê containers của project |
| `docker compose up` | Có | Tạo/start/update workloads |
| `docker buildx ls` | Có thể hiển thị cấu hình builders, một số trạng thái cần backend | Kiểm tra builder context/driver |
| `docker buildx build` | Cần builder/backend tương ứng | Build workload |
| `docker images` | Có | Truy vấn image store qua daemon |

Nếu `docker compose config` thành công nhưng `docker compose ps` thất bại, **YAML parser có thể đang hoạt động trong khi daemon vẫn unreachable**. Đừng kết luận Compose bị hỏng chỉ vì `up` không chạy.

### 13.1. CI containers và Docker socket mount

Một runner/container có thể mount:

~~~yaml
# CHỈ LÀ CÚ PHÁP MINH HỌA; KHÔNG DÙNG CHO WORKLOAD KHÔNG TIN CẬY
services:
  ci-job:
    image: example/ci-image:latest
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
~~~

Mount socket cho container có thể cấp khả năng **điều khiển rootful Docker daemon của host**. UID/GID trong container, socket mode và user namespaces còn ảnh hưởng việc kết nối; một container không chạy root có thể bị `permission denied` vì GID không khớp. Nhưng sửa bằng `privileged`, `chmod 666` hoặc mount rộng hơn không phải giải pháp.

Ưu tiên cô lập builders/runners, rootless BuildKit hoặc dịch vụ xây dựng có policy khi phù hợp; chỉ mount Docker socket cho workload được tin cậy và quản trị với kiểm soát đặc quyền tương xứng.

### 13.2. Docker-in-Docker khác Docker-outside-of-Docker

- **Docker-in-Docker (DinD):** một daemon riêng chạy trong môi trường dành cho job, có lifecycle, TLS/cert và isolation riêng.
- **Docker-outside-of-Docker (DooD):** CLI trong container kết nối Docker daemon của host qua mounted socket/remote endpoint.

Lỗi `Cannot connect` trong DinD có thể do daemon job chưa sẵn sàng, `DOCKER_HOST` sai, service DNS/cert chưa đúng. Trong DooD có thể do host socket không mount, mode/GID mismatch hoặc daemon không chạy.

**Không chữa bằng việc bật `privileged` toàn runner nếu policy không cho phép**. Xác định bạn cần loại builder nào và risk model trước.

## 14. Lab an toàn: phân biệt một endpoint cố ý không tồn tại với daemon thật

Lab này **không restart Docker**, **không chmod/chown socket**, **không đổi Docker context mặc định** và **không tạo container hoặc volume**. Mục tiêu là quan sát cách CLI báo lỗi endpoint mà không làm thay đổi host.

**Yêu cầu:**

- Linux/macOS/WSL terminal có Docker CLI.
- Hiểu sự khác biệt Docker CLI và daemon.
- Không chạy trong CI job không được phép đọc thông tin context.
- Dùng Bash/`env -u`; Windows PowerShell có cú pháp riêng và không áp nguyên lệnh Unix socket.

### 14.1. Baseline: xác định endpoint hiện tại

~~~bash
docker context show
docker context ls
docker version
~~~

Nếu daemon thực sự đang chạy và có quyền, `docker version` có Client/Server. Nếu thất bại, ghi nguyên dòng lỗi sau khi loại thông tin nhạy cảm; lab vẫn có thể tiếp tục quan sát cách đổi endpoint.

### 14.2. Chọn Unix socket cố ý không tồn tại, chỉ cho một command

~~~bash
SOCKET="/tmp/docker-lesson-unreachable-002.sock"

# Chỉ chạy nếu path chưa tồn tại; tránh nhầm một socket thật.
if test -e "$SOCKET"; then
  printf 'Path already exists; choose another unique lab path.\n'
else
  env -u DOCKER_HOST -u DOCKER_CONTEXT \
    docker -H "unix://$SOCKET" version
fi
~~~

**Kết quả kỳ vọng:** CLI in Client thông tin rồi Server error tương tự `no such file or directory` / `Cannot connect`. Lệnh cố ý thất bại; đó là mục tiêu học tập.

**Tại sao an toàn?** Không sửa endpoint cấu hình mặc định, không tạo daemon, không đổi quyền hoặc file. Nếu path đã tồn tại, script không kết nối tới nó.

### 14.3. Kiểm tra context đã được giữ nguyên

~~~bash
docker context show
docker context ls
~~~

Context hiện tại không bị đổi vì `-H` chỉ áp cho một command. **Không dùng `docker context use` để tạo lỗi minh họa**, vì lệnh đó thay cấu hình persistent.

### 14.4. Không mô phỏng permission denied bằng cách phá socket thật

Để “test” lỗi permission, **không**:

- Xóa/sửa group `docker` của user trên host thật.
- `chmod 000` hoặc `chmod 666` lên `docker.sock`.
- Thay ownership của `/var/run/docker.sock`.
- Stop/restart Docker service trên máy có workload.
- Gắn Docker socket vào container lạ chỉ để quan sát lỗi.

Dùng **log ví dụ, file mode đọc qua `ls -l`/`stat` và mô hình quyền Unix** để giải thích permission-denied branch; test kết nối thực phải có quyền và bảo đảm không ảnh hưởng host.

## 15. Các tình huống thực tế và hướng giải quyết

### 15.1. Tình huống A: daemon stopped trên Ubuntu server

**Dấu hiệu:**

~~~text
docker version:
  Client: ...
  Server: Cannot connect to Docker daemon at unix:///var/run/docker.sock

systemctl is-active docker.service:
  inactive
~~~

Hướng điều tra:

1. Xem `docker context ls`, `DOCKER_HOST`, đảm bảo client trỏ tới local daemon **thực sự mong muốn**.
2. Xem `systemctl status docker.service docker.socket`.
3. Xem `journalctl -u docker.service -b`.
4. Nếu daemon stopped vì cấu hình sai hoặc disk đầy, giải quyết root cause.
5. Chỉ khi admin cho phép mới start service; không restart toàn daemon trong giờ hoạt động chỉ vì một user chưa có quyền.
6. Xác minh `docker version`, `docker info`, `docker ps` theo đúng user/context.

**Không dùng `sudo docker` để thay việc khởi động một daemon thực sự không chạy**.

### 15.2. Tình huống B: daemon active, user không thuộc docker group

**Dấu hiệu:**

~~~text
systemctl is-active docker.service:
  active

ls -l /var/run/docker.sock:
  srw-rw---- 1 root docker ...

id -nG:
  learner sudo
~~~

Hướng xử lý:

- Xác nhận đó là rootful daemon local và quyền socket phù hợp.
- Nếu chính sách tổ chức **không cho user quyền root-level Docker**, dùng controlled runner/rootless alternative, không thêm group.
- Nếu được duyệt, admin thêm user vào `docker` bằng quy trình quản lý group; đăng nhập lại để cập nhật nhóm hiệu lực.
- Kiểm tra `id -nG`, `docker version`.
- Không mở world-write socket.

### 15.3. Tình huống C: user đã trong docker group nhưng vẫn denied

Khả năng:

- Shell/IDE/SSH process chưa nhận group membership mới.
- Socket thuộc group khác hoặc có ACL/LSM deny.
- CLI trỏ tới **một socket khác** qua `DOCKER_HOST`.
- Container CI chạy user có GID khác với GID của host socket.
- Rootless/Desktop dùng endpoint không liên quan tới rootful docker group.

Kiểm tra `id`, `ls -l`, `stat`, `namei`, `getfacl`, context/env và audit logs thay vì chạy `chmod 666`.

### 15.4. Tình huống D: Docker Desktop chạy, WSL terminal báo no such file

Khả năng:

- Distro chưa được bật WSL Integration.
- Engine đang dùng backend khác (Docker VMM, Windows containers mode).
- WSL distro cài một Docker CLI/daemon riêng và chọn nhầm context.
- `DOCKER_HOST` của WSL bị đặt tới socket cũ.
- Terminal đang dùng Docker Linux CLI không được hỗ trợ với backend hiện tại.

Kiểm tra `wsl.exe --list --verbose`, Docker Desktop Settings → WSL Integration, Docker Desktop backend và `docker context ls` trong từng môi trường. **Không tạo symlink giả đến socket hoặc thay shell profile bừa bãi**.

### 15.5. Tình huống E: kết nối SSH thành công nhưng docker ps remote denied

Nếu `ssh user@host` hoạt động nhưng `docker --context remote ps` bị từ chối Unix socket, **không phải lỗi key SSH local** nữa. Docker CLI remote/forwarder đã tới host; user trên host đó thiếu quyền daemon hoặc daemon socket khác.

Điều tra **user/group/socket trên remote host** theo chính sách, không thêm group local hoặc mở `2375`.

### 15.6. Tình huống F: chỉ CI job bị lỗi còn laptop được

Khả năng:

- CI runner không có daemon hoặc socket mount.
- `DOCKER_HOST`/TLS certs trong CI khác laptop.
- Runner container user thiếu quyền với socket GID.
- Docker-in-Docker sidecar chưa healthy.
- Service alias/cert rotation không khớp.
- CI platform intentionally không cấp Docker socket vì security boundary.

Lưu lại Docker context, endpoint, runner identity, builder driver và TLS/setup metadata **đã redacted**. Thiết kế builder đúng privilege/identity thay vì thêm `--privileged` hoặc world-writable socket.

## 16. Cây quyết định tổng hợp

~~~mermaid
flowchart TD
    START["docker ps thất bại"] --> CLI{"docker CLI có tồn tại?"}
    CLI -->|Không| INSTALL["Kiểm tra PATH, đúng Docker CLI installation"]
    CLI -->|Có| CTX["docker context ls<br/>DOCKER_HOST/CONTEXT + version"]
    CTX --> TYPE{"Endpoint protocol?"}
    TYPE -->|unix| SOCKET{"Socket tồn tại đúng path?"}
    TYPE -->|npipe| DESKTOP["Docker Desktop/backend<br/>Windows permissions"]
    TYPE -->|ssh/tcp| REMOTE["Remote reachability,<br/>SSH/TLS/cert/daemon"]
    SOCKET -->|Không| HOST["Rootless vs rootful?<br/>daemon/service/context"]
    SOCKET -->|Có| PERM{"User được connect?"}
    PERM -->|Không| ACL["Owner/group/session/ACL/LSM<br/>KHÔNG chmod 666"]
    PERM -->|Có| LIVE["dockerd listener + logs<br/>socket activation"]
    HOST --> FIX["Sửa đúng nguyên nhân có phê duyệt"]
    ACL --> FIX
    LIVE --> FIX
    DESKTOP --> FIX
    REMOTE --> FIX
    FIX --> VERIFY["docker version + info + ps<br/>với đúng user/context"]
~~~

**Một lỗi không nhất thiết chỉ có một nguyên nhân.** Ví dụ Docker daemon vừa stopped, vừa có `DOCKER_CONTEXT` trỏ remote. Hãy giải quyết theo tầng và xác minh từng nhánh, không thay nhiều biến cùng lúc đến mức không biết điều gì đã sửa được lỗi.

## 17. Bảng troubleshooting chi tiết

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra đọc trước | Tránh làm |
| --- | --- | --- | --- |
| CLI không tồn tại | PATH/chưa cài Docker CLI | `command -v docker`, `docker --version` | Cài daemon lại khi chỉ thiếu CLI |
| CLI có Client, Server lỗi | Endpoint/daemon/transport | `docker context ls`, `docker version` | Kết luận image/container bị hỏng |
| Context đang ở staging thay vì local | Default context hoặc env override | `context show`, `DOCKER_CONTEXT` | `context use default` không kiểm tra |
| `DOCKER_HOST` là remote endpoint cũ | Shell profile/CI config | Đọc env + context | Mở port Docker API công khai |
| Unix socket path không tồn tại | Daemon stopped/rootless/WSL | `ls`, systemd, XDG_RUNTIME_DIR | `touch docker.sock` |
| Socket tồn tại nhưng connection refused | No listener/stale socket | service/socket status và logs | Xóa socket/data dir bừa bãi |
| Unix socket permission denied | Group/mode/ACL/LSM | `id`, `stat`, `namei`, `getfacl` | `chmod 666 docker.sock` |
| `id -nG` thiếu docker sau được thêm | Session group chưa cập nhật | Login/session, NSS groups | Restart daemon để sửa group |
| `getent group docker` đã có user nhưng CLI denied | Nhóm hiệu lực khác, socket group khác | `id -nG`, `stat` | Chmod toàn Docker data-root |
| Rootless daemon chạy nhưng CLI tìm `/var/run` | Context/DOCKER_HOST sai | `XDG_RUNTIME_DIR`, rootless context | Thêm group docker không cần |
| `systemctl --user` thất bại | Không có user systemd session | login session/rootless docs | Start rootful dockerd thay |
| Docker service failed sau sửa daemon.json | JSON/flag conflict | journalctl, change diff | Xóa `/var/lib/docker` |
| Windows pipe missing | Desktop/backend/context chưa chạy | Desktop UI, context, version | Xóa Docker Desktop VM disk |
| Windows pipe Access denied | User/installer/backend permission | Docs Desktop permission requirements | Thêm docker-users cho mọi user |
| WSL thấy Docker CLI nhưng không socket | Integration/backend hoặc CLI interop | Desktop backend, WSL integration | Symlink socket giả |
| Mac Desktop GUI khỏe, CLI lỗi | Context/env sai | `context ls`, `DOCKER_HOST` | `sudo docker` mặc định |
| SSH remote auth failed | Key/agent/host access | SSH test, host key, identity | Disable SSH host key checking |
| SSH được nhưng remote socket denied | Remote user không có quyền daemon | Remote `id`/socket/daemon | Thêm group ở laptop local |
| TLS x509 error | CA/SAN/expiry/time mismatch | Host, CA, cert metadata | Bỏ verify TLS |
| TCP 2375 chỉ chạy khi bỏ TLS | Insecure Docker API | Bảo vệ daemon, SSH/mTLS | Public `0.0.0.0:2375` |
| Compose config OK, up lỗi | YAML OK, daemon unreachable | `docker compose config`, `docker version` | Thay Compose YAML bừa |
| CI DooD permission denied | Socket mount/GID mismatch | inspect mount, user/group | Privileged runner / chmod 666 |
| CI DinD cannot connect | Sidecar daemon/endpoint/TLS chưa ready | Service logs, Docker vars | Tắt TLS toàn pipeline |
| `~/.docker/config.json` permission denied | CLI config owner sai | `ls -ld ~/.docker` | Xóa config/credential không backup |
| Đổi context thì container “mất” | Đang xem daemon khác | `context show`, `docker info` | Prune hoặc recreate không đối chiếu |

### 17.1. Checklist tối thiểu có thể copy vào runbook

~~~bash
# Chạy trên Linux/macOS/WSL; tập lệnh chỉ đọc.
docker --version
docker context show
docker context ls
docker version
docker info

printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
printf 'DOCKER_CONTEXT=%s\n' "$DOCKER_CONTEXT"

# Chỉ khi endpoint thật là Unix socket này:
ls -l /var/run/docker.sock
id
id -nG

# Chỉ trên Linux host rootful dùng systemd:
systemctl status docker.service --no-pager
systemctl status docker.socket --no-pager
journalctl -u docker.service -b --no-pager -n 100
~~~

**Không thực hiện toàn bộ một cách máy móc trên mọi platform.** Nếu endpoint là `ssh://`, `tcp://`, `npipe://` hay rootless user socket, chọn nhánh tương ứng.

### 17.2. Tiêu chí khôi phục thành công

Không chỉ nhìn thấy lệnh `docker ps` trả exit code 0 một lần. Xác nhận:

- Client và daemon đang dùng **đúng endpoint/context** được cấp phép.
- Server version/API hiển thị trong `docker version`/`docker info`.
- User/session/CI runner có **đúng quyền cần thiết**, không được cấp rộng hơn.
- Service health/daemon logs ổn định; không có restart loops.
- Chạy được read-only `docker ps`; nếu Compose/Buildx cần, thử đúng đường làm việc đó.
- Các containers/images/volumes trong **đúng daemon/project** vẫn hiện diện và hoạt động.
- Không phát sinh public TCP Docker API, world-writable Unix socket hoặc private key bị lộ.
- Lưu lại root cause, thay đổi đã làm và phương án rollback/security review.

## 18. Chỉ dẫn cho quản trị viên khi phải thay đổi cấu hình

Phần này **không phải bước chạy lab tự động**. Đây là những quyết định có tác động lớn cần người sở hữu host duyệt.

| Hành động | Tác động | Điều kiện trước khi làm |
| --- | --- | --- |
| `systemctl start docker` | Khởi động daemon nếu đang dừng | Xác nhận đúng host, logs, workloads và ownership |
| `systemctl restart docker` | Có thể gián đoạn daemon/workloads | Maintenance/incident plan, live-restore/runtime semantics |
| Thêm user vào docker group | Cấp quyền root-level Docker API rootful | Phê duyệt access control, audit |
| Đổi daemon `hosts`/`-H` | Thay kênh Docker API, có thể gây conflict/start failure | TLS/network policy và rollback |
| Thay quyền/ACL socket | Ảnh hưởng mọi client có thể kết nối | Nguồn tạo socket, least privilege, audit |
| Sửa rootless session/linger | Đổi lifecycle user daemon | Owner của user service, security policy |
| Đổi Docker Desktop backend/WSL integration | Có thể đổi VM/daemon đang nhìn thấy | Backup images/volumes, biết backend |
| Import/export context | Có thể mang theo TLS materials | Quản lý secrets và phân quyền file |
| Gắn Docker socket vào CI | Cho job điều khiển daemon host | Isolation, trust level, runtime policy |

**Đừng gộp tất cả thay đổi trong một lần**. Chữa được lỗi nhờ mở mọi quyền là dấu hiệu giảm bảo mật, không phải một root cause analysis thành công.

## 19. Câu hỏi tự kiểm tra

1. **Docker CLI có phải daemon không?** Không; CLI là client gửi yêu cầu tới Docker daemon.
2. **`docker context ls` có thường cần daemon chạy không?** Không; nó chủ yếu đọc cấu hình client.
3. **`docker version` có Client nhưng Server lỗi nói điều gì?** CLI chạy được, endpoint/daemon chưa truy cập được.
4. **Lỗi `permission denied` ở Unix socket có tự chứng minh daemon stopped không?** Không.
5. **`no such file or directory` tại socket cần kiểm tra gì?** Endpoint path, daemon state, rootless/WSL/context.
6. **`docker context use` có tác động gì?** Đổi default context persistent của CLI config.
7. **Cách chọn context chỉ cho một command?** `docker --context TEN_CONTEXT ...`.
8. **`DOCKER_CONTEXT` và `DOCKER_HOST` khi cùng đặt thì cần hiểu gì?** `DOCKER_CONTEXT` ưu tiên trong quy tắc Docker CLI.
9. **Tại sao cùng laptop có thể thấy danh sách container khác nhau?** CLI đang kết nối các Docker daemons khác nhau.
10. **`srw-rw---- root docker` cho ai kết nối?** Owner root và group docker theo DAC, nếu các ràng buộc khác cho phép.
11. **Vì sao `id -nG` quan trọng hơn việc chỉ nhìn `getent group`?** Nó phản ánh group hiệu lực của user/session được kiểm tra.
12. **Vì sao sau `usermod -aG docker` vẫn có thể denied?** Phiên login/process chưa nhận group mới.
13. **Nhóm docker rootful có đặc quyền gì?** Quyền quản lý Docker daemon gần tương đương root trên host.
14. **Vì sao không `chmod 666 /var/run/docker.sock`?** Nó có thể cấp Docker API rootful cho nhiều user local không được duyệt.
15. **Vì sao `touch docker.sock` không giải quyết socket missing?** File thường không phải listening Unix socket của daemon.
16. **`sudo docker info` có thể che vấn đề gì?** User permission và CLI HOME/context khác.
17. **`~/.docker/config.json` permission denied có giống docker.sock denied không?** Không; một bên CLI config file, bên kia daemon socket.
18. **Daemon `docker.service` inactive có đủ kết luận daemon không sẵn sàng không?** Chưa; xem socket activation/daemon context.
19. **Đọc logs daemon qua systemd bằng lệnh gì?** `journalctl -u docker.service -b`.
20. **Rootless Docker thường dùng socket ở đâu?** `$XDG_RUNTIME_DIR/docker.sock`, không mặc định `/var/run/docker.sock`.
21. **Thêm group docker có phải cách sửa rootless daemon endpoint sai không?** Không.
22. **Windows Docker CLI thường dùng transport gì?** Named pipe `npipe://...` hoặc endpoint theo context.
23. **docker-users có bắt buộc cho mọi Docker Desktop Linux-WSL user không?** Không; tùy backend/installation mode.
24. **Docker Desktop backend/WSL integration có thể làm gì?** Quyết định CLI/SDK dùng endpoint/socket nào.
25. **SSH context đã login được nhưng remote socket denied cần sửa ở đâu?** User/daemon/socket trên host remote.
26. **Port TCP 2375 có an toàn để public không?** Không khi Docker API không được bảo vệ.
27. **TLS private key dùng để điều khiển Docker daemon cần bảo vệ ra sao?** Như credential quản trị đặc quyền.
28. **`docker compose config` OK có nghĩa `docker compose up` sẽ được không?** Không; `up` cần daemon accessible.
29. **Docker-in-Docker và Docker-outside-of-Docker khác nhau?** Một bên có daemon riêng, bên kia dùng daemon host/remote.
30. **Tại sao không mount socket cho CI job untrusted?** Có thể cấp quyền điều khiển host Docker daemon.
31. **Một `connection refused` có giống `permission denied` không?** Không; cần kiểm tra listener/transport và ACL tương ứng.
32. **Một restart dockerd có thể ảnh hưởng containers không?** Có thể; tùy runtime/live-restore và cấu hình host.
33. **Khi Docker CLI lỗi, có nên chạy `docker system prune` không?** Không; không giải quyết kết nối và có thể mất artifact/dữ liệu.
34. **Điều gì cần ghi trong incident report?** Endpoint/context, user/session, error, host logs, root cause, thay đổi và kiểm chứng.
35. **Tiêu chí sửa lỗi tốt là gì?** CLI kết nối đúng daemon với đúng quyền tối thiểu, không đánh đổi an toàn của host.

## 20. Tài liệu tham khảo chính thức

- [Docker Docs – Troubleshoot the Docker daemon](https://docs.docker.com/engine/daemon/troubleshoot/): daemon status, `DOCKER_HOST`, startup failures và logs.
- [Docker Docs – Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): context list/inspect, endpoint và overrides.
- [Docker Docs – docker context use](https://docs.docker.com/reference/cli/docker/context/use/): default context persistent vs one-off command.
- [Docker Docs – Docker CLI reference](https://docs.docker.com/reference/cli/docker/): `--host`, `--context`, Unix/SSH/TCP/npipe endpoints.
- [Docker Docs – Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): daemon socket, group docker và rủi ro root-level privileges.
- [Docker Docs – Rootless mode](https://docs.docker.com/engine/security/rootless/): rootless daemon, user namespaces và rootless socket.
- [Docker Docs – Rootless troubleshooting](https://docs.docker.com/engine/security/rootless/troubleshoot/): user services, environment và rootless diagnostics.
- [Docker Docs – Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): SSH/mTLS, TLS certificates và security boundaries.
- [Docker Docs – Docker daemon configuration overview](https://docs.docker.com/engine/daemon/): daemon.json, CLI flags và conflicts.
- [Docker Docs – Docker Desktop WSL 2](https://docs.docker.com/desktop/features/wsl/): WSL integration, Docker VMM và daemon socket khác biệt.
- [Docker Docs – Docker Desktop Windows permissions](https://docs.docker.com/desktop/setup/install/windows-permission-requirements/): installer mode, docker-users và privileged helpers.
- [Docker Docs – Docker Desktop troubleshooting](https://docs.docker.com/desktop/troubleshoot-and-support/troubleshoot/topics/): những lỗi Desktop, Windows access và diagnostics.
- [Docker Docs – Compose CLI](https://docs.docker.com/reference/cli/docker/compose/): Compose dùng Docker contexts và daemon API.
- [Docker Docs – Docker Engine API](https://docs.docker.com/reference/api/engine/): API mà Docker CLI gửi tới daemon.

**Mô hình ghi nhớ:** Lỗi Docker CLI trước hết phải phân loại **CLI → context/environment → endpoint/transport → quyền socket → daemon service/API**. `docker context ls` cho biết **client định kết nối đâu**, `docker version`/`docker info` kiểm tra **daemon có phản hồi không**, `stat`/`id`/systemd logs phân biệt **socket permissions** với **daemon chưa chạy**. Rootless Docker, Docker Desktop/WSL và remote SSH/TLS **không dùng cùng socket mặc định**. Giải pháp an toàn là **chỉnh đúng nguyên nhân với quyền tối thiểu**, không `chmod 666 docker.sock`, không public Docker TCP API 2375, không dùng `--privileged` để chữa sự cố truy cập.
