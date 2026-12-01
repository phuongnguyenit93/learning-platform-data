# Kiểm tra cổng, bộ nhớ, dung lượng đĩa và kết nối tới registry

> **Chương:** Cài đặt và môi trường  
> **Module:** DEVOPS_DOCKER_COMPOSE — Docker Compose cho ứng dụng nhiều container (service, network, volume, biến môi trường, healthcheck và phụ thuộc giữa các service).

Trước khi chạy `docker compose up` cho một stack phát triển hoặc kiểm thử tích hợp, cần xác nhận môi trường đủ tài nguyên và truy cập được image. Bốn nhóm vấn đề phổ biến là **cổng host đã bị chiếm**, **RAM không đủ**, **đĩa hoặc vùng lưu trữ Docker đã đầy**, và **không kết nối/xác thực được với container registry**. Các lỗi này dễ bị nhầm với sai cú pháp Compose hay lỗi của ứng dụng, dẫn tới mất thời gian sửa nhầm chỗ.

Bài học xây dựng quy trình **preflight** (kiểm tra trước khi khởi chạy) có thể lặp lại trên máy cá nhân và CI runner. Ví dụ dùng Docker Compose V2, cú pháp `docker compose` với dấu cách.

## 1. Mục tiêu và điều kiện đầu vào

Hoàn thành bài học, bạn có thể:

1. Phân biệt **port container**, **port host** và cổng chỉ dùng trong mạng nội bộ Compose; nhận diện cổng host trùng hoặc chưa thể truy cập.
2. Ước lượng nhu cầu RAM của nhiều service và kiểm tra bộ nhớ thực sự khả dụng cho Docker Engine.
3. Kiểm tra dung lượng ổ đĩa, vùng lưu trữ image/layer/build cache và volume chứa dữ liệu bền vững.
4. Kiểm tra DNS, HTTPS, quyền truy cập và khả năng `docker pull` từ registry; chẩn đoán lỗi proxy, TLS, xác thực và kiến trúc image.
5. Áp dụng một checklist trước khi dựng stack, thu thập tín hiệu đủ rõ để xử lý sự cố.

**Điều kiện đầu vào:** Đã cài Docker Engine hoặc Docker Desktop, có Docker Compose V2 và daemon đang chạy. Kiểm tra:

```bash
docker compose version
docker version
docker info
```

`docker version` phải có cả **Client** và **Server**. Nếu daemon chưa chạy hoặc tài khoản chưa có quyền sử dụng socket Docker, hãy xử lý trước; những kiểm tra phía server dưới đây sẽ không có giá trị khi Client chưa kết nối được Server.

## 2. Bản đồ các điểm nghẽn trước khi chạy Compose

```text
Máy người dùng / CI runner
  |
  +-- Host port: 127.0.0.1:18080 hoặc 0.0.0.0:8080
  |       |
  |       +-- Docker port publishing --> web:80
  |
  +-- RAM vật lý / RAM cấp cho Docker VM
  |       +-- app + database + cache + overhead
  |
  +-- Dung lượng máy và vùng lưu trữ của Docker
  |       +-- image layers + container writable layers + build cache
  |       +-- named volume (ví dụ: dữ liệu PostgreSQL)
  |
  +-- DNS / proxy / HTTPS / registry credentials
          +-- Docker daemon tải các image khai báo trong compose.yaml
```

| Nhóm | Dấu hiệu lỗi điển hình | Kiểm tra đầu tiên |
|---|---|---|
| Cổng | `address already in use`, `port is already allocated`, dịch vụ không mở được từ host | `docker ps` và công cụ liệt kê cổng lắng nghe trên host |
| RAM | Container bị kill, restart lặp, response rất chậm | `docker stats`, `docker info`, bộ nhớ khả dụng của hệ điều hành |
| Đĩa | `no space left on device`, build/pull thất bại, database không ghi được | `docker system df`, `df -h` hoặc công cụ quản lý dung lượng host |
| Registry | `unauthorized`, `manifest unknown`, `i/o timeout`, lỗi TLS/DNS | DNS/HTTPS phía host và `docker pull` qua daemon |

