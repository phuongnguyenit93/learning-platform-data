# Phân biệt `expose` với `ports` và cơ chế kết nối nội bộ

## 1. Vì sao một cổng trong container có thể truy cập từ nơi này nhưng không từ nơi khác?

Khi viết Docker Compose, bạn thường gặp các dòng giống nhau về mặt con số nhưng khác hoàn toàn về ý nghĩa:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"

  cache:
    image: redis:7-alpine
    expose:
      - "6379"
```

Ở đây Nginx lắng nghe **cổng 80 bên trong container**, nhưng người dùng trên chính Docker host truy cập qua **`127.0.0.1:8080`** nhờ `ports`. Redis lắng nghe **cổng 6379 bên trong container**; `expose` không tạo một cổng host để người dùng kết nối qua `127.0.0.1:6379`. Một container khác cùng Docker network vẫn có thể truy cập Redis theo tên service `cache:6379`.

Điều quan trọng hơn: **container có thể liên lạc qua mạng nội bộ Compose ngay cả khi service không khai báo `expose` lẫn `ports`**, miễn là có network chung, tiến trình đang lắng nghe trên địa chỉ phù hợp và các quy tắc mạng cho phép. `expose` không phải “công tắc mở cổng” bắt buộc để các container gọi nhau.

Bài học thuộc chương **Cổng và truy cập** trong module **DEVOPS_DOCKER_COMPOSE**. Mục tiêu của bài:

1. Phân biệt **cổng container**, **cổng host**, `ports`, `expose` và Dockerfile `EXPOSE`.
2. Vẽ được đường đi của một HTTP request từ host so với request từ service khác trên cùng Compose network.
3. Dùng **service name + container port** để thiết kế kết nối nội bộ giữa web, API, Redis hoặc database.
4. Chọn cách publish cổng hợp lý cho phát triển, CI và triển khai một máy chủ, kể cả bind trên `127.0.0.1`.
5. Kiểm tra bằng `docker compose ps`, `docker compose port`, `exec`, `curl` và lệnh chẩn đoán thay vì đoán từ YAML.
6. Nhận diện xung đột host port, bind sai địa chỉ, healthcheck sai endpoint, network không chung và rủi ro công khai database/secret.

> **Phạm vi thực hành:** Docker Compose V2 trên một Docker Engine, với project lab riêng. Các lệnh dọn dữ liệu chỉ dành cho volume thử nghiệm; không áp dụng trực tiếp cho stack production.

## 2. Ba khái niệm nền tảng

### 2.1. Cổng container là nơi tiến trình thực sự lắng nghe

Một tiến trình trong container mở socket, ví dụ Nginx lắng nghe TCP port `80` hoặc Redis lắng nghe TCP port `6379`. Những con số này thuộc **không gian mạng của container**, không phải tự động là cổng mà Docker host đã publish.

Ví dụ một service API lắng nghe `0.0.0.0:3000` bên trong container. Những container khác cùng network có thể gọi `http://api:3000`. Người dùng trên host **không** mặc nhiên gọi được `http://127.0.0.1:3000`, trừ khi có ánh xạ cổng hoặc đường mạng riêng cho phép.

**`0.0.0.0` ở đây là địa chỉ bind *bên trong container*.** Nếu ứng dụng chỉ lắng nghe `127.0.0.1:3000` bên trong container, một container khác truy cập qua IP mạng của service thường **không kết nối được**, dù bạn có khai báo `expose: ["3000"]` hay `ports: ["3000:3000"]`.

### 2.2. `ports` publish cổng container ra phía Docker host

Cú pháp ngắn thường thấy:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Giải nghĩa theo thứ tự:

```text
127.0.0.1 : 8080 : 80
    |        |     |
  host IP  host   container
           port    port
```

Phần trái là IP bind ở **Docker host**, phần giữa là **host port** và phần phải là **container port**. Khi truy cập `http://127.0.0.1:8080` trên host đó, Docker chuyển tiếp đến Nginx trong container tại port `80` (nếu container và tiến trình đang sẵn sàng).

`ports` không buộc ứng dụng phải tự động lắng nghe đúng port; ứng dụng phải được cấu hình và khởi động thành công trước. Ngoài ra firewall, network policy, hệ điều hành và đường đi mạng vẫn có thể ảnh hưởng khả năng truy cập.

### 2.3. `expose` mô tả cổng nội bộ, **không publish cổng host**

```yaml
services:
  cache:
    image: redis:7-alpine
    expose:
      - "6379"
```

`expose` thể hiện các cổng phục vụ kết nối trong mạng container; nó **không** tạo host port mapping. Nhưng nó cũng **không hoạt động như firewall/ACL cho Docker network**: một service cùng network có thể truy cập các cổng mà tiến trình khác đang lắng nghe dù cổng đó không được khai báo trong `expose`.

Với Compose network thông thường, việc container truy cập được nhau phụ thuộc chủ yếu vào:

- Có cùng một network mà các container có thể giao tiếp.
- Tên DNS hoặc IP của service được phân giải đúng.
- Ứng dụng đang lắng nghe trên **container port** và địa chỉ mạng phù hợp.
- Không có chính sách chặn ở lớp mạng/ứng dụng.

Do đó, `expose` mang ý nghĩa **khai báo/mô tả cổng**, không phải một thủ tục phải làm để “mở đường” giữa hai service.

## 3. Bảng đối chiếu `ports`, `expose` và trường hợp không khai báo

| Khai báo ở service | Có host port được publish? | Các service cùng network có thể truy cập? | Ví dụ |
| --- | --- | --- | --- |
| `ports: ["127.0.0.1:8080:80"]` | **Có**, trên loopback host port 8080 | **Có**, qua `web:80` nếu tiến trình lắng nghe | Web dành cho phát triển |
| `ports: ["8080:80"]` | **Có**, trên địa chỉ host theo cấu hình Docker/platform, thường rộng hơn loopback | **Có**, qua `web:80` | API cần truy cập từ bên ngoài host |
| `expose: ["6379"]` | **Không** | **Có**, qua `cache:6379` nếu service lắng nghe | Redis nội bộ |
| Không có `ports` và `expose` | **Không** theo cơ chế publish của Compose | **Có**, nếu có network chung và service lắng nghe | Worker hoặc API private |
| Dockerfile có `EXPOSE 80`, Compose không có `ports` | **Không** tự động | **Có**, nếu network và ứng dụng cho phép | Image Nginx chưa publish |

Các trường hợp “có thể truy cập” trong bảng mô tả **đường kết nối về mặt mạng**, không cam kết ứng dụng luôn trả response thành công. Ví dụ database chưa ready, sai credentials hoặc service đang crash vẫn khiến kết nối thất bại.

**Không nhầm** `expose` với lệnh publish host port: `expose: ["6379"]` **không tương đương** `ports: ["6379:6379"]`. Việc publish Redis hoặc PostgreSQL ra host có thể làm tăng bề mặt tấn công và thường không cần cho kết nối giữa các service của cùng một stack.

## 4. Hai đường đi mạng khác nhau

Giả sử project `sample` có `web` chạy Nginx port 80 và `client` chạy một tác vụ gọi HTTP. `web` publish host port 8080:

```mermaid
flowchart LR
    H["Trình duyệt / curl trên Docker host<br/>127.0.0.1:8080"]
    P["Publish của Docker<br/>host 8080 → container 80"]
    subgraph N["Compose network: sample_default"]
      W["Service web<br/>Nginx :80"]
      C["Service client"]
    end
    H --> P --> W
    C -->|"http://web:80"| W
```

**Đường 1 — từ Docker host:**

```text
host:127.0.0.1:8080  →  Docker port mapping  →  web-container:80
```

**Đường 2 — từ container cùng network:**

```text
client-container  →  DNS service "web"  →  web-container:80
```

Đường 2 **không cần đi qua cổng 8080 của host**. Khi service `client` gửi request đến `http://web:80`, nó dùng DNS và mạng nội bộ Compose. Kết nối nội bộ vẫn có thể hoạt động nếu bạn xóa hoàn toàn `ports` ở `web`.

### Tại sao `localhost` là lỗi phổ biến?

Từ **bên trong container `client`**, `localhost` hoặc `127.0.0.1` trỏ về **chính container `client`**, không trỏ đến container `web`. Vì vậy:

```text
Từ Docker host:      http://127.0.0.1:8080   (cổng host được publish)
Từ container client: http://web:80            (tên service + cổng container)
Từ container client: http://localhost:8080    (thường SAI mục tiêu)
```

Điều này cũng áp dụng khi ứng dụng có hai service `api` và `db`: chuỗi kết nối database thường là `db:5432` (PostgreSQL) hoặc `cache:6379` (Redis) trong network chung, **không phải** `localhost:<host-port>`.

### DNS service và phạm vi network

Compose cung cấp phân giải DNS theo tên service trên network của các container. Một service có thể thuộc nhiều network và chỉ được tìm thấy từ container có network phù hợp. Không phải mọi container trên cùng Engine đều tự nhìn thấy mọi service.

Nếu muốn tên thay thế, có thể dùng `networks.<network>.aliases`. Nếu muốn cô lập nhiều stack, dùng project name khác nhau và network riêng. Nhưng đừng giả định project name tự chặn mọi kết nối nếu các project cố ý gắn chung một network external.

## 5. Cú pháp khai báo cổng trong Compose

### 5.1. Dạng ngắn của `ports`

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "8080:80"                  # host 8080 -> container 80
      - "127.0.0.1:8081:80"        # host loopback 8081 -> container 80
