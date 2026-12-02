# Không truy cập được dịch vụ do cổng, DNS, bind address hoặc tường lửa

Một ứng dụng Java chạy trong Docker Compose có trạng thái `Up`, healthcheck trả `healthy` và log ghi “Started application”. Tuy nhiên, người dùng không mở được `http://localhost:18088`. Container frontend báo `Connection refused` khi gọi API, trong khi một máy khác trong mạng LAN lại báo `Connection timed out`. Ba biểu hiện đều được mô tả là “Docker bị lỗi mạng”, nhưng thực tế có thể thuộc **ba vị trí khác nhau của đường truyền**.

Một kết nối tới container phải đồng thời thỏa các điều kiện: **tên đích phân giải được**, có **route và chính sách mạng phù hợp**, Docker **publish đúng host port** nếu kết nối đến từ ngoài container network, process **lắng nghe đúng port và địa chỉ bind**, và giao thức/ứng dụng **trả lời đúng yêu cầu**. Một container đang chạy không bảo đảm những điều kiện đó.

Bài thuộc chương **Sự cố và chẩn đoán** trong module Docker về Docker Engine, image, container, network, volume, Dockerfile, BuildKit và Compose; liên hệ với bảo mật runtime và vận hành thực tế. Trọng tâm là tìm nguyên nhân **không truy cập được dịch vụ do cổng, DNS, bind address hoặc tường lửa**, áp dụng phương pháp kiểm tra từ trong container ra ngoài host, thay vì tùy tiện mở port, tắt firewall hay cấp đặc quyền rộng.

**Sau bài học**, bạn có thể phân biệt container port và host port, `EXPOSE` và `ports`, loopback container và loopback host, DNS nội bộ Compose và DNS của máy khách; đọc triệu chứng refused/timeout/name resolution; dùng Docker CLI và lab Python/Compose để tìm **chặng đầu tiên bị lỗi**; thiết kế một runbook khắc phục có kiểm chứng và giữ đúng giới hạn an toàn.

## 1. Mỗi lỗi kết nối phải có một “đường đi” xác định

Không bắt đầu bằng sửa firewall. Hãy ghi: **ai gọi, gọi hostname nào, port nào, từ vị trí nào, tới Docker Engine nào?**

~~~mermaid
flowchart TD
    EXT["Browser trên máy ngoài / Internet"] --> ROUTE["DNS public, route, VPN, LB, firewall"]
    HOST["Browser/curl trên Docker host"] --> PUB["Host published IP:PORT"]
    ROUTE --> PUB
    PUB --> NAT["Docker port publishing<br/>NAT/proxy theo Engine"]
    NAT --> CIP["Container IP:8080"]
    FRONT["Container frontend"] --> DNS["Docker DNS theo shared network"]
    DNS --> CIP
    LOCAL["Process bên trong API container"] --> LOOP["127.0.0.1:8080<br/>loopback của chính container"]
    LOOP --> LISTENER["Application listener"]
    CIP --> LISTENER
    LISTENER --> HTTP["HTTP / TLS / readiness"]
~~~

Từ browser host qua published port và từ một container khác qua tên service là **hai đường khác nhau**. Chỉ một trong hai đường hoạt động không đủ kết luận đường còn lại sẽ hoạt động.

| Nơi phát request | Đích thường đúng | Điều kiện cần |
|---|---|---|
| Browser trên host chạy Docker | `http://127.0.0.1:18088` | Docker publish `127.0.0.1:18088:8080`, app listen đúng |
| Container `frontend` cùng mạng với `api` | `http://api:8080` | Docker DNS có tên `api`; app listen trên container IP |
| Process trong chính `api` | `http://127.0.0.1:8080` | App listen trên loopback container |
| Máy khác trong LAN | `http://DOCKER_HOST_IP:HOST_PORT` | Host bind trên IP phù hợp, firewall/route cho phép |
| Client từ Internet | URL ingress/proxy được phê duyệt | DNS public, TLS, firewall, proxy/upstream |
| Laptop điều khiển remote Docker Engine | Remote ingress/SSH tunnel | `localhost` laptop không phải remote host |

Không biến `http://0.0.0.0:8080` thành URL chuẩn để test. `0.0.0.0` là wildcard **khi bind socket**, không phải địa chỉ đích nên nhập trên client.

### 1.1. Các thông tin cần ghi vào ticket

- **Client:** máy host, container nào, remote CI, LAN hay Internet?
- **Hostname:** `localhost`, `api`, IP literal, DNS internal hay public?
- **Protocol/port:** HTTP/HTTPS, TCP/UDP, port bên host hay container?
- **Docker context:** đúng Engine local, Desktop hay remote chưa?
- **Compose project và files:** đúng `-f`, `-p`, profiles, environment chưa?
- **Kết quả cụ thể:** DNS fail, TCP refused, timeout, HTTP status hay TLS error?
- **Thời điểm:** sau rebuild/recreate, đổi Compose, update DNS, firewall hay certificate?
- **Phạm vi:** chỉ một client hoặc cả nhóm? IPv4 hay IPv6? Cả frontend và host cùng fail không?

Chỉ khi có đường đi, các lệnh kiểm tra mới mang ý nghĩa.

## 2. Bốn lớp thường bị nhầm lẫn

~~~mermaid
flowchart TD
    Q["Request từ client xác định"] --> D{"DNS resolve đúng IP?"}
    D -->|"Không"| DD["Kiểm hostname, service name, shared network, DNS"]
    D -->|"Có"| N{"IP có thể route qua các ACL/firewall?"}
    N -->|"Không"| NN["Kiểm subnet, host interface, publish, firewall"]
    N -->|"Có"| L{"Process listen tại IP:PORT đích?"}
    L -->|"Không"| LL["Kiểm app startup, bind address, container port"]
    L -->|"Có"| A{"HTTP/TLS và app ready?"}
    A -->|"Không"| AA["Kiểm protocol, reverse proxy, path, dependency"]
    A -->|"Có"| OK["Đường đi đạt"]
~~~

| Lớp | Ví dụ sai | Minh chứng mạnh hơn |
|---|---|---|
| **Tên/DNS** | Container frontend gọi `api` nhưng không cùng network | `getaddrinfo("api",8080)` ngay từ frontend/probe |
| **Port/publishing** | Host gọi 8080 nhưng Compose publish 18088 | `docker compose port api 8080` và inspect |
| **Bind address** | App chỉ listen `127.0.0.1:8080` trong container | App loopback OK, probe tới `api:8080` fail |
| **Route/firewall** | Host loopback OK, client từ LAN timeout | So host interface, Docker rules, upstream ACL |
| **Protocol/app** | Client gửi HTTPS vào cổng HTTP | TCP OK nhưng TLS/HTTP error, proxy logs |

**Không nhảy từ “không vào được” tới “tắt firewall”**. Đầu tiên xác định lớp sớm nhất bị lỗi.

## 3. Đọc đúng port: host IP, host port và container port

### 3.1. Cú pháp phổ biến

~~~yaml
services:
  api:
    image: example/api:1.0
    ports:
      - "127.0.0.1:18088:8080"
~~~

Đọc thành:

~~~text
HOST_IP      HOST_PORT     CONTAINER_PORT     PROTOCOL
127.0.0.1      18088            8080             tcp
~~~

`127.0.0.1` là loopback **của host nơi Docker Engine publish port**. `18088` là host port; `8080` là container port mà ứng dụng phải mở. Một container ở cùng Compose network thường gọi `api:8080`, **không gọi `api:18088`**.

Từ đúng host:

~~~bash
curl -v http://127.0.0.1:18088/
~~~

Từ một container khác cùng network:

~~~text
http://api:8080/
~~~

Không giả định Docker sẽ tự sửa sai port khi app nghe 3000 còn Compose map vào 8080.

### 3.2. `EXPOSE` trong Dockerfile không tạo host mapping

~~~dockerfile
EXPOSE 8080
CMD ["java", "-jar", "/app/api.jar"]
~~~

`EXPOSE` chỉ ghi metadata về cổng được image dự kiến sử dụng. Nó **không bắt app listen** và **không publish port** lên host. Nếu Dockerfile ghi `EXPOSE 8080`, nhưng framework đang listen port 9090, mapping vào 8080 vẫn sai.