**Lưu ý về phạm vi:** Một kiểm tra thành công chỉ xác nhận điều kiện tại thời điểm kiểm tra. Ví dụ, cổng còn trống có thể bị tiến trình khác chiếm ngay trước khi `compose up`; RAM và đĩa trống cũng thay đổi theo workload.

## 3. Kiểm tra cổng trước khi công bố service

### 3.1. Hiểu đúng ánh xạ port trong Compose

Ví dụ:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"

  database:
    image: postgres:16
    # Không có "ports": các service cùng network vẫn kết nối
    # tới database:5432; không công bố 5432 ra host.
```

Đoạn YAML trên **chỉ minh họa cách công bố port**. Để khởi chạy PostgreSQL thật, bạn còn phải cấu hình phương thức khởi tạo/xác thực và nơi lưu dữ liệu phù hợp; phần thực hành chạy được ở mục 7 dùng riêng Nginx.

Trong `127.0.0.1:18080:80`:

- `127.0.0.1` là địa chỉ bind **trên host**: chủ yếu phục vụ truy cập từ chính host, tránh công bố công khai không cần thiết.
- `18080` là **host port** cần trống để Docker tạo ánh xạ.
- `80` là **container port** nơi Nginx lắng nghe.
- Service `database` không cần `ports` nếu chỉ có các container cùng mạng Compose truy cập. Dùng DNS service `database:5432` từ container khác.

Việc hai container cùng lắng nghe `80` **không gây xung đột** nếu chúng có network namespace riêng và không cùng công bố ra một host port. Xung đột thường xảy ra khi hai service muốn bind cùng bộ **IP + giao thức + host port** (ví dụ cùng `0.0.0.0:8080/tcp`).

Nếu viết `"8080:80"` mà không chỉ định host IP, Docker thường bind lên mọi địa chỉ host (`0.0.0.0` và có thể IPv6, tùy cấu hình). Điều này có thể khiến dịch vụ truy cập được từ mạng bên ngoài nếu firewall cho phép. Với dịch vụ dev như Adminer, database UI hoặc API chưa bảo vệ, ưu tiên bind loopback `127.0.0.1`.

> **Nhầm lẫn thường gặp:** Trong container `web`, `localhost:80` là chính container `web`. Trong container `api`, `localhost:5432` là container `api`, **không phải** PostgreSQL; hãy dùng `database:5432` nếu tên service là `database`. Host port chỉ cần khi ứng dụng bên ngoài mạng Compose phải truy cập service.

### 3.2. Kiểm tra cổng 18080 ở hệ điều hành host

**Windows — PowerShell**:

```powershell
Get-NetTCPConnection -LocalPort 18080 -State Listen -ErrorAction SilentlyContinue |
  Select-Object LocalAddress, LocalPort, OwningProcess
