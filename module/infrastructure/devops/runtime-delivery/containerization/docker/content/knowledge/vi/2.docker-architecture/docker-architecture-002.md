# Cơ chế client-server và giao tiếp qua Docker API

## 1. Vì sao Docker dùng kiến trúc client-server?

Khi gõ `docker run nginx`, người dùng có cảm giác lệnh `docker` trực tiếp tạo container. Thực tế, **Docker CLI là client**: nó tiếp nhận lệnh, tạo yêu cầu gửi đến **Docker daemon (`dockerd`)** và hiển thị kết quả. Daemon là tiến trình phía server quản lý vòng đời container, image, network và volume. Hai phía giao tiếp thông qua **Docker Engine API**, một giao diện HTTP có thể được truyền qua socket cục bộ hoặc kết nối từ xa.

Kiến trúc này tách việc *yêu cầu một thao tác* khỏi việc *thực thi thao tác*. Một máy tính có thể cài CLI để điều khiển Docker Engine trên máy khác; nhiều client như CLI, Docker Compose, SDK hoặc công cụ CI/CD cũng có thể gửi yêu cầu đến cùng một daemon, miễn là được cấp quyền truy cập thích hợp.

Trong học phần **Kiến trúc Docker** thuộc module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`, cơ chế client-server là nền tảng để hiểu những phần tiếp theo: xây dựng image bằng Dockerfile/BuildKit, chạy container, quản lý network/volume, giới hạn tài nguyên, bảo mật chuỗi cung ứng và tìm nguyên nhân lỗi triển khai. Chẳng hạn, khi `docker build` thất bại, cần phân biệt lỗi ở CLI, đường kết nối đến Engine, BuildKit hay chính các bước build.

Sau bài học, người học có thể:

- Xác định vai trò của Docker CLI, Docker Engine API, `dockerd`, `containerd` và OCI runtime.
- Giải thích đường đi của một lệnh `docker` và sự khác nhau giữa kết nối cục bộ với kết nối từ xa.
- Kiểm tra daemon, context, API version và thử gọi API ở mức cơ bản.
- Nhận diện các rủi ro của Docker socket/TCP API và xử lý các lỗi giao tiếp thường gặp.

## 2. Những thành phần tham gia

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Docker client** | Cung cấp giao diện để người dùng hoặc chương trình gửi yêu cầu. Không tự thực hiện việc tạo container. | `docker` CLI, Docker Compose, SDK cho Go/Python |
| **Docker Engine API** | Hợp đồng giao tiếp HTTP: đường dẫn, phương thức, tham số, JSON, mã trạng thái và luồng dữ liệu. | `GET /containers/json`, `POST /containers/create` |
| **Docker daemon (`dockerd`)** | Server nhận các yêu cầu API, phối hợp quản lý image, container, network, volume và các thành phần thực thi. | Tiến trình `dockerd` trên host Docker |
| **`containerd`** | Dịch vụ quản lý vòng đời container và tương tác với runtime cấp thấp theo cơ chế mà Engine sử dụng. | Theo dõi các task/container đang chạy |
| **OCI runtime (thường là `runc`)** | Tạo/khởi chạy tiến trình container với các cấu hình cách ly theo chuẩn OCI. | Thiết lập namespaces, cgroups và thực thi tiến trình |
| **Hệ điều hành/host** | Cung cấp kernel, bộ nhớ, filesystem và mạng mà container sử dụng. | Linux kernel; trên Docker Desktop thường là kernel trong máy ảo Linux |

> **Điểm dễ nhầm:** Docker Engine API là **giao diện của daemon**, không phải một dịch vụ phải cài riêng giữa CLI và `dockerd`. `containerd` và `runc` thuộc đường thực thi container ở phía server; CLI thường không gửi lệnh trực tiếp đến `runc`.

```mermaid
flowchart TB
    User["Người dùng / CI/CD"] --> Client["Docker CLI / Compose / SDK"]
    Client -->|"HTTP qua Unix socket, named pipe, SSH hoặc TLS"| Daemon["dockerd: Docker Engine API"]
    Daemon --> Objects["Quản lý image, network, volume"]
    Daemon --> Containerd["containerd"]
    Containerd --> Runtime["OCI runtime: runc"]
    Runtime --> Kernel["Linux kernel: process, namespaces, cgroups"]
