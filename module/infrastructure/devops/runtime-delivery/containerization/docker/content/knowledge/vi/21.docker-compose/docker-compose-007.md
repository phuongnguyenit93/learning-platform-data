# Giao tiếp giữa các service theo tên và mạng của project

Khi chạy một ứng dụng bằng Docker Compose, lập trình viên thường có nhiều service: `frontend`, `api`, `database`, `cache` hoặc `worker`. Mỗi service có thể được thực thi bởi một hoặc nhiều container, và mỗi container có thể được cấp một địa chỉ IP riêng. Nếu cấu hình frontend gọi tới IP của một container backend cụ thể, việc `docker compose up` tạo lại backend dễ khiến kết nối bị lỗi.

Compose giải quyết phần lớn nhu cầu giao tiếp trong **cùng một project** bằng cách tạo **mạng mặc định của project** và đăng ký **tên service trong DNS nội bộ**. Thay vì tìm IP động, container client thường gọi `http://api:8080` hoặc kết nối database bằng hostname `db` ở **cổng mà tiến trình thực sự lắng nghe trong container**.

Bài học thuộc chương **Docker Compose** của module Docker. Trọng tâm là cách một service tìm thấy service khác, quan hệ giữa tên service và các mạng của project, khi nào cần khai báo mạng riêng hoặc mạng external, và quy trình xử lý các lỗi DNS/port thường gặp. Bài liên hệ trực tiếp với Docker Engine, container networking, port publishing, healthcheck và cách tổ chức triển khai có thể tái tạo.

> **Phạm vi:** Ví dụ dùng Docker Compose CLI `docker compose` (Compose v2) với Linux containers và Docker Engine/Docker Desktop. Bài lab dùng image `python:3.13-alpine` và `busybox:1.36`, không cần tự viết source code. Các tên project `compose-net-lab`, `cross-back`, `cross-front` chỉ dành cho thực hành; không dùng chúng đè lên project hiện có.

## 1. Phân biệt project, service, container và network

Trong Compose, một file `compose.yaml` mô tả **dịch vụ và tài nguyên của một project**. Những khái niệm có liên quan nhưng không đồng nhất:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Project | `compose-net-lab` | Nhóm tài nguyên Compose được phân biệt bởi project name |
| Service | `api`, `client` | Định nghĩa workload và cấu hình thực thi; có thể có nhiều replica |
| Container | `compose-net-lab-api-1` | Instance thực tế được tạo từ service; tên cụ thể có thể khác giữa phiên bản/cấu hình |
| Network | `compose-net-lab_default` | Mạng do Compose quản lý, thường dùng bridge trên một Docker Engine |
| Endpoint | IP và kết nối của một container trên một network | Được tạo khi container tham gia network, có thể thay đổi khi recreate |
| Service name | `api` | Tên để những container ở **mạng chung** tìm nhau qua DNS |
| Port trong container | `8080` | Cổng mà ứng dụng server lắng nghe ở network namespace của nó |
| Host published port | `18080` | Cổng được ánh xạ trên Docker host bằng `ports` khi cần truy cập từ bên ngoài |

**Giao tiếp nội bộ Compose chủ yếu dựa vào tên service + container port, không dựa vào host published port.** Ví dụ, từ `client` gọi `http://api:8080` không cần service `api` khai báo `ports`.

```mermaid
flowchart LR
    HOST["Máy chạy Docker CLI<br/>hoặc người dùng"] -. "Chỉ qua published port nếu có" .-> API["Service api<br/>HTTP :8080"]
    subgraph PROJECT["Compose project: compose-net-lab"]
      subgraph NET["compose-net-lab_default"]
        CLI["Service client<br/>BusyBox"] -->|"DNS: api → IP hiện tại<br/>TCP :8080"| API
      end
    end
    ISO["Service isolated<br/>mạng khác"] -. "Không cùng network<br/>không thấy DNS api" .-> API
```

Nếu hai container không có network chung, **tên service của một container không được Compose tự công bố vào mọi network**. DNS của Docker được tổ chức theo phạm vi mạng mà endpoint tham gia.

## 2. Compose tạo mạng mặc định như thế nào?

Một cấu hình rất ngắn:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

Khi chạy `docker compose up -d`, Compose mặc định tạo một network `default` cho project và kết nối cả `api` lẫn `client` vào network đó. Với project tên `myapp`, network thường có tên **`myapp_default`**; một tên tương tự sẽ xuất hiện trong `docker network ls`.

Tương đương về mặt model Compose:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      default: {}
  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      default: {}

networks:
  default: {}
```

Đây là **hai biến thể minh họa tương đương**, không phải hai file phải dùng cùng lúc. Khi một service không khai báo `networks`, nó thường được nối với mạng `default`. Nếu service khai báo một **danh sách mạng cụ thể** nhưng không liệt kê `default`, đừng mặc định nó vẫn được nối với `default`.

### 2.1. Project name được xác định từ đâu?

Compose có thể suy tên project theo thư mục chứa file hoặc nhận tên từ cấu hình/CLI. Thứ tự ưu tiên thông dụng, từ cao xuống thấp:

1. Tham số `-p` / `--project-name` trong lệnh `docker compose`.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Trường `name:` ở cấp cao nhất của Compose model.
4. Tên thư mục chứa Compose file hoặc project directory theo quy tắc của Compose.
5. Tên thư mục hiện tại trong những trường hợp không chỉ định Compose file.

Ví dụ:

```bash
docker compose -p compose-net-lab config
docker compose -p compose-net-lab up -d
docker network ls
```

Khi đặt rõ `-p compose-net-lab`, tên mạng mặc định dự kiến là `compose-net-lab_default`, bất kể thư mục học viên đang làm bài tên gì (trừ khi cấu hình tùy chỉnh tên network).

**Lợi ích:** Hai project có thể cùng có service `api` mà không mặc nhiên tranh cùng mạng:

```text
Project dev
  Network dev_default
  DNS: api → api trong dev

