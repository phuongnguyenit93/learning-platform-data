# Phân phối cấu hình và bí mật riêng theo môi trường

## Mục tiêu và tình huống thực tế

Trong chương **Quản lý nhiều môi trường** của module **DEVOPS_DOCKER_COMPOSE**, cùng một ứng dụng nhiều container thường cần vận hành ở **development**, **test/CI**, **staging** và **production**. Các service có thể giữ nguyên vai trò — API, database, cache, gateway, healthcheck, network, volume — nhưng **giá trị cấu hình, quyền truy cập và dữ liệu bí mật phải khác nhau theo môi trường**.

Ví dụ:

- Development có thể dùng PostgreSQL hoặc Redis chạy trong Docker Compose, dữ liệu mẫu và cổng chỉ bind loopback.
- Test/CI cần dữ liệu và credential dùng một lần, có thể hủy sau pipeline; không được truy cập database production.
- Staging thường mô phỏng topology, healthcheck và chính sách triển khai gần production, nhưng **không dùng chung bí mật và dữ liệu production**.
- Production cần bí mật được cấp từ hệ thống quản lý secret có kiểm soát, phân quyền, rotation, backup, giám sát và quy trình rollback; không chỉ là một file `.env` đặt trên máy phát triển.

Một anti-pattern nguy hiểm là giữ các biến cho mọi môi trường trong cùng một `compose.yaml`:

~~~yaml
services:
  api:
    environment:
      APP_ENV: production
      DATABASE_PASSWORD: "actual-production-password"  # KHÔNG LÀM
    ports:
      - "0.0.0.0:8000:8000"
~~~

Nếu người phát triển dùng lại file này để debug, production password có thể lộ qua Git, terminal, container metadata, log hoặc các công cụ kiểm tra cấu hình. Đồng thời, host port công khai có thể được mở ngoài ý muốn.

Bài học tập trung vào một nguyên tắc:

> **Giữ mô hình ứng dụng và image nhất quán, nhưng phân phối cấu hình thông thường và bí mật theo đúng môi trường, chỉ cho đúng service, đúng vòng đời và đúng quyền.**

Sau bài học, bạn có thể:

1. Phân biệt **biến nội suy Compose**, **biến môi trường trong container**, **Compose configs** và **Compose secrets**.
2. Chọn `--env-file`, `environment`, `env_file`, `configs` hoặc `secrets` phù hợp với từng loại dữ liệu.
3. Tránh nhầm `.env` với kho bí mật được mã hóa, và tránh in secrets qua `docker compose config`.
4. Phân phối cấu hình dev/test/staging bằng **cùng `compose.yaml`**, nhưng thay source file và giá trị môi trường một cách tường minh.
5. Cô lập **project name, network, named volume, published port và credential** giữa những môi trường có thể chạy đồng thời.
6. Thực hành một stack **Python API + Redis + inspector**, với config file thông thường và API token file riêng cho từng môi trường.
7. Kiểm tra **token dev không được dùng để xác thực vào test**, và service không được cấp secret thì không đọc được file secret.
8. Thiết kế quy trình CI/CD đưa bí mật từ secret manager vào runtime mà không ghi vào repository/artifact.
9. Hiểu rotation, revoke, versioning, audit, quyền host và giới hạn bảo mật của Docker Compose local.
10. Chẩn đoán những lỗi do chọn nhầm env file, sai đường dẫn, nguồn biến ghi đè hoặc gắn nhầm secret.

**Phạm vi:** Các ví dụ là Docker Compose V2 chạy **standalone/local** trên Docker Engine. Quy tắc cấp secret file của Compose local **khác** hệ thống secrets trong Docker Swarm hoặc secret manager của nền tảng khác. Lab chỉ dùng credential giả lập, không chứa bí mật thật.

## 1. Cấu hình và bí mật không nên đi cùng một kênh

Đầu tiên hãy phân loại dữ liệu theo **tác hại khi bị lộ**, chứ không chỉ dựa vào tên có chữ `CONFIG` hay `SECRET`.

| Loại dữ liệu | Ví dụ | Có thể commit Git? | Cách phân phối gợi ý |
| --- | --- | --- | --- |
| Cấu hình thông thường | `APP_ENV=dev`, port nội bộ, log level | Thường có, sau review | `--env-file` để nội suy, `environment` hoặc Compose `configs` |
| Cấu hình theo môi trường nhưng nhạy cảm về topology | Internal hostname, tên endpoint, service discovery | Tùy chính sách nội bộ | Repo private/config management, không in log công khai |
| Bí mật xác thực | DB password, API token, OAuth client secret, private key | **Không** | Secret manager hoặc file secret được cấp theo service |
| Chứng chỉ TLS | Public certificate và private key | Public cert có thể công bố; **private key không** | Secrets/volume bảo vệ, quy trình cấp và rotation |
| Dữ liệu nghiệp vụ | SQL records, file uploads, backup | **Không** đưa lên Git như source config | Named volume, database/object storage, backup và quyền riêng |
| Biến để chọn triển khai | Project name, tên environment, Compose files | Có thể ghi trong script/release metadata | CLI `-p`, `-f`, `--env-file`, CI variables |
| Secret giả chỉ để test | Token sinh ngẫu nhiên/giá trị giả ngắn hạn | Không cần commit ngay cả khi là token demo | File tạm trong thư mục ignored, xóa sau lab |

**Một giá trị không phải mật khẩu vẫn có thể nhạy cảm.** Ví dụ hostname của hệ thống quản trị nội bộ, ID tài khoản cloud hay đường dẫn backup có thể tiết lộ kiến trúc. Quy tắc tối thiểu là: *giá trị nào tạo quyền truy cập hoặc giúp vượt ranh giới bảo mật thì không được phát tán như cấu hình công khai*.

Một chính sách thực dụng:

- **Source control:** lưu Compose model, file cấu hình **không bí mật**, template, cấu trúc tên biến và hướng dẫn tạo nguồn secret.
- **Secret store:** lưu **giá trị** bí mật thực, theo môi trường và theo service/ứng dụng.
- **Deployment job:** có quyền lấy đúng bí mật cần thiết, cấp ở thời điểm triển khai và tránh log/đính kèm giá trị.
- **Container:** chỉ nhận config và secret cần cho chính service đó.
- **Audit/rotation:** quản lý ai có quyền đọc/thay secret, thời hạn, phiên bản và lịch thu hồi.

## 2. Bốn cơ chế thường bị nhầm lẫn

Docker Compose có nhiều cơ chế truyền cấu hình. Chúng có **mục đích khác nhau**, và cùng tên biến không có nghĩa cùng ngữ cảnh.

| Cơ chế | Được Compose đọc khi nào? | Giá trị đi đâu? | Dùng cho secret? |
| --- | --- | --- | --- |
| `.env` mặc định hoặc `docker compose --env-file FILE` | Compose CLI nội suy `${VAR}` và xử lý một số biến CLI | **Không tự động** truyền toàn bộ vào container | **Không nên** lưu secret thật |
| `services.api.environment` | Khi tạo container | Environment của process container | **Tránh** đặt secret trực tiếp |
| `services.api.env_file` | Khi tạo container | Environment của process container từ file | **Không phải** kênh secrets bảo mật |
| `configs:` + service grant | Khi tạo/mount cấu hình | File cấu hình trong container, thường read-only | **Không** phù hợp cho secret |
| `secrets:` + service grant | Khi cấp secret cho container | File tại `/run/secrets/<name>` hoặc target đã khai báo | **Có**, nhưng Compose local file-backed có giới hạn |

### 2.1. `--env-file` là nguồn nội suy model, không phải tự động export vào container

Ví dụ:

~~~dotenv
# env/dev.env — chỉ chứa giá trị KHÔNG nhạy cảm
LAB_ENV=dev
LAB_HOST_PORT=18451
~~~

Trong Compose:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_ENV: ${LAB_ENV:?LAB_ENV is required}
    ports:
      - "127.0.0.1:${LAB_HOST_PORT:?LAB_HOST_PORT is required}:8000"
~~~

Chạy:

~~~bash
docker compose --env-file env/dev.env config --quiet
~~~

Compose dùng `LAB_ENV` và `LAB_HOST_PORT` để tạo mô hình. Bên trong container, ứng dụng nhận **`APP_ENV`** vì file Compose đã khai báo `environment:`, nhưng **không mặc nhiên nhận `LAB_HOST_PORT`** chỉ vì nó có trong `env/dev.env`.

**Cảnh báo nguồn ưu tiên:** Biến từ **môi trường shell/CI đang chạy Compose** có thể ghi đè giá trị cùng tên trong `--env-file`. Vì vậy `--env-file env/test.env` không phải tuyệt đối nếu runner đã export `LAB_ENV=prod`. Cần kiểm tra mô hình cuối và làm sạch các biến môi trường gây xung đột.

### 2.2. `environment` và `env_file` tạo environment của process

Ví dụ:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    env_file:
      - ./config/common.env
      - ./config/dev.env
    environment:
      LOG_LEVEL: debug
~~~

Các cặp key/value từ `env_file` được đưa vào container, với quy tắc ghi đè theo thứ tự file; `environment` có độ ưu tiên cao hơn `env_file` đối với những key được khai báo trùng theo quy tắc Compose.

Nhưng **environment thường có thể bị quan sát** qua công cụ quản trị Docker, process inspection, debug output, crash logs hoặc cách ứng dụng in cấu hình. Đừng chuyển từ `environment: PASSWORD: ...` sang `env_file: .env.production` rồi cho rằng password đã được bảo mật.

### 2.3. `configs` là file cấu hình thường, không phải kho secret