```

Trong sơ đồ, nhãn **HTTP** chỉ giao thức ứng dụng của Docker Engine API. Socket hoặc kết nối mạng là **phương tiện truyền** yêu cầu HTTP; chúng không làm thay đổi ý nghĩa của thao tác API. Với một số chức năng như build bằng BuildKit hoặc quản lý image, daemon còn phối hợp với các thành phần chuyên trách khác. Sơ đồ tập trung vào đường đi điển hình khi tạo và chạy container.

## 3. Một lệnh `docker run` được xử lý thế nào?

Xét lệnh chạy dịch vụ web:

```bash
docker run -d --name web-demo -p 8080:80 nginx:alpine
```

1. **CLI đọc tham số:** `-d` yêu cầu chạy nền, `--name` đặt tên và `-p 8080:80` công bố cổng 80 của container tại cổng 8080 trên host.
2. **CLI xác định đích kết nối:** từ Docker context hiện tại, cờ kết nối và các biến môi trường liên quan. Đích có thể là daemon trên máy đang gõ lệnh hoặc daemon ở máy từ xa.
3. **CLI gửi các yêu cầu Engine API:** nếu image chưa có sẵn, client/daemon thực hiện luồng tải image; sau đó tiến hành tạo container và khởi chạy container. Một lệnh cấp cao có thể tương ứng với **nhiều** lời gọi API.
4. **`dockerd` xử lý yêu cầu:** kiểm tra cấu hình, chuẩn bị những tài nguyên cần thiết, phối hợp với `containerd` và runtime để thực thi container.
5. **Daemon trả kết quả:** Engine API trả thông tin thành công hoặc lỗi; CLI chuyển kết quả đó thành văn bản mà người dùng thấy, ví dụ container ID hoặc thông báo lỗi.

Một chuỗi thao tác API tiêu biểu (đường dẫn minh họa được đặt sau tiền tố phiên bản `/vX.Y`) là:

| Mục đích | Phương thức và endpoint API | Lệnh CLI thường gặp |
| --- | --- | --- |
| Kiểm tra daemon có phản hồi | `GET /_ping` | Một phần của bước kiểm tra kết nối |
| Xem phiên bản daemon | `GET /version` | `docker version` |
| Tải image từ registry | `POST /images/create` | `docker pull nginx:alpine` |
| Tạo cấu hình/container | `POST /containers/create` | Một bước trong `docker create` hoặc `docker run` |
| Khởi chạy container | `POST /containers/{id}/start` | `docker start`, một bước của `docker run` |
| Liệt kê container | `GET /containers/json` | `docker ps` |
| Xem chi tiết container | `GET /containers/{id}/json` | `docker inspect` cho container |
| Dừng container | `POST /containers/{id}/stop` | `docker stop` |
| Xóa container | `DELETE /containers/{id}` | `docker rm` |

Các endpoint mô tả giao diện Engine, **không cam kết CLI luôn gọi đúng một endpoint cho mỗi lệnh**. Tùy phiên bản, ngữ cảnh và tính năng, CLI có thể kiểm tra thêm trạng thái, thương lượng phiên bản API, kéo image hoặc gửi yêu cầu khác. Đối với `docker compose up`, client còn có thể tạo network/volume và quản lý nhiều container trong một lần chạy.

### Request và response chứa gì?

Docker Engine API sử dụng các phương thức HTTP phổ biến:

- `GET`: đọc trạng thái, danh sách hoặc thông tin chi tiết.
- `POST`: yêu cầu hành động như tạo, khởi chạy, dừng, pull image hoặc build.
- `DELETE`: xóa đối tượng được chỉ định.

Nhiều endpoint nhận hoặc trả về JSON. Ví dụ, request tạo container có thể mang cấu hình khái niệm như sau:

```http
POST /vX.Y/containers/create?name=web-demo HTTP/1.1
Content-Type: application/json

