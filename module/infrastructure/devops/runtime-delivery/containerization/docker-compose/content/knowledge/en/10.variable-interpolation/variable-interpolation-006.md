# Sử dụng $$ để trì hoãn nội suy cho tiến trình bên trong container

Trong chương **Nội suy cấu hình** thuộc module **DEVOPS_DOCKER_COMPOSE**, có một lỗi thường gặp: người học viết `${VAR}` trong `command` hoặc `healthcheck` với ý định để shell **bên trong container** đọc biến, nhưng Docker Compose đã nội suy biểu thức từ môi trường **máy chạy Compose CLI** trước khi container được tạo. Nếu biến chỉ tồn tại trong container, kết quả có thể bị rỗng, khác giá trị mong muốn hoặc xuất hiện cảnh báo “variable is not set”.

Cách xử lý là dùng **`$$` để giữ lại một dấu `$` nguyên văn** trong giá trị Compose. Chẳng hạn `$${RUNTIME_NAME}` được Compose chuyển thành `${RUNTIME_NAME}`, rồi shell hoặc tiến trình có hỗ trợ mở rộng biến trong container mới diễn giải nó. Đây là kỹ năng cần thiết khi dựng stack nhiều service, network, volume, biến môi trường, secrets và healthcheck cho môi trường dev/kiểm thử tích hợp có thể tái tạo.

Mục tiêu học tập: phân biệt các tầng nội suy, áp dụng `$$` cho command và healthcheck, biết lúc nào shell thực sự chạy, phân biệt `.env` với `env_file` và xử lý lỗi mất giá trị biến.

## 1. Hai tầng xử lý: Compose CLI và tiến trình container

Có hai thời điểm cần tách biệt:

1. **Compose CLI đọc cấu hình:** sử dụng biến từ shell, `.env` hoặc `--env-file` để nội suy các giá trị YAML dạng `$VAR` hoặc `${VAR}`. Kết quả được gửi tới Docker Engine.
2. **Tiến trình container chạy:** Docker cấp biến môi trường đã cấu hình cho container. Nếu chạy một shell như `/bin/sh -c` hoặc healthcheck `CMD-SHELL`, shell có thể mở rộng `$VAR` từ **environment của container**.

```mermaid
flowchart TD
    A["compose.yaml: ${VAR} hoặc $${VAR}"] --> B["Compose CLI"]
    E["Shell host, .env, --env-file"] --> B
    B -->|"${VAR}: nội suy tại Compose"| C["Cấu hình gửi Docker Engine"]
    B -->|"$${VAR}: giữ dấu $ cho runtime"| C
    C --> D["Container nhận command và environment"]
    D --> F{"Có chạy shell không?"}
    F -->|"Có: sh -c / CMD-SHELL"| G["Shell mở rộng ${VAR}"]
    F -->|"Không"| H["Ứng dụng nhận biểu thức nguyên văn"]
```

**Điểm mấu chốt:** `$$` chỉ ngăn Compose nội suy dấu `$`. Nó **không tự thay thế biến**, cũng không tự yêu cầu Docker chạy shell. Câu lệnh hoặc ứng dụng nhận chuỗi còn dấu `$` phải có cơ chế diễn giải phù hợp.

### Ví dụ ngắn nhất

```yaml
services:
  worker:
    image: alpine:3.20
    environment:
      RUNTIME_NAME: "worker-inside"
    command: ["/bin/sh", "-c", 'echo "$${RUNTIME_NAME}"']
```

Chuỗi lệnh đi qua hai bước:

| Giai đoạn | Giá trị |
|---|---|
| Trong `compose.yaml` | `echo "$${RUNTIME_NAME}"` |
| Sau bước escape của Compose | `echo "${RUNTIME_NAME}"` |
| Biến môi trường trong container | `RUNTIME_NAME=worker-inside` |
| Output của shell trong container | `worker-inside` |

Nếu thay bằng `echo "${RUNTIME_NAME}"`, Compose cố tìm `RUNTIME_NAME` **trước** khi container chạy. Khi host không có biến đó, Compose có thể cảnh báo rồi dùng giá trị rỗng, dù `environment` của service có biến cùng tên.

## 2. Cú pháp cần nhớ

