# Xử lý giá trị rỗng, biến bị bỏ qua và giá trị cần giữ nguyên ký tự

## 1. Vấn đề: biến không tồn tại khác biến có giá trị rỗng

Trong Docker Compose, hai cấu hình trông gần giống nhau có thể tạo ra **môi trường container hoàn toàn khác nhau**:

- Biến **không tồn tại (unset)**: tiến trình container không có entry môi trường với tên đó.
- Biến **tồn tại nhưng rỗng (empty)**: tiến trình có entry `KEY=`, với giá trị chuỗi rỗng.
- Biến **có giá trị literal**: chuỗi chứa `$`, `#`, khoảng trắng hoặc các ký tự đặc biệt phải được giữ nguyên, không bị Compose hoặc shell tự mở rộng.

Đây là chủ đề của chương **Biến môi trường container** trong module **DEVOPS_DOCKER_COMPOSE**. Khi dựng stack phát triển hoặc kiểm thử tích hợp với service, network, volume bền vững, healthcheck, dependencies và secrets, sự nhầm lẫn giữa ba trạng thái có thể gây lỗi kết nối database, bật nhầm feature flag, làm mất cấu hình hoặc lộ giá trị nhạy cảm.

Ví dụ Python cho thấy khác biệt giữa unset và empty:

```python
import os

value = os.getenv("APP_MODE")
if value is None:
    print("APP_MODE is absent")
elif value == "":
    print("APP_MODE is explicitly empty")
else:
    print(f"APP_MODE={value}")
```

Nếu ứng dụng chỉ viết `if not value:`, cả `None` và `""` cùng đi vào một nhánh; điều này chỉ phù hợp nếu nghiệp vụ thật sự muốn gộp hai trường hợp.

### Hai lớp xử lý của Compose

```mermaid
flowchart TD
    Shell["Shell, .env, --env-file<br/>nguồn nội suy"]
    Model["Compose đọc compose.yaml<br/>xử lý $VAR, toán tử, $$"]
    Service["Mô hình service đã nội suy<br/>environment và env_file"]
    Engine["Docker Engine tạo container"]
    App["Ứng dụng đọc environment<br/>unset / empty / non-empty"]
    Shell --> Model --> Service --> Engine --> App
```

**Điểm cốt lõi:** tệp `.env` có thể cung cấp giá trị **để Compose nội suy**, nhưng không tự động chuyển tất cả biến từ tệp đó vào container. Việc truyền biến runtime phụ thuộc `environment`, `env_file` và các mặc định `ENV` của image.

## 2. Cách khai báo giá trị rỗng trong services.environment

### 2.1. Dạng mapping

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      EXPLICIT_EMPTY: ""
      GREETING: "hello"
      FROM_OUTSIDE:
    command: ["sleep", "3600"]
```

- `EXPLICIT_EMPTY: ""`: truyền biến có giá trị chuỗi rỗng.
- `GREETING: "hello"`: truyền chuỗi không rỗng.
- `FROM_OUTSIDE:`: **không gán giá trị tường minh**. Compose cố giải quyết giá trị từ môi trường bên ngoài; nếu không tìm thấy, biến bị **unset** trong container.

Không được hiểu `FROM_OUTSIDE:` là `FROM_OUTSIDE: ""`. Cấu hình đầu tiên có thể **không tạo biến**, trong khi cấu hình thứ hai **tạo biến rỗng**.

### 2.2. Dạng danh sách

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      - EXPLICIT_EMPTY=
      - GREETING=hello
      - FROM_OUTSIDE
    command: ["sleep", "3600"]
```

| Cú pháp | Ý nghĩa |
|---|---|
| `KEY=value` | Đặt chuỗi `value`. |
| `KEY=` | Đặt **chuỗi rỗng**. |
| `KEY` | Chỉ khai báo tên để Compose tìm giá trị từ bên ngoài; nếu không phân giải được, biến **unset**. |

Để thử `FROM_OUTSIDE` là unset, hãy bảo đảm không có biến tương ứng trong shell và các nguồn nội suy. Nếu shell đã đặt `FROM_OUTSIDE=abc`, kết quả có thể là `abc`.

### 2.3. Boolean và số vẫn là string

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      DEBUG: "false"
      RETRY_COUNT: "0"
      ENABLE_CACHE: "true"
      EMPTY_PREFIX: ""
    command: ["sleep", "3600"]
