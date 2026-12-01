# Thực hành truy vết từ máy khách đến đúng tiến trình nhận yêu cầu

Một người dùng gọi `http://localhost:18080/trace` và nhận `502 Bad Gateway`. Nhóm phát triển thấy container đang ở trạng thái `Up`, Docker đã publish cổng, và ứng dụng báo “server started”. Vậy **yêu cầu đã đi tới đâu**: chưa qua máy khách, bị chặn ở host port, đã đến reverse proxy nhưng không tới backend, hay đã đến đúng socket nhưng bị xử lý bởi tiến trình khác?

Bài thuộc chương **Cổng và kết nối** của mô-đun Docker. Ta sẽ truy vết có bằng chứng từ **máy khách → DNS/IP đích → cổng trên host → cơ chế publish/forward của Docker → container reverse proxy → network nội bộ → socket đang lắng nghe → PID và handler của ứng dụng → phản hồi**. Trọng tâm là xác định **đúng tiến trình thực sự nhận yêu cầu**, thay vì chỉ suy đoán từ tên container, tag image hay một dòng log khởi động.

Bạn sẽ dựng một lab Docker Compose có Nginx và Python, sinh **request ID** để đối chiếu log ở từng chặng, dùng `curl`, `docker compose port`, `docker inspect`, `docker top`, `docker logs` và các công cụ socket/route phù hợp. Cuối bài có các kịch bản cố ý gây lỗi, checklist điều tra và cách áp dụng an toàn trên Docker Engine Linux, Docker Desktop và CI/CD.

**Phạm vi:** các ví dụ ưu tiên Linux containers trên user-defined bridge network. Docker Desktop trên Windows/macOS có lớp VM/port forwarding riêng; Docker Engine có thể dùng NAT/PAT, firewall rules và tùy cấu hình một userland proxy. Không mặc định mọi máy đều có tiến trình `docker-proxy` hay có thể nhìn trực tiếp IP container từ host.

## 1. Xác định từng chặng trên đường đi của một HTTP request

Trong lab chính, máy khách gọi `127.0.0.1:18080`. Docker publish cổng đó tới cổng `80` trong container Nginx (`edge`). Nginx nhận HTTP request và gọi upstream `api:8000`, nơi Python thực sự phục vụ request.

```mermaid
flowchart LR
    CLIENT["Máy khách<br/>curl 127.0.0.1:18080"] --> HOST["Host / Docker Desktop<br/>published 18080"]
    HOST -->|"Docker port publishing"| EDGE["Container edge<br/>Nginx LISTEN :80"]
    EDGE -->|"Docker DNS: api → IP<br/>TCP :8000"| APP["Container api<br/>Python LISTEN :8000"]
    APP --> HANDLER["Handler /trace<br/>os.getpid() + request_id"]
    HANDLER --> APP
    APP --> EDGE
    EDGE --> CLIENT
```

Mỗi mũi tên tương ứng với **một giả thuyết có thể kiểm chứng**:

| Chặng | Câu hỏi phải trả lời | Chứng cứ phù hợp |
| --- | --- | --- |
| 1. Máy khách | URL, scheme, IP, hostname và port có đúng không? | `curl -v` hoặc `curl -i`, DNS lookup |
| 2. Host entry | Docker đang publish host IP/port nào đến container nào? | `docker compose port`, `docker ps`, `docker inspect .NetworkSettings.Ports` |
| 3. Docker forwarding | Gói tin có qua NAT/port forwarding/firewall đúng đường không? | Mapping Docker, route/firewall và packet trace khi thật sự cần |
| 4. Reverse proxy | Nginx đã nhận request nào, trả status gì? | Access/error logs, `$request_id`, `$upstream_addr` |
| 5. Mạng nội bộ | Nginx có tìm và kết nối được `api:8000` không? | Docker network inspect, DNS, thử TCP/HTTP từ `edge` |
| 6. Socket ứng dụng | Ứng dụng có lắng nghe đúng IP/cổng? | Bind address, `ss -lnt` nếu có, kiểm tra socket từ namespace |
| 7. Tiến trình/handler | PID nào nhận và xử lý đúng request? | ID phản hồi và log từ process, `os.getpid()`, `docker top`, `/proc` |
| 8. Phản hồi | Response có đi ngược qua proxy, status/body có bị đổi không? | HTTP headers/body, logs cả hai phía, trace ID |

Một yêu cầu qua reverse proxy có **ít nhất hai kết nối TCP khác nhau**: client → Nginx và Nginx → Python. Vì vậy địa chỉ peer mà Python nhìn thấy thường là **địa chỉ của Nginx**, không nhất thiết là IP người dùng ban đầu. Đây là lý do nên kết hợp log của proxy với request ID thay vì chỉ dựa vào `remote_addr` của backend.

## 2. Phân biệt bốn loại cổng/IP để không truy sai đích

Giả sử:

```text
Host loopback:          127.0.0.1:18080
Container edge:         :80
Docker DNS nội bộ:      api
Container api:          :8000
```

| Giá trị | Ý nghĩa | Ai dùng trực tiếp? |
| --- | --- | --- |
| `127.0.0.1:18080` trên máy khách local | Host IP/port do Docker publish | `curl`/browser trên chính host |
| `0.0.0.0:80` trong `edge` | Nginx lắng nghe mọi interface **trong namespace của container edge** | Docker port forwarding và client nội bộ được phép |
| `api:8000` | Service DNS + container port trên mạng Compose | Nginx hoặc container cùng network |
| `0.0.0.0:8000` trong `api` | Python bind mọi interface trong namespace của `api` | Kết nối đến IP container từ `edge` |
| `127.0.0.1:8000` trong `api` | Python chỉ lắng nghe loopback **của chính api** | Tiến trình cùng network namespace `api` |

**`0.0.0.0` là địa chỉ dùng để bind/listen**, không phải một destination IP cụ thể nên gõ vào trình duyệt để kiểm tra. **`localhost` nằm trong network namespace đang gọi**: `localhost` ở Nginx không phải `localhost` của Python, và `localhost` trong container cũng không mặc nhiên là host laptop.

### `EXPOSE` không đồng nghĩa publish cổng

Trong Dockerfile:

```dockerfile
EXPOSE 8000
```

chỉ khai báo metadata rằng ứng dụng dự kiến dùng cổng 8000. Nó **không tự mở cổng ra host**, không làm tiến trình lắng nghe và không đảm bảo firewall cho phép kết nối.

Trong Compose:

```yaml
ports:
  - "127.0.0.1:18080:80"
```

thì `18080` là cổng trên host; `80` là cổng **trong container được publish**. Với service `api` trong mạng Compose, Nginx phải dùng **cổng ứng dụng `8000`**, không dùng host port `18080`.

## 3. Lab chính: cấu trúc dự án và mục tiêu quan sát

Chúng ta tạo hai container:

- **`edge` (Nginx):** nhận request ngoài cổng 80, publish thành `127.0.0.1:18080` trên host, gắn request ID, chuyển tiếp đến `api:8000` và ghi access log.
- **`api` (Python):** phục vụ `/trace`, trả về JSON có **request ID, hostname, PID, local socket, remote socket**, đồng thời ghi log JSON ra stdout.

Thư mục dự án `ps010-trace-lab`:

```text
ps010-trace-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   └── server.py
└── nginx/
    └── default.conf
```

**Điều kiện chạy:** Docker Engine, Docker Compose v2, quyền tải image và một terminal có `curl`. Lệnh nối dòng dùng Bash/POSIX shell; trên PowerShell, giữ mỗi lệnh một dòng hoặc dùng cách nối dòng phù hợp. Cổng `18080` phải đang rảnh trên địa chỉ `127.0.0.1` của host. Không chạy trên daemon chia sẻ nếu bạn không có quyền tạo/xóa các container của lab.

Tài liệu sử dụng các tên riêng `ps010-trace` và cổng `18080` để giảm khả năng đụng với ứng dụng khác. **Trước khi chạy vẫn phải kiểm tra những tên/cổng đó không được project khác sử dụng.**

## 4. Viết ứng dụng Python: trả lại PID của tiến trình nhận yêu cầu

Tạo file `api/server.py`:

```python
import json
import os
import socket
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


HOST = os.environ.get("BIND_HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8000"))


class Handler(BaseHTTPRequestHandler):
    def log_message(self, format_string, *args):
        # Tránh log mặc định chồng lên JSON log đã tự tạo.
        pass

    def do_GET(self):
        path = urlsplit(self.path).path
        request_id = self.headers.get("X-Request-ID", "not-provided")
        local_ip, local_port = self.connection.getsockname()[:2]
        peer_ip, peer_port = self.connection.getpeername()[:2]

        body = {
            "request_id": request_id,
            "handler": "Python Handler.do_GET",
            "pid": os.getpid(),
            "ppid": os.getppid(),
            "container_hostname": socket.gethostname(),
            "path": path,
            "local_socket": f"{local_ip}:{local_port}",
            "peer_socket": f"{peer_ip}:{peer_port}",
            "host_header": self.headers.get("Host", ""),
            "forwarded_for": self.headers.get("X-Forwarded-For", ""),
        }

        if path == "/healthz":
            body = {"status": "ok", "pid": os.getpid()}
            status = 200
        elif path == "/trace":
            status = 200
        else:
            body = {"error": "not found", "path": path, "pid": os.getpid()}
            status = 404

        payload = (json.dumps(body, ensure_ascii=False) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

        print(json.dumps({
            "event": "request_handled",
            "time_unix": time.time(),
            "request_id": request_id,
            "pid": os.getpid(),
            "path": path,
            "status": status,
            "peer_ip": peer_ip,
        }), flush=True)


if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(json.dumps({
        "event": "server_started",
        "pid": os.getpid(),
        "bind_host": HOST,
        "port": PORT,
        "container_hostname": socket.gethostname(),
    }), flush=True)
    server.serve_forever()
```

Ứng dụng sử dụng `ThreadingHTTPServer` của Python để phục vụ HTTP đơn giản. Mỗi request có thể được xử lý trong **một thread**, nhưng `os.getpid()` trả về PID của **tiến trình Python**, không phải ID thread. Trong một ứng dụng thật có nhiều worker processes, PID có thể khác giữa các request; điều đó càng làm việc ghi request ID và PID trở nên cần thiết.

Tạo `api/Dockerfile`:

```dockerfile
FROM python:3.13-alpine

WORKDIR /app
COPY server.py ./server.py

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

EXPOSE 8000
USER 10001:10001
CMD ["python", "-u", "server.py"]
```

Những quyết định có chủ đích:

- App dùng thư viện chuẩn Python, không cần `pip install`.
- `CMD` dạng exec giúp tiến trình Python là tiến trình chính, không qua một shell trung gian do `CMD` tạo.
- Port 8000 lớn hơn 1024 nên user không đặc quyền có thể bind trong điều kiện Linux thông thường.
- `EXPOSE 8000` chỉ mô tả interface, **không publish host port**.
- Log in ra stdout cho phép dùng `docker logs`/`docker compose logs`.
- `BIND_HOST` có thể đổi giữa `0.0.0.0` và `127.0.0.1` để tạo bài lab lỗi mạng có kiểm soát.

**Bảo mật:** trường `forwarded_for` phản ánh header do proxy gửi, có thể chứa giá trị do client cung cấp trước đó. Trong production, chỉ tin header nhận diện client từ **proxy đáng tin cậy** và có cấu hình loại bỏ/chuẩn hóa đầu vào; không dùng `X-Forwarded-For` tự do làm danh tính có quyền truy cập.

## 5. Viết Nginx reverse proxy: tạo request ID và ghi upstream

Tạo `nginx/default.conf`:

```nginx
log_format trace
    'rid=$request_id client=$remote_addr '
    'method=$request_method uri="$request_uri" '
    'status=$status upstream=$upstream_addr '
    'upstream_status=$upstream_status '
    'request_time=$request_time upstream_time=$upstream_response_time';

access_log /dev/stdout trace;
error_log /dev/stderr warn;

server {
    listen 80;
    server_name _;

    location / {
        proxy_pass http://api:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        add_header X-Request-ID $request_id always;
        add_header X-Trace-Hop edge always;
    }
}
```

Trong image Nginx chuẩn, file `/etc/nginx/conf.d/default.conf` được đưa vào ngữ cảnh `http` của cấu hình Nginx, nơi chỉ thị `log_format` được phép khai báo.

Các trường đáng chú ý:

| Nginx variable | Ý nghĩa | Giúp chứng minh gì? |
| --- | --- | --- |
| `$request_id` | ID do Nginx tạo cho request | Ghép response, edge access log và app log |
| `$remote_addr` | Địa chỉ peer nhìn thấy ở Nginx | Không phải lúc nào cũng là IP người dùng thực sự |
| `$status` | HTTP status trả về từ Nginx | Phân biệt lỗi proxy và lỗi backend |
| `$upstream_addr` | Địa chỉ/port upstream mà Nginx kết nối | Xác định có chuyển đến `api` ở đâu |
| `$upstream_status` | HTTP status từ upstream nếu có | Xác định backend đã phản hồi hay chưa |
| `$request_time` | Thời gian request theo Nginx | Đo tổng thời gian ở phía proxy |
| `$upstream_response_time` | Thời gian phản hồi upstream khi có | Gợi ý chặng chậm; không phải distributed trace đầy đủ |

Vì `proxy_pass http://api:8000`, Nginx dựa vào DNS của mạng Docker Compose để tìm endpoint của `api`. IP container có thể đổi khi recreate; Nginx cấu hình upstream bằng hostname tĩnh như ở đây **có thể giữ kết quả phân giải cũ cho đến khi Nginx reload/restart**, tùy cách cấu hình resolver. Trong lab, sau khi recreate `api` ta sẽ restart `edge` để tránh nhầm lỗi DNS cache với lỗi cần thử.

`X-Trace-Hop` chỉ là header minh họa để nhận ra phản hồi qua Nginx. Nó **không xác thực** request hay chứng minh một nguồn dữ liệu đáng tin cậy khi client/proxy khác có thể thêm hoặc sửa header.

## 6. Compose: publish đúng cổng, nhưng chỉ ở máy host

Tạo `compose.yaml`:

```yaml
name: ps010-trace

services:
  api:
    build:
      context: ./api
    environment:
      BIND_HOST: "0.0.0.0"
      PORT: "8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 6
      start_period: 5s

  edge:
    image: nginx:1.28-alpine
    depends_on:
      api:
        condition: service_healthy
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - type: bind
        source: ./nginx/default.conf
        target: /etc/nginx/conf.d/default.conf
        read_only: true
        bind:
          create_host_path: false
```

**Giải thích:**

- Compose tạo mạng mặc định riêng cho project; `api` và `edge` được kết nối vào mạng đó.
- Service `api` không có `ports`, nhưng **Nginx có thể kết nối tới `api:8000` trong cùng network**.
- Service `edge` publish **host `127.0.0.1:18080` → edge container port `80`**, không publish port 8000 của Python.
- `read_only: true` ngăn container ghi vào file Nginx config được mount trong điều kiện thông thường.
- `create_host_path: false` giúp báo lỗi nếu file `./nginx/default.conf` chưa tồn tại; tránh tạo nhầm thư mục host.
- `depends_on: condition: service_healthy` chờ healthcheck của `api` đạt trạng thái healthy trước khi khởi tạo `edge`; healthcheck **chỉ chứng minh endpoint `/healthz` trong api namespace**, chưa chứng minh đường đi client → Nginx → api.

Chọn `127.0.0.1` ở host để giảm khả năng truy cập từ bên ngoài trong môi trường lab. Trên Docker Engine phiên bản cũ hơn 28.0 có lưu ý bảo mật về một số trường hợp port bind localhost có thể vẫn được máy cùng L2 tiếp cận; vì vậy production phải kiểm tra phiên bản Docker, firewall và chính sách mạng thực tế.

## 7. Lab 1 — Gửi request đầu tiên và xác nhận cả hai hop

### Bước 1. Kiểm tra trước khi khởi động

Từ thư mục `ps010-trace-lab`:

```bash
docker compose version
docker compose config
docker compose ps
```

Không có file cấu hình hoặc sai YAML thì dừng để sửa trước. Nếu host port `18080` đã được phần mềm khác dùng, chọn một cổng **rảnh** và thay đồng nhất trong `compose.yaml` cùng các lệnh `curl` phía sau, không dừng ứng dụng đang chạy của người khác.

### Bước 2. Build và chạy

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 30 api
docker compose logs --tail 30 edge
```

Khi service healthy, log `api` chứa sự kiện `server_started` với `bind_host=0.0.0.0`, `port=8000` và PID. Đây là **bằng chứng tiến trình đã khởi tạo**, nhưng **chưa chứng minh mọi request đi tới tiến trình này**.

### Bước 3. Gọi từ máy khách

```bash
curl -i "http://127.0.0.1:18080/trace?case=first"
```

Header có thể có:

```text
HTTP/1.1 200 OK
X-Request-ID: <request-id-do-nginx-tao>
X-Trace-Hop: edge
Content-Type: application/json; charset=utf-8
```

Body minh họa:

```json
{
  "request_id": "<request-id-do-nginx-tao>",
  "handler": "Python Handler.do_GET",
  "pid": 1,
  "ppid": 0,
  "container_hostname": "<hostname-api>",
  "path": "/trace",
  "local_socket": "<ip-api>:8000",
  "peer_socket": "<ip-edge>:<ephemeral-port>",
  "host_header": "127.0.0.1",
  "forwarded_for": "<ip-nhin-thay-tu-edge>"
}
```

**Giá trị là minh họa, không phải log thực đo.** PID thường có thể là `1` khi Python là tiến trình chính và không dùng init wrapper, nhưng không bắt buộc; địa chỉ peer, IP và cổng tạm do runtime cấp. Phần `ppid` cũng có thể khác theo namespace/process tree.

### Bước 4. Ghép request ID với log của Nginx

```bash
docker compose logs --tail 50 edge
```

Tìm dòng `rid=...` có ID giống header `X-Request-ID`. Dòng log có thể giống:

```text
rid=<same-id> client=<client-visible-ip> method=GET
uri="/trace?case=first" status=200 upstream=<api-ip>:8000
upstream_status=200 request_time=... upstream_time=...
```

Nếu access log của edge có `status=200` và `upstream_status=200`, Nginx vừa nhận request vừa lấy được phản hồi HTTP từ upstream. `upstream_addr` cho biết đích mà edge đã kết nối; đây là chứng cứ cụ thể hơn tên container trong ý định cấu hình.

### Bước 5. Ghép cùng ID với log của Python

```bash
docker compose logs --tail 50 api
```

Tìm sự kiện `request_handled` có cùng `request_id`, `path=/trace` và `status=200`. Đối chiếu `pid` ở log với `pid` trong response JSON. **Đó là bằng chứng tại tầng ứng dụng rằng request cụ thể đã đến handler cụ thể trong tiến trình Python đó.**

Với app có nhiều workers/threads, request ID giúp xác định **request nào → worker nào**, thay vì giả định PID 1 luôn là worker xử lý. Trong hệ thống production, cần có trace ID/correlation ID và logging chuẩn hóa, tránh đưa dữ liệu nhạy cảm của request vào log.

### Bước 6. Kiểm tra trực tiếp đường vào `/healthz`

```bash
curl -i http://127.0.0.1:18080/healthz
```

Kết quả `200` ở `/healthz` cho thấy đường đi qua proxy hoạt động tại thời điểm kiểm tra. Tuy nhiên, một route health đơn giản có thể thành công trong khi route nghiệp vụ khác lỗi; muốn kiểm chứng đúng handler, hãy tiếp tục dùng `/trace` và kiểm thử hành vi thực.

## 8. Truy ngược từ host port về đúng container

Khi có nhiều container, **đừng bắt đầu bằng tên container đoán từ dự án**. Trước tiên phải biết ai được Docker publish cổng đang tiếp nhận client.

### 8.1. Dùng Compose để xem port mapping

```bash
docker compose ps
docker compose port edge 80
```

Trong lab, kết quả kỳ vọng của `docker compose port edge 80` là host `127.0.0.1:18080`. Nếu bạn thay port trong Compose, đây là cách đọc mapping hiện hành thay vì nhớ con số cũ.

### 8.2. Lấy ID container và đọc `docker port`

```bash
docker compose ps -q edge

# Thay EDGE_ID bằng ID thật nhận được ở lệnh trước:
docker port EDGE_ID
docker inspect --format '{{json .NetworkSettings.Ports}}' EDGE_ID
```

Trường `NetworkSettings.Ports` mô tả container port và host binding. Một dạng JSON minh họa:

```json
{
  "80/tcp": [
    {
      "HostIp": "127.0.0.1",
      "HostPort": "18080"
    }
  ]
}
```

Nếu `api` có `EXPOSE 8000` nhưng **không có `ports`** trong Compose, `docker port` của `api` không hiện host mapping cho 8000. Điều đó **không ngăn** `edge` gọi `api:8000` trong cùng Docker network.

### 8.3. `docker ps PORTS` là gợi ý, inspect là chứng cứ

`docker ps` có thể hiển thị `127.0.0.1:18080->80/tcp`. Nhưng cột PORTS có thể đồng thời hiển thị những cổng chỉ được khai báo `EXPOSE`, ví dụ `8000/tcp`, khiến người mới hiểu nhầm là đã publish. Hãy đọc rõ **dấu `->`** và xác nhận qua `docker port` hoặc `inspect`.

### 8.4. Nếu host port được Docker cấp ngẫu nhiên

Ví dụ:

```bash
docker run --rm -d --name ps010-ephemeral -p 80 nginx:1.28-alpine
docker port ps010-ephemeral 80/tcp
docker rm -f ps010-ephemeral
```

Ở lệnh `-p 80`, Docker tự chọn **host port**, khác với `-p 18080:80`. Đừng dùng số port phỏng đoán trong kiểm thử; đọc kết quả của Docker sau khi container đã tạo. Nếu tên `ps010-ephemeral` đã được dùng thì đổi tên lab, không xóa container có sẵn của người khác.

## 9. Từ Nginx đến `api`: DNS nội bộ, network và container port

`edge` và `api` cùng nằm trong mạng do Compose tạo; `api` được đăng ký dưới **service name**. Đây là tuyến **container → container**, không thông qua host port 18080.

### 9.1. Xem network mà từng container tham gia

```bash
docker compose ps -q edge
docker compose ps -q api

