# Chuẩn bị môi trường và thao tác với container engine

## Kết nối engine từ xa qua SSH hoặc TLS và bảo vệ API của daemon

Container engine thường cung cấp API để client tạo, chạy, dừng và quản lý container. Trên cùng máy, client có thể kết nối tới Unix socket của daemon. Khi cần quản lý một engine ở máy chủ khác, client phải đi qua một kênh truyền thông được xác thực và bảo vệ. Hai cách thường dùng là vận chuyển API qua SSH hoặc bật TLS với xác thực chứng thư giữa client và daemon.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách container đóng gói và cô lập ứng dụng qua image, layer, runtime, namespaces và cgroups, đồng thời thực hành xây dựng, phân phối và chạy image, quản lý mạng, lưu trữ, tài nguyên, bảo mật và vòng đời triển khai. Kết nối engine từ xa là một phần của quy trình đó: nó cho phép thao tác trên máy chủ triển khai mà không cần đăng nhập tương tác để chạy từng lệnh quản lý container. Vì daemon có quyền điều khiển tiến trình và tài nguyên trên host, bảo vệ đường truy cập API là yêu cầu bảo mật trọng yếu.

### 1. Hiểu đường đi của một yêu cầu tới daemon

Một container engine thường gồm client, daemon và runtime. Client gửi yêu cầu qua API; daemon kiểm tra yêu cầu, quản lý image, mạng, volume và vòng đời container, rồi gọi runtime cấp thấp để tạo tiến trình container. Trên Docker Engine, client `docker` thường giao tiếp với daemon `dockerd` qua Unix socket cục bộ, ví dụ `/var/run/docker.sock` trên Linux.

Khi kết nối từ xa, API vẫn là API của daemon. SSH hoặc TLS bảo vệ kênh truyền và xác thực đầu bên kia. Chúng không thay đổi quyền mà một yêu cầu hợp lệ có thể thực hiện trên daemon.

```mermaid
flowchart LR
    C[Docker CLI hoặc công cụ quản lý] --> T{Kênh kết nối}
    T -->|SSH| S[SSH server trên host]
    T -->|TLS mutual authentication| A[TCP API có TLS]
    S --> U[Unix socket của daemon]
    A --> D[Docker daemon]
    U --> D
    D --> R[Container runtime]
    R --> P[Tiến trình container]
```

Có thể phân biệt ba phạm vi:

- **Kênh truyền:** SSH hoặc TLS bảo vệ dữ liệu trên đường truyền và xác thực peer theo cơ chế tương ứng.
- **Quyền truy cập daemon:** tài khoản SSH, quyền Unix socket hoặc chứng thư client quyết định ai có thể gửi yêu cầu tới API.
- **Quyền của yêu cầu:** daemon và các cơ chế phân quyền bổ sung quyết định thao tác nào được phép. Với daemon chạy root, quyền điều khiển API thường tương đương quyền quản trị rất cao trên host.

### 2. Vì sao API daemon cần được bảo vệ nghiêm ngặt?

API của daemon không chỉ đọc thông tin container. Người có quyền điều khiển daemon thường có thể tạo container mới, mount filesystem của host, truy cập thiết bị, đọc dữ liệu từ volume, thay đổi network hoặc chạy tiến trình với quyền cao. Vì vậy, một endpoint API bị lộ có thể dẫn đến chiếm quyền host.

Docker Engine thường cung cấp Unix socket cục bộ và có thể được cấu hình để lắng nghe trên TCP. Cổng TCP `2375` thường được dùng cho API không mã hóa, còn `2376` thường được dùng cho API qua TLS. Số cổng chỉ là quy ước; tự đổi số cổng không tạo ra bảo mật.

Không mở API không mã hóa ra mạng. Nếu một client có thể truy cập endpoint TCP không được xác thực, người khác có thể giả mạo client và gửi lệnh điều khiển daemon. Ngay cả khi dùng TLS, endpoint vẫn cần giới hạn bằng firewall hoặc mạng quản trị riêng, và chứng thư client phải được quản lý như thông tin xác thực có quyền cao.

