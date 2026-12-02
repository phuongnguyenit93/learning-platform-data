# Đọc cấu hình hiệu lực và kiểm tra biến môi trường phục vụ điều tra

Trong chương **Quan sát và chẩn đoán**, một lỗi phổ biến khi vận hành Docker Compose là nhìn vào một dòng trong `compose.yaml` rồi kết luận “ứng dụng chắc chắn đã nhận giá trị này”. Trên thực tế, **giá trị được khai báo**, **giá trị Compose tính ra sau khi ghép file và nội suy**, và **giá trị tiến trình đang chạy nhìn thấy bên trong container** có thể khác nhau. Sự khác biệt đến từ biến môi trường của shell, file `.env`, `--env-file`, `env_file` của service, các lớp override `-f`, Dockerfile `ENV`, lệnh `docker compose run -e`, và việc container có được tạo lại sau khi cấu hình thay đổi hay chưa.

Ví dụ, người vận hành sửa `LOG_LEVEL=warn` trong `.env` rồi chạy `docker compose restart api`, sau đó vẫn thấy log debug. Nguyên nhân có thể không nằm ở framework: **restart một container hiện có không cấp lại environment mới**. Hoặc người vận hành thấy `FEATURE_FLAG=true` trong container dù `compose.debug.yaml` không còn nhắc đến nó: biến ấy có thể vẫn được kế thừa từ `env_file` hoặc một lớp cấu hình khác. Có lúc `docker compose config` hiển thị một giá trị, nhưng service đang chạy lại sử dụng giá trị cũ vì chưa được recreate.

Bài này hướng dẫn một quy trình điều tra có hệ thống:

1. **Xác định đúng bộ file Compose, project, profile và nguồn biến được dùng trong lệnh.**
2. **Đọc cấu hình hiệu lực** bằng `docker compose config` và các tùy chọn phù hợp.
3. **Phân biệt biến dùng để nội suy Compose** với biến thực sự được đưa vào container.
4. **Đối chiếu với runtime** qua `docker compose ps`, `exec`, `inspect`, log và endpoint ứng dụng.
5. **Áp dụng thay đổi đúng vòng đời**, tránh nhầm `restart` với `up`/recreate.
6. **Giữ bí mật an toàn:** không dump toàn bộ environment, password, token, file secret hoặc bản cấu hình chứa giá trị nhạy cảm vào log/issue công khai.

Lab thực hành dùng **Python API + PostgreSQL** trong Docker Compose, có service network, named volume, file-backed secret, healthcheck, file `.env`, `env_file` của API và một override tùy chọn. Mục tiêu chính là quan sát **giá trị cấu hình đi qua từng lớp**, không phải xây một hệ thống giám sát phức tạp.

## 1. Ba lớp “sự thật” cần phân biệt

~~~mermaid
flowchart TD
    A["Nguồn cấu hình<br/>shell, .env, --env-file,<br/>compose.yaml, -f override, env_file"]
    B["Cấu hình hiệu lực<br/>docker compose config"]
    C["Container đã được tạo<br/>Docker Engine Config.Env / HostConfig"]
    D["Tiến trình thực thi<br/>os.environ / printenv / logs"]
    E["Hành vi ứng dụng<br/>HTTP response, kết nối DB, healthcheck"]
    A -->|"nội suy + merge + chuẩn hóa"| B
    B -->|"up / create / recreate"| C
    C -->|"khởi động tiến trình"| D
    D --> E
    F["Thay đổi file nguồn"] -.-> A
    F -.->|"Không tự đổi environment<br/>của container đang chạy"| C
    B --> Q{"Bằng chứng ở các lớp có khớp?"}
    C --> Q
    D --> Q
    E --> Q
~~~

| Lớp | Công cụ quan sát | Trả lời câu hỏi nào? | Không chứng minh được điều gì? |
| --- | --- | --- | --- |
| **Nguồn** | Xem giá trị dự kiến từ shell, `.env`, `env_file` và file Compose được phép kiểm tra | Giá trị do đâu cung cấp? | Compose đã chọn giá trị đó hay chưa. |
| **Cấu hình hiệu lực** | `docker compose -f ... config` | Mô hình Compose được tính ra khi **chạy lệnh này** là gì? | Container hiện có đã được recreate theo mô hình mới hay chưa. |
| **Container runtime** | `docker compose ps`, `docker inspect` | Container nào đang tồn tại, có image, mounts, networks, environment nào lúc được tạo? | Application có đọc/sử dụng tất cả giá trị đó hay không. |
| **Tiến trình** | `docker compose exec api ...`, log an toàn | Lệnh/tiến trình trong container có thể nhìn thấy giá trị nào? | Giá trị một subprocess được sửa tạm có giống giá trị process chính không. |
| **Hành vi** | HTTP, healthcheck, smoke/integration test | Ứng dụng thực sự trả kết quả hoặc dùng dependency ra sao? | Toàn bộ cấu hình đúng chỉ từ một request thành công. |

**Quy tắc:** `config` là bằng chứng về **mô hình mong muốn tại thời điểm gọi lệnh**, còn `exec`/`inspect` là bằng chứng về **container đang tồn tại**. Hai thứ khác nhau không mặc nhiên có nghĩa Docker Compose bị lỗi; có thể bạn đang kiểm tra hai thời điểm, hai project hoặc hai tập file khác nhau.

## 2. Bắt đầu bằng đúng project và đúng tập Compose file

Một lệnh rất cơ bản:

~~~bash
docker compose config
~~~

Nó đọc bộ Compose file được chọn theo ngữ cảnh hiện tại, thực hiện nội suy/merge và xuất mô hình hiệu lực đã chuẩn hóa theo khả năng phiên bản CLI. Khi project có nhiều môi trường, hãy **ghi rõ và giữ nguyên** bộ file khi điều tra:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml config
docker compose -f compose.yaml -f compose.debug.yaml ps -a
docker compose -f compose.yaml -f compose.debug.yaml logs --tail=50 api
~~~

**Không so sánh** output của `docker compose -f compose.yaml -f compose.debug.yaml config` với container được tạo từ `docker compose up -d` mà không kiểm tra liệu lệnh thứ hai có cùng tập file hay không.

Bảng yếu tố làm bạn nhìn nhầm project:

| Yếu tố | Ví dụ | Ảnh hưởng |
| --- | --- | --- |
| Thứ tự file `-f` | `-f compose.yaml -f compose.debug.yaml` | File sau bổ sung/ghi đè theo quy tắc từng trường. |
| `COMPOSE_FILE` | Biến môi trường chọn file | Có thể khiến một lệnh không ghi `-f` dùng tập file khác mong đợi. |
| Project name | `-p test_a`, top-level `name:` | Tạo các container/network/volume khác nhau. |
| Working directory/project directory | Thư mục hiện tại, `--project-directory` | Có thể ảnh hưởng tìm file, đường dẫn tương đối và nguồn `.env`. |
| Profile | `--profile test` | Bật một số service không chạy mặc định. |
| Biến shell | `LOG_LEVEL=trace` | Có thể ghi đè giá trị nội suy từ file `.env`. |
| Env source | `--env-file ./config/ci.env` | Chọn giá trị nội suy khác môi trường mặc định. |
| Docker context | `docker context show` | Có thể điều khiển Engine khác với máy bạn đang nhìn. |

Với Compose nhiều file, đường dẫn tương đối của các mục mount/env_file thường được phân giải theo **project directory/base file** theo quy tắc ghép file `-f`; đừng mặc định mỗi đường dẫn tương đối luôn theo thư mục của file override. Khi nghi ngờ, xem `docker compose config` đã chuẩn hóa `source`/`path`.

### Nhóm lệnh đọc mô hình hiệu lực

~~~bash
docker compose config -q
docker compose config
docker compose config --services
docker compose config --profiles
docker compose config --format json
~~~

- `-q`/`--quiet`: xác nhận mô hình hợp lệ theo trình kiểm tra của Compose, thường không in toàn bộ nội dung.
- `config`: xem services, ports, volumes, networks, environment và những giá trị đã được giải quyết.
- `--services`: liệt kê tên service trong mô hình.
- `--profiles`: xem profiles mà mô hình khai báo.
- `--format json`: biểu diễn có cấu trúc, thuận tiện cho assertion/CI khi phiên bản hỗ trợ.

**Cảnh báo:** output `config` và JSON có thể chứa giá trị nhạy cảm nếu bạn đưa password/token vào `environment` hoặc source nội suy. Chỉ chia sẻ bản đã **loại bỏ/redact giá trị nhạy cảm**, không copy nguyên vào ticket, chat nhóm hay artifact công khai.

### Xem vì sao nội suy ra giá trị đó

Trên phiên bản Docker Compose hỗ trợ:

~~~bash
docker compose config --environment
docker compose config --variables
docker compose config --no-interpolate
docker compose config --no-env-resolution
~~~

