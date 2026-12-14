# Bảo vệ Docker daemon cùng API quản trị

> **Học phần:** DEVSECOPS_CONTAINER_SECURITY  
> **Chương:** Bảo vệ host  
> **Chủ đề:** Bảo vệ Docker daemon cùng API quản trị
>
> **Câu hỏi trọng tâm:** Nếu một ứng dụng chạy trong container đã được cấu hình non-root, drop capabilities, seccomp và filesystem chỉ đọc, nhưng lại được quyền gọi Docker Engine API của host, ranh giới bảo mật thực sự còn nằm ở đâu?

## 1. Mục tiêu học tập và vai trò của Docker daemon

Docker daemon, thường là process `dockerd`, quản lý image, container, network, volume và một số thao tác vận hành host thông qua **Docker Engine API**. Với triển khai Linux **rootful** thông thường, daemon chạy với đặc quyền cao để tương tác kernel, runtime và tài nguyên host. Một client được phép gọi API với phạm vi rộng có thể yêu cầu daemon thực hiện các tác vụ có ảnh hưởng lớn hơn nhiều so với đặc quyền Unix ban đầu của client.

Sau bài này, người học có thể:

1. Phân biệt **Docker CLI**, **Docker Engine API**, **dockerd**, **containerd/OCI runtime** và Linux host.
2. Xác định tài sản, tác nhân, đường vào và **ranh giới tin cậy** của kênh quản trị Docker.
3. Giải thích tại sao `/var/run/docker.sock` nhạy cảm và vì sao nhóm `docker` trên daemon rootful thường mang quyền tương đương khả năng quản trị host.
4. Nhận diện rủi ro qua Unix socket, Docker socket mount trong container, TCP không TLS, SSH credentials, client TLS certificates và CI runners.
5. Phân biệt **mã hóa kênh**, **xác thực client**, **ủy quyền API**, **giới hạn quyền daemon** và **giám sát**.
6. Nêu lựa chọn remote administration bằng SSH hoặc TLS/mTLS đã kiểm chứng, kết hợp firewall và quản lý danh tính.
7. So sánh rootful daemon, user namespace remapping và rootless mode.
8. Đánh giá bề mặt API trong Docker, Kubernetes/container runtimes khác và pipeline build.
9. Dùng các lệnh **chỉ quan sát trên lab** để kiểm tra endpoint, quyền socket, listener và sự kiện daemon.
10. Thiết kế checklist phòng ngừa, phát hiện và phản ứng khi nghi Docker API bị lộ hoặc bị lạm dụng.

Bài học thuộc DEVSECOPS_CONTAINER_SECURITY, liên kết bảo vệ host với **xây dựng image an toàn, quét CVE/SBOM, bảo vệ registry, giới hạn đặc quyền Linux, bảo vệ secrets, Pod policy, giám sát runtime và ứng phó sự cố**. Một image sạch hay Pod không đặc quyền **không thể bù đắp hoàn toàn** việc trao quyền Docker API quá rộng cho ứng dụng bị xâm nhập.

## 2. Kiến trúc: client yêu cầu, daemon thực thi

### 2.1. Docker CLI không trực tiếp tạo namespace

Khi vận hành viên chạy `docker ps`, `docker build` hoặc `docker run`, Docker CLI đóng vai trò client gửi request tới **Engine API**. Daemon tiếp nhận request và phối hợp image store, network/storage drivers, containerd và OCI runtime để thực hiện theo quyền và cấu hình trên server.

```mermaid
flowchart LR
    OPS["Admin / Docker CLI"] -->|"Unix socket / SSH / TLS"| API["Docker Engine API"]
    CI["CI runner"] -->|"Yêu cầu API được cấp quyền"| API
    AGENT["Monitoring / management agent"] --> API
    API --> DAEMON["dockerd: rootful hoặc rootless"]
    DAEMON --> RUNTIME["containerd / OCI runtime"]
    DAEMON --> DATA["Images / networks / volumes"]
    RUNTIME --> HOST["Kernel / filesystem / network của host"]
    DATA --> HOST
```

Đây là sơ đồ chức năng giản lược, không khẳng định mọi phiên bản Docker đều có cùng chuỗi process chi tiết. Trên Docker Desktop/Windows/macOS, Linux daemon thường chạy trong một môi trường Linux VM/WSL, nên phải xác định **host của daemon**, không nhầm với máy chạy Docker CLI.

### 2.2. Những nhóm thao tác của API

| Nhóm API | Mục đích chính đáng | Nguy cơ nếu client không tin cậy |
|---|---|---|
| Container lifecycle | Create/start/stop/remove | Gián đoạn dịch vụ, thực thi workload ngoài phê duyệt |
| Container exec/logs/inspect | Debug và vận hành | Truy cập process, logs hoặc metadata nhạy cảm |
| Image build/pull/remove | Tạo/triển khai artifact | Đưa code không đáng tin vào runtime, gây thay đổi chuỗi cung ứng |
| Volume và mounts | Cấp dữ liệu cho container | Làm lộ hoặc thay đổi host paths nếu daemon và policy cho phép |
| Network | Tạo network/publish ports | Đổi exposure, đường di chuyển ngang hoặc kết nối dịch vụ |
| System/events/info | Kiểm tra daemon, tài nguyên | Tiết lộ topology, phiên bản, cấu hình, hành vi vận hành |

Docker API thông thường **không tự áp RBAC hạt mịn cho mọi người dùng Unix** chỉ vì họ kết nối bằng một Unix socket. Nếu cần phân quyền “người xem”, “người triển khai”, “người vận hành host”, phải chọn **một cơ chế ủy quyền thực sự** và kiểm chứng phạm vi API mà nó kiểm soát.

### 2.3. Quyền của client khác quyền của server

Ví dụ một ứng dụng chạy UID 10001 trong container có thể:

- Bị giới hạn bởi `capabilities.drop: ["ALL"]`.
- Có `no-new-privileges`.
- Không ghi được root filesystem của chính container.
- Vẫn có mạng hoặc socket mount dẫn tới Docker daemon.

Nếu process đó gọi API mà daemon rootful **chấp nhận**, hành động tiếp theo được thực hiện bởi daemon/runtime theo quyền mà server có. Vì thế, **đặc quyền thấp của client không tự bảo đảm hành động server cũng thấp**.

Đây là điểm phải nêu rõ trong threat modeling: một tiến trình không nhất thiết cần khai thác kernel để có tác động host nếu operator đã cung cấp sẵn kênh quản trị daemon.

## 3. Mô hình đe dọa và ranh giới tin cậy

### 3.1. Tài sản cần bảo vệ

- Socket/API và các listener của Docker Engine.
- Host OS/kernel, Docker data root, images, containers, networks và volumes.
- Credentials của Docker client: SSH key, TLS private key, CA/certificate, CI credential.
- Secrets/volumes của các workload trên cùng daemon.
- Quyền registry pull/push, signing keys, build cache và CI secrets.
- Đường audit: Docker events, daemon logs, host process/network audit, SSH/TLS identity logs.
- Khả năng khôi phục server/node từ artifact và cấu hình tin cậy.

### 3.2. Ai cần quyền quản trị và ai không?

