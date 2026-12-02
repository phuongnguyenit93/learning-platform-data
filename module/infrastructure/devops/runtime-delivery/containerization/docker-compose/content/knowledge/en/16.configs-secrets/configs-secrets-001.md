# Phân biệt cấu hình thông thường với dữ liệu bí mật

## Mục tiêu và bối cảnh

Trong chương **Configs và secrets** của module **DEVOPS_DOCKER_COMPOSE**, bạn dùng Docker Compose để vận hành ứng dụng nhiều container với service, network, volume, biến môi trường và healthcheck. Ngoài image và cổng mạng, mỗi ứng dụng còn cần **cấu hình**: tên môi trường, mức log, hostname Redis, thời gian timeout, định dạng dữ liệu... Một số giá trị khác lại là **bí mật**: mật khẩu database, API token, private key hoặc khóa ký.

Nếu đặt tất cả vào cùng một file `.env` và commit lên Git, bạn có thể vô tình phát tán thông tin xác thực. Nếu nhầm mọi biến cấu hình đều là secret, việc review, debug và tái tạo stack lại trở nên khó khăn. Docker Compose có các cơ chế `environment`, `env_file`, `configs` và `secrets`; cần hiểu mỗi cơ chế phục vụ mục đích gì và **không tự bảo đảm điều gì**.

Sau bài học, bạn có thể:

- Nhận diện một giá trị là **cấu hình thông thường** hay **dữ liệu bí mật** dựa trên tác hại khi bị tiết lộ.
- Giải thích sự khác nhau giữa biến môi trường container, Compose `configs` và Compose `secrets`.
- Khai báo file cấu hình và secret nguồn từ host, cấp quyền sử dụng cho **đúng service**, đọc chúng qua các đường dẫn mount.
- Hiểu giới hạn bảo mật của Docker Compose chạy trên một Docker Engine đơn lẻ, phân biệt với cơ chế Docker Swarm secrets.
- Kiểm tra secret được **cấp cho API nhưng không cấp cho service khác**, mà không in giá trị bí mật.
- Thực hành stack Python API + Redis + inspector, dùng `configs`, `secrets`, `healthcheck` và named volume.
- Thiết kế quy trình review, lưu trữ, luân chuyển và thu hồi secrets an toàn hơn.

**Nguyên tắc:** Hãy phân loại theo **mức độ nhạy cảm của giá trị**, sau đó dùng cơ chế truyền cấu hình phù hợp. Tên biến `PASSWORD` không tự làm giá trị được bảo vệ; khai báo một giá trị qua `secrets` cũng không thay thế quản trị quyền và quản lý vòng đời bí mật.

## 1. Cấu hình thông thường và bí mật khác nhau ở đâu?

### 1.1. Cấu hình thông thường: thông tin điều khiển hành vi

Ví dụ:

~~~dotenv
APP_ENV=development
LOG_LEVEL=debug
CACHE_HOST=cache
CACHE_PORT=6379
HTTP_TIMEOUT_SECONDS=5
FEATURE_REPORTING_ENABLED=false
~~~

Những giá trị này quyết định ứng dụng chạy thế nào. Trong nhiều dự án, chúng có thể được công khai cho nhóm phát triển hoặc lưu trong repository. Việc sửa cấu hình có thể ảnh hưởng đến **tính sẵn sàng** hoặc **tính đúng đắn**, nhưng bản thân giá trị không nhất thiết là thông tin xác thực.

Không phải cấu hình thông thường luôn vô hại: hostname nội bộ, tên hệ thống khách hàng, feature flag dành cho chức năng chưa công bố hoặc đường dẫn hạ tầng có thể vẫn là **thông tin nội bộ cần giới hạn chia sẻ**. Phân loại dữ liệu cần dựa vào chính sách tổ chức, không chỉ dựa vào cú pháp.

### 1.2. Dữ liệu bí mật: tiết lộ có thể cấp quyền hoặc gây tổn hại

Ví dụ:

~~~text
DATABASE_PASSWORD
API_ACCESS_TOKEN
JWT_SIGNING_KEY
TLS_PRIVATE_KEY
CLOUD_SERVICE_CREDENTIALS
THIRD_PARTY_WEBHOOK_SECRET
~~~

Nếu một giá trị bị lộ có thể cho phép kẻ khác xác thực, ký dữ liệu giả mạo, gọi API trái phép hoặc truy cập tài nguyên, hãy xem nó là **secret**. Bí mật cần được quản lý về nguồn phát hành, quyền đọc, lưu trữ, thời hạn, rotation, revocation và khả năng audit.

| Tiêu chí | Cấu hình thông thường | Dữ liệu bí mật |
| --- | --- | --- |
| Ví dụ | `LOG_LEVEL=info`, `CACHE_HOST=cache` | Mật khẩu Redis, API token, private key |
| Hậu quả khi lộ | Có thể lộ kiến trúc hoặc thông tin nội bộ | Có thể bị sử dụng để truy cập, giả mạo hoặc leo thang quyền |
| Nguồn dữ liệu | File cấu hình, biến môi trường, Compose `configs` | Secret manager, file an toàn, Compose `secrets` hoặc cơ chế tương đương |
| Có nên commit Git? | Có thể, sau review về dữ liệu nhạy cảm | **Không** commit giá trị secret thật |
| Có thể in ra log? | Chỉ nếu phù hợp và không chứa thông tin nội bộ nhạy cảm | **Không** in giá trị hoặc để lộ trong thông báo lỗi |
| Cần rotation? | Tùy thay đổi cấu hình | Có kế hoạch rotation và thu hồi khi hết hạn/bị lộ |
| Quyền truy cập | Theo người/ứng dụng cần sử dụng | **Least privilege**, chỉ cấp cho thành phần cần bí mật |

