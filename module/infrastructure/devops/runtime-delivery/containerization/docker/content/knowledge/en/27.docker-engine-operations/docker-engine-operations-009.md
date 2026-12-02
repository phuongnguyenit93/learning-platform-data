# Kết nối daemon từ xa qua SSH hoặc TLS được xác thực

Một nhóm DevOps chạy Docker Engine trên máy Linux riêng, còn kỹ sư quản trị dùng laptop để kiểm tra container, image, network và volume. Gõ `docker ps` trên laptop chỉ thấy container **của Docker Engine mà CLI hiện đang trỏ tới**, không nhất thiết là host production. Một thành viên muốn “điều khiển từ xa cho nhanh” bằng cách cho Docker daemon lắng nghe trên TCP và mở firewall rộng; người khác dùng SSH nhưng bỏ qua cảnh báo host key. Cả hai cách có thể đưa đặc quyền quản trị Docker vào tay người không phù hợp.

Để quản lý Docker Engine từ xa, người vận hành thường dùng **một trong hai đường truyền được xác thực**:

1. **SSH:** Docker CLI kết nối tới máy từ xa qua SSH, xác thực máy chủ bằng **host key** và người dùng bằng khóa/credential SSH; phiên SSH chuyển tiếp dữ liệu Docker Engine API tới socket Docker trên host. Đa số trường hợp **không cần bật cổng TCP của dockerd**.
2. **TLS xác thực hai chiều (mTLS):** Docker daemon chủ động cung cấp Engine API qua TCP với TLS; client **xác minh chứng chỉ máy chủ** và daemon **xác minh chứng chỉ client** được ký bởi CA mà nó tin cậy. Phải quản lý chứng chỉ, thời hạn, quyền cấp phát và firewall chặt chẽ.

Bài thuộc chương **Vận hành Docker Engine** của module Docker về Engine, image, container, mạng, volume, Dockerfile, BuildKit, Compose, kiểm soát tài nguyên, an toàn chuỗi cung ứng và xử lý lỗi khi vận hành. Trọng tâm là **thiết lập và kiểm chứng kết nối điều khiển daemon từ xa có xác thực**, thay vì chỉ làm cho `docker ps` chạy được.

**Mục tiêu:** hiểu luồng Docker client–daemon; biết khi nào chọn SSH hay mTLS; cấu hình `docker context` mà không lẫn host; nhận diện đặc quyền tương đương root khi truy cập Docker API; vận hành Compose/build/volume đúng host; thực hiện lab chỉ đọc an toàn; và chẩn đoán lỗi SSH/TLS mà không tắt cơ chế xác thực.

> **Nguyên tắc an toàn:** Docker Engine API là một **mặt phẳng điều khiển đặc quyền cao**. Kênh truyền được mã hóa chưa đủ: phải xác thực đúng bên, hạn chế người/ứng dụng được kết nối, quản lý khóa/chứng chỉ, cô lập mạng và kiểm tra phạm vi trước mọi thao tác ghi.

## 1. Docker client và daemon thực sự nằm ở đâu?

### 1.1. Kiến trúc điều khiển

Docker CLI là **client**; `dockerd` là tiến trình **daemon** xử lý Engine API để tạo/xóa container, mount volume, xây/kéo image, cấu hình network và nhiều thao tác khác. Docker Compose plugin cũng dùng Docker Engine API để quản lý một nhóm service.

~~~mermaid
flowchart LR
    USER["Người vận hành"] --> CLI["Laptop: docker CLI<br/>docker compose plugin"]
    CLI -->|"Socket local"| LOCAL["Docker Engine local<br/>hoặc Desktop VM/WSL"]
    CLI -->|"SSH đã xác thực"| SSH["SSH daemon trên host từ xa"]
    SSH --> SOCK["Unix socket Docker Engine"]
    CLI -->|"TCP + mTLS đã xác thực"| TLS["dockerd TCP listener<br/>chỉ mạng quản trị"]
    SOCK --> REMOTE["Docker Engine trên remote host"]
    TLS --> REMOTE
    REMOTE --> C["Containers / images / networks / volumes"]
~~~

Khi Docker CLI và daemon cùng máy Linux, client thường đi qua Unix socket:

~~~text
unix:///var/run/docker.sock
~~~

Trên Docker Desktop, client có thể kết nối đến Engine chạy trong Linux VM hoặc WSL thông qua cơ chế tích hợp của Desktop. Vì vậy **“Docker trên laptop” không có nghĩa container dùng trực tiếp kernel Windows/macOS**.

Đối với máy từ xa, chọn endpoint bằng một **Docker context**, tùy chọn `--host`/`-H` hoặc biến môi trường kết nối. Khi endpoint thay đổi, **toàn bộ tập container, image, network, volume, port và log mà lệnh thao tác cũng thay đổi**.

### 1.2. Lệnh nào chạy ở client, thao tác nào chạy tại Engine?

| Thành phần | Nơi thực hiện chính | Ví dụ |
|---|---|---|
| Parse lệnh `docker`/`docker compose` | Laptop/client | Chọn context, đọc nhiều Compose file, nội suy biến |
| Engine API | Docker daemon đích | `docker ps`, tạo container, inspect, logs |
| Container process | Host/VM của daemon | Ứng dụng Java chạy trong container |
| Image store | Host/VM của daemon hoặc image store liên quan | `docker images`, pull, layers |
| Named volumes | Storage mà daemon đích quản lý | `docker volume ls`, dữ liệu database |
| Bind mounts | Filesystem nhìn từ **daemon host** | `-v /srv/data:/data` |
| Published ports | Địa chỉ mạng của **daemon host** | `-p 127.0.0.1:18080:8080` |
| Build context | Nguồn từ client/build frontend, chuyển tới builder theo cấu hình | `docker build .`, Compose `build.context` |
| Build execution | Builder được chọn (local, remote, containerized…) | BuildKit/Buildx driver |

Một lệnh `docker --context remote-lab run ...` không tạo container trên laptop chỉ vì người dùng gõ từ laptop.

### 1.3. Tại sao đây là bài bảo mật?

Nếu một attacker điều khiển được một Docker API có đặc quyền rootful mà không có hạn chế phù hợp, attacker có thể tạo container với mount host, truy cập dữ liệu, chạy process đặc quyền hoặc thao tác tài nguyên khác. Quyền truy cập Docker daemon **thường tương đương quyền quản trị rất cao trên host**.

Đây là lý do không được công bố Docker TCP API không xác thực ra Internet hoặc chia sẻ client private key như một cấu hình vô hại.

## 2. Mô hình đe dọa khi kết nối Engine từ xa

Hãy phân biệt ba lớp kiểm soát:

1. **Xác thực server:** chắc chắn client đang nói chuyện với **đúng host/daemon** (SSH host key hoặc TLS server certificate).
2. **Xác thực client:** daemon chỉ nhận thao tác từ **người/công cụ được phép** (SSH user/key và quyền socket hoặc TLS client cert).
3. **Ủy quyền và giới hạn phạm vi:** identity đã xác thực được phép gọi **những API nào**, trên host nào, trong thời gian nào; thêm firewall, audit, host isolation và quy trình kiểm duyệt.

~~~mermaid
flowchart TD
    USER["Client Docker CLI"] --> AUTH1{"Đúng server?"}
    AUTH1 -->|"Không"| STOP["DỪNG: nghi mạo danh/MITM"]
    AUTH1 -->|"Có"| AUTH2{"Client được xác thực?"}
    AUTH2 -->|"Không"| STOP
    AUTH2 -->|"Có"| AUTHZ{"Được ủy quyền truy cập Engine?"}
    AUTHZ -->|"Không"| STOP
    AUTHZ -->|"Có"| API["Engine API: quyền rất cao"]
    API --> RUNTIME["Container / host resources"]
~~~

| Mối đe dọa | Sai lầm thường gặp | Biện pháp tương ứng |
|---|---|---|
| Nghe lén/giả mạo endpoint | Dùng TCP plaintext, tắt verify | SSH với host key hoặc mTLS với CA/SAN |
| Truy cập trái phép | Mở TCP API cho mọi IP, chia sẻ key | Firewall/VPN và identity riêng |
| Trộm credential | Lưu SSH private key/client TLS key trong repo/CI log | Secret store, file permissions, rotation |
| Server giả | Bỏ qua cảnh báo host key hoặc chấp nhận cert tùy ý | Xác minh fingerprint/chain ngoài băng |
| Client đã xác thực nhưng quyền quá rộng | Mọi client cert có toàn quyền Docker | Giới hạn người cấp chứng chỉ, policy/authorization layer |
| Gõ nhầm host production | Dùng context mặc định đã đổi | Dùng `--context` tường minh, preflight tên Engine |
| Ghi đè/xóa dữ liệu | `compose down --volumes` trên remote | Runbook, review, backup, hai bước phê duyệt |
| Mất dấu vết truy cập | Tài khoản SSH dùng chung, cert dùng chung | Danh tính riêng, audit và thời hạn credential |