```

Các giá trị môi trường truyền cho tiến trình là **chuỗi**, không phải kiểu Boolean/Integer. Nên quote những giá trị như `true`, `false`, `0` để tránh YAML tự suy ra kiểu. Ứng dụng phải tự parse; kiểm tra “chuỗi có nội dung” có thể xem cả `"false"` là truthy.

## 3. Toán tử nội suy phân biệt unset và empty

Compose hiểu các biểu thức dạng `${VAR}` trong giá trị Compose. Đặc biệt, **dấu hai chấm trong toán tử `:-` hoặc `:?`** quyết định liệu chuỗi rỗng có được xem như “chưa cung cấp” hay không.

Giả sử dùng Bash để mô phỏng:

```bash
export LAB_EMPTY=""
unset LAB_MISSING
```

| Cú pháp | Khi biến chưa đặt | Khi biến đã đặt nhưng rỗng | Khi biến có giá trị |
|---|---|---|---|
| `${VAR}` | Thường thành chuỗi rỗng, có thể cảnh báo | Chuỗi rỗng | Giá trị của biến |
| `${VAR-default}` | `default` | **Chuỗi rỗng** | Giá trị biến |
| `${VAR:-default}` | `default` | **`default`** | Giá trị biến |
| `${VAR?message}` | **Báo lỗi** | Cho phép chuỗi rỗng | Giá trị biến |
| `${VAR:?message}` | **Báo lỗi** | **Báo lỗi** | Giá trị biến |
| `${VAR+alt}` | Chuỗi rỗng | `alt` | `alt` |
| `${VAR:+alt}` | Chuỗi rỗng | Chuỗi rỗng | `alt` |

### 3.1. Khi rỗng có nghĩa là cố ý tắt cấu hình

```yaml
services:
  api:
    image: alpine:3.21
    environment:
      LOG_PREFIX: "${LOG_PREFIX-}"
      OPTIONAL_PATH: "${OPTIONAL_PATH-default-path}"
    command: ["sleep", "3600"]
```

Nếu người vận hành đặt `OPTIONAL_PATH=""` thì toán tử `-` **giữ giá trị rỗng**, không thay bằng `default-path`. Đây có thể là cách hợp lý để tắt đường dẫn tùy chọn.

### 3.2. Khi rỗng không được chấp nhận

```yaml
services:
  api:
    image: alpine:3.21
    environment:
      APP_ENV: "${APP_ENV:-development}"
      DB_HOST: "${DB_HOST:?DB_HOST must not be empty}"
    command: ["sleep", "3600"]
```

- `APP_ENV` dùng `development` khi biến unset hoặc empty.
- `DB_HOST` khiến Compose dừng ngay khi biến unset hoặc empty.

`${VAR?message}` khác `${VAR:?message}`: dạng **không có dấu hai chấm** chấp nhận biến đã được đặt rỗng; dạng **có dấu hai chấm** không chấp nhận.

Một chuỗi chỉ có dấu cách `"   "` không bị các toán tử này xem là empty. Nếu cần cấm whitespace thì phải kiểm tra thêm.

## 4. Phân biệt .env/--env-file với env_file trong service

### 4.1. Tệp params.env cho bước nội suy

Ví dụ `params.env`:

```dotenv
APP_PORT=8080
FEATURE_MODE=
```

Tệp `compose.yaml`:

```yaml
services:
  web:
    image: nginx:alpine
    ports:
      - "127.0.0.1:${APP_PORT:?Set APP_PORT}:80"
    environment:
      FEATURE_MODE: "${FEATURE_MODE-default}"
```

Chạy:

```bash
docker compose --env-file params.env config --quiet
```

Trong ví dụ, `APP_PORT` được dùng để quyết định **cổng trên host**, nhưng nó **không tự xuất hiện** trong môi trường container nginx. `FEATURE_MODE` được truyền vào container vì được **khai báo trong `environment`**.

Các biến đã có trong **shell** có thể ghi đè giá trị cùng tên từ tệp dùng cho nội suy. Ngay cả khi shell đặt biến thành chuỗi rỗng, nó có thể che giá trị không rỗng ở `params.env`. Khi local khác CI, hãy kiểm tra cả giá trị shell, `.env` và tùy chọn `--env-file`.

### 4.2. services.env_file cho môi trường runtime

```yaml
services:
  worker:
    image: alpine:3.21
    env_file:
      - ./service.env
    command: ["sleep", "3600"]