`docker run -P` có thể publish các exposed ports bằng host ports được Docker chọn; điều đó khác `-p 18088:8080` định rõ mapping. Cần đọc host port thực bằng Docker CLI thay vì đoán.

### 3.3. `expose` trong Compose khác `ports`

~~~yaml
services:
  api:
    expose:
      - "8080"
~~~

`expose` mô tả cổng bên trong Compose, **không tạo host port publishing**. Trên user-defined bridge network thông thường, container cùng network có thể kết nối đến port app đang listen mà **không cần khai báo expose**.

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:18088:8080"
~~~

`ports` mới yêu cầu Docker xuất bản host port. Chỉ thêm `expose` không sửa được lỗi host gọi `localhost:18088` nếu chưa có `ports`.

### 3.4. Vì sao thiếu host IP có thể gây phơi nhiễm?

~~~yaml
ports:
  - "18088:8080"
~~~

Nếu không chỉ rõ host IP, Docker thường dùng default publishing address, có thể là các interface host ngoài loopback tùy Engine/network/IPv4/IPv6. Việc này **có thể mở dịch vụ ra ngoài máy** ngoài ý định.

Khi làm lab, dùng:

~~~yaml
ports:
  - "127.0.0.1:18088:8080"
~~~

Khi production cần public traffic, chọn ingress/reverse proxy và firewall/ACL đã duyệt, không chỉ thay `127.0.0.1` thành `0.0.0.0` để “chữa lỗi”.

## 4. Địa chỉ bind của ứng dụng là quyền nhận kết nối trong container

### 4.1. Nhớ ba địa chỉ khác nhau

| App bind trong container | Ý nghĩa | Client từ mạng khác trong Docker |
|---|---|---|
| `127.0.0.1:8080` | Chỉ loopback của **container** | Thường không kết nối qua container IP |
| `0.0.0.0:8080` | Mọi IPv4 interface trong container | Có thể kết nối nếu route/policy cho phép |
| `<container_ip>:8080` | Chỉ một interface container | IP dễ đổi khi recreate |
| `[::]:8080` | IPv6 wildcard | IPv4 dual-stack phụ thuộc socket/kernel |

Khai báo `ports` không thể tự biến một app đang listen `127.0.0.1` thành app listen trên container IP. Host DNAT/proxy đưa traffic tới địa chỉ container theo thiết kế bridge; nó không gọi loopback của process trong network namespace đó.

### 4.2. Ví dụ ứng dụng Java

Cấu hình có nguy cơ bị cô lập trong container:

~~~properties
server.address=127.0.0.1
server.port=8080
~~~

Với Spring Boot HTTP service cần nhận kết nối từ container khác qua bridge network:

~~~properties
server.address=0.0.0.0
server.port=8080
~~~

Nhiều framework có default listen phù hợp; không đổi bừa khi không cần. Quan trọng là **kiểm chứng socket thực**. Với Node.js, Flask, Uvicorn, Go và các server khác, option bind và defaults có thể khác nhau.

### 4.3. Khác biệt giữa app bind và host publish

~~~text
APP_BIND=0.0.0.0:8080         → process listen trong container
ports=127.0.0.1:18088:8080   → host chỉ publish loopback của host
~~~

Hai cấu hình trên **có thể phối hợp an toàn cho development**: container khác cùng network gọi app được, còn host bên ngoài chỉ thấy loopback published port khi backend hỗ trợ như vậy.

## 5. `localhost` luôn thuộc nơi chạy client

Một cấu hình hay gặp:

~~~dotenv
API_URL=http://localhost:18088
DB_HOST=localhost
~~~

Nếu hai biến được cấp cho **container frontend/API**, `localhost` không có nghĩa là Docker host hoặc container khác. Mỗi container dùng network namespace riêng (trừ khi chủ động chia sẻ network mode).

| Bên gọi | `localhost` là | Đích thường đúng |
|---|---|---|
| Browser trên laptop | Laptop | Host published port nếu Engine local |
| Frontend container | Frontend container | `http://api:8080` |
| API container | API container | `db:5432` để gọi DB service cùng network |
| Máy LAN | Chính máy LAN | Docker host hostname/IP đã được phép |
| Laptop quản lý Docker Engine remote | Laptop | Remote host/ingress hoặc SSH tunnel |

**Không hard-code container IP** để sửa lỗi `localhost`. IP container có thể đổi khi recreate, scale hoặc thay network. Dùng service DNS name và retry/reconnect hợp lý.

### 5.1. Cùng Compose network thường không cần publish cổng database

Ví dụ topology (chưa đủ cấu hình chạy PostgreSQL):

~~~yaml
services:
  api:
    image: example/api:1.0
    networks:
      - backend
  db:
    image: postgres:17-alpine
    networks:
      - backend
networks:
  backend:
~~~

API có thể tìm database bằng `db:5432` khi PostgreSQL đã listen/ready và policy cho phép, **không cần `db.ports`**. Việc không publish DB giúp giảm bề mặt tiếp xúc bên ngoài. Một PostgreSQL thật còn cần quản lý password, dữ liệu volume, backup và cấu hình khởi động riêng.

### 5.2. DNS đúng nhưng service vẫn down

Tên `db` resolve thành IP container chỉ chứng minh bước DNS; PostgreSQL có thể chưa listen, chưa qua startup hoặc cổng sai. Không đổi DNS khi chỉ cần wait/retry, kiểm app logs và readiness.

## 6. DNS nội bộ Docker Compose hoạt động trong phạm vi network

### 6.1. User-defined bridge và service names

Compose thường tạo network mặc định cho project. Các service thuộc cùng user-defined network có thể dùng **service name hoặc alias** để tìm nhau. Trên nhiều cấu hình Docker bridge, embedded DNS xuất hiện ở địa chỉ `127.0.0.11` **bên trong container**; đây là DNS resolver, **không phải IP container khác**.

~~~mermaid
flowchart LR
    F["frontend trên project network"] --> DNS["Docker embedded DNS"]
    DNS --> A["api service name → container IP"]
    F -->|"TCP tới api:8080"| A
    A -->|"TCP tới db:5432"| DB["db container trên shared network"]
    F -.-> EXT["External DNS / Internet<br/>qua resolver và route"]
~~~

Container ở **mạng khác** không tự có quyền truy cập/resolve service name, dù chúng được tạo bởi cùng một Docker daemon. Mạng `bridge` legacy mặc định cũng không đồng nhất về name resolution với user-defined bridge network; nên dùng Compose networks phù hợp.

### 6.2. Sai service name hoặc sai project

Có thể gặp:

- Frontend gọi `api` nhưng service thực là `backend`.
- Compose được chạy với `-p another-project` và tạo network riêng.
- Service `frontend` dùng `network_mode` khác và không vào network `backend`.
- `api` đã recreate, IP đổi, ứng dụng giữ connection/DNS cache cũ.
- `extra_hosts` hoặc static host file ép hostname trỏ IP đã lỗi thời.
- Name từ external DNS trùng service name dự kiến nhưng ứng dụng đang chạy ngoài Docker.

Để kiểm tra hãy **thử phân giải tên từ đúng container gọi**. Kết quả DNS từ laptop không đại diện cho DNS ở frontend container.

### 6.3. Mạng và aliases

~~~yaml
services:
  api:
    networks:
      backend:
        aliases:
          - internal-api
  frontend:
    networks:
      - backend
networks:
  backend:
~~~

Ví dụ này cho phép frontend tìm api qua tên `api` hoặc alias `internal-api` trên network `backend` theo khả năng Docker Compose. Alias có thể được chia sẻ nhiều container; không tự đảm bảo kết quả luôn chọn instance khỏe nếu có nhiều endpoint.

### 6.4. `depends_on` không chữa mọi lỗi mạng

~~~yaml
services:
  api:
    depends_on:
      - db
~~~

Dependency ordering không sửa sai DNS/bind/firewall. `depends_on` dạng dài với `condition: service_healthy` có thể giúp chờ dependency theo Compose/version và healthcheck, nhưng ứng dụng vẫn nên có retry/backoff sau khi dependency bị restart, IP đổi hoặc mất kết nối tạm thời.