**Một biến có cùng tên vẫn có thể mang giá trị thuộc hai lớp khác nhau.** `API_TOKEN=lab-placeholder` là chuỗi giả lập có thể công khai trong bài học; `API_TOKEN=<giá-trị-thật>` là dữ liệu bí mật cần xử lý theo quy trình bảo mật.

## 2. Bốn cơ chế thường gặp trong Compose

Xét một service đơn giản:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      APP_ENV: development
    env_file:
      - ./api.env
    configs:
      - app_settings
    secrets:
      - api_token

configs:
  app_settings:
    file: ./app.conf

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

Bảng phân biệt:

| Cơ chế | Compose cung cấp cho container bằng cách nào? | Dùng khi nào? |
| --- | --- | --- |
| `environment:` | Biến môi trường `KEY=VALUE` | Cấu hình ngắn, rõ tên, không cần file |
| `env_file:` | Đọc file `KEY=VALUE` và đặt biến môi trường | Nhiều biến cấu hình của cùng service |
| `configs:` | File cấu hình được cấp cho service tại đường dẫn mount | File INI/YAML/JSON/properties hoặc dữ liệu cấu hình dạng file |
| `secrets:` | File bí mật được cấp cho service tại đường dẫn mount | Token, password, private key cần giới hạn service nhận |

Cần phân biệt rõ:

1. **`environment` và `env_file` không phải kho bí mật.** Giá trị biến môi trường có thể bị nhìn thấy qua thông tin cấu hình container, công cụ kiểm tra môi trường, process dump hoặc log nếu chương trình in ra.
2. **`configs` phù hợp cho dữ liệu không cần cơ chế bảo vệ secret.** Nội dung config có thể được mọi tiến trình đủ quyền trong service được cấp đọc; đừng lưu mật khẩu thật vào file `configs` chỉ vì muốn dùng mount file.
3. **`secrets` thể hiện ý định cung cấp bí mật cho đúng service**, theo file mount thay vì nhét trực tiếp vào biến môi trường. Tuy nhiên, chính tiến trình được cấp secret vẫn có thể đọc nó; nếu service bị xâm nhập, bí mật có thể bị lộ.
4. Dù dùng cơ chế nào, **ứng dụng phải tự đọc và sử dụng** đúng biến/đường dẫn. Compose không tự thực hiện đăng nhập database hay cấu hình thư viện của bạn.

## 3. Compose `configs`: dữ liệu cấu hình cấp theo service

### 3.1. Khai báo config từ một file

Ví dụ file host `app.conf`:

~~~dotenv
APP_TITLE=Demo Compose
CACHE_HOST=cache
CACHE_PORT=6379
~~~

Tệp `compose.yaml`:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    configs:
      - source: app_settings
        target: /etc/demo-app.conf

configs:
  app_settings:
    file: ./app.conf
~~~

Compose khai báo tài nguyên logic `app_settings` từ file `./app.conf`, rồi cấp tài nguyên đó cho service `api` tại `/etc/demo-app.conf`.

Các điểm cần nhớ:

- Mục `configs:` ở cấp cao nhất **định nghĩa nguồn**. Nó chưa có nghĩa mọi service đều nhận được file.
- Mục `services.api.configs:` **cấp quyền sử dụng** config cho service `api`.
- `target:` xác định đường dẫn bên trong container. Nếu không ghi target, Compose có vị trí mặc định theo tên config; dùng đường dẫn tường minh giúp mã ứng dụng dễ hiểu.
- Config thường được mount **chỉ đọc**; ứng dụng không nên cố ghi ngược vào file config đó.
- File nguồn `./app.conf` phải tồn tại và có nội dung hợp lệ theo định dạng mà ứng dụng mong đợi.
- Có thể cấp một config cho nhiều service nếu họ cùng cần thông tin đó.

### 3.2. `configs` không tự làm ứng dụng hiểu nội dung file

Nếu Nginx được cấp file `/etc/demo-app.conf` chứa `APP_TITLE=Demo`, Nginx **không tự thay trang web** vì file tồn tại. Ứng dụng cần đọc file hoặc được cấu hình trỏ đến file theo cú pháp mà ứng dụng hỗ trợ.

Tương tự, nếu bạn mount một file YAML vào sai đường dẫn, Compose có thể tạo mount thành công nhưng ứng dụng vẫn chạy với giá trị mặc định. Hãy kiểm tra **đúng đường dẫn và định dạng**, không chỉ nhìn việc container đã running.

### 3.3. Về `uid`, `gid`, `mode`

Compose Specification có cú pháp dài cho `configs` với `uid`, `gid` và `mode`. Tuy nhiên, trên triển khai Docker Compose local với nguồn `file:`, config thường được thực hiện bằng **bind mount**; khả năng áp dụng chính xác `uid`, `gid`, `mode` có giới hạn và phụ thuộc nền tảng. Không dùng các thuộc tính đó như một bảo đảm bảo mật khi chưa kiểm tra trên Docker Engine thực tế.

Nếu ứng dụng chạy dưới user không phải root, bạn phải kiểm tra tiến trình **có đọc được** file đúng đường dẫn hay không. Một config được khai báo chính xác vẫn có thể gặp lỗi quyền truy cập ở runtime.

## 4. Compose `secrets`: cấp bí mật dưới dạng file cho service

### 4.1. Khai báo secret từ file nguồn