```

Ví dụ `service.env`:

```dotenv
FROM_FILE=hello
EMPTY_FROM_FILE=
NAME_ONLY_FROM_FILE
```

| Dòng trong tệp | Trạng thái trong container |
|---|---|
| `FROM_FILE=hello` | Biến tồn tại với giá trị `hello`. |
| `EMPTY_FROM_FILE=` | Biến tồn tại với giá trị `""`. |
| `NAME_ONLY_FROM_FILE` | Biến bị **unset**, không truyền giá trị. |

`env_file` trong service là nguồn biến môi trường **runtime**. Tệp có thể dùng đường dẫn tương đối; cần kiểm tra vị trí tệp Compose khi triển khai từ thư mục khác hoặc dùng nhiều tệp.

### 4.3. environment ghi đè env_file kể cả khi rỗng

Giả sử `service.env` chứa:

```dotenv
MODE=development
REMOVE_ME=from-file
```

Service:

```yaml
services:
  worker:
    image: alpine:3.21
    env_file:
      - ./service.env
    environment:
      MODE: ""
      REMOVE_ME:
    command: ["sleep", "3600"]
```

Kết quả:

- `MODE` trở thành **chuỗi rỗng**; không giữ `development`.
- `REMOVE_ME` bị **unset** nếu không phân giải được từ môi trường ngoài; không tự fallback về `from-file`.

Đây là bẫy điển hình khi dùng `environment: NAME:` với hy vọng Compose sẽ lấy giá trị cùng tên từ `env_file`. Nếu muốn dùng nguyên giá trị của `env_file`, tốt nhất **không khai báo khóa ghi đè** trong `environment`.

### 4.4. Thứ tự ưu tiên cần nhớ

Nhìn ở góc độ container:

1. `docker compose run -e NAME=value` có thể ghi đè cho **một lần chạy one-off**.
2. `environment` của service ưu tiên hơn `env_file`, kể cả khi giá trị rỗng hoặc không được phân giải.
3. `env_file` cung cấp các biến runtime khi chưa bị ghi đè.
4. `ENV` của Dockerfile/image cung cấp giá trị mặc định khi không có cấu hình runtime mạnh hơn.

Các nguồn nội suy shell/`.env` còn có quy tắc ưu tiên chi tiết; vì vậy **cấu hình YAML hợp lệ không đủ để kết luận biến runtime đã đúng**.

## 5. Giữ nguyên dấu dollar và ký tự đặc biệt

### 5.1. Trong compose.yaml: dùng $$

Giả sử bạn muốn container nhận chính xác chuỗi `abc$HOME${TOKEN}`. Cấu hình sau **có thể bị nội suy ngoài ý muốn**:

```yaml
services:
  worker:
    image: alpine:3.21
    environment:
      RAW_TEXT: "abc$HOME${TOKEN}"
    command: ["sleep", "3600"]
```

Compose có thể thay `$HOME` và `${TOKEN}` bằng giá trị từ môi trường máy gọi lệnh.

Cách viết **literal**:

```yaml
services:
  worker:
    image: alpine:3.21
    environment:
      RAW_TEXT: "abc$$HOME$${TOKEN}"
      PRICE_TEXT: "cost=$$5"
    command: ["sleep", "3600"]
```

Compose biến `$$` thành một dấu `$` literal. Container dự kiến nhận:

```text
RAW_TEXT=abc$HOME${TOKEN}
PRICE_TEXT=cost=$5
```

Đừng nhầm **dấu nháy đơn của YAML** với cơ chế bỏ nội suy của Compose. Quoting trong `compose.yaml` không phải cách thay thế `$$` để bảo vệ ký tự dollar.

### 5.2. Trong .env hoặc env_file mặc định: single quote là literal

```dotenv
LITERAL='abc$HOME${TOKEN}'
EMPTY=
INTERPOLATED="path=${HOME}/data"
```

Trong tệp env theo parser mặc định, **giá trị trong dấu nháy đơn** được giữ literal, không nội suy `$HOME` hay `${TOKEN}`. Dấu nháy bên ngoài thường được bỏ khỏi giá trị sau khi parse.

Ngược lại, giá trị double-quoted có thể được nội suy. Đây là **quy tắc của tệp env**, khác với cách Compose xử lý scalar đã được YAML parse.

### 5.3. env_file.format: raw

Các phiên bản Docker Compose V2 hỗ trợ `format: raw` cho `env_file` (được bổ sung từ v2.30.0):

```yaml
services:
  worker:
    image: alpine:3.21
    env_file:
      - path: ./raw.env
        format: raw
    command: ["sleep", "3600"]
