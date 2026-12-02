# Phân biệt cổng ứng dụng trong container với cổng công bố trên host

## 1. Một ứng dụng, hai con số cổng — vì sao?

Giả sử ứng dụng HTTP chạy **bên trong container** và lắng nghe cổng `80`. Người dùng mở trình duyệt trên máy phát triển tại `http://127.0.0.1:8080` để truy cập ứng dụng. Hai số `80` và `8080` cùng liên quan đến một request nhưng có vai trò khác nhau:

- **Cổng container (container port):** cổng mà **tiến trình ứng dụng thực sự lắng nghe** trong không gian mạng của container, ví dụ `80/tcp`.
- **Cổng được công bố trên host (published/host port):** cổng mà Docker Engine thiết lập ở **máy chủ chạy Docker** để chuyển lưu lượng từ bên ngoài network container tới cổng ứng dụng, ví dụ `8080/tcp`.
- **Ánh xạ cổng (port mapping/publishing):** mối quan hệ giữa địa chỉ/cổng host và cổng container, được khai báo bằng `ports` trong một service Docker Compose.

Trong chương **Cổng và truy cập** của module **DEVOPS_DOCKER_COMPOSE**, bài học giúp bạn đọc đúng ánh xạ cổng, quyết định khi nào cần publish, xác minh đường truy cập từ host và giữa các service, và xử lý lỗi kết nối trong stack phát triển/kiểm thử tích hợp có network, volume, biến môi trường, healthcheck và secrets.

Ví dụ ngắn nhất:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Đọc từ trái sang phải: **địa chỉ host `127.0.0.1`, cổng host `8080` → cổng TCP `80` của container `web`**. Khi cần nói chuyện với Nginx qua **mạng nội bộ Compose**, container khác thường gọi `http://web:80`, **không phải** `http://web:8080`.

> **Quy tắc ghi nhớ:** tiến trình bên trong container không “nghe ở cổng 8080” chỉ vì người dùng truy cập cổng 8080 trên host. Cổng 8080 là điểm vào do Docker công bố, còn ứng dụng vẫn nghe cổng 80.

## 2. Đường đi của một kết nối

```mermaid
flowchart LR
    Browser["Trình duyệt/curl trên host<br/>127.0.0.1:8080"]
    Host["Docker host:8080<br/>port publishing"]
    Web["Container web<br/>Nginx lắng nghe :80"]
    Probe["Container probe<br/>HTTP client"]
    Cache["Container cache<br/>Redis lắng nghe :6379"]
    Browser -->|"TCP tới host port"| Host
    Host -->|"Chuyển tới container port 80"| Web
    Probe -->|"http://web:80 trên network"| Web
    Probe -->|"cache:6379 trên network"| Cache
```

Có **hai đường đi độc lập về mặt địa chỉ**:

1. **Từ host/bên ngoài network Compose:** client kết nối tới `HOST_IP:HOST_PORT`, ví dụ `127.0.0.1:8080`. Cơ chế publish của Docker chuyển tới `web:80`.
2. **Giữa các service trên cùng network Docker:** client kết nối trực tiếp tới **tên service và cổng container**, ví dụ `web:80` hoặc `cache:6379`. Đường đi này thông thường **không cần `ports`**.

Các ví dụ đều giả định Docker Compose dùng bridge network mặc định hoặc user-defined bridge và Docker Engine hoạt động bình thường. Những network driver, firewall và chính sách routing đặc biệt có thể thay đổi khả năng truy cập.

### Bảng phân biệt nhanh

| Đặc điểm | Cổng container | Cổng host được publish |
|---|---|---|
| Thuộc về | Tiến trình và network namespace của container | Địa chỉ giao diện mạng trên máy chạy Docker Engine |
| Ví dụ | Nginx `80/tcp`; PostgreSQL `5432/tcp` | `8080/tcp`, `15432/tcp` |
| Ai thường dùng? | Service khác trong cùng Docker network | Trình duyệt, công cụ trên host hoặc client ngoài host khi được phép |
| Có phải khai báo `ports` không? | Không; ứng dụng vẫn có thể lắng nghe | Có, với mô hình bridge thông thường nếu muốn Docker publish |
| Có tự đổi cổng app không? | Được quyết định bởi cấu hình ứng dụng | Không, chỉ tạo ánh xạ tới cổng ứng dụng |
| Có thể giống số nhau không? | Có | Có; ví dụ `"80:80"` |
| Có thể khác số nhau không? | Có | Có; ví dụ `"8080:80"` |
| Phạm vi xung đột | Trong network namespace tương ứng | Trong cùng host/IP/protocol; các project Compose có thể tranh cổng |

Một host port có thể là số bất kỳ phù hợp với quyền và cấu hình hệ thống, miễn nó không xung đột với port khác trên cùng địa chỉ/giao thức. **Không cần** host port trùng container port.