Ví dụ:

~~~yaml
services:
  api:
    configs:
      - source: app_banner
        target: /etc/banner.txt

configs:
  app_banner:
    file: ./environments/dev/banner.txt
~~~

Compose cung cấp file config tại `/etc/banner.txt`. Đây là cách thuận tiện với ứng dụng vốn đọc cấu hình từ file, ví dụ Nginx config, feature flags không nhạy cảm hoặc mẫu cấu hình đọc lúc khởi động.

**Không đặt private key/DB password trong Compose `configs`** chỉ vì file được mount read-only. Read-only là bảo vệ khỏi ghi ngược, không có nghĩa dữ liệu được mã hóa hoặc process nhận file không thể đọc nó.

### 2.4. `secrets` cấp file bí mật theo service

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - api_token

  observer:
    image: python:3.12-alpine
    # Không có grants: observer KHÔNG nhận api_token.

secrets:
  api_token:
    file: ./.private/dev/api_token
~~~

Tệp bí mật có thể xuất hiện tại `/run/secrets/api_token` **chỉ ở service được cấp** (cùng tên mặc định). Khai báo secret ở top-level **không cấp secret cho mọi service**.

**Giới hạn quan trọng của Docker Compose local:** Với secret file-backed, Compose thường thực hiện mount file từ host vào container, **không tự xây một KMS/kho mã hóa riêng cho bạn**. Người có quyền cao trên host/Docker Engine vẫn có thể truy cập. Các tùy chọn `uid`, `gid`, `mode` có những giới hạn thực thi với nguồn file local; không mặc định chúng hoạt động như Swarm secrets. Cần kiểm tra **file mode/owner thực tế** và UID của process.

## 3. Tách cấu hình theo môi trường: cùng model, nguồn giá trị khác

Hãy hình dung hai trục độc lập:

~~~mermaid
flowchart TD
    B["Cùng Compose model / cùng ứng dụng"] --> D["Deployment dev"]
    B --> T["Deployment test"]
    B --> S["Deployment staging"]
    B --> P["Deployment production"]
    D --> DC["Config dev + secret dev<br/>project dev / data dev"]
    T --> TC["Config test + secret test<br/>project test / data test"]
    S --> SC["Config staging + secret staging<br/>project staging / data staging"]
    P --> PC["Config prod + secret prod<br/>project prod / data prod"]
~~~

Dù các môi trường dùng chung Docker host hoặc pipeline:

- **Không dùng chung credential** trừ khi có thiết kế rõ, được phê duyệt.
- **Không dùng chung project name** khiến container/network/volumes bị quản lý lẫn.
- **Không dùng chung host port cố định** nếu chạy đồng thời trên một Docker Engine.
- **Không dùng chung external volume/database** cho dev/test/prod.
- **Không dùng chung secrets source path** chỉ vì tên logical secret đều là `api_token`.
- **Không truyền production secret vào PR pipeline** hoặc máy developer.
- **Không suy rằng `APP_ENV=production` tự bật bảo mật**; đó chỉ là một giá trị ứng dụng nhận.

Một Compose model có thể được triển khai lại ở dev/test/staging/prod, nhưng **đường dẫn secret, network exposure, quyền truy cập và quy trình release** cần được chọn bằng cách có thể kiểm toán.

### 3.1. Project name là ranh giới vận hành, không phải tường bảo mật tuyệt đối

Dùng:

~~~bash
docker compose -p env-lab-dev  --env-file env/dev.env  up -d
docker compose -p env-lab-test --env-file env/test.env up -d
~~~

Thông thường Compose tự đặt các tên như `env-lab-dev_default` và `env-lab-test_default`, named volumes có prefix project. Tuy nhiên:

- Một Docker Engine admin vẫn có thể quản lý **cả hai** project.
- Service có thể vô tình dùng `external: true` hoặc `volumes.name` cố định để chia sẻ dữ liệu.
- Hai project có thể xung đột nếu cùng publish **một host port**.
- Docker socket/host mounts/host networking có thể phá vỡ ranh giới mà người học tưởng dựa trên project name.

**Đừng coi project isolation bằng tên là cách phân tách tenant an toàn theo nghĩa bảo mật.** Với production, kết hợp phân quyền host/daemon, identity của runner, network và storage phù hợp.

### 3.2. Tên logical giống nhau không có nghĩa cùng secret

Ta có thể khai báo cho mọi môi trường:

~~~yaml
secrets:
  api_token:
    file: ${LAB_TOKEN_FILE:?LAB_TOKEN_FILE is required}
~~~

Trong dev, `LAB_TOKEN_FILE=./.private/dev/api_token`; trong test, `LAB_TOKEN_FILE=./.private/test/api_token`. Ở bên trong mỗi container, ứng dụng đều đọc **`/run/secrets/api_token`**, nhưng **giá trị nguồn khác nhau**.

Tính bất biến của interface ứng dụng (`/run/secrets/api_token`) là lợi ích: **không cần sửa code để biết đang ở môi trường nào**. Cần bảo vệ hệ thống phân phối khỏi gắn nhầm nguồn file.

### 3.3. Image và config có vòng đời khác nhau

Ở production, thông thường nên **build/test một image bất biến**, rồi promote cùng artifact (tốt nhất pin digest) qua staging và production. Không build lại code khác chỉ để đổi DB host hay label môi trường.

Ví dụ mô tả deployment artifact, **không phải image dùng trong lab**:

~~~yaml
services:
  api:
    image: registry.example.com/team/api@sha256:REPLACE_WITH_REAL_DIGEST
~~~

Thay digest bằng giá trị thật đã xác minh trước khi deploy. Config file/secret injection theo từng môi trường là **bước phân phối khác** với việc xây image.

Một workflow tốt ghi nhận: image digest nào, config version nào, secret reference/version nào, project nào và người hoặc pipeline nào thực hiện thay đổi.

## 4. Cấu trúc file minh bạch cho nhiều môi trường

Một layout ví dụ:

~~~text
multi-env-config-lab/
├── compose.yaml
├── app.py
├── .gitignore
├── env/
│   ├── dev.env
│   ├── test.env
│   └── staging.env
├── environments/
│   ├── dev/
│   │   └── banner.txt
│   ├── test/
│   │   └── banner.txt
│   └── staging/
│       └── banner.txt
└── .private/                  # Không commit; tạo trên máy lab/runner
    ├── dev/
    │   └── api_token
    ├── test/
    │   └── api_token
    └── staging/
        └── api_token
~~~

Hai nhóm có mục đích rõ:

- **`env/*.env` và `environments/*/banner.txt`**: chứa **chỉ cấu hình không nhạy cảm**, được phép lưu cùng source sau review.
- **`.private/*/api_token`**: chứa **giá trị secret**, phải được tạo hoặc cấp riêng ngoài source control.

Trong ví dụ này, `env/*.env` lưu **đường dẫn tới secret**, không lưu secret. Đường dẫn có thể cần bảo mật theo chính sách tổ chức, nhưng không nên nhầm nó với giá trị token.

`.gitignore`:

~~~gitignore
.private/
.env.local
.env.production
backups/
*.pem
*.key
~~~

**Giới hạn của `.gitignore`:** Nó không xóa bí mật đã commit khỏi lịch sử Git và không mã hóa file host. Nếu credential từng bị đẩy lên repository, cần **thu hồi/rotate ngay**, sau đó xử lý lịch sử và quyền truy cập theo quy trình bảo mật.

## 5. Lab: hai môi trường tách biệt từ cùng một `compose.yaml`

Lab dùng:

- **`api`**: Python 3.12 standard library, đọc banner từ Compose config và API token từ Compose secret; có `/healthz`, `/readyz`, `/meta`, `/protected`.
- **`cache`**: Redis 7, healthcheck `PING`, AOF và named volume `redis_data` (mỗi project một volume mặc định).
- **`inspector`**: one-off service thuộc profile `audit`, được cấp **config banner nhưng không có secret**, dùng để kiểm tra phạm vi cấp quyền.

Ta sẽ đồng thời chạy **dev** và **test** với:

| Môi trường | Project Compose | Host HTTP trên Docker host | Source config | Source secret |
| --- | --- | --- | --- | --- |
| dev | `env-lab-dev` | `127.0.0.1:18451` | `environments/dev/banner.txt` | `.private/dev/api_token` |
| test | `env-lab-test` | `127.0.0.1:18452` | `environments/test/banner.txt` | `.private/test/api_token` |
| staging mô phỏng | `env-lab-staging` | `127.0.0.1:18453` | `environments/staging/banner.txt` | `.private/staging/api_token` |

**Staging ở đây chỉ là môi trường giả lập trong lab, không phải môi trường production thật.** Không dùng production token/DB để luyện phép thử chéo.

### 5.1. Điều kiện thực hành

- Docker Engine/Desktop chạy Linux containers; `docker compose version` hoạt động.
- Có thể pull `python:3.12-alpine`, `redis:7-alpine`.
- Host ports 18451, 18452, 18453 không bị ứng dụng khác chiếm.
- Có Python 3 trên máy thao tác để sinh token ngẫu nhiên và chạy kịch bản smoke test. Nếu không có Python host, có thể dùng công cụ tạo token đáng tin cậy khác và file editor.
- Dùng thư mục riêng và token giả sinh mới; **không** sử dụng secret thật hoặc Docker context production.

Một số lệnh shell dưới đây dành cho Linux/macOS/WSL với `python3`. PowerShell có cú pháp biến môi trường/đường dẫn khác; những file YAML và code Python vẫn cùng ý nghĩa.

### 5.2. Tạo cấu hình không bí mật

