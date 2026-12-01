# Kiểm tra khả năng truy cập từ host, container khác và máy bên ngoài

Trong chương **Cổng và truy cập** của module **DEVOPS_DOCKER_COMPOSE**, câu hỏi “service đã chạy rồi, vì sao không truy cập được?” chỉ có thể trả lời chính xác khi biết **ai đang gọi service từ đâu**. Một web server chạy trên cổng 80 trong container có thể truy cập được bằng `web:80` từ container khác, bằng `127.0.0.1:8088` từ máy chạy Docker, nhưng **không thể mặc nhiên** truy cập được từ một laptop khác trong mạng nội bộ hoặc từ Internet.

Bài học xây dựng quy trình kiểm tra theo **ba vị trí xuất phát**: (1) máy host, (2) container khác cùng Docker network, (3) máy bên ngoài host. Bạn sẽ sử dụng Docker Compose để dựng stack nhiều service có network, volume, environment và healthcheck; sau đó kiểm tra port mapping, DNS, địa chỉ bind, firewall và các tình huống lỗi phổ biến.

## 1. Ba nơi gọi, ba đường kết nối khác nhau

Giả sử Compose có service `web` chạy Nginx lắng nghe cổng **80 trong container**. Khi dùng `ports` để publish sang cổng **8088 trên host**, ta có hai đường đi chính:

```mermaid
flowchart LR
    R["Máy khác trong LAN / mạng bên ngoài"] -->|"HOST_IP:8088 nếu được cho phép"| H["Docker host: cổng 8088"]
    B["Trình duyệt / curl trên Docker host"] -->|"127.0.0.1:8088"| H
    H -->|"port publishing / NAT / proxy"| W["web container: cổng 80"]
    C["probe container cùng network"] -->|"DNS web:80"| W
    D["cache container: Redis 6379"] <-.->|"network nội bộ"| C
```

**Hai địa chỉ không hoán đổi cho nhau:**

- `web:80`: tên service và **cổng container**, dành cho container cùng một network Compose mà DNS có thể phân giải `web`.
- `127.0.0.1:8088`: địa chỉ loopback và **cổng host được publish**, dành cho tiến trình chạy **trên chính Docker host** (hoặc môi trường Docker Desktop có chức năng forwarding tương ứng).
- `HOST_IP:8088`: địa chỉ IP **của máy/endpoint đang publish cổng**, dành cho máy khác **khi** địa chỉ có thể định tuyến đến và quy tắc bind/firewall cho phép.

`localhost` luôn gắn với **ngữ cảnh mạng nơi tiến trình gọi đang chạy**: `localhost` trong container `probe` chính là `probe`, không phải container `web` và cũng không tự động là Docker host.

### Bảng kiểm tra nhanh

| Nơi gọi | Đích nên sử dụng trong ví dụ | Điều kiện |
|---|---|---|
| Từ Docker host | `http://127.0.0.1:8088` | Service publish `127.0.0.1:8088:80` hoặc bind phù hợp. |
| Từ container `probe` cùng network | `http://web:80` | Container `probe` và `web` cùng network; Nginx lắng nghe cổng 80. |
| Từ container `probe` gọi `localhost:80` | **Không phải Nginx `web`** | `localhost` trỏ về container `probe`. |
| Từ laptop khác trong LAN | `http://<HOST_LAN_IP>:8088` | Host bind trên địa chỉ LAN/phạm vi thích hợp; route, firewall và các lớp mạng đều cho phép. |
| Từ Internet | Địa chỉ public/DNS và cổng qua đường mạng đã cấu hình | Có thể cần firewall, NAT/port forwarding, load balancer, proxy; không mặc nhiên hoạt động. |

**Cảnh báo bảo mật:** Publish dịch vụ ra địa chỉ có thể truy cập từ mạng ngoài làm tăng bề mặt tấn công. Chỉ thử mở rộng phạm vi trong lab được phép, ưu tiên ứng dụng không chứa dữ liệu nhạy cảm; các ứng dụng thật cần xác thực, TLS và kiểm soát truy cập phù hợp.