| Tùy chọn | Góc quan sát | Lưu ý |
| --- | --- | --- |
| `--environment` | Các biến môi trường đầu vào dùng cho **nội suy Compose** | Không phải toàn bộ environment của container; có thể chứa secret nên phải kiểm soát output. |
| `--variables` | Những biến được mô hình tham chiếu/nội suy và thông tin liên quan | Không phải danh sách mọi biến runtime hoặc mọi biến image. |
| `--no-interpolate` | Không nội suy các biểu thức biến; hữu ích để thấy chỗ đặt `${NAME}` | Output có thể không phải mô hình chạy thực tế. |
| `--no-env-resolution` | Không giải quyết nội dung service `env_file` ở bước render | Không làm file env biến mất khỏi tác động runtime khi khởi động. |
| `--format json` | Output máy có thể phân tích bằng JSON parser | Phải kiểm tra phiên bản CLI và không in dữ liệu nhạy cảm. |

Các option có thể khác nhau theo phiên bản Docker Compose CLI; kiểm tra `docker compose version` và `docker compose config --help` trên runner thực. Khi một tùy chọn không được hỗ trợ, **đừng tự suy rằng tính năng nội suy/env_file không tồn tại**; dùng quan sát phù hợp với CLI hiện có.

## 3. Phân biệt hai khái niệm dễ nhầm nhất: nội suy và environment runtime

### 3.1. File `.env` thường là nguồn **nội suy Compose**

Ví dụ `.env`:

~~~dotenv
API_PORT=8080
APP_MODE=development
LOG_LEVEL=info
~~~

Ví dụ Compose:

~~~yaml
services:
  api:
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
~~~

Compose dùng `API_PORT` để tạo port binding; dùng `APP_MODE` và `LOG_LEVEL` để tính giá trị dưới `services.api.environment`. **Không phải mọi biến ghi trong `.env` đều tự động được truyền vào container**.

Nếu thêm:

~~~dotenv
UNUSED_LOCAL_HINT=only-for-cli
~~~

mà không tham chiếu tới `UNUSED_LOCAL_HINT` trong Compose hoặc cấp qua nguồn environment runtime khác, ứng dụng **không tự nhận** biến này chỉ vì nó có mặt trong `.env`.

### 3.2. `env_file` của service là nguồn environment **cho container**

~~~yaml
services:
  api:
    env_file:
      - ./env/api.env
~~~

File `./env/api.env` chứa những key-value dự kiến được truyền vào environment của service. Đây là **thuộc tính service**, không đồng nghĩa với file `.env` tự động dùng cho nội suy CLI.

Hai file có thể mang tên giống nhau hoặc thậm chí trỏ cùng một đường dẫn, nhưng **vai trò vẫn khác**:

| Nguồn | Được chọn bởi | Vai trò chính |
| --- | --- | --- |
| Shell environment | Terminal/process gọi Compose | Cung cấp giá trị nội suy theo precedence của CLI. |
| `.env` của Compose | Cơ chế tìm/đọc biến nội suy của CLI | Đầu vào thay `${VARIABLE}`. |
| `docker compose --env-file FILE` | Option của Compose CLI | Chọn file nguồn nội suy CLI; không tự thay thế service `env_file`. |
| `services.api.env_file` | Thuộc tính của một service trong YAML | Đưa key-value vào environment lúc tạo container của service ấy. |
| `services.api.environment` | Thuộc tính service | Đặt/ghi đè biến runtime; có thể chứa biểu thức nội suy. |
| Dockerfile `ENV` | Image build | Giá trị mặc định của image, có thể bị Compose override. |
| `docker compose run -e` | Lệnh tạo one-off container | Override environment của **container run đó**. |
| `docker compose exec -e` | Lệnh chạy process trong container đang tồn tại | Override cho **process exec mới**, không thay environment của process chính. |

### 3.3. Precedence phải được hiểu đúng từng giai đoạn

**Giai đoạn A — chọn giá trị để nội suy `${NAME}`:**

- Biến shell có thể thắng giá trị cùng tên trong `.env`/`--env-file`.
- `.env` hoặc `--env-file` cung cấp nguồn khi không có biến shell ưu tiên tương ứng.
- Các biểu thức `${NAME:-default}` có giá trị mặc định theo cú pháp Compose nếu biến không được cấp hoặc rỗng theo quy tắc `:-`.
- Nếu dùng nhiều đường dẫn `--env-file` theo CLI hỗ trợ, cần hiểu thứ tự nguồn và xác minh output; đừng suy từ tên file rằng “production luôn thắng”.

**Giai đoạn B — tạo environment thực tế cho service:**

- `services.<service>.environment` được ưu tiên hơn `env_file` của service khi cùng tên key, kể cả những trường hợp value rỗng/không xác định có ngữ nghĩa riêng.
- Khi khai báo nhiều `env_file`, thứ tự file có ý nghĩa; file sau có thể ghi đè giá trị của file trước.
- Các biến từ image `ENV` là lớp mặc định thấp hơn giá trị được Compose cấp rõ.
- `docker compose run -e KEY=value` có thể ghi đè cho one-off container được tạo bằng lệnh đó; không sửa container API đang chạy.
- Không phải mọi biến hiển thị bởi `docker compose config --environment` đều sẽ xuất hiện trong service container.

**Ví dụ phản chứng:** shell có `FEATURE_FLAG=true` nhưng YAML không tham chiếu `${FEATURE_FLAG}` và service cũng không có `FEATURE_FLAG` từ `env_file`/`environment`: giá trị shell này **không tự tràn vào container**. Ngược lại, file service `env_file` có `FEATURE_FLAG=true` vẫn có thể cấp biến dù file `.env` không chứa key đó.

## 4. Chọn cách quan sát theo câu hỏi đang điều tra

| Câu hỏi | Công cụ ưu tiên | Bằng chứng cần tìm |
| --- | --- | --- |
| Compose đang định chạy service nào? | `docker compose config --services` | Tên `api`, `db` và service profile. |
| Compose đã tính `LOG_LEVEL` thành gì? | `docker compose config` | `services.api.environment.LOG_LEVEL` trong mô hình cuối. |
| Biến nội suy tới từ đâu? | `config --environment` + kiểm tra shell/`.env` cục bộ có quyền | Có shell override không, có nguồn file khác không. |
| `env_file` có được áp vào service? | `config`/`config --no-env-resolution` | Key được giải quyết sau khi đọc env file. |
| Container API đang chạy thuộc project nào? | `docker compose ps -a` và inspect labels | ID/service/project, trạng thái và thời điểm tạo. |
| Tiến trình mới trong API thấy `LOG_LEVEL` nào? | `docker compose exec api printenv LOG_LEVEL` | Giá trị hiện có trong environment của container exec. |
| API có thực sự sử dụng biến? | HTTP endpoint/ứng dụng log có whitelist | Behavior có thay theo value không. |
| Port API đang publish ở đâu? | `config`, `docker compose port api 8000`, inspect | Host IP và published port thực. |
| DB healthy có nghĩa SQL auth đúng không? | Healthcheck + integration test SQL riêng | `pg_isready` chỉ kiểm tra readiness, không thay auth SQL. |
| Tại sao sửa YAML mà runtime vẫn cũ? | Compare config/inspect; xem thao tác `restart`/`up` | Container chưa được recreate theo cấu hình mới. |

Nếu cần đọc `inspect` ở hệ thống thật, chỉ trích những trường và giá trị không nhạy cảm. **`docker inspect` có thể hiển thị biến môi trường nhạy cảm**; công cụ chẩn đoán tự nó không che password cho bạn.

## 5. Lab có thể tái tạo: Python API + PostgreSQL + ba nguồn biến

Lab cần đủ các thành phần của một Compose stack thực tế:

- **`db`:** PostgreSQL 16 trên network `backend`, có healthcheck `pg_isready`, named volume `db_data` và file-backed secret.
- **`api`:** Python HTTP server trên cổng container `8000`, có healthcheck và gọi TCP tới `db:5432`.
- **`.env`:** nguồn biến **nội suy Compose**, như host port, mode, log level và release label.
- **`env/api.env`:** file environment **của service api**, cố ý chứa vài giá trị khác với `.env` để quan sát precedence.
- **`compose.yaml`:** ghép các nguồn bằng `environment`, `env_file`, mounts, network, secret.
- **`compose.debug.yaml`:** override tùy chọn để chứng minh merge nhiều file và rằng key vắng mặt không nhất thiết bị xóa.
- **Endpoint `/info`:** chỉ trả một tập biến **không nhạy cảm được allowlist** để so mô hình với tiến trình thực thi.

**Lab không thực hiện truy vấn SQL hoặc xác thực PostgreSQL bằng password từ API.** API chỉ thử TCP tới `db:5432`. Secret được cấp riêng cho DB, phù hợp với yêu cầu tối thiểu của ví dụ. Nếu chuyển sang API có câu lệnh SQL, cần credential riêng cho API và driver thực hiện auth/SQL thật.

### 5.1. Cấu trúc

~~~text
effective-config-lab/
├── compose.yaml
├── compose.debug.yaml
├── .env
├── env/
│   └── api.env
├── api/
│   └── server.py
└── secrets/
    └── db_password.txt
~~~

Tạo đủ các thư mục và file trên trước khi chạy. File secret `secrets/db_password.txt` cần chứa một **mật khẩu lab riêng, mạnh, một dòng, không rỗng**; không sử dụng credential sản xuất. Thêm `secrets/` vào `.gitignore` và không in nội dung secret khi debug.