Trong thư mục `multi-env-config-lab/`, tạo ba file sau.

`env/dev.env`:

~~~dotenv
LAB_ENV=dev
LAB_PUBLIC_LABEL=development-sandbox
LAB_HOST_PORT=18451
LAB_BANNER_FILE=./environments/dev/banner.txt
LAB_TOKEN_FILE=./.private/dev/api_token
~~~

`env/test.env`:

~~~dotenv
LAB_ENV=test
LAB_PUBLIC_LABEL=integration-tests
LAB_HOST_PORT=18452
LAB_BANNER_FILE=./environments/test/banner.txt
LAB_TOKEN_FILE=./.private/test/api_token
~~~

`env/staging.env`:

~~~dotenv
LAB_ENV=staging
LAB_PUBLIC_LABEL=preproduction-sandbox
LAB_HOST_PORT=18453
LAB_BANNER_FILE=./environments/staging/banner.txt
LAB_TOKEN_FILE=./.private/staging/api_token
~~~

Đây là **biến nội suy**, không phải secret values. Tên được tiền tố `LAB_` để giảm nguy cơ đụng một biến có sẵn trên shell, nhưng **không loại bỏ hoàn toàn khả năng ghi đè từ host environment**. Hãy xem model trước khi `up`.

Ba file banner:

`environments/dev/banner.txt`:

~~~text
HELLO_FROM_DEV_CONFIG
~~~

`environments/test/banner.txt`:

~~~text
HELLO_FROM_TEST_CONFIG
~~~

`environments/staging/banner.txt`:

~~~text
HELLO_FROM_STAGING_CONFIG
~~~

Banner là dữ liệu không nhạy cảm, nên việc API hiển thị banner qua `/meta` là chủ đích. **Không đưa bí mật vào banner** rồi xem `/meta` là kênh truyền an toàn.

### 5.3. Sinh token riêng cho từng môi trường

Tạo thư mục và token mới **mà không in giá trị**:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

for environment in ("dev", "test", "staging"):
    path = Path(".private") / environment / "api_token"
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise SystemExit(
            f"Refusing to overwrite existing {environment} token"
        )
    path.write_text(secrets.token_urlsafe(32) + "\n", encoding="utf-8")
    path.chmod(0o600)
    print(f"Created private token for {environment}: [REDACTED]")
PY
~~~

Mỗi file có một token ngẫu nhiên khác nhau, không được in lên terminal. Script cố ý **không overwrite file đã có**, để tránh làm gãy môi trường đang sử dụng token cũ một cách vô tình.

`chmod(0o600)` hỗ trợ đặt quyền trên hệ thống POSIX tương ứng; trên Windows hoặc volume/ACL khác, **phải kiểm tra quyền hệ thống file thực tế**, không suy ra chỉ từ lệnh.

Trong lab, Python image chạy bằng user mặc định để file-backed secret đọc được theo quyền mount local. Production nên chạy ứng dụng với user non-root và **thiết kế owner/permission source file tương ứng**, kiểm tra bằng runtime thật. Không đổi file thành `0777` để sửa permission.

**Không dùng token trên như một mật khẩu production.** Nó là secret giả lập cho bài kiểm tra xác thực.

### 5.4. Viết API `app.py`

~~~python
import hmac
import os
import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

APP_ENV = os.environ["APP_ENV"]
PUBLIC_LABEL = os.environ["PUBLIC_LABEL"]
BANNER = Path("/etc/banner.txt").read_text(
    encoding="utf-8"
).strip()
API_TOKEN = Path("/run/secrets/api_token").read_text(
    encoding="utf-8"
).strip()

if len(API_TOKEN) < 24:
    raise RuntimeError("API token was not provisioned correctly")


def redis_ready():
    try:
        with socket.create_connection(("cache", 6379), timeout=2) as conn:
            conn.settimeout(2)
            conn.sendall(b"*1\r\n$4\r\nPING\r\n")
            reply = conn.recv(64)
        return reply.startswith(b"+PONG")
    except OSError:
        return False


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        # Không in Authorization header, cookie hoặc request body.
        pass

    def send_text(self, status, text):
        data = text.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/healthz":
            self.send_text(200, "alive\n")
            return

        if self.path == "/readyz":
            ready = redis_ready()
            self.send_text(
                200 if ready else 503,
                "ready\n" if ready else "cache-unavailable\n",
            )
            return

        if self.path == "/meta":
            # Chỉ trả cấu hình được chủ động phân loại là non-secret.
            self.send_text(
                200,
                f"environment={APP_ENV}\n"
                f"label={PUBLIC_LABEL}\n"
                f"banner={BANNER}\n"
                "secret_loaded=yes\n",
            )
            return

        if self.path == "/protected":
            auth = self.headers.get("Authorization", "")
            supplied = auth[len("Bearer "):] if auth.startswith(
                "Bearer "
            ) else ""
            if hmac.compare_digest(supplied, API_TOKEN):
                self.send_text(200, "authorized\n")
            else:
                self.send_text(401, "unauthorized\n")
            return

        self.send_text(404, "not-found\n")


print("api started; token value is never logged", flush=True)
ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
~~~

**Lưu ý có chủ đích:**

- `APP_ENV`, `PUBLIC_LABEL` và `BANNER` là **cấu hình công khai của lab**, được phép hiển thị.
- `API_TOKEN` được đọc từ **file secret**, giữ trong process memory và **không** được log/đưa vào `/meta`.
- `hmac.compare_digest` tránh kiểu so sánh chuỗi thủ công thông thường, nhưng **không biến HTTP plaintext của lab thành API authentication production**.
- `GET /healthz` chỉ cho biết API process sống.
- `GET /readyz` thử kết nối Redis. Hai endpoint tách biệt nhằm không biến sự cố Redis thành tín hiệu “Python process đã chết”.
- Code không có TLS, rate limiting, audit security chuyên nghiệp, token revocation list hoặc database quyền tối thiểu. Chỉ chạy trên **loopback lab**.

Trong nhánh `/readyz`, code chỉ gọi `redis_ready()` **một lần** cho mỗi request rồi dùng cùng kết quả để chọn HTTP status và body. Điều này tránh trường hợp Redis đổi trạng thái giữa hai lần probe khiến status và nội dung phản hồi mâu thuẫn. Đây vẫn chỉ là readiness demo, không phải hệ thống quan sát production hoàn chỉnh.

### 5.5. Tạo `compose.yaml` chung cho cả ba môi trường

~~~yaml
services:
  cache:
    image: redis:7-alpine
    command: ["redis-server", "--appendonly", "yes"]
    volumes:
      - redis_data:/data
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    image: python:3.12-alpine
    command: ["python", "-u", "/opt/lab/app.py"]
    volumes:
      - ./app.py:/opt/lab/app.py:ro
    environment:
      APP_ENV: ${LAB_ENV:?LAB_ENV is required}
      PUBLIC_LABEL: ${LAB_PUBLIC_LABEL:?LAB_PUBLIC_LABEL is required}
      PYTHONDONTWRITEBYTECODE: "1"
    configs:
      - source: banner
        target: /etc/banner.txt
    secrets:
      - api_token
    depends_on:
      cache:
        condition: service_healthy
    ports:
      - "127.0.0.1:${LAB_HOST_PORT:?LAB_HOST_PORT is required}:8000"
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 5s
      timeout: 3s
      retries: 5

  inspector:
    image: python:3.12-alpine
    profiles: [audit]
    configs:
      - source: banner
        target: /etc/banner.txt
    command:
      - python
      - -c
      - |
        from pathlib import Path

        banner = Path("/etc/banner.txt")
        secret = Path("/run/secrets/api_token")

        assert banner.is_file()
        assert not secret.exists(), "inspector must not get API secret"
        print("banner=" + banner.read_text().strip())
        print("api_secret_present=no")

volumes:
  redis_data:

configs:
  banner:
    file: ${LAB_BANNER_FILE:?LAB_BANNER_FILE is required}

secrets:
  api_token:
    file: ${LAB_TOKEN_FILE:?LAB_TOKEN_FILE is required}
~~~

**Tại sao không có `name:` cố định trong Compose file?** Lab chủ động chọn project qua `-p env-lab-dev` hoặc `-p env-lab-test` để tránh hai deployment cùng project.

**Tại sao không có `container_name`?** Tên container cố định có thể xung đột giữa các project và ngăn scale service. Để Compose tự sinh tên theo project/service.

**Tại sao không publish Redis?** API gọi `cache:6379` bằng service DNS trong network của project. Host không cần port Redis. Database/cache không nên mặc định mở cổng ra ngoài.

**Tại sao không ghi token vào `environment`?** Secret file được cấp riêng cho `api`; `inspector` chỉ có config. Lệnh `docker inspect` có thể đọc environment metadata nên không dùng `environment: API_TOKEN: ...`.

**Tại sao dùng named volume Redis?** Để minh họa dữ liệu bền vững riêng theo project. Redis có AOF trong lab, vì vậy không mất mọi key chỉ vì thay container. Đây vẫn **không phải backup**.

**Lưu ý bảo mật:** Chạy image Python mặc định là root trong lab nhằm đơn giản hóa quyền đọc file-backed secrets. Trong ứng dụng production, ưu tiên non-root, `cap_drop`, `read_only`, secret permissions và image đã build/scan phù hợp — nhưng cần kiểm chứng trên runtime thật vì file-backed Compose secrets có hạn chế quyền sở hữu.

## 6. Thực hành kiểm tra model và phân phối giá trị

### Bước 1: Kiểm tra cả ba môi trường **trước khi `up`**