```

Nếu có PID, tra tiến trình:

```powershell
Get-Process -Id <PID>
```

Thay `<PID>` bằng số trong cột `OwningProcess`. Nếu không có kết quả, chưa thấy socket TCP ở trạng thái `Listen` trên port đó; điều này **không đảm bảo tuyệt đối** việc bind về sau sẽ thành công.

**Linux — Bash**:

```bash
sudo ss -ltnp '( sport = :18080 )'
```

**macOS — Terminal**:

```bash
lsof -nP -iTCP:18080 -sTCP:LISTEN
```

Không thấy socket lắng nghe chỉ là một điều kiện đầu vào. Nếu đang dùng Docker Desktop trên Windows, cần kiểm tra host Windows; kiểm tra trong WSL riêng có thể bỏ sót tiến trình của Windows. Tương tự, process lắng nghe trên một IP cụ thể đôi khi xung đột với yêu cầu bind trên mọi IP; kiểm tra cả `LocalAddress`.

### 3.3. Kiểm tra container Docker đã công bố port

```bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker compose ps
```

`docker ps` liệt kê container đang chạy từ **nhiều project**, còn `docker compose ps` liệt kê project trong thư mục hiện tại. Khi đã chạy một project, có thể xác định chính xác ánh xạ:

```bash
docker compose port web 80
```

Ví dụ kết quả `127.0.0.1:18080`. Nếu gặp xung đột, đổi **host port** sang một cổng chưa dùng (chẳng hạn `18081:80`) hoặc dừng **đúng** tiến trình/container đang chiếm cổng khi bạn có quyền. Không tự ý kill dịch vụ lạ trên máy dùng chung.

### 3.4. Phân biệt xung đột port và lỗi truy cập

Lỗi `bind: address already in use` xảy ra khi Docker không giữ được host port. Nhưng nếu container đã chạy mà trình duyệt vẫn không truy cập được, hãy kiểm tra theo thứ tự:

1. `docker compose ps`: service có đang `running` không, port mapping có xuất hiện không?
2. `docker compose logs web`: ứng dụng có thực sự lắng nghe port **trong container**?
3. `docker compose port web 80`: port đã được publish lên địa chỉ nào?
4. `curl -I http://127.0.0.1:18080` trên Linux/macOS; dùng `curl.exe -I http://127.0.0.1:18080` trên PowerShell.
5. Nếu truy cập từ máy khác, kiểm tra host IP, firewall, VPN và chính sách mạng; binding `127.0.0.1` được thiết kế cho truy cập local.

## 4. Kiểm tra bộ nhớ RAM và giới hạn của Docker

### 4.1. RAM của host khác RAM sẵn cho container

Trên **Docker Engine Linux**, Docker thường sử dụng bộ nhớ của hệ điều hành chạy daemon, còn container có thể chịu giới hạn do cgroup. Trên **Docker Desktop macOS/Windows**, Engine chạy trong môi trường Linux/VM; dung lượng RAM host và RAM mà môi trường đó nhìn thấy có thể khác nhau. Cấu hình giới hạn tùy phiên bản Desktop và backend (ví dụ WSL 2). Trong CI, runner hoặc container lồng nhau cũng có quota riêng.

Các kiểm tra:

```bash
docker info --format '{{.MemTotal}}'
docker stats --no-stream
```

- `docker info --format '{{.MemTotal}}'` trả về tổng RAM (đơn vị **byte**) mà daemon báo cáo, **không phải** RAM trống.
- `docker stats --no-stream` hiển thị bộ nhớ container đang chạy tại một thời điểm; giá trị có thể thay đổi nhanh.
- Trên Linux dùng `free -h` để xem `available` (RAM hệ điều hành ước lượng có thể cấp thêm), không chỉ trường `free`. Trong VM/WSL, lệnh này phản ánh môi trường nơi nó chạy.
- Trên macOS mở **Activity Monitor → Memory** để xem memory pressure của host; trên Windows mở **Task Manager → Performance → Memory**. Với Docker Desktop cần xem thêm cấu hình tài nguyên của backend nếu xuất hiện giới hạn.

Ví dụ đọc giá trị bytes dưới dạng GiB (Linux/macOS với shell hỗ trợ `awk`):

```bash
docker info --format '{{.MemTotal}}' |
  awk '{printf "Docker daemon sees: %.2f GiB\n", $1/1024/1024/1024}'
```

Trong PowerShell:

```powershell
$bytes = [double](docker info --format '{{.MemTotal}}')
"Docker daemon sees: {0:N2} GiB" -f ($bytes / 1GB)
```

Lưu ý `docker stats` chỉ thực sự hữu ích để xem **mức sử dụng** sau khi container chạy; lệnh không tiên đoán đầy đủ RAM cần cho một lần build hoặc migration database.

### 4.2. Lập ngân sách RAM cho cả stack

Ví dụ ước lượng ban đầu cho môi trường phát triển:

