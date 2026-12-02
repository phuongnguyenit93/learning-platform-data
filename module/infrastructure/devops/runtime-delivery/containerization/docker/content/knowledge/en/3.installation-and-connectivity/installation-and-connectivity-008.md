# Quyền truy cập Docker socket và ý nghĩa của nhóm docker

Khi gõ `docker ps`, `docker build` hoặc `docker compose up`, Docker CLI thường **không trực tiếp tạo container**. Nó gửi yêu cầu đến **Docker Engine API**; thành phần `dockerd` xử lý yêu cầu và phối hợp với các thành phần runtime để thực hiện thao tác. Trên Linux với Docker Engine chạy ở chế độ thông thường (*rootful*), kênh giao tiếp mặc định là Unix socket `/var/run/docker.sock`.

Ai có thể kết nối đến socket này thì có thể yêu cầu daemon quản lý image, container, mạng và volume. Vì thế, **quyền truy cập Docker socket là quyền quản trị Docker Engine**, có tác động trực tiếp đến bảo mật hệ điều hành host. Nhóm Linux có tên `docker` thường được dùng để cấp quyền đó cho người dùng không cần gõ `sudo` trước mỗi lệnh. Tuy nhiên, việc thêm người dùng vào nhóm `docker` trên daemon chạy bằng root **trao đặc quyền gần tương đương root trên host**; nó không phải một cách giảm quyền.

Bài học thuộc chương **Cài đặt và kết nối** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Việc hiểu quyền truy cập socket là nền tảng để cấu hình Docker Engine, dùng Dockerfile/BuildKit và Compose, quản trị container, network, volume, giới hạn tài nguyên, kiểm soát chuỗi cung ứng và xử lý các lỗi triển khai.

## 1. Docker CLI, daemon và socket liên hệ ra sao?

```mermaid
flowchart LR
    U["Người dùng / CI job"] --> CLI["Docker CLI<br/>docker, docker compose"]
    CLI -->|"HTTP API qua Unix socket"| S["/var/run/docker.sock<br/>quyền OS"]
    S --> D["dockerd<br/>Docker Engine API"]
    D --> CT["Container / Image"]
    D --> NV["Network / Volume"]
    D --> BK["Builder / BuildKit"]
```

- **Docker CLI** là chương trình khách. Cài riêng CLI không có nghĩa máy đã có daemon Docker hoạt động.
- **Docker daemon (`dockerd`)** là dịch vụ nhận API request và quản lý tài nguyên Docker. Daemon rootful thường chạy với quyền `root`.
- **Unix domain socket** là một đầu cuối giao tiếp liên tiến trình trên cùng hệ thống, được biểu diễn bằng đường dẫn tệp. Nó không phải tệp văn bản chứa dữ liệu container.
- **Quyền của socket** xác định tiến trình nào được phép kết nối đến API cục bộ. Trên Linux, chủ sở hữu, group, mode và có thể cả ACL/chính sách bảo mật bổ sung quyết định quyền truy cập thực tế.

Ví dụ, lệnh:

```bash
docker ps
```

thường khiến CLI yêu cầu daemon trả về danh sách container. Việc chỉ chạy `docker --version` thì khác: lệnh đó chỉ in phiên bản CLI, **không chứng minh daemon đang chạy hoặc socket có thể truy cập**.

Đường dẫn thường thấy trên Linux là `unix:///var/run/docker.sock`; `/var/run` trên nhiều bản phân phối trỏ đến `/run`. Đây là **giá trị mặc định thường gặp**, không phải quy định bắt buộc với mọi cấu hình: Docker context, biến môi trường, rootless mode, Docker Desktop hoặc kết nối từ xa có thể chọn endpoint khác.

## 2. Vì sao socket có owner `root` và group `docker`?

### 2.1. Quyền của Unix socket trên Linux

Một cấu hình Docker Engine rootful phổ biến tạo socket với quyền tương tự:

```text
srw-rw---- 1 root docker ... /var/run/docker.sock
```

Cách đọc:

| Thành phần | Ý nghĩa |
| --- | --- |
| `s` đầu dòng | Đây là **socket**, không phải tệp thường |
| `rw-` đầu tiên | Owner (thường `root`) có quyền đọc/ghi |
| `rw-` thứ hai | Các tiến trình có group hiệu lực thích hợp (thường `docker`) có quyền đọc/ghi |
| `---` cuối | Người dùng khác không có quyền từ các bit mode đó |
| `root docker` | Tên owner và group của socket tại thời điểm kiểm tra |

Khi quyền biểu diễn bằng số, `660` tương ứng `rw-rw----`. Đây chỉ là **ví dụ điển hình**: quyền thật có thể khác theo cách cài đặt, systemd socket activation, daemon configuration, ACL hoặc cơ chế vận hành của nền tảng.

Trên Linux, kiểm tra mà chưa thay đổi gì:

```bash
ls -l /var/run/docker.sock
stat -c '%F | owner=%U | group=%G | mode=%a' /var/run/docker.sock
id -nG
```

Lệnh `id -nG` hiển thị các group có hiệu lực trong **phiên shell hiện tại**, giúp biết tiến trình CLI mới chạy từ shell này có được hưởng quyền group hay không. Nếu hệ thống dùng quyền ACL hoặc chính sách bảo mật bổ sung, chỉ nhìn mode và tên group chưa đủ để giải thích mọi trường hợp.

### 2.2. Group `docker` có chức năng gì?

`docker` là một **nhóm người dùng của hệ điều hành Linux**, không phải một Docker role có quyền giới hạn kiểu “chỉ đọc container” hoặc “chỉ build image”. Trong cấu hình rootful phổ biến, socket cho phép thành viên nhóm `docker` gửi request đến toàn bộ Docker Engine API theo khả năng daemon hỗ trợ.

Hãy phân biệt ba khái niệm:

| Khái niệm | Ý nghĩa |
| --- | --- |
| Người dùng nằm trong group `docker` | Thông tin nhóm Linux; có thể giúp tiến trình của người đó kết nối socket thuộc group này |
| Daemon Docker chạy bằng `root` | Daemon có quyền mạnh trên host và thực hiện API request nhận được |
| Container chạy bằng người dùng không phải root | Quyền của tiến trình **bên trong container**; không đồng nghĩa CLI trên host đã bị hạn chế quyền đối với daemon |

**Điểm quyết định:** Thêm người dùng vào nhóm `docker` giúp người đó điều khiển daemon rootful mà không cần nhập mật khẩu `sudo` cho từng lệnh. Điều đó **không khiến daemon chạy dưới tài khoản người dùng đó**, và cũng **không làm quyền của họ thấp hơn root trong phạm vi Docker API**.

### 2.3. Tại sao nói nhóm `docker` có đặc quyền tương đương root?

Docker Engine rootful có thể thực hiện những hành động quản trị rất mạnh, chẳng hạn tạo container với cấu hình mount, quyền, namespace và thiết bị ảnh hưởng đến host. Người được quyền gửi lệnh Docker API có thể yêu cầu daemon thực hiện các thao tác có tác động lên tài nguyên host. Vì vậy, Docker chính thức cảnh báo rằng nhóm `docker` trao **root-level privileges**.

Ví dụ về hệ quả bảo mật, ở mức khái niệm:

- Tài khoản được điều khiển daemon có thể yêu cầu tạo container truy cập các đường dẫn host nếu cấu hình và chính sách daemon cho phép.
- Một công cụ CI/CD có quyền với socket có thể tạo hoặc xóa container, quản lý volume và tác động đến tài nguyên Docker của các dự án khác dùng chung daemon.
- Khi tài khoản của một developer bị chiếm quyền, kẻ tấn công có thể tận dụng quyền truy cập socket để mở rộng ảnh hưởng đến máy host.
- Bật user không phải root **bên trong container** không làm an toàn một quy trình mà bản thân ứng dụng trong container có thể điều khiển rootful Docker daemon qua socket.

Không nên cấp quyền vào nhóm `docker` một cách đại trà trên máy dùng chung, máy build chạy code không tin cậy hoặc host production. Phải xem quyền này là một đặc quyền quản trị host, rồi quyết định cấp phát, ghi nhận và thu hồi tương ứng.