Project staging
  Network staging_default
  DNS: api → api trong staging
```

Tên `api` chỉ có ý nghĩa khi truy vấn từ container ở **đúng network của project**. Project name giúp cô lập tài nguyên theo mặc định, **không phải chứng nhận an toàn tuyệt đối** nếu bạn chủ động dùng chung external network.

### 2.2. Kiểm tra tài nguyên do Compose tạo

```bash
docker compose -p compose-net-lab ps
docker compose -p compose-net-lab config
docker network inspect compose-net-lab_default
```

Các lệnh chỉ dùng khi project `compose-net-lab` đang được tạo/chạy. Mục `Containers` trong `docker network inspect` giúp biết các endpoint thực tế; Docker Compose còn gán labels như `com.docker.compose.project` và `com.docker.compose.network` để hỗ trợ xác định tài nguyên do project quản lý.

## 3. Docker DNS: gọi tên service thay vì tìm IP

Trên **user-defined bridge network**, Docker cung cấp khả năng phân giải DNS cho các container cùng mạng. Compose đăng ký service name để client tìm đúng endpoint mà không cần hardcode địa chỉ IP.

Ví dụ:

```text
Container của client:
  URL = http://api:8080/

Docker DNS nội bộ:
  api -> IP endpoint của service api trong mạng chung

TCP:
  client -> IP hiện tại của api:8080
```

**Các điều kiện để kết nối thực sự hoạt động:**

- Container phía client và phía server **chia sẻ ít nhất một network** có khả năng kết nối.
- Server **đang chạy và lắng nghe đúng cổng**; với dịch vụ gọi từ container khác, thông thường bind `0.0.0.0` hoặc interface thích hợp, không chỉ `127.0.0.1`.
- DNS trong client phân giải được tên `api` của network chung.
- Ứng dụng phía client gọi **container port** đúng (ví dụ `8080`), không lấy host port của `ports` làm cổng nội bộ.
- Chính sách firewall/network, authentication và giao thức ứng dụng cho phép request.

### 3.1. Localhost của ai?

`localhost` hoặc `127.0.0.1` khi chạy **bên trong container client** là loopback **của client**, không phải loopback của container `api` hay của Docker host. Vì vậy:

| Nơi phát yêu cầu | URL ví dụ | Ý nghĩa |
| --- | --- | --- |
| Container `client` | `http://api:8080/` | Tìm service `api` qua DNS ở network chung |
| Container `client` | `http://localhost:8080/` | Gọi chính container `client`, **không** gọi `api` |
| Container `api` | `http://127.0.0.1:8080/` | Gọi server ở cùng container |
| Docker host khi có mapping `127.0.0.1:18080:8080` | `http://127.0.0.1:18080/` | Gọi qua host published port |
| Máy người dùng khác | Hostname/IP và port được mở theo policy | Phụ thuộc firewall, binding, routing, TLS và nền tảng |

**Không sửa lỗi service DNS bằng cách đổi `http://api:8080` thành `http://localhost:8080` trong container client.** Cách đó hầu hết chỉ chuyển lỗi sang một địa chỉ khác.

### 3.2. Service name khác hostname và container_name

Trong Compose, **service name** `api` thường đủ để container khác trên cùng network tìm đến API. Không cần thêm:

```yaml
services:
  api:
    container_name: my-hardcoded-api
    hostname: custom-api-host
```

Hai trường trên có vai trò riêng. `hostname` thay đổi hostname của container; `container_name` ấn định tên container ở Engine. Dùng `container_name` khiến service **không thể scale lên nhiều container bằng Compose** theo cách thông thường. Dùng service name cho kết nối ứng dụng giúp giữ tính linh hoạt khi đổi replica hoặc tạo lại container.

## 4. Bài lab đầy đủ: API, client và isolated service

Chúng ta sẽ dùng một Compose project gồm:

- `api` chạy HTTP server trong `python:3.13-alpine`, lắng nghe `0.0.0.0:8080` và có healthcheck.
- `client` dùng BusyBox và `wget` để truy cập `api:8080`; cả hai ngầm tham gia `default`.
- `isolated` chạy BusyBox nhưng chỉ tham gia một network khác, **không có network chung với api**.

### 4.1. Viết compose.yaml

Tạo một thư mục thực hành riêng, đặt file `compose.yaml` với nội dung:

```yaml
services:
  api:
    image: python:3.13-alpine
    command:
      - python
      - -u
      - -m
      - http.server
      - "8080"
      - --bind
      - 0.0.0.0
      - --directory
      - /tmp
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/', timeout=2).close()"
      interval: 5s
      timeout: 3s
      start_period: 10s
      retries: 3

  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    depends_on:
      api:
        condition: service_healthy

  isolated:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - isolated_net

networks:
  isolated_net:
    driver: bridge
    internal: true
```

**Điều kiện của lab:** Docker có thể pull được các image public. `python -m http.server` phục vụ directory listing/trang đơn giản để minh họa HTTP 200; **không dùng HTTP server phát danh sách file này làm server production**. Không có `ports`, nên lab không chủ động publish cổng API ra host.

Lý giải cấu hình:

1. `api` và `client` **không khai báo networks**, nên được gắn vào `default` của project.
2. `isolated` chỉ gắn `isolated_net`, vì thế không tự được gắn vào `default`.
3. Healthcheck của `api` dùng Python standard library kiểm tra `127.0.0.1:8080` từ **bên trong API container**.
4. `depends_on: condition: service_healthy` giúp Compose đợi API healthcheck đạt trước khi start client. Nó **không tạo network link** và không thay thế cơ chế reconnect khi API lỗi về sau.
5. `internal: true` hạn chế network `isolated_net` khỏi các kết nối bên ngoài network theo thiết kế Docker, nhưng bản thân service `isolated` vẫn tồn tại và có thể được quản trị từ Docker host có quyền.

### 4.2. Kiểm tra model rồi khởi chạy

Trong **thư mục chứa compose.yaml**:

```bash
docker compose -p compose-net-lab config
docker compose -p compose-net-lab up -d
docker compose -p compose-net-lab ps
docker network ls
```

Kết quả dự kiến: `api` chuyển `healthy` sau khi HTTP server sẵn sàng, `client` chạy `sleep`, `isolated` cũng chạy. Tên network được tạo thường gồm `compose-net-lab_default` và `compose-net-lab_isolated_net`.

**Không gọi Compose `healthy` là bảo đảm mọi nghiệp vụ đã sẵn sàng**: healthcheck hiện tại chỉ yêu cầu Python HTTP server trả 200 ở `/`.

### 4.3. Client gọi API qua tên service

```bash
docker compose -p compose-net-lab exec -T client \
  wget -qO- http://api:8080/
```

Kết quả mong đợi là một phản hồi **HTTP 200**, thường chứa trang HTML liệt kê nội dung thư mục `/tmp` của API container. Đây không phải kết quả cố định theo từng byte; nội dung listing thay đổi theo file có trong thư mục.

Kiểm tra DNS trực tiếp:

```bash
docker compose -p compose-net-lab exec -T client nslookup api
docker network inspect compose-net-lab_default
```

`nslookup api` trả IP mà Docker DNS đăng ký cho API trên network chung. `docker network inspect` cho thấy container tham gia network. IP thực tế thay đổi theo máy và thời điểm; **không sao chép IP đó vào cấu hình ứng dụng**.

### 4.4. Client dùng localhost sẽ không gọi API

Thử từ chính client:

```bash
docker compose -p compose-net-lab exec -T client sh -c \
  'if wget -qO- http://127.0.0.1:8080/ >/dev/null 2>&1; then echo "unexpected-local-server"; else echo "localhost-is-client"; fi'
```

Kết quả thường là `localhost-is-client` vì service `client` chỉ đang chạy `sleep`, không mở HTTP listener cổng 8080. **Đừng coi dòng output ví dụ này là kết quả được bảo đảm trên mọi image**, nếu bạn sửa image và chạy server trong client thì loopback có thể trả kết quả khác.

### 4.5. Isolated service không tự thấy DNS api

Thử kiểm tra tên từ service ở **mạng riêng**:

```bash
docker compose -p compose-net-lab exec -T isolated sh -c \
  'if nslookup api >/dev/null 2>&1; then echo "check-dns-configuration"; else echo "api-not-resolved-in-isolated-net"; fi'

docker network inspect compose-net-lab_isolated_net
docker network inspect compose-net-lab_default
```

Trong cấu hình lab tiêu chuẩn, `api` không được Docker DNS công bố trên `isolated_net`. Lệnh `nslookup` có thể chịu ảnh hưởng cấu hình DNS bên ngoài tùy môi trường, nên **bằng chứng quyết định** là `docker network inspect`: hai service **không có network chung**. Các network policy hoặc host-level routing ngoài bài lab có thể tạo đường đi khác; không suy ra một mệnh đề an toàn tuyệt đối từ một lệnh DNS.

### 4.6. Đọc endpoint của từng service

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' \
  "$(docker compose -p compose-net-lab ps -q api)"

docker inspect --format '{{json .NetworkSettings.Networks}}' \
  "$(docker compose -p compose-net-lab ps -q client)"

docker inspect --format '{{json .NetworkSettings.Networks}}' \
  "$(docker compose -p compose-net-lab ps -q isolated)"
```

Trong `NetworkSettings.Networks`, mỗi khóa đại diện một network mà container đã tham gia. Các trường như `IPAddress`, `Gateway`, `Aliases` hoặc endpoint ID giúp xác nhận **cấu hình thực tế**, không chỉ cấu hình YAML trên giấy.

### 4.7. Dọn bài lab

Sau khi kết thúc:

```bash
docker compose -p compose-net-lab down
```

Lệnh trên dừng/xóa container và các network do project Compose quản lý khi không còn endpoint; nó **không mặc nhiên xóa volume dữ liệu**. Không dùng `docker compose down -v` hoặc `docker network prune` trên Docker host dùng chung chỉ để dọn thí nghiệm DNS.

## 5. Cổng nội bộ, expose và ports: giao tiếp theo tên dùng cổng nào?

Giả sử service API vẫn lắng nghe cổng 8080 bên trong container. Bạn muốn truy cập từ host ở cổng 18080:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:18080:8080"

  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
```

Trong cấu hình này:

| Nguồn gọi | Địa chỉ đúng | Vì sao? |
| --- | --- | --- |
| Container `client` | `http://api:8080/` | Docker DNS trả endpoint API, dùng **container port** |
| Máy Docker host | `http://127.0.0.1:18080/` | `ports` publish loopback host 18080 → container 8080 |
| Container `client` gọi `api:18080` | **Thông thường sai** | 18080 là host port, API không lắng nghe cổng 18080 trong container |
| Container `client` gọi `localhost:18080` | **Sai mục tiêu** | Localhost là client, không phải host |