## 3. Cách khai báo ports trong compose.yaml

### 3.1. Cú pháp ngắn: HOST_PORT:CONTAINER_PORT

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "8080:80"
```

Ý nghĩa:

- `80`: cổng TCP Nginx lắng nghe trong container.
- `8080`: cổng host được publish.
- Không ghi host IP thường có nghĩa publish trên **các interface được Docker cấu hình mặc định**, thường bao gồm `0.0.0.0`; khả năng IPv6 phụ thuộc host và Docker networking.
- Không ghi protocol thì mặc định là **TCP**.

Để giới hạn vào loopback host khi thực hành cục bộ:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Địa chỉ `127.0.0.1` ở đầu mapping là **IP bind trên host Docker**, không phải IP mà Nginx phải lắng nghe **bên trong container**.

Một dạng khai báo chỉ có cổng container:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "80"
```

Với dạng này, Docker có thể chọn **host port khả dụng tự động** để publish tới container port 80. Khi đó đừng mặc định host port sẽ là 80 hoặc 8080; hãy kiểm tra bằng `docker compose port web 80` hoặc `docker compose ps` sau khi khởi động.

### 3.2. Cú pháp dài để tách rõ từng thuộc tính

Tương đương ánh xạ loopback `127.0.0.1:8080:80/tcp`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: "127.0.0.1"
        protocol: tcp
```

| Trường | Vai trò |
|---|---|
| `target` | Cổng đích **trong container**. |
| `published` | Cổng mà host **công bố**. |
| `host_ip` | Địa chỉ IP của host để bind cổng được publish. |
| `protocol` | `tcp` hoặc `udp` theo cách ứng dụng giao tiếp. |

Dạng dài hữu ích khi số lượng cổng lớn hoặc khi người học muốn tránh đọc nhầm vị trí các con số. `published` được viết dạng chuỗi để tránh YAML tự suy ra kiểu và phù hợp cú pháp Compose Specification.

### 3.3. TCP và UDP là hai loại socket khác nhau

```yaml
services:
  dns:
    image: your-dns-image:approved
    ports:
      - "127.0.0.1:1053:53/udp"
      - "127.0.0.1:1053:53/tcp"
```

Đây là **mẫu minh họa**: image `your-dns-image:approved` phải được cung cấp và ứng dụng phải thực sự lắng nghe cả TCP/UDP ở cổng 53. DNS có thể dùng cả hai giao thức; một mapping TCP **không tự publish UDP**, và ngược lại.

Khi chẩn đoán xung đột, cần so sánh đủ **IP host + port host + protocol**, không chỉ nhìn số port.

### 3.4. Nội suy port theo môi trường

Trong development hoặc CI, có thể muốn thay host port theo từng instance:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_HOST_PORT:-8080}:80"
```

Giá trị `WEB_HOST_PORT` cung cấp qua shell hoặc tệp môi trường dùng cho **nội suy Compose**. Ví dụ `WEB_HOST_PORT=8081` đổi **host port** sang 8081, nhưng Nginx trong container vẫn lắng nghe **cổng 80**.

Không nên đặt:

```yaml
ports:
  - "127.0.0.1:8080:${WEB_HOST_PORT:-8080}"
```

nếu mục đích chỉ là đổi host port. Cách này lại thay **container port đích**, có thể trỏ tới cổng mà ứng dụng không lắng nghe.

## 4. ports, expose và Dockerfile EXPOSE khác nhau

Ba cách viết sau nhìn giống nhau nhưng **không tương đương**.

### 4.1. `ports`: publish từ Docker host vào container

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Docker Engine tạo đường vào từ host loopback cổng 8080 tới container cổng 80. Đây là lựa chọn cần thiết khi trình duyệt hoặc công cụ trên host muốn truy cập một service trong bridge network mà không dùng cơ chế truy cập đặc biệt khác.

### 4.2. `expose`: mô tả cổng nội bộ, không publish host

```yaml
services:
  api:
    image: your-api-image:dev
    expose:
      - "8000"
```

`expose` chỉ cho biết các cổng mà service có thể cung cấp trong mạng container; nó **không tạo host port mapping**. Thậm chí một service trên cùng user-defined Docker network có thể truy cập cổng ứng dụng **mà không có `expose`**, miễn ứng dụng đang nghe trên địa chỉ thích hợp và chính sách mạng cho phép.

Vì vậy `expose` **không phải firewall**, cũng không phải cơ chế bảo mật chặn các cổng khác giữa container trên cùng network.

### 4.3. `EXPOSE` trong Dockerfile: metadata của image

```dockerfile
FROM nginx:stable-alpine
EXPOSE 80
```