Thực hiện từ **thư mục gốc chứa `compose.yaml`**:

~~~bash
docker compose version

docker compose -p env-lab-dev \
  --env-file env/dev.env \
  config --quiet

docker compose -p env-lab-test \
  --env-file env/test.env \
  config --quiet

docker compose -p env-lab-staging \
  --env-file env/staging.env \
  config --quiet
~~~

`config --quiet` kiểm tra cú pháp, nội suy và tính nhất quán model. Nó **không chứng minh** ứng dụng chạy được, secret file đọc được trong container hay Redis đáp ứng request.

Xem **đúng phần config không bí mật** ở môi trường lab:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env config
docker compose -p env-lab-test --env-file env/test.env config
~~~

So sánh:

- `services.api.environment.APP_ENV` là `dev` hoặc `test`.
- Port của dev là 18451, test là 18452.
- `configs.banner.file` trỏ đến đúng banner file từng môi trường.
- `secrets.api_token.file` trỏ đến **đường dẫn secret source** tương ứng.
- `api` được cấp cả `banner` và `api_token`.
- `inspector` được cấp `banner`, **không có `secrets:`**.

**Chỉ dùng `config` đầy đủ trong lab không chứa secret nội suy.** Trong hệ thống thật, `docker compose config` có thể đưa nhiều biến environment, đường dẫn nhạy cảm hoặc giá trị đã nội suy vào stdout. Tránh gửi output nguyên văn vào log CI công khai. `docker compose config --environment` càng cần chú ý vì có thể in tập biến đang được dùng để nội suy.

### Bước 2: Phân biệt hai loại đường dẫn tương đối

Trong lab:

~~~text
--env-file env/dev.env
LAB_BANNER_FILE=./environments/dev/banner.txt
LAB_TOKEN_FILE=./.private/dev/api_token
~~~

Có **hai bước resolve** khác nhau:

1. `--env-file env/dev.env` được CLI tìm theo **current working directory** của lệnh (trong ví dụ đang ở project root).
2. Giá trị file path được nội suy vào `configs.banner.file` và `secrets.api_token.file` trong **Compose model**, rồi được giải quyết theo quy tắc base/project directory của Compose file (với một file lab, chính là thư mục chứa `compose.yaml`).

Nếu bạn `cd` sang thư mục khác, đặt file `env/dev.env` theo cwd có thể không còn đúng. Nếu dùng nhiều `-f` hoặc `include`, quy tắc resolve source/config path có thêm chi tiết. **Không suy đường dẫn chỉ từ vị trí của `env/dev.env`**.

Khi gặp lỗi, hãy dùng:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env config --quiet
docker compose -p env-lab-dev --env-file env/dev.env config
~~~

để xác nhận path đã resolve; **không đổi file thành đường dẫn absolute production tùy tiện** nếu chưa rõ runner sẽ chạy ở đâu.

### Bước 3: Chạy dev và test **đồng thời**

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env up -d
docker compose -p env-lab-test --env-file env/test.env up -d
~~~

Quan sát từng project:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env ps --all
docker compose -p env-lab-test --env-file env/test.env ps --all
~~~

Các container API/Redis được tổ chức theo project khác nhau. Port host khác nhau, nên không tranh cổng.

Trên Docker host:

~~~bash
curl -i http://127.0.0.1:18451/healthz
curl -i http://127.0.0.1:18452/healthz

curl -i http://127.0.0.1:18451/readyz
curl -i http://127.0.0.1:18452/readyz
~~~

Kỳ vọng HTTP 200 khi Python API và Redis healthy. Nếu `readyz` trả 503, kiểm tra Redis logs/health trước khi kết luận file secret bị sai.

### Bước 4: Xem config **không nhạy cảm** qua HTTP

~~~bash
curl http://127.0.0.1:18451/meta
curl http://127.0.0.1:18452/meta
~~~

Kết quả dev dự kiến:

~~~text
environment=dev
label=development-sandbox
banner=HELLO_FROM_DEV_CONFIG
secret_loaded=yes
~~~

Kết quả test dự kiến:

~~~text
environment=test
label=integration-tests
banner=HELLO_FROM_TEST_CONFIG
secret_loaded=yes
~~~

**Không có dòng token value.** Chỉ trả `secret_loaded=yes` để xác nhận file đã được API đọc thành công. Việc token được đọc không tự chứng minh nó đúng môi trường — ta sẽ kiểm tra xác thực chéo ở bước tiếp theo.

Nếu dev hiển thị banner test hoặc `APP_ENV=test`, dừng ở bước điều tra nguồn `LAB_*`: môi trường shell có thể đang ghi đè `--env-file`, hoặc source paths/đích Compose bị chọn nhầm.

### Bước 5: Kiểm tra endpoint có bảo vệ

Không gửi Authorization:

~~~bash
curl -i http://127.0.0.1:18451/protected
curl -i http://127.0.0.1:18452/protected
~~~

Kỳ vọng cả hai trả **HTTP 401** với body `unauthorized`.

Để kiểm tra token mà **không in giá trị vào terminal hoặc nhúng trực tiếp vào command argument**, dùng Python script trên host trong thư mục lab:

~~~bash
python3 - <<'PY'
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError

def check(token_path, port):
    token = Path(token_path).read_text(encoding="utf-8").strip()
    request = Request(
        f"http://127.0.0.1:{port}/protected",
        headers={"Authorization": "Bearer " + token},
    )
    try:
        with urlopen(request, timeout=4) as response:
            return response.status
    except HTTPError as exc:
        return exc.code

cases = [
    ("dev -> dev", ".private/dev/api_token", 18451, 200),
    ("test -> test", ".private/test/api_token", 18452, 200),
    ("dev -> test", ".private/dev/api_token", 18452, 401),
    ("test -> dev", ".private/test/api_token", 18451, 401),
]

for label, token_path, port, expected in cases:
    actual = check(token_path, port)
    assert actual == expected, f"{label}: expected {expected}, got {actual}"
    print(f"{label}: HTTP {actual} [OK]")
PY
~~~

Kết quả:

~~~text
dev -> dev: HTTP 200 [OK]
test -> test: HTTP 200 [OK]
dev -> test: HTTP 401 [OK]
test -> dev: HTTP 401 [OK]
~~~

Điều này chứng minh trong phạm vi lab:

- Mỗi API được cấp **token đúng với project/môi trường của nó**.
- Token dev **không được chấp nhận** bởi API test.
- Token test **không được chấp nhận** bởi API dev.
- Cấu hình môi trường khác nhau không chỉ ở tên/label, mà **ở secret thực tế**.

**Không chạy phép thử chéo này với production secret/production endpoint.** Đây chỉ là lab dùng hai token giả lập trên loopback; trong production, hệ thống an toàn phải xác minh phân quyền bằng quy trình được phê duyệt và không gửi secret giữa môi trường.

### Bước 6: Chứng minh service không được cấp secret thì không có file secret

Chạy one-off `inspector` trong dev:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env run --rm --no-deps inspector
~~~

Kỳ vọng:

~~~text
banner=HELLO_FROM_DEV_CONFIG
api_secret_present=no
~~~

Lặp cho test:

~~~bash
docker compose -p env-lab-test --env-file env/test.env run --rm --no-deps inspector
~~~

Kỳ vọng:

~~~text
banner=HELLO_FROM_TEST_CONFIG
api_secret_present=no
~~~

`inspector` có profile `audit`, nhưng vì được **target trực tiếp** nên `docker compose run inspector` có thể chạy mà không cần bật toàn profile. Cờ `--no-deps` ở đây phù hợp vì inspector chỉ cần file banner; nó không cần API hoặc Redis.

**Tính bảo mật của phép thử:** `inspector` không nhận `api_token` vì không được cấp ở `services.inspector.secrets`. Đây là ranh giới mount theo service, **không chứng minh** một người có quyền quản trị Docker Engine/host hoàn toàn không thể truy cập file nguồn.

### Bước 7: Kiểm tra Redis volume và network cũng tách theo project

Mỗi project có cache tên logical `redis_data`, nhưng Docker Compose thường đặt tên volume vật lý có prefix project.

~~~bash
docker volume ls --filter "label=com.docker.compose.project=env-lab-dev"
docker volume ls --filter "label=com.docker.compose.project=env-lab-test"
docker network ls --filter "label=com.docker.compose.project=env-lab-dev"
docker network ls --filter "label=com.docker.compose.project=env-lab-test"
~~~

Thử ghi vào cache dev:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env \
  exec cache redis-cli SET lesson:environment dev-only

docker compose -p env-lab-dev --env-file env/dev.env \
  exec cache redis-cli GET lesson:environment

docker compose -p env-lab-test --env-file env/test.env \
  exec cache redis-cli GET lesson:environment
~~~

Kỳ vọng dev trả `"dev-only"`; test trả **`(nil)`**, vì Redis test là **instance và volume khác**.

Điều này giúp nhận biết thêm một lỗi môi trường phổ biến: dù secrets đã tách, nếu **database/volume** lại dùng chung, dev vẫn có thể ảnh hưởng dữ liệu test hoặc production.

**Cảnh báo:** Việc tách Redis ở lab dựa trên project-specific named volumes tự quản lý, **không dùng** `external: true` hoặc `volumes.name` cố định. Nếu chuyển sang external volume, phải xem lại ownership và isolation.

### Bước 8: Recreate API dev không được đụng API test

Ghi lại trạng thái:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env ps --all
docker compose -p env-lab-test --env-file env/test.env ps --all
~~~

Tạo lại **chỉ API dev**:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env \
  up -d --no-deps --force-recreate api
~~~