## 2. Hiểu đúng container port, host port và địa chỉ bind

Trong Compose, `ports` dạng chuỗi thường theo quy tắc:

```text
[HOST_IP:]HOST_PORT:CONTAINER_PORT[/PROTOCOL]
```

Dấu ngoặc vuông biểu thị phần tùy chọn, không phải ký tự cần nhập. Ví dụ:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8088:80"
```

Dòng này yêu cầu Docker publish **TCP** cổng 80 của container `web` ra **127.0.0.1:8088** trên host. Trình duyệt trên host dùng `http://127.0.0.1:8088`; container khác cùng network vẫn dùng `http://web:80`.

| Cấu hình port | Ý nghĩa thông thường | Lưu ý |
|---|---|---|
| `"127.0.0.1:8088:80"` | Publish cổng 8088 trên loopback IPv4 của host tới cổng 80 container. | Không chủ đích mở trên mọi interface; vẫn kiểm tra phiên bản Docker, firewall và môi trường thực tế. |
| `"0.0.0.0:8088:80"` | Publish cổng 8088 trên tất cả địa chỉ IPv4 host mà cơ chế Docker hỗ trợ. | Có thể mở truy cập từ LAN và thậm chí Internet nếu host có địa chỉ/cấu hình tương ứng. |
| `"8088:80"` | Publish cổng host 8088, không chỉ định IP bind cụ thể. | Địa chỉ bind mặc định phụ thuộc thiết lập Docker/Compose; không nên coi là chỉ loopback. |
| `"80"` | Yêu cầu Docker tự gán một cổng host khả dụng cho cổng 80 container. | Dùng `docker compose port web 80` để biết cổng host thực tế. |
| `expose: ["80"]` | Khai báo cổng nội bộ để tài liệu hóa cấu hình. | **Không** publish cổng ra host và **không** phải tường lửa chặn các cổng khác. |
| Không khai báo `ports` hoặc `expose` | Service vẫn có thể được truy cập trên cổng nó đang lắng nghe từ container có network chung. | Không có đường host→container tự động chỉ vì service đang chạy. |

**`EXPOSE` trong Dockerfile và `expose` của Compose không thay thế `ports`.** Ngược lại, `ports` không cần thiết để hai service cùng network gọi nhau qua cổng container. Để hạn chế bề mặt tấn công, không publish database/queue chỉ nhằm phục vụ kết nối nội bộ.

Đối với UDP, phải nêu giao thức (ví dụ `/udp`) và dùng công cụ kiểm tra đúng giao thức. Bài thực hành sau dùng HTTP/TCP để dễ quan sát.

## 3. Dựng stack thực hành gồm web, Redis và container kiểm tra

Ta dùng ba service:

- `web`: Nginx phục vụ trang mặc định trên cổng 80 trong container; publish ra host loopback theo mặc định.
- `cache`: Redis chạy cổng 6379 **không publish ra host**, bật lưu trữ AOF lên named volume và có healthcheck.
- `probe`: Alpine chạy nền, có các tiện ích cơ bản để gọi `web` và kiểm tra cổng Redis **từ container khác**.

### 3.1. Tạo file compose.yaml

Tạo thư mục `reachability-lab`, trong đó đặt `compose.yaml`:

```yaml
name: reachability-lab

services:
  web:
    image: nginx:stable-alpine
    ports:
      - "${BIND_IP:-127.0.0.1}:${WEB_PORT:-8088}:80"
    networks:
      - app_net

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
    networks:
      - app_net

  probe:
    image: alpine:3.20
    command: ["sh", "-c", "while true; do sleep 3600; done"]
    environment:
      WEB_URL: http://web:80
      REDIS_HOST: cache
      REDIS_PORT: "6379"
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - app_net

networks:
  app_net:

volumes:
  redis_data:
```