| Chủ thể | Nhu cầu hợp lý | Đánh giá quyền |
|---|---|---|
| Host administrator | Quản lý daemon và node | Quyền cao có kiểm soát, identity riêng, audit |
| SRE/operator | Khắc phục sự cố, deploy theo phạm vi | Hạn chế thời gian, scope, change approval |
| Developer workstation | Build/test trên daemon lab | Không tự truy cập daemon production |
| CI/CD build job | Build và push image | Builder riêng/ephemeral, không dùng socket production |
| Dashboard quan sát | Metrics và health | API/telemetry chỉ đọc thật sự, không full Docker API |
| Web application | Phục vụ request nghiệp vụ | Thông thường **không cần** Docker API |
| Container security agent | Thu telemetry hoặc quản lý có điều kiện | Quyền ngoại lệ rõ, giới hạn, audit, node segregation |

### 3.3. Chuỗi điều kiện khi Docker API bị lạm dụng

```mermaid
flowchart TD
    A["Điểm vào: app RCE / CI code / key bị lộ / endpoint mở"] --> B["Client có đường tới Engine API?"]
    B -->|"Không"| X["Không có đường API từ điểm vào này"]
    B -->|"Có"| C["Client có qua được Unix permission / SSH / TLS?"]
    C -->|"Không"| Y["Đường bị chặn tại auth/access"]
    C -->|"Có"| D["Authorization có hạn chế request?"]
    D -->|"Có, đúng phạm vi"| E["Tác động được giới hạn theo policy"]
    D -->|"Không / quá rộng"| F["Daemon xử lý API với quyền của nó"]
    F --> G["Rủi ro ảnh hưởng container, volumes hoặc host"]
    G --> H["Phát hiện, cô lập, ứng phó"]
```

Mũi tên thể hiện **điều kiện có thể xảy ra**; không phải mọi lỗ hổng ứng dụng đều cho quyền tới socket, và không phải mọi daemon đều có quyền root host.

### 3.4. Điểm cần ghi vào một threat scenario

| Trường | Câu hỏi |
|---|---|
| Entry point | Internet request, compromised CI, credential leak, SSH hay network API? |
| Khả năng ban đầu | UID của process, runner role, client cert, Docker group membership? |
| Transport | Unix socket, SSH, TCP/mTLS, proxy? |
| AuthN/AuthZ | Ai được xác thực; được thực hiện chính xác endpoint/verb nào? |
| Daemon privilege | Rootful, rootless, userns-remap, policy bổ sung? |
| Asset impact | Host paths, containers khác, registry, secrets, network, availability? |
| Evidence | Socket mode, listener, logs, CI run, TLS/SSH identity, events? |
| Mitigation | Loại bỏ exposure, hạn chế identity, giảm quyền daemon, isolation? |
| Residual risk | Những quyền còn lại và đường bypass nào cần kiểm tra? |

## 4. Unix socket `docker.sock`: nhạy cảm hơn một file thông thường

### 4.1. Socket quản trị trên Linux

Docker Engine **rootful** thông thường sử dụng Unix socket như `/var/run/docker.sock` (đôi khi là đường liên kết tới `/run/docker.sock`). Docker CLI gửi HTTP-based API request qua socket đó. Host filesystem permission, ACL và policy OS quyết định process nào được mở socket.

Quan sát trên một Linux host lab:

```bash
ls -l /var/run/docker.sock
stat -c '%F %U:%G %a %n' /var/run/docker.sock
id
getent group docker
```

Không phải host nào cũng có socket ở đúng đường dẫn này: rootless mode, remote context, Docker Desktop và cấu hình tùy biến có thể khác. Lệnh `stat` dùng để quan sát, không phải thao tác thay quyền.

### 4.2. Nhóm `docker` có thể mang quyền tương đương root

Trên daemon rootful với API toàn quyền, thành viên nhóm `docker` thường có thể yêu cầu daemon thao tác với host theo quyền của daemon, khiến membership này **gần tương đương quyền quản trị root** về khả năng tác động thực tế.

Điều này khác với user chỉ được phép chạy một ứng dụng trong container:

- Quyền với **daemon socket** là quyền tương tác management API.
- Quyền với **container process** là quyền process sau khi runtime đã thiết lập namespace/capability/policy.
- Quyền của process non-root không tự hạn chế những request mà daemon cho phép thực hiện.

Vì vậy không nên thêm đại trà developer, CI service account hay application user vào nhóm `docker` để giải quyết lỗi “permission denied”.

### 4.3. Các sai lầm nghiêm trọng

1. Đặt socket world-writable bằng `chmod 666`.
2. Dùng cùng một Unix socket rootful cho code từ nhiều tenant không tin cậy.
3. Mount socket vào container web/sidecar hoặc runner nhận code tùy ý.
4. Đưa Unix socket qua một HTTP reverse proxy không có authorization.
5. Coi Unix filesystem permissions là một hệ thống Docker API RBAC hạt mịn.
6. Để socket hoặc client credentials xuất hiện trong backup/share directory mà process khác đọc được.

**Biện pháp mặc định:** giữ socket theo quyền OS được thiết kế, hạn chế thành viên nhóm và loại bỏ các workload không cần gọi API.

## 5. Mount socket vào container và hiểu lầm về read-only

### 5.1. Anti-pattern hay gặp

Ví dụ chỉ để **review**, tuyệt đối không triển khai:

```yaml
# ANTI-PATTERN — socket quản trị được đưa vào ứng dụng web.
services:
  dashboard:
    image: example.invalid/dashboard:review-only
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

Dù container `dashboard` có UID không đặc quyền, nếu process vẫn được phép kết nối socket, nó có thể gửi các request API theo quyền server cho phép. Nếu dashboard bị RCE, quyền của Docker daemon trở thành một yếu tố quyết định hậu quả.

### 5.2. Vì sao `:ro` không tạo API read-only?

`:ro` giới hạn một số thao tác **ghi filesystem qua mount**, không định nghĩa HTTP methods được phép gửi qua socket. Unix socket là **kênh giao tiếp**, không phải file nội dung mà Docker API server tự suy ra rằng request chỉ được đọc.

Vì vậy, mount:

```text
/var/run/docker.sock:/var/run/docker.sock:ro
```

**không đồng nghĩa** một API principal chỉ được gọi `GET`, và cũng **không đảm bảo** các request có tác dụng thay đổi trạng thái bị chặn. Cần một cơ chế authorization/API boundary thực sự.

### 5.3. Thay thế theo nhu cầu nghiệp vụ

| Nhu cầu | Thiết kế rủi ro | Lựa chọn nên đánh giá |
|---|---|---|
| Dashboard chỉ xem trạng thái | Full Docker socket trong web app | Metrics/exporter hoặc API dữ liệu được lọc |
| Agent đọc container logs | API toàn quyền cho mọi collector | Logging driver hoặc trusted host agent |
| Web app khởi chạy job | Gọi daemon host trực tiếp | Service điều phối riêng với allowlist và kiểm soát request |
| CI build image | Shared production Docker socket | Builder cô lập/ephemeral, rootless BuildKit khi phù hợp |
| Debug workload | Expose remote Docker API ra mạng chung | Kênh SSH/VPN/bastion được duyệt, audit và quyền có hạn |

Một Docker proxy có vẻ chỉ cho phép HTTP GET cũng cần review endpoints, response data, API versions và bypass routes. **Không có proxy nào an toàn chỉ vì tên gọi “read-only”.**

## 6. Kênh truy cập Docker API: Unix, SSH và TCP

### 6.1. So sánh

| Kênh | Ví dụ | Cách bảo vệ | Rủi ro chính |
|---|---|---|---|
| **Local Unix socket** | `unix:///var/run/docker.sock` | OS permissions, group/ACL, host policy | Full API access với daemon rootful |
| **Rootless Unix socket** | Thường `unix:///run/user/<uid>/docker.sock` | Quyền của user chạy daemon | Điều khiển tài nguyên của user/daemon |
| **SSH** | `ssh://ops@docker-host.example` | SSH user/key, host verification, bastion/VPN, audit | SSH account vẫn có thể full Docker API |
| **TCP không TLS** | Thường `tcp://host:2375` | Không có bảo đảm TLS/AuthN theo cấu hình này | API có thể bị sử dụng bởi client không được ủy quyền |
| **TCP TLS/mTLS** | Thường `tcp://host:2376` | TLS server/client validation, firewall | Xác thực tốt nhưng chưa tự có per-action AuthZ |

