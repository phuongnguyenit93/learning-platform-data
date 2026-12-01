# Tổ chức lệnh khởi động, kiểm tra và dọn môi trường cho thành viên mới trong Docker Compose

Khi gia nhập một dự án, lập trình viên thường nhận được một câu hướng dẫn ngắn: “Chạy Docker Compose lên rồi thử ứng dụng”. Nhưng các bước cần thiết có thể còn thiếu: phải đứng trong thư mục nào, kiểm tra Docker đã chạy chưa, chọn đúng project và profile ra sao, chờ database khỏe mạnh thế nào, chạy integration test bằng lệnh nào, và **dừng container mà vẫn giữ dữ liệu** bằng cách nào?

Nếu mỗi người tự đoán, cùng một repository có thể sinh ra nhiều quy trình khác nhau. Một người dùng `docker compose down` để kết thúc ngày, người khác dùng `down -v` rồi mất toàn bộ dữ liệu phát triển; một người kiểm tra API từ host, người khác gọi `localhost` bên trong container và gặp lỗi kết nối. Đó không chỉ là vấn đề hướng dẫn onboarding mà là vấn đề **vận hành môi trường phát triển có thể tái tạo**.

Bài học thuộc chương **Quy trình phát triển** trong module **DEVOPS_DOCKER_COMPOSE**. Ta sẽ thiết kế một **runbook** gồm ba nhóm thao tác chính: **khởi động**, **kiểm tra** và **dọn môi trường**, áp dụng cho stack nhiều service có network, named volume, biến môi trường, healthcheck, dependency và test profile. Bài thực hành dựng một Python HTTP API dùng Redis làm kho dữ liệu thử nghiệm và một container chạy kiểm thử tích hợp, sau đó kiểm chứng dữ liệu vẫn còn qua `down`/`up`.

## 1. Mục tiêu và quy ước cho cả nhóm

Sau bài này, bạn có thể:

1. Viết một hướng dẫn onboarding gồm **điều kiện tiên quyết**, vị trí chạy lệnh, kiểm tra cấu hình, khởi động, xác minh, test, xem log, dừng và dọn môi trường.
2. Dùng `docker compose config --quiet` và `docker compose up -d --wait` để kiểm tra cấu hình, khởi động có kiểm soát và chờ service đạt trạng thái phù hợp.
3. Phân biệt `ps`, `logs`, `exec`, `run --rm`, `restart` và `up -d` để không dùng sai lệnh.
4. Phân biệt **service khỏe mạnh**, **đường truy cập HTTP**, **kết nối service-to-service** và **kiểm thử tích hợp**.
5. Tổ chức biến cấu hình không nhạy cảm qua `.env.example`, không nhầm `.env` với secret manager.
6. Giữ dữ liệu trong named volume khi dùng `stop` hoặc `down`, nhận biết nguy cơ mất dữ liệu của `down -v`.
7. Chọn cách tái tạo riêng một service khi sửa mã nguồn, environment, port hoặc image.
8. Xây một giao diện lệnh ổn định cho cả nhóm qua README và, nếu phù hợp, Makefile/script.
9. Giải quyết các lỗi onboarding thường gặp: Docker daemon chưa chạy, cổng bị chiếm, thiếu file bind, healthcheck fail, sai thư mục, profile hoặc project name.

**Hợp đồng vận hành đề xuất:** mọi thành viên dùng **cùng một tài liệu lệnh**, biết rõ lệnh nào **an toàn với dữ liệu** và lệnh nào chỉ được phép chạy sau khi chủ động xác nhận reset môi trường.

## 2. Chia quy trình thành bốn giai đoạn có thể kiểm tra

```mermaid
flowchart LR
    A["Preflight: công cụ + cấu hình"] --> B["Start: tạo service và chờ healthy"]
    B --> C["Verify: trạng thái + HTTP + integration test"]
    C --> D["Stop / Down: dọn container, giữ dữ liệu"]
    D --> B
```

| Giai đoạn | Mục đích | Lệnh trọng tâm | Đầu ra cần xác nhận |
| --- | --- | --- | --- |
| **Preflight** | Chắc chắn đang thao tác với đúng môi trường | `docker compose version`, `config --quiet` | Có Docker Compose, YAML hợp lệ |
| **Start** | Dựng stack theo cấu hình đã xác nhận | `docker compose up -d --wait` | Service đang chạy/healthy |
| **Verify** | Kiểm tra service **thật sự dùng được** | `ps`, `logs`, HTTP request, `run --rm check` | API trả đúng, bài test pass |
| **Stop / Clean** | Giải phóng tài nguyên không còn dùng | `stop` hoặc `down` | Container dừng/xóa đúng phạm vi, dữ liệu cần giữ vẫn còn |

Cách tổ chức này tốt hơn một lệnh “start” khổng lồ vì **mỗi bước có tiêu chí PASS/FAIL**. Khi fail, thành viên mới có thể chỉ ra đang mắc ở tool, cấu hình, startup, network hay ứng dụng thay vì đoán.

### 2.1. Ba mức dọn môi trường phải có tên khác nhau

- **Tạm dừng:** `docker compose stop` — giữ container và các volume để `start` lại.
- **Gỡ stack nhưng giữ dữ liệu:** `docker compose down` — xóa container/network do project quản lý, **không** xóa named volume theo mặc định.
- **Reset dữ liệu phát triển:** `docker compose down -v` — có thể **xóa named volumes thuộc project** và anonymous volumes liên quan; phải là một thao tác được xác nhận rõ ràng, **không** thuộc cleanup hằng ngày.

Đặt tên lệnh rõ ràng là một biện pháp giảm lỗi vận hành. Không nên tạo một shortcut tên `clean` mà âm thầm thực hiện `down -v`.

## 3. Preflight: điều kiện trước khi chạy Compose

Mọi hướng dẫn onboarding nên bắt đầu bằng **vị trí chạy** và **phiên bản công cụ**.

### 3.1. Kiểm tra Docker Engine và Compose plugin

Trong terminal:

```bash
docker version
docker compose version
docker info
```

Kỳ vọng:

- `docker version` truy cập được **server/daemon**, không chỉ in phiên bản client.
- `docker compose version` nhận diện plugin Compose v2 sử dụng cú pháp `docker compose` (có khoảng trắng).
- `docker info` không báo lỗi kết nối Docker daemon.

Nếu Docker Desktop chưa mở hoặc Docker Engine chưa chạy, các lệnh `up` có thể báo `Cannot connect to the Docker daemon` hoặc lỗi pipe/socket tương đương. Cần sửa **runtime Docker** trước khi sửa file Compose.

**Không yêu cầu tất cả dùng cùng hệ điều hành**, nhưng nên thống nhất phiên bản Compose **tối thiểu** mà project hỗ trợ và ghi những tùy chọn phụ thuộc phiên bản, chẳng hạn `up --wait`, `profiles` hoặc `bind.create_host_path: false`. Nếu CLI hiện tại không hỗ trợ `--wait`, có thể chạy `up -d` rồi chủ động quan sát health state bằng `ps` và kiểm thử ứng dụng.

### 3.2. Đứng đúng thư mục dự án

Ví dụ cấu trúc:

```text
compose-onboarding-lab/
├── compose.yaml
├── app.py
├── .env.example
├── .gitignore
└── README.md                 # Nội dung runbook cho nhóm
```