Chỉ thị `EXPOSE 80` mô tả cổng dự kiến của image và có thể được công cụ sử dụng như metadata. Nó **không tự mở host port** khi Compose chạy container. Muốn client từ host truy cập, cần `ports` phù hợp (hoặc cơ chế khác do môi trường quản lý).

| Khai báo | Nằm ở đâu? | Có tự publish host port? |
|---|---|---|
| `ports: ["8080:80"]` | Compose service | **Có**, khi container được tạo/chạy theo cấu hình. |
| `expose: ["80"]` | Compose service | **Không**. |
| `EXPOSE 80` | Dockerfile/image metadata | **Không**. |
| Ứng dụng `listen(80)` | Tiến trình trong container | **Không**; chỉ tạo socket lắng nghe bên trong network namespace. |

Điều cần kiểm chứng là **ứng dụng thật sự đang lắng nghe**, không chỉ xem `EXPOSE` hoặc `expose` đã khai báo.

## 5. Hai địa chỉ 127.0.0.1 không có cùng ý nghĩa

Đây là nguyên nhân phổ biến khiến ánh xạ cổng nhìn đúng nhưng request vẫn thất bại.

### 5.1. Ứng dụng bind bên trong container

Một ứng dụng có thể lắng nghe:

- `0.0.0.0:8000` **trong container**: nhận kết nối đến cổng 8000 qua các interface IPv4 của container, bao gồm interface do Docker network cung cấp.
- `127.0.0.1:8000` **trong container**: chỉ nhận kết nối đi tới loopback **của container đó**.

Nếu ứng dụng chỉ bind `127.0.0.1:8000` ở trong container, mapping `8080:8000` từ host thường **không làm ứng dụng nhận được request** qua interface mạng của container. Docker publish port chuyển tới địa chỉ network của container, không thể biến một socket chỉ nghe trên loopback container thành socket nghe trên interface container.

Ví dụ Python HTTP server phù hợp với Compose bridge network:

```yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:8080:8000"
```

Ở đây có **hai quyết định độc lập**:

1. `--bind 0.0.0.0`: server chấp nhận kết nối qua giao diện container.
2. `127.0.0.1:8080:8000`: Docker chỉ publish tới **loopback của host** ở cổng 8080.

### 5.2. Host bind IP quyết định phạm vi công bố

| Cấu hình `ports` | Ý định truy cập |
|---|---|
| `"127.0.0.1:8080:80"` | Giới hạn trên loopback của **Docker host**, thường dành cho dev cục bộ. |
| `"8080:80"` | Publish trên các interface host theo mặc định của Docker; có thể truy cập từ mạng ngoài nếu routing/firewall cho phép. |
| `"0.0.0.0:8080:80"` | Yêu cầu bind trên mọi địa chỉ IPv4 host phù hợp; cần đánh giá bề mặt truy cập. |
| `"192.0.2.10:8080:80"` | Minh họa ý định bind vào một IP host cụ thể; IP phải thực sự khả dụng trên host. |

Địa chỉ `192.0.2.10` là IP dành cho tài liệu, **không phải địa chỉ có thể dùng ngay** trong máy thực hành.

**Lưu ý bảo mật:** publish cổng lên mọi interface có thể làm API/DB vô tình được truy cập từ mạng không mong muốn nếu host và firewall cho phép. Với môi trường dev, ưu tiên loopback khi chỉ cần truy cập từ máy host. Việc giới hạn loopback vẫn cần được kiểm chứng theo phiên bản Engine, Docker Desktop, routing và chính sách mạng; không dùng port binding làm lớp kiểm soát truy cập duy nhất.

## 6. Các service gọi nhau bằng tên service và cổng container

Docker Compose thường tạo **default network** của project nếu không khai báo network tường minh. Service thuộc cùng network có thể phân giải tên nhau qua DNS của Docker, ví dụ `web` và `cache`.

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"

  cache:
    image: redis:7.4-alpine
```

Cả hai service trên cùng default network có thể liên lạc qua tên service và **cổng container thực tế**:

- Từ container khác tới Nginx: `http://web:80`.
- Từ container khác tới Redis: `cache:6379`.
- Từ host tới Nginx: `http://127.0.0.1:8080`.
- Từ host tới Redis: **không có port mapping** trong ví dụ; `localhost:6379` trên host không tự trỏ vào Redis container.

### 6.1. localhost trong container là chính container đó

Nếu một container `api` được cấu hình:

```yaml
services:
  api:
    image: your-api-image:dev
    environment:
      DB_HOST: localhost
      DB_PORT: "5432"
```

thì `localhost:5432` chỉ tới **network namespace của container api**, không phải container PostgreSQL bên cạnh. Nếu database ở service `db` trên cùng network, thông thường cần:

```yaml
environment:
  DB_HOST: db
  DB_PORT: "5432"
```