Các ví dụ tiếp theo giả định đang ở **thư mục gốc lab**. Nếu bạn dùng Docker context remote, đường dẫn bind mount trên host có thể thuộc máy chạy daemon, không phải máy điều khiển; cần kiểm tra môi trường thực.

### 5.2. Nguồn nội suy `.env`

~~~dotenv
API_PORT=8080
APP_MODE=development
LOG_LEVEL=info
RELEASE_LABEL=lab-v1
~~~

Các biến trong file này có thể được Compose CLI dùng để giải quyết `${API_PORT:-8080}`, `${APP_MODE:-development}`, `${LOG_LEVEL:-info}` và `${RELEASE_LABEL:-local}`.

**Đừng suy rằng bốn biến ấy đều được truyền tự động vào container.** Trong lab, `APP_MODE`, `LOG_LEVEL` và `RELEASE_LABEL` được truyền nhờ `services.api.environment`; `API_PORT` chỉ được dùng cho `ports`, **không khai báo trong environment của API**.

### 5.3. Environment file của service `env/api.env`

~~~dotenv
APP_MODE=from-service-env-file
LOG_LEVEL=debug
FEATURE_FLAG=true
LEGACY_ENDPOINT=http://legacy.invalid:9090
CUSTOM_NOTE=from-api-env-file
~~~

Ở đây, hai key `APP_MODE` và `LOG_LEVEL` **cố ý trùng tên** với `environment` sẽ được đặt trong YAML. Kết quả mong đợi:

- `APP_MODE` cuối cùng: `development`, lấy qua nội suy `.env` rồi được `environment` của service áp vào container.
- `LOG_LEVEL` cuối cùng: `info`, tương tự.
- `FEATURE_FLAG`: `true`, giữ từ `env_file` vì Compose YAML không đặt lại nó.
- `LEGACY_ENDPOINT`: `http://legacy.invalid:9090`, giữ từ `env_file`.
- `CUSTOM_NOTE`: `from-api-env-file`, giữ từ `env_file`.

**Đây là dữ liệu demo không nhạy cảm.** Trong ứng dụng thật, `LEGACY_ENDPOINT` có thể chứa nội bộ nhạy cảm, còn `env_file` có thể chứa token; không mặc định công khai toàn bộ giá trị khi làm observability.

### 5.4. API Python `api/server.py`

~~~python
import json
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit


# Chỉ cho phép quan sát các biến demo không nhạy cảm.
SAFE_KEYS = (
    "APP_MODE",
    "LOG_LEVEL",
    "FEATURE_FLAG",
    "LEGACY_ENDPOINT",
    "CUSTOM_NOTE",
    "RELEASE_LABEL",
    "DB_HOST",
    "DB_PORT",
)


def db_tcp_reachable():
    host = os.environ.get("DB_HOST", "db")
    port = int(os.environ.get("DB_PORT", "5432"))
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def json_response(self, status, payload):
        data = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        route = urlsplit(self.path).path

        if route == "/health":
            ready = db_tcp_reachable()
            self.json_response(
                200 if ready else 503,
                {"status": "ok" if ready else "db_unreachable"},
            )
            return

        if route == "/info":
            self.json_response(
                200,
                {
                    "environment_allowlist": {
                        key: os.environ.get(key, "(unset)")
                        for key in SAFE_KEYS
                    },
                    "db_tcp_reachable": db_tcp_reachable(),
                },
            )
            return

        self.json_response(404, {"error": "not_found"})


if __name__ == "__main__":
    server = ThreadingHTTPServer(("0.0.0.0", 8000), Handler)
    print("API listening on container port 8000", flush=True)
    server.serve_forever()
~~~

API chỉ trả các key có trong `SAFE_KEYS`. **Không dùng `dict(os.environ)` hay in `os.environ` toàn bộ** trong API thật: nó có thể chứa token, password, cloud credentials và các giá trị nội bộ khác.

`/health` và `db_tcp_reachable` chỉ thử mở TCP tới PostgreSQL. Một kết quả `true` không chứng minh user/password SQL đúng, quyền đọc bảng, migration hoặc schema. Điều này giúp giữ lab tập trung vào **cấu hình hiệu lực** thay vì biến nó thành bài kiểm thử database.

### 5.5. `compose.yaml` hoàn chỉnh

~~~yaml
name: effective-config-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: "labuser"
      POSTGRES_DB: "labdb"
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test:
        - CMD-SHELL
        - 'pg_isready -h 127.0.0.1 -p 5432 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'
      interval: 5s
      timeout: 3s
      retries: 12
      start_period: 10s

  api:
    image: python:3.12-alpine
    init: true
    user: "10001:10001"
    working_dir: /app
    command: ["python", "-u", "/app/server.py"]
    env_file:
      - ./env/api.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
      LOG_LEVEL: "${LOG_LEVEL:-info}"
      RELEASE_LABEL: "${RELEASE_LABEL:-local}"
      DB_HOST: "db"
      DB_PORT: "5432"
    volumes:
      - ./api/server.py:/app/server.py:ro
    ports:
      - "127.0.0.1:${API_PORT:-8080}:8000"
    networks:
      - backend
    depends_on:
      db:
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

networks:
  backend: {}

volumes:
  db_data: {}

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Trong healthcheck DB, `$$POSTGRES_USER` được Compose escape thành `$POSTGRES_USER` để **shell chạy trong container** mở rộng nó. Nếu dùng một dấu `$` trực tiếp trong Compose YAML, Compose có thể nội suy từ host trước. Không nhầm biến cho shell của healthcheck với biến được ứng dụng Python đọc.

### Bảng kiểm tra sự phân vai

| Nguồn cấu hình | Trường trong YAML | Giá trị mặc định của lab | Nơi sử dụng |
| --- | --- | --- | --- |
| `.env: API_PORT` | `api.ports` | `8080` | **Host port**, không tự thành biến `API_PORT` trong container. |
| `.env: APP_MODE` | `api.environment.APP_MODE` | `development` | Runtime API; thắng `APP_MODE` trong `env/api.env`. |
| `.env: LOG_LEVEL` | `api.environment.LOG_LEVEL` | `info` | Runtime API; thắng `LOG_LEVEL=debug` từ service env file. |
| `.env: RELEASE_LABEL` | `api.environment.RELEASE_LABEL` | `lab-v1` | Runtime API nhờ được tham chiếu rõ. |
| `env/api.env: FEATURE_FLAG` | `api.env_file` | `true` | Runtime API, không có override cùng key. |
| `env/api.env: LEGACY_ENDPOINT` | `api.env_file` | `http://legacy.invalid:9090` | Runtime API, giữ nguyên nếu không xóa/override. |
| `env/api.env: CUSTOM_NOTE` | `api.env_file` | `from-api-env-file` | Runtime API. |
| `DB_HOST/DB_PORT` | `api.environment` | `db`/`5432` | Kết nối TCP từ API sang DB qua Docker network. |
| File secret | `secrets.db_password.file` | Nội dung do người vận hành cấp | DB đọc qua `/run/secrets/db_password`; API không được cấp secret. |
| Docker image | `image: python:3.12-alpine` | Runtime Python trong container | Không phụ thuộc Python cài trên host. |

**Quan sát trọng tâm:** một file có thể **cung cấp dữ liệu nội suy**, file khác có thể **đưa trực tiếp giá trị vào container**, và `environment` có thể **ghi đè theo key**. Cần biết key nào được dùng ở bước nào.

## 6. Preflight: xác nhận nguồn trước khi dựng container

Từ thư mục lab, dùng shell POSIX:

~~~bash
test -f ./compose.yaml
test -f ./api/server.py
test -f ./env/api.env
test -s ./secrets/db_password.txt
docker compose version
docker compose config -q
docker compose config
~~~

Lệnh `test` trả mã exit khác 0 nếu file không đúng điều kiện; trong shell tương tác, nó **không tự dừng các lệnh bạn gõ sau đó**. Trong CI/script, hãy kiểm tra mã lỗi từng bước hoặc dùng `set -e` phù hợp để tránh chạy `up` khi thiếu file.

Với PowerShell, có thể kiểm tra:

~~~powershell
Test-Path -LiteralPath .\api\server.py -PathType Leaf
Test-Path -LiteralPath .\env\api.env -PathType Leaf
Test-Path -LiteralPath .\secrets\db_password.txt -PathType Leaf
(Get-Item -LiteralPath .\secrets\db_password.txt).Length -gt 0
docker compose config -q
~~~

Các biểu thức `Test-Path` trả `True/False`, không tự chặn pipeline. Nếu muốn fail CI, cần kiểm tra kết quả/`$LASTEXITCODE` có chủ đích.

**Không in `cat secrets/db_password.txt`** để xác minh mật khẩu. Việc file tồn tại/không rỗng chưa chứng minh password hợp lệ, nhưng không có lý do xuất plaintext secret ra terminal hoặc artifact chia sẻ.

### Cách đọc `config` trước khi `up`

Chạy:

~~~bash
docker compose config
~~~