Các lệnh trong bài được chạy **ở thư mục chứa `compose.yaml`**, trừ khi ghi rõ khác. Nếu chạy ở thư mục sai, Compose có thể báo không tìm thấy tệp cấu hình hoặc dùng nhầm một project khác.

Với repository thật, README nên ghi một đường dẫn rõ ràng, ví dụ “từ thư mục `dev-stack/` chạy các lệnh dưới đây”. Tránh bắt người mới tự đoán `docker-compose.yml` hay `compose.yaml` nằm ở đâu.

Nếu cần chạy từ thư mục khác, chỉ định file tường minh:

```bash
docker compose -f path/to/compose.yaml config --quiet
```

Khi dùng `-f`, đặc biệt nếu có nhiều file override, cần thống nhất quy tắc đường dẫn tương đối và project directory. Không ghép tùy tiện file từ nhiều nơi khi chưa kiểm tra cấu hình cuối cùng.

### 3.3. Ghi rõ project name và cổng host

Docker Compose gom container, network và volume theo **project name**. Một file Compose có thể đặt:

```yaml
name: compose-onboarding-lab
```

Khi mọi người chạy Docker trên **máy riêng**, tên ổn định giúp nhận diện tài nguyên. Nhưng nếu dùng **chung một Docker Engine/CI runner**, hai người dùng cùng project name có thể đụng container/volume dù source code ở hai thư mục khác nhau.

Trong môi trường dùng chung, chọn một project name riêng cho từng người/CI run bằng `-p` hoặc `COMPOSE_PROJECT_NAME`, và **dùng cùng tên trong mọi lệnh**:

```bash
docker compose -p onboarding-alice config --quiet
docker compose -p onboarding-alice up -d
docker compose -p onboarding-alice ps
docker compose -p onboarding-alice down
```

Tên `onboarding-alice` chỉ là ví dụ, không phải một project bắt buộc. Đổi `-p` giữa lúc `up` và `down` có thể dẫn tới **dọn nhầm project hoặc không dọn được project cũ**. Trên runner dùng chung còn phải tránh **xung đột host port**, dù project name đã khác.

## 4. Tạo lab: API Python, Redis lưu dữ liệu và test runner

Lab có ba service:

- `store`: Redis, có healthcheck và named volume để kiểm chứng dữ liệu bền vững.
- `api`: HTTP server Python dùng Redis qua **tên service `store`**, có healthcheck, bind mount file code chỉ đọc và publish cổng 8080 trên loopback host.
- `check`: container Python chạy **integration test một lần** qua Docker network; được gắn profile `test` nên không tự khởi chạy trong lần `up` mặc định.

```mermaid
flowchart LR
    H["Máy host: 127.0.0.1:8080"] --> A["api:8000"]
    T["check: profile test"] -->|"http://api:8000/health"| A
    A -->|"store:6379, Redis PING"| R[("store + named volume")]
```

Mọi credential trong ví dụ đều **không tồn tại**: Redis chỉ dùng cho lab bên trong Docker network và không publish cổng host. **Không tái sử dụng cấu hình Redis không xác thực này cho môi trường production**; một hệ thống thật cần xác thực, secrets và network policy phù hợp.

### 4.1. Tệp app.py — HTTP API kiểm tra Redis bằng thư viện chuẩn

Tạo `app.py` với nội dung sau:

```python
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


STORE_HOST = os.getenv("STORE_HOST", "store")
STORE_PORT = int(os.getenv("STORE_PORT", "6379"))
APP_ENV = os.getenv("APP_ENV", "local")


def store_is_ready() -> bool:
    """Dùng Redis PING qua TCP, không cần cài gói Python bên ngoài."""
    try:
        with socket.create_connection(
            (STORE_HOST, STORE_PORT), timeout=2
        ) as connection:
            # RESP: một lệnh PING; chỉ dùng cho lab không auth.
            connection.sendall(b"*1\r\n$4\r\nPING\r\n")
            with connection.makefile("rb") as response:
                return response.readline() == b"+PONG\r\n"
    except (OSError, ValueError):
        return False


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            ok = store_is_ready()
            status = 200 if ok else 503
            message = "ready\n" if ok else "store-unavailable\n"
        elif self.path == "/":
            status = 200
            message = f"compose-onboarding-api ({APP_ENV})\n"
        else:
            status = 404
            message = "not-found\n"

        data = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        # Không in request header hoặc giá trị bí mật.
        print("request-handled", flush=True)


print("api-started", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
```

**Vì sao dùng ví dụ này?**

- Không cần `pip install` hay build Dockerfile: Python standard library xử lý HTTP, socket và Redis PING cơ bản.
- `store_is_ready` thực sự **kiểm tra dependency**; `/health` trả 503 nếu Redis không phản hồi.
- `/` trả một thông điệp dễ nhận diện để kiểm tra môi trường.
- Server nghe `0.0.0.0:8000` **trong container**, để các container khác và cổng được publish truy cập được.
- Bài không gửi token/password. Trong ứng dụng thật phải thêm authentication và bảo vệ traffic nhạy cảm.

### 4.2. Tệp compose.yaml hoàn chỉnh

Tạo `compose.yaml`:

```yaml
name: compose-onboarding-lab

services:
  store:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - store-data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 5s

  api:
    image: python:3.12-alpine
    working_dir: /app
    command: ["python", "-u", "/app/app.py"]
    environment:
      STORE_HOST: store
      STORE_PORT: "6379"
      APP_ENV: "${APP_ENV:-local}"
    volumes:
      - type: bind
        source: ./app.py
        target: /app/app.py
        read_only: true
        bind:
          create_host_path: false
    ports:
      - "127.0.0.1:${HOST_PORT:-8080}:8000"
    depends_on:
      store:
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

  check:
    image: python:3.12-alpine
    profiles: ["test"]
    depends_on:
      api:
        condition: service_healthy
    command:
      - python
      - -c
      - |
        from urllib.request import urlopen

        with urlopen("http://api:8000/health", timeout=5) as result:
            body = result.read().decode("utf-8").strip()
            assert result.status == 200, result.status
            assert body == "ready", body

        print("integration-check: PASS", flush=True)

volumes:
  store-data:
```

**Đọc cấu hình đúng ý nghĩa:**

| Phần | Vai trò | Vì sao có trong onboarding? |
| --- | --- | --- |
| `name` | Project name | Dễ tìm đúng tài nguyên khi dọn |
| `store.image` | Redis chính thức | Một dependency thực cho API |
| `store.command` | Bật append-only persistence | Tạo dữ liệu thử nghiệm có thể giữ qua `down` |
| `store-data:/data` | Named volume | Tách dữ liệu khỏi vòng đời container |
| `store.healthcheck` | Redis PING | Chỉ khởi động API sau khi Redis được kiểm tra |
| `api.volumes` | Bind `app.py` chỉ đọc | Dễ thay code trên host; container không sửa source qua mount |
| `api.ports` | Host `127.0.0.1:8080` → container `8000` theo mặc định | Truy cập cục bộ; tránh mở rộng ra toàn mạng |
| `api.environment` | Hostname `store`, cổng 6379 và môi trường không nhạy cảm | Minh họa service-to-service DNS và nội suy Compose |
| `api.healthcheck` | GET `/health` | Bằng chứng API + Redis đủ sẵn sàng theo phép thử |
| `check.profiles` | `test` | Không tự khởi động khi chỉ cần chạy ứng dụng |
| `check.depends_on` | Đợi `api` healthy | Điều phối khởi động test runner |