{
  "Image": "nginx:alpine",
  "ExposedPorts": { "80/tcp": {} },
  "HostConfig": {
    "PortBindings": {
      "80/tcp": [{ "HostPort": "8080" }]
    }
  }
}
```

`vX.Y` là chỗ giữ chỗ cho **API version thực tế** do client/daemon hỗ trợ; đây không phải phiên bản hợp lệ để gửi nguyên văn. Nếu request tạo container thành công, daemon trả về thông tin như ID; client tiếp tục gọi endpoint start. Cấu hình mẫu chỉ minh họa phần cổng và image, chưa bao hàm toàn bộ tùy chọn có thể dùng cho container.

HTTP status giúp client phân loại kết quả. Ví dụ, `200 OK` thường đi với thao tác đọc thành công; `201 Created` có thể xuất hiện khi tạo tài nguyên; `204 No Content` khi một thao tác thành công và không có body; `400` biểu thị request sai; `404` có thể do không tồn tại tài nguyên; `409` thường liên quan xung đột trạng thái. Lỗi phía daemon có thể được trả dưới dạng `500` kèm thông điệp JSON. **Không suy luận nguyên nhân chỉ từ mã HTTP**: luôn đọc body lỗi và đối chiếu log daemon.

Một số endpoint dùng **streaming** thay cho phản hồi JSON ngắn. Ví dụ, theo dõi event (`GET /events`), đọc log container hoặc attach/exec có thể giữ kết nối mở, truyền dữ liệu liên tục hoặc sử dụng luồng dữ liệu có khuôn dạng riêng. Vì vậy, không phải yêu cầu Docker API nào cũng kết thúc ngay sau một JSON response.

## 4. Docker API được truyền qua đâu?

### 4.1. Unix domain socket trên Linux

Trong cài đặt Docker Engine thông thường trên Linux, client kết nối đến:

```text
unix:///var/run/docker.sock
```

Unix socket là kênh giao tiếp nội bộ của hệ điều hành; hai tiến trình có thể trao đổi HTTP qua socket mà không mở cổng TCP ra mạng. Đây là mô hình thông dụng khi CLI và daemon chạy cùng host.

Kiểm tra kết nối bằng CLI:

```bash
docker version
docker info
docker ps
```

`docker version` thường hiển thị **Client** và **Server**. Nếu chỉ có phần Client cùng lỗi kết nối Server, chương trình CLI có thể đang hoạt động bình thường nhưng chưa giao tiếp được với daemon. `docker info` cho biết thông tin server khi truy cập thành công. `docker ps` là phép kiểm tra thao tác đơn giản với API danh sách container.

Trên hệ thống Docker **rootless**, socket có thể nằm tại `unix://$XDG_RUNTIME_DIR/docker.sock` thay vì đường dẫn mặc định của daemon rootful. Trên Docker Desktop, Engine thường vận hành qua môi trường Linux do Desktop quản lý; context và điểm kết nối được Desktop cấu hình, do đó không nên giả định mọi máy đều dùng cùng một socket.

### 4.2. Named pipe trên Windows

Docker CLI trên Windows có thể giao tiếp với Engine qua named pipe, thường được biểu diễn bằng URI:

```text
npipe:////./pipe/docker_engine
```

Named pipe giữ vai trò tương tự Unix socket ở mức kênh giao tiếp cục bộ. Với Docker Desktop chạy Linux container, daemon thực tế có thể nằm trong môi trường Linux/VM phía sau cơ chế kết nối của Desktop. Không dùng đường dẫn Unix socket Linux làm mặc định cho các lệnh kiểm tra chạy trực tiếp trong PowerShell trên Windows.

### 4.3. SSH hoặc TCP/TLS khi điều khiển từ xa

Docker client có thể điều khiển daemon trên một host khác. Hai cách thực hành phổ biến:

- **SSH:** CLI thiết lập kết nối SSH đến máy từ xa và chuyển tiếp giao tiếp với Docker socket tại đó. Dùng xác thực SSH, không cần công khai cổng Docker API ra Internet.
- **TCP có TLS:** client kết nối đến Docker API qua HTTPS với chứng chỉ phù hợp; daemon phải được cấu hình TLS và các biện pháp giới hạn truy cập tương ứng. Cổng `2376` thường được dùng theo quy ước cho TLS, nhưng cấu hình thực tế có thể khác.

TCP thuần, thường được nhắc đến với cổng `2375`, **không mã hóa hoặc xác thực chỉ vì sử dụng cổng đó**. Không bật TCP API không bảo vệ trên giao diện mạng có thể truy cập được. Đây là đường truy cập có quyền kiểm soát host rất cao.

| Kênh kết nối | Tình huống | Điểm cần kiểm tra |
| --- | --- | --- |
| Unix socket | CLI ↔ daemon cùng máy Linux | Đường dẫn socket, quyền của user, daemon có chạy |
| Named pipe | CLI ↔ Engine qua giao tiếp cục bộ Windows | Docker Desktop/Engine, context, named pipe |
| SSH | Máy quản trị/CI ↔ Docker host từ xa | Tài khoản SSH, host, quyền truy cập Docker socket ở máy đích |
| TCP/TLS | Client/API service ↔ daemon từ xa | Chứng chỉ, xác thực, firewall, địa chỉ và port |