Không cần tạo riêng network bằng `docker network create`: Compose tạo network `app_net` cho project và nối ba service vào đó. Khi dùng project name `reachability-lab`, tên Docker network thông thường là `reachability-lab_app_net`. `redis_data` là volume lưu dữ liệu, **không ảnh hưởng đến việc publish cổng**.

File `.env` là tùy chọn. Để ghi rõ cấu hình khởi đầu, có thể đặt:

```dotenv
BIND_IP=127.0.0.1
WEB_PORT=8088
```

Các biến `BIND_IP` và `WEB_PORT` dùng cho **nội suy Compose** trước khi container được tạo. Nếu biến trùng tên đã được đặt trong shell, giá trị môi trường shell có thể được ưu tiên hơn `.env`. Các biến `WEB_URL`, `REDIS_HOST` và `REDIS_PORT` dưới `environment:` được truyền vào container `probe`.

**Về readiness:** `depends_on: condition: service_healthy` giúp `probe` được khởi chạy sau khi Redis đạt healthcheck ban đầu; nó không bảo đảm Redis hoặc Nginx luôn sẵn sàng về sau. Ứng dụng thật vẫn cần cơ chế retry/backoff. Ví dụ Redis này chỉ dành cho lab mạng nội bộ không tin cậy từ bên ngoài; hệ thống thực cần authentication và secrets phù hợp.

### 3.2. Kiểm tra rồi khởi chạy

Tại thư mục chứa `compose.yaml`:

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps --all
docker compose port web 80
```

Khi cấu hình bind đang là `127.0.0.1` và port 8088 chưa bị chiếm, `docker compose port web 80` thường hiển thị `127.0.0.1:8088`. Cột PORTS từ `docker compose ps` cũng giúp nhận diện port đã publish.

Nếu không thấy service `probe` chạy, xem `docker compose logs cache`: có thể healthcheck của Redis chưa đạt. Nếu port 8088 đang được tiến trình khác dùng, Compose có thể báo lỗi bind; chuyển sang một cổng host khác qua `WEB_PORT` rồi chạy lại `up -d`.

## 4. Kiểm tra từ chính host: gọi host port được publish

Đây là đường **host → Docker port publishing → web container**.

Trên terminal **của chính máy đang chạy Docker host**, dùng:

```bash
curl -I http://127.0.0.1:8088
curl http://127.0.0.1:8088
```

Ở PowerShell trên Windows, dùng `curl.exe` nếu muốn gọi chương trình curl thực sự, tránh nhầm với alias của Windows PowerShell cũ:

```powershell
curl.exe -I http://127.0.0.1:8088
```

`-I` gửi yêu cầu HEAD và thường trả về `HTTP/1.1 200 OK` đối với trang mặc định Nginx; lệnh thứ hai lấy nội dung HTML. Nếu thấy `404` từ ứng dụng khác, cần xác minh đúng endpoint; `404` không đồng nghĩa mạng không thông.

**Phép thử này xác nhận gì?** Host có thể kết nối tới cổng đã publish và Nginx trả lời HTTP. Nó **không xác nhận** rằng thiết bị bên ngoài host có thể truy cập cùng cổng.

### Host port có nhất thiết bằng container port?

Không. Với `127.0.0.1:8088:80`:

- `8088` là cổng máy host.
- `80` là cổng Nginx **trong container**.
- Trình duyệt host gọi `127.0.0.1:8088`.
- Container khác gọi `web:80`.

Nếu đổi `WEB_PORT=8090` trong `.env` và chạy `docker compose up -d`, Compose có thể tái tạo container `web` để áp dụng port mapping mới. `docker compose restart web` đơn thuần không có nhiệm vụ cập nhật cổng publish đã gắn khi tạo container.

### Nếu Docker Engine ở máy khác thì sao?

Lệnh `docker compose` có thể nói chuyện với **Docker Engine từ xa** qua Docker context hoặc `DOCKER_HOST`. Khi đó `127.0.0.1` trong terminal của máy chạy CLI **không nhất thiết** là host chứa container. Hãy kiểm tra:

```bash
docker context show
docker compose ps
docker compose port web 80
```

Kết quả của `docker compose port` mô tả publish trên **Docker host/Engine đích**; để thử từ máy CLI khác host, cần dùng endpoint có thể định tuyến tới máy đích. Tương tự, với Docker Desktop, container có thể chạy trong môi trường ảo hóa và Docker Desktop cung cấp forwarding riêng; không suy luận địa chỉ mạng VM từ một IP ngẫu nhiên trong `docker inspect`.

## 5. Kiểm tra từ container khác: dùng tên service và container port

Đây là đường **probe container → app_net → web container**, không qua cổng 8088 của host.

### Kiểm tra DNS

```bash
docker compose exec probe nslookup web
docker compose exec probe nslookup cache
```

Trên network do Compose quản lý, Docker cung cấp khả năng phân giải tên service. Lệnh `nslookup` từ `probe` thường trả về IP endpoint hiện tại của `web` và `cache`. Đây là IP để Docker định tuyến trong network đó, **không nên ghi cứng** vào ứng dụng.

### Kiểm tra HTTP và TCP thật

```bash
docker compose exec probe wget -qO- http://web:80
docker compose exec probe nc -z -w 3 cache 6379
```

- `wget` thực hiện yêu cầu HTTP tới Nginx qua **service name `web`, cổng container 80**. Output thành công thường chứa HTML trang mặc định.
- `nc -z -w 3` là phép thử kết nối **TCP** tới cổng Redis 6379 từ container `probe`. Trên bản Alpine/BusyBox tương thích, mã thoát 0 thường nghĩa là TCP connect được; đây **chưa** phải một phiên làm việc Redis đã xác thực và thực hiện nghiệp vụ. Nếu image không có tiện ích `nc` phù hợp, dùng toolbox có công cụ tương ứng hoặc Redis client để thử giao thức thực tế.

Quan sát các biến environment được truyền vào `probe`:

```bash
docker compose exec probe printenv WEB_URL
docker compose exec probe printenv REDIS_HOST
docker compose exec probe printenv REDIS_PORT
```

Kết quả dự kiến là `http://web:80`, `cache`, `6379`. Trong hệ thống thật, ứng dụng có thể đọc chính các biến này để xác định service đích mà không biết IP container.