**Phạm vi healthcheck:** `redis-cli ping` cho biết Redis trả lời, không thay bài kiểm thử ứng dụng. `api.healthcheck` có kiểm tra Redis qua HTTP, nhưng không chứng minh mọi tính năng nghiệp vụ hoặc quyền truy cập production hoạt động đúng.

**Lưu ý nền tảng:** `bind.create_host_path: false` yêu cầu file `app.py` tồn tại; nó giúp phát hiện lỗi thay vì âm thầm tạo một thư mục rỗng. Nếu plugin Compose trên máy quá cũ không hỗ trợ tùy chọn, cần thống nhất phiên bản hoặc điều chỉnh cấu hình có kiểm soát, không bỏ kiểm tra source path.

### 4.3. Tệp .env.example và .gitignore

Tạo `.env.example`:

```dotenv
# Tham số local KHÔNG nhạy cảm
HOST_PORT=8080
APP_ENV=local
```

Tạo `.gitignore`:

```gitignore
.env
.env.*
!.env.example
secrets/
__pycache__/
```

Trong môi trường local, bạn **có thể** sao chép `.env.example` thành `.env` nếu muốn thay cổng hoặc tên môi trường.

Trên shell POSIX:

```bash
cp .env.example .env
```

Trên PowerShell:

```powershell
Copy-Item .env.example .env
```

**Không bắt buộc tạo `.env`**: các biểu thức `${APP_ENV:-local}` và `${HOST_PORT:-8080}` đã có giá trị mặc định. Trên máy có cổng 8080 bị chiếm, sửa `HOST_PORT=8081` trong `.env` và dùng `http://127.0.0.1:8081/`.

**Bảo mật:** `.env` và `env_file` không phải secret manager. Đừng đưa mật khẩu/token thật vào file bị commit hay lệnh hỗ trợ in cấu hình. Nếu cần bí mật cho database hoặc API, sử dụng Compose `secrets:` hoặc secret manager của tổ chức với chính sách quyền/rotation. `.gitignore` chỉ ngăn commit file chưa theo dõi; không tự xóa giá trị đã lộ trong lịch sử Git.

## 5. Lệnh khởi động chuẩn cho thành viên mới

Đề xuất ghi nguyên một khối thao tác sau vào README của dự án, cùng yêu cầu **chạy từ thư mục có `compose.yaml`**.

### 5.1. Kiểm tra cấu hình trước khi tạo container

```bash
docker compose version
docker compose config --quiet
docker compose config --services
```

Kỳ vọng danh sách service chứa `store` và `api`; `check` là service nằm trong profile `test`, được gọi đích danh khi kiểm thử.

`config --quiet` có lợi vì kiểm tra mô hình Compose mà không in toàn bộ cấu hình đã được nội suy. Khi lỗi, đọc thông báo để biết thiếu file, sai YAML, biến chưa cung cấp hoặc profile/dependency bất hợp lệ.

Chỉ xem full `docker compose config` khi môi trường dùng **dữ liệu không nhạy cảm** như lab. Trong dự án thật, output `config` có thể lộ biến môi trường và đường dẫn bí mật.

### 5.2. Khởi động và chờ healthcheck

```bash
docker compose up -d --wait
```

Ý nghĩa các cờ:

- `up`: tạo hoặc đối chiếu container/network/volume với Compose model.
- `-d`: chạy ở chế độ detached, không giữ terminal gắn với stdout.
- `--wait`: chờ các service đạt trạng thái **running/healthy** phù hợp; các service có healthcheck như `store` và `api` phải đạt trạng thái healthy để lệnh báo thành công theo cơ chế CLI.

Nếu Compose plugin **không hỗ trợ `--wait`**, thay bằng:

```bash
docker compose up -d
docker compose ps
```

và theo dõi trạng thái health của các service có healthcheck. **Không đoán** rằng 2 giây hay 10 giây luôn đủ cho mọi máy. Đừng dùng delay cứng thay cho tín hiệu readiness.

**Tính lặp lại:** chạy lại `docker compose up -d` thường sẽ giữ container phù hợp cấu hình hiện có và tạo lại container khi cần; không nên coi nó là thao tác phá dữ liệu. Tuy nhiên, thay project name, network hoặc mount source có thể làm bạn nhìn thấy một bộ dữ liệu khác, nên vẫn phải kiểm tra phạm vi.

### 5.3. Xem trạng thái tổng quan

```bash
docker compose ps
docker compose ps -a
```

- `ps` giúp xem container đang chạy, port publish và trạng thái health.
- `ps -a` hiển thị cả container đã dừng/thoát, hữu ích khi test job đã hoàn thành hoặc service crash.
- Không tự kết luận `running` nghĩa là API đã sẵn sàng. Cần quan sát `healthy` và gọi endpoint.

Dấu hiệu mong muốn trong lab:

```text
store    running (healthy)
api      running (healthy)
```

Đây là **minh họa trạng thái**, output CLI thực tế có thêm tên container, image, port và thay đổi theo phiên bản.

## 6. Lệnh kiểm tra chuẩn: ba tầng từ runtime đến nghiệp vụ

Đặt **kiểm tra thành công** thành một phần chính thức của onboarding, không để người mới chỉ mở trình duyệt rồi tự đánh giá.

### 6.1. Tầng 1 — container và log

```bash
docker compose ps
docker compose logs --tail=50 store api
```

Dùng log để tìm startup failure, exception, lỗi kết nối Redis, sai cổng hoặc mount source. Khi cần theo dõi log mới:

```bash
docker compose logs --tail=50 --follow api
```

Lệnh `--follow` theo dõi liên tục, nên dừng theo cơ chế terminal (thường Ctrl+C). Việc dừng lệnh **logs -f** không đồng nghĩa dừng container đang chạy detached.

**Không dùng `docker compose logs` như nguồn kiểm tra duy nhất:** stdout của PID 1 và output của Docker healthcheck có cơ chế lưu khác nhau. Khi probe fail, có thể phải xem Docker health state hoặc chạy lại phép thử có kiểm soát trong container.

### 6.2. Tầng 2 — HTTP từ máy host

```bash
curl -fsS http://127.0.0.1:8080/
curl -fsS http://127.0.0.1:8080/health
```

Kết quả mong đợi khi `HOST_PORT=8080`:

```text
compose-onboarding-api (local)
ready
```

Trên Windows PowerShell có alias `curl` khác với chương trình cURL, hãy thử:

```powershell
curl.exe -fsS http://127.0.0.1:8080/health
```

Nếu đã sửa `HOST_PORT` trong `.env`, đổi **host port trên URL** cho đúng. Nội bộ các container vẫn gọi `api:8000` và `store:6379`: host port không thay cổng service-to-service.

Có thể dùng Python trong container để kiểm tra mà không phụ thuộc cURL trên host:

```bash
docker compose exec api python -c "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3).status)"
```

Kết quả mong đợi là `200`. Lưu ý ở lệnh này `localhost` trỏ tới **container api**, không phải máy host.

### 6.3. Tầng 3 — kiểm thử tích hợp qua Docker network

Chạy service `check` ở dạng one-off:

```bash
docker compose run --rm check
```

Kết quả mong đợi:

```text
integration-check: PASS
```

Ý nghĩa:

- `run` tạo một **container mới cho tác vụ một lần**, không phải bắt buộc chạy nền liên tục.
- `--rm` xóa container one-off sau khi xong, giảm rác container.
- Gọi đích danh `check` cho phép chạy service có profile `test` theo cơ chế target service của Compose; nó **không yêu cầu** khởi động tất cả tool trong profile khác.
- `check` dùng Docker network mặc định để gọi `http://api:8000/health` bằng **tên service và cổng nội bộ**, không cần publish port của chính check.
- Exit code khác 0 phải được coi là **bài kiểm thử thất bại** trong script/CI, kể cả khi `ps` của API báo healthy.

**Đừng nhầm `docker compose run --rm check` với `docker compose up -d --profile test`.** Lệnh sau có thể khởi động **mọi service** của profile test; nếu test runner là job ngắn, nó sẽ kết thúc rồi để lại trạng thái exited và có thể ảnh hưởng cách bạn quan sát stack. Với tác vụ test một lần, `run --rm` thường rõ ý định hơn.

### 6.4. Kiểm tra trực tiếp Redis và dữ liệu bền vững

Redis không publish cổng ra host. Kiểm tra từ chính container:

```bash
docker compose exec store redis-cli PING
```

Kỳ vọng:

```text
PONG
```

Ghi một giá trị chỉ dùng cho lab:

```bash
docker compose exec store redis-cli SET onboarding:proof keep-me
docker compose exec store redis-cli GET onboarding:proof
```

Kết quả mong đợi:

```text
OK
keep-me
```

Kết quả này cho phép kiểm chứng **dữ liệu lưu trên named volume `store-data`** khi thực hiện các bước dọn môi trường ở phần tiếp theo.

## 7. Phân biệt exec, run, restart, up và build

Các lệnh này **không thay thế lẫn nhau**, nhất là trong quy trình cho người mới.

| Lệnh | Nhiệm vụ chính | Ví dụ nên dùng |
| --- | --- | --- |
| `docker compose exec api ...` | Chạy lệnh **trong container api đang chạy** | Kiểm tra process, environment không nhạy cảm hoặc HTTP nội bộ |
| `docker compose run --rm check` | Tạo container **one-off mới** từ định nghĩa service | Integration test, migration có kiểm soát, tool ngắn |
| `docker compose restart api` | Restart **container hiện có** | Khi ứng dụng cần nạp lại file bind đã thay và không đổi Compose model |
| `docker compose up -d api` | Đối chiếu service với Compose model và tạo lại nếu cần | Khi đổi `environment`, `ports`, `command`, mounts hoặc healthcheck |
| `docker compose up -d --force-recreate api` | Cưỡng bức tạo lại container service | Khi muốn chắc chắn nạp lại process/mount trong lab |
| `docker compose up -d --build api` | Build image trước khi khởi chạy khi service có `build:` | Dự án có Dockerfile, không áp dụng cho image-only lab này |
| `docker compose pull api` | Tải image từ registry | Khi chủ động muốn cập nhật image, không tự động sửa container đang chạy |
| `docker compose stop` / `start` | Dừng/chạy lại container hiện có | Tạm dừng và tiếp tục công việc |
| `docker compose down` | Gỡ container/network của project | Dọn cuối ngày, **giữ named volume** |

### 7.1. Tình huống: sửa app.py

Trong lab này, `app.py` được bind mount chỉ đọc vào container và Python chạy script một lần khi khởi động. Sửa mã nguồn trên host **không làm tiến trình Python tự reload**.

Sau khi sửa file, bạn có thể dùng:

```bash
docker compose up -d --force-recreate api
docker compose ps
docker compose run --rm check
```

Nếu chỉ thay nội dung file đang bind và image/app có cơ chế hot reload riêng, có thể không cần recreate; nhưng **lab không bật hot reload**. Với file bind đơn lẻ, một số editor ghi bằng cách thay inode/file nên recreate giúp tránh khác biệt quan sát file mount giữa các nền tảng.

**Không dùng `down -v` để “apply code mới”.** Việc tạo lại service API không yêu cầu xóa Redis data volume.

### 7.2. Tình huống: sửa HOST_PORT hoặc APP_ENV

Khi thay `.env` hoặc thay mapping trong `compose.yaml`:

```bash
docker compose config --quiet
docker compose up -d api
docker compose ps
```

Compose sẽ đối chiếu cấu hình và **tạo lại container nếu cần**. Chỉ `docker compose restart api` không phải cách đáng tin để áp dụng một thay đổi **định nghĩa container** như ports hoặc environment.

Nếu chuyển `HOST_PORT=8080` thành `HOST_PORT=8081`, kiểm tra URL host ở `8081`; không sửa target port `8000` hay hostname `api` trong container check.

### 7.3. Tình huống: project có build riêng

Trong repository thật, API có thể dùng:

```yaml
services:
  api:
    build:
      context: .
      dockerfile: Dockerfile
```

Lúc đó khi nguồn code/Dockerfile/dependencies thay đổi mà không bind hot reload, workflow build/khởi động có thể là:

```bash
docker compose build api
docker compose up -d api
```

hoặc:

```bash
docker compose up -d --build api
```

**Lab chính không có Dockerfile**, nên các lệnh này chỉ minh họa quy trình của một dự án khác. Đừng dán `build` vào file lab rồi kỳ vọng có thể chạy khi chưa tạo Dockerfile.

### 7.4. Tình huống: image trên registry đã cập nhật

Một container đang chạy không tự đổi image khi registry cập nhật tag. Nếu chủ động muốn cập nhật:

```bash
docker compose pull
docker compose up -d
```

Trước khi làm trên project thật, cần xác nhận tag/digest và chính sách nâng cấp. Không dùng tag không cố định cùng lệnh pull tùy tiện để “sửa lỗi môi trường”. Nếu ứng dụng có database bền vững, nâng version DB major có thể đòi hỏi migration dữ liệu, không phải chỉ pull và up.

## 8. Dọn môi trường đúng cấp độ

Phần này nên được đặt rõ trong README vì đây là nơi thành viên mới dễ gây mất dữ liệu nhất.

### 8.1. Muốn tạm dừng rồi tiếp tục: stop/start

```bash
docker compose stop
```

Sau đó:

```bash
docker compose start
docker compose ps
```

`stop` dừng các container của project; nó không xóa container, network, named volume hay image. `start` khởi động lại các **container đã tồn tại**. Nếu thay file Compose trong lúc dừng, chỉ `start` không tự áp dụng toàn bộ cấu hình mới: dùng `up -d` khi cần đối chiếu mô hình.

### 8.2. Dọn container/network nhưng giữ dữ liệu: down

Đây thường là **lệnh cleanup mặc định** cuối ngày:

```bash
docker compose down
```

Hành vi thông thường:

| Tài nguyên | Sau `docker compose down` | Ghi chú |
| --- | --- | --- |
| Container service của project | **Bị xóa** | Lần `up` sau tạo mới |
| Network do project tạo | **Bị xóa** nếu phù hợp | External network không do Compose sở hữu |
| **Named volume `store-data`** | **Được giữ** | Lần `up` sau gắn lại theo project name |
| Anonymous volume | Thường **không bị xóa** nhưng không tự gắn lại ổn định sau `down/up` | Không dùng cho dữ liệu cần định danh lâu dài |
| Bind mount source trên host | **Được giữ** | `app.py` vẫn ở thư mục dự án |
| Image `python`/`redis` đã tải | **Được giữ** | `down` thông thường không xóa image |
| External volume | **Không bị Compose xóa** | Do hệ thống khác quản lý vòng đời |

### 8.3. Chứng minh named volume vẫn giữ dữ liệu

Với lab, sau khi đã `SET onboarding:proof keep-me`:

```bash
docker compose down
docker compose up -d --wait
docker compose exec store redis-cli GET onboarding:proof
```

Kết quả mong đợi:

```text
keep-me
```

Vì Redis dùng `--appendonly yes` và volume `store-data:/data`, dữ liệu đã ghi và được Redis lưu phù hợp trong quá trình dừng sạch có thể tiếp tục tồn tại qua lần tạo container mới.

Nếu không thấy giá trị cũ, **đừng vội kết luận `down` đã xóa volume**: kiểm tra project name, volume name thực tế, mount, log Redis và thời điểm dữ liệu được ghi. Đổi project name có thể khiến Compose gắn **named volume khác**, còn volume cũ vẫn tồn tại trên Docker host.

### 8.4. Reset dữ liệu: thao tác riêng và có cảnh báo

```bash
# CHỈ CHẠY TRONG PROJECT LAB CÓ DỮ LIỆU ĐƯỢC PHÉP XÓA:
docker compose down -v
```

Cờ `-v` yêu cầu Compose xóa **named volumes khai ở top-level** của project và các anonymous volumes liên quan trong phạm vi lệnh; external volume không bị Compose xóa. Trong lab này, `store-data` chứa Redis data nên **giá trị `onboarding:proof` có thể mất vĩnh viễn**.

Để reset có chủ đích, trước tiên:

1. Xác nhận **thư mục và project name** đúng.
2. Xem `docker compose ps -a` và `docker compose config --volumes` nếu phiên bản hỗ trợ.
3. Kiểm tra có dữ liệu cần backup không; với DB thật, phải có quy trình backup/restore đã kiểm thử.
4. Chỉ chạy `down -v` nếu **mọi volume bị ảnh hưởng đều là dữ liệu có thể tạo lại**.
5. Sau khi reset, `up -d --wait` và chạy integration test để xác nhận trạng thái mới.

**Không đưa `down -v` vào target `clean` không hỏi lại**, lệnh tự động sau mỗi lần test, hoặc hướng dẫn “khi có lỗi cứ chạy cái này”. Đó là thao tác phá dữ liệu, không phải cleanup thông thường.

### 8.5. Orphans và image pruning: đừng dọn quá phạm vi

Khi bạn xóa/đổi tên service trong Compose, có thể còn container cũ thuộc cùng project. Trong trường hợp đã kiểm tra phạm vi, có thể dùng:

```bash
docker compose down --remove-orphans
```

Tuy nhiên, trên Docker Engine dùng chung, nếu nhiều workflow vô tình dùng **cùng project name**, tùy chọn này có thể ảnh hưởng container không còn có mặt trong mô hình hiện tại. Đừng bật mặc định khi chưa kiểm soát project naming.

Các lệnh toàn daemon như `docker system prune` hoặc `docker volume prune` có phạm vi **rộng hơn một Compose project**. Không đưa chúng vào runbook onboarding tự động: một volume không còn container gắn vẫn có thể chứa dữ liệu người khác cần.

## 9. Viết README cho người mới: ưu tiên “copy, run, verify”

Một README hữu ích nên có phần **Quickstart** ở đầu, giữ đủ thông tin trong một màn hình nhưng không che cảnh báo dữ liệu.

Mẫu có thể chép vào README thực tế:

```markdown
# Dev stack — Docker Compose

## Prerequisites
- Docker Engine/Docker Desktop đang chạy
- Docker Compose v2 (kiểm tra bằng docker compose version)
- Chạy các lệnh từ thư mục chứa compose.yaml

## Khởi động
1. Kiểm tra: docker compose config --quiet
2. Dựng: docker compose up -d --wait
3. Xem trạng thái: docker compose ps

## Kiểm tra
- HTTP: curl -fsS http://127.0.0.1:8080/health
- Integration: docker compose run --rm check
- Logs: docker compose logs --tail=50 api store

## Tạm dừng và dọn
- Tạm dừng: docker compose stop
- Tiếp tục: docker compose start
- Dọn container, GIỮ dữ liệu: docker compose down

## Cảnh báo
KHÔNG chạy docker compose down -v nếu chưa chủ động
muốn xóa dữ liệu trong các named volume của project.
```

Đối với dự án thật, thêm thông tin liên hệ người duy trì, link mẫu `.env.example`, quy tắc tên project, port host, tài liệu migration database, cách xử lý secrets và bảng lỗi phổ biến. Lệnh README phải được **duy trì cùng sự thay đổi Compose model**; hướng dẫn cũ có thể nguy hiểm hơn việc không có hướng dẫn.

### 9.1. Tính lặp lại và kỳ vọng kết quả

Đừng chỉ ghi “chạy `docker compose up -d`” mà không chỉ ra:

- **Trạng thái mong đợi:** service nào phải healthy; test one-off nào thoát 0.
- **URL mong đợi:** host IP và host port là gì, có thay qua `.env` không.
- **Dữ liệu mong đợi:** volume nào được giữ sau `down`.
- **Đường thoát khi lỗi:** lệnh đọc log và cách liên hệ người duy trì.
- **Vùng cấm:** lệnh không được dùng tùy tiện trên dữ liệu production hoặc host dùng chung.

Mỗi bước có thể kèm một dòng “PASS khi…” để người mới tự xác minh mà không cần đoán.

## 10. Chuẩn hóa giao diện lệnh bằng Makefile (tùy chọn)

Nếu nhóm dùng macOS/Linux hoặc có `make` trên máy phát triển, có thể đặt các tên tác vụ đơn giản. Đây là **tùy chọn bổ sung**, không bắt buộc để lab chạy; người dùng Windows không có GNU Make vẫn có thể chạy các lệnh `docker compose` trực tiếp như phần trước.

Ví dụ `Makefile`:

```make
.PHONY: up status check test logs stop start down

up:
	docker compose config --quiet
	docker compose up -d --wait

status:
	docker compose ps -a

check:
	curl -fsS http://127.0.0.1:8080/health

test:
	docker compose run --rm check

logs:
	docker compose logs --tail=50 --follow api

stop:
	docker compose stop

start:
	docker compose start

down:
	docker compose down
```

**Chú ý:**

- Trong Makefile, dòng lệnh bên dưới mỗi target phải bắt đầu bằng **tab**, không phải dấu cách.
- Target `check` đang giả định `HOST_PORT=8080` và có cURL trên host. Nếu muốn tham số hóa, hãy cập nhật hướng dẫn/tác vụ để không sai với `.env`.
- Không tạo target `reset` âm thầm gọi `down -v`. Nếu nhóm thật sự cần reset, dùng một lệnh riêng có cơ chế xác nhận và kiểm tra danh sách volume.
- Việc có Makefile không thay thế việc ghi giải thích lệnh trong README. Người mới vẫn cần biết target nào phá dữ liệu.
- Tác vụ `logs` chạy liên tục; dừng theo dõi log không dừng stack.

