# Kết nối CLI với daemon qua socket hoặc đầu cuối từ xa

Docker CLI là công cụ mà lập trình viên gõ lệnh như `docker ps`, `docker build` hay `docker compose up`; **Docker daemon** (`dockerd`) là tiến trình Docker Engine thực hiện phần lớn yêu cầu quản lý image, container, network và volume. CLI có thể chạy trên cùng máy với daemon hoặc kết nối đến một Docker Engine ở máy khác. Vì vậy, **một lệnh `docker` thành công hay thất bại phụ thuộc trước hết vào endpoint mà CLI đang sử dụng**.

Bài học thuộc chương **Cài đặt và kết nối** của module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Bên cạnh việc nắm kiến trúc Engine, image, container, mạng, volume, Dockerfile, BuildKit và Compose, người học cần biết cách xác định đúng daemon trước khi triển khai, tối ưu bản dựng, đặt giới hạn tài nguyên, kiểm tra bảo mật chuỗi cung ứng hoặc điều tra sự cố vận hành. Phần này tập trung vào đường kết nối từ CLI đến daemon, cách cấu hình và kiểm tra các endpoint qua **Unix socket, Windows named pipe, SSH và TCP bảo vệ bằng TLS**.

## 1. Phân biệt CLI, daemon và endpoint

Khi nhập:

```bash
docker ps
```

Docker CLI phân tích tham số, xác định endpoint hiện hành, gửi yêu cầu qua **Docker Engine API**, nhận kết quả từ daemon rồi hiển thị danh sách container. CLI không tự quét tiến trình trên máy để tìm container; dữ liệu trả về đến từ Docker Engine mà nó kết nối.

```mermaid
flowchart LR
    U["Terminal / shell"] --> CLI["Docker CLI"]
    CLI --> C["Chọn endpoint bằng context, biến môi trường hoặc cờ dòng lệnh"]
    C -->|Unix socket / named pipe| L["Docker Engine trên môi trường cục bộ"]
    C -->|SSH hoặc TCP + TLS| R["Docker Engine trên máy từ xa"]
    L --> A["Image / container / network / volume"]
    R --> B["Image / container / network / volume"]
```

Các thuật ngữ quan trọng:

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Client (Docker CLI)** | Chương trình thực thi lệnh từ terminal, gọi Engine API | `docker version`, `docker ps` |
| **Daemon (`dockerd`)** | Phần server của Docker Engine xử lý yêu cầu và phối hợp runtime | Dịch vụ `docker` trên Linux |
| **Endpoint** | Địa chỉ và giao thức mà CLI dùng để kết nối daemon | `unix:///var/run/docker.sock`, `ssh://deploy@host` |
| **Transport** | Cơ chế truyền yêu cầu qua ranh giới client/server | Unix socket, named pipe, SSH, TCP/TLS |
| **Docker context** | Cấu hình có tên chứa endpoint cùng thông tin kết nối liên quan | `default`, `desktop-linux`, `staging` |
| **Engine API** | Giao diện mà CLI và công cụ khác dùng để điều khiển daemon | API trả về thông tin container |

Một máy có thể cài Docker CLI nhưng không chạy Docker Engine; trường hợp này lệnh `docker --version` vẫn trả phiên bản **client**, còn `docker info` hoặc `docker ps` có thể lỗi vì không kết nối được **server**. Ngược lại, CLI trên laptop có thể gửi lệnh đến daemon ở máy chủ từ xa mà không cần daemon chạy trên laptop.

**Quy tắc cần nhớ:** lệnh Docker tác động đến daemon mà CLI đang kết nối, không mặc định tác động đến host đang mở terminal.

## 2. Các loại kết nối phổ biến

| Cơ chế | Endpoint minh họa | Trường hợp sử dụng | Điểm cần lưu ý |
| --- | --- | --- | --- |
| **Unix domain socket** | `unix:///var/run/docker.sock` | CLI kết nối daemon cùng môi trường Linux | Quyền đối với socket rất nhạy cảm |
| **Windows named pipe** | `npipe:////./pipe/docker_engine` | Docker CLI Windows kết nối Engine được cung cấp qua named pipe | Đường pipe và engine đích phụ thuộc cấu hình Docker Desktop/Windows |
| **SSH** | `ssh://deploy@engine.example.com` | Điều khiển Engine Linux từ xa qua kết nối SSH | Cần xác thực SSH và quyền sử dụng Docker trên máy đích |
| **TCP + TLS xác minh** | `tcp://engine.example.com:2376` | Hệ thống cần kết nối qua mạng với chứng chỉ TLS | Server phải cấu hình TLS đúng; cần xác minh CA và danh tính |
| **TCP không xác thực** | `tcp://engine.example.com:2375` | Chỉ để nhận diện cấu hình rủi ro | Không nên mở daemon theo cách này cho người dùng hoặc mạng không tin cậy |

