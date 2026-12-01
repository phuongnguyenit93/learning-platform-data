# CLI docker compose và quan hệ với Docker Engine

Một ứng dụng gồm API, proxy, database và volume có thể được chạy bằng nhiều lệnh `docker run`, `docker network create` và `docker volume create`. Nhưng khi khởi chạy lại trên máy khác, quản lý thứ tự khởi động, kết nối đúng mạng, gắn đúng volume và nâng cấp image, việc thao tác từng container rất dễ sai. **Docker Compose** giải quyết bằng cách khai báo **mô hình ứng dụng nhiều container** trong YAML và cung cấp bộ lệnh `docker compose` để tạo, quản lý các tài nguyên tương ứng trên **Docker Engine**.

Bài thuộc chương **Docker Compose** của mô-đun Docker về Engine, image, container, mạng, volume, Dockerfile, BuildKit và vận hành. Trọng tâm là phân biệt **Docker CLI, Compose CLI/plugin, Docker Engine API/daemon và runtime**, hiểu cách project/service/container được ánh xạ sang tài nguyên Engine, và dùng đúng các lệnh `config`, `up`, `down`, `build`, `ps`, `logs`, `exec`, `run`. Cuối bài có một lab hai service minh họa đầy đủ, cách đọc label và `docker inspect` để xác minh.

**Phạm vi:** Docker Compose v2, cú pháp `docker compose`, Docker Engine chạy Linux containers. Docker Desktop trên Windows/macOS có lớp VM/backend riêng; remote daemon, Windows containers hoặc môi trường orchestrator có thể khác biệt. Các tên, cổng và image tag trong bài chỉ phục vụ lab, không mặc định an toàn trên mọi host.

## 1. Phân biệt Docker CLI, Compose plugin và Engine

Lệnh:

```bash
docker compose up -d
```

không có nghĩa một tiến trình “Compose server” sẽ chạy mãi để giữ container. Thông thường:

1. **Docker CLI** nhận lệnh `docker` và gọi **Compose v2 CLI plugin**.
2. **Compose** đọc các file `compose.yaml`, biến môi trường, project name, service definitions, dependencies và options.
3. Compose gửi yêu cầu qua **Docker Engine API** đến daemon được chọn bởi Docker context/connection.
4. **Docker Engine** tạo/start/stop/remove containers, networks, volumes; cùng container runtime và kernel thực thi tiến trình.
5. Nếu service cần build image, Compose dùng hệ thống build của Docker (thường Buildx/BuildKit) và image được đưa tới image store hoặc registry tương ứng.
6. Sau `up -d`, Compose CLI kết thúc nhưng các containers vẫn do Engine quản lý và tiếp tục chạy.

```mermaid
flowchart TB
    Y["compose.yaml + env + flags"] --> C["Compose CLI/plugin"]
    U["Người dùng hoặc CI"] --> CLI["Docker CLI"]
    CLI --> C
    C -->|"Engine API"| E["Docker Engine daemon"]
    C -->|"Build khi cần"| BK["Buildx / BuildKit"]
    BK --> I["Images/cache"]
    E --> CTR["Containers / processes"]
    E --> NET["Networks, DNS, port mappings"]
    E --> VOL["Volumes"]
    I --> E
```

**Engine không trực tiếp đọc `compose.yaml` như một daemon liên tục theo dõi file.** Compose chuyển application model thành yêu cầu tạo/sửa tài nguyên Engine. Nếu sửa YAML nhưng không gọi lệnh áp dụng thích hợp, container đang chạy **không tự cập nhật**.

| Thành phần | Trách nhiệm | Ví dụ kiểm tra |
| --- | --- | --- |
| Docker CLI | Giao diện chung quản lý daemon và đối tượng | `docker ps`, `docker inspect` |
| Compose v2 | Xây mô hình project/service và điều phối các thao tác | `docker compose up/config/ps` |
| Buildx/BuildKit | Xây image từ Dockerfile, cache, multi-platform | `docker compose build` |
| Docker Engine API/daemon | Quản lý object container/image/network/volume | `docker ps`, `docker network ls` |
| Runtime + kernel | Khởi chạy process, namespace/cgroup/mount | `docker top`, `docker stats` |
| Registry | Lưu/phân phối image và credential scopes | `docker pull`, `docker compose pull` |

**Dockerfile khác Compose file.** Dockerfile mô tả cách đóng gói **một image**; Compose file mô tả **những service dùng image nào, có network, volume, port, environment và dependency gì**. Compose có thể chạy image có sẵn bằng `image:` hoặc build từ `build:`.

## 2. Compose v2: `docker compose` khác `docker-compose`

| Cú pháp | Ý nghĩa thực tế |
| --- | --- |
| `docker compose ...` | Compose v2 tích hợp dạng Docker CLI plugin; lựa chọn chính cho dự án mới |
| `docker-compose ...` | Tên lịch sử của Compose v1 hoặc bản standalone tương thích; không mặc định cùng hành vi/phiên bản |
| `docker ...` | Docker CLI thao tác trực tiếp objects của Engine |

Kiểm tra:

```bash
docker --version
docker compose version
docker version
docker info
docker context show
```

`docker compose version` là phiên bản **Compose plugin**; `docker version` phân biệt **Client** và **Server/Engine**; `docker context show` cho biết connection đang chọn; `docker info` cho biết khả năng của daemon. Có thể cập nhật Compose trên laptop mà daemon remote vẫn là bản cũ.

### `version: "3.8"` có còn bắt buộc?

Không. Compose Specification hiện hành không yêu cầu top-level `version`. Khóa `version` là thông tin lịch sử và có thể bị cảnh báo là **obsolete**. Khai báo tối giản:

```yaml
name: example
services:
  web:
    image: nginx:1.28-alpine
```

Không thêm `version` để mong bật một tính năng mới trên CLI/Engine chưa hỗ trợ; hãy kiểm tra tài liệu và phiên bản của từng feature cụ thể.

## 3. Application model: project, service, container

- **Project**: một ứng dụng Compose được quản lý trong phạm vi tên project, ví dụ `ps002-compose-lab`.
- **Service**: định nghĩa một loại workload như `web`, `db` hoặc `client`. Một service có thể tương ứng nhiều replicas.
- **Container**: đối tượng runtime cụ thể, có ID, image, PID, network endpoint, logs và trạng thái riêng.

```mermaid
flowchart TB
    P["Project: ps002-compose-lab"]
    P --> W["Service: web"]
    P --> C["Service: client"]
    P --> N["Default network"]
    P --> V["Named volume: app-data"]
    W --> WC["Container web-1"]
    C --> CC["Container client-1"]
    WC --> N
    CC --> N
    WC --> V
```

Compose gắn các nhãn vào đối tượng Engine để nhận diện project/service:

```text
com.docker.compose.project = ps002-compose-lab
com.docker.compose.service = web
```

Đừng tự đặt hoặc sửa label thuộc tiền tố reserved `com.docker.compose.*`. Compose cũng thường sinh tên container/network/volume có tiền tố project, nhưng **tên không đáng tin bằng container ID và label** khi cần xác định đúng đối tượng. Tránh `container_name` cố định nếu không cần vì nó có thể xung đột giữa project và cản việc scale service.

### Compose resources vẫn là Docker Engine resources

```bash
docker compose ps
docker ps
docker network ls
docker volume ls
```

Hai lệnh `ps` nhìn vào **cùng daemon** nhưng phạm vi khác: `docker ps` liệt kê nhiều containers Engine, còn `docker compose ps` lọc theo Compose project hiện hành. Nếu service không hiện trong `docker compose ps`, kiểm tra project name, working directory, `-f` và context trước khi kết luận container đã mất.