Tương tự, nhóm có thể dùng shell script, PowerShell script hoặc task runner có sẵn. **Điều quan trọng là cùng một tên tác vụ thực hiện cùng mục đích**, không phải chọn một công cụ script nhất định.

## 11. Workflow hằng ngày: thay đổi mã, test và quay lại trạng thái sạch

Một vòng phát triển điển hình:

```mermaid
flowchart TD
    A["Bắt đầu ngày: config + up --wait"] --> B["Kiểm tra HTTP + integration"]
    B --> C["Sửa code / cấu hình"]
    C --> D["Recreate service cần thiết"]
    D --> E["ps + logs + integration test"]
    E --> F{"Còn lỗi?"}
    F -->|Có| C
    F -->|Không| G["Commit thay đổi (không có secrets)"]
    G --> H["down — giữ named volume"]
```

### 11.1. Chỉ tái tạo đúng service khi cần

Khi sửa `app.py`, không cần xóa Redis volume. Có thể:

```bash
docker compose up -d --force-recreate api
docker compose run --rm check
```

Nếu dùng `--no-deps` để hạn chế tác động phụ thuộc, hãy chắc chắn `store` đã chạy/healthy:

```bash
docker compose up -d --no-deps --force-recreate api
```

**Không** dùng `--no-deps` như cách che giấu việc dependency chưa sẵn sàng. Trong môi trường mới clone, cứ chạy workflow `up -d --wait` toàn stack và kiểm thử theo thứ tự trước.

### 11.2. Kiểm tra sau mỗi thay đổi cấu hình

Chạy:

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
docker compose run --rm check
```

Nếu đổi file `compose.yaml`, lệnh `restart` không bảo đảm cập nhật ports, environment, network, healthcheck hoặc mount. Lệnh `up` là bước áp dụng mô hình mới; sau đó dùng `ps`/test để xác nhận.

### 11.3. Đừng nhầm clean build với clean data

Trong CI hoặc khi tìm lỗi cache build:

- `docker compose build --no-cache` (với service có `build:`) ảnh hưởng **cache build image**, không phải dữ liệu trong named volume của database.
- `docker compose down -v` ảnh hưởng **dữ liệu volume**, không làm code/image được build lại.
- `docker compose pull` cập nhật image tải về, không tự thay container đang chạy cho đến khi bạn `up`/recreate.

Lệnh nào sửa **image**, lệnh nào sửa **container**, lệnh nào sửa **volume** cần được diễn giải rõ để tránh “reset tất cả” khi chỉ cần sửa một lỗi.

## 12. Onboarding trên CI hoặc Docker Engine dùng chung

Trên máy riêng, một project name tĩnh và host port 8080 có thể đủ. Trên CI chạy song song, hai job không nên cùng đụng **project name, host port hoặc volume**.

### 12.1. Đặt project name riêng cho từng run

Ví dụ trong shell CI, khi pipeline đã cấp `CI_RUN_ID` hợp lệ:

```bash
# CI_RUN_ID phải được kiểm soát, không chứa ký tự trái quy tắc project name.
docker compose -p "onboarding-ci-${CI_RUN_ID}" config --quiet
docker compose -p "onboarding-ci-${CI_RUN_ID}" up -d --wait
docker compose -p "onboarding-ci-${CI_RUN_ID}" run --rm check
docker compose -p "onboarding-ci-${CI_RUN_ID}" down
```

Các lệnh này chỉ minh họa cách truyền **cùng project name**; hệ thống CI cần tự cấp `CI_RUN_ID` và xác thực/sanitize giá trị của nó. Chỉ đổi project name **không** giải quyết xung đột host port 8080 nếu nhiều job cùng một máy.

### 12.2. Tránh publish host port cố định trên runner chung

Vì container `check` gọi `http://api:8000/health` qua Docker network, nó **không cần** cổng host 8080. Một chiến lược CI tốt là dùng một file override để **bỏ publish ports** hoặc thiết kế base không publish, rồi chỉ thêm host port trong overlay dev.

Ví dụ ý tưởng với Compose có hỗ trợ `!reset`:

```yaml
# compose.ci.yaml — dùng để bỏ ports từ base khi ghép file
services:
  api:
    ports: !reset []
```

Ghép:

```bash
docker compose -f compose.yaml -f compose.ci.yaml config --quiet
```

Khi `!reset` được hỗ trợ, mục tiêu là API không còn host port, nhưng `check` vẫn gọi `api:8000` nội bộ. Cần xác minh mô hình cuối bằng `docker compose ... config` và dùng **cùng tập file** cho `up`, `run`, `down`. Trên môi trường không hỗ trợ tag này, nên thiết kế lại file base/overlay thay vì giả định tag YAML bất kỳ đều hợp lệ.

### 12.3. Luôn chạy cleanup dù bài test lỗi

Một pipeline cần cleanup ở bước luôn chạy (*finally/always*), không chỉ chạy khi test pass. Với shell POSIX, mô hình:

```bash
set -eu

cleanup() {
  docker compose -p "$COMPOSE_PROJECT_NAME" down || true
}
trap cleanup EXIT

docker compose -p "$COMPOSE_PROJECT_NAME" config --quiet
docker compose -p "$COMPOSE_PROJECT_NAME" up -d --wait
docker compose -p "$COMPOSE_PROJECT_NAME" run --rm check
```

Đoạn trên **giả định `COMPOSE_PROJECT_NAME` đã được cấp đúng** bởi pipeline. Nếu chưa có, phải xác thực và cấp trước. Nó chỉ dọn project có tên đó và **không xóa volume**; với môi trường test hoàn toàn disposable, nhóm có thể thiết kế reset riêng theo chính sách, nhưng không tự thêm `-v` vào cleanup chung.

Tùy CI platform, có thể dùng bước cleanup `always()` hoặc tương đương thay cho Bash trap. Nên ghi rõ ai chịu trách nhiệm dọn volumes và images còn tồn đọng trên runner dùng chung.

## 13. Quy trình xử lý sự cố theo tầng

Khi thành viên mới báo “Compose không chạy”, hãy yêu cầu họ xác định **bước nào fail**, không gửi ngay một lệnh xóa tất cả.

| Tầng | Lệnh kiểm tra | Câu hỏi |
| --- | --- | --- |
| Docker runtime | `docker version`, `docker info` | Daemon có chạy và có quyền truy cập không? |
| Compose model | `docker compose config --quiet` | YAML, biến và paths có hợp lệ không? |
| Project/container | `docker compose ps -a` | Đúng project, service có chạy không? |
| Healthcheck | `docker compose ps`, inspect có kiểm soát | Store/API đang healthy hay unhealthy? |
| Application logs | `docker compose logs --tail=100 api store` | Có lỗi khởi động hoặc dependency không? |
| Host HTTP | `curl -fsS http://127.0.0.1:8080/health` | Host port đúng và service có đáp ứng không? |
| Internal network | `docker compose run --rm check` | Tên service, cổng nội bộ, HTTP hoạt động không? |
| Data persistence | `docker compose exec store redis-cli GET onboarding:proof` | Có đang gắn đúng volume/project không? |
| Credentials (khi có) | Secret manager và phép thử auth được cấp quyền | Có lỗi quyền không, mà không in secret? |

