# Cấu hình proxy, DNS và chứng chỉ cho kết nối tải image

Khi chạy `docker pull nginx:stable-alpine`, Docker cần truy cập registry để tìm manifest và tải các lớp (layers) của image. Trên mạng gia đình, quá trình này thường diễn ra mà không cần cấu hình thêm. Trong mạng doanh nghiệp, kết nối có thể phải đi qua **HTTP/HTTPS proxy**, dùng **DNS nội bộ** hoặc tin cậy **chứng chỉ CA của tổ chức**. Chỉ cần một thành phần chưa đúng, lệnh tải image có thể thất bại dù trình duyệt vẫn mở được Internet.

Bài này tập trung vào khả năng kết nối và tải image trong module Docker: xác định **tiến trình nào gửi yêu cầu**, cấu hình đúng **Docker Engine hoặc Docker Desktop**, kiểm tra DNS và TLS, rồi chẩn đoán lỗi theo tín hiệu thực tế. Những kiến thức này cũng là nền tảng để build bằng Dockerfile/BuildKit, chạy Compose và phát hành image qua registry riêng một cách an toàn.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Vẽ được đường đi của một lần `docker pull` từ CLI qua Docker daemon đến registry và các dịch vụ xác thực.
- Phân biệt proxy của **daemon tải image**, proxy của **Docker CLI**, proxy trong **container** và proxy của **quá trình build**.
- Cấu hình proxy trên Docker Engine Linux và Docker Desktop, sử dụng đúng `NO_PROXY` cho registry nội bộ.
- Kiểm tra DNS ở host/daemon và trong container, biết khi nào cấu hình `"dns"` trong `daemon.json` có hoặc không có tác dụng.
- Thiết lập chứng chỉ CA đáng tin cậy cho private registry và phân biệt chứng chỉ máy chủ, CA, chứng chỉ client.
- Xử lý có hệ thống các lỗi `no such host`, `proxyconnect`, `x509`, `401/403` và timeout.

## 1. Hiểu đúng kết nối khi tải image

Lệnh Docker CLI được gửi tới **Docker daemon** mà context hiện tại chỉ định. Đối với `docker pull` thông thường, daemon là thành phần thực hiện công việc tải image từ registry, trực tiếp hoặc qua proxy. Nếu dùng Docker Desktop, daemon này chạy trong môi trường do Desktop quản lý; nếu dùng Docker Engine từ xa, daemon có thể nằm trên một máy khác với terminal.

```mermaid
flowchart LR
    A["Terminal: docker pull"] --> B["Docker CLI"]
    B -->|"Docker Engine API"| D["Docker daemon"]
    D -->|"DNS và TCP/TLS"| P{"Có proxy?"}
    P -->|"Có"| X["Proxy của tổ chức"]
    P -->|"Không"| R["Registry HTTPS"]
    X --> R
    R --> T["Dịch vụ xác thực / manifest / layers"]
    T --> D
```

Với một registry như Docker Hub, quá trình tải có thể liên quan đến nhiều tên miền và endpoint: đăng ký/yêu cầu token, API registry, dịch vụ lưu trữ hoặc CDN cung cấp các blob. Vì vậy, việc một website truy cập được **chưa** chứng minh toàn bộ đường truyền tải image đã được phép qua firewall/proxy.

Các thành phần cần phân biệt:

| Nơi cấu hình | Ảnh hưởng chính | Có tự sửa lỗi `docker pull` không? |
| --- | --- | --- |
| **Proxy của Docker daemon** | Kết nối từ daemon đến registry và các endpoint cần thiết | **Có**, nếu nguyên nhân là daemon không đi được qua proxy |
| **Docker Desktop – Containers proxy** | Đường tải image của Desktop; có thể thêm chính sách lưu lượng container tùy tính năng | **Có**, với Docker Desktop |
| **Proxy trong terminal của người dùng** | `curl` và các chương trình chạy trực tiếp trong shell | **Không bảo đảm**, vì daemon là tiến trình khác |
| **`~/.docker/config.json` → `proxies`** | Biến proxy được truyền cho container mới và các bước build | **Không**, cấu hình này không phải proxy của daemon |
| **DNS của host/VM nơi daemon chạy** | Phân giải tên proxy hoặc registry mà daemon cần kết nối | **Có**, nếu daemon không phân giải được tên |
| **`"dns"` của Docker Engine** | DNS mặc định cho **container** được tạo | **Thông thường không**, nếu lỗi DNS nằm ở tiến trình daemon lúc pull |
| **Kho chứng chỉ tin cậy của daemon/registry** | Xác thực TLS với registry hoặc proxy HTTPS liên quan | **Có**, nếu lỗi là xác minh chứng chỉ |

