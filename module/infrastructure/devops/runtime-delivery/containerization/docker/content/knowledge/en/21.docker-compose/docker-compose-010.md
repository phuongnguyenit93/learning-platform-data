# Chạy cấu hình nhiều dịch vụ đầu tiên và kiểm tra trạng thái

## 1. Từ nhiều lệnh `docker run` sang một dự án Docker Compose

Khi mới học Docker, ta thường chạy từng container bằng `docker run`. Cách này đủ cho một lệnh thử nghiệm, nhưng một ứng dụng thực tế thường có nhiều thành phần: web frontend, backend API, database, cache hoặc worker. Mỗi thành phần lại cần image, command, environment, network, mount và chính sách khởi động.

Giả sử một web service cần gọi API nội bộ. Nếu quản lý thủ công, ta phải nhớ tạo network, chạy API, chạy web, khai báo DNS/port mapping và dọn đúng thứ tự. **Docker Compose** cho phép mô tả các service liên quan trong một file YAML, rồi dùng `docker compose` để tạo, chạy, quan sát và dọn tài nguyên của cùng một **project**.

```mermaid
flowchart LR
    F["compose.yaml"] --> C["Docker Compose CLI"]
    C --> N["Project network"]
    C --> A["Service api<br/>Container API:9000"]
    C --> W["Service web<br/>Container web:8080"]
    W -->|"http://api:9000"| A
    H["Host browser/curl"] -->|"127.0.0.1:8088"| W
    N -.-> A
    N -.-> W
```

Đặc biệt, Compose **không phải một container runtime thứ hai**: nó dùng Docker Engine và các cơ chế vốn có như image, container, network, volume, port publishing, healthcheck. Compose chủ yếu khai báo và điều phối **nhóm tài nguyên của ứng dụng**.

**Mục tiêu bài:** tạo cấu hình Compose đầu tiên với hai dịch vụ có giao tiếp thật, chạy bằng `up`, kiểm tra bằng `ps`/`logs`/`exec`/`inspect`, hiểu health status và dependency, phân biệt cập nhật/restart/down, sau đó dọn lab an toàn.

## 2. Chuẩn bị và các khái niệm tối thiểu

Trước khi thực hành, cần:

1. Docker Engine đang chạy và Docker CLI kết nối được.
2. Docker Compose plugin hiện đại, gọi bằng **`docker compose`** (có dấu cách).
3. Quyền tải image `python:3.13-alpine` nếu máy chưa có sẵn.
4. Một thư mục thực hành mới, không chứa file/dữ liệu production và không trùng project đang chạy.
5. Host port `8088` chưa bị ứng dụng khác chiếm dụng.

Lệnh kiểm tra cơ bản:

```bash
docker version
docker compose version
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
```

`docker compose` là giao diện Compose plugin hiện đại. Lệnh `docker-compose` với dấu gạch nối là tên công cụ cũ từng được sử dụng rộng rãi; không nên giả định hai công cụ có cùng phiên bản hoặc tập tính năng. Nếu `docker compose version` không chạy, cần cài/cấu hình plugin thích hợp trước khi làm lab.

**Phân biệt các thuật ngữ:**

| Thuật ngữ | Ý nghĩa trong Compose | Ví dụ của bài |
|---|---|---|
| **Project** | Nhóm tài nguyên Compose quản lý, có tên project | `first-compose-lab` |
| **Service** | Bản khai cấu hình của một loại tiến trình/container | `api`, `web` |
| **Container** | Một instance cụ thể chạy từ cấu hình service | Container được Compose tạo cho `web` |
| **Image** | Gói filesystem và metadata để tạo container | `python:3.13-alpine` |
| **Network** | Mạng cho container trao đổi và phân giải tên service | Default network của project |
| **Port mapping** | Đường truy cập từ host port tới container port | `127.0.0.1:8088:8080` |
| **Healthcheck** | Lệnh định kỳ kiểm tra sức khỏe container | Probe endpoint `/health` hoặc `/ready` |

Một service có thể có nhiều container khi scale nếu cấu hình hỗ trợ. Nhưng tên service `web` không phải là “tên cứng” của đúng một container; Compose tự quản lý tên và vòng đời các container tương ứng.

## 3. File Compose khai báo những gì?

Một file thường có tên `compose.yaml` và chứa khóa `services`:

```yaml
services:
  service_name:
    image: example/image:tag
    command: ["example-command", "argument"]
    environment:
      CONFIG_KEY: "value"
```

Đây chỉ là **ví dụ cấu trúc**, không phải image có thể chạy ngay. Tùy ứng dụng, service có thể khai báo thêm:

- `build`: hướng dẫn build image từ Dockerfile thay vì chỉ dùng image đã có.
- `ports`: map cổng container ra cổng host.
- `volumes`: gắn volume/bind mount vào container.
- `networks`: lựa chọn network membership.
- `depends_on`: mô tả dependency và một số điều kiện khởi động.
- `healthcheck`: khai báo lệnh kiểm tra trạng thái.
- `restart`: chính sách restart theo vòng đời container.
- `environment`: biến môi trường cho tiến trình runtime.

Định dạng Compose hiện đại **không cần** thêm top-level `version: "3"`. Dùng các khóa phù hợp Compose specification và kiểm tra bằng `docker compose config`. Không lấy tên extension `.yaml`/`.yml` để suy ra ứng dụng đã có Dockerfile hoặc đã được build.

### 3.1. `image` khác `build`

```yaml
services:
  from_registry:
    image: python:3.13-alpine

  from_source:
    build:
      context: .
      dockerfile: Dockerfile
    image: example/my-app:local
```

`image` lựa chọn tham chiếu image; nếu chưa có cục bộ, Docker có thể cần pull theo chính sách và trạng thái image store. `build` chỉ định cách build image từ source. Với service có build, `docker compose up --build` yêu cầu build trước khi tạo/chạy theo quy trình Compose.

