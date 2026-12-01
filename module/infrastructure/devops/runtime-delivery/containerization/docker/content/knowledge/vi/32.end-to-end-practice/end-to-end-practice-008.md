# Tạo hai mạng và kiểm tra giao tiếp theo tên dịch vụ

Một ứng dụng chạy bằng Docker Compose thường có ít nhất hai nhóm lưu lượng: **phía nhận yêu cầu** từ trình duyệt hoặc máy khách và **phía nội bộ** giữa gateway, API, database hoặc worker. Khi tất cả container nằm trên một mạng, việc gọi nhau có vẻ dễ dàng, nhưng rất khó chứng minh service nào **được phép** giao tiếp trực tiếp với service nào. Bài thực hành này tạo **đúng hai mạng Docker do Compose quản lý**, nối từng service vào mạng phù hợp, rồi kiểm tra bằng **tên dịch vụ** chứ không cố định địa chỉ IP của container.

Bài thuộc chương **Thực hành tổng hợp** của mô-đun `DEVOPS_RUNTIME_DELIVERY_CONTAINERIZATION_DOCKER`: vận dụng kiến trúc Docker Engine, image/container, networking, Dockerfile, Compose, kiểm soát cấu hình và xử lý lỗi vận hành. Đề bài trực tiếp là **“Tạo hai mạng và kiểm tra giao tiếp theo tên dịch vụ”**. Mục tiêu không chỉ là chạy được một lệnh `curl`, mà là có **bằng chứng dương tính và âm tính** cho thiết kế kết nối: service được phép gọi nhau theo DNS name trên mạng chung, service khác mạng không tự kết nối trực tiếp, còn gateway có thể chủ động làm cầu nối **ở tầng ứng dụng**.

**Kết quả mong đợi sau bài:**

1. Tạo Compose project với hai networks `front` và `back`, không để services vô tình tham gia mạng `default`.
2. Nối `gateway` vào cả hai mạng, `api` và `back-client` chỉ vào `back`, `front-client` chỉ vào `front`.
3. Dùng `nslookup`/`wget` trong các container để kiểm tra DNS nội bộ `gateway`, `api` và alias `backend-api`.
4. Chứng minh `front-client` gọi được `gateway` theo **service name** nhưng không gọi trực tiếp `api`; `back-client` gọi `api:8000` và `gateway:80`.
5. Quan sát Docker embedded DNS `127.0.0.11`, inspect endpoint IP/network và phân biệt DNS resolution với TCP/HTTP readiness.
6. Recreate API để thấy IP container có thể thay đổi trong khi tên dịch vụ không đổi; xử lý các lỗi thiếu network, bind loopback, sai port, Nginx upstream, DNS cache.
7. Dọn đúng containers/networks đã tạo, không xóa data volumes hoặc tài nguyên của project khác.

> **Phạm vi thao tác:** Chỉ chạy các lệnh tạo/xóa container và networks trên **Docker Engine/lab VM do bạn sở hữu hoặc được phép sử dụng**, không phải host production hay CI runner dùng chung. Bài sử dụng image public để học; môi trường phát hành thực nên pin digests, kiểm soát nguồn image, non-root runtime, resource limits và quyền network. Không cần tắt firewall, thay Docker daemon config, mở Docker API hay dùng `--privileged`.

## 1. Tư duy trước khi gõ lệnh: network membership quyết định tên nào có thể dùng

Docker user-defined bridge network cung cấp khả năng phân giải **tên container/service/alias ở phạm vi mạng đó** thông qua DNS nội bộ của Docker. Với Compose, mỗi service được kết nối vào những networks được khai báo. Khi hai service cùng ở một network, chúng thường có thể gọi nhau bằng **service name** với **container port**, ví dụ `http://api:8000`.

Nếu service A **chỉ** ở `front` và service B **chỉ** ở `back`, A không tự có endpoint DNS/đường mạng tới B theo tên nội bộ Docker. Nhưng nếu một service khác tham gia **cả hai mạng**, nó có thể truy cập cả hai và **proxy dữ liệu** giữa chúng. Đây là thiết kế điển hình của gateway hoặc reverse proxy.

### 1.1. Mô hình thực hành

```mermaid
flowchart LR
    H["Host browser / curl<br/>127.0.0.1:18088"] --> G
    subgraph F["Mạng front (bridge)"]
        FC["front-client<br/>Alpine test shell"]
        G["gateway<br/>Nginx :80"]
    end
    subgraph B["Mạng back (bridge, internal)"]
        API["api<br/>Python :8000<br/>alias: backend-api"]
        BC["back-client<br/>Alpine test shell"]
    end
    G -->|HTTP proxy tới api:8000| API
    FC -->|HTTP gateway:80| G
    BC -->|HTTP api:8000| API
    BC -->|HTTP gateway:80| G
    FC -. "Không có kết nối trực tiếp" .-> API
```

**Quan trọng:** hộp `gateway` trong sơ đồ là **một container duy nhất tham gia hai networks**, không phải hai gateway khác nhau. Không có route trực tiếp từ `front-client` sang `api` được tạo bởi Docker Compose. **Nginx của gateway chủ động nhận HTTP request ở front và mở kết nối HTTP mới sang API ở back**, theo chính sách proxy.

### 1.2. Bảng kết nối mong đợi

| Nguồn | Đích | Có network chung? | Kỳ vọng |
| --- | --- | --- | --- |
| `front-client` | `gateway:80` | Có: `front` | DNS phân giải và HTTP qua proxy thành công |
| `front-client` | `api:8000` | Không | Không truy cập trực tiếp bằng service DNS/network |
| `front-client` | `backend-api:8000` | Không | Alias không tồn tại trong phạm vi `front` |
| `back-client` | `api:8000` | Có: `back` | DNS phân giải và HTTP API thành công |
| `back-client` | `backend-api:8000` | Có: `back` | Alias trỏ tới API và HTTP thành công |
| `back-client` | `gateway:80` | Có: `back` | Gọi Nginx gateway thành công |
| `api` | `front-client` | Không | Không có đường giao tiếp mặc định qua service DNS |
| Host | `127.0.0.1:18088` | Host published loopback | HTTP tới gateway thành công |
| Host | `api:8000` | Không thuộc Compose DNS | Không tự phân giải service name như container |

Hàng cuối dễ bị hiểu sai: **`api` là DNS name nội bộ của mạng Docker, không phải một public hostname trên máy host**. Nếu trong LAN tình cờ có một máy tên `api`, đó là hệ thống DNS khác, không phải Docker embedded DNS của bài.

### 1.3. Ba loại “tên” cần phân biệt

| Tên | Ví dụ | Ai sử dụng? | Tính ổn định |
| --- | --- | --- | --- |
| **Service name** | `api`, `gateway` | Các containers có network chung | Ổn định qua recreate theo Compose project |
| **Network alias** | `backend-api` | Containers trên network có alias đó | Có phạm vi theo từng network |
| **Container IP** | `172.x.y.z` | Docker network endpoint | Có thể đổi khi recreate/reconnect |

Đừng hard-code IP `172.x.y.z` trong application config hoặc Nginx upstream nếu có thể dùng service name. **IP là thuộc tính của endpoint hiện tại, không phải contract lâu dài của service**. Compose service name cũng có scope: nếu nhiều services/containers chia sẻ cùng một alias, kết quả resolve có thể không xác định đúng target mong muốn.

## 2. DNS name, container port và published port là ba khái niệm khác nhau

Mỗi network có cơ chế kết nối giữa các endpoints. Trên **user-defined networks**, Docker embedded DNS thường lắng nghe ở `127.0.0.11` **bên trong network namespace của container**. Tên service được Docker đăng ký theo endpoints/network; Docker tự động cấp IP cho container khi nối vào mạng.

### 2.1. Lấy đúng cổng theo từng bối cảnh

Trong lab:

- Python API lắng nghe **`0.0.0.0:8000` bên trong container**.
- Nginx gateway lắng nghe **`0.0.0.0:80` bên trong container**.
- Host publish **`127.0.0.1:18088 → gateway:80`**.
- Container `front-client` dùng `http://gateway:80`, **không phải** `http://gateway:18088`.
- Container `back-client` dùng `http://api:8000`, **không phải** một host published port.

```text
Host:            127.0.0.1:18088
                       |
                 Docker port publish
                       |
front network:     gateway:80
                       |
                 Nginx proxy_pass
                       |
back network:        api:8000
```

**`EXPOSE 8000` trong Dockerfile chỉ là metadata**, không tự mở host port. **`ports:`** mới yêu cầu Docker publish container port lên host. Tách hai cơ chế này để backend không vô tình exposed.

### 2.2. Vì sao API phải bind `0.0.0.0`?

Nếu Python server chỉ bind `127.0.0.1:8000` **bên trong container api**, loopback đó chỉ dùng được từ **chính container api**. Gateway ở container khác sẽ gặp `Connection refused` hoặc lỗi proxy (thường HTTP 502), dù hai containers cùng `back` network. Bind `0.0.0.0` cho phép API nhận kết nối trên interface mạng của container; việc **không publish host port** và chỉ nối vào `back` vẫn giới hạn đường đi trong lab.

### 2.3. `internal: true` có ý nghĩa gì?

Network `back` được khai báo `internal: true` nhằm hạn chế khả năng kết nối ra ngoài của các containers **chỉ nằm trên back**. Đây là một lớp thu hẹp **external connectivity** của network, không biến Docker network thành một firewall không thể vượt qua. `gateway` nằm cả `front` lẫn `back` nên vẫn có interface `front`, và nếu ứng dụng proxy cố tình nhận/forward lưu lượng thì traffic vẫn có thể đi **theo gateway**. Docker privileged host/rootful API, host firewall, kernel/runtime và chính sách nội bộ vẫn là các tầng tin cậy riêng.

**Không dùng một lần `wget` thất bại tới Internet làm bằng chứng “network bảo mật tuyệt đối”**: Internet/host proxy/DNS/firewall của môi trường có thể gây thất bại ngay cả khi `internal` chưa bật. Ta sẽ dùng **network membership, DNS tests và TCP/HTTP tests**, đối chiếu thay vì suy từ một phép thử.

## 3. Chuẩn bị lab và kiểm tra quyền sở hữu

### 3.1. Điều kiện

- Docker Engine chạy **Linux containers**; Docker Compose CLI v2 với lệnh `docker compose`.
- Có thể pull `nginx:stable-alpine`, `python:3.13-alpine`, `alpine:3.23` và build Dockerfile.
- Shell Bash/WSL/Linux/macOS cho các ví dụ. PowerShell/Windows CMD cần điều chỉnh quoting/loop; Docker Desktop Windows dùng Linux backend.
- Host port **`127.0.0.1:18088`** chưa bị ứng dụng khác sử dụng.
- CPU/RAM đủ cho Nginx, Python API và hai test containers nhỏ.
- Không có Compose project tên `e2e008-netlab` do người khác sử dụng trong Docker context đã chọn.

**Không dùng** `docker compose down -v`, `docker system prune` hoặc `docker network prune` để giải phóng chỗ cho lab. Nếu port/project name đã tồn tại, chọn một tên/port khác và thay **nhất quán** trước khi chạy.