Dấu `DB_PORT` trong cấu hình ứng dụng phải là **cổng bên trong database container**. Dù người vận hành publish database ra host tại `15432:5432`, API trên cùng network vẫn nên gọi `db:5432`, không gọi `db:15432`.

### 6.2. Cùng project chưa chắc cùng network

```yaml
services:
  public_web:
    image: nginx:stable-alpine
    networks:
      - frontend

  db:
    image: postgres:17-alpine
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
```

Hai container ở hai network riêng sẽ **không mặc nhiên nhìn thấy nhau qua tên service**. Muốn `public_web` kết nối database, cần có network chung hoặc một kiến trúc gateway phù hợp. Việc có chung Compose project không vượt qua ranh giới kết nối của Docker network.

Chính vì thế việc không publish cổng database, kết hợp network riêng và phân quyền phù hợp, thường an toàn hơn việc cho mọi service truy cập trực tiếp database từ host.

## 7. Lab thực hành: Nginx, Redis và một container kiểm tra

Lab này minh họa **hai đường truy cập trên cùng stack** mà không cần viết mã ứng dụng:

- Nginx lắng nghe **80 trong container**; Docker publish **8080 trên loopback host**.
- Redis lắng nghe **6379 trong container**; **không publish** ra host.
- `probe` chạy Python trong cùng Docker network để gọi `web:80` và kiểm tra kết nối `cache:6379` trực tiếp.
- Redis dùng named volume và healthcheck để thực hành stack có dữ liệu bền vững và readiness cơ bản.

### 7.1. Tạo compose.yaml

Trong một thư mục thực hành riêng (ví dụ `ports-lab`), tạo:

```yaml
name: ports-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:${WEB_HOST_PORT:-8080}:80"
    networks:
      - appnet

  cache:
    image: redis:7.4-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    networks:
      - appnet
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  probe:
    image: python:3.12-alpine
    command: ["sleep", "3600"]
    networks:
      - appnet
    depends_on:
      web:
        condition: service_started
      cache:
        condition: service_healthy

networks:
  appnet: {}

volumes:
  cache_data: {}
```

Đọc kỹ:

| Thành phần | Cổng bên trong | Cổng host đã publish? | Cách truy cập |
|---|---|---|---|
| `web` | `80/tcp` | `127.0.0.1:8080` theo mặc định của biến | Host: `http://127.0.0.1:8080`; probe: `http://web:80` |
| `cache` | `6379/tcp` | **Không** | Probe: `cache:6379` |
| `probe` | Không cần lắng nghe cổng | **Không** | Dùng `docker compose exec probe ...` để chạy client |

`appnet` là một user-defined bridge network của project; Docker DNS cho phép `probe` phân giải tên `web` và `cache`. `cache_data` giữ dữ liệu Redis khi container được tạo lại. `depends_on` giúp probe đợi Redis healthy khi khởi tạo, nhưng **không bảo đảm Redis luôn khỏe sau đó**; ứng dụng thật vẫn cần retry/timeout.

Lệnh server Redis trong ví dụ dùng append-only mode để minh họa lưu dữ liệu; đây không phải cấu hình backup hoặc durability production hoàn chỉnh. Không cần secret cho lab này vì không cấu hình authentication Redis và network lab chỉ nhằm thực hành trên host phát triển. **Không publish Redis ra ngoài** hoặc dùng cấu hình này làm dịch vụ production không được bảo vệ.

### 7.2. Xác minh cấu hình và Engine đích

Đứng trong thư mục `ports-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose up -d
docker compose ps
```

`docker compose config --quiet` kiểm tra Compose model trước khi tạo container; nó không xác nhận rằng port còn trống hoặc server đang lắng nghe. `docker compose up -d` mới yêu cầu Docker Engine tạo network, volume, container và publish cổng.

Để xem port mapping của Nginx sau khi khởi động:

```bash
docker compose port web 80
```

Kết quả dự kiến theo cấu hình mặc định có dạng:

```text
127.0.0.1:8080
```

Đây là **địa chỉ/cổng host**, không phải địa chỉ cổng mà Nginx đang bind trong container. Có thể dùng thêm `docker compose ps` để xem cột ports; cách hiển thị phụ thuộc phiên bản Compose.

### 7.3. Truy cập từ máy Docker host

Trên máy chạy **Docker Engine cục bộ**:

```bash
curl -I http://127.0.0.1:8080/
```

Kết quả mong đợi có mã `HTTP/1.1 200 OK` hoặc một phản hồi HTTP thành công tương ứng của trang mặc định Nginx.

Nếu dùng Windows PowerShell, `curl` có thể là alias của `Invoke-WebRequest`; thay bằng:

```powershell
(Invoke-WebRequest -Method Head -Uri 'http://127.0.0.1:8080/').StatusCode
```

Dù truy cập từ host qua `8080`, trong container Nginx vẫn lắng nghe `80`.

