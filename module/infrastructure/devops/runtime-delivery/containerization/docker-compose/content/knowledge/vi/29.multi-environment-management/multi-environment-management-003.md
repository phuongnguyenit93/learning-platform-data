# Quản lý nhiều môi trường

## Quản lý project name, cổng và dữ liệu để tránh chồng lấn

Khi phát triển ứng dụng nhiều container, một nhóm thường muốn chạy **dev** và **qa** cùng lúc trên một Docker host. Hai môi trường có thể dùng cùng Dockerfile và tệp **compose.yaml**, nhưng cần chạy với các container, network, cổng host và dữ liệu riêng. Nếu chỉ đổi tên môi trường trong biến **APP_ENV**, nhiều rủi ro vẫn tồn tại:

- Cả hai lệnh Compose vô tình dùng **cùng project name**, nên lệnh **up** của qa có thể cập nhật/recreate container đang phục vụ dev.
- Hai project name khác nhau, nhưng mỗi API đều publish **127.0.0.1:8080**, dẫn tới lỗi **port is already allocated**.
- Hai Redis có containers riêng nhưng cùng gắn **external volume**, volume có **name cố định** hoặc **cùng bind mount host**, làm dữ liệu bị trộn lẫn.
- Các dự án có network nội bộ riêng nhưng API vẫn trỏ tới **cùng database ngoài Docker**, dùng chung bucket hoặc credential.
- Một job CI quên **-p** hoặc dùng một tên cố định, rồi lệnh cleanup xóa nhầm container và volume của job khác.

Bài thuộc chương **Quản lý nhiều môi trường** của module **DEVOPS_DOCKER_COMPOSE**. Module hướng đến khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc, secrets và dữ liệu bền vững; mục tiêu là dựng stack phát triển/kiểm thử tích hợp có thể tái tạo và xử lý sự cố. Nội dung tập trung vào **ba ranh giới không thể thay thế lẫn nhau: project name, host port và dữ liệu**.

> **Nguyên tắc:** Compose project name giúp tách tài nguyên được Compose quản lý, nhưng **không tự cấp host port khác**, không tự tách **bind/external volumes** và không thay thế phân quyền. Mỗi môi trường cần được nhận diện, kiểm tra và dọn theo một cặp cấu hình nhất quán.

### 1. Mục tiêu

Sau bài học, bạn có thể:

1. Giải thích project name ảnh hưởng thế nào tới container, default network, tên volume và resource labels.
2. Xác định ưu tiên của **-p/--project-name**, **COMPOSE_PROJECT_NAME**, top-level **name** và tên thư mục mặc định.
3. Sử dụng một **compose.yaml** cho hai project độc lập **env-dev** và **env-qa**.
4. Cấu hình host ports **18081/18082** qua **--env-file** thay vì sao chép toàn bộ topology.
5. Phân biệt **--env-file** dùng khi Compose nội suy với **services.*.env_file** cấp biến cho process container.
6. Chứng minh hai API dùng cùng container port **8000**, hai Redis dùng cùng container port **6379** nhưng vẫn chạy song song.
7. Kiểm chứng volumes, networks và dữ liệu Redis độc lập bằng **docker compose ps**, **exec**, **network ls**, **volume ls**.
8. Giải thích vì sao tên cố định, external resource và bind mount có thể phá cô lập project.
9. Xác minh Docker context, project, host port, volume và database endpoint trước migration/backup/restore.
10. Tổ chức CI song song tránh xung đột tài nguyên và dọn môi trường đúng phạm vi.

### 2. Ba lớp cô lập phải kiểm tra riêng

| Lớp | Cơ chế điển hình | Project name có giúp tách không? | Điểm yếu |
|---|---|---|---|
| **Container/network/volume quản lý bởi Compose** | **-p env-dev**, **-p env-qa** | Có, nếu không đặt tên resource dùng chung | Tên cố định/external có thể vượt namespace |
| **Published host port** | 127.0.0.1:18081, 127.0.0.1:18082 | **Không** | Port/IP/protocol thuộc host chung |
| **Dữ liệu trong named volume** | cache_data để Compose tự đặt tên | Có, nếu volume thuộc project | Dùng lại cùng project thì dữ liệu vẫn tồn tại |
| **Bind mount host** | ./data:/data | **Không** | Hai project cùng cwd có thể trỏ cùng directory |
| **External volume/network** | external: true, name: shared_resource | **Không** | Resource được chia sẻ có chủ đích hoặc vô tình |
| **Image tag** | company/api:latest | Không bảo đảm | Tag image dùng chung trên Docker daemon |
| **Database/Redis cloud, bucket, queue** | DATABASE_URL, cloud endpoint | **Không** | Endpoint/credentials có thể giống nhau |
| **Secrets và quyền Docker Engine** | Secret file, daemon permissions | **Không phải ranh giới bảo mật** | Process/runner có quyền rộng hơn project |

Một project name đúng là điều kiện cần, **không phải toàn bộ kế hoạch cô lập**.

### 3. Compose project name là gì?

Một tệp đơn giản:

~~~yaml
services:
  api:
    build: ./api
  cache:
    image: redis:7-alpine
    volumes:
      - cache_data:/data

volumes:
  cache_data:
~~~

Khi dùng:

~~~bash
docker compose -p env-dev -f compose.yaml up -d
~~~

Compose thường đặt tên tài nguyên theo project, ví dụ:

~~~text
env-dev-api-1
env-dev-cache-1
env-dev_default
env-dev_cache_data
~~~