### Vì sao localhost bên trong probe không gọi được web?

Thử trong lab:

```bash
docker compose exec probe wget -qO- http://127.0.0.1:80
```

Lệnh này **dự kiến thất bại** vì container `probe` không chạy web server ở cổng 80. `127.0.0.1` ở đây là loopback của `probe`, không phải loopback của `web`. Đổi đích thành `web:80` là cách phù hợp vì hai service cùng network.

Tương tự, `http://web:8088` thường **không đúng**: Nginx đang lắng nghe cổng container 80, trong khi 8088 chỉ là cổng host được publish. Các container cùng network không cần đi vòng qua host port.

### Nếu container không có network chung?

Tên service không được phân giải tùy ý giữa mọi container trên Docker Engine. Nếu `probe` nằm trên network khác hoàn toàn với `web`, nó sẽ không tự tìm được `web` qua DNS của network hiện tại. Cần cấu hình network membership đúng thay vì cố thêm `ports` hoặc hard-code IP; publish cổng không tự tạo một network chung.

## 6. Kiểm tra từ máy bên ngoài: mở đúng địa chỉ bind và đường mạng

Với `BIND_IP=127.0.0.1`, cổng host được publish trên **loopback IPv4**. Một laptop khác trong LAN **không thể dùng `localhost:8088`** để truy cập Nginx của Docker host: `localhost` trên laptop đó chỉ về chính laptop.

Nếu bạn có quyền thử nghiệm trong một **LAN/VPN được phép**, có thể mở rộng bind IPv4 của `web` bằng cách sửa `.env`:

```dotenv
BIND_IP=0.0.0.0
WEB_PORT=8088
```