Ở phần `services.api.environment` của output, mong đợi thấy các giá trị **tương đương**:

~~~yaml
environment:
  APP_MODE: development
  LOG_LEVEL: info
  RELEASE_LABEL: lab-v1
  DB_HOST: db
  DB_PORT: "5432"
  FEATURE_FLAG: "true"
  LEGACY_ENDPOINT: http://legacy.invalid:9090
  CUSTOM_NOTE: from-api-env-file
~~~

Đây chỉ là **trích đoạn diễn giải**. Docker Compose có thể sắp xếp key, chuẩn hóa port và đường dẫn, in giá trị theo dạng khác hoặc giữ cấu trúc `env_file` tùy phiên bản/tùy chọn render. Điều cần xác nhận là **ý nghĩa của từng giá trị**, không phải thứ tự dòng.

Trong một số bản CLI, `config` mặc định giải quyết service `env_file` vào environment của service. Khi cần so sánh, dùng `--no-env-resolution` trên CLI hỗ trợ. **Đừng dùng output có `--no-env-resolution` làm bằng chứng key từ env_file không được cấp khi container thực sự chạy.**

### Kiểm tra input nội suy

~~~bash
docker compose config --environment
~~~

Tìm các giá trị `API_PORT`, `APP_MODE`, `LOG_LEVEL` và `RELEASE_LABEL` đã dùng khi Compose dựng mô hình. Nếu biến môi trường shell đang ghi đè `LOG_LEVEL`, output có thể khác `.env`. Nhưng **không dùng lệnh này để công khai nguồn env thật**, bởi output có thể bao gồm những giá trị cần bảo vệ.

## 7. Khởi động và đối chiếu kết quả với tiến trình

~~~bash
docker compose up -d --wait db api
docker compose ps -a
docker compose logs --tail=60 db
docker compose logs --tail=60 api
~~~

Trên Compose CLI hỗ trợ `--wait`, lệnh đợi trạng thái running/healthy; nếu bản CLI cũ không có, dùng `docker compose up -d db api` và đọc `ps`/`logs`. PostgreSQL dùng named volume: lần khởi tạo đầu có thể mất thêm thời gian trước khi healthy.

Từ máy host:

~~~bash
curl http://127.0.0.1:8080/health
curl http://127.0.0.1:8080/info
docker compose port api 8000
~~~

Khi thành công, `/info` dự kiến trả JSON dạng:

~~~json
{
  "environment_allowlist": {
    "APP_MODE": "development",
    "LOG_LEVEL": "info",
    "FEATURE_FLAG": "true",
    "LEGACY_ENDPOINT": "http://legacy.invalid:9090",
    "CUSTOM_NOTE": "from-api-env-file",
    "RELEASE_LABEL": "lab-v1",
    "DB_HOST": "db",
    "DB_PORT": "5432"
  },
  "db_tcp_reachable": true
}
~~~

Đây là ví dụ khi **shell không ghi đè các biến nội suy** và API đã được tạo từ mô hình lab. Nếu `curl` trả khác, đừng sửa ngay source code: trước hết kiểm tra `docker compose config`, `docker compose ps -q api` và giá trị runtime.

### Kiểm tra một nhóm biến an toàn bằng `exec`

~~~bash
docker compose exec api printenv APP_MODE
docker compose exec api printenv LOG_LEVEL
docker compose exec api printenv FEATURE_FLAG
docker compose exec api printenv RELEASE_LABEL
docker compose exec api printenv DB_HOST
~~~

Không in `printenv` không tham số trên container thật nếu bạn chưa kiểm tra những key được cấp. Biến mật khẩu, token, endpoint quản trị hay connection string có thể nằm trong environment.

Nếu không muốn phụ thuộc command `printenv` có sẵn trong image:

~~~bash
docker compose exec api python -c "import os; print(os.environ.get('LOG_LEVEL', '(unset)'))"
~~~

**Hai loại bằng chứng bổ sung cho nhau**: API `/info` cho thấy code ứng dụng đã đọc một allowlist, còn `exec ... printenv LOG_LEVEL` xác nhận giá trị mà một process mới trong container nhìn thấy. Nếu bạn dùng `exec -e LOG_LEVEL=...`, kết quả chỉ phản ánh process exec được override, không chứng minh server chính đã nhận biến ấy.

## 8. Cố tình thay shell variable để phân biệt nguồn nội suy

Giả sử `.env` có `LOG_LEVEL=info`. Trên terminal POSIX, chỉ chạy:

~~~bash
LOG_LEVEL=trace docker compose config
~~~

Trong lần gọi này, Compose thường dùng **`LOG_LEVEL=trace` của shell command** để nội suy:

~~~yaml
environment:
  LOG_LEVEL: trace
~~~

Đây là trích đoạn minh họa. Không phải file `.env` đã bị sửa: giá trị shell thắng ở **lần nội suy này**. Nếu sau đó chạy `docker compose config` trong một terminal không có override, mô hình có thể quay về `LOG_LEVEL=info`.

Với PowerShell:

~~~powershell
$env:LOG_LEVEL = "trace"
docker compose config
Remove-Item Env:\LOG_LEVEL
~~~

Ví dụ giả định trước đó không có giá trị shell `LOG_LEVEL` cần giữ. Nếu máy làm việc đã có giá trị trước, hãy **lưu và khôi phục giá trị cũ** thay vì xóa tùy tiện environment của phiên làm việc.

### Chạy với env file nội suy khác

Một project thực có thể dùng:

~~~bash
docker compose --env-file ./config/staging.env config
~~~

Khi đó nguồn nội suy được chọn theo CLI và đường dẫn đã khai báo; shell vẫn có thể có precedence cao hơn các giá trị trong file. Đây là **ví dụ cú pháp**, không phải file có sẵn trong lab — đừng chạy trước khi bạn thực sự tạo `./config/staging.env`.

**Điểm then chốt:** `--env-file` của CLI **không tự thay thế** `services.api.env_file: ./env/api.env`. Một file phục vụ nội suy CLI, file còn lại cấp biến runtime cho service, trừ khi Compose model cố ý dùng chung hoặc chỉ định khác.

## 9. Thay `.env` rồi chỉ restart: mô hình mới nhưng container cũ

Đây là tình huống điều tra phổ biến nhất.

### Bước A — tạo container với `LOG_LEVEL=info`

Ban đầu:

~~~dotenv
# .env
LOG_LEVEL=info
~~~

Kiểm tra:

~~~bash
docker compose config
docker compose exec api printenv LOG_LEVEL
~~~

Kỳ vọng cả model lẫn container hiện có đều thấy `info`.

### Bước B — sửa file nội suy

Đổi trong `.env`:

~~~dotenv
LOG_LEVEL=warn
~~~

Sau đó:

~~~bash
docker compose config
~~~

Mô hình mong muốn bây giờ có `LOG_LEVEL=warn` nếu shell không ghi đè. Nhưng container **đang chạy** có thể vẫn giữ `info` vì environment đã được cấp khi container được tạo.

### Bước C — chỉ chạy `restart`

~~~bash
docker compose restart api
docker compose exec api printenv LOG_LEVEL
~~~

Kỳ vọng container **vẫn có `LOG_LEVEL=info`**: `restart` khởi động lại process/container hiện có, không tái tạo environment của container từ cấu hình Compose mới. `docker compose config` và `exec` lúc này **khác nhau một cách có thể giải thích được**.

### Bước D — áp dụng cấu hình mới

~~~bash
docker compose up -d api
docker compose exec api printenv LOG_LEVEL
curl http://127.0.0.1:8080/info
~~~

Khi Compose nhận ra cấu hình service thay đổi, `up` sẽ điều chỉnh hoặc recreate container để cấp environment mới. Nếu vẫn không thay đổi, kiểm tra Docker context, project, tập `-f`, nguồn biến shell, logs và container ID. Có thể dùng `docker compose up -d --force-recreate api` trong **lab** để buộc tạo lại khi cần điều tra, nhưng không dùng bừa bãi trên môi trường có giao dịch đang chạy.

**Không xem `restart` là lệnh “reload YAML”.** Thay `ports`, `environment`, `volumes`, `networks` hoặc resource limits thường cần áp dụng qua `up`/recreate phù hợp. Đổi source file bind mount lại có vòng đời riêng: file có thể thay ngay nhưng ứng dụng phải reload/restart process nếu code không có watcher.

### Kiểm tra container ID trước và sau

~~~bash
docker compose ps -q api
~~~

Ghi lại ID trước và sau `up`. Nếu ID khác, Compose đã thay container; nếu ID không đổi, đừng tự suy đã áp dụng mọi thay đổi. Đối chiếu `docker compose config`, runtime environment an toàn và `docker inspect` những trường liên quan.

## 10. Thay service `env_file`: điều gì được kế thừa?

Ở lab, `env/api.env` chứa:

~~~dotenv
FEATURE_FLAG=true
LEGACY_ENDPOINT=http://legacy.invalid:9090
CUSTOM_NOTE=from-api-env-file
~~~

Khi YAML `services.api.environment` **không** đặt lại ba key này, chúng vẫn có thể xuất hiện trong container nhờ `env_file`. Thử đổi:

~~~dotenv
FEATURE_FLAG=false
~~~

trong `env/api.env` rồi kiểm tra:

~~~bash
docker compose config
docker compose exec api printenv FEATURE_FLAG
~~~

Nếu model đã cập nhật thành `false` nhưng container vẫn thấy `true`, nguyên nhân tương tự `.env`: **container hiện tại được tạo trước khi đổi file**. Dùng `docker compose up -d api` để Compose áp dụng thay đổi rồi kiểm tra lại.

### Chỉ bỏ một biến khỏi `environment` không luôn xóa được nó

Giả sử bạn viết `FEATURE_FLAG` trong `env_file` và file override không nhắc lại biến. **Không khai báo lại** biến không đồng nghĩa xóa nó.

Tương tự, nếu Compose base đã cấp:

~~~yaml
environment:
  DEBUG_MODE: "true"
~~~

rồi override chỉ viết:

~~~yaml
environment:
  APP_MODE: production
~~~

mapping được merge theo key; `DEBUG_MODE` có thể vẫn còn. Bài học là **phải xem mô hình đã ghép đầy đủ**, không chỉ xem file override cuối cùng.

### Trị rỗng, không có value và unset

Cần phân biệt:

~~~yaml
environment:
  FEATURE_FLAG: ""
~~~

~~~yaml
environment:
  FEATURE_FLAG:
~~~

~~~yaml
environment:
  FEATURE_FLAG: !reset null
~~~

- `""` là **chuỗi rỗng**. Code có thể thấy biến tồn tại nhưng value bằng rỗng.
- Key không có giá trị cụ thể có cơ chế lấy từ environment hoặc bị unset tùy nguồn/cách biểu diễn; **đừng coi nó như một câu lệnh xóa tuyệt đối** trong mọi tình huống.
- `!reset null` là custom Compose YAML tag được hỗ trợ trên các bản CLI phù hợp để loại/reset giá trị kế thừa khi merge; không phải YAML parser nào cũng hiểu.
- Trên phiên bản Compose hỗ trợ, `!override` có thể thay toàn bộ một mapping/list thay vì merge; cần review kỹ các key bắt buộc và xác minh output.

**Để xác định biến thực sự vắng mặt**, kiểm tra ở mô hình cuối và trong container mới:

~~~bash
docker compose exec api sh -c 'if printenv FEATURE_FLAG >/dev/null; then echo present; else echo absent; fi'
~~~

Trong một bài học môi trường khác có thể dùng Python:

~~~bash
docker compose exec api python -c "import os; print('present' if 'FEATURE_FLAG' in os.environ else 'absent')"
~~~

Không dùng điều kiện `[ -z "$FEATURE_FLAG" ]` làm bằng chứng chắc chắn rằng biến vắng mặt: nó có thể đúng khi biến **tồn tại nhưng rỗng**.

## 11. Thêm file `compose.debug.yaml` để quan sát merge nhiều lớp

Tạo file override **của lab**:

~~~yaml
services:
  api:
    environment:
      APP_MODE: "debug"
      LOG_LEVEL: "trace"
      FEATURE_FLAG: "false"
    ports:
      - "127.0.0.1:8081:8000"
~~~

Lệnh đọc model:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml config -q
docker compose -f compose.yaml -f compose.debug.yaml config
~~~

Hãy tìm:

- `APP_MODE=debug`: override sau ghi đè giá trị trước.
- `LOG_LEVEL=trace`: override sau ghi đè.
- `FEATURE_FLAG=false`: `environment` có key trùng nên ưu tiên hơn `env_file`.
- `LEGACY_ENDPOINT` và `CUSTOM_NOTE`: **vẫn tồn tại** vì override không xóa chúng.
- **Cả hai host port** `8080` và `8081` có thể cùng xuất hiện: `ports` của Compose có quy tắc ghép theo khóa định danh, nên port mới khác `published` không tự thay port cũ.
- `DB_HOST=db` và `DB_PORT=5432` vẫn được cấp dù file debug không nhắc lại.

### Ví dụ output đã chuẩn hóa

~~~yaml
services:
  api:
    environment:
      APP_MODE: debug
      LOG_LEVEL: trace
      FEATURE_FLAG: "false"
      LEGACY_ENDPOINT: http://legacy.invalid:9090
      CUSTOM_NOTE: from-api-env-file
      RELEASE_LABEL: lab-v1
      DB_HOST: db
      DB_PORT: "5432"
    ports:
      - target: 8000
        published: "8080"
        host_ip: 127.0.0.1
        protocol: tcp
      - target: 8000
        published: "8081"
        host_ip: 127.0.0.1
        protocol: tcp
~~~

Đây là **trích đoạn tương đương, không phải output nguyên văn**. Thứ tự và định dạng chuẩn hóa có thể khác tùy CLI. Đặc biệt, tên volume/network có thể mang tiền tố project.

**Không chạy ngay `up` nếu mô hình cuối giữ một port hoặc biến không được phép.** Bước `config` là cơ hội chặn lỗi trước triển khai.

### Lệnh runtime phải dùng cùng bộ file

Nếu bạn đã quyết định chạy lab theo override:

~~~bash
docker compose -f compose.yaml -f compose.debug.yaml up -d --wait db api
docker compose -f compose.yaml -f compose.debug.yaml ps -a
docker compose -f compose.yaml -f compose.debug.yaml exec api printenv APP_MODE
docker compose -f compose.yaml -f compose.debug.yaml exec api printenv FEATURE_FLAG
~~~

Không dùng `docker compose exec api ...` trần nếu có khả năng project/file selection khác. Trong trường hợp lab chỉ có một project và default file như nhau, có thể vẫn trỏ đúng container, nhưng **đó không phải giả định nên mang sang CI hoặc môi trường nhiều project**.

### Tại sao bỏ `ports` trong override không đóng được host port cũ?

Compose merge không đơn giản “file sau thay service trước”. Với `ports`, những mapping khác key có thể được **giữ thêm**. Với `volumes` của service, merge có quy tắc dựa vào mount target; với `environment`, merge theo key. Nếu muốn xóa hẳn hoặc thay toàn bộ danh sách, cần thiết kế file nền tối thiểu, hoặc dùng custom tags như `!reset`/`!override` trên CLI hỗ trợ rồi kiểm tra `config`.

Một output `config` có host port cũ là **bằng chứng mô hình chưa được làm sạch**; đừng đợi tới lúc container publish nó rồi mới phát hiện.

## 12. Phân biệt `exec -e`, `run -e` và environment của service đang chạy

Ba thao tác rất dễ bị dùng sai khi debug:

| Lệnh | Nơi biến được đặt | Có thay process API chính đang chạy? |
| --- | --- | --- |
| `docker compose exec -e LOG_LEVEL=trace api ...` | Process **mới** do `exec` khởi tạo trong container hiện có | **Không.** |
| `docker compose run --rm -e LOG_LEVEL=trace api ...` | **One-off container** do `run` tạo | **Không.** |
| Sửa Compose YAML rồi `docker compose up -d api` | Config dùng để tạo/recreate service container | Có thể thay environment của **process API mới** sau recreate. |

### Thử `exec -e`

~~~bash
docker compose exec -e LOG_LEVEL=temporary api printenv LOG_LEVEL
docker compose exec api printenv LOG_LEVEL
curl http://127.0.0.1:8080/info
~~~

Lệnh đầu có thể in `temporary`, nhưng lệnh thứ hai và API endpoint vẫn thấy giá trị thật của container đã được tạo. Điều đó chứng minh `exec -e` **không sửa environment của server Python đang chạy**. Nếu bạn chỉ nhìn dòng đầu mà kết luận “đã bật log trace cho API”, bạn sẽ chẩn đoán sai.

### Thử `run -e` cho one-off container

~~~bash
docker compose run --rm --no-deps -e LOG_LEVEL=one-off \
  api python -c "import os; print(os.environ.get('LOG_LEVEL'))"
~~~

Lệnh này tạo một **container khác** từ cấu hình service `api`, chạy một command ngắn, rồi xóa container sau khi kết thúc. `--no-deps` ngăn Compose khởi động dependency trong lần run thử, nhưng không làm thay đổi network/volume/environment đã khai báo cho container run. Vì lệnh chỉ đọc biến, không cần database.

Container API dài hạn **không bị cập nhật** bởi `run -e`. Khi đọc trạng thái, phải phân biệt ID/container name của one-off run với service container của `up`.

**Không dùng `run -e PASSWORD=...` để nhập secret thật nếu không có quy trình bảo vệ đầu ra/command history phù hợp.** Ở lab chỉ dùng biến demo `LOG_LEVEL`.

## 13. Xem image default và container environment một cách an toàn

Docker image có thể khai báo `ENV` trong Dockerfile, và một số entrypoint có thể bổ sung environment cho tiến trình con. Khi Compose không ghi đè, image `ENV` có thể trở thành giá trị mặc định của container.

Ví dụ minh họa (không phải Dockerfile của lab):

~~~dockerfile
FROM python:3.12-alpine
ENV APP_MODE=image-default
CMD ["python", "-m", "http.server", "8000"]
~~~