Quy tắc chẩn đoán đầu tiên: **xác định lệnh bị lỗi là `docker pull`, `docker build` hay chương trình mạng chạy bên trong container**. Mỗi tình huống có thể yêu cầu cấu hình ở một lớp khác nhau.

### Kiểm tra bối cảnh trước khi sửa cấu hình

```bash
docker context ls
docker context show
docker version
docker info
```

Đọc phần **Server** của `docker version` và thông tin **Server** trong `docker info`. Nếu CLI kết nối đến daemon từ xa, việc sửa proxy/DNS/CA trên laptop sẽ không nhất thiết thay đổi đường tải image của daemon. Trong môi trường CI, mỗi runner hoặc builder có thể có cấu hình kết nối riêng.

## 2. Cấu hình proxy cho Docker Engine trên Linux

Giả sử tổ chức quy định mọi lưu lượng ra Internet phải đi qua `http://proxy.corp.example:3128`, nhưng private registry `registry.corp.example` phải được truy cập trực tiếp. Các địa chỉ `*.corp.example` trong bài chỉ là **ví dụ**, cần thay bằng tên thực do quản trị mạng cung cấp.

### Cách A – Cấu hình trong `daemon.json`

Với Docker Engine hiện hành được cài trực tiếp trên Linux, cách nên dùng là khai báo `proxies` trong cấu hình daemon. Đường dẫn mặc định cho daemon **rootful** là `/etc/docker/daemon.json`:

```json
{
  "proxies": {
    "http-proxy": "http://proxy.corp.example:3128",
    "https-proxy": "http://proxy.corp.example:3128",
    "no-proxy": "localhost,127.0.0.1,registry.corp.example,.svc.corp.example"
  }
}
```

Giải thích:

- `http-proxy` và `https-proxy` chọn proxy cho từng loại yêu cầu. URL của **HTTPS_PROXY** có thể bắt đầu bằng `http://` nếu đó là HTTP proxy hỗ trợ phương thức `CONNECT` để tạo đường hầm tới máy chủ HTTPS.
- `no-proxy` là danh sách tên/địa chỉ được **bỏ qua proxy**. `registry.corp.example` áp dụng cho host đó; `.svc.corp.example` áp dụng cho các subdomain theo quy tắc khớp của Docker.
- Nếu `daemon.json` đã có cấu hình khác, **ghép các khóa vào JSON hiện có**. Không ghi đè toàn bộ tệp chỉ để thêm proxy; một tệp JSON không hợp lệ hoặc xung đột với tham số khởi động có thể khiến daemon không khởi động.

Sau khi rà soát cấu hình và lên kế hoạch cho tác động của việc khởi động lại Docker:

```bash
sudo systemctl restart docker
docker info
docker pull alpine:3.21
```

`systemctl restart docker` có thể ảnh hưởng đến container/dịch vụ trên host, tùy chính sách restart và môi trường vận hành. Thực hiện theo quy trình thay đổi của hệ thống thay vì chạy tùy tiện trên production.

Với Docker Engine chạy **rootless**, đường dẫn cấu hình mặc định là `~/.config/docker/daemon.json` (hoặc `$XDG_CONFIG_HOME/docker/daemon.json` khi biến đó được thiết lập), và daemon thường được quản lý qua `systemctl --user`. Cần kiểm tra chính xác chế độ daemon trước khi sửa.

> **Chú ý Docker Desktop:** cấu hình `proxies` trong `daemon.json` **không** phải cách thiết lập proxy cho Docker Desktop. Desktop quản lý đường proxy của nó qua phần Settings.

### Cách B – Đặt biến môi trường cho dịch vụ systemd

Một số hệ thống hoặc phiên bản Engine sử dụng biến môi trường khởi động của `dockerd`. Ví dụ drop-in `/etc/systemd/system/docker.service.d/http-proxy.conf`:

```ini
[Service]
Environment="HTTP_PROXY=http://proxy.corp.example:3128"
Environment="HTTPS_PROXY=http://proxy.corp.example:3128"
Environment="NO_PROXY=localhost,127.0.0.1,registry.corp.example,.svc.corp.example"
```

Sau khi tạo/chỉnh tệp drop-in và kiểm tra các thay đổi:

```bash
sudo systemctl daemon-reload
sudo systemctl restart docker
sudo systemctl show --property=Environment docker
```

Docker Engine ưu tiên cấu hình proxy trực tiếp trong `daemon.json` hơn biến môi trường. Không nên thiết lập hai nơi với giá trị trái ngược vì sẽ khó xác định nguồn cấu hình đang có hiệu lực.