## 3. Cấp quyền dùng Docker mà không cần `sudo`: thực hiện có chủ đích

Trên **máy Linux có Docker Engine rootful do bạn quản trị**, nếu tổ chức đã quyết định cho phép tài khoản có quyền quản trị Docker, có thể cấu hình group theo trình tự sau.

### Bước 1. Xác định endpoint và kiểm tra group hiện tại

```bash
docker context show
docker context ls
ls -l /var/run/docker.sock
id -nG
getent group docker
```

Nếu `getent group docker` không tìm thấy group, hãy kiểm tra cách Docker đã được cài đặt và chế độ daemon đang dùng. Nhiều bộ cài Docker Engine tạo sẵn group `docker`. Chỉ trong trường hợp thực sự cần group này và bạn có quyền quản trị host mới tạo group:

```bash
sudo groupadd docker
```

Không chạy `groupadd` nếu nhóm đã tồn tại. Cần xác minh socket thực tế do group nào sở hữu; tên `docker` tự nó không bảo đảm tương thích với một endpoint tùy chỉnh.

### Bước 2. Thêm tài khoản đã được phê duyệt

Đối với tài khoản đăng nhập hiện tại:

```bash
sudo usermod -aG docker "$USER"
```

- `-G docker` chỉ định nhóm bổ sung muốn cấu hình.
- `-a` là **append**: giữ các nhóm bổ sung khác của người dùng. Bỏ `-a` có thể vô tình thay thế danh sách nhóm bổ sung hiện tại.
- `"$USER"` là tên người dùng môi trường shell đang chạy; trước khi thực thi trên hệ thống quản trị từ xa, xác minh tài khoản mục tiêu thực sự là người cần được cấp quyền.

Đây là một thay đổi quyền hệ điều hành có tác động lâu dài. Không tự chạy nó để “chữa nhanh” lỗi socket trên máy sản xuất hoặc máy chia sẻ nếu chưa được cấp quyền tương ứng.

### Bước 3. Mở phiên đăng nhập mới

Sau khi chạy `usermod`, các tiến trình hiện tại thường vẫn giữ danh sách group đã được kernel gán lúc chúng được tạo. Vì vậy, **chỉ sửa dữ liệu group không tự cập nhật group của mọi shell đang mở**.

Đăng xuất rồi đăng nhập lại, mở terminal/SSH session mới và kiểm tra:

```bash
id -nG
docker version
docker info
```

Trên một số môi trường phát triển Linux, `newgrp docker` có thể mở một shell mới với group vừa cập nhật:

```bash
newgrp docker
```

Cần hiểu rằng `newgrp` tác động đến shell/process mới, không tự đổi group của mọi tiến trình đang chạy trước đó. Khi dùng VM, có thể cần khởi động lại phiên VM nếu hệ thống đăng nhập chưa nạp group đúng cách.

### Bước 4. Xác nhận daemon được truy cập đúng

```bash
docker version
docker ps
```

Nếu hiện cả phần **Client** và **Server** trong `docker version`, CLI đã giao tiếp được với daemon mục tiêu. `docker ps` trả về danh sách container (có thể trống) chứng minh request đã hoàn tất. Nếu kết nối không thành công, **chưa nên tiếp tục sửa quyền socket** trước khi xác định chính xác endpoint, daemon và lỗi.

> **Ghi nhớ:** `sudo docker ...` là cách chạy Docker CLI với quyền nâng cao trên host; `docker` group giúp một tài khoản gọi daemon rootful mà không cần `sudo`. Cả hai đều là những cơ chế trao quyền mạnh. **Rootless Docker** là một mô hình kiến trúc khác, được trình bày ở phần sau.

## 4. Docker socket không phải là tệp được phép cấp quyền tùy tiện

### 4.1. Vì sao không nên dùng `chmod 666 /var/run/docker.sock`?