# Thay ID bằng kết quả thực của từng lệnh:
docker inspect --format '{{json .NetworkSettings.Networks}}' EDGE_ID
docker inspect --format '{{json .NetworkSettings.Networks}}' API_ID

docker network ls
```

Network mặc định có thể mang tên `ps010-trace_default`; xác minh tên thật qua `docker network ls` vì Compose project name có thể bị override. Với network đó:

```bash
docker network inspect ps010-trace_default
```

Đối chiếu IP endpoint thực của `api` với `upstream_addr` mà Nginx ghi ở access log. Khi hai giá trị trùng, bạn đã liên kết được **proxy upstream** với **container thực đang phục vụ mạng**.

### 9.2. Thử trực tiếp từ Nginx container sang Python

```bash
# Alpine-based Nginx thường có BusyBox wget để thử HTTP:
docker compose exec edge \
  wget -S -O - http://api:8000/trace
```

Lệnh này bỏ qua host port và đi qua network nội bộ trực tiếp đến `api`. Nó có thể trả JSON với `request_id=not-provided` vì request đi trực tiếp, **không qua cấu hình proxy_set_header của Nginx**. Điều đó hoàn toàn bình thường.

Nếu image chẩn đoán không có `wget`, `curl`, `getent` hoặc `nslookup`, dùng công cụ phù hợp trong một **debug container được cho phép**, hoặc chạy probe bằng thư viện chuẩn của image hiện có. Không cài thêm tool vào container production chỉ để chạy một lệnh.

### 9.3. Kiểm tra bằng tên thay vì IP

Với Compose, Nginx nên dùng `http://api:8000` vì service IP có thể đổi sau recreate. Tránh cấu hình `proxy_pass http://172.x.y.z:8000` dựa vào một lần `inspect`. Nếu dùng hostname có nhiều replicas hoặc proxy upstream pool, cần đối chiếu cơ chế DNS/cache/load balancing và log từng request để xác định đích thực tế.

## 10. Đến socket và PID: phân biệt tiến trình chính với handler

Container **không phải** một tiến trình đơn lẻ theo định nghĩa. Nó có thể có PID 1 làm init hoặc master, đồng thời nhiều worker processes/threads cùng tham gia phục vụ request.

### 10.1. `docker top` cho biết tiến trình bên trong container

```bash
docker compose ps -q api

# Thay API_ID bằng ID thực:
docker top API_ID
```

Đầu ra có thể cho thấy `python -u server.py` và PID theo góc nhìn của daemon host. Nhưng **liệt kê tiến trình không chứng minh tiến trình đó xử lý request vừa gọi**. Đối chiếu PID ở response/log với thông tin process mới khép kín bằng chứng.

### 10.2. PID trong container không đồng nhất PID trên host

Trong container:

```bash
docker compose exec api sh -c \
  'cat /proc/1/comm; tr "\000" " " < /proc/1/cmdline; echo'
```

Lệnh xem tên và command line của **PID 1 theo PID namespace container**. Trên Linux daemon host, `docker inspect` có thể cho biết host PID của tiến trình khởi đầu:

```bash
docker inspect --format '{{.State.Pid}}' API_ID
```

Host PID và container PID có thể **khác nhau**. Trên Docker Desktop, giá trị `State.Pid` thuộc namespace/backend Linux VM của daemon, **không phải PID có thể trực tiếp tìm bằng Task Manager trên Windows hoặc Activity Monitor trên macOS**.

**Bẫy khi debug:** chạy `docker compose exec api python -c 'import os; print(os.getpid())'` sẽ tạo **một tiến trình Python mới do `exec` khởi tạo**, không phải PID của HTTP server đang lắng nghe. Hãy đọc PID mà handler trả về hoặc ánh xạ từ `docker top`/`/proc`.

### 10.3. Kiểm tra socket đang lắng nghe

Nếu runtime/debug container có `ss` từ iproute2:

```bash
ss -lnt
ss -lntp
```

Đầu ra mục tiêu ở namespace của `api` có thể là:

```text
LISTEN 0 128 0.0.0.0:8000 0.0.0.0:*
```

Thông tin PID/process từ `ss -p` chỉ hiện khi **quyền truy cập và PID namespace phù hợp**. Một debug container chỉ chia sẻ network namespace nhưng không chia sẻ PID namespace có thể thấy socket LISTEN mà **không thấy tiến trình chủ sở hữu**. Ngược lại, chỉ xem `ss` trên host Linux có thể không cho thấy socket trong container namespace.

Không mặc định image `python:3.13-alpine` hoặc `nginx:alpine` có `ss`. Với lab, ứng dụng đã chủ động báo `bind_host`, PID và `local_socket`; đây là kênh xác minh không cần cài tool hệ thống.

### 10.4. Socket nào là listener, socket nào là connection?

Một HTTP server có **listening socket** tại `0.0.0.0:8000` và các **established sockets** cho request đã được accept. Khi Python trả `local_socket=<ip-api>:8000` và `peer_socket=<ip-edge>:<ephemeral-port>`, đó là endpoint của **kết nối đã accept**, không nhất thiết là chuỗi bind address ban đầu.

Với Nginx → Python, source port phía Nginx thường là **ephemeral port**, khác 80 và 18080. Đừng coi nó là cổng mới cần publish; đây là cổng nguồn do TCP stack chọn cho kết nối upstream.

## 11. Lab 2 — Cố ý bind backend vào loopback để tạo 502

Mục tiêu: chứng minh ứng dụng **đang chạy và gọi được ở `127.0.0.1` từ chính container**, nhưng Nginx **không thể kết nối qua IP của container** nếu Python chỉ bind loopback.

### Bước 1. Thay `BIND_HOST` trong Compose

Trong `compose.yaml`, tại service `api`, đổi:

```yaml
environment:
  BIND_HOST: "127.0.0.1"
  PORT: "8000"
```

Không đổi service `edge`, không đổi `proxy_pass`.

### Bước 2. Recreate api, sau đó restart proxy

```bash
docker compose up -d --no-deps --force-recreate api
docker compose restart edge
docker compose ps
docker compose logs --tail 20 api
```