**SSH/TLS bảo vệ kênh và xác thực**, nhưng **không tự giới hạn lệnh Docker có thể thực hiện**. Với Docker daemon rootful thông thường, một người có quyền truy cập socket/API rất có thể có quyền kiểm soát tương đương root đối với host.

## 3. Preflight chung: được phép quản lý host nào?

Trước khi tạo kết nối, người vận hành cần được cấp quyền trên **đúng môi trường**. Bài lab chỉ nên dùng host đào tạo hoặc Engine chuyên dụng, không dùng production thật để thử nghiệm.

### 3.1. Danh sách điều kiện

- Có tên DNS/IP và **hostname chính thức** của máy quản trị, không lấy từ tin nhắn lạ.
- Có SSH user hoặc client certificate đã được cấp theo quy trình.
- Có xác nhận **quyền thao tác Docker daemon**, không chỉ quyền SSH vào Linux.
- Engine đích đã được quản trị: cập nhật, logging, backup, network isolation.
- Biết host là Linux native, Linux VM/WSL của Docker Desktop hay remote builder riêng.
- Được phép truy cập mạng qua VPN/bastion/firewall theo chính sách.
- Biết lệnh **chỉ đọc** nào được phép thử; thao tác tạo/xóa container, volume, network cần quyền riêng.
- Không lưu key/cert vào Docker image, file Compose, Slack, ticket công khai hoặc source repository.
- Có kênh liên hệ nếu fingerprint SSH hoặc chứng chỉ TLS không khớp.

### 3.2. Bắt đầu bằng lệnh local để tránh nhầm

~~~bash
docker context ls
docker context show
docker version
~~~

`docker context ls` liệt kê context đã lưu **trên client**; `docker context show` cho biết context được chọn theo cấu hình hiện tại. Nhưng biến môi trường hoặc cờ CLI có thể ảnh hưởng endpoint thực của lệnh, nên khi vận hành môi trường quan trọng **hãy chỉ rõ `--context` và kiểm chứng output từ server**.

Kiểm tra biến điều khiển Docker trong Bash:

~~~bash
printf 'DOCKER_HOST=%s\n' "$DOCKER_HOST"
printf 'DOCKER_CONTEXT=%s\n' "$DOCKER_CONTEXT"
~~~

Nếu các biến có giá trị ngoài dự kiến, không vừa dùng `-H` vừa dùng `--context` theo cảm tính. Làm sạch môi trường lab hoặc chỉ định context dứt khoát theo cách vận hành của tổ chức.

## 4. SSH: đường truyền Docker Engine API qua một phiên đã xác thực

### 4.1. Luồng kết nối SSH

~~~mermaid
sequenceDiagram
    participant U as Docker CLI trên laptop
    participant S as SSH server trên remote
    participant D as Docker CLI/daemon socket trên remote
    U->>S: Kết nối SSH, xác minh host key
    S-->>U: Host identity đã được client xác nhận
    U->>S: Xác thực user bằng SSH key/credential
    S->>D: Chuyển tiếp Docker API qua remote docker CLI
    D-->>S: Engine API response
    S-->>U: Response qua kênh SSH được mã hóa
~~~

Trong thiết lập Docker CLI SSH phổ biến, endpoint dạng `ssh://user@host` sử dụng SSH để chuyển tiếp Docker API; **remote host thường cần có Docker CLI** và user đó phải truy cập được Docker Engine socket. Docker CLI có thể sử dụng cơ chế như `docker system dial-stdio` ở phía remote.

Ưu điểm chính: **không cần mở thêm cổng TCP cho dockerd**. SSH chạy trên cổng được tổ chức quản trị và có thể dùng key management, host key verification, bastion/ProxyJump, MFA hoặc policy SSH tùy hệ thống.

### 4.2. SSH không tự quyết định quyền Docker

Kết nối SSH thành công chỉ chứng minh identity SSH được cho phép đăng nhập/chạy lệnh. Để `docker ps` qua SSH thành công, user remote còn phải truy cập Docker daemon, thường qua Unix socket `/var/run/docker.sock`.

User trong nhóm `docker` trên Linux rootful thông thường có **quyền rất mạnh, gần tương đương root trên host**. **Không thêm mọi developer vào nhóm docker chỉ để “hết lỗi permission denied”.** Chỉ cấp quyền cho người/automation có trách nhiệm quản trị Engine và có kiểm soát tương ứng.

Với Rootless Docker hoặc user namespace có giới hạn, cơ chế socket/ownership và phạm vi đặc quyền có thể khác. Cần theo đúng cấu hình được tổ chức quản lý, không tự giả định socket rootless nằm ở đường dẫn mặc định `/var/run/docker.sock`.

## 5. Thiết lập SSH identity và host-key verification đúng cách

### 5.1. Dùng một SSH identity riêng cho môi trường quản trị

Với một máy lab `docker-lab.example.net` và user được cấp `deploy`, có thể dùng key riêng:

~~~bash
# Chỉ tạo nếu đường dẫn key CHƯA tồn tại và đã được phép cấp quyền.
ssh-keygen -t ed25519 \
  -f "$HOME/.ssh/id_ed25519_docker_lab" \
  -C "docker-lab-management"
~~~

Lệnh này là **mẫu thao tác trên client**, không bắt buộc nếu tổ chức đã cấp SSH key/certificate hoặc dùng SSO/bastion. Không ghi đè key đang sử dụng; bảo vệ private key bằng passphrase và secret/agent management phù hợp.

Public key được provision cho **đúng remote user** qua quy trình IAM đã phê duyệt. Không dùng ví dụ bài học làm lý do tự sửa `authorized_keys` hoặc cấp quyền Docker trên host chưa được giao quản trị.

### 5.2. Xác minh host key ngoài băng

Lần kết nối SSH đầu, client có thể hỏi có tin fingerprint của host không. Người vận hành phải xác minh fingerprint qua kênh đáng tin như CMDB/IT admin hoặc hồ sơ host provisioning, **không chỉ nhấn yes vì IP trông quen**.

Nếu client báo:

~~~text
WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!
~~~

**Dừng và kiểm tra.** Host có thể được tái cài, thay khóa hợp lệ, DNS đổi hoặc có nguy cơ man-in-the-middle. Không sửa bằng `StrictHostKeyChecking=no`, xóa toàn bộ `known_hosts` rồi kết nối lại không xác minh.

### 5.3. Tạo alias SSH rõ ràng trên client

Ví dụ **nội dung cấu hình đề xuất**, không phải file cần ghi trong repository:

~~~sshconfig
Host docker-lab
    HostName docker-lab.example.net
    User deploy
    IdentityFile ~/.ssh/id_ed25519_docker_lab
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    ForwardAgent no
~~~

`Host docker-lab` là alias được Docker CLI dùng. `IdentityFile` là **đường dẫn private key trên client**, không phải file trong container. Hostname và user là placeholder, phải thay bằng giá trị đã xác minh và được cấp quyền.

Không bật SSH agent forwarding mặc định cho host quản trị Docker. Nếu cần ProxyJump qua bastion, cấu hình trong SSH config do tổ chức quản lý, không tắt verify hoặc cấp key cho nhiều host tùy tiện.

### 5.4. Kiểm tra SSH và quyền Docker remote

~~~bash
# Chỉ chạy khi người học đã được cấp quyền trên host lab.
ssh -o BatchMode=yes docker-lab 'hostname'
ssh -o BatchMode=yes docker-lab 'command -v docker'
ssh -o BatchMode=yes docker-lab 'docker version'
~~~

Ba lệnh trên không tạo container. Lệnh thứ ba cần remote Docker CLI và socket permission. Nếu SSH thành công nhưng `docker version` lỗi permission, đó là bài toán **authorization tới Docker socket**, không phải lỗi host key.

Không tự động thêm `sudo` vào tất cả lệnh từ Docker context; cần cơ chế cấp quyền đúng của tổ chức. Docker SSH endpoint dự kiến gọi remote CLI theo cấu hình đã hỗ trợ, không phải tự động hỏi password sudo cho từng API request.

## 6. Docker context qua SSH: cách ưu tiên cho vận hành nhiều host

### 6.1. Tạo context được đặt tên rõ

Trên laptop dùng Docker CLI:

~~~bash
docker context create docker-lab-ssh \
  --description "Authorized Docker Engine training host over SSH" \
  --docker "host=ssh://docker-lab"
~~~

Lệnh này lưu context trên **client**, dùng alias `docker-lab` trong SSH config. Nó **không tạo container**, không đổi cấu hình dockerd và không mở cổng TCP mới.

Với cách dùng trực tiếp không qua alias:

~~~bash
# Tham khảo syntax, không tạo nếu chưa có quyền trên host.
docker context create example-remote \
  --docker "host=ssh://deploy@docker-lab.example.net"
~~~

Nếu SSH chạy trên cổng riêng, nên quản lý chi tiết port qua `~/.ssh/config` để Docker CLI và SSH command sử dụng thống nhất.

### 6.2. Kiểm tra đúng remote Engine bằng lệnh chỉ đọc

~~~bash
docker context ls
docker context inspect docker-lab-ssh