### 3. Kết nối engine từ xa qua SSH

Với kết nối SSH, Docker client dùng SSH để mở một kênh tới máy chủ, sau đó chuyển tiếp luồng API tới daemon trên máy chủ. API không cần được công khai trên một cổng TCP riêng. SSH cung cấp mã hóa, xác thực máy chủ bằng host key và xác thực người dùng bằng khóa hoặc cơ chế SSH được tổ chức cho phép.

#### 3.1. Điều kiện chuẩn bị

Trên máy client:

- Có Docker CLI tương thích với daemon đích và OpenSSH client.
- Có tài khoản SSH trên máy chủ, cùng khóa riêng hoặc phương thức xác thực được cấp.
- Đã xác minh host key của máy chủ và lưu đúng fingerprint vào `known_hosts`.

Trên máy chủ:

- SSH server đang hoạt động và chỉ cho phép các nguồn kết nối cần thiết.
- Docker CLI có mặt để cung cấp lệnh `docker system dial-stdio` mà Docker client gọi qua SSH.
- Tài khoản SSH có quyền truy cập đúng socket của daemon. Với Docker daemon rootful, quyền vào nhóm `docker` thường tương đương quyền root trên host; cần xem quyền này như quyền quản trị.

Nếu dùng rootless Docker, daemon chạy dưới tài khoản người dùng và socket thường nằm tại `/run/user/UID/docker.sock`. Có thể chỉ rõ socket này trong địa chỉ SSH nếu phiên bản client và cách triển khai hỗ trợ.

#### 3.2. Thiết lập cấu hình SSH

Ví dụ cấu hình trong `~/.ssh/config` trên máy client:

```sshconfig
Host engine-prod
    HostName engine.example.net
    User docker-ops
    IdentityFile ~/.ssh/id_ed25519_engine
    IdentitiesOnly yes
    StrictHostKeyChecking yes
    UserKnownHostsFile ~/.ssh/known_hosts
```

`engine.example.net`, tên tài khoản và đường dẫn khóa là giá trị minh họa. Trước khi kết nối lần đầu, cần xác minh fingerprint host key qua một kênh đáng tin cậy. Không tắt kiểm tra host key để xử lý cảnh báo kết nối.

Tạo Docker context dùng SSH:

```bash
docker context create engine-prod \
  --description "Production engine over SSH" \
  --docker "host=ssh://docker-ops@engine.example.net"

# Xem các context đã cấu hình
docker context ls

# Kiểm tra thông tin context
docker context inspect engine-prod

# Gửi một yêu cầu tới engine từ xa mà không đổi context mặc định
docker --context engine-prod info
docker --context engine-prod ps
```

Docker client đọc cấu hình máy chủ từ SSH config khi phù hợp. Một lựa chọn khác là dùng trực tiếp biến môi trường:

```bash
export DOCKER_HOST=ssh://docker-ops@engine.example.net
docker info
```

Với daemon rootless, đường dẫn socket có thể được đưa vào địa chỉ SSH theo dạng được client hỗ trợ, ví dụ:

```bash
docker context create engine-rootless \
  --docker "host=ssh://app-ops@engine.example.net/run/user/1001/docker.sock"
```

Địa chỉ socket thực tế phụ thuộc UID và cấu hình rootless trên máy chủ. Hãy xác nhận đường dẫn và quyền truy cập trước khi tạo context.

#### 3.3. Kiểm tra và vận hành

Sau khi tạo context, kiểm tra đúng đích trước khi thực hiện thao tác có tác động:

```bash
docker context ls
docker context inspect engine-prod
docker --context engine-prod version
docker --context engine-prod info
```