Sau đó áp dụng cấu hình:

```bash
docker compose config --quiet
docker compose up -d
docker compose port web 80
docker compose ps --all
```

`0.0.0.0` ở đây là **địa chỉ để Docker lắng nghe trên các interface IPv4 của host**, **không phải IP đích mà laptop khác gõ vào trình duyệt**. Từ laptop khác, dùng **địa chỉ LAN có thể định tuyến tới Docker host**, chẳng hạn:

```text
http://<HOST_LAN_IP>:8088
```

Thay `<HOST_LAN_IP>` bằng IP thật của máy host trong LAN/VPN. Dấu ngoặc nhọn trong ví dụ là ký hiệu chỗ cần điền, không phải chuỗi địa chỉ hợp lệ. Trên máy khác có curl:

```bash
curl -I http://<HOST_LAN_IP>:8088
```

Lệnh trên cũng là **mẫu**: thay placeholder bằng IP thật, ví dụ IP được quản trị mạng cấp cho máy. Không sử dụng `0.0.0.0` làm đích và không thay bằng IP nội bộ `172.x.x.x` của container lấy từ `docker inspect`.

### Điều kiện để máy ngoài truy cập thành công

| Lớp | Cần xác nhận | Nếu sai thường thấy gì? |
|---|---|---|
| Cấu hình Compose | `ports` publish đúng cổng container; IP bind cho phép kết nối tới interface host mong muốn. | Connection refused hoặc chỉ host tự truy cập được. |
| Tiến trình trong container | Nginx chạy và lắng nghe `0.0.0.0:80` bên trong container. | Port publish tồn tại nhưng ứng dụng không trả lời. |
| Địa chỉ đích | Laptop dùng **IP/DNS của Docker host**, không phải `localhost` của laptop hay IP container. | Kết nối nhầm máy hoặc sai endpoint. |
| Đường mạng | Laptop và host có đường định tuyến; không bị client isolation/VLAN/VPN policy chặn. | Timeout hoặc không tới được host. |
| Firewall của host | Cho phép TCP 8088 từ mạng/nguồn dự định; Docker Desktop/daemon có thể có quy tắc mạng riêng. | Host tự gọi được nhưng máy ngoài timeout/refused. |
| NAT, cloud hoặc proxy | Nếu truy cập qua mạng khác, cần cấu hình forward/security group/load balancer phù hợp. | LAN có thể hoạt động nhưng từ ngoài LAN vẫn không tới. |
| Bảo mật ứng dụng | TLS, authentication và giới hạn nguồn truy cập nếu dịch vụ có dữ liệu nhạy cảm. | Mạng thông nhưng thao tác không an toàn hoặc bị ứng dụng từ chối. |

**Không nên mở cổng thử nghiệm Nginx hoặc Redis trực tiếp ra Internet chỉ để chứng minh một câu lệnh hoạt động.** Nếu cần truy cập từ ngoài LAN, ưu tiên reverse proxy/TLS, VPN hoặc kênh kiểm thử được quản trị và giới hạn nguồn truy cập theo chính sách. Không hướng dẫn bypass firewall của tổ chức.

### Khi 0.0.0.0 vẫn chưa đủ

Cấu hình `0.0.0.0:8088:80` chỉ yêu cầu publish lên các interface IPv4 phù hợp; **nó không tự mở đường qua** NAT của router, firewall host/cloud, security group, reverse proxy hoặc mạng ảo của Docker Desktop. Đặc biệt, truy cập từ Internet thường cần một endpoint public được cấu hình và bảo vệ riêng. Đừng lấy khả năng gọi từ host làm bằng chứng cho mọi nguồn truy cập.

Cũng không nên đánh đồng kiểm thử IPv4 với IPv6: địa chỉ bind, mapping và hành vi IPv6 phụ thuộc cấu hình Docker/host. Bài này cố ý minh họa IPv4 cho rõ.

## 7. Sơ đồ quyết định khi không truy cập được