Nếu Compose đặt `APP_MODE: staging` cho service, environment khi tạo container thường dùng `staging` thay vì `image-default`. Nếu Compose không cấp key, image default có thể được dùng. Một process shell/entrypoint cũng có thể thực hiện `export APP_MODE=...` rồi chạy ứng dụng, tạo khác biệt so với ENV ban đầu trong container metadata.

Vì thế:

- **`docker image inspect`** có thể cho biết image-level ENV mặc định (cần tránh công khai nội dung nhạy cảm).
- **`docker container inspect`** có thể cho biết environment gắn lúc Docker tạo container (cũng nhạy cảm).
- **`docker compose exec api printenv KEY`** cho biết environment của process được exec vào container.
- **Log/endpoint allowlist** có thể cho thấy ứng dụng thực tế đọc/sử dụng biến nào.

### Đối chiếu đúng container ID

~~~bash
docker compose ps -q api
docker compose ps -a
~~~

Với container ID thật:

~~~bash
docker container inspect <API_CONTAINER_ID>
~~~

Tìm `Config.Env`, `Config.Image`, `HostConfig.PortBindings`, `NetworkSettings.Networks`, `Mounts` và trạng thái container. **Không copy nguyên output inspect vào chỗ công khai**; phần `Config.Env` có thể có token/password, các đường dẫn mount hoặc mạng nội bộ cũng có thể nhạy cảm.

Để chẩn đoán một biến **không nhạy cảm** như `LOG_LEVEL`, lệnh allowlist `docker compose exec api printenv LOG_LEVEL` thường an toàn và nhanh hơn dump toàn bộ `Config.Env`. Nếu ứng dụng sử dụng một cơ chế cấu hình không dựa trên environment (config file, CLI flag, secret file), phải xác minh ở **nguồn đó** thay vì giả định mọi giá trị đều nằm trong `printenv`.

## 14. Secret file là một nguồn cấu hình khác environment

Lab dùng:

~~~yaml
services:
  db:
    environment:
      POSTGRES_PASSWORD_FILE: "/run/secrets/db_password"
    secrets:
      - db_password

secrets:
  db_password:
    file: ./secrets/db_password.txt
~~~

Ở đây:

- `POSTGRES_PASSWORD_FILE` là **chuỗi đường dẫn** trong environment, không phải mật khẩu.
- `db_password` được Compose cấp cho service `db` thành file theo target của secret.
- Entry point của official PostgreSQL image biết cách đọc `POSTGRES_PASSWORD_FILE` khi khởi tạo theo quy ước của image.
- Service `api` **không được cấp secret DB** trong lab, vì nó chỉ dùng TCP probe.
- `docker compose config` có thể hiển thị đường dẫn source của file secret; nó **không nhất thiết tiết lộ nội dung**, nhưng đường dẫn cũng có thể là metadata nhạy cảm.

**Đừng dùng:**

~~~bash
docker compose exec db cat /run/secrets/db_password
~~~

làm một bước điều tra bình thường. Thay vào đó, khi cần kiểm tra file tại runtime, chỉ xác minh sự hiện diện/khả năng đọc mà **không in nội dung**; đồng thời giới hạn ai được phép `exec` vào database.

Một ví dụ kiểm tra không lộ plaintext:

~~~bash
docker compose exec db sh -c 'test -s /run/secrets/db_password && echo secret-file-present'
~~~

Kết quả chỉ nói rằng file có dữ liệu theo kiểm tra của tiến trình shell, không xác minh password hiện tại có khớp role PostgreSQL đã được khởi tạo trên named volume hay không.

### Thay file secret không đồng nghĩa đổi credential database

Nếu PostgreSQL đã khởi tạo cluster trong `db_data`, thay `secrets/db_password.txt` không tự thay password role `labuser` đã lưu trong database. Lúc ấy, `POSTGRES_PASSWORD_FILE` của image chủ yếu phục vụ giai đoạn initialization; rotation password của cluster đang chạy cần thao tác SQL/quy trình quản trị phù hợp.

Đó là một ví dụ điển hình về **cấu hình nguồn đã thay nhưng trạng thái dữ liệu bền vững không thay theo**. Không xóa named volume để “làm cho secret có hiệu lực” trên DB chứa dữ liệu cần giữ.

## 15. Log và healthcheck bổ sung gì cho kiểm tra biến?

Sau khi xác nhận biến runtime, tiếp tục:

~~~bash
docker compose ps -a
docker compose logs --tail=80 api
docker compose logs --tail=80 db
curl -i http://127.0.0.1:8080/health
curl -i http://127.0.0.1:8080/info
~~~

Mỗi phép kiểm tra trả lời câu hỏi khác nhau:

| Phép kiểm tra | Chứng minh điều gì? | Cảnh báo |
| --- | --- | --- |
| `ps -a` | Container running/exited/unhealthy, service name và ports | Không chứng minh APP_MODE/LOG_LEVEL đã được app sử dụng. |
| `logs api` | Process API đã khởi động, có lỗi Python hoặc bind mount không | Log có thể chứa dữ liệu nhạy cảm từ ứng dụng thật. |
| `logs db` | Khởi tạo PostgreSQL, health/connection errors | Không in password; đừng chia sẻ log chưa kiểm tra. |
| `/health` | API có thể trả HTTP 200/503 dựa trên TCP tới DB | Không thay phép thử đăng nhập SQL. |
| `/info` | Code Python đọc các biến allowlist nào | Chỉ phù hợp demo; production không nên expose endpoint debug dạng này công khai. |
| `docker compose exec api printenv KEY` | Key runtime cụ thể có giá trị gì | Key có thể là secret; phải chọn lọc cẩn thận. |

Một lỗi như “API healthy nhưng `LOG_LEVEL` không đổi” không thể sửa bằng việc thêm `depends_on`: dependency readiness không quyết định khi nào environment mới được cấp cho container. Ngược lại, `LOG_LEVEL` đúng nhưng API không kết nối DB có thể là lỗi network/hostname/port hoặc PostgreSQL chưa sẵn sàng; phải tách từng lớp.

### Healthcheck và startup dependency

Lab khai báo:

~~~yaml
depends_on:
  db:
    condition: service_healthy
~~~

Điều này giúp Compose chờ DB healthy khi khởi động API, nhưng **không tự retry mọi request lỗi sau đó**. Healthcheck PostgreSQL dùng `pg_isready` để nhận biết server sẵn sàng kết nối, **không kiểm thử đầy đủ user/password/schema**. Khi cần xác minh DB integration thật, dùng client SQL với quyền/credential được cấp có chủ đích.

## 16. Workflow điều tra có thể lặp lại

Một quy trình nên theo thứ tự từ **cấu hình → container → tiến trình → hành vi**:

~~~mermaid
flowchart TD
    S["Ghi nhận triệu chứng<br/>giá trị expected/actual"]
    C["Xác định -f, -p, profile,<br/>Docker context, --env-file"]
    M["docker compose config<br/>giá trị đã merge/nội suy"]
    Q{"Model đúng?"}
    F["Xem shell, .env, env_file,<br/>environment, file order"]
    R["docker compose ps -q<br/>container ID / created state"]
    E["exec printenv KEY<br/>chỉ key không nhạy cảm"]
    Z{"Runtime khớp model?"}
    U["up -d/recreate theo kế hoạch<br/>không chỉ restart"]
    H["Endpoint/health/logs<br/>đúng behavior?"]
    T["Lưu bằng chứng đã redact<br/>và kết luận nguyên nhân"]
    S --> C --> M --> Q
    Q -->|"Không"| F --> M
    Q -->|"Có"| R --> E --> Z
    Z -->|"Không"| U --> R
    Z -->|"Có"| H --> T
~~~

### Checklist tuần tự

1. **Xác nhận triệu chứng:** key nào sai, giá trị kỳ vọng và giá trị quan sát; có phải process của service đang chạy thực sự dùng key ấy?
2. **Chọn đúng đích:** `docker context show`, `-p`, project `name`, bộ `-f` và profiles.
3. **Chọn đúng nguồn biến:** shell, `.env`/`--env-file`, `services.env_file`, `services.environment`, image `ENV`; không công khai bí mật.
4. **Render mô hình:** `docker compose config`. Nếu model sai, **chưa cần vào container**; sửa nguồn/merge trước.
5. **Xác định container hiện tại:** `ps -q`, trạng thái, thời điểm recreate, image và mounts.
6. **Kiểm tra runtime key được phép:** `exec printenv KEY`; phân biệt `exec -e`/`run -e` với environment của service chính.
7. **Nếu stale, áp dụng lại cấu hình:** `up -d` với đúng args/ý định, kiểm tra recreations. Không xóa dữ liệu DB.
8. **Nếu runtime đúng mà app sai:** xem code đọc config, default trong framework, file config, command-line args, secret mounts hoặc cache ứng dụng.
9. **Đánh giá hành vi:** HTTP response, log đã redact, healthcheck, integration test.
10. **Ghi kết luận có bằng chứng:** ghi command và nguồn đã dùng, nhưng che token/password; tránh chỉ ghi “restart lại thì được”.

Một kết luận tốt có dạng:

> `compose.yaml` dùng `LOG_LEVEL: "${LOG_LEVEL:-info}"`. Shell runner đang cấp `LOG_LEVEL=trace`, vì vậy `docker compose config` ra `trace`. Container được tạo ở lần chạy trước có `info`, chưa recreate. Sau khi xác nhận nguồn và chạy `up -d api` với đúng project/file, `exec printenv LOG_LEVEL` và endpoint demo cùng ra `trace`.

Kết luận này chỉ ra **nguồn, tầng sai lệch, thao tác và phép kiểm chứng**, tốt hơn câu “đã sửa env”.

## 17. Các kịch bản lỗi thường gặp

| Triệu chứng | Khả năng cao | Lệnh/điểm kiểm tra |
| --- | --- | --- |
| `.env` có `LOG_LEVEL=info` nhưng `config` ra `trace` | Shell đang có `LOG_LEVEL=trace` hoặc dùng nguồn nội suy khác | Kiểm tra shell và `config --environment` an toàn. |
| `config` đúng nhưng `exec` vẫn ra giá trị cũ | Container chưa recreate sau thay đổi | `ps -q api`, `up -d api`, kiểm tra lại. |
| `restart api` không cập nhật environment | Restart container cũ | Dùng `up` để áp dụng Compose model mới. |
| Biến chỉ nằm trong `.env` nhưng không thấy ở container | Chưa tham chiếu/khai báo runtime | Xem `environment`/`env_file` của service. |
| Biến từ `env/api.env` còn dù override không nhắc | Service env_file vẫn cấp key | Xem mô hình đã merge và nguồn `env_file`. |
| `environment` và `env_file` cùng có `APP_MODE` | Environment thắng env_file theo key | Xem `config`, kiểm tra đúng lớp. |
| `FEATURE_FLAG=""` nhưng code nhận “có biến” | Chuỗi rỗng khác key vắng mặt | Kiểm tra membership trong `os.environ`. |
| `config --no-env-resolution` không thấy value | Đang yêu cầu không resolve env_file | Dùng `config` thường/kiểm tra runtime. |
| `config --environment` có key nhưng `exec` không có | Key chỉ dùng cho nội suy, không cấp container | Xem nơi key được tham chiếu trong YAML. |
| `exec -e LOG_LEVEL=x` in x nhưng API vẫn cũ | Chỉ override process exec | Đừng nhầm với process chính, dùng `up` nếu cần sửa service env. |
| `run -e` test được nhưng service `up` không đổi | One-off container độc lập | Xem service container hiện tại. |
| `compose.debug.yaml` thêm host port 8081 nhưng 8080 vẫn tồn tại | Compose merge danh sách `ports` | Xem toàn bộ `config.ports`, loại port kế thừa có chủ đích. |
| Container API khác project so với file đang xem | Sai `-p`/`COMPOSE_FILE`/context | Ghi đầy đủ args, xem container labels/names. |
| Sửa `DB_HOST=db` mà API vẫn lỗi | Container stale hoặc sai network/DNS/DB readiness | `config` → `exec` → `ps`/logs/health. |
| Container có ENV đúng nhưng app dùng default | Code/framework không đọc key hoặc bị CLI/config file override | Xem app config precedence/log safe, không chỉ `printenv`. |
| Log debug vẫn bật dù `LOG_LEVEL=warn` | App logger không đọc biến hoặc chỉ đọc lúc start | Kiểm tra app startup/config, cần reload/restart đúng cách. |
| PostgreSQL password file mới nhưng auth thất bại | DB role password đã khởi tạo trong volume cũ | Kiểm tra rotation SQL, không xóa volume. |
| `config` lộ credential trong CI log | In toàn bộ rendered environment/inputs | Không log raw config, dùng redaction và restricted access. |
| Thay file bind mount nhưng app không reload | Runtime không có watcher hoặc chưa restart process | Kiểm tra file trong container và command của app. |
| Database healthy nhưng API báo auth fail | `pg_isready` không test SQL credential ứng dụng | Tạo phép thử SQL/auth riêng. |
| `docker compose config -q` PASS nhưng host port bị chiếm | Cấu hình hợp lệ nhưng runtime host đang có process khác | `ps`, logs, Engine error, chọn host port đúng. |

### Sai lớp chẩn đoán dễ gây tốn thời gian

Khi `LOG_LEVEL` sai, thay network hoặc thêm `ports` hầu như không giúp. Khi API không phân giải được `db`, việc sửa `.env` chưa chắc hữu ích nếu network membership sai. Khi DB auth fail do password cũ trong named volume, `docker compose down --volumes` có thể xóa dữ liệu và **che nguyên nhân**, không phải giải pháp bền vững.

Hãy sửa **đúng tầng** nơi phép kiểm tra đầu tiên bắt đầu khác kỳ vọng.

## 18. An toàn khi đọc environment và chia sẻ bằng chứng

**Environment không phải kho bí mật mặc định.** Trong thực tế nó có thể chứa API keys, mật khẩu, token, DSN, header nội bộ và thông tin nhận dạng hệ thống. Các công cụ chẩn đoán rất dễ vô tình làm lộ chúng.

### Không làm

~~~bash
# Không nên dùng để gửi vào log/ticket công khai:
docker compose config
docker compose config --environment
docker compose exec api env
docker container inspect <CONTAINER_ID>
~~~

Bốn lệnh này **không phải bị cấm sử dụng**, nhưng output có thể chứa dữ liệu nhạy cảm. Hãy chỉ chạy trong phạm vi quyền cho phép, không stream nguyên văn lên hệ thống logging công cộng. Lệnh `docker compose config` vẫn cực kỳ hữu ích để điều tra, chỉ cần có **kỷ luật xử lý output**.

### Nên làm

- Chọn đúng key **không nhạy cảm** khi `exec`, ví dụ `APP_MODE`, `LOG_LEVEL`, `DB_HOST`, `DB_PORT`.
- Với key nhạy cảm, xác nhận **sự tồn tại, quyền đọc và nguồn cấp** mà không in giá trị; tuyệt đối không chèn secret vào câu thông báo lỗi của app.
- Thu config trong môi trường có kiểm soát; chia sẻ **mô hình đã redact** và tên key, không chia sẻ raw password/token.
- Tránh bật shell tracing `set -x` quanh những lệnh có thể đưa credential vào arguments.
- Không in toàn bộ `os.environ` vào HTTP debug endpoint; lab chỉ dùng `SAFE_KEYS` và phải tắt hoặc bảo vệ endpoint trong hệ thống thật.
- Không để log CI lưu connection string chứa username/password hoặc raw `docker inspect`.
- Với secret manager, dùng policy truy cập/rotation của tổ chức; không sao chép secret sang `.env` chỉ để tiện debug.
- Đánh giá lại các biến “không nhạy cảm” trước khi public: hostname nội bộ, địa chỉ legacy, tên môi trường và version có thể là metadata cần bảo vệ.
- Nếu đã lỡ chia sẻ secret, thực hiện quy trình thu hồi/rotation và xử lý incident; xóa một dòng log không luôn loại bỏ mọi bản sao.

### Một bản báo cáo điều tra nên ghi gì?

~~~text
Service: api
Project: effective-config-lab
Compose inputs: compose.yaml, .env (có nguồn override shell? có/không)
Expected LOG_LEVEL: warn
Rendered LOG_LEVEL: warn
Running container LOG_LEVEL: info
Observed app behavior: vẫn dùng info
Cause: chưa recreate sau khi đổi .env
Action: docker compose up -d api
Result: new container / runtime LOG_LEVEL=warn
Secrets: không ghi giá trị; chỉ xác minh file/grants phù hợp
~~~

Những thông tin này đủ để một đồng đội tái hiện **lý do sai lệch** mà không cần được xem mật khẩu DB.

## 19. CI: kiểm tra mô hình cuối trước khi tạo container

Trong pipeline, có thể kiểm tra cấu hình đã tính ra cho đúng tập file, profile và nguồn env:

~~~bash
docker compose -f compose.yaml config -q
docker compose -f compose.yaml config --services
docker compose -f compose.yaml config --format json
~~~

**Không chạy `config --format json` rồi upload nguyên output nếu environment chứa secrets.** Với những key không nhạy cảm, parser JSON của CI có thể xác nhận:

- `services.api.environment.APP_MODE` thuộc tập giá trị cho phép.
- `services.api.environment.DB_HOST` đúng tên service `db`.
- `services.api.environment.DB_PORT` đúng port nội bộ `5432`.
- `services.db.ports` vắng mặt khi DB chỉ phục vụ container.
- `services.api.ports` bind host IP được phép.
- `db.secrets` và volume được khai báo đúng phạm vi.
- Không còn `FEATURE_FLAG` hay `LEGACY_ENDPOINT` khi môi trường production cấm chúng.
- Mô hình không vô ý giữ port/mount từ một file override khác.

**Lưu ý:** kiểm tra config là điều kiện **cần nhưng chưa đủ**. CI vẫn phải dựng container, chạy healthcheck và test hành vi/credential khi phù hợp. Nếu shell của runner có biến khác laptop, `config` sẽ phản ánh môi trường runner; nên kiểm tra ngay trong runner thay vì chỉ dựa vào file render ở laptop.

