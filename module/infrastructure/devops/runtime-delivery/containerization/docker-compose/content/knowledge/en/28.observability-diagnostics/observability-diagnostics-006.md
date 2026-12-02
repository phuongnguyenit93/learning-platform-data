# Xử lý lỗi cổng bị chiếm, bind sai địa chỉ và không phân giải được tên trong Docker Compose

> **Module:** `DEVOPS_DOCKER_COMPOSE`  
> **Chương:** Quan sát và chẩn đoán  
> **Bài học:** Xử lý lỗi cổng bị chiếm, bind sai địa chỉ và không phân giải được tên

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt ba lớp lỗi thường bị gọi chung là “không kết nối được”: **host port bị chiếm**, **tiến trình bind sai interface bên trong container** và **Docker DNS không phân giải được service name**.
2. Đọc đúng `ports: "127.0.0.1:8088:80"`, phân biệt **host IP/host port** với **container IP/container port**, và hiểu vì sao `expose` không publish port.
3. Xác định ai đang giữ host port bằng `docker compose ps`, `docker ps`, `docker compose port` và công cụ kiểm tra listener của Linux, macOS hoặc Windows.
4. Giải thích vì sao ứng dụng bind `127.0.0.1` **trong container** có thể trả lời healthcheck nội bộ nhưng từ container khác vẫn nhận `Connection refused`; khi nào phải bind `0.0.0.0`.
5. Sử dụng Docker service names như `api` và `db` trên **network chung**, tránh dùng nhầm `localhost`, host published port hoặc container IP động.
6. Đọc Compose model, network membership, health status và logs theo **thứ tự bằng chứng** trước khi thay cấu hình.
7. Dựng stack có Nginx gateway, Python API, PostgreSQL, named volume, secret, healthcheck và các probe container chỉ tham gia network được chỉ định.
8. **Cố ý tạo rồi khắc phục** ba lỗi: một service khác chiếm port 8088; API bind loopback bên trong container; API dùng sai hostname của database.
9. Phân biệt `running`, `healthy`, DNS lookup, TCP connect, HTTP response và SQL readiness; biết tại sao một tín hiệu pass không thay thế những tín hiệu khác.
10. Xây runbook và smoke tests có thời hạn chờ, exit code, thông tin chẩn đoán không lộ bí mật, phục vụ cả máy phát triển lẫn CI.

## 1. Sơ đồ tư duy: Một kết nối đi qua những lớp nào?

Khi một người dùng gọi:

~~~text
http://127.0.0.1:8088/ready
~~~

trong lab Docker Compose, request đi qua nhiều lớp:

~~~mermaid
flowchart LR
  H["HTTP client trên host"] -->|"127.0.0.1:8088"| P["Published port<br/>Docker Engine"]
  P -->|"proxy:80"| N["Nginx proxy"]
  N -->|"Docker DNS: api<br/>TCP api:8000"| A["Python API"]
  A -->|"Docker DNS: db<br/>TCP db:5432"| D["PostgreSQL"]
~~~

Một phản hồi thất bại ở đầu đường đi có thể có **nguyên nhân ở bất kỳ lớp nào**. Chẳng hạn:

- Host không kết nối được `127.0.0.1:8088`: proxy có thể chưa chạy, port chưa được publish, sai Docker context hoặc host IP.
- Host nhận **HTTP 502** từ Nginx: host port **đã hoạt động**, nhưng proxy không gọi được upstream API theo cấu hình.
- Nginx báo `Connection refused` khi gọi địa chỉ API: có thể API chỉ bind `127.0.0.1` trong container.
- API trả **HTTP 503 /ready**: có thể API sống nhưng không mở được TCP tới DB.
- API log `Name or service not known`/`gaierror`: rất có thể hostname `db` không được phân giải trong network hiện tại hoặc tên bị gõ sai.

### Luật chẩn đoán đầu tiên

> **Đo từ đúng vị trí của bên gọi, kiểm tra một lớp mỗi lần và giữ nguyên bằng chứng trước khi sửa.**

Không sửa `ports`, `networks`, `healthcheck` và `depends_on` cùng lúc chỉ vì thấy thông báo “connection failed”. Thay một biến cùng lúc để biết thay đổi nào thật sự giải quyết sự cố.

## 2. Những tên và cổng dễ nhầm nhất

Cấu hình điển hình:

~~~yaml
services:
  proxy:
    ports:
      - "127.0.0.1:8088:80"

  api:
    expose:
      - "8000"

  db:
    expose:
      - "5432"
~~~

Ba tầng địa chỉ khác nhau:

| Đường gọi | Ai thực hiện? | Địa chỉ phù hợp | Ghi chú |
| --- | --- | --- | --- |
| Host → gateway | Browser/curl trên máy chạy Docker Desktop hoặc host của Engine | `127.0.0.1:8088` | Phụ thuộc host binding và Docker context |
| Proxy → API | Nginx container | `api:8000` | Dùng Docker DNS và **container port** |
| API → DB | API container | `db:5432` | Không cần publish DB ra host |
| API → API của chính nó | Tiến trình trong container API | `127.0.0.1:8000` | Đây là **loopback của API container** |
| Host → API trực tiếp | Process trên host | Không có trong cấu hình mẫu | API không khai báo `ports` |
| DB → host `localhost` | Process trong DB container | `127.0.0.1` là DB container | Không phải máy developer |

### 2.1. Cấu trúc `ports`

~~~yaml
ports:
  - "127.0.0.1:8088:80"
~~~

Đọc thành:

~~~text
<HOST_IP>:<HOST_PORT>:<CONTAINER_PORT>
    127.0.0.1 : 8088 : 80
~~~

Docker Engine được yêu cầu publish port 80 của proxy container trên cổng 8088 ở host IP loopback. Điều này khác việc Nginx lắng nghe ở cổng 80 **bên trong container**.

### 2.2. `expose` không phải firewall hoặc publish

~~~yaml
expose:
  - "8000"
~~~

`expose` chủ yếu mô tả cổng service dự kiến cung cấp cho peer trên network. Nó không tạo host port, cũng không ngăn container cùng network thử kết nối khi ứng dụng đang lắng nghe.

Một service có thể được truy cập bởi peer cùng Docker network ngay cả khi không khai báo `expose`, miễn listener và các cơ chế mạng/ứng dụng cho phép.

### 2.3. Host loopback và container loopback là hai không gian khác nhau

So sánh:

~~~yaml
ports:
  - "127.0.0.1:8088:80"
~~~

với Python:

~~~python
ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
~~~

Dấu `127.0.0.1` ở YAML là **host binding của published port**; dấu `127.0.0.1` trong Python là **interface ứng dụng lắng nghe bên trong API container**. Chúng không thay thế cho nhau.

## 3. Chẩn đoán lỗi 1: Host port bị chiếm

### 3.1. Biểu hiện

Khi chạy:

~~~bash
docker compose up -d
~~~

Docker Engine có thể trả lỗi tương tự:

~~~text
Ports are not available: exposing port TCP 127.0.0.1:8088 ...
bind: address already in use
~~~

hoặc:

~~~text
port is already allocated
~~~

Nội dung chính xác thay đổi theo Docker Engine/Desktop, hệ điều hành và phiên bản. Ý nghĩa cốt lõi: **không thể bind thêm một listener/published port trùng endpoint đang được giữ**.

### 3.2. Trùng port xảy ra ở host, không phải container

Hai container có thể cùng lắng nghe **container port 80** vì mỗi container có network namespace riêng. Nhưng trên cùng Docker Engine/host, hai dịch vụ không thể đồng thời publish **cùng host IP, host port và giao thức** theo cách mâu thuẫn.

Ví dụ:

~~~yaml
services:
  frontend_a:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"

  frontend_b:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:8088:80"
~~~

Nếu cố khởi động cả hai trên cùng host, chúng cạnh tranh `127.0.0.1:8088/TCP`. Cách sửa có thể là chỉ publish **một gateway**, hoặc gán host ports khác nhau cho những môi trường độc lập.

### 3.3. Kiểm tra bằng Docker trước

~~~bash
docker context show
docker compose ps -a
docker ps --format 'table {{.Names}}\t{{.Ports}}\t{{.Status}}'
~~~

Điều tra:

- Có container khác đang publish `8088`?
- Có stack Compose thứ hai đang chạy trên cùng Engine?
- Có service cũ từ lần chạy trước không thuộc project hiện tại?
- Lệnh đang nhắm đúng Docker context/daemon không?

Nếu proxy của project hiện tại **đã chạy**, xem binding thật:

~~~bash
docker compose port proxy 80
docker compose ps proxy
~~~

`docker compose port proxy 80` hỏi host endpoint được publish cho **container port 80**. Nếu proxy chưa được tạo hoặc không publish port, lệnh có thể lỗi/không có thông tin.

### 3.4. Không chỉ xem tiến trình host

Docker Engine có thể quản lý port publishing bằng NAT/firewall rules hoặc userland proxy tùy platform/configuration. Vì vậy công cụ liệt kê host listeners như `ss`/`lsof`/`Get-NetTCPConnection` **không phải bằng chứng duy nhất** về tất cả Docker published ports.

Đối chiếu cả:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker compose config
~~~

với danh sách listener của host ở mục 15.

### 3.5. Chọn hướng sửa phù hợp