docker --context docker-lab-ssh version
docker --context docker-lab-ssh info \
  --format 'name={{.Name}} serverVersion={{.ServerVersion}}'
docker --context docker-lab-ssh ps
~~~

`docker context inspect` cho thấy endpoint/context config; `docker --context ... info` xác nhận bạn **đã hỏi được daemon ở phía server**, và `ps` liệt kê container của Engine đó.

Kết quả dự kiến có tên Engine lab do admin cung cấp. Nếu tên khác dự kiến, **dừng trước khi chạy lệnh thay đổi trạng thái**.

### 6.3. Chọn context theo từng lệnh thay vì đổi mặc định

~~~bash
docker --context docker-lab-ssh ps
docker --context default ps
~~~

Hai lệnh có thể trả tập container **hoàn toàn khác nhau**. Dùng cờ `--context` tường minh giúp tránh chuyện một terminal sau đó bất ngờ điều khiển remote production.

`docker context use docker-lab-ssh` có thể thay đổi context mặc định trong cấu hình client; chỉ dùng khi hiểu tác động lên các lệnh sau. Đối với tập lệnh vận hành quan trọng, tốt hơn là ghi rõ `--context` trong từng lệnh và kiểm tra target đầu pipeline.

### 6.4. Dùng SSH endpoint mà không tạo context

~~~bash
docker -H ssh://docker-lab ps
~~~

Đây là cách gọi one-off nếu Docker CLI phiên bản đang dùng hỗ trợ SSH endpoint như mong đợi. Nó tiện cho thử nghiệm nhưng dễ quên host trong script; với nhiều môi trường nên dùng context có tên rõ và chính sách quản lý.

**Không trộn `-H` và `--context` trong cùng lệnh**. Để tránh sai endpoint, chọn một cách và kiểm tra kết quả.

## 7. SSH nâng cao: bastion, ProxyJump và quản trị khóa

### 7.1. Khi remote Engine không có SSH public trực tiếp

Trong nhiều tổ chức, máy Docker không nhận SSH trực tiếp từ Internet mà chỉ qua bastion/VPN. OpenSSH hỗ trợ `ProxyJump`:

~~~sshconfig
Host docker-lab
    HostName docker-lab.internal.example.net
    User deploy
    Port 22
    ProxyJump ssh-bastion.example.net
    IdentityFile ~/.ssh/id_ed25519_docker_lab
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    ForwardAgent no
~~~

Với cấu hình trên, Docker context `host=ssh://docker-lab` có thể dùng chính đường đi do SSH quản lý. Cần xác minh **host key của bastion và host đích**, phân quyền và audit theo chính sách. Một số phương thức enterprise SSH/multiplexing cần thêm cấu hình riêng; đừng tự tắt các kiểm soát chỉ để làm Docker context chạy.

### 7.2. Bảo vệ private key và thời hạn

- Tạo identity **riêng** cho từng người hoặc automation, không chia sẻ private key dùng chung.
- Dùng SSH agent/passphrase, certificate ngắn hạn hoặc secret manager theo policy.
- Không đưa private key vào Dockerfile, image layer, bind mount app hoặc Compose env.
- Không commit `~/.ssh` hoặc key vào repo; cảnh giác build context `COPY . .`.
- Khi mất thiết bị/nhân sự rời nhóm, thu hồi quyền remote, khóa tài khoản/key, rà soát logs.
- Nếu SSH key/host key được rotate, cập nhật và xác minh fingerprint có kiểm soát.
- Đặt audit logging trên bastion/host để quy kết phiên kết nối, không dựa chỉ vào log container.

### 7.3. SSH ControlMaster và connection reuse

Docker CLI có thể dùng nhiều kết nối SSH liên tiếp cho các API calls. SSH multiplexing/ControlMaster giúp giảm độ trễ ở một số môi trường, nhưng phải có chính sách về nơi lưu control socket, quyền file, thời hạn kết nối, khóa và isolation của tài khoản.

Không bật connection sharing không kiểm soát trên máy dùng chung; một SSH control socket còn mở có thể làm tăng nguy cơ người khác dùng lại session. Hiệu năng là mục tiêu thứ cấp sau host identity và access control.

## 8. TLS xác thực hai chiều: mô hình khác SSH

### 8.1. TLS đơn thuần và mTLS

**TLS** mã hóa kênh và có thể cho client xác minh server. **Mutual TLS (mTLS)** còn yêu cầu **server xác minh chứng chỉ client**. Với Docker Engine API, mục tiêu triển khai mTLS là cả hai bên đều biết đang nói chuyện với identity đã được tin cậy.

~~~mermaid
sequenceDiagram
    participant C as Docker CLI + client cert/key
    participant D as dockerd TCP + server cert/key
    participant CA as Trust anchors / CA
    C->>D: TLS ClientHello tới host:2376
    D-->>C: Server certificate
    C->>CA: Xác minh CA, hostname/SAN, validity
    CA-->>C: Server identity hợp lệ hoặc từ chối
    D->>C: Yêu cầu client certificate
    C-->>D: Client certificate + proof of private-key possession
    D->>CA: Xác minh certificate theo CA/policy
    CA-->>D: Client identity hợp lệ hoặc từ chối
    C->>D: Docker Engine API qua TLS
    D-->>C: API response
~~~

Sơ đồ trình bày **ý nghĩa bảo mật**, không phải thứ tự từng message của tất cả phiên bản TLS. Khóa riêng không được “gửi cho server”; quá trình handshake chứng minh client có quyền sử dụng khóa mà không gửi private key đi.

### 8.2. Cổng 2376 và 2375

- `2376` là **cổng TCP thường dùng theo quy ước** cho Docker daemon API có TLS.
- `2375` thường được dùng trong ví dụ **TCP không mã hóa** và là rủi ro nếu lắng nghe từ xa.
- **Chỉ số cổng không làm kết nối tự an toàn**: một service trên 2376 vẫn có thể sai cấu hình TLS, và một service trên cổng khác vẫn có thể dùng TLS.

**Không triển khai một Docker daemon rootful nghe `tcp://0.0.0.0:2375` mà không bảo vệ.** Một endpoint Engine API công khai không xác thực có thể trao quyền kiểm soát host cho bất cứ ai truy cập được.

### 8.3. Khi nào mTLS phù hợp?

mTLS có thể phù hợp khi:

- Một automation/CD runner kết nối nhiều Engine qua network quản trị riêng.
- Hệ thống quản lý chứng chỉ/CA/rotation và firewall đã trưởng thành.
- Cần endpoint TCP được bảo vệ bằng identity client.
- SSH không tương thích với kiến trúc/agent model được tổ chức hỗ trợ.
- Có yêu cầu xác thực máy chủ và máy khách ở mức TLS theo policy.

SSH thường đơn giản hơn cho đội vận hành có sẵn SSH/VPN, đặc biệt vì không cần dockerd mở thêm TCP listener. **Không chọn mTLS chỉ để tránh quản lý SSH keys**: mTLS thay bài toán khóa SSH bằng bài toán CA, certificate issuance, private key, expiry và revocation.

## 9. Cấp phát và kiểm tra chứng chỉ mTLS

### 9.1. Các thành phần bắt buộc

| Thành phần | Nằm ở đâu? | Vai trò |
|---|---|---|
| **CA certificate** | Client và/hoặc daemon theo chiều tin cậy | Xác minh chain/chữ ký chứng chỉ |
| **CA private key** | Hạ tầng CA/HSM/secret store bảo vệ riêng | **Ký** chứng chỉ; không gửi đến Docker host hay laptop |
| **Server certificate** | Máy host chạy dockerd | Chứng minh identity daemon, phải khớp DNS/IP trong SAN |
| **Server private key** | Trên daemon host, quyền hạn chế | Chứng minh quyền sử dụng cert máy chủ |
| **Client certificate** | Client Docker CLI hoặc CD runner | Chứng minh identity client tới daemon |
| **Client private key** | Chỉ client được cấp quyền | Credential đặc quyền cao, cần bảo vệ nghiêm ngặt |

Trong một mô hình có **CA phân tách theo vai trò**, client và daemon có thể dùng những trust anchors khác nhau để xác minh đối tác; không nhất thiết mọi chứng chỉ đều do cùng một CA phát hành. Đội PKI phải mô tả rõ chain và trust policy.

### 9.2. Server SAN phải khớp endpoint client

Nếu Docker CLI kết nối:

~~~text
tcp://docker-lab.example.net:2376
~~~

thì chứng chỉ máy chủ phải có `subjectAltName` phù hợp, ví dụ DNS name `docker-lab.example.net`. Nếu kết nối bằng IP, SAN phải có IP tương ứng theo yêu cầu verifier.

Không giải quyết `x509: certificate is valid for ... not ...` bằng cách bỏ `--tlsverify` hoặc `skip-tls-verify=true`. Sửa DNS/SAN/cert hoặc endpoint để khớp identity đã được phê duyệt.

### 9.3. Quy tắc cấp client cert