Lệnh `up --force-recreate` áp dụng environment mới cho container `api`. `restart edge` giúp Nginx khởi động lại và phân giải tên `api` theo endpoint mới, tránh nhầm lẫn với IP upstream được Nginx lưu từ trước khi api bị recreate.

Healthcheck `/healthz` trong api vẫn có thể **healthy** vì nó gọi `127.0.0.1:8000` từ chính namespace `api`. Điều này cho thấy healthcheck **không tự kiểm chứng đường đi từ proxy**.

### Bước 3. So sánh hai cách gọi

Trong `api`, gọi qua loopback của chính nó:

```bash
docker compose exec api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/trace', timeout=3).read().decode())"
```

Kỳ vọng: HTTP 200. Nhưng từ `edge`:

```bash
# Lệnh được kỳ vọng THẤT BẠI khi Python chỉ bind 127.0.0.1:
docker compose exec edge wget -S -O - http://api:8000/trace
```

Và từ host:

```bash
curl -i http://127.0.0.1:18080/trace
```

Kỳ vọng nhận **502 Bad Gateway** từ Nginx. Error log có thể ghi `connect() failed (111: Connection refused) while connecting to upstream`, còn API log không có sự kiện `request_handled` tương ứng với request từ Nginx.

**Kết luận từ bằng chứng:**

- Python còn chạy và socket loopback ở namespace `api` hoạt động.
- Nginx đã nhận request từ host, nhưng không tạo được kết nối tới `<api-ip>:8000`.
- Vấn đề là **bind address**, không phải Python không khởi động hoặc thiếu `EXPOSE`.

### Bước 4. Khôi phục lab

Đổi lại `BIND_HOST: "0.0.0.0"` rồi chạy:

```bash
docker compose up -d --no-deps --force-recreate api
docker compose restart edge
curl -i http://127.0.0.1:18080/trace
```

Xác nhận request trả HTTP 200 và lại thấy cùng request ID trong cả hai log. **Không dùng `--network host` hoặc `--privileged` để chữa lỗi bind loopback**.

## 12. Lab 3 — Publish nhầm container port, yêu cầu dừng ở host entry

Trong lab chính, Nginx **listen trên container port 80**. Cố ý đổi mapping của service `edge` thành:

```yaml
ports:
  - "127.0.0.1:18080:9999"
```

Đây là **đoạn thay thế để tạo lỗi**, không phải cấu hình nên giữ. Nginx vẫn lắng nghe `:80`; Docker lại chuyển host `:18080` tới **container `:9999`**, nơi không có tiến trình nghe.

### Thực hiện

```bash
docker compose up -d --no-deps --force-recreate edge
docker compose port edge 9999
curl -v --connect-timeout 3 http://127.0.0.1:18080/trace
```

Kết quả phụ thuộc port-forward implementation: client có thể gặp `connection refused`, `connection reset` hoặc timeout. **Đây không phải HTTP 502 do Nginx trả về**, vì request thường **chưa đến listener Nginx `:80`**.

Xem:

```bash
docker compose logs --tail 30 edge
docker compose logs --tail 30 api
```

Không có access log tương ứng với request mới ở `edge` là dấu hiệu request dừng **trước tầng Nginx**; vẫn cần kiểm tra đúng thời gian và ID để tránh nhầm log cũ.

### Khôi phục

Trả mapping về:

```yaml
ports:
  - "127.0.0.1:18080:80"
```

Và:

```bash
docker compose up -d --no-deps --force-recreate edge
docker compose port edge 80
curl -i http://127.0.0.1:18080/trace
```

Phân biệt với lab 2:

| Lab | TCP từ client vào Nginx `:80` | Nginx có thể gọi API? | Lỗi thường thấy |
| --- | --- | --- | --- |
| **Lab 2:** API bind loopback | Có | Không | HTTP **502** do Nginx phát ra |
| **Lab 3:** host publish vào `edge:9999` | Không | Chưa đến bước upstream | TCP refused/reset/timeout, không có access log Nginx cho request đó |

## 13. Truy vết hostname, DNS, TLS và HTTP Host

Lab dùng IP `127.0.0.1` để tránh DNS bên ngoài. Trong môi trường thật, người dùng gọi `https://app.example.com` thì cần kiểm tra thêm **DNS → IP đích → TLS endpoint → virtual host → upstream**.

### 13.1. DNS giải quyết tên thành IP nào?

Tùy hệ điều hành, có thể dùng:

```bash
# Công cụ có sẵn trên nhiều môi trường Unix nếu đã cài:
getent ahosts app.example.com
nslookup app.example.com
```

Đó là **tên ví dụ**, không phải endpoint lab thật. `curl -v` thường in địa chỉ mà client dự định kết nối; `getent`/`nslookup` có thể cho kết quả khác do cấu hình resolver, DNS cache, IPv6 hoặc split-horizon VPN.

Một tên DNS phân giải đúng **không chứng minh port đang nghe đúng service**. Và cùng một IP host có thể phục vụ nhiều hostname/virtual hosts; HTTP `Host` và TLS SNI có thể quyết định backend nào nhận request.

### 13.2. Ép DNS trong một phép thử với `curl --resolve`

Khi đã biết IP máy chủ dự kiến và cần xác minh hostname:

```bash
# Chỉ là cú pháp: thay IP, domain và cổng bằng đích được phép kiểm tra.
curl --resolve app.example.com:443:192.0.2.10 \
  -v https://app.example.com/
```

`192.0.2.10` là địa chỉ dành cho tài liệu (TEST-NET), **không phải máy chủ thật**; lệnh chỉ mang tính minh họa. `--resolve` giúp `curl` kết nối một IP được chỉ định nhưng vẫn dùng hostname trong URL cho Host/SNI và kiểm tra chứng chỉ theo quy tắc bình thường.

**Không thêm `-k`/`--insecure` chỉ để vượt lỗi TLS** trong quá trình điều tra production: làm vậy loại bỏ một trong những kiểm tra quan trọng về đúng đích.

### 13.3. HTTP status khác lỗi TCP

| Kết quả | Chặng đã đi qua | Gợi ý |
| --- | --- | --- |
| `Could not resolve host` | Chưa xác định được IP | DNS/client configuration |
| `Connection refused` | TCP chưa tạo được kết nối ở đích | Sai port, không có listener, chủ động reject |
| `Connection timed out` | Chưa có kết nối hoàn chỉnh/không có phản hồi kịp thời | Route/firewall/NAT/đích không phản hồi |
| HTTP `404` với request ID từ API | Đã qua proxy, handler trả không tìm thấy route | Sai path/method/routing ứng dụng |
| HTTP `502` từ Nginx | Đã đến reverse proxy, upstream không phục vụ response hợp lệ | Bind address, DNS stale, port, backend crash |
| HTTP `504` từ Nginx | Proxy chờ upstream quá thời hạn theo cấu hình | Backend chậm, kết nối không hoàn tất, timeout |
| HTTP `200` nhưng sai dữ liệu | Có một backend xử lý thành công về giao thức | Sai service/version/route, proxy hoặc cache |

Phân loại dựa trên **header, log và request ID của cùng thời điểm**. Không coi HTTP 200 là bằng chứng chắc chắn request đến **đúng phiên bản tiến trình** cho đến khi đối chiếu identity/digest/hostname/PID.

