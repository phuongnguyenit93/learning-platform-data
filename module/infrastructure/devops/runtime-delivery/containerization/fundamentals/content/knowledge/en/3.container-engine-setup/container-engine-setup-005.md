# Kiểm tra phiên bản client, server và trạng thái engine

Trước khi build image, tạo container hoặc xử lý sự cố, người vận hành cần biết Docker CLI đang chạy phiên bản nào, nó đang kết nối đến Docker Engine nào và daemon có phản hồi hay không. Ba thông tin này liên quan với nhau nhưng trả lời các câu hỏi khác nhau: phiên bản client mô tả công cụ dòng lệnh, phiên bản server mô tả Engine ở đầu bên kia kết nối, còn trạng thái Engine cho biết dịch vụ quản lý container có sẵn sàng tiếp nhận yêu cầu hay không.

Trong module **DEVOPS_CONTAINERIZATION_FUNDAMENTALS**, người học tìm hiểu cách image, layers, runtime, namespaces và cgroups phối hợp để đóng gói và cô lập ứng dụng, đồng thời thực hành xây dựng, phân phối, chạy và vận hành container. Kiểm tra phiên bản và trạng thái Engine là bước chuẩn bị quan trọng: nó giúp xác định môi trường thực thi, phát hiện sai lệch giữa client và server, cũng như khoanh vùng lỗi trước khi triển khai.

## 1. Phân biệt Docker client, Docker server và Docker Engine

Docker CLI (`docker`) là chương trình chạy trong terminal. Nó đọc lệnh, lựa chọn Docker context và gửi yêu cầu qua Docker Engine API. Docker daemon (`dockerd`) chạy ở phía server, nhận các yêu cầu đó rồi điều phối image, container, network, volume và các thành phần runtime.

Trong cách gọi thông dụng, **Docker Engine** là nền tảng phía server gồm daemon và các thành phần cần thiết để quản lý container. Tài liệu và đầu ra lệnh thường gọi phiên bản daemon là phiên bản server. Client và server có thể chạy trên cùng máy hoặc ở hai máy khác nhau.

```mermaid
flowchart LR
    A[Terminal] --> B[Docker CLI<br/>Client]
    B --> C[Docker Engine API]
    C --> D[dockerd<br/>Server / Engine]
    D --> E[containerd và OCI runtime]
    E --> F[Container]
```

Ví dụ, khi chạy Docker CLI trên laptop và chọn context trỏ đến một máy chủ Linux, phiên bản client là phiên bản CLI trên laptop; phiên bản server là phiên bản Docker Engine trên máy chủ từ xa. Cập nhật CLI trên laptop không tự động cập nhật daemon ở máy chủ.

Docker Desktop cũng cần được hiểu theo mô hình này. CLI có thể được cài trên máy host, trong khi Docker Engine chạy trong backend Linux do Docker Desktop quản lý. Vì vậy, thông tin server phản ánh Engine mà context đang kết nối, không nhất thiết là một daemon native chạy trực tiếp trên hệ điều hành host.

## 2. Kiểm tra phiên bản Docker CLI

Lệnh ngắn nhất để xem phiên bản chương trình Docker được cài đặt là:

```bash
docker --version
```

Ví dụ đầu ra minh họa:

```text
Docker version 27.x.y, build abcdef0
```

Lệnh này chỉ xác nhận phiên bản CLI. Nó không cần kết nối đến daemon, do đó vẫn có thể chạy khi Docker Engine đang dừng, chưa cài đặt, hoặc máy không có kết nối đến server.

Để xem thông tin client chi tiết hơn, dùng:

```bash
docker version
```

Lệnh này hiển thị phần `Client`, thường gồm:

- **Version:** phiên bản Docker CLI.
- **API version:** phiên bản Docker Engine API mà client hỗ trợ hoặc đang sử dụng trong lần kết nối.
- **Go version:** phiên bản Go được dùng để build chương trình.
- **Git commit:** mã commit dùng để định danh bản build.
- **Built:** thời điểm build, nếu bản phân phối cung cấp trường này.
- **OS/Arch:** hệ điều hành và kiến trúc của chương trình client.