`docker context use engine-prod` chuyển context mặc định cho các lệnh tiếp theo của người dùng hiện tại. Nếu thường xuyên quản lý nhiều môi trường, dùng `docker --context engine-prod ...` cho từng lệnh giúp thể hiện rõ đích thao tác và giảm nguy cơ chạy nhầm lệnh trên production. Có thể quay về context cục bộ bằng `docker context use default`.

SSH phù hợp khi tổ chức đã có hạ tầng SSH, muốn dùng cơ chế khóa và chính sách đăng nhập tập trung, hoặc muốn tránh mở cổng API daemon trên mạng. Tuy nhiên, quyền SSH vẫn phải được quản lý cẩn thận: người dùng có quyền điều khiển daemon rootful có thể đạt quyền tương đương root. Nên cấp tài khoản riêng, giới hạn nguồn truy cập, thu hồi khóa khi nhân sự thay đổi và cân nhắc rootless engine nếu phù hợp với workload.

### 4. Kết nối engine từ xa qua TLS

TLS phù hợp khi client cần kết nối trực tiếp tới API daemon qua TCP, ví dụ từ hệ thống CI hoặc máy quản trị trong mạng riêng. Với xác thực hai chiều (mutual TLS, mTLS), daemon trình chứng thư máy chủ để client xác minh; client cũng trình chứng thư để daemon xác minh danh tính client.

Mô hình chứng thư thường gồm:

| Thành phần | Vai trò |
|---|---|
| CA (Certificate Authority) | Ký và quản lý chứng thư được tin cậy cho daemon và client |
| Server certificate | Chứng minh danh tính daemon; SAN phải khớp hostname hoặc địa chỉ client dùng để kết nối |
| Server private key | Cho daemon chứng minh quyền sở hữu server certificate; phải được bảo vệ trên host |
| Client certificate | Chứng minh danh tính client với daemon |
| Client private key | Cho client chứng minh quyền sở hữu client certificate; phải được bảo vệ trên máy client |
| CA certificate trên client | Giúp client xác minh chứng thư máy chủ |
| CA certificate trên daemon | Giúp daemon xác minh chứng thư client |

Không nên dùng chứng thư máy chủ làm chứng thư client nếu không được thiết kế rõ ràng. Nên cấp chứng thư riêng theo vai trò, thời hạn và chính sách thu hồi; chỉ CA được tin cậy mới được ký chứng thư có quyền kết nối tới daemon.

#### 4.1. Chuẩn bị chứng thư

Quy trình PKI có thể thực hiện bằng CA nội bộ hoặc dịch vụ cấp chứng thư của tổ chức:

1. Tạo hoặc sử dụng một CA được bảo vệ. CA private key nên được lưu trong hệ thống kiểm soát truy cập phù hợp, không đặt trên host chạy daemon.
2. Tạo private key và yêu cầu ký chứng thư cho daemon. Chứng thư máy chủ cần có Subject Alternative Name (SAN) khớp DNS name hoặc IP mà client sử dụng.
3. Tạo private key và chứng thư client riêng cho từng người dùng, máy CI hoặc workload cần kết nối.
4. Cấp CA certificate cho hai phía để xác minh chứng thư của phía còn lại.
5. Cài private key và chứng thư đúng vị trí, giới hạn quyền đọc file. Private key không được đưa vào image, kho mã nguồn hoặc log.
6. Kiểm tra thời hạn, chuỗi tin cậy, mục đích sử dụng chứng thư và khả năng thu hồi trước khi bật endpoint.

Các tên file thường gặp trong ví dụ Docker là `ca.pem`, `cert.pem` và `key.pem`. Tên file chỉ là quy ước của công cụ; điều quan trọng là nội dung, chuỗi tin cậy, SAN, mục đích chứng thư và quyền file phải chính xác.

#### 4.2. Cấu hình daemon lắng nghe TCP có TLS

Ví dụ cấu hình `/etc/docker/daemon.json` trên Linux:

```json
{
  "hosts": [
    "unix:///var/run/docker.sock",
    "tcp://192.0.2.10:2376"
  ],
  "tls": true,
  "tlsverify": true,
  "tlscacert": "/etc/docker/pki/ca.pem",
  "tlscert": "/etc/docker/pki/server-cert.pem",
  "tlskey": "/etc/docker/pki/server-key.pem"
}
```

Địa chỉ `192.0.2.10` là địa chỉ ví dụ thuộc dải dành cho tài liệu; thay bằng địa chỉ giao diện quản trị thực tế của host. Cấu hình giữ Unix socket cục bộ và thêm TCP listener trên địa chỉ cụ thể, tránh bind mọi giao diện khi không cần. `tlsverify` yêu cầu daemon xác minh chứng thư client; client cũng phải xác minh chứng thư máy chủ bằng CA tương ứng.

Trước khi áp dụng, cần kiểm tra cách daemon được khởi chạy. Nếu systemd unit hoặc drop-in đã truyền `-H`/`--host`, cấu hình `hosts` trong `daemon.json` có thể xung đột với tham số dòng lệnh và khiến daemon không khởi động. Chọn một nơi quản lý cấu hình listener thống nhất, kiểm tra cấu hình hiện hành và tài liệu phiên bản engine đang dùng. Đường dẫn chứng thư phải tồn tại và daemon phải đọc được private key.

Sau khi cập nhật cấu hình, khởi động lại daemon trong một cửa sổ triển khai phù hợp và kiểm tra trạng thái dịch vụ, log khởi động, socket cục bộ và listener TCP. Việc khởi động lại daemon có thể ảnh hưởng workload tùy cấu hình live-restore và phiên bản engine; cần có kế hoạch vận hành trước khi thực hiện trên hệ thống đang phục vụ lưu lượng.

#### 4.3. Kết nối từ client bằng TLS

Với Docker CLI, có thể truyền thông tin TLS trực tiếp:

```bash
docker \
  --host=tcp://engine.example.net:2376 \
  --tlsverify \
  --tlscacert="$HOME/.docker/pki/ca.pem" \
  --tlscert="$HOME/.docker/pki/client-cert.pem" \
  --tlskey="$HOME/.docker/pki/client-key.pem" \
  info
```

Hoặc tạo context để tái sử dụng cấu hình:

```bash
docker context create engine-tls \
  --description "Remote engine with mutual TLS" \
  --docker "host=tcp://engine.example.net:2376,ca=$HOME/.docker/pki/ca.pem,cert=$HOME/.docker/pki/client-cert.pem,key=$HOME/.docker/pki/client-key.pem"

docker --context engine-tls version
docker --context engine-tls info
```

Đường dẫn chứng thư ở phía client là đường dẫn trên máy đang chạy Docker CLI. Bảo đảm tên máy `engine.example.net` có trong SAN của server certificate. Nếu kết nối bằng IP, chứng thư phải có IP SAN tương ứng. Không tắt xác minh chứng thư để bỏ qua lỗi hostname hoặc CA; hãy sửa SAN, chuỗi CA hoặc cấu hình endpoint.

Có thể dùng các biến môi trường tương ứng khi cần:

```bash
export DOCKER_HOST=tcp://engine.example.net:2376
export DOCKER_TLS_VERIFY=1
export DOCKER_CERT_PATH="$HOME/.docker/pki"
docker info
```

Thư mục chứng thư theo quy ước này thường chứa `ca.pem`, `cert.pem` và `key.pem`. Không trộn lẫn nhiều cơ chế chọn endpoint trong cùng phiên shell mà không kiểm tra thứ tự ưu tiên. Docker context, `DOCKER_CONTEXT`, `DOCKER_HOST` và các cờ dòng lệnh có thể làm thay đổi đích kết nối; hãy xác nhận context đang hoạt động trước khi chạy lệnh quản trị.

### 5. SSH và TLS: chọn cách kết nối nào?