- Mỗi automation/đối tượng vận hành nên có **identity riêng** có thể thu hồi và audit.
- Khóa private được sinh/lưu trong môi trường được quản lý; tránh copy vào container runtime.
- Certificate profile/EKU phù hợp mục đích client authentication.
- Thời hạn ngắn phù hợp, có cơ chế cấp lại trước khi hết hạn.
- Không dùng client certificate của môi trường test để truy cập production trừ khi policy cho phép rõ ràng.
- Không chia sẻ CA private key qua email hoặc đóng gói trong bản backup Docker context.

**Quan trọng:** Docker Engine TLS client authentication **không tự tạo RBAC chi tiết cho từng API endpoint**. Một client cert hợp lệ được daemon tin cậy có thể có quyền Docker API rất cao; phải kiểm soát cấp phát cert và dùng authorization plugin/proxy kiểm soát nếu cần phân quyền chi tiết.

### 9.4. Kiểm tra metadata của certificate trước khi sử dụng

Trong môi trường client đã có **file certificate công khai** được cấp bởi PKI:

~~~bash
openssl x509 -in ./server-cert.pem \
  -noout -subject -issuer -dates -ext subjectAltName

openssl x509 -in ./client-cert.pem \
  -noout -subject -issuer -dates
~~~

Lệnh chỉ đọc certificate, không gửi private key đi. Cần xác minh **issuer, validity, hostname/SAN và chính sách CA** qua nguồn đáng tin. Bản OpenSSL phải hỗ trợ các tùy chọn tương ứng. Đọc certificate metadata **không thay thế** TLS handshake và policy verification.

## 10. Phía daemon: bật mTLS có xác thực và giới hạn listener

### 10.1. Cấu hình dockerd là thay đổi cấp host

Khác với tạo Docker context trên laptop, cấu hình dockerd có thể yêu cầu quyền quản trị OS, điều chỉnh systemd service, firewall, quản lý chứng chỉ và khởi động lại daemon. Thay đổi sai có thể **mất kết nối tới host**, làm gián đoạn workload hoặc khiến API bị lộ.

**Không tự áp dụng các bước thay daemon dưới đây trên production.** Chúng là mô hình để hiểu yêu cầu và chuẩn bị runbook được admin duyệt.

### 10.2. Ví dụ cấu hình logic có bind địa chỉ quản trị

~~~json
{
  "hosts": [
    "unix:///var/run/docker.sock",
    "tcp://10.20.30.40:2376"
  ],
  "tlsverify": true,
  "tlscacert": "/etc/docker/pki/ca.pem",
  "tlscert": "/etc/docker/pki/server-cert.pem",
  "tlskey": "/etc/docker/pki/server-key.pem"
}
~~~

**Đây là ví dụ cấu trúc `daemon.json`, không được dùng nguyên văn**. `10.20.30.40` là địa chỉ minh họa; nó phải là địa chỉ thực thuộc giao diện mạng quản trị của daemon host và được firewall giới hạn theo nguồn IP/segment được phép.

Trên Linux host do **systemd** khởi động Docker, unit hiện có có thể đã truyền `-H fd://` hoặc các cờ listen khác. Khi đó khai báo `hosts` trong `daemon.json` có thể **xung đột startup flags**, khiến Docker không khởi động. Quản trị viên cần kiểm tra cách daemon được vận hành, cấu hình systemd override thích hợp và kiểm thử trước khi áp dụng.

Đừng xóa local socket hoặc sửa unit theo cảm tính: service nội bộ, Docker Desktop và công cụ bảo trì host có thể phụ thuộc endpoint hiện tại.

### 10.3. Bảo vệ listener bên ngoài TLS

Một cấu hình an toàn còn cần:

- Bind tới **management network**, không mở mọi interface theo mặc định.
- Firewall allowlist chỉ IP/cidr của bastion, VPN, CD runner đã được phê duyệt.
- Network segmentation, IDS/monitoring và giới hạn kết nối theo hạ tầng.
- Bảo vệ server private key bằng owner/mode phù hợp; CA private key đặt ngoài host.
- TLS certificate chain, SAN, EKU và expiry được verify.
- mTLS bắt buộc xác thực **client**; không dùng server-only TLS khi mục tiêu là kiểm soát client.
- Host logging/audit và quy trình thay khóa/thu hồi.
- Kế hoạch phục hồi qua console/SSH nếu cấu hình daemon lỗi.

**Đừng cho rằng VPN riêng đủ thay client authentication.** VPN/firewall kiểm soát đường đến, mTLS kiểm soát identity; hai lớp này bổ trợ nhau.

### 10.4. Không tắt verify để “thử nhanh”

Những lựa chọn cần tránh trong đường quản trị remote:

~~~text
tcp://0.0.0.0:2375              # API TCP không bảo vệ — KHÔNG triển khai
--tls=false                     # Không dùng để né lỗi chứng chỉ
--tlsverify=false               # Không dùng để né hostname/CA mismatch
skip-tls-verify=true            # Không dùng trong critical remote context
~~~

Đây là **danh sách anti-pattern**, không phải lệnh cần thực hiện. Nếu mTLS không hoạt động, **dừng** và sửa đúng certificate/CA/firewall thay vì mở plaintext daemon.

## 11. Phía client: tạo context mTLS được xác thực

### 11.1. Tạo context có endpoint và vật liệu TLS

Giả sử admin đã cấp ba **file client side** trong vị trí bảo vệ:

~~~text
/private/docker-mtls/ca.pem
/private/docker-mtls/client-cert.pem
/private/docker-mtls/client-key.pem
~~~

Tạo context:

~~~bash
# CHỈ CHẠY nếu có host lab được cho phép, cert thực và đường dẫn thật.
docker context create docker-lab-mtls \
  --description "Authorized lab Engine over mutually authenticated TLS" \
  --docker "host=tcp://docker-lab.example.net:2376,ca=/private/docker-mtls/ca.pem,cert=/private/docker-mtls/client-cert.pem,key=/private/docker-mtls/client-key.pem"
~~~

Docker context chứa thông tin endpoint và TLS material liên quan. **Bảo vệ Docker CLI configuration directory và context exports như dữ liệu nhạy cảm**, vì chúng có thể chứa/tham chiếu vật liệu xác thực client.

Không dùng đường dẫn tương đối mơ hồ cho key ở CI. Khi dùng Windows, vị trí key và quoting của PowerShell khác Bash; điền đường dẫn được tổ chức cấp, kiểm tra công cụ chấp nhận path format.

### 11.2. Kiểm tra chỉ đọc sau khi tạo

~~~bash
docker context ls
docker context inspect docker-lab-mtls

docker --context docker-lab-mtls version
docker --context docker-lab-mtls info \
  --format 'name={{.Name}} serverVersion={{.ServerVersion}}'
docker --context docker-lab-mtls ps
~~~

**Đọc kỹ tên Engine và endpoint**, xác nhận đúng remote host trước mọi thao tác ghi. Trong một số môi trường, `docker context inspect` hoặc context export có thể chứa metadata/vật liệu nhạy cảm; không copy toàn bộ output vào log hoặc ticket công khai.

### 11.3. Dùng biến môi trường TLS cho tác vụ one-off

Một số workflow không sử dụng context mà dùng biến:

~~~bash
# Chỉ minh họa: thư mục phải chứa đúng ca.pem, cert.pem và key.pem theo CLI.
export DOCKER_HOST="tcp://docker-lab.example.net:2376"
export DOCKER_TLS_VERIFY="1"
export DOCKER_CERT_PATH="/private/docker-mtls"

docker version
~~~

Với kiểu cấu hình truyền thống, Docker CLI kỳ vọng tên file như `ca.pem`, `cert.pem`, `key.pem` trong `DOCKER_CERT_PATH`. Nếu file được cấp có tên khác, cần dùng cờ TLS tương ứng hoặc context có cấu hình đúng.

**Cẩn trọng với biến tồn dư:** các `export` này ảnh hưởng lệnh Docker tiếp theo trong cùng shell. Sau thử nghiệm Bash lab:

~~~bash
unset DOCKER_HOST DOCKER_TLS_VERIFY DOCKER_CERT_PATH
~~~

Trong PowerShell, biến môi trường được quản lý qua `$env:...` và có cách xóa/khôi phục riêng. Với CI, nên cấp biến cho **riêng job/step** và không để nó phát tán sang job khác.

### 11.4. Cờ TLS trực tiếp

~~~bash
# MẪU đọc metadata, chỉ sau khi client cert/key và CA đã được cấp hợp lệ.
docker --tlsverify \
  --tlscacert=/private/docker-mtls/ca.pem \
  --tlscert=/private/docker-mtls/client-cert.pem \
  --tlskey=/private/docker-mtls/client-key.pem \
  -H tcp://docker-lab.example.net:2376 \
  version
~~~

Cờ `--tlsverify` yêu cầu xác thực server theo trust configuration. **Điều kiện phía server** cũng phải bảo đảm daemon yêu cầu và verify client certificate; chỉ có client bật TLS không chứng minh mTLS được enforce trên server.

### 11.5. Cấp quyền file private key

Client private key phải nằm trong secret store hoặc đường dẫn có quyền phù hợp. Trên môi trường Unix mà người dùng sở hữu file key, có thể kiểm soát mode theo quy trình tổ chức:

~~~bash
# Ví dụ trên máy client Linux/macOS nếu được phép quản lý file này.
chmod 600 /private/docker-mtls/client-key.pem
~~~

Không chạy `chmod` trên đường dẫn placeholder. Trên Windows, ACL/DPAPI/secret storage áp dụng theo cơ chế khác; mode Unix không thay thế quản lý quyền NTFS.

## 12. So sánh SSH và mTLS để chọn đúng kiến trúc

| Tiêu chí | SSH Docker context | TCP với mTLS |
|---|---|---|
| Kênh truyền | SSH mã hóa, authenticated user + host key | TLS mã hóa, server cert và client cert |
| Cổng cần mở | SSH service theo policy | dockerd TCP listener, thường 2376 |
| Docker socket | Remote user cần quyền truy cập local Engine socket | Daemon kiểm client cert trước API |
| Quản lý identity | SSH users/keys/cert/SSO, bastion | PKI/CA, client/server cert, key rotation |
| Server verification | `known_hosts`, fingerprint/host CA | CA chain, SAN, certificate validity |
| Thích hợp | Quản trị thủ công, đội có SSH/VPN | Automation/CD với PKI và network policy trưởng thành |
| Ủy quyền Docker API | Không tự có RBAC chi tiết | Không tự có RBAC chi tiết |
| Rủi ro thường gặp | Host-key bypass, docker group quá rộng, key chia sẻ | CA/key leak, SAN mismatch, open TCP listener |
| Bảo vệ network | Firewall/VPN/bastion, hạn chế SSH | Firewall/VPN, bind management IP và client auth |
| Khi đổi credential | Thu hồi SSH key/user/cert | Thu hồi/trust-policy rotate client cert/CA |
| Vận hành Compose | Dùng đúng context trên client | Dùng đúng context trên client |

**Khuyến nghị định hướng:** với một số host quản trị Linux và nhóm đã có SSH bảo mật, **ưu tiên SSH context** vì không cần mở Docker TCP API. Với automation nhiều host cần PKI/trust policy riêng, **mTLS có thể phù hợp** nếu có năng lực quản lý cert và firewall. Quyết định phải dựa trên kiến trúc thực tế, không phải “cách nào ít lệnh hơn”.

## 13. Vì sao quyền truy cập daemon thường tương đương quyền root?

### 13.1. Docker group và Unix socket

Trên Docker Engine Linux chạy rootful, daemon thường có quyền cao và quản lý container/mount của host. Người dùng có quyền truy cập socket Docker có thể gửi lệnh tạo container với cấu hình vượt qua nhiều giới hạn của tài khoản shell thông thường.

Do đó:

- **Nhóm `docker` không phải một nhóm “viewer” vô hại.**
- Chỉ cấp quyền socket cho admin/automation được tin cậy.
- Không mount `/var/run/docker.sock` vào web app/container không có nhu cầu.
- Không dùng Docker daemon remote như public service cho mọi developer trên Internet.
- Một client TLS cert hợp lệ có thể có quyền rất cao trên daemon rootful; **mTLS chỉ là authentication, không phải authorization policy chi tiết**.

### 13.2. Muốn phân quyền đọc/ghi tách biệt phải làm gì?

Docker Engine API có nhiều thao tác quản trị. Nếu tổ chức cần:

- Nhóm A chỉ xem trạng thái.
- Nhóm B chỉ triển khai một service.
- Nhóm C được quản lý toàn bộ host.

thì việc cấp cùng một Docker socket hoặc CA client cert cho mọi nhóm **không tự tạo RBAC**. Cần thiết kế tầng quản trị có giới hạn: authorization plugins được hỗ trợ, API proxy được kiểm soát chặt, CI/CD deployment service hoặc nền tảng orchestration với RBAC thích hợp.

Đừng dựa vào một script wrapper chạy phía client để bảo đảm người dùng không thể gọi Docker API trực tiếp nếu họ còn quyền socket/cert.

### 13.3. Rootless Docker và phạm vi giảm rủi ro

Rootless Docker có thể giảm đặc quyền của daemon trên host so với rootful, nhưng:

- User/daemon vẫn có quyền đối với tài nguyên của chính account.
- Một số network/storage/runtime features có hạn chế khác nhau.
- Endpoint socket, login/service lifecycle và phương thức SSH remote có thể khác.
- Không phải cứ rootless là được phép cấp public Docker API.

Cần đọc tài liệu rootless tương ứng phiên bản và triển khai theo security policy đã phê duyệt.

## 14. Docker Compose qua remote context: các khác biệt dễ gây sự cố

### 14.1. Docker Compose dùng Engine được chọn

~~~bash
# Chỉ đọc, không tạo container.
docker --context docker-lab-ssh compose ps
docker --context docker-lab-ssh compose config
~~~

`docker compose config` xử lý nhiều phần mô hình **trên client** như Compose files, biến môi trường và merge; `compose ps` cần nói chuyện với daemon để xem container của project ở context đã chọn.

Khi deploy, Compose tạo container/volume/network **trên Docker Engine remote**, không phải trên máy chạy CLI. Nguồn biến interpolation trên client có thể khác biến môi trường ở remote host.

### 14.2. Bind mount là filesystem của **daemon host**

Ví dụ Compose:

~~~yaml
services:
  api:
    image: approved-api-image:version
    volumes:
      - type: bind
        source: /srv/api/config
        target: /run/config
        read_only: true
~~~

Đường dẫn `/srv/api/config` phải tồn tại và có quyền phù hợp **trên host mà Docker daemon đang chạy**, không nhất thiết trên laptop. Nếu chỉ tạo folder này trên laptop, remote Engine không tự nhận được.

Với relative bind paths, Compose có những hạn chế/diễn giải khác khi runtime không local; tránh phụ thuộc vào `./config` cho remote target nếu chưa xác minh phương thức hỗ trợ. Provision remote path bằng hạ tầng được quản lý, dùng named volume/config/secret theo nền tảng và kiểm tra `docker inspect .Mounts`.

**Không dùng mount quá rộng `/:/host` để né lỗi path**; đó là rủi ro truy cập filesystem host.

### 14.3. Publish port là trên remote host

~~~yaml
services:
  api:
    image: approved-api-image:version
    ports:
      - "127.0.0.1:18080:8080"
~~~

Địa chỉ `127.0.0.1` trong khai báo port publishing là **loopback của daemon host**, không phải loopback của laptop. Vì vậy:

~~~bash
curl http://127.0.0.1:18080/
~~~

trên laptop **không tự kết nối đến remote API**. Nếu được phép truy cập qua SSH port forwarding, có thể tạo tunnel riêng từ laptop:

~~~bash
# Chỉ dùng khi đã được cấp quyền vào ứng dụng lab trên remote.
ssh -N -L 18080:127.0.0.1:18080 docker-lab
~~~

Lệnh giữ phiên SSH để local `127.0.0.1:18080` chuyển đến `127.0.0.1:18080` phía remote SSH host. Cần bảo đảm local port chưa bị chiếm; nếu SSH host/bastion và Docker Engine host khác nhau, phải cấu hình route/tunnel đúng topology.

Không thay bằng `0.0.0.0:18080` trên production chỉ để laptop truy cập được; đánh giá firewall, ingress và TLS của ứng dụng trước.

### 14.4. Image store và build context không giống bind mount

- `docker --context docker-lab-ssh images` xem image store **remote**, không phải image trên laptop.
- `docker build .` hoặc Compose `build.context` có thể gửi **build context từ client** tới builder/Engine được chọn; Builder có thể ở nơi khác theo Buildx driver.
- `.dockerignore` vẫn quan trọng để tránh gửi secret và file thừa từ client.
- `RUN --mount=type=secret` của BuildKit và secret runtime cần đúng phạm vi builder/Engine, không nhúng token vào layer.
- Image vừa build ở local Engine **không tự có** trên remote Engine chỉ nhờ cùng tag; thường cần push registry/pull artifact đã duyệt hoặc build trên builder phù hợp.
- Bind mounts ở runtime **luôn phải được xem theo filesystem của daemon host**, không suy từ nơi build context xuất phát.

### 14.5. Một số path và dữ liệu cần review trước khi deploy

| Đầu vào | Từ máy nào? | Điểm kiểm soát |
|---|---|---|
| `compose.yaml` | Client gọi Compose | File `-f`, env interpolation, project name |
| `Dockerfile`/build context | Client/build frontend theo configuration | `.dockerignore`, secret mounts, source integrity |
| Bind mount `/srv/data` | Remote daemon host | Host path, UID/GID, SELinux/AppArmor, backups |
| Named volume | Storage của remote Engine | Dữ liệu production, không xóa khi cleanup |
| `ports` | Remote host | Firewall/ingress và address binding |
| Container logs | Logging driver của remote Engine | Retention, permissions, log backend |
| Client SSH/TLS key | Laptop/CD runner | Secret store, rotation, không vào image |
| Runtime secrets | Cơ chế triển khai app | Không nhầm client key với application secret |