**Không cần `ports` để các service trên cùng network truy cập nhau.** Khi gắn `ports`, bạn làm thay đổi khả năng tiếp cận **qua Docker host**; nên giới hạn host IP, firewall và access policy theo nhu cầu.

### 5.1. expose không phải firewall

`expose` của Compose và `EXPOSE` của Dockerfile dùng để **mô tả cổng ứng dụng dự kiến dùng**. Ví dụ:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    expose:
      - "8080"
```

Điều này **không tự tạo host port**. Và cũng **không chặn** container trên mạng chung truy cập các cổng khác mà API thực sự đang lắng nghe, nếu network policy cho phép. Muốn kiểm soát truy cập, phải dùng phân tách network, firewall/chính sách và xác thực ứng dụng thích hợp.

### 5.2. Server phải listen trên interface phù hợp

Nếu Python API chỉ bind `127.0.0.1:8080` trong API container, chính API có thể gọi `127.0.0.1:8080` thành công nhưng client khác trên network **không kết nối được qua IP endpoint API**. Vì thế ví dụ lab chủ động dùng:

```bash
python -u -m http.server 8080 --bind 0.0.0.0
```

Điều kiện *listen interface* khác với điều kiện *DNS thành công*: `nslookup api` có thể trả IP đúng nhưng TCP vẫn báo `Connection refused`.

## 6. Service được recreate: IP đổi, tên vẫn giữ

Compose quản lý **service name** như một định danh logic. Khi chạy `docker compose up -d` sau thay đổi cấu hình/image, Compose có thể xóa container cũ và tạo container mới với **IP khác** nhưng vẫn đăng ký **cùng tên service** trên network.

```mermaid
sequenceDiagram
    participant C as Client
    participant DNS as Docker DNS
    participant A1 as API container cũ
    participant A2 as API container mới
    C->>DNS: Resolve api
    DNS-->>C: 172.x.x.5
    C->>A1: TCP :8080
    Note over A1,A2: Compose recreate API
    A1-->>C: Connection bị đóng / mất endpoint
    C->>DNS: Resolve lại api
    DNS-->>C: 172.x.x.9
    C->>A2: Kết nối lại TCP :8080
```

IP trong sơ đồ chỉ để minh họa, **không phải địa chỉ được đảm bảo**. Vì thế:

- Không ghi IP của API trong `environment`, code hay file cấu hình được deploy lâu dài.
- Với HTTP clients và database pools, cần **timeout, reconnect/retry có giới hạn, phân giải lại DNS** khi kết nối cũ bị mất.
- Không coi việc một request đang mở tới container cũ sẽ được Docker tự chuyển sang container mới.
- Một ứng dụng cache DNS quá lâu có thể tiếp tục gọi IP cũ; kiểm tra chính sách resolver và connection pooling của runtime.
- `depends_on` chỉ xử lý **một phần thứ tự khởi động**, không tự triển khai retry cho mọi sự cố sau khi service đã chạy.

### 6.1. Bài tập quan sát recreate

Sau khi chạy lại project lab ở mục 4:

```bash
docker compose -p compose-net-lab ps -q api
docker inspect --format '{{json .NetworkSettings.Networks}}' \
  "$(docker compose -p compose-net-lab ps -q api)"

# Tạo lại riêng API khi thực hành, không áp dụng lên production.
docker compose -p compose-net-lab up -d --force-recreate api

docker compose -p compose-net-lab ps -q api
docker compose -p compose-net-lab exec -T client \
  wget -qO- http://api:8080/
```

Bạn có thể thấy container ID/IP thay đổi; IP mới **có thể vô tình giống IP cũ** nếu Docker IPAM tái sử dụng địa chỉ, vì thế đừng lấy tiêu chí “bắt buộc khác IP” làm điều kiện thành công. Điều cần xác nhận là **client vẫn có thể dùng tên `api` sau khi backend được tạo lại**, khi server đã ready.

## 7. Mạng tự định nghĩa: kiểm soát service nào nhìn thấy nhau

Mạng mặc định rất thuận tiện nhưng trong ứng dụng lớn có thể cần tách **frontend** và **backend**. Compose cho phép khai báo nhiều mạng ở cấp cao nhất và gắn từng service vào một hoặc nhiều mạng:

```yaml
services:
  frontend:
    image: nginx:alpine
    networks:
      - front

  gateway:
    image: nginx:alpine
    networks:
      - front
      - back

  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      - back

  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - back

networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true
```

Đây là **sơ đồ cấu hình topology**, không có nghĩa hai Nginx container ví dụ đã được cấu hình proxy request sang API; cần cấu hình reverse proxy riêng để `gateway` thực sự chuyển tiếp HTTP.

```mermaid
flowchart LR
    subgraph FRONT["Network front"]
      F["frontend"]
      G1["gateway: endpoint front"]
    end
    subgraph BACK["Network back — internal"]
      G2["gateway: endpoint back"]
      A["api"]
      W["worker"]
    end
    G1 --- G2
    G2 -->|"api:8080"| A
    W -->|"api:8080"| A
    F -. "Không có chung back network" .-> A