### 7.4. Truy cập từ container khác, không qua host port

Chạy HTTP client Python trong service `probe`:

```bash
docker compose exec probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:80/', timeout=5).status)"
```

Đầu ra dự kiến:

```text
200
```

Câu lệnh dùng **`web:80`**, vì `probe` và `web` chia sẻ network `appnet`. Nếu thử `http://web:8080`, bạn đang hỏi Nginx có lắng nghe **8080 trong container** hay không; ứng dụng mặc định của ví dụ không có socket đó, nên sẽ thất bại.

Kiểm tra khả năng mở kết nối tới Redis:

```bash
docker compose exec probe python -c "import socket; socket.create_connection(('cache', 6379), timeout=3).close(); print('redis port reachable')"
```

Đầu ra dự kiến:

```text
redis port reachable
```

Không cần `ports: ["6379:6379"]` cho Redis; `probe` kết nối qua network nội bộ tới `cache:6379`. Câu lệnh chỉ kiểm chứng TCP connect, **không xác thực ứng dụng Redis**. Kiểm tra Redis phản hồi:

```bash
docker compose exec cache redis-cli ping
```

Đầu ra dự kiến:

```text
PONG
```

### 7.5. Chứng minh expose không phải điều kiện để liên lạc

Trong ví dụ, cả `cache` và `web` đều không cần khai báo `expose` để `probe` kết nối. Chúng vẫn trao đổi được vì:

1. Ứng dụng thật sự lắng nghe cổng container.
2. Các container cùng tham gia network `appnet`.
3. Network/routing/firewall không ngăn kết nối.

Bạn có thể thêm `expose: ["6379"]` cho Redis để **mô tả cổng nội bộ**, nhưng điều đó không làm Redis tự xuất hiện trên `localhost:6379` của host và cũng không làm tăng quyền truy cập theo kiểu “mở khóa” riêng cho probe.

### 7.6. Thay host port mà không thay container port

Tệp Compose dùng:

```yaml
ports:
  - "127.0.0.1:${WEB_HOST_PORT:-8080}:80"
```

Để chọn cổng 8081 trên Bash/Zsh, có thể chạy (khi không có ứng dụng khác chiếm cổng):

```bash
WEB_HOST_PORT=8081 docker compose up -d
docker compose port web 80
```

Nếu muốn những lệnh sau nhất quán cùng cấu hình, giữ biến trong shell:

```bash
export WEB_HOST_PORT=8081
docker compose up -d
docker compose port web 80
```

Trên PowerShell, đặt biến môi trường cho phiên terminal:

```powershell
$env:WEB_HOST_PORT = "8081"
docker compose up -d
docker compose port web 80
```

Host port có thể chuyển thành `8081`, nhưng **container port vẫn là `80`**, và từ probe vẫn gọi `http://web:80`. Compose có thể tạo lại container `web` khi thay đổi mapping; tránh đổi cổng giữa lúc có người dùng thật mà không có kế hoạch gián đoạn.

Trong ví dụ, dùng `docker compose up -d` áp dụng model và kiểm tra lại với `docker compose port web 80`. Không tự diễn giải cổng dựa trên tên project hoặc tên container.

### 7.7. Dọn lab có ý thức về dữ liệu

Từ đúng Engine và project:

```bash
docker compose down
```

`down` thường dừng và xóa container cùng network do project quản lý nhưng **giữ named volume** `cache_data`. Chỉ khi bạn chủ ý xóa dữ liệu của lab:

```bash
docker compose down -v
```

`down -v` có thể xóa named volume và dữ liệu trong đó. **Không dùng `-v` như một cách chữa lỗi port binding** trên database/volume chứa dữ liệu thật.

## 8. Remote Docker Engine: host là máy nào?

Giả sử CLI trên laptop điều khiển Docker Engine bằng context `staging`:

```bash
docker --context staging compose ps
docker --context staging compose port web 80
```

Khi cấu hình publish `"127.0.0.1:8080:80"`, `127.0.0.1` nói tới **loopback của Docker host chạy Engine staging**, **không phải** loopback laptop nơi bạn gõ lệnh.

Do đó:

- Trên laptop, mở `http://127.0.0.1:8080` có thể thất bại dù container ở staging vẫn healthy.
- Nếu bind loopback của staging, người dùng từ xa thường không kết nối trực tiếp tới host port đó.
- Muốn truy cập từ laptop cần cơ chế được phép, chẳng hạn SSH tunnel hoặc proxy/gateway, cùng chính sách mạng/firewall phù hợp.
- Không tự sửa thành `"0.0.0.0:8080:80"` chỉ để “cho chạy được”, vì hành vi này có thể mở truy cập rộng hơn dự kiến.