`666` có nghĩa **mọi người dùng cục bộ** đều có quyền đọc/ghi đối với socket (nếu không bị ràng buộc bởi các cơ chế bảo mật khác). Trên daemon rootful, điều này có thể trao quyền điều khiển Docker Engine cho tài khoản không được phép quản trị host.

Không sử dụng các cách xử lý lỗi kiểu:

```text
chmod 666 /var/run/docker.sock
chmod 777 /var/run/docker.sock
```

Đó không phải là cấu hình an toàn. Ngoài ra, Docker hoặc systemd có thể tạo lại socket khi dịch vụ khởi động, khiến việc chỉnh mode thủ công không bền vững.

Nếu socket có owner/group/mode khác dự kiến, hãy **xác định đơn vị tạo và quản lý socket** (daemon, service/socket unit, Docker Desktop, rootless daemon, v.v.) trước khi thay đổi cấu hình. Tránh lệnh đổi owner/chmod hàng loạt trong thư mục dữ liệu Docker vì có thể gây hỏng quyền và trạng thái runtime.

### 4.2. Mount Docker socket vào container mang lại quyền gì?

Một số pipeline CI, môi trường phát triển hoặc công cụ giám sát dùng cấu hình mount kiểu:

```yaml
services:
  automation:
    image: example/automation:1.0
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock
```

Đây là **cấu hình minh họa**, không phải khuyến nghị chạy nguyên mẫu. Nếu container có đủ quyền hệ điều hành để kết nối socket, ứng dụng trong container có thể gửi Docker API request tới **daemon của host**, chứ không chỉ quản lý container hiện tại. Quyền thực tế phụ thuộc owner/group, UID/GID, user namespace, ACL và chính sách host; tên group trong container không nhất thiết có cùng GID với group của socket trên host.

**Gắn `:ro` vào socket mount không biến Docker API thành chỉ đọc.** `ro` điều chỉnh thao tác filesystem trên bind mount; khi một tiến trình vẫn kết nối được vào Unix socket, nó có thể gửi API request có tác dụng thay đổi trạng thái. Để hạn chế thao tác ở mức API cần biện pháp kiểm soát API/authz độc lập và thiết kế phù hợp.

Trong thực tế nên cân nhắc:

- Không mount socket cho container chỉ cần đọc cấu hình, gửi log hoặc chạy ứng dụng thông thường.
- Coi image/container nhận socket như thành phần có đặc quyền; kiểm soát nguồn image, code và secret đi kèm.
- Tách runner có đặc quyền khỏi job chạy mã không tin cậy; giới hạn phạm vi host và tài nguyên có thể bị ảnh hưởng.
- Khi cần điều khiển Docker, dùng một dịch vụ trung gian có kiểm soát chức năng, cơ chế xác thực/ủy quyền hoặc builder độc lập phù hợp, thay vì cấp API đầy đủ cho mọi job.
- Kiểm toán các bind mount tới socket trong `docker run`, Docker Compose và template CI/CD, đặc biệt ở môi trường production.

### 4.3. Socket cục bộ và Docker API từ xa khác nhau

Docker CLI có thể kết nối Engine theo nhiều cách:

| Kiểu endpoint | Ví dụ | Nhận xét về quyền truy cập |
| --- | --- | --- |
| Unix socket cục bộ | `unix:///var/run/docker.sock` | Quyền tệp/group/ACL trên host thường là yếu tố đầu tiên |
| Unix socket rootless | `unix:///run/user/1000/docker.sock` | Thường thuộc người dùng chạy rootless daemon; đường dẫn thay theo UID |
| SSH | `ssh://docker-user@host.example.com` | Cần xác thực SSH và **quyền truy cập Docker Engine trên máy đích** |
| TCP có TLS xác thực hai chiều | Thường dùng port `2376` | Phụ thuộc cấu hình TLS, chứng chỉ khách và chính sách mạng |
| TCP không mã hóa/không xác thực | Thường dùng port `2375` | Rất nguy hiểm khi mở tới các mạng không tin cậy; tránh phơi bày daemon |
| Windows named pipe | `npipe:////./pipe/docker_engine` | Cơ chế quyền khác Linux Unix socket |