| Service | RAM ước tính khi tải thông thường | Đặc điểm |
|---|---:|---|
| API | 512 MiB | Runtime, bộ nhớ heap và các request đồng thời |
| PostgreSQL | 1 GiB | Shared buffers, connection và query |
| Redis | 256 MiB | Dữ liệu cache; có thể tăng theo dataset |
| Worker | 512 MiB | Job nền, đôi khi tăng đột biến |
| **Tổng service** | **2,25 GiB** | Chưa tính hệ điều hành, VM/Engine, file cache, build và tải tăng đột biến |

Đây là **ví dụ lập kế hoạch**, không phải mức tối thiểu chung cho PostgreSQL/Redis. Đo lại bằng tải thực và chừa headroom cho hệ điều hành, Docker, build, test runner và tăng đột biến. Nếu máy chỉ còn khoảng 1 GiB RAM khả dụng thì stack ví dụ này có rủi ro cao, dù từng container có thể chạy khi khởi động.

Trong Compose, có thể áp giới hạn bộ nhớ cho một service:

```yaml
services:
  api:
    image: nginx:alpine
    mem_limit: 256m
```

`mem_limit` là giới hạn trên của container, **không phải** một lượng RAM được cấp sẵn. Đặt quá thấp có thể gây OOM. Sau khi chạy, đối chiếu `docker stats` và log ứng dụng với giới hạn; không dùng bảng ước lượng để đặt cứng cho production.

Nếu container thoát bất thường, xem:

```bash
docker compose ps -a
docker compose logs --tail=100 api
```

Với một container cụ thể, `docker inspect --format '{{.State.OOMKilled}}' TEN_CONTAINER` có thể cho biết Docker ghi nhận container bị OOM kill hay không. Giá trị `false` không loại trừ mọi sự cố thiếu bộ nhớ ở host hoặc application-level allocation error.

## 5. Kiểm tra dung lượng đĩa và dữ liệu bền vững

### 5.1. Docker tiêu thụ đĩa ở đâu?

| Loại dữ liệu | Vì sao tăng dung lượng? | Điều cần bảo vệ |
|---|---|---|
| **Images/layers** | Mỗi image và các layer dùng chung chiếm chỗ; khi pull/build có dữ liệu nén, giải nén và tạm. | Giữ image cần cho dự án hoặc cho môi trường offline. |
| **Writable layer của container** | File ứng dụng ghi trực tiếp vào filesystem của container. | Dữ liệu không đặt trong volume có thể mất khi thay container. |
| **Build cache** | Docker/BuildKit lưu layer trung gian để build nhanh. | Xóa cache làm lần build sau tải/tính lại, cần thêm mạng/thời gian. |
| **Named volumes** | PostgreSQL, Redis hoặc service lưu dữ liệu bền vững qua lần tạo lại container. | **Không xóa volume** nếu chưa sao lưu và xác nhận dữ liệu có thể bỏ. |
| **Container logs** | Log ghi liên tục có thể làm tăng dung lượng. | Cần giám sát và cấu hình rotation phù hợp. |

Chạy:

```bash
docker system df
docker system df -v
docker volume ls
docker info --format '{{.DockerRootDir}}'
```

`docker system df` cho biết mức chiếm dụng **bên trong Docker** và phần có thể reclaim theo thống kê của Docker. Nó **không thay thế** việc kiểm tra host/partition còn trống bao nhiêu, đồng thời không đại diện đầy đủ cho mọi loại dữ liệu bind mount nằm ngoài vùng lưu trữ Docker.

**Linux/macOS (kiểm tra filesystem của thư mục hiện tại và home)**:

```bash
df -h .
df -h ~
```

**Linux (kiểm tra inode nếu vẫn lỗi dù đĩa còn byte)**:

```bash
df -i .
```

**Windows PowerShell**:

```powershell
Get-Volume |
  Select-Object DriveLetter, FileSystemLabel, SizeRemaining, Size
```