| Tiêu chí | SSH | TLS với xác thực client |
|---|---|---|
| Kênh truyền | API đi qua phiên SSH | API đi trực tiếp qua TCP/TLS |
| Xác thực | SSH host key và tài khoản/khóa người dùng | Server certificate và client certificate |
| Hạ tầng cần có | SSH server và chính sách tài khoản SSH | CA, cấp phát/thu hồi chứng thư và listener TLS trên daemon |
| Mở cổng API | Không cần mở TCP API riêng nếu chỉ dùng SSH | Cần mở cổng TLS, thường là 2376, trong mạng được kiểm soát |
| Tích hợp tự động hóa | Dùng khóa SSH hoặc cơ chế SSH của tổ chức | Dùng chứng thư client riêng cho workload hoặc máy CI |
| Quản lý danh tính | Theo tài khoản và khóa SSH | Theo chứng thư, CA và vòng đời PKI |
| Rủi ro quyền | Tài khoản có quyền socket daemon có thể điều khiển daemon | Client certificate được chấp nhận có thể điều khiển daemon theo quyền API được cấp |

SSH thường thuận tiện cho quản trị viên và môi trường đã chuẩn hóa SSH. TLS mTLS phù hợp với hệ thống tự động hóa cần truy cập API trực tiếp và có quy trình quản lý chứng thư. Cả hai đều cần giới hạn quyền daemon và phạm vi mạng; mã hóa đường truyền tự nó không cung cấp phân quyền chi tiết theo từng thao tác.

### 6. Bảo vệ API daemon theo nhiều lớp

#### 6.1. Chỉ mở endpoint cần thiết

- Giữ Unix socket cho thao tác cục bộ nếu không cần API TCP.
- Nếu cần truy cập từ xa, ưu tiên SSH hoặc TLS mTLS.
- Không lắng nghe trên `0.0.0.0` nếu chỉ cần một giao diện quản trị; bind vào địa chỉ mạng riêng phù hợp.
- Dùng firewall hoặc security group chỉ cho phép máy quản trị, VPN hoặc subnet CI đã định danh truy cập cổng TLS.
- Không công khai Docker API trực tiếp ra Internet và không dùng cổng TCP không mã hóa.
- Tách mạng quản trị khỏi mạng ứng dụng khi kiến trúc cho phép.

#### 6.2. Giảm quyền của danh tính kết nối

Quyền vào Docker socket rootful thường tương đương quyền root vì người dùng có thể yêu cầu daemon tạo container có quyền truy cập filesystem host. Việc thêm người dùng vào nhóm `docker` không phải là cách phân quyền ít rủi ro. Hãy cấp quyền socket cho số ít tài khoản quản trị, rà soát thành viên nhóm định kỳ và thu hồi quyền khi không còn cần.

Với workload hoặc nhóm cần quyền độc lập, cân nhắc rootless Docker để daemon và container chạy trong phạm vi người dùng không đặc quyền. Rootless giảm một số tác động khi daemon hoặc container bị xâm nhập, nhưng vẫn cần bảo vệ tài khoản người dùng, socket, network và dữ liệu mà tài khoản đó truy cập được.

Nếu cần phân quyền theo API, xem xét authorization plugin hoặc một lớp quản lý có kiểm soát trước daemon. mTLS chỉ xác thực client dựa trên chứng thư; nếu daemon chấp nhận chứng thư client, điều đó không mặc nhiên giới hạn client ở các lệnh chỉ đọc. Chính sách cho phép/từ chối cần được thiết kế và kiểm thử riêng.

#### 6.3. Quản lý khóa và chứng thư

- Lưu SSH private key và TLS client private key trong kho bí mật hoặc hệ thống quản lý khóa được bảo vệ; giới hạn quyền đọc trên filesystem.
- Không chia sẻ một private key cho nhiều người dùng hoặc nhiều hệ thống tự động hóa nếu có thể cấp danh tính riêng.
- Đặt thời hạn chứng thư phù hợp, theo dõi ngày hết hạn và tự động hóa quy trình gia hạn an toàn.
- Có quy trình thu hồi khi máy client bị mất, khóa bị lộ hoặc tài khoản rời tổ chức.
- Bảo vệ CA private key; việc chiếm được CA có thể cho phép tạo chứng thư giả được các daemon tin cậy.
- Không ghi private key, token hoặc dữ liệu xác thực vào log, ticket hay kho mã nguồn.