Đối với rootless daemon dùng systemd user service, vị trí drop-in thường là `~/.config/systemd/user/docker.service.d/` và lệnh tương ứng là `systemctl --user daemon-reload`, `systemctl --user restart docker`.

**Bảo mật proxy có xác thực:** nếu URL proxy chứa username/password, thông tin có thể xuất hiện trong tệp cấu hình, environment, lệnh kiểm tra hoặc log. Hãy dùng cơ chế quản lý thông tin xác thực do tổ chức cung cấp, giới hạn quyền đọc tệp và không dán nguyên đầu ra chứa credential vào ticket hoặc tài liệu chia sẻ.

### Kiểm tra hiệu lực

Khi cấu hình đúng, hãy kiểm tra từ daemon đích bằng một image nhỏ:

```bash
docker pull alpine:3.21
docker image inspect alpine:3.21
```

Một lần kéo thành công cho thấy các bước mạng, TLS, xác thực và tải dữ liệu của image đó có thể hoạt động. Nó **không** khẳng định mọi private registry hoặc mọi hostname phụ trợ đã được cho phép.

## 3. Cấu hình proxy trên Docker Desktop

Docker Desktop trên macOS, Windows và Linux cung cấp phần **Settings → Resources → Proxies** (tên/nhóm màn hình có thể khác theo phiên bản). Tài liệu Docker Desktop hiện hành phân biệt:

- **Docker Desktop proxy:** dành cho lưu lượng của ứng dụng Desktop, CLI và extension; có thể làm phương án dự phòng cho thao tác pull nếu chưa cấu hình Containers proxy.
- **Containers proxy:** dùng cho thao tác `docker image pull` / Compose pull; tùy tính năng quản trị còn có thể điều khiển lưu lượng đi ra từ container.

Các chế độ thường gồm sử dụng **system proxy**, kết nối **direct/no proxy** hoặc cấu hình **manual**; một số cấu hình có thể dùng PAC file do quản trị mạng chỉ định.

Quy trình thực hiện:

1. Mở Docker Desktop Settings và tìm **Proxies**.
2. Kiểm tra chính sách proxy của tổ chức: host/port, phương thức xác thực, PAC và các địa chỉ cần bỏ qua proxy.
3. Cấu hình **Containers proxy** để thao tác kéo image đi đúng đường mạng; kiểm tra thêm Docker Desktop proxy khi cần.
4. Áp dụng thay đổi theo yêu cầu của ứng dụng và thử `docker pull alpine:3.21`.
5. Nếu vừa cập nhật chứng chỉ CA của hệ điều hành hoặc thư mục chứng chỉ registry, khởi động lại Docker Desktop khi cần để môi trường nội bộ nạp lại chứng chỉ.

**Không sửa thủ công cấu hình proxy trong VM nội bộ của Docker Desktop** để cố khắc phục lỗi pull: các thay đổi có thể bị ứng dụng quản lý ghi đè và không phải đường cấu hình được hỗ trợ. Với cấu hình mạng VPN, PAC hoặc proxy xác thực tích hợp, hãy bám chính sách và khả năng được phiên bản Docker Desktop hiện tại hỗ trợ.

## 4. Tách proxy của daemon khỏi proxy khi build và chạy container

Một lỗi điển hình là `docker pull` hoạt động nhưng Dockerfile dừng ở bước `RUN apt-get update` hoặc `RUN npm ci`. Lúc đó daemon đã tải được base image, nhưng **lệnh chạy trong môi trường build** không truy cập được kho package.

Cấu hình proxy cho các container/build mới từ Docker CLI có thể đặt trong `~/.docker/config.json`:

```json
{
  "proxies": {
    "default": {
      "httpProxy": "http://proxy.corp.example:3128",
      "httpsProxy": "http://proxy.corp.example:3128",
      "noProxy": "localhost,127.0.0.1,registry.corp.example,.svc.corp.example"
    }
  }
}
```

Docker CLI dùng các giá trị này để cấp biến môi trường cho **container mới** và proxy build arguments cho **build mới**. Cấu hình này **không** tự cấu hình proxy cho `dockerd`; không cần restart daemon khi chỉ thay đổi cấu hình proxy client, nhưng container đang tồn tại không tự cập nhật.

Có thể truyền tạm thời khi chạy:

```bash
docker run --rm -e HTTP_PROXY=http://proxy.corp.example:3128 \
  -e HTTPS_PROXY=http://proxy.corp.example:3128 alpine:3.21 env
```

Ví dụ trên kiểm tra **biến môi trường đã được truyền vào container**, không kiểm tra kết nối mạng thực. Với Docker Build:

```bash
docker build \
  --build-arg HTTP_PROXY=http://proxy.corp.example:3128 \
  --build-arg HTTPS_PROXY=http://proxy.corp.example:3128 \
  -t demo-proxy:dev .
```