| Giá trị viết trong Compose | Kết quả hoặc tầng xử lý | Ý nghĩa |
|---|---|---|
| `${MODE}` | Compose nội suy ngay | Lấy `MODE` từ nguồn biến Compose CLI. |
| `${MODE:-dev}` | Compose nội suy ngay | `dev` nếu MODE chưa đặt hoặc rỗng. |
| `${MODE-dev}` | Compose nội suy ngay | `dev` chỉ khi MODE chưa đặt. |
| `$${MODE}` | Compose truyền `${MODE}` | Giữ cho shell/ứng dụng runtime diễn giải. |
| `$$MODE` | Compose truyền `$MODE` | Giữ dạng biến ngắn cho runtime. |
| `$${MODE:-dev}` | Compose truyền `${MODE:-dev}` | Fallback được xử lý bởi shell runtime nếu có. |
| `$${MODE:?missing}` | Compose truyền `${MODE:?missing}` | Để shell runtime báo lỗi nếu MODE thiếu hoặc rỗng. |
| `$$$$` | Compose truyền `$$` | Nếu truyền tới shell, `$$` thường mở rộng thành PID của shell. |

Trong cú pháp kiểu POSIX shell, dấu hai chấm của `:-` và `:?` còn xét trường hợp biến **có đặt nhưng rỗng**. Dạng `-` hoặc `?` không có dấu hai chấm có quy tắc khác. Khi học, hãy xác định **tầng nào** xử lý fallback, vì cùng một biểu thức có thể cho kết quả khác nhau giữa host và container.

## 3. Stack thực hành: PostgreSQL + worker

Ví dụ gồm PostgreSQL (`db`) và một worker Alpine. `db` có **named volume**, network, secret dạng file và healthcheck; `worker` có environment và command chạy `/bin/sh -c`. Worker chỉ minh họa nội suy và chờ database healthy, **không truy vấn database**.

### 3.1. Cấu hình compose.yaml

Tạo thư mục `dollar-escape-lab` cùng file `compose.yaml`:

```yaml
name: dollar-escape-lab

services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: demo
      POSTGRES_DB: demo
      POSTGRES_PASSWORD_FILE: /run/secrets/db_password
    secrets:
      - db_password
    volumes:
      - db_data:/var/lib/postgresql/data
    networks:
      - backend
    healthcheck:
      test: ["CMD-SHELL", 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"']
      interval: 5s
      timeout: 3s
      retries: 12

  worker:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-dev}"
      RUNTIME_ONLY: from-container
      RAW_TEXT: "$${RUNTIME_ONLY}"
      DB_HOST: db
    depends_on:
      db:
        condition: service_healthy
    command:
      - /bin/sh
      - -c
      - |
        echo "APP_MODE=$${APP_MODE}"
        echo "RUNTIME_ONLY=$${RUNTIME_ONLY}"
        echo "RAW_TEXT=$${RAW_TEXT}"
        echo "DB_HOST=$${DB_HOST}"
        while true; do sleep 30; done
    healthcheck:
      test: ["CMD-SHELL", 'test "$${RUNTIME_ONLY}" = "from-container"']
      interval: 5s
      timeout: 3s
      retries: 5
    networks:
      - backend

secrets:
  db_password:
    file: ./secrets/db_password.txt

volumes:
  db_data:

networks:
  backend:
```

Tạo file `secrets/db_password.txt` với **một mật khẩu mạnh trên một dòng** và giữ file này ngoài Git. Compose mount secret từ file; cơ chế này **không tự mã hóa nội dung secret đang lưu trên host**. PostgreSQL đọc giá trị qua `POSTGRES_PASSWORD_FILE`, tránh đưa mật khẩu vào YAML và log.

Tạo file `.env` cạnh `compose.yaml`:

```dotenv
APP_MODE=training
```

`APP_MODE: "${APP_MODE:-dev}"` được Compose nội suy từ nguồn phía CLI, cho kết quả `training` khi không có biến ưu tiên cao hơn. Ngược lại, `RUNTIME_ONLY` được cấp trong môi trường container, và `$${RUNTIME_ONLY}` giữ biểu thức đến lúc shell chạy.

### 3.2. Đối chiếu từng giá trị