Một số bản Docker CLI có thêm thông tin plugin ở phần `Client`. Plugin CLI như `buildx` hoặc `compose` có phiên bản riêng; không nên nhầm phiên bản plugin với phiên bản Engine server.

## 3. Kiểm tra phiên bản Docker Engine server

Lệnh `docker version` cũng gửi yêu cầu đến daemon và hiển thị phần `Server` khi kết nối thành công. Phần này thường chứa các thông tin tương tự client, chẳng hạn phiên bản Engine, API version, Go version, Git commit và OS/Arch của server.

Ví dụ đầu ra rút gọn, chỉ nhằm minh họa cấu trúc:

```text
Client:
 Version:           27.x.y
 API version:       1.xx
 OS/Arch:           windows/amd64

Server: Docker Engine - Community
 Engine:
  Version:          27.a.b
  API version:      1.yy (minimum version 1.zz)
  OS/Arch:          linux/amd64
```

Trong ví dụ này, CLI chạy trên Windows nhưng Engine server chạy Linux. Điều đó thường gặp khi sử dụng Docker Desktop hoặc kết nối đến một host Linux từ máy Windows. Các số phiên bản và tên trường cụ thể thay đổi theo bản phát hành.

Có thể tách riêng phiên bản client và server bằng định dạng đầu ra:

```bash
docker version --format '{{.Client.Version}}'
docker version --format '{{.Server.Version}}'
```

Lệnh lấy phiên bản server cần daemon phản hồi. Nếu daemon không truy cập được, trường server có thể không có và lệnh có thể trả lỗi. Trong trường hợp đó, kết quả `docker --version` vẫn cho biết phiên bản CLI, nhưng chưa xác nhận được phiên bản Engine.

### 3.1. Đọc các trường phiên bản đúng cách

| Trường | Ý nghĩa | Dùng để làm gì |
|---|---|---|
| Client Version | Phiên bản Docker CLI | Biết công cụ đang chạy trên máy quản trị |
| Server / Engine Version | Phiên bản daemon Docker ở endpoint đang kết nối | Biết Engine thực sự quản lý container |
| Client API Version | API version phía client hỗ trợ | Đánh giá khả năng giao tiếp của CLI |
| Server API Version | API version phía daemon hỗ trợ | Đánh giá khả năng giao tiếp của Engine |
| Minimum API Version | API version thấp nhất server còn chấp nhận, nếu được hiển thị | Phát hiện client quá cũ |
| OS/Arch | Hệ điều hành và kiến trúc của từng phía | Phân biệt môi trường client và server |

Phiên bản phần mềm và phiên bản API là hai khái niệm khác nhau. Hai bản Docker Engine có thể có phiên bản phần mềm khác nhau nhưng vẫn giao tiếp qua một API version tương thích. Ngược lại, việc chỉ nhìn thấy hai chuỗi phiên bản phần mềm gần nhau không đủ để kết luận mọi tính năng API đều tương thích.

## 4. Hiểu khả năng tương thích giữa client và server

Docker CLI giao tiếp với daemon qua Docker Engine API. API có version để client và server có thể tiến hóa theo từng bản phát hành mà vẫn duy trì khả năng tương thích trong phạm vi được hỗ trợ.

Khi kết nối, Docker CLI hiện đại thường thương lượng API version với daemon để chọn phiên bản chung phù hợp. Nếu client mới hơn server, cơ chế thương lượng thường giúp client dùng API version mà server hỗ trợ. Tuy nhiên, các lệnh hoặc tính năng chỉ có ở server mới hơn vẫn không thể dùng trên server cũ.

Một số tình huống thường gặp:

- **Client và server tương thích:** các lệnh và tính năng API được cả hai phía hỗ trợ có thể hoạt động bình thường.
- **Client mới hơn server:** phần lớn thao tác cơ bản có thể hoạt động nhờ API negotiation, nhưng tính năng mới có thể không khả dụng.
- **Client quá cũ:** client có thể yêu cầu API version thấp hơn mức tối thiểu mà server còn chấp nhận.
- **API negotiation bị ghi đè:** cấu hình ép client dùng một API version cố định có thể gây lỗi dù hai thành phần có thể thương lượng được.

Thông báo lỗi có thể cho biết client quá mới hoặc API version không được hỗ trợ, ví dụ dạng:

```text
client version ... is too new. Maximum supported API version is ...
```

Hoặc daemon có thể từ chối API version quá cũ. Khi gặp lỗi, hãy đọc đầy đủ thông báo, kiểm tra phần Client và Server của `docker version`, rồi đối chiếu API version thay vì chỉ so sánh số phiên bản sản phẩm.

### 4.1. Kiểm tra cấu hình ép API version

Biến môi trường `DOCKER_API_VERSION` có thể được dùng để ép Docker CLI gọi một API version cụ thể. Khi biến này được đặt, cơ chế tự thương lượng API version bị vô hiệu hóa. Đây thường là cấu hình phục vụ kiểm thử hoặc tương thích với một môi trường đặc biệt, không nên đặt cố định nếu không có lý do rõ ràng.

Kiểm tra biến môi trường trên Linux hoặc macOS:

```bash
printenv DOCKER_API_VERSION
```

Trên PowerShell:

```powershell
$env:DOCKER_API_VERSION
```

Nếu biến được đặt ngoài ý muốn, hãy bỏ cấu hình đó trong phiên terminal hiện tại rồi thử lại. Trên Linux hoặc macOS:

```bash
unset DOCKER_API_VERSION
```

Trên PowerShell:

```powershell
Remove-Item Env:DOCKER_API_VERSION -ErrorAction SilentlyContinue
```

Sau đó chạy lại `docker version`. Nếu biến được khai báo trong profile shell, cấu hình IDE hoặc pipeline CI/CD, cần sửa tại nơi đã khai báo để tránh lỗi lặp lại ở các phiên sau.

## 5. Xác định Docker context và Engine đích

Trước khi kết luận server có vấn đề, hãy xác nhận CLI đang kết nối đến đúng Engine. Docker context lưu thông tin endpoint và cấu hình kết nối cho một môi trường Docker.

Liệt kê các context:

```bash
docker context ls
```

Context đang được chọn thường có dấu `*`. Xem tên context hiện tại:

```bash
docker context show
```

Xem endpoint và thông tin của context:

```bash
docker context inspect
```

Nếu cần kiểm tra một context cụ thể mà không đổi context mặc định:

```bash
docker --context default version
docker --context default info
```

Thay `default` bằng tên context cần kiểm tra. Cách này hữu ích khi một máy có nhiều Engine, chẳng hạn Engine local, Docker Desktop và một máy chủ triển khai từ xa.

Endpoint kết nối còn có thể chịu ảnh hưởng bởi cấu hình client hoặc biến môi trường như `DOCKER_HOST` và `DOCKER_CONTEXT`. Nếu kết quả không giống môi trường mong đợi, hãy kiểm tra các thiết lập này, cấu hình TLS và context đang hoạt động. Đặc biệt, không giả định rằng lệnh `docker` luôn điều khiển daemon trên cùng máy với terminal.

## 6. Kiểm tra trạng thái Docker Engine

Không có một lệnh duy nhất hiển thị mọi khía cạnh của trạng thái Engine. Nên kết hợp kiểm tra ở lớp dịch vụ hệ điều hành với một yêu cầu thực tế qua Docker Engine API.

### 6.1. Dùng `docker info` để kiểm tra daemon có phản hồi

Chạy:

```bash
docker info
```

Nếu lệnh trả về phần thông tin server, CLI đã kết nối được đến daemon và daemon đã xử lý yêu cầu thông tin. Một số trường hữu ích:

| Trường trong `docker info` | Ý nghĩa |
|---|---|
| Server Version | Phiên bản daemon đang trả lời |
| Containers | Tổng số container được Engine quản lý |
| Running / Paused / Stopped | Số container theo trạng thái |
| Images | Số image trong kho của Engine |
| Storage Driver | Cơ chế quản lý lớp filesystem và dữ liệu image/container |
| Cgroup Driver / Cgroup Version | Cách Engine tích hợp với cgroups trên Linux |
| Kernel Version | Phiên bản kernel của môi trường server |
| Operating System, Architecture | Nền tảng của Engine server |
| CPUs, Total Memory | Thông tin tài nguyên mà môi trường server báo cáo |
| Docker Root Dir | Thư mục dữ liệu Docker trên server |
| Runtimes | Các runtime được Engine nhận diện |
| Security Options | Một số cơ chế bảo mật đang được cấu hình |

Các trường xuất hiện phụ thuộc phiên bản Docker, hệ điều hành và cấu hình. `docker info` cung cấp ảnh chụp thông tin tại thời điểm truy vấn; nó không thay thế giám sát liên tục về CPU, memory, I/O hoặc độ sẵn sàng của ứng dụng.

### 6.2. Dùng `docker ps` để kiểm tra thao tác quản lý container

Chạy:

```bash
docker ps
```

Lệnh này yêu cầu Engine liệt kê container đang chạy. Nếu daemon phản hồi và trả kết quả, thao tác API cơ bản đã hoạt động. Tuy nhiên, bảng rỗng không có nghĩa Engine bị dừng; có thể Engine chưa có container nào đang chạy.

Để xem cả container đã dừng:

```bash
docker ps -a
```

Muốn chỉ hiển thị tên, image và trạng thái:

```bash
docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

`docker ps` kiểm tra khả năng truy vấn danh sách container. Nó không chứng minh mọi container đều khỏe mạnh hoặc ứng dụng bên trong đang phục vụ đúng yêu cầu.

### 6.3. Kiểm tra dịch vụ daemon trên Linux

Với Docker Engine được cài như dịch vụ systemd thông thường:

```bash
sudo systemctl status docker --no-pager
sudo systemctl is-active docker
```

`systemctl status` cung cấp trạng thái dịch vụ, PID, thời điểm khởi động và một phần log gần đây. `systemctl is-active` thường trả về `active`, `inactive` hoặc `failed`.

Nếu daemon không khởi động được, xem log:

```bash
sudo journalctl -u docker -n 50 --no-pager
```

Với Docker Engine chạy ở chế độ rootless, daemon thuộc phiên người dùng và thường được quản lý bằng user service:

```bash
systemctl --user status docker --no-pager
journalctl --user -u docker -n 50 --no-pager
```

Tên unit và cách khởi chạy có thể khác nếu hệ thống dùng gói cài đặt hoặc cách triển khai riêng. Một dịch vụ ở trạng thái `active` cho biết systemd xem tiến trình dịch vụ là đang chạy; vẫn cần thử `docker info` để xác nhận API có thể truy cập qua endpoint mà CLI đang dùng.

### 6.4. Kiểm tra trên Windows và Docker Desktop

Trên Windows, nếu dùng Docker Engine chạy như Windows service, có thể kiểm tra các dịch vụ liên quan bằng PowerShell:

```powershell
Get-Service *docker*
```

Tên dịch vụ phụ thuộc kiểu cài đặt. Docker Engine trên Windows Server thường có service tên `docker`; Docker Desktop có thể sử dụng service backend `com.docker.service` cùng các thành phần riêng. Không nên kết luận daemon đã sẵn sàng chỉ dựa vào trạng thái một service backend.

Với Docker Desktop trên Windows hoặc macOS:

1. Mở Docker Desktop và xác nhận ứng dụng đã khởi động, backend/container engine đã sẵn sàng.
2. Kiểm tra Docker context đang chọn bằng `docker context ls` và `docker context show`.
3. Chạy `docker version` để xem cả Client và Server.
4. Chạy `docker info` để xác nhận daemon trả về thông tin Engine.

Trên macOS, Docker Desktop thường cung cấp Linux backend cho container Linux; không có systemd service Docker native để kiểm tra theo cách của Linux server. Trạng thái ứng dụng Docker Desktop và phản hồi của `docker info` là hai dấu hiệu cần đối chiếu.

## 7. Quy trình kiểm tra nhanh trước khi làm việc

Có thể dùng quy trình sau khi bắt đầu một phiên làm việc, sau khi cập nhật Docker hoặc khi chuyển sang máy chủ mới:

```bash
# 1. Kiểm tra chương trình CLI đã cài
docker --version