## 7. Phân biệt ba thông báo lỗi phổ biến

| Lỗi | Cách hiểu ban đầu | Không được kết luận ngay |
|---|---|---|
| `Could not resolve host` / `Name or service not known` | Hostname không có lời giải DNS phù hợp từ client | “Docker Engine bị sập” |
| `Connection refused` | IP có thể đến được nhưng không có listener hoặc có chính sách actively reject | “Firewall chắc chắn tắt” |
| `Connection timed out` | Không có phản hồi đúng hạn: drop/routing/host/backend quá tải | “Chỉ do cloud firewall” |
| `Empty reply from server` | TCP thành công nhưng peer đóng trước HTTP response hợp lệ | “DNS bị lỗi” |
| HTTP `404` | Có server HTTP trả response nhưng path/virtual host sai | “Cổng đóng” |
| HTTP `502/503/504` | Proxy/upstream/health/backend timeout | “Client không reach proxy” |
| `SSL certificate problem` | TLS CA/SAN/expiry/trust không đạt | “Port chưa publish” |
| `Address already in use` | Port đang bị giữ theo namespace tương ứng | “Cần privileged” |

**Lỗi refused có thể do REJECT rule**, không chỉ do app chưa listen. **Timeout có thể do app không phản hồi**, không chỉ firewall. Vì vậy phải đối chiếu từ nhiều vị trí chứ không chỉ đọc một chuỗi lỗi.

## 8. Chuỗi lệnh quan sát trước khi thay đổi cấu hình

### 8.1. Chắc chắn đang dùng đúng Engine và Compose project

~~~bash
docker context show
docker compose version
docker compose config --quiet
docker compose ps -a
~~~

Với nhiều Compose files, project name hoặc Docker contexts, dùng đúng các tham số trong deploy:

~~~bash
docker --context TARGET_CONTEXT compose -p TARGET_PROJECT ps
~~~

`TARGET_CONTEXT` và `TARGET_PROJECT` là placeholder; thay bằng tên đã kiểm chứng. `docker compose ps` trống có thể do **sai project** chứ không phải các container đã biến mất.

### 8.2. Xem logs và port mapping

~~~bash
docker compose logs --tail 80 web
docker compose ps
docker compose port web 8080
docker compose config
~~~

`docker compose port web 8080` hiển thị mapping host address/port của container port được publish, nếu có. `config` có thể chứa biến môi trường/secrets đã được nội suy; **không sao chép output nguyên văn lên ticket công khai**.

Nếu output `docker ps` chỉ thấy `8080/tcp` mà **không thấy `HOST_IP:HOST_PORT->8080/tcp`**, đó có thể chỉ là exposed metadata, chưa phải mapping ra host.

### 8.3. Xem port bindings và network runtime

Trong Bash/macOS/WSL cho service một replica:

~~~bash
CID="$(docker compose ps -q web)"
docker inspect "$CID" --format 'ports={{json .NetworkSettings.Ports}}'
docker inspect "$CID" --format 'bindings={{json .HostConfig.PortBindings}}'
docker inspect "$CID" --format 'networks={{json .NetworkSettings.Networks}}'
~~~

Nếu service có nhiều replica, `ps -q` có thể trả nhiều ID; phải xử lý từng ID. Trong PowerShell dùng lệnh riêng:

~~~powershell
docker compose ps -q web
docker inspect CONTAINER_ID --format '{{json .NetworkSettings.Ports}}'
~~~

Thay `CONTAINER_ID` bằng ID thực, không dùng cú pháp gán biến Bash nguyên xi trên PowerShell.

### 8.4. Kiểm listener từ chính container

Nếu image có Python:

~~~bash
docker compose exec -T web python -c \
  'import socket; s=socket.create_connection(("127.0.0.1",8080),timeout=3); print("loopback TCP OK"); s.close()'
~~~

Đây là **TCP test từ chính web container**, chưa chứng minh một container khác có thể vào. Nếu có `ss` hoặc `netstat`, kiểm socket listen đúng địa chỉ và port; minimal/distroless image có thể không chứa công cụ, không cần cài thêm vào image production chỉ để debug.

### 8.5. Kiểm từ đúng máy khách

Từ host có mapping:

~~~bash
curl -v --connect-timeout 3 http://127.0.0.1:18088/
~~~

Trên PowerShell dùng `curl.exe` để tránh alias. Từ máy khác trong LAN/Internet, thay đích bằng **DNS/IP của host/ingress đã được phép truy cập**, không dùng `localhost`.

## 9. Lab A — Một HTTP service có thể kiểm từ host và trong Compose network

Lab sử dụng image `python:3.12-alpine` và thư viện chuẩn Python. Mục tiêu là tạo baseline có thể tái hiện trên Docker Engine Linux containers và Compose plugin **mà không cần Dockerfile, database, firewall edits hay root privileges trong app**.

**Điều kiện an toàn:** dùng một thư mục riêng tên `docker-network-troubleshooting-lab` trên Engine được phép; cổng `18088` chưa bị chiếm; chỉ publish `127.0.0.1`, không mở lab trên mọi interface; không dùng `--privileged` hay mount Docker socket. Nếu không có kết nối registry, dùng image Python đã được tổ chức phê duyệt và có sẵn. Không chạy lab trên production hoặc remote context không được giao.

### 9.1. File `compose.yaml`

~~~yaml
services:
  web:
    image: python:3.12-alpine
    user: "10001:10001"
    working_dir: /tmp
    command:
      - python
      - -u
      - -c
      - |
        import os
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        bind_addr = os.environ.get("BIND_ADDR", "0.0.0.0")
        print("bind=%s:8080" % bind_addr, flush=True)
        ThreadingHTTPServer(
            (bind_addr, 8080), SimpleHTTPRequestHandler
        ).serve_forever()
    environment:
      BIND_ADDR: "0.0.0.0"
    ports:
      - "127.0.0.1:18088:8080"
    read_only: true
    tmpfs:
      - /tmp:rw,nosuid,nodev,size=16m
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/',timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 3
      start_period: 5s

  probe:
    image: python:3.12-alpine
    profiles:
      - diagnostics
    command: ["python", "-c", "print('probe ready')"]
~~~

**Ý nghĩa:**

- `web` listen port 8080; `BIND_ADDR` là runtime environment của ứng dụng Python.
- Container chạy non-root, root filesystem readonly; `/tmp` là tmpfs writable cho thư mục server.
- `127.0.0.1:18088:8080` publish chỉ loopback **của Docker host**.
- Healthcheck gọi `127.0.0.1:8080` **bên trong web container**. Điều này có chủ đích: lát nữa ta chứng minh healthy vẫn có thể không truy cập được từ ngoài.
- `probe` là container chẩn đoán riêng. Vì có profile `diagnostics`, nó không tự chạy cùng `up -d web` nhưng vẫn có thể được gọi trực tiếp bằng `docker compose run probe ...`.
- Server chỉ phục vụ directory listing của thư mục tạm; không đặt dữ liệu riêng tư trong lab. Python `http.server` không phải web server production.

### 9.2. Chạy baseline

Trong thư mục lab:

~~~bash
docker context show
docker compose config --quiet
docker compose up -d web
docker compose ps
docker compose logs --tail 30 web
~~~

Nếu `docker compose up` lỗi vì port conflict, không dừng container khác: chọn một cổng lab host khác rồi cập nhật ví dụ cho nhất quán.

### 9.3. Kiểm từ host

~~~bash
docker compose port web 8080
curl -i --connect-timeout 3 http://127.0.0.1:18088/
~~~

Dự kiến HTTP 200 khi app đã listen. Có thể cần gọi lại sau khi startup. Đường dẫn `/` trả directory listing của `/tmp`; nội dung cụ thể không quan trọng.

Trên Windows PowerShell:

~~~powershell
curl.exe -i --connect-timeout 3 http://127.0.0.1:18088/
~~~

### 9.4. Kiểm từ chính web container

~~~bash
docker compose exec -T web python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/",timeout=3).status)'
~~~

Dự kiến in `200`. Đây là loopback **trong web**.

### 9.5. Kiểm Docker DNS từ probe container

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(socket.getaddrinfo("web",8080,type=socket.SOCK_STREAM))'
~~~