Trên Linux Engine, cần đối chiếu filesystem chứa `DockerRootDir` thực tế (thường là `/var/lib/docker`, có thể cấu hình khác). Trên Docker Desktop, Engine thường lưu dữ liệu trong **disk image/VM**: ổ đĩa host vẫn còn trống chưa chắc vùng lưu trữ Docker đã còn chỗ. Kiểm tra giao diện **Docker Desktop → Settings → Resources** (nếu có các tùy chọn tương ứng) cùng thông tin dung lượng của host.

### 5.2. Dự trù dung lượng cho pull, build và volume

Với một stack web + API + database, hãy tính:

```text
Chỗ trống cần thiết
  = image mới và các lớp image khi giải nén
  + build cache / container writable layer
  + dữ liệu database, index, WAL và log
  + dữ liệu test, dump, artifact
  + khoảng dự phòng cho tăng trưởng hoặc lần cập nhật tiếp theo
```

Chẳng hạn image tải về chỉ vài trăm MB không đồng nghĩa quá trình giải nén/build chỉ cần vài trăm MB. Một migration dữ liệu hoặc test suite có thể khiến PostgreSQL tăng đĩa nhanh hơn nhiều so với ứng dụng web. Hãy lấy kích thước thực tế của các image và dataset để đặt ngưỡng giám sát, tránh áp một con số tối thiểu chung cho mọi stack.

Nếu sử dụng volume:

```yaml
services:
  database:
    image: postgres:16
    volumes:
      - db_data:/var/lib/postgresql/data

volumes:
  db_data:
```

Đây là **trích đoạn minh họa volume**, chưa phải cấu hình PostgreSQL đầy đủ để chạy (chưa khai báo phương thức xác thực và khởi tạo cơ sở dữ liệu).

Named volume `db_data` sống qua thao tác thay thế container và qua `docker compose down` mặc định. **`docker compose down --volumes` hoặc `docker volume rm` có thể xóa dữ liệu**, vì vậy không dùng như bước “dọn dẹp cho nhanh” trên stack có database cần giữ.

Chỉ dọn tài nguyên xác định là không còn sử dụng. Trước khi dùng bất kỳ lệnh `prune` nào, xem kỹ phạm vi tác động và các tài nguyên đang chia sẻ giữa nhiều project; đặc biệt không tự động chạy `docker volume prune` trên máy dùng chung. Trên CI runner dùng riêng cho một job, có thể có chính sách dọn dẹp riêng sau khi job hoàn tất.

## 6. Kiểm tra kết nối đến container registry

### 6.1. Registry nằm ở đâu trong luồng Compose?

```text
compose.yaml (services: image: ...)
       |
       v
docker compose up / docker compose pull
       |
       v
Docker daemon ---> DNS / proxy / TLS / registry HTTPS
                        |
                        +-- Xác thực / quyền đọc repository
                        +-- Manifest đúng tag và kiến trúc CPU
                        +-- Tải các layer image
```

**Registry** là nơi lưu image, ví dụ Docker Hub hoặc registry riêng của tổ chức. Khi service có `image: nginx:alpine`, Docker cần image tương ứng trong cache hoặc tải từ registry tùy lệnh và chính sách pull. `docker compose config` chỉ chuẩn hóa/kiểm tra cấu hình; lệnh này **không đảm bảo** Docker Hub truy cập được.

Tách ba phép thử:

1. **DNS**: hostname registry có phân giải được không?
2. **HTTPS/TLS**: có thiết lập được kết nối đến endpoint hay không?
3. **Docker pull**: chính daemon có tải được image hợp lệ với quyền, tag và kiến trúc hiện tại không?

### 6.2. Kiểm tra DNS và HTTPS từ host

Với Docker Hub, dùng endpoint `registry-1.docker.io`:

**Windows — PowerShell**:

```powershell
Resolve-DnsName registry-1.docker.io
Test-NetConnection registry-1.docker.io -Port 443
curl.exe -I https://registry-1.docker.io/v2/
```

**Linux — Bash**:

```bash
getent ahosts registry-1.docker.io
curl -I https://registry-1.docker.io/v2/
```

**macOS — Terminal**:

```bash
dig +short registry-1.docker.io
curl -I https://registry-1.docker.io/v2/
```