Docker hỗ trợ các proxy build arguments được định nghĩa sẵn. Không nên cố định địa chỉ proxy bằng `ENV HTTP_PROXY=...` trong Dockerfile, vì môi trường production có thể dùng proxy khác và giá trị có thể bị giữ lại trong image. Nếu có credential trong URL proxy, cần xử lý theo chính sách bí mật và tránh đưa giá trị vào layer, log hay lịch sử build.

### Với BuildKit và Buildx

BuildKit xử lý build, có thể chạy với driver mặc định hoặc trong một builder container/remote riêng. Việc **lấy base image** thuộc builder đang dùng; việc **chạy `RUN curl`/`RUN npm`** lại thuộc môi trường lệnh build. Đôi khi proxy hoặc CA của daemon chính đã đúng nhưng builder riêng vẫn bị lỗi.

```bash
docker buildx ls
docker buildx inspect
```

Nếu builder dùng driver `docker-container` hoặc chạy từ xa, hãy xác định nơi builder thực sự kết nối mạng và kho chứng chỉ mà nó sử dụng. Không mặc định rằng sửa cấu hình proxy trong terminal hoặc daemon local đã sửa được mọi builder.

Một cách phân loại nhanh:

| Triệu chứng | Nơi cần kiểm tra trước |
| --- | --- |
| `docker pull` không tải được base image | Daemon/Desktop, proxy, DNS, CA, registry |
| `docker pull` thành công, `docker build` lỗi ở `FROM` | Builder BuildKit/Buildx, network và trust của builder |
| `FROM` thành công, `RUN apk add` hoặc `npm ci` lỗi | Proxy/DNS/CA **bên trong bước build**, kho package |
| Container đã chạy nhưng không truy cập API HTTPS | Proxy/DNS/CA **của container hoặc ứng dụng**, firewall |
| `docker login` bị từ chối | Credential, quyền truy cập registry, token, chính sách xác thực |

## 5. DNS: phân giải tên ở đúng nơi

DNS biến tên như `registry.corp.example` hoặc `proxy.corp.example` thành địa chỉ IP. Tuy nhiên, cần xác định **tiến trình nào thực hiện truy vấn**.

Trong thao tác tải image không dùng proxy, daemon hoặc thành phần tải image phải phân giải hostname đích. Nếu dùng HTTP proxy, daemon trước hết phải tìm được proxy; việc phân giải hostname registry có thể diễn ra ở proxy tùy giao thức và cách triển khai. Trong doanh nghiệp có split DNS, một tên nội bộ có thể chỉ tồn tại khi kết nối VPN hoặc dùng DNS của tổ chức.

### Kiểm tra DNS trên máy chạy daemon

Trên Linux host chạy Engine độc lập:

```bash
getent hosts proxy.corp.example
getent hosts registry.corp.example
cat /etc/resolv.conf
```

Nếu host dùng `systemd-resolved`, có thể xem DNS thực tế theo network interface:

```bash
resolvectl status
```

Các lệnh chỉ minh họa thao tác **đọc trạng thái**. Nếu daemon chạy bên trong Docker Desktop VM hoặc trên máy chủ từ xa, DNS host của laptop **chưa chắc** là DNS mà daemon sử dụng. Hãy kiểm tra DNS, VPN, firewall và proxy của chính môi trường daemon/VM.

### Phân biệt DNS cho container

Docker thường tạo DNS cho container từ cấu hình host. Với container thuộc user-defined network, Docker cung cấp embedded DNS tại `127.0.0.11` và chuyển tiếp truy vấn ra ngoài; với default bridge, cách cung cấp `resolv.conf` có thể khác.

Ví dụ đặt DNS **riêng cho container**:

```bash
docker run --rm --dns 10.20.0.53 alpine:3.21 \
  cat /etc/resolv.conf
```

IP `10.20.0.53` là ví dụ DNS nội bộ. Để thử phân giải bằng công cụ như `nslookup` cần image có sẵn công cụ đó và có thể kéo được image trước. Có thể dùng option `--dns` cho một container hoặc khóa `dns` trong `daemon.json` cho container được tạo về sau:

```json
{
  "dns": ["10.20.0.53", "10.20.0.54"]
}
```

Trong `compose.yaml`, DNS của một service có thể chỉ định:

```yaml
services:
  api:
    image: alpine:3.21
    command: ["sh", "-c", "cat /etc/resolv.conf"]
    dns:
      - 10.20.0.53
```

Các ví dụ này **cấu hình DNS cho container**, rất hữu ích khi ứng dụng hoặc lệnh `RUN` cần phân giải tên nội bộ, nhưng **không phải giải pháp mặc định** cho lỗi `docker pull` của daemon. Nếu `docker pull` báo `lookup ... no such host`, hãy điều tra resolver của daemon, DNS cho proxy và mạng trước.

