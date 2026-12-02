# Ứng dụng web cần lắng nghe trên giao diện phù hợp

Một ứng dụng web có thể **chạy bình thường bên trong container** nhưng lại không thể truy cập từ trình duyệt trên Docker host hoặc từ container khác. Tình huống điển hình: ứng dụng thông báo `Listening on 127.0.0.1:8000`, Docker đã tạo mapping `-p 18094:8000`, kiểm tra HTTP từ bên trong container thành công nhưng request từ host hoặc service khác lại nhận `Connection refused`.

Nguyên nhân thường bị bỏ qua là **địa chỉ IP mà chính ứng dụng dùng khi mở socket lắng nghe**. Trong Linux bridge networking, mỗi container thường có network namespace riêng. Do đó `127.0.0.1` **trong container không phải** `127.0.0.1` của máy host hoặc container khác.

Nếu một HTTP server phải nhận request qua địa chỉ mạng của container, nó thường cần bind `0.0.0.0` cho IPv4 (hoặc một địa chỉ interface phù hợp). Tuy nhiên, điều này **không đồng nghĩa phải mở host port ra Internet**. Cần phân biệt hai lựa chọn độc lập:

- **Bên trong container:** ứng dụng/web framework bind vào interface và port nào?
- **Trên Docker host:** Docker publish port ở host interface nào, và client có được phép truy cập không?

Bài thuộc chương **Container hóa ứng dụng**, module `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`. Nội dung bao gồm một web app Python có thể build và chạy thật, Dockerfile non-root, so sánh loopback/wildcard, thực hành Docker CLI và Compose, healthcheck, reverse proxy, IPv6, troubleshooting, cũng như các biện pháp bảo mật để không mở cổng ngoài ý muốn.

## 1. Mục tiêu và phạm vi thực hành

Sau bài, người học có thể:

1. Giải thích địa chỉ `127.0.0.1`, `0.0.0.0`, IP cụ thể, `::1` và `::` khi một web server bind socket.
2. Phân biệt **app listen address**, **container port**, Dockerfile `EXPOSE`, **host published port** và URL của client.
3. Viết một ứng dụng web có `WEB_HOST`/`WEB_PORT` được cấu hình từ environment.
4. Đóng gói thành Docker image với `CMD`, `USER`, `.dockerignore`, log stdout và health endpoint.
5. Kiểm thử từ **chính container web**, **Docker host** và **container ngang hàng** để xác định lỗi bind.
6. Đưa ứng dụng vào Compose, kết nối qua service DNS mà không phụ thuộc IP container cố định.
7. Biết những giới hạn của healthcheck nội bộ, reverse proxy, IPv4/IPv6, host network và rootless/Desktop.
8. Đánh giá phạm vi exposed port, authentication, TLS và các yêu cầu hardening khi triển khai thực tế.

**Giả định chính:** Docker Engine chạy **Linux containers trên bridge network**. Những network modes khác và các môi trường có proxy/VM có thể thay đổi kết quả; phải đối chiếu với thực tế.

## 2. Loopback và wildcard ở trong network namespace của container

| Server bind | Ý nghĩa trong container | Hệ quả thường gặp |
| --- | --- | --- |
| `127.0.0.1:8000` | Chỉ lắng nghe loopback IPv4 của namespace container | Tiến trình cùng namespace truy cập được; peer/host forward tới IP bridge thường không được |
| `0.0.0.0:8000` | Lắng nghe mọi IPv4 cục bộ của namespace | Có thể nhận traffic tới loopback và địa chỉ interface container |
| `172.18.0.2:8000` | Chỉ lắng nghe một IP cụ thể của container | Dễ hỏng khi container được recreate và IP thay đổi |
| `[::1]:8000` | Chỉ IPv6 loopback | Không mặc nhiên nhận IPv4 |
| `[::]:8000` | IPv6 wildcard | Dual-stack phụ thuộc socket và `IPV6_V6ONLY` |

`172.18.0.2` là IP **minh họa**, không phải IP cố định. Server phải bind một IP thực sự có mặt trong namespace. `0.0.0.0` là **ký hiệu wildcard cho server bind**, không phải địa chỉ đích client nên dùng để kết nối qua network.

### 2.1. Localhost của ai?

~~~mermaid
flowchart LR
    subgraph HOST["Docker host"]
        H["Host loopback<br/>127.0.0.1:18094"]
        subgraph WEB["Container web · namespace A"]
            WL["lo: 127.0.0.1"]
            WE["eth0: 172.18.0.2"]
            S["Server :8000"]
        end
        subgraph PROBE["Container probe · namespace B"]
            PL["lo: 127.0.0.1"]
            PE["eth0: 172.18.0.3"]
        end
    end
    H -->|"Docker port forwarding"| WE
    PE -->|"web:8000"| WE
    WL -->|"localhost trong web"| S
    WE -.->|"Chỉ nhận khi server bind<br/>interface IP hoặc wildcard"| S
    PL -.->|"localhost probe ≠ localhost web"| PL
~~~

Ví dụ:

- Process **bên trong web** gọi `http://127.0.0.1:8000` là gọi **chính web**.
- Process **bên trong probe** gọi cùng URL là gọi **chính probe**.
- Process **trên host** gọi `http://127.0.0.1:18094` là gọi host published port, nếu Docker đã publish.
- Process **trong probe** gọi `http://web:8000` qua Docker DNS thì thường kết nối tới **IP bridge của web**, nếu chúng cùng user-defined network.

**Mô hình tư duy:** `localhost` không phải tên một máy trong Docker cluster; nó luôn trỏ về **network namespace của tiến trình phát sinh kết nối**.

### 2.2. Chỉ bind wildcard không có nghĩa public Internet

App bind `0.0.0.0:8000` chỉ làm nó sẵn sàng **nhận các kết nối tới interface IPv4 của chính namespace**. Một client khác còn cần DNS hoặc IP đích, route, network policy, port publishing hoặc ingress, firewall và authentication tương ứng.

Một backend không có `ports:` vẫn có thể nhận request từ các peer cùng Docker network, nhưng không tự có cổng host để truy cập từ trình duyệt. **Reachability** và **authorization** là hai yêu cầu khác nhau.

## 3. Ba thành phần dễ bị nhầm: app bind, EXPOSE và -p

Xét lệnh:

~~~bash
docker run --rm \
  -p 127.0.0.1:18094:8000 \
  appbind-web:lab004
~~~

Image này sẽ được tạo trong phần thực hành. Cú pháp:

~~~text
-p 127.0.0.1 : 18094 : 8000
         |         |       |
      Host IP   Host port  Container port
~~~

Nếu ứng dụng bên trong image dùng:

~~~text
WEB_HOST=0.0.0.0
WEB_PORT=8000
~~~