### 3.2. Xác minh Docker context

```bash
docker context show
docker version
docker compose version
docker info --format 'name={{.Name}} server={{.ServerVersion}}'
```

Nếu CLI đang trỏ remote Docker Engine hoặc runner production, **không tiếp tục lab**. `docker context show` chỉ là một dấu hiệu; `DOCKER_HOST`/`DOCKER_CONTEXT` hoặc flags có thể override endpoint. Kiểm tra Docker identity thực và xin quyền nếu cần.

### 3.3. Kiểm tra project resource names dự kiến

```bash
# Lệnh chỉ đọc, kiểm tra tên tài nguyên được Compose tạo.
docker network inspect e2e008-netlab_front
docker network inspect e2e008-netlab_back
docker ps -a --filter label=com.docker.compose.project=e2e008-netlab
```

Nếu network không tồn tại, đó là kết quả mong đợi trước lab. Nếu đã có resources dùng tên trên, **không tự xóa/overwrite**. Đổi `name:` trong Compose và làm lại preflight, hoặc dừng để làm rõ ownership.

### 3.4. Cấu trúc thư mục

```text
e2e008-two-networks-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   └── server.py
└── nginx/
    └── default.conf
```

```bash
mkdir -p e2e008-two-networks-lab/api e2e008-two-networks-lab/nginx
cd e2e008-two-networks-lab
pwd
```

Tất cả file trong cấu trúc này là **ví dụ bạn tự tạo trong workspace lab**; worker không ghi những files đó vào project học tập trong repository hiện tại. Người học tạo chúng trên Docker Engine thử nghiệm khi được phép.

## 4. Tạo API Python trả thông tin service và request

API không cần database thật hay thư viện bên ngoài. Nó trả JSON để bạn biết **đúng tiến trình** nào đã phục vụ request từ gateway. Việc chỉ dùng Python standard library giúp giảm biến số khi debug network.

### 4.1. File `api/server.py`

```python
import json
import os
import socket
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


APP_NAME = "api"
INSTANCE_ID = uuid.uuid4().hex
STARTED_AT = time.time()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path not in ("/", "/healthz", "/whoami"):
            self.send_json(404, {"error": "not found", "path": path})
            return

        if path == "/healthz":
            self.send_json(200, {"ok": True, "service": APP_NAME})
            return

        self.send_json(
            200,
            {
                "service": APP_NAME,
                "instance_id": INSTANCE_ID,
                "started_at": STARTED_AT,
                "hostname": socket.gethostname(),
                "pid": os.getpid(),
                "path": path,
                "client_ip": self.client_address[0],
                "host_header": self.headers.get("Host", ""),
                "x_forwarded_for": self.headers.get("X-Forwarded-For", ""),
                "x_request_id": self.headers.get("X-Request-ID", ""),
            },
        )

    def send_json(self, status, obj):
        data = (json.dumps(obj, sort_keys=True) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        request_id = self.headers.get("X-Request-ID", "-")
        print(
            f"client={self.client_address[0]} "
            f"request_id={request_id} "
            f"message={fmt % args}",
            flush=True,
        )


if __name__ == "__main__":
    print(
        f"service={APP_NAME} instance_id={INSTANCE_ID} "
        f"hostname={socket.gethostname()} listen=0.0.0.0:8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Giải thích các trường:**

- `service=api` xác định ứng dụng đích; không phải tên container do người dùng đặt.
- `instance_id` được tạo **một lần khi process bắt đầu**. Nếu recreate API, giá trị thường đổi; điều này giúp chứng minh đã có process mới.
- `hostname` thường tương ứng hostname của container và có thể thay khi container recreation.
- `pid` là PID trong container process namespace; không nhất thiết bằng host PID.
- `client_ip` ở API có thể là IP của gateway trên `back` khi request đến qua Nginx, còn truy cập trực tiếp từ `back-client` sẽ có IP của client đó.
- `host_header` và `x_forwarded_for` giúp phân biệt request đi qua proxy với request trực tiếp.
- `x_request_id` là header được gateway thêm vào để đối chiếu logs. Trong lab, direct requests không tự có ID này.

**Không coi dữ liệu `X-Forwarded-For` là danh tính client đáng tin** nếu gateway chưa kiểm tra nguồn và chính sách trusted proxy. HTTP headers có thể bị client giả mạo. Lab chỉ dùng chúng để quan sát đường đi.

### 4.2. File `api/Dockerfile`

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-alpine

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
COPY server.py /app/server.py

# Dùng UID/GID số không đặc quyền để chỉ đọc và chạy script.
USER 65532:65532
EXPOSE 8000
CMD ["python", "-u", "/app/server.py"]
```

`EXPOSE 8000` chỉ thông báo container dự kiến lắng nghe cổng 8000. **Không có `ports:` cho service api**, nên bài không publish API trực tiếp ra host. Dockerfile dùng tag public để lab dễ tái tạo; production nên pin digest đã kiểm chứng, scan image và kiểm soát base-image updates.

### 4.3. API không tự tham gia hai networks

Sau khi Compose tạo container, Python API sẽ chỉ nằm trên `back`. Nginx gateway sẽ tự tìm `api` bằng DNS trên mạng chung. Không cần thêm `/etc/hosts`, không cần đặt `container_name` và không cần IP tĩnh.

## 5. Tạo Nginx gateway truy cập backend bằng tên service

### 5.1. File `nginx/default.conf`

```nginx
# File default.conf được Nginx image include bên trong "http" context.
log_format e2e008_trace
    'client=$remote_addr method=$request_method uri=$request_uri '
    'status=$status request_id=$request_id '
    'upstream=$upstream_addr upstream_status=$upstream_status';

server {
    listen 80;
    server_name _;

    # Docker embedded DNS trong container dùng user-defined networks.
    resolver 127.0.0.11 ipv6=off valid=10s;

    access_log /dev/stdout e2e008_trace;
    error_log /dev/stderr warn;

    location / {
        # Biến khiến Nginx truy vấn DNS lúc xử lý request;
        # tránh hard-code container IP vào proxy_pass.
        set $backend "api:8000";
        proxy_pass http://$backend;
        proxy_http_version 1.1;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Request-ID $request_id;
        add_header X-Request-ID $request_id always;

        proxy_connect_timeout 3s;
        proxy_read_timeout 10s;
    }
}
```

Nginx service sẽ tham gia **front + back**. Với cấu hình trên:

1. `front-client` gọi `http://gateway/whoami`.
2. Nginx nhận ở port `80` qua `front`.
3. Nginx phân giải hostname `api` qua Docker DNS mà container gateway truy cập được, rồi kết nối `api:8000` qua `back`.
4. Python API trả JSON; Nginx trả lại client.

**Cẩn thận với caching:** nhiều reverse proxies chỉ resolve tên upstream khi startup hoặc cache theo một thời gian. Trong lab ta dùng `resolver 127.0.0.11` và biến `$backend` với `valid=10s` để yêu cầu Nginx tái phân giải theo thời gian, giúp quá trình recreate API có thể được xử lý sau khi cache hết hạn. Điều này **không bảo đảm không có lỗi trong khoảng API restart**, vẫn cần retry/readiness/replicas cho production.

### 5.2. Vì sao không proxy trực tiếp tới IP?

Ví dụ không nên dùng:

```nginx
# Anti-pattern minh họa: IP này là ví dụ, không được bảo đảm tồn tại.
proxy_pass http://172.25.0.7:8000;
```

Sau `docker compose up --force-recreate api`, Docker có thể cấp IP mới. Nginx trỏ IP cũ sẽ lỗi cho tới khi cấu hình được sửa. **Service DNS name** là hợp đồng ổn định hơn trong phạm vi network Compose.

### 5.3. Nginx lắng nghe ở mạng nào?

`listen 80` có nghĩa Nginx lắng nghe port 80 của container (thường trên các interfaces phù hợp). Việc container tham gia **hai networks** khiến cả clients trên `front` và `back` có thể gọi `gateway:80`. Nginx không tự tạo quy tắc “chỉ front mới được kết nối”; nếu yêu cầu nghiêm ngặt, thêm authentication/authorization, chính sách network/firewall và có thể tách ingress service theo architecture.

## 6. File Compose tạo đúng hai networks

### 6.1. File `compose.yaml`

```yaml
name: e2e008-netlab

services:
  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    image: e2e008-api:lab
    expose:
      - "8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 8
      start_period: 3s
    networks:
      back:
        aliases:
          - backend-api

  gateway:
    image: nginx:stable-alpine
    depends_on:
      api:
        condition: service_healthy
    ports:
      - "127.0.0.1:18088:80"
    volumes:
      - ./nginx/default.conf:/etc/nginx/conf.d/default.conf:ro
    networks:
      - front
      - back

  front-client:
    image: alpine:3.23
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    networks:
      - front

  back-client:
    image: alpine:3.23
    command: ["sh", "-c", "while :; do sleep 3600; done"]
    networks:
      - back

networks:
  front:
    driver: bridge
  back:
    driver: bridge
    internal: true
```

### 6.2. Giải thích từng service

| Service | Image | Networks | Vai trò | Published port |
| --- | --- | --- | --- | --- |
| `api` | Build từ `python:3.13-alpine` | `back` | Backend HTTP `:8000` | **Không có** |
| `gateway` | `nginx:stable-alpine` | `front` và `back` | Reverse proxy nhận `:80` | **Chỉ loopback host `18088`** |
| `front-client` | `alpine:3.23` | `front` | Máy khách giả lập phía trước | Không |
| `back-client` | `alpine:3.23` | `back` | Máy khách giả lập phía backend | Không |

### 6.3. Giải thích phần `networks:`

Compose khai báo **hai network objects** là `front` và `back`. Khi không có thuộc tính `name` cho từng network, Compose tự dùng project scope — trong bài thường là `e2e008-netlab_front` và `e2e008-netlab_back`. Việc để Compose đặt tên giúp tránh đụng networks cùng tên của project khác trên cùng Docker Engine.

**Mỗi service đều có `networks:` tường minh**, nên Compose không cần tự tạo/attach thêm `default` network cho services. Nếu bạn bỏ `networks:` của một service, Compose có thể attach nó vào mạng `default` của project, khiến topology khác sơ đồ và các phép thử phân giải tên thay đổi.

`backend-api` là **network alias của service `api` chỉ trên `back`**. `front-client` không được hưởng alias đó; gateway/back-client có thể dùng `api` hoặc `backend-api` khi resolve. Alias không phải domain public và không phải credential/ACL.

`internal: true` của `back` giới hạn external connectivity của backend-only containers theo network semantics của Docker. **Nó không chặn traffic nội bộ giữa gateway và api trên back**; đúng như ta cần cho reverse proxy. Gateway có hai interfaces nên đừng tự coi network này là air-gap độc lập.

### 6.4. Vì sao không cần `container_name` hoặc static IP?

Compose project có thể recreate services; container names/IDs/IP có thể đổi, nhưng service key `api` vẫn có nghĩa trong networks được attach. Đặt `container_name` làm khó scale/multiple replicas và tăng xung đột khi có nhiều project. Static IPv4 chỉ nên dùng khi có yêu cầu hợp lệ và IPAM được thiết kế; demo này chủ ý **không phụ thuộc IP cứng**.