| Nguyên nhân | Cách sửa hợp lý | Việc tránh |
| --- | --- | --- |
| Một Compose project khác có proxy dùng 8088 | Dùng cổng host khác hoặc dừng **đúng project** khi được phép | `docker system prune -a` bừa bãi |
| Ứng dụng native trên host dùng 8088 | Chọn cổng khác cho proxy hoặc phối hợp owner ứng dụng | Kill PID không xác minh |
| File override publish trùng port | `docker compose -f ... config`, sửa model cuối | Chỉ sửa file đầu tiên mà không xem merge |
| `WEB_PORT` có giá trị cũ trong shell/`.env` | Kiểm tra nội suy và đặt biến đúng | Đoán rằng mặc định luôn 8088 |
| Hai CI jobs khác project nhưng cùng host port | Bỏ publish trong CI hoặc cấp port riêng | Nghĩ `-p` tự tách host TCP port |
| Cần nhiều backend HTTP | Publish một reverse proxy và dùng container DNS | Publish từng replica trên một fixed host port |

### 3.6. Đổi host port nhưng không đổi container port

Trong lab có:

~~~yaml
ports:
  - "127.0.0.1:${WEB_PORT:-8088}:80"
~~~

Bash/Zsh:

~~~bash
export WEB_PORT=18088
docker compose config --quiet
docker compose up -d --force-recreate proxy
curl -fsS http://127.0.0.1:18088/healthz
~~~

PowerShell:

~~~powershell
$env:WEB_PORT = "18088"
docker compose config --quiet
docker compose up -d --force-recreate proxy
Invoke-RestMethod http://127.0.0.1:18088/healthz
~~~

Nginx **vẫn lắng nghe port 80 trong container**. Chỉ host port chuyển từ 8088 sang 18088.

Sau lab, xóa biến nếu không muốn nó ảnh hưởng các lệnh khác.

Bash/Zsh:

~~~bash
unset WEB_PORT
~~~

PowerShell:

~~~powershell
Remove-Item Env:WEB_PORT -ErrorAction SilentlyContinue
~~~

Đừng quên nếu port trong `.env` hoặc CI variable source còn khác, giá trị model cuối phải được xác nhận bằng `docker compose config`.

## 4. Chẩn đoán lỗi 2: Ứng dụng bind sai địa chỉ

### 4.1. Hai cách bind Python khác nhau hoàn toàn

~~~python
# Chỉ lắng nghe trên loopback bên trong API container.
ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
~~~

~~~python
# Lắng nghe trên mọi interface IPv4 của API container.
ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
~~~

Một container `proxy` cùng Docker network gọi `api:8000` qua **địa chỉ mạng của API container**, không phải qua `127.0.0.1` của API container.

Nếu API chỉ bind loopback:

- `docker compose exec api ... http://127.0.0.1:8000/...` có thể **thành công**.
- Docker healthcheck chạy trong API container và gọi `127.0.0.1:8000` cũng có thể **healthy**.
- Nhưng `proxy → api:8000` có thể **Connection refused**.
- Nginx lúc đó có thể trả 502, dù Compose báo API healthy.

Đây là ví dụ quan trọng: **healthcheck chạy ở vị trí nào quyết định điều nó thực sự chứng minh**.

### 4.2. Cách nhận biết từ kết quả

| Probe | Kết quả khi API chỉ bind loopback | Gợi ý |
| --- | --- | --- |
| Từ chính API: `127.0.0.1:8000/live` | Có thể 200 | Server đang chạy trên loopback |
| Từ proxy/front-probe: `api:8000/live` | Connection refused/timeout | Không lắng nghe trên interface network thích hợp |
| `docker compose ps api` | Có thể running/healthy | Chưa đủ kết luận từ peer gọi được |
| `docker network inspect` | API vẫn có network membership | Network đúng chưa đủ nếu listener sai |
| Nginx logs | Upstream connect failed/502 | Lỗi ở chặng proxy → API |

### 4.3. Cách sửa đúng tầng

Cho service cần nhận request từ container khác, bind trên interface container phù hợp, thường:

~~~python
BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
ThreadingHTTPServer((BIND_HOST, 8000), Handler).serve_forever()
~~~

`0.0.0.0` **không tự publish API ra host**. Chỉ các published ports/driver/network policies mới quyết định đường tiếp cận từ ngoài container. Có thể dùng bind vào một IP cụ thể của container nhưng IP có thể đổi khi recreate, không thích hợp để hardcode trong lab Compose.

### 4.4. Đừng sửa bằng cách publish API ra host

Nếu proxy không gọi được API do bind loopback, thêm:

~~~yaml
ports:
  - "8000:8000"
~~~

không phải bước sửa cốt lõi. Docker vẫn phải chuyển traffic tới interface container phù hợp, và bạn còn vô tình mở một host port không cần thiết.

Hãy **sửa bind ở ứng dụng**, giữ proxy/API cùng network, rồi kiểm tra kết nối từ chính proxy hoặc một probe trong cùng network.

## 5. Chẩn đoán lỗi 3: Không phân giải được Docker service name

### 5.1. Service name là hostname trong phạm vi network phù hợp

~~~yaml
services:
  api:
    networks:
      - frontend
      - backend

  db:
    networks:
      - backend

networks:
  frontend: {}
  backend:
    internal: true
~~~

API và DB cùng network `backend`, nên API dùng:

~~~text
DB_HOST=db
DB_PORT=5432
~~~

Không dùng:

~~~text
DB_HOST=localhost
~~~

vì `localhost` trong API container chỉ chính API container, **không phải** container PostgreSQL.

### 5.2. Docker DNS khác host DNS

Docker Engine trên user-defined networks thường cung cấp DNS tích hợp cho các container, thường qua `127.0.0.11` bên trong container. Nó giải quyết service names/aliases cho những **network mà container được nối vào**.

Vì vậy:

- Một process trên host không mặc nhiên dùng `db` làm hostname chỉ vì có service Compose tên `db`.
- Container chỉ ở `frontend` không mặc nhiên phân giải tên service `db` chỉ thuộc `backend`.
- Container ở network/project khác có thể không thấy service tên `api` nếu không chia sẻ network thích hợp.
- Một ứng dụng đổi Docker context hoặc Compose project name có thể đang kết nối sang **môi trường hoàn toàn khác**.
- Nếu dùng `network_mode: host`/`none`, kỳ vọng về user-defined Compose network và service DNS phải được xét lại.

### 5.3. Thứ tự xác minh DNS

1. Xem **tên service thực** bằng `docker compose config --services`.
2. Xem service gọi và service đích có **network chung** không bằng `docker compose config`.
3. Xem thực tế container có được attach đúng network không bằng `docker network inspect` và `docker inspect .NetworkSettings.Networks`.
4. Từ **container đang gặp lỗi**, gọi resolver (`socket.getaddrinfo`, `getent hosts` hoặc `nslookup` nếu image có).
5. Nếu DNS trả IP, thử TCP tới đúng **container port**, rồi HTTP/SQL theo protocol.
6. Nếu TCP được nhưng HTTP 401/503 hoặc SQL authentication fail, **đừng tiếp tục đổ lỗi cho DNS**.
7. Nếu DNS lookup trả địa chỉ bất ngờ, kiểm tra search domain/external DNS/aliases; một tên ngắn có thể được resolver khác xử lý ngoài phạm vi Docker.

### 5.4. Dùng IP container cố định là lối tắt dễ vỡ

IP của một container có thể đổi sau recreate. Đừng sửa:

~~~text
DB_HOST=172.20.0.5
~~~

để né lỗi DNS trừ khi bạn thực sự thiết kế network có cấp phát IP tĩnh, có lý do rõ và kiểm thử. Với Compose application bình thường, ưu tiên service name `db` và xác minh membership.

### 5.5. DNS thành công chưa chứng minh ứng dụng phục vụ được

~~~text
getaddrinfo("db") thành công
        │
        ▼
TCP tới db:5432 thành công?
        │
        ▼
PostgreSQL chấp nhận xác thực?
        │
        ▼
SQL query/migration/schema đúng?
~~~

Tương tự cho HTTP:

~~~text
getaddrinfo("api") thành công
        │
        ▼
TCP tới api:8000 thành công?
        │
        ▼
GET /ready trả 200?
        │
        ▼
Response/payload nghiệp vụ đúng?
~~~

Lỗi `Name or service not known`, `Connection refused`, `Connection timed out`, HTTP 502/503 và SQL `password authentication failed` là **những lớp lỗi khác nhau**.

## 6. Bảng phân loại triệu chứng trước khi đụng YAML

| Dấu hiệu | Lớp nghi ngờ đầu tiên | Câu hỏi thử ngay |
| --- | --- | --- |
| `port is already allocated` khi `up` | Host port publishing | Ai đã giữ host IP:port? |
| Browser không mở `127.0.0.1:8088` | Host endpoint/proxy | `docker compose port proxy 80` và `ps` nói gì? |
| `curl 127.0.0.1:8088/healthz` 200, `/ready` 502 | Proxy → API | Proxy log thấy upstream lỗi gì? |
| Từ API `localhost:8000` 200, từ probe `api:8000` bị refused | API bind interface | App bind `127.0.0.1` hay `0.0.0.0`? |
| `getaddrinfo("db")` thất bại từ API | DNS/network/name | `DB_HOST` đúng service name? Có chung backend network? |
| DNS `db` được nhưng TCP `db:5432` refused | Listener/readiness | DB đang init, chết hay nghe sai port? |
| DB TCP được nhưng query SQL fail | Auth/schema | Password, role, database, migrations? |
| API healthy nhưng Nginx 502 | Healthcheck quá cục bộ hoặc proxy issue | Probe từ frontend có gọi `api:8000` được không? |
| Từ host truy cập port 8088 được nhưng máy khác không được | Host loopback binding/firewall | Có phải chỉ publish `127.0.0.1`? |
| Compose chạy trên remote context, laptop `localhost` không có dịch vụ | Docker Engine/host location | Published port nằm trên host nào? |
| Tên container đổi sau recreate và app mất kết nối | Hardcoded IP/name | App có dùng service name và reconnect? |
| Lỗi xảy ra sau `-f compose.override.yaml` | Merge/interpolation | Model cuối có thay `ports`/`networks` không? |