thì:

~~~text
Server trong container:  0.0.0.0:8000
Docker host publishing:  127.0.0.1:18094 → container:8000
Browser trên Docker host: http://127.0.0.1:18094/
Peer trong Docker network: http://web:8000/
~~~

**Host-side `127.0.0.1` không phải container-side `127.0.0.1`**. Docker forwarding thường đưa kết nối vào IP mạng của container; nó không khiến HTTP server đang bind loopback container tự nghe trên interface bridge.

### 3.1. Bảng kiểm chứng quan trọng

| App bind | Docker publish | Host → published port | Peer → IP container |
| --- | --- | --- | --- |
| `127.0.0.1:8000` | `-p 127.0.0.1:18094:8000` | Thường thất bại | Thường thất bại |
| `0.0.0.0:8000` | `-p 127.0.0.1:18094:8000` | Thường thành công | Thường thành công |
| `0.0.0.0:8000` | `-p 18094:8000` | Có thể thành công qua các host interfaces được publish | Thường thành công |
| `0.0.0.0:8000` | Không publish | Không tự có host published port | Thường thành công nếu chung network |
| `127.0.0.1:8000` | Không publish | Không có host port | Thường thất bại |

Bảng nói về **bridge networking thông thường**, khi service đang chạy và không bị firewall/policy chặn. Docker Desktop, rootless Docker, host networking và remote daemon có thể bổ sung những khác biệt.

### 3.2. Dockerfile EXPOSE là metadata

~~~dockerfile
EXPOSE 8000/tcp
~~~

`EXPOSE` **không tự chạy server**, **không đổi địa chỉ bind**, và **không tự publish host port**. Nó chỉ mô tả cổng/protocol mà image dự kiến sử dụng.

`docker run -P` có thể publish tự động các cổng được `EXPOSE` ra host ports được chọn theo backend, nhưng vẫn đòi hỏi ứng dụng thực sự nghe đúng địa chỉ và cổng.

Tương tự, Compose `expose:` không publish host port. Container cùng user-defined bridge thường có thể gọi cổng đang lắng nghe mà không cần `expose:`, nếu network/routing cho phép.

### 3.3. Nguy cơ của -p không có host IP

~~~bash
# Local development: giới hạn published port vào host loopback
docker run -p 127.0.0.1:18094:8000 appbind-web:lab004

# Không chỉ định host IP: thường publish trên nhiều host interfaces
docker run -p 18094:8000 appbind-web:lab004
~~~

Lệnh thứ hai có thể khiến thiết bị trong LAN hoặc Internet truy cập được, tùy route/firewall/security group. Vì thế, **không mở rộng host publish chỉ để chữa lỗi app bind loopback**.

## 4. Thiết kế web app để container hóa

Một ứng dụng phù hợp với Docker thường có:

1. **Listen address và port cấu hình được** từ environment/CLI hoặc file config.
2. **Không hard-code IP container**, vì IP có thể thay đổi sau recreate.
3. **Log stdout/stderr**, để `docker logs` và hệ thống tập trung thu thập được.
4. **Tiến trình chính rõ ràng**, nhận tín hiệu stop và shutdown có kiểm soát.
5. **Health/readiness endpoint** với ý nghĩa và timeout rõ ràng.
6. **Dữ liệu bền vững tách khỏi image layer**, qua database/volume/object storage.
7. **Credential không nhúng vào image**, cấp bởi secrets/secret manager khi cần.
8. **Quyền runtime tối thiểu**, tránh root không cần thiết.
9. **Retry/reconnect** khi phụ thuộc có thể bị recreate hoặc tạm mất kết nối.

Một app có thể có nhiều listener:

~~~text
Public API:       0.0.0.0:8000
Admin endpoint:   127.0.0.1:9000
Metrics endpoint: tùy phương thức thu thập và chính sách
Database client:  db:5432
~~~

Không nên đổi mọi endpoint sang `0.0.0.0`. Ví dụ listener admin/debug chỉ phục vụ process cùng namespace có thể cố ý bind loopback; một metrics collector ở container khác thì cần đường truy cập có kiểm soát tương ứng.

## 5. Tạo ứng dụng Python HTTP có thể kiểm chứng

Lab dùng **Python standard library**, không cần tải package ứng dụng từ Internet. Python `http.server` ở đây dùng để học Docker networking; **không dùng làm web server production**.

Cấu trúc file học viên tạo:

~~~text
web-interface-lab/
├── app.py
├── Dockerfile
├── .dockerignore
└── compose.yaml
~~~

### 5.1. app.py: server đọc listen address từ environment

~~~python
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HOST = os.environ.get("WEB_HOST", "0.0.0.0")
PORT = int(os.environ.get("WEB_PORT", "8000"))
VERSION = os.environ.get("APP_VERSION", "v1")


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            status = 200
            body = b"ok\n"
        elif self.path == "/":
            status = 200
            body = f"hello from {VERSION}\n".encode("utf-8")
        else:
            status = 404
            body = b"not found\n"

        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    print(f"Listening on {HOST}:{PORT}", flush=True)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
~~~

Ứng dụng có ba environment variables:

| Biến | Mặc định | Vai trò |
| --- | --- | --- |
| `WEB_HOST` | `0.0.0.0` | IPv4 bind address của web server |
| `WEB_PORT` | `8000` | Cổng nội bộ ứng dụng mở |
| `APP_VERSION` | `v1` | Nội dung response để kiểm chứng phiên bản |

Các endpoint:

- `GET /` → HTTP 200, chuỗi `hello from v1` hoặc tên phiên bản.
- `GET /healthz` → HTTP 200, chuỗi `ok`.
- Path khác → HTTP 404.

**Chú ý:** Python script in `Listening on ...` để tiện quan sát, nhưng log đó không tự chứng minh host hoặc peer có thể kết nối. Luôn phải thử từ đúng vị trí client.

### 5.2. Dockerfile: non-root và exec-form CMD

~~~dockerfile
FROM python:3.13-alpine

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    WEB_HOST=0.0.0.0 \
    WEB_PORT=8000

WORKDIR /app
COPY --chown=10001:10001 app.py /app/app.py
USER 10001:10001

EXPOSE 8000/tcp
CMD ["python", "/app/app.py"]
~~~

Giải thích:

- Base image có Python standard library.
- `PYTHONUNBUFFERED=1` giúp stdout được đưa ra Docker logs kịp thời.
- `WEB_HOST=0.0.0.0` cấu hình mặc định cho Linux container bridge.
- `COPY --chown=10001:10001` gắn quyền đọc/owner của script cho UID/GID ứng dụng.
- `USER 10001:10001` không cần tài khoản có tên trong image để chạy Python; port 8000 thường không cần quyền root.
- `EXPOSE 8000/tcp` chỉ là metadata.
- `CMD` dùng exec form, chạy Python trực tiếp mà không giữ shell wrapper không cần thiết.