```

**Phạm vi kết nối:**

- `worker` và `gateway` chia sẻ `back`, có thể gọi `api:8080` nếu API hoạt động.
- `frontend` chỉ ở `front`, không tự nhìn thấy DNS `api` trên `back`.
- `gateway` nằm trên **hai mạng**, vì vậy có đường tiếp cận cả hai; nếu bị compromise, quyền mạng của nó rộng hơn frontend đơn thuần.
- `internal: true` tạo mạng cô lập khỏi kết nối bên ngoài theo mô hình network, nhưng một service **còn tham gia mạng khác** vẫn có đường khác để ra ngoài. Không coi `internal` là toàn bộ kiến trúc zero-trust.

**Đừng thêm tất cả service vào mọi mạng chỉ để DNS luôn hoạt động.** Mạng chung nên phản ánh đúng nhu cầu giao tiếp và phân tách bề mặt tiếp cận.

### 7.1. Mặc định không tự gắn khi khai báo networks

Nếu service có:

```yaml
services:
  api:
    image: python:3.13-alpine
    networks:
      - back
```

thì service tham gia `back` và **không tự đồng thời tham gia `default`**. Muốn tham gia cả hai, khai báo:

```yaml
services:
  api:
    image: python:3.13-alpine
    networks:
      - back
      - default

networks:
  back: {}
  default: {}
```

Như vậy, việc thêm `networks` không chỉ là đặt nhãn: nó **thay đổi network membership**, phạm vi DNS và khả năng tiếp cận.

## 8. Alias DNS trong phạm vi từng network

Ngoài tên service `api`, Compose có thể đăng ký **alias theo từng network**. Ví dụ service API được đặt alias `internal-api` trên mạng backend:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0"]
    networks:
      back:
        aliases:
          - internal-api

  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - back

networks:
  back:
    driver: bridge
```

Trong network `back`, `worker` có thể gọi cả `http://api:8080/` và `http://internal-api:8080/`. Alias **không phải DNS toàn cục** và không tự xuất hiện trên những mạng khác mà API không tham gia.

Một service có thể có **alias khác nhau trên hai mạng**. Cũng có thể có nhiều service/container cùng khai báo một alias; khi đó Compose specification **không bảo đảm alias luôn trả về một container cụ thể**. Không dùng alias chia sẻ như một giải pháp cân bằng tải chắc chắn hoặc làm định danh độc nhất cho database writer.

### 8.1. Khi nào dùng alias?

Alias phù hợp khi một service cần giữ tên kết nối ổn định trong phạm vi một network, ví dụ ứng dụng cũ mong `db-internal` nhưng service trong Compose đặt tên `postgres`. Tuy vậy, nếu chỉ cần client kết nối trực tiếp tới service khác cùng project, **tên service thường đơn giản và dễ bảo trì nhất**.

## 9. Hai Compose projects muốn nói chuyện với nhau

Theo mặc định, project A và project B có **default networks riêng**. Container trong project A không tự biết DNS `api` của project B. Khi thực sự cần giao tiếp **giữa các project trên cùng Docker daemon**, một cách được Docker Compose hỗ trợ là dùng **external network được tạo trước** rồi gắn services từ hai project vào đó.

### 9.1. Ví dụ external network

Tạo một network dành riêng cho lab (thao tác này thực hiện trên Docker host của bạn, không liên quan các project khác):

```bash
docker network create compose-cross-lab
```

Trong thư mục lab, tạo file `backend.compose.yaml`:

```yaml
services:
  api:
    image: python:3.13-alpine
    command: ["python", "-u", "-m", "http.server", "8080", "--bind", "0.0.0.0", "--directory", "/tmp"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: compose-cross-lab
```

Tạo file thứ hai `frontend.compose.yaml`:

```yaml
services:
  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    networks:
      - shared

networks:
  shared:
    external: true
    name: compose-cross-lab
```

Chạy với **hai project name khác nhau**:

```bash
docker compose -p cross-back -f backend.compose.yaml up -d
docker compose -p cross-front -f frontend.compose.yaml up -d

docker compose -p cross-front -f frontend.compose.yaml exec -T client \
  wget -qO- http://api:8080/

docker network inspect compose-cross-lab
```

Hai service đều gắn vào network `compose-cross-lab`, nên DNS nội bộ có thể phân giải `api` từ `client`. Việc `api` ở project khác **không làm service name thành hostname Internet**; nó chỉ có nghĩa các endpoint cùng hiện diện trên network shared.

Dọn đúng project và network lab:

```bash
docker compose -p cross-front -f frontend.compose.yaml down
docker compose -p cross-back -f backend.compose.yaml down
docker network rm compose-cross-lab
```

**Lưu ý:** Compose không xóa external network khi `down`; đó là lý do lệnh `docker network rm` tách riêng và chỉ nên dùng khi chắc chắn không còn endpoint/dịch vụ nào ngoài lab đang sử dụng nó.

### 9.2. External network có rủi ro gì?

Khi thêm service từ nhiều project vào một external network, bạn **mở rộng phạm vi truy cập và DNS** giữa các project đó. Nếu cả hai project đều có service hoặc alias `api` trên cùng network, tên có thể trở nên mơ hồ. Nên xác định chủ sở hữu network, quy ước tên/alias, phân quyền Docker host, firewall và chính sách truy cập ở tầng ứng dụng.

External network cũng **không tự truyền dữ liệu qua hai Docker daemons khác nhau**. Nếu các project nằm trên hai máy Engine độc lập, một network bridge cùng tên ở mỗi host vẫn là **hai network khác nhau**. Kết nối multi-host đòi hạ tầng overlay/routing hoặc endpoint được công bố và bảo vệ phù hợp.

## 10. Scale service và cơ chế phân giải DNS

Compose cho phép tăng số container của một service (nếu service không bị giới hạn bởi những cấu hình không thể scale):

```bash
# Ví dụ khi chạy project lab và API không có container_name/host port cố định.
docker compose -p compose-net-lab up -d --scale api=2

docker compose -p compose-net-lab ps api
docker compose -p compose-net-lab exec -T client nslookup api
```