### Trường hợp mạng VPN và IPv6

Khi máy vừa dùng VPN, DNS nội bộ có thể phân giải được trên host nhưng không được chuyển vào môi trường Docker Desktop như mong đợi. Ngoài ra, DNS có thể trả về bản ghi IPv6 khi kết nối IPv6 không hoạt động, gây timeout. Docker Desktop có tùy chọn networking mode và DNS record filtering trên các nền tảng được hỗ trợ; nên xem phần Network của phiên bản đang dùng và chính sách VPN của tổ chức thay vì thay DNS sang public resolver một cách tùy tiện.

Thay DNS nội bộ bằng `8.8.8.8` hoặc `1.1.1.1` có thể khiến các tên registry/private proxy trong tổ chức không còn phân giải được, đồng thời không phù hợp chính sách mạng nội bộ.

## 6. TLS và chứng chỉ: vì sao Docker báo `x509`?

HTTPS bảo vệ kết nối bằng TLS. Khi liên hệ `https://registry.corp.example`, Docker kiểm tra chứng chỉ máy chủ dựa trên chuỗi chứng chỉ tin cậy, tên miền, hiệu lực và các quy tắc xác thực. Proxy doanh nghiệp có thể thực hiện kiểm tra TLS thông qua CA nội bộ; trong trường hợp đó, thành phần thực hiện kết nối cũng cần tin cậy CA do tổ chức cấp.

Ba đối tượng khác nhau:

| Thành phần | Dùng để làm gì? | Thường ở đâu? |
| --- | --- | --- |
| **Chứng chỉ TLS server của registry** | Cho client xác thực đúng registry đang kết nối | Cấu hình trên registry/load balancer |
| **CA certificate (`ca.crt`)** | Bổ sung tổ chức phát hành chứng chỉ đáng tin cậy | Trust store của OS/daemon hoặc thư mục chứng chỉ registry |
| **Client certificate + private key** | Xác thực **client với registry** khi registry yêu cầu mutual TLS | `client.cert` và `client.key`, được bảo vệ chặt |

Lỗi kiểu:

```text
x509: certificate signed by unknown authority
```

thường có nghĩa thành phần đang kết nối không tìm được CA thích hợp cho chuỗi chứng chỉ nhận được. Nhưng cũng có thể có lỗi khác như tên miền chứng chỉ không khớp, chứng chỉ hết hạn hoặc máy sai giờ. Không nên kết luận tất cả lỗi TLS đều sửa bằng việc chép thêm một tệp CA.

### 6.1. Linux Docker Engine: thêm CA cho private registry

Nếu Docker Engine rootful cần tin cậy CA của `registry.corp.example` qua cổng HTTPS mặc định 443, cấu trúc phổ biến:

```text
/etc/docker/certs.d/
└── registry.corp.example/
    └── ca.crt
```

Nếu registry được truy cập qua cổng không mặc định, ví dụ `registry.corp.example:5000`, thư mục phải khớp **hostname và port** thực tế:

```text
/etc/docker/certs.d/
└── registry.corp.example:5000/
    ├── ca.crt
    ├── client.cert
    └── client.key
```

Trong ví dụ này, `client.cert` và `client.key` **chỉ cần khi** registry yêu cầu mTLS. Với registry chỉ cần CA để xác minh server, không tự tạo hoặc chép key client.

Lưu ý:

- Tệp CA phải ở định dạng thích hợp, thường PEM, do bộ phận quản trị bảo mật cấp và xác minh.
- Docker phân biệt đuôi `.crt` cho CA và `.cert` cho chứng chỉ client; đặt nhầm đuôi có thể làm Docker hiểu sai vai trò tệp.
- Với registry HTTPS cổng 443 dùng hostname không ghi port, dùng thư mục hostname **không có `:443`**, phù hợp tên được nhập trong lệnh `docker login`/`docker pull`.
- Với rootless Docker Engine, kho chứng chỉ registry thường nằm dưới `$XDG_CONFIG_HOME/docker/certs.d` (mặc định `~/.config/docker/certs.d`) thay vì kho của daemon rootful.
- Sau khi cập nhật chứng chỉ theo quy trình của hệ thống, khởi động lại daemon nếu cần để nạp cấu hình mới, rồi thử pull chính registry đó.

Ví dụ xác minh:

```bash
docker login registry.corp.example
docker pull registry.corp.example/team/api:1.0.0
```

Lệnh chỉ thành công nếu registry tồn tại, người dùng có quyền và image/tag thực sự có trên registry. Không tạo CA giả hay đặt `insecure-registries` như giải pháp đầu tiên.