Trong production, image tag mutable `python:3.13-alpine` nên được kiểm soát bằng pin digest nếu yêu cầu tái lập, scan dependencies và SBOM/provenance; dùng server WSGI/ASGI thích hợp thay cho demo HTTP server.

### 5.3. .dockerignore

~~~dockerignore
.git
.venv/
__pycache__/
*.pyc
.env
.env.*
secrets/
*.pem
*.key
logs/
tmp/
~~~

File này loại trừ những tệp không cần gửi vào build context. Nó giảm nguy cơ vô tình đưa secret/source phụ vào build, nhưng **không xóa secret đã commit vào Git** và không thay thế BuildKit secret mounts khi build phải truy cập registry/credential.

### 5.4. Build và inspect image

Trong thư mục `web-interface-lab`:

~~~bash
docker build -t appbind-web:lab004 .

docker image inspect appbind-web:lab004 \
  --format 'User={{.Config.User}} Ports={{json .Config.ExposedPorts}}'

docker image inspect appbind-web:lab004 \
  --format 'Cmd={{json .Config.Cmd}}'
~~~

Kết quả minh họa:

~~~text
User=10001:10001
Ports={"8000/tcp":{}}
Cmd=["python","/app/app.py"]
~~~

Các giá trị xác nhận image metadata, **không chứng minh process đã chạy hay web port reachable**. Tiếp theo là hai giai đoạn chạy thật.

## 6. Lab A: web chỉ bind 127.0.0.1 trong container

Mục tiêu: chứng minh web trả lời **container-localhost** nhưng **không phục vụ được traffic hướng tới IP bridge container**.

**Preflight:**

- Đang dùng Linux Docker Engine hoặc Docker Desktop hỗ trợ Linux containers.
- Đã build image `appbind-web:lab004`.
- Host port TCP `18094` còn trống.
- Các tên container `web-iface-loop-004`, `web-iface-all-004`, network `web-iface-lab-004` chưa thuộc workload khác.
- Chỉ thực hành trên host lab được phép, không trên production.

### 6.1. Tạo user-defined bridge

~~~bash
docker context show
docker ps -a --filter name=web-iface-
docker network inspect web-iface-lab-004
~~~

Nếu có tài nguyên cùng tên thuộc công việc khác, **đổi tên lab nhất quán**, không xóa hay chiếm quyền.

~~~bash
docker network create web-iface-lab-004
~~~

Bridge này cung cấp network chung để container client phân giải tên container server qua Docker DNS.

### 6.2. Chạy server bind loopback container

~~~bash
docker run -d \
  --name web-iface-loop-004 \
  --network web-iface-lab-004 \
  -p 127.0.0.1:18094:8000 \
  -e WEB_HOST=127.0.0.1 \
  -e WEB_PORT=8000 \
  -e APP_VERSION=loopback \
  appbind-web:lab004
~~~

Hai lần xuất hiện `127.0.0.1` có hai nghĩa **khác nhau**:

- `-p 127.0.0.1:18094:8000`: published port trên **host loopback**.
- `WEB_HOST=127.0.0.1`: Python bind trên **container loopback**.

### 6.3. Kiểm tra trong chính container

Image có Python, nên không cần `curl` hoặc `ss`:

~~~bash
docker exec web-iface-loop-004 \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/healthz", timeout=3).status)'
~~~

Khi server đã khởi động, đầu ra:

~~~text
200
~~~

**Kết luận duy nhất:** bên trong namespace container, loopback HTTP server hoạt động. Chưa có bằng chứng host/peer truy cập được.

### 6.4. Kiểm tra từ host qua published port

~~~bash
docker port web-iface-loop-004
docker ps --filter name=web-iface-loop-004

curl -v --max-time 3 http://127.0.0.1:18094/healthz
~~~

`docker port` có thể in:

~~~text
8000/tcp -> 127.0.0.1:18094
~~~

Nhưng `curl` từ host **thường thất bại** trong Linux bridge mode: Docker forward tới IP mạng container, còn server chỉ lắng nghe loopback riêng của container.

Nếu Docker CLI kết nối daemon **remote**, `127.0.0.1` của laptop không phải host loopback của remote daemon; phải chạy test tại đúng máy hoặc qua tunnel được cấp phép.

### 6.5. Kiểm tra từ container ngang hàng

~~~bash
docker run --rm \
  --network web-iface-lab-004 \
  busybox:1.36 \
  wget -qO- -T 3 http://web-iface-loop-004:8000/healthz
~~~

DNS tên `web-iface-loop-004` thường phân giải tới IP bridge của server. App chỉ nghe `127.0.0.1`, nên request **thường bị từ chối hoặc timeout**.

Đừng thay URL thành `http://127.0.0.1:8000` trong BusyBox: địa chỉ ấy trỏ về **chính BusyBox**, không đến server.

### 6.6. Đọc log và cấu hình

~~~bash
docker logs --tail 30 web-iface-loop-004

docker inspect web-iface-loop-004 \
  --format 'Ports={{json .NetworkSettings.Ports}}'

docker inspect web-iface-loop-004 \
  --format 'NetworkMode={{.HostConfig.NetworkMode}} Networks={{json .NetworkSettings.Networks}}'
~~~

Log app dự kiến có:

~~~text
Listening on 127.0.0.1:8000
~~~

`docker port` và `inspect` báo **Docker đã yêu cầu publish**, còn app log cho biết **server nghe ở đâu**. Cần cả hai để không kết luận sai.

Dọn giai đoạn A, giữ network cho giai đoạn B:

~~~bash
docker rm -f web-iface-loop-004
~~~

## 7. Lab B: bind 0.0.0.0, giữ nguyên image và host port

Chạy lại cùng image, đổi **chỉ giá trị app bind address**:

~~~bash
docker run -d \
  --name web-iface-all-004 \
  --network web-iface-lab-004 \
  -p 127.0.0.1:18094:8000 \
  -e WEB_HOST=0.0.0.0 \
  -e WEB_PORT=8000 \
  -e APP_VERSION=wildcard \
  appbind-web:lab004
~~~

Host published port **vẫn** là `127.0.0.1:18094`, không mở rộng ra toàn mạng ngoài.

### 7.1. Test trong container

~~~bash
docker exec web-iface-all-004 \
  python -c 'import urllib.request; print(urllib.request.urlopen("http://127.0.0.1:8000/healthz", timeout=3).status)'
~~~

Kỳ vọng:

~~~text
200
~~~

### 7.2. Test từ Docker host

~~~bash
curl -fsS --max-time 5 http://127.0.0.1:18094/
curl -fsS --max-time 5 http://127.0.0.1:18094/healthz
~~~