Sau đó kiểm HTTP **qua Docker network**:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; print(urllib.request.urlopen("http://web:8080/",timeout=3).status)'
~~~

Dự kiến in `200`. `probe` và `web` dùng Compose network mặc định. Không cần host port 18088 để probe gọi web; `web:8080` là đường mạng nội bộ.

### 9.6. Ghi bảng baseline

| Test | Kỳ vọng |
|---|---|
| `docker compose ps` | web chạy, health tiến tới healthy |
| Host `127.0.0.1:18088` | HTTP 200 |
| Web `127.0.0.1:8080` | HTTP 200 |
| Probe DNS `web` | Resolve được container IP |
| Probe `web:8080` | HTTP 200 |
| `web:18088` | Không phải container port web nghe |
| LAN dùng `HOST_LAN_IP:18088` | Không được mặc định truy cập chỉ từ loopback mapping |

## 10. Lab B — App chỉ bind loopback, health vẫn xanh nhưng bên ngoài lỗi

### 10.1. Chỉ sửa một dòng

Đổi:

~~~yaml
environment:
  BIND_ADDR: "0.0.0.0"
~~~

thành:

~~~yaml
environment:
  BIND_ADDR: "127.0.0.1"
~~~

Giữ nguyên `ports` và các network. Như vậy chỉ thay điều kiện **app listener**, không thay DNS, firewall hay host published port.

### 10.2. Áp dụng qua Compose

~~~bash
docker compose config --quiet
docker compose up -d --no-build web
docker compose ps
docker compose logs --tail 20 web
~~~

Vì environment thay đổi, Compose thường recreate container để áp dụng. `docker compose restart` **không nhận lại runtime environment mới của Compose model**; không dùng chỉ restart để thử thay đổi BIND_ADDR.

### 10.3. Test 1 — Trong web vẫn hoạt động

~~~bash
docker compose exec -T web python -c \
  'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8080/",timeout=3).status)'
~~~

Dự kiến `200`. Healthcheck cũng thường báo `healthy` vì cùng dùng **loopback nội bộ**.

### 10.4. Test 2 — Probe biết DNS nhưng không kết nối

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(socket.getaddrinfo("web",8080,type=socket.SOCK_STREAM))'
~~~

Tên `web` vẫn resolve. Thử kết nối:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",8080),timeout=3); print("TCP OK"); s.close()'
~~~

Dự kiến lệnh **thất bại** với exception socket, thường connection refused. Một exit code khác 0 là kết quả lab có chủ đích, không phải lỗi bài học.

### 10.5. Test 3 — Host published port không tới được app

~~~bash
curl -v --connect-timeout 3 http://127.0.0.1:18088/
~~~

Thông thường sẽ không nhận HTTP 200 vì published port đưa gói tới **container IP:8080**, còn app chỉ nghe loopback container. Tùy NAT/proxy/backend, lỗi hiển thị có thể khác (refused, reset, empty reply hoặc timeout); không chỉ dựa vào một câu chữ.

### 10.6. Phân tích nguyên nhân gốc

~~~text
web container: local 127.0.0.1:8080  → PASS
web healthcheck: local loopback      → PASS
probe: web container IP:8080          → FAIL
host: 127.0.0.1:18088 → container IP  → FAIL
~~~

Kết luận: **sai bind address của ứng dụng**. Không phải DNS của `web`, không phải thiếu host port, và không cần cấp thêm Linux capabilities.

### 10.7. Khôi phục baseline

Đổi `BIND_ADDR` lại `0.0.0.0`, rồi:

~~~bash
docker compose up -d --no-build web
docker compose ps
curl -i http://127.0.0.1:18088/
~~~

Sau khi app sẵn sàng, host và probe phải hoạt động lại theo baseline.

## 11. Lab C — Sai container port và sai DNS là hai lỗi khác nhau

### 11.1. Dùng đúng service name nhưng sai port

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",18088),timeout=3); print("TCP OK");s.close()'
~~~

Dự kiến **fail**, vì 18088 là **host port**; Python web chỉ listen **container port 8080**. Tên `web` vẫn có thể resolve đúng IP. Sửa bằng `web:8080`:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",8080),timeout=3); print("TCP OK");s.close()'
~~~

Dự kiến `TCP OK` nếu baseline đang chạy.

### 11.2. Dùng sai hostname

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(socket.getaddrinfo("not-a-service-for-this-lab",8080,type=socket.SOCK_STREAM))'
~~~

Dự kiến lỗi phân giải tên. Tăng timeout TCP hoặc mở firewall không giúp hostname không có DNS record. Kiểm tra service name, network attachments, project name và aliases.

### 11.3. Phân loại kết quả

| Test | DNS | TCP | Kết luận |
|---|---|---|---|
| `web:8080` (baseline) | PASS | PASS | Đường container-to-container phù hợp |
| `web:18088` | PASS | FAIL | Sai container port |
| `not-a-service-for-this-lab:8080` | FAIL | Không thử được | Sai hostname/DNS scope |
| `web:8080` khi BIND_ADDR loopback | PASS | FAIL | App không listen container IP |

Lab này là bằng chứng vì sao phải **tách DNS khỏi port và listener** trong bất kỳ báo cáo sự cố nào.

## 12. Lab D — Host loopback published port không phải cổng LAN

Với baseline đã khôi phục, Compose vẫn dùng:

~~~yaml
ports:
  - "127.0.0.1:18088:8080"
~~~

Trên host/Docker Desktop host, `curl http://127.0.0.1:18088` có thể trả 200. Từ một máy khác trong LAN, `curl http://HOST_LAN_IP:18088` **không được mặc định** thành công vì host mapping chỉ bind IPv4 loopback.

### 12.1. Phân biệt hai wildcard

~~~text
App BIND_ADDR=0.0.0.0       → mọi IPv4 interface TRONG container
Host publish=127.0.0.1      → chỉ IPv4 loopback CỦA host
~~~

Thay `BIND_ADDR` của app không biến host publish thành public listener. Ngược lại, thay published IP thành mọi interface có thể tạo rủi ro exposure, không phải một bước debug vô hại.

### 12.2. Có nên tạm đổi thành `0.0.0.0:18088:8080`?

**Không làm trên host production hoặc máy chung chỉ để thử.** Nếu cần client từ xa truy cập, phải có ingress/VPN/firewall/ACL và quyết định phân vùng mạng được phê duyệt. Với nhu cầu xem dịch vụ trong remote lab qua SSH, có thể cân nhắc **SSH port forwarding** đã được quản lý (xem phần sau) thay vì mở service cho toàn LAN/Internet.

### 12.3. Dọn lab an toàn

Khi xong các lab và đã xác nhận đang ở đúng thư mục/project:

~~~bash
docker compose down
~~~

`down` xử lý container/network của project lab; đừng thêm `--volumes` hoặc chạy `docker system prune` vì không cần thiết. Image Python có thể còn nằm trong image store; không ảnh hưởng mục tiêu chẩn đoán.

## 13. Tường lửa và Docker-published ports: kiểm tra đúng đường gói tin

### 13.1. Một gói từ máy ngoài có thể đi qua nhiều firewall

~~~mermaid
flowchart LR
    CLIENT["Client trong LAN/Internet"] --> ACL["Router, VPN, cloud ACL, load balancer"]
    ACL --> NIC["Network interface của Docker host"]
    NIC --> FILTER["Host firewall và Docker-managed rules"]
    FILTER --> PORT["Published port: DNAT/proxy tùy backend"]
    PORT --> VETH["Bridge / veth / container IP"]
    VETH --> APP["App listener"]
~~~

Không phải request nào cũng qua đúng chuỗi trên: Docker Desktop sử dụng Linux VM và cơ chế port forwarding của hệ điều hành host; Docker Engine có thể chạy với backend iptables hoặc nftables; host-network mode là một topology khác. Mục tiêu của sơ đồ là tách **ngoài host**, **host firewall**, **Docker networking** và **listener**.

### 13.2. Vì sao không thể kết luận “UFW deny nên Docker port được chặn”?

Trên các cấu hình Linux Engine phổ biến, Docker quản lý các rule NAT/filter riêng cho container traffic. Traffic tới **published port** có thể đi qua các chain khác với traffic vào process host thông thường; vì thế một rule UFW ở một chain không nhất thiết chặn lưu lượng theo cách người vận hành dự đoán.