```

Nội dung `raw.env`:

```dotenv
EXACT_TEXT=abc$HOME${TOKEN}
```

Trong chế độ raw, Compose truyền giá trị mà không nội suy `$`; các ký tự như dấu nháy cũng có thể được giữ theo cách khác parser mặc định. Kiểm tra `docker compose version` và `docker compose config --quiet` vì bản Compose cũ có thể không hỗ trợ `format: raw`.

**Với mật khẩu thật**, không nên hard-code dù đã escape đúng. Dùng file secrets hoặc secret manager phù hợp; không commit mật khẩu vào Git.

### 5.4. Dấu #, dấu bằng và newline

Tệp env có cú pháp comment và tách cặp tên/giá trị. Dấu `#` có thể bắt đầu comment tùy vị trí/khoảng trắng; dấu `=` phân cách tên biến và phần giá trị. Nếu cần chuỗi literal có nhiều ký tự đặc biệt, hãy dùng quoting đúng theo parser, `format: raw` khi hỗ trợ hoặc tệp config/secret được mount.

Không tự suy rằng mọi cặp dấu nháy trong raw file đều bị bỏ đi. Cần kiểm tra **giá trị thực tế trong container** khi tính chính xác của chuỗi là quan trọng.

## 6. Dấu dollar trong command: Compose và shell mở rộng hai lần

Ví dụ:

```yaml
services:
  demo:
    image: alpine:3.21
    environment:
      GREETING: "hello-from-container"
    command:
      - sh
      - -c
      - |
        echo "$$GREETING"
```

Quy trình:

1. **Compose** đổi `$$GREETING` thành `$GREETING` và không tìm biến `GREETING` của host.
2. **Shell trong container** nhìn thấy `$GREETING`, mở rộng từ environment runtime thành `hello-from-container`.

Nếu muốn in **nguyên văn** dòng `$GREETING`, hãy bảo vệ nó ở lớp shell nữa:

```yaml
services:
  demo:
    image: alpine:3.21
    command:
      - sh
      - -c
      - |
        printf '%s\n' '$$GREETING'
```

Compose đổi `$$` thành `$`, nhưng `sh` nhận `'$GREETING'` trong nháy đơn và không mở rộng.

Nếu không gọi `sh -c`, một chương trình được gọi bằng exec form như `command: ["printf", "%s", "$$HOME"]` sẽ nhận chuỗi `$HOME` literal; không tự có bước mở rộng của shell.

## 7. Lab Alpine: kiểm tra rỗng, bị bỏ qua và literal

Bài thực hành dùng image Alpine để có thể xác minh bằng `printenv` và `sh`. Tạo các file **trong thư mục thực hành riêng**:

```text
compose-env-lab/
├── compose.yaml
├── params.env
└── service.env
```

### 7.1. params.env: nguồn nội suy

```dotenv
LAB_EMPTY=
LAB_GREETING=hello
```

Đảm bảo `LAB_MISSING` và `REMOVE_ME` không tồn tại trong shell hoặc tệp này. Trên Bash/Zsh:

```bash
unset LAB_MISSING REMOVE_ME
```

Trên PowerShell:

```powershell
Remove-Item Env:LAB_MISSING -ErrorAction SilentlyContinue
Remove-Item Env:REMOVE_ME -ErrorAction SilentlyContinue
```

Nếu shell đã có `LAB_EMPTY` khác rỗng, cần xóa nó hoặc đặt lại thành chuỗi rỗng để kết quả lab không bị ghi đè.

### 7.2. service.env: nguồn environment runtime

```dotenv
FROM_FILE=from-service-env
EMPTY_FROM_FILE=
NAME_ONLY_FROM_FILE
REMOVE_ME=from-file-but-should-be-removed
LITERAL_FROM_FILE='abc$HOME${TOKEN}'
```

### 7.3. compose.yaml: kiểm chứng bằng một service