### 6.2. Docker Desktop: dùng trust store của host và cơ chế Desktop

Đối với Docker Desktop chạy Linux container trên Windows/macOS, cách cấu hình khác với Docker Engine Linux cài trực tiếp:

- Nhập **CA gốc đã được tổ chức xác nhận** vào kho chứng chỉ đáng tin cậy của hệ điều hành theo quy trình quản trị. Docker Desktop có cơ chế sử dụng/chuyển chứng chỉ từ host.
- Với chứng chỉ riêng cho một registry, tài liệu Docker mô tả thư mục `~/.docker/certs.d/<registry-host>[:port]/` **trên host**; Docker Desktop đồng bộ vào môi trường Linux mà nó quản lý.
- Sau khi cập nhật kho tin cậy hoặc tệp `certs.d`, có thể cần restart Docker Desktop để nạp lại.
- Không trực tiếp sửa `/etc/docker/certs.d` trong VM do Docker Desktop quản lý.

Đường dẫn và cách quản lý trust store có khác biệt giữa Windows, macOS, Linux Desktop và chế độ Windows container. Khi gặp hệ thống do doanh nghiệp quản lý, hãy theo hướng dẫn cài CA của hệ điều hành và tài liệu Docker Desktop cho nền tảng đó.

### 6.3. Lúc build và chạy ứng dụng HTTPS, trust store khác nhau

Giả sử `docker pull` đã chạy thành công nhưng Dockerfile lỗi:

```dockerfile
FROM alpine:3.21
RUN wget https://packages.corp.example/index.json
```

Ứng dụng `wget` chạy bên trong môi trường build cần CA tương ứng ở **môi trường build**. CA daemon dùng để xác thực registry không mặc định được đưa vào image. Tương tự, container Node.js, Java, Python hoặc Java runtime có thể dùng kho CA khác hệ điều hành.

Cần cấu hình trust store **riêng cho ứng dụng/build** theo runtime và base image, quản lý CA theo quy trình an toàn, đồng thời tránh vô tình đưa các khóa bí mật hoặc thông tin không được phép phân phối vào image. Nếu dùng builder Buildx riêng (`docker-container`, remote builder), còn phải xác định kho CA của chính builder khi tải base image.

### 6.4. Không tắt xác thực TLS để “chữa” lỗi

Khai báo `insecure-registries` hoặc bỏ kiểm tra chứng chỉ khiến hệ thống mất khả năng xác minh registry theo cách thông thường. Cách làm này có thể tạo rủi ro giả mạo nguồn image, đặc biệt trong quy trình phát hành và chuỗi cung ứng.

Ưu tiên sửa đúng nguyên nhân: DNS/hostname, CA đáng tin cậy, chain TLS, thời gian hệ thống, proxy MITM được phê duyệt và quyền truy cập. Với registry chưa có HTTPS trong phòng lab cô lập, phải đánh giá riêng rủi ro và chính sách, không áp dụng cấu hình không an toàn cho môi trường doanh nghiệp.

## 7. Quy trình chẩn đoán khi `docker pull` thất bại

Chẩn đoán theo thứ tự từ vị trí daemon đến các lớp mạng:

```mermaid
flowchart TD
    A["docker pull lỗi"] --> B{"Kết nối được Docker daemon?"}
    B -->|"Không"| C["Kiểm tra context, socket, Desktop/Engine service"]
    B -->|"Có"| D{"Lỗi DNS / no such host?"}
    D -->|"Có"| E["Kiểm tra DNS của daemon/VM, tên proxy và VPN"]
    D -->|"Không"| F{"Lỗi proxyconnect / HTTP 407?"}
    F -->|"Có"| G["Kiểm tra địa chỉ proxy, xác thực, NO_PROXY"]
    F -->|"Không"| H{"Lỗi x509 / TLS?"}
    H -->|"Có"| I["Kiểm tra CA, hostname, chain, đồng hồ, proxy TLS"]
    H -->|"Không"| J{"HTTP 401 / 403 / 429?"}
    J -->|"Có"| K["Kiểm tra login, quyền, token, rate limit"]
    J -->|"Không"| L["Kiểm tra timeout, firewall, CDN, DNS, mạng"]
    E --> M["Thử lại và ghi nhận kết quả"]
    G --> M
    I --> M
    K --> M
    L --> M
```

### 7.1. Lệnh thu thập dữ kiện an toàn

Trước tiên kiểm tra context và daemon:

```bash
docker context show
docker version
docker info
```

Trên Linux host chạy daemon trực tiếp:

```bash
getent hosts registry-1.docker.io
getent hosts proxy.corp.example
curl -I https://registry-1.docker.io/v2/
```

