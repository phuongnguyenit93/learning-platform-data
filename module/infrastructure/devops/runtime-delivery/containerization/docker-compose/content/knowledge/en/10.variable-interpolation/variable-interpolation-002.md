# Sử dụng biến từ shell, .env và --env-file cho nội suy

> **Chương:** Nội suy cấu hình  
> **Module:** DEVOPS_DOCKER_COMPOSE — dùng Docker Compose để khai báo và vận hành ứng dụng nhiều container với service, network, volume, biến môi trường, healthcheck, phụ thuộc và dữ liệu bền vững.

Cùng một tệp `compose.yaml` có thể dùng trên máy lập trình viên, môi trường phát triển chung và CI bằng cách thay thế các giá trị như **host port**, **image tag**, **URL endpoint** hay **chế độ chạy**. Docker Compose gọi quá trình thay thế những biểu thức `$VAR` hoặc `${VAR}` trong cấu hình là **variable interpolation** (nội suy biến).

Nguồn giá trị có thể là biến môi trường đang tồn tại trong **shell gọi Docker Compose**, tệp `.env` tự động được Compose tìm, hoặc một hay nhiều tệp chỉ định tường minh bằng `--env-file`. Nếu không biết nguồn nào đang có ưu tiên, người vận hành rất dễ chạy một stack với cổng, image hoặc endpoint khác ý định. Bài này giải thích cách chọn nguồn, kiểm tra giá trị trước khi khởi động và phân biệt nội suy với biến môi trường thực sự được truyền vào container.

## 1. Kết quả học tập và điều kiện chuẩn bị

Sau bài học, bạn có thể:

1. Giải thích **thời điểm Compose nội suy** và phân biệt nội suy YAML với biến môi trường của container.
2. Chỉ ra thứ tự ưu tiên giữa **shell**, `.env` mặc định và `--env-file`; xác định cách nhiều tệp `--env-file` ghi đè nhau.
3. Sử dụng các biểu thức `${VAR:-default}`, `${VAR-default}`, `${VAR:?message}` và `$$` đúng mục đích.
4. Nhận biết tác động của thư mục làm việc (PWD), vị trí Compose file, `COMPOSE_FILE` và đường dẫn tương đối.
5. Dùng `docker compose config` và `docker compose config --environment` để xác minh một cấu hình mà không phải tạo container.
6. Chạy bài lab với nhiều tệp env, chứng minh giá trị port và environment thay đổi đúng thứ tự ưu tiên.

**Điều kiện:** Có Docker Compose V2; phần kiểm tra `config` có thể chạy trước khi khởi động container, còn phần `up` cần Docker Engine hoặc Docker Desktop hoạt động.

```bash
docker compose version
docker version
```

`docker version` cần hiển thị cả Client và Server để thực hành khởi động service. Nếu image chưa được cache, máy cần kết nối registry để tải image.

## 2. Nội suy xảy ra trước khi tạo container