# 2. Xác định context đang dùng
docker context ls
docker context show

# 3. Kiểm tra phiên bản ở cả client và server
docker version

# 4. Kiểm tra thông tin daemon và cấu hình Engine
docker info

# 5. Kiểm tra danh sách container
docker ps -a
```

Nếu dùng Linux systemd và cần kiểm tra thêm dịch vụ:

```bash
sudo systemctl is-active docker
sudo systemctl status docker --no-pager
```

Trình tự này trả lời lần lượt: CLI có chạy được không, CLI đang hướng đến đâu, server có phản hồi và phiên bản gì, cấu hình Engine ra sao, và Engine đang quản lý những container nào.

### Ví dụ đọc kết quả

Giả sử các lệnh trả về kết quả như sau:

- `docker --version` thành công và in phiên bản CLI.
- `docker context show` trả về `desktop-linux`.
- `docker version` hiển thị cả Client và Server.
- `docker info` trả về `Server Version`, storage driver và số container.
- `docker ps -a` hiển thị một container ở trạng thái `Exited`.

Có thể kết luận CLI đang hoạt động, context đã kết nối được đến Engine của Docker Desktop và daemon phản hồi các yêu cầu thông tin. Container `Exited` là trạng thái của workload đó; nó không đồng nghĩa Docker Engine đã dừng. Cần xem `docker logs <container>` và `docker inspect <container>` để tìm nguyên nhân tiến trình container kết thúc.

## 8. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra tiếp |
|---|---|---|
| `docker --version` chạy được nhưng `docker version` chỉ có phần Client hoặc báo không kết nối được daemon | CLI có trên máy nhưng Engine chưa chạy, endpoint sai hoặc kết nối bị chặn | Kiểm tra context, endpoint, trạng thái service và log daemon |
| `Cannot connect to the Docker daemon` | Daemon dừng, socket không tồn tại, context trỏ sai hoặc quyền truy cập không đủ | Chạy `docker context ls`, `docker context inspect`, kiểm tra dịch vụ và quyền socket |
| `permission denied` khi truy cập `/var/run/docker.sock` | Người dùng không có quyền truy cập socket hoặc chính sách hệ thống chặn | Kiểm tra quyền socket, nhóm người dùng và cách cài đặt rootless/rootful |
| Client báo API version quá mới | Client đang yêu cầu API không được server hỗ trợ hoặc API negotiation bị ghi đè | Đọc API version ở hai phần của `docker version`, kiểm tra `DOCKER_API_VERSION` |
| Server báo API version quá cũ | Client hoặc công cụ gọi API không còn hỗ trợ mức API server cung cấp | Cập nhật client/công cụ theo chính sách tương thích của môi trường |
| `docker info` thành công nhưng `docker ps` lỗi | Một thao tác hoặc quyền API cụ thể có vấn đề, hoặc daemon đang gặp lỗi khi truy vấn container | Đọc thông báo lỗi, kiểm tra log daemon và quyền của client |
| `systemctl` báo active nhưng CLI không kết nối được | CLI dùng context hoặc endpoint khác; daemon chưa mở socket mong đợi; lỗi quyền hoặc TLS | So sánh context, endpoint và socket mà dịch vụ đang sử dụng |
| `docker ps` trả bảng rỗng | Engine đang chạy nhưng không có container ở trạng thái running | Dùng `docker ps -a` để xem container đã dừng |
| Server version khác với phiên bản dự kiến | CLI đang kết nối đến remote context hoặc backend khác | Kiểm tra `docker context show` và `docker context inspect` |

Một số thông báo lỗi có thể có nhiều nguyên nhân. Hãy giữ nguyên thông báo đầy đủ, xác định endpoint và đối chiếu log ở đúng host chạy daemon trước khi thay đổi cấu hình.

## 9. Những nhầm lẫn cần tránh

**Cho rằng `docker --version` xác nhận Engine đang chạy.** Lệnh này chỉ kiểm tra CLI. Cần `docker version` hoặc `docker info` để kiểm tra khả năng kết nối đến server.

**Cho rằng Client và Server luôn có cùng phiên bản.** CLI và daemon có thể được cài, cập nhật và vận hành độc lập. Khi dùng remote context, chúng thường nằm trên hai máy khác nhau.

**Đồng nhất API version với phiên bản Docker.** API version là hợp đồng giao tiếp. Hãy kiểm tra cả version phần mềm và API version khi điều tra lỗi tương thích.

**Cho rằng dịch vụ active đồng nghĩa mọi chức năng Engine đều tốt.** Trạng thái service là thông tin từ hệ điều hành. Cần thử API và các thao tác quản lý cần thiết; workload cũng có thể gặp lỗi riêng dù daemon hoạt động bình thường.

**Cho rằng `docker ps` không có dòng nào nghĩa là Engine dừng.** Lệnh mặc định chỉ liệt kê container đang chạy. Dùng `docker ps -a` để xem cả container đã dừng.

**Quên kiểm tra context.** Một lệnh chạy thành công có thể đang thao tác với máy chủ khác dự kiến. Luôn xác nhận context trước các thao tác có ảnh hưởng đến môi trường triển khai.

## 10. An toàn khi kiểm tra và quản trị Engine

Docker Engine API là giao diện quản trị có quyền tác động mạnh đến host. Trên Linux rootful, người có quyền ghi vào Docker socket thường có thể yêu cầu daemon tạo container với đặc quyền cao và truy cập filesystem của host. Vì vậy, kiểm tra trạng thái không nên dẫn đến việc cấp quyền quản trị rộng cho mọi người dùng.

- Chỉ cấp quyền truy cập Docker socket cho người dùng và tiến trình cần thiết.
- Không mở Docker API qua TCP không mã hóa và không xác thực.
- Khi truy cập Engine từ xa, dùng TLS hoặc SSH context và kiểm soát danh tính.
- Xác nhận context trước khi chạy lệnh thay đổi container, image, network hoặc volume.
- Tránh đưa thông tin nhạy cảm trong output `docker info`, cấu hình context hoặc log vào nơi công khai nếu môi trường có metadata nội bộ.

## 11. Ghi nhớ

- `docker --version` cho biết phiên bản CLI và không cần daemon.
- `docker version` hiển thị thông tin Client và, nếu kết nối thành công, Server cùng API version.
- `docker info` truy vấn cấu hình và trạng thái thông tin của Engine server.
- `docker context ls`, `docker context show` và `docker context inspect` giúp xác định Engine đích.
- Trên Linux, `systemctl` và `journalctl` giúp kiểm tra dịch vụ và log daemon; Docker Desktop cần được kiểm tra qua backend và khả năng phản hồi của API.
- Phiên bản client, server và API version có quan hệ tương thích riêng; không nên suy luận khả năng tương thích chỉ từ số phiên bản phần mềm.
- Trạng thái daemon, trạng thái container và sức khỏe ứng dụng là ba phạm vi kiểm tra khác nhau.

Khi kiểm tra đủ CLI, context, API, daemon và container, người vận hành có thể xác định môi trường Docker đang sử dụng, phát hiện lỗi kết nối hoặc không tương thích sớm, rồi mới tiếp tục build và triển khai ứng dụng.