Kỳ vọng:

~~~text
hello from wildcard
ok
~~~

### 7.3. Test từ peer trong bridge

~~~bash
docker run --rm \
  --network web-iface-lab-004 \
  busybox:1.36 \
  wget -qO- -T 5 http://web-iface-all-004:8000/
~~~

Kỳ vọng:

~~~text
hello from wildcard
~~~

Client peer gọi **container port 8000** qua Docker DNS; không cần gọi host port 18094.

### 7.4. Bảng kết quả ba vị trí

| Điểm kiểm thử | Bind 127.0.0.1 | Bind 0.0.0.0 |
| --- | --- | --- |
| Trong server container, gọi localhost:8000 | Thành công | Thành công |
| Trên host, gọi published localhost:18094 | Thường thất bại | Thường thành công |
| Peer bridge, gọi server-name:8000 | Thường thất bại | Thường thành công |
| `docker port` có mapping | Có | Có |
| Image ID thay đổi | Không | Không |
| Host public interface phải mở không? | Không | Không; ví dụ chỉ bind host loopback |

**Tín hiệu chính:** sau khi thay bind address **của ứng dụng**, hai đường truy cập từ host và peer đã hoạt động. Không cần publish port rộng hơn, cấp `--privileged` hoặc thay network driver để sửa lỗi này.

### 7.5. Dọn container/network

~~~bash
docker rm -f web-iface-all-004
docker network rm web-iface-lab-004
~~~

Chỉ xóa tài nguyên do lab tạo; không `docker network prune` trên host chung.

## 8. Compose: cấu hình service bind và truy cập qua DNS

Trong thư mục `web-interface-lab`, tạo `compose.yaml`:

~~~yaml
services:
  web:
    build: .
    image: appbind-web:lab004
    environment:
      WEB_HOST: "0.0.0.0"
      WEB_PORT: "8000"
      APP_VERSION: "compose"
    ports:
      - "127.0.0.1:18094:8000"
    networks:
      - app_net
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).close()"
      interval: 10s
      timeout: 3s
      retries: 3
      start_period: 10s

  probe:
    image: busybox:1.36
    command: ["sh", "-c", "sleep 3600"]
    networks:
      - app_net
    depends_on:
      web:
        condition: service_healthy

networks:
  app_net: {}
~~~

Ba giá trị không được nhầm:

- `WEB_HOST: "0.0.0.0"`: **listen address của Python** bên trong container.
- `ports: "127.0.0.1:18094:8000"`: **host-side port binding**.
- `http://web:8000/`: **URL của peer service `probe`** qua DNS trong `app_net`.

### 8.1. Kiểm tra effective model và khởi động

~~~bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose config

docker compose up -d --build
docker compose ps
docker compose logs --tail 30 web
~~~

Nếu `probe` được khai báo `depends_on.condition: service_healthy`, Compose implementation hỗ trợ sẽ đợi web healthy ở giai đoạn khởi tạo. Nhưng healthcheck là một tín hiệu có phạm vi; nó **không bảo đảm** mọi client ngoài mạng đã gọi được.

### 8.2. Test từ host và probe

~~~bash
# Trình duyệt hoặc curl trên Docker host
curl -fsS http://127.0.0.1:18094/healthz

# Service cùng mạng Docker gọi bằng DNS service name
docker compose exec probe \
  wget -qO- -T 5 http://web:8000/
~~~

Kết quả:

~~~text
ok
hello from compose
~~~

Nếu `curl` chạy khi web chưa sẵn sàng, xem health/log rồi thử lại. Đừng kết luận app hỏng chỉ vì một request ngay lúc khởi động.

### 8.3. Không phải service nào cũng cần published port

Nếu web chỉ phục vụ một gateway/container khác trong mạng Compose:

~~~yaml
services:
  web:
    build: .
    expose:
      - "8000"
    networks:
      - backend

networks:
  backend: {}
~~~

Đây là **mẫu Compose riêng** minh họa backend không publish cổng ra host. App vẫn cần nghe interface nhận request từ peer, thường `0.0.0.0:8000`.

`expose` chỉ là metadata/documentation của cổng nội bộ; các container cùng network thường có thể truy cập một cổng đang nghe ngay cả khi không khai báo expose.

### 8.4. Sửa environment cần recreate, không chỉ restart

Nếu đổi `WEB_HOST` trong `compose.yaml`, lệnh `docker compose restart web` **không tự áp cấu hình environment mới** vào container hiện có. Cần `docker compose up -d web` để Compose áp effective model/recreate khi phù hợp, rồi kiểm tra lại `docker inspect`, logs và request.

Cập nhật web có thể làm peer bị mất TCP connection ngắn hạn; peer cần retry/reconnect, không chỉ phụ thuộc vào Docker DNS.

Dọn Compose stack:

~~~bash
docker compose ps
docker compose down
~~~

Không dùng `down --volumes` trên project có dữ liệu thật; lab này không cần xóa named volumes.

## 9. Các framework web khác cấu hình listen address như thế nào?

| Công cụ/runtime | Ví dụ bind IPv4 thích hợp trong bridge | Lưu ý |
| --- | --- | --- |
| Python `http.server` trong bài | `ThreadingHTTPServer(("0.0.0.0", 8000), Handler)` | Chỉ demo, không dành cho production |
| Uvicorn / ASGI | `uvicorn main:app --host 0.0.0.0 --port 8000` | Cần ASGI app và Uvicorn có sẵn |
| Gunicorn / WSGI | `gunicorn --bind 0.0.0.0:8000 module:app` | Cần WSGI app thực, worker/timeout theo tải |
| Flask development | `flask run --host=0.0.0.0 --port=5000` | Dev-only, tránh debugger public |
| Django development | `python manage.py runserver 0.0.0.0:8000` | Dev-only, `ALLOWED_HOSTS` là lớp cấu hình riêng |
| Node.js HTTP | `server.listen(3000, "0.0.0.0")` | Phải có biến `server` và code thật |
| Express | `app.listen(3000, "0.0.0.0")` | Cấu hình auth, proxy trust riêng |
| Vite dev server | `vite --host 0.0.0.0` | Dev-only, HMR/debug có nguy cơ lộ |
| Go `net/http` | `http.ListenAndServe(":8080", handler)` | Host rỗng thường là wildcard theo Go/OS |
| Spring Boot | `server.address=0.0.0.0` và `server.port=8080` khi cần | Xem endpoint HTTP và Actuator riêng |
| ASP.NET Core Kestrel | `ASPNETCORE_URLS=http://0.0.0.0:8080` | Có thể bị Kestrel endpoint config khác override |
| Nginx | `listen 80;` | Kiểm tra file config thực tế được load |