Endpoint `/v2/` của Docker Hub thường trả **HTTP 401 Unauthorized** kèm header `WWW-Authenticate` khi bạn chưa cung cấp token. Đây là **phản hồi HTTP hợp lệ** chứng minh đường DNS/TCP/TLS đến endpoint đang hoạt động từ nơi chạy `curl`; 401 **không phải** chứng cứ mạng bị chặn. Ngược lại, DNS timeout, lỗi chứng chỉ hay kết nối TCP thất bại là dấu hiệu cần điều tra mạng/certificate/proxy.

**Giới hạn phép thử:** Network của **Docker daemon** có thể dùng proxy/DNS/certificate trust khác shell trên host, nhất là Docker Desktop, CI hoặc daemon từ xa. Quá trình pull từ Docker Hub còn có thể liên hệ dịch vụ cấp token và endpoint phân phối layer ngoài `registry-1.docker.io`. Do đó `curl` thành công **không đảm bảo** `docker pull` thành công.

### 6.3. Kiểm tra Docker daemon tải image thật

```bash
docker pull hello-world:latest
docker image inspect hello-world:latest
```

Nếu `docker pull` thành công, bạn đã kiểm tra thực tế khả năng kết nối registry và tải image đó tại thời điểm hiện tại. `docker image inspect` chỉ xác nhận image hiện có ở daemon, **không** thay thế kiểm tra kết nối online nếu image đã có sẵn cache.

Trong một dự án thật, kiểm tra tất cả image của stack:

```bash
docker compose config --images
docker compose pull
```

`docker compose config --images` liệt kê các image được cấu hình; `docker compose pull` cố tải image của các service có thể pull. Service có `build:` là trường hợp riêng: build có thể cần tải base image từ registry, và `docker compose pull` không thay thế kiểm tra `docker compose build`. Cần bảo đảm các image private có quyền truy cập và nền tảng CPU tương thích với runner.

### 6.4. Đăng nhập registry riêng và bảo vệ credentials

Với registry private, có thể cần:

```bash
docker login registry.example.internal
docker pull registry.example.internal/team/api:1.0.0
```

Đây là **tên miền và image minh họa**, chỉ thay bằng thông tin registry được cấp quyền. Với token trong automation, ưu tiên cơ chế đăng nhập an toàn như `docker login --password-stdin` qua secret store của CI và credential helper. Không ghi mật khẩu/token trong `compose.yaml`, commit vào `.env`, nhúng vào URL hay in ra log.

Đừng nhầm **Compose secrets** (dùng để cung cấp dữ liệu nhạy cảm cho *container khi chạy*) với **credentials đăng nhập registry** (cần cho *daemon/client trước khi kéo image*). Đây là hai giai đoạn và cơ chế khác nhau.

### 6.5. Phân loại lỗi registry

| Thông báo thường gặp | Nhóm nguyên nhân | Hướng xử lý |
|---|---|---|
| `lookup ... no such host` hoặc DNS timeout | DNS sai, mất mạng, VPN không phân giải được domain nội bộ | Kiểm tra DNS host/daemon, VPN, endpoint registry |
| `i/o timeout`, `connection refused` | Không tới được endpoint TCP, firewall, proxy, registry down | Kiểm tra port 443, proxy daemon, chính sách egress |
| `x509: certificate signed by unknown authority` | Daemon không tin CA của proxy/registry | Cài CA hợp lệ theo hướng dẫn dành cho Docker Engine/Desktop và chính sách tổ chức; **không tắt TLS verification tùy tiện** |
| `unauthorized: authentication required` | Chưa đăng nhập hoặc token hết hạn | Đăng nhập registry và xác nhận quyền đọc repository |
| `denied: requested access to the resource is denied` | Thiếu quyền/đường dẫn repository sai | Kiểm tra quyền pull và tên repository/tag |
| `manifest unknown` hoặc `not found` | Image/tag/digest không tồn tại | Kiểm tra chính xác tên, namespace, tag và digest |
| `no matching manifest for linux/arm64/...` | Image không có biến thể phù hợp kiến trúc CPU | Dùng image multi-platform hoặc bản đúng architecture; cân nhắc `platform` khi có hỗ trợ |
| `toomanyrequests` hoặc rate limit | Giới hạn registry, đặc biệt trên pipeline pull nhiều lần | Dùng xác thực, cache/mirror có quản trị, giới hạn pull lặp |
| `no space left on device` khi pull | Đĩa Docker hoặc filesystem đã đầy | Quay lại phần dung lượng đĩa; đây không nhất thiết là lỗi registry |