```

**Ví dụ trên chỉ minh họa cú pháp; đừng publish hai port không cần thiết trong lab.** Dấu nháy kép giúp YAML giữ ánh xạ cổng dưới dạng chuỗi, tránh vấn đề diễn giải không mong muốn.

Nếu không ghi địa chỉ IP host như `"8080:80"`, Docker thường bind port trên các địa chỉ host theo cấu hình mạng của Engine. Tùy môi trường, điều này có thể khiến dịch vụ **truy cập được từ thiết bị khác** nếu firewall và đường mạng cho phép. Không dùng kiểu bind mặc định cho database nội bộ nếu không có nhu cầu rõ ràng.

Ghi giao thức:

```yaml
ports:
  - "8080:80/tcp"
  - "5353:53/udp"
```

Mặc định là TCP khi không ghi `/udp` hoặc `/tcp`. TCP và UDP là hai giao thức khác nhau; chỉ publish UDP không mở TCP tương ứng.

### 5.2. Dạng dài của `ports`

Tương đương với `"127.0.0.1:8080:80"`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - target: 80
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
```

- `target`: cổng **bên trong container**.
- `published`: cổng **trên Docker host**.
- `host_ip`: địa chỉ host để bind.
- `protocol`: `tcp` hoặc `udp`.

Dạng dài đặc biệt rõ khi có nhiều ánh xạ cổng hoặc dùng biến nội suy. Các tính năng cụ thể có thể phụ thuộc phiên bản Docker Engine và Compose.

### 5.3. Host port động

Cấu hình:

```yaml
ports:
  - "80"
```

có thể yêu cầu Docker publish container port 80 đến **một host port được tự cấp** thay vì cố định 8080. Sau khi service chạy, kiểm tra host port thực tế bằng:

```bash
docker compose -p my-project port web 80
```

Lệnh này chỉ là cú pháp minh họa khi project `my-project` có service `web` tương ứng. Không suy đoán số host port mà Engine sẽ chọn. Cổng động hữu ích cho các job kiểm thử cùng chạy trên một host, nhưng công cụ test phải **đọc lại địa chỉ/cổng thực tế**.

### 5.4. Dockerfile `EXPOSE` và Compose `expose`

Trong Dockerfile:

```dockerfile
FROM nginx:stable-alpine
EXPOSE 80
```

`EXPOSE 80` mô tả cổng dự kiến được ứng dụng dùng trong image; tự nó **không publish cổng ra host**. Tương tự, `expose: ["80"]` ở Compose không biến port 80 thành một cổng host.

Đừng hiểu `EXPOSE` như lệnh bật listener: nếu Nginx không chạy hoặc không lắng nghe port 80 thì kết nối vẫn lỗi. Ngược lại, ứng dụng có thể lắng nghe một port ngay cả khi Dockerfile không có `EXPOSE`; container cùng network vẫn có thể truy cập nếu đường mạng cho phép.

## 6. Lab bốn service: publish, expose và truy cập không cần khai báo cổng

Lab dùng:

1. `web`: Nginx được publish ra loopback host `127.0.0.1:8094`.
2. `private-web`: Nginx **không có `ports` hoặc `expose` trong Compose**, chỉ phục vụ mạng nội bộ.
3. `cache`: Redis có `expose: ["6379"]` nhưng **không có `ports`**.
4. `client`: BusyBox nằm cùng network, thử gọi hai web service và Redis.

Cả bốn nằm trên network `app_net`. Redis dùng named volume để giữ dữ liệu thử nghiệm, nhấn mạnh rằng **cấu hình port không phải cơ chế lưu dữ liệu**.

### 6.1. Điều kiện và tệp cấu hình

Yêu cầu Docker Engine hoạt động, Compose V2 đã cài và tải được image `nginx:stable-alpine`, `redis:7-alpine`, `busybox:1.36`. Tạo thư mục riêng, chẳng hạn `compose-ports-lab/`, lưu file `compose.yaml`:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8094:80"
    networks:
      - app_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  private-web:
    image: nginx:stable-alpine
    # Chủ ý không khai báo ports và expose.
    networks:
      - app_net
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:80/"]
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    expose:
      - "6379"
    volumes:
      - cache_data:/data
    networks:
      - app_net
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  client:
    image: busybox:1.36
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    depends_on:
      web:
        condition: service_healthy
      private-web:
        condition: service_healthy
      cache:
        condition: service_healthy
    networks:
      - app_net

networks:
  app_net:

volumes:
  cache_data:
```

**Điểm cần hiểu về cấu hình:**

- `web` có cả đường truy cập qua **host port 8094** và đường nội bộ `web:80`.
- `private-web` không publish cổng nào. Image Nginx có thể đã khai báo Dockerfile `EXPOSE 80`, nhưng điều đó **không** tạo host mapping; `client` vẫn gọi được `private-web:80` trên network.
- `cache` với `expose: 6379` cũng không có host mapping; `client` có thể kết nối `cache:6379` vì cùng network.
- `client` không cần `ports` hoặc `expose`, bởi nó chủ động **gửi** request ra các service khác.
- `depends_on: service_healthy` phối hợp lúc khởi động. Healthcheck kiểm tra readiness cơ bản; không thay thế retry/timeout ở ứng dụng thật.
- `cache_data` là named volume lưu dữ liệu Redis AOF; đổi port mapping hoặc tạo lại container không nên tự xóa volume.

### 6.2. Kiểm tra và khởi động

Chạy lệnh trong thư mục có `compose.yaml`:

```bash
docker compose -p ports-lab config --quiet
docker compose -p ports-lab up -d --wait
docker compose -p ports-lab ps
```

Cờ `-p ports-lab` cố định Compose project name, tránh ảnh hưởng tới các stack khác trên cùng Docker Engine. Nếu Compose V2 trên máy bạn không hỗ trợ `--wait`, dùng `up -d` rồi theo dõi `ps` và `logs` cho đến khi các service healthy.

Trong output của `ps`, bạn có thể thấy `web` có mapping kiểu `127.0.0.1:8094->80/tcp`, còn `private-web` và `cache` **không có dấu publish host port kiểu `HOST:PORT->CONTAINER:PORT`**. Một số image có Dockerfile `EXPOSE` khiến cột `PORTS` vẫn hiện `80/tcp` hoặc `6379/tcp`; **đây không phải bằng chứng đã publish ra host**.

### 6.3. Đối chiếu cổng publish thật

```bash
# Xem mapping của web: container port 80 được publish ra đâu?
docker compose -p ports-lab port web 80

# Xem container và port theo project
docker compose -p ports-lab ps

# Truy cập từ chính host qua loopback host port
curl -sS http://127.0.0.1:8094/
```

Kết quả mong đợi:

- `docker compose port web 80` trả về địa chỉ cùng cổng host đã publish, thường `127.0.0.1:8094`.
- `curl` trả HTML chào mừng mặc định của Nginx.
- `web` có trạng thái `running/healthy`.

Trên Windows PowerShell 5.1, `curl` có thể là alias của `Invoke-WebRequest`; dùng `curl.exe` nếu cần cùng hành vi như CLI curl. Docker Desktop và Docker Engine trên Linux có thể khác nhau ở cách chuyển tiếp giữa host và mạng container, nhưng logic `host port → container port` trong Compose vẫn là điểm cần quan sát.

### 6.4. `client` gọi `web` bằng **container port**, không dùng host port

```bash
# Phân giải tên service trên network Compose
docker compose -p ports-lab exec -T client nslookup web

# Truy cập Nginx qua DNS service và container port 80
docker compose -p ports-lab exec -T client wget -qO- http://web:80/
```

HTTP phải trả trang Nginx dù `web` đang publish ra host port **8094**. Tên DNS được dùng là `web` và cổng là **80**, không phải `8094`.

Bạn không cần và không nên đưa người dùng trong container qua `http://localhost:8094`, vì `localhost` lúc này là chính container `client`. Nếu muốn chương trình trong container gọi API của service khác, hãy dùng tên service trên network chung.

### 6.5. `private-web` chứng minh không cần `ports` hoặc `expose`

```bash
docker compose -p ports-lab exec -T client nslookup private-web
docker compose -p ports-lab exec -T client wget -qO- http://private-web:80/
```

Kết quả mong đợi: `client` vẫn tải trang Nginx. **`private-web` không khai báo `ports` hay `expose` trong Compose**, vì vậy thành công này trực tiếp chứng minh network nội bộ và listener của ứng dụng mới là cơ chế giao tiếp.

Hãy đối chiếu bằng:

```bash
docker compose -p ports-lab ps
```

Không có **host port mapping** cho `private-web`. Điều này không có nghĩa Docker host trên mọi nền tảng tuyệt đối không thể kết nối IP riêng của container bằng bất cứ cơ chế nào; nó chỉ nói rằng **Compose không publish cổng của service này ra host**.

### 6.6. `cache` chứng minh `expose` không có nghĩa là publish

`cache` có khai báo `expose: ["6379"]` nhưng không có `ports`. Từ service `client`, thử gửi lệnh PING đến Redis qua TCP:

```bash
# BusyBox có tiện ích nc; gửi một Redis PING qua mạng nội bộ
printf 'PING\r\n' | docker compose -p ports-lab exec -T client nc -w 3 cache 6379
```

Kết quả mong đợi là một câu trả lời giao thức Redis tương tự:

```text
+PONG
```

Nếu bản BusyBox bạn đang dùng không hỗ trợ tùy chọn `nc` đã nêu, hãy kiểm tra `nc --help` bên trong `client` hoặc dùng một container chẩn đoán có công cụ TCP tương ứng. Có thể kiểm tra Redis tự hoạt động bằng:

```bash
docker compose -p ports-lab exec -T cache redis-cli PING
```

Nhưng lệnh `redis-cli` **bên trong chính `cache`** chỉ chứng minh Redis phản hồi cục bộ; để chứng minh kết nối **giữa hai container**, cần thực hiện phép thử TCP từ `client` hoặc một container khác cùng network.

Kiểm tra có publish host port hay không:

```bash
docker compose -p ports-lab ps

# Khi không publish, lệnh hỏi host mapping có thể báo không có public port
docker compose -p ports-lab port cache 6379
```