**Lộ trình đề xuất:** kiểm tra tool → config → container/health → log → network → tác vụ nghiệp vụ → dữ liệu. Tránh sửa đồng thời cổng, image, volume và profile vì sẽ khó biết thay đổi nào làm hết lỗi.

### 13.1. Docker daemon không truy cập được

**Triệu chứng:** `Cannot connect to Docker daemon`, lỗi socket/pipe hoặc Docker Desktop không hoạt động.

**Xử lý:** mở/khởi động Docker Engine/Docker Desktop, xác nhận `docker version` có thông tin server, kiểm tra quyền truy cập daemon theo chính sách máy. Không sửa Compose YAML khi daemon chưa sẵn sàng.

### 13.2. Port 8080 already allocated

**Triệu chứng:** `bind: address already in use` hoặc `port is already allocated`.

**Nguyên nhân:** một chương trình/container khác đang dùng host port 8080. Sửa local `.env`:

```dotenv
HOST_PORT=8081
APP_ENV=local
```

Rồi:

```bash
docker compose config --quiet
docker compose up -d api
```

Truy cập `http://127.0.0.1:8081/health`. **Không đổi `8000`** ở lệnh Python server hoặc test runner nếu chỉ là xung đột host port.

### 13.3. Bind mount app.py bị thiếu hoặc sai đường dẫn

**Triệu chứng:** Compose báo không tìm thấy file nguồn hoặc cố tạo mount sai kiểu.

**Kiểm tra:** file `app.py` có tồn tại ở **cùng thư mục với `compose.yaml`** không? Bạn đang đứng trong thư mục nào? `bind.create_host_path: false` giúp lỗi bộc lộ sớm thay vì tạo thư mục host trống.

Không sửa bằng cách xóa hết volume: **bind mount source path là file host**, khác named volume `store-data`.

### 13.4. store khỏe mạnh nhưng API unhealthy

**Triệu chứng:** Redis PONG nhưng API `unhealthy`.

**Kiểm tra theo thứ tự:**

1. `docker compose logs --tail=100 api` có Python exception không?
2. `STORE_HOST` có đúng `store` không? Cổng Redis nội bộ là 6379.
3. API có nghe `0.0.0.0:8000` không?
4. Phép thử `/health` từ **trong api** có trả 200 không?
5. Mỗi service có ở cùng network mặc định do Compose tạo không?
6. File `app.py` có bị sửa sai khi copy vào dự án không?

Đừng nhầm `depends_on: service_healthy` với bảo đảm runtime mãi mãi: sau startup, Redis vẫn có thể lỗi; ứng dụng cần timeout/retry phù hợp khi gọi store.

### 13.5. Test runner không tự chạy sau up

**Triệu chứng:** `docker compose up -d` chỉ có `store` và `api`, không thấy `check`.

**Giải thích:** `check` thuộc `profiles: ["test"]` nên không được chọn trong startup mặc định. Đây là **ý định thiết kế**, không phải thiếu service.

Chạy khi cần:

```bash
docker compose run --rm check
```

Hoặc bật profile với ý thức rằng nó có thể chọn thêm các service thuộc profile; dùng `run --rm` cho job một lần vẫn là lệnh chính trong bài.

### 13.6. Dữ liệu Redis có vẻ biến mất sau down/up

**Khả năng cần kiểm tra:**

- Bạn có đổi project name (`-p`, `COMPOSE_PROJECT_NAME`, top-level `name`) không?
- Redis có gắn đúng named volume `store-data:/data` không?
- Có ai dùng `down -v` hoặc xóa Docker volume không?
- Bạn có vô tình chạy hai Docker context/Engine khác nhau không?
- Redis đã lưu giá trị vào data directory và dừng sạch chưa?

Thao tác quan sát:

```bash
docker compose config --volumes
docker volume ls
docker compose ps -a
docker compose logs --tail=100 store
```

Đừng xóa volume cũ trong lúc điều tra. Một dữ liệu không xuất hiện trong container mới chưa chắc đã bị xóa; có thể container mới đang gắn một volume khác.

### 13.7. Lộ secret khi nhờ hỗ trợ

**Triệu chứng:** một thành viên đăng toàn bộ `docker compose config`, `docker inspect`, `printenv` hoặc HTTP request headers vào chat/issue.

**Xử lý:** dừng chia sẻ output nhạy cảm, đánh giá khả năng credential đã bị lộ, thu hồi/rotation tại authority nếu cần và sử dụng log đã che thông tin. Trong runbook, yêu cầu báo **tên service, lệnh đã chạy, mã lỗi, thời điểm, trạng thái và log đã được làm sạch**, không đưa token, password hay private key.

## 14. Checklist dành cho thành viên mới

Dưới đây là checklist thực hiện một lần khi clone project và có thể tái sử dụng khi setup máy mới.

### Trước khi chạy

- [ ] Tôi đang ở đúng thư mục chứa `compose.yaml`.
- [ ] `docker version` kết nối được Docker daemon.
- [ ] `docker compose version` đáp ứng phiên bản tối thiểu của project.
- [ ] Tôi đã đọc phần `.env.example` và chỉ tạo `.env` nếu cần tùy chỉnh.
- [ ] Tôi không đưa secret thật vào Git, Compose YAML hay console log.
- [ ] Tôi hiểu project name/host port, đặc biệt khi dùng chung Docker Engine.
- [ ] `docker compose config --quiet` PASS.

### Sau khi chạy up

- [ ] `docker compose up -d --wait` hoàn thành hoặc tôi đã xác minh health bằng `ps`.
- [ ] `store` và `api` đều running, healthy.
- [ ] HTTP từ host trả nội dung mong đợi.
- [ ] `docker compose run --rm check` in `integration-check: PASS`.
- [ ] `docker compose logs --tail=50 api store` không có lỗi bất thường.
- [ ] Tôi biết dùng `docker compose exec` để kiểm tra bên trong service.

### Khi kết thúc hoặc reset

- [ ] Tôi chọn `stop` nếu muốn tiếp tục dùng container hiện có.
- [ ] Tôi chọn `down` nếu muốn dọn container/network **nhưng giữ dữ liệu**.
- [ ] Tôi **không** dùng `down -v` khi chưa xác nhận rõ toàn bộ dữ liệu volume được phép xóa.
- [ ] Tôi biết named volume `store-data` vẫn có thể còn sau `down`.
- [ ] Tôi không dùng `docker system prune` hoặc `docker volume prune` tùy tiện trên máy dùng chung.
- [ ] Tôi không để container test hoặc process log follower tiếp tục chạy ngoài ý muốn.

## 15. Bài tập và đáp án

**Câu 1.** Sau khi clone repository, vì sao cần chạy `docker compose config --quiet` trước `up -d`?

**Đáp án:** Để phát hiện sớm lỗi cú pháp, thiếu biến/file, sai model Compose mà chưa tạo container. Đây là bước kiểm tra cấu hình, không phải bảo đảm ứng dụng sẽ healthy.

**Câu 2.** `docker compose up -d --wait` khác `docker compose up -d` ở điểm nào?

**Đáp án:** `--wait` chờ các service đạt trạng thái running/healthy phù hợp thay vì chỉ khởi chạy detached rồi trả quyền điều khiển ngay. Cần Compose plugin hỗ trợ cờ này.