Đối với API registry, phản hồi **`401 Unauthorized` có header thách thức xác thực** sau khi TLS thành công có thể là hành vi **bình thường**; nó xác nhận kết nối đến endpoint đang hoạt động, không có nghĩa đã có quyền pull image. Kết quả của `curl` trong host có thể khác daemon vì chính sách proxy/CA/endpoint không giống nhau.

Tiếp theo, chọn một image đơn giản và thử:

```bash
docker pull alpine:3.21
```

Khi làm việc với private registry, thay bằng hostname và image mà tài khoản của bạn **được phép** truy cập. Không dùng `curl -k` hay `--insecure` để tuyên bố kết nối production đã an toàn: các tùy chọn đó bỏ qua kiểm tra TLS và có thể che giấu nguyên nhân thực.

### 7.2. Bảng lỗi và nguyên nhân cần xác minh

| Thông báo/hiện tượng | Nhóm nguyên nhân thường gặp | Kiểm tra tiếp theo |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Context sai, daemon/VM chưa chạy, không có quyền socket | `docker version`, `docker context ls`, trạng thái Docker Desktop/`systemctl status docker` |
| `lookup registry...: no such host` | DNS của daemon không giải được registry/proxy, mất VPN hoặc DNS split-horizon | Hostname, resolver trên daemon/VM, VPN, `NO_PROXY` |
| `proxyconnect tcp: ...` | Proxy không truy cập được hoặc không giải được tên proxy | Địa chỉ proxy/port, DNS proxy, route/firewall |
| HTTP `407 Proxy Authentication Required` | Proxy yêu cầu xác thực, token/credential không hợp lệ | Cơ chế xác thực proxy và cài đặt được tổ chức hỗ trợ |
| `x509: certificate signed by unknown authority` | CA registry hoặc CA proxy TLS inspection chưa được tin cậy | Chuỗi chứng chỉ, CA đúng nơi, trust store của daemon/builder |
| Chứng chỉ sai hostname hoặc hết hạn | Registry sử dụng chứng chỉ sai tên, sai SNI, hết hạn hoặc host sai giờ | Hostname trong URL, SAN của chứng chỉ, thời gian hệ thống |
| HTTP `401 Unauthorized` khi `docker pull` private image | Chưa đăng nhập, token hết hạn hoặc thiếu quyền | `docker login`, namespace, quyền đọc repository |
| HTTP `403 Forbidden` | Chính sách registry/proxy/firewall từ chối truy cập | Quyền, policy, allowlist, log server |
| HTTP `429 Too Many Requests` | Hạn mức của registry hoặc chính sách giới hạn | Hạn mức/đăng nhập, retry có kiểm soát, cache/mirror hợp lệ |
| `i/o timeout` / `TLS handshake timeout` | Đường mạng, firewall, proxy, DNS hoặc endpoint phụ trợ chậm/chặn | Kết nối đến registry, auth service, layer CDN, mạng/VPN |
| `manifest unknown` / `no matching manifest for linux/...` | Sai tag hoặc thiếu biến thể kiến trúc | Tên image, tag, kiến trúc nền tảng |

Không có một cấu hình chung xử lý được mọi lỗi: tên miền đã phân giải được vẫn có thể bị firewall chặn; CA được tin cậy vẫn có thể bị `403`; thành công với Docker Hub không bảo đảm private registry nội bộ hoạt động.

## 8. Tình huống thực tế: công ty có proxy và private registry

Giả sử một nhóm DevOps có mô hình mạng:

- Laptop truy cập Internet qua proxy `proxy.corp.example:3128`.
- Private registry `registry.corp.example` được phân giải bằng DNS công ty và truy cập trực tiếp qua VPN.
- Chứng chỉ HTTPS của private registry do CA tổ chức phát hành.
- Máy CI chạy Docker Engine Linux, còn lập trình viên chạy Docker Desktop.

**Trên CI Linux**, người vận hành cần kiểm tra Docker daemon đang thực sự dùng proxy đúng, khai báo `NO_PROXY` cho private registry, thiết lập DNS công ty cho host và đưa CA đáng tin cậy vào vị trí tin cậy của daemon/registry. Nếu BuildKit chạy riêng, kiểm tra builder nữa.

**Trên laptop Docker Desktop**, đội phát triển thiết lập Docker Desktop **Containers proxy**, cấu hình ngoại lệ cho registry nội bộ, bảo đảm kết nối VPN/DNS và bổ sung CA được phê duyệt vào kho tin cậy trên host. Không sao chép nguyên cấu hình `/etc/docker/daemon.json` của CI vào môi trường VM của Desktop.

