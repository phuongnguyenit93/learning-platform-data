# Phân biệt localhost trong container với host và container khác

Trong chương **Mạng và phân giải tên**, một lỗi Docker Compose rất thường gặp là ứng dụng trong container cố kết nối database bằng `localhost:5432` hoặc Redis bằng `127.0.0.1:6379`, dù database/Redis chạy ở **container khác**. Địa chỉ nhìn có vẻ hợp lý, nhưng `localhost` luôn chỉ **chính không gian mạng nơi tiến trình đang chạy**. Vì vậy, `localhost` trong container ứng dụng không tự trỏ tới máy host, cũng không trỏ tới container database.

Bài này giúp bạn trả lời chính xác ba câu hỏi: **đang đứng ở đâu**, **muốn kết nối tới tiến trình nào**, và **đích nằm trong network nào**. Sau đó, bạn sẽ dựng một stack Docker Compose có API HTTP, Redis và container kiểm tra mạng, quan sát service DNS, loopback, cổng nội bộ và cổng publish. Đây là kỹ năng nền tảng khi vận hành stack phát triển/kiểm thử tích hợp có nhiều service, network, volume và healthcheck.

## 1. `localhost` thuộc về không gian mạng của tiến trình đang gọi

Địa chỉ `localhost` thường phân giải về loopback IPv4 `127.0.0.1` hoặc IPv6 `::1`. Loopback là đường đi nội bộ của **một network namespace**. Docker Engine thông thường cấp cho mỗi container một network namespace riêng, gồm các giao diện, địa chỉ IP, định tuyến và cổng lắng nghe riêng.

Hãy tưởng tượng một stack có ba nơi chạy lệnh:

- **Máy host**: terminal và trình duyệt của bạn.
- **Container `api`**: tiến trình HTTP chạy cổng `8000`.
- **Container `cache`**: Redis chạy cổng `6379`.

Trong cả ba nơi, `localhost` đều là “bản thân tôi” — nhưng **“tôi” là ba thực thể mạng khác nhau**.

| Nơi chạy lệnh | `localhost` / `127.0.0.1` trỏ tới | Không tự trỏ tới |
| --- | --- | --- |
| Terminal trên host | Network namespace của **host** | Container `api` hoặc `cache` |
| Shell/tiến trình trong `api` | Network namespace của **container `api`** | Host hoặc container `cache` |
| Shell/tiến trình trong `cache` | Network namespace của **container `cache`** | Host hoặc container `api` |
| Shell trong container `probe` | Network namespace của **container `probe`** | Bất kỳ container nào khác |

**Ngoại lệ cần biết:** các chế độ mạng đặc biệt như `network_mode: host` có thể cho tiến trình container dùng network namespace của host trên nền tảng được hỗ trợ. Bài thực hành này dùng **user-defined bridge networks của Compose**, nên áp dụng quy tắc mỗi container có loopback riêng. Đừng lấy ngoại lệ làm giả định cho cấu hình Compose thông thường.

### Sơ đồ tư duy

~~~mermaid
flowchart LR
    H["Host<br/>localhost:8080"]
    subgraph F["Network frontend"]
        A["Container api<br/>localhost:8000"]
        P["Container probe<br/>localhost: không có HTTP server"]
    end
    subgraph B["Network backend"]
        C["Container cache<br/>localhost:6379"]
    end
    H -->|"Host port 8080 → container port 8000"| A
    P -->|"http://api:8000"| A
    A -->|"cache:6379"| C
    A -.->|"localhost:6379 không phải Redis"| A
    P -.->|"localhost:8000 không phải api"| P
~~~

Trong sơ đồ, mũi tên `probe → api` dùng **tên service** qua network chung; mũi tên `api → cache` cũng dùng tên service nhưng qua network backend. Các vòng tự chỉ localhost thể hiện đúng đích loopback, **không phải** kết nối thành công tới ứng dụng mong muốn.

## 2. Tên service và Docker DNS giải quyết vấn đề kết nối giữa container

Trên một user-defined network do Compose quản lý, Docker cung cấp khả năng phân giải tên service cho các container tham gia **cùng network**. Ví dụ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks:
      - backend

  cache:
    image: redis:7-alpine
    networks:
      - backend

networks:
  backend: {}
~~~

Trong cấu hình này, `api` có thể tìm `cache` qua hostname `cache` và kết nối tới cổng Redis `6379`. Ngược lại, `cache` có thể phân giải tên `api` khi cả hai cùng tham gia network `backend`.

**Điểm cần phân biệt:**