Số cổng `2375`/`2376` là quy ước phổ biến, **không phải** quy tắc bất biến. Docker có thể lắng nghe trên cổng khác; listener được bật bởi daemon options, systemd, Desktop hoặc một proxy.

### 6.2. Docker contexts và biến môi trường

Docker CLI có thể chọn endpoint bằng **context** hoặc biến môi trường như `DOCKER_HOST`/`DOCKER_CONTEXT`.

```bash
docker context ls
docker context show
docker version
printenv DOCKER_HOST
printenv DOCKER_CONTEXT
```

`printenv` có thể không in gì nếu biến chưa được đặt. Các lệnh này không thay container/daemon. Quan sát **endpoint đang dùng** trước khi chạy bất kỳ thao tác tạo/xóa/dừng nào.

Một kịch bản vận hành đáng tránh: CLI đang dùng production context trong khi người vận hành tưởng đang thao tác trên laptop lab. Dùng context naming và change guard phù hợp, nhất là cho lệnh destructive.

### 6.3. Docker Desktop/WSL2

Trên Windows/macOS, Docker Desktop thường sử dụng Linux VM/WSL backend cho Linux containers. CLI ở Windows có thể dùng **Windows named pipe**, trong khi Linux daemon socket ở VM. Vì vậy:

- `ss` hoặc `stat` chạy trên shell Windows không mô tả socket của Linux daemon.
- Một distro WSL khác chưa chắc là host thực tế của Docker daemon.
- Luôn ghi **client host**, **Docker context**, **daemon host** và cơ chế kết nối.

## 7. API trên TCP không TLS: lỗi cấu hình có tác động lớn

### 7.1. Nguy cơ khi phơi lộ Docker API

Một daemon rootful nghe API TCP không xác thực trên một địa chỉ mạng mà attacker có thể kết nối là **bề mặt quản trị nguy hiểm**. Client có thể yêu cầu các hành động cấp daemon, không chỉ đọc thông tin.

Rủi ro gồm:

- Thiếu xác thực principal gọi API.
- Request/response không được TLS bảo vệ trên đường truyền.
- Exposure vô tình qua firewall, VPN routing, container network hoặc cloud security group.
- Thao tác trái phép trên containers, mounts, image, network và host.
- Mở đường tới tài sản khác trên cùng daemon nếu attacker đã có foothold trên một workload.

Không có port publish của một container **không chứng minh** daemon API không thể truy cập; đây là hai endpoint khác nhau.

### 7.2. Anti-pattern để nhận diện, không áp dụng

```json
{
  "hosts": ["tcp://0.0.0.0:2375"]
}
```

Đây là **ví dụ cấu hình rủi ro**, KHÔNG lưu vào `daemon.json` hoặc khởi chạy daemon theo mẫu này. Nó minh họa một listener TCP diện rộng không thể hiện TLS/AuthN. Người học chỉ cần phân tích rủi ro.

**Lưu ý:** Docker có thể dùng systemd unit flags `-H`. Khai báo `hosts` trong `daemon.json` trong khi systemd đã đặt `-H` có thể gây **xung đột khiến daemon không khởi động**. Khi thay đổi production, phải xem mọi nguồn config và có rollback.

### 7.3. Đừng nhầm hiện tượng với kết luận

| Quan sát | Kết luận hợp lý | Chưa thể kết luận |
|---|---|---|
| Có listener TCP 2375 | Nên xác minh process, protocol và exposure | Chắc chắn là Docker API |
| Không có listener 2375 | Không thấy endpoint trên cổng đó | Không có Docker API TCP ở cổng khác |
| Docker TCP API trong mạng private | Rủi ro phụ thuộc network reachability/AuthN | Mọi workload đều không thể truy cập |
| Docker context trỏ SSH endpoint | Client dùng SSH theo context đó | Mọi client khác đều bị chặn |
| TCP 2376 có TLS | Có thể có bảo vệ transport | Có mTLS/AuthZ đúng, client key được bảo quản |

## 8. SSH: quản trị từ xa không cần phơi lộ TCP Docker API

### 8.1. Lợi ích và giới hạn

Docker CLI hỗ trợ Docker context kiểu SSH, dùng SSH để kết nối tới server. SSH cung cấp xác thực user/host, mã hóa và có thể tích hợp với bastion, MFA, audit theo hạ tầng tổ chức.

**Tuy nhiên:** SSH chỉ bảo vệ đường vào. Khi account trên remote host có quyền gọi Unix socket rootful, request API hợp lệ từ account đó vẫn có thể là full management quyền cao.

### 8.2. Ví dụ chỉ dùng cho host lab được phép

```bash
# Không tạo listener TCP; chỉ lưu endpoint context ở client.
docker context create lab-ssh \
  --docker "host=ssh://ops@docker-host.example"

# Lệnh chỉ đọc khi account/host đích là môi trường lab được phép.
docker --context lab-ssh version
docker --context lab-ssh info --format '{{.Name}}'
```

Hostname là ví dụ; không dùng để cố đăng nhập máy thực không có quyền. Việc tạo context local không tự thay cấu hình daemon trên host.

Cần bảo đảm:

- Kiểm tra SSH host key; không vô hiệu StrictHostKeyChecking để bỏ lỗi.
- SSH account dùng danh tính riêng, quyền tối thiểu theo nhu cầu.
- Không chia sẻ private key giữa nhiều nhân sự/jobs.
- Log được principals, host và thời gian; có quy trình revoke.
- Nếu access Docker socket rootful vẫn rộng, ghi nhận rủi ro còn lại và giới hạn principal.

## 9. TCP bảo mật: TLS/mTLS, firewall và chứng chỉ

### 9.1. TLS giải quyết hai câu hỏi

1. **Server identity và transport confidentiality:** client xác nhận đang trao đổi với server đúng, tránh nghe lén/chỉnh sửa trên đường truyền.
2. **Client authentication (mTLS):** server chỉ chấp nhận client trình chứng chỉ/khóa được tin cậy theo cấu hình.

Khi dùng TCP API, phải thiết kế **TLS verification thực sự**, client credential lifecycle và network allowlist. Đừng chỉ dựa vào một cổng “có vẻ là TLS”.

### 9.2. Checklist bảo vệ TCP API

| Kiểm soát | Mục tiêu | Bằng chứng |
|---|---|---|
| Bind interface | Chỉ management interface/subnet | Daemon config, `ss` và firewall |
| Firewall/ACL | Không cho workload/public network gọi API | Network ACL, security group, kiểm tra từ vùng cho phép |
| Server certificate | CN/SAN/hostname phù hợp, chain hợp lệ | TLS verification, cert inventory |
| Client certificate verification | Chỉ cấp phép cho client có danh tính được phê duyệt | mTLS settings, kiểm thử authorized client |
| Key protection | Private key không bị sao chép/đưa vào image | Secret store, file mode, rotation policy |
| Authorization | Client chỉ thực hiện thao tác được duyệt | AuthZ policy/plugin/proxy, negative tests |
| Audit | Ánh xạ client identity vào request/hành động | TLS/proxy/daemon/host audit |
| Revocation | Có cách vô hiệu credential bị lộ | CA/lifecycle, cert expiry và incident runbook |