Giả sử host có file `.private/api_token.txt` chứa token (không commit giá trị thật vào Git):

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - api_token

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

Khi Compose cấp secret `api_token` cho `api`, đường dẫn mặc định trong container Linux là:

~~~text
/run/secrets/api_token
~~~

Ứng dụng đọc file này khi cần sử dụng token. Ví dụ Python:

~~~python
from pathlib import Path

token_path = Path("/run/secrets/api_token")
token = token_path.read_text(encoding="utf-8").strip()
if not token:
    raise RuntimeError("API token is missing or empty")

# Truyền token vào thư viện xác thực theo API của ứng dụng;
# không print(token), không nhúng vào exception hoặc log.
~~~

**Đừng cho rằng biến môi trường `API_TOKEN` tự xuất hiện trong container** chỉ vì đã khai báo `secrets:`. Secret file và environment là hai cơ chế khác nhau.

### 4.2. Cấp secret có chọn lọc

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - api_token

  inspector:
    image: alpine:3.21
    command: ["sleep", "3600"]

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

`api` được cấp secret. `inspector` **không** được cấp secret vì không khai báo trong `services.inspector.secrets`.

~~~mermaid
flowchart TD
    S["Nguồn secret trên host<br/>.private/api_token.txt"] --> D["Compose top-level secrets<br/>api_token"]
    D --> A["api<br/>/run/secrets/api_token"]
    D -. "Không cấp quyền mặc định" .-> B["inspector<br/>không có secret mount"]
    C["Nguồn config<br/>app.conf"] --> E["Compose configs"]
    E --> A
    E --> B
~~~

**Quan trọng:** việc `inspector` không nhận secret qua Compose không làm file nguồn trên host trở thành an toàn tuyệt đối. Người có quyền truy cập host/Docker Engine, một volume được chia sẻ không hợp lý hoặc lỗ hổng trong service có thể tạo đường truy cập khác. Cần đánh giá toàn bộ quyền quản trị và mount của hệ thống.

### 4.3. Cú pháp dài của secret

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - source: api_token
        target: service_token

secrets:
  api_token:
    file: ./.private/api_token.txt
~~~

Với target ở ví dụ này, ứng dụng thường đọc:

~~~text
/run/secrets/service_token
~~~

Tên `api_token` là tên **nguồn logical trong Compose**; `service_token` là tên file đích. Các tùy chọn khác của cú pháp dài như `uid`, `gid`, `mode` được Compose Specification mô tả, nhưng triển khai standalone với nguồn file có thể bị hạn chế bởi cách Docker dùng bind mount. Hãy kiểm tra quyền đọc thực tế, không tự tin rằng chỉ đặt `mode: 0400` trong YAML đã bảo vệ được bí mật ở mọi nền tảng.

## 5. Không nhầm secrets của Compose local với Docker Swarm secrets

Từ `docker compose up` trên một Docker Engine đơn lẻ và `docker stack deploy` trong Docker Swarm là **hai bối cảnh vận hành khác nhau**.

| Khía cạnh | Docker Compose local với secret từ `file:` | Docker Swarm secret |
| --- | --- | --- |
| Nguồn bí mật | File host được chỉ định, có thể ở dạng văn bản rõ | Secret được tạo/quản lý bởi Swarm |
| Cách service nhận | File được mount vào container theo Compose | Secret được cấp cho task/service Swarm khi được phép |
| Hạn chế service | Chỉ service khai báo secret được cấp qua Compose | Quyền truy cập theo service/task đã được cấu hình |
| Mã hóa ở trạng thái nghỉ | **Không tự được Compose bảo đảm** cho file host | Swarm có cơ chế bảo vệ secret trong hệ thống quản lý của nó |
| Mã hóa khi phân phối | Không được suy đoán có cùng bảo đảm với Swarm | Swarm áp dụng cơ chế truyền và quản lý secret riêng |
| Quyền host/admin | Người có quyền cao trên host/Engine vẫn là mối đe dọa quan trọng | Quyền quản trị Swarm và chính sách truy cập vẫn cần bảo vệ |

Nói cách khác, **đổi từ `environment:` sang `secrets:` trong Compose local thường là một cải tiến về cách cấp bí mật và giới hạn service nhận**, nhưng không có nghĩa Compose đã tự tạo một kho KMS mã hóa, tự rotation hay tự quản lý truy cập theo người dùng.

Nếu tổ chức dùng Vault, cloud secret manager hoặc hệ thống secrets nội bộ, hãy xác định cách **lấy bí mật an toàn vào lúc chạy** mà không đưa giá trị thật vào Git, log, artifact CI hoặc file host không được bảo vệ. Đừng mặc định rằng mọi nơi chạy Docker Compose đều hỗ trợ y hệt các tính năng external secret/config.

## 6. So sánh rủi ro giữa `environment` và secret mount

Giả sử một ứng dụng cần mật khẩu database. Ví dụ sau **không phải lựa chọn ưu tiên cho mật khẩu thật**:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    environment:
      DATABASE_PASSWORD: "${DATABASE_PASSWORD:?Set DATABASE_PASSWORD}"
~~~

Giá trị `DATABASE_PASSWORD` có thể được nội suy vào mô hình Compose và cấu hình container. Các lệnh như `docker compose config`, `docker inspect`, `printenv` hoặc log của ứng dụng có thể khiến giá trị bị lộ nếu người thực hiện không kiểm soát đầu ra.

Dạng file secret:

~~~yaml
services:
  api:
    image: python:3.12-alpine
    secrets:
      - db_password