- `cache` là **tên service trong YAML**, không phải tên Docker image.
- `cache:6379` có nghĩa “cổng 6379 của service cache trên network chung”.
- Tên service có thể phân giải sang địa chỉ IP nội bộ khác khi container được tạo lại. Ứng dụng nên dùng **hostname service**, không hardcode IP.
- Docker DNS phụ thuộc **network membership**. Hai container thuộc cùng project Compose nhưng không chung network thì không mặc nhiên phân giải/truy cập được nhau.
- Tên service được dùng trong ngữ cảnh DNS của network Docker, **không tự được đăng ký trong DNS của máy host**. Gõ `http://api:8000` trên trình duyệt host sẽ không có cùng ý nghĩa như từ container khác cùng network.

Trong Docker user-defined bridge network thông thường, container có thể dùng DNS nhúng của Docker để phân giải tên. Bạn có thể bắt gặp địa chỉ DNS nội bộ như `127.0.0.11` khi inspect cấu hình resolver của container, nhưng đừng coi địa chỉ nội bộ này là một service HTTP hay một cách truy cập container từ host.

### Vì sao không dùng tên container do Compose sinh?

Tên container có thể trông như `demo-api-1`, nhưng tên service `api` ổn định và dễ quản lý hơn khi container được thay thế hoặc scale. Một service có thể có nhiều container, và Docker DNS có thể trả nhiều địa chỉ trong cấu hình phù hợp. Ứng dụng cần có chiến lược xử lý kết nối bị ngắt, retry/re-resolve theo nhu cầu; **đừng dựa vào IP nội bộ được ghi một lần**.

Trường `container_name` đặt tên container thủ công không phải giải pháp thay cho DNS service. Nó còn tạo nguy cơ trùng tên toàn Engine và cản trở scale service lên nhiều container.

## 3. Ba lớp cổng: cổng tiến trình, cổng container, cổng host

Giả sử tiến trình API **lắng nghe trên `0.0.0.0:8000` bên trong container** và Compose khai báo:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    ports:
      - "127.0.0.1:8080:8000"
~~~

Phân tích chuỗi `127.0.0.1:8080:8000`:

| Thành phần | Nơi áp dụng | Ý nghĩa |
| --- | --- | --- |
| `0.0.0.0:8000` trong lệnh Python | Bên trong container `api` | Tiến trình lắng nghe tất cả giao diện IPv4 của container, gồm giao diện network Docker. |
| `8000` cuối trong `ports` | Cổng **container** | Đích mà Docker chuyển lưu lượng đến. |
| `8080` ở giữa | Cổng **host** | Trình duyệt trên máy host kết nối đến cổng này. |
| `127.0.0.1` ở đầu `ports` | Địa chỉ bind trên **host** | Chỉ publish qua loopback host trong cấu hình thông thường; hạn chế nhận kết nối qua các giao diện mạng khác. |

Khi host chạy `curl http://127.0.0.1:8080/`, request đi qua **cổng được publish**, được Docker chuyển đến `api:8000` trong container. Điều đó không biến `127.0.0.1:8080` thành địa chỉ đúng cho **một container khác**.

Khi container `probe` cùng network với `api`, nó nên gọi:

~~~text
http://api:8000/
~~~

Không phải:

~~~text
http://localhost:8000/
http://127.0.0.1:8080/
~~~

Hai URL thứ hai sẽ nhắm vào loopback **của `probe`**. Cổng host `8080` cũng không phải cổng dịch vụ mặc định để giao tiếp giữa các container.

### Tiến trình bind `127.0.0.1` trong container có được không?

Có, nhưng có hệ quả: nếu API chỉ lắng nghe `127.0.0.1:8000` **bên trong `api`**, nó chỉ chấp nhận kết nối từ chính network namespace của `api`. Container `probe` gọi `api:8000` sẽ hướng tới địa chỉ giao diện Docker của `api`, vì thế có thể bị từ chối dù API chạy tốt khi gọi `localhost:8000` từ trong `api`.

**Nguyên tắc thực hành:** web server chạy trong container thường cần bind `0.0.0.0` hoặc địa chỉ giao diện phù hợp để container khác/host port publishing truy cập được. Còn giới hạn nguồn truy cập nên được kiểm soát bằng network, địa chỉ publish trên host, firewall và cơ chế xác thực, không chỉ dựa vào biến hostname.

## 4. `ports`, `expose` và network nội bộ không giống nhau

Docker Compose hỗ trợ:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:8080:8000"
    expose:
      - "8000"
~~~

Hai trường **không đồng nghĩa**:

- `ports` **publish** cổng container ra địa chỉ/cổng **host**. Ví dụ trên ánh xạ loopback host `8080` tới container `8000`.
- `expose` **ghi nhận các cổng dành cho giao tiếp liên container** nhưng **không publish** chúng ra host. Các container ở cùng network có thể giao tiếp bằng cổng container khi ứng dụng lắng nghe, ngay cả khi bạn **không khai báo `expose`**.
- `EXPOSE` trong Dockerfile mang vai trò khai báo/metadata; nó không tự publish cổng ra host.
- Quyền truy cập thực tế còn phụ thuộc việc hai container có network chung, tiến trình bind đúng giao diện, firewall và chính sách của môi trường.

**Không cần `ports` trên Redis** chỉ để API kết nối Redis. Khi API và Redis ở cùng network backend, API dùng `cache:6379`. Việc mở `6379` ra host làm tăng bề mặt truy cập và thường không cần thiết cho luồng ứng dụng nội bộ.

| Nhu cầu | Địa chỉ/cổng nên dùng | Cần publish? |
| --- | --- | --- |
| Trình duyệt trên host tới API | `127.0.0.1:8080` | Có, trên service API |
| Container `probe` tới API (cùng network) | `api:8000` | Không |
| Container `api` tới Redis (cùng network) | `cache:6379` | Không |
| Redis CLI chạy **bên trong `cache`** | `127.0.0.1:6379` | Không |
| Công cụ trên host tới Redis trực tiếp | Cần cơ chế truy cập riêng, ví dụ publish có kiểm soát | Có nếu chọn hướng publish |
| Container bất kỳ không chung network tới `cache` | Không có đường service DNS mặc định | Không; trước hết phải đánh giá kết nối mạng và quyền |

## 5. Lab có thể chạy lại: API, Redis và container probe

Lab dùng **ba service** trên **hai network** để thể hiện rõ cả thành công lẫn thất bại mong đợi của kết nối:

- `api`: chạy Python HTTP server cổng `8000`; tham gia `frontend` và `backend`.
- `cache`: chạy Redis cổng `6379`, có healthcheck và named volume; **chỉ** tham gia `backend`.
- `probe`: container chuyên chạy `curl`; **chỉ** tham gia `frontend`. Nó truy cập được API bằng tên `api`, nhưng không có service DNS `cache` trên frontend.

Điều kiện: Docker Engine hoặc Docker Desktop và Compose CLI v2 hoạt động. Tạo thư mục tùy chọn, ví dụ `compose-localhost-lab`, chứa:

~~~text
compose-localhost-lab/
└── compose.yaml
~~~

Nội dung `compose.yaml`:

~~~yaml
name: loopback-lab

services:
  api:
    image: python:3.12-alpine
    command: ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
    environment:
      DEMO_CACHE_HOST: "cache"
    ports:
      - "127.0.0.1:${WEB_PORT:-8080}:8000"
    depends_on:
      cache:
        condition: service_healthy
    networks:
      - frontend
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    networks:
      - backend
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  probe:
    image: curlimages/curl:8.11.1
    entrypoint: ["/bin/sh", "-c", "while true; do sleep 3600; done"]
    networks:
      - frontend

networks:
  frontend: {}
  backend: {}

volumes:
  redis_data: {}
~~~

**Vì sao cấu hình này phù hợp để học?**

| Trường | Mục đích |
| --- | --- |
| `name: loopback-lab` | Cố định tên project để dễ tìm network/container/volume. |
| `api.ports` | Chỉ publish API qua loopback host; đổi cổng host bằng `WEB_PORT` nếu bị chiếm. |
| `api.command` | Bắt Python HTTP server lắng nghe `0.0.0.0:8000` bên trong container. |
| `api.networks` | API làm cầu **ứng dụng** giữa hai miền mạng, nhưng không tự làm router/NAT cho `probe`. |
| `cache.networks: [backend]` | Redis không hiện diện trên network frontend. |
| `probe.networks: [frontend]` | Probe và API có network chung, nhưng probe không chung network với Redis. |
| `cache.healthcheck` | `redis-cli ping` xác nhận Redis sẵn sàng ở mức cơ bản. |
| `api.depends_on` | Compose đợi Redis healthy trước khi khởi động API ở bước đầu. |
| `redis_data` | Named volume giữ dữ liệu Redis qua vòng đời container. |

`DEMO_CACHE_HOST=cache` là ví dụ biến môi trường có hostname service. Python `http.server` mặc định không dùng biến đó để gọi Redis; các lệnh kiểm chứng ở phần sau sẽ chủ động mở kết nối. Mục đích của lab là **quan sát mạng**, không phải xây dựng API nghiệp vụ đọc Redis.

**Lưu ý an toàn:** Redis trong lab không cấu hình mật khẩu và không publish cổng `6379` lên host. Chỉ dùng môi trường học tập tin cậy; với stack chia sẻ/production cần xem xét secrets, xác thực, giới hạn mạng và quản lý quyền truy cập. Python `http.server` phục vụ demo, không dùng như web server production.