Docker Engine có các tham số như `--tlsverify`, `--tlscacert`, `--tlscert`, `--tlskey`. Cần theo tài liệu Docker Engine và phiên bản thực tế, **không tự mở public listener** chỉ để thử ví dụ.

### 9.3. Các sai lầm thường gặp

- Chỉ bật mã hóa server-side, **không buộc client authentication**.
- Cấp cùng một client certificate cho mọi người và runner.
- Dùng chứng chỉ tự ký nhưng bỏ kiểm tra server hostname/CA không có quản trị.
- Lưu TLS private key trong repository, container image hoặc output debug.
- Mở TCP API ra Internet “vì đã có mTLS”.
- Quên endpoint Unix socket gốc vẫn truy cập được, có thể bypass proxy policy.
- Tin mTLS tự tạo Docker API RBAC hạt mịn.

**Mấu chốt:** mTLS xác thực ai được kết nối; còn **được làm gì** là bài toán authorization riêng.

## 10. Authentication và authorization: hai tầng khác nhau

### 10.1. AuthN, AuthZ và accountability

- **Authentication:** client là ai? Ví dụ principal SSH hoặc client TLS identity.
- **Authorization:** principal đó được phép gọi API endpoint/operation nào?
- **Audit/accountability:** có thể quy hành động cho principal nào với thời gian và kết quả ra sao?

Unix socket quyền chặt có thể hạn chế **ai kết nối**, nhưng khi các user cùng truy cập daemon rootful với quyền đầy đủ, không có sự khác biệt “view-only” theo nhóm Unix đơn thuần.

### 10.2. Authorization plugin hoặc proxy có kiểm soát

Một số triển khai dùng **Docker authorization plugin** hoặc API gateway/proxy để thêm policy. Cần kiểm tra:

1. Có kiểm soát tất cả các HTTP methods/endpoints và API versions được hỗ trợ không?
2. Có giới hạn tài nguyên theo tenant/workload không?
3. Có tránh bypass qua Unix socket gốc hoặc một endpoint TCP khác không?
4. Có fail closed khi plugin/proxy không hoạt động không?
5. Có kiểm toán/kiểm thử negative cases, thay đổi policy và ownership không?
6. Những endpoints được xem read-only có lộ metadata hoặc secrets không?

Một proxy chỉ lọc GET không chắc tạo API read-only an toàn, vì semantics, endpoint phụ và dữ liệu phản hồi cần được xem xét. Không có một cờ Docker CLI đơn giản nào biến full Engine API thành read-only RBAC cho mọi nhóm user.

### 10.3. Tối thiểu hóa API thay vì gán full socket

- Dashboard chỉ cần metric → xuất metrics đã lọc.
- Job scheduler chỉ cần chạy một loại workload → API nghiệp vụ và service điều phối riêng có allowlist.
- Log collector → logging driver/agent chuyên dụng, không cấp create/exec.
- Builder → môi trường build riêng, không có quyền với workload production.
- Hỗ trợ vận hành → quyền tạm thời, SSH/bastion và change approval.

**Đặc quyền nhỏ nhất tại lớp API** thường đạt tốt hơn bằng thiết kế không đưa Engine API trực tiếp tới ứng dụng.

## 11. Rootful, rootless và user namespace remapping

### 11.1. Rootful daemon

Docker daemon rootful truyền thống có thể thực hiện tác vụ host đặc quyền. Full API access tới daemon này cần được quản lý như quyền cao trên node. Dù container chạy non-root, NNP và seccomp, kẻ tấn công có đường gọi daemon vẫn có khả năng vượt những hạn chế đó **qua giao diện quản trị**, nếu daemon chấp nhận request.

### 11.2. Rootless mode

**Rootless Docker** vận hành daemon/container dưới một user không đặc quyền, dùng user namespaces và các thành phần hỗ trợ để giảm quyền host.

- Socket thường nằm dưới runtime directory của user, ví dụ `/run/user/<uid>/docker.sock`.
- Full API vẫn quản lý toàn bộ container/tài nguyên mà daemon rootless của user sở hữu.
- Không tạo Linux kernel riêng; vẫn cần vá kernel/runtime và bảo vệ app/secrets.
- Networking, device access, storage và cgroup support có thể khác theo nền tảng.
- Rootless daemon không tự làm SSH/TLS credential bị lộ trở nên vô hại.

### 11.3. Userns-remap khác rootless

| Mô hình | Daemon có thể root? | Điều giảm thiểu chính | Điều còn lại |
|---|---|---|---|
| Rootful + `--user 10001` | Có | Process ứng dụng không mặc định là root | Daemon API vẫn quyền cao |
| Rootful + `userns-remap` | Có | Ánh xạ UID/GID của container sang UID/GID host khác | Daemon vẫn rootful; socket cần bảo vệ |
| Rootless daemon | Thông thường không | Giảm quyền daemon/container đối với host | API vẫn nhạy cảm và kernel chung |
| VM/sandbox bổ sung | Tùy mô hình | Thêm ranh giới kernel/hypervisor/sandbox | Vẫn cần bảo vệ API/identity/artifacts |

**Đừng đồng nhất** Dockerfile `USER app` với rootless engine. Một trường trong Dockerfile không thể chứng minh daemon đang chạy dưới user không đặc quyền.

## 12. Bảo vệ host chạy Docker daemon

### 12.1. Các lớp phòng thủ cấp host

- Cập nhật Linux kernel, Docker Engine, containerd và OCI runtime theo advisory vendor.
- Hạn chế root/sudo và membership nhóm `docker`; mỗi người dùng danh tính riêng.
- Bảo vệ daemon config, sockets, Docker data root, private keys và registry credentials.
- Giới hạn management network bằng firewall/security groups/VPN/bastion.
- Áp SELinux/AppArmor/seccomp, user namespace, capability và mount policy phù hợp.
- Ngăn container nghiệp vụ sử dụng `privileged`, host mounts và runtime sockets trừ ngoại lệ có chủ đích.
- Tách build runners khỏi production hosts; cân nhắc rootless/ephemeral builders.
- Thiết lập host audit và log retention an toàn, giám sát thay đổi daemon config, listener và workloads.
- Quản lý disk/cgroup pressure, backup/restore và chiến lược thay node tin cậy.

### 12.2. Docker data root cũng là tài sản nhạy cảm

Trên Linux rootful, Docker thường lưu image layers, metadata và volumes trong thư mục như `/var/lib/docker` trừ khi có cấu hình `data-root` khác. Không:

- Chia sẻ data root với mọi user hoặc mount toàn bộ vào container ứng dụng.
- Mở chmod/chown rộng để khắc phục lỗi permissions.
- Sửa trực tiếp internal engine data files bằng script không được hỗ trợ.
- Gọi bản sao nóng của data root là backup nhất quán nếu chưa kiểm chứng cơ chế storage.

Backup phải theo loại volume/filesystem và yêu cầu ứng dụng; khóa sao lưu và secrets phải được quản lý độc lập.

### 12.3. Quản lý cấu hình daemon mà không làm mất khả năng phục hồi

Nguồn cấu hình có thể nằm ở `daemon.json`, systemd service/drop-ins, tham số khởi chạy, Docker Desktop hoặc rootless user config. Trên Linux, nếu `hosts` trong `daemon.json` xung đột với các cờ `-H` từ systemd, daemon có thể không khởi động.