## 5. Docker context: client đang nói chuyện với daemon nào?

**Docker context** chứa cấu hình endpoint và thông tin liên quan để CLI chọn một Docker Engine đích. Khi máy có cả Docker Desktop, Engine cục bộ hoặc một host từ xa, context giúp tránh gửi lệnh nhầm nơi.

```bash
# Hiển thị các context và context đang được chọn
docker context ls

# Xem cấu hình của context hiện tại
docker context inspect

# Xem client/server đang giao tiếp thực tế
docker version

# Chỉ định context cho riêng một lệnh
docker --context default ps
```

Ví dụ tạo context thông qua SSH (thay `deploy@docker-host.example` bằng tài khoản và host thực tế):

```bash
docker context create prod-ssh --docker "host=ssh://deploy@docker-host.example"
docker --context prod-ssh version
docker --context prod-ssh ps
```

User đăng nhập từ xa cần có quyền truy cập Docker daemon tại host đích. Dùng `docker --context prod-ssh ...` trong quy trình nhạy cảm giúp thể hiện rõ đích thao tác. Chuyển context mặc định bằng `docker context use prod-ssh` chỉ phù hợp khi thực sự muốn các lệnh tiếp theo dùng host đó.

Ngoài context, Docker CLI còn hỗ trợ lựa chọn endpoint bằng cờ hoặc biến môi trường, ví dụ `-H`/`--host`, `DOCKER_HOST` và `DOCKER_CONTEXT`. **Tham số dòng lệnh và biến môi trường có thể ảnh hưởng đích kết nối**, vì vậy khi kết quả bất ngờ, hãy kiểm tra cả context, các cờ đã truyền và biến môi trường đang có hiệu lực. Không nên trộn nhiều cơ chế lựa chọn đích trong cùng một script nếu không cần thiết.

## 6. Tự gọi Docker Engine API để hiểu giao tiếp

Ví dụ sau dùng Bash và `curl` trên **Linux có Docker Engine socket tại `/var/run/docker.sock`**. Người chạy cần quyền truy cập socket; nếu Docker dùng rootless hoặc context từ xa, phải điều chỉnh endpoint. Các lệnh chỉ đọc trạng thái daemon/container.

### Bước 1: kiểm tra daemon đang phản hồi

```bash
curl --unix-socket /var/run/docker.sock http://localhost/_ping
```

Kết quả thường gặp là `OK`. Ở đây, `localhost` trong URL là thành phần cú pháp HTTP; giao tiếp thực tế đi qua **Unix socket** đã chọn, không phải HTTP TCP đến cổng 80 của localhost.

### Bước 2: xem phiên bản server/API

```bash
curl --unix-socket /var/run/docker.sock http://localhost/version
```

Phản hồi JSON chứa thông tin phiên bản Engine, API và các thông tin môi trường khác. Để chỉ lấy API version mà client Docker nhận được từ server:

```bash
docker version --format '{{.Server.APIVersion}}'
```

### Bước 3: gọi endpoint có tiền tố phiên bản

```bash
API_VERSION="$(docker version --format '{{.Server.APIVersion}}')"

curl --unix-socket /var/run/docker.sock \
  "http://localhost/v${API_VERSION}/containers/json?all=1"
```

Endpoint trả về danh sách container dạng JSON. Tham số `all=1` yêu cầu bao gồm cả container đã dừng; nếu không đặt, endpoint danh sách thường chỉ trả container đang chạy. Đối chiếu với:

```bash
docker ps -a
```

CLI cung cấp cách hiển thị thân thiện, còn API trả dữ liệu có cấu trúc để phần mềm xử lý. Một chương trình dùng Docker SDK cũng đi qua hợp đồng API tương tự, dù thư viện đã đóng gói phần xây dựng HTTP request, đọc response, chọn version hoặc xử lý stream.

### API version và khả năng tương thích

**Docker Engine version** (phiên bản sản phẩm) khác **Docker Engine API version** (phiên bản giao diện). Client mới và server cũ có thể hỗ trợ những phiên bản API khác nhau. Docker CLI/SDK thông thường thực hiện cơ chế thương lượng phiên bản API phù hợp khi kết nối; tuy nhiên, một tính năng mới vẫn không thể dùng nếu daemon cũ chưa hỗ trợ.