secrets:
  db_password:
    file: ./.private/db_password.txt
~~~

Ở dạng này, container có thể đọc `/run/secrets/db_password`, còn giá trị không cần được đặt trực tiếp trong `environment:`.

Tuy nhiên, cần chú ý ba điểm:

1. Nếu **ứng dụng chỉ hỗ trợ `DATABASE_PASSWORD`** mà không hỗ trợ file, Compose không tự chuyển file secret thành biến. Bạn cần cơ chế của image như `DATABASE_PASSWORD_FILE` nếu được hỗ trợ, hoặc một entrypoint đọc file và khởi chạy ứng dụng theo cách an toàn.
2. **Nội dung secret vẫn nằm ở file nguồn** trên host khi dùng `secrets.file`; nếu file này được commit Git, backup công khai hoặc cấp quyền đọc rộng, Compose không thể đảo ngược việc rò rỉ.
3. Người có quyền quản trị Docker, quyền truy cập container đang dùng secret hoặc quyền đọc file nguồn vẫn có thể tiếp cận nó. Không xem secret mount là biện pháp bảo mật tuyệt đối.

### Mẫu `*_FILE` nếu image có hỗ trợ

Một số image hỗ trợ biến cấu hình trỏ tới file secret, ví dụ quy ước `SOME_PASSWORD_FILE`. Khi **đúng image/ứng dụng đã tài liệu hóa** cách đọc biến này, bạn có thể:

~~~yaml
services:
  app:
    image: example/app:1.0
    environment:
      SOME_PASSWORD_FILE: /run/secrets/app_password
    secrets:
      - app_password

secrets:
  app_password:
    file: ./.private/app_password.txt
~~~

Image `example/app:1.0` chỉ để minh họa, không phải image thực hành. Tên `SOME_PASSWORD_FILE` **không phải chuẩn bắt buộc** cho mọi ứng dụng; bạn phải kiểm tra tài liệu image thật.

## 7. Bài thực hành: configs dùng chung, secret chỉ cấp cho API

Lab dựng ba service trong project `configs-secrets-lab`:

- **`api`** chạy Python HTTP server, đọc file cấu hình tại `/etc/demo-app.conf` và token demo từ `/run/secrets/demo_token`. API kiểm tra token trong header HTTP bằng phép so sánh không phụ thuộc vào việc in giá trị ra log.
- **`cache`** chạy Redis với healthcheck và named volume `redis_data`. Redis không nhận secret của API.
- **`inspector`** chạy Alpine để kiểm tra file cấu hình được cấp, nhưng **không được cấp secret**.

**Điều kiện:** Docker Engine/Desktop và `docker compose` hoạt động, có thể pull image, cổng TCP `18150` trên host chưa bị sử dụng. Chỉ dùng **token giả lập** do bài hướng dẫn cung cấp; không dùng bí mật thật.

### Bước 1: Tạo thư mục và hai file nguồn

Cấu trúc trong một thư mục riêng:

~~~text
configs-secrets-lab/
├── compose.yaml
├── app.conf
├── .private/
│   └── demo_token.txt
└── .gitignore
~~~

Nội dung `app.conf` là **cấu hình thông thường**:

~~~dotenv
APP_TITLE=Demo Compose configs
CACHE_HOST=cache
CACHE_PORT=6379
~~~

Nội dung `.private/demo_token.txt` chỉ là **giá trị giả lập**, không sử dụng ở môi trường khác:

~~~text
demo-only-token-123
~~~

Ví dụ `.gitignore`:

~~~gitignore
.private/
.env.local
.env.production
~~~

Khi dùng source control, **không commit file chứa bí mật thật**. `.gitignore` chỉ giúp tránh add nhầm file chưa được theo dõi; nó không gỡ giá trị đã commit trước đó và không thay thế quy trình quản lý secrets của tổ chức.

### Bước 2: Tạo `compose.yaml`

~~~yaml
name: configs-secrets-lab

services:
  api:
    image: python:3.12-alpine
    command:
      - python
      - -u
      - -c
      - |
        import hmac
        import socket
        from pathlib import Path
        from http.server import BaseHTTPRequestHandler, HTTPServer

        settings = {}
        for raw in Path("/etc/demo-app.conf").read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                settings[key] = value

        token = Path("/run/secrets/demo_token").read_text(
            encoding="utf-8"
        ).strip()
        if not token:
            raise RuntimeError("demo_token is missing or empty")

        class Handler(BaseHTTPRequestHandler):
            def respond(self, status, message):
                payload = message.encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):
                if self.path == "/healthz":
                    self.respond(200, "ok\n")
                    return

                supplied = self.headers.get("Authorization", "")
                if not hmac.compare_digest(supplied, "Bearer " + token):
                    self.respond(401, "unauthorized\n")
                    return

                try:
                    host = settings["CACHE_HOST"]
                    port = int(settings["CACHE_PORT"])
                    with socket.create_connection((host, port), 3) as conn:
                        conn.sendall(b"PING\r\n")
                        redis_reply = conn.recv(64).decode("utf-8").strip()
                except (OSError, ValueError, KeyError):
                    self.respond(503, "cache-unavailable\n")
                    return

                message = (
                    f"title={settings['APP_TITLE']}\n"
                    f"redis={redis_reply}\n"
                )
                self.respond(200, message)

        HTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
    ports:
      - "127.0.0.1:18150:8000"
    configs:
      - source: app_settings
        target: /etc/demo-app.conf
    secrets:
      - demo_token
    depends_on:
      cache:
        condition: service_healthy
    healthcheck:
      test:
        - CMD
        - python
        - -c
        - "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2)"
      interval: 10s
      timeout: 3s
      retries: 3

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

  inspector:
    image: alpine:3.21
    command: ["sleep", "3600"]
    configs:
      - source: app_settings
        target: /etc/demo-app.conf