| Cấu hình | Thời điểm | Kết quả |
|---|---|---|
| `APP_MODE: "${APP_MODE:-dev}"` | Compose đọc file | Container nhận `APP_MODE=training`. |
| `RUNTIME_ONLY: from-container` | Docker tạo container | Container nhận `RUNTIME_ONLY=from-container`. |
| `echo "APP_MODE=$${APP_MODE}"` | Shell runtime | Log `APP_MODE=training`. |
| `echo "RUNTIME_ONLY=$${RUNTIME_ONLY}"` | Shell runtime | Log `RUNTIME_ONLY=from-container`. |
| `RAW_TEXT: "$${RUNTIME_ONLY}"` | Compose chỉ bỏ escape | Environment `RAW_TEXT` giữ **chuỗi** `${RUNTIME_ONLY}`. |
| `echo "RAW_TEXT=$${RAW_TEXT}"` | Shell mở rộng `RAW_TEXT` một lần | Log `RAW_TEXT=${RUNTIME_ONLY}`. |
| `pg_isready -U "$${POSTGRES_USER}"` | Shell của healthcheck | Sử dụng `POSTGRES_USER` trong container `db`. |

Đặc biệt, khi shell mở rộng `RAW_TEXT`, kết quả là chuỗi `${RUNTIME_ONLY}`. Shell **không tự chạy thêm một lượt nội suy** để biến chuỗi đó thành `from-container`. Không dùng `eval` để cố mở rộng dữ liệu cấu hình không tin cậy.

### 3.3. Chạy và kiểm tra kết quả

```bash
docker compose version
docker compose config --quiet
docker compose config --services
docker compose up -d
docker compose ps --all
docker compose logs --tail=30 worker
```

Với `APP_MODE=training` và các container khởi động thành công, log worker có thể hiển thị:

```text
APP_MODE=training
RUNTIME_ONLY=from-container
RAW_TEXT=${RUNTIME_ONLY}
DB_HOST=db
```

Kiểm tra các giá trị **không nhạy cảm** bằng `printenv`:

```bash
docker compose exec worker printenv APP_MODE
docker compose exec worker printenv RUNTIME_ONLY
docker compose exec worker printenv RAW_TEXT
```

`RAW_TEXT` sẽ là `${RUNTIME_ONLY}` nguyên văn. Có thể dùng `docker compose config` để quan sát cấu hình đã xử lý nhưng cần tránh chia sẻ output nếu cấu hình có password/token trong `environment`. Cách trình bày dấu `$` khi Compose xuất lại YAML có thể khác nguồn; log và `printenv` cho thấy kết quả runtime rõ hơn.

Sau thử nghiệm, chạy:

```bash
docker compose down
```

Lệnh này dừng/xóa container và network do Compose quản lý nhưng **giữ named volume `db_data` theo mặc định**. Không dùng `down --volumes` khi cần giữ dữ liệu PostgreSQL.


## 4. Hai vị trí thường cần $$: command và healthcheck

### 4.1. command chỉ mở rộng biến khi có shell hoặc ứng dụng hỗ trợ

Với service được cấp biến `TASK_LABEL=job-123`, so sánh:

```yaml
services:
  worker:
    image: alpine:3.20
    environment:
      TASK_LABEL: job-123
    command: ["/bin/sh", "-c", 'echo "Job: $${TASK_LABEL}"']
```

Ở đây `/bin/sh -c` nhận `echo "Job: ${TASK_LABEL}"` sau khi Compose xử lý `$$`. Shell mở rộng biến nên in `Job: job-123`.

Nếu viết:

```yaml
services:
  worker:
    image: alpine:3.20
    environment:
      TASK_LABEL: job-123
    command: ["echo", "Job: $${TASK_LABEL}"]
```

`echo` được chạy trực tiếp và nhận đối số chứa `${TASK_LABEL}`. **Không có shell** nên không có bước mở rộng biến kiểu shell; output sẽ chứa văn bản `${TASK_LABEL}`. Ứng dụng khác có thể có quy tắc nội suy riêng, nhưng đó là hành vi của ứng dụng, **không phải** của `$$`.

Ngay cả khi dùng dạng `command: echo "Job: $${TASK_LABEL}"` là một chuỗi trong Compose, **Compose không tự biến chuỗi đó thành lệnh shell** như `CMD` dạng shell của Dockerfile. Khi thật sự cần cú pháp shell như dấu `$`, pipe, redirect hoặc vòng lặp, hãy chỉ rõ `/bin/sh -c` (hay shell thực sự có trong image).

### 4.2. CMD-SHELL của healthcheck mở rộng biến ở runtime