```yaml
name: env-state-lab

services:
  inspector:
    image: alpine:3.21
    env_file:
      - ./service.env
    environment:
      EXPLICIT_EMPTY: ""
      KEEP_EMPTY: "${LAB_EMPTY-DEFAULT_A}"
      REPLACE_EMPTY: "${LAB_EMPTY:-DEFAULT_B}"
      FALLBACK_FOR_MISSING: "${LAB_MISSING-DEFAULT_C}"
      GREETING: "${LAB_GREETING:-hello}"

      # Khi không có nguồn ngoài, biến này bị unset:
      REMOVE_ME:

      # Giá trị phải giữ nguyên dấu $:
      LITERAL_BRACES: "$${NAME}"
      LITERAL_PRICE: "price=$$5"
    command: ["sleep", "3600"]
```

| Biến trong container | Kết quả mong đợi | Lý do |
|---|---|---|
| `EXPLICIT_EMPTY` | `""` | Rỗng tường minh. |
| `KEEP_EMPTY` | `""` | `LAB_EMPTY` đã set rỗng; toán tử `-` giữ nguyên. |
| `REPLACE_EMPTY` | `DEFAULT_B` | Toán tử `:-` dùng default khi rỗng. |
| `FALLBACK_FOR_MISSING` | `DEFAULT_C` | `LAB_MISSING` unset. |
| `GREETING` | `hello` | Có trong `params.env`. |
| `FROM_FILE` | `from-service-env` | Có trong `service.env`. |
| `EMPTY_FROM_FILE` | `""` | Dòng `KEY=`. |
| `NAME_ONLY_FROM_FILE` | **Unset** | Dòng chỉ có tên biến. |
| `REMOVE_ME` | **Unset** | Giá trị unresolved trong `environment` ghi đè `env_file`. |
| `LITERAL_FROM_FILE` | `abc$HOME${TOKEN}` | Nháy đơn trong env file chuẩn. |
| `LITERAL_BRACES` | `${NAME}` | Compose chuyển `$$` thành `$`. |
| `LITERAL_PRICE` | `price=$5` | Compose chuyển `$$` thành `$`. |

### 7.4. Khởi động và kiểm chứng

Từ thư mục `compose-env-lab`:

```bash
docker compose version
docker context show
docker info --format 'Engine={{.Name}}'
docker compose --env-file params.env config --quiet
docker compose --env-file params.env up -d
docker compose --env-file params.env ps
```

`config --quiet` kiểm tra cấu hình mà không in environment. `docker compose config` đầy đủ có thể hiển thị biến được nội suy, bao gồm secrets nếu dự án sử dụng chúng; không dán output production vào log/issue công khai.

Kiểm tra biến **có tồn tại nhưng rỗng**:

```bash
docker compose --env-file params.env exec inspector sh -c 'printf "EXPLICIT_EMPTY=<%s>\n" "$EXPLICIT_EMPTY"'
docker compose --env-file params.env exec inspector sh -c 'printenv EXPLICIT_EMPTY >/dev/null && echo present'
```

Kết quả mong đợi:

```text
EXPLICIT_EMPTY=<>
present
```

Kiểm tra biến **bị unset**:

```bash
docker compose --env-file params.env exec inspector sh -c 'if printenv REMOVE_ME >/dev/null; then echo present; else echo absent; fi'
```

Kết quả mong đợi: `absent`.

Kiểm tra biến fallback và literal:

```bash
docker compose --env-file params.env exec inspector printenv REPLACE_EMPTY
docker compose --env-file params.env exec inspector printenv FALLBACK_FOR_MISSING
docker compose --env-file params.env exec inspector printenv GREETING
docker compose --env-file params.env exec inspector printenv LITERAL_BRACES
docker compose --env-file params.env exec inspector printenv LITERAL_PRICE
docker compose --env-file params.env exec inspector printenv LITERAL_FROM_FILE
```

Đầu ra theo thứ tự:

```text
DEFAULT_B
DEFAULT_C
hello
${NAME}
price=$5
abc$HOME${TOKEN}
```

Với `KEEP_EMPTY`, kiểm tra:

```bash
docker compose --env-file params.env exec inspector sh -c 'printf "KEEP_EMPTY=<%s>\n" "$KEEP_EMPTY"'
```

Kết quả dự kiến: `KEEP_EMPTY=<>`.

Nếu khác, kiểm tra biến shell ghi đè `LAB_EMPTY`, tệp env_file được chọn, Docker context hoặc container chưa recreate sau thay đổi.

### 7.5. Dọn môi trường