#### 6.4. Giới hạn bề mặt API và theo dõi truy cập

Chỉ bật API endpoint trên giao diện mạng cần thiết. Cập nhật engine để nhận bản vá bảo mật và theo dõi advisory của phiên bản đang dùng. Nếu có authorization plugin hoặc reverse proxy kiểm soát API, phải bảo đảm chính sách không vô tình cho phép các endpoint tạo container đặc quyền, mount host hoặc truy cập dữ liệu nhạy cảm.

Thu thập log daemon, log SSH, sự kiện xác thực và dấu vết quản trị. Theo dõi những thay đổi bất thường như tạo container đặc quyền, mount đường dẫn host, thêm cổng publish hoặc thay đổi network. Kết hợp log với danh tính người dùng, máy client, thời điểm và môi trường đích để hỗ trợ điều tra.

### 7. Kiểm tra kết nối và xử lý lỗi

Khi không kết nối được, kiểm tra theo từng lớp thay vì thay đổi nhiều thiết lập cùng lúc:

| Triệu chứng | Nguyên nhân có thể có | Cách kiểm tra |
|---|---|---|
| SSH báo `Permission denied` | Sai user, khóa không được chấp nhận hoặc chính sách SSH từ chối | Kiểm tra SSH config, quyền file khóa, authorized key và log xác thực máy chủ |
| SSH kết nối được nhưng Docker báo lỗi socket | Tài khoản SSH không có quyền socket hoặc daemon không hoạt động | Kiểm tra quyền socket, trạng thái daemon và đường dẫn socket rootless nếu có |
| Không tìm thấy lệnh `docker` từ xa | Docker CLI không có trong PATH của phiên SSH | Cài CLI phù hợp hoặc sửa PATH theo môi trường đăng nhập không tương tác |
| TCP timeout | Sai địa chỉ/cổng, firewall chặn hoặc daemon không listen | Kiểm tra listener trên host, route và quy tắc firewall |
| TLS báo unknown CA | Client không tin CA ký server certificate hoặc daemon không tin CA client | Kiểm tra đúng CA ở đúng phía và toàn bộ chuỗi chứng thư |
| TLS báo hostname mismatch | SAN không khớp hostname/IP đang kết nối | Dùng tên phù hợp hoặc cấp lại server certificate có SAN chính xác |
| TLS báo certificate expired | Chứng thư hết hạn hoặc đồng hồ hệ thống sai | Kiểm tra thời hạn, đồng hồ và quy trình gia hạn |
| TLS handshake bị từ chối | Thiếu client certificate, key không khớp hoặc daemon không tin CA client | Kiểm tra `cert`, `key`, CA và log daemon |
| Kết nối thành công nhưng thao tác bị từ chối | Danh tính không có quyền hoặc authorization plugin chặn | Kiểm tra chính sách phân quyền và log plugin |
| Lệnh chạy trên nhầm engine | Context hoặc biến môi trường trỏ sai endpoint | Kiểm tra `docker context ls`, `docker context inspect` và biến môi trường liên quan |

Một trình tự kiểm tra thực tế:

1. Xác nhận hostname, địa chỉ, cổng và context mà client đang dùng.
2. Kiểm tra đường truyền và firewall từ đúng máy client.
3. Nếu dùng SSH, xác minh host key, tài khoản, khóa và quyền socket trên máy chủ.
4. Nếu dùng TLS, kiểm tra thời hạn, SAN, chuỗi CA, cặp certificate/private key và log handshake.
5. Khi kết nối đã được thiết lập, chạy `docker version` và `docker info` để xác nhận daemon đích và khả năng tương thích client/server.
6. Chỉ kiểm tra quyền API sau khi đã xác nhận kết nối tới đúng daemon.