Trong ví dụ PostgreSQL:

```yaml
healthcheck:
  test: ["CMD-SHELL", 'pg_isready -U "$${POSTGRES_USER}" -d "$${POSTGRES_DB}"']
  interval: 5s
  timeout: 3s
  retries: 12
```

Compose bỏ escape trước khi Docker tạo container. Khi Docker Engine chạy healthcheck, `CMD-SHELL` dùng shell của image PostgreSQL, nhận các biến đã khai báo trong `environment` và mở rộng chúng. Việc này tránh lệ thuộc vào biến `POSTGRES_USER`, `POSTGRES_DB` của **host**.

Dạng khác:

```yaml
healthcheck:
  test: ["CMD", "pg_isready", "-U", "demo", "-d", "demo"]
```

`CMD` gọi chương trình trực tiếp với đối số cố định, không cần shell. Nếu đặt `$${POSTGRES_USER}` vào đối số của `CMD`, không có shell để mở rộng biến trừ khi chính chương trình thực hiện điều đó.

**Lưu ý nghiệp vụ:** `pg_isready` cho biết PostgreSQL có nhận kết nối; không chứng minh rằng mọi truy vấn/migration đã thành công. Healthcheck kết hợp `depends_on: condition: service_healthy` có thể hỗ trợ startup, nhưng ứng dụng vẫn nên có retry/backoff nếu database mất kết nối khi đang chạy.

### 4.3. Biến mặc định ở Compose và ở runtime

So sánh hai biểu thức:

```yaml
services:
  job:
    image: alpine:3.20
    environment:
      APP_MODE: "${APP_MODE:-dev}"
    command:
      - /bin/sh
      - -c
      - 'echo "mode=$${APP_MODE:-runtime-default}"'
```

`${APP_MODE:-dev}` lấy giá trị ở **nguồn nội suy Compose**. Sau đó `$${APP_MODE:-runtime-default}` được giữ để **shell container** áp dụng fallback nếu lúc chạy `APP_MODE` không tồn tại hoặc rỗng. Trong cấu hình này, Compose đã cấp `APP_MODE` nên runtime thường in chính giá trị được cấp. Nếu shell container thiếu biến, fallback runtime mới được áp dụng.

## 5. .env, env_file, environment và secrets có vai trò riêng

| Cơ chế | Được dùng khi nào? | Quan hệ với `$$` |
|---|---|---|
| Biến từ shell gọi `docker compose` | Đầu vào nội suy của Compose CLI | `${VAR}` có thể lấy giá trị host; `$${VAR}` hoãn nội suy. |
| `.env` và `--env-file` (ở mức CLI) | Cung cấp biến cho Compose nội suy | Không mặc nhiên truyền mọi biến trong file vào container. |
| `environment:` trong một service | Docker cấp biến cho container khi tạo | `$${VAR}` trong `sh -c` đọc biến đã được cấp. |
| `env_file:` của service | Nạp biến từ file cho **environment container** | Không tự trở thành nguồn nội suy cho các trường khác của file Compose. |
| `secrets:` | Mount dữ liệu nhạy cảm tới container dưới dạng file theo cấu hình | Không tự chuyển nội dung secret thành shell variable; ứng dụng cần đọc file hoặc hỗ trợ `*_FILE`. |

Ví dụ:

```yaml
services:
  app:
    image: alpine:3.20
    env_file:
      - ./app.env
    command: ["/bin/sh", "-c", 'echo "Label=$${DISPLAY_NAME}"']
```

File `app.env`:

```dotenv
DISPLAY_NAME=from-service-env-file
```

Trong container, shell in `Label=from-service-env-file`. Nhưng nếu trong Compose bạn viết `Label=${DISPLAY_NAME}` (thiếu dấu `$` escape), Compose sẽ tìm biến trong **môi trường nội suy của CLI**, không tự lấy giá trị từ mục `env_file: ./app.env` để nội suy toàn bộ YAML.

Nếu muốn chủ động đưa `app.env` vào nguồn biến của Compose CLI, có thể gọi lệnh có `--env-file`:

```bash
docker compose --env-file app.env config --quiet
```

Tùy chọn CLI đó và trường `env_file:` trong service giải quyết **hai nhiệm vụ khác nhau**.