Đặc biệt:

- Docker có thể dùng NAT/forwarding và chain filter riêng.
- Trên một số backend iptables, `DOCKER-USER` là nơi người vận hành đặt rule kiểm soát forward traffic theo thiết kế; thứ tự xử lý packet và giá trị địa chỉ sau DNAT rất quan trọng.
- Với backend nftables hoặc phiên bản Engine khác, tên chain và mô hình tương tác cần xem **tài liệu của phiên bản thực**.
- Docker Desktop còn có host OS firewall/VM networking, nên không thể copy mù quáng các lệnh Linux native.
- Cloud security group và load balancer có thể chặn trước khi gói tới host.

**Không dùng bài lab để flush iptables/nftables, disable UFW/firewalld hoặc thêm rule allow-all.** Một thay đổi thiếu hiểu biết có thể phơi toàn bộ Docker host, ảnh hưởng cả database/container khác.

### 13.3. Cách điều tra firewall theo chiều từ trong ra ngoài

| Bước | Nếu kết quả đạt | Nếu thất bại |
|---|---|---|
| App container loopback `127.0.0.1:8080` | App có listener local | App/config/port chưa đúng |
| Probe cùng network `web:8080` | Docker DNS/bridge và listener phù hợp | Bind address, network membership hoặc policy |
| Docker host `127.0.0.1:18088` | Published-port path local phù hợp | Mapping, bind host, NAT/proxy hoặc firewall host |
| LAN client `HOST_LAN_IP:HOST_PORT` | Host interface/ACL LAN phù hợp | Loopback-only mapping hoặc host/upstream firewall |
| External client qua ingress | End-to-end path phù hợp | DNS public, LB, cloud ACL, TLS/proxy/upstream |

Nếu **container probe còn không tới web:8080**, đừng khởi đầu bằng mở cloud security group. Nếu **host loopback tới được nhưng LAN không**, hãy kiểm host bind IP và ACL ngoài. Một test ở đúng chặng giúp tránh nới quyền sai tầng.

### 13.4. Refused và timeout không thay packet evidence

Một firewall **DROP** có thể gây timeout; firewall **REJECT** có thể khiến client nhận refused/reset/ICMP, tùy policy. Nhưng app chưa listen cũng có thể trả refused, backend quá tải hoặc network route lỗi có thể gây timeout.

Không thể dùng duy nhất thông báo `Connection refused`/`Connection timed out` để suy chính xác rule nào gây ra. Kết hợp TCP probe theo từng vị trí, logs và inspection của các firewall thiết bị được cấp quyền.

## 14. Docker Desktop và Docker Engine từ xa: cùng lệnh, khác host

### 14.1. Docker Desktop không phải Linux host native

Trên Windows/macOS, Docker Desktop chạy Linux containers trong backend VM/WSL (theo nền tảng) và cung cấp port forwarding giữa host OS và Engine. Vì vậy:

- `http://localhost:18088` thường có thể dùng trên host nếu đã publish port đúng và Docker Desktop networking hỗ trợ.
- Container IP trên bridge network không nhất thiết có thể kết nối trực tiếp từ browser Windows/macOS.
- Firewall của Windows/macOS, backend VM, IPv4/IPv6 và VPN có thể ảnh hưởng.
- Docker CLI có thể trỏ sang **Engine remote** thay vì Engine Docker Desktop, dù người dùng đang mở Docker Desktop.
- Thay đổi mạng của Desktop VM không nên là cách sửa đầu tiên; dùng Docker context và host published-port path chuẩn.

### 14.2. Remote Engine: `localhost` của laptop không phải remote host

Giả sử laptop dùng SSH Docker context để quản trị Linux host. Service trên remote có:

~~~yaml
services:
  web:
    image: approved-web-image:version
    ports:
      - "127.0.0.1:18088:8080"
~~~

Published port thuộc **host Docker Engine remote**. Nếu trên laptop chạy:

~~~bash
curl http://127.0.0.1:18088/
~~~

request sẽ đến **localhost laptop** chứ không tự tìm remote host. Đừng đổi thành publish mọi interface chỉ để laptop truy cập.

### 14.3. Tùy trường hợp, dùng SSH port forwarding được phê duyệt

~~~bash
# MẪU chỉ cho host lab và người được phép kết nối SSH.
ssh -N -L 18089:127.0.0.1:18088 user@remote-docker-host
~~~

Trong terminal khác trên laptop:

~~~bash
curl -v http://127.0.0.1:18089/
~~~

Nếu SSH server chính là Docker host, tunnel chuyển local port 18089 tới remote loopback port 18088. Nếu kết nối SSH qua bastion khác Docker host, đường đích phải được thiết kế theo topology và policy thực; không mặc định bastion có thể đến loopback Docker host.

Tunnels cần được kiểm soát identity, phạm vi và audit. Chúng **không thay authentication của ứng dụng**, không phải cách vượt qua quyết định chặn network của tổ chức.

### 14.4. Đọc đúng Engine trước khi can thiệp

~~~bash
docker context ls
docker context show
docker info --format 'engine={{.Name}}'
docker compose ps
~~~

Trong runbook production, dùng `docker --context CONTEXT compose ...` hoặc lựa chọn endpoint được kiểm soát, xác nhận `docker info` từ daemon trước thay đổi. Một người đọc `docker compose ps` rỗng ở context sai không nên “recreate mọi service” trên context khác theo suy đoán.

## 15. Container gọi dịch vụ host: `host.docker.internal` không phải DNS service name

### 15.1. Khi app cần kết nối tới một process trên host

Một số workflow development có database hoặc API mock chạy **trên host OS**, còn frontend chạy trong container. Khi container dùng `localhost:3000`, nó gọi port 3000 **trong chính container**.

Trên Docker Desktop, alias `host.docker.internal` thường được cung cấp để container truy cập endpoint thích hợp phía host:

~~~text
http://host.docker.internal:3000
~~~

Dịch vụ host vẫn phải listen trên interface/địa chỉ có thể nhận đường đi từ Docker Desktop và được host firewall cho phép. Alias không làm dịch vụ tự mở port hay vượt auth.

### 15.2. Trên Linux Engine không nên giả định alias tồn tại sẵn

Với những Docker Engine Linux hỗ trợ `host-gateway`, có thể khai báo:

~~~yaml
services:
  worker:
    image: approved-worker:version
    extra_hosts:
      - "host.docker.internal:host-gateway"
~~~

Đây là ví dụ **khả năng ánh xạ hostname tới host gateway**, không phải một chuẩn DNS cross-platform luôn hoạt động. Kết quả phụ thuộc daemon/network và khả năng host service nhận kết nối; firewall vẫn áp dụng.

**Nếu cả hai process đều ở Compose containers cùng network, ưu tiên service name như `db:5432` hoặc `api:8080`.** Không đưa traffic vòng qua host bằng `host.docker.internal` để che lỗi cấu hình Compose.

### 15.3. Không trộn địa chỉ client và server

| Người gọi | Dùng `localhost` để tới ai? | Khi nào dùng tên khác |
|---|---|---|
| Browser host | Chính host | Published port tới container |
| Container | Chính container | Tên Compose service để tới container khác |
| Container muốn tới host | Không thể chỉ dựa vào localhost | Desktop alias hoặc gateway được quản lý |
| Laptop nối remote Engine | Chính laptop | Remote address/ingress/tunnel |

## 16. IPv4/IPv6 và hiện tượng “máy này được, máy kia không”

### 16.1. Một hostname có thể có A và AAAA records

`localhost` trên hệ điều hành có thể resolve thành cả:

~~~text
127.0.0.1
::1
~~~

App chỉ listen IPv4 `0.0.0.0`, hoặc Docker chỉ publish host `127.0.0.1`, không tự bảo đảm đường IPv6 `::1` hoạt động. Ngược lại, bind `[::]` không luôn đồng nghĩa dual-stack IPv4, vì cấu hình socket/kernel `IPV6_V6ONLY` và platform có thể khác.

So sánh từ **cùng client**:

~~~bash
curl -4 -v --connect-timeout 3 http://localhost:18088/
curl -6 -v --connect-timeout 3 http://localhost:18088/
curl -v --connect-timeout 3 http://127.0.0.1:18088/
~~~

Với Compose lab chỉ publish IPv4 loopback, kết quả IPv6 không được kỳ vọng luôn thành công. Một curl chỉ định `-6` fail **không đồng nghĩa server IPv4 bị lỗi**.

### 16.2. Docker bridge IPv6 cần điều kiện hạ tầng

Khi yêu cầu IPv6 thật, cần kiểm:

- Docker daemon/network có bật và cấp IPv6 cho container không?
- App có listen trên địa chỉ IPv6 thích hợp?
- Published port/host listener có IPv6 không?
- IPv6 route và host/cloud firewall có mở đúng phạm vi?
- DNS AAAA có chỉ tới endpoint có thể phục vụ không?
- Reverse proxy và certificate dùng đúng hostname không?

Không tự bật IPv6 ở Docker daemon hay chỉnh sysctl production chỉ để xử lý một test; đó là thay đổi hạ tầng cần phê duyệt.

### 16.3. Kết quả DNS của host không chứng minh DNS của container

Có thể dùng công cụ host để xem DNS public, nhưng tên Compose `web` chỉ tồn tại trong Docker network scope. Với lab, cách trực tiếp nhất là thực hiện `socket.getaddrinfo("web",8080)` từ **probe container** chứ không phải từ laptop.

Nếu app Java cache DNS lâu hoặc giữ connection pool đến IP cũ sau recreate, cần xem TTL, retry/re-resolve và static hosts entries. Không hard-code IP container làm giải pháp mặc định.

## 17. Reverse proxy, TLS và lỗi HTTP không phải lỗi port thuần túy

### 17.1. TCP thành công mới là bước đầu

Lệnh:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",8080),timeout=3); print("TCP OK");s.close()'
~~~

chỉ chứng minh TCP connection thành công. Nó không xác nhận HTTP route, TLS certificate, reverse proxy host header, authentication hoặc nghiệp vụ database.

Nếu HTTP trả `404`, thông thường đã đến **một HTTP server**, nhưng path/virtual host không phù hợp. Nếu trả `401/403`, cần xem auth/authorization, không tắt firewall hay thêm privileged để chữa.

### 17.2. HTTPS gửi vào cổng chỉ nhận HTTP

Ví dụ:

~~~text
Client: https://docker-host:18088
App:    http://container-ip:8080
~~~

Nếu cổng host chỉ chuyển thẳng tới HTTP server, TLS handshake sẽ không đúng. Có thể gặp thông báo như `wrong version number`. Cách sửa là thiết kế điểm TLS termination/ingress hoặc dùng đúng scheme và port, **không tắt certificate validation**.

### 17.3. `502 Bad Gateway` nghĩa là gì trong hệ thống Compose?

Một trình duyệt nhận `502` từ Nginx/Traefik/ingress có thể đã kết nối **thành công tới proxy**, nhưng proxy không thể dùng upstream.

Phải kiểm:

1. Proxy và API có shared network/routing phù hợp?
2. Upstream đang trỏ `api:8080` hay nhầm `localhost:8080` của container proxy?
3. API có listen trên container IP/port và đã startup?
4. Có HTTP/TLS scheme mismatch giữa proxy và upstream không?
5. DNS app/cache có giữ IP cũ sau recreate không?
6. Dependency/database lỗi khiến API trả lỗi hoặc ngắt request?
7. Health/readiness và timeout của proxy có hợp lý?
8. Proxy log có cho biết `connection refused`, `upstream timed out` hay `no live upstreams` không?

`503` thường liên quan backend unavailable hoặc application response theo thiết kế; `504` là gateway timeout trong một số proxy. Các mã số này là **tín hiệu chọn tầng chẩn đoán**, không phải bằng chứng duy nhất về firewall.

### 17.4. Không biến `0.0.0.0` thành giải pháp HTTP status

App `404` do route path, `401` do authentication hoặc `502` do proxy upstream không nhất thiết được giải quyết bằng bind wildcard. Chỉ thay bind khi đã chứng minh request **không thể đến listener qua network**.

## 18. Docker Compose thực tế có thể khác file bạn đang nhìn

### 18.1. Nhiều file `-f` và environment interpolation

~~~bash
docker compose -f compose.yaml -f compose.override.yaml config
~~~

File thứ hai có thể thay `ports`, `networks`, `command`, `environment`, `network_mode`. Nếu deployment dùng `compose.prod.yaml` và người debug chỉ xem `compose.yaml`, mapping đọc được từ source không phải model thực.

Hãy dùng **đúng Compose files, project name, profile, env sources và Docker context** như khi triển khai. `docker compose config` giúp render model cuối, nhưng không tự chứng minh host listener/firewall đang hoạt động.

### 18.2. `restart` không áp dụng thay đổi cấu hình container mới

Khi đổi:

~~~yaml
environment:
  BIND_ADDR: "127.0.0.1"
~~~

thành:

~~~yaml
environment:
  BIND_ADDR: "0.0.0.0"
~~~

chỉ chạy `docker compose restart web` sẽ khởi động lại container theo environment đã chốt khi tạo; nó **không tự nạp lại Compose model và recreate**.

Với thay đổi env, published ports, mount hoặc network, dùng `docker compose up -d web` để Compose áp dụng config mới khi cần. Không dùng `docker compose down --volumes` để “reset mạng”: thao tác đó có thể làm mất dữ liệu volume của project.

### 18.3. `network_mode: host` là một topology khác

~~~yaml
services:
  api:
    image: approved-api:version
    network_mode: host
~~~

Với host network trên Linux Engine, container chia sẻ network namespace host theo cơ chế nền tảng. Nó không dùng bridge port publishing thông thường; khai báo `ports` cùng `network_mode: host` có thể không hợp lệ hoặc không có tác dụng theo Compose/runtime.

Không chuyển sang host networking chỉ để “localhost đúng” nếu chưa đánh giá cách ly, port conflict, firewall và đặc quyền. Docker Desktop có hỗ trợ host networking phụ thuộc phiên bản/thiết lập với hạn chế riêng; không suy từ Linux native.

### 18.4. Hai project có thể không thấy nhau

Compose tạo network theo project. Dùng cùng service name `api` trong project A/B không khiến frontend project A tự resolve API project B. Nếu thật sự cần network external chung, thiết kế/khai báo network đó một cách có kiểm soát, cân nhắc phân vùng bảo mật.

### 18.5. `docker compose run` không chứng minh service `up` đã đổi

`docker compose run --rm probe ...` tạo one-off container dùng để thử mạng. Nếu chạy `docker compose run web`, container one-off không thay container web đang publish port do `up` quản lý. Để kiểm endpoint thật hãy xem `docker compose ps`, container ID, port mapping và request từ vị trí mong muốn.

## 19. Công cụ kiểm socket, DNS và port mà không tăng đặc quyền

### 19.1. Lệnh `ss`/`netstat` cần đúng namespace

Trên host hoặc container đã cài công cụ:

~~~bash
ss -lnt
ss -lntp
~~~

`ss` trên **host** cho biết socket trong network namespace host và có thể gồm listener/proxy do Docker tạo tùy backend. Nó không tự liệt kê **mọi process listen trong bridge network namespace của từng container**.

Những địa chỉ thường thấy:

~~~text
127.0.0.1:8080     → chỉ IPv4 loopback
0.0.0.0:8080       → IPv4 wildcard
[::]:8080          → IPv6 wildcard theo socket settings
~~~

Nếu image minimal không có `ss`, ưu tiên Python socket test, application logs hoặc một diagnostic container được phê duyệt trên đúng network.

### 19.2. Kiểm TCP khác kiểm HTTP

~~~bash
# Trong lab, kiểm TCP qua Compose network:
docker compose run --rm --no-deps probe python -c \
  'import socket; s=socket.create_connection(("web",8080),timeout=3); print("TCP OK");s.close()'
~~~

Kết nối TCP thành công không chứng minh route HTTP hoặc dependency. Sau TCP test, kiểm endpoint thật:

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import urllib.request; r=urllib.request.urlopen("http://web:8080/",timeout=3); print(r.status);r.close()'
~~~