configs:
  app_settings:
    file: ./app.conf

secrets:
  demo_token:
    file: ./.private/demo_token.txt

volumes:
  redis_data:
~~~

**Giải thích phạm vi cấp:**

| Service | Nhận config `app_settings`? | Nhận secret `demo_token`? | Mục đích |
| --- | --- | --- | --- |
| `api` | Có, tại `/etc/demo-app.conf` | **Có**, tại `/run/secrets/demo_token` | Đọc cấu hình và xác thực request |
| `cache` | Không | **Không** | Lưu dữ liệu Redis; không cần token API |
| `inspector` | **Có**, tại `/etc/demo-app.conf` | **Không** | Kiểm tra phân phối config theo service |

**Chú ý:** Mặc dù ba service cùng tham gia default network, việc cùng network **không tự cấp quyền truy cập file secret** của service khác. Đây là hai ranh giới khác nhau: network quyết định đường liên lạc, còn `secrets:` của service quyết định secret mount được Compose cấp cho container nào.

### Bước 3: Kiểm tra cấu hình trước khi khởi động

~~~bash
docker compose config --quiet
docker compose config --services
docker compose config
~~~

Xác nhận:

- `configs.app_settings.file` trỏ đến đúng file `app.conf`.
- `secrets.demo_token.file` trỏ đến file trong `.private`.
- `api` và `inspector` có `configs`, nhưng chỉ `api` có `secrets`.
- `cache` có Redis healthcheck và named volume.
- API publish host port `18150` tới cổng container `8000`.

**Không dùng đầu ra `config` như bản kiểm toán bảo mật hoàn chỉnh.** Với nguồn secret từ file, nó thường hiển thị tham chiếu/đường dẫn nguồn chứ không cần in nội dung file; dù vậy những đường dẫn, biến nội suy và dữ liệu cấu hình khác vẫn có thể nhạy cảm. Không đăng output thô lên hệ thống công khai.

### Bước 4: Khởi động stack và kiểm tra healthcheck

~~~bash
docker compose up -d
docker compose ps
docker compose logs --tail=20 api
docker compose exec cache redis-cli PING
~~~

Kết quả Redis dự kiến `PONG`. Compose dùng `depends_on.condition: service_healthy` để khởi động API sau khi Redis healthy; API có healthcheck riêng qua `/healthz`.

Trong mã ví dụ, API không in token. Tuy vậy, Python HTTP server có thể log thông tin request (đường dẫn và status) tới stdout/stderr; **không đặt token trong URL** để tránh lọt vào access log.

### Bước 5: Kiểm chứng config và secret được cấp đúng service

Trong API, chỉ kiểm tra **sự tồn tại**, không in nội dung secret:

~~~bash
docker compose exec api python -c "from pathlib import Path; print('config:', Path('/etc/demo-app.conf').is_file()); print('secret:', Path('/run/secrets/demo_token').is_file())"
~~~

Kết quả mong đợi:

~~~text
config: True
secret: True
~~~

Trong inspector:

~~~bash
docker compose exec inspector sh -c 'test -f /etc/demo-app.conf && echo config-present'
docker compose exec inspector sh -c 'test ! -e /run/secrets/demo_token && echo secret-not-granted'
~~~

Kết quả mong đợi là `config-present` và `secret-not-granted`. Inspector không có secret mount vì không được cấp.

Trong Redis:

~~~bash
docker compose exec cache sh -c 'test ! -e /run/secrets/demo_token && echo secret-not-granted'
~~~

Kết quả mong đợi là `secret-not-granted`. Redis chỉ cần dữ liệu của mình và không được cấp token API.

**Giới hạn kết luận:** những phép thử trên chứng minh file có/không có **ở các đường dẫn dự kiến trong ba container của lab**, không phải chứng minh bí mật hoàn toàn không thể bị lấy qua quyền host hoặc một đường tấn công khác.

### Bước 6: Kiểm tra hành vi API với token giả lập

Không cung cấp token:

~~~bash
curl -i http://127.0.0.1:18150/
~~~

Kết quả kỳ vọng: HTTP `401 Unauthorized` và body `unauthorized`.

Chỉ dùng **token demo** đã ghi trong file lab:

~~~bash
curl -i -H 'Authorization: Bearer demo-only-token-123' http://127.0.0.1:18150/
~~~

Kết quả kỳ vọng: HTTP `200 OK`, body tương tự:

~~~text
title=Demo Compose configs
redis=+PONG
~~~

- `APP_TITLE`, `CACHE_HOST` và `CACHE_PORT` được Python **đọc từ config file**.
- Token demo được Python **đọc từ secret mount**, không phải từ `environment`.
- Redis `PING` được Python chủ động gửi tới `cache:6379` trên Docker network.
- Phản hồi không chứa token; service chỉ dùng nó để quyết định trả `401` hay `200`.

**Tuyệt đối không đưa token thật trực tiếp vào dòng lệnh demo như trên.** Với token thật, giá trị trong shell history, process arguments hoặc log có thể bị lộ. Dùng client quản lý thông tin xác thực phù hợp và chính sách bảo vệ credential của tổ chức.

### Bước 7: Thử thiếu file bí mật để hiểu cơ chế lỗi