**Trong ứng dụng/container**, nếu service cần gọi HTTPS đến hệ thống nội bộ thì runtime của ứng dụng còn cần proxy, DNS và CA riêng. Điều đó độc lập với khả năng tải image của daemon.

Khi cả hai môi trường kéo được `registry.corp.example/team/api:1.0.0`, nên ghi nhận digest và kiểm tra nền tảng image để bảo đảm hai nơi đang sử dụng đúng hiện vật phát hành, không chỉ trùng tag.

## 9. Thực hành có kiểm soát

Bài thực hành nên thực hiện trên môi trường phát triển hoặc CI thử nghiệm. Không cần giả lập proxy nếu môi trường hiện tại không dùng proxy.

**Bước 1 – Vẽ đúng đường đi.** Xác định Docker đang kết nối đến daemon nào bằng `docker context show` và `docker info`. Ghi nhận nó là Docker Engine trực tiếp, Docker Desktop hay daemon từ xa.

**Bước 2 – Xác định có dùng proxy hay không.** Với Engine Linux, xem cấu hình `daemon.json` và service theo quyền được cấp. Với Docker Desktop, xem Settings → Proxies, đặc biệt đường proxy cho image pulls. Không in credential thật ra báo cáo.

**Bước 3 – Thử phân giải và kết nối.** Kiểm tra DNS registry/proxy ở máy chạy daemon hoặc theo công cụ quản trị cho VM/backend. Chạy `docker pull alpine:3.21`. Ghi lại thông báo đầy đủ nếu có lỗi.

**Bước 4 – Thử private registry (nếu được cung cấp).** Xác minh hostname/port, CA, quyền truy cập và `docker login`. Thử pull một image mà bạn có quyền đọc. Nếu lỗi TLS, xác định thành phần nào đang kiểm tra certificate trước khi thay trust store.

**Bước 5 – Phân biệt lỗi pull và lỗi build.** Với một Dockerfile có `FROM alpine:3.21` và một lệnh `RUN` truy cập kho package được tổ chức cho phép, xác định lỗi xảy ra ở `FROM` hay `RUN`, rồi sửa cấu hình tại đúng lớp.

**Câu hỏi tự kiểm tra:**

1. Vì sao đặt `HTTPS_PROXY` trong terminal có thể không sửa được `docker pull`?
2. `"dns": ["10.20.0.53"]` trong `daemon.json` chủ yếu ảnh hưởng daemon khi tải registry hay container mới?
3. Lỗi `x509: certificate signed by unknown authority` khác lỗi `401 Unauthorized` ở điểm nào?
4. Vì sao phải cấu hình `NO_PROXY` cho một private registry đi trực tiếp qua VPN?
5. Tại sao `docker pull` thành công nhưng `RUN npm ci` trong Dockerfile vẫn có thể không truy cập được Internet?
6. Vì sao không nên bật `insecure-registries` để xử lý nhanh một lỗi CA của production?

**Đáp án định hướng:** (1) Shell và daemon là hai tiến trình có cấu hình riêng; (2) chủ yếu cho DNS của container; (3) x509 là kiểm tra danh tính TLS, còn 401 là xác thực/ủy quyền ở lớp HTTP; (4) để yêu cầu nội bộ không đi sai qua proxy; (5) build step dùng môi trường mạng/proxy/CA khác; (6) bỏ bảo vệ xác thực registry, tạo rủi ro nhận image từ nguồn bị giả mạo.

## Tài liệu chính thức để đối chiếu cấu hình

Các tùy chọn và màn hình Docker có thể thay đổi theo phiên bản, nên kiểm tra hướng dẫn chính thức trước khi áp dụng trong hạ tầng vận hành:

- [Docker Docs – Daemon proxy configuration](https://docs.docker.com/engine/daemon/proxy/)
- [Docker Docs – Configure Docker CLI proxy for containers and builds](https://docs.docker.com/engine/cli/proxy/)
- [Docker Docs – Docker Desktop Settings](https://docs.docker.com/desktop/settings-and-maintenance/settings/)
- [Docker Docs – Networking and DNS](https://docs.docker.com/engine/network/)
- [Docker Docs – Verify repository client with certificates](https://docs.docker.com/engine/security/certificates/)
- [Docker Docs – Use CA certificates with Docker](https://docs.docker.com/engine/network/ca-certs/)

Kết nối tải image hoạt động ổn định khi **daemon/builder xác định đúng registry, phân giải được endpoint cần thiết, đi đúng đường proxy và xác thực được TLS trước khi kiểm tra quyền truy cập image**. Từng bước cần được chẩn đoán ở đúng tiến trình và đúng môi trường; cấu hình cho container hay terminal không tự thay thế cấu hình của daemon.