`2375` và `2376` là các **cổng quy ước**, không phải cam kết mọi hệ thống đều dùng đúng cổng đó. Endpoint thực tế do Docker Engine, môi trường và quản trị viên cấu hình. Hai endpoint cùng chỉ tới một daemon có thể cho kết quả tương tự; hai endpoint chỉ tới daemon khác nhau sẽ hiển thị những tập container khác nhau.

### 2.1. Unix socket trên Linux

Docker Engine chạy theo cách thông thường trên Linux thường lắng nghe tại socket:

```text
/var/run/docker.sock
```

Cú pháp endpoint tương ứng là:

```text
unix:///var/run/docker.sock
```

Ba dấu `/` sau `unix:` thể hiện một URI trỏ đến đường dẫn tuyệt đối. Docker CLI có thể sử dụng endpoint này khi context và các biến môi trường không chỉ định đích khác.

```bash
# Kiểm tra quyền và loại đối tượng của socket trên Linux
ls -l /var/run/docker.sock

# Xác minh endpoint được chỉ định tường minh
docker --host unix:///var/run/docker.sock version
```

Dòng `ls -l` thường hiện ký tự `s` đầu tiên nếu đường dẫn là Unix socket. Việc socket tồn tại không bảo đảm daemon đang đáp ứng; `docker version` có thông tin `Server` mới là kiểm tra giao tiếp rõ ràng hơn.

**Về quyền:** nhiều bản cài đặt cho phép tài khoản `root` và thành viên nhóm `docker` truy cập socket. Có quyền điều khiển Docker daemon đặc quyền trên host thường tương đương khả năng đạt quyền rất cao trên host. Vì thế, không dùng `chmod 666 /var/run/docker.sock` để giải quyết lỗi cho mọi tài khoản; cũng không tùy tiện đưa Docker socket vào container qua bind mount.

Đối với **rootless Docker**, daemon chạy dưới tài khoản không đặc quyền và socket có thể đặt tại đường dẫn dạng:

```text
unix:///run/user/1000/docker.sock
```

Số `1000` chỉ minh họa UID; đường dẫn thực tế thường gắn với biến `XDG_RUNTIME_DIR`, ví dụ `$XDG_RUNTIME_DIR/docker.sock`. Không thể suy luận chính xác socket đang dùng chỉ từ tên người dùng; hãy xem context/endpoint hiện tại.

### 2.2. Named pipe trên Windows

Docker CLI chạy trực tiếp trên Windows có thể sử dụng **named pipe** thay cho Unix socket:

```text
npipe:////./pipe/docker_engine
```

Named pipe là cơ chế liên tiến trình của Windows. Khi dùng Docker Desktop với Linux containers, Engine Linux thường nằm trong môi trường Linux do Docker Desktop quản lý, còn phần mềm cung cấp điểm kết nối thích hợp cho CLI trên Windows. Khi dùng CLI trong WSL, endpoint có thể được trình bày dưới dạng Unix socket nhờ tích hợp WSL của Docker Desktop.

Ví dụ trong PowerShell:

```powershell
docker version
docker context ls
docker context show
```

Không nên dùng lệnh `ls -l /var/run/docker.sock` trong PowerShell Windows để kết luận named pipe có tồn tại hay không. Trước hết phải xác định **CLI đang chạy ở Windows, WSL hay Linux VM**.

### 2.3. Docker Desktop trên macOS và Windows

Docker Desktop cung cấp và quản lý môi trường Engine phù hợp, đặc biệt đối với Linux containers trên macOS/Windows. CLI phía người dùng có thể tương tác với Engine thông qua socket do Desktop cung cấp, named pipe hoặc điểm tích hợp tương ứng.

Một số cài đặt dùng context có tên `desktop-linux`; một số môi trường có thêm context `default`. Tên context **không phải bằng chứng** cho thấy Docker luôn dùng đúng `/var/run/docker.sock` hay một vị trí cố định.

Kiểm tra thực tế:

```bash
docker context show
docker context ls
docker context inspect "$(docker context show)"
docker version
```

Lệnh cuối nên hiển thị phần `Client` và `Server` khi kết nối thành công. Khi xem kết quả trên Docker Desktop, hãy nhận diện daemon thuộc môi trường Desktop đang chạy, tránh nhầm với một Linux Engine khác trên máy hoặc trong WSL.