## 7. Thực hành preflight và chạy thử một service

Tạo thư mục riêng `compose-preflight-demo` và tệp `compose.yaml`:

```yaml
name: compose-preflight-demo

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:18080:80"
    mem_limit: 256m
```

Đây là bài thử có một service để kiểm tra **host port**, **khả năng tải image**, **bộ nhớ giới hạn**, **tạo container** và **phục vụ HTTP**. Nó không tạo volume dữ liệu lâu dài.

**Bước 1 — Kiểm tra nhanh trước khi chạy:**

```bash
docker version
docker compose config --quiet
docker info --format '{{.MemTotal}}'
docker system df
docker compose config --images
```

Ngoài ra, kiểm tra port `18080` bằng công cụ đúng hệ điều hành ở mục 3 và dung lượng host/Docker ở mục 5.

**Bước 2 — Thử tải image và khởi động:**

```bash
docker compose pull
docker compose up -d
docker compose ps
docker compose port web 80
```

Nếu daemon từ chối bind `18080`, đổi ánh xạ host thành `"127.0.0.1:18081:80"` trong file rồi chạy lại. Nếu pull thất bại, xử lý lỗi theo mục 6 **trước** khi đụng cấu hình ứng dụng.

**Bước 3 — Xác nhận HTTP:**

```bash
curl -I http://127.0.0.1:18080
```

Trên PowerShell dùng:

```powershell
curl.exe -I http://127.0.0.1:18080
```

Kỳ vọng trả `HTTP/1.1 200 OK` hoặc phản hồi HTTP thành công phù hợp từ Nginx. Nếu đã đổi sang `18081`, phải cập nhật địa chỉ kiểm tra. Trong lúc chạy, theo dõi:

```bash
docker stats --no-stream
docker compose logs --tail=50 web
```

**Bước 4 — Dọn đúng tài nguyên bài thử:**

```bash
docker compose down
```

Lệnh này dừng và xóa container/network thuộc project bài thử; image có thể vẫn nằm trong cache. Không thêm `--volumes` theo thói quen khi áp dụng quy trình vào stack có PostgreSQL/Redis cần giữ dữ liệu.

## 8. Quy trình xử lý lỗi theo thứ tự ưu tiên

```mermaid
flowchart TD
    A["Compose không khởi chạy đúng?"] --> B{"Docker daemon kết nối được?"}
    B -- "Không" --> B1["Sửa Docker Engine/Desktop, context hoặc quyền"]
    B -- "Có" --> C{"Pull image thành công?"}
    C -- "Không" --> C1["Kiểm tra DNS, proxy, TLS, auth, tag, disk"]
    C -- "Có" --> D{"Bind host port thành công?"}
    D -- "Không" --> D1["Kiểm tra tiến trình, port mapping và host IP"]
    D -- "Có" --> E{"Service duy trì running/healthy?"}
    E -- "Không" --> E1["Xem logs, RAM, OOM, disk và phụ thuộc"]
    E -- "Có" --> F["Kiểm tra truy cập và tích hợp giữa service"]
```

Ví dụ chẩn đoán theo triệu chứng:

- **`compose up` báo port 5432 bị chiếm:** Có thể PostgreSQL đang chạy trên host hoặc project Compose khác đã publish `5432:5432`. Nếu database chỉ phục vụ ứng dụng trong stack, **bỏ `ports`** khỏi database; các service vẫn dùng `database:5432`.
- **Web chạy được nhưng PostgreSQL restart liên tục:** Kiểm tra `docker compose logs database`, RAM, cấu hình quyền truy cập volume và dung lượng còn trống. Port không nhất thiết là nguyên nhân.
- **`docker compose config` đạt nhưng `compose up` thất bại ở `pull`:** YAML đã được chấp nhận nhưng image chưa tải được; kiểm tra tên image, quyền registry, mạng/proxy/TLS và đĩa Docker.
- **Máy host còn nhiều GB nhưng Docker báo hết chỗ:** Kiểm tra vùng disk image/VM của Docker Desktop, `DockerRootDir` hoặc inode; `docker system df` và `df -h` trả lời hai câu hỏi khác nhau.
- **`curl` trên host đến registry thành công nhưng `docker pull` timeout:** Đường mạng/certificate/proxy mà daemon sử dụng có thể khác host, hoặc daemon đang kết nối endpoint/context từ xa.

## 9. Checklist trước khi chạy stack nhiều container

- [ ] `docker version` hiển thị Client/Server; `docker compose version` hoạt động.
- [ ] Đã xác định các **host port** cần publish; không publish database/cache khi chỉ cần kết nối nội bộ.
- [ ] Đã kiểm tra process/container chiếm port; dùng `127.0.0.1` cho dịch vụ dev không cần truy cập từ bên ngoài.
- [ ] Docker daemon nhìn thấy RAM đủ cho tổng workload và có headroom; biết nơi xem `docker stats` và dấu hiệu OOM.
- [ ] Host filesystem và vùng lưu trữ Docker còn đủ cho image, build cache, logs và dữ liệu tăng trưởng.
- [ ] Đã xác định volume nào cần bảo vệ/sao lưu; không dùng lệnh xóa volume trong cleanup mặc định.
- [ ] DNS/HTTPS tới registry hoạt động; `docker pull` hoặc `docker compose pull` thành công với image thực tế.
- [ ] Quyền registry, tag và kiến trúc CPU phù hợp; credentials không nằm trong Git hay log.
- [ ] `docker compose config --quiet` thành công và đã biết nơi đọc `compose ps`/`compose logs` khi khởi động lỗi.

**Câu hỏi tự kiểm tra**

1. Hai service có thể cùng lắng nghe port `80` trong container không? Khi nào phát sinh xung đột trên host?
2. Vì sao `docker info` báo tổng RAM lớn không có nghĩa stack Compose sẽ đủ bộ nhớ?
3. `docker system df` khác gì `df -h` trên máy Linux chạy Engine?
4. Tại sao `curl -I https://registry-1.docker.io/v2/` nhận HTTP `401` có thể là tín hiệu tốt?
5. Bạn có nên chạy `docker compose down --volumes` để sửa lỗi thiếu đĩa trên môi trường có database cần giữ không?

## Tài liệu tham khảo

- [Compose file reference — Services, ports, mem_limit](https://docs.docker.com/reference/compose-file/services/)
- [Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Compose CLI — pull](https://docs.docker.com/reference/cli/docker/compose/pull/)
- [Docker Engine — Container networking](https://docs.docker.com/engine/network/)
- [Docker Engine — Resource constraints](https://docs.docker.com/engine/containers/resource_constraints/)
- [Docker Engine — Prune unused objects](https://docs.docker.com/engine/manage-resources/pruning/)
- [Docker Engine — Registry authentication](https://docs.docker.com/reference/cli/docker/login/)
- [Docker Hub — Usage and limits](https://docs.docker.com/docker-hub/usage/)

**Ghi nhớ:** Bốn kiểm tra preflight là **cổng → RAM → dung lượng đĩa → registry**, nhưng khi thực tế gặp lỗi hãy dựa vào triệu chứng để ưu tiên nhánh chẩn đoán phù hợp. Sẵn sàng về tài nguyên và image là điều kiện cần để bước tiếp theo tập trung vào healthcheck, phụ thuộc service, biến môi trường, secrets và dữ liệu bền vững của stack Compose.