Với thay đổi listener, TLS, storage hoặc rootless:

1. Ghi baseline và backup cấu hình đúng phạm vi.
2. Review threat model, identity và network impact.
3. Thử trên lab/staging tương đồng.
4. Chuẩn bị đường quản trị dự phòng và kế hoạch rollback.
5. Triển khai theo change window.
6. Xác minh daemon health, socket/ports, authentication, policy, logging và workloads.
7. Ghi lại owner, audit và lần kiểm tra tiếp theo.

**Không** thay đổi daemon production trong các bài lab của bài học này.

## 13. Docker API trong CI/CD và chuỗi cung ứng phần mềm

### 13.1. Vì sao CI runner đặc biệt nhạy cảm?

Một job CI thường chạy script lấy từ source repository, dependencies, Dockerfile hoặc pull request. Nếu job đó được quyền gọi Docker daemon **rootful của host dùng chung**, code không tin cậy có thể lợi dụng quyền daemon, bất kể job vốn không chạy với UID root.

```mermaid
flowchart LR
    PR["Source / pull request"] --> RUNNER["CI runner / job"]
    RUNNER --> BUILDER["Builder / Docker Engine API"]
    BUILDER --> ART["Image + SBOM + provenance"]
    ART --> REG["Registry"]
    REG --> PROD["Production runtime"]
    BUILDER -. "Nếu dùng daemon host chung" .-> HOST["Build host / workload khác"]
```

Một pipeline có thể cần build/push nhưng **không cần quyền quản trị Docker host production**. Quyền quá rộng biến sự cố dependency hoặc PR thành nguy cơ ảnh hưởng cả node.

### 13.2. Phân tách quyền theo giai đoạn

| Giai đoạn | Quyền thực sự cần | Không nên cấp |
|---|---|---|
| Checkout/source analysis | Đọc source và dependency metadata | Production Docker socket, cloud-admin credential |
| Build | Build image trên builder chuyên dụng | Full daemon API của node production |
| Scan/SBOM | Đọc artifact, đối chiếu dependency/CVE | Quyền create/exec container trên host nếu không cần |
| Sign/attest | Credential ký được bảo vệ, giới hạn | Signing private key cho mọi job từ fork/PR |
| Push registry | Token scoped tới repository | Registry admin toàn tổ chức |
| Deploy | Deploy đúng image digest đã duyệt | Rootful Docker API cho mọi developer hoặc CI job |
| Runtime | UID, capabilities, secrets và network tối thiểu | Runtime socket mounts, hostPath, privileged ngoài ngoại lệ |

### 13.3. Phương án giảm đặc quyền build

- **Builder/runner ephemeral** để hạn chế dữ liệu tồn tại giữa các jobs.
- **Rootless BuildKit** trong môi trường hỗ trợ, kết hợp cô lập network/storage.
- **Build host pool riêng**, không cùng node với production workload.
- **Build secrets** qua cơ chế secret mount thay vì ARG/ENV hoặc chép credential vào layers.
- **Provenance, attestations, SBOM, image scanning** và pin digest theo policy.
- **Scoped registry token** và rotation sau khi runner bị nghi xâm nhập.
- Kiểm soát **trusted branch/PR boundary** trước khi cấp permission build/sign/deploy.

Không công nghệ builder nào tự giải quyết toàn bộ vấn đề. Phải xác định “ai gửi job”, “job có thể đọc secret nào”, “daemon của builder chạy với quyền nào”, “image được đưa tới registry/deploy ra sao”.

## 14. Liên hệ Kubernetes và container runtimes khác

### 14.1. Kubernetes không phải lúc nào dùng Docker Engine

Nhiều cluster Kubernetes Linux hiện đại sử dụng **containerd** hoặc **CRI-O** qua Container Runtime Interface (CRI) và **không chạy dockerd** trên worker node. Vì thế không mặc định có `/var/run/docker.sock` hoặc `docker ps` trên mọi node.

Tuy nhiên, các giao diện sau vẫn có rủi ro quản trị riêng:

- Container runtime sockets (containerd/CRI-O), quyền tạo/dừng container và mount/namespace.
- **Kubelet** và node credentials.
- Kubernetes API credentials, ServiceAccounts và RBAC.
- Host filesystem/hostPath chứa config hoặc secret của node.
- Privileged DaemonSets/agents cần truy cập tài nguyên host.

**Nguyên tắc chuyển giao:** bảo vệ **bất kỳ runtime control socket/API nào**, không chỉ socket tên “docker.sock”.

### 14.2. Pod có hostPath tới socket runtime

Nếu Pod mount một host socket của daemon/runtime, process trong Pod có thể có kênh điều khiển ngoài phạm vi privilege của container. Dù `volumeMounts.readOnly: true`, nó **không biến protocol thành read-only**.

Các lớp phòng vệ cần phối hợp:

1. Pod Security Admission/standards để hạn chế `hostPath`, `privileged` và host namespaces.
2. RBAC giới hạn ai được tạo hoặc sửa workloads nhạy cảm.
3. NetworkPolicy kiểm soát kết nối network; lưu ý nó **không thay** filesystem/socket permission.
4. SELinux/AppArmor và host permissions để giới hạn process.
5. Trusted node agent có quyền tối thiểu và audit riêng nếu buộc phải dùng runtime API.

### 14.3. Ba hệ thống ủy quyền không giống nhau

| Hệ thống | Bảo vệ cái gì? | Không tự làm gì? |
|---|---|---|
| Kubernetes RBAC | Kubernetes API verbs/resources | Không trực tiếp tạo RBAC cho Docker/CRI socket |
| Pod Admission/PSS | Workload spec được phép triển khai | Không thay quyền network/socket trên host nếu có đường bypass |
| Runtime/host endpoint control | Quyền tới Docker/containerd/CRI API | Không tự giới hạn ServiceAccount token/cloud IAM |

Một Pod chỉ có quyền Kubernetes API read-only nhưng lại được cấp full Docker socket vẫn có thể là rủi ro lớn trên host. Threat modeling phải xét **tất cả ranh giới**.

## 15. Chính sách phòng ngừa API exposure và đặc quyền

### 15.1. Không phơi lộ trước; chỉ mở khi đã có yêu cầu rõ

Một hướng thiết kế:

1. **Không** bật remote TCP API mặc định.
2. Với admin local: dùng Unix socket và Unix permissions/identity được kiểm soát.
3. Với admin remote: cân nhắc **SSH** hoặc **TLS/mTLS** trên mạng quản trị.
4. Nếu nhiều vai trò cần quyền khác nhau: dùng authorization plugin/proxy hoặc control plane chuyên biệt, kiểm chứng quyền bằng negative tests.
5. Với CI: dùng builder tách biệt và không cấp Docker socket production.
6. Với dashboard/app: cung cấp telemetry/API nghiệp vụ cần thiết thay vì full Engine API.
7. Với workload đặc thù: exception có owner, thời hạn, audit, isolation và kế hoạch loại bỏ.

### 15.2. Chỉ một lớp kiểm soát là chưa đủ