**Trong bài thực hành chính**, cả hai service dùng image Python chính thức và bind mount hai script mẫu nên **không cần Dockerfile**. Điều này giúp tập trung vào Compose thay vì BuildKit; phần sau sẽ nhắc cách chuyển sang image đóng gói khi triển khai thật.

## 4. Thực hành tự chứa: web gọi API qua network Compose

Ta sẽ tạo một dự án ba file:

```text
first-compose-lab/
├── compose.yaml
├── api.py
└── web.py
```

Ứng dụng gồm:

- **`api`:** HTTP server Python nghe `0.0.0.0:9000`, trả `api-ready` và có `/health`.
- **`web`:** HTTP server Python nghe `0.0.0.0:8080`, nhận request từ host, gọi `http://api:9000/` bằng Docker DNS, trả lại nội dung. Có `/health` và `/ready`.
- **Default network của project:** Compose tự tạo để hai service tìm nhau qua tên.
- **Host port mapping chỉ tại web:** `127.0.0.1:8088:8080`, không publish API.

```mermaid
sequenceDiagram
    participant U as Host curl/browser
    participant W as Container web
    participant D as Compose DNS
    participant A as Container api
    U->>W: GET 127.0.0.1:8088/
    W->>D: Resolve api
    D-->>W: IP của container api
    W->>A: GET http://api:9000/
    A-->>W: 200 api-ready
    W-->>U: 200 web -> api-ready
```

### 4.1. Tạo `api.py`

Tạo file `api.py` ở thư mục lab:

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, message):
        payload = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, "healthy\n")
        elif self.path == "/":
            self.respond(200, "api-ready\n")
        else:
            self.respond(404, "not found\n")


print("API listening on 0.0.0.0:9000", flush=True)
ThreadingHTTPServer(("0.0.0.0", 9000), Handler).serve_forever()
```

Ứng dụng bind `0.0.0.0` **bên trong container** để nhận kết nối từ interface mạng Docker, thay vì chỉ bind loopback `127.0.0.1` của container. Đây là điều kiện thông dụng để một container khác trên cùng bridge kết nối tới API.

### 4.2. Tạo `web.py`

Tạo file `web.py` cạnh `api.py`:

```python
import os
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

api_url = os.environ.get("API_URL", "http://api:9000").rstrip("/")


def read_api():
    with urllib.request.urlopen(api_url + "/", timeout=2) as response:
        return response.read(256).decode("utf-8").strip()


class Handler(BaseHTTPRequestHandler):
    def respond(self, status, message):
        payload = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/health":
            self.respond(200, "alive\n")
            return

        if self.path not in ("/", "/ready"):
            self.respond(404, "not found\n")
            return

        try:
            result = read_api()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            print(f"API unavailable: {type(exc).__name__}", flush=True)
            status = 503 if self.path == "/ready" else 502
            self.respond(status, "api unavailable\n")
            return

        if self.path == "/ready":
            self.respond(200, "ready\n")
        else:
            self.respond(200, f"web -> {result}\n")