### 6.5. `expose` không phải network firewall

`expose: ["8000"]` là mô tả container port dự kiến dùng cho intra-network communication; nó **không quyết định ai được phép truy cập port** trên cùng Docker network và **không publish host port**. Nếu Python server lắng nghe cổng 9000, việc khai báo `expose: 8000` không làm server chuyển sang 8000. Ngược lại, nếu API lắng nghe 8000 và không có `expose`, container khác cùng network vẫn có thể kết nối.

## 7. Kiểm tra cấu hình trước khi tạo container

Trong thư mục chứa `compose.yaml`, `api/` và `nginx/`:

```bash
docker compose config --quiet
docker compose config --services
docker compose config
```

`docker compose config --quiet` kiểm tra Compose model có thể parse và hợp lệ ở mức cấu hình, **chưa chứng minh image pull/build thành công** hay mạng đã kết nối được. Nếu lệnh lỗi, xử lý YAML indentation, network/service names, path mounts và version Compose trước khi `up`.

### 7.1. Kỳ vọng đúng bốn services

```text
api
gateway
front-client
back-client
```

Thứ tự hiển thị phụ thuộc Compose; điều quan trọng là có **bốn tên này**, và trong phần `networks` của resolved configuration chỉ khai báo `front`/`back` cho lab.

### 7.2. Rà lại membership bằng mắt

```text
api          -> back
gateway      -> front, back
front-client -> front
back-client  -> back

Network front: driver bridge
Network back : driver bridge, internal=true

Published port duy nhất:
gateway : container 80 -> host 127.0.0.1:18088
```

**Nếu thấy `api.ports` hoặc `front-client` được nối thêm `back`**, kết quả âm tính của bài sẽ không còn đúng. Đó là lỗi model, không phải lỗi Docker DNS.

### 7.3. Kiểm tra file Nginx và Python có đúng đường dẫn

```bash
# Chỉ trên thư mục lab, không đọc file ứng dụng khác:
test -f compose.yaml
test -f api/Dockerfile
test -f api/server.py
test -f nginx/default.conf
```

Bind mount đường dẫn sai có thể khiến Docker báo không mount được config Nginx hoặc tạo đường dẫn kiểu directory không mong muốn. Không tùy tiện dùng `chmod 777` hoặc `--privileged` để sửa một lỗi path.

## 8. Khởi chạy Compose project hai mạng

### 8.1. Build API và start services

```bash
# Chỉ trên Docker Engine lab đã kiểm tra ownership:
docker compose up -d --build

docker compose ps
docker compose logs --tail=50 api gateway
```

Compose build API rồi tạo networks, containers và khởi chạy services. `gateway` có `depends_on: api: condition: service_healthy`, nên Compose **đợi API healthy tại thời điểm startup** trước khi khởi động gateway; điều đó **không phải auto-restart gateway khi API về sau unhealthy**.

Nếu API fail healthcheck, đọc `docker compose logs api` và `docker compose ps` trước khi sửa. Một container `Up` chưa chắc ở `healthy`.

### 8.2. Kỳ vọng ở `docker compose ps`

| Service | State mong đợi | Port |
| --- | --- | --- |
| `api` | Running (healthy) | `8000/tcp` nội bộ, không published |
| `gateway` | Running | `127.0.0.1:18088->80/tcp` |
| `front-client` | Running | Không published |
| `back-client` | Running | Không published |

Đừng dựa tuyệt đối vào cách một phiên bản Compose hiển thị cột `PORTS`. Một entry `8000/tcp` **không có mũi tên host mapping** nghĩa là port nội bộ, không phải host port được publish.

### 8.3. Kiểm tra HTTP từ host

```bash
# Chờ gateway thực sự nhận request; startup có thể chưa tức thì.
for n in 1 2 3 4 5; do
  if curl -fsS --max-time 2 http://127.0.0.1:18088/healthz; then
    break
  fi
  sleep 1
done

curl --max-time 5 -i http://127.0.0.1:18088/healthz
curl --max-time 5 -i http://127.0.0.1:18088/whoami
```

Kỳ vọng `HTTP/1.1 200 OK` và body tương ứng:

```json
{
  "service": "api",
  "instance_id": "example-random-value",
  "hostname": "example-container-hostname",
  "pid": 1,
  "path": "/whoami",
  "client_ip": "example-gateway-back-ip",
  "host_header": "127.0.0.1",
  "x_forwarded_for": "example-client-ip",
  "x_request_id": "example-request-id"
}
```

Đây là **output minh họa**, không phải JSON được copy byte-for-byte từ ứng dụng (trường `started_at` không được in trong ví dụ và giá trị thực có thể khác). `pid` trong container có thể là 1 do Python process là CMD, nhưng không cần cố định PID để chứng minh đúng service. Response có `service=api` xác nhận request đã đi qua gateway đến API.

### 8.4. Xác minh gateway được publish, API thì không

```bash
docker compose port gateway 80
docker compose ps api gateway
```

Kỳ vọng `docker compose port gateway 80` trả `127.0.0.1:18088` hoặc mapping tương đương. Lệnh `docker compose port api 8000` nếu thử có thể báo service không publish port — đây là **kết quả mong muốn** theo thiết kế, không phải lỗi cần chữa bằng thêm `ports:`.

**Đừng sửa thành `"8000:8000"` để “dễ test”** nếu mục tiêu là API chỉ được truy cập qua backend network. Lab sẽ dùng `docker compose exec back-client` để kiểm tra trực tiếp API.

## 9. Kiểm tra mạng Docker và endpoint identity

### 9.1. Liệt kê đúng hai networks của project

```bash
docker network ls \
  --filter label=com.docker.compose.project=e2e008-netlab
```

Kỳ vọng có **hai project networks** (tên thường `e2e008-netlab_front` và `e2e008-netlab_back`), driver `bridge`. Những networks có sẵn như `bridge`, `host`, `none` thuộc Docker Engine, **không tính là networks do Compose project này tạo**.

### 9.2. Inspect cấu hình và internal flag

```bash
docker network inspect e2e008-netlab_front \
  --format 'name={{.Name}} driver={{.Driver}} internal={{.Internal}}'

docker network inspect e2e008-netlab_back \
  --format 'name={{.Name}} driver={{.Driver}} internal={{.Internal}}'
```

Kỳ vọng:

```text
front: driver=bridge, internal=false
back : driver=bridge, internal=true
```

Đầu ra thực có prefix `name=...`. Nếu Compose project name được đổi theo preflight, dùng **tên network thực từ `docker network ls`**, không giả định prefix cũ.

### 9.3. Xem mỗi network có những containers nào

```bash
docker network inspect e2e008-netlab_front \
  --format '{{json .Containers}}'

docker network inspect e2e008-netlab_back \
  --format '{{json .Containers}}'
```

Đối chiếu theo container name/ID:

- `front` có `gateway` và `front-client`.
- `back` có `gateway`, `api` và `back-client`.

**Không thấy `api` trong `front` là dấu hiệu đúng cấu hình**, nhưng vẫn cần thử giao tiếp; IP/network topology có thể chịu tác động của override Compose files, manual `docker network connect` hoặc context sai.

### 9.4. Kiểm tra gateway có hai network interfaces

```bash
docker inspect "$(docker compose ps -q gateway)" \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect "$(docker compose ps -q api)" \
  --format '{{json .NetworkSettings.Networks}}'
```

Kết quả JSON của gateway có hai keys network `front`/`back` đã được project-prefix, mỗi endpoint có một `IPAddress`. API chỉ có một entry `back`. **Không lấy IP từ kết quả này dán cố định vào Nginx**; dùng `api` service DNS.

### 9.5. Đọc cấu hình DNS từ container

```bash
docker compose exec front-client cat /etc/resolv.conf
docker compose exec back-client cat /etc/resolv.conf
docker compose exec gateway cat /etc/resolv.conf
```

Trên các Docker user-defined networks, thường thấy `nameserver 127.0.0.11`. Địa chỉ này là **Docker embedded DNS trong container namespace**, không phải daemon DNS server công khai trên host. Nếu file có `search`/`options` khác nhau, không cần sửa theo mẫu; DNS behavior còn tùy daemon/container/resolver configuration.

## 10. Kiểm tra dương tính: các services gọi nhau bằng DNS name

Mọi lệnh dưới đây chạy **bên trong một container được xác định** bằng `docker compose exec`; tên `gateway`/`api` được phân giải theo networks của container đó.

### 10.1. `front-client` phân giải được `gateway`

```bash
docker compose exec front-client nslookup gateway
docker compose exec front-client wget -qO- http://gateway/healthz
docker compose exec front-client wget -qO- http://gateway/whoami
```

**Kỳ vọng:** `nslookup gateway` cho IP endpoint gateway trên `front` (địa chỉ `172...` phụ thuộc Docker IPAM), và `wget` nhận body JSON `service=api`. Đây là phép thử đồng thời của DNS front và HTTP proxy qua gateway.

Lưu ý `front-client` không hề có đường kết nối trực tiếp tới `api`: **gateway đã thực hiện HTTP proxy**. Thành công `wget http://gateway/whoami` không chứng minh `front-client` có thể gọi `api`.

### 10.2. `back-client` phân giải và gọi trực tiếp `api`

```bash
docker compose exec back-client nslookup api
docker compose exec back-client wget -qO- http://api:8000/healthz
docker compose exec back-client wget -qO- http://api:8000/whoami
```

**Kỳ vọng:** service `api` có IP trên `back` và trả JSON thành công. Response `host_header` thường là `api:8000`, `x_request_id` rỗng vì không đi qua Nginx gateway.

### 10.3. `back-client` dùng network alias `backend-api`

```bash
docker compose exec back-client nslookup backend-api
docker compose exec back-client wget -qO- http://backend-api:8000/whoami
```

**Kỳ vọng:** tên `backend-api` cũng phân giải tới API endpoint trên `back` và HTTP thành công. Đó là **alias cho service api**, không phải container khác hoặc một DNS zone bên ngoài.

### 10.4. `back-client` cũng gọi được `gateway`

```bash
docker compose exec back-client nslookup gateway
docker compose exec back-client wget -qO- http://gateway/whoami
```

**Kỳ vọng:** DNS `gateway` trong `back-client` thường cho **IP của gateway trên back**, không nhất thiết giống IP mà `front-client` thấy. Một service có hai network endpoints có thể được nhìn bằng các địa chỉ khác nhau theo phạm vi mạng người hỏi.

### 10.5. Nhìn request path và headers

So sánh hai kết quả:

```bash
# Request qua Nginx proxy:
docker compose exec front-client wget -qO- http://gateway/whoami

# Request trực tiếp tới API:
docker compose exec back-client wget -qO- http://api:8000/whoami
```

Khi qua gateway, thường thấy `x_request_id` có chuỗi do Nginx sinh và `x_forwarded_for` ghi địa chỉ client trước proxy. Khi đi trực tiếp từ `back-client`, các headers proxy thường rỗng. Nhờ đó có thể chứng minh **cùng một API process có hai đường truy cập khác nhau**, thay vì chỉ nhìn HTTP 200.