```mermaid
flowchart TD
    A["Không truy cập được service"] --> B{"Bạn đang gọi từ đâu?"}
    B -->|"Container cùng network"| C["Dùng tên service + container port"]
    C --> D{"DNS phân giải được?"}
    D -->|Không| E["Kiểm tra networks, service name, project"]
    D -->|Có| F["Kiểm tra listener, logs, healthcheck, TCP/protocol"]
    B -->|"Docker host"| G["Kiểm tra docker compose port và ports"]
    G --> H["Dùng 127.0.0.1:HOST_PORT nếu bind phù hợp"]
    B -->|"Máy bên ngoài"| I["Dùng IP/DNS của Docker host"]
    I --> J["Kiểm tra bind, route, firewall, NAT/VPN"]
    H --> K["Thử HTTP / kiểm tra log"]
    J --> K
```

Một cách chẩn đoán hiệu quả là **thử từ gần đến xa**:

1. Kiểm tra container `web` có chạy, service lắng nghe cổng 80 không.
2. Gọi từ `probe` qua `web:80`. Nếu thất bại, tập trung vào Docker network, DNS, process và cổng container.
3. Gọi từ Docker host qua `127.0.0.1:8088`. Nếu bước 2 thành công nhưng bước 3 lỗi, xem `ports`, bind IP và cổng host.
4. Khi host truy cập tốt, mới thử từ máy khác qua host LAN IP. Nếu bước này thất bại, tập trung vào bind interface, đường mạng và firewall, không vội sửa DNS của Docker network.
5. Nếu chỉ lỗi khi truy cập từ Internet, kiểm tra riêng NAT/cloud/edge proxy và chính sách bảo mật; đừng mặc nhiên mở thêm cổng.

## 8. Bộ lệnh chẩn đoán theo từng lớp

### 8.1. Xác minh service và cấu hình Compose

```bash
docker compose config --quiet
docker compose config --services
docker compose ps --all
docker compose port web 80
docker compose logs --tail=100 web
```

Không có output từ `config --quiet` khi thành công nghĩa là Compose phân tích được cấu hình, **không chứng minh** dịch vụ healthy hoặc firewall mở. Nếu lệnh `port web 80` không trả về ánh xạ mong đợi, xem `ports`, `.env` và các biến môi trường shell đang ghi đè `.env`.

### 8.2. Xác minh network và container endpoint

```bash
docker network ls --filter "label=com.docker.compose.project=reachability-lab"
docker network inspect reachability-lab_app_net
docker compose exec probe nslookup web
docker compose exec probe wget -qO- http://web:80
```

Địa chỉ IP endpoint trong output network có thể thay đổi sau khi container được tái tạo. Hãy cấu hình ứng dụng dùng **tên service**; tránh lấy IP này điền vào `.env`, source code hoặc firewall của host như thể đó là địa chỉ public ổn định.

### 8.3. Phân biệt loại lỗi

| Triệu chứng | Diễn giải sơ bộ | Hành động |
|---|---|---|
| `Connection refused` | Đích có thể định tuyến được nhưng không có listener phù hợp hoặc kết nối bị từ chối. | Kiểm tra cổng, bind, trạng thái container, tiến trình bên trong và chính sách mạng. |
| `Connection timed out` | Gói tin/đường mạng không nhận phản hồi kịp thời. | Kiểm tra route, firewall, NAT, VPN, security group, địa chỉ host. |
| `Could not resolve host: web` từ container | DNS/service name không tìm được trong network hiện tại. | Kiểm tra tên service và network membership. |
| HTTP `404` | Đã tới một HTTP server nhưng tài nguyên URL không được tìm thấy. | Kiểm tra đường dẫn, virtual host, proxy và cấu hình ứng dụng. |
| HTTP `401/403` | HTTP server phản hồi nhưng từ chối xác thực/ủy quyền. | Kiểm tra credential, header, ACL; không coi là lỗi publish port. |
| TLS/certificate error | Kết nối mạng có thể đã thiết lập nhưng xác thực chứng chỉ hoặc giao thức thất bại. | Kiểm tra hostname, SAN, CA, reverse proxy và HTTPS; không tắt xác minh TLS để “sửa” lỗi. |
| `bind: address already in use` | Cổng host hoặc địa chỉ bind đã được sử dụng. | Chọn cổng host khác hoặc giải quyết tiến trình hiện chiếm cổng một cách có kiểm soát. |