| Biện pháp | Đóng góp | Rủi ro còn lại |
|---|---|---|
| Unix socket mode `0660` | Hạn chế user/group truy cập socket | Thành viên nhóm vẫn có API rộng |
| SSH | Xác thực user/host và mã hóa kênh | SSH account vẫn có quyền Docker của host |
| mTLS | Xác thực client/server, bảo vệ đường truyền | Client hợp lệ vẫn có thể có quyền API rộng |
| Firewall | Giới hạn địa chỉ nguồn | Workload/attacker bên trong vùng được phép vẫn có thể kết nối |
| Authorization proxy/plugin | Giới hạn endpoints theo policy | Có thể bypass bằng socket gốc hoặc rule sai |
| Rootless daemon | Giảm mức đặc quyền host của daemon | API vẫn nhạy cảm trong scope user; kernel chung |
| Non-root container | Giảm quyền process ứng dụng | Không giảm đặc quyền daemon được kết nối |
| Seccomp/SELinux | Giảm hành vi kernel/file của process | Không thay API authorization nếu daemon nhận request hợp lệ |
| Image scan/SBOM | Xác định vulnerabilities/đầu vào artifact | Không xác nhận socket/daemon API an toàn |
| Audit/monitoring | Phát hiện và hỗ trợ truy vết | Không chủ động chặn nếu không có phòng ngừa |

### 15.3. Quản lý ngoại lệ

Một số monitoring/system agents có nhu cầu runtime API thật. Mỗi ngoại lệ cần:

- Tên owner và nhu cầu nghiệp vụ.
- Danh sách API functions/resource được phép; không ghi “full access cho tiện”.
- Danh tính riêng và phạm vi node/namespace.
- Mô hình deployment cô lập, không internet-facing.
- Cách thu log và phản ứng nếu agent bị chiếm.
- Review date và kế hoạch cắt giảm đặc quyền.

Không được dùng nhãn “internal trusted agent” như một bảo đảm lâu dài khi agent nhận input không tin cậy, có dependency bị lỗi hoặc quyền cập nhật được mở quá rộng.

## 16. Quan sát và audit Docker Engine

### 16.1. Các nguồn dữ liệu có thể dùng

| Nguồn | Câu hỏi có thể trả lời | Giới hạn |
|---|---|---|
| `docker events` | Container/image/network/volume có sự kiện gì, lúc nào? | Không luôn gắn người gọi HTTP cụ thể |
| Docker daemon logs | Engine lỗi/khởi động lại/cấu hình, một số thao tác | Chi tiết tùy logging và nền tảng |
| systemd/journal | Dịch vụ Docker có thay đổi, restart, lỗi không? | Không có trên mọi host/Desktop |
| SSH auth logs | Principal nào đăng nhập host quản trị? | Không tự tương ứng từng API operation |
| TLS/proxy access logs | Client cert identity, request khi proxy được cấu hình audit | Phải bảo vệ logs, có thể bị bypass bằng socket gốc |
| Linux auditd/eBPF | Process nào truy cập socket/file, hoạt động kernel nào? | Cần policy phù hợp; có false positives/overhead |
| CI/job audit | Ai chạy job, commit/branch nào, artifact gì? | Job có thể bị xâm nhập hoặc log không đủ |
| Registry audit | Ai push/pull/delete image/tag? | Khác với Docker host API audit |
| Kubernetes audit | Ai gọi Kubernetes API? | Không tự ghi Docker socket/API requests |

### 16.2. Tín hiệu đáng điều tra

- Một user/process mới được thêm vào nhóm `docker`.
- Socket mode/owner thay đổi bất thường hoặc socket được mount vào workload mới.
- Docker daemon bắt đầu lắng nghe TCP trên interface không nằm trong thiết kế.
- Certificate/client key được cấp mới mà không có change request.
- `daemon.json` hoặc systemd drop-in thay đổi ngoài maintenance window.
- Container mới dùng `privileged`, host mounts, network/host namespaces đặc biệt.
- Hàng loạt containers dừng/xóa, volumes biến mất hoặc image mới từ registry không cho phép.
- CI pipeline bất ngờ thao tác Docker host không thuộc build pool.
- Daemon log/audit agent ngừng hoạt động đồng thời với thay đổi workload.

**Cảnh báo không tự bằng chứng xâm nhập.** Cần nối sự kiện theo node, time, container ID, image digest, identity và change record.

### 16.3. API read-only cũng có thể làm lộ dữ liệu

Một request không thay đổi state vẫn có thể trả:

- Hostname, runtime version và network topology.
- Danh sách workloads và mount paths.
- Metadata image và container configuration.
- Logs hoặc environment/arguments có nội dung nhạy cảm nếu endpoint/permissions cho phép.

Vì vậy, phân quyền “chỉ đọc” vẫn cần **data minimization** và kiểm soát dữ liệu trả về.

## 17. Ứng phó sự cố khi nghi daemon hoặc API bị lạm dụng

### 17.1. Phân loại nhanh

- **Exposed endpoint chưa có bằng chứng truy cập**: rủi ro cần chặn exposure và kiểm tra logs.
- **Credential leak**: SSH key/client TLS cert hoặc account được cấp quyền API bị lộ.
- **Unauthorized API access**: request từ client ngoài danh sách phê duyệt.
- **Unauthorized changes**: containers, volumes, networks hoặc images bị thay đổi.
- **Possible host compromise**: daemon rootful có thể đã thực thi request ảnh hưởng host.
- **Supply-chain impact**: registry/pipeline/image được cập nhật trái phép thông qua quyền daemon/CI.

### 17.2. Runbook gợi ý

```mermaid
flowchart TD
    A["Cảnh báo Docker socket/API/daemon"] --> B["Xác định host, context, endpoint, client identity, thời gian"]
    B --> C["Bảo toàn Docker events, host audit, SSH/TLS, CI và registry logs"]
    C --> D{"Có dấu hiệu quyền host bị lạm dụng?"}
    D -->|"Chưa rõ"| E["Giới hạn access; kiểm tra timeline và phạm vi"]
    D -->|"Có / nghi ngờ mạnh"| F["Cô lập node theo IR runbook; giữ chứng cứ"]
    E --> G["Thu hồi keys/certs/tài khoản; chặn endpoint nguy hiểm"]
    F --> G
    G --> H["Đánh giá toàn bộ workloads, volumes, secrets trên daemon"]
    H --> I["Khắc phục root cause, vá daemon, khôi phục host/artifact tin cậy"]
    I --> J["Xác minh authentication, authorization, listeners và detection"]
```

**Không** xóa container hoặc restart daemon ngay lập tức trong mọi tình huống: có thể làm mất volatile evidence. Thứ tự thu thập và cô lập cần cân nhắc tốc độ lan rộng và runbook tổ chức.

### 17.3. Mở rộng phạm vi khi daemon rootful có thể bị điều khiển

Kiểm tra:

1. Docker host/kernel/runtime và bất thường host filesystem/processes.
2. Mọi workload/volumes trên **cùng daemon**, không chỉ container gây sự cố.
3. Docker data root và những mounts/credentials có thể lộ.
4. CI runner credentials, registry push/pull token, signing keys nếu reachable.
5. Network changes và các host/cluster khác bị ảnh hưởng qua credential đã sử dụng.
6. Tính toàn vẹn logs; khi nghi root host đã bị kiểm soát, **không tin tuyệt đối dữ liệu ngay trên node**.
7. Nhu cầu **reimage/rebuild host từ nguồn tin cậy** và rotate secrets trước khi đưa workload trở lại.

### 17.4. Bảng xử lý theo nguyên nhân