## 11. Kiểm tra âm tính: mạng không chung thì không gọi API trực tiếp

Đây là bước bắt buộc để chứng minh hai networks thực sự có tác dụng. Nếu chỉ thử thành công ở `gateway`, có thể bạn đã nối **tất cả** services vào một mạng mà không nhận ra.

### 11.1. `front-client` thử phân giải `api`

```bash
docker compose exec front-client nslookup api
```

Trong lab bình thường, Docker DNS của `front-client` **không có endpoint `api` trong mạng `front`**, nên bạn thường nhận lỗi tên không phân giải được. Tùy daemon/upstream DNS, một tên ngắn không thuộc Docker scope **có thể bị forward ra resolver ngoài**, nên không coi một câu trả lời DNS lạ là IP của Docker API. Đối chiếu IP với `docker network inspect` và thử kết nối HTTP.

### 11.2. `front-client` thử kết nối thẳng vào `api:8000`

```bash
# Lệnh này được mong đợi THẤT BẠI; --timeout 2s giới hạn đợi.
docker compose exec front-client sh -c '
  if wget -T 2 -qO- http://api:8000/healthz; then
    echo "UNEXPECTED: front-client reached api directly"
    exit 1
  else
    echo "EXPECTED: direct api access failed from front-client"
  fi
'
```

Kỳ vọng thông điệp `EXPECTED` và không có HTTP success. **Thất bại ở DNS** thường dẫn tới `bad address`/cannot resolve, còn nếu hostname ngoài ý muốn resolve nhưng TCP timeout/refused, phải điều tra thay vì gộp tất cả thành “Docker DNS an toàn”.

**Nếu in `UNEXPECTED`, đừng lập tức xóa network.** Kiểm tra membership thực, Docker context, tên trùng DNS bên ngoài, proxies mà `wget` dùng, và Compose override files. Phép thử này là bằng chứng cho topology **trong môi trường lab**, không phải kiểm thử penetration hoặc ACL hoàn chỉnh.

### 11.3. Alias `backend-api` cũng không có trên `front`

```bash
docker compose exec front-client sh -c '
  if wget -T 2 -qO- http://backend-api:8000/healthz; then
    echo "UNEXPECTED: back-only alias is reachable from front"
    exit 1
  else
    echo "EXPECTED: back-only alias not reachable from front"
  fi
'
```

Đây là bằng chứng **alias có scope theo network**. Không có chuyện alias trên `back` tự động đăng ký lên `front` chỉ vì gateway tham gia cả hai mạng.

### 11.4. `back-client` thử phân giải service chỉ ở `front`

```bash
docker compose exec back-client nslookup front-client
```

Kỳ vọng không nhận được **IP endpoint front-client** từ Docker DNS trên `back`. Tương tự, upstream DNS có thể trả lời một tên ngoài Docker namespace; hãy kiểm tra các endpoints hiện có trước khi kết luận.

### 11.5. Vì sao Nginx vẫn là đường tới API hợp lệ?

`front-client` gọi `http://gateway/whoami` và Nginx trong gateway gọi `http://api:8000/whoami`, hai request khác nhau. Mạng `front` và `back` **vẫn tách endpoints**. Gateway có **hai network attachments và chính sách proxy** cho phép request đi qua ranh giới theo đường đã chọn.

Nếu proxy cho mọi path/hệ thống đích mà không auth/rate limit, gateway cũng có thể thành điểm mở rộng attack surface. **Cách ly network không thay thế bảo vệ ứng dụng tầng HTTP**.

### 11.6. Tổng hợp ma trận pass/fail thực nghiệm

| Phép thử | Kỳ vọng | Diễn giải |
| --- | --- | --- |
| `front-client → gateway:80` | PASS | Có chung front; Nginx lắng nghe 80 |
| `front-client → api:8000` | FAIL | Không có endpoint API trong front |
| `front-client → backend-api:8000` | FAIL | Alias chỉ ở back |
| `back-client → api:8000` | PASS | Có chung back và API bind đúng |
| `back-client → backend-api:8000` | PASS | Alias network-scoped hoạt động |
| `back-client → gateway:80` | PASS | Gateway cũng ở back |
| `host → 127.0.0.1:18088` | PASS | Host publish gateway trên loopback |
| `host → api:8000` | Không phải Docker DNS path | Service name không tự hiện ra ở host resolver |

**PASS/FAIL không phải một thước đo bảo mật tuyệt đối:** quyền Docker daemon/root, host networking, privileged containers hoặc firewall host bị thay đổi có thể tạo các đường khác. Mục tiêu là chứng minh **mô hình Compose đã khai báo**.

## 12. Ghép bằng chứng từ HTTP request ID và logs

### 12.1. Gửi một request qua host và ghi lại header

```bash
curl -i --max-time 5 http://127.0.0.1:18088/whoami
```

Trong response headers, Nginx có thể gửi:

```text
HTTP/1.1 200 OK
X-Request-ID: <nginx-generated-identifier>
Content-Type: application/json; charset=utf-8
```

Body JSON `x_request_id` phải khớp với identifier do gateway gửi cho API trong cùng request, nếu proxy và application đều chạy đúng config.

### 12.2. Đọc access log Nginx và Python logs

```bash
docker compose logs --tail=60 gateway
docker compose logs --tail=60 api
```

Nginx `log_format e2e008_trace` ghi `request_id`, `upstream` và `upstream_status`. API log ghi request ID nhận được. So **cùng request ID** giữa hai logs; nếu gateway ghi `upstream_status=200` và Python log có request tương ứng, ta có bằng chứng request đã đi qua gateway tới API.

**Lưu ý:** Một response `502` với `upstream_status=-` hoặc `502` thường có nghĩa gateway không liên lạc backend; đừng suy DNS lỗi chỉ từ status. Cần thêm logs Nginx error, DNS probe, TCP probe và API listen state.

### 12.3. Vì sao API `client_ip` khác địa chỉ client thật?

Trên API, `client_ip` là IP của **gateway container trên back** khi request được reverse proxy. Original client IP được biểu diễn trong `X-Forwarded-For`, nhưng dữ liệu này do HTTP proxy tạo/truyền và có thể chứa giá trị client tự gửi. Production cần cấu hình **trusted proxies**, sanitize headers và observability có xác thực, không dùng giá trị header tùy ý để thực hiện kiểm soát truy cập.

### 12.4. Tách các lỗi theo tầng

```text
Client không resolve gateway:
  kiểm DNS và network membership của front-client.

Client resolve gateway nhưng TCP :80 fail:
  kiểm Nginx process/listen, firewall và gateway endpoint.

Gateway trả 502, API direct từ back-client vẫn 200:
  kiểm gateway -> api network/DNS/upstream/cache/config.

Gateway trả 502, API direct cũng fail:
  kiểm Python bind :8000, health/logs và API container.

Gateway trả 200 nhưng body sai service:
  kiểm upstream target, proxy route, image/version và aliases.
```

Đừng sửa cả DNS, network và Dockerfile trong một lần. **Mỗi phép thử phải khoanh đúng một tầng**, rồi xác minh lại bằng cả đường dương tính lẫn âm tính.

## 13. Recreate API để quan sát IP thay đổi, tên dịch vụ vẫn ổn định

### 13.1. Ghi lại container ID và IP trước khi recreate

```bash
docker inspect "$(docker compose ps -q api)" \
  --format 'before_id={{.Id}} endpoints={{json .NetworkSettings.Networks}}'

docker compose exec back-client nslookup api
docker compose exec back-client wget -qO- http://api:8000/whoami
```

Ghi lại container ID, IP của API trên `back` và `instance_id` của Python response. Không cần ghi vào file hay dùng IP đó trong cấu hình.

### 13.2. Recreate **chỉ service api** của lab

```bash
# CHỈ trên project e2e008-netlab của bạn:
docker compose up -d --force-recreate --no-deps api

docker compose ps api
docker compose logs --tail=30 api
```

`--force-recreate` yêu cầu tạo lại container API dù image/config chưa đổi. `--no-deps` không chủ động recreate gateway; điều này giúp quan sát gateway **vẫn đang chạy** trong lúc API endpoint thay đổi. **Có thể có vài request 502 trong khoảng API dừng/khởi động**, vì lab có một replica API.

### 13.3. Lặp lại DNS và HTTP khi API healthy

```bash
for n in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  if curl -fsS --max-time 2 http://127.0.0.1:18088/healthz; then
    break
  fi
  sleep 2
done

docker inspect "$(docker compose ps -q api)" \
  --format 'after_id={{.Id}} endpoints={{json .NetworkSettings.Networks}}'

docker compose exec back-client nslookup api
docker compose exec back-client wget -qO- http://api:8000/whoami
docker compose exec front-client wget -qO- http://gateway/whoami
```

**Kỳ vọng:** container ID và `instance_id` thay đổi; **container IP có thể thay đổi hoặc được Docker cấp lại giống cũ**, tùy IPAM/reuse. Quan trọng hơn, `api` và `backend-api` vẫn là tên truy cập hợp lệ trên `back`, không cần sửa IP trong `front-client` hay Nginx config. Nginx có thể đợi tối đa thời gian DNS cache trong cấu hình hoặc cần retry trước khi phục hồi.

### 13.4. Khi tái tạo API mà gateway không phục hồi

```bash
docker compose exec gateway nginx -t
docker compose exec gateway nslookup api
docker compose logs --tail=80 gateway api
docker compose exec back-client wget -qO- http://api:8000/healthz
```

Nếu `back-client` gọi API thành công mà gateway vẫn 502, kiểm tra Nginx resolver, `proxy_pass`, Nginx error logs và DNS cache; không kết luận API không khỏe. Nếu cả hai fail, kiểm tra API process/port/network trước.

**Cảnh báo:** Nếu thay đổi `nginx/default.conf`, việc file bind-mounted được cập nhật không chắc tự reload Nginx config. Trên lab, chỉ khi `nginx -t` hợp lệ mới xem xét `docker compose exec gateway nginx -s reload` hoặc recreate gateway, không dùng các lệnh trên production nếu chưa có maintenance/change plan.

## 14. Lab mở rộng A — Cố ý cắt mạng `back` khỏi gateway rồi khôi phục

**Tùy chọn, chỉ dùng trên project lab disposable.** Mục tiêu là chứng minh gateway cần **cùng network với API** để DNS `api` có ý nghĩa. Không áp dụng khi gateway đang phục vụ traffic thật.

### 14.1. Ghi lại baseline

```bash
docker compose exec front-client wget -qO- http://gateway/healthz
docker compose exec gateway nslookup api
docker network inspect e2e008-netlab_back \
  --format '{{json .Containers}}'
```

Kỳ vọng healthy, gateway và API đều có endpoint trên `back`.

### 14.2. Cố ý sửa đúng membership của gateway

Trong **file `compose.yaml` của lab**, thay:

```yaml
  gateway:
    # ... giữ nguyên image, depends_on, ports, volumes ...
    networks:
      - front
      - back
```