## 3. Docker context: chọn đúng daemon trước khi chạy lệnh

**Docker context** là cơ chế của Docker CLI để lưu các cấu hình endpoint theo tên. Nhờ đó, bạn có thể chuyển giữa máy phát triển và máy kiểm thử mà không cần nhớ chuỗi địa chỉ dài.

Các lệnh cơ bản:

```bash
# Liệt kê các context và đánh dấu context đang chọn bằng dấu *
docker context ls

# In ra tên context hiện được chọn
docker context show

# Xem thông tin endpoint của context mặc định
docker context inspect default

# Xem toàn bộ context dưới dạng JSON
docker context inspect
```

Trong kết quả `docker context ls`, cột `DOCKER ENDPOINT` giúp kiểm tra Engine mà cấu hình context trỏ đến. Dấu `*` biểu diễn context đang được chọn trong phạm vi CLI, nhưng biến môi trường hoặc cờ dòng lệnh có thể làm thay đổi endpoint được dùng cho một lệnh cụ thể. Không suy luận chỉ từ dấu `*` khi đang chẩn đoán sự cố.

### 3.1. Tạo một context SSH cho máy chủ từ xa

Giả sử máy chủ kiểm thử của tổ chức có SSH tại `engine.example.com`, tài khoản `deploy` được cấp quyền sử dụng Docker trên máy đó và máy đã cài Docker Engine.

```bash
docker context create staging \
  --description "Docker Engine tai may kiem thu" \
  --docker "host=ssh://deploy@engine.example.com"
```

Câu lệnh tạo context tên `staging` trong cấu hình CLI cục bộ; nó **không khởi tạo Docker Engine** trên máy từ xa. Để xem thông tin hoặc thử kết nối mà không đổi context dùng mặc định:

```bash
docker context inspect staging
docker --context staging version
docker --context staging info
docker --context staging ps
```

Dùng `docker --context staging ...` là cách thực hành an toàn khi chỉ cần kiểm tra một Engine cụ thể. Phần lớn thao tác như `docker ps` hay `docker images` với context này sẽ làm việc với **máy chủ kiểm thử**, không phải laptop.

Nếu muốn chuyển context hiện hành trong cấu hình CLI:

```bash
docker context use staging
docker context show
```

Sau khi hoàn thành, chuyển lại context cục bộ khi phù hợp:

```bash
docker context use default
docker context show
```

`default` không nhất thiết đồng nghĩa Engine cục bộ đang hoạt động, đặc biệt khi cấu hình biến môi trường hoặc môi trường Desktop có thay đổi. Hãy kiểm tra endpoint trước khi chạy lệnh có tác động lớn.

### 3.2. Dùng biến môi trường hoặc cờ thay vì context

Docker CLI có thể nhận endpoint trực tiếp bằng `DOCKER_HOST` hoặc cờ `--host`/`-H`. Ví dụ trên Linux:

```bash
# Chỉ đặt DOCKER_HOST cho một lệnh Bash
DOCKER_HOST=unix:///var/run/docker.sock docker version

# Chỉ định endpoint trên dòng lệnh
docker --host unix:///var/run/docker.sock info
```

Trên PowerShell:

```powershell
# Xem giá trị biến của phiên PowerShell hiện hành, nếu có
$env:DOCKER_HOST
$env:DOCKER_CONTEXT
```

`DOCKER_CONTEXT` được dùng để chọn context theo tên và có mức ưu tiên cao hơn `DOCKER_HOST` và context được chọn bằng `docker context use`. Cờ `--context` dùng để chọn context cho **một lệnh cụ thể** và ghi đè lựa chọn qua `DOCKER_CONTEXT`/`DOCKER_HOST`. Vì thế nếu CLI kết nối “nhầm máy”, hãy kiểm tra cả cờ trên lệnh, `DOCKER_CONTEXT`, `DOCKER_HOST` và context đã chọn.

**Không kết hợp `--host` và `--context` trong cùng một lệnh** khi chưa xác định rõ quy tắc của phiên bản CLI; hai cách chỉ định đích thể hiện những ý định khác nhau. Đối với vận hành thường xuyên nhiều môi trường, context có tên thường dễ kiểm tra hơn một `DOCKER_HOST` bị đặt từ script hoặc profile shell.

Ví dụ đặt context theo biến môi trường cho **một lệnh Bash**:

```bash
DOCKER_CONTEXT=staging docker ps
```