**Quy trình ngắn:** bắt đầu từ **nơi request được gửi**, xác định **đích chính xác**, rồi kiểm tra DNS → TCP → HTTP/SQL theo thứ tự. Nếu ngay bước `up` đã báo bind port thất bại, xử lý host port trước khi điều tra API DNS.

## 7. Công cụ chẩn đoán sẵn có và vai trò của từng lệnh

### 7.1. Kiểm tra cấu hình trước khi khởi động

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config
~~~

`docker compose config` trình bày model sau khi Compose xử lý interpolation/merge của các file được chọn. Nó trả lời những câu hỏi như:

- Host port được nội suy thành 8088 hay 18088?
- `api` có bị đổi `BIND_HOST` hoặc `DB_HOST` bởi override không?
- `api` và `db` có thật sự cùng network?
- Có service nào publish cổng ngoài ý muốn?

**Giới hạn:** `config` không chạy ứng dụng, không chứng minh image có command đúng, network runtime hoạt động hoặc DB thực sự ready.

### 7.2. Xem trạng thái, log và health

~~~bash
docker compose ps -a
docker compose logs --timestamps --tail=100 proxy api db
docker compose logs --follow --tail=30 api
~~~

Thoát luồng `logs --follow` bằng Ctrl+C khi đã thu đủ bằng chứng. Timestamp giúp xâu chuỗi startup: lúc DB init, API ready và proxy bắt đầu nhận request.

Lấy ID chính xác:

~~~bash
docker compose ps -q proxy
docker compose ps -q api
docker compose ps -q db
~~~

Sau đó inspect với ID thật:

~~~bash
docker container inspect API_CONTAINER_ID --format '{{json .State.Health}}'
docker container inspect API_CONTAINER_ID --format '{{json .NetworkSettings.Networks}}'
docker container inspect PROXY_CONTAINER_ID --format '{{json .NetworkSettings.Ports}}'
docker container inspect PROXY_CONTAINER_ID --format '{{json .HostConfig.PortBindings}}'
~~~

**Không chạy literal `API_CONTAINER_ID`/`PROXY_CONTAINER_ID`**: thay bằng ID lấy từ `docker compose ps -q`.

### 7.3. Xem network mà không đoán tên

~~~bash
docker network ls --filter "label=com.docker.compose.project=compose_diagnostics_lab"
~~~

Tên thật thường là `compose_diagnostics_lab_frontend` và `compose_diagnostics_lab_backend` khi dùng project name trong lab. Nhưng nếu có `-p`, `COMPOSE_PROJECT_NAME` hoặc `networks.<key>.name`, tên có thể khác; **lấy tên từ output thật**:

~~~bash
docker network inspect compose_diagnostics_lab_frontend
docker network inspect compose_diagnostics_lab_backend
~~~

Quan sát `Containers`, `Internal`, `Driver`, `IPAM` và labels; Docker Desktop/remote Engine có đường host khác biệt.

### 7.4. Công cụ probe phải có trong image

Không giả định mọi image minimal đều có `curl`, `nslookup`, `ss` hoặc `netstat`. Bài lab dùng một container `python:3.12-alpine` và **Python standard library**:

~~~python
import socket
print(socket.getaddrinfo("api", 8000, type=socket.SOCK_STREAM))
~~~

~~~python
import socket
with socket.create_connection(("api", 8000), timeout=3):
    print("TCP OK")
~~~

~~~python
import urllib.request
print(urllib.request.urlopen("http://api:8000/live", timeout=3).status)
~~~

Nhờ đó bạn có thể chạy probe từ **đúng Docker network** mà không cần cài một bộ công cụ debug vào API/DB production image.

## 8. Lab Docker Compose: Gateway, API và PostgreSQL

Lab dùng sáu loại service:

| Service | Network | Host port | Vai trò |
| --- | --- | --- | --- |
| `proxy` | `frontend` | `127.0.0.1:8088:80` theo mặc định | Nginx gateway và HTTP `/healthz` |
| `api` | `frontend` + `backend` | Không | Python API, `/live`, `/ready`, `/` |
| `db` | Chỉ `backend` | Không | PostgreSQL có volume, secret và healthcheck |
| `front-probe` | Chỉ `frontend` | Không | Kiểm tra DNS/TCP/HTTP phía proxy/API |
| `back-probe` | Chỉ `backend` | Không | Kiểm tra DNS/TCP phía API/DB |
| `port-holder` | `frontend` | Cố tình dùng 8088 giống proxy | Tái hiện lỗi host port bị chiếm khi được gọi riêng |

Hai probe ở profile `diag` và port-holder ở profile `incident`, vì vậy chúng **không được khởi động bởi `docker compose up -d` mặc định**.

### 8.1. Cấu trúc thư mục

~~~text
compose-diagnostics-lab/
├── compose.yaml
├── .gitignore
├── nginx/
│   └── default.conf
├── api/
│   ├── Dockerfile
│   ├── .dockerignore
│   └── app.py
└── secrets/
    └── db_password.txt
~~~

Bash/Zsh:

~~~bash
mkdir -p compose-diagnostics-lab/nginx compose-diagnostics-lab/api compose-diagnostics-lab/secrets
cd compose-diagnostics-lab
printf '%s' 'local-diagnostics-lab-only' > secrets/db_password.txt
~~~

PowerShell:

~~~powershell
New-Item -ItemType Directory -Force compose-diagnostics-lab\nginx | Out-Null
New-Item -ItemType Directory -Force compose-diagnostics-lab\api | Out-Null
New-Item -ItemType Directory -Force compose-diagnostics-lab\secrets | Out-Null
Set-Location compose-diagnostics-lab
[System.IO.File]::WriteAllText(
  (Join-Path (Get-Location) "secrets/db_password.txt"),
  "local-diagnostics-lab-only",
  (New-Object System.Text.UTF8Encoding($false))
)
~~~

Tệp `.gitignore`:

~~~gitignore
secrets/
.env
__pycache__/
*.pyc
~~~

Mật khẩu chỉ dành cho local lab; không commit secret thật, không in môi trường nhạy cảm vào logs. File secret cần tồn tại trước khi Compose khởi tạo `db`.

### 8.2. API Dockerfile

`api/Dockerfile`:

~~~dockerfile
FROM python:3.12-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY app.py /app/app.py

USER 10001:10001
EXPOSE 8000

CMD ["python", "-u", "/app/app.py"]
~~~

`api/.dockerignore`:

~~~dockerignore
.git
.env
__pycache__/
*.pyc
secrets/
~~~

`EXPOSE 8000` là metadata về container port, **không tự publish host port**. API không mount database secret vì lab chỉ minh họa TCP readiness; một ứng dụng SQL thật cần credential đúng role và secret riêng.

### 8.3. API code có thể đổi bind và DB hostname để tạo lỗi

`api/app.py`:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

BIND_HOST = os.environ.get("BIND_HOST", "0.0.0.0")
DB_HOST = os.environ.get("DB_HOST", "db")
DB_PORT = int(os.environ.get("DB_PORT", "5432"))
INSTANCE = socket.gethostname()


def db_tcp_ready():
    try:
        with socket.create_connection((DB_HOST, DB_PORT), timeout=1.5):
            return True, "reachable"
    except socket.gaierror:
        return False, "dns_lookup_failed"
    except ConnectionRefusedError:
        return False, "connection_refused"
    except TimeoutError:
        return False, "timeout"
    except OSError:
        return False, "connection_failed"


class Handler(BaseHTTPRequestHandler):
    def respond(self, code, payload):
        raw = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path == "/live":
            self.respond(200, {"service": "api", "live": True, "instance": INSTANCE})
            return

        if self.path == "/ready":
            ok, reason = db_tcp_ready()
            self.respond(
                200 if ok else 503,
                {
                    "service": "api",
                    "ready": ok,
                    "dbStatus": reason,
                    "instance": INSTANCE,
                },
            )
            return

        if self.path == "/":
            self.respond(200, {"service": "api", "instance": INSTANCE})
            return

        self.respond(404, {"error": "not found"})


if __name__ == "__main__":
    print(
        f"API starting; bind={BIND_HOST}:8000; DB host={DB_HOST}",
        flush=True,
    )
    ThreadingHTTPServer((BIND_HOST, 8000), Handler).serve_forever()
~~~

Ở đây:

- `BIND_HOST` điều khiển interface HTTP server lắng nghe **trong API container**.
- `DB_HOST` điều khiển hostname DB mà API thử kết nối.
- `/ready` trả JSON `dbStatus` với lỗi đã được phân loại cơ bản, giúp thấy DNS vs TCP. **Không in mật khẩu, connection string hay dữ liệu nhạy cảm.**
- `/ready` chỉ thử TCP tới PostgreSQL; không bảo đảm đăng nhập/SQL/schema thành công.
- `/live` có thể vẫn 200 ngay cả khi DB không reachable.
- `instance` giúp phân biệt một container đã bị recreate.