```bash
docker compose --env-file params.env down
```

Lab không cần named volume. Trong stack thật, `down` thường giữ lại named volume theo mặc định; `down -v` có thể xóa dữ liệu. **Không dùng `-v` chỉ để sửa lỗi biến môi trường.**

## 8. Liên hệ với PostgreSQL, healthcheck và secrets

Ví dụ **mẫu thiết kế** API kết nối database:

```yaml
services:
  api:
    image: example-api:dev
    environment:
      APP_ENV: "${APP_ENV:-development}"
      LOG_PREFIX: "${LOG_PREFIX-}"
      DB_HOST: db
      DB_NAME: "${DB_NAME:?Set DB_NAME}"
      API_TOKEN_FILE: /run/secrets/api_token
    secrets:
      - api_token
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:17-alpine
    environment:
      POSTGRES_DB: "${DB_NAME:?Set DB_NAME}"
      POSTGRES_USER: app
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app -d $$POSTGRES_DB"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  db_data: {}

secrets:
  api_token:
    file: ./secrets/api_token.txt
  db_password:
    file: ./secrets/db_password.txt
```

Đây **không phải lab chạy ngay**: cần có image `example-api:dev`, chương trình biết đọc file secret, nguồn secret hợp lệ và cấu hình triển khai phù hợp. Những điểm chính:

- `LOG_PREFIX` có thể rỗng theo ý định nhờ toán tử `-`.
- `DB_NAME` bắt buộc không rỗng nhờ `:?`; Compose phát hiện lỗi khi đọc cấu hình.
- `API_TOKEN_FILE` và `POSTGRES_PASSWORD_FILE` là **đường dẫn** file secret, không phải giá trị secret trong environment.
- `$$POSTGRES_DB` giúp shell của healthcheck dùng biến **runtime** trong container, không lấy từ máy gọi Compose.
- `depends_on` với `service_healthy` giúp chờ DB lúc startup, nhưng API vẫn cần retry khi DB/network mất kết nối sau đó.
- Named volume `db_data` giữ dữ liệu qua vòng đời container; thay đổi file mật khẩu khởi tạo PostgreSQL không tự đổi mật khẩu tài khoản đã được tạo từ lần khởi tạo trước.

**Bảo mật:** giá trị trong environment và output `docker compose config` có thể bị quan sát. Dùng `secrets`/secret manager cho mật khẩu thật, không commit tệp plaintext hoặc in token lên log. Với secret, kiểm tra quyền/tồn tại thay vì in nguyên giá trị.

## 9. Những lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân phổ biến | Cách khắc phục |
|---|---|---|
| `VAR` được khai báo nhưng ứng dụng nói missing | `VAR:`/`- VAR` chưa được phân giải | Nếu muốn empty, viết `VAR: ""`; nếu bắt buộc, dùng `:?`. |
| Biến rỗng không dùng default | Đang dùng `${VAR-default}` | Đổi sang `${VAR:-default}` khi muốn fallback cả empty. |
| Biến trong .env không xuất hiện trong container | Tệp chỉ cấp giá trị nội suy | Đưa biến vào `environment` hoặc `env_file` service. |
| Biến từ env_file bị mất | `environment` ghi đè thành rỗng hoặc unresolved | Bỏ khóa override hoặc đặt giá trị tường minh. |
| Chuỗi chứa dấu $ bị thay đổi | Compose thực hiện nội suy | Escape bằng `$$` ở YAML; dùng literal/raw đúng chỗ trong env file. |
| Giá trị từ raw env_file còn dấu nháy | Chế độ raw giữ ký tự khác parser chuẩn | Viết raw file đúng chuỗi thật sự mong muốn. |
| `"false"` bị ứng dụng hiểu là true | Ứng dụng chỉ kiểm tra chuỗi non-empty | Parse boolean đúng quy ước. |
| CI khác laptop dù cùng params.env | Shell/runner ghi đè giá trị (có thể bằng empty) | Kiểm tra nguồn và thứ tự ưu tiên. |
| Đổi env_file nhưng runtime vẫn cũ | Container chưa được tạo lại | Chạy `docker compose up -d` rồi xác minh. |
| Đổi mật khẩu trong env nhưng DB không đổi | Dữ liệu đã khởi tạo trong named volume | Đổi password qua DB, không tự xóa volume. |

### Quy trình kiểm tra có kiểm soát