Sau khi ghi nhận kết quả tốt, có thể **thử trong thư mục lab** bằng cách đổi tạm tên file nguồn `.private/demo_token.txt` để Compose không tìm thấy file đã khai báo.

Kiểm tra cấu hình:

~~~bash
docker compose config --quiet
~~~

Tùy phiên bản và thời điểm kiểm tra, `config` có thể chỉ xác nhận model hợp lệ mà **chưa xác nhận file source có thể được mount**. Khi tạo hoặc tạo lại API, việc thiếu secret file sẽ gây lỗi, hoặc chương trình khởi động không đọc được đường dẫn yêu cầu.

**Không thực hiện bước này trên stack thật**; hãy khôi phục tên file đúng trước khi tiếp tục. Mục đích của phép thử là hiểu rằng Compose không tự sinh ra một token hợp lệ nếu thiếu file nguồn.

### Bước 8: Thay đổi cấu hình hoặc rotation token

Để đổi **cấu hình thường**, sửa `APP_TITLE` trong `app.conf`. Để đổi **token demo**, sửa nội dung `.private/demo_token.txt`. Sau đó, với lab này, tạo lại API để bảo đảm tiến trình Python đọc lại cả hai file:

~~~bash
docker compose up -d --force-recreate api
~~~

Ứng dụng Python đọc file **lúc khởi động**, nên chỉ đổi file nguồn chưa chắc khiến chương trình đang chạy nhận giá trị mới. Với hệ thống thật, rotation còn đòi hỏi phối hợp phía client, hạn sử dụng, khả năng chấp nhận token cũ/mới trong thời gian chuyển tiếp và thu hồi token cũ.

Đặc biệt:

- **Không giả định `docker compose restart` sẽ tạo lại secret/config mount hoặc tải lại mọi giá trị.**
- Nếu image/ứng dụng hỗ trợ reload động, phải dùng đúng cơ chế reload được tài liệu hóa.
- File secret local có thể được bind mount từ host; quyền và thời điểm cập nhật có thể khác theo nền tảng. **Tạo lại container là cách dễ kiểm chứng trong lab**, nhưng quy trình production cần được thiết kế cụ thể.

### Bước 9: Dọn môi trường thực hành

Giữ named volume Redis:

~~~bash
docker compose down
~~~

Lệnh `down` gỡ các container/network của project nhưng **mặc định giữ** named volume `redis_data`. Các file `app.conf` và `.private/demo_token.txt` trên host **không bị Compose xóa**.

Nếu bạn xác nhận toàn bộ Redis data chỉ là dữ liệu thử nghiệm và có thể xóa:

~~~bash
docker compose down --volumes
~~~

Tùy chọn `--volumes` có thể xóa named volume Redis. **Nó không có nghĩa Compose sẽ xóa file secret/config nguồn trên host**; việc xóa, thu hồi hoặc luân chuyển secrets phải được thực hiện theo quy trình riêng.

## 8. Các nguyên tắc bảo mật khi làm việc với configs và secrets

### 8.1. Không commit bí mật thật vào repository

Hãy commit **template** hoặc tài liệu cách tạo file, ví dụ:

~~~text
.private/demo_token.txt.example
~~~

File template chỉ nên mô tả giá trị giả lập:

~~~text
replace-with-a-non-production-test-token
~~~

Giữ file chứa bí mật thật ngoài Git và kiểm soát quyền truy cập theo tổ chức. Nếu secret đã bị commit, chỉ thêm `.gitignore` hoặc xóa dòng khỏi commit mới **không đủ**: giá trị có thể vẫn nằm trong Git history, cache CI, logs hoặc bản clone. Khi đó cần coi bí mật là **đã lộ**, thu hồi/rotation và xử lý lịch sử theo quy trình được phê duyệt.

### 8.2. Cấp đúng secret cho đúng service

Nếu `api` cần token gọi external API nhưng `cache` chỉ lưu dữ liệu Redis, đừng khai báo secret cho `cache`. Quyền đọc secret nên đi theo **nhu cầu sử dụng thực tế**, không theo thói quen cấp mọi thứ cho mọi container.

Đồng thời cần tối thiểu hóa quyền của container: user không phải root khi tương thích, giảm Linux capabilities, không mount Docker socket không cần thiết, tránh chế độ privileged, giới hạn network và quyền host. Secret mount không thể thay thế các biện pháp đó.

### 8.3. Hạn chế in giá trị trong log và công cụ chẩn đoán

Các lệnh sau có thể làm lộ thông tin nếu dùng tùy tiện:

~~~bash
docker compose config
docker inspect <container-id>
docker compose exec api printenv
docker compose logs api
~~~

`docker inspect` có thể lộ giá trị environment hoặc đường dẫn mount; `config` có thể in các biến đã nội suy. Ứng dụng có thể log header `Authorization`, connection string hoặc exception chứa dữ liệu nhạy cảm nếu không được cấu hình an toàn.

Khi xác minh secret, ưu tiên kiểm tra **file tồn tại, đọc được, đúng đường dẫn hoặc hoạt động xác thực**, thay vì `cat /run/secrets/... ` để in giá trị.

### 8.4. Secret file nguồn cần bảo vệ thực sự

Với secret nguồn `file:`, cần xem:

- Ai có quyền đọc file trên host?
- File có bị đồng bộ vào thư mục chia sẻ, backup hoặc artifacts CI không?
- CI lấy file từ nguồn nào? Ai được phép đọc secrets trong pipeline?
- Nếu file nằm trong workspace chung, có người hoặc container khác cùng quyền truy cập không?
- Secret có thời hạn và cơ chế thu hồi/rotation không?
- Có phương án phục hồi khi secret bị mất nhưng **không giữ bản sao văn bản rõ ngoài kiểm soát** không?