Với Docker Desktop, Engine có thể nằm trong một VM nhưng Docker Desktop hỗ trợ chuyển tiếp host port. Dù vậy **mô hình khái niệm vẫn là host port → container port**; đường đi thực tế phụ thuộc Desktop, hệ điều hành và cấu hình networking.

## 9. Xung đột cổng giữa nhiều Compose project

Hai project khác nhau có thể đều có service `web` nghe `80` trong container:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Nếu cả hai chạy trên **cùng Docker Engine** và cùng muốn bind `127.0.0.1:8080/tcp`, project thứ hai thường báo lỗi kiểu:

```text
Bind for 127.0.0.1:8080 failed: port is already allocated
```

Tên project khác nhau giúp nhóm container/network/volume, **không tạo hai không gian host port độc lập**.

Cách xử lý:

1. Dùng `docker compose ps` và `docker ps` để xem container nào đang có mapping; nếu cần dùng công cụ của host để xác định tiến trình đang giữ cổng.
2. Nếu muốn hai phiên bản cùng chạy, chọn **host port khác nhau**, ví dụ 8080 và 8081, còn container port đều giữ 80.
3. Chỉ dừng/xóa container đang chiếm cổng khi đã xác minh nó thuộc đúng project và bạn có quyền thao tác.
4. Không xóa network/volume hoặc dùng `down -v` để giải quyết port conflict.

Đối với CI chạy song song, nên dùng project name riêng mỗi job, tránh publish cổng không cần thiết và dùng giao tiếp nội bộ qua service DNS. Nếu bắt buộc truy cập từ host, quản lý host port riêng cho từng job hoặc chọn cổng động phù hợp.

## 10. Chẩn đoán theo vị trí client và server

Một cách hiệu quả là **kiểm tra lần lượt từ trong container ra host**, thay vì thay cấu hình port ngay khi thấy lỗi.

### 10.1. Quy trình chẩn đoán

```mermaid
flowchart TD
    A["Client không kết nối được"]
    B{"Client ở đâu?"}
    C["Trong Docker network<br/>dùng service_name:container_port"]
    D["Trên host/bên ngoài<br/>dùng HOST_IP:HOST_PORT"]
    E["Kiểm tra server đang listen<br/>và đúng bind address trong container"]
    F["Kiểm tra networks/DNS<br/>của các service"]
    G["Kiểm tra ports mapping,<br/>host IP, port conflict"]
    H["Kiểm tra firewall, context,<br/>remote host/routing"]
    I["Đối chiếu logs, healthcheck<br/>và quyền truy cập ứng dụng"]
    A --> B
    B -->|"Container"| C --> E --> F --> I
    B -->|"Host/external"| D --> E --> G --> H --> I
```

Chọn đúng **vị trí client** là chìa khóa. Một request từ container `api` đến `localhost:5432` là một vấn đề khác với request từ laptop đến `localhost:15432`.

### 10.2. Các lệnh quan sát hữu ích

```bash
docker compose config --quiet
docker compose ps
docker compose port web 80
docker compose logs --tail=100 web
docker compose exec web sh -c 'wget -qO- http://127.0.0.1:80/ | head -n 3'
```

Lệnh cuối giả định image `nginx:stable-alpine` có BusyBox `sh`, `wget` và `head`. Với image distroless, không có shell hoặc công cụ, cần dùng cơ chế debug khác thay vì kết luận port bị lỗi.

Có thể kiểm tra từ container cùng network bằng lệnh của `probe` trong lab:

```bash
docker compose exec probe python -c "import urllib.request; print(urllib.request.urlopen('http://web:80/', timeout=5).status)"
```

Nếu từ `probe` truy cập được `web:80` nhưng từ host `127.0.0.1:8080` thất bại, tập trung vào **publish/bind host port, context hoặc host firewall**, không vội sửa cấu hình server.

### 10.3. Bảng lỗi thực tế