`DOCKER_HOST` hoặc Docker context có thể trỏ CLI tới daemon khác. Thao tác thêm tài khoản vào group `docker` **trên máy hiện tại** không giúp điều khiển một daemon từ xa nếu account/SSH/certificate trên **máy đích** chưa có quyền tương ứng.

## 5. Khi nào nên chọn Rootless Docker?

Với **Docker Engine rootful**, thêm người dùng vào `docker` group chỉ thay đổi cách truy cập API; daemon vẫn chạy với quyền root. **Rootless mode** chạy cả daemon và container trong mô hình user namespace phù hợp, dưới tài khoản không phải root, nhằm giảm tác động của lỗ hổng daemon/runtime tới host.

| Tiêu chí | Rootful Engine + group `docker` | Rootless Engine |
| --- | --- | --- |
| Daemon chạy dưới ai? | Thường là root | Tài khoản người dùng không phải root |
| Mục đích của group `docker` | Cho phép gọi socket quản trị daemon rootful | Thường không cần nhóm `docker` của daemon rootful để truy cập socket riêng |
| Đường dẫn socket thường gặp | `/var/run/docker.sock` | `/run/user/<UID>/docker.sock` |
| Rủi ro chính | Người có API access có thể đạt quyền tương đương root của host | Giảm đặc quyền của daemon; vẫn phải bảo vệ socket và tài khoản sở hữu |
| Giới hạn vận hành | Phụ thuộc chính sách host, cgroup, network, mount | Có thêm yêu cầu user namespace, UID/GID mapping; một số tính năng network/resource cần cấu hình hoặc hỗ trợ đặc biệt |

Rootless không có nghĩa không cần quản lý quyền: ai điều khiển được socket rootless có thể tác động mạnh đến các container, image, volume và dữ liệu mà tài khoản rootless sở hữu. Lựa chọn kiến trúc phải xét nhu cầu bind privileged ports, networking, cgroups, storage và môi trường CI.

Đối với máy Linux được cấu hình rootless, có thể quan sát endpoint bằng:

```bash
docker context ls
docker context inspect rootless
id -u
systemctl --user status docker
```

`rootless` là tên context thường do công cụ cài đặt rootless tạo ra, **không bảo đảm hiện diện trên mọi máy**. Phần cài đặt rootless cần đáp ứng điều kiện như user namespace, `newuidmap`/`newgidmap` và subordinate UID/GID; không nên chuyển đổi daemon trên production chỉ để sửa lỗi `permission denied` tức thời.

## 6. Chẩn đoán lỗi Docker socket theo đúng lớp vấn đề

Một thông báo phổ biến là:

```text
permission denied while trying to connect to the Docker daemon socket at unix:///var/run/docker.sock
```

Đây thường là dấu hiệu **tiến trình CLI không có quyền truy cập socket được chọn**, nhưng muốn xác nhận nguyên nhân cần đọc endpoint, quyền socket và group hiệu lực.

### 6.1. Quy trình kiểm tra an toàn trên Linux

Các lệnh sau chủ yếu chỉ **đọc trạng thái**:

```bash
# 1. Kiểm tra CLI đang trỏ tới đâu
docker context show
docker context ls

# 2. Kiểm tra thiết lập endpoint qua environment
printenv DOCKER_HOST
printenv DOCKER_CONTEXT

# 3. Kiểm tra tài khoản và group đang thực sự có hiệu lực
whoami
id -nG

# 4. Chỉ kiểm tra socket mặc định nếu endpoint đang dùng là đường dẫn này
ls -l /var/run/docker.sock
stat -c '%F %U:%G %a %n' /var/run/docker.sock

# 5. Kiểm tra có truy cập daemon được không
docker version
docker info
```

Nếu endpoint không phải `/var/run/docker.sock`, cần kiểm tra **đúng endpoint** trước khi kết luận. Trên host dùng systemd với rootful Docker Engine, các lệnh sau có thể giúp kiểm tra dịch vụ:

```bash
systemctl status docker --no-pager
systemctl status docker.socket --no-pager
```