Ví dụ đổi context riêng cho **một lệnh** mà không làm thay đổi lựa chọn đã lưu:

```bash
docker --context staging ps
```

### 3.3. Đối chiếu context và hành động thực tế

| Nhu cầu | Cách thực hiện | Lý do |
| --- | --- | --- |
| Kiểm tra Engine đang kết nối | `docker version` và `docker info` | Phân biệt phần `Client` với `Server` |
| Xác định context được chọn | `docker context show` | Biết tên cấu hình hiện tại |
| Kiểm tra endpoint của context | `docker context inspect staging` | Biết Docker đang lưu đích kết nối nào |
| Chỉ kiểm tra máy từ xa trong một lệnh | `docker --context staging ps` | Tránh thay đổi context mặc định |
| Chuyển môi trường cho phiên làm việc | `docker context use staging` | Thuận tiện với nhiều lệnh liên tiếp |
| Kiểm tra biến có thể ghi đè | `DOCKER_HOST`, `DOCKER_CONTEXT` | Tìm nguyên nhân khác biệt giữa terminal hoặc pipeline |

Các lệnh như `docker context inspect` và `docker context ls` chỉ cho biết **cấu hình đã lưu**; chúng không chứng minh rằng daemon có thể truy cập. Phải thử kết nối thực tế như `docker --context staging version` hoặc `docker --context staging info` để phân biệt cấu hình với trạng thái vận hành.

## 4. Kết nối daemon từ xa qua SSH

SSH là phương án thực tế cho quản trị và thao tác từ xa vì tận dụng cơ chế xác thực tài khoản, khóa SSH và mã hóa kết nối.

```mermaid
sequenceDiagram
    participant CLI as Docker CLI cục bộ
    participant SSH as SSH tới máy đích
    participant Dockerd as Docker daemon từ xa
    CLI->>SSH: Kết nối tới deploy@engine.example.com
    SSH->>Dockerd: Chuyển tiếp yêu cầu tới Engine qua socket ở máy đích
    Dockerd-->>SSH: Kết quả Engine API
    SSH-->>CLI: Trả kết quả cho docker ps / version
```

Luồng chính trong nhiều phiên bản CLI hiện đại sử dụng kết nối SSH và lệnh hỗ trợ chuyển tiếp API (`docker system dial-stdio`) ở phía máy đích. Vì thế, chỉ có SSH server mà không có Docker Engine và các thành phần CLI/daemon cần thiết trên máy đích vẫn chưa đủ.

Điều kiện thông dụng:

1. Từ máy có Docker CLI phải SSH được tới host, xác minh host key tin cậy và xác thực bằng khóa hoặc phương thức được cho phép.
2. Phía remote có Docker Engine hoạt động và Docker CLI hỗ trợ cơ chế kết nối.
3. Tài khoản SSH có quyền hợp lệ để truy cập Docker daemon ở máy đích.
4. Network/firewall cho phép kết nối SSH tới máy đó.
5. Việc quản trị Engine từ xa đã được tổ chức cho phép vì quyền điều khiển daemon ảnh hưởng đến tài nguyên trên host.

Lệnh kiểm tra SSH độc lập:

```bash
ssh deploy@engine.example.com
```

Chỉ đăng nhập để xác minh truy cập; sau đó thoát shell. Nếu dùng SSH agent hoặc nhiều khóa, cần cấu hình OpenSSH sao cho Docker CLI có thể sử dụng cùng thông tin xác thực. Không tắt kiểm tra host key để “sửa nhanh” lỗi kết nối; làm vậy bỏ qua một phần bảo vệ quan trọng của SSH.

Sau khi tạo context `staging`:

```bash
docker --context staging version
docker --context staging ps --all
```

**Các hạn chế cần hiểu:** context SSH không phải một công cụ quản lý tài khoản, không tự cấp quyền Docker cho `deploy`, không tự mở firewall và không cài Docker daemon trên máy từ xa. Docker CLI cũng không tự chạy các lệnh qua SSH shell để sửa cấu hình hệ điều hành máy đích.

## 5. Kết nối qua TCP có TLS

Docker Engine cũng có thể cung cấp Engine API qua TCP. Vì API này có thể điều khiển container, mount host và nhiều tài nguyên đặc quyền, việc mở daemon qua TCP không xác thực là rủi ro nghiêm trọng. **Nếu cần dùng TCP từ xa, hãy dùng TLS với xác minh server và kiểm soát quyền client**, đồng thời giới hạn đường mạng có thể tiếp cận endpoint.