**Một service có healthcheck healthy vẫn có thể không truy cập được từ máy bên ngoài** vì healthcheck thường thực thi trong container và chỉ kiểm tra một điều kiện nội bộ. Ngược lại, nếu truy cập HTTP được thì chức năng nghiệp vụ yêu cầu database/secret vẫn có thể lỗi.

## 9. Mạng khác project, network_mode và các ngoại lệ

### Hai project Compose khác nhau

Một tên service `web` trong project `qa-a` thông thường chỉ có ý nghĩa với container đang nằm trên network của `qa-a`. Container ở `qa-b` không tự động phân giải tên `web` của `qa-a`. Nếu muốn giao tiếp qua mạng nội bộ giữa các project, cần một network chia sẻ được cấu hình có chủ đích hoặc một endpoint được publish/bảo vệ phù hợp.

Đồng thời, **hai project khác nhau vẫn dùng chung cổng host trên một Docker Engine**. Nếu cả `qa-a` và `qa-b` đều publish `127.0.0.1:8088:80`, một trong hai có thể lỗi do cổng host bị chiếm. Hãy đổi `WEB_PORT` theo từng project khi chạy đồng thời.

### Các cấu hình không theo network bridge thông thường

Nếu một service dùng `network_mode: host` (trên môi trường hỗ trợ), giả định port mapping bridge và namespace mạng riêng của container có thể không còn đúng; `ports` không dùng chung theo cách đã minh họa. Với container dùng `network_mode: none`, không có đường mạng thông thường để truy cập service khác. Khi troubleshooting, đọc cấu hình network thực tế trước khi áp dụng các quy tắc của default bridge network.

Một service khai báo network tường minh chỉ được nối vào các network đã chọn; Compose không mặc nhiên thêm network mặc định. `expose` không tạo đường kết nối giữa hai network vốn tách biệt.

### Reverse proxy và ingress

Khi ứng dụng có nhiều web service, thay vì publish từng container ra Internet, có thể đặt reverse proxy trên ranh giới mạng, publish một hoặc vài cổng được quản lý và chuyển tiếp đến backend qua service DNS trên network nội bộ. Cách này không thay thế authentication, TLS, giới hạn nguồn, phân quyền hay theo dõi log, nhưng làm rõ **điểm truy cập từ bên ngoài** so với các endpoint nội bộ.

## 10. Kiểm tra dữ liệu bền vững và secrets khi thao tác

Network/port và volume có vòng đời khác nhau. Ví dụ `cache` dùng volume `redis_data` và không publish Redis:

```bash
docker compose exec cache redis-cli SET lesson:port retained
docker compose exec cache redis-cli GET lesson:port
docker compose down
docker compose up -d
docker compose exec cache redis-cli GET lesson:port
```

Redis có thể giữ dữ liệu nhờ AOF trên named volume sau `down` rồi `up -d`. Việc thay `BIND_IP` hay `WEB_PORT` chỉ liên quan đến đường host→Nginx, không cần xóa volume Redis. **Không dùng `down --volumes` để xử lý lỗi truy cập web**, vì nó có thể xóa dữ liệu của database/cache trong stack.

Nếu một ứng dụng cần token, mật khẩu hoặc chứng chỉ, hãy quản lý bằng cơ chế secret phù hợp và kiểm soát log. **Kết nối TCP được không đồng nghĩa có quyền truy cập**; không mở port Redis/PostgreSQL ra host hoặc Internet chỉ để thử khả năng giao tiếp giữa các service.