Đây là API tối giản phục vụ học chẩn đoán, không phải framework triển khai authentication hoặc SQL production.

### 8.4. Nginx config sử dụng Docker DNS

`nginx/default.conf`:

~~~nginx
server {
    listen 80;
    server_name _;

    resolver 127.0.0.11 valid=5s ipv6=off;

    location = /healthz {
        default_type text/plain;
        return 200 "proxy-ok\n";
    }

    location / {
        set $api_upstream "api:8000";
        proxy_pass http://$api_upstream;

        proxy_connect_timeout 2s;
        proxy_read_timeout 5s;

        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Lưu ý:

- `/healthz` xác nhận **Nginx còn nhận HTTP**, chưa chứng minh API/DB ready.
- `api:8000` là service name và container port trong network `frontend`.
- `resolver 127.0.0.11` dùng Docker embedded DNS trên user-defined network. Với upstream hostname nằm trong biến của `proxy_pass`, Nginx sử dụng resolver để phân giải lúc request theo cơ chế của Nginx; TTL cache trong lab được giữ ngắn.
- `$api_upstream`, `$host` và `$proxy_add_x_forwarded_for` là **biến Nginx trong file mount**, không phải biến nội suy Compose YAML.
- Lệnh `nginx -t` sẽ kiểm tra syntax, nhưng không chứng minh upstream sẵn sàng phục vụ request.

### 8.5. File `compose.yaml` hoàn chỉnh

~~~yaml
name: compose_diagnostics_lab

services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_USER: app
      POSTGRES_DB: appdb
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - pg_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -h 127.0.0.1 -U app -d appdb"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: diagnostics-api:dev
    environment:
      BIND_HOST: "0.0.0.0"
      DB_HOST: db
      DB_PORT: "5432"
    depends_on:
      db:
        condition: service_healthy
    expose:
      - "8000"
    networks:
      - frontend
      - backend
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/ready', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 10s

  proxy:
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8088}:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
    depends_on:
      api:
        condition: service_healthy
    networks:
      - frontend
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1/healthz"]
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  front-probe:
    profiles: ["diag"]
    image: python:3.12-alpine
    command: ["python", "-c", "print('run a diagnostic command')"]
    networks:
      - frontend

  back-probe:
    profiles: ["diag"]
    image: python:3.12-alpine
    command: ["python", "-c", "print('run a diagnostic command')"]
    networks:
      - backend

  port-holder:
    profiles: ["incident"]
    image: nginx:1.27-alpine
    ports:
      - "127.0.0.1:${WEB_PORT:-8088}:80"
    networks:
      - frontend

networks:
  frontend: {}
  backend:
    internal: true

volumes:
  pg_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

### 8.6. Đọc mô hình theo đúng mục tiêu

| Thành phần | Chọn gì? | Không nên nhầm |
| --- | --- | --- |
| `proxy.ports` | Publish 8088 trên loopback của host | Không phải API bind address |
| `proxy.networks` | Chỉ `frontend` | Proxy không cần DB `backend` |
| `api.networks` | `frontend` + `backend` | API có thể gọi peer ở cả hai network |
| `api.expose` | Metadata `8000` | Không publish host port |
| `api.BIND_HOST` | Bind `0.0.0.0` trong container | Không làm host tự thấy `8000` |
| `api.DB_HOST` | Docker DNS name `db` | Không phải `localhost` |
| `db.networks` | Chỉ `backend` | Front probe không có đường DB trực tiếp |
| `db.volumes` | Named volume `pg_data` | Không phải cách xử lý port/DNS |
| `db.secrets` | Password file cho PostgreSQL | Không log credential |
| `front-probe` / `back-probe` | Probe theo network | Không chạy mặc định |
| `port-holder` | Cố tình cạnh tranh 8088 khi được chọn | Không bật cùng core ngoài phần lab sự cố |

`backend.internal: true` hỗ trợ tách network theo khả năng Docker Engine/driver, nhưng **không phải tường lửa giữa các container cùng backend**. API đa mạng có thể là cầu nối ở tầng ứng dụng; không mặc nhiên là router IP.

## 9. Khởi động lab chuẩn và lập đường cơ sở

### 9.1. Kiểm tra môi trường

Đảm bảo terminal đang ở thư mục `compose-diagnostics-lab`. Không bật `COMPOSE_PROFILES` từ phiên làm việc trước:

Bash/Zsh:

~~~bash
unset COMPOSE_PROFILES
unset WEB_PORT
~~~

PowerShell:

~~~powershell
Remove-Item Env:COMPOSE_PROFILES -ErrorAction SilentlyContinue
Remove-Item Env:WEB_PORT -ErrorAction SilentlyContinue
~~~

Nếu host 8088 đã có process khác, chọn cổng trống và thay `WEB_PORT` **trước** khi chạy; không dừng dịch vụ lạ chỉ để hoàn thành lab.

Kiểm tra:

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config
~~~

### 9.2. Build API và start/wait

~~~bash
docker compose build api
docker compose up -d --wait --wait-timeout 90
docker compose ps -a
~~~

Cờ `--wait` và `--wait-timeout` yêu cầu Docker Compose plugin hỗ trợ. Nếu không, dùng `docker compose up -d` rồi kiểm tra `ps`, health và probe trong vòng lặp có deadline.

Kỳ vọng các service lõi:

- `db` healthy sau initdb.
- `api` healthy vì `/ready` thử TCP tới DB thành công.
- `proxy` healthy qua `/healthz`.
- Không có `front-probe`, `back-probe` hoặc `port-holder` được khởi động bởi `up -d` mặc định.

### 9.3. Thử HTTP từ host

Bash/Zsh:

~~~bash
curl -fsS http://127.0.0.1:8088/healthz
curl -fsS http://127.0.0.1:8088/live
curl -fsS http://127.0.0.1:8088/ready
~~~

PowerShell:

~~~powershell
Invoke-RestMethod http://127.0.0.1:8088/healthz
Invoke-RestMethod http://127.0.0.1:8088/live
Invoke-RestMethod http://127.0.0.1:8088/ready
~~~

Response của `/ready` khi DB TCP reachable:

~~~json
{
  "service": "api",
  "ready": true,
  "dbStatus": "reachable",
  "instance": "<container-hostname>"
}
~~~

Giá trị `instance` thay đổi theo container. Host port 8088 nằm trên proxy; API thực sự lắng nghe port 8000 bên trong Docker network.

### 9.4. Ghi lại trạng thái chuẩn

~~~bash
docker compose port proxy 80
docker compose ps -a
docker compose logs --timestamps --tail=60 proxy api db
~~~

Ghi các thông tin **không nhạy cảm**: Docker context, Compose version, host port, container IDs, health state, network memberships. Chúng là đường cơ sở để so sánh trước/sau các sự cố cố ý.

## 10. Lab lỗi A — Một service khác chiếm cổng 8088

**Điều kiện:** Stack chuẩn đã chạy và proxy đang publish `127.0.0.1:8088:80`. Nếu `WEB_PORT` đã đổi, lab sẽ dùng cùng port nội suy, không nhất thiết là 8088.

### 10.1. Cố tình bật một service cạnh tranh host port

~~~bash
docker compose --profile incident up -d port-holder
~~~

`port-holder` là Nginx container khác, có cấu hình published port **giống proxy**. Docker Engine thường từ chối khởi động nó vì host endpoint đã bị chiếm.

Kỳ vọng có lỗi tương đương:

~~~text
bind: address already in use
~~~

hoặc:

~~~text
port is already allocated
~~~

Lỗi port ở đây **không liên quan PostgreSQL, Docker DNS hay nội dung Python API**.

### 10.2. Xem ai là owner của endpoint

~~~bash
docker compose ps -a
docker ps --format 'table {{.Names}}\t{{.Ports}}'
docker compose port proxy 80
docker compose --profile incident ps -a port-holder
~~~

Đối chiếu:

- Proxy cũ có thể vẫn chạy và phục vụ trên port 8088.
- `port-holder` có thể ở trạng thái created/exited hoặc chưa tạo thành công.
- Bản thân hai container có thể cùng muốn container port 80; **xung đột nằm ở host port 8088**.

### 10.3. Dọn đúng service gây lỗi, không dọn toàn project

~~~bash
docker compose --profile incident rm -sf port-holder
docker compose ps -a
~~~

Lệnh `rm -sf` chỉ được dùng với **đúng service `port-holder` của project lab** và sẽ force-stop/remove nếu container đó tồn tại. Không dùng `down -v` hoặc prune toàn Engine để sửa port conflict, vì chúng có thể ảnh hưởng named volume PostgreSQL và các container không liên quan.

### 10.4. Kiểm chứng

~~~bash
docker compose port proxy 80
curl -fsS http://127.0.0.1:8088/healthz
~~~

Nếu lab dùng `WEB_PORT` khác 8088, thay URL theo port đã nội suy.

**Bài học:** Khi Engine báo bind conflict, hãy xác định **host IP:port** và container/process giữ nó. Không kết luận “network Docker hỏng” trước khi giải quyết nguồn xung đột.

## 11. Lab lỗi B — API bind `127.0.0.1` bên trong container

Đây là sự cố dễ làm nhầm vì API **có thể healthy** dù Nginx không gọi được.

### 11.1. Tạo file override `compose.bad-bind.yaml`

~~~yaml
services:
  api:
    environment:
      BIND_HOST: "127.0.0.1"
~~~

File override chỉ thay `environment.BIND_HOST` của API. Nhờ Compose merging, `DB_HOST`/`DB_PORT` và network/healthcheck từ file gốc vẫn tồn tại.

### 11.2. Recreate chỉ API với cấu hình lỗi

~~~bash
docker compose -f compose.yaml -f compose.bad-bind.yaml config --quiet
docker compose -f compose.yaml -f compose.bad-bind.yaml \
  up -d --force-recreate api
docker compose -f compose.yaml -f compose.bad-bind.yaml ps -a
~~~

PowerShell không dùng dấu `\` để nối dòng. Viết gọn trên một dòng:

~~~powershell
docker compose -f compose.yaml -f compose.bad-bind.yaml up -d --force-recreate api
~~~

Đọc log:

~~~bash
docker compose logs --timestamps --tail=60 api proxy
~~~

Bạn sẽ thấy API log `bind=127.0.0.1:8000` theo code demo.

### 11.3. Thử từ chính API: có thể vẫn 200

~~~bash
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/live',timeout=2).status)"
~~~

Healthcheck API cũng dùng loopback container `127.0.0.1:8000/ready`, nên khi DB khỏe, API vẫn có thể báo **healthy**.

### 11.4. Thử từ front-probe: phải là đường peer network

~~~bash
docker compose --profile diag run --rm --no-deps front-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/live',timeout=3).status)"
~~~

Khi API chỉ bind loopback, kết nối từ front-probe tới IP Docker network của API **thất bại**, thường là `Connection refused`.

Đây là **negative test có chủ đích**; exit code non-zero ở bước này là kết quả mong đợi của bài học, không phải lý do xóa volume.

### 11.5. Thử từ host qua Nginx

~~~bash
curl -i http://127.0.0.1:8088/live
docker compose logs --timestamps --tail=70 proxy
~~~

Nginx có thể trả HTTP 502 và log lỗi kết nối tới upstream. `/healthz` của chính proxy vẫn có thể trả 200 vì nó **không gọi API**.

### 11.6. Phân tích bốn tín hiệu

| Tín hiệu | Có thể thấy | Kết luận |
| --- | --- | --- |
| API process running | Có | PID 1 vẫn sống |
| API local healthcheck | Healthy | Loopback API hoạt động và DB TCP reachable |
| Front-probe gọi `api:8000` | Refused | Listener không mở trên Docker network interface |
| Host qua proxy `/live` | 502 | Gateway không kết nối được upstream |

Đây là lý do **chạy một probe từ cùng network với client thực tế** quan trọng hơn chỉ dựa vào `docker compose ps`.

### 11.7. Khôi phục cấu hình đúng

~~~bash
docker compose -f compose.yaml up -d --force-recreate api
docker compose -f compose.yaml up -d --wait --wait-timeout 90 api
docker compose --profile diag run --rm --no-deps front-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/live',timeout=3).status)"
curl -fsS http://127.0.0.1:8088/live
~~~

Sau khi khôi phục `BIND_HOST=0.0.0.0`, probe phía frontend phải có khả năng kết nối trở lại. Nếu vẫn lỗi, kiểm tra Nginx resolver, app logs và actual network membership thay vì tự động tăng retry.

## 12. Lab lỗi C — API không phân giải được tên PostgreSQL

### 12.1. Tạo file `compose.bad-dns.yaml`

~~~yaml
services:
  api:
    environment:
      DB_HOST: database_typo
~~~

Trong Compose gốc, service thật tên là `db`. Ở override lỗi, API cố gọi `database_typo:5432`.

### 12.2. Recreate API với hostname sai

~~~bash
docker compose -f compose.yaml -f compose.bad-dns.yaml config --quiet
docker compose -f compose.yaml -f compose.bad-dns.yaml up -d --force-recreate api
docker compose -f compose.yaml -f compose.bad-dns.yaml ps -a
~~~

API process vẫn có thể chạy và `/live` trả 200. Nhưng `/ready` thử DNS cho `database_typo`, thường thất bại và trả HTTP 503 với `dbStatus="dns_lookup_failed"`.

Sau các healthcheck cycles, API có thể thành `unhealthy`. Đây là lỗi **application configuration/Docker DNS name**, không phải vấn đề host port.

### 12.3. Quan sát khác biệt `live` và `ready` trong API

~~~bash
docker compose exec -T api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/live',timeout=2).status)"
~~~

Lệnh `/live` có thể trả 200.

Để thấy HTTP 503 mà không nhầm với lỗi Python request library, dùng:

~~~bash
docker compose exec -T api python -c "import urllib.request,urllib.error; url='http://127.0.0.1:8000/ready'; exec('try:\\n r=urllib.request.urlopen(url,timeout=2); print(r.status,r.read().decode())\\nexcept urllib.error.HTTPError as e:\\n print(e.code,e.read().decode())')"
~~~

Nếu công cụ shell/Python escaping của hệ điều hành làm câu lệnh trên khó đọc, lựa chọn đơn giản là gọi từ host:

~~~bash
curl -i http://127.0.0.1:8088/ready
~~~

miễn Nginx đã chạy và vẫn kết nối được API. HTTP 503 từ API có body `dbStatus="dns_lookup_failed"`, khác HTTP 502 do Nginx không gọi được API.

### 12.4. Kiểm tra DNS từ API qua Python standard library

~~~bash
docker compose exec -T api python -c "import os,socket; h=os.environ['DB_HOST']; print('host=',h); print(socket.getaddrinfo(h,5432,type=socket.SOCK_STREAM))"
~~~

Kỳ vọng gặp `socket.gaierror` cho tên sai.

Để thử tên **đúng**:

~~~bash
docker compose exec -T api python -c "import socket; print(socket.getaddrinfo('db',5432,type=socket.SOCK_STREAM))"
~~~

Kỳ vọng nhận địa chỉ Docker network của DB. Điều này giúp tách lỗi **biến `DB_HOST` sai** khỏi lỗi **network thiếu membership**.

### 12.5. So sánh hai probe ở hai network khác nhau

Probe ở backend có quyền thấy DB theo network:

~~~bash
docker compose --profile diag run --rm --no-deps back-probe python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); print('BACKEND DB TCP OK'); s.close()"
~~~

Probe chỉ ở frontend **không có Docker service path trực tiếp đến DB**:

~~~bash
docker compose --profile diag run --rm --no-deps front-probe python -c "import socket; print(socket.getaddrinfo('db',5432,type=socket.SOCK_STREAM))"
~~~

Trong lab thông thường, truy vấn cuối thất bại DNS. Vì tên ngắn đôi khi có thể được resolver ngoài xử lý, hãy đối chiếu network membership/IP nếu kết quả bất ngờ. Không dùng một negative DNS lookup làm **chính sách bảo mật**.

### 12.6. Khôi phục đúng tên

~~~bash
docker compose -f compose.yaml up -d --force-recreate api
docker compose -f compose.yaml up -d --wait --wait-timeout 90 api
curl -fsS http://127.0.0.1:8088/ready
~~~

Kỳ vọng `ready=true`, `dbStatus="reachable"`. Đừng thêm `backend` cho proxy hoặc publish DB `5432:5432` chỉ để sửa một typo `DB_HOST`.

### 12.7. Nếu DB thật sự chưa healthy thì sao?

Một lỗi khác có thể mang dấu hiệu `connection_refused` hoặc `timeout` khi tên `db` đã phân giải được nhưng database chưa mở listener.

Kiểm tra:

~~~bash
docker compose ps -a db
docker compose logs --timestamps --tail=120 db
~~~

Nếu database init chưa xong, chờ theo healthcheck có deadline. Nếu logs báo lỗi secret/data directory/SQL init, xử lý lỗi gốc thay vì đổi tên service hoặc tăng timeout vô hạn.

## 13. Lỗi DNS khác do network membership hoặc project scope

### 13.1. Không cùng network là nguyên nhân phổ biến

Nếu một service chỉ nối `frontend` còn `db` chỉ nối `backend`, tên `db` không nằm trong phạm vi Docker DNS nội bộ của frontend service theo topology Compose này.

Giải pháp **không phải** gắn mọi service vào mọi network. Hãy hỏi:

- Service có thực sự cần gọi DB trực tiếp không?
- Nếu có, đưa **đúng service** vào backend và cấp credential quyền tối thiểu.
- Nếu không, để nó gọi API/gateway theo đường thiết kế.
- Nếu cần kiểm thử, tạo test client tạm gắn backend thay vì mở host port DB.

### 13.2. Nhầm Compose project và Docker context

Hai project riêng có thể có service cùng tên `api` và `db` nhưng **network mặc định riêng**. Lệnh:

~~~bash
docker compose -p alpha up -d
docker compose -p beta up -d
~~~

không có nghĩa container trong project alpha tự nhìn thấy service của beta qua DNS. Cần thiết kế external/shared network có ownership, alias, routing và bảo mật rõ nếu muốn giao tiếp liên project.

Khi xử lý lỗi:

~~~bash
docker context show
docker compose ls
docker network ls
~~~

Đọc đúng project và Engine trước khi gán lỗi cho Docker DNS. Nếu dùng `-p`, dùng **cùng `-p`** cho `ps`/`logs`/`run`/`down` khi điều tra.

### 13.3. Host không tự phân giải service name

Trên host, lệnh:

~~~bash
curl http://api:8000/live
~~~

không được kỳ vọng hoạt động chỉ vì Compose đã tạo service `api`. Docker service DNS chủ yếu phục vụ **containers thuộc user-defined networks**.

Để kiểm tra từ host trong lab, gọi **published port của proxy**:

~~~bash
curl http://127.0.0.1:8088/live
~~~

Để kiểm tra trực tiếp API theo service name, dùng front-probe hoặc container khác cùng frontend network.

### 13.4. `network_mode: host` và Docker Compose service DNS

Khi một container dùng host networking, cách hoạt động của network namespace, port publishing và service DNS khác với user-defined Compose networks. Không trộn:

~~~yaml
network_mode: host
ports:
  - "8088:80"
~~~

rồi mong hai cơ chế hoạt động đồng thời như bridge network bình thường.

Dùng host network chỉ khi có yêu cầu rõ và đã kiểm tra hỗ trợ của hệ điều hành/Engine; với lab Compose nhiều service, **user-defined networks + service name** thường trực quan và tái tạo hơn.

### 13.5. DNS cache và recreate

Khi container API hoặc DB bị recreate, IP có thể thay đổi. Một proxy/ứng dụng cache IP quá lâu sẽ tiếp tục gọi endpoint cũ dù DNS đã cập nhật.

Không hardcode IP. Nếu service lâu dài có caching, phải hiểu thời gian TTL, reconnect, connection pooling và cơ chế cập nhật upstream theo client/proxy đang dùng.

## 14. Vì sao cùng một triệu chứng có nhiều nguyên nhân?

### 14.1. HTTP 502 không chỉ do DNS

Nginx có thể trả 502 khi:

- Hostname upstream không phân giải được ở thời điểm cần gọi.
- API có IP nhưng listener không mở.
- Upstream đóng kết nối bất thường.
- HTTP response upstream sai protocol hoặc đóng trước khi trả header.
- Worker/API crash hoặc bị OOM.
- Proxy có cấu hình endpoint/cổng sai.

Đọc **Nginx error log có thời điểm tương ứng** trước khi chọn giải pháp.

### 14.2. Connection refused khác timeout

| Lỗi | Thường gợi ý | Không được suy ngay |
| --- | --- | --- |
| `Connection refused` | Đích có thể reachable nhưng không có listener trên IP:port, hoặc bị từ chối chủ động | “DNS sai” |
| `Connection timed out` | Packet/route/firewall/target không phản hồi kịp, hoặc service treo | “App chưa chạy” |
| `Name or service not known` | Resolver không tìm thấy hostname theo nguồn DNS hiện tại | “Cổng bị chiếm” |
| HTTP 401/403 | Ứng dụng/proxy đã trả HTTP từ chối auth | “Không có TCP connectivity” |
| HTTP 502 | Gateway gặp lỗi khi gọi/nhận upstream | “Host port chưa publish” |
| HTTP 503 | Có thể application/proxy báo service không sẵn sàng | “DNS chắc chắn không hoạt động” |
| SQL authentication failed | DB đã nhận yêu cầu nhưng credential/role sai | “Network hỏng” |

Bảng là **gợi ý điều tra**, không phải luật tuyệt đối; firewall có thể trả reject, proxy có thể map các lỗi thành status riêng, và client libraries dùng thông điệp khác nhau.

### 14.3. `healthy` không thay kiểm tra từ bên gọi

Docker healthcheck chạy **trong container của service được kiểm tra**. Nếu API healthcheck gọi loopback, nó không kiểm tra đường Nginx → API. Nếu proxy healthcheck chỉ gọi `/healthz` nội bộ, nó không kiểm tra API/DB.

Để kiểm chứng end-to-end:

~~~text
Host → proxy published port → API HTTP /ready → DB TCP
~~~

và để phân biệt network:

~~~text
front-probe → api:8000
back-probe  → db:5432
~~~

Kết hợp nhiều mức sẽ tránh false positive.

## 15. Công cụ host theo Linux, macOS và Windows

Các lệnh dưới đây dùng để quan sát **host port 8088**. Chúng không thay thế Docker port metadata vì Docker có thể dùng NAT hoặc cơ chế forwarding không hiện như process listener bình thường.

### 15.1. Linux

~~~bash
ss -ltnp '( sport = :8088 )'
~~~

Nếu `ss` không có hoặc quyền xem process bị giới hạn:

~~~bash
sudo ss -ltnp | grep ':8088'
~~~

Chỉ dùng `sudo` khi thực sự có quyền quản trị và cần xem PID/process. Ngay cả khi `ss` không thấy process rõ ràng, vẫn xem:

~~~bash
docker ps --format 'table {{.Names}}\t{{.Ports}}'
~~~

### 15.2. macOS

~~~bash
lsof -nP -iTCP:8088 -sTCP:LISTEN
~~~

Trên Docker Desktop, published port có thể do Desktop VM/forwarding quản lý. Tên process host chỉ cho biết một phần đường đi; xem thêm `docker compose port proxy 80` và Docker Desktop context.

### 15.3. Windows PowerShell

~~~powershell
Get-NetTCPConnection -LocalPort 8088 -State Listen -ErrorAction SilentlyContinue |
    Select-Object LocalAddress, LocalPort, OwningProcess
~~~

Nếu có PID thực:

~~~powershell
Get-Process -Id 12345
~~~

`12345` chỉ là ví dụ; **thay bằng OwningProcess từ output thật**. Có thể dùng:

~~~powershell
netstat -ano | findstr ":8088"
~~~

Lưu ý Windows process listening và Docker Desktop port forwarding có thể thuộc các thành phần khác nhau; đừng kill process có PID lạ khi chưa xác định owner.

### 15.4. `localhost`, IPv4 và IPv6

Trên một số hệ điều hành/resolver, `localhost` có thể ưu tiên `::1` (IPv6), trong khi Compose chỉ publish trên `127.0.0.1` (IPv4).

Để tránh nhầm lúc chẩn đoán, dùng địa chỉ cụ thể:

~~~bash
curl -4 -v http://127.0.0.1:8088/healthz
~~~

Khi thực sự cần IPv6, phải thiết kế host binding và network/IP family phù hợp. Không kết luận ứng dụng lỗi chỉ từ việc `curl http://localhost:8088` chọn IPv6 nhưng listener chỉ ở IPv4.

### 15.5. Docker context từ xa

Nếu `docker context show` chỉ tới Engine remote:

- `ports: "127.0.0.1:8088:80"` là host binding **theo môi trường Engine**, không tự tạo port trên loopback của laptop đang gõ CLI.
- Gọi `http://127.0.0.1:8088` trên laptop có thể không thấy dịch vụ.
- Cần phương án truy cập host remote phù hợp (ví dụ kết nối mạng có kiểm soát, tunnel/forward được cấp quyền) thay vì tự đổi bind sang mọi interface.
- Đảm bảo secret source/bind mount nằm tại filesystem mà Docker daemon có thể dùng theo cơ chế runtime.

## 16. Logging, health và bằng chứng sự cố

### 16.1. Thu bằng chứng tối thiểu

Cho một incident, ghi:

~~~text
Thời điểm bắt đầu và thời điểm lỗi (múi giờ)
Docker context và Compose plugin version
Compose project name, tập file -f và profile đang dùng
Source container / destination hostname / destination port
Host binding thực và container/network membership
Container status / ExitCode / health status
Log proxy/API/DB theo timestamp
Probe DNS / TCP / HTTP và kết quả cụ thể
Thay đổi cuối cùng, kết quả sau khi rollback/sửa
~~~

Không log secret value, raw auth headers, password connection strings hay environment dump.

### 16.2. Dùng logs theo service và thời gian

~~~bash
docker compose logs --timestamps --tail=120 proxy api db
docker compose logs --timestamps --since 5m proxy api db
~~~

Nếu cần theo dõi:

~~~bash
docker compose logs --follow --tail=40 proxy api
~~~

Khi lỗi xuất hiện, dừng follow bằng Ctrl+C và đối chiếu request timestamp. Dòng “API started” chưa đủ bằng chứng Nginx đã kết nối được.

### 16.3. Health state có vòng đời riêng

~~~bash
docker compose ps -q api
~~~

Sau khi lấy container ID:

~~~bash
docker inspect API_CONTAINER_ID --format '{{json .State.Health}}'
docker inspect API_CONTAINER_ID --format 'exit={{.State.ExitCode}} oom={{.State.OOMKilled}} restarts={{.RestartCount}}'
~~~

- `State.Health.Log` cho biết một số lần probe gần đây, không phải toàn bộ lịch sử.
- `RestartCount` là của **container hiện tại**; recreate container thay ID nên không phản ánh mọi lần service được thay.
- `unhealthy` không mặc nhiên dẫn đến Engine restart container.
- `ExitCode=137` không tự chứng minh OOM; xem `OOMKilled` và metrics/Engine events nếu cần.

### 16.4. Giới hạn log growth trong lab/CI

Có thể cấu hình logging driver và rotation khi runtime hỗ trợ, ví dụ:

~~~yaml
services:
  api:
    logging:
      driver: json-file
      options:
        max-size: "10m"
        max-file: "3"
~~~

Đây là **ví dụ tùy chọn**, không phải đoạn phải copy vào mọi Compose file. Các logging drivers có options/semantics khác nhau; kiểm tra Engine config và chính sách thu logs của hạ tầng. Không chuyển logs chứa credential sang một nơi tập trung nếu chưa có redaction và phân quyền.

## 17. Tái hiện lỗi trong CI một cách an toàn

### 17.1. CI cần test đúng đường mạng, không chỉ `up -d`

Quy trình cơ bản:

1. Chọn Docker context và Compose project name **duy nhất theo job**.
2. Provision secret file trong runner theo chính sách.
3. Validate `docker compose config --quiet` với đúng file/override.
4. Build, chạy `up -d --wait --wait-timeout ...` để có health baseline.
5. Chạy **front-probe** gọi API qua service DNS.
6. Chạy **back-probe** kiểm tra TCP DB; có thể bổ sung SQL auth test.
7. Chạy HTTP qua proxy từ client container hoặc host port được cấp riêng.
8. Tái hiện lỗi ở test job cô lập; ghi stdout/stderr và exit code.
9. Thu logs/inspect metadata khi fail, không để lộ secret.
10. Cleanup đúng project, tránh `down -v` nếu volume chứa dữ liệu cần giữ.

### 17.2. Tránh host port conflict giữa CI jobs

Dù mỗi job dùng `-p` riêng, hai jobs cùng publish `127.0.0.1:8088` trên một Docker Engine vẫn có thể xung đột.

Một file override CI có thể **loại bỏ host publishing** khỏi service proxy bằng Compose tags được hỗ trợ theo phiên bản, hoặc thiết kế mô hình CI riêng không có `ports`. Không giả định chỉ đặt `-p` là đã tách TCP namespace host.

Đối với bài lab đơn giản, đặt host port duy nhất theo job:

~~~bash
export WEB_PORT=18088
docker compose -p diagnostics_ci_42 up -d --wait --wait-timeout 90
~~~

Trên runner nhiều jobs, số 18088 cũng phải được cấp **không trùng thực tế**; không có gì bảo đảm nó luôn rảnh.

Hoặc để test client ở `frontend` gọi `http://proxy:80` trực tiếp, **không cần host port**. Đây thường là phương án CI tích hợp dễ cô lập hơn.

### 17.3. Test end-to-end từ probe container

Sau khi stack chuẩn đã chạy:

~~~bash
docker compose --profile diag run --rm --no-deps front-probe python -c "import urllib.request; print(urllib.request.urlopen('http://proxy:80/ready',timeout=5).status)"
~~~

Kiểm tra API trực tiếp:

~~~bash
docker compose --profile diag run --rm --no-deps front-probe python -c "import urllib.request; print(urllib.request.urlopen('http://api:8000/ready',timeout=5).status)"
~~~

Kiểm tra DB TCP:

~~~bash
docker compose --profile diag run --rm --no-deps back-probe python -c "import socket; s=socket.create_connection(('db',5432),timeout=3); s.close(); print('DB TCP OK')"
~~~

Mỗi lệnh trả non-zero khi có exception, có thể được pipeline dùng làm tín hiệu fail. Đừng thêm `|| true` vào assert của test rồi báo pipeline pass.

### 17.4. Chờ đúng điều kiện, có deadline

~~~bash
docker compose up -d --wait --wait-timeout 90
~~~

`--wait` kiểm tra service running/healthy theo healthcheck; **không tự xác minh request từ network của client**. Vì vậy một bài test end-to-end từ `front-probe` vẫn cần thiết để phát hiện lỗi bind loopback.

Nếu CLI thiếu `--wait`, dùng polling với thời hạn rõ:

~~~bash
deadline=$((SECONDS + 60))
until docker compose --profile diag run --rm --no-deps front-probe \
  python -c "import urllib.request; urllib.request.urlopen('http://proxy/ready',timeout=3)" \
  >/dev/null 2>&1
do
  if (( SECONDS >= deadline )); then
    docker compose ps -a
    docker compose logs --timestamps --tail=80 proxy api db
    echo "ERROR: end-to-end readiness deadline exceeded" >&2
    exit 1
  fi
  sleep 2
done
echo "PASS: end-to-end ready"
~~~

Đây là cú pháp Bash dùng biến `SECONDS`. Lệnh `docker compose run --rm` mỗi lần tạo/xóa probe container có overhead; đối với CI lớn có thể dùng probe process giữ lâu hơn hoặc kiểm tra một endpoint từ container đã chạy, nhưng vẫn phải có deadline và exit code.

### 17.5. Cleanup không được xóa nhầm DB

~~~bash
docker compose down
~~~

Mặc định xóa container/network do project quản lý nhưng **giữ named volume**. Ngược lại:

~~~bash
docker compose down -v
~~~

có thể xóa named volume PostgreSQL. Chỉ dùng với project CI mới/ephemeral và ownership đã được xác minh. Không dùng nó như bước chữa lỗi DNS hoặc port occupied.

Trong pipeline thật, đặt bước diagnostics + cleanup vào `finally`/`always`/trap để vẫn chạy khi một smoke test non-zero.

## 18. Bảo mật: Chẩn đoán đúng không đồng nghĩa mở rộng truy cập

### 18.1. Đừng “sửa” bằng `ports: ["5432:5432"]`

Database cần được API gọi trên Docker network `backend`, không cần host port. Khi API không phân giải được `db`, hãy sửa tên/network đúng thiết kế. Publish 5432 ra host chỉ tạo thêm một đường truy cập, không giải quyết gốc lỗi DNS giữa container.

### 18.2. `127.0.0.1` trên host hữu ích nhưng không thay authentication

Host loopback publish có thể giảm khả năng truy cập từ mạng bên ngoài theo Engine/network config. Tuy nhiên:

- Process khác trên cùng host có thể kết nối.
- Các phiên bản Docker Engine/kiểu mạng khác nhau có hành vi host routing/NAT cần được xác minh.
- Một tunnel/proxy/forward khác vẫn có thể đưa traffic tới port đó.
- Nếu endpoint nhạy cảm, vẫn cần application authentication và các chính sách host/network phù hợp.

### 18.3. Không nối tất cả service vào cùng network chỉ để hết lỗi

Nếu proxy không phân giải `db` nhưng theo thiết kế proxy **không cần dùng database**, việc thêm `backend` cho proxy là mở rộng quyền kết nối không cần thiết.

Thay vì thế, kiểm tra dependency graph:

~~~text
Client → proxy → API → DB
~~~

Chỉ API cần backend, DB chỉ ở backend. Segmentation làm giảm tập peer có thể kết nối trực tiếp nhưng **không phải firewall per-service** hoặc quyền SQL.

### 18.4. Không debug bằng đặc quyền cao không cần thiết

Không dùng `privileged: true`, mount Docker socket hoặc `chmod -R 777` để chữa một lỗi hostname/port. Những cách đó nới quyền lớn hơn nhiều so với lỗi bạn đang điều tra.

Nếu một container minimal thiếu công cụ, dùng **probe container tạm** trên đúng network. Không cài tràn lan debug binaries vào production image.

### 18.5. Tránh lộ dữ liệu nhạy cảm trong log

Khi thu incident data, lọc:

- Database passwords, API tokens, connection strings.
- HTTP Authorization/Cookie headers.
- Full `docker inspect` output có thể chứa environment hoặc host mount paths.
- Query SQL chứa dữ liệu cá nhân.
- Host filesystem path riêng tư nếu chia sẻ ra bên ngoài nhóm quản trị.

Ghi **trạng thái/probe result**, không ghi giá trị secret.

## 19. Runbook một trang cho ba nhóm lỗi

### 19.1. Nếu `docker compose up` báo port occupied

~~~text
A1. Ghi rõ host IP:port/protocol từ thông báo lỗi.
A2. docker context show + docker compose config.
A3. docker ps --format để tìm Docker published ports.
A4. Dùng ss/lsof/Get-NetTCPConnection kiểm tra process host.
A5. Xác định owner; đổi WEB_PORT hoặc phối hợp dừng đúng process/project.
A6. docker compose up -d --force-recreate proxy.
A7. docker compose port proxy 80 + HTTP /healthz từ host.
~~~

Không dùng `down -v`, prune hoặc kill PID chưa xác minh.

### 19.2. Nếu Nginx 502 nhưng API healthy

~~~text
B1. curl /healthz của proxy và /live qua proxy.
B2. Xem Nginx error logs theo timestamp.
B3. Từ API: localhost:8000/live có hoạt động?
B4. Từ front-probe: api:8000/live có hoạt động?
B5. docker inspect NetworkSettings.Networks của proxy/API.
B6. Đọc BIND_HOST/listener thực của API.
B7. Nếu app bind loopback, sửa thành interface container phù hợp.
B8. Recreate API, test lại từ front-probe và qua proxy.
~~~

Một healthcheck loopback pass **không loại trừ** lỗi bind sai.

### 19.3. Nếu API không phân giải được tên DB

~~~text
C1. Đọc lỗi DNS cụ thể và DB_HOST thực tế.
C2. docker compose config --services; đúng tên db?
C3. Inspect frontend/backend membership.
C4. Từ API: socket.getaddrinfo(DB_HOST,5432).
C5. Thử socket.getaddrinfo('db',5432).
C6. Từ back-probe: TCP db:5432.
C7. Nếu DNS đúng nhưng TCP fail: kiểm tra DB health/listener.
C8. Nếu TCP đúng nhưng SQL fail: kiểm tra credential/schema.
C9. Sửa tên/network đúng mục đích, recreate và xác minh /ready.
~~~

### 19.4. Ma trận bằng chứng cuối cùng

| Kiểm tra | Port occupied | API bind loopback | Sai DB hostname |
| --- | --- | --- | --- |
| Engine start port-holder cạnh proxy | **Báo bind conflict** | Không liên quan | Không liên quan |
| Host `proxy/healthz` | Proxy cũ có thể vẫn 200 | 200 | 200 |
| API local `/live` | Có thể 200 | **200** | **200** |
| Front-probe gọi `api:8000/live` | Có thể 200 | **Fail** | 200 |
| API DNS `db` | Có thể đúng | Đúng | Tên đúng `db` vẫn có thể resolve |
| API DNS `database_typo` | Không liên quan | Không liên quan | **Fail** |
| API `/ready` | Thường 200 nếu core khỏe | Có thể 200 | **503** |
| Proxy `/ready` | Proxy đang hoạt động có thể 200 | Thường 502 | Thường 503 |
| Hướng sửa | Host port owner/mapping | API bind/listener | DB_HOST/network/DNS |

Đây là **kết quả mong đợi của lab**, không phải cam kết mọi lỗi ngoài thực tế sẽ xuất hiện y hệt. Lấy logs/inspect từ runtime thật để xác nhận.

## 20. Checklist review một stack trước khi triển khai

| Câu hỏi | Bằng chứng đạt |
| --- | --- |
| Docker context và Compose project đúng chưa? | `docker context show`, project name |
| File `-f` và interpolation đúng chưa? | `docker compose config` |
| Gateway có published host port phù hợp? | `docker compose port proxy 80` |
| Host port có bị chiếm không? | Docker ps + listener host |
| Chỉ public gateway, không publish DB ngoài ý muốn? | `ports` ở service phù hợp |
| API bind đúng interface container? | `BIND_HOST=0.0.0.0` hoặc interface phù hợp |
| Local healthcheck và peer probe đều qua? | `/live` tại API + front-probe HTTP |
| Proxy thực sự gọi API theo service name? | Nginx config và logs |
| API gọi DB theo service name? | `DB_HOST=db`, `DB_PORT=5432` |
| API và DB cùng network? | `backend` membership thực |
| Proxy có bị nối DB network thừa? | Không |
| Docker DNS probe được từ đúng nguồn? | `socket.getaddrinfo` |
| TCP tới container port thật sự thành công? | `socket.create_connection` |
| Healthcheck có phản ánh readiness phù hợp? | `/ready`, `pg_isready` |
| Có kiểm thử SQL auth nếu dùng DB thật? | SQL client/test role và assertion |
| Secret không nằm trong logs? | Redaction và quyền đọc log |
| Named volume mount đúng data directory? | `.Mounts` và PGDATA/PG 17 |
| CI có deadline và exit code fail? | `--wait-timeout` và smoke tests |
| CI có tên project/port riêng? | Không trùng cùng Engine |
| Cleanup không xóa nhầm dữ liệu? | Ownership rõ, tránh `down -v` |
| Có runbook theo từng lớp lỗi? | Port → bind/listener → DNS/TCP/HTTP/SQL |
| Có tái kiểm tra sau khi sửa một biến? | Before/after logs/probes |

## 21. Câu hỏi tự kiểm tra và bài tập thực hành

**Bài 1 — Đọc host port.** Giải thích chính xác `127.0.0.1:8088:80`: ba phần nằm ở host hay container? Đổi host port thành 18088 có cần đổi Nginx `listen 80` không?

**Bài 2 — `expose` so với `ports`.** API khai báo `expose: ["8000"]` nhưng không `ports`. Client trên host có mặc nhiên gọi được `localhost:8000` không? Front-probe cùng network có gọi được `api:8000` không?

**Bài 3 — Port conflict.** Hai services cố bind `127.0.0.1:8088/TCP`. Vì sao Docker Engine không cho cả hai cùng publish? Viết một chuỗi lệnh để xác định owner trước khi chọn hướng sửa.

**Bài 4 — CI parallel.** Hai Compose projects có `-p` khác nhau nhưng cùng dùng port 8088. Vì sao project isolation không tự xử lý xung đột? Đề xuất cách test HTTP không cần host port.

**Bài 5 — Bind loopback.** API bind `127.0.0.1:8000` **trong container**. Vì sao API local healthcheck có thể pass nhưng Nginx gọi `api:8000` bị refused? Trình bày cách kiểm chứng từ hai vị trí.

**Bài 6 — Bind mọi interface.** `0.0.0.0:8000` trong API container có đồng nghĩa API được publish ra Internet không? Điều gì mới quyết định host port và network access?

**Bài 7 — Docker DNS.** Tại sao API gọi PostgreSQL bằng `db:5432` thay vì `localhost:5432`? Tại sao host không tự resolve tên `db`?

**Bài 8 — Network membership.** Proxy chỉ ở `frontend`, API ở `frontend` + `backend`, DB chỉ ở `backend`. Vẽ ma trận peer có đường trực tiếp đến nhau. Proxy có cần backend để phục vụ HTTP không?

**Bài 9 — Bài lab baseline.** Tạo các file ở mục 8, khởi động core và ghi `docker compose ps -a`, `docker compose port proxy 80`, kết quả HTTP `/healthz`/`/live`/`/ready`.

**Bài 10 — Tái hiện port-holder.** Khi proxy đang chạy, bật `port-holder` theo profile incident. Ghi lỗi Engine, giải thích nguồn trùng và dọn đúng service mà không xóa `pg_data`.

**Bài 11 — Tái hiện bad bind.** Thêm `compose.bad-bind.yaml`, recreate API, so sánh API local `/live`, front-probe `api:8000/live` và host qua proxy. Hãy giải thích vì sao `healthy` không đủ.

**Bài 12 — Khôi phục bad bind.** Viết lệnh quay về file Compose gốc, recreate API và test lại từ đúng front-probe. Vì sao chỉ sửa `ports` không giải quyết gốc?

**Bài 13 — Tái hiện bad DNS.** Đặt `DB_HOST=database_typo`, quan sát `/live` 200 và `/ready` 503. Dùng `socket.getaddrinfo` từ API để so tên sai với `db` thật.

**Bài 14 — DNS khác TCP.** Nếu `getaddrinfo('db')` thành công nhưng `socket.create_connection(('db',5432))` thất bại, bạn sẽ điều tra các nguyên nhân nào tiếp theo?

**Bài 15 — HTTP status.** Phân biệt một lỗi HTTP 502 do proxy không kết nối được API với HTTP 503 từ API khi DB không sẵn sàng. Log ở đâu để nhận biết rõ?

**Bài 16 — Linux/macOS/Windows.** Viết ba lệnh tương ứng `ss`, `lsof` và `Get-NetTCPConnection` kiểm tra cổng host 8088. Vì sao cần xem thêm Docker port metadata?

**Bài 17 — Remote context.** Nếu Docker Engine ở máy từ xa, `127.0.0.1:8088` trong Compose và `localhost` trên laptop có phải cùng host không? Đề xuất cách tiếp cận có kiểm soát.

**Bài 18 — IPv6.** Vì sao `curl localhost:8088` đôi khi khác `curl 127.0.0.1:8088`? Làm sao kiểm tra IPv4 rõ ràng?

**Bài 19 — Network segmentation.** Front-probe có nên được cấp backend chỉ để kiểm tra DB không? Khi nào nên tạo back-probe riêng thay vì mở rộng network membership cho một service hiện có?

**Bài 20 — Health và logs.** Dùng `docker inspect .State.Health` và `docker compose logs --timestamps` để phân biệt restart loop, healthcheck fail và network-only failure. Vì sao `ExitCode=137` không tự kết luận OOM?

**Bài 21 — Bảo vệ dữ liệu.** Vì sao `docker compose down -v` không phải lệnh chữa port occupied hoặc DNS failure? Named volume của PostgreSQL khác host port/network ra sao?

**Bài 22 — Runbook.** Viết một runbook một trang bắt đầu từ `docker context show`, `config`, `ps -a`, `logs`, `port`, network inspect và các probe DNS/TCP/HTTP/SQL, cho phép dừng chẩn đoán ngay khi đã tìm đúng root cause.

**Bài 23 — Giảm false positive trong CI.** Thiết kế smoke test từ front-probe và back-probe có deadline, thoát non-zero khi không đạt, thu logs đã lọc và cleanup theo project name. Vì sao chỉ chờ `docker compose up --wait` vẫn có thể bỏ sót bad bind?

**Tiêu chí hoàn thành:** Bạn phải giải thích được **host port khác container port**, **host loopback khác container loopback**, **DNS service name chỉ có ý nghĩa theo network phù hợp**, và chứng minh từng sự cố bằng ít nhất hai bằng chứng runtime độc lập trước khi sửa. Sau khi khắc phục, test từ client thực tế phải pass mà không cần mở thêm DB host port, tắt phân tách network hoặc xóa named volume.

## Kết luận

Khi một stack Docker Compose không kết nối được, đừng gom mọi lỗi dưới nhãn “Docker networking hỏng”. **Port bị chiếm** xảy ra ở host publishing; **bind sai địa chỉ** xảy ra ở interface mà tiến trình lắng nghe **bên trong container**; còn **không phân giải được tên** xảy ra ở cấu hình hostname, network membership hoặc resolver. Ba lỗi có thể dẫn tới triệu chứng gần nhau nhưng yêu cầu bằng chứng và cách sửa khác nhau. Cách chẩn đoán đáng tin cậy là kiểm tra `docker compose config`, `ps`, `logs`, `port`, `inspect`, rồi chạy DNS/TCP/HTTP probes **từ đúng nơi client đang gọi**, không chỉ tin một nhãn `healthy`. Với API, reverse proxy, PostgreSQL, secret, named volume và các probe container tạm, nhóm có thể tái hiện, cô lập và khôi phục sự cố mà không mở rộng quyền mạng hay làm mất dữ liệu. Đây là kỹ năng nền tảng để vận hành stack dev/CI nhiều container một cách tái tạo được, quan sát được và an toàn hơn.