## 15. Docker context, `DOCKER_HOST` và lệnh nguy hiểm ở sai Engine

### 15.1. Xác định endpoint trước mỗi tác vụ thay đổi trạng thái

Một thói quen hữu ích:

~~~bash
docker context ls

docker --context docker-lab-ssh info \
  --format 'engine={{.Name}} operatingSystem={{.OperatingSystem}}'
docker --context docker-lab-ssh ps
docker --context docker-lab-ssh volume ls
~~~

`volume ls` chỉ liệt kê, không xóa dữ liệu. Nhưng output cũng có thể chứa tên workload nội bộ; không đưa log ra nơi công khai.

Nếu Engine identity không khớp hồ sơ môi trường, **dừng**. Đừng tiếp tục với câu “trên production chắc cũng vậy”.

### 15.2. Cẩn thận khi đổi context mặc định

~~~bash
# Thao tác thay đổi mặc định client, chỉ dùng khi được yêu cầu:
docker context use docker-lab-ssh
~~~

Từ sau đó, lệnh không có `--context` có thể tác động remote. Đây là một nguồn sự cố khi người vận hành quen gõ `docker rm` hoặc `docker compose down` trên laptop và tưởng lệnh đang nhắm local.

Để giảm rủi ro:

- Dùng context name chứa environment/owner rõ ràng, tránh `remote1` hoặc `test` mơ hồ.
- Ghi `docker --context TARGET ...` trong runbook/pipeline.
- Không đặt sẵn production context làm mặc định trên máy dùng để thử nghiệm không kiểm soát.
- Không dùng context của người khác qua file export có chứa credential.
- Dùng xác nhận bổ sung và quyền phù hợp cho các thao tác destrutive như xóa volume/image.

### 15.3. Docker context và environment precedence

Docker CLI có các cách cấu hình endpoint gồm:

~~~text
docker --context NAME ...
docker -H ENDPOINT ...
DOCKER_CONTEXT=NAME
DOCKER_HOST=ENDPOINT
context mặc định lưu trên client
~~~

Cách nào có hiệu lực phụ thuộc cờ CLI và quy tắc precedence. `DOCKER_CONTEXT` có thể ghi đè lựa chọn dựa trên `DOCKER_HOST` theo quy tắc Docker CLI; cờ `--context` là lựa chọn tường minh cho lệnh đó. **Không đồng thời set nhiều nguồn với giả định rằng Docker sẽ đoán đúng ý mình**.

Trong CI, hãy xác định **một** endpoint và in tên Engine **không nhạy cảm** trước khi thực hiện bất kỳ lệnh có tác dụng thay đổi host.

### 15.4. Không dùng cleanup để thử đường truyền

Những lệnh như:

~~~text
docker system prune -a --volumes
docker volume rm ...
docker compose down --volumes
docker container rm -f ...
~~~

có thể ảnh hưởng dữ liệu/nghiệp vụ **trên Engine được chọn**. Chúng không phải phép thử kết nối và không được dùng để chẩn đoán SSH/TLS. Phép thử ban đầu nên là `version`, `info` và `ps`.

## 16. Lab A — Kết nối SSH vào một Engine lab với quyền chỉ đọc

**Mục tiêu:** thực hiện thao tác read-only qua SSH context và chứng minh endpoint thực. Lab không cần tạo image, container, volume hoặc thay firewall/daemon config.

**Điều kiện:** tổ chức cấp máy Docker lab `docker-lab.example.net`, user `deploy` được phép truy cập daemon, host key fingerprint đã được xác minh, Docker CLI/SSH trên client và Docker CLI trên remote. **Nếu không có host lab, chỉ nghiên cứu cú pháp; không tự hướng lệnh đến một máy công khai.**

### 16.1. Xác nhận host qua SSH

~~~bash
ssh -o BatchMode=yes docker-lab 'hostname'
ssh -o BatchMode=yes docker-lab 'docker version'
~~~

`BatchMode=yes` làm lệnh báo lỗi nếu cần tương tác mật khẩu/passphrase không được agent đáp ứng. Nếu hệ thống sử dụng SSO/MFA tương tác, điều chỉnh theo cơ chế được admin cung cấp; **không tắt xác thực vì script không chạy**.

### 16.2. Tạo context

~~~bash
docker context create docker-lab-ssh \
  --docker "host=ssh://docker-lab"
docker context inspect docker-lab-ssh
~~~

Nếu context cùng tên đã tồn tại, **không overwrite** khi chưa xác minh nó đang trỏ tới đâu. Có thể dùng tên riêng khác cho lab. Không xóa context của người khác.

### 16.3. Truy vấn endpoint từ client

~~~bash
docker --context docker-lab-ssh version
docker --context docker-lab-ssh info \
  --format 'name={{.Name}}'
docker --context docker-lab-ssh ps --format \
  'table {{.Names}}\t{{.Image}}\t{{.Status}}'
docker --context docker-lab-ssh network ls
~~~

**Kỳ vọng về ý nghĩa:** CLI trả Docker server version/name và các đối tượng thuộc remote lab. Việc `ps` trống là bình thường nếu remote Engine chưa có container; không cần tự tạo container để chứng minh kết nối hoạt động.

### 16.4. Thử khác biệt local và remote

~~~bash
docker --context default info --format 'local-name={{.Name}}'
docker --context docker-lab-ssh info --format 'remote-name={{.Name}}'
~~~

Nếu local Docker Engine chưa chạy, lệnh thứ nhất có thể lỗi; điều đó không nhất thiết làm mất kết nối SSH remote. So sánh tên Engine **đúng với CMDB/host record**, không chỉ so số lượng container.

### 16.5. Dọn cấu hình client (nếu context chỉ tạo cho lab)

~~~bash
# Chỉ xóa context lab do chính bạn vừa tạo và không còn cần.
docker context rm docker-lab-ssh
~~~

Xóa Docker context trên client **không xóa container/volume/network trên remote Engine**. Không nhầm `context rm` với `docker system prune`.

## 17. Lab B — Diễn tập mTLS mà không sửa daemon production

**Mục tiêu:** hiểu certificate verification, tạo client context khi admin đã cấu hình server lab, dùng lệnh chỉ đọc. Không tự mở TCP listener trên production và không tự sinh CA/key demo rồi cấp toàn quyền rootful daemon.

### 17.1. Đầu vào phải do môi trường lab cấp

~~~text
Remote Engine DNS: docker-lab.example.net
Remote API endpoint: tcp://docker-lab.example.net:2376
CA certificate: đường dẫn client được quản lý
Client cert: đường dẫn client được quản lý
Client private key: đường dẫn bảo mật, không in nội dung
Server TLS SAN: có DNS docker-lab.example.net
Firewall: chỉ subnet quản trị được phép
Daemon: tlsverify và client-cert validation đã được admin xác nhận
~~~

Nếu thiếu một trong các điều kiện cần thiết, **dừng lab ở phần kiểm chứng lý thuyết**. Không dùng một server không xác thực thay thế.

### 17.2. Xem certificate metadata

~~~bash
openssl x509 -in /private/docker-mtls/ca.pem \
  -noout -subject -issuer -dates

openssl x509 -in /private/docker-mtls/client-cert.pem \
  -noout -subject -issuer -dates
~~~

Thay đường dẫn thực khi có cert. Nếu cert hết hạn hoặc issuer lạ, không tạo context đến khi PKI xác minh.

### 17.3. Tạo context mTLS và chỉ đọc

~~~bash
docker context create docker-lab-mtls \
  --docker "host=tcp://docker-lab.example.net:2376,ca=/private/docker-mtls/ca.pem,cert=/private/docker-mtls/client-cert.pem,key=/private/docker-mtls/client-key.pem"

docker --context docker-lab-mtls version
docker --context docker-lab-mtls info \
  --format 'name={{.Name}}'
docker --context docker-lab-mtls ps
~~~

**Kỳ vọng:** TLS handshake đạt và server xác thực client, sau đó CLI nhận server version/name. Đây là điều kiện chứng minh **kết nối và quyền API**, không phải chứng nhận toàn bộ host đã harden an toàn.

### 17.4. Dọn context lab

~~~bash
# Chỉ xóa context test do chính bạn tạo khi không còn cần.
docker context rm docker-lab-mtls
~~~

Việc xóa context local **không thay thế** thu hồi certificate hoặc key nếu chúng bị lộ. Revocation phải theo CA/PKI và cơ chế daemon tin cậy đang triển khai.

## 18. Lab C — Chẩn đoán âm tính mà không hạ bảo mật

Các tình huống sau là **mô phỏng lỗi** để học cách phân loại. Không tự sửa firewall/cert/known_hosts trên production, cũng không tắt xác thực để ép lệnh thành công.

### 18.1. Mô phỏng các thông báo lỗi