| Hiện tượng | Giả thuyết đầu tiên | Cách kiểm tra/khắc phục |
|---|---|---|
| Host `localhost:8080` không kết nối | Không khai báo `ports` hoặc mapping sai host/container port | `docker compose ps`, `docker compose port web 80`, kiểm tra `ports`. |
| Trong container `web:8080` lỗi nhưng `web:80` thành công | Nhầm host port với container port | Dùng cổng ứng dụng `80` khi gọi qua Docker network. |
| `ports: "8080:8000"` đúng nhưng app không nhận request | App chỉ listen `127.0.0.1:8000` bên trong container | Cho app listen interface container, thường `0.0.0.0:8000`. |
| Host port báo `address already in use` | Port host đã có process/container khác bind | Chọn host port khác hoặc dừng đúng service sau khi xác minh. |
| Host cục bộ truy cập được nhưng máy khác không | Bind `127.0.0.1` hoặc firewall/routing | Xác định nhu cầu truy cập; dùng gateway/firewall/ràng buộc phù hợp, không mở bừa. |
| CLI điều khiển remote Engine, laptop `localhost:8080` thất bại | Host port nằm ở **remote Engine host** | Xem context/`docker info`; dùng tunnel/gateway được phép. |
| `api` không kết nối được `db:5432` | Khác network, DB chưa listen/healthy, DNS hoặc auth | Kiểm tra `networks`, `ps`, `logs db` và ứng dụng. |
| `api` dùng `localhost:5432` và kết nối bị từ chối | Localhost thuộc container `api`, không phải service `db` | Đổi thành `db:5432` trên network chung. |
| `expose: ["6379"]` rồi host vẫn không truy cập Redis | `expose` không publish host port | Chỉ publish nếu thật sự cần; thường nên giữ Redis nội bộ. |
| Container healthy nhưng HTTP báo 401/403 | Ứng dụng có logic auth/quyền truy cập | Port có thể hoạt động; chuyển sang chẩn đoán ứng dụng/auth. |
| Có phản hồi HTTP nhưng sai service | Host port được bind tới container khác hoặc reverse proxy | Đối chiếu `docker compose port`, mapping và định tuyến proxy. |

Một healthcheck thành công **không chứng minh client ngoài host truy cập được**: healthcheck có thể chỉ gọi loopback container, trong khi port mapping/firewall khác nhau. Ngược lại, việc publish cổng thành công cũng không bảo đảm endpoint nghiệp vụ healthy.

## 11. Những chi tiết nâng cao cần biết

### 11.1. docker compose run khác up ở hành vi publish

Với service có `ports: ["127.0.0.1:8080:80"]`:

```bash
docker compose up -d web
```

thường áp dụng port mapping trong định nghĩa service. Nhưng:

```bash
docker compose run --rm web nginx -v
```

tạo container one-off **không publish service ports theo mặc định**. Khi thật sự muốn container one-off dùng mapping trong service, có thể sử dụng:

```bash
docker compose run --rm --service-ports web
```

Chú ý host port 8080 phải còn trống; nếu service web dài hạn đã chạy và giữ cổng này, one-off có thể gặp **port conflict**. Không cần `--service-ports` khi chỉ chạy test, migration hoặc shell không phục vụ client từ host.

### 11.2. network_mode: host là trường hợp đặc biệt

Một service dùng `network_mode: host` có cách vận hành network khác bridge network. Trong cấu hình Compose, **không kết hợp `network_mode: host` với `ports`**; cấu hình đó không phù hợp vì host networking không cần NAT/publish theo cơ chế bridge và Compose có thể báo lỗi.

Host network mode giảm ranh giới network namespace thông thường, phụ thuộc nền tảng và có rủi ro xung đột trực tiếp với socket trên host. Bài lab nên sử dụng bridge network như ví dụ, trừ khi có yêu cầu hệ thống rõ ràng.

### 11.3. Chọn tên service thay vì IP container

IP nội bộ của container có thể đổi sau khi `up` tạo lại service. Trong một user-defined network, tên service như `web` và `cache` là cách tham chiếu ổn định hơn với mô hình Compose. Tránh cấu hình API trỏ tới IP container lấy thủ công nếu không có nhu cầu đặc biệt.

### 11.4. Không mở cổng database chỉ vì API cần dùng DB

Trong ứng dụng API + PostgreSQL:

```yaml
services:
  api:
    image: your-api-image:dev
    environment:
      DB_HOST: db
      DB_PORT: "5432"

  db:
    image: postgres:17-alpine
    volumes:
      - db_data:/var/lib/postgresql/data
    # Không cần ports: để API kết nối qua default network.

volumes:
  db_data: {}
```

Đây là cấu trúc **minh họa**, chưa chạy được nếu image API chưa có và PostgreSQL chưa được cấu hình khởi tạo/secret. Ý chính: API kết nối `db:5432` trên network nội bộ, không yêu cầu DB publish `5432` ra host.

Nếu cần quản trị DB từ máy dev, cân nhắc tạm thời publish trên loopback với quyền truy cập thích hợp, hoặc sử dụng tunnel/công cụ quản trị được phê duyệt. Không để DB mở ra toàn bộ interface host một cách mặc định.

## 12. Checklist triển khai an toàn

Trước khi chạy `docker compose up -d`:

1. **Xác định cổng tiến trình:** ứng dụng thực sự listen ở cổng nào, với protocol TCP/UDP gì?
2. **Kiểm tra bind trong container:** app listen `0.0.0.0`/interface phù hợp hay chỉ `127.0.0.1` container?
3. **Phân loại client:** request đến từ container cùng network, Docker host, mạng LAN hay Internet?
4. **Chỉ publish khi cần:** service-to-service có thể dùng DNS và container port mà không cần host port.
5. **Nếu publish, chọn đúng HOST_IP:HOST_PORT:CONTAINER_PORT** và tránh host port collision giữa các project.
6. **Giới hạn phạm vi truy cập:** dev nên ưu tiên loopback nếu chỉ cần host local; môi trường triển khai cần gateway, firewall và auth riêng.
7. **Kiểm tra Engine/context:** cùng `localhost` nhưng trên laptop và remote Engine có ý nghĩa khác nhau.
8. **Xác minh sau deploy:** dùng `docker compose ps`, `docker compose port`, HTTP client từ host và từ container khác.
9. **Đối chiếu healthcheck, network và secrets:** trạng thái healthy hay quyền DB thuộc các lớp khác với port publishing.
10. **Bảo vệ dữ liệu:** không dùng `down -v` hoặc xóa named volume để sửa một lỗi kết nối cổng.

## 13. Bài tập tự kiểm tra

**Câu 1.** Cấu hình:

```yaml
ports:
  - "127.0.0.1:9090:3000"
```

Ứng dụng lắng nghe cổng nào bên trong container? Trình duyệt trên Docker host truy cập cổng nào?

**Đáp án:** Container port là **3000/tcp**; host port là **9090/tcp** trên địa chỉ loopback `127.0.0.1` của Docker host.

**Câu 2.** Hai service `api` và `db` cùng default network. PostgreSQL lắng nghe cổng 5432, nhưng Compose không khai báo `ports` cho db. API có thể dùng `db:5432` không?

**Đáp án:** **Có**, nếu PostgreSQL đang listen trên interface phù hợp, hai service cùng network và quyền truy cập DB hợp lệ. `ports` chỉ cần để publish tới host/bên ngoài network.

**Câu 3.** Một container `web` có `ports: ["8080:80"]`. Từ container `probe` trên cùng network, bạn gọi `http://web:8080` nhưng thất bại; `http://web:80` lại thành công. Vì sao?

**Đáp án:** `8080` là **host port**, còn Nginx listen `80` **trong container**. Từ container cùng network, dùng `web:80`.

**Câu 4.** Một ứng dụng chỉ listen `127.0.0.1:8000` bên trong container. Dù đã publish `"8080:8000"`, host vẫn không kết nối được. Nên sửa chỗ nào?

**Đáp án:** Sửa cấu hình **ứng dụng** để listen `0.0.0.0:8000` hoặc interface container phù hợp, đồng thời giữ mapping host port theo nhu cầu. Bind host và bind container là hai lớp riêng.

**Câu 5.** Có thể dùng `expose: ["6379"]` để làm Redis truy cập được từ trình duyệt host không?

**Đáp án:** **Không.** `expose` không publish host port; cũng không phải firewall nội bộ. Khi thực sự cần truy cập từ host, phải có cơ chế công bố cổng được bảo vệ phù hợp.

**Câu 6.** Hai Compose project trên cùng Engine đều publish `127.0.0.1:8080:80/tcp`. Chúng có chạy đồng thời được không?

**Đáp án:** Thông thường **không**, vì cùng host IP, host port và protocol đã bị chiếm. Hai project có thể giữ cùng **container port 80** nhưng cần host port khác nhau, ví dụ 8080 và 8081.

**Câu 7.** Laptop dùng `docker --context staging` để chạy Compose với `"127.0.0.1:8080:80"`. Vì sao mở `localhost:8080` trên laptop không thấy web?

**Đáp án:** `127.0.0.1` trong mapping thuộc **Docker host staging**, không phải laptop. Cần truy cập qua phương thức mạng/tunnel/gateway hợp lệ tới host đích.

**Câu 8.** Khi `docker compose port web 80` trả về `127.0.0.1:8080`, điều đó có chứng minh Nginx đang healthy không?

**Đáp án:** **Không.** Lệnh chỉ phản ánh mapping đã publish của container service. Cần kiểm tra `docker compose ps`, healthcheck, logs và thử HTTP request để xác minh ứng dụng.

---

## Tài liệu tham khảo

- [Docker Docs — Compose services: ports](https://docs.docker.com/reference/compose-file/services/#ports)
- [Docker Docs — Compose services: expose](https://docs.docker.com/reference/compose-file/services/#expose)
- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/)
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/)
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — Dockerfile EXPOSE](https://docs.docker.com/reference/dockerfile/#expose)

**Ghi nhớ:** **container port** là nơi ứng dụng lắng nghe; **host port** là điểm truy cập được Docker publish ra máy chủ. `"127.0.0.1:8080:80"` có nghĩa host `127.0.0.1:8080` chuyển tới container `80`. Container trong cùng network thường gọi nhau bằng **tên service và container port**, không cần publish. Thiết kế đúng hai lớp cổng, xác minh Docker Engine đích và chỉ mở cổng thật sự cần thiết giúp stack Docker Compose dễ vận hành, tái tạo và an toàn hơn.