## 14. Linux host: NAT/firewall và những giới hạn của `ss`/`tcpdump`

Trên Docker Engine Linux dùng bridge, port publishing có thể được hiện thực bằng **firewall/NAT rules** (iptables hoặc nftables, tùy backend) và trong một số cấu hình có **userland-proxy**. Một số lớp mạng bổ sung có thể xuất hiện khi dùng Docker Desktop.

### 14.1. `ss -lntp` trên host không phải chân lý duy nhất

```bash
# Chạy trên Linux host nếu có iproute2:
ss -lnt
ss -lntp
```

Bạn **có thể** thấy listener hoặc `docker-proxy` cho host port 18080 nếu cấu hình sử dụng userland proxy. Nhưng khi forwarding được thực hiện qua NAT/firewall, **không nhất thiết có một process nhận TCP host port theo cách `ss` hiển thị**. Vì vậy:

- `docker compose port`/`docker port` và `docker inspect .NetworkSettings.Ports` mô tả ý định/thiết lập publish.
- `curl` và logs cung cấp bằng chứng request thực sự đi qua.
- `ss` có ích khi xác định host process chiếm port hoặc socket đang nghe, nhưng **không đủ** để khẳng định Docker không publish.

### 14.2. Xem firewall/NAT chỉ khi được phép

Trên một số Linux host:

```bash
# Chỉ đọc; cần quyền quản trị và tool hiện diện:
sudo iptables -t nat -S
sudo nft list ruleset
```

Các lệnh có thể khác tùy backend và policy. **Không chỉnh sửa trực tiếp các chain do Docker quản lý** để “sửa nhanh” lỗi routing: Docker có thể tạo lại rule, và thay đổi sai có thể mở cổng ngoài ý muốn hoặc làm hỏng networking của những container khác.

### 14.3. Packet capture là bước cuối, không phải bước đầu

Trên Linux host có `tcpdump` và được cho phép:

```bash
# Chỉ chạy trong lab hoặc khi đã được duyệt về bảo mật/riêng tư:
sudo tcpdump -ni any 'tcp port 18080 or tcp port 8000'
```

Trên host/VM, vị trí capture quyết định bạn nhìn thấy packet ở chặng nào; với NAT, source/destination có thể được viết lại. Trên Docker Desktop, capture ở host Windows/macOS **không mặc định nhìn thấy lưu lượng bridge trong Linux VM**. Packet có thể chứa dữ liệu nhạy cảm; hạn chế thời gian, filter, quyền truy cập và retention theo quy định.

**Không kết luận không có traffic chỉ vì một interface capture không thấy gói tin.** Đã bật capture đúng namespace/interface hay chưa cũng là một giả thuyết phải kiểm chứng.

### 14.4. Có thể quan sát network namespace bằng `nsenter`

Trên **Linux daemon host**, với quyền quản trị và công cụ phù hợp:

```bash
# HOST_PID là giá trị đã kiểm tra từ docker inspect .State.Pid.
# Chỉ ví dụ cách vào network namespace để xem socket/route:
sudo nsenter -t HOST_PID -n ss -lnt
```

`-n` chỉ vào **network namespace**. Muốn ánh xạ socket đến PID qua `ss -p`, còn phải xét quyền và PID namespace/procfs; **không chắc `nsenter -n` là đủ**. Trên Docker Desktop, không dùng PID của Linux VM như một PID của Windows host.

## 15. Một request ID có ý nghĩa gì khi có nhiều proxy/worker?

Trong lab, Nginx tạo `$request_id` và chuyển xuống Python qua `X-Request-ID`. Ở production, có thể có CDN, load balancer, API gateway, Nginx và nhiều ứng dụng:

```mermaid
flowchart LR
    USER["Client"] --> CDN["CDN / LB"]
    CDN --> EDGE["Ingress / Nginx"]
    EDGE --> SVC["Service A"]
    SVC --> DEP["Service B / DB"]
    NOTE["Correlation / trace IDs"] -.-> EDGE
    NOTE -.-> SVC
    NOTE -.-> DEP
```

Một ID chỉ có ích khi các thành phần **ghi và chuyển tiếp nhất quán**:

- Log timestamp, service, container/pod identity, request ID, path/method và status.
- Ghi **upstream_addr/upstream_status** ở reverse proxy.
- Ghi PID/worker identity hoặc span/trace ID ở ứng dụng khi cần.
- Giữ log ở định dạng có thể tìm kiếm và **không ghi password, token, cookie phiên hoặc dữ liệu nhạy cảm** vào log chỉ để truy vết.
- Với distributed tracing, sử dụng chuẩn như **W3C Trace Context** (`traceparent`) và instrumentation phù hợp, không tự coi một `X-Request-ID` là full distributed trace.

**Không tin vô điều kiện request ID do client gửi.** Edge proxy nên xác thực/chuẩn hóa hoặc tự sinh ID trước khi dùng nó cho các quyết định nhạy cảm. Trong lab, Nginx tạo ID riêng cho request vào; Python chỉ **ghi lại** ID đó, không dùng nó làm bằng chứng quyền truy cập.

### HTTP 200 nhưng sai tiến trình

Một sự cố deployment phổ biến là cả `api-v1` và `api-v2` đều trả HTTP 200, nhưng user nhận phản hồi từ v1. Để truy tới đúng process cần tối thiểu:

1. ID của request và thời điểm nhận.
2. `upstream_addr` của proxy đối với request đó.
3. Network endpoint → container ID của backend.
4. Image digest/version hoặc deployment revision của container.
5. PID/worker và handler log có cùng request ID.

Chỉ nhìn `docker ps` thấy container v2 “Up” **không chứng minh** proxy đang gửi request tới v2.

## 16. Bảng lỗi thường gặp theo điểm dừng