**Không mặc định mọi framework bind loopback**, và không đưa option của công cụ này sang công cụ khác. Luôn xác minh command khởi động thật, config được nạp và socket đang lắng nghe.

### 9.1. Node.js đọc biến WEB_HOST giống Python

~~~javascript
const http = require("node:http");

const host = process.env.WEB_HOST || "0.0.0.0";
const port = Number(process.env.WEB_PORT || 3000);

http.createServer((req, res) => {
  res.writeHead(200, { "Content-Type": "text/plain" });
  res.end("hello\n");
}).listen(port, host, () => {
  console.log("Listening on " + host + ":" + port);
});
~~~

Để container hóa app Node này, cần source/Dockerfile riêng. Một ví dụ runtime sau khi đã build image Node:

~~~bash
docker run -p 127.0.0.1:18095:3000 \
  -e WEB_HOST=0.0.0.0 \
  IMAGE_NODE_APP
~~~

`IMAGE_NODE_APP` là placeholder. `WEB_HOST` không phải biến môi trường đặc biệt của Docker: **ứng dụng hoặc framework phải thực sự đọc nó**.

### 9.2. Tại sao Dockerfile đúng nhưng runtime sai?

`CMD` trong Dockerfile có thể bị Compose `command:` override, `ENTRYPOINT` có thể chạy một shell wrapper hoặc ứng dụng có config file ưu tiên hơn environment.

Khi chẩn đoán, phải kiểm tra:

- `docker inspect .Config.Cmd` và `.Config.Entrypoint`.
- Log startup của chính server/framework.
- Env/config mà tiến trình thực sự nạp.
- Cổng và giao thức mà server bind.
- Healthcheck và phép thử từ peer/host.

Đừng sửa Dockerfile `EXPOSE` rồi bỏ qua việc `command:` đang chạy server ở port khác.

## 10. IPv4 và IPv6: 0.0.0.0 khác ::

~~~text
127.0.0.1    IPv4 loopback
0.0.0.0      IPv4 wildcard
::1          IPv6 loopback
::           IPv6 wildcard
~~~

Với IPv6 literal trong URL phải có ngoặc vuông, ví dụ `http://[::1]:8000/`. Socket bind `::` có thể chỉ nhận IPv6 hoặc cả IPv4-mapped, tùy `IPV6_V6ONLY`, kernel và framework; không suy rằng IPv6 wildcard luôn đồng nghĩa dual-stack.

Kiểm tra tách biệt:

~~~bash
curl -4 -v http://localhost:18094/healthz
curl -6 -v http://localhost:18094/healthz
~~~

Hai lệnh chỉ có ý nghĩa khi host published port được cấu hình tương ứng. Trong lab `-p 127.0.0.1:...` chỉ rõ **IPv4 loopback**, nên `curl -6` không được kỳ vọng thành công.

Một số hệ điều hành phân giải `localhost` ra `::1` trước `127.0.0.1`, khiến request IPv6 thất bại trong khi IPv4 vẫn hoạt động. Khi đó thử `curl -4` và IP literal thay vì vội kết luận Docker không publish.

## 11. Network modes đặc biệt: khi localhost thay đổi ý nghĩa

### 11.1. --network host

Trên Linux Docker Engine có hỗ trợ host networking:

~~~bash
docker run --rm --network host \
  -e WEB_HOST=127.0.0.1 \
  -e WEB_PORT=18096 \
  appbind-web:lab004
~~~

Container chia sẻ network namespace với **host**, nên `127.0.0.1` có thể là host loopback. Không cần `-p` như bridge mode; Docker sẽ không publish ports theo cơ chế thông thường ở host mode.

Chỉ dùng trên host lab được phép vì container sẽ bind trực tiếp cổng host và giảm network isolation. Docker Desktop hỗ trợ host networking theo điều kiện phiên bản/cấu hình riêng; không tự suy từ Linux Engine thuần.

### 11.2. Chia sẻ namespace với một container khác

~~~bash
docker run --rm \
  --network container:TEN_CONTAINER_DICH \
  busybox:1.36 \
  wget -qO- http://127.0.0.1:8000/
~~~

`TEN_CONTAINER_DICH` là placeholder. Nếu helper và server **chia sẻ namespace**, helper có thể gọi server loopback. Nhưng phép thử ấy **không chứng minh** một container khác namespace gọi `web:8000` thành công.

### 11.3. Docker Desktop, rootless và daemon remote

Docker Desktop có thể chạy Engine Linux trong VM; rootless Docker có thể dùng forwarder mạng khác. Một Docker CLI trên laptop có thể kết nối daemon ở host từ xa.

Hãy kiểm tra:

~~~bash
docker context show
docker version
docker info --format 'Name={{.Name}} OSType={{.OSType}}'
~~~

Đừng giả định host published port luôn nằm ở `127.0.0.1` **của laptop đang chạy CLI**. Xác minh Docker daemon host/VM, port mapping và đường client thật.

### 11.4. --network none

Container chạy `--network none` không được gắn vào bridge thông thường. Server có thể trả lời loopback nội bộ, nhưng không có route/interface bridge để peer/host sử dụng như ví dụ.

Đổi sang `0.0.0.0` **không tự tạo interface mạng**. Cần kiểm tra network mode trước khi sửa bind address.

## 12. Healthcheck nội bộ có thể healthy nhưng mạng ngoài bị lỗi

Một healthcheck thường gọi:

~~~text
http://127.0.0.1:8000/healthz
~~~

trong chính container. App chỉ bind `127.0.0.1:8000` vẫn có thể trả HTTP 200 cho probe, dù peer gọi `web:8000` và host gọi published port đều lỗi.

| Tầng kiểm tra | Địa chỉ ví dụ | Điều chứng minh |
| --- | --- | --- |
| Liveness HTTP nội bộ | `127.0.0.1:8000/healthz` trong web | Server trả lời trong namespace của web |
| Peer connectivity | `http://web:8000/healthz` trong probe | Service DNS, network và app bind interface đúng |
| Host publishing | `http://127.0.0.1:18094/healthz` trên host | Port forwarding và app reachable từ host |
| Ingress/client thật | HTTPS URL của hệ thống | Proxy/TLS, route, auth và readiness theo mục tiêu |

**`healthy` không có nghĩa đủ các tầng đã hoạt động.** Trong standalone Docker Engine, trạng thái `unhealthy` cũng không tự làm container restart chỉ vì probe lỗi; restart policy thường gắn với vòng đời tiến trình chính, không phải health status.

Health endpoint phải nhẹ, có timeout, không tạo side effects, và không in password/token/cấu hình nhạy cảm vào logs. Một probe quá nặng có thể gây false unhealthy khi bị CPU throttling hoặc chờ dependency.