| Nguyên nhân | Khắc phục trọng tâm |
|---|---|
| TCP API không TLS có thể tới được từ mạng không tin cậy | Chặn listener/reachability theo change plan, dùng SSH hoặc mTLS/management network |
| Socket world-writable | Khôi phục quyền OS, đánh giá đã bị gọi API chưa, review group/ACL |
| Socket mounted trong web container | Loại bỏ mount, dùng telemetry/proxy được kiểm soát thay vì full API |
| SSH/client certificate bị lộ | Thu hồi/rotate credential, audit mọi phiên liên quan |
| CI code không tin cậy dùng production daemon | Tách builder, tăng isolation, quyền registry/secret tối thiểu |
| Daemon/kernel/runtime CVE | Vá theo vendor và cập nhật node lifecycle, kiểm tra compromise indicators |
| Thiếu audit identity | Thiết kế SSH/TLS/proxy/host logs có correlation và retention |
| Privileged containers hàng loạt | Policy/admission, exceptions rõ ràng, tách node phù hợp |

## 18. Lab 1 — Kiểm tra Docker context và phạm vi endpoint

### 18.1. Chuẩn bị an toàn

Máy lab có Docker CLI và Engine đang hoạt động; chỉ kiểm tra trong môi trường được cấp quyền. **Không** mở TCP Docker API và không chạy các lệnh xóa/dừng workload production.

```bash
docker context ls
docker context show
docker version
docker info --format 'Name={{.Name}} SecurityOptions={{json .SecurityOptions}}'
```

### 18.2. Cần ghi lại

| Thuộc tính | Ghi chép |
|---|---|
| Client host | Linux native, Docker Desktop/WSL2 hay một remote workstation? |
| Docker context | Tên đang chọn và lý do sử dụng |
| Endpoint | Unix/SSH/TCP, không chép thông tin bí mật |
| Engine host | Server hostname và phiên bản daemon |
| Security options | Dấu hiệu rootless/userns, đối chiếu config thực |
| Trust boundary | User/CI nào có quyền kết nối endpoint? |

**Câu hỏi:** khi `docker context show` trả về context production, có cần chạy `docker stop` để chứng minh quyền quản trị không? **Không**; chỉ dùng lệnh read-only và kiểm tra danh tính/authorization theo phương pháp có phê duyệt.

## 19. Lab 2 — Quan sát Unix socket và quyền OS

Trên Linux host lab chạy rootful Docker:

```bash
id
getent group docker
ls -l /var/run/docker.sock
stat -c '%A %U:%G %n' /var/run/docker.sock
```

Nếu có quyền socket và `curl` hỗ trợ Unix domain socket:

```bash
# GET endpoint đơn giản, không thay đổi daemon.
curl --silent --show-error \
  --unix-socket /var/run/docker.sock \
  http://localhost/_ping
```

Kết quả thường là `OK` nếu được daemon chấp nhận. Nhưng:

- Permission denied với user không được phê duyệt có thể là **hành vi bảo vệ đúng**.
- Nếu đang dùng rootless, socket có thể ở path khác.
- Nếu Docker Desktop chạy trong Linux VM, host shell hiện tại có thể không thấy socket đó.
- Thành công với `/_ping` chỉ chứng minh client gọi được một endpoint, **không chứng minh API đã được ủy quyền giới hạn**.
- Không khắc phục lỗi bằng `chmod 666` hoặc tự ý thêm user vào nhóm `docker`.

**Câu hỏi:** nếu một web process cùng user có quyền mở socket rootful, ảnh hưởng của RCE trong web app thay đổi thế nào? Hãy mô tả bằng mô hình **process → socket → daemon → host**, không cần thử thao tác nguy hiểm.

## 20. Lab 3 — Phân tích các listeners trên Docker host

Lệnh đọc trên Linux host lab được phép:

```bash
ss -ltnp
systemctl status docker --no-pager
systemctl cat docker
docker context ls
```

`systemctl` không có trên mọi host hoặc Docker Desktop. Khi không có quyền root, `ss` có thể không hiển thị process/PID, nhưng có thể vẫn thấy listening addresses.

**Tình huống phân tích:**

| Listener giả định | Điều cần xác minh |
|---|---|
| `127.0.0.1:2375` | Có thực là Docker API? Loopback/forwarding/access có phù hợp không? |
| `10.20.5.4:2376` | Có mTLS verify, firewall/ACL management, client identities riêng không? |
| `0.0.0.0:8080` | Docker API proxy, web UI hay ứng dụng khác? Có authorization và audit không? |
| Không có hai cổng trên | Có endpoint qua port khác, SSH, Unix socket hay Desktop pipe không? |

**Đáp án:** chỉ từ port number không thể kết luận Docker API an toàn hay bị lộ. Phải đối chiếu process, daemon config, remote reachability và auth controls. Lab chỉ **phân tích**, không chủ động quét mạng hay mở listener mới.

## 21. Lab 4 — Review anti-pattern socket mount trong Compose

Đoạn dưới đây chỉ để thảo luận **trên giấy**:

```yaml
# KHÔNG TRIỂN KHAI
services:
  web-ui:
    image: registry.example.invalid/web-ui:latest
    ports:
      - "8080:8080"
    read_only: true
    cap_drop: ["ALL"]
    security_opt:
      - no-new-privileges:true
    volumes:
      - /var/run/docker.sock:/var/run/docker.sock:ro
```

### 21.1. Nhiệm vụ

1. Xác định những cấu hình làm giảm quyền process.
2. Chỉ ra ranh giới nào bị mở qua socket.
3. Giải thích vì sao `read_only`, `cap_drop` và `no-new-privileges` không sửa vấn đề full Docker API.
4. Đề xuất kiến trúc dashboard chỉ nhận metrics/trạng thái đã được lọc.
5. Đề xuất cách kiểm tra identity, quyền API, logs và data exposure nếu một management service thật sự cần Docker API.

### 21.2. Gợi ý

Cấu hình có nhiều lớp hardening đáng giữ, nhưng mount socket rootful là rủi ro lớn. Nếu web app bị RCE và có quyền kết nối socket, daemon có thể nhận request vượt quyền process. Giải pháp ưu tiên là **gỡ socket khỏi ứng dụng** và chuyển tới agent/control plane riêng có chức năng phù hợp.

Đừng dùng `:ro` như bằng chứng API chỉ đọc. Nếu cần proxy/authorization plugin, kiểm tra đầy đủ các endpoint, API versions, bypass routes và failure modes.

## 22. Lab 5 — Docker events và audit sự cố

### 22.1. Quan sát events

Chỉ chạy trên engine lab được phép, không thay đổi workload:

```bash
docker events --since 10m --until 1s \
  --format '{{.Time}} {{.Type}} {{.Action}} {{.Actor.ID}}'
```

`--until 1s` cho mốc quá khứ gần thời điểm chạy để lệnh kết thúc, thay vì chờ liên tục. Nếu không có event, kết quả rỗng là bình thường.

### 22.2. Giải thích hạn chế

`docker events` hữu ích cho timeline nhưng không đảm bảo:

- Lưu toàn bộ lịch sử sự kiện vô thời hạn.
- Biết chính xác client TLS/SSH nào yêu cầu operation.
- Có đầy đủ HTTP request/response để phân loại authorized versus unauthorized.
- Không bị mất hoặc thay đổi khi host có dấu hiệu compromise.

Để điều tra, kết hợp event với **SSH authentication, TLS/proxy request logs, host audit, CI job log, image digest và change management**. Không log private keys, authorization headers hoặc raw secrets.

### 22.3. Câu hỏi thảo luận

Nếu thấy một container lạ được tạo lúc 02:00 nhưng không có client principal trong Docker events, bạn cần những nguồn bằng chứng nào để xác định có phải CI deploy hợp lệ hay không? Hãy ghi ít nhất bốn nguồn, phân biệt **quan sát** với **giả thuyết**.