## 4. Tên project và các flag trước subcommand

Thứ tự ưu tiên thông dụng của project name (cao đến thấp):

1. Flag `-p`/`--project-name`.
2. Biến môi trường `COMPOSE_PROJECT_NAME`.
3. Top-level `name:` trong model cuối (khi gộp file có quy tắc riêng).
4. Basename của project directory hoặc thư mục chứa Compose file đầu tiên.
5. Basename của current directory khi không có file được chỉ định.

Ví dụ:

```bash
docker compose -p feature-a -f compose.yaml config
docker compose -p feature-a -f compose.yaml up -d
docker compose -p feature-a -f compose.yaml ps
```

Ba lệnh trỏ **cùng project và cùng model**. Nếu gọi `up` với `-p feature-a` nhưng `down` bỏ `-p`, bạn có thể đang quản lý **project khác**.

| Thành phần | Ý nghĩa |
| --- | --- |
| Shell working directory | Điểm bắt đầu tìm file và một số relative CLI paths |
| `-f compose.yaml` | Chỉ định file Compose |
| `-p example` | Chỉ định namespace project cho resource |
| `--project-directory PATH` | Đặt project directory/base cho nhiều relative paths |
| `build.context: ./app` | Build context đưa tới builder |
| `working_dir: /app` | Thư mục làm việc trong container |
| `docker --context NAME compose ...` | Sử dụng Docker context chỉ định để gọi Engine |

### Dùng nhiều Compose files

```bash
docker compose -f compose.yaml -f compose.dev.yaml config
docker compose -f compose.yaml -f compose.dev.yaml up -d
```

File sau được merge theo quy tắc Compose, không đơn giản thay toàn bộ file trước. Các relative paths trong các file `-f` thường lấy base từ file Compose đầu tiên (trừ những cơ chế có quy tắc riêng). **Luôn dùng `docker compose config` để nhìn model sau merge**; không đoán từ YAML riêng lẻ.

## 5. Chuẩn bị lab: web, client, volume

Chúng ta sẽ tạo:

- **`web`**: Python HTTP server trả JSON chứa message, hostname và bộ đếm request; bộ đếm nằm trong **named volume**.
- **`client`**: Alpine container có `wget` để thử kết nối nội bộ tới `http://web:8000` qua DNS của Compose.
- **Project**: `ps002-compose-lab`; host port `127.0.0.1:18082` được publish đến web `:8000`.

**Yêu cầu:** Docker Engine chạy Linux containers, Compose v2, quyền tải `python:3.13-alpine` và `alpine:3.23`; cổng `18082` còn rảnh. Lệnh ví dụ dạng Bash/POSIX; trên PowerShell có thể tạo file bằng editor và chạy Docker commands tương tự. Chỉ thao tác trên Docker daemon và project được phép.

Tạo thư mục:

```text
ps002-compose-lab/
├── compose.yaml
├── .env
└── app/
    ├── Dockerfile
    ├── .dockerignore
    └── app.py
```

### 5.1. File `app/app.py`

```python
import json
import os
import socket
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

COUNTER_FILE = "/data/requests.txt"
LOCK = threading.Lock()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/healthz":
            payload = {"status": "ok"}
            code = 200
        elif self.path == "/":
            with LOCK:
                try:
                    with open(COUNTER_FILE, encoding="utf-8") as f:
                        number = int(f.read().strip())
                except FileNotFoundError:
                    number = 0
                number += 1
                with open(COUNTER_FILE, "w", encoding="utf-8") as f:
                    f.write(str(number))
            payload = {
                "message": os.getenv("APP_MESSAGE", "hello"),
                "request_count": number,
                "container_hostname": socket.gethostname(),
                "pid": os.getpid(),
            }
            code = 200
        else:
            payload = {"error": "not found"}
            code = 404

        body = (json.dumps(payload, ensure_ascii=False) + "\n").encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        print(json.dumps({"path": self.path, "status": code}), flush=True)


if __name__ == "__main__":
    os.makedirs("/data", exist_ok=True)
    httpd = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("Listening on 0.0.0.0:8000", flush=True)
    httpd.serve_forever()
```

`threading.Lock` chỉ đồng bộ trong **một process** của lab, không chống race giữa nhiều replicas. File đếm không thay thế database có giao dịch; không scale bài lab này thành nhiều web replicas cùng ghi volume.

### 5.2. File `app/Dockerfile` và `app/.dockerignore`

```dockerfile
FROM python:3.13-alpine
WORKDIR /app
COPY app.py .
EXPOSE 8000
CMD ["python", "-u", "app.py"]
```

```dockerignore
__pycache__/
*.pyc
.git/
.env
.env.*
*.log
```

Dockerfile giúp image chạy được độc lập với source host. Bài lab dùng user mặc định của base image cho file counter trên volume. Trong production cần ưu tiên **non-root user**, ownership/permissions phù hợp và lưu dữ liệu bằng storage có khóa/giao dịch.

### 5.3. File `.env` không chứa bí mật

```dotenv
APP_MESSAGE=hello-from-compose-cli
```

File `.env` ở đây được Compose dùng **để interpolate biến trong YAML**. Nó không tự động đưa tất cả biến trong file vào process của service. Không commit token thật vào `.env` hoặc in nguyên cấu hình có secret vào log.

### 5.4. File `compose.yaml`

```yaml
name: ps002-compose-lab

services:
  web:
    build:
      context: ./app
    image: ps002-compose-web:dev
    environment:
      APP_MESSAGE: "${APP_MESSAGE:-hello-default}"
    ports:
      - "127.0.0.1:18082:8000"
    volumes:
      - type: volume
        source: app-data
        target: /data
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()"
      interval: 5s
      timeout: 3s
      retries: 5
      start_period: 5s

  client:
    image: alpine:3.23
    command: ["sleep", "3600"]
    depends_on:
      web:
        condition: service_healthy

volumes:
  app-data:
```

| Trường YAML | Ý nghĩa | Đối tượng/thành phần liên quan |
| --- | --- | --- |
| `name` | Định danh project | Nhãn và tên resource |
| `services.web.build` | Build image từ app/Dockerfile | Buildx/BuildKit |
| `services.web.image` | Tag image build | Docker image store |
| `environment` | Truyền APP_MESSAGE vào process | Container `Config.Env` |
| `ports` | Host loopback 18082 → web 8000 | Engine port binding |
| `volumes` | Lưu bộ đếm qua recreate | Named Docker volume |
| `healthcheck` | Kiểm tra `/healthz` bên trong container | Container health status |
| `depends_on` | Chờ web healthy trước khi start client | Compose dependency ordering |
| Không khai báo `networks` | Dùng project default network | Docker user-defined bridge |

**Service `client` không có `ports`**; nó vẫn gọi được `web:8000` trong project network. `depends_on` hỗ trợ điều phối lúc khởi tạo, không tự làm ứng dụng khỏe mãi sau khi start. `EXPOSE` không tự publish host port.

## 6. Lab 1 — Kiểm tra Compose model trước khi tạo tài nguyên

Trong thư mục `ps002-compose-lab`:

```bash
docker context show
docker compose version
docker compose config
docker compose config -q
docker compose config --services
docker compose config --images
```

`config` xử lý YAML, merge/biến và hiển thị **model đã chuẩn hóa**; `config -q` chỉ kiểm tra mà không in toàn bộ model; `--services` và `--images` liệt kê tên dịch vụ/image. **Những lệnh này không tạo container, network hoặc volume**.

Nếu dùng file `.env` trong lab, đầu ra sau interpolation phải có `APP_MESSAGE: hello-from-compose-cli` cho service web. **Không tự động đưa mọi giá trị `.env` vào container**: trong lab có dòng `environment` định nghĩa rõ biến nào được đưa vào.