Cùng cấu hình nhưng **-p env-qa** tạo một nhóm khác:

~~~text
env-qa-api-1
env-qa-cache-1
env-qa_default
env-qa_cache_data
~~~

Cách viết tên container có thể khác theo phiên bản; **project labels** và kết quả **docker compose -p ... ps** mới là nguồn kiểm chứng chính. Khi không tùy chỉnh **volumes.cache_data.name** hoặc **external**, tên Docker volume mặc định được project-prefix.

Default network theo project cho phép mỗi API dùng hostname **cache** để tìm Redis **của chính project**; không cần hardcode IP. Project name không tạo một Docker daemon mới: host CPU/RAM, Docker Engine và những resource được công bố ra host vẫn có thể dùng chung.

### 4. Xác định project name: nguồn nào ưu tiên?

Thông thường, Compose xác định tên project theo thứ tự:

1. **-p** hoặc **--project-name** trên CLI.
2. Biến **COMPOSE_PROJECT_NAME**.
3. Trường **name** ở top-level của Compose model hiệu lực.
4. Tên thư mục project/working directory theo quy tắc chọn file.

Ví dụ:

~~~bash
docker compose -p env-dev -f compose.yaml up -d
~~~

Hoặc biến môi trường trên shell POSIX:

~~~bash
COMPOSE_PROJECT_NAME=env-qa docker compose -f compose.yaml up -d
~~~

Trên PowerShell:

~~~powershell
$env:COMPOSE_PROJECT_NAME = "env-qa"
docker compose -f compose.yaml up -d
Remove-Item Env:COMPOSE_PROJECT_NAME
~~~

Bài lab ưu tiên **-p tường minh trên mọi lệnh** nhằm loại bỏ phụ thuộc vào tên folder hoặc biến shell có thể còn tồn tại từ lần thao tác trước.

Tên project hợp lệ thường dùng chữ thường, số, dấu gạch nối hoặc gạch dưới; ký tự đầu là chữ/số. Chọn tên dễ nhận diện và duy nhất trên Docker Engine hiện tại, như **env-dev**, **env-qa**, **ci-12345-1**. Hai checkout CI có cùng tên thư mục có thể tạo cùng project mặc định nếu chạy trên một daemon; vì vậy CI không nên chỉ dựa vào tên thư mục.

### 5. Project khác nhau vẫn có thể tranh cổng host

Giả sử file Compose có:

~~~yaml
services:
  api:
    image: example/api:dev
    ports:
      - "127.0.0.1:8080:8000"
~~~

Hai lệnh:

~~~bash
docker compose -p env-dev up -d
docker compose -p env-qa up -d
~~~

vẫn yêu cầu cùng binding **host IP 127.0.0.1 + TCP port 8080** trên cùng Docker host. Docker không thể cấp một host binding cố định đó cho hai API containers theo cách publish thông thường, nên project chạy sau thường báo **port is already allocated**.

**Cách xử lý:** giữ container port **8000** cho cả hai, nhưng đặt host port khác: **18081** ở dev, **18082** ở qa. Redis chỉ cần Docker network, nên không publish cổng 6379 lên host.

| Khai báo cổng | Điều xảy ra |
|---|---|
| **127.0.0.1:18081:8000** | Host loopback 18081 đi vào API container port 8000 |
| **127.0.0.1:18082:8000** | Có thể chạy đồng thời với mapping trên |
| **8080:8000** | Có thể bind wildcard host interface, không tự an toàn |
| **0.0.0.0:8080:8000** | Publish qua các IPv4 interfaces, dễ mở rộng bề mặt truy cập |
| **expose: ["8000"]** | Chỉ mô tả cổng nội bộ, không publish host port |
| **ports: ["8000"]** | Để Docker cấp host port động, không có URL ổn định |

**Host loopback không phải authentication.** Dù giới hạn phạm vi truy cập từ host trong lab, nếu triển khai thực hãy thêm cơ chế xác thực, TLS/ingress và network policy phù hợp.

### 6. Một file topology chung, các giá trị môi trường khác nhau

Cấu trúc khuyến nghị:

~~~text
compose-multi-env-lab/
├── compose.yaml
├── api/
│   ├── Dockerfile
│   └── app.py
└── env/
    ├── dev.compose.env
    └── qa.compose.env
~~~