Khi có nhiều replica `api` cùng network, DNS có thể trả nhiều địa chỉ hoặc thay đổi thứ tự/đích giữa các truy vấn. **Không coi một lần `nslookup` là cơ chế điều phối tải đầy đủ**; behavior còn phụ thuộc client resolver và cách TCP/HTTP connection pooling được triển khai. Nếu cần cân bằng tải, session stickiness hoặc health-aware routing, dùng một reverse proxy/load balancer/service discovery phù hợp.

**Tránh `container_name` cho service cần scale**, vì Compose không scale service đó vượt quá một container khi trường này được khai báo. Cũng cần tránh dùng cùng một host published port cố định cho tất cả replicas, vì có thể xung đột cổng trên host.

### 10.1. Vì sao danh sách IP không được xem là tài liệu cấu hình?

Khi scale, restart hoặc recreate, endpoint của container thay đổi. Cách đúng là thiết kế client để **truy cập tên service và chịu được reconnect**. Có trường hợp DNS cache hay keep-alive khiến client tiếp tục dùng một địa chỉ cũ, nên ngoài Compose còn cần cấu hình timeout, retry, circuit breaker và monitoring tùy yêu cầu.

## 11. depends_on và healthcheck chỉ giải quyết thứ tự, không tạo kết nối

Một service có thể khai báo:

```yaml
services:
  worker:
    image: busybox:1.36
    command: ["sleep", "3600"]
    depends_on:
      api:
        condition: service_healthy
```

Nhưng việc `worker` có `depends_on` với `api` **không tự gắn worker vào network của api**, cũng không giải quyết trường hợp API chưa lắng nghe trên interface/cổng đúng.

| Cơ chế | Vai trò | Không bảo đảm |
| --- | --- | --- |
| `depends_on: [api]` | Thứ tự tạo/khởi động service phụ thuộc | API đã ready hoặc client có network chung |
| `condition: service_healthy` | Đợi healthcheck API đạt trước khi khởi động dependency | API không hỏng về sau hoặc tự retry khi lỗi |
| `networks: [back]` | Cấp network membership cho service | Ứng dụng đã authenticate hoặc port đã mở |
| `ports` | Publish cổng ra Docker host | Dịch vụ nội bộ bắt buộc dùng host port |
| `healthcheck` | Đo điều kiện mà probe thiết kế | Toàn bộ hệ thống end-to-end luôn sẵn sàng |

Vì vậy pipeline triển khai cần **cả** topology chính xác, health/readiness, quyền truy cập, retry/reconnect và khả năng quan sát; không có một trường Compose duy nhất thay thế tất cả.

## 12. Những trường hợp không áp dụng service-name DNS mặc định

### 12.1. network_mode host hoặc none

```yaml
services:
  diagnostic-host:
    image: busybox:1.36
    command: ["sleep", "3600"]
    network_mode: host

  diagnostic-offline:
    image: busybox:1.36
    command: ["sleep", "3600"]
    network_mode: none
```

Đây là mẫu minh họa, **không phải yêu cầu chạy trong lab**. `network_mode: host` dùng stack mạng của host trên nền tảng hỗ trợ; service-name DNS của Compose theo bridge network **không áp dụng như bình thường**, và `ports` không hoạt động theo cách publish riêng. `network_mode: none` tắt kết nối mạng thông thường của container.

Compose **không cho kết hợp** `network_mode` và `networks` trong cùng một service theo Compose specification. Đừng cố sửa bằng cách thêm `networks: [default]` nếu service đang được cấu hình `network_mode: host`.

### 12.2. Gọi dịch vụ trên Docker host

Khi cần container truy cập một ứng dụng chạy **trực tiếp trên host**, hostname đó không phải tên service Compose. Docker Desktop thường hỗ trợ `host.docker.internal` trong môi trường được hỗ trợ. Một số Docker Engine Linux có thể cấu hình mapping host-gateway:

```yaml
services:
  client:
    image: busybox:1.36
    command: ["sleep", "3600"]
    extra_hosts:
      - "host.docker.internal:host-gateway"
```

**Đây là một cơ chế khác**, không thay thế `http://api:8080` khi API là service Compose trên network chung. Ngoài ra, `host.docker.internal` chỉ giải quyết cách tìm địa chỉ host, **không bảo đảm dịch vụ host lắng nghe ở interface có thể truy cập hoặc được firewall cho phép**.

### 12.3. Lúc docker build không phải lúc docker compose up

Lệnh `RUN` trong Dockerfile thực thi **trong builder**, không mặc nhiên nằm ở mạng runtime `PROJECT_default` của các service Compose. Bởi vậy:

```dockerfile
# Ví dụ thiết kế sai khi phụ thuộc runtime service name trong build.
FROM alpine:3.22
RUN wget -qO- http://api:8080/
```

Thường **không thể** giả định tên `api` sẽ phân giải trong một bước build như khi chạy `docker compose exec client ...`. Nên tách rõ build-time dependencies (package registry, Git, artifacts qua BuildKit secrets/SSH) và runtime networking của Compose.