Ví dụ sau chỉ minh họa **phía client**. Giả định quản trị viên đã cấu hình daemon ở `engine.example.com:2376` để yêu cầu TLS, cung cấp CA tin cậy và cấp chứng chỉ client cho người dùng có quyền. Không có bước nào trong ví dụ tự bật TLS cho daemon.

```bash
docker \
  --host tcp://engine.example.com:2376 \
  --tlsverify \
  --tlscacert "$HOME/.docker/remote-tls/ca.pem" \
  --tlscert "$HOME/.docker/remote-tls/cert.pem" \
  --tlskey "$HOME/.docker/remote-tls/key.pem" \
  version
```

| Thành phần | Vai trò |
| --- | --- |
| `tcp://engine.example.com:2376` | Địa chỉ TCP của daemon đã cấu hình trước |
| `--tlsverify` | Yêu cầu TLS và xác minh chứng chỉ peer theo cấu hình CLI |
| `--tlscacert` | CA tin cậy để kiểm tra chứng chỉ server |
| `--tlscert` | Chứng chỉ định danh client dùng cho mutual TLS khi server yêu cầu |
| `--tlskey` | Khóa riêng tương ứng với chứng chỉ client; phải bảo vệ như bí mật |

Cơ chế xác minh TLS phải khớp hostname/IP trong chứng chỉ server, thời hạn chứng chỉ, chuỗi CA, mục đích sử dụng chứng chỉ và đồng hồ hệ thống. Lỗi xác thực có thể bắt nguồn từ CA không đúng, SAN thiếu hostname, cert hết hạn, khóa không khớp cert hoặc policy server từ chối client.

`DOCKER_TLS_VERIFY` và `DOCKER_CERT_PATH` là các biến môi trường có thể ảnh hưởng tới kết nối TCP của CLI. Ví dụ khi sử dụng chúng, cần kiểm tra cùng với `DOCKER_HOST` và `DOCKER_CONTEXT` để tránh trộn cấu hình của hai máy khác nhau.

**Không tắt xác minh TLS**, không chia sẻ khóa client qua repository hoặc image, và không coi cổng 2376 là “an toàn” nếu server chưa thực sự yêu cầu, xác thực TLS. Một kết nối TCP được mã hóa vẫn cần cơ chế kiểm soát danh tính, cấp quyền và giới hạn mạng phù hợp.

## 6. Quy trình xác minh từng lớp kết nối

Khi `docker ps` báo lỗi, hãy xác định lỗi nằm ở **lựa chọn đích, đường truyền, xác thực, quyền truy cập hay tình trạng daemon**. Quy trình dưới đây giảm việc sửa nhầm cấu hình.

### Bước 1 — Xác định client và server

```bash
docker --version
docker version
docker info
```

- `docker --version` chỉ trả phiên bản CLI; nó không chứng minh daemon đang chạy.
- `docker version` cố gắng trả phần `Client` và `Server`; lỗi ở `Server` chỉ ra vấn đề kết nối hoặc daemon.
- `docker info` hiển thị thông tin Engine khi kết nối thành công, giúp nhận diện môi trường đang sử dụng.

### Bước 2 — Xem endpoint được chọn

```bash
docker context ls
docker context show
docker context inspect
```

Nếu kết quả cho thấy SSH endpoint trong khi bạn muốn làm việc cục bộ, nguyên nhân có thể là context chọn nhầm hoặc biến `DOCKER_CONTEXT`/`DOCKER_HOST` được đặt từ môi trường shell, IDE hay CI. Trên Linux/macOS, có thể xem:

```bash
printenv DOCKER_HOST
printenv DOCKER_CONTEXT
printenv DOCKER_TLS_VERIFY
printenv DOCKER_CERT_PATH
```

Lệnh `printenv` có thể trả mã thoát khác 0 nếu biến không tồn tại; đó không phải lỗi Docker. Với PowerShell, xem bằng `$env:DOCKER_HOST`, `$env:DOCKER_CONTEXT` và các biến tương tự.

### Bước 3 — Kiểm tra transport

**Nếu là Unix socket trên Linux:**

```bash
ls -l /var/run/docker.sock
id
docker --host unix:///var/run/docker.sock version
```

Nếu socket không tồn tại, cần kiểm tra daemon và cách Docker được cài. Trên Linux sử dụng `systemd`, quản trị viên có thể kiểm tra trạng thái dịch vụ:

```bash
systemctl status docker
```