Lệnh `port cache 6379` có thể không tìm được mapping và trả mã lỗi; **đây là kết quả phù hợp** vì `expose` không tạo mapping host. Không lấy kết quả `docker compose port` làm bằng chứng rằng Redis không lắng nghe trên port 6379 trong container.

### 6.7. Đối chiếu ba service

| Service | Khai báo Compose | Gọi từ host qua port được publish | Gọi từ `client` trên `app_net` |
| --- | --- | --- | --- |
| `web` | `ports: ["127.0.0.1:8094:80"]` | `127.0.0.1:8094` | `web:80` |
| `private-web` | Không có `ports`/`expose` | Không có port publish bởi Compose | `private-web:80` |
| `cache` | `expose: ["6379"]` | Không có port publish bởi Compose | `cache:6379` |

**Kết luận của lab:** Tất cả service trong bảng có thể phục vụ kết nối nội bộ dù ba cách khai báo khác nhau. Chỉ `web` có host port mapping. Điểm quyết định của kết nối nội bộ là **network chung, DNS service, listener và port của ứng dụng**, không phải `expose`.

## 7. Thay đổi cấu hình và chạy lại `up`

Để quan sát vòng đời Compose, sửa **đúng dòng `ports` của `web`** trong `compose.yaml`:

```diff
   web:
     ports:
-      - "127.0.0.1:8094:80"
+      - "127.0.0.1:8095:80"
```

Đảm bảo `127.0.0.1:8095` chưa được sử dụng. Giữ nguyên container port **80** và cấu hình của `private-web`, `cache`, `client`.

Chạy:

```bash
docker compose -p ports-lab config --quiet
docker compose -p ports-lab up -d --wait
docker compose -p ports-lab ps
docker compose -p ports-lab port web 80
curl -sS http://127.0.0.1:8095/
docker compose -p ports-lab exec -T client wget -qO- http://web:80/
```

Kết quả mong đợi:

- `web` thường được **tạo lại container** để áp dụng host port mới; có thể kiểm chứng bằng so sánh container ID trước/sau qua `docker compose -p ports-lab ps -q web`.
- Cổng host hiện được publish tại **8095**.
- `client` **vẫn gọi `http://web:80/`**, vì container port và tên service không đổi.
- `cache` không cần tạo lại và dữ liệu trong volume không bị xóa chỉ vì thay cổng `web`.

**Không nhầm `restart` với `up`:** `docker compose restart web` chỉ restart container đang tồn tại, không áp dụng thay đổi `ports` vừa sửa trong YAML. Muốn Docker cấp mapping cổng mới, thường phải chạy `up` để Compose tạo lại container `web`.

Nếu `http://127.0.0.1:8094/` vẫn trả lời sau khi cập nhật, có thể một dịch vụ khác trên host đang chiếm cổng ấy. Hãy đối chiếu `docker compose port web 80` và `ps` thay vì kết luận chỉ từ việc URL cũ có/không có phản hồi.

## 8. Cấu hình theo mục đích: dev, CI, triển khai

### 8.1. Phát triển trên laptop: hạn chế publish ở loopback

Với web cần mở trên trình duyệt của chính máy phát triển:

```yaml
services:
  web:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:8080:80"
```

Nếu database và cache chỉ được API cùng Compose project sử dụng, **không cần publish**:

```yaml
services:
  api:
    image: example/api:1.0  # chỉ minh họa, không phải image trong lab
    environment:
      REDIS_HOST: cache
    networks:
      - backend

  cache:
    image: redis:7-alpine
    networks:
      - backend

networks:
  backend:
```

`api` có thể gọi `cache:6379` trên `backend`, dù service `cache` không khai báo `expose` và không có `ports`. Trong ví dụ này, image API chỉ là placeholder; ứng dụng thực tế cần được cấu hình Redis credentials phù hợp và tự retry khi mạng gián đoạn.

Bind host port ở `127.0.0.1` giúp hạn chế khả năng truy cập trực tiếp qua interface mạng bên ngoài theo cấu hình Docker thông thường, **nhưng không phải biện pháp an ninh hoàn chỉnh**. Phải xem phiên bản Docker, chế độ mạng, firewall và các cơ chế proxy; những phiên bản/môi trường cũ có các ngoại lệ về khả năng truy cập địa chỉ loopback đã publish.

### 8.2. Kiểm thử tích hợp CI: ưu tiên DNS nội bộ

CI thường cần stack API + database + cache + test runner trên cùng project. Test runner có thể gọi `api:3000`, `db:5432`, `cache:6379` qua network Compose **mà không publish các service này ra host**.

Ưu điểm:

- Giảm xung đột cổng giữa các job chạy song song trên cùng Docker Engine.
- Giảm bề mặt truy cập ngoài ý muốn của database/cache.
- Dùng tên service ổn định; không cần biết IP container hay host port được chọn.
- Có thể kết hợp `depends_on: condition: service_healthy` để phối hợp khởi tạo, sau đó dùng test runner trả exit code phù hợp.