Hai đơn vị này có thể không cùng tồn tại hoặc không được dùng trên mọi bản phân phối. Với rootless Docker, thường kiểm tra dịch vụ của user:

```bash
systemctl --user status docker --no-pager
```

Các lệnh `systemctl` không phù hợp nếu Docker daemon do Docker Desktop, WSL integration, VM manager, container khác hoặc hệ thống không dùng systemd quản lý.

### 6.2. Bảng phân biệt nguyên nhân và hướng xử lý

| Hiện tượng | Khả năng liên quan | Cách xác định và xử lý |
| --- | --- | --- |
| `docker --version` in phiên bản nhưng `docker ps` lỗi | CLI có mặt nhưng API chưa truy cập được | Chạy `docker version`, `docker context ls`, `docker info` |
| `permission denied` tại Unix socket | User/group/ACL/chính sách bảo mật không cho kết nối | Kiểm tra `id -nG`, `ls -l`, `stat`, và quyền endpoint thực tế |
| Đã chạy `usermod -aG` nhưng vẫn bị từ chối | Phiên shell cũ chưa nạp danh sách nhóm mới | Mở phiên login mới; kiểm tra `id -nG` tại shell đang chạy |
| `Cannot connect to the Docker daemon` | Daemon chưa chạy, socket không sẵn sàng hoặc endpoint sai | Kiểm tra context/biến môi trường, sau đó trạng thái dịch vụ tương ứng |
| `no such file or directory` với socket | Đường dẫn không tồn tại tại endpoint đang dùng | Xác định daemon rootless/rootful/Desktop/remote; đừng tự tạo tệp `docker.sock` |
| Chỉ `sudo docker ps` hoạt động | Thường là vấn đề quyền socket rootful, nhưng CLI chạy bằng sudo có thể dùng context/config khác | So sánh endpoint và danh tính của hai phiên, rồi quyết định cơ chế cấp quyền theo chính sách |
| Docker Desktop/WSL hoạt động khác hướng dẫn Linux | Endpoint, VM hoặc cơ chế tích hợp khác Docker Engine trực tiếp trên Linux | Kiểm tra context và hướng dẫn của Docker Desktop/WSL |
| CI job có socket mount nhưng Docker API vẫn lỗi | UID/GID của tiến trình trong container, quyền socket hoặc daemon không khớp | So sánh GID số, user của tiến trình, mount và endpoint; không chữa bằng `chmod 666` |
| Docker API remote lỗi xác thực/transport | SSH, key, TLS certificate hoặc network đến daemon | Kiểm tra `docker context inspect`, SSH/TLS và quyền trên host đích |

**Thứ tự chẩn đoán:** *CLI đang nhắm đúng daemon nào? → endpoint có tồn tại không? → daemon có hoạt động không? → ai sở hữu endpoint? → tiến trình CLI có quyền kết nối không? → có lớp xác thực mạng/chính sách khác không?*

### 6.3. Trường hợp `~/.docker` bị sai owner

Nếu từng chạy Docker CLI với `sudo`, đôi khi thư mục cấu hình `~/.docker` hoặc một số tệp trong đó bị sở hữu bởi root, dẫn đến lỗi khi CLI của user đọc/ghi cấu hình. Đây là **lỗi quyền tệp cấu hình CLI**, khác với quyền của `/var/run/docker.sock`.

Có thể kiểm tra:

```bash
ls -ld "$HOME/.docker"
ls -l "$HOME/.docker"
```

Nếu xác nhận sai owner, người quản trị có thể điều chỉnh đúng owner và mode cho thư mục cấu hình cá nhân theo hướng dẫn Docker. Không xóa toàn bộ `~/.docker` một cách tùy tiện: nó có thể chứa context, cấu hình authentication và các thiết lập người dùng đang cần.

## 7. Kết nối Docker Engine từ xa mà không phơi bày socket

Ở môi trường DevOps, developer hoặc CI có thể quản lý daemon trên máy khác. Một cách thường được khuyến nghị là kết nối qua SSH:

```bash
docker context create remote-dev --docker "host=ssh://docker-user@host.example.com"
docker --context remote-dev info
```