Với rootless Docker, cần kiểm tra daemon theo tài khoản người dùng, chẳng hạn `systemctl --user status docker`, và endpoint ở thư mục runtime tương ứng. Không nên tự khởi động/dừng dịch vụ trên máy dùng chung khi chưa hiểu chính sách vận hành của máy đó.

**Nếu là SSH endpoint:**

```bash
ssh deploy@engine.example.com
docker --context staging version
```

Thử SSH riêng giúp phân biệt lỗi DNS, route, firewall, host key và tài khoản SSH với lỗi quyền Docker hoặc daemon. Nếu SSH hoạt động nhưng CLI vẫn không kết nối Engine, kiểm tra Docker CLI ở remote, quyền socket và trạng thái `dockerd`.

**Nếu là TCP/TLS:** xác nhận hostname/IP và cổng, đường mạng, chứng chỉ CA, thời hạn chứng chỉ, SAN và khóa client. Một lỗi `connection refused` thường khác với lỗi `x509: certificate ...`: lỗi thứ nhất gợi ý endpoint không có dịch vụ lắng nghe hoặc bị từ chối, còn lỗi thứ hai gợi ý quá trình xác minh TLS thất bại.

### Bước 4 — Kiểm tra quyền, không mở rộng quyền tùy tiện

Ví dụ lỗi:

```text
permission denied while trying to connect to the Docker daemon socket
```

Có thể xảy ra khi tiến trình CLI không được phép mở Unix socket. Hãy kiểm tra chủ sở hữu, nhóm, quyền socket, danh tính người dùng và daemon mà context đang nhắm tới. Thành viên nhóm `docker` thường có quyền ảnh hưởng tương đương root khi daemon chạy đặc quyền; chỉ cấp quyền theo chính sách tổ chức.

Việc sử dụng `sudo docker ...` đôi khi chạy được nhưng có thể làm CLI dùng **cấu hình context và credential khác** của người dùng root. Vì vậy kết quả “chạy bằng sudo thì được” chưa chứng minh đã sửa đúng cấu hình CLI của người dùng hiện tại.

## 7. Các lỗi thường gặp và hướng xử lý

| Triệu chứng | Khả năng nguyên nhân | Bằng chứng nên kiểm tra | Hướng xử lý |
| --- | --- | --- | --- |
| `Cannot connect to the Docker daemon` | Daemon tắt, endpoint sai, socket/pipe không tồn tại | `docker version`, `docker context inspect`, trạng thái dịch vụ | Chọn đúng Engine hoặc khôi phục dịch vụ theo quy trình |
| `permission denied` với Unix socket | Quyền file/socket hoặc tài khoản không phù hợp | `ls -l`, `id`, quyền daemon | Cấp quyền đúng chính sách; cân nhắc rootless |
| `connect: connection refused` | Không có daemon/forwarder lắng nghe trên endpoint đã chọn | Endpoint, cổng, firewall, daemon | Kiểm tra dịch vụ và địa chỉ; không suy đoán server đã chạy |
| `no such host` hoặc lỗi phân giải DNS | Sai tên host hoặc DNS không hoạt động | Tên SSH/TCP endpoint và DNS của client | Sửa tên endpoint hoặc cấu hình DNS |
| `Permission denied (publickey)` qua SSH | SSH key/tài khoản/agent không hợp lệ | SSH độc lập, cấu hình khóa và quyền trên remote | Khắc phục xác thực SSH |
| SSH đăng nhập được nhưng Docker không chạy | Remote CLI thiếu, daemon tắt hoặc user không có quyền socket | `docker --context ... version`, quyền và dịch vụ remote | Sửa cấu hình remote theo quyền quản trị |
| Lỗi `x509`, `unknown authority`, `certificate expired` | CA, SAN, hạn chứng chỉ hoặc thời gian sai | Chuỗi cert, hostname, giờ hệ thống | Cấp và dùng chứng chỉ đúng, giữ xác minh TLS |
| `client version ... is too old` | CLI và daemon không tương thích API | `docker version` phần Client/Server | Cập nhật client hoặc quản lý API theo phiên bản hỗ trợ |
| `docker ps` thấy container “lạ” hoặc không thấy container vừa tạo | CLI đã chuyển sang Engine khác | Context, endpoint, `docker info` | Xác nhận và chọn lại đúng Engine |
| `docker compose` chạy nhưng dịch vụ không mở trên laptop | Compose tạo container ở daemon từ xa; port publish nằm trên host từ xa | Context, mapping port, mạng host | Truy cập đúng host hoặc dùng tunnel/proxy phù hợp |