Nếu runner ngoài Docker network cần truy cập API từ Docker host, có thể publish host port riêng cho **từng job**, hoặc dùng host port động rồi lấy giá trị bằng `docker compose port api 3000`. Dùng `-p` khác nhau cho từng job là cần thiết nhưng **không tự tránh xung đột host port** nếu nhiều job cùng publish `8080:3000`.

### 8.3. Triển khai trên một máy chủ: publish có chủ đích

Một cấu trúc thường gặp:

```text
Internet / mạng được phép
          |
          v
Reverse proxy / ingress trên host hoặc ở container
          |
          v
API service (network nội bộ)
          |
          +----> Database (không publish host port)
          +----> Redis (không publish host port)
```

Cổng nào được publish tùy vị trí reverse proxy và kiến trúc thực tế:

- Nếu reverse proxy chạy **ngoài Compose** trên host, nó cần một đường kết nối được hỗ trợ đến upstream (ví dụ port API chỉ bind loopback).
- Nếu reverse proxy chạy **trong Compose và chung network** với API, proxy có thể gọi `api:<container-port>`, còn chỉ proxy cần publish port ra host.
- Database và Redis nên giới hạn truy cập theo nguyên tắc tối thiểu. Kể cả không publish, vẫn cần authentication, secrets, network isolation, cấu hình quyền và backup dữ liệu.

**Không coi `expose` là firewall.** Để tách miền truy cập, cân nhắc tạo network riêng, hạn chế service được join network, kiểm soát inbound/outbound theo môi trường và dùng auth/TLS theo nhu cầu. Một cờ `internal: true` ở định nghĩa network có ý nghĩa về cô lập mạng với bên ngoài, **khác hoàn toàn** với `expose:` của service; kiểm tra tác động tới DNS, Internet egress và các dịch vụ cần cập nhật package trước khi áp dụng.

## 9. Các tình huống đặc biệt cần hiểu

### 9.1. Nhiều replica và host port cố định

Giả sử bạn muốn:

```bash
docker compose up -d --scale web=3
```

Nếu cả ba replica đều cố publish **cùng host IP:port `127.0.0.1:8080`**, Docker không thể bind một socket host cho ba container theo cách thông thường. Để scale, cần thiết kế cân bằng tải/reverse proxy phù hợp hoặc host port động (nếu bài toán yêu cầu mỗi replica có mapping riêng).

Đừng giải quyết việc scale bằng cách đặt `container_name` cố định cho service: `container_name` còn **ngăn Compose scale service vượt quá một container**.

### 9.2. `docker compose run` và `ports`

`docker compose run web ...` tạo một container **one-off** và theo mặc định **không publish các cổng của service**. Nếu thực sự muốn một container one-off dùng `ports` như cấu hình service, có tùy chọn `--service-ports` hoặc cấu hình publish phù hợp. Không nhầm `run` với `up` trong kiểm tra khả năng truy cập HTTP từ host.

### 9.3. `network_mode: host`

Trong chế độ mạng host (phụ thuộc nền tảng và hỗ trợ của Docker), container chia sẻ namespace mạng host thay vì dùng bridge network riêng như lab. Khi dùng host network mode, `ports` không có tác dụng ánh xạ theo kiểu bridge và cấu hình `ports` cùng `network_mode: host` không phải tổ hợp Compose hợp lệ.

Chế độ này không phải cách “sửa lỗi expose”; nó làm thay đổi giả định về DNS service, khả năng cô lập và bảo mật. Chỉ sử dụng khi có yêu cầu cụ thể, hỗ trợ nền tảng rõ ràng và kiểm thử kết nối đầy đủ.

### 9.4. Network riêng và network external

Hai service ở **hai network tách biệt** không tự tìm được nhau qua service name. Nếu hai Compose project cố ý dùng chung `external` network, một số service có thể tương tác qua network đó. Vì thế:

- `-p` quyết định định danh **project**, không tự tạo rào chắn tuyệt đối nếu bạn gắn chung tài nguyên.
- `ports` quyết định **publish ra host**, không quyết định membership network.
- `expose` không quyết định quyền truy cập giữa các network.

Thiết kế security boundary phải dựa vào network topology, authentication, firewall và cấu hình thực tế; không dựa chỉ vào ba ký hiệu trong YAML.

### 9.5. Port và protocol đúng chưa có nghĩa app ready

Docker có thể publish `8080:80` khi container được tạo, nhưng nếu Nginx chưa ready hoặc healthcheck lỗi, request vẫn thất bại. Với ứng dụng có PostgreSQL/Redis:

- `depends_on: condition: service_started` chỉ xét điều kiện khởi động.
- `depends_on: condition: service_healthy` đợi healthcheck nếu được khai báo phù hợp.
- Ứng dụng vẫn nên retry với timeout hợp lý vì phụ thuộc có thể mất kết nối trong lúc chạy.

Đừng dùng một lệnh “port đã mở” để thay thế smoke test/healthcheck của ứng dụng.