| Lỗi giả định | Nguồn kiểm tra ưu tiên | Không được làm |
|---|---|---|
| `Permission denied (publickey)` | SSH user/key/agent, Bastion IAM, authorized_keys được admin quản lý | Dùng key chung không rõ chủ |
| `REMOTE HOST IDENTIFICATION HAS CHANGED` | Fingerprint qua kênh đáng tin, kiểm DNS/rebuild host | `StrictHostKeyChecking=no` |
| `docker: command not found` trên remote | Docker CLI remote PATH/install | Copy binary lạ từ URL không kiểm chứng |
| `permission denied /var/run/docker.sock` | Unix socket ACL/user authz policy | Tự cấp docker group cho mọi người |
| `connect: connection refused` cổng TLS | Listener, firewall, IP bind, service status | Mở 2375 plaintext |
| `x509: certificate signed by unknown authority` | CA chain/trust store chính xác | Bỏ `--tlsverify` |
| `x509: certificate is valid for X, not Y` | DNS và server SAN | Tắt hostname verification |
| `certificate has expired` | CA/PKI rotation/clock | Đặt lùi clock host để né expiry |
| TLS handshake/client cert rejected | Client cert/key/EKU/issuer và daemon `tlsverify` | Cho phép mọi client không cert |
| `docker compose ps` trống | Context/project name/service labels | Kết luận “mất container” rồi xóa network |
| `bind source path does not exist` | Filesystem **remote** host | Mount host root hoặc tạo path production bừa |
| Không truy cập published port từ laptop | Port thuộc remote host/loopback/firewall | Chuyển sang `0.0.0.0` không review |

### 18.2. Chuỗi điều tra kết nối SSH

1. Kiểm hostname/alias và DNS đang trỏ đúng hệ thống.
2. Kiểm SSH host key fingerprint; không bỏ qua cảnh báo.
3. Kiểm user/key/agent/MFA/ProxyJump được phép.
4. Kiểm remote Docker CLI có mặt và lệnh `docker version` qua SSH chạy được.
5. Kiểm user thực sự có quyền với Engine socket, thay vì chỉ SSH login.
6. Kiểm Docker context endpoint và tên Engine server.
7. Kiểm client/remote Docker CLI version nếu có lỗi protocol/API.
8. Ghi lại log/quy trình bằng chứng **không chứa private key**.

### 18.3. Chuỗi điều tra kết nối mTLS

1. Kiểm DNS/IP/firewall/VPN và listener **đúng management interface/port**.
2. Kiểm daemon có `tlsverify` và client authentication được enforce.
3. Kiểm server certificate chain và SAN khớp hostname.
4. Kiểm client cert/key có khớp nhau, issuer/EKU/expiry hợp lệ.
5. Kiểm CA trusted đúng chiều, không thay CA bằng một cert copy từ server không xác minh.
6. Kiểm thời gian hệ thống và CRL/revocation/trust policy của PKI theo cơ chế được hỗ trợ.
7. Kiểm context chứa endpoint/cert path đúng, quyền private key và biến `DOCKER_*` không xung đột.
8. Nếu có handshake thành công nhưng API bị từ chối, xem authorization plugin/permission daemon.
9. Không khắc phục bằng plaintext, `skip-tls-verify` hoặc phát hành cert toàn quyền tùy ý.

### 18.4. Một lỗi hay bị chẩn đoán sai: TLS đã kết nối nhưng không có image

Nếu `docker --context remote-mtls images` trả danh sách khác laptop, rất có thể kết nối **đang đúng** và đơn giản là **remote Engine có image store riêng**. Cần pull artifact từ registry đã duyệt hoặc build/push/load theo quy trình; không sửa TLS vì thiếu image.

## 19. Logging, audit, key rotation và giám sát truy cập

### 19.1. Theo dõi điều gì?

Với kết nối SSH:

- Login failures/successes theo SSH user/host/bastion.
- Host key change events có lý do rõ.
- Những user/key được phép quản lý Docker Engine.
- Access review khi nhân sự chuyển nhóm hoặc bị thu hồi.
- Dấu hiệu script tạo container/volume ngoài change window.

Với mTLS:

- Certificates sắp hết hạn, issuer/subject/SAN và identity inventory.
- Client cert issuance/revocation/CA changes.
- Các lần TLS handshake/API access thất bại theo log được cung cấp.
- Network connections đến management TCP listener.
- Những context/export/secret distribution có thể làm lộ client key.
- Bằng chứng policy enforcement và audit của deployment system.

**Không dựa vào `docker logs` của container ứng dụng như log kiểm toán đầy đủ của Docker daemon API.** Cần logging/audit ở host, bastion, CI/CD, proxy/authorization layer và các nền tảng được tổ chức vận hành.

### 19.2. Key/cert rotation là thay đổi có thể gây gián đoạn

Một rotation có kiểm soát nên:

1. Xác định identity, host và người/systems đang dùng credential cũ.
2. Cấp identity mới theo policy và kiểm tra trên môi trường lab.
3. Cập nhật trust store/cert distribution mà không làm mất đường quản trị.
4. Chuyển client/bastion/CD runner sang credential mới.
5. Kiểm tra Docker server identity, health và API permissions.
6. Thu hồi credential cũ và đánh giá những bản sao không được quản lý.
7. Cập nhật inventory/audit trail và thiết lập cảnh báo expiry mới.

Trong mTLS, **thu hồi cert** không phải lúc nào cũng là “xóa một file trên laptop”: hiệu lực thu hồi phụ thuộc cấu hình CA/trust verification của daemon và phương thức thay trust/CRL/rotate. Phải có runbook rõ, đôi khi cần cập nhật/restart daemon theo cấu hình. Không hứa một certificate tự mất quyền ngay tại thời điểm xóa local context.

### 19.3. Bảo vệ Docker context export và CI artifacts

Một bản export Docker context hoặc backup của `~/.docker` có thể chứa endpoint và vật liệu TLS liên quan. Đối xử như **sensitive configuration**, không publish lên public artifact store. Với CI, dùng secret manager/credential injection, không lưu client private key trong image, repo hoặc log.

Tương tự, SSH identity của CD runner không nên được reuse để SSH tới mọi host. Giới hạn scope theo environment, rotate và audit.

## 20. Ứng phó khi nghi Docker remote API bị lộ

Một cuộc tấn công vào Docker Engine control plane có thể ảnh hưởng **nhiều container, image, volume, secrets và network**. Những dấu hiệu cảnh báo:

- Docker TCP listener bất ngờ mở rộng ra interface không mong đợi.
- SSH key/client TLS cert bị lộ hoặc có login từ nguồn lạ.
- Xuất hiện container mới, mount host lạ, mining process hoặc network egress bất thường.
- Image/tag được thay không qua pipeline, container privileged xuất hiện.
- Volume hoặc Docker socket bị truy cập trái quy trình.
- Docker daemon logs/access logs có lệnh ngoài change window.

### 20.1. Trình tự xử lý có kiểm soát

1. **Xác định và cô lập nguồn truy cập**, ví dụ khóa key/cert, hạn chế management ACL theo quy trình khẩn cấp.
2. **Giữ đường quản trị tin cậy** để điều tra; không tự khóa toàn bộ SSH/TLS trước khi có out-of-band recovery.
3. **Bảo toàn bằng chứng**: Docker metadata, host logs, bastion logs, CI/registry audit, network evidence.
4. **Đánh giá tác động** tới host filesystem, container secrets, volumes, registry credentials và những workload khác.
5. **Rotate credential** có thể bị lộ, không chỉ đổi mật khẩu của một app.
6. **Khôi phục Engine/host** từ nền tảng và artifact đáng tin nếu có bằng chứng compromise, thay vì chỉ xóa một container đáng ngờ.
7. **Xác minh sau phục hồi**: endpoint chỉ bind đúng network, SSH host key/TLS cert hợp lệ, không có client ngoài allowlist.
8. **Đánh giá lại security policy** và quy trình onboarding/offboarding identity.

Không dùng `docker system prune -a --volumes` làm phản ứng đầu tiên; có thể phá dữ liệu và bằng chứng điều tra. Không cho rằng xóa context trên laptop đủ để đóng Docker API đang lộ trên server.

## 21. Checklist trước khi bật hoặc dùng Docker Engine remote

### 21.1. Đối với SSH

- [ ] Endpoint/host DNS và host key fingerprint được xác minh ngoài băng.
- [ ] User/key SSH được cấp riêng, có passphrase/agent/MFA khi áp dụng.
- [ ] Không dùng `StrictHostKeyChecking=no` hoặc `ForwardAgent yes` không cần thiết.
- [ ] Remote Docker CLI, Engine socket permission và Docker version phù hợp.
- [ ] Quyền docker group/socket được xem là đặc quyền cao và có phê duyệt.
- [ ] SSH chỉ khả dụng qua mạng quản trị/VPN/bastion có audit.
- [ ] Docker context đặt tên rõ, không lẫn lab/staging/production.

### 21.2. Đối với mTLS

- [ ] Dockerd listener chỉ ở management interface, firewall allowlist đúng.
- [ ] TLS **và client certificate verification** được bật ở server.
- [ ] Server certificate SAN khớp DNS/IP được client dùng.
- [ ] CA/trust anchors được phân phối qua kênh xác thực.
- [ ] Client cert có identity riêng, đúng EKU/expiry và đúng phạm vi cấp quyền.
- [ ] Server/client private keys được bảo vệ, CA private key không đặt trên host ứng dụng.
- [ ] Không có TCP plaintext Docker API public; không dùng skip verify.
- [ ] Có cơ chế rotation/thu hồi và phục hồi khi daemon cấu hình lỗi.
- [ ] Nếu cần RBAC, có lớp ủy quyền phù hợp ngoài chỉ mTLS.