### 19.3. DNS phải được kiểm từ đúng client

~~~bash
docker compose run --rm --no-deps probe python -c \
  'import socket; print(socket.getaddrinfo("web",8080,type=socket.SOCK_STREAM))'
~~~

`getaddrinfo` thành công không chứng minh route/port; chỉ cho biết tên đã phân giải thành địa chỉ phù hợp ở client đó.

### 19.4. Docker inspect phản ánh cấu hình chứ không thay packet trace

~~~bash
docker compose port web 8080
docker compose ps
docker compose logs --tail 30 web
~~~

Các lệnh này thường an toàn hơn việc thay firewall/daemon. Nếu cần packet capture, routing/firewall changes hoặc xem host namespace, phải có quyền quản trị và kế hoạch giữ bí mật traffic theo policy. **Không dùng `--privileged` chỉ để chẩn đoán port**.

### 19.5. Proxy environment có thể đánh lạc hướng kết quả curl

`HTTP_PROXY`, `HTTPS_PROXY` hoặc `NO_PROXY` có thể khiến curl dùng proxy thay vì đường trực tiếp. Khi `curl -v` hiển thị sử dụng proxy, một lỗi DNS/TCP có thể xảy ra giữa client và proxy, hoặc proxy với backend. Trong production, kiểm proxy policy trước khi thay env; không tự bỏ proxy bảo mật.

## 20. Bảng triệu chứng → tầng kiểm tra → xử lý phù hợp

| Triệu chứng | Tầng nghi ngờ | Cách xác minh | Hướng sửa |
|---|---|---|---|
| Container `Up`, browser refused | Listener hoặc host publish | Logs, `compose port`, container loopback | Bind/port đúng hoặc app startup |
| Web healthy, probe `web:8080` fail | App chỉ bind loopback | Web 127 OK, probe TCP fail | App listen trên container IP/wildcard |
| `EXPOSE 8080`, không có host port | Thiếu `ports` | `compose port web 8080` | Publish nếu thực sự cần |
| `docker ps` có `8080/tcp` nhưng không `HOST->8080` | Expose metadata | Inspect PortBindings | Không nhầm với port publishing |
| Container A gọi `localhost:8080` và fail | Loopback của A | Thử `web:8080` từ A/probe | Dùng service name |
| `web` resolve, `web:18088` fail | Nhầm host port | `web:8080` pass | Dùng container port |
| `web` không resolve | DNS/network | getaddrinfo và network inspect | Đúng service/shared network |
| Sau recreate app vẫn gọi IP cũ | DNS/connection cache | So current IP và cached resolution | Re-resolve, retry, bỏ static IP |
| Host 127 OK, LAN fail | Host bind hoặc firewall | Compose `ports`/host NIC/ACL | Quyết định ingress có kiểm soát |
| LAN OK, Internet fail | DNS public/cloud ACL/proxy | Test từ hop được cấp phép | Sửa ingress/routing theo policy |
| `Address already in use` | Port conflict | Host listener và Docker mappings | Chọn port khác, không kill service lạ |
| Windows browser lỗi, Linux container healthy | Docker Desktop/host firewall/context | Context, published port, host test | Đúng Engine/forwarding |
| Remote `compose ps` có service, laptop localhost fail | Remote loopback | Test trên daemon host hoặc tunnel | Dùng remote URL/authorized tunnel |
| IPv4 OK, IPv6 fail | AAAA/listener/publish IPv6 | `curl -4`/`curl -6` | Cấu hình IPv6 đúng nếu cần |
| HTTP 502 từ proxy | Proxy upstream | Proxy logs, DNS/port/health từ proxy | Sửa upstream/protocol/readiness |
| HTTP 404 hoặc 401 | App route/auth | HTTP response/headers | Sửa app hoặc auth, không firewall |
| TLS certificate error | TLS chain/SAN/scheme | Curl verbose, cert/ingress | Đúng TLS endpoint và trust |
| Đổi env/ports, restart vẫn cũ | Compose lifecycle | `config` vs inspect | Dùng `up` để recreate khi cần |
| Timeout sau thay cloud firewall | ACL/route | Test từ host trước rồi external | Xem upstream rules được phép |
| API OOM/restart liên tục | App/resources | Logs, `docker stats`, health | Sửa app/limits, không mở port |
| App không đọc DNS từ Internet | DNS upstream/egress | Container resolver, DNS request | Sửa DNS/egress policy phù hợp |
| Docker-published port phơi ra dù UFW deny | Firewall chain/backend | Review Docker-managed NAT/filter | Enforce đúng packet path |

Một bảng symptom chỉ là **hướng điều tra**, không thể thay thế chứng cứ từ vị trí gọi thực tế.

## 21. Runbook 10 bước có thể áp dụng trong ca trực

### Bước 1 — Ghi đường đi thực tế

Ghi rõ client, URL, DNS, protocol, port, Engine context, Compose project, thời điểm và thông báo lỗi **nguyên văn**. Không đưa token/password/PII vào ticket/log.

### Bước 2 — Xác nhận đúng Docker Engine

~~~bash
docker context show
docker compose ps -a
docker compose config --quiet
~~~

Nếu thấy project rỗng, kiểm project name/`-f`/context trước khi tạo container mới.

### Bước 3 — Xác nhận app có chạy đúng chức năng không

~~~bash
docker compose logs --tail 60 web
docker compose ps
~~~

Nếu app exit vì thiếu config/secret, đó là lỗi startup, không phải firewall.

### Bước 4 — Kiểm app listener trong container

Thử loopback và xem socket/bind bằng công cụ sẵn có. Nếu loopback fail, ưu tiên cấu hình app/port; nếu loopback pass, tiếp tục.

### Bước 5 — Kiểm từ một container cùng network

Resolve service name và mở TCP tới **container port**. Nếu DNS fail, xem shared network và aliases; nếu DNS OK nhưng TCP fail, xem bind address, port và network policy.

### Bước 6 — Kiểm host published port

~~~bash
docker compose port web 8080
docker compose ps
~~~

Nếu không có mapping, hỏi có **thực sự cần** truy cập từ host không. Nếu cần, chỉ publish phạm vi được phép.

### Bước 7 — Kiểm từ Docker host đúng chỗ

Thử `curl` tới `127.0.0.1:HOST_PORT` hoặc host IP được publish, đúng HTTP/HTTPS. Với remote Engine, đừng dùng localhost laptop.

### Bước 8 — Kiểm từ client ngoài và từng hop

Nếu host pass mà client fail, xác định DNS public, LAN/cloud ACL, host interface, ingress, reverse proxy và firewall. Chỉ thực hiện test/inspection trong phạm vi được phép.

### Bước 9 — Sửa một biến đổi nhỏ, đúng tầng

Ví dụ: sửa app `BIND_ADDR` thành `0.0.0.0` **trong container** và áp dụng qua Compose `up`; hoặc sửa frontend URL từ `localhost:HOST_PORT` thành `api:CONTAINER_PORT`. Không đổi đồng thời DNS, firewall, Docker network mode, privileged flag và daemon.

### Bước 10 — Đo lại end-to-end và bảo mật

Kiểm request từ **client thật**, app health/readiness, logs/metrics/error rate, firewall exposure và rollback. Chỉ coi sự cố được khắc phục khi đường nghiệp vụ cần thiết hoạt động mà **không mở rộng quyền/mạng không được phê duyệt**.

## 22. Những “cách sửa nhanh” cần tránh

### 22.1. Tắt firewall

Tắt UFW/firewalld/cloud ACL có thể khiến các port Docker khác bị phơi ra, tăng nguy cơ tấn công. Thay vào đó, dùng test theo từng chặng, xem packet path/rules có review, thay đổi allowlist cụ thể với rollback.

### 22.2. Chạy container `--privileged`

Lỗi DNS/bind/port thông thường không cần quyền kernel rộng. `--privileged` có thể nới nhiều lớp bảo vệ và làm hậu quả của RCE nghiêm trọng hơn; không giải quyết sự nhầm lẫn `localhost` hoặc sai host port.

### 22.3. Dùng `network_mode: host` bất kể nguyên nhân

Host networking đổi network namespace, port publishing semantics và bề mặt cách ly. Nó không tự sửa DNS public, TLS hoặc application readiness; có thể gây port conflict. Cần đánh giá topology và policy riêng.