Khi gặp lỗi không tương thích:

1. Xem cả **Client** và **Server** bằng `docker version`.
2. Kiểm tra API version mà mỗi phía hỗ trợ.
3. Nâng cấp client/server theo ma trận tương thích của môi trường hoặc sử dụng phiên bản API phù hợp với server cho công cụ tự viết.
4. Chỉ dùng `DOCKER_API_VERSION` để cố định phiên bản API khi có lý do cụ thể và đã kiểm chứng. Việc đặt biến này có thể bỏ qua cơ chế thương lượng tự động của Docker CLI và làm phát sinh lỗi nếu chọn sai phiên bản.

Không hard-code `/v1.xx/` từ ví dụ trên mạng vào script sản xuất mà không đối chiếu daemon đang chạy. Hai endpoint kiểm tra cơ bản `/_ping` và `/version` thường được gọi không cần tiền tố phiên bản.

## 7. Bảo mật kênh Docker API

Quyền truy cập Docker API thường đồng nghĩa với **quyền quản trị container rất mạnh trên host**. Client có quyền truy cập không giới hạn có thể yêu cầu daemon tạo container đặc quyền, mount filesystem của host hoặc thực thi thao tác ảnh hưởng đáng kể đến hệ thống. Trên hệ thống Docker rootful thông thường, quyền ghi đến `/var/run/docker.sock` hoặc thành viên nhóm `docker` cần được coi là quyền tương đương mức quản trị host về mặt rủi ro.

Các nguyên tắc quan trọng:

1. **Giới hạn ai truy cập được socket.** Chỉ cấp quyền Docker daemon cho tài khoản/quy trình thực sự cần; không gắn `/var/run/docker.sock` vào container ứng dụng như một cách tiện lợi để điều khiển host.
2. **Ưu tiên SSH hoặc TCP/TLS được cấu hình chặt chẽ** khi phải quản trị từ xa. Với TLS, xác minh chứng chỉ server và client theo thiết kế triển khai; hạn chế nguồn IP bằng firewall.
3. **Không phơi Docker API qua TCP không bảo vệ**, đặc biệt trên `0.0.0.0` hoặc mạng công cộng. Thêm TLS cũng không thay thế việc phân quyền và thu hẹp phạm vi truy cập.
4. **Tách quyền quản trị khỏi quyền ứng dụng.** CI/CD nên dùng tài khoản, host và chính sách triển khai với phạm vi cần thiết. Khi cần cơ chế ủy quyền chi tiết, tìm hiểu Docker authorization plugins hoặc một lớp kiểm soát trung gian phù hợp; không mặc định API có RBAC chi tiết cho từng thao tác.
5. **Theo dõi thao tác và cấu hình.** Ghi nhận thay đổi endpoint, context, chứng chỉ và dấu hiệu truy cập daemon bất thường; bảo vệ thông tin xác thực trong secret manager thay vì commit vào repository.

Lưu ý: Docker API chạy qua Unix socket **không tự động biến mọi client cục bộ thành an toàn**. Rủi ro phụ thuộc việc tiến trình nào có thể mở socket và các quyền mà daemon có trên host.

## 8. Gỡ lỗi khi client không giao tiếp được với daemon

Đọc lỗi theo chuỗi **client → endpoint/context → transport/xác thực → daemon → thao tác container**. Một số tình huống thường gặp:

| Triệu chứng | Khả năng liên quan | Cách xác minh đầu tiên |
| --- | --- | --- |
| `Cannot connect to the Docker daemon` | Daemon chưa chạy, context sai hoặc socket/host không tồn tại | `docker context ls`, `docker version`; trên host Linux dùng systemd có thể kiểm tra `systemctl status docker` |
| `permission denied` khi kết nối Unix socket | User không có quyền trên Docker socket | Kiểm tra đường dẫn/quyền socket và quyền tài khoản; chọn cơ chế cấp quyền phù hợp chính sách host |
| Lệnh tác động đến nhầm máy/thiếu container mong đợi | CLI đang chọn context hoặc endpoint khác | `docker context ls`, `docker context inspect`, `docker info` và các biến `DOCKER_HOST`, `DOCKER_CONTEXT` |
| Lỗi chứng chỉ hoặc SSH khi dùng Docker từ xa | Kết nối mạng, host key, chứng chỉ hoặc tài khoản chưa đúng | Kiểm tra khả năng SSH/TLS đến đích; quyền truy cập Docker ở host từ xa |
| `client version ... too new` hoặc thông báo API version không hỗ trợ | Không tương thích client-server hoặc API bị cố định sai | `docker version`; kiểm tra `DOCKER_API_VERSION` nếu được thiết lập |
| API trả `404`, `409` hoặc `500` | Sai đường dẫn/ID, xung đột trạng thái, hoặc lỗi phía daemon | Đọc body lỗi, xác minh ID và trạng thái đối tượng, xem log daemon khi cần |