Không khắc phục lỗi TLS bằng cách tắt xác minh chứng thư hoặc khắc phục lỗi SSH bằng cách bỏ qua host key. Những thao tác đó loại bỏ cơ chế bảo vệ danh tính và có thể khiến client gửi quyền quản trị tới máy chủ giả mạo.

### 8. Ví dụ triển khai: máy CI quản lý engine production

Giả sử một máy CI cần build image và triển khai lên một Docker Engine ở mạng quản trị. Nhóm có hai phương án:

**Phương án SSH:** tạo tài khoản riêng trên máy chủ, cấp SSH key cho máy CI, xác minh host key, giới hạn nguồn truy cập và tạo context `engine-prod` dùng địa chỉ `ssh://`. Nếu daemon rootful, tài khoản này có quyền tương đương root; cần xem đó là credential quản trị, lưu trong secret store của CI và giới hạn pipeline nào được sử dụng.

**Phương án TLS:** cấp client certificate riêng cho máy CI, cấu hình daemon lắng nghe trên địa chỉ private ở cổng TLS, cài server certificate có SAN đúng và chỉ cho subnet CI truy cập qua firewall. Máy CI lưu CA, client certificate và private key trong secret store; job chỉ nạp chúng trong thời gian cần thiết và xóa workspace tạm sau khi chạy.

Trong cả hai trường hợp, pipeline nên chọn context rõ ràng trong từng lệnh, xác nhận daemon bằng `docker info`, triển khai image đã được kiểm thử và gắn phiên bản hoặc digest. Quyền quản trị từ xa cần được tách khỏi quyền đọc log hoặc xem trạng thái nếu quy trình có thể dùng một API hay hệ thống quan sát chỉ đọc riêng.

### 9. Checklist trước khi đưa kết nối từ xa vào sử dụng

- [ ] Đã xác định endpoint, host và giao diện mạng mà daemon cần lắng nghe.
- [ ] Đã chọn SSH hoặc TLS mTLS theo cách tổ chức quản lý danh tính và tự động hóa.
- [ ] Đã xác minh SSH host key hoặc SAN và chuỗi tin cậy của TLS server certificate.
- [ ] Đã bảo vệ private key, giới hạn quyền file và có quy trình gia hạn/thu hồi.
- [ ] Đã giới hạn nguồn truy cập bằng firewall, VPN hoặc mạng quản trị riêng.
- [ ] Không có API daemon không mã hóa được mở ra mạng.
- [ ] Đã rà soát quyền socket, thành viên nhóm `docker`, tài khoản SSH và chứng thư client.
- [ ] Đã cân nhắc rootless engine hoặc authorization plugin nếu cần giảm quyền.
- [ ] Đã xác nhận context và endpoint trước các lệnh có tác động tới production.
- [ ] Đã có log, giám sát và quy trình xử lý khi khóa hoặc chứng thư bị lộ.

### 10. Nguyên tắc cần ghi nhớ

SSH và TLS là hai cách bảo vệ đường kết nối tới API daemon. SSH tận dụng xác thực tài khoản và host key; TLS mTLS dùng chứng thư để xác thực hai phía khi client kết nối trực tiếp qua TCP. Lựa chọn nào cũng phải đi kèm kiểm soát quyền daemon, mạng, khóa và giám sát.

Điểm quan trọng nhất là quyền điều khiển daemon có thể tương đương quyền quản trị host. Vì vậy, hãy chỉ cấp quyền cho danh tính cần thiết, bảo vệ endpoint bằng kênh xác thực, giới hạn nơi có thể kết nối, xác nhận đúng context trước khi thao tác và duy trì quy trình thu hồi credential. Khi những nguyên tắc này được áp dụng cùng quy trình build, phân phối và triển khai image, nhóm có thể quản lý engine từ xa mà vẫn kiểm soát được rủi ro đối với host và workload.