### 22.4. Hard-code IP container

IP có thể đổi khi recreate/scale, làm cấu hình gãy về sau. Service DNS và retry/connection pool tốt hơn đối với Compose service-to-service trên user-defined networks.

### 22.5. Publish host `0.0.0.0` để “chắc ăn”

App listener `0.0.0.0` bên trong container có mục đích nhận trên container interfaces; **host published `0.0.0.0`** là một quyết định exposure khác. Đừng lấy cái này thay cho cái kia. Với API nội bộ, loopback host/ingress private thường phù hợp hơn.

### 22.6. Xóa volume/network hoặc chạy `prune`

Những lệnh như `docker compose down --volumes` và `docker system prune -a --volumes` có thể phá dữ liệu và artifact rollback; không phải phép thử DNS/port. Nếu network sai, kiểm model và giới hạn thao tác đúng project thay vì xóa hàng loạt.

## 23. Bài tập tổng hợp: API khỏe nhưng không thể dùng

**Bối cảnh:** hệ thống Compose có `frontend`, `api` và `db`. Java API chạy với `server.port=8080` nhưng `server.address=127.0.0.1`. Compose publish `127.0.0.1:18088:8080` cho API. Frontend container có `API_URL=http://localhost:18088`. API container cấu hình database `localhost:5432`. Browser host báo HTTP 502 từ reverse proxy; lệnh healthcheck API vẫn healthy. Trên Windows Docker Desktop, người vận hành chuyển sang remote Docker context của staging rồi dùng `curl localhost:18088` và báo thất bại. Một thành viên đề xuất tắt firewall, thêm `privileged: true` và chuyển toàn bộ service sang host network.

### 23.1. Yêu cầu phân tích theo thứ tự

| Bước | Bằng chứng cần tạo | Câu hỏi |
|---|---|---|
| 1 | Vẽ browser → proxy → API và frontend → API | Hai đường có giống nhau không? |
| 2 | Ghi loopback của frontend, API, host và laptop | Vì sao `localhost` không chỉ cùng một máy? |
| 3 | Đối chiếu `18088` và `8080` | Port nào dành cho host, port nào container? |
| 4 | Kiểm application bind address | Vì sao API healthy nhưng frontend vẫn fail? |
| 5 | Đề xuất `server.address` phù hợp | Khi nào app cần listen trên container IP? |
| 6 | Sửa frontend `API_URL` | Vì sao nên dùng `http://api:8080` trên network chung? |
| 7 | Sửa DB host | Vì sao dùng `db:5432` thay `localhost:5432`? |
| 8 | Kiểm `docker compose config` và network | Các service có thật cùng network không? |
| 9 | Kiểm `docker compose port api 8080` | Host bind IP và host port là gì? |
| 10 | Thử từ API, probe, host, remote client | Chặng đầu tiên hỏng nằm ở đâu? |
| 11 | Phân tích Docker Desktop/remote Engine | Vì sao localhost laptop không phải remote host? |
| 12 | Xem proxy logs HTTP 502 | Upstream có dùng đúng DNS/port/protocol không? |
| 13 | Phản biện privileged/host networking/disable firewall | Những rủi ro nào mới được tạo? |
| 14 | Lập runbook sửa nhỏ nhất/rollback | Đo end-to-end và exposure sau sửa thế nào? |

### 23.2. Tự kiểm tra nhanh

- **Container `Up` có chứng minh HTTP từ host vào được không?** Không.
- **`EXPOSE` có publish port ra host không?** Không, chủ yếu là metadata.
- **`ports: ["127.0.0.1:18088:8080"]` nghĩa là gì?** Host loopback port 18088 tới container port 8080.
- **Frontend gọi `localhost:18088` có tới API container khác không?** Thường không; nó gọi loopback frontend.
- **Container service-to-service nên dùng host published port không?** Thường dùng service name và container port.
- **App listen `127.0.0.1:8080` trong container có nhận từ container khác không?** Thường không.
- **App bind `0.0.0.0` có tự publish ra Internet không?** Không; host publishing và firewall quyết định tiếp.
- **Host publish `127.0.0.1` có mặc nhiên cho LAN truy cập không?** Không theo ý định loopback-only; còn phải kiểm platform/version.
- **Docker Compose `expose` có bắt buộc cho bridge service discovery không?** Không.
- **DNS resolve thành công có chứng minh TCP connect thành công không?** Không.
- **DNS fail có nghĩa app đã chết không?** Không; có thể sai hostname/network.
- **`Connection refused` có luôn do firewall không?** Không; có thể không có listener hoặc có rule reject.
- **Timeout có luôn do firewall không?** Không; có thể route, packet loss hoặc backend chậm.
- **Healthcheck loopback healthy có chứng minh kết nối frontend → API không?** Không.
- **Docker embedded DNS `127.0.0.11` có phải IP API không?** Không; đó là resolver bên trong container network.
- **Dùng Docker context remote thì host port thuộc laptop không?** Không; thuộc daemon host.
- **Docker Desktop container IP có luôn browser host truy cập trực tiếp được không?** Không; dùng published ports/topology được hỗ trợ.
- **`host.docker.internal` có thay service name `api` trong Compose không?** Không; mục tiêu khác là container → host.
- **`curl -4` và `curl -6` giúp gì?** Phân biệt đường IPv4/IPv6.
- **HTTP 502 có nghĩa proxy không nhận request từ browser không?** Không; thường proxy đã nhận nhưng upstream có vấn đề.
- **`docker compose restart` có nạp lại published ports/environment mới không?** Không theo cách recreate; áp dụng model bằng `up` khi cần.
- **Tắt firewall hay cấp `--privileged` có phải giải pháp chuẩn?** Không; giảm an toàn, có thể không sửa root cause.
- **Phép đo kết thúc sự cố nên từ đâu?** Từ đúng client/ingress nghiệp vụ, bên cạnh các phép đo nội bộ.
- **Nguyên tắc xử lý tốt nhất?** Xác định chặng đầu tiên fail và thay đổi nhỏ nhất đúng tầng.

**Kết luận:** **Không truy cập được dịch vụ Docker là sự cố của một đường mạng xác định, không phải một trạng thái chung của container.** Hãy bắt đầu bằng vị trí client, hostname, port và context; kiểm từ **app loopback → probe cùng network → published host port → client ngoài**. Khi DNS thất bại, xem tên service/network; khi DNS đạt nhưng TCP lỗi, xem listener/bind/port; khi host đạt nhưng client ngoài lỗi, xem host binding, firewall và ingress; khi TCP/HTTP tới proxy đạt nhưng trả 502, xem upstream và readiness. Không tắt firewall, cấp privileged hoặc mở host port rộng chỉ để che một nhầm lẫn về network namespace.

## Tài liệu tham khảo chính thức

- [Docker Docs — Publishing and exposing ports](https://docs.docker.com/get-started/docker-concepts/running-containers/publishing-ports/): phân biệt port metadata, host port và container port.
- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): các kiểu Docker network.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): Docker user-defined bridge và name resolution.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): Docker-managed firewall rules, iptables/nftables và published ports.
- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host IP binding và phạm vi truy cập.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): DNS service name, Compose network và container port.
- [Docker Docs — Compose services reference](https://docs.docker.com/reference/compose-file/services/): `ports`, `expose`, `networks`, `depends_on`, `network_mode` và `healthcheck`.
- [Docker Docs — docker compose port](https://docs.docker.com/reference/cli/docker/compose/port/): tra host published port.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): phân biệt Engine local/remote.
- [Docker Docs — Docker Desktop networking](https://docs.docker.com/desktop/features/networking/): host port forwarding, host connectivity và các khác biệt của Desktop.

Hành vi cụ thể của host publishing, IPv4/IPv6, firewall, Docker Desktop, network mode và DNS có thể phụ thuộc phiên bản Docker Engine/Compose, kernel và policy của tổ chức. Khi xử lý sự cố thật, **xác minh trên đúng Docker Engine, đúng Compose project, đúng vị trí client và đúng phiên bản đang vận hành**, không đoán nguyên nhân từ một dòng `healthy` hoặc một message `Connection refused` duy nhất.