print(f"Web listening on 0.0.0.0:8080; API_URL={api_url}", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
```

Ý nghĩa ba endpoint:

| URL trong service `web` | Nội dung kiểm tra | Hành vi |
|---|---|---|
| `/health` | Process web vẫn xử lý request cục bộ | Thường trả 200 ngay cả khi API lỗi |
| `/ready` | Web có gọi được API hay không | Trả 200 khi API sẵn sàng, 503 khi không gọi được |
| `/` | Request nghiệp vụ mẫu đi qua web tới API | Trả `web -> api-ready` hoặc HTTP 502 nếu API lỗi |

Ví dụ có timeout 2 giây và xử lý lỗi cơ bản. Đây là **ứng dụng minh họa**, chưa phải reverse proxy hoàn chỉnh: chưa có authentication, retry có kiểm soát, TLS, tracing, graceful shutdown hoặc chính sách chống quá tải.

### 4.3. Tạo `compose.yaml`

```yaml
name: first-compose-lab

services:
  api:
    image: python:3.13-alpine
    working_dir: /app
    command: ["python", "-u", "api.py"]
    volumes:
      - "./api.py:/app/api.py:ro"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:9000/health', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  web:
    image: python:3.13-alpine
    working_dir: /app
    command: ["python", "-u", "web.py"]
    environment:
      API_URL: "http://api:9000"
    volumes:
      - "./web.py:/app/web.py:ro"
    ports:
      - "127.0.0.1:8088:8080"
    depends_on:
      api:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/ready', timeout=2).close()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s
```

Đọc cấu hình:

1. `name: first-compose-lab` đặt tên project để Compose nhóm tài nguyên; phải tránh trùng với một project đang chạy.
2. Mỗi mục dưới `services` là một **service**: `api` và `web`.
3. Cả hai service dùng cùng image `python:3.13-alpine` nhưng **chạy script khác nhau**.
4. `volumes: "./api.py:/app/api.py:ro"` là **bind mount file script ở host**, không phải named volume. `:ro` yêu cầu read-only.
5. Biến `API_URL` được đưa vào **container web**; `api` là hostname nội bộ do Compose/Docker DNS giải quyết.
6. `ports` chỉ xuất hiện ở `web` nên chỉ web có host port mapping do file này yêu cầu.
7. `depends_on: condition: service_healthy` yêu cầu Compose đợi healthcheck của API báo healthy trước khi khởi động web theo quy trình này.
8. `healthcheck` chạy **bên trong container** và đo endpoint tương ứng. Healthcheck của web gọi `/ready` nên có thể phản ánh API không sẵn sàng.
9. Không cần viết `networks` vì Compose thường tự tạo **default network** cho project.

**Quan trọng:** phải thực sự tạo `api.py` và `web.py` ở đúng thư mục với `compose.yaml` trước khi chạy. Đường dẫn tương đối trong bind mount được Compose phân giải theo quy tắc vị trí Compose file/project; nếu sai đường dẫn, mount có thể lỗi hoặc bị hiểu thành thư mục. Trên Docker Desktop cần có quyền chia sẻ file phù hợp. Với remote Docker Engine, bind mount trỏ tới **filesystem của host Docker daemon**, không tự vận chuyển file từ laptop.

### 4.4. Vì sao hai service dùng chung image nhưng không “chung container”?

Image là khuôn mẫu; mỗi service sẽ tạo container riêng với process, network namespace, environment và bind mounts được khai báo riêng. Dùng chung base image không làm các tiến trình dùng chung `localhost` hay filesystem ghi được.

`web` kết nối tới `api` qua network/DNS; nếu trong `web.py` dùng `http://localhost:9000`, web sẽ tìm cổng 9000 trong **chính container web** và thường thất bại. Compose service name là cách định danh phù hợp hơn IP container.

## 5. Xác minh cấu hình trước khi chạy

Chuyển terminal tới thư mục `first-compose-lab` chứa đúng ba file đã tạo. Những lệnh dưới đây dành cho Docker Compose plugin hiện đại:

```bash
docker compose version
docker compose config
docker compose config --services
docker compose config --quiet
```

`docker compose config` đọc, chuẩn hóa và hiển thị cấu hình Compose đã được xử lý, rất hữu ích trước khi tạo tài nguyên. `--services` liệt kê service names dự kiến `api` và `web`. `--quiet` (hoặc `-q`) chỉ kiểm tra cấu hình, không in YAML khi hợp lệ.

**Lưu ý an toàn:** `docker compose config` có thể hiển thị các giá trị biến môi trường đã được nội suy, kể cả thông tin nhạy cảm nếu bạn đưa secret vào Compose. Không chia sẻ output này công khai khi cấu hình chứa mật khẩu/token; lab chỉ dùng URL nội bộ không nhạy cảm.

Nếu nhận lỗi YAML, kiểm tra thụt lề bằng **spaces**, phân cấp `services`, dấu `:` sau khóa, dấu ngoặc kép và định dạng list. Một YAML hợp cú pháp vẫn có thể lỗi runtime vì image thiếu, bind source sai hoặc host port đã bị chiếm.

### 5.1. Xác định đúng Docker context

```bash
docker context show
docker info --format 'Engine={{.Name}} OS={{.OSType}}'
```

Tất cả container, network và port mapping được tạo trên **Docker Engine hiện được kết nối**. Nếu dùng remote context, port `8088` được publish ở phía daemon từ xa; `curl 127.0.0.1:8088` trên laptop không tự kết nối tới remote host.

## 6. Khởi động hai service với `docker compose up`

Tại thư mục bài lab:

```bash
docker compose up -d
```

`up` tạo hoặc cập nhật các tài nguyên cần thiết để chạy project: container, network mặc định và các thành phần cấu hình khác. `-d` (*detached*) để lệnh trả lại terminal trong khi service vẫn chạy.

Trong lab:

- Compose có thể pull image Python nếu chưa có.
- Compose tạo mạng project, thường có tên `first-compose-lab_default`.
- Container API chạy `api.py` và được healthcheck.
- Compose đợi API healthy trước khi start web, vì cấu hình `depends_on` của web.
- Web bắt đầu nghe container port 8080 và publish ra `127.0.0.1:8088` trên Docker host.
- Healthcheck của web có thể báo healthy sau khi API trả lời.

Không nên đoán thời điểm ngay lập tức tất cả thành `healthy`: probe chạy theo lịch, image pull hoặc Docker Desktop khởi tạo có thể làm thời gian thay đổi.

**Lệnh chạy foreground để quan sát:**

```bash
docker compose up
```

Nếu chạy không có `-d`, log có thể được hiển thị trực tiếp và terminal gắn vào phiên `up`. Các thao tác ngắt tiến trình điều khiển (Ctrl+C) có thể dừng các container tùy chế độ lệnh; khi chỉ muốn rời việc theo dõi log mà vẫn giữ container chạy, dùng `up -d` rồi `docker compose logs --follow`.

### 6.1. `up` khác `run`

| Lệnh | Hành vi chính | Khi dùng |
|---|---|---|
| `docker compose up -d` | Tạo/chạy các service trong project ở chế độ nền | Khởi động ứng dụng nhiều service |
| `docker compose up -d api` | Chỉ yêu cầu khởi động service được chỉ định cùng các dependency cần thiết theo quy tắc Compose | Tập trung vào một nhóm |
| `docker compose run --rm web ...` | Tạo container **one-off** để chạy lệnh của service, có thể khởi động dependency; không mặc định publish service ports | Chạy một command/test/migration tạm |
| `docker compose exec web ...` | Chạy lệnh trong **container web đang chạy** | Kiểm tra/debug hoặc thao tác vận hành có kiểm soát |

Trong lab, không cần dùng `docker compose run` để tạo hai service chính; `up -d` là lệnh đúng để đưa ứng dụng đang chạy vào trạng thái quản lý liên tục.

### 6.2. Chờ service sẵn sàng theo kiểu tiện lợi

Một số phiên bản Compose hiện đại hỗ trợ:

```bash
docker compose up -d --wait --wait-timeout 60
```

`--wait` chờ các service đạt trạng thái running hoặc healthy tùy cấu hình, còn `--wait-timeout` đặt thời hạn chờ. **Không bắt buộc dùng cờ này** để hoàn thành lab; hãy kiểm tra `docker compose up --help` trên phiên bản đang cài trước khi dùng. Chờ thành công tại một thời điểm cũng không bảo đảm dependency sẽ luôn sẵn sàng về sau.

## 7. Kiểm tra trạng thái bằng `docker compose ps`

Đây là bước quan trọng sau khi chạy:

```bash
docker compose ps
docker compose ps -a
docker compose ls
```

`docker compose ps` liệt kê các container thuộc **project Compose hiện tại**, thường gồm tên, image, command, trạng thái và port. Tùy phiên bản và cấu hình, cột trạng thái có thể ghi `Up`, `running`, `healthy` hoặc `starting`.

`-a`/`--all` còn hiển thị container đã kết thúc. `docker compose ls` liệt kê các project Compose mà công cụ tìm thấy, không chỉ từng container của project hiện tại.

Bảng ví dụ **minh họa**, không phải output thực tế của môi trường:

| Service | Trạng thái kỳ vọng sau khi ổn định | Published port |
|---|---|---|
| `api` | `running (healthy)` | Không có host port |
| `web` | `running (healthy)` | `127.0.0.1:8088->8080/tcp` |

Tên container thật có thể có dạng `first-compose-lab-api-1` và `first-compose-lab-web-1`. Đừng hardcode tên container vào ứng dụng; dùng service name `api`/`web` khi gọi qua Docker DNS và dùng `docker compose exec web` khi muốn nhắm đúng service.

### 7.1. Hiểu ba trạng thái dễ nhầm

- **`running`:** process chính đang chạy. Chưa chứng minh HTTP endpoint hoạt động.
- **`healthy`:** healthcheck gần đây đạt điều kiện theo lệnh được khai báo. Không bảo đảm tất cả API hoặc tác vụ nghiệp vụ thành công.
- **`unhealthy`:** đủ số lần probe lỗi theo chính sách healthcheck. Container có thể vẫn đang running; Docker Engine **không mặc định tự restart chỉ vì unhealthy**.

Nếu container đang `exited`, xem exit code và log. Nếu đang `starting`, có thể probe chưa đủ chu kỳ để khẳng định healthy/unhealthy.

### 7.2. Kiểm tra port mapping đúng service

```bash
docker compose port web 8080
docker compose ps
```

`docker compose port web 8080` hiển thị host address/port được publish cho **container port 8080 của web** (trong lab dự kiến là `127.0.0.1:8088`). API không có `ports:`, nhưng service web vẫn gọi API qua `api:9000`.

Port mapping là một **cấu hình networking**, không phải bằng chứng chương trình đang xử lý request. Phải kết hợp với kiểm tra HTTP.

## 8. Kiểm chứng HTTP từ host và từ container

### 8.1. Từ máy chạy Docker Engine

Với Docker Engine cục bộ hoặc Docker Desktop trên laptop:

```bash
curl http://127.0.0.1:8088/
curl http://127.0.0.1:8088/ready
curl http://127.0.0.1:8088/health
```

Kết quả kỳ vọng lần lượt:

```text
web -> api-ready
ready
alive
```

Trên Windows PowerShell, có thể dùng `curl.exe` để tránh khác biệt alias/lệnh của shell. Nếu đang dùng remote Docker context, `127.0.0.1` trên máy gõ lệnh không nhất thiết là Docker host; truy cập qua remote host hoặc tunnel có kiểm soát.

Lệnh chỉ thành công khi hai service đang hoạt động, host port 8088 chưa xung đột, listener bind phù hợp và các chính sách mạng cho phép kết nối.

### 8.2. Từ container web gọi container API

Không cần tạo thêm client mới:

```bash
docker compose exec -T web python -c \
  "import urllib.request; print(urllib.request.urlopen('http://api:9000/', timeout=2).read().decode())"
```

Kết quả dự kiến: `api-ready`. Lệnh này minh họa hai container kết nối qua tên service `api` trên project network và port **9000 nội bộ**. API **không cần `ports:` hoặc `-p`** để nhận traffic từ web.

`-T` tắt cấp phát pseudo-TTY cho phiên `exec`, hữu ích khi tự động hóa hoặc pipe output; có thể bỏ `-T` khi tương tác thủ công phù hợp.

### 8.3. So sánh `api:9000` với `localhost:9000`

Nếu chạy bên trong container web:

```bash
docker compose exec -T web python -c \
  "import socket; print('api ->', socket.gethostbyname('api'))"
```

Docker DNS trả địa chỉ của service API trên network. Địa chỉ cụ thể có thể thay đổi khi Compose recreate container. Trong container web, `localhost`/`127.0.0.1` chỉ trỏ về **container web**, không phải container API. Do đó application config nên dùng `API_URL=http://api:9000`, không hardcode container IP.

## 9. Đọc log của cả project và từng service

```bash
# Xem log gần đây từ cả hai service.
docker compose logs --tail=50

# Chỉ xem API.
docker compose logs --tail=50 api

# Chỉ xem web.
docker compose logs --tail=50 web

# Theo dõi liên tục và dừng xem bằng Ctrl+C.
docker compose logs --follow --tail=20
```

Các chương trình Python được chạy với `-u` để giảm buffering stdout/stderr, nên log thường xuất hiện sớm hơn khi quan sát container. Trong lab, HTTP server chuẩn cũng ghi dòng request vào log.

**Ctrl+C khi đang `docker compose logs --follow`** chỉ dừng theo dõi log tại terminal; các container chạy nền bởi `up -d` vẫn tiếp tục hoạt động.

### 9.1. Log gì để chẩn đoán?

| Dấu hiệu trong log | Giải thích ban đầu | Bước tiếp theo |
|---|---|---|
| `API listening on 0.0.0.0:9000` | API process bắt đầu nghe cổng nội bộ | Xem `ps` health, thử gọi `api:9000` |
| `Web listening on 0.0.0.0:8080` | Web process đã chạy | Thử host port 8088 |
| `API unavailable: URLError` | Web chưa gọi được API ở một request | Kiểm tra API status, DNS, network, listener |
| HTTP `502` trên `/` | Web gọi backend thất bại | Xem log của cả web và API |
| HTTP `503` trên `/ready` | Readiness của web thất bại | Kiểm tra API/healthcheck và thời điểm |
| Python traceback | Process/lệnh có lỗi lập trình hoặc file không tồn tại | Đọc traceback và mã thoát container |

Log hữu ích để quan sát hành vi, nhưng không thay thế metrics, tracing và giám sát nghiệp vụ khi triển khai lớn. Không ghi secrets/token hoặc dữ liệu nhạy cảm vào log.

## 10. Xem container thật qua `inspect`

`docker compose ps` tóm tắt trạng thái theo project, còn `docker inspect` cho biết metadata chi tiết của **container**. Với POSIX shell có thể lấy ID container từ Compose:

```bash
docker compose ps -q api
docker compose ps -q web

docker inspect "$(docker compose ps -q api)" \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}}'

docker inspect "$(docker compose ps -q web)" \
  --format 'State={{.State.Status}} Health={{.State.Health.Status}}'
```

Những lệnh có `$(...)` là cú pháp của POSIX shell; nếu dùng PowerShell, hãy lấy ID từ `docker compose ps -q` rồi truyền vào lệnh `docker inspect` riêng. Trong lab cả hai service đều có healthcheck nên `.State.Health.Status` được kỳ vọng tồn tại.

Kiểm tra network, mounts và cổng:

```bash
docker inspect "$(docker compose ps -q web)" \
  --format '{{json .NetworkSettings.Networks}}'

docker inspect "$(docker compose ps -q web)" \
  --format '{{json .NetworkSettings.Ports}}'

docker inspect "$(docker compose ps -q web)" \
  --format '{{json .Mounts}}'
```

Ví dụ cần thấy:

- Web tham gia default network của `first-compose-lab`.
- Port container `8080/tcp` được bind tới host `127.0.0.1:8088`.
- Bind mount `web.py` là một file được gắn read-only vào `/app/web.py`.

Trong project thật, có thể dùng `docker compose ps --format json` khi Compose plugin hỗ trợ để lấy trạng thái có cấu trúc, thay vì parse bảng hiển thị bằng mắt.

### 10.1. Kiểm tra lịch sử healthcheck

```bash
docker inspect "$(docker compose ps -q api)" \
  --format '{{json .State.Health}}'
```

Nếu healthcheck báo thất bại, dữ liệu `State.Health` (khi có) có thể chứa exit code và output từng lần probe gần đây. Tránh đưa token hay password vào healthcheck arguments/output vì metadata/log có thể lộ cho người được cấp quyền xem Docker.

## 11. Dừng thử một dependency để đọc trạng thái thay vì suy đoán

Thí nghiệm này chỉ áp dụng cho **project lab** đang chạy. Mục tiêu là quan sát: khi API ngừng, process web có thể vẫn chạy nhưng tính sẵn sàng của web giảm.

### 11.1. Dừng API

```bash
docker compose stop api
docker compose ps -a

# Web vẫn có thể trả response lỗi từ chính nó.
curl -i http://127.0.0.1:8088/
curl -i http://127.0.0.1:8088/ready
curl -i http://127.0.0.1:8088/health
```

Kỳ vọng theo ví dụ Python:

- `/` thường trả **HTTP 502** và thông điệp `api unavailable`.
- `/ready` trả **HTTP 503** vì web không gọi được API.
- `/health` vẫn trả **HTTP 200** vì process web còn phản hồi.
- Healthcheck của web có thể chuyển sang **unhealthy sau đủ số lần probe thất bại**; không nhất thiết thay đổi ngay.

Đây là một lý do phải phân biệt **liveness** và **readiness**. Container `web` chưa chắc cần restart khi API tạm lỗi; việc restart web liên tục có thể làm sự cố tệ hơn.

### 11.2. Khởi động lại API

```bash
docker compose start api
docker compose ps -a
docker compose logs --tail=30 api web
curl http://127.0.0.1:8088/
```

Khi API hoạt động trở lại, web có thể phục hồi request mà **không cần tạo lại container web**. Healthcheck của web sẽ có cơ hội chuyển từ unhealthy trở lại healthy khi những lần probe tiếp theo thành công.

**Giới hạn quan trọng:** `depends_on: service_healthy` chủ yếu giúp điều phối quá trình Compose tạo/start. Nó **không bảo đảm** mỗi lần API bị restart ở runtime Compose sẽ dừng/chạy lại web hoặc sửa mọi lỗi kết nối. Ứng dụng thật phải có timeout, retry/reconnect và xử lý lỗi của từng request.

## 12. Phân biệt `stop`, `start`, `restart`, `up` và `down`

| Lệnh | Tác dụng chính | Điều cần lưu ý |
|---|---|---|
| `docker compose stop` | Dừng các container service của project | Container vẫn tồn tại, có thể `start` lại |
| `docker compose start` | Khởi động lại container service đã được tạo trước đó | Không thay thế việc apply cấu hình mới |
| `docker compose restart web` | Restart container hiện có của service web | Không đảm bảo áp dụng mọi thay đổi YAML/image mới |
| `docker compose up -d` | Tạo/chạy và có thể recreate container để đồng bộ với cấu hình/image | Lệnh thường dùng sau khi chỉnh file |
| `docker compose up -d --force-recreate` | Yêu cầu recreate container ngay cả khi Compose cho rằng cấu hình không đổi | Có thể gián đoạn; cân nhắc dữ liệu và phiên kết nối |
| `docker compose down` | Dừng và xóa container/network do project quản lý | Named volume khai báo thường được giữ nếu không dùng `--volumes` |
| `docker compose down --volumes` | Dọn thêm volume thuộc phạm vi được hỗ trợ | **Có thể xóa dữ liệu bền vững** |

### 12.1. `start` không giống `up`

Nếu sửa `compose.yaml` — ví dụ đổi biến môi trường hoặc port mapping — rồi chạy `docker compose start`, container cũ có thể giữ cấu hình lúc nó được tạo. Để áp dụng Compose config mới, dùng `docker compose up -d` và kiểm tra Docker đã recreate service cần thiết hay chưa.

Trong lab, nếu thay port publish 8088 thành 8089, chạy `up -d` rồi kiểm tra:

```bash
docker compose config
docker compose up -d
docker compose port web 8080
```

Đừng thay port của dự án đang phục vụ người dùng thật chỉ để quan sát hiệu ứng; mỗi thao tác recreate có thể gây gián đoạn.

### 12.2. `restart` không bảo đảm nạp lại thay đổi cấu hình

`restart` có ích để chạy lại process trong container hiện có, nhưng không phải cơ chế rebuild/pull/rollout release mới. Sau khi sửa source hoặc Dockerfile trong ứng dụng đã đóng gói, cần xét `build`, `pull`, `up --build` hoặc recreate theo quy trình phân phối.

### 12.3. Chú ý dữ liệu bền vững khi down

Trong lab không có named volume chứa state ứng dụng; hai file Python nằm trên host và vẫn còn sau `down`. Trong ứng dụng thật, named volume có thể chứa dữ liệu database nên không dùng `docker compose down -v` như lệnh dọn dẹp mặc định.

## 13. Compose project và phạm vi tài nguyên

Tên project giúp Compose phân nhóm:

```bash
docker compose ls
docker compose ps
docker network ls
```

Với top-level `name: first-compose-lab`, Compose dùng tên project này theo thứ tự ưu tiên cấu hình và tham số áp dụng. Người vận hành có thể chỉ định project name tường minh:

```bash
docker compose -p lab-b ps
```

Lệnh này **hỏi project khác là `lab-b`**, nên nếu project đó chưa tồn tại, kết quả có thể rỗng. Tên project khác có nghĩa nhóm container/network khác; đây không phải một cơ chế đổi tên những container đã được tạo sẵn trong project cũ.

### 13.1. Vì sao không nên đặt `container_name` tùy tiện?

Compose đã có tên service ổn định để container khác gọi nhau: `api`, `web`. Đặt `container_name` cố định có thể làm khó chạy nhiều bản project hoặc scale service. Chỉ dùng khi thực sự có yêu cầu và hiểu phạm vi naming; ưu tiên `docker compose exec SERVICE` và DNS service name thay vì hardcode container name.

### 13.2. Chạy hai bản lab độc lập

Nếu muốn chạy hai project khác tên, không chỉ đổi `-p` mà còn phải tránh xung đột **host port**. Hai project cùng publish `127.0.0.1:8088` trên một Docker host sẽ tranh cùng cổng.

Có thể thay port mapping ở bản project thứ hai hoặc sử dụng file override/biến cấu hình có kiểm soát; không giả định Compose tự cấp host port khác khi đã khai báo 8088 cố định.

## 14. Network và port: tại sao API không cần `ports:`?

Compose thường tạo default network để các service cùng project có DNS nội bộ. Web truy cập API theo `http://api:9000/`:

```text
Host:
  http://127.0.0.1:8088
          |
   published host port
          |
Container web: 0.0.0.0:8080
          |
   default network + DNS "api"
          |
Container api: 0.0.0.0:9000
```

Nguyên tắc:

- **`ports`** tạo đường từ host port tới container port.
- **`expose`** chỉ mô tả các cổng của service, không tạo host mapping; không bắt buộc để container cùng network gọi nhau.
- **`localhost` trong web** trỏ tới chính web, không phải API.
- Không hardcode IP container; nó có thể thay khi container được recreate.
- Nếu thêm service DB, thường **không cần publish database port** khi chỉ API cần kết nối nội bộ.
- Không publish port **không phải cơ chế authentication**. Container khác trên network phù hợp có thể kết nối nếu service lắng nghe.

### 14.1. Docker Desktop và Linux native

Trên Linux host chạy Docker Engine trực tiếp, bridge thường thuộc kernel network stack của host. Trên Docker Desktop macOS/Windows, Linux container chạy trong môi trường Linux do Desktop quản lý; bridge có thể nằm trong VM. Mặc dù vậy, cấu hình Compose `api:9000` và `127.0.0.1:8088:8080` vẫn thể hiện cùng mục đích.

Không dùng IP bridge hiển thị trong `docker inspect` làm địa chỉ truy cập từ browser ở Docker Desktop; host thường cần sử dụng **published port**. Nếu CLI dùng remote daemon, host port thuộc remote host, không thuộc laptop.

## 15. Environment và bind mount của lab có phù hợp production không?

Thực hành dùng bind mount source để không cần build image. Điều này tiện cho người học, nhưng trong delivery/CI/CD, thường nên **đóng gói ứng dụng vào image** đã được kiểm thử, có digest/version và quản lý qua registry.

Ví dụ Dockerfile có thể dùng để đóng gói cả hai script thành một image:

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY api.py web.py /app/
USER 65532:65532
```

Khi chuyển sang image build từ Dockerfile, phải thay cách định nghĩa `build`/`image` và bỏ những bind mounts không còn cần thiết trong Compose. **Không được cho rằng thêm Dockerfile vào thư mục sẽ tự làm Compose thay đổi cách khởi chạy**: Compose chỉ dùng Dockerfile khi service có `build` hoặc image được build/phát hành từ quy trình khác.

### 15.1. Biến môi trường dùng làm gì?

Trong lab:

```yaml
environment:
  API_URL: "http://api:9000"
```

Giá trị này vào môi trường runtime của container web. Nếu `API_URL` viết sai như `http://localhost:9000`, web có thể vẫn start thành công nhưng readiness báo lỗi. Khi thay biến trong Compose, kiểm tra `docker compose config` và dùng `up -d` để áp dụng cấu hình đúng.

**Không nhúng password/token trực tiếp trong `environment` của file chia sẻ công khai.** Tùy ứng dụng và môi trường, dùng secret manager, Compose secrets hoặc cơ chế cấp thông tin nhạy cảm phù hợp. `docker compose config`, `docker inspect` và nhiều công cụ quan sát có thể tiết lộ environment.

### 15.2. Bind mount có rủi ro gì?

Trong bài:

```yaml
volumes:
  - "./web.py:/app/web.py:ro"
```

`:ro` giới hạn ghi **qua mount** vào file host này. Nếu bỏ `:ro`, một process được cấp quyền ghi có thể sửa file trên host. Đối với production, dùng image bất biến để chứa code, hạn chế bind mount đường dẫn nhạy cảm, giữ quyền container tối thiểu và không mount Docker socket cho service không đáng tin.

Named volume thích hợp cho dữ liệu bền vững cần sống qua recreate container; bind mount code trong lab là một trường hợp khác. Compose hỗ trợ cả hai, nhưng phải xác định rõ lifecycle trước khi dùng `down --volumes`.

## 16. Chẩn đoán khi `docker compose up` không chạy như dự kiến

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra/khắc phục |
|---|---|---|
| `docker compose` không được nhận diện | Compose plugin chưa cài hoặc Docker CLI chưa hỗ trợ | `docker compose version`, kiểm tra cài đặt chính thức |
| YAML parse error / invalid type | Sai indent, list/map, quoting hoặc khóa không hợp lệ | `docker compose config` và kiểm tra file |
| `no configuration file provided` | Chạy ngoài thư mục project hoặc file khác tên | Chuyển đúng thư mục, dùng `-f` nếu cần |
| Compose không tìm thấy `api.py`/`web.py` | Bind source sai hoặc file chưa được tạo | Xem đường dẫn thực của Compose file và file host |
| `python: can't open file '/app/api.py'` | File bind mount sai target/nguồn | `docker compose config`, `docker inspect .Mounts` |
| Port `8088` already allocated | Một process/container khác đang giữ host port | `docker compose ps`, kiểm tra listener, chọn port còn trống |
| `web` không start vì API unhealthy | Gate `condition: service_healthy` chưa đạt | `docker compose ps -a`, logs API, healthcheck output |
| API running nhưng web request báo HTTP 502 | Web không kết nối được API hoặc API trả lỗi | `logs api web`, endpoint `api:9000`, DNS |
| `web` đang running nhưng unhealthy | `/ready` gọi API thất bại | Kiểm tra API, logs, healthcheck, network |
| `curl localhost:8088` báo refused | Chưa publish, web chưa lắng nghe, sai Docker host | `docker compose port web 8080`, `ps` và listener |
| Trên remote context, laptop `127.0.0.1:8088` không hoạt động | Host port nằm trên server chạy daemon | Xác định context và remote endpoint/tunnel được phép |
| Container A gọi `localhost` không tới B | Loopback của A, không phải B | Dùng tên service `api` trong network chung |
| Thay `compose.yaml` rồi `start` nhưng không đổi cấu hình | `start` chỉ chạy lại container cũ | `docker compose up -d` và xác minh recreate |
| Xem log không thấy output Python | Buffering hoặc container process không chạy | Dùng `-u`, xem `ps -a` và traceback |
| `docker compose down` nhưng file host vẫn còn | Bind mount file thuộc host, không phải container | Đây là hành vi đúng; kiểm tra lifecycle dữ liệu |
| Project khác cũng tên nên trạng thái bị nhầm | Trùng tên project/Compose context | `docker compose ls`, `name`/`-p`, `docker context show` |
| API healthy nhưng một request nghiệp vụ vẫn lỗi | Health probe không bao phủ mọi điều kiện | Kiểm tra log, dependency, dữ liệu, auth/schema |
| Docker Desktop thiếu quyền chia sẻ thư mục | Host file sharing bị hạn chế | Kiểm tra file sharing/permissions, không tắt bảo vệ tùy tiện |

### 16.1. Quy trình debug theo thứ tự

```bash
# 1. Cấu hình và vị trí Engine.
docker context show
docker compose config

# 2. Project và trạng thái thực.
docker compose ls
docker compose ps -a

# 3. Log của service có vấn đề.
docker compose logs --tail=100 api web

# 4. Port host và network.
docker compose port web 8080
docker network ls

# 5. Mở shell/chạy lệnh bên trong container đang chạy.
docker compose exec -T web python -c \
  "import socket; print(socket.gethostbyname('api'))"

# 6. Khi cần mức chi tiết thấp hơn: inspect container ID thực.
docker compose ps -q web
```

Các lệnh `exec` chỉ hoạt động khi container đích **đang chạy**. Nếu API không start hoặc container exit ngay, ưu tiên `docker compose ps -a` và `docker compose logs` trước, thay vì cố `exec` vào process không còn.

### 16.2. Khi nào nên dùng `docker compose run`?

Nếu cần chạy một lệnh một lần theo cấu hình service mà không thay đổi command của container web đang chạy:

```bash
docker compose run --rm web python -c \
  "import urllib.request; print(urllib.request.urlopen('http://api:9000/', timeout=2).read().decode())"
```

Compose tạo container **one-off** theo service `web` và chạy command override. Khác với `exec` là thao tác trên container service đang tồn tại. `run` không mặc định mở các published service ports; không dùng nó để thay thế `up` khi muốn khởi động toàn bộ ứng dụng.

## 17. Quy trình kiểm tra trạng thái ngắn cho mỗi lần thay đổi

Sau khi sửa cấu hình, quy trình tối thiểu có thể là:

```bash
docker compose config
docker compose up -d
docker compose ps -a
docker compose logs --tail=50
docker compose port web 8080
curl http://127.0.0.1:8088/
```

**Bốn lớp kiểm chứng khác nhau:**

1. **Configuration:** `docker compose config` xác nhận Compose đọc được cấu hình đã nội suy, không có lỗi cấu trúc rõ ràng.
2. **Process/container:** `docker compose ps -a` cho biết container có start, exit, healthy/unhealthy không.
3. **Connectivity:** `docker compose port` và probe HTTP từ host kiểm tra đường vào; `docker compose exec` kiểm tra kết nối giữa service.
4. **Application:** HTTP status/body và log xác minh use case thực sự hoạt động; với production còn cần test nghiệp vụ và giám sát.

Khi triển khai thực, lệnh `up -d` thành công **không đồng nghĩa** image đã được kiểm tra bảo mật, dữ liệu đã migration, readiness đã đạt trên mọi replica hoặc request nghiệp vụ không thể lỗi. Compose là công cụ vận hành nhóm container, không thay thế hoàn toàn CI/CD, observability hay cơ chế HA của orchestrator.

### 17.1. Dọn lab

Trong đúng thư mục `first-compose-lab`:

```bash
docker compose ps -a
docker compose down
docker compose ls
```

`down` thông thường dừng và xóa container cùng network Compose quản lý. Nó **không xóa các file `compose.yaml`, `api.py`, `web.py` trên host**. Nếu đã dùng image được pull, image có thể vẫn nằm trong local image store; không cần chạy `docker system prune`.

Trong hệ thống có dữ liệu thật, tránh `docker compose down --volumes` hoặc các lệnh prune không kiểm soát. Phải xác định owner, backup và tác động trước khi xóa volume.

## 18. Câu hỏi tự kiểm tra

1. Docker Compose giải quyết vấn đề gì mà nhiều lệnh `docker run` riêng lẻ gây khó quản lý?
2. `service`, `container`, `project` và `image` trong Compose khác nhau như thế nào?
3. Có cần khai báo `version: "3"` trong Compose hiện đại không?
4. Trong lab, vì sao `api` và `web` cùng dùng image Python mà vẫn chạy process khác nhau?
5. Vì sao web gọi `http://api:9000`, không dùng `http://localhost:9000`?
6. Cấu hình `127.0.0.1:8088:8080` có ba phần nào? Phần nào là container port?
7. Vì sao API không khai báo `ports:` nhưng web vẫn gọi được?
8. `docker compose config` và `docker compose config --services` dùng để kiểm tra gì?
9. `docker compose up -d` khác `docker compose up` thế nào khi quan sát terminal?
10. `docker compose ps` khác `docker compose ps -a` ở điểm nào?
11. `running`, `healthy` và `unhealthy` cho biết những mức trạng thái nào?
12. `depends_on: condition: service_healthy` có loại bỏ nhu cầu retry trong ứng dụng không?
13. Vì sao `docker compose port web 8080` không thay thế kiểm tra HTTP end-to-end?
14. `docker compose logs --follow` có dừng container khi bấm Ctrl+C không nếu container đã chạy nền bằng `up -d`?
15. `docker compose exec web` khác `docker compose run --rm web` ở chỗ nào?
16. Tại sao `docker compose start` có thể không áp dụng thay đổi vừa sửa trong Compose file?
17. Dừng API rồi thấy `web /health` trả 200 nhưng `web /ready` trả 503: hai endpoint đo điều gì?
18. Vì sao `unhealthy` không có nghĩa Docker Engine luôn tự restart container?
19. Nếu chạy Compose trên remote Docker context, published host port nằm trên máy nào?
20. Khi dùng `docker compose down`, điều gì xảy ra với container, network, bind-mounted files và named volumes?

### Gợi ý đối chiếu

- **Câu 1–4:** Compose khai báo nhóm dịch vụ theo project; service là mẫu cấu hình còn container là instance thực. Compose hiện đại không cần `version`; hai service có thể dùng cùng image nhưng command khác nhau.
- **Câu 5–7:** Docker DNS giải tên service `api` trên network chung; `8088` là host port, `8080` là web container port; API chỉ cần mở container port 9000 nội bộ.
- **Câu 8–11:** `config` kiểm tra cấu hình, `up -d` chạy nền, `ps -a` thấy cả container exited; health status phản ánh kết quả probe, khác trạng thái process.
- **Câu 12–14:** Gate chỉ hỗ trợ startup; ứng dụng vẫn cần retry. Port mapping không chứng minh HTTP hoạt động; `logs --follow` có thể dừng xem mà giữ service chạy.
- **Câu 15–18:** `exec` chạy lệnh trong container đang chạy, `run` tạo one-off; `start` không apply mọi config mới; liveness và readiness khác nhau, unhealthy không mặc định kích hoạt restart.
- **Câu 19–20:** Cổng host thuộc daemon đang kết nối; `down` dọn container/network, thường giữ named volumes và không tự xóa file bind mount của host.

**Kết luận:** Một Compose project đầu tiên nên được kiểm tra không chỉ bằng việc `docker compose up -d` không báo lỗi, mà qua **cấu hình đã parse**, **trạng thái container/health**, **kết nối nội bộ theo service name**, **published port** và **HTTP response thực**. Khi đã hiểu `config`, `up`, `ps`, `logs`, `exec`, `inspect`, `start` và `down`, bạn có nền tảng để mở rộng ứng dụng nhiều service với volume, database, BuildKit và quy trình vận hành có kiểm soát.