### 21.3. Trước mọi lệnh thay đổi trạng thái

- [ ] Đã xác minh context và `docker info .Name` của đúng host.
- [ ] Biết Buildx builder, image store, volume và bind source thuộc host nào.
- [ ] Đã xem đúng Compose files, project name, profiles và runtime env.
- [ ] Published ports/phạm vi mạng đã được duyệt; local port không bị nhầm với remote.
- [ ] Không cấp secret SSH/TLS cho container runtime hoặc ghi vào source/log.
- [ ] Volume/data và rollback có kế hoạch bảo vệ.
- [ ] Lệnh nguy hiểm có approval/audit, phạm vi một service/project rõ.
- [ ] Có đường liên hệ khẩn cấp và phương án out-of-band khi mất kết nối.

## 22. Bài tập tổng hợp và câu hỏi tự đánh giá

**Tình huống:** một nhóm triển khai Java API và PostgreSQL bằng Docker Compose trên Docker Engine remote. Người vận hành dùng laptop Windows với Docker Desktop. Máy Engine Linux có endpoint SSH nội bộ qua bastion; một nhóm CD khác muốn dùng mTLS. Hệ thống có named volume database, host bind mount cấu hình `/srv/api/config`, image Java được pin digest. Khi deploy, developer thấy `docker compose ps` rỗng dù dashboard production còn container, `curl localhost:18080` trên laptop không tới API. Một người đề xuất mở `0.0.0.0:2375` để “sửa kết nối nhanh”. Một người khác muốn bỏ TLS verification do client báo hostname mismatch.

### 22.1. Bài tập thực hành

| Bước | Minh chứng phải đưa ra | Câu hỏi |
|---|---|---|
| 1 | Vẽ Docker CLI → SSH/mTLS → daemon → container/volume | Vì sao laptop không có cùng container/image store? |
| 2 | Kiểm `docker context ls`, `--context`, `DOCKER_HOST` | Vì sao lệnh `compose ps` có thể xem nhầm Engine/project? |
| 3 | Xác minh SSH host fingerprint | Vì sao không bỏ StrictHostKeyChecking? |
| 4 | Kiểm remote user và socket permission | SSH login thành công có đồng nghĩa được điều khiển Docker? |
| 5 | Tạo SSH context lab và thử `version/info/ps` | Những lệnh nào chỉ đọc? |
| 6 | Thiết kế CA/server SAN/client cert cho mTLS | Vì sao port 2376 không tự bảo đảm TLS? |
| 7 | Đọc chứng chỉ và phát hiện SAN mismatch | Cách sửa nào an toàn thay cho skip verify? |
| 8 | Phân tích `/srv/api/config` và named volume | Path/data thuộc host nào? |
| 9 | Phân tích `127.0.0.1:18080:8080` trên remote | Vì sao laptop không truy cập ngay qua localhost? |
| 10 | Tìm hiểu remote image và Buildx builder | Vì sao build local không tự tạo image trong remote Engine? |
| 11 | Lập policy cho SSH users/TLS client cert | Vì sao Docker socket/mTLS không tự có RBAC? |
| 12 | Viết runbook rotation/incident | Phải thu hồi gì khi client private key bị lộ? |
| 13 | Phản biện đề xuất TCP 2375 plaintext | Rủi ro host/volume/secret là gì? |
| 14 | Xây checklist trước deploy/rollback | Làm sao ngăn `compose down --volumes` nhắm nhầm production? |

### 22.2. Câu hỏi tự kiểm tra

- **Docker CLI có luôn thao tác Docker Engine trên laptop không?** Không; tùy context/host endpoint.
- **`ssh://user@host` có cần dockerd mở TCP port 2376 không?** Thông thường không; dùng SSH chuyển tiếp API tới Engine socket.
- **SSH login thành công có đủ điều khiển Engine không?** Không; remote user còn cần quyền socket/daemon phù hợp.
- **Quyền nhóm `docker` trên Linux rootful có nguy cơ gì?** Thường gần tương đương đặc quyền root của host.
- **Vì sao phải kiểm SSH host key?** Ngăn kết nối nhầm server hoặc MITM.
- **Bỏ `StrictHostKeyChecking` có phải cách sửa cảnh báo host key không?** Không; xác minh fingerprint và nguyên nhân đổi key.
- **TLS và mTLS khác nhau thế nào?** mTLS có xác thực cả server lẫn client bằng chứng chỉ.
- **Cổng 2376 có tự bảo đảm endpoint mã hóa và authenticated không?** Không; phải cấu hình TLSverify, certificate và firewall.
- **`tcp://0.0.0.0:2375` có phù hợp để quản trị Docker từ Internet không?** Không; Docker API plaintext/unauthenticated là rủi ro nghiêm trọng.
- **Client cert hợp lệ có tự được giới hạn chỉ `docker ps` không?** Không; cần authorization layer/policy bổ sung.
- **Server cert SAN không khớp DNS thì nên làm gì?** Sửa certificate/endpoint và xác minh theo policy, không tắt verify.
- **`docker context create` có tự tạo Docker daemon trên remote không?** Không; chỉ cấu hình endpoint trên client.
- **`docker --context remote ps` có thể khác `docker ps` không?** Có, vì hỏi các Engine khác nhau.
- **Bind mount `/srv/api/config` thuộc laptop hay daemon host?** Thuộc filesystem nhìn từ daemon host.
- **Published port `127.0.0.1` trên remote có phải localhost laptop không?** Không.
- **Build context `.` có giống bind mount runtime `.` không?** Không; build context được đưa tới builder, bind mount lấy source trên daemon host.
- **`docker compose config` có xác minh certificate/publisher/image signature không?** Không; nó chủ yếu resolve Compose model.
- **Xóa Docker context có xóa volume production không?** Không; xóa config client không xóa tài nguyên Engine.
- **Khi key client TLS bị lộ, chỉ xóa key trên laptop có đủ không?** Không; cần thu hồi/rotate trust/credential theo PKI/daemon policy.
- **Mục tiêu cuối cùng khi vận hành Engine remote là gì?** Kết nối **đúng daemon**, xác thực **đúng hai bên**, giới hạn **người và mạng được quyền**, quản lý **identity/audit/rollback** và không làm lộ API đặc quyền.

**Kết luận:** **Kết nối Docker daemon từ xa phải xác thực và bảo vệ cả kênh điều khiển lẫn danh tính các bên.** Với SSH, dùng host key verification, user/key được cấp quyền và Docker context rõ ràng mà không cần mở Docker TCP API. Với mTLS, daemon phải kiểm chứng client cert, client phải kiểm server CA/SAN, đồng thời listener phải được giới hạn bằng firewall/VPN. Cả hai phương thức vẫn trao quyền Docker API rất cao: cần IAM, quản lý khóa, audit, lệnh có scope và kiểm tra đúng Engine trước khi thao tác container, image, network hoặc volume. Đối với Compose, nhớ rằng **bind mounts và published ports thuộc remote host**, không thuộc laptop nơi gõ lệnh.

## Tài liệu tham khảo chính thức

- [Docker Docs — Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): kết nối Docker Engine bằng SSH hoặc TLS và bảo vệ socket.
- [Docker Docs — Configure remote access for Docker daemon](https://docs.docker.com/engine/daemon/remote-access/): cấu hình Engine listener và lưu ý systemd/daemon.json.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): tạo, liệt kê, chọn và kiểm tra contexts.
- [Docker Docs — Docker Engine security](https://docs.docker.com/engine/security/): daemon attack surface, socket và boundary bảo mật.
- [Docker Docs — Docker daemon authorization](https://docs.docker.com/engine/security/authorization/): cơ chế authorization ngoài xác thực kết nối.
- [Docker Docs — Rootless mode](https://docs.docker.com/engine/security/rootless/): daemon/container không-root và những hạn chế liên quan.
- [Docker Docs — Bind mounts](https://docs.docker.com/engine/storage/bind-mounts/): bind source tồn tại trên daemon host, lưu ý remote.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service networking và port publishing.
- [OpenSSH manual — ssh_config](https://man.openbsd.org/ssh_config): host key verification, identity, ProxyJump và agent forwarding.
- [Docker Docs — Buildx builders](https://docs.docker.com/build/builders/): nơi builder chạy và mối quan hệ với Docker Engine.

Tên cờ, vị trí socket, cơ chế systemd và khả năng TLS/SSH có thể thay đổi theo Docker Engine/CLI, nền tảng và policy của tổ chức. Khi triển khai thật, **kiểm tra version, endpoint, DNS/SAN, quyền socket, quản lý chứng chỉ và firewall bằng tài liệu tương ứng với môi trường đích**. Không đánh đổi host identity hoặc client verification chỉ để một lệnh Docker chạy được.