## 13. Reverse proxy: hai listener và hai đường mạng khác nhau

Một kiến trúc thường gặp có browser kết nối proxy HTTPS, proxy gọi web app qua Docker network nội bộ:

~~~mermaid
flowchart LR
    CLIENT["Client HTTPS"] -->|"443/TLS"| PROXY["Gateway / reverse proxy"]
    PROXY -->|"http://web:8000"| WEB["Web app container"]
    WEB -->|"db:5432"| DB[("Database")]
    PROXY --- FRONT["Frontend network"]
    PROXY --- BACK["Backend network"]
    WEB --- BACK
    DB --- BACK
~~~

Muốn mô hình hoạt động:

1. Proxy lắng nghe đúng IP/port mà client ngoài được phép kết nối.
2. Web app lắng nghe interface container nhận traffic từ proxy, thường `0.0.0.0:8000`.
3. Proxy dùng **DNS service name `web`**, không phải `localhost` của proxy.
4. Proxy và web phải có network chung.
5. Web service không nhất thiết cần `ports:` ra host.
6. Authentication, TLS, trust proxy headers, timeouts và route phải được kiểm tra riêng.

Một server block Nginx minh họa:

~~~nginx
server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://web:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Đây chưa phải cấu hình TLS/hardening production. Nếu ứng dụng xử lý forwarded headers, chỉ tin header từ reverse proxy được kiểm soát để tránh spoofing origin/IP.

### 13.1. Đừng public cả proxy lẫn backend không cần thiết

Nếu web app được đặt sau gateway với auth/rate limiting, publish trực tiếp `web` lên host có thể tạo đường đi **bỏ qua** các lớp bảo vệ của gateway.

Sử dụng network phân tách cho ingress/backend, chỉ publish gateway khi cần và bổ sung authentication/TLS ở tầng phù hợp. **Internal Docker network không thay thế phân quyền ứng dụng**: container bị xâm nhập trên backend vẫn có thể thử kết nối upstream.

### 13.2. CORS và lỗi TLS không phải lỗi app bind

Nếu browser báo CORS nhưng HTTP request đã nhận response, TCP/HTTP connectivity có thể đang hoạt động; lỗi nằm ở origin policy/HTTP headers. Nếu proxy trả 502/503, kiểm tra upstream readiness, DNS và proxy configuration.

Không sửa CORS hoặc TLS bằng cách đổi `0.0.0.0` hay mở thêm host port. Xác định đúng lớp gặp lỗi trước khi thay cấu hình.

## 14. Bảo mật khi chọn listen interface

**Bind `0.0.0.0` trong container** giúp nhận request từ IP container; nó **không bắt buộc** Docker host phải publish mọi interface. Có thể dùng:

~~~text
Web app:               0.0.0.0:8000 trong container
Host development port: 127.0.0.1:18094 → container:8000
Peer Docker service:   web:8000
Production ingress:    Gateway/TLS/auth, chỉ mở cổng cần thiết
~~~

### 14.1. Phân lớp kiểm soát

| Lớp | Ví dụ | Vai trò |
| --- | --- | --- |
| Server bind | `0.0.0.0:8000` | Cho socket nhận traffic tới IPv4 container |
| Host port binding | `-p 127.0.0.1:18094:8000` | Giới hạn published endpoint vào host loopback |
| Network | Frontend/backend networks | Thu hẹp container có đường kết nối trực tiếp |
| Host/cloud firewall | Rule IP/port cụ thể | Lọc lưu lượng được phép |
| Reverse proxy | TLS, routing, rate limit | Bảo vệ traffic bên ngoài |
| App security | Authentication, authorization, input validation | Quyết định ai có thể làm gì |
| Runtime security | Non-root, read-only filesystem, cap drop, secrets | Giảm tác động khi ứng dụng bị khai thác |

Một service chỉ bind loopback **không tự an toàn tuyệt đối** trước actor có đặc quyền host/Docker daemon hoặc process cùng namespace. Ngược lại, một app bind wildcard nhưng được giữ trong mạng nội bộ, chỉ có proxy bảo vệ làm ingress có thể là kiến trúc đúng.

### 14.2. Không đưa development server lên mạng không tin cậy

Flask/Django dev server, Vite HMR, debugger, Jupyter và trang admin có thể lộ mã nguồn, stack trace, môi trường hoặc chức năng không dành cho Internet.

Cấu hình development thường hợp lý:

- App bind `0.0.0.0` **bên trong container**.
- Docker chỉ publish `127.0.0.1` **trên host**.
- Khi cần truy cập từ máy khác, dùng tunnel/VPN hoặc ingress có authentication được kiểm soát.
- Không đưa dev debugger lên production chỉ vì nó hỗ trợ flag `--host`.

### 14.3. Docker firewall và localhost publishing có trường hợp biên

Docker có thể quản lý NAT/packet filtering rules để triển khai published ports. Với yêu cầu an toàn cao, không chỉ dựa vào output `docker ps` hay firewall frontend của host. Hãy kiểm tra thực tế từ máy khác và áp chính sách firewall theo Docker Engine/kernel đang dùng.

Một số Docker Engine versions cũ có trường hợp biên về khả năng truy cập port được publish trên localhost từ mạng lân cận; rà soát version và patch policy nếu môi trường yêu cầu cách ly nghiêm ngặt.

### 14.4. Các yêu cầu production ngoài bind address

- Pin image digest theo release policy, scan CVEs và kiểm tra SBOM/provenance.
- Không đưa bí mật vào `ARG`, `ENV`, Dockerfile hay build context; dùng BuildKit/runtime secrets đúng mục đích.
- Chạy non-root, cấp filesystem/mount permissions tối thiểu.
- Phân quyền Docker daemon/socket; tránh mount socket vào ứng dụng web.
- Đặt CPU/memory/resource limits và theo dõi OOM, throttling.
- Thiết kế signal handling, graceful shutdown, retry và connection draining.
- Có TLS, auth, rate limiting, observability, backup và rollback khi phục vụ người dùng thật.

## 15. Chẩn đoán kết nối theo từng tầng

~~~mermaid
flowchart TD
    A["Client không gọi được web"] --> B{"Container đang chạy?"}
    B -->|Không| LOG["Logs, PID 1, CMD/ENTRYPOINT, exit code"]
    B -->|Có| C{"App trả lời loopback<br/>trong container?"}
    C -->|Không| APP["Kiểm tra app startup, bind, port"]
    C -->|Có| D{"Client ở đâu?"}
    D -->|Peer container| NET["Network chung, service DNS,<br/>bind interface container"]
    D -->|Host/ingress| PUB["-p host IP/port, Docker context,<br/>route, firewall, reverse proxy"]
    NET --> TEST["Kiểm tra lại từ đúng client"]
    PUB --> TEST
    TEST --> HTTP{"Đã tới HTTP server?"}
    HTTP -->|Có nhưng lỗi| L7["Path, HTTP status, Host, TLS,<br/>CORS, auth, dependencies"]
    HTTP -->|Có và đúng| OK["Ghi kết quả và theo dõi"]