## 23. Checklist kiểm toán Docker daemon và API

Đánh dấu chỉ khi có **bằng chứng tương ứng**, không chỉ vì tồn tại một dòng cấu hình:

- [ ] Xác định đúng Linux host/VM hoặc server chạy daemon.
- [ ] Kiểm tra Docker context, `DOCKER_HOST` và endpoint đang sử dụng.
- [ ] Kiểm kê **mọi** Unix socket, SSH/TCP listener và API proxy.
- [ ] Không có TCP Docker API không xác thực tới mạng không tin cậy.
- [ ] Remote access dùng SSH hoặc TLS/mTLS được xác minh.
- [ ] Management network có firewall/ACL, chỉ principal/IP được duyệt.
- [ ] Xác thực server/client đúng, private keys được bảo vệ và có vòng đời rotation.
- [ ] Có cơ chế AuthZ nếu các vai trò phải thực hiện quyền khác nhau; đã kiểm thử bypass.
- [ ] Chỉ user/agent được phê duyệt có quyền Unix socket hoặc nhóm `docker`.
- [ ] Socket không world-writable, không mount vào app không cần.
- [ ] Không coi socket mount `:ro` là API read-only.
- [ ] Đã kiểm tra daemon rootful/rootless/userns-remap và phạm vi quyền thật.
- [ ] Kernel, Docker Engine và container runtime được theo dõi phiên bản và cập nhật.
- [ ] Daemon config/systemd flags có quản lý thay đổi, rollback và audit.
- [ ] Host filesystem, Docker data root, volumes và backups có quyền chặt.
- [ ] CI không dùng Docker daemon production để build code không tin cậy.
- [ ] Registry/push credentials, SBOM, scan, image digest và provenance được kiểm soát theo pipeline.
- [ ] Runtime socket mounts, privileged containers và hostPath được phát hiện/kiểm soát bằng policy.
- [ ] Events/daemon logs/SSH/TLS/host audit có thể ghép timeline.
- [ ] Có runbook cô lập host, thu hồi credential, reimage node và kiểm chứng sau xử lý.
- [ ] Đã ghi residual risks, exception owners và ngày review.

## 24. Câu hỏi ôn tập với đáp án

1. **Docker CLI có trực tiếp tạo Linux container không?** Không; nó gửi yêu cầu API tới Docker Engine, daemon/runtime điều phối tác vụ trên host.
2. **Vì sao nhóm `docker` nhạy cảm trên daemon rootful?** Vì quyền API rộng có thể yêu cầu daemon dùng quyền host cao.
3. **`docker.sock:ro` có tạo Docker read-only API không?** Không; Unix socket vẫn truyền thông điệp API, mount read-only không giới hạn HTTP methods/actions.
4. **Docker rootless có nghĩa tất cả containers dùng kernel riêng không?** Không; rootless giảm quyền daemon/process nhưng Linux kernel vẫn chung.
5. **`--user 10001` có cho thấy daemon rootless không?** Không; đây là danh tính process container, không phải quyền daemon.
6. **TCP port 2375/2376 tự nói lên điều gì?** Chỉ là quy ước thường dùng; phải kiểm tra daemon thực, TLS/authentication, network reachability.
7. **SSH Docker context giải quyết gì?** Xác thực, mã hóa kênh remote; không tự áp per-resource Docker API RBAC.
8. **mTLS khác API authorization ở đâu?** mTLS chứng minh client identity và bảo vệ đường truyền; authorization quyết định client được gọi operation nào.
9. **Vì sao chỉ dùng firewall chưa đủ?** Attacker/workload bên trong vùng được phép hoặc credential bị lộ vẫn có thể gọi endpoint.
10. **Vì sao CI runner không nên dùng rootful daemon production?** Code từ PR/dependency có thể sử dụng quyền daemon mạnh và tác động tài sản host khác.
11. **Tại sao image scan xanh không chứng minh host Docker an toàn?** Scanner không kiểm tra mọi endpoint, socket permissions, TLS/RBAC và kernel/runtime behavior.
12. **Một Pod Kubernetes chạy containerd có `docker.sock` không?** Không mặc định; phải xác định runtime và bảo vệ các API/sockets tương ứng.
13. **`docker events` có ghi đầy đủ client principal không?** Không đảm bảo; cần phối hợp auth/host/network/CI logs.
14. **Khi nghi daemon rootful bị chiếm, chỉ restart Docker có đủ không?** Không; phải điều tra host, workloads, volumes, secrets và cân nhắc reimage/rotate.
15. **Nếu một dashboard chỉ cần xem health, giải pháp nào đúng hướng?** Dùng telemetry/exporter hoặc API riêng được lọc, không trao full Engine API.
16. **Tại sao rootless vẫn phải bảo vệ socket?** Vì socket điều khiển toàn bộ workload và dữ liệu mà rootless daemon/user quản lý.
17. **Nếu port 2375 không mở, Docker API chắc chắn an toàn?** Không; có thể listener port khác, Unix socket sai quyền hoặc đường SSH/credential bị lạm dụng.
18. **Ba nguồn bằng chứng quan trọng khi có API incident?** Identity/access logs, Docker daemon events và host audit; thêm CI/registry/deployment metadata theo tình huống.

## 25. Tài liệu tham khảo và kết luận

Tài liệu chính thức để tra cứu theo **phiên bản Docker Engine, Linux distribution và runtime đang vận hành**:

- [Docker Engine security](https://docs.docker.com/engine/security/): mô hình bảo mật daemon, Docker socket và host.
- [Protect the Docker daemon socket](https://docs.docker.com/engine/security/protect-access/): phương án SSH và TLS.
- [Docker Engine daemon configuration](https://docs.docker.com/engine/daemon/): cấu hình daemon và các nguồn thiết lập.
- [Docker rootless mode](https://docs.docker.com/engine/security/rootless/): khác biệt quyền daemon và cơ chế rootless.
- [Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): lựa chọn kết nối Docker endpoints.
- [Docker Engine API reference](https://docs.docker.com/reference/api/engine/): phạm vi request và các đối tượng có thể quản lý.
- [Docker authorization plugins](https://docs.docker.com/engine/extend/plugins_authorization/): ủy quyền bổ sung cho Engine API.
- [Docker events CLI](https://docs.docker.com/reference/cli/docker/system/events/): timeline sự kiện daemon.
- [Docker Build secrets](https://docs.docker.com/build/building/secrets/): giữ credentials khỏi image layers và build logs.
- [Kubernetes Pod Security Standards](https://kubernetes.io/docs/concepts/security/pod-security-standards/): hạn chế đặc quyền, hostPath và host namespaces.
- [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): audit Kubernetes API, không nhầm với Docker API.
- [NIST SP 800-190 — Application Container Security Guide](https://csrc.nist.gov/pubs/sp/800/190/final): phân tích rủi ro container theo vòng đời.

**Điểm chuyển tiếp:** Docker daemon và API quản trị là một **ranh giới quyền của host**, không đơn thuần là tiện ích của Docker CLI. Hãy bảo vệ theo chuỗi **ai có thể tiếp cận endpoint → được xác thực bằng gì → thao tác API nào được ủy quyền → daemon đang có đặc quyền nào → host và workloads nào có thể bị ảnh hưởng → có thể phát hiện, thu hồi và khôi phục ra sao**. Kết hợp kiểm soát endpoint với image/SBOM/registry, secrets, Linux capabilities, Pod policy và runtime monitoring mới tạo thành phòng thủ nhiều lớp trong DEVSECOPS_CONTAINER_SECURITY.