thành:

```yaml
  gateway:
    # ... giữ nguyên image, depends_on, ports, volumes ...
    networks:
      - front
```

**Các đoạn trên chỉ là phần cần so sánh, không phải Compose file hoàn chỉnh.** Giữ nguyên file đầy đủ ở mục 6 và chỉ bỏ dòng membership `- back` của `gateway`; không bỏ network definition `back` vì API và back-client vẫn cần nó.

### 14.3. Kiểm tra và recreate đúng gateway

```bash
docker compose config --quiet

# CHỈ trên project lab và gateway của bạn:
docker compose up -d --force-recreate --no-deps gateway

docker compose exec gateway nslookup api
docker compose exec front-client wget -qO- http://gateway/healthz
docker compose logs --tail=40 gateway
```

Kỳ vọng `gateway` không còn DNS endpoint `api` thuộc `back`; Nginx có thể trả `502 Bad Gateway` vì không resolve/kết nối upstream. `front-client` vẫn resolve được `gateway` trên `front`, nhưng **HTTP proxy tới backend thất bại**. Trong khi đó `back-client` vẫn gọi trực tiếp `api:8000` thành công:

```bash
docker compose exec back-client wget -qO- http://api:8000/healthz
```

Đây là bằng chứng lỗi nằm ở **gateway-back network membership**, không phải API process.

### 14.4. Khôi phục topology ban đầu

Trong `compose.yaml`, thêm lại `- back` dưới `gateway.networks`, sau đó:

```bash
docker compose config --quiet
docker compose up -d --force-recreate --no-deps gateway
docker compose exec gateway nslookup api
docker compose exec front-client wget -qO- http://gateway/healthz
```

Kỳ vọng HTTP 200 trở lại. **Không sửa bằng cách gắn API vào `front`**, vì như thế phá yêu cầu tách backend khỏi front.

## 15. Lab mở rộng B — API chỉ bind loopback bên trong container

**Tùy chọn trên lab riêng**, minh họa một trường hợp đặc biệt: **API healthcheck nội bộ có thể xanh nhưng gateway vẫn 502**.

### 15.1. Thay duy nhất bind address của Python server

Trong `api/server.py`, đổi dòng cuối:

```python
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

thành:

```python
# CHỈ dùng để tạo lỗi trong lab:
ThreadingHTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
```

### 15.2. Build lại API và recreate service

```bash
docker compose up -d --build --force-recreate --no-deps api
docker compose ps api
docker compose logs --tail=30 api gateway

# Probe ở bên trong api thường vẫn thành công:
docker compose exec api python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/healthz',timeout=2).read().decode())"

# Probe từ container KHÁC sẽ không kết nối được:
docker compose exec back-client wget -T 2 -qO- http://api:8000/healthz
curl -i --max-time 3 http://127.0.0.1:18088/healthz
```

**Phân tích:** Compose healthcheck kiểm tra `127.0.0.1:8000` **từ chính container API**, nên có thể báo `healthy`. Nhưng Nginx/back-client kết nối tới **IP của API trên `back`**, không phải loopback bên trong API. Python chỉ listen ở loopback → kết nối bị từ chối hoặc gateway 502.

### 15.3. Sửa đúng gốc

Đổi lại bind `("0.0.0.0", 8000)` trong `api/server.py` và chạy:

```bash
docker compose up -d --build --force-recreate --no-deps api
docker compose exec back-client wget -qO- http://api:8000/healthz
docker compose exec front-client wget -qO- http://gateway/healthz
```

Lần đầu gateway có thể tạm 502 nếu DNS cache giữ endpoint cũ; lặp lại sau khi API healthy và cache hết hạn. **Không giải quyết bằng cách thêm `ports: "8000:8000"` cho API**; host publishing không sửa vấn đề listener chỉ bind loopback trong container.

### 15.4. Bài học về health/readiness

Một healthcheck tốt cần kiểm tra **khả năng phục vụ thực sự**, nhưng healthcheck chạy bên trong container **không kiểm tra được toàn bộ đường client→gateway→API**. Cần thêm external/synthetic probe qua `gateway` và kiểm tra negative tests, nếu không sẽ bỏ sót lỗi kết nối giữa các namespace.

## 16. Các lỗi network thường gặp và cách phân tích

### 16.1. Sai cổng khi gọi từ một container

Sai:

```bash
# 18088 là HOST port, không phải container port của gateway.
docker compose exec front-client wget -T 2 -qO- http://gateway:18088/healthz
```

Đúng:

```bash
docker compose exec front-client wget -qO- http://gateway:80/healthz
```

`127.0.0.1:18088` chỉ dùng từ host (theo mapping lab), còn container giao tiếp service-to-service bằng **service name và container port**.

### 16.2. Dùng `localhost` sai namespace

Trong `front-client`:

```bash
docker compose exec front-client sh -c 'wget -T 2 -qO- http://127.0.0.1:80/healthz'
```

Địa chỉ loopback ở đây thuộc **front-client**, không phải Nginx gateway hoặc Docker host. Nếu lệnh fail, điều đó là hợp lý; dùng `http://gateway:80` mới đúng.

### 16.3. Truy cập tên service từ host không resolve

```bash
# Dùng DNS host; không trông đợi Docker Compose service DNS:
curl --max-time 3 http://api:8000/healthz
```

Host không mặc định tham gia Docker network-scoped DNS. **Không sửa host /etc/hosts bằng IP container** để qua lab; nó sẽ stale sau recreate. Dùng `127.0.0.1:18088` để test ingress hoặc `docker compose exec back-client` để test backend nội bộ.

### 16.4. Nginx DNS cache giữ endpoint cũ

Sau recreate, Nginx có thể vẫn giữ một địa chỉ cũ trong thời gian cache/worker lifecycle. Lab dùng dynamic `resolver 127.0.0.11 valid=10s` nhưng **không đảm bảo mọi request ngay lúc đổi IP đều thành công**. Trong hệ thống nhiều replicas cần retries, health/readiness, service discovery phù hợp và graceful shutdown; không phải chỉ đặt TTL thật nhỏ là đủ.

### 16.5. Dùng alias trùng giữa nhiều service

Compose cho phép đặt aliases theo network; nếu hai services sử dụng cùng alias trong một network, Docker DNS có thể trả một trong các endpoints, và **không có bảo đảm chọn đúng service mà ứng dụng mong đợi**. Không dùng alias chung không kiểm soát cho các backend chứa dữ liệu khác nhau hoặc có trust levels khác nhau.

### 16.6. Compose files bị override làm lộ backend

`docker compose -f compose.yaml -f override.yaml up` có thể thay `networks`, `ports` hoặc service definitions. Khi debugging hoặc chạy CI, phải inspect **resolved Compose config của đúng bộ file** đang dùng, không chỉ mở `compose.yaml` gốc. Một override thêm API vào `front` có thể khiến negative test fail dù source chính vẫn đúng.

### 16.7. Docker Desktop và Native Linux không có cùng network path host

Linux Engine dùng Linux bridge/network namespace của host; Docker Desktop trên Windows/macOS thường chạy Linux Engine trong **backend VM** và xử lý host published ports qua forwarding. **Đừng lấy lệnh `ip addr` trên host Windows/Mac hoặc host `iptables` làm bằng chứng trực tiếp về bridge inside VM**. Ưu tiên `docker network inspect`, probes trong containers và host published port, rồi mới đi sâu backend nếu có quyền.

### 16.8. Hai networks này không phải multi-host overlay

`front` và `back` đang dùng **bridge driver trên một Docker Engine**. Nếu muốn kết nối services giữa **nhiều Docker hosts**, bạn cần thiết kế mạng multi-host (ví dụ Swarm overlay hoặc networking của orchestrator khác) và tương ứng control plane/security. Tạo hai bridge networks **không biến một máy thành multi-host cluster**.

## 17. Bảng chẩn đoán sự cố hai mạng / service discovery

| Hiện tượng | Giả thuyết đầu tiên | Bằng chứng/cách xử lý |
| --- | --- | --- |
| `docker compose config --quiet` lỗi | YAML sai indent, service/network key thiếu | Đọc error location; so resolved Compose model |
| `docker compose up` không tạo networks | Compose model không khai báo/CLI trỏ nhầm project | `docker compose config`, context, output startup |
| Có network `default` ngoài dự kiến | Service nào đó không khai báo `networks:` | Rà từng service và overrides |
| Có nhiều hơn hai project networks | Override files hoặc resource cũ cùng project | Kiểm project labels/ownership, không prune tùy tiện |
| `api` container unhealthy | Python lỗi, bind sai, health command lỗi | `docker compose logs api`, health details, listener |
| Gateway không start khi API unhealthy | `depends_on: service_healthy` đang chờ | Kiểm API health; không bỏ gate mà không hiểu nguyên nhân |
| `front-client` không resolve `gateway` | Không cùng front, container lỗi, DNS config | Inspect networks, `/etc/resolv.conf`, `nslookup` |
| `back-client` không resolve `api` | API không ở back, service chưa tạo, wrong project | Inspect `back` membership và `docker compose ps` |
| `backend-api` không resolve từ back | Alias chưa khai báo trên back | `docker compose config` và network endpoint aliases |
| `backend-api` resolve từ front | Resolver ngoài trả tên trùng hoặc membership lệch | Inspect returned IP vs actual Docker endpoints |
| `front-client` truy cập trực tiếp `api` | Front/back không còn tách, override hoặc host/proxy path | Inspect networks, test target IP/headers |
| `gateway` trả 502, API direct thành công | Gateway mất back network, upstream sai, DNS cache | Nginx logs, `nslookup api` từ gateway |
| `gateway` trả 502, API direct cũng fail | API process/bind/port lỗi | Python logs, API health, socket listen |
| Gateway nhận TCP nhưng trả 404 | Path/proxy routing/application route | Kiểm `/healthz`, `/whoami` và upstream URI |
| `docker compose port api 8000` lỗi | API không publish host port | **Đúng thiết kế**, dùng back-client |
| `gateway:18088` refused từ front-client | Nhầm host port với container port | Gọi `gateway:80` |
| `127.0.0.1:80` refused từ front-client | Loopback thuộc front-client | Gọi `gateway:80` |
| Host `curl api:8000` không resolve | Host không dùng Docker embedded DNS | Host gọi `127.0.0.1:18088` |
| Host port 18088 đã bị chiếm | Process/container khác sử dụng binding | Kiểm ownership, chọn port khác và sửa `ports` |
| Nginx config mount lỗi | Sai path/file hay permissions | Xác minh `nginx/default.conf` là file và đọc được |
| `nginx -t` báo error | Nginx syntax/context sai | Đặt `log_format` ở http context (file include), rà resolver |
| Sau recreate IP API đổi, gateway tạm 502 | Re-resolution/cache/startup window | Đợi healthy, logs, retry; không hard-code IP |
| API health xanh nhưng gateway 502 | API bind container loopback hoặc upstream lỗi | Test từ back-client, kiểm `0.0.0.0:8000` |
| Request direct và proxy cùng hostname | Có thể cùng API container được truy cập từ hai đường | Xem request ID và client IP để phân biệt |
| `front-client` thấy DNS 127.0.0.11 | Embedded DNS của Docker | Bình thường trên user-defined networks |
| Backend-only container không tới Internet | `back.internal` hoặc host egress policy | Phân biệt network semantics và host policy |
| Nginx có thể tới front và back | Gateway dual-homed | Đúng sơ đồ; security cần thêm auth/ACL |
| Test pass trên Linux nhưng khác Docker Desktop | Backend VM/forwarding khác | Dùng `docker network inspect` và in-container probes |
| Test DNS pass, HTTP fail | Resolver đúng nhưng port/listener/app sai | Test TCP/HTTP, health/logs, không chỉ `nslookup` |