~~~

### 15.1. Bộ lệnh read-only từ Docker Engine

~~~bash
docker context show
docker version
docker ps -a

docker logs --tail 100 TEN_CONTAINER
docker port TEN_CONTAINER

docker inspect TEN_CONTAINER \
  --format 'Ports={{json .NetworkSettings.Ports}}'

docker inspect TEN_CONTAINER \
  --format 'NetworkMode={{.HostConfig.NetworkMode}}'

docker inspect TEN_CONTAINER \
  --format 'Networks={{json .NetworkSettings.Networks}}'

docker inspect TEN_CONTAINER \
  --format 'Cmd={{json .Config.Cmd}} User={{.Config.User}}'

docker inspect TEN_CONTAINER \
  --format 'Health={{json .State.Health}}'
~~~

`TEN_CONTAINER` là placeholder. Health state có thể không tồn tại nếu container không cấu hình healthcheck. `docker port` chỉ chứng minh **Docker publish metadata**, không chứng minh HTTP đã phục vụ được.

Với image có công cụ kiểm tra socket:

~~~bash
docker exec TEN_CONTAINER ss -lnt
~~~

Ví dụ output ý nghĩa:

~~~text
127.0.0.1:8000   chỉ loopback container
0.0.0.0:8000     IPv4 wildcard
[::]:8000        IPv6 wildcard
~~~

**Không giả định Alpine, scratch, distroless hay image production có `ss` hoặc shell.** Trong image Python lab, có thể thay bằng `urllib.request` qua `docker exec`. Nếu cần debug chuyên sâu, dùng cơ chế được cấp quyền phù hợp; không tùy tiện cấp `--privileged` hoặc mount Docker socket.

### 15.2. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Trong container gọi localhost được, host port không vào | App chỉ bind loopback container | App startup log/socket; đặt bind phù hợp |
| `docker ps` có mapping nhưng request bị refused | Docker publish không bảo đảm listener đúng IP/port | Test loopback container và container IP/peer |
| Peer gọi `localhost:8000` không thấy web | Localhost trỏ chính peer | Dùng Docker service DNS `web:8000` |
| Peer gọi `web:8000` DNS lỗi | Không chung network, sai service name | Inspect networks, Compose service name |
| DNS resolve được nhưng TCP refused | Không có listener trên IP mạng/port, app chưa chạy | App bind, logs, socket |
| `EXPOSE 8000` nhưng browser không vào | EXPOSE chỉ là metadata | Publish host port nếu cần và test server |
| Compose `expose: 8000` nhưng host không vào | Expose không phải ports | Dùng `ports:` cho host/ingress access |
| `0.0.0.0` vẫn không kết nối được | Sai port, network mode, firewall, route, ứng dụng lỗi | Debug theo tầng |
| `Address already in use` trong app | Trùng IP:port trong namespace container | Kiểm tra listener/process |
| Docker báo host port allocated | Trùng host IP:port | Kiểm tra owner, chọn port host khác |
| Host gọi 127.0.0.1 lỗi với remote daemon | Port publish nằm trên daemon host khác | Kiểm tra Docker context và đường tới remote |
| `localhost` lỗi, `127.0.0.1` được | Client thử `::1` nhưng server chỉ nghe IPv4 | `curl -4/-6`, kiểm tra socket IPv6 |
| App bind IP `172.x.x.x` cũ rồi không start | Container IP thay sau recreate | Bind wildcard/interface đúng |
| Healthcheck healthy nhưng ingress lỗi | Chỉ probe loopback nội bộ | Test từ peer/host/proxy |
| Proxy dùng `localhost` làm upstream | Proxy tự gọi chính proxy | Dùng service DNS `web:8000` |
| Browser báo CORS | HTTP origin policy | Sửa application/proxy headers, không mở port thêm |
| Nginx trả 502 | Upstream không reachable/not ready | DNS, bind, proxy config, app log |
| App chỉ nghe IPv6 mà IPv4 lỗi | V6-only socket, route/publishing khác | Check `::`, v6only, IPv4 binding |
| Docker host mode khiến loopback khác bridge | Container chia sẻ host namespace | Kiểm tra network mode và không dùng -p |
| Đã đổi WEB_HOST trong Compose nhưng không tác dụng | Chỉ restart container cũ | `docker compose up -d` để áp model mới |

### 15.3. Cách hiểu thông báo client

~~~text
Could not resolve host  → DNS/service name/network
Connection refused      → Đích từ chối, thường không có listener hoặc có reject
Connection timed out    → Drop/route/filtering hoặc endpoint không trả lời
HTTP 404                → Kết nối HTTP thành công, sai path/resource
HTTP 502/503            → Proxy nhận request nhưng upstream/ứng dụng lỗi
TLS handshake error     → Lớp TLS/protocol sau khi TCP có thể đã kết nối
CORS browser error      → Browser/application origin policy
~~~

Một thông báo chỉ **gợi ý** lớp lỗi, không kết luận nguyên nhân duy nhất. Kết hợp logs, network, runtime state và thử từ đúng namespace.

## 16. Checklist triển khai web container

### Trước khi build

- [ ] Server host/port được cấu hình qua runtime thay vì hard-code IP container.
- [ ] Đã phân loại public API, admin/debug, metrics và readiness listeners.
- [ ] Dockerfile chạy đúng process qua `CMD`/`ENTRYPOINT`, non-root khi phù hợp.
- [ ] Dockerfile `EXPOSE` mô tả đúng cổng ứng dụng.
- [ ] Build context không chứa credential, tệp nhạy cảm hoặc dữ liệu thừa.
- [ ] Log stdout/stderr, có health endpoint nhẹ và signal handling.
- [ ] Dữ liệu bền vững nằm ở volume/database/object storage.

### Trước khi chạy Compose

- [ ] Đúng Docker context và Linux/Windows container mode.
- [ ] App bind `0.0.0.0` nếu cần host/peer truy cập qua IPv4 bridge.
- [ ] Chỉ publish những host ports thực sự cần.
- [ ] Host publish `127.0.0.1` khi mục tiêu chỉ là local development.
- [ ] Các services dùng network chung và DNS service name đúng.
- [ ] Không publish DB/admin service vượt qua reverse proxy/auth khi không cần.
- [ ] IPv6, firewall, TLS, origins, secrets và resource limits đã được đánh giá.

### Sau khi deploy