### Khởi động và xem các đối tượng

~~~bash
docker compose version
docker compose config -q
docker compose config
docker compose up -d --wait
docker compose ps -a
~~~

`config -q` kiểm tra cấu hình trước khi chạy; `config` hiển thị network, volume và cổng sau nội suy `WEB_PORT`. Lệnh `up -d --wait` đợi các service running hoặc healthy khi có healthcheck. Nếu CLI không hỗ trợ `--wait`, dùng `up -d` và quan sát `ps`/`logs`.

Trong lab, không có file `.env` cũng được: `${WEB_PORT:-8080}` lấy mặc định `8080`. Nếu cổng host `8080` đang bận, tạo `.env` cạnh YAML với `WEB_PORT=8081` rồi chạy `up -d`; cổng host thay đổi nhưng cổng container vẫn là `8000`.

## 6. Thí nghiệm A: từ host vào API qua cổng publish

Trong **terminal trên host**, chạy:

~~~bash
curl -I http://127.0.0.1:8080/
docker compose port api 8000
docker compose ps
~~~

`curl -I` yêu cầu HTTP HEAD. Python HTTP server trong lab trả response thành công (thường `HTTP/1.0 200 OK`) nếu API chạy. `docker compose port api 8000` dự kiến cho biết địa chỉ/cổng host được publish, ví dụ `127.0.0.1:8080`.

Nếu đã đổi `WEB_PORT`, hãy thay `8080` ở URL trên thành giá trị thực được in ở `docker compose port`. Khi dùng Docker context trỏ tới **Engine từ xa**, host port được publish trên **máy chạy Engine**, không nhất thiết trên laptop đang gõ lệnh. Tương tự, trên Docker Desktop có lớp chuyển tiếp giữa máy host và Linux VM; cần dùng URL mà môi trường đó hỗ trợ.

**Phân tích đường đi:** `127.0.0.1:8080` ở đây là loopback của **host**. Docker chuyển request qua publish mapping đến cổng `8000` của container `api`. Nếu chỉ nhìn `http.server` mở cổng `8000` trong container, không thể kết luận rằng host gọi trực tiếp `localhost:8000` được; phải xem `ports`.

## 7. Thí nghiệm B: từ probe tới API bằng tên service

Container `probe` và `api` cùng tham gia network `frontend`. Gọi từ **probe**:

~~~bash
docker compose exec probe curl --noproxy '*' -I http://api:8000/
~~~

Kết quả mong đợi là HTTP 200. Không cần publish `api` cổng `8000` ra host để `probe` gọi được. `api` được Docker DNS phân giải sang địa chỉ của container API trên network frontend.

Thử cố tình gọi sai:

~~~bash
docker compose exec probe curl --noproxy '*' --max-time 3 -v http://localhost:8000/
docker compose exec probe curl --noproxy '*' --max-time 3 -v http://127.0.0.1:8080/
~~~

Hai lệnh trên **dự kiến thất bại** với cấu hình lab. Cả hai đang nhắm tới loopback **của `probe`**, nơi không có tiến trình HTTP tương ứng. Cổng `8080` trong lệnh thứ hai cũng là cổng publish của **host**, không phải cổng mà `api` cung cấp trên network frontend.

Những lệnh thất bại có thể trả mã thoát khác 0; đó là **kết quả chủ ý của bài học**, không phải yêu cầu sửa container probe. Tham số `--noproxy '*'` tránh một proxy HTTP/HTTPS từ môi trường làm thay đổi đường đi kiểm tra nội bộ.

### Dấu hiệu để nhận biết đang ở đâu

- `docker compose exec probe ...` chạy lệnh **bên trong container probe**.
- `docker compose exec api ...` chạy lệnh **bên trong container api**.
- `curl ...` được gõ trực tiếp ở terminal host chạy với network của host.
- Tên `api` là service DNS có ý nghĩa từ container cùng network, không được mặc định coi là tên host trên máy người dùng.

Nếu container `probe` truy cập API được bằng `api:8000` nhưng không bằng `localhost:8000`, bạn đã chứng minh được vai trò của **network namespace** và **DNS service**.

## 8. Thí nghiệm C: localhost của API khác localhost của cache

Kiểm tra rằng API nhìn thấy **chính** HTTP server của nó qua loopback:

~~~bash
docker compose exec api python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/", timeout=3).status)'
~~~

Kết quả mong đợi: `200`.

Tiếp theo, từ **api**, phân giải Redis bằng tên service:

~~~bash
docker compose exec api python -c 'import socket; print(socket.gethostbyname("cache"))'
~~~

Kết quả là một IP nội bộ của Redis trên `backend`. Địa chỉ chính xác **không cố định**; không cần ghi nó vào YAML.

Thử kết nối TCP tới Redis:

~~~bash
docker compose exec api python -c 'import socket; s=socket.create_connection(("cache", 6379), timeout=3); print("connected to cache:6379"); s.close()'
~~~

Kết quả mong đợi là dòng `connected to cache:6379`. Đây chỉ là **kiểm tra đường TCP**, chưa phải xác thực Redis hay kiểm tra một thao tác Redis hoàn chỉnh. Service Redis không publish cổng lên host; API kết nối vì cả hai cùng tham gia `backend`.

Thử sai mục tiêu:

~~~bash
docker compose exec api python -c 'import socket; socket.create_connection(("127.0.0.1", 6379), timeout=3)'
~~~

Lệnh cuối dự kiến báo `ConnectionRefusedError`, vì không có tiến trình Redis lắng nghe ở loopback của **api**. Mặc dù API và Redis thuộc cùng project Compose, `127.0.0.1:6379` trong API **không** biến thành `cache:6379`.

Ngược lại, chạy ngay trong **cache**:

~~~bash
docker compose exec cache redis-cli -h 127.0.0.1 -p 6379 ping
~~~

Kết quả mong đợi là `PONG`. Trong container cache, `127.0.0.1:6379` thật sự là Redis đang chạy cùng namespace. Ba phép thử làm rõ: **cùng một địa chỉ loopback nhưng kết quả tùy tiến trình đang chạy ở đâu**.

## 9. Thí nghiệm D: service DNS phụ thuộc network chung

Trong Compose YAML:

- `api` tham gia `frontend` và `backend`.
- `probe` chỉ tham gia `frontend`.
- `cache` chỉ tham gia `backend`.

Vì vậy `probe` có thể tìm `api`, nhưng không có service DNS `cache` trên network của probe. Kiểm tra:

~~~bash
docker compose exec probe curl --noproxy '*' --max-time 3 -v http://cache:6379/
~~~

Trong cấu hình này, kết quả dự kiến là lỗi tương tự `Could not resolve host: cache`. Lệnh dùng curl để kiểm tra việc phân giải tên; **Redis không nói giao thức HTTP**, nên ngay cả khi hostname phân giải được, HTTP request cũng không phải phép kiểm thử Redis đúng nghĩa. Nếu thấy một lỗi proxy khác, nhớ rằng ta đã tắt proxy bằng `--noproxy '*'`.

### Dùng network inspect để xác nhận membership

~~~bash
docker network ls --filter "label=com.docker.compose.project=loopback-lab"
docker network inspect loopback-lab_frontend
docker network inspect loopback-lab_backend
docker compose ps -a
~~~

Nếu tên project không bị ghi đè, Docker Compose thường đặt tên network thành `loopback-lab_frontend` và `loopback-lab_backend`. Trong `docker network inspect`, tìm `Containers` để thấy các endpoint tham gia từng network, cùng `Labels` gắn project và tên network logic.

| Network | Container dự kiến |
| --- | --- |
| `loopback-lab_frontend` | `api` và `probe` |
| `loopback-lab_backend` | `api` và `cache` |

Một service tham gia hai network **không tự trở thành router cho container khác**. `probe` không thể suy ra rằng nó được phép tìm `cache` chỉ vì `api` có mặt trên cả hai. Nếu API thật có logic truy cập Redis, probe có thể gọi API, để **API thực hiện thao tác Redis thay mặt probe** ở lớp ứng dụng; đó là một luồng hoàn toàn khác việc probe mở TCP trực tiếp tới cache.

### Biến thể thực hành: tạm cho probe vào backend

Để kiểm nghiệm quan hệ network, bạn có thể sửa **chỉ cấu hình của probe** thành:

~~~yaml
probe:
  image: curlimages/curl:8.11.1
  entrypoint: ["/bin/sh", "-c", "while true; do sleep 3600; done"]
  networks:
    - frontend
    - backend
~~~

Đây là **trích đoạn thuộc `services`**, không phải một Compose file độc lập. Khi áp dụng lại `docker compose up -d`, probe cũng tham gia backend; giờ nó có đường DNS tới `cache`. Tuy nhiên, việc mở rộng network cho probe đồng thời mở thêm khả năng truy cập trực tiếp Redis — **chỉ dùng để học hoặc gỡ lỗi khi cần**, rồi hoàn nguyên. Với ứng dụng thật, phân chia network nên theo nguyên tắc quyền truy cập tối thiểu.