| Triệu chứng | Chặng đáng nghi | Phép kiểm tra không phá hủy | Hướng khắc phục |
| --- | --- | --- | --- |
| `curl: Could not resolve host` | DNS ở máy khách | `curl -v`, lookup hostname, VPN DNS | Sửa resolver/hostname, không đổi Docker port bừa |
| `curl: Connection refused` tới `127.0.0.1:18080` | Host port/mapping/listener | `docker compose port edge 80`, `inspect Ports`, container status | Sửa publish và target port, xác nhận host port rảnh |
| Connection timeout từ máy ngoài LAN | Firewall/host bind address/route | Xem `ports` và firewall, test từ host trước | Chỉ publish ra interface cần thiết khi được phép |
| Container `Up` nhưng không có HTTP | App không listen đúng port, crash worker hoặc startup chưa sẵn sàng | App logs, bind address, healthcheck, socket | Sửa listener/health/startup |
| Nginx trả `502`, Python healthcheck healthy | Python chỉ bind `127.0.0.1` hoặc upstream sai | Gọi từ `api` loopback rồi từ `edge` đến `api:8000` | Bind `0.0.0.0` trong container và kiểm tra upstream |
| Nginx trả `502` sau recreate API | Nginx giữ kết quả DNS upstream cũ | So sánh `upstream_addr` với IP endpoint mới | Reload/restart proxy hoặc cấu hình dynamic resolver đúng |
| Nginx trả `504` | Timeout upstream | Proxy access/error logs, app latency, request ID | Tối ưu app, timeout có kiểm soát |
| Nginx trả `404` mà app log có cùng ID | Route/app handler | Đối chiếu `path` và handler ở response/log | Sửa route/path/method |
| Nginx trả `404` nhưng app không thấy ID | Proxy routing / local static handler | Proxy config và access log | Sửa `location`/`proxy_pass` |
| Host gửi đúng port nhưng tới sai service | Nhầm Compose project/daemon/context hoặc process khác chiếm port | `docker context show`, `docker compose port`, inspect | Chọn đúng daemon/project/container |
| `docker ps` chỉ ghi `8000/tcp` | `EXPOSE` nhưng không publish | `docker port API_ID` | Publish khi thực sự cần từ host |
| `curl localhost` trong Nginx không tới Python | Sai namespace | Test `http://api:8000` | Dùng service DNS thay vì loopback |
| DNS `api` không resolve từ edge | Hai container không cùng network / service không chạy | `inspect Networks`, `docker network inspect` | Kết nối chung user-defined network |
| `docker exec ... print(os.getpid())` khác PID trong app log | `exec` tạo process mới | `docker top`, `/proc`, PID từ handler | Đọc PID của process đang xử lý, không PID test tool |
| Host `ss` không thấy `docker-proxy` | NAT-only implementation | Docker mapping + request logs | Không mặc định xem đó là lỗi |
| App trả 200 nhưng phản hồi sai phiên bản | Routing cũ/load balancing/cache | Request ID + upstream IP + image revision | Cập nhật routing/deployment và kiểm thử đúng instance |
| HTTPS lỗi certificate dù HTTP vào được | TLS/SNI/trust chain | `curl -v`, hostname, cert chain | Sửa cấu hình TLS, không dùng `-k` làm giải pháp |
| Truy cập port qua Docker Desktop không giống Linux | VM forwarding khác daemon host native | `docker compose port`, Desktop network, host request | Dùng published port, không cố dựa IP container |

### Phân biệt nơi có log và nơi không có log

| Có bằng chứng gì? | Khả năng |
| --- | --- |
| Client lỗi trước DNS, không có log edge | Chưa có kết nối tới host target |
| Mapping Docker đúng nhưng không có access log edge | Sai target port/firewall, process không nghe, sai thời điểm, hoặc traffic tới daemon khác |
| Edge có access log 502, app không có request ID | Proxy đã nhận nhưng upstream chưa xử lý/không phản hồi |
| Edge status 200 và app có ID/PID tương ứng | Request đã tới handler backend và có phản hồi |
| App có ID nhưng edge trả 504 | Backend xử lý/logged nhưng proxy chưa nhận được đáp ứng kịp thời |

Không chứng minh một “lỗi không xảy ra” chỉ bằng việc không thấy log: có thể log bị lọc, buffer, mất, sai container, sai timezone, hoặc bạn đang xem 50 dòng cuối nhưng request cũ hơn. Hãy dùng **mốc thời gian và ID** cùng cấu hình log thực tế.

## 17. Đối chiếu Docker Compose, Docker Desktop và production

### Docker Compose trên Linux host

Với user-defined bridge:

- Client trên Linux host đi tới published port.
- Docker xử lý publish qua cơ chế firewall/NAT/userland proxy tùy cấu hình.
- Container edge có IP riêng và listener port 80.
- `edge` gọi `api:8000` trực tiếp qua Docker network, **không cần host port** của API.

### Docker Desktop trên Windows/macOS

Container Linux nằm trong VM/backend; published port được Desktop chuyển từ host vào môi trường container. Vì vậy:

- Dùng `127.0.0.1:18080` trên laptop để kiểm thử khi port được publish đúng.
- Không giả định `curl http://<container-ip>:80` từ Windows/macOS sẽ hoạt động.
- `docker inspect .State.Pid` và bridge interfaces thuộc backend Linux, không phải process/interface native tương ứng của host.
- VPN, proxy và DNS của Desktop có thể tạo thêm một chặng lỗi. Kiểm tra Docker Desktop settings/diagnostics khi request qua host khác request từ container.

### Reverse proxy/load balancer production

Trong production, client có thể gọi:

```text
Client -> Internet/LAN -> firewall -> load balancer -> TLS proxy
       -> host/ingress -> Docker/Kubernetes network -> service -> worker PID
```

Muốn truy đúng tiến trình, phải ghi lại **chặng thực tế đã đi**, không suy luận rằng mỗi request qua một Docker host port. Với Kubernetes, cần đối chiếu Ingress/Gateway, Service endpoints, Pod/container identity và app traces; với Swarm, còn có routing mesh/overlay. Bài lab Docker Compose là nền tảng để hình thành cách điều tra, **không thay thế** sơ đồ hạ tầng sản xuất.

### Khi nào cần dùng `--network host`?

Host network mode có mô hình khác: container chia sẻ network namespace của host và `-p` không hoạt động như bridge publishing thông thường. Nó **không phải cách sửa nhanh một port mapping sai hoặc app chỉ bind loopback**. Chỉ sử dụng khi đã đánh giá yêu cầu và rủi ro, đối chiếu phiên bản/nền tảng hỗ trợ.

## 18. Checklist truy vết request từ ngoài vào trong

Khi nhận ticket “không truy cập được ứng dụng Docker”, thực hiện theo thứ tự:

1. **Ghi đúng request:** timestamp, method, URL, hostname/IP, cổng, protocol và request ID nếu có; không ghi token.
2. **Test từ máy khách:** `curl -v` để phân biệt DNS/TCP/TLS/HTTP.
3. **Kiểm tra Docker context:** tránh truy nhầm daemon.
4. **Tìm published port:** `docker compose port`, `docker port`, `docker ps` và `inspect Ports`.
5. **Đối chiếu target port:** Nginx/app có **listen đúng cổng bên trong container** không?
6. **Xem container state/health:** `docker compose ps` và `docker inspect .State`.
7. **Xem reverse proxy logs:** request ID, status, upstream addr/status/time.
8. **Xác minh network membership:** edge và api chung mạng, service DNS đúng.
9. **Probe từ container proxy:** `wget/curl http://api:8000` trong cùng network.
10. **Kiểm tra bind address:** `0.0.0.0` vs `127.0.0.1` trong API namespace.
11. **Xác định worker PID:** response/log của handler, `docker top`, `/proc`; phân biệt PID namespace.
12. **Đối chiếu response với log:** ID khớp xuyên các chặng, cùng timestamp/status/path.
13. **Xem backend version:** image digest và revision, nhất là khi trả đúng HTTP 200 nhưng sai nội dung.
14. **Chỉ khi cần, điều tra hệ thống:** route, firewall/NAT, `ss`, packet capture với quyền và bảo mật phù hợp.
15. **Khắc phục nhỏ nhất rồi thử lại toàn đường:** tránh restart daemon, mở toàn bộ firewall hoặc cấp `--privileged` không cần thiết.

### Dọn tài nguyên lab

Sau khi hoàn thành các bài lab và khôi phục nội dung `compose.yaml` bình thường:

```bash
# Chạy trong thư mục ps010-trace-lab và kiểm tra đúng Compose project.
docker compose ps
docker compose down
```