Sau đó:

~~~bash
curl http://127.0.0.1:18451/meta
curl http://127.0.0.1:18452/meta

docker compose -p env-lab-dev --env-file env/dev.env ps --all
docker compose -p env-lab-test --env-file env/test.env ps --all
~~~

Kỳ vọng cả hai API vẫn trả cấu hình riêng; container ID của API dev có thể thay, API test không bị Compose dev recreate. Named volume Redis vẫn tồn tại.

**Phân biệt:** `docker compose restart api` **không áp dụng thay đổi model** như environment, file mounts hoặc service definition. Khi thay cấu hình triển khai, dùng `up` để Compose đánh giá recreate phù hợp; với bài lab dùng `--force-recreate` để chắc chắn đọc lại token lúc startup.

### Bước 9: Thực hành rotation token **chỉ trong test**

API lab đọc token **một lần khi process khởi động**. Vì vậy thay source file bí mật không đủ để bảo đảm process cũ sử dụng token mới.

Tạo token mới cho test, không in giá trị:

~~~bash
python3 - <<'PY'
from pathlib import Path
import secrets

path = Path(".private/test/api_token")
assert path.exists(), "test token file must exist"
path.write_text(secrets.token_urlsafe(32) + "\n", encoding="utf-8")
path.chmod(0o600)
print("test token rotated: [REDACTED]")
PY
~~~

Recreate **API test** mà không recreate Redis:

~~~bash
docker compose -p env-lab-test --env-file env/test.env \
  up -d --no-deps --force-recreate api
~~~

Sau khi API healthy, chạy lại phép thử **test → test** từ bước 5; dùng file test mới thì phải trả 200. Token dev vẫn phải trả 401 ở API test.

**Bài học quan trọng:** Đổi file secret và reload process là **hai thao tác khác nhau**. Với PostgreSQL/MySQL, đổi file password còn **không tự rotate mật khẩu đang lưu trong database**; cần thay credential tại server, đồng bộ clients, kiểm tra kết nối và thu hồi token/password cũ theo quy trình.

Nếu dịch vụ cần zero-downtime, rotation thực tế có thể cần hỗ trợ đồng thời hai key, versioned secret và khoảng thời gian chuyển tiếp. Lab đơn giản chỉ chấp nhận **một token** tại mỗi thời điểm, không mô tả zero-downtime.

### Bước 10: Validate staging mô phỏng mà không cần chạy

Với secret staging giả lập đã tạo ở bước 5.3:

~~~bash
docker compose -p env-lab-staging \
  --env-file env/staging.env \
  config --quiet

docker compose -p env-lab-staging \
  --env-file env/staging.env \
  config --services
~~~

Bạn có thể chủ động **không `up` staging** trong bài học; mục tiêu là xác nhận model có đủ source config/secret trước khi môi trường đó được triển khai.

Trong production, bước kiểm tra model phải chạy bằng **nguồn cấu hình thật của target** trên runner tin cậy; nhưng pull production secrets về máy developer chỉ để qua `config --quiet` là **không phù hợp**. Có thể validate cú pháp bằng placeholder dành cho CI, rồi validate lại deploy thực tế trên trusted runner, không ghi lộ bí mật.

### Bước 11: Dọn project đúng phạm vi

Dừng dev:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env down
~~~

Dừng test:

~~~bash
docker compose -p env-lab-test --env-file env/test.env down
~~~

Named volumes `redis_data` được giữ mặc định. Nếu sau khi kiểm tra đúng project/volume bạn **chủ động muốn xóa dữ liệu cache của lab**:

~~~bash
docker compose -p env-lab-dev --env-file env/dev.env down --volumes
docker compose -p env-lab-test --env-file env/test.env down --volumes
~~~

`down --volumes` là thao tác có thể xóa dữ liệu bền vững của project. **Không dùng nó chỉ để chuyển environment hoặc rotate secret.**

Các file host `.private/*/api_token` **không tự bị `down --volumes` xóa**; credential source cần được dọn, thu hồi hoặc quản lý riêng. Không xóa các file đó nếu service khác đang dùng chúng hoặc chưa rõ chính sách lưu giữ/rotation.

## 7. Dùng `-f` override cho khác biệt cấu trúc, không nhân bản toàn bộ model

Lab cố tình **giữ cùng một Compose file**, vì khác biệt chỉ là config values, file sources và host port. Trong ứng dụng thực tế, staging/production đôi khi cần khác về:

- Published ports và TLS gateway.
- Giới hạn CPU/memory.
- Healthcheck timeout/retries.
- Logging driver và retention.
- Số replica ứng dụng.
- Debug tooling/profiles.
- External database/storage.
- Network topology và security policies.

Khi khác biệt là **cấu trúc Compose** chứ không chỉ giá trị, có thể dùng file override.

Ví dụ base:

~~~yaml
# compose.yaml
services:
  api:
    image: example/api:1.0
    environment:
      APP_ENV: ${APP_ENV:?required}
~~~

Override dành cho development:

~~~yaml
# compose.dev.yaml
services:
  api:
    ports:
      - "127.0.0.1:18451:8000"
    environment:
      LOG_LEVEL: debug
~~~

Gọi với đúng thứ tự:

~~~bash
docker compose -p example-dev \
  -f compose.yaml -f compose.dev.yaml \
  --env-file env/dev.env \
  config --quiet
~~~

**Không sao chép đoạn ví dụ này thành một stack chạy độc lập**; image `example/api:1.0` là placeholder và biến `APP_ENV` cần cấu hình phù hợp. Mục tiêu ở đây là thấy cách tổ chức base + override.

### Những điều cần xác minh khi merge

1. **Thứ tự `-f` ảnh hưởng kết quả**; file sau có thể ghi đè/ghép các thuộc tính theo quy tắc Merge của Compose.
2. Đường dẫn tương đối trong trường hợp nhiều `-f` thường được giải quyết theo **base Compose file**; không mặc định theo thư mục của từng override.
3. Một override có thể vô tình thêm `privileged: true`, published port hoặc secret grant; phải kiểm tra model cuối.
4. `profiles` bật/tắt service chứ **không phải** cơ chế phân tách bí mật hoặc dữ liệu theo môi trường.
5. `include` có ngữ nghĩa đường dẫn riêng; tránh trộn `-f`, `include`, biến nội suy nếu nhóm chưa có quy ước review rõ.
6. Không dùng `docker compose restart` để mong áp dụng thay đổi từ override; cần `up` với đúng file set.

**Khuyến nghị:** Khi chỉ cần chọn endpoint, banner, feature flag và secret source file, ưu tiên một model + các tham số rõ ràng. Khi topology thật sự khác, dùng override **nhỏ và có thể review**, không fork bốn file Compose lớn rồi để chúng dần lệch nhau.

## 8. Quy tắc cấp bí mật cho từng service

Một project có thể chứa API, cache, database, worker, migration job, gateway và monitoring. **Không nên để mọi service đọc mọi secret**.

~~~mermaid
flowchart TD
    V["Secret store / trusted provisioning"] --> X["api_token của ENV A"]
    V --> Y["db_password của ENV A"]
    X --> A["API A"]
    Y --> A
    Y --> D["Database A"]
    Z["Config thông thường"] --> A
    Z --> O["Inspector / observer"]
    A --> C["Cache A"]
    X -. "KHÔNG cấp" .-> O
    Y -. "KHÔNG cấp" .-> O
~~~

Ví dụ:

~~~yaml
services:
  api:
    secrets:
      - api_token
      - db_password

  db:
    secrets:
      - db_password

  inspector:
    # Không được cấp api_token hoặc db_password.
    image: python:3.12-alpine

secrets:
  api_token:
    file: ${API_TOKEN_FILE:?required}
  db_password:
    file: ${DB_PASSWORD_FILE:?required}
~~~

**Đây là sơ đồ phân quyền**, không phải Compose file hoàn chỉnh để chạy PostgreSQL. Image database cần biến riêng như `POSTGRES_PASSWORD_FILE` nếu được image hỗ trợ; chỉ khai báo `secrets:` không có nghĩa database tự tìm file và đổi password.

### `*_FILE` là quy ước của image, không phải Compose magic

Một số official images hỗ trợ:

~~~yaml
services:
  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
~~~

Entrypoint PostgreSQL **có hỗ trợ** `POSTGRES_PASSWORD_FILE`. Nhưng nếu ứng dụng Python tự viết **không** hỗ trợ `APP_TOKEN_FILE`, Compose sẽ không tự biến giá trị file thành biến `APP_TOKEN`. Chính code phải đọc file (như `app.py` của lab) hoặc startup wrapper phải được thiết kế an toàn.

### Phân biệt Compose local secrets và Docker Swarm secrets

| Nội dung | Docker Compose local với file-backed secrets | Docker Swarm secrets |
| --- | --- | --- |
| Nguồn giá trị | Thường là file có sẵn trên host/chỗ chạy Compose | Object secret được Swarm quản lý |
| Cấp cho service | Liệt kê tên secret ở `services.<service>.secrets` | Cấp theo service/task trong Swarm |
| Bảo vệ nguồn ở rest | **Không tự mã hóa file host của bạn** | Swarm có cơ chế quản lý/mã hóa riêng |
| Quyền UID/GID/mode | Có giới hạn với local file bind mount | Ngữ nghĩa và thực thi khác, tùy nền tảng |
| Lifecycle/rotation | Phải quản lý source file, recreate/reload ứng dụng | Có workflow secret object/version theo Swarm |
| Kết luận | Tốt hơn hard-code trong environment, nhưng **không là KMS** | Không phải thay thế cho mọi chính sách vault/identity/backup |