**Cảnh báo bảo mật:** `docker compose config` có thể làm lộ những giá trị được interpolate hoặc khai báo trong `environment`. Không chia sẻ nguyên kết quả trong ticket/log CI khi Compose project có secrets.

`config` thành công **chưa chứng minh ứng dụng chạy được**: chưa tải image, chưa chắc host port rảnh, chưa kiểm tra đường dẫn bind mount, registry auth, runtime health hay network thực tế.

## 7. Lab 2 — Compose `up` tạo tài nguyên thật ở Docker Engine

```bash
docker compose up -d --build
docker compose ps
docker compose logs --tail 30 web
```

Thứ tự hành động khái quát:

1. Compose kiểm tra project resources hiện có và gửi build request cho image `web` khi cần.
2. Engine có image, tạo network mặc định và named volume theo model.
3. Engine tạo/start container web cùng environment, port binding, volume mount, healthcheck.
4. Compose chờ web healthy theo `depends_on` rồi khởi động client.
5. `-d` làm CLI thoát, nhưng Engine vẫn duy trì tiến trình container.

Kiểm tra từ host:

```bash
curl -i http://127.0.0.1:18082/healthz
curl -i http://127.0.0.1:18082/
curl -i http://127.0.0.1:18082/
```

JSON của `/` có thể giống:

```json
{
  "message": "hello-from-compose-cli",
  "request_count": 2,
  "container_hostname": "<hostname-do-Docker-cap>",
  "pid": 1
}
```

Đây là **giá trị minh họa**, không phải kết quả đã chạy trên máy người học. Counter tăng một lần cho mỗi request đến `/`; `/healthz` không cập nhật counter. Nếu cổng 18082 bị chiếm, đổi sang cổng **rảnh** trong file và các lệnh thử; không dừng ứng dụng khác để ép chạy lab.

Sau `up`, xem tài nguyên từ Docker CLI thông thường:

```bash
docker ps
docker network ls
docker volume ls
docker images
```

Các tài nguyên đều là đối tượng Docker Engine; Compose không tạo một daemon container riêng. Tên dự kiến theo project của lab có thể là `ps002-compose-lab_default` và `ps002-compose-lab_app-data`.

## 8. Lab 3 — Từ `docker compose ps` tới `docker inspect`

### 8.1. Lấy đúng container ID

```bash
docker compose ps
docker compose ps -q web
docker compose ps -q client

# Các lệnh gán biến dưới đây dùng trong Bash/POSIX shell.
WEB_ID="$(docker compose ps -q web)"
CLIENT_ID="$(docker compose ps -q client)"
```

Với một replica/service, `WEB_ID` và `CLIENT_ID` là container IDs riêng. Nếu scale web lên nhiều replicas, `docker compose ps -q web` có thể trả **nhiều dòng**; không dùng toàn bộ chuỗi nhiều IDs như một ID duy nhất.

### 8.2. Kiểm tra project/service labels

```bash
docker inspect --format \
  'id={{.Id}} status={{.State.Status}} image={{.Config.Image}}' \
  "$WEB_ID"

docker inspect --format \
  'project={{index .Config.Labels "com.docker.compose.project"}} service={{index .Config.Labels "com.docker.compose.service"}}' \
  "$WEB_ID"
```

Kết quả dự kiến: `project=ps002-compose-lab service=web`. Đây là chứng cứ **đối tượng Engine này gắn với project và service Compose**. Tìm toàn bộ containers của project qua Docker CLI:

```bash
docker ps --filter 'label=com.docker.compose.project=ps002-compose-lab'
docker ps --filter 'label=com.docker.compose.service=web'
```

Tìm theo label có giá trị hơn việc ghi nhớ tên container vì tên có thể thay khi recreate hoặc khi người dùng đặt project name khác.

### 8.3. Đối chiếu ports, networks và volume

```bash
docker compose port web 8000
docker port "$WEB_ID"

docker inspect --format '{{json .NetworkSettings.Ports}}' "$WEB_ID"
docker inspect --format '{{json .NetworkSettings.Networks}}' "$WEB_ID"
docker inspect --format '{{json .Mounts}}' "$WEB_ID"
```

Bạn cần thấy:

- Host `127.0.0.1:18082` được bind tới port `8000/tcp` của `web`.
- `web` và `client` tham gia **cùng network mặc định** của Compose project.
- `web` có một mount `Type: volume` với `Destination: /data`.
- Service `client` không cần host-published port để truy cập `web:8000`.

Inspect trực tiếp:

```bash
docker network inspect ps002-compose-lab_default
docker volume inspect ps002-compose-lab_app-data
```

Tên resource trên là **kỳ vọng khi giữ project name theo lab**. Nếu bạn dùng `-p` hoặc `COMPOSE_PROJECT_NAME`, phải lấy tên thật qua `docker network ls`/`docker volume ls`; không đoán một tên rồi xóa nhầm.

### 8.4. Kiểm tra biến môi trường trong Engine

```bash
# Chỉ dùng trong lab không chứa bí mật:
docker inspect --format '{{json .Config.Env}}' "$WEB_ID"
```

`APP_MESSAGE=hello-from-compose-cli` có mặt vì Compose đã interpolate vào `environment` khi tạo container. Trong project production, `.Config.Env` có thể chứa secret; **không paste toàn bộ output** lên log, issue hay chat.

## 9. Lab 4 — DNS và kết nối nội bộ không cần publish port

Thử truy cập `web` từ container client đã chạy:

```bash
docker compose exec client wget -qO- http://web:8000/healthz
docker compose exec client wget -qO- http://web:8000/
```

`web` là **service name** mà DNS tích hợp của user-defined network có thể phân giải. Giao tiếp `client → web:8000` đi qua mạng nội bộ, **không đi qua host port 18082**.

### Vì sao `localhost` bên trong client sai?

```bash
# Kỳ vọng thất bại: client không có HTTP server ở loopback :8000.
docker compose exec client wget -T 3 -qO- http://127.0.0.1:8000/
```

`127.0.0.1` ở đây chỉ **network namespace của client**, không phải Python web, không phải host. Kết nối giữa services phải dùng `http://web:8000` hoặc network alias được cấu hình đúng.

### Bằng chứng service name khác container IP

```bash
docker inspect --format '{{json .NetworkSettings.Networks}}' "$WEB_ID"
```

Compose có thể cấp IP mới khi recreate container, nhưng client vẫn dùng `web`. Đừng hardcode IP container từ một lần inspect vào config ứng dụng, trừ khi đã thiết kế IPAM tĩnh và có lý do thực sự.

### Khi muốn kiểm tra một service không được publish

Không cần thêm `ports` vào `client` chỉ để chạy `wget` qua `docker compose exec`. `ports` chủ yếu phục vụ nhu cầu từ host hoặc mạng bên ngoài, trong khi các services trên cùng bridge có thể giao tiếp bằng container port. Publish thêm port có thể mở bề mặt truy cập ngoài ý muốn.

## 10. `docker compose logs`, `ps` và `top` khác log/metrics trong Engine thế nào?

Compose cung cấp góc nhìn **theo project/service**:

```bash
docker compose ps
docker compose logs --tail 50 web
docker compose logs --follow --tail 20 web
docker compose top
docker compose stats --no-stream
```

- `ps` cho trạng thái của các container thuộc project.
- `logs` gộp stdout/stderr của service containers theo cấu hình log driver/khả năng đọc log của daemon.
- `top` hiển thị process information theo container/service.
- `stats` tổng hợp metrics runtime từ Engine; đây không phải hệ thống lưu time-series lâu dài.