Các chuỗi lỗi thay đổi theo phiên bản Docker và hệ điều hành. Nên đọc đầy đủ stderr, đối chiếu với context, loại kết nối và daemon đang nhắm tới trước khi chọn cách sửa.

## 8. Điểm khác biệt quan trọng khi sử dụng Engine từ xa

Khi chuyển từ Docker cục bộ sang remote, một số khái niệm dễ gây nhầm lẫn:

### 8.1. `localhost` là của máy nào?

Giả sử trên máy cá nhân có Docker CLI, nhưng context đang trỏ tới Engine ở `engine.example.com`. Nếu bạn thực hiện:

```bash
docker --context staging ps
```

Kết quả là container trên **máy chủ remote**. Nếu triển khai ứng dụng từ context đó với port mapping `-p 8080:80`, cổng được publish trên **host chạy Engine từ xa**, không tự mở cổng 8080 trên laptop. Nếu cổng bị bind vào `127.0.0.1` của host remote, trình duyệt trên laptop còn cần cơ chế truy cập phù hợp, chẳng hạn SSH tunnel được thiết lập có chủ đích.

### 8.2. Bind mount thuộc filesystem của daemon host

Nếu yêu cầu daemon remote tạo container với bind mount `/srv/data:/data`, đường dẫn `/srv/data` thường được diễn giải trên **máy chạy daemon**, không phải thư mục `/srv/data` trên máy đang gõ lệnh. Điều này đặc biệt quan trọng với Compose:

```yaml
services:
  app:
    image: nginx:alpine
    volumes:
      - /srv/shared-site:/usr/share/nginx/html:ro
```

Với remote Engine, `/srv/shared-site` phải có trên host remote và đủ quyền đọc; việc thư mục đó chỉ tồn tại trên laptop không làm mount thành công. Các cơ chế chia sẻ tệp của Docker Desktop là trường hợp tích hợp riêng cần kiểm tra theo môi trường.

### 8.3. Build context và dữ liệu gửi tới daemon

Khi chạy `docker build` bằng Engine từ xa, quá trình build phụ thuộc Docker CLI, BuildKit/builder đang chọn và cách truyền build context. Dữ liệu trong build context cục bộ có thể được gửi tới builder/daemon từ xa. Vì thế cần:

- Sử dụng `.dockerignore` để loại trừ file không cần thiết.
- Không đưa `.env`, private key, token hoặc dữ liệu nhạy cảm vào build context khi không cần.
- Dùng cơ chế secret của BuildKit cho dữ liệu bí mật phát sinh lúc build thay vì đưa vào `ARG`, `ENV` hay layer image.
- Xác định builder và Engine đích trước khi build; `docker context` và `docker buildx` có thể có cấu hình builder liên quan nhưng không hoàn toàn đồng nhất trong mọi workflow.

Nếu công việc liên quan bảo mật chuỗi cung ứng hoặc tái lập build, ghi nhận builder, image digest, nguồn Dockerfile và registry cùng với context được dùng.

### 8.4. Docker Compose cũng có daemon đích

`docker compose` là công cụ tổ chức nhiều service/container, nhưng các thao tác vẫn hướng tới Docker Engine được chọn. Ví dụ:

```bash
docker --context staging compose ps
```

Lệnh sẽ truy vấn stack trên remote Engine tương ứng khi Compose hỗ trợ context đó. Các tài nguyên được tạo như network, volume và container cũng sẽ thuộc môi trường Engine remote. Việc đặt project name giống nhau trên hai daemon không có nghĩa chúng dùng chung dữ liệu.

## 9. Thực hành an toàn: đối chiếu cục bộ và remote

Bài thực hành này **không tạo, sửa hay xóa container**. Mục tiêu là học cách chứng minh một lệnh đang làm việc với daemon nào.

**Điều kiện:** có Docker CLI; để thực hiện phần remote cần một host được cấp phép, kết nối SSH và Docker Engine khả dụng. Thay `deploy@engine.example.com` bằng tài khoản/host thực tế trong môi trường thực hành; địa chỉ trong tài liệu chỉ là ví dụ.

**Phần A — Xem cấu hình hiện tại:**

```bash
docker --version
docker context ls
docker context show
docker context inspect
docker version
docker info
```

Ghi lại context được chọn, endpoint, phần `Server` trong `docker version` và thông tin Engine trong `docker info`. Nếu `docker version` chỉ hiển thị Client, không kết luận Docker Engine đã hoạt động.

**Phần B — Tạo context remote dùng SSH:**