## 13. Chẩn đoán lỗi DNS và kết nối giữa các service

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra hoặc sửa |
| --- | --- | --- |
| `Name or service not known` với hostname `api` | Không cùng network, sai tên service, service chưa tạo hoặc custom DNS không phù hợp | `docker compose config`, `network inspect`, `nslookup api` từ client |
| Dùng `localhost` để kết nối service khác | Loopback thuộc container client | Dùng `api:CONTAINER_PORT` trên network chung |
| DNS trả đúng IP nhưng `Connection refused` | API chưa lắng nghe cổng hoặc chỉ bind `127.0.0.1` | Kiểm tra API logs và listener, sửa bind interface |
| API HTTP trả 404 | Truy cập ứng dụng được, nhưng URL/path không tồn tại | Kiểm tra route/base path, không sửa Docker network |
| Host gọi API được nhưng client container không gọi được | Host port mapping hoạt động, nhưng client không cùng network hoặc dùng sai URL | Kiểm tra networks và `api:CONTAINER_PORT` |
| Client gọi `api:18080` thất bại | 18080 là host port, 8080 là container port | Dùng `api:8080` |
| Hai service cùng project nhưng không tìm được nhau | Một service đã khai báo riêng `networks`, không còn ở `default` | Cho cả hai tham gia ít nhất một mạng chung |
| Hai project cùng có `api` nhưng không thấy nhau | Mỗi project có `PROJECT_default` riêng | Dùng external network có kiểm soát nếu thực sự cần |
| Tên DNS trỏ bất định sau khi thêm service khác | Alias bị dùng chung trên cùng network | Đổi alias độc nhất theo chức năng |
| Service bị mất kết nối sau recreate | IP container đã đổi, connection pool giữ IP/connection cũ | Re-resolve DNS, retry/reconnect, giới hạn DNS cache |
| Client có kết nối nhưng lỗi authorization | Network hoạt động; service từ chối do credentials/quyền | Điều tra authentication ở tầng ứng dụng, không mở thêm network tùy tiện |
| `depends_on` đã có mà API vẫn lỗi | Thứ tự khởi động không đồng nghĩa readiness hoặc network đúng | Dùng healthcheck, condition, retry và network chung |
| Scale API thất bại | `container_name` hoặc host port tĩnh gây xung đột | Bỏ hardcoded container name, thiết kế publish/load balancer phù hợp |
| Container trên `internal` network không ra Internet | Hành vi phù hợp isolation của network | Chỉ thêm network phù hợp nếu workload được phép egress |
| `docker network inspect` không có project network | Project chưa up, sai `-p`, mạng đã xóa hoặc tên custom | `docker compose ls`, `docker compose config`, `docker network ls` |
| Một số lệnh chạy từ Windows/Mac bị sai path/host | Docker CLI nằm trên host, Docker daemon chạy trong VM/WSL | Xác nhận context, network driver và phương thức truy cập đúng nền tảng |

### 13.1. Quy trình kiểm tra theo tầng

```mermaid
flowchart TD
    A["Client không gọi được service khác"] --> B{"Service và container đích đang chạy?"}
    B -->|"Không"| C["compose ps/logs, healthcheck, startup"]
    B -->|"Có"| D{"Có network chung?"}
    D -->|"Không"| E["Compose networks, network inspect"]
    D -->|"Có"| F{"DNS resolve đúng service name?"}
    F -->|"Không"| G["Service name/alias, client DNS settings"]
    F -->|"Có"| H{"Đúng CONTAINER_PORT và listener?"}
    H -->|"Không"| I["Bind 0.0.0.0, port, process và logs"]
    H -->|"Có"| J["HTTP response, auth, TLS, application"]
```

Các lệnh mẫu trên project lab (khi nó còn chạy):

```bash
docker compose -p compose-net-lab config
docker compose -p compose-net-lab ps
docker compose -p compose-net-lab logs --tail=30 api
docker network inspect compose-net-lab_default
docker compose -p compose-net-lab exec -T client nslookup api
docker compose -p compose-net-lab exec -T client wget -qO- http://api:8080/
```

**Khi DNS phân giải được tên nhưng HTTP thất bại**, chuyển sang kiểm tra ứng dụng, cổng, protocol và readiness; không tiếp tục thay network bằng phỏng đoán. **Khi hai container không có network chung**, sửa `services.<service>.networks` trước khi thử thay DNS server của Docker Engine.

## 14. Bảo mật, vận hành và khả năng tái tạo

- **Mạng dùng chung là một miền tiếp cận:** container trên cùng user-defined network có thể thử kết nối tới port mà service khác đang lắng nghe. Đừng xem DNS service name như cơ chế cấp quyền.
- **Không publish database ra host nếu không cần:** `db:5432` giữa hai service cùng network có thể đủ; host port chỉ nên được mở khi có yêu cầu được phê duyệt.
- **Phân tách front/back:** gắn mỗi service vào network tối thiểu nó cần. Một gateway trên cả hai network có phạm vi truy cập rộng hơn.
- **External network được dùng có chủ đích:** để hai project giao tiếp, nhưng phải kiểm soát ai có thể attach, tránh trùng alias và tránh lộ dịch vụ nội bộ.
- **Không dùng container IP làm API contract:** Compose có thể recreate service và IP thay đổi. Dùng service name, client retry/reconnect và monitoring.
- **Giữ cấu hình khai báo:** khi topology đổi, sửa `compose.yaml` và thực hiện `docker compose up -d` có kiểm soát; thao tác `docker network connect` thủ công trên container Compose-managed không tự được ghi ngược vào YAML và có thể mất khi recreate.
- **TLS và xác thực vẫn cần thiết:** network bridge không tự làm các yêu cầu giữa service được mã hóa hoặc chứng thực; token/secret phải được quản lý bằng cơ chế phù hợp.
- **Kiểm tra startup/readiness:** dùng healthcheck và `service_healthy` khi cần, nhưng ứng dụng vẫn phải xử lý dependency bị gián đoạn.
- **Đánh giá môi trường chạy:** Docker Desktop/WSL, remote Docker Engine, rootless mode hoặc overlay/multi-host có thể có khác biệt so với lab user-defined bridge trên một daemon.
- **Không đặt credentials trong URL/log:** khi debug DNS và HTTP, đừng in bearer token, cookie hoặc mật khẩu ra kênh công khai.