Dù dùng cách nào, **người có quyền điều khiển host/daemon cao** vẫn là một thành phần trong threat model. Không chia sẻ Docker socket cho service debug hoặc công cụ không tin cậy chỉ vì đã dùng `secrets:`.

## 9. Phân phối cấu hình và secret trong CI/CD

Một pipeline nên tách **kiểm tra model**, **build artifact**, **đọc secret**, **triển khai** và **xác minh**.

~~~mermaid
flowchart TD
    C["Commit code + config không bí mật"] --> V["CI: lint/test Compose, unit/integration"]
    V --> B["Build image bất biến, scan, ký/pin digest"]
    B --> A["Chọn target dev/test/staging/prod"]
    A --> I["Identity của deploy runner<br/>quyền tối thiểu, approval khi cần"]
    I --> S["Lấy secret theo target từ vault/KMS"]
    S --> F["Cấp secret tạm vào nguồn runtime được bảo vệ"]
    F --> D["docker compose -p TARGET -f ... --env-file ... up -d"]
    D --> H["Health, readiness, integration smoke"]
    H --> R["Ghi release metadata, audit, dọn source tạm"]
~~~

### 9.1. Kiểm tra cấu hình bằng secret giả trong PR

Một PR không nên có quyền đọc production secret. Nhưng vẫn có thể kiểm tra:

~~~bash
docker compose -p ci-check \
  --env-file env/test.env \
  config --quiet
~~~

Trong CI, `LAB_TOKEN_FILE` phải trỏ tới **một test-only secret source** đã được tạo/đưa vào runner. Nếu file thiếu, kiểm tra có thể thất bại và đó là thông báo cần xử lý — **không phải lý do lấy secret production để dùng cho PR**.

Có thể tạo token ngẫu nhiên và file config test trong job, chạy `config`, rồi xóa file tạm. Các source thật phải được cấp từ hệ thống quản lý secret ở deploy stage với quyền hạn tương ứng.

### 9.2. Quy tắc về identity và environment mapping

| Môi trường | Ai/đâu có quyền lấy secret? | Loại credential | Có cần approval? |
| --- | --- | --- | --- |
| Developer laptop | Chỉ secret dev giả hoặc dev-limited | Token tạm/DB local | Theo chính sách nội bộ |
| PR test runner | Chỉ credential test cô lập, thời hạn ngắn | Ephemeral secret | Không có quyền prod |
| Staging runner | Identity chỉ đọc staging secret paths | Staging secrets | Có thể có gate QA |
| Production runner | Identity chuyên biệt chỉ đọc đúng production secret paths | Prod secrets, versioned | Thường cần kiểm soát change/approval |

Chính sách cụ thể phụ thuộc tổ chức, nhưng **không dùng một runner/token có quyền đọc tất cả secrets chỉ vì pipeline đơn giản hơn**.

### 9.3. Một deployment shell an toàn cần xử lý file tạm

Ví dụ **mang tính quy trình**, không phải script hoàn chỉnh để triển khai production:

~~~sh
#!/bin/sh
set -eu
umask 077

# Chỉ trusted runner được phép truy cập secret store.
# Hàm fetch_secret_from_vault phải do hệ thống của bạn cung cấp.
# Không dùng echo secret hoặc set -x khi gọi nguồn bí mật.
secret_dir="$(mktemp -d)"
trap 'rm -rf "$secret_dir"' EXIT HUP INT TERM

# fetch_secret_from_vault "env/staging/api_token" > "$secret_dir/api_token"
# docker compose -p approved-staging --env-file env/staging.env ... up -d

echo "Use a trusted secrets integration, validate deployment and cleanup."
~~~

Đây là **pseudo-workflow**, không tự lấy/đẩy secrets. Không paste lên production rồi mong các hàm comment chạy. Các hệ thống thật cần:

- Identity và quyền vault rõ ràng.
- Không log token, không `set -x`.
- File tạm được bảo vệ, cùng file ownership/permissions phù hợp container đọc.
- Không lưu secret vào image build layer, Docker build arguments hoặc CI artifact.
- Xóa/thu hồi nguồn tạm theo đúng semantics của bind mounts và vòng đời container.
- Kiểm tra secret đã đến đúng service và đúng version.
- Có giải pháp rollback khi version mới làm authentication thất bại.

**Chú ý:** Nếu file-backed secret được bind mount từ một file tạm rồi file bị xóa ngay khi container đang dùng, hành vi phụ thuộc runtime/mount và cách ứng dụng đọc file. Không thiết kế cleanup chỉ dựa vào giả định “file bị xóa trên host thì container chắc chắn không còn truy cập được”. Cần chính sách lưu giữ nguồn trong suốt vòng đời deployment hoặc sử dụng một secret integration được nền tảng quản lý đúng cách.

### 9.4. Chỉ chạy production với model đã được xác nhận

Trước deploy, xác minh:

~~~bash
docker compose -p approved-staging \
  -f compose.yaml -f compose.staging.yaml \
  --env-file env/staging.env \
  config --quiet
~~~

Ví dụ giả định bạn **thực sự có file `compose.staging.yaml`**. Trong lab chỉ có `compose.yaml`, vì thế không chạy lệnh này nếu không có override.

Ở production, không chỉ `config --quiet`. Cần đánh giá những giá trị nhạy cảm mà lệnh config có thể mở rộng, network/ports, security options, mounts, healthchecks, image digests, resource limits và liên kết secret source. Mọi sai khác với staging phải có lý do.

## 10. Rotation và revoke: không chỉ sửa một file

Một token/password có vòng đời:

~~~mermaid
flowchart LR
    I["Issue token mới"] --> D["Distribute cho đúng ENV/service"]
    D --> L["Reload/recreate client và server liên quan"]
    L --> V["Verify auth + health + audit"]
    V --> R["Revoke token cũ"]
    R --> C["Cleanup nguồn tạm / log / permission"]
~~~

Quy trình sản xuất thường cần xét:

1. **Phát hành token mới** trong secret manager, gắn environment/service/version và thời hạn.
2. **Cấp token mới cho đúng service**; không dùng secret của staging cho production.
3. **Đổi credential tại hệ thống xác thực/DB thực** nếu đang rotate password server-side.
4. **Reload/recreate các process đọc secret lúc startup** và xác nhận không có client còn dùng token cũ.
5. **Kiểm thử** các kết nối hiện hữu, readiness, các job chạy nền và rollback path.
6. **Thu hồi token cũ** sau khi xác minh cutover.
7. **Audit** ai đổi, phiên bản nào, lúc nào, ảnh hưởng dịch vụ nào.
8. **Dọn source tạm** theo chính sách host/volume; không ghi giá trị vào chat/ticket.

Trong lab, `api` chỉ so sánh một token duy nhất nên sau recreate **token cũ không còn hợp lệ**. Nhưng trong hệ thống thật có nhiều replica và phiên bản client, phải thiết kế khả năng tương thích trong khoảng chuyển tiếp hoặc dừng có kế hoạch.

### Một sự cố thường gặp khi rotation database

Tình huống:

~~~text
Secret source: db_password đã đổi
Container DB: vẫn dùng cluster cũ, DB role password chưa đổi
Container API: đọc mật khẩu mới rồi kết nối
=> Authentication failed
~~~

Với PostgreSQL official image, `POSTGRES_PASSWORD_FILE` được dùng trong **quá trình init cluster mới**; sửa file đó **không tự thay password của role trong database đã tồn tại**. Phải rotate role credential bằng thao tác DB an toàn trước/đồng thời với thay đổi client.

**Không xóa PostgreSQL volume để “cho secret mới có hiệu lực”.** Điều đó có thể làm mất dữ liệu.

## 11. Versioning cấu hình: một thay đổi không nên là bí ẩn

Một release của nhiều môi trường nên có metadata có thể audit:

| Trường | Ví dụ không nhạy cảm |
| --- | --- |
| `environment` | staging |
| `project` | approved-staging |
| `image digest` | sha256:`<đã xác minh>` |
| `compose revision` | Git commit đã kiểm thử |
| `config revision` | Commit/version của file non-secret |
| `secret reference` | Vault path **đã được phép ghi nhận**, version ID |
| `deployed_by` | Tên automation hoặc release identity |
| `deployed_at` | Timestamp UTC |
| `health/readiness` | Kết quả health checks/smoke test |
| `rollback` | Image/config version trước, kế hoạch secret compatibility |

**Không ghi giá trị secret** vào release metadata. Với những tổ chức có yêu cầu cao, ngay cả secret path/version ID cũng cần quyền xem phù hợp.

Một hình thức quản lý cấu hình tốt là **promote image**, **review non-secret config diff**, **tham chiếu version secret** và **kiểm tra trạng thái runtime** độc lập. Không cần sao chép production token vào staging để “hai môi trường giống nhau”.

## 12. Những lỗi khó thấy khi dùng nhiều Compose environments

### 12.1. Shell environment ghi đè `--env-file`

Bạn chạy:

~~~bash
docker compose --env-file env/test.env config --quiet
~~~

nhưng shell đang export `LAB_ENV=dev` hoặc `LAB_TOKEN_FILE=./.private/dev/api_token`. Compose có thể sử dụng giá trị từ shell có ưu tiên cao hơn file. Kết quả: **test thực tế chạy với config/secret dev**.

**Cách xử lý:** kiểm tra nguồn shell trong runner, đặt tên biến ít trùng, validate các giá trị an toàn sau nội suy, và thiết kế deploy wrapper không cho target/path mâu thuẫn. Đừng chỉ nhìn tên `--env-file` để kết luận.