- [ ] Docker container đang running và log xác nhận listen address/port.
- [ ] HTTP request từ **bên trong container server** thành công.
- [ ] HTTP request từ **peer service** thành công nếu cần.
- [ ] Request từ **host/ingress/client thật** thành công nếu được publish.
- [ ] Có kiểm tra từ máy ngoài khi cần xác nhận host port không bị exposed.
- [ ] Healthcheck phản ánh mục tiêu thực, không chỉ loopback.
- [ ] Thực hiện smoke test theo URL và protocol client dùng.
- [ ] Ghi artifact digest, runtime config, monitoring và rollback plan.

~~~mermaid
flowchart LR
    I["Docker image build OK"] --> R["Container running"]
    R --> L["Server listen interface:port đúng"]
    L --> P["Peer/network path reachable"]
    P --> H["Host/ingress reachable nếu cần"]
    H --> A["TLS/auth/route/dependency đúng"]
    A --> READY["Ứng dụng sẵn sàng phục vụ"]
~~~

Một container ở trạng thái **running** chưa tự đạt trạng thái cuối cùng. Sau khi đổi image, app bind, network, host port hoặc reverse proxy, cần kiểm tra lại **đường đi của client thật**.

## 17. Câu hỏi tự kiểm tra

1. **`127.0.0.1` trong container bridge là localhost của ai?** Chính namespace container ấy.
2. **`0.0.0.0` khi server bind nghĩa là gì?** Wildcard IPv4 trong namespace.
3. **Client có nên gọi URL `http://0.0.0.0:8000` để tìm dịch vụ?** Không; dùng IP/DNS đích có thể định tuyến.
4. **`-p 127.0.0.1:18094:8000` xác định ở đâu?** Host IP, host port và container port; không sửa app bind.
5. **App bind `0.0.0.0` có tự mở Internet không?** Không; còn cần route/publish/firewall/policy.
6. **Dockerfile `EXPOSE 8000` có mở HTTP server không?** Không.
7. **Compose `expose:` có publish host port không?** Không.
8. **Peer container muốn gọi service web cùng network nên dùng gì?** `http://web:8000`.
9. **Tại sao peer gọi `localhost:8000` không tới web?** Nó gọi chính peer.
10. **Host published port và app listen port có thể khác không?** Có; ví dụ host 18094 → container 8000.
11. **Tại sao cùng code Python localhost trên laptop và localhost trong container khác nhau?** Khác network namespace.
12. **App bind một IP `172.x.x.x` cố định có nguy cơ gì?** IP container có thể thay khi recreate.
13. **Healthcheck loopback HTTP 200 có chứng minh proxy reachable không?** Không.
14. **App non-root bind cổng 8000 có cần privileged không?** Thông thường không.
15. **`0.0.0.0` và `::` có tương đương không?** Không; wildcard IPv4 và IPv6.
16. **Vì sao `curl -4` và `curl -6` có thể khác nhau?** Socket/host publishing/network v4 và v6 khác nhau.
17. **`--network host` làm localhost thay đổi thế nào?** Container có thể chia sẻ host namespace trên môi trường hỗ trợ.
18. **Helper `--network container:APP` có thể gọi loopback của APP không?** Có khi cùng namespace.
19. **Reverse proxy cùng network nên gọi web bằng localhost hay service name?** Service name `web`.
20. **Nếu chỉ proxy cần ingress, web có nhất thiết publish port không?** Không; web có thể chỉ phục vụ backend network.
21. **Tại sao không publish Flask/Vite dev server rộng ra LAN?** Có thể lộ debugger, source hoặc endpoint dev.
22. **Lỗi CORS có luôn do app bind sai không?** Không; thường thuộc HTTP origin policy.
23. **Docker port hiển thị mapping có chứng minh server reachable không?** Không; cần test từ client.
24. **Vì sao sửa environment Compose không nên chỉ gọi restart?** Restart container cũ không tự áp model mới.
25. **Nếu image không có ss hoặc shell, làm gì?** Dùng logs/app endpoint/inspect hoặc debug được cấp quyền.
26. **Ba vị trí cần test kết nối là gì?** Server container, peer container, host/ingress khi cần.
27. **Một listener admin chỉ cần process cùng namespace truy cập có bắt buộc bind wildcard không?** Không; loopback có thể chủ đích.
28. **Muốn sửa lỗi connection refused từ peer, cần kiểm tra gì trước?** App đang listen IP/port mà peer đi tới, rồi network/DNS.
29. **Có cần authentication khi app chỉ nằm trong Docker network không?** Tùy threat model; network chung không thay authorization.
30. **Tiêu chí hoàn thành container hóa web là gì?** Image/process đúng, listen/interface phù hợp, các đường client cần thiết hoạt động, phạm vi publish an toàn và smoke tests đạt.

## Tài liệu tham khảo

- [Docker Docs – Networking overview](https://docs.docker.com/engine/network/): drivers, namespaces và giao tiếp container.
- [Docker Docs – Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host IP, published ports và an toàn mạng.
- [Docker Docs – Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge, service DNS.
- [Docker Docs – Dockerfile EXPOSE](https://docs.docker.com/reference/dockerfile/#expose): metadata cổng image.
- [Docker Docs – Dockerfile USER](https://docs.docker.com/reference/dockerfile/#user): chạy image với quyền non-root.
- [Docker Docs – docker container run](https://docs.docker.com/reference/cli/docker/container/run/): `--publish`, `--network` và environment.
- [Docker Docs – Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): DNS service và network mặc định.
- [Docker Docs – Compose services](https://docs.docker.com/reference/compose-file/services/): ports, expose, networks, healthcheck.
- [Docker Docs – Host network driver](https://docs.docker.com/engine/network/drivers/host/): host mode và localhost.
- [Docker Docs – IPv6 networking](https://docs.docker.com/engine/network/ipv6/): IPv6.
- [Docker Docs – Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): firewall khi publish ports.
- [Docker Docs – Build best practices](https://docs.docker.com/build/building/best-practices/): Dockerfile và supply chain.
- [Python Docs – http.server](https://docs.python.org/3/library/http.server.html): HTTP server minh họa và giới hạn production.

**Mô hình ghi nhớ:** **Trong bridge network, ứng dụng web phải listen trên interface mà request thực sự đi vào** (thường `0.0.0.0` cho IPv4). **`127.0.0.1` bên trong container chỉ là loopback container**; trong khi **`-p 127.0.0.1:HOST:CONTAINER` giới hạn host-side published port**. Dockerfile `EXPOSE` không mở socket, Compose `ports` không đổi app bind, và healthcheck loopback thành công không đủ kết luận ingress reachable. Kiểm tra từ server container, peer và host/ingress; kết hợp network design, TLS/auth, secrets và runtime hardening để triển khai web an toàn.