**Câu 3.** Vì sao chạy `docker compose run --rm check` tốt hơn dùng `docker compose exec api ...` để đại diện cho một integration test độc lập?

**Đáp án:** `run --rm` tạo một container test với lifecycle và exit code riêng, dùng network Compose, rồi xóa nó sau khi hoàn thành. `exec` dùng để chạy lệnh trong một container đang hoạt động, thích hợp cho debug hoặc thao tác quản trị có kiểm soát.

**Câu 4.** Nếu `api` healthy nhưng `docker compose run --rm check` trả non-zero, có thể kết luận setup PASS chưa?

**Đáp án:** Chưa. Healthcheck và integration test kiểm tra các mức khác nhau; cần xử lý lỗi test hoặc dependency thật sự.

**Câu 5.** Khi sửa `HOST_PORT=8081`, phải thay URL nào và có cần đổi `api:8000` bên trong `check` không?

**Đáp án:** Host dùng `http://127.0.0.1:8081/health`. `check` vẫn dùng `http://api:8000/health` qua network nội bộ; không đổi cổng container nếu server vẫn nghe 8000.

**Câu 6.** Tại sao `docker compose restart api` không được xem là cách áp dụng mọi thay đổi `environment` và `ports`?

**Đáp án:** Restart khởi động lại container đã được tạo với cấu hình trước đó. Dùng `docker compose up -d api` để đối chiếu cấu hình mới và recreate khi cần.

**Câu 7.** `stop` và `down` khác nhau thế nào?

**Đáp án:** `stop` chỉ dừng container, còn để `start` lại. `down` xóa container/network do project quản lý nhưng giữ named volume theo mặc định.

**Câu 8.** Khi nào `down -v` là thao tác nguy hiểm?

**Đáp án:** Khi project có named volume chứa dữ liệu cần giữ như database. Cờ `-v` có thể xóa các volume thuộc phạm vi lệnh; phải kiểm tra và backup trước khi reset có chủ đích.

**Câu 9.** Vì sao đổi `-p` từ `onboarding-a` sang `onboarding-b` có thể khiến Redis “mất dữ liệu”?

**Đáp án:** Named volume theo project có thể mang tên thực tế khác nhau. Project B có thể được gắn volume mới trống, trong khi dữ liệu của project A còn trên host.

**Câu 10.** Vì sao Redis trong lab không publish cổng `6379` ra host?

**Đáp án:** Chỉ API trên cùng Docker network cần kết nối bằng `store:6379`. Không publish giảm bề mặt truy cập và tránh biến một Redis không auth trong lab thành dịch vụ mở ra host/network ngoài.

**Câu 11.** Có thể chạy `docker compose run --rm check` mà không bật toàn bộ profile test trước không?

**Đáp án:** Có. Target service được gọi đích danh có thể chạy dù được gắn profile, và Compose xét dependency của target. Đây là mô hình phù hợp với test runner một lần.

**Câu 12.** Khi một workflow CI dùng `-p` riêng, có đủ để tránh mọi xung đột chạy song song trên cùng một Docker Engine chưa?

**Đáp án:** Chưa. Host port cố định vẫn có thể xung đột. Cần hạn chế publish, dùng cổng riêng hoặc file CI override phù hợp, đồng thời cleanup đúng project.

**Câu 13.** Vì sao không nên dùng `docker volume prune` để giải quyết mọi lỗi phát triển?

**Đáp án:** Nó có phạm vi rộng ngoài project hiện tại, có thể xóa volume không còn được container gắn nhưng vẫn chứa dữ liệu cần giữ. Phải kiểm kê và quản lý dữ liệu theo owner/vòng đời.

**Câu 14.** Đối với `app.py` trong lab, thay file trên host có tự làm Python HTTP server tải code mới không?

**Đáp án:** Không. Ứng dụng Python đang chạy không bật hot reload. Cần reload/restart hoặc recreate container API để tiến trình dùng code mới; ưu tiên `up -d --force-recreate api` trong ví dụ này.

**Câu 15.** Trong README onboarding, ba thông tin tối thiểu giúp người mới tự xác nhận startup thành công là gì?

**Đáp án:** Trạng thái service/health mong đợi, endpoint HTTP trả kết quả gì và lệnh integration test có exit code/kết quả PASS thế nào. Đồng thời cần ghi rõ lệnh cleanup an toàn.

## 16. Tổng kết

- Quy trình onboarding nên có **đường đi chuẩn**: kiểm tra Docker và Compose → kiểm tra cấu hình → khởi động và chờ healthy → kiểm tra HTTP và integration test → dọn đúng cấp độ.
- **`config --quiet`** giúp phát hiện lỗi trước runtime; **`up -d --wait`** giúp đợi trạng thái startup, nhưng không thay kiểm thử nghiệp vụ.
- **`ps`**, **`logs`**, **`exec`** và **`run --rm` phục vụ các mục đích khác nhau; dùng đúng lệnh giúp chẩn đoán nhanh.
- **`stop/start` giữ container**, **`down` xóa container/network nhưng giữ named volume**, còn **`down -v` có thể xóa dữ liệu**.
- **Project name và host port** phải được quản lý rõ; đặc biệt trên Docker Engine hoặc CI runner dùng chung.
- **Named volume** giữ dữ liệu Redis giữa các lần tạo lại container; không xóa volume để sửa lỗi code, network, env hoặc healthcheck.
- **Service-to-service dùng tên service/cổng nội bộ**, không dùng host published port hay `localhost` của container khác.
- **Test runner nên chạy one-off**, có exit code rõ ràng và cleanup tự động, thay vì mặc định chạy nền mãi mãi.
- **README, .env.example và shortcut có chủ đích** biến các lệnh rời rạc thành một quy trình nhất quán mà thành viên mới có thể tự thực hiện.
- **Bảo mật đi cùng onboarding:** không commit secrets, không public cổng không cần thiết, không dump config/env nhạy cảm và không dùng lệnh prune/reset toàn cục tùy tiện.

### Tài liệu chính thức để tham khảo

- [Docker Docs — Docker Compose Quickstart](https://docs.docker.com/compose/gettingstarted/)
- [Docker Docs — docker compose up](https://docs.docker.com/reference/cli/docker/compose/up/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Docs — docker compose ps](https://docs.docker.com/reference/cli/docker/compose/ps/)
- [Docker Docs — docker compose logs](https://docs.docker.com/reference/cli/docker/compose/logs/)
- [Docker Docs — docker compose run](https://docs.docker.com/reference/cli/docker/compose/run/)
- [Docker Docs — docker compose down](https://docs.docker.com/reference/cli/docker/compose/down/)
- [Docker Docs — Control startup and shutdown order](https://docs.docker.com/compose/how-tos/startup-order/)
- [Docker Docs — Use profiles with Compose](https://docs.docker.com/compose/how-tos/profiles/)
- [Docker Docs — Persisting container data with volumes](https://docs.docker.com/engine/storage/volumes/)

Một quy trình phát triển tốt không chỉ giúp người mới **khởi động được container**, mà còn giúp họ **chứng minh ứng dụng dùng được, điều tra khi lỗi và dọn môi trường mà không đánh mất dữ liệu**. Đó là giá trị cốt lõi khi chuẩn hóa lệnh Docker Compose cho một nhóm phát triển hoặc kiểm thử tích hợp.