### Script POSIX minh họa với điều kiện dừng

~~~sh
#!/bin/sh
set -eu

docker compose -f compose.yaml config -q

# Đọc allowlist các biến không nhạy cảm sau khi API đã được tạo.
docker compose -f compose.yaml up -d --wait db api
docker compose -f compose.yaml exec -T api python -c \
  'import os; assert os.environ.get("DB_HOST") == "db"'

# Việc cleanup cần phù hợp nhu cầu giữ volume dữ liệu.
docker compose -f compose.yaml down
~~~

Đây chỉ là **ví dụ bước kiểm tra môi trường**, chưa phải một CI pipeline production đầy đủ. Nếu assertion hoặc lệnh `up` lỗi khi `set -e` đang bật, dòng `down` phía sau có thể **không được chạy**. Pipeline thật cần cleanup trong finally/trap/job teardown, giữ exit code test và quản lý project name/volume theo phạm vi riêng. Không dùng `down --volumes` mặc định với dữ liệu cần giữ.

### Đừng hiểu “không có secret trong config” là “không cần bảo vệ config”

Một số chiến lược cấp secret cho file chỉ thể hiện target path trong `config`, nhưng vẫn có thể lộ đường dẫn host, tên secret hoặc cấu trúc nội bộ. Các service khác có thể đã đưa token vào `environment`. Do đó hãy xử lý config và inspect như **artifact có thể nhạy cảm**, áp dụng redaction và quyền truy cập thích hợp.

## 20. Bài tập thực hành

**Bài 1 — Ba lớp quan sát.** Giải thích sự khác nhau giữa giá trị trong `.env`, giá trị từ `docker compose config` và giá trị mà `docker compose exec api printenv LOG_LEVEL` trả về. Khi nào ba giá trị có thể không trùng?

**Bài 2 — Dựng lab.** Tạo `compose.yaml`, `.env`, `env/api.env`, `api/server.py` và file secret. Chạy `config -q`, `up -d --wait db api`, rồi đọc `/info`. Ghi lại nguồn của mỗi key trong `environment_allowlist`.

**Bài 3 — Biến chỉ dùng cho nội suy.** `API_PORT=8080` trong `.env` dùng tạo host port. Vì sao `docker compose exec api printenv API_PORT` có thể báo key vắng mặt? Lệnh nào xác minh port publish thật?

**Bài 4 — Key bị ghi đè.** `APP_MODE` và `LOG_LEVEL` có cả trong `env/api.env` lẫn `services.api.environment`. Hãy dự đoán giá trị cuối và dùng `config`/`exec` xác minh precedence.

**Bài 5 — Key từ env_file còn lại.** Vì sao `FEATURE_FLAG=true` và `LEGACY_ENDPOINT` vẫn tồn tại dù `services.api.environment` không nhắc tới? Điều gì xảy ra khi dùng một override chỉ đổi `APP_MODE`?

**Bài 6 — Shell precedence.** Dùng `LOG_LEVEL=trace docker compose config` trên shell POSIX hoặc cơ chế tương đương trong PowerShell. Vì sao kết quả có thể khác `LOG_LEVEL=info` trong `.env` mà không cần sửa file?

**Bài 7 — Xem input nội suy.** So `docker compose config --environment` với `docker compose exec api printenv LOG_LEVEL`. Hai lệnh có cùng mục đích không? Vì sao không được dump nguyên output vào CI log?

**Bài 8 — Không nội suy.** Dùng `docker compose config --no-interpolate` trên phiên bản hỗ trợ. Tìm các biểu thức `${APP_MODE:-development}` và `${API_PORT:-8080}`, rồi giải thích vì sao output này không phải mô hình cuối dùng để chạy app.

**Bài 9 — Không resolve env_file.** So `docker compose config` với `--no-env-resolution`. Việc key `FEATURE_FLAG` không được expand trong một dạng output có chứng minh container không nhận nó không?

**Bài 10 — Restart không áp dụng environment mới.** Đổi `LOG_LEVEL=info` thành `LOG_LEVEL=warn` trong `.env`. Chạy `config`, `restart api` và `exec`. Ghi nhận sự khác biệt và cách áp dụng bằng `up -d api`.

**Bài 11 — Recreate và ID.** Ghi ID container API trước và sau khi đổi một key trong Compose rồi chạy `up -d api`. Khi nào ID thay? Vì sao ID giống nhau không đủ chứng minh mọi cấu hình mới đã có hiệu lực?

**Bài 12 — Override nhiều file.** Tạo `compose.debug.yaml` theo lab. Dùng `-f compose.yaml -f compose.debug.yaml config`. Giải thích vì sao hai host port `8080` và `8081` có thể cùng tồn tại và `LEGACY_ENDPOINT` vẫn còn.

**Bài 13 — `exec -e`.** Chạy `docker compose exec -e LOG_LEVEL=temporary api printenv LOG_LEVEL` rồi kiểm tra `/info`. Vì sao endpoint không cần thay theo giá trị `temporary`?

**Bài 14 — `run -e`.** Tạo one-off container bằng `docker compose run --rm --no-deps -e LOG_LEVEL=one-off ...`. So với service container đang chạy. Tại sao test one-off không phải một cách cập nhật môi trường của API dài hạn?

**Bài 15 — Empty so với absent.** So key `FEATURE_FLAG: ""`, key không có value và `!reset null` khi CLI hỗ trợ. Viết phép thử Python để phân biệt key không tồn tại với key tồn tại nhưng là chuỗi rỗng.

**Bài 16 — Secret không nằm trong environment plaintext.** Trong lab, `POSTGRES_PASSWORD_FILE` chứa gì? Tại sao không dùng `printenv` toàn bộ hoặc `cat /run/secrets/db_password` để gửi kết quả debug? Điều gì xảy ra nếu đổi file secret trên PGDATA đã khởi tạo?

**Bài 17 — Sửa sai project.** Một người dùng `-p staging` cho `up` nhưng dùng `docker compose ps` không có `-p` khi điều tra. Những dấu hiệu nào giúp phát hiện đang đọc container của project khác?

**Bài 18 — Image ENV.** Cho một image có `ENV APP_MODE=image-default`. Nếu Compose cấp `APP_MODE=production`, tiến trình container thấy gì? Nếu app entrypoint tự override biến, bạn kiểm tra ở tầng nào?

**Bài 19 — Runtime đúng, app sai.** `exec printenv LOG_LEVEL` trả `warn` nhưng log ứng dụng vẫn verbose. Hãy nêu ít nhất bốn khả năng ở lớp ứng dụng/framework, ví dụ hard-coded logger, command flag, config file, cache cấu hình hoặc một process khác đang chạy.

**Bài 20 — Báo cáo incident.** Viết một báo cáo ngắn cho lỗi môi trường: expected `FEATURE_FLAG=false`, rendered `true`, container `true`, API trả `true`. Chỉ ra nguồn cần sửa và phép thử xác nhận mà **không đưa các secrets khác vào báo cáo**.

**Bài 21 — Policy CI.** Thiết kế những assertion đọc mô hình Compose JSON đã render: API host port chỉ loopback, DB không publish host port, `DB_HOST=db`, `APP_MODE` thuộc allowlist, không có biến debug bị cấm, secret grants chỉ cấp đúng service. Vì sao vẫn phải chạy integration tests ở runtime?

**Tiêu chí đạt:** bạn biết phân biệt **nguồn nội suy CLI**, **environment do service nhận khi tạo container**, và **cấu hình mà ứng dụng thực sự sử dụng**; dùng đúng `docker compose config`/`--environment`/`--no-interpolate`/`--no-env-resolution` trên phiên bản hỗ trợ; biết cách kiểm tra từng key bằng `exec` an toàn; hiểu merge nhiều file, precedence `environment` so với `env_file`, khác biệt `exec -e`/`run -e` và lý do `restart` không cấp environment mới; đồng thời biết giữ secrets/inspect/config ngoài kênh công khai.

## Ghi nhớ

**“Compose YAML ghi thế nào” không phải lúc nào cũng là “container đang chạy thấy thế ấy”.** Khi điều tra Docker Compose, hãy xác nhận đúng bộ file `-f`, project, profile và nguồn nội suy; dùng `docker compose config` để đọc **mô hình hiệu lực** rồi so với **runtime container** qua `ps`/`exec`/`inspect` và hành vi ứng dụng. `.env`/`--env-file` chủ yếu cung cấp giá trị **nội suy**, còn `services.env_file` và `environment` cấp biến **cho container**; `environment` có thể ghi đè theo key, và một key vắng mặt trong override không nhất thiết bị xóa. `docker compose restart` không phải lệnh cấp lại environment mới; cần `up`/recreate khi cấu hình tạo container thay đổi. `exec -e` và `run -e` chỉ đổi môi trường của process/container thử nghiệm tương ứng. Cuối cùng, **không in toàn bộ environment, config hoặc inspect chứa secrets** chỉ để giải quyết một lỗi: hãy kiểm tra allowlist, đọc đúng tầng và ghi kết luận có bằng chứng đã được bảo vệ.