Từ góc nhìn Engine trực tiếp:

```bash
docker logs --tail 50 "$WEB_ID"
docker top "$WEB_ID"
docker stats --no-stream "$WEB_ID"
```

Hai nhóm lệnh lấy dữ liệu từ **cùng container**, khác nhau chủ yếu ở mức độ lọc, gộp theo service/project và format output.

**Đừng nhầm Compose CLI là một hệ thống monitoring/alerting độc lập.** Nếu cần xem request latency dài hạn, CPU throttling, OOM history hoặc audit, phải thu thập thêm số liệu từ Engine/cgroups và observability stack phù hợp.

## 11. `docker compose exec` khác `docker compose run`

Đây là hai lệnh dễ nhầm nhất:

| Lệnh | Mục tiêu | Tạo container mới? | Phù hợp với |
| --- | --- | --- | --- |
| `docker compose exec SERVICE COMMAND` | Thực thi trong **container service đang chạy** | **Không** tạo container service mới | Xem file, truy vấn ứng dụng, debug nhanh |
| `docker compose run SERVICE COMMAND` | Tạo **one-off container** theo cấu hình của service | **Có** | Migration, test, job một lần |
| `docker compose up SERVICE` | Tạo/start/recreate container service theo model | Có thể | Vận hành service bình thường |
| `docker exec CONTAINER COMMAND` | Thực thi trong container Engine cụ thể | Không | Debug bằng container ID |
| `docker run IMAGE COMMAND` | Tạo container Engine từ image | Có | Lệnh rời không dùng mô hình Compose |

### 11.1. `exec` trong container có sẵn

```bash
docker compose exec web python -c \
  'import os; print(os.getpid())'
```

**Cảnh báo về PID:** lệnh này chạy **một process Python mới** do `exec` khởi tạo, không phải PID của HTTP server đang nhận request. Nếu muốn tìm PID/worker thực, xem application logs, `docker top` và process tree của container.

Đọc bộ đếm file trong volume:

```bash
docker compose exec web cat /data/requests.txt
```

Chỉ đọc file thật sự được phép; nhiều ứng dụng production chứa dữ liệu nhạy cảm.

### 11.2. `run` tạo container one-off

```bash
docker compose run --rm client wget -qO- http://web:8000/healthz
```

`run` tạo một container **tạm thời mới** theo service `client`, thay command của service bằng `wget`, rồi xóa one-off container khi lệnh xong nhờ `--rm`. Nó không phải `exec` vào `client-1` đang chạy.

Theo mặc định, `docker compose run` **không publish các ports của service one-off**, để giảm xung đột với service đang chạy. Khi cố ý cần publish, có option `--service-ports`/`-p`, nhưng không nên dùng chỉ để thực hiện migration.

Một ví dụ đọc trạng thái volume bằng one-off web container:

```bash
docker compose run --rm --no-deps web \
  python -c 'print(open("/data/requests.txt").read())'
```

Ở đây `--no-deps` không start dependencies cho one-off; container mới vẫn được gắn named volume như service web trong model. **Không thực hiện job ghi dữ liệu cùng lúc với service production** nếu ứng dụng/storage không có cơ chế đồng bộ/transaction.

## 12. Vòng đời: `up`, `stop`, `start`, `restart` và `down`

| Lệnh | Hành vi thông thường | Điều không nên suy diễn |
| --- | --- | --- |
| `docker compose up -d` | Tạo/start services; recreate khi config/image thay đổi phù hợp | Không có nghĩa mọi container đều bị xóa/tạo mới |
| `docker compose up -d --build` | Build images trước khi (re)start cần thiết | Không bảo đảm tất cả dependencies mới đã được cập nhật nếu cache/tags không đổi |
| `docker compose stop` | Dừng container hiện có | Không xóa containers, networks, volumes |
| `docker compose start` | Start lại containers đã **được tạo trước** | Không tạo service/container chưa từng tồn tại |
| `docker compose restart` | Restart service containers hiện có | **Không** tự áp mọi thay đổi YAML như environment/ports/mount |
| `docker compose down` | Stop và remove service containers + networks theo project | Mặc định không xóa named volumes do project khai báo |
| `docker compose down -v` | Down và xóa thêm named/anonymous volumes thuộc phạm vi được Compose quản lý | **Có thể làm mất dữ liệu** |
| `docker compose rm` | Remove các stopped service containers | Không thay thế `down` khi cần xóa project network |

### `up` có idempotent không?

Gọi `up -d` lần nữa với cùng config/image, Compose thường tái sử dụng containers đang chạy khi không cần recreate. Nhưng **idempotent theo desired state không có nghĩa lần nào output hoặc container ID cũng giống**: khi config/image đổi, containers có thể được tạo lại. Trước khi dùng kết quả inspect cũ, đọc lại container ID.

### Thay `.env` và dùng `restart`

Đổi file `.env` từ:

```dotenv
APP_MESSAGE=hello-from-compose-cli
```

thành:

```dotenv
APP_MESSAGE=hello-after-change
```

`docker compose restart web` chỉ restart **container hiện tại**; environment trong container thường vẫn là cấu hình đã được Engine cấp tại lúc tạo. Để áp thay đổi model:

```bash
docker compose config
docker compose up -d --no-deps --force-recreate web
curl -i http://127.0.0.1:18082/
```

Counter file trong named volume vẫn có thể tiếp tục tăng vì container mới gắn **volume cũ**, nhưng hostname/PID và container ID có thể đổi. Hành vi này minh họa rõ **container ngắn hạn, volume bền vững và Compose quản lý desired configuration**.

### Phân biệt stop với down

```bash
docker compose stop
docker compose ps -a
docker compose start
docker compose ps
```

Vì containers chưa bị remove, `start` có thể dùng lại chúng. Sau `docker compose down`, containers không còn, lệnh `start` **không tạo lại**; cần dùng `up`.

## 13. Lab 5 — Volume tồn tại qua việc recreate và `down`

Trước khi thao tác, xem số request:

```bash
curl -i http://127.0.0.1:18082/
docker compose exec web cat /data/requests.txt
docker volume inspect ps002-compose-lab_app-data
```

Sau đó:

```bash
docker compose down
docker volume inspect ps002-compose-lab_app-data
docker compose up -d
curl -i http://127.0.0.1:18082/
```

**Kỳ vọng:** named volume vẫn tồn tại sau `down`; khi `up` tạo container web mới và gắn lại, counter file được giữ. Đây là hành vi của **Docker named volume**, không phải Compose tự lưu nội dung database.

**Cảnh báo dữ liệu:**

```bash
# Không chạy trên project có dữ liệu cần giữ:
docker compose down -v
```

Flag `-v` có thể xóa named volumes được khai báo trong Compose file và anonymous volumes thuộc containers; `external: true` volumes do hệ thống khác quản lý có quy tắc riêng và không bị Compose xóa theo cơ chế thông thường.

Nếu muốn làm lại lab từ đầu, tốt nhất dùng một **project/volume thử nghiệm mới**, không tự xóa volume production. `docker volume prune` không phải bước reset an toàn trên daemon dùng chung.

## 14. Build, pull và push: Compose điều phối nhưng không thay registry/BuildKit

Trong service web:

```yaml
web:
  build:
    context: ./app
  image: ps002-compose-web:dev
```

`build` mô tả **cách tạo image**. `image` đặt tên/tag cho artifact được tạo hoặc dùng để pull/push. Không phải mọi service cần Dockerfile; service `client` chỉ dùng `image: alpine:3.23`.

Các lệnh có mục tiêu khác nhau:

```bash
# Dựng image cho service có build:
docker compose build web

# Kéo image service từ registry khi cần và có quyền:
docker compose pull client

# Chạy service từ image/config phù hợp:
docker compose up -d
```

Không coi `docker compose pull` là “build lại Dockerfile”; nó lấy image từ registry. Không coi `docker compose build` là “chạy app”; nó dựng image nhưng chưa có container runtime mới cho tới khi `up` hoặc lệnh tương ứng được thực thi.

### BuildKit cache và Compose

Compose có thể chuyển cấu hình build vào backend Docker/Buildx/BuildKit. Cơ chế cache, base image, build secrets, target platform và provenance là phần **quy trình build**, khác với networking/volume runtime. Nếu phải cài private package trong Dockerfile, dùng BuildKit `RUN --mount=type=secret` hoặc cơ chế phù hợp, không nhúng token vào `ARG`/`ENV` hay commit credential.

### Push không tự xảy ra vì có `image`

```bash
# Chỉ dùng khi project thực có image tag trỏ đến registry bạn được phép push.
docker compose push
```

Lệnh này có thể đẩy images của service lên registry, cần image tag/credential/permission phù hợp. **Không chạy trên namespace production** nếu chưa được giao phát hành. Với lab `ps002-compose-web:dev` không có registry host và chưa được chuẩn bị để push lên tổ chức; không cần thực hiện bước push.

### Image tag và digest

Tag có thể trỏ đến artifact khác ở những thời điểm khác nhau. Trong production, nên ghi nhận digest/scan/provenance theo chính sách và bảo đảm những platform được triển khai có biến thể phù hợp. `docker compose up` chỉ cho biết mô hình đã được yêu cầu chạy, không tự chứng nhận tính an toàn của image.

## 15. Docker context: Compose thao tác lên daemon nào?

Compose CLI sử dụng connection đã chọn của Docker CLI, gồm Docker contexts và một số biến môi trường:

```bash
docker context ls
docker context show
docker version
docker compose ls
```

Khi sử dụng context cụ thể:

```bash
docker --context YOUR_CONTEXT compose ls
docker --context YOUR_CONTEXT compose ps
```

`YOUR_CONTEXT` là placeholder, **không phải tên context cần tạo**. Kiểm tra context và quyền trước khi dùng lệnh `up`/`down` trên remote server. `docker compose ls` liệt kê các Compose projects nhận diện được trên daemon/context hiện tại, không phải danh sách global mọi môi trường.

### File xử lý trên client, resource đặt ở daemon

| Dữ liệu/thao tác | Thường được xử lý ở đâu? |
| --- | --- |
| Đọc `compose.yaml`, `.env`, CLI flags | Máy chạy Compose CLI |
| Resolve biến, merge config, xác định project | Compose CLI |
| Image build context `./app` | Từ client/workspace được gửi cho builder phù hợp |
| Container/volume/network thực sự | Docker daemon (hoặc backend mà context trỏ tới) |
| Runtime bind mount `./data:/data` | File/thư mục **phía daemon host** hoặc file sharing backend của Docker Desktop |
| Registry authentication | CLI/builder/daemon theo luồng xác thực và tích hợp đang dùng |

Với remote Docker daemon, một bind mount trỏ tới thư mục laptop có thể thất bại vì **daemon không nhìn thấy thư mục đó**. Không dùng Docker context sai rồi “sửa” bằng quyền privileged. Docker Desktop có cơ chế chia sẻ file từ Windows/macOS tới Linux VM nên trải nghiệm khác với remote Engine thuần.

### Khi CLI hoạt động nhưng Compose lỗi

Nếu `docker ps` thành công nhưng `docker compose version` báo không có command/plugin, Docker Engine không nhất thiết bị hỏng; có thể **Compose CLI plugin chưa được cài/không nằm trên plugin search path hoặc phiên bản không phù hợp**. Trái lại, nếu `docker compose version` thành công nhưng `docker compose up` báo không kết nối được daemon, plugin vẫn hoạt động nhưng **Docker context/daemon socket/quyền truy cập** có vấn đề.

## 16. `.env`, `env_file`, `environment` và cấu hình của Engine

Có ba lớp thường bị nhập nhằng:

1. **Interpolation trước khi tạo model:** biến trong shell, `.env` hoặc file do `--env-file` chọn có thể thay thế biểu thức trong Compose YAML.
2. **Container environment:** `environment` và `env_file` (thuộc một service) quyết định biến nào được đưa vào process trong container.
3. **Engine metadata:** sau khi Compose yêu cầu tạo container, các giá trị được đưa vào container có thể được thấy trong `docker inspect .Config.Env`, với rủi ro rò rỉ secret tương ứng.

### Ví dụ về interpolation

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-1.28-alpine}"
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

Nếu file `.env` có `NGINX_TAG=1.28-alpine` và `APP_MODE=staging`, Compose nội suy các giá trị này vào model. Nhưng biến `NGINX_TAG` **không tự trở thành biến trong container** vì bạn chỉ sử dụng nó để xác định image tag.

### `--env-file` khác service `env_file`

```bash
# --env-file là option của Compose CLI để chọn nguồn interpolation:
docker compose --env-file ./config/.env.dev config
```

Trong YAML, service có thể có:

```yaml
services:
  web:
    image: nginx:1.28-alpine
    env_file:
      - ./config/service.env
```

`env_file` bên trong `services.web` cấp biến **cho container**, còn `docker compose --env-file ...` là nguồn để **Compose CLI nội suy/cấu hình project**. Hai cơ chế có liên quan nhưng không có cùng phạm vi hoặc thứ tự ưu tiên.

Không dùng `.env` làm kho bí mật mặc định. Biến môi trường vẫn có thể bị xem qua inspect, process diagnostics hoặc logs nếu hệ thống bị cấu hình sai; dùng secret manager/Compose secrets hoặc cơ chế của nền tảng, với quyền truy cập phù hợp.

### Cấu hình trong image và trong container cũng có ưu tiên

`ENV` trong Dockerfile thiết lập environment mặc định của image. Compose `environment` có thể ghi đè nó cho container mới. Khi thay đổi Compose environment, **phải tạo lại container** nếu muốn cập nhật giá trị đã truyền vào process; `docker compose restart` của container cũ không tự thay `Config.Env`.

## 17. Dependency ordering, healthcheck và giới hạn của Compose

Trong lab:

```yaml
client:
  depends_on:
    web:
      condition: service_healthy
```

Compose chờ healthcheck của web báo **healthy** trước khi start client theo dependency này. Điều đó hữu ích để giảm lỗi start-order, nhưng **không phải service mesh hoặc hệ thống giám sát tính sẵn sàng liên tục**.

| Ý định | Cấu hình/cơ chế | Giới hạn |
| --- | --- | --- |
| Start service A trước B | `depends_on` dạng ngắn | Không mặc định đợi A sẵn sàng xử lý nghiệp vụ |
| Chờ healthcheck pass | `condition: service_healthy` | Chỉ kiểm tra điều kiện lúc điều phối dependency; healthcheck có thể quá đơn giản |
| Chạy job đến khi thành công | `condition: service_completed_successfully` khi hỗ trợ phù hợp | Job phải được thiết kế idempotent và có rollback |
| Khi web chết, khởi động lại | Service `restart` policy theo Engine | Container unhealthy không nhất thiết tự restart chỉ vì healthcheck fail |
| Khi DB chết sau khi các service đã chạy | Retry/backoff trong ứng dụng, orchestration/monitoring | Compose `depends_on` không tự sửa mọi kết nối bị đứt |

### Healthcheck không đồng nghĩa đủ điều kiện production