### 17.1. Chẩn đoán theo thứ tự ít phá hủy

1. **Đúng Docker context và project chưa?** Xem context, Compose project name và resource labels.
2. **Compose model đúng không?** `docker compose config` và đúng hai network definitions.
3. **Container còn chạy không?** `docker compose ps`, health và logs.
4. **Hai endpoints có chung network không?** `docker network inspect`.
5. **Tên service có resolve trong đúng container không?** `nslookup`, `/etc/resolv.conf`.
6. **TCP/HTTP tới container port có thành công không?** `wget -T` từ service source.
7. **Gateway có thực sự proxy đúng API không?** Response body, upstream logs, request ID.
8. **Có cấu hình override, alias trùng hoặc DNS caching không?** Recreate/reload theo runbook lab.

**Không sửa cả network, DNS, port và Dockerfile cùng lúc**: bạn sẽ mất khả năng gắn symptom với root cause.

## 18. Giới hạn bảo mật của hai-network Compose topology

### 18.1. Network segregation hỗ trợ least connectivity, không tự thành firewall policy đầy đủ

Một service chỉ ở `front` không có Docker endpoint trực tiếp tới `api` trên `back`, nhưng:

- Người có **quyền Docker daemon rootful** có thể tạo/reconnect containers hoặc đổi networks.
- Process trong `gateway` nối cả front/back có thể nhận dữ liệu và phát request vào backend.
- Nếu host/network namespace hoặc privileged containers bị cấp quyền cao, đường liên lạc có thể khác giả định.
- Nếu backend vô tình publish host port hoặc mount network khác qua override, mô hình isolation bị thay đổi.
- Các service cùng `back` thường có thể kết nối bất kỳ listener ports nào của nhau, không chỉ `expose`.

Do đó, với production cần **network/firewall policy, identity/authentication, authorization, TLS theo threat model, Docker API access control và observability**. Hai mạng là một **kiến trúc phân đoạn cơ bản**, không phải chứng minh bảo mật hoàn chỉnh.

### 18.2. Vì sao chỉ gateway nên publish host port trong lab?

`api` không có `ports:`, nên người dùng host truy cập qua gateway. Điều này hạn chế một đường tiếp xúc ngoài dự kiến. Nếu backend chứa DB, metrics admin hoặc credentials API, tránh publish chúng để “debug tiện” mà không có authentication và firewall.

`ports: ["127.0.0.1:18088:80"]` giới hạn binding về host loopback theo Docker runtime semantics, nhưng vẫn cần xét Docker Engine version, host firewall, Docker Desktop forwarding và các node/users trên chính host. **Đừng xem loopback binding là thay thế TLS/authentication hoặc cơ chế sandbox trên host không tin cậy.**

### 18.3. `internal: true` không làm gateway vô hại

Gateway dual-homed được cấp quyền **chủ động gọi backend**. Nếu Nginx config có open proxy hoặc cho phép arbitrary upstream URLs theo request từ client, một client có thể lợi dụng gateway để chạm tài nguyên nội bộ. Lab cố định backend `api:8000` và không nhận upstream target do client chỉ định. Trong production, phải quản lý routes, authentication, headers, rate limits, SSRF risk và egress rules.

### 18.4. Service DNS không phải authentication

Ai đó biết string `api` không có nghĩa người đó được phép gọi API; ngược lại, một container cùng network biết IP có thể gọi API ngay cả khi không dùng tên. DNS giải quyết **name→endpoint**, không phát token xác thực hoặc tạo mutual TLS. Muốn phân quyền truy cập vào dữ liệu, ứng dụng phải có cơ chế identity và authorization thích hợp.

### 18.5. Logging và privacy

Lab đưa `hostname`, `client_ip` và `X-Forwarded-For` vào JSON để học networking. **Không trả những trường nội bộ này cho public clients ở production** nếu không có nhu cầu. Tránh in secrets, HTTP Authorization headers hoặc PII trong access logs. Request ID giúp correlation nhưng không được coi là secret hoặc credential.

### 18.6. Images, resource limits và supply-chain

Image tags `nginx:stable-alpine`, `python:3.13-alpine` và `alpine:3.23` có thể được cập nhật trong registry. Khi triển khai chính thức:

- Pin verified digest, kiểm soát SBOM/provenance và vulnerability scanning.
- Chạy process non-root nếu tương thích, drop capabilities/thêm read-only rootfs một cách có kiểm thử.
- Đặt CPU/memory/PIDs/log retention/health timeouts theo nhu cầu thật, không hard-code bừa từ lab.
- Không cấp Docker socket, host PID/network hoặc privileged quyền cho các services này.
- Lưu Compose configuration trong source control đã review, khóa được override/network exposure ngoài ý muốn.

**Mục tiêu của lab là kết nối theo service DNS, không tối ưu toàn bộ baseline security**; mọi điều chỉnh hardening phải được kiểm thử lại để không gây lỗi listener, file permissions hoặc Nginx temp directories.

## 19. Cách chụp bằng chứng lab thành một báo cáo có thể review

Tạo một bảng kết quả **trong ghi chép của riêng bạn**, không bắt buộc phát sinh file trong repository:

| Hạng mục | Bằng chứng cần thu | Điều kiện đạt |
| --- | --- | --- |
| Đúng Compose project | `docker compose config` và project name | Project riêng, 4 services |
| Đúng hai networks | `docker network ls` có project label | Đúng `front` và `back` |
| Network internal | `docker network inspect back` | `internal=true` |
| Đúng membership | Inspect `.Containers` trên cả hai mạng | Front: gateway/client; back: gateway/api/client |
| Gateway hai endpoints | Container `NetworkSettings.Networks` | Có cả front/back |
| API không publish | `docker compose ps`/`docker compose port` | Không có host mapping cho API |
| DNS front | `front-client nslookup gateway` | Có gateway endpoint trong front |
| HTTP front→gateway | `wget http://gateway/whoami` | 200 và body `service=api` |
| DNS back | `back-client nslookup api` | Có API endpoint trong back |
| Alias | `back-client nslookup backend-api` | Alias tới API endpoint |
| HTTP back→API | `wget http://api:8000/whoami` | 200 và JSON |
| Chặn direct front→API | Negative `wget` test | Không truy cập direct theo service DNS |
| Request trace | X-Request-ID từ gateway/API logs | Cùng ID trên một request |
| Recreate API | Container ID trước/sau, test name | ID đổi, name `api` vẫn hoạt động |
| Fault injection (optional) | Gateway mất back→502, khôi phục→200 | Nhận diện đúng root cause |
| Cleanup | `docker compose down` và network ls | Project containers/networks được dọn đúng phạm vi |

### 19.1. Không chụp secrets hoặc Docker host identity công khai

Khi chia sẻ kết quả, có thể **ẩn IP host private, domain nội bộ, Docker daemon endpoints, tokens và user-specific paths**. Tên service, model membership và HTTP status là thông tin đủ cho bài. Nếu CI hoặc server dùng chung, không đăng toàn bộ `docker inspect`/`docker compose config` mà không review.

### 19.2. Kết luận nên ghi theo quan sát, không theo mong muốn

Ví dụ đạt:

```text
PASS: project tạo 2 mạng front/back, không có service ở default.
PASS: gateway tham gia cả hai, api chỉ tham gia back.
PASS: front-client gọi gateway bằng name, response từ api.
PASS: back-client gọi api và backend-api bằng name.
PASS: front-client không truy cập trực tiếp api:8000.
PASS: API recreate, service name vẫn hoạt động.
KNOWN LIMITATION: gateway là cầu nối application layer;
                  internal network không thay identity/auth policy.
```

Nếu một test FAIL, nêu rõ **lệnh, container nguồn, service đích, network, HTTP/TCP error, tình trạng DNS và bước xử lý**; đừng thay “FAIL” bằng “PASS” chỉ vì bạn đã kỳ vọng điều đó.

## 20. Dọn toàn bộ tài nguyên Compose lab đúng phạm vi

**Chỉ dọn project `e2e008-netlab` mà bạn đã tự tạo**, sau khi chắc chắn không có người khác sử dụng. Nếu bạn đã đổi project name hoặc dùng `-p`, phải dùng **đúng project identity đang chạy**, không đoán bằng folder name. Không chạy cleanup trên Docker context production/shared.

### 20.1. Đưa file lab về topology chuẩn

Nếu đã thực hành tạo lỗi:

- Khôi phục `gateway.networks: [front, back]`.
- Khôi phục Python bind `("0.0.0.0", 8000)`.
- Nếu muốn kiểm chứng lần cuối trước teardown, dùng `docker compose up -d --build` rồi chạy một positive và một negative test.

Việc khôi phục file mã nguồn giúp người đọc hiểu trạng thái cuối; **Docker runtime không tự cập nhật chỉ vì file `compose.yaml` hoặc `server.py` đã sửa**, nên nếu muốn chạy lại phải recreate/build theo đúng thay đổi.

### 20.2. Kiểm tra project đã tạo những gì

```bash
docker context show
docker compose ps -a
docker network ls --filter label=com.docker.compose.project=e2e008-netlab
docker ps -a --filter label=com.docker.compose.project=e2e008-netlab
```

Nếu thấy resources **không thuộc bài**, dừng và làm rõ ownership. Các lệnh tiếp theo chỉ an toàn khi các containers/networks của project đúng là tài nguyên lab được phép xóa.

### 20.3. Dừng containers và xóa networks của project

```bash
# CHỈ trong thư mục đúng compose.yaml và project của lab:
docker compose down
```

`docker compose down` yêu cầu dừng/xóa các service containers và project networks được quản lý theo model. **Bài không khai báo named data volumes**, nên không cần `-v`. Không dùng `--remove-orphans` khi chưa kiểm tra những containers khác cùng project label thuộc về ai.

### 20.4. Xác minh sau cleanup

```bash
docker ps -a --filter label=com.docker.compose.project=e2e008-netlab
docker network ls --filter label=com.docker.compose.project=e2e008-netlab
```

Kỳ vọng không còn lab containers/networks. `docker compose down` không mặc định xóa image đã build `e2e008-api:lab` hay các base images đã pull. **Không bắt buộc xóa cache** để hoàn thành bài.

Nếu muốn xóa **đúng local image lab** sau khi xác minh không có container nào dùng nó:

```bash
# OPTIONAL; không chạy trên image được dùng bởi project khác:
# docker image inspect e2e008-api:lab
# docker image rm e2e008-api:lab
```