Xét ví dụ:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${HTTP_PORT:-18080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
```

Compose phân giải biểu thức `${NGINX_TAG:-alpine}`, `${HTTP_PORT:-18080}` và `${APP_MODE:-development}` **khi đọc file**. Kết quả là một cấu hình đã có image, port và giá trị của `APP_MODE`. Docker Engine mới dùng cấu hình đó để tạo container.

```text
Tiến trình shell gọi docker compose
  |
  +-- Shell environment
  +-- Tệp .env / các tệp --env-file
          |
          v
  Compose đọc compose.yaml và thay các biểu thức biến
          |
          +-- docker compose config: mô hình sau nội suy
          |
          v
  Docker Engine tạo container
          |
          +-- Chỉ biến được cấp qua environment, env_file...
              mới trở thành environment của container
```

| Nơi dùng | Ví dụ | Ý nghĩa |
|---|---|---|
| Giá trị Compose | `ports: ["${PORT}:80"]` | Biến quyết định **host port** của container |
| `environment` trong Compose | `APP_MODE: "${MODE}"` | Nội suy trước, sau đó cấp `APP_MODE` cho container |
| Shell **trong container** | `sh -c 'echo "$APP_MODE"'` | Shell runtime đọc biến từ environment của tiến trình container |

**Phân biệt quan trọng:** Chỉ vì `.env` hoặc `--env-file` có `DB_HOST=database` không có nghĩa mọi container tự nhận `DB_HOST`. Muốn truyền vào container, hãy khai báo thông qua `environment`, `env_file` ở service hoặc cơ chế runtime thích hợp.

## 3. Thứ tự ưu tiên của nguồn nội suy

Khi có nhiều nguồn cùng khai báo một tên biến, Docker Compose áp dụng thứ tự ưu tiên cho **nội suy cấu hình**:

1. **Biến môi trường trong shell/process gọi `docker compose`** có mức ưu tiên cao nhất.
2. **`.env` trong thư mục làm việc hiện tại (PWD)** nếu không có `--env-file`.
3. **Tệp được chọn qua `--env-file`**, hoặc `.env` tại **project directory** khi áp dụng quy tắc tìm tệp của Compose.

Trong dự án thường gặp, PWD trùng với thư mục chứa `compose.yaml`, nên người dùng chỉ nhìn thấy một `.env` mặc định. Khi file Compose ở thư mục khác, Compose có thể xét hai vị trí `.env` và ưu tiên giá trị tại PWD hơn giá trị tại project directory.

**Đây là thứ tự ưu tiên của interpolation**, không phải toàn bộ thứ tự ưu tiên của environment bên trong container (còn liên quan tới `docker compose run -e`, `environment`, `env_file` và `ENV` của image).

### 3.1. Không có `--env-file`: tệp `.env` mặc định

Giả sử đứng tại thư mục chứa `compose.yaml` và có:

```dotenv
# .env — dữ liệu minh họa, không chứa mật khẩu
DEMO_HTTP_PORT=18070
DEMO_APP_MODE=from-default-env
```

Biểu thức `${DEMO_HTTP_PORT}` trong `compose.yaml` được nội suy thành `18070` nếu shell **không** có biến đó. Nếu Bash đã `export DEMO_HTTP_PORT=18083`, giá trị `18083` từ shell thắng giá trị `18070` trong `.env`.

### 3.2. `--env-file` chọn nguồn tường minh

```bash
docker compose --env-file ./env/dev.env config
```

Khi sử dụng tùy chọn này, hãy coi tệp `./env/dev.env` là nguồn file tường minh thay cho việc trông đợi `.env` được tự nạp theo quy tắc mặc định. Biến trùng tên đã tồn tại trong shell **vẫn ghi đè** giá trị lấy từ file.

Đường dẫn tương đối của `--env-file` được hiểu theo **thư mục làm việc hiện tại khi gọi CLI**, nên cùng lệnh có thể lỗi nếu bạn di chuyển sang một thư mục khác. Hãy dùng đường dẫn tuyệt đối hoặc cố định PWD trong script.

### 3.3. Nhiều `--env-file`: file sau ghi đè file trước

```bash
docker compose \
  --env-file ./env/base.env \
  --env-file ./env/dev.env \
  config
```

Compose đọc theo thứ tự khai báo. Nếu `base.env` đặt `DEMO_APP_MODE=base` và `dev.env` đặt `DEMO_APP_MODE=dev`, giá trị hiệu dụng từ hai file là `dev`. Tuy nhiên, nếu shell đã đặt `DEMO_APP_MODE=from-shell` thì giá trị shell vẫn thắng.

Kỹ thuật này thuận tiện cho pipeline có một tệp giá trị chung không nhạy cảm và một tệp ghi đè theo môi trường. Để kết quả tái tạo được, cần quản lý cả **thứ tự file** lẫn **các biến có sẵn trong shell CI**.

### 3.4. Một bảng kết quả dễ đối chiếu

Giả sử cấu hình có fallback `DEMO_HTTP_PORT=18080` và `DEMO_APP_MODE=development`, đồng thời ba file lần lượt chứa:

| Nguồn | `DEMO_HTTP_PORT` | `DEMO_APP_MODE` |
|---|---:|---|
| `.env` mặc định | `18070` | `from-default-env` |
| `env/dev.env` | `18081` | `from-dev-file` |
| `env/ci.env` | `18082` | `from-ci-file` |

Kết quả dự kiến khi shell **chưa đặt** hai biến trên:

| Cách gọi Compose | Port | Mode |
|---|---:|---|
| `docker compose config` | `18070` | `from-default-env` |
| `docker compose --env-file env/dev.env config` | `18081` | `from-dev-file` |
| `docker compose --env-file env/dev.env --env-file env/ci.env config` | `18082` | `from-ci-file` |
| Shell đặt `DEMO_HTTP_PORT=18083`, dùng `--env-file env/dev.env` | `18083` | `from-dev-file` |

Khi bỏ tất cả nguồn cung cấp `DEMO_HTTP_PORT`/`DEMO_APP_MODE`, toán tử fallback `:-` trong YAML mới cho `18080`/`development`.

## 4. Cú pháp nội suy: unset, empty và fallback

Các biểu thức thường dùng:

| Biểu thức | Hành vi |
|---|---|
| `$VAR`, `${VAR}` | Đọc biến; nếu không tồn tại, Compose thường cảnh báo và thay bằng chuỗi rỗng |
| `${VAR:-default}` | Dùng `default` khi biến **chưa đặt hoặc rỗng** |
| `${VAR-default}` | Dùng `default` khi biến **chưa đặt**; nếu đã đặt rỗng thì giữ rỗng |
| `${VAR:?message}` | Báo lỗi khi biến **chưa đặt hoặc rỗng** |
| `${VAR?message}` | Báo lỗi khi biến **chưa đặt**; rỗng không gây lỗi riêng |
| `${VAR:+other}` | Dùng `other` khi biến được đặt **và không rỗng**, ngược lại trả rỗng |
| `${VAR+other}` | Dùng `other` khi biến được đặt, kể cả rỗng |
| `$$` | Giữ một ký tự `$` để Compose không nội suy ở giai đoạn này |

Ví dụ:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-alpine}"
    ports:
      - "127.0.0.1:${HTTP_PORT:-18080}:80"
    environment:
      APP_MODE: "${APP_MODE:-development}"
      FEATURE_FLAG: "${FEATURE_FLAG-false}"
```

Nếu shell có biến `HTTP_PORT` tồn tại nhưng **rỗng**, `${HTTP_PORT:-18080}` cho `18080`; còn `${HTTP_PORT-18080}` cho chuỗi rỗng. Với port host, chuỗi rỗng có thể tạo mô hình sai hoặc ý nghĩa khác mong đợi.

Với một biến phải được cấp bắt buộc:

```yaml
services:
  app:
    image: "example/app:${RELEASE_TAG:?Phải khai báo RELEASE_TAG}"
```

Nếu không có `RELEASE_TAG`, Compose báo lỗi **trước khi tạo container**. Tên image ở đây chỉ là ví dụ để minh họa kiểm tra cấu hình, không phải image của bài lab.

### 4.1. Dấu `$` trong Compose khác dấu `$` của shell runtime

Muốn shell **trong container** xử lý `$APP_MODE` thì viết `$$APP_MODE`:

```yaml
services:
  demo:
    image: alpine:3.20
    environment:
      APP_MODE: "runtime"
    command:
      - /bin/sh
      - -c
      - 'echo "Mode: $$APP_MODE"'
```

```text
Văn bản trong YAML: echo "Mode: $$APP_MODE"
Compose xử lý:     echo "Mode: $APP_MODE"
Shell container:   Mode: runtime
```

Dấu nháy đơn **trong YAML** không tự bảo vệ biểu thức `$VAR` trước Compose. Cặp `$$` mới có ý nghĩa yêu cầu Compose giữ lại ký tự `$` cho giai đoạn tiếp theo.

## 5. Cú pháp dotenv: chuỗi, dấu nháy và comment

Một file dùng với `.env` hoặc `--env-file` có dạng:

```dotenv
# Giá trị mẫu, tuyệt đối không phải credential thật
DEMO_HTTP_PORT=18081
DEMO_APP_MODE=from-dev-file
BASE_URL=https://example.invalid
API_URL="${BASE_URL}/v1"
LABEL="release #1"
LITERAL='Giữ nguyên ${BASE_URL}'
MULTILINE="dong 1\ndong 2"
```

| Cách viết | Lưu ý |
|---|---|
| `KEY=value` | Giá trị thông thường, có thể được Compose phân tích/nội suy tùy cú pháp |
| `KEY="some value"` | Dấu nháy kép, hỗ trợ các escape như `\n` và nội suy biến |
| `KEY='literal text'` | Dấu nháy đơn trong **tệp env** giữ nội dung literal, không nội suy |
| `KEY=some value # note` | Comment được nhận diện khi `#` ở vị trí phân tách thích hợp |
| `KEY=some#value` | Dấu `#` liền ngay giá trị có thể là một phần nội dung |

**Phân biệt dấu nháy trong hai định dạng:** `.env` có quy tắc dotenv; `compose.yaml` có quy tắc YAML. Một scalar nháy đơn của YAML vẫn có thể chứa biểu thức mà Compose sẽ nội suy. Không giả định dấu nháy đơn xử lý giống nhau ở mọi lớp.

Không viết logic Bash/PowerShell, command substitution hoặc script tùy ý vào file env. Các tệp dotenv dùng để cung cấp giá trị, không phải để thực thi lệnh.

## 6. Vị trí `.env`, PWD và project directory

Cấu trúc minh họa:

```text
repo/
  .env
  compose/
    compose.yaml
    .env
    env/
      dev.env
```

Nếu chạy ở `repo/`:

```bash
docker compose -f ./compose/compose.yaml config
```

thì PWD là `repo/`, trong khi tệp Compose nằm ở `repo/compose/`. Khi không đặt `--env-file`, quy tắc tìm dotenv của Compose có thể xem xét `.env` ở PWD và ở project directory với độ ưu tiên khác nhau. Vì vậy thay đổi **thư mục chạy lệnh** có thể thay đổi biến đầu vào dù nội dung `compose.yaml` không đổi.

Một tình huống nâng cao: `COMPOSE_FILE` được đặt trong `.env` tại PWD để trỏ tới file Compose ở thư mục khác. Khi project directory chuyển theo vị trí file được chọn, Compose có thể nạp thêm `.env` của project directory với **ưu tiên thấp hơn** tệp ở PWD.

Để vận hành nhất quán:

1. Kiểm tra thư mục hiện hành bằng `pwd` (Bash) hoặc `Get-Location` (PowerShell).
2. Chỉ rõ Compose file bằng `-f` khi chạy từ vị trí không mặc định.
3. Dùng `--env-file` với đường dẫn được giải quyết đúng theo PWD hoặc đường dẫn tuyệt đối.
4. Kiểm tra `docker compose config` trước khi khởi động stack.

**Lưu ý:** Đường dẫn của `--env-file`, đường dẫn trong `env_file:` của service, đường dẫn `build.context` và bind mounts không nhất thiết có cùng quy tắc xác định thư mục gốc. Đừng suy diễn một đường dẫn từ đường dẫn khác; đối chiếu tài liệu CLI và mô hình cấu hình sau khi Compose xử lý.

## 7. `.env` và `--env-file` khác `env_file` của service

| Cơ chế | Nơi khai báo | Mục đích |
|---|---|---|
| `.env` tự động | Tệp trong thư mục được Compose tìm theo quy tắc mặc định | Cấp biến **nội suy** trước khi dựng model |
| CLI `--env-file FILE` | Tham số khi gọi lệnh `docker compose` | Chọn một hoặc nhiều nguồn **nội suy** |
| `services.web.env_file` | Một thuộc tính của **service** | Cấp biến môi trường **bên trong container** |
| `services.web.environment` | Một thuộc tính của **service** | Cấp hoặc ghi đè biến môi trường **bên trong container** |
| `ENV` trong image | Dockerfile/image config | Biến môi trường mặc định của container khi chưa bị ghi đè |

Ví dụ:

```yaml
services:
  api:
    image: alpine:3.20
    env_file:
      - ./runtime.env
    environment:
      APP_MODE: "${APP_MODE:-development}"
    command: ["sh", "-c", "sleep 3600"]
```

Giả sử `runtime.env` chứa `CACHE_SIZE=128`. Container có thể nhận `CACHE_SIZE` khi service được tạo. Nhưng việc đặt `env_file: ./runtime.env` **không tự làm cho `CACHE_SIZE` trở thành nguồn nội suy** của tất cả các trường khác trong `compose.yaml`. Nếu muốn dùng `${CACHE_SIZE}` trong `ports`/`image`/`volumes`, phải cung cấp giá trị bằng shell, `.env` hoặc CLI `--env-file`.

Nếu một biến được khai báo ở cả `environment` và `env_file` của service, `environment` có ưu tiên hơn trong environment container. Với one-off container, `docker compose run -e` có thể ghi đè cho lần chạy đó. Đây là **một lớp ưu tiên khác**, không được nhầm với thứ tự shell/`.env`/`--env-file` của nội suy.

Đối với mật khẩu và token, đừng xem dotenv như cơ chế bảo mật. `.env` hoặc `env_file` thông thường là plaintext; dùng secret store và Compose secrets khi dịch vụ hỗ trợ đọc file secret. `docker compose config --environment` có thể in ra dữ liệu nhạy cảm nếu bạn đã cung cấp nó qua nguồn nội suy.

## 8. Bài thực hành: một Compose file, ba nguồn env

Bài này dùng Nginx để bạn nhìn thấy cả **host port sau nội suy** và **biến runtime**. Các giá trị `DEMO_*` chỉ là dữ liệu giả, không chứa secrets.

### 8.1. Cấu trúc thư mục

Tạo thư mục riêng và đứng trong đó khi chạy lệnh:

```text
compose-interpolation-lab/
  compose.yaml
  .env
  env/
    dev.env
    ci.env
```

### 8.2. Tạo `compose.yaml`

```yaml
name: compose-interpolation-lab

services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${DEMO_HTTP_PORT:-18080}:80"
    environment:
      APP_MODE: "${DEMO_APP_MODE:-development}"
      PUBLIC_LABEL: "${DEMO_PUBLIC_LABEL:-sample-web}"
    healthcheck:
      test: ["CMD-SHELL", "nginx -t >/dev/null 2>&1"]
      interval: 10s
      timeout: 3s
      retries: 3
```

`DEMO_HTTP_PORT` quyết định cổng **trên host**; cổng trong container vẫn là `80`. `DEMO_APP_MODE` được nội suy vào biến runtime `APP_MODE` để ta quan sát bằng `printenv`. Healthcheck `nginx -t` chỉ xác nhận cấu hình Nginx hợp lệ, **không đại diện cho việc mọi HTTP endpoint đã sẵn sàng**.

### 8.3. Tạo tệp `.env` mặc định

```dotenv
DEMO_HTTP_PORT=18070
DEMO_APP_MODE=from-default-env
DEMO_PUBLIC_LABEL=local-web
```

Tệp `env/dev.env`:

```dotenv
DEMO_HTTP_PORT=18081
DEMO_APP_MODE=from-dev-file
DEMO_PUBLIC_LABEL=development-web
```

Tệp `env/ci.env`:

```dotenv
DEMO_HTTP_PORT=18082
DEMO_APP_MODE=from-ci-file
DEMO_PUBLIC_LABEL=ci-web
```

Các tệp này dùng duy nhất cho bài lab. Khi đem cùng kỹ thuật vào dự án thật, không commit mật khẩu/API key trong các file env.

### 8.4. Thử các nguồn nhưng chưa chạy container

Đảm bảo shell chưa có biến `DEMO_HTTP_PORT`/`DEMO_APP_MODE` còn sót từ thử nghiệm trước. Chạy:

```bash
docker compose config --quiet
docker compose config
docker compose config --environment
```

Kỳ vọng sau nội suy: host port là `18070` và `APP_MODE` là `from-default-env`, do `.env` mặc định đang được dùng.

Kiểm tra tệp dev:

```bash
docker compose --env-file ./env/dev.env config
docker compose --env-file ./env/dev.env config --environment
```

Giá trị hiệu dụng: port `18081`, `APP_MODE=from-dev-file`.

Kiểm tra hai file theo thứ tự:

```bash
docker compose \
  --env-file ./env/dev.env \
  --env-file ./env/ci.env \
  config
```

Giá trị dự kiến là port `18082`, `APP_MODE=from-ci-file`. Compose có thể chuẩn hóa mục `ports` thành dạng mapping long syntax trong output `config`; hãy so **giá trị**, không nhất thiết so chuỗi YAML từng dòng.

### 8.5. Thử ưu tiên từ shell

**Linux/macOS/WSL Bash:**

```bash
DEMO_HTTP_PORT=18083 \
  docker compose --env-file ./env/dev.env config
```

Port dự kiến `18083`; `APP_MODE` vẫn là `from-dev-file` vì chỉ `DEMO_HTTP_PORT` được đặt tường minh ở shell trong lệnh.

**Windows PowerShell:**

```powershell
$env:DEMO_HTTP_PORT = "18083"
docker compose --env-file ./env/dev.env config
Remove-Item Env:DEMO_HTTP_PORT
```

Lệnh cuối bỏ biến lab khỏi phiên PowerShell. Nếu biến đó đã có giá trị trước bài học, hãy lưu/khôi phục giá trị cũ thay vì xóa.

### 8.6. Khởi động Nginx bằng file dev

```bash
docker compose --env-file ./env/dev.env up -d web
docker compose --env-file ./env/dev.env ps
docker compose --env-file ./env/dev.env port web 80
docker compose --env-file ./env/dev.env exec -T web printenv APP_MODE
```

Kỳ vọng:

- `docker compose port web 80` trả host port `18081`.
- `printenv APP_MODE` in `from-dev-file`, vì biến này được khai báo rõ dưới `environment` trong service.
- Trên Linux/macOS/WSL, thử `curl -I http://127.0.0.1:18081`.
- Trên PowerShell, thử `curl.exe -I http://127.0.0.1:18081`.

Nếu `APP_MODE` trong `config` đã đổi nhưng `exec` vào container cũ vẫn thấy giá trị cũ, container chưa được tạo lại từ cấu hình mới. Hãy dùng `docker compose --env-file ./env/dev.env up -d web` sau khi thay file, rồi kiểm tra lại. `docker compose restart` không bảo đảm áp dụng mọi thay đổi của `compose.yaml` hoặc các biến runtime.

### 8.7. Dọn tài nguyên

```bash
docker compose --env-file ./env/dev.env down
```

Lệnh này dừng/xóa container và network của project bài lab. Image có thể vẫn được cache. Với stack có named volume/database, không tự thêm `--volumes` khi dọn dẹp nếu dữ liệu cần giữ.

## 9. Lệnh kiểm tra và chẩn đoán giá trị nội suy

```bash
docker compose config --quiet
docker compose config
docker compose config --environment
docker compose config --no-interpolate
```

| Lệnh | Công dụng |
|---|---|
| `config --quiet` | Xác thực cú pháp và mô hình Compose sau khi xử lý cấu hình |
| `config` | Hiển thị mô hình đã nội suy/chuẩn hóa, giúp kiểm tra image, ports, environment |
| `config --environment` | Hiển thị environment dùng trong quá trình nội suy |
| `config --no-interpolate` | Hiển thị mô hình khi bỏ bước nội suy để đối chiếu biểu thức gốc |

**Lưu ý bảo mật:** Các lệnh `config` và `config --environment` có thể in biến nhạy cảm nếu bạn đưa mật khẩu/token vào môi trường nội suy. Chỉ chia sẻ output khi đã loại bỏ secrets; với bài lab, mọi giá trị đều vô hại.

### 9.1. Triệu chứng và cách xử lý

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra |
|---|---|---|
| Cảnh báo `The "VAR" variable is not set` | Thiếu biến và không có fallback | Kiểm tra shell, `.env`, `--env-file`; dùng `${VAR:?message}` nếu bắt buộc |
| Port khác file `.env` | Shell đã đặt cùng tên biến hoặc đang dùng env file khác | Kiểm tra môi trường shell và `config --environment` |
| `env file ... not found` | Đường dẫn `--env-file` không đúng theo PWD | Xem `pwd`/`Get-Location`, dùng đường dẫn tường minh |
| Biến rỗng gây sai port/image | Dùng `${VAR}` hoặc `${VAR-default}` với biến rỗng | Chọn `${VAR:-default}` hoặc yêu cầu giá trị với `:?` |
| Đã đổi `.env` nhưng `config` vẫn giữ giá trị cũ | Shell có biến trùng tên ưu tiên hơn | Xem/khôi phục biến shell của phiên hiện tại |
| File sau ghi đè file trước | Sử dụng nhiều `--env-file` | Kiểm tra thứ tự xuất hiện của các tùy chọn |
| Container không có biến dù file env có | `--env-file` chỉ cấp nguồn **nội suy** | Khai báo `environment` hoặc service `env_file` |
| `exec` cho giá trị cũ dù `config` đã mới | Container chưa recreate từ mô hình mới | Thực hiện `up -d` với đúng nguồn env khi phù hợp |
| Biến trong tên key `labels` không được thay | Compose nội suy vào **value**, không tự thay mapping key | Chọn dạng list `"key=value"` nếu trường hỗ trợ |
| Runtime shell thấy biểu thức sai | Compose đã nội suy `$VAR` trước khi shell chạy | Dùng `$$VAR` để giữ dấu `$` cho runtime |
| CI khác máy local | Shell env, PWD hoặc tệp env của runner khác | Cố định file và đường dẫn, xác minh giá trị không nhạy cảm trước `up` |

### 9.2. Nội suy key của `labels`

Compose chủ yếu nội suy **giá trị**, không tự nội suy mapping key. Khi cần thay tên label, dùng dạng list:

```yaml
services:
  web:
    image: nginx:alpine
    labels:
      - "${LABEL_KEY:-org.example.role}=frontend"
```

Ở đây phần tử list là một **giá trị YAML**, nên phần tên label trong chuỗi có thể được nội suy. Điều tương tự có thể áp dụng với `environment` dạng `KEY=value` khi cần nội suy tên khóa; hãy đối chiếu schema của từng trường.

## 10. Sử dụng nội suy trong CI và stack nhiều container

Trong CI, nên xác định rõ file Compose, nguồn env và project name. Một cách gọi minh họa:

```bash
docker compose \
  --env-file ./env/base.env \
  --env-file ./env/ci.env \
  config --quiet

docker compose \
  --env-file ./env/base.env \
  --env-file ./env/ci.env \
  up -d
```

Hai tệp ở ví dụ phải được cung cấp trong runner. Shell env của CI **vẫn có ưu tiên hơn** giá trị trong hai tệp. Vì vậy, khi cùng một stack chạy đúng local nhưng sai trên runner, hãy so sánh nguồn biến, PWD, đường dẫn file và các biến đã đặt trong job.

Đối với stack có API, database, cache, network và volume, nội suy có thể thay image tag, host port, tên volume hoặc endpoint kết nối. Nó **không** tự xác nhận dependency đã sẵn sàng; sau khi `up`, vẫn phải dùng healthcheck/log và phép thử ứng dụng để xác minh hành vi.

Không sử dụng `.env` hoặc `--env-file` làm kho lưu credential. Tệp dotenv thường là plaintext; với thông tin nhạy cảm, dùng secret store và cơ chế secrets ở build/runtime phù hợp. Nếu biến cần cho interpolation chứa dữ liệu nhạy cảm, không in `docker compose config` ra log công khai.

## 11. Checklist trước khi chạy stack

- [ ] Biết PWD và đường dẫn thực tế của `compose.yaml` và `--env-file`.
- [ ] Biết nguồn biến đang được dùng: shell, `.env` tự động hoặc các file `--env-file`.
- [ ] Nhớ thứ tự: **shell ưu tiên cao nhất**; với nhiều `--env-file`, **file cuối ghi đè file trước**.
- [ ] Chọn `:-` hay `-` đúng với trường hợp biến chưa đặt và biến rỗng.
- [ ] Dùng `${VAR:?message}` cho biến quan trọng buộc phải khai báo.
- [ ] Phân biệt interpolation với `environment`/`env_file` của container.
- [ ] Chạy `docker compose config --quiet` và xem giá trị đã nội suy trước `up`.
- [ ] Không commit/in secrets vào tệp dotenv hoặc kết quả `config --environment`.
- [ ] Đã recreate container khi thay đổi các biến runtime thay vì chỉ `restart`.
- [ ] Đã kiểm tra xung đột cổng, trạng thái/healthcheck và kết nối khi chạy nhiều container.

**Tự kiểm tra**

1. Shell có `HTTP_PORT=18083`, còn `.env` có `HTTP_PORT=18070`. Compose dùng giá trị nào?
2. Khi dùng `--env-file env/dev.env --env-file env/ci.env`, file nào ưu tiên cho biến trùng tên?
3. Vì sao `${PORT:-18080}` khác `${PORT-18080}` nếu `PORT` có giá trị rỗng?
4. Vì sao một biến trong `.env` có thể ảnh hưởng tới `ports` nhưng không xuất hiện trong `docker compose exec web printenv`?
5. `services.web.env_file` và `--env-file` trên CLI giải quyết hai vấn đề nào khác nhau?
6. Vì sao thay thư mục chạy CLI có thể làm đường dẫn `--env-file ./env/dev.env` lỗi?
7. Tại sao `docker compose restart` chưa chắc áp giá trị môi trường mới cho container?
8. Khi muốn shell container đọc `$APP_MODE`, tại sao dùng `$$APP_MODE` trong YAML?

## Tài liệu tham khảo chính thức

- [Docker Compose — Variable interpolation](https://docs.docker.com/compose/how-tos/environment-variables/variable-interpolation/)
- [Docker Compose — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Compose — Set environment variables](https://docs.docker.com/compose/how-tos/environment-variables/set-environment-variables/)
- [Docker Compose specification — Interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Compose specification — services: env_file](https://docs.docker.com/reference/compose-file/services/#env_file)
- [Docker Compose CLI — config](https://docs.docker.com/reference/cli/docker/compose/config/)
- [Docker Compose CLI — up](https://docs.docker.com/reference/cli/docker/compose/up/)

**Ghi nhớ:** Shell, `.env` và `--env-file` là các **nguồn dữ liệu để Compose nội suy cấu hình**; `environment` và `env_file` ở service quyết định **biến nào được cấp cho container**. Luôn xác minh nguồn giá trị và kết quả `docker compose config` trước khi khởi chạy, rồi kiểm tra container đã được tạo hoặc cập nhật.