Lệnh `down` xóa container/network do project tạo; **không xóa mã nguồn/config trên host**. Lab này không yêu cầu named volume hay database. Không dùng `docker system prune` hoặc xóa hàng loạt container/network trên máy dùng chung.

## 19. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Một client gọi `127.0.0.1:18080` trong lab. Hãy liệt kê theo thứ tự tất cả cổng và tiến trình chính mà request đi qua.

**Câu 2.** Vì sao `EXPOSE 8000` trong Dockerfile của Python không tạo host port 8000?

**Câu 3.** Tại sao edge gọi `http://api:8000` thay vì `http://127.0.0.1:18080`?

**Câu 4.** Request trả HTTP 200 và header `X-Trace-Hop: edge`. Có đủ bằng chứng để nói Python PID cụ thể đã xử lý request chưa? Cần bổ sung gì?

**Câu 5.** Trong log Nginx có `rid=abc`, `upstream_addr=172.x.y.z:8000`, `upstream_status=200`. Bạn sẽ nối dữ liệu này với container và handler Python nào?

**Câu 6.** Vì sao `docker compose exec api python -c 'import os; print(os.getpid())'` không trả PID của server?

**Câu 7.** Một container healthcheck `127.0.0.1:8000/healthz` healthy nhưng Nginx trả 502. Tình huống bind address nào giải thích được?

**Câu 8.** Host mapping `127.0.0.1:18080:9999` nhưng Nginx chỉ listen `:80`. Vì sao thường không thấy access log Nginx cho request mới?

**Câu 9.** `ss -lntp` trên host Linux không thấy process `docker-proxy` ở cổng publish. Có thể kết luận Docker chưa publish không?

**Câu 10.** Trên Docker Desktop, vì sao không nên dựa vào IP container hoặc `State.Pid` như thể đó là IP/PID của Windows host?

**Câu 11.** Một request trả HTTP 404. Làm thế nào biết lỗi từ Nginx hay từ handler API?

**Câu 12.** Tại sao `peer_socket` mà Python ghi nhận thường không phải socket client gốc?

**Câu 13.** Tại sao request ID trong log quan trọng khi `api` chạy nhiều worker processes hoặc nhiều replicas?

**Câu 14.** Sau khi recreate `api`, Nginx vẫn gửi đến IP cũ. Nguyên nhân nào và cách sửa phù hợp?

**Câu 15.** Phân biệt DNS error, TCP connection refused, TLS certificate error và HTTP 502 theo chặng lỗi.

**Câu 16.** Người vận hành muốn dùng `--network host` hoặc `--privileged` để sửa lỗi port mapping. Bạn sẽ kiểm tra gì trước?

**Câu 17.** Một API trả HTTP 200 nhưng là phiên bản mã cũ. Bạn cần thu thập những dấu vết nào để tìm đúng container/worker?

**Câu 18.** Tại sao không nên tự động tin `X-Forwarded-For` do một client bất kỳ gửi lên để phân quyền?

### Gợi ý đáp án

1. Client tới host `127.0.0.1:18080` → Docker publish sang `edge:80` (Nginx) → mạng Compose tới `api:8000` → Python handler/PID → phản hồi theo chiều ngược.
2. `EXPOSE` chỉ là metadata; host port cần `ports` hoặc `-p`, và ứng dụng thật sự phải lắng nghe.
3. `api` là service khác trên mạng nội bộ; `127.0.0.1` trong edge là loopback của edge, còn `18080` là host port.
4. Chưa đủ. Cần ID chung, `upstream_addr`, IP container, response/log từ backend chứa PID/handler.
5. Lấy ID `abc`, đối chiếu `request_handled` trong log api, tra `NetworkSettings.Networks` theo IP, so khớp PID và image revision.
6. `docker exec` tạo **process mới**; cần lấy PID từ HTTP handler/log, `docker top` hoặc process tree.
7. Python chỉ bind `127.0.0.1:8000` trong namespace api; từ edge tới IP api thì bị từ chối.
8. Traffic được chuyển tới port `9999` không có listener, nên không tới Nginx trên `80`.
9. Không. Docker có thể dùng NAT/firewall, không phải lúc nào cũng có listener `docker-proxy` nhìn thấy qua `ss`.
10. Docker Desktop dùng Linux VM/backend riêng; ID/route/process của container thuộc backend, không phản ánh trực tiếp host OS.
11. So khớp request ID trong edge access log và api log, `upstream_status` cùng response body/headers.
12. Reverse proxy tạo **kết nối TCP mới** đến API; peer của API là Nginx.
13. ID giúp nối request cụ thể tới worker/replica, không dựa vào trạng thái `Up` của một container.
14. Nginx có thể cache DNS upstream lúc khởi động; restart/reload hoặc cấu hình resolver dynamic phù hợp, rồi kiểm chứng `upstream_addr`.
15. DNS: chưa tìm IP. Refused: TCP không kết nối vào listener. TLS: handshake/cert. 502: proxy đã nhận HTTP nhưng upstream thất bại.
16. Đọc `docker compose port`, `inspect Ports`, bind address của listener, mạng nội bộ và log; không tăng quyền để che lỗi cấu hình.
17. Ghi ID/timestamp, upstream IP, backend container ID, image digest/revision, handler/PID và log ứng dụng.
18. Header có thể bị client giả mạo; chỉ tin dữ liệu do proxy đáng tin cậy chuẩn hóa và có policy bảo mật.

## Tài liệu tham khảo chính thức

- [Docker Docs — Port publishing and mapping](https://docs.docker.com/engine/network/port-publishing/): host IP/port, NAT/PAT, loopback binding và lưu ý bảo mật.
- [Docker Docs — Networking overview](https://docs.docker.com/engine/network/): mạng container, địa chỉ và published ports.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge, service DNS và giao tiếp container.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): firewall backend, NAT và tương tác với host firewall.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): tên service, IP động, container port và host port.
- [Docker Docs — Compose port](https://docs.docker.com/reference/cli/docker/compose/port/): tìm host port của service.
- [Docker Docs — docker port](https://docs.docker.com/reference/cli/docker/container/port/): xem port mapping của container.
- [Docker Docs — docker inspect](https://docs.docker.com/reference/cli/docker/inspect/): metadata network, process và mount của container.
- [Docker Docs — Compose depends_on](https://docs.docker.com/reference/compose-file/services/#depends_on): healthcheck gating và thứ tự start services.
- [Docker Docs — Docker container logs](https://docs.docker.com/reference/cli/docker/container/logs/): đọc stdout/stderr đã được log driver lưu trữ.
- [NGINX — ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html): format access log và log variables.
- [NGINX — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass` và header forwarding.
- [W3C — Trace Context](https://www.w3.org/TR/trace-context/): chuẩn `traceparent` cho tracing xuyên dịch vụ.

**Điểm cần nhớ:** truy đúng tiến trình nhận request cần một **chuỗi chứng cứ**, không chỉ một lệnh `docker ps` hay `curl`. Bắt đầu từ URL và host port, xác nhận Docker publish tới đúng container port, lần theo access log/upstream của proxy, tra network endpoint, rồi **ghép request ID với log và PID của handler**. Khi thiếu kết nối, xác định chặng bị dừng trước khi sửa cấu hình; khi đã có HTTP 200, vẫn kiểm tra **đúng backend, đúng phiên bản và đúng worker**.