## 10. Khi container cần gọi dịch vụ chạy trên host

Một nhu cầu khác với giao tiếp container–container là: **ứng dụng trong container cần truy cập một dịch vụ thực sự chạy trên máy host**. Khi đó `localhost` bên trong container vẫn trỏ về **container**, không phải host.

Hai hướng phổ biến:

1. Trên **Docker Desktop**, hostname đặc biệt `host.docker.internal` thường được hỗ trợ để container truy cập host.
2. Với **Docker Engine trên Linux** và cấu hình hỗ trợ, có thể khai báo ánh xạ hostname sử dụng giá trị `host-gateway`.

Ví dụ cấu hình bổ sung cho một service:

~~~yaml
services:
  api:
    extra_hosts:
      - "host.docker.internal:host-gateway"
~~~

Lệnh này giúp container phân giải tên `host.docker.internal` sang địa chỉ gateway host do Docker hỗ trợ; nó **không tự mở cổng**, không tạo dịch vụ, cũng không bảo đảm kết nối sẽ thành công. Máy host phải có tiến trình lắng nghe trên địa chỉ/giao diện có thể đến từ container, và firewall/chính sách mạng phải cho phép.

**Cảnh báo quan trọng:** nếu dịch vụ trên host chỉ bind `127.0.0.1`, kết nối tới địa chỉ gateway của host có thể **không tới được dịch vụ đó**. Đừng sửa thành bind `0.0.0.0` trên máy phát triển chỉ để thử mà không kiểm tra hệ quả bảo mật; hãy giới hạn firewall và địa chỉ lắng nghe phù hợp.

| Đích muốn gọi từ container | Cách tiếp cận |
| --- | --- |
| Chính tiến trình trong container | `localhost:<container-port>` |
| Service Compose cùng network | `<service-name>:<container-port>` |
| Dịch vụ chạy thực trên host, Docker Desktop | `host.docker.internal:<host-service-port>` khi cấu hình/phiên bản hỗ trợ |
| Dịch vụ chạy trên host, Linux Engine | Host gateway hoặc IP host có thể tới được, với cấu hình/phân quyền phù hợp |
| Dịch vụ ngoài Docker trên Internet/VPN | DNS/IP thật của dịch vụ, network và chính sách truy cập cho phép |

Trong lab này **không cần** `host.docker.internal` để truy cập Redis hoặc API từ container khác. API và Redis đã có network Docker và service DNS. Chỉ dùng đường đi qua host khi **đích thực sự là host**.

## 11. Alias, scale và địa chỉ thay đổi

Compose cho phép khai báo alias gắn với một network. Ví dụ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    networks:
      frontend:
        aliases:
          - http-backend

networks:
  frontend: {}
~~~

Nếu container gọi và API cùng network `frontend`, hostname `http-backend` cũng có thể phân giải về service API. Alias là **phạm vi theo network**; cùng một alias gắn cho nhiều container/service có thể làm kết quả phân giải không bảo đảm trỏ đúng một đích, nên tránh đặt alias trùng ngoài ý muốn.

Khi scale một service, tên service có thể liên quan tới nhiều endpoint. Không nên giả định luôn chỉ có một IP trả về, hoặc cache IP mãi mãi. Một lần `docker compose up` áp dụng thay đổi có thể thay container, khiến IP cũ không còn dùng được. Ứng dụng nên có timeout, xử lý reconnect và DNS re-resolution phù hợp với giao thức.

Cũng phân biệt các khái niệm:

| Khái niệm | Công dụng | Có phải cách mặc định để container khác tìm service? |
| --- | --- | --- |
| Tên service (`api`) | Định danh logic trong Compose; DNS trên network chung | **Có** |
| Network alias (`http-backend`) | Tên bổ sung, theo từng network | Có, trong phạm vi network đã khai báo |
| `hostname` của container | Đặt hostname bên trong container | Không thay thế mặc định cho service discovery trên network |
| `container_name` | Tên đối tượng container trên Engine | Không nên hardcode làm endpoint lâu dài |
| Địa chỉ IP container | Endpoint mạng hiện tại | Không bền vững qua tạo lại container |
| `localhost` / `127.0.0.1` | Loopback namespace đang gọi | **Không**, trừ khi đích thật ở cùng namespace |

## 12. Healthcheck, biến môi trường và secrets liên quan gì tới kết nối?

Mạng hoạt động không có nghĩa ứng dụng chắc chắn sẵn sàng. Với lab:

- `api` có HTTP healthcheck gọi `http://127.0.0.1:8000/` **từ chính API container**, nên ở đây dùng localhost là **đúng**.
- `cache` có healthcheck `redis-cli ping` chạy **bên trong cache container**, nên kiểm tra `127.0.0.1:6379` là đúng ngữ cảnh.
- `depends_on: condition: service_healthy` giúp Compose đợi Redis healthy trước khi khởi động API. Nó **không** tự sửa kết nối sau này nếu Redis bị restart/mất mạng.
- Biến `DEMO_CACHE_HOST=cache` chỉ cấp **chuỗi hostname** cho service; muốn ứng dụng thực sự truy cập Redis, code phải dùng biến đó và chọn đúng cổng `6379`.
- Named volume `redis_data` giữ dữ liệu Redis khi container bị tạo lại; nó **không giữ** IP hoặc network connection cũ.
- Secret file (nếu ứng dụng có mật khẩu DB/Redis) được cấp cho container theo cơ chế riêng, **không liên quan tới việc `localhost` trỏ ở đâu**. Có DNS và TCP kết nối không đồng nghĩa đã được xác thực.

Để thử dữ liệu bền vững mà không expose Redis ra host:

~~~bash
docker compose exec cache redis-cli SET networking:lesson "persisted"
docker compose exec cache redis-cli GET networking:lesson
docker compose down
docker compose up -d --wait
docker compose exec cache redis-cli GET networking:lesson
~~~

Nếu dùng lại đúng named volume và Redis đã ghi dữ liệu như cấu hình AOF, kết quả `GET` sau khi lên lại sẽ là `"persisted"`. Sau `down` rồi `up`, network/container có thể được tạo mới và IP thay đổi; việc sử dụng **tên service** cho kết nối mới vẫn đúng. Chỉ dùng `docker compose down --volumes` khi thật sự muốn xóa volume/dữ liệu lab.

## 13. Gỡ lỗi: tên sai, cổng sai hay ứng dụng chưa lắng nghe?

Khi không kết nối được, hãy xác định **nơi gửi**, **đích mong muốn**, **hostname**, **cổng**, **network chung** và **trạng thái tiến trình**. Quy trình khuyến nghị:

~~~bash
docker compose config
docker compose ps -a
docker compose logs --tail=100 api
docker compose logs --tail=100 cache
docker network ls --filter "label=com.docker.compose.project=loopback-lab"
docker network inspect loopback-lab_frontend
docker network inspect loopback-lab_backend
docker compose port api 8000
~~~

| Triệu chứng | Khả năng chính | Hướng kiểm tra |
| --- | --- | --- |
| `api` gọi `localhost:6379` bị refused | `localhost` là API container, không phải Redis | Dùng `cache:6379`; bảo đảm có network `backend` chung. |
| `probe` gọi `localhost:8000` thất bại | `localhost` là probe, không phải API | Dùng `api:8000` trên network `frontend`. |
| Host gọi `localhost:8000` không được, nhưng `localhost:8080` được | Cổng `8000` là container port, `8080` là host port | Xem `ports` và `docker compose port api 8000`. |
| Probe không phân giải được `cache` | Probe không ở network backend | Xem `docker network inspect`; cân nhắc kiến trúc thay vì mở mạng bừa bãi. |
| DNS phân giải `api` được nhưng TCP refused | HTTP server không lắng nghe đúng cổng/giao diện hoặc tiến trình lỗi | Kiểm tra log, `ps`, command và bind `0.0.0.0`. |
| `api:8080` thất bại nhưng `api:8000` hoạt động | Đã nhầm cổng host và container | Container–container dùng cổng container `8000`. |
| Host mở `http://api:8000` không được | DNS service Docker không mặc nhiên có trên host | Dùng địa chỉ publish host, ví dụ `127.0.0.1:8080`. |
| Container không gọi được `host.docker.internal` | Nền tảng/daemon chưa hỗ trợ hoặc host bind/firewall không cho phép | Kiểm tra Docker Desktop/Linux host-gateway và dịch vụ thật trên host. |
| Container `running` nhưng `unhealthy` | Tiến trình tồn tại nhưng healthcheck thất bại | Đọc log, chạy phép thử từ **đúng container**. |
| Kết nối đang mở bị ngắt sau `up` tạo lại service | Container/IP/endpoint cũ đã đổi | Dùng tên service, mở kết nối mới, có timeout/retry. |
| Redis vẫn có data sau `down` | Named volume vẫn được giữ | Đây là hành vi đúng mặc định; kiểm tra mount/volume trước khi xóa. |

**Trình tự chẩn đoán một lỗi thực tế:**