Không chỉ dựa vào đuôi `.secret`, tên thư mục `.private` hoặc file `.gitignore` để suy ra một file đã được mã hóa.

### 8.5. Phân biệt secret với dữ liệu bền vững của ứng dụng

Named volume thường dùng cho dữ liệu Redis/PostgreSQL, tệp upload hoặc state. Đây là **dữ liệu ứng dụng có vòng đời riêng**, không phải nơi tự động an toàn để lưu token.

- `docker compose down` giữ named volume theo mặc định.
- `docker compose down -v` có thể xóa named volume do Compose quản lý.
- Cả hai lệnh không tự thu hồi một token đã phát hành.
- File secret nguồn trên host có thể còn nguyên sau `down -v`.

Khi cần xóa môi trường thử nghiệm, hãy phân biệt **xóa container/volume** và **thu hồi/xóa secret nguồn**. Đây là hai quy trình khác nhau.

## 9. Khi nào dùng biến môi trường, configs, secrets hoặc secret manager?

| Tình huống | Phương án nên cân nhắc | Ghi chú |
| --- | --- | --- |
| `LOG_LEVEL`, `APP_ENV`, cổng nội bộ, feature flag không nhạy cảm | `environment`, `env_file` | Dễ đọc trong Compose và kiểm thử |
| File JSON/YAML/properties cấu hình ứng dụng | Compose `configs` | Không phải secret store; kiểm tra đúng target và định dạng |
| API token/password/private key cần cấp cho một service | Compose `secrets` hoặc tích hợp secret manager | Tránh để giá trị thật trong Git và log |
| Ứng dụng chỉ hỗ trợ biến `PASSWORD` | Dùng `*_FILE` nếu image hỗ trợ, hoặc entrypoint an toàn được kiểm tra | Không tự giả định image biết đọc `/run/secrets` |
| Bí mật cần rotation tập trung, audit, TTL, chính sách quyền chi tiết | Secret manager của tổ chức | Compose có thể là lớp tích hợp; không thay thế nền tảng quản trị bí mật |
| Dữ liệu Redis/PostgreSQL cần sống qua lần recreate | Named volume / hệ thống lưu trữ bền vững | Không đồng nhất volume với secrets |
| Giá trị giả lập trong integration tests | File secret demo riêng mỗi job | Không tái sử dụng credential production; dọn theo chính sách |

Sử dụng `secrets` không làm giảm yêu cầu bảo mật các thông số **không phải secret** nhưng có thể ảnh hưởng nguy hiểm: ví dụ đặt `APP_ENV=production` nhầm, cho phép truy cập database thật hoặc bật endpoint debug. Các giá trị thường cũng phải được review và kiểm thử.

## 10. Khắc phục sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
| --- | --- | --- |
| `api` không thấy `/run/secrets/api_token` | Quên cấp `services.api.secrets`, sai tên secret hoặc container chưa được tạo lại | Kiểm tra `docker compose config`, đúng service và đường dẫn |
| Compose lỗi do không tìm thấy file secret | `secrets.*.file` trỏ sai đường dẫn hoặc file nguồn chưa được tạo | Xác định vị trí file tương đối với Compose file, kiểm tra quyền |
| File config có nhưng ứng dụng vẫn dùng mặc định | Mount sai `target`, định dạng sai hoặc app không đọc file | Kiểm tra đường dẫn/định dạng và cách app nạp cấu hình |
| `inspector` không đọc được config | Chưa cấp `configs`, sai target hoặc lỗi quyền đọc | Kiểm tra `services.inspector.configs` và mount |
| `inspector` không thấy secret | Không được cấp secret | Đây có thể là **kết quả đúng**, không tự thêm quyền |
| Ứng dụng cần `DB_PASSWORD` nhưng chỉ có file secret | App không hỗ trợ tự đọc secret file | Dùng cơ chế `DB_PASSWORD_FILE` nếu image hỗ trợ, hoặc script khởi động an toàn |
| Sửa token file nhưng API vẫn chấp nhận token cũ | Ứng dụng đã đọc và cache token lúc khởi động | Reload theo tài liệu hoặc tạo lại container, kiểm tra client và thu hồi |
| Secret xuất hiện trong log | Ứng dụng in biến/header hoặc lỗi chứa giá trị | Dừng xuất log nhạy cảm, thu hồi token bị lộ, hạn chế quyền log |
| `docker compose config` làm lộ connection string | Bí mật đã được nội suy vào `environment`/model | Tránh in/chia sẻ output; chuyển sang secret mount khi phù hợp |
| Đặt `mode: 0400` nhưng quyền file không như mong đợi | Giới hạn triển khai file-backed secrets/configs bằng bind mount | Kiểm tra quyền thực tế trên runtime; bảo vệ file nguồn/host |
| `down --volumes` xóa Redis nhưng vẫn còn token file | Cờ `-v` quản lý Docker volumes, không xóa file source trên host | Thu hồi/xóa token theo quy trình riêng |
| Đã đưa secret vào `.gitignore` nhưng vẫn thấy trên Git | File từng được track/commit hoặc đã phát tán trước đó | Coi secret có khả năng lộ; rotation và xử lý history |
| Khai báo top-level `secrets` nhưng container không thấy | Chưa cấp secret ở từng service | Bổ sung `services.<service>.secrets` chỉ nơi cần dùng |
| Secret đã mount nhưng API trả `401` | Client gửi sai token, chương trình đọc/so sánh sai hoặc token đã rotation | Kiểm tra hành vi xác thực mà không in token thật |
| API trả `503 cache-unavailable` trong lab | Redis/network/config `CACHE_HOST`/port chưa đúng | `docker compose ps`, `logs cache`, `redis-cli PING`, DNS và cổng container |