**compose.yaml** mô tả service, volume, healthcheck, dependency và cổng nội bộ. Hai tệp **env/*.compose.env** chỉ cung cấp giá trị cấu hình theo môi trường.

Các lệnh phải giữ đúng bộ ba:

~~~text
DEV
  -p env-dev
  --env-file env/dev.compose.env
  -f compose.yaml

QA
  -p env-qa
  --env-file env/qa.compose.env
  -f compose.yaml
~~~

Đặt **-p** trong cùng script/deployment definition với tên file env sẽ tránh lỗi thay giá trị môi trường nhưng vẫn thao tác trên project cũ.

### 7. Phân biệt --env-file và services.*.env_file

Ví dụ nội suy host port và biến runtime:

~~~yaml
services:
  api:
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV}"
    ports:
      - "127.0.0.1:${HOST_PORT:?Set HOST_PORT}:8000"
~~~

Lệnh:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml config
~~~

**--env-file** làm Compose lấy các biến để nội suy model, ví dụ **HOST_PORT**, **APP_ENV**.

Trường service **env_file**, ngược lại:

~~~yaml
services:
  api:
    env_file:
      - ./env/app-runtime.env
~~~

cấp các biến từ file vào **môi trường process container**. Nó không tự quyết định **project name** và không tự điều chỉnh **ports** trong model.

**Cảnh báo precedence:** Các biến export trong shell có thể ghi đè giá trị dùng cho interpolation từ **--env-file**. Nếu shell đang có **HOST_PORT=18081**, việc chọn file qa không tự bảo đảm port trở thành 18082. Kiểm tra **docker compose ... config** hoặc **config --environment** trước khi up.

**Không lưu password thật trong file lab.** Tệp env thông thường không tự mã hóa credentials; môi trường thật cần secret store/quyền hạn và tránh in giá trị nhạy cảm trong logs.

### 8. Lab: cùng một Compose model, hai API + hai Redis độc lập

#### 8.1. Điều kiện

Cần Docker Engine, Compose plugin v2, terminal/editor và Internet lần đầu để pull **python:3.12-slim** và **redis:7-alpine**. Host loopback TCP **18081** và **18082** phải chưa bị tiến trình khác chiếm. Tạo thư mục mới đúng cấu trúc mục 6; không dùng dữ liệu production.

~~~bash
docker version
docker compose version
docker info
~~~

Tất cả lệnh Compose dưới đây được thực hiện từ **compose-multi-env-lab**.

#### 8.2. Python API giao tiếp với Redis thực

Tạo **api/app.py**:

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


APP_ENV = os.environ.get("APP_ENV", "unknown")
CACHE_HOST = os.environ.get("CACHE_HOST", "cache")
CACHE_PORT = int(os.environ.get("CACHE_PORT", "6379"))
COUNTER_KEY = os.environ.get("COUNTER_KEY", "counter")


def redis_command(*parts):
    encoded = [str(part).encode("utf-8") for part in parts]
    packet = f"*{len(encoded)}\r\n".encode("ascii")
    for item in encoded:
        packet += f"${len(item)}\r\n".encode("ascii") + item + b"\r\n"

    with socket.create_connection((CACHE_HOST, CACHE_PORT), timeout=2) as conn:
        conn.settimeout(2)
        conn.sendall(packet)
        with conn.makefile("rb") as stream:
            prefix = stream.read(1)
            line = stream.readline().rstrip(b"\r\n")

            if prefix == b"+":
                return line.decode()
            if prefix == b":":
                return int(line)
            if prefix == b"$":
                size = int(line)
                if size == -1:
                    return None
                value = stream.read(size)
                if stream.read(2) != b"\r\n":
                    raise RuntimeError("Bad Redis response")
                return value.decode()
            raise RuntimeError("Redis request failed")


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path not in ("/", "/counter", "/health"):
            self.send_json(404, {"error": "not_found"})
            return

        try:
            if self.path == "/health":
                ok = redis_command("PING") == "PONG"
                self.send_json(
                    200 if ok else 503,
                    {"environment": APP_ENV, "healthy": ok},
                )
                return

            value = redis_command("GET", COUNTER_KEY)
            self.send_json(
                200,
                {
                    "environment": APP_ENV,
                    "counter_key": COUNTER_KEY,
                    "counter": 0 if value is None else int(value),
                    "cache_host": CACHE_HOST,
                },
            )
        except (OSError, RuntimeError, ValueError):
            self.send_json(503, {"error": "cache_unavailable"})

    def do_POST(self):
        if self.path != "/increment":
            self.send_json(404, {"error": "not_found"})
            return

        try:
            value = redis_command("INCR", COUNTER_KEY)
            self.send_json(
                200, {"environment": APP_ENV, "counter": value}
            )
        except (OSError, RuntimeError, ValueError):
            self.send_json(503, {"error": "cache_unavailable"})


if __name__ == "__main__":
    print(
        f"API environment={APP_ENV} listening 0.0.0.0:8000",
        flush=True,
    )
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

API hỗ trợ:

| Endpoint | Chức năng |
|---|---|
| **GET /health** | PING Redis thật, trả 200 khi sẵn sàng |
| **GET /** và **GET /counter** | Đọc counter trong Redis và trả nhãn APP_ENV |
| **POST /increment** | Tăng counter thông qua Redis INCR |

Code dùng Redis RESP tối giản nhằm tránh cài package ngoài, **không phải thư viện Redis production**. Ứng dụng minh họa không có authentication; chỉ dùng trong lab với cổng host loopback. Không mở endpoint ghi này ra Internet.

#### 8.3. Dockerfile

Tạo **api/Dockerfile**:

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY app.py .

EXPOSE 8000
CMD ["python", "-u", "app.py"]
~~~

**EXPOSE 8000** không tự publish host port; cả hai API containers có thể cùng nghe 8000 vì chúng ở network namespaces riêng.

#### 8.4. Compose model chung

Tạo **compose.yaml**:

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - cache_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    build:
      context: ./api
      dockerfile: Dockerfile
    environment:
      APP_ENV: "${APP_ENV:?Set APP_ENV}"
      CACHE_HOST: cache
      CACHE_PORT: "6379"
      COUNTER_KEY: "${COUNTER_KEY:?Set COUNTER_KEY}"
    ports:
      - "127.0.0.1:${HOST_PORT:?Set HOST_PORT}:8000"
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

volumes:
  cache_data:
~~~

Điểm cần quan sát:

1. **Không có top-level name**: tên project đến từ **-p**.
2. **Không có container_name**: Compose có thể đặt tên container theo project.
3. **Không có volumes.cache_data.name hoặc external**: Redis data volume được đặt tên theo project.
4. **Không có network name cố định**: mỗi project có default network riêng.
5. **Redis không có ports**: API trong cùng project kết nối **cache:6379** qua Docker DNS.
6. **API ports** được nội suy từ **HOST_PORT**, nhưng container port vẫn 8000.
7. **depends_on cache: service_healthy** giúp API chờ Redis ready lúc startup.
8. **healthcheck API** kiểm tra HTTP /health thực sự gọi Redis.

Named volume giúp Redis giữ dữ liệu qua container recreate/down thông thường, nhưng **không phải backup**.

#### 8.5. Tệp giá trị dev và qa

Tạo **env/dev.compose.env**:

~~~dotenv
APP_ENV=dev
HOST_PORT=18081
COUNTER_KEY=dev:visits
~~~

Tạo **env/qa.compose.env**:

~~~dotenv
APP_ENV=qa
HOST_PORT=18082
COUNTER_KEY=qa:visits
~~~

Đây là giá trị không nhạy cảm. **COUNTER_KEY khác nhau chỉ là dấu vết phụ trợ**; sự tách dữ liệu quan trọng hơn nằm ở hai Redis instances và **named volumes khác nhau**.

### 9. Preflight: so sánh hai mô hình hiệu lực

Dev:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml config --quiet
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml config
~~~

Qa:

~~~bash
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml config --quiet
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml config
~~~

Kỳ vọng:

| Thuộc tính | Dev | Qa |
|---|---|---|
| Project name | **env-dev** | **env-qa** |
| API APP_ENV | **dev** | **qa** |
| API host binding | **127.0.0.1:18081** | **127.0.0.1:18082** |
| API internal port | **8000** | **8000** |
| Redis internal DNS | **cache:6379** | **cache:6379** |
| COUNTER_KEY | **dev:visits** | **qa:visits** |
| Logical volume key | **cache_data** | **cache_data** |
| Docker volume name dự kiến | **env-dev_cache_data** | **env-qa_cache_data** |

Lệnh **config --quiet** chỉ xác nhận cú pháp và model hợp lệ; nó **không kiểm tra cổng host có trống** và không khởi động container. **config** cho thấy các biến đã nội suy; với môi trường thật, tránh lưu output chứa secrets vào logs.

Nếu Compose plugin hỗ trợ:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml config --environment
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml config --environment
~~~

Dùng để kiểm tra **các biến môi trường phục vụ nội suy**, đặc biệt khi shell có HOST_PORT/APP_ENV cũ. Biến shell được export có thể có ưu tiên cao hơn giá trị file **--env-file**. Hãy sửa nguồn biến sai trước khi up.

### 10. Khởi động dev

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml up -d --build
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml ps -a
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml logs --tail=40 cache api
~~~

Sau khi Redis/API healthy:

~~~bash
curl -i http://127.0.0.1:18081/health
curl -i http://127.0.0.1:18081/
~~~

Ví dụ JSON của GET / trên project hoàn toàn mới:

~~~json
{
  "environment": "dev",
  "counter_key": "dev:visits",
  "counter": 0,
  "cache_host": "cache"
}
~~~

**Nếu counter không bằng 0**, có thể volume **env-dev_cache_data** đã tồn tại từ lần chạy trước. Không tự xóa volume khi chưa xác nhận; trạng thái không rỗng có thể là persistence hoạt động đúng.

### 11. Khởi động qa đồng thời, không dừng dev

~~~bash
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml up -d --build
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml ps -a
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml logs --tail=40 cache api
~~~

Gọi hai host ports:

~~~bash
curl http://127.0.0.1:18081/counter
curl http://127.0.0.1:18082/counter
~~~

Ở lần chạy mới với volumes rỗng, dev trả **environment=dev, counter=0**, còn qa trả **environment=qa, counter=0**. **Hai project cùng có service tên cache vẫn không nhầm Redis** vì default networks khác nhau.

### 12. Kiểm chứng dữ liệu không chồng lấn

Chỉ tăng counter ở dev:

~~~bash
curl -i -X POST http://127.0.0.1:18081/increment
curl http://127.0.0.1:18081/counter
curl http://127.0.0.1:18082/counter
~~~

Kỳ vọng từ trạng thái sạch:

| Phép đo | Dev | Qa |
|---|---|---|
| Ban đầu | 0 | 0 |
| Sau một POST vào dev | **1** | **0** |
| Sau một POST riêng vào qa | **1** | **1** |

Gửi POST qa rồi kiểm tra:

~~~bash
curl -i -X POST http://127.0.0.1:18082/increment
curl http://127.0.0.1:18081/counter
curl http://127.0.0.1:18082/counter
~~~

**Quan trọng:** Hai counter cuối cùng cùng bằng 1 không nghĩa dùng chung storage; bằng chứng là **thao tác ở project này không làm counter project kia thay đổi**.

Có thể đọc trực tiếp key dev và qa bằng Redis CLI bên trong đúng service/container:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml exec -T cache redis-cli GET dev:visits
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml exec -T cache redis-cli GET qa:visits
~~~

Kiểm tra key của môi trường kia:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml exec -T cache redis-cli GET qa:visits
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml exec -T cache redis-cli GET dev:visits
~~~

Kỳ vọng các key không thuộc môi trường đó là **nil** nếu chúng chưa từng được tạo. Đây là một phép kiểm tra hữu ích, nhưng muốn xác nhận toàn bộ isolation còn cần kiểm tra mounts/volumes và external endpoints.

### 13. Kiểm tra resource ownership bằng labels

Xem từng project:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml ps -a
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml ps -a
~~~

Xem networks:

~~~bash
docker network ls --filter label=com.docker.compose.project=env-dev
docker network ls --filter label=com.docker.compose.project=env-qa
~~~

Xem volumes:

~~~bash
docker volume ls --filter label=com.docker.compose.project=env-dev
docker volume ls --filter label=com.docker.compose.project=env-qa
~~~

Trong lab, tên dự kiến:

~~~text
env-dev_default
env-qa_default
env-dev_cache_data
env-qa_cache_data
~~~

Tên resource thực tế cần xác nhận từ Docker CLI; **đừng tự đoán tên để chạy lệnh xóa volume**.

Kiểm tra DNS Redis từ API dev:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml exec -T api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Tương tự qa:

~~~bash
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml exec -T api python -c "import socket; print(socket.gethostbyname('cache'))"
~~~

Docker IP có thể khác và thay đổi sau recreate. Tiếp tục dùng **service DNS cache**, không hardcode địa chỉ trong cấu hình ứng dụng.

### 14. Thử persistence: down/up không reset dữ liệu

Chỉ dừng dev:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml down
~~~

Qa vẫn đang chạy; kiểm tra:

~~~bash
curl http://127.0.0.1:18082/counter
~~~

Sau đó khởi động lại dev cùng project:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml up -d
curl http://127.0.0.1:18081/counter
~~~

Giá trị counter dev **vẫn còn** vì **down** không xóa named volume. Đây là tính bền vững qua lifecycle container, **không phải bản sao lưu**. Với dữ liệu quan trọng, cần backup/restore, retention và recovery plan riêng.

### 15. Những cấu hình làm hai project vẫn dùng chung tài nguyên

#### 15.1. Volume có name cố định

~~~yaml
# Anti-pattern nếu cần dữ liệu độc lập.
volumes:
  cache_data:
    name: shared_cache_data
~~~

Khi khai báo tên Docker volume cố định, Compose không còn tự project-prefix cho volume đó. Hai project có thể tham chiếu cùng volume hoặc gặp vấn đề ownership tùy cấu hình. Với Redis/PostgreSQL, **không gắn cùng live data directory vào hai server processes**: có nguy cơ corrupt dữ liệu và mất tính nhất quán.

**Giải pháp:** Bỏ **name** và để Compose cấp tên theo project, hoặc đặt tên thực sự riêng từng môi trường và kiểm tra cẩn thận.

#### 15.2. External volume

~~~yaml
# Chỉ dùng khi chia sẻ dữ liệu được thiết kế có chủ đích.
volumes:
  cache_data:
    external: true
    name: shared_cache_data
~~~

Resource **external** nằm ngoài lifecycle sở hữu thông thường của một project. Điều này có thể hữu ích cho một shared resource do team vận hành, nhưng không thích hợp nếu mục tiêu là database state độc lập cho dev/qa.

#### 15.3. Bind mount chung directory

~~~yaml
services:
  cache:
    image: redis:7-alpine
    volumes:
      - ./data:/data
~~~

Nếu hai lệnh dùng cùng thư mục project, **./data** thường trỏ tới cùng directory host. Đổi **-p** không tự chuyển thành **./env-dev-data** và **./env-qa-data**. Dùng named volume project-scoped hoặc đường dẫn host riêng đã xác minh.

#### 15.4. container_name cố định

~~~yaml
services:
  api:
    image: example/api:dev
    container_name: my-api
~~~

Tên container Docker cố định phải duy nhất trên daemon. Hai project cùng có **container_name: my-api** có thể xung đột, dù project khác nhau. Ngoài ra service có container_name cố định cũng không scale nhiều replicas bình thường. Nên để Compose tự đặt tên.

#### 15.5. Network name cố định hoặc external network

~~~yaml
networks:
  default:
    name: shared_bridge
~~~

Đặt tên network cố định bỏ cơ chế project-prefix; Compose có thể cảnh báo hoặc từ chối khi resource thuộc project khác. Nếu cố ý dùng **external network** chung, các containers từ các projects có thể ở chung network và service aliases cần được quản lý để không mơ hồ. Với dev/qa cần cách ly, giữ **default network** riêng do Compose tự tạo.

#### 15.6. Image tag dùng chung

~~~yaml
services:
  api:
    image: company/api:latest
    build: ./api
~~~

Tên image/tag là phạm vi Docker daemon, không tự project-prefix khi đã khai báo **image** cố định. Một project build lại tag dùng chung có thể thay artifact mà project kia dùng khi recreate. Cần tag theo commit/digest, quản lý registry và deployment approvals. Trong lab, chúng ta **không khai báo image cố định cho api**.

### 16. Database và secrets ở ngoài Compose vẫn có thể chồng lấn

Cấu hình:

~~~yaml
services:
  api:
    environment:
      DATABASE_URL: "${DATABASE_URL:?Set DATABASE_URL}"
~~~

có thể khiến cả dev/qa kết nối cùng PostgreSQL cloud nếu hai môi trường nhận **cùng DATABASE_URL**. Project name không thay endpoint.

Tương tự, cần kiểm tra:

- Object storage bucket/prefix, message queue/topic và Redis hosted.
- Credentials cloud, file-backed Compose secrets và SSH/Kubernetes contexts.
- Backup directory trên host hoặc repository backup dùng chung tên file.
- DNS và external network connect tới cùng tài nguyên.
- Docker context/daemon: một lệnh CLI có thể nhắm remote host khác người vận hành nghĩ.

Trước migration/restore, **không chỉ xem APP_ENV=qa** trong response. Phải xác nhận server, database, schema, credential scope và recovery point.

### 17. Tránh sai project khi đổi env file

Ví dụ đúng:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml up -d
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml up -d
~~~

Ví dụ sai về ý định:

~~~bash
# KHÔNG chạy nếu mục tiêu là thêm một project qa riêng.
docker compose --env-file env/qa.compose.env -p env-dev -f compose.yaml up -d
~~~

Lệnh sai vẫn nhắm **env-dev**. Compose có thể recreate service dev theo biến qa mới, **nhưng vẫn dùng volume env-dev_cache_data**. App in nhãn qa trong JSON không chứng minh đang dùng volume/dữ liệu qa. Giữ **-p**, **--env-file**, **-f** thành một tổ hợp không tách rời trong workflow.

Tương tự, lệnh dùng:

~~~bash
# CHỈ minh họa xung đột, không cần chạy thử.
docker compose --env-file env/dev.compose.env -p another-dev -f compose.yaml up -d
~~~

có thể tranh **host 18081** với project env-dev đang chạy vì dùng cùng file giá trị dev. Project name khác **không cấp host port khác**.

### 18. CI song song: project name riêng chưa đủ

Trong CI trên cùng Docker daemon, mỗi job có thể đặt:

~~~text
ci-<pipeline-id>-<job-id>-<attempt>
~~~

Tên phải được chuẩn hóa thành project name hợp lệ, không trùng nhau trong cùng daemon. Ví dụ Bash minh họa, chỉ chạy khi CI cung cấp hai biến đầu vào thực tế:

~~~bash
project="ci-${CI_PIPELINE_ID}-${CI_JOB_ID}"
docker compose --env-file env/qa.compose.env -p "$project" -f compose.yaml config --quiet
~~~

Nhưng nếu mọi job vẫn publish **HOST_PORT=18082**, chúng vẫn xung đột. Để chạy test song song:

1. **Ưu tiên test runner nằm trong cùng Compose network**, gọi API bằng **http://api:8000** mà không publish host port.
2. Nếu test phải chạy từ host, dùng host port **được cấp động** và tra qua **docker compose port**.
3. Hoặc dùng **Docker daemon/runner riêng từng job** nếu test cần cổng cố định.
4. Không dùng **container_name**, fixed network/volume name hoặc external paths không chủ đích.
5. Dọn đúng project khi job hoàn tất; nếu test có thể reset và volume không chứa data cần giữ, có thể cân nhắc **down --volumes** sau xác minh.

Một ví dụ long syntax để Docker cấp host port động trong **một cấu hình CI riêng**:

~~~yaml
services:
  api:
    ports:
      - target: 8000
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Trường **published** được bỏ trống để runtime cấp một host port khả dụng, theo phiên bản Compose/Engine hỗ trợ. **Không ghép thêm ví dụ này vào compose.yaml lab đang có host port cố định**, vì cơ chế merge của danh sách ports có thể khiến cả hai mappings cùng tồn tại. CI nên có model được chọn/chỉnh rõ và kiểm tra **config** trước khi chạy.

Lệnh tra port với project/file thật:

~~~bash
docker compose -p ci-example -f compose.ci.yaml port api 8000
~~~

Đây là ví dụ cú pháp; **compose.ci.yaml không phải file được tạo trong lab**. Host port động phù hợp debug/test, không phải URL ổn định cho production.

### 19. Điều gì xảy ra khi down và thay project name?

| Thao tác | Data volume mặc định | Cảnh báo |
|---|---|---|
| **up -d cùng -p** | Dùng lại volume đã tạo | Dữ liệu test không tự reset |
| **up -d khác -p** | Có volume khác theo project | Tăng storage, cần cleanup |
| **down** | Thường giữ named volume | Data vẫn tồn tại sau container/network bị xóa |
| **down --volumes** | Xóa volumes thuộc phạm vi lệnh theo Compose | Có thể làm mất dữ liệu nếu nhắm nhầm |
| **volume prune** | Có thể xóa nhiều volumes ngoài project | Không dùng để dọn một môi trường |
| **Mount volume external/name cố định** | Có thể dùng chung dù -p khác | Không được tính là data isolation |

Với Redis/PostgreSQL chứa dữ liệu thật, backup cần bao gồm **đúng database, version, credentials/roles và dữ liệu ngoài database**; đừng coi named volume đã tồn tại là một bản sao lưu. Khi phục hồi, cần dùng môi trường target riêng và kiểm tra trước khi ghi đè nguồn.

### 20. Trước migration hoặc restore phải xác minh đích

Một danh sách kiểm tra thực tế:

| Câu hỏi | Cần xác nhận |
|---|---|
| **Docker context nào?** | Host local, staging hay production |
| **Project name nào?** | -p chính xác, không dùng nhầm giá trị shell |
| **File set nào?** | -f base/override và thứ tự merge |
| **Env file và shell vars nào?** | Giá trị nội suy thực tế sau config |
| **Container/service nào?** | Tên service và labels thuộc project |
| **Database endpoint nào?** | Host, port, database, schema, credential scope |
| **Volume nào?** | Named project-scoped hay external/bind dùng chung |
| **Backup nào?** | Timestamp, checksum, restore test, RPO/RTO |
| **Lệnh có phá dữ liệu?** | down --volumes, rm, migration hoặc restore đè |
| **Ai phê duyệt?** | Người/nhóm sở hữu môi trường và dữ liệu |

**Bắt đầu bằng xác minh, không bắt đầu bằng xóa volume.** Một API hiển thị **environment=qa** chỉ phản ánh biến ứng dụng, không chứng minh cloud database/volume bên dưới đã được chọn đúng.

### 21. Troubleshooting

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Chạy qa làm dev thay config | Dùng cùng project name | Kiểm tra **-p** và COMPOSE_PROJECT_NAME |
| **port is already allocated** | Hai project cùng host port | Chọn HOST_PORT khác hoặc bỏ host publish |
| Config qa lại hiện 18081 | Shell HOST_PORT override env file | Kiểm tra **config --environment** và biến shell |
| API dev hiển thị qa | Sai cặp -p/--env-file | Xem model, container và project labels |
| Qa thấy dữ liệu dev | External volume, bind host hoặc DB URL chung | Xác minh mounts và endpoint thật |
| Volume names không có project prefix | name cố định hoặc external | Bỏ shared name khi cần tách dữ liệu |
| Redis data directory bị ghi đồng thời | Nhiều server processes chung volume/path | Dừng mô hình sai, đánh giá integrity và restore |
| Container name conflict | container_name hardcode | Để Compose đặt container name |
| Network alias trùng gây kết nối sai | External network chung | Tách networks hoặc phân biệt alias |
| Đổi -p khiến counter quay về 0 | Dùng volume mới | Hành vi mong đợi với project mới |
| Down/up nhưng counter giữ nguyên | Named volume được giữ | Hành vi persistence đúng |
| Docker image dev ghi đè qa tag | image: company/api:latest chung | Dùng digest/commit tagging |
| Redis healthy nhưng API lỗi | App env, service DNS hoặc healthcheck | Xem logs, config, DNS trong container |
| CI project riêng nhưng vẫn clash | Host ports hoặc host bind/external dùng chung | Test network-only, port động hoặc daemon riêng |
| Host quá tải khi chạy hai stacks | CPU/RAM/ổ đĩa chung | Capacity planning, limits, cleanup có chủ đích |
| Backup qa ghi đè backup dev | Dùng chung host path/file name | Tách backup path, prefix và retention |
| **down -v** xóa data sai | Dọn nhầm project | Xác minh project/volume, lưu backup trước |

Quy trình chẩn đoán nên đi theo thứ tự: **Docker context → -p → --env-file → -f → config → ps/logs → port binding → network/volume labels → external endpoints**. Chỉ sau khi xác định đúng nguồn lỗi mới nên recreate, sửa config hoặc cleanup.

### 22. Những sai lầm cần tránh

**Sai lầm 1: Dùng tên thư mục làm project cho mọi môi trường.** Hai job hoặc hai lệnh từ cùng thư mục có thể thao tác cùng project. Dùng -p có chủ đích.

**Sai lầm 2: Cho rằng project name khác đã đủ cô lập.** Host port, external resources, credentials và image tags vẫn có thể chung.

**Sai lầm 3: Cả hai Redis dùng một bind mount ./data:/data.** Project khác nhau không làm đường dẫn host tự thay đổi; với datastores đang ghi, điều này đặc biệt nguy hiểm.

**Sai lầm 4: Đặt container_name: api cho dễ nhớ.** Tên cố định tạo va chạm toàn daemon; tên service DNS vốn đủ cho đa số ứng dụng.

**Sai lầm 5: Dùng volumes.cache_data.name: shared_cache_data trong cả dev và qa.** Tên volume cố định bypass project prefix.

**Sai lầm 6: Nghĩ đổi APP_ENV sang qa có nghĩa đã chuyển sang database qa.** Biến môi trường là nhãn/cấu hình ứng dụng; phải xem endpoint dữ liệu thực tế.

**Sai lầm 7: Mọi CI job đều publish 8080 nhưng dùng -p khác nhau.** Host port không được namespaced theo project.

**Sai lầm 8: Down --volumes để làm mới một lỗi network.** Đó là hành động có thể phá dữ liệu, không phải cách sửa port hoặc DNS.

**Sai lầm 9: Dùng cùng company/api:latest cho build và deploy mọi nơi.** Tag mutable có thể gây drift, nhất là khi CI/qa/dev cùng daemon.

**Sai lầm 10: Lưu cả credentials trong file env được commit.** Cần tách secrets, phân quyền và kiểm soát log phù hợp.

### 23. Bài tập thực hành

**Bài 1 — Resource ownership.** Cùng compose.yaml với api/cache/cache_data nhưng chạy với -p env-dev và -p env-qa. Những tên network/volume nào được tạo theo mặc định? Cấu hình nào phá project prefix?

**Bài 2 — Thứ tự ưu tiên project.** Shell có COMPOSE_PROJECT_NAME=old, Compose có top-level name: sample, còn CLI có -p env-dev. Project nào được chọn? Giải thích.

**Bài 3 — Cổng host.** Cả dev/qa đều dùng ports: ["8080:8000"]. Vì sao -p khác nhau vẫn không chạy được song song trên cùng IP host? Hãy thay bằng hai host ports khác.

**Bài 4 — Nội suy.** Phân biệt --env-file env/dev.compose.env với services.api.env_file. Tại sao một biến HOST_PORT đã export trong shell có thể làm QA dùng sai cổng?

**Bài 5 — Chạy song song.** Viết đầy đủ hai lệnh up -d --build cho env-dev và env-qa. Nêu các lệnh config cần chạy trước.

**Bài 6 — Counter độc lập.** Từ trạng thái sạch, POST vào dev một lần. API dev và qa sẽ trả counter bao nhiêu? Dùng curl chứng minh.

**Bài 7 — DNS cache.** Vì sao hai API cùng dùng hostname cache nhưng không nhầm Redis khi chúng có default networks riêng?

**Bài 8 — Data persistence.** Dừng dev bằng down rồi up lại cùng project. Counter có giữ nguyên không? Điều này đã phải là backup chưa?

**Bài 9 — Fixed volume name.** Hai project cùng cấu hình cache_data.name: shared_cache_data. Nêu nguy cơ nếu hai Redis containers cùng dùng volume chứa live data.

**Bài 10 — Bind directory.** Cả hai dùng ./data:/data trong cùng project directory. Vì sao -p không cô lập đường dẫn host? Đề xuất hai cách sửa.

**Bài 11 — container_name.** Vì sao container_name: my-api cản hai project chạy cùng service trên một daemon? Giải pháp là gì?

**Bài 12 — Cloud database.** Dev/qa có containers Redis riêng nhưng cùng DATABASE_URL production. Điều gì xảy ra nếu qa chạy migration? Phải xác minh gì?

**Bài 13 — CI song song.** Hai jobs có project name riêng nhưng cùng HOST_PORT=18082. Nêu ba giải pháp giảm host port conflict.

**Bài 14 — Image tags.** Vì sao company/api:latest có thể khiến môi trường này nhận image được build bởi môi trường khác? Đề xuất tagging theo commit/digest.

**Bài 15 — Cleanup an toàn.** Viết lệnh down chỉ cho qa. Trong hoàn cảnh nào có thể xóa volumes của project test và vì sao không nên làm vậy với database có dữ liệu cần giữ?

**Bài 16 — Khắc phục sai config.** Một kỹ sư dùng env/qa.compose.env nhưng -p env-dev, API trả nhãn qa. Hãy mô tả cách chẩn đoán project/volume thực tế.

### 24. Checklist trước khi hoàn thành

- [ ] Tôi giải thích được project name ảnh hưởng container, network và named volume do Compose quản lý.
- [ ] Tôi dùng **-p** tường minh trong các lệnh quan trọng.
- [ ] Tôi biết thứ tự ưu tiên project name và không phụ thuộc mù quáng vào tên thư mục.
- [ ] Tôi phân biệt project name và service name.
- [ ] Tôi phân biệt **--env-file** và **services.*.env_file**.
- [ ] Tôi đã kiểm tra biến nội suy hiệu lực bằng **config**.
- [ ] Tôi biết shell variables có thể ghi đè env file.
- [ ] Tôi hiểu host port thuộc host, không thuộc project namespace.
- [ ] Tôi chọn host ports khác nhau cho hai môi trường chạy song song.
- [ ] Tôi không publish Redis port khi chỉ dùng mạng nội bộ.
- [ ] Tôi chạy được hai API+Redis stacks với -p env-dev/env-qa.
- [ ] Tôi xác minh dev counter thay đổi không làm qa counter đổi.
- [ ] Tôi biết named volume mặc định được prefix theo project.
- [ ] Tôi tránh dùng chung bind host directory cho database state.
- [ ] Tôi không dùng shared/external volume nếu cần dữ liệu độc lập.
- [ ] Tôi tránh container_name cố định trong multi-environment stack.
- [ ] Tôi tránh external networks/aliases không chủ đích.
- [ ] Tôi biết image tag và cloud DB ngoài Docker không được -p cô lập.
- [ ] Tôi biết down giữ named volumes, còn down --volumes có thể xóa dữ liệu.
- [ ] Tôi hiểu project name không phải security boundary.
- [ ] Tôi kiểm tra Docker context, database endpoint, backup trước migration/restore.
- [ ] Tôi biết CI cần project unique và chiến lược host port/data unique.
- [ ] Tôi có thể dọn từng project mà không ảnh hưởng project còn lại.

### 25. Dọn lab đúng project

Dừng và gỡ container/network của dev:

~~~bash
docker compose --env-file env/dev.compose.env -p env-dev -f compose.yaml down
~~~

Dừng và gỡ container/network của qa:

~~~bash
docker compose --env-file env/qa.compose.env -p env-qa -f compose.yaml down
~~~

**Không thêm --volumes nếu cần giữ dữ liệu Redis.** Các named volumes thường vẫn còn sau lệnh down, nên lần chạy sau cùng project có thể thấy counter cũ. Muốn reset dữ liệu cho lần test mới, dùng một project test mới hoặc quy trình xóa đúng volume test sau khi kiểm tra ownership và xác nhận không có dữ liệu cần giữ. Không dùng prune/down -v thiếu kiểm tra trên Docker host có nhiều môi trường.

Nếu chỉ muốn dừng qa mà giữ dev, **chỉ chạy lệnh với -p env-qa**. Nếu host port vẫn bị chiếm, tìm đúng container/process khác đang giữ cổng; đừng xóa volume dữ liệu để “giải phóng cổng”.

**Kết quả mong đợi:** Bạn dựng được **dev và qa cùng lúc** với project names khác nhau, host ports khác nhau và Redis named volumes độc lập; tự kiểm chứng được rằng dữ liệu của một bên không bị request bên kia thay đổi. Bạn cũng biết rằng **-p không tự cô lập bind/external resources, image tags, host ports hoặc cloud endpoints**, từ đó giảm nguy cơ chồng lấn và xóa nhầm dữ liệu khi phát triển, kiểm thử tích hợp và triển khai.