1. Đọc URL `localhost:...` và xác định lệnh/ứng dụng đang chạy **trên host hay container nào**.
2. Nếu đích là container khác, thay `localhost` bằng **tên service** và **cổng container** phù hợp.
3. Kiểm tra hai service có **network chung** bằng `docker compose config` và `docker network inspect`.
4. Kiểm tra bên đích có tiến trình đang **listening** trên đúng giao diện/cổng hay không, cùng `ps`/`logs`/healthcheck.
5. Nếu từ host vào container, kiểm tra `ports`, cổng published và địa chỉ host bind.
6. Nếu tới host từ container, dùng cơ chế host gateway có hỗ trợ và xem lại firewall, địa chỉ bind cùng Docker context.
7. Nếu đã kết nối TCP nhưng ứng dụng vẫn lỗi, chuyển sang kiểm tra giao thức, auth/secrets, dữ liệu và xử lý retry.

Một lỗi DNS, một lỗi kết nối bị từ chối và một HTTP 503 là **ba giai đoạn lỗi khác nhau**. Cần quan sát thông điệp cụ thể thay vì đổi bừa tên container, thêm `ports` hoặc xóa volume.

## 14. Bài tập thực hành

1. **Dự đoán loopback.** Trong lab ba service, `localhost:8000` khi gọi từ host, `api`, `cache` và `probe` có cùng đích không? Dự đoán nơi nào có HTTP server lắng nghe và lý giải từng trường hợp.
2. **Chứng minh DNS service.** Chạy `docker compose exec probe curl --noproxy '*' -I http://api:8000/`. Tại sao không cần `ports` cho kết nối này? Cổng host `8080` có vai trò gì?
3. **Chứng minh localhost sai.** Từ `api` chạy Python mở kết nối `127.0.0.1:6379` rồi `cache:6379`. Ghi lại sự khác biệt và giải thích theo network namespace.
4. **Kiểm tra network isolation.** Chạy probe tới `cache:6379`, sau đó dùng `docker network inspect` để chỉ ra vì sao tên không được phân giải. Nếu tạm nối probe vào backend, điều gì thay đổi về khả năng truy cập và rủi ro?
5. **Phân biệt bind địa chỉ.** Dự đoán điều gì xảy ra nếu đổi Python HTTP server từ `--bind 0.0.0.0` sang `--bind 127.0.0.1`, trong khi vẫn giữ `ports` và network frontend. Kiểm tra từ bên trong API rồi từ probe.
6. **Thay cổng host.** Đặt `WEB_PORT=8081` trong `.env` và chạy `up -d`. Địa chỉ nào thay đổi: `127.0.0.1:8081` ở host hay `api:8000` trong frontend? Vì sao?
7. **Host gateway.** Một dịch vụ HTTP thật chạy trên host, không phải trong Compose. Bạn sẽ kiểm tra khả năng dùng `host.docker.internal` thế nào trên Docker Desktop và Linux Engine? Vì sao nó vẫn có thể không kết nối được nếu server chỉ bind host loopback?
8. **Vòng đời.** Ghi một khóa Redis, chạy `down` rồi `up`. Giải thích tại sao dữ liệu có thể giữ nhưng container ID/IP có thể đổi, và vì sao ứng dụng nên kết nối lại qua hostname `cache`.
9. **Tình huống điều tra.** Một service khai báo `DB_HOST=localhost`, `DB_PORT=5432` nhưng PostgreSQL chạy trong service `db` không publish port. Hãy sửa ý định kết nối đúng, nêu bước kiểm tra DNS/network, healthcheck, dữ liệu và secrets khi kết nối vẫn thất bại.

**Tiêu chí đạt:** bạn phân biệt được localhost của host và từng container; chọn đúng tên service/cổng nội bộ cho giao tiếp container–container; hiểu `ports` chỉ publish cổng host, `expose` không tạo quyền mạng, DNS service phụ thuộc network chung; biết khi nào dùng host gateway; và kiểm tra bằng `compose ps/logs`, `network inspect`, `curl` hoặc lệnh kiểm tra TCP ở đúng namespace.

## Ghi nhớ

**`localhost` luôn chỉ nơi tiến trình đang chạy.** Trong container `api`, `localhost` là `api`; trong container `cache`, nó là `cache`; trên host, nó là host. Muốn container này gọi container khác, hãy dùng **tên service Docker Compose và cổng container**, đồng thời bảo đảm chúng có **network chung**. Muốn host gọi container, cần **publish port** và dùng địa chỉ/cổng host; muốn container gọi một dịch vụ thật trên host, cần địa chỉ host có thể truy cập hoặc cơ chế `host.docker.internal` phù hợp với nền tảng. Đừng hardcode IP container, đừng mở cổng database ra host chỉ để container khác kết nối, và luôn phân biệt lỗi DNS, lỗi TCP, lỗi ứng dụng/healthcheck với lỗi xác thực hoặc dữ liệu.