```bash
docker context show
docker info --format 'Engine={{.Name}}'
docker compose config --quiet
docker compose ps
```

Khi biết chắc biến cần kiểm tra **không nhạy cảm**, có thể dùng `docker compose exec <service> printenv VARIABLE`. Với secrets, không in trực tiếp; chỉ kiểm tra tình trạng nạp secret theo chính sách vận hành.

## 10. Checklist viết Compose cho dev và CI

1. Phân loại biến: **có thể thiếu**, **có thể rỗng** hay **bắt buộc có nội dung**.
2. Chọn toán tử `-`/`:-` hoặc `?`/`:?` đúng yêu cầu.
3. Phân biệt nguồn nội suy `.env`/`--env-file` với nguồn runtime `services.*.env_file`.
4. Kiểm tra khóa `environment` cùng tên có đang ghi đè `env_file` không.
5. Với dollar literal trong YAML dùng `$$`; trong env file hiểu single quotes/raw.
6. Quote số và boolean; parse đúng ở ứng dụng.
7. Không đưa secret thật vào Compose YAML, Dockerfile hay Git.
8. Xác nhận đúng Engine/context và project khi có nhiều môi trường.
9. Sau thay đổi runtime environment, recreate container khi cần rồi kiểm tra kết quả.
10. Không xóa named volume chỉ vì giá trị biến sai.

## 11. Bài tập tự kiểm tra

**Câu 1.** Nếu `B` không có trong môi trường ngoài, hai khai báo này khác nhau thế nào?

```yaml
environment:
  A: ""
  B:
```

**Đáp án:** `A` tồn tại với chuỗi rỗng; `B` bị unset.

**Câu 2.** `APP_PREFIX=""`. So sánh:

```yaml
environment:
  X: "${APP_PREFIX-default}"
  Y: "${APP_PREFIX:-default}"
```

**Đáp án:** `X=""`, `Y="default"`.

**Câu 3.** Muốn truyền chính xác chuỗi `abc$HOME${TOKEN}` thì viết gì trong YAML?

```yaml
environment:
  TEST_LITERAL: "abc$$HOME$${TOKEN}"
```

**Đáp án:** `$$` ngăn Compose nội suy ký tự dollar. Đây là chuỗi minh họa; secret thật nên dùng file secret/secret manager.

**Câu 4.** `params.env` có `API_PORT=9000` và chỉ được dùng trong `ports`. Tiến trình có tự nhận `API_PORT` không?

**Đáp án:** Không. Nội suy cổng không tự truyền biến vào runtime.

**Câu 5.** `service.env` có `MODE=production` nhưng `environment.MODE: ""`. Runtime nhận gì?

**Đáp án:** `MODE=""` vì `environment` ghi đè `env_file`.

**Câu 6.** Trong `service.env`, `MISSING_KEY` và `EMPTY_KEY=` khác nhau thế nào?

**Đáp án:** `MISSING_KEY` unset, còn `EMPTY_KEY` được đặt rỗng.

**Câu 7.** Vì sao cần `echo "$$HOME"` trong một `sh -c` của Compose để in HOME từ container?

**Đáp án:** Compose đổi `$$HOME` thành `$HOME`; sau đó shell trong container mới nội suy giá trị HOME runtime.

---

## Tài liệu tham khảo

- [Docker Docs — Environment variables trong Docker Compose](https://docs.docker.com/compose/how-tos/environment-variables/)
- [Docker Docs — Compose interpolation](https://docs.docker.com/reference/compose-file/interpolation/)
- [Docker Docs — environment và env_file](https://docs.docker.com/reference/compose-file/services/#environment)
- [Docker Docs — env_file và format raw](https://docs.docker.com/reference/compose-file/services/#env_file)
- [Docker Docs — Environment variables precedence](https://docs.docker.com/compose/how-tos/environment-variables/envvars-precedence/)
- [Docker Docs — docker compose config](https://docs.docker.com/reference/cli/docker/compose/config/)

**Ghi nhớ:** **unset khác empty, empty khác literal**. `KEY: ""`/`KEY=` tạo biến rỗng; tên biến không có giá trị có thể bị unset; toán tử `-` khác `:-` và `?` khác `:?`; `$$` giữ nguyên dấu dollar trong Compose YAML. Luôn đối chiếu nguồn nội suy với environment thật của container và bảo vệ dữ liệu nhạy cảm.