Không dùng `docker system prune`, `docker network prune` hoặc `docker volume prune` làm bước cleanup của bài; chúng có scope rộng hơn hai networks và có thể ảnh hưởng dự án khác.

### 20.5. Khi `docker compose down` không xóa được network

Đừng ép `docker network rm` bằng cách xóa containers không rõ. Một container khác có thể vẫn attached vào network (manual `docker network connect`/Compose override), khiến Docker báo network đang được sử dụng. Kiểm tra `docker network inspect`, container IDs và ownership; chỉ tháo endpoint sau khi được phê duyệt đúng phạm vi.

## 21. Tình huống thực tế cần giải thích

### Tình huống A — “Có hai mạng mà front vẫn vào API”

Một team tạo `front`/`back` nhưng khai báo:

```yaml
services:
  api:
    networks: [front, back]
  front-client:
    networks: [front]
networks:
  front: {}
  back:
    internal: true
```

**Phân tích:** API có endpoint **trực tiếp trên front**, nên client gọi `api` là hợp lệ. Số lượng network objects **không tự tạo phân đoạn nếu membership sai**. Sửa API chỉ tham gia back, rồi kiểm tra negative test.

### Tình huống B — “Gateway có IP nhưng 502”

`front-client` resolve được `gateway`, Nginx container Up, nhưng `/healthz` trả 502. `back-client` gọi `api:8000` 200.

**Phân tích:** DNS/HTTP của front tới gateway không phải vấn đề; đường **gateway→api** lỗi. Kiểm tra gateway có `back` network hay không, `nginx -t`, `nslookup api` trong gateway, cấu hình `proxy_pass` và caching. Không thêm host port cho API như một giải pháp vô điều kiện.

### Tình huống C — “API healthy nhưng gateway không chạm được”

Python API lắng nghe `127.0.0.1:8000` trong container. Healthcheck container-local trỏ loopback và báo healthy, nhưng Nginx và back-client đều fail.

**Phân tích:** Listener không bind vào endpoint interface trên `back`. Sửa API bind `0.0.0.0`, giữ backend không publish host port; kiểm tra từ container khác để xác minh.

### Tình huống D — “Cùng service name mà khác địa chỉ”

`front-client` và `back-client` cùng gọi `nslookup gateway`, mỗi bên thấy IP khác nhau.

**Phân tích:** `gateway` có hai network endpoints. Docker embedded DNS cung cấp kết quả theo network scope của requester. Không cần chọn “IP chuẩn duy nhất” cho gateway; dùng đúng service name và network hợp lệ.

### Tình huống E — “Người vận hành hard-code container IP”

Nginx `proxy_pass` tới `172.25.0.9`. Sau recreate API, IP đổi và Nginx 502 dù API healthy.

**Phân tích:** Container IP có vòng đời endpoint. Chuyển sang service DNS `api:8000` và chiến lược DNS re-resolution phù hợp với reverse proxy. Không cố giữ IP cũ bằng `ipv4_address` chỉ để tránh sửa upstream design.

### Tình huống F — “Back có internal=true nên không cần auth”

API trong `back` có endpoint xóa dữ liệu không xác thực; team tin rằng `internal: true` bảo vệ hoàn toàn. Gateway lại có route chuyển bất kỳ path đến API.

**Phân tích:** Client truy cập qua gateway vẫn có thể kích hoạt route xóa dữ liệu. **Network segmentation không thay authentication, authorization hay route-level policy**. Giới hạn endpoints qua gateway, dùng auth, request validation và backend least privilege.

### Tình huống G — “Đổi project name gây DNS collision?”

Hai project Compose khác nhau đều có service key `api`, mỗi project có user-defined networks **riêng**.

**Phân tích:** Trong điều kiện không chia sẻ networks, mỗi project có service DNS `api` ở scope riêng và không tự đụng nhau. Nhưng nếu cả hai projects cùng tham gia **một external shared network** hoặc tái sử dụng alias trùng, lookup trở nên mơ hồ. Quản lý project/networks/aliases theo ownership.

### Tình huống H — “API không có expose mà vẫn kết nối”

Team xóa `expose: ["8000"]` ở service API. `back-client` vẫn `wget http://api:8000` thành công.

**Phân tích:** Đây là hành vi phù hợp: `expose` không phải firewall rule; container cùng user-defined network có thể kết nối tới listening port. Muốn hạn chế access cần network membership/policy và application authorization, không chỉ `expose`.

### Tình huống I — “Back-only container không tải được packages”

Worker nằm chỉ trên `back` với `internal: true`, muốn tải package trực tiếp từ Internet trong runtime và lỗi.

**Phân tích:** Cần xác định runtime service có **thật sự cần Internet egress** không. Ưu tiên build dependencies trong Dockerfile từ registry/mirror được kiểm soát trước khi chạy, hoặc thiết kế egress proxy/policy riêng, thay vì vô hiệu hóa internal network chỉ vì một tác vụ bootstrap.

### Tình huống J — “Chạy đúng lệnh nhưng trên Docker host khác”

Terminal A ở local Docker context, terminal B có `DOCKER_HOST` trỏ remote Engine. Một terminal thấy networks, terminal kia báo không tồn tại.

**Phân tích:** Đó có thể là hai Docker daemons khác nhau. Kiểm tra context, server identity và environment overrides; không tạo lại networks ở nơi khác khi chưa xác minh target.

## 22. Checklist hoàn thành bài học

### 22.1. Cấu hình và khởi chạy

- [ ] Đã xác nhận Engine/Compose target là VM hoặc host lab được phép?
- [ ] Đã kiểm tra project/network names chưa bị người khác sử dụng?
- [ ] `compose.yaml` khai báo **đúng hai networks** front/back?
- [ ] **Mọi service** có `networks:` tường minh, không vô tình dùng default?
- [ ] `gateway` tham gia cả front/back; `api`/`back-client` chỉ back; `front-client` chỉ front?
- [ ] `back.internal=true` và `front.internal=false` theo lab?
- [ ] `api` lắng nghe `0.0.0.0:8000`, không publish host port?
- [ ] `gateway` publish đúng host loopback `127.0.0.1:18088` tới container 80?
- [ ] Compose config parse thành công; API healthy, gateway running?

### 22.2. DNS và HTTP

- [ ] `front-client nslookup gateway` thành công?
- [ ] `front-client → gateway/whoami` trả JSON từ API?
- [ ] `back-client nslookup api` và `backend-api` thành công?
- [ ] `back-client → api:8000` thành công?
- [ ] `back-client → gateway:80` thành công?
- [ ] `front-client → api:8000` **thất bại** đúng kỳ vọng?
- [ ] `front-client → backend-api:8000` **thất bại** đúng kỳ vọng?
- [ ] Đã đối chiếu IP/Nginx upstream và request ID trong logs?
- [ ] Sau recreate API, service name vẫn hoạt động; không hard-code IP?

### 22.3. Hiểu đúng giới hạn

- [ ] Phân biệt service name, network alias, container hostname, container IP và host port?
- [ ] Biết `127.0.0.1` của mỗi container khác loopback Docker host?
- [ ] Biết `expose` không phải firewall và `ports` là publish host?
- [ ] Biết `internal` không thay security gateway/auth/daemon permissions?
- [ ] Biết `depends_on service_healthy` chỉ hỗ trợ thứ tự khởi chạy, không tự chữa mọi runtime outage?
- [ ] Biết hai bridge networks **không phải multi-host overlay**?
- [ ] Chỉ dọn đúng Compose resources, không prune ngoài phạm vi?

## 23. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** Trong lab, `front` và `back` dùng Docker network driver nào? Đây có phải overlay multi-host không?

**Câu 2.** Bốn Compose services là gì? Service nào tham gia cả hai networks?

**Câu 3.** Vì sao `front-client` phân giải được `gateway` nhưng bình thường không phân giải được `api` bằng Docker service DNS?

**Câu 4.** `back-client` gọi trực tiếp API bằng URL nào?

**Câu 5.** `front-client` gọi backend gián tiếp qua URL nào? Ai tạo HTTP connection thứ hai?

**Câu 6.** Tại sao backend `api` không cần có `ports: "8000:8000"`?

**Câu 7.** `EXPOSE 8000` hoặc `expose: ["8000"]` có phải Docker firewall cho port 8000 không?

**Câu 8.** Khi gọi Nginx từ `front-client`, dùng `gateway:80` hay `gateway:18088`? Vì sao?

**Câu 9.** `127.0.0.1` trong `front-client` có phải loopback của Docker host không?

**Câu 10.** Tên `backend-api` được khai báo ở đâu và có hiệu lực với những services nào?

**Câu 11.** Nếu hai services cùng khai báo alias `backend-api` trên một network, điều gì có thể xảy ra?

**Câu 12.** `internal: true` trên `back` hỗ trợ điều gì? Có tự chặn `gateway` gọi API không?

**Câu 13.** Vì sao không xem `internal: true` là cơ chế xác thực người dùng?

**Câu 14.** Service `gateway` có hai IP addresses khác nhau là lỗi hay hành vi bình thường?

**Câu 15.** Vì sao IP của `api` có thể đổi sau `docker compose up --force-recreate api` nhưng tên `api` vẫn dùng được?

**Câu 16.** Có được bảo đảm container IP luôn đổi sau mỗi recreate không?

**Câu 17.** Docker embedded DNS thường xuất hiện với nameserver nào trong container trên user-defined network?

**Câu 18.** Vì sao Docker embedded DNS không làm `http://api:8000` tự hoạt động trong host browser?

**Câu 19.** Nêu hai lý do `nslookup api` thành công nhưng HTTP `api:8000` vẫn thất bại.

**Câu 20.** `api` chỉ bind `127.0.0.1:8000` bên trong container. Vì sao `back-client` kết nối thất bại?

**Câu 21.** Tại sao API healthcheck nội bộ có thể healthy khi Nginx vẫn trả 502?

**Câu 22.** `depends_on: condition: service_healthy` giải quyết điều gì, và không tự giải quyết điều gì?

**Câu 23.** Tại sao Nginx cần cơ chế DNS re-resolution khi API container bị recreate?

**Câu 24.** Lệnh nào giúp kiểm tra API có thật sự kết nối vào `back` network? Lệnh nào xem Docker network internal flag?

**Câu 25.** Cần dùng `docker compose exec` hay `docker compose run` khi test từ container `front-client` đang hoạt động?

**Câu 26.** Vì sao kết quả âm tính từ `front-client` tới `api:8000` quan trọng bằng kết quả dương tính tới `gateway`?

**Câu 27.** Nếu `front-client` bắt đầu gọi trực tiếp `api` được sau khi thêm một Compose override file, cần kiểm tra điều gì?

**Câu 28.** `docker compose config --quiet` có chứng minh container có thể truy cập Internet hoặc API không?

**Câu 29.** Vì sao `docker network ls` trên host có thêm `bridge`, `host`, `none` không có nghĩa project tạo hơn hai mạng?

**Câu 30.** Lệnh `docker compose port api 8000` có thể báo không có mapping. Có phải API bị lỗi không?

**Câu 31.** Hai trường trong JSON API giúp xác định đã recreate đúng process và đã đi qua Nginx?