### 12.2. Đường dẫn secret trỏ sang môi trường khác

Ví dụ:

~~~dotenv
# env/test.env — SAI
LAB_ENV=test
LAB_TOKEN_FILE=./.private/dev/api_token
~~~

Model có thể **hoàn toàn hợp lệ về cú pháp** nhưng đã gắn sai secret! Các lệnh `config --quiet` thường không biết “dev token không được dùng ở test” là yêu cầu nghiệp vụ.

**Cách xử lý:** kiểm tra mapping source paths theo target, test xác thực chéo bằng token giả (như lab), dùng policy CI để từ chối những đường dẫn/identity không phù hợp.

### 12.3. Top-level secret có mặt nhưng service không được grant

~~~yaml
secrets:
  api_token:
    file: ./path/to/token
~~~

Định nghĩa này **không đủ** nếu `services.api.secrets` không có `api_token`. Process sẽ không thấy `/run/secrets/api_token`, dù source file tồn tại.

**Cách xử lý:** kiểm tra cấu hình cấp per-service, `docker compose config` và mount trong container, không copy token trực tiếp vào image để tránh lỗi grant.

### 12.4. `*_FILE` không được image hỗ trợ

~~~yaml
environment:
  APP_TOKEN_FILE: /run/secrets/api_token
~~~

Nếu ứng dụng không đọc `APP_TOKEN_FILE`, token sẽ không được sử dụng. `*_FILE` là **quy ước per-image/per-app**, không phải cách Compose tự đọc file cho mọi biến.

**Cách xử lý:** xem docs image/app, bổ sung logic đọc file an toàn, thử trên runtime.

### 12.5. Secret file có nhưng app non-root không đọc được

Với file-backed local secrets, quyền file trên host có thể dẫn đến `Permission denied` khi container user không phải root. Các thuộc tính `uid`, `gid`, `mode` không luôn được thực thi như người đọc kỳ vọng trong trường hợp file bind mount.

**Cách xử lý:** xác định UID/GID thật, quyền source, container `ls -l`/process errors; quản lý owner/ACL qua cơ chế được phê duyệt hoặc secret provider phù hợp. Không cấp `privileged` hay `chmod 777` để chữa cháy.

### 12.6. Hai project dùng chung host port hoặc volume

Dù `-p env-lab-dev` và `-p env-lab-test` khác nhau:

~~~yaml
ports:
  - "127.0.0.1:18451:8000"
~~~

nếu cả hai model cùng publish 18451, một project sẽ thất bại vì host port đã bị chiếm. Nếu `volumes.name` cố định hoặc `external: true`, hai project có thể cùng chạm vào một volume mặc dù project name khác nhau.

**Cách xử lý:** dùng host port/volume naming theo target hoặc gateway riêng; review đường dẫn và thuộc tính external trước deploy.

### 12.7. Coi Compose secret là đã mã hóa trên host

Một dòng:

~~~yaml
secrets:
  api_token:
    file: ./.private/dev/api_token
~~~

không có nghĩa Docker Compose đã mã hóa source file trên host hoặc tích hợp một KMS. Cần filesystem permissions, disk encryption phù hợp, runner identity, vault, access logs và rotation.

### 12.8. Đăng `docker compose config` vào log CI

Nếu `environment` chứa password nội suy, `config` có thể in plaintext của giá trị đó. Kể cả không in secret value, output có thể lộ secret path, hostname hoặc internal ports.

**Cách xử lý:** dùng `config --quiet` làm gate mặc định; khi cần review model đầy đủ, chỉ lưu trong hệ thống có quyền và redaction phù hợp. Không đăng raw output lên pull request công khai.

### 12.9. Vô tình deploy production từ laptop qua Docker context nhầm

`docker compose` gửi lệnh tới **Docker Engine thuộc context hiện hành**. Một laptop có thể đang chọn remote Engine production. Dùng sai env file/project name có thể tạo hoặc thay containers ở nơi không mong muốn.

Kiểm tra:

~~~bash
docker context show
docker compose ls --all
docker compose -p env-lab-dev --env-file env/dev.env config --quiet
~~~

**Không chạy `up`/ `down`** cho đến khi đã xác nhận đúng Docker context, project và quyền được phép thao tác.

## 13. Phân biệt lỗi model, lỗi provisioning và lỗi runtime

| Triệu chứng | Lớp lỗi | Kiểm tra và hướng xử lý |
| --- | --- | --- |
| `LAB_TOKEN_FILE is required` | Nội suy | Thiếu biến trong `--env-file`/shell; kiểm tra target và tên key |
| `config --quiet` fail vì source file không tồn tại | Provisioning/path | Tạo đúng file config/secret trên runner được phép; không lấy secret prod vào PR |
| `config` thành công nhưng API crash khi start | Runtime/file permission | `logs api`, đúng mount target, owner/mode, token không rỗng |
| `/meta` trả `environment=test` nhưng banner dev | Mapping config | Kiểm tra `LAB_BANNER_FILE` đã nội suy, source path và shell override |
| `/meta` đúng môi trường nhưng auth token khác trả 200 | Secret được cấp sai hoặc token trùng | Kiểm tra mapping, rotate token bị lộ, test chéo với giá trị giả |
| `/protected` 401 với token đúng | Token đã rotate mà process chưa reload, file sai hoặc header sai | So sánh version/mapping, recreate/reload API đúng project |
| Inspector nhìn thấy `api_token` | Cấp secret dư cho service | Gỡ grant ở `services.inspector.secrets`, review runtime và quyền host |
| `readyz` 503 nhưng `healthz` 200 | Redis không sẵn sàng, API vẫn sống | `ps cache`, Redis logs, healthcheck, network |
| Dev và test không chạy đồng thời | Trùng project name hoặc host port | Đặt `-p` và port riêng; không hard-code `container_name` |
| Redis test có key dev | Dùng chung project/volume hoặc external resource | `volume inspect`, Compose model, project names và policy storage |
| Mật khẩu DB đổi trong source nhưng DB auth lỗi | DB server chưa rotate credential thực | Quản trị DB thay password có kiểm soát, phối hợp client |
| `docker compose restart` không cập nhật config | Restart không recreate model | `up -d` với đúng file/env, cân nhắc `--force-recreate` lab |
| Service đọc được secret ngoài dự kiến | Grant/mount/quyền Docker host quá rộng | Least privilege, tách service, hạn chế Docker socket |
| CI log chứa password | Đặt secret trong `environment` hoặc in config/log | Thu hồi/rotate secret, redaction và sửa pipeline |
| `down -v` làm mất dữ liệu test | Named volume bị xóa | Restore backup nếu có; quản lý cleanup theo môi trường |
| `--env-file` chọn đúng nhưng model vẫn sai | Host shell biến trùng ưu tiên hơn env file | Làm sạch runner environment và validate giá trị nội suy |
| Staging gọi API production | URL/credential external bị cấu hình sai | Review external endpoint, egress policy, credential scope và smoke test |
| Một container non-root không đọc secret | Source file mode/UID local bind mount không phù hợp | Đặt ACL/owner phù hợp, test runtime; không bật privileged |
| `config --profiles` liệt kê audit nhưng inspector chưa chạy | Profile chỉ cho biết service tùy chọn | Target `run inspector` hoặc bật profile phù hợp |

### Thứ tự chẩn đoán tránh lộ bí mật

~~~bash
# 1. Chọn đúng Docker Engine.
docker context show

# 2. Xác định project và model, KHÔNG in bí mật.
docker compose -p env-lab-test --env-file env/test.env config --quiet

# 3. Kiểm tra container, health và log đã được kiểm soát.
docker compose -p env-lab-test --env-file env/test.env ps --all
docker compose -p env-lab-test --env-file env/test.env logs --tail=30 api cache

# 4. Kiểm tra endpoint không trả secret.
curl http://127.0.0.1:18452/meta
curl -i http://127.0.0.1:18452/protected

# 5. Kiểm tra secret file có mặt mà không in nội dung.
docker compose -p env-lab-test --env-file env/test.env \
  exec api python -c "from pathlib import Path; print(Path('/run/secrets/api_token').is_file())"
~~~

Nếu `api` đã crash, `exec` không chạy được; xem logs và trạng thái trước. **Không dùng `cat /run/secrets/api_token` chỉ để debug rồi vô tình chép giá trị vào ticket.**

## 14. Checklist review cho từng môi trường

1. **Định danh target:** dev/test/staging/prod và Docker context đã được xác nhận.
2. **Model cuối:** đúng `-f`/include/profiles, image digest và `--env-file`.
3. **Project isolation:** tên project, host ports, network, named/external volumes không trùng ngoài ý muốn.
4. **Phân loại cấu hình:** không đặt credential thật trong `.env`, `environment`, `env_file`, `configs` hoặc Git.
5. **Secret source:** tách riêng theo environment/service, version và ownership.
6. **Service grants:** service nào thật sự cần secret thì mới nhận `services.<name>.secrets`.
7. **Biến nội suy:** dùng `${VAR:?}` cho biến bắt buộc; không đặt default production secret.
8. **Nguồn shell/CI:** kiểm tra biến trùng có thể override `--env-file`.
9. **Đường dẫn:** current working directory, base Compose file, source config/secret paths và remote Docker context.
10. **Runtime permissions:** file mode/UID/GID, đặc biệt khi app non-root và secret local bind mount.
11. **Kiểm tra không in secret:** default dùng `config --quiet`; output đầy đủ phải được redacted và có quyền phù hợp.
12. **Kiểm tra khác biệt có chủ đích:** source banner, port, DB endpoint, token reference và feature flags của từng environment.
13. **Không chia sẻ production secret với dev/test:** CI PR không được cấp quyền đọc prod.
14. **Network exposure:** API/database/cache không mở cổng host ngoài nhu cầu; gateway/TLS ở production.
15. **Health và smoke tests:** kiểm tra liveness, readiness, dependency và permission thực tế.
16. **Secret rotation:** có kế hoạch tạo mới, deploy/reload, verify, revoke và rollback.
17. **Database credential:** đổi secret source không tự thay password DB đã tồn tại.
18. **Storage lifecycle:** `down` khác `down --volumes`; backup trước thao tác có thể phá dữ liệu.
19. **Artifacts:** promote image đã kiểm thử, tránh build lại code khác chỉ vì chọn environment.
20. **Audit:** ghi deploy identity, image/config version và secret reference/version **không có secret value**.
21. **Security review:** kiểm tra `privileged`, Docker socket, bind mounts, quyền container và source image.
22. **Đường hồi phục:** có cách rollback mà không làm mất data hoặc phát lại credential đã bị thu hồi.