`host.example.com` và `docker-user` là giá trị minh họa. Người dùng SSH trên host đích **vẫn phải có quyền gọi Docker daemon ở host đó**. `docker --context remote-dev info` thử kết nối bằng context chỉ định cho một lệnh, giúp tránh vô tình dùng nhầm daemon mặc định.

Nếu tổ chức yêu cầu kết nối qua mạng TCP, cần thiết lập xác thực và mã hóa TLS phù hợp, hạn chế truy cập bằng firewall và bảo vệ client key như thông tin quản trị nhạy cảm. Tránh mở daemon không xác thực ra `0.0.0.0:2375`: điều đó có thể làm lộ API quản trị host qua mạng.

Với hệ thống CI/CD, Dockerfile, BuildKit và Compose thường đều cần một backend build/Engine hoặc dịch vụ tương đương. Hãy xác định **job nào cần quyền gì**, máy nào đang chứa daemon và liệu job có đáng tin cậy để nắm quyền quản trị host hay không. Một Docker context có tên “production” không tự cấp cơ chế phân quyền: nó chỉ chọn đích kết nối.

## 8. Thực hành kiểm tra không thay đổi quyền hệ thống

Bài thực hành này nhằm **nhận diện chính xác người dùng, endpoint và cơ chế cấp quyền**, không tự ý thêm user vào nhóm `docker`. Dùng terminal trên Linux có Docker CLI.

### Bước 1. Xác định người dùng và group hiệu lực

```bash
whoami
id -u
id -nG
```

Ghi nhận user và các group của phiên hiện tại. Nếu có tên `docker`, kiểm tra tiếp socket tương ứng; **có group không đủ để kết luận CLI đang nhắm daemon rootful cục bộ**.

### Bước 2. Xác định endpoint

```bash
docker context show
docker context ls
printenv DOCKER_HOST
printenv DOCKER_CONTEXT
```

Nếu context trỏ SSH/TCP/rootless socket, hãy ghi lại endpoint thực tế. Đừng mặc định CLI đang dùng `/var/run/docker.sock`.

### Bước 3. Đọc quyền socket cục bộ, nếu đúng endpoint

```bash
ls -l /var/run/docker.sock
stat -c '%F | %U:%G | %a' /var/run/docker.sock
```

Nếu kết quả ví dụ là `socket | root:docker | 660`, bạn có thể giải thích: root hoặc tiến trình được hưởng quyền group `docker` thường có thể truy cập socket. Nếu đường dẫn không tồn tại, không thể suy ra Docker chưa cài: daemon có thể ở rootless context hoặc do Docker Desktop/VM quản lý.

### Bước 4. Kiểm tra API read-only

```bash
docker version
docker ps
```

`docker ps` là thao tác liệt kê container qua API. Kết quả trống nhưng không lỗi là **kiểm tra kết nối thành công**; danh sách trống chỉ nói rằng daemon đang được hỏi không có container đang chạy.

### Bước 5. Tự diễn giải một lỗi mẫu

Giả sử quan sát được:

```text
$ id -nG
devuser sudo

$ ls -l /var/run/docker.sock
srw-rw---- 1 root docker ... /var/run/docker.sock

$ docker ps
permission denied while trying to connect to the Docker daemon socket ...
```

Với rootful daemon cục bộ và không có ACL/chính sách khác, tiến trình `devuser` chưa thuộc group `docker` và cũng không là owner `root`, nên không có quyền kết nối qua các bit mode được hiển thị.

**Quyết định tiếp theo phụ thuộc chính sách hệ thống**: nếu đây là host do developer quản trị và quyền root-equivalent được phép cấp, quản trị viên có thể thêm user vào group `docker`; nếu là máy chia sẻ/production, nên dùng cơ chế truy cập được kiểm soát hoặc kiến trúc cô lập/rootless thích hợp.

## 9. Nguyên tắc vận hành và bảo mật cần nhớ