## 10. Chẩn đoán khi không truy cập được

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| `curl http://127.0.0.1:8094` bị từ chối | `web` chưa chạy, chưa ready, lỗi publish hoặc cổng host khác dự kiến | `docker compose ps`, `port web 80`, `logs web` |
| Host không truy cập được `cache:6379` | `cache` là tên DNS nội bộ Docker, không phải tên DNS host mặc định | Dùng `docker compose exec client ... cache 6379` trong network; chỉ publish khi có nhu cầu |
| Có `expose: 6379` nhưng host `localhost:6379` không kết nối | `expose` không publish host port | Kiểm tra `ps` và `docker compose port cache 6379` |
| `private-web` không khai báo `expose` nhưng `client` vẫn gọi được | Đây là hành vi bình thường của network Compose | Xác nhận hai service chung network và Nginx lắng nghe port 80 |
| `client` gọi `localhost:8094` thất bại | `localhost` là container `client`, không phải host hoặc `web` | Gọi `http://web:80` trên network chung |
| `client` gọi `web:8094` thất bại | `8094` là **host port**, không phải port Nginx trong container | Gọi `web:80` |
| DNS `web` không phân giải được từ container khác | Hai container không chung network hoặc service name sai | Kiểm tra `networks`, `config`, `nslookup web` từ client |
| DNS đúng nhưng kết nối bị từ chối | Ứng dụng chỉ listen `127.0.0.1` trong container hoặc sai container port | Kiểm tra socket/listen và cấu hình ứng dụng; bind `0.0.0.0` khi phù hợp |
| `up` báo “port is already allocated” | Host IP:port đã bị process/container khác bind | Đổi host port hoặc giải phóng **đúng** process/container gây xung đột |
| Service healthy nhưng test nghiệp vụ thất bại | Healthcheck chỉ kiểm tra điều kiện quá hẹp | Kiểm tra endpoint, auth/secret, database, migration và luồng nghiệp vụ |
| Hai CI job ảnh hưởng nhau | Cùng host port, project name hoặc network/volume external | Dùng project riêng, host port động/khác nhau, tránh shared resource không chủ đích |
| Chỉnh `ports` rồi `restart` nhưng mapping cũ còn | Restart không tạo lại container | `config` rồi `up -d` để áp dụng mapping mới |
| Truy cập được từ host nhưng không từ máy khác | Chỉ bind loopback, firewall, NAT hoặc mạng không cho phép | Kiểm tra host IP bind và chính sách truy cập; không mở rộng exposure vô ý |

### Bộ lệnh điều tra an toàn

```bash
# Mô hình Compose sau nội suy
docker compose -p ports-lab config

# Trạng thái, image và cột port mapping của service
docker compose -p ports-lab ps

# Địa chỉ host publish của container port 80
docker compose -p ports-lab port web 80

# DNS và HTTP từ chính container client trên network chung
docker compose -p ports-lab exec -T client nslookup web
docker compose -p ports-lab exec -T client wget -qO- http://web:80/

# Log và healthcheck qua trạng thái Compose
docker compose -p ports-lab logs --tail=50 web
docker compose -p ports-lab logs --tail=50 cache
```

Nếu dùng nhiều file `-f`, `--env-file` hoặc Docker context khác, hãy dùng **cùng bộ tham số** trong lệnh chẩn đoán như lúc chạy `up`. `config` có thể in giá trị nhạy cảm đã được nội suy; không đưa output chứa secrets vào nơi công khai.

## 11. Bài tập tự kiểm tra

### Bài 1. Đọc mapping

```yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:9010:3000"
```

Ứng dụng trong container lắng nghe `0.0.0.0:3000`. URL nào đúng khi chạy `curl` **trên Docker host**, và URL nào nên dùng từ service `test` nằm cùng network?

**Đáp án gợi ý:** Từ host dùng `http://127.0.0.1:9010`; từ `test` dùng `http://api:3000`. `9010` là host port, `3000` là container port. Image API là ví dụ minh họa, không tự chạy được nếu không có image hợp lệ.

### Bài 2. `expose` có mở host port không?

```yaml
services:
  db:
    image: postgres:16
    expose:
      - "5432"
```

Một developer muốn gọi `localhost:5432` từ host nhưng không kết nối được. Có phải `expose` đã “mở cổng” lỗi không?

**Đáp án gợi ý:** Không. `expose` không publish host port. Nếu API cùng network, hãy gọi `db:5432`. Nếu thật sự cần công cụ host truy cập DB, phải thiết kế publish rõ ràng (ưu tiên loopback và authentication phù hợp), không dùng `expose` thay thế `ports`.

### Bài 3. Không có cả hai trường mà vẫn gọi được

Service `worker` lắng nghe TCP port `5000` trên `0.0.0.0` nhưng không có `ports` hoặc `expose`. Service `api` thuộc cùng network có gọi được `worker:5000` không?

**Đáp án gợi ý:** Có thể, nếu tiến trình đang chạy và không có chặn mạng/ứng dụng. Docker network nội bộ cho phép các service liên lạc qua port đang lắng nghe mà không bắt buộc khai báo `expose`.