Trong lab, `/healthz` chỉ trả HTTP 200 từ Python. Nó không chứng minh volume không sắp đầy, database bên ngoài đang khỏe hay request nghiệp vụ thành công. Cần thiết kế health/readiness tương ứng với ứng dụng và tránh làm healthcheck tạo tác dụng phụ.

### Thay đổi cấu hình có thể làm recreate nhưng không tự retry mọi việc

Compose CLI giúp **đồng bộ cấu hình mong muốn ở cấp container**, không liên tục quyết định placement/reconciliation như một orchestrator cluster. Nếu máy chủ Docker Engine dừng, Compose CLI không phải một tiến trình điều phối HA đang chuyển container sang host khác.

## 18. Profiles, scaling và giới hạn một host

### Profiles để bật service theo nhu cầu

Ví dụ **độc lập với lab chính**:

```yaml
services:
  app:
    image: alpine:3.23
    command: ["sleep", "3600"]

  debug:
    image: alpine:3.23
    command: ["sleep", "3600"]
    profiles: ["tools"]
```

Theo mặc định, `debug` không được start bởi `docker compose up` bình thường vì service gắn profile `tools`. Bật profile:

```bash
docker compose --profile tools config
docker compose --profile tools up -d
```

Đây là ví dụ để hiểu syntax, **không phải lệnh chạy trong thư mục lab chính khi chưa thêm service `debug`**. Profiles điều khiển sự tham gia của service trong model/command; không phải cách tách quyền bảo mật hay cô lập hoàn toàn project.

### Scale service

```bash
# Cú pháp ví dụ; chỉ scale service được thiết kế stateless,
# không có container_name/port binding xung đột.
docker compose up -d --scale worker=3
```

Một service có host port cố định như `127.0.0.1:18082:8000` **không thể tùy tiện scale ba containers cùng bind host port đó** trên một Engine. Service có state được ghi vào file không có lock liên process như `web` trong lab cũng **không thích hợp để scale** khi cùng dùng volume dữ liệu.

Compose hữu ích cho workflow nhiều containers trên một Engine/context, nhưng **không tự biến một Docker Engine đơn lẻ thành cụm HA**. Nếu cần phân phối workloads theo nhiều node, autoscaling, rolling update hay service discovery liên host, phải đánh giá nền tảng điều phối/kiến trúc khác.

## 19. Một số tình huống thực tế: chọn lệnh nào?

| Mục tiêu | Lệnh thường phù hợp | Ghi chú |
| --- | --- | --- |
| Chỉ kiểm tra YAML/cấu hình đã merge | `docker compose config -q` hoặc `config` | Không tạo tài nguyên |
| Build image sau khi sửa Dockerfile | `docker compose build SERVICE` | Sau đó cần `up` nếu muốn chạy image mới |
| Tạo và chạy project | `docker compose up -d` | Tự create/recreate khi cần |
| Build rồi chạy version mới | `docker compose up -d --build` | Không đồng nghĩa tự pull mọi base image mới |
| Xem trạng thái services | `docker compose ps` | Chỉ trong project đang chọn |
| Xem log một service | `docker compose logs -f SERVICE` | Dừng stream không dừng container |
| Chạy lệnh trong service đang chạy | `docker compose exec SERVICE CMD` | Không tạo container service mới |
| Chạy job một lần theo service config | `docker compose run --rm SERVICE CMD` | One-off container mới; mặc định không publish service ports |
| Dừng để chạy lại sau | `docker compose stop`, rồi `start` | Giữ containers |
| Áp environment/mount/port mới | `docker compose up -d --force-recreate SERVICE` | Recreate, cần cân nhắc thời gian gián đoạn |
| Gỡ containers/networks project | `docker compose down` | Giữ named volumes theo mặc định |
| Gỡ cả dữ liệu volume của project lab | `docker compose down -v` | **Phá hủy dữ liệu**, chỉ khi đã xác minh |
| Truy resource bằng Docker Engine ID | `docker inspect CONTAINER_ID` | Cùng daemon, bỏ qua sự trừu tượng project |
| Xem dự án Compose trên daemon | `docker compose ls` | Không phải mọi project trên mọi context |
| Kiểm tra host port của service | `docker compose port web 8000` | Host port khác container port |
| Xem sự kiện container/project | `docker compose events` | Dòng sự kiện runtime; không phải lịch sử vô hạn |

**Không dùng `docker compose down -v` chỉ để “restart cho sạch”.** Nó có thể xóa database/upload storage thực tế. `stop` hoặc `up`/`restart` là lựa chọn khác nhau tùy mục đích; đừng chọn lệnh chỉ vì tên có vẻ quen.

## 20. Phân biệt Compose với Swarm, Kubernetes và Docker Engine

| Tiêu chí | Docker Compose (CLI) | Docker Engine | Swarm / Kubernetes |
| --- | --- | --- | --- |
| Vai trò chính | Khai báo và điều phối project nhiều service | Chạy, lưu trữ và quản lý container resources | Điều phối workloads ở mức cluster theo thiết kế riêng |
| Input | Compose Specification YAML | Docker API/CLI yêu cầu | Stack manifest hoặc Kubernetes manifests |
| Resource cơ sở | Engine containers/networks/volumes | Engine objects | Services/tasks hoặc Pods/Deployments/Services |
| Multi-host scheduling | Không phải chức năng mặc định của Compose up | Một daemon quản lý host/backend của nó | Có scheduler/networking cluster |
| Tự sửa desired state liên tục | Compose CLI tác động khi được chạy; Engine có restart policies | Container state, restart policies | Controller/reconciler theo nền tảng |
| Resource limits | Compose fields chuyển thành Engine constraints phù hợp | Cgroups/runtime constraints | Request/limits/scheduler policies riêng |

Lịch sử Docker từng có `docker stack deploy` với một phần cú pháp file gần Compose. **Không kết luận `docker compose up` = `docker stack deploy`**: nguồn lực và khả năng hỗ trợ các field khác nhau. Tương tự, Kubernetes không trực tiếp chạy `compose.yaml` bằng Engine API mà không có tầng chuyển đổi/phương án triển khai thích hợp.

Trong một môi trường phát triển, Compose rất phù hợp để định nghĩa và kiểm tra nhiều service đồng bộ; trong production một host, có thể dùng Compose nếu vận hành, backup, cập nhật và bảo mật đã được thiết kế. Nhưng Compose **không tự cung cấp HA, secret management mạnh, monitoring lịch sử hoặc rollback cluster** chỉ vì tất cả nằm trong YAML.

## 21. Bảo mật và thực hành quản trị khi dùng Compose

### 21.1. Quyền Docker socket/daemon rất mạnh

Người có thể gọi Docker Engine với quyền đầy đủ có thể tạo container, mount file host và thao tác tài nguyên nhạy cảm. **Không coi quyền truy cập Docker socket là quyền xem log vô hại.** Trên Linux, quyền Docker daemon thường tương đương khả năng thao tác có đặc quyền cao trên host.

Đừng gắn `/var/run/docker.sock` vào một service không đáng tin chỉ để cho ứng dụng gọi Compose hoặc Docker CLI. Nếu có hệ thống automation phải dùng Engine API, cần kiểm soát identity, quyền, audit và giới hạn phạm vi theo kiến trúc bảo mật.

### 21.2. Giới hạn quyền cho service

Một Compose project production nên cân nhắc:

- Chạy **user không đặc quyền** trong container, khai báo user/ownership phù hợp.
- Chỉ publish những cổng cần thiết; development có thể bind `127.0.0.1:HOST:CONTAINER` thay vì mọi host interfaces.
- Tách network frontend/backend theo nhu cầu; không cho tất cả services tiếp cận database.
- Gắn cấu hình chỉ đọc nếu được phép, giới hạn bind mounts và tránh mount thư mục host rộng.
- Quản lý secrets qua cơ chế phù hợp; không lưu token/mật khẩu trong Git hoặc `docker compose config` output.
- Đặt CPU/memory/PIDs constraints, healthchecks và logging policies theo yêu cầu quan sát thực tế.
- Quản lý digest/image provenance, quét lỗ hổng và cập nhật base images có kiểm soát.
- Sao lưu và kiểm thử restore của named volumes; volume bền vững **không đồng nghĩa backup**.

### 21.3. Không mặc định Compose secrets được mã hóa như một vault

Compose hỗ trợ `secrets`/`configs` theo cơ chế và mức độ hỗ trợ của nền tảng. Với Docker Compose local, nguồn có thể là **file trên host được mount/cấp vào container** theo cách triển khai của CLI/runtime; không nên suy diễn có mã hóa at-rest, rotation hoặc policy giống Vault, Kubernetes Secrets hay Swarm secrets. Kiểm tra môi trường cụ thể và bảo vệ source files/permissions.

### 21.4. Tags, volumes và thay đổi project name

Thay project name có thể tạo **một tập resources khác**, bao gồm named volume có prefix khác; người vận hành tưởng “database mất dữ liệu” trong khi volume cũ vẫn còn dưới project name cũ. Trước khi thay `name`/`-p`, kiểm kê named volumes, labels và kế hoạch di chuyển dữ liệu.

Không dùng `docker volume rm` hoặc `docker system prune` như một phép chữa lỗi mặc định khi thấy tên volume khác kỳ vọng.

## 22. Chẩn đoán lỗi CLI Compose và Engine theo từng tầng

### Quy trình đọc từ ngoài vào trong

1. **CLI có Compose plugin không?** `docker compose version`.
2. **Docker context có đúng không?** `docker context show` và `docker version`.
3. **Compose tìm đúng file/project không?** `pwd`, `docker compose -f ... -p ... config`.
4. **YAML sau nội suy đúng không?** `docker compose config -q`, đọc model khi không có secret.
5. **Registry/build có hoạt động không?** `docker compose build` hoặc `pull` của đúng service.
6. **Engine tạo những resource nào?** `docker compose ps`, `docker ps`, network/volume inspect.
7. **Port và network có đúng không?** `docker compose port`, `inspect Ports/Networks`.
8. **Process và health có ra sao?** `docker compose logs`, `docker inspect State`, `docker top`.
9. **Config mới đã được áp dụng chưa?** So `docker compose config` với `docker inspect Config.Env/HostConfig/Mounts`.
10. **Dữ liệu còn nằm ở đúng volume không?** `docker volume inspect`, kiểm tra project name và backup.

### Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Bước kiểm tra và cách xử lý |
| --- | --- | --- |
| `docker: 'compose' is not a docker command` | Compose v2 plugin thiếu hoặc cài lỗi | Kiểm tra `docker compose version` và hướng dẫn cài CLI plugin cho OS |
| `Cannot connect to the Docker daemon` | Engine chưa chạy, context/socket sai, không đủ quyền | `docker context show`, `docker version`, daemon/service permissions |
| `no configuration file provided` | Đang ở sai thư mục hoặc file chưa có/không đúng tên | `pwd`, chọn file cụ thể bằng `-f` |
| `docker compose config` báo biến chưa đặt | Interpolation thiếu biến hoặc file env sai | `--env-file`, shell environment, kiểm tra model đã interpolate |
| `up` báo port already allocated | Host IP/port đã được bind | `docker ps`, host socket diagnostics, chọn port khác không phá dịch vụ hiện có |
| Service `Up` nhưng client không truy cập được | App bind loopback trong container, nhầm host/container port | Kiểm tra `ports`, listener `0.0.0.0` và app logs |
| Container không thấy service `db` | Khác network/project, DNS alias sai, DB chưa sẵn sàng | `docker inspect .NetworkSettings.Networks`, `docker network inspect`, health |
| `depends_on` có nhưng app vẫn connection refused | Short form chỉ điều phối start, service chưa ready hoặc chết sau đó | Healthcheck, retries/backoff ở ứng dụng |
| `docker compose ps` rỗng nhưng `docker ps` có container | Khác project name, thư mục, `-f` hoặc context | Đọc Compose labels, `-p`, `docker context show` |
| `restart` xong vẫn dùng environment cũ | Restart không tái tạo container với model mới | `docker compose config` và `up -d --force-recreate SERVICE` |
| `docker compose start` không khởi động service mới | `start` chỉ áp dụng containers đã tạo | `up` để create/start |
| `run` không nghe port của service | One-off `run` không publish service ports mặc định | Dùng `up` hoặc `run --service-ports` nếu thực sự cần |
| Source bind mount thiếu trên remote daemon | File nguồn nằm laptop, daemon ở máy khác | Dùng image/builder/host-path đúng hoặc file sharing theo nền tảng |
| Image cập nhật nhưng container còn chạy version cũ | Image build/pull chưa được áp vào container | Kiểm tra digest/ID, dùng `up` để recreate đúng service |
| Container recreate xong “mất” dữ liệu | Project name/volume name đổi, anonymous volume mới, mount sai | `docker volume ls/inspect`, `.Mounts`, không xóa volume trước khi kiểm tra |
| Service healthy nhưng endpoint nghiệp vụ lỗi | Healthcheck chỉ đo điều kiện hẹp | Integration checks, logs, database/connectivity |
| `down -v` gây mất dữ liệu | Cờ xóa volumes được Compose quản lý | Restore từ backup; thiết kế policy tránh lệnh phá hủy |
| `--scale` báo port conflict | Nhiều replicas tranh cùng host port cố định | Không cố scale service stateful/fixed-port; thiết kế reverse proxy/load balancer |
| Compose hoạt động local nhưng lỗi trên CI | Khác plugin/Engine version, file path, env/secret/context | Ghi phiên bản, kiểm tra config, runner permissions và sources |

### Cách ghi bằng chứng để báo lỗi

Khi báo sự cố, ưu tiên **metadata và trạng thái, không in secret**:

```bash
docker compose version
docker context show
docker compose config -q
docker compose ps -a
docker compose logs --tail 50 web
docker compose port web 8000
```

Khi cần xác minh resource, lấy container ID rồi đọc thông tin có kiểm soát. Tránh đính kèm nguyên `docker inspect`, `docker compose config` hoặc file `.env` nếu chúng chứa mật khẩu, token, đường dẫn cá nhân hay dữ liệu nội bộ.

## 23. Checklist trước khi vận hành một Compose project

- **Đã xác định Docker context/daemon đúng chưa?** Đặc biệt khi máy có Desktop và remote Engine.
- **Compose CLI/plugin và Engine có phiên bản tương thích?** Kiểm tra `docker compose version`, `docker version`.
- **Đã chọn tên project không xung đột?** Với CI runner dùng `-p` có định danh job/branch.
- **Compose files và interpolation đã đúng?** `docker compose config -q` và xem bản resolved có kiểm soát.
- **Service nào build, service nào pull?** Dockerfile, registry auth, base image và tag/digest.
- **Network và published ports phù hợp?** Tên service cho giao tiếp nội bộ; chỉ mở host ports cần.
- **Cấu hình mới đã được áp?** `up`/recreate khác `restart`.
- **Volume nào giữ dữ liệu quan trọng?** Kiểm tra tên, mount, backup và không tùy tiện `down -v`.
- **Service có healthcheck/readiness hợp lý?** Không nhầm start order với khả năng phục vụ nghiệp vụ.
- **Environment/secrets có được bảo vệ?** Không commit token và không in dữ liệu nhạy cảm trong logs/inspect.
- **Có user không đặc quyền và giới hạn tài nguyên không?** Đánh giá theo nhu cầu/khả năng runtime.
- **Có kiểm tra bằng Engine tools không?** `inspect` labels, network, ports và mounts.
- **Có phương án rollback?** Lưu image digest, migration/backup và kiểm thử sau recreate.
- **Cleanup đúng phạm vi project?** Không prune/dọn tài nguyên của dự án khác.