## 11. Bài thực hành tự kiểm tra

**Bài 1 — Ba vị trí gọi.** Với `ports: "127.0.0.1:8088:80"`, hãy cho biết địa chỉ dùng từ (a) host, (b) container `probe` cùng network, (c) laptop khác trong LAN. Vì sao (c) chưa truy cập trực tiếp được khi vẫn bind loopback?

**Bài 2 — Port host khác port container.** Chạy `docker compose port web 80` rồi `docker compose exec probe wget -qO- http://web:80`. Vì sao `probe` không cần biết host port 8088? Nếu đổi host port thành 8090, địa chỉ dùng từ `probe` có thay đổi không?

**Bài 3 — Kiểm tra DNS, TCP, HTTP.** Dùng `nslookup web`, `nc -z -w 3 cache 6379` và `wget -qO- http://web:80` từ `probe`. Mỗi lệnh xác nhận lớp nào? Vì sao TCP connect thành công chưa chứng minh Redis đã hoàn thành một thao tác được xác thực?

**Bài 4 — localhost ở đâu?** Từ `probe`, chạy `wget` tới `127.0.0.1:80` rồi tới `web:80`. Giải thích hai kết quả khác nhau, không cần hard-code IP container.

**Bài 5 — Thử từ một máy LAN có quyền.** Sửa `BIND_IP=0.0.0.0` và chạy `docker compose up -d`. Từ laptop khác, gọi `http://<HOST_LAN_IP>:8088`. Nếu host truy cập được nhưng laptop timeout, liệt kê các điểm phải kiểm tra trước khi sửa Compose.

**Bài 6 — Phân biệt lỗi.** Nếu `curl` trả 404, 403 hoặc lỗi chứng chỉ HTTPS, hãy giải thích vì sao đây không nhất thiết là lỗi publish port; nêu vị trí cần xem trong ứng dụng, reverse proxy và cơ chế xác thực.

**Bài 7 — Giữ dữ liệu khi dọn môi trường.** Sau khi lưu Redis key, chạy `docker compose down` rồi `up -d`. Vì sao dữ liệu trên volume vẫn tồn tại? Tại sao `down --volumes` không phải giải pháp cho lỗi kết nối HTTP?

**Bài 8 — Mở rộng sang CI.** Hai job cùng Engine dùng hai project nhưng cùng cổng host 8088. Hãy nêu hai cách thiết kế tránh xung đột (ví dụ cấp cổng host riêng cho từng job, hoặc không publish khi các test chạy từ container cùng network). Cách nào phù hợp hơn nếu bộ integration test chỉ cần gọi service nội bộ?

### Dọn stack thử nghiệm

Khi xong, nếu đã đổi `BIND_IP=0.0.0.0`, đưa về loopback hoặc dừng stack:

```bash
docker compose down
```

`down` mặc định giữ named volume. Chỉ xóa volume khi đã chủ động quyết định không cần dữ liệu và hiểu phạm vi xóa. Không để cổng test bind trên mọi interface sau khi bài thực hành kết thúc.

## 12. Ghi nhớ

- **Container khác cùng network:** dùng `service_name:CONTAINER_PORT`, chẳng hạn `web:80`; không cần publish cổng host.
- **Từ Docker host:** dùng địa chỉ và **host port** đã publish, ví dụ `127.0.0.1:8088`; xác minh bằng `docker compose port` và `curl`.
- **Từ máy bên ngoài:** dùng **IP/DNS của Docker host**, bind thích hợp cùng đường mạng/firewall/NAT được cho phép. `0.0.0.0` là địa chỉ **bind**, không phải địa chỉ đích.
- **`localhost` phụ thuộc nơi đang gọi**. Trong container `probe`, nó không trỏ đến container `web`.
- **Truy cập được cổng chưa đủ để chứng minh ứng dụng khỏe hoặc an toàn**. Kiểm tra DNS, TCP, HTTP, readiness, authentication, TLS và dữ liệu bền vững ở đúng lớp.