- **Quản lý quyền socket như quyền quản trị host.** Kiểm soát ai được thêm vào nhóm `docker`, ai có thể đăng nhập qua SSH và ai giữ chứng chỉ Docker API.
- **Không mở quyền đại trà** bằng `chmod 666` hoặc `chmod 777` cho `docker.sock`; tránh đưa socket vào container không tin cậy.
- **Kiểm tra context trước khi chạy lệnh thay đổi trạng thái**, nhất là khi nhiều daemon dùng chung một Docker CLI. Lệnh `docker rm`, `docker volume rm` hoặc `docker compose down` có thể tác động nhầm host.
- **Dùng Rootless Docker khi phù hợp** với yêu cầu tính năng và mức cô lập; nhớ đây là lựa chọn kiến trúc, không phải chỉ sửa chmod.
- **Không coi `:ro` của socket mount là API read-only**; áp dụng kiểm soát API thực sự nếu cần phân quyền chi tiết.
- **Phân biệt quyền socket với quyền bên trong container**: `USER` trong Dockerfile, `--user` của `docker run`, group trên host và nhóm bên trong container có vai trò khác nhau.
- **Ghi nhận người dùng và đích Engine trong quy trình CI/CD**, bảo vệ token, SSH key, TLS client key và metadata truy cập tương ứng.
- **Xác định đúng lỗi trước khi sửa quyền**: `permission denied` khác daemon chưa chạy, context sai hoặc kết nối mạng bị chặn.

### Câu hỏi tự kiểm tra

1. **Vì sao `docker --version` chạy được nhưng `docker ps` có thể lỗi?** Vì lệnh đầu chỉ cần CLI, lệnh sau cần giao tiếp với daemon qua endpoint được chọn.
2. **Nếu tài khoản thuộc nhóm `docker` trên host có daemon rootful, quyền đó có phải “chỉ dùng Docker, không dùng root” không?** Không. Nó có thể trao khả năng tương đương quản trị root qua Docker API.
3. **Tại sao `usermod -aG docker` xong mà phiên SSH cũ vẫn lỗi?** Vì group được gán cho tiến trình khi tạo phiên; mở phiên đăng nhập mới hoặc shell phù hợp mới nhận group cập nhật.
4. **Mount socket vào container với `:ro` có chặn API thay đổi container không?** Không. Chế độ mount read-only không phải bộ lọc HTTP API.
5. **Rootless mode khác group `docker` ở điểm nào?** Rootless chạy daemon và container dưới user namespace với daemon không phải root; group `docker` thường chỉ cho user không phải root quyền gọi daemon **vốn đang chạy bằng root**.
6. **Khi có lỗi `permission denied`, ba thông tin quan trọng cần kiểm tra đầu tiên là gì?** Endpoint/context CLI thực dùng, owner/group/mode của socket đó, và group hiệu lực của tiến trình gọi CLI.

## Tài liệu chính thức để tra cứu thêm

- [Docker Docs – Linux post-installation steps](https://docs.docker.com/engine/install/linux-postinstall/): quyền truy cập bằng nhóm `docker`, cách kích hoạt membership trong phiên mới và cảnh báo root-level privileges.
- [Docker Docs – Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): kết nối bằng SSH, TLS và các nguyên tắc bảo vệ endpoint Docker API.
- [Docker Docs – Rootless mode](https://docs.docker.com/engine/security/rootless/): sự khác biệt giữa daemon rootful và rootless cùng các điều kiện triển khai.
- [Docker Docs – Docker CLI](https://docs.docker.com/reference/cli/docker/): các kiểu endpoint `unix://`, `ssh://`, `tcp://`, `npipe://` và tùy chọn kết nối.

**Kết luận thực hành:** Hãy luôn trả lời được ba câu hỏi trước khi cấu hình Docker Engine: **CLI đang kết nối daemon nào, tiến trình nào được phép truy cập endpoint đó, và daemon có thể làm gì trên host?** Với rootful Docker Engine, nhóm `docker` giải quyết việc sử dụng CLI không cần `sudo` bằng cách cấp quyền truy cập socket ở mức quản trị. Cấp quyền này có chủ đích, bảo vệ socket và xác minh đúng context là nền tảng cho mọi thao tác Docker an toàn và có thể chẩn đoán được.