**Câu 32.** Có nên tin `X-Forwarded-For` làm identity xác thực nếu không có trusted proxy policy?

**Câu 33.** Nếu Nginx mất network `back`, còn API vẫn healthy và back-client tới API được, fault nằm ở tầng nào?

**Câu 34.** Vì sao trong production phải có authentication/authorization ngay cả khi API chỉ nằm trên back network?

**Câu 35.** Chạy `docker compose down` có mặc định xóa image đã build `e2e008-api:lab` không? Có nên dùng `docker system prune` để dọn lab không?

**Câu 36.** Nếu user thay `name: e2e008-netlab` thành tên khác, Docker network names và câu lệnh inspect cần đổi ra sao?

**Câu 37.** Một file `nginx/default.conf` đã sửa trên host nhưng Nginx vẫn dùng cấu hình cũ. Giải thích.

**Câu 38.** Nếu Nginx log `status=502 upstream_status=-`, có thể kết luận chỉ là DNS failure không? Nên kiểm tra thêm gì?

**Câu 39.** Tại sao tạo hai bridge networks trên một Docker Engine không cung cấp fault tolerance/multi-host scheduling?

**Câu 40.** Hãy thiết kế một bảng bằng chứng chứng minh đồng thời: số mạng, membership, DNS scope, HTTP connectivity, API recreate và cleanup.

### Gợi ý đáp án

1. Cả front/back dùng `bridge` của một Docker Engine, không phải Swarm overlay multi-host.
2. `api`, `gateway`, `front-client` và `back-client`; gateway tham gia cả front/back.
3. Gateway có endpoint front, API chỉ có endpoint back; Docker service DNS scoped theo networks.
4. `http://api:8000` hoặc `http://backend-api:8000` trên back.
5. `http://gateway:80`; Nginx gateway tạo HTTP connection thứ hai tới `api:8000`.
6. Containers cùng back có thể giao tiếp bằng container port, không cần publish ra host.
7. Không. `EXPOSE`/`expose` mô tả port, không là access-control firewall rule.
8. `gateway:80`; `18088` là published **host** port.
9. Không. Mỗi container có network namespace/loopback riêng, trừ trường hợp cấu hình đặc biệt.
10. Alias được khai báo dưới `api.networks.back.aliases`, có hiệu lực cho containers có back network chung.
11. Docker DNS có thể trả không xác định đúng endpoint/app mong muốn; nên tránh trùng alias thiếu kiểm soát.
12. Hạn chế external connectivity của back-only endpoints; gateway vẫn giao tiếp nội bộ với API qua back.
13. Nó là network attribute, không cấp danh tính hay quyền trên HTTP API; gateway/proxy vẫn có thể chuyển yêu cầu.
14. Bình thường. Gateway có interface/IP riêng trên front và back; DNS trả kết quả theo scope.
15. Service name là một logical DNS endpoint; Docker cập nhật khi service container/network endpoint được tái tạo.
16. Không. Docker IPAM có thể cấp lại cùng địa chỉ, nhưng ID/process vẫn đổi.
17. Thường là `127.0.0.11` trong container namespace trên user-defined networks.
18. Host không tự dùng Docker embedded DNS của container; test host qua published loopback port.
19. API chỉ bind loopback, listener sai port, app crash, firewall/network/health lỗi hoặc service not ready.
20. Gateway/back-client kết nối tới API endpoint IP trên back, không phải `127.0.0.1` của container API.
21. Healthcheck chạy inside API container có thể gọi loopback thành công; không chứng minh remote namespace connectivity.
22. Giúp trì hoãn startup gateway cho tới lúc API healthy; không tự quản lý mọi outage hoặc hot reload DNS.
23. API IP có thể đổi khi recreate; static cached upstream có thể stale, nên cần re-resolution/retry/availability.
24. `docker network inspect e2e008-netlab_back` xem attached endpoints; `--format '{{.Internal}}'` xem flag.
25. `exec` chạy lệnh trong container đang hoạt động; `run` tạo one-off container khác, cũng có thể dùng để test nhưng lifecycle khác.
26. Positive chứng minh một đường hoạt động; negative chứng minh không có direct API access theo topology mong muốn.
27. Đọc resolved `docker compose config` của tất cả file, network membership, aliases, DNS results và proxy paths.
28. Không. Chỉ kiểm Compose model, chưa kiểm runtime DNS/TCP/HTTP/egress.
29. Đây là built-in Docker networks của Engine, không thuộc Compose project label.
30. Không. API không publish host port là đúng thiết kế; back-client vẫn gọi container port 8000.
31. `instance_id` đổi sau recreate; `x_request_id` và `x_forwarded_for` hỗ trợ chứng minh đường Nginx proxy.
32. Không. Headers client có thể spoof; cần trusted proxy/identity policy.
33. Lỗi ở gateway-back membership/service discovery hoặc Nginx upstream, không phải API listener theo bằng chứng đã có.
34. Gateway là application-layer bridge; network scope không thay authorization, secret protection, route policy hoặc Docker API security.
35. Không mặc định xóa image; không dùng prune phạm vi rộng, chỉ cleanup Compose resources và optional đúng image lab.
36. Tên networks thường đổi thành `<new-project>_front` và `<new-project>_back`; luôn lấy tên thực từ network list/project labels.
37. Bind mount file thay đổi không buộc Nginx tự reload config; cần syntax check rồi reload/recreate trên môi trường được phép.
38. Không. Có thể là DNS/network/upstream TCP/port/process; kiểm Nginx error log, `nslookup`, API direct probe và membership.
39. Bridge networks thuộc một host Engine, không tự tạo hosts, manager scheduler hoặc replicated storage.
40. Ghi `docker compose config`, `network ls/inspect`, positive/negative `nslookup/wget`, IDs trước/sau recreate, request IDs và status cleanup.

## 24. Tóm tắt bài thực hành trong một bảng

| Thành phần | Phạm vi truy cập | Lệnh chứng minh | Kết quả đúng |
| --- | --- | --- | --- |
| `front` | `gateway`, `front-client` | `docker network inspect ..._front` | Chỉ endpoints front |
| `back` | `gateway`, `api`, `back-client` | `docker network inspect ..._back` | Chỉ endpoints back, internal |
| `gateway` | Front và back | `docker inspect gateway ID` | Hai network attachments |
| `api` | Chỉ back | `docker inspect api ID` | Một network attachment, port 8000 nội bộ |
| `api` service DNS | Back network | `back-client nslookup api` | Resolve đúng API endpoint |
| `backend-api` alias | Back network | `back-client nslookup backend-api` | Resolve tới API |
| `front-client → api` | Không có direct route theo model | Negative `wget` | FAIL kỳ vọng |
| `front-client → gateway → api` | Reverse proxy được phép | `wget gateway/whoami` + logs | PASS, body từ API |
| Host → gateway | Published loopback 18088 | `curl 127.0.0.1:18088` | PASS |
| Recreate API | Endpoint có thể thay | `force-recreate`, `nslookup` lại | ID đổi, service DNS vẫn dùng |

**Đáp án cốt lõi của đề bài:** Muốn tạo hai mạng và kiểm tra giao tiếp theo tên dịch vụ, phải chứng minh **network membership + service DNS + container port + application behavior**. Việc một response HTTP trả 200 **không đủ** nếu không biết nguồn/đích nằm ở mạng nào và có đường truy cập ngoài ý muốn hay không.

## Tài liệu tham khảo chính thức

Tài liệu chính thức giúp đối chiếu behavior khi Docker Engine/Compose hoặc image Nginx thay đổi theo phiên bản:

- [Docker Docs — Networking in Compose](https://docs.docker.com/compose/how-tos/networking/): mạng mặc định, service discovery, IP có thể đổi khi update và service name.
- [Docker Docs — Compose file networks reference](https://docs.docker.com/reference/compose-file/networks/): `driver`, `internal`, `external`, `name`, network definitions.
- [Docker Docs — Compose file services reference](https://docs.docker.com/reference/compose-file/services/): `networks`, aliases, `ports`, `expose`, `depends_on` và healthcheck.
- [Docker Docs — Docker Engine networking overview](https://docs.docker.com/engine/network/): container networks, published ports, DNS và network drivers.
- [Docker Docs — Bridge network driver](https://docs.docker.com/engine/network/drivers/bridge/): user-defined bridge networks và embedded DNS behavior.
- [Docker Docs — Networking driver overview](https://docs.docker.com/engine/network/drivers/): bridge, host, none, overlay và phạm vi sử dụng.
- [Docker Docs — Docker network inspect](https://docs.docker.com/reference/cli/docker/network/inspect/): `Internal`, `Containers`, IPAM và network endpoints.
- [Docker Docs — Docker network connect](https://docs.docker.com/reference/cli/docker/network/connect/): attach endpoints, scoped aliases và ảnh hưởng runtime.
- [Docker Docs — Docker Compose config](https://docs.docker.com/reference/cli/docker/compose/config/): resolved model và validation.
- [Docker Docs — Docker Compose up](https://docs.docker.com/reference/cli/docker/compose/up/): build/start/recreate và service dependencies.
- [Docker Docs — Docker Compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/): chạy diagnostics bên trong service container hiện có.
- [Docker Docs — Docker Compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off service containers, khác lifecycle `exec`.
- [Docker Docs — Docker Compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/): trạng thái services/containers, ports và health.
- [Docker Docs — Docker Compose port](https://docs.docker.com/reference/cli/docker/compose/port/): host mapping cho published service port.
- [Docker Docs — Docker Compose down](https://docs.docker.com/reference/cli/docker/compose/down/): cleanup project containers/networks và scope của volumes.
- [Docker Docs — Packet filtering and firewalls](https://docs.docker.com/engine/network/packet-filtering-firewalls/): published ports, Docker firewall rules và hạn chế network exposure.
- [Nginx Docs — ngx_http_proxy_module](https://nginx.org/en/docs/http/ngx_http_proxy_module.html): `proxy_pass`, proxy headers, timeouts.
- [Nginx Docs — HTTP core resolver](https://nginx.org/en/docs/http/ngx_http_core_module.html#resolver): DNS resolver configuration và caching trong reverse proxy.
- [Python Docs — http.server](https://docs.python.org/3/library/http.server.html): HTTP server thư viện chuẩn dùng trong demo.

**Kết luận:** Bài thực hành đã thiết kế **hai mạng Docker Compose tách biệt**: `front` chứa client và gateway, `back` chứa API, backend client và gateway; `gateway` có hai interfaces để thực hiện reverse proxy qua đúng service DNS `api:8000`. Tên `api` và alias `backend-api` có **phạm vi network**, không phải host DNS; container IP có thể đổi sau recreation nên không nên hard-code. Một topology đúng phải có cả **positive tests** (đường qua gateway và đường nội bộ back thành công) lẫn **negative tests** (front không gọi API trực tiếp), kèm inspect/logs, kiểm chứng sau recreate và cleanup an toàn. Cuối cùng, **network segmentation là một lớp thiết kế kết nối, không thay thế authentication, authorization, TLS, Docker daemon security hay backup**.