```bash
docker context create lab-ssh \
  --description "Docker lab qua SSH" \
  --docker "host=ssh://deploy@engine.example.com"

docker context inspect lab-ssh
docker --context lab-ssh version
docker --context lab-ssh ps
```

Nếu không có host remote, dừng ở phần A; không cần mở dịch vụ TCP hoặc tự tạo tài khoản có quyền root để hoàn thành bài này. Trong môi trường có host thực, so sánh danh sách container hoặc thông tin Engine giữa context ban đầu và `lab-ssh` để nhận biết hai daemon khác nhau.

**Phần C — Tùy chọn: xóa context lab khi không còn dùng:**

```bash
docker context rm lab-ssh
```

Lệnh này chỉ xóa cấu hình context **trên client**; nó không dừng Docker Engine, không xóa container và không thu hồi tài khoản SSH trên máy remote. Chỉ xóa context tự tạo trong bài thực hành.

**Kết quả cần giải thích:** tại sao `docker context inspect lab-ssh` có thể thành công ngay cả khi `docker --context lab-ssh version` thất bại? Vì thao tác đầu đọc cấu hình local còn thao tác sau cần kết nối thực tế tới daemon.

## 10. Nguyên tắc bảo mật khi cấp quyền kết nối

Docker daemon là giao diện quản trị tài nguyên nhạy cảm. Trước khi mở quyền cho người dùng hoặc automation, hãy kiểm tra:

1. **Đúng endpoint:** xác nhận context bằng tên và endpoint; trong CI/CD nên chọn rõ Engine/builder đích để tránh triển khai nhầm.
2. **Đường truyền an toàn:** ưu tiên SSH có xác minh host key hoặc TCP với TLS có xác minh và chính sách mạng; không công khai daemon không xác thực.
3. **Quyền tối thiểu phù hợp thực tế:** nhóm `docker` trên daemon rootful thường có quyền rất cao; tài khoản truy cập phải được quản trị như tài khoản có đặc quyền.
4. **Khóa và chứng chỉ:** bảo vệ SSH private key, client TLS key và các secret; không đóng gói chúng vào Docker image hoặc commit vào repository.
5. **Audit và vòng đời:** ghi nhận ai dùng endpoint nào, quản lý cấp/thu hồi tài khoản và certificate, theo dõi cập nhật Engine/CLI.
6. **Không chuyển socket vào workload không tin cậy:** bind mount Docker socket cho container hoặc cung cấp API rộng rãi làm tăng khả năng container đó điều khiển daemon host.
7. **Cân nhắc rootless hoặc giải pháp cách ly:** rootless có thể giảm tác động của daemon đặc quyền trong các tình huống phù hợp, song vẫn cần kiểm soát các tài nguyên có thể truy cập.

## 11. Câu hỏi tự kiểm tra

1. Vì sao `docker --version` có thể thành công trong khi `docker ps` báo không kết nối được daemon?
2. Khi Docker CLI chạy trên laptop nhưng dùng context remote, `docker ps` liệt kê container của máy nào?
3. Unix domain socket và Windows named pipe khác gì so với kết nối SSH/TCP về phạm vi truyền dữ liệu?
4. Vì sao quyền truy cập `/var/run/docker.sock` trên Docker Engine rootful phải được coi là đặc quyền cao?
5. `docker context inspect staging` có chứng minh được Engine remote đang hoạt động không? Lệnh nào kiểm tra được điều đó?
6. `DOCKER_HOST` và `DOCKER_CONTEXT` có thể làm thay đổi endpoint thế nào khi chạy `docker ps`?
7. Vì sao không nên mở Docker daemon trên TCP không xác thực, kể cả khi chỉ định cổng 2375?
8. Nếu SSH đăng nhập được nhưng Docker CLI báo lỗi khi kết nối remote, bạn sẽ kiểm tra những tầng nào?
9. Khi dùng remote Engine, đường dẫn host trong bind mount và cổng publish thuộc máy nào?
10. Khi dùng context remote để build image, vì sao `.dockerignore` và BuildKit secrets vẫn quan trọng?

**Ghi nhớ:** Docker CLI là client gửi Engine API đến một **daemon cụ thể** qua socket, named pipe, SSH hoặc TCP/TLS. Context và các tùy chọn kết nối quyết định **đích mà lệnh Docker tác động đến**. Để triển khai và gỡ lỗi an toàn, cần xác định endpoint, xác minh phần Server, kiểm tra quyền/đường truyền và nhớ rằng mạng, volume, container cùng bind mount thuộc môi trường chạy daemon chứ không tự thuộc máy đang mở terminal.