### Quy trình chẩn đoán ba lớp

1. **Compose model:** kiểm tra khai báo nguồn ở top-level, quyền cấp ở service, `target`, `ports`, healthcheck và `depends_on`.
2. **Container runtime:** xác minh file config/secret tồn tại **đúng nơi** trong service cần dùng, nhưng **không in nội dung bí mật**.
3. **Hành vi ứng dụng:** thử endpoint/operation có xác thực, kiểm tra status code, Redis/network và log đã ẩn dữ liệu nhạy cảm.

Một Compose file hợp lệ không tự chứng minh ứng dụng đọc được secret; một secret file tồn tại cũng không tự chứng minh hệ thống đã cấu hình xác thực chính xác.

## 11. Tự kiểm tra kiến thức

**Câu 1.** `LOG_LEVEL=info` và `API_TOKEN=<giá-trị-thật>` có nên đặt chung vào `configs` không?  
**Đáp án:** Không nên. `LOG_LEVEL` là cấu hình thông thường; API token thật là dữ liệu bí mật nên cần cơ chế và quyền truy cập phù hợp.

**Câu 2.** Nếu `secrets.api_token` được khai báo ở top-level, mọi service có tự nhận token không?  
**Đáp án:** Không. Mỗi service cần được cấp qua `services.<service>.secrets`.

**Câu 3.** Đường dẫn mặc định của secret tên `db_password` trong container Linux là gì?  
**Đáp án:** `/run/secrets/db_password`, trừ khi được cấu hình target khác.

**Câu 4.** `environment: {API_TOKEN: "..."}` và secret mount khác nhau ở điểm quan trọng nào?  
**Đáp án:** Biến môi trường đưa giá trị trực tiếp vào môi trường container; secret mount đưa nội dung dưới dạng file được cấp cho service. Secret mount giảm một số rủi ro nhưng không tuyệt đối bảo mật.

**Câu 5.** File config ở `/etc/demo-app.conf` có làm Nginx tự thay nội dung trang không?  
**Đáp án:** Không. Ứng dụng phải hỗ trợ hoặc có logic đọc file đúng đường dẫn.

**Câu 6.** Trong lab, vì sao `inspector` đọc được config nhưng không có `/run/secrets/demo_token`?  
**Đáp án:** Nó được cấp `configs: [app_settings]` nhưng không được cấp `secrets: [demo_token]`.

**Câu 7.** Dùng Compose `secrets.file` có tự mã hóa file secret trên host không?  
**Đáp án:** Không. Với Docker Compose local, không suy ra có cùng cơ chế bảo vệ của Docker Swarm; vẫn phải bảo vệ file nguồn và quyền quản trị host.

**Câu 8.** Có nên `cat /run/secrets/api_token` để ghi giá trị vào log CI kiểm tra không?  
**Đáp án:** Không. Nên kiểm tra sự tồn tại/khả năng đọc hoặc phép xác thực, không in giá trị bí mật.

**Câu 9.** Chỉ sửa `.gitignore` sau khi token thật đã bị commit có đủ an toàn không?  
**Đáp án:** Không. Token có thể đã nằm trong lịch sử hoặc bản sao. Cần thu hồi/rotation và xử lý theo quy trình sự cố.

**Câu 10.** `docker compose down --volumes` có tự xóa file `.private/api_token.txt` trên host không?  
**Đáp án:** Không. Nó xóa Docker volumes trong phạm vi được hỗ trợ, không tự xóa file nguồn secret trên host.

**Ghi nhớ:** Cấu hình thông thường định hướng hành vi của ứng dụng; secret cấp quyền truy cập và cần bảo vệ vòng đời. **Compose `configs` và `secrets` đều cấp dữ liệu dưới dạng file, nhưng khác nhau về mục đích, phân loại và cách cấp quyền.** Bảo vệ bí mật đòi hỏi thêm chính sách host, Git, CI, ứng dụng, luân chuyển và thu hồi.

## Tài liệu tham khảo

- Docker Docs — [Use secrets in Docker Compose](https://docs.docker.com/compose/how-tos/use-secrets/): khai báo, cấp secrets cho service, file mount và ví dụ với ứng dụng.
- Docker Docs — [Compose file reference: Secrets](https://docs.docker.com/reference/compose-file/secrets/): top-level `secrets`, nguồn `file`, `environment` và external resources.
- Docker Docs — [Compose file reference: Configs](https://docs.docker.com/reference/compose-file/configs/): top-level `configs`, nguồn và định nghĩa config.
- Docker Docs — [Compose services: `configs` và `secrets`](https://docs.docker.com/reference/compose-file/services/): cấp tài nguyên theo từng service, cú pháp ngắn/dài, target và quyền file.
- Docker Docs — [Docker Swarm secrets](https://docs.docker.com/engine/swarm/secrets/): quản lý và bảo vệ secrets trong Swarm, khác với Compose local file-backed.
- Docker Docs — [Set environment variables within containers](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/): rủi ro và giới hạn của `environment`, `env_file`.
- Docker Docs — [`docker compose config`](https://docs.docker.com/reference/cli/docker/compose/config/) và [`docker compose down`](https://docs.docker.com/reference/cli/docker/compose/down/): kiểm tra model và dọn stack.