## 15. Checklist vận hành và câu hỏi tự đánh giá

### 15.1. Checklist trước khi deploy Compose project

1. Xác định **project name** rõ ràng để không trộn môi trường `dev`, `staging` và `production`.
2. Kiểm tra `docker compose config` không có lỗi và phản ánh đúng network membership cho từng service.
3. Chắc chắn client và server cần nói chuyện có **ít nhất một network chung**.
4. Ứng dụng server đang lắng nghe trên **địa chỉ và container port** phù hợp, không chỉ loopback nội bộ nếu client ở container khác.
5. Cấu hình kết nối dùng **service name** (hoặc alias đã quản lý), không dùng IP endpoint tĩnh.
6. Chỉ khai báo `ports` khi cần host/external access; bảo vệ bằng bind address, firewall và auth/TLS.
7. Phân biệt `expose` và `ports`; không dùng `EXPOSE` làm firewall.
8. Nếu service phụ thuộc trạng thái sẵn sàng, khai báo healthcheck và `depends_on: condition: service_healthy` có chủ đích, đồng thời vẫn có retry/reconnect.
9. Tách mạng nội bộ/ngoại vi bằng Compose networks, kiểm soát external shared networks và alias collisions.
10. Có quan sát `docker compose ps/logs`, `docker network inspect` và kiểm thử HTTP/DNS từ **chính client container**.
11. Kiểm tra service vẫn kết nối được sau recreate/scale, không giữ IP cũ hoặc hardcode `container_name` vô cớ.
12. Dọn tài nguyên theo đúng project, tránh `down -v` hoặc `network prune` trên host có dữ liệu quan trọng.

### 15.2. Câu hỏi suy luận

1. Vì sao trong cùng Compose project, `http://api:8080` thường hoạt động mà không cần `ports`?
2. Sự khác biệt giữa **service**, **container** và **network của project** là gì?
3. Docker Compose xác định tên `PROJECT_default` dựa trên những thông tin nào?
4. Vì sao `localhost:8080` trong `client` không phải container `api`?
5. Một service đã khai báo `networks: [back]` có tự nằm trong mạng `default` hay không?
6. Nếu API dùng `ports: ["127.0.0.1:18080:8080"]`, container client nên gọi `api:8080` hay `api:18080`? Vì sao?
7. `expose: ["8080"]` có bảo đảm chặn những cổng khác không?
8. Docker có thể thay IP của API sau recreate; tại sao service name vẫn hữu ích và ứng dụng cần điều chỉnh DNS caching/retry thế nào?
9. Vì sao `depends_on: condition: service_healthy` không giải quyết vấn đề hai service không có network chung?
10. Alias `internal-api` được cấu hình trong `back` có tự hoạt động trong `front` không?
11. Hai Compose projects khác nhau cần giao tiếp qua DNS nội bộ: cách dùng external network có những điều kiện và rủi ro nào?
12. Vì sao service có `container_name` cố định khó scale nhiều replica?
13. Trong mô hình front/back, vì sao service `gateway` tham gia cả hai mạng cần có quy tắc bảo mật chặt hơn?
14. Khi `docker build` gọi `http://api:8080` thất bại, vì sao điều đó không chứng minh Compose runtime DNS cũng hỏng?

### 15.3. Bài tập vận dụng

1. Chạy lab ở mục 4, kiểm tra `api` và `client` thuộc `compose-net-lab_default`, còn `isolated` chỉ ở `compose-net-lab_isolated_net`.
2. Từ `client`, so sánh `wget http://api:8080/` với `wget http://127.0.0.1:8080/`.
3. Đọc `docker inspect` để ghi lại IP của API, recreate service rồi xác nhận vẫn gọi được bằng service name.
4. Thêm `ports` publish loopback host để thử bằng `curl` từ host, đồng thời xác nhận client vẫn dùng container port.
5. Chuyển `api` sang một network khác mà `client` không tham gia; kiểm tra DNS từ phía client rồi sửa bằng cách thêm network chung.
6. Đặt alias `internal-api` trên `back` và xác nhận chỉ client cùng back network phân giải được.
7. Tạo external network bài lab, cho hai project khác nhau cùng kết nối; xác minh DNS và dọn đúng external network sau khi hai project đã down.
8. Giải thích trường hợp DNS phân giải đúng nhưng HTTP không kết nối được do ứng dụng chỉ bind `127.0.0.1` trong server container.

## Tài liệu tham khảo

- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): default project network, service-name DNS, dynamic IP, port mapping và networks giữa projects.
- [Docker Compose Specification — Networks](https://docs.docker.com/reference/compose-file/networks/): top-level `networks`, `default`, `internal`, `external` và `name`.
- [Docker Compose Specification — Services](https://docs.docker.com/reference/compose-file/services/): `services.<name>.networks`, aliases, `ports`, `expose` và `container_name`.
- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): cách đặt tên project và thứ tự ưu tiên `-p`, env, `name` và tên thư mục.
- [Docker Docs — Control startup order](https://docs.docker.com/compose/how-tos/startup-order/): `depends_on` và điều kiện `service_healthy`.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): DNS giữa container, user-defined bridge và phân tách network.
- [Docker CLI — docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/): xem các endpoint/container tham gia network.
- [Docker CLI — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): tạo/recreate service và cập nhật trạng thái project.