Quy trình kiểm tra ngắn trên Linux:

```bash
# (1) Kiểm tra context đang chọn
docker context ls

# (2) Xác định phần Client và Server, API version
docker version

# (3) Nếu kết nối server được, xem trạng thái daemon
docker info

# (4) Thử một thao tác đọc qua API client
docker ps -a

# (5) Trên host Linux dùng systemd, khi nghi daemon ngừng chạy
systemctl status docker
```

Nếu chỉ `docker run` thất bại còn `docker ps` hoạt động, đường kết nối API có thể vẫn tốt. Khi đó nên chuyển sang kiểm tra image, tài nguyên host, port binding, quyền filesystem, network, cấu hình runtime hoặc log container. Một thông báo “container không chạy” không đồng nghĩa với “Docker API bị mất kết nối”.

## 9. Tình huống vận hành: CI triển khai nhầm Docker host

Giả sử máy CI có hai Docker context: `staging-ssh` và `prod-ssh`. Pipeline dự kiến triển khai thử nghiệm nhưng môi trường đang có `DOCKER_CONTEXT=prod-ssh`. Lệnh:

```bash
docker compose up -d
```

có thể gửi các yêu cầu tạo network, volume và container đến **Engine production** nếu endpoint được chọn theo biến môi trường đó. Các lệnh vẫn chạy thành công về mặt kỹ thuật, vì client-server không biết mục đích kinh doanh của pipeline.

Cách phòng ngừa là xác định endpoint có chủ đích, kiểm tra danh tính môi trường và phân quyền triển khai trước khi thao tác. Ví dụ, ở bước kiểm tra pipeline:

```bash
docker --context staging-ssh version
docker --context staging-ssh info
docker --context staging-ssh compose config
```

Lệnh `compose config` giúp kiểm tra cấu hình Compose đã được phân giải; nó không xác nhận quyền hoặc đích Docker thực tế bằng cách triển khai. Khi chạy thật, tiếp tục truyền context rõ ràng:

```bash
docker --context staging-ssh compose up -d
```

Tình huống này cho thấy hiểu context, API và daemon là yêu cầu vận hành trực tiếp, không chỉ là kiến thức về cấu trúc Docker.

## 10. Tự kiểm tra kiến thức

1. Khi chạy `docker ps` trên laptop nhưng thấy container của server từ xa, những cấu hình nào cần kiểm tra trước?
2. Vì sao `curl --unix-socket /var/run/docker.sock http://localhost/_ping` không nhất thiết tạo kết nối TCP đến `localhost:80`?
3. Tại sao một lệnh `docker run` có thể cần nhiều request Engine API?
4. Nếu `docker version` hiển thị Client nhưng không kết nối được Server, bạn đã biết được điều gì và chưa thể kết luận điều gì?
5. Vì sao không nên mount Docker socket của host vào một container ứng dụng không tin cậy?

**Bài thực hành đề xuất:** Trên môi trường Docker thử nghiệm được phép sử dụng, chạy `docker context ls`, `docker version`, `docker ps -a`, sau đó thử ba lời gọi `curl` tại mục 6. So sánh các trường dữ liệu trả về từ API với kết quả CLI. Ghi lại endpoint đã kết nối, API version và kết quả để giải thích cụ thể client đã giao tiếp với daemon nào.

**Ghi nhớ:** CLI/Compose/SDK tạo yêu cầu; Docker Engine API định nghĩa cách trao đổi; `dockerd` nhận và điều phối thực thi; `containerd`/runtime tham gia vận hành container. Khi kết nối lỗi, hãy tìm từ client và endpoint trước; khi thao tác container lỗi, tiếp tục kiểm tra tài nguyên và các thành phần phía daemon.