## 15. Tự kiểm tra kiến thức

**Câu 1.** `docker compose --env-file env/dev.env` có tự đưa mọi biến trong file vào container API không?  
**Đáp án:** Không. Nó cung cấp nguồn nội suy model. Muốn biến vào container, phải cấu hình `environment` hoặc `env_file` ở service.

**Câu 2.** Tại sao `env_file: [.env.production]` không phải kho bảo mật secret?  
**Đáp án:** Nó đưa giá trị thành environment của process; có thể bị lộ qua Docker metadata, debug/log và quyền quản trị runtime.

**Câu 3.** Có nên cho password thật vào `configs:` nếu mount read-only không?  
**Đáp án:** Không. Config file là dữ liệu thông thường; read-only không đồng nghĩa được mã hóa hoặc không đọc được.

**Câu 4.** Top-level `secrets: api_token` có cấp secret cho mọi service không?  
**Đáp án:** Không. Mỗi service phải được cấp tại `services.<service>.secrets`.

**Câu 5.** Vì sao API dev và test có thể cùng đọc `/run/secrets/api_token` nhưng dùng token khác nhau?  
**Đáp án:** Logical secret name/target giống nhau, source file `LAB_TOKEN_FILE` được chọn khác theo `--env-file` và project.

**Câu 6.** Nếu API test dùng nhầm `.private/dev/api_token`, `config --quiet` có chắc báo lỗi không?  
**Đáp án:** Không. File có thể tồn tại và model hợp lệ; đây là lỗi phân phối/ủy quyền cần policy và phép thử theo môi trường.

**Câu 7.** Shell đang đặt `LAB_ENV=dev` khi gọi `--env-file env/test.env`. Có nguy cơ gì?  
**Đáp án:** Giá trị từ shell có thể override env-file; phải xác nhận nội suy cuối và làm sạch biến gây xung đột.

**Câu 8.** `docker compose -p env-lab-dev` và `-p env-lab-test` có đủ ngăn dùng chung một external volume không?  
**Đáp án:** Không. External volume hoặc `name:` cố định vẫn có thể được cả hai project dùng.

**Câu 9.** Vì sao lab dùng host ports 18451 và 18452?  
**Đáp án:** Để hai project chạy đồng thời trên cùng Engine mà không tranh cùng host IP/port/protocol.

**Câu 10.** `/meta` trả `secret_loaded=yes` có chứng minh token đúng môi trường không?  
**Đáp án:** Không. Nó chỉ xác nhận file đã được đọc; cần kiểm tra mapping và phép xác thực với token phù hợp.

**Câu 11.** Phép thử dev token → test endpoint trong lab kỳ vọng gì?  
**Đáp án:** HTTP 401, chứng minh token dev không được test chấp nhận.

**Câu 12.** Vì sao không chạy thử token production lên staging hoặc ngược lại?  
**Đáp án:** Không nên chuyển credential thật qua ranh giới môi trường; dùng test/sandbox và chính sách được phê duyệt để kiểm chứng.

**Câu 13.** `inspector` được cấp banner config nhưng không cấp API secret; nó nên thấy gì?  
**Đáp án:** Đọc được `/etc/banner.txt`, nhưng không có `/run/secrets/api_token` trong container của chính nó.

**Câu 14.** Docker Compose local file-backed secret có tự mã hóa file nguồn trên host không?  
**Đáp án:** Không. Cần quyền file/host, secret store, encryption at rest nếu cần và phân quyền Docker Engine.

**Câu 15.** Một app non-root không đọc được local secret file. Có nên bật `privileged: true` để sửa không?  
**Đáp án:** Không. Kiểm tra UID/GID, mount, quyền host, nguồn secret và thiết kế provisioning thích hợp.

**Câu 16.** `POSTGRES_PASSWORD_FILE` do Compose tự hiểu cho mọi image hay do PostgreSQL entrypoint hỗ trợ?  
**Đáp án:** Do image PostgreSQL hỗ trợ. Ứng dụng khác phải tự đọc file hoặc có cơ chế riêng.

**Câu 17.** Khi rotate file DB password nhưng chưa đổi role password trong database cũ, có thể xảy ra gì?  
**Đáp án:** Client dùng password mới và authentication thất bại; đổi file không tự đổi password trong DB.

**Câu 18.** `docker compose restart api` có chắc áp dụng giá trị environment mới trong Compose model không?  
**Đáp án:** Không. Restart giữ container object/config, cần recreate qua `up` khi có thay đổi cấu hình.

**Câu 19.** Vì sao nên promote cùng image digest từ staging sang production?  
**Đáp án:** Giảm biến số code/build; khác biệt môi trường nằm ở config/secret và chính sách triển khai được review.

**Câu 20.** Vì sao `docker compose config` có thể gây lộ thông tin?  
**Đáp án:** Nó có thể in environment đã nội suy, đường dẫn nguồn secret, hostname và metadata; dùng `--quiet` mặc định trong CI và giới hạn output đầy đủ.

**Câu 21.** `docker compose down --volumes` có xóa file `.private/dev/api_token` trên host không?  
**Đáp án:** Không theo quy tắc xóa named volumes. File source host phải được quản lý riêng; lệnh vẫn có thể xóa dữ liệu volume của project.

**Câu 22.** Một runner phục vụ PR có nên đọc secret production chỉ để test cú pháp Compose không?  
**Đáp án:** Không. Dùng secret giả/test độc lập cho PR; production secret chỉ tới trusted deploy runner theo quyền tối thiểu.

**Câu 23.** Khi một môi trường không thấy file config dù `--env-file` đúng tên, nguyên nhân có thể là gì?  
**Đáp án:** Đường dẫn tương đối được resolve theo cwd/base Compose file khác, source file không tồn tại hoặc shell variable ghi đè.

**Câu 24.** Điều gì cần ghi trong release metadata thay vì giá trị token?  
**Đáp án:** Environment, image digest, config revision, secret reference/version theo quyền cho phép, deploy identity, timestamp và kết quả kiểm thử.

**Câu 25.** Nếu dev/test dùng cùng service name `api`, điều đó có làm chúng thành một service chung không?  
**Đáp án:** Không. Project name/network và nguồn dữ liệu tách biệt tạo những deployment khác nhau; tên service là tên logical trong từng project.

**Ghi nhớ:** **Một image/model, nhiều bộ cấu hình và secrets được cấp riêng.** `--env-file` phục vụ nội suy, `environment`/`env_file` phục vụ environment process, `configs` là file cấu hình thường, `secrets` là file bí mật cấp theo service — nhưng Compose local không thay thế vault. Kiểm tra model, quyền cấp, project/volume/port, rotation và giao tiếp thật **theo từng môi trường**, không chỉ dựa vào tên file đã chọn.

## Tài liệu tham khảo

- Docker Docs — [Environment variables in Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/): biến nội suy và environment trong container.
- Docker Docs — [Use an environment file](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/): `.env`, `--env-file`, nguồn và ưu tiên nội suy.
- Docker Docs — [Environment variable precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/): `environment`, `env_file` và các nguồn ghi đè.
- Docker Docs — [Compose Specification: services environment/env_file](https://docs.docker.com/reference/compose-file/services/#environment): cách đưa biến vào container.
- Docker Docs — [Use configs in Docker Compose](https://docs.docker.com/compose/how-tos/use-configs/): config objects và service grants.
- Docker Docs — [Compose configs reference](https://docs.docker.com/reference/compose-file/configs/): `configs.file`, target, quyền/limitations.
- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): secret sources, cấp theo service, `*_FILE`.
- Docker Docs — [Compose secrets reference](https://docs.docker.com/reference/compose-file/secrets/): top-level secrets và service consumption.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/): mô hình đã nội suy, validation và JSON output.
- Docker Docs — [Multiple Compose files](https://docs.docker.com/compose/how-tos/multiple-compose-files/): merge/override và quản lý khác biệt môi trường.
- Docker Docs — [Compose project name](https://docs.docker.com/compose/how-tos/project-name/): tách project, cách đặt tên qua `-p`.
- Docker Docs — [Compose networking](https://docs.docker.com/compose/how-tos/networking/): service-name DNS và network per project.
- Docker Docs — [Compose volumes](https://docs.docker.com/compose/how-tos/volumes/): named volume, external volume và vòng đời dữ liệu.
- Docker Docs — [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): cleanup và rủi ro `--volumes`.
- Docker Official Image — [PostgreSQL](https://github.com/docker-library/docs/blob/master/postgres/README.md): `POSTGRES_PASSWORD_FILE` và biến init chỉ áp dụng với data directory mới.