## 24. Câu hỏi và bài tập tự kiểm tra

**Câu 1.** `docker compose up -d` liên hệ với Docker Engine thế nào? Sau khi CLI thoát, vì sao containers vẫn chạy?

**Câu 2.** Phân biệt Dockerfile, Compose file và Docker Engine API.

**Câu 3.** `docker compose version` và `docker version` trả lời hai câu hỏi khác nhau ra sao?

**Câu 4.** Một Compose service `web` có thể có nhiều containers không? Khi đó `docker compose ps -q web` có thể trả về gì?

**Câu 5.** Vì sao `docker ps` thấy web container nhưng `docker compose ps` đang chạy trong thư mục khác lại không thấy?

**Câu 6.** Kể hai labels Compose dùng để nhận diện container thuộc project/service.

**Câu 7.** `docker compose config -q` có làm Engine tạo network/volume không? Nó kiểm tra được những gì, không kiểm tra được gì?

**Câu 8.** `.env` trong lab có `APP_MESSAGE`, tại sao phải thêm `environment` trong service thì Python mới nhận biến?

**Câu 9.** `docker compose --env-file ...` khác `services.web.env_file` ra sao?

**Câu 10.** Sau `docker compose restart web`, tại sao thay đổi `APP_MESSAGE` trong `.env` chưa xuất hiện?

**Câu 11.** `docker compose run web CMD` khác `docker compose exec web CMD` ở điểm nào? Cổng publish có giống nhau không?

**Câu 12.** `docker compose stop`, `start`, `up` và `down` khác nhau thế nào?

**Câu 13.** Vì sao `docker compose down` thường giữ named volume nhưng `down -v` có thể làm mất dữ liệu?

**Câu 14.** Container `client` không có `ports`, vì sao vẫn gọi được `http://web:8000`?

**Câu 15.** Nếu Compose project được chạy trên remote Docker daemon, một bind source `./config` ở laptop có chắc mount được không?

**Câu 16.** `depends_on.condition: service_healthy` có thay thế retry/backoff trong ứng dụng không?

**Câu 17.** Vì sao không nên hardcode `container_name` và host port cố định khi muốn scale nhiều replicas?

**Câu 18.** Vì sao Compose không tự biến Docker Engine một host thành nền tảng HA nhiều node?

**Câu 19.** `docker compose build` có đồng nghĩa đã deploy image mới vào container đang chạy không?

**Câu 20.** Nêu một quy trình ít phá hủy để xác nhận environment, port, network và volume của service web đã được áp đúng.

### Gợi ý đáp án

1. Compose gửi các yêu cầu qua Engine API; daemon duy trì containers khi Compose CLI đã thoát.
2. Dockerfile xây image; Compose file khai báo nhiều service và tài nguyên; Engine API nhận yêu cầu quản lý object runtime.
3. Lệnh đầu là phiên bản Compose plugin; lệnh sau phản ánh phiên bản Docker client/server.
4. Có. Khi scale, `ps -q web` có thể in nhiều container IDs.
5. Compose ps lọc theo project được xác định từ file, `-p`/`name`/working directory và context; Docker ps có phạm vi toàn daemon.
6. `com.docker.compose.project` và `com.docker.compose.service`.
7. Không. `config -q` validate model, chưa chứng minh image tải được, port rảnh hay app healthy.
8. `.env` là nguồn interpolation; biến chỉ được cấp cho container khi service environment/env_file/image config yêu cầu.
9. `--env-file` cấp biến để Compose CLI nội suy; service `env_file` cấp environment cho container.
10. `restart` không tạo container với `Config.Env` mới; dùng `up`/recreate phù hợp.
11. `run` tạo one-off container mới, mặc định không publish service ports; `exec` chạy command trong container hiện có.
12. `stop` giữ container, `start` chỉ start container đã tạo, `up` create/recreate/start, `down` xóa project containers/networks.
13. Named volume có vòng đời độc lập; `down -v` chủ đích xóa thêm volume và dữ liệu bên trong.
14. Hai services ở cùng Docker network và dùng DNS service name/container port; không cần host port.
15. Không chắc. Runtime bind source thuộc host của daemon hoặc cơ chế chia sẻ file được nền tảng hỗ trợ.
16. Không. Healthcheck/dependency ordering chủ yếu giải quyết startup readiness; ứng dụng vẫn cần resilience khi dependency lỗi về sau.
17. Tên cố định và host port cố định có thể xung đột giữa replicas, làm scale thất bại.
18. Compose CLI không có multi-node scheduler/reconciler cluster tự động; cần kiến trúc điều phối thích hợp.
19. Không. Build tạo image; để áp image cần recreate/start container tương ứng qua `up` hoặc quy trình khác.
20. Xác định project/context; `docker compose config`; `docker compose ps -q`; `docker inspect` đọc Labels/Config.Env/Ports/Networks/Mounts; thử endpoint và logs.

## Tài liệu tham khảo chính thức

- [Docker Docs — How Compose works](https://docs.docker.com/compose/intro/compose-application-model/): application model, services, networks, volumes và CLI.
- [Docker Docs — Docker Compose CLI reference](https://docs.docker.com/reference/cli/docker/compose/): danh sách subcommands và global options.
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/): tạo, start, recreate và chế độ detach.
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/): phạm vi xóa container/network/volume.
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/): parse, merge, interpolate và render model.
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/): one-off containers, `--rm`, ports mặc định.
- [Docker Docs — docker compose exec](https://docs.docker.com/reference/cli/docker/compose/exec/): command trong container service đang chạy.
- [Docker Docs — Specify a project name](https://docs.docker.com/compose/how-tos/project-name/): `-p`, `COMPOSE_PROJECT_NAME`, `name` và precedence.
- [Docker Docs — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service DNS, default network và ports.
- [Docker Docs — Compose environment variables](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): interpolation và `--env-file`.
- [Docker Docs — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): thứ tự ưu tiên biến vào container.
- [Docker Docs — Compose service reference](https://docs.docker.com/reference/compose-file/services/): build, image, healthcheck, depends_on, ports, volumes và labels.
- [Docker Docs — Compose file version and name](https://docs.docker.com/reference/compose-file/version-and-name/): `version` lịch sử và `name` hiện hành.
- [Docker Docs — Docker contexts](https://docs.docker.com/engine/manage-resources/contexts/): kết nối local/remote daemon.
- [Docker Docs — Docker Engine API](https://docs.docker.com/reference/api/engine/): API quản lý resources Docker.
- [Docker Docs — Compose FAQ](https://docs.docker.com/compose/support-and-feedback/faq/): phân biệt `up`, `run`, `start`.

**Điểm cần nhớ:** `docker compose` là **Compose CLI/plugin** đọc và giải quyết **mô hình project/service**, sau đó yêu cầu **Docker Engine** tạo, chạy và quản lý container, network, volume thật. Khi debug, hãy phân biệt **cấu hình mong muốn trong YAML**, **cấu hình đã áp trong Docker Engine** và **hành vi đang quan sát từ service**. Dùng `config` để xác minh model, `up` để áp dụng, `ps/logs` để quan sát, `inspect` để kiểm chứng đối tượng thật; đặc biệt cẩn trọng với `-p`, Docker context, `restart` và `down -v`.