### Bài 4. Chỉ bind vào loopback bên trong container

Một API có `ports: ["8080:3000"]` nhưng process bên trong container chỉ lắng nghe `127.0.0.1:3000`. Vì sao request từ host hoặc container khác có thể lỗi?

**Đáp án gợi ý:** `ports` chuyển tiếp tới địa chỉ IP mạng của container, trong khi process chỉ nghe loopback **nội bộ container**. Cần sửa app để bind `0.0.0.0:3000` khi phù hợp; thêm `expose` không sửa được listener.

### Bài 5. Hai job CI chạy song song

Job A và B chạy trên cùng Engine, mỗi job có project name riêng nhưng đều có `ports: ["8080:80"]`. Có bảo đảm chạy song song không? Cách khác là gì?

**Đáp án gợi ý:** Không. Host port 8080 có thể xung đột dù project riêng. Nếu test runner cùng network, không cần publish. Nếu runner ở host, chọn host port riêng hoặc động rồi đọc bằng `docker compose port`.

### Bài 6. Đổi port cần làm gì?

Đang chạy `web` với `8094:80`. Bạn sửa thành `8095:80` và gọi `docker compose restart web`. Vì sao host vẫn báo mapping cũ?

**Đáp án gợi ý:** Restart không tạo container mới để áp dụng cấu hình mapping. Cần `docker compose up -d` với project/file đúng; kiểm tra `ps` và `port web 80`.

### Bài 7. Thiết kế stack production

Một stack có reverse proxy, API, PostgreSQL và Redis. Các service nằm trên network phù hợp, API cần kết nối DB/Redis, người dùng bên ngoài chỉ cần HTTPS của reverse proxy. Nên publish những cổng nào?

**Đáp án gợi ý:** Chỉ các cổng thật sự cần tiếp nhận từ ngoài, thường HTTPS của reverse proxy (và HTTP nếu có yêu cầu redirect), với firewall/TLS/auth phù hợp. Proxy gọi API qua network nội bộ; API gọi `db:5432` và `cache:6379`; không publish DB/Redis nếu không có nhu cầu cụ thể. Bảo vệ secrets và dữ liệu volume độc lập với việc khai báo `expose`.

## 12. Dọn lab và checklist

Kết thúc lab, nếu muốn giữ dữ liệu Redis thử nghiệm cho lần sau, dùng:

```bash
docker compose -p ports-lab down
```

`down` gỡ container và network thuộc project nhưng **giữ named volume `cache_data` theo mặc định**. Nếu chắc chắn dữ liệu của **riêng lab** được phép xóa, có thể dùng:

```bash
# Chỉ cho project lab; thao tác có thể xóa dữ liệu volume
docker compose -p ports-lab down --volumes
```

Đừng dùng `down --volumes` trong stack production chỉ để “đóng cổng”. Muốn ngừng publish một cổng, sửa `ports` và áp dụng bằng `up` với cấu hình mới; việc xóa dữ liệu là một quyết định hoàn toàn khác.

Tự kiểm tra kiến thức:

- [ ] Tôi phân biệt được **host IP**, **host port** và **container port** trong `ports`.
- [ ] Tôi hiểu `ports` publish host port, còn `expose` và Dockerfile `EXPOSE` **không** publish host port.
- [ ] Tôi biết container **không cần `expose`** vẫn có thể phục vụ service khác trên network chung.
- [ ] Tôi dùng tên service và **container port** khi kết nối giữa các container; không nhầm `localhost`.
- [ ] Tôi kiểm tra ứng dụng đang listen trên địa chỉ mạng phù hợp, đặc biệt là `0.0.0.0` khi cần nhận kết nối từ container khác.
- [ ] Tôi dùng `docker compose port` và `ps` để xác nhận mapping, không suy đoán chỉ từ cột `PORTS`.
- [ ] Tôi ưu tiên bind loopback cho công cụ phát triển chỉ dùng trên host, và bảo vệ access bằng các cơ chế mạng/ứng dụng khác.
- [ ] Tôi tránh host port cố định khi nhiều job CI chạy song song, hoặc chủ động cấp cổng riêng.
- [ ] Tôi biết `restart` không áp dụng ánh xạ `ports` mới; cần `up` và xác minh.
- [ ] Tôi không xem `expose` là firewall hay thay thế xác thực/secrets.
- [ ] Tôi hiểu cấu hình port không quản lý dữ liệu volume; đã có chính sách giữ/xóa/backup phù hợp.

**Ghi nhớ:** **`ports`** tạo đường truy cập từ Docker host đến cổng container; **`expose`** chỉ mô tả cổng nội bộ và **không publish ra host**. Với các service cùng Compose network, hãy dùng **DNS service + container port** và bảo đảm tiến trình lắng nghe trên địa chỉ thích hợp — **không cần khai báo `expose` để kết nối hoạt động**. Thiết kế đúng ranh giới này giúp ứng dụng nhiều container dễ kiểm thử, ít xung đột và hạn chế công khai service ngoài ý muốn.