Đừng dùng `echo "$${DB_PASSWORD}"` để debug môi trường thật: điều đó có thể ghi mật khẩu vào log. Với `POSTGRES_PASSWORD_FILE`, kiểm tra đường dẫn secret, quyền đọc và log khởi tạo database thay vì in nội dung bí mật. File `.env` cũng không phải công cụ quản lý secrets an toàn theo mặc định.

## 6. Những bẫy phổ biến với $$

### Bẫy A — Nháy đơn của YAML không chặn nội suy Compose

```yaml
command: ["/bin/sh", "-c", 'echo "${RUNTIME_ONLY}"']
```

Dấu nháy đơn ở đây bao quanh một **giá trị YAML**. Compose vẫn có thể nội suy `${RUNTIME_ONLY}` trong giá trị đó. Nếu cần runtime mới xử lý, dùng `$${RUNTIME_ONLY}`.

Khác với ví dụ trên, dấu nháy đơn trong **file `.env`** có quy tắc đọc giá trị riêng; giá trị single-quoted ở `.env` thông thường được coi là literal. Không nên suy quy tắc của `.env` sang `compose.yaml`.

### Bẫy B — Nháy đơn ở **shell** lại ngăn mở rộng biến

```yaml
command: ["/bin/sh", "-c", "echo '$${RUNTIME_ONLY}'"]
```

Sau Compose, shell nhận `echo '${RUNTIME_ONLY}'`. Nháy đơn của shell giữ nguyên nội dung, nên output là **`${RUNTIME_ONLY}`** chứ không phải giá trị của biến.

Để shell mở rộng, sử dụng nháy kép **ở bên trong câu lệnh shell**:

```yaml
command: ["/bin/sh", "-c", 'echo "$${RUNTIME_ONLY}"']
```

### Bẫy C — Nhầm $$ của Compose với $$ của shell

Trong POSIX shell, `$$` thường biểu thị PID của shell hiện tại. Trong giá trị Compose, `$$` chỉ có nghĩa **escape một dấu đô la**. Để shell nhận **hai dấu đô la** và tự mở rộng thành PID, phải viết **bốn dấu đô la trong Compose**:

```yaml
services:
  app:
    image: alpine:3.20
    command: ["/bin/sh", "-c", 'echo "shell pid=$$$$"']
```

Compose gửi `echo "shell pid=$$"` tới shell; shell mới diễn giải `$$` thành PID. Đây là một ví dụ về hai tầng xử lý, không phải lệnh Compose cấp phát PID.

### Bẫy D — Environment chứa biến không được mở rộng đệ quy

```yaml
environment:
  USER_LABEL: alice
  PATTERN: "$${USER_LABEL}"
```

`PATTERN` chứa chuỗi nguyên văn **`${USER_LABEL}`**, không phải `alice`. Trong command `echo "$${PATTERN}"`, shell mở rộng `PATTERN` thành văn bản `${USER_LABEL}` nhưng không tự xử lý tiếp văn bản đó lần hai.

Nếu cần in `alice`, tham chiếu trực tiếp tới `$${USER_LABEL}` ở câu lệnh shell. Tránh dùng `eval` để “mở rộng lại” dữ liệu không tin cậy vì có thể làm thay đổi ý nghĩa lệnh và gây lỗi bảo mật.

### Bẫy E — Dùng $$ ở giá trị phải có sẵn trước khi khởi tạo container

Image tag và cổng host phải được Compose/Docker xác định **trước** khi shell trong container chạy:

```yaml
services:
  web:
    image: "nginx:${NGINX_TAG:-stable-alpine}"
    ports:
      - "127.0.0.1:${WEB_PORT:-8088}:80"
```

Không dùng `$${WEB_PORT}` để mong shell runtime điền cổng host; Compose cần giá trị port hợp lệ ngay tại thời điểm tạo container. `$$` chỉ hữu ích khi giá trị sẽ được một tiến trình runtime xử lý.

## 7. Quy trình chẩn đoán lỗi nội suy

Khi một biến trở thành chuỗi rỗng hoặc in ra văn bản `${VAR}` ngoài ý muốn, kiểm tra theo trình tự:

1. **Tầng nào cần giá trị này?** Image, port mapping thường cần Compose; câu lệnh `sh -c`/`CMD-SHELL` có thể cần environment trong container.
2. **Compose có thấy biến trên host không?** Kiểm tra shell, `.env`, `--env-file` và các giá trị fallback. Đừng nhầm `env_file:` của service với nguồn nội suy Compose.
3. **Container có được cấp biến không?** Dùng `docker compose exec SERVICE printenv VARIABLE` với biến không nhạy cảm hoặc kiểm tra cấu hình runtime.
4. **Có shell thực sự đang chạy không?** `/bin/sh -c` có mở rộng biến; chạy chương trình trực tiếp thì không mặc định có mở rộng của shell.
5. **Có dấu nháy của shell chặn nội suy không?** Nháy đơn ở shell làm cho `$VAR` thành literal; nháy đơn bao quanh scalar YAML không thay thế `$$`.
6. **Container có được tạo lại sau khi sửa Compose không?** `docker compose restart` thường giữ cấu hình container cũ; dùng `docker compose up -d` để Compose áp dụng thay đổi khi cần.

Một số lệnh kiểm tra không cần tiết lộ password:

```bash
docker compose config --quiet
docker compose ps --all
docker compose exec worker printenv RUNTIME_ONLY
docker compose exec worker printenv RAW_TEXT
docker compose logs --tail=50 worker
docker compose logs --tail=50 db
```

Nếu `worker` chưa chạy, `db` có thể chưa đạt trạng thái healthy; kiểm tra secret file, quyền trên volume và log của PostgreSQL. Nếu `config` cảnh báo biến chưa đặt đúng tại chỗ bạn muốn shell runtime đọc, khả năng cao bạn quên thêm một dấu `$` trong `$${VAR}`.

## 8. Bài thực hành tự kiểm tra

**Bài 1 — Nhận diện hai tầng.** Giải thích vì sao `APP_MODE: "${APP_MODE:-dev}"` được Compose nội suy, còn `echo "$${APP_MODE}"` được shell container mở rộng. Nếu host có `APP_MODE=ci` và `.env` có `APP_MODE=training`, log sẽ nhận giá trị nào?

**Bài 2 — Quên escape.** Trong `worker`, thay `echo "$${RUNTIME_ONLY}"` bằng `echo "${RUNTIME_ONLY}"`. Nếu host không đặt `RUNTIME_ONLY`, dự đoán cảnh báo của Compose và output. Khôi phục đúng cú pháp, chạy `docker compose up -d` và kiểm tra lại.

**Bài 3 — Fallback runtime.** Thêm dòng `echo "MODE=$${MISSING_MODE:-runtime-default}"` trong command `sh -c`. Vì sao shell có thể in `runtime-default` dù `.env` không có `MISSING_MODE`? Nếu bỏ một dấu `$`, fallback sẽ được áp dụng ở tầng nào?

**Bài 4 — CMD-SHELL và CMD.** So sánh healthcheck `["CMD-SHELL", 'pg_isready -U "$${POSTGRES_USER}"']` với `CMD` có đối số trực tiếp. Vì sao `CMD` không tự mở rộng biến theo cú pháp shell?

**Bài 5 — Chuỗi giữ nguyên.** Với `RAW_TEXT: "$${RUNTIME_ONLY}"`, tại sao `printenv RAW_TEXT` cho ra `${RUNTIME_ONLY}`, và `echo "$${RAW_TEXT}"` trong Compose không cho ra `from-container`?

**Bài 6 — Vòng đời dữ liệu.** Sau khi kiểm tra log, chạy `docker compose down` rồi `docker compose up -d`. Vì sao named volume PostgreSQL còn tồn tại? Khi nào `down --volumes` có thể gây mất dữ liệu kiểm thử?

## 9. Ghi nhớ

- **`${VAR}`** trong giá trị Compose được nội suy từ nguồn biến của **Compose CLI** trước khi tạo container.
- **`$${VAR}`/`$$VAR`** giúp giữ lại biểu thức chứa dấu `$` cho runtime; `$$` tự nó **không mở rộng** biến.
- **`sh -c` và `CMD-SHELL`** có thể mở rộng biến ở container. Lệnh chạy trực tiếp không tự có hành vi này.
- **`.env`/`--env-file`** chủ yếu cung cấp biến nội suy cho Compose; **`environment`/`env_file`** cấp biến cho container.
- Khi debug, xác định **nguồn biến, tầng xử lý, dấu nháy và tiến trình nhận lệnh**; không in secrets ra log và dùng `up -d` để áp dụng cấu hình mới khi cần.
